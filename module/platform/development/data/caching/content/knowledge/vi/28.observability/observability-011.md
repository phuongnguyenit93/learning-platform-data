# Xây bảng theo dõi cho trạng thái bình thường, cache lạnh và sự cố

## 1. Vì sao cache cần một dashboard phân biệt ba trạng thái?

Trong chương **Quan sát hệ thống** của module **DATA_CACHING**, mục tiêu của caching là giảm độ trễ và tải nguồn dữ liệu mà vẫn giữ **tính đúng đắn, độ mới và dung lượng**. Một con số `cache hit ratio = 98%` chưa trả lời được người dùng có đang nhận dữ liệu đúng không, database có đang quá tải không, hoặc Redis failover có khiến cả cụm application đồng thời fallback xuống nguồn hay không.

Dashboard hữu ích phải cho phép người vận hành trả lời ba nhóm câu hỏi khác nhau:

1. **Trạng thái bình thường (steady state):** cache có thật giảm latency/source load, giữ đúng freshness budget, không gây memory pressure hoặc làm sai kết quả?
2. **Cache lạnh (cold cache/warm-up):** sau deploy, restart, scale-out, TTL wave hoặc purge, hệ mất bao lâu để đạt trạng thái ổn định? Tải nguồn tăng đến đâu? Có stampede không?
3. **Sự cố (incident/degraded mode):** Redis timeout, Caffeine eviction, event invalidation chậm, nguồn DB lỗi hoặc dữ liệu stale có biểu hiện gì? Cần khoanh vùng tầng nào, xử lý gì trước?

Một dashboard chỉ đẹp ở trạng thái bình thường nhưng không cho thấy **chuyển tiếp giữa các trạng thái** sẽ làm chậm phát hiện và xử lý sự cố. Ngược lại, chỉ cảnh báo cache miss cũng gây nhiều false alarms khi rolling deployment hợp lệ.

### 1.1. Hệ thống xuyên suốt bài

Một API catalog Spring Boot chạy trên 8 pods có:

- **Caffeine L1** trên mỗi pod, cache `ProductCard` và `QueryPage`.
- **Redis L2** được nhiều pods sử dụng chung; Redis có thể là standalone/Sentinel/Cluster tùy deployment.
- **PostgreSQL** hoặc search index làm nguồn chân lý cho đọc thông tin.
- Domain event/transactional outbox để invalidation sau thay đổi nghiệp vụ.
- Một số public endpoints có browser/CDN HTTP caching phía trước ứng dụng.

Client có thể gọi:

~~~http
GET /api/products/P123
GET /api/products?category=ssd&sort=price_asc&page=1
~~~

Đường đọc ví dụ:

~~~mermaid
flowchart TD
    U["Client / CDN"] --> A["Spring Boot API"]
    A --> L1{"Caffeine L1"}
    L1 -->|Hit, scope/freshness OK| R["Response"]
    L1 -->|Miss/expired| L2{"Redis L2"}
    L2 -->|Hit, valid| L1
    L2 -->|Miss| SRC["Source load: DB/search"]
    L2 -->|Error/timeout| F["Bounded fallback / safe error"]
    SRC --> PUT["Validate version/scope, write L2/L1"]
    PUT --> R
    F --> SRC
    F --> R
~~~

Mũi tên `F → SRC` chỉ **fallback khi policy và source budget cho phép**, không phải mọi lỗi đều phải query DB. Nếu quyền, giá giao dịch hoặc tồn kho phải được xác minh từ nguồn đáng tin, cache chỉ là hint chứ không có quyền quyết định.

### 1.2. Dashboard phải phục vụ người nào?

| Vai trò | Quyết định cần đưa ra | Các tín hiệu cần |
| --- | --- | --- |
| Backend engineer | Tối ưu key/TTL/serialization/query loader | Hit/miss theo region, load p95, key cardinality, GC |
| SRE/on-call | Khoanh vùng sự cố, giảm blast radius | API SLO, Redis state/timeouts, DB overload, failover, fallback rate |
| Product owner | Có đang phục vụ sai giá/thiếu sản phẩm? | Freshness age, domain mismatch, wrong-order/visibility probes |
| Database owner | Cache có giảm tải DB hay tạo burst? | DB QPS, concurrency, pool saturation, batch size, retry load |
| Security owner | Có sai scope hoặc stale authorization? | Tenant/role scope mismatch, revoked-value probes, incident evidence |

Một bảng dùng chung có thể dẫn tới mất tập trung. Ta thiết kế **một trang tổng quan + ba dashboard chế độ** với liên kết drill-down.

### 1.3. Những điều không nên giả định

- Redis `keyspace_hits` không phải hit rate riêng ứng dụng: đó thường là counter theo Redis instance, có thể bị nhiều workloads chia sẻ.
- Caffeine L1 hit ratio là tỷ lệ trên **các lookups thực tế đi qua L1**, không đồng nghĩa tỷ lệ của tất cả HTTP requests.
- Một cache hit có thể trả stale value vượt budget, sai tenant hoặc sai query membership.
- Redis key eviction/expiration có thể diễn ra độc lập với Spring Cache `@CacheEvict`.
- Một HTTP request có thể cần nhiều cache keys, có cache stampede retry hoặc batch DB calls, nên không thể mặc định `one request = one lookup = one source query`.

## 2. Đặt SLI/SLO đúng: người dùng, nguồn, freshness và capacity

Trước khi vẽ panel, hãy viết **Service Level Indicators (SLIs)** và mục tiêu phù hợp use case. Ví dụ các numbers bên dưới là **giả định của bài thực hành**, phải được chủ hệ thống điều chỉnh theo hợp đồng thật.

| Lĩnh vực | SLI đề xuất | Mục tiêu minh họa | Ghi chú |
| --- | --- | --- | --- |
| API latency | Tỷ lệ requests thành công có latency ≤ 150 ms | ≥ 99% trên cửa sổ dài được chốt | Prefer success-rate threshold cho alert theo error budget |
| API p95/p99 | p95/p99 theo route và traffic class | p95 ≤ 80 ms; p99 ≤ 200 ms | Cần histogram hoặc phân phối hợp lệ |
| API availability | Tỷ lệ valid requests được phục vụ đúng contract | ≥ 99,9%/tháng | Cần định nghĩa 4xx/timeout phù hợp |
| Freshness | Tỷ lệ responses vượt `freshUntil` hoặc stale budget | 0 cho route có hard contract | Probe/guard ở serve path |
| Invalidation lag | Thời gian từ source commit tới affected consumers áp event | p99 ≤ budget được owner duyệt | Cần đo từ domain event, clock skew |
| Source protection | DB load attempts/s và active concurrency | Trong source capacity envelope | Mục tiêu là không overload khi Redis lỗi |
| Resource safety | Redis used memory, evictions, JVM heap/GC | Dư headroom cho burst/replication | Không có một ngưỡng chung |
| Correctness | Sai tenant/authorization/projection, query membership | 0 sự kiện security-critical | Không biến error thành stale “hợp lệ” |

### 2.1. SLI khác KPI và nguyên nhân

- **SLI người dùng:** response latency và tỷ lệ phục vụ đúng. Đây là kết quả.
- **Cache KPIs:** hit ratio, cache admission, load rate, mean value size. Đây là cơ chế có thể giúp cải thiện SLI.
- **Hạ tầng nguyên nhân:** Redis CPU/memory/network, Caffeine evictions/GC, DB pool. Đây là những nơi cần điều tra.
- **Correctness guard:** stale deadline violations, scope mismatch, invalidation lag. Đây là giới hạn an toàn không được trade-off mù quáng để tăng hit rate.

Nếu dashboard chỉ hiển thị cache KPIs, nó có thể báo “xanh” khi cache đang phục vụ nhanh **dữ liệu sai**.

### 2.2. Xác định loại request và denominator

Phân loại API traffic:

~~~text
eligible cache read:
    endpoint có cache policy và đi qua cache lookup

bypass:
    authentication/checkout/strong-consistency source read

not-cacheable:
    POST writes, private response, highly dynamic query

batch:
    một request lookup 20 product keys
~~~

Không dùng số HTTP requests làm denominator của hit ratio khi một request phát ra nhiều logical cache lookups. Nên đo **per lookup** và bổ sung **per request end-to-end**; hai góc nhìn trả lời hai câu hỏi khác nhau.

### 2.3. Chính sách alert phải có mục đích

Ví dụ `L1 hit ratio < 60%` chỉ đáng lo nếu baseline bình thường 90%, traffic đủ lớn và việc giảm hit gây tác động. Trong một pod vừa deploy, hit ratio thấp là **đặc tính cache lạnh**, không nhất thiết là sự cố.

Ngược lại, một event `cache_scope_mismatch_total > 0` cho dữ liệu nhạy cảm có thể đáng cảnh báo ngay, bất kể hit ratio, vì nó liên quan tới confidentiality/integrity. Dashboard phải phân biệt **SLO triệu chứng** với **health signal nguyên nhân**.

## 3. Instrument theo đường đi: metric taxonomy trước khi vẽ graph

Một bộ metric thống nhất giúp đọc bảng bình thường, cache lạnh và incident mà không đổi định nghĩa qua các mode.

### 3.1. Những nhãn nên có

| Label | Ví dụ | Để làm gì |
| --- | --- | --- |
| `service` | `catalog-api` | So sánh service |
| `region` | `product_card`, `query_page` | Tách cache với patterns khác nhau |
| `tier` | `l1`, `l2` | Phân biệt Caffeine và Redis |
| `result` | `hit`, `miss`, `error`, `rejected_stale` | Không gộp lỗi thành miss |
| `operation` | `get`, `put`, `invalidate` | Phân loại paths |
| `route` | `/api/products/{id}` | Hiểu endpoint tác động |
| `pod`/`instance` | Pod/instance identity có giới hạn | Chỉ dùng khi cần drill-down |
| `cause` | `ttl`, `capacity`, `domain_event`, `manual_purge` | Tìm nguyên nhân invalidation |
| `policy_version` | `v4` | Phát hiện rollout khác nhau |

**Tránh** các label `productId`, user ID, request ID, full query text, raw cache key, token, tenant ID tùy ý hoặc URL có query string: chúng tạo **high cardinality** và có thể làm lộ thông tin riêng. Dùng route templates, region, class/tier hoặc sampled trace IDs trong công cụ tracing, không làm metric labels.

### 3.2. Bộ metrics logic đề xuất

Đây là **contract instrumentation do ứng dụng tự tạo**; tên không phải tự xuất hiện khi bật Spring Boot Actuator:

~~~text
cache_access_total{service,region,tier,result}
cache_operation_duration_seconds_bucket{region,tier,operation,le}
cache_loader_total{region,result,source}
cache_loader_duration_seconds_bucket{region,source,le}
cache_invalidation_total{region,cause,result}
cache_invalidation_lag_seconds_bucket{region,le}
cache_source_age_seconds_bucket{region,serve_class,le}
cache_freshness_violation_total{region,policy_version}
cache_scope_mismatch_total{region}
cache_version_regression_total{region}
cache_singleflight_wait_total{region}
cache_fallback_total{region,cause,result}
cache_stale_grace_total{region,cause}
cache_key_admission_total{region,result}
cache_value_bytes_bucket{region,le}
~~~

`*_bucket` chỉ tồn tại nếu metric được ghi dưới dạng **histogram** và Prometheus exporter phát buckets. Không tạo một gauge tên `_bucket` thủ công. Dấu gạch nối và units phải tuân theo convention của exporter; schema ở đây minh họa những series cần để viết truy vấn.

### 3.3. Bảng “ai đo gì” theo tầng

| Tầng | Bằng chứng | Cách instrument |
| --- | --- | --- |
| Browser/CDN | Edge HIT/MISS/STALE, `Age`, PoP, origin requests | CDN metrics/logs, synthetic probes, Real User Monitoring nếu có |
| Spring MVC/API | HTTP latency/status/route | Micrometer/Actuator/OpenTelemetry |
| Caffeine L1 | Hit/miss/load/eviction/estimated size | Caffeine `recordStats()` + Micrometer binder |
| Redis L2 | GET latency, timeouts, hit/miss per region do app đo | Redis client instrumentation + custom cache region metrics |
| Redis server | keyspace hits/misses, used memory, evictions, CPU, replication, connections | `INFO`/exporter/server monitoring |
| Loader/DB/search | Load count, batch count, duration, errors, QPS | Repository timers + DB driver/pool/exporter |
| Invalidation | Event commit-to-apply lag, missing replay, L1 fanout | Application event consumer/traces |
| Correctness | stale serve, scope mismatch, source revision gap | Validation at serve path + controlled probes |

Chỉ nhìn `INFO stats` Redis là **không đủ** khi nhiều apps dùng chung server, còn chỉ nhìn Caffeine stats không thấy Redis outage ở request đã hit L1.

## 4. Tính đúng hit ratio nhiều tầng và diễn giải có điều kiện

Giả sử mỗi API request cần đúng **một** logical cache lookup, không có source prefetch, retries hay background refresh. Ký hiệu:

- `R`: tổng eligible cache reads/s.
- `H_1`: L1 hit ratio trên **mọi L1 lookups**.
- `H_2`: L2 hit ratio **chỉ trên L1 misses thực sự tra L2**.
- `E`: tỷ lệ L1 misses gặp L2 error/bypass thay vì clean hit/miss, đo riêng.

Trong trường hợp **không có lỗi L2**, lượng source loads dự kiến:

\[
Q_{\mathrm{source}}\approx R(1-H_1)(1-H_2)
\]

Ví dụ `R=1.000/s`, `H_1=80\%`, `H_2=90\%`:

\[
Q_{\mathrm{source}}\approx
1.000\times0,2\times0,1=20\text{ loads/s}
\]

Đây là **mô hình thô**, không đồng nhất “load” với SQL query: một page source load có thể cần nhiều SQL hoặc một entity batch load có thể phục vụ nhiều IDs. In-flight single-flight có thể giảm số loads; retries và failed loads có thể tăng DB attempts.

### 4.1. Không cộng, không nhân hit ratio sai mẫu số

Sai:

~~~text
80% L1 hit + 90% L2 hit = 170% hits.
80% L1 hit * 90% L2 hit = 72% end-to-end hit.
~~~

Đúng theo giả định không lỗi và cùng một logical lookup:

\[
H_{\mathrm{anyCache}}=H_1+(1-H_1)H_2
=0,8+(0,2\times0,9)=0,98
\]

Nghĩa là 98% eligible reads được phục vụ bởi **L1 hoặc L2**, 2% cần source; không có nghĩa 98% HTTP requests không truy cập DB nếu mỗi request còn những source calls khác.

### 4.2. Tách hit/miss/error/rejected-stale

Một cách đo hợp lý:

~~~text
cache_access_total{tier="l2",result="hit"}        -> valid hit
cache_access_total{tier="l2",result="miss"}       -> no entry
cache_access_total{tier="l2",result="error"}      -> provider unavailable
cache_access_total{tier="l2",result="rejected_stale"} -> value tồn tại nhưng quá hạn
~~~

Nếu định nghĩa `hit ratio` trên clean lookups thì mẫu số là `hit+miss` (có thể thêm `rejected_stale` theo metric contract), **không bao gồm timeout như miss**. Song song hiển thị **cache lookup error rate** và **freshness reject rate**, không che một sự cố bằng hit ratio chỉ tính trên requests thành công.

### 4.3. Phân biệt L2 miss với L1 miss

`cache_access_total{tier="l1",result="miss"}` tăng sau deploy **không chứng minh** Redis L2 miss. Nếu Redis vẫn warm, L2 hits có thể tăng và source QPS vẫn thấp. Đây là điểm mấu chốt để phân biệt **cold L1** với **cold L2/shared cache**.

### 4.4. Khi một request có nhiều keys

Query page chứa 20 product IDs có thể cần 20 entity lookups. Khi đó nên hiển thị:

- **Per-lookup L1/L2 hit rates**.
- **Requests có ít nhất một miss**.
- **Entity keys resolved per API request**.
- **Batch source loads và số SQL statements thực tế**.

Một API request có 19 hits/1 miss là 95% entity hit trên 20 lookups nhưng vẫn cần source query và có thể có p99 lớn. Nếu chỉ nhìn 95% hit, bạn có thể bỏ qua vấn đề N+1 hoặc cold keys chậm.

## 5. Thiết kế kiến trúc dashboard: một trang tổng quan, ba góc nhìn

Dashboard nên được tổ chức theo **quyết định vận hành** thay vì một hàng dài 100 graphs không có thứ tự. Mỗi panel cần có owner, source metric, bộ lọc, cửa sổ thời gian, so sánh baseline và drill-down.

### 5.1. Trang tổng quan (landing/overview)

~~~text
┌───────────────────────────────────────────────────────────────────────┐
│ SERVICE: catalog-api  REGION: product_card  ENV: prod  1h / 24h     │
├───────────────────────────────────────────────────────────────────────┤
│ [API availability] [API p95/p99] [Freshness violations] [DB QPS]    │
├───────────────────────────────────────────────────────────────────────┤
│ Incoming RPS      L1 hit% / L2 conditional hit%      Source load/s   │
│   trend                trend by region                  trend         │
├───────────────────────────────────────────────────────────────────────┤
│ Redis: latency/error/evicted/memory | Caffeine: evictions/heap/GC   │
├───────────────────────────────────────────────────────────────────────┤
│ Deploy & scale annotations | cache purge | failover | event lag     │
├───────────────────────────────────────────────────────────────────────┤
│ [STEADY]     [COLD / WARM-UP]     [INCIDENT / RESILIENCE]             │
└───────────────────────────────────────────────────────────────────────┘
~~~

Thứ tự panel trả lời: **Người dùng có bị ảnh hưởng? → Cache có đang hoạt động? → Nguồn có bị dồn tải? → Tầng nào lỗi? → Có thay đổi nào trùng thời điểm?**

### 5.2. Ba dashboard chuyên biệt

| Dashboard | Câu hỏi chính | Tín hiệu nổi bật |
| --- | --- | --- |
| **Steady State** | Với traffic bình thường, cache đem lại lợi ích ổn định và đúng dữ liệu? | p95/p99, hit ratios theo region, DB load reduction, memory/eviction, freshness |
| **Cold / Warm-up** | Khi cache mới/lạnh, tải nguồn tăng bao nhiêu và bao giờ phục hồi? | Restart/purge annotations, L1/L2 hit curves, warmup progress, source burst, single-flight effectiveness |
| **Incident / Degraded** | Lỗi bắt đầu từ cache, source hay invalidation; fallback có an toàn? | Redis timeouts/role, source saturation, circuit breaker, stale-grace, scope/revision mismatches |

### 5.3. Dashboard variables có kiểm soát

~~~text
$environment  = prod | staging
$service      = catalog-api
$cache_region = product_card | query_page | description | price_hint
$tier         = l1 | l2
$route        = /api/products/{id} | /api/products
$cluster      = cache-cluster-1
$pod          = All | selected pod
$window       = 5m | 30m | 2h | 24h
~~~

Không đưa dynamic query text/product IDs vào biến Grafana nếu nó tạo hàng triệu series hoặc làm lộ dữ liệu. Một `pod` filter chỉ nên bật trong drill-down; overview phải nhìn được toàn fleet.

### 5.4. Panel context luôn hiển thị

Mỗi trang nên hiển thị:

- Mốc deploy/rolling restart, HPA scale-out/scale-in, feature flag/cache-key version changes.
- Lúc Redis failover, key purge, CDN cache rule change, event consumer reconnect.
- Traffic baseline: giờ trong ngày, ngày trong tuần, batch import events.
- Source workload baseline và resource limits.
- Owner, runbook link và mục tiêu SLO; ngưỡng ở panel là **đường tham chiếu**, không phải mặc định mọi workload đều dùng cùng con số.

Nếu không có timeline annotations, một đợt cold cache sau deploy có thể bị chẩn đoán nhầm là Redis outage.

## 6. Dashboard trạng thái bình thường: đo lợi ích và giới hạn an toàn

Trạng thái bình thường không phải “mọi số đều cố định”. Traffic thay đổi, TTL expirations và domain invalidations vẫn diễn ra; điều cần là **dao động trong baseline**, không vi phạm SLO và nguồn chịu được.

### 6.1. Bố trí một dashboard steady-state có thể hành động

| Hàng | Panel | Cách đọc | Drill-down |
| --- | --- | --- | --- |
| 1 | API good requests %, p95/p99, error rate | User-facing SLI | Route, response class, pod |
| 2 | L1 hit, L2 conditional hit, source load/s | Cache đang đỡ tải thực? | Region, value type, cold/warm |
| 3 | GET p95/p99 L1/L2, source loader p95/p99 | Latency đang nằm ở đâu? | Client, Redis node, DB query |
| 4 | Redis memory/evictions/expired, Caffeine size/evictions | Có áp lực capacity? | Node, region, local pod |
| 5 | Value age, stale rejects, event invalidation lag | Có trả đúng freshness? | Event, entity/query region |
| 6 | DB QPS/pool active/wait, error rate | Cache miss có làm nguồn căng? | SQL shape, connection pool |
| 7 | Top anomalous cache regions | Region nào có hit thấp/loader đắt? | Region-specific view |

### 6.2. Hit ratio không thay thế source load reduction

Nếu `product_card` có hit 99% nhưng một `query_page` hit 5% tạo 1.000 DB searches/s, tổng nguồn vẫn quá tải. Vì vậy phải **group by region** và đo `source_load_total`/real database queries theo route.

Đồng thời, một region có hit 40% nhưng mỗi miss chỉ SELECT theo indexed primary key có thể không đáng tối ưu bằng một region hit 85% nhưng mỗi miss chạy một câu sort/join đắt.

Một bảng ưu tiên hữu ích:

| Region | Read/s | L1 hit | L2 hit điều kiện | Source load/s | Miss cost p95 | Hành động |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| `product_card` | 2.000 | 90% | 90% | ~20 | 15 ms | Theo dõi |
| `query_page` | 300 | 30% | 60% | ~84 | 180 ms | Ưu tiên index/key/cardinality |
| `category_label` | 400 | 97% | 95% | ~0,6 | 8 ms | Theo dõi |

Các số **giả định và dùng công thức đơn giản** với một lookup/request và không lỗi; số thập phân là kỳ vọng trung bình. Trong thực tế đo source requests thực, không suy từ phép nhân nếu có batch, retries hoặc multiple cache keys.

### 6.3. Baseline theo traffic và giờ

So p95/p99 với cùng loại traffic, giờ trong ngày và build version; cân nhắc traffic mix:

- Sáng sớm có nhiều long-tail search queries → hit ratio giảm dù hệ ổn.
- Đợt import 100.000 products tạo domain invalidations → source reads tăng hợp lệ.
- Một feature mới thêm price tier/currency dimension → key cardinality tăng, cache warm-up kéo dài.
- Client đổi pagination từ 20 lên 200 → mỗi HTTP request sinh nhiều entity cache lookups.

Không gắn nhãn incident chỉ vì hit ratio thô thấp hơn một ngày trước nếu request mix đã thay đổi.

### 6.4. Sự đúng đắn trong trạng thái bình thường

Các panel bắt buộc không nên biến mất khỏi dashboard steady:

~~~text
freshness_violation_total -> rate (kỳ vọng 0 trên hard-deadline paths)
scope_mismatch_total      -> rate/count (kỳ vọng 0)
revision_regression_total -> rate/count theo source/policy
invalidation_lag_seconds  -> p95/p99 + backlog
served_stale_grace_total  -> phân tách theo cause và endpoint policy
~~~

Một price/permission mismatch là **vấn đề nghiệp vụ** ngay cả khi cache hit ratio, latency và Redis CPU đều lý tưởng.

### 6.5. Khi tăng TTL hoặc capacity để tối ưu

Đừng chỉ đo hit rate trước/sau:

1. Giữ traffic/source/correctness window tương đương.
2. So p95/p99, cache bytes/evictions, loader QPS, DB pool pressure.
3. Kiểm served source age và invalidation lag không vượt ngân sách.
4. Nếu L1 TTL tăng, kiểm nó không reset absolute freshness của L2 snapshot.
5. Kiểm key schema và rollout, tránh lẫn data scope khi tăng reuse.

## 7. Dashboard cache lạnh: phân biệt L1 lạnh, L2 lạnh và toàn hệ lạnh

**Cache lạnh** không phải một lỗi duy nhất. Một pod mới có local Caffeine empty nhưng Redis shared đã warm. Redis bị flush/evict hoặc versioned namespace mới có thể làm **tất cả pods cùng miss L2**, dẫn tới DB spike. CDN cold và database cold page cache còn tạo tác động khác nữa.

### 7.1. Bảng phân biệt nhanh

| Tình huống | L1 | L2 | Source/DB | Dấu hiệu |
| --- | --- | --- | --- | --- |
| New pod, Redis warm | L1 hit thấp | L2 hit cao trên misses | QPS ít đổi | L1 miss ↑, Redis GET ↑, source loads gần baseline |
| Redis cache warm-up mới | L1 miss nhiều | L2 hit thấp | Source QPS ↑ | L1 & L2 misses ↑, loader/QPS ↑ |
| Key schema bump toàn fleet | L1 cold theo namespace mới | L2 cold cho vNext | Source burst | Deploy/key-version annotation khớp |
| Redis memory eviction | Có thể còn L1 hot | L2 miss tăng | DB load phân bố bất thường | evicted_keys ↑, memory pressure |
| Broad invalidation sau domain change | Một hoặc nhiều regions bị clear | Shared key invalidated | DB load tăng theo affected keys | event/purge annotation |
| Source DB buffer cache lạnh | App caches có thể warm hoặc cold | Tùy | Query latency ↑ ngay cả với QPS bình thường | DB IO/reads ↑ |

### 7.2. Các panel dành riêng cho warm-up

| Panel | Dùng để làm gì |
| --- | --- |
| L1 hit % theo **pod age** từ lúc start | Phân biệt new pods với lỗi toàn fleet |
| L2 conditional hit % theo region | Xác định shared Redis có còn warm không |
| Unique keys observed/admitted trong sliding window | Ước lượng vùng hot set đang được làm nóng |
| Source loader attempts/s và in-flight concurrency | Đo tải gây bởi misses |
| Single-flight coalesced/waiters count | Đánh giá chống stampede |
| Redis keyspace/memory/admission/evictions | Phân biệt chưa warm với không giữ được keys |
| Caffeine estimatedSize/GC theo pod | Capacity/heap sau khi nạp |
| Warm-up elapsed time & recovery to baseline | Đo kết quả cuối của cold start |
| Error budget burn / API p99 | Cache lạnh có gây user impact không |

Lưu ý **unique keys observed** không tự xuất hiện trong Caffeine stats; HLL/approximate cardinality hoặc sampled events cần được instrument riêng và có giới hạn memory/PII.

### 7.3. Định nghĩa thời điểm bắt đầu/kết thúc cold mode

Trong dashboard nên hiển thị **chế độ suy luận**, không chỉ nút người dùng bấm:

~~~text
cold_start_trigger:
    deployment rollout OR pod restart OR cache namespace bump
    OR operator purge OR Redis failover/mass evictions

healthy_warmup_exit:
    sustained hit ratios back within baseline band
    AND source QPS/concurrency under budget
    AND API latency/error SLO recovered
    AND no freshness/scope violations
~~~

Một **warm-up complete** không có nghĩa cache chứa toàn bộ dữ liệu. Mục tiêu thường là **hot working set đủ warm** để source load và user latency hồi phục. Định nghĩa tiêu chí exit bằng time window có hysteresis tránh chuyển trạng thái liên tục.

### 7.4. TTL đồng bộ gây “cache lạnh theo chu kỳ”

~~~text
T0         Batch preloads 50.000 keys với TTL=60s.
T0+60s     Phần lớn keys expire gần nhau.
T0+60s+    Nhiều requests cùng miss và đẩy DB QPS lên cao.
~~~

Panel time series cần đủ resolution để thấy **burst ngắn**, không chỉ average 15 phút. Với dữ liệu cho phép, jitter TTL nhưng vẫn **cap theo absolute freshUntil**; đo eviction/expiration causes và source concurrency để chứng minh cải thiện.

### 7.5. Cold mode không được che sự cố thật

Không đặt toàn bộ alert ở trạng thái muted chỉ vì có deploy annotation. Nếu Redis timeout tăng, error rate vượt SLO hoặc product visibility mismatch xuất hiện **trong lúc warm-up**, đó vẫn là sự cố cần xử lý. Chỉ điều chỉnh alert chuyên về hit ratio/coldness có ngữ cảnh; **correctness và availability guards vẫn hoạt động**.

### 7.6. Warm-up progress không nên dùng số key như một đích tuyệt đối

Đôi khi người vận hành hỏi “đã warm được bao nhiêu phần trăm?”. Nếu tập hot keys biến thiên theo traffic, mẫu số không cố định. Có thể dùng:

- Tỷ lệ của một **top-K hot keys allowlisted** đã được nạp.
- Tỷ lệ request lookups hit từ L1/L2 trên một traffic class cố định.
- Source loads/s giảm về baseline ổn định.
- p95/p99 và error budget hồi phục liên tục trong 5–15 phút.

Không tuyên bố cache warm 95% chỉ vì có 95% `maximumSize` entries; nhiều entries có thể là cold/one-off keys và vẫn để hot requests miss.

## 8. Dashboard sự cố: phân loại failure mode trước khi chọn biện pháp

Sự cố cache có thể biểu hiện giống nhau ở API p99 nhưng có gốc khác nhau. Dashboard incident cần **so sánh đồng thời** cache signals, source, events và user impact trên cùng trục thời gian.

### 8.1. Ma trận triệu chứng → giả thuyết

| Triệu chứng | Tín hiệu ủng hộ | Chẩn đoán cần kiểm |
| --- | --- | --- |
| Redis GET timeout tăng, L1 hit vẫn cao | Redis client errors, Redis nodes unhealthy | L2 outage đang được L1 che; xem fallback khi L1 miss |
| Redis timeout tăng, DB QPS tăng vọt | `cache_fallback_total`, source in-flight ↑ | Bounded fallback chưa đủ/Retry storm |
| L1 misses tăng nhưng L2 hits vẫn cao | Deploy/pod restart, Redis normal | L1 cold, không phải Redis outage |
| L1 & L2 miss tăng, Redis evicted_keys tăng | Memory utilization cao, TTL/memory policy | Shared cache capacity/eviction |
| API p99 cao, hit ratio ổn | Source query mix, serialization/GC, Redis RTT | Hit không đảm bảo CPU/network rẻ |
| L1 hit cao nhưng data age vượt budget | Freshness violation, event lag, TTL reset | Cache đang nhanh nhưng sai/đã quá hạn |
| Stale data chỉ ở vài pods | L1 version divergence, fanout errors | Missed invalidation/local stale values |
| Query count/ordering sai, entity cache fresh | Query membership/order age tăng | Invalidation query predicate thiếu |
| 404 tăng sau DB timeout | Negative cache writes, source errors | Unavailable bị phân loại nhầm NotFound |
| Redis role change rồi version regression | Replica lag/failover timeline | Async replication, cache state có thể lùi |
| CDN HIT cao nhưng origin RPS giảm bất thường | CDN rule/key change | Có thể hợp lệ; kiểm private response/variant mismatch |

Đừng chuyển từ tương quan sang kết luận nguyên nhân quá sớm. Một pod restart **đồng thời** với DB incident có thể là sự tình cờ; cần trace request và source status để chứng minh.

### 8.2. Bố trí dashboard incident

~~~text
┌───────────────────────────────────────────────────────────────────────┐
│ INCIDENT: start marker / affected region / affected routes / owners │
├───────────────────────────────────────────────────────────────────────┤
│ API SLO burn / p99 / error rate / served stale-scope mismatches     │
├───────────────────────────────────────────────────────────────────────┤
│ Caffeine L1 hits/misses/evictions by pod, version divergence        │
│ Redis L2 client errors, GET latency, role/node/replica lag          │
│ DB source loads, QPS, pool waiters, CPU/IO, query p99                │
├───────────────────────────────────────────────────────────────────────┤
│ fallback paths | breaker | retry | single-flight | invalidation lag │
├───────────────────────────────────────────────────────────────────────┤
│ Incident actions: targeted bypass / purge / source guard / rollback │
└───────────────────────────────────────────────────────────────────────┘
~~~

Phần “actions” ở đây là **liên kết runbook và trạng thái thao tác**, không nên là nút thực thi `FLUSHALL` hoặc xóa toàn cache không có review/authorization.

### 8.3. Bốn đường lỗi phải phân biệt

1. **Cache MISS:** key không tồn tại/hết hạn, source load theo budget.
2. **Cache UNAVAILABLE:** Redis/client/network timeout, **không gộp vào miss**; fallback có giới hạn.
3. **Cache HIT nhưng bị reject:** source revision/`freshUntil`/scope/schema không đáp ứng, phải revalidate/return safe error.
4. **Source UNAVAILABLE:** DB/search không đáng tin; chỉ dùng stale grace **nếu endpoint được phép**, còn checkout/permission không tự chấp thuận.

Nếu tất cả được đếm thành “miss”, operator không phân biệt cold cache với outage, và alert có thể sai.

### 8.4. Chỉ đo lỗi cache chưa phản ánh ảnh hưởng

Redis có thể timeout 10% GET requests nhưng Caffeine hit 99,9% từ local hot set, nên API tạm ổn. Khi pod rolling restart, 10% đó có thể lập tức gây lỗi toàn fleet. Vì vậy dashboard phải có **leading indicators** (Redis error, pool saturation) và **lagging indicators** (API SLO, source QPS) cùng lúc.

### 8.5. Data correctness cần đi song song incident triage

Nếu `cache_scope_mismatch_total` hoặc authorization revocation check fail, đó là an toàn dữ liệu, không phải chỉ là vấn đề performance. Action ưu tiên có thể là disable cache path và kiểm nguồn, **kể cả khi p99 sẽ tăng**. Cảnh báo correctness-critical không nên tự động bị im lặng khi incident status đã được đánh dấu “known Redis issue”.

## 9. Instrument Caffeine L1 trong Spring Boot với Micrometer

Caffeine có thống kê hiệu quả ở mức cache instance, còn ứng dụng hiểu **vì sao** lookup đã xảy ra và kết quả có đủ scope/freshness không. Cần cả hai góc nhìn; chỉ dùng Caffeine `hitCount()` không nhìn thấy logic reject stale snapshot sau khi get.

### 9.1. Caffeine `recordStats()` và metric binder

Ví dụ minh họa với một Caffeine cache trong ứng dụng:

~~~java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Tags;
import io.micrometer.core.instrument.binder.cache.CaffeineCacheMetrics;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import java.time.Duration;

@Configuration
class LocalProductCacheObservability {
    @Bean
    Cache<String, ProductCardSnapshot> productCardL1(
        MeterRegistry registry
    ) {
        Cache<String, ProductCardSnapshot> cache = Caffeine.newBuilder()
            .maximumSize(30_000)
            .expireAfterWrite(Duration.ofSeconds(20))
            .recordStats()
            .build();

        CaffeineCacheMetrics.monitor(
            registry, cache, "product_card",
            Tags.of("tier", "l1")
        );
        return cache;
    }
}
~~~

`ProductCardSnapshot` là DTO của ứng dụng, không phải kiểu có sẵn trong Caffeine. `CaffeineCacheMetrics` là binder của Micrometer; tên meter thực tế được xuất ra Prometheus phụ thuộc Micrometer version, naming convention, tags và exporter. **Phải kiểm endpoint `/actuator/prometheus` hoặc collector thực tế trước khi viết PromQL cố định**.

Đoạn code trên khai báo **native Caffeine Cache**, không tự biến nó thành Spring `Cache` cho `@Cacheable`. Nếu đang dùng `CaffeineCacheManager` và Spring Boot Actuator, một số cache được auto-bind qua metrics auto-configuration; đừng **bind cùng cache hai lần** gây duplicated meter/registration confusion. Chọn một đường instrumentation nhất quán với cấu hình thực.

### 9.2. Phân biệt các thống kê Caffeine

| Caffeine stat | Cách hiểu | Không nên suy |
| --- | --- | --- |
| `hitCount` | Số lookups được Caffeine đáp ứng | Không chắc snapshot đúng business freshness/scope |
| `missCount` | Lookups không có entry ở Caffeine | Không chứng minh Redis L2 cũng miss |
| `loadSuccessCount`/`loadFailureCount` | Loader operations nếu dùng loading cache | Không phải mọi source DB calls trong ứng dụng |
| `totalLoadTime` | Thời gian loaders do Caffeine theo dõi | Không phải end-to-end HTTP latency |
| `evictionCount`/`evictionWeight` | Entries bị evict theo Caffeine semantics | Không mặc định là TTL expiration count đầy đủ |
| `estimatedSize()` | Số entries ước lượng | Không là retained heap bytes chính xác |

**Quan trọng:** Caffeine `evictionCount` thường liên quan eviction do capacity; không dùng nó để kết luận tất cả expired entries đã được dọn. Nếu cần phân biệt expiration, size và explicit invalidation, instrument nguyên nhân qua wrapper/application events (và provider listeners nếu cấu hình) rồi kiểm semantics của version đang dùng.

### 9.3. Quan sát theo pod không chỉ tổng cụm

~~~text
pod-a (age=2h): L1 hit=96%, size=28k
pod-b (age=2h): L1 hit=95%, size=27k
pod-c (age=35s): L1 hit=20%, size=3k
~~~

Nếu chỉ hiển thị fleet average, pod C lạnh sau scale-out có thể bị che. Tuy nhiên đừng biến mọi metric thành `pod,productId` series; drill-down theo pod, aggregate theo region.

### 9.4. Source age phải được đo trong logic phục vụ

Caffeine có thể trả entry từ 5 giây trước, nhưng nếu entry ban đầu được nạp từ Redis khi đã 40 giây tuổi, **entry age trong L1 khác source age**. Đo và xác minh absolute `freshUntil` từ nguồn:

~~~java
record ProductCardSnapshot(
    String productId,
    long sourceRevision,
    java.time.Instant sourceReadAt,
    java.time.Instant freshUntil,
    String scopeFingerprint
) {}
~~~

Ở điểm serve, nếu `now >= freshUntil`, tăng `cache_access_total{result="rejected_stale"}` và xử lý theo freshness policy; không ghi đó là `hit` hợp lệ chỉ vì Caffeine tìm thấy object.

### 9.5. Metrics cho local single-flight

Nếu nhiều threads cùng miss một key, `Caffeine LoadingCache` có thể phối hợp load theo key tùy API/call path, nhưng **không hợp nhất xuyên pods**. Đo:

- `cache_singleflight_wait_total`: bao nhiêu requests phải đợi cùng-key loader.
- `cache_singleflight_inflight` gauge: số key đang load trong một pod.
- `cache_loader_total`: số lần thực sự gọi source sau coalescing.
- Source active concurrency và queue latency: nếu waiters đợi quá lâu, không phải cache luôn tốt.

Một lượng waiters cao cùng low source loads có thể là **single-flight đang bảo vệ nguồn**, nhưng cũng là tín hiệu p99 bị head-of-line blocking cần theo dõi.

## 10. Instrument Redis L2: client view khác server view

Redis có hai mặt:

1. **Server view:** health của node/replication/cluster, memory, keyspace, CPU, network, latency; nhiều workloads có thể dùng chung.
2. **Application/client view:** thao tác GET/MGET/SET, timeout, phân loại logical HIT/MISS theo cache region và fallback, phù hợp trực tiếp API.

Không thay thế một mặt bằng mặt còn lại.

### 10.1. Redis `INFO` và ý nghĩa các nhóm

Trong môi trường test/vận hành được phép:

~~~redis
INFO stats
INFO memory
INFO clients
INFO replication
INFO cpu
INFO keyspace
~~~

Một số fields đáng quan sát (tùy Redis version/topology):

| Tín hiệu | Dùng để nhận biết |
| --- | --- |
| `keyspace_hits` / `keyspace_misses` | Tác động các read-key operations trên Redis node, không phải riêng ứng dụng |
| `expired_keys` | Số keys bị expiration |
| `evicted_keys` | Số keys bị loại do memory pressure theo policy |
| `used_memory`, `maxmemory`, fragmentation | Redis memory/headroom và capacity planning |
| `connected_clients`, `blocked_clients` | Áp lực kết nối/blocked clients |
| `instantaneous_ops_per_sec` | Tải operations ước lượng của server |
| `total_error_replies` hoặc error counters tương ứng | Redis command errors tùy phiên bản |
| `role`, replica offset/lag và master link status | Tình trạng replication/failover |
| Network input/output bytes | Bandwidth và traffic amplification |

Với Redis Cluster, metrics cần **aggregate đúng node roles và shards**, và drill-down per-primary/replica. Một replica có nhiều keyspace hits không có nghĩa tổng cụm đạt một hit ratio ứng dụng cụ thể. Redis exporter thường đổi tên fields sang Prometheus metrics theo phiên bản; không được giả định một `redis_*` series xuất hiện nếu chưa kiểm exposition.

### 10.2. Tại sao Redis server hit ratio có thể gây hiểu lầm?

Redis `keyspace_hits/(hits+misses)`:

- Có thể chứa traffic của nhiều services/tenants.
- Có thể bị ảnh hưởng bởi `EXISTS`, `MGET`/multi-key operations và command mix.
- Không nhìn thấy local Caffeine L1 hits.
- Không thấy liệu value đã expired theo business `freshUntil` hay có scope mismatch.
- Không tính một số client timeouts trước khi có phản hồi như clean miss.

Vì vậy sử dụng nó như **health/trend của Redis node**. Muốn biết `query_page` L2 hit bao nhiêu, instrument **application cache access outcome theo region**.

### 10.3. Client-side timers và error counters

Một cache adapter có thể instrument explicit:

~~~java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.util.concurrent.Callable;

final class CacheMetrics {
    private final MeterRegistry registry;

    CacheMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    <T> T timedGet(String region, Callable<T> operation)
            throws Exception {
        Timer timer = Timer.builder("cache.operation.duration")
            .description("Cache provider operation latency")
            .tags("region", region, "tier", "l2", "operation", "get")
            .publishPercentileHistogram()
            .register(registry);
        return timer.recordCallable(operation);
    }

    void outcome(String region, String result) {
        // result MUST be bounded: hit, miss, error, rejected_stale
        Counter.builder("cache.access")
            .tags("region", region, "tier", "l2", "result", result)
            .register(registry)
            .increment();
    }
}
~~~

Đây là **wrapper minh họa**, không phải cache adapter hoàn chỉnh: caller cần phân loại đúng `null/not found`, exception, result schema/scope/expiry, chỉ ghi **một outcome cho một logical lookup**, tránh tính cả `error` và `miss` cho cùng lookup. `Callable` exception được truyền tiếp; không được nuốt timeout thành miss. Micrometer timer method, histogram settings và meter naming cần test với phiên bản project.

### 10.4. Redis latency phải chia theo operation và topology

`GET` của small ProductCard, `MGET` của 20 IDs và big `SCAN` operations khác nhau về thời gian/network. Redis Cluster có cross-slot routing, client pipelining và nhiều connections; so client p95/p99 theo `operation`, `region`, `node/slot group` ở trace drill-down. **Không ghi raw Redis key** thành metric label.

### 10.5. Quan sát TTL và eviction đúng mục tiêu

`TTL key` trong Redis chỉ cho biết **physical expiration remaining** (và có thể key không tồn tại/không expire), không đo **source freshness** nếu value không mang timestamp. Redis `evicted_keys` có thể tăng vì `maxmemory`; `expired_keys` tăng vì TTL. Cả hai đều có thể tạo cache misses nhưng cần hành động khác:

- Evictions do memory → kiểm memory budget, value size, admission/eviction policy.
- Expirations đồng bộ → TTL jitter và warm-up patterns, trong freshness budget.
- Explicit invalidation → domain event/rollout, dependency scope, source protection.

### 10.6. Redis failover và dữ liệu cache lùi phiên bản

Khi Redis replica được promote, asynchronous replication có thể làm mất một số cache writes đã ACK trước đó. Dashboard incident cần overlay **role change/master link/replica lag** với `cache_version_regression_total`, source revision và cache miss/timeout spikes. Không suy từ `redis_up=1` rằng mọi cached value đã monotonic hoặc source-consistent.

## 11. Đo source loader, database và invalidation như một hệ thống

Cache chỉ có ý nghĩa khi nó giúp source khỏe hơn mà vẫn phục vụ đúng. Nếu giảm Redis GET nhưng tăng DB QPS vì cache invalidation sai, dashboard phải thể hiện rõ sự đánh đổi.

### 11.1. Các số phải đo ở source path

~~~text
source_load_attempts_total{region,source,result}
source_load_duration_seconds_bucket{region,source,le}
source_load_inflight{region,source}
source_batch_items_bucket{region,source,le}
database_queries_total{queryClass,result}
database_query_duration_seconds_bucket{queryClass,le}
db_pool_active_connections{pool}
db_pool_pending_threads{pool}
~~~

Đây là **metric contracts đề xuất**, không phải toàn bộ metric names mặc định do Spring/Hikari xuất. Nếu dùng Spring Boot Actuator + Micrometer, pool/Hikari meters có tên khác tùy phiên bản và configuration; hãy xem dữ liệu thực trên `/actuator/prometheus`. Với PostgreSQL, cần đo thêm query plans/IO/lock waits ở monitoring phù hợp.

### 11.2. Load attempt khác SQL query count

~~~text
1 cache query-page MISS
    -> repository.searchIds(...) có thể chạy 1 SQL + COUNT.

1 cached ID page HIT nhưng 5 entities chưa có
    -> batch SELECT ... WHERE id IN (...) có thể là 1 SQL.

1 source.load(...) bị retry 3 lần
    -> có thể tạo 3 backend attempts.
~~~

Do đó báo cáo **source loader invocations**, **DB statements/queries**, **batch sizes**, và **in-flight concurrency**. Tỷ lệ DB QPS trên API RPS tăng là một tín hiệu N+1, query fanout hoặc retry amplification.

### 11.3. Theo dõi nguồn ở trạng thái cold

Một dashboard warm-up nên overlay:

- `source_load_attempts_total` rate.
- Connection pool active/pending và DB CPU/IO/query p99.
- Invalidation events/s, loader successes/errors, retries.
- Caffeine/Redis hit ratio theo cùng cache region.
- API error-budget burn.

Nếu DB active connections chạm giới hạn trong khi L1/L2 miss tăng, **đừng tăng retry**. Nếu source vẫn khỏe nhưng cold duration kéo dài vì unique query cardinality quá cao, cân nhắc cache admission/limited prewarming, không nhất thiết tăng DB capacity.

### 11.4. Quan sát domain invalidation

Ví dụ event `ProductPriceChanged(revision=42)` được source commit rồi đi qua outbox, relay và L1 consumers:

~~~mermaid
sequenceDiagram
    participant D as DB commit
    participant O as Outbox relay
    participant I as Invalidator
    participant R as Redis L2
    participant P as Caffeine L1 pods
    D->>O: committed event rev42
    O->>I: deliver event
    I->>R: invalidate query/entity keys
    I->>P: fanout/revalidate generation
    Note over I,P: Đo lag, backlog, retry, skipped/lost event
~~~

Nên đo các chặng:

~~~text
commit -> outbox visible
outbox -> relay publish
relay -> consumer received
consumer received -> Redis invalidated
event -> individual pod L1 applied/revalidated
~~~

Không có transaction nguyên tử mặc định giữa DB commit, Redis DEL và mọi Caffeine L1; **event lag** là một chỉ số thực tế. Tránh đưa event ID/product ID vào metric labels; lưu correlation trong sampled traces/logs đã redact.

### 11.5. Event lag “thấp” nhưng correctness vẫn sai?

Nếu price update làm một product **mới lọt vào top-20** mà invalidator chỉ xóa các query pages đang chứa product ID, event có thể được xử lý trong 2 ms nhưng **query membership vẫn sai**. Dashboard cần synthetic correctness probes và `query_membership_mismatch_total`, không chỉ đo tốc độ consumer.

Tương tự, một stale-fill race `read → invalidate → put` có thể đưa snapshot cũ trở lại cache **sau khi** event được xử lý. Theo dõi revision regression/rejected stale publish, không suy “đã xóa key” là đã giải quyết mọi consistency.

### 11.6. Clock skew và source timestamps

Để đo `event_commit_to_apply_seconds` bằng timestamp từ nhiều máy, cần clock synchronization, nguồn timestamps có semantic thống nhất và bounds cho skew. Có thể dùng monotonic clock cho duration **trong cùng process**, còn cross-system lag cần timestamp/sequence có kiểm chứng hoặc age buckets. Đừng lấy giá trị âm/nhảy đột ngột làm lag thật rồi alert vô nghĩa.

## 12. PromQL và Grafana: từ metric contract đến panel cụ thể

Các truy vấn sau giả định **ứng dụng đã instrument những custom metrics ở phần 3**, Prometheus đang scrape chúng và exporter đặt tên đúng như ví dụ. Trước khi copy, xác nhận series, labels, histogram buckets, scrape interval và reset behavior. Chúng **không tự chạy** chỉ vì đã thêm Spring Cache dependency.

### 12.1. L1 valid hit ratio theo region

Định nghĩa `cache_access_total` được tăng **một lần cho mỗi lookup tại tầng đó**, `result` là một trong `hit|miss|error|rejected_stale`; `hit` có nghĩa value hợp scope/schema/freshness.

~~~promql
sum by (region) (
  rate(cache_access_total{tier="l1",result="hit"}[5m])
)
/
sum by (region) (
  rate(cache_access_total{tier="l1"}[5m])
)
~~~

Tỷ lệ này dùng mẫu số **tất cả L1 lookups**. Tại traffic quá thấp hoặc không có series, panel nên hiển thị **N/A** thay vì ngầm kết luận 0%/100%. Có thể nhân 100 và định dạng percent trong Grafana theo một quy tắc nhất quán.

### 12.2. L2 conditional valid hit ratio

~~~promql
sum by (region) (
  rate(cache_access_total{tier="l2",result="hit"}[5m])
)
/
sum by (region) (
  rate(cache_access_total{tier="l2"}[5m])
)
~~~

Đây là hit trên **những lookups thực sự đi tới L2**, không phải trên toàn bộ eligible requests. Trong lúc L1 hit gần 100%, L2 có quá ít samples, tỷ lệ L2 có thể dao động mạnh hoặc N/A; luôn đặt **L2 lookup volume** bên cạnh biểu đồ tỷ lệ.

### 12.3. Redis L2 lookup error rate

~~~promql
sum by (region) (
  rate(cache_access_total{tier="l2",result="error"}[5m])
)
/
sum by (region) (
  rate(cache_access_total{tier="l2"}[5m])
)
~~~

Nếu client bị timeout trước khi instrumentation chạy và không tăng counter, đây là **lỗ hổng đo lường**. Wrapper phải ghi `error` kể cả khi exception được ném; Prometheus scrape failure phải được giám sát riêng với `up` hoặc scrape health.

### 12.4. Source load QPS và cache miss pressure

~~~promql
sum by (region,source) (
  rate(cache_loader_total[5m])
)
~~~

Song song:

~~~promql
sum by (region) (
  rate(cache_access_total{tier="l1",result="miss"}[5m])
)
~~~

Không mong hai đường bằng nhau: một L1 miss có thể hit L2, một source batch phục vụ nhiều IDs, hoặc retry tạo nhiều loads. **Tỷ lệ giữa hai đường là dữ kiện chẩn đoán, không phải invariant cố định**.

### 12.5. Latency p95/p99 của source loader

Chỉ dùng truy vấn khi `cache_loader_duration_seconds_bucket` thực sự là histogram:

~~~promql
histogram_quantile(
  0.95,
  sum by (le,region) (
    rate(cache_loader_duration_seconds_bucket[5m])
  )
)
~~~

~~~promql
histogram_quantile(
  0.99,
  sum by (le,region) (
    rate(cache_loader_duration_seconds_bucket[5m])
  )
)
~~~

`histogram_quantile` tính **ước lượng từ buckets**. Không lấy average các p99 per-pod để làm fleet p99. Hãy **sum bucket rates theo `le` và đúng grouping trước**, chọn bucket boundaries đủ độ phân giải quanh SLO. Nếu dùng native histograms, cú pháp query có thể khác; kiểm Prometheus version và collection mode.

### 12.6. HTTP p99 theo route template

Trong các cấu hình Spring Boot/Micrometer phổ biến, `http.server.requests` có thể được Prometheus export thành series timer dạng `http_server_requests_seconds_*` khi histogram đã bật. **Ví dụ chỉ đúng nếu exposition của project thật có những names và labels này**:

~~~promql
histogram_quantile(
  0.99,
  sum by (le,uri) (
    rate(http_server_requests_seconds_bucket{
      uri="/api/products/{id}"
    }[5m])
  )
)
~~~

Nếu production không publish histogram buckets (chỉ `_sum`/`_count` hoặc percentiles khác), truy vấn trả no data. Cấu hình histogram distribution của HTTP server requests và kiểm `uri` đã normalize thành route template, không dùng raw path/product ID.

### 12.7. Freshness violations và scope mismatches

~~~promql
sum by (region) (
  increase(cache_freshness_violation_total[15m])
)
~~~

~~~promql
sum by (region) (
  increase(cache_scope_mismatch_total[15m])
)
~~~

Đây là **số lượng events được instrument**, không phải chứng minh “hệ thống an toàn tuyệt đối” nếu chưa có guards và synthetic probes. Với zero-tolerance policy, một positive count trên route nhạy cảm có thể cần escalations không phụ thuộc hit rate.

### 12.8. Cache source age p99 khi phục vụ response

~~~promql
histogram_quantile(
  0.99,
  sum by (le,region) (
    rate(cache_source_age_seconds_bucket{
      serve_class="fresh"
    }[5m])
  )
)
~~~

Tuổi nguồn được ghi **tại điểm phục vụ** từ `sourceReadAt` hoặc trusted revision semantics. Nếu chỉ đo age khi `cache.put`, panel sẽ đánh giá thấp giá trị cuối TTL. Với `stale grace` hãy tách `serve_class="stale_grace"` và histogram riêng.

### 12.9. Eviction/expiration pressure và Redis server data

Ở tầng Caffeine, đo theo region bằng binder/application wrapper. Ở Redis dùng counters từ exporter/`INFO`, nhưng metrics names và tags thay đổi theo phiên bản. Ví dụ **giả định exporter phát** `redis_evicted_keys_total`:

~~~promql
sum by (instance) (
  rate(redis_evicted_keys_total[5m])
)
~~~

Nếu exporter thực tế là `redis_evicted_keys` (không `_total`), **chỉnh tên series theo exposition thật**. Counter rate nên phân biệt reset sau Redis restart/failover, thiếu samples và đổi role; dashboard cũng cần panel `used_memory/maxmemory`, replica lag, source loader QPS.

### 12.10. Source amplification factor

Với `source_load_attempts_total` được instrument theo logical loader attempts và HTTP requests trên route:

\[
A_{\mathrm{source}} =
\frac{\mathrm{SourceAttemptRate}}
{\mathrm{EligibleRequestRate}}
\]

Đây là **source attempts per eligible API request**, không nhất thiết phải nhỏ hơn 1 nếu một request sinh nhiều query loads. So với baseline **cùng route và traffic mix**; đột ngột từ 0,02 lên 1,2 có thể là N+1, cold set hoặc retry amplification. Khi concurrency/traffic thấp, hiển thị N/A thay vì chia mẫu gần zero rồi gây spike không có ý nghĩa.

### 12.11. Chú ý counter reset và cửa sổ đo

Counter của pods/Redis có thể reset khi restart. Dùng `rate()/increase()` trên counters trước khi cộng series theo nhóm; đừng lấy chênh raw counter aggregate có reset/rollout rồi suy miss spike. Ở cửa sổ 1 phút có ít samples, p99 histogram ước lượng có thể biến động nhiều; cung cấp 5m/30m views và traffic volume để người đọc đánh giá độ tin cậy.

### 12.12. Cảnh báo bằng ngưỡng dựa trên histogram buckets

Nếu SLO đặt “99% API requests không quá 150 ms”, một **SLI dưới ngưỡng latency** đo được trực tiếp bằng histogram cumulative bucket `le="0.15"` khi có bucket này. Không lấy p99 ước lượng rồi tính SLO availability. Cần chọn bucket biên đúng, counter mẫu số có cùng scope/route và loại trừ các request types không thuộc SLO theo quy tắc đã duyệt.

## 13. Trace waterfall: tìm latency ở L1, Redis, loader hay request fanout

Metrics trả lời “bao nhiêu và khi nào”; tracing trả lời “**request cụ thể đã đi qua những bước nào**”. Khi API p99 tăng từ 40 ms lên 300 ms, dashboard tổng quan nên có liên kết từ p99 panel tới một trace liên quan, không phải chỉ trỏ về CPU graph.

### 13.1. Một request trace minh họa

~~~text
HTTP GET /api/products/{id}              145 ms
  |- authorize scope                       3 ms
  |- cache L1 GET product_card             0.2 ms -> MISS
  |- cache L2 GET product_card            10 ms   -> MISS
  |- source loader product_card           113 ms
  |    |- hikari pool wait                 35 ms
  |    |- SQL SELECT product_card          72 ms
  |    |- mapping/validation                6 ms
  |- cache L2 SET                           8 ms
  |- cache L1 PUT                           0.2 ms
  |- JSON serialize / response              10.6 ms
~~~

Đây là một trace **giả định**, các durations có thể trùng/overlap và không được cộng máy móc nếu spans chạy song song. Điểm quan trọng là nhận ra 35 ms chờ pool + 72 ms DB, không đổ lỗi cho Redis GET 10 ms chỉ vì request miss cache.

### 13.2. Span attributes nên có, với cardinality có kiểm soát

~~~text
cache.region = product_card
cache.tier = l1 | l2
cache.operation = get | put | invalidate
cache.outcome = hit | miss | error | rejected_stale
cache.policy_version = v4
cache.source_revision_class = current | behind | unknown
cache.fallback = allowed_source | allowed_stale | safe_error
db.query.class = product_card_by_id
service.route = /api/products/{id}
~~~

Không ghi raw keys, product IDs, SQL bind values, private responses, tokens hoặc full user identifiers vào spans. Nếu thật sự cần correlate một key trong forensic, dùng safe fingerprint trong **sampled secure traces**; không làm nó thành metric label.

### 13.3. Trace links giữa invalidation và read

Domain event consumer có thể gắn trace context hoặc event correlation ID riêng từ DB outbox relay tới Redis DEL và local L1 invalidate. Một request đọc value cũ sau event nên có đủ dấu vết:

~~~text
ProductChanged rev23 committed
  -> event published
  -> Redis invalidated
  -> pod-A applied L1 event

Read on pod-B:
  L1 hit rev22
  pod-B event consumer was disconnected
~~~

Đó là tình huống **invalidation propagation/reconciliation**, không thể chẩn đoán chỉ bằng Redis `keyspace_hits`.

### 13.4. Sampling và tail-based trace

Sampling tất cả requests có thể quá đắt khi RPS cao; đặc biệt các cache hits cực nhanh tạo hàng triệu spans ít giá trị. Có thể:

- Head sample tỷ lệ nhỏ cho traffic bình thường.
- Tail sample errors, high-latency hoặc `rejected_stale`/scope mismatch.
- Giữ correlation cho batch source loader/redis timeout khi cần điều tra.
- Redact sensitive attributes và đặt retention riêng.

Nếu tail sampler không nhận toàn bộ trace hoặc traces bị dropped do collector overload, dashboard phải hiển thị **trace sampling/ingest health**; vắng trace không có nghĩa request không tồn tại.

### 13.5. Không lấy average của per-request spans để thay p99

Trace được lấy mẫu có bias; một số spans chồng nhau; một request có thể có 20 entity lookups nhưng chỉ một source batch. Histogram metrics đo toàn bộ request path phù hợp hơn cho alert p95/p99; tracing giúp drill-down nguyên nhân. Hai công cụ bổ sung, không thay thế nhau.

## 14. Quan sát tính đúng đắn: freshness, scope, invalidation và negative cache

Một dashboard cache cần có **correctness lane** độc lập với latency. Caffeine/Redis chỉ biết key/value đã có hay chưa; các thư viện không tự biết cached value vẫn có quyền phục vụ theo nghiệp vụ.

### 14.1. Metadata phục vụ validation

Một cache snapshot có thể mang:

~~~json
{
  "schemaVersion": 5,
  "value": {
    "productId": "P123",
    "name": "Ổ SSD 1 TB",
    "displayPriceMinor": 1250000
  },
  "scopeFingerprint": "public:t42:vi:VND:retail",
  "sourceRevision": 23,
  "sourceReadAt": "2026-12-05T02:00:00Z",
  "freshUntil": "2026-12-05T02:00:20Z"
}
~~~

Đây là schema minh họa, không phải data structure bắt buộc. App cần kiểm:

1. `schemaVersion` được hỗ trợ?
2. `scopeFingerprint` có đúng tenant/visibility/currency/locale của request?
3. `now < freshUntil` trước khi serve như fresh?
4. Nếu contract đòi revision tối thiểu, `sourceRevision >= revisionFloor` không?
5. Nếu query result ID list, membership/order/count còn trong policy không?

Nếu điều kiện sai, tăng `cache_freshness_violation_total` hoặc `cache_scope_mismatch_total` và **không phục vụ sai**. Không chỉ ghi metric rồi vẫn trả body.

### 14.2. Đếm "stale served" khác "stale rejected"

~~~text
Stale rejected:
  value đã quá freshUntil, service chặn và bounded-requery/error.

Stale grace served:
  value đã quá freshUntil nhưng còn trong approved grace,
  nguồn lỗi và endpoint policy cho phép phục vụ.

Unapproved stale served:
  value quá policy deadline hoặc scope/permission sai,
  phải coi là correctness violation/incident.
~~~

Dashboard cần tách rõ cả ba. Một `stale_grace_total` tăng sau upstream outage có thể là graceful degradation đúng contract; `freshness_violation_total` tăng trên đường checkout/authorization là vấn đề khác.

### 14.3. Synthetic probes có nguồn kiểm chứng

Với một tập **fixture không nhạy cảm** do nhóm quản lý:

~~~text
probe product P123 revision 10:
  API should display name, currency, scope of revision 10.

writer commits revision 11:
  record commit/event timestamp.

probe until every configured cache tier converges:
  L1 pod A/B/C, Redis L2, CDN PoP 1/2.

assert:
  no stale beyond permitted budget,
  no cross-tenant response,
  correct sorting/membership if predicate affected.
~~~

Số lượng test fixtures nhỏ và control request rate có bounds; không dùng dữ liệu/keys người dùng thật, không tạo “poisoning probes” trên production routes không được cho phép.

### 14.4. Invalidation lag và correctness không phải cùng một metric

`event_commit_to_l1_apply_seconds = 20ms` chỉ cho biết một event đã được nhận/áp dụng ở pod theo định nghĩa đo. Nếu event bị mất hoặc dependency mapping không bao phủ query page, một số key vẫn sai vô thời hạn tới TTL. Do đó cần:

- Event backlog/consumer liveness/replay gap.
- Source vs cached revision probes.
- Query membership/order/count probes, nhất là khi product mới lọt vào top-N.
- Scope/authorization checks ở điểm phục vụ.

### 14.5. Negative caching cũng phải được quan sát

`SOURCE_NOT_FOUND` là kết luận từ nguồn đáng tin theo đúng scope; `SOURCE_UNAVAILABLE` là lỗi tạm thời. Nếu DB timeout bị biến thành cached empty/404, hit ratio sẽ **tăng** trong khi correctness giảm nghiêm trọng.

Nên instrument:

~~~text
cache_negative_served_total{region}
cache_negative_inserted_total{region,source_result="not_found"}
cache_negative_rejected_total{region,cause}
source_unavailable_total{source}
query_empty_result_total{region}
~~~

Không dùng `source_result` với giá trị raw exception text; chỉ dùng enum có giới hạn. Phân biệt empty query hợp lệ với absence do search-index/DB timeout; thêm synthetic probe cho create/delete events có thể biến query empty thành non-empty.

## 15. Ví dụ dữ liệu: đọc một snapshot dashboard ở ba trạng thái

Giả sử một endpoint catalog có **1.000 eligible logical cache reads/s**, mỗi read chỉ cần một key và mỗi source load thành công tương ứng một loader attempt (trong ví dụ toán học này bỏ qua multi-key requests, retries và single-flight). Bảng dưới là dữ liệu **giả lập** phục vụ học cách đọc dashboard:

| Kịch bản | L1 valid hit | L2 conditional valid hit | Clean source loads/s ước lượng | Tín hiệu cần ưu tiên |
| --- | ---: | ---: | ---: | --- |
| Steady state | 80% | 90% | 20 | API p99 và stale budget ổn |
| New pod/L1 cold | 10% | 90% | 90 | Redis GET ↑, DB tăng vừa phải |
| Redis L2 cold và L1 cold | 10% | 10% | 810 | DB có nguy cơ quá tải |
| Redis outage, L1 vẫn 80% hit | 80% | N/A vì L2 error | Tùy fallback budget, không áp công thức clean | Client timeout, source breaker, safe errors |

### 15.1. Giải từng dòng

**Steady state:**

\[
1.000(1-0,8)(1-0,9)=20
\]

**L1 cold nhưng L2 warm:**

\[
1.000(1-0,1)(1-0,9)=90
\]

**L1 và L2 đều cold:**

\[
1.000(1-0,1)(1-0,1)=810
\]

Ba kết quả chỉ đúng trong giả định **các lookups không bị error và mọi miss cần một source load**. Ở Redis outage, `H_2` không còn là một clean hit probability có nghĩa cho toàn bộ traffic; phải hiển thị **L2 error rate**, **source fallback attempts**, **source shed/errors** và **API SLI**. Đừng viết `H_2=0` rồi suy 200 loads/s nếu policy thực tế trả safe error, dùng stale-allowed L1 hoặc circuit breaker.

### 15.2. Nếu một request có 20 entity keys?

Với endpoint search trả 20 products, 1.000 requests/s có thể tạo tới 20.000 entity lookups/s khi không batch/hit local; một `query_page` hit không bảo đảm entity cache hit. Source SQL thực có thể là:

- Một ID-page query + một batch entities query.
- Nhiều `findById` queries nếu resolver làm N+1.
- Không có query nào nếu cả query và entities đều hit.

Vì vậy bảng phải có một **panel requests → logical lookups → source loads → DB statements** để người xem không lấy số đơn vị khác nhau cộng/trừ tùy tiện.

### 15.3. Phân tích từ số liệu mà không đổ lỗi nhầm

Nếu từ steady chuyển sang L1 cold, DB QPS chỉ tăng từ 20 lên 90 trong ví dụ và API latency vẫn trong SLO, đó có thể là **warm-up chấp nhận được**. Nếu L2 cold khiến dự báo 810 loads/s vượt source budget 100/s, dashboard cần phản ánh **bulkhead đang shed/batch/coalesce**, không tìm cách đẩy toàn bộ 810 calls xuống DB.

### 15.4. Không chia với mẫu không có traffic

Trong 5 phút, một region chỉ có 3 requests và 2 hits có hit ratio 66,7%; nó không tương đương vùng có 1.000.000 requests và ratio 66,7%. Luôn đặt **sample volume** bên cạnh tỷ lệ. Với samples quá thấp, hiển thị N/A hoặc confidence indicator; không đưa một tỷ lệ ít dữ liệu làm thứ tự ưu tiên incident.

## 16. Case study: rolling restart làm Caffeine L1 lạnh, Redis vẫn ấm

Team triển khai phiên bản mới của catalog API; 8 pods được restart theo rolling strategy. Redis shared cache **vẫn giữ đủ hot keys**. Họ muốn biết cold-start ảnh hưởng tới end-user và DB ra sao.

### 16.1. Timeline minh họa trong 10 phút

Các con số giả định có điều kiện theo traffic khoảng 1.000 logical reads/s; không phải số liệu production:

| Thời điểm | L1 hit | L2 hit trên L1 misses | Source load/s ước lượng | API p99 | Giải thích |
| --- | ---: | ---: | ---: | ---: | --- |
| Trước deploy | 80% | 90% | 20 | 90 ms | Baseline |
| +1 phút | 30% | 90% | 70 | 135 ms | Pods mới đọc Redis nhiều |
| +3 phút | 55% | 90% | 45 | 115 ms | Caffeine warm dần |
| +5 phút | 70% | 90% | 30 | 100 ms | Hot keys phần lớn trở lại |
| +10 phút | 80% | 90% | 20 | 90 ms | Đạt tiêu chí exit |

### 16.2. Kỳ vọng trên dashboard Cold / Warm-up

~~~text
Deployment marker: 10:00:00
New pods starting: 10:00–10:04
L1 hit: dip then recover
L2 conditional hit: ~90% mostly stable
Redis GET QPS: peak during L1 miss period
DB load: small temporary increase, under source budget
API p99: rises but stays within approved deployment SLO
Stale/scope violations: zero
~~~

Nếu toàn bộ hệ hiển thị L1 hit xuống 0% cùng lúc nhưng deploy rollout thực tế theo nhóm nhỏ, hãy kiểm metric tags và aggregation; có thể do **restart counters, data gap hoặc thay cache-key namespace** chứ không chỉ pods mới.

### 16.3. Quyết định phù hợp

Nếu source budget cho phép và p99 không vượt threshold, cứ để cache **tự warm theo nhu cầu**. Không nhất thiết prewarm toàn bộ 500.000 products; việc đẩy cold keys vào cache có thể làm hot keys bị evict và tăng DB load.

Nếu spike quá cao:

- Giảm rollout concurrency hoặc delay giữa batches.
- Rate-limit/prewarm **hot working set** có giới hạn.
- Kiểm Redis L2 hit thực; nếu cao, đừng purge Redis để “làm sạch”.
- Dùng local single-flight cho hot keys; nếu cần, cache-aware load shedding.
- Kiểm startup readiness không cho pod nhận 100% traffic trước khi một vài phụ thuộc thiết yếu sẵn sàng, nhưng tránh vô hạn prewarm gate.

### 16.4. Các dấu hiệu cho thấy không chỉ là L1 cold

- L2 hit cũng rơi xuống thấp → có thể đổi key version/flush Redis/shared eviction.
- Redis errors tăng → outage tương ứng, không phải clean misses.
- DB p99 tăng khi query count không tăng → source I/O/lock/pool issue.
- `freshness_violation_total` tăng → warm-up đang phục vụ snapshots sai.
- Query key cardinality tăng mạnh → new feature/filter hoặc admission problem.

### 16.5. Điều kiện exit đo bằng nhiều tín hiệu

Một tiêu chí minh họa:

~~~text
For at least 10 consecutive minutes:
    L1 hit within 5 percentage points of comparable baseline
    L2 healthy and source load/s below capacity threshold
    API p99 within deployment allowance
    no extra error-budget burn
    zero scope/freshness violations
~~~

“Within 5 points” chỉ là giả định được dùng ở đây; nếu region có read rate thấp và baseline dao động mạnh, cần threshold/traffic floor khác. Chế độ dashboard không phải một machine-state tuyệt đối; đánh giá cùng deploy annotations và workload.

## 17. Case study: Redis outage, fallback về DB và khả năng cache stampede

Một sự cố Redis network khiến L2 GET timeouts tăng, trong khi phần lớn pods vẫn có Caffeine hot set. Nếu operator chỉ nhìn API p95 trong phút đầu, có thể tưởng hệ ổn; khi có rolling restart hoặc L1 entries expire, hàng nghìn requests có thể chuyển sang fallback cùng lúc.

### 17.1. Timeline giả định

| Thời điểm | Redis client | Caffeine L1 | Source DB | API | Ý nghĩa |
| --- | --- | --- | --- | --- | --- |
| T0 (bình thường) | L2 errors ~0 | L1 hit 80% | 20 loads/s | p99 90 ms | Baseline |
| T+10s | L2 timeout tăng | L1 hit còn 80% | Bounded fallback bắt đầu | p99 tăng nhẹ | L1 che phần lỗi |
| T+1m | L2 95% lookups error | L1 hit còn 70% do TTL | DB inflight tăng | p99 và errors tăng | Nguy cơ fallback storm |
| T+2m | Redis vẫn lỗi | Một số pods restart, L1 cold | Pool sát giới hạn | 503/safe errors tăng | Source bulkhead bảo vệ DB |
| T+5m | Redis reconnect/healthy | L1 warm lại dần | DB QPS giảm | SLO bắt đầu phục hồi | Kiểm stale/regression sau failover |

Các giá trị là **giả lập**; chính sách fallback phải xác định một số API có thể dùng stale grace, một số phải trả safe error, một số có thể đọc source trực tiếp. Không dùng bảng này để suy mọi requests sẽ gọi DB.

### 17.2. Trục thời gian phải đồng bộ theo incident

~~~mermaid
flowchart TD
    E["Redis client timeouts tăng"] --> L{"Caffeine L1 còn đủ hot?"}
    L -->|Có| H["User impact ban đầu có thể thấp"]
    L -->|Không| F["Fallback requests tăng"]
    H --> X["L1 TTL/restart xảy ra"]
    X --> F
    F --> B{"Source bulkhead dưới ngưỡng?"}
    B -->|Có| S["Bounded DB load / permitted grace"]
    B -->|Không| D["Shed load / safe error"]
    S --> R["Redis recovery + guarded warm-up"]
    D --> R
~~~

Tập trung vào `cache_fallback_total`, Redis client `error`, DB pool pending, single-flight waiters và API SLO để thấy **hệ quả nối tiếp**, thay vì chỉ panel “Redis down”.

### 17.3. Những tín hiệu cần kiểm sau Redis phục hồi

- Redis node `role`, replication lag/offset, failover timestamps.
- Client reconnect/GET p95/p99 và errors đã giảm chưa.
- L1 pods có còn giữ stale values do event fanout mất kết nối không.
- `cache_version_regression_total` và source revision floor có tăng sau failover không.
- Source loader QPS giảm có theo việc L2 warm, hay API vẫn bypass vì circuit breaker chưa reset?
- Có negative cached results do source timeout sai phân loại không?

Không chỉ thấy `redis_up=1` rồi đóng incident: ứng dụng có thể tiếp tục lỗi connection pool, stale cached state hoặc background warm-up overload.

### 17.4. Runbook phản ứng ban đầu

1. Xác định route/region và user impact bằng API good-request SLI, không chỉ Redis health.
2. Kiểm L1 hit và L2 error theo **cùng thời gian**.
3. Bảo vệ DB/source bằng bounded fallback, source concurrency cap, deadline và retry budget; tránh `catch Redis Exception → unlimited DB query`.
4. Chỉ phục vụ stale grace đối với endpoint/representation được policy phê duyệt, có retained copy và hard deadline.
5. Với price checkout/stock/permission, kiểm nguồn đáng tin hoặc trả safe error; không đổi correctness lấy availability vô giới hạn.
6. Khi Redis hồi phục, hạn chế warm-up burst, quan sát revision/freshness và chỉ bật lại traffic đầy đủ khi các guard đạt.

### 17.5. Alert phụ thuộc gì?

Một page on-call hợp lý khi Redis error rate tăng **và** có SLO burn, source capacity danger hoặc cache không còn fallback an toàn. Một alert phụ về Redis error thấp nhưng L1 đang che lỗi vẫn nên gửi notification để sửa trước khi rolling restart. **Correctness violation** luôn là đường alert riêng, không chờ HTTP errors.

### 17.6. Phân biệt Redis lạnh với Redis unreachable

~~~text
L2 MISS:
  Redis trả lời key không tồn tại, client request thành công.
  Có thể dùng source loader theo budget.

L2 UNAVAILABLE:
  Request timeout/network/auth/connection problem.
  Không biết key có tồn tại không.
  Không ghi MISS/NOT_FOUND rồi tính hit ratio như bình thường.
~~~

Nếu dashboard gộp cả hai thành “cache miss”, bạn sẽ chẩn đoán Redis outage là **lạnh bất thường** và có thể đề xuất prewarm đúng lúc Redis đang unreachable, làm incident tệ hơn.

## 18. Alert design: dùng SLO, source pressure và correctness thay vì hàng chục ngưỡng hit ratio

Dashboard hiển thị nhiều panels; alert chỉ nên **đánh thức người cần hành động** khi có vấn đề ảnh hưởng mục tiêu. Một hit ratio dip ngắn không nhất thiết đáng page.

### 18.1. Phân loại ba mức signal

| Mức | Ví dụ | Hành động |
| --- | --- | --- |
| **Page / urgent** | API SLO burn nhanh, cross-tenant scope mismatch, freshness hard deadline violation trên endpoint nhạy cảm, DB pool kiệt khi Redis lỗi | On-call xử lý ngay, containment theo runbook |
| **Ticket / working hours** | L2 eviction pressure tăng dần, Caffeine hit giảm do long-tail query, Redis memory không còn headroom | Tune capacity/TTL/admission theo dữ liệu |
| **Informational annotation** | Rolling deploy, expected Caffeine cold start, cache key schema bump, planned warmup | Phục vụ correlation, không tự làm alarm |

### 18.2. Alert hit ratio phải có ngữ cảnh

Một rule dạng “hit ratio thấp” nên có:

~~~text
region = product_card
eligible lookups/s >= traffic floor
no expected deploy/warmup-only explanation
deviation from comparable baseline > allowed band
AND user latency/source load impacted or forecast source pressure
FOR sustained window with hysteresis
~~~

Không áp một ngưỡng 80% cho `query_page` có high cardinality và `category_label` hot; chúng có baseline và miss cost khác nhau.

### 18.3. Multi-window SLO burn

Nếu API có **error budget** theo SLO, có thể quan sát burn rate trên **cửa sổ ngắn và dài** để phân biệt sự cố đột ngột với vấn đề kéo dài. Ví dụ thiết kế lý thuyết:

\[
\mathrm{ErrorBudgetBurnRate} =
\frac{\mathrm{ObservedBadRequestFraction}}
{1-\mathrm{TargetSLI}}
\]

Giả sử target availability 99,9%, bad fraction 1% trong cùng population/window:

\[
\mathrm{BurnRate}=\frac{0,01}{0,001}=10
\]

Nó có nghĩa tốc độ tiêu ngân sách lỗi gấp **10 lần tốc độ phân bổ đều** trong cửa sổ xét; không phải số phút còn lại chính xác. Phải định nghĩa valid requests, error classification, sample coverage và window; không dùng Redis hit ratio làm tử số của API SLO.

### 18.4. Alert cho source protection

Một ngưỡng **source active concurrency** cần hiểu pool max, timeout, queue length, DB CPU và query latency. Ví dụ:

~~~text
if source_load_inflight > approved_budget
   AND db_pool_pending_threads > 0
   AND API SLO burn increasing:
    page on-call: source overloaded during cache degradation

if Redis errors rise but source & API still healthy:
    warning: dependency degraded, check L1 expiry/rollout risk
~~~

Không đặt automatic `FLUSHALL`/restart all pods để “khôi phục” vì nó có thể làm mất toàn bộ hot set. Control actions cần được runbook review và có rollback.

### 18.5. Correctness alerts không được mute theo cold mode

Ví dụ `cache_scope_mismatch_total > 0`, cached authorization allow sau revocation, hoặc source revision regression vượt hard contract là sự kiện **cần điều tra độc lập** với deploy warm-up. Không tự động tắt alert chỉ vì có change window.

### 18.6. Alert no-data và telemetry outage

Nếu `/actuator/prometheus` không scrape được hoặc Redis exporter ngừng hoạt động, các panel có thể trống chứ không phải metric bằng 0. Theo dõi scrape target `up`, sample freshness, expected-series presence và collector backpressure. Một dashboard báo tất cả 0 vì exporter chết **không phải trạng thái bình thường**.

## 19. Dashboard as code: từ cấu hình instrumentation đến panel có version

Một dashboard vận hành tốt không nên được tạo bằng những thay đổi thủ công chỉ một người biết. Cần lưu **schema metric, queries, panel layout, alert rules, baseline và runbook** theo phiên bản cùng quy trình review. Không nhất thiết phải gắn dashboard vào một repository cụ thể trong bài học này; nguyên tắc là **có thể tái tạo và kiểm chứng**.

### 19.1. Spring Boot Actuator/Micrometer: cấu hình minh họa

Với ứng dụng có Actuator, Micrometer registry và Prometheus exporter dependencies tương ứng, cấu hình có thể bắt đầu bằng:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: "health,info,prometheus"
  metrics:
    tags:
      application: "catalog-api"
    distribution:
      percentiles-histogram:
        http.server.requests: true
~~~

**Lưu ý về version:** property names, metric names, default URI labels và histogram behavior cần xác minh theo Spring Boot/Micrometer phiên bản dự án. Đường `/actuator/prometheus` phải được giới hạn qua network/auth/access policy; không công khai tùy tiện các thông tin hạ tầng và labels.

Chỉ thêm cấu hình trên **không tạo** `cache_access_total`, `cache_freshness_violation_total`, `cache_invalidation_lag_seconds_bucket`; chúng cần application instrumentation của chính hệ thống.

### 19.2. Thiết lập metric contract trước khi dựng panels

~~~yaml
cacheMetricContract:
  access:
    name: cache_access_total
    type: counter
    labels: [region, tier, result]
    resultValues: [hit, miss, error, rejected_stale]
    invariant: "one outcome per logical lookup at that tier"
  source:
    name: cache_loader_total
    type: counter
    labels: [region, source, result]
  age:
    name: cache_source_age_seconds
    type: histogram
    labels: [region, serve_class]
  correctness:
    name: cache_scope_mismatch_total
    type: counter
    labels: [region]
~~~

Đây là **minh họa YAML contract**, không phải file cấu hình Prometheus hay Spring có thể chạy trực tiếp. Nó giúp người viết code, metrics và dashboard thống nhất names, labels, definitions. Mọi bổ sung enum result hoặc thay đổi semantics phải được review và version hóa để panel không so các series không tương thích.

### 19.3. Recording rules cho những truy vấn thường dùng

Ví dụ dạng Prometheus rules khi metrics đúng như contract:

~~~yaml
groups:
  - name: catalog-cache-observability
    interval: 30s
    rules:
      - record: catalog:cache_l1_valid_hit_ratio:rate5m
        expr: |
          sum by (region) (
            rate(cache_access_total{tier="l1",result="hit"}[5m])
          )
          /
          sum by (region) (
            rate(cache_access_total{tier="l1"}[5m])
          )

      - record: catalog:cache_l2_error_rate:rate5m
        expr: |
          sum by (region) (
            rate(cache_access_total{tier="l2",result="error"}[5m])
          )
          /
          sum by (region) (
            rate(cache_access_total{tier="l2"}[5m])
          )

      - record: catalog:cache_source_loads:rate5m
        expr: |
          sum by (region) (
            rate(cache_loader_total[5m])
          )
~~~

Thực tế cần bổ sung `environment`/`service` isolation nếu nhiều services cùng gửi metrics vào Prometheus; ví dụ trên cố ý rút gọn và **chỉ hợp lý trên một dataset đã scope đúng**. Nếu metrics đã có label `service` thì grouping/filters phải giữ nó hoặc lọc rõ; không được trộn nhiều services vào một ratio.

### 19.4. Phiên bản dashboard và ngưỡng

Một dashboard spec nên ghi:

~~~text
dashboardId: caching-overview-v3
owner: Platform / Catalog
metricContractVersion: 2
dataSources: Prometheus, traces, Redis exporter, DB metrics
panels:
  - api_sli
  - l1_hit_by_region
  - l2_conditional_hit_by_region
  - l2_error_rate
  - source_load_by_region
  - api_p99_and_db_pool
  - source_age_p99
  - invalidation_lag_p99
  - cache_scope_mismatch
links:
  - cold-warmup
  - incident-triage
  - cache-runbook
changeAnnotations:
  - deploy
  - cache-namespace-bump
  - cache-purge
  - redis-failover
~~~

Đây là **đặc tả kiến trúc**, không phải JSON import trực tiếp được vào Grafana. Khi triển khai dashboard as code, dùng provisioning/Terraform/Grafana API hoặc định dạng được team hỗ trợ, rồi kiểm lại panel query thật trên môi trường test.

### 19.5. Kiểm tra quyền và retention

- Prometheus/Grafana/traces không nên lộ Redis endpoints, secrets hay private requests cho người không có quyền.
- Giới hạn retention của high-resolution traces để quản lý cost.
- Low-cardinality metrics giữ lâu để so xu hướng; forensic request details chỉ lưu trong hệ thống được cấp quyền.
- Dashboard datasource secrets phải nằm trong secret manager/connection config, không hardcode.
- Khi làm report hoặc screenshot chia sẻ, ẩn tenant IDs, raw URLs/tokens và dữ liệu người dùng.

### 19.6. Mỗi panel phải có checklist chất lượng

Trước khi merge dashboard, người review cần thử:

1. **Metrics có tồn tại** trên exposition và labels đúng schema.
2. Query có xử lý scrape gap, counter reset và low traffic hợp lý.
3. P95/p99 dùng đúng histogram, không average percentiles theo pod.
4. Cùng numerator/denominator trong hit ratio có cùng region/tier/scope.
5. Có traffic volume cạnh tỉ lệ và error/timeout riêng.
6. Có time range, baseline, deploy/incident annotations và drill-down.
7. Panel correctness/freshness không biến mất khỏi overview.
8. Dashboard không tiết lộ data qua labels/URL.
9. Alert có owner/runbook và không page vô nghĩa khi warm-up hợp lệ.
10. Một fault test tạo biến động dự kiến trên đúng panel.

## 20. Kiểm thử dashboard bằng fault injection có kiểm soát

Một dashboard chỉ được xem là đáng tin khi nhóm **chủ động tạo ra các điều kiện đã biết** và xác minh panel/alert phản ánh đúng. Thực hiện trên staging/lab với nguồn và dữ liệu giả; không tạo Redis outage hoặc phá nguồn production khi chưa có quyền và change plan.

### 20.1. Test A — warm cache bình thường

~~~text
Given:
  1.000 logical cache reads/s ở catalog fixture, 1 key/request.
  Caffeine L1 có hot set, Redis L2 đã warm.
When:
  Chạy workload trong 10–20 phút.
Then:
  L1 valid hit ổn định quanh baseline của fixture.
  L2 conditional hit có đủ sample volume và ổn định.
  DB/source loader attempts nằm dưới source budget.
  p95/p99/GC/Redis errors trong SLO; zero correctness violations.
~~~

Kiểm panel traffic, counters, durations và source requests cùng lúc. Không tuyên bố test pass chỉ vì L1 hit đạt 90%.

### 20.2. Test B — rolling restart, chỉ L1 lạnh

~~~text
Given:
  Redis L2 giữ hot keys.
When:
  Restart một pod test bằng rolling deployment.
Then:
  L1 hit của pod vừa restart giảm rồi hồi phục.
  Redis L2 lookup/s tăng, L2 hit vẫn cao.
  DB QPS không tăng tương ứng với toàn bộ L1 misses.
  Deploy annotation xuất hiện đúng thời điểm.
~~~

Nếu panel chỉ hiển thị fleet average, test phải chứng minh có drill-down theo pod để thấy cold pod.

### 20.3. Test C — shared Redis cold nhưng kết nối khỏe

~~~text
Given:
  Test-only Redis keys thuộc namespace riêng.
When:
  Bump cache key schema version hoặc expire namespace test.
Then:
  L2 MISS tăng (không phải ERROR).
  Source loads/s và DB QPS tăng theo giới hạn.
  Warm-up progress và exit conditions có thể quan sát.
~~~

Không dùng `FLUSHALL` trên Redis instance chung; versioned test namespace phù hợp hơn để an toàn và reproducible.

### 20.4. Test D — Redis timeout/network unavailable

~~~text
Given:
  Tên region product_card, test connection có fault injection.
When:
  Redis GET timeout có kiểm soát.
Then:
  L2 result=error tăng, result=miss KHÔNG bị tăng giả.
  cache_fallback_total{cause="redis_timeout"} tăng.
  source loader concurrency bị giới hạn; safe errors/grace theo policy.
  API p99/error SLI phản ánh tác động thật.
~~~

Thử thêm khi Caffeine hot và khi Caffeine cold để thấy **L1 che sự cố** ở bước đầu nhưng fallback có thể nguy hiểm về sau.

### 20.5. Test E — TTL đồng bộ gây periodic wave

~~~text
At T0:
  Nạp một nhóm hot keys test cùng TTL ngắn.
At T0+TTL:
  Gửi cùng hot workload.
Expected:
  Distinct miss burst, Redis expired keys ↑,
  source loader concurrency và coalescing hiện rõ.
After fix:
  TTL jitter trong freshness budget làm phân tán burst.
~~~

Dashboard resolution cần đủ nhỏ để thấy wave; một avg 15 phút có thể che toàn bộ spike vài giây.

### 20.6. Test F — Redis memory-pressure eviction

~~~text
Use isolated Redis with bounded maxmemory and test data.
Cause keys to be evicted according to configured policy.
Expected:
  evicted_keys ↑ (khác expired_keys).
  Redis memory pressure chart và L2 misses cùng biến động.
  Keyspace hit ratio Redis không được mô tả như app-specific.
~~~

Nếu `noeviction` thì Redis có thể từ chối writes thay vì tự evict. Điều đó cần hiện ở **write error rate** và source/cache warm-up behavior, không nên ép kết quả luôn là `evicted_keys ↑`.

### 20.7. Test G — local Caffeine capacity eviction

~~~text
Caffeine maximumSize=100, fixture hot/cold IDs lớn hơn.
Expected:
  estimatedSize bounded, hit ratio thay đổi theo skew.
  eviction counters thể hiện capacity pressure.
  DB/source impact phụ thuộc Redis L2 hits.
~~~

Không assert victim ordering chính xác trừ khi provider contract yêu cầu. Nhận ra Caffeine capacity eviction khác TTL expiration.

### 20.8. Test H — Redis recover/failover và revision regression

~~~text
Simulate test Redis failover or revert a test cache value
to an older sourceRevision while DB fixture remains newer.
Expected:
  client reconnect/role change annotated,
  cache_version_regression_total / rejected_stale tăng nếu guarded,
  no incorrect response served beyond source contract.
~~~

Nếu guard không tồn tại, đó là gap thiết kế cần ghi vào dashboard/ADR; một Redis `up=1` không đủ để chứng minh data monotonic.

### 20.9. Test I — invalidation event delayed/lost ở một pod

~~~text
Given:
  Source commits product revision42, outbox event phát.
When:
  Pod-B event consumer bị disconnect trong lab.
Then:
  invalidation lag/replay gap hoặc listener-untrusted metric tăng.
  Pod-B revalidate/clear L1 theo policy khi reconnect.
  correctness probe nhận ra stale scope/version nếu chưa khắc phục.
~~~

Redis DEL không làm local Caffeine tự xóa. Một consumer group dùng chung cũng không tự broadcast cho mọi pods; đo delivery theo topology thực.

### 20.10. Test J — stale-fill race sau invalidation

~~~text
1. Loader A đọc source revision20, pause trước cache.put.
2. Writer commit revision21, invalidation được áp dụng.
3. Resume A, thử publish revision20.
4. Expect stale-fill guard reject hoặc readers dùng generation mới.
5. Dashboard ghi rejected publish/revision regression đúng.
~~~

Dùng latch/barrier tạo concurrency deterministic, không chỉ sleep. Test cả L1 và L2 nếu hai tầng có separate put paths.

### 20.11. Test K — DB source timeout, negative result không bị cache

~~~text
Source returns UNAVAILABLE when queried for P999.
App must not count this as source NOT_FOUND or cache EMPTY.
Expected:
  source_unavailable_total ↑
  cache_negative_inserted_total does not rise
  fallback/safe error matches endpoint policy
~~~

Nếu DB phục hồi mà API vẫn trả cached 404, đó là correctness incident; hit ratio có thể tăng một cách đánh lừa.

### 20.12. Test L — query membership/order sai dù entity cache hit cao

~~~text
Cached top-20 IDs include P101..P120 sorted by price.
Writer decreases price of P999, previously outside top-20.
Correct query now requires P999 in page.
Expected:
  query membership probe detects mismatch until invalidation,
  query region invalidated/rebuilt under business deadline.
  Entity cache hit ratio alone is not a PASS criterion.
~~~

Đây là test quan trọng để dashboard đo **business correctness**, không chỉ tốc độ Caffeine/Redis.

### 20.13. Test M — duplicate requests và source single-flight

~~~text
100 concurrent requests ask for same hot product when L1/L2 miss.
Expected:
  source loader invocations bounded by coordinator policy.
  cache_singleflight_wait_total increases when coalescing.
  source active concurrency and API p99 visible.
~~~

Trên 8 pods, local `@Cacheable(sync=true)` không tự tạo distributed lock; test cả cluster-wide source budget, không chỉ một JVM.

### 20.14. Test N — Prometheus scrape gap và counter reset

~~~text
Restart a test pod or temporarily disable a test scrape target.
Expected:
  up/sample freshness warns on no-data.
  rate() over counters handles reset within supported window.
  Dashboard does not display a false "0 errors, all healthy".
  Low-traffic hit ratio may be N/A, not fabricated 100%.
~~~

Đây là test **tính tin cậy của dashboard**, không phải test cache implementation.

### 20.15. Test O — histogram p99 đúng cách

~~~text
Pod A processes many fast requests.
Pod B processes fewer but very slow requests.
Compare:
  WRONG: average of per-pod p99.
  CORRECT: sum histogram bucket rates by le then
           histogram_quantile(0.99, aggregate).
~~~

Nếu không có histogram buckets, không được vẽ “p99 fleet” bằng cách average simple timers.

### 20.16. Test P — cardinality explosion và PII leak trong labels

~~~text
Simulate 10.000 distinct product IDs and many query strings.
Expected:
  Metrics label sets remain bounded by region/route/status.
  Raw productId, email, Authorization token do not appear.
  Traces preserve only sampled/redacted safe fingerprints.
~~~

Một dashboard có 10 triệu time series có thể trở thành sự cố observability ngay cả khi cache còn khỏe.

### 20.17. Test Q — CDN cache và browser cache

~~~text
Public content response is cached at CDN and browser.
Origin source revision changes and CDN target purge is executed.
Expected:
  CDN PoP hit/miss/age reflects propagation by region.
  Browser may retain older response until its own HTTP rules expire.
  Synthetic probe distinguishes edge HIT from browser local hit.
~~~

Không thể suy browser đã được purge chỉ vì CDN báo purge accepted.

### 20.18. Điều kiện PASS cuối cho test suite

Bộ dashboard test đạt khi **đường có fault injection phản ánh đúng ở ba nơi**:

1. **User-facing SLI**: API latency/errors/correctness phù hợp fault.
2. **Layer-specific metrics**: phân biệt L1/L2/source/event/HTTP cache.
3. **Operator decision**: panel và runbook chỉ đúng nguyên nhân, biện pháp an toàn có thể xác minh.

Chỉ thấy một counter tăng chưa đủ nếu thông tin không giúp người trực quyết định **điều gì cần làm và điều gì không được làm**.

## 21. Bài thực hành tổng hợp: dựng ba dashboard cho cùng cache region

### 21.1. Đề bài

Bạn chịu trách nhiệm observability cho một dịch vụ Spring Boot `catalog-api` gồm:

- 8 application pods, mỗi pod có Caffeine L1.
- Redis L2 dùng chung, một số public routes còn đi qua CDN.
- PostgreSQL là source of truth, search index phục vụ query pages.
- Domain events từ outbox cập nhật entity và query caches.
- `product_card`: mỗi read thường lookup một entity key.
- `query_page`: một read trả ordered IDs, sau đó có thể phải resolve 20 ProductCards.
- 1.000 eligible product-card reads/s trong giờ cao điểm, workload skewed theo hot IDs.
- Business freshness window cho public ProductCard là 20 giây theo source snapshot; permissions/checkout phải dùng source authorization/transaction theo policy.

Mục tiêu lab là thiết kế **ba trang steady/cold/incident** với cùng bộ instrumentation, không phải viết các biểu đồ rời rạc không thể đối chiếu.

### Nhiệm vụ A — định nghĩa metric contract

Viết tài liệu contract cho:

~~~text
cache_access_total{region,tier,result}
cache_operation_duration_seconds{region,tier,operation}
cache_loader_total{region,source,result}
cache_loader_duration_seconds{region,source}
cache_invalidation_lag_seconds{region}
cache_source_age_seconds{region,serve_class}
cache_freshness_violation_total{region}
cache_scope_mismatch_total{region}
cache_fallback_total{region,cause,result}
cache_singleflight_wait_total{region}
~~~

Với mỗi metric ghi: **kiểu Counter/Timer/Gauge/Histogram, đơn vị, nơi tăng, tập values label được phép, khi nào không tăng, ví dụ test**. Tránh để một cache lookup được tính hai outcomes.

### Nhiệm vụ B — instrument một ProductCard cache adapter

Cho interface:

~~~java
interface ProductCardCache {
    CacheReadResult<ProductCardSnapshot> get(ProductCardKey key);
    void put(ProductCardKey key, ProductCardSnapshot snapshot);
    void invalidate(ProductCardKey key);
}
~~~

`ProductCardKey`, `ProductCardSnapshot` và `CacheReadResult` là types giả định. Hãy triển khai:

1. Caffeine L1 stats có `recordStats()` hoặc Spring-managed equivalent.
2. Redis L2 timer GET/SET và typed result HIT/MISS/ERROR.
3. Freshness validation tại điểm serve, reject nếu `now >= freshUntil`.
4. Không dùng user/product ID làm metric label; dùng region/tier/result.
5. Source loader timer/count và batch size (nếu query-page resolver).
6. Invalidation reason/domain event lag và version guard khi publish.

Điều kiện PASS: API result đúng, counter outcomes không double count, spans không lộ PII, metrics được scrape thành Prometheus series hợp lệ.

### Nhiệm vụ C — tạo landing page

Dùng layout:

~~~text
Rows:
  1. API SLO / p95 / p99 / error rate
  2. L1 hit; L2 conditional hit; source loads/s
  3. Redis GET p99/error; Caffeine size/eviction; DB QPS/pool
  4. Freshness violations; scope mismatches; invalidation lag
  5. Deploy/cache purge/Redis failover annotations
Links:
  steady-state, cold-warmup, incident-resilience, runbook
~~~

Tạo variables `$service`, `$region`, `$env`, `$window` và optional `$pod`; không cho raw query filters vào variables.

### Nhiệm vụ D — dựng dashboard steady-state

Với workload 1.000 reads/s, giả định L1 hit 80%, L2 conditional hit 90%, xác nhận:

\[
Q_{\mathrm{source}}\approx1.000(0,2)(0,1)=20/s
\]

Vẽ:

- L1 and L2 hit ratios **với sample volume**.
- API p99 và source loader p99.
- Redis memory/eviction/connection health.
- DB QPS/source in-flight.
- `freshUntil` violations, mismatch và event lag.

Sau đó thay đổi query mix để `query_page` có nhiều one-off filters; giải thích vì sao hit ratio giảm không nhất thiết là incident nhưng source cost/latency có thể tăng.

### Nhiệm vụ E — dựng dashboard cold-start

Chạy hai kịch bản riêng:

**E1 — L1 cold, Redis warm:**

~~~text
Roll one test pod.
Expected:
  new pod L1 miss ↑
  L2 valid hit giữ mức cao
  source loads increase modestly
  p99 returns to baseline as pod warms
~~~

**E2 — L1 + Redis namespace cold:**

~~~text
Use versioned test cache keys; do not flush shared Redis.
Expected:
  L1 and L2 misses ↑
  source loader attempts/inflight ↑
  DB QPS limited by bulkhead
  gradual cache admission/recovery
~~~

Đo **time to warm** bằng tiêu chí SLO/source-concurrency, không bằng tỷ lệ keys tối đa. Giải thích sự khác nhau giữa “những keys đã được nạp” và “những hot requests có thể hit”.

### Nhiệm vụ F — dựng dashboard incident

Fault-inject một Redis timeout có kiểm soát:

~~~text
cache_access_total{tier=l2,result=error} increases
cache_fallback_total{cause=redis_timeout} increases
DB source active concurrency bounded
API good requests / safe errors visible
stale-grace served only on allowed public endpoints
correctness violations remain zero
~~~

Thử thêm nguồn DB timeout, event consumer disconnect và Redis failover trong môi trường lab. Viết một panel **triage matrix** để quyết định liệu vấn đề là L1 cold, Redis miss/eviction, Redis unavailable, DB slow, invalidation lag hay source data mismatch.

### Nhiệm vụ G — viết PromQL và test histogram

Viết ít nhất các queries:

1. L1 valid hit ratio theo region.
2. L2 conditional hit ratio theo region, có volume.
3. L2 lookup error rate.
4. Source load attempts/s.
5. API p99 và loader p95 từ **histogram buckets**.
6. Freshness violation count 15 phút.
7. Redis evictions rate (theo exporter thực tế).
8. Invalidation lag p99 (khi metric có buckets).

Chạy kiểm thử hai pods có traffic khác nhau; **không average per-pod p99**. Nếu histogram buckets không có, phải ghi thiếu instrumentation thay vì hiện p99 bịa.

### Nhiệm vụ H — đánh giá ngưỡng alert và low-traffic regions

Viết alerts cho:

- API availability/latency SLO burn.
- Redis L2 error vượt baseline, nhưng phân mức page/warn theo user/source impact.
- Source concurrency vượt budget khi cache degraded.
- Invalidation backlog/liveness violation.
- Freshness hard deadline/scope mismatch.
- Scrape target no-data.

Chạy một region chỉ có 2–3 lookups trong 5 phút; alert hit ratio không được page vì một request miss. Ngược lại, scope mismatch dù chỉ một event trên endpoint nhạy cảm cần có đường điều tra.

### Nhiệm vụ I — kiểm tra kết quả và viết ADR

Đầu ra mong đợi:

~~~text
Dashboard IDs and owners:
  caching-overview-v1
  caching-steady-v1
  caching-cold-v1
  caching-incident-v1

Metric contract:
  names, labels, units, per-tier semantics, histogram schema

SLO:
  API good requests and freshness/correctness invariants

State recognition:
  normal baseline, cold trigger/exit, degraded classification

Source protection:
  bulkhead/deadline/retry budget and stampede detection

Evidence:
  screenshots from controlled tests, matching PromQL,
  expected vs actual values and fault timelines

Security:
  no raw keys/PII in metric labels, secure access to traces

Runbook:
  safe bypass/purge/rollback and measurable recovery criteria
~~~

Để đạt kết quả, người học phải giải thích không chỉ **panel nào cần có** mà còn **khi nào panel đưa ra quyết định sai**: nhầm L2 miss với error, tính tỷ lệ sai denominator, cold-cache false alarm, counter reset, no-data, p99 trung bình sai, hoặc bỏ qua stale data.

## 22. Runbook: từ dashboard tới thao tác an toàn

Dashboard không thay thế một runbook. Người trực cần biết **điều kiện nào cho phép can thiệp**, tác dụng phụ của can thiệp và cách đo đã phục hồi. Không nên cung cấp một nút “clear all caches” mặc định trên bảng điều khiển.

### 22.1. Chẩn đoán trong những phút đầu

**Bước 1 — Có ảnh hưởng người dùng hoặc correctness không?**

Kiểm API good requests, p95/p99, error rate, fresh deadline violations, scope mismatch và source revision probes. Nếu cross-tenant/security hoặc authorization có thể sai, thực hiện containment theo security policy **trước** khi tối ưu hit ratio.

**Bước 2 — Khi nào bắt đầu?**

So incident start với deploy, pod restart, Redis failover, source DB maintenance, invalidation mass event, cache-key schema bump và CDN rule change. Có thể chỉ một trong các tín hiệu là nguyên nhân; dùng trace/counter/event timeline để kiểm chứng.

**Bước 3 — Cache có “lạnh” hay “không hoạt động”?**

- L1 MISS ↑, L2 HIT vẫn cao → local cold thường gặp.
- L1/L2 MISS ↑, error ~0 → shared cold/eviction/invalidation.
- L2 ERROR ↑ → dependency outage, không phải clean miss.
- L1 HIT cao nhưng scope/freshness sai → correctness incident.

**Bước 4 — Source đang bị ảnh hưởng bao nhiêu?**

Đặt cạnh nhau actual DB QPS, source active concurrency, pool waiters, query p99, retry budget và HTTP errors. Nếu source đã quá tải, **đừng purge-all hoặc tăng retry**.

**Bước 5 — Một kết luận có bằng chứng**

Ghi:

~~~text
What users saw:
When and where:
Which region/tier:
Expected vs actual source age/latency:
Redis/Caffeine/provider status:
DB/source load and pressure:
Relevant deploy/event/failover markers:
Hypotheses and evidence for/against:
Action, owner, rollback, verification:
~~~

### 22.2. Case runbook: steady-state hit thấp nhưng source khỏe

1. Kiểm cache eligibility và key cardinality/traffic mix.
2. Tìm một region có nhiều one-off query variants; có thể **không nên cache**.
3. Kiểm Caffeine capacity eviction, Redis expiration/admission và value size.
4. Tìm code path bypass cache vì self-invocation hoặc CacheManager/serializer misconfiguration.
5. So chi phí miss thực với lợi ích bộ nhớ; không tăng TTL vô hạn làm stale budget sai.

Nếu API SLO tốt, DB QPS còn headroom và low hit có lý do hợp lệ, **không nhất thiết là một incident**. Có thể tạo ticket tối ưu thay vì page.

### 22.3. Case runbook: L1 cold sau rolling deploy

1. Xác minh deploy annotations và pod uptime.
2. Kiểm Redis L2 conditional hit. Nếu Redis vẫn warm, đừng purge Redis.
3. Kiểm DB load spike có trong source budget; dùng coalescing/prewarm hot set có giới hạn nếu cần.
4. Quan sát Caffeine size/hit phục hồi và p99 trở về baseline.
5. Sau recovery, ghi thời gian warm-up và cập nhật rollout concurrency/thresholds.

Không gate pod readiness mãi tới khi toàn bộ catalog được cache; hot set có thể thay đổi và admission policy khác.

### 22.4. Case runbook: L2 miss tăng + Redis evictions

1. Xem Redis `used_memory`/`maxmemory` và eviction policy, per-node/shard.
2. Phân biệt `evicted_keys` (capacity) với `expired_keys` (TTL).
3. Kiểm large values/big keys, fragmentation, query cache cardinality và workloads chia sẻ.
4. Điều chỉnh cache admission/capacity/TTL theo business constraints, tránh “flush để giảm memory” làm source cold.
5. Kiểm DB source load, p99 và hot-key recovery sau thay đổi.

Nếu `noeviction` được cấu hình, write errors có thể tăng thay vì eviction; điều tra cả SET failures.

### 22.5. Case runbook: Redis không truy cập được

1. Đánh dấu incident và đo client `error`/timeout, không coi là MISS.
2. Kiểm Redis server/node/role/replica, network và connection pool; tách sự cố provider khỏi client config.
3. Bảo vệ source concurrency; bounded retry, circuit breaker và safe errors.
4. Giữ một số Caffeine hits nếu còn hợp scope/freshness; stale grace chỉ cho phép trên endpoints được owner duyệt và còn retained snapshot.
5. Tránh mass restart pods khi L1 đang che phần lớn sự cố.
6. Sau Redis recovery, kiểm stale version regression, negative cache và invalidation consumer reconnect.
7. Kết thúc khi API SLO, L2 errors, DB load và correctness đều trở lại ngưỡng.

### 22.6. Case runbook: stale dữ liệu dù cache hit cao

1. Kiểm `freshUntil`/source age, source revision và scope trên sampled test fixture.
2. Xem event lag/backlog, missed event listener và key dependency mapping.
3. Xác định query filter/sort/membership có thay đổi, không chỉ entity fields.
4. Kiểm TTL reset L2→L1, Redis failover/regression và stale-fill race.
5. Nếu hợp đồng correctness bị vi phạm, bypass/purge **đúng region** và xác minh lại nguồn, không chỉ chờ TTL.
6. Thêm regression test/alert cho cause cụ thể.

Nếu product bị hidden hoặc quyền bị revoke, **không cho phép serve stale data** chỉ vì một emergency fallback branch.

### 22.7. Case runbook: dashboard “No data”

1. Kiểm Prometheus scrape target/`up`, endpoint reachability, service discovery.
2. Kiểm ứng dụng có bật Actuator và restricted access đúng chính sách.
3. Kiểm metric names thực: `cache_access_total` là custom, histogram `_bucket` có được bật không.
4. Xem labels có thay `region` thành `cacheName` hoặc `uri` thành `route` sau deploy không.
5. Kiểm sample cardinality, relabeling, dropped metrics và Prometheus storage/collector health.
6. Đừng diễn giải no-data là 0 lỗi hoặc 100% hit; bổ sung missing-series alert.

### 22.8. Recovery criteria và postmortem

Một incident cache có thể đóng khi:

- User-visible API SLI/SLO đã hồi phục trong window đủ lớn.
- Redis/Caffeine hoặc cache bypass theo policy hoạt động ổn định.
- DB QPS/concurrency/pool wait ở mức an toàn.
- `freshness_violation_total`, `scope_mismatch_total` không tiếp tục tăng.
- Event invalidation/consumer backlog đã xử lý hoặc có mitigation/reconciliation rõ.
- Warm-up không tạo đợt miss storm mới, có rollback plan.
- Có ghi incident timeline, root cause (nếu đã xác nhận), dashboard gaps và regression tests.

Không dùng duy nhất một biểu đồ “Redis latency trở lại 1 ms” làm recovery criteria khi user vẫn nhận stale values hoặc source đang ở sát giới hạn.

## 23. Checklist hoàn thiện dashboard và câu hỏi tự kiểm tra

### 23.1. Checklist thiết kế trước khi rollout

| Hạng mục | Điều kiện PASS |
| --- | --- |
| **Service context** | Biết cache region, owner, source, deploy version và traffic class |
| **Mode coverage** | Có overview + steady-state + cold/warm-up + incident views |
| **API impact** | Hiển thị availability/good requests, p95/p99, error rate |
| **L1 identity** | Caffeine hit/miss theo region/pod, bounded size, eviction |
| **L2 identity** | Redis conditional hit/miss/error theo region; server metrics tách riêng |
| **Correct denominators** | Per-tier hit rate dựa trên lookups thực, volume song song |
| **Histogram correctness** | p95/p99 tính từ histogram bucket aggregation đúng |
| **Counter resets** | Dùng `rate()/increase()` đúng trước aggregation và kiểm no-data |
| **Source pressure** | Loader QPS/inflight, actual DB queries/connection pool/query p99 |
| **Capacity** | Redis memory/eviction/expired, Caffeine estimated size/GC |
| **Cold start** | Pod age, deploy annotations, L1 warm/L2 warm phân biệt |
| **Warm-up exit** | SLO/source budget/hit band phục hồi với hysteresis |
| **Incident triage** | L2 MISS khác ERROR, source unavailable và stale reject tách riêng |
| **Fallback safety** | Bulkhead/deadline/retry budget, stale grace theo endpoint |
| **Freshness** | `freshUntil`/source age và stale deadline violations được instrument |
| **Consistency** | Source revision/regression, invalidation event lag và replay health |
| **Security** | Cache scope mismatch và authorized source checks độc lập |
| **Tracing** | Sampled spans có correlation và không chứa PII/raw keys |
| **HTTP cache** | Nếu có CDN, phân biệt edge PoPs/origin/browser hits |
| **Alerts** | Dựa trên SLO/correctness/overload, tránh page hit ratio dip vô nghĩa |
| **No-data monitoring** | Scrape/exporter absence không bị diễn giải như số 0 |
| **Tests** | Có kết quả của cold, outage, eviction, stale, failover, cardinality drills |
| **Ownership** | Mỗi alert/panel có owner, runbook link, policy version và rollback |

### 23.2. Các nhầm lẫn cần tránh

1. **“Redis hit rate 95% chính là application cache hit rate 95%.”** Không; Redis server counters có scope khác và không thấy Caffeine.
2. **“L1 hit 80%, L2 hit 90% nghĩa là 170% hoặc 72% hits.”** Sai; L2 chỉ thấy L1 misses; khi không lỗi, any-cache hit có thể là 98% theo ví dụ.
3. **“HTTP requests = cache lookups = DB queries.”** Không khi một request cần nhiều keys/queries hoặc có batch/retries.
4. **“L1 misses tăng là Redis cold.”** Không nếu Redis L2 vẫn warm.
5. **“L2 misses và Redis timeouts đều là MISS.”** Sai; unavailable là lỗi riêng.
6. **“Một hit là một response đúng.”** Không; scope, schema, source age, membership có thể sai.
7. **“TTL provider bảo đảm source data age.”** Không nếu L1 reset tuổi bản snapshot lấy từ L2.
8. **“`evicted_keys` giống `expired_keys`.”** Không; nguyên nhân capacity và expiration khác nhau.
9. **“Caffeine eviction count là tổng mọi expiration.”** Không nên giả định như vậy.
10. **“Lấy trung bình p99 giữa pods là fleet p99.”** Sai; cần histogram bucket aggregation theo đúng population.
11. **“Prometheus no-data tương đương zero errors.”** Không; có thể mất scrape hoặc metric chưa được instrument.
12. **“Một hit ratio 0% với hai requests là incident nghiêm trọng.”** Không đủ samples/context.
13. **“API p99 ổn nghĩa Redis đang ổn.”** Không; Caffeine hot có thể tạm che Redis outage.
14. **“Cold start luôn cần prewarm toàn bộ dữ liệu.”** Không; hot working set có thể nhỏ và admission cần chọn lọc.
15. **“Tắt mọi alert trong deploy sẽ hết false alarm.”** Có thể che Redis outage và correctness violation.
16. **“Outbox event lag thấp nghĩa query page luôn đúng.”** Không nếu dependency mapping thiếu membership/ordering.
17. **“Redis failover thành công nghĩa không có cache value regression.”** Không; async replication có thể làm state lùi.
18. **“Hit ratio tăng sau cached 404 nghĩa cache cải thiện.”** Không nếu timeout bị biến thành NotFound.
19. **“Mỗi metric cần gắn productId để điều tra.”** High cardinality/PII risk; dùng sampled secure traces.
20. **“Đã vẽ panel thì metric chắc chắn tồn tại.”** Không; cần scrape/metric contract tests và dashboard-as-code review.

### 23.3. Câu hỏi tự kiểm tra

1. Vì sao dashboard cache phải chia steady, cold và incident?
2. Mỗi dashboard cần ít nhất những ba signals nào để có thể đưa ra quyết định?
3. L1 hit ratio và L2 conditional hit ratio khác mẫu số ra sao?
4. Với `R=1.000`, `H1=80%`, `H2=90%`, dự kiến bao nhiêu source loads/s dưới giả định một key/request?
5. Vì sao kết quả đó không dùng được trực tiếp khi Redis L2 timeout?
6. Một request search resolve 20 product IDs thì per-lookup hit ratio có thể đánh lừa thế nào?
7. Những signal nào chứng minh L1 cold nhưng L2 warm?
8. Những signal nào chứng minh Redis L2 unreachable chứ không chỉ empty?
9. Vì sao cần vẽ source loader QPS **và** SQL query QPS?
10. Tại sao Redis `INFO keyspace_hits` không phản ánh Caffeine hits?
11. Caffeine `recordStats()` đo gì và không đo gì về business correctness?
12. Nêu cách dùng `histogram_quantile` để tính p99 toàn fleet từ buckets.
13. Counter resets khi pod restart ảnh hưởng queries thế nào?
14. Khi `/actuator/prometheus` no-data, cần kiểm những giả thuyết nào?
15. Source age khác Redis TTL và L1 entry age như thế nào?
16. Vì sao invalidation lag ngắn vẫn có thể phục vụ query membership sai?
17. Nếu một pod missed invalidation event, dashboard có thể phát hiện bằng các số liệu nào?
18. Vì sao stale grace tăng sau Redis outage có thể vừa hợp lệ vừa nguy hiểm?
19. Một region ít traffic nên hiển thị hit ratio và alert như thế nào?
20. Tại sao CDN purge không chứng minh browser local copy đã bị invalidated?
21. Những metric nào giúp phát hiện cache stampede khi tất cả pods cold?
22. Trong Redis outage, tại sao việc tăng retry có thể làm database sập?
23. Một metric label chứa user/product ID có ảnh hưởng gì tới cardinality và bảo mật?
24. Điều kiện nào cho phép đóng incident ngoài “Redis đã up”?
25. Làm sao xác minh dashboard thực sự quan sát được những failure states mà runbook mô tả?

### 23.4. Kết luận

**Bảng theo dõi cache tốt phải giải thích được hệ thống đang ở trạng thái bình thường, cache lạnh hay sự cố — và chỉ ra quyết định vận hành tương ứng.** Trên trạng thái bình thường, đo end-to-end API SLO, Caffeine/Redis hit theo đúng denominator, DB source load và freshness/correctness. Trong cold start, phân biệt local L1 lạnh với shared Redis L2 lạnh, đo warm-up recovery, source concurrency và khả năng chống stampede. Khi có incident, tách clean miss khỏi provider error, source unavailable khỏi NotFound, và đo fallback, stale-grace, invalidation, failover cùng user impact trên một timeline.

Đối với **DATA_CACHING**, kết hợp **Spring Boot Actuator, Micrometer, Prometheus/Grafana, Caffeine stats, Redis server/client monitoring, distributed tracing và synthetic correctness probes** theo một metric contract có thể kiểm chứng. Dashboard không nên chỉ tối ưu hit ratio: hãy chứng minh bằng đo đạc rằng cache giúp **giảm độ trễ và tải nguồn mà vẫn kiểm soát tính đúng đắn, độ mới và dung lượng**, kể cả sau deploy, khi cache lạnh và trong những phút xảy ra sự cố.
