# Ngắt mạch bằng circuit breaker khi cache liên tục lỗi

> **Chương:** Khả năng chịu lỗi  
> **Module:** DATA_CACHING  
> **Trọng tâm:** Thiết kế cơ chế circuit breaker cho cache Redis/Caffeine và các tầng cache trong Spring Boot, ngăn request tiếp tục làm quá tải một cache dependency đang lỗi; đồng thời bảo vệ database, tính đúng đắn, độ mới, khả năng phục hồi và chi phí.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vì sao Redis lỗi liên tục có thể khiến toàn API chậm hoặc gây cache avalanche dù cache chỉ là một hệ thống tối ưu.
2. Mô tả chính xác vòng đời **CLOSED → OPEN → HALF_OPEN** và tác động của circuit breaker tới mỗi lần cache lookup.
3. Phân loại cache **HIT/MISS/STALE/NEGATIVE_HIT** khác với **TIMEOUT/CONNECTION_ERROR/DESERIALIZE_ERROR**; không lấy miss hợp lệ làm bằng chứng Redis chết.
4. Cấu hình sliding window, minimum calls, failure-rate, slow-call-rate, timeout, open wait, half-open probes và recovery theo traffic thực.
5. Phân biệt circuit breaker, timeout, retry, bulkhead, rate limiter, single-flight và cache-aside fallback; hiểu thứ tự tổ chức để tránh tải khuếch đại.
6. Xây dựng đường đọc fail-safe cho Caffeine L1 → Redis L2 → DB, có fallback được kiểm soát và không coi mọi lỗi Redis là cache miss.
7. Tích hợp với Spring Cache/Spring Boot/Resilience4j, hiểu giới hạn của `CacheErrorHandler`, `@Cacheable` và thứ tự Spring AOP advice.
8. Chọn chính sách stale/no-stale theo dữ liệu nghiệp vụ, xử lý authorization, negative caching và write-through/invalidation khi cache đang OPEN.
9. Đo hiệu quả bằng state transitions, blocked calls, Redis p95/p99, fallback QPS, DB pool saturation, revision mismatch và API SLO.
10. Thử nghiệm Redis outage, failover, half-open probe storm, replica lag, partial failures, concurrent cache misses và phục hồi không làm DB bị quá tải lần nữa.

## 1. Bài toán: cache hỏng nhưng nguồn dữ liệu cũng có thể sập

Một API xử lý 20.000 lượt đọc/giây. Khi Redis khỏe, phần lớn các lượt này là cache hit; DB chỉ chịu vài trăm truy vấn/giây.

Nếu Redis bắt đầu timeout liên tục:

- Mỗi request có thể đợi timeout Redis, ví dụ 250 ms, trước khi thử DB.
- Một số client tự retry Redis 2–3 lần, làm trễ gấp bội.
- Connection pool/thread pool tích tụ requests chờ.
- 20.000 requests đồng loạt mất cache tier, đổ về DB.
- DB pool nhanh chóng đầy, p99 API tăng và upstream bắt đầu timeout.
- Các timeout lại kích hoạt retry từ client, làm sự cố lan rộng.

Đây là **failure amplification**: một dependency tối ưu hóa bị lỗi kéo theo nguồn có thẩm quyền và API toàn hệ thống.

Circuit breaker giúp **ngừng thử gọi một dependency đang có xác suất lỗi cao**, cho nó thời gian phục hồi và giảm phí tổn của các lần gọi vô ích. Tuy nhiên, **circuit breaker không tự giảm số lần fallback tới DB**. Bảo vệ nguồn cần thêm bulkhead, rate limiter, bounded queue và một chính sách trả lỗi/stale hợp lệ.

## 2. Mô hình cache và vị trí của circuit breaker

Một đường đọc cache-aside phổ biến:

```mermaid
flowchart LR
    A["API read"] --> L1["Caffeine L1"]
    L1 -->|MISS| B["Circuit breaker Redis READ"]
    B -->|CLOSED / permitted probe| R["Redis L2 GET"]
    B -->|OPEN / reject| F["Fallback policy"]
    R -->|HIT| X["Response"]
    R -->|MISS| S["Source load budget"]
    R -->|ERROR| F
    F --> S
    S --> DB["DB / authoritative source"]
    DB --> X
    L1 -->|valid HIT| X
```

**Phạm vi của breaker cần rõ ràng:** nó theo dõi Redis client GET hoặc một cache port được gọi từ ứng dụng, không nên lấy toàn bộ business method (bao gồm DB, authorization, serialization HTTP) làm thước đo lỗi Redis.

Nếu breaker bọc cả request handler, một lỗi validation 400 hoặc DB timeout có thể bị tính là Redis failure. Cơ chế khi đó sẽ OPEN nhầm, không giảm được lỗi đúng nơi.

### Tách ba khái niệm

- **Dependency khỏe hay không?** Circuit breaker quản lý Redis connectivity/latency.
- **Cached value có dùng được không?** TTL, source revision, key scope, serializer, authorization quyết định.
- **Đường thay thế có chịu tải nổi không?** Source budget và load shedding quyết định.

Chỉ trả lời một trong ba không đủ để phục vụ người dùng an toàn.

## 3. Circuit breaker là gì?

Circuit breaker là một **stateful guard** đứng trước lời gọi đến dependency. Nó ghi nhận kết quả những lời gọi được cho phép và quyết định có tiếp tục gọi hay từ chối nhanh.

Ba trạng thái chính:

| Trạng thái | Được gọi Redis? | Hành vi |
| --- | --- | --- |
| **CLOSED** | Có | Theo dõi success/failure/slow call trong cửa sổ |
| **OPEN** | Không, trừ cơ chế đặc biệt | Fast reject; chuyển sang fallback policy hoặc trả lỗi |
| **HALF_OPEN** | Một số probe giới hạn | Thăm dò phục hồi rồi CLOSE hoặc OPEN lại |

Một số thư viện còn có trạng thái quản trị như DISABLED, FORCED_OPEN hoặc METRICS_ONLY; đó không phải ba trạng thái vận hành bình thường và phải được dùng có kiểm soát.

**Circuit breaker không phải Redis lock, Redis TTL, distributed mutex hoặc hệ thống retry.** Nó là bộ quyết định có nên thực hiện một lời gọi dependency vào thời điểm này hay không.

## 4. Vòng đời CLOSED → OPEN → HALF_OPEN

```mermaid
stateDiagram-v2
    [*] --> CLOSED
    CLOSED --> OPEN: Failure/slow rate vượt ngưỡng và đủ mẫu
    OPEN --> HALF_OPEN: Hết thời gian chờ, được phép thử lại
    HALF_OPEN --> CLOSED: Probe đáp ứng tiêu chí phục hồi
    HALF_OPEN --> OPEN: Probe lỗi/chậm vượt tiêu chí
    CLOSED --> CLOSED: Ghi nhận các calls bình thường
    OPEN --> OPEN: Phần lớn calls bị từ chối nhanh
```

### CLOSED

- Tất cả requests được cấp permission vào dependency theo các guard khác.
- Ghi nhận kết quả thành công, lỗi được chỉ định, và slow calls.
- Khi window đủ `minimumNumberOfCalls` và tỷ lệ lỗi/chậm vượt ngưỡng, chuyển OPEN.

### OPEN

- Request không thử Redis GET trong phần lớn trường hợp, tránh trả giá mỗi timeout.
- Caller nhận một tín hiệu như `CallNotPermittedException` của Resilience4j hoặc một kết quả `CIRCUIT_OPEN` ở cache port.
- Policy quyết định dùng L1 hợp lệ, gọi DB có giới hạn hay fail fast.
- OPEN không đảm bảo Redis đang offline; có thể Redis đã phục hồi trong thời gian chờ.

### HALF_OPEN

- Chỉ cho số probe nhất định thử Redis, không mở 100% traffic ngay.
- Kết quả probes quyết định có CLOSE hay OPEN lại.
- Cần xem khả năng Redis có vừa restart/empty cache và liệu DB có chịu refill miss storm không.

**Transition không đồng nghĩa data freshness.** Redis bắt đầu trả PONG/GET thành công không chứng minh cached values mới nhất so với DB.

## 5. Ví dụ timeline một đợt timeout

```text
t=00s Redis GET p95 bình thường ~3ms. Breaker CLOSED.
t=10s Redis gặp network partition, GET timeout 200ms.
t=11s Số lỗi trong window đạt ngưỡng -> breaker OPEN.
t=11..21s Redis calls mới bị fast reject.
t=21s Breaker cho tối đa 5 HALF_OPEN probes.
t=21.1s 5 probes hoàn tất theo điều kiện đo.
t=21.2s Nếu đủ tốt -> CLOSED, nếu không -> OPEN.
t=22s Hệ thống vẫn phải kiểm soát cold misses, DB budget.
```

Đây là **timeline minh họa**, không phải timeout chuẩn của Spring Boot/Resilience4j. Chuyển trạng thái thực tế phụ thuộc traffic, số mẫu, configured thresholds, scheduler/caller behavior và loại exception.

Nếu trong OPEN hoàn toàn không có incoming request, một số implementation sẽ chuyển HALF_OPEN khi có request sau thời gian chờ, thay vì tự đổi đúng giây t=21. Không suy rằng luôn có background probe nếu không cấu hình.

## 6. Cache MISS không phải lỗi Redis

Một Redis GET trả nil vì key không tồn tại là **kết quả đúng**, không phải dấu hiệu Redis đang hỏng.

| Kết quả Redis GET | Kết quả ở cache port | Có tính breaker failure? |
| --- | --- | --- |
| Value tồn tại, valid | HIT | Không |
| Key không có | MISS | Không |
| Value hợp lệ biểu diễn NOT_FOUND | NEGATIVE_HIT | Không, nếu domain cho phép |
| Key hết TTL | MISS/EXPIRED | Không |
| Value source revision cũ | STALE | Thường không là Redis infrastructure failure |
| Redis connection refused | INFRA_ERROR | Có |
| Redis command timeout | TIMEOUT | Có |
| Redis auth failure | INFRA_ERROR/config incident | Thường có, đồng thời cảnh báo riêng |
| Payload không deserialize được | DESERIALIZE_ERROR | Tùy scope breaker; nên theo dõi riêng |
| Caller không có quyền | DENY | Không được bọc vào Redis failure |
| DB query lỗi khi cache miss | SOURCE_ERROR | Không tính là Redis failure |

**Phân loại trước khi đo.** Nếu mọi cache miss được ghi là failure, breaker sẽ OPEN chính lúc hệ thống cần warm-up, ngay cả khi Redis hoàn toàn khỏe.

### Vì sao stale không nhất thiết là Redis failure?

Redis có thể trả bytes đúng như đã được ghi, nhưng value thấp hơn `minimumRevision` do invalidation chưa tới. Đây là lỗi data freshness/policy — cần ngăn trả sai, song không thể kết luận TCP Redis đã lỗi.

Có thể tạo một breaker/policy riêng cho nghiêm trọng về payload/consistency, nhưng không trộn mọi sự kiện stale với network failure rồi tối ưu nhầm hạ tầng.

## 7. Timeout là điều kiện tiên quyết, không phải một tính năng tự động của breaker

Circuit breaker **không phải lúc nào cũng hủy hoặc giới hạn một lời gọi đang treo**. Nếu Redis GET mất 5 giây mà request deadline 300 ms, breaker chỉ nhìn thấy outcome quá muộn.

Cần timeout ở đúng tầng:

- TCP connect và TLS negotiation.
- Redis command timeout.
- Pool acquisition nếu client sử dụng borrowed connections.
- Total API request deadline.
- TimeLimiter cho asynchronous operations khi phù hợp.
- DB fallback query timeout và global source budget.

Ví dụ ngân sách cho API 350 ms:

| Khoản | Ngân sách minh họa |
| --- | ---: |
| Auth/validation/key build | 25 ms |
| Redis acquire nếu có | 20 ms |
| Redis GET + decode | 80 ms |
| DB fallback trong permit | 160 ms |
| Response/margin | 65 ms |
| **Tổng tuyến** | **350 ms** |

Đừng đặt Redis command timeout = 3 giây và nghĩ breaker sẽ bảo vệ API p99 = 350 ms. Mọi bước cần dùng **remaining request deadline**, không tự tiêu toàn bộ ngân sách đã khai báo khi caller gần hết thời gian.

## 8. Retry và circuit breaker: kết hợp sai có thể nhân tải

Giả sử Redis bắt đầu timeout. Mỗi logical GET được client retry ba lần:

```text
Logical API request
  -> Redis GET 200ms timeout
  -> retry 1 GET 200ms timeout
  -> retry 2 GET 200ms timeout
  -> DB fallback
```

Tổng riêng thời gian thử Redis có thể xấp xỉ 600 ms, vượt API SLO và nhân Redis request volume.

### Nguyên tắc

1. Không retry một GET timeout mù quáng nếu request deadline sắp hết.
2. Phân biệt retryable network event với permanent auth/config errors.
3. Có tổng retry budget theo request và global dependency.
4. Backoff + jitter để tránh retry đồng bộ; retry count nhỏ hoặc zero khi cache optional.
5. Breaker chỉ nên ghi nhận failure theo đơn vị **logical Redis attempt** phù hợp vị trí instrumentation.
6. Nếu retry nằm bên trong breaker, một call CB có thể gồm nhiều Redis tries; nếu retry bọc ngoài breaker, CB thấy từng attempt hoặc fast rejects tùy decorator order.
7. Test thứ tự decorators thực, không đoán từ vị trí annotation trong source.
8. Redis SET timeout có thể có **outcome không chắc chắn**: lệnh đã được server áp dụng dù client timeout; retry write cần idempotency/versioning.

Circuit breaker không tự thiết kế retry policy. Retry cho cache GET thường ít giá trị nếu DB fallback đã đủ an toàn và Redis thực sự unhealthy.

## 9. Bulkhead và rate limiter: bảo vệ những đường breaker không bảo vệ

Một breaker OPEN giúp **giảm gọi Redis**, nhưng API vẫn có thể nhận 50.000 requests/s.

Nếu mọi request bị OPEN đều xuống DB thì DB sụp. Cần:

- **Bulkhead:** giới hạn concurrency truy cập DB/source.
- **Rate limiter:** giới hạn source requests/s.
- **Queue bound:** số request được đợi permit hữu hạn.
- **Load shedding:** trả 429/503 hoặc fallback có kiểm soát khi không đủ capacity.
- **Circuit breaker riêng cho DB/upstream** nếu thật sự cần, độc lập Redis.
- **Single-flight:** gom các misses đồng key trước source load.
- **Cache admission:** tránh làm nóng hàng triệu viewer-specific keys ít dùng.

```mermaid
flowchart TD
    R["Redis GET error hoặc CIRCUIT_OPEN"] --> P{"Fallback được phép theo dữ liệu?"}
    P -- "Không: nhạy cảm" --> E["Fail closed hoặc lỗi phụ thuộc"]
    P -- "Có" --> B{"DB bulkhead + rate token?"}
    B -- "Không" --> F["Bounded rejection / safe stale nếu hợp lệ"]
    B -- "Có" --> S["Source read với deadline"]
    S --> V["Validate revision/authorization"]
    V --> O["Response"]
```

**Breaker bảo vệ Redis; bulkhead/rate limit bảo vệ DB.** Đây là hai mục đích khác nhau, cần cả hai khi cache miss/failure có thể tăng mạnh.

## 10. Caffeine L1 hợp lệ vẫn là tuyến cứu hộ hữu ích

Trong kiến trúc L1 Caffeine → L2 Redis:

- Nếu L1 HIT còn hợp lệ theo TTL, source revision và quyền: có thể trả ngay, không đi Redis.
- Nếu L1 MISS: hỏi Redis qua circuit breaker.
- Nếu Redis OPEN: có thể dùng DB bounded fallback hoặc policy được phép stale.
- Nếu L1 value đã stale về quyền/source revision, **không** trả chỉ để che Redis lỗi.
- Nếu Caffeine L1 chứa data per-pod, một Redis outage không làm mọi pod có cùng hotset.

Một cache local đã warm có thể giảm mạnh DB avalanche, nhưng phải phân biệt:

\[
\text{L1 hit} \neq \text{permitted stale fallback}
\]

Một key tồn tại trong Caffeine không chứng minh caller hiện tại được phép xem value. Với account permission, checkout price, quyền bị revoke hoặc dữ liệu cần strong freshness, phải kiểm current authorization/source semantics riêng.

### L1 circuit breaker có cần không?

Caffeine đơn thuần là in-process map/cache; nó thường không có dependency network để breaker theo dõi. Loader của Caffeine có thể gọi DB/Redis và bị chậm, nhưng breaker nên bọc **dependency call/loader**, không đánh dấu Caffeine map hỏng chỉ vì source lỗi.


## 11. Đường đọc khi Redis liên tục lỗi: state và response policy

Thiết kế một hàm tra cứu trả về kết quả có kiểu tường minh:

```text
CacheLookup<T>:
  HIT(value, sourceRevision)
  NEGATIVE_HIT(existenceRevision)
  MISS
  STALE(value, reason)
  INFRA_ERROR(cause)
  CIRCUIT_OPEN
  INVALID_PAYLOAD(cause)
```

Mục tiêu là **không dùng `null` cho mọi trường hợp**. Nếu `null` vừa nghĩa “không có key”, vừa nghĩa “Redis timeout”, caller sẽ tưởng tất cả cache errors là miss và có thể nạp DB không giới hạn.

Một đường xử lý gợi ý:

```text
read(subject, minRevision)
  authorize request if needed
  L1 valid hit? -> return
  Redis circuit state OPEN?
      -> skip Redis
      -> fallbackPolicy(subject, minRevision)
  Redis GET permitted:
      HIT valid -> populate L1 with valid deadline -> return
      HIT stale -> reject -> bounded source load
      MISS -> bounded source load
      TIMEOUT / INFRA_ERROR -> record breaker failure,
                               fallback policy
  fallbackPolicy:
      check classification and allowed staleness
      acquire source permit & respect remaining deadline
      DB read / authoritative source
      version-aware L1/L2 populate if still valid
      return or bounded failure
```

**CIRCUIT_OPEN là kết quả vận hành của dependency**, không phải value của hồ sơ hoặc business `404`.

## 12. CLOSED: chọn ngưỡng dựa trên tỷ lệ lỗi, không đếm thô

Giả sử cấu hình:

- Sliding window 50 lời gọi.
- Ít nhất 20 lời gọi trước khi được xét chuyển OPEN.
- Failure-rate threshold 50%.
- Timeout Redis GET được tính là failure.
- HIT/MISS hợp lệ được tính là success.

Với 50 lời gọi đủ mẫu, nếu 30 timeout và 20 success:

\[
\text{failureRate}=\frac{30}{50}\times100\%=60\%
\]

Tỷ lệ 60% vượt 50%, breaker có thể chuyển OPEN theo cấu hình và cách thư viện đánh giá kết quả. Nếu chỉ có 3 lời gọi và cả 3 timeout, min-calls 20 có thể khiến breaker chưa mở dù tỷ lệ quan sát là 100%.

### Vì sao cần minimumNumberOfCalls?

Một dependency ở staging nhận 1 request/phút. Chỉ một lỗi ngẫu nhiên sẽ cho failure rate 100% nếu không yêu cầu số mẫu tối thiểu. Điều này gây false-positive circuit trip.

### Nhưng min-calls quá cao cũng có hại

Ở production mới cold-start, 1.000 requests đã timeout trước khi đủ 1.000 samples có thể làm cạn HTTP workers. Chọn min-calls dựa trên throughput, deadline và mức tải xấu tối đa chấp nhận.

**Failure-rate threshold không thể thay timeout.** Một Redis GET bị treo sẽ chưa được tính thành failure cho tới khi kết thúc hoặc bị timeout/huỷ đúng cách.

## 13. Count-based và time-based sliding window

**Count-based:** quan sát N lời gọi gần nhất.

- Ở traffic cao, window 100 calls có thể chỉ đại diện vài mili giây.
- Ở traffic thấp, 100 calls có thể kéo dài hàng giờ.
- Phản ứng nhanh theo số lần gọi, nhưng nhạy với burst ngắn khi window nhỏ.

**Time-based:** quan sát lời gọi trong N giây gần nhất.

- Dễ so với time-based SLO và failover windows.
- Traffic cực thấp cần min-calls để không trip vì một mẫu.
- Traffic cực cao có thể chứa rất nhiều calls trong cùng cửa sổ thời gian.

| Workload | Cân nhắc |
| --- | --- |
| 30.000 GET/s tới Redis | Time-based vài giây hoặc count-based đủ lớn để tránh nhiễu |
| 5 GET/s service nội bộ | Time-based với min-calls phù hợp |
| Spike hàng loạt timeout | Cần trip đủ nhanh trước worker saturation |
| Periodic batch mỗi 10 phút | Sliding window cần phù hợp và có timeout/bulkhead riêng |
| Many Redis shards | Không để lỗi một shard làm toàn cluster OPEN nếu còn routes khỏe |

Không có một bộ số `50/20/50%` thích hợp cho mọi workload. Benchmark và fault injection mới có thể xác định false-trip/slow-trip trade-off.

## 14. Slow-call rate: Redis không timeout nhưng vẫn gây nghẽn

Một Redis command thường 2–5 ms, sau sự cố network tăng lên 180 ms nhưng chưa vượt timeout 250 ms.

Mọi lời gọi đều “thành công”, nên failure rate có thể bằng 0. Tuy nhiên API p99 vẫn vượt SLO và request concurrency dâng cao.

Có thể dùng:

- `slowCallDurationThreshold`: ngưỡng để coi một permitted call là slow.
- `slowCallRateThreshold`: tỷ lệ calls chậm gây trip sau min-calls.
- Redis command timeout là giới hạn riêng; slow-call threshold không nhất thiết tự hủy command.

Ví dụ:

```text
100 calls trong sliding window
80 calls hoàn tất trong 160ms
20 calls hoàn tất trong 4ms
slowCallDurationThreshold = 100ms
slowCallRate = 80%
slowCallRateThreshold = 60%
=> có thể OPEN dù tỷ lệ Redis exceptions = 0%.
```

**Đo thời gian bên trong Redis port**, không bọc cả DB fallback vào slow-call latency của Redis. Nếu không, breaker sẽ mở vì DB chậm, còn Redis vẫn khỏe.

## 15. OPEN: xử lý CallNotPermitted như một đường riêng

Với Resilience4j, một breaker đang OPEN thường từ chối calls bằng tín hiệu như `CallNotPermittedException`. Đây không phải một exception cho thấy Redis vừa lỗi ở lần gọi hiện tại: **Redis chưa được gọi**.

Ưu tiên:

1. Ghi metric `cache_circuit_rejected_total` theo logical dependency.
2. Chuyển tới fallback policy có budget.
3. Không retry Redis theo vòng lặp vì “circuit open”; việc này tạo nhiều fast exceptions/log noise.
4. Không ghi mỗi rejection thành Redis network failure mới.
5. Không làm lộ stack trace nội bộ cho API clients.
6. Không tự phát sinh một `404 Not Found`.
7. Không tìm cách khởi tạo Redis connection mới để vượt breaker.

### Điều gì xảy ra nếu tất cả instances OPEN?

Mỗi app pod có breaker riêng có thể cùng phát hiện lỗi và cùng chuyển OPEN. Redis sẽ được giảm traffic; nhưng **source DB có thể đồng loạt bị hỏi**. Phải có nguồn ngân sách ở cấp fleet, hoặc phân bổ per-pod budgets dựa trên capacity có headroom và phản hồi load shedding.

## 16. HALF_OPEN: có phép thử nhưng không mở floodgate

Khi thời gian chờ OPEN kết thúc, breaker có thể cho một số calls thử Redis.

Nếu cấu hình:

```text
permittedNumberOfCallsInHalfOpenState = 5
```

thì mỗi breaker instance có thể thử tối đa 5 permitted calls trước khi có đủ dữ liệu quyết định, tùy library semantics. Requests khác trong HALF_OPEN có thể bị từ chối cho tới khi quyết định được đưa ra.

### Tình huống nguy hiểm

- Có 40 pods.
- Mỗi pod cho 5 HALF_OPEN probes.
- Mỗi pod thử cùng lúc Redis đang khởi động.
- Tổng số probe tiềm năng 200 concurrent commands.
- Khi CLOSE, 40 pods xả hàng nghìn Redis GETs cùng lúc.
- Redis có thể trả MISSES vì dataset vừa mất sau restart, làm DB tải cao dù GET success.

**Probe GET thành công không đồng nghĩa cache warm.** Ngoài tính khả dụng của Redis, cần kế hoạch traffic ramp, warm-up và source fallback budget.

### Giảm đồng bộ hóa

- Cho OPEN wait duration có jitter ở hệ thống hỗ trợ/config riêng.
- Giảm số probes mỗi instance.
- Dùng global load budget ở đường hồi phục.
- Không để một key test hỏng/thiếu dữ liệu thành Redis failure nếu MISS là hợp lệ.
- Xác định probe đại diện cho GET/path/serializer/topology thay vì chỉ TCP PING.

## 17. Probe thành công là điều kiện kỹ thuật, không phải data consistency

Có nhiều cấp kiểm tra:

| Probe | Chứng minh điều gì? | Không chứng minh điều gì? |
| --- | --- | --- |
| TCP connect | Network socket mở | AUTH, GET, cache values |
| Redis PING | Server nhận/trả lệnh cơ bản | Memory pressure, GET p99, đúng dữ liệu |
| GET synthetic key | Read path chạy | Schema của mọi cache region |
| GET + deserialize test envelope | Client/serializer cơ bản hoạt động | Tenant/ACL, source revision mới nhất |
| Representative real GET | Một số routes hoạt động | Toàn bộ Redis Cluster shards |
| Source revision comparison | Một snapshot có đủ version | Mọi values toàn hệ thống đều đúng |

HALF_OPEN nên chọn lời gọi đủ đại diện cho dependency, không cần rò nội dung nhạy cảm để probe. Tránh PING liên tục trực tiếp qua breaker nếu toàn bộ application GET khác đường có timeout/command semantics khác.

**Không dùng circuit state CLOSED làm cờ “dữ liệu đã nhất quán”.** Đây chỉ là trạng thái dependency health theo tiêu chí được chọn.

## 18. Spring Cache không tự có circuit breaker

Một method:

```java
@Cacheable(cacheNames = "productSummary", key = "#tenantId + ':' + #id")
public ProductSummary get(String tenantId, String id) {
    return repository.load(tenantId, id);
}
```

không tự có Redis circuit breaker chỉ vì dependency Resilience4j nằm trên classpath.

Trong Spring Cache abstraction, cache lookup có thể xảy ra **trước khi body của method được gọi**. Nếu muốn breaker bao quanh Redis GET:

- Trang bị breaker tại adapter/port thực hiện Redis GET.
- Hoặc custom `Cache`/`CacheManager` đã decorate Cache operations đúng scope.
- Hoặc dùng một explicit read coordinator L1/L2/DB thay vì hoàn toàn trông chờ annotation.
- Nếu dùng `@CircuitBreaker` và `@Cacheable` cùng method, phải kiểm tra thứ tự AOP advice thực; một advice có thể không bao lấy thao tác Redis như bạn nghĩ.

### Bẫy CacheErrorHandler

Spring Cache có `CacheErrorHandler` để xử lý lỗi get/put/evict/clear. Nếu handler **nuốt exception GET**, framework có thể tiếp tục chạy method như cache miss. Khi đó:

- Redis timeout có thể bị coi là MISS.
- Redis breaker ở service layer có thể không nhìn thấy lỗi đã bị nuốt.
- DB load tăng không giới hạn.
- Khi framework cố put kết quả, Redis có thể lại lỗi.
- Không phân biệt “cache key không tồn tại” với “Redis unavailable”.

**Không triển khai “mọi cache error -> ignore -> DB” khi chưa có global source budget và metric lỗi cache.**

## 19. Resilience4j: cấu hình một Redis READ circuit breaker

Ví dụ minh họa Spring Boot với Resilience4j properties:

```yaml
resilience4j:
  circuitbreaker:
    instances:
      redisRead:
        slidingWindowType: COUNT_BASED
        slidingWindowSize: 50
        minimumNumberOfCalls: 20
        failureRateThreshold: 50
        slowCallRateThreshold: 60
        slowCallDurationThreshold: 120ms
        waitDurationInOpenState: 15s
        permittedNumberOfCallsInHalfOpenState: 5
        automaticTransitionFromOpenToHalfOpenEnabled: false
```

Ý nghĩa:

- Xét window gần nhất 50 permitted calls đã hoàn tất.
- Chưa trip dựa trên rate trước khi có đủ 20 calls.
- Failure rate ≥ 50% hoặc slow-call rate ≥ 60% (theo semantics thư viện) có thể OPEN.
- Call lâu hơn 120 ms được tính slow theo metric này.
- OPEN khoảng 15 giây trước khi cho phép HALF_OPEN trials.
- HALF_OPEN có tối đa 5 permitted calls để xác định khả năng phục hồi.
- Với `automaticTransitionFromOpenToHalfOpenEnabled=false`, việc chuyển HALF_OPEN có thể được kích hoạt khi có lời gọi phù hợp sau thời gian chờ, thay vì background timer.

**Các con số chỉ phục vụ ví dụ**, không phải cấu hình production đề xuất. Tên properties và tích hợp auto configuration phụ thuộc version Resilience4j + Spring Boot. Cần kiểm metadata của dependency **trong project thực**, và kiểm breaker instance đã được tạo với giá trị mong đợi khi startup.

### Lỗi quan trọng trong cấu hình

Chỉ có properties **không đủ** nếu không có một điểm trong code thực sự gọi qua breaker tên `redisRead`. Một YAML khai báo breaker không tự bọc mọi lệnh Spring Data Redis hoặc tất cả `@Cacheable`.

## 20. Resilience4j: code minh họa khoanh đúng Redis dependency

Một adapter explicit cho Redis GET:

```java
import io.github.resilience4j.circuitbreaker.CircuitBreaker;
import io.github.resilience4j.circuitbreaker.CallNotPermittedException;
import java.util.Optional;
import java.util.function.Supplier;

public final class GuardedRedisReader<V> {
    private final CircuitBreaker redisReadBreaker;
    private final RedisReadPort<V> redis;

    public GuardedRedisReader(
            CircuitBreaker redisReadBreaker, RedisReadPort<V> redis) {
        this.redisReadBreaker = redisReadBreaker;
        this.redis = redis;
    }

    public CacheLookup<V> get(String key) {
        try {
            Supplier<Optional<V>> call =
                CircuitBreaker.decorateSupplier(
                    redisReadBreaker,
                    () -> redis.get(key)); // Kết quả MISS = Optional.empty()

            Optional<V> value = call.get();
            return value.map(CacheLookup::hit)
                        .orElseGet(CacheLookup::miss);
        } catch (CallNotPermittedException open) {
            return CacheLookup.circuitOpen();
        } catch (RedisTransportException transport) {
            return CacheLookup.infrastructureError(transport);
        }
    }
}
```

Đây là **code khung**: `RedisReadPort`, `CacheLookup` và `RedisTransportException` do ứng dụng định nghĩa; adapter thấp hơn phải dịch chính xác network/timeout exceptions thành `RedisTransportException`. Phải cấu hình `recordExceptions`/exception predicate ở breaker để Redis failures được tính, còn những lỗi domain không làm breaker tripped nhầm.

### Bất biến của đoạn code

- `Optional.empty()` là GET MISS, được tính successful invocation đối với Redis dependency.
- Redis transport exception được ném **bên trong decorator** để breaker nhìn thấy.
- `CallNotPermittedException` được bắt **bên ngoài** decorator và phân loại CIRCUIT_OPEN.
- Bất kỳ payload validation/business authorization nào nên diễn ra ở lớp khác, sau khi có bytes/value phù hợp.
- Fallback DB không nằm trong decorator, nên DB timeout không được tính là Redis failure.
- Nếu Redis client đã nuốt/chuẩn hóa transport exception thành `Optional.empty()`, breaker **không thể thấy lỗi**.

Một adapter production cần cả deadline/cancellation, circuit configuration registry, retries, metrics, defensive parsing, tenant scope và test Spring/Redis thật.


## 21. @CircuitBreaker trên service method: dễ bọc sai chỗ

Một cấu hình trông hợp lý:

```java
@CircuitBreaker(name = "redisRead", fallbackMethod = "fallback")
@Cacheable(cacheNames = "productSummary", key = "#id")
public ProductSummary getProduct(String id) {
    return repository.load(id);
}
```

**Không nên sử dụng như production recipe** nếu chưa xác minh advisor ordering và ranh giới:

- `@Cacheable` có thể trả ngay cache HIT nên method body không chạy.
- Nếu Redis GET lỗi bên trong caching advice, nó có thể xảy ra **ngoài vùng** mà `@CircuitBreaker` đang đo, tùy thứ tự proxies/aspects.
- Nếu cache miss hợp lệ dẫn tới DB method, lỗi DB có thể khiến breaker mang tên `redisRead` OPEN mặc dù Redis GET khỏe.
- `fallbackMethod` có thể vô tình đọc DB không giới hạn mỗi lần circuit OPEN.
- Error handler của Spring Cache có thể nuốt GET exception trước khi Resilience4j thấy.

### Cách thiết kế dễ kiểm chứng hơn

Tạo adapter riêng:

```text
AuthorizedBusinessService
  -> CacheReadCoordinator
      -> Caffeine L1
      -> GuardedRedisReadPort      [CircuitBreaker redisRead]
      -> BudgetedSourceReadPort    [Bulkhead + rate limit + deadline]
```

Ở lớp này Redis call có kiểu và exception chính xác. Business method chỉ nhận CacheLookup, quyết định có được fallback hay phải fail closed.

**Một method có nhiều annotations không chứng minh chính sách resilience hoạt động theo thứ tự bạn muốn.** Hãy test bằng fake Redis timeout và assert cache port không còn được gọi sau breaker OPEN.

## 22. Cache read và cache write không nhất thiết chung một breaker

Tách khái niệm:

- `Redis GET` cho phép hồi đáp cache HIT/MISS.
- `Redis SET` dùng để populate cache.
- `Redis DEL/UNLINK` dùng để invalidate.
- `Redis PUBLISH` hoặc stream/event operation dùng cho đồng bộ L1, nếu được chọn.
- Redis Lua/script hoặc transactions có thể có correctness semantics riêng.

**Một breaker duy nhất cho toàn Redis** đơn giản hơn nhưng có thể làm mất cả đường invalidation khi read path lỗi. Điều này đặc biệt nguy hiểm nếu DB commit thành công mà invalidate Redis bị chặn vô thời hạn.

### Ví dụ tình huống

```text
Redis GET timeout nhiều lần -> redisReadBreaker OPEN.
Một update DB rev60 xảy ra.
Ứng dụng cần invalidate key Redis và gửi L1 event.
Nếu dùng cùng breaker OPEN chặn cả DEL:
  key rev59 có thể còn đó.
Khi GET breaker CLOSE, old key rev59 có thể lại hit.
```

Cần thiết kế các đường riêng:

| Hoạt động | Breaker/policy | Tính đúng đắn |
| --- | --- | --- |
| GET | redisRead breaker | Cache miss/error fallback trong budget |
| SET cache-aside | redisWrite breaker hoặc best-effort policy có giám sát | Không ghi lùi source revision |
| DEL/invalidation | Reliable invalidation pipeline, retry/outbox/reconcile | Không được âm thầm bỏ rồi coi như hoàn tất |
| WRITE-THROUGH | Không tự skip cache write như cache-aside | Xem contract commit, dual-write, compensation |
| Publish L1 invalidation | Durable event/reconnect/replay theo policy | Không mất permission/revision update |

Nếu tất cả commands đều đi cùng Redis primary và lỗi chung, breaker tách riêng không làm server khỏe hơn. Tuy vậy nó giúp **không đánh đồng read optimization với mutation correctness**.

## 23. Cache-aside vs write-through khi Redis đang OPEN

### Cache-aside

Nguồn DB có thẩm quyền. Khi SET cache thất bại, một request đã đọc DB vẫn có thể trả dữ liệu đúng; cache chỉ bị lạnh hơn.

Nhưng nếu DB update thành công, Redis DEL thất bại, key cũ có thể tồn tại và bị dùng lại sau circuit CLOSE. Cần:

- After-commit invalidation có retry/durable event.
- Revision floor hoặc versioned keys.
- Không trả stale nếu phiên bản thấp hơn hợp đồng.
- Reconcile khi cache phục hồi.

### Write-through / write-behind

Khi cache nằm trong đường ghi hoặc là nơi giữ write buffer, việc circuit OPEN có thể ảnh hưởng semantics nghiêm trọng:

- Ghi DB thành công nhưng cache write không thành công.
- Cache write thành công nhưng DB commit rollback.
- Write-behind queue không được flush do Redis lỗi.
- Caller nhận ACK dù dữ liệu chưa đến source có thẩm quyền.

**Không đơn giản “ignore cache exception” cho đường ghi** mà chưa phân loại cache là optional hay nằm trong consistency contract. Nếu Redis chứa dữ liệu write-behind chưa được persist, circuit OPEN còn có thể là vấn đề mất dữ liệu, không chỉ latency.

Một breaker phục vụ read path không đồng nghĩa với một transaction coordinator.

## 24. Negative caching khi Redis lỗi: không cache timeout thành NOT_FOUND

Giả sử:

```text
GET customer:17 -> Redis timeout
Code catch(Exception) -> return null
Controller hiểu null -> 404
Global @Cacheable caching null -> negative cache 5 phút
```

Khi Redis phục hồi, request vẫn có thể bị trả 404 dù source DB có customer.

Phân biệt:

| Lý do | Có thể negative-cache? |
| --- | --- |
| DB/source xác nhận không tồn tại | Có thể, với TTL và key scope phù hợp |
| Redis GET trả nil | **Chưa đủ** để kết luận DB không có dữ liệu |
| Redis timeout | Không |
| Breaker OPEN | Không |
| Redis deserialize error | Không |
| DB timeout | Không |
| Authorization denied | Không được trộn với global existence cache |
| Source returned 404 from authoritative valid lookup | Cân nhắc semantics CREATE/RESTORE/tenant |

**Circuit breaker cần giữ nguyên thông tin ERROR** để cache-aside coordinator không vô tình đi vào nhánh negative caching.

## 25. Stale fallback: chỉ khi data contract cho phép

Khi Redis OPEN, một số hệ thống muốn phục vụ Caffeine L1 entry đã quá TTL để tránh DB QPS. Đây là chiến lược **stale-on-error** ở tầng ứng dụng, khác việc Redis GET không hoạt động.

Có thể phù hợp với:

- Public catalog đã công bố allowable staleness.
- Article metadata không quyết định quyền.
- Avatar/ảnh public không nhạy cảm khi chậm đổi.
- Static feature rollout không yêu cầu nhất quán tức thời.

Không nên dùng stale fallback cho:

- Quyền truy cập đã có thể bị revoke.
- Giá chốt đơn, giao dịch, số dư/hạn mức tại bước quyết định.
- Session validity, account suspension, credential revocation.
- Những dữ liệu luật định phải phản ánh update ngay.
- Response chứa fields cá nhân mà chủ thể có thể thu hồi công khai.

### Stale envelope

Một giá trị có thể mang:

```json
{
  "sourceRevision": 2401,
  "schemaVersion": 3,
  "cachedAt": "2026-12-05T02:00:00Z",
  "validUntil": "2026-12-05T02:00:30Z",
  "maximumStaleUntil": "2026-12-05T02:01:00Z",
  "visibilityScope": "PUBLIC",
  "payload": {
    "displayName": "Sample item"
  }
}
```

Đây là **data-envelope minh họa**, không phải cơ chế mà Caffeine/Redis/Spring Cache tự tạo. Deadline từ đồng hồ khác nhau cần xử lý clock skew; `cachedAt` không chứng minh source revision hiện hành.

**Cần giới hạn stale tuyệt đối và đúng loại dữ liệu.** Nếu Redis lỗi kéo dài 20 phút, không được reset `maximumStaleUntil` mỗi khi đọc L1 để biến thành stale vô hạn.

## 26. Stale-while-revalidate và stale-if-error không thay breaker

HTTP có các directive như:

```http
Cache-Control: public, max-age=60, stale-while-revalidate=30
```

hoặc:

```http
Cache-Control: public, max-age=60, stale-if-error=120
```

Chúng tác động lên HTTP caches (browser/CDN/proxies) khi provider và policy cho phép; **không tự cài một Redis circuit breaker trong Spring Boot**.

Ngược lại, Redis breaker OPEN không tự quyết định một CDN còn fresh hay đang phục vụ stale. Một response CDN cache hit có thể không đi qua ứng dụng.

### Phối hợp

1. Phân loại dữ liệu public/private.
2. Nếu dữ liệu public chấp nhận stale, xác định freshness SLO end-to-end.
3. Redis/Caffeine fallback có bounded staleness tại origin nếu policy cho phép.
4. CDN stale window riêng không được làm vượt tổng mức chấp nhận.
5. Invalidation/source revision path được thiết kế để tránh refill CDN bằng bản cũ.
6. Không bật stale-if-error cho HTTP response quyền truy cập/checkout/private data trái hợp đồng.

**Circuit breaker điều khiển lời gọi dependency; HTTP stale directives điều khiển cached HTTP representation.** Hai chính sách phải phối hợp nhưng không tự thay thế.

## 27. Breaker scope: theo operation, dependency, shard hay tenant?

Một instance `redisRead` chung cho cả hệ thống có thể quá rộng hoặc phù hợp tùy topology.

### Một Redis standalone

Một breaker read cho Redis dependency thường hợp lý, vì mọi GET cùng một instance endpoint.

### Redis Cluster nhiều primary

Nếu chỉ một shard/node có lỗi, breaker global có thể chặn GET tới tất cả các slots, làm mất hit rate và tăng DB QPS hơn cần thiết.

Có thể tổ chức per logical cluster endpoint/shard routing **nếu có thể xác định chính xác partition và quản lý số lượng breaker**. Tuy nhiên:

- Redis MOVED/ASK thay slot ownership; breaker gắn node cũ có thể không còn phù hợp.
- Cluster client tự retry/redirect có semantics riêng.
- Một Redis timeout của routed request có thể khó quy chính xác node khi topology đang đổi.
- Per-key breaker là anti-pattern (cardinality khổng lồ).
- Per-tenant breaker có thể hữu ích cho noisy tenant isolation, nhưng không nhất thiết phản ánh Redis infrastructure health.

### Gợi ý chọn granularity

| Granularity | Ưu điểm | Chi phí |
| --- | --- | --- |
| Một breaker cho shared Redis | Đơn giản, rẻ | Mất availability của shard còn khỏe |
| Một breaker cho Redis READ + một WRITE | Phân semantics | Không chia shard |
| Breaker theo backend/shard group | Cô lập partial failure | Routing/config/recovery phức tạp |
| Breaker theo cache region | Policy theo data class | Nhiều regions dùng chung Redis, có thể trip không đồng bộ |
| Breaker cho từng key | Hầu như không hợp lý | Memory/cardinality cực lớn |

**Breaker scope nên tương ứng failure domain**, không chỉ tổ chức class/code. Bổ sung latency/error metrics để quyết định partition hợp lý.

## 28. Local breaker trên mỗi pod hay shared circuit state?

Resilience4j CircuitBreaker thông thường lưu state trong process JVM. Với 20 Spring Boot pods:

- Pod A có thể OPEN, Pod B còn CLOSED vì cửa sổ mẫu khác nhau.
- Một pod idle có thể không phát hiện Redis outage cho tới lúc nhận traffic.
- 20 pods có thể cùng chuyển HALF_OPEN sau thời gian chờ.
- Khi Redis recovery, mỗi pod đóng breaker theo probes riêng.
- Một số pods có failure-rate do network segment, không phải Redis server toàn cục.

Điều này **không tự sai**; local circuit thường đơn giản, tránh phụ thuộc state-sharing khi Redis đã lỗi. Nhưng khi fleet rất lớn, cần tránh coordinated recovery storm và hiểu routing.

### Có nên lưu circuit state trong Redis?

Không nên mặc định. Nếu Redis chính là dependency đang lỗi, dùng Redis để đọc/ghi breaker state có thể làm breaker **không hoạt động đúng lúc cần nhất**.

Muốn fleet-wide feedback có thể dùng:

- Global source budget qua cơ chế độc lập (hoặc conservative per-pod quotas).
- Gateway load shedding.
- Metrics/alerting và manual operation guard.
- Shared health control plane độc lập, nếu thật sự cần.

**Một local breaker là health estimate của instance**, không phải nguồn chân lý duy nhất cho toàn Redis Cluster.

## 29. Circuit breaker khác distributed lock và cache stampede protection

Một hot key hết hạn:

```text
1000 requests cùng GET product:p17
Redis khỏe -> 1000 GET MISSES
DB bị 1000 loads nếu không có coalescing
Redis breaker vẫn CLOSED vì GET trả MISS hợp lệ
```

Vì MISS không phải Redis failure, circuit breaker sẽ **không ngăn** tình huống này.

Cần:

- Per-key single-flight ở Caffeine/loader.
- Distributed single-flight/lease nếu cần giữa pods, kèm fencing khi lease hết.
- Global DB QPS/concurrency budget.
- TTL jitter/prewarm cho nhiều key hết cùng lúc.
- Admission/negative-cache có điều kiện.

Ngược lại khi Redis outage:

```text
1000 requests Redis timeout
Breaker OPEN sau đủ samples
1000 request còn lại không gọi Redis
Nhưng vẫn có thể cùng rơi xuống DB nếu fallback mù
```

**Circuit breaker chống request vô ích tới dependency hỏng; single-flight chống duplicate source loads; bulkhead chống source overload.** Không nên dùng một cơ chế làm tên gọi cho cả ba.

## 30. Response policy khi circuit OPEN

Khi Redis không thể dùng, lựa chọn response không thể đồng nhất cho mọi cache region.

| Loại dữ liệu | Policy hợp lý để đánh giá |
| --- | --- |
| Public catalog | L1 valid hit; bounded DB; có thể stale nếu có hard limit và SLO cho phép |
| Static content | CDN/browser cache theo HTTP policy; origin có thể dùng nguồn asset bất biến |
| Feature config hiển thị | Có thể có last-known-good snapshot nếu policy chấp nhận |
| Quyền truy cập/account disabled | Authoritative check, fail closed khi không thể xác minh |
| Order status theo user | Authz không bị bỏ qua; DB bounded/read replica đúng revision |
| Checkout price | Không dùng stale làm giá chốt; source-authoritative hoặc fail fast |
| Inventory hiển thị | Có thể cho hiển thị stale có nhãn; lúc đặt hàng phải kiểm nguồn |
| Session/token/credential | Không cache stale để cho phép hành động |
| Public negative NOT_FOUND | Chỉ dùng negative hit đã được nguồn xác nhận và còn hợp lệ |
| Data critical về consistency | Không cho stale fallback chỉ vì Redis OPEN |

### Tín hiệu tới caller

- 200 khi có dữ liệu hợp lệ theo contract.
- 429 khi request bị giới hạn theo chính sách rate limit.
- 503 khi dependency/source không đáp ứng và không có fallback an toàn.
- 403/404 chỉ khi authz/business thực sự quyết định, không do Redis timeout.
- HTTP Retry-After có thể hữu ích khi server overload theo policy, nhưng không dùng để hứa một thời điểm phục hồi không chắc.

**Không đổi mọi `CallNotPermittedException` thành 404 hoặc response data stale.** Đây là đường rẽ bảo vệ hệ thống, không phải kết quả nghiệp vụ.


## 31. Redis phục hồi nhưng cache còn lạnh: breaker CLOSED vẫn nguy hiểm

Giả sử Redis vừa restart và dataset cache trống:

```text
OPEN (Redis unreachable)
    |
    | Redis restart completes
    v
HALF_OPEN -> 5 GETs
    |
    | 5 GETs trả nil nhanh, không có exception
    v
CLOSED
    |
    | 20.000 GET/s, 90% MISS vì Redis cold
    v
DB load spike nếu không giới hạn
```

Ở đây breaker hoạt động **đúng**: nó đo transport health, Redis GET nil thành công. Nhưng việc Redis khỏe không bảo đảm hit rate hoặc DB capacity.

### Chính sách warm-up sau recovery

- Giữ global source rate/concurrency budget độc lập breaker.
- Prewarm hot keys từ nguồn theo batch/rate đã tính.
- Caffeine L1 còn valid có thể giảm cold misses.
- Dùng request coalescing/hot-key single-flight.
- Có admission policy: không fill những cold keys chỉ đọc một lần.
- Tăng traffic/canary capacity theo từng giai đoạn nếu gateway cho phép.
- Giám sát Redis MISS rate, DB pool wait, fallback rejects, p95/p99.
- Khi Redis memory/persistence bị mất, xác định có nên phục hồi snapshots không; không coi restored stale data mặc định hợp lệ.

**Một tiêu chí “CLOSED tức hệ thống phục hồi” là thiếu**; hệ thống chỉ thực sự hồi phục khi API SLO, DB headroom và correctness đều đạt.

## 32. Sentinel, Redis Cluster và failover: phân biệt loại lỗi

Redis topology ảnh hưởng cách client thấy sự cố:

| Sự kiện | Client có thể thấy | Cách suy luận |
| --- | --- | --- |
| Standalone Redis process dừng | Connection refused/timeout | Infrastructure failure |
| Sentinel leader election | Connection reset, re-discovery delay | Transient availability event |
| Redis Cluster reshard | MOVED/ASK redirect | Driver xử lý đúng là operation routing, không tự là outage |
| Primary failover | READONLY error, reconnect, replica lag | Phải refresh routing; không lấy stale replica làm strong read |
| Network partition một AZ | Chỉ vài pods lỗi | Per-pod breaker có thể khác nhau |
| Redis CPU saturation | Lệnh chậm, đôi khi timeout | Slow-call and failure rate |
| Memory maxmemory eviction | Nhiều GET misses | Không phải transport failure |
| Client pool exhausted | Chờ connection quá lâu | Local resource/capacity failure |
| Serializer schema mismatch | Decode exception | Payload/version incident, không chắc Redis server hỏng |

### Redis Cluster redirects

Nếu client cluster-aware xử lý MOVED/ASK nội bộ và GET thành công, breaker thường nên ghi nhận success của **logical Redis operation**. Nếu redirect lặp vô hạn do misconfiguration hoặc slot map không cập nhật dẫn đến timeout/exception, đó là failure đáng đo.

**Không ghi nhận một redirect hợp lệ như lỗi Redis** rồi mở toàn cluster breaker. Mọi lệnh multi-key cross-slot cũng cần được thiết kế phù hợp; một CROSSSLOT lỗi lập trình không nên bị nhầm thành network outage mà retry mãi.

### Replica reads

Redis replication thường asynchronous. Chuyển read sang replica để “đỡ lỗi primary” có thể dẫn tới source revision cũ. Với catalog public có thể chấp nhận; với permission, quyền bị revoke hoặc read-your-writes cần primary/source/version floor thích hợp.

## 33. Pool saturation và Redis server error là hai failure domains

Một số hệ thống dùng connection pooling, còn một số Redis clients (ví dụ Lettuce regular async operations) có thể multiplex trên connection theo thiết kế.

Phân biệt:

- Redis server thực sự chậm.
- Connection pool đã cạn do caller không trả connection.
- Thread pool ứng dụng bị đầy.
- Client retry giữ nhiều connections.
- Timeout bị tiêu trong DNS/TLS setup.
- Redis command timeout do network, không phải Redis CPU.
- Hệ thống chậm ở JSON deserialization sau GET.

Nếu đặt breaker quanh toàn bộ `get(key)` adapter bao gồm pool wait và decode, nó có thể mở do lỗi client resource/serializer, không do Redis availability. Điều đó **có thể vẫn là hành vi bảo vệ hữu ích**, nhưng alert/metrics phải phân loại nguyên nhân đúng để chữa đúng.

### Ví dụ chẩn đoán

```text
redisReadBreaker = OPEN
redis_command_p99 = 5ms (những calls tới được server)
client_pool_wait_p99 = 450ms
pool_active = max, pool_idle = 0
server_cpu = 20%
```

Nguyên nhân có thể là leak/pool sizing/queue overload tại app, không phải Redis server. Tăng Redis CPU capacity không sửa nguyên nhân này.

**Đừng chỉ nhìn breaker state rồi khẳng định “Redis down”.** Breaker là detector theo configured outcomes, không phải source diagnosis.

## 34. Circuit breaker và TimeLimiter trong synchronous vs async code

Một Spring MVC service có thể gọi Redis qua synchronous RedisTemplate; một reactive WebFlux service có thể dùng reactive Redis operations.

Các vấn đề khác nhau:

**Blocking**

- Thread bị giữ trong GET tới khi command timeout/exception.
- Timeout ở Redis driver là quan trọng.
- Circuit breaker kiểm outcome sau khi method trả/throw.
- Bulkhead giới hạn concurrent calls, đặc biệt khi fallback DB cũng blocking.

**Async/reactive**

- Có thể dùng TimeLimiter/timeout operator và circuit breaker operator tùy thư viện.
- Cancel/completion signal cần được kiểm tra có thực sự dừng operation không.
- Một timeout ở subscriber không mặc nhiên hủy Redis command đã gửi tới server.
- Retry operator phải giới hạn số lần và tôn trọng request deadline.
- Không gọi JDBC blocking trực tiếp trên reactive event loop nếu dùng WebFlux.

### Đừng double-wrap không kiểm soát

Ví dụ cả Redis driver timeout 300ms, Reactive timeout 100ms, HTTP deadline 150ms và Resilience4j TimeLimiter 120ms: thời gian nào là source of truth? Nếu reactive subscriber timeout nhưng TCP command vẫn chạy, throughput/connection pressure còn tồn tại.

Chọn một **deadline tổng** và các timeouts từng chặng rõ; monitor cancelled-but-still-running work khi framework/driver cho phép.

## 35. Ghi cache sau khi breaker OPEN: tránh nạp nhầm revision cũ

Một request khi breaker OPEN có thể fallback DB và nhận product revision 90. Nhưng khi Redis mở lại, một request cũ đã bắt đầu trước đó có thể SET revision 89.

```text
t0 Request A GET Redis chậm, sau đó source loads rev89.
t1 DB COMMIT rev90, invalidation event được xử lý.
t2 Breaker OPEN do Redis timeouts.
t3 Request B source loads rev90 qua fallback.
t4 Redis phục hồi.
t5 Request A trễ PUT rev89 vào Redis.
t6 Request C Redis HIT rev89, tưởng cache đã phục hồi.
```

### Cần điều kiện publish

- Cache value có source revision/generation.
- Redis write có conditional version check nguyên tử hoặc dùng versioned immutable key.
- Nếu key bị xóa do invalidation, có revision floor/tombstone bảo vệ old loader.
- Read path reject source revision thấp hơn minimum required.
- Event idempotent và không downgrade cache khi đến đảo thứ tự.
- Breaker cho READ/WRITE không thay giao thức versioning.

**Breaker chỉ điều khiển có gọi Redis hay không; nó không ngăn ghi lùi dữ liệu** sau recovery.

## 36. Invalidation trong outage: không được bị mất âm thầm

Khi DB commit rev91, ứng dụng cần invalidate cache rev90. Nếu Redis unreachable và `redisWriteBreaker` OPEN:

- Một cache-aside write vẫn có thể commit ở DB.
- Invalidation không thể thực hiện ngay.
- Redis có thể giữ rev90 nếu failover chỉ làm tạm mất kết nối.
- Khi Redis read OPEN chuyển CLOSED, các requests có thể hit rev90.
- Caffeine L1 trên pod khác cũng có thể còn rev90.

### Quy trình durable

1. DB update và outbox event trong cùng DB transaction.
2. Worker nhận event, có retry và idempotency.
3. Nếu Redis không thể invalidate, event vẫn ở trạng thái pending/retryable.
4. Có generation/source floor để read path không tin rev90.
5. Khi Redis phục hồi, worker xử lý backlog theo thứ tự/version.
6. Kiểm tra after-commit visibility và reconcile nếu event mất.
7. Không mark event complete chỉ vì breaker OPEN khiến call bị skip.
8. Không đưa full retry storm lên Redis vừa phục hồi; backlog xử lý theo quota.

**Lỗi invalidation ảnh hưởng correctness, không chỉ hit rate.** Vì vậy breaker OPEN không được tự biến thao tác invalidate thất bại thành success.

## 37. Pseudo-code: coordinator có bounded source fallback

Một đường đọc explicit:

```java
public Result<ProductView> getProduct(
        RequestContext ctx, ProductId id) {

    // Authorization luôn phải được thực thi khi nghiệp vụ cần.
    authorization.requireRead(ctx, id);

    ProductView local = caffeine.getIfPresent(id);
    if (validForCaller(local, ctx)) {
        return Result.ok(local);
    }

    CacheLookup<ProductView> remote = guardedRedis.get(id.asKey());

    if (remote.isHit() && validForCaller(remote.value(), ctx)) {
        populateLocalWithinDeadline(id, remote.value());
        return Result.ok(remote.value());
    }

    // Redis MISS, STALE, ERROR hay OPEN đều phải phân loại riêng.
    if (remote.isInfrastructureError() || remote.isCircuitOpen()) {
        cacheMetrics.recordDegradedRead(remote.kind());
    }

    // Stale fallback phải qua policy và absolute deadline riêng.
    ProductView stale = eligibleStalePublicValue(id, ctx);
    if (stale != null && policy.permitsStale(ctx, stale)) {
        return Result.okWithStaleSignal(stale);
    }

    // Acquire source permit, tôn trọng remaining request deadline.
    try (SourcePermit permit = sourceBudget.acquireOrReject(ctx)) {
        ProductView authoritative = db.loadCurrent(id, ctx);
        publishCacheIfCurrent(id, authoritative);
        return Result.ok(authoritative);
    } catch (SourceBudgetExceededException overloaded) {
        return Result.unavailable("SOURCE_BUDGET_EXCEEDED");
    }
}
```

Đây là **pseudocode kiến trúc**, không phải mã Spring Boot chạy ngay. Các interfaces (Result, RequestContext, SourceBudget, ValidityPolicy) do ứng dụng hiện thực. Một project cần tách loại lỗi DB thành timeout/overload/not-found, không catch chung rồi trả dữ liệu mặc định.

### Vấn đề race

- Authorize ở đầu request có thể không đủ nếu revocation xảy ra giữa lúc source load và response; xác định security consistency contract.
- `eligibleStalePublicValue` không được dùng profile private hoặc permission ALLOW stale.
- `publishCacheIfCurrent` phải chống ghi lùi.
- Source budget có thể cần ở cấp fleet; chỉ per-pod 100 permits/s trên 40 pods là 4.000/s.
- Khi cache breaker OPEN, không để mỗi request attempt sửa Redis trước khi fallback.

## 38. Bảo vệ source budget ở cấp fleet

Giả sử DB còn headroom cho 1.000 reads/s khi Redis lỗi và có 20 pods.

Phân bổ per-pod 50 fallback reads/s nghe hợp lý:

\[
20 \times 50 = 1.000/s
\]

Nhưng thực tế:

- Pod count có thể thay đổi do autoscaling.
- Traffic không chia đều.
- DB query cost không đồng nhất theo key.
- Một số pods chạy background jobs.
- DB đã có baseline load trước outage.
- Multi-AZ latency/connection pool cũng có headroom riêng.

Có thể dùng **global rate allocation** độc lập Redis hoặc conservative per-pod budgets cộng monitoring/adaptive controls. Nếu global budget store cũng nằm trên Redis đang lỗi, fallback quota có thể không hoạt động; cần thiết kế dependency isolation hoặc local conservative fail-safe.

### Token và concurrency cùng tồn tại

- Rate limiter giới hạn **QPS**.
- Semaphore/bulkhead giới hạn **in-flight requests**.
- Deadline ngăn một permit bị giữ quá lâu.
- Queue bound ngăn memory tăng vô hạn.

**Một DB fallback thành công trên từng request không chứng minh toàn fleet ổn.** Xét tổng cùng lúc và tương tác với baseline source load.

## 39. Monitoring breaker state và hiệu quả fallback

| Metric / tín hiệu | Câu hỏi |
| --- | --- |
| `circuitbreaker_state{dependency}` | CLOSED/OPEN/HALF_OPEN của Redis GET |
| `circuitbreaker_calls_total{outcome}` | Calls thành công, lỗi, bị từ chối, chậm |
| `circuitbreaker_state_transitions_total` | Có flapping hay chuyển trạng thái bất thường? |
| `redis_get_latency_p95_p99` | Dependency còn đáp ứng SLO khi CLOSED? |
| `redis_timeout_total` | Timeout thật hay chỉ MISS? |
| `redis_pool_acquire_latency` | Client contention có phải root cause? |
| `redis_cluster_redirects_total` | MOVED/ASK/failover có tác động client? |
| `cache_l1_hit_ratio` | L1 còn giảm tải khi L2 lỗi? |
| `cache_l2_hit_ratio_conditional` | Redis có thật sự warm sau recovery? |
| `fallback_to_db_total{reason}` | MISS, OPEN, TIMEOUT, STALE, INVALID_PAYLOAD? |
| `source_budget_denied_total` | Có load shedding để bảo vệ DB? |
| `db_qps / pool_wait / p99` | DB có bị cache avalanche? |
| `stale_served_total / stale_age` | Có vi phạm freshness contract? |
| `source_revision_rejected_total` | Có phát hiện loader/value cũ? |
| `api_error_rate / p50/p95/p99` | Người dùng thấy outage thế nào? |

Tên metric là **gợi ý logic**, không giả định tất cả được Spring/Resilience4j xuất tự động đúng tên đó. Nếu dùng Micrometer/Actuator/Prometheus, phải kiểm actual instrument names, tags và version.

### Không đặt raw cache key trong labels

Các dimensions có cardinality hợp lý: dependency, instance/pod, cache region, state, outcome, environment, failure category. Không dùng product ID, user ID, tenant ID dạng không được phép, Redis keys hoặc token làm metric labels.

**Breaker OPEN mà DB QPS vẫn tăng quá cao là dấu hiệu fallback protection chưa đủ.** Đây là metric thiết kế, không phải lỗi của breaker.

## 40. Health, liveness và readiness khi Redis down

Với cache optional:

- **Liveness:** JVM/process còn hoạt động; Redis outage thường không phải lý do restart toàn fleet.
- **Readiness:** một instance có thể tiếp tục nhận những requests mà nó xử lý đúng qua valid L1/DB bounded fallback.
- **Dependency health:** Redis PING/GET có lỗi không?
- **Degradation mode:** endpoint nào còn hoạt động với mức stale chấp nhận?
- **Correctness health:** quyền truy cập/source revision còn được bảo đảm không?

Nếu Redis timeout làm liveness fail, orchestrator restart hàng loạt pods; Caffeine L1 hotset biến mất, DB nhận thêm cold misses — lỗi dễ nặng hơn.

### Kịch bản

```text
Redis unavailable
  -> Redis breaker OPEN
  -> L1 hợp lệ vẫn phục vụ
  -> DB fallback có quota
  -> Một số endpoint không có fallback an toàn trả 503
  -> JVM vẫn sống và được giám sát
```

Điều này có thể là degraded mode chấp nhận được nếu product SLO và correctness policy cho phép.

**Không dùng health check “Redis PING xanh” để tuyên bố toàn bộ cache phục hồi**: nếu DB revision guard, Redis writer, serializer hoặc invalidation backlog vẫn lỗi, dữ liệu vẫn có thể sai.


## 41. Test circuit breaker CLOSED → OPEN có thể tái lập

Một test tốt phải điều khiển outcome của **Redis port**, không đòi hỏi Redis thật hỏng ngẫu nhiên đúng thời điểm.

### Test objective

1. Tạo breaker COUNT_BASED window nhỏ với `minimumNumberOfCalls` xác định.
2. Stub Redis GET trả MISS/HIT cho các success calls.
3. Stub Redis GET ném typed transport exception cho failure calls.
4. Gửi đủ calls để vượt failure threshold.
5. Assert breaker state OPEN.
6. Gọi thêm read, assert Redis port **không được gọi**.
7. Assert fallback policy xử lý tín hiệu CIRCUIT_OPEN riêng.
8. Assert DB fallback không vượt source budget.

### Pseudocode test

```java
@Test
void opensAfterEnoughRedisFailures() {
    // Arrange breaker with minimumNumberOfCalls = 4,
    // slidingWindowSize = 4 and failureRateThreshold = 50%.
    // Redis port throws RedisTransportException for 3 of 4 calls.
    // One GET returns Optional.empty(): valid MISS, not failure.

    executeFourCacheReadsThroughBreaker();

    assertEquals(CircuitBreaker.State.OPEN, breaker.getState());

    long before = fakeRedis.attemptCount();
    CacheLookup<?> result = guardedReader.get("another-key");

    assertEquals(CacheLookup.Kind.CIRCUIT_OPEN, result.kind());
    assertEquals(before, fakeRedis.attemptCount());
}
```

Đây là **pseudocode test harness**: cần tạo breaker và fake port thật theo project. Nếu thư viện đếm một success sau ba failures khác thứ tự, xác định chính xác thời điểm transition bằng events/metrics.

### Bẫy test

Không dùng `Thread.sleep(30000)` để đợi HALF_OPEN nếu có thể điều khiển clock/scheduler hoặc transition test seam. Test cần nhanh và xác định; dùng timeout tổng để tránh treo.

## 42. Test HALF_OPEN và không gây probe stampede

Một suite cần kiểm tra:

- OPEN reject calls ngay, không gọi Redis.
- Hết open wait → HALF_OPEN khi có permission/probe theo config.
- Chỉ tối đa số probes được cho phép đi Redis.
- Các calls ngoài quota probes bị fast reject.
- Probes success đủ điều kiện → CLOSED.
- Probe failure/slow rate vượt threshold → OPEN trở lại.
- Một Redis GET MISS được tính success, không làm OPEN nhầm.
- Trong HALF_OPEN, DB fallback vẫn có budget.
- Nếu một probe bị treo, timeout/deadline không để breaker chờ vô hạn.
- Khi hàng chục pod đồng bộ chuyển HALF_OPEN, tổng probe rate không làm Redis restart bị quá tải.

### Điều cần chú ý với kết quả success

Trong một số breaker implementations, trạng thái HALF_OPEN chuyển sau khi đủ permitted calls **hoàn tất**, không nhất thiết ngay sau một success đầu tiên. Nếu probes quá thưa, HALF_OPEN có thể kéo dài; nếu có concurrency, kết quả có thể đến đảo thứ tự.

**Không unit test theo suy đoán “5 permits = luôn chuyển CLOSED ngay sau 5 calls bắt đầu”.** Kiểm tra semantics đúng thư viện và những callbacks đã hoàn tất.

## 43. Integration test với Redis thật trong Spring Boot

Có thể dùng Testcontainers cho một Redis standalone integration test:

```java
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.GenericContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@SpringBootTest
@Testcontainers
class RedisCircuitIntegrationTest {
    @Container
    static final GenericContainer<?> redis =
        new GenericContainer<>("redis:7-alpine")
            .withExposedPorts(6379);

    @DynamicPropertySource
    static void properties(DynamicPropertyRegistry registry) {
        registry.add("spring.data.redis.host", redis::getHost);
        registry.add("spring.data.redis.port",
                     () -> redis.getMappedPort(6379));
    }

    @Test
    void redisFailureOpensAndRecoveryCloses() {
        // Inject actual guarded Redis adapter and circuit registry.
        // 1. GET existing and missing key: breaker remains CLOSED.
        // 2. Inject controlled transport timeout/failure.
        // 3. Assert OPEN + no further Redis calls.
        // 4. Restore connectivity, drive HALF_OPEN probes.
        // 5. Assert no unbounded DB fallback.
    }
}
```

Đây là **skeleton**, chưa chứa fault-injection adapter, assertions hoặc project-specific config. Để chạy thật:

1. Pin Redis image digest/tag theo CI policy.
2. Dùng dependency versions tương thích Spring Boot, Testcontainers và Resilience4j.
3. Không dựa vào container stop/start tự phát khi muốn deterministic timeout; có thể dùng network fault proxy hoặc fake port để điều khiển.
4. Test Redis exceptions được dịch sang typed port exceptions trước breaker.
5. Test HIT/MISS không làm breaker OPEN.
6. Test Redis GET timeout và `CallNotPermittedException` khác nhau.
7. Test request budget và DB fallback khi breaker OPEN.
8. Nếu production dùng Redis Cluster, cần suite Cluster-aware cho redirect/failover; standalone container không chứng minh toàn bộ topology.

**Không kết nối CI tới Redis production để mô phỏng outage.**

## 44. Fault-injection matrix cho cache chịu lỗi

| Fault | Kiểm tra breaker | Kiểm tra business |
| --- | --- | --- |
| Redis TCP refused | OPEN sau threshold | API không treo, DB bounded |
| Redis GET timeout | Failed calls/slow calls | Request deadline được tôn trọng |
| Redis GET MISS 100% | Không OPEN do MISS | Cold cache không flood DB |
| Redis GET trả value stale | Không mặc định OPEN vì stale | Source revision guard |
| Redis payload corrupted | Phân loại decode error riêng | Không trả dữ liệu sai hoặc 404 |
| Client pool exhaustion | Phân loại resource failure | Không giữ threads vô hạn |
| Redis primary failover | OPEN/HALF_OPEN recovery phù hợp | Không read stale replica trái contract |
| Redis Cluster reshard | Redirect handling, không trip vì MOVED hợp lệ | Cache access đúng slot |
| Redis restored with empty dataset | CLOSED sau GET success | Warm-up/source budget |
| Redis DEL fails after DB COMMIT | Read/write policy tách biệt | Không resurrect old value |
| Old loader put after invalidation | Breaker không bảo vệ version | Revision fencing |
| Authorization service down | Không ghi là Redis failure | Fail closed, không stale ALLOW |
| DB overloaded while Redis OPEN | Redis breaker vẫn đúng | Bulkhead/reject/circuit của source |
| Concurrent half-open probes | Permit count đúng | Không probe stampede |
| Two pods differ in state | Local breakers khác nhau | Fleet-level fallback budget |
| CDN still cache HIT | Redis breaker không được gọi | HTTP freshness không tự được cập nhật |

Khi tạo test, cần assert cả **trạng thái breaker** và **tác động tổng thể**. Một breaker chuyển OPEN đúng nhưng DB sập vẫn là failure của thiết kế resilience tổng thể.

## 45. Test “không mở nhầm” quan trọng ngang test mở mạch

Một breaker quá nhạy có thể gây outage ngay khi Redis khỏe.

### Trường hợp cần chứng minh breaker vẫn CLOSED

- 100% GET MISS trong lúc warm-up.
- Một cache key hết hạn đúng TTL.
- Có negative-cache HIT hợp lệ.
- Product key có source revision thấp, nhưng Redis transport đáp ứng bình thường.
- Business method trả `ValidationException`.
- Authorization service trả DENY.
- DB query sau miss bị timeout.
- HTTP request bị hủy trước khi tới Redis (không có Redis attempt).
- Redis Cluster client xử lý MOVED/ASK và GET thành công.
- Cache admission quyết định không đưa value vào Redis.

### Trường hợp cần phân tích riêng

- Serializer lỗi liên tục: dữ liệu/payload schema hỏng có thể cần cache-region quarantine, invalidation và migration, nhưng không nhất thiết Redis GET network hỏng.
- `READONLY` trong Redis failover: có thể là stale routing/config, retry/reconnect có budget; cách tính failure phải đúng operation type.
- Redis `OOM command not allowed`: memory/capacity failure; có thể đánh dấu write breaker nhưng GET có thể vẫn hoạt động.
- Redis ACL authentication failure: cấu hình hoặc secret rotation, không retry vô hạn.

**Classification matrix phải trở thành regression tests**, không chỉ là tài liệu. Một thay đổi exception handling có thể âm thầm biến MISS thành ERROR và phá availability.

## 46. Tính toán: hiệu quả và giới hạn khi Redis OPEN

Một hệ thống có:

- 30.000 GET/s.
- Caffeine L1 hit 85%.
- Redis L2 hit 92% **trong các L1 misses**.
- DB baseline phục vụ 400 queries/s từ các chức năng khác.
- DB an toàn tới tổng 1.500 queries/s trong khoảng peak.
- Redis GET timeout 250 ms khi sự cố.
- Circuit breaker chưa OPEN trong 1 giây đầu.

### Bình thường

\[
Q_{\text{L2}}=30.000(1-0{,}85)=4.500/s
\]

\[
Q_{\text{DB,cache-miss}}
=4.500(1-0{,}92)
=360/s
\]

\[
Q_{\text{DB,total}}=400+360=760/s
\]

### Redis unavailable

Nếu toàn bộ 4.500 L1 misses/s muốn xuống DB:

\[
Q_{\text{DB,desired}}=400+4.500=4.900/s
\]

Đã vượt tổng capacity 1.500/s hơn ba lần. Breaker OPEN có thể giảm **4.500 Redis timeout attempts/s** nhưng **không** giảm `Q_DB,desired`.

### Source budget

Nếu DB tổng capacity là 1.500/s và baseline 400/s:

\[
Q_{\text{DB,fallback-budget}}
\le1.500-400=1.100/s
\]

Nghĩa là cần limit fallback xuống khoảng ≤1.100/s trong giả định đơn giản; các request còn lại phải dùng valid L1, một stale policy được phép hoặc chịu bounded rejection.

### Chi phí của timeout trước OPEN

Tại 4.500 L2 attempts/s và timeout 250 ms, số calls đồng thời đang chờ theo xấp xỉ Little’s Law:

\[
N \approx 4.500/s\times0{,}25s=1.125
\]

Đây là ước lượng in-flight attempts nếu arrivals ổn định và calls sống đủ thời gian; không phải số threads thực với async client. Nó cho thấy **breaker trip chậm có thể tích tụ concurrency lớn** dù mỗi request timeout chỉ 250 ms.

**Nhận xét:** cần phối hợp breaker trip latency, Redis timeout, source fallback budget, L1 hit và API deadline.

## 47. Tuning threshold theo SLO: tránh mở quá sớm hoặc quá muộn

Không nên copy nguyên một bộ thresholds từ sample YAML. Hãy đo trước:

1. Redis GET latency p50/p95/p99 khi khỏe.
2. Redis error/slow baseline ở peak và off-peak.
3. Throughput per pod/per Redis shard.
4. API request deadlines.
5. Redis failover duration và response behavior.
6. DB source headroom nếu L2 unavailable.
7. L1 hit rate khi workload bình thường và khi cold.
8. Tỷ lệ cached values cần strong freshness.
9. Lỗi client timeout xảy ra do network hay pool queue.
10. Mức false-open và flapping chấp nhận được.

### Ví dụ lựa chọn cần thử nghiệm

| Property | Giá trị minh họa | Điều cần chứng minh |
| --- | --- | --- |
| Redis GET command timeout | 100–200ms | Không vượt API deadline |
| Sliding window | 50–200 calls | Thống kê đủ ổn định với traffic |
| Minimum calls | 20–50 | Trip kịp trước overload, ít false trip |
| Failure-rate threshold | 40–60% | Phân biệt transient errors với outage |
| Slow-call duration | Theo p99 healthy + margin | Tránh mở do Redis bình thường |
| Slow-call rate threshold | 50–80% | SLO p99 được bảo vệ |
| OPEN wait | 5–30s có đánh giá jitter | Đủ tránh retry storm, không khóa quá lâu |
| HALF_OPEN permits | 3–10 | Probe đủ tin cậy, không làm server cold bị quá tải |
| Global DB fallback QPS | Theo source headroom | Không phá DB khi Redis down |

**Các khoảng là ví dụ để benchmark**, không phải chuẩn an toàn tuyệt đối. Một API có p99 target 30 ms không thể dùng cùng Redis timeout như API 2 giây mà không tính lại ngân sách.

### Flapping

Breaker lặp OPEN↔CLOSED liên tục làm Redis bị probe, miss refill và DB fallback xen kẽ, gây khó dự đoán. Kiểm tra state-transition rate; cân nhắc backoff OPEN duration, chuẩn hóa probe outcome và giảm retry storm, nhưng không tăng open wait vô hạn làm chậm phục hồi.

## 48. Case study A: catalog 12 pods, Redis Sentinel failover

Bối cảnh:

- 12 Spring Boot pods.
- Caffeine L1 trước Redis L2.
- Redis primary–replica được Sentinel quản lý.
- Catalog public có TTL L1 20 giây, Redis TTL 2 phút.
- API p99 target 100 ms.
- Redis failover có thể làm connections cũ bị reset và GET timeout.
- DB chỉ chịu thêm 600 reads/s.
- Một update giá hiển thị làm source revision tăng; giá chốt đơn phải kiểm nguồn.

### Đường đọc và breaker

1. L1 valid hit không gọi Redis.
2. L1 miss đi qua breaker `redisCatalogRead`.
3. Khi Redis timeout liên tục, breaker OPEN.
4. Request dùng bounded source fallback; public catalog có thể có stale grace window nếu đã được phê duyệt.
5. Price/checkout **không** được dùng stale để chốt giao dịch.
6. Redis reconnect/re-discover qua Sentinel client config.
7. HALF_OPEN probes GET; sau khi success, CLOSED.
8. DB budget vẫn hoạt động trong giai đoạn cold cache refill.

### Invalidation

- DB commit publication có source revision.
- Redis DEL failure được ghi durable retry/outbox.
- Caffeine L1 trên nhiều pods không dựa duy nhất vào local event thiếu durability.
- Cache population dùng revision-aware writes.
- CDN ở trước có freshness/invalidation riêng, không được coi Redis recovery là CDN purge.

### Metrics cần theo dõi

Redis failover duration, breaker OPEN length, HALF_OPEN rejected probes, Redis p99, L1 hit, source budget denial, DB QPS/pool wait, stale-served age, source revision mismatch, checkout correctness.

**Kết quả mong muốn:** failover làm API degraded có kiểm soát, không biến cache outage thành DB outage hoặc stale checkout.


## 49. Case study B: cache quyền truy cập đang OPEN

Một service profile có:

- Caffeine L1 cache một phần public profile DTO.
- Redis L2 cache những public projections có thể dùng chung.
- Nguồn authorization riêng quyết định viewer có được xem private fields không.
- Redis outage kéo dài 2 phút.
- Một người dùng vừa bị revoke quyền trong lúc Redis unavailable.

### Thiết kế sai

```text
Redis GET permissionDecision timeout
-> Redis breaker OPEN
-> fallback to "lastKnownAllow" in Caffeine
-> trả private profile cho viewer vừa bị thu hồi quyền
```

Breaker đã tránh gọi Redis nhưng **nghiệp vụ sai nghiêm trọng**.

### Thiết kế bảo thủ

1. Authenticate principal và xác định tenant/subject từ nguồn đáng tin.
2. Kiểm authorization hiện hành theo security contract, độc lập Redis cache data optional.
3. Nếu authorization source lỗi, không dùng stale ALLOW cho private fields; fail closed/trả lỗi phù hợp.
4. Nếu chỉ cần public projection và publicness đã được xác minh, có thể dùng valid Caffeine L1/public DB bounded fallback.
5. Nếu cần private data, sau ALLOW mới đọc source/projection, tránh cache full private entity cho mọi viewer.
6. Không cache 403/404 toàn cục dựa trên Redis infrastructure error.
7. Sau revoke, policy generation/read guard phải không tin old positive decisions, kể cả Redis breaker CLOSED trở lại.
8. HTTP response private dùng `Cache-Control: no-store` khi phù hợp, không shared-cache tại CDN.

### Điều gì cần test?

- Authorized viewer warm L1, sau đó bị revoke.
- Redis OPEN và authz service khỏe: request mới phải bị chặn.
- Redis OPEN và authz service cũng lỗi: không trả private data.
- Role/policy revision thay đổi khi một loader cũ còn chạy.
- DB fallback source budget hết permits: trả degraded error, không bypass authorization.
- Redis phục hồi với cached ALLOW cũ: không cho permission quay lại.

**Circuit breaker không thay thế security policy.** Nó làm thay đổi đường đi request, nên phải security-test mọi đường fallback.

## 50. Case study C: Redis Cluster hỏng một shard

Một hệ thống có Redis Cluster với 6 primary shards. Một primary của một slot group gặp sự cố nhưng các shards khác vẫn khỏe.

Nếu tất cả GETs đi qua một breaker toàn cluster, sau đủ lỗi của nhóm key gặp nạn, breaker có thể OPEN và chặn cả những key route tới shards vẫn đang phục vụ tốt.

### Lựa chọn

**Phương án A — Một breaker toàn cluster**

- Đơn giản, dễ hiểu.
- Phù hợp nếu dependency health được xem là một failure domain.
- Có thể giảm availability quá mức khi chỉ một phần cluster lỗi.

**Phương án B — Breaker theo logical shard group**

- Cô lập partial outage tốt hơn.
- Cần biết routing/slot map đúng với client.
- Khi reshard/failover, phải chuyển hoặc reset state hợp lý; không để breaker node cũ vĩnh viễn OPEN.
- Đừng tạo breaker theo từng key.
- Cần cap số breaker instances, metrics cardinality và lifecycle.

### Điểm đặc biệt

- MOVED/ASK redirect hợp lệ không nên bị xem là Redis network failure tự động.
- Một cross-slot error của application multi-key operation là lỗi thiết kế, không phải transient outage.
- Redis GET nil do key bị evict trên shard mới là MISS hợp lệ.
- Replication lag của Redis replica không được che bởi một breaker CLOSED.
- Trong Redis Cluster, một hot key vẫn tập trung tải vào slot owner; thêm primary không tự chia một key.
- Nếu failover làm many-key miss burst, DB source budget vẫn cần hoạt động.

**Granularity breaker phải theo failure domain được chứng minh, không phải số nodes trên sơ đồ.**

## 51. Runbook khi Redis circuit breaker liên tục OPEN

### Giai đoạn A — Xác nhận bảo vệ đã hoạt động

1. Xem `redisRead` breaker state, thời điểm CLOSED→OPEN và số calls bị chặn.
2. Xác nhận Redis GET attempts giảm sau OPEN.
3. Xác nhận DB fallback QPS/concurrency **không vượt budget**.
4. Kiểm tra API error rate, latency p95/p99 và service saturation.
5. Với dữ liệu nhạy cảm, xác minh không có stale/private data được trả trái policy.

Nếu breaker OPEN nhưng Redis GET attempts vẫn rất cao, có thể code path khác bypass breaker hoặc retry adapter đặt sai thứ tự.

### Giai đoạn B — Tìm đúng nguyên nhân

1. Phân loại network refused, DNS/TLS, auth/ACL, command timeout, MOVED/ASK, READONLY, pool wait, OOM hoặc serializer.
2. Kiểm tra Redis topology, Redis CPU/network/memory và latency theo node.
3. Đo client pool/thread/executor utilization và connection leaks.
4. Đối chiếu sliding window, min-calls, failure/slow thresholds.
5. Kiểm tra cache HIT/MISS: cold cache hoặc evictions không phải transport errors.
6. Xác minh sự cố có ảnh hưởng mọi pods/AZs hay chỉ một đường mạng.
7. Xem lại recent deployments, credentials rotation, client library changes.
8. Kiểm tra retries/redirects có làm network calls bị nhân không.

Không kết luận “Redis server lỗi” chỉ từ breaker OPEN; client-side bottleneck cũng có thể khiến breaker mở.

### Giai đoạn C — Chọn phục hồi

1. Khi dependency còn lỗi, giữ OPEN hoặc bảo vệ bằng policy, không manual force CLOSE vô hạn.
2. Khắc phục network/Redis/pool/ACL/topology theo root cause.
3. Cho HALF_OPEN probes với quota và timeout.
4. Khi closed, giữ source budget và theo dõi warm-up.
5. Xử lý outbox/invalidation backlog trước khi dựa vào cached data có revision cũ.
6. Với stale/negative cache, kiểm tra schema, revision và TTL.
7. Thực hiện traffic ramp/canary khi cần; tránh restart toàn fleet làm Caffeine L1 lạnh.
8. Không `FLUSHALL` Redis chỉ vì breaker chưa CLOSE.

### Giai đoạn D — Hậu kiểm

- Mất bao lâu từ lỗi đầu tiên tới breaker OPEN?
- Có bao nhiêu Redis attempts bị loại bỏ và bao nhiêu API requests được phục vụ thành công?
- DB fallback đã giữ trong headroom chưa?
- Breaker có flapping hoặc false trips không?
- Có data freshness/permission violations không?
- Invalidation backlog có bị đánh dấu complete sai không?
- Cache hit rate/source QPS đã về baseline sau recovery chưa?
- Cần sửa threshold, code classification, deployment hoặc runbook nào?

**Runbook phải kết thúc bằng kiểm chứng correctness và capacity**, không chỉ trạng thái breaker xanh.

## 52. Canary rollout và rollback cấu hình circuit breaker

Một thay đổi breakpoint threshold có thể làm production behavior thay đổi mạnh ngay cả khi code business không sửa.

Ví dụ: chuyển `failureRateThreshold` 70% xuống 20% có thể khiến breaker OPEN thường xuyên do transients. Một thay đổi `waitDurationInOpenState` 10s→120s có thể trì hoãn recovery và giữ fallback/source load lâu hơn.

### Kế hoạch thay đổi

1. Baseline Redis error rate, p99, L1/L2 conditional hit, DB QPS.
2. Chọn failure categories cho breaker theo cache port.
3. Đưa config qua typed validation và log effective settings đã redact.
4. Triển khai canary vài pods, không đổi toàn fleet cùng lúc.
5. Dùng test Redis timeout/miss/failover deterministic ở staging.
6. Theo dõi false-open, slow-call rate và source budget rejects.
7. Kiểm tra luồng read, write, invalidation và authz riêng.
8. Tăng traffic khi cả availability và correctness đạt.
9. Có rollback config/feature flag mà không bỏ mất versioned keys/outbox events.
10. Sau rollback, theo dõi breaker states còn giữ trong JVM nếu config hot reload không tạo instance mới.

### Hot reload cần chú ý

Thay ConfigMap/env variable không tự đổi mọi CircuitBreaker instance đang có. Tùy cách Boot/Resilience4j config beans được xây, có thể cần rebuild registry, refresh bean hoặc rolling restart. **Không khẳng định deployment đã dùng threshold mới chỉ vì YAML đã được cập nhật.**

### Manual override

Một số thư viện cho phép forced OPEN/CLOSED. Chỉ dùng trong runbook có audit, TTL/expiration cho override và owner rõ; forced CLOSED khi Redis đang lỗi có thể gây timeouts trở lại. Không dùng manual override làm thay thế sửa exception classification hoặc source budget.


## 53. Bài thực hành: tính tải nguồn khi Redis OPEN

Một ứng dụng Spring Boot gồm 60 pods có những thông số minh họa:

- Tổng 18.000 logical read requests/s.
- Caffeine L1 hit 75%.
- Redis L2 hit 90% trong số các lượt L1 miss khi khỏe.
- DB baseline 500 queries/s; tổng năng lực an toàn 1.300 queries/s.
- Redis GET timeout 200 ms.
- Breaker COUNT_BASED, sliding window 100 calls, min-calls 40.
- Failure-rate threshold 50%; slow-call-rate threshold 60%.
- Slow-call-duration threshold 100 ms; OPEN wait 15 giây.
- HALF_OPEN cho tối đa 3 probes trên mỗi pod.
- Sau Redis restart, dữ liệu L2 có thể lạnh hoàn toàn.
- Catalog public có thể cho phép bounded stale theo policy; checkout price và permission state không được dùng stale để ra quyết định.

### Câu hỏi

1. Bình thường có bao nhiêu Redis GET/s?
2. Có bao nhiêu DB reads/s đến từ L2 misses, giả sử mỗi miss là một source load?
3. DB tổng QPS bình thường là bao nhiêu?
4. Nếu Redis outage làm tất cả L1 misses fallback DB, desired DB QPS là bao nhiêu?
5. DB còn bao nhiêu fallback budget theo giả định?
6. Khi Redis timeout 200ms, có thể có khoảng bao nhiêu GET attempts đang chờ cùng lúc trước khi breaker OPEN?
7. Trong một window 100 calls có 55 timeout, breaker có đủ điều kiện OPEN không?
8. Nếu 100 calls đều success nhưng 70 calls mất 150ms, breaker có thể mở vì sao?
9. Redis GET trả nil 100 lần có nên coi là 100 failures không?
10. Nếu 60 pods đồng loạt HALF_OPEN và mỗi pod 3 permits, tối đa có bao nhiêu probes đang được phép?
11. Khi 3 probes/pod thành công nhưng Redis cold, hệ thống đã thực sự phục hồi chưa?
12. Khi Redis OPEN, được trả catalog stale 10 giây không? Có được dùng giá checkout stale 10 giây không?
13. Nếu Redis OPEN và authorization service unavailable, có nên dùng cached ALLOW trước đây để đọc private profile?
14. Nếu Redis DEL thất bại sau DB COMMIT, cần giữ thông tin invalidation ở đâu?
15. Vì sao gắn `@CircuitBreaker` và `@Cacheable` cùng business method có thể đo sai failure?
16. Làm gì để 503 do Redis outage không bị shared CDN cache thành một business response lâu dài?
17. Nếu Redis khỏe nhưng nhiều key cùng expire, circuit breaker có tự ngăn DB stampede không?
18. Nêu sáu nhóm metrics và năm phép thử bắt buộc cho hệ thống này.

## 54. Đáp án và phân tích

**1. Redis GET rate:**

\[
Q_{\mathrm{L2}}=18.000(1-0{,}75)=4.500/s
\]

**2. DB reads từ cache miss:**

\[
Q_{\mathrm{DB,miss}}=4.500(1-0{,}90)=450/s
\]

Chưa tính concurrent duplicate loaders, refresh, negative caching, prefetch hoặc version checks.

**3. DB total bình thường:**

\[
Q_{\mathrm{DB,total}}=500+450=950/s
\]

**4. Outage với unbounded fallback:**

\[
Q_{\mathrm{DB,desired}}=500+4.500=5.000/s
\]

Vượt xa 1.300/s.

**5. Fallback headroom:**

\[
Q_{\mathrm{fallback,budget}}\le1.300-500=800/s
\]

Với 4.500 fallback attempts/s, ít nhất khoảng 3.700/s phải được phục vụ theo đường an toàn khác hoặc bounded rejected, không được âm thầm gửi tới DB. Không lấy stale permission/checkout làm “đường cứu hộ”.

**6. In-flight attempts xấp xỉ từ Little’s Law:**

\[
N\approx4.500/s \times0{,}2s=900
\]

Đây là số requests/operations in-flight lý tưởng, không nhất thiết là số OS threads với async client.

**7. Failure rate:** 55/100=55%, vượt threshold 50%, đủ 40 samples; breaker có thể OPEN theo semantics cấu hình.

**8. Slow-call rate:** 70/100=70% calls chậm hơn 100ms; vượt slow threshold 60%, có thể OPEN dù mọi call success.

**9. Redis nil:** không; Redis đã trả lời hợp lệ. Đây là MISS, không phải infrastructure failure.

**10. HALF_OPEN probe cap:** 60×3=180 permitted probes tiềm năng nếu các pods cùng HALF_OPEN và đủ traffic.

**11. Recovery:** chưa. Redis GET có thể thành công bằng nil, nhưng DB còn chịu cold-cache refill. Phải xem actual hit rate, source budget, DB pool và API SLO.

**12. Stale:** catalog có thể trả nếu đúng absolute staleness bound và visibility policy; checkout price tại bước quyết định phải xác nhận nguồn hoặc fail fast.

**13. Authorization:** không. Khi không thể xác nhận quyền hiện hành, không phục vụ private fields theo stale ALLOW.

**14. Invalidation:** dùng outbox/durable retry, revision floor/conditional publication, theo dõi event backlog, không mark complete khi breaker OPEN chặn DEL.

**15. Spring advice:** Cacheable lookup có thể xảy ra trước business method; advisor order và CacheErrorHandler có thể nuốt lỗi hoặc khiến DB exceptions bị tính vào Redis breaker. Cần explicit guarded Redis port và integration test AOP order nếu dùng annotations.

**16. HTTP error:** kiểm `Cache-Control: no-store` hoặc error caching policy đúng cho 503, cấu hình CDN không lưu lỗi tạm như cached NOT_FOUND/public content. Tránh trả dữ liệu sai để giữ 200.

**17. Stampede:** không. MISS hợp lệ không trip Redis breaker; cần single-flight, source rate/bulkhead, TTL jitter/admission.

**18. Ví dụ metrics:** breaker state/rejected/transitions; Redis timeout/p99; L1/L2 conditional hit; DB source QPS/permits denied; API latency/error; stale-served/revision mismatches. **Tests:** transport timeout mở breaker; 100% cache MISS không mở; HALF_OPEN probe/recovery; bounded fallback giữ DB trong budget; authz fail-closed + invalidation race. Thêm cold-cache refill/Redis failover suite theo topology.

## 55. Những anti-pattern thường gặp

| Anti-pattern | Hậu quả | Thay thế |
| --- | --- | --- |
| Coi cache MISS là breaker failure | Cold cache làm OPEN nhầm | Phân biệt MISS với transport ERROR |
| Bọc cả business method vào `redisRead` breaker | DB/validation exception làm Redis OPEN | Bọc adapter Redis GET |
| CacheErrorHandler nuốt mọi exception | Breaker mất tín hiệu, DB avalanche | Typed error + bounded source fallback |
| Redis timeout lớn hơn API deadline | p99 và in-flight tăng mạnh | Deadline/timeout từng chặng |
| Retry Redis 5 lần không budget | Khuếch đại network/load | Few bounded retries/backoff |
| Redis OPEN → mọi request xuống DB | DB sụp | Global source budget/load shedding |
| Breaker OPEN → HTTP 404 | Sai nghiệp vụ/negative caching | Trả degraded error phù hợp |
| Redis nil → failure | False breaker trips | MISS là successful Redis operation |
| Redis HIT stale → trả vì breaker CLOSED | Sai source revision | Read-time version guard |
| Stale ALLOW được dùng khi Redis OPEN | Quyền revoke bị bỏ qua | Authoritative authz/fail closed |
| Read breaker chặn luôn invalidation | Cache rev cũ còn khi breaker CLOSE | Separate write/invalidation reliability |
| Bỏ qua Redis DEL lỗi sau commit | Mất sự kiện invalidate | Durable outbox + retry |
| SET blind khi Redis vừa phục hồi | Loader cũ put revision thấp | Conditional writes/fencing |
| Breaker CLOSE = cache warm | DB cold-miss storm | Prewarm/ramp/source budget |
| HALF_OPEN cho tất cả traffic | Redis bị overload lần nữa | Limited probes |
| Một breaker cho mỗi cache key | Memory/cardinality bùng nổ | Scope theo failure domain |
| Redis Cluster MOVED/ASK hợp lệ bị count lỗi | False open khi resharding | Cluster-aware client |
| Dùng Redis để giữ state breaker Redis | Không dùng được khi Redis hỏng | Local breaker, source budget độc lập |
| Restart mọi JVM khi Redis PING fail | L1 mất nóng, DB overload | Liveness/readiness tách biệt |
| `@Cacheable(sync=true)` coi là global lock | Nhiều pods vẫn load DB | Per-key coordination + global budget |
| Nuốt serializer errors rồi trả 404 | Data corruption bị che | Alert/migration/bounded repair |
| Không kiểm tra cold-refill recovery | Redis khỏe nhưng DB sụp | Chaos/load test với Redis empty |
| Không đo API/DB khi breaker OPEN | Chỉ biết Redis được bảo vệ | Multi-tier SLO metrics |
| Stale fallback không có absolute deadline | Stale có thể kéo dài vô hạn | Hard staleness bound |
| Force CLOSED tùy tiện | Timeout storm trở lại | Manual override có audit/runbook |
| Chép threshold ví dụ vào production | False trip/slow trip | Đo baseline và tuning |
| Chỉ test HAPPY Redis GET | Không thấy race/outage | Fault injection và HALF_OPEN suite |

## 56. Checklist nghiệm thu cấu hình circuit breaker

### Phân loại dependency và trạng thái

- [ ] Có ranh giới Redis READ/WRITE/invalidation chính xác.
- [ ] HIT, MISS, EXPIRED, NEGATIVE_HIT không được tính là infrastructure errors.
- [ ] Redis TIMEOUT/CONNECTION/POOL failures được ghi nhận rõ.
- [ ] Business/authorization/DB exceptions không vô tình mở Redis breaker.
- [ ] Payload/schema mismatch có xử lý riêng, không retry network mù.
- [ ] Breaker scope phù hợp node/shard group và operation.
- [ ] Không có per-key breaker với cardinality không giới hạn.
- [ ] Đã phân biệt CLOSED/OPEN/HALF_OPEN và chính sách cho từng trạng thái.

### Timeout, thresholds và probe

- [ ] Sliding window và minimum calls được chọn theo traffic thực.
- [ ] Failure/slow-call thresholds đã qua load/fault tests.
- [ ] Redis connect/GET/acquire timeout nằm trong HTTP deadline.
- [ ] OPEN fast reject mà không vẫn retry Redis qua đường khác.
- [ ] HALF_OPEN giới hạn probes, đo latency và outcome đúng.
- [ ] Có kế hoạch chống probe storm giữa nhiều pods.
- [ ] Breaker CLOSED không được xem là source data fresh.
- [ ] Không tăng OPEN wait vô hạn khiến recovery bị trì hoãn.

### Fallback và tính đúng đắn

- [ ] Redis ERROR không bị chuyển thành MISS/NOT_FOUND.
- [ ] Fallback DB có global concurrency/QPS budget và load shedding.
- [ ] Retry có deadline, tổng số attempts và backoff+jitter rõ.
- [ ] L1 value đã stale hoặc không đúng quyền không được dùng như valid fallback.
- [ ] Stale-when-error chỉ bật với dữ liệu có contract cho phép.
- [ ] Có hard stale deadline, không reset vô hạn mỗi lần đọc.
- [ ] Permission/checkout và data critical fail closed/source authoritative.
- [ ] Source revision/generation fencing ngăn old loader publish.
- [ ] Invalidation sau commit có retry/outbox và reconciliation.
- [ ] Cache-aside và write-through có chính sách lỗi khác nhau.
- [ ] Negative caching không ghi lỗi Redis thành 404.
- [ ] Cold Redis refill có warm-up và source budget.
- [ ] Stampede khi nhiều keys miss có single-flight và bulkhead riêng.

### Spring Boot và vận hành

- [ ] Breaker thật sự được gọi trong Redis port, không chỉ có YAML.
- [ ] CacheErrorHandler không làm mất lỗi và tạo unbounded fallback.
- [ ] Spring cache/proxy/AOP ordering đã được integration test.
- [ ] Resilience4j effective config đã được kiểm trên môi trường thật.
- [ ] Redis failover/Cluster redirects được phân loại đúng.
- [ ] Có metrics breaker state, transitions và blocked calls.
- [ ] Có Redis p95/p99/timeouts, pool wait và actual HIT/MISS.
- [ ] Có DB QPS, source budget denials và API p95/p99.
- [ ] Có metrics stale-served/revision rejected và authz outcomes.
- [ ] Health/liveness không restart storm khi cache là optional.
- [ ] Không log raw keys, auth tokens hoặc user PII trong labels.
- [ ] Đã thử OPEN/HALF_OPEN, Redis cold restart và out-of-order events.
- [ ] Có canary/rollback, runbook/manual override được phê duyệt.
- [ ] STEP 4 chỉ lưu nội dung bài Knowledge, không thay đổi cấu hình production của dự án.

## 57. Kết luận

**Circuit breaker không làm Redis khỏe trở lại; nó ngăn hệ thống tiếp tục trả chi phí cho những lời gọi Redis đang thất bại.** CLOSED cho phép và đo kết quả, OPEN từ chối nhanh, HALF_OPEN cho vài lời gọi thăm dò phục hồi. Một cache MISS hợp lệ không phải lỗi Redis; timeout/connection failure mới là tín hiệu availability cần cân nhắc, còn dữ liệu stale, sai schema hoặc sai quyền truy cập có chính sách riêng.

Trong DATA_CACHING, khả năng chịu lỗi đúng phải kết hợp **timeout/deadline**, **phân loại exception**, **circuit breaker đúng Redis port**, **retry có giới hạn**, **single-flight**, **bulkhead/rate limit bảo vệ nguồn**, **stale fallback có ranh giới**, **after-commit outbox và revision fencing**, cùng **kiểm thử Redis phục hồi nhưng cache vẫn lạnh**. Hãy đo hiệu quả không chỉ bằng số lần breaker OPEN, mà còn bằng API latency, DB QPS, tính đúng đắn, quyền truy cập và tốc độ phục hồi toàn hệ thống.
