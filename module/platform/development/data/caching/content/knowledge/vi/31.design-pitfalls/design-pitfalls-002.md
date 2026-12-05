# Xem tỷ lệ trúng cao là bằng chứng hệ thống luôn nhanh

## 1. Lỗi thiết kế: 99% cache HIT nhưng người dùng vẫn thấy chậm

Trong chương **Lỗi thiết kế** của **DATA_CACHING**, một ngộ nhận phổ biến là: *“Cache hit rate đã lên 99%, nghĩa là ứng dụng gần như luôn nhanh.”* Cách suy luận này nhầm **tỷ lệ tránh một lần nạp dữ liệu** với **phân phối thời gian hoàn thành một request**. Mục tiêu của cache là giảm độ trễ và tải nguồn **mà vẫn giữ tính đúng đắn, độ mới và dung lượng**; một con số HIT đẹp không tự chứng minh bất cứ mục tiêu nào đã đạt.

Giả sử dịch vụ Spring Boot trả thẻ sản phẩm qua Caffeine/Redis. Trong 100.000 request:

- 99.000 request có usable cache HIT, hoàn thành thao tác cache trong khoảng 8 ms.
- 1.000 request MISS, phải đọc DB và đôi khi gọi nhà cung cấp, mất khoảng 1.500 ms.
- Business API còn phải làm authorization, mapping, response serialization và ghi HTTP response.

Nếu tạm đơn giản hóa và giả sử **toàn bộ thời gian API chỉ là hai mức trên**, thời gian trung bình là:

\[
E[T] = 0{,}99 \times 8 + 0{,}01 \times 1500 = 22{,}92\text{ ms}.
\]

Trung bình chỉ 22,92 ms có thể khiến dashboard trông rất đẹp, nhưng vẫn có **1.000 request mất 1,5 giây**. Theo định nghĩa percentile nearest-rank ở ví dụ hai mức rời rạc, p99 tại đúng ngưỡng 99% có thể bằng 8 ms, còn **p99.9 = 1.500 ms**. Nếu HIT giảm nhẹ xuống 98,5% với 1,5% MISS, p99 sẽ rơi vào nhánh 1,5 giây. Đây là lý do không được phát biểu giản lược “99% HIT nhất định làm p99 chậm”: **mốc phân vị, phân phối có điều kiện và tỷ lệ MISS chính xác đều quan trọng**.

### 1.1. Một request có thể được đánh dấu HIT nhưng API vẫn chậm

~~~mermaid
flowchart TD
    HTTP["HTTP GET /products/{id}/card"] --> AUTH["Xác thực / kiểm quyền"]
    AUTH --> L1{"Caffeine L1"}
    L1 -- HIT --> MAP["Validate DTO / map"]
    L1 -- MISS --> L2{"Redis L2"}
    L2 -- HIT --> MAP
    L2 -- MISS --> DB["PostgreSQL hoặc source HTTP"]
    DB --> PUT["Ghi Redis / Caffeine"]
    PUT --> MAP
    MAP --> OUT["JSON serialize / network response"]
~~~

Một request HIT Redis vẫn có thể mất thời gian ở network RTT, connection pool, decompress/JSON decode, authorization, mapping hoặc gửi body lớn. Ngược lại, một cache MISS có thể được nguồn trả rất nhanh vì DB buffer cache đã nóng. **HIT/MISS không phải tên thay thế cho “nhanh/chậm”.**

### 1.2. Hai câu hỏi phải đánh giá độc lập

| Câu hỏi | Đo cái gì? | Dấu hiệu chưa đủ |
| --- | --- | --- |
| Cache có tránh được việc tải nguồn? | Usable HIT, source calls/request, DB QPS | Redis raw HIT |
| Request có hoàn thành đúng SLO? | API p50/p95/p99/p99.9, error rate, timeout | Cache hit rate |
| Cache HIT có thực sự nhanh? | HIT-conditioned API latency, Redis RTT, decode time | GET trả bytes |
| MISS có được bảo vệ? | MISS-conditioned latency, max source in-flight, duplicate loads | Chỉ đếm MISS |
| Dữ liệu HIT có được phép phục vụ? | Scope, source revision, freshness checks | Key tồn tại |
| Tối ưu có đáng chi phí? | DB saved work, Redis RAM/RTT, JVM heap/GC, total cost | HIT % đơn độc |

**Quy tắc cốt lõi:** chỉ xem hit rate là một chỉ số hiệu quả lưu trữ/lookup, còn hiệu năng phải được khẳng định bằng **độ trễ cuối cùng người dùng thấy** và **tải nguồn thực tế**.

### 1.3. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Định nghĩa đúng raw Redis HIT, logical HIT, usable HIT và HIT theo từng tầng Caffeine/Redis.
2. Tính thời gian trung bình theo HIT/MISS, nhưng không suy percentile bằng cách cộng/trung bình các percentile.
3. Giải thích vì sao 98–99% HIT vẫn có thể khiến p99/p99.9 bị chi phối bởi MISS hoặc HIT chậm.
4. Phân tích network RTT, serialization, GC, lock/pool wait và dependencies ngoài vùng cache.
5. Nhận diện TTL expiry burst, cache stampede, hot keys và dồn tải gây độ trễ phi tuyến.
6. Phát hiện negative caching, stale HIT, tenant scope mismatch và HIT “ảo” trong metrics.
7. Thiết kế dashboard, tracing và benchmark phân chia theo outcome/tier/route.
8. Đưa ra quyết định TTL, Caffeine L1, Redis L2, key, eviction và fallback dựa trên SLO, không dựa vào HIT %.
9. Kiểm tra hiệu quả với những thay đổi về workload, traffic skew, concurrency và deployment.
10. Viết runbook xử lý khi cache hit rate cao nhưng người dùng vẫn than chậm.

## 2. “HIT rate” là gì? Không biết mẫu số thì không thể kết luận

### 2.1. Hit rate cơ bản chỉ đúng khi định nghĩa tập sự kiện

Giả sử một logical cache chỉ có hai outcomes:

\[
h = \frac{N_{\text{hit}}}{N_{\text{hit}}+N_{\text{miss}}}.
\]

Đây là tỷ lệ *cache lookup* hit, **không nhất thiết** là tỷ lệ *HTTP request* tránh được nguồn. Một request có thể lookup 20 keys; một batch Redis `MGET` có thể trả 100 entries chỉ trong một command; một request không có lookup nào. Mẫu số và đơn vị tính phải được ghi ngay trong dashboard.

Ví dụ:

~~~text
100 HTTP requests
  80 requests lookup 1 key
  20 requests lookup 10 keys

Total logical lookups:
    80*1 + 20*10 = 280

Hits: 270
Misses: 10
Cache lookup hit rate = 270 / 280 = 96.4%

Nếu 10 misses tập trung vào 10 requests khác nhau,
HTTP request nào đó vẫn phải gọi nguồn,
và một vài request thậm chí có nhiều misses.
~~~

Hit rate theo keys có thể cao dù những request quan trọng nhất luôn MISS. Vì vậy metric `cache_lookup_total` và metric `http_requests_total` không được dùng thay mẫu số cho nhau.

### 2.2. Raw Redis HIT khác usable HIT

Một lệnh `GET` Redis có thể trả bytes mà ứng dụng **không được dùng**:

- Value đã quá `freshUntil` theo nghiệp vụ dù Redis TTL chưa hết.
- `sourceRevision` thấp hơn `requiredRevision` đã commit.
- Tenant/principal/entitlement scope không khớp.
- DTO không deserialize được vì schema version hoặc dữ liệu bị hỏng.
- Value có kiểu đúng nhưng không hợp lệ theo domain validation.
- Negative-cache marker được hiểu là “đã tìm thấy sản phẩm”.

Định nghĩa hữu ích:

~~~text
raw_redis_hit_rate =
    GET responses returning bytes / all Redis GET attempts

usable_cache_hit_rate =
    cache entries validated AND served
    / logical cache lookup attempts

source_avoidance_per_request =
    requests not calling source for cached dependency
    / eligible requests
~~~

Phải **ghi nhận CACHE_IO_ERROR riêng**, không trộn timeout với MISS. Với negative caching, có thể định nghĩa `NEGATIVE_HIT` riêng `HIT_VALID`. Nếu một cache HIT bị freshness validator từ chối, đừng cộng nó vào *usable* HIT.

### 2.3. Caffeine L1 và Redis L2 có mẫu số khác nhau

Trong ứng dụng có L1 Caffeine và L2 Redis:

~~~text
100 incoming eligible requests:
  80 Caffeine L1 HIT
  20 L1 MISS -> Redis
      15 Redis L2 HIT
       5 Redis L2 MISS -> source

L1 lookup hit rate = 80 / 100 = 80%
L2 conditional hit rate = 15 / 20 = 75%
End-to-end usable cache avoidance = (80 + 15) / 100 = 95%
Source required for cached dependency = 5 / 100 = 5%
~~~

Không cộng 80% + 75% thành 155%, cũng không lấy trung bình 77,5% để đại diện hệ. Đối với phân phối HIT/MISS có điều kiện, **mẫu số Redis chỉ là tập request đã MISS L1**, không phải toàn bộ request.

### 2.4. HIT theo số key không đại diện giá trị của request

Giả sử cache trả HIT 999 lần cho API public không quan trọng, nhưng MISS một lần ở API giao dịch quan trọng. Overall hit rate 99,9% vẫn không chứng minh giao dịch có SLA tốt.

Theo dõi hit/miss theo **route template**, feature hoặc class latency/SLO, và khi cần theo cache name/tier. Không phân nhóm bằng raw `userId`, `productId` hoặc `cacheKey` vì cardinality, privacy và chi phí giám sát.

### 2.5. Value size làm HIT rate thiếu thông tin

~~~text
99% HIT là các product IDs có value 1 KiB.
1% HIT là value 8 MiB.

Một vài large HIT:
    Redis transfer chậm,
    deserialize cấp phát nhiều object,
    JVM GC và HTTP response chậm.
~~~

Đếm mỗi HIT là một đơn vị như nhau bỏ qua payload size, CPU decode và network bytes. Bổ sung histogram về **value bytes**, decode duration, Redis RTT, GC và số request phải trả body lớn.

### 2.6. HIT của Spring Cache không xác nhận cache được đặt đúng chỗ

Nếu một `@Cacheable` method trả DTO rất nhanh khi HIT nhưng controller vẫn làm ba truy vấn khác, hit rate có thể 99% còn request p99 không thay đổi. Cũng có thể cache quá sâu: method được gọi 30 lần mỗi request và đều HIT, khiến lookup hit metric lớn nhưng đường dài vẫn gồm 30 Redis RTT. Cần biết **call graph** và số lượt trao đổi network thực sự.

### 2.7. HIT rate cao có thể là metric sai

Các lỗi instrument phổ biến:

- Đếm value non-null là HIT dù value đến từ DB sau MISS.
- Dùng Redis command success làm cache HIT dù `GET` trả `nil`.
- Coi deserialize error hoặc timeout là MISS.
- Reset counters sau restart một instance nhưng không đổi nhãn build.
- Tổng hợp ratio trung bình của các nodes thay vì tổng hit/tổng lookup.
- Trộn cache HIT của local Caffeine với Redis HIT không cùng denominator.
- Bỏ qua requests lỗi hoặc timeout khỏi metric API.

Một dashboard có một ô **“cache hit 99%”** mà không mô tả mẫu số, origin đo, outcome taxonomy và các filters thì không đủ làm bằng chứng thiết kế.

## 3. Mô hình độ trễ: tỷ lệ HIT không quyết định p95/p99

### 3.1. Trung bình theo hai nhánh chỉ là một phần câu chuyện

Nếu mỗi request thuộc đúng một trong hai đường HIT/MISS, ta có:

\[
E[T] = P(H)E[T\mid H] + P(M)E[T\mid M],
\]
\[
P(H)+P(M)=1.
\]

Ví dụ 98% HIT với tổng latency 10 ms, 2% MISS với tổng latency 1.000 ms:

\[
E[T] = 0{,}98 \times 10 + 0{,}02 \times 1000 = 29{,}8\text{ ms}.
\]

Tuy trung bình dưới 30 ms, 2.000 trong 100.000 requests có thể mất 1 giây. Đây là ví dụ hai điểm để thấy logic, không phải benchmark đã đo.

### 3.2. Phân vị của hỗn hợp không phải trung bình phân vị

Không dùng công thức sai:

~~~text
p99(API) = hit_rate*p99(HIT)
           + miss_rate*p99(MISS)
~~~

Với hai nhánh và phân phối độ trễ có điều kiện \(F_H(t),F_M(t)\), phân phối tổng là:

\[
F_T(t)=hF_H(t)+(1-h)F_M(t).
\]

Muốn biết p99, phải tìm ngưỡng \(t\) sao cho \(F_T(t)\ge 0{,}99\). Trong dữ liệu thực, HIT/MISS distributions có thể chồng lấn: Redis HIT chậm đôi khi lâu hơn DB MISS nhanh. Tính percentile từ histograms/measurements thực của **toàn bộ requests**, không từ các percentile rời rạc.

### 3.3. Nhạy cảm khi MISS gần ranh giới p99

Với mô hình mọi HIT đúng 10 ms và mọi MISS đúng 1.000 ms:

| Usable HIT | MISS | p95 (nearest-rank) | p99 (nearest-rank) | p99.9 (nearest-rank) |
| --- | --- | --- | --- | --- |
| 99,9% | 0,1% | 10 ms | 10 ms | 10 ms tại đúng ranh giới |
| 99,0% | 1,0% | 10 ms | 10 ms | 1.000 ms |
| 98,5% | 1,5% | 10 ms | 1.000 ms | 1.000 ms |
| 95,0% | 5,0% | 10 ms | 1.000 ms | 1.000 ms |
| 90,0% | 10,0% | 1.000 ms | 1.000 ms | 1.000 ms |

Bảng dùng nearest-rank với số lượng request đủ lớn và đúng tỷ lệ rời rạc, chỉ minh họa ranh giới; một hệ thực có variance, queueing và correlation nên không có bước nhảy lý tưởng này. Ở mức đúng 99,9% HIT, p99.9 có thể vẫn ở ngưỡng HIT, **nhưng các request MISS vẫn hiện hữu**. Muốn đánh giá SLO 1.000 ms, đo tỷ lệ thực `T > 1000 ms` và error budget thay vì chỉ một percentile.

### 3.4. Mô hình thực nên phân tách các bước trong request

Một HTTP request có thể bao gồm:

\[
T_{\text{request}} =
T_{\text{queue}} + T_{\text{auth}} + T_{\text{cache}} +
T_{\text{source-if-needed}} + T_{\text{mapping}} +
T_{\text{response}} + T_{\text{other}}.
\]

Đây là sơ đồ trực giác cho **một đường tuần tự**. Khi các bước chạy song song, tổng thời gian thực theo **critical path**, không phải cộng mọi span duration. Nếu cache HIT ở `T_cache` nhưng `T_auth` hoặc `T_other` chiếm phần lớn, HIT rate cao không làm request nhanh.

### 3.5. Latency của cache HIT cũng có phân phối đuôi

Ví dụ một Redis GET phần lớn 2 ms nhưng đôi khi 150 ms vì reconnect/pool queue. Nếu GET HIT, ứng dụng vẫn ghi `cache.outcome=hit`, trong khi API p99 cao. Vì vậy cần ít nhất:

~~~text
API p50/p95/p99 by route
API p95/p99 conditioned on cache path
cache logical lookup p95/p99
Redis GET client RTT p95/p99
JDBC/source p95/p99
source fallback p95/p99
timeouts/errors/retries
~~~

Metric “HIT count” không thay histogram cho `T_hit`.

### 3.6. Percentile không nên trộn route, node và thời gian tùy tiện

Một node B có 100.000 request nhanh không làm p99 của route checkout ở node A tốt hơn chỉ vì dashboard tổng hợp chung. Không lấy trung bình hai p99 theo node: percentiles không có tính tuyến tính như counts. Gộp **histograms với bucket boundaries tương thích** hoặc raw observations phù hợp, theo route/status/window, và giữ traffic weights đúng.

Một p99 dài hạn có thể che một cửa sổ 5 phút vừa xảy ra TTL avalanche; quan sát thêm short-window burn rate, p99 theo từng deployment version và end-user region.

### 3.7. Không lấy trace đã sample làm toàn bộ phân phối

Traces được sampling 1% hoặc tail-sample chủ đích có thể ưu tiên slow/error requests. Dùng chúng để thấy **tại sao request chậm**, không lấy 20 traces làm cơ sở tính chính xác HIT rate/p99 toàn hệ. Dùng request metrics và histogram đếm mọi observation theo thiết kế.

## 4. Cache HIT cũng có chi phí: RTT, giải mã, contention và GC

### 4.1. Caffeine HIT và Redis HIT là hai đường có chi phí khác nhau

~~~mermaid
flowchart LR
    APP["JVM Spring Boot"] --> L1{"Caffeine in-process"}
    L1 -- HIT --> RES["Trả DTO"]
    L1 -- MISS --> L2{"Redis qua network"}
    L2 -- HIT --> DEC["Decode / validate"]
    DEC --> RES
    L2 -- MISS --> SRC[("DB hoặc HTTP nguồn")]
    SRC --> L2
~~~

**Caffeine HIT** thường tránh network nhưng vẫn có chi phí tính key/hash, lookup, synchronization nội bộ, validation và đôi khi tạo object/JSON sau đó. **Redis HIT** cần ít nhất một remote read operation (hoặc một bước trong pipeline), có connection acquisition, RTT, Redis xử lý lệnh, transfer bytes, decode và chuyển đổi DTO.

Định nghĩa HIT mà không ghi tầng rất dễ đánh giá sai:

~~~text
Request R1:
  Caffeine HIT              0.08 ms
  DTO mapping               2.0 ms

Request R2:
  Caffeine MISS             0.08 ms
  Redis GET                15.0 ms
  JSON deserialize         20.0 ms
  DTO mapping               2.0 ms

Cả R1 và R2 đều là "cache-served" requests,
nhưng đường của R2 tốn hơn R1 trên 10 lần.
~~~

Các số chỉ minh họa. Không giả định Caffeine có latency cố định: object contention, heap pressure hoặc JVM GC có thể làm cả đường local chậm.

### 4.2. Round trips tuần tự có thể triệt tiêu lợi ích

Một endpoint cần 30 trường độc lập và implementation gọi Redis `GET` 30 lần **tuần tự**:

\[
T_{\text{network floor}}\approx N_{\text{round trips}}\times RTT.
\]

Nếu RTT quan sát gần 2 ms, chỉ chi phí 30 lượt có thể gần 60 ms trước khi tính decode/logic; đây là ước tính bậc độ lớn, không phải upper/lower bound cứng dưới congestion, pipelining hoặc parallelism.

~~~text
Implementation A:
  for 30 keys:
      Redis GET(key)  // 30 sequential awaits

Implementation B:
  Redis MGET(keys)    // fewer round trips when topology allows

Implementation C:
  redesign DTO/cache unit for actual access pattern
~~~

`MGET`/pipelining có overhead payload, command/server CPU, và Redis Cluster hash-slot/topology constraints tùy client. Giảm round trips giúp request latency nhưng có thể làm cache value quá lớn hoặc cập nhật sai granularity; phải đo và cân bằng.

### 4.3. Lớn về bytes và lớn về object graph không giống nhau

Redis HIT value 2 MiB có thể:

- Tốn thời gian network transfer.
- Tốn CPU decompress/decrypt/deserialize.
- Cấp phát nhiều Java objects/collections trên heap.
- Làm garbage collector phải xử lý live set hoặc allocation churn.
- Tốn serialization lần nữa khi trả HTTP JSON.

Một DTO lớn từ Redis không chắc nhanh hơn query DB được tối ưu chỉ lấy vài cột. Cần đo **serialized size p50/p95/p99**, decode duration, allocations/GC, Redis egress và API response size. Khi cần, lưu **projection nhỏ theo use case** thay vì cache cả ORM entity graph.

### 4.4. Connection pool wait có thể làm Redis HIT rất chậm

~~~text
cache.lookup total                     190 ms
  Redis client connection wait         150 ms
  Redis network / command               25 ms
  Deserialize + validate                15 ms
Result: cache HIT
~~~

Nếu Redis server processing nhanh, nâng Redis CPU không giải quyết 150 ms chờ connection. Kiểm client pool pending, max connections, thread scheduling, timeouts và network. Không tăng connection count vô hạn: Redis server/file descriptor/memory và tổng số JVM cũng có giới hạn.

### 4.5. Redis Cluster và failover ảnh hưởng đuôi HIT

Trên Redis Cluster, client có thể trải qua `MOVED`/`ASK` redirect, topology refresh hoặc reconnect. Trong failover, một HIT ở đường logic có thể phải retry và tốn hàng trăm ms; một số request sẽ ERROR rồi fallback. Đo riêng **Redis client command p99**, redirects/retries/timeouts và server latency. Một số command sau lỗi có thể mang kết quả không xác định (đặc biệt với writes), cần xử lý retry/idempotency đúng.

### 4.6. Caffeine L1 có thể làm JVM GC chậm

Một Caffeine cache lớn giữ nhiều DTO object graphs trên heap:

~~~text
many cached Java objects
  -> larger retained heap / live set
  -> GC work or memory pressure
  -> occasional long pauses / allocation stalls
  -> API tail latency rises even on L1 HIT
~~~

Chỉ nhìn `cache.stats().hitRate()` sẽ không cho biết retained heap, object allocation, CPU hoặc GC pauses. Đo heap used, GC pause histogram, allocation rate, evictions, Caffeine maximumSize/maximumWeight, DTO size và response latencies. Không giả định tất cả GC collectors cùng có cùng pause profile; kiểm runtime thật.

### 4.7. L1 cache không tự invalidated khi Redis thay đổi

Nếu Redis đã chứa Product42 rev11 nhưng JVM A Caffeine L1 còn rev10, một L1 HIT rất nhanh vẫn **không đúng freshness**. Việc thêm L1 chỉ để tăng HIT rate có thể vô tình che coherence bug. Kiểm L1 TTL/size, invalidation subscribers, required revision watermark và reconnect policy, không chỉ đo speed.

### 4.8. Instrumentation bản thân cũng có overhead

Một code path Caffeine HIT mất vài microseconds có thể bị chậm đáng kể nếu tạo span tracing/log JSON có raw key **trên mọi HIT** ở 100.000 QPS. Dùng counters/Observation sampling phù hợp, aggregate low-cardinality tags, và chỉ giữ spans đủ hữu ích cho diagnosis. Tránh ghi full cache value, user ID, bearer token hoặc per-key labels.

## 5. HIT một dependency nhưng request vẫn còn rất nhiều việc

### 5.1. Cache một function không phải cache toàn endpoint

~~~mermaid
flowchart TD
    REQ["HTTP GET /checkout/summary"] --> AUTH["Authorization / tenant context"]
    AUTH --> PR["ProductCard cache HIT"]
    PR --> INV["Inventory service HTTP call"]
    INV --> TAX["Tax service HTTP call"]
    TAX --> PAY["Discount/price validation DB"]
    PAY --> SER["Response mapping and JSON"]
    SER --> RET["HTTP response"]
~~~

Nếu ProductCard cache có HIT 99,8% nhưng `InventoryService` p99 = 600 ms, cache ProductCard không thể tự kéo API p99 xuống 20 ms. Nó chỉ loại bỏ **một phần chi phí** của request. Với authorization, availability/price và những dữ liệu cần tươi, các calls khác còn có thể là **bắt buộc**.

### 5.2. Amdahl's law giúp đặt kỳ vọng

Nếu trước khi cache, phần công việc có thể tối ưu bằng cache chiếm fraction \(f\) của tổng latency **trên một đường tuần tự**, và phần đó được tăng tốc hệ số \(s\):

\[
S \approx \frac{1}{(1-f)+f/s}.
\]

Ví dụ công việc cần cache chỉ chiếm 20% thời gian (`f=0.2`) và HIT giúp phần ấy nhanh hơn 10 lần (`s=10`):

\[
S \approx \frac{1}{0.8+0.2/10} \approx 1.22.
\]

Nghĩa là tốc độ end-to-end chỉ tăng khoảng 22%, **dù phần cache rất nhanh**. Công thức là mô hình định hướng, không dùng thay measurements khi có parallel operations, queueing, CPU contention và phân phối latency.

### 5.3. Một request có thể dùng nhiều cached dependencies

~~~text
GET /home:
  cache categories    HIT
  cache promotion     HIT
  cache preferences   HIT
  cache recommendations MISS -> vendor timeout
~~~

Có 3 HIT và 1 MISS trên một request: lookup HIT rate 75%, nhưng request vẫn chậm do một dependency. Nếu một component có probability HIT 95% độc lập với 9 components khác, xác suất **tất cả 10 cùng HIT** xấp xỉ \(0.95^{10}\approx 59.9\%\). Giả thiết độc lập ít khi hoàn toàn đúng (TTL/warmup có correlation), nhưng phép tính cho thấy mỗi lookup tốt chưa chắc end-to-end path tránh được nguồn.

### 5.4. Sequential dependencies và parallel fan-out

Với 3 calls tuần tự mỗi call 50 ms, tổng gần 150 ms; nếu chạy song song có thể gần max(50,50,50) cộng coordination overhead. Nhưng parallel fan-out cũng làm concurrency của downstream cao hơn và một nhánh rất chậm chi phối response.

Tracing nên cho thấy **critical path** chứ không cộng mọi span duration hoặc cho rằng trừ một Redis GET khỏi waterfall sẽ làm p99 giảm bằng chính duration đó.

### 5.5. CPU bottleneck vẫn chậm dù cache đã HIT

Những phần dễ bị bỏ qua:

- Spring Security filter chain, parsing JWT hoặc kiểm resource-level permission.
- JSON encoding, gzip compression, Jackson mapping và validation.
- Large response transfer đến client/mobile network.
- Thread pool saturation hoặc event loop blocked.
- Lock contention trong business service hoặc cache adapter.
- JPA lazy loading dù DTO chính đã cached.
- Garbage collection/CPU throttling của container.

Khi HIT rate tăng mà API p99 đứng yên, cần xem breakdown p99 và CPU/GC/network, không tự kéo TTL cao hơn.

### 5.6. Cache HIT có thể yêu cầu thêm kiểm tra quyền/phiên bản

Nếu cached dữ liệu thuộc tenant hoặc quyền thay đổi liên tục, hệ có thể cần authoritative entitlement check **trước khi phục vụ**. Đó là công việc cần thiết để giữ correctness. Không xóa authorization step để tăng speed vì mục tiêu DATA_CACHING bao gồm **tính đúng đắn**, không chỉ thời gian phản hồi.

Một response bị cho là HIT nhưng thực chất trả DTO của tenant khác là security incident, không phải một success path nhanh.

### 5.7. Độ trễ user-facing có thể khác application latency

API server span kết thúc sau 20 ms nhưng end user nhận toàn bộ JSON sau 500 ms vì TLS/network/client parsing. Nếu yêu cầu là UX, kết hợp Real User Monitoring hoặc synthetic user journeys với server-side metrics; không dùng hit rate hoặc server p99 để khẳng định mọi người dùng toàn cầu đều nhanh.

## 6. MISS ít nhưng có tương quan: TTL avalanche và cache stampede

### 6.1. Tỷ lệ MISS tổng thấp không nói MISS xảy ra lúc nào

Giả sử 1 triệu requests trong một giờ, có 99% HIT. 10.000 MISS có thể rải đều 2,8/s, hoặc **dồn trong 5 giây** vì deploy đổi namespace, Redis restart hay hàng loạt TTL hết cùng lúc. Trong trường hợp dồn:

\[
\text{MISS arrival rate} \approx 10000/5 = 2000\text{ requests/s}.
\]

Một DB chỉ chịu được 200 source reads/s sẽ quá tải dù số tổng MISS trong giờ chỉ 1%. Điều này giải thích tại sao dashboard hit rate trung bình 1 giờ xanh nhưng API p99 có đỉnh đỏ trong một vài phút.

### 6.2. Cùng-key và nhiều-key MISS gây overload khác nhau

**Cùng một hot key:** 1000 requests đồng thời MISS Product42. Nếu không có per-key coalescing, có thể có nhiều duplicate source loads cho cùng Product42.

**Nhiều keys:** 1000 requests MISS 1000 keys khác nhau. Single-flight theo key không giảm được global source concurrency.

~~~text
Per-key protection:
    limit duplicate loads for key K

Global source protection:
    limit total in-flight source operations
    across keys, JVMs, partners and DB pools
~~~

Cần kiểm cả **single-flight/lock** và **bulkhead/rate limiter**; một Redis lock chỉ theo key không phải giải pháp toàn hệ khi nhiều keys lạnh đồng thời.

### 6.3. Local mutex không phải khóa phân tán

~~~text
JVM A: local mutex(Product42) -> one loader in A
JVM B: local mutex(Product42) -> one loader in B
JVM C: local mutex(Product42) -> one loader in C
~~~

Có thể vẫn có ba source loads trong cùng thời gian. `@Cacheable(sync = true)`, `synchronized` hoặc Caffeine local cache không mặc định đảm bảo một loader xuyên JVM. Nếu cần distributed coordination, phải chọn protocol rõ và test multi-process. Redis lease/lock còn phải xử lý expiry, ownership và stale writer bằng fencing/generation khi đúng đắn yêu cầu.

### 6.4. TTL đồng loạt, deploy lạnh và eviction burst

Các trường hợp cần đo:

| Sự kiện | HIT rate nhìn thấy | Tác động ẩn |
| --- | --- | --- |
| Fixed TTL cho nhiều keys cùng lúc | Giảm mạnh trong một cửa sổ ngắn | Source MISS surge |
| Rolling deploy đổi cache prefix/schema | Namespace mới toàn MISS | Thêm tải DB, memory v3+v4 |
| Redis evict vì `maxmemory` | HIT tụt hoặc key churn | Frequent reload, p99 tăng |
| Redis restart/failover | GET lỗi, warmup lại | Retry/fallback storm |
| Caffeine JVM restart | L1 lạnh, Redis L2 còn nóng | Thêm network RTT mỗi read |
| Invalidated hot group | MISS đồng thời nhiều keys | Fan-out refresh, pool saturation |

TTL jitter có thể phân tán expiry, nhưng **không được kéo freshness bound vượt hợp đồng**. Prewarm phải giới hạn tốc độ/concurrency thay vì ồ ạt đọc toàn bộ source.

### 6.5. Một ngưỡng nhỏ có thể gây queueing phi tuyến

Khi request rate đến gần service capacity, queueing latency thường tăng mạnh; một lượng MISS nhỏ có thể đẩy DB pool vào vùng bão hòa. Không được lập luận “tải tăng 1% thì p99 chỉ tăng 1%”.

Một ví dụ mô hình M/M/1 lý tưởng có \( \rho=\lambda/\mu<1 \), mean time in system \(E[T]=1/(\mu-\lambda)\). Khi \(\lambda\) tiến sát \(\mu\), độ trễ tăng mạnh. **Hệ thật không nhất thiết M/M/1**, nhưng nguyên tắc thiết kế là đo capacity headroom, queue depth, p99 và admission rejection cùng MISS bursts.

### 6.6. Cẩn thận với stale-while-revalidate và fallback

Phục vụ stale có kiểm soát có thể giảm nguồn trong một số use cases public, nhưng:

- Value phải đúng tenant/scope và qua validation.
- Stale absolute bound phải phù hợp nghiệp vụ.
- Không phục vụ permission/checkout state cũ khi không được phép.
- Refresh background cần concurrency/rate limit.
- Không che source outage bằng cách báo cache HIT mà không ghi dấu stale.

Một hệ trả toàn stale trong Redis outage có thể đạt 100% "HIT" nhưng **thất bại về độ mới hoặc tính đúng đắn**.

## 7. HIT rate tổng hợp che những nhóm người dùng nào đang chậm?

### 7.1. Một con số toàn hệ có thể giấu route quan trọng

Giả định mỗi request có đúng một logical cache lookup:

| Route | Requests/giờ | Usable HIT | API p99 |
| --- | ---: | ---: | ---: |
| `GET /public/categories` | 900.000 | 99,9% | 30 ms |
| `GET /products/{id}/card` | 90.000 | 95% | 180 ms |
| `GET /checkout/summary` | 10.000 | 20% | 2.000 ms |

Overall hit rate khi cân theo request count:

\[
h = \frac{900000(0.999)+90000(0.95)+10000(0.20)}{1000000} = 98.66\%.
\]

Dashboard có thể báo **98,7% HIT**, nhưng những request checkout quan trọng nhất đang có p99 = 2 giây. Đây là hiện tượng **số liệu tổng hợp che phân đoạn xấu**. Các số minh họa, không phải benchmark. Nếu một request lookup nhiều keys, không được dùng công thức cân bằng request ở trên mà không điều chỉnh mẫu số.

### 7.2. Không lấy trung bình tỷ lệ HIT giữa các nodes

~~~text
JVM A: 900 hits / 1000 lookups = 90%
JVM B: 99 hits / 100 lookups = 99%
~~~

Global hit rate:

\[
h_{\text{global}}=\frac{900+99}{1000+100}\approx90{,}82\%.
\]

Không lấy \((90+99)/2=94{,}5\%\). Hãy **cộng counters rồi chia**, theo cùng outcome definitions. Percentiles lại không thể gộp bằng arithmetic average; cần histogram hoặc observations của tất cả request.
Đây là cách tính **traffic-weighted aggregation** theo số lookup thực tế của từng node; không cho một node ít traffic có trọng số ngang node xử lý hàng triệu requests.

### 7.3. Hot key che long-tail MISS

Traffic thường lệch: một vài keys nóng tạo phần lớn HIT, còn hàng chục nghìn keys lạnh liên tục MISS.

~~~text
Top 1% hot keys:
    80% requests, near-100% cache HIT

99% remaining keys:
    20% requests, frequent MISS
    some expensive source queries
~~~

Giám sát theo request class, popularity bucket (hot/warm/cold) và value-size bucket có cardinality hữu hạn. Không đưa raw `productId`, Redis key hoặc user ID vào metric labels.

### 7.4. Tenant lớn có thể che tenant nhỏ

Một tenant lớn có hot set ổn định kéo HIT rate toàn hệ lên 99%, trong khi tenants nhỏ thường xuyên cold MISS và có API p99 xấu. Nếu cần đánh giá công bằng, dùng synthetic tenants với working set riêng, tenant class/tier được cho phép và protected audit khi cần điều tra một customer. **Không để lộ tenant ID nhạy cảm trong telemetry labels**.

### 7.5. Nodes mới sau rollout có L1 lạnh

Khi scale từ 3 lên 20 JVM, các nodes mới chưa có Caffeine L1, phải qua Redis L2 nhiều hơn. Hit rate tổng trên cụm có thể chỉ giảm nhẹ, nhưng users vào node mới thấy thêm network RTT và decode. Theo dõi latency/hit rate theo instance/build có lifecycle rõ; không coi aggregate số liệu là đại diện mọi node.

### 7.6. Cửa sổ đo dài che outage ngắn

Counter từ lúc startup có thể ghi 99,5% HIT dù 5 phút gần nhất chỉ đạt 60% do deploy đổi namespace. So sánh rate theo **5 phút/1 giờ**, source QPS, Redis errors, API p99 và error-budget burn rate. Với Prometheus, dùng phép tính từ counters monotonic theo cửa sổ, không chia raw lifetime counts sai phạm vi khi instances restart.

### 7.7. Đừng cache lỗi chỉ để tăng HIT

Một implementation vô tình cache timeout, `429`, `503` hoặc negative result sai ngữ nghĩa có thể khiến request sau “HIT” nhiều và nguồn bớt bị gọi. Đó không phải tối ưu. Negative caching chỉ phù hợp với absence/NOT_FOUND đã được nguồn xác nhận, đúng tenant/permission scope và có TTL theo contract. Phân loại `NEGATIVE_HIT` riêng `HIT_VALID`.

## 8. HIT xanh nhưng dữ liệu sai: độ mới và quyền truy cập độc lập với tốc độ

### 8.1. Redis HIT không biết DB vừa thay đổi

~~~text
T0: Redis Product42 rev10, TTL còn 120s.
T1: DB commits Product42 rev11.
T2: Redis GET returns rev10 (HIT).
T3: Application returns rev10.
~~~

Redis TTL chỉ giới hạn tuổi key từ lần ghi, không biết nguồn đã update. Nếu business chỉ cho stale tối đa 5 giây, Redis HIT rev10 sau giới hạn đó là **correctness failure** dù latency thấp. Cần after-commit invalidation, revision validation và coherence phù hợp.

### 8.2. Tenant scope collision là security incident, không phải success

~~~text
Tenant t17, Product42: 129000 VND
Tenant t18, Product42:  99000 VND

Incorrect key:
    product:42

Scoped key:
    product:<trustedTenant>:42:<locale>:<currency>
~~~

Nếu A warm rồi B đọc, B có thể nhận giá A do key thiếu scope. Hệ có thể báo gần 100% HIT nhưng đã lộ giá hợp đồng. Key phải theo **trusted tenant context** và các request dimensions ảnh hưởng representation. Authorization phải chạy **trước cache HIT**; trong Spring proxy mode, body method `@Cacheable` có thể không được gọi trên HIT nên không đặt kiểm quyền duy nhất ở trong body đó.

### 8.3. Invalidation xong vẫn bị stale-fill

~~~mermaid
sequenceDiagram
    participant A as Loader A
    participant DB as Source DB
    participant B as Writer B
    participant R as Redis
    A->>R: GET -> MISS
    A->>DB: Load rev10
    DB-->>A: rev10
    Note over A: Pause before PUT
    B->>DB: Commit rev11
    B->>R: DEL and advance generation
    A->>R: SET rev10
    Note over R: Old value resurrected if unguarded
~~~

Dùng deterministic barrier trong hai JVM để tái hiện. Khi correctness yêu cầu, check generation/source revision và PUT atomic ở Redis; đồng thời xác minh HTTP response cuối **không trả rev10 sau khi PUT bị reject** nếu stale bị cấm.

### 8.4. Caffeine L1 không tự thấy Redis invalidation

Một Redis DEL hoàn tất không tự xóa Caffeine L1 tại JVM khác. L1 có thể HIT rev10 mà không gọi Redis. Cần coherence/version gate, invalidation subscriber với reconnect policy hoặc TTL đủ ngắn theo hợp đồng. Redis Pub/Sub không replay cho subscriber offline; thiếu event có thể làm HIT nhanh nhưng stale.

### 8.5. Stale-if-error phải có ranh giới tuyệt đối

Với public metadata, có thể phục vụ stale có kiểm soát khi nguồn lỗi, nhưng value phải đúng tenant/permission scope, được validate và chưa quá stale limit. Với payment, checkout price và quyền vừa bị thu hồi, phục vụ stale thường không được chấp nhận.

~~~text
entry.createdAt
entry.freshUntil
entry.staleUntil
entry.sourceRevision
requiredRevision
authorizationContext
~~~

Phân biệt `HIT_VALID`, `HIT_STALE_ALLOWED`, `HIT_STALE_REJECTED` và `CACHE_ERROR`. Nếu Redis có bytes nhưng không giải mã được, không coi đó là stale value có thể phục vụ.

### 8.6. Tăng TTL để lấy HIT cao có tradeoff

TTL dài thường có thể tăng HIT và giảm source loads, nhưng cũng tăng thời gian giá trị cũ cư trú, làm memory residency dài hơn và tăng reliance vào invalidation. TTL quá ngắn lại gây MISS bursts và stampede. Chọn TTL theo source update frequency, freshness SLO, cache/source latency, size/eviction, invalidation reliability và source budget.

### 8.7. Khi HIT là chỉ báo tích cực

HIT rate chỉ bổ trợ cho kết luận tốt khi có các bằng chứng:

1. HIT nghĩa là **usable, authorized, đủ mới**.
2. API p95/p99/p99.9 giảm trên workload tương đương.
3. Source QPS/chargeable calls giảm.
4. No stale/tenant leakage violations.
5. Redis/Caffeine RAM, CPU/GC, network và storage cost trong budget.
6. Redis outage/expiry/deploy scenarios không gây overload hay lỗi correctness.

Nếu một trong các điều trên thất bại, cần xử lý nguyên nhân thay vì tối ưu HIT thêm vài điểm phần trăm.

## 9. Caffeine, Redis và Spring Cache: tối ưu theo đường đi thực tế

### 9.1. Quyết định theo bottleneck, không theo HIT % đơn độc

~~~mermaid
flowchart TD
    S["API p99 xấu dù cache HIT cao"] --> P{"Đường đi nào?"}
    P -- "Caffeine L1 HIT" --> L1["Heap, GC, validation, CPU"]
    P -- "Redis L2 HIT" --> L2["Network RTT, pool wait, decode"]
    P -- "Cache MISS" --> M["DB/HTTP nguồn, retries, stampede"]
    P -- "HIT nhưng còn dependencies" --> D["Auth, SQL khác, serialize response"]
    L1 --> V["Verify correctness and total cost"]
    L2 --> V
    M --> V
    D --> V
~~~

Nếu Redis GET chỉ 3 ms nhưng JSON decode mất 40 ms, nâng Redis CPU sẽ không giải quyết phần chính. Nếu API p99 do source MISS, tăng Caffeine size ở node đã có 99% L1 HIT có thể chỉ giảm chút ít. Xác định **critical path** trước khi thay TTL, capacity hoặc topology.

### 9.2. Caffeine: hitRate không đo GC và freshness

~~~java
Cache<ProductKey, ProductCard> local = Caffeine.newBuilder()
    .maximumSize(20_000)
    .expireAfterWrite(Duration.ofSeconds(30))
    .recordStats()
    .build();

CacheStats stats = local.stats();
double hitRate = stats.hitRate();
long evictions = stats.evictionCount();
~~~

Ví dụ dùng API Caffeine với imports phù hợp. `hitRate()` là thống kê theo cache provider, không xác nhận value đã qua tenant/permission check hay API latency. `maximumSize` kiểm số entries, **không giới hạn chính xác Java retained heap bytes**. `maximumWeight`/`weigher` có thể dùng trọng lượng ước lượng, nhưng vẫn không tạo process memory hard cap.

Đo Caffeine lookup duration, allocations, GC pause histogram, retained heap và eviction; L1 quá lớn có thể làm hit rate tăng nhưng tail latency xấu.

### 9.3. Redis command success không phải usable HIT

~~~text
Redis GET success, result=bytes -> raw HIT
   |
   +-> decode failed -> invalid/error
   |
   +-> validated tenant/revision/freshness?
          |
          +-> no -> unusable, reject/refresh
          +-> yes -> usable HIT
~~~

Client Redis span đo command/RTT, application adapter đo logical HIT/MISS/INVALID/ERROR. Giám sát `used_memory`, `evicted_keys`, `expired_keys`, Redis GET p99, bytes/operation, pool wait và decode. Không biến IO timeout thành MISS mà không ghi lỗi.

### 9.4. Spring @Cacheable có thể bỏ qua method body trên HIT

~~~java
@Service
class ProductCardCache {
    private final ProductRepository repository;

    ProductCardCache(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(cacheNames = "productCard",
               key = "#p0 + ':' + #p1")
    public ProductCard load(String trustedTenant, long productId) {
        // HIT qua Spring proxy không chạy body này.
        return repository.loadCard(trustedTenant, productId);
    }
}
~~~

Ví dụ lược imports, bean configuration và validation. Authentication và resource authorization phải chạy **trước lời gọi qua caching proxy**, không chỉ trong method body; key cần trusted tenant, locale/currency/projection nếu output phụ thuộc. Spring proxy mode còn có self-invocation issue: `this.load()` có thể bypass caching advice.

### 9.5. sync=true không mặc định phối hợp nhiều JVM

~~~java
@Cacheable(cacheNames = "productCard", sync = true,
           key = "#p0 + ':' + #p1")
public ProductCard load(String tenant, long id) {
    return source.load(tenant, id);
}
~~~

`sync=true` yêu cầu provider phối hợp loading theo khả năng và semantics của implementation. **Không suy thành distributed mutex cho mọi Spring Boot JVM.** Caffeine coalescing có phạm vi JVM; RedisCacheManager/RedisCacheWriter behavior phụ thuộc phiên bản, config và load path. Muốn tránh cross-JVM stampede phải test hai processes cùng Redis, đo global source requests, và dùng coordination+version guard nếu contract cần.

### 9.6. Evict không đồng nghĩa transaction DB và Redis nguyên tử

Một write transaction có thể evict cache trước khi DB commit; reader khác MISS rồi load DB revision cũ, PUT lại đúng lúc writer commit. Một `@Transactional` và `@CacheEvict` không làm hai hệ nguyên tử.

~~~text
A starts source load -> reads rev10.
B commits rev11 and invalidates cache.
A attempts cache PUT rev10.
Expected: old generation/source revision rejected.
~~~

After-commit invalidation/transactional outbox và generation guard có thể giúp, nhưng còn event lag/missed event và final response correctness. Đo invalidation lag/stale-fill rejection, không chỉ Redis DEL count.

### 9.7. Caffeine L1 và Redis L2 không nên bật cho mọi region theo thói quen

L1 giúp tránh Redis RTT nhưng tăng memory theo số JVM, làm TTL/invalidation khó hơn, và có thể giữ data stale sau khi Redis L2 đã cập nhật. Với data public đọc nhiều, L1 có thể rất đáng giá; với authorization/checkout state, correctness contract có thể không cho phép cách cache này.

Trước khi chọn hai tầng, đo **L1 HIT p99**, **L2 HIT p99**, source QPS, Redis/network cost, JVM heap/GC và các test missed invalidation/reconnect. Không chỉ so tỉ lệ HIT trên local JVM.

### 9.8. Điều chỉnh cache granularity theo access pattern

Nếu endpoint chỉ cần 5 trong 40 fields của Product DTO, cache projection nhỏ có thể giảm Redis bytes, decode allocations và response mapping. Ngược lại, tách mỗi field thành một key có thể tạo 40 Redis GET tuần tự, làm HIT nhiều nhưng request chậm. Chọn cache unit theo các trường thường được đọc cùng và cập nhật/invalidate cùng, rồi thử bằng trace và benchmark.

### 9.9. CacheErrorHandler có thể biến Redis outage thành DB flood

Khi Spring `CacheErrorHandler` bỏ qua GET error để business method chạy xuống source, một Redis outage có thể tạo 100% source fallback. Nếu dashboard hit rate chỉ đếm **GET thành công**, những requests lỗi bị loại khỏi denominator và tỷ lệ HIT còn có thể rất cao.

~~~text
cache.lookup outcome = hit | miss | invalid | error
source.fallback admission = accepted | rejected
source.load outcome = success | failure | timeout
~~~

Ghi rõ lỗi cache khác MISS và bounded fallback theo global source budget. Không lưu cache exceptions/HTTP 5xx thành value hợp lệ; cache PUT/EVICT errors cũng cần error policy riêng, đặc biệt sau transaction commit.

### 9.10. Tối ưu không được chỉ dịch bottleneck

Giảm Redis round trips bằng batch có thể làm payload/memory tăng; tăng Caffeine size giảm Redis calls nhưng tạo GC tail; tăng TTL giảm DB QPS nhưng làm stale violations tăng. Mỗi thay đổi cần ghi before/after về API latency, source consumption, RAM, network, correctness và ops cost. Chỉ tuyên bố thành công khi **end-to-end budget** tốt hơn.

## 10. Thiết kế metrics: đo cache path và API latency trong cùng một bức tranh

### 10.1. Taxonomy outcome phải đủ phân biệt

Một bộ outcomes gợi ý:

| Outcome | Khi nào ghi? | Có tính usable HIT? |
| --- | --- | --- |
| `hit_valid` | DTO tồn tại, decode/validate hợp lệ, được phục vụ | Có |
| `hit_stale_allowed` | Đã xác thực, phục vụ stale trong contract | Tách riêng, không gộp mù |
| `hit_stale_rejected` | Entry tồn tại nhưng vượt freshness | Không |
| `miss` | Key absent hoặc TTL hết | Không |
| `negative_hit` | Authoritative NOT_FOUND có TTL/scope phù hợp | Một category riêng |
| `decode_invalid` | Bytes có nhưng codec/schema/value lỗi | Không |
| `scope_mismatch` | Tenant/permission context sai | Không, cảnh báo security |
| `io_error` | Redis timeout/network/auth command error | Không |
| `fallback_rejected` | Source budget không còn chỗ | Không |
| `source_loaded` | Đã nạp từ source | Không phải cache HIT |

Không dùng nhãn `error.message` hoặc raw key làm metrics tags: cardinality vô hạn và rủi ro lộ dữ liệu. Outcome có danh sách cố định, cache name/tier/route theo allowlist.

### 10.2. Một ma trận metrics ít nhưng đủ giải thích latency

| Metric logic | Phân tách cần thiết | Trả lời |
| --- | --- | --- |
| API request count | route, status class, deployment version | Bao nhiêu request thật? |
| API duration histogram | route, status class, outcome path | HIT/MISS ảnh hưởng p99 thế nào? |
| Logical cache lookup count | cache name, tier, outcome | Usable HIT/MISS/ERROR bao nhiêu? |
| Cache lookup duration histogram | tier, outcome | Bản thân HIT có chậm? |
| Redis command duration | operation, status, node class | RTT/client path nào chậm? |
| Cache decode duration/bytes | cache, codec class, size bucket | Value size/CPU có vấn đề? |
| Source load count/duration | source, outcome, retry class | Actual DB/vendor work |
| Pool queue/wait | Redis client, JDBC, HTTP outbound | Nghẽn tại connection pool nào? |
| Single-flight wait | leader/waiter, result class | Stampede được coalesce? |
| Stale/tenant violations | safe category only | Correctness có đạt? |
| Memory/GC/evictions | JVM/Redis tier | Cache có tốn capacity? |

Các names là **mô hình telemetry**, không phải cam kết tên auto-export của Spring Boot/Micrometer phiên bản nào. Chọn histogram buckets phù hợp SLO (ví dụ 5, 10, 25, 50, 100, 250, 500, 1000, 2000 ms), nhưng độ chính xác/tài nguyên còn phụ thuộc registry và workload.

### 10.3. Cách gắn metric theo logical outcome trong Java

Nếu bạn dùng Spring Cache trực tiếp, một adapter có thể đo lookup mà không cần truy vết raw keys:

~~~java
final class ObservedCardCache {
    private final org.springframework.cache.Cache cache;
    private final MeterRegistry registry;

    ObservedCardCache(
            org.springframework.cache.Cache cache,
            MeterRegistry registry) {
        this.cache = cache;
        this.registry = registry;
    }

    ProductCard find(String canonicalKey) {
        Timer.Sample sample = Timer.start(registry);
        String outcome = "error";
        try {
            ProductCard candidate =
                cache.get(canonicalKey, ProductCard.class);
            if (candidate == null) {
                outcome = "miss";
                return null;
            }

            // Tại đây chỉ minh họa một lookup.
            // Production phải validate tenant, revision, freshness.
            outcome = "hit_valid";
            return candidate;
        } catch (RuntimeException ex) {
            outcome = "io_or_decode_error";
            throw ex;
        } finally {
            sample.stop(Timer.builder("cache.logical.lookup")
                .tag("cache", "productCard")
                .tag("tier", "redis")
                .tag("outcome", outcome)
                .register(registry));
        }
    }
}
~~~

Đoạn code minh họa Micrometer `Timer.Sample`, cần imports và cache/meter beans. `hit_valid` trong code **chỉ đúng nếu validation đã thực hiện thật**; nếu không, đổi outcome thành `hit_candidate` và xác nhận ở boundary cao hơn. Không catch tất cả lỗi rồi giả lập MISS. `cache.logical.lookup` đo lookup chứ **không đo toàn bộ HTTP request**; phải có server duration metric riêng.

Thay giá trị tag `tier` theo provider thực: nếu CacheManager backing Caffeine, gắn `redis` là sai telemetry. Nếu dùng multiple tiers, instrument mỗi layer rõ và một end-to-end path outcome trên API.

### 10.4. Với @Cacheable, outcome instrumentation phải nằm ở nơi phù hợp

~~~text
HTTP controller/facade span
  └─ Spring caching interceptor
      ├─ Cache.get -> HIT -> return without method body
      └─ MISS -> invoke @Cacheable method body
            └─ Source load
~~~

Nếu bạn chỉ ghi `cache_hit_total` **trong method body**, sẽ chỉ thấy MISS; HIT method không chạy. Tạo custom `Cache` wrapper/decorator, instrument cache abstraction hoặc explicit cache-aside adapter khi muốn logical outcomes. Một `@Observed` trên method cũng cần AOP integration/scope đúng và có thể không bao quát HIT tùy advice order. Test qua Spring-managed proxy, không chỉ nhìn annotations.

### 10.5. Ghi cả đường đi request, không chỉ lookup

Ví dụ dùng một **bounded path classification** ở facade:

~~~text
cache.path = l1_hit
cache.path = l2_hit
cache.path = source_miss
cache.path = source_fallback
cache.path = stale_allowed
cache.path = rejected_error
~~~

Nếu route có nhiều cached dependencies, một tag duy nhất có thể thiếu thông tin; khi đó có thể ghi `critical_dependency_path` hoặc một bounded feature-specific label. Không tạo chuỗi concatenated 100 keys/outcomes rồi biến thành metric label.

### 10.6. Sử dụng histogram thay vì chỉ summary averages

Các biểu đồ tối thiểu:

- API response duration p50/p95/p99 theo route, success/error.
- Latency conditional `L1_HIT`, `L2_HIT`, `MISS_SOURCE`, `CACHE_ERROR_FALLBACK`.
- Cache lookup HIT duration p95/p99 và Redis GET duration p95/p99.
- Actual source calls/s, max in-flight, rate-limited/rejected.
- Cache freshness violation count và age bucket.
- Redis memory/eviction/expired counters, JVM GC pauses.

Một dashboard chỉ có `hit_ratio` và `average_response_time` thường bỏ sót p99, skew và correlated spikes.

### 10.7. Exemplars và traces bổ sung cho histogram

Một exemplar (khi metrics backend/registry hỗ trợ) có thể cho phép click từ latency histogram sang sampled trace của một request tương ứng. Trace waterfall giúp thấy Redis client wait, decode, JDBC pool wait, source retries hoặc response serialization.

Tuy nhiên, exemplar là **mẫu**, không tự đại diện p99; một trace được tail-sample vì lỗi có selection bias. Dùng metrics để xác định tần suất, trace để xác định critical path, logs/profilers để điều tra chi tiết. Không đưa raw keys/PII vào trace attributes hay exemplars.

### 10.8. Header/HTTP response cache là tầng khác Spring/Redis

Một API có thể được CDN HIT trước khi request chạm Spring Boot. Nếu user-facing p99 được đo tại edge nhưng cache metrics trong application chỉ đếm requests qua origin, hai denominators khác nhau. Phân biệt **HTTP CDN cache**, browser cache và backend Caffeine/Redis caches; không tính “origin 99% HIT” để khẳng định toàn bộ edge request distribution.

Với personalized responses, shared HTTP cache không được coi là một phương pháp tăng HIT tùy tiện: cache sai scope là security failure. Dùng cache-control policy phù hợp và kiểm end-user performance riêng.

## 11. Thử nghiệm đúng cách: tăng HIT rate có thực sự làm API nhanh hơn?

### 11.1. Bắt đầu bằng giả thuyết có thể bị bác bỏ

Không đặt mục tiêu mơ hồ “cache HIT tăng 95% → 99%”. Thay bằng:

> Trên workload 10.000 requests/s với phân phối key, payload và write rate cố định, bổ sung Caffeine L1 với TTL tối đa 30 giây sẽ giảm API p99 của `GET /products/{id}/card` từ 180 ms xuống dưới 100 ms, giảm Redis GET/s ít nhất 50%, giữ source QPS trong budget, không có stale/tenant violations và JVM heap dưới giới hạn đã đặt.

Giả thuyết này có thể thất bại. Đó là ưu điểm: nhóm có thể chỉ ra **vì sao** thay đổi chưa đủ thay vì công bố “HIT tốt nên done”.

### 11.2. Có baseline thật trước thay đổi

Tối thiểu ba cấu hình:

| Nhánh | Cache path | Cần đo |
| --- | --- | --- |
| A | Không cache cho dependency được xét | Source QPS, API latency, CPU/DB costs |
| B | Redis L2 only | Redis GET/SET, serialized bytes, API p99 |
| C | Caffeine L1 + Redis L2 | L1/L2 HIT, heap/GC, freshness, API p99 |

Không xóa authorization hoặc giảm dữ liệu response trong B/C rồi so như một tối ưu cache thuần túy. Giữ cùng offered load, request mix, source data, DB indexes, source RTT, JVM count, authentication, response size và instrumentation policy.

### 11.3. Tách cold start, warm steady state và expiry burst

Một test chỉ chạy sau 30 phút warmup sẽ có HIT rất cao và bỏ qua:

- Node start/restart với L1 lạnh.
- Redis restart hoặc cold prefix khi rolling deploy.
- 10.000 keys cùng TTL hết hạn.
- Update invalidation theo nhóm.
- Source API trả `429`/timeout.
- Redis cluster failover hoặc network jitter.
- Caffeine eviction do memory pressure.
- Tenant mới có working set chưa nóng.

Thử từng cửa sổ riêng; report **cold p99, steady-state p99, expiry p99 và recovery p99**. Nếu thời gian bình thường nhanh nhưng một deploy khiến checkout chậm 10 phút, không thể nói “hệ luôn nhanh”.

### 11.4. Workload skew ảnh hưởng mạnh hit rate

Dựng datasets và seed tái lập:

~~~text
W1: One hot key (Product42).
W2: Top 100 hot keys (skew).
W3: 10,000 keys theo Zipf-like distribution.
W4: Uniform random key access.
W5: Mixed tenants, locale and currency.
W6: 20% writes, 80% reads.
W7: Payload p50/p95/p99 size differences.
~~~

Một cache dung lượng nhỏ vẫn có thể HIT 99,9% ở W1 nhưng < 10% ở W4. Không dùng một bộ key dễ để suy production behavior; đo thực tế access distribution, với privacy controls.

### 11.5. Offered load phải được ghi độc lập completed throughput

Khi source quá tải, load generator closed-loop có thể tự giảm request rate vì đang chờ response, làm dashboard throughput trông ổn. Ghi **offered rate, completed rate, queue depth, rejected/timeout requests**. Một source pool chặn request chờ 5 giây để giữ “source QPS không tăng” không phải một chiến thắng.

### 11.6. Đo p99 với đủ mẫu và khoảng tin cậy hợp lý

Với 100 requests, p99 chỉ gần như request chậm nhất và rất nhạy nhiễu; với hàng triệu requests, histogram ổn định hơn nhưng còn bucket resolution, routing skew và correlations. Không công bố thay đổi p99 5 ms nếu nền có GC/network jitter 30 ms mà chưa thử lặp hoặc lượng mẫu đủ. Report sample count, time window, confidence/variability và error count.

Khi có requests timeout, **đừng bỏ chúng khỏi phân phối latency rồi báo p99 đẹp**: phân tích timeout/error rate riêng và request deadline SLO. Một response bị reject sớm có latency thấp nhưng availability thất bại.

### 11.7. Test hai tiến trình để lộ local-single-flight illusion

Một test 100 threads trong cùng JVM có thể thấy chỉ một source load vì Caffeine local coalescing. Trên hai JVM A/B, cùng hot key có thể tạo hai loads khi Redis MISS. Sử dụng shared Redis, shared source stub/counter và deterministic barrier:

~~~text
JVM A and JVM B concurrently GET Product42.
L1/L2 cold; source stub blocks loader(s).
Driver observes requests entering cache path.
Release source loader gate.
Assert actual global source calls and p99.
~~~

Không dùng `Thread.sleep(100)` rồi hy vọng race xảy ra. Nếu nguồn chỉ chịu 20 in-flight, còn cần case nhiều keys khác nhau để test global limiter.

### 11.8. Fault injection và các mục tiêu chấp nhận

| Tình huống | Hit rate có thể ra sao? | Điều thực sự cần kiểm |
| --- | --- | --- |
| Redis timeout, fallback DB | Unknown/metric mẫu số lệch | Source budget, API p99, errors |
| Redis GET HIT nhưng codec lỗi | Raw HIT cao | Không phục vụ corrupted DTO |
| DB outage, stale enabled | Cache HIT cao | Absolute stale bound, fail closed ở critical data |
| Redis memory eviction | HIT dao động | Source load không bùng nổ |
| Rolling schema v3→v4 | Prefix mới MISS | Compatibility, bounded cold load |
| Invalidation event lost | HIT cao ở L1 | Data freshness và reconnect recovery |
| Hot-key stampede | HIT chung vẫn cao | Peak source calls và waiters |
| CPU throttling/GC | HIT không đổi | API p99 và pause distributions |

### 11.9. Một test phải kiểm correctness lẫn hiệu quả

~~~text
PASS only if:
  no unauthorized/cross-tenant data served;
  sourceRevision >= requiredRevision when contract requires;
  source calls and in-flight bounded;
  API p99 and availability meet SLO;
  Redis/Caffeine memory/GC within budgets.
~~~

Nếu p99 tốt hơn nhưng stale-read violations tăng, thay đổi không được xem là thành công. Nếu HIT cao nhưng Redis egress hoặc cost tăng nhiều, phải so **net value**, không chỉ HIT percent.

### 11.10. Kết quả cần được ghi bằng bảng trước/sau

| Chỉ số | Baseline no cache | Redis only | Caffeine + Redis |
| --- | --- | --- | --- |
| HTTP request count và offered QPS | Đo | Đo | Đo |
| API p50/p95/p99/p99.9 | Đo | Đo | Đo |
| HTTP errors/timeouts | Đo | Đo | Đo |
| L1 usable HIT | Không áp dụng | Không áp dụng | Đo |
| L2 raw/usable HIT | Không áp dụng | Đo | Đo |
| Redis GET/SET p95/p99 | Không áp dụng | Đo | Đo |
| Cache decode p95/p99 | Không áp dụng | Đo | Đo |
| Actual source calls/s | Đo | Đo | Đo |
| Source pool wait/retry/rejected | Đo | Đo | Đo |
| JVM heap/GC | Đo | Đo | Đo |
| Redis used_memory/evictions | Không áp dụng | Đo | Đo |
| Invalidation/stale violations | Kiểm | Kiểm | Kiểm |
| Isolation/authorization violations | Kiểm | Kiểm | Kiểm |
| Est. total infrastructure cost | Đo/ước lượng | Đo/ước lượng | Đo/ước lượng |

Không điền kết quả giả vào các ô “Đo”. Một HIT ratio có thể được tính từ counters, nhưng **không được tự thay bằng evidence rằng một experiment đã chạy**.

## 12. Bài toán chi phí: HIT nhiều có chắc tiết kiệm tài nguyên?

### 12.1. Request nhanh và tài nguyên rẻ không luôn cùng hướng

Một phương án cache có thể giảm database queries nhưng tăng:

- Redis RAM/CPU/network transfer.
- Client connection pool và cross-AZ egress.
- JVM heap, GC và instances cần thêm memory.
- Serialization/deserialization CPU.
- Cache invalidation/backfill jobs.
- Monitoring, incident response và rolling migration cost.

Nếu nhiều cache HIT phải đọc 8 MiB serialized DTO, khoản chi network/CPU có thể lớn dù source calls giảm. So **công việc tránh được** với **chi phí cache thay thế**, tính theo cùng workload.

### 12.2. Công thức ước tính nguồn calls được tránh

Nếu baseline có \(N_{\text{base}}\) authoritative calls và sau cache có \(N_{\text{cache}}\) actual calls trên một workload tương đương:

\[
\text{Source calls avoided}=N_{\text{base}}-N_{\text{cache}}.
\]

Ví dụ minh họa:

~~~text
100,000 HTTP GET requests
Baseline source calls: 100,000

With Redis:
  usable cache HIT requests: 95,000
  read MISS source calls: 5,000
  retry calls: 600
  refresh/prewarm calls: 800

Actual source calls: 6,400
Avoided calls: 93,600
Reduction: 93.6%
~~~

Không suy actual source calls = 100.000 × MISS rate trong mọi hệ: refresh, retries, duplicate loads và batch fan-out làm giá trị khác. Nếu nguồn tính quota cho HTTP `304`, nó vẫn có thể được tính billable call.

### 12.3. Cost efficiency khác hit efficiency

Một cache có usable HIT 98% nhưng làm p99 tăng từ 100 lên 160 ms do GC và khiến JVM cần RAM gấp đôi có thể là tối ưu không đáng. Một cache khác có HIT chỉ 90% nhưng giảm số **expensive** DB joins, đồng thời giữ p99 và RAM ổn định, có thể hiệu quả kinh tế hơn.

Đừng tự thay mục tiêu doanh nghiệp bằng mục tiêu “càng nhiều cache keys càng tốt”. Phân loại nguồn theo **chi phí thật**: simple in-memory DB read vs slow joins, vendor charged request, network egress, heavy source CPU.

### 12.4. Tối ưu theo giá trị của mỗi HIT

Nếu hai truy vấn:

~~~text
A: fast lookup 1ms, query cache HIT saves 0.5ms.
B: expensive aggregation 500ms, cache HIT saves 480ms.
~~~

Một HIT của B có giá trị lớn hơn rất nhiều về latency/source load, dù thống kê chỉ đếm mỗi HIT bằng 1. Điều đó không có nghĩa cache mọi aggregation vô điều kiện: kết quả B có thể nhạy cảm với query params, tenant hoặc update và cần invalidation khó. Chọn theo **expected source cost avoided**, freshness và memory budget.

### 12.5. Vòng đời key và cost của invalidation

Key versioning giúp rolling deploy nhưng tạo **hai namespaces** trong giai đoạn chuyển tiếp; Redis memory tạm tăng, nguồn phải warm prefix mới, eviction có thể nhiều hơn. Cần đo migration cold-start, stale behavior và memory peak. Nếu TTL dài làm old keys tồn tại lâu, có thể cần retention/cleanup policy được phê duyệt.

### 12.6. Một mô hình quyết định có thể dùng

~~~text
Candidate policy:
  P1: Redis only, TTL=60s.
  P2: Caffeine L1=10s + Redis L2=60s.
  P3: Redis TTL=300s with after-commit invalidation.

For each P:
  compare API p99 & 5xx,
  correct/fresh responses,
  actual source QPS,
  peak memory/GC,
  Redis network cost,
  failure modes and operational complexity.
~~~

Không chọn P3 chỉ vì hit rate cao nhất nếu invalidation mất event khiến stale vượt SLO. Không chọn P2 chỉ vì L1 hit rate cao nếu tổng JVM RAM quá mức. **Câu trả lời phụ thuộc số đo và hợp đồng nghiệp vụ.**

## 13. SLO và alert phải dựa trên trải nghiệm người dùng

### 13.1. SLO good events khác HIT rate

Ví dụ hợp đồng minh họa:

> Trong 30 ngày, ít nhất 99,9% eligible requests của `GET /products/{id}/card` phải trả kết quả thành công và đủ mới trong **300 ms**, đồng thời không có cross-tenant leak.

Một response 200 nhưng sai tenant/revision không là “good event”. Nếu một request cache HIT mất 500 ms, nó vẫn vi phạm latency budget. Định nghĩa SLO:

\[
\text{Good event ratio}=
\frac{\text{responses thành công, đúng quyền, đủ mới, đúng deadline}}
{\text{eligible requests}}.
\]

Phải ghi rõ requests nào được tính, timeouts, HTTP errors và quyền/độ mới theo business contract. Không đổi denominator sau khi biết số liệu để SLO đạt.

### 13.2. Error budget quy ra số request chậm

SLO 99,9% có **0,1% bad event budget**. Trên 1.000.000 eligible requests:

\[
1{,}000{,}000\times0.001=1{,}000\text{ bad events}.
\]

Nếu 1% MISS, và mọi MISS mất 500 ms vượt target 300 ms, có khoảng 10.000 bad events: **gấp 10 lần budget** dù HIT 99%. Đây là mô hình giả định; thực tế còn HIT chậm, MISS nhanh, lỗi/timeout và phân phối chồng nhau. Phải đếm good/bad responses thực, không suy SLO trực tiếp từ HIT.

### 13.3. Alert kết hợp symptoms

~~~text
API SLO:
    latency bad events, p99/p99.9, HTTP errors/timeouts.

Cache:
    usable HIT/MISS/INVALID/ERROR by tier/route.

Source:
    QPS, max inflight, DB pool pending, retries, 429.

Correctness:
    stale-read and tenant-scope violations.

Infrastructure:
    Redis RTT/pool/eviction, Caffeine heap/GC, network.
~~~

Không alert chỉ vì HIT giảm vài phần trăm nếu workload thay đổi mà API SLO/source budget vẫn tốt. Nhưng nếu API p99 xấu dù HIT giữ 99%, **vẫn phải alert**. Correctness/security violations cần được xem như vấn đề riêng, không “bù” bằng tốc độ.

### 13.4. Internal latency budgets là công cụ debug

Một API deadline 300 ms có thể được chia budget minh họa:

~~~text
cache lookup          <= 30 ms
source load (on MISS) <= 180 ms
auth + mapping + HTTP  <= 90 ms
total HTTP deadline    = 300 ms
~~~

Số này chỉ mô tả một đường tuần tự; thực tế có overlap, queuing và source selection. Redis GET budget không bằng HTTP SLO. Khi Redis timeout, source fallback và retries phải tôn trọng **remaining deadline**. Không để 3 lần retry mỗi lần 300 ms trong một API target 300 ms.

### 13.5. Error/timeout phải tính riêng cả khi latency thấp

Nếu Redis outage làm 10% requests trả 503 ngay sau 20 ms, p99 **chỉ trên successful responses** có thể giảm dù availability thất bại. Báo rõ request count, timeout, 4xx/5xx, SLO good-event ratio và latency distribution; không bỏ failed requests khỏi bức tranh chỉ vì chúng không có successful latency.

### 13.6. Rollback khi tối ưu vi phạm contract

Cần cân nhắc rollback/canary stop khi:

- Stale/tenant violations hoặc cached permission bypass.
- API bad-event burn rate tăng và trace chỉ ra cache path đổi.
- Redis memory/evictions, JVM GC hoặc DB source saturation vượt budget.
- Decode/codec migration tạo lỗi trên một số versions.
- Fallback không còn giới hạn nguồn và gây cascading failure.

Không rollback máy móc chỉ vì một phút HIT thấp nếu metrics cho thấy cache vẫn ổn và traffic mix có thay đổi hợp lệ. Dùng bằng chứng, không chỉ tương quan đơn lẻ.

## 14. Bảng chẩn đoán: symptom → hypothesis → phép đo xác minh

### 14.1. Bắt đầu bằng phân loại đường đi

| Quan sát | Nguyên nhân có thể | Kiểm chứng đầu tiên |
| --- | --- | --- |
| HIT cao, Redis GET p99 cao | Network RTT/pool/redirect | Client/server latency, pool wait |
| HIT cao, Caffeine p99 cao | Heap/GC/CPU contention | JFR/GC logs, allocation profile |
| HIT cao, API p99 cao | Dependencies khác, serialization | Trace full request waterfall |
| HIT cao, p99.9 cực xấu | Rare MISS/retry/timeout | Conditional latency distributions |
| HIT cao, source QPS vẫn cao | Multi-lookups, refresh, retries | Global source calls/request |
| HIT cao, tenant data sai | Missing key scope/authorization | Two-tenant HIT regression |
| HIT cao, stale violations | TTL, event loss, stale-fill | Revision barrier/lag test |
| HIT giảm sau deploy | Cold namespace/evictions | Prefixes, versions, key count |
| HIT không đổi khi Redis timeout | Counter bỏ qua error | Audit denominator/error taxonomy |
| p99 spike tại TTL boundary | Cache avalanche/stampede | Per-second MISS/source in-flight |
| L1 HIT tăng nhưng DB QPS vẫn cao | Khác dependency làm DB call | Trace SQL/response path |
| HIT tăng nhưng total cost tăng | RAM/GC/egress/ops cost | Before/after resource accounting |

Các dòng là **giả thuyết**, không phải bằng chứng nhân quả. Hãy tìm đường đi trong trace, đối chiếu metrics và thử thay đổi có kiểm soát.

### 14.2. Ví dụ A — Cache HIT nhưng request chậm vì API khác

~~~text
HTTP GET /products/{id}/card [620ms]
  auth/check                     [8ms]
  Redis cache.lookup            [12ms, HIT]
  inventory.externalCall       [570ms]
  JSON response                 [10ms]
~~~

Tăng Redis TTL không giúp inventory call 570 ms. Điều tra inventory latency, retries, circuit breaker/bulkhead hoặc cache riêng nếu business freshness cho phép. Đừng cache tồn kho chốt giao dịch chỉ để cải thiện p99 mà vi phạm correctness.

### 14.3. Ví dụ B — Redis HIT nhưng chờ connection pool

~~~text
cache.lookup total:            204ms
  Redis connection acquire:    160ms
  Redis command/network:        20ms
  deserialize/validate:         24ms
~~~

Redis server command time có thể chỉ vài milliseconds; 160 ms là client queue/pool. Cần đo connection pool, concurrency, client scheduling, network và Redis max connections. Tăng pool vô hạn có thể khiến server quá tải.

### 14.4. Ví dụ C — Caffeine HIT và GC

~~~text
Caffeine HIT ratio:     99.9%
JVM live heap:          rising
GC pause p99:           rising
API p99:                rising
~~~

Profile retained heap, object graphs, cache weight/size và allocations. Có thể giảm L1 size, dùng immutable projection nhỏ hơn hoặc điều chỉnh JVM heap/collector sau khi đo. Không mặc định Caffeine HIT luôn nhanh khi heap pressure rất lớn.

### 14.5. Ví dụ D — Rolling deploy làm MISS bùng nổ

~~~text
09:00 deploy v4, new Redis namespace
09:01 new instances cold, DB QPS rises
09:02 JDBC pool pending rises, API p99 violates SLO
09:10 cache warms, HIT rate recovers
~~~

Xem rollout stagger, bounded prewarm/source concurrency, TTL jitter và namespace versioning. Không gọi đó là “Redis bị chậm” nếu Redis GET chỉ trả MISS rất nhanh.

### 14.6. Ví dụ E — Metrics HIT cao nhưng source calls không giảm

Khả năng:

- Một request lookup nhiều keys và tất cả các HIT được đếm.
- Controller vẫn gọi DB cho authorization/inventory/other projection.
- Background refresh/prewarm và retries tiêu thụ source calls.
- Instrumentation ghi HIT sau source load.
- Key scope mismatch hoặc cache provider không thực sự được gọi.
- Sampled traces che một số source calls.

Đếm **actual source operations** từ JDBC/vendor metrics, cùng time window/route; đối chiếu với logical cache path. Không suy source calls chỉ từ HIT rate.

### 14.7. Ví dụ F — Cache stampede dù HIT cả giờ 98%

Nếu MISS 2% dồn trong vài giây, global source concurrency có thể tăng nhiều lần so với bình thường. Đo MISS/s với resolution đủ ngắn, duplicate loads/key, source max in-flight, single-flight waiters và retry. Cần per-key coalescing **và** global source budget; nếu dùng Redis lock, xử lý lease expiry/owner/fencing.

### 14.8. Ví dụ G — TTL tăng làm HIT đẹp nhưng giá sai

Một lần tăng TTL từ 30 lên 600 giây có thể làm HIT 99,9% nhưng không phù hợp với giá cập nhật phút một lần. Test after-commit invalidation, stale-fill race, freshness bound và Caffeine L1 reconnect. Không xem data freshness là một nhược điểm nhỏ có thể bỏ qua để được latency thấp.

### 14.9. Ví dụ H — HTTP CDN HIT lộ dữ liệu riêng

Nếu CDN cache `/me/profile` theo URL, response user A có thể bị dùng lại cho B dù HIT rate và origin QPS rất đẹp. Đây là lỗi bảo mật, không phải tối ưu. Phân loại HTTP public/private response, áp `Cache-Control: private, no-store` và CDN bypass/forbid-store cho dữ liệu riêng; kiểm bằng two-account tests. Đừng nhầm CDN HIT với Redis backend HIT.

### 14.10. Ghi quyết định dưới dạng kiểm chứng được

~~~text
Symptom:
    API p99 600ms, cache HIT 99%.

Hypothesis:
    Inventory source latency dominates critical path.

Evidence:
    Representative traces show inventory HTTP p99 high.

Change:
    Bound concurrency/timeout and optimize inventory path.

Acceptance:
    API good-event SLO improves, no stale/scope violations.

Validation:
    Same offered workload; compare latency, errors and source QPS.
~~~

Nếu chưa có before/after data, chưa được kết luận đã sửa vấn đề.

## 15. Runbook: cache HIT vẫn cao nhưng người dùng báo API chậm

### 15.1. Tín hiệu khởi phát

Một tình huống vận hành giả định:

~~~text
Alert: GET /products/{id}/card p99 > 500 ms for 5 minutes.
Dashboard: productCard cache HIT = 99.1%.
DB: connection pending rising.
Redis: p50 GET normal; client p99 occasional spikes.
Users: checkout page intermittently slow.
~~~

Không bác bỏ alert với câu “cache đã HIT 99%”. Hãy xác định **request nào**, **nhánh xử lý nào** và **cửa sổ thời gian nào** gây chậm.

### 15.2. Quy trình điều tra theo thứ tự

~~~mermaid
flowchart TD
    START["API p99/5xx SLO alert"] --> VERIFY["Xác minh route, time window, errors"]
    VERIFY --> SPLIT{"Tách request path"}
    SPLIT --> H1["L1 HIT chậm"]
    SPLIT --> H2["Redis HIT chậm"]
    SPLIT --> M["MISS/source/fallback chậm"]
    SPLIT --> O["Other dependencies chậm"]
    H1 --> GC["Heap, GC, CPU, validation"]
    H2 --> REDIS["Pool, RTT, decode, payload"]
    M --> SOURCE["DB/vendor QPS, retries, stampede"]
    O --> TRACE["Auth, other SQL, serialize, network"]
    GC --> SAFETY["Verify freshness and tenant safety"]
    REDIS --> SAFETY
    SOURCE --> SAFETY
    TRACE --> SAFETY
    SAFETY --> TEST["Canary change + compare SLO/cost"]
~~~

Mỗi nhánh chỉ là hướng điều tra. Dùng metrics xác định phạm vi; traces cho một số representative requests; JFR/GC/DB/Redis metrics cho nguyên nhân. Không suy từ một trace được chọn hậu kỳ rằng toàn hệ cũng như vậy.

### 15.3. Bước 1 — Kiểm đúng metric HIT

Hỏi:

- Metric thuộc **Caffeine L1**, **Redis L2**, **HTTP CDN** hay ứng dụng?
- Denominator là cache lookups, Redis commands, logical GETs hay HTTP requests?
- Có tính invalid/stale/negative/error thành HIT không?
- Counters có cộng trước khi chia ở cấp cluster không?
- Time window 5 phút có giống API p99 alert window không?
- Metrics từ những JVM versions/tenants/routes nào?
- Một request có nhiều lookups hoặc refresh background không?

Nếu metric sai, sửa instrumentation/labels trước khi chọn giải pháp. Nhưng **đừng chờ metric sửa xong mới giảm tải nguồn khi đang outage**; containment có thể chạy song song với chẩn đoán.

### 15.4. Bước 2 — Phân đoạn end-to-end latency

Lấy p95/p99 và request counts theo:

~~~text
Route /products/{id}/card
  L1_HIT
  L2_HIT
  SOURCE_MISS
  CACHE_IO_ERROR_FALLBACK
  STALE_ALLOWED
  REJECTED_ERROR
~~~

Kiểm cả successful/failed/timeout requests. Nếu 99% L1 HIT rất nhanh và 1% MISS cực chậm, cần bảo vệ source/miss path. Nếu L1 HIT chính nó p99 cao, tập trung JVM/GC. Nếu tất cả cache paths nhanh mà API chậm, tìm những span dependencies nằm ngoài cache.

### 15.5. Bước 3 — Kiểm source QPS và queueing

Đo DB queries/s, JDBC pool pending, lock wait, vendor request count, retry/429, source in-flight. Một MISS burst nhỏ có thể làm pool bão hòa; high hourly HIT rate không phản ánh peak. Nếu có cache stampede, kiểm per-key duplicate loads và global source admission budget. Đừng mở toàn bộ fallback không giới hạn để “cứu availability”.

### 15.6. Bước 4 — Kiểm Redis/client và JVM

Khi Redis HIT chậm: so client RTT vs Redis server command latency, pool wait, payload bytes, Redis cluster redirects, CPU throttling và network. Khi Caffeine HIT chậm: đo retained heap, GC pauses, allocation, lock contention và DTO validation. Không cải thiện Redis server size khi bottleneck là JSON decode trong JVM.

### 15.7. Bước 5 — Kiểm dữ liệu có đúng hay chỉ nhanh

Xem stale-read violation metrics, `requiredRevision`, tenant scope, authorization path, invalidation lag và event loss. Nếu trả nhầm giá/tenant hoặc permission cũ, xử lý **correctness/security incident** trước khi tối ưu p99. Không dùng stale không giới hạn để che source outage.

### 15.8. Bước 6 — Cô lập thay đổi và rollback an toàn

Thay từng cấu hình nhỏ:

- Bounded source fallback / bulkhead.
- TTL jitter mà không vượt freshness limit.
- Caffeine size/weight dựa trên memory/GC.
- Redis MGET/pipelining cho access pattern phù hợp.
- Smaller cache projection/DTO và codec.
- Invalidation/revision guard chính xác.
- Staggered warmup/cold namespace rollout.

Cho chạy canary ở một phần traffic/instance và so cùng workload/time window, giữ dashboard correctness. Nếu thay đổi làm violations mới hoặc vượt budget, rollback theo kế hoạch; không dùng HIT % làm điều kiện rollout duy nhất.

### 15.9. Incident report và bằng chứng

~~~text
Impact:
  Routes, versions, regions, tenants classes, time window.
  User-facing p99, 5xx, timeouts and correctness violations.

Metric interpretation:
  HIT metric definition, denominator, tier, sampling.
  Hit/Miss/Error/Invalid by cache and route.

Root cause:
  Example: cold namespace + synchronized expiry
  triggered DB pool wait and source retries.

Evidence:
  Per-second source calls, Redis p99, JDBC pending,
  representative traces, heap/GC logs.

Mitigation:
  Source bulkhead + gradual prewarm.

Validation:
  p99 and good-event SLO recover;
  source QPS stays inside budget;
  no stale/tenant violations.

Follow-up:
  Add fault/expiry/cold-start regressions and alerts.
~~~

Không log full cache keys, user identities, session cookies hoặc PII vào ticket/traces. Dùng protected correlation IDs khi cần.

### 15.10. Khi nào có thể khẳng định sự cố đã hết?

Không chỉ “Redis đã reconnect” hay “HIT ratio đã về 99%”. Cần xác nhận:

1. API good-event SLO, p99/p99.9 và error/timeout rate trở về mức chấp nhận.
2. Source QPS, in-flight, pool wait và retries có headroom.
3. Redis GET/SET và decode durations ổn định theo cache tier.
4. JVM heap/GC trong budget.
5. Invalidation/freshness/tenant correctness không vi phạm.
6. Root cause đã được mô phỏng trong staging hoặc có bằng chứng đủ mạnh.
7. Regression tests/canary alerts phát hiện được sự cố nếu lặp lại.

**Một cache vẫn HIT 99% sau sửa là tốt, nhưng chính các kết quả end-to-end mới chứng minh thay đổi có hiệu quả.**

## 16. Bài thực hành tổng hợp: bác bỏ ngộ nhận HIT cao đồng nghĩa nhanh

### 16.1. Bối cảnh kiến trúc

Một Spring Boot API quản lý ProductCard đa tenant:

~~~text
GET /products/{id}/card?locale=vi-VN&currency=VND

Request:
  authenticate caller
  verify tenant/product scope
  Caffeine L1 lookup
  Redis L2 lookup if L1 MISS
  DB source load if L2 MISS
  validate source revision / freshness
  return serialized JSON

Writes:
  DB transaction COMMIT
  outbox event
  cache invalidation / generation watermark
~~~

~~~mermaid
flowchart LR
    USER["Client"] --> A["Spring API JVM A"]
    USER --> B["Spring API JVM B"]
    A --> CA["Caffeine L1 A"]
    B --> CB["Caffeine L1 B"]
    A --> R[("Redis L2")]
    B --> R
    A --> S[("PostgreSQL source")]
    B --> S
    S --> E["Outbox / invalidate event"]
    E --> R
~~~

*Ghi chú:* Đường Redis→DB mang nghĩa **ứng dụng đọc DB sau Redis MISS**, không phải Redis tự query PostgreSQL. Cả hai JVM có source/load quota chung; Redis có memory limit; ProductCard có `sourceRevision` và trusted tenant scope.

### 16.2. Bài 1 — Tính đúng ba loại HIT rate

Có 10.000 eligible HTTP requests, mỗi request có đúng một logical ProductCard lookup:

~~~text
L1 Caffeine HIT_VALID: 8,000 requests.
L1 MISS: 2,000 requests.
Among L1 MISS:
    Redis L2 HIT_VALID: 1,600 requests.
    Redis L2 MISS:       300 requests.
    Redis decode error:  100 requests.
~~~

Câu hỏi:

1. L1 HIT rate?
2. L2 valid-hit fraction trên 2.000 lookups?
3. End-to-end usable cache avoidance (không kể decode error)?
4. Tỷ lệ request buộc phải xử lý MISS hoặc decode invalid?
5. Nếu cache decode error dẫn tới bounded DB fallback, source call count có nhất thiết bằng 400 không?

**Lời giải:**

- L1 = 8.000/10.000 = **80%**.
- L2 valid hit = 1.600/2.000 = **80%**. L2 raw HIT có thể khác nếu bytes của 100 decoder failures vẫn được Redis trả.
- End-to-end usable avoidance = (8.000+1.600)/10.000 = **96%**.
- MISS/invalid paths = (300+100)/10.000 = **4%**.
- Source calls không nhất thiết đúng 400: decode errors có thể fail closed, DB loads có thể retry, refresh có thể chạy nền, và hai JVM có thể duplicate load. **Đếm actual source operations**.

Đừng lấy 80% + 80% = 160% làm “global HIT” hoặc nhầm 80% L2 với 80% tổng requests.

### 16.3. Bài 2 — Tính average và quantile của phân phối hai điểm

Giả sử 99% requests được phục vụ ở 8 ms và 1% requests ở 1.500 ms, không có lỗi:

\[
E[T]=0.99(8)+0.01(1500)=22.92\text{ ms}.
\]

Với nearest-rank và phân phối hai mức lý tưởng:

- p95 = 8 ms.
- p99 = 8 ms (đúng ranh giới 99%).
- p99.9 = 1.500 ms.

Nếu tỷ lệ MISS tăng thành 1,5% mà mọi misses vẫn chậm 1.500 ms, p99 bước sang nhánh MISS. **Đây là ví dụ dạy về phân vị, không đủ để suy percentile ngoài hệ có latency jitter và overlap.**

Bài mở rộng: nếu API target **99,9% requests dưới 300 ms**, 1% MISS trên 1.000.000 requests tương đương 10.000 bad events, vượt budget 1.000. Giải thích vì sao 99% HIT không đáp ứng SLO này.

### 16.4. Bài 3 — Chứng minh Redis HIT cũng có thể chậm

Dựng ba kịch bản trong môi trường test cô lập:

~~~text
A: Redis RTT low, payload 1KiB.
B: Redis RTT high / client pool wait.
C: Redis RTT low, payload large + slow deserialization.
~~~

Ghi `cache.logical.lookup duration`, Redis client span, decode duration, API p99 và source calls. Yêu cầu chứng minh B/C có **cùng usable HIT** với A (trừ khi invalid) nhưng latency khác. Đừng dùng Redis production hoặc inject network fault ra hệ ngoài test.

### 16.5. Bài 4 — So ba chính sách cache

So:

~~~text
P0: no cache
P1: Redis L2 only, TTL=60s
P2: Caffeine L1=10s + Redis L2=60s
~~~

Trên cùng traffic mix gồm hot keys, long-tail keys, nhiều tenants và writes:

1. Đo p50/p95/p99/p99.9 và errors.
2. Đo global source calls/s, retries, max in-flight.
3. Tính L1, L2 và end-to-end usable HIT theo đúng denominator.
4. Đo Redis GET bytes/RTT, eviction, JVM heap/GC.
5. Kiểm cross-tenant/authorization/freshness.
6. Chạy cả warm state và cold start/TTL expiry.
7. Ghi khác biệt về chi phí hệ thống và ops complexity.

Không chọn P2 chỉ vì HIT cao hơn; nó phải giúp **good-event SLO** và total cost, không vi phạm correctness.

### 16.6. Bài 5 — Tái hiện cache stampede

Cho 100 request đồng thời cùng một hot key và 100 request vào 100 keys khác nhau trên **hai JVM độc lập**:

~~~text
Test same-key:
    require global source counter for duplicate loads.

Test many-key:
    require max source in-flight under configured budget.

Test leader crash:
    verify bounded wait/lease expiry and no stale writer.

Test cold v4 namespace:
    verify prewarm/source QPS and API p99.
~~~

Test với deterministic source gate có timeout, không dựa `Thread.sleep`. Một single-flight chỉ ở JVM A không đủ chứng minh distributed coalescing giữa A/B.

### 16.7. Bài 6 — Cố tình tạo HIT stale

~~~text
T0: A caches Product42 rev10.
T1: B commits rev11.
T2: Invalidation event delayed / A L1 subscriber offline.
T3: A GET Product42.
~~~

Assert `sourceRevision` trên response theo freshness contract, không chỉ `cache.lookup=hit`. Với data yêu cầu read-after-commit, rev10 sau điểm bảo đảm phải fail. Khi cache stampede loader nạp rev10 rồi B commit rev11, guarded PUT reject không đủ nếu A vẫn trả rev10 trong HTTP response.

### 16.8. Bài 7 — Thiết kế dashboard và alert

Tạo ít nhất ba panels:

**API panel:** request rate, p50/p95/p99/p99.9 theo route, status/error/timeout, SLO bad-event ratio.

**Cache panel:** L1/L2 HIT/MISS/INVALID/ERROR, logical lookup p99, Redis RTT/pool wait, payload/decode, evictions.

**Source/correctness panel:** DB/vendor QPS, retries, max in-flight/429, stale violations, invalidation lag, tenant-scope violations, JVM GC.

Hãy đặt một alert **khi API SLO xấu dù HIT không giảm**, và một alert khi **cache errors làm source QPS tăng**. Không dùng raw cache key, user ID hoặc token trong metric labels.

### 16.9. Bảng kết quả người học phải tự điền

| Metric | P0: No cache | P1: Redis L2 | P2: Caffeine + Redis |
| --- | --- | --- | --- |
| API eligible count | Đo | Đo | Đo |
| Usable cache HIT | Không áp dụng | Đo | Đo |
| API p50/p95/p99/p99.9 | Đo | Đo | Đo |
| API 5xx/timeout và SLO bad events | Đo | Đo | Đo |
| Redis GET p99/bytes | Không áp dụng | Đo | Đo |
| Cache decode p99 | Không áp dụng | Đo | Đo |
| Global source calls/s | Đo | Đo | Đo |
| Source max in-flight/queue wait | Đo | Đo | Đo |
| JVM retained heap/GC | Đo | Đo | Đo |
| Redis memory/evictions | Không áp dụng | Đo | Đo |
| Refresh/invalidations/lag | Đo nếu có | Đo | Đo |
| Stale/tenant scope violations | Kiểm | Kiểm | Kiểm |
| Estimated infrastructure cost | Đo/ước lượng | Đo/ước lượng | Đo/ước lượng |

Các ô **Đo** yêu cầu số thực; không điền con số giả rồi trình bày như benchmark production.

### 16.10. Câu hỏi tự đánh giá

- Cache HIT rate 99% có tự đồng nghĩa API p99 thấp không?
- Vì sao p99.9 có thể xấu khi p99 tốt ở đúng 99% HIT?
- Khi nào p99 nhảy từ nhánh HIT sang MISS trong mô hình hai điểm?
- Vì sao percentile của hỗn hợp không được tính bằng trung bình các percentile?
- L1 HIT 80% và L2 HIT 80% có cho global HIT 160% không?
- Raw Redis bytes HIT khác usable cache HIT như thế nào?
- Nếu `GET` Redis trả `nil`, command thành công có là cache HIT không?
- Nếu JSON deserialize lỗi, có thể ghi MISS rồi gọi nguồn mà không ghi ERROR không?
- Một request lookup 20 keys có làm sai tỷ lệ HIT theo HTTP requests không?
- Vì sao HIT của public categories có thể che checkout p99?
- Vì sao average HIT ratio của hai JVM không bằng ratio gộp counters?
- Khi Redis HIT nhưng p99 chậm, cần phân biệt pool wait/RTT/decode ra sao?
- Khi Caffeine HIT cao nhưng JVM GC pause lớn, nên đo gì?
- Vì sao tăng TTL có thể làm hit rate cao hơn mà dữ liệu sai?
- Redis DEL có tự invalidate Caffeine L1 tại tất cả JVM không?
- HIT của user A có tự xác nhận tenant B cũng có quyền không?
- `@Cacheable` HIT có chạy method body chứa authorization không?
- `@Cacheable(sync=true)` có mặc định bảo đảm distributed single-flight không?
- Một single-flight theo key có đủ bảo vệ DB khi 1.000 keys cùng MISS không?
- Vì sao một giờ có 99% HIT vẫn có burst MISS gây source outage?
- Tracing 1% sampling có cho phép tính HIT rate toàn hệ chính xác không?
- Khi source calls không giảm dù HIT cao, các nguyên nhân có thể là gì?
- Vì sao tăng Redis capacity không sửa được client JSON decode 40 ms?
- Khi nào batch Redis MGET tốt hơn 30 GET tuần tự, và tradeoff là gì?
- Tại sao p99 của toàn cluster không là trung bình p99 từng node?
- Vì sao lỗi/timeout phải được tính vào SLO chứ không được bỏ khỏi histogram/report?
- Một cache tiết kiệm DB QPS nhưng tăng RAM/GC/egress có chắc kinh tế hơn không?
- Alert nào quan trọng hơn: giảm HIT 2% hay xuất hiện cross-tenant violation?
- Có những bằng chứng nào đủ để tuyên bố tối ưu caching thành công?

**Kết luận:** Trong **Lỗi thiết kế**, sai lầm **“xem tỷ lệ trúng cao là bằng chứng hệ thống luôn nhanh”** xuất phát từ việc dùng một tỷ lệ lookup để thay thế toàn bộ **phân phối độ trễ, sự ổn định của nguồn và tính đúng đắn của dữ liệu**. HIT 99% có thể cùng tồn tại với p99.9 rất xấu, Redis HIT chậm vì pool/RTT/decode, Caffeine HIT bị GC, hoặc một đợt MISS nhỏ nhưng đồng loạt đẩy DB vào vùng bão hòa. HIT cũng có thể là stale/corrupt/cross-tenant và **không được tính là success**. Hãy đo **API p95/p99/p99.9, usable HIT theo tier/route, source calls và pool wait, Redis bytes/latency, JVM heap/GC, TTL/invalidation lag và freshness/scope violations** trên cùng workload. Chỉ khi những chỉ số end-to-end này đáp ứng SLO và ngân sách vận hành, cache bằng Caffeine, Redis và Spring Cache mới thật sự giúp DATA_CACHING **giảm độ trễ và tải nguồn** mà vẫn kiểm soát **tính đúng đắn, độ mới và dung lượng**.
