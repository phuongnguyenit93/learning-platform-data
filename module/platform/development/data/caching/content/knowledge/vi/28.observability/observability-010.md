# Thiết lập cảnh báo theo tác động tới người dùng và tải nguồn

> **Chương:** Quan sát hệ thống  
> **Module:** DATA_CACHING  
> **Phạm vi:** Thiết kế cảnh báo dựa trên trải nghiệm người dùng và khả năng chịu tải của nguồn dữ liệu khi ứng dụng dùng Caffeine L1, Redis L2, Spring Cache, CDN/HTTP cache, TTL, eviction, invalidation và chống cache stampede. Tập trung vào việc báo đúng sự cố cần hành động, thay vì chỉ theo dõi cache hit ratio một cách rời rạc.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Chuyển mục tiêu kinh doanh và SLO thành các cảnh báo về lỗi, độ trễ, dữ liệu stale, từ chối truy cập sai và tải nguồn.
2. Phân biệt **triệu chứng với nguyên nhân**: hit rate giảm, Redis miss, eviction hay TTL expiration không nhất thiết là sự cố đối với người dùng.
3. Thiết kế hệ thống đo các tầng CDN → Spring API → Caffeine L1 → Redis L2 → DB/source, có mẫu số và điều kiện đo rõ.
4. Tính nguồn truy vấn dự kiến từ conditional hit rates; phân biệt DB QPS, pool wait, CPU, connection saturation và retry amplification.
5. Thiết lập cảnh báo dùng error-budget burn rate, nhiều cửa sổ thời gian, threshold theo capacity và suppression theo ngữ cảnh.
6. Viết PromQL minh họa cho request error rate, latency histograms, Redis failures, L1/L2 hits, cache bypass và DB overload.
7. Đo freshness bằng source revision/age, không lấy Redis TTL hoặc HTTP `Age` làm bằng chứng dữ liệu mới.
8. Dùng dashboard và alert grouping để đưa on-call đến đúng runbook, tránh bão cảnh báo khi Redis hoặc CDN gặp lỗi.
9. Xử lý nhãn metric và logs an toàn, không đưa raw cache key, user ID, token hay PII vào hệ thống quan sát.
10. Kiểm tra và diễn tập cảnh báo qua cold cache, hot-key stampede, Redis outage, invalidation race, DB saturation, stale-permission và CDN purge.

## 1. Cảnh báo cache phải trả lời: người dùng chịu tác động gì?

Một hệ thống có thể báo:

```text
Redis cache hit ratio dropped from 94% to 68%.
Caffeine eviction count increased.
CDN MISS grew 3x.
```

Những tín hiệu này có thể hoàn toàn bình thường sau deploy, đổi traffic mix hoặc TTL expiry theo lịch. Trong khi đó, Redis hit ratio vẫn đạt 99% nhưng ứng dụng trả hồ sơ thiếu quyền hoặc dữ liệu giá cũ thì sự cố nghiêm trọng có thể không hiện lên từ hit ratio.

Một thông báo có ích hơn:

```text
Catalog GET p99 > 300ms for 8 minutes,
DB source reads 1,950/s while safe budget is 1,600/s,
Redis L2 timeout increased during same window.
Runbook: cache-to-source overload.
```

Hoặc:

```text
After policy revocation commit, synthetic request by revoked viewer
still returns private fields; security correctness alarm.
```

**Nguyên tắc:** đặt cảnh báo khẩn cấp trên **user-visible symptoms, correctness violations hoặc source capacity risk**; cache-tier signals đóng vai trò định tuyến nguyên nhân và dự báo nguy cơ khi đã có ngưỡng hành động rõ.

## 2. Mục tiêu của DATA_CACHING và mô hình thiệt hại

Trong DATA_CACHING, cache giảm độ trễ/tải nguồn nhưng phải kiểm soát tính đúng đắn, độ mới và dung lượng. Khi quan sát, có bốn nhóm kết quả:

| Nhóm | Câu hỏi cần trả lời | Triệu chứng |
| --- | --- | --- |
| **Availability** | Request có thành công theo hợp đồng? | 5xx, timeout, overload/reject |
| **Latency** | Người dùng có chờ quá lâu? | p95/p99, slow request ratio |
| **Correctness/Freshness** | Kết quả có đúng và đủ mới? | stale revision, sai quyền, negative 404 sai |
| **Source safety** | DB/origin có đang quá tải vì miss/refill? | QPS, pool saturation, queue wait, throttling |

Một fifth dimension là chi phí, thường dùng để đánh giá xu hướng và capacity planning, không nhất thiết page mỗi khi có thay đổi nhỏ.

### Ví dụ ràng buộc

Hệ thống giả định:

- Public catalog: GET success 99,95% trong rolling 30 ngày.
- 99% requests dưới 250 ms trong rolling 30 ngày.
- Catalog chấp nhận dữ liệu trễ tối đa 30 giây sau update, với đường kiểm chứng source revision.
- Checkout price không được dùng bản stale làm quyết định.
- DB còn headroom tối đa 1.500 source reads/s trong giờ cao điểm.
- Permission revocation phải được thực thi theo security contract, không phụ thuộc Redis TTL.

Từng mục tiêu cần **measurement source** và route/service scope cụ thể. Những con số trên là ví dụ thiết kế, không phải chuẩn chung.

## 3. Sơ đồ đường đọc và điểm gắn telemetry

```mermaid
flowchart LR
    B["Browser / client"] --> C["CDN / HTTP cache"]
    C -->|MISS / revalidate| A["Spring Boot API"]
    A --> Z["Authentication / Authorization"]
    A --> L1["Caffeine L1"]
    L1 -->|MISS| L2["Redis L2"]
    L2 -->|MISS / ERROR| S["DB / source"]
    S --> L2
    L2 --> L1
    L1 --> A
    A --> C
    C --> B
```

Để hiểu tác động, cần quan sát từng lớp nhưng không nhầm mẫu số:

- Browser/CDN request throughput, status, response latency, bytes và cache status.
- Origin requests thực đi qua Spring Boot.
- Caffeine L1 lookups/hits/misses/evictions.
- Redis L2 lookups **trong những requests đã trượt L1**, hits, misses, timeouts và command latency.
- DB reads do cache miss/fallback, queue/pool wait, CPU/I/O, lock latency.
- Invalidation/outbox/generation propagation và source revision của response.
- API route/tenant tier/data classification để gắn user impact.

**Một CDN HIT không đi qua Spring Boot**, nên origin request histogram không thể đại diện cho toàn bộ trải nghiệm của client nếu CDN đóng vai trò lớn. Cần kết hợp edge metrics hoặc synthetic probes với origin telemetry.

## 4. Ưu tiên các tín hiệu theo mức hành động

| Cấp | Tín hiệu | Tại sao hữu ích |
| --- | --- | --- |
| Page/incident | SLO error-budget burn cao | Người dùng đang mất availability/latency budget |
| Page/incident | Source QPS/DB pool nguy hiểm + latency/errors tăng | Cache failure có thể kéo hệ thống nguồn sập |
| Page/security | Phát hiện truy cập trái quyền hoặc stale critical | Correctness/security không thể giải bằng thêm cache |
| Ticket/warning | Outbox invalidation lag vượt risk window | Có nguy cơ dữ liệu cũ |
| Ticket/warning | Conditional hit ratio giảm bền vững | Có thể cần phân tích capacity/key/TTL |
| Dashboard | Redis memory, evictions, Caffeine estimatedSize | Dấu hiệu chẩn đoán, không mặc định incident |
| Dashboard | Cold-start MISS spike sau deploy | Có thể là trạng thái mong đợi |
| Dashboard | CDN 304/HIT ratio | Hiệu quả băng thông và origin load |

### Không page trên mỗi cache metric

Nếu một thay đổi workload hợp lệ làm hit ratio 95%→75% nhưng API latency vẫn đạt SLO và DB còn headroom lớn, page lúc 2 giờ sáng thường không giúp người dùng. Hãy tạo ticket/monitor cho xu hướng và capacity, chỉ nâng severity khi có ngưỡng tác động/khả năng sụp đổ được xác định.

## 5. Golden signals và việc cache có thể làm lệch số đo

Các golden signals thường dùng:

1. **Latency:** request latency end-to-end và độ trễ dependency.
2. **Traffic:** requests/s theo service/route.
3. **Errors:** failed requests, timeouts, consistency violations.
4. **Saturation:** DB/Redis/pool/queue/CPU/memory approaching limits.

Trong hệ thống cache, latency trung bình có thể giảm vì 99% HIT rất nhanh trong khi 1% MISS chậm 3 giây. p99 (và slow request ratio) mới thể hiện nhóm người dùng bị ảnh hưởng; thậm chí p99 có thể che dưới một nhóm nhỏ hơn p99 nếu traffic mix khác nhau.

Ví dụ:

```text
99.2% requests: 4ms cache hit
0.8% requests: 1,500ms DB read
Average ~16ms
p99 có thể vẫn gần vùng hit, vì 0.8% < 1%.
```

Đây là phân bố minh họa; percentile cụ thể phụ thuộc phương pháp tính và sample count. Cần đo **tỷ lệ requests vượt deadline** (ví dụ >250 ms) bên cạnh p95/p99, nhất là khi một loại request hiếm nhưng quan trọng.

## 6. Phân biệt SLI, SLO, alert và dashboard

- **SLI (Service Level Indicator):** giá trị đo, ví dụ tỷ lệ GET catalog được trả thành công trong 250 ms.
- **SLO (Service Level Objective):** mục tiêu, ví dụ ≥99,9% trong rolling 30 ngày.
- **Error budget:** phần request được phép không đạt SLO trong cửa sổ.
- **Alert:** điều kiện cần hành động để tránh/giảm vi phạm SLO hoặc source exhaustion.
- **Dashboard:** nơi hiển thị dữ liệu, không tự trở thành một chính sách gọi on-call.
- **Runbook:** hành động chẩn đoán, giảm tác động và xác minh.

### Ví dụ SLI dựa trên kết quả

Với endpoint `GET /catalog/{id}`, request có thể được tính là tốt khi:

- Có kết quả nghiệp vụ hợp lệ.
- HTTP request hoàn tất trong latency target.
- Không xảy ra lỗi server/dependency làm request thất bại.

Nếu một product thật sự không tồn tại, HTTP 404 có thể là kết quả **đúng** và không nên tự động tính là availability failure. Nhưng 404 do Redis timeout bị map sai thành NOT_FOUND thì là lỗi. SLI cần định nghĩa từ **business semantics**, không chỉ một regex status code.

## 7. Conditional hit ratio: hiểu đúng mẫu số

Có ba tỷ lệ khác nhau:

\[
H_{L1}=
\frac{\text{L1 hits}}{\text{L1 eligible lookups}}
\]

\[
H_{L2\mid missL1}=
\frac{\text{L2 hits}}{\text{L2 eligible lookups sau L1 miss}}
\]

\[
H_{\text{overall}}=
1-(1-H_{L1})(1-H_{L2\mid missL1})
\]

Công thức tổng hợp giả định mọi L1 miss đều đi L2, mọi L2 hit phục vụ đúng và không có bypass/error/negative semantics thay đổi mẫu số.

### Ví dụ

L1 hit 80%, Redis L2 hit 90% **trong số L1 miss**:

\[
H_{\text{overall}}=1-0{,}2\times0{,}1=0{,}98=98\%
\]

Với 20.000 eligible reads/s, DB demand từ double miss lý tưởng:

\[
Q_{\text{DB}}=20.000(1-0{,}98)=400/s
\]

Nếu Redis outage làm L2 không dùng được, DB fallback **muốn** lên 4.000/s, dù L1 vẫn 80% hit. Đây là mức demand, không nhất thiết actual QPS nếu có budget/load shedding.

**Không chia Redis hits cho tổng API requests** rồi gọi đó là “Redis hit rate”; CDN hits, L1 hits và cache bypass làm mẫu số thay đổi.

## 8. Định nghĩa các outcome để đo chính xác

Một cache lookup nên có outcome rõ:

| Outcome | Ý nghĩa | Tính vào metric nào? |
| --- | --- | --- |
| `HIT_VALID` | Có entry hợp lệ, được dùng | valid hit |
| `MISS` | Key không có hoặc đã hết TTL | miss |
| `NEGATIVE_HIT` | Source-confirmed absent, còn hợp lệ | negative hit |
| `HIT_STALE_REJECTED` | Có value nhưng revision/visibility không đủ | stale rejected |
| `BYPASS` | Cố ý không cache (private/policy/canary) | bypass riêng |
| `ERROR_TIMEOUT` | Redis network/command timeout | dependency error |
| `ERROR_DESERIALIZE` | Value/schema không đọc được | payload/schema error |
| `CIRCUIT_OPEN` | Không được phép gọi Redis vì breaker | blocked call |
| `FALLBACK_SOURCE` | Đã thử source sau miss/error | source load |
| `FALLBACK_REJECTED` | Không có source permit/deadline | protection signal |
| `STALE_SERVED_ALLOWED` | Trả stale trong window được phép | permitted stale |
| `ACCESS_DENIED` | Caller không đủ quyền | security/business outcome |

**MISS không đồng nghĩa Redis lỗi.** Coi mọi MISS là failure có thể dẫn đến breaker mở nhầm; coi mọi timeout là MISS sẽ làm source QPS tăng mà dashboard vẫn báo Redis “hoạt động bình thường”.

## 9. Cân nhắc tỷ lệ HIT theo region và access pattern

Hai cache regions cùng HIT 80% có thể có giá trị rất khác:

- Region `publicCatalog`: mỗi miss dẫn tới query DB phức tạp, nhiều join.
- Region `featureFlagStatic`: mỗi miss là một phép tính 0,1 ms.
- Region `privateProfile`: per-viewer caching có thể không đáng vì ít reuse và rủi ro quyền.
- Region `inventoryDisplay`: HIT cao nhưng stale quá mức gây sai trải nghiệm.
- Region `negativeCustomer`: nhiều negative hits hợp lệ nhưng có thể che source errors nếu mapping sai.

Đánh giá hit ratio luôn kèm:

1. Request volume và eligible lookup count.
2. Cost per miss (CPU, I/O, latency, bytes).
3. Freshness and correctness classification.
4. Region/schema deployment changes.
5. Evictions/TTL/memory pressure.
6. Tỷ lệ bypass và errors.
7. Đường fallback khi source bị giới hạn.

**Hit ratio là tối ưu hóa, không phải SLO độc lập của người dùng.** Một thay đổi giảm hit rate mà giảm data staleness đúng yêu cầu có thể là quyết định có lợi.

## 10. Các nguồn đo phải được phân biệt

| Nguồn | Đo tốt | Giới hạn |
| --- | --- | --- |
| Spring MVC/WebFlux HTTP server metrics | Origin latency/error/traffic | Không bao gồm CDN HIT không tới origin |
| Spring Cache/Micrometer cache metrics | Hit/miss/eviction tùy provider và binder | Không tự thể hiện full L1→L2 semantics |
| Caffeine StatsCounter | Local hits/misses/evictions/load | Theo mỗi process, có thể reset khi restart |
| Redis INFO/latency/commandstats | Server memory/commands/network | Không biết mọi business key/scope |
| Redis client telemetry | Timeout/connection/pool/command latency | Không đại diện toàn DB cost |
| DB/exporter/tracing | Actual query time, pool wait, CPU, locks | Không cho biết cache-key root cause một mình |
| CDN provider | Edge hit, MISS, egress, purge jobs | Tags/status semantics vendor-specific |
| Application revision probes | End-to-end freshness/security | Probe coverage không đại diện mọi resource |
| Logs/traces | Correlation và root cause | Sampling/PII/retention cần quản lý |

**Đừng so counters từ các lớp như thể cùng một request sample set.** Redis `keyspace_hits` có thể bao gồm commands của nhiều services/regions, còn API metric có thể chỉ tính riêng catalog. Liên kết đúng đơn vị và scope khi dùng để kết luận.


## 11. Đo tác động tới người dùng bằng good/bad requests

Thay vì lấy mọi 4xx là lỗi, ứng dụng có thể định nghĩa một SLI counter đơn giản:

```text
app_user_request_outcomes_total{
  service="catalog",
  route="GET /catalog/{id}",
  outcome="good|bad"
}
```

Một request là `bad` khi không đáp ứng điều kiện **được công bố**: ví dụ 5xx, timeout hoặc response vượt latency deadline, nhưng 404 hợp lệ không bị tính xấu. Nếu thiết kế SLO availability và latency tách nhau, nên có **hai SLI riêng**, tránh đếm cùng request hai lần trong cùng phép cộng.

Ví dụ tỷ lệ bad requests trên 5 phút trong PromQL (series do ứng dụng **tự instrument**, không phải metric mặc định):

```promql
sum(rate(app_user_request_outcomes_total{
  service="catalog", outcome="bad"
}[5m]))
/
sum(rate(app_user_request_outcomes_total{
  service="catalog", outcome=~"good|bad"
}[5m]))
```

Công thức cần thêm điều kiện **đủ lưu lượng** và cơ chế xử lý khi denominator bằng 0; không coi giá trị NaN/absent là “OK”. Với hệ thống ít traffic, synthetic checks hoặc count-based windows có thể có ý nghĩa hơn tỷ lệ ngắn hạn.

### Vì sao dùng route templates?

Dùng `route="GET /catalog/{id}"` thay `route="/catalog/p17"` để tránh hàng triệu time series, rò ID và histogram rời rạc. Endpoint class/tenant tier nếu cần nên là nhãn cardinality thấp và có data-classification policy.

## 12. Cảnh báo theo error budget: từ SLO tới burn rate

Nếu SLO availability là **99,9% trong 30 ngày**, phần ngân sách lỗi:

\[
E = 1 - 0{,}999 = 0{,}001 = 0{,}1\%
\]

Burn rate tại một cửa sổ bằng:

\[
B=\frac{\text{observed bad-request ratio}}{E}
\]

Ví dụ trong 1 giờ tỷ lệ bad requests = 1,44%:

\[
B=\frac{0{,}0144}{0{,}001}=14{,}4
\]

Nếu tốc độ này kéo dài, 1 giờ sẽ tiêu thụ:

\[
14{,}4 \times \frac{1}{30\times24}
=0{,}02
=2\%
\]

của ngân sách lỗi 30 ngày.

**Burn rate biến lỗi cụ thể thành rủi ro cạn error budget**, thích hợp làm paging hơn báo động Redis misses đơn thuần. Nhưng phải gắn measurement với routes/user cohorts thực; sai mẫu số sẽ dẫn đến sai mức nghiêm trọng.

## 13. Multi-window, multi-burn-rate: bắt nhanh và giảm nhiễu

Một cấu hình tham khảo cho SLO 99,9%/30 ngày:

| Loại | Window dài | Window ngắn | Burn threshold | Ý nghĩa |
| --- | --- | --- | ---: | --- |
| Fast burn | 1 giờ | 5 phút | 14,4× | Lỗi nghiêm trọng, page nhanh |
| Slow burn | 6 giờ | 30 phút | 6× | Xu hướng bền vững, cần can thiệp |
| Lower urgency | 3 ngày | 6 giờ | 1× | Ticket/capacity review tùy chính sách |

Các ngưỡng là **ví dụ thường dùng để minh họa nguyên lý**; điều chỉnh dựa trên SLO window, page policy, user volume và incident cost, không coi là chuẩn áp dụng mọi nơi.

Với fast burn, yêu cầu **cả window dài và ngắn vượt ngưỡng**: dài xác nhận lỗi đáng kể, ngắn xác nhận lỗi còn đang tiếp diễn. Cách này giảm alert khi một spike ngắn đã kết thúc nhưng vẫn còn ảnh hưởng đến average window dài.

### Cẩn thận với low volume

Một endpoint 2 requests/giờ có 1 lỗi sẽ cho bad ratio 50%, nhưng một lần lỗi đơn lẻ chưa chắc cần page cả đội. Thêm minimum event count hoặc synthetic critical-flow check và đánh giá mức quan trọng. Ngược lại, permission/security violation có thể yêu cầu alert ngay dù chỉ một lần được xác minh.

## 14. PromQL mẫu: ghi nhận burn rate theo cửa sổ

Giả sử application tự phát counter:

```text
app_user_request_outcomes_total{service,route,outcome="good|bad"}
```

Recording rules minh họa:

```yaml
groups:
  - name: catalog-slo
    interval: 30s
    rules:
      - record: catalog:bad_ratio:rate5m
        expr: |
          sum(rate(app_user_request_outcomes_total{service="catalog",outcome="bad"}[5m]))
          /
          sum(rate(app_user_request_outcomes_total{service="catalog",outcome=~"good|bad"}[5m]))
      - record: catalog:bad_ratio:rate1h
        expr: |
          sum(rate(app_user_request_outcomes_total{service="catalog",outcome="bad"}[1h]))
          /
          sum(rate(app_user_request_outcomes_total{service="catalog",outcome=~"good|bad"}[1h]))
      - alert: CatalogFastErrorBudgetBurn
        expr: |
          (catalog:bad_ratio:rate5m > 0.0144)
          and
          (catalog:bad_ratio:rate1h > 0.0144)
        for: 2m
        labels:
          severity: page
          team: catalog
        annotations:
          summary: "Catalog SLO đang tiêu thụ error budget nhanh"
          runbook_url: "https://docs.example.test/runbooks/catalog-slo"
```

**Đây là cấu hình minh họa**: `docs.example.test` là URL giả, metrics và recording rules cần được đặt phù hợp hệ thống Prometheus/Alertmanager thực. Một warning/critical policy nên xem additional volume gates và sự khác biệt giữa good/bad requests.

### Kiểm tra mẫu số

Nếu các series `good` và `bad` không tồn tại khi traffic bằng 0, PromQL có thể không xuất một sample thay vì zero. Cần rule riêng cho **absence of telemetry** và traffic minimum, không chỉ thêm `clamp_min(...,1)` bừa vì có thể tạo tỷ lệ sai.

## 15. Cảnh báo request latency: histogram và slow ratio

Đối với request latency, histogram cho phép tổng hợp từ nhiều pods và tính tỷ lệ vượt threshold.

Giả sử exporter có classic histogram:

```text
http_server_requests_seconds_bucket{
  service="catalog",
  uri="/catalog/{id}",
  method="GET",
  le="0.250"
}
http_server_requests_seconds_count{...}
```

Tên và nhãn thực tế phụ thuộc Spring Boot/Micrometer/OTel/Prometheus configuration; đây là convention ví dụ.

Tỷ lệ request mất hơn 250 ms:

```promql
1 -
(
  sum(rate(http_server_requests_seconds_bucket{
    service="catalog", uri="/catalog/{id}",
    method="GET", le="0.25"
  }[5m]))
  /
  sum(rate(http_server_requests_seconds_count{
    service="catalog", uri="/catalog/{id}",
    method="GET"
  }[5m]))
)
```

Công thức tính ratio trên **các observed requests đến Spring origin**. Đừng suy đây là toàn bộ CDN-client latency. Nếu CDN chiếm phần lớn traffic, cần thêm edge/browser RUM metrics hoặc synthetic probes.

### p99 từ classic histogram

```promql
histogram_quantile(
  0.99,
  sum by (le) (
    rate(http_server_requests_seconds_bucket{
      service="catalog", uri="/catalog/{id}", method="GET"
    }[5m])
  )
)
```

Histogram quantile là **ước lượng** bị ảnh hưởng bucket boundaries và data distribution. Không lấy trung bình các p99 từ từng pod để tạo fleet p99; hãy hợp nhất buckets rồi tính. Với native histograms hoặc metrics không có buckets, PromQL cần thay đổi theo instrument thực.

## 16. Cảnh báo nguồn tải: QPS phải đi cùng saturation

Một DB còn chịu được 2.000 reads/s không có nghĩa cứ vượt 2.001/s phải page trong mọi điều kiện: query cost, cache ở DB, I/O và workload thay đổi. Ngược lại 1.500/s với nhiều slow joins có thể đã cạn CPU/pool.

Nên kết hợp:

- DB/source read request rate.
- Query latency p95/p99.
- Active/idle/pending connections, pool acquisition wait.
- CPU, disk I/O, lock contention, replication lag.
- DB timeouts/rejects, transaction queueing.
- Redis L2 errors/miss spikes và Caffeine L1 hit/eviction.
- API errors/slow request ratio.

### Hai nhóm alert

**Early warning:** DB read QPS gần capacity limit một thời gian và headroom giảm, dù user impact chưa rõ. Ưu tiên warning hoặc page theo mức imminent risk đã đánh giá.

**User-impact incident:** DB pool wait/timeout và API latency/5xx xấu đồng thời. Đây là page có khả năng cần hành động ngay.

**Đừng đánh đồng QPS với utilization:** nguồn có thể phục vụ 5.000 cheap index lookups/s nhưng chỉ 500 expensive scans/s. Có thể đo weighted source work/CPU time, query class và queue time để tinh chỉnh limit.

## 17. Cảnh báo cache-miss amplification theo tải nguồn

Gọi:

- \(Q\): số requests/s đủ điều kiện cache.
- \(H_1\): L1 valid hit ratio.
- \(H_2\): L2 conditional valid hit ratio.
- \(B\): tỷ lệ L1 misses bypass Redis hoặc Redis unavailable.
- \(F\): source fallback rate bị admission/bulkhead giới hạn.

Mô hình đơn giản không bypass/errors:

\[
Q_{\text{source,demand}}
=Q(1-H_1)(1-H_2)
\]

Nhưng trong thực tế nên **đếm source calls** thay vì chỉ ước lượng từ hits, vì:

- Redis timeout → fallback source dù key có tồn tại.
- Cache bypass cố ý → source calls ngoài mẫu L2.
- Refresh-ahead/prefetch tạo source calls không do user miss trực tiếp.
- Duplicate concurrent loaders có thể nạp cùng một key.
- Negative caching và source errors làm thay đổi số calls.
- Cache write error có thể làm misses lặp lại trong nhiều requests.

Một metric phù hợp:

```text
cache_source_load_attempts_total{
  service,region,reason="l1_l2_miss|redis_error|bypass|refresh|reconcile"
}
```

Và:

```text
cache_source_load_outcomes_total{service,region,outcome="success|timeout|error|denied_budget"}
```

**Chỉ báo “Redis hit giảm” không mô tả trực tiếp nguồn tải** nếu source được bảo vệ bằng single-flight, rate limiter hoặc requests bị từ chối.

## 18. Metrics cho source permits và load shedding

Một cache failure đúng cách có thể làm **actual DB QPS không tăng quá limit**, nhưng nhiều user requests bị từ chối vì source budget hết. Vì vậy không thể chỉ dựa vào DB QPS còn an toàn mà kết luận hệ thống ổn.

Cần đo:

- `source_fallback_demand_total`: số lần muốn load source.
- `source_fallback_permitted_total`: số lần nhận permit.
- `source_fallback_denied_total`: số lần bị từ chối.
- `source_fallback_wait_seconds`: thời gian chờ permit.
- `source_requests_inflight`: concurrency.
- `source_queue_depth`: hàng đợi.
- `source_pool_timeout_total`: timeout chờ connection.
- `user_response_rejected_total{cause="source_budget"}`: tác động người dùng.

### Ví dụ

```text
Redis outage:
  Source demand = 8,000/s
  Source allowed = 1,000/s
  Source denied  = 7,000/s
  DB QPS stable  = 1,000/s
  API 503 rate   = 7,000/s (nếu không có safe fallback)
```

Một dashboard chỉ nhìn DB QPS sẽ thấy “ổn”, nhưng user availability SLO đang bị phá. **Source protection và user experience phải được theo dõi cùng nhau**.

## 19. Cache stampede và các tín hiệu nhiều khóa hết hạn

Cache stampede với **một hot key**:

- Nhiều concurrent requests cùng MISS.
- Redis vẫn khỏe, trả nil.
- DB chịu nhiều loads cho cùng logical key.
- Per-key single-flight kém hoặc không hoạt động.

Cache avalanche với **nhiều keys**:

- Hàng loạt TTL expiry hoặc purge-all.
- Nhiều distinct keys bắt đầu MISS.
- Global source QPS tăng, một single-flight per-key không đủ.
- Có thể xuất hiện ngay sau deploy/restart/flush.

### Tín hiệu chẩn đoán

- Conditional L1/L2 MISS rate tăng.
- Source loads per unique key/time window tăng với hot-key (không đưa raw key vào Prometheus labels).
- Single-flight waiter count/collapsed loads.
- Cache fill latency và source budget denied.
- Redis evicted_keys delta hoặc key expiration rate.
- Outbox/purge operation volume.
- DB pool wait/slow query.
- API p99/5xx/429/503.

**Không page vì “nhiều expired keys”** nếu hệ thống vẫn trong SLO và capacity; nhưng nếu source headroom giảm nhanh và refill queue quá lớn, cần alert theo risk.

## 20. Redis health alert: khi nào là root-cause signal?

Các metric Redis có ích:

| Tín hiệu | Có thể cho biết | Không chứng minh |
| --- | --- | --- |
| Command timeout/connection error | Dependency unavailable/degraded | DB đã quá tải |
| Command p95/p99 | Redis chậm hơn baseline | User request nào bị ảnh hưởng |
| Used memory/maxmemory | Dung lượng gần trần | Tất cả evictions là lỗi |
| Evicted keys/s | Eviction do maxmemory policies | Hit ratio giảm có hại hay không |
| Keyspace hits/misses | Server-level cache effectiveness | Per-region conditional hit |
| Connected clients / blocked clients | Concurrency/resource pressure | Mọi client errors do Redis CPU |
| Network in/out | Traffic/egress cost | Latency hoặc freshness |
| Replication lag/failover | Khả năng đọc replica stale | Source revision của mọi key |
| Circuit breaker OPEN/HALF_OPEN | Client đang tự bảo vệ | Redis chắc chắn đang down |
| Redis cluster slot/redirect errors | Routing/topology issue | Cần flush cache |

### Alert grouping

Một Redis outage có thể kích hoạt 40 pod-specific errors, hàng trăm route alerts và một DB warning. Gộp theo failure domain, service và incident context để page đúng owner, sau đó route-level metrics hỗ trợ blast-radius analysis. Không im lặng toàn bộ user-impact SLO chỉ vì đã có một Redis root-cause alert.


## 21. Freshness SLI: theo dõi dữ liệu cũ bằng source revision

Cache còn TTL không nghĩa cached value đã đạt yêu cầu độ mới. Ví dụ:

```text
t0 DB COMMIT product revision 61.
t1 Redis/Caffeine còn product revision 60.
t2 CDN purge được accepted.
t3 CDN refill từ origin stale revision 60.
t4 Edge có HTTP Age=0 vì vừa cache lại bản 60.
```

Nếu chỉ nhìn Redis TTL hoặc CDN `Age`, hệ thống có thể xem bản cũ là mới. Cần đo **revision thực trả** so với minimum revision mà source/event contract đòi hỏi.

### Các chỉ số gợi ý

- `cache_response_revision_stale_total{region,sourceClass}`.
- `cache_stale_value_rejected_total{tier,region}`.
- `source_commit_to_visibility_seconds{region,probeGroup}`.
- `invalidation_event_lag_seconds{pipeline,region}`.
- `outbox_oldest_pending_age_seconds{pipeline}`.
- `policy_generation_mismatch_total{region}`.
- `cdn_response_revision_probe_mismatch_total{routeClass}`.

**Không xuất revision của mọi product làm metric label**; với nhiều IDs, cardinality tăng vô hạn. Dùng counter mismatch theo region, histogram lag với low-cardinality labels hoặc sampled probes có audit/trace IDs riêng.

## 22. Cách đo độ mới: sample probes và bounds

Một SLO minh họa:

> 99,9% catalog updates phải được nhìn thấy qua các read routes đại diện trong 30 giây sau DB commit.

Cần xác định:

1. **Start time:** DB commit time từ source of truth, không phải lúc invalidation worker bắt đầu.
2. **End time:** response revision mới thực được quan sát qua route/POP đã định.
3. **Sampling:** entity/region/tenant tier nào được probe.
4. **Coverage:** CDN POPs, origin, Redis L2, Caffeine L1 có cách đo riêng.
5. **Tính không xác định:** thiếu probe không được mặc nhiên coi là fresh.
6. **Data classification:** không probe private profile với account thật thiếu quyền.
7. **Clock:** khi dùng timestamps từ nhiều systems, có sync/uncertainty; version comparison vẫn phải có nguồn tin cậy.
8. **SLO calculation:** event volume làm mẫu số, không dùng request count nếu chính sách đo theo updates.

### Vì sao dùng cả synthetic và passive?

- Synthetic: biết expected revision; bắt lỗi cụ thể dù traffic thấp, nhưng chỉ phủ các mẫu đã chọn.
- Passive: đo quy mô real traffic, nhưng nhiều requests không có expected latest revision.
- Reconciliation batch: so sample cache values với DB source, tốn chi phí nhưng kiểm chéo được dữ liệu.

**Tuyên bố “mọi user đều nhận dữ liệu mới sau 30 giây” cần bằng chứng mạnh hơn một synthetic GET ở một POP.** Ghi rõ tập đại diện và giới hạn coverage.

## 23. Alert về permission/security correctness không chờ error budget

Một người dùng bị thu hồi quyền vẫn đọc được dữ liệu private sau thời điểm hợp đồng cấm là security correctness incident, dù tổng error rate chỉ 0,001%.

Ví dụ alert:

```text
Policy revocation event rev82 committed.
Synthetic revoked principal GET returned restricted field.
Alert class: security/correctness, severity critical.
```

Tín hiệu cần đo:

- `authz_revocation_visibility_lag_seconds`.
- `cache_private_projection_policy_mismatch_total`.
- `security_canary_unauthorized_field_visible_total`.
- `authz_dependency_unknown_total` và requests fail-closed.
- `sensitive_response_shared_cache_violation_total` nếu kiểm được.
- `cross_tenant_projection_guard_reject_total`.

**Cách kiểm phải không làm rò dữ liệu**: synthetic identities/datasets, controlled environments và limited production canaries theo chính sách bảo mật. Không ghi private response body vào Prometheus/logs.

### Severity

- Một vi phạm quyền được xác minh có thể page ngay, không cần multi-window burn rate.
- Nhiều false positives từ canary test lỗi cũng cần tách instrumentation/config.
- Authz outage không tự đồng nghĩa data leak; nếu hệ thống fail closed, người dùng có thể bị 503 nhưng confidentiality vẫn được giữ.

## 24. Alert về invalidation backlog: độ trễ nào nguy hiểm?

Ví dụ hệ thống dùng transactional outbox:

```text
DB commit rev71
Outbox row created
Consumer lag = 50s
Redis DEL/publish pending
CDN purge not sent
TTL s-maxage = 5m
```

Không phải mọi queue lag 50 giây cần page nếu nghiệp vụ cho phép stale 10 phút. Nhưng với quyền bị revoke yêu cầu hiệu lực tức thì, 50 giây lag có thể không chấp nhận.

### Phân theo data class

| Pipeline | Lateness policy | Alert |
| --- | --- | --- |
| Public product description | Có thể có max staleness dài | Warning khi lag làm risk vượt SLA |
| Display price | Ngắn hơn, phải phân biệt display vs checkout | Alert theo visible revision |
| Permission revocation | Strict hoặc rất ngắn | Security alert ngay khi violation |
| Static versioned asset pointer | Có deadline rollout | Pointer freshness alert |
| Search index generation | Có index-lag contract riêng | Warn nếu lag→stale user results |
| Cache cleanup cũ | Chủ yếu capacity/retention | Ticket theo memory/retention risk |

### Outbox oldest age vs queue depth

Một queue có 10.000 messages nhưng consumer xử lý nhanh trong 1 giây có thể khỏe. Một queue có 1 message bị kẹt 30 phút có thể vi phạm freshness. Đo cả **oldest pending age**, retry count, dead-letter messages, event types và end-to-end verification.

**Không lấy “event consumed” làm bằng chứng Redis/CDN đã invalidated toàn bộ.** Consumer có thể ack trước khi L1 pod nhận, hoặc CDN chỉ accepted job.

## 25. CDN alert phải tính đến edge và origin

Một CDN edge HIT ratio giảm từ 99% xuống 65% có thể là do:

- Publish assets có hash mới, cold edge là kỳ vọng.
- Traffic mix chuyển sang nhiều URLs chưa warm.
- Purge rộng ngoài kế hoạch.
- Edge TTL thay đổi.
- Custom cache key bị phân mảnh bởi query/cookie.
- Origin trả `no-store` đúng do security patch.
- CDN provider có routing/POP disruption.

### Alert theo tác động

Nếu CDN MISS spike mà origin QPS/CPU vẫn ổn, user latency đạt SLO thì đây có thể chỉ là warning. Nếu MISS spike làm origin/DB overload hoặc browser p99 tăng, cần incident alert.

Đo:

- Edge traffic, status 5xx, MISS/HIT/REVALIDATED/BYPASS, cache-key category.
- Origin fetch QPS và bytes.
- Real user latency hoặc synthetic edge probe latency.
- Purge rate/job completion và propagation lag.
- CDN stale response revision probes.
- Browser/client cache behavior khi deployment mới.
- Error caching 404/5xx; không để một lỗi tạm bị CDN giữ quá lâu.

**CDN HIT là cấp HTTP cache, không đo trực tiếp Redis L2 hoặc Caffeine L1**. Đừng ghép chúng thành một tỷ lệ mà không ghi rõ traffic path và double-counting.

## 26. Alert về TTL, eviction và dung lượng: đặt theo hậu quả

Caffeine/Redis eviction tăng có thể bình thường khi full cache với chính sách bảo toàn memory. Nhưng evictions trên hotset có thể kéo theo source load lớn.

Tín hiệu kết hợp:

- Caffeine eviction rate và estimatedSize/weight nếu dùng.
- Redis evicted_keys/s, used_memory/maxmemory, mem fragmentation, latency.
- Key expiry rate và TTL distribution nếu có instrumentation.
- Cache fill attempts và failure count.
- Conditional hit ratio và source fallback requests.
- DB CPU/query QPS/pool wait.
- API slow request/error rate.

### Ví dụ phân loại

| Tình huống | Hành động |
| --- | --- |
| Redis eviction tăng, DB/latency ổn | Dashboard, capacity review |
| Eviction tăng, source reads +80%, DB gần cap | Warning hoặc page khi imminent impact |
| Redis OOM rejects cache SET nhưng GET còn tốt | Write/degraded alert, xem memory và policy |
| Caffeine L1 chạm max size nhưng hit ổn | Không page chỉ vì đầy |
| Cache TTL hết đúng kế hoạch, DB trong budget | Không incident |
| Evictions làm authz state sai do cache chứa security markers | Security/correctness incident |

**Memory utilization là một nguyên nhân tiềm năng**, không phải SLI user-facing. Nên liên kết dung lượng với hit/cost/freshness và có kế hoạch headroom.

## 27. Cảnh báo cho circuit breaker khi Redis lỗi

Một breaker OPEN có thể là tín hiệu Redis degraded, nhưng không phải bằng chứng người dùng đang gặp lỗi.

Phân loại:

- `redis_read_circuit_state{state="open"}`: dependency đang bị fast-reject.
- `redis_read_circuit_rejected_total`: attempted calls bị từ chối.
- `redis_command_timeout_total`: underlying errors.
- `cache_source_fallback_total{reason="circuit_open"}`: hành vi fallback.
- `source_budget_denied_total`: requests không có permit.
- `app_user_request_outcomes_total`: user success/failure.
- `db_pool_wait_seconds`: source saturation.

### Ví dụ

Redis breaker OPEN 40 giây, nhưng Caffeine L1 hit cao và DB fallback có budget. API p99 vẫn 80 ms, 5xx không tăng. Nên hiển thị degraded warning cho owner, không nhất thiết page khách hàng ngay.

Nếu breaker OPEN và source fallback denied 3.000/s, API 503 tăng, đây là user-impact incident. Page dựa trên SLO + correlation, không chỉ trạng thái OPEN.

**Breakers bảo vệ dependency, không tự hạn chế DB fallback.** Alert phải theo dõi cả request bị chặn và nguồn được bảo vệ.

## 28. Cảnh báo Redis outage không tạo bão alert

Một Redis outage có thể gây:

```text
redis_timeout_alert on 20 pods
redis_breaker_open_alert on 20 pods
cache_hit_ratio_drop on 12 regions
db_qps_high
api_p99_high
api_5xx_high
source_budget_denied
```

Nếu tất cả thành page độc lập, on-call nhận hàng trăm notifications cho một incident.

### Thiết kế routing

- Page chính theo **user SLO** hoặc source overload.
- Đặt Redis outage như root-cause diagnostic alert hoặc page cho Redis owner khi failure domain rõ.
- Group alerts theo service/cluster/environment, gắn incident ID.
- Dùng dependency-aware inhibition: không page mỗi pod cache miss khi Redis cluster outage đã xác nhận.
- Tuy nhiên **không inhibit security/freshness violation hoặc user SLO** chỉ vì Redis outage cùng tồn tại.
- Suppression sau deploy/cold start phải có expiry và phạm vi rõ.
- Mỗi alert có một owner, severity, dashboard và runbook.

**Không cố “giảm nhiễu” bằng cách tắt toàn bộ alerts trong outage**; mục tiêu là một chuỗi thông báo dễ hành động, vẫn phản ánh phạm vi user impact.

## 29. Bảng severity theo khả năng hành động

| Mức | Khi nào | Đối tượng và phản ứng |
| --- | --- | --- |
| Critical security | Có bằng chứng serving unauthorized/stale critical data | Security/on-call, immediate containment |
| Page availability | Fast burn user SLO, đa số users/critical flow bị ảnh hưởng | On-call service owner |
| Page source exhaustion | DB pool/QPS/queue vượt critical budget, error/latency imminent | On-call app + DB |
| Warning | Outbox lag/fallback budget sử dụng cao kéo dài | Owner trong giờ trực hoặc giờ làm |
| Ticket | Hit ratio drift, cache cost, TTL tuning, key cardinality | Engineering/capacity planning |
| Dashboard only | Planned cold misses, ordinary evictions, release cache warm-up | Theo dõi xu hướng |

Severity phải dựa trên **user journey, business criticality và time to exhaustion**, không dựa vào một số magic threshold chung. Một outage ở checkout 1% users có thể nghiêm trọng hơn một catalog 2% slow hit tùy hợp đồng.

## 30. “Symptom first” nhưng có chỗ cho preventive alerts

Một nguồn DB có thể sắp cạn pool trước khi 5xx tăng. Nếu chỉ page sau khi user SLO đã hỏng thì phản ứng muộn.

Để page chủ động, phải có **tín hiệu dự báo có thể hành động**:

- Source QPS chạm 85–90% tested sustainable capacity trong thời gian đủ dài.
- Pool pending acquisition/queue wait tăng nhanh.
- Fallback demand rate vượt budget và tăng.
- Redis cache miss/error đứng ngay trước source.
- Không có rollout/maintenance được chấp thuận giải thích mức tăng.
- Runbook có hành động giảm tải an toàn: limit fallback, prewarm/batch, scale phù hợp, targeted fixes.

### Ví dụ composite condition

```text
source_read_qps > tested_headroom_threshold
AND
db_connection_pool_pending > 0
AND
source_queue_wait_p95 > warning_threshold
FOR sustained_window
```

Đây là công thức chính sách minh họa. Không dùng cố định 85% cho mọi DB; tested capacity, query cost và các workload nền cần được đo trước.

**Preventive alert hợp lý khi nó dự báo sát user impact và có hành động**, không khi chỉ một metric memory/CPU tăng vài phần trăm.


## 31. PromQL cho source reads, fallback và saturation

Giả sử ứng dụng tự instrument:

```text
cache_source_load_attempts_total{service,region,reason}
cache_source_load_outcomes_total{service,region,outcome}
source_fallback_budget_denied_total{service,region}
db_connection_pool_pending_connections{pool}
db_connection_pool_active_connections{pool}
```

Một số câu PromQL:

**Source load attempts/s theo nguyên nhân:**

```promql
sum by (reason) (
  rate(cache_source_load_attempts_total{service="catalog"}[5m])
)
```

**Số lượt không nhận source permit mỗi giây:**

```promql
sum(rate(source_fallback_budget_denied_total{
  service="catalog"
}[5m]))
```

**DB pool pending theo ứng dụng:**

```promql
sum(db_connection_pool_pending_connections{
  pool="catalog-read"
})
```

**Composite early warning minh họa:**

```promql
(
  sum(rate(cache_source_load_attempts_total{
    service="catalog"
  }[5m])) > 1500
)
and
(
  sum(db_connection_pool_pending_connections{
    pool="catalog-read"
  }) > 10
)
```

Các metric names là **tên ví dụ**, không bảo đảm tồn tại mặc định. `db_connection_pool_pending_connections` có thể phải mapping từ HikariCP/Micrometer exporter thực. Numbers 1.500 và 10 là placeholders, cần thay bằng tested capacity và số pods/pool đúng.

### Tránh sai về per-pod vs fleet

Nếu `source_load_attempts_total` có nhãn `pod` thì `sum(rate(...))` ra fleet total theo matching labels. Nếu pool pending hiển thị ở nhiều pods, phải xác định tổng hay maximum phản ánh nguy cơ thực tế. Không so QPS fleet với capacity của **một** pool.

## 32. PromQL về Redis transport errors, không trộn MISS

Giả định application phát counter:

```text
cache_lookup_total{
  service="catalog",
  tier="redis_l2",
  outcome="hit|miss|timeout|connection_error|stale_rejected"
}
```

**Tỷ lệ lỗi transport trong những Redis lookups được thử:**

```promql
sum(rate(cache_lookup_total{
  service="catalog", tier="redis_l2",
  outcome=~"timeout|connection_error"
}[5m]))
/
sum(rate(cache_lookup_total{
  service="catalog", tier="redis_l2",
  outcome=~"hit|miss|timeout|connection_error|stale_rejected"
}[5m]))
```

Nếu cache port cũng trả `negative_hit`/`deserialize_error` hoặc các outcomes khác, hãy cập nhật tập mẫu số cho đúng quy ước, **không tự loại những calls lỗi khỏi denominator**.

**Requests bị breaker ngăn** không thực sự gửi Redis command, nên phải có metric riêng:

```promql
sum(rate(cache_circuit_blocked_total{
  dependency="redis_l2"
}[5m]))
```

Không đếm circuit blocked như một Redis network timeout. Có thể cần alert đồng thời trên blocked rate và user bad requests/source denied để hiểu tác động.

### Tên và thời điểm ghi counter

Increment lookup counter **một lần khi logical operation kết thúc**. Nếu Redis client retry 3 attempts, có thể thêm `redis_attempts_total` riêng, nhưng không nhân logical lookup count lên 3 rồi làm conditional hit ratio sai.

## 33. PromQL kiểm tra dữ liệu telemetry bị mất

Một hệ thống Prometheus đang mất scrape hoặc service không xuất metrics có thể khiến alert từ `sum(rate(...))` biến mất, chứ không chuyển đỏ.

Có thể thêm cảnh báo riêng:

```promql
up{job="catalog-api"} == 0
```

hoặc:

```promql
absent_over_time(app_user_request_outcomes_total{
  service="catalog"
}[10m])
```

**Caveats:**

- `up==0` chỉ thấy scrape target còn tồn tại trong service discovery nhưng scrape thất bại; nếu target biến mất khỏi discovery, metric cũng có thể biến mất.
- `absent_over_time` kiểm không có sample trong tập time series được chọn, nhưng nếu một số pods còn metric và một số pods mất, nó không phát hiện từng pod mất.
- Endpoint không có traffic có thể không tạo một số label combinations; cần heartbeat/counter initialization hoặc kiểm discovery khác.
- Logging pipeline lag có thể làm event-based freshness SLI báo sai nếu hệ thống nguồn số liệu hỏng.
- Các timestamps giữa exporter/server phải được xử lý đúng.

**Không dùng “không có datapoint” làm bằng chứng 0 errors.** Một monitoring-data-quality alert cần owner và mức độ riêng, không auto-inhibit mọi user SLO nếu monitoring một phần bị lỗi.

## 34. Thêm điều kiện tối thiểu về lưu lượng

Một burn-rate ratio trên vài requests có thể báo động nhiễu.

Giả sử service có 4 requests trong 5 phút và 1 request lỗi:

\[
\text{bad ratio}=25\%
\]

Về toán học burn rate rất cao với SLO 99,9%, nhưng 4 samples không cho biết phạm vi tác động diện rộng. Có thể:

- Yêu cầu ít nhất N requests trong window để dùng rate-based page, tùy SLO/business criticality.
- Có exception alert cho critical flow: một probe xác thực cho checkout/payment/permission.
- Dùng windows dài hơn khi traffic thấp.
- Dùng absolute error counts hoặc failed user journeys, tránh ratio quá nhiễu.
- Không bỏ qua failure của high-value low-volume endpoint chỉ vì sample count ít.

### PromQL threshold lưu lượng minh họa

```promql
(
  catalog:bad_ratio:rate5m > 0.0144
)
and
(
  sum(increase(app_user_request_outcomes_total{
    service="catalog", outcome=~"good|bad"
  }[5m])) >= 200
)
```

Đây là một rule hỗ trợ, không thay burn multi-window và **không** là lựa chọn tốt cho mọi route. Trong production cần dùng cả long window và short window, xác định request volume gate ở cấp SLO đúng.

## 35. Baseline, seasonality và traffic mix

Hit ratio có thể giảm bình thường khi:

- Giờ làm việc tăng truy cập users mới.
- Campaign tạo nhiều search queries long-tail.
- Một product category mới vừa được ra mắt.
- Cache namespace đổi version sau deployment.
- Autoscaling thêm pods làm L1 warm set bị phân tán.
- TTL thay đổi để đáp ứng privacy/freshness.
- CDN POP mới nhận traffic.
- Một số tenants đang chạy data migration.

Nên hiển thị:

- Eligible lookups theo region và cache tier.
- HIT/MISS theo traffic volume, không chỉ percentages.
- Source reads per request/tenant tier.
- L1 cold-start/restart count.
- Cache config/version marker theo deployment.
- Chỉ số user-impact và nguồn saturation song song.

### Dynamic baseline có thể hữu ích, nhưng cần giới hạn

Anomaly detection dựa trên lịch sử có thể báo biến động bất thường, nhưng không thay absolute capacity/SLO constraints. Nếu traffic tăng theo mùa làm DB QPS vượt tested limit, không được coi là bình thường chỉ vì “cùng giờ mỗi thứ Hai”.

**Không page một anomaly thiếu hành động**, và không dùng baseline quá mới để biến trạng thái degraded kéo dài thành “normal” mới.

## 36. Deployment, maintenance và suppression có thời hạn

Sau deploy đổi cache schema, cold hit ratio trong vài phút có thể được chấp nhận nếu source budget có headroom. Nếu cứ page MISS spike, on-call sẽ mất tin tưởng.

Một chiến lược:

1. Ghi deployment/change markers trên dashboards/traces.
2. Có expected cold-start window theo cache region.
3. Cho phép giảm severity của **cache efficiency warnings** trong window.
4. **Không tắt user SLO, source overload hoặc privacy alarms** vì đang deploy.
5. Suppression có owner, expiry và ticket.
6. Nếu p99/DB QPS vượt budget, tự kết thúc assumption “expected warm-up”.
7. Nếu deployment làm HIT giảm dài hơn dự kiến, chuyển sang investigation.

Đặt `deploy_id` thành label của mọi metric có thể tăng cardinality/làm time series churn. Dùng deployment annotations hoặc metadata quản trị thay vì gắn từng build hash vào hot-path time series nếu không cần.

## 37. Tính độ trễ tổng và conditional tail latency

Một request origin có thể đi qua:

```text
Authentication/authorization:  5ms
Caffeine L1 lookup:            1ms
Redis L2 GET (if L1 MISS):     8ms
DB source (if L2 MISS):       80ms
Serialize/HTTP:                4ms
```

Đây là các thời gian giả định; tổng theo path:

- L1 valid hit: 5 + 1 + 4 = 10 ms.
- L1 miss, L2 hit: 5 + 1 + 8 + 4 = 18 ms.
- L1 miss, L2 miss, DB load: 5 + 1 + 8 + 80 + 4 = 98 ms.

Nếu Redis timeout tăng tới 150 ms trước khi fallback DB, source path có thể thành khoảng 240 ms; request deadline 200 ms sẽ không còn đủ thời gian để trả đúng.

Cần theo dõi histogram **per dependency/path class**:

- L1 hit end-to-end.
- L2 hit end-to-end.
- Double miss DB fallback.
- Redis error fallback.
- Circuit OPEN fallback.
- Cache bypass user path.

**Đừng cộng p99 của các thành phần rồi khẳng định đó là p99 end-to-end**; percentiles không cộng tuyến tính khi phân bố và tương quan khác nhau. Dùng tracing/histograms của request end-to-end và waterfall để chẩn đoán.

## 38. Tracing: nối triệu chứng với cache path thực

Một distributed trace minh họa:

```text
HTTP GET /catalog/{id}        245ms
  authentication               6ms
  cache.l1.lookup              1ms MISS
  cache.l2.redis.get         120ms TIMEOUT
  source.budget.acquire       10ms
  db.product.read             90ms
  cache.write.redis            5ms ERROR
  serialize                   13ms
```

Traces có ích để hiểu **request path**, trong khi metrics dùng để định lượng toàn bộ fleet.

### Span attributes an toàn

- cache.tier: caffeine/redis/cdn.
- cache.region: known enum.
- cache.outcome: hit/miss/timeout/stale_rejected.
- dependency: redis-catalog/read-db.
- fallback.reason: redis_error.
- source.revision_valid: true/false.
- source.budget.permitted: true/false.
- application route template.

Không ghi raw cache key, email/user ID, token hoặc cached value trong span. Với tenant-scoped traces, dùng pseudonymous reference chỉ khi policy cho phép.

### Sampling

Nếu chỉ sample 0,1% requests, các lỗi ít gặp có thể không được lấy mẫu. Kết hợp counters/histograms unsampled với tail-based sampling có điều kiện (error/slow) khi hệ thống hỗ trợ và lưu ý chi phí. **Không lấy vài trace thành histogram đại diện cho toàn fleet**.

## 39. Recording rules và nguyên tắc chất lượng metric

Recording rules giúp tính một lần và dùng lại trong dashboard/alerts. Nhưng cần:

1. Đặt tên thể hiện scope, đơn vị và window.
2. Tách requests eligible, bypass, attempted Redis, source fallback.
3. Không trộn counters với gauges.
4. Dùng `rate`/`increase` trên counters; không lấy derivative vô nghĩa trên số current entries.
5. Counter reset do restart phải được xử lý; Prometheus `rate` hỗ trợ counter resets theo semantics.
6. Không dùng `avg(p99 per pod)` để xây fleet p99.
7. Xác định cardinality và label normalization.
8. Alert trên customer-facing SLO cần source telemetry đầy đủ.
9. Test rules với dữ liệu synthetic trước production.
10. Có ownership/versioning/review cho alert policy.

### PromQL histogram không có series

Nếu ứng dụng chưa bật histogram buckets, query `http_server_requests_seconds_bucket` có thể trả empty vector; không được tuyên bố p99=0. Hãy kiểm actual exporter metrics, histogram settings/OTel metric temporality và tên nhãn trước khi sử dụng PromQL mẫu.

## 40. Alert dedup, inhibit và escalation

Một mô hình thông báo tốt:

```text
Page: Catalog availability SLO burn
  context:
    - Redis L2 timeout ↑
    - L1 HIT stable
    - DB fallback denied ↑
    - DB pool wait ↑
  linked runbook: cache-source-overload
```

Thay vì bốn page độc lập, grouping theo service/environment/incident có thể gửi một page chính có các correlation signals. Redis team có thể nhận diagnostic alert theo dependency.

### Các ràng buộc

- Inhibit Redis per-pod alerts khi Redis cluster outage đã được xác nhận.
- Không inhibit user SLO trong khi symptom đang nghiêm trọng.
- Không inhibit permission/security correctness.
- Nếu không biết root cause, group theo service và owner hơn là tự động gán lỗi Redis.
- Acknowledgement phải có thời hạn và escalation nếu SLO vẫn xấu.
- Silences cho planned maintenance phải có expiry và scope.
- Cảnh báo source capacity có thể page ngay cả khi API chưa xấu nếu chỉ còn ít thời gian trước saturation.

**Một cảnh báo cần dẫn đến hành động**, gồm người nhận, ngưỡng, thời gian, bằng chứng, dashboard, runbook và điều kiện phục hồi.


## 41. Case study A: Redis outage, DB vẫn “xanh” nhưng API đang lỗi

Giả sử ứng dụng có:

- 25.000 catalog GET/s.
- L1 hit 80%.
- Redis L2 hit 95% trên L1 misses khi khỏe.
- DB còn budget 1.200 source reads/s cho catalog.
- Redis lỗi network trong 2 phút.
- Source limiter giới hạn 1.200/s.
- Không có stale fallback cho endpoint đang xét.

**Trước outage:**

\[
Q_{\mathrm{L2}}=25.000(1-0{,}80)=5.000/s
\]

\[
Q_{\mathrm{DB}}=5.000(1-0{,}95)=250/s
\]

**Sau Redis outage:**

\[
Q_{\mathrm{DB,demand}}=5.000/s
\]

Nhưng limiter chỉ cho 1.200/s. Khoảng 3.800/s requests muốn đọc nguồn nhưng không được cấp permit. Tùy chính sách, chúng có thể trả 503, đợi trong queue hữu hạn hoặc đi safe-fallback.

### Những alert nào cần thiết?

**Page:** user request bad ratio/latency burn; source fallback denied tăng. **Warning/diagnostic:** Redis timeout, breaker OPEN, L2 available ratio giảm. **Source overload:** DB pool wait/CPU/QPS gần limit.

Nếu chỉ có cảnh báo `DB QPS > 2.000`, incident này có thể không phát hiện vì DB đã được rate-limit và giữ ở 1.200/s. Nếu chỉ có `Redis down`, khó biết mức ảnh hưởng người dùng.

### Triage

1. Xác nhận API 5xx/latency và routes bị ảnh hưởng.
2. Xem Redis client errors, breaker states và L1 hits.
3. Đối chiếu desired fallback vs permitted vs denied.
4. Không bỏ source limiter để “hết 503”: DB có thể sập.
5. Kiểm tra Redis network/topology; khi phục hồi, tiếp tục kiểm cold-cache refill.
6. Giữ source budget cho tới khi L2 hit ratio, DB QPS và p99 ổn định.

## 42. Case study B: Redis khỏe nhưng TTL avalanche làm DB quá tải

Giả sử:

- 40.000 requests/s.
- L1 hit giảm do 20 pods vừa restart.
- Redis có hàng chục nghìn keys cùng expired.
- Redis GET trả MISS hợp lệ, timeout gần 0.
- Nhiều source loaders cùng fetch dữ liệu.
- API p99 tăng gấp 6, DB pool wait vượt deadline.

**Redis health metrics có thể hoàn toàn xanh.** Cảnh báo dựa trên Redis timeout sẽ không phát hiện nguyên nhân này.

Tín hiệu cần kết hợp:

- L1 valid hit ratio giảm cùng pod restart markers.
- L2 MISS ratio tăng, GET latency vẫn thấp.
- Source load attempts/rejected/queue tăng.
- DB connections/pool pending và slow query tăng.
- User latency/error burn.
- Single-flight collapsed-load ratio giảm hoặc high duplicate loader count.

### Hành động

1. Kiểm soát DB fallback/global source QPS trước.
2. Xác định có planned deploy/restart hay TTL synchronized.
3. Giới hạn refill concurrency; dùng per-key coalescing.
4. Prewarm hot keys trong budget, không làm nóng toàn bộ working set.
5. Kiểm cache TTL jitter/expiry distribution cho các releases sau.
6. Không OPEN Redis breaker chỉ vì GET MISS nhiều.
7. Không chạy `FLUSHALL` để “làm lại cache” khi đã cold.

**Cảnh báo tốt** sẽ có triệu chứng “source saturation + user latency” và chẩn đoán “miss surge after restart”, không đổ lỗi Redis network.

## 43. Case study C: cache hit cao nhưng dữ liệu sai phiên bản

Một public product detail được cập nhật:

```text
t0 DB COMMIT revision 91.
t1 Redis L2 revision 90.
t2 CDN purge được accepted.
t3 CDN MISS, origin lấy rev90 từ Caffeine.
t4 CDN lưu rev90 với new TTL.
t5 Redis rev91, nhưng CDN vẫn còn rev90 fresh.
```

Dashboard:

```text
CDN HIT 99%
Redis HIT 98%
API p99 30ms
DB QPS thấp
```

Tất cả trông rất tốt về mặt performance. Nhưng **freshness SLO** có thể đã vi phạm.

### Tín hiệu phải có

- Source commit revision/event timestamp.
- Origin read revision, request route/version.
- Caffeine/Redis stale rejected counters.
- CDN edge response revision probes.
- Outbox/invalidation/purge propagation state.
- “Commit → visible” latency theo data class.

### Hành động

1. Đừng xóa toàn cache trước khi biết origin đã có revision mới.
2. Kiểm old loader/Caffeine L1/invalidation event ordering.
3. Sửa source readiness/revision guard.
4. Targeted purge CDN sau origin ready.
5. Probe lại end-to-end revision và audit kết quả.

**Hiệu năng cao không chứng minh correctness.** Cảnh báo về source revision là kênh phát hiện không thay được bằng hit rate.

## 44. Case study D: user permission vừa bị thu hồi

Một nhân viên u20 mất quyền xem hồ sơ u17 ở t=0, nhưng Caffeine L1 vẫn lưu projected private view, Redis có cached positive ALLOW.

Nếu permission revocation contract yêu cầu request mới sau commit phải bị chặn, một request u20 ở t=1 nhận private fields là sự cố bảo mật **dù chỉ có một request**.

Các metrics:

- `authz_revocation_visibility_lag_seconds`.
- `policy_generation_mismatch_total`.
- `cache_private_projection_used_after_revoke_total` nếu code có guard xác định được.
- Synthetic revoked-user canary pass/fail.
- Authz dependency UNKNOWN/fail-closed outcomes.
- HTTP response shared caching violations.

### Tại sao không dùng error-budget burn?

Đa số API calls vẫn 200, API p99 tốt và hit ratio cao. Một leak có thể không tạo 5xx hoặc slow requests. Phải có một correctness/security monitor độc lập với availability.

### Hành động

- Chặn route/cache path làm lộ dữ liệu, fail closed nếu cần.
- Xác minh current authorization trước mọi cache hit.
- Invalidated scoped entries/epoch, kiểm multi-pod propagation.
- Đánh giá CDN/browser copies nếu trước đó public/shared-cache nhầm.
- Kích hoạt incident handling và audit theo chính sách.

**Không log private field payload trong metric hoặc alert body** để “chứng minh lỗi”; dùng controlled test identifiers và secure evidence workflow.

## 45. Case study E: CDN HIT giảm sau phát hành assets versioned

Một frontend deploy tạo 1.500 assets có content hash mới:

```text
Old: /assets/app.a1c2.js
New: /assets/app.f9e8.js
```

CDN edge hit ratio giảm từ 98% xuống 75% trong 5 phút do URLs mới chưa từng được yêu cầu. Nhưng:

- CDN/Browser latency vẫn đạt mục tiêu.
- Origin file storage chịu được bandwidth.
- API DB QPS không đổi.
- JS errors/404 không tăng.
- Edge HIT phục hồi sau warm-up.

Đây thường là **expected cold cache**, không cần page chỉ vì edge hit ratio.

### Cần page khi nào?

- New asset 404/5xx tăng, người dùng không tải được ứng dụng.
- HTML/manifest trỏ vào chunk chưa được upload.
- Origin egress/latency chạm giới hạn và page load failures tăng.
- CDN cache poisoning/key issue khiến nội dung lẫn tenant/locale.
- Pointer HTML/versioned release không phản ánh phiên bản có hiệu lực theo SLO.

**Deploy marker hỗ trợ giải thích, không thay SLI.** Nếu JS lỗi diện rộng, “đang deploy” không phải lý do silence user-impact alert.


## 46. Đo chi phí hiệu năng và nguồn tải theo request

Một tối ưu cache có thể giảm DB reads nhưng tăng Redis CPU/network, hoặc tăng L1 heap/GC.

Các câu hỏi:

- Mỗi user request tạo trung bình bao nhiêu Redis commands?
- Mỗi source miss tạo bao nhiêu DB queries?
- Kích thước response/cache payload và bytes/s?
- L1 heap occupancy/GC pause có tăng?
- Redis memory usage, evictions và network egress?
- L2 hit ratio có giảm sau khi bật per-tenant key scoping đúng bảo mật?
- Cache fill có gây write amplification?
- Invalidation event frequency ảnh hưởng hotset thế nào?
- Một lần purge trung bình tạo bao nhiêu extra source reads?
- Truyền một object lớn hay nhiều GET nhỏ có trade-off độ trễ khác nhau không?

### Ví dụ read amplification

Nếu một API GET catalog request nạp 10 product summaries bằng 10 Redis GET tuần tự, request latency có thể tăng dù Redis hit ratio 95%. Cần measure command count/request, batching/pipelining behavior, network RTT, decode size và p99.

**Các metric hiệu quả phục vụ capacity planning và tối ưu**, thường không phải page trừ khi kéo theo user latency hoặc source saturation.

## 47. Một dashboard on-call nên trả lời theo thứ tự nào?

Thiết kế dashboard cấp một:

1. **User impact:** successful/failed requests, p95/p99/slow ratio, critical paths.
2. **Correctness:** revision mismatch, authz errors, stale-served, negative 404 mismatches.
3. **Source safety:** DB QPS vs safe budget, pool pending, query latency, denied fallback.
4. **Dependency health:** Redis timeouts/p99, breaker states, Caffeine hit/miss/eviction.
5. **Change context:** deployments, invalidation jobs, CDC/outbox lag, CDN purge, TTL changes.

Dashboard drill-down:

- Per-route/region traffic mix.
- L1/L2 conditional hit ratios.
- Source reads by fallback reason.
- Redis/DB diagnostics qua logs/tracing có quyền truy cập, không Prometheus labels raw.
- CDN POP status/egress/cache-key variants.
- Deployment/config timeline và recent incident notes.

### Câu hỏi quan trọng

- Người dùng/flow nào chịu ảnh hưởng ở mức cohort/route?
- Tác động bắt đầu khi nào?
- DB quá tải hay được bảo vệ nhưng API bị reject?
- Redis lỗi thật hay chỉ MISS nhiều?
- Có dữ liệu sai/cũ được phục vụ không?
- Thay đổi nào vừa diễn ra?
- Runbook và biện pháp giảm tải nào an toàn nhất?

Một dashboard có 100 biểu đồ không theo thứ tự câu hỏi có thể ít hữu ích hơn 10 biểu đồ có ngưỡng và trách nhiệm rõ.

## 48. Runbook A: alert API SLO burn và DB source load tăng

**Triage đầu tiên:**

1. Xác nhận alert còn active, bad ratio, latency và critical routes.
2. So service throughput với baseline; traffic tăng hay efficiency giảm?
3. Kiểm Caffeine L1 HIT, Redis L2 conditional HIT, bypass/error.
4. So desired source fallback với actual source loads và denied budget.
5. Kiểm DB pool pending, CPU/IO, slow queries, replication lag.
6. Kiểm gần đây có deploy, purge, TTL, cache schema, Redis failover không.
7. Xem liệu có permission/freshness violation cùng lúc.

**Giảm tác động:**

- Redis unavailable: breaker, source budget, sửa network/topology; tránh retry storm.
- Cache cold: prewarm hot keys có giới hạn, TTL jitter và single-flight.
- Hot key: per-key coalescing, source query optimization.
- Purge diện rộng: dừng batch mới, giới hạn refill, không purge-all tiếp.
- DB pool chật vì query: giảm source workload, tối ưu query, không chỉ tăng timeout.
- Security/freshness: fail closed/version guard; không dùng stale private để cứu latency.

**Xác minh kết thúc:** API SLO hồi phục, source còn headroom, value/revision đúng, alerts giảm có nguyên nhân. Không đóng incident chỉ vì Redis GET đã success.

## 49. Runbook B: alert freshness hoặc invalidation lag

1. Xác nhận committed source revision/policy generation và deadline.
2. Tìm event ID, outbox/stream, oldest age/retry.
3. Kiểm Redis/Caffeine generation/contents trong scope được phép.
4. Kiểm origin direct read (bypass CDN) trả revision mới chưa.
5. Kiểm CDN purge job accepted/completed và affected variants.
6. Nếu origin còn cũ, sửa invalidation/read guard trước khi purge CDN.
7. Nếu origin đã mới, targeted purge/revalidation đúng URL/tag.
8. Với private data, kiểm authz guard và no-store/shared-cache policy.
9. Re-probe routes/POPs đại diện, ghi rõ giới hạn coverage.
10. Đóng event khi visibility criteria đạt hoặc giữ PARTIAL nếu cần tiếp tục giám sát.

**Không suy “Redis TTL còn 30 giây” nghĩa freshness an toàn 30 giây** nếu DB đã commit thay đổi mà security policy yêu cầu phản ánh ngay.

## 50. Runbook C: alert quá nhạy hoặc dữ liệu giám sát bị thiếu

Alert spam cũng là một vận hành sự cố, nhưng không được chữa bằng cách tắt tín hiệu quan trọng.

1. Xác định alert expression, label cardinality, window và threshold.
2. Kiểm request sample count, denominator, missing metrics và scrape gaps.
3. Kiểm có cold-start/deploy/campaign làm đổi traffic mix không.
4. So user SLO/source safety/correctness cùng window.
5. Nếu false positive: sửa classification/threshold/minimum volume, không silence vô hạn.
6. Nếu alert biến mất khi exporter down: bổ sung telemetry absence alert.
7. Kiểm Alertmanager grouping/inhibition có đang che security SLO không.
8. Kiểm recording rules đã dùng cùng labels/traffic scope chưa.
9. Kiểm runbook URL, team owner và escalation.
10. Test rule thay đổi với synthetic time series trước rollout canary.

**Cảnh báo tốt cần vừa đủ nhạy để bắt incident, vừa đủ rõ để on-call hành động.** Đo false pages, missed incidents và mean time to detect/resolve.


## 51. Spring Boot/Micrometer: instrument ở đúng boundary

Trong một cache-aside service, instrumentation cần phân biệt:

- Caller **đã được phép** dùng cache region đó chưa.
- L1 hit/miss và Redis L2 hit/miss/error.
- Source fallback đã **được thử** hay bị từ chối bởi budget.
- Response cuối trả success, timeout, stale-allowed hay lỗi.
- Cached value bị từ chối vì revision/permission không hợp lệ.

Ví dụ Java với Micrometer:

```java
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.stereotype.Component;

@Component
public final class CacheOutcomeMetrics {
    private final MeterRegistry registry;

    public CacheOutcomeMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    public void recordLookup(String tier, String region, String outcome) {
        // tier/region/outcome phải là enum hoặc allowlisted values.
        registry.counter(
            "cache.lookup.events",
            "service", "catalog",
            "tier", tier,
            "region", region,
            "outcome", outcome
        ).increment();
    }

    public void recordSourceBudgetDenied(String region) {
        registry.counter(
            "source.fallback.budget.denied",
            "service", "catalog",
            "region", region
        ).increment();
    }
}
```

Đây là **ví dụ instrumentation**, không bao gồm request authorization, caching coordinator hoặc safe-value validation. Dấu chấm và tên counter có thể được Prometheus meter registry chuẩn hóa thành tên khác, thông thường counter có suffix `_total`; hãy kiểm endpoint metrics thực tế, không copy PromQL mà chưa so tên series.

### Quy ước và rủi ro

- `region` là enum cấu hình, không phải raw cache key.
- `outcome` là tập hữu hạn, không chứa exception message.
- `tier` là `caffeine_l1`/`redis_l2` hoặc enum tương đương.
- Không tạo timer/meter mới với nhãn unique product/user mỗi request.
- Đếm logical lookup một lần; retry attempts có metric riêng.
- Không ghi record “HIT” trước khi validate source revision nếu định nghĩa hit là **value được dùng**.
- Không double-count một request trong nhiều outcomes cùng counter trừ khi contract rõ.

## 52. Kiểm thử alert rules bằng chuỗi dữ liệu giả lập

Một rule PromQL nhìn hợp lý chưa chắc hoạt động đúng với:

- Request counters reset khi pod restart.
- Một route không có traffic.
- Một service mất scrape 3 phút.
- Alert có nhiều pods nhưng label group sai.
- Good requests mất metric, bad requests vẫn còn.
- Latency histogram không có bucket phù hợp.
- Denominator thay đổi do CDN bypass.
- Burn-rate multi-window bị ngược logic AND/OR.
- Alert luôn ở trạng thái pending vì cửa sổ quá dài hoặc `for` quá dài.

### Bộ dữ liệu cần mô phỏng

| Bài test | Dữ liệu giả định | Kỳ vọng |
| --- | --- | --- |
| Healthy steady | 100.000 good, 20 bad/5m | Không page SLO 99,9% |
| Sustained high error | Bad ratio 2%/1h và 5m | Fast-burn page |
| Recovered spike | 1h còn error cao, 5m đã sạch | Fast-burn hết active |
| Short transient | Error tăng 1 phút rồi hết | Không false page nếu multi-window/for yêu cầu |
| No traffic | Denominator không có | Không báo healthy 0/0; telemetry/low-volume policy |
| Scrape down | `up=0`/series absent | Data-quality alert |
| Redis MISS 100% | 0 timeouts nhưng nhiều misses | Không trip Redis transport alarm |
| Source limiter active | DB QPS thấp, denied cao | Page user SLO/source denial theo policy |
| Permission violation | Một synthetic revoked viewer nhận private | Security alert ngay |
| Planned deploy | L1 hit sụt, source vẫn khỏe | Không page do hit ratio |

Một số hệ thống dùng `promtool test rules` để kiểm recording/alert rules với input time series. Hãy định nghĩa expected firing/resolution time và labels trong test fixture, rồi chạy bằng pipeline của **đúng project**, không dựa vào ví dụ lý thuyết.

**Một rule được review bằng mắt chưa đủ**: kiểm hành vi trên request rates thực tế, counter reset và missing data trước rollout.

## 53. Chaos/load testing: mô phỏng sự cố cache an toàn

Một bài diễn tập có thể gồm các phases:

```text
Phase 0: Baseline traffic với cache warm.
Phase 1: Inject Redis GET delay/timeouts có kiểm soát.
Phase 2: Breaker OPEN, source fallback chịu limit.
Phase 3: Redis phục hồi nhưng cache cold.
Phase 4: Refill theo budget và source QPS ổn định.
Phase 5: Kiểm user SLO và data revision.
```

### Assertions

- Redis timeout và breaker được phát hiện như dependency event.
- Fast-burn user alert fire khi user-facing requests xấu đủ threshold.
- Source QPS không vượt safe capacity khi rate limiter hoạt động.
- Denied fallback counter tăng khi requests bị load-shed.
- L1 valid hits vẫn phục vụ khi Redis unavailable.
- No stale permission/private data được trả.
- Redis GET MISS không bị tính thành transport failure.
- Half-open recovery không làm DB cold-refill avalanche.
- Invalidation backlog không bị đánh dấu completed sai.
- Sau phục hồi, hit rates và user latency có xu hướng về baseline.

### An toàn triển khai test

Không chạy `FLUSHALL` hoặc tắt Redis production để “thử cảnh báo”. Dùng staging, isolated cache namespaces hoặc controlled canary với scope/rate guard, rollback và on-call notification. Test không được chạm dữ liệu nhạy cảm hay credentials production.

**Thử nghiệm phải kiểm cả actionability:** alert vào đúng receiver, có summary/labels/runbook, không tạo 100 duplicate pages.

## 54. Game day: sự cố chỉ xuất hiện ở một nhóm tenant hoặc route

Giả sử có 20 tenants nhưng chỉ tenant t42 có search queries phức tạp; các tenants còn lại cache hit tốt. Nếu gộp global p99 và error rate, t42 có thể bị che bởi traffic lớn của các tenants khác.

Cách tiếp cận:

- Có SLI theo **business route class** và tenant tier/cohort cardinality thấp.
- Không đưa mọi raw tenant ID vào metrics nếu gây cardinality/security problem.
- Dùng service-level critical user journeys hoặc scoped synthetic probes cho tenant classes.
- Tracing/logs đã được kiểm quyền có thể điều tra một tenant cụ thể bằng correlation IDs.
- Khi cần per-tenant SLO cho khách hàng doanh nghiệp, thiết kế special-purpose telemetry với cardinality/retention budget rõ.
- Không suy global hit ratio cao = mọi nhóm đều khỏe.
- Khi group nhỏ traffic thấp, áp low-volume policy phù hợp.

### Phân loại cardinality

| Label | Phù hợp? | Ghi chú |
| --- | --- | --- |
| `service=catalog` | Thường có | Tập hữu hạn |
| `route=GET /catalog/{id}` | Có | Route template |
| `cache_region=productSummary` | Có nếu registry giới hạn | Không raw key |
| `tier=redis_l2` | Có | Hữu hạn |
| `outcome=timeout` | Có | Enum |
| `tenant_tier=enterprise` | Có nếu classification được duyệt | Không chứa tenant ID |
| `tenant_id=UUID` mỗi request | Thường không nên | High-cardinality/privacy |
| `product_id=p17` | Không | Hàng triệu IDs |
| `cache_key=<raw>` | Không | PII, secrets, cardinality |
| `trace_id=<unique>` | Không làm metric label | Dùng exemplars/traces nếu hỗ trợ |

**Phân tổ SLO phải có tính đại diện và tuân data-handling policy**, không đưa thông tin cá nhân vào telemetry vì muốn debug nhanh.

## 55. Capacity planning: cảnh báo trước khi nguồn cạn

Một forecast có thể dùng:

- Traffic growth ước lượng.
- Conditional L1/L2 hit ratios theo workload.
- Source query cost distribution.
- Current DB headroom và max sustainable QPS đã test.
- Redis memory/eviction trend.
- Cache TTL/invalidations dự kiến theo release calendar.
- Nhu cầu trong failure mode, không chỉ steady-state.

### Mô hình kịch bản

Giả sử:

- User requests 24.000/s.
- L1 valid hit 75%.
- L2 conditional valid hit 80%.
- DB capacity cho luồng này 1.400 source loads/s.
- Redis L2 outage hoàn toàn.
- L1 warmset giảm từ 75% xuống 50% khi autoscaling/restart.

Lúc khỏe:

\[
Q_{\mathrm{source}}=24.000(1-0{,}75)(1-0{,}80)=1.200/s
\]

Còn headroom 200/s. Redis down nhưng L1 hit vẫn 75%:

\[
Q_{\mathrm{source,demand}}=24.000(1-0{,}75)=6.000/s
\]

Nếu L1 đồng thời chỉ hit 50%:

\[
Q_{\mathrm{source,demand}}=24.000(1-0{,}50)=12.000/s
\]

**Capacity chỉ đủ steady-state không phải resilience capacity.** Cảnh báo cần nêu rõ khả năng chịu nguồn ở cả normal, degraded và cold-start scenarios. Tổ chức có thể chọn load shedding/safe stale thay vì cấp DB capacity đáp ứng toàn bộ 12.000/s; quan trọng là hành vi người dùng được đo và quyết định trước.


## 56. Bài thực hành tổng hợp: thiết kế cảnh báo cho Caffeine + Redis + DB

Một nền tảng thương mại điện tử dùng Spring Boot, Caffeine L1, Redis L2, DB source và CDN. Các thông số được **giả định**:

- Tổng 30.000 eligible catalog requests/s đi vào Spring Boot origin.
- L1 valid hit ratio 80% ở điều kiện thường.
- Redis L2 conditional valid hit ratio 90% trên những L1 misses.
- DB baseline khác là 500 queries/s.
- DB safe total workload capacity là 1.800 queries/s trong scenario này.
- Redis GET timeout 150 ms khi network partition.
- Source fallback budget 1.200 reads/s ngoài baseline.
- API user SLO availability 99,9% trên 30 ngày.
- Critical GET catalog latency target 250 ms.
- Trong 1 giờ vừa qua bad request ratio là 2,0%; trong 5 phút gần nhất là 2,4%.
- Một đợt deploy làm Caffeine L1 hit còn 50% trong 10 phút.
- Khi Redis unavailable, L2 attempts bị breaker OPEN; tất cả L1 misses đều có thể cần source.
- Một outbox event cho product rev104 đã pending 80 giây, contract public detail freshness là 30 giây.
- Một permission revocation canary nhận private field sau commit.
- CDN edge có hit rate 99% nhưng một số responses còn product rev103.

### Câu hỏi

1. Bình thường có bao nhiêu Redis L2 lookups/s?
2. Bình thường có bao nhiêu DB source reads/s từ double miss?
3. DB total QPS bình thường theo giả định?
4. Khi Redis outage, L1 vẫn hit 80%, source fallback demand là bao nhiêu/s?
5. Với 1.200 additional fallback reads/s, bao nhiêu source demand có thể bị denied mỗi giây nếu không có other safe fallback?
6. Nếu deploy làm L1 hit 50% và Redis vẫn unavailable, fallback demand thành bao nhiêu?
7. Tính error budget ratio E cho SLO 99,9%.
8. Trong cửa sổ 1 giờ, bad ratio 2% tương đương burn rate bao nhiêu?
9. Nếu giữ bad ratio 2% trong 1 giờ trên 30 ngày, phần trăm error budget bị tiêu thụ là bao nhiêu?
10. Các cửa sổ 1 giờ 2% và 5 phút 2,4% có thỏa fast-burn threshold 14,4× không?
11. DB QPS nằm dưới 1.800/s vì budget đã chặn yêu cầu. Có thể kết luận user SLO khỏe không?
12. Redis trả 100% MISS nhưng không timeout sau restart; có nên kích hoạt Redis transport alert không?
13. Caffeine eviction spike sau deploy nhưng API latency và DB trong budget: page hay ticket?
14. Outbox pending 80 giây với freshness contract 30 giây: cần alert nào và phải xác minh gì?
15. CDN hit 99% có chứng minh product rev104 đã hiển thị không?
16. Permission canary có một trường riêng tư lộ sau revoke: có đợi 5 phút error-budget alert không?
17. Nếu HTTP histogram chỉ có origin requests, được gọi đó là client-end-to-end latency không?
18. Hai lỗi phổ biến khi viết PromQL trên metrics bị thiếu traffic/scrape là gì?
19. Nêu ít nhất năm metrics cần trong page “cache-source overload”.
20. Tạo một alert title và runbook action tối thiểu cho ba tình huống: Redis outage, TTL avalanche và stale critical data.

## 57. Gợi ý đáp án và giải thích

**1. Redis L2 lookups:**

\[
Q_{L2}=30.000(1-0{,}8)=6.000/s
\]

**2. DB reads từ double misses:**

\[
Q_{\mathrm{DB,miss}}=6.000(1-0{,}9)=600/s
\]

**3. DB total bình thường:**

\[
Q_{\mathrm{DB,total}}=500+600=1.100/s
\]

Còn 700/s headroom nếu workload khác và query cost không thay đổi.

**4. Redis outage, L1 80%:** 6.000 source reads/s muốn được thực hiện; không có L2 hits.

**5. Denied demand:** 6.000 − 1.200 = **4.800/s** có thể bị từ chối hoặc đi fallback khác. DB total theo limiter khoảng 1.700/s, vẫn dưới 1.800/s, nhưng có thể có hàng nghìn user failures.

**6. L1 50%:** 30.000×0,5 = **15.000 source reads/s** desired. Nếu giới hạn 1.200/s, khoảng 13.800/s không được cấp permit.

**7. Error budget ratio:**

\[
E=1-0{,}999=0{,}001
\]

**8. Burn rate trong 1 giờ:**

\[
B=0{,}02/0{,}001=20
\]

**9. Ngân sách 30 ngày bị tiêu thụ trong 1 giờ:**

\[
20\times\frac{1}{30\times24}\times100\%
\approx2{,}78\%
\]

Điều kiện tỷ lệ và denominator dùng theo SLO đã định nghĩa.

**10. Fast burn:** 1 giờ = 20×; 5 phút = 24×. Cả hai vượt 14,4×; nếu đủ traffic và thời gian `for` yêu cầu, alert nên fire.

**11. Không.** Source rate limiter có thể giữ DB QPS dưới cap trong khi rejected fallback và API 503 cao. Phải đo requests denied và user bad ratio.

**12. Không.** Redis nil/MISS là một kết quả hợp lệ của GET. Cần alert về source-demand/cold refill, không nhầm Redis transport failure.

**13. Cân nhắc ticket/dashboard** cho eviction/hit ratio riêng. Nâng severity khi có source saturation/user-impact hoặc eviction ảnh hưởng security/correctness.

**14. Outbox lag > freshness SLO là dấu hiệu vi phạm/nguy cơ.** Kiểm DB commit revision, event state, origin L1/L2, CDN purge và response revision probes; không chỉ đổi TTL.

**15. Không.** CDN có thể HIT một representation cũ được refill từ origin stale; kiểm revision thực trả so với nguồn.

**16. Không.** Một confirmed privacy/permission violation phải theo security incident policy ngay, độc lập availability SLO burn.

**17. Không.** Spring origin histogram bỏ các CDN HIT không đi tới origin, đồng thời thiếu client/browser/network latency.

**18.** Denominator bằng 0/absent có thể không ra kết quả; mất scrape/exporter có thể làm alerts biến mất hoặc tỷ lệ méo. Cần volume gate và telemetry-health checks.

**19.** Tối thiểu user bad ratio/latency; Redis errors/breaker; L1/L2 hit/miss conditional; fallback demand/denied; DB QPS/pool wait; recent purge/deploy markers; source freshness nếu liên quan.

**20. Ví dụ alert và hành động:**

| Incident | Alert title | Runbook bước đầu |
| --- | --- | --- |
| Redis outage | Catalog user SLO burn + Redis timeout | Giữ breaker/source budget, xác minh topology; kiểm cold recovery |
| TTL avalanche | DB fallback saturation after cache misses | Single-flight/budget/prewarm; không FLUSH |
| Stale critical | Source revision visibility SLO violation | Xác minh DB commit, origin readiness, L1/L2 invalidation, targeted CDN purge |

**Kết quả học tập:** on-call cần biết cả user symptom, source risk và giới hạn correctness trước khi can thiệp.

## 58. Những anti-pattern thường gặp khi thiết lập cảnh báo cache

| Anti-pattern | Vì sao sai | Cách sửa |
| --- | --- | --- |
| Page khi Redis hit ratio dưới 90% | Không gắn user/source impact | Conditional hit + source budget/SLO |
| Coi mọi cache MISS là lỗi Redis | Cold cache bình thường cũng báo incident | Tách MISS khỏi transport errors |
| Dùng global Redis keyspace hit rate cho một API | Nhiều services/commands chung mẫu số | Instrument theo region và logical lookup |
| Chỉ xem DB QPS, bỏ denied fallback | Rate limiter giấu user failures | Thêm source budget rejected và API SLI |
| L1/L2 HIT cộng trực tiếp | Mẫu số khác nhau, double count | Conditional hit ratios |
| Lấy trung bình p99 của pods | Percentile không cộng tuyến tính | Merge histograms theo buckets |
| Chỉ monitor origin latency khi CDN lớn | CDN HIT không đến origin | Edge/RUM/synthetic telemetry |
| Dùng `Age=0` để xác nhận fresh source | CDN có thể vừa cache lại bản cũ | Source revision visibility probes |
| TTL còn 5 phút nghĩa data đúng | TTL không phản ánh DB commit | Invalidation/revision SLO |
| Page trên Caffeine eviction đơn lẻ | Normal eviction policy có thể hoạt động đúng | Cảnh báo kết hợp source/user impact |
| Page trên mọi pod Redis timeout | Alert storm | Group/inhibit theo failure domain |
| Suppress SLO mọi lúc deploy | Che user failure thật | Chỉ giảm nuisance warnings có expiry |
| Dùng cùng threshold mọi routes | Business criticality khác | SLO theo user journey |
| 1 lỗi trên 2 requests lập tức page toàn fleet | Low-volume ratio nhiễu | Minimum samples hoặc critical-flow probes |
| Gắn raw user/product/cache key vào labels | Cardinality/PII/rủi ro chi phí | Route/region/outcome enums |
| Đếm retry attempts là logical lookups | Tỷ lệ HIT/error sai | Tách logical vs attempt counters |
| Spring Cache metric báo hit trước revision guard | HIT có thể thực tế bị reject | Valid hit sau kiểm tra |
| Redis breaker OPEN được coi Redis chắc chắn down | Có thể client pool/network riêng | Diagnose transport, pool, topology |
| Cache hit tốt nên không cần stale alert | Dữ liệu cũ có thể HIT 99% | Freshness SLI độc lập |
| Security alert phải đủ error budget | Một leak nhỏ vẫn nghiêm trọng | Policy/security alarms riêng |
| Audit alert không có runbook | Người trực không biết làm gì | Owner, context, runbook, escalation |
| PromQL trả no data được coi “healthy” | Exporter mất làm mất cảnh báo | Absent/scrape alert |
| `avg(rate(counter))` thay vì `sum` cho fleet QPS | Đếm sai source throughput | Tổng hợp theo đúng dimension |
| Không kiểm histogram buckets tồn tại | Query p99 không ra dữ liệu | Validate actual metric schema |
| Cảnh báo metric quá mới không baseline | False positives | Load/canary/recording rules tests |
| Bỏ qua deploy config/tenant traffic mix | Hit ratio drift khó hiểu | Change annotations, cohort metrics |
| Alert chỉ trên DB CPU mà không kiểm pool | Pool queueing xảy ra trước CPU cao | Pending/queue wait/deadlines |
| Đóng incident khi Redis PING xanh | Cold cache/DB còn quá tải | API SLO + source headroom verification |
| Cho stale permission để giảm source QPS | Vi phạm quyền | Fail closed, authoritative authz |
| Không test HALF_OPEN cold recovery | Redis khỏe, DB lại sập | Game day recovery phases |
| Tối ưu hit rate bằng cache private data quá rộng | Rò dữ liệu | Data minimization và scope-aware policy |

## 59. Checklist nghiệm thu hệ thống cảnh báo cache

### SLI/SLO và người dùng

- [ ] Có định nghĩa rõ user journey, good/bad request và route scope.
- [ ] SLO availability, latency và correctness/freshness được phân biệt.
- [ ] Có error-budget policy cho những endpoints traffic đủ lớn.
- [ ] Có low-volume rule/probe riêng cho critical endpoints.
- [ ] Một 404 hợp lệ không tự bị coi là server outage.
- [ ] Có RUM/CDN/synthetic telemetry nếu edge HIT không qua origin.
- [ ] Có security correctness alert độc lập availability/error-budget.
- [ ] Có nguồn chứng cứ revision/age khi đo stale.

### Cache và tải nguồn

- [ ] L1 và L2 hit ratios dùng mẫu số có điều kiện đúng.
- [ ] HIT_VALID, MISS, NEGATIVE, STALE, ERROR, BYPASS, CIRCUIT_OPEN được phân loại riêng.
- [ ] Source fallback demand, permitted, denied và queue wait được đo.
- [ ] DB QPS có tested capacity/headroom, không chỉ magic threshold.
- [ ] Có pool pending/active, slow query, CPU/IO và replication lag khi phù hợp.
- [ ] Có Redis timeout/latency, eviction/memory và breaker state.
- [ ] Có single-flight collapsed loads và cold cache/TTL stampede signals khi dùng.
- [ ] Có outbox oldest age, retry và CDN purge completion/visibility lag.
- [ ] Có version guard và source revision mismatch counters.
- [ ] Có alert cho source saturation trước khi quá tải khi có lead time rõ.

### Metrics, PromQL và data quality

- [ ] Micrometer/exporter thực phát đúng tên metrics và labels theo version đang dùng.
- [ ] Không double-count logical lookup khi driver retry.
- [ ] Counter và gauge được sử dụng đúng semantics.
- [ ] Fleet p99 tính từ merged histogram, không average p99 pods.
- [ ] PromQL ratio có xử lý denominator zero/absent và traffic minimum.
- [ ] Có scrape/up/telemetry-absence alerts.
- [ ] Recording rules được kiểm với synthetic test series.
- [ ] Có route templates thay URL động.
- [ ] Không có raw user ID, product ID, key, email, token trong metric labels.
- [ ] Có giới hạn metric cardinality và telemetry cost.
- [ ] Trace sampling không thay counters đại diện toàn requests.
- [ ] Metadata deploy/change được hiển thị nhưng không tạo high-cardinality label.

### Alert policy và vận hành

- [ ] Mọi page có owner, severity, summary, dashboard, runbook.
- [ ] Alerts gắn user SLO/source exhaustion/security correctness theo priority.
- [ ] Có multi-window để giảm nhiễu cho SLO burn khi phù hợp.
- [ ] Có grouping/inhibition theo failure domain, không làm im security alerts.
- [ ] Silence/maintenance có expiry và audit.
- [ ] Có escalation khi alert không được xử lý hoặc xấu thêm.
- [ ] Không page chỉ vì Caffeine eviction/Redis hit ratio drift.
- [ ] Có runbook riêng cho Redis outage, cold cache, source overload, freshness.
- [ ] Sau khi Redis phục hồi phải kiểm L2 warming và DB load.
- [ ] Post-incident review xem false positives, missed detection và response time.

### Kiểm thử

- [ ] Test Redis timeout/breaker OPEN trong controlled environment.
- [ ] Test 100% MISS nhưng Redis khỏe không báo transport outage.
- [ ] Test TTL avalanche + nhiều keys source misses.
- [ ] Test source budget hoạt động nhưng user 503 tăng.
- [ ] Test CDN high hit nhưng stale revision.
- [ ] Test permission revoke/cross-tenant wrong data.
- [ ] Test invalidation backlog/partial L1 propagation.
- [ ] Test histogram metrics missing và scrape data absent.
- [ ] Test low traffic và counters reset khi pod restart.
- [ ] Test alerts routed tới receiver đúng, không spam hàng chục pages.
- [ ] Test deployment cold-start suppression không che user SLO.
- [ ] Không fault-inject Redis/DB production hoặc dùng dữ liệu nhạy cảm trái quy định.

## 60. Kết luận

**Cảnh báo cache hữu ích nhất khi nó bảo vệ trải nghiệm người dùng và khả năng chịu tải của nguồn dữ liệu, không chỉ phản ánh một tỷ lệ HIT/MISS đẹp hay xấu.** Một Redis cache có tỷ lệ hit thấp nhưng API nhanh và DB còn headroom có thể chỉ cần tối ưu. Ngược lại, hit ratio 99% vẫn có thể đi cùng lỗi authorization, dữ liệu stale hoặc request bị rate limiter từ chối mà dashboard cache đơn lẻ không nhìn thấy.

Trong DATA_CACHING, hãy xuất phát từ **user SLI/SLO và error-budget burn**, đo **DB/source demand, permitted/denied fallback và saturation**, phân biệt **Caffeine L1 với Redis L2 conditional hits**, bổ sung **freshness/security probes** và thiết kế cảnh báo có **runbook, owner, severity, grouping và kiểm chứng sau sự cố**. Sự phối hợp đúng giữa telemetry, TTL, eviction, invalidation, circuit breaker, single-flight và source-load budgets cho phép cache giảm độ trễ/chi phí mà không che khuất lỗi của hệ thống nguồn hoặc tính đúng đắn dữ liệu.
