# Đo tải với phân bố truy cập và kích thước dữ liệu thực tế

> **Chương:** Kiểm thử  
> **Module:** `DATA_CACHING`

## 1. Vì sao test 10.000 khóa giống nhau thường cho kết luận sai?

Một API Spring Boot dùng Caffeine làm cache L1, Redis làm cache L2 và PostgreSQL làm nguồn dữ liệu:

```text
GET /api/products/{id}
  → Caffeine lookup
  → Redis lookup (nếu L1 miss)
  → PostgreSQL / external API (nếu L2 miss)
  → Serialize DTO, fill L2/L1, trả response
```

Trong bài kiểm thử đầu tiên, nhóm tạo 10.000 sản phẩm có JSON dài đúng 1 KiB, chọn khóa bằng `random uniform`, warm toàn bộ cache rồi gửi 2.000 requests/giây. Kết quả:

```text
Cache hit rate:     99,5%
API p99:           12 ms
Redis p99:          2 ms
DB CPU:            thấp
```

Nhóm kết luận cấu hình `maximumSize(20_000)` và Redis TTL 300 giây đủ tốt. Nhưng production thực tế có:

- Vài trăm sản phẩm **rất nóng**, hàng triệu sản phẩm ở **đuôi dài**.
- Dữ liệu từ vài trăm byte đến hàng trăm KiB; payload lớn thường nằm ở các nhóm sản phẩm khác nhau.
- Query keys theo tenant, locale, filters, pagination và phân quyền.
- Requests đến theo đợt, thay đổi nóng theo giờ/chương trình khuyến mãi.
- Ghi/chỉnh giá và invalidation liên tục; TTL khiến một phần cache miss theo chu kỳ.
- Một số requests không cache được: search có tham số duy nhất, negative lookups hoặc authorization.
- Cold pods sau rollout, Redis eviction khi thiếu RAM và cache stampede vào hot key.

Bài test uniform **không mô phỏng working set, độ lệch truy cập, dung lượng bộ nhớ hay đồng thời của production**. Một kết quả “cache hit rate 99,5%” có thể chỉ chứng minh **dataset quá nhỏ, đã warm sẵn và không có biến động**, không chứng minh kiến trúc chịu được traffic thật.

Trong module **DATA_CACHING**, mục tiêu là thiết kế cache để giảm độ trễ và tải nguồn **mà vẫn kiểm soát tính đúng đắn, độ mới và dung lượng**, từ cache key, TTL, eviction, invalidation đến Caffeine, Redis, Spring Cache và cache phân tán. Bài này biến các yêu cầu đó thành **workload model có bằng chứng và phép đo thực tế**, thay vì một benchmark chỉ đẹp trong môi trường lý tưởng.

### Mục tiêu học tập

Sau bài học, bạn có thể:

1. Thu thập và phân loại workload để mô phỏng được **tần suất khóa, hot set, đuôi dài và kích thước value**.
2. Phân biệt uniform, Zipf-like, hot-spot, lognormal và empirical distributions; biết lúc nào dùng mỗi mô hình.
3. Giữ đúng tương quan giữa **tần suất, kích thước payload, tenant, TTL, write/invalidation và thời điểm**.
4. Ước lượng working set, Caffeine heap/eviction và Redis memory/network dựa trên dữ liệu thực.
5. Thiết kế **open-loop arrival load** và **closed-loop virtual-user load**; tránh coordinated omission.
6. Tách **cold start, steady state, rolling restart, expiry wave, write churn, failure và recovery**.
7. Đo API p50/p95/p99, source QPS, cache hits từng tầng, Redis p99, JVM GC, memory và errors.
8. Tạo **dataset synthetic có bảo vệ dữ liệu cá nhân** và kịch bản k6 tái lập được.
9. Kiểm tra **cache correctness, tenant isolation, version/TTL và invalidation** dưới tải, không chỉ tốc độ.
10. Đọc báo cáo load test để ra quyết định TTL, capacity, concurrency, rate limits và rollout.

## 2. Định nghĩa workload là một phân bố, không phải một con số RPS

Một workload model thực tế tối thiểu cần mô tả:

| Chiều | Câu hỏi | Ví dụ cần phân biệt |
| --- | --- | --- |
| **Arrival** | Requests đến lúc nào và nhanh ra sao? | 1.000/s trung bình, burst 5.000/s |
| **Operation mix** | Read/write/search/invalidate có tỷ lệ nào? | 85% read, 10% search, 5% write |
| **Key popularity** | Khóa nào được đọc nhiều? | Zipf-like, hot-spot, long tail |
| **Key space** | Tổng số keys và working set là bao nhiêu? | 2 triệu keys, 30.000 hot |
| **Value size** | Serialized payload mỗi key lớn bao nhiêu? | p50 1 KiB, p99 90 KiB |
| **Key/value correlation** | Hot key có to hơn hay nhỏ hơn cold key? | Hot products có nhiều variants |
| **Scope** | Tenant, user, locale, role, query ảnh hưởng gì? | Enterprise tenant có nhiều reads |
| **Temporal pattern** | Hot set đổi theo thời gian không? | Khuyến mãi gây sudden shift |
| **Freshness** | TTL/eviction/invalidation diễn ra ra sao? | TTL 60s, write burst theo giờ |
| **Concurrency** | Có nhiều requests cùng key tại một thời điểm? | 300 readers cùng P42 |
| **Failures** | Redis/DB/network chậm, timeout, restart? | Failover và cold L1 |
| **Consistency** | Có yêu cầu dữ liệu phiên bản mới ngay không? | Authorization vs public catalog |

**RPS và hit rate không mô tả đủ workload.** Hai hệ cùng 2.000 RPS có thể rất khác nhau nếu một hệ đọc 20 hot keys còn hệ kia truy cập 200.000 unique keys.

### 2.1. Workload production là phân bố có điều kiện

Một truy cập có thể được biểu diễn:

\[
P(\text{key},\ \text{size},\ \text{operation},\ \text{tenant},\ t)
\]

Các chiều **không độc lập**. Ví dụ:

- Tenant enterprise thường có nhóm dữ liệu lớn và traffic cao.
- Search queries hiếm có thể trả payload lớn hơn common search.
- Sản phẩm phổ biến có nhiều biến thể nên DTO lớn hơn trung vị.
- Write bursts có thể trùng với thời điểm nhiều reads trên cùng resource.
- Locale khác nhau có tỷ lệ hits/size khác nhau.

Nếu test lấy `key` và `size` độc lập, bạn có thể vô tình biến 100 KiB payload thành cold key dù trong thực tế hot key mới là payload lớn. Kết quả Redis bandwidth, GC và latency p99 sẽ khác rõ rệt.

### 2.2. “Dữ liệu thực tế” không đồng nghĩa dùng raw production data

Nên ưu tiên **thống kê và phân phối tổng hợp** thu thập từ production, rồi sinh synthetic keys/payloads có thuộc tính tương đương. Việc sao chép Redis snapshot/log đầy đủ có thể mang PII, token, permission decisions và dữ liệu khách hàng.

Chỉ dùng dữ liệu thật khi đã có cơ sở pháp lý, quyền truy cập, redaction, retention và môi trường test phù hợp. Hash một user ID **không nhất thiết là ẩn danh** và cũng không loại rủi ro nếu bản mapping có thể phục hồi.

## 3. Các phân bố truy cập cần biết

### 3.1. Uniform: hữu ích làm baseline, hiếm khi là production model hoàn chỉnh

Với `N` keys, uniform:

\[
P(K=i)=\frac{1}{N}
\]

Mỗi key có xác suất như nhau. Nó giúp đo:

- Upper-bound số distinct keys được truy cập trong một khoảng.
- Lookup overhead khi keys phân tán.
- Baseline không thiên về hot keys.

Nhưng uniform làm mất **cache locality** vốn thường quyết định hiệu quả Caffeine/Redis; chỉ dùng nó như một **scenario kiểm soát**, không coi là đại diện production nếu chưa đo.

### 3.2. Zipf/Zipf-like: một số key chiếm nhiều traffic

Với rank `i` từ nóng nhất đến lạnh nhất:

\[
P(K=i)=\frac{i^{-s}}{H_{N,s}},\qquad
H_{N,s}=\sum_{j=1}^{N} j^{-s}
\]

Trong đó:

- `N` là số keys trong candidate set.
- `s` là hệ số skew; tăng `s` thường làm traffic tập trung mạnh hơn vào top ranks.
- `H_{N,s}` chuẩn hóa tổng xác suất bằng 1.

Ví dụ không lấy con số `s=1` làm mặc định cho mọi ứng dụng: fit `s` từ histogram truy cập thực, hoặc dùng empirical histogram nếu Zipf không khớp.

**Zipf là mô hình đơn giản cho ranking popularity**, không tự mô tả session, hot set di chuyển, thời gian trong ngày hay correlation với payload size. Phải bổ sung các chiều đó nếu chúng tác động hệ thống.

### 3.3. Hot-spot mixture: dễ xây, dễ lý giải

Một mô hình giả định:

```text
20% keys được xem là hot
80% requests vào hot set
20% requests còn lại vào long tail
```

Mô hình này thường gọi “80/20”, nhưng **không phải định luật**. Production có thể là “5% keys nhận 90% reads” hoặc khác hoàn toàn.

Các bước:

1. Xác định hot set theo frequency thực ở khoảng thời gian đại diện.
2. Chọn xác suất vào hot/tail dựa trên logs/metrics đã tổng hợp.
3. Lấy khóa trong từng nhóm theo phân bố phù hợp, không nhất thiết uniform.
4. Thêm hot-key rotation, burst và per-tenant groups khi cần.

### 3.4. Long tail quan trọng cho cache capacity

Trong vài giờ, 95% requests có thể rơi vào 10.000 keys, nhưng 5% còn lại chạm hàng trăm nghìn distinct keys. Những keys ít truy cập vẫn có thể:

- Chiếm dung lượng Redis/Caffeine nếu được admit không điều kiện.
- Kích hoạt DB loads đắt đỏ.
- Làm eviction hot keys khi `maximumSize` nhỏ.
- Gây query fan-out/negative caching.

Vì vậy test phải vừa có **hot re-use** vừa có **cold-key churn**, đặc biệt khi TTL hoặc eviction budget bị căng.

### 3.5. Hot keys di chuyển theo thời gian

```text
09:00–10:00: P42 là hot product
10:00–11:00: P99 tăng vì campaign
11:00–12:00: Search "laptop" chiếm đa số
```

Một workload khóa cố định trong 2 giờ có thể tạo hit rate cao nhưng bỏ lỡ **adaptation cost** khi hot set thay đổi: warm-up, evictions, source load spikes, latency tail.

Kiểm thử cả **stable hot set** và **shifted hot set**; tỷ lệ/chuyển động phải có nguồn dữ liệu, không tùy tiện đặt để tạo kết quả đẹp.

## 4. Đo độ phổ biến của key bằng dữ liệu quan sát an toàn

Không nên thêm raw `cache_key` làm label Prometheus chỉ để biết popularity. Điều đó gây **high-cardinality time series**, tăng ingestion/TSDB memory và có thể lộ user/tenant IDs.

Thay bằng:

- **Sampled access logs/traces** với redaction/ACL/retention.
- Event stream aggregate có quota và làm sạch thông tin nhạy cảm.
- Count-Min Sketch/Space-Saving/top-K để đếm hot keys bằng **bounded state**.
- Offline analytics có dữ liệu giả danh và quyền truy cập hạn chế.
- Counters theo **fixed cache region/tier/operation/outcome**, còn key popularity ở tập dữ liệu phân tích riêng.

### 4.1. Một mẫu đo popularity

```text
Window: 15 phút
Region: productViews
Eligible cache reads: 1.000.000
Distinct keys (ước lượng): 120.000
Top 100 keys: 40% reads
Top 5.000 keys: 78% reads
Top 20.000 keys: 92% reads
Tail 100.000 keys: 8% reads
```

Đây là **số liệu minh họa**, không phải benchmark hay một workload có sẵn ở module. Nếu data là sampled, cần confidence/bias assessment; `distinct keys` có thể được ước lượng bằng HyperLogLog hoặc sketch khác với sai số.

### 4.2. Xếp rank theo cache key hợp lệ

Một resource `P42` có thể có các entries:

```text
productView:v3:tenantA:P42:locale=vi
productView:v3:tenantA:P42:locale=en
productView:v3:tenantB:P42:locale=vi
```

Nếu cache key thật phân biệt chúng, popularity model cũng phải phân biệt tương ứng. Không gộp các entries có scope khác nhau rồi test như một key; điều này tăng hit rate giả và che cross-tenant leakage.

### 4.3. Cacheable keys vs uncacheable requests

Một request search có timestamp/random filter có thể tạo key duy nhất và **không nên cache**. Workload cần phân loại:

- Cacheable GET.
- Conditional cacheable GET (user/tenant/freshness).
- Deliberately uncacheable.
- Negative/NOT_FOUND lookups.
- Writes/invalidation.

Nếu test chỉ phát cacheable GET, source QPS sẽ thấp hơn thực tế. Ngược lại, test toàn random unique keys có thể làm cache trông vô ích dù production có hot set.

## 5. Kích thước value: không chỉ trung bình mà phải nhìn percentiles

Một bảng phân bố JSON serialized payload:

| Percentile | Kích thước minh họa |
| --- | ---: |
| p10 | 0,4 KiB |
| p50 | 1,2 KiB |
| p75 | 4 KiB |
| p90 | 12 KiB |
| p95 | 32 KiB |
| p99 | 96 KiB |
| p99,9 | 256 KiB |

Nếu test chỉ dùng value 1 KiB, bạn sẽ bỏ qua:

- CPU/GC serialization/deserialization cho objects lớn.
- Redis network throughput và client output buffers.
- JVM memory giữ DTO trong Caffeine.
- Kích thước và biến thiên source rows/API responses.
- Head-of-line blocking khi large responses trùng burst.
- Redis memory fragmentation và maxmemory eviction.

### 5.1. Mean khác median

Một vài entries lớn có thể làm **average bytes/value** cao hơn p50 nhiều lần; test 1 KiB cố định gần median không phản ánh tổng bytes.

Để lên ngân sách, cần ít nhất:

```text
count
mean bytes/value
p50/p90/p95/p99 bytes/value
max observed after validated limits
bytes per request (size-weighted traffic)
bytes retained in resident cache
```

Đừng dùng p99 payload làm **độ lớn trung bình của mọi key** khi tính memory, cũng đừng dùng p50 để kết luận mạng đủ bandwidth.

### 5.2. Count-weighted và traffic-weighted size

Giả sử 90% unique keys có size 1 KiB, 10% có size 100 KiB. Mean size theo keys:

\[
\bar{B}_{\text{keys}} =
0{,}9 \times 1 + 0{,}1 \times 100 = 10{,}9\text{ KiB/key}
\]

Nhưng nếu nhóm 100 KiB nhận **70% requests**, mean bytes trên request sẽ gần:

\[
\bar{B}_{\text{reads}} =
0{,}3 \times 1 + 0{,}7 \times 100 = 70{,}3\text{ KiB/read}
\]

Đây là chênh lệch cực lớn. Mô hình workload phải bảo toàn **mối liên hệ size ↔ popularity**, không sinh size độc lập nếu dữ liệu thực cho thấy tương quan.

### 5.3. Physical bytes khác serialized JSON bytes

Đừng coi:

```text
Redis value JSON bytes
= Redis used_memory delta
= JVM Caffeine heap bytes
= HTTP response bytes
```

Các đại lượng khác nhau do Redis object overhead, allocator/fragmentation, key bytes, TTL metadata, connection buffers, Java object graph, headers, compression và serialization strategy. **Đo mỗi tầng bằng công cụ/metrics phù hợp**, không quy đổi một cách máy móc.

### 5.4. Compression thay đổi CPU/network tradeoff

Một payload 80 KiB có thể nén còn 12 KiB trên mạng, nhưng cần CPU nén/giải nén và giới hạn expansion. Test cả **độ nén của dữ liệu thực tế** (không dùng chuỗi `"aaaa..."` dễ nén phi thực tế) và memory peak.

### 5.5. Một số keys lớn ảnh hưởng eviction nhiều hơn số entries

Nếu dùng Caffeine `maximumSize`, budget chủ yếu theo **số entries**, không theo serialized bytes. Redis `maxmemory` và eviction lại phản ánh memory consumption theo chính sách server. Khi sizes biến thiên rộng, cân nhắc Caffeine `maximumWeight` và `weigher` có mô hình chi phí phù hợp, nhưng phải hiểu rằng **weight ước lượng không tự đo heap chính xác**.

## 6. Kích thước key, namespace và tenant cũng là một phần phép thử

Cache key có thể dài:

```text
productView:v3:tenant-A:product-123:locale=vi
search:v4:tenant-X:sha256(query+filters+sort+page)
recommendations:v2:tenant-Y:subject-Z:segment-A
```

Trong production, key bytes góp vào Redis memory và network. Một test dùng `K1`, `K2` quá ngắn có thể đánh giá thấp chi phí khi key thực chứa namespace/version/tenant/context dài.

### 6.1. Key size distribution

Thống kê:

- Mean và p99 **key bytes** sau encoding thực (UTF-8).
- Số namespace/cache regions.
- Tỷ lệ key theo tenant/locale.
- Keys có hash/version/suffix và canonicalization.
- Hot key collisions có thể xảy ra do encode sai hay không.

**Không phải rút ngắn key bằng cách bỏ tenant là tối ưu an toàn.** Cache key phải giữ đủ scope để tránh cross-tenant dữ liệu hoặc authorization leaks.

### 6.2. Kích thước key và value phụ thuộc tenant

Một tenant enterprise có thể có nhiều dữ liệu/queries hơn tenant free. Nếu test tạo 100 tenants đồng đều với cùng data size trong khi production lệch mạnh, Redis memory, eviction và fairness sẽ khác thực tế.

Xây workload **theo cohorts** với thuộc tính thực (size, frequency, operation mix, TTL), không dùng raw tenant IDs làm metric labels.

### 6.3. Negative keys và invalid requests

Các request `GET /products/UNKNOWN` có thể lặp lại hoặc được tạo hàng loạt. Chúng gây:

- Cache misses không có value.
- Negative caching với TTL riêng nếu policy cho phép.
- DB index lookups vẫn tiêu tài nguyên.
- Cache poisoning nếu lỗi nguồn bị map thành NOT_FOUND.

Đo tỷ lệ negative lookups riêng; **không mặc định cache mọi DB timeout thành NOT_FOUND** và không để một nhóm ID ngẫu nhiên làm cạn cache admission budget.

## 7. Thu thập workload bằng cách nào mà không làm hỏng observability?

Mục tiêu của workload discovery là xây một **bản mô tả thống kê có thể tái tạo**, không phải thu thập vô hạn keys và gửi lên dashboard.

### 7.1. Nguồn bằng chứng

| Nguồn | Có thể cung cấp | Giới hạn |
| --- | --- | --- |
| Application counters | RPS/read-write mix, hit/miss/error | Không có phân phối key chi tiết |
| Sampled traces | Request path, latency, sampled key cohort | Sampling bias, privacy |
| Sampled access events | Frequency/hot set, distinct keys | Cần quotas/retention, anonymization |
| Redis exporter | Commands, memory, evictions, latency | Server-wide, không luôn per cache region |
| Caffeine `recordStats()` | Local hit/miss/eviction/load stats | Không tự có per-key popularity |
| Database query metrics | Source load QPS, p99, pool wait | Không phải mỗi query đều là cache miss |
| Offline payload histogram | Bytes/key, TTL, schemaVersion | Có thể bỏ qua hot keys nếu chỉ random snapshot |
| Product/business events | Write frequency, burst windows | Không tự chứa read distribution |

Thu thập trong các cửa sổ đại diện: bình thường, peak, cuối tuần, promotion, rollout, thất bại nguồn và giai đoạn nóng theo giờ. Một snapshot 5 phút không đại diện toàn tuần nếu có chu kỳ theo mùa.

### 7.2. Không gắn từng key vào Prometheus labels

```text
cache_lookup_total{cache_name="productViews",tier="redis",outcome="hit"}
```

là aggregate metric đúng. Dạng sau gây cardinality explosion:

```text
cache_lookup_total{cache_key="tenantA:P42:vi",outcome="hit"}
```

Key frequency có thể được đếm qua **bounded sketch hoặc offline telemetry**; không biến mỗi key thành một time series. Hash từng key nhưng giữ hash trong metric label **vẫn làm cardinality rất cao**.

### 7.3. Bảo vệ dữ liệu cá nhân

- Không export raw tokens, emails, search terms, authorization decisions hoặc secrets vào workload test.
- Group tenants theo cohort và dùng synthetic stable IDs thay vì production IDs.
- Tổng hợp frequencies và sizes; giới hạn truy cập file/workload artifacts.
- Xem xét tính khả hồi phục của pseudonymization: hash userId dễ đoán chưa chắc ẩn danh.
- Giữ tính tương quan mà không cần biết danh tính: ví dụ “cohort E có size lớn và QPS cao”.
- Không replay live production traffic trực tiếp vào hệ test nếu có writes/side effects.

### 7.4. Xác nhận sample bias

Nếu log sampler chỉ lưu 1% requests ngẫu nhiên, hot-key frequencies có thể ước lượng được khi samples đủ. Nhưng **tail uniqueness** có thể bị đánh giá thấp; sampling theo errors/latency có thể làm phân bố bị lệch về keys chậm.

Cần ghi:

```text
observation window
sampling method and rate
active traffic scope
included/excluded endpoints
cache hit/miss classification
unique key estimate and uncertainty
payload-size measurement point
```

Đừng đánh đồng một histogram sau sampling với full population mà không nói hạn chế.

### 7.5. Giữ raw lookup cardinality ra khỏi metric pipeline

Một cách:

```mermaid
flowchart LR
    REQUEST[Cache lookup] --> METRICS[Aggregate counters: region/tier/result]
    REQUEST --> SAMPLE[Sampling / bounded event collector]
    SAMPLE --> SKETCH[Top-K + distinct counter + size histogram]
    SKETCH --> MODEL[Workload model sanitized]
    MODEL --> SYNTH[Synthetic dataset + load test plan]
```

Mô hình `MODEL` chứa xác suất, bytes, cohorts và temporal traces. Nó không chứa full customer payloads.

## 8. Sinh dữ liệu thử giống production nhưng vẫn kiểm soát được

Một dataset có thể bao gồm:

```text
Product synthetic catalog:
  2.000.000 valid product IDs
  20.000 high-frequency products
  180.000 medium-frequency products
  1.800.000 low-frequency products

Payload byte sizes:
  45% ~0.5 KiB
  35% ~2 KiB
  15% ~10 KiB
   4% ~40 KiB
   1% ~120 KiB

Tenants:
  10% enterprise cohorts create 55% read traffic
  remaining cohorts share 45%
```

**Chỉ là dataset minh họa**. Các phần trăm không phải mặc định đúng cho mọi SaaS. Chọn từ phép đo thực của hệ đang kiểm thử.

### 8.1. Dữ liệu phải tồn tại ở nguồn

Nếu test gửi random IDs mà DB không có, bạn chủ yếu đang benchmark negative lookup. Muốn đo cache-aside thực, trước khi load cần:

1. Seed source records synthetic với IDs, version, tenant, locale.
2. Đảm bảo indexes và query shapes giống production.
3. Tạo serialized DTO với kích thước phân bố đã chọn.
4. Xác minh read path thực sự query source khi cache miss.
5. Phân loại riêng ID không tồn tại theo tỷ lệ production.

Đừng seed chỉ Redis mà không có DB tương ứng rồi kết luận về source load khi cold cache.

### 8.2. Không tạo payload toàn chữ lặp

```text
payload = "A" × 100 KiB
```

thường compress rất tốt và parse đơn giản. Nó đánh giá thấp compression CPU/network hoặc object parsing complexity, tùy dữ liệu thật.

Tốt hơn:

- Sinh JSON tương đương về **field count, string lengths, nested arrays và character mix**.
- Giữ phân bố serialized bytes trước/ sau compression.
- Dùng dữ liệu giả có entropy và cấu trúc đại diện, nhưng không PII thật.
- Xác minh actual sizes sau codec/serializer thực, không chỉ số bytes mong muốn trước encode.

### 8.3. Phân bố payload nên đi kèm category/tenant

Ví dụ:

| Cohort | Popularity | Serialized p50 | Serialized p99 | Nhận xét |
| --- | --- | ---: | ---: | --- |
| Hot catalog | Cao | 2 KiB | 24 KiB | Tái dùng nhiều |
| Long-tail products | Thấp | 1 KiB | 96 KiB | Có items lớn hiếm |
| Search pages | Trung bình | 8 KiB | 120 KiB | Nhiều entries/lists |
| User preferences | Theo session | 0,8 KiB | 4 KiB | Per-user scope |

Nếu test chỉ lấy một size histogram chung rồi random gán cho mọi key, nó có thể làm mất tương quan. Sinh theo **conditional distributions** như `P(size | cohort, popularity, operation)`.

### 8.4. Kiểm tra memory footprint thật

Những số cần đo ở môi trường test:

- Redis `used_memory`, `used_memory_rss`, evicted keys và memory fragmentation.
- JVM RSS, heap used, GC pause, allocations và Caffeine estimated size.
- Key bytes + value bytes + serialization overhead.
- Network throughput khi fill/GET, không chỉ bytes trên disk.
- Concurrent in-flight buffers và pending futures.

Một `maximumSize(100_000)` trong Caffeine giới hạn số entries theo policy, **không phải 100.000 × mean JSON bytes trên heap**. DTO object graphs có overhead khác bytes JSON.

### 8.5. Cold vs warm datasets phải có cách setup rõ

Với cùng dataset và load script:

```text
Scenario A: caches cold, DB seeded
Scenario B: Redis L2 warm, Caffeine L1 cold
Scenario C: both L1/L2 warm
Scenario D: Redis L2 near eviction threshold
Scenario E: versioned namespace newly deployed
```

Đặt điều kiện tiền đề và ghi trạng thái trong test report. Đừng gọi một test cold khi load generator đã chạy 10 phút warm cache trước khi bắt đầu đo.

## 9. Mô hình thời gian: arrival rate trung bình không đủ

### 9.1. Peak-to-average ratio

Ví dụ:

```text
Average daytime:      800 requests/s
Lunch peak:         2.200 requests/s
Campaign burst:     6.000 requests/s for 40s
Night baseline:       150 requests/s
```

Nếu test chỉ giữ 800/s trong 10 phút, không chứng minh hệ chịu được 6.000/s burst. Ngược lại, test ở 6.000/s toàn ngày có thể không đại diện **soak/memory churn** trong 24 giờ.

### 9.2. Burst theo hot key và theo nhiều keys

Hai tình huống có cùng RPS:

```text
Case A: 3.000/s cho một P42
Case B: 3.000/s phân vào 3.000 distinct keys
```

Case A đo per-key single-flight, lock contention và hot-key Redis shard. Case B đo source QPS, distinct loader concurrency và capacity admission. **Cả hai cần được test**, không chỉ peak RPS tổng.

### 9.3. Seasonality và workload phase

```mermaid
flowchart LR
    QUIET[Baseline] --> RAMP[Gradual ramp]
    RAMP --> PEAK[Daily peak]
    PEAK --> SHIFT[Hot set shift / campaign]
    SHIFT --> SOAK[Long soak: TTL/eviction]
    SOAK --> REC[Recovery / scaledown]
```

Mỗi phase có:

- Arrival rate/time range.
- Read/write/search ratio.
- Popularity/size/tenant distribution.
- Warm/cache state.
- Expected source headroom và SLO.

Thay phases trong load model cần có annotation; nếu không, bạn không biết p99 tăng vì traffic burst, hot-set shift hay Redis failover.

### 9.4. Session locality

Với personalization, một user có thể xem nhiều resources liên tiếp và lặp lại một query. Workload independent random requests có thể bỏ qua:

- Multiple reads cùng subject.
- Per-user preference cache locality.
- Locale/filter reuse.
- Request correlation và `think time`.
- Logout/session revoke khiến keys không còn hợp lệ.

Mô hình session cần **synthetic user cohorts**, không replay raw session tokens.

### 9.5. Thời gian giữa các requests

Một web workload có thể có think time giữa thao tác; một batch consumer có thể gửi burst back-to-back. Nếu test không mô phỏng arrival behavior, queueing, connection pool và p99 sẽ khác.

Đừng chỉ lấy random sleep uniform 1 giây nếu thực tế requests burst theo event. Giữ đặc điểm inter-arrival từ đo đạc hoặc dùng phân phối phù hợp đã ghi rõ giả định.

## 10. Open-loop và closed-loop load generation

Đây là một trong những nguồn sai lệch lớn nhất khi đo cache p99.

### 10.1. Closed-loop virtual users

Một VU chạy:

```text
send request
wait response
think time
send next request
```

Khi API chậm, mỗi VU phát ít requests hơn. **Offered load giảm theo latency**, nên hệ có thể trông “ổn” trong lúc đang quá tải.

Closed-loop thích hợp mô tả người dùng tương tác có think time và số sessions hữu hạn, nhưng không phải lúc nào cũng phù hợp để chứng minh hệ chịu được arrival rate không đổi.

### 10.2. Open-loop arrival

Một load generator cố gắng gửi:

```text
R requests/s vào các thời điểm đã định
```

không chờ response cũ trước khi lên lịch request kế tiếp, miễn còn VUs/connections/generator capacity. Nó thể hiện tốt **ingress không tự giảm khi server chậm**.

Trong k6, các executors `constant-arrival-rate` hoặc `ramping-arrival-rate` phục vụ kiểu mô hình này. Với k6, `preAllocatedVUs`/`maxVUs` phải đủ; nếu không, scheduled iterations có thể bị **dropped** và achieved load thấp hơn offered load.

### 10.3. Coordinated omission

Nếu một tester chỉ đo latency của requests **đã thực sự gửi và hoàn thành**, nhưng không ghi nhận các requests đáng lẽ được phát trong lúc hệ bị chặn, phần tail latency có thể bị báo cáo thấp. Đây là một dạng **coordinated omission**.

Biện pháp:

- Đặt offered arrival schedule độc lập với server latency khi mục tiêu là capacity/stress.
- Đo **intended vs achieved iterations/RPS**, dropped iterations và request timeouts.
- Giữ latency distribution của cả successful và failed/timeout requests; không chỉ báo p99 successes.
- Đo từ **scheduled arrival** khi công cụ hỗ trợ, không chỉ duration của các requests phát thành công.
- Kiểm tra load generator CPU/network và VUs đủ capacity.

**Không phải cứ dùng open-loop là tự động không có bias**: generator vẫn có thể quá tải, drop events, connection pooling và measurement window sai. Phải xác minh **offered/achieved rate và độ trễ thực**.

### 10.4. Little's Law giúp dự kiến concurrency

Ở steady state:

\[
L=\lambda W
\]

Giả sử `λ=2.000 requests/s`, latency trung bình `W=0,05s`:

```text
Average in-flight ≈ 2.000 × 0,05 = 100
```

Nếu latency tăng thành 0,2s mà arrival không đổi:

```text
Average in-flight ≈ 2.000 × 0,2 = 400
```

Đây không phải “mở 400 DB connections”; nó chỉ mô tả lượng in-flight trung bình dưới giả định ổn định. Cần source bulkhead/queue/backpressure để không đẩy bottleneck xuống DB.

### 10.5. Không quên load generator giới hạn

Load generator có thể tự trở thành bottleneck:

- CPU encode HTTP và chọn keys quá nặng.
- Memory chứa một triệu synthetic payloads.
- File descriptor/socket exhaustion.
- DNS, TLS handshake và connection reuse khác production.
- Network saturation tại máy phát tải.
- Đồng hồ, sampling và metrics pipeline của tester.

**Theo dõi load generator health**, không chỉ API/Redis/DB. Một bài test RPS thấp vì máy phát tải nghẽn không chứng minh hệ phục vụ tốt.

## 11. Test phases: không trộn cold-start latency vào steady-state p99

Khuyến nghị phân tách:

| Phase | Trạng thái trước khi đo | Mục tiêu |
| --- | --- | --- |
| Cold startup | Caffeine/Redis trống theo kịch bản | Chống stampede, source budget |
| Warm-up | Một phần hot set được fill | Thời gian đạt hit rate hữu ích |
| Steady state | Working set gần ổn định | p95/p99/hit/eviction |
| Hot shift | Thay top keys | Thích nghi với popularity mới |
| Churn | Tạo keys/values mới, writes/TTL | Capacity và invalidation |
| Peak burst | RPS tăng nhanh | Tail latency/queue/rejection |
| Soak | Tải nhiều giờ, vài chu kỳ TTL | Memory/fragmentation/GC |
| Outage/failover | Redis/DB chậm/mất có kiểm soát | Fallback/fail-closed |
| Recovery | Phục hồi sau cold/fault | Gradual warm và source headroom |

### 11.1. Định nghĩa warm-up stop bằng metric

Không chọn “đợi 2 phút” theo cảm tính; có thể yêu cầu:

- Hit rate theo đúng logical denominator ổn định trong nhiều cửa sổ.
- Redis/Caffeine sizes và evictions gần steady regime.
- Source QPS/latency không tăng đột ngột.
- Cache key version/freshness hợp lệ.

Với long-tail keys, hit rate có thể không hội tụ tới 99%; **đừng warm vô hạn chỉ để đạt một con số đẹp**.

### 11.2. Mỗi phase có kết quả riêng

Một bài test có cold first minute và warm next 9 minutes, nếu báo p99 toàn 10 phút, có thể che:

- Cold p99 rất xấu.
- Warm p99 bình thường.
- Average/percentiles tổng hợp không chỉ ra nguyên nhân.

Báo riêng `cold p99`, `steady p99`, `recovery p99`, đồng thời vẫn quan sát SLO toàn trải nghiệm nếu nghiệp vụ yêu cầu.

### 11.3. Thời gian soak cần ít nhất vài chu kỳ TTL quan trọng

Nếu TTL 5 phút, một bài test 60 giây không thấy expiry wave. Với memory/GC và redis eviction, cần soak đủ lâu để working set và expired/evicted keys tái diễn. Cụ thể bao lâu phụ thuộc hệ, không có “10 phút” universal.

### 11.4. Cache warming là một phần của kịch bản, không là phép màu

Ghi rõ:

```text
who warms (traffic / background job / preseed)
which keys
how many
source QPS/concurrency caps
TTL at time of measurement
serialization/schema version
whether warm load counted in metrics
```

Không báo cache hit 99% sau khi âm thầm seed toàn bộ data bằng admin script rồi coi đó là typical cold deploy behavior.

## 12. Tính trước origin load và capacity headroom

Một ước lượng ban đầu:

\[
\lambda_{\text{miss req}} =
\lambda_{\text{cacheable reads}} \times (1-h_{\text{effective}})
\]

Nếu có `4.000` cacheable reads/s và effective hit `90%`:

```text
Miss requests ≈ 4.000 × 0,10 = 400/s
```

Nhưng source calls thực có thể khác vì:

- 50 misses cùng key được gộp bởi single-flight.
- Một loader cần 3 SQL queries.
- Retry/circuit breaker tạo nhiều/ít source calls.
- Refresh/warm-up cũng đọc nguồn ngoài user misses.
- Negative caching và NOT_FOUND xử lý khác.

Nên instrument **origin calls/s thật** và phân loại reason:

```text
on_demand
refresh
warmup
retry
uncacheable
```

### 12.1. Capacity formula phải tính những đường còn lại

```text
Source sustainable capacity      1.200 reads/s
Direct/uncacheable workload      -200 reads/s
Observed cache-miss loads        -600 reads/s
Retry/refresh peak allowance      -100 reads/s
Reserve for bursts/failures       -150 reads/s
-----------------------------------------------
Remaining warm-up budget           150 reads/s
```

Đây là ngân sách **minh họa**, capacity 1.200 phải được benchmark và xác minh bằng p99/pool wait trong môi trường tương ứng.

### 12.2. Một nhãn `hit rate=95%` có thể đánh lừa

Hai kịch bản:

```text
Scenario A: 1.000 RPS, 95% hit → 50 misses/s
Scenario B: 20.000 RPS, 95% hit → 1.000 misses/s
```

Hit rate giống nhau nhưng source calls có thể khác 20 lần. **Đo cả tỷ lệ và tuyệt đối**: miss QPS, origin QPS, CPU, pool wait.

### 12.3. L1/L2 conditional hit rate

Giả sử:

```text
10.000 logical reads
L1 Caffeine hits     7.000
L1 misses            3.000
Redis hits           2.400 (trong 3.000 L1 misses)
Redis misses           600
```

Vậy:

\[
h_{L1}=7.000/10.000=70\%
\]

\[
h_{L2\mid L1miss}=2.400/3.000=80\%
\]

\[
h_{\text{effective no-origin}}
=(7.000+2.400)/10.000=94\%
\]

**Không cộng 70% + 80% thành 150%**; mẫu số khác nhau. Nếu có negative caching/authoritative checks hoặc background refresh, số source calls cần được đo độc lập.

### 12.4. Load testing phải chú ý fairness

Một tenant cực nóng có thể chiếm cache capacity, connection pool và QPS khiến tenants khác chậm. Đo p99/hit/source load theo **cohorts bounded** nếu phù hợp, còn chi tiết tenant ở analytics/logs có quyền truy cập. **Không gắn tenantId trực tiếp vào Prometheus metric labels**.

## 13. Viết workload contract trước khi viết load script

Một tài liệu test nhỏ nên có:

```text
Workload name: catalog_hot_tail_v1
Scope: GET /api/products/{id}
Environment: dedicated staging with synthetic dataset
Source fixture: catalog_fixture_v1, 10000 seeded IDs
Hot set: first 200 ranks (2%)
Hot traffic share: 80%
Tail traffic share: 20%
Payload sizes: conditioned on rank/cohort
Arrival rate: 100 → 250 → 400 req/s
Traffic mode: open-loop scheduled arrivals
Read/write mix: read-only scenario; writes separate scenario
Cache states: cold, Redis-only warm, both warm
Expected responses: 200 only for seeded IDs
Seed and rank-to-ID mapping: specified
Metrics: achieved RPS, dropped iterations, p99, errors,
         L1/L2 hit/miss, origin QPS, Redis p99, memory
```

**Những con số hoàn toàn minh họa.** Bạn phải thay bằng dữ liệu thu thập của hệ thực. Điểm quan trọng là **cấu hình test có thể audit**, người khác hiểu tại sao chọn phân bố và lúc nào nó hợp lệ.

### 13.1. Fixture ID phải khớp với request generator

Nếu script chọn `P00001 ... P10000`, DB phải có đúng các IDs này. Nếu không, `http_req_failed` có thể tăng vì 404 và bạn đang test negative caching ngoài dự kiến.

Nếu muốn stress invalid IDs, phải khai báo tỷ lệ và expected 404 riêng, không để hàng nghìn 404 trộn vào “cache hit tốt”.

### 13.2. Kích thước được đo ở nhiều điểm

```text
DB row size
  → ProductCacheDto Java object
  → Serialized Redis payload bytes
  → HTTP response bytes (before compression)
  → HTTP wire bytes (after compression)
```

Mỗi điểm có chi phí khác. Khi dùng `gzip`/Brotli, test nên ghi rõ compression level/policy, CPU và network; **value size bằng file JSON trên disk không nhất thiết bằng Redis payload bytes**.

### 13.3. Thêm distribution acceptance tests

Trước khi benchmark hệ thực, cho load generator tạo 100.000 lựa chọn keys **mà không gửi mạng**, rồi đo:

- Tỷ lệ requests vào hot group có nằm gần 80% không.
- Distinct hot/tail keys có đúng phạm vi không.
- Có key nào không tồn tại trong fixture không.
- Rank 1/top 10 có distribution phù hợp mô hình dự kiến.
- Size distribution sau lookup key → fixture có giống mục tiêu không.
- Có correlation popularity–size theo yêu cầu không.

**Không chấp nhận k6 script là “realistic” chỉ vì một đoạn code nói đang random theo Zipf**; thống kê output của chính sampler.

## 14. k6: ví dụ open-loop với hot-set và long-tail có seed

Ví dụ dưới đây dùng k6 JavaScript ở mức API phổ biến. Nó là kịch bản **synthetic GET-only** vào một service test đã seed 10.000 sản phẩm; không tự cài đặt Caffeine/Redis và không chạy ở production.

### 14.1. Mô hình truy cập

- 2% hot ranks (200 keys) nhận khoảng 80% requests.
- 98% tail ranks (9.800 keys) nhận khoảng 20%.
- Mỗi rank ánh xạ tới một ID cố định để tránh trùng.
- Random lựa chọn phụ thuộc **test iteration index**, giúp cùng index cho cùng lựa chọn (không phụ thuộc trực tiếp từng VU's `Math.random()`).
- Data size **không được sinh mới mỗi request**; nó nằm trong fixture source của ID.

### 14.2. Mã k6 có giới hạn và theo dõi dropped iterations

```javascript
import http from "k6/http";
import exec from "k6/execution";
import { check } from "k6";

const BASE_URL = __ENV.BASE_URL || "http://localhost:8080";
const PRODUCT_COUNT = 10_000;
const HOT_COUNT = 200;
const HOT_PROBABILITY = 0.80;
const SEED = 20261205;

export const options = {
  scenarios: {
    product_reads: {
      executor: "ramping-arrival-rate",
      startRate: 100,
      timeUnit: "1s",
      preAllocatedVUs: 100,
      maxVUs: 600,
      stages: [
        { target: 100, duration: "2m" },
        { target: 250, duration: "3m" },
        { target: 400, duration: "4m" },
        { target: 100, duration: "2m" },
      ],
    },
  },
  thresholds: {
    http_req_failed: ["rate<0.01"],
    http_req_duration: ["p(99)<300"],
    dropped_iterations: ["count==0"],
  },
  discardResponseBodies: false,
};

// PRNG đơn giản chỉ để tái lập synthetic fixture selection,
// không dùng cho bảo mật/cryptography.
function nextRandom(state) {
  state.value = (Math.imul(state.value, 1664525) + 1013904223) >>> 0;
  return state.value / 4294967296;
}

function chooseProductRank(iterationNumber) {
  // k6 scenario iterationInTest có index theo scenario.
  // Cùng iteration index + SEED -> cùng key trong test này.
  const state = {
    value: ((iterationNumber >>> 0) ^ SEED) >>> 0,
  };
  const hot = nextRandom(state) < HOT_PROBABILITY;
  const withinGroup = nextRandom(state);

  if (hot) {
    return Math.floor(withinGroup * HOT_COUNT);
  }
  return HOT_COUNT +
      Math.floor(withinGroup * (PRODUCT_COUNT - HOT_COUNT));
}

function rankToProductId(rank) {
  // 7919 nguyên tố cùng nhau với 10000:
  // ánh xạ rank 0..9999 -> ID 1..10000 không trùng.
  // Fixture DB phải dùng cùng mapping.
  const id = ((rank * 7919) % PRODUCT_COUNT) + 1;
  return "P" + String(id).padStart(5, "0");
}

export default function () {
  const iteration = exec.scenario.iterationInTest;
  const rank = chooseProductRank(iteration);
  const productId = rankToProductId(rank);

  const response = http.get(
    BASE_URL + "/api/products/" + encodeURIComponent(productId),
    {
      tags: {
        // Bounded metric tags; không tag productId, rank hay cache key.
        route: "/api/products/{id}",
        traffic_class: "product_read",
      },
      timeout: "3s",
    },
  );

  check(response, {
    "seeded product returns 200": (r) => r.status === 200,
  });
}
```

### 14.3. Các giới hạn của ví dụ cần hiểu

1. `Math.imul`/PRNG được dùng để chọn synthetic IDs **có tính tái lập**; không là RNG bảo mật hoặc thuật toán lấy mẫu Zipf. Đây là **hot-tail mixture** đơn giản.
2. `iterationInTest` có semantics của k6 scenario; thứ tự arrival và mapping giữa **iteration index → wall-clock time** có thể thay khi k6 drop/delay VUs. Test seed giúp tái lập danh sách lựa chọn theo index, **không bảo đảm hai run có lịch thực thi giống hệt**.
3. Thuật toán `rankToProductId` đảm bảo IDs không trùng trong 10.000 ranks vì 7919 nguyên tố cùng nhau với 10.000; **fixture DB phải dùng đúng mapping**.
4. `ramping-arrival-rate` đặt mục tiêu arrivals; **nếu có `dropped_iterations > 0` hoặc achieved RPS thấp hơn offered**, test không đạt điều kiện tải đã cam kết.
5. Ngưỡng p99 `300ms` và 1% errors là **giả định** cho ví dụ, không phải SLO của người dùng. Nếu production yêu cầu 100ms hoặc action nhạy cảm 0 stale results, thay tương ứng.
6. Chỉ chạy trên **synthetic test endpoint**; script không xác thực người dùng và không đại diện workload multi-tenant có authentication. Với endpoint thật có auth, dùng test credentials theo cohort và không hardcode secrets.
7. `check()` trả kết quả check riêng; nếu status 404, `http_req_failed` xử lý theo expected response rules của k6. Vì thế kiểm tra **check failure** và status counts, không chỉ một threshold.
8. `discardResponseBodies=false` cho phép xác minh body khi cần nhưng tăng client memory/CPU; nếu không dùng body, có thể bỏ việc giữ body khi đo thuần latency. Nếu cần assertions về content, không được bật discard rồi tuyên bố đã so dữ liệu.
9. JS code chạy trong mỗi VU; workload thực có large keyspace nên phải đo CPU/memory của load generator.

### 14.4. Điểm quan trọng về thiết kế PRNG

Mẫu dùng `iterationNumber >>> 0` làm input 32-bit và phép toán số nguyên; sau hơn \(2^{32}\) iterations sẽ wrap, nên có thể lặp chu kỳ ở test cực dài. Với benchmark nhiều tỷ iterations, cần sampler/PRNG có period và seeding phù hợp hơn. Chọn một PRNG dễ tái lập **không tự động làm access distribution giống production**.

### 14.5. Cách chạy trong môi trường đã được phép

```bash
BASE_URL=http://localhost:8080 k6 run product-hot-tail.js
```

Đây là cú pháp minh họa cho shell kiểu POSIX. Trong PowerShell, truyền environment bằng `$env:BASE_URL` trước khi gọi k6; chọn một endpoint test có kiểm soát, không chạy vô tình vào public/prod URL.

**Bài này cung cấp code và phương pháp; không khẳng định script đã được chạy, benchmark ra số nào hoặc framework version trên máy của người học có sẵn.**

## 15. Muốn mô phỏng Zipf thực sự: lấy mẫu theo CDF hoặc alias

Hot-tail mixture dễ hiểu nhưng không tạo độ dốc liên tục của rank. Nếu đo production thấy `P(rank=i)` gần Zipf-like, có thể dùng **CDF sampler**:

```text
Given: N, s
weights[i] = 1 / (i + 1)^s    for i in 0..N-1
Z = sum(weights)
CDF[i] = sum(weights[0..i]) / Z

Sample u uniform(0,1)
Find first index i where CDF[i] >= u
Return rank i
```

### 15.1. Tại sao không tuyến tính scan CDF trên mỗi request?

Với `N=1.000.000`, tìm tuyến tính mất `O(N)` per request, làm load generator nghẽn CPU và ảnh hưởng achieved RPS. Dùng binary search `O(log N)` hoặc alias method `O(1)` sampling sau bước preprocessing `O(N)` khi cần traffic lớn.

### 15.2. Không chứa mọi raw key trong RAM của mỗi VU

Nếu mỗi k6 VU giữ một mảng triệu keys, hàng trăm VUs có thể gây load-generator OOM. Có thể:

- Dùng rank→ID deterministic mapping và source fixture đã seed.
- Dùng `SharedArray` hoặc dữ liệu chia sẻ phù hợp với runtime k6.
- Giới hạn `N` để đại diện working set đã đo.
- Phân cohort và partition khi cần, thay vì sao chép toàn bộ raw payload.

### 15.3. Kiểm tra fitted model

So sánh:

- Top 1, top 10, top 100, top 1% traffic share.
- CDF of ranks, distinct keys trên mỗi cửa sổ.
- Cache reuse distance / stack distance nếu có dữ liệu.
- Actual hit rate khi áp cùng cache capacity/TTL.
- Temporal hot-key shifts.

Một Zipf `s` fit được top ranks nhưng sai long tail có thể làm **cold misses và eviction pressure** lệch đáng kể. Nếu dữ liệu thực không Zipf, giữ **empirical distribution** hoặc mixture/Markov/session model phù hợp.

### 15.4. Non-stationary Zipf

Giả sử Zipf ranking đổi sau promotion:

```text
Phase 1: Rank(P42)=1
Phase 2: Rank(P99)=1
```

Test cần **đảo rank mapping theo phase** nhưng giữ IDs/size/versions thật. Nếu chỉ thay RPS mà không đổi hot identities, test không phản ánh warm-up cost khi hot set dịch chuyển.

## 16. Kết hợp popularity và size mà không phá mối tương quan

### 16.1. Conditional fixture generation

Đừng gọi `size = random(p50..p99)` sau khi đã chọn rank mà không xét cohort. Một cách:

```text
For each synthetic key ID:
  rank group = hot | medium | tail
  tenant cohort = enterprise | standard
  data class = product | search | preference
  sample size from measured P(size | group, cohort, class)
  create valid DTO with approximately that encoded byte size
  seed authoritative source
```

Với mỗi run, giữ **fixture seed và generated dataset checksum** trong test report để có thể tái lập. Không cần đưa nội dung dataset vào metrics labels.

### 16.2. Chọn size theo key, không theo từng request

Sai:

```text
Request 1 for P42 → size = 1 KiB
Request 2 for P42 → size = 96 KiB
```

Nếu giữa hai requests không có business write/version update, value P42 không nên tự đổi size. Size phải gắn với synthetic resource snapshot; chỉ thay sau **một write event có chủ đích**.

### 16.3. Test cơ chế thay đổi size sau write

```text
t1 Product P42 v7 = 2 KiB
t2 User reads P42 v7 from cache
t3 Writer updates P42 v8 = 40 KiB
t4 DB commit + invalidation event
t5 Reader must see v8 within freshness contract
t6 Cache fills bigger value; memory/eviction may change
```

Đo đồng thời correctness/version, DB QPS, Redis bytes written và Caffeine memory/evictions. Nếu chỉ đo throughput, bạn có thể bỏ qua stale-fill race hoặc cache thrashing sau khi payload phình.

### 16.4. Size correlation còn ảnh hưởng network tail

Nếu hot keys lớn, phần trăm requests đọc Redis cao có thể khiến network/serialization thành bottleneck ngay cả khi hit rate 99%. Nếu hot keys nhỏ, CPU overhead per request hoặc key lookup có thể quan trọng hơn.

Một workload realistic cần quan sát **request-weighted response bytes** và **retained cache memory** chứ không chỉ average key size.

## 17. Thêm writes và invalidation vào bài đo tải

Một kịch bản read-only có thể phù hợp cache catalog bất biến, nhưng không đủ cho product price, inventory view, sessions hoặc ACL.

### 17.1. Write mix ví dụ

```text
GET product view:           80%
Search/list query:         12%
Update product metadata:    5%
Delete/disable products:    1%
Other uncached reads:       2%
```

Nếu viết data nhạy cảm, test cần môi trường synthetic/có quyền. Không lấy production write traffic và replay vào môi trường live.

### 17.2. Write distribution thường không uniform

Hot products có thể nhận nhiều reads **và** nhiều writes (price updates). Khi key bị update liên tục, cache hit rate sẽ bị giảm bởi invalidations; một test read-only cho rằng key ấy sẽ luôn hit là sai.

Model cần:

\[
P(\text{write to key}\mid \text{read popularity},\ \text{tenant},\ t)
\]

Và có thể có clustered writes (batch updates) thay vì mỗi key được sửa ngẫu nhiên đều.

### 17.3. Invalidation strategy ảnh hưởng measurements

| Strategy | Đặc điểm tải | Cần test |
| --- | --- | --- |
| Evict after DB commit | Miss sau write, source reload | Concurrent read/write và stale fill |
| Versioned key/generation | Old key không còn được tra theo revision mới | Metadata/namespace churn |
| Write-through | Source và cache cùng được cập nhật | Dual-write/commit failure |
| Write-behind | Delay flush và queue | Data loss, ordering, backpressure |
| TTL-only | Staleness theo TTL | Hard freshness bound / expiry wave |

Không chuyển đổi giữa strategies trong cùng một test rồi so hit rate như thể điều kiện tương đương. Ghi rõ behavior và failure modes.

### 17.4. Test write-after-read race

```mermaid
sequenceDiagram
    participant R as Reader/loader
    participant DB as Authoritative DB
    participant W as Writer
    participant C as Cache
    R->>DB: Load product v7
    DB-->>R: v7 (slow response)
    W->>DB: Commit product v8
    W->>C: Evict / bump revision
    R->>C: Put v7 after evict
    Note over R,C: Stale resurrection risk
```

Thực hiện test race bằng latches/barriers có thể xác nhận liệu loader cũ được phép repopulate value v7 hay không. **Một bài tải ngẫu nhiên không dễ chứng minh race vắng mặt**; kết hợp fault-injection deterministic tests.

### 17.5. Negative caching không được che source errors

Nếu DB timeout trong load test và app trả 404 rồi cache NOT_FOUND, hit rate có thể tăng nhưng API correctness giảm nghiêm trọng. Metrics và assertions phải phân biệt:

```text
VALID_NOT_FOUND
SOURCE_TIMEOUT
CACHE_MISS
UNAUTHORIZED
```

Không lấy 404 từ source outage làm “cache hiệu quả”.

## 18. TTL, eviction và working-set churn phải đi cùng nhau

Một cache không được kiểm tra đúng nếu test chỉ có keys đã warm rồi không có thêm writes hoặc expirations.

### 18.1. TTL kiểm soát cả miss pattern và freshness

Giả sử:

```text
Hot-key TTL = 60s
Write rate = 5 updates/s
Redis maxmemory đang gần limit
```

Misses có thể đến từ:

- First access/cold start.
- TTL expired.
- Capacity eviction.
- Explicit invalidation sau update.
- Cache schema/version migration.
- Redis transport errors hoặc invalid payload.

Đừng gộp mọi nguyên nhân thành một “miss” duy nhất trong phân tích. Counter theo cause **chỉ dùng khi provider cung cấp dữ liệu đủ tin cậy**; không bịa eviction reason từ suy đoán.

### 18.2. TTL jitter và expiry wave

Nếu prewarm 100.000 keys trong vài giây với TTL chính xác 300s, chúng có thể hết hạn gần nhau sau 5 phút. Test cần chạy **qua mốc expiry**, không dừng ngay sau warming.

TTL jitter:

\[
TTL_{\text{key}}=TTL_{\max}-J,\qquad 0\leq J\leq \Delta
\]

Với hard freshness bound 300s và `Δ=40s`, effective TTL 260..300s không vượt hard max. Thêm jitter theo key giúp dàn expirations, nhưng **không thay version/invalidation consistency**.

### 18.3. Eviction policy và working set

Một cache `maximumSize(20.000)` có thể chứa hot set 8.000 và tail churn 100.000 distinct keys/h. Hit rate tùy Caffeine admission/eviction và access pattern; không thể suy chỉ từ `20.000 > 8.000` rằng hot keys luôn được giữ.

Test cần:

- Đo Caffeine `estimatedSize` và eviction stats.
- Đo Redis `evicted_keys`, `used_memory` và server load.
- So cùng workload với các capacity budgets.
- Đo origin QPS và p99 trước/sau tăng/bớt memory.
- Theo dõi tail latency khi key churn làm GC/memory pressure.

### 18.4. Test quota và cache thrashing

Ví dụ:

```text
working set hot total: 40.000 distinct keys
Caffeine local max:   5.000 keys
Redis capacity:       smaller than retained bytes of hot set
```

Hệ có thể liên tục evict rồi reload. Nếu benchmark chỉ warm 5.000 keys, sẽ không thấy thrashing. Tạo workload đủ lâu và đủ đa dạng để **working set vượt cả L1/L2 capacity**, nhưng giới hạn nguồn cho phép, không cố gây DoS môi trường shared.

## 19. Cache stampede dưới workload thật: cùng key và nhiều keys

Một cache-aside path có thể hiệu quả trong steady state nhưng sập khi Redis restart hoặc TTL đồng loạt hết hạn.

### 19.1. Kịch bản hot-key thundering herd

```text
t0 Redis P42 hết TTL
t1 500 requests cho P42 trong 50ms
t2 Mọi Caffeine L1 miss hoặc bị invalidated
t3 App fetch Redis → miss
t4 Nếu không single-flight, nhiều DB/API loads cùng P42
```

Trong test, đừng chỉ đo `cache hits`; instrument:

```text
source calls for P42 (ở test fixture/audit, không làm metric label production)
total origin calls/s
loader in-flight
cache load duration p99
DB connection pool wait
timeout/retry count
```

**Không tạo Prometheus label `product_id=P42` trong production** để đo một case; dùng test fixture event counters hoặc traces có phạm vi hẹp.

### 19.2. Per-key single-flight và global bulkhead

- `Caffeine.get(key, loader)` có thể phối hợp concurrent loads **cùng key trong một cache instance**.
- Trong Redis/12 JVM, mỗi JVM có thể vẫn tự fetch nếu không có coordination.
- 2.000 distinct cold keys không được giải quyết bằng per-key single-flight.
- Cần **global source concurrency/rate budget**, bounded queues và retry budgets.

Test riêng:

1. 1 hot key nhận 1.000 RPS.
2. 1.000 distinct cold keys nhận 1.000 RPS.
3. 100 hot keys cùng hết TTL.
4. Redis L2 outage + L1 cold.
5. Sau một lần invalidation tenant-wide, keys phiên bản cũ không còn được dùng.

### 19.3. Không tăng TTL tùy tiện để chữa source overload

TTL dài giúp hit rate nhưng làm stale window lớn; với permission/stock/price commit, freshness và transaction guard phải được giữ theo contract. Test phải verify **freshness sau update**, không chỉ QPS giảm.

### 19.4. Loader recovery còn có data correctness

Một loader đọc v7 trước write v8 nhưng put sau evict có thể hồi sinh v7. Dù `sync=true` hoặc distributed lock, vẫn cần source version/generation/fencing khi nghiệp vụ yêu cầu. Thí nghiệm cần đọc output version và assert về mốc commit.

## 20. So sánh Caffeine L1, Redis L2 và Spring Cache đúng cách

### 20.1. Phân loại cache hit

Một request có thể:

```text
L1 hit                           → không chạm Redis/DB
L1 miss, Redis hit               → chạm Redis nhưng không DB
L1 miss, Redis miss, source load → chạm DB/API
L1 miss, Redis error             → fallback hoặc controlled error
Redis value invalid              → không được coi business HIT_VALID
```

Điều này giúp xác định **origin avoidance**, thay vì cộng những counters theo tầng không cùng mẫu số.

### 20.2. Không giả định Spring Cache tự xếp L1→L2

`@Cacheable` và `CacheManager` không tự biến hai CacheManagers thành một cache phân cấp có consistency. Nếu test “Caffeine+Redis” thì phải xác minh architecture thực:

- Caffeine là near cache hay một cache khác?
- Redis lookup xảy ra trên L1 miss ở đâu?
- L2 hit có fill L1 không?
- Evict Redis có fan-out sang mọi L1 không?
- TTL/expiry nào là hard freshness bound?
- Spring proxy advice/self-invocation có làm method cache bypass không?

**Kiểm tra code path/instrumentation**, không kết luận từ tên bean hoặc dependency có trong build.

### 20.3. Caffeine stats

Với Caffeine:

```java
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;

com.github.benmanes.caffeine.cache.Cache<String, ProductView> cache =
    Caffeine.newBuilder()
    .maximumSize(20_000)
    .expireAfterWrite(Duration.ofSeconds(60))
    .recordStats()
    .build();
```

`ProductView` là DTO do ứng dụng định nghĩa. `recordStats()` giúp có hit/miss/load/eviction statistics theo provider; **không tự ghi mỗi cache key thành một time series**.

Ở test, đo `cache.stats().hitRate()` trong khoảng test bằng chênh lệch counters phù hợp, bởi stats tích lũy từ lúc tạo cache có thể gồm warm-up trước cửa sổ đo.

### 20.4. Redis latency và memory

Redis server-wide `keyspace_hits`/`keyspace_misses` không đại diện hoàn toàn cho app cache regions khi có nhiều clients/keys từ session/locks. Instrument application `redis lookup hit/miss/error` tách với Redis command latency.

Theo dõi:

- Client Redis GET/SET latency p95/p99.
- Server CPU, memory/RSS, eviction và connections.
- Network bytes in/out, command queue, replica lag.
- Redis timeouts, reconnects, failovers.
- Serialization/deserialization CPU/size trong ứng dụng.

### 20.5. Spring Cache annotation và error path

`@Cacheable` có thể bỏ qua method body khi hit; vì vậy nếu authorization check chỉ nằm trong body, test “cache nhanh” có thể vô tình chứng minh bypass bảo mật. Đặt permission guard ở boundary chạy trên mọi request; test cả hot/cold hits và users có/không có quyền.

### 20.6. Không để actuator/metrics instrumentation làm sai phép đo

High-cardinality metric labels như `cache_key`/`user_id` sẽ tạo chi phí lớn, có thể ảnh hưởng CPU/memory trong load test. Đo metrics theo **fixed region/tier/outcome**, còn test hot-key IDs lưu ở dữ liệu test/trace sampling có access controls.

## 21. Bộ metrics tối thiểu cho báo cáo load test

| Lớp | Chỉ số | Cách diễn giải |
| --- | --- | --- |
| Generator | Target RPS, achieved RPS, dropped iterations | Tải thực có đạt mục tiêu? |
| HTTP/API | p50/p95/p99, errors, timeouts, status breakdown | Trải nghiệm end-to-end |
| Spring application | RPS by bounded route, thread pools, GC, CPU | API có bị nghẽn trước Redis? |
| Caffeine L1 | Get hit/miss, loads, eviction, estimated size | Local working set có phù hợp? |
| Redis client | GET/SET p99, timeout, pool wait, retries | L2 network/connection health |
| Redis server | CPU, used memory/RSS, evicted keys, replication lag | Bottleneck server/cluster |
| Origin | Source calls/s, p99, DB active queries, pool wait | Miss storm hoặc query fan-out? |
| Warm/refresh | Inflight, queue, accepted/rejected tasks | Background có tranh tài nguyên? |
| Correctness | SourceVersion mismatch, stale served, invalid cache value | Có nhanh nhưng sai không? |
| Security | Unauthorized cache hit served, cross-tenant mismatch | Có bypass scope/quyền không? |
| Resource | JVM heap/RSS, allocations, GC pauses | Payload/overhead có gây áp lực? |
| Telemetry | Scrape/ingest errors, series count | Kết quả đo có đầy đủ không? |

### 21.1. Số liệu SLO nên được đo end-to-end

`Redis p99 = 2ms` không có nghĩa `API p99 = 2ms`; auth, JVM, serialization, queue, origin fallback, response network có thể chiếm đa số latency.

### 21.2. Một metric chỉ hữu ích khi có định nghĩa

Ví dụ `cache hit rate` có thể nghĩa:

- Caffeine local hit fraction.
- Redis conditional hit fraction.
- Logical requests không xuống source.
- Spring Cache interceptor returned cached value.

**Đừng so sánh những tỷ lệ không cùng denominator.** Với source loads cũng phải phân biệt one logical load vs số SQL statements.

### 21.3. p99 và số mẫu

p99 là percentile của **phân bố các observations**. Khi có quá ít requests/phase, p99 biến thiên mạnh; cần lượng mẫu đủ và biểu diễn uncertainty khi appropriate.

Đừng báo:

```text
p99 = 10ms, sample count = 20
```

như một SLO capacity chứng minh chắc chắn. Ngoài p99 phải xem tail timeouts, dropped/failed requests, confidence và có thể dùng histograms tổng hợp đúng.

### 21.4. Prometheus classic histogram

Nếu latency được instrument bằng histogram buckets, `histogram_quantile` ước lượng quantile dựa trên buckets:

```promql
histogram_quantile(
  0.99,
  sum by (le, cache_name) (
    rate(cache_load_duration_seconds_bucket[5m])
  )
)
```

Đây là ví dụ với **custom histogram name**; cần xác nhận metric exporter thật và classic histogram semantics. Không **average p99 của mỗi pod** để coi là p99 cluster-wide.

### 21.5. Metrics labels không được nhân theo key

Đúng:

```text
cache_lookup_total{cache_name="productViews",tier="l1",outcome="miss"}
```

Sai:

```text
cache_lookup_total{cache_key="tenantA:P42",tier="l1",outcome="miss"}
```

Trong kịch bản 1 triệu keys, nhãn per-key có thể tạo lượng time series lớn và ảnh hưởng chính benchmark. Kịch bản test có thể lưu hot IDs trong file kết quả riêng, **không gửi chúng thành metric labels**.

## 22. Throughput, latency và queueing: đừng chỉ vẽ một RPS line

### 22.1. Ngưỡng bão hòa

Khi arrival rate tăng:

```text
Low load:    p99 gần ổn định, errors thấp
Near limit:  p99 bắt đầu tăng, pool wait/queue tăng
Over limit:  timeouts, 503, shed, achieved RPS < offered RPS
```

Đừng chỉ tìm “maximum RPS từng đạt” trong 1 giây. Một capacity claim cần:

- RPS duy trì.
- Latency SLO và error budget đạt.
- Source/Redis/heap có headroom.
- Khả năng hoạt động qua vài TTL cycles.
- Tính đúng đắn của data/authorization.

### 22.2. Queue latency khác service time

Một source query chạy 10ms nhưng đợi connection 200ms khiến loader latency 210ms; query execution metrics một mình bỏ sót phần đợi. Đo:

```text
HTTP request duration
application queue/thread wait
Redis pool wait + command duration
DB connection pool wait
SQL execution duration
serialization/deserialization duration
```

Chỉ tăng DB connection pool không nhất thiết tăng capacity; quá nhiều active queries có thể làm database chậm hơn.

### 22.3. Timeouts và failures trong phân bố latency

Nếu client timeout 3 giây nhưng báo p99 chỉ từ các responses 200, số đo có thể **loại những requests chậm nhất**. Khi báo cáo:

- p99 của completed HTTP calls.
- Timeout/error count và fraction.
- Dropped scheduled iterations.
- Target/achieved load.
- Server request latency nếu có.

Không gộp `timeout=3s` vào một histogram không phù hợp rồi coi là chính xác tuyệt đối; ghi rõ measurement semantics của công cụ.

### 22.4. Thêm load step từng bậc

```text
100/s → 250/s → 400/s → 600/s ...
```

Giữ mỗi step đủ lâu cho queue/TTL/cache working set phản ứng. Tăng dần với **stop criteria** rõ; không đẩy lên khi source vượt headroom, nhiều 5xx hoặc Redis rơi vào failover.

### 22.5. Burst chưa chắc chịu được dù steady state tốt

Một system chịu 1.000 RPS steady có thể không chịu 6.000 RPS trong 10 giây do:

- Connection pools và rate limits.
- Cache cold/key expiry alignment.
- JVM allocation/GC.
- Redis command queues/network.
- Hot-key lock/contention.
- Retry amplification.

Test riêng burst bằng offered arrival schedule, không suy từ steady average.

## 23. So sánh cấu hình cache A/B công bằng

Ví dụ muốn so sánh:

```text
A: Caffeine maximumSize=20.000, TTL=60s
B: Caffeine maximumSize=50.000, TTL=120s
```

**B có TTL dài hơn nên có thể vi phạm freshness contract nếu hard TTL là 60s**. Nếu nghiệp vụ đòi 60s, không dùng B như một lựa chọn hợp lệ chỉ vì hit cao. Hãy so cả correctness.

### 23.1. Những yếu tố phải giữ tương đương

- **Cùng workload trace/distribution** và seed.
- Cùng dataset source và key/value size distribution.
- Cùng hardware/replicas/Redis topology.
- Cùng traffic arrival profile và operation mix.
- Cùng cache startup state (cold/warm).
- Cùng background jobs, GC/heap và observability.
- Cùng schema, compression, auth, DB indexes.
- Cùng network conditions hoặc test đủ nhiều lần để giảm nhiễu.

Nếu một run warm Redis từ run trước, kết quả B có thể tốt giả. Đặt reset/setup có kiểm soát trong môi trường test, không `FLUSHALL` shared Redis.

### 23.2. Thay một tham số quan trọng mỗi thí nghiệm

Nếu đổi TTL, size, eviction, serializer, key format và concurrency cùng lúc, không thể biết yếu tố nào ảnh hưởng p99/source QPS. Dùng ma trận thí nghiệm rõ:

| Run | L1 size | L1 TTL | Redis TTL | Workload |
| --- | ---: | ---: | ---: | --- |
| A | 20.000 | 60s | 120s | Baseline fixture |
| B | 50.000 | 60s | 120s | Cùng fixture |
| C | 20.000 | 45s | 120s | Cùng fixture |
| D | 20.000 | 60s | 90s | Cùng fixture |

Những con số **minh họa**, chỉ sử dụng tổ hợp đáp ứng data freshness policy. Cache L1 TTL dài hơn L2 không tự vi phạm nếu sourceVersion/authoritative checks vẫn bảo vệ, nhưng phải chứng minh đường dữ liệu đúng.

### 23.3. Đừng tối ưu mỗi hit rate

Ví dụ:

| Run | Hit rate | API p99 | Origin QPS | JVM heap | Data correctness |
| --- | ---: | ---: | ---: | ---: | --- |
| A | 88% | 110ms | 600/s | 1,4 GiB | PASS |
| B | 93% | 96ms | 350/s | 2,2 GiB | PASS |
| C | 98% | 80ms | 130/s | 1,5 GiB | FAIL: stale price |

Các số **giả định**. C có hiệu năng nhìn rất đẹp nhưng **không đạt yêu cầu**, không được chọn. B có thể có chi phí heap/GC vượt budget nếu pods nhỏ. Cần một quyết định đa tiêu chí.

### 23.4. Thử nhiều lần, xem độ dao động

Một run có thể chịu nhiễu bởi JIT warm-up, GC, OS cache, Redis background save, DB checkpoint, noisy neighbors. Nên:

- Warm JIT/clients nhất quán trước measurement nếu mục tiêu steady state.
- Lặp các runs độc lập có setup giống nhau.
- Ghi distributions/variance, không chỉ một p99.
- Randomize thứ tự runs khi có thể để tránh drift môi trường.
- Nếu mục tiêu cold start, **không warm JIT/cache một cách làm mất đúng điều kiện cần đo**.

Kết luận A/B phải nói rõ môi trường, số lần chạy, độ dao động và nguồn sai lệch.

## 24. Cache cost model: đo ích lợi thay vì chỉ đếm hits

Cache có thể giảm source calls nhưng tiêu:

- Caffeine heap/GC.
- Redis RAM, CPU, network, replication.
- Serialization/deserialization.
- Extra invalidation messages.
- Application complexity và rủi ro stale.
- Metrics/tracing/monitoring.

### 24.1. Một phép tính request-weighted latency

Giả sử:

```text
P(L1 hit)                      70%
P(L1 miss & Redis hit)         24%
P(go source)                    6%

Latency L1 hit                  0,2 ms
Latency Redis hit path          2 ms
Latency source path            35 ms
```

Expected latency đơn giản (giả định mỗi đường có latency cố định):

\[
E[T] = 0{,}70(0{,}2) + 0{,}24(2) + 0{,}06(35)
= 2{,}72\text{ ms}
\]

**Đây là mean xấp xỉ**, không suy ra p99. Latency thực có queues/GC/timeouts và phân phối skew; nhóm 6% source misses có thể chi phối tail p99.

### 24.2. Source calls saved

Với `10.000 logical reads` và chỉ `600 requests` phải xuống source:

```text
Request-level source avoidance = (10000 - 600) / 10000 = 94%
```

Nhưng nếu 600 misses gộp thành 250 source loads, không thể tự nói mỗi request tiết kiệm đúng một SQL query: business operation có thể fan-out nhiều queries. Báo:

- Logical reads.
- Source-needed requests.
- Unique source load invocations.
- Actual SQL/API calls.
- Bytes và CPU của source.

### 24.3. Cost of warming

Prewarm 20.000 keys cần 20.000 source reads và Redis writes. Nếu chỉ 5.000 keys được dùng trong 1 giờ tiếp theo, một phần warm có thể lãng phí; nếu số hot keys tránh được 1 triệu source calls, warm có thể đáng giá.

Đo **warm usefulness**:

```text
verified warm fills
warm entries actually read before expiry
estimated origin reads avoided by warm
additional source/Redis CPU/network
warm-induced API p99 change
```

Không chọn `prewarm all keys` chỉ vì hit rate tại đầu test sẽ cao.

### 24.4. Memory/throughput tradeoff

Thêm Caffeine entries có thể giảm Redis GET/DB calls nhưng tăng heap và GC. Redis compression có thể giảm network nhưng tăng CPU. Test phải chạy qua **nhiều workload mixes và payload sizes** để tránh tối ưu chỉ một điểm đo.

### 24.5. Carbon/infra cost nếu cần

Nếu tổ chức tính chi phí hạ tầng theo bộ nhớ/CPU, có thể ước tính từ:

```text
Redis RAM provisioned
JVM RSS × replicas
DB CPU/IO saved
Network egress
SLO/reliability incidents prevented
```

**Không tự gán giá tiền/cost benefit** nếu chưa có dữ liệu hóa đơn, cloud pricing và workload thật. Performance alone không đủ mô hình kinh tế.

## 25. Unit test phân bố truy cập: xác nhận sampler trước khi load

Một sampler đơn giản có thể được test riêng trong Java, trước khi chạy k6. Ví dụ sau minh họa xác suất hot/tail có seed; **nó không là implementation k6**, mà kiểm tra mô hình xác suất.

### 25.1. Sampler theo hot-tail mixture

```java
package example.loadmodel;

import java.util.SplittableRandom;

public final class HotTailSampler {
    private final int totalKeys;
    private final int hotKeys;
    private final double hotProbability;
    private final SplittableRandom random;

    public HotTailSampler(
            int totalKeys,
            int hotKeys,
            double hotProbability,
            long seed) {
        if (totalKeys < 2
                || hotKeys <= 0 || hotKeys >= totalKeys
                || !Double.isFinite(hotProbability)
                || hotProbability <= 0.0 || hotProbability >= 1.0) {
            throw new IllegalArgumentException("invalid workload model");
        }
        this.totalKeys = totalKeys;
        this.hotKeys = hotKeys;
        this.hotProbability = hotProbability;
        this.random = new SplittableRandom(seed);
    }

    public int sampleRank() {
        if (random.nextDouble() < hotProbability) {
            return random.nextInt(hotKeys);   // [0, hotKeys)
        }
        return hotKeys + random.nextInt(totalKeys - hotKeys);
    }
}
```

Với `totalKeys=10.000`, `hotKeys=200`, `hotProbability=0.80`, sampler phân bố đều **bên trong hot group** và **bên trong tail group**, chứ không phải Zipf rank model. Nó đủ để thấy hiện tượng locality skew, nhưng không tái tạo gradient nội bộ của top ranks.

### 25.2. JUnit kiểm tra tỷ lệ nhóm và giới hạn rank

```java
package example.loadmodel;

import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;

class HotTailSamplerTest {
    @Test
    void hotShareAndRankBoundsAreCloseToTheModel() {
        var sampler = new HotTailSampler(10_000, 200, 0.80, 42L);
        int draws = 100_000;
        int hot = 0;

        for (int i = 0; i < draws; i++) {
            int rank = sampler.sampleRank();
            assertTrue(rank >= 0 && rank < 10_000);
            if (rank < 200) {
                hot++;
            }
        }

        double observedHotShare = (double) hot / draws;
        assertEquals(0.80, observedHotShare, 0.015);
    }

    @Test
    void sameSeedProducesSameSequence() {
        var a = new HotTailSampler(10_000, 200, 0.80, 42L);
        var b = new HotTailSampler(10_000, 200, 0.80, 42L);

        for (int i = 0; i < 10_000; i++) {
            assertEquals(a.sampleRank(), b.sampleRank());
        }
    }
}
```

**Giải thích:** Sai số ±1,5 điểm phần trăm khá rộng so với n=100.000 trong mô hình Bernoulli p=0,8; test này chủ yếu bắt regression nghiêm trọng, không kiểm tra goodness-of-fit toàn bộ distribution. Để so empirical/Zipf distribution chi tiết, dùng thống kê K-S, chi-square khi assumptions phù hợp hoặc so CDF/quantile và confidence intervals.

### 25.3. Test distinct keys và temporal shifts

Một sampler có hot share đúng 80% vẫn có thể luôn chọn **một** hot key do bug. Nên đo:

- Số hot ranks khác nhau sau N draws.
- Distribution trong hot ranks.
- Top rank hit fractions.
- Tail unique count.
- Reuse distance.
- Changes across phase boundaries.

**Không dựa vào một test tỷ lệ nhóm duy nhất** để tuyên bố workload realistic.

### 25.4. Test size ↔ popularity

Khi seed dataset, mỗi `rank` có một `expectedSize` cố định. Một test nên:

```text
Generate 100.000 requests
Look up sizeByRank[rank]
Compute:
  mean bytes per unique key
  mean bytes per request
  p50/p90/p99 payload bytes per request
  top 200 traffic share and total bytes share
Compare with target distribution and source measurements
```

Nếu sample key distribution đúng nhưng size distribution theo traffic sai, benchmark có thể đánh giá sai Redis bandwidth/CPU và JVM GC.

### 25.5. Test request generator không rò keys vào metrics

Với k6, `tags` nên chỉ gồm route template/traffic class/cohort đã giới hạn, không dùng `id`/rank/query text. Với server, dùng Micrometer `SimpleMeterRegistry` và thực hiện 1.000 distinct keys, assert số meters không tăng theo keys. **Một kịch bản load test làm telemetry sập cũng là kịch bản không đáng tin.**

## 26. Integration test: môi trường giống production ở các chiều quan trọng

### 26.1. Topology

Một môi trường đại diện có thể gồm:

```text
Load generators
    ↓
Ingress / API gateway / auth test
    ↓
N Spring Boot JVMs with Caffeine L1
    ↓
Redis Cluster / Sentinel / topology tương tự production
    ↓
PostgreSQL primary + read replicas (nếu production dùng)
```

Không nhất thiết sao chép **100% số pods** nếu ngân sách giới hạn, nhưng phải biết sai lệch topology:

- Một JVM benchmark không phát hiện multi-JVM cold-start duplicate work.
- Redis standalone không tái hiện Redis Cluster hash-slot/hot-shard/failover.
- PostgreSQL mock không tái hiện query plan/index/connection pool.
- In-memory Redis fake không chứng minh serializer/network/eviction thực.

### 26.2. Mock có chỗ dùng nhưng không thay integration load test

Unit test với fake repositories hữu ích để test:

- TTL/cache key/version/invalidation logic.
- Deterministic races.
- Error fallback.
- Source gate concurrency.

Nhưng để đo throughput/capacity/Redis p99, cần các components thật hoặc môi trường có behavior đủ tương đương. Một mock trả value trong 1ms không đại diện DB p99 40ms.

### 26.3. Khởi tạo DB index/statistics

Seed 2 triệu records chưa đủ. Query planner cần indexes và statistics tương tự production; skewed key popularity có thể ảnh hưởng buffer cache/IO. Test quá nhỏ khiến toàn bộ DB working set vừa RAM, giảm miss cost và tạo kết luận sai.

Ghi DB version, schema/index, data volume, connection pool, replica lag và background workload.

### 26.4. Redis persistence/eviction settings

Test Redis phải ghi:

```text
Redis version / mode
maxmemory / maxmemory-policy
RDB/AOF persistence settings
replication/read preference
network latency/bandwidth
TLS/compression/serializer
connection pool
```

Nếu production Redis có eviction theo `allkeys-lru` hoặc policy khác, test với `noeviction` và keyspace nhỏ sẽ trả memory/hit rate khác. **Không khẳng định một policy tốt hơn nếu chưa đo cùng workload**.

### 26.5. Clock/time semantics

TTL Redis và Caffeine có semantics thời gian khác nhau. Clock skew, replica lag và refresh times có thể ảnh hưởng freshness. Với deterministic logic tests, inject clock/ticker thích hợp; với load test thời gian thực, theo dõi clocks và load phases.

### 26.6. Network topology và TLS

Redis trên localhost có p99 khác Redis qua AZ/network hop. Test cần xem:

- Same AZ vs cross-AZ latency.
- TLS handshake/connection reuse.
- Packet loss/network jitter.
- Serialization overhead, compression.
- Proxy/load balancer queueing.

Một throughput claim từ local Redis container không tự áp vào production cross-region.

## 27. Ma trận kịch bản tải và sự cố

| Kịch bản | Cách dựng | Điều cần chứng minh |
| --- | --- | --- |
| Uniform baseline | Uniform IDs, same sized values | Baseline cho so sánh |
| Hot-tail realistic | 2% hot nhận 80% requests | Hit/locality, Redis/source load |
| Zipf-like | Fit rank popularity từ telemetry | Gradient top ranks và long tail |
| Hot set shift | Đảo rank theo campaign | Cache adaptation và miss spike |
| Size heterogeneity | Key sizes 0,5–120 KiB theo cohorts | Memory/bandwidth/p99 |
| Popularity–size correlation | Hot group size phân bố riêng | Request-weighted bytes |
| Multi-tenant skew | Một cohort sinh phần lớn RPS | Fairness/isolation/eviction |
| Cold L1/warm Redis | Roll JVMs mới, giữ L2 | Local warm cost và Redis QPS |
| Cold L1/cold Redis | Reset caches test | Origin stampede/bulkhead |
| Redis near maxmemory | Fill tới operating threshold | Eviction/thrashing |
| TTL wave | Warm nhiều keys gần cùng lúc | Expiry storm, jitter |
| Write churn | Updates/version bumps liên tục | Invalidation/hit/correctness |
| Negative lookups | Nonexistent IDs có tỷ lệ riêng | Source negative-cache policy |
| Distinct key burst | 5.000 cold keys đồng thời | Global source gate |
| Single hot key burst | 500 concurrent reads P42 | Per-key single-flight |
| Redis transport timeout | Tắt network ở test env | Fallback/circuit/retry budget |
| Source slowdown | Inject DB/query latency | Queue wait, p99, backpressure |
| Redis failover | Controlled promotion | Client recovery/replica freshness |
| Invalidation event lag | Delay event bus | Stale reads / reconciliation |
| Loader/writer race | Latches around v7/v8 | Không resurrect stale |
| Mixed schema deploy | v2/v3 serializers | Decode errors, namespace warm |
| 1→N JVM rollout | Restart subset theo đợt | Cold starts không nhân DB load |
| Long soak | Chạy qua nhiều TTL cycles | Memory/GC/leaks/churn |
| Overload ramp | Tăng offered rate qua capacity | Admission control/503 vs meltdown |
| Security permission revoke | Revoke synthetic ACL | Không serve ALLOW stale |
| Recovery warmup | Redis trở lại, staged preload | Source headroom, p99 ổn định |

### 27.1. Không chạy fault injection phá hủy tùy tiện

Redis failover, DB pause hoặc cache flush có thể ảnh hưởng dịch vụ khác. Thực hiện trên **dedicated staging/test topology** hoặc synthetic canary với blast radius, rollback, quotas và audit đã xác nhận. Không `FLUSHALL` Redis dùng chung để có “cold start”.

### 27.2. Mỗi kịch bản có kiểm tra tính đúng đắn

Không kết luận “PASS” chỉ vì `RPS đạt`. Cần kiểm tra:

- Data version/sourceUpdatedAt trong contract.
- Tenant identity và authz boundary.
- Đúng status/body, không unauthorized ALLOW.
- Không cache lỗi nguồn như NOT_FOUND.
- Không stale fill sau invalidation.
- SLO latency/error budget theo phase.
- Redis/DB/heap không quá giới hạn.

### 27.3. Deterministic tests và statistical load tests bổ trợ nhau

Test latches xác nhận một race cụ thể; statistical load test xác nhận throughput/hot set/memory ở quy mô lớn. **Không loại bỏ lớp nào** khi hệ thống đòi correctness và reliability.

## 28. Workload test với nhiều tenant: tránh vừa sai key vừa sai kết quả

Một product `P42` trong tenant A và tenant B có thể là hai resources khác nhau dù cùng ID.

### 28.1. Test isolation

```text
tenantA / P42 → price 100 / version 8
tenantB / P42 → price 200 / version 3
```

Kịch bản gửi đồng thời:

- Read P42 với trusted tenant A auth.
- Read P42 với trusted tenant B auth.
- Invalidate product A.
- Đọc B và xác nhận không bị ảnh hưởng trái contract.

Không dùng `X-Tenant-ID` request header tự do để “giả lập tenant” trong production; trong test cần credentials/trusted context được fixture hóa.

### 28.2. Authorization khác cache data hit

Ngay cả khi Redis body đã cache hợp lệ, một user bị revoke không được đọc chỉ vì `@Cacheable` hit. Đo:

```text
authorization check on first read
authorization check on cache hit
revocation effective delay according to contract
unauthorized body returned = 0
```

### 28.3. Không thêm raw tenantId vào metrics labels

`tenant_id` có cardinality cao và có thể là thông tin nhạy cảm. Nếu cần fairness per tenant, dùng **bounded cohorts** trong Prometheus và sampled/secured analytics để drill down có mục tiêu; không dùng dynamic tenantId label mặc định.

### 28.4. Một tenant lớn có thể chiếm capacity

Giả sử enterprise tenant có 60% total requests và value sizes lớn. Kịch bản uniform tenants che:

- Redis hot shard.
- Cache evictions tác động tenants nhỏ.
- Source pool saturation.
- Unfair rate limits.
- Timeouts khác nhau theo cohort.

Gắn cohort size/tier trong data fixture, đo p99/hit/load theo bounded cohort. Nếu có hard per-tenant SLO, dùng data analytics được kiểm soát để đánh giá chính xác mà không nhân metric series vô hạn.

## 29. Test thay đổi cấu hình theo nhiều trục: tránh tổ hợp nổ

Giả sử cần xem:

```text
Caffeine size:    5k, 20k, 50k        (3)
Redis TTL:        30s, 60s, 120s      (3)
Traffic skew:     low, medium, high   (3)
Value size:       small, real, large  (3)
Pod count:        4, 12, 24           (3)
```

Full factorial cần:

\[
3^5=243\text{ runs}
\]

Nếu mỗi run 30 phút, đó là 121,5 giờ **chưa tính setup/restoration**. Không nhất thiết phải chạy mọi tổ hợp ngay.

### 29.1. Chọn chiến lược thực nghiệm

- **Baseline representative run** đầu tiên.
- **One-factor-at-a-time** cho khám phá cơ chế ban đầu (nhưng có thể bỏ sót tương tác).
- **Pairwise/fractional factorial** khi có nhiều chiều.
- **Focused interaction tests** cho known risks: size × skew × memory, TTL × write rate, pod count × cold start.
- **Stress envelope** cho worst credible production bursts.
- **Long soak** trên một vài cấu hình ứng viên.

Chọn từ production workload và SLO/risk matrix, không chỉ giảm số runs bằng cách bỏ mọi extreme.

### 29.2. Ghi rõ biến cố định và biến độc lập

Ví dụ so Caffeine `maximumSize`:

```text
Independent: maximumSize=5k/20k/50k
Fixed: TTL=60s, Redis TTL=120s,
       workload fixture=hot_tail_v1, target RPS=400,
       pods=12, DB seed/version identical
Measured: hit by tier, origin QPS, p99, heap, GC, evictions
```

Nếu TTL bị tăng cùng maximumSize, kết luận không còn chỉ nói về capacity.

### 29.3. Một kết quả p99 tốt nhưng nguồn gần bão hòa

Khi DB đang còn 5% CPU/pool headroom, p99 hiện tại có thể thấp nhưng một Redis outage sẽ làm hệ sập. Test cần có failure/recovery phases, không chỉ steady state với cache ấm.

## 30. Cách đọc kết quả khi dữ liệu có đuôi dài

Giả sử một load test synthetic với 12 JVM:

| Chỉ số | Uniform nhỏ | Hot-tail thực tế hơn | Long-tail stress |
| --- | ---: | ---: | ---: |
| Distinct keys | 10.000 | 200.000 | 1.000.000 |
| Payload p99 | 1 KiB | 96 KiB | 120 KiB |
| L1 hit | 96% | 72% | 28% |
| Redis conditional hit | 90% | 78% | 40% |
| Origin calls/s | 12 | 240 | 1.500 |
| API p99 | 18ms | 95ms | 480ms |
| Redis evictions/s | 0 | 400 | 2.500 |
| JVM GC p99 pause | 3ms | 12ms | 65ms |

**Bảng minh họa để tập đọc kết quả**, không phải kết quả benchmark đã chạy hay các số suy ra duy nhất từ mô hình. Không có RPS/traffic mix và source-call semantics đầy đủ để tự tính chính xác bảng; những values chỉ thể hiện sự khác biệt có thể xảy ra.

### 30.1. Vì sao L1 hit cao trong uniform nhỏ?

Working set có thể vừa Caffeine, được warm đầy và gần như không có churn. Nó không chứng minh `maximumSize` đủ cho production 200.000 unique keys.

### 30.2. Vì sao Redis hit vẫn cao nhưng origin loads tăng?

Nếu có nhiều request L1 miss và Redis conditional hit = 78%, phần 22% còn lại có thể xuống nguồn. **Hit rate vẫn cần absolute miss QPS**. Nếu long-tail stress có 1.500 origin calls/s và DB chỉ chịu 800/s, cần backpressure/admission hơn là tăng TTL bừa bãi.

### 30.3. Vì sao payload p99 lớn quan trọng?

Khi payload lớn trùng hot reads hoặc source fallback:

- Redis client bandwidth tăng.
- Deserialize và response encode làm CPU/GC tăng.
- Các requests chiếm memory/buffers lâu hơn.
- Cache resident bytes vượt budget nhanh hơn số entries gợi ý.

Kiểm tra **bytes per request** và correlation với hot keys trước khi quy lỗi cho Redis server.

### 30.4. Có nên tăng Caffeine maximumSize?

Có thể cải thiện nếu GC/heap còn headroom và eviction miss gây nguồn QPS. Nhưng `maximumSize` tăng có thể làm JVM RSS/GC cao, nhất là large DTOs. So sánh nhiều cấu hình trong cùng workload và freshness contract.

### 30.5. Có nên thay Redis?

Không kết luận chỉ vì Redis p99 cao. Tách:

- Redis server CPU/memory/network.
- Connection-pool wait ở client.
- Hot shard/cluster routing.
- Payload size/serializer cost.
- Application thread/GC.
- Source DB fallback p99.

Nguyên nhân khác nhau cần biện pháp khác nhau; load test có metrics từng tầng sẽ giúp xác định.

## 31. Báo cáo test: một mẫu đủ để người khác tái lập

Một báo cáo nên có:

```text
RUN ID:
  test-id: ...
  date/time (UTC): ...
  owner: ...
  git commit / binary version: ...
  config hash: ...

ENVIRONMENT:
  JVM/CPU/RAM/heap: ...
  replicas / autoscaling: ...
  Redis topology/version/memory policy: ...
  DB version/index/data volume: ...
  network topology/TLS: ...
  load generators and resources: ...

WORKLOAD:
  measurement window: ...
  source of distribution observations: ...
  keyspace count: ...
  popularity model: Zipf(s=...) / empirical / hot-tail(...)
  hot-set share: ...
  unique keys per window: ...
  value bytes p50/p90/p95/p99 and weighted mean: ...
  key bytes distribution: ...
  tenant cohorts and read/write/negative ratio: ...
  TTL/invalidation/write rate: ...
  time-of-day/burst/hot-set shift: ...
  seed and fixture checksum: ...

LOAD:
  closed-loop/open-loop: ...
  offered schedule: ...
  achieved RPS: ...
  dropped scheduled iterations: ...
  clients/VUs: ...
  generator CPU/network: ...

PHASE RESULTS:
  cold p50/p95/p99: ...
  warming p50/p95/p99: ...
  steady p50/p95/p99: ...
  peak/soak/failure/recovery p99: ...
  HTTP statuses and timeouts: ...
  L1 hit/miss by phase: ...
  L2 conditional hit/miss by phase: ...
  logical source avoidance: ...
  source calls/s and DB p99/pool wait: ...
  Redis p99/memory/evictions: ...
  JVM heap/RSS/GC: ...
  stale/version/security assertions: ...

COMPARISON:
  baseline run: ...
  variant: ...
  repeated trials: ...
  variability/uncertainty: ...
  observed bottleneck: ...
  config tradeoffs: ...
  limitations: ...
  go/no-go recommendation: ...
```

### 31.1. Không báo một p99 duy nhất cho nhiều phases khác nhau

Với 3 phút cold, 10 phút steady và 2 phút failover, một p99 của toàn run có thể không tương ứng bất kỳ chế độ phục vụ nào. Báo p99 **theo phase**, kèm user-facing SLO ở toàn bộ run nếu business cần.

### 31.2. Nguồn dữ liệu của mỗi metric

Ghi `API p99` từ load generator hay từ server histogram, `source QPS` từ app wrapper hay DB exporter, `cache hit` từ Caffeine hay Spring. Hai nguồn có sampling/time windows khác nhau có thể khác; đừng trộn mà không chú thích.

### 31.3. Dataset checksum không nên là credential

Checksum cho synthetic fixture để phát hiện drift giúp reproducibility. Không bao gồm secret keys/tokens trong report; không tự dump Redis snapshots chứa customer data để làm bằng chứng benchmark.

### 31.4. Các giả định và giới hạn phải được nêu

Ví dụ:

```text
Limitations:
  - Production has 1000 tenants, fixture has 50 synthetic cohorts.
  - Redis test cluster has fewer shards than production.
  - Write pattern simulated at 5% based on one sampled day.
  - This run did not include region failover.
  - Distribution of payload sizes was estimated from sample.
```

**Có giới hạn rõ ràng tốt hơn kết luận quá mức.** Mục tiêu của báo cáo là giúp quyết định cache capacity/reliability có cơ sở.

## 32. Runbook khi bài đo tải làm nguồn dữ liệu quá tải

**Bước 1 — Dừng theo stop criteria.** Nếu DB latency/pool wait, error rate hoặc Redis command queues vượt ngưỡng, giảm/stop offered load trong môi trường test; không cố đạt target RPS bằng mọi giá.

**Bước 2 — Kiểm tra generator.** Target có đạt actual không, `dropped_iterations`/timeouts/network từ client ra sao?

**Bước 3 — Xác minh kịch bản.** Có chọn nhầm nhiều unique IDs khiến hot share nhỏ hơn mục tiêu? Có seed DB không đủ nên toàn 404?

**Bước 4 — Tách cache layers.** L1 hits, Redis hits, miss reasons, source QPS và serializer errors có gì thay đổi?

**Bước 5 — Kiểm tra source headroom.** DB active queries, pool wait, CPU/IO, max connections, replicas, query plans.

**Bước 6 — Xem retry amplification.** Redis timeout có bị map thành cache miss rồi retry DB không? Có nested retries client/gateway/loader không?

**Bước 7 — Xem memory và value sizes.** Redis maxmemory/evictions, Caffeine heap/GC, p99 payload bytes, network buffers.

**Bước 8 — Xem TTL/invalidation wave.** Keys có đồng loạt expired hoặc bị evict sau writes không? Có versioned fill/race làm source load lặp?

**Bước 9 — Bảo vệ correctness.** Không tự dùng stale ALLOW/price/inventory chỉ để nâng throughput; source/transaction gate theo data class.

**Bước 10 — Hạ tải bằng controls phù hợp.** Kill switch warm, source bulkhead, bounded queue, admission/backpressure và controlled 503 nếu contract cho phép.

**Bước 11 — Thu thập bằng chứng.** Ghi run ID, generator offered/achieved, errors, metrics và source configuration; tránh dump raw cache keys/PII.

**Bước 12 — Thử lại sau khi sửa nguyên nhân.** Dùng cùng fixture/seed/phase và báo delta; giữ một run baseline để so đúng.

### 32.1. Không “sửa” load test bằng cách warm toàn bộ keyspace

Prewarm hết dataset có thể giảm source misses, nhưng bạn không còn đo cold/realistic behavior và có thể mất năng lực hồi phục sau outage. Đặt prewarm như **một phase riêng được báo cáo**, không tráo nó vào baseline.

### 32.2. Không `FLUSHALL` Redis shared để reset môi trường

Nếu cần cache cold, dùng dedicated Redis test instance/namespace có chủ đích, drop theo scope sau khi đánh giá nguồn load. `FLUSHALL` trên shared Redis có thể ảnh hưởng services khác, gây outage và vi phạm quyền sở hữu.

### 32.3. Khi source còn khỏe nhưng generator báo dropped

Vấn đề có thể ở client VU pool/CPU/network hoặc script sampler quá nặng. Không kết luận server không chịu nổi 400/s nếu generator chỉ gửi được 250/s; đo client resource, preAllocatedVUs, latency và actual ingress.

### 32.4. Khi hit rate rất cao nhưng p99 xấu

Kiểm tra small tail source misses, large hot payloads, Redis client pool waits, GC, lock contention và slow network. Một p99 có thể bị chi phối bởi 1% requests chậm nhất dù 99% còn lại hit local.

## 33. Checklist trước, trong và sau load test

### 33.1. Trước test

- [ ] **Phạm vi:** Đúng service/module, environment có quyền và blast radius?
- [ ] **Workload evidence:** Có observation window, sampling method và distribution fit?
- [ ] **Keys:** Keyspace cardinality, hot/tail shares, scope/tenant/locale đúng?
- [ ] **Payload:** Size p50/p90/p95/p99 và request-weighted mean có bằng chứng?
- [ ] **Correlation:** Popularity–size–tenant–write–time được giữ ở mức cần thiết?
- [ ] **Fixture:** Source records đã seed, DB indexes/statistics phù hợp?
- [ ] **Sampler:** Test hot share/distinct/size CDF pass bằng seed cố định?
- [ ] **Arrival:** Open/closed-loop chọn đúng mục tiêu, VU/generator đủ tải?
- [ ] **Cache state:** Cold/warm/reset procedure rõ, không warm lén?
- [ ] **Topology:** N JVM, Redis mode, network, serializer và TTL gần production?
- [ ] **Instrumentation:** API/source/Redis/GC metrics đầy đủ và nhãn bounded?
- [ ] **Correctness:** Authz, tenant, stale/version, negative-cache assertions?
- [ ] **Source protection:** Rate/concurrency/queue/deadline và stop thresholds?
- [ ] **Privacy:** Synthetic data, không dùng raw customer secrets trong fixture?

### 33.2. Trong test

- [ ] So offered RPS với achieved RPS, `dropped_iterations` và generator capacity.
- [ ] Ghi p50/p95/p99 theo phase cùng lỗi/timeouts/status codes.
- [ ] Phân biệt L1 hit, Redis conditional hit và source calls.
- [ ] Theo dõi Redis memory/evictions/client p99, JVM GC và source pool wait.
- [ ] Kiểm tra TTL cycles, hot shifts, value size changes và writes.
- [ ] Kiểm tra consistency/scope/authorization, không chỉ latency.
- [ ] Giữ logs/traces sampling có giới hạn, không gắn mỗi key vào metric.
- [ ] Dừng nếu vượt source budget hoặc correctness/safety thresholds.

### 33.3. Sau test

- [ ] Tính lại histogram popularity/size mà script đã thực sự phát.
- [ ] Xác minh dataset/seed/checksum và cache startup state.
- [ ] So A/B trong cùng điều kiện, lặp runs và báo variance.
- [ ] Phân tích p99 và nguồn bottleneck theo phase.
- [ ] Báo hit/source QPS cùng absolute load, không chỉ %.
- [ ] Xác nhận không có stale/wrong-tenant/unauthorized results.
- [ ] Dọn test data theo scope có quyền, không đụng cache dùng chung.
- [ ] Lưu report và giới hạn; cập nhật model theo traffic thực.

## 34. Bài thực hành cuối: xây phép thử đầy đủ cho một API cache

### 34.1. Bối cảnh

Một SaaS catalog:

```text
Spring Boot: 12 JVMs, auto-scale peak 24
Caffeine L1 per JVM
Redis L2 shared Cluster
PostgreSQL source

Keys:
  2 triệu products trên nhiều tenant
  product ID, locale, tenant, version trong key
  public search result keys có filter/page

Traffic:
  4.000 reads/s peak
  5% updates/invalidations
  hot keys dịch chuyển theo campaign
  value sizes từ 0,4 KiB tới 256 KiB
```

### 34.2. Nhiệm vụ

1. Thu thập read/write RPS và key popularity bằng sampled telemetry/sketch; tránh Prometheus per-key labels.
2. Ước lượng unique keys theo 15 phút/1 giờ/1 ngày và hot-set share.
3. Xây `P(size | key group, tenant cohort, operation)` từ data được phép.
4. Tạo synthetic fixture với đúng schema/tenant/locale/version và DB indexes.
5. Test fixture checksum và sampler seed, CDF hot share và payload bytes.
6. Chạy baseline uniform, rồi hot-tail/Zipf-like và so kết quả.
7. Chạy cold L1 / warm L2 / both cold / both warm cùng source budget.
8. Dùng k6 open-loop với ramp/peak/burst, theo dõi dropped iterations.
9. Kiểm tra per-tier hit rates, origin QPS, query p99/pool wait.
10. Chạy payload-size correlation case: hot keys lớn vs nhỏ, kiểm tra network/GC.
11. Chạy TTL expiry sau 5 phút và so jitter-on/off trong freshness bound.
12. Chạy hot-key burst và distinct cold-key burst để test single-flight/bulkhead.
13. Chạy write/invalidate phase; assert sourceVersion/tenant/authorization đúng.
14. Chạy rolling restart một phần JVMs và Redis failover test có kiểm soát.
15. Chạy soak nhiều chu kỳ TTL, ghi memory/evictions/GC.
16. So tối thiểu hai cấu hình capacity trong cùng workload, tránh đổi TTL cùng lúc nếu chưa có mục tiêu.
17. Tổng hợp tradeoffs: p99, throughput, error, memory, source QPS, stale rejects, cost.
18. Viết báo cáo đủ seed/fixture/env/limits để người khác tái lập.

### 34.3. Ma trận nghiệm thu

| Nội dung | Điều kiện đạt |
| --- | --- |
| Workload realism | Phân bố popularity, size, operation, tenant/time phù hợp dữ liệu mẫu |
| Reproducibility | Seed/config/fixture checksum được lưu |
| Generator health | Achieved RPS khớp offered trong tolerance, drops được giải thích |
| Key correctness | Cache keys chứa scope đầy đủ, không collision |
| Source fixture | Mọi expected 200 IDs tồn tại, negative keys có tỷ lệ chủ đích |
| Latency | p95/p99 theo phase và HTTP failures được báo |
| Caffeine L1 | Hits/misses/eviction/heap trong budget |
| Redis L2 | Conditional hits, p99, memory/network và errors trong budget |
| Origin | Source reads/s, DB pool wait/CPU và retry rates được bảo vệ |
| TTL | Test chạy qua expiry wave và không vượt hard freshness |
| Writes | Invalidation/version constraints đúng dưới read concurrency |
| Single-flight | Hot-key burst không làm loads trùng vượt policy |
| Multi-JVM | Cold rollout không gây nguồn quá tải |
| Security | Không trả body sai tenant hoặc stale ALLOW |
| Telemetry | Không gắn raw IDs/keys vào high-cardinality metrics |
| Comparison | A/B trong cùng conditions, có variance/limits |
| Reporting | Có go/no-go và những rủi ro chưa chứng minh |

### 34.4. Go/no-go không dựa một con số

Một configuration được chọn chỉ khi:

1. Latency và error SLO đạt ở workload realistic/peak cần thiết.
2. Source capacity có headroom và fault recovery an toàn.
3. Redis/Caffeine memory, GC và eviction budgets đạt.
4. Data freshness/invalidation/security correctness được chứng minh theo contract.
5. Chi phí và khả năng vận hành chấp nhận được.

**Hit rate đẹp chỉ là tín hiệu, không phải kết luận.** Một cache có hit 99% nhưng thỉnh thoảng trả sai quyền hoặc đẩy DB vượt công suất khi Redis failover là một thiết kế thất bại.

## 35. Những sai lầm thường gặp

**Sai lầm 1: “Mỗi key được chọn uniform là realistic.”** Production thường có hot keys và đuôi dài; cần fit/đo phân bố thay vì mặc định uniform.

**Sai lầm 2: “Test 10.000 keys đủ cho production 2 triệu keys.”** Working set, distinct keys và eviction pressure có thể khác hẳn.

**Sai lầm 3: “Warm toàn bộ dữ liệu trước test là trung thực.”** Nó che cold misses, warm-up cost và recovery stampede.

**Sai lầm 4: “Đọc ngẫu nhiên UUID không tồn tại là stress cache tốt.”** Có thể chỉ stress DB negative lookups và không đo hit ratio của dữ liệu có thật.

**Sai lầm 5: “p50 value size đại diện chi phí memory và network.”** Đuôi size p99 lớn và mean request-weighted bytes có thể chi phối chi phí.

**Sai lầm 6: “Size và popularity luôn độc lập.”** Hot products có thể chứa dữ liệu lớn, làm bandwidth/GC tail khác phân phối độc lập.

**Sai lầm 7: “Giữ tổng average RPS là đủ.”** Burst, peak-to-average, diurnal cycle và event clustering ảnh hưởng concurrency/p99.

**Sai lầm 8: “Hot set không thay nên hit rate steady phản ánh mọi thời điểm.”** Promotion/rank shifts có thể làm cache lạnh lại theo một nhóm mới.

**Sai lầm 9: “Một Zipf s=1 áp dụng cho mọi hệ.”** Hệ số và khả năng fit phải dựa vào observed data, không là giá trị universal.

**Sai lầm 10: “CDF sampler đúng công thức thì generator đủ nhanh.”** Linear scan qua 1 triệu ranks cho mỗi request có thể làm client trở thành bottleneck.

**Sai lầm 11: “Seed cố định luôn tạo cùng wall-clock schedule.”** Parallel VUs, drops, arrival scheduling và network vẫn thay đổi thực thi; seed chủ yếu giúp tái lập lựa chọn.

**Sai lầm 12: “Các keys cùng resource ID có thể gộp qua tenants/locales.”** Điều đó làm hit rate giả và tạo rủi ro cross-tenant.

**Sai lầm 13: “Payload 100 KiB toàn ký tự A tương đương JSON production 100 KiB.”** Compression và parser structure có thể hoàn toàn khác.

**Sai lầm 14: “Serialized Redis bytes bằng Caffeine heap bytes.”** Java object graph/GC và Redis metadata/allocator có overhead khác nhau.

**Sai lầm 15: “maximumSize(20k) nghĩa heap không quá 20k KiB.”** Caffeine maximumSize chủ yếu giới hạn count; size và object overhead khác nhau.

**Sai lầm 16: “Random HTTP query strings không ảnh hưởng cache effectiveness.”** Unique queries thường bypass hoặc tạo keys khó reuse.

**Sai lầm 17: “Read-only test đủ cho price/inventory views có cập nhật.”** Writes, invalidation và sourceVersion có thể làm hit rate/consistency rất khác.

**Sai lầm 18: “Cache evict là chắc không stale fill.”** Loader v7 có thể put sau khi writer commit v8 nếu không có version guard.

**Sai lầm 19: “TTL dài hơn luôn là performance tốt hơn nên phải chọn.”** Nó có thể vi phạm freshness/security contract.

**Sai lầm 20: “expireAfterAccess tạo hard freshness limit.”** Hit thường xuyên có thể kéo dài entry nếu không có hard cap khác.

**Sai lầm 21: “Caffeine L1 và Redis L2 tự được Spring Cache nối với nhau.”** Cần implement/kiểm thử lookup/fill/invalidation thật.

**Sai lầm 22: “Spring `@Cacheable(sync=true)` phối hợp single-flight cho mọi JVM.”** Phạm vi phụ thuộc provider/instance; distributed stampede vẫn có thể xảy ra.

**Sai lầm 23: “Per-key single-flight bảo vệ DB trước 10.000 distinct keys.”** Cần global source gate/bulkhead.

**Sai lầm 24: “Origin QPS = số cache misses.”** Coalescing, fan-out queries, retries/refresh/warm làm chúng khác nhau.

**Sai lầm 25: “Hit rate 95% luôn đủ bất kể RPS.”** 20.000 RPS với 5% miss vẫn có 1.000 potential miss requests/s.

**Sai lầm 26: “Cộng L1 hit % + Redis hit % để có overall hit.”** Conditional denominators khác nhau; phải tính trên logical requests.

**Sai lầm 27: “Redis `keyspace_hits` là toàn bộ app cache hit.”** Là server-wide và không tính Caffeine L1.

**Sai lầm 28: “HTTP 404 do DB timeout là negative cache hợp lệ.”** Source error không xác nhận NOT_FOUND; cache 404 sai gây correctness incident.

**Sai lầm 29: “Cache hit chứng minh dữ liệu đúng và caller có quyền.”** Cache body có thể stale, sai tenant hoặc unauthorized.

**Sai lầm 30: “Closed-loop VU load luôn gửi đúng offered RPS khi server chậm.”** VUs chờ response nên arrival giảm; phải đo achieved RPS.

**Sai lầm 31: “Open-loop không bao giờ có coordinated omission.”** Client có thể drop/delay scheduled iterations hoặc chỉ báo latency hoàn thành.

**Sai lầm 32: “Chỉ cần p99 của HTTP 200 responses.”** Timeouts/5xx/dropped requests là một phần kết quả quan trọng.

**Sai lầm 33: “Average latency thấp nghĩa p99 tốt.”** Một phần nhỏ source misses/GC pauses có thể chi phối p99.

**Sai lầm 34: “Trung bình p99 của các pods là p99 cluster.”** Percentiles không aggregate tuyến tính.

**Sai lầm 35: “Load generator luôn không phải bottleneck.”** VU/CPU/network/response parsing có thể ngăn offered RPS đạt.

**Sai lầm 36: “Một benchmark 60 giây đủ kiểm tra TTL 300 giây.”** Phải chạy qua expiry cycles và soak để thấy wave/memory churn.

**Sai lầm 37: “Warm Redis chỉ là SET nên không tính source reads.”** Background warm consumes origin capacity, network và CPU.

**Sai lầm 38: “Rolling restart một JVM phản ánh cold start 24 JVM.”** Multi-instance duplicate loads, shards và connection pressure có thể tăng mạnh.

**Sai lầm 39: “Redis standalone local cho phép suy performance Redis Cluster cross-AZ.”** Network/failover/hash slots/replication khác nhau.

**Sai lầm 40: “Tăng DB pool connections luôn tăng throughput.”** Source có thể bị saturation/cost tăng; dùng bulkhead/queue/admission.

**Sai lầm 41: “Báo RPS target đủ, không cần achieved RPS.”** Dropped iterations và client bottleneck có thể làm test kém tải mà trông tốt.

**Sai lầm 42: “Một run A/B đủ kết luận.”** JIT, GC, checkpoint, noisy neighbors và variance đòi lặp/test controls.

**Sai lầm 43: “Không cần reset cache state giữa runs.”** Warm/cold khác nhau khiến so sánh sai.

**Sai lầm 44: “Thay TTL, size, serializer và autoscale cùng lúc vẫn giải thích được kết quả.”** Confounded variables không chỉ ra nguyên nhân.

**Sai lầm 45: “Top-K Prometheus per-key metrics không tốn bao nhiêu.”** Series per key vẫn được tạo/ingest trước truy vấn topk.

**Sai lầm 46: “Hash userId/key rồi dùng làm label là đã giảm cardinality/PII.”** Hash gần một-một giữ cardinality và có thể vẫn cho phép liên kết/khôi phục.

**Sai lầm 47: “Snapshot production đem test ở đâu cũng được.”** Có thể chứa PII, tokens, permissions và vi phạm quy trình bảo mật.

**Sai lầm 48: “Dữ liệu có TTL cũ được import lúc này thì coi như fresh.”** Copy/warm time khác source update time; phải giữ version/hard-age contract.

**Sai lầm 49: “Tăng hit rate là thắng dù stale price hoặc ALLOW sau revoke.”** Tính đúng đắn và authorization là điều kiện bắt buộc.

**Sai lầm 50: “Báo p99 một con số cho toàn cold/steady/recovery run.”** Các phases có behavior khác nhau; cần phân tích theo phase.

## 36. Câu hỏi tự kiểm tra

**Câu 1.** Vì sao phân bố uniform trên cache keys có thể tạo kết quả không đại diện production?

*Đáp án gợi ý:* Nó bỏ locality/hot-set/tail skew và có thể làm hit rate, eviction và source load khác thực tế.

**Câu 2.** Zipf-like distribution mô tả điều gì?

*Đáp án gợi ý:* Xác suất theo rank `i^{-s}` đã chuẩn hóa; vài ranks đầu có xác suất lớn hơn ranks ở đuôi, mức skew theo `s`.

**Câu 3.** Một “80/20 workload” có phải định luật mọi hệ thống không?

*Đáp án gợi ý:* Không; phải đo actual hot traffic share và size of hot set.

**Câu 4.** Vì sao hot set cần thay đổi theo thời gian trong một số benchmark?

*Đáp án gợi ý:* Campaign/seasonality làm keys hot đổi; cache phải thích nghi, có warming/miss/eviction cost.

**Câu 5.** Với 90% unique keys 1 KiB và 10% 100 KiB, mean size theo key là bao nhiêu?

*Đáp án gợi ý:* 10,9 KiB/key.

**Câu 6.** Nếu 70% reads vào keys 100 KiB, mean request-weighted size trong ví dụ là bao nhiêu?

*Đáp án gợi ý:* 70,3 KiB/read; khác xa mean size theo key.

**Câu 7.** Tại sao size nên gắn với resource key thay vì lấy random mỗi request?

*Đáp án gợi ý:* Cùng value không tự đổi kích thước khi không có source update/version; random mỗi request phá cache/data semantics.

**Câu 8.** Vì sao JSON 100 KiB toàn chữ A không đại diện payload 100 KiB production?

*Đáp án gợi ý:* Compression ratio, nested structure, field count/encoding và parser allocation khác.

**Câu 9.** `Caffeine.maximumSize` có giới hạn memory theo bytes chính xác không?

*Đáp án gợi ý:* Không; theo entry count/eviction policy, Java heap phụ thuộc object graph/overhead.

**Câu 10.** Redis serialized bytes và JVM heap bytes có bằng nhau không?

*Đáp án gợi ý:* Không; Redis metadata/allocator, key bytes và Java object overhead khác nhau.

**Câu 11.** Open-loop khác closed-loop như thế nào?

*Đáp án gợi ý:* Open-loop đặt arrival schedule độc lập response; closed-loop VUs chờ response rồi phát tiếp, nên offered load có thể giảm khi chậm.

**Câu 12.** Coordinated omission gây vấn đề gì?

*Đáp án gợi ý:* Các requests đáng lẽ đến trong thời gian hệ bận không được đo đúng, làm tail latency/overload bị báo thấp.

**Câu 13.** Với k6 arrival-rate, vì sao cần xem `dropped_iterations`?

*Đáp án gợi ý:* Khi thiếu VUs/generator capacity, scheduled iterations không chạy và achieved load thấp hơn target.

**Câu 14.** Seed cố định bảo đảm điều gì và không bảo đảm điều gì?

*Đáp án gợi ý:* Giúp tái lập dataset/key sampling theo định nghĩa; không bảo đảm network, scheduling hay wall-clock arrival giống hệt các runs.

**Câu 15.** Vì sao load generator cũng cần CPU/network metrics?

*Đáp án gợi ý:* Nó có thể nghẽn trước server, khiến benchmark không tạo đủ tải.

**Câu 16.** Nếu 4.000 cacheable reads/s và 90% effective hit, số miss requests/s gần đúng?

*Đáp án gợi ý:* Khoảng 400/s; source calls thực cần đo vì coalescing/fan-out/retries.

**Câu 17.** Nếu L1 hit 7.000/10.000 và Redis hit 2.400 trên 3.000 L1 misses, effective source avoidance là bao nhiêu?

*Đáp án gợi ý:* (7.000 + 2.400) / 10.000 = 94%, với giả định remaining requests cần source.

**Câu 18.** Có nên cộng 70% L1 hit + 80% Redis conditional hit không?

*Đáp án gợi ý:* Không; mẫu số của Redis conditional là L1 misses, cần quy về logical requests.

**Câu 19.** Vì sao origin QPS có thể cao hơn số cache misses?

*Đáp án gợi ý:* Query fan-out, retries, refresh/warm-up và uncached requests; cũng có thể thấp hơn do single-flight.

**Câu 20.** Cần đo những gì khi TTL cùng hết sau prewarm?

*Đáp án gợi ý:* Expiry/misses, origin QPS, loader concurrency, DB pool wait, Redis p99 và API p99/errors.

**Câu 21.** Per-key single-flight có đủ bảo vệ nguồn khi 10.000 distinct keys đồng loạt miss?

*Đáp án gợi ý:* Không; cần global concurrency/rate limit, bounded queue và retries.

**Câu 22.** Dữ liệu nào không được stale để tăng hit rate?

*Đáp án gợi ý:* Những loại có contract strong như permission ALLOW sau revoke, giá chốt đơn, inventory commit và security-sensitive actions nếu không có source gate.

**Câu 23.** Vì sao cần viết cache validator/tenant check trong load correctness assertions?

*Đáp án gợi ý:* Cache hit cao có thể che cross-tenant leakage hoặc version stale; tốc độ không chứng minh an toàn.

**Câu 24.** Vì sao benchmark với một JVM không đủ cho Caffeine+Redis nhiều instance?

*Đáp án gợi ý:* Local L1 copies, duplicate loads, rolling cold starts, invalidation fan-out và shared Redis contention khác.

**Câu 25.** Khi so cấu hình cache A/B, phải giữ gì ổn định?

*Đáp án gợi ý:* Dataset/seed, workload profile, source/topology, cache startup state, auth/serializer, rate, phases và môi trường; lặp runs.

**Câu 26.** Hit rate 99%, API p99 vẫn 500ms: nên xem gì?

*Đáp án gợi ý:* Slow 1% misses, DB/pool wait, Redis client latency, large payloads, GC, network, timeouts và retries.

**Câu 27.** Vì sao một test 60 giây không đủ cho TTL 300 giây?

*Đáp án gợi ý:* Nó chưa chạy qua expiry wave; cần test qua nhiều TTL cycles và soak.

**Câu 28.** Vì sao không thêm `cache_key` vào Prometheus label để đo top hot keys?

*Đáp án gợi ý:* Tạo high-cardinality series/ingest và rủi ro privacy; dùng bounded sketch/analytics/traces có quyền truy cập.

**Câu 29.** Khi load test không đạt target RPS nhưng API p99 thấp, kết luận gì?

*Đáp án gợi ý:* Chưa chứng minh capacity ở target; cần kiểm tra generator drops/VUs/CPU/network và actual ingress.

**Câu 30.** Một bài đo tải cache thực tế phải đạt đồng thời những tiêu chí nào?

*Đáp án gợi ý:* Workload model phản ánh popularity/size/correlation/time/tenant, đạt offered load xác minh được, latency/error/source capacity/memory trong budgets, correctness/freshness/authorization PASS, và report tái lập được.

## Ghi nhớ

**Đo tải cache chỉ có giá trị khi workload giống những chiều quyết định hành vi của cache.** Không chỉ kiểm tra RPS hay một tập 10.000 keys uniform đã warm: hãy xác định **phân bố popularities (hot set, long tail, Zipf-like nếu khớp), distinct keys, temporal hot shifts, read/write mix, TTL/eviction, tenant/session scope và phân bố kích thước dữ liệu**. Kích thước theo key khác kích thước **theo request**; sự tương quan giữa size và popularity có thể quyết định Redis bandwidth, Caffeine heap, GC và p99.

**Thiết kế test có thể tái lập:** thu thập thống kê an toàn, tạo synthetic fixture có source records/version/size thật, kiểm thử sampler, ghi seed và checksum. Dùng **open-loop** khi cần giữ offered arrival rate độc lập server latency, theo dõi **achieved RPS, dropped iterations, generator health** và coordinated omission; phân tách **cold, warm, steady, burst, soak, failover và recovery** để tránh một p99 gộp che các hành vi khác nhau. Kết hợp statistical load test với deterministic race/fault tests.

Trong **DATA_CACHING**, đo **L1 Caffeine hit, Redis conditional hit, logical source avoidance và origin calls thực** theo đúng mẫu số. Quan sát API p95/p99, Redis/DB p99, memory, eviction, payload bytes, source headroom và refresh/warm load. **Không tối ưu hit rate bằng cách nới TTL vượt freshness contract hoặc bỏ tenant/authz**. Dùng metrics labels theo cache region/tier/outcome ít giá trị, còn hot-key analysis ở sketch/logs/traces có giới hạn. Một thiết kế chỉ đạt khi **nhanh hơn với dữ liệu đúng, có headroom và có thể phục hồi trước traffic thực tế**.
