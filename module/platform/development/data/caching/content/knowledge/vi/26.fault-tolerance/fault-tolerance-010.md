# Xử lý cache mất một phần dữ liệu hoặc bị xóa toàn bộ

> **Chương:** Khả năng chịu lỗi  
> **Module:** DATA_CACHING

Một hệ thống Spring Boot phục vụ 20.000 yêu cầu đọc mỗi giây, dùng **Caffeine L1** ở từng JVM và **Redis L2** dùng chung. Bình thường 95% yêu cầu được trả ngay từ cache, chỉ 5% phải tìm đến database. Sau một lần thay đổi cấu hình hoặc sự cố Redis, phần lớn key biến mất. Trong vài giây, hàng nghìn ứng dụng khách đồng thời gặp cache miss; database vốn chỉ xử lý 1.000 lượt đọc/giây bị đẩy lên gần 20.000 lượt/giây. Redis đã hoạt động lại, nhưng nguồn dữ liệu và toàn bộ API vẫn có thể sụp đổ do quá tải khi cache được nạp lại.

Một sự cố khác khó phát hiện hơn: Redis chỉ mất **một phần key** do eviction, TTL đồng loạt hết hoặc một shard không sẵn sàng. Caffeine ở những pod đã warm vẫn hit, trong khi pod mới khởi động lại gặp miss dồn dập. Kết quả quan sát được là độ trễ và dữ liệu trả về **không đồng nhất giữa các instance**. Nếu hệ thống dùng stale cache không được kiểm soát, một số request còn có thể nhận dữ liệu đã bị cập nhật hoặc không còn quyền truy cập.

Chủ đề **“Xử lý cache mất một phần dữ liệu hoặc bị xóa toàn bộ”** trong chương **Khả năng chịu lỗi** của module **DATA_CACHING** hướng dẫn cách dự đoán, nhận biết và phục hồi những tình huống này. Mục tiêu nhất quán với toàn module: giảm độ trễ và tải nguồn bằng cache key, TTL, eviction, invalidation, chống cache stampede và cache phân tán; áp dụng **Caffeine, Redis, Spring Cache** nhưng luôn duy trì **tính đúng đắn, độ mới, dung lượng và khả năng vận hành**.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt cache key **miss hợp lệ**, **expired**, **evicted**, **bị xóa chủ động**, **lỗi đọc**, **sai schema**, **mất shard** và **toàn bộ cache cold**.
2. Giải thích vì sao cache là **bản sao có thể mất**, trong khi nguồn có thẩm quyền và business invariants không được phụ thuộc vào việc cache còn giữ value.
3. Dự đoán hậu quả của partial/full loss trên **Caffeine L1 theo JVM**, **Redis L2**, application instances và database.
4. Thiết kế đường đọc **graceful degradation**: cache miss/failure, bounded source access, retry budget, fallback đúng hợp đồng.
5. Sử dụng **single-flight, distributed coordination, rate/concurrency limits, backpressure và load shedding** để tránh cache stampede khi nạp lại.
6. Lập kế hoạch **làm nóng có chọn lọc**, có ngân sách, deadline, ưu tiên hot keys và tiêu chí dừng.
7. Ngăn **stale repopulation**, trả nhầm negative cache hoặc mất **read-your-writes** sau khi dữ liệu cache bị xóa.
8. Dùng instrumentation và fault injection để kiểm thử partial eviction, full flush, Redis outage/restart và multi-instance recovery.
9. Xây dựng runbook với thứ tự khôi phục và SLO/RTO phù hợp, không đưa sự cố cache thành sự cố database.

## 2. Nguyên tắc nền tảng: cache được phép biến mất

Một cache thông thường không phải nguồn sự thật nghiệp vụ. Với sản phẩm, đặt hàng hay thanh toán:

~~~text
Database / authoritative service
    -> chứa version/transaction có thẩm quyền.

Caffeine / Redis
    -> bản sao tối ưu đọc, có thể hết hạn, bị xóa hoặc không truy cập được.
~~~

Hệ thống cần một **đường xử lý đúng khi cache miss**, nhưng không có nghĩa mọi cache miss đều phải lập tức đổ xuống database. Đường xử lý cần xét **tính mới, tải, thời hạn chờ, quyền truy cập và lỗi nguồn**.

### Ba dạng bảo đảm khác nhau

| Bảo đảm | Mục tiêu | Mất cache làm gì? |
| --- | --- | --- |
| **Correctness** | Không trả sai tenant/version/quyền hoặc coi lỗi thành dữ liệu vắng mặt | Không được phá vỡ |
| **Availability** | Tiếp tục đáp ứng request quan trọng khi một tầng lỗi | Có thể degrade có kiểm soát |
| **Performance** | p95/p99 và source QPS trong ngân sách | Có thể giảm tạm, phải có giới hạn phục hồi |

Không phải cache nào cũng an toàn khi mất: một hệ thống dùng Redis cho **session, rate limit, lock, queue hoặc token revocation** không còn là trường hợp “cache kết quả đọc có thể nạp lại” đơn thuần. Bài này tập trung vào **data cache**; những stateful/coordination stores cần phương án durability và failure mode riêng.

## 3. Topology mẫu: Redis L2 và nhiều Caffeine L1

~~~mermaid
flowchart TB
    CL[Clients / Load Balancer] --> A[Spring Boot App A]
    CL --> B[Spring Boot App B]
    CL --> C[Spring Boot App C]
    A --> LA[(Caffeine L1 A)]
    B --> LB[(Caffeine L1 B)]
    C --> LC[(Caffeine L1 C)]
    A --> R[(Redis L2)]
    B --> R
    C --> R
    A --> DB[(Database / authoritative source)]
    B --> DB
    C --> DB
    R -. Invalidation events .-> A
    R -. Invalidation events .-> B
    R -. Invalidation events .-> C
~~~

Mỗi L1 nằm **trong heap của một JVM**. App A restart làm cold L1 A nhưng không trực tiếp xóa L1 B/C. Redis L2 được chia sẻ, nên mất key ở Redis có thể ảnh hưởng tất cả các JVM **khi chúng cần đọc L2**. Tuy nhiên, L1 B/C có thể vẫn hit cho tới TTL/invalidation của chúng; vì vậy **Redis MISS tăng chưa đủ để kết luận mọi người dùng đều gặp cache miss**.

### Cần phân biệt hai kiến trúc

- **Spring `RedisCacheManager` trực tiếp:** mọi lookup qua cache advice có thể sử dụng Redis, trừ khi có thêm một tầng local được thiết kế riêng.
- **Caffeine L1 → Redis L2 → nguồn:** ứng dụng cần một cache adapter/service thực hiện lookup/promotion/eviction và consistency. Khai báo cả `CaffeineCacheManager` lẫn `RedisCacheManager` trong `CompositeCacheManager` **không tự tạo pipeline read-through L1/L2**.

Khi xử lý sự cố, phải biết **đường cache thực sự chạy**, không suy từ tên bean hoặc cấu hình có Redis/Caffeine.

## 4. Ma trận phân loại sự cố: không phải miss nào cũng giống nhau

| Hiện tượng | Có thể quan sát | Nguyên nhân thường gặp | Đường xử lý đầu tiên |
| --- | --- | --- | --- |
| **Cold miss một key** | GET trả “không có value” hợp lệ | Key chưa từng nạp | Load nguồn trong budget |
| **TTL expiration** | Key đã có, nay expired | Hard/soft TTL đến hạn | Revalidate/reload; chống đồng loạt |
| **Capacity eviction** | Key mất trước TTL | Caffeine weight/size, Redis maxmemory policy | Miss hợp lệ, điều chỉnh admission/capacity |
| **Targeted invalidation** | Key bị xóa sau DB update | Business event hoặc explicit DEL | Nạp version mới, chống loader cũ |
| **Partial key loss** | Một nhóm key/range miss | Flush chọn lọc, policy, shard/node, namespace thay đổi | Khoanh vùng + giới hạn tải |
| **Full logical cache loss** | Đa số key trong namespace miss | Flush, Redis data loss, migration/release keyspace mới | Recovery mode + staged warm |
| **Cache read error** | Timeout, connection refused, deserialize exception | Redis down/network/serializer | **Không** coi như cached ABSENT |
| **L1 stale khi L2 mất** | Một pod hit value cũ, pod khác miss | Event gap, version drift, L1 TTL | Kiểm tra freshness/version |
| **Negative cache lost** | Nhiều lượt “không tồn tại” phải query nguồn | Negative entries hết hạn/bị xóa | Hạn mức lookup, chỉ cache ABSENT đáng tin |
| **Redis failover** | Temporary errors, key changes hoặc data loss tùy cấu hình | Replica promotion/replication lag | Reconnect, version validation, không giả định zero data loss |
| **Version/serializer mismatch** | GET key lỗi decode hoặc miss do namespace mới | Rolling deployment | Schema-aware miss/error handling |

**Cache miss hợp lệ**, **cache error** và **domain not-found** là ba kết quả riêng. Ví dụ Redis timeout **không phải** lời xác nhận rằng product 42 không tồn tại.

## 5. Mất từng phần và mất toàn bộ có đường lan truyền khác nhau

### Mất từng phần

Redis chỉ mất vài key nóng, một nhóm sản phẩm hoặc một tập key trên shard:

~~~text
Traffic: 20.000 requests/s
L1 vẫn hit 70% requests
L2 hit phần lớn các request còn lại
Một nhóm 50 key đột ngột MISS liên tục
~~~

Nguy cơ chính là **hot-key stampede**: nhiều requests cùng đổ vào một key đắt, cùng nạp nguồn và cùng ghi lại.

### Mất toàn bộ

Redis dataset rỗng hoặc ứng dụng đổi prefix/version khiến không đọc được key cũ:

~~~text
Traffic: 20.000 requests/s
L1 còn một phần, nhưng L2 gần như cold
Khi L1 hết hạn hoặc pod restart: nguồn nhận miss diện rộng
~~~

Nguy cơ chính là **wide-key miss storm**: hàng nghìn key khác nhau phải nạp lại. **Single-flight trên mỗi key không hạn chế tổng tải của nhiều key**, vì 10.000 key riêng vẫn có thể tạo 10.000 nguồn loads.

### Mất một tầng không tương đương mất một nguồn

Nếu Redis chỉ **tạm không truy cập được**, dữ liệu Redis có thể vẫn còn; việc tự chạy `FLUSHALL` khi kết nối hồi phục là phản tác dụng. Nếu Redis bị xóa sạch, restart connection không tự phục hồi ứng dụng đã lưu trước đó. Chẩn đoán state trước khi chọn giải pháp.

## 6. Các giả định SLO và consistency phải được viết ra

Ví dụ một dịch vụ product catalog:

~~~text
Peak traffic: 20.000 requests/s.
Normal source reads: <= 1.000 requests/s.
Safe source read budget during recovery: <= 1.500 requests/s.
Typical product: eventual freshness within 60 seconds.
Read-your-writes request: must not return version lower
  than committedVersion supplied by trusted server path.
Redis outage policy: fail over to source within budget,
  otherwise 503 / bounded retry for noncritical traffic.
~~~

Đây là **số giả định** để minh họa, không phải giá trị mặc định cho production. Hệ thống khác có thể chọn giữ stale trong grace, hoặc không cho phép stale đối với giá giao dịch, quyền truy cập và dữ liệu tài chính.

### Khi cache loss ảnh hưởng ba mục tiêu

1. **Tính đúng đắn:** có thể nạp lại đúng từ nguồn nhưng cần kiểm tra version, security, tenant và negative semantics.
2. **Độ trễ:** nguồn thường chậm hơn hit Redis/Caffeine; request p99 tăng khi cold.
3. **Tải nguồn:** đột biến request có thể vượt database pool/CPU, làm một sự cố cache thành cascade outage.

Khả năng chịu lỗi không có nghĩa cố trả HTTP 200 bằng mọi giá. Khi nguồn đã gần bão hòa, **trả lỗi có giới hạn và retry-after hợp lý** có thể đúng hơn việc để tất cả requests treo đến timeout và làm cạn tài nguyên.

## 7. Phân biệt missing, null, empty, exception và stale

Tầng cache cần biểu diễn rõ:

~~~java
sealed interface LookupResult<T> {
    record Hit<T>(T value, long sourceVersion) implements LookupResult<T> {}
    record Miss<T>() implements LookupResult<T> {}
    record Failure<T>(String type) implements LookupResult<T> {}
}
~~~

Đây là một minh họa thiết kế; trường `Failure.type` không nên chứa secrets hay raw exception message. Trong business domain còn phải phân biệt `FOUND(value)`, `ABSENT` và `EMPTY_RESULT`:

| Quan sát | Ý nghĩa | Được lưu thế nào? |
| --- | --- | --- |
| L1/L2 MISS | Không có cache entry hợp lệ | Có thể load nguồn |
| Cache value là `ABSENT` | Nguồn đã xác minh không có record | Negative TTL/invalidation riêng |
| Cache value là `EMPTY_LIST` | Query thành công nhưng result rỗng | Query membership/version policy |
| Redis timeout | Không biết key có tồn tại không | Failure path, **không** convert thành ABSENT |
| DB timeout | Không biết record có tồn tại không | Trả lỗi/fallback được phép |
| Stale entry v17 | Entry có dữ liệu nhưng thấp version yêu cầu | Reject hoặc revalidate; không trả như HIT mới |
| Deserialization error | Có bytes không decode đúng schema | Quarantine/miss/error có metric, không parse thành null nghiệp vụ |

Nếu source bị outage và Redis cũng mất, **không thể tự suy ra kết quả chính xác**. Trả cached stale chỉ khi cache entry vẫn còn và contract cho phép; khi đã mất hoàn toàn cache, không nên bịa một value mặc định để trả thành công.

## 8. Nguyên tắc phục hồi: kiểm tra nguồn trước khi tái nạp

Một runbook có ba bước quyết định:

~~~mermaid
flowchart TD
    A[Cache miss / widespread errors] --> B{Cache read failed?}
    B -->|Yes| C[Classify Redis/network/provider failure]
    B -->|No| D[Confirmed cache miss / eviction]
    C --> E{Source healthy and budget available?}
    D --> E
    E -->|Yes| F[Bounded load + validate version]
    E -->|No| G{Allowed stale/fallback exists?}
    G -->|Yes| H[Serve explicitly permitted fallback]
    G -->|No| I[Fail fast with 503 / retry policy]
    F --> J{Value still eligible to publish?}
    J -->|Yes| K[Populate cache with TTL/version]
    J -->|No| L[Discard stale publication / revalidate]
~~~

“Cache read failure” và “cache miss” có thể dùng cùng một loader trong một số implementation, nhưng **telemetry và quyết định tải phải tách biệt**. Bất kỳ fallback nào cũng phải xét quyền, tenant, minVersion, hardDeadline và deadline của request.

## 9. Điều khiển chế độ phục hồi bằng một state machine

Hệ thống không cần tung mọi request tới DB ngay khi Redis bắt đầu miss. Hãy mô hình hóa trạng thái vận hành:

~~~mermaid
stateDiagram-v2
    [*] --> NORMAL
    NORMAL --> SUSPECT: miss/error spike
    SUSPECT --> NORMAL: short anomaly resolved
    SUSPECT --> DEGRADED: confirmed cache loss/outage
    DEGRADED --> RECOVERING: source budget + cache available
    RECOVERING --> NORMAL: metrics stable + warm coverage
    RECOVERING --> DEGRADED: errors, overload or version gap
    DEGRADED --> NORMAL: recovered and verified
~~~

Định nghĩa hành vi:

| Trạng thái | Lookup | Source loading | Warm-up | Gate |
| --- | --- | --- | --- | --- |
| **NORMAL** | L1 → L2 → nguồn | Theo budget thường ngày | Chỉ hot-path/lazy | SLO bình thường |
| **SUSPECT** | Đo miss/error theo tier | Siết concurrency nếu có dấu hiệu bất thường | Chưa đổ tải lớn | Alert, xác minh nguyên nhân |
| **DEGRADED** | Có thể bypass tier lỗi, giữ L1 hợp lệ | Hard budget, priority, breaker | Tạm ngừng nếu DB yếu | Bảo vệ DB/API |
| **RECOVERING** | Khôi phục dần L2 và L1 | Chia budget user requests + warm | Hot keys theo đợt nhỏ | Version, memory, QPS, p99 |

Chuyển trạng thái cần **hysteresis** (ngưỡng tăng/giảm khác nhau và khoảng quan sát đủ dài) để tránh flapping khi cache hit rate dao động. Khi chạy nhiều JVM, trạng thái có thể cục bộ theo node, nhưng source load budget phải được điều phối để **tổng các node** không vượt ngân sách.

### Không biến recovery mode thành global flag mới dễ sai

Nếu trạng thái `DEGRADED` chỉ nằm trong Redis đang lỗi, ứng dụng không đọc được điều khiển khi cần nhất. Dùng control plane có đường dự phòng phù hợp hoặc local-safe defaults được deploy trước. Một controller trung tâm có thể cấp token, nhưng local cap vẫn phải bảo vệ nguồn khi controller không sẵn sàng.

## 10. Dự toán miss storm sau khi mất cache

Gọi:

- \(Q\): request rate tới API, requests/s.
- \(h_1\): xác suất L1 hit trên tất cả requests có lookup.
- \(h_2\): xác suất L2 hit **có điều kiện trên L1 miss**.
- \(m\): số source reads trung bình cho mỗi miss thực sự cần nạp.

Trong mô hình đơn giản không retry/coalescing:

\[
Q_{\mathrm{source}} = Q(1-h_1)(1-h_2)m
\]

Giả sử \(Q=20{,}000\), \(h_1=0.70\), \(h_2=0.85\), \(m=1\):

\[
Q_{\mathrm{source}} =
20{,}000\times0.30\times0.15=900\ \mathrm{reads/s}
\]

Nếu Redis mất toàn bộ key và \(h_2\to0\) nhưng L1 chưa lạnh:

\[
Q_{\mathrm{source}}\approx20{,}000\times0.30=6{,}000
\]

Nếu thêm rolling restart khiến L1 cold, nguồn có thể thấy **gần 20.000 reads/s** khi không có admission/concurrency budget, gấp hơn 20 lần baseline.

### Vì sao đây chỉ là ước lượng?

Các requests trùng key có thể được gộp, một source call có thể nạp nhiều rows, retries/background refresh có thể tăng tải và timeouts khiến counters bị đo thiếu. **Đo actual source executions/DB queries** thay vì suy từ HTTP request count.

### Phục hồi theo số key

Nếu cần nạp \(N=120{,}000\) keys và ngân sách dành cho warm-up là \(B=300\) source loads/s:

\[
T_{\min}=\frac{N}{B}=\frac{120{,}000}{300}
=400\ \mathrm{s}
\]

Khoảng 6 phút 40 giây **chỉ là giới hạn lý thuyết**, chưa gồm retry, network, large keys, writes và tác động của người dùng. Không cần nạp toàn bộ keyspace: top hot set thường đem lại phần lớn lợi ích.

## 11. Ngân sách nguồn phải tính toàn cụm

Một lỗi điển hình:

~~~text
DB safe recovery budget = 1.500 reads/s.
20 pods có local limiter = 1.000 reads/s/pod.
Tổng tiềm năng = 20.000 reads/s.
~~~

**Local limiter không phải global limiter.** Cách chia ngân sách bảo thủ theo replicas tối đa:

\[
B_{\mathrm{per\ node}} \leq
\frac{B_{\mathrm{cluster}}}{N_{\max}}
\]

Ví dụ \(1500/20=75\) source reads/s/node. Có thể lãng phí khi chỉ vài pod hoạt động; giải pháp linh hoạt hơn là global token budget, adaptive sharing hoặc queue ở source service. **Khi coordination mất, local cap phải vẫn an toàn**.

### Phân chia live traffic và warm-up

~~~text
Source recovery budget 1.500 reads/s:
  - Live high-priority miss: tối đa 1.000
  - Low-priority API miss: tối đa 200
  - Background warm-up: tối đa 300
~~~

Đây là số minh họa. Warm-up phải **nhường** khi DB pool wait hoặc p99 tăng. Không cho job nạp lại cache lấy hết connection pool rồi khiến user requests thất bại.

### Khi nguồn quá tải

Giới hạn chờ, ưu tiên traffic quan trọng, trả lỗi có giới hạn và retry-after hợp lý, dùng retries với jitter. Khi backend không có capacity, `503 Service Unavailable` thường phù hợp hơn việc ngầm giả định user vượt quota `429 Too Many Requests`, nhưng hãy theo API contract.

## 12. Concurrency budget khác QPS budget

Giả sử DB đọc trung bình 100 ms. Để phục vụ 1.000 loads/s trong mô hình ổn định, số loads đồng thời trung bình:

\[
L=\lambda W=1000\times0.1=100
\]

Đây là **Little's Law** dùng để ước lượng sơ bộ, không phải mức semaphore bắt buộc. Nếu DB p99 tăng, queue/in-flight cũng có thể tăng:

- **Rate limit**: giới hạn số loads bắt đầu theo thời gian.
- **Semaphore**: giới hạn số loads chạy cùng lúc.
- **Bounded queue**: giới hạn callers đợi permit.
- **Deadline**: không giữ socket/thread vô hạn.
- **Circuit breaker**: tránh gọi dependency đang fail liên tục; half-open probes có ngân sách.

Không chỉ đặt `maximumPoolSize=100` rồi xếp hàng vô hạn vì memory/timeouts có thể gây cascade.

### Pseudocode

~~~text
cache lookup(key):
  HIT hợp lệ -> return
  MISS hoặc cache-read failure được fallback ->
    try source permit before deadline:
      available -> source load, validate, conditional publish
      unavailable -> permitted stale/fallback hoặc explicit error
~~~

Budgets cần tính cả **scheduled refresh, retry, canary, warm-up và live misses**. Tách thành nhiều limiter riêng nhưng không chia tổng quota vẫn có thể làm quá tải DB.

## 13. L1 còn dữ liệu khi Redis L2 bị mất: dùng hay bỏ?

| L1 entry | Request | Có thể sử dụng? |
| --- | --- | --- |
| Trong hardDeadline, version phù hợp | Eventual read | Có thể theo contract |
| Version v17, request có `minVersion=18` | RYW | **Không** |
| Đã hết hardDeadline | Freshness chặt | Không trả như fresh |
| User bị thu hồi quyền | Dữ liệu nhạy cảm | Phải kiểm authorization hiện tại |
| L1 v17, Redis đã mất event/generation | Current rules/price | Cần revalidation/version barrier |
| Public immutable artifact theo content hash | Đúng immutable URL/version | Có thể nếu integrity hợp lệ |

### Stale fallback có giới hạn

Một stale grace chỉ hợp lý khi entry **còn tồn tại** và contract cho phép. Có thể lưu metadata:

~~~java
record CacheEnvelope<T>(
    T value,
    long sourceVersion,
    Instant validatedAt,
    Instant hardDeadline,
    String schemaVersion
) { }
~~~

Nếu `expireAfterWrite` làm Caffeine loại value khi soft TTL hết, **không còn value để fallback**. Có thể giữ envelope tới hard deadline dài hơn nhưng read path kiểm tra soft vs hard TTL, không trông vào Caffeine tự thực hiện hai thời hạn.

### Không tái cấp tuổi dữ liệu

Khi Redis hồi phục, promote L1 → L2 hoặc L2 → L1 **không reset `validatedAt`/`hardDeadline`** trừ khi nguồn đã được revalidate. Snapshot đã cũ 9 phút không tự thành mới khi vừa được ghi Redis TTL 10 phút.

## 14. Hot-key stampede: một phần mất cũng gây sự cố lớn

Một key tỷ giá hoặc metadata được nhiều requests dùng chung bị eviction khỏi Redis. Các JVM chưa có L1 entry cùng miss:

~~~mermaid
sequenceDiagram
    participant R as Concurrent HTTP callers
    participant A as Application Caffeine
    participant X as Redis
    participant DB as Source
    R->>A: GET key K concurrently
    A->>X: GET K
    X-->>A: MISS
    A->>DB: Many loads without coalescing
    DB-->>A: Same source snapshot
    A-->>R: Responses
~~~

**Giải pháp local:** Caffeine `Cache.get(K, loader)` hoặc shared in-flight future theo key có thể gộp source loads cùng key **trong một JVM**. Future phải complete cả khi thành công/lỗi, và một caller cancel không nên vô tình hủy computation mà nhiều callers đang dùng.

**Giải pháp giữa JVM:** chấp nhận duplicate loads trong ngân sách hoặc dùng distributed lease/coordination có bounded wait, fencing/version check. Spring `@Cacheable(sync=true)` không tự cam kết một loader duy nhất trên toàn cụm khi provider/JVM tách biệt.

### Khi mất toàn bộ thì single-flight mỗi key không đủ

100.000 unique keys miss không được gộp với nhau. Cần **global source budget và admission** ngoài coalescing. Một thiết kế chỉ ngăn duplicate work cho một key không bảo vệ DB trước wide-key miss storm.

## 15. TTL jitter và tránh hết hạn hàng loạt lần hai

Một nhóm 50.000 keys được nạp cùng lúc sau deploy với TTL 10 phút có thể đồng loạt hết hạn sau đúng 10 phút, tạo **đợt miss thứ hai**.

Giải pháp:

- **Subtractive jitter:** TTL hiệu lực trong khoảng 8–10 phút nếu hard freshness limit là 10 phút.
- **Refresh ahead có giới hạn:** nạp lại hot keys trước soft expiry; luôn kiểm source version và source budget.
- **Staggered prewarm:** nạp từng nhóm, tránh tạo cùng deadline hàng loạt.
- **Hotness admission:** không đưa one-off keys vào warm queue.
- **Bounded refresh:** scheduled refresh dùng chung quota với user misses.

Không dùng jitter cộng thêm để làm entry vượt hard deadline. Với Caffeine, per-entry TTL jitter cần `Expiry` hoặc wrapper/metadata phù hợp; `expireAfterWrite(Duration)` đặt TTL **cố định** cho toàn bộ entries của cache.

### Expiration không phải refresh

`refreshAfterWrite` trên loading cache phù hợp là **ngưỡng đủ điều kiện refresh**, không tự đồng nghĩa hard expiration. Một số cấu hình có thể trả value cũ trong lúc load mới; chỉ được dùng nếu freshness contract cho phép, và phải test loader failure.

## 16. Khôi phục Redis từ snapshot cũ có thể làm dữ liệu sai trở lại

Redis có persistence/replication tùy deployment (RDB, AOF, managed snapshots), nhưng khi dùng Redis như **data cache**, hệ thống thường có nguồn đáng tin để nạp lại, không nên coi Redis backup là nguồn sự thật.

~~~text
00:00 Redis RDB snapshot chứa price v17.
00:05 DB COMMIT price v18; invalidation xóa v17.
00:10 Redis restart từ snapshot 00:00.
00:11 Redis có thể chứa lại price v17.
~~~

**Restore có thể đưa một value đã bị invalidated quay lại**. Phải kiểm tra source version/generation/hardDeadline, cô lập namespace nếu cần hoặc revalidate key quan trọng. Không tuyên bố “Redis dữ liệu đã có lại” nghĩa là “cache đã an toàn”.

### Failover không đồng nghĩa zero data loss

- Redis replication và failover có thể có lag/data loss tùy topology/configuration.
- Redis Cluster có thể mất/không truy cập được chỉ một nhóm hash slots.
- RDB/AOF là lựa chọn durability, **không thay thế business consistency contract** của cache.
- Với nhiều cached values dễ tái tạo, nạp lại từ nguồn có kiểm soát có thể an toàn hơn việc chấp nhận một snapshot quá cũ.

## 17. Phân biệt FLUSH, đổi namespace và Redis outage

~~~text
FLUSHDB: loại keys trong logical database mục tiêu theo phạm vi lệnh.
FLUSHALL: loại keys toàn server theo phạm vi lệnh.
Release v3: không còn đọc prefix app:v2: dù keys vẫn tồn tại.
Redis unavailable: keys có thể tồn tại nhưng client không kết nối.
Replica failover: dữ liệu có thể thiếu một phần.
~~~

**Không kết luận có FLUSHALL chỉ vì cache hit rate giảm.** Kiểm tra audit, rollout, key count/scan mẫu được giới hạn, Redis errors, cluster topology, serializer changes và namespace.

### Namespace migration cũng là full logical cold start

Nếu phiên bản mới chỉ đọc `app:v3:*`, toàn bộ cache v3 cold dù Redis còn nhiều dữ liệu v2. Không copy v2 → v3 nếu serializer, thuật toán hoặc business sourceVersion khác. Có thể staged warm keys v3 và giữ v2 tạm thời cho rollback nếu an toàn; đo memory overhead.

### Keyspace notifications không phải event log đáng tin

Redis keyspace notifications cần cấu hình, có giới hạn delivery; Pub/Sub không replay message bị mất khi listener offline. Nếu JVM B vẫn giữ Caffeine L1 trong lúc Redis data loss và B bị mất invalidation, cần **generation/reconciliation/TTL/version barrier** theo yêu cầu consistency.

## 18. Negative cache mất hàng loạt: đừng biến lỗi thành 404

Một nền tảng có nhiều lookup vào product IDs không tồn tại. Negative caching giúp giảm nguồn tải, nhưng khi mất Redis negative entries có thể tạo **hàng triệu SELECT không tìm thấy**.

~~~text
Trước sự cố:
  80% lookup key vắng mặt trả ABSENT từ cache.

Sau sự cố:
  Các requests cùng hỏi những ID vắng mặt -> DB SELECT.
  Nếu timeout, app có thể bị cám dỗ trả null như "không tìm thấy".
~~~

Phải phân biệt:

- `NOT_FOUND` từ source query **thành công** có thể được cache như `ABSENT` với TTL ngắn riêng.
- `EMPTY_LIST` là result hợp lệ của query, cần dependency/invalidation của query membership.
- Redis/DB timeout, permission denial, serializer error **không phải ABSENT**.
- `INSERT` mới phải invalidate cached negative record; version barriers có thể bắt buộc với read-your-writes.
- Negative cache TTL nên giới hạn vì key xuất hiện trong tương lai; không chọn TTL chỉ để tăng hit rate.

### Bảo vệ nguồn khi nhiều ID không tồn tại

Giới hạn lookup theo tenant/request origin, validate ID format và áp global source budget. **Không tự cache mọi chuỗi ID không hợp lệ**; attacker có thể làm phình keyspace. Có thể áp rate limits cho malicious random misses hoặc giảm độ ưu tiên của unique one-off keys.

## 19. Query cache mất một phần: phải xét dependency và membership

Ví dụ Redis mất một vài entries của các search pages:

~~~text
search:tenantA:q=keyboard:page=1 -> MISS.
search:tenantA:q=keyboard:page=2 -> HIT snapshot cũ.
product:42 -> HIT version mới.
~~~

Nếu các pages được đọc từ những snapshot khác nhau, user có thể thấy item trùng, thiếu hoặc thứ tự không nhất quán. Đây không chỉ là vấn đề hit rate.

### Tùy hợp đồng có thể dùng

- Snapshot/query generation trong key của toàn bộ paginated result.
- Cursor-based pagination gắn snapshot/watermark.
- Invalidation theo category/search group, không chỉ product detail.
- TTL/hardDeadline cùng chính sách cho các pages nếu chấp nhận eventual read.
- Khi cần consistency chặt, route query qua cùng source snapshot hoặc trả lỗi/retry phù hợp.

**Cache loss không tự tạo ra dữ liệu sai** nếu mỗi lần nạp từ nguồn có snapshot hợp lệ, nhưng trộn cached pages cũ với pages mới trong một UX có thể làm sai ngữ nghĩa của một kết quả phân trang.

## 20. Security/tenant scope trong chế độ suy giảm

Khi Redis down, đừng tắt authorization để “giảm nguồn tải”. Một số lỗi nghiêm trọng xảy ra khi fallback:

~~~text
Normal key: tenantA:product:42.
Degraded fallback lookup: product:42 (bỏ tenant).
=> Có thể trả dữ liệu tenant khác.
~~~

Hoặc ứng dụng trả một `stale L1` chứa quyền đã thu hồi vì DB không sẵn sàng. Với data permission-sensitive, fail-closed thường an toàn hơn stale allow.

### Nguyên tắc không thay đổi trong recovery

1. Kiểm quyền phải thực hiện trên **mọi request** ở boundary phù hợp, kể cả cache hit.
2. Key và fallback luôn giữ tenant/permission/locale/market scope ảnh hưởng result.
3. Không dùng stale để xác nhận quyền khi revocation yêu cầu hiệu lực ngay.
4. Không xem Redis failure là lý do bỏ source version/minVersion checks của giao dịch quan trọng.
5. Logs/metrics không chứa raw token, PII hoặc high-cardinality key digests.

## 21. Phục hồi cache theo ưu tiên: hot keys trước, không nạp tất cả

Sau full loss, chiến lược “scan DB và nạp toàn bộ records” thường tốn kém vì:

- Phần lớn keys có thể không được truy cập lại trong nhiều ngày.
- Nạp toàn bộ kích hoạt nhiều source reads, deserialize/serialize, Redis writes và network.
- Redis có capacity hữu hạn; warm-up quá rộng có thể **evict những hot keys vừa nạp**.
- Một số keys phụ thuộc quyền/tenant/current version, không thể tái sử dụng an toàn khi chưa validate.

Thay vào đó, chọn hot set từ **lịch sử traffic an toàn** (trước sự cố, không cần đọc Redis đã mất) và xếp ưu tiên:

| Yếu tố | Ý nghĩa | Caveat |
| --- | --- | --- |
| Request frequency | Key được đọc bao nhiêu lần | Bot/random IDs có thể bóp méo |
| Recency | Key có được dùng gần đây không | Một spike một lần không phải hot lâu dài |
| Miss cost | Chi phí DB/compute mỗi miss | Cache một expensive one-off chưa chắc hiệu quả |
| Key size | RAM và network phải cấp | Key lớn cạnh tranh nhiều keys nhỏ |
| Expected future demand | Có khả năng được đọc trong recovery window | Chỉ ước lượng, không bảo đảm |
| Security/tenant scope | Có được prewarm cho nhiều tenant không? | Không tải dữ liệu nhạy cảm từ manifest thiếu quyền |
| Freshness/version | Có source snapshot đủ mới không? | Không prewarm v17 khi current phải v18 |

### Điểm ưu tiên minh họa

Với key \(i\), có thể ước lượng lợi ích:

\[
V_i = p_i(C_{\mathrm{miss},i}-C_{\mathrm{hit},i})
\]

và hiệu quả theo dung lượng:

\[
E_i = \frac{V_i}{\max(s_i,1)}
\]

Trong đó \(p_i\) là xác suất key được cần trong recovery window, \(s_i\) là bytes dự kiến, \(C\) có thể đo bằng **một đơn vị nhất quán** (latency, CPU time hoặc cost). Đây chỉ là heuristic; phải cân bằng fairness giữa tenants/priority classes và không dùng score làm bảo đảm logic nghiệp vụ.

## 22. Manifest warm-up và ngân sách vận hành

Ví dụ một manifest **mang tính thiết kế**, không phải format chính thức của Spring/Caffeine/Redis:

~~~yaml
runId: cache-recovery-2026-12-05-001
sourceRevision: catalog-generation-241
keySchema: product-detail-v3
groups:
  - name: featured-products
    keysCount: 300
    priority: high
  - name: popular-category-first-pages
    keysCount: 80
    priority: medium
  - name: long-tail-products
    keysCount: 50000
    priority: lazy-only
budget:
  sourceQps: 300
  sourceConcurrency: 20
  redisWriteQps: 600
  maxBytesToWarm: 104857600
  deadlineSeconds: 600
stopWhen:
  sourceP99MillisAbove: 250
  dbPoolPendingAbove: 20
  redisWriteErrorsAbove: 5
~~~

Các ngưỡng chỉ minh họa; `sourceRevision` phải lấy từ nguồn đáng tin, không giả định mọi nhóm có cùng version khi nghiệp vụ không như vậy. `keysCount` không phải chỉ thị đọc một danh sách Redis đã mất; danh sách candidates nên đến từ **hot key log đã tổng hợp, materialized manifest hoặc nguồn dữ liệu được phép**.

### Thứ tự recovery

1. **Stop destructive operations** và khoanh vùng: không chạy thêm full purge khi chưa xác định nguyên nhân.
2. **Bảo vệ nguồn** bằng source QPS/concurrency budget; ưu tiên live critical requests.
3. **Xác minh Redis đã ổn định**: connectivity, memory, auth, replication/topology, write path.
4. **Chọn namespace/version mới nếu cần** để không dùng nhầm value đã restored cũ.
5. **Warm hot set từng batch** với manifest có source watermark/tenant scope.
6. **Quan sát** Redis hit/eviction, DB QPS, p95/p99, queue, freshness/version rejects.
7. **Tăng dần batch** nếu hệ thống chịu được; giảm/dừng ngay khi stop criteria xảy ra.
8. **Trả quyền cho lazy demand** của long tail, không cố nạp mọi key.

### Chống các worker warm-up giẫm chân nhau

Trong cụm nhiều JVM, không để mọi pod độc lập chạy cùng manifest 300 keys mà không coordination. Có thể dùng controller job có ownership/partition assignment và idempotent key write. Dù worker bị restart, các jobs phải có deadline, retry/backoff và không làm quá source budget.

## 23. Warm-up không được trở thành một nguồn dữ liệu mới

Khi nạp key, không tự tin một snapshot đã chụp từ hôm trước nếu business contract là dữ liệu hiện hành. Mỗi key nạp phải gắn:

~~~text
cache key with tenant / schema / source generation.
sourceVersion from authoritative source or valid snapshot.
validatedAt and hardDeadline.
serialization version and integrity information when required.
~~~

### Phiên bản và race

~~~text
T1 Warm worker đọc product v18.
T2 Writer COMMIT product v19 và invalidate v18.
T3 Warm worker hoàn tất muộn, SET Redis v18.
~~~

Nếu worker chỉ biết `SET` thì nó vừa **tạo lại bản stale** sau invalidation. Cần version-aware conditional publication, generation fencing hoặc revalidation trước publish tùy consistency contract; đọc version rồi SET trong hai commands **không atomic** khi có writer xen vào.

### Warm-up có thể không hoàn thành cũng vẫn hữu ích

Nếu đã nạp 80% hot traffic share, recovery có thể đủ để chuyển về NORMAL dù còn rất nhiều long-tail keys chưa nạp. Định nghĩa **traffic-weighted coverage** thay vì chỉ đếm tỷ lệ số keys warm:

\[
\mathrm{coverage}_{\mathrm{traffic}} =
\frac{\sum_{i\in\mathrm{warm}} w_i}
{\sum_{i\in\mathrm{candidate}} w_i}
\]

Trong đó \(w_i\) là request weight dự kiến. 100 warm keys chiếm 90% traffic có thể hiệu quả hơn 10.000 keys chỉ chiếm 5%.

## 24. Thực tế Spring Cache: read failure, write failure và evict failure

Với Spring Cache abstraction, có thể tùy biến xử lý lỗi theo operation qua `CacheErrorHandler`. Nhưng policy **không thể giống nhau**:

| Operation | Khi lỗi | Chính sách tham khảo |
| --- | --- | --- |
| `GET` cache | Không biết key có hay không | Có thể bỏ qua cache và load nguồn **nếu còn budget** |
| `PUT` cache | Tính nguồn đã đúng nhưng lưu bản sao lỗi | Có thể trả dữ liệu nguồn và báo degraded |
| `EVICT` sau DB update | Value cũ có thể tiếp tục được dùng | **Không được bỏ qua âm thầm** nếu consistency đòi invalidation |
| `CLEAR` nhóm cache | Một số keys vẫn còn | Cần alert, retry/reconciliation/fencing phù hợp |

### Ví dụ CacheErrorHandler

~~~java
@Configuration
@EnableCaching
class CacheFailureConfiguration implements CachingConfigurer {
    private final CacheFailureMetrics metrics;

    CacheFailureConfiguration(CacheFailureMetrics metrics) {
        this.metrics = metrics;
    }

    @Override
    public CacheErrorHandler errorHandler() {
        return new CacheErrorHandler() {
            @Override
            public void handleCacheGetError(
                    RuntimeException e, Cache cache, Object key) {
                metrics.getFailure(cache.getName());
                // Cho phép method target được chạy khi dùng
                // CacheInterceptor phù hợp; source loader cần budget riêng.
            }

            @Override
            public void handleCachePutError(
                    RuntimeException e, Cache cache,
                    Object key, Object value) {
                metrics.putFailure(cache.getName());
                // Policy tham khảo: drop cache write, giữ source result.
            }

            @Override
            public void handleCacheEvictError(
                    RuntimeException e, Cache cache, Object key) {
                metrics.evictFailure(cache.getName());
                throw e; // Không giả vờ invalidation thành công.
            }

            @Override
            public void handleCacheClearError(
                    RuntimeException e, Cache cache) {
                metrics.clearFailure(cache.getName());
                throw e;
            }
        };
    }
}
~~~

Đây là code ví dụ cần imports, dependency `CacheFailureMetrics`, wiring CacheManager và integration tests với Spring version thật. Một `GET` error được nuốt có thể dẫn đến target method chạy, **nhưng annotation không tự áp DB bulkhead**. Cần giới hạn nguồn ở adapter/service.

### Đặc biệt nguy hiểm: lỗi evict sau commit

Nếu `@CacheEvict` chạy sau khi DB đã commit, exception của cache eviction **không thể tự rollback dữ liệu đã commit**. Trả HTTP error có thể khiến client retry một giao dịch đã thành công. Khi yêu cầu durability, cần outbox/CDC hoặc một invalidation protocol có retry/idempotency và version barrier. `throw e` ở snippet chỉ **không che lỗi**, không phải một chiến lược distributed transaction hoàn chỉnh.

## 25. Tránh Spring self-invocation làm mất recovery/invalidation

~~~java
@Service
class ProductService {
    @Cacheable("products")
    public Product getProduct(long id) {
        return repository.load(id);
    }

    @CacheEvict(cacheNames = "products", key = "#id")
    public void evictProduct(long id) { }

    public void update(long id, UpdateRequest request) {
        repository.update(id, request);
        this.evictProduct(id); // Bypass Spring proxy advice.
    }
}
~~~

Sau update, application tưởng đã xóa cache nhưng `this.evictProduct` không qua AOP proxy trong proxy mode. Khi Redis đang có dữ liệu và Caffeine L1 nhiều JVM, đây có thể bị nhầm là “cache không khôi phục sạch sau sự cố”. Test phải kiểm đường advice thật.

### Cách sửa

- Tách `ProductCacheInvalidator` thành Spring bean và gọi qua proxy.
- Hoặc dùng `CacheManager`/cache adapter trực tiếp, định nghĩa key + version + after-commit timing.
- Khi DB transaction, phát invalidation **sau commit**; outbox khi cần đảm bảo event durability.
- Kiểm thử key/tenant/schema khớp giữa read, put, evict.

Đổi `proxyTargetClass=true` không sửa self-invocation. Cũng không đặt authorization kiểm soát dữ liệu ở bên trong method có thể bị `@Cacheable` bỏ qua khi hit.

## 26. Caffeine L1: một bản còn trong RAM không mặc nhiên an toàn

Ví dụ local cache giới hạn theo số entries và thời gian ghi:

~~~java
Cache<ProductKey, CacheEnvelope<ProductDto>> l1 =
    Caffeine.newBuilder()
        .maximumSize(20_000)
        .expireAfterWrite(Duration.ofSeconds(30))
        .recordStats()
        .build();
~~~

Code cần imports/domain types tương ứng. Sau restart, L1 rỗng; sau eviction, key có thể mất **trước 30 giây**. Một local cache được warm lại không có nghĩa Redis L2 đã hồi phục.

### Caffeine loader coalescing

~~~java
CacheEnvelope<ProductDto> value =
    l1.get(key, k -> loadWithBoundedSourceBudget(k));
~~~

Khi mapping function thực thi trong một cache instance, Caffeine giúp tránh duplicate computation cùng key **trong một JVM**. Nhưng loader chờ DB quá lâu khiến callers cùng key chờ; nhiều keys khác nhau miss vẫn phải dùng semaphore/rate limit chung.

Với `AsyncLoadingCache` hoặc in-flight futures, cần kiểm failure/cancellation, complete exception cho waiters và không giữ lỗi cached vĩnh viễn. Không mặc định mọi wrapper sử dụng đúng coalescing API.

### Mất toàn bộ L1 do deploy

Trong rolling restart, chỉ một phần pods cold cùng lúc, tốt hơn restart 100% pods khi Redis cũng cold. Nhưng nếu mỗi pod mới tự prewarm hàng nghìn keys không giới hạn, rollout vẫn làm nguồn quá tải. Cần giới hạn số pods initializing và nguồn tải của chúng.

## 27. Java facade: lỗi đọc cache không mở floodgate cho DB

Một thiết kế explicit (các helpers là abstractions của ứng dụng):

~~~java
final class ResilientProductReader {
    private final Cache<ProductKey, CacheEnvelope<ProductDto>> l1;
    private final RedisSnapshotAdapter l2;
    private final ProductRepository source;
    private final SourceBulkhead bulkhead;
    private final Clock clock;

    ProductDto get(ProductKey key, long minVersion) {
        Instant now = clock.instant();
        CacheEnvelope<ProductDto> local = l1.getIfPresent(key);
        if (acceptable(local, minVersion, now)) {
            return local.value();
        }

        try {
            CacheEnvelope<ProductDto> remote = l2.read(key);
            if (acceptable(remote, minVersion, clock.instant())) {
                promoteWithRemainingDeadline(key, remote);
                return remote.value();
            }
        } catch (CacheUnavailableException cacheFailure) {
            metrics.recordCacheReadFailure(cacheFailure);
            // Cache failure không phải ABSENT.
        }

        try (SourcePermit permit = bulkhead.tryAcquire(Duration.ofMillis(50))) {
            if (permit == null) {
                throw new SourceOverloadedException();
            }
            ProductWithVersion found = source.loadAtLeast(key, minVersion);
            CacheEnvelope<ProductDto> fresh = envelope(found);
            if (!acceptable(fresh, minVersion, clock.instant())) {
                throw new SourceNotFreshException();
            }

            try {
                l2.putIfNotOlder(key, fresh);
            } catch (CacheUnavailableException cacheFailure) {
                metrics.recordCacheWriteFailure(cacheFailure);
            }
            putLocalIfNotOlder(key, fresh);
            return fresh.value();
        }
    }
}
~~~

Đây là **pseudocode Java kiến trúc**, không phải class tự biên dịch: `SourceBulkhead`, `CacheUnavailableException`, `ProductWithVersion`, `metrics`, `putIfNotOlder`, `acceptable`, `SourcePermit`… cần triển khai. Snippet chỉ mô tả result `FOUND`; trong dự án thật cần tách `ABSENT`, empty và source errors.

### Bốn bảo đảm cần test

1. Source permit được giải phóng trong mọi đường, kể cả timeout/exception.
2. `tryAcquire` chờ bounded và không block web thread vô hạn.
3. `putIfNotOlder` phải **atomic/version-safe** khi writers cạnh tranh; client-side GET → SET riêng rẽ không phải CAS.
4. `putLocalIfNotOlder` không ghi lùi version thấp hơn watermark JVM đã biết.

Nếu `loadAtLeast` cần source primary vì read replica lag, source layer phải thực sự đảm bảo minimum watermark. Đặt tên method không tự tạo consistency.

## 28. Redis outage: timeout, breaker và probing

~~~text
NORMAL:
  Redis GET nhanh -> HIT hoặc MISS.
SUSPECT:
  L2 error rate tăng, timeouts kéo dài.
DEGRADED:
  Circuit breaker OPEN trong khoảng bounded.
  Bypass Redis GET, giữ valid L1 hoặc bounded source load.
HALF_OPEN:
  Một số probes giới hạn tới Redis.
RECOVERING:
  Redis accessible trở lại nhưng keyspace có thể cold.
  Staged fill, theo dõi DB budget và Redis p99/errors.
~~~

Breaker CLOSED **không đồng nghĩa cache đã warm**. Cold miss budget vẫn cần giữ tới khi metrics nguồn ổn định.

### Không retry mọi operation mù quáng

- Retry GET có thể tăng p99 nếu timeout dài.
- Retry SET có thể an toàn với idempotent key/value/version, nhưng TTL phải đúng.
- Retry invalidation sau commit cần event durability, idempotency và version barrier; không loop vô hạn trong HTTP request.
- Redis `OOM command not allowed`/noeviction không được chữa bằng retry storm; sửa admission/capacity.

### Overall request deadline

HTTP deadline 500 ms không nên chờ Redis timeout 400 ms, rồi source timeout 400 ms và retry 400 ms. Phân bổ deadline tổng cho cache, source, queue, serialization và authorization.

## 29. Redis capacity: nguyên nhân phổ biến của partial loss

Khi Redis gần `maxmemory`, eviction policy có thể loại một phần keys. Metrics có thể diễn biến:

~~~text
used_memory / maxmemory tăng.
evicted_keys tăng.
keyspace_hits giảm.
source loads và p99 tăng.
~~~

Nhưng phải phân biệt:

- **`expired_keys`:** keys hết hạn theo TTL.
- **`evicted_keys`:** keys bị loại do policy/memory pressure.
- **`keyspace_misses`:** lookup không tìm thấy, có thể vì nhiều nguyên nhân.
- **Rejected writes/OOM:** Redis có thể không chấp nhận PUT/SET, dù một số GET vẫn HIT.

Redis counters thường có phạm vi node/process và có thể reset khi restart; Redis Cluster phải quan sát **per-shard**, không chỉ RAM aggregate.

### Cách giảm eviction quá mức

1. Phân tích hot keys, actual result bytes và TTL retention.
2. Ngừng admission của large/one-off keys có ít khả năng reuse.
3. Dọn namespace cũ có kiểm soát sau rolling deploy.
4. Điều chỉnh capacity/maxmemory policy phù hợp workload và persistence overhead.
5. Ngăn mọi app repopulate low-value keys sau eviction.
6. Không chạy `KEYS *` hoặc mass-delete trên production tùy tiện.

**Eviction là hành vi có thể hợp lệ theo chính sách dung lượng.** Sai lầm thường nằm ở việc ứng dụng không thiết kế miss budget, freshness và admission.

## 30. Cache schema mismatch: mất logic chứ không hẳn mất bytes

~~~text
App v1 ghi product DTO schema v1.
App v2 đọc cùng Redis key bằng serializer v2.
App v2 không deserialize được hoặc đọc nhầm fields.
~~~

Một số app xóa entry lỗi rồi coi miss; một số trả 500; nguy hiểm hơn là silently parse giá trị mặc định.

- **Version namespace** khi serializer/engine semantics không còn tương thích.
- Cache envelope lưu `schemaVersion`/`sourceVersion` và reject mismatch.
- Deserialize failure là **cache error**, không phải `ABSENT` của domain.
- Fallback tới nguồn chỉ khi còn source budget và authorization được bảo đảm.
- Không dùng một namespace mismatch làm lý do `FLUSHALL` toàn cluster.
- Rolling deploy cần test v1→v2 và v2→v1; không copy values cũ chỉ để hit rate đẹp.

Một value có thể còn đọc được về mặt JSON nhưng **sai ngữ nghĩa nghiệp vụ**. Test cả deserialization compatibility và version correctness.

## 31. Read-your-writes và cache loss sau một transaction

Một user ghi qua App A, sau đó đọc qua App B:

~~~text
PUT App A /products/42 -> DB committedVersion=19.
GET App B /products/42?minVersion=19.
~~~

Nếu Redis L2 đang trống, B có thể query DB **replica chưa bắt kịp**, nhận version 18 rồi populate Redis bằng v18. Cache loss đã làm lộ **source replica lag** mà bình thường cache hit có thể che.

### Hợp đồng phải giữ

- Request `minVersion=19` không được trả HTTP 200 với v18.
- Source adapter route primary hoặc chờ bounded tới replica đủ watermark; khi không đạt, trả lỗi theo contract.
- Không cache bản thấp hơn watermark chỉ vì đây là “lần đầu nạp lại”.
- Nếu B có L1 v18 còn trong stale grace, RYW vẫn phải từ chối v18.
- Khi A commit nhưng invalidation/publish thất bại, outbox/CDC hoặc version barrier phải xử lý gap nếu consistency yêu cầu.

**Cache cold không làm giảm đòi hỏi correctness.** Bảo vệ nguồn bằng backpressure có thể khiến một request bị từ chối tạm thời, nhưng không được trả dữ liệu v18 rồi tuyên bố đã đáp ứng v19.

## 32. Invalidation event bị mất trong thời gian Redis không sẵn sàng

~~~text
10:00 App B L1 chứa product v18.
10:01 App B subscriber disconnect.
10:02 App A DB COMMIT v19, phát event qua Redis Pub/Sub.
10:03 App B reconnect, L1 vẫn chứa v18.
~~~

Redis Pub/Sub không replay message đã bỏ lỡ. Dù Redis data cache vẫn còn nguyên hoặc đã mất một phần, B có thể không biết v19 đã commit.

### Hướng bảo vệ

1. **Reconciliation on reconnect:** clear/selective invalidate local L1, so sánh generation hoặc source watermark.
2. **Bounded L1 TTL:** giới hạn stale window cho eventual reads, không coi là thay thế RYW.
3. **Version barrier:** request yêu cầu v19 không chấp nhận v18.
4. **Durable event path:** transactional outbox/CDC và consumer replay/offset hợp lệ nếu cần không bỏ lỡ invalidations.
5. **Reconciliation budgets:** clear L1 hàng loạt có thể tạo miss storm, nên phải áp source quotas.

**Outbox ở producer nhưng cuối cùng chỉ PUBLISH Pub/Sub vẫn không tự cho B replay** khi offline. Phải có khả năng durable/replay hoặc chứng minh reconciliation đủ đúng.

## 33. Khi nào nên trả stale và khi nào phải fail closed?

| Dữ liệu | Nếu cache mất/L2 lỗi | Có thể dùng stale L1? |
| --- | --- | --- |
| Public marketing content | Load nguồn trong budget, hoặc stale grace | Có thể nếu giới hạn độ mới cho phép |
| Product catalog preview | Bounded source + optional stale | Tùy contract và version |
| Giá hiển thị tham khảo | Nguồn đủ mới nếu được; nếu không tùy UX contract | Chỉ khi công bố rõ tính tham khảo |
| Giá chốt đơn / tồn kho giao dịch | Verify authoritative version trước commit | Không dùng stale làm quyết định chốt |
| Permissions/token revocation | Authorization authoritative, có thể fail closed | Thường không nếu quyền có thể đã thu hồi |
| Tài khoản/số dư | Source consistency theo nghiệp vụ | Không tự dùng stale để tạo giao dịch |
| Immutable artifact theo content hash | Có thể đọc bản đã xác minh integrity | Có, nếu đúng content identity |

### Stale phải có tuổi và phiên bản

Để trả stale có trách nhiệm, cần ghi sourceVersion, validatedAt, hardDeadline/grace, tenant scope và lý do fallback. Nếu L1 đã mất hết, không có value để stale-serve. **Không phát dữ liệu giả** hoặc mặc định `empty` chỉ vì nguồn cũng mất.

## 34. Mất toàn bộ Redis trong rolling deployment: nhân đôi cold start

Một tình huống:

~~~text
T0 Redis data loss, đa số L1 pod cũ còn warm.
T1 Deploy bắt đầu restart pods.
T2 Mỗi pod mới L1 cold, Redis L2 cold.
T3 Source QPS tăng mạnh.
T4 Autoscaler thêm pods vì latency tăng.
T5 Nhiều pods mới tiếp tục cold, tăng source QPS.
~~~

Đây là **feedback loop gây mất ổn định**. Các biện pháp:

- Đóng băng/giảm tốc rollout trong recovery nếu quy trình vận hành cho phép.
- Giới hạn startup concurrency, không làm warm-all tại readiness gate.
- Có readiness contract cho app core, cache warming có thể chạy riêng và degrade theo tải.
- Không scale out vô hạn dựa vào latency nếu bottleneck thực là database saturated.
- Ưu tiên khôi phục Redis L2 cho hot keys trước các waves deploy.
- Đảm bảo all-pod source budget, không dựa vào local limiter mặc định khi số pods tăng.

**Thêm pod không sinh thêm database capacity**; nếu mọi request đều cần nguồn, scale-out web layer có thể làm source overload tệ hơn.

## 35. Recovery và correctness: dữ liệu cũ có thể được ghi lại sau xóa

Race kinh điển:

~~~mermaid
sequenceDiagram
    participant A as App A loader
    participant DB as Authoritative DB
    participant W as App B writer
    participant R as Redis
    A->>DB: Read snapshot v18
    DB-->>A: v18, loader waits
    W->>DB: Commit v19
    W->>R: DEL key / publish invalidation v19
    A->>R: SET v18 after invalidation
    Note over R: Old value can reappear!
~~~

Vì vậy “đã chạy Redis `DEL` thành công” không đủ. Các phương án:

- Gắn source version vào value và **atomic conditional publish** không cho version thấp ghi đè.
- Dùng generation/fencing để loader bắt đầu trước invalidate bị từ chối.
- Dùng immutable versioned keys và current revision pointer được resolve đáng tin.
- Trên đường đọc bắt buộc minVersion, reject cached value thấp hơn commit.
- Đảm bảo source replica không phát v18 như snapshot mới sau khi đã biết v19.

Một cơ chế **GET version → SET** ở client không nguyên tử khi writer khác xen vào. Redis Lua/CAS hoặc protocol generation/lease đúng topology có thể cần thiết; khi implement phải test race tại đúng ranh giới publication.

## 36. Test tích hợp: phải có hai tiến trình Spring Boot độc lập

Một `@SpringBootTest` với hai threads vẫn chia cùng heap/JVM và Caffeine, không chứng minh cách L1 của pod B hoạt động sau khi A/L2 bị mất. Test nhiều tiến trình tối thiểu:

~~~mermaid
flowchart TB
    T[HTTP test harness] --> A[App A / JVM A]
    T --> B[App B / JVM B]
    A --> L1A[(Caffeine L1 A)]
    B --> L1B[(Caffeine L1 B)]
    A --> R[(Redis L2 isolated)]
    B --> R
    A --> DB[(PostgreSQL isolated)]
    B --> DB
    T -. test-only fault injection .-> R
    T -. assertions / metrics .-> DB
~~~

Có thể chạy hai Spring Boot containers bằng Docker Compose/Testcontainers hoặc hai Java processes bằng `ProcessBuilder`. **Testcontainers chỉ tạo Redis/Postgres trong một `@SpringBootTest` không tự tạo hai JVM ứng dụng.**

### Readiness và identity

Harness đợi:

- App A/B HTTP ready, schema migrations/fixtures hoàn tất.
- `processInstanceId`/`cacheInstanceId` khác nhau.
- Cả A/B kết nối **đúng một Redis/DB test instance**.
- Nếu test invalidation events, subscriber thực sự subscribed và reconciled.
- Source query counters có thể đo và reset/đọc delta theo runId.

### Chỉ thao tác trong môi trường cô lập

Các lệnh `FLUSHDB`, `FLUSHALL`, restart/stop Redis hoặc simulated partition **chỉ dùng** trên Redis/container test mà run sở hữu. Không áp dụng trên shared production/staging cache; xóa toàn bộ Redis có thể phá cả session, locks hoặc queues ngoài phạm vi bài học.

## 37. Test 1 — Mất một key nóng, mọi JVM cùng đọc

~~~text
Given:
  Product 42, version 18 trong DB.
  L1 A/L1 B trống cho key này, Redis L2 có entry.
When:
  Xóa đúng Redis test key product:42.
  Phát 100 requests đồng thời tới A và B cùng key.
Then:
  Responses không sai version/tenant.
  Actual DB source loads nằm trong budget/cơ chế coalescing
  được hệ thống cam kết.
  Redis được populate lại với envelope/version đúng.
  In-flight futures được dọn sau success/error.
~~~

Nếu thiết kế chỉ có local single-flight, nhiều JVM có thể compute trùng. **Không assert đúng một DB query toàn cluster khi không có distributed coordinator**. Thay bằng budget rõ và expected duplicate upper bound sau khi test topology.

### Biến thể: loader bị lỗi

Chặn DB load key 42 khiến timeout; mọi waiters phải nhận kết quả lỗi/fallback phù hợp và in-flight state được dọn. Khi DB hồi phục, request mới có thể thử lại theo retry policy; không trả `ABSENT` chỉ vì source timeout.

## 38. Test 2 — Mất một dải key trên shard/nhóm

~~~text
Given:
  1.000 hot keys trải trên các partitions.
  Warm selected keys vào Redis và một phần L1.
When:
  Làm unavailable một group keys/shard trong test topology,
  hoặc xóa có chọn lọc keyspace test thuộc runId.
Then:
  Các keys không bị ảnh hưởng vẫn có hit/độ trễ phù hợp.
  Nhóm mất key dùng bounded source loads, không tràn DB.
  Không có cross-tenant/old-schema fallback.
  Eviction/partial loss metrics chỉ đúng affected group.
~~~

Nếu production là Redis Cluster, cần **test thật trên topology nhiều shards** cho các vấn đề hash slots/failover; xóa 100 keys trong Redis standalone chỉ mô phỏng partial key loss, không chứng minh route/failover Cluster.

## 39. Test 3 — Redis rỗng, L1 lần lượt hết hạn

~~~text
Given:
  Redis L2 có 20.000 test keys, App A/B L1 đã warm một phần.
  DB safe recovery budget cấu hình cho run.
When:
  Trên Redis test cô lập, xóa logical cache namespace.
  Gửi workload phân phối hot/cold keys qua A/B.
  Cho một App B restart khiến L1 B cold.
Then:
  Không vượt source QPS/concurrency/queue deadline budget.
  Live critical traffic được ưu tiên.
  Warm-up nạp hot keys theo batch, dừng khi nguồn quá tải.
  Source version/RYW/tenant correctness không bị nới lỏng.
  Redis/Caffeine metrics phục hồi có kiểm chứng.
~~~

**Quan trọng:** không bắt buộc warm 100% keys. Nếu 90% traffic-weighted hot coverage đạt được với 5% keyspace, có thể coi warm-up đạt mục tiêu vận hành khi p95/p99/source QPS ổn định.

### Negative cache trong cùng test

Trộn nhiều ID chắc chắn không tồn tại với sản phẩm có thật. Dù Redis negative entries mất, app chỉ được cache `ABSENT` sau khi source xác nhận đúng; Redis timeout/DB timeout phải tạo lỗi phân biệt. Kiểm tra source load budget chống random-key attack.

## 40. Test 4 — Redis lỗi kết nối nhưng key chưa chắc mất

~~~text
Given:
  Redis chứa value v18, App A còn L1 hợp lệ.
When:
  Chặn network giữa App B và Redis trong test.
  App B GET, sau đó Redis connection trở lại.
Then:
  Cache error metric tăng, không bị ghi là cache MISS thuần túy.
  B dùng bounded source/fallback hoặc lỗi theo contract.
  Không có retry storm làm request vượt deadline.
  Redis lại reachable không kéo theo FLUSH/duplicate mass warm.
~~~

Biến thể test: Redis GET timeout, Redis SET OOM, Redis DEL failure, serializer mismatch. Mỗi failure cần kết quả riêng; đặc biệt **eviction failure sau commit** phải kích hoạt retry/reconciliation/version barrier thay vì bị nuốt.

### Chứng minh reconnect có thể thấy bản cũ

Trong lúc disconnected, App A commit v19, B còn L1 v18. Khi Redis hồi phục, B không được tự đánh dấu SAFE chỉ vì TCP connected; phải xử lý subscriber event gap hoặc kiểm source version tùy contract.

## 41. Test 5 — Race: loader cũ sau invalidation

Không gửi ngẫu nhiên 1.000 requests rồi hy vọng race xảy ra. Test hook có barrier đúng giữa **source snapshot read** và **cache publication**:

~~~mermaid
sequenceDiagram
    participant T as Test harness
    participant A as App A
    participant B as Writer B
    participant DB as Source
    participant R as Redis
    T->>A: Arm loader barrier for K
    T->>A: GET K
    A->>DB: Read committed v18
    DB-->>A: v18
    A-->>T: Barrier entered before put
    T->>B: PUT K commit v19
    B->>R: Invalidate K/generation v19
    B-->>T: committedVersion=19
    T->>A: Release loader barrier
    A->>R: Attempt publish old v18
    R-->>A: Reject/stage under old version
    T->>B: GET K minVersion=19
    B-->>T: >= v19 or valid bounded error
~~~

### Điều kiện pass

- Test bắt được snapshot v18 **trước commit**, không chặn trước DB SELECT (nếu không A có thể đọc v19).
- Sau commit v19, loader v18 không publish/serve dưới key current trái contract.
- Request RYW `minVersion=19` không trả v18 kể cả L1 còn stale.
- Nếu A bắt đầu trước commit và eventual contract cho phép, response v18 cho request A ban đầu có thể hợp lệ; phải nêu ranh giới.
- Barriers có deadline và cleanup trong `finally`, không để CI treo.

### Test transaction rollback

Khi writer update v19 **chưa commit**, không được publish v19 vào shared cache rồi rollback để các reader khác thấy giá chưa từng commit. Invalidation after commit cần thiết, nhưng vẫn phải chống stale repopulation từ loader bắt đầu trước commit.

## 42. Test 6 — Warm-up dừng khi DB quá tải

~~~text
Given:
  Redis test rỗng; manifest có 50.000 keys.
  Background source budget = 300 loads/s.
When:
  Warm worker nạp batch, DB p99 vượt ngưỡng stop criteria.
Then:
  Warm worker giảm hoặc dừng source request rate.
  Không xếp hàng vô hạn.
  Live high-priority requests còn slot ưu tiên.
  Metrics ghi attempts/success/errors/skipped.
  Có thể resume khi nguồn ổn định, revision còn hợp lệ.
~~~

Biến thể:

- Một key lớn gây Redis OOM/rejected write: không lặp PUT vô hạn.
- Redis L2 restart lần nữa giữa warm: worker idempotent, không tạo duplicate storm.
- A/B cùng nhận warm trigger: không nhân đôi toàn bộ source loads.
- Release đổi namespace trong lúc warm: old worker chỉ publish old generation hoặc bị fencing.
- Replica lag: không ghi v18 vào v19 namespace chỉ để “hoàn tất manifest”.

## 43. Observability: phân biệt cache cold, Redis down và DB slow

| Tín hiệu | Nguồn đo | Giúp trả lời |
| --- | --- | --- |
| `cache_l1_hit/miss` | Caffeine A/B | Pod nào cold, pod nào còn local entry? |
| `cache_l2_hit/miss` | Redis adapter | L2 thật sự miss hay chỉ không được gọi vì L1 hit? |
| `cache_read_errors_total` | Adapter/CacheErrorHandler | Redis timeout/connection/schema failure? |
| `cache_put_errors_total` | Redis/Caffeine adapter | Compute thành công nhưng populate fail? |
| `cache_evict_errors_total` | Invalidation pipeline | DB update có thể để stale entry? |
| `source_loads_total` | Repository adapter/DB | Tải nguồn thực tăng bao nhiêu? |
| `source_load_inflight` | Bulkhead | Có vượt concurrency budget? |
| `source_queue_wait_seconds` | Source gate | Có hàng chờ gây p99? |
| `source_rejected_total` | Load shedding | Bao nhiêu requests bị từ chối để bảo vệ DB? |
| `source_pool_pending/active` | JDBC pool | Pool cạn chưa? |
| `redis_evicted_keys` | Redis per-node | Eviction do capacity tăng không? |
| `redis_expired_keys` | Redis per-node | TTL có đồng loạt hết không? |
| `redis_used_memory/maxmemory` | Redis | Có memory pressure? |
| `redis_connection_errors` | Client | Network/failover/reconnect ổn không? |
| `cache_entry_source_age` | Read adapter | Value bao lâu chưa revalidate? |
| `cache_version_rejects_total` | Freshness/RYW guard | Có stale bị chặn đúng? |
| `cache_warm_attempts/succeeded` | Warm worker | Có bao nhiêu keys thử/nạp thành công? |
| `cache_warm_traffic_coverage` | Traffic histogram | Hot traffic đã warm bao nhiêu? |
| `cache_invalidation_lag_seconds` | Event pipeline | JVM nhận/applied event chậm? |
| `subscriber_connected/reconciled` | Listener | Node đã an toàn sau reconnect? |
| HTTP p95/p99, 5xx | Gateway/app | Sự cố lan đến client? |
| CPU/GC/heap/network | App/Redis/DB | Phục hồi tạo resource pressure? |

Các tên metrics là minh họa; Actuator/Micrometer, Caffeine và Redis exporter có tên thực tùy phiên bản. `source_loads_total`, `cache_version_rejects_total` và warm coverage thường cần instrumentation ứng dụng.

### Đọc đúng mẫu số

- L1 hit rate = L1 hits / tổng L1 lookups.
- L2 conditional hit rate = L2 hits / số L1 misses đi tới L2.
- Redis `keyspace_misses` không đếm requests đã HIT Caffeine.
- Tổng source loads phải tính **mọi JVM** hoặc đọc DB counters đúng runId.
- Redis restart làm counters có thể reset; dùng **rate, delta và restart markers**.

### Alert theo tác động nguồn

Một hit rate giảm ngắn có thể do traffic mix bình thường. Alert hữu ích khi kết hợp:

~~~text
L2 miss/error spike
AND source QPS / DB pool waits rising
AND API p99 or error budget degrading
~~~

Redis errors tăng nhưng L1 hit cao và DB bình thường vẫn cần xử lý, song ưu tiên có thể khác một incident đã làm DB quá tải. Dùng **tác động đo được**, không suy mọi cache miss đều là critical outage.

## 44. Runbook: phát hiện → bảo vệ → nạp lại → xác nhận

### A — Nhận biết

1. Phát hiện miss/error spike theo L1/L2 và Redis node/shard.
2. Xác minh source QPS, JDBC pool, p99, API errors và replica lag.
3. Phân loại partial eviction, TTL wave, namespace rollout, flush, Redis outage hoặc serializer mismatch.
4. Đánh dấu affected tenants/groups, source version và thời điểm sự cố.

### B — Bảo vệ

1. Tạm dừng warm jobs rộng, retries/refresh không cần thiết.
2. Áp rate/concurrency budget **toàn cụm**, ưu tiên live critical traffic.
3. Cho phép stale grace **chỉ khi contract cho phép**, fail closed với quyền/giao dịch chặt.
4. Kiểm tra breaker/fallback không biến cache error thành `ABSENT` hay success giả.
5. Nếu rollout/autoscaling tăng cold pods, điều chỉnh có kiểm soát theo quy trình vận hành.

### C — Khôi phục

1. Xác nhận Redis read/write path ổn định, auth/topology đúng.
2. Kiểm tra restored dataset có cần namespace generation mới hay revalidation.
3. Dùng hot-key manifest có source revision, limit bytes/QPS/concurrency/deadline.
4. Warm theo batch, phối hợp workers tránh duplicate source loads.
5. Theo dõi minVersion/invalidation gap/stale publication trước khi tăng traffic.

### D — Xác nhận kết thúc

1. Correctness PASS cho updates, negative cache, tenant và RYW.
2. Source load/DB pool/p95/p99 nằm trong recovery SLO.
3. Redis hit ổn định, eviction không leo thang, memory còn headroom.
4. Các pods/subscribers đã reconcile sau event gaps.
5. Recovery không tạo TTL-synchronized expiry wave tiếp theo.
6. Ghi postmortem: nguyên nhân, timeline, affected clients và guardrails còn thiếu.

### Không nên làm

Đừng chạy `FLUSHALL` lần nữa để “reset sạch”, restore data cũ không kiểm version, xóa toàn bộ Caffeine L1 ở mọi JVM cùng lúc hoặc gửi warm-all trước khi DB có capacity. Các thao tác đó có thể biến incident có thể cô lập thành outage diện rộng.

## 45. Case study: Redis mất toàn bộ key, database quá tải khi recovery

**Bối cảnh giả định:**

~~~text
24 Spring Boot pods.
Caffeine L1 maximumSize=10.000, expireAfterWrite=30s.
Redis L2 dùng chung, product DTO TTL=5 phút.
Database nguồn: safe sustained 1.500 read queries/s.
Traffic toàn API: 18.000 GET requests/s.
Normal L1 hit: 75%, L2 conditional hit: 80%.
~~~

### Trước sự cố

Với mô hình gần đúng và mỗi miss cần một source read:

\[
Q_{\mathrm{DB,normal}}=
18{,}000(1-0.75)(1-0.80)
=900\ \mathrm{reads/s}
\]

Database đủ ngân sách 1.500 reads/s cho tải nguồn. Redis/Caffeine đang giảm tải đúng kỳ vọng.

### Sự cố

~~~text
T0 Redis L2 keyspace bị xóa trong môi trường cache.
T1 L1 vẫn hit 75%, nhưng 25% requests phải xuống L2 cold.
T2 DB tiềm năng nhận 4.500 source reads/s.
T3 DB pool wait tăng, p99 tăng, retries bắt đầu.
T4 Autoscaler thêm pod; những pod mới có L1 cold.
T5 DB chịu tải lớn hơn nữa; cả API xuất hiện 5xx.
~~~

Việc Redis hồi phục connectivity tại T1 **không giải quyết** overload vì dataset vẫn cold. Các retry không giới hạn làm số loads lớn hơn số miss ban đầu.

### Sai lầm khi xử lý

1. Restart toàn bộ 24 pods để “kết nối Redis lại” → xóa nốt các bản L1 còn hit.
2. Chạy bulk warm cho 200.000 product IDs ngay → cạnh tranh source slots với live traffic.
3. Tăng Caffeine TTL vô hạn cho stale entries → người dùng có thể thấy giá cũ sau commit.
4. Đặt Redis `SET` retry mỗi 50 ms khi OOM → làm Redis overload nặng thêm.
5. Chạy `FLUSHALL` lần nữa vì một số pod vẫn có value cũ → xóa cả dữ liệu cache vừa khôi phục.

### Phương án phục hồi có kiểm soát

**Phút đầu:** bật recovery gate, source concurrency/rate cap toàn cụm, ưu tiên critical requests; giữ các L1 entries **còn hợp lệ** theo hardDeadline/version. Tạm dừng warm jobs rộng và rollout cold pods.

**Khi Redis ổn định:** khởi động warm job cho 1.000 hot product keys, giới hạn **200 source loads/s** trong ngân sách sau khi dành quota cho live traffic. Phân tán warm theo tenant/size; không để 24 pods đồng thời chạy cùng một manifest.

**Khi traffic-weighted hit phục hồi:** mở rộng sang các category first pages/hot keys tiếp theo, nhưng stop khi DB p99/pool pending vượt ngưỡng. Long-tail requests được lazy-load có bounded permits hoặc lỗi tạm khi quá tải.

**Khi hoàn tất:** đo L1/L2 hit, Redis memory/evictions, actual DB QPS, API p95/p99, RYW failures và subscriber state. Tiếp tục kiểm tra sau 5 phút để tránh một TTL wave mới khi hot keys cùng expire.

### Tính ngân sách

Nếu live traffic vẫn tạo 1.000 source reads/s và DB safe budget 1.500:

~~~text
Total DB budget: 1.500 reads/s.
Live reserved:   1.000 reads/s.
Warm reserved:     200 reads/s.
Safety headroom:   300 reads/s.
~~~

Không giả định live chỉ còn 1.000 trong mọi thời điểm; recovery controller phải đo **actual source load** và giảm warm khi live misses tăng. Headroom cần tính source query complexity, write workload và DB background tasks.

### Điều kiện coi là thành công

- Không trả bản thấp hơn `committedVersion` cho request RYW.
- Cache failure không bị chuyển thành `NOT_FOUND`/`EMPTY`.
- Source QPS/concurrency, DB pool waits không vượt ngưỡng đã chọn.
- Warm hot set đạt traffic coverage mục tiêu; không bắt buộc warm toàn keyspace.
- Redis errors/evictions giảm, không tạo retry storm hoặc stale repopulation.
- Rolling deploy và autoscaling không tái tạo cold miss storm.

## 46. Ma trận chấp nhận hành vi chịu lỗi

| Sự cố hoặc trạng thái | Điều kiện pass có ý nghĩa | Lỗi thường bị bỏ sót |
| --- | --- | --- |
| Một key Redis bị xóa | Source load bounded, result đúng | Stampede cùng key |
| Một nhóm keys bị eviction | Chỉ affected group tăng miss, không tràn DB | Fallback quét toàn keyspace |
| Redis full logical loss | Recovery mode, staged warm, source QPS bounded | Warm-all/retry storm |
| Redis read timeout | Error metric, fallback trong budget hoặc lỗi rõ | Coi timeout là cache miss/ABSENT |
| Redis put OOM | Không trả result nghiệp vụ sai | Retry SET vô hạn |
| Redis evict fail sau commit | Retry/reconcile/version safety | Nuốt exception và trả success giả |
| L1 còn value, L2 rỗng | Chỉ dùng nếu version/age/tenant cho phép | “Còn trong RAM là an toàn” |
| L1 v17, request minVersion v18 | Không 200 v17 | RYW bị bỏ qua để tăng availability |
| DB replica lag | Chờ/route primary/error bounded | Populate cache bằng snapshot cũ |
| Source timeout | Lỗi phân biệt, không cached ABSENT | Negative poisoning |
| Redis serializer mismatch | Quarantine/miss/error có telemetry | Default field làm sai DTO |
| Redis restore từ snapshot cũ | Revalidate/version namespace | Hồi sinh value đã invalidated |
| Pub/Sub reconnect | Reconciliation/version checks | Giả định message tự replay |
| Loader v18 hoàn tất sau v19 | Không ghi đè current key bằng v18 | Chỉ assert DEL thành công |
| Warm job chạy song song | Quota/ownership, không duplicate source storm | Mỗi pod chạy toàn manifest |
| Warm job thấy DB p99 tăng | Giảm/dừng theo stop criteria | Warm tranh nguồn với live traffic |
| Key TTL đồng bộ | Expiry load trong budget | Tạo second-wave sau recovery |
| Multiple tenant fallback | Không dùng value cross-tenant | Bỏ tenant khỏi key khi degraded |
| Caffeine JVM restart | L1 cold nhưng đúng contract | Tưởng Redis shared thì L1 vẫn hit |
| Autoscaling trong cache loss | Source budget không tăng theo số pods | Scale-out làm DB quá tải |
| Search group partial loss | Snapshot/membership đúng theo policy | Trộn query pages khác generation |
| User permissions revoked | Authorization vẫn chạy mỗi request | Stale cache cấp quyền trái policy |
| Negative cache lost | 404 chỉ khi nguồn xác nhận absent | DB timeout bị xem như 404 |
| Bounded error when overloaded | 503/appropriate error có retry control | Xếp hàng vô hạn rồi crash |

### Phân biệt correctness và performance pass

Một hệ thống trả version mới chính xác nhưng nạp 20.000 source loads/s khi DB chỉ chịu 1.500 **không đạt resilience performance**. Một hệ thống trả stale v17 cực nhanh cho request minVersion v18 **không đạt correctness**. Báo cáo test phải có **cả source QPS/latency và result version/freshness**, không chỉ HTTP status.

## 47. Bài tập tình huống có đáp án gợi ý

### Bài A — Redis mất hết nhưng L1 còn warm

Redis bị xóa toàn bộ, Caffeine L1 của 20 pods vẫn hit 70%. Có nên restart ngay tất cả pods để “reset trạng thái” không?

**Gợi ý:** không. Restart làm mất 70% hit còn lại, tăng DB source loads. Trước tiên bảo vệ DB, giữ L1 hợp lệ, phục hồi Redis có chọn lọc, sau đó mới tổ chức rollout nếu cần.

### Bài B — Phân biệt miss và lỗi

`GET Redis key K` trả connection timeout. Code chuyển exception thành `Optional.empty()` rồi cache ABSENT. Điều gì sai?

**Gợi ý:** timeout không xác nhận K không tồn tại, càng không xác nhận record nguồn absent. Phân biệt cache error và source not-found, áp fallback có source budget.

### Bài C — QPS từ 20.000 requests

20.000 reads/s, L1 hit 70%, L2 conditional hit 85%; mỗi miss nguồn có một read. Tải DB baseline và khi L2 rỗng?

**Gợi ý:** baseline `20.000×0.30×0.15=900 reads/s`. Khi L2 hit về 0: `20.000×0.30=6.000 reads/s`, trước khi tính retries/coalescing.

### Bài D — Local limiter không đủ

DB chịu 1.500 reads/s, 20 pods, mỗi pod đặt limiter 1.000 reads/s. Có bảo vệ được DB?

**Gợi ý:** không. Tổng có thể 20.000 reads/s. Cần global budget hoặc phân chia cap theo số pods tối đa, kèm local fallback khi coordination lỗi.

### Bài E — Source concurrency

DB phục vụ 1.000 reads/s, mỗi read trung bình 100 ms. Số in-flight trung bình theo Little's Law?

**Gợi ý:** khoảng 100, nhưng đây không phải semaphore an toàn khi tail latency tăng; phải benchmark DB/pool/QPS và buffer.

### Bài F — 100.000 keys cùng mất

Single-flight đảm bảo chỉ một loader cho mỗi key trong mỗi JVM. Có bảo đảm DB không bị 100.000 loads không?

**Gợi ý:** không. Single-flight chỉ gộp cùng key; phải giới hạn aggregate distinct-key loads và admission.

### Bài G — Một hot key bị eviction

Một product hot bị Redis eviction trong lúc 12 JVM đều thiếu local entry. Kiểm tra gì ngoài HTTP 200?

**Gợi ý:** actual source load count, coalescing/local-distributed behavior, DB QPS, retries, p99, version/tenant correctness và Redis repopulation.

### Bài H — Redis restore từ RDB cũ

DB đã commit v19 và Redis DEL v18. Sau restart Redis restore snapshot chứa v18. Có thể cho client HIT như bình thường?

**Gợi ý:** không mặc nhiên. Phải kiểm version/generation/hardDeadline hoặc dùng namespace mới để tránh hồi sinh stale entries.

### Bài I — Caffeine expireAfterAccess

App B giữ product v18, nhiều requests làm `expireAfterAccess` tiếp tục gia hạn idle expiration. Redis đã bị xóa. Dùng TTL kiểu này để bảo đảm cập nhật mới trong 5 phút có đúng không?

**Gợi ý:** không. Hot entry có thể sống lâu hơn mốc freshness mong muốn. Dùng hardDeadline/version check/invalidation riêng.

### Bài J — CacheErrorHandler nuốt Redis eviction error

Writer commit v19 nhưng Redis DEL thất bại, handler bỏ qua exception. Điều gì có thể xảy ra?

**Gợi ý:** các JVM/Redis vẫn giữ v18, gây stale. Cần durable invalidation retry/reconciliation, version barrier và phát hiện lỗi; một exception sau commit cũng không thể rollback DB đã commit.

### Bài K — Negative cache mất

Redis negative cache trống; hàng nghìn requests cho IDs không tồn tại phải query DB. Khi DB timeout, nên lưu `NOT_FOUND` TTL 5 phút?

**Gợi ý:** không. Timeout không chứng minh absent. Giới hạn source reads, cache negative chỉ sau kết quả xác nhận, TTL/invalidation theo INSERT.

### Bài L — Warm job chạy trên mọi pod

24 pods mỗi pod được yêu cầu nạp 1.000 hot keys cùng lúc. Nhược điểm?

**Gợi ý:** có thể tạo 24.000 loads cho 1.000 keys, tranh DB pool. Dùng coordinator/partition/leader/idempotency và quota toàn cụm.

### Bài M — Warm 100% keyspace

1 triệu keys, nhưng top 1.000 keys tạo 90% traffic. Khi Redis cold, nên ưu tiên gì?

**Gợi ý:** warm 1.000 hot keys theo budget, giữ long-tail lazy/limited. Đo traffic-weighted coverage, không chỉ số keys warm.

### Bài N — Redis OOM và retry

Redis từ chối SET do `noeviction`, app retry 20 lần ngay lập tức. Có ích không?

**Gợi ý:** thường không; capacity không tự tăng vì retry, còn tạo thêm tải. Giảm admission/result size, sửa maxmemory policy/capacity, ghi cache write error.

### Bài O — Version barrier trong recovery

User PUT product v19 tại App A, App B cache cold và đọc DB replica v18. Có thể trả 200 v18 vì “cache vừa mất” không?

**Gợi ý:** không nếu request có `minVersion=19`. Route primary/chờ bounded watermark hoặc trả lỗi, không degrade correctness.

### Bài P — Pub/Sub gap khi Redis lỗi

B có L1 v18, subscriber mất kết nối đúng lúc A commit v19. Reconnect có tự replay event không?

**Gợi ý:** không. Redis Pub/Sub không durable replay. Cần reconciliation/TTL/version barrier hoặc durable consumer protocol end-to-end.

### Bài Q — Loader hoàn tất muộn

A đọc v18, B commit v19 và DEL Redis, A SET v18 sau đó. Vì sao test “DEL đã thành công” vẫn chưa đủ?

**Gợi ý:** v18 bị populate lại. Test publication race và áp fencing/version-safe CAS/current-generation.

### Bài R — Cache key schema mới

Deploy v3 dùng namespace mới, Redis vẫn có toàn bộ `v2` keys nhưng app không đọc được. Đây là “Redis data loss” hay “logical cold start”?

**Gợi ý:** logical cold start. Không copy v2 bừa nếu schema/rules khác; staged warm namespace v3, cleanup có kiểm soát.

### Bài S — Redis hit rate ổn nhưng DB quá tải

L1 hit rate cao, Redis hit rate ổn, DB pool vẫn cạn. Các nguồn tải nào cần kiểm tra?

**Gợi ý:** background warm jobs, refresh, retries, source version checks, noncached endpoints, key fan-out, DB writes và duplicate loads. Hit rates chỉ đo một phần đường.

### Bài T — Stale grace cho quyền truy cập

Redis down, L1 còn một permission allow v17 nhưng admin vừa revoke v18. Có nên trả stale allow để giữ availability?

**Gợi ý:** thường không với quyền yêu cầu revocation chặt. Fail closed hoặc kiểm nguồn đủ mới; không dùng stale grace chung cho dữ liệu nhạy cảm.

### Bài U — Restart tất cả app sau Redis cold

Vì sao autoscaling/rolling restart đồng thời có thể khiến source QPS tăng dù thêm app instances?

**Gợi ý:** mỗi JVM mới không có L1, Redis cũng cold; thêm compute/network capacity web không tạo DB capacity.

### Bài V — Testcontainers chưa đủ

JUnit `@SpringBootTest` dùng Redis Testcontainer và 100 threads. Có chứng minh L1 isolation hai pods không?

**Gợi ý:** chưa. Cần hai Java processes/containers độc lập với cacheInstanceId khác, cùng Redis L2/DB.

### Bài W — TTL wave sau warm

50.000 keys được warm trong một phút, TTL tất cả đúng 10 phút. Sự cố nào có thể lặp?

**Gợi ý:** đồng loạt expiry và second-wave miss storm. Dàn TTL hợp lệ bằng jitter/subtractive refresh và nguồn budget.

### Bài X — Search pagination

L2 page 1 miss và được nạp từ snapshot mới; page 2 vẫn hit bản cũ. User thấy item trùng/thiếu. Cần kiểm gì?

**Gợi ý:** query membership/snapshot generation, pagination consistency, grouped invalidation và TTL phù hợp contract.

## 48. Checklist production: chuẩn bị trước khi cache mất dữ liệu

### Mô hình và hợp đồng nghiệp vụ

- [ ] Xác định cache data có thể bị mất; không trộn chung với Redis dùng cho stateful session/locks/queues mà không có durability plan riêng.
- [ ] Phân loại L1 Caffeine per JVM và Redis L2 shared, đúng read-through path thực tế.
- [ ] Có nguồn dữ liệu có thẩm quyền, version/transaction contract rõ.
- [ ] Phân biệt cache hit, legitimate miss, expired, evicted, read failure, serializer failure, negative/empty values.
- [ ] `ABSENT` chỉ được cache sau nguồn xác nhận, không chuyển timeout thành not-found.
- [ ] Mỗi route có consistency/freshness contract: eventual, RYW, authorization, immutable hoặc strict transactional.
- [ ] Stale grace và hardDeadline được quy định theo loại dữ liệu, không mặc định stale luôn được phép.
- [ ] Người vừa ghi có cách truyền committedVersion/minVersion đáng tin giữa các instances.

### Hạn mức tải và dự phòng

- [ ] Dự toán miss storm từ traffic và hit rates có điều kiện, đo actual source loads.
- [ ] Có source rate/concurrency budget **toàn cụm**, local safe cap khi coordination lỗi.
- [ ] Bounded queue/wait/overall request deadline cho cache và source, không chờ vô hạn.
- [ ] Rate limit, bulkhead, circuit breaker và retry budgets không xung đột.
- [ ] Warm-up/background refresh sử dụng chung ngân sách với live traffic.
- [ ] Có ưu tiên critical APIs và backpressure/load shedding khi nguồn gần bão hòa.
- [ ] Fallback khi Redis lỗi được thiết kế rõ: valid L1, bounded source hoặc lỗi hợp lệ; không trả dữ liệu bịa.
- [ ] Mỗi caller timeout/cancel không phá in-flight work mà callers khác vẫn dùng.
- [ ] Local single-flight có error cleanup; distributed coordination nếu dùng có owner/lease/fencing.
- [ ] Không giả định Spring `sync=true` là exactly-once computation toàn Redis Cluster.

### Key, TTL, invalidation và persistence

- [ ] Cache key phân biệt tenant, resource, schema và source generation/version khi cần.
- [ ] Redis `maxmemory`/eviction policy và Caffeine maximumSize/Weight được lựa chọn theo workload.
- [ ] TTL retention và hard freshness deadline không bị reset khi L1/L2 promote.
- [ ] TTL jitter hoặc staggered refresh tránh key wave thứ hai sau warm.
- [ ] Redis restore từ RDB/AOF được kiểm source version/generation trước khi tin restored entries.
- [ ] Redis failover, Cluster hash slots và per-shard metrics được kiểm nếu production dùng topology đó.
- [ ] Có after-commit invalidation, durable relay/outbox khi sự kiện không được phép mất.
- [ ] Pub/Sub disconnect/reconnect có reconciliation; không giả định replay message đã mất.
- [ ] Loader cũ không ghi lùi version mới sau DEL/invalidation.
- [ ] CAS/version-safe publication thực sự atomic theo topology; không dùng GET rồi SET làm giả CAS.
- [ ] Search/derived-query cache có group/snapshot generation xử lý INSERT/DELETE membership.
- [ ] Negative cache có TTL/invalidation riêng và chống random-key cardinality abuse.
- [ ] Trong rolling deploy, old/new serializers, namespaces và memory overhead được kiểm soát.

### Spring, lỗi và bảo mật

- [ ] Spring CacheManager/CacheErrorHandler được test theo provider thật, không dựa vào mock.
- [ ] `@Cacheable`/`@CacheEvict` không bị self-invocation bypass qua `this`.
- [ ] Cache read, put, evict, clear failure có metrics/policy **khác nhau**, không nuốt evict lỗi âm thầm.
- [ ] DB commit và cache invalidation không bị hiểu nhầm là một distributed transaction atomic.
- [ ] Cache hit/fallback vẫn kiểm authorization ở boundary phù hợp, không dùng stale permission để cấp quyền sai.
- [ ] Degraded path giữ tenant/permission scope, không bỏ field key chỉ để giảm CPU.
- [ ] Không dùng raw token, PII, cache keys hoặc cardinality cao làm public metrics labels.
- [ ] Không để test-only fault endpoints/Redis admin commands lộ trong production.

### Recovery operations và observability

- [ ] Có cache health/miss spike alerts gắn source QPS/DB pool/p99 và API errors.
- [ ] Có recovery state machine/operational modes và hysteresis chống flapping.
- [ ] Có hot-key manifest từ nguồn thống kê đáng tin, không phụ thuộc Redis keyspace đã mất.
- [ ] Warm theo priority/traffic-weighted coverage; không bắt buộc full keyspace.
- [ ] Warm job có sourceQps, concurrency, Redis write QPS, bytes, deadline và stop conditions.
- [ ] Warm-up workers có ownership/partitioning, không nhân đôi loads theo số pods.
- [ ] Warm-up nhường live traffic, dừng khi DB p99/pool pending vượt ngưỡng.
- [ ] Có nguồn metrics L1/L2 hit, Redis eviction/expire, load execution, queue/retry/error, source version rejects.
- [ ] Có runbook điều tra partial vs full data loss, Redis unavailable vs empty, namespace changes và schema mismatch.
- [ ] Không dùng `FLUSHALL` hoặc mass-delete trên production như thao tác phục hồi mặc định.
- [ ] Đã thực hành dry run trên môi trường test, gồm DB budget và rolling restart.

### Test chấp nhận

- [ ] Hai JVM độc lập + Redis/PostgreSQL test có process/cache identity khác nhau.
- [ ] Một hot key bị mất và 100 callers đồng thời không vượt source load budget.
- [ ] Một nhóm keys bị eviction không ảnh hưởng dữ liệu không liên quan.
- [ ] Redis full loss và App B restart không kéo DB vượt quota toàn cụm.
- [ ] Redis timeout/SET OOM/DEL failure được phân loại đúng, không biến thành false cache miss/ABSENT.
- [ ] Negative cache sau INSERT, query membership sau UPDATE/INSERT/DELETE được test.
- [ ] Publisher event mất/reconnect và restored old cache data không trả version sai.
- [ ] Barrier test loader v18 finish sau commit v19 không repopulate current key sai.
- [ ] RYW minVersion không bị phá khi Redis cold hoặc replica lag.
- [ ] Warm job dừng khi DB overload và có thể resume/idempotent khi điều kiện tốt.
- [ ] Recovery hoàn tất có kiểm tra **correctness lẫn performance**, không chỉ hit rate hay HTTP 200.

## 49. Tổng kết

**Cache có thể mất một phần key hoặc bị xóa toàn bộ** mà không đồng nghĩa nguồn dữ liệu có thẩm quyền đã mất. Tuy nhiên, việc hàng nghìn requests từ **Caffeine L1, Redis L2** đồng loạt chuyển sang DB có thể khiến một lỗi cache nhỏ trở thành **cascading outage**, nhất là khi retry/refresh/autoscaling làm tăng tải. Phải phân biệt **cache MISS**, **expiration/eviction**, **read error**, **negative/empty result** và **data version mismatch** trước khi quyết định fallback.

Giải pháp chịu lỗi không phải chỉ “cache miss thì query DB”. Cần có **nguồn tải được giới hạn theo toàn cụm**, local single-flight và distributed coordination khi có lợi, bounded queues/deadlines, circuit breaker và load shedding khi nguồn bão hòa. Sau full loss, hãy **làm nóng có chọn lọc theo hot-key traffic và cost**, dùng manifest với ngân sách QPS/concurrency/bytes/deadline, giảm hoặc dừng warm khi DB p99 xấu đi. Giữ các giá trị L1 còn hợp lệ, nhưng không lấy stale cache làm lý do bỏ qua tenant, quyền hay read-your-writes.

Mỗi result phải có **sourceVersion/freshness metadata** phù hợp để không tái cấp tuổi từ bản cache cũ, không hồi sinh snapshot đã invalidated và không cho loader v18 ghi lại sau khi v19 đã commit. Spring `@Cacheable`, Caffeine và Redis giúp xây đường đọc nhanh; nhưng correctness cần kiểm tra cả **proxy/self-invocation, after-commit invalidation, Pub/Sub gaps, serializer versions, Redis failover và nguồn replica lag**.

Cuối cùng, hãy **kiểm thử fault injection trên hai Spring Boot JVM độc lập với Redis/DB cô lập**, đo actual source executions, Caffeine/Redis hits, cache errors, Redis eviction, DB pool waits, p95/p99 và những lần version thấp bị từ chối. **Phục hồi thành công** là khi dịch vụ tiếp tục trả dữ liệu đúng hợp đồng và quay lại mức tải/độ trễ bền vững — không phải khi tất cả key đã được nạp lại hoặc Redis vừa trả PONG.
