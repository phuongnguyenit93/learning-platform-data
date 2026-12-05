# Lập kế hoạch dung lượng và xử lý tăng trưởng dữ liệu

> **Chương:** Vận hành  
> **Module:** `DATA_CACHING`

## 1. Bài toán: cache tăng trưởng âm thầm cho đến ngày xảy ra eviction storm

Một dịch vụ danh mục sản phẩm sử dụng Spring Boot, Caffeine L1 và Redis L2:

```text
Client requests
      ↓
Spring Boot (12 JVMs)
      ↓
Caffeine L1 (mỗi JVM có bản sao riêng)
      ↓
Redis L2 (3 primary shards + replicas)
      ↓
PostgreSQL / external APIs
```

Trong quý đầu, hệ thống có khoảng 1 triệu cache entries, Redis sử dụng ít RAM và tỷ lệ cache hit 95%. Sau vài tháng:

- Số sản phẩm và tenant tăng, keyspace lên nhiều triệu entries.
- Product DTO có thêm hình ảnh/biến thể nên payload trung bình lớn hơn.
- Số combinations `tenant × locale × filter × version` trên mỗi resource tăng.
- Các bản release tạo namespace v2 và v3 cùng tồn tại một thời gian.
- Cache miss do eviction bắt đầu tăng, nhiều DB reads hơn.
- Redis replica hoặc primary failover làm cold/hot working set phân phối lại.
- Caffeine tăng heap footprint, GC p99 ảnh hưởng API.
- Một shard nóng hoặc network connection pool có thể bão hòa **trước khi tổng Redis RAM đầy**.

Một đề xuất đơn giản là “tăng Redis từ 32 GiB lên 64 GiB”. Nhưng tăng RAM chỉ hữu ích nếu **memory thật là bottleneck**, nếu dữ liệu có giá trị để giữ trong cache, nếu hit rate cải thiện mà vẫn đúng TTL/freshness, và nếu replica/shard/network/nguồn dữ liệu cũng có đủ headroom.

**Lập kế hoạch dung lượng (capacity planning)** cho cache là dự báo và kiểm chứng **số lượng, kích thước, tốc độ truy cập, tốc độ thay đổi, nguồn lực lưu trữ/CPU/network và mức chịu lỗi**. Mục tiêu không phải giữ mọi key mãi mãi mà là **giữ phần dữ liệu có ích với chi phí và độ tin cậy phù hợp**, không làm nguồn dữ liệu sập khi cache gặp sự cố.

Trong module **DATA_CACHING**, chúng ta học cách giảm độ trễ và tải nguồn bằng cache key, TTL, eviction, invalidation, chống stampede, cache phân tán, Caffeine, Redis và Spring Cache. Chủ đề này tổng hợp các kỹ thuật thành **một kế hoạch vận hành có số liệu, ngưỡng mở rộng, chiến lược giảm tải và quy trình xử lý tăng trưởng dữ liệu**.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **logical key count**, **resident entries**, **hot working set** và **memory thật**.
2. Ước lượng dung lượng Redis từ **key/value bytes, overhead, replication, allocator, persistence và headroom**.
3. Ước lượng bộ nhớ Caffeine trong nhiều JVM, phân biệt `maximumSize` và `maximumWeight` với JVM heap thực.
4. Phân tích **key cardinality growth** theo tenant, locale, query, version, TTL và retention.
5. Dự báo capacity theo tháng với **kịch bản tăng tuyến tính/lũy tiến, p95/p99 payload và burst**.
6. Tính source fallback load, network bandwidth và concurrency khi cache hit rate/replica count thay đổi.
7. Lập **N+1/failover capacity budget**, shard hot-spot test và kế hoạch scale-out.
8. Chọn TTL, eviction, admission, compression và invalidation dựa trên hiệu quả dữ liệu.
9. Thiết lập dashboards/alerts, quotas và runbook tăng trưởng mà không tạo high-cardinality metrics.
10. Kiểm chứng bằng load/soak/failure tests và lập kế hoạch rollback/rollout không làm lạnh toàn bộ cache.

## 2. Định nghĩa capacity: nhiều tài nguyên khác nhau

Không có một con số `cache capacity` đại diện cho mọi giới hạn.

| Lớp | Đơn vị/quy mô | Ví dụ bottleneck |
| --- | --- | --- |
| Logical keyspace | Số key có thể xuất hiện | `tenant × product × locale` phình ra |
| Resident entries | Keys hiện còn trong cache | Eviction/expiration |
| Serialized payload | Bytes của value sau encode/compress | Large DTO/search response |
| Redis memory | Dataset, key overhead, metadata, allocator | `maxmemory`, RSS, fragmentation |
| Redis CPU | Commands/s, serialization/Lua/network | Single hot shard/expensive operations |
| Redis network | MB/s read/write, replication bytes | Bandwidth saturation |
| Caffeine L1 | Objects, entries/weight per JVM | Heap/GC và cache churn |
| JVM process | Heap, direct buffers, thread stacks, RSS | OOMKilled dù heap còn ít |
| Origin | DB/API reads/s, connections, query p99 | Miss storm, write contention |
| Operations | Persistence snapshots, failover, backup/restore | Copy-on-write, lag, recovery |
| Monitoring | Active series/ingest, traces/logs | Per-key label explosion |

**Kế hoạch phải chọn bottleneck nào cần giải**, không chỉ mua RAM. Nếu Redis memory còn 40% nhưng GET p99 tăng vì hot shard, thêm cache entries vào shard đó có thể làm vấn đề nặng hơn.

### 2.1. Khái niệm số lượng keys khác nhau

Đặt:

- `K_possible`: số tổ hợp cache keys có thể tạo ra.
- `K_unique(T)`: distinct keys đã truy cập trong cửa sổ T.
- `K_resident(t)`: số entries còn trong cache tại thời điểm t.
- `K_hot(T, q)`: tập keys tạo ra q% reads trong T.

Các số này **không bằng nhau**. Ví dụ:

```text
Possible keys (theoretical):     50.000.000
Distinct read keys / day:         3.000.000
Redis resident keys now:         1.500.000
Top keys producing 90% reads:      120.000
```

Dataset 50 triệu possible keys không có nghĩa Redis phải chứa 50 triệu, nếu chiến lược chỉ cache working set và TTL/eviction hợp lý.

### 2.2. Capacity objective không phải giữ mọi key

Một lựa chọn capacity tốt có thể là:

```text
Keep most useful hot keys
Avoid excessive origin reads
Stay within freshness bounds
Avoid tenant unfairness
Leave failover and growth headroom
```

Cache lưu cả 50 triệu cold keys có thể tốn RAM nhưng không cứu được origin QPS đáng kể. Ngược lại, cache quá nhỏ so với hot set sẽ liên tục **evict → reload → evict**, gây thrashing.

### 2.3. Capacity plan có thời gian và rủi ro

Cần nói rõ:

- Mục tiêu hoạt động **hiện tại**.
- Peak theo giờ/ngày/chiến dịch.
- Dự báo sau **3/6/12 tháng**.
- Trường hợp **mất một shard/node/AZ**.
- Cửa sổ khi **rolling upgrade**, schema migration hoặc restore.
- Budget cho một sự kiện dữ liệu tăng bất thường.

Một con số vừa đủ hôm nay nhưng không còn headroom cho failover ngày mai không phải kế hoạch vận hành an toàn.

## 3. Đo baseline trước khi dự báo

Tối thiểu phải có một baseline đo được, với **đơn vị và cửa sổ đo rõ ràng**.

### 3.1. Inventory cho mỗi cache region

| Trường | Ví dụ cần ghi |
| --- | --- |
| `cache_name` | `productViews`, `searchSummary` |
| Backend/tier | Caffeine L1, Redis L2 |
| Key schema | `v3:tenant:product:locale` |
| Serializer | JSON typed DTO / binary |
| Key cardinality | Distinct/hour, resident now, growth |
| Value distribution | p50/p90/p99, mean bytes, max cap |
| Access frequency | hot share, miss rate, RPS |
| TTL policy | TTL fixed/jitter, hard freshness |
| Admission/eviction | Size/weight, LRU/LFU/none, provider semantics |
| Invalidation | Commit/event/version/TTL |
| Write/refresh | Writes/s, invalidation lag, warm reads/s |
| Data sensitivity | Authorization, tenant isolation, stale tolerance |
| Ownership | Service/team, SLO, alert/runbook |

Không tự gán cache region từ mỗi tenant/user. Nếu `cache_name=user-123`, bạn vừa tạo **dynamic cache instances** và có thể làm metric label `cache_name` trở thành high-cardinality.

### 3.2. Metrics Redis cần xem

Tùy Redis version/topology/exporter, có thể đo:

- `used_memory` và `used_memory_rss`, maxmemory và memory fragmentation indicators.
- `dbsize`/`INFO keyspace` và TTL/expiry trends, số lượng evictions.
- `instantaneous_ops_per_sec`, `INFO commandstats`, client/server latency.
- Network input/output bandwidth.
- Client connection count, pool wait, timeouts/reconnects.
- Replication lag, failover, topology, AOF/RDB persistence.
- Memory usage per key **chỉ bằng sampled queries có kiểm soát**.

Redis INFO counters có thể là **toàn instance**, không tự tách productViews khỏi session/locks/rate limiter. Application metrics theo bounded cache regions giúp đo contribution đúng hơn.

### 3.3. Metrics Caffeine và JVM

- Caffeine `estimatedSize()` và statistics nếu `recordStats()` được bật.
- Cache hit/miss/load/evictions trong measurement window.
- JVM heap used/committed, GC frequency/pause, allocation rate, RSS.
- Number of pods, warm/cold state và rolling overlap.
- Loader queue/inflight, retry/refresh tasks và source calls.

`estimatedSize()` là ước tính số entries, **không phải bytes**; `maximumSize` cũng không phải hard heap cap.

### 3.4. Key popularity và payload sizes

Thu thập **frequency/size distributions** bằng sampled logs, bounded top-K/sketch, offline analytics hoặc metrics tổng hợp có cardinality thấp. Không đưa raw `cache_key`/`user_id`/`tenant_id` vào Prometheus label để đếm từng key.

Ít nhất cần:

```text
window: 15m / 1h / 1d / 7d
distinct keys (estimate + uncertainty)
top 1% and top 5% traffic share
hot-set changes across windows
value bytes p50/p90/p99, mean and max
key bytes p50/p99
request-weighted bytes mean
tenant/service cohort distributions
```

### 3.5. Đo cùng thời điểm và cùng semantics

Không kết hợp “Redis memory peak lúc 18:00”, “value mean tháng trước” và “cache hit rate lúc 02:00” thành một capacity claim chắc chắn. Lập **timestamped baseline** và ghi rõ measurement sources, compression, namespace version, sampling bias và active pods.

## 4. Phân tích tại sao keyspace tăng

Giả sử một product view key có các chiều:

```text
productView:v3:{tenant}:{product}:{locale}:{currency}
```

Số tổ hợp tối đa về lý thuyết:

\[
K_{\max} \leq T \times P \times L \times C
\]

Trong đó `T` tenants, `P` products trên tenant, `L` locales, `C` currencies. Nếu T=1.000, P=10.000, L=3, C=2:

```text
1.000 × 10.000 × 3 × 2 = 60.000.000 possible keys
```

**Đây là upper bound minh họa**, nhiều product không tồn tại trong mọi tenant, nhiều locale/currency combinations không được truy cập, nên số resident keys thấp hơn.

### 4.1. Key cardinality tăng từ scope đúng

Tenant, locale, currency, schema version, authorization scope có thể **bắt buộc** để không trộn dữ liệu. Không xóa các chiều này khỏi key chỉ để tiết kiệm Redis RAM nếu chúng phân biệt data correctness hoặc security.

Tối ưu an toàn hơn:

- Không cache những combinations có rất ít reuse.
- Chuẩn hóa/canonicalize filters và sort order.
- Dùng TTL theo data class.
- Cache một derived projection nhỏ nếu phù hợp.
- Tách common immutable data khỏi user-specific parts khi authorization cho phép.

### 4.2. Key cardinality tăng từ lỗi thiết kế

Các trường sau có thể làm một request tạo key mới liên tục:

```text
timestamp=now()
random UUID
request_id
session_id không cần thiết
order of filters không canonicalized
non-deterministic serialization of query params
```

Trước khi mua RAM, kiểm tra liệu keys mới có **thực sự biểu diễn khác biệt dữ liệu** hay chỉ khác chuỗi không cần thiết.

### 4.3. Schema migration nhân memory tạm thời

Rollout từ namespace `productView:v3` sang `v4` có thể khiến **cả hai copies** tồn tại:

```text
Before: v3 keys retained
During: v3 + v4 overlap
After: v3 expire/reclaim
```

Với dữ liệu immutable/TTL dài, đỉnh memory trong migration có thể lớn hơn steady state rất nhiều. Dự toán overlap duration, retained bytes, source warm load và cleanup budget trước khi deploy.

### 4.4. Unbounded query-result cache

Cache search theo full free-text query, filters và pagination có thể tạo hàng triệu keys mà ít được đọc lại. Thêm Redis capacity chưa chắc tăng hit rate. Xem xét:

- Admission only for frequently reused normalized queries.
- Lower TTL/capacity per search region.
- Bounded page/size filters và cardinality budgets.
- Không cache unauthorized hoặc sensitive query results dưới shared key.

### 4.5. TTL không đồng nghĩa dữ liệu chắc được xóa tức thì

Redis có cơ chế expiration (passive/active), nên key hết TTL không nhất thiết bị thu hồi đúng tại nanosecond của deadline; cách đo DB size/memory có thể lệch trong các giai đoạn. Caffeine cũng có lazy/maintenance-based cleanup tùy access/implementation. Capacity model cần dựa **quan sát resident memory theo thời gian**, không chỉ lý thuyết TTL × write rate.

## 5. Working set và phân bố nóng: thứ quyết định RAM hiệu quả

Với `N` possible keys, workload hiếm khi uniform. Có thể có:

```text
Top 1% keys produce 60% reads
Top 5% keys produce 85% reads
Long tail 95% keys produce 15% reads
```

Đây là số minh họa. Việc cache hot set thay vì mọi possible key có thể giảm chi phí RAM lớn, nếu admission/eviction vẫn bảo vệ hot keys dưới tail churn.

### 5.1. Đếm distinct keys theo cửa sổ

Một key được đọc 10.000 lần/giờ chỉ chiếm **một entry**, trong khi 10.000 keys đọc một lần mỗi key có thể tạo **10.000 entries** nếu cache mọi miss.

```text
Scenario A: 10.000 reads to P42
Scenario B: 10.000 reads to 10.000 keys
```

RPS giống nhau nhưng memory/eviction/source costs rất khác.

### 5.2. Zipf-like popularity

Với rank i:

\[
P(i)=\frac{i^{-s}}{\sum_{j=1}^{N}j^{-s}}
\]

Hệ số s càng lớn thường càng tập trung vào top ranks. Fit từ production analytics; không chọn s=1 như quy luật mặc định. Zipf không mô tả hot-set rotation/time-of-day; cần bổ sung temporal model khi dùng để dự báo capacity.

### 5.3. Hot working set theo byte, không chỉ số key

Một hot set 100.000 entries mỗi entry trung bình 2 KiB khác một hot set 100.000 entries trung bình 100 KiB.

\[
B_{\text{hot}} \approx
\sum_{k\in\text{hotset}} B_k
\]

Trong đó `B_k` nên tính key + value + overhead theo tầng lưu trữ. Nếu hot keys có payload lớn hơn long tail, không dùng mean toàn keyspace để dự báo hot memory.

### 5.4. Reuse distance và admission

Một key có frequency cao nhưng những reads cách nhau nhiều giờ có thể không còn trong cache TTL 30 phút. Những chỉ số hữu ích:

- Number of distinct keys giữa hai accesses cùng key (reuse/stack distance).
- Inter-arrival distribution.
- TTL/freshness age.
- Frequency trong các cửa sổ thời gian.
- Churn rate khi hot set dịch chuyển.

Đo được **reuse under TTL** quan trọng hơn chỉ biết top counts tích lũy 30 ngày.

### 5.5. Capacity có thể đạt từ request-weighted hit target

Đặt mục tiêu:

```text
Origin source calls <= sustainable 500/s
Cacheable read traffic peak 4.000/s
No coalescing assumption
```

Hit fraction cần đạt sơ bộ:

\[
h_{\min}\geq 1-\frac{500}{4.000}=87{,}5\%
\]

Nhưng source direct reads, retries, warm/refresh, query fan-out và reserve cũng dùng capacity; vì vậy **87,5% không tự là ngưỡng production đủ an toàn**. Dùng actual source-call metrics và headroom để quyết định mục tiêu hit.

## 6. Dung lượng và kích thước payload có phân bố

### 6.1. Không dùng mỗi p50

Ví dụ:

| Chỉ số payload serialized | Kích thước minh họa |
| --- | ---: |
| p50 | 1 KiB |
| p90 | 8 KiB |
| p95 | 24 KiB |
| p99 | 80 KiB |
| p99,9 | 256 KiB |
| mean theo resident keys | 4 KiB |

Nếu lấy p50=1 KiB cho toàn bộ 10 triệu keys, bạn có thể đánh giá thấp dataset nhiều lần. Nếu lấy p99=80 KiB nhân 10 triệu, bạn có thể đánh giá quá cao **trung bình**. Dùng mean của **resident distribution**, cộng safety scenarios cho tail.

### 6.2. Size có thể tăng theo thay đổi schema

Product DTO v4 thêm variants, localized descriptions, embedded recommendations:

```text
v3 mean serialized bytes: 1.5 KiB
v4 mean serialized bytes: 2.4 KiB
Same resident keys: size +60%
```

Nếu cache size capacity chỉ dựa trên key count, schema migration sẽ vượt memory budget mà không thấy số keys tăng.

### 6.3. Request-weighted bytes khác retained bytes

Ví dụ 90% unique keys 1 KiB, 10% 100 KiB:

```text
Mean per key = 0.9×1 + 0.1×100 = 10.9 KiB/key
```

Nếu keys 100 KiB nhận 70% requests:

```text
Mean per request = 0.3×1 + 0.7×100 = 70.3 KiB/read
```

Một mô hình dung lượng phải tính **key-weighted size cho retention** và **traffic-weighted bytes cho bandwidth/CPU**.

### 6.4. Compression cần đo trên payload thật

Một value nén từ 32 KiB xuống 8 KiB tiết kiệm network/memory Redis nhưng tăng CPU nén/giải nén, có thể làm p99 xấu. Đừng test với toàn ký tự lặp gây compression ratio phi thực tế. Giới hạn decompressed bytes để chống expansion bombs.

### 6.5. Key bytes cũng phải tính

`productView:v4:tenant:product:locale:currency` dài hơn `P42`, đặc biệt khi tenant/product IDs là opaque strings. Nếu có hàng chục triệu keys, vài chục bytes per key trở thành nhiều GiB sau overhead và replication.

## 7. Tính ngân sách bộ nhớ Redis bằng ví dụ định lượng

**Quan trọng:** Redis `used_memory`, RSS, `maxmemory` và tổng RAM máy không phải cùng một đại lượng. Giá trị per-key overhead thay đổi theo Redis version, data type, allocator, key/value lengths và encoding. Công thức dưới đây là **mô hình lập kế hoạch ban đầu**, phải đối chiếu với thực nghiệm.

### 7.1. Công thức dataset memory sơ bộ

Cho một cache region:

\[
M_{\text{logical}}\approx K_{\text{resident}}\times
(\overline{B_{\text{key}}}+\overline{B_{\text{value}}}+\overline{B_{\text{overhead}}})
\]

Với nhiều regions:

\[
M_{\text{dataset}}\approx\sum_r
K_r(\overline{B_{k,r}}+\overline{B_{v,r}}+\overline{B_{o,r}})
\]

Nếu sizes có tương quan với popularity và TTL, dùng **mean trên retained entries của mỗi region**, không mean ngẫu nhiên của toàn bảng DB.

### 7.2. Tình huống 12 triệu resident keys

Giả định:

```text
Resident keys (across primaries):    12.000.000
Mean Redis serialized value:         1.536 bytes
Mean key bytes:                         64 bytes
Approx metadata/allocator overhead:    200 bytes/key
-------------------------------------------------
Planning bytes per key:              1.800 bytes
```

Từ đó:

\[
M_{\text{primary dataset}}\approx
12.000.000\times1.800
=21.600.000.000\text{ bytes}
\]

Tương đương khoảng:

```text
21.6 GB (decimal)
20.12 GiB (binary, 1024^3 bytes)
```

**200 bytes/key là giả định minh họa**, không phải “Redis luôn tốn 200 bytes metadata”. Với millions keys, chênh 50 bytes/key nghĩa là thêm ~0,6 GB; đo bằng representative sample và Redis memory metrics.

### 7.3. Replicas làm tăng tổng dataset memory

Nếu mỗi primary có một replica giữ gần đủ dataset:

```text
Primary dataset across all shards: ~20.12 GiB
Replica dataset across all shards: ~20.12 GiB
Total dataset across 6 nodes:      ~40.23 GiB
```

Replication không có nghĩa mỗi replica giữ **toàn bộ cluster** trong Redis Cluster shard topology; replica theo primary/shard được gán. Phải tính đúng topology.

### 7.4. Allocator/RSS và system headroom

Nếu dùng một factor 1,25 để **ước lượng RSS từ dataset memory** cho bước sơ bộ:

```text
40.23 GiB × 1.25 ≈ 50.29 GiB aggregate RSS estimate
```

Đây **không** phải định nghĩa chính xác của Redis `mem_fragmentation_ratio` và không phải overhead cố định. RSS còn phụ thuộc allocator retention, fragmentation, replica/output buffers, AOF/RDB fork copy-on-write, replication backlog, client buffers, filesystem page cache và system components.

Đừng lấy RSS 50 GiB rồi đặt mỗi Redis node `maxmemory=50 GiB`; `maxmemory` được áp theo Redis process/node và thường dựa trên dataset/accounted memory semantics, với một số khoản memory excluded khỏi eviction calculation. Phải phân biệt **node physical RAM, operating system reserve, RSS, accounted memory và maxmemory**.

### 7.5. Chia theo shard trước khi chọn node size

Giả sử 3 primary shards, một replica mỗi primary, phân bố keys **đều về bytes**:

```text
Primary dataset per shard: 20.12 / 3 ≈ 6.71 GiB
Replica dataset per shard: ~6.71 GiB
6 nodes total aggregate dataset: ~40.23 GiB
```

Mỗi node cần dự toán:

```text
Expected accounted memory
+ allocator/fragmentation/OS/headroom
 + persistence/recovery/replication buffers
 + application-specific burst/growth
 <= physical RAM envelope
```

**Đừng giả phân bố đều nếu có hot shard hoặc skewed key sizes**. Hash slots có thể chia số keys khá đều nhưng bytes hoặc commands/s vẫn lệch.

### 7.6. `MEMORY USAGE` và sampling

Redis có command `MEMORY USAGE key` để ước lượng bytes một key chiếm trong Redis, với tùy chọn sampling cho một số composite types. Có thể lấy **mẫu representative key/value types** trên môi trường an toàn:

```redis
MEMORY USAGE productView:v4:tenantA:P42
TTL productView:v4:tenantA:P42
TYPE productView:v4:tenantA:P42
```

Đây là **ví dụ command**, không phải output thực. Không chạy `MEMORY USAGE` trên hàng triệu keys và không dùng `KEYS *` trong production để lập inventory. Nếu cần duyệt keyspace, `SCAN` có giới hạn/rate budget và biết rằng kết quả không là snapshot nhất quán; thay bằng sampling/analytics/counters nếu có thể.

### 7.7. Kiểm chứng bằng delta thực nghiệm

Một cách đo:

1. Tạo dedicated Redis test instance với version/config tương ứng.
2. Đo baseline `used_memory`, RSS và overhead.
3. Seed một tập key/value có **phân bố sizes và TTL thực tế**.
4. Đo delta memory/entry theo cohorts/value types.
5. Chạy qua các chu kỳ TTL, churn, persistence và có/không có replicas.
6. So với công thức, cập nhật overhead factor và confidence range.

Memory/entry đo khi vài nghìn keys có thể chưa mô tả allocator behavior ở hàng triệu keys; tăng dataset theo bậc trong môi trường cho phép.

## 8. Dự toán JVM và Caffeine L1

Caffeine local giữ **Java object/value references** trong từng JVM. Dùng Redis serialized bytes để trực tiếp tính heap thường sai vì Java object headers, arrays, strings, references, maps và GC/allocator.

### 8.1. Một ngưỡng Caffeine theo entries

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;

Cache<String, ProductView> cache = Caffeine.newBuilder()
    .maximumSize(20_000)
    .expireAfterWrite(Duration.ofSeconds(45))
    .recordStats()
    .build();
```

`ProductView` là DTO do ứng dụng định nghĩa. `maximumSize(20_000)` giới hạn **ước lượng số entries theo eviction policy**, không giới hạn heap thành 20.000 KiB hoặc một số bytes cố định.

### 8.2. Ước lượng object footprint

Nếu application profiling cho thấy **mean retained footprint** ~3 KiB/entry (bao gồm phần overhead phân bổ cho cache, giả định), 20.000 entries:

```text
20.000 × 3 KiB = 60.000 KiB ≈ 58.6 MiB
```

Nhưng `60.000 KiB` chỉ là estimate của retained entries, **không bao gồm mọi allocation in-flight, thread stacks, direct buffers và heap fragmentation**. Nếu GC cần thêm live-set headroom, heap cap không nên bằng đúng 58,6 MiB.

### 8.3. Nhiều JVM có nhiều bản sao hot set

Nếu 12 JVMs mỗi JVM giữ ~58,6 MiB dữ liệu:

```text
Cluster-wide nominal L1 retained footprint:
12 × 58.6 MiB ≈ 703 MiB
```

Đây là **tổng retained footprint phân tán**, không cộng vào RAM của một pod. Mỗi pod vẫn phải có heap/RSS budget riêng; hai pods không thể chia sẻ local Caffeine memory.

### 8.4. Size-based vs weight-based eviction

Với payload chênh lệch lớn, có thể muốn weight:

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.nio.charset.StandardCharsets;

Cache<String, byte[]> cache = Caffeine.newBuilder()
    .maximumWeight(256L * 1024 * 1024)
    .weigher((String key, byte[] value) -> {
        // Synthetic cost estimate, không phải heap measurement.
        long bytes = (long) key.getBytes(StandardCharsets.UTF_8).length
            + value.length + 96L;
        return (int) Math.min(Integer.MAX_VALUE, Math.max(1L, bytes));
    })
    .recordStats()
    .build();
```

**Cảnh báo:**

- Ví dụ lưu `byte[]` chứ không phải `ProductView` DTO; với DTO cần weigher dựa trên estimated retained cost tương ứng.
- `maximumWeight` kiểm soát **tổng estimated weight** theo policy, **không là giới hạn JVM RSS/heap chính xác**.
- Với Caffeine, weight thường được tính ở lần tạo/cập nhật entry; **không tự theo dõi đột biến nếu mutable value bị thay đổi tại chỗ**. Ưu tiên immutable values.
- Tránh gọi serializer/`ObjectMapper.writeValueAsBytes` đắt đỏ bên trong `weigher` trên hot path; nếu size được tính sẵn khi fill, giữ metadata hoặc lưu bytes.
- Nếu một entry lớn hơn toàn budget hoặc weight vượt phạm vi `int`, thiết kế cần **max-single-entry size/admission policy** riêng, không chỉ saturate weight rồi kỳ vọng eviction tự giải quyết.

### 8.5. JVM heap và container RSS khác nhau

Một pod có:

```text
JVM heap:             1.0 GiB
Direct/native memory: 0.3 GiB
Stacks/metaspace/etc: 0.2 GiB
Total process RSS:    can exceed 1.0 GiB
```

Con số minh họa. Với Kubernetes memory limit 1,2 GiB, pod có thể bị OOMKilled dù `-Xmx=1g` chưa bị JVM heap OOME. Cần đo RSS/container memory, GC và allocation rate, không chỉ `heap_used`.

### 8.6. Scale-out có hiệu ứng kép

Thêm JVMs có thể:

- Tăng request-serving CPU capacity.
- **Tăng tổng L1 replicas** của cùng hot entries.
- Gây Caffeine cold-start misses và load Redis/source.
- Tăng Redis connections/pools và metrics series.

Scale 12→24 pods không chỉ “gấp đôi request capacity” nếu Redis/source là nút cổ chai. Phải load-test rolling scale-out với L1 cold.

## 9. Network/CPU throughput: RAM chưa đầy vẫn có thể nghẽn

### 9.1. Công thức băng thông đọc tối thiểu

Giả sử Redis thực trả `R` successful reads/s, payload average (traffic-weighted) `B` bytes:

\[
BW_{\text{payload}}\approx R\times B
\]

Nếu Redis phục vụ 15.000 hits/s, trung bình 12 KiB/hit:

```text
15.000 × 12 KiB = 180.000 KiB/s
≈ 175.8 MiB/s
≈ 1.475 Gbit/s (payload only, 8 bits/byte)
```

Chưa tính key bytes, protocol framing, TCP/TLS, replica traffic, writes, failover re-sync, misses và retries. **Bandwidth planning phải bao gồm cả server egress và link/interface bottlenecks**, không chỉ payload.

### 9.2. Request-weighted size là quan trọng

Nếu payload lớn nằm trong hot keys, network có thể tăng rất nhanh dù `number of keys` không đổi. Dùng request-weighted mean bytes/hit đo trong đúng peak window, không mean theo random DB record.

### 9.3. Redis CPU và single-threaded command execution

Redis command processing có những phần chủ yếu xử lý tuần tự theo event loop/command semantics, dù Redis hiện đại có hỗ trợ một số IO threads/worker mechanisms. Một hot shard/command đắt có thể bão hòa **trước khi toàn cluster dùng hết CPU cores**.

Theo dõi:

- Commands/s và operation mix `GET/SET/MGET`.
- Command latency p95/p99, network queue.
- Lua/script CPU và blocking operations.
- Big keys, slowlog/latency monitoring.
- Hot hash slots/shards và replica traffic.

Không mặc định tăng RAM sẽ giảm latency của expensive Lua/large responses.

### 9.4. Connection pools và concurrency

Little's Law trong hệ ổn định:

\[
L=\lambda W
\]

Nếu Redis operations `λ=20.000/s` và average latency `W=0,003s`:

```text
Average in-flight ≈ 60 operations
```

Nếu latency tăng lên 30ms mà offered traffic vẫn giữ:

```text
Average in-flight ≈ 600 operations
```

Điều này không có nghĩa “cần 600 physical Redis connections”. Tùy client multiplexing/pipelining/connection behavior; phải đo pool wait và in-flight thực, dùng bounded queues/deadlines.

### 9.5. Replication và persistence tiêu bandwidth thêm

Một primary ghi 50 MiB/s cache updates có thể tạo replication traffic và AOF disk IO tương ứng với cấu hình, dù client chỉ đọc vài MB/s. Khi scale, đo:

- Replica replication link throughput/lag.
- AOF/RDB disk capacity/fork overhead.
- Restore/sync duration.
- During-failover burst traffic.

Cache là dữ liệu dẫn xuất nhưng điều đó **không tự cho phép bỏ persistence hoặc replicas**. Quyết định phải dựa recovery time/source load budget và việc Redis có chứa state nghiệp vụ khác hay không.

## 10. Source capacity: điều kiện để cache fail-safe

Khi cache hoạt động bình thường, nguồn chỉ nhận một phần reads. Khi Redis bị timeout, L1 cold hoặc schema mismatch, miss rate có thể tăng đột ngột.

### 10.1. Từ effective hit rate đến potential misses

Nếu `λ=6.000 reads/s` và hit fraction `h=0,95`:

\[
\lambda_{\text{miss}}\approx6.000(1-0,95)=300/s
\]

Nếu h giảm còn 0,20 sau Redis outage:

```text
6.000 × (1 - 0.20) = 4.800 potential miss requests/s
```

Nếu DB chỉ chịu 1.000 reads/s bền vững, **không thể phục vụ tất cả 4.800 nguồn reads ngay**. Cần admission, request shedding, source bulkhead, per-key single-flight và degraded-mode policy.

### 10.2. Miss requests không đồng nghĩa source queries

`300 misses/s` có thể tạo:

- Ít hơn 300 source calls/s nếu gộp cùng key/batching.
- Nhiều hơn 300 SQL statements/s nếu loader fan-out nhiều queries.
- Thêm warm/refresh/retry/direct workload.

**Đo actual origin calls/s**, phân loại reason và peak, không suy trực tiếp từ hit fraction.

### 10.3. Ngân sách bảo vệ nguồn

Giả sử:

```text
Origin sustainable read capacity:       1.200/s
Direct/uncached traffic:               -200/s
Foreground cache-miss source loads:    -600/s
Reserve for burst/failure:            -200/s
--------------------------------------------
Preliminary background warm budget:     200/s
```

Đây là ceiling sơ bộ, không là lệnh chạy 200/s ngay. Warm nên ramp 20→60→120/s với API/source SLO gates và tổng budget áp cho **toàn cluster**, không cho mỗi pod.

### 10.4. Single-flight khác global bulkhead

- Single-flight gộp nhiều concurrent loads **cùng key**, thường trong một cache instance.
- Global bulkhead/rate limit bảo vệ nguồn khỏi **nhiều distinct keys**, retries và tất cả replicas.
- Distributed coordination có overhead/failure modes, không tự do Spring `@Cacheable(sync=true)` cung cấp cho mọi JVM.

### 10.5. Capacity plan phải có graceful degradation

Nếu cache mất và nguồn không chịu được full traffic, cần hợp đồng rõ:

- Những endpoints được fail-open/degrade?
- Những data classes cho phép stale trong hard age?
- Những actions (authorization/payment/stock commit) phải fail-closed/authoritative?
- Cách throttle/503 có Retry-After theo API contract?
- Ai có thể bật kill switch warm/refresh?

**Không phục vụ sai quyền hoặc dữ liệu giao dịch cũ chỉ để giữ hit rate/p99 đẹp.**

## 11. TTL và eviction là công cụ kiểm soát resident capacity

### 11.1. TTL ảnh hưởng steady-state resident keys

Trong một mô hình đơn giản với arrival của **new distinct keys** `u` keys/s và TTL `τ` giây, không eviction và không reuse:

\[
K_{\text{resident}}\approx u\tau
\]

Ví dụ `u=50` new keys/s, TTL=600s:

```text
50 × 600 = 30.000 nominal resident keys
```

**Giới hạn:** Đây chỉ là mô hình đơn giản. Reuse, overwrite, capacity eviction, hot-key refresh, expiration cleanup và distribution thời gian khiến resident thực khác. Với cache hot workload nên đo trực tiếp size/churn.

### 11.2. TTL không thay data freshness contract

TTL ngắn giảm retained memory và stale window nhưng tăng source misses. TTL dài có thể tăng hit rate nhưng giữ stale data lâu hơn. Chọn TTL theo:

- Data class và hard maximum age.
- Update/invalidation guarantee.
- Source capacity và burst tolerance.
- Cache payload size/working set.
- Negative cache policy.

Đừng tăng TTL của authorization/price/stock chỉ để tránh mua RAM.

### 11.3. Eviction policy khác expiration

- `expireAfterWrite`: hết hạn theo thời điểm tạo/cập nhật (cụ thể theo provider).
- `expireAfterAccess`: dựa vào access, có thể giữ hot entry lâu nếu vẫn được truy cập.
- Redis TTL: key expiration theo Redis semantics.
- Redis `maxmemory-policy`: có thể evict khi memory pressure theo policy, hoặc reject writes nếu policy không cho evict.
- Manual invalidation: theo source commits/events/version.

**Không gộp mọi mất key thành “eviction”** nếu metrics không phân biệt reason tin cậy.

### 11.4. TTL jitter để giảm synchronized expiry

Nếu 100.000 hot keys được prewarm trong 10 giây với TTL=300s, sau 5 phút có thể có miss wave. Jitter:

\[
TTL_{\mathrm{effective}}=TTL_{\max}-J,\quad 0\leq J\leq\Delta
\]

Ví dụ hard upper bound 300s, chọn `J` từ 0..45s → TTL 255..300s. **Không cộng jitter thành 300..345s** nếu contract hard age tối đa 300s.

### 11.5. Eviction theo hiệu quả dữ liệu

Khi keyspace tăng, đánh giá:

- Có bao nhiêu key chỉ được đọc một lần?
- Tỷ lệ hits và bytes saved của hot set?
- Eviction làm origin QPS tăng bao nhiêu?
- Một cache region lớn có chiếm quá nhiều RAM so với lợi ích?
- Admission policy có tránh tail scan pollution không?

Không thể “fix” cache thrashing bằng một TTL ngắn hơn nếu nó tăng reloads cho hot keys; phải đo từng trường hợp.

## 12. Capacity budget cho persistence, failover và rolling changes

### 12.1. N+1/headroom không chỉ là số node

Một cluster chịu lỗi cần xác minh khi mất một node/primary/availability zone:

```text
Remaining nodes:
  memory for promoted/relocated datasets?
  CPU and commands/s after redistribution?
  network + replication resync bandwidth?
  client connection/retry surge?
  origin loads from lost keys?
```

Nếu mỗi node vận hành ở 95% RAM và 90% CPU steady, **không đủ headroom cho biến cố failover** chỉ vì có replica.

### 12.2. Replica không làm RAM của primary nhỏ đi

Replica lưu bản sao dataset của primary, không chia nhỏ dataset như shard. Thêm replica giúp HA/read scaling theo policy nhưng tăng tổng memory/cost và có replication lag. Nếu read từ replica, cần đánh giá freshness/consistency contract.

### 12.3. Failover recovery cần dự báo bytes cần đồng bộ

Một replica cần full resync có thể nhận lượng dữ liệu lớn. Estimate:

\[
T_{\text{sync,ideal}}\approx
\frac{B_{\text{to-transfer}}}{BW_{\text{effective}}}
\]

Ví dụ 10 GiB trên link hiệu dụng 100 MiB/s:

```text
10 × 1024 / 100 ≈ 102.4 seconds (ideal lower bound)
```

Trong thực tế còn disk/CPU/serialization/network contention, protocol overhead và dữ liệu thay đổi trong khi sync. Không cam kết failover RTO bằng đúng lower bound này.

### 12.4. Fork/COW trong RDB/AOF

Redis persistence/snapshot có thể sử dụng `fork` và copy-on-write: khi dữ liệu bị sửa trong lúc child process ghi snapshot, trang bộ nhớ có thể bị copy và peak RSS tăng. Dự toán **memory headroom cho peak write workload**, không chỉ steady used_memory.

Các mức peak và mechanisms phụ thuộc Redis version, OS, allocator và persistence config; quan sát thực nghiệm trên môi trường tương ứng.

### 12.5. Rolling upgrade có overlap

Khi Redis nodes/clients và Spring Boot pods được rollout theo đợt:

- Pods cũ/mới cùng chạy, mỗi nhóm có Caffeine local state.
- Namespace v3/v4 cùng tồn tại.
- Connection pools tăng trong overlap.
- Warm jobs có thể tạo source burst.
- New client versions có thể đổi serialization/key TTL.

**Tính peak resource trong rollout**, không chỉ sau khi mọi pod chuyển phiên bản.

### 12.6. Backup/restore và tính đáng tin của cache

Cache derived data có thể rebuild từ DB, nhưng rebuild 20 triệu keys có thể cần hàng giờ source reads và làm API suy giảm. Quyết định RDB/AOF/replication dựa vào:

- Recovery-time objective và availability.
- Source capacity khi rebuild.
- Cache correctness/version.
- Có những state khác không thể rebuild đang nằm chung Redis không?
- Chi phí RAM/disk/IO của persistence.

Không mặc định Redis cache có thể bị xóa bất kỳ lúc nào mà hệ vẫn sống sót.

## 13. Dự báo tăng trưởng 3, 6 và 12 tháng

Dự báo cần tách **keys, bytes/entry, read/write traffic, retention và replicas**. Một con số “data tăng 10%” không đủ nếu payload size và số key trên mỗi product cũng tăng.

### 13.1. Mô hình tăng trưởng theo phần trăm

Nếu resident keys hiện tại `K_0`, tăng `g` mỗi tháng:

\[
K_n=K_0(1+g)^n
\]

Giả sử `K_0=5.000.000` keys và `g=7\%`:

| Thời điểm | Dự báo resident keys (làm tròn) |
| --- | ---: |
| Hiện tại | 5,00 triệu |
| 3 tháng | 6,13 triệu |
| 6 tháng | 7,50 triệu |
| 12 tháng | 11,26 triệu |

Phương trình phù hợp khi **tốc độ tăng tỷ lệ ổn định tương đối**; không tự dự báo chính xác sản phẩm tăng trưởng theo campaign, onboard tenant lớn hay thay đổi TTL.

### 13.2. Payload growth cũng phải nhân

Nếu mean bytes/entry tăng từ 1,8 KiB lên 2,4 KiB trong 12 tháng, ngoài số keys tăng:

```text
Now:  5M × 1.8 KiB ≈ 8.58 GiB serialized values
12m: 11.26M × 2.4 KiB ≈ 25.78 GiB serialized values
```

Đây **chỉ là serialized values**, chưa tính key/overhead, replicas, RSS/headroom và ephemeral migration copies. Growth của **bytes** có thể lớn hơn nhiều so với growth của **keys**.

### 13.3. Mô hình multiplicative đầy đủ

Nếu:

- `K_n` resident keys.
- `b_n` mean bytes/key theo resident distribution.
- `o_n` overhead/key.
- `r_n` số copies do replicas (ví dụ một primary + một replica =2).
- `f_n` resource-envelope/fragmentation planning factor.

\[
M_n \approx K_n(b_n+o_n)r_n f_n
\]

Đây là **capacity envelope đơn giản**, không phải công thức chính thức Redis RSS; source memory overhead và persistence peak nên đo riêng. Nếu có shards/regions, tính **per shard** rồi tổng hợp.

### 13.4. Ba kịch bản thay vì một đường đẹp

| Giả định | Conservative growth | Base | Stress |
| --- | ---: | ---: | ---: |
| Resident key growth/tháng | 3% | 7% | 12% |
| Mean value growth sau 12m | +5% | +25% | +60% |
| Migration overlap | 10% | 25% | 80% |
| Peak read traffic | 1,3× | 1,8× | 3× |
| Hot-key skew | Tương tự hiện tại | Tăng | Shard hot đáng kể |

Các thông số **đều là giả định để xây phương pháp**. Lấy sự kiện kinh doanh/onboarding, lịch campaign, product roadmap và telemetry thực để xây scenarios có xác suất, owner, trigger và review date.

### 13.5. Growth rate của logical keys có thể không giống resident keys

Nếu TTL mới giảm từ 1 giờ xuống 15 phút, resident keys có thể giảm dù logical keyspace và traffic tăng. Ngược lại, khi TTL tăng hoặc add cache regions, resident keys tăng mà số users không đổi. Forecast phải phản ánh **TTL/admission policy** đã và sẽ áp dụng.

### 13.6. Từ forecast thành thời hạn ra quyết định

Ví dụ một shard có:

```text
Current peak accounted memory: 60% maxmemory
Growth expected:              +7%/month (dataset bytes)
Required operating ceiling:   75% maxmemory under normal peak
Procurement + migration lead: 8 weeks
```

Thời gian lý tưởng đến 75% (nếu mọi thứ khác không đổi):

\[
n=\frac{\ln(0{,}75/0{,}60)}{\ln(1{,}07)}
\approx3{,}3\text{ tháng}
\]

Khi lead time gần 2 tháng, **không đợi đến lúc 75% mới bắt đầu chuẩn bị**. Nhưng 75% là example trigger không phải giá trị Redis chính thức; cần thêm persistence/failover memory envelope và per-shard bytes growth.

### 13.7. Capacity forecast cần cập nhật định kỳ

Có thể review hàng tuần/tháng:

```text
Actual resident bytes vs forecast
Actual key count / bytes per entry growth
Read/write QPS peaks
Hot set / TTL / eviction shifts
Shard imbalance
Replication and recovery headroom
Forecast error and upcoming changes
```

Một forecast cũ sau thay đổi serializer/schema hoặc onboarding tenant rất lớn nên được hiệu chỉnh ngay, không chờ lịch review tháng.

## 14. Sharding Redis và các nút nghẽn không đồng đều

Thêm shards có thể tăng tổng memory/throughput, nhưng không tự xóa hot key bottleneck hoặc guarantee zero downtime.

### 14.1. Thứ cần cân bằng không chỉ số keys

| Thước đo per shard | Tại sao cần |
| --- | --- |
| Resident bytes | Tránh maxmemory/evictions |
| Read commands/s | Tránh hot shard CPU/network |
| Write commands/s | Tránh contention/replication lag |
| p95/p99 latency | Trải nghiệm người dùng |
| Big keys/top command patterns | Head-of-line blocking |
| Client pool/connection count | Connection pressure |
| Growth forecast | Một shard đầy trước shards khác |

Một shard chứa 10% keys nhưng 50% total traffic vẫn có thể là bottleneck dù tổng RAM cluster còn rất nhiều.

### 14.2. Redis Cluster hash slots

Redis Cluster phân keyspace thành hash slots, được phân bố cho primary nodes. Redis hash tags có thể cố ý gom nhiều keys vào cùng slot:

```text
{tenantA}:product:P42
{tenantA}:product:P43
```

Gom cùng hash slot giúp một số multi-key operations hợp lệ nhưng cũng có thể **làm mọi hot keys của tenantA dồn vào một shard**. Chỉ dùng hash tags khi cần và đã đánh giá độ lệch traffic/bytes.

### 14.3. Big key không tự chia thành nhiều shards

Một Redis STRING value 10 MiB vẫn được lưu tại **một key trên một shard**, dù cluster có nhiều shards. Sharding giúp phân nhiều keys; không tự tách object lớn. Xem xét:

- Giảm projection/payload.
- Phân trang hoặc chia content theo domain nếu đúng consistency contract.
- Giới hạn max-single-entry size và cache admission.
- Đo read amplification khi chia nhỏ.

Chia một value thành nhiều keys có thể tạo atomicity/invalidation complexity; không làm chỉ để né big-key metrics.

### 14.4. Thêm shard cần resharding plan

Khi scale 3→5 primary shards:

- Data/key hash slots cần migration.
- Network/CPU và command latency có thể tăng tạm thời.
- Clients cần tương thích topology updates/`MOVED`/`ASK` behavior.
- Replicas mới có thể cần full sync.
- Memory headroom cần có ở cả source/destination.
- Có thể có hot slots không được cân bằng tự động theo traffic.

**Không mặc định resharding không gây gián đoạn.** Test mixed traffic và stop criteria; kiểm tra bằng tools/commands được Redis version/provider quản lý hỗ trợ.

### 14.5. Cache prefix và tenant isolation

Namespace:

```text
data_caching:v4:productViews:<tenant>:<product>:<locale>
```

Là cách phân biệt key schema, **không tự tạo security isolation**. Dùng trusted tenant, Redis ACL/TLS và application authorization. Khi đổi prefix, forecast memory overlap và invalidation semantics.

### 14.6. Read replicas không miễn phí consistency

Đọc replica có thể phân phối reads nhưng:

- Replica lag và failover làm freshness không đồng nhất.
- Session/permission/stock-critical data có thể cần primary/source check.
- Replication bytes/cpu/network tăng.
- Cần đo `sourceVersion`/lag và actual read preference.

Không chọn replica reads chỉ vì dashboard CPU primary cao mà bỏ dữ liệu đúng.

## 15. Multi-tenant capacity, quotas và hiệu quả công bằng

Một tenant có thể tạo 80% requests hoặc 70% resident bytes. Nếu cache chia sẻ toàn bộ budget mà không có guardrails, tenant lớn có thể đẩy entries hữu ích của tenant khác ra khỏi cache.

### 15.1. Tách quota theo ba loại chi phí

1. **Data footprint quota:** số/bytes entries tương đương per tenant/cohort.
2. **Traffic quota:** requests/s, GET/SET and origin load traffic.
3. **Background maintenance quota:** refresh/warm/invalidation work.

Quotas phải được thiết kế theo doanh nghiệp, không gắn per-tenant chính xác vào Prometheus label mặc định. Per-tenant limiter có thể giữ state chi tiết ở store riêng; metrics xuất theo **bounded tier/cohort/outcome**.

### 15.2. Không coi key prefix là physical memory quota

`tenantA:` prefix không ngăn Redis nhận vô hạn SET vào namespace đó. Nếu cần enforce memory budget:

- Chọn admission/TTL/limits ở ứng dụng.
- Sử dụng Redis instances/namespaces/topologies tách biệt theo policy khi cần isolation mạnh.
- Bounded writes/s/key size.
- Per-tenant accounting theo event/estimation có chính sách.
- Limit query-result combinations/negative caching.

Trong một Redis Cluster dùng chung, per-tenant byte quota không được `maxmemory` tự enforce theo prefix.

### 15.3. Fairness và eviction

Giả sử:

```text
tenantE: 60% requests, 70% cache bytes
tenants A-D: combined 40% requests, 30% bytes
```

Nếu tenantE làm long-tail keys churn, những tenants nhỏ có thể tăng misses. Đo source loads/API p99 theo **bounded cohort**, và dùng offline analytics có ACL nếu phải phân tích ID tenant cụ thể.

### 15.4. Isolation có thể đáng chi phí

Tenant chứa data đặc biệt nhạy cảm hoặc có workload rất lớn có thể cần Redis pool/instance riêng, với các tradeoffs:

- Chi phí idle headroom/operational complexity tăng.
- Quản lý ACL/backup/failover tách được.
- Noisy-neighbor blast radius giảm.
- Cross-tenant correctness dễ chứng minh hơn, nhưng vẫn cần app authorization.

Không chỉ căn cứ “tenant lớn” mà tách hết: xem xét SLO, data class và chi phí vận hành.

### 15.5. Cardinality của tenant ID trong metrics

`cache_bytes{tenant_id="tenant-123"}` tạo time series theo mỗi tenant và có thể lộ metadata. Có thể:

- Export `tenant_tier`/`plan` theo nhóm nhỏ nếu có ích.
- Dùng per-tenant accounting in secured analytics store.
- Drill down bằng sampled logs/traces có redaction/retention.
- Đặt quotas và counters trong limiter nội bộ nhưng **không xuất mỗi key/user thành metric label**.

## 16. Tối ưu trước khi tăng RAM: giảm thứ không đáng cache

### 16.1. Bỏ uncacheable hoặc low-reuse entries

Những dữ liệu sau có thể không đáng lưu:

- Query text duy nhất hoặc random query parameters.
- User-specific single-use response.
- Giá trị lớn nhưng hiếm được đọc lại.
- Keys do lỗi canonicalization tạo trùng.
- Payload chứa phần không cần cho read model.
- Negative results với source error masquerading as NOT_FOUND.

Một admission policy có thể chỉ cache nếu resource/response đáp ứng tiêu chí; phải kiểm tra **correctness, latency và source load** sau khi bỏ caching.

### 16.2. Cache projection nhỏ, không cache domain graph

Thay vì Redis value chứa toàn bộ JPA entity/relationships, lưu immutable DTO phục vụ endpoint:

```java
public record ProductSummary(
    String id,
    String displayName,
    long sourceVersion,
    long updatedAtEpochMillis
) {}
```

Giảm payload có thể giảm RAM/network/serialization CPU, nhưng nếu endpoint khác cần fields bổ sung, đừng dùng chung DTO thiếu dữ liệu rồi bypass source correctness.

### 16.3. Tách shared data khỏi personalized data

Ví dụ product public attributes thường được chia sẻ, còn pricing/permissions theo tenant/user. Có thể cache phần public riêng, phần scoped riêng nếu:

- Key/tenant/locale isolation rõ.
- Invalidation/versioning bảo đảm.
- Response composition không lộ thông tin.
- Authorization vẫn kiểm tra mọi cache hit.

Không lấy “data public” làm lý do trả cùng giá/permission cho mọi tenant.

### 16.4. Compression theo threshold

Chỉ nén các entries vượt ngưỡng và có compression ratio có ích. Đo:

```text
saved Redis bytes
saved network bytes
added CPU encode/decode
added latency p95/p99
decompression max-output safeguards
```

Compression không miễn phí; không bật toàn hệ với tiny 100-byte entries nếu CPU overhead lớn hơn RAM savings.

### 16.5. TTL theo data class

```text
Public reference data: longer TTL if freshness allows
Product summary: medium TTL + event invalidation
User preferences: per-subject scoped TTL
Authorization/revocation: strict policy, source revision
Search result: short TTL, admission only if useful
```

Các mô tả là định hướng, **không cung cấp một TTL universal**. Hard age/consistency phải do nghiệp vụ quyết định.

### 16.6. Không xóa tất cả keys khi vượt budget

`FLUSHALL` trên Redis shared có thể xóa session/lock/cache regions khác và tạo DB stampede. Chọn:

- Prefix/namespace migration có thời hạn.
- Scoped eviction có race guard khi cần.
- Chuyển admission/TTL cho **new keys**.
- Graceful lower hit rate trong source budget.
- Thêm shard/RAM có kế hoạch nếu working set thực xứng đáng.

## 17. Kế hoạch mở rộng từng lớp

Không dùng một hành động “scale cache” cho mọi tình huống.

| Dấu hiệu | Ưu tiên phân tích | Hướng xử lý khả thi |
| --- | --- | --- |
| Redis used_memory gần budget, evictions tăng | Retained key/value bytes, TTL, hot set | Admission, TTL theo data class, thêm memory/shard |
| Redis p99 cao nhưng RAM thấp | Hot shard, network, command CPU | Hot-key distribution, reshard, client tuning |
| Caffeine GC/RSS cao | Object size, allocation, entry count | Weight/size budget, DTO optimization |
| Origin QPS tăng khi TTL hết | TTL wave, stampede, loader | Jitter, single-flight, global bulkhead |
| Key count tăng nhanh, hit không tăng | Low-reuse/dynamic keys | Canonicalization, selective caching |
| Per-tenant p99 không công bằng | Noisy neighbor, hotspots | Cohort quotas/isolation |
| Replica lag | Write volume, replication link | Network/IO capacity, topology/read policy |
| Failover làm DB quá tải | Source budget/cold L1 | Recovery gates, graceful degradation |
| Disk/RDB/AOF peak cao | Persistence/COW | More headroom, schedule/IO optimization |
| Metric series tăng theo keys | High-cardinality labels | Fix instrumentation, not cache capacity |

### 17.1. Scale up vs scale out

**Scale up** RAM/CPU cho node:

- Ít thay đổi sharding topology.
- Có giới hạn vật lý/giá thành và failure blast radius.
- Có thể cần restart/migration tùy provider.

**Scale out** thêm Redis shards:

- Phân nhiều keys và throughput.
- Cần slot migration, replica and client topology planning.
- Hot single key vẫn có thể nghẽn một shard.
- Chi phí network/ops cao hơn.

Không quyết định dựa trên một metric duy nhất. Một node đang CPU-bound có thể không cải thiện khi tăng RAM; một Redis Cluster mất headroom cho failover cũng không an toàn dù average CPU thấp.

### 17.2. Cân nhắc Caffeine near-cache

Caffeine L1 giúp giảm Redis network nhưng tạo:

- Multiplication of local memory across pods.
- Cold-start load khi autoscale/rollout.
- Cross-node invalidation complexity.
- Stale window nếu L1 TTL dài hơn freshness requirement.

Scale pods phải tính Redis QPS và nguồn reload trong rolling/cold scenarios, không chỉ CPU API.

### 17.3. Tăng load source không phải giải pháp vô hạn

Khi Cache L2 đầy và hit rate giảm, tăng DB connection pool có thể giúp tạm thời nhưng cũng có thể khiến DB bão hòa. Sửa root cause cache key/TTL/eviction/admission trước; source protection vẫn cần như safety net.

### 17.4. Migration và rollback

Cho mỗi thay đổi capacity lớn, xác định:

```text
Precondition: metrics baseline and source headroom
Canary: limited share / region
Ramp: controlled increment
Stop: p99/eviction/DB pool wait/lag breach
Rollback: old namespace/config compatibility
Postcheck: stable through TTL rotation and failover tests
```

Một rollback “xóa hết cache” có thể làm source quá tải hơn trước; phải có phương án rollback không yêu cầu full keyspace reset.

## 18. Ví dụ cấu hình Caffeine theo cache region

Đặt ngân sách Caffeine tại nơi tạo cache, thay vì dùng một cache name động mỗi tenant.

```java
package example.cache;

import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;
import org.springframework.cache.CacheManager;
import org.springframework.cache.caffeine.CaffeineCacheManager;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class LocalCacheConfig {

    @Bean("localCacheManager")
    CacheManager localCacheManager() {
        CaffeineCacheManager manager = new CaffeineCacheManager(
            "productViews", "referenceData");

        manager.setCaffeine(Caffeine.newBuilder()
            .maximumSize(20_000)
            .expireAfterWrite(Duration.ofSeconds(45))
            .recordStats());

        return manager;
    }
}
```

### 18.1. Những gì cấu hình này làm

- Chỉ định hai **logical cache regions cố định**, không tạo một native cache cho mỗi key.
- Áp chung Caffeine policy cho hai regions do manager này quản lý.
- Bật thống kê Caffeine.
- Giới hạn entries theo Caffeine capacity mechanism.

**Nó không tự tạo Redis L2**, không tự broadcast invalidation sang các JVM và không đảm bảo region-specific heap footprint. Nếu hai regions cần ngân sách/TTL khác nhau, tạo và bind các native Caffeine caches riêng theo config hoặc thiết kế custom manager phù hợp.

### 18.2. Phân biệt policy ứng dụng và hard freshness bound

TTL 45s là ví dụ. Nếu product data có hard freshness 30s, cấu hình 45s **không hợp lệ nếu không có sourceVersion/authoritative guard làm hạn tuổi hiệu lực**. Không chọn TTL chỉ để tăng hit.

### 18.3. Config per-cache khác config all-cache

Một CaffeineCacheManager dùng một Caffeine builder chung thường áp cùng policy cho cache names của manager đó. Đừng cho rằng mỗi tên `productViews`, `referenceData` tự nhận TTL/capacity khác nhau theo nhu cầu. Với per-region policies, kiểm tra cách register caches và lifecycle.

### 18.4. Theo dõi memory từ JVM profiler

Trong test, đo:

```text
cache estimatedSize
hits/misses/load/evictions
JVM heap live set
allocation rate
GC pause p99
container RSS
load source calls
```

Không dựa chỉ vào `estimatedSize() × avg JSON bytes` để báo đủ heap.

## 19. Ví dụ RedisCacheManager với TTL/namespace theo data class

RedisCacheManager hỗ trợ cấu hình TTL và serialization tùy phiên bản Spring Data Redis. Ví dụ với API thường gặp:

```java
package example.cache;

import java.time.Duration;
import java.util.Map;
import org.springframework.cache.CacheManager;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.redis.cache.RedisCacheConfiguration;
import org.springframework.data.redis.cache.RedisCacheManager;
import org.springframework.data.redis.connection.RedisConnectionFactory;

@Configuration
public class DistributedCacheConfig {

    @Bean("distributedCacheManager")
    CacheManager distributedCacheManager(
            RedisConnectionFactory connectionFactory) {

        RedisCacheConfiguration defaults =
            RedisCacheConfiguration.defaultCacheConfig()
                .entryTtl(Duration.ofSeconds(60))
                .disableCachingNullValues()
                .computePrefixWith(
                    cacheName -> "data_caching:v4:" + cacheName + "::");

        Map<String, RedisCacheConfiguration> byRegion = Map.of(
            "productViews",
                defaults.entryTtl(Duration.ofSeconds(45)),
            "referenceData",
                defaults.entryTtl(Duration.ofMinutes(10))
        );

        return RedisCacheManager.builder(connectionFactory)
            .cacheDefaults(defaults)
            .withInitialCacheConfigurations(byRegion)
            .disableCreateOnMissingCache()
            .build();
    }
}
```

### 19.1. Phạm vi ví dụ

Các method/config APIs có thể khác theo Spring Boot/Spring Data Redis version; chạy compilation/integration test theo BOM thật trước production. Bài không khẳng định đã build code.

**Điểm quan trọng:** `RedisCacheConfiguration.defaultCacheConfig()` có **value serializer default phụ thuộc Spring Data Redis version/config**, có thể dùng JDK serialization. Ví dụ chỉ minh họa **TTL, prefix, regions cố định**; **chưa phải cấu hình serializer an toàn production**. Với dữ liệu không tin cậy, cấu hình typed DTO/approved serializer và schema validation rõ (hoặc dùng RedisTemplate<byte[]> + typed codec) trước khi triển khai.

### 19.2. TTL không làm memory budget tự chính xác

Redis eviction/maxmemory, duplicate keys trong rollout, replica copies và allocator quyết định memory thực. TTL 45s là **thời gian chính sách** cho new fills, không phải lệnh xóa tức thì và cũng không tự giảm keys đã tồn tại có TTL cũ.

### 19.3. Tên vùng cache cố định tránh tăng trưởng vô ý

`disableCreateOnMissingCache()` (ở phiên bản hỗ trợ) ngăn tạo cache regions tùy ý khi không có tên cấu hình. Nó giúp tránh `cacheName = "productViews:" + tenantId` tạo hàng nghìn vùng và có thể tạo nhiều meters, nhưng cache **keys** bên trong một region vẫn cần key schema đúng theo tenant/resource.

### 19.4. TTL theo region chưa giải quyết invalidation

Nếu database commit product v8, Redis key v7 có thể còn TTL 45s. Với source freshness nghiêm ngặt phải invalidation/versioned key/transaction-aware logic; không suy “cache có TTL” là nhất quán hoàn toàn với DB.

### 19.5. Phân biệt Redis cache prefix và Redis Cluster slotting

Prefix `data_caching:v4:productViews::` không tự điều chỉnh hash slot distribution hay memory quota. Key hash tags nếu dùng phải có thiết kế dựa trên multi-key operation và shard balancing, không ngẫu nhiên gắn `{tenantId}` cho mọi key.

## 20. Capacity management qua feature flags và admission

Không phải mọi tăng trưởng đều cần schema change hoặc mua node mới. Một số tình huống có thể xử lý bằng chính sách admission/hotset.

### 20.1. Admission dành cho low-reuse data

Giả sử public search có:

```text
1 million distinct queries/day
Top 5.000 repeated queries = 70% of requests
Long tail queries rarely repeated
```

Cache mọi query 10 phút có thể giữ nhiều cold entries. Một giải pháp:

- Admission cho queries được chuẩn hóa và có reuse xác nhận.
- Lower TTL cho long tail, nếu product/business correctness cho phép.
- Limit maximum query result bytes.
- Precompute/cache only certain common summaries.
- Separate regions/quotas for search vs catalog.

**Các cách làm phải được kiểm thử**: một admission rule quá chặt có thể tăng DB QPS và gây failover fragility.

### 20.2. Không tính admission hit bằng cách gian lận mẫu số

Nếu bypass cache cho 60% requests ít reuse, báo “cache hit rate 99% trên phần được cache” có thể đúng nhưng không thể dùng nó làm tỷ lệ **toàn API tránh source**. Cần đo:

```text
total logical requests
cache-eligible reads
cache-bypass reads
cache hit/miss for eligible subset
actual origin loads
```

### 20.3. Đặt max-single-entry bytes

Một payload 5 MiB trong Redis/Caffeine có thể gây network/GC tail dù key hot. Đặt giới hạn theo data class:

```text
product summary: e.g. 32 KiB serialized
search page: e.g. 256 KiB serialized
reference data: measured limit
```

Các số **minh họa**, không tự động phù hợp với mọi dataset. Khi vượt limit, nên trả response hợp lệ trực tiếp hoặc thiết kế projection/pagination; không cắt JSON thô khiến value sai schema.

### 20.4. Feature flags phải tách chức năng

Ví dụ các công tắc:

```text
enable_cache_reads
enable_cache_writes
enable_background_warm
cache_admission_policy_version
source_load_budget
```

**Không bật/tắt tùy tiện** nếu semantics của ứng dụng thay đổi. Nếu disable cache read, source QPS có thể tăng mạnh; trước khi rollback cần bảo vệ nguồn và API contract.

### 20.5. Không cho warmers tranh nguồn foreground

Để giảm memory keyspace, một cleanup/preload job có thể vô tình bơm nhiều GET/SET hoặc DB reads. Cần:

- Background quota **toàn cluster**, không nhân theo pods.
- Bounded queue, deadline, cancellation.
- Pause khi origin/Redis p99 cao.
- Limit retry, tránh burst sau recovery.
- Metrics riêng warm tasks accepted/completed/rejected.

## 21. Dashboards và cảnh báo dung lượng

### 21.1. Một dashboard vận hành đủ dùng

| Panel | Metric/signal | Ý nghĩa |
| --- | --- | --- |
| Resident keys | Caffeine estimatedSize, Redis keyspace counters | Count growth |
| Value size | Sampled bytes/key p50/p95/p99 | Payload schema growth |
| Redis memory | used_memory, RSS, maxmemory, evictions | RAM và allocator |
| Redis per-shard | bytes, operations/s, latency | Uneven shards |
| Redis network | inbound/outbound bytes/s | Bandwidth và replication |
| Redis HA | replica lag, failover events, sync bytes | Recovery risk |
| Persistence | RDB/AOF duration, IO/errors, COW peak | Disk/memory spikes |
| Caffeine | hit/miss/eviction/load, estimated entries | Local working set |
| JVM | heap/RSS, GC pause, alloc rate | Local memory |
| Source | origin calls/s, DB p99/pool wait | Cache miss impact |
| API | p50/p95/p99, errors, 503/rejections | User SLO |
| Background | warm/refresh queues, concurrency | Competing load |
| Correctness | stale/version mismatch, invalid data, auth violations | Data safety |
| Forecast | actual vs projected bytes and growth | Procurement trigger |

**Không cần per-key Prometheus labels.** Giữ labels theo `cache_name`/`tier`/`operation`/`outcome`/`shard` có cardinality bounded. Hot keys dùng sampled traces/top-K analytics có ACL và retention.

### 21.2. Alert theo tốc độ tăng và thời gian đến ngưỡng

Không chỉ báo khi `used_memory > 90%`. Cần:

- Rate of change bytes/day (trên nhiều windows).
- Time-to-headroom-exhaustion.
- Eviction rate và source miss load correlation.
- Hot shard saturation dù total cluster memory thấp.
- Replica lag, persistence/failover reserve.

Forecast tuyến tính:

\[
T_{\text{until limit}}
\approx\frac{M_{\text{safe limit}}-M_{\text{current}}}
{\text{observed growth bytes/day}}
\]

Chỉ dùng khi growth positive/ổn định trong window và có dữ liệu đủ; với seasonality/sudden migrations nên dùng scenario-based forecast.

### 21.3. Ví dụ trigger có trách nhiệm

```text
Trigger A:
  Forecast to safe memory ceiling < provisioning lead time + buffer

Trigger B:
  One shard eviction rate sustained and origin QPS trending upward

Trigger C:
  Container RSS + GC p99 exceed SLO during warm/hot shift

Trigger D:
  Replica lag/failover headroom outside tested envelope
```

Threshold định lượng phải lấy từ hardware/provider/production SLO, không copy một mức 70/80/90% của bài học thành rule cứng.

### 21.4. Không alert theo mỗi cache key

`cache_memory_bytes{cache_key="..."}` là anti-pattern có thể tạo hàng triệu time series và rò resource IDs. Nếu nghi ngờ big keys, chạy **targeted, bounded sampling** trên test/production được phép, không scan toàn Redis mỗi vài giây.

### 21.5. Telemetry cũng cần capacity

Một cache có millions keys nhưng metrics chỉ cần dozens/hundreds bounded regions/tier combinations. Nếu custom metrics tạo tên region theo tenant hoặc key, sự cố telemetry có thể xảy ra trước sự cố Redis. Theo dõi active series, scrape/ingest errors và memory của monitoring backend.

## 22. Metrics nên gắn với tác động, không chỉ utilization

Một shard memory 75% có thể là hoàn toàn bình thường nếu:

- Evictions thấp.
- Hot set vẫn resident.
- API p99 và source QPS ổn.
- Có failover/persistence headroom đủ.
- Forecast còn thời gian chuẩn bị.

Ngược lại, 50% memory vẫn nguy hiểm nếu một hot key làm shard CPU/network bão hòa. Vì vậy:

```text
Memory utilization
    + Key/value growth rate
    + Miss/eviction impact
    + Origin load and API latency
    + Failover/persistence envelope
    = Actionable capacity signal
```

### 22.1. Sự khác nhau giữa utilization và saturation

`used_memory/maxmemory` cho thấy một phần utilization. Saturation có thể biểu hiện:

- Redis commands queue/latency.
- DB pool wait và HTTP timeouts.
- JVM GC p99/heap allocation pressure.
- Network drops/bandwidth ceiling.
- Disk snapshot backlog.

Đừng chọn action theo utilization mà không kiểm tra saturation.

### 22.2. Error budget và tính đúng đắn

Một capacity plan chỉ hợp lệ khi:

- API p95/p99/error SLO đạt.
- Origin sustainable QPS còn headroom.
- TTL/hard freshness không bị vi phạm.
- Không cross-tenant/authorization leak.
- Recovery sau failure được kiểm chứng.

Cache hit rate cao nhưng trả stale `ALLOW` hoặc sai giá chốt đơn **không được coi là thành công**.

### 22.3. Số liệu global không thay per-region view

Redis `evicted_keys` tăng không nói chắc productViews là thủ phạm nếu server dùng chung cho session/lock. Tách app-level metrics theo fixed cache regions và đo server-level per node, rồi tương quan.

### 22.4. Dùng metric labels bounded

Tốt:

```text
cache_lookup_total{cache_name="productViews",tier="redis",outcome="miss"}
redis_node_memory_used_bytes{node="redis-03"}
```

Không tốt:

```text
cache_lookup_total{cache_key="tenantA:P42",user_id="U123",...}
```

Tình huống cần tenant-specific analysis thì dùng secured analytics hoặc bounded cohort tags, không mặc định mỗi user/key thành metric time series.

## 23. Capacity load test: chọn workload có ích

Một test chỉ chứa 1.000 hot keys 1 KiB và warm sẵn sẽ chứng minh rất ít về 12 triệu keys với long tail.

### 23.1. Các phân bố cần mô phỏng

- Hot keys và long tail theo empirical/Zipf-like popularity.
- Actual serialized value size distribution/correlations.
- Keyspace cardinality và tenant/locale/query variants.
- Read/write/invalidation/refresh ratios.
- Time-of-day bursts và hot set shift.
- Cold/steady/rolling restart/replica failover.
- TTL expiry waves và memory eviction.

### 23.2. Cửa sổ đo

Tách:

```text
Cold start
Warm-up
Steady state
Capacity ramp
Peak burst
Long soak (through multiple TTL cycles)
Failure + recovery
```

Không trộn p99 cold với steady state thành một con số duy nhất để giải thích behavior.

### 23.3. Offered vs achieved RPS

Sử dụng open-loop arrival scheduling khi mục tiêu là capacity dưới incoming traffic độc lập response latency. Theo dõi **target/achieved RPS, dropped scheduled iterations, timeout/error và load generator CPU/network**.

Closed-loop users có thể tự giảm offered RPS khi API chậm, tạo **coordinated omission**; không tuyên bố capacity chỉ từ các requests hoàn thành thành công.

### 23.4. Không dùng fixture 100% cache hits

Để test growth thật, có:

- Hot set reuse.
- Cold long-tail churn.
- New keys/s.
- Huge payload tail.
- Writes/invalidation.
- Periodic TTL expiry.
- Source errors.

### 23.5. Test failover source headroom

Tạo tình huống Redis L2 outage/L1 cold có kiểm soát:

- Source gate ngăn quá tải.
- API fail/degrade đúng data class policy.
- Warm/refresh không cướp source capacity.
- Không bỏ authorization chỉ để giữ availability.
- Recovery p99 và origin QPS trở lại ngưỡng bền vững.

Không chạy thử fault injection phá hủy trên shared production Redis/DB.

## 24. Ma trận thí nghiệm capacity và growth

| Scenario | Biến thay đổi | Metrics/điều kiện đạt |
| --- | --- | --- |
| Base steady | Dataset và hot set hiện tại | API p99/hit/source QPS |
| +50% distinct keys | Tăng long tail | Eviction/source trend |
| +50% mean value bytes | Đổi DTO schema | Memory/GC/bandwidth |
| Bigger payload p99 | Heavy-tail values | Redis/client p99, buffers |
| Hot keys trở nên lớn | Size-popularity correlation | Network/heap hotspot |
| 3→5 shards | Redis slot migration | Balance, resharding latency |
| One primary down | Failover | RTO, lag, origin spike |
| One AZ unavailable | Topology/failure domain | Surviving capacity |
| 12→24 JVM pods | Rolling cold L1 | Redis QPS/DB headroom |
| TTL wave | Synchronized expires | Miss storm/retry/DB |
| TTL jitter | Spread expiry | Peak miss QPS giảm đúng policy |
| 2× writes | Invalidation/replication | Redis write CPU/lag |
| Dual namespace | v3/v4 overlap | Peak memory and backfill |
| Big-key load | Rare large values | Command latency/p99 |
| Search tail churn | Unique query keys/s | Admission effectiveness |
| Multi-tenant skew | One cohort grows | Fairness and quotas |
| Compression on/off | Network vs CPU | Bytes saved vs p99/CPU |
| Warm-up 0→target | Background load ramp | Source budget protected |
| Redis maxmemory pressure | Controlled dataset growth | Eviction, source cost |
| Source slowdown | Inject DB p99 | Queue/bulkhead/fallback |
| Long soak | Hours/days, multiple TTLs | Memory leak/fragmentation |
| Telemetry stress | More keys, fixed metrics | Series count bounded |

**Mỗi test phải có baseline, seed/workload, SLO, stop criteria và rollback.** Không chạy all-at-once rồi suy nguyên nhân từ một lần p99 tăng.

## 25. Bài toán số hoàn chỉnh: Redis từ 5 triệu lên 11,26 triệu keys

Một công ty dự kiến tăng trưởng cache product:

```text
Current resident entries, all primary shards:  5.000.000
Monthly growth of resident keys:                7%
Expected keys in 12 months:                    ~11.260.000

Current mean value bytes:                       1.536
12-month projected mean value bytes:            2.458
Mean key bytes:                                 64
Assumed Redis entry overhead (planning only):   200

Redis primary shards:                            3
One replica per primary shard:                   yes
Illustrative memory-envelope factor:            1.25
Illustrative v3/v4 migration overlap:            +25%
```

### 25.1. Hiện tại

Bytes trên một key:

```text
1536 + 64 + 200 = 1.800 bytes/key
```

Tổng dataset trên các primary:

\[
M_{\text{now,primary}} =
5.000.000\times1.800
=9.000.000.000\text{ bytes}
\]

Tức khoảng **8,38 GiB**. Một replica trên mỗi primary làm tổng dataset (primary + replicas) khoảng **16,76 GiB**. Nếu dùng planning envelope factor 1,25 cho RSS/allocations, ước lượng tổng **20,95 GiB**.

### 25.2. Sau 12 tháng

Nếu mean value size tăng lên khoảng 2.458 bytes:

```text
Projected bytes/key = 2458 + 64 + 200 = 2.722
Projected primary dataset bytes =
    11.260.000 × 2.722 = 30.649.720.000 bytes
≈ 28.54 GiB primary dataset
```

Với một replica mỗi primary:

```text
Across primaries + replicas ≈ 57.09 GiB dataset
Memory-envelope factor ×1.25 ≈ 71.36 GiB
With an additional +25% migration overlap ≈ 89.20 GiB
```

**Đây là tính toán giả định**, không phải dự báo Redis thực đã đo. Envelope factor và overlap phải được xây từ quá trình thử, tránh nhân cả hai nếu cùng mô tả một loại overhead đã được tính; trong ví dụ này, chúng được định nghĩa là **hai nguồn tăng độc lập**: allocator/process envelope và schema migration copies.

### 25.3. Mỗi node cần bao nhiêu?

Với 3 primary + 3 replica và **giả định phân bố bytes đều**:

```text
89.20 GiB / 6 nodes ≈ 14.87 GiB per node
```

Đó là tổng envelope sơ bộ mỗi node trong giai đoạn migration, **không phải trực tiếp `maxmemory` hợp lệ hoặc RAM máy tối thiểu**. Phải giữ OS, RDB/AOF COW, replication sync, client buffers, failure/repair và peaks khác, và so với placement strategy thực. Chọn node physical RAM dựa trên per-node measurements và HA constraints, không chia đều một tổng nếu keys/traffic lệch.

### 25.4. Tăng trưởng traffic cũng quan trọng

Giả sử 12 tháng nữa:

```text
Cacheable read requests/s at peak: 8.000
Effective source avoidance:       92%
Direct source requests/s:         120
Reserved headroom:               120
```

Potential misses:

\[
8.000(1-0{,}92)=640/s
\]

Nếu mỗi miss cần một source read và không gộp/batching:

```text
Expected origin demand including direct = 640 + 120 = 760/s
Sustainable origin capacity needed with reserve = 760 + 120 = 880/s
```

Nhưng khi Redis bị mất và effective hit giảm còn 50%:

```text
8.000 × (1 - 0.50) = 4.000 potential miss reads/s
```

Do đó thiết kế cần source protection/degraded policy, **không thể chỉ mua Redis RAM rồi mặc định origin an toàn**.

### 25.5. Thực hiện quyết định

Kế hoạch có thể là:

1. **Đo baseline**: sample memory per entry, real sizes, growth, hotset/bytes distribution.
2. **Chặn growth lỗi**: canonicalize keys, tránh query keys không reuse, tách cache regions.
3. **Đặt threshold/lead time**: khi forecast vượt safe ceiling trong thời gian provisioning+buffer thì khởi động scale.
4. **Thử memory pressure** trên representative data và Redis topology; xác nhận 1,25 envelope factor.
5. **Thử 3→5 shards** có replicas trong staging, đo resharding traffic và application p99.
6. **Dự trù schema migration overlap**; không triển khai dual namespace mà không biết peak.
7. **Test failure case**: mất một primary/node, replica lag, Caffeine cold pods, DB source gate.
8. **Giới hạn warm/retry** và có rollback không xóa toàn cache.
9. **Theo dõi actual vs forecast** hàng tuần, điều chỉnh khi payload schema hoặc tenant mix thay đổi.

### 25.6. Phải chọn đúng điểm tối ưu

Nếu high-value hot set chỉ 150.000 keys và phần còn lại rất ít reuse, tăng RAM đủ cho 11 triệu keys **có thể không phải lựa chọn chi phí/hiệu quả tốt nhất**. Admission/TTL/working set policy có thể giảm resident dataset mà không làm source QPS tăng nhiều. Chỉ có measurement và A/B test mới xác nhận.

## 26. Một hàm capacity estimator có thể kiểm thử

Không nên giấu công thức ở một spreadsheet không được kiểm chứng. Có thể đưa mô hình tính toán vào code hoặc test để người khác nhận biết assumptions.

### 26.1. Java record các giả định

```java
package example.capacity;

public record CapacityInputs(
    long residentKeys,
    long meanValueBytes,
    long meanKeyBytes,
    long overheadBytesPerKey,
    int numberOfCopies,
    double processEnvelopeFactor,
    double migrationOverlapFraction
) {
    public CapacityInputs {
        if (residentKeys < 0 || meanValueBytes < 0
                || meanKeyBytes < 0 || overheadBytesPerKey < 0
                || numberOfCopies < 1
                || !Double.isFinite(processEnvelopeFactor)
                || processEnvelopeFactor < 1.0
                || !Double.isFinite(migrationOverlapFraction)
                || migrationOverlapFraction < 0.0) {
            throw new IllegalArgumentException("invalid capacity inputs");
        }
    }
}
```

### 26.2. Estimator theo bytes/GiB

```java
package example.capacity;

public final class CapacityEstimator {
    private static final double BYTES_PER_GIB = 1024.0 * 1024 * 1024;

    private CapacityEstimator() {}

    public static double estimatedClusterBytes(CapacityInputs in) {
        double bytesPerKey =
            (double) in.meanValueBytes()
            + in.meanKeyBytes()
            + in.overheadBytesPerKey();

        double estimate = (double) in.residentKeys()
            * bytesPerKey
            * in.numberOfCopies()
            * in.processEnvelopeFactor()
            * (1.0 + in.migrationOverlapFraction());

        if (!Double.isFinite(estimate)) {
            throw new IllegalArgumentException("capacity estimate overflow");
        }
        return estimate;
    }

    public static double estimatedClusterGiB(CapacityInputs in) {
        return estimatedClusterBytes(in) / BYTES_PER_GIB;
    }

    public static double projectedResidentKeys(
            long now, double monthlyGrowth, int months) {
        if (now < 0 || months < 0
                || !Double.isFinite(monthlyGrowth)
                || monthlyGrowth <= -1.0) {
            throw new IllegalArgumentException("invalid growth inputs");
        }
        double result = now * Math.pow(1.0 + monthlyGrowth, months);
        if (!Double.isFinite(result)) {
            throw new IllegalArgumentException("forecast overflow");
        }
        return result;
    }
}
```

Mô hình dùng `double` và **ước lượng** thay vì kế toán memory chính xác từng byte. Với integer rất lớn hoặc tính billing, phải chọn cách tính/rounding/precision phù hợp; không lấy kết quả đến nhiều chữ số thập phân làm sự thật.

### 26.3. JUnit kiểm tra phép tính và assumptions

```java
package example.capacity;

import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class CapacityEstimatorTest {
    @Test
    void estimatesTodayClusterEnvelope() {
        var inputs = new CapacityInputs(
            5_000_000L, 1536L, 64L, 200L,
            2, 1.25, 0.0
        );

        // 5M * 1800 bytes * 2 copies * 1.25
        assertEquals(22_500_000_000.0,
            CapacityEstimator.estimatedClusterBytes(inputs),
            1.0);
    }

    @Test
    void estimatesMigrationPeakAsSeparateFactor() {
        var inputs = new CapacityInputs(
            11_260_000L, 2458L, 64L, 200L,
            2, 1.25, 0.25
        );

        assertEquals(89.2,
            CapacityEstimator.estimatedClusterGiB(inputs),
            0.2);
    }

    @Test
    void projectsKeyGrowthWithMonthCount() {
        double result = CapacityEstimator.projectedResidentKeys(
            5_000_000L, 0.07, 12);
        assertEquals(11_260_000.0, result, 20_000.0);
    }

    @Test
    void rejectsInvalidFactor() {
        assertThrows(IllegalArgumentException.class,
            () -> new CapacityInputs(
                1, 1, 1, 1, 2, Double.NaN, 0));
    }
}
```

**Không chạy tests ở bước viết tài liệu này.** Code là ví dụ học tập cần được compile/test trên Java/JUnit versions của project; STEP 4 chỉ ghi nội dung, không thay Build/QA pipeline.

### 26.4. Điều gì estimator không biết?

- Distribution p99/huge keys và per-shard imbalance.
- Redis allocator/COW/replication buffers theo workload.
- Actual maxmemory semantics/persistence.
- Network/commands/s và hot key contention.
- Caffeine JVM allocations/GC và rolling pods.
- Source fallback capacity và hard freshness policies.

Hãy gắn estimator với **measurement và scenario testing**, không dùng một con số GiB duy nhất làm quyết định cuối.

## 27. Plan vận hành theo từng giai đoạn tăng trưởng

### 27.1. Giai đoạn Green: còn nhiều headroom

Nhóm vận hành:

- Xây baseline và historical growth.
- Chuẩn hóa key/serialization/TTL.
- Bật metrics bounded và xác nhận dashboards.
- Test capacity và source budget định kỳ.
- Tạo forecast 3/6/12 tháng và lead times.

Không đợi sự cố rồi mới hỏi một Redis value thường tốn bao nhiêu bytes.

### 27.2. Giai đoạn Watch: forecast gần safe envelope

- Kiểm tra tenant/content/schema driver.
- Đo size p95/p99 và mean resident bytes mới nhất.
- Chạy A/B admission/TTL hoặc projection optimization.
- Dự trù memory/shards và failover.
- Sắp lịch resharding/migration canary.

**Ngưỡng Watch dựa vào thời gian để thực hiện hành động**, không đơn giản 70% RAM chung.

### 27.3. Giai đoạn Critical: eviction/source QPS và p99 đã bị ảnh hưởng

- Giảm background warm/refresh load.
- Bật source bulkhead/throttling theo API contract.
- Tạm ngừng phát sinh vô hạn low-reuse keys nếu có feature flag.
- Scale/reshard theo kế hoạch đã thử.
- Giữ data freshness và authorization checks.
- Ghi incident timeline và hiệu quả từng thay đổi.

Đừng bấm `FLUSHALL` hay nới hard TTL để “mua thời gian” nếu điều đó gây correctness breach hoặc stampede.

### 27.4. Giai đoạn Recovery: capacity đã mở rộng

- Kiểm tra keys/bytes distribution mới per shard.
- Confirm Redis p99, evictions và source calls giảm ổn định.
- Chạy qua TTL rotation và một traffic peak đại diện.
- Xác minh replica lag/persistence/failover budget.
- Cập nhật cost model, dashboards và forecast assumptions.

Mọi thay đổi capacity phải có **ngưỡng hoàn thành (exit criteria)**, không chỉ “deploy đã xong”.

## 28. Runbook 15 bước khi cache tăng trưởng vượt dự báo

**Bước 1 — Xác nhận triệu chứng.** Memory/RSS/evictions tăng, Redis p99 tăng, DB source calls tăng hay chỉ metric nhảy? Kiểm tra API SLO để biết người dùng có bị ảnh hưởng.

**Bước 2 — Khoanh vùng cache region và shard.** So dùng memory/traffic per shard/node, cache regions và tenant cohorts; tránh kết luận toàn cluster đầy khi chỉ một hot shard nghẽn.

**Bước 3 — Xác nhận baseline và recent changes.** Có release serializer, schema v4, TTL dài hơn, new query params, onboarding tenant hay traffic campaign mới không?

**Bước 4 — Phân loại growth.** Tăng `resident keys`, `mean bytes/key`, `bytes/request`, replication copies, allocator RSS hay COW/persistence peak? Mỗi loại cần xử lý khác.

**Bước 5 — Kiểm tra nguồn dữ liệu.** Source sustainable reads/s, pool wait, p99, direct load và burst reserve. Nếu cache đang evict nhiều, origin có thể sớm quá tải.

**Bước 6 — Bảo vệ correctness/security.** Không tắt tenant isolation hoặc authorization; không nới hard TTL của sensitive data. Kiểm tra sourceVersion/invalidations nếu có stale complaints.

**Bước 7 — Chặn amplification.** Pause/reduce warm/refresh, kiểm tra retries, source bulkhead và cache stampede. Đảm bảo background quota áp cho toàn cluster.

**Bước 8 — Kiểm tra key cardinality bất thường.** Query params không chuẩn hóa, key schema chứa timestamp/random, dynamic cache regions hoặc namespace v3/v4 cùng tồn tại.

**Bước 9 — Lấy mẫu big keys và value sizes.** Có quyền, giới hạn frequency/concurrency, tránh full `KEYS *` hoặc quét toàn Redis liên tục. Đo serialized bytes và actual memory.

**Bước 10 — Chọn giảm tải an toàn.** Admission/TTL cho low-reuse data, projection nhỏ, max entry bytes hoặc tách noisy tenant; dự báo tác động source load và data freshness.

**Bước 11 — Nếu cần, mở rộng.** Scale up node RAM/CPU, scale out shards hoặc tách Redis workload theo blast radius; lập kế hoạch reshard/failover và replicas.

**Bước 12 — Triển khai canary có guard.** Theo dõi memory/per shard, Redis p99, source QPS, API p99, replica lag, errors; có kill switch và stop conditions.

**Bước 13 — Kiểm tra đỉnh temporary memory.** Schema dual namespace, persistence fork/COW, full sync và rolling pods có thể tạo peak sau khi canary tưởng đã ổn.

**Bước 14 — Xác nhận hiệu quả qua TTL/traffic.** Evictions giảm? Origin calls và API p99 tốt hơn? Memory vẫn có failover headroom? Cache có trả đúng dữ liệu không?

**Bước 15 — Cập nhật forecast và hậu kiểm.** Điều chỉnh bytes/key, growth, lead times, budget, ownership, alerts và test cases. Không giữ nguyên model đã dự báo sai.

### 28.1. Khi không thể thêm capacity ngay

Trong khoảng chờ provisioning:

- Dừng low-priority background preload/refresh.
- Giảm admission vào low-value/large-tail caches nếu source headroom cho phép.
- Throttle endpoints gây traffic không kiểm soát hoặc áp quotas theo business policy.
- Shed load/controlled errors để bảo vệ DB nếu cache misses vượt capacity.
- Tận dụng Caffeine hot data còn hợp lệ theo TTL/hard freshness.
- Không xóa toàn bộ Redis keys hoặc refresh mọi keys cùng lúc.

**Chọn hành động từ traffic và correctness thực**, không mặc định tắt cache read luôn tốt; nó có thể đẩy toàn tải xuống DB.

### 28.2. Nếu RSS vượt quá `used_memory`

Xem:

- Allocator fragmentation/retention.
- RDB/AOF/COW peak.
- Replication backlog/output buffers.
- Client/network buffers.
- OS/kernel memory và process limits.

Không kết luận “memory leak” chỉ vì RSS không giảm ngay sau evictions. Nhưng cũng không bỏ qua persistent RSS growth; cần profiler, Redis memory reports và long-soak validation.

### 28.3. Nếu hot shard 100% CPU nhưng các shards khác rảnh

- Phân tích command distribution, big keys, hash tags và key popularity.
- Kiểm tra data model có gom mọi hot tenant keys cùng slot không.
- Bảo vệ clients bằng deadlines/backpressure.
- Cân nhắc split key/model hoặc reshard nếu không phá atomic operations/consistency.

**Thêm shard mà không phân phối lại hot keys/slots** có thể không cải thiện vấn đề.

### 28.4. Nếu sau rollout data schema memory tăng vọt

- Kiểm tra v3/v4 namespace overlap.
- So value byte distribution/JSON fields giữa schemas.
- Xem Caffeine L1 copies và app GC.
- Xác minh v3 TTL và clean-up timeline.
- Rollback bằng namespace/config tương thích, không `FLUSHALL` shared Redis.

### 28.5. Khi nào kích hoạt security incident?

Nếu big keys/keyspace growth bắt nguồn từ tài khoản Redis bị lộ, tenant cross-access, payload poisoning hoặc data exfiltration, phải xử lý theo security incident process ngoài capacity runbook. Không coi mọi tăng memory là tấn công; cần bằng chứng, logs/audit và khoanh vùng đúng.

## 29. Checklist capacity planning trước production và trước growth event

### 29.1. Dữ liệu và workload

- [ ] Đã thống kê possible/unique/resident/hot keys theo cửa sổ?
- [ ] Đã xác định serializer, key schema, tenant/locale/version scope?
- [ ] Đã đo mean/p50/p90/p99/p99,9 key/value bytes, không chỉ một sample?
- [ ] Đã giữ popularity–size–tenant correlation trong benchmark?
- [ ] Đã biết % keys one-hit và admission policy?
- [ ] Đã tính growth do query params/schema migration?
- [ ] Đã định nghĩa TTL, invalidation, negative caching và hard freshness?
- [ ] Đã có forecasts 3/6/12 tháng, optimistic/base/stress?

### 29.2. Redis

- [ ] Đã đo per-shard accounted memory/RSS/maxmemory thật?
- [ ] Đã phân biệt primary dataset và replica copies?
- [ ] Đã dự trù allocator/fragmentation, persistence COW và buffers?
- [ ] Đã tính headroom khi mất node/AZ và full resync?
- [ ] Đã đo Redis p99/commands/network/replica lag, không chỉ RAM?
- [ ] Đã kiểm tra hot shards, big keys và Redis Cluster hash tags?
- [ ] Đã xác minh maxmemory eviction/TTL semantics với version thật?
- [ ] Đã có resharding/scale-out canary và rollback plan?
- [ ] Đã hạn chế Redis ACL, key namespace và credentials?

### 29.3. Caffeine và JVM

- [ ] Đã giới hạn cache regions bằng tập cố định?
- [ ] Đã chọn maximumSize/maximumWeight phù hợp mục tiêu?
- [ ] Đã đo real retained object footprint và container RSS?
- [ ] Đã bật stats phù hợp, theo dõi hit/eviction/GC?
- [ ] Đã test hot set shift, churn và long soak?
- [ ] Đã tính cold L1 × replica count khi autoscale/rollout?
- [ ] Đã kiểm chứng cross-node invalidation/freshness policy?

### 29.4. Nguồn và reliability

- [ ] Đã đo sustainable origin calls/s, DB pool wait và query p99?
- [ ] Đã tính direct reads, retries, refresh/warm và reserve?
- [ ] Đã có global source bulkhead/rate budget và bounded queue?
- [ ] Đã test Redis outage và multi-JVM cold start?
- [ ] Đã test TTL wave, versioned stale-fill race và replica lag?
- [ ] Đã định nghĩa fail-open/stale/fail-closed theo data class?
- [ ] Đã có kill switches và staged recovery?

### 29.5. Vận hành và quan sát

- [ ] Đã có dashboard/alert per region/shard và source impact?
- [ ] Đã chặn per-key/user/tenant high-cardinality metric labels?
- [ ] Đã có threshold dựa trên forecast time-to-ceiling và lead time?
- [ ] Đã dự trù dual namespaces, persistence và rollout temporary peaks?
- [ ] Đã ghi runbook, owners, canary, stop và rollback conditions?
- [ ] Đã có test report tái lập gồm workload seed/fixture/environment?
- [ ] Đã có lịch cập nhật forecast sau release/schema/onboarding?

Một checklist toàn dấu tick vẫn **không thay representative load tests**. Các kích thước, node specs, TTL và thresholds trong ví dụ cần được thay bằng kết quả đo của hệ thật.

## 30. Bài thực hành: thiết kế kế hoạch 12 tháng cho một SaaS catalog

### 30.1. Đề bài

Một ứng dụng có:

```text
Spring Boot: 12 JVMs, peak autoscale to 24
Caffeine L1: maximumSize=20k productViews per JVM
Redis L2: 3 primaries, 1 replica per primary
PostgreSQL source: sustainable 1.200 reads/s

Resident Redis keys now: 5.000.000
Monthly key growth: 7%
Current value mean: 1536 bytes
Mean key bytes: 64
Overhead assumption: 200 bytes/key
Value mean 12m: 2458 bytes

Current cacheable traffic: 4.000 reads/s
Projected peak traffic 12m: 8.000 reads/s
Effective source avoidance target: 92%
Expected schema v3→v4 migration with overlap
```

Các số liệu này là **một bài toán giả định**, không phải cấu hình production được đề xuất.

### 30.2. Nhiệm vụ

1. Liệt kê các cache regions, key schemas, TTL, tenant/data class scope.
2. Tính forecast `K_3`, `K_6`, `K_12`, ghi rõ model và sai số.
3. Tính primary dataset memory hiện tại và 12 tháng theo bytes→GiB.
4. Tính replicas, allocator envelope, migration overlap độc lập và per-node estimate.
5. Chỉ ra **không thể** đặt Redis `maxmemory` chỉ bằng aggregate bytes/6.
6. Đề xuất per-shard headroom, OS/persistence/failover budget với giả định minh bạch.
7. Dự báo origin loads ở peak với 92% hit và khi hit giảm về 50%.
8. Xây 3 kịch bản optimistic/base/stress, kể cả payload growth/traffic skew.
9. Đo request-weighted bytes/hit và network bandwidth ở peak.
10. Test Caffeine heap/GC ở 12→24 JVMs cùng cold L1.
11. Xây canary resharding/scale-up plan có metrics/stop conditions.
12. Đề xuất admission cho search low-reuse và large DTOs.
13. Giữ hard freshness cho price/permissions và source version guard.
14. Xây source warm quota **toàn cluster**, không theo mỗi pod.
15. Viết dashboard bounded labels và alert forecast-to-ceiling.
16. Chạy workload synthetic với hot set, long tail, sizes và write churn thực tế hơn.
17. Test Redis failover, TTL wave, long soak và v3/v4 dual namespace peak.
18. Đưa ra quyết định có bằng chứng: optimize, scale up, scale out hoặc isolate workload.

### 30.3. Mẫu bản đề xuất vận hành

```text
Decision record: Cache capacity DATA_CACHING / 12 months

Observed baseline:
  resident keys:
  bytes/entry mean and p99:
  Redis used_memory/RSS and per-shard max:
  Caffeine entries/heap/GC per pod:
  API p99, Redis p99, origin calls/s:

Growth assumptions:
  key monthly growth + confidence:
  value-size growth by schema:
  tenant/cohort growth:
  burst and hot-shard skew:
  migration overlap:

Scenarios:
  conservative:
  base:
  stress:
  per-node safe RAM and headroom:
  time to capacity ceiling:

Choices:
  reduce low-reuse cache entries:
  optimize DTO/value size:
  alter TTL within freshness contract:
  scale memory or shards:
  isolate tenant/region:

Availability/correctness:
  one-node failure:
  Redis L2 outage + cold L1:
  max origin calls/s:
  source load gate:
  stale/version/permission guarantees:

Execution:
  canary:
  owner:
  trigger:
  stop criteria:
  rollback:
  verification through TTL cycle:
```

### 30.4. Điều kiện nghiệm thu

| Tiêu chí | PASS khi |
| --- | --- |
| Đơn vị | Không trộn GB/GiB, bytes/entries/RSS |
| Forecast | Có 3/6/12m và scenarios/lead time |
| Data sizes | Mean và high percentiles từ sample hợp lệ |
| Resident working set | Đo hot set và low-reuse tail |
| Redis | Dataset/replicas/fragmentation/per-shard budget rõ |
| Caffeine | Weight/size và JVM heap/RSS không bị đánh đồng |
| Traffic | Có throughput/bandwidth/concurrency plan |
| Source | Miss storm không vượt sustainable budget không kiểm soát |
| Failover | Phục hồi/replica lag/cold L1 được thử nghiệm |
| TTL | Không vi phạm hard freshness |
| Security | Tenant/authz không bị bỏ để giảm cache size |
| Scaling | Có canary/reshard/rollback, không `FLUSHALL` shared |
| Observability | Metrics labels bounded, alert theo source impact |
| Verification | Load/soak/chaos tests qua nhiều TTL cycles |

### 30.5. Một phản biện quan trọng

Người học có thể kết luận “chỉ cần mua thêm 80 GiB Redis”. Hãy phản biện bằng câu hỏi:

> Trong 11,26 triệu resident keys, có bao nhiêu keys **thực sự được đọc lại trước khi hết TTL** và tỷ lệ source reads tránh được khi tăng dung lượng là bao nhiêu?

Nếu chỉ có một phần nhỏ keys có reuse, có thể tăng capacity ít hơn kết hợp admission/size optimization. Nhưng nếu hot working set thật lớn, nguồn đắt và failure headroom yêu cầu cao, scale memory/shards là cần thiết. **Quyết định phải dựa trên hiệu quả cache và SLO**, không chỉ con số key count.

## 31. Những sai lầm vận hành thường gặp

**Sai lầm 1: “Redis còn 30% RAM trống là chắc mọi thứ an toàn.”** Hot shard CPU/network, client pool, replica lag hoặc source budget có thể đã bão hòa.

**Sai lầm 2: “used_memory bằng Redis process RSS.”** Allocator/fragmentation, COW và các buffers khiến hai đại lượng khác nhau.

**Sai lầm 3: “maxmemory bằng RAM node là hợp lý.”** OS, RSS overhead, replication/persistence và peak buffers cần headroom.

**Sai lầm 4: “Mỗi key Redis luôn có overhead 200 bytes.”** Overhead phụ thuộc version, encoding, key/value lengths, data type và allocator; phải đo.

**Sai lầm 5: “Redis value bytes là toàn bộ memory per key.”** Còn key bytes, Redis objects, TTL/allocator và các overhead khác.

**Sai lầm 6: “Một replica nghĩa dataset trên primary giảm một nửa.”** Replica là bản sao, không phải shard; tăng tổng memory.

**Sai lầm 7: “Cluster có sáu nodes nghĩa mỗi node giữ 1/6 keys/traffic đều nhau.”** Shard placement, bytes skew và hash tags có thể làm phân bố lệch.

**Sai lầm 8: “Thêm primary shard tự chia được một key 10 MiB.”** Một Redis key nằm trên một shard; cần xem data modeling.

**Sai lầm 9: “Hash tag theo tenant luôn cải thiện multi-tenancy.”** Có thể gom toàn bộ hot tenant vào một slot và tạo hotspot.

**Sai lầm 10: “Thêm shards chắc giải quyết hot key duy nhất.”** Chưa chắc nếu mọi traffic vẫn vào một key/slot.

**Sai lầm 11: “Nhìn tổng RAM cluster là đủ.”** Một shard có thể đầy trước các shards khác, gây eviction/per-shard latency.

**Sai lầm 12: “Giảm key length bằng cách bỏ tenant khỏi key.”** Có thể gây cross-tenant data leakage; scope đúng quan trọng hơn vài bytes.

**Sai lầm 13: “Cache logical keyspace có 50 triệu nên phải lưu đủ 50 triệu.”** Resident/hot working set và reuse quyết định hiệu quả.

**Sai lầm 14: “Cứ SET mọi long-tail query vào Redis.”** Churn/low-reuse keys có thể làm eviction hot entries và tốn RAM.

**Sai lầm 15: “Cache hit 99% chứng minh dung lượng tối ưu.”** Có thể source còn vấn đề, payload lớn, data stale hoặc waste memory.

**Sai lầm 16: “Dùng p50 payload nhân số keys để dự toán toàn bộ RAM.”** Tail/mean retained bytes và key/allocator overhead quan trọng.

**Sai lầm 17: “Dùng p99 payload nhân toàn bộ keys luôn là đúng.”** Đó có thể là upper scenario quá cao, không phải mean dataset; dùng distributions.

**Sai lầm 18: “Mean bytes/key giống mean bytes/request.”** Popularity–size correlation có thể làm network bandwidth rất khác.

**Sai lầm 19: “Caffeine maximumSize=20k là giới hạn 20 MiB.”** Nó giới hạn entry count theo policy, không giới hạn bytes.

**Sai lầm 20: “Caffeine maximumWeight là hard JVM heap cap.”** Weight là estimate, không tính tất cả object/native/GC memory.

**Sai lầm 21: “Lưu immutable DTO không cần memory profiling.”** Objects/strings/refs vẫn có overhead, cache replicas nhân theo pods.

**Sai lầm 22: “Scale 12→24 JVMs chỉ tăng khả năng phục vụ.”** Cũng có thể nhân Caffeine copies và làm Redis/source nhận cold misses.

**Sai lầm 23: “Một Redis read thành công nghĩa data hợp lệ.”** Serializer/schema/tenant/version/authorization có thể sai.

**Sai lầm 24: “TTL dài luôn là cách giảm memory pressure.”** TTL dài có thể **tăng** resident keys/bytes và kéo dài stale window.

**Sai lầm 25: “TTL ngắn luôn tốt vì cache nhẹ.”** Misses/DB load tăng có thể gây source overload.

**Sai lầm 26: “expireAfterAccess bảo đảm hard age.”** Hot entries có thể tồn tại lâu nhờ accesses; cần hard freshness policy riêng.

**Sai lầm 27: “Redis key đã hết TTL thì bộ nhớ chắc đã thu hồi ngay đúng mili-giây.”** Expiration cleanup có semantics riêng và có thể lazy/active.

**Sai lầm 28: “Eviction rate tăng là tốt vì giải phóng RAM.”** Có thể báo cache thrashing, source misses và p99 tăng.

**Sai lầm 29: “Khi cache full, FLUSHALL rồi warm lại là giải pháp.”** Có thể xóa state/cache vùng khác và tạo stampede, outage.

**Sai lầm 30: “Đo Redis memory qua `KEYS *` liên tục là an toàn.”** Full keyspace operations có thể gây tải; dùng bounded sampling/SCAN phù hợp.

**Sai lầm 31: “Nhân primary memory 2 lần là đủ cho mọi failover.”** Còn per-node placement, COW, resync, network, CPU và temporary peaks.

**Sai lầm 32: “Có replica là chắc failover không làm tăng source QPS.”** Client retries, lost/inconsistent keys, cold L1 và lag vẫn có thể tăng misses.

**Sai lầm 33: “Full sync 10 GiB/100 MiB/s chính xác mất 102 giây.”** Đó là lower bound không tính IO/contention/protocol/change rate.

**Sai lầm 34: “RDB/AOF snapshot không cần memory overhead.”** Fork/COW và buffers có thể gây peak RSS.

**Sai lầm 35: “Đổi schema v3→v4 dùng cùng prefix thì rollback đơn giản.”** Mixed readers có thể decode sai; versioned namespace/compatibility plan cần được kiểm chứng.

**Sai lầm 36: “v3 keys hết dùng sẽ tự mất ngay khi v4 triển khai.”** Old TTL/retention và active old writers có thể giữ cả hai copies.

**Sai lầm 37: “Redis read replicas luôn nhất quán tức thì như primary.”** Replica lag/failover ảnh hưởng freshness.

**Sai lầm 38: “Mua thêm RAM giúp Redis network/CPU hotspot.”** Có thể không; cần xác định bottleneck đúng.

**Sai lầm 39: “Tăng DB connections là cách chống miss storm.”** Có thể làm DB bão hòa nặng hơn; dùng global bulkhead/admission.

**Sai lầm 40: “Single-flight một key ngăn tất cả cold-key bursts.”** Distinct keys vẫn tạo nhiều source loads, cần cluster budget.

**Sai lầm 41: “Mỗi pod warm 100/s nên toàn cluster 100/s.”** 24 pods có thể tạo 2.400/s; budget phải global.

**Sai lầm 42: “Một tỷ lệ hit 95% là đủ bất kể traffic.”** 6.000 RPS→300 potential misses/s; 20.000 RPS→1.000 misses/s.

**Sai lầm 43: “Source requests bằng số cache misses.”** Batching/coalescing, fan-out, retries, refresh và direct reads làm khác nhau.

**Sai lầm 44: “Không cần test Redis outage vì cache là best-effort.”** Hệ nguồn có thể không chịu toàn tải; cần graceful degradation.

**Sai lầm 45: “Khi Redis lỗi, dùng stale ALLOW để giữ availability.”** Có thể cấp quyền trái policy sau revoke, vi phạm security.

**Sai lầm 46: “Growth luôn cùng một tỷ lệ trong 12 tháng.”** Business events, schema changes, TTL và tenant cohorts làm trend thay đổi.

**Sai lầm 47: “Forecast 12 tháng không cần phân vùng per shard.”** Một shard có thể đến ngưỡng trước cluster aggregate.

**Sai lầm 48: “Chỉ cần forecast số keys.”** Mean size, key bytes, replicas, traffic, write volume và recovery capacity cũng tăng.

**Sai lầm 49: “Ngưỡng mở rộng là khi đạt 90% RAM.”** Lead time, persistence/failover headroom và SLO quyết định trigger; có thể phải hành động sớm.

**Sai lầm 50: “Chi phí RAM là chi phí duy nhất của cache.”** CPU, network, replication, snapshot, GC, engineer operations và source impact đều có giá.

**Sai lầm 51: “Top-K dashboard có thể dùng raw key metric labels mà không tốn storage.”** Per-key metrics vẫn được tạo/ingest trước khi topk; tăng high cardinality.

**Sai lầm 52: “Hash tenant IDs trong metric tags giảm cardinality.”** Hash một-một vẫn tạo nhiều series và có thể cho phép liên kết identifiers.

**Sai lầm 53: “Test chỉ 1.000 hot 1-KiB keys đại diện mọi growth.”** Long tail, size skew, eviction và multi-JVM cold start bị che.

**Sai lầm 54: “Đạt target RPS vì đã cấu hình generator target.”** Có thể có dropped iterations/client bottleneck; đo achieved rate.

**Sai lầm 55: “So các cấu hình khi dataset/warm state khác nhau là công bằng.”** A/B bị confounded, không chứng minh tối ưu.

**Sai lầm 56: “One-node failure vẫn ổn nếu tổng RAM còn dư.”** Placement, failover, write/recovery traffic và hot shards phải được kiểm chứng.

**Sai lầm 57: “Có Caffeine là Redis L2 tự có và invalidation toàn JVM tự đồng bộ.”** Spring Cache không mặc định xây multi-tier/coherent cache.

**Sai lầm 58: “Giảm cache footprint bằng cách bỏ validation/authorization.”** Tiết kiệm RAM không được đánh đổi cross-tenant leakage hoặc stale permission.

**Sai lầm 59: “Không thấy memory tăng là không có growth.”** TTL thay đổi/admission có thể giữ resident ổn định nhưng source/traffic/network đang tăng.

**Sai lầm 60: “Mở rộng Redis xong là hoàn tất.”** Phải verify theo TTL cycles, failover, source loads, API SLO, và cập nhật forecast/alerts.

## 32. Câu hỏi tự kiểm tra

**Câu 1.** Vì sao logical possible keyspace không bằng số resident keys cần chứa trong Redis?

*Đáp án gợi ý:* Nhiều combinations không được truy cập/không được cache; TTL/admission/eviction chỉ giữ một phần, hot working set thường nhỏ hơn.

**Câu 2.** Phân biệt `K_possible`, `K_unique(T)` và `K_resident(t)`.

*Đáp án gợi ý:* Possible là mọi combinations; unique(T) là keys truy cập trong cửa sổ; resident(t) là keys còn trong cache ở thời điểm cụ thể.

**Câu 3.** Key chứa tenant/locale/currency làm memory tăng, có nên bỏ chúng không?

*Đáp án gợi ý:* Không nếu chúng phân biệt data correctness/security. Tối ưu admission, projection, TTL và canonicalization thay vì gây key collision.

**Câu 4.** Tại sao p50 serialized value không đủ ước lượng memory Redis?

*Đáp án gợi ý:* Resident mean và size tail có thể lớn hơn; còn key bytes, metadata, allocator và replicas.

**Câu 5.** Có 12 triệu keys, mean key 64 bytes, value 1.536 bytes, overhead giả định 200 bytes/key. Primary dataset khoảng bao nhiêu?

*Đáp án gợi ý:* 12.000.000×1.800=21,6 tỷ bytes ≈20,12 GiB. Overhead chỉ là assumption cần đo.

**Câu 6.** Một replica cho mỗi primary làm tổng cluster memory thay đổi thế nào?

*Đáp án gợi ý:* Có thêm bản sao dataset theo mỗi shard; tổng stored dataset gần gấp đôi (trước overhead/lag/persistence), không giảm memory primary.

**Câu 7.** Vì sao `used_memory` không bằng `RSS` của Redis process?

*Đáp án gợi ý:* Allocator fragmentation/retention, buffers, persistence/COW và bộ nhớ native tạo khác biệt theo thời điểm/cấu hình.

**Câu 8.** Có nên đặt Redis `maxmemory` bằng RAM vật lý của máy không?

*Đáp án gợi ý:* Không; cần headroom cho OS, non-evictable buffers, RSS, persistence, failover và peak.

**Câu 9.** `MEMORY USAGE key` có thể dùng thế nào để sizing mà không làm Redis nghẽn?

*Đáp án gợi ý:* Sample bounded representative keys và types/TTL, test trong môi trường cho phép, không scan toàn keyspace liên tục.

**Câu 10.** Redis Cluster có 5 primary shards, mọi hot keys nằm cùng hash slot. Thêm primary có chắc sửa hotspot không?

*Đáp án gợi ý:* Không; cần phân phối lại hot slot/model và đánh giá multi-key atomicity, traffic/bytes, resharding impact.

**Câu 11.** Caffeine `maximumSize(20_000)` giới hạn đại lượng nào?

*Đáp án gợi ý:* Number of entries theo eviction policy (ước lượng), không hard cap bytes heap/RSS.

**Câu 12.** `maximumWeight` có phải giới hạn chính xác JVM heap memory?

*Đáp án gợi ý:* Không; phụ thuộc weigher estimate và thời điểm tính weight, không bao gồm tất cả object/native/GC memory.

**Câu 13.** Khi số JVM tăng từ 12 lên 24, điều gì xảy ra với Caffeine L1?

*Đáp án gợi ý:* Có thêm local copies/hot-set memory phân tán, cold misses ban đầu, tăng Redis/source load và connections nếu không kiểm soát.

**Câu 14.** Với 15.000 Redis hits/s và 12 KiB/hit, payload bandwidth khoảng bao nhiêu?

*Đáp án gợi ý:* 175,8 MiB/s ≈1,475 Gbit/s payload only; cần cộng protocol/TLS/replication/writes.

**Câu 15.** Little's Law với 20.000 Redis operations/s và mean latency 3ms cho in-flight trung bình nào?

*Đáp án gợi ý:* Khoảng 60 operations, nếu steady state. Không phải số Redis physical connections bắt buộc.

**Câu 16.** Nếu Redis average latency tăng 3ms→30ms ở arrival rate không đổi, concurrency trung bình ra sao?

*Đáp án gợi ý:* Từ 60 lên khoảng 600 in-flight operations (trong giả định steady state), cho thấy queue/bulkhead pressure.

**Câu 17.** Cacheable reads=6.000/s, effective hit=95%. Có bao nhiêu potential misses/s?

*Đáp án gợi ý:* 300/s trước coalescing/query fan-out/retry/background loads.

**Câu 18.** Khi effective hit giảm còn 20% trong cùng traffic, potential misses?

*Đáp án gợi ý:* 4.800/s; cần source admission/bulkhead/degraded policy nếu DB không chịu được.

**Câu 19.** Vì sao per-key single-flight không đủ bảo vệ DB trước 10.000 distinct keys?

*Đáp án gợi ý:* Nó gộp concurrent loads cùng key, không giới hạn tổng distinct loaders; cần global source rate/concurrency control.

**Câu 20.** Công thức `K≈new_unique_keys_per_sec × TTL` có giới hạn gì?

*Đáp án gợi ý:* Chỉ phù hợp mô hình đơn giản không reuse/eviction và arrivals ổn định; cleanup, refresh và hot reuse làm resident thực khác.

**Câu 21.** Tại sao TTL jitter không được cộng thêm quá hard freshness age?

*Đáp án gợi ý:* TTL 300..345s vi phạm hard max 300s; jitter giảm TTL trong bound nếu phù hợp.

**Câu 22.** Một namespace v3/v4 dual write/read có thể làm capacity tăng thế nào?

*Đáp án gợi ý:* Retain old/new copies overlap, temporary peak memory, extra reads/writes/warm and migration load; cần tính trước TTL/cleanup.

**Câu 23.** Kể ba chỉ số giúp phát hiện cache thrashing.

*Đáp án gợi ý:* Eviction rate cao, misses/source QPS tăng, API p99/Redis p99 xấu, resident keys/bytes gần limit và hot entries bị reload nhiều lần.

**Câu 24.** Nếu p99 Redis tăng nhưng memory còn 40% trống, nên kiểm tra gì?

*Đáp án gợi ý:* Hot shard/key, CPU/command mix, network, client connection pool wait, big keys/Lua, retries và replication/persistence.

**Câu 25.** Từ 5 triệu keys tăng 7%/tháng trong 12 tháng được khoảng bao nhiêu keys?

*Đáp án gợi ý:* \(5.000.000(1,07)^{12}\approx11,26\) triệu keys nếu growth rate giữ nguyên.

**Câu 26.** Vì sao forecast keys +7%/tháng chưa đủ dự báo Redis memory?

*Đáp án gợi ý:* Mean value/key bytes thay đổi, replicas, allocator, namespace overlap, TTL/admission và workload skew cũng ảnh hưởng.

**Câu 27.** Peak cluster envelope ~89,2 GiB trên sáu nodes có nghĩa mỗi node chỉ cần 14,9 GiB RAM không?

*Đáp án gợi ý:* Không; đó là average envelope dưới giả định phân bố đều, chưa quyết định per-node RAM/maxmemory/OS/COW/resync/failure placement.

**Câu 28.** Redis RDB/AOF có thể tạo peak RSS như thế nào?

*Đáp án gợi ý:* Snapshot/fork và copy-on-write pages, buffers/IO/replication; cần đo dưới write load và giữ headroom.

**Câu 29.** Vì sao replica reads cần review data freshness?

*Đáp án gợi ý:* Replication lag và failover có thể khiến read trả version cũ; tùy data class cần primary/source verification.

**Câu 30.** Vì sao một tenant có ít keys vẫn gây Redis hotspot?

*Đáp án gợi ý:* Keys có tần suất reads hoặc payload/command rất lớn và có thể cùng hash slot, nên CPU/network per shard bão hòa dù key count nhỏ.

**Câu 31.** Có thể áp memory quota per tenant chỉ bằng Redis key prefix không?

*Đáp án gợi ý:* Không; prefix không tự enforce per-tenant bytes quota; cần admission/accounting/quota hoặc isolation topology.

**Câu 32.** Giảm cache key length bằng cách bỏ authorization scope có hợp lệ không?

*Đáp án gợi ý:* Không; dễ trộn dữ liệu và lộ thông tin. Chỉ rút gọn phần không cần thiết mà vẫn giữ key correctness.

**Câu 33.** Phân biệt memory utilization với saturation.

*Đáp án gợi ý:* Memory utilization nói bytes so budget; saturation xuất hiện ở latency/queue/CPU/network/pool wait, có thể xảy ra khi RAM còn thấp.

**Câu 34.** Vì sao không dùng `cache_key` hoặc `tenant_id` làm Prometheus label?

*Đáp án gợi ý:* Cardinality bùng nổ, tăng TSDB/registry cost và có thể lộ metadata; dùng bounded regions/cohorts, logs/traces/top-K có kiểm soát.

**Câu 35.** Nếu cache memory đầy nhưng chỉ một phần nhỏ keys được đọc lại, nên làm gì trước khi scale?

*Đáp án gợi ý:* Đo low-reuse tail; thử selective admission, canonicalization, TTL/data class, smaller DTOs và so impact source QPS.

**Câu 36.** Ngưỡng scale nên dựa vào utilization hiện tại hay time-to-ceiling?

*Đáp án gợi ý:* Kết hợp cả current saturation/headroom và forecast time-to-ceiling so provisioning/migration lead time, failover reserve/SLO.

**Câu 37.** Thêm Redis shards cần kiểm tra những gì?

*Đáp án gợi ý:* Resharding/migration load, per-shard bytes/traffic, clients topology updates, replicas sync, memory and rollback, hot-slot distribution.

**Câu 38.** Vì sao không đồng loạt restart tất cả Spring Boot pods khi mở rộng Redis?

*Đáp án gợi ý:* Mất L1 cache của mọi pods cùng lúc có thể tạo Redis/source miss storm và tăng p99; rollout staggered với source gate.

**Câu 39.** Điều kiện nào cho phép công bố capacity expansion thành công?

*Đáp án gợi ý:* API SLO, source headroom, Redis/JVM memory/p99, per-shard balance, evictions, replica recovery và correctness đạt ổn định qua peak/TTL/failure tests.

**Câu 40.** Mục tiêu tối hậu của capacity planning trong DATA_CACHING là gì?

*Đáp án gợi ý:* Giữ cache hữu ích với chi phí dự đoán được, giảm độ trễ và tải nguồn, bảo đảm dữ liệu đúng/fresh/authorized, có headroom tăng trưởng và phục hồi sau sự cố.

## Ghi nhớ

**Capacity cache không chỉ là RAM.** Hãy đo **logical keyspace, distinct/resident keys, hot working set, value size distribution, bytes per request, Redis memory/RSS/replicas/shards, Caffeine retained objects/JVM heap/GC, network, commands/s và source fallback capacity**. Số keys tăng chưa chắc memory tăng tương ứng; payload schema, tenant/locale/query combinations, TTL, v3/v4 overlap và popularity skew có thể làm chi phí tăng nhanh hơn traffic.

**Dự báo nhiều kịch bản và lên lịch hành động trước khi cạn headroom.** Với Redis, tách primary dataset, replicas, allocator/process envelope, persistence COW và failover/resharding peaks; kiểm tra per shard thay vì chỉ chia đều tổng cluster. Với Caffeine, `maximumSize` là số entries, `maximumWeight` là estimated weight, không phải hard heap cap. Dự báo 3/6/12 tháng từ số liệu đo, cùng provisioning lead time, hot-shard bottlenecks và tăng trưởng traffic/size; kiểm chứng giả định bằng load/soak/failover tests.

**Tối ưu giá trị của working set trước khi chỉ tăng dung lượng.** Dùng canonical cache keys đúng tenant/locale, admission cho low-reuse keys, DTO/projection nhỏ, TTL/eviction theo data class, compression khi lợi ích lớn hơn CPU cost. Không dùng `FLUSHALL` Redis shared hoặc nới hard freshness để chữa miss storm; giữ **source bulkhead, bounded warm/retry, single-flight và degraded-mode policy** khi Redis lỗi. Spring Cache, Redis và Caffeine không tự bảo đảm multi-tier consistency/authorization; phải kiểm tra key/version/invalidation và permission trên mọi đường đọc.

Trong **DATA_CACHING**, một kế hoạch dung lượng đạt yêu cầu khi **API p95/p99 và error SLO ổn định, nguồn vẫn có headroom, Redis/Caffeine không thrash, dữ liệu đúng và hệ phục hồi được sau thất bại**. Giữ metrics theo bounded cache region/tier/outcome thay vì từng key; có dashboard, forecast triggers, canary, rollback, runbook và báo cáo đo tải tái lập. **Thêm RAM hay shard chỉ là một lựa chọn trong kế hoạch duy trì hiệu năng, độ mới, tính đúng đắn và chi phí bền vững**.
