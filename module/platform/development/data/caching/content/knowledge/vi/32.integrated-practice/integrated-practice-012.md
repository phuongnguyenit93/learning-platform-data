# Hoàn thiện hồ sơ thiết kế, kiểm thử tải và hướng dẫn vận hành

> **Chương:** Thực hành tổng hợp  
> **Module:** DATA_CACHING

Một nhóm xây dựng dịch vụ catalog đã thống nhất rằng cache có thể giảm độ trễ đọc và tải database. Nhưng để triển khai an toàn, nhóm vẫn cần trả lời ba câu hỏi: **thiết kế được ghi thành hồ sơ nào để người khác review và duy trì; hệ thống đã được kiểm thử dưới tải bình thường, tải đỉnh và lúc cache gặp sự cố chưa; đội vận hành sẽ nhận biết và xử lý điều gì khi số liệu lệch khỏi mục tiêu?**

Một bản thiết kế chỉ có sơ đồ Caffeine/Redis chưa đủ để bàn giao. Một báo cáo benchmark chỉ có hit rate 99% cũng chưa chứng minh hệ thống chịu được cache cold. Một runbook chỉ ghi “restart Redis khi lỗi” có thể làm tình hình tệ hơn nếu nguyên nhân là database đang bị quá tải do fallback. Cần kết nối **yêu cầu nghiệp vụ, kiến trúc, cache contract, capacity model, load test, observability, triển khai và vận hành** thành một hồ sơ thống nhất.

Bài **“Hoàn thiện hồ sơ thiết kế, kiểm thử tải và hướng dẫn vận hành”** thuộc chương **Thực hành tổng hợp** của module **DATA_CACHING**. Module hướng tới thiết kế cache để giảm độ trễ và tải nguồn dữ liệu mà vẫn kiểm soát **tính đúng đắn, độ mới và dung lượng**; thực hành cache key, TTL, eviction, invalidation, chống cache stampede, cache phân tán, Caffeine, Redis, Spring Cache và đo hiệu quả vận hành.

Bài dùng một tình huống xuyên suốt: dịch vụ catalog Spring Boot chạy nhiều instances, Caffeine L1, Redis L2 và PostgreSQL làm nguồn có thẩm quyền. Các con số, SLO, topology và code là **giả định sư phạm** để minh họa cách lập hồ sơ; khi áp dụng phải thay bằng dữ liệu workload, capacity, freshness contract và hạ tầng đã được xác minh của hệ thống thực.

## 1. Kết quả cần bàn giao

Cuối bài, bạn cần có một bộ hồ sơ đủ để:

1. Product owner xác nhận dữ liệu nào được phép cache và stale tối đa bao lâu.
2. Developer hiểu key/value contract, read/write path, invalidation, error policy và cách debug.
3. Reviewer so sánh lựa chọn local, shared hoặc hybrid dựa trên trade-offs và số liệu.
4. QA tái tạo được test correctness, load, failover, cold-cache và race conditions.
5. SRE/operations biết SLO, dashboard, alert, capacity limits, runbook, rollout và rollback.
6. Người tiếp quản biết owner, dependency, configuration, migration và trigger review.

Một hồ sơ thực tế thường gồm:

| Artifact | Nội dung | Người dùng chính |
| --- | --- | --- |
| Design brief | Bài toán, scope, non-goals, SLO | Product/engineering |
| ADR | Lựa chọn kiến trúc và alternatives | Architect/reviewer |
| Cache contract | Key, value, TTL, version, errors | Developer |
| Capacity model | QPS, memory, source budget, headroom | Backend/SRE |
| Test plan/report | Workload, scenarios, thresholds, evidence | QA/performance |
| Observability spec | Metrics, traces, dashboards, alerts | SRE/developer |
| Runbook | Triage, mitigation, recovery, escalation | On-call |
| Rollout/rollback plan | Canary, guardrails, stop conditions | Release owner |

Không nhất thiết mỗi artifact là một file riêng; một design document có thể có các section tương ứng. Quan trọng là mỗi quyết định có **owner, bằng chứng và tiêu chí chấp nhận**.

## 2. Tình huống và giả định thiết kế

Dịch vụ `catalog-api` cung cấp product detail và product summary cho web/mobile. Database PostgreSQL là source of truth. Ứng dụng chạy 8 instances Spring Boot; mỗi instance có Caffeine local cache. Redis được dùng làm shared L2 để instances chia sẻ kết quả đọc phổ biến.

### Workload giả định

~~~text
Normal read traffic:            4,000 requests/s
Peak read traffic:              7,000 requests/s
Application instances:          8 (autoscale 4..12)
Hot product IDs:                 20,000
Long-tail product IDs:           2,000,000
Product update rate:             150 updates/s
Median cached value:             2 KiB
p99 cached value:                20 KiB
Source DB safe read budget:      1,500 loader executions/s
Public catalog freshness:        <= 15 seconds
Read-your-writes for update API: must return committed version
~~~

Các con số không phải sizing mặc định. Trước khi chốt thiết kế, cần xác nhận peak traffic có kéo dài bao lâu, phân bố key có skew ra sao, source budget được đo trong điều kiện nào và các background jobs dùng chung database bao nhiêu tải.

### Phạm vi

- Cache product read models phục vụ public catalog.
- Cache-aside với Caffeine L1 và Redis L2.
- PostgreSQL vẫn có thẩm quyền về product data.
- Write path commit database trước, sau đó phát invalidation/version event.
- Request có yêu cầu read-your-writes phải tôn trọng source version.

### Ngoài phạm vi

- Không biến Redis thành hệ thống lưu trữ bền vững cho product records.
- Không cache payment authorization hoặc quyết định quyền truy cập như public catalog.
- Không tuyên bố strong consistency chỉ nhờ TTL, Pub/Sub hay Redis shared.
- Không warm toàn bộ long-tail keyspace khi không có bằng chứng reuse.

## 3. Viết yêu cầu và SLO có thể kiểm chứng

Yêu cầu “cache để nhanh hơn” không đủ để nghiệm thu. Hãy tách **latency, availability, freshness, correctness và capacity**.

| Thuộc tính | Mục tiêu giả định | Cách kiểm chứng |
| --- | --- | --- |
| API latency bình thường | p95 ≤ 120 ms, p99 ≤ 250 ms | Load test và production dashboard |
| API latency peak | p99 ≤ 400 ms trong peak window | Peak test |
| Source budget | ≤ 1.500 loader executions/s toàn cụm | Source counters + DB metrics |
| Catalog freshness | Stale không quá 15 s | Version/loadedAt assertions |
| Read-your-writes | Update response trả version đã commit | Integration test |
| Cross-tenant isolation | Không có cache hit chéo tenant | Security/data correctness tests |
| Redis outage | Fallback có giới hạn, không làm DB vượt budget | Fault injection |
| Recovery | API/source metrics trở về SLO sau phục hồi | Recovery observation window |
| Memory | Caffeine/Redis nằm trong budget có headroom | Heap/Redis telemetry |

### Định nghĩa cụ thể cho freshness

“Stale không quá 15 giây” cần trả lời:

- Tính từ thời điểm database commit hay từ lần cache load?
- Nếu event invalidation bị trễ, request nào được phép đọc stale?
- Nếu source replica lag 20 giây, cache có được nạp từ replica đó không?
- Redis L2 HIT được promote lên Caffeine L1 có giữ nguyên tuổi entry không?
- Request yêu cầu version mới hơn có thể chờ source, đọc primary hoặc trả lỗi tạm thời?

Đề xuất contract cho public catalog:

1. Entry mang `sourceVersion`, `loadedAt` và `hardDeadline`.
2. L1/L2 không được gia hạn hard deadline chỉ vì promote hoặc access.
3. Event invalidation có thể xóa sớm; TTL là giới hạn dự phòng.
4. Request có `minVersion` không được nhận entry version thấp hơn.
5. Khi không xác minh được freshness bắt buộc, không trả stale như thể dữ liệu mới.

## 4. Sơ đồ kiến trúc và đường dữ liệu

~~~mermaid
flowchart TB
    Client[Web / Mobile] --> Gateway[API Gateway]
    Gateway --> AppA[Catalog API A]
    Gateway --> AppB[Catalog API B]
    subgraph JVMs[Application fleet]
        AppA --> L1A[Caffeine L1 A]
        AppB --> L1B[Caffeine L1 B]
    end
    L1A -->|L1 MISS| L2[(Redis shared L2)]
    L1B -->|L1 MISS| L2
    L2 -->|L2 MISS| Source[Product repository]
    Source --> DB[(PostgreSQL primary/read path)]
    Source -->|FOUND + version| L2
    L2 -->|valid HIT| L1A
    L2 -->|valid HIT| L1B
    Writer[Catalog write service] --> DB
    DB -->|commit + outbox| Events[Outbox relay / event stream]
    Events --> L2
    Events --> L1A
    Events --> L1B
    AppA --> Telemetry[Metrics / traces / logs]
    AppB --> Telemetry
    L2 --> Telemetry
    DB --> Telemetry
~~~

Sơ đồ rút gọn thể hiện ý tưởng. Trong production, mỗi application instance có L1 riêng; event consumer có thể là process/thread độc lập; Redis có topology cụ thể (standalone, Sentinel hoặc Cluster); database read/write routing phải được ghi rõ. Không coi một mũi tên event là bằng chứng mọi pod đã nhận invalidation.

### Read path

1. Xác thực request, tenant và policy cần thiết.
2. Tạo canonical cache key.
3. Kiểm Caffeine L1; chỉ trả HIT nếu version/freshness còn hợp lệ.
4. L1 MISS/stale → kiểm Redis L2.
5. L2 HIT → validate schema/version/hard deadline, promote L1 nhưng giữ nguyên metadata.
6. L2 MISS → source loader có source budget và deadline.
7. Source FOUND → ghi L2/L1 theo policy, trả result.
8. Source ABSENT → trả not-found theo domain; negative cache chỉ nếu được cho phép.
9. Cache ERROR và source ERROR phải được phân biệt với MISS/ABSENT.

### Write path

1. Writer cập nhật product trong transaction.
2. Cùng transaction ghi outbox event chứa entity ID và version mới.
3. Commit database.
4. Relay gửi invalidation/version event tới cache layer/consumers.
5. Redis entry được xóa hoặc generation được nâng.
6. Các JVM cập nhật L1/invalidation watermark; consumer offline phải reconciliation.
7. Request `minVersion` bảo vệ khỏi value cũ nếu event đến trễ.

## 5. Quyết định kiến trúc (ADR)

Một ADR ngắn nhưng hữu ích nên có: context, decision, alternatives, consequences và review triggers.

### ADR-001: Dùng Caffeine L1 + Redis L2 cho public product read model

**Context:** 8 application instances đọc chung tập hot product IDs; source database có budget hữu hạn; public catalog cho phép freshness window tối đa 15 giây.

**Decision:** dùng Caffeine local cache cho hot keys trong từng JVM và Redis shared cache cho reuse giữa instances. PostgreSQL vẫn là source of truth. Cả hai cache lưu cùng envelope version/freshness. Source fallback có global budget.

**Alternatives đã cân nhắc:**

| Lựa chọn | Lợi ích | Chi phí/rủi ro |
| --- | --- | --- |
| Source-only | Đơn giản, consistency rõ | DB phải chịu mọi read |
| Caffeine-only | HIT rất nhanh, ít hạ tầng | Cache trùng theo pod, local invalidation |
| Redis-only | Shared entries, không lặp heap cache | Network/Redis dependency, serializer |
| Caffeine + Redis | Local HIT và cross-pod reuse | Invalidation, memory, vận hành phức tạp |

**Consequences:** cần adapter L1/L2, event/version handling, dashboards cho từng tier, test hai JVM và Redis fault/cold behavior. Nếu lợi ích L1 không đủ bù chi phí, có thể bỏ L1 mà giữ Redis.

**Review triggers:** source query thay đổi; traffic/key distribution thay đổi; Redis memory/latency vượt budget; stale reads hoặc invalidation lag tăng; freshness requirement thay đổi; source-only performance đủ tốt để bỏ cache.

## 6. Cache contract: key, value, namespace và version

### Key contract

Một key phải thể hiện mọi input làm thay đổi kết quả:

~~~text
catalog:product:v3:{tenant}:{productId}:{locale}:{currency}
~~~

Nếu currency không ảnh hưởng product view thì không đưa vào key; nếu giá hiển thị phụ thuộc currency/pricing policy, phải đưa field tương ứng hoặc cache riêng pricing result. Dùng canonical encoding có version, tránh delimiter collision. Không đưa token/email/raw PII vào key.

### Value contract

~~~java
public record ProductCacheEnvelope(
    ProductView value,
    long sourceVersion,
    Instant loadedAt,
    Instant hardDeadline,
    int schemaVersion
) {}
~~~

Envelope cho phép adapter kiểm tra value age và source version. Không reset `loadedAt`/`hardDeadline` khi L2 promote lên L1. Schema version giúp từ chối bytes cũ sau rolling deploy; không deserialize lỗi thành empty/not-found.

### Namespace và ownership

| Thành phần | Ví dụ | Quy tắc |
| --- | --- | --- |
| Service prefix | `catalog` | Không dùng chung tùy tiện giữa service |
| Data type | `product` | Mỗi cache region có contract |
| Schema version | `v3` | Đổi khi format/semantics incompatible |
| Tenant | `tenant-a` | Bắt buộc nếu dữ liệu tenant-scoped |
| Entity key | `productId` | Canonical type/encoding |
| Locale/currency | `vi`/`VND` | Chỉ đưa vào khi ảnh hưởng result |

Mọi key cần có owner, TTL policy, invalidation mapping và cách cleanup khi schema/namespace được nâng.

## 7. Cấu hình Caffeine L1

Một cấu hình Spring Boot minh họa:

~~~java
@Configuration
public class CatalogLocalCacheConfig {
    @Bean
    Cache<String, ProductCacheEnvelope> productL1() {
        return Caffeine.newBuilder()
            .maximumWeight(64L * 1024 * 1024)
            .weigher((String key, ProductCacheEnvelope value) ->
                estimateWeight(value))
            .expireAfterWrite(Duration.ofSeconds(30))
            .recordStats()
            .build();
    }

    private int estimateWeight(ProductCacheEnvelope value) {
        // Replace with a measured/validated estimator for this DTO.
        return Math.max(1, value.value().estimatedPayloadBytes());
    }
}
~~~

Đây là skeleton: cần imports, DTO method/weight estimator và dependency injection. Weight là **ước lượng**, không phải heap size chính xác. `maximumWeight` cần dùng cùng weigher nhất quán; không đặt giá trị dựa vào payload JSON mà bỏ qua object graph/GC. Trong ứng dụng thực, kiểm tra API tương thích với phiên bản Caffeine đang dùng.

### Những gì phải ghi trong cấu hình

- Maximum size/weight và cơ sở ước lượng.
- Expiration policy: after-write, after-access hay custom per-entry expiry.
- TTL/jitter và hard freshness deadline.
- Stats enabled và metric export.
- Cache region names và key schema version.
- Behavior khi loader fail và cách gộp same-key misses.

### Per-JVM capacity

Nếu mỗi pod giữ tối đa 64 MiB L1 và chạy 8 pods, footprint tổng có thể gần 512 MiB, chưa tính object overhead, cache metadata, temporary allocations và GC headroom. Khi autoscale lên 12 pods, footprint aggregate có thể tăng tiếp. Ghi rõ quota là **per instance**, không phải global.

## 8. Cấu hình Redis L2

Spring Data Redis có thể dùng `RedisCacheManager` cho cache abstraction hoặc một adapter riêng khi cần version/freshness checks:

~~~java
@Configuration
@EnableCaching
public class CatalogRedisCacheConfig {
    @Bean
    RedisCacheManager redisCacheManager(
            RedisConnectionFactory connectionFactory) {
        RedisCacheConfiguration defaults =
            RedisCacheConfiguration.defaultCacheConfig()
                .entryTtl(Duration.ofSeconds(60))
                .disableCachingNullValues()
                .computePrefixWith(name -> "catalog:v3:" + name + "::");

        return RedisCacheManager.builder(connectionFactory)
            .cacheDefaults(defaults)
            .transactionAware()
            .build();
    }
}
~~~

Ví dụ minh họa prefix/TTL; production cần cấu hình serializer, key encoding, connection timeout, command timeout, pool/client options, TLS/ACL và Redis topology. `transactionAware()` không biến Redis và PostgreSQL thành một distributed atomic transaction; nó không thay outbox hoặc version gate.

### Cấu hình Redis cần được ghi cùng design

| Thuộc tính | Cần chốt |
| --- | --- |
| Topology | Standalone, Sentinel hay Cluster |
| Endpoint/discovery | Service DNS, Sentinel discovery hoặc cluster-aware client |
| Security | TLS, ACL, secret rotation, network policy |
| Memory | maxmemory, eviction policy, reserved headroom |
| Persistence | Có/không và yêu cầu durability; cache có thể tái tạo |
| Replication | Replica count, lag visibility, failover contract |
| Timeouts | Connect/command/deadline, bounded retries |
| Namespace | Prefix, schema version, owner, cleanup |
| Serialization | Format, compatibility, size and decode errors |
| Observability | Command latency, errors, memory, evictions, role |

Không đưa password/secret vào hồ sơ Markdown, log hay command examples. Dùng secret manager/config reference có quyền truy cập phù hợp.

## 9. Adapter L1/L2 và semantics phải tường minh

`CompositeCacheManager` chọn cache từ các managers; nó không mặc nhiên tạo chuỗi Caffeine MISS → Redis HIT → promote L1. Nếu chọn hybrid, cần adapter chịu trách nhiệm:

~~~text
get(key, requestContext):
  validate tenant and authorization context
  value = L1.get(key)
  if value exists and satisfies version/freshness:
      return L1_HIT(value)

  value = L2.get(key)
  if value exists:
      validate schema, sourceVersion, loadedAt, hardDeadline
      if valid:
          L1.put(key, value, remaining freshness only)
          return L2_HIT(value)
      else:
          reject/invalidate stale value

  acquire bounded source permit
  load authoritative source with request deadline
  if FOUND:
      create envelope with sourceVersion and hardDeadline
      publish using version-safe rule
      write L2 and L1 according to policy
      return SOURCE(value)
  if ABSENT:
      apply explicit negative-cache policy, if allowed
      return NOT_FOUND
  if ERROR:
      return bounded error; never cache as ABSENT
~~~

Đây là pseudocode contract, không phải một class có thể copy chạy ngay. Cần quyết định source fallback, retries, loader coalescing, distributed lease nếu có, write failures và consistency gate. Khi L2 HIT được promote lên L1, TTL còn lại phải dựa trên original `hardDeadline`; không cấp một TTL mới đầy đủ.

### Cache error policy

| Operation | Lỗi | Hướng xử lý |
| --- | --- | --- |
| L1 GET | Runtime/cache error | Ghi metric; xử lý theo local policy |
| L2 GET | Timeout/network | CACHE_ERROR; fallback có source permit hoặc 503 |
| L2 GET | Deserialize/schema | Reject entry, quarantine/reload theo policy |
| L2 PUT | Timeout/OOM | Có thể trả source result; metric/retry bounded |
| L2 EVICT | Timeout | Stale risk; outbox retry/version barrier |
| L1 invalidation | Event missed | Reconcile/generation gate/hard deadline |

## 10. TTL, refresh và invalidation contract

Ví dụ policy cho catalog:

| Data | L1 policy | L2 policy | Freshness contract |
| --- | --- | --- | --- |
| Product description | 30 s max | 60 s max | ≤15 s stale by version gate/event |
| Category metadata | 60 s | 5 min | Có thể stale lâu hơn nếu product owner đồng ý |
| Inventory | Không dùng chung policy | Không dùng chung policy | Cần rule nghiệp vụ chặt hơn |
| Payment/authz | Không nằm trong public catalog cache | Không nằm trong public catalog cache | Authoritative check |

Các TTL trong bảng là cấu hình minh họa. Nếu freshness hard limit 15 giây, TTL 60 giây chỉ hợp lệ khi version/invalidation hoặc serving policy đảm bảo không trả stale quá 15 giây; bản thân TTL 60 giây không đáp ứng hard limit đó.

### Invalidation sau commit

Write transaction cập nhật product và ghi outbox event trong cùng transaction:

~~~text
BEGIN
  UPDATE products
     SET ..., version = 19
   WHERE tenant_id = ? AND product_id = ?;
  INSERT INTO cache_outbox(entity_type, entity_id, version, event_id)
  VALUES ('product', 42, 19, 'evt-...');
COMMIT
~~~

Relay publish event at-least-once; consumer idempotent theo event ID/version. Out-of-order event v18 không được hạ watermark từ v19 xuống v18. Nếu Redis Pub/Sub chỉ dùng để fan-out L1 invalidation, cần cơ chế replay/reconciliation cho pod offline.

### Race loader cũ

Một loader đọc P18 trước khi writer commit P19 có thể hoàn tất sau invalidation và ghi lại P18. Giải pháp cần generation/fencing hoặc immutable versioned keys/conditional publish. Client-side “GET generation rồi SET” không atomic; dùng primitive phù hợp Redis topology và kiểm tra stale writer bằng test barrier.

## 11. Capacity model cho cache và nguồn

Capacity model phải bao gồm **request traffic, hit rates có điều kiện, source fan-out, memory, network, concurrency và headroom**.

### Source load

Với hybrid:

\[
Q_{\mathrm{L2}} = Q(1-h_1)
\]

\[
Q_{\mathrm{source}} \approx Q(1-h_1)(1-h_2)m
\]

Trong đó \(h_2\) là Redis hit rate trên requests đã L1 MISS; \(m\) là source loader executions trung bình mỗi L2 miss. Nếu một loader phát nhiều SQL statements, DB query count cần nhân theo fan-out riêng.

Ví dụ:

~~~text
Q = 4,000 requests/s
h1 = 0.75
h2 = 0.80
m = 1
Redis lookups = 1,000/s
Source loads = 200/s
~~~

Khi Redis cold nhưng L1 vẫn hit 75%, source loads tăng lên khoảng 1.000/s. Khi cả L1/L2 cold, tải tiềm năng gần 4.000/s trước single-flight/limits. Nếu source safe budget là 1.500/s, phải có global source admission để giới hạn tải; không dựa vào cache warm state.

### Chia global budget cho nhiều instances

Nếu source budget an toàn là 1.500 loads/s và autoscale tối đa 12 pods, local hard cap bảo thủ có thể bắt đầu từ 125 loads/s/pod. Đây là cách phân bổ đơn giản, nhưng traffic không đều có thể làm một pod thiếu quota trong khi pod khác dư. Một global token budget/controller linh hoạt hơn, song cần local fallback cap khi coordination unavailable.

Không cấu hình 1.500 loads/s **cho mỗi pod** vì tổng tiềm năng thành 18.000/s ở 12 pods.

### Redis memory

Ước lượng thô:

\[
M_{\mathrm{payload}} \approx N_{\mathrm{keys}}\times
(\mathrm{avg\ value\ bytes}+\mathrm{avg\ key\ bytes})
\]

Sau đó cộng overhead Redis object/allocator, replication, persistence buffers, fragmentation và headroom. Ví dụ 100.000 entries × (2 KiB value + 100 B key) ≈ 210 MB payload/key bytes, **chưa phải** tổng Redis memory sizing. Dùng Redis memory stats và đo value distribution để xác nhận.

### Caffeine heap

Local L1 phải tính object graph Java, cache metadata, temporary copies khi deserialize/promote, GC headroom và số pods tối đa. Không dùng JSON bytes làm heap estimator chính xác. Đặt `maximumWeight` theo estimator đã profile, sau đó xác minh heap/GC dưới peak.

### Headroom và failure budget

Capacity không nên chạy sát 100%:

- Redis memory cần headroom cho fragmentation, replication, rollout và key churn.
- DB cần headroom cho background jobs, writes, retries và cache cold.
- App heap cần headroom cho request allocations, serialization và GC.
- Network cần headroom cho failover/reconnect/retry bursts.
- Source concurrency phải có giới hạn khi Redis/L1 không sẵn sàng.

## 12. Kế hoạch kiểm thử tải

Một load test tốt phải mô tả **câu hỏi cần trả lời, workload, topology, trạng thái cache, nguồn dữ liệu, thời gian chạy, ngưỡng dừng và bằng chứng**. “Chạy 10.000 requests” không phải test plan đầy đủ.

### Mục tiêu test

1. Xác nhận API đáp ứng latency SLO ở normal/peak traffic.
2. Đo source QPS và DB resource khi L1/L2 warm.
3. Xác nhận cache cold không vượt source safe budget.
4. Đo chi phí L1 HIT, L2 HIT và source MISS riêng.
5. Phát hiện stampede cho hot key và wide-key miss storm.
6. Xác nhận update/invalidation không trả stale version vượt contract.
7. Đo recovery sau Redis restart/failover và rolling application restart.
8. Kiểm memory/eviction/GC/network khi chạy đủ lâu để thấy churn.

### Topology test tối thiểu

- 2 application JVM độc lập để kiểm local L1 và shared L2.
- Redis test instance/topology tương đương môi trường triển khai.
- Database dataset tổng hợp có kích thước/phân bố gần workload.
- Load generator chạy ngoài application hosts nếu cần đo capacity thực.
- Metrics/tracing cho app, Redis và DB cùng đồng bộ thời gian.
- Network fault proxy nếu kiểm latency, reset hoặc partial outage.

Một Redis standalone test không chứng minh Sentinel/Cluster failover. Một Spring test với hai threads không chứng minh hai Caffeine caches độc lập. Ghi rõ fidelity và giới hạn của từng môi trường.

## 13. Workload profile

Một profile mẫu:

| Nhóm request | Tỷ trọng giả định | Key pattern | Mục đích |
| --- | ---: | --- | --- |
| Hot product detail | 55% | Top 2.000 IDs | L1/L2 reuse |
| Warm catalog | 25% | Top 20.000 IDs | Shared reuse |
| Long tail | 15% | Unique/rare IDs | Source admission |
| Empty/negative | 3% | IDs không tồn tại | Negative-cache semantics |
| Large payload | 2% | Product có nhiều fields | Serialization/memory |

Các tỷ lệ cần lấy từ access logs/analytics đã được lọc PII hoặc synthetic distribution có chủ đích. Không dùng 100% cùng một key vì sẽ che cardinality, invalidation và eviction.

### Concurrency và ramp

~~~text
Warm-up:  2 minutes at 10% target
Step 1:   1,000 req/s for 3 minutes
Step 2:   2,500 req/s for 5 minutes
Step 3:   4,000 req/s for 10 minutes
Peak:     7,000 req/s for 5 minutes
Soak:     4,000 req/s for 30-60 minutes
Cool-down: gradual return to idle
~~~

Đây là ví dụ; thời lượng cần đủ để quan sát TTL/eviction và không vượt capacity môi trường test. Đặt stop conditions trước khi chạy, ví dụ DB CPU/pool pending, Redis memory hoặc error rate vượt giới hạn an toàn. Không dùng production làm load-test target nếu chưa có phê duyệt và traffic isolation.

## 14. Ma trận test bắt buộc

| Scenario | L1 | L2 | Fault/workload | Kết quả cần chứng minh |
| --- | --- | --- | --- | --- |
| Baseline source-only | Off | Off | Normal traffic | Source latency/QPS baseline |
| Local warm | Warm | Off | Hot keys | Caffeine HIT, heap cost |
| Redis warm | Off | Warm | Multi-pod traffic | Cross-pod reuse |
| Hybrid warm | Warm | Warm | Normal/peak | L1/L2/source path metrics |
| L1 cold | Cold | Warm | Restart một pod | L2 HIT, bounded source |
| L2 cold | Warm | Cold | Delete test namespace | L1 HIT còn lại, source budget |
| Full cold | Cold | Cold | Cold-start burst | Global source admission |
| Hot-key expiry | Expire same key | Expire same key | Concurrent callers | Single-flight/duplicate bound |
| Wide-key miss | Cold | Cold | Many distinct keys | Global QPS/concurrency cap |
| Redis latency | Warm/Cold | Slow | Network delay | Deadline/error behavior |
| Redis unavailable | Warm/Cold | Down | Connection reset | Bounded fallback/503 |
| Invalidation race | Warm | Warm | Loader P18 after commit P19 | No stale republish |
| Event consumer offline | Warm | Shared updated | One pod misses event | Reconciliation/version gate |
| TTL wave | Warm batch | Warm batch | Entries expire together | No second load storm |
| Schema rollout | Old/new | Old/new | Rolling deploy | Incompatible value rejected |
| Redis failover | Mixed | Topology fault | Sentinel/Cluster as deployed | Redis recovery and source safety |

### Tách test correctness và performance

Một test có thể đạt latency nhưng trả sai version; đó là correctness failure. Một test có thể trả đúng data nhưng vượt DB safe budget; đó là resilience/performance failure. Báo cáo cần kết luận riêng:

- Correctness: value, tenant, version, authorization, negative-result semantics.
- Performance: latency/throughput/error rate.
- Capacity: DB QPS, concurrency, memory, network.
- Recoverability: time tới reconnect và time tới stable SLO.

## 15. Ví dụ k6 load script

Đoạn script minh họa request mix; endpoint, headers và thresholds phải khớp API test thật:

~~~javascript
import http from "k6/http";
import { check, sleep } from "k6";
import { Rate, Trend } from "k6/metrics";

const apiErrors = new Rate("catalog_api_errors");
const catalogLatency = new Trend("catalog_api_latency");

export const options = {
  scenarios: {
    catalog_read: {
      executor: "ramping-arrival-rate",
      startRate: 100,
      timeUnit: "1s",
      preAllocatedVUs: 100,
      maxVUs: 1500,
      stages: [
        { target: 1000, duration: "2m" },
        { target: 2500, duration: "3m" },
        { target: 4000, duration: "5m" },
      ],
    },
  },
  thresholds: {
    http_req_failed: ["rate<0.01"],
    http_req_duration: ["p(95)<120", "p(99)<250"],
    catalog_api_errors: ["rate<0.01"],
  },
};

const baseUrl = __ENV.BASE_URL;
const token = __ENV.TEST_TOKEN;

export default function () {
  const productId = selectProductId();
  const response = http.get(
    baseUrl + "/api/catalog/products/" + productId,
    {
      headers: {
        Authorization: "Bearer " + token,
        "X-Test-Tenant": "tenant-a",
      },
      tags: { endpoint: "product_detail" },
    }
  );

  const ok = check(response, {
    "status is 200": (r) => r.status === 200,
    "body has product id": (r) => r.json("productId") === productId,
  });
  apiErrors.add(!ok);
  catalogLatency.add(response.timings.duration);
  sleep(0.01);
}

function selectProductId() {
  // Replace with a seeded, deterministic hot/long-tail distribution.
  return 1000 + Math.floor(Math.random() * 20000);
}
~~~

Đây là skeleton cần hoàn thiện `selectProductId()` theo phân bố đã thống nhất; test token là secret phải truyền qua môi trường an toàn, không commit. Thresholds là ví dụ SLO ở trên, không phải giá trị mặc định cho mọi môi trường. Arrival-rate executor cần đủ VUs để tránh dropped iterations; ghi lại dropped iterations như một kết quả, không coi test generator bị thiếu tải là hệ thống đạt SLO.

### Vì sao không chỉ dùng closed-loop VUs?

Với closed-loop, mỗi VU đợi response xong mới gửi request tiếp. Khi hệ thống chậm, request rate tự giảm, có thể che overload (coordinated omission). Arrival-rate model giúp giữ offered load theo mục tiêu, nhưng cần capacity đủ cho generator và kiểm dropped iterations.

## 16. Kiểm tra load test có thật sự tạo đúng workload

Trước khi tin kết quả:

1. Đối chiếu request count ở load generator, gateway và app.
2. Xác minh requests được route tới đủ app instances.
3. Kiểm tỷ lệ key hot/long-tail/negative/large payload.
4. Đo cache HIT/MISS theo từng tier và Redis GET rate.
5. Đếm source loader calls và SQL statements.
6. Xác minh DB dataset/indices/statistics đã seed đúng.
7. Ghi dropped iterations, generator CPU/network và response timeouts.
8. Kiểm test có bị rate limiter/gateway quota chặn ngoài dự kiến không.
9. Ghi trạng thái warm/cold và thời điểm bắt đầu measurement.
10. Lưu config hash/build version/seed để tái lập.

Nếu load generator chỉ đạt 2.000 req/s trong khi target 4.000, kết quả p99 tốt không chứng minh hệ thống chịu 4.000 req/s.

## 17. Acceptance criteria cho load test

Ví dụ tiêu chí:

| Nhóm | Pass condition giả định |
| --- | --- |
| Normal warm | p95 ≤120 ms, p99 ≤250 ms, error <1% |
| Peak warm | p99 ≤400 ms trong peak window |
| Source | Loader executions ≤1.500/s toàn cụm |
| DB | CPU/pool/IO trong giới hạn được DBA/SRE chấp thuận |
| Redis | Command p99, memory và evictions trong budget |
| Caffeine | Heap/GC/evictions không vi phạm JVM SLO |
| Freshness | Không trả version cũ vượt hard deadline/minVersion |
| Isolation | Không cross-tenant HIT |
| Cold cache | Source load bị giới hạn, không cascading failure |
| Recovery | SLO ổn định trong observation window đã định |

Không chỉ đặt threshold cho HTTP status 200; phải kiểm version và tenant. Không đặt “cache hit rate phải trên 95%” như tiêu chí duy nhất nếu workload long-tail hợp lệ khiến hit rate thấp hơn.

## 18. Observability: biết request đi qua tier nào

Một hệ thống có Caffeine, Redis và database cần metrics riêng cho từng tầng. Chỉ có một metric `cache_hit_total` không đủ để biết hit xảy ra ở L1 hay L2, và một cache miss không nói lên source loader đã chạy thành công hay chưa.

### Metric đề xuất

| Metric | Labels có kiểm soát | Dùng để trả lời |
| --- | --- | --- |
| `cache_requests_total` | cache, tier, outcome | HIT/MISS/ERROR từng tier |
| `cache_lookup_duration_seconds` | cache, tier, outcome | Latency L1/L2 |
| `cache_loads_total` | cache, result | Source loads triggered by miss |
| `cache_load_duration_seconds` | cache, result | Loader latency |
| `cache_put_errors_total` | cache, provider | Write failure |
| `cache_evict_errors_total` | cache, provider | Invalidation risk |
| `cache_entries` | cache, instance class | Entry count |
| `cache_evictions_total` | cache, reason | Capacity/expiry churn |
| `cache_value_bytes` | cache, value class | Payload size distribution |
| `source_requests_total` | source, outcome | Source QPS/error |
| `source_inflight` | source | Current source concurrency |
| `source_admission_rejected_total` | source, reason | Load shedding |
| `db_pool_pending` | pool | Connection queue |
| `db_pool_acquire_duration_seconds` | pool | Pool wait |
| `db_query_duration_seconds` | query shape, outcome | SQL latency |
| `invalidation_lag_seconds` | consumer group | Event delay |
| `cache_version_rejects_total` | cache, reason | Stale cache rejected |
| `cache_warmup_loads_total` | job, outcome | Recovery warm-up |

Tên metric minh họa; instrumentation thực tế phụ thuộc Micrometer/provider/exporter. Không gắn raw cache key, product ID, tenant ID, user ID, email hoặc request ID làm metric labels vì high cardinality và rủi ro dữ liệu nhạy cảm.

### Hit rate đúng mẫu số

\[
h_1=\frac{L1Hits}{L1Lookups}
\qquad
h_2=\frac{L2Hits}{L2Lookups}
\]

Trong L1→L2, L2 lookups thường chỉ gồm requests đã L1 MISS và không bypass L2. Vì vậy L2 hit rate là **conditional hit rate**. Không cộng hai tỷ lệ hoặc lấy Redis keyspace hits làm end-to-end cache hit rate.

### Trace attributes

Một trace cho request đọc product nên ghi các thuộc tính không nhạy cảm:

~~~text
cache.l1.outcome = HIT | MISS | ERROR
cache.l2.outcome = HIT | MISS | ERROR | BYPASS
cache.source.outcome = FOUND | ABSENT | ERROR | NOT_CALLED
cache.source_version = 19
cache.value_age_ms = 420
cache.schema_version = 3
cache.loader_coalesced = true | false
cache.fallback_reason = none | redis_timeout | l2_miss
~~~

Không ghi cache key/tenant raw trong trace mặc định. Nếu cần correlation chi tiết, dùng opaque hash có policy, sampling và retention được duyệt.

## 19. Dashboard cho developer và on-call

Một dashboard có thể chia thành năm nhóm:

### A. User experience

- Request rate, p50/p95/p99 theo endpoint.
- HTTP 5xx/timeout/429 và dropped requests.
- Latency theo L1 HIT, L2 HIT, source MISS, fallback.
- Payload size/serialization duration.

### B. Cache tiers

- Caffeine hit/miss/eviction/size/estimated weight từng pod.
- Redis hit/miss/error/command latency/memory/evictions.
- L2 conditional hit rate và L1 hit rate.
- Value age, stale rejects, schema/deserialize errors.

### C. Source/database

- Source loader calls/s và in-flight.
- SQL statements/s, query p95/p99 theo query shape.
- DB CPU/IO/buffer reads/lock waits.
- Pool active/idle/pending/acquisition p99.
- Source admission rejects và queue wait.

### D. Invalidation and recovery

- Outbox backlog/oldest event age.
- Consumer lag, last successful checkpoint, failed retries.
- Current source generation/version vs cache generation.
- Warm-up progress, loads/s, bytes, failures.
- Redis primary/role/replication/cluster health theo topology.

### E. JVM and Redis capacity

- Heap used/committed, GC pause/allocation, CPU, thread pool.
- Redis used memory, fragmentation, connected clients, command latency.
- Evicted/expired/rejected writes, replication buffers.
- Network throughput, connection resets, pending commands.

Dashboard phải cho phép drill-down từ **API p99 → tier outcome → source/pool/query**, nhưng không cần lộ PII hoặc raw keys.

## 20. Alert design

Alert phải phản ánh user impact hoặc capacity risk, không báo mọi MISS. Một số rule mẫu:

| Alert | Điều kiện minh họa | Hành động đầu tiên |
| --- | --- | --- |
| Catalog API latency | p99 vượt SLO 5 phút | Phân tách HIT/MISS/source/pool |
| Source budget near limit | Source loads >80% budget 5 phút | Kiểm cache misses, retries, warm jobs |
| Source overload | Inflight/queue/pool vượt safe threshold | Load shed, bảo vệ DB |
| Redis command errors | Error ratio vượt baseline/threshold | Kiểm network, topology, client |
| Redis memory pressure | Headroom dưới reserved limit | Kiểm eviction/churn/large values |
| L1 eviction spike | Evictions tăng cùng source QPS | Kiểm heap/capacity/value size |
| Invalidation lag | Oldest event age > freshness budget | Kiểm outbox/consumer/retry |
| Stale version reject spike | Rejects tăng bất thường | Kiểm replica lag/event/late loader |
| Cache schema errors | Deserialize failure >0 sau rollout | Dừng rollout, kiểm schema compatibility |
| Warm-up overload | Source budget/DB p99 vượt stop threshold | Pause/slow warm-up |

Ngưỡng số phải lấy từ SLO, baseline và safe capacity đã được phê duyệt. Dùng multi-window alert để tránh một spike ngắn gây paging không cần thiết; nhưng correctness/security violations có thể cần alert ngay. Alert phải có owner, severity, dashboard link và runbook.

## 21. Logging và tracing trong sự cố

Log nên giúp ghép một request với cache/source outcome:

~~~json
{
  "event": "catalog_read",
  "requestTraceId": "opaque-trace-id",
  "instance": "catalog-api-7",
  "cacheL1": "MISS",
  "cacheL2": "HIT",
  "sourceCalled": false,
  "sourceVersion": 19,
  "valueAgeMs": 420,
  "durationMs": 4.8
}
~~~

JSON là ví dụ minh họa. Không log raw customer/product payload, access token, email hay full Redis key. Dùng sampling để hạn chế volume; log errors có error class/cause, retry count và correlation ID.

### Tracing không thay metrics

Trace giúp điều tra request cụ thể; metrics giúp nhìn xu hướng và alert. Không tạo metric label từ trace ID. Với source loader coalesced, một request có thể chờ future của request khác; trace cần ghi `loader_coalesced` hoặc span link nếu tracing system hỗ trợ để tránh hiểu nhầm source duration.

## 22. Runbook: Redis chậm hoặc timeout

**Triệu chứng:** Redis command p99/error tăng, L2 MISS/ERROR tăng, API p99 hoặc source QPS bắt đầu tăng.

### Triage

1. Kiểm API p99/error và xác định L1 HIT còn ổn không.
2. Phân biệt Redis timeout/reset với Redis trả NIL (MISS).
3. Kiểm client connections, pending commands, connection pool và timeout/retry.
4. Kiểm Redis CPU, memory, command latency, network và role/topology.
5. Kiểm database source QPS/pool trước khi cho phép fallback rộng.

### Mitigation

1. Kích hoạt source bulkhead/rate limit và bounded queue.
2. Tạm dừng warm jobs và retries không cần thiết.
3. Dùng L1 HIT chỉ khi value còn hợp lệ theo hard deadline/version.
4. Với traffic vượt source budget, trả 503/429 có kiểm soát theo API contract.
5. Không tăng timeout vô hạn hoặc retry mọi request đồng thời.

### Recovery

1. Xác nhận Redis command success/latency ổn định và client đã reconnect.
2. Đo source QPS và pool pending; không chỉ dựa vào PING.
3. Nếu L2 cold, warm hot keys theo budget/priority.
4. Theo dõi p99, errors, memory, hit rate và source load qua observation window.
5. Ghi timeline, root cause, impact và hành động follow-up.

## 23. Runbook: cache cold làm database quá tải

**Triệu chứng:** cache miss tăng mạnh sau deploy/restart/eviction; source loader, DB pool pending và API p99 cùng tăng.

### Hành động

1. Xác định tier nào cold: một L1, toàn bộ L1, Redis L2 hay cả hai.
2. Kiểm source loader rate/concurrency trên toàn cụm và query fan-out.
3. Pause bulk warm-up, backfill và non-critical jobs.
4. Áp source admission budget; giảm traffic hoặc shed load theo priority.
5. Chỉ serve stale nếu data class và hard freshness contract cho phép.
6. Không clear thêm cache hoặc rolling restart đồng loạt.
7. Khi source ổn định, warm top hot keys theo thứ tự và rate limit.
8. Chỉ kết thúc incident khi DB pool/latency, API SLO và cache recovery ổn định.

### Không nên làm

- Restart mọi application pods cùng lúc.
- Flush Redis toàn bộ khi chưa xác định namespace/scope.
- Tăng source connection pool vô hạn.
- Bật warm-all keyspace trong lúc DB đã overload.
- Coi HTTP 200 cuối cùng hoặc Redis PONG là bằng chứng recovery.

## 24. Runbook: stale data hoặc invalidation lag

**Triệu chứng:** request trả sourceVersion thấp hơn current source version, stale rejects tăng, hoặc consumer lag vượt freshness budget.

### Triage

1. Ghi value sourceVersion, loadedAt, hardDeadline và request minVersion.
2. Xác định value đến từ L1, L2 hay source replica.
3. Kiểm DB commit/outbox event ID/version và relay status.
4. Kiểm consumer checkpoints/lag của từng app instance.
5. Kiểm event ordering, duplicate delivery và late loader publication.

### Mitigation

1. Với request yêu cầu version mới, bypass stale cache và đọc authoritative source nếu còn budget.
2. Nếu không xác minh được, trả lỗi tạm thời theo contract thay vì giả vờ value mới.
3. Invalidate namespace/entity scope chính xác khi đã biết phạm vi.
4. Replay/reconcile outbox events an toàn, idempotent và theo thứ tự version.
5. Không dùng global flush như cách chữa đầu tiên.

### Recovery

1. Xác nhận mọi consumers đã đạt watermark/generation mục tiêu.
2. Kiểm không có loader cũ ghi đè current value.
3. Chạy read-after-write verification với test entity/version.
4. Quan sát stale reject và invalidation lag trở về baseline.
5. Ghi nguyên nhân và cách ngăn event loss/race tái diễn.

## 25. Runbook: Caffeine heap pressure hoặc eviction spike

**Triệu chứng:** JVM heap/GC pause tăng, Caffeine evictions tăng, L1 hit giảm và source load tăng trên một hoặc nhiều pods.

### Triage

1. So sánh heap used/committed, allocation rate, GC pause và cache weight theo pod.
2. Xác định eviction do capacity hay expiration; kiểm value size/cardinality.
3. So traffic/key distribution giữa các pods, xem autoscale/traffic skew.
4. Kiểm cache entries có giữ object graph lớn hoặc mutable collections không.
5. Đo source QPS và pool wait để biết eviction đã tạo thêm tải nguồn chưa.

### Mitigation

1. Không tăng maximumWeight ngay nếu heap đã sát giới hạn.
2. Tạm giới hạn admission cho long-tail/high-cardinality keys.
3. Giảm cache weight/namespace không cần thiết theo release plan.
4. Scale app chỉ khi DB/source capacity và Redis/network còn headroom.
5. Theo dõi GC và source load sau mỗi thay đổi.

Profile retained heap/JFR hoặc heap dump theo quy trình bảo mật; không tạo heap dump không kiểm soát khi disk/PII risk cao. Chốt lại weigher, TTL và maximum weight bằng số đo, rồi kiểm lại peak/cold workload.

## 26. Runbook: Redis memory pressure hoặc eviction spike

**Triệu chứng:** Redis memory headroom giảm, `evicted_keys` tăng, cache miss tăng hoặc SET bị từ chối.

1. Kiểm `used_memory`, fragmentation, replica buffers, persistence buffers và maxmemory.
2. Xác định key namespaces/value classes tạo memory growth.
3. Kiểm TTL distribution, write rate, high-cardinality keys và large payloads.
4. Không tăng maxmemory nếu node/cluster không có physical headroom.
5. Dừng cache warming/admission không cần thiết.
6. Xem xét giảm value size, giới hạn namespace, TTL và admission policy.
7. Nếu cần cleanup, chỉ xóa namespace/test data được owner xác nhận; tránh pattern scan/delete không giới hạn.
8. Kiểm source budget vì eviction sẽ làm tăng MISS và DB load.

Redis eviction không nhất thiết là data-loss incident nếu cache có thể tái tạo; nhưng nó có thể trở thành availability incident khi source không chịu được miss burst.

## 27. Rollout plan

Triển khai cache theo từng bước để có thể so sánh và dừng:

### Phase 0 — Instrumentation only

- Bổ sung metrics/tracing cho source loader, DB pool và query count.
- Baseline source-only dưới workload có kiểm soát.
- Ghi source safe budget và freshness requirements.
- Không bật cache production-wide ở bước này.

### Phase 1 — Source optimization

- Xử lý query plan, index, N+1 hoặc pool/lock bottleneck có bằng chứng.
- Chạy regression tests và benchmark uncached.
- Xác nhận database vẫn chịu được fallback trong budget.

### Phase 2 — Redis L2 canary

- Bật một cache namespace/version riêng cho cohort nhỏ.
- Chỉ cache data class đã có contract TTL/version.
- Theo dõi Redis GET/PUT/error, source QPS, stale reads và memory.
- Giữ source fallback rate-limited.

### Phase 3 — Caffeine L1 canary

- Bật L1 trên một nhóm pods.
- Kiểm local hit, heap/GC, L1 invalidation và source reduction.
- So cohort L1-enabled với Redis-only cohort có traffic tương đương.

### Phase 4 — Gradual expansion

- Mở rộng traffic theo bậc đã định.
- Mỗi bậc quan sát đủ thời gian để thấy TTL/eviction/invalidation.
- Không tăng cohort nếu alert hoặc correctness guardrail vi phạm.

### Phase 5 — Operational handover

- Dashboard, alert, runbook và on-call owner đã sẵn sàng.
- Load/failure tests có evidence được lưu.
- Rollback đã diễn tập trong staging.
- ADR và configuration ownership được cập nhật.

## 28. Stop conditions và rollback

Rollout phải có tiêu chí dừng trước khi triển khai:

| Stop condition | Hành động |
| --- | --- |
| API p99 vượt SLO liên tục | Dừng mở rộng; tách HIT/MISS/pool |
| Source loads vượt budget | Giữ/tăng load shed; dừng warm-up |
| Stale/version violation | Dừng rollout ngay, bypass/reject stale theo contract |
| Cross-tenant value | Security incident; disable affected path và điều tra |
| Redis memory dưới headroom | Dừng admission/rollout, giảm footprint |
| Caffeine GC/heap vượt JVM guardrail | Disable/giảm L1 theo cohort |
| Deserialize/schema errors | Dừng deploy, giữ namespace cũ, kiểm compatibility |
| Invalidation lag vượt freshness | Dừng mở rộng, reconcile/replay event |

### Rollback không được tạo all-MISS storm

Nếu disable Caffeine L1, Redis L2 vẫn có thể phục vụ. Nếu disable Redis L2, L1 local có thể còn valid nhưng source load sẽ tăng. Nếu disable cả hai, source fallback có thể vượt budget.

Rollback plan phải ghi thứ tự:

1. Giảm traffic/cohort và dừng warm jobs.
2. Chọn tier có thể tiếp tục phục vụ value còn valid.
3. Bật source rate limit/bulkhead trước khi bypass cache rộng.
4. Bypass cache có kiểm soát theo namespace/cohort.
5. Theo dõi DB pool/QPS/p99; trả 503 cho phần vượt capacity nếu cần.
6. Sau khi source ổn định, điều tra và chỉ bật lại khi guardrails đạt.

Không dùng global flush như bước rollback mặc định.

## 29. Security và access control trong hồ sơ

Cache tạo thêm bản sao dữ liệu, do đó design cần ghi:

- Redis network isolation, TLS, ACL/user permissions và secret rotation.
- Không dùng cache key chứa raw access token, password, email hoặc PII không cần thiết.
- Tenant ID phải nằm trong key nếu value tenant-scoped; authorization phải chạy đúng boundary.
- Redis logs/metrics/traces không chứa payload nhạy cảm.
- Backup/snapshot của Redis nếu có phải có access/retention policy phù hợp.
- Data deletion/privacy request phải xử lý cả L1/L2 copies và replicas theo contract.
- Không cache authorization ALLOW lâu hơn policy epoch/revocation window.
- Test cross-tenant collision và stale permission trong fault mode.

Cache không thay access control. Một shared Redis keyspace không có nghĩa mọi application/service được phép đọc mọi namespace.

## 30. Configuration ownership và change management

Mỗi setting cần owner và nguồn quản lý:

| Setting | Owner | Thay đổi cần review |
| --- | --- | --- |
| L1 max weight/TTL | Catalog backend | Heap/GC/cold source load |
| L2 TTL/prefix/serializer | Backend + platform | Freshness/schema compatibility |
| Redis maxmemory/eviction | Platform/SRE | Memory headroom/fallback |
| Source QPS/concurrency cap | Backend + DBA/SRE | DB capacity and workload |
| Outbox retry/consumer | Data/platform | Delivery lag/duplicate handling |
| SLO/alert thresholds | Service owner/SRE | User impact and on-call load |
| Cache namespace version | Service owner | Rolling deploy/rollback |

Không chỉnh TTL hoặc source rate limit qua một hotfix không ghi lại. Configuration nên có version/review, validation và audit trail. Secret values không được commit vào repository.

## 31. Operational ownership và escalation

Hồ sơ bàn giao phải ghi vai trò:

| Vai trò | Trách nhiệm |
| --- | --- |
| Catalog service owner | Data contract, cache key, application behavior |
| Backend on-call | API/source triage, release rollback |
| Platform/SRE | Redis topology, capacity, network, monitoring |
| DBA | Database safe budget, query plans, lock/IO diagnosis |
| Product owner | Freshness/stale tolerance và business impact |
| Security/privacy | Access policy, sensitive data, retention |

Escalation phải dựa vào impact: stale/cross-tenant/security issues đi theo severity cao; Redis latency nhưng L1/source vẫn ổn có thể theo performance path; source overload cần DBA/SRE phối hợp. Ghi tên team/on-call rotation và escalation channel trong tài liệu nội bộ thực tế, không hard-code cá nhân hoặc thông tin nhạy cảm vào mẫu chung.

## 32. Post-incident review

Sau incident cache, ghi:

1. User impact và khoảng thời gian.
2. Timeline: first symptom, detection, mitigation, recovery.
3. Tier nào gặp lỗi: L1, L2, invalidation, source, network hay DB.
4. Source QPS/DB pool/Redis memory/API p99 trước-trong-sau.
5. Data correctness: stale versions, tenant/auth violations, false not-found.
6. Trigger và nguyên nhân gốc đã được xác minh.
7. Hành động ngăn tái diễn có owner/deadline.
8. Runbook/alert/test nào cần cập nhật.

Không kết luận “Redis lỗi” nếu bằng chứng chỉ cho thấy API p99 tăng; có thể nguồn bị pool wait hoặc query plan regression. Dùng traces/metrics/timeline để phân biệt.

## 33. Template hồ sơ thiết kế có thể bàn giao

Dưới đây là một khung nội dung để nhóm điền và review. Các mục có thể được rút gọn nếu không áp dụng, nhưng phải ghi rõ lý do:

~~~text
# Cache Design: <service / data class>

## 1. Ownership
- Service owner:
- Technical owner:
- On-call:
- Review date:
- Related ADR/config version:

## 2. Problem and scope
- User problem:
- Read/write paths:
- Data classes included:
- Explicitly excluded data:
- Source of truth:
- Non-goals:

## 3. Workload and SLO
- Normal / peak request rate:
- Key cardinality and hot-key distribution:
- Value size distribution:
- Update rate:
- API p95 / p99:
- Source QPS and concurrency budget:
- Freshness / read-your-writes:
- Availability and recovery objective:

## 4. Architecture decision
- Selected topology: local / shared / hybrid
- Alternatives considered:
- Decision rationale:
- Consequences and risks:
- Review triggers:

## 5. Cache contract
- Key schema and namespace:
- Value schema/version:
- Tenant / authorization scope:
- TTL / hard deadline:
- Negative cache policy:
- Eviction / capacity:
- Invalidation / outbox:
- Error and fallback semantics:

## 6. Capacity
- L1 memory per instance and max replicas:
- L2 memory and reserved headroom:
- Expected L1/L2 hit rates:
- Source load model:
- Global source rate/concurrency limit:
- Cold-cache scenario:

## 7. Test evidence
- Unit/integration tests:
- Multi-instance tests:
- Load test workload and results:
- Cold/failure/failover results:
- Correctness and freshness assertions:
- Known gaps:

## 8. Operations
- Dashboards:
- Alerts:
- Runbooks:
- Rollout/rollback:
- Escalation:
- Data deletion/retention:

## 9. Open risks and actions
- Risk / severity:
- Owner:
- Due date:
- Acceptance evidence:
~~~

### Review câu hỏi bắt buộc

- Source of truth và owner có rõ không?
- Mỗi data class có freshness/negative/error contract không?
- Key có đủ tenant/filter/version scope không?
- Cold-cache source budget có chứng minh được không?
- Có test hai JVM nếu production nhiều instances không?
- Invalidation event loss và late loader race được xử lý ra sao?
- Ai trực khi Redis, database hoặc consumer lag?
- Rollback có thể thực hiện mà không tạo overload không?

## 34. Template load test report

Không chỉ lưu screenshot dashboard. Báo cáo phải có input và kết quả có thể tái lập:

~~~text
Test ID:
Build / config hash:
Environment / topology:
Redis mode and version:
Application replicas:
Database version and dataset seed:
Load generator version and host:
Run date/time:

Workload:
- Request rate and ramp:
- Concurrency:
- Hot / warm / long-tail distribution:
- Value size distribution:
- Read/write mix:
- Cache state at start:

Results:
- Throughput / dropped iterations:
- API p50 / p95 / p99:
- HTTP error rate:
- L1 hit / miss / error:
- L2 conditional hit / miss / error:
- Source loader executions/s:
- SQL statements/s and query p95/p99:
- DB CPU / IO / pool wait / locks:
- Caffeine heap / GC / evictions:
- Redis memory / command latency / evictions:
- Invalidation lag / stale rejects:

Faults:
- Fault injected and scope:
- Fault verification evidence:
- Degraded-mode behavior:
- Recovery time to reconnect:
- Recovery time to stable SLO:

Correctness:
- Version assertions:
- Tenant isolation:
- Negative-result semantics:
- Read-your-writes:

Conclusion:
- Pass / fail per acceptance criterion:
- Known limitations:
- Follow-up owner and due date:
~~~

Nếu một test không chạy vì thiếu topology hoặc môi trường, ghi **NOT RUN** cùng lý do. Không biến “chưa đo” thành PASS.

## 35. Template capacity worksheet

Một worksheet có thể chứa các đầu vào sau:

| Input | Ký hiệu | Ví dụ giả định | Đơn vị |
| --- | --- | ---: | --- |
| Normal request rate | Q | 4.000 | req/s |
| Peak request rate | Qpeak | 7.000 | req/s |
| L1 hit rate | h1 | 0,75 | ratio |
| L2 conditional hit rate | h2 | 0,80 | ratio |
| Source loader executions/miss | m | 1,0 | loads |
| Maximum app replicas | N | 12 | pods |
| Source safe budget | B | 1.500 | loads/s |
| Average value size | V | 2.048 | bytes |
| Number of L2 keys | K | 100.000 | keys |

### Công thức cơ bản

\[
Q_{\mathrm{L2}}=Q(1-h_1)
\]

\[
Q_{\mathrm{source}}=Q(1-h_1)(1-h_2)m
\]

\[
Q_{\mathrm{source,cold\ L2}}=Q(1-h_1)m
\]

\[
Q_{\mathrm{source,all\ cold}}=Qm
\]

\[
M_{\mathrm{payload}}\approx K(V+\overline{KeyBytes})
\]

Các công thức giả định mọi request thuộc cacheable path và không có retry/bypass/fan-out khác. Thêm source traffic bắt buộc, retries, background jobs, batch reads và SQL statements per loader vào worksheet riêng.

### Kết quả cần review

- Normal/peak source loads so với budget.
- Redis cold và all-cold source load so với budget.
- Per-pod local limiter khi autoscale max replicas.
- Redis payload estimate cộng overhead/headroom.
- L1 heap estimate cộng object overhead/GC headroom.
- Network GET/SET bytes và command rate.
- Số lượng update/invalidation events và consumer capacity.

Nếu kết quả chỉ pass khi cache luôn warm, thiết kế chưa có recovery capacity.

## 36. Template runbook card cho on-call

Một trang đầu runbook cần trả lời nhanh:

~~~text
SERVICE:
  catalog-api
DATA CLASS:
  public product read model
SOURCE OF TRUTH:
  PostgreSQL
CACHE:
  Caffeine L1 per JVM + Redis L2
FRESHNESS:
  <= 15 seconds by version/hard-deadline contract
SOURCE BUDGET:
  1,500 loader executions/s cluster-wide (example only)

FIRST CHECKS:
  1. API p99/errors
  2. L1/L2 HIT/MISS/ERROR
  3. Source loader QPS/inflight
  4. DB pool pending and query latency
  5. Redis latency/memory/role
  6. Invalidation consumer lag

DO NOT:
  - FLUSHALL shared Redis
  - restart all app pods simultaneously
  - disable all cache without source admission
  - serve stale below minVersion/hard deadline

ESCALATE:
  backend on-call / platform-SRE / DBA / service owner
~~~

Giá trị source budget và escalation contacts trong runbook production phải lấy từ service owner, không copy số minh họa.

## 37. Case study: từ benchmark tới quyết định

Giả định một lần đo trên cùng workload:

| Cấu hình | API p99 warm | Source loads/s | Ghi chú |
| --- | ---: | ---: | --- |
| Source-only | 420 ms | 4.000 | DB vượt budget |
| Caffeine-only | 180 ms | 1.000 | Mỗi pod tự warm |
| Redis-only | 220 ms | 800 | Cross-pod reuse nhưng remote hit |
| Hybrid | 95 ms | 200 | Cần L1 invalidation |

Các số này là ví dụ giả định, không phải kết quả benchmark thật. Nếu database safe budget là 1.500 loads/s, ba cấu hình cache có thể nằm trong budget ở trạng thái warm; nhưng khi Redis cold, hybrid với L1 hit 75% có thể tăng source load lên 1.000/s, còn all-cold tiềm năng 4.000/s. Cần load shed hoặc global source budget để bảo vệ nguồn.

### Thêm correctness và cost vào quyết định

Giả sử hybrid có:

- L1 heap footprint 64 MiB/pod × 12 pods = 768 MiB configured capacity trước overhead.
- Redis shared memory payload 210 MB trước Redis overhead/replication/headroom.
- Invalidation events 150 updates/s cộng các derived view dependencies.
- Freshness hard limit 15 giây.

Nếu L1 invalidation lag p99 25 giây, hybrid **không đạt freshness contract** dù API p99 95 ms. Nếu GC pause tăng mạnh hoặc Redis memory thiếu headroom, lợi ích latency có thể không đáng chi phí.

### Quyết định cuối cùng phải có điều kiện

Có thể chốt hybrid chỉ khi:

1. L1/L2 hit rates được đo đúng mẫu số và giữ ổn định trong workload đại diện.
2. Invalidation/version gate bảo vệ freshness.
3. Cold/failure source load không vượt budget nhờ admission/load shedding.
4. Heap/Redis memory có headroom ở max replicas.
5. Runbooks và on-call owners đã nhận bàn giao.

Nếu không đạt, quay lại Redis-only hoặc Caffeine-only, giảm scope cache hoặc tối ưu source. Quyết định kiến trúc là một lựa chọn có điều kiện và có trigger review, không phải cam kết vĩnh viễn.

## 38. Bài tập thực hành tích hợp

### Bài A — Viết SLO có thể nghiệm thu

Một yêu cầu chỉ ghi “catalog phải nhanh hơn”. Hãy viết tối thiểu một mục tiêu latency, source budget, freshness và correctness.

**Gợi ý:** p95/p99 theo workload; source loads/s toàn cụm; freshness hard deadline; sourceVersion/minVersion và tenant isolation assertions.

### Bài B — Chọn artifact cần bàn giao

Developer nói đã có sơ đồ kiến trúc và benchmark screenshot. Còn thiếu gì để SRE vận hành?

**Gợi ý:** metrics/dashboard/alerts, capacity limits, runbook, rollout/rollback, ownership/escalation và test evidence có thể tái lập.

### Bài C — Tính source load

Q=4.000 req/s, L1 hit 75%, L2 conditional hit 80%, m=1. Source loads gần bao nhiêu?

**Gợi ý:** 4.000 × 0,25 × 0,20 = 200 loads/s.

### Bài D — Redis cold

Với cùng Q và L1 hit 75%, Redis L2 cold. Source load gần bao nhiêu?

**Gợi ý:** 4.000 × 0,25 = 1.000 loads/s trước coalescing/retries.

### Bài E — Global source budget

Source budget là 1.500/s, autoscale max 12 pods. Local cap 1.500/s mỗi pod có an toàn không?

**Gợi ý:** không; tổng tiềm năng 18.000/s. Chia quota bảo thủ hoặc dùng global controller kèm local fallback cap.

### Bài F — Redis memory

100.000 keys, value trung bình 2 KiB, key trung bình 100 bytes. Payload/key bytes khoảng bao nhiêu và đã đủ sizing Redis chưa?

**Gợi ý:** khoảng 210 MB decimal trước overhead, allocator fragmentation, replication, buffers và headroom; chưa đủ sizing.

### Bài G — Local cache capacity

Mỗi pod L1 64 MiB, 12 pods. Tổng configured capacity là bao nhiêu trước overhead?

**Gợi ý:** 768 MiB; cộng object graph/metadata/GC headroom.

### Bài H — Read-your-writes

Writer commit version19, request tiếp theo vào pod B đọc L1 version18. TTL còn hạn. Contract nào chặn stale read?

**Gợi ý:** minVersion/source watermark hoặc invalidation/version gate; không chỉ TTL.

### Bài I — Pub/Sub offline

Pod B mất kết nối khi invalidation event phát. Sau reconnect B vẫn giữ L1 cũ. Cần cơ chế gì?

**Gợi ý:** durable event/checkpoint/replay hoặc reconciliation/generation gate; Pub/Sub không replay message đã bỏ lỡ.

### Bài J — Cache GET timeout

Redis timeout được adapter map thành null rồi gọi source không giới hạn. Có hai rủi ro nào?

**Gợi ý:** phân loại ERROR thành MISS sai; source fallback có thể flood database. Dùng error category, source permits và deadline.

### Bài K — Load test không đạt offered rate

k6 target 4.000 req/s nhưng dropped iterations và generator CPU 100%. Có thể kết luận API đạt p99?

**Gợi ý:** không. Load generator chưa tạo được tải; tăng năng lực generator/điều chỉnh VUs và ghi dropped iterations.

### Bài L — Warm cache test

Test 100% hot key cho hit rate 99,9%. Vì sao chưa đại diện production?

**Gợi ý:** thiếu long-tail/cardinality, tenant skew, payload size và cold behavior.

### Bài M — API nhanh nhưng freshness fail

Hybrid p99 95 ms, invalidation lag p99 25 giây trong khi hard freshness 15 giây. Pass hay fail?

**Gợi ý:** fail correctness/freshness dù latency đạt.

### Bài N — Redis PING

Redis PING trả PONG nhưng source QPS vẫn vượt budget và API p99 cao. Đã recovery chưa?

**Gợi ý:** chưa. Reconnect khác stable application recovery; cần DB/source/API metrics ổn định trong observation window.

### Bài O — Rollback cache

Tắt L1/L2 cùng lúc khi DB safe budget thấp. Nguy cơ?

**Gợi ý:** all-MISS storm, source overload. Bật admission/load shedding trước, disable theo tier/cohort.

### Bài P — Alert design

Có nên page on-call mỗi lần Redis MISS không?

**Gợi ý:** không. MISS là trạng thái bình thường; alert dựa user impact, source budget, error, freshness lag và capacity risk.

### Bài Q — Metric cardinality

Đưa productId và tenantId vào labels của mọi cache metric. Vấn đề?

**Gợi ý:** high cardinality, chi phí telemetry và rủi ro PII; dùng bounded labels, trace/log sampled có policy.

### Bài R — Post-incident review

API p99 tăng, Redis command latency bình thường, DB pool pending tăng. Có kết luận Redis là root cause không?

**Gợi ý:** chưa. Tách source query, pool wait, concurrency và application spans trước.

### Bài S — Design review

ADR ghi “dùng hybrid vì nhanh nhất” nhưng không có alternatives, source budget hay invalidation owner. Cần bổ sung gì?

**Gợi ý:** workload/SLO, trade-offs, capacity, freshness/version, event ownership, test evidence, runbooks và review triggers.

### Bài T — Go/no-go

Load test warm pass, cold test source vượt budget, stale version test pass. Có triển khai production-wide không?

**Gợi ý:** chưa. Cần source admission/load shedding hoặc sửa capacity/source trước; warm-only pass không đủ.

## 39. Checklist hoàn thiện hồ sơ thiết kế

### Requirements và ownership

- [ ] Problem, scope, non-goals và source of truth được ghi rõ.
- [ ] Product owner xác nhận freshness/stale tolerance theo data class.
- [ ] Có API SLO, source QPS/concurrency budget và recovery objectives.
- [ ] Có service owner, technical owner, on-call và reviewer.
- [ ] Assumptions/số liệu giả định được phân biệt với production evidence.

### Architecture và cache contract

- [ ] Sơ đồ read path/write path thể hiện L1/L2/source/event.
- [ ] ADR ghi alternatives, rationale, consequences và review triggers.
- [ ] Cache key canonical, có tenant/filter/locale/version scope cần thiết.
- [ ] Value envelope có schema/source version/loadedAt/hard deadline nếu cần.
- [ ] TTL, eviction, negative caching và stale policy theo từng data class.
- [ ] Redis topology, serializer, namespace và security config được ghi.
- [ ] L1/L2 adapter semantics thực sự được triển khai/test.
- [ ] Invalidation sau commit, outbox, event ordering và reconciliation rõ.
- [ ] Late loader publish race được xử lý bằng version/fencing.

### Capacity và performance

- [ ] Source QPS tính với conditional hit rates đúng mẫu số.
- [ ] Cold L1, cold L2 và all-cold scenarios đã tính.
- [ ] Global source budget có hiệu lực khi autoscale max replicas.
- [ ] Caffeine heap/GC và Redis memory/replication/headroom đã đo.
- [ ] Value size/key cardinality/TTL churn được quan sát.
- [ ] Load test có ramp, peak, soak, workload mix và stop conditions.
- [ ] Load generator đạt offered rate; dropped iterations được ghi.
- [ ] Có baseline source-only và so sánh local/shared/hybrid cùng điều kiện.
- [ ] p50/p95/p99, source loads, DB pool/CPU/IO và cache metrics được lưu.

### Correctness và resilience

- [ ] HIT/MISS/ERROR/ABSENT phân biệt rõ.
- [ ] Cross-tenant và authorization checks được kiểm.
- [ ] Read-your-writes/minVersion và stale hard deadline có test.
- [ ] Hot-key stampede và wide-key miss storm có test.
- [ ] Redis timeout/eviction/restart/failover có test phù hợp topology.
- [ ] Pod restart và missed invalidation event có test.
- [ ] Warm-up có QPS/bytes/concurrency/deadline budget.
- [ ] Source fallback có bounded queue, deadline và load shedding.

### Operations và release

- [ ] Dashboard có API/cache/source/DB/invalidation/JVM/Redis panels.
- [ ] Alert có threshold, owner, severity, dashboard và runbook.
- [ ] Runbooks Redis timeout, cache cold, stale data, heap/memory pressure đã viết.
- [ ] Rollout theo cohort/canary và có stop conditions.
- [ ] Rollback không tạo all-MISS storm.
- [ ] Security/TLS/ACL/secrets/data deletion policy được xác định.
- [ ] Escalation và post-incident review owner rõ.
- [ ] Test evidence, ADR, configuration version và known gaps được lưu.

## 40. Handover checklist

Trước khi coi hồ sơ đã bàn giao:

1. **Developer** có thể chạy test local/integration và hiểu key/value/error contract.
2. **QA** có workload profile, fixture seed, scenario matrix, acceptance thresholds và test report template.
3. **SRE** có dashboard, alerts, capacity budget và runbooks.
4. **DBA** xác nhận source safe budget và database query/capacity assumptions.
5. **Product owner** xác nhận freshness và degraded-mode behavior.
6. **Release owner** xác nhận canary/rollback và stop conditions.
7. **Service owner** nhận risks, open actions, review triggers và ownership.

### Open issues phải có owner

Một tài liệu có thể bàn giao dù còn open risks, nhưng không được che giấu:

| Open issue | Owner | Due date | Exit evidence |
| --- | --- | --- | --- |
| Global source limiter behavior | Backend/platform | TBD | Multi-pod cold test |
| L1 invalidation reconciliation | Backend/data | TBD | Offline-consumer test |
| Redis failover RTO | Platform/SRE | TBD | Topology drill |
| Memory estimator accuracy | Backend/SRE | TBD | Heap/Redis profile |

Các owner/date trên là placeholder trong mẫu; hồ sơ production phải thay bằng team/role thực tế và deadline được đồng ý.

## 41. Tổng kết

Một cache design chỉ thực sự sẵn sàng bàn giao khi **hồ sơ thiết kế, bằng chứng kiểm thử tải và hướng dẫn vận hành nói cùng một contract**. Design brief xác định bài toán/SLO; ADR ghi lựa chọn và alternatives; cache contract định nghĩa key/value/version/TTL/invalidation/error; capacity model tính source, memory, network và headroom. Load test phải chạy cùng workload qua source-only, Caffeine, Redis và hybrid, đồng thời kiểm warm, cold, failover, invalidation race và wide-key miss storm.

Observability biến contract thành thứ có thể nhìn thấy: L1/L2 hit/miss/error, source loader QPS, DB pool/query, memory/GC, Redis latency/eviction, invalidation lag và stale version rejects. Runbook chuyển những tín hiệu đó thành hành động an toàn: phân loại lỗi, bảo vệ source budget, dừng warm-up, giới hạn fallback, phục hồi có kiểm soát và xác minh SLO sau sự cố. Rollout/rollback phải tránh all-MISS storm và không đánh đổi correctness để giữ HTTP 200.

Với tình huống catalog, Caffeine L1 có thể mang lại local HIT nhanh; Redis L2 giúp chia sẻ entries giữa pods; hybrid có thể giảm cả Redis lookup và source load. Nhưng mỗi tầng thêm memory, network/serialization, invalidation và failure modes. Chỉ số hit rate không thay thế freshness, source budget hoặc p99; Redis PONG không thay thế application recovery; benchmark warm không thay thế cold/failure tests.

**Nguyên tắc cuối:** bàn giao cache không phải bàn giao một cấu hình TTL. Đó là bàn giao **một quyết định có bằng chứng, một hợp đồng dữ liệu có thể kiểm chứng, một phép thử có thể tái lập và một quy trình vận hành có người chịu trách nhiệm**. Khi bốn phần đó khớp nhau, nhóm tiếp theo mới có thể thay đổi hoặc mở rộng cache mà không phải đoán cách hệ thống sẽ hành xử.
