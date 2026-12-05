# Tránh gắn nhãn từng khóa gây số lượng chuỗi đo quá lớn

> **Chương:** Quan sát hệ thống  
> **Module:** `DATA_CACHING`

## 1. Vì sao một dòng ghi metric có thể làm hệ giám sát quá tải?

Một nhóm phát triển muốn biết cache Redis có hiệu quả không. Họ viết:

```java
// ANTI-PATTERN: tuyệt đối không dùng raw cache key làm metric tag.
counter("cache.lookup", "cache_key", key, "outcome", "hit")
    .increment();
```

Với vài keys lúc test, biểu đồ vẫn hoạt động. Khi triển khai production, cache chứa hàng trăm nghìn keys theo user, tenant, resource ID và query params. Mỗi key khác nhau lại tạo ra **một tổ hợp nhãn mới**. Thay vì chỉ có vài chục counter series, backend giám sát phải tạo, ghi, index, lưu và truy vấn lượng series rất lớn.

Hệ quả thường gặp:

- Bộ nhớ của metrics SDK/registry, Prometheus hoặc remote-write backend tăng.
- CPU và lượng samples mỗi lần scrape/ingest tăng.
- Index/cardinality của labels phình to, dashboard và alert queries chậm.
- Chi phí lưu trữ/ingestion tăng, một số metrics bị drop hoặc vượt quota.
- Những keys mới và keys hết TTL tạo **churn** liên tục, khiến hệ quan sát khó thu hồi chi phí.
- Nhãn chứa user ID, email, token hoặc search text vô tình làm rò thông tin nhạy cảm.
- Các số đo hữu ích như hit rate, p99 latency và source QPS bị giảm khả năng quan sát đúng lúc cache đang gặp sự cố.

Điều trớ trêu là **cache được dùng để giảm tải nguồn dữ liệu, nhưng cách quan sát cache lại có thể quá tải hệ thống metrics**. Cần phân biệt phép đo nào thuộc **metric tổng hợp**, phép đo nào nên nằm trong **log/tracing/event sample** và phép đo nào cần một công cụ **top-K/heavy hitters** chuyên dụng.

Trong module **DATA_CACHING**, chúng ta học cache key, TTL, eviction, invalidation, chống cache stampede, cache phân tán và vận hành Caffeine, Redis, Spring Cache. Mục tiêu là giảm latency và tải nguồn nhưng vẫn đo được độ mới, tính đúng đắn và dung lượng. Bài học này tập trung vào **hợp đồng cardinality của metric labels** để các chỉ số vận hành cache có ích và có chi phí dự đoán được.

### Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích **metric name, label/tag, label set và time series identity**.
2. Tính upper bound cardinality khi thêm `cache_key`, `tenant_id`, `user_id`, `query_text`, `trace_id`, `exception_message`.
3. Thiết kế **nhãn ít giá trị và có giới hạn** cho lookup, miss, eviction, timeout, latency, size và freshness.
4. Đọc hiểu Prometheus/PromQL, Micrometer và OpenTelemetry ở mức liên quan đến cache metrics.
5. Instrument Caffeine/Redis/Spring Cache bằng cache region cố định, không đăng ký meter mới theo từng key.
6. Đo cache hit/miss/source load/p99 và tránh nhầm hit rate với hiệu năng/tính đúng đắn.
7. Phân biệt **low-cardinality metrics** với logs/traces/exemplars và top-K estimators.
8. Phát hiện series/cardinality explosion, label churn, histogram multiplier và pod/region fan-out.
9. Đặt budgets, deny/allowlist labels, integration tests và SLO alert không làm metrics backend sập.
10. Lập runbook xử lý một vụ series explosion mà vẫn giữ quan sát hữu ích.

## 2. Time series được định danh như thế nào?

Trong Prometheus-style metrics, một chuỗi thời gian thường được phân biệt bởi:

```text
metric_name + toàn bộ tập cặp (label_name = label_value)
```

Ví dụ:

```text
cache_lookup_total{
  cache_name="productViews",
  tier="l1",
  operation="get",
  outcome="hit",
  instance="app-01"
}
```

Đây là **một time series** với các samples thay đổi theo thời gian. Khi `instance` đổi thành `app-02`, đó là **series khác**. Khi `outcome` đổi thành `miss`, tiếp tục là **series khác**.

### 2.1. Metric name khác label value

Nên dùng:

```text
cache_lookup_total{cache_name="productViews",tier="redis",outcome="hit"}
```

Không nên sinh metric name cho mỗi key:

```text
cache_hit_product_P42_total
cache_hit_product_P43_total
...
```

**Đổi label cardinality thành metric-name cardinality không giải quyết vấn đề.** Hệ giám sát vẫn phải giữ nhiều metric families/series và rất khó query tổng hợp.

### 2.2. Một cache key thường có nhiều biến tự do

Ví dụ key hợp lệ cho cache dữ liệu:

```text
productView:v3:tenantA:P42:locale=vi:currency=VND
```

Đây là cache key **đúng theo phân biệt dữ liệu**. Nhưng đưa nguyên key này vào metric tag lại là lựa chọn **sai theo giới hạn hệ quan sát**.

**Hai mục tiêu khác nhau:**

- **Cache key:** phải đủ entropy/identity để không trộn dữ liệu, có thể có cardinality rất lớn.
- **Metric label:** phải là thuộc tính có thể tổng hợp, ít giá trị, bounded theo schema và dễ dùng cho quyết định vận hành.

Không cần giảm cardinality của **cache key** bằng cách làm mất tenant/user/query params chỉ để metric đẹp. Thay vào đó, **đừng dùng cache key làm metric label**.

### 2.3. Label cardinality và series cardinality

**Label cardinality** của `cache_key` là số giá trị khác nhau mà nhãn này có thể nhận. **Series cardinality** là số tổ hợp label sets thực sự tồn tại cho metric families.

Một label `outcome` chỉ có 3 giá trị, nhưng khi kết hợp với `cache_name`, `tier`, `operation` và `instance`, nó có thể làm tổng series nhân lên.

### 2.4. Active series, historical series và churn

Hãy phân biệt:

- **Active/head series:** series hiện nằm trong phạm vi dữ liệu mới/đang active của backend.
- **Historical series:** series từng tồn tại trong retention window, dù cache key hiện đã bị evict.
- **Churn:** tốc độ xuất hiện series mới/ngừng cập nhật series cũ.

Một cache `expireAfterWrite(30s)` có thể tạo hàng chục nghìn **cache keys mới mỗi phút**. Nếu từng key thành metric label, việc Redis key hết hạn **không tự xóa metric series khỏi registry/TSDB**. Churn vẫn tạo chi phí index và dữ liệu lịch sử.

## 3. Tính cardinality bằng phép nhân các chiều

Giả sử một metric có các nhãn:

| Nhãn | Số giá trị dự kiến |
| --- | ---: |
| `cache_name` | 8 |
| `tier` | 2 |
| `operation` | 3 |
| `outcome` | 3 |
| `instance` | 10 |

Upper bound đơn giản:

\[
N_{\text{series}} \leq \prod_{i=1}^{k} c_i
\]

Thay số:

```text
8 × 2 × 3 × 3 × 10 = 1.440 possible label combinations
```

Nhiều tổ hợp thực tế không xảy ra (ví dụ `put` không có outcome `hit`), nên 1.440 là **một upper bound thô**, không phải số series thực.

### 3.1. Chỉ thêm một nhãn `cache_key`

Giả sử trong một cửa sổ có `200.000` keys khác nhau:

```text
1.440 × 200.000 = 288.000.000 possible series
```

Đây là con số upper-bound lý thuyết, không phải production nhất định sinh đủ từng tổ hợp. Tuy nhiên ngay cả một phần nhỏ của nó cũng có thể vượt quotas của monitoring backend.

### 3.2. Một nhãn định danh có thể chiếm hết budget

Những giá trị sau **không có cardinality thấp** chỉ vì không tên là `cache_key`:

```text
tenant_id="tenant-94176"
user_id="user-740523"
document_id="doc-983728"
resource_path="/products/P42"
query="customer_email=..."
request_id="..."
trace_id="..."
session_id="..."
email="..."
exception_message="Timeout loading P42 for tenantA"
```

**High-cardinality labels gồm cả giá trị được hash**. Nếu hash tạo một giá trị mới cho mỗi user/key, cardinality vẫn gần như giữ nguyên. Hash/encoding không phải cardinality reduction.

### 3.3. Một vài nhãn nhỏ vẫn có thể nhân lớn

Nếu bạn thêm:

```text
region = 3
status = 4
backend = 2
deployment_revision = 8
```

Tổng upper-bound tăng thêm:

```text
3 × 4 × 2 × 8 = 192 lần
```

Không phải nhãn nào cũng được sinh đầy đủ mọi lúc; nhưng phải tính **tổng nhãn** khi thiết kế metric. Tên region/status có thể bounded riêng lẻ mà tổ hợp chung vẫn tốn kém.

### 3.4. Counter, gauge, histogram có chi phí khác nhau

Một counter có thể tương ứng một series cho mỗi label set. Histogram kiểu classic Prometheus có nhiều `_bucket{le="..."}`, `_sum` và `_count`:

```text
12 histogram bucket boundaries
+ 1 _sum
 +1 _count
= khoảng 14 series trên một label set
```

Con số phụ thuộc bucket count, cách export và loại metric; **native histograms** có representation khác, không lấy phép nhân classic bucket một cách máy móc.

Ví dụ nếu 1.440 label combinations đều phát classic histogram có 12 buckets:

```text
1.440 × (12 + 2) = 20.160 series
```

Đưa `cache_key` vào histogram latency còn có thể nhân thêm theo số keys. Vì vậy **histogram trên từng cache key đặc biệt nguy hiểm**.

### 3.5. Không suy RAM theo một con số bytes/series cố định

Chi phí mỗi series phụ thuộc runtime registry, label lengths, head samples, WAL, index/chunks, scrape interval, retention, compression, remote-write implementation và query patterns.

Nếu muốn ước lượng chi phí thực:

1. Đo **series count** và memory hiện tại trước rollout.
2. Tạo một môi trường test với cardinality đại diện.
3. Đo CPU, RSS, WAL/disk, ingest samples/s, query p99.
4. Điều chỉnh giới hạn dựa trên backend/plan đang dùng.

Không lấy con số “một series tốn X KB” từ một bài blog làm universal capacity budget.

## 4. Nhãn tốt phải trả lời câu hỏi vận hành

Hãy bắt đầu từ câu hỏi:

- Cache nào có miss rate tăng?
- L1 hay Redis L2 đang chậm?
- Loại operation nào timeout?
- Eviction tăng do capacity hay TTL?
- Source load của nhóm dữ liệu nào đang cao?
- API p99 bị ảnh hưởng ở service/route **template** nào?

Một schema gợi ý:

```text
cache_lookup_total{
  cache_name="productViews",
  tier="l1",
  operation="get",
  outcome="hit"
}
```

### 4.1. Bộ nhãn mẫu

| Label | Nguồn giá trị | Khi nào hữu ích |
| --- | --- | --- |
| `cache_name` | Enum/config cố định | Tìm region có vấn đề |
| `tier` | `l1`, `redis`, `origin` | Tách các lớp |
| `operation` | `get`, `put`, `evict`, `refresh` | Lỗi theo thao tác |
| `outcome` | `hit`, `miss`, `error`, `skip` | Phân tích hit/miss/error |
| `reason` | Enum hạn chế: `expired`, `capacity`, `invalid`… | Chẩn đoán nguyên nhân |
| `data_class` | `catalog`, `session`, `search`… | Chính sách freshness khác nhau |
| `dependency` | `redis-primary`, `catalog-db`… | Bảo vệ nguồn |
| `region` | Mã region từ config, tập nhỏ | So trạng thái địa lý |

Mỗi nhãn phải có **owner, mục đích, tập giá trị được chấp nhận và budget**, không chỉ là một string tiện tay đưa vào code.

### 4.2. Cache region không được sinh động theo user/tenant

Sai:

```java
String cacheName = "productViews-" + tenantId;
registry.counter("cache.lookup", "cache_name", cacheName);
```

Dù không dùng `cache_key`, nhãn `cache_name` giờ có thể chứa hàng chục nghìn values. Để quan sát:

```text
cache_name="productViews"
tenant_tier="free|pro|enterprise"  (chỉ nếu bounded và cần thiết)
```

**Tenant tier** chỉ nên xuất hiện khi được xác định từ trusted config và nhóm có ít giá trị; không sử dụng `tenantId` làm label thay thế. Cũng cần chú ý tổng fan-out khi thêm tier.

### 4.3. Đừng dùng exception message làm reason

Sai:

```java
registry.counter("cache.load.error",
    "reason", exception.getMessage()).increment();
```

Exception message có thể chứa key, URL, ID, timeout values và biến động vô hạn. Dùng **error enum** như `TIMEOUT`, `DESERIALIZATION`, `SOURCE_UNAVAILABLE`, `PERMISSION_DENIED`.

Nếu cần chi tiết một lỗi cụ thể, đưa vào **structured log/trace có redaction và sampling**, không đưa string tự do vào nhãn metric.

## 5. Metrics, logs, traces và top-K không thay nhau

```mermaid
flowchart TB
    REQ[Cache access: key + context] --> M[Metrics: aggregate bounded labels]
    REQ --> L[Structured logs: sampled, redacted]
    REQ --> T[Traces: selected spans, attributes]
    REQ --> HH[Top-K / heavy hitters: bounded data structure]
    M --> DASH[Dashboards + SLO alerts]
    L --> DEBUG[Investigation / forensic]
    T --> CORR[Request path + latency breakdown]
    HH --> HOT[Hot-key distribution analysis]
    DASH --> OPS[Decide: eviction, stampede, source budget]
    DEBUG --> OPS
    CORR --> OPS
    HOT --> OPS
```

### 5.1. Metric

Tốt cho aggregate numeric trends: hit rate, miss rate, qps, p95/p99, errors, eviction, memory, bytes và queue depth. Yêu cầu **nhãn ít giá trị**, có thể so sánh qua thời gian.

### 5.2. Log

Tốt cho một sự kiện cụ thể: `cache invalid JSON`, version mismatch, loader timeout. Log có thể chứa **opaque correlation ID** và hashed/HMACed key fingerprint theo chính sách, nhưng cần kiểm soát retention, access, sampling, PII và chi phí ingest.

**Logs cũng có cardinality và chi phí search/index**; không hiểu rằng “đẩy từng key sang log thì miễn phí”.

### 5.3. Trace

Tốt cho một request xuyên API → Caffeine → Redis → DB. Trace spans có thể mang `cache_name`, `tier`, `hit/miss` và `duration`. Trace IDs vốn có cardinality rất cao nhưng được lưu theo **mô hình tracing/sampling**, không biến thành metric labels.

Không đưa raw cache key, token, user secrets vào trace attributes chỉ vì trace backend cho phép string tự do.

### 5.4. Top-K/heavy hitters

Nếu cần biết **những keys nào nóng nhất** để xử lý hot-key contention hoặc chọn warm set, hãy dùng cấu trúc bounded như:

- Top-K counters cho một danh sách giới hạn keys.
- Space-Saving, Count-Min Sketch phối hợp candidate tracking.
- Redis statistics hoặc event pipeline tổng hợp với sampling/budget.
- Một bảng phân tích offline có ACL/retention phù hợp.

**Không tạo một Prometheus series cho từng key để thay top-K.** Top-K cũng phải giới hạn memory, lưu identifiers an toàn và không giả chính xác tuyệt đối khi dùng approximate algorithms.

## 6. Thiết kế contract metrics trước khi code

Một bộ metrics cho cache nên mô tả **danh sách metric families, allowed labels, allowed values, metric type và chủ sở hữu**. Ví dụ:

| Metric logic | Kiểu | Labels bounded | Câu hỏi trả lời |
| --- | --- | --- | --- |
| `cache.lookup` | Counter | `cache_name`, `tier`, `outcome` | Hit/miss/error rate |
| `cache.load.duration` | Timer/histogram | `cache_name`, `tier`, `result` | p95/p99 của loader |
| `cache.evictions` | Counter | `cache_name`, `cause` | Capacity pressure/TTL |
| `cache.entries` | Gauge | `cache_name`, `tier` | Số entries/estimated size |
| `cache.bytes` | Gauge/summary theo nguồn | `cache_name`, `tier` | Memory/capacity trend |
| `cache.source.calls` | Counter | `dependency`, `reason`, `result` | Tải xuống nguồn |
| `cache.refresh.inflight` | Gauge | `cache_name` | Có đang bị nhiều refresh không? |
| `cache.invalidations` | Counter | `cache_name`, `reason` | Tần suất evict/invalidation |
| `cache.stale.reject` | Counter | `data_class`, `reason` | Value stale bị chặn |

Đây là **schema đề xuất**, không phải tên metric mặc định do Micrometer hay Spring Actuator chắc chắn xuất ra. Mỗi nhóm dùng một naming convention phù hợp exporter để tránh tạo hai series khác tên cho cùng phép đo.

### 6.1. Không cần mọi nhãn trên mọi metric

`cache.source.calls` có thể chỉ cần `dependency,reason,result`; không nhất thiết thêm `cache_name,operation,tier,region,instance` vào mọi call. Mỗi label bổ sung nhân thêm series và đôi khi làm mất ý nghĩa tổng hợp.

### 6.2. Chọn dimension giúp hành động được

Nếu on-call thấy `cache_name="productViews",tier="redis",outcome="error"` tăng, họ có thể kiểm tra Redis, TTL hoặc serializer. Nếu thấy `cache_key="productView:tenantA:P42"`, họ chỉ biết một key; để chẩn đoán toàn hệ, vẫn cần query theo vùng và tier.

**Labels nên tương ứng với cách nhóm vận hành ra quyết định**, không phải mọi thông tin có sẵn tại chỗ phát metric.

### 6.3. Define outcome rõ ràng

Ví dụ một request:

```text
L1 GET       → MISS
Redis GET    → HIT
Source DB    → không gọi
API response → SUCCESS
```

Metric của từng tầng:

```text
cache_lookup_total{tier="l1",outcome="miss"}   +1
cache_lookup_total{tier="redis",outcome="hit"} +1
```

Đừng báo cả hai là “overall hit” trong mẫu số giống nhau. Cần định nghĩa **logical request hit rate** riêng nếu muốn tỷ lệ request không phải chạm nguồn, bởi một request có thể đi qua nhiều tầng.

### 6.4. Miss và error là hai outcome khác nhau

`Redis GET key không tồn tại` là miss hợp lệ; `Redis GET timeout` là error. Nếu cùng ghi miss, dashboard có thể cho thấy miss rate tăng trong khi nguyên nhân thật là Redis outage. Việc tất cả errors bị fallback DB còn có thể tạo source overload.

Đề nghị outcomes:

```text
hit
miss
error
```

Tách thêm cache parse invalid và stale rejects ở metric riêng hoặc `reason` enum. Không cho exception message trở thành outcome.

### 6.5. Outcome label không chứa số động

Tránh:

```text
outcome="timeout_142ms"
outcome="retries_5_for_P42"
outcome="http_503_at_2026-12-05T10:00:00Z"
```

Dùng enum và Timer/Histogram để đo giá trị số. Đưa timestamp hoặc duration vào label sẽ tạo biến thiên liên tục.

## 7. Java Micrometer: pre-register counters với nhãn cố định

Đây là mẫu code thiết kế để **không có đường nào tạo meter theo cache key**. Dùng Micrometer API của Spring Boot có `MeterRegistry`; kiểm tra dependencies và phiên bản API phù hợp với project thật.

### 7.1. Type-safe labels

```java
package example.metrics;

enum CacheTier {
    L1("l1"), REDIS("redis");
    final String label;
    CacheTier(String label) { this.label = label; }
}

enum LookupOutcome {
    HIT("hit"), MISS("miss"), ERROR("error");
    final String label;
    LookupOutcome(String label) { this.label = label; }
}
```

Không dùng `String outcome` nhận nguyên văn từ exception, HTTP parameter hoặc Redis key.

### 7.2. Tạo toàn bộ meter một lần

```java
package example.metrics;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import java.util.EnumMap;
import java.util.Map;
import org.springframework.stereotype.Component;

@Component
public final class CacheLookupMetrics {
    private final Map<CacheTier, Map<LookupOutcome, Counter>> counters =
        new EnumMap<>(CacheTier.class);

    public CacheLookupMetrics(MeterRegistry registry) {
        for (CacheTier tier : CacheTier.values()) {
            Map<LookupOutcome, Counter> byOutcome =
                new EnumMap<>(LookupOutcome.class);

            for (LookupOutcome outcome : LookupOutcome.values()) {
                Counter counter = Counter.builder("cache.lookup")
                    .description("Cache lookup by fixed region and tier")
                    .tag("cache_name", "productViews")
                    .tag("tier", tier.label)
                    .tag("operation", "get")
                    .tag("outcome", outcome.label)
                    .register(registry);
                byOutcome.put(outcome, counter);
            }
            counters.put(tier, byOutcome);
        }
    }

    public void record(CacheTier tier, LookupOutcome outcome) {
        counters.get(tier).get(outcome).increment();
    }
}
```

Ở đây có **2 tiers × 3 outcomes = 6 meter identities** cho `productViews`. Khi request tra key `P42` hay `P43`, code chỉ `increment()` trên counters đã tồn tại, không tạo meter mới.

### 7.3. Vì sao không gọi `Counter.builder` với key trong request?

Anti-pattern:

```java
void record(String key, boolean hit, MeterRegistry registry) {
    Counter.builder("cache.lookup")
        .tag("cache_key", key) // Unbounded!
        .tag("outcome", hit ? "hit" : "miss")
        .register(registry)
        .increment();
}
```

`MeterRegistry.register` thường nhận lại meter đã có khi bộ tên/tags trùng, nhưng **mỗi key mới vẫn đăng ký một meter khác**. Có thể còn làm tăng cả registry memory trước khi scrape.

### 7.4. Không biến `cacheName` thành untrusted input

Đoạn code ở trên hardcode một region để dễ thấy cardinality. Nếu có nhiều regions, định nghĩa `enum CacheRegion` hoặc config allowlist:

```text
productViews
categoryViews
publicSearch
referenceData
```

Đừng tạo `cacheName = "productViews:" + tenantId` rồi xem nó là một region bounded. Kiểm tra tất cả cache names sinh động từ Spring `CacheResolver` hoặc custom CacheManager.

### 7.5. Kiểm tra exporter naming

Một `Counter` Micrometer đặt tên `cache.lookup` thường được xuất qua Prometheus thành dạng `cache_lookup_total`, theo convention của registry/exporter và phiên bản. **Đừng đinh ninh mọi exporter dùng tên giống nhau**: xác minh endpoint metrics và truy vấn bằng tên thực tế, tránh instrument thêm một counter trùng vì không thấy tên mong đợi.

## 8. Metrics cho Caffeine: dùng binder và không thêm tag per key

Caffeine hỗ trợ thống kê hit/miss/load/eviction nếu cache được bật ghi stats:

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;

Cache<String, ProductView> cache = Caffeine.newBuilder()
    .maximumSize(20_000)
    .expireAfterWrite(Duration.ofSeconds(30))
    .recordStats()
    .build();
```

`ProductView` là DTO ứng dụng. `recordStats()` giúp Caffeine thu thập statistics; không biến các object trong cache thành metrics per key.

### 8.1. Bind toàn cache, không bind từng entry

Trong một phiên bản Micrometer hỗ trợ Caffeine binder:

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Tags;
import io.micrometer.core.instrument.binder.cache.CaffeineCacheMetrics;

CaffeineCacheMetrics.monitor(
    registry, cache, "productViews", Tags.of("tier", "l1"));
```

Binder tạo/đọc **cache-level statistics** gắn với một tên region và tags cố định. Kiểm tra các method signatures, tên metrics và việc Spring Boot Actuator có auto-bind cùng cache hay không trên phiên bản dùng; **tránh bind trùng** vào cùng registry.

### 8.2. `estimatedSize()` không là số bytes heap

Caffeine `estimatedSize()` là ước tính số entries, không phải kích thước Java object graph theo bytes. Đừng ghi nhãn `cache_size_bytes` từ `estimatedSize()`.

Nếu cần capacity theo weight:

- Sử dụng `maximumWeight`/`weigher` khi có mô hình chi phí phù hợp.
- Instrument estimated weight theo cơ chế ứng dụng nếu đáng tin.
- Dùng heap profiler, allocation/GC metrics để xác minh memory thực.

### 8.3. `recordStats` không tự có cho tất cả caches

Nếu cache tạo mà không gọi `recordStats`, một số counters có thể không được ghi như mong đợi. Kiểm tra:

- Code tạo cache thực tế (nhiều beans/caches khác nhau).
- Spring Boot cache auto-configuration và binder.
- Cấu hình Caffeine spec có bật stats hay không.
- Stats sau khi restart là counters mới, không phải tổng lịch sử.

### 8.4. Cache regions do user tạo là rủi ro

Nếu `CacheManager.getCache("user-" + userId)` tạo một native Caffeine cache cho mỗi user và mỗi cache được auto-bind, **cache_name chính là high-cardinality label**. Không chỉ metrics, số cache objects cũng tăng.

Giữ **một cache region ổn định**, phân biệt users bằng **cache keys**, không bằng tên regions; tiếp đó metrics theo vùng thay vì keys.

## 9. Spring Cache: phân biệt metrics của abstraction và provider

Spring Cache là một API caching methods; Caffeine hay Redis là **backend/provider**. Quan sát cả hai có thể hữu ích nhưng phải tránh **double counting**.

### 9.1. Một request có nhiều sự kiện đo

```mermaid
sequenceDiagram
    participant U as API request
    participant SC as Spring Cache proxy
    participant L1 as Caffeine
    participant L2 as Redis
    participant DB as Source
    U->>SC: getProduct(P42)
    SC->>L1: Lookup P42
    L1-->>SC: MISS
    SC->>L2: Lookup P42
    L2-->>SC: HIT
    SC-->>U: Return ProductView
    Note over SC,L2: L1 miss + Redis hit, no source load
```

Sơ đồ là một kiến trúc **hai tầng được implement cụ thể**, không phải behavior tự động của mọi `@Cacheable`. Một Spring CacheManager đơn thuần thường chọn một cache provider; custom composition cần được thiết kế/test.

### 9.2. Nên chọn một định nghĩa tổng hợp

Có thể tách:

- **Cache access metrics per tier:** mọi lookup tới Caffeine/Redis.
- **Logical method caching metric:** method invocation được phục vụ từ cache hay phải chạy body.
- **Origin load metric:** số lần thực sự gọi DB/API để lấy data.

**Không cộng** raw hit counters L1 và L2 rồi chia cho request count mà không xác định denominator. Một request có thể tạo 2 lookups nhưng chỉ 1 response.

### 9.3. Spring Boot Actuator cache metrics

Spring Boot Actuator/Micrometer có hỗ trợ instrument một số cache providers/CacheManagers; các cache **đã tồn tại lúc binding** thường dễ được bind tự động hơn dynamic caches được tạo muộn. Khả năng auto-bind và metric names phụ thuộc Boot/provider version.

Nên:

1. Đọc metrics thực tế trên endpoint test.
2. Kiểm tra tên `cache_name` có cố định.
3. Kiểm tra số series trước/sau mỗi cache region.
4. Không tự gắn `userId` hay key vào custom metrics interceptor.
5. Nếu dynamic cache registration bắt buộc, đặt limit và explicit binding policy.

**Không dùng `actuator` như một bảo đảm cardinality tự động**; các custom tags và user-created caches vẫn có thể gây explosion.

### 9.4. `@Cacheable(sync = true)` không sửa cardinality

`sync=true` có thể phối hợp một số đồng thời cache-miss loads theo khả năng provider, nhưng không làm thay đổi tính chất metric labels. Nếu mỗi request vẫn ghi `cache_key="..."`, time series vẫn bùng nổ.

### 9.5. Phân biệt cache name và key expression

`@Cacheable(cacheNames="productViews",key="#p0")`:

```text
cache_name  = productViews (tập nhỏ)
cache_key   = giá trị của #p0 (tập có thể rất lớn)
```

Metric nên gắn `cache_name`, không gắn kết quả SpEL `key`. Khi cần debug một key cụ thể, dùng tracing/log sampling có kiểm soát.

## 10. Redis observability: server-wide không phải app hit rate

Redis có counters, command statistics, memory, evictions, client connections và replication information hữu ích. Nhưng **Redis server counters không mang cùng mẫu số với Spring application cache metrics**.

### 10.1. `keyspace_hits` và `keyspace_misses`

Redis `INFO stats` có những counters như `keyspace_hits` và `keyspace_misses`. Chúng phản ánh hoạt động lookup key của Redis theo định nghĩa Redis, không tự phân biệt:

- Cache regions của từng service.
- Caffeine L1 hits xảy ra trước Redis.
- Một request nghiệp vụ có nhiều Redis commands.
- Keys phục vụ session, distributed locks hoặc rate limiting.
- GET của ứng dụng A với lookup của ứng dụng B dùng chung Redis.

Do đó:

```text
Redis global keyspace hit ratio
  ≠ logical business request cache hit rate
  ≠ productViews Redis tier hit rate riêng
```

Tỷ lệ global vẫn có ích để phát hiện **sức khỏe và xu hướng ở Redis instance/cluster**, nhưng không dùng trực tiếp làm KPI hiệu quả một method `@Cacheable`.

### 10.2. Cache instrument ở client

Một wrapper client có thể ghi:

```text
cache_name="productViews"
tier="redis"
operation="get"
outcome="hit|miss|error"
```

Đây là số liệu gần logic ứng dụng hơn. Với native Redis commands, còn có network latency, serialization error và retry behavior; nên đo **wall-clock client duration** tách khỏi server metrics.

### 10.3. Ví dụ read path có outcome cố định

```java
package example.metrics;

import org.springframework.dao.DataAccessException;
import org.springframework.data.redis.core.RedisTemplate;

public final class MeasuredRedisLookup {
    private final RedisTemplate<String, byte[]> redis;
    private final CacheLookupMetrics metrics;

    public MeasuredRedisLookup(
            RedisTemplate<String, byte[]> redis,
            CacheLookupMetrics metrics) {
        this.redis = redis;
        this.metrics = metrics;
    }

    public byte[] getRaw(String cacheKey) {
        // cacheKey dùng để đọc dữ liệu, tuyệt đối không gắn vào metric.
        try {
            byte[] result = redis.opsForValue().get(cacheKey);
            metrics.record(CacheTier.REDIS,
                result == null ? LookupOutcome.MISS : LookupOutcome.HIT);
            return result;
        } catch (DataAccessException ex) {
            metrics.record(CacheTier.REDIS, LookupOutcome.ERROR);
            throw ex;
        }
    }
}
```

Đoạn code minh họa mức **Redis GET transport+presence**. Nó chưa kiểm tra JSON/schema/version; nếu payload tồn tại nhưng không hợp lệ, cần metric `cache_payload_invalid_total{reason=...}` riêng hoặc outcome logic riêng. **Không nên coi `result != null` là business HIT_VALID** khi loader còn phải deserialize/validate.

### 10.4. Metrics cho Redis cluster

Nên theo dõi tối thiểu:

- Command throughput/p95/p99 và timeouts.
- Connections/pool wait, reconnects, command queue.
- CPU, memory/RSS, evictions, used memory vs configured limit.
- Replication lag, failover/topology changes.
- Network bytes in/out, blocked clients, hot shards.
- Error rates theo operation nhóm nhỏ, **không theo raw Redis command arguments**.

Exporter names thay đổi theo Redis exporter và phiên bản. **Hãy xác minh tên metrics thật** thay vì đặt alert cho một metric được suy đoán. Với Redis Cluster, sự cố có thể tập trung ở một node/shard; label `node`/`cluster` có ích nếu cardinality đã được budget.

### 10.5. Không tạo label từ tên Redis key

Anti-pattern:

```text
redis_command_duration_seconds{
  command="GET",
  key="productView:v3:tenantA:P42"
}
```

Một backend APM có thể tự bắt Redis command span. Nên cấu hình **sanitization of command arguments**: ghi `GET` và service/cache region, không gắn full key, raw query hoặc credential vào metric/span labels.

## 11. Micrometer MeterFilter: chặn lỗi cardinality trước khi lan rộng

Đúng nhất là **không sinh nhãn nguy hiểm từ code**. Meter filters/SDK views là **phòng tuyến bổ sung** giúp fail-safe khi một instrumentation mới bỏ sót review.

### 11.1. Cấm các nhãn high-cardinality trong nhóm cache

Trong Spring Boot với Micrometer:

```java
package example.metrics;

import io.micrometer.core.instrument.config.MeterFilter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class CacheMetricGuardConfiguration {

    @Bean
    MeterFilter rejectPerKeyMetricTags() {
        return MeterFilter.deny(id -> {
            if (!id.getName().startsWith("cache.")) {
                return false;
            }
            return id.getTag("cache_key") != null
                || id.getTag("user_id") != null
                || id.getTag("tenant_id") != null
                || id.getTag("trace_id") != null
                || id.getTag("request_id") != null
                || id.getTag("exception_message") != null;
        });
    }
}
```

**Semantics:** Filter **từ chối đăng ký meter có nhãn bị cấm**, không tự chuyển dữ liệu sang một series aggregate lành mạnh. Nếu team muốn tiếp tục thu aggregate, phải sửa instrumentation để không thêm nhãn nguy hiểm; một filter deny có thể khiến metric biến mất khỏi dashboard.

### 11.2. Đặt ceiling cho số tên cache quan sát được

Micrometer có filter giới hạn số label values đã thấy:

```java
@Bean
MeterFilter boundCacheRegionNames() {
    return MeterFilter.maximumAllowableTags(
        "cache.", "cache_name", 12, MeterFilter.deny());
}
```

Đây là **ví dụ**: tối đa 12 giá trị `cache_name` đối với các meter names bắt đầu `cache.` theo filter; giới hạn đúng phải do hệ thống xác định. Khi vượt ngưỡng, meter mới có thể bị deny; **không tự giảm số values về “other”**, cũng không xóa meters đã đăng ký.

**Giới hạn cần nhớ:**

- Bộ lọc hoạt động theo cách Micrometer registry xử lý **đăng ký meter**, không chặn những object đã nằm trong registry trước đó.
- Nếu filter được cài sau khi meters đã tạo, không thể mặc định coi như đã áp dụng ngược toàn bộ.
- Filter cho một prefix không bảo vệ metric tên ngoài prefix (ví dụ `http.server.requests` gắn userId).
- Meter bị deny có thể làm metrics quan trọng biến mất: cần test/alert và logging của **vi phạm hợp đồng instrumentation**.

### 11.3. Allowlist chặt hơn denylist

Một denylist có thể bỏ sót `account_id`, `key_hash`, `resource_path` hoặc `sku`. Với metrics quan trọng nên lập **allowlist các nhãn được phép**:

```text
cache.lookup:
  cache_name: [productViews, categoryViews, publicSearch]
  tier: [l1, redis]
  operation: [get]
  outcome: [hit, miss, error]
```

Đây là một **contract kiểm soát**; có thể enforce bằng wrappers/enums hoặc custom validation khi đăng ký meters. Không để một tên tag mới đi vào production mà không được kiểm tra cardinality.

### 11.4. Tại sao không gắn tag `other` cho mọi key rồi nghĩ đã xong?

Mapping mọi `cache_key` thành `other` sẽ giảm cardinality **nếu việc mapping xảy ra trước registration/ingest và toàn bộ attributes khác vẫn bounded**. Nhưng vẫn cần hỏi:

- Có thể **loại bỏ** tag đó hoàn toàn không?
- Các counters có bị merge đúng định nghĩa không?
- Có label khác chứa cùng identifier không?
- Label transformation có làm mất metric semantics không?

**Không drop một label sau khi đã phát hàng triệu series ở registry rồi nghĩ chi phí client đã biến mất.** Chặn nguồn hoặc SDK view càng sớm càng tốt.

### 11.5. Gỡ meter động không là chiến lược mặc định

Micrometer hỗ trợ cơ chế quản lý meters theo API/provider, nhưng tạo/xóa meter cho mỗi key trong mỗi TTL cycle vẫn tạo churn, race, đồng bộ và data loss. **Không nên cố cứu thiết kế per-key label bằng lịch remove meters**; hãy chuyển sang aggregate metrics ngay từ đầu.

## 12. Histogram và percentile phải có budget riêng

Latency là phép đo quan trọng nhất khi cache chậm. Nhưng chọn loại aggregation sai có thể tạo nhiều series hơn counters.

### 12.1. Timer theo region và tier

Ví dụ Micrometer:

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.time.Duration;

Timer timer = Timer.builder("cache.load.duration")
    .description("Latency of cache source loads")
    .tag("cache_name", "productViews")
    .tag("tier", "origin")
    .tag("result", "success")
    .publishPercentileHistogram()
    .serviceLevelObjectives(
        Duration.ofMillis(5),
        Duration.ofMillis(20),
        Duration.ofMillis(100))
    .register(registry);

// Sau một load thật:
timer.record(Duration.ofMillis(12));
```

Các duration buckets và number of exported time series phụ thuộc Micrometer/Prometheus config và SLO bounds. Ví dụ cố ý **không** tag `productId` hay `cacheKey`.

### 12.2. Classic histogram có label `le` tự phát sinh

Metric Prometheus kiểu classic histogram thường được export thành:

```text
cache_load_duration_seconds_bucket{le="0.005",...}
cache_load_duration_seconds_bucket{le="0.02",...}
...
cache_load_duration_seconds_sum{...}
cache_load_duration_seconds_count{...}
```

`le` là label bounded theo **bucket configuration**, không phải user data. Tuy nhiên số buckets × số tổ hợp labels vẫn làm tăng series count. Nên hạn chế bucket boundaries và vùng đo có histogram; tránh bật percentile histogram cho tất cả thousands of dynamic meters.

### 12.3. Client-side percentiles vs aggregatable histogram

Một hệ có 12 pods có thể tính p99 riêng cho từng pod. **Trung bình 12 giá trị p99 không bằng p99 toàn cụm**. Với Prometheus classic histograms, có thể aggregate buckets theo `le` rồi dùng `histogram_quantile`; độ chính xác phụ thuộc buckets.

Client-side percentile summaries thường **không thể aggregate đúng quantile qua pods**. Chọn histogram phù hợp với SLO và source cost, không chỉ vì p99 dễ xem trên một instance.

### 12.4. Native histogram cần review theo backend

Native histograms có thể giảm một số overhead và hỗ trợ biểu diễn phân phối khác classic buckets, nhưng availability, schema, remote-write support và cost phụ thuộc Prometheus/OTel/backend version. **Không dùng cùng công thức nhân bucket classic để dự đoán native histogram series**, và không đổi sang native chỉ vì muốn giữ `cache_key` labels.

### 12.5. Khi không cần histogram

Counter hit/miss/evictions và gauge queue depth thường đủ để chẩn đoán loại vấn đề. Histogram chỉ nên áp dụng ở đường latency có SLO/alert cụ thể. Ví dụ:

```text
cache load latency (origin DB): histogram
cache API logical latency: histogram
total cache keys (estimated): gauge
cache hits/misses: counters
```

Ghi histogram riêng cho **từng key mỗi lần truy cập** là một chi phí không cân xứng so với lợi ích.

## 13. PromQL: đọc số liệu cache mà không cần nhãn từng key

Các truy vấn dưới đây giả sử bộ metrics **tự instrument** trong bài được export sang Prometheus bằng các tên:

```text
cache_lookup_total{cache_name,tier,operation,outcome}
cache_source_calls_total{dependency,reason,result}
cache_load_duration_seconds_bucket{cache_name,tier,result,le}
cache_load_duration_seconds_sum{cache_name,tier,result}
cache_load_duration_seconds_count{cache_name,tier,result}
```

**Xác minh tên metric và labels thực tế** trên hệ của bạn; exporter/Micrometer naming convention, unit conversion và auto-bindings có thể khác.

### 13.1. Cache lookup hit rate theo tier và region

```promql
sum by (cache_name, tier) (
  rate(cache_lookup_total{operation="get",outcome="hit"}[5m])
)
/
clamp_min(
  sum by (cache_name, tier) (
    rate(cache_lookup_total{operation="get",outcome=~"hit|miss"}[5m])
  ),
  1e-9
)
```

Tử số là hit lookups/s, mẫu số chỉ **hit+miss lookups/s**, không tính errors là misses. Nếu muốn KPI availability, đo cache errors riêng. Khi không có traffic, rate có thể không có series hoặc gần zero; **không kết luận 0% là cache hoạt động tệ**. Dashboard nên hiển thị cùng lookup RPS.

### 13.2. Cache miss QPS

```promql
sum by (cache_name, tier) (
  rate(cache_lookup_total{operation="get",outcome="miss"}[5m])
)
```

Đây là **lookup miss QPS**, không tự đồng nghĩa source DB QPS. L1 miss có thể được Redis L2 phục vụ; request có thể có coalescing, batching hoặc loader fan-out.

### 13.3. Redis lookup error rate

```promql
sum by (cache_name) (
  rate(cache_lookup_total{tier="redis",outcome="error"}[5m])
)
```

Nên hiển thị bên cạnh client command latency và nguồn errors. Một Redis timeout có thể xảy ra trước khi biết key tồn tại, vì vậy **không cộng timeout vào hit/miss tùy ý**.

### 13.4. Origin load calls/s

```promql
sum by (dependency, reason) (
  rate(cache_source_calls_total{result="success"}[5m])
)
```

Đo nguồn làm căn cứ tính **tải thực tế**. Nếu cache miss rate tăng nhưng origin QPS chưa tăng, có thể do single-flight/Redis L2; nếu origin QPS tăng nhiều hơn expected misses, xem retries, refresh và query fan-out.

### 13.5. p99 source load latency (classic histogram)

```promql
histogram_quantile(
  0.99,
  sum by (le, cache_name, tier) (
    rate(cache_load_duration_seconds_bucket[5m])
  )
)
```

**Lưu ý:**

- Chỉ có ý nghĩa nếu metric thật sự là classic histogram với `_bucket` và labels đó.
- Buckets phải tương thích để cộng qua pods.
- p99 là ước lượng từ phân phối buckets, không phải percentile chính xác tuyệt đối.
- Không cộng các p99 của pods với nhau.
- Nếu quan sát nhiều nhóm data class có SLO khác nhau, cần tách bằng labels **bounded** hoặc metric families thích hợp.

### 13.6. Error budget của loader

```promql
sum by (dependency) (
  rate(cache_source_calls_total{result="error"}[5m])
)
/
clamp_min(
  sum by (dependency) (
    rate(cache_source_calls_total{result=~"success|error"}[5m])
  ),
  1e-9
)
```

Alert nên có **minimum traffic threshold** để tránh nhiễu khi chỉ có 1 lỗi trên 2 requests. Có thể thêm một biểu thức check source RPS đủ lớn; ngưỡng do SLO/workload xác định.

## 14. PromQL: đo chính cardinality của metrics

Để phát hiện một metric family tăng đột ngột, đừng chỉ nhìn dashboard cache hit rate. Theo dõi số series và nguồn xuất chúng.

### 14.1. Đếm các series cache

```promql
count({__name__=~"cache_.*"})
```

Đây là số series đang có mẫu trong phạm vi dữ liệu của biểu thức truy vấn tại thời điểm evaluation, **không phải tổng số series lịch sử trong retention**. Nếu hệ có recording rules/renamed metrics hoặc khác prefix, cần điều chỉnh selector.

### 14.2. Tìm metric families lớn

```promql
topk(
  10,
  count by (__name__) ({__name__=~"cache_.*"})
)
```

Kết quả cho biết metric nào đang đóng góp nhiều series. Nó không nói nguyên nhân chính là label nào; cần drill down theo label/instance bằng truy vấn có kiểm soát, metadata API hoặc tính năng cardinality explorer của backend.

### 14.3. Đếm series theo cache region

```promql
count by (cache_name, tier) (cache_lookup_total)
```

Với contract chỉ có 3 outcomes × 1 operation × vài instances, count nên bị chặn bởi một upper bound dễ dự đoán. Nếu `cache_name` xuất hiện hàng nghìn values, khả năng cao instrumentation tạo region động.

### 14.4. Series theo instance và rollout

```promql
count by (instance) ({__name__=~"cache_.*"})
```

Lệnh này giúp tìm pods tạo nhiều series bất thường. Trong Kubernetes, labels `pod`/`instance`/`container` thường đến từ service discovery/scrape, nên ngay cả khi code Java không gắn chúng, số series vẫn nhân theo số instances. Pod restarts còn tạo **historical churn**.

### 14.5. Chỉ số của Prometheus TSDB

Với Prometheus tự quản lý, một số bản có:

```promql
prometheus_tsdb_head_series
```

Và các metrics head/ingest/scrape tương ứng. Đây là **TSDB head** của chính Prometheus, không chỉ cache metrics. Managed backend hoặc phiên bản khác có thể có tên/số liệu khác. Khi monitoring head series tăng, xem **metric contributors và ingest rate** trước khi quy kết một service.

### 14.6. Scrape samples sau relabel

Prometheus thường cung cấp các scrape metrics như:

```text
scrape_samples_scraped
scrape_samples_post_metric_relabeling
```

Chúng hữu ích để phát hiện target phát quá nhiều samples trên mỗi scrape và đo tác động của metric relabeling. Hãy nhớ rằng **metric relabel sau scrape** có thể giảm số samples ghi vào TSDB nhưng **không giảm số meters đã được tạo trong JVM** hay lượng response `/actuator/prometheus` trước khi filtering.

## 15. Tại sao query `topk` không sửa được cardinality ở nguồn?

Một lỗi suy luận thường gặp:

> “Chỉ cần dùng `topk(10,...)` trên metric per key, dashboard sẽ chỉ vẽ 10 đường; vậy chi phí đã nhỏ.”

Sai vì thứ tự:

```text
Application creates 200.000 per-key meters
  → SDK/registry stores meters
  → Prometheus scrapes samples
  → Backend ingests/indexes series
  → PromQL topk(10) chooses 10 for display
```

`topk` chỉ giới hạn **kết quả query**, không giới hạn những gì đã tạo/ingest. Muốn giảm chi phí cần **aggregate trước khi meter registration** hoặc thực hiện heavy-hitter tracking với bounded state và xuất các aggregate hữu ích.

### 15.1. Top-K labels cũng có churn

Nếu bạn xuất:

```text
cache_hot_key_hits{key="P42"}  12345
cache_hot_key_hits{key="P43"}  11901
...
```

và Top-K thay đổi theo mỗi phút, labels `key` trong series vẫn thay đổi liên tục; historical series có thể tăng mãi. Với dữ liệu nhạy cảm, keys còn có thể là ID khách hàng.

Một danh sách Top-K nên được **đưa vào artifact/log/analytics có retention và access policy riêng**, hoặc nếu bắt buộc xuất metric chỉ dùng **rank bucket/index với semantics rất rõ**, không giả rằng rank 1 giữa hai phút luôn là cùng key.

### 15.2. Sampled events và sketch

Nếu 1 triệu requests/phút, có thể:

- Sample một phần requests để phân tích key distribution.
- Dùng Count-Min Sketch để ước lượng frequencies với memory bounded.
- Dùng Space-Saving/Top-K giữ candidates và đếm hot keys.
- Cập nhật bounded table offline/streaming và trình bày dashboard có ACL.

**Đừng dùng sketch như một cơ chế authorization/rate limit chính xác khi nghiệp vụ đòi guarantee cứng.** Nó phù hợp quan sát phân phối và phát hiện heavy hitters, không phải nguồn sự thật về quyền.

### 15.3. Hạn chế log tất cả key access

Log mọi Redis GET cùng raw key có thể tạo hàng TB log và rò metadata. Giảm qua:

- Sampling theo fixed rate/trace-based policy.
- Tăng sampling khi một **bounded error class** xuất hiện.
- Đánh dấu hash/HMAC fingerprint khi cần correlation.
- TTL/retention và RBAC cho log storage.
- Không log credentials, raw queries hay PII.

Một tracing/logging system cũng cần **cardinality và ingest budgets**, nhưng các budgets đó được quản lý theo mô hình khác metric TSDB.

## 16. OpenTelemetry: attribute cardinality bắt đầu từ SDK

OpenTelemetry gọi nhãn của metric là **attributes**. Vấn đề vẫn vậy: một metric stream được phân biệt bởi tên/instrument, resource/scope và attribute sets theo mô hình SDK/backend. Gắn `cache.key`/`user.id` có số giá trị vô hạn sẽ tăng metric data points/series, dù không dùng Prometheus exporter trực tiếp.

### 16.1. Nguyên tắc

```text
metric attributes:
  cache.name = "productViews"
  cache.tier = "redis"
  cache.operation = "get"
  cache.result = "hit"

Không gắn:
  cache.key = "productView:v3:tenantA:P42"
  enduser.id = "..."
  trace_id = "..."
```

Trong OTel, tên semantic conventions và API giới hạn cardinality có thể thay theo phiên bản; **không giả định một attribute tên chính xác là chuẩn** nếu chưa kiểm tra SDK/semconv release đang dùng.

### 16.2. Views và attribute filtering

OTel SDK thường hỗ trợ **Views** hoặc cơ chế cấu hình để lọc/đổi tập metric attributes, aggregation và cardinality limit theo instrument. Mục tiêu:

```text
Before SDK aggregation/export:
  keep [cache.name,cache.tier,cache.operation,cache.result]
  drop [cache.key,user.id,request.id]
```

Đây là **pseudocode policy**, không phải Java API copy-paste cho mọi SDK version. Áp càng gần nguồn càng có lợi: nếu một raw key đã đi qua nhiều processors/exporters, các tầng trước vẫn có thể chịu memory/CPU dù backend cuối drop.

### 16.3. Cardinality limit có thể làm mất độ phân giải

Một SDK/backend có thể áp limit và đưa những label combinations vượt ngưỡng vào aggregate overflow hoặc drop data, tùy implementation. Điều này **bảo vệ hệ thống**, nhưng metrics có thể mất tính nhất quán với số requests thật. Không xem limit như giải pháp thay cho instrument labels đúng.

Khi dùng fallback/overflow, đo/alert **số series bị chặn hoặc overflow**; cách expose cụ thể phụ thuộc SDK/exporter.

### 16.4. Resource attributes cũng nhân series

`service.name`, `service.instance.id`, `k8s.pod.name`, `deployment.environment` thường được gắn qua OTel Resource hoặc collector, không phải từ cache code. Chúng vẫn phân mảnh series ở backend. Deployment nhiều pods và pod churn làm tăng cardinality/historical storage.

**Đừng thêm mọi resource attribute vào mọi metric query nếu không cần.** Các backend có thể gộp/aggregate theo mức service/region phù hợp, nhưng tính tổng cost dựa trên dữ liệu gửi thật.

### 16.5. Traces khác metric attributes

Một trace span có thể dùng ID duy nhất để liên kết request; đó không phải lý do gắn trace ID làm **metric attribute**. Nếu backend hỗ trợ exemplars liên kết samples với trace IDs, có thể drill down từ p99 metrics sang traces **mà không tạo một metric time series cho mỗi trace**, tùy exporter/backend support và sampling.

## 17. Làm sao điều tra một tenant hoặc user mà không gắn ID vào metric?

Một câu hỏi thường gặp:

> “Nếu không có `tenant_id` label, làm sao biết tenant A gây nhiều cache misses?”

Có thể quan sát ở nhiều mức, **không cần biến mọi tenant thành một time series vĩnh viễn**.

### 17.1. Mức một: metric theo nhóm nhỏ

```text
tenant_plan = free|business|enterprise
workload   = interactive|batch
data_class = catalog|search|profile
```

Chỉ thêm các nhãn này nếu tập giá trị **được kiểm soát**, số tổ hợp vẫn dưới budget và giúp ra quyết định. Nhóm plan không thay thế authorization/rate limit theo tenant; nó là **cohort** để hiểu xu hướng.

### 17.2. Mức hai: sampled logs/traces

Khi một region bị miss rate cao, on-call có thể mở một trace/log sample có:

```text
cache_name=productViews
tier=redis
outcome=miss
duration_ms=25
trace_id=<opaque correlation ID>
tenant_fingerprint=<HMAC fingerprint nếu cần>
```

Không gắn tenant fingerprint vào metric labels. Logs/traces vẫn cần access controls, sampling và retention vì HMAC fingerprint có thể cho phép liên kết các events về cùng tenant.

### 17.3. Mức ba: phân tích có mục tiêu và thời hạn

Nếu thực sự phải điều tra tenant cụ thể:

- Dùng một **ad hoc query** trên audit/analytics store có quyền truy cập phù hợp.
- Bật sampling/tracing có mục tiêu trong khoảng thời gian giới hạn, với phê duyệt và guardrails.
- Thu thập top-N tenant/keys trong **bounded table** hoặc file kết quả bảo mật, không persist từng ID thành metric.
- Xóa/giảm sampling khi điều tra xong.

Đừng âm thầm bật `tenant_id` label cho mọi request lâu dài chỉ vì một ca debug hiếm.

### 17.4. Per-tenant rate limiting khác per-tenant metrics

Một limiter có thể cần **mỗi tenant một trạng thái** để kiểm soát quota chính xác. Đó là operational state của limiter và có cardinality lớn theo nghiệp vụ. Metrics của limiter vẫn có thể aggregate:

```text
limit_decision_total{plan="business",result="rejected"}
```

Quyết định chính xác cho tenant được lưu ở store/limiter, không đồng nghĩa mọi tenant phải xuất thành Prometheus series.

### 17.5. Tính riêng quyền truy cập dữ liệu quan sát

Một raw cache key có thể tiết lộ:

- Account IDs, email, phone.
- Search query nhạy cảm.
- Document IDs, resource relationships.
- Session identifiers hoặc token components.
- Tenant existence và mức hoạt động.

Người được xem dashboard metrics không nhất thiết có quyền xem những dữ liệu này. Tránh tạo label từ chúng cũng là **privacy/security boundary**.

## 18. Nhiều tầng cache: lựa chọn mẫu số cho hit rate

Giả sử trong 60 giây có:

```text
1.000 logical product reads
L1 hits:                   700
L1 misses:                300
Trong 300 L1 misses:
  Redis L2 hits:           240
  Redis L2 misses:          60
Trong 60 L2 misses:
  Single-flight:           20 unique source loads
```

Các chỉ số:

\[
h_{L1} = \frac{700}{1000} = 70\%
\]

\[
h_{L2\mid L1miss} = \frac{240}{300} = 80\%
\]

\[
h_{\text{effective no-origin}} =
\frac{700+240}{1000} = 94\%
\]

Số unique source loads là `20`, không phải 60, nhờ gộp các misses. **Nếu 20 loads mỗi load lại truy vấn nhiều DB tables, actual SQL count vẫn có thể lớn hơn 20**.

### 18.1. Không cộng nhầm percentages

`70% + 80% = 150%` không có ý nghĩa vì mẫu số khác nhau. Phải tính có điều kiện hoặc dùng số events thật.

### 18.2. Tách request cache lookup khỏi refresh load

Một background refresher có thể chạy 100 source reads trong cùng phút mà không có request miss. Nếu metric chỉ đo `cache.miss`, bạn sẽ không giải thích được origin QPS tăng. Ghi:

```text
cache_source_calls_total{reason="on_demand",result="success"}
cache_source_calls_total{reason="warmup",result="success"}
cache_source_calls_total{reason="refresh",result="success"}
```

`reason` phải là enum cố định; không đưa `jobId`/`productId` vào.

### 18.3. Hit không có nghĩa đúng

Một entry cache có thể:

- Đã hết hard freshness.
- Sai tenant/locale.
- Có schema serializer cũ.
- Đã bị revoke quyền.
- Có sourceVersion thấp hơn DB.

Nên có các metrics:

```text
cache_payload_invalid_total{cache_name,reason}
cache_stale_reject_total{data_class,reason}
cache_authorization_recheck_total{result}
```

Tất cả reason/result cần **bounded enums**. Đừng gắn `sourceVersion` thô làm label: giá trị version liên tục tăng và có thể khác theo resource; dùng histogram/gauge/tổng mismatch theo class khi thích hợp.

### 18.4. p99 request khác p99 cache get

Một Redis GET mất 1ms không có nghĩa API mất 1ms. API có authentication, serializer, DB fallback, business logic, JSON response, network. Nên quan sát:

- API latency p95/p99.
- L1/Redis lookup latency.
- Origin load latency.
- Queue/connection wait.
- Deserialize/serialization errors.
- GC/CPU.

Từ đó mới biết cache có giảm latency end-to-end không.

## 19. Eviction và capacity: đo đúng thứ, đúng quy mô

### 19.1. Phân biệt eviction với expiration

Caffeine/Redis có eviction/expiration semantics khác nhau theo provider. Một entry có thể mất do TTL, size/weight pressure, manual invalidation hoặc Redis memory policy.

Nếu muốn ghi reason, định nghĩa tập nhỏ:

```text
reason = capacity|expired|manual|replaced|unknown
```

Nhưng không **bịa reason** khi provider không expose đúng. Nếu Caffeine stats chỉ có eviction counts trong một số trường hợp, metric `cause` không được lấy từ giả định.

### 19.2. Redis server evictions có phạm vi rộng hơn app cache

Redis `evicted_keys` có thể tăng vì tất cả keyspaces/users chung một server và maxmemory policy. Nó không chỉ rõ `productViews` region. Cần:

- Redis server memory/eviction trend.
- App cache namespace stats có nguồn tin đáng tin (nếu cần).
- Caffeine local eviction metrics per fixed cache region.
- Cache miss increase + origin QPS + latency tương quan.

Đừng `SCAN` hàng triệu keys mỗi 10 giây chỉ để đếm từng prefix và đưa từng key thành label; chính công cụ quan sát có thể gây thêm tải.

### 19.3. Gauge entry count

Một gauge tổng:

```text
cache_entries{cache_name="productViews",tier="l1"}  18000
```

khác hoàn toàn:

```text
cache_entry_exists{cache_key="P42"} 1
cache_entry_exists{cache_key="P43"} 1
...
```

Đếm entries có thể dùng `estimatedSize()` hoặc provider stats. Nếu một Redis region không có cheap count theo namespace, **không tự tạo một Redis SCAN toàn vùng cho mỗi scrape**; có thể dùng sampled/offline inventory.

### 19.4. Gauge lifecycle

Micrometer gauges có thể tham chiếu object theo cơ chế weak reference tùy binder/overload. Nếu gauge đăng ký trên một temporary object được GC, số đo có thể mất/NaN. Bind gauge tới **state object sống cùng service/cache**, một lần trong lifecycle, không tạo gauge theo mỗi request/key.

### 19.5. TTL expiration không làm giảm meter series ngay

Nếu metric per key đã được đăng ký, Caffeine/Redis evict key không thông báo tự động cho Micrometer để xóa time series. Việc meter tồn tại trong registry hoặc TSDB tiếp tục tạo chi phí. **Cache eviction policy không phải metric retention policy**.

## 20. Tạo ngân sách cardinality theo từng metric family

Một tổ chức có thể đặt ngưỡng trước khi merge instrumentation:

| Family | Budget labels | Upper bound minh họa |
| --- | --- | ---: |
| `cache.lookup` | 8 names × 2 tiers × 3 outcomes × 10 instances | 480 |
| `cache.load.duration` | 8 names × 2 tiers × 2 results × 10 instances × 14 classic series | 4.480 |
| `cache.source.calls` | 4 deps × 3 reasons × 2 outcomes × 10 instances | 240 |
| `cache.entries` | 8 names × 2 tiers × 10 instances | 160 |
| `cache.evictions` | 8 names × 3 causes × 10 instances | 240 |

Tổng upper bound minh họa:

```text
480 + 4480 + 240 + 160 + 240 = 5.600 series
```

**Không phải quota chung cho mọi system.** Số buckets, pods, labels từ exporter, additional environments/regions, unused combinations và retry/rollout churn đều ảnh hưởng số thật. Một family có thể không cần mọi tiers/causes; lược bỏ nếu không đúng semantics.

### 20.1. Budget phải áp vào tương lai

Tăng replicas từ 10 lên 40 có thể nhân số active series gần 4 lần. Thêm region thứ ba, cache region thứ chín hoặc histogram buckets mới đều làm budget thay đổi.

Cần đánh giá:

- Peak replica count, autoscaling và rolling overlap.
- Disaster recovery/failover có thể chạy hai regions đồng thời.
- Retention và series churn từ pod restarts.
- Histograms/summary variants sau thay đổi config.
- Remote-write metrics backend ingestion/egress quotas.

### 20.2. Metric per key thường phá budget bất kể provider

Ví dụ 50.000 unique keys cùng lúc với 480 series bounded:

```text
480 × 50.000 = 24.000.000 potential series
```

Ngay cả nếu chỉ 1% tổ hợp xảy ra, `240.000` series mới vẫn lớn hơn mục tiêu 480 của family. Đó là lý do **deny cache key labels ngay từ đầu** hữu hiệu hơn cố tối ưu query sau khi sự cố xảy ra.

### 20.3. Chi phí ingest ước lượng

Nếu một hệ có `10.000 active series` scrape mỗi 15 giây và mọi series đều được export trên mỗi scrape:

\[
\text{samples/s} \approx \frac{10.000}{15} \approx 667
\]

Nếu vô tình tăng lên `1.000.000 series`:

```text
1.000.000 / 15 ≈ 66.667 samples/s
```

Tỷ lệ tăng gần 100 lần. **Đây là ước lượng lý tưởng** chưa tính sparse metrics, failed scrapes, hist representations, compression, remote write retries và backend behavior. Công thức giúp đánh giá order of magnitude, không xác định chính xác hóa đơn.

### 20.4. Chỉ giới hạn số series tổng chưa đủ

Nên có:

- Budget theo service.
- Budget theo metric family.
- Ngưỡng số cache regions.
- Deny/allowlist high-cardinality labels.
- Alert cho sự thay đổi tỷ lệ series/ingest.
- Quy trình review histogram config và OTel Views.
- Owner cho exception/overrides.

Một hạn mức tổng quá rộng có thể che trường hợp một service tạo thêm hàng trăm nghìn series và đẩy metrics của services khác ra khỏi quota.

## 21. Governance: review nhãn như review API contract

Mỗi lần thêm metric cho cache, code review nên trả lời:

1. Metric phục vụ **quyết định vận hành nào**?
2. Loại metric là Counter/Gauge/Timer/Histogram nào?
3. **Danh sách nhãn đầy đủ** sau khi kết hợp code, SDK và scrape resource labels?
4. Mỗi label có **số giá trị tối đa** dự kiến bao nhiêu?
5. Các values có do user/key/exception/URL tự do điều khiển không?
6. Có thêm giá trị theo mỗi new deploy/replica/tenant?
7. Histogram có bao nhiêu buckets/series trên label set?
8. Khi thêm namespace/cluster có vượt budget không?
9. Có đưa thông tin nhạy cảm vào hệ quan sát không?
10. Nếu bỏ tag đó, dashboard vẫn trả lời được câu hỏi chính không?

### 21.1. Chủ sở hữu metric

Một metric hữu ích cần:

- **Owner** (service/team).
- Purpose và dashboard/alert consumer.
- Expected max label values.
- Retention và backend/ingest quota.
- Quy tắc đổi tên/schema và deprecation.
- Test chứng minh label cardinality nằm trong budget.

Nếu không ai dùng một metric và mỗi lần scrape vẫn tạo nhiều series, **xóa instrumentation** là một tối ưu hợp lý.

### 21.2. Static label enum vs dynamic string

Tốt:

```java
enum LoadFailureClass {
    TIMEOUT,
    DESERIALIZATION,
    SOURCE_UNAVAILABLE,
    SOURCE_REJECTED,
    OTHER
}
```

Không tốt:

```java
String label = exception.getMessage()
    + " for " + productId + " tenant " + tenantId;
```

Một enum type giúp hạn chế giá trị, nhưng chỉ đúng khi **mọi writers** tuân thủ. Nếu một call khác dùng `reason=Exception.toString()` trên cùng metric family, cardinality vẫn có thể bùng nổ.

### 21.3. Không build metrics trong hot-path bằng concatenation

```java
// ANTI-PATTERN:
String metric = "cache.hit." + cacheKey;
registry.counter(metric).increment();
```

Mỗi metric name mới có thể là một time series. Dùng fixed metric name và bounded tags, hoặc aggregate counter đã đăng ký khi bean khởi tạo.

### 21.4. Common labels không luôn miễn phí

`service.name` và `deployment.environment` thường là labels tốt. Nhưng thêm:

```text
git_sha=<mỗi build>
pod_uid=<mỗi restart>
image_digest=<mỗi rollout>
instance_id=<mỗi pod>
```

có thể làm churn đáng kể. Không phải tất cả đều sai: `instance` đôi khi cần để debug một pod; điều quan trọng là **tính tổng series/retention và chỉ giữ những chiều thật sự được dùng**.

### 21.5. Version label nên dùng theo mức phù hợp

`cache_schema_version` có thể chỉ nhận `v2|v3` trong rollout, hữu ích khi đo decode errors. Nhưng một label `record_source_version` tăng 1 với mỗi write có cardinality cực lớn. Phân biệt:

- **Schema version**: bounded, có lifecycle rõ.
- **Source/entity revision**: per-resource dynamic, không dùng làm metric label.
- **Deployment version**: có churn theo releases, cân nhắc trong dashboard/trace thay vì mọi metric.

### 21.6. Một metric dashboard có thể đọc từ nhiều nguồn

Nếu Actuator đã bind Caffeine stats, tự viết wrapper đo cùng lookups có thể **double count** nếu dashboards cộng cả hai. Chọn tên và semantics khác nhau:

```text
caffeine_cache_gets_total  → provider lookup stats
app_cache_lookup_total     → application wrapper
app_origin_load_total      → actual source reads
```

Tên thực tế phụ thuộc exporter. Ghi rõ mỗi metric có mẫu số/đường đo nào, không trộn các families vào một KPI chưa chuẩn hóa.

## 22. Unit test Micrometer: nhiều cache keys không tạo nhiều meters

Một regression test có thể phát hiện bug ngay trong CI **trước khi đưa high-cardinality labels vào Prometheus**.

### 22.1. Kiểm tra bounded metrics class

```java
package example.metrics;

import static org.junit.jupiter.api.Assertions.*;

import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

class CacheLookupMetricsTest {
    @Test
    void manyKeysMustNotCreatePerKeyMeters() {
        try (SimpleMeterRegistry registry = new SimpleMeterRegistry()) {
            CacheLookupMetrics metrics = new CacheLookupMetrics(registry);
            int before = registry.getMeters().size();

            for (int i = 0; i < 1_000; i++) {
                String simulatedCacheKey = "productView:P" + i;
                // Key dùng trong cache logic, không được truyền vào metrics.
                assertNotNull(simulatedCacheKey);
                metrics.record(CacheTier.L1, LookupOutcome.MISS);
            }

            int after = registry.getMeters().size();
            assertEquals(before, after);
            assertEquals(6, after); // 2 tiers × 3 outcomes trong ví dụ.
        }
    }
}
```

Test này không cần Redis/DB. Nó chứng minh wrapper `CacheLookupMetrics` đăng ký meters khi construct rồi reuse; **không chứng minh tất cả code paths khác trong app đều an toàn**.

### 22.2. Test filter cấm key tag

```java
import static org.junit.jupiter.api.Assertions.*;

import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.config.MeterFilter;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

@Test
void registryRejectsRawCacheKeyTag() {
    try (SimpleMeterRegistry registry = new SimpleMeterRegistry()) {
        registry.config().meterFilter(
            MeterFilter.deny(id ->
                id.getName().startsWith("cache.")
                    && id.getTag("cache_key") != null));

        registry.counter("cache.lookup",
            "cache_key", "productView:P42").increment();

        assertNull(registry.find("cache.lookup")
            .tag("cache_key", "productView:P42").counter());
    }
}
```

Đây là method minh họa có thể đưa vào một JUnit test class. **Một meter bị deny có thể trở thành no-op, nên không thấy series không đồng nghĩa instrumentation logic đã được sửa.** Ngoài test registry filter, cần test các expected aggregate counters vẫn được ghi.

### 22.3. Test expected tags tồn tại

```java
@Test
void expectedAggregateCounterIsStillAvailable() {
    try (SimpleMeterRegistry registry = new SimpleMeterRegistry()) {
        CacheLookupMetrics metrics = new CacheLookupMetrics(registry);
        metrics.record(CacheTier.REDIS, LookupOutcome.HIT);

        var counter = registry.find("cache.lookup")
            .tag("cache_name", "productViews")
            .tag("tier", "redis")
            .tag("outcome", "hit")
            .counter();

        assertNotNull(counter);
        assertEquals(1.0, counter.count(), 0.00001);
    }
}
```

Điều này giúp tránh cấu hình filter quá nghiêm khiến **cả metrics cần thiết cũng biến mất**.

### 22.4. Test không rò user/tenant/key trong Id

```java
@Test
void meterIdsDoNotContainDynamicIdentifiers() {
    try (SimpleMeterRegistry registry = new SimpleMeterRegistry()) {
        CacheLookupMetrics metrics = new CacheLookupMetrics(registry);
        metrics.record(CacheTier.L1, LookupOutcome.HIT);

        registry.getMeters().forEach(meter -> {
            var id = meter.getId();
            assertNull(id.getTag("cache_key"));
            assertNull(id.getTag("user_id"));
            assertNull(id.getTag("tenant_id"));
            assertNull(id.getTag("trace_id"));
            assertFalse(id.getName().contains("P42"));
        });
    }
}
```

**Cẩn thận:** Test chỉ kiểm tra những field names đã biết. Không cho một developer đổi tên `cache_key` thành `cache_key_hash` để lách; cần allowlist contract và code review.

### 22.5. Hạn chế số dynamic cache regions

Nếu một region factory tạo tên dựa trên tenant, hãy test:

```text
Generate 1.000 tenant IDs
Call cache manager lookup / metrics emission
Assert:
  cache region names vẫn thuộc allowlist
  metric series <= budget
  không tạo 1.000 native cache instances
```

Ở đây cần test cả **CacheManager lifecycle**, không chỉ registry: cache regions dynamic có thể gây memory leak ngay cả khi metrics đã bị deny.

## 23. Integration test: kiểm tra sau khi exporter gắn labels

`SimpleMeterRegistry` không biểu diễn tất cả biến đổi của Prometheus registry, Spring Actuator, OTel Collector và Kubernetes scrape labels.

### 23.1. Test với Spring Boot Actuator

Trong test integration:

1. Boot Spring context với cache config thật.
2. Tạo một cache region cố định.
3. Thực hiện 1.000 keys khác nhau qua Spring Cache/Redis/Caffeine.
4. Gọi metrics endpoint (nếu được bật trong test).
5. Đếm các dòng/series trong `/actuator/prometheus` theo cache metric family.
6. Assert không có `cache_key`, `tenant_id`, raw URI hoặc dynamic exception message.
7. Assert expected hit/miss/latency metrics vẫn xuất hiện.
8. So với ngân sách đã định cho một JVM; cộng fan-out dự kiến khi deploy nhiều pods.

Không mở management endpoint không cần thiết ra Internet chỉ để test; chạy trong môi trường có access controls.

### 23.2. Test một vòng rollout

```text
Old app version:
  cache regions = productViews,categoryViews
New app version:
  cache regions = productViews,categoryViews,publicSearch

Pods old+new chạy đồng thời 2 phiên bản
→ active series có thể tăng do hai deployments/pod labels
→ không được có 100.000 regions sinh theo resource ID
```

Số series thực trong rollout có thể tăng theo pod count, không chỉ số cache regions. Đừng phát alert mọi rollout hợp lệ; dùng budgets tính trước concurrency của rollout.

### 23.3. Test histogram multiplier

Cho một Timer/Histogram với labels bounded:

- Capture số `_bucket`, `_count`, `_sum` thực tế.
- Tính số series × replicas tối đa.
- Thử đổi buckets/config và đo difference.
- Xác minh PromQL `histogram_quantile` không bị gãy khi version rollout.

Không giả định 12 buckets từ code sẽ xuất ra đúng 12 dòng; có thể có thêm buckets hoặc exporter chọn representation khác.

### 23.4. Test label churn

Một test chạy:

```text
Time window 1: create cache keys K1..K10.000
Time window 2: expire/evict them
Time window 3: create keys K10.001..K20.000
```

Expected:

- Metric registry size gần như không đổi.
- Cache entry count/eviction counters thay đổi theo semantics.
- Không có 20.000 new series vì keys.
- Source QPS vẫn được instrument theo region/reason.

**TTL/eviction của cache không làm giảm metric series**, vì vậy test churn đặc biệt hữu ích để bắt instrumentations lén gọi `Counter.builder(...key...)`.

### 23.5. Không chạy load test cardinality không giới hạn trên production

Một test tạo 1 triệu keys/meter tags có thể tự làm chết registry/monitoring stack. Dùng giới hạn nhỏ có tính chứng minh (ví dụ 1.000 keys), assert series count invariant và test capacity thật trong môi trường cô lập được budget.

## 24. Detect high-cardinality ở code review và static checks

### 24.1. Tìm anti-pattern trong code

Các dấu hiệu cần xem:

```java
registry.counter(name, "key", key);
registry.timer(name, "userId", userId);
registry.gauge("cache.entry", Tags.of("cacheKey", key), entry);

span.setAttribute("cache.key", rawKey);
logger.info("Redis key={}", rawKey);
```

Trong snippets trên, hai dòng cuối là tracing/logging (không trực tiếp tạo metric series) nhưng vẫn có nguy cơ privacy/ingest. Chúng cần policy riêng chứ không bị đánh đồng là cùng một vấn đề TSDB.

### 24.2. Không chỉ dựa vào tên biến `key`

Một cache key có thể được gọi là:

```text
id, sku, search, account, path, filter,
requestHash, tokenHash, partition,
user, objectId, resourceId
```

Code review phải xem **nguồn và miền giá trị**, không chỉ grep tên `cache_key`. Trường `reason=exception.getClass().getSimpleName()` cũng có thể có nhiều values khi classpath/plugin ecosystem phức tạp; nếu muốn bounded, map về enum do ứng dụng định nghĩa.

### 24.3. Kiểm tra qua metric contract manifest

Một team có thể duy trì contract ở tài liệu/code config:

```yaml
metric: cache.lookup
type: counter
labels:
  cache_name: [productViews, categoryViews, publicSearch]
  tier: [l1, redis]
  operation: [get]
  outcome: [hit, miss, error]
forbidden:
  - cache_key
  - tenant_id
  - user_id
  - trace_id
  - exception_message
```

Đây là **ví dụ cấu trúc contract trong bài học**, không phải tệp cần tạo và không phải schema chuẩn bắt buộc của Micrometer. CI có thể so tập metric IDs export được với allowlist, rồi báo diff khi có label không được phê duyệt.

### 24.4. Khi metric không có owner

Metrics không còn consumer/alert có thể gây storage cost vô ích. Một quá trình review định kỳ nên rà:

- Series/ingest cost theo service và metric name.
- Dashboard/alerts thực sự dùng metrics nào.
- High-cardinality labels mới.
- Metric bị deny/overflow và dữ liệu mất.
- Retention phù hợp với SLO cần truy vấn.

Giảm metric families không cần thiết là một giải pháp hữu hiệu bên cạnh chuẩn hóa labels.

## 25. Thiết kế dashboard vừa đủ để xử lý sự cố cache

Một dashboard tốt không cần từng Redis key. Nên tập trung vào luồng **request → L1 → Redis → source → response**, kết hợp metrics chất lượng dữ liệu.

### 25.1. Một dashboard gồm các nhóm chính

| Nhóm | Chỉ số | Điều tra khi bất thường |
| --- | --- | --- |
| Traffic | Request RPS, p50/p95/p99, error rate | API đang bị ảnh hưởng không? |
| Cache effectiveness | L1 hit %, Redis conditional hit %, overall source avoidance | Cache miss ở tầng nào? |
| Cache dependency | Redis command latency/timeouts/reconnect | L2 có khả dụng không? |
| Source protection | Origin reads/s, pool wait, query p99, rejects | Cache misses có đè nguồn không? |
| Capacity | Caffeine estimated entries, Redis memory/evictions | Eviction/thrashing? |
| Freshness | Stale rejects, invalidation lag, version mismatch | Value đúng không? |
| Refresh/warm | Queue, inflight, rejected tasks, warm progress | Background work có gây load? |
| Telemetry health | Active cache series, samples/s, scrape duration/errors | Dashboard có tự gây sự cố? |

**Ưu tiên** những panel có thể dẫn đến hành động cụ thể: tăng source budget có kiểm soát, sửa TTL/eviction, rollback serializer, hạ warm-up, hoặc vô hiệu hóa một instrumentation tag gây cardinality explosion.

### 25.2. Không vẽ một line cho từng key

Dashboard hiển thị 100.000 keys vừa khó đọc vừa nặng. Thay bằng:

- Một đường cho mỗi **cache region**.
- Một đường cho mỗi **tier**.
- Các nhóm outcome/error bounded.
- Top-N cache regions theo origin load/evictions.
- Drill-down sang sampled trace/log hoặc heavy-hitter report khi cần.

### 25.3. SLO alert không chỉ dựa trên hit rate

Hit rate giảm chưa chắc là sự cố nếu source vẫn khỏe và API latency trong SLO. Ngược lại, hit rate 99% vẫn có thể che một số cache misses đắt tiền làm p99 tăng.

Một alert thực tế nên dựa vào kết hợp:

```text
API p99 > target
AND
(origin_read_calls tăng OR Redis timeouts tăng)
AND
traffic đủ lớn để metric có ý nghĩa
```

Đây là **logic gợi ý**, không phải alert expression production. Cần burn rate/error budget policy, cửa sổ và thresholds của từng API.

### 25.4. Alert riêng cho cardinality

Một test rule minh họa khi service job có định danh ổn định:

```promql
count({job="data-caching",__name__=~"cache_.*"}) > 6000
```

Threshold 6.000 là **ví dụ dựa trên budget ở phần 20**, không phải ngưỡng hợp lệ cho mọi deployment. Cần tính pod/region growth và scrape scope. Nếu metrics không mang `job="data-caching"`, selector phải đổi theo source thực.

Ngoài threshold tuyệt đối, cảnh báo **tốc độ tăng series** hoặc samples/s cũng hữu ích. Một lượng series tăng theo mỗi phút sau rollout có thể báo trước sự cố dù chưa chạm hard quota.

### 25.5. Alert telemetry health khác alert cache health

`up == 0` hoặc scraper errors có thể làm dashboard cache không còn dữ liệu. **Không suy “không có errors metrics” nghĩa API đang khỏe** khi toàn bộ metrics pipeline lỗi. Có thể cần heartbeat/independent service checks và alerts cho telemetry ingestion.

## 26. Khi cardinality explosion xảy ra: runbook 12 bước

**Bước 1 — Xác nhận triệu chứng.** Metrics/backend CPU, memory, active series, scrape samples, query latency và remote-write queues tăng? Cache API có bị ảnh hưởng hay chỉ telemetry?

**Bước 2 — Khoanh vùng metric family.** Query count theo `__name__`, cache region/tier/instance. Tìm family nào tăng sau release hoặc feature flag.

**Bước 3 — Tìm label nguyên nhân.** Kiểm tra `cache_key`, `user_id`, `tenant_id`, raw URI, `request_id`, `exception_message`, dynamic `cache_name` hoặc per-key metric name.

**Bước 4 — Đánh giá dữ liệu nhạy cảm.** Có token/PII/resource IDs bị lộ vào metrics backend không? Nếu có, kết hợp security/privacy incident process và giới hạn quyền truy cập.

**Bước 5 — Dừng phát sinh nhãn mới tại nguồn.** Tắt custom metric instrumentation bằng feature flag khi có, sửa code/rollback **phần instrumentation**, không tự `FLUSHALL` Redis hay thay cache keys cần thiết.

**Bước 6 — Bảo vệ backend quan sát.** Nếu cần emergency relief, dùng metric relabel/filter để **drop các families nguy hiểm trước ingestion**; hiểu rằng đó chỉ là mitigation downstream và có thể mất metric. Không nhầm `labeldrop` hàng loạt với sửa instrumentation.

**Bước 7 — Giữ metrics tối thiểu.** Ưu tiên API availability/latency, Redis errors và source QPS; nếu drop toàn bộ cache metrics, sẽ khó xử lý cache outage đang diễn ra.

**Bước 8 — Kiểm tra application memory.** Micrometer registry đã đăng ký nhiều meters có thể còn dùng heap dù Prometheus drop ở scrape; fix code rồi rollout/restart pods **có kiểm soát**, tránh làm lạnh tất cả Caffeine caches cùng lúc.

**Bước 9 — Xác minh số series ổn định.** Meters mới không tiếp tục tăng theo keys. Scrape samples, TSDB head và remote-write buffers giảm/ổn định theo đặc tính backend.

**Bước 10 — Hiểu retention.** Series đã ingest có thể còn trong historical storage cho tới retention/compaction; fix source **không xóa ngay** dữ liệu quá khứ. Không tự xóa TSDB/WAL để “dọn metric” nếu chưa có runbook backup và đánh giá mất observability.

**Bước 11 — Bổ sung test và budget.** Pre-register bounded meters, enforce labels allowlist/denylist, CI test 1.000 keys, alert per-service series growth.

**Bước 12 — Postmortem.** Ghi release/metric owner, số series/ingest peak, chi phí, khả năng nhìn thấy cache errors trong sự cố và hành động cải thiện.

### 26.1. Emergency metric drop có giới hạn

Trong Prometheus, một cấu hình `metric_relabel_configs` có thể drop samples matching một metric family trước khi ghi vào TSDB. Nhưng:

- Targets vẫn phải scrape endpoint (network và process cost còn).
- JVM vẫn đã tạo meters/labels; memory/CPU ở ứng dụng còn.
- Các aggregate metric families bị drop cũng mất trên dashboards.
- Việc drop theo regex phải review kỹ để không xóa cả các health metrics cần thiết.
- Với remote managed collectors, filtering stage có thể xảy ra sau một số khâu đã tính phí ingest.

**Giải pháp bền vững là sửa metric labels trước khi meter được tạo**, không chỉ lọc cuối pipeline.

### 26.2. Vì sao không restart toàn bộ pods ngay?

Restart đồng loạt có thể:

- Tạm giảm registry size, nhưng code cũ sẽ tái tạo per-key series.
- Làm Caffeine L1 lạnh trên mọi pod.
- Tăng Redis/DB QPS và cache stampede.
- Làm uptime tệ hơn sự cố metrics ban đầu.

Hãy hotfix/drop emitted high-cardinality instrumentation, rồi rollout staggered theo source capacity.

### 26.3. Nếu high cardinality xuất hiện trong labels khác

Có thể app không gắn `cache_key` nhưng một global HTTP interceptor gắn raw URI, hoặc tracing-to-metrics processor tự xuất `span.name` động. Cần xem **toàn pipeline**:

```text
Application instrumentation
  → Micrometer/OTel SDK
  → exporter
  → Collector/processors
  → Prometheus scrape/remote write
  → TSDB and dashboards
```

Chặn label đúng tầng phát sinh; không chỉ sửa một Redis wrapper rồi ngạc nhiên vì series vẫn tăng.

## 27. Tình huống định lượng: ứng dụng 20 JVMs và nhãn per-key

Giả sử một service có:

```text
20 JVMs (pods)
6 fixed cache regions
2 cache tiers
3 outcomes
Unique keys observed per pod in 1 hour = 50.000
Scrape interval = 15 seconds
```

### 27.1. Metric đúng: không có key label

Upper bound cho một counter family:

```text
20 × 6 × 2 × 3 = 720 series
```

Ở trạng thái steady state, nếu mọi series đều có sample mỗi scrape:

```text
720 / 15 ≈ 48 samples/s
```

### 27.2. Metric sai: thêm cache_key

Upper-bound thô:

```text
20 × 6 × 2 × 3 × 50.000
= 36.000.000 potential series
```

Thực tế số keys được chia theo region, tier, outcome và pod; không phải mọi key nằm trên tất cả các combinations. Do vậy **36 triệu là upper bound mô tả nguy cơ, không phải phép đo**. Ngay cả 1% là 360.000 series, đã vượt xa 720.

Nếu là classic histogram có 14 series trên một label set và cùng combination, upper-bound có thể còn nhân 14. Không nên cố vận hành một histogram per-key chỉ vì có backend monitoring nhiều tài nguyên.

### 27.3. Churn qua thời gian

Giả sử mỗi giờ một pod thấy 50.000 unique keys phần lớn mới. Redis key TTL 5 phút nhưng metrics series không tự mất khi key hết hạn. Trong 24 giờ:

```text
50.000 × 24 = 1.200.000 unique key-observations/pod
```

Đây là số **giả định không lặp**; thực tế có overlap. Nhưng nó cho thấy vì sao chỉ nhìn current Redis key count vài nghìn là không thể suy ra historical metric cardinality vài nghìn.

### 27.4. Sửa đúng

Thay vì:

```text
cache_lookup_total{cache_key="productView:v3:tenantA:P42"}
```

Sử dụng:

```text
cache_lookup_total{
  cache_name="productViews",
  tier="redis",
  outcome="miss"
}
```

Muốn biết P42 có hot hay không, dùng **sampling logs/traces/top-K** có budget và quyền truy cập phù hợp; không yêu cầu mọi hit của P42 thành một series lâu dài.

### 27.5. Điểm đặc biệt của cache phân tán

Redis L2 có thể là một cluster chung, Caffeine L1 mỗi pod riêng. Một key cực hot có thể:

- Hit Caffeine trên 20 pods và gần như không gọi Redis.
- Khi rollout lạnh, đồng thời miss L1 rồi gọi Redis.
- Khi Redis failover, cùng miss và đẩy xuống DB.

Các metrics **theo tier** và source QPS mô tả các sự kiện này tốt hơn metric cho từng key. Top-K report có thể giúp tìm một hot key cụ thể khi cần.

## 28. Bài thực hành: thiết kế observability cho cache ba tầng

### 28.1. Bối cảnh

Một API Spring Boot phục vụ:

```text
GET /products/{productId}
GET /search?query=...&page=...
GET /users/me/preferences
```

Kiến trúc:

```text
Spring Security / controllers
  → Spring Cache / application service
  → Caffeine L1 trong từng JVM
  → Redis L2 chung
  → PostgreSQL / external API nguồn
```

Cụm có 10 pods ban đầu, autoscale tối đa 40 pods. Product IDs và search queries có cardinality rất lớn. `tenantId` và `userId` là dữ liệu nhạy cảm, không được đưa vào nhãn metrics.

Yêu cầu:

- Đo hit/miss/error per tier mà không ghi từng key.
- Đo source loads và p99.
- Đo Caffeine estimated entries và Redis server memory.
- Phát hiện eviction, timeout, invalidation lag và stale rejects.
- Có các truy vấn PromQL có thể tổng hợp giữa pods.
- Giữ active series dưới budget hợp lý đã được thống nhất.

### 28.2. Phân chia cache regions

Giữ tên regions cố định:

```text
productViews
publicSearch
userPreferences
```

Mỗi region có keys khác nhau:

```text
productViews:
  tenant|product|locale|schema_version

publicSearch:
  tenant|canonical_query_hash|filters|page

userPreferences:
  trusted_subject_id|preference_version
```

Các keys cần đủ thông tin để cache đúng, nhưng **không được dùng key string làm label**. Với `userPreferences`, authorization/user scope cần được enforce dù cache hit.

### 28.3. Hợp đồng labels

Người học hãy thiết kế:

```text
cache.lookup
  cache_name = {productViews, publicSearch, userPreferences}
  tier       = {l1, redis}
  operation  = {get}
  outcome    = {hit, miss, error}

cache.source.calls
  dependency = {catalog-db, preferences-db, search-service}
  reason     = {on_demand, refresh, warmup}
  result     = {success, error}

cache.stale.reject
  data_class = {catalog, search, preferences}
  reason     = {expired, version, scope}
```

Đây là **bài tập contract**, không mặc định mọi region dùng cả hai tiers hay mọi reason có thể xảy ra. Cần loại unused combinations khi tính budget thật.

### 28.4. Các bước thực hành

1. Tạo ba `CacheRegion` values cố định, không tạo region theo tenant.
2. Instrument cache lookup bằng Micrometer counters đã đăng ký một lần.
3. Bật Caffeine `recordStats()` và kiểm tra bind metrics theo provider.
4. Instrument Redis GET hit/miss/error, không dùng raw key làm label.
5. Thêm Timer cho origin loads với cache region/dependency cố định.
6. Thêm `MeterFilter` deny các tags `cache_key`, `tenant_id`, `user_id` và `exception_message` cho cache metric families.
7. Viết unit test 1.000 unique keys không làm số meters tăng.
8. Chạy integration test Spring context và đo exported series count.
9. Giả lập Redis timeout: cache outcome error tăng, source fallback và API p99 được đo tách.
10. Giả lập Caffeine expiry: L1 miss tăng nhưng Redis L2 có thể hit.
11. Giả lập một Redis warm-up job: origin reason `warmup` tăng, không bị đếm là user cache misses.
12. Thử bật histogram theo cache region và tính series multiplier thật.
13. Test rollover 10 → 40 pods trong môi trường kiểm soát, so budget.
14. Viết PromQL hit rate theo tier và p99 source load.
15. Tạo một trace sample cho request P42 và chứng minh cache key không trở thành metric label.
16. Tạo báo cáo top-K synthetic keys bằng bounded analysis, không xuất per-key counters.
17. Viết một dashboard có các alerts về source QPS, Redis errors và cardinality.
18. Viết runbook tắt instrumentation tag sai mà không restart mọi pods đồng loạt.

### 28.5. Bảng nghiệm thu

| Tiêu chí | Kết quả mong đợi |
| --- | --- |
| Cache key correctness | Chứa đúng tenant/resource/query context |
| Metric identity | Không có `cache_key`/`user_id`/`tenant_id` dynamic |
| Fixed regions | Không tăng khi thêm 1.000 users/keys |
| L1 vs L2 | Hit/miss phân biệt theo tier |
| Logical read | Có mẫu số riêng cho requests |
| Source calls | Phân biệt on-demand/refresh/warmup |
| Timer | p99 tổng hợp được theo bounded labels |
| Caffeine metrics | Stats hợp lệ và không auto-bind trùng |
| Redis metrics | Không nhầm server-wide hits với app hits |
| Cardinality | Dưới budget qua cold start, churn và rollout |
| Fault injection | Redis timeout ghi error, không giả miss |
| Privacy | Không token/PII/raw keys trong metrics/logs trái policy |
| Top-K | Có bộ nhớ/retention bounded, không tạo per-key series |
| Kill switch | Có đường dừng instrumentation bất thường |
| Dashboards | Có SLO và data correctness indicators |

### 28.6. Mẫu báo cáo

```text
Service: DATA_CACHING / product service
Metrics backend: ...
Scrape interval: ... seconds
Replicas min/max: ... / ...

Metric family budget:
  cache.lookup: ... series
  cache.load.duration: ... series
  cache.source.calls: ... series
  cache.entries: ... series
  total expected peak: ...

Observed with 1.000 different keys:
  before meters: ...
  after meters: ...
  unexpected labels: ...

Observed 10 -> 40 replicas:
  series count: ...
  ingest samples/s: ...
  TSDB head memory / collector memory: ...

Cache behavior:
  L1 hit rate: ...
  Redis conditional hit rate: ...
  effective source avoidance: ...
  origin reads/s: ...
  API p99: ...

Security & correctness:
  stale reject rate: ...
  authorization check on cache hit: ...
  raw key/PII label leak: ...
```

Không điền các số này bằng giả định trong báo cáo production. Cần instrument đúng và đo trên workload đại diện. Một test chỉ có 1.000 keys là regression check cho bounded metrics, không đủ để capacity-plan toàn hệ theo số bytes/series.

## 29. Ma trận kiểm thử cardinality và tính đúng đắn của metrics

| Thử nghiệm | Dữ liệu/thao tác | Kỳ vọng |
| --- | --- | --- |
| Cùng key lặp | 10.000 cache hits P42 | Counter tăng, series count không đổi |
| Nhiều keys khác nhau | 10.000 unique product keys | Series count không tăng theo keys |
| 1.000 tenants | Tạo 1.000 keys theo tenant | Không có tenantId trong metric labels |
| User-specific cache | Mỗi user có preference key | Cache region vẫn cố định |
| Dynamic region attempt | `cacheName=user-123` | Contract/filter/test phát hiện |
| Search queries | Query text tự do | Không raw query làm label |
| Exception detail | Message chứa key/URL | Map về bounded reason enum |
| Redis timeout | Client GET throws | Outcome error, không miss |
| L1 miss/L2 hit | Hai lookups, không source | Tách tier, không double count |
| L1 miss/L2 miss | Source single-flight | Origin calls có thể ít hơn misses |
| Warm-up | Background read source | Reason warmup, không giả logical user miss |
| Eviction Caffeine | Maximum size pressure | Eviction/count theo provider semantics |
| Redis memory pressure | Server evicted_keys tăng | Không quy hết cho một app region |
| Serializer invalid | Payload hỏng | Invalid counter bounded, không theo offending key |
| TTL churn | Key expiry & refill | Cache stats đổi, meters không tăng |
| SourceVersion thay đổi | Các resources có revisions mới | Không tạo label theo sourceVersion |
| Cache schema v2/v3 | Mixed deployments | Version label bounded nếu dùng |
| User logs | One offending key | Log redaction/retention, không metric key |
| Top-K change | Hot keys thay mỗi phút | Không tạo historical per-key series |
| 40 pod autoscale | Service instances tăng | Series budget dự kiến theo replicas |
| Pod restart | Instance IDs đổi | Historical churn được quan sát |
| Histogram buckets | Thay boundary config | Series count được tính lại |
| Metric name from key | Sinh động tên metric | Test/static review phát hiện |
| Per-key gauge | Register mỗi entry | Meter registry cap/test reject |
| Filter overbroad | Deny all cache metrics | Aggregate metrics test thất bại |
| MeterFilter ceiling | Region thứ 13 vượt policy | Deny/alert theo contract |
| OTel Views | Drop dynamic attributes | Sau SDK aggregation không per-key datapoints |
| Scrape relabel | Drop family downstream | Biết JVM registry vẫn còn meters |
| Untrusted tag input | Exception/query string | Không có unbounded label values |
| Sensitive IDs | User ID/token trong cache key | Không xuất vào metrics/trace trái policy |
| Exporter version upgrade | Metric names/buckets đổi | Dashboards/PromQL được kiểm chứng |
| Backend outage | Scrape/remote-write lỗi | Alert telemetry health riêng |

### 29.1. Không coi “giảm series” là đủ nếu đo sai

Một ứng dụng có thể giảm series từ 100.000 xuống 100 bằng cách bỏ sạch labels, nhưng rồi không biết Redis hay Caffeine đang lỗi. Cần giữ các dimensions thật sự hữu ích:

```text
cache region
tier
operation
outcome/error class
dependency
```

**Mục tiêu là cardinality có thể dự đoán, không phải càng ít labels càng tốt bất kể thông tin mất đi.**

### 29.2. Tối ưu telemetry không được làm sai business cache key

Giảm labels không có nghĩa bỏ tenant/resource khỏi cache key. Một key thiếu tenant có thể tiết kiệm Redis storage/metrics nhưng gây **cross-tenant leakage** nghiêm trọng. Giữ cache key đúng theo data domain; chỉ tổng hợp metric dimensions.

### 29.3. Lỗi metric không được chặn API nghiệp vụ

Nếu metrics SDK từ chối tạo meter do vượt limit, code không nên làm request `GET /product` thất bại chỉ vì metric bị deny. Instrumentation phải là side effect kiểm soát, không được làm thay đổi business result; tuy nhiên phải có **telemetry health signals** để biết đang bị mất dữ liệu đo.

## 30. Những sai lầm thường gặp

**Sai lầm 1: “Thêm cache key vào label giúp hiểu cache nên luôn tốt.”** Mỗi key tạo một label value mới và có thể làm time series tăng vượt budget.

**Sai lầm 2: “Prometheus chỉ hiển thị top 10 series nên ingest cũng chỉ 10.”** `topk` chạy sau khi các series đã tạo và ingest.

**Sai lầm 3: “Tạo metric name cho từng key sẽ tốt hơn tag từng key.”** Đó vẫn là high-cardinality metrics dưới hình thức khác.

**Sai lầm 4: “Hash cache key sẽ giảm cardinality.”** Hash một-một vẫn có gần bằng số unique keys, chỉ đổi dạng hiển thị.

**Sai lầm 5: “User ID ít hơn key ID nên an toàn.”** Có thể vẫn là hàng trăm nghìn user IDs và là dữ liệu nhạy cảm.

**Sai lầm 6: “Tenant ID là label luôn bounded.”** Số tenants có thể tăng liên tục; dùng cohort/tier đã kiểm soát nếu có ích.

**Sai lầm 7: “`cache_name` không bao giờ high-cardinality.”** Nếu cache name được tạo theo user/tenant/query, nó cũng vô hạn.

**Sai lầm 8: “Key TTL 30 giây nên metric per key tự hết sau 30 giây.”** Cache expiration không xóa meter registry hoặc historical TSDB series.

**Sai lầm 9: “Dùng `Counter.builder(...).register` mỗi lần request luôn reuse một series.”** Chỉ reuse nếu metric name và toàn bộ labels giống nhau; mỗi key mới tạo meter mới.

**Sai lầm 10: “Caffeine `recordStats` trả từng key nên dễ vẽ per key.”** Stats cache-level hỗ trợ aggregate, không cần per-key metric.

**Sai lầm 11: “Caffeine `estimatedSize` là byte memory size.”** Nó ước tính entry count; muốn bytes cần nguồn đo khác.

**Sai lầm 12: “Hit của Redis server chính là logical app hit.”** Redis keyspace counters là server-wide và không tính Caffeine L1.

**Sai lầm 13: “Nếu L1 miss 300 và L2 hit 240, hit rate toàn hệ là cộng hai percentages.”** Phải chọn mẫu số logical requests và conditional hits.

**Sai lầm 14: “Redis timeout nên được đếm là miss.”** Timeout là error, có thể tạo fallback/retry và source overload.

**Sai lầm 15: “Một lần source load là một cache miss.”** Single-flight/batching/refresh có thể làm nguồn gọi khác số misses.

**Sai lầm 16: “`exception.getMessage()` là error reason tốt.”** Message có key/URL/IDs và số giá trị không giới hạn; dùng enum.

**Sai lầm 17: “HTTP URI nguyên bản là nhãn hữu ích.”** Raw path có IDs/query parameters; dùng route template hoặc bounded route class.

**Sai lầm 18: “Thêm trace ID vào metric để drill-down.”** Trace ID là định danh unique, làm một series theo request; dùng traces/exemplars nếu backend hỗ trợ.

**Sai lầm 19: “Metric filter deny tự chuyển mọi key tags thành aggregate.”** Filter có thể bỏ hẳn meter, làm dashboard thiếu dữ liệu.

**Sai lầm 20: “Giới hạn cache_name 12 values sẽ xóa 12.000 meters cũ.”** Giới hạn đăng ký tương lai không tự cleanup registry/historical TSDB.

**Sai lầm 21: “Drop nhãn ở Prometheus sau scrape sửa toàn bộ cost.”** JVM và scrape payload vẫn tạo chi phí; các dimensions còn lại cũng có thể bùng nổ.

**Sai lầm 22: “Dùng `labeldrop` per-key ở cuối pipeline chắc an toàn.”** Có thể gây series collisions/duplicate samples và không giảm chi phí upstream; nên sửa tại instrumentation.

**Sai lầm 23: “Histograms chỉ có một series cho mỗi label set.”** Classic histograms có buckets, sum và count; phải tính multiplier.

**Sai lầm 24: “Trung bình p99 của 20 pods = p99 toàn cụm.”** Percentiles không cộng gộp tuyến tính; dùng aggregatable histogram nếu phù hợp.

**Sai lầm 25: “Mọi native histogram dùng đúng số series như classic buckets.”** Representation/backend support khác nhau; đo thực tế.

**Sai lầm 26: “Metric không gắn instance nên autoscaling không ảnh hưởng series.”** Scrape/resource labels từ infrastructure vẫn có thể tạo series theo pods.

**Sai lầm 27: “Restart pod sẽ xóa toàn bộ series lịch sử ngay.”** Historical series còn theo retention; restart còn tạo pod ID churn.

**Sai lầm 28: “Restart mọi pods là cách chữa metrics bùng nổ tốt.”** Nếu code chưa sửa, meters tái tạo và Caffeine cold có thể gây source stampede.

**Sai lầm 29: “Chỉ cần series cap tổng là không cần owner.”** Một service có thể tiêu hết quota, gây mất observability của services khác.

**Sai lầm 30: “Không thấy lỗi cache nghĩa hệ thống khỏe.”** Metrics pipeline có thể bị drop hoặc scrape thất bại; cần telemetry health.

**Sai lầm 31: “Thêm một field như sourceVersion vào label không đáng kể.”** Version biến thiên theo entity/write, có thể có hàng triệu values.

**Sai lầm 32: “Đưa cache key vào trace/log luôn an toàn vì không phải Prometheus.”** Raw key có thể chứa PII/tokens và logs/traces cũng tốn ingest/storage.

**Sai lầm 33: “Top-K keys trong metric labels luôn bounded theo 10.”** Danh sách keys thay đổi qua thời gian tạo historical churn và rò metadata.

**Sai lầm 34: “Chọn rank=1,2,3 cho Top-K metrics luôn rõ nghĩa.”** Nếu rank thay key theo phút, cùng một series có thể đại diện các keys khác nhau, làm metric semantics khó hiểu.

**Sai lầm 35: “Không cần test cardinality vì chỉ có vài cache keys trên dev.”** Production có high cardinality do user/tenant/query và rollout pods; phải test nhiều unique keys.

**Sai lầm 36: “Một `MeterFilter` kiểm soát mọi backend instrumentations.”** Còn OTel SDK/collector, auto-instrumentation, external exporters và resource labels.

**Sai lầm 37: “Cứ thêm mọi tag nhỏ sẽ vẫn ít series.”** Tích số nhiều dimensions bounded có thể rất lớn.

**Sai lầm 38: “Hiển thị một chart trên mỗi tenant giúp quản trị dễ hơn.”** Có thể không đọc nổi và vi phạm privacy; cohort/analytics có kiểm soát phù hợp hơn.

**Sai lầm 39: “Hit rate 99% nghĩa cache dữ liệu đúng.”** Stale ALLOW, sai tenant/version và schema mismatch là các chiều tính đúng đắn riêng.

**Sai lầm 40: “Tối ưu metrics bằng cách xóa tenant khỏi cache key.”** Cache key đúng phải giữ scope; chỉ metric labels cần được aggregate.

## 31. Câu hỏi tự kiểm tra

**Câu 1.** Một time series Prometheus được phân biệt bởi những yếu tố nào?

*Đáp án gợi ý:* Metric name và toàn bộ tập labels/values; mỗi tổ hợp khác có thể tạo một series khác.

**Câu 2.** Vì sao `cache_key` thường có cardinality cao?

*Đáp án gợi ý:* Chứa IDs, query params, tenant/user/resource contexts với nhiều tổ hợp khác nhau và thay đổi liên tục.

**Câu 3.** Cache key và metric label nên khác nhau ở mục tiêu nào?

*Đáp án gợi ý:* Cache key phân biệt chính xác dữ liệu; metric label tổng hợp theo dimensions bounded có ích vận hành.

**Câu 4.** Với 8 regions, 2 tiers, 3 operations, 3 outcomes, 10 pods, upper bound label combinations là bao nhiêu?

*Đáp án gợi ý:* 8×2×3×3×10 = 1.440; đây là upper bound, không phải series thực chắc chắn.

**Câu 5.** Thêm 200.000 unique cache keys vào câu 4 có thể làm upper bound lên bao nhiêu?

*Đáp án gợi ý:* 288 triệu potential series, cho thấy nguy cơ của per-key label.

**Câu 6.** Vì sao hash raw key không giải quyết cardinality?

*Đáp án gợi ý:* Mỗi key thường vẫn ánh xạ đến một hash khác; số unique label values không giảm đáng kể.

**Câu 7.** Những nhãn nào nên tránh trong cache metrics?

*Đáp án gợi ý:* Raw cache_key, user_id, tenant_id, session/trace/request IDs, query text, resource IDs và dynamic exception message.

**Câu 8.** Một tập labels phù hợp cho cache lookup là gì?

*Đáp án gợi ý:* `cache_name` cố định, `tier`, `operation` và `outcome` enums bounded.

**Câu 9.** Nếu `cache_name` được nối với tenantId, điều gì xảy ra?

*Đáp án gợi ý:* `cache_name` tự trở thành high-cardinality label và có thể tạo nhiều native cache instances.

**Câu 10.** `cache.lookup` outcome `miss` và `error` khác nhau thế nào?

*Đáp án gợi ý:* Miss nghĩa key không có/không đủ điều kiện; error nghĩa lỗi network/provider/decoder (cần tách classification).

**Câu 11.** L1 hit=700/1.000, L1 miss=300 và L2 hit=240/300. Effective source avoidance bao nhiêu?

*Đáp án gợi ý:* (700+240)/1.000 = 94%, giả sử 60 L2 misses cần source và không có đường khác.

**Câu 12.** Vì sao không cộng 70% L1 hit + 80% L2 hit thành 150%?

*Đáp án gợi ý:* Hai percentages dùng mẫu số khác nhau: toàn requests và các L1 misses.

**Câu 13.** Tại sao Caffeine `estimatedSize` không nên ghi là memory bytes?

*Đáp án gợi ý:* Đó là ước tính số entries; heap footprint phụ thuộc objects/overheads và GC.

**Câu 14.** Redis `keyspace_hits` có đo riêng productViews hit rate của Spring Cache không?

*Đáp án gợi ý:* Không; nó là server-level, có nhiều clients/commands và không tính Caffeine L1.

**Câu 15.** Tại sao `topk(10)` trong PromQL không giảm TSDB ingestion?

*Đáp án gợi ý:* Data đã được instrument/scrape/ingest trước khi topk chọn 10 series để hiển thị.

**Câu 16.** Nếu cần hot keys, nên dùng gì thay per-key metric labels?

*Đáp án gợi ý:* Bounded top-K/heavy hitter sketch, sampled logs/traces hoặc offline analytics có ACL/retention.

**Câu 17.** Vì sao logs và traces cũng cần redaction/sampling?

*Đáp án gợi ý:* Raw IDs/keys có thể là PII/secrets, đồng thời ingest/index/storage có chi phí và giới hạn.

**Câu 18.** Một classic histogram có 12 bucket series cộng `_sum` và `_count` tạo xấp xỉ bao nhiêu series trên label set?

*Đáp án gợi ý:* Khoảng 14 nếu exporter dùng đúng 12 bucket series cộng 2 series, tùy config/version.

**Câu 19.** Vì sao không trung bình p99 của 12 pods?

*Đáp án gợi ý:* Quantile không aggregate tuyến tính; dùng histogram buckets/sum thích hợp với SLO.

**Câu 20.** `MeterFilter.deny` giúp và không giúp điều gì?

*Đáp án gợi ý:* Có thể chặn meter đăng ký với nhãn cấm; không tự tạo aggregate counter và không xóa series đã tồn tại.

**Câu 21.** `maximumAllowableTags` đủ để sửa nguồn tạo cache regions động chưa?

*Đáp án gợi ý:* Chưa; nó có thể deny metric mới, không giải quyết memory/cache instances dynamic, mất số liệu và historical churn.

**Câu 22.** Vì sao drop metric qua Prometheus scrape relabel chưa giảm hết chi phí?

*Đáp án gợi ý:* JVM registry và scrape payload vẫn được tạo; chỉ giảm một số costs downstream.

**Câu 23.** Một service 10.000 series scrape 15 giây có xấp xỉ bao nhiêu samples/s trong mô hình mọi series xuất đều?

*Đáp án gợi ý:* Khoảng 667 samples/s; thực tế phụ thuộc sparse data và exporter/backend.

**Câu 24.** Vì sao cần đặt budget theo peak replica count?

*Đáp án gợi ý:* Instance/pod/resource labels nhân series khi autoscaling hoặc rollout chạy overlap.

**Câu 25.** Những metric nào nên dùng để xác minh một cache outage thực sự ảnh hưởng người dùng?

*Đáp án gợi ý:* API p95/p99/error, Redis timeouts, origin QPS/pool wait, cache miss by tier và source-load latency.

**Câu 26.** Nếu cache hit rate cao nhưng stale rejects tăng, kết luận gì?

*Đáp án gợi ý:* Có thể hit chưa hợp lệ theo freshness contract; hit rate không chứng minh correctness.

**Câu 27.** Nếu metric series tăng sau rollout, ba vị trí nào cần kiểm tra?

*Đáp án gợi ý:* Code/SDK instrumentation, exporter/collector transforms và Prometheus scrape/remote backend, cùng pod/resource labels.

**Câu 28.** Tại sao test 1.000 unique keys phải assert registry meter count không tăng?

*Đáp án gợi ý:* Bắt pattern tạo meter theo key ngay trong CI, trước khi production có hàng triệu keys.

**Câu 29.** Khi high-cardinality label chứa user IDs đã ingest, cần xem xét gì ngoài hiệu năng?

*Đáp án gợi ý:* Quyền truy cập/retention/security/privacy incident, vì metrics có thể giữ metadata nhạy cảm.

**Câu 30.** Mục tiêu cuối của observability cache trong DATA_CACHING là gì?

*Đáp án gợi ý:* Đo được latency, load, hit/miss, eviction, freshness và correctness với metrics có cardinality/ingest/memory dự đoán được, không tạo sự cố mới do telemetry.

## Ghi nhớ

**Một chuỗi thời gian được phân biệt bằng metric name và tập label values.** Khi gắn raw `cache_key`, `tenant_id`, `user_id`, query text, trace ID hoặc exception message vào cache metrics, số series có thể tăng theo **tích** các chiều và tạo churn liên tục. **Cache key cần chính xác, nhưng metric label cần bounded**; không đánh đổi tenant isolation hay correctness chỉ để giảm số metric labels.

**Dùng metrics để nhìn xu hướng, không lưu mỗi key thành một time series.** Instrument theo **cache region cố định, tier, operation, outcome và dependency**. Đo logical request/source loads tách khỏi Caffeine/Redis provider counters; dùng histogram cho latency với bucket budget; dùng **sampled logs/traces/exemplars và bounded top-K** khi cần tìm key cụ thể. Hash key, `topk` trên PromQL hoặc thay key thành metric name **không làm giảm số series được ingest** nếu nguồn vẫn phát per-key meters.

Trong **DATA_CACHING**, hãy đặt **cardinality budget và label contract** từ khi thiết kế. Với Micrometer/OTel, đăng ký meters theo enums, cấu hình filters/views phòng thủ, kiểm thử 1.000 keys không làm registry size tăng và xác minh exporter/scrape thật. Theo dõi cả **hit/miss, origin QPS, p95/p99, eviction, stale rejects, active series và samples/s**. Khi telemetry gây quá tải, sửa nguồn tạo nhãn, rollback có kiểm soát, không restart mọi JVM làm Caffeine cold hay `FLUSHALL` Redis. Hệ quan sát chỉ có giá trị nếu **giúp chẩn đoán cache mà không trở thành điểm gây sự cố và rò dữ liệu**.
