# Kiểm thử loại bỏ khi chạm giới hạn dung lượng

Một cache đang hoạt động tốt không nhất thiết tiếp tục tốt khi bộ nhớ gần đầy. Hãy hình dung dịch vụ danh mục sản phẩm giữ hàng trăm nghìn kết quả đọc trong Caffeine ở mỗi JVM và một lớp Redis dùng chung. Trong điều kiện bình thường, tỷ lệ hit cao và p99 thấp. Nhưng khi một chiến dịch tạo nhiều cache key mới, dữ liệu ít được dùng có thể bị loại bỏ, key nóng bị đẩy ra, nhiều request cùng nạp lại PostgreSQL, hoặc Redis từ chối ghi vì `maxmemory`. Nếu chỉ kiểm thử `put → get` trong cache còn trống, hệ thống có thể vượt qua tất cả unit test mà vẫn sụp đổ khi chạm giới hạn dung lượng.

Bài **“Kiểm thử loại bỏ khi chạm giới hạn dung lượng”** thuộc chương **Kiểm thử** trong module **DATA_CACHING**. Mục tiêu của module là học thiết kế cache để **giảm độ trễ và tải nguồn dữ liệu**, đồng thời kiểm soát **tính đúng đắn, độ mới và dung lượng**; thực hành cache key, TTL, eviction, invalidation, chống cache stampede, cache phân tán; sử dụng **Caffeine, Redis và Spring Cache** rồi đo hiệu quả vận hành. Ở bài này, ta thiết kế một bộ kiểm thử từ unit đến integration và load/chaos test, phân biệt eviction với expiration, đánh giá chính sách theo entry count, weight và RAM, quan sát tác động lên nguồn dữ liệu, đồng thời bảo đảm cache không tạo sai lệch hay rò dữ liệu dưới áp lực bộ nhớ.

**Tư tưởng xuyên suốt:** kiểm thử eviction không chỉ kiểm “cache có xóa key nào đó không”, mà còn kiểm **giới hạn tài nguyên có được tôn trọng**, **data có được tái nạp đúng không**, **hệ thống có ổn định khi nhiều miss cùng xuất hiện** và **có đo được chính xác điều đã xảy ra không**.

## 1. Eviction là gì và tại sao cần kiểm thử riêng?

**Eviction** là việc cache chủ động loại một hoặc nhiều entry để tuân thủ chính sách dung lượng/tần suất truy cập hoặc các ràng buộc nội bộ. Một số hệ thống còn có **admission policy**, cho phép từ chối giữ một candidate mới nếu giá trị dự kiến của nó thấp hơn các entry đang được giữ.

Ví dụ:

```text
Caffeine L1:
  maximumSize = 3 entries

Cache ban đầu:
  K1 -> V1
  K2 -> V2
  K3 -> V3

Thêm:
  K4 -> V4

Sau khi hệ thống hoàn tất bảo trì eviction:
  Số entry được giữ phải nằm trong giới hạn cấu hình.
  Không được giả định chắc chắn K1 là entry bị loại.
```

Một cache hiện đại có thể cân nhắc lịch sử truy cập, tần suất ước lượng, phân vùng window/probation và xử lý bảo trì bất đồng bộ. Vì vậy, kiểm thử theo thứ tự LRU tuyệt đối thường là **test của một thuật toán giả định**, không phải test của hợp đồng cache được dùng thật.

### Những câu hỏi cần chứng minh

- Giới hạn được áp dụng ở cấp **entry count**, **weight** hay **memory bytes**?
- Cache có giữ số lượng/tổng weight trong ngân sách sau khi maintenance hoàn tất không?
- Những entry ít được dùng có nhường tài nguyên cho workload mới hay không?
- Một value quá lớn được xử lý thế nào?
- Eviction có tạo cache miss hợp lệ và nạp nguồn đúng không?
- Tải nạp lại có được gộp/giới hạn khi nhiều request cùng miss không?
- Data sau reload có đúng revision, tenant và freshness contract không?
- Metrics có phân biệt eviction, expiration, invalidation và backend failure không?

## 2. Phân biệt eviction, expiration, invalidation, admission và lỗi cache

| Cơ chế | Tác nhân | Ý nghĩa | Có phải cache backend lỗi? |
| --- | --- | --- | --- |
| **Capacity eviction** | Giới hạn số entry/weight/RAM | Giải phóng chỗ cho dữ liệu khác | Không, nếu theo policy |
| **TTL expiration** | Thời gian từ write/access | Entry không còn sống theo cấu hình | Không |
| **Explicit invalidation** | Application/event sau thay đổi nguồn | Loại entry không còn hợp lệ | Không |
| **Admission rejection** | Chính sách cân bằng giá trị giữ lại | Candidate không được giữ | Không |
| **Cache MISS** | Key không có entry hợp lệ tại lúc đọc | Cần load nguồn nếu hợp đồng yêu cầu | Không |
| **Cache GET/SET ERROR** | Network, ACL, resource, config, OOM command | Operation không hoàn tất như mong muốn | Có, cần phân loại |
| **Stale hit** | Entry còn vật lý nhưng quá freshness deadline | Không được tự coi usable hit | Không nhất thiết |
| **Source NOT_FOUND** | Nguồn có thẩm quyền trả không có dữ liệu | Domain result | Không |

### Ví dụ dễ nhầm

```text
T=0: SET product:42 TTL 30s
T=31: GET product:42 -> nil
```

Đây có thể là **expiration**, không phải memory eviction. Ngược lại, nếu Redis còn TTL 30s nhưng bị `maxmemory` pressure và policy loại entry ở T=10, đó là **eviction**.

**Test chỉ thấy GET nil không đủ kết luận vì sao entry biến mất.** Cần đo eviction counters hoặc quan sát event/cause từ provider và cấu hình workload được kiểm soát.

## 3. Dung lượng cache không phải một con số duy nhất

Các dạng ngân sách thường gặp:

- **Entry count:** tối đa 10.000 mappings; dễ tính nhưng value có kích thước khác nhau.
- **Logical weight:** mỗi mapping có trọng số do ứng dụng tính, ví dụ ước lượng byte payload hoặc chi phí làm mới.
- **Resident memory:** RAM thực mà Redis/JVM sử dụng, gồm object overhead, allocator, metadata, fragmentation.
- **Per-tenant/per-region quota:** giới hạn theo khách hàng hoặc loại dữ liệu.
- **Node/shard capacity:** Redis Cluster có nhiều shard với mức đầy khác nhau.
- **Source fallback budget:** số truy vấn/phút và concurrency nguồn chịu được khi eviction xảy ra.
- **Latency budget:** thời gian người dùng cho phép để reload một entry.
- **Disk/object cache:** có thể có quota theo byte hoặc entry riêng nếu kiến trúc dùng tầng khác.

**`maximumSize(10_000)` của Caffeine không có nghĩa cache chắc dùng ít hơn 10 MB.** Một value 2 KB khác với một report 5 MB. Tương tự, `maximumWeight(100_000)` chỉ có nghĩa theo đơn vị mà `weigher` xác định, không tự suy ra JVM heap bytes.

## 4. Xác định yêu cầu nghiệp vụ trước khi thiết kế test

Ví dụ dịch vụ sản phẩm:

```text
Data source          = PostgreSQL product read model
L1                   = Caffeine từng JVM
L2                   = Redis Cluster dùng chung
Cache key            = tenant + product + viewVersion
Positive TTL         = 60s
Freshness deadline   = 60s kể từ source snapshot
L1 maximumSize       = 10.000 entries / JVM
Redis maxmemory      = budget theo node
Source safe capacity = 400 loads/s toàn cụm
Business             = ProductCard được phép stale tối đa 60s;
                       checkout vẫn xác minh giá/tồn kho tại nguồn
```

Một test acceptance không chỉ là “sau thêm 10.001 entries có một entry mất”. Nên có:

1. Cache không vượt giới hạn cấu hình sau thời điểm quiescent hợp lệ.
2. Source value sau eviction được nạp đúng và không trả data tenant khác.
3. p99 API trong workload đã xác định đạt SLO hoặc degrade có kiểm soát.
4. DB load không vượt budget khi nhiều cold misses.
5. Redis không âm thầm chuyển lỗi `OOM command not allowed` thành `NOT_FOUND`.
6. Metrics phân biệt capacity eviction với TTL/invalidation.
7. Hệ thống phục hồi sau giảm pressure mà không retry storm.

### SLO phải đo cùng workload

Một test với 100 entries một lần không đại diện cho 10.000 product keys/giây liên tục. Cần biết **key popularity, churn, payload size, concurrency và TTL**, vì chúng quyết định hành vi admission/eviction.

## 5. Caffeine: giới hạn `maximumSize` có semantics nào?

Caffeine là cache in-process. Có thể cấu hình:

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;

Cache<String, ProductCard> cache = Caffeine.newBuilder()
    .maximumSize(3)
    .recordStats()
    .build();
```

Caffeine quản lý dung lượng theo chính sách tối ưu hit ratio (các phiên bản phổ biến sử dụng biến thể Window TinyLFU). Điểm kiểm thử cần biết:

- `maximumSize(3)` là ràng buộc logical entry count, không phải 3 bytes.
- Một entry vừa put không được bảo đảm luôn sống sót trước candidate admission.
- Nạn nhân eviction không nhất thiết là key được put sớm nhất.
- Những thao tác bảo trì/thu dọn có thể được trì hoãn; cần `cleanUp()` hoặc chờ quiescence khi assert ổn định.
- Trong một số race, `estimatedSize()` có tính ước lượng tại thời điểm đọc.
- Provider stats phản ánh chính sách của provider; không chứa mọi thông tin nghiệp vụ như usable hit hoặc source staleness.
- Một key bị loại khi capacity là miss bình thường, không phải source NOT_FOUND.

**Không viết assertion `assertNull(cache.getIfPresent("oldest"))` khi chỉ biết maximumSize.** Nếu cần FIFO/LRU exact thì phải chọn provider/algorithm có contract đó và test đúng contract riêng.

## 6. Caffeine: `maximumWeight` và `weigher`

Khi payload có kích thước rất khác nhau:

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.Weigher;
import java.nio.charset.StandardCharsets;

Weigher<String, String> weigher = (key, value) ->
    value.getBytes(StandardCharsets.UTF_8).length;

Cache<String, String> cache = Caffeine.newBuilder()
    .maximumWeight(100)
    .weigher(weigher)
    .recordStats()
    .build();
```

Ở ví dụ này **weight** là byte của UTF-8 payload, **không bao gồm** key, object headers, references, cache metadata, map nodes, JVM allocation/fragmentation. Vì vậy một cache logical weight 100 **không** chứng minh resident heap 100 bytes.

### Quy tắc với weigher

- Trọng số được tính tại insertion/update theo contract provider; nếu value là object mutable rồi nội dung bên trong tăng, cached weight **không tự cập nhật**.
- Nên ưu tiên value immutable hoặc thay mapping khi payload đổi.
- Dùng units nhất quán; không cộng weight “byte” với weight “business score” rồi coi là RAM.
- Phân biệt oversize entry với nhiều entry nhỏ.
- Đo actual heap/GC khi hiệu năng quan trọng.
- Kiểm trường hợp size/weight zero, invalid weight và overflow theo contract thư viện.
- Không khẳng định Caffeine `maximumWeight` kiểm soát native/off-heap memory của các tài nguyên mà value tham chiếu.

## 7. Redis: `maxmemory` và `maxmemory-policy`

Redis giới hạn bộ nhớ ở phía server. Tùy chính sách, khi cần cấp phát trong điều kiện `maxmemory` pressure, Redis có thể loại key hoặc từ chối một số write operations.

| Policy Redis | Nhóm key có thể bị loại | Tiêu chí khái quát | Ghi chú test |
| --- | --- | --- | --- |
| `noeviction` | Không loại key do policy này | Một số write cần thêm bộ nhớ trả lỗi | Phải test error classification |
| `allkeys-lru` | Toàn bộ key đủ điều kiện | LRU xấp xỉ dựa trên sampling | Không assert nạn nhân exact |
| `allkeys-lfu` | Toàn bộ key đủ điều kiện | LFU xấp xỉ/decayed frequency | Warmup/hot key cần workload |
| `allkeys-random` | Toàn bộ key đủ điều kiện | Chọn ngẫu nhiên | Test aggregate behavior |
| `volatile-lru` | Chỉ key có expiration | LRU xấp xỉ | Key không TTL không thuộc tập ứng viên |
| `volatile-lfu` | Chỉ key có expiration | LFU xấp xỉ | Không được giả keys không TTL bị evict |
| `volatile-random` | Chỉ key có expiration | Chọn ngẫu nhiên | Tập candidates phụ thuộc TTL |
| `volatile-ttl` | Chỉ key có expiration | Ưu tiên TTL còn lại thấp hơn theo chính sách | Không assert thứ tự tuyệt đối |

**Policy và chi tiết thuật toán có thể thay theo Redis version**, cần dùng đúng Redis server/version mà production đang sử dụng. Các chính sách LRU/LFU phổ biến dùng **xấp xỉ**, không bảo đảm một key hot luôn tồn tại hoặc key cold cụ thể luôn bị loại.

### Redis khác Caffeine ở mức độ kiểm soát

- Caffeine `maximumSize`/`maximumWeight` thường là policy theo **cache instance trong JVM**.
- Redis `maxmemory` áp trên **Redis node/instance**, có thể chứa nhiều cache regions/tenants.
- Một tenant sinh nhiều keys có thể ảnh hưởng hit rate của tenant khác nếu chia sẻ cùng Redis memory pool.
- `TTL` của Redis không thay `maxmemory`: key còn TTL vẫn có thể bị evict theo allkeys policy.
- Với `noeviction`, cache SET có thể thất bại trong khi GET nhiều key cũ vẫn thành công.

## 8. Không dùng LRU giả định để test LFU và TinyLFU

Một bài test sai:

```text
PUT A
PUT B
PUT C
GET A
PUT D
ASSERT B is evicted
```

Nếu policy là approximate LRU/LFU/TinyLFU, key nào bị loại phụ thuộc nhiều trạng thái:

- Tần suất truy cập trước đó.
- Cửa sổ admission/probation.
- Sampling/randomness.
- Maintenance scheduling.
- Dung lượng entry/weight.
- Concurrent access.
- Redis keyspace ở node test.
- Chính sách expiration.

Một bài test đúng hợp đồng hơn:

```text
Given maximumSize=3
When insert >3 distinct keys
And maintenance has settled
Then retained mappings <=3
And any missing key can be reloaded from source
And no cached value has wrong tenant/version
```

Để kiểm sự ưu ái key hot, dùng **workload lặp trên nhiều mẫu/seed**, thống kê hit rate và retention theo **phân phối**, không assert 100% một key cụ thể sống sót.

## 9. Test pyramid cho eviction

| Tầng | Phạm vi | Mục tiêu |
| --- | --- | --- |
| **Unit** | Caffeine/cache adapter nhỏ, fake source | Giới hạn entry count, reload, value correctness |
| **Component** | Service + Caffeine + fake clock | TTL vs capacity eviction, source load count |
| **Integration** | Redis thật cô lập, Spring Cache adapter | `maxmemory`/policy, OOM behavior, serializer, GET/PUT |
| **Concurrency** | N requests trên một/nhiều JVM | Stampede, follower waits, source budget |
| **Load** | Hot/cold/skew, churn, payload sizes | Hit rate, p95/p99, eviction churn |
| **Chaos/fault** | Redis failover, noeviction, source throttle | Degraded path, error labels, recovery |
| **Security/regression** | Multi-tenant, revisions, negative cache | Không cross-tenant leak, stale fill, NOT_FOUND giả |
| **Capacity forecast** | Tập hot thực đo và growth scenario | Headroom, cost, bytes, shard skew |

Mỗi tầng trả lời một câu hỏi. **Unit test thành công không chứng minh Redis Cluster an toàn khi shard đầy**; load test đạt hit rate không chứng minh authorization đúng.

## 10. Trình tự Arrange–Act–Assert cho một bài test dung lượng

Một test tốt cần cô lập điều kiện:

**Arrange**

- Cache instance mới, trống.
- Dung lượng nhỏ để gây eviction dễ.
- Keys/value có danh tính rõ.
- Fake source có đếm physical loads.
- TTL đặt đủ dài để không tự hết hạn trong lúc test eviction.
- Không chạy workload khác trên cùng Redis/node.

**Act**

- Điền cache vượt giới hạn có chủ đích.
- Gọi `cleanUp`/await quiescence khi provider yêu cầu.
- Đọc lại keys hoặc gọi cache-aside loader.
- Có thể lặp hot/cold accesses để tạo workload.

**Assert**

- Retained size/weight nằm trong giới hạn.
- Mất một mapping nào đó do capacity pressure, nếu bài test bảo đảm policy thật sự cần eviction.
- Reload trả đúng source value.
- Mỗi request outcome HIT/MISS/ERROR được instrument đúng.
- Actual source loads/retries nằm trong budget.
- Không có giá trị cũ hoặc sai tenant.
- Không phụ thuộc key nào cụ thể bị loại khi thuật toán không hứa.

## 11. JUnit 5: kiểm giới hạn `maximumSize`

Ví dụ test tương đối ổn định về hành vi giới hạn:

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class CaffeineCapacityTest {

    @Test
    void cacheDoesNotRetainMoreThanConfiguredLimitAfterCleanup() {
        Cache<String, String> cache = Caffeine.newBuilder()
            .maximumSize(3)
            .recordStats()
            .build();

        for (int i = 0; i < 20; i++) {
            cache.put("product:" + i, "value-" + i);
        }

        // Flush pending eviction/maintenance work for this test cache.
        cache.cleanUp();

        assertTrue(cache.estimatedSize() <= 3);
        assertTrue(cache.stats().evictionCount() > 0);

        // Không assert cụ thể "product:0" phải bị loại:
        // admission/eviction policy không bảo đảm LRU exact.
    }
}
```

Test trên giả định **không có access/insert song song** và dùng Caffeine provider/version hỗ trợ các API này. Nó chứng minh giới hạn count và có eviction khi pressure đủ lớn, không chứng minh chính xác resident heap.

### Vì sao không dùng `assertEquals(3, cache.estimatedSize())`?

Có chính sách admission có thể chọn **không giữ** một số candidate, nhưng cache thường hướng tới tận dụng giới hạn. Tuy nhiên, nếu hợp đồng chỉ cần **không vượt trần**, `<=3` là điều kiện cốt lõi. Có thể thêm assert cache không rỗng nếu test cố ý kiểm khả năng lưu, nhưng không bắt buộc số entry luôn bằng maximum.

## 12. JUnit: reload đúng sau capacity eviction

Cache-aside loader phải được gọi khi key không còn entry:

```java
import java.util.concurrent.atomic.AtomicInteger;
import java.util.Map;
import java.util.HashMap;

@Test
void evictedValueCanBeLoadedFromAuthoritativeSource() {
    Cache<String, String> cache = Caffeine.newBuilder()
        .maximumSize(2)
        .build();

    Map<String, String> source = new HashMap<>();
    for (int i = 0; i < 30; i++) {
        source.put("k-" + i, "source-v-" + i);
        cache.put("k-" + i, "source-v-" + i);
    }
    cache.cleanUp();

    AtomicInteger loads = new AtomicInteger();
    String missingKey = source.keySet().stream()
        .filter(k -> cache.getIfPresent(k) == null)
        .findFirst()
        .orElseThrow();

    String result = cache.get(missingKey, k -> {
        loads.incrementAndGet();
        return source.get(k);
    });

    assertEquals(source.get(missingKey), result);
    assertEquals(1, loads.get());
}
```

**Đoạn này là phần thân test** (cần đặt trong class JUnit 5 với imports `Cache`/`Caffeine`/assertions tương ứng). Không khẳng định một key xác định bị loại; test tìm một key đã vắng mặt sau áp lực dung lượng, rồi xác minh **source-of-truth reload**.

### Tình huống cần mở rộng

Sau reload, cache có thể quyết định không giữ candidate mới theo policy; **vẫn có thể trả source value đúng**. Không assert rằng key mới chắc chắn trở thành resident nếu provider không hứa điều đó.

## 13. Test weight bằng payload có kích thước khác nhau

Ví dụ:

```java
import java.nio.charset.StandardCharsets;

Weigher<String, String> bytesOfValue = (key, value) ->
    value.getBytes(StandardCharsets.UTF_8).length;

Cache<String, String> cache = Caffeine.newBuilder()
    .maximumWeight(16)
    .weigher(bytesOfValue)
    .recordStats()
    .build();

cache.put("a", "12345678");   // logical weight 8
cache.put("b", "abcdefgh");   // logical weight 8
cache.put("c", "12345678");   // thêm logical weight 8
cache.cleanUp();

long retainedWeight = cache.asMap().entrySet().stream()
    .mapToLong(e -> e.getValue()
        .getBytes(StandardCharsets.UTF_8).length)
    .sum();

assertTrue(retainedWeight <= 16);
```

Đây là mã **test minh họa**; đặt vào method JUnit với imports tương ứng. Nó tính lại logical weight trên các values còn lại, phù hợp vì values **immutable strings**. Nếu dùng object mutable hoặc weigher phụ thuộc trạng thái ngoài, cách tính lại có thể không khớp weight mà Caffeine đã lưu tại insertion.

### Tại sao test này có giá trị?

Hai entry 8 bytes và một entry 1 MB không thể được kiểm bằng `maximumSize(3)`. Weight-based test kiểm tra **ngân sách theo đơn vị do ứng dụng chọn**, tách biệt kiểm tra actual heap bằng profiling/load tests.

## 14. Test value quá lớn để được giữ

Một entry đơn lẻ có logical weight vượt tổng giới hạn:

```text
maximumWeight = 100
oversizedValue weight = 500
```

Những điều cần kiểm:

- Loader có thể **trả value hợp lệ** cho request dù policy không giữ nó.
- Cache sau maintenance không vượt giới hạn.
- Entry oversized không liên tục phá hủy working set hot nếu policy/admission bảo vệ.
- Oversize payload có được chặn/bypass admission có chủ đích không?
- Source load cho oversize hot key có bị lặp thường xuyên không?
- API latency/serialization không vượt ngân sách.
- Không nhầm “không cache được” với source NOT_FOUND.

Một adapter có thể quy định:

```text
if estimatedPayloadWeight > admissionLimit:
    return sourceValue without cache.put
    increment cache_admission_rejected_total{reason="oversize"}
```

**Đừng coi `maximumWeight` là giới hạn kích thước một response.** Một result quá lớn vẫn có thể gây memory/network/GC pressure trong request ngay cả khi cache không giữ nó.

## 15. Test mutable value: trọng số không tự cập nhật

Tình huống:

```text
T0 cache.put("report-1", object(weight=10))
T1 code mutate object bên trong thành weight=10_000
T2 Caffeine giữ estimate weight cũ theo thời điểm write
```

Khi đó cache có thể vượt **bộ nhớ thực** so với logical weight được provider lưu.

### Test nên thiết kế ra sao?

1. Tạo cache với weigher theo payload size.
2. Put một object mutable.
3. Thay đổi object sau put.
4. Kiểm provider stats/estimated memory không thể hiện weight mới một cách tự động.
5. Xác định policy ứng dụng: value immutable hoặc thay mapping bằng một object mới.
6. Dùng test concurrency để phát hiện shared mutation khi nhiều user cùng đọc.

**Khuyến nghị:** cache những DTO immutable, lưu byte arrays immutable/copy nếu cần, hoặc thực hiện `put` mới khi giá trị đổi. Đây vừa là bảo vệ capacity vừa là bảo vệ tính đúng đắn và cross-user data isolation.

## 16. Test `maximumSize` khác gì test GC?

Một cache trong JVM sử dụng Java heap:

```text
Cache estimatedSize = 5.000
Heap used grows from 300 MB to 1.2 GB
GC pause p99 increases
```

Điều này không mâu thuẫn: `estimatedSize` chỉ là count, không đo size value. Ngoài ra:

- Keys/values có object graph lớn.
- Entries có references tới buffers/objects bên ngoài.
- Allocations ngắn hạn trong source loader/serialization.
- Class metadata và các vùng JVM khác.
- Cache có thể giữ reference lâu sau khi consumer không cần.
- Tự động cleanup chưa chạy khi quan sát tức thời.
- Nếu dùng weak/soft references ở provider, GC là một nguyên nhân removal khác với capacity eviction.

**Unit test không thể kết luận đủ về heap headroom.** Khi đánh giá dung lượng thật, cần heap/GC metrics, allocation profiling và workload mô phỏng kích thước object của sản phẩm.

## 17. Loại bỏ, hết hạn và explicit removal có thể cùng xuất hiện

Giả sử:

```text
maximumSize = 100
expireAfterWrite = 1 minute
manual invalidate on product update
```

Trong một load test, một key vắng mặt có thể vì:

- Max size pressure.
- TTL hết.
- Product event gọi invalidate.
- Cache không nhận candidate.
- Key namespace thay đổi sau deploy.

Muốn test **capacity eviction độc lập**:

- Đặt TTL đủ dài hơn test.
- Không gọi explicit invalidation trong chính kịch bản.
- Dùng isolated cache mới.
- Đẩy số entry vượt limit rõ ràng.
- Quan sát provider `RemovalCause.SIZE` hoặc eviction stats khi có sẵn.
- Tránh dùng wall-clock sleeps để xác định nguyên nhân.

Trong integration test nhiều nguyên nhân, không cố gán một GET nil cho đúng eviction nếu thiếu provenance; đo **thống kê tổng** và diễn giải đúng giới hạn quan sát.

## 18. Caffeine removal listener: test sự kiện không đồng nghĩa trạng thái ngay lập tức

Một cấu hình có thể gắn listener:

```java
import com.github.benmanes.caffeine.cache.RemovalCause;
import java.util.concurrent.ConcurrentLinkedQueue;

var removed = new ConcurrentLinkedQueue<String>();

Cache<String, String> cache = Caffeine.newBuilder()
    .maximumSize(2)
    .removalListener((String key, String value, RemovalCause cause) -> {
        if (cause == RemovalCause.SIZE) {
            removed.add(key);
        }
    })
    .build();
```

Caffeine removal notifications có thể được **dispatch bất đồng bộ** theo executor; vì vậy `cache.cleanUp()` và ngay lập tức kiểm `removed.size()` **không phải luôn là cơ chế đồng bộ tất cả callback**. Test cần:

- Executor kiểm soát được (chẳng hạn executor test chạy trực tiếp nếu phù hợp).
- Hoặc await có timeout hữu hạn cho event được gửi.
- Không assert callback ordering nếu provider không cam kết.
- Phân biệt `SIZE` với `EXPIRED`, `EXPLICIT`, `REPLACED`, `COLLECTED` theo API provider/version.
- Không thực hiện I/O blocking hoặc exception nguy hiểm trong listener.
- Tránh ghi raw cache key chứa PII vào log/metric.

**Listener quan sát nguyên nhân**, không phải là nguồn dữ liệu nghiệp vụ hoặc một transaction bảo đảm sự kiện eviction đã được gửi tới mọi thành phần khác.

## 19. Test với fake time cho expiration, không dùng sleep dài

Một test eviction cần loại biến `time` ra khỏi kịch bản. Nhưng khi so sánh expiration vs eviction, sử dụng **fake ticker** cho Caffeine thường rõ hơn sleep:

```java
import com.github.benmanes.caffeine.cache.Ticker;
import java.time.Duration;
import java.util.concurrent.atomic.AtomicLong;

AtomicLong nowNanos = new AtomicLong();
Ticker ticker = nowNanos::get;

Cache<String, String> cache = Caffeine.newBuilder()
    .maximumSize(2)
    .expireAfterWrite(Duration.ofSeconds(10))
    .ticker(ticker)
    .build();

cache.put("A", "value-A");
nowNanos.addAndGet(Duration.ofSeconds(11).toNanos());
cache.cleanUp();

assertNull(cache.getIfPresent("A"));
```

Đoạn test này chứng minh **expiration** sau 11 giây theo fake time, không phải capacity eviction. Để test capacity, giữ ticker đứng yên rồi thêm nhiều key vượt trần.

### Tại sao fake ticker tốt?

- Không phụ thuộc độ chính xác scheduling của CI.
- Không cần `Thread.sleep(11_000)`.
- Dễ mô phỏng time boundaries/replay.
- Tách failure do TTL khỏi failure do memory limit.

Redis server TTL hoạt động theo thời gian của Redis/server; fake ticker Java **không thay đổi thời gian Redis**. Integration test Redis cần strategy riêng.

## 20. Không assert một eviction victim nhất định khi dùng TinyLFU

Giả sử test:

```text
maximumSize = 100
90 keys hot: mỗi key được GET nhiều lần
1.000 keys cold: mỗi key được đọc một lần
```

Kỳ vọng nghiệp vụ:

- Hot set có **hit rate cao hơn** cold scans trong nhiều workload.
- Cache không bị cold scan chiếm hết mà không còn hiệu quả.
- Working set vừa đủ dung lượng sẽ được giữ tương đối ổn định.
- Source load và miss spikes nằm trong budget.

Nhưng không có bảo đảm:

```text
"K-hot-17 chắc chắn không bao giờ bị evict."
```

Test tốt là **statistical performance test** với số mẫu đủ, distribution được ghi rõ, seed cố định nếu harness tạo workload pseudo-random, và biên chấp nhận hợp lý. Không test “nạn nhân đúng” trừ khi chính sách đích có contract deterministic.

## 21. Dữ liệu test phải có kích thước và độ phổ biến thực tế

Một workload chỉ dùng key tuần tự:

```text
k1, k2, k3, ..., k1_000_000
```

tạo **scan gần như không reuse**. Nếu cache không đem lại hit rate, đó có thể là đặc tính workload, không phải bug eviction.

Một workload khác:

```text
80% requests -> 20% hot keys
20% requests -> 80% cold keys
```

có reuse, nhưng vẫn chỉ là một giả định. Với cache production, nên kiểm:

- Zipf-like hot key skew.
- Thay đổi tập hot theo giờ/sự kiện.
- Data key cardinality theo tenant/region.
- Kích thước payload phân phối lệch.
- New-key churn vs repeated reads.
- Mức concurrency burst.
- TTL và invalidation cadence.
- L1 local skew khác Redis shared.
- Hot-set fitting trong capacity budget.

**Một cache có eviction đúng mà hit rate thấp vẫn có thể là giải pháp kém** cho workload đó. Test nên cho thấy **giá trị hiệu năng**, không chỉ trạng thái cấu hình.

## 22. Redis integration test phải dùng instance cô lập

Để chủ động gây memory pressure, **chỉ thử trên Redis test instance/container dành riêng**. Không thực hiện các lệnh cấu hình `maxmemory`, `FLUSHALL`, tạo hàng chục MB keys hoặc chỉnh eviction policy trên Redis đang được ứng dụng khác dùng.

Một kịch bản test Redis:

```text
Dedicated Redis test node
  maxmemory = 48 MiB
  maxmemory-policy = allkeys-lru
  persistence = disabled for short-lived test
  clients = only test harness
  traffic = controlled
```

Thực tế phải cấp đủ headroom cho Redis tự khởi động, protocol/connection buffers và overhead; nếu đặt `maxmemory` thấp hơn mức memory Redis đã sử dụng lúc idle, nhiều write sẽ lỗi ngay, không tạo phép đo hữu ích.

### Vì sao không dùng Redis production?

- Eviction có thể xóa cache entries của tenant khác.
- Memory pressure có thể tăng latency/failover.
- `CONFIG SET` có thể thay behavior cả ứng dụng.
- `FLUSHALL`/`FLUSHDB` là thao tác hủy data.
- Benchmark traffic có thể vượt connection/network budget.

**Isolation là yêu cầu an toàn của phép thử**, không phải bước tối ưu tùy chọn.

## 23. Cấu hình Redis riêng cho test

Ví dụ command chạy trên **một Redis test node chỉ phục vụ bài test**, không phải hướng dẫn thao tác production:

```bash
redis-server \
  --port 6379 \
  --maxmemory 48mb \
  --maxmemory-policy allkeys-lru \
  --save "" \
  --appendonly no
```

Giá trị `48mb` chỉ là ví dụ và có thể cần tăng tùy Redis version/baseline. Nếu dùng Testcontainers, triển khai có thể cấu hình Redis container theo command trên; test phải kết nối vào port container được ánh xạ, không assume localhost:6379 luôn là instance test.

### Metadata cần ghi vào test report

```text
Redis version
maxmemory
maxmemory-policy
maxmemory-samples, nếu khác mặc định
persistence / replication mode
number of nodes (standalone vs Cluster)
maxmemory used / baseline
test payload size distribution
total keys/commands
concurrency and duration
evicted_keys delta
write error/timeout counts
```

Nếu không ghi environment, một pass trên Redis standalone có thể bị hiểu sai thành bảo đảm cho Cluster với nhiều shard và failover.

## 24. Redis: thiết kế test gây eviction bằng byte pressure

Một quy trình khái niệm:

```text
1. Start dedicated Redis with maxmemory and allkeys-lru.
2. Wait until healthy; record INFO memory/stats baseline.
3. Insert stable-size random/incompressible-ish payloads
   under test-prefixed keys until memory pressure occurs.
4. Continue inserts with bounded iteration count.
5. Read INFO stats again.
6. Verify evicted_keys increased under pressure,
   while Redis remained available for permitted operations.
7. Check GET for any absent entry causes cache-aside source reload.
8. Verify values loaded from source have correct tenant/revision.
9. Assert memory/eviction behavior with tolerances,
   not exact victim order.
10. Stop and dispose isolated Redis test instance.
```

**Không sử dụng vòng lặp vô hạn “ghi tới khi Redis chết”.** Đặt tối đa số key, bytes, thời gian và lỗi, tránh test treo trong CI.

### Payload phải được kiểm soát

Nếu dùng chuỗi trùng lặp đơn giản hoặc object serialization khác production, memory pressure không đại diện. Với Redis, string overhead + key length + allocator fragmentation ảnh hưởng tiêu thụ RAM. Tốt nhất tạo payload kích thước xác định và đo **`INFO memory` thực**, không chỉ lấy `N × payload bytes` làm true memory.

## 25. Redis: chỉ số xác nhận eviction thật

Đọc các số liệu có thể gồm:

```bash
redis-cli INFO memory
redis-cli INFO stats
redis-cli INFO keyspace
```

Các field cần quan tâm tùy Redis version:

- `used_memory`, `used_memory_peak`.
- `maxmemory` và `maxmemory_policy`.
- `mem_fragmentation_ratio`/allocator stats khi phù hợp.
- `evicted_keys` — counter số keys bị evict.
- `expired_keys` — counter keys expired.
- `keyspace_hits`/`keyspace_misses` — thống kê server lookups, không phải application hit ratio.
- `rejected_connections` hoặc OOM command errors nếu instrument.
- Các stats theo cache region tại client vì Redis server không tự biết business region.

### Kiểm đúng hiệu số

Đối với một test cô lập, đo:

\[
E_{\text{test}}=
evicted\_keys_{\text{after}}-
evicted\_keys_{\text{before}}
\]

Không assert `evicted_keys == N` nếu Redis test process đã chạy trước đó. Đồng thời kiểm TTL đã đủ dài để `expired_keys` không chiếm phần lớn missing keys.

**`evicted_keys` là tổng theo Redis server**, không được dùng như số eviction riêng một tenant/region khi chúng cùng backend.

## 26. Test từng `maxmemory-policy`, không suy từ một policy

| Kịch bản | Dự kiến | Điểm kiểm |
| --- | --- | --- |
| `allkeys-lru` | Key có thể evict khi pressure | Evicted keys tăng, không assert exact LRU order |
| `allkeys-lfu` | Frequency-aware retention gần đúng | Hit/load metrics theo hot/cold workload |
| `volatile-lru` | Chỉ keys có TTL là candidates | Nếu thiếu đủ candidates, writes có thể lỗi |
| `volatile-ttl` | Ưu tiên TTL gần hết hơn trong candidate set | Không dùng order tuyệt đối làm assertion |
| `noeviction` | Không chọn key để eviction do policy | Write cần thêm memory có thể trả lỗi |
| Oversized object | Một write vượt khả năng bộ nhớ | API phân loại error/admission đúng |
| Redis Cluster | Một shard đầy trước shard khác | Quan sát per-shard pressure/failure |

Không nhất thiết chạy mọi policy trong mọi CI build. Chọn **policy production**, các policies liên quan migration và một test `noeviction` để xác minh ứng dụng không nhầm OOM write error thành miss/success.

## 27. `noeviction`: kiểm lỗi ghi, không trông chờ key biến mất

Với Redis `maxmemory-policy noeviction`, khi memory pressure không còn chỗ cho write cần cấp phát, một số commands có thể bị từ chối với lỗi kiểu OOM.

### Test đúng cần chứng minh

```text
Given dedicated Redis with noeviction and small maxmemory
When filling cache until SET requires more memory than allowed
Then cache write operation reports an error
And error is NOT classified as GET MISS or domain NOT_FOUND
And authoritative source value remains correct
And API chooses explicit best-effort/degraded policy
And no infinite retry loop starts
```

Lưu ý:

- Một số commands có thể vẫn được phép trong trạng thái full nếu không cần thêm bộ nhớ.
- GET các key còn tồn tại vẫn có thể thành công.
- Redis memory usage có overhead/allocations, nên không assert chính xác key thứ mấy gây OOM.
- Có thể phải giới hạn memory headroom/điều chỉnh payload size để gây OOM ổn định.
- Nếu Redis dùng làm lock/session/consistency marker, write error có thể **không được phép bỏ qua** như ordinary cache PUT.

**Cache WRITE error không phải capacity eviction** và càng không phải nguồn dữ liệu biến mất.

## 28. Test `volatile-*` khi có và không có TTL

Một Redis test instance với policy `volatile-lru`:

```text
Key A: SET A value       (không TTL)
Key B: SET B value EX 60
Key C: SET C value EX 60
Memory pressure...
```

Khi cần eviction, **chỉ B/C thuộc tập candidates** theo chính sách volatile, còn A không thuộc candidates vì không có expiry. Nếu mọi key trong instance đều không có TTL, policy volatile có thể **không tìm được key để evict** và write cần memory mới trả lỗi.

Những điều cần kiểm:

- TTL ở keys cacheable thực sự được đặt.
- Những keys không TTL có chủ đích có thể chiếm phần lớn RAM, làm eviction không giải quyết đủ.
- Expiration trong test không vượt quá thời gian chạy (hoặc đo riêng).
- Không assert cụ thể B hay C sẽ bị evict trước.
- Application không âm thầm đổi policy khi deploy.
- Cache PUT error có đường degrade theo nghiệp vụ.

### Một bẫy phổ biến

Team chọn `volatile-lru` vì nghĩ “mọi key đều tự có TTL”. Nếu một cache region ghi `SET` không có `EX`, các keys đó **không tham gia eviction**, dẫn tới write failures ngay cả khi Redis chứa nhiều entry. Test phải cố ý tạo cả key có TTL và không TTL để lộ vấn đề.

## 29. Test cache-aside sau Redis eviction

Dù Redis GET sau eviction trả nil hợp lệ, source loader phải:

- Kiểm authorization và tenant scope trước lookup/fallback.
- Giới hạn concurrency/QPS.
- Đọc đúng nguồn authoritative/read model theo consistency policy.
- Phân biệt `FOUND`, `NOT_FOUND`, `SOURCE_UNAVAILABLE`.
- Cache lại value nếu policy/admission/TTL cho phép.
- Không reset source hard freshness deadline khi promote L2→L1.
- Không tạo negative result từ Redis timeout hoặc OOM write error.
- Có single-flight ở key hot để tránh stampede.

### Một integration assertion

```text
Given Redis key K was evicted due to memory pressure
And PostgreSQL source has ProductCard(tenant=A, id=42, rev=9)
When authorized tenant A calls GET K
Then Redis GET yields MISS (not network error)
And source loader returns rev9 exactly
And API responds with rev9
And cache PUT may succeed or be rejected by capacity policy
And no value from tenant B is ever served
```

**Không bắt buộc `SET` cache lại thành công** nếu Redis đang full/noeviction; người dùng vẫn có thể nhận source value hợp lệ khi cache chỉ là best-effort optimization.

## 30. Spring Cache: nơi đặt cấu hình dung lượng và cách kiểm thử

Spring `@Cacheable` là **abstraction**. Nó không tự chọn eviction policy; policy đến từ provider và cách cấu hình manager.

### Caffeine-backed cache

```java
import com.github.benmanes.caffeine.cache.Caffeine;
import org.springframework.cache.CacheManager;
import org.springframework.cache.caffeine.CaffeineCacheManager;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class LocalCacheConfig {
    @Bean("localCacheManager")
    CacheManager localCacheManager() {
        CaffeineCacheManager manager = new CaffeineCacheManager();
        manager.setCaffeine(
            Caffeine.newBuilder()
                .maximumSize(1_000)
                .expireAfterWrite(java.time.Duration.ofSeconds(60))
                .recordStats()
        );
        return manager;
    }
}
```

### Cached reader

```java
@Cacheable(
    cacheManager = "localCacheManager",
    cacheNames = "productCard",
    key = "#p0.tenantId().toString() + ':' + #p0.productId().toString()"
)
public ProductCard read(ProductKey query) {
    return repository.load(query);
}
```

Đây là **đoạn minh họa cần class/imports/dependencies thực tế**. Đừng tự suy rằng code trên đã bảo vệ tenant-level authorization: phải kiểm quyền ở façade luôn chạy trước hit, và nếu representation theo user/view thì bổ sung scope vào key.

### Điều cần test

- Bean thực tế được Spring inject đúng `CacheManager`.
- `@Cacheable` được gọi qua Spring proxy, không self-invocation.
- Dung lượng đúng cấu hình region/provider.
- Khi miss do eviction, repository loader được gọi.
- Nếu manager có nhiều cache names, policies được áp như dự định.
- Không giả có L1/L2 chỉ vì hai `CacheManager` tồn tại.

## 31. RedisCacheManager không tự cấu hình Redis server `maxmemory`

Trong Spring Data Redis, `RedisCacheManager` có thể cấu hình:

- Cache name/prefix.
- Serializer.
- TTL/time-to-idle support tùy version/commands.
- Null caching policy.
- Transaction awareness/behavior tùy configuration.

Nhưng `maxmemory` và `maxmemory-policy` là **Redis server settings**, không phải một annotation của `@Cacheable`.

Vì vậy, một unit test dùng `RedisCacheManager` với TTL=60s **không chứng minh** Redis sẽ evict theo LRU khi RAM đầy. Phải có integration test với dedicated Redis instance chạy đúng policy/config.

### Không dùng `@CacheEvict` làm test eviction theo dung lượng

`@CacheEvict` là **explicit invalidation**. Nếu test gọi annotation này rồi thấy key biến mất, nó chỉ chứng minh eviction API/application path hoạt động, **không** chứng minh capacity eviction khi `maxmemory` pressure.

## 32. Redis Cluster: test khi một shard đầy trước shard khác

Một Redis Cluster có nhiều slot/shards. Dù tổng memory toàn cụm còn chỗ, một node có thể:

- Chứa tập hot keys không đều.
- Bị pressure do hash tags quá rộng.
- Evict nhiều hơn các node khác.
- Gặp write errors nếu policy `noeviction`.
- Có latency tăng, failover, reconnect/redirects.

**Redis maxmemory được áp theo node/instance**, không phải một bucket RAM chung tự động cân bằng mọi key.

### Kịch bản kiểm thử

```text
Cluster gồm nhiều shard thử nghiệm
1. Chọn key tags hợp lệ để phân bố có kiểm soát.
2. Ghi workloads theo từng slot/shard.
3. Theo dõi used_memory, evicted_keys per shard.
4. Đo source fallback theo cache region.
5. Đổi traffic để một shard chịu phần lớn hot keys.
6. Xác minh error/miss classification và retry bounded.
7. Reshard có kiểm soát; không giả source value sai vì MOVED/ASK.
```

Không dùng `{tenant-A}` cho toàn bộ hàng triệu keys nếu hậu quả là dồn mọi hoạt động vào một slot nóng; hash tag phục vụ co-location cho multi-key operations, **không phải security boundary hay cơ chế đảm bảo cân bằng tải**.

## 33. Eviction không làm mất nguồn dữ liệu có thẩm quyền

Cache-aside đúng thiết kế:

```mermaid
flowchart TD
    REQ[Authorized read] --> CACHE{Cache contains usable value?}
    CACHE -->|Yes| HIT[Return value]
    CACHE -->|No: eviction/miss| B[Bounded source loader]
    B --> DB[(Authoritative PostgreSQL)]
    DB --> RES[Validate tenant, revision, freshness]
    RES --> PUT{Safe to cache?}
    PUT -->|Yes| W[Best-effort cache put]
    PUT -->|No| SKIP[Skip cache admission]
    W --> RET[Return source result]
    SKIP --> RET
```

Một entry bị eviction chỉ khiến **đường tối ưu hóa** không còn value. Nó **không được làm biến mất product, order hoặc số dư** vốn tồn tại trong nguồn.

Những assertion quan trọng:

- Redis GET sau eviction có thể trả MISS, nhưng nguồn vẫn trả `FOUND`.
- Không dùng Redis counter bị eviction làm giá trị 0 cho báo cáo chính xác.
- Source result phải được kiểm authorization, tenant, revision.
- Redis SET có thể thất bại khi full, nhưng chính sách cache best-effort vẫn có thể trả source result.
- Nếu không có source capacity thì trả degraded/503 theo nghiệp vụ, **không trả NOT_FOUND giả**.
- Không dùng stale value vượt hard deadline chỉ vì cache không đủ capacity để reload.

**Một cache eviction đúng phải bảo toàn khả năng tái dựng kết quả**, trừ khi ứng dụng đã cố ý dùng nó như một state store — trường hợp đó cần hợp đồng durability khác và không thuộc cache-aside đơn giản.

## 34. Test không khôi phục value cũ sau khi nguồn đã thay đổi

Timeline:

```text
T0  Redis cache Product p42, sourceRevision=8.
T1  Redis evicts p42 vì maxmemory.
T2  PostgreSQL updates Product p42 -> sourceRevision=9.
T3  Reader requests p42.
```

Kỳ vọng:

- Reader MISS ở Redis.
- Source trả revision 9.
- Cache PUT lưu revision 9 nếu policy cho phép.
- User nhận đúng revision 9.
- Không được “phục hồi” revision 8 từ một side map/outdated local fallback.

Thử cùng kịch bản khi Caffeine L1 vẫn còn revision 8. Nếu request yêu cầu `minRevision=9` hoặc business hard deadline đã qua, L1 hit vật lý **không được coi là usable hit**.

### Vì sao kịch bản quan trọng?

Eviction có thể làm lộ lỗi cache-aside mà cache ấm thường che: query nguồn không dùng đúng tenant, replica lag, hoặc fallback tự dùng stale backup. Một bài test capacity tốt phải kiểm cả **correctness on reload**.

## 35. Test stale fill khi eviction và writer xen kẽ

```mermaid
sequenceDiagram
    participant A as Reader A
    participant DB as PostgreSQL
    participant W as Writer
    participant C as Redis
    A->>DB: Load Product rev8 after cache miss
    DB-->>A: rev8
    W->>DB: Update Product rev9; COMMIT
    W->>C: Invalidate/bump generation rev9
    A->>C: PUT rev8 đến muộn
    Note over C: Candidate cũ có thể hồi sinh
```

Điều cần test:

1. Cho reader A pause trước cache PUT bằng latch.
2. Cho writer commit revision 9.
3. Invalidation/generation rev9 được áp dụng.
4. Cho A tiếp tục PUT rev8.
5. Reader B yêu cầu revision ≥9.
6. Assert không nhận rev8 như valid value.

Không thể giải quyết bằng `maximumSize` hay TTL ngắn đơn thuần. Cần **version-aware put**, revision floor/tombstone, generation key hoặc kiểm nguồn khi yêu cầu.

**Eviction và invalidation có thể tạo cùng dấu hiệu MISS, nhưng semantics của revision vẫn phải được bảo vệ.**

## 36. Test hot-key stampede sau eviction

Giả sử một key được đọc **5.000 lần/giây** và nguồn cần **400 ms** để nạp. Khi key bị evict, số request đến trong thời gian load khoảng:

\[
N=5.000\times0{,}4=2.000\text{ arrivals}
\]

Nếu mỗi request mở một SQL query, nguồn có thể bị 2.000 queries đồng thời cho **cùng một value**. Để bảo vệ:

- Caffeine `get(key, loader)` có thể coalesce same-key load trong phạm vi **một cache/JVM**.
- Redis L2 chia sẻ value giữa JVM sau khi một put thành công.
- Nếu cần, thêm coordinator/coalescing toàn cụm có deadline.
- Source bulkhead giới hạn concurrent loads.
- Follower wait phải có timeout.
- Sau leader lỗi, followers không retry đồng loạt.
- Cache write thất bại vì Redis full không được làm leader load vô hạn.

### Test cần đo ba số khác nhau

```text
2.000 request arrivals
1-20 or more logical leaders (phụ thuộc number of JVM/key)
physical DB query attempts actually executed
```

**Không gắn nhãn “đã chống stampede” chỉ vì trong một unit test một JVM có đúng một loader**. Integration/load test nhiều replicas mới cho biết nguồn thật có được bảo vệ không.

## 37. Kiểm thử concurrent same-key load với Caffeine

Một kịch bản dùng barrier:

```java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

// Đặt trong JUnit test và bổ sung imports/assertions.
Cache<String, String> cache = Caffeine.newBuilder()
    .maximumSize(2)
    .build();

AtomicInteger sourceLoads = new AtomicInteger();
CountDownLatch loaderEntered = new CountDownLatch(1);
CountDownLatch allowLoaderToReturn = new CountDownLatch(1);

var pool = Executors.newFixedThreadPool(8);
try {
    var tasks = new java.util.ArrayList<
        java.util.concurrent.Future<String>>();

    for (int i = 0; i < 8; i++) {
        tasks.add(pool.submit(() ->
            cache.get("hot-product", key -> {
                sourceLoads.incrementAndGet();
                loaderEntered.countDown();

                try {
                    if (!allowLoaderToReturn.await(
                            2, TimeUnit.SECONDS)) {
                        throw new IllegalStateException("test timeout");
                    }
                } catch (InterruptedException ex) {
                    Thread.currentThread().interrupt();
                    throw new RuntimeException(ex);
                }
                return "authoritative-value";
            })
        ));
    }

    assertTrue(loaderEntered.await(2, TimeUnit.SECONDS));
    allowLoaderToReturn.countDown();

    for (var result : tasks) {
        assertEquals("authoritative-value",
                     result.get(2, TimeUnit.SECONDS));
    }

    assertEquals(1, sourceLoads.get());
} finally {
    allowLoaderToReturn.countDown();
    pool.shutdownNow();
}
```

Khi các calls đồng thời có cùng key trong **một native Caffeine cache instance**, `Cache.get(key, mappingFunction)` có cơ chế atomically compute-if-absent per key theo provider contract. Test trên minh họa việc quan sát cùng một load. Cần kiểm cả error/timeout path, trong đó followers có thể nhận lỗi rồi retry.

**Đừng suy từ test này rằng 20 JVM dùng cùng một Redis L2 tự có global single-flight**.

## 38. Test overload khi một hot key liên tục bị evict

Một số keys bị đọc rất nhiều nhưng có payload lớn hoặc bị các key mới đẩy ra liên tục. Hành vi:

```text
hot K miss
-> source load 400ms
-> cache PUT K
-> capacity pressure evicts K nhanh
-> next request miss
-> source load 400ms
...
```

Nếu giá trị `K` quá lớn để cache giữ, hệ thống có thể ở trạng thái **permanent miss**.

Một workload test:

1. Đặt `maximumWeight`/Redis RAM nhỏ hơn bộ hot set.
2. Cho 1–5 keys hot và nhiều cold keys.
3. Đo source loads/s theo từng nhóm key mà không phơi raw ID trong metric.
4. Kiểm p95/p99, DB inflight, queue wait, eviction rate.
5. Thử precompute, admission control hoặc tách cache region.
6. Kiểm tổng chi phí, không chỉ hit rate.
7. Không làm fallback loader phát sinh memory spike khi value lớn.

**Hệ thống có thể “evict đúng policy” nhưng vẫn thất bại về SLO tải nguồn.** Kiểm thử phải bộc lộ rủi ro đó.

## 39. Test admission: không phải mọi cache miss nên tạo entry

Một query gần như chỉ đọc một lần:

```text
GET /reports?from=arbitrary&to=arbitrary&filter=arbitrary
```

có thể tạo vô số keys hiếm dùng. Nếu cache tất cả result, chúng có thể đẩy các hot keys ra.

Bài test admission cần so sánh:

- **Always-admit** mọi candidate.
- **Admission theo frequency/size/cost**.
- **Bypass** payload vượt limit hoặc truy vấn rất hiếm.
- **Region quota** theo loại workload/tenant.
- **Precomputed hot reports** thay vì query tùy ý.

### Không nhầm admission rejection với eviction

- **Candidate không được nhận:** không nhất thiết có một resident entry bị loại.
- **Eviction một resident entry:** giải phóng capacity đã dùng.
- **Cache PUT error:** operation backend thất bại.

Một provider có thể không expose đầy đủ ba sự kiện ở cùng API. Khi thiết kế metric, ghi rõ phần nào là **application-level admission**, phần nào là **provider eviction**, và phần nào chỉ suy từ missing key.

## 40. Test cold-start và rolling deployment

Khi nhiều Spring Boot JVM restart:

```text
Before deploy:
    mỗi JVM Caffeine hot cache
After restart:
    L1 entries = 0
    Redis L2 có thể vẫn ấm
```

Đây là **cache miss do cold start**, không phải capacity eviction; nhưng hậu quả nguồn có thể giống một đợt eviction lớn.

Test:

1. Warm L1/L2 với workload ổn định.
2. Restart lần lượt các JVM giả lập rolling deployment.
3. Đo L1 miss burst và Redis L2 requests.
4. Chạy một lần Redis L2 healthy, một lần L2 ở memory pressure.
5. Kiểm DB fallback budget và p99.
6. Thử prewarm hot keys có giới hạn.
7. Kiểm quyền/tenant/version sau khi namespace đổi.
8. Không cố warm **toàn bộ keyspace** tạo stampede mới.

**Tách metrics `cold_start` và `capacity_eviction` trong nguồn quan sát** để đội vận hành biết phải sửa rollout hay resize cache.

## 41. Test eviction kết hợp TTL và refresh

Một Caffeine cache có:

```text
maximumSize = 10.000
expireAfterWrite = 60s
refreshAfterWrite = 20s
```

Các cơ chế này tạo nhiều trạng thái:

- Entry còn sống nhưng đến mốc refresh.
- Refresh đang chạy, value cũ có thể được phục vụ theo provider/policy.
- Entry bị evict trong khi refresh đang chạy.
- Refresh lỗi vì source unavailable.
- Key hết hạn trước khi refresh hoàn tất.
- Reader có minRevision nên không được dùng bản cũ dù physical hit.
- Redis L2 promotion giữ `hardExpiresAt` nguồn cũ.

### Test ma trận thời gian

| Thời điểm | Sự kiện | Assertion |
| --- | --- | --- |
| T0 | Put rev1 | HIT hợp lệ |
| T+20s | Refresh eligible | Loader start theo provider semantics |
| T+21s | Capacity pressure | Key có thể bị evict |
| T+22s | Source updated rev2 | Future reload phải chấp nhận version guard |
| T+30s | Old refresh completes rev1 | Không ghi lùi nếu contract yêu cầu |
| T+60s | Hard deadline rev1 | Không trả rev1 như usable hit |
| T+65s | Redis timeout | Fallback/503 đúng policy |

Không kỳ vọng mọi thư viện có cùng refresh behavior. **Caffeine `refreshAfterWrite` chỉ có ý nghĩa đầy đủ với dạng loading cache/cơ chế refresh phù hợp; không tự tạo một background refresh cho mọi entry trong cache thường**.

## 42. Test eviction của negative cache

Một cache có thể lưu:

```text
Product p-42 -> NOT_FOUND
(validatedAt=T0, negativeTTL=5s)
```

Khi bị capacity eviction, lần đọc tiếp theo phải truy vấn nguồn, không được giữ `NOT_FOUND` dưới một state ngoài cache không có hạn. Tình huống:

```text
T0  source p42 absent -> cache negative
T1  negative entry evicted
T2  source p42 created
T3  request p42
```

Đúng:

- Cache miss ở T3.
- Source trả FOUND.
- Cache có thể lưu positive entry.
- Không trả 404 dựa vào kết quả âm đã bị evict.
- Không phân loại Redis timeout thành negative cache.

**Positive, negative, zero/empty và unavailable có semantics khác**. Capacity eviction chỉ làm mất một bản sao của outcome, không làm nguồn chuyển sang trạng thái khác.

## 43. Test số 0 và collection rỗng dưới áp lực bộ nhớ

Một kết quả:

```json
{"paidOrderCount":0,"orders":[]}
```

có thể là **business value hợp lệ**, không phải cache miss. Sau eviction, loader có thể tính lại vẫn ra 0. Test nên xác minh:

```text
Before eviction:
  GET K -> HIT(value=0)

After eviction:
  GET K -> MISS -> source FOUND(value=0)

Under Redis timeout:
  GET K -> CACHE_UNAVAILABLE
  NOT auto substitute value=0
```

Nếu ứng dụng dùng `if (!count)` hoặc `if (list.isEmpty())` để quyết định miss, bài test này giúp phát hiện lỗi. **Cache hit/miss là trạng thái lookup**, không được suy từ truthiness của value.

## 44. Test tính cô lập tenant khi Redis chứa nhiều khách hàng

Một cụm Redis dùng chung có thể gặp:

```text
Tenant A: 50.000 key mới/s do một chiến dịch lớn
Tenant B: 500 key hot, đọc thường xuyên
Redis maxmemory đạt giới hạn
```

Theo allkeys policy, keys B cũng có thể bị evict dù B không tạo áp lực dung lượng. **Cách partition key theo tenant không tự bảo đảm quota hoặc fairness của RAM**.

Test:

1. Warm cache của tenant B và ghi nhận hit rate/latency.
2. Tạo churn của A trong isolated environment.
3. Đo B cache hit, eviction/miss, source loads, p99.
4. Xác minh B không nhận data A (scope isolation).
5. Thử quotas/admission/region separation/capacity scaling.
6. Nếu business SLO yêu cầu fairness, đặt ngưỡng theo từng class tenant, không tạo Prometheus label per tenant vô hạn.
7. Khi nguồn bị quá tải, prioritization không được bỏ authorization.

### Hai loại cách ly

- **Dữ liệu:** key/value không bị trộn (bắt buộc bảo mật).
- **Tài nguyên:** một tenant không làm cạn RAM/QPS của tenant khác quá mức cho phép (yêu cầu SLO/capacity).

Hai mục tiêu này khác nhau; một test cross-tenant cần kiểm cả **correctness** và **noisy-neighbor performance**.

## 45. Test cache key cardinality và working-set growth

Một dashboard key gồm:

```text
tenant × merchant × date × currency × channel
```

Nếu có:

```text
100 tenants
50 merchants per tenant
7 days
3 currencies
4 channels
```

Số kết hợp tối đa:

\[
100\times50\times7\times3\times4=420.000
\]

Chưa kể filter động, view version, pagination và negative keys.

Giả sử mỗi value logical payload 2 KiB:

\[
420.000\times2\text{ KiB}
=840.000\text{ KiB}
\approx820{,}3\text{ MiB}
\]

Đây **chưa tính key/metadata/allocator/replicas**. Nếu chỉ có 128 MiB RAM Redis hữu dụng, không thể giữ mọi tổ hợp. Test nên mô phỏng **working set thật** và kiểm hit rate/evictions qua các ngân sách dung lượng khác nhau.

### Bài toán đầu tư cache

Một region có nhiều unique keys, mỗi key đọc một lần/ngày có thể tiêu RAM hơn giá trị nó tạo ra. Thay vì giữ từng query result, cân nhắc materialized daily buckets/aggregates có reuse tốt hơn.

## 46. Tạo biểu đồ hit rate theo capacity

Một capacity experiment có thể dùng các mức:

| Redis memory budget minh họa | Hit rate đo được | Source loads/s | p99 API | Evictions/s |
| --- | ---: | ---: | ---: | ---: |
| 32 MiB | 70% | 900 | 400 ms | 2.000 |
| 64 MiB | 85% | 450 | 260 ms | 900 |
| 128 MiB | 94% | 180 | 160 ms | 230 |
| 256 MiB | 95% | 150 | 155 ms | 60 |
| 512 MiB | 95,2% | 144 | 154 ms | 10 |

**Các số trong bảng hoàn toàn giả định** để minh họa phương pháp. Chúng cho thấy **điểm lợi ích biên giảm dần**: từ 128 lên 256 MiB có thể không đáng gấp đôi chi phí nếu SLO đã đạt; từ 64 lên 128 MiB có thể giảm đáng kể nguồn.

### Bài kiểm thử cần giữ cố định

- Cùng key popularity distribution.
- Cùng payload sizes.
- Cùng QPS/concurrency.
- Cùng TTL và invalidation.
- Cùng Redis version/policy.
- Cùng số app instances/source capacity.
- Ghi warmup vs steady state riêng.
- So percentiles và confidence intervals nếu có biến thiên.

**Đừng so hai capacity mức khác nhau nhưng traffic/key distribution cũng khác nhau** rồi kết luận nguyên nhân là memory.

## 47. Công thức estimated memory và headroom

Một mô hình đơn giản:

\[
M_{\text{logical}}=N_{\text{entries}}\times
(\bar S_{\text{key}}+\bar S_{\text{value}}+
\bar S_{\text{overhead}})
\]

Nhưng trên Redis/JVM, overhead/fragmentation không hằng số; cần đo.

Nếu Redis instance hiện dùng `used_memory=6 GiB` với `maxmemory=8 GiB`:

\[
\text{Nominal headroom}=8-6=2\text{ GiB}
\]

Không phải có thể thoải mái ghi thêm đúng 2 GiB payload vì:

- Per-key overhead/allocator fragmentation.
- Temporary allocations cho serialization/copy.
- Replication buffers/persistence overhead tùy config.
- Một số memory allocations có accounting khác nhau theo Redis/version.
- Node skew trong Cluster.
- Khả năng burst traffic tạo thêm keys đột ngột.

### Điều kiện test headroom

Đo `used_memory`, `used_memory_peak`, fragmentation, evicted_keys và write errors khi tăng workload đến ngưỡng thiết kế, **không chỉ tính toán trên payload**.

**Dung lượng dự phòng cần dựa trên workload tăng trưởng, failover và an toàn vận hành**, không phải một tỷ lệ tùy ý áp cho mọi môi trường.

## 48. Metrics phân biệt SIZE, EXPIRED, EXPLICIT và OOM

Một bộ metrics gợi ý:

| Metric | Đơn vị | Mục đích |
| --- | --- | --- |
| `cache_eviction_total{tier,region,cause}` | Counter | Capacity vs expiration nếu provider phân loại |
| `cache_eviction_weight_total` | Counter logical weight | Weight bị loại nếu API hỗ trợ |
| `cache_lookup_total{outcome}` | Counter | Hit/miss/error/invalid |
| `cache_admission_rejected_total{reason}` | Counter | Oversize/low-reuse bypass |
| `cache_put_total{outcome}` | Counter | Redis OOM/write error vs success |
| `cache_entries` | Gauge | Caffeine retained entries |
| `cache_weight_estimated` | Gauge | Logical weight theo app |
| `redis_used_memory_bytes` | Gauge | Backend RAM |
| `redis_evicted_keys_total` | Counter | Redis server evictions |
| `redis_expired_keys_total` | Counter | Redis server expirations |
| `redis_memory_fragmentation_ratio` | Gauge | Theo dõi allocator/fragmentation |
| `source_load_started_total` | Counter | Actual leaders tải nguồn |
| `source_attempt_started_total` | Counter | Actual DB/HTTP physical attempts |
| `source_inflight` | Gauge | Concurrency nguồn |
| `source_bulkhead_rejected_total` | Counter | Bảo vệ nguồn |
| `cache_reload_duration_seconds` | Histogram | p95/p99 reload sau MISS |
| `cache_stale_write_rejected_total` | Counter | Version guard |
| `cache_invalid_scope_total` | Counter | Security mismatch |
| `commit_to_visible_seconds` | Histogram | Freshness hậu cập nhật |

### Cảnh báo về double count

Caffeine provider evictionCount có thể đo khác với custom removal listener. **Không cộng hai counter thành tổng eviction** nếu chúng cùng đại diện cho một event. Redis server evictions không được cộng nguyên với Caffeine local evictions để suy một "số key business mất" duy nhất.

## 49. PromQL: theo dõi eviction rate và memory pressure

Giả sử Redis exporter cung cấp counter `redis_evicted_keys_total`:

```promql
sum by (instance) (
  rate(redis_evicted_keys_total[5m])
)
```

Phần trăm bộ nhớ Redis đang dùng theo bộ metric minh họa:

```promql
100 *
  redis_memory_used_bytes
  /
  clamp_min(redis_memory_max_bytes, 1)
```

Đây là **tên series phụ thuộc exporter**. `redis_memory_max_bytes` có thể không tồn tại hoặc bằng 0 khi không cấu hình giới hạn; phải kiểm đúng metrics được phát, loại instances không có maxmemory policy, và lưu ý `used_memory` có các thành phần accounting theo version.

### Một panel tốt kết hợp

- Redis memory usage % theo shard.
- Redis evicted keys/s và expired keys/s.
- L1 cache eviction count/weight.
- L1/L2 conditional hit/miss.
- Source actual QPS và p99.
- Redis GET/SET errors, đặc biệt OOM.
- API p99/503.
- Cache key cardinality và value size distribution.

**Eviction tăng không tự có nghĩa backend hỏng**; điều đáng lo là tác động lên source load, p99, correctness hoặc việc policy không đạt SLO.

## 50. Phân biệt eviction spike với Redis timeout

Một kịch bản:

```text
12:00 Redis memory đạt giới hạn.
12:01 evicted_keys/s tăng.
12:02 Redis GET vẫn thành công nhưng MISS nhiều.
12:03 PostgreSQL QPS tăng, pool wait dài.
12:04 API p99 tăng và 503 xuất hiện.
12:05 Redis SET có thể vẫn thành công với allkeys policy.
```

Ở đây nguồn ban đầu bị quá tải do **miss storm**, không nhất thiết vì Redis GET lỗi.

Một kịch bản khác:

```text
12:00 Redis networking timeout.
12:01 cache_get_error tăng.
12:02 CacheErrorHandler suppress errors.
12:03 mọi L1 miss được redirect xuống DB.
12:04 PostgreSQL QPS tăng mạnh.
```

Hai sự cố có triệu chứng API giống nhau nhưng biện pháp khác nhau:

- **Capacity pressure:** size/weight, eviction policy, admission, key churn, working set.
- **Backend timeout:** Redis connectivity, pool, routing, failover, circuit breaker.

**Không dùng một metric `cache_miss_total` chứa cả hai**; nếu làm vậy runbook sẽ không phân biệt được hướng xử lý.

## 51. Kiểm thử Caffeine + Redis L1/L2 sau eviction

```mermaid
flowchart TD
    R[Authorized request] --> K[Canonical scoped key]
    K --> L1[Caffeine L1]
    L1 -->|hit usable| O[Return value]
    L1 -->|capacity miss| L2[Redis L2]
    L2 -->|hit usable| P[Promote to L1]
    P --> O
    L2 -->|memory miss| SRC[Bounded source load]
    L2 -->|backend error| ERR[Degraded/limited source fallback]
    SRC --> DB[(PostgreSQL)]
    DB --> W[Conditional cache put]
    W --> O
```

Một matrix:

| L1 | L2 | Expected |
| --- | --- | --- |
| HIT fresh | Bất kỳ (không truy cập L2) | Trả nếu scope/version đúng |
| MISS capacity | HIT | Promote giữ hard deadline của nguồn |
| MISS capacity | MISS capacity | Source load có single-flight/bulkhead |
| HIT stale | L2 HIT fresh | Không giữ stale L1 thay fresh |
| MISS | L2 OOM SET failure sau source | Trả source value nếu best-effort |
| MISS | L2 GET timeout | CACHE_UNAVAILABLE, không giả miss |
| HIT revision thấp | L2 HIT thấp | Kiểm minRevision, có thể bypass source |
| MISS | L2 HIT tenant khác (do bug) | Security invalid, không trả |

**Hai `CacheManager` không tự là tiered cache**. Test trên chỉ có nghĩa nếu ứng dụng có adapter điều phối các tầng hoặc cấu trúc tự viết thực sự.

## 52. Kiểm thử bulkhead khi cả hai cache lạnh

Giả sử:

```text
16 JVM
Each local source semaphore: 8 permits
Source safe concurrent budget: 100
Redis L2 unavailable
Cold L1
```

Số concurrent source loads tối đa từ local semaphores:

\[
C_{\text{cluster}}\approx16\times8=128
\]

128 **vượt** budget 100. Đây là minh họa rằng local concurrency limit không phải global quota.

Một acceptance test:

```text
Given L1 cold and Redis L2 under capacity/error pressure
When 10.000 concurrent eligible read requests arrive
Then actual source in-flight stays within safe budget
And source queue length stays bounded
And follower waits have deadlines
And rejected requests are explicitly degraded
And Redis error is not turned into NOT_FOUND
```

Nếu dùng limiter per-JVM, phải cấu hình theo **số replicas tối đa** hoặc có coordinator/rate limit tại nguồn. Khi HPA tăng từ 16 lên 32 JVM, cần kiểm lại total concurrency budget.

## 53. Test Redis full cùng lúc với nguồn lỗi

Một bài chaos test:

```text
T0 Redis near maxmemory, L1 partly cold
T1 Increase unique keys to force eviction
T2 PostgreSQL source latency rises to 500ms
T3 2.000 hot-key requests arrive
T4 Redis SET may evict/write-fail depending on policy
```

Kỳ vọng:

1. No business 404/count=0 giả vì cache/source error.
2. Bounded fallback and retries.
3. No unbounded queues/executor growth.
4. Cache PUT error không làm retry source mutation gây side effects trùng.
5. Source deadline/circuit breaker observable.
6. Stale served chỉ khi trong hard freshness budget.
7. Khi giảm tải, system phục hồi dần, không cần flush all.
8. Metrics hiển thị eviction, MISS, source timeout và user 503 riêng.

**Thử nghiệm trong môi trường được phép và an toàn**, không tự tạo Redis memory exhaustion ở production.

## 54. Eviction và invalidation sau giao dịch: cùng mất key nhưng ý nghĩa khác

Giả sử writer:

```text
DB product rev9 COMMIT
Redis DEL product K
```

Nếu Redis `DEL` thành công, cache miss kế tiếp là **invalidation đúng**, không phải capacity eviction. Nếu `DEL` thất bại sau commit, cache có thể còn rev8, dù Redis chưa hề đụng maxmemory.

Do đó kiểm thử cần tách:

- `@CacheEvict` hoặc DEL path sau business write.
- Redis automatic eviction do memory pressure.
- TTL expiration.
- Cache refill after source update.
- Stale-fill races.
- Loss of revision floor/tombstone nếu bản floor cũng bị eviction.

**Không cho phép Redis capacity policy loại mất một key version floor/lock/dedup marker rồi coi hệ thống vẫn đảm bảo correctness** nếu những keys đó là thành phần giao thức consistency. Có thể phải dùng storage bền vững/region riêng hoặc rebuild/revalidation.

## 55. Các key không nên chịu eviction chung với dữ liệu best-effort

Một Redis instance có thể được dùng cho:

- ProductCard best-effort cache.
- Session/token state.
- Distributed lock/lease.
- Idempotency marker.
- Business counters.
- Permission-generation marker.

Nếu áp `allkeys-lru` lên tất cả cùng instance, **cả state quan trọng** có thể bị evict. Test capacity phải phát hiện rủi ro này, không chỉ đo hit ratio.

Hướng thiết kế:

1. Phân loại keys theo mức độ **có thể rebuild**.
2. Tách backend/instance/region của state cần durability/availability khác.
3. Không dựa vào Redis best-effort cache như nguồn duy nhất của payment/idempotency markers.
4. Cho permission checks fail-closed nếu không xác minh được quyền.
5. Có fencing/versioning khi distributed lock có thể hết hạn hoặc bị mất.
6. Thử eviction/failover để biết system xử lý khi marker không còn.
7. Tối ưu RAM cho best-effort keys nhưng không hi sinh correctness.

**Cacheability là thuộc tính nghiệp vụ, không phải “mọi thứ trong Redis đều được phép bị xóa”.**

## 56. Kiểm thử tính cô lập nguồn sau cache eviction

Một hệ thống đa tenant:

```text
Tenant A orderId=42
Tenant B orderId=42

Redis shared L2 evicts both keys during pressure.
Caffeine L1 for some JVM remains warm.
```

Test:

- Authorized tenant A reloads `tenant=A,orderId=42`.
- Authorized tenant B reloads `tenant=B,orderId=42`.
- Cache keys đúng scope ở cả L1 và L2.
- Source SQL luôn dùng `WHERE tenant_id=:authorizedTenant` hoặc DB RLS đúng.
- Một raw cached value của A không được trả cho B dù key collision xảy ra do bug.
- Negative NOT_FOUND của A không được dùng cho B.
- Source fallback thực hiện authorization trước loading.
- User bị revoke không được bypass vì L1 vẫn hit.
- Không log keys chứa PII khi báo eviction.

**Memory pressure không được làm nới lỏng authorization**. Một system chịu được eviction nhưng trả nhầm dữ liệu tenant là thất bại nghiêm trọng.

## 57. Benchmark: ổn định phân phối trước khi kết luận

Một benchmark nên có ba phase:

**Phase 1 — Warmup**

- Khởi động app/cache, load hot set có chọn lọc.
- Không trộn thời gian JIT/JVM cold start vào steady-state p99 nếu mục đích đo steady state.
- Ghi warmup source QPS và memory peak riêng.

**Phase 2 — Steady state**

- Duy trì key distribution, QPS và payload mix.
- Đo hit rate, evictions, p99, source loads, GC.
- Chạy đủ lâu để eviction/TTL/refresh ổn định.
- Không đặt toàn bộ test keys một lần rồi chỉ đo vài giây.

**Phase 3 — Pressure/burst/recovery**

- Tăng unique-key rate/size để ép capacity.
- Quan sát eviction spike, hot-key loss, source backpressure.
- Giảm tải về baseline và đo recovery time.
- Xem cache có phục hồi hit rate và p99 không.
- Kiểm stale-fill/revisions trong lúc warmup lại.

### Báo cáo phải nêu điều kiện

```text
CPU/RAM per JVM
Redis version, maxmemory, policy, nodes/shards
Caffeine version, maxSize/maxWeight
Payload distribution and key locality
Concurrency and QPS per phase
TTL, refresh, invalidation rate
Source query latency/capacity
Statistics sample/window duration
Confidence intervals when comparing variants
```

**Nếu không có mô tả workload, một hit rate 95% không đủ để so hai cấu hình.**

## 58. Bài toán định lượng: tỷ lệ miss và tải nguồn

Một hệ thống có:

```text
QPS API đủ điều kiện cache = 30.000/s
Caffeine L1 hit rate = 80%
Redis L2 conditional hit rate = 90% trên L1 misses
Source safe budget = 500 physical queries/s
```

Khi mọi tầng ổn định:

\[
Q_{L2}=30.000\times0{,}20=6.000/s
\]

\[
Q_{source}=6.000\times0{,}10=600/s
\]

**Ngay trong trạng thái bình thường, 600 queries/s đã vượt source safe budget 500/s.** Không được chờ tới Redis eviction storm mới phát hiện sai cấu hình. Muốn đạt budget:

\[
(1-H_{L1})(1-H_{L2})\le\frac{500}{30.000}
\]

\[
(1-H_{L1})(1-H_{L2})\le0{,}01667
\]

Nếu L1 giữ 80%, L2 conditional hit cần:

\[
1-H_{L2}\le\frac{500}{30.000\times0{,}20}=0{,}08333
\]

\[
H_{L2}\ge91{,}67\%
\]

Giả định ở đây **mỗi request đi tới source tương đương một physical query**, không tính coalescing/retry/multi-query. Trong hệ thống thật phải đo actual source attempts.

### Khi Redis bị eviction làm L2 hit giảm còn 60%

\[
Q_{\text{source candidates}}=6.000(1-0{,}60)=2.400/s
\]

Tăng **gấp 4 lần** baseline 600/s và **4,8 lần** budget 500/s. Test cần xác nhận bulkhead/rejection/coalescing chặn thực tế DB vượt ngưỡng, không chỉ cho thấy cache vẫn trả GET nil bình thường.

## 59. Bài toán dung lượng Caffeine trong 20 JVM

Giả sử:

```text
20 Spring Boot JVM
Local Caffeine per JVM retains 5.000 hot entries
Average measured resident footprint per entry = 3 KiB
Redis shared L2 contains 50.000 entries
Average measured Redis footprint per entry = 4 KiB
```

Ước lượng resident data ở L1:

\[
M_{L1}=20\times5.000\times3\text{ KiB}
=300.000\text{ KiB}
\approx292{,}97\text{ MiB}
\]

L2:

\[
M_{L2}=50.000\times4\text{ KiB}
=200.000\text{ KiB}
\approx195{,}31\text{ MiB}
\]

Các con số **đã giả định footprint đo được** cho mỗi entry, không phải chỉ payload. Vẫn cần thêm peak allocations, replication, memory fragmentation, capacity headroom và other services/regions.

### Điều cần test khi autoscale

Nếu tăng từ 20 lên 40 JVM, tổng L1 footprint có thể tăng gần gấp đôi với cùng hot set/instance. Redis L2 vẫn shared nhưng load cũng tăng theo connection/client concurrency. **Giảm L2 traffic bằng L1 có chi phí RAM nhân theo replicas**.

## 60. Ma trận kiểm thử chấp nhận theo failure mode

| ID | Kịch bản | Expected |
| --- | --- | --- |
| 01 | Caffeine count limit 3, put 20 keys | Sau cleanup, retained entries ≤3 |
| 02 | Caffeine weight limit, values khác size | Retained logical weight ≤budget |
| 03 | Oversized entry | Không vượt budget, loader vẫn trả value |
| 04 | Mutable value thay size sau put | Test phát hiện weight không tự cập nhật; policy ứng dụng an toàn |
| 05 | Hot/cold scan workload | Hit rate phù hợp baseline/threshold, không assert exact victim |
| 06 | Caffeine `expireAfterWrite` qua fake ticker | Expiration riêng với capacity eviction |
| 07 | Caffeine explicit `invalidate` | Removal cause/lookup đúng |
| 08 | Caffeine removal listener | SIZE vs EXPIRED vs EXPLICIT; callback timing đúng |
| 09 | Caffeine reload sau eviction | Source value FOUND đúng |
| 10 | Redis allkeys-lru pressure | `evicted_keys` tăng và GET vẫn hợp lệ |
| 11 | Redis allkeys-lfu pressure | Frequency workload được đo, không exact victim |
| 12 | Redis volatile-lru với TTL keys | Chỉ eligible TTL keys bị chọn |
| 13 | Redis volatile-lru không có TTL keys | Write may error, không giả eviction |
| 14 | Redis noeviction full | Write error, không domain NOT_FOUND |
| 15 | Redis actual memory accounting | Không suy từ payload bytes |
| 16 | Redis keyspace hits/misses | Không nhầm thành application L2 hit rate |
| 17 | Redis Cluster shard skew | Per-shard pressure/error sichtbar và bounded |
| 18 | Redis Cluster MOVED/ASK | Không classify là MISS |
| 19 | Caffeine L1 MISS + Redis HIT | Promote giữ nguồn hard deadline |
| 20 | L1 MISS + L2 MISS | Bounded source load |
| 21 | L2 SET error sau source load | Source result vẫn có thể trả nếu best-effort |
| 22 | Source timeout sau eviction | Explicit degraded, không 404/count=0 giả |
| 23 | Same-key 1000 concurrent requests | Coalescing giảm physical source loads |
| 24 | 1000 distinct cold keys | Source bulkhead/rate limit hoạt động |
| 25 | Leader source load fails | Followers không gây retry storm |
| 26 | Multi-JVM eviction | Không giả Caffeine global single-flight |
| 27 | Low-reuse random filters | Admission/bypass giảm churn |
| 28 | Negative NOT_FOUND evicted | Source có thể nạp FOUND mới |
| 29 | Cached zero/empty value | HIT, không coi truthy/false là MISS |
| 30 | Source revision tăng sau eviction | Reload newer revision |
| 31 | Old loader put sau invalidation | Version guard chặn stale fill |
| 32 | Cache full làm floor/dedup marker mất | Consistency protocol vẫn an toàn hoặc test fail |
| 33 | Tenant A làm đầy shared Redis | Tenant B correctness và SLO được bảo vệ |
| 34 | Tenant A/B cùng resource ID | Không cross-tenant reuse |
| 35 | Permission bị revoke giữa burst | Authorization vẫn chạy trên hit |
| 36 | Rollout restart Caffeine L1 | Cold-start source load được đo và giới hạn |
| 37 | Redis memory pressure + DB slow | Degraded path có giới hạn và không giả dữ liệu |
| 38 | Redis failover khi near full | Retry/GET/SET errors được phân loại |
| 39 | Cache clear để debug | Không xem là test capacity eviction |
| 40 | Spring `@Cacheable` self-invocation | Test phát hiện không thực sự đi qua cache |
| 41 | Caffeine/Redis có hai CacheManagers | Không tự coi là tiered cache |
| 42 | Serializer schema version rollout | Invalid decode khác MISS/eviction |
| 43 | Huge response/object | Oversize admission/GC/network guard |
| 44 | TTL ngắn + capacity pressure | Cause/metrics tách được |
| 45 | Hot-key restore after eviction | p99 và source QPS trong SLO |
| 46 | Prometheus eviction counters | Không double count provider/listener |
| 47 | Redis maxmemory=0/unlimited | Test biết không có hard maxmemory limit |
| 48 | Shared Redis key prefixes | Key cardinality/namespace isolation đúng |
| 49 | Test instance cleanup | Không xóa/đổi cấu hình Redis của ứng dụng khác |
| 50 | Repeated experiment seeds | Performance kết luận dựa trên nhiều samples |

Một ma trận tốt có **ưu tiên theo production risk**, không nhất thiết mọi test chạy trong mọi commit; các kịch bản Redis Cluster/chaos có thể chạy ở nightly/staging nếu CI local thiếu hạ tầng. Tuy nhiên **unit Caffeine + một Redis integration test trong môi trường cô lập** là nền tảng để tránh sai sót phổ biến.

## 61. Test integration và môi trường chạy

Một mẫu Testcontainers định hướng:

```java
// Java Testcontainers pseudocode: phiên bản image,
// dependencies, port mapping cần được pin theo build thật.

@Container
static GenericContainer<?> redis = new GenericContainer<>(
    DockerImageName.parse("redis:7.4-alpine"))
    .withExposedPorts(6379)
    .withCommand(
        "redis-server",
        "--maxmemory", "48mb",
        "--maxmemory-policy", "allkeys-lru",
        "--save", "",
        "--appendonly", "no"
    );
```

**Không giả định image tag ở ví dụ luôn có sẵn**; dự án nên pin image digest/version đã kiểm tra và dùng dependency Testcontainers phù hợp. Test cần:

- Kết nối tới `redis.getHost()` / `getMappedPort(6379)`.
- Chờ readiness.
- Đặt bounded memory/CPU cho container.
- Chỉ chạy trên instance/container độc quyền.
- Không dùng config Redis production.
- Đo baseline `used_memory`.
- Ghi test report khi fail, gồm `evicted_keys`/`expired_keys`.
- Dọn container do harness quản lý sau test.
- Không chạy `FLUSHALL` trên endpoint không kiểm chứng.

### Một kiểm tra an toàn trước khi gây pressure

Test có thể xác minh một **sentinel test key**, Redis ID/version, container identity hoặc ephemeral port đã được harness cung cấp, rồi mới ghi nhiều payload. Nếu không xác minh được isolation, **abort test** thay vì rủi ro thay đổi cache khác.

## 62. Chống flakiness khi kiểm thử eviction

Những nguyên nhân test lúc pass lúc fail:

- Assert exact victim trong approximate LRU/LFU/TinyLFU.
- TTL hết giữa test khiến nhầm expired với evicted.
- Async listener chưa chạy khi assert.
- Source load concurrency không được khóa bằng latch.
- Redis test instance có data từ test khác.
- Dung lượng Redis quá thấp so với idle memory baseline.
- Test dựa vào time/sleep thay vì clocks/barriers.
- CI CPU chậm làm deadline không thực tế.
- Payload random distribution không cố định.
- Redis Cluster topology thay đổi giữa hai assertions.
- Sample window quá ngắn cho hit-rate comparisons.
- Không tách warmup và steady state.
- Metrics counter tích lũy không lấy delta trước/sau.
- Client library có retry/redirect nội bộ mà test không tính.
- Mutable cached objects làm weight/performance thay đổi ngoài dự kiến.

### Cách ổn định test

- Đảm bảo **isolation và seed**.
- Chọn assertions dựa trên contract, không implementation detail.
- Cho maintenance quiesce hoặc dùng executor test kiểm soát.
- Với concurrency, dùng latch/barrier thay sleep.
- Với performance, lấy nhiều runs/window đủ dài.
- Log version/config/payload distribution.
- Dùng tolerance thống kê hợp lý.
- Tách test deterministic correctness khỏi benchmark có variance.

**Nới assertion quá lỏng không phải chữa flakiness tốt**; cần xác định cơ chế bất định và đo đúng.

## 63. Test SLO sau eviction: không chỉ một cache hit rate

Một test nghiệm thu nên có:

| Nhóm | Câu hỏi |
| --- | --- |
| Capacity | RAM/weight/entry count có trong giới hạn hợp lý? |
| Performance | API p95/p99 có đạt SLO qua pressure và recovery? |
| Source safety | DB QPS/inflight/pool wait có nằm trong capacity budget? |
| Freshness | Value có còn trong hard deadline/minRevision? |
| Correctness | Reload có đúng source value/tenant và domain outcome? |
| Error handling | GET MISS vs Redis timeout/OOM SET có bị trộn? |
| Resilience | Có bounded retries, breaker, bulkhead, single-flight? |
| Cost | Memory mới có cải thiện hiệu quả biên đủ không? |
| Observability | Eviction/miss/error/fallback có metrics rõ? |
| Operations | Có runbook và khả năng phục hồi không cần purge toàn cụm? |

Ví dụ acceptance criterion **minh họa**:

```text
For 20-minute steady-state at 10k QPS:
- API p99 <250 ms
- 99.9% responses within freshness contract
- DB source physical attempts <=300/s
- Redis OOM write error rate = 0 in normal workload
- Redis/node memory within configured headroom envelope
- No cross-tenant response under concurrency test

During 3-minute controlled pressure:
- source attempts remain within emergency capacity budget
- requests beyond budget receive explicit degraded response
- no invalid stale value served
- system recovers after pressure subsides
```

Ngưỡng thực phải xuất phát từ SLO và đo hệ thống, **không copy số trong ví dụ thành cam kết mặc định**.

## 64. Runbook khi eviction tăng đột ngột

1. **Xác minh nguyên nhân:** memory pressure, TTL expiry, invalidation, cold rollout hay Redis command error?
2. Đọc Caffeine eviction stats và Redis `evicted_keys`/`expired_keys` riêng.
3. Xem `used_memory`, fragmentation, maxmemory policy và per-shard skew.
4. Kiểm unique key rate, filter cardinality, payload size và oversize entries.
5. So L1/L2 conditional hit rates và số physical source loads.
6. Đo source inflight/pool wait, p99 API, breaker, bulkhead rejects.
7. Nếu DB sắp quá tải, bật bounded fallback/degraded theo kế hoạch.
8. Không tăng TTL mù nếu đang hết RAM; có thể làm churn nặng hơn.
9. Nếu key mới ít reuse, áp admission/bypass/precompute.
10. Nếu hot key bị đẩy liên tục, xem tách region/weight và capacity.
11. Nếu Redis policy `volatile-*`, kiểm keys có TTL và số eligible keys.
12. Nếu `noeviction`, kiểm SET OOM errors thay vì đi tìm evicted keys.
13. Kiểm tenant noisy neighbor và quyền scope khi retry/reload.
14. Phục hồi có kiểm soát; không flush all làm mọi key cold.
15. Xác minh revision/freshness sau khi source load trở lại.
16. Ghi incident timeline, memory/p99/QPS và nguyên nhân gốc.

**Sự kiện eviction tự nó không nhất thiết xấu**; điều đáng báo động là source load, tail latency, lỗi ghi, fairness hoặc correctness vượt khỏi ngân sách đã cam kết.

## 65. Bài tập tổng hợp: 24 JVM, Redis Cluster và ba loại dữ liệu

Một hệ thống thương mại:

```text
Application:
    24 Spring Boot JVM
    Caffeine L1 per JVM (maximumWeight = 64 MiB logical)
    Redis Cluster L2 (maxmemory = 512 MiB/node)
    Redis policy = allkeys-lfu

Source:
    PostgreSQL product/order read model
    Safe total source physical query budget = 600/s
    Source read duration ~200ms

Traffic:
    20.000 product reads/s
    L1 usable hit = 85%
    L2 conditional hit = 90% when warm
    During eviction pressure L2 conditional hit = 50%

Value classes:
    ProductCard: 2 KiB common, many hot keys
    DailyReport: 1 MiB rare, keyed by many filters
    Negative NOT_FOUND: small, 5s TTL

Security:
    Multi-tenant key space
    Authorization required on every request
    User-specific price view for some users

Events:
    DB updates product rev8 -> rev9
    Redis eviction and invalidation may interleave
    Cold restart of 8 JVM during traffic
```

### Câu hỏi

1. Khi nào cache loại entry do capacity, khi nào do TTL?
2. Với Caffeine `maximumWeight`, vì sao 64 MiB logical không phải 64 MiB JVM heap?
3. Vì sao TinyLFU/LFU test không nên assert key cụ thể bị loại?
4. Nếu một report 1 MiB ít được đọc, có nên luôn admit vào L1/L2?
5. Redis `allkeys-lfu` có thể loại một hot key không?
6. `Redis maxmemory=512 MiB/node` có nghĩa tổng Cluster RAM bằng một bucket tự cân bằng không?
7. Redis L2 hit rate giảm còn 50% có thể tạo bao nhiêu source candidates/s?
8. Concurrency source xấp xỉ bao nhiêu khi query service time 200ms và source QPS ở baseline?
9. Source budget 600/s có đủ cho baseline không?
10. Nếu `noeviction` thay `allkeys-lfu`, test expected khác như thế nào?
11. Redis `volatile-lru` nhưng mọi key không TTL thì điều gì xảy ra?
12. Một cached `NOT_FOUND` bị evict rồi product được tạo mới: response đúng là gì?
13. Cache đã lưu `COUNT=0`; eviction có làm `0` trở thành MISS giả không?
14. L1 còn rev8, L2 có rev9: điều kiện nào quyết định value được trả?
15. Old loader đọc rev8 có thể put sau invalidation rev9 không? Chặn bằng gì?
16. Caffeine ở 24 JVM có một distributed eviction policy chung không?
17. Redis eviction có tự xóa L1 caches không?
18. Multi-key hash tag có làm Redis ACL tenant-specific không?
19. Một tenant tạo 100.000 keys mới có thể ảnh hưởng tenant khác ra sao?
20. Làm thế nào test 1000 requests same hot key không tạo 1000 DB loads?
21. Khi cache PUT OOM nhưng source đọc thành công, API nên làm gì?
22. Có nên bỏ bảo vệ quyền khi source fallback bị chậm không?
23. Những metrics nào phân biệt eviction, expiration và Redis errors?
24. Dùng bao nhiêu pressure/warmup phases để kiểm recovery?
25. Khi Redis hồi phục, tại sao không nên `FLUSHALL` để “làm sạch test” trên production?
26. Nếu L1 maximumWeight được tăng, cần theo dõi thêm JVM metrics nào?
27. Một report đã FINAL nên chỉ lưu trong Redis không? Vì sao?
28. Đề xuất tối thiểu 10 assertions cho test plan.
29. Nêu hai lý do capacity test dễ bị flaky.
30. Đặt runbook và cảnh báo nào khi miss storm làm DB quá tải?

### Phân tích số học

Lượt đọc L2 khi L1 hit 85%:

\[
Q_{L2}=20.000(1-0{,}85)=3.000/s
\]

Nguồn bình thường với L2 hit 90%:

\[
Q_{\text{source,normal}}=3.000(1-0{,}90)=300/s
\]

Trong ngân sách 600/s.

Khi eviction làm L2 hit giảm còn 50%:

\[
Q_{\text{source,candidate}}=3.000(1-0{,}50)=1.500/s
\]

Cao **gấp 5 lần** baseline và **2,5 lần** budget. Nếu mỗi query chiếm 200ms:

\[
L_{\text{baseline}}\approx300\times0{,}2=60
\]

\[
L_{\text{pressure}}\approx1.500\times0{,}2=300
\]

Đó là concurrent source loads kỳ vọng trong mô hình steady-state đơn giản **nếu không có coalescing/rate limits và latency không tăng vì overload**. Thực tế latency có thể tăng thêm khi pool bão hòa, càng làm tình trạng tệ hơn.

### Hướng giải quyết

- Giữ ProductCard hot và phân biệt với reports ít reuse bằng admission/region strategy.
- Có max weight/size và đo resident heap/Redis memory thực.
- Bảo vệ nguồn bằng global budget, source bulkhead, single-flight và degraded policy.
- Negative cache TTL ngắn và không gộp CACHE_UNAVAILABLE với NOT_FOUND.
- Dùng version floor/candidate revision guard cho stale fill.
- Authorization và tenant predicates ở nguồn vẫn chạy khi cache hit/miss.
- Phân loại Redis eviction, Redis OOM write và TTL expiration.
- Tạo test pressure/cold start/cluster skew và record metrics toàn chuỗi.
- Báo cáo Redis memory budget là **theo node**, không khẳng định tự cân bằng.
- Lưu báo cáo FINAL ở storage bền vững, Redis chỉ là cache tăng tốc.

## 66. Checklist nghiệm thu cuối cùng

- [ ] Biết cache đang giới hạn entry count, logical weight hay server memory.
- [ ] Đã nêu rõ eviction policy thực dùng ở Caffeine/Redis.
- [ ] Không assert exact victim khi policy approximate hoặc admission phức tạp.
- [ ] Đã tách eviction, expiration, invalidation, admission rejection và backend error.
- [ ] Caffeine `maximumSize` được test sau maintenance/cleanup thích hợp.
- [ ] Caffeine `maximumWeight` được test với payload nhiều kích cỡ.
- [ ] Weight không bị hiểu là actual heap footprint.
- [ ] Mutable cached values và oversized entries có policy/test.
- [ ] Caffeine listener/callback timing không tạo flakiness.
- [ ] Fake ticker được dùng khi kiểm TTL Caffeine.
- [ ] Redis pressure test chỉ chạy trên instance/container cô lập.
- [ ] Test có giới hạn số key, bytes, thời gian và retry.
- [ ] Redis `maxmemory`/policy/version được ghi trong report.
- [ ] Redis `evicted_keys` và `expired_keys` được đo dưới dạng delta.
- [ ] Memory headroom/fragmentation/peak được quan sát.
- [ ] `allkeys-lru/lfu` test không đòi thứ tự nạn nhân tuyệt đối.
- [ ] `volatile-*` test có cả key có TTL và không TTL.
- [ ] `noeviction` test nhận diện OOM write error, không giả MISS.
- [ ] Redis Cluster test có per-shard pressure và hot-slot scenarios.
- [ ] Source value sau eviction được nạp lại đúng.
- [ ] Cache PUT lỗi không làm nguồn biến thành NOT_FOUND.
- [ ] Cache MISS không tạo truy vấn nguồn không giới hạn.
- [ ] Source rate/concurrency budget đã được kiểm dưới pressure.
- [ ] Multi-JVM single-flight không bị nhầm với global single-flight.
- [ ] Same-key leader failure và follower retry storm có test.
- [ ] Stale-fill/version-floor/minRevision có test race.
- [ ] Negative cache và value=0 được phân loại đúng.
- [ ] Cross-tenant/user access được bảo vệ trên cache hit và reload.
- [ ] Redis best-effort cache không dùng làm nơi duy nhất lưu state quan trọng.
- [ ] L1/L2 TTL không kéo dài hard deadline khi promote.
- [ ] Đã test cold start, hot/cold workload, key churn và payload skew.
- [ ] Có capacity vs hit-rate/source-load/latency curve.
- [ ] Cache region/tenant noisy-neighbor risk được đánh giá.
- [ ] Provider metrics không bị double count qua custom listeners.
- [ ] API p95/p99, DB QPS/inflight và GC được theo dõi.
- [ ] Đã phân loại lỗi Redis GET/SET/EVICT với MISS.
- [ ] Không dùng `FLUSHALL` hoặc chỉnh `CONFIG` trên môi trường dùng chung.
- [ ] Có runbook khi eviction surge và kịch bản recovery có kiểm soát.
- [ ] Đã kiểm CI flaky factors, fake clock và reproducible workload seeds.
- [ ] Kết quả test được hiểu là bảo đảm trong scope/workload đo, không suy rộng tùy tiện.

## Kết luận

**Kiểm thử loại bỏ khi chạm giới hạn dung lượng** không phải bài tập tìm một key cụ thể để chứng minh LRU hoạt động. Điều cần chứng minh là cache **tuân thủ giới hạn tài nguyên theo contract provider**, dữ liệu **có thể nạp lại từ nguồn đúng và an toàn**, hệ thống **không gây cache stampede hoặc làm quá tải nguồn** khi eviction xảy ra, và các số liệu **eviction/expiration/error/admission** được ghi nhận tách bạch.

Với **Caffeine**, kiểm `maximumSize`, `maximumWeight`, weigher, maintenance, listener, hot/cold workload và concurrency trong từng JVM. Với **Redis**, kiểm `maxmemory`, `maxmemory-policy`, memory pressure, `evicted_keys`/`expired_keys`, `noeviction` write failure và shard skew trên **instance test cô lập**. Với **Spring Cache**, nhớ rằng `@Cacheable` chỉ là abstraction: eviction policy thuộc provider và `CacheManager` thực; kiểm bean/proxy/cached read path thật.

Trong **DATA_CACHING**, quyết định cache có giá trị khi giảm độ trễ/tải nguồn **mà không đánh đổi tính đúng đắn, độ mới, bảo mật hay dung lượng**. Vì thế một kết quả nghiệm thu đáng tin không chỉ ghi “eviction pass”, mà phải cung cấp **workload, capacity curve, p99, source actual QPS, memory headroom, freshness, quyền tenant và hành vi khi lỗi**. Cache được thiết kế tốt có thể mất bất kỳ entry nào theo policy, nhưng **không làm mất sự thật nghiệp vụ hoặc khả năng phục vụ an toàn của toàn hệ thống**.

