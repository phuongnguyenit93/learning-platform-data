# Đo ảnh hưởng của cache đến bộ gom rác và CPU

> **Chương:** Hiệu năng và chi phí  
> **Module:** DATA_CACHING

Thêm cache thường làm giảm số lần truy vấn database và cải thiện độ trễ. Tuy nhiên, một nhóm triển khai **Caffeine L1** và thấy hit rate 97%, trong khi **heap sử dụng tăng, GC chạy thường xuyên hơn và CPU của JVM tăng rõ rệt**. Nhóm khác chuyển dữ liệu sang **Redis L2**, giảm áp lực heap trong ứng dụng nhưng lại tốn CPU cho JSON serialization, network I/O và deserialization trên mỗi cache hit. Vấn đề không nằm ở việc cache “tốt” hay “xấu”; mỗi lựa chọn **chuyển công việc và bộ nhớ** giữa các thành phần.

Bài học này thuộc **DATA_CACHING**: học thiết kế cache để giảm độ trễ và tải nguồn dữ liệu mà vẫn kiểm soát tính đúng đắn, độ mới và dung lượng. Trong chương **Hiệu năng và chi phí**, chúng ta đo riêng **CPU, cấp phát đối tượng, bộ nhớ còn sống, hoạt động garbage collector (GC), công việc nạp nguồn và độ trễ** để biết một chiến lược cache có thật sự mang lại lợi ích. Ví dụ sử dụng Java/JVM, Caffeine, Redis và Spring Cache, đồng thời kết nối với TTL, eviction, invalidation và chống cache stampede.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích cache tác động đến **allocation rate**, **live set**, **young/old generation**, **GC pause** và CPU ứng dụng như thế nào.
2. Phân biệt **CPU của application**, **CPU dành cho GC**, **CPU của Redis** và **CPU/tài nguyên của nguồn dữ liệu**.
3. Tính chi phí CPU theo đường đọc: L1 hit, L2 hit, origin load, serialization và eviction/maintenance.
4. Đo bằng **Micrometer/Actuator**, thống kê Caffeine, log GC, Java Flight Recorder (JFR), Redis INFO và số liệu container.
5. Tổ chức benchmark/A-B test tránh nhầm hiệu quả cache với khác biệt traffic, warm-up, heap hay GC configuration.
6. Nhận diện khi tăng TTL, tăng cache capacity hoặc lưu object lớn làm GC/CPU xấu đi.
7. Đề xuất tối ưu có kiểm chứng: giới hạn size/weight, chọn value format, giảm allocation, kiểm soát TTL và cache stampede.

## 2. Cache không xóa chi phí: nó chuyển chi phí đi đâu?

Một đường đọc không có cache:

~~~text
Request -> Controller -> Repository -> Database
         -> mapping dữ liệu -> response
~~~

Đường đọc có cache hai tầng:

~~~mermaid
flowchart TD
    A[HTTP request] --> B[Caffeine L1 lookup]
    B --> C{L1 hit hợp lệ?}
    C -->|Có| D[Trả object từ JVM]
    C -->|Không| E[Redis L2 GET]
    E --> F{L2 hit hợp lệ?}
    F -->|Có| G[Deserialize + có thể populate L1]
    F -->|Không| H[Database / API load]
    H --> I[Mapping + serialize + ghi Redis/L1]
    G --> J[Response serialization]
    I --> J
    D --> J
~~~

Các lớp chi phí khác nhau:

| Hoạt động | CPU/JVM | Heap/GC | Hệ thống khác |
| --- | --- | --- | --- |
| Caffeine L1 hit | Lookup hash/kiểm tra expiry, có thể thống kê | Trả tham chiếu tới object sống; đôi khi không cần tạo DTO mới | Không có Redis/network hop |
| Redis L2 hit | Đọc response, parse JSON/codec, tạo object | Byte array/string/DTO mới, có thể nhiều object ngắn hạn | Redis CPU, RTT và network |
| Origin load | Repository/driver, mapping, serialize để ghi cache | Result set, collection/DTO tạm, buffer | DB CPU/I/O/connection, upstream API |
| Invalidation/eviction | Xử lý key, events, maintenance | Object không còn được giữ bởi cache có thể được GC | Redis delete/expire/eviction |
| Warm-up/refresh | Nạp trước khi có request | Tăng live set, tạo tạm buffers | Có thể tăng source QPS theo batch |

**Một hit rate cao chỉ chứng minh nhiều lượt lookup tìm thấy entry.** Nó không nói chi phí CPU của mỗi hit nhỏ, không nói GC giảm, và cũng không chứng minh dữ liệu đủ mới. Nếu các giá trị cache cần được deserialize nhiều lần, một Redis hit vẫn có thể tạo đáng kể allocations.

## 3. Ba đại lượng phải tách biệt: retained heap, allocation và GC

### 3.1. Retained heap / live set

**Live set** là những object vẫn còn được tham chiếu và chưa thể thu gom. Cache Caffeine giữ key, value và metadata, làm một phần working set trở thành **đối tượng sống lâu**.

~~~text
Caffeine cache
  ├── key String
  ├── ProductDto value
  │     ├── name String
  │     ├── tags Collection
  │     ├── attributes Map
  │     └── nested objects
  └── cache node / expiry / eviction metadata
~~~

Giá trị là một object graph chứ không nhất thiết chỉ bằng kích thước JSON trả về. Chuỗi, mảng, collection và object wrapper có overhead. Cùng một payload 1 KiB trên wire có thể chiếm lượng heap khác khi đã deserialize; cần đo bằng profiler/heap histogram hoặc estimator đã hiệu chuẩn.

### 3.2. Allocation rate

**Allocation rate** là tốc độ tạo object mới, ví dụ MiB/giây. Nhiều object được tạo rồi chết rất nhanh vẫn có thể tạo **tải GC young generation** cao, dù retained heap không tăng.

~~~text
L1 hit trả object đã có:
    ít allocations hơn nếu không tạo bản sao hoặc wrapper mới.

L2 Redis hit:
    byte[] network -> String/JSON parser -> DTO/Map/List
    có thể cấp phát nhiều object trên mỗi lần đọc.
~~~

Một cache có footprint nhỏ nhưng **deserialize 5.000 lần/giây** có thể sinh lượng object ngắn hạn lớn. Ngược lại, Caffeine L1 có ít allocations mỗi hit nhưng giữ nhiều object cũ trong heap.

### 3.3. Garbage collection

GC phải tìm, đánh dấu, di chuyển hoặc thu hồi object theo thuật toán collector. Tác động thường thấy:

- **Young GC**: liên quan đến tốc độ sinh object ngắn hạn, buffer và mapping.
- **Old/live-set pressure**: cache giữ object lâu hơn, làm tập đối tượng sống tăng; việc marking/evacuation có thể tốn thêm CPU và bộ nhớ.
- **Pause time**: một số pha GC dừng ứng dụng (*stop-the-world*); phân phối pause ảnh hưởng latency tail.
- **Concurrent GC CPU**: với collector chạy song song với ứng dụng, GC tiêu thụ CPU ngay cả khi pause thấp.
- **Heap headroom**: nếu cache chiếm nhiều heap, ứng dụng có ít dư địa cho spikes và allocation bursts.

Không nên suy một quy tắc cứng kiểu “có cache là GC ít hơn”. **L1 hit** có thể tránh cấp phát từ repository, nhưng **cache value được giữ lâu** có thể tăng chi phí đánh dấu live set. Tác động ròng phụ thuộc workload, kích thước object, collector, heap, TTL và eviction.

## 4. Retained bytes không bằng kích thước payload

Giả sử cache giữ **100.000 entry**, mỗi payload ước lượng trung bình **1 KiB**:

\[
100{,}000\times 1\ \mathrm{KiB}
=100{,}000\ \mathrm{KiB}\approx97.7\ \mathrm{MiB}
\]

Đây mới là **kích thước payload ước lượng**. Tổng bộ nhớ còn có:

~~~text
key objects
value object graph / strings / collections / nested fields
hash map + Caffeine internal node/metadata
references, alignment, allocator overhead
temporary buffers và kết quả deserialize
heap headroom cần dành cho traffic đỉnh
~~~

Với Redis, `MEMORY USAGE key` phản ánh footprint theo cách Redis quản lý key/value (có sampling/overhead tùy data structure), không tương đương với byte heap khi Java deserialize object đó. Với JVM, `maximumSize(100000)` giới hạn **số entry**, không phải 100.000 KiB.

**Cách kiểm chứng:** đo payload size p50/p95/p99, key cardinality, cache estimated size/weight, heap live set và GC cùng lúc. Tránh dự toán RAM chỉ bằng `số record × kích thước JSON`.

## 5. Cache có thể làm GC nhẹ hơn

Ví dụ một lượt GET không cache phải tạo:

~~~text
JDBC result object / driver buffers
ProductEntity
ProductDto và nested lists
temporary Strings, Maps
mapping/intermediate allocations
~~~

Nếu cùng DTO bất biến được giữ trong Caffeine và được đọc nhiều lần, nhiều request có thể **tái sử dụng object graph** mà không phải làm toàn bộ repository mapping. Số lần nạp nguồn giảm, allocation rate và một số work của GC có thể giảm.

### Điều kiện để lợi ích thành hiện thực

1. **Cache hit đủ cao ở dữ liệu thực sự tái sử dụng**; không phải chỉ nhiều key lạnh.
2. Đường L1 hit **không tạo bản sao sâu** toàn bộ DTO hay format lại JSON đắt tiền trước khi trả.
3. Value hợp lý về kích thước và có **vòng đời đủ dài** để bù chi phí nạp/lưu.
4. `maximumSize`/`maximumWeight` không khiến cache churn liên tục.
5. Invalidation/refresh không tạo cùng một object graph mới hàng nghìn lần không cần thiết.

### Nhưng còn response serialization?

Ngay cả khi L1 trả cùng `ProductDto` bất biến, framework HTTP vẫn thường **serialize DTO thành bytes cho mỗi response**. Vì vậy allocation không tự giảm về 0. So sánh đúng phải tách **repository mapping được tránh** khỏi **response serialization bắt buộc** và các chi phí khác.

## 6. Cache có thể làm GC nặng hơn

Ví dụ một cache không giới hạn giữ các truy vấn kết quả tìm kiếm với key gồm filter và pagination:

~~~text
search:tenant:acme:q:mechanical:sort:price:page:1
search:tenant:acme:q:wireless:sort:popular:page:1
search:tenant:acme:q:keyboard:sort:newest:page:2
... hàng trăm nghìn biến thể hầu như không đọc lại
~~~

Hệ quả:

- Object graph còn sống tăng, có thể làm old-generation occupancy cao.
- Cache key và wrapper nhiều; GC phải quản lý thêm metadata.
- Càng nhiều value mới để thay value cũ, allocation vẫn cao.
- Nếu heap gần giới hạn, collector phải chạy nhiều hơn, có thể xuất hiện pause dài, allocation stall hoặc OOM.
- Warm-up nhiều key lạnh có thể làm eviction loại mất hot key, tăng source load và allocations thêm một vòng.

**Giải pháp không nhất thiết là tăng `-Xmx`.** Tăng heap có thể giảm một số áp lực trước mắt nhưng làm footprint và chi phí hạ tầng tăng, có thể thay đổi pause behavior; nếu không giới hạn cardinality và weight, cache vẫn tiếp tục phình.

## 7. L1 Caffeine và L2 Redis tạo kiểu chi phí khác nhau

| Khía cạnh | Caffeine L1 (JVM) | Redis L2 (remote) |
| --- | --- | --- |
| Độ trễ hit | Thường rất thấp, không RTT | Network + server + codec |
| Bộ nhớ giữ payload | Heap JVM (object graph) | Redis memory; JVM thường chỉ giữ object tạm khi đọc |
| Allocation trên hit | Có thể thấp nếu tái dùng value | Có thể cao do deserialize mỗi request |
| CPU chính | Lookup, expiry/eviction maintenance, mapping còn lại | Java codec/network, Redis command processing và memory management |
| Scale khi tăng app instances | Mỗi instance giữ cache riêng | Shared working set, nhiều client gọi cùng cache |
| Invalidation | Mỗi JVM cần xóa/cập nhật | Redis key chung; L1 vẫn có thể stale |
| Capacity | `maximumSize`/`maximumWeight` và heap budget | `maxmemory`/policy, memory headroom |

Một chiến lược L1+L2 hay:

~~~text
Request → Caffeine L1 (hit -> tránh cả Redis/network/deserialize)
        → Redis L2 (hit -> tránh DB nhưng deserialize)
        → Source (miss cả hai -> query + mapping)
~~~

Nhưng L1 tăng retained heap, L2 tăng Redis memory và Redis CPU. Cần đo **lợi ích gộp trên toàn hệ thống**, không chỉ giảm CPU của một JVM rồi kết luận giảm chi phí tổng.

## 8. CPU của cache nằm ở những bước nào?

**CPU time** và **wall-clock time** không đồng nghĩa. Một request chờ 50 ms trên mạng có thể tiêu thụ rất ít CPU tại JVM trong phần đợi, còn deserialize 1 MiB JSON trong 8 ms có thể tiêu thụ CPU đáng kể.

### Chi phí của L1 hit

- Tính hash/equality cho cache key.
- Lookup và kiểm tra TTL/version.
- Thống kê hit/miss, khả năng contention.
- Serialize response hoặc tạo DTO đầu ra nếu cần.

### Chi phí của L2 hit

- Chuẩn bị key, network client và framing/codec.
- Redis xử lý `GET`, thực hiện expiration check.
- Copy bytes từ socket/buffer, JSON/Protobuf/codec decode.
- Tạo object graph Java; có thể put lên L1.
- Serialize HTTP response.

### Chi phí của miss

- Kết nối/query DB hoặc gọi upstream service.
- Mapping entity → DTO, tính toán/aggregation.
- Serialize data để ghi Redis, tạo object lưu Caffeine.
- TTL/eviction/invalidation, single-flight và retry.

**Một cache hit vẫn có CPU cost.** Nếu tính toán nguồn ban đầu rất rẻ và cache dùng JSON lớn, CPU có thể tăng sau khi thêm cache. Ngược lại, nếu một miss gây giải nén/tính toán phức tạp, caching thường có thể tiết kiệm CPU đáng kể.

## 9. Mô hình CPU theo hit/miss ở hai tầng

Đặt:

- `Q` = số lượt đọc/giây của một service.
- `h_1` = tỷ lệ hit L1 trên tất cả lượt đọc.
- `h_2` = tỷ lệ hit L2 **trong số lượt miss L1**.
- `c_1` = CPU milliseconds để kiểm tra L1 cho mỗi read.
- `c_2` = CPU milliseconds ở app cho đường Redis L2 trên mỗi lượt miss L1 (codec/client).
- `c_o` = CPU milliseconds bổ sung tại app cho mỗi origin load (mapping, xử lý).

Giả sử mỗi miss sau L2 tạo một load, bỏ qua retry và các đường đặc biệt:

\[
Q_{\mathrm{L2}}=Q(1-h_1)
\]

\[
Q_{\mathrm{origin}}=Q(1-h_1)(1-h_2)
\]

\[
C_{\mathrm{app}}\ (\mathrm{CPU\!-\!ms/s})
\approx Qc_1+Q(1-h_1)c_2+
Q(1-h_1)(1-h_2)c_o
\]

Vì một CPU core có **1.000 CPU-ms trong mỗi giây**, số core tương đương do những hoạt động đang xét:

\[
\mathrm{CPU\ cores}\approx \frac{C_{\mathrm{app}}}{1000}
\]

### Ví dụ giả định

~~~text
Read QPS:                         4.000
L1 hit:                             80%
L2 hit có điều kiện trên miss L1:   75%
CPU L1 lookup:                   0,02 ms/request
CPU Redis/client/codec path:     0,25 ms/L1 miss
CPU mapping bổ sung nguồn:       0,60 ms/origin load
~~~

Khi đó:

~~~text
Redis lookups:   4.000 × 0,20          = 800/s.
Origin loads:        800 × 0,25       = 200/s.
L1 CPU:          4.000 × 0,02         =  80 CPU-ms/s.
L2 CPU:            800 × 0,25         = 200 CPU-ms/s.
Origin mapping:     200 × 0,60         = 120 CPU-ms/s.
Tổng các bước:                          400 CPU-ms/s
                                      ≈ 0,40 CPU core.
~~~

Nếu không có cache và mỗi lượt đọc đều cần bước mapping `0,60 ms`, riêng mapping có thể tốn `4.000 × 0,60 = 2.400 CPU-ms/s ≈ 2,4 core`. **Nhưng so sánh này chỉ là giả định về một nhóm bước CPU**, không bao gồm request handling, HTTP serialization, GC, Redis CPU, database CPU và network wait. Không được lấy số 0,40 core làm tổng CPU chắc chắn của service.

### Chỗ dễ cộng sai

**L2 hit rate có điều kiện** phải đo trên những request đã miss L1. Đừng nhân một L2 hit rate được đo trên tập request khác vào công thức. Cũng không coi wall-clock latency 50 ms của DB read là 50 ms **CPU tại JVM**: phần lớn có thể là thời gian chờ.

## 10. Mô hình cấp phát object và rủi ro GC

Đặt:

- `a_1`: bytes cấp phát trên một lượt L1 lookup.
- `a_2`: bytes cấp phát bổ sung khi đi vào Redis L2.
- `a_o`: bytes cấp phát bổ sung khi tải nguồn và mapping.

Trong mô hình đơn giản:

\[
A_{\mathrm{bytes/s}}
\approx Qa_1+Q(1-h_1)a_2+
Q(1-h_1)(1-h_2)a_o
\]

Ví dụ nếu một đường Redis hit phải tạo khoảng **10 KiB object/byte buffers** và có 4.000 lượt Redis hit/giây:

\[
4{,}000\times10\ \mathrm{KiB}
=40{,}000\ \mathrm{KiB/s}\approx39.1\ \mathrm{MiB/s}
\]

Đây là **cấp phát ước lượng**, không phải retained heap và không đồng nghĩa **39,1 MiB/s tăng RSS**. Nhiều object có thể chết nhanh và được GC thu hồi; nhưng tốc độ tạo object này vẫn gây áp lực lên young generation và tiêu thụ CPU.

### Đo cả hai mặt của cache

| Giá trị cần đo | Câu hỏi |
| --- | --- |
| Allocation rate (bytes/s hoặc bytes/op) | Mỗi request sinh ra bao nhiêu object? |
| Live heap sau GC | Bao nhiêu object được giữ lâu, gồm key và value cache? |
| GC frequency và pause p95/p99 | Collector có tác động tới tail latency? |
| GC CPU time / overhead | Bao nhiêu CPU phải dành cho dọn bộ nhớ? |
| Application CPU time | CPU thật dùng cho lookup/codec/business logic? |
| RSS/direct buffers | Có bộ nhớ ngoài heap chưa được theo dõi? |

Chỉ nhìn heap used trước GC có thể gây hiểu nhầm: heap tự tăng do allocation, nhưng một phần sẽ được thu gom. Hãy xem **live set sau GC**, allocation rate và lịch sử GC theo cùng một khoảng thời gian.

## 11. Java GC: biết collector đang dùng trước khi kết luận

JVM có nhiều collector và cấu hình; hành vi khác nhau theo Java version, heap size, GC flags, CPU quota và workload.

### Với G1 GC

- Tập object sống lớn hơn có thể làm marking và evacuation tốn công hơn.
- Một số object lớn có thể được xử lý theo đường riêng (*humongous allocations*) tùy region size.
- Có thể quan sát young/mixed collections, pause time và heap occupancy.
- Cache chứa nhiều object sống lâu có thể tăng áp lực old generation, dù young allocation giảm.

### Với ZGC hoặc collector concurrent khác

- Pause có thể thấp hơn ở nhiều workload, nhưng không có nghĩa **GC CPU = 0**.
- Cần đo concurrent GC work và tác động tới ứng dụng dưới **CPU quota thực tế**.
- Kết luận “cache tăng GC pause” hay “cache không ảnh hưởng GC” phải gắn với collector đang dùng.

**Không đổi GC algorithm cùng lúc với chiến lược cache rồi kết luận thay đổi CPU/latency do cache.** Để so sánh, giữ Java version, collector, heap, container limits và tải tương đương; khi cần thử collector khác, tách thành một thí nghiệm riêng.

## 12. Những chi phí GC thường bị bỏ sót

### 12.1. Cache churn

TTL quá ngắn hoặc capacity quá nhỏ khiến entry bị thêm rồi loại liên tục:

~~~text
PUT value -> vài giây sau EXPIRE/EVICT -> MISS -> load -> PUT -> ...
~~~

Cache churn tạo object mới, key/metadata mới và codec buffer nhưng không tạo đủ hit để bù chi phí. Chỉ số eviction rate tăng cùng origin QPS và allocation rate là một dấu hiệu đáng điều tra.

### 12.2. Object lớn và collection graph

Một entry chứa danh sách hàng chục nghìn DTO, ảnh byte array lớn hoặc map lồng nhau có thể:

- Giữ nhiều heap, tăng marking work.
- Cần sao chép/deserialize lượng lớn dữ liệu khi lấy từ Redis.
- Tạo allocation burst và tăng latency variance.

Thay vì cache một báo cáo 50 MiB, cân nhắc chia dữ liệu theo phần phù hợp, chỉ lưu ID/summary, hoặc dùng định dạng có chi phí hợp lý — **nếu contract truy vấn và consistency cho phép**.

### 12.3. Mutable value và defensive copying

Trả **cùng object cache** cho nhiều request có thể giảm allocation nhưng nguy hiểm nếu code sửa object:

~~~java
ProductDto dto = cache.getIfPresent(key);
dto.getTags().add("special"); // Nếu DTO mutable, làm thay đổi bản chung!
~~~

Giải pháp thường là **immutable DTO/value object**, hoặc tạo bản sao phòng thủ khi thực sự cần. Defensive copying tăng allocations/CPU; nên đo và chọn thiết kế dữ liệu phù hợp thay vì sửa trực tiếp value cache.

### 12.4. Cache key cardinality

Key chứa timestamp truy vấn, request ID hoặc filter ngẫu nhiên có thể biến gần như mọi request thành key mới. Khi đó hit rate thấp, key/value sống lâu vô ích, GC và memory pressure tăng. Phải chuẩn hóa key và chỉ đưa vào những tham số thực sự quyết định kết quả.

## 13. Caffeine: dùng giới hạn dung lượng và đo thống kê

Ví dụ cache cục bộ:

~~~java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.stats.CacheStats;
import java.time.Duration;

final class ProductCache {
    final Cache<String, ProductDto> cache = Caffeine.newBuilder()
        .maximumSize(20_000)
        .expireAfterWrite(Duration.ofMinutes(5))
        .recordStats()
        .build();

    CacheStats snapshot() {
        return cache.stats();
    }

    long approximateCount() {
        return cache.estimatedSize();
    }
}
~~~

`recordStats()` cung cấp các chỉ số như hit/miss, load success/failure, load time và eviction theo khả năng API Caffeine; `estimatedSize()` là số mapping ước lượng, **không phải bytes heap**.

### Giới hạn theo số entry hay theo weight?

- `maximumSize(n)` phù hợp khi value size tương đối đồng đều.
- `maximumWeight(total)` + `weigher` hữu ích khi entry lớn/nhỏ rất khác nhau. **Weight là ước lượng do ứng dụng định nghĩa**, không phải số byte heap chính xác nếu không có phương pháp đo phù hợp.
- Caffeine không dùng `maximumSize` và `maximumWeight` như **hai giới hạn cộng gộp độc lập** trên cùng builder thông thường; chọn mô hình phù hợp.
- Weigher được tính tại thời điểm ghi/cập nhật theo semantics cache; nếu value bị **mutate bên trong** sau put, weight đã ghi nhận không tự được cập nhật theo mọi thay đổi.

Một cache có hàng trăm payload rất lớn có thể tốn nhiều heap dù entry count nhỏ. Ngược lại, một số triệu entry cực nhỏ có thể tốn đáng kể metadata/key. Đo footprint trước rồi mới chọn size/weight.

### Record stats có chi phí không?

Thống kê cũng tạo một chút CPU/concurrency overhead. Thông thường nên bật trong thử nghiệm có kiểm soát để đo hiệu quả, nhưng **đừng giả định overhead luôn bằng 0**; khi cache lookup diễn ra hàng triệu lần/giây, so sánh với/không stats nếu nghi ngờ đó là bottleneck.

## 14. Redis: giảm heap của ứng dụng nhưng không miễn phí CPU

Một Redis hit thường có các bước:

~~~text
Java String key -> Redis command -> network
                 -> Redis đọc key/TTL, lấy bytes
                 -> network response -> Java decode
                 -> ProductDto/Map/String mới -> response
~~~

Lưu DTO ở Redis giúp nhiều JVM chia sẻ working set và giảm retained heap ở một số ứng dụng. Tuy nhiên:

- **Redis server** sử dụng CPU để xử lý command, key lookup, expire/evict và memory management.
- **Java client** dùng CPU cho codec, copy buffers, JSON/object mapping.
- Network, TLS, connection pool và retry tốn latency và một phần CPU.
- Ghi/đọc payload lớn tăng băng thông và cấp phát tạm.
- Redis memory fragmentation và `maxmemory` ảnh hưởng chi phí/cache churn.

### Vì sao cache hit Redis có thể tạo nhiều rác?

~~~java
String json = redis.opsForValue().get(key);  // Có thể cấp phát String/buffer.
if (json == null) return null;

ProductDto product = objectMapper.readValue(
    json, ProductDto.class);                // Tạo DTO/nested collections.
return product;
~~~

Mỗi lượt hit có thể tạo một object graph Java mới. Caching theo Redis vẫn giảm database load, nhưng **không hẳn giảm JVM allocation rate** so với một L1 hit trả object có sẵn.

Để tối ưu, có thể đánh giá codec nhanh hơn, payload nhỏ hơn, tránh serialize lại nhiều lần, hoặc thêm Caffeine L1 cho hot keys. Tuy nhiên, đừng dùng object mutable chia sẻ thiếu thread safety và đừng thay codec mà bỏ kiểm thử schema/serialization compatibility.

## 15. Redis INFO để thấy chi phí phía server

Các lệnh quan sát thông dụng:

~~~redis
INFO cpu
INFO stats
INFO memory
INFO commandstats
LATENCY LATEST
SLOWLOG GET 10
MEMORY USAGE tenant:acme:product:42
~~~

Những trường thường hữu ích:

| Tín hiệu | Ý nghĩa cần xem |
| --- | --- |
| `used_cpu_user`, `used_cpu_sys` và số liệu CPU tương ứng | CPU tiêu thụ của tiến trình Redis, nên dùng delta/time window chứ không nhìn giá trị tích lũy đơn lẻ |
| `instantaneous_ops_per_sec` | Hoạt động Redis gần thời điểm quan sát |
| `keyspace_hits` / `keyspace_misses` | Tỷ lệ hit/miss từ góc nhìn Redis, không phải L1+L2 end-to-end |
| `expired_keys` / `evicted_keys` | Hết hạn theo TTL và loại bỏ do memory pressure |
| `used_memory` / `used_memory_rss` | Bộ nhớ logic Redis và bộ nhớ resident |
| `mem_fragmentation_ratio` | Dấu hiệu fragmentation; phải đặt trong ngữ cảnh allocator/RSS |
| `cmdstat_get`, các command stats | Tần suất và CPU xử lý từng loại lệnh theo thông tin phiên bản Redis |
| Slowlog/latency events | Lệnh chậm/sự kiện latency ở Redis, không thay thế network RTT client |

Giá trị `INFO` và field cụ thể phụ thuộc Redis version/cấu hình; hãy xác minh trên hệ đang chạy. Thống kê Redis **không biết** một Caffeine L1 hit đã tránh gọi Redis, nên Redis hit rate không thể thay thế chỉ số end-to-end. Cũng đừng nhầm `used_memory_rss` với Java heap: đây là các tiến trình khác nhau.

### Redis active/lazy expiration có thể dùng CPU

Redis có thể phát hiện key hết hạn khi truy cập và thực hiện công việc expiration nền. Nếu hàng triệu key được ghi cùng TTL rồi hết hạn gần nhau, CPU Redis có thể xuất hiện spike cùng lúc cache miss tăng tại ứng dụng. **TTL jitter** giúp phân tán deadline của nhiều key, nhưng không thay thế single-flight cho những request miss cùng một hot key.

## 16. Spring Cache: đo tại cache provider và đường HTTP

Trong Spring Boot:

~~~java
@Service
public class ProductService {
    private final ProductRepository repository;

    public ProductService(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(cacheNames = "productDetails",
               key = "#p0 + ':' + #p1")
    public ProductDto find(String tenantId, Long productId) {
        return repository.loadDetail(tenantId, productId);
    }
}
~~~

Annotation `@Cacheable` chỉ điều phối cache lookup/load theo CacheManager. Nó không đo CPU/GC theo key, và cũng không quy định TTL/weight nếu provider không được cấu hình.

### Một số quan sát Micrometer/Actuator thường dùng

- **HTTP server request duration:** p50/p95/p99, throughput, error rate theo endpoint/region.
- **JVM memory:** `jvm.memory.used`, `jvm.memory.max` (theo heap/nonheap và pool).
- **GC:** `jvm.gc.pause`, collection/alloc/promote metrics nếu binder/runtime cung cấp.
- **Process/system CPU:** `process.cpu.usage`, `system.cpu.usage` hoặc CPU time tùy môi trường.
- **Cache metrics:** hit/miss/evictions/size khi cache provider được instrument và đăng ký đúng.
- **Application metrics:** origin loads, load duration, serialization time hoặc allocation sampling theo đường hit/miss.

**Tên và tập metric thực tế phụ thuộc phiên bản Spring Boot/Micrometer, registry, binders và cách đăng ký cache.** Không mặc định mọi runtime đều có metric được nêu. Với Caffeine thường cần `recordStats()` để lấy hit/miss từ provider; cache tạo động sau startup cũng có thể cần bind/đăng ký riêng để được theo dõi.

### Các quy tắc đo

1. Dùng histogram/percentile cho **GC pause và request latency**, đừng chỉ xem average.
2. Kiểm tra metric labels/denominator của L1/L2 hit để tránh nhân sai hai hit rate.
3. Không gắn từng cache key, raw user ID hoặc token làm label (cardinality cao).
4. Kết hợp request traces và CPU/GC profile theo cùng một phiên bản/tải, không suy bottleneck từ một biểu đồ riêng lẻ.
5. Đo **process/container CPU** cùng CPU throttle; quota bị chạm có thể làm p99 tăng ngay cả khi tổng CPU usage có vẻ không quá cao.

## 17. JVM GC log: biết collector đang làm việc gì

Trên Java 17+, có thể bật Unified GC Logging, ví dụ:

~~~bash
java -Xms2g -Xmx2g \
  -Xlog:gc*,safepoint:file=gc.log:time,uptime,level,tags \
  -jar application.jar
~~~

Đây là **ví dụ cấu hình**, không phải lệnh cần chạy trong nhiệm vụ này. Đường lưu log, retention và chi phí log cần theo chính sách vận hành; GC logging có overhead và dung lượng file riêng.

Khi xem log, chú ý:

- Số lần collection theo thời gian và loại GC phase.
- Dung lượng heap trước/sau GC; live set, khả năng heap còn nhiều object sống.
- **Pause duration** và outlier.
- Dòng `User/Sys/Real` nếu collector/version ghi lại để so **CPU time** với **elapsed time** của một sự kiện.
- Có Full GC, allocation failure, humongous allocation hoặc những pha bất thường không.
- Safepoint pause ngoài GC, vì không phải mọi application pause đều do GC.

**Không lấy “tổng GC pause ms” làm toàn bộ GC CPU.** Collector concurrent có thể tiêu tốn CPU song song mà ít dừng ứng dụng. Ngược lại, một pause lâu đôi khi còn chịu ảnh hưởng scheduling/CPU throttling. Đánh giá song song GC logs, CPU profile và số liệu container.

## 18. Java Flight Recorder: tìm allocation và CPU hotspot

**JFR** có thể giúp nhìn stack trace gây cấp phát, allocation in/out of TLAB, execution samples, thread states và sự kiện GC trong một khoảng tải cụ thể.

Một cách thu thập ví dụ:

~~~bash
# PID là tiến trình JVM được phép quan sát; chọn settings phù hợp.
jcmd <PID> JFR.start name=cache-test settings=profile duration=120s filename=cache-test.jfr
~~~

Đây chỉ là **lệnh minh họa cho môi trường được cấp quyền**, không thực thi trong bài học. Khi dùng thật, chọn duration, sampling, output path và mức overhead phù hợp; không thu thập dữ liệu nhạy cảm/traces ngoài chính sách.

### Câu hỏi cần trả lời từ profile

| Tìm thấy hotspot | Giả thuyết |
| --- | --- |
| `ObjectMapper.readValue` nhiều allocations | Redis hit deserialize DTO/nested list quá thường xuyên |
| `ObjectMapper.writeValueAsBytes` hoặc codec | Cache population/HTTP serialization gây CPU và buffers |
| JDBC row mapping | Cache miss nhiều hoặc hit rate thấp |
| Hash/equality/key building | Key phức tạp, tạo mới String liên tục, lookup hot |
| Cache maintenance/eviction | TTL/size gây churn hoặc contention |
| GC threads xuất hiện nhiều trong CPU profile | Live set/allocation/quota cần kiểm tra |
| Wait/blocked threads nhiều | Vấn đề lock/pool; không phải CPU thuần |

**Profile là bằng chứng để đặt giả thuyết, không phải tự động chỉ ra nguyên nhân cuối cùng.** Nếu `ObjectMapper` chiếm nhiều CPU, hãy xem đó là cache JSON, HTTP response hay logging; không nên quy toàn bộ cho Redis mà không tách call path.

## 19. Đo CPU time và wall-clock time tách nhau

Một request làm 2 ms CPU rồi chờ database 80 ms có thể mất 82 ms wall time. Cache có thể rút 80 ms chờ và cải thiện p99 mạnh nhưng CPU JVM chưa chắc giảm tương ứng.

Ngược lại, một đường cache hit trả dữ liệu qua Redis mất 5 ms wall time, trong đó 2 ms là deserialize CPU. Với 10.000 request/giây, chi phí CPU của codec sẽ có ý nghĩa dù latency từng request thấp.

### Những dạng đo nên kết hợp

- **CPU sampling profile:** phương thức nào thực sự sử dụng CPU.
- **JFR allocation profiling:** phương thức nào sinh nhiều bytes/operation.
- **Thread CPU time** khi instrumentation có hỗ trợ và overhead chấp nhận được.
- **Latency spans:** `cache.lookup`, `redis.get`, `source.load`, `deserialize`, `serialize`, `cache.put`.
- **CPU throttling/GC profile:** tại sao wall time tăng dù application code không đổi.

Không đo CPU của một thao tác Redis bằng cách lấy toàn bộ thời gian `redis.get()` rồi gọi đó là CPU Java: thời gian bao gồm network và waiting. Dùng CPU profiler hoặc thread CPU time cho code chạy thực sự; Redis process metrics đo phần server.

## 20. Đặt cache metric và GC metric trên cùng timeline

Ví dụ một dashboard:

~~~text
Time (minute) | L1 hit | L2 hit | Origin QPS | Alloc MiB/s | GC pause p99 | JVM CPU
08:50         | 92%    | 75%    | 120        | 180         |  8 ms        | 45%
09:00 deploy  | 20%    | 75%    | 900        | 420         | 35 ms        | 85%
09:05 warm    | 87%    | 78%    | 160        | 205         | 12 ms        | 53%
~~~

**Tất cả số liệu là ví dụ**, không phải kết quả đo thực tế. Dữ liệu sẽ giúp đặt giả thuyết rằng **cold L1 sau deploy** làm source QPS tăng, allocations tăng và GC p99 xấu đi; sau warm-up, các chỉ số hồi phục.

Nhưng cũng có diễn giải khác:

- Deploy thay đổi JSON serializer làm allocation tăng dù hit rate không đổi.
- JVM heap limit giảm làm GC thường hơn.
- Redis RTT tăng khiến requests giữ nhiều object in-flight.
- CPU quota bị giảm khiến GC và ứng dụng tranh CPU.
- Một batch invalidation xóa hot set làm source load tăng.

Đừng tuyên bố cache là nguyên nhân duy nhất chỉ từ tương quan thời gian. Cần thí nghiệm kiểm soát hoặc profile/counters đủ để bác bỏ các khả năng khác.

## 21. Thiết kế A/B test đáng tin

Để biết cache làm GC và CPU tốt hơn hay xấu đi, thử các cấu hình dưới tải có cùng đặc điểm:

| Nhóm | Cấu hình thử | Điều muốn phân biệt |
| --- | --- | --- |
| A | Không cache tại service, dùng nguồn trực tiếp | Baseline về CPU/app/DB, allocation và latency |
| B | Chỉ Caffeine L1, bounded size/TTL | Tác động retained heap và tránh source |
| C | Chỉ Redis L2, bounded TTL | Tác động codec/RTT, Redis CPU, JVM allocation |
| D | Caffeine L1 + Redis L2 | Hiệu ứng tổng hợp và memory nhiều tầng |
| E | L1+L2 với weight/TTL được điều chỉnh | Tác động capacity/eviction/churn |

**Điều kiện so sánh:**

1. Cùng Java/GC collector, heap size, container CPU/memory limits và JVM flags.
2. Cùng request mix, key cardinality, hot/cold distribution, payload size và write rate.
3. Cùng trạng thái nguồn; nếu làm benchmark độc lập, tránh làm DB bị nóng/lạnh khác nhau giữa nhóm.
4. Có giai đoạn **warm-up tách biệt** và đo cả cold-start lẫn steady-state.
5. Tỷ lệ lỗi, retry, timeout và stale response phải giống contract; đừng tối ưu bằng cách bỏ qua correctness.
6. Thu đủ thời gian để quan sát GC cycle và TTL/eviction, không chỉ vài giây.
7. Lặp lại và dùng khoảng tin cậy/phân bố, không tuyên bố thắng từ một lần chạy nhiễu.

Nếu chạy A/B trực tiếp trên production, tránh để hai nhóm vô tình cạnh tranh một nguồn DB tới mức làm baseline lẫn nhau thay đổi. Có thể dùng canary/traffic replay đã được phê duyệt, giới hạn tải và quan sát ảnh hưởng trên các hệ thống dùng chung.

## 22. Cold cache và warm cache phải đo riêng

### Cold-start

~~~text
Deploy 20 instance mới:
  L1 Caffeine trống.
  Redis L2 có thể ấm hoặc đang đổi namespace.
  Nhiều key cùng miss, loader tạo nhiều object.
~~~

Ở giai đoạn này, CPU/GC có thể tăng vì:

- Gọi nguồn nhiều hơn, tạo result set và DTO tạm.
- Deserialize nhiều kết quả Redis để populate L1.
- Thêm cache key/value nhanh làm tăng retained heap.
- Chạy warm-up batch đồng thời với user traffic.

### Steady-state

Khi working set ổn định, L1 hit cao có thể giảm allocations. Tuy nhiên live set lớn hơn vẫn có thể tạo marking/GC work. Nếu TTL hết hàng loạt, chu kỳ miss/GC spike vẫn lặp.

**Không báo cáo một con số CPU “có cache” mà không nói cold/warm**, vì hai giai đoạn có đặc điểm rất khác. Với rolling deployment, cold-start có thể xuất hiện thường xuyên và đáng kể đối với SLO.

## 23. Tối ưu theo nguyên nhân, không theo khẩu hiệu

| Triệu chứng | Giả thuyết cần kiểm tra | Thử nghiệm |
| --- | --- | --- |
| Heap live set tăng mạnh | Cache giữ nhiều object/graph lớn | Bounded size/weight, giới hạn cardinality, bỏ key lạnh |
| Allocation MiB/s cao khi Redis hit | Deserialize/JSON/byte buffers | Profile codec, giảm payload, cân nhắc Caffeine L1 |
| GC pause p99 tăng sau cache | Live set/heap headroom/alloc burst | GC log/JFR, giảm weight hoặc thay cache policy |
| Caffeine eviction rate cao | Capacity quá nhỏ hoặc entry churn | Đo working set, TTL/weight và origin QPS |
| CPU Redis cao sau TTL batch | Nhiều expire/GET/SET và request load | TTL jitter, shard/capacity phù hợp, đo command stats |
| CPU JVM tăng nhưng DB QPS giảm | Cache codec/key/serialization CPU | CPU profile từng path; tránh kết luận chỉ từ hit |
| Origin QPS tăng khi L1 nhỏ | Nhiều miss L1; có thể L2 miss/eviction | Phân tích L1/L2 conditional hit; tuning từng tầng |
| p99 tăng dù CPU bình thường | Network RTT, queue, lock, pool wait | Trace wall time, latency Redis/source, CPU throttling |
| Request nhiều sau invalidation | Cache stampede | Single-flight, backpressure, refresh/warm-up chọn lọc |

### Không tối ưu sai mục tiêu

Tăng cache capacity có thể giảm origin QPS nhưng làm heap/live set tăng. Chuyển sang Redis có thể giảm JVM heap nhưng tăng Redis CPU và network cost. Tăng TTL có thể cải thiện hit rate nhưng **tăng tuổi dữ liệu** nếu thiếu invalidation/version. Mọi tối ưu phải qua tiêu chí: latency, resource cost, freshness, correctness và availability.

## 24. TTL, eviction và CPU của maintenance

**TTL ngắn:** entry hết hạn nhanh → miss/load/serialize nhiều hơn, tăng allocation và CPU nguồn. **TTL dài:** hit rate có thể cao hơn nhưng retained heap/Redis memory và rủi ro stale tăng.

Với Caffeine, expiration/eviction được thực hiện thông qua cơ chế maintenance của cache; thời điểm thu hồi bộ nhớ không nhất thiết trùng chính xác mốc hết hạn. Với Redis, expire/evict và memory management tiêu thụ CPU server. **Đừng nhầm key đã hết hạn logic với object đã được GC thu hồi lập tức.**

### Phối hợp TTL nhiều tầng

~~~text
Source value được xác minh lúc 10:00, hardDeadline 10:05.
L2 Redis nhận value lúc 10:00, TTL tối đa 5 phút.
L1 Caffeine được fill từ L2 lúc 10:04:59.

Sai: L1 đặt TTL 2 phút mới, giữ snapshot tới 10:06:59.
Đúng: clamp L1 theo remaining hardDeadline khoảng 1 giây
      (trừ safety margin) hoặc không cache nếu đã quá hạn.
~~~

TTL dài/short khác nhau giữa tầng **không tự bảo đảm freshness**. Khi L2 hit nhưng data đã cũ, L1 put lại có thể kéo dài tuổi nguồn ngoài ý muốn. Nếu dữ liệu đổi tại DB, invalidation sau commit và version barrier vẫn phải hoạt động.

## 25. Cache stampede: CPU/GC tăng dù hit rate bình thường phần lớn thời gian

Một hot key hết hạn giữa lúc có 1.000 request/giây, source load mất 100 ms. Không có gộp tải, có thể có hàng chục request cùng bắt đầu nạp, tạo hàng loạt object/buffer, đẩy CPU/GC lên và có thể làm DB timeout.

**Single-flight theo key** cho phép một leader thực hiện source load, các follower chờ kết quả/failure dùng chung. Nó làm giảm công việc trùng nhưng không tạo ra nhiều cache hit; follower vẫn có latency chờ. Khi leader thất bại, các follower có thể đồng loạt nhận lỗi, nên cần retry budget/backoff/circuit breaker để tránh bão retry ở đợt sau.

Các cơ chế bổ sung:

- **TTL jitter** phân tán hết hạn **nhiều key** nạp cùng batch, không ngăn stampede của **một hot key**.
- **Refresh chủ động/stale-while-revalidate** nếu dữ liệu được phép stale theo contract.
- **Bounded concurrent source loads** trên toàn service hoặc theo tenant/key group.
- **Selective warm-up** sau triển khai, không nạp tất cả key khiến GC/source quá tải.
- **Version/generation** để loader cũ không công bố stale value sau invalidation.

Khi GC/CPU spike trùng thời điểm TTL, kiểm tra **source_load_total**, **singleflight_leaders/joins**, **cache miss**, **allocation rate** và **GC events** trên cùng timeline để xác định có stampede hay chỉ eviction do memory pressure.

## 26. Bảo vệ tính đúng đắn khi tối ưu GC

Tái sử dụng object có thể tiết kiệm allocation nhưng không được đánh đổi correctness:

- **Immutable value:** tránh request này mutate DTO cache làm request khác thấy dữ liệu bị sửa.
- **Key phân tách tenant/quyền/locale/currency:** đừng dùng chung object không tương đương để tăng hit rate.
- **Invalidation sau commit:** không cache DTO chưa commit và không xóa cache quá sớm khiến loader nạp bản cũ.
- **Version-aware update:** hai writer hoặc loader concurrent không ghi phiên bản cũ đè phiên bản mới.
- **Read-your-writes:** người dùng vừa ghi version N không nhận entry có version thấp hơn N chỉ vì đó là hit nhanh.
- **Negative cache:** `ABSENT` hợp lệ khác lỗi DB timeout; không biến timeout thành một giá trị rỗng “rẻ CPU”.

Một chương trình benchmark có cache trả sai nhưng tiêu thụ ít CPU **không phải** kết quả tối ưu hợp lệ. Thống kê stale hit, version mismatch và lỗi cần nằm cạnh CPU/GC khi đánh giá.

## 27. Case study: cache 50.000 sản phẩm làm heap tăng

**Bối cảnh giả định:**

~~~text
Spring Boot service, Java 17, Caffeine L1 trước Redis L2.
Read QPS:                        3.000/s.
Cached product detail entries:  50.000.
Payload trung bình:             4 KiB/entry (ước lượng).
L1 hit:                         92%.
Sự cố: sau deploy mới, GC pause p99 tăng, pod CPU tăng.
~~~

50.000 × 4 KiB ≈ **195 MiB payload ước lượng**, chưa kể key, object graph và metadata. Nếu mỗi JVM cache toàn bộ tập này và service có 20 JVM, footprint tổng có thể lớn hơn nhiều so với một Redis dùng chung, dù mỗi JVM có giới hạn heap riêng.

### Giả thuyết

1. Value Java nặng hơn payload JSON do nested collections/string.
2. Warm-up cùng lúc 50.000 entry tạo allocation burst và đẩy live set lên cao.
3. Trước đó L1 chỉ giữ 10.000 hot keys; sau deploy `maximumSize` tăng quá rộng, giữ nhiều key lạnh.
4. Serializer mới tạo DTO và bản sao map dư thừa.
5. Heap limit/CPU quota thay đổi ở lần deploy, không phải do cache policy.

### Quy trình kiểm tra

1. Chụp baseline trước deploy: heap live after GC, allocation rate, GC pause p95/p99, CPU, cache size, L1/L2 hit, origin load.
2. Đọc GC logs/JFR để xác định object nào được giữ và phương thức nào sinh allocations.
3. So sánh heap/CPU quota, Java version, collector và profile traffic trước/sau.
4. Thử canary với `maximumSize(10.000)` hoặc `maximumWeight` hiệu chuẩn; giữ các điều kiện khác.
5. Nếu giảm L1 gây tăng Redis QPS nhưng không tăng origin QPS và giúp GC/p99, đây có thể là đánh đổi tốt.
6. Đo lại sau warm-up và trong thời gian TTL/invalidation để tránh kết luận từ trạng thái tạm.

### Cách đánh giá

Không chọn cấu hình chỉ vì GC pause giảm. Nếu giảm cache size khiến Redis/DB load tăng mạnh, latency hoặc chi phí tổng có thể xấu. Chọn phương án tối thiểu hóa **resource cost trên request hợp lệ** trong giới hạn SLO và consistency.

## 28. Test plan và checklist đo lường

### Ma trận kiểm thử

| Kịch bản | Phải quan sát |
| --- | --- |
| L1 hit tần suất cao với DTO bất biến | Allocation bytes/op và CPU lookup, HTTP serialization vẫn tồn tại |
| Redis hit với JSON lớn | JVM allocations/deserialization CPU, Redis server CPU và RTT |
| L1 capacity tăng gấp đôi | Live heap, old-gen occupancy, GC pause/CPU, origin QPS |
| TTL giảm từ 5 phút còn 30 giây | Miss/load/alloc rate tăng hay freshness cải thiện |
| TTL quá dài, dữ liệu đổi thường | Stale hit và độ trễ invalidation, không chỉ GC |
| Warm-up hàng chục nghìn key | CPU/GC spike, memory headroom và origin load |
| Invalidation hàng loạt | Single-flight/circuit breaker có ngăn stampede không |
| Redis unavailable | App fallback có làm DB/GC quá tải không |
| Một object cache chứa collection mutable | Request song song không làm hỏng value |
| Cache key cardinality tăng 100 lần | Cache size/eviction/live heap và hit rate có suy giảm không |
| Container CPU limit bị giảm | CPU throttling/GC latency có thay đổi không |
| G1 so với collector khác | Thí nghiệm riêng, không trộn với thay đổi cache |

### Checklist trước khi báo cáo kết quả

- [ ] Ghi rõ Java version, GC collector, `-Xms`/`-Xmx`, container CPU/memory quota.
- [ ] Đo **allocation rate**, live heap sau GC và **GC pause p95/p99**; không chỉ heap used tức thời.
- [ ] Đo CPU app, GC overhead và CPU Redis/source ở **các tiến trình riêng**.
- [ ] Phân biệt L1 hit, L2 conditional hit, origin loads và request failures.
- [ ] Thu JFR/GC logs hoặc profiler để tìm đúng stack gây allocation/CPU.
- [ ] Có số đo Redis `INFO cpu/stats/memory`, egress và latency nếu dùng Redis L2.
- [ ] Đo cold cache sau rollout và steady-state trong các khoảng riêng.
- [ ] So sánh cùng request mix, key cardinality, payload, update rate, JVM flags và heap/quota.
- [ ] Giám sát TTL/eviction, cache churn, invalidation và source load spike.
- [ ] Có **single-flight, backpressure, retry budget** nếu nguồn dễ bị dồn tải khi miss.
- [ ] Đánh giá value immutability, authorization, version và freshness, không tối ưu bằng cache sai.
- [ ] Báo cáo CPU/core và memory/bytes theo request, thêm p95/p99 latency và cost end-to-end.
- [ ] Không đưa cache key/user ID/token làm nhãn metric cardinality cao.
- [ ] Nhắc rõ số đo minh họa và độ bất định, không coi một lần benchmark là kết luận cuối.

## 29. Bài tập tình huống

### A. Hit rate cao mà GC vẫn tăng

Một service thêm Caffeine và đạt L1 hit 98%, nhưng heap live set tăng từ 400 lên 900 MiB, GC CPU cũng tăng. Có thể kết luận cache làm giảm resource cost chưa?

**Gợi ý:** chưa. Hit rate cao có thể giảm source load nhưng tăng retained heap và GC marking. Cần đo CPU app, GC, Redis/source, p99 và memory cost trước/sau; thử giới hạn weight/hot set.

### B. Redis hit nhưng CPU app tăng

Ứng dụng không cache dùng query đơn giản trả ít trường. Sau khi dùng Redis, mỗi hit deserialize JSON 200 KiB thành hàng nghìn object, CPU app tăng. Nguyên nhân nào cần kiểm tra?

**Gợi ý:** codec allocations, payload lớn, nested collections, serialization HTTP, object lifetime; có thể giảm payload hoặc dùng L1 cache chọn lọc nếu phù hợp.

### C. Tính origin QPS và CPU tại ứng dụng

Với Q=4.000/s, h1=80%, h2=75% trên L1 miss, c1=0,02 ms, c2=0,25 ms và co=0,60 ms, tính origin QPS và CPU cores của các bước mô hình.

**Gợi ý:** 800 Redis lookups/s, 200 origin loads/s và khoảng **0,4 core** cho các bước đã liệt kê; không phải toàn bộ CPU của ứng dụng hay database.

### D. Chọn maximumSize hay maximumWeight?

Một cache chứa 1.000 key nhỏ 2 KiB và 100 key lớn 20 MiB. `maximumSize(1100)` có bảo đảm RAM không vượt 200 MiB không?

**Gợi ý:** không. Entry count không giới hạn bytes; riêng 100 value lớn đã xấp xỉ 2.000 MiB payload. Cần weight/size policy, phân tách nhóm key hoặc tránh cache object quá lớn.

### E. GC pause thấp nhưng CPU cao

Sau khi chuyển từ G1 sang concurrent GC, pause giảm nhưng CPU tổng tăng. Điều đó chứng minh cache gây ra vấn đề không?

**Gợi ý:** không. Collector khác có cách phân bố work và CPU khác; phải tách thí nghiệm collector khỏi cache policy, kiểm tra concurrent GC CPU và throttling.

### F. TTL ngắn dẫn đến cache churn

Product detail TTL 5 giây, mỗi lần load từ nguồn mất 100 ms và tạo 200 KiB object tạm. Khi traffic phân bố thưa, hit rate thấp, eviction/miss tăng. Bạn sẽ đo và thay đổi gì?

**Gợi ý:** source QPS, allocation MiB/s, GC frequency, TTL và key reuse. Có thể tăng TTL nếu freshness cho phép, dùng event invalidation/version hoặc chỉ cache key nóng, tránh nạp key lạnh.

### G. Sau invalidation có đợt GC spike

100 hot keys bị xóa cùng lúc. Nhiều request lập tức load lại, GC p99 tăng. TTL jitter có giải quyết hoàn toàn không?

**Gợi ý:** không, đây là invalidation-driven miss. Cần single-flight, concurrency limit, dàn warm/refresh và backpressure; TTL jitter chỉ phân tán expiration tự nhiên của nhiều key.

### H. Báo cáo chi phí tổng

Sau thêm Redis, JVM CPU giảm 20% và origin DB QPS giảm 80%, nhưng Redis dùng thêm một cụm 3 node và egress liên vùng tăng. Nên báo cáo thế nào?

**Gợi ý:** trình bày chi phí CPU/RAM JVM **và** Redis/DB/network, hit rate có điều kiện, p99, availability, freshness. “JVM CPU giảm 20%” không đủ kết luận tổng chi phí hệ thống giảm.

## Tổng kết

**Đo ảnh hưởng của cache đến bộ gom rác và CPU** đòi hỏi nhìn đồng thời **đối tượng được giữ lại, cấp phát mới, GC pause/CPU, CPU của ứng dụng, Redis, nguồn dữ liệu và độ trễ end-to-end**. Caffeine L1 có thể tránh nhiều allocations và network hops nhưng giữ object graph sống lâu, làm tăng heap/marking; Redis L2 giải phóng một phần heap ứng dụng nhưng mỗi hit vẫn có CPU codec/network và Redis server phải làm việc. TTL, eviction, capacity, refresh và cache stampede đều thay đổi phân phối CPU/GC theo thời gian.

Hãy đo **L1/L2 hit riêng, origin loads, allocation MiB/s, live heap sau GC, GC pause p95/p99, CPU process/container và Redis metrics** trong cả cold-start lẫn steady-state. Dùng **GC logs, JFR/CPU profiler và A/B test có kiểm soát** để tìm nguyên nhân, rồi tối ưu value format, key cardinality, size/weight, TTL, warm-up và giới hạn nguồn tải. Một giải pháp cache tốt không chỉ có hit rate cao mà còn có **resource cost phù hợp, p99 đạt SLO, dữ liệu đúng phiên bản và độ mới được đáp ứng**.
