# Theo dõi lỗi, timeout và số yêu cầu đi theo đường dự phòng

Một hệ thống dùng Caffeine trước Redis và PostgreSQL có thể đạt tỷ lệ cache hit 99%, nhưng vẫn gặp sự cố nghiêm trọng: Redis timeout bị chuyển âm thầm thành cache miss, mỗi request mở thêm một truy vấn database, và người dùng chỉ phát hiện khi p99 tăng đột biến hoặc API báo lỗi. Một hệ thống khác có hit rate 90% nhưng cơ chế fallback được giới hạn, dữ liệu không vượt hard freshness deadline và thời gian phản hồi ổn định có thể vận hành tốt hơn.

Muốn đánh giá khả năng chịu lỗi của cache, **chỉ nhìn hit/miss là không đủ**. Cần phân biệt **Redis đã trả lời rằng key vắng mặt** với **Redis không trả lời**; phân biệt **caller yêu cầu fallback** với **loader thực sự chạm nguồn**; phân biệt **lỗi đã được retry và phục hồi** với **lỗi cuối cùng đến người dùng**; và đo tác động lên **latency, connection pool, độ mới, tính đúng đắn**. Điều này đặc biệt quan trọng khi một sự cố tầng cache có thể lan xuống nguồn dữ liệu có thẩm quyền.

Bài **“Theo dõi lỗi, timeout và số yêu cầu đi theo đường dự phòng”** thuộc chương **Quan sát hệ thống** trong module **DATA_CACHING**. Mục tiêu chung là thiết kế cache giảm độ trễ và tải nguồn nhưng vẫn kiểm soát **tính đúng đắn, độ mới và dung lượng**, thông qua cache key, TTL, eviction, invalidation, bảo vệ cache stampede, cache phân tán, **Caffeine, Redis và Spring Cache**, sau đó **đo hiệu quả vận hành**. Bài xây dựng một mô hình observability đủ rõ để điều tra outage, đặt SLO, instrument code, tạo dashboard, alert và kiểm thử lỗi.

## 1. Tình huống mở đầu: hit rate đẹp nhưng nguồn quá tải

Giả sử một API báo cáo được triển khai trên 20 JVM:

```text
HTTP request QPS         = 40.000
Caffeine L1 hit ratio     = 92% trên toàn bộ requests đủ điều kiện
Redis L2 hit ratio        = 95% trong số request L1 miss
PostgreSQL source budget  = 500 aggregate loads/s
Latency mỗi source load   = 250 ms (minh họa)
```

Khi mọi tầng khỏe:

\[
Q_{L2}=40.000(1-0{,}92)=3.200\ \text{lookups/s}
\]

\[
Q_{\text{source,normal}}=3.200(1-0{,}95)=160\ \text{loads/s}
\]

Nếu Redis lỗi và code biến mọi timeout thành miss:

\[
Q_{\text{fallback candidates}}=3.200\ \text{requests/s}
\]

Số đó **gấp 20 lần** lượng source load bình thường và **6,4 lần** ngân sách 500 loads/s nếu mỗi candidate mở một truy vấn riêng.

Vấn đề observability là: hệ thống có thể vẫn báo **92% L1 hit**, API vẫn trả 200 trong những giây đầu và Redis L2 hit rate có thể bị báo sai do loại timeout khỏi denominator. Phải có các chỉ số về **Redis errors, fallback demand, actual source calls và source saturation** để nhìn thấy sự cố trước khi database ngừng phục vụ.

## 2. Một lượt request có nhiều trạng thái độc lập

Không nên coi “cache outcome” là một nhãn duy nhất cho toàn bộ request. Mô hình một request nên có ít nhất bốn lớp:

| Lớp | Đơn vị quan sát | Những trạng thái cần phân biệt |
| --- | --- | --- |
| L1 Caffeine | Lookup ở một JVM | HIT, MISS, EXPIRED/INVALID, LOAD_ERROR |
| L2 Redis | Logical Redis lookup | HIT, MISS, ERROR/TIMEOUT, DECODE_ERROR |
| Source loader | Một logical load và các physical attempts | SUCCESS_FOUND, NOT_FOUND, ERROR, TIMEOUT, REJECTED |
| API/domain | Kết quả cuối của request | OK_FRESH, OK_STALE_ALLOWED, NOT_FOUND, DEGRADED, ERROR |

Một request có thể có chuỗi:

```text
L1 MISS
-> L2 TIMEOUT
-> source fallback permit ACQUIRED
-> DB FOUND
-> Redis PUT TIMEOUT
-> API 200 OK
```

Về **trải nghiệm người dùng**, request có thể thành công; về **hạ tầng**, đã có hai lỗi Redis. Nếu chỉ đếm `http_server_requests_seconds_count{status="5xx"}`, sự cố cache gần như vô hình.

### Một quy tắc đo

**Mỗi tầng cần ghi outcome của chính nó; không để kết quả thành công cuối cùng xóa dấu vết những lỗi ở tầng trước.**

## 3. Cache MISS khác CACHE ERROR

Một Redis `GET key` trả nil hợp lệ là **MISS**. Một Redis `GET key` timeout là **ERROR**, vì caller chưa biết key có hay không.

| Tình huống | Loại metric | Có thể suy ra dữ liệu nguồn? |
| --- | --- | --- |
| Redis GET trả nil | `miss` | Không |
| Redis GET trả payload đúng | `hit`, sau đó kiểm scope/version | Chưa đủ để biết hiện hành |
| Redis GET timeout | `error_timeout` | Không |
| Redis connection refused | `error_connect` | Không |
| Redis ACL/NOAUTH | `error_auth` | Không |
| Redis payload không deserialize được | `invalid_decode` | Không |
| Cached result `COUNT=0` | `hit`, giá trị bằng 0 | Đã có kết quả nghiệp vụ nếu hợp lệ |
| Cached `NOT_FOUND` | `hit_negative` | Nguồn từng xác nhận không tồn tại theo scope |
| PostgreSQL trả 0 row | `source_not_found` | Có domain result hợp lệ |
| PostgreSQL timeout | `source_error` | Không |

**Không gộp cache error vào miss** để tăng “resilience” trong code. Nếu Spring `CacheErrorHandler` suppress lỗi và tiếp tục gọi loader, vẫn phải ghi nhận `cache_get_error` riêng.

## 4. Fallback là một quyết định, không đồng nghĩa đã gọi nguồn

Hãy tách các mốc:

1. **Fallback eligible:** không có cache value được phép dùng (miss, error, invalid/stale).
2. **Fallback requested:** orchestration quyết định cần source.
3. **Fallback admitted:** source limiter cấp permit.
4. **Fallback coalesced:** request trở thành follower của một loader đang chạy.
5. **Fallback started:** leader thực sự mở một lần source load.
6. **Fallback attempt:** một truy vấn DB/HTTP nguồn vật lý, có thể bao gồm retry.
7. **Fallback completed:** source trả kết quả/lỗi.
8. **Fallback served:** kết quả nguồn hoặc stale permitted được trả cho client.

Ví dụ 1.000 request cùng key và Caffeine single-flight:

```text
fallback_requested   = 1.000
source_load_leaders  = 1
coalesced_followers  = 999
physical_db_queries = 1
```

Trong thực tế, khi 20 JVM cùng miss, mỗi JVM có thể có một leader; Redis L2 có thể không gộp toàn cụm. Vì vậy **không dùng `fallback_requested` để suy luôn DB QPS**.

### Kết luận đo lường

Muốn biết cache có bảo vệ nguồn hay không, đo **source physical attempts** và concurrency tại database; muốn biết nhu cầu fallback, đo **fallback requested/admitted/rejected**. Hai nhóm đều cần thiết.

## 5. Taxonomy nhất quán cho toàn dịch vụ

Một bộ outcome gợi ý:

```text
CacheLookupOutcome:
    hit_valid
    miss
    hit_stale
    invalid_schema
    invalid_scope
    invalid_revision
    error_timeout
    error_connect
    error_auth
    error_cluster
    error_other

FallbackReason:
    l1_miss_l2_miss
    l2_unavailable
    cache_decode_error
    cache_stale
    min_revision_unmet
    manual_bypass
    rollout_cold_start

FallbackAdmission:
    admitted
    coalesced
    rejected_bulkhead
    rejected_rate_limit
    rejected_deadline
    circuit_open

SourceOutcome:
    found
    not_found
    timeout
    error
    cancelled
```

Đây là **đề xuất tên nhóm**, không phải bộ giá trị sẵn có của mọi client/Micrometer. Nhóm enum nên **cố định, có version và cardinality thấp**. Không dùng raw exception message, SQL statement, URL có user ID hay Redis key làm metric label.

### Hai lựa chọn quan trọng

- `miss` chỉ khi backend **thực sự trả lời vắng entry**.
- `error_timeout` chỉ khi đã hết timeout budget ở tầng tương ứng; phân biệt pool-acquire timeout, connection timeout và command timeout nếu cần phân tích.

## 6. Đặt metric tại ranh giới nơi sự kiện xảy ra

```mermaid
flowchart TD
    API[HTTP request] --> AUTH[Authorization / scope validation]
    AUTH --> L1[Caffeine L1 lookup]
    L1 -->|hit| RET[Response]
    L1 -->|miss| L2[Redis L2 lookup]
    L2 -->|hit| PROMOTE[Promote to L1]
    PROMOTE --> RET
    L2 -->|miss / error / invalid| DEC[Fallback decision]
    DEC -->|rejected| DEG[Degraded / 503 / allowed stale]
    DEC -->|admitted| SF[Single-flight / source bulkhead]
    SF --> SRC[(PostgreSQL or source read model)]
    SRC --> CACHEPUT[Optional cache put]
    CACHEPUT --> RET
```

Điểm instrument:

- Trước/sau L1 GET: outcome, lookup duration.
- Trước/sau Redis GET: attempts, outcome, latency, error family.
- Fallback decision: reason, admitted/rejected/coalesced.
- Leader loader: actual DB call(s), query duration và result.
- Cache PUT/EVICT: success/failure **tách GET**.
- Response: final status, fresh/stale/degraded, end-to-end duration.
- Commit/invalidation pipeline: revision, lag và retry backlog.

**Không chỉ instrument ở controller hoặc repository.** Controller không biết Redis nil hay timeout; repository không biết request được gộp thành follower.

## 7. Phân biệt logical operation và physical attempts

Một logical `cache.get(key)` có thể có nhiều network attempts khi client retry:

```text
Logical Redis GET = 1
Physical attempt 1 -> connect timeout
Physical attempt 2 -> success HIT
API result -> OK

cache_lookup_total{outcome="hit"} = 1
redis_attempt_total{outcome="timeout"} = 1
redis_attempt_total{outcome="success"} = 1
cache_retry_recovered_total        = 1
```

Nếu chỉ đếm logical failures cuối, hệ thống nhìn khỏe dù Redis đang chập chờn. Nếu chỉ đếm physical timeout, có thể tưởng mọi request đều thất bại.

Định nghĩa retry amplification:

\[
A_{\text{retry}}
=\frac{\text{physical attempts}}{\text{logical operations}}
\]

Ví dụ 4.000 logical GET tạo 5.200 physical attempts:

\[
A=5.200/4.000=1{,}30
\]

Đây là dấu hiệu **30% attempts bổ sung**, không đồng nghĩa 30% logical requests thất bại. Cần kèm recovery/error rate và latency.

## 8. Định nghĩa metric contract trước khi viết dashboard

Một metric chỉ hữu ích khi có:

- **Name:** mang ý nghĩa bền vững.
- **Unit:** seconds, bytes, count hay ratio.
- **Event boundary:** trước hay sau retry, sau load hay sau response.
- **Scope:** L1/L2/source, cache region và operation.
- **Outcome taxonomy:** hit/miss/error/rejected.
- **Cardinality policy:** labels được phép và giá trị tối đa.
- **Denominator:** tỷ lệ được tính trên tập events nào.
- **Ownership:** team chịu trách nhiệm bảo trì.
- **Instrumentation version:** khi thay semantics phải ghi chú dashboard.
- **SLO relationship:** tín hiệu này có nói lên sức khỏe người dùng hoặc dữ liệu không?

Ví dụ contract:

```yaml
name: app_cache_lookup
kind: counter
unit: operations
when: after_one_logical_cache_get
labels:
  cache_tier: [l1, l2]
  cache_region: finite-configured-list
  outcome: [hit, miss, stale, invalid, error]
privacy:
  exclude_raw_keys: true
  exclude_tenant_ids: true
owner: platform-cache
```

Đây là **ví dụ trong bài**, không phải một file mới cần tạo. Một cache region có thể là `product_card` hoặc `merchant_dashboard`; tránh đặt `product_card_tenant-123` làm region động.

## 9. Counters, timers, gauges và histograms

| Loại | Ví dụ | Khi dùng |
| --- | --- | --- |
| Counter | `app_cache_lookup_total` | Số event tích lũy, tính rate bằng `rate()` |
| Timer/Histogram | `app_cache_get_duration_seconds` | Phân phối latency p50/p95/p99 |
| Gauge | `app_cache_inflight` | Công việc/queue hiện tại |
| Counter | `app_fallback_total` | Nhu cầu và outcome đường dự phòng |
| Counter | `app_source_load_total` | Số source loads thực |
| Gauge | `app_invalidation_backlog` | Pending invalidations |
| Histogram | `app_commit_to_visible_seconds` | Lag từ commit tới visible |
| Gauge | `app_cache_entries` | Capacity hiện tại nếu provider hỗ trợ |

**Đếm lỗi bằng counter, không bằng gauge reset tùy lúc.** Lưu ý tên metric theo Micrometer, Prometheus và OpenTelemetry có thể khác do exporter conventions. Ví dụ `Timer` Micrometer thường được export thành histogram count/sum/buckets theo quy tắc registry; cần kiểm tên series thực tế ở Prometheus, không assume cùng tên raw Java.

## 10. Bộ số liệu tối thiểu cho một hệ thống hai tầng

| Tên metric ví dụ | Loại | Labels nên dùng |
| --- | --- | --- |
| `app_cache_lookup_total` | Counter | tier, region, outcome |
| `app_cache_lookup_duration_seconds` | Histogram | tier, region, operation |
| `app_cache_operation_error_total` | Counter | tier, region, operation, family |
| `app_cache_retry_total` | Counter | tier, region, operation, result |
| `app_fallback_total` | Counter | region, reason, decision |
| `app_fallback_wait_duration_seconds` | Histogram | region, outcome |
| `app_source_load_total` | Counter | source, region, reason, outcome |
| `app_source_load_duration_seconds` | Histogram | source, region, outcome |
| `app_source_inflight` | Gauge | source, pool |
| `app_source_bulkhead_rejected_total` | Counter | source, region |
| `app_cache_coalesced_total` | Counter | region, tier |
| `app_cache_put_total` | Counter | tier, region, outcome |
| `app_cache_evict_total` | Counter | tier, region, outcome |
| `app_cache_stale_rejected_total` | Counter | region, reason |
| `app_cache_revision_gap` | Gauge/histogram theo contract | region/scope class |
| `app_cache_invalidation_lag_seconds` | Histogram | event family, region |

Đây là **bộ gợi ý tự instrument**, không phải sẵn có trong Spring Boot Actuator. Có thể đổi tên để phù hợp convention nội bộ, nhưng không nên thay semantics giữa các services mà không đổi dashboards.

## 11. Hit rate phải nêu rõ denominator

Tỷ lệ hit của cache tier:

\[
H=\frac{N_{\text{hit}}}{N_{\text{hit}}+N_{\text{miss}}}
\]

Biểu thức này tính trên **successful lookups có hit/miss hợp lệ**, chưa tính error. Vì vậy luôn báo thêm:

\[
A_{\text{lookup}}=
\frac{N_{\text{hit}}+N_{\text{miss}}}
{N_{\text{hit}}+N_{\text{miss}}+N_{\text{error}}}
\]

Nếu 9.000 HIT, 500 MISS và 500 ERROR:

\[
H=9.000/9.500\approx94{,}74\%
\]

\[
A_{\text{lookup}}=9.500/10.000=95\%
\]

Chỉ báo hit 94,74% mà không báo **5% Redis lookup error** sẽ làm người đọc bỏ sót sự cố chính.

### Trạng thái STALE/INVALID xử lý ra sao?

Phải thống nhất chúng nằm ở numerator hay denominator nào. Một `HIT_STALE` về mặt vật lý có entry nhưng **không phải HIT_VALID** về freshness. Đo ít nhất:

- **Physical entry hit** theo provider.
- **Business usable hit** sau kiểm schema/scope/version/hard TTL.
- **Stale served within contract**.
- **Stale rejected**.

Không dùng cache provider hit ratio thay cho **usable cache hit ratio** nếu có version/authorization validation ở adapter.

## 12. L1/L2 conditional hit rate và combined hit

Ở cache hai tầng:

- L1 hit rate tính trên **eligible requests đi qua L1**.
- L2 hit rate tính trên **L1 misses thực sự đi đến L2**.
- L2 error rate tính trên **logical L2 lookups**.
- Source load không chỉ bằng cache miss nếu có retries/coalescing/errors.

Khi bỏ qua error và invalidation phức tạp, combined hit:

\[
H_{\text{combined}}=H_{L1}+(1-H_{L1})H_{L2}
\]

Ví dụ `H_L1=0,92`, `H_L2=0,95`:

\[
H_{\text{combined}}=0{,}92+0{,}08\times0{,}95=0{,}996
\]

Hay **99,6%** requests có hit ở ít nhất một tầng trong mô hình đơn giản.

**Không cộng 92%+95%=187%.** Và không áp công thức trên nếu L2 hit ratio bị đo trên **toàn traffic** hoặc errors bị chuyển thành misses mà chưa ghi riêng.

## 13. Fallback rate cần ít nhất ba mẫu số

Một dashboard có thể hiển thị:

**A — Tỷ lệ requests phải yêu cầu fallback**

\[
F_{\text{requested}}=
\frac{\text{fallback requested}}
{\text{eligible API reads}}
\]

**B — Tỷ lệ yêu cầu fallback thực sự khởi động loader**

\[
F_{\text{leader}}=
\frac{\text{source load leaders}}
{\text{fallback requested}}
\]

**C — Tỷ lệ source loads thất bại**

\[
F_{\text{source error}}=
\frac{\text{source loads error/timeout}}
{\text{source loads started}}
\]

Nếu không ghi denominator, một chỉ số “fallback 10%” có thể gây hiểu nhầm: 10% API requests, 10% L2 misses hay 10% source permits bị reject?

### Đừng lấy HTTP request count làm số source queries

Một request có thể đọc ba cache keys, mở hai DB queries; hoặc 1.000 request có thể được một single-flight leader phục vụ. Cần xác định **logical source loader vs physical SQL/HTTP attempts**.

## 14. Các lý do fallback cần phân loại riêng

| Reason | Nguyên nhân | Biện pháp thường khác nhau |
| --- | --- | --- |
| `normal_miss` | Key chưa có/expire/evict | Warmup/TTL/admission/key reuse |
| `cache_unavailable` | Redis timeout, cluster lỗi | Breaker, route/timeout, fallback budget |
| `cache_decode_error` | Schema/serializer lỗi | Rollout/codec, invalidate đúng key |
| `cache_stale` | Soft/hard deadline không đạt | Refresh, freshness contract |
| `cache_version_mismatch` | Revision thấp hơn minRevision | Version-aware load/guard |
| `manual_bypass` | Feature toggle/debug/critical read | Audit config, tải nguồn |
| `authorization_unverifiable` | Không xác minh được quyền | Fail-closed hoặc auth source, không tự dùng cache |
| `cold_deployment` | L1 restart/namespace đổi | Controlled warmup |

**Một fallback request có thể có nhiều nguyên nhân phụ** (L1 miss, L2 timeout, revision invalid). Chọn một **primary reason** cho metric cardinality thấp, giữ chi tiết sequence trong trace/log khi cần.

## 15. Không gắn nhãn “fallback thành công” chỉ vì API trả 200

Các kết quả có thể là:

```text
Fallback attempt:
    source FOUND -> 200 OK FRESH
    source NOT_FOUND -> 404 (đã xác minh, authorized)
    source TIMEOUT -> 503
    source busy -> 503 hoặc degraded
    stale L1 within hard deadline -> 200 OK STALE_ALLOWED
    stale expired -> không dùng, error/fallback khác
```

Một `200 STALE_ALLOWED` có thể đạt **availability SLO** nhưng không đạt **freshness SLO** nếu stale vượt giới hạn. Một source `NOT_FOUND` không đồng nghĩa hệ thống fallback lỗi; nó là kết quả nghiệp vụ hợp lệ.

### Hai tầng metrics

- **Technical recovery:** fallback source request có hoàn tất không?
- **Business fulfillment:** người dùng có nhận kết quả đủ mới, đúng scope và đúng invariant không?

**Tránh mô hình một counter “fallback_success” rồi kết luận cache failure không ảnh hưởng sản phẩm.**

## 16. Timeout budget: đo loại timeout, không chỉ đếm exception

Một Redis read có thể mất thời gian ở:

```text
DNS / topology discovery
  -> TCP connect / TLS handshake
  -> client connection pool wait
  -> command queue wait
  -> network round-trip
  -> Redis processing
  -> deserialize
  -> application validation
```

Tùy client, các bước có metric khác nhau; một app timer bao toàn bộ `cache.get` sẽ đo tổng ở ranh giới ứng dụng.

Phân loại:

- **Connection timeout:** không mở kết nối được.
- **Pool acquire timeout:** client không lấy được connection trong budget.
- **Command timeout:** lệnh chưa nhận reply trong giới hạn.
- **Overall request timeout:** toàn operation vượt deadline, có thể do nhiều attempts.
- **Source loader timeout:** PostgreSQL/HTTP nguồn chậm.
- **Follower wait timeout:** request chờ single-flight leader quá lâu.
- **Queue timeout:** chờ source bulkhead/worker vượt budget.

**Không gộp mọi loại thành một metric `redis_timeout` rồi đoán Redis server chậm.** Pool starvation có thể đến từ ứng dụng tạo quá nhiều connections/requests, không phải Redis CPU.

## 17. Distributed timeout budget: đo trên cả chuỗi

Một API có deadline **250 ms** có thể dành:

```text
Auth + input validation:        20 ms
L1 lookup:                      2 ms
Redis L2 GET:                  25 ms
Fallback queue / permit:       15 ms
PostgreSQL read:              140 ms
Serialize/write response:      20 ms
Safety margin:                 28 ms
                              -------
Total:                        250 ms
```

Đây là **ngân sách minh họa**, không phải cấu hình mặc định. Nếu Redis timeout sau 200 ms rồi ứng dụng cho DB thêm 200 ms, request đã không thể đáp ứng mục tiêu 250 ms.

Cần đo:

- Request deadline remaining khi vào Redis.
- Thời gian thực cho từng phase.
- Retry delays.
- Time spent waiting for source permit.
- Source actual service time.
- Work bị hủy khi deadline hết.

### Đừng tin timeout của future luôn hủy I/O

Một `CompletableFuture.orTimeout` có thể làm caller nhận timeout nhưng JDBC/Redis call bên dưới vẫn tiếp tục. Metric API timeout và source in-flight có thể **khác nhau sau request kết thúc**. Đo physical source loads thực tế, không chỉ futures visible.

## 18. p95/p99 và histogram quan trọng hơn trung bình

Giả sử Redis GET:

```text
99% requests: 2 ms
1% requests: 300 ms
Average: ~4,98 ms
```

Trung bình ~5 ms có vẻ tốt, nhưng 1% tail có thể phá request deadline. Nên theo dõi:

- p50: thao tác điển hình.
- p95/p99: tail latency.
- Timeout count/rate theo operation.
- Connection pool wait p95/p99.
- Source fallback wait p95/p99.
- API end-to-end p95/p99.

**Không tổng p99 các tầng để ra API p99**: phân vị không cộng tuyến tính và requests có đường đi khác nhau. Để tìm nguyên nhân tail, dùng **distributed traces** và histogram theo path.

### Histogram hỗ trợ SLO

Đối với Prometheus, nếu có buckets cho `app_cache_lookup_duration_seconds_bucket`:

```promql
histogram_quantile(
  0.99,
  sum by (le, cache_tier) (
    rate(app_cache_lookup_duration_seconds_bucket[5m])
  )
)
```

Biểu thức này giả sử **classic histogram buckets** theo tên trên; nếu dùng Prometheus native histograms hoặc exporter khác, cú pháp cần thay. Xác minh metrics thực được phát ra trước khi đưa query vào production.

## 19. Spring Boot Actuator/Micrometer có gì sẵn và còn thiếu gì?

Trong ứng dụng Spring Boot, Micrometer/Actuator có thể cung cấp:

- HTTP server request duration/count.
- JDBC connection pool HikariCP metrics (nếu dùng).
- JVM/GC/thread/CPU metrics.
- Caffeine cache metrics khi cache stats bật và provider được bind phù hợp.
- Redis client metrics/latency tùy client/config/observation integration.

Nhưng **không mặc định** có business metrics sau:

- Fallback requested vì Redis lỗi.
- Fallback rejected do source bulkhead.
- Cache hit rejected vì `minRevision` không đạt.
- Permission mismatch.
- Source load leader vs coalesced follower.
- Business stale response.
- Commit-to-cache-visible lag.
- Stale fill sau invalidation.

Các metric này cần instrument **tại code orchestration/domain adapter**. Đừng giả định bật `management.endpoints.web.exposure.include=prometheus` là đủ để biết nguyên nhân fallback.

## 20. Caffeine: bật recordStats và hiểu giới hạn

Ví dụ:

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;

Cache<String, ProductCard> localCache = Caffeine.newBuilder()
    .maximumSize(100_000)
    .expireAfterWrite(java.time.Duration.ofSeconds(30))
    .recordStats()
    .build();
```

Sau đó provider có `localCache.stats()` với thông tin như request/hit/miss/eviction/load time theo API. Khi Spring/Micrometer được cấu hình phù hợp, có thể bind cache metrics.

**Nhưng cần kiểm cách mình gọi cache:**

- `getIfPresent` vs `get(key, loader)` có semantics khác.
- Native hit/miss không biết value có đúng tenant/revision/hard deadline không.
- Caffeine cache local không chứng minh Redis L2 khỏe.
- Reload/refresh failures cần instrument.
- Stats theo mỗi cache instance/JVM; tổng hợp ở Prometheus phải tránh double count logic requests.
- Bật metrics có overhead, cardinality và version differences; test config thật.

### Một Caffeine HIT có thể vẫn không usable

Nếu entry rev42 nhưng request đòi `minRevision=43`, native cache trả hit, nhưng app phải tính **hit_invalid_revision** và chuyển fallback. Đừng đổi provider hit counter; thêm metric business validation riêng.

## 21. Redis metrics cần nguồn ở cả client và server

**Client-side** nhìn thấy:

- Connection/pool acquire time.
- Command timeouts và failure family.
- Retry/redirect counts nếu instrument được.
- Network RTT.
- Client serialization/codec duration.
- Rate of logical GETs.

**Redis-side** nhìn thấy:

- `INFO stats`: `keyspace_hits` / `keyspace_misses`, evicted/expired keys tùy version.
- `INFO memory`: memory use, fragmentation và maxmemory pressure.
- Connected clients/connections rejected.
- Server command latency/slowlog nếu phù hợp.
- Replication/Cluster topology/failover health.
- CPU/network throughput.

### Redis server keyspace hit ratio không bằng API hit ratio

Redis `keyspace_hits` / `keyspace_misses` là thống kê lookup ở Redis server trên các lệnh thích hợp, có thể bao gồm **ứng dụng khác, keys khác và command types khác**. Nó không chia theo cache region, không biết Caffeine L1 và không biết data usable after validation.

Dùng client/app metrics để biết hiệu quả **mỗi đường nghiệp vụ**; Redis INFO để điều tra **hạ tầng backend**.

## 22. Redis Cluster: theo dõi từng shard nhưng dashboard dịch vụ vẫn có tổng

Trong Redis Cluster, một node có thể gặp vấn đề riêng:

```text
Shard/Node S1: 2ms p99
Shard/Node S2: 250ms p99
Shard/Node S3: 3ms p99
```

Nếu chỉ nhìn cluster mean, một hot slot có thể bị che mất. Cần:

- Per-node/shard command p99/errors.
- Redis Cluster topology/slot migration/failover events.
- Client `MOVED`/`ASK`/`TRYAGAIN`/`CLUSTERDOWN`, phân loại đúng.
- Key distribution/hot-key signals, với bảo vệ thông tin nhạy cảm.
- Connection pool behavior tới từng node.
- Shared source fallback theo cache region, không chỉ theo node.

**Không gắn raw Redis key làm Prometheus label để phát hiện hot key.** Dùng sampling, key fingerprint an toàn trong trace/log có retention giới hạn và dashboard aggregate theo region/shard.

## 23. Spring Cache ErrorHandler có thể làm lỗi “biến mất”

Một `CacheErrorHandler` có thể suppress Redis GET exception để method được gọi và trả value nguồn. Từ góc nhìn API, response thành công; từ góc nhìn repository, source được gọi; nhưng nếu thiếu metric ở handler, **không phân biệt được fallback do MISS hay Redis outage**.

Một phác thảo:

```java
import org.springframework.cache.Cache;
import org.springframework.cache.interceptor.CacheErrorHandler;

final class ObservableCacheErrorHandler implements CacheErrorHandler {
    private final CacheTelemetry telemetry;

    ObservableCacheErrorHandler(CacheTelemetry telemetry) {
        this.telemetry = telemetry;
    }

    @Override
    public void handleCacheGetError(
            RuntimeException exception, Cache cache, Object key) {
        telemetry.cacheError(
            cache.getName(), "get", classify(exception)
        );
        // Chỉ suppress nếu source fallback được bảo vệ riêng.
    }

    @Override
    public void handleCachePutError(
            RuntimeException exception, Cache cache,
            Object key, Object value) {
        telemetry.cacheError(
            cache.getName(), "put", classify(exception)
        );
        // Cân nhắc propagate nếu cache PUT là một phần consistency protocol.
        throw exception;
    }

    @Override
    public void handleCacheEvictError(
            RuntimeException exception, Cache cache, Object key) {
        telemetry.cacheError(
            cache.getName(), "evict", classify(exception)
        );
        throw exception; // Evict error có thể giữ bản stale.
    }

    @Override
    public void handleCacheClearError(
            RuntimeException exception, Cache cache) {
        telemetry.cacheError(
            cache.getName(), "clear", classify(exception)
        );
        throw exception;
    }

    private String classify(RuntimeException error) {
        return "backend_error"; // thay bằng allowlist exception classes
    }
}
```

`CacheTelemetry` là adapter ví dụ cần triển khai. Phải đăng ký `CacheErrorHandler` qua cơ chế Spring thích hợp với version, kiểm lớp exception thực tế và bảo đảm **GET fail-open không kéo source quá ngân sách**. Handler chỉ thấy lỗi cache operations trong phạm vi interceptor; lỗi loader/reactive async có thể cần instrument ở boundary khác.

## 24. Không suy source fallback chỉ từ số lần gọi repository

Nếu `repository.load` được gọi, không biết đó là:

- Cache miss bình thường.
- Cache unavailable.
- Request `minRevision` quá cao nên bypass.
- Refresh scheduled.
- Background cache warming.
- Một API cố tình đọc nguồn vì giao dịch cần exact.
- Test/reconciliation load.
- Một retry của source loader.

Vì vậy truyền **reason context đã được phân loại** tới source adapter hoặc ghi ở orchestration:

```text
SourceLoadContext {
    origin: "request" | "scheduled_refresh" | "reconcile"
    reason: "normal_miss" | "cache_unavailable" | ...
    cacheRegion: "product_card"
    requiredMinRevision: optional
}
```

Tránh `ThreadLocal` tùy tiện cho async/WebFlux; dùng explicit immutable context hoặc Reactor Context được kiểm soát. Không đưa tenant/user ID raw vào metrics, nhưng context có thể được sử dụng trong authorization và trace an toàn.

## 25. Micrometer: ví dụ đo lookup, fallback và source load

Một telemetry adapter minh họa:

```java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

import java.time.Duration;
import java.util.Set;

final class CacheTelemetry {
    private final MeterRegistry registry;
    private static final Set<String> OUTCOMES =
        Set.of("hit", "miss", "stale", "invalid", "error");

    CacheTelemetry(MeterRegistry registry) {
        this.registry = registry;
    }

    void lookup(String tier, String region,
                String outcome, Duration elapsed) {
        String safeOutcome = OUTCOMES.contains(outcome)
            ? outcome : "error";

        Counter.builder("app.cache.lookup")
            .tag("tier", tier)
            .tag("region", region)
            .tag("outcome", safeOutcome)
            .register(registry)
            .increment();

        Timer.builder("app.cache.lookup.duration")
            .tag("tier", tier)
            .tag("region", region)
            .register(registry)
            .record(elapsed);
    }

    void fallback(String region, String reason, String decision) {
        Counter.builder("app.fallback")
            .tag("region", region)
            .tag("reason", reason)
            .tag("decision", decision)
            .register(registry)
            .increment();
    }

    void sourceLoad(String region, String outcome, Duration elapsed) {
        Counter.builder("app.source.load")
            .tag("region", region)
            .tag("outcome", outcome)
            .register(registry)
            .increment();

        Timer.builder("app.source.load.duration")
            .tag("region", region)
            .tag("outcome", outcome)
            .register(registry)
            .record(elapsed);
    }
}
```

**Mẫu này cố ý rút gọn.** Cần allowlist/validation **cả tier, region, reason và decision**, không chỉ outcome; cấu hình histogram/SLO buckets; reuse meters hoặc caching registry behavior phù hợp; error taxonomy; async timing; và bảo đảm mỗi event chỉ ghi một lần. Một `Counter.builder(...).register` thường trả meter đã tồn tại theo cùng name/tags, nhưng không nên tạo tags động không giới hạn.

Trong Prometheus registry, tên `app.cache.lookup` có thể được export thành `app_cache_lookup_total`, nhưng phải **xác minh tên và label thực tế** theo cấu hình Micrometer/version/exporter.

## 26. Instrument tại cache adapter: ví dụ giữ nguyên nguyên nhân

Một ví dụ định hướng cho Redis lookup:

```java
import java.time.Duration;

CacheRead readRedisWithTelemetry(String key, String region) {
    long started = System.nanoTime();
    String outcome = "error";

    try {
        String json = redis.opsForValue().get(key);

        if (json == null) {
            outcome = "miss";
            return new CacheMiss();
        }

        try {
            CacheEnvelope value = decoder.decode(json);
            if (!isUsable(value)) {
                outcome = "invalid";
                return new CacheInvalid("validation_failed");
            }

            outcome = "hit";
            return new CacheHit(value);
        } catch (CodecException problem) {
            outcome = "invalid";
            telemetry.cacheError(region, "get", "decode");
            return new CacheInvalid("decode_error");
        }

    } catch (RedisConnectionFailureException error) {
        outcome = "error";
        telemetry.cacheError(region, "get", "connection");
        return new CacheUnavailable(error);
    } catch (QueryTimeoutException error) {
        outcome = "error";
        telemetry.cacheError(region, "get", "timeout");
        return new CacheUnavailable(error);
    } finally {
        telemetry.lookup(
            "l2", region, outcome,
            Duration.ofNanos(System.nanoTime() - started)
        );
    }
}
```

Đây là **pseudocode Java**: `CacheRead`, decoder, cache envelope, exception classes, `isUsable`, `redis` và telemetry methods cần được xây theo Spring Data Redis/client thực tế. Một số timeout exceptions có thể là lớp con hoặc bị wrap dưới `DataAccessException`; cần phân loại đúng và tránh double count.

**Điểm đáng học từ mẫu:** đặt outcome trong `finally` để mỗi logical lookup được đếm đúng một lần; cache MISS không đi vào `catch`; decode failure là `invalid` chứ không phải `miss`; không đưa raw key vào metric.

### Instrument cả code nằm ngoài `try`

Nếu key building, authorization hoặc policy validation thất bại **trước Redis GET**, lỗi đó không nên ghi thành `redis_get_timeout`. Tracing span có thể chỉ ra bước thất bại, còn cache metrics chỉ bắt đầu khi cache operation thực sự xảy ra.

## 27. Gắn lý do fallback vào source loader

Một adapter có thể nhận ngữ cảnh tường minh:

```java
enum FallbackReason {
    NORMAL_MISS,
    CACHE_UNAVAILABLE,
    CACHE_INVALID,
    CACHE_STALE,
    REQUIRED_REVISION
}

enum FallbackDecision {
    ADMITTED,
    COALESCED,
    REJECTED_BULKHEAD,
    REJECTED_DEADLINE
}

record LoadRequest(
    ProductKey key,
    FallbackReason reason,
    long minRevision
) {}
```

Sau đó:

```text
request source load
  -> record fallback_total{reason,decision}
  -> if coalesced: do NOT record new physical source query
  -> if admitted leader: record source_load_started
  -> for each actual DB retry: record source_attempt
  -> on completion: record source duration/outcome
```

Một request có thể là **follower** của leader sau khi biết cache error; trong trace của follower cần liên kết tới shared load nếu tracing design cho phép. Không gắn raw `ProductKey` thành Prometheus label.

### Coalescing ratio

Một định nghĩa:

\[
C=\frac{\text{fallback requests coalesced}}
{\text{fallback requests admitted or coalesced}}
\]

Cao có thể tốt khi một hot key cold, nhưng cũng báo **nhiều người đang chờ cùng loader**. Kèm theo follower wait p95/p99 và request deadlines để biết người dùng có được phục vụ không.

## 28. Trace một request từ HTTP tới Redis và nguồn

Một trace hợp lý:

```text
HTTP GET /api/products/{id}                         115 ms
  ├─ authz.verify_scope                         4 ms
  ├─ caffeine.lookup                            0.2 ms [miss]
  ├─ redis.get                                  25 ms [timeout]
  ├─ fallback.decide                            0.5 ms [reason=cache_unavailable]
  ├─ bulkhead.wait                              15 ms [admitted]
  ├─ source.read                                60 ms [found]
  ├─ redis.put                                  9 ms [error_connect]
  └─ response.serialization                      1 ms
```

Các đoạn thời gian chỉ minh họa; tổng duration thực có overhead và spans có thể overlap. Tracing giúp trả lời:

- Redis có thực sự timeout trước source load không?
- Bao nhiêu thời gian request dành cho retry?
- Source query mất bao nhiêu?
- Có wait trên semaphore/single-flight không?
- Sau khi source load thành công, cache PUT có lỗi không?
- Request trả fresh, stale hay degraded?
- Tenant authorization có chạy trên cache hit không?

**Trace của một request không thay metrics toàn hệ thống.** Cần sampling đủ thông minh cho các errors/degraded requests, trong giới hạn privacy và cost.

## 29. Semantic conventions và span attributes an toàn

Khi dùng OpenTelemetry, nhiều client/framework tự tạo spans HTTP/DB. Custom cache spans nên có ít attributes **ổn định**:

```text
cache.system         = "redis"
cache.tier           = "l2"
cache.region         = "product_card"
cache.operation      = "get"
cache.outcome        = "error"
cache.error_family   = "timeout"
fallback.reason      = "cache_unavailable"
fallback.decision    = "admitted"
source.name          = "postgres_product_projection"
result.freshness     = "fresh"
```

Đây là **schema custom minh họa**, không phải khẳng định những tên trên là chuẩn semantic conventions chính thức của OTel. Trường chuẩn OTel cho DB/HTTP thay đổi theo version; cần kiểm bản instrumentation đang dùng, tránh tạo hai kiểu attributes cùng ý nghĩa.

### Không ghi vào span

- Redis raw key nếu chứa tenant/user/PII.
- SQL literal với dữ liệu khách hàng.
- Payload JSON cả sản phẩm/đơn hàng.
- Authorization header, JWT, cookie.
- Email/phone, account numbers, card data.
- Một tag tenantId có cardinality gần số khách hàng nếu chưa có chính sách bảo vệ.

Dùng **opaque trace ID** để tương quan; khi điều tra sự cố cụ thể, audit logs có kiểm soát có thể lưu safe resource fingerprint theo retention policy.

## 30. Correlation giữa metrics, traces và logs

Ba phương thức có vai trò:

| Công cụ | Tốt cho câu hỏi |
| --- | --- |
| **Metrics** | “Bao nhiêu % Redis GET lỗi trong 5 phút?” |
| **Traces** | “Request này đã đi qua bước nào, chờ ở đâu?” |
| **Logs** | “Exception cụ thể là gì, operation/trace nào?” |

Một log có cấu trúc:

```json
{
  "event": "cache_fallback_triggered",
  "traceId": "trace-opaque-789",
  "cacheRegion": "merchant_dashboard",
  "tier": "l2",
  "cacheOutcome": "error",
  "errorFamily": "timeout",
  "fallbackDecision": "admitted",
  "remainingDeadlineMs": 86,
  "sourceBudget": "normal"
}
```

Với lỗi lặp 100.000 lần/giây, không log stacktrace cho từng request. Dùng **sampling/rate limiting** và metric counters để tránh chính observability pipeline quá tải.

### Mối tương quan

Khi Prometheus cho thấy `cache_error_rate` tăng tại 10:00, chọn exemplars/traces có sampling rồi xem spans Redis và DB, cuối cùng dùng log traceId để tìm exception family. **Không làm trace attribute thành metric label tự động** nếu label chứa PII hoặc cardinality lớn.

## 31. PromQL: tỷ lệ lỗi Redis GET theo vùng cache

Giả sử counter:

```text
app_cache_lookup_total{
    tier="l2",
    region="product_card",
    outcome="hit|miss|error|invalid|stale"
}
```

Tỷ lệ lỗi:

```promql
sum by (region) (
  rate(app_cache_lookup_total{
    tier="l2",
    outcome="error"
  }[5m])
)
/
clamp_min(
  sum by (region) (
    rate(app_cache_lookup_total{
      tier="l2"
    }[5m])
  ),
  1e-9
)
```

Kết quả là **fraction 0..1** trong điều kiện counter/outcome được instrument nhất quán; nhân `100` nếu muốn %.

Cần phân biệt:

- `error` logical lookup cuối cùng lỗi.
- Physical attempt timeout dù logical lookup hồi phục sau retry: nằm ở `cache_retry_attempt_total` hoặc `cache_command_error_total`.
- `invalid` do schema khác lỗi Redis network.

**Không loại các lỗi ra khỏi mẫu số của cache availability SLI.**

## 32. PromQL: cache hit rate sau khi loại errors có diễn giải rõ

Ví dụ L2 hit ratio **trên các lookup thành công trả hit/miss**:

```promql
sum by (region) (
  rate(app_cache_lookup_total{
    tier="l2", outcome="hit"
  }[5m])
)
/
clamp_min(
  sum by (region) (
    rate(app_cache_lookup_total{
      tier="l2", outcome=~"hit|miss"
    }[5m])
  ),
  1e-9
)
```

Đây không phải “availability”. Nên đặt tên panel:

> Redis L2 hit rate **among successful hit/miss lookups**

Nếu một cache region vừa đổi code để tính `stale` thành `hit`, so sánh trước/sau bằng cùng dashboard là sai. Phải version taxonomy/instrumentation.

### Hạn chế denominator bằng `clamp_min`

Khi region không có lưu lượng, biểu thức với denominator gần 0 có thể cho 0 hoặc series thiếu, không nên coi đó là alert về lỗi. Thêm điều kiện **minimum sample traffic** hoặc hiển thị “không đủ số liệu”, đặc biệt khi so SLO.

## 33. PromQL: source fallback traffic chia theo lý do

Counter:

```text
app_fallback_total{
    region="product_card",
    reason="normal_miss|cache_unavailable|cache_stale|...",
    decision="admitted|coalesced|rejected_bulkhead|..."
}
```

Tỷ lệ fallback requests:

```promql
sum by (region, reason) (
  rate(app_fallback_total[5m])
)
```

Số fallback do Redis unavailable:

```promql
sum by (region) (
  rate(app_fallback_total{
    reason="cache_unavailable"
  }[5m])
)
```

**Đơn vị của `rate` ở đây là events/s**, không phải phần trăm. Muốn tỷ lệ trên API eligible requests, chia cho `rate(eligible_api_reads_total)` theo cùng scope và time window.

### Đừng cộng double count

Nếu một request trải qua `fallback_requested` rồi `fallback_admitted` rồi `source_loaded`, đừng đếm cả ba như “3 fallback requests”. Đặt lifecycle/outcome fields và đếm từng event riêng, hoặc một counter outcome sau decision với unique logical request.

## 34. PromQL: truy vấn nguồn thực sự phát sinh

Ví dụ counter từ **leader loader**:

```promql
sum by (source, region, reason) (
  rate(app_source_load_total{
    outcome=~"found|not_found|timeout|error"
  }[5m])
)
```

Nhưng nếu metric chỉ được tăng **khi loader hoàn tất**, trong 30 giây sự cố rất nhiều loads còn in-flight sẽ chưa xuất hiện. Vì vậy nên có thêm:

- `source_load_started_total`: tăng lúc leader bắt đầu.
- `source_attempt_started_total`: tăng khi mỗi query/HTTP call thật bắt đầu.
- `source_inflight`: gauge active.
- `source_load_total{outcome}`: tăng lúc hoàn thành.

Khi tìm **DB QPS thực**, `source_attempt_started_total` (hoặc DB query metric) thường gần thực hơn `source_load_total` vì loader có thể retry nhiều lần. Nếu mỗi loader chạy hai SQL statements, phải định nghĩa lại để đo đúng.

## 35. PromQL: tỷ lệ fallback bị từ chối vì quá tải

```promql
sum by (region) (
  rate(app_fallback_total{
    decision="rejected_bulkhead"
  }[5m])
)
/
clamp_min(
  sum by (region) (
    rate(app_fallback_total[5m])
  ),
  1e-9
)
```

Đây là **fraction của các fallback decision events** theo taxonomy đã định. Nếu `app_fallback_total` tăng một lần ở nhiều stages, denominator bị double count — phải đảm bảo mỗi logical fallback có **một final decision** cho metric này.

**Bulkhead rejection không phải thất bại của cơ chế bảo vệ**: nó có thể là hành vi cần thiết để ngăn DB sụp. Nhưng nếu user-visible degraded/503 vượt SLO, capacity/policy cần điều chỉnh.

## 36. Retry amplification và recovered errors

Ví dụ:

```promql
sum by (cache_region) (
  rate(app_cache_attempt_started_total[5m])
)
/
clamp_min(
  sum by (cache_region) (
    rate(app_cache_logical_operation_started_total[5m])
  ),
  1e-9
)
```

Tỷ số >1 biểu thị retry/redirection attempts bổ sung. **Có thể không bằng retry count+1** nếu một logical operation có các subcommands/pipeline; phải thống nhất điểm instrument.

Những chỉ số nên đọc cùng:

- Logical final `error rate`.
- Physical timeout rate.
- Attempt amplification.
- Average/p99 retry delay.
- Retry exhausted rate.
- Circuit breaker OPEN duration.
- DB fallback candidate/actual QPS.

Một tỷ lệ retry recovered cao có thể là tín hiệu **client che lỗi transient thành công** nhưng hạ tầng đang suy giảm. Không đợi đến khi exhausted retries tăng mới cảnh báo.

## 37. Alert cho Redis errors: ngưỡng và độ dài cửa sổ

Một alert minh họa:

```yaml
groups:
  - name: caching
    rules:
      - alert: RedisCacheReadErrorsHigh
        expr: |
          (
            sum by (region) (
              rate(app_cache_lookup_total{tier="l2",outcome="error"}[5m])
            )
            /
            clamp_min(
              sum by (region) (
                rate(app_cache_lookup_total{tier="l2"}[5m])
              ),
              1e-9
            )
          ) > 0.02
          and on(region)
          sum by (region) (
            rate(app_cache_lookup_total{tier="l2"}[5m])
          ) > 10
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "Redis L2 lookup error rate high for {{ $labels.region }}"
```

Ngưỡng **2% trong 5 phút**, kèm yêu cầu traffic >10 lookups/s, chỉ là ví dụ. SLO/alert thực phải dựa baseline, error budget, traffic volume và runbook.

### Cảnh báo không phụ thuộc riêng lỗi Redis

Redis có thể trả lời thành công nhưng p99 tăng, gây timeout tại gateway. Cần alert về:

- Cache latency tail.
- Fallback source QPS/inflight.
- DB connection pool wait.
- Source bulkhead rejection.
- API degraded/503.
- Freshness SLO.
- Invalidation backlog.

**Một alert tốt nói được ảnh hưởng người dùng hoặc nguy cơ cascade**, không chỉ một node Redis trả lỗi.

## 38. Multi-window SLO burn rate cho đường đọc

Giả sử một endpoint có availability SLO **99,9%** trong một chu kỳ, error budget là:

\[
B=1-0{,}999=0{,}001
\]

Nếu lỗi user-visible trung bình 1%, burn rate:

\[
\text{Burn}=\frac{0{,}01}{0{,}001}=10
\]

Hệ thống tiêu thụ budget nhanh gấp 10 lần tốc độ trung bình cho phép.

### Cần xác định SLI đúng

Nếu Redis lỗi nhưng source fallback thành công đúng deadline và không stale, **không tự gắn lỗi Redis thành SLO failure của người dùng**. Ngược lại, nếu source fallback trả stale ngoài contract hoặc p99 vượt latency SLO, request thất bại về chất lượng dù HTTP là 200.

Các SLI liên quan:

- **User-visible availability**: request đáp ứng contract.
- **Latency**: phần trăm request trong latency objective.
- **Freshness**: phần trăm value đáp ứng độ cũ tối đa.
- **Cache backend health**: logical Redis error/timeout rate.
- **Source protection**: fallback load không vượt ngân sách.

Multi-window burn alerts (ví dụ cửa sổ ngắn và dài) giúp hạn chế alert chỉ vì spike rất ngắn hoặc bỏ qua vấn đề kéo dài; **không cần áp chính xác một bộ hệ số burn** cho mọi dịch vụ mà không biết SLO.

## 39. Dùng freshness SLO để đo “cache vẫn đúng”

Một cached snapshot:

```json
{
  "sourceRevision": 1842,
  "asOf": "2026-12-05T03:00:00Z",
  "hardExpiresAt": "2026-12-05T03:00:30Z",
  "value": {
    "paidCount": 1250
  }
}
```

Nếu cache hit tại 03:00:45, value đã vượt hard deadline 15 giây. Redis GET vẫn có thể trả bytes (nếu physical TTL dài hơn), nhưng **không được tính thành usable hit** theo contract.

Đo:

- `cache_physical_hit_total`: provider có value.
- `cache_usable_hit_total`: value đáp ứng scope/schema/freshness.
- `cache_stale_rejected_total`: vượt deadline.
- `stale_served_total`: stale nhưng còn trong cửa sổ được phép.
- `served_data_age_seconds` histogram hoặc summary có sampling.
- `min_revision_unmet_total`.
- `commit_to_visible_lag_seconds` từ pipeline.

**Độ cũ theo `now - asOf` và độ trễ commit-to-visible không phải luôn giống nhau.** Một projection có thể đặt `asOf=now` nhưng chưa nhận event cũ; watermark/completeness phải được đo thêm khi cần exactness.

## 40. Kiểm thử Redis outage phải đo cả đúng đắn

Một hệ thống fail-open đúng có thể cho Redis GET timeout → PostgreSQL source read → trả 200. Nhưng cần kiểm:

- User có được authorization trước cache lookup?
- Source read dùng tenant predicate đúng?
- Cached negative `NOT_FOUND` có bị nhầm với cache MISS?
- Source timeout có bị chuyển thành `COUNT=0`?
- Stale value có vượt hard deadline không?
- Source revision có đạt `minRevision` của request?
- Retry/async old loader có put lại revision thấp sau invalidation không?
- Redis SET/EVICT lỗi có được instrument và retry đúng policy?
- Payment/stock decisions vẫn xác minh tại nguồn có thẩm quyền?

**Availability và correctness phải được quan sát cùng nhau**. Nếu không, một chiến lược fallback chỉ làm tăng số response 200 nhưng sai nội dung.

## 41. Quan sát invalidation: EVICT lỗi khác GET timeout

Một writer:

```text
T0 DB update product rev43 -> COMMIT
T1 Publish invalidation event
T2 Redis DEL K timeout
T3 Cache still holds rev42
T4 Reader GET K -> HIT rev42
```

Ở đây `Redis GET` tại T4 có thể khỏe; vấn đề là **invalidation chưa hoàn tất** hoặc stale-fill race.

Những metric cần có:

- `cache_evict_total{outcome="error"}`.
- `cache_invalidation_pending`.
- `invalidation_retry_attempt_total`.
- `invalidation_dead_letter_total`.
- `invalidation_event_to_applied_seconds`.
- `cache_stale_write_rejected_total`.
- `cache_revision_gap`.
- `commit_to_visible_seconds`.

**Đừng chỉ monitor Redis GET timeout**. Một cache hit sai sau EVICT failure có thể ít hiện trong infrastructure error dashboard.

## 42. Source loader error và cache error phải là hai series khác

Một Spring Cache call có thể chạy:

```text
Redis GET succeeded MISS
PostgreSQL read failed TIMEOUT
```

Trường hợp này:

```text
cache_lookup_total{outcome="miss"} += 1
source_load_total{outcome="timeout"} += 1
cache_operation_error_total{operation="get"} += 0
```

Ngược lại:

```text
Redis GET TIMEOUT
PostgreSQL read succeeded FOUND
```

Thì:

```text
cache_lookup_total{outcome="error"} += 1
fallback_total{reason="cache_unavailable",decision="admitted"} += 1
source_load_total{outcome="found"} += 1
```

**Nếu chỉ nhìn exception stack qua Caffeine `get(key,loader)` hoặc Spring `Cache.get(key, Callable)`**, có thể gắn nhầm DB timeout là “cache load error”. Tách span/metric ở boundary cache backend và source repository.

## 43. Timeout telemetry cho reactive và asynchronous code

Trong WebFlux/Project Reactor:

- `Mono.empty()` có thể là source/cache miss hợp lệ.
- `Mono.error(...)` chứa lỗi, cần phân loại.
- `timeout(Duration)` có thể dừng publisher nhưng underlying I/O chưa chắc đã được hủy ngay.
- `retryWhen` ngoài cả fallback có thể lặp cả Redis và DB không chủ ý.
- `publishOn/subscribeOn` có thể làm context/tracing mất nếu instrumentation sai.
- Shared `Mono.cache()` có thể reuse data ngoài request scope nếu key/context không đúng.

Một đường instrument nên xác định:

```text
subscribe event -> logical operation started
onNext Hit/Miss -> final outcome
onError -> error classification
onCancel -> cancelled outcome, if separate
doFinally -> elapsed time / inflight decrement
```

Nếu `doOnError` và `doFinally` đều tăng `error_total`, **double count**. Một logical operation nên có một final outcome, còn physical retries đếm riêng.

### Async leader/follower

Khi 500 futures chờ shared loader, hãy đo:

- Leader source load count.
- Follower count.
- Follower wait duration.
- Follower timeout/cancel.
- Loader retries.
- Value sourceRevision khi put.
- Phần lớn requests có nhận cùng result không.

**Tỷ lệ coalescing cao nhưng 95% followers timeout vẫn là trải nghiệm tệ**.

## 44. Đường fallback khi cache không dùng được nhưng source vẫn khỏe

Đôi khi cache bỏ qua vì:

- Force refresh để lấy revision sau write.
- Query cần exactness mạnh.
- Cache value không phù hợp policy.
- Feature flag tắt cache khi rollout.
- Incident bypass cache để tránh cross-tenant leak.

Những trường hợp này có thể tạo **source load có chủ đích**, không phải Redis error. Nếu gộp tất cả vào `cache_unavailable`, dashboard sẽ đổ lỗi sai Redis.

Một taxonomy cho source loads:

```text
origin=cache_miss
origin=cache_unavailable
origin=manual_bypass
origin=forced_revision
origin=scheduled_refresh
origin=background_warmup
origin=reconciliation
```

**Mỗi origin cần ranh giới về denominator.** Một scheduled refresh chạy sau request không thể tính vào "HTTP fallback rate" chỉ vì cùng repository.

## 45. Cache stampede: đo leader, follower và nguồn thực sự

Một hot key được gọi **3.000 request/s**, source load mất **400 ms**:

\[
N_{\text{arrivals during one load}}
=3.000\times0{,}4=1.200
\]

Nếu có 20 JVM, Caffeine single-flight trên mỗi JVM có thể giảm một wave lý tưởng còn khoảng **20 source leaders** cho một key (không kể network cache L2, scheduler và key skew). Đó là **ước lượng**, không phải cam kết một loader mỗi JVM.

Metric để đánh giá:

| Metric | Ý nghĩa |
| --- | --- |
| `cache_coalesced_total` | Số requests đã dùng leader đang chạy |
| `cache_load_leader_started_total` | Số leaders được tạo |
| `cache_load_wait_seconds` | Độ trễ follower |
| `source_attempt_started_total` | Truy vấn nguồn thật |
| `cache_load_failure_total` | Leader failed, có retry storm không |
| `source_bulkhead_rejected_total` | Số loads bị chặn |
| `inflight_cache_loads` | Tại một thời điểm bao nhiêu keys đang nạp |

Nếu sau outage leader failures tăng, followers đồng loạt retry làm source attempts tăng đột biến. Có thể cần failure cooldown, circuit breaker và retry jitter, nhưng **không biến SOURCE_UNAVAILABLE thành NOT_FOUND**.

## 46. Capacity metrics và eviction giải thích miss storm

Cache có thể khỏe về Redis commands nhưng tỷ lệ MISS tăng vì memory pressure:

```text
Redis used memory đạt maxmemory
Evictions tăng
L2 hit rate giảm
DB load tăng
API p99 tăng
```

Đây **không phải Redis timeout** lúc đầu, nhưng có thể gây cascade.

Theo dõi:

- Redis memory/fragmentation, eviction và expiry rate.
- Working set / hot key count (dưới dạng thống kê privacy-safe).
- Caffeine estimatedSize/weighted size và eviction counters.
- Key cardinality theo cache region.
- Payload size distribution.
- JVM heap/GC pauses.
- L1 hit ratio sau rolling restart.
- DB QPS vs miss/eviction spikes.

**Đừng chỉ tăng TTL** để chữa miss nếu cache đã đầy: TTL dài có thể tăng churn/eviction và làm hot key bị đẩy ra. Cần admission/size/weight và thiết kế key phù hợp.

## 47. Cardinality control cho metrics và tracing

Một metric có labels:

```text
cache_region = 10 values
tier         = 2
outcome      = 5
operation    = 4
```

Số series tiềm năng:

\[
10\times2\times5\times4=400
\]

Nếu thêm `userId` với **1.000.000 values**:

\[
400\times1.000.000=400.000.000
\]

Đây là **cardinality lý thuyết** trước khi xét combinations có thật, nhưng đủ cho thấy vấn đề. Prometheus/metrics backend không thể được dùng như một key-value database chứa danh tính mỗi request.

### Cho phép nhãn gì?

- Region chuẩn hóa, số lượng có giới hạn.
- Tier l1/l2.
- Operation get/put/evict/refresh.
- Outcome enum.
- Error family theo allowlist.
- Environment/service, source class.
- Route template (không raw URL).
- Cache provider, logical role của node.

### Không cho nhãn gì?

- Raw Redis key.
- Order ID, user ID, tenant ID nếu không có kế hoạch cardinality/PII đặc biệt.
- Search query, session token, email.
- Exception message và SQL text.
- URL query string có input tùy ý.

Tại trace/log, vẫn cần kiểm soát **sampling, privacy, access và retention**.

## 48. Bảo mật của observability: telemetry có thể tự rò dữ liệu

Không log:

```json
{
  "cacheKey": "profile:tenant-A:an@example.test",
  "cacheValue": "{\"salary\":...}",
  "authorization": "Bearer eyJ..."
}
```

Thay vào đó:

```json
{
  "cacheRegion": "user_profile",
  "operation": "get",
  "outcome": "error",
  "errorFamily": "timeout",
  "traceId": "opaque-trace-id",
  "sampledKeyFingerprint": "opaque-nonreversible"
}
```

Nếu tạo fingerprint, cần chọn cách phù hợp để không cho phép đảo ngược user ID dễ đoán (ví dụ HMAC với secret quản lý tốt, nếu thật sự cần). Không mặc định một hash thường của email là anonymization.

**Theo dõi cross-tenant scope mismatch** bằng metric kết quả và audit có kiểm soát; không đưa dữ liệu tenant này vào error log của người khác.

## 49. Dashboard vận hành gợi ý: sáu khu vực liên thông

Một dashboard cache resiliency nên gồm sáu vùng:

1. **User experience:** HTTP QPS, 5xx/degraded, p95/p99 và freshness SLI.
2. **L1 local cache:** usable hit, miss, eviction, JVM heap/GC.
3. **L2 distributed cache:** Redis logical errors/timeouts, RTT, conditional hit/miss, failover.
4. **Fallback funnel:** requested → admitted/coalesced/rejected → source leader → attempts → outcome.
5. **Source protection:** DB query QPS, inflight, pool wait, timeouts, bulkhead rejections.
6. **Correctness pipeline:** invalidation lag, stale serves/rejections, revision gap, reconciliation mismatch.

### Thiết kế funnel rõ nhãn

```text
eligible API reads                40.000/s
  L1 hit                          36.800/s
  L1 miss                          3.200/s
    Redis L2 hit                   3.040/s
    Redis L2 miss                    160/s
    Redis L2 error                     0/s
      fallback requested            160/s
      source leaders                <=160/s
      physical source attempts      <=? measured
```

Khi Redis outage:

```text
L1 miss                          3.200/s
Redis L2 error                    3.200/s
fallback requested                3.200/s
source admitted                   bounded
source coalesced                  measured
source rejected                   measured
physical source attempts          source capacity protected
```

**Funnel giúp phân biệt nhu cầu và lượng tải thực.** Từng mũi tên không nhất thiết bảo toàn số lượng khi có retries, parallel source reads hoặc một request cần nhiều keys; ghi rõ đơn vị đo.

## 50. SLO và error budget cho cache resiliency

Ví dụ hợp đồng:

```text
API read availability:
    >=99.9% đáp ứng contract trong rolling 28 days

API read latency:
    >=99% requests <250ms

Dashboard freshness:
    >=99.9% responses không quá 30s sau source watermark

Cache GET errors:
    operational indicator, không thay user SLO

Source budget:
    <=500 physical aggregate loads/s sustained
    <=120 concurrent loads (theo capacity đã đo)
```

Các con số là **ví dụ**. Nếu source một query trung bình mất 250ms, Little's Law gợi ý tại 500 query/s có khoảng:

\[
L=500\times0{,}25=125
\]

query đang thực thi trung bình, **vượt trần 120** theo mô hình ổn định giả định. Điều này cho thấy 500 QPS và 120 concurrency không đồng thời khả thi nếu 250ms là thời gian giữ slot. Phải điều chỉnh budget, tối ưu query hoặc phân biệt queue wait vs service duration.

**Đặt SLO khả thi bằng capacity measurement**, không chỉ chép QPS/timeout ngẫu nhiên. Khi thiết kế alert, những threshold mâu thuẫn sẽ gây sự cố thường trực.

## 51. Ma trận kiểm thử observability trên nhiều đường đi

| Case | Đường thực thi | Metric/trace kỳ vọng |
| --- | --- | --- |
| 1 | L1 HIT hợp lệ | Một lookup L1 hit, không L2/source |
| 2 | L1 MISS, L2 HIT | L1 miss, L2 hit, promote |
| 3 | L1 MISS, L2 MISS | L2 miss, fallback reason normal_miss |
| 4 | L2 TIMEOUT, source FOUND | L2 error + fallback cache_unavailable + source found |
| 5 | L2 timeout retry rồi hit | Physical error attempt và logical hit |
| 6 | L2 CLUSTERDOWN | Cluster error, breaker/degraded |
| 7 | Redis auth/ACL error | Không tính miss, alert config |
| 8 | Redis payload sai schema | Invalid/decode, không network timeout |
| 9 | Cache GET success, DB timeout | Cache miss + source timeout, không cache error |
| 10 | Cache source load thành công, PUT fail | PUT error riêng, HTTP có thể 200 |
| 11 | DB commit, EVICT fail | Evict error + invalidation backlog |
| 12 | Cached value rev42, request minRevision43 | Usable hit false, invalid_revision |
| 13 | Cache `COUNT=0` | HIT value zero, không fallback |
| 14 | Negative `NOT_FOUND` cache | HIT negative theo domain |
| 15 | Cache MISS nhưng SQL không có record | Source NOT_FOUND |
| 16 | Cache/backend lỗi, DB cũng lỗi | Separate cache/source error + user 5xx |
| 17 | 1000 requests same key | Fallback requests 1000, leaders nhỏ hơn |
| 18 | 1000 distinct keys | Leaders có thể cao; bulkhead hoạt động |
| 19 | Single-flight leader timeout | Followers wait/errors đo riêng |
| 20 | Per-source retry 2 attempts | 1 logical load, 2 physical attempts |
| 21 | Retry bị hủy | Cancellation/timeout không double count |
| 22 | Circuit breaker OPEN | Cache attempts giảm, fallback/degraded rõ |
| 23 | Source bulkhead exhausted | Rejections tăng, in-flight không vượt budget |
| 24 | Redis eviction surge | Miss tăng, eviction tăng, không tự báo command timeout |
| 25 | Caffeine local expiry | L1 MISS, không Redis backend error |
| 26 | Redis failover/reshard | MOVED/ASK/timeout theo client semantics |
| 27 | Auth denied trước cache | Không cache lookup private, denial metric |
| 28 | Cross-tenant envelope mismatch | Invalid_scope, không trả data |
| 29 | Stale allowed within deadline | API stale served, data age đúng |
| 30 | Stale beyond deadline | Reject, không tính usable hit |
| 31 | CDC invalidation lag | Commit-to-visible SLO monitor |
| 32 | Redis timeout bị CacheErrorHandler suppress | Error metric vẫn có |
| 33 | Spring proxy self-invocation | Phát hiện không chạy cache interceptor |
| 34 | Reactor `Mono.empty()` từ nguồn | Không thành Redis timeout |
| 35 | Async caller cancel nhưng loader còn chạy | Source inflight đo đúng |
| 36 | Hàng nghìn request bad key | Metric labels bounded, log sampling |
| 37 | Cache region không traffic | Alert tránh chia cho zero |
| 38 | Slow DB nhưng Redis hit rate tốt | DB p99/capacity vẫn visible |
| 39 | Cache lỗi làm HTTP 200 nhờ fallback | Cache error visible dù 5xx không tăng |
| 40 | Cache outage kéo dài | Recovery, breaker, DB budget và freshness có trace |

Một test chỉ kiểm giá trị response **không đủ**; test khả năng quan sát phải assert **counters/labels/trace status** trong hành trình được kiểm soát.

## 52. Test Spring/Micrometer bằng in-memory registry

Ví dụ khung test:

```java
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class CacheTelemetryTest {
    @Test
    void cacheErrorNotCountedAsMiss() {
        SimpleMeterRegistry registry = new SimpleMeterRegistry();
        CacheTelemetry t = new CacheTelemetry(registry);

        t.lookup("l2", "product_card",
            "error", java.time.Duration.ofMillis(25));

        double errors = registry.get("app.cache.lookup")
            .tags("tier", "l2", "region", "product_card",
                  "outcome", "error")
            .counter().count();

        assertEquals(1.0, errors);

        // Nếu code có metric MISS ở cùng test, assert nó không tăng.
        // Tùy registry, meter chưa từng được tạo có thể vắng hẳn.
    }
}
```

Cần test thêm:

- PUT/EVICT lỗi có metric riêng.
- Source loader found/error counts.
- Fallback reason/decision.
- Max tag values/canonical region.
- Histogram buckets đúng đơn vị.
- Logical attempts vs retries.
- Counter increments không double count qua `finally`/`onError`.

**SimpleMeterRegistry test chỉ kiểm instrumentation code**, không thay integration test Redis/Actuator/Prometheus exporter.

## 53. Tạo fault injection theo từng giai đoạn

### Scenario A — Redis GET nil

```text
Given Redis healthy, key absent.
When API reads key.
Then L2 outcome = MISS.
And fallback reason = normal_miss.
And cache error count unchanged.
```

### Scenario B — Redis timeout rồi source OK

```text
Given Redis command timeout.
When API read arrives.
Then L2 outcome = ERROR timeout.
And fallback reason = cache_unavailable.
And source load attempt occurs only if admitted.
And API may be 200 if source meets contract.
```

### Scenario C — Cache PUT fail sau successful source read

```text
Given source returns ProductCard rev42.
And Redis SET times out.
Then cache_put_error increments.
And source success remains visible.
And API behavior follows best-effort cache policy.
```

### Scenario D — EVICT lỗi sau commit

```text
Given source commits product rev43.
And Redis eviction fails.
Then invalidation_pending/attempt/error signals change.
And stale rev42 must not violate request minRevision/hard freshness.
```

### Scenario E — Source limiter chặn outage

```text
Given Redis unavailable and 3.200 candidates/s.
And source budget <3.200/s.
Then source admitted/physical attempts respect budget.
And rejected/degraded decisions are observable.
And DB pool wait does not grow without limit.
```

Các thử nghiệm phải chạy ở môi trường được phép, không cố gây outage production. Với Redis Cluster failover, test cả client timeouts, retry amplification và recovery; mock exception không tái hiện đầy đủ topology/connection behavior.

## 54. Thử nghiệm số học: traffic tăng và Redis outage

Bài toán:

```text
API QPS                  = 40.000/s
L1 usable hit            = 92%
Redis L2 conditional hit = 95%
Source safe QPS          = 500/s
Source query duration    = 250ms
20 JVM
Local source semaphore   = 8 permits/JVM
Redis outage duration    = 60s
```

### Trạng thái bình thường

\[
Q_{L2}=40.000\times0{,}08=3.200/s
\]

\[
Q_{\text{source}}=3.200\times0{,}05=160/s
\]

### Khi Redis outage

\[
Q_{\text{fallback candidate}}=3.200/s
\]

Nếu không coalescing hoặc limiter, một nguồn budget 500/s có thể bị yêu cầu **6,4 lần** mức an toàn.

### Trần đồng thời của local semaphores

\[
C_{\text{cluster,max}}=20\times8=160
\]

Nếu mỗi query giữ slot 250ms, theo Little's Law, concurrency 160 cho throughput khoảng:

\[
Q_{\text{approx}}=160/0{,}25=640/s
\]

Vẫn **cao hơn safe QPS 500/s** nếu semaphore là rào duy nhất. Cần rate budget/source limiter thêm, hoặc giảm local permits tùy replicas và peak service time.

### Nếu single-flight gộp được 80% requests

Giả sử **trong nhóm 3.200 fallback candidates/s**, đúng 80% được gộp thành followers không mở source attempt riêng, chưa tính retries:

\[
Q_{\text{source leaders}}\approx3.200\times0{,}20=640/s
\]

640/s vẫn vượt budget 500/s. Vì vậy **coalescing cao chưa chắc đủ**, cần thêm bulkhead/rate limit, precompute, stale policy hoặc degraded response.

### Đo trong 60 giây

Nếu 3.200 candidates/s không đổi:

\[
N_{\text{fallback requested}}=3.200\times60=192.000
\]

Số nguồn thực tế phải đo tại `source_attempt_started_total`, không suy từ 192.000. Nếu limiter giữ trung bình 500 attempts/s:

\[
N_{\text{source attempts}}\le500\times60=30.000
\]

theo giả định không có bursts vượt trần và 500 là **physical attempts/s budget**, gồm retries. Phần còn lại phải được coalesced, trả từ stale hợp lệ, chờ trong budget hữu hạn hoặc rejected/degraded; không được bí mật tạo thêm DB traffic.

## 55. Bài tập: xây dashboard phát hiện Redis timeout trước DB outage

Một nhóm có:

```text
L1 Cache: Caffeine, 20 JVM
L2 Cache: Redis Cluster
Spring CacheErrorHandler suppress GET exceptions
PostgreSQL source loads: 160/s bình thường
Redis operation timeout: 30ms
API latency objective: p99 <250ms
Fallback bulkhead: có nhưng chưa instrument
Observability: hiện chỉ có cache hit rate và HTTP 5xx
```

### Câu hỏi

1. Vì sao cache hit rate không đủ phát hiện Redis outage?
2. Redis GET nil phải được ghi thành HIT/MISS/ERROR nào?
3. Cache GET timeout bị suppress phải được instrument ở đâu?
4. Vì sao source load count không bằng fallback requested count?
5. Cần đo coalesced followers và waiters ra sao?
6. Nếu Redis GET retry một lần rồi hit, logical error hay physical timeout được ghi thế nào?
7. Một cache PUT error sau DB read thành công có cần làm API 500 không?
8. EVICT failure sau DB commit cần signal consistency nào?
9. Vì sao `redis_evicted_keys` tăng không có nghĩa Redis GET command lỗi?
10. Làm sao phân biệt connection pool timeout và Redis command processing slow?
11. Tại sao cần p99 histogram ngoài mean latency?
12. Những label nào không được dùng cho Prometheus vì cardinality/PII?
13. Query PromQL nào tính error rate trên Redis L2 logical lookups?
14. Query nào tính fallback requested/s theo `reason`?
15. Cần metric nào để biết actual DB QPS và retries?
16. Một request trả HTTP 200 nhưng Redis fail có được coi là “không có lỗi cache” không?
17. Khi DB bulkhead reject, user-visible SLO và source protection đánh giá thế nào?
18. `source_load_duration` nên đo cả queue wait hay tách hai timers?
19. Một `HIT_STALE` có tính vào usable hit hay không?
20. Test fault injection nào chứng minh Redis timeout không thành cache miss?
21. Khi Redis Cluster failover, per-shard metrics nào hữu ích?
22. Khi cache warmup sau recovery, làm sao tránh retry/warmup storm?
23. Tỷ lệ error 2% trong 5m với 1 lookup/s có nên alert như 2% tại 10.000/s?
24. Freshness SLO cần đo `asOf` và watermark khác nhau thế nào?
25. Hãy thiết kế sáu panel chính và hai alert có runbook.

### Hướng đáp án

- Cần **logical L2 GET outcomes**, `cache operation errors` và physical retry attempts, không dựa chỉ hit rate.
- Fallback funnel đo `requested/admitted/coalesced/rejected/started/completed`.
- Actual nguồn QPS đo tại driver/source attempt boundary, cùng in-flight/pool wait.
- HTTP p99, 5xx, stale served/rejected và freshness SLI vẫn là signal người dùng.
- Caffeine có stats provider nhưng không tự biết L2 health hoặc correctness.
- Redis server `keyspace_hits` là infrastructure metric, không thay L2 conditional hit rate của ứng dụng.
- Prometheus labels cần bounded enum, không raw tenant/user/cache key.
- Alerts cần kết hợp threshold, traffic và multi-window SLO burn.
- Test có redis nil, redis timeout, decode error, DB timeout, PUT/EVICT lỗi và concurrent fallback.
- Runbook ưu tiên bảo vệ source, phân biệt lỗi backend với miss/eviction, rồi kiểm freshness sau recovery.

## 56. Runbook khi fallback traffic tăng đột biến

1. **Đọc fallback reason**: `normal_miss`, `cache_unavailable`, `cache_decode_error`, `cache_stale` hay `manual_bypass`?
2. **Xác nhận cache health**: Redis GET logical errors, physical retries, per-node latency, connection pool wait.
3. **Nếu errors bị suppress**, kiểm `CacheErrorHandler` và tracing để không coi là MISS.
4. **Nếu MISS tăng**, kiểm L1 restart, TTL, key namespace, Redis eviction/expiry và working set.
5. **Đo source funnel**: candidates → admitted/coalesced/rejected → physical DB calls.
6. **Bảo vệ nguồn ngay**: circuit breaker, source bulkhead, queue shedding, retry budget; không cho unbounded fallback.
7. **Kiểm latency và user impact**: API p95/p99, 5xx, stale served/degraded.
8. **Kiểm freshness/consistency**: hard deadline, minRevision, invalidation backlog, stale fill.
9. **Nếu lỗi decode**, kiểm rolling deployment/schema/serializer, không retry network vô hạn.
10. **Nếu Redis Cluster lỗi**, điều tra topology, failover, shard hotness và client retries.
11. **Phục hồi có kiểm soát**: half-open probes, warming hot keys có chọn lọc, không refill toàn corpus đồng loạt.
12. **Đối soát sau phục hồi**: source QPS trở về baseline, revision/freshness đúng và backlog invalidation được xử lý.
13. **Ghi postmortem**: thiếu metric nào, alert trễ bao lâu, retry amplification tăng đến đâu, test nào cần bổ sung.

**Đừng điều trị mọi spike bằng tăng TTL hoặc scale Redis**. Lỗi có thể nằm ở codec, source query, cache key cardinality, connection pool hoặc missed invalidation; cần phân loại trước khi thay đổi production.

## 57. Runbook khi Redis nhìn khỏe nhưng API p99 xấu

Có thể xảy ra:

```text
Redis GET success rate = 99.99%
Redis p99 = 3ms
API p99 = 900ms
PostgreSQL p99 = 800ms
```

Điều này cho thấy **Redis GET không phải nút cổ chai duy nhất**. Khả năng:

- L1/L2 miss rate cao do key cardinality hoặc invalidation.
- Source loader fan-out và DB pool wait.
- Caffeine GC/heap pressure.
- Single-flight followers chờ loader quá lâu.
- Serialization/value size lớn.
- Authorization/backend khác chậm.
- App thread pool/executor saturation.
- Retries ở tầng source mà Redis metrics không ghi.

Các bước:

1. Trace requests chậm theo route và cache region.
2. So L1 miss, conditional L2 miss và actual source calls.
3. Tách source queue wait và query service time.
4. Kiểm GC/pool/executor.
5. Kiểm refresh/revalidation, `minRevision` hoặc hard deadline làm invalid hit.
6. Đo số distinct keys, working set và eviction.
7. Điều chỉnh phù hợp: indexing/materialization, admission, query shaping, preload, limiter.
8. Kiểm correctness sau mọi thay đổi TTL/fallback.

**Một Redis khỏe không bảo đảm API khỏe; một cache hit nhanh không tự bảo đảm dữ liệu đủ mới.**

## 58. Runbook khi lỗi cache bị che bởi kết quả thành công

Khi HTTP 5xx gần 0 nhưng DB queries đột ngột tăng:

1. Kiểm Redis GET logical error rate và physical timeouts.
2. Kiểm `CacheErrorHandler` suppress behavior.
3. Xem fallback reason distribution trước/sau tăng tải.
4. Kiểm traces có Redis timeout → DB found → HTTP 200 hay không.
5. Kiểm source QPS, concurrency và headroom để ngăn cascade.
6. Tạm giới hạn retry và mở breaker theo policy nếu Redis đang lỗi.
7. Nếu fallback vượt budget, degrade những endpoint ít quan trọng hơn.
8. Bật/kiểm alerts với error rate + fallback load để không phụ thuộc HTTP 5xx.
9. Khi Redis hồi phục, theo dõi bão warmup, stampede và stale fill.
10. Review việc phân loại errors: **không được viết `catch(Exception) -> return null`** ở cache adapter.

**User-visible success không xóa dấu vết hạ tầng lỗi**. Đo sự phục hồi của cache theo logical và physical operations, không chỉ status code.

## 59. Checklist instrument và nghiệm thu

- [ ] Có taxonomy rõ HIT/MISS/STALE/INVALID/ERROR.
- [ ] Redis GET nil không bị đếm thành timeout.
- [ ] Redis timeout không bị biến thành MISS do catch/suppress.
- [ ] Cached COUNT=0 và negative NOT_FOUND là domain results hợp lệ.
- [ ] L1 và L2 có metrics riêng theo đúng conditional denominator.
- [ ] Physical cache attempts và logical lookups được đếm riêng.
- [ ] Retry recovery và retry exhaustion có metric.
- [ ] PUT/EVICT/CLEAR/REFRESH errors không bị gộp vào GET.
- [ ] Fallback reason được phân loại theo nguồn gốc.
- [ ] Fallback requested/admitted/coalesced/rejected có counters.
- [ ] Source leader loads, actual physical attempts và in-flight được đo.
- [ ] Wait time trên source bulkhead và single-flight follower có histogram.
- [ ] HTTP/API latency p95/p99 và 5xx/degraded không bị bỏ qua.
- [ ] Freshness `asOf`/watermark/hard deadline được xác minh.
- [ ] Source version/authorization/scope mismatch không bị tính là usable hit.
- [ ] Caffeine `recordStats` và Micrometer binding theo config thực tế.
- [ ] Redis client/server metrics không bị hiểu là cùng hit ratio.
- [ ] Spring `CacheErrorHandler` suppress lỗi vẫn instrument.
- [ ] Redis Cluster per-node/shard latency, routing, failover được theo dõi.
- [ ] Connection/pool acquire/command/source timeouts được phân biệt.
- [ ] Exponential retry/jitter/deadline và amplification được đo.
- [ ] Circuit breaker OPEN/HALF_OPEN và bulkhead rejects có metrics.
- [ ] Invalidation backlog, CDC lag và commit-to-visible được theo dõi.
- [ ] Cache cold start, eviction và key cardinality có signals.
- [ ] Không dùng raw cache key, tenant/user ID, query text, PII làm labels.
- [ ] Logs/traces redact payload/headers/token và sampling hợp lý.
- [ ] PromQL dashboard có denominator/units nhất quán và traffic guard.
- [ ] Alerts không chỉ dựa vào HTTP 5xx hoặc Redis server INFO.
- [ ] SLO gồm availability, latency, freshness và source protection.
- [ ] Test nil/timeout/decode/PUT/EVICT/source error/failover.
- [ ] Test 1.000 followers cùng key không double count source loads.
- [ ] Test Redis outage không vượt ngân sách PostgreSQL.
- [ ] Test quyền tenant và revision cả khi cache hit và fallback.
- [ ] Có controlled warmup/recovery runbook và postmortem template.
- [ ] Đã xác minh tên series Prometheus thật theo exporter/version.
- [ ] Có người phụ trách metric contract và triage.

## 60. Quy tắc quyết định khi quan sát đường dự phòng

Một bảng tổng hợp:

| Tình huống quan sát | Diễn giải phù hợp | Hành động ưu tiên |
| --- | --- | --- |
| MISS tăng, error gần 0, eviction tăng | Cache key bị đẩy sớm/working set vượt RAM | Sizing/admission/key cardinality |
| MISS tăng sau rollout, errors 0 | Namespace/key v mới hoặc cold L1 | Warmup, rollout và source limiter |
| Redis timeout tăng, fallback tăng | Cache backend suy giảm | Breaker, bounded fallback, điều tra Redis |
| Redis errors cao nhưng HTTP 200 vẫn cao | Fallback đang che lỗi backend | Kiểm DB headroom và errors bị suppress |
| Fallback requested cao, source attempts thấp | Single-flight hoặc limiter hoạt động | Kiểm follower p99/rejections |
| Source attempts cao hơn fallback leaders | Source retries hoặc multiple queries per load | Kiểm retry amplification, SQL cost |
| GET khỏe, EVICT errors tăng | Freshness/invalidation risk | Durable retry/version guard |
| HIT cao, stale rejected cao | TTL/hard deadline hoặc projection lag | Freshness pipeline, refresh/version |
| Redis p99 thấp, API p99 cao | Chậm ngoài Redis GET | Traces, source/GC/queues |
| Cache error thấp nhưng cross-scope mismatch có | Lỗi bảo mật/cache key/serializer | Incident response và chặn data leak |
| Post-recovery Redis hit tăng nhưng source vẫn cao | Cache warming/stampede/traffic khác | Funnel và physical source queries |

**Đừng hành động chỉ dựa vào một màu đỏ trên dashboard.** Hãy xác định nguyên nhân, tầng tác động, ngân sách nguồn, tính đúng đắn và mức độ ảnh hưởng người dùng.

## Kết luận

Để **theo dõi lỗi, timeout và số yêu cầu đi theo đường dự phòng**, cần quan sát trọn vẹn đường **Caffeine L1 → Redis L2 → source loader → PostgreSQL → response**, với outcomes tường minh và đo đúng ranh giới. **Cache miss là một kết quả tra cứu hợp lệ, Redis timeout là lỗi backend, còn fallback requested không đồng nghĩa một truy vấn DB đã chạy.** Vì vậy, hit rate chỉ là một góc nhìn; phải bổ sung **cache error/timeout rate, retry amplification, fallback admitted/coalesced/rejected, physical source QPS, queue wait, circuit breaker, bulkhead, user p99 và freshness**.

Trong module **DATA_CACHING**, đo lường tốt giúp chọn TTL, cache keys, eviction, invalidation, chống stampede và kiến trúc Caffeine/Redis/Spring Cache mà không hi sinh **tính đúng đắn, độ mới hoặc dung lượng**. Dùng Micrometer, Prometheus và OpenTelemetry để kết hợp metrics/traces/logs; chú ý denominators, units, histogram, cardinality và privacy. Kiểm chứng bằng fault injection cả đường **Redis GET nil, timeout, decode failure, source timeout, cache PUT/EVICT fail, Redis outage và recovery**. Một hệ thống chịu lỗi thực sự không chỉ tiếp tục trả response khi cache hỏng: **nó biết đã gặp lỗi ở đâu, bao nhiêu request đi theo đường dự phòng, nguồn có được bảo vệ hay không, và người dùng có nhận dữ liệu đúng trong giới hạn đã cam kết.**

