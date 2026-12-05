# Khôi phục dần và làm nóng có kiểm soát sau sự cố

> **Chương:** Khả năng chịu lỗi  
> **Module:** `DATA_CACHING`

## 1. Vì sao cache hồi phục lại có thể làm hệ thống sập thêm lần nữa?

Một ứng dụng Spring Boot chạy 12 instance, dùng **Caffeine L1** trong từng JVM và **Redis L2** làm cache dùng chung. Mọi instance đều đọc dữ liệu gốc từ PostgreSQL hoặc một API nguồn. Trước sự cố:

```text
Incoming requests:                   5.000 request/s
Effective cache hit rate:           95%
Requests cần đọc nguồn:             khoảng 250 request/s
Ngưỡng tải nguồn đã kiểm nghiệm:     800 read/s
```

Redis gặp sự cố rồi trở lại với một keyspace gần trống. Đồng thời nhiều JVM mới khởi động nên Caffeine local cũng lạnh. Nếu mỗi request cache miss đều gọi nguồn và các instance đồng thời chạy một job “warm tất cả products”, số read xuống PostgreSQL có thể vượt rất xa **800 read/s**. Khi DB bắt đầu chậm:

- Loader đồng thời tăng vì mỗi thao tác giữ thread lâu hơn.
- Connection pool và các hàng đợi lấp đầy.
- Timeout dẫn tới retry, làm QPS nguồn tăng thêm.
- Một số entry được tạo với dữ liệu cũ nếu phục hồi từ snapshot/replica chưa đồng bộ.
- Redis vừa hồi phục lại chịu cơn bão `GET`/`SET`/serialize; CPU, memory và network tăng vọt.
- API p99 xấu đi dù dashboard báo “Redis đã UP”.

**Một cache có thể phục hồi về mặt kết nối nhưng toàn hệ thống chưa phục hồi về mặt tải và tính đúng đắn.** Bước quan trọng không phải “làm sao nạp đầy cache nhanh nhất” mà là **phục hồi có điều tiết, đặt giới hạn tải nguồn và xác minh mỗi lớp dữ liệu trước khi mở rộng traffic**.

Trong module **DATA_CACHING**, chúng ta thiết kế cache key, TTL, eviction, invalidation, bảo vệ cache stampede và caching phân tán bằng Caffeine, Redis và Spring Cache để giảm độ trễ/tải nguồn **mà vẫn giữ đúng dữ liệu, độ mới và ngân sách dung lượng**. Bài này đặt các cơ chế đó vào giai đoạn **sau sự cố**, khi những giả định về hit rate, memory, concurrency và event delivery không còn đúng.

### Mục tiêu học tập

Sau khi học xong, bạn có thể:

1. Phân biệt **service recovery**, **cache recovery** và **cache warm-up**.
2. Xây state machine khôi phục theo giai đoạn có tiêu chí chuyển trạng thái đo được.
3. Ước lượng origin load khi hit rate đột ngột giảm, tính ngân sách riêng cho traffic thật và background warmers.
4. Lựa chọn working set, thứ tự ưu tiên, tốc độ và concurrency làm nóng phù hợp.
5. Dùng bounded executors, token bucket, semaphore, single-flight và load shedding để tránh **recovery stampede**.
6. Xử lý Redis reconnect, failover/replica lag, Caffeine cold start, TTL jitter và versioned cache fills.
7. Quyết định lúc nào được dùng stale, lúc nào phải fail-closed hoặc đọc nguồn có thẩm quyền.
8. Viết ví dụ Spring Boot/Caffeine/Redis và kiểm thử cold-start, fault injection, event loss và race condition.
9. Quan sát p95/p99, hit/miss theo tầng, origin QPS, warm-up progress, retries, error rate và freshness.
10. Lập runbook phục hồi và rollback mà không tạo thêm một đợt sập.

## 2. Phân biệt ba loại phục hồi

| Khái niệm | Câu hỏi chính | Tiêu chí chưa đủ |
| --- | --- | --- |
| **Service recovery** | API có xử lý traffic trong ngân sách lỗi/độ trễ không? | Pod `Running` hay health check trả `200` |
| **Cache recovery** | Cache kết nối, đọc/ghi và keyspace có hợp lệ theo contract không? | Redis nhận `PING` |
| **Cache warm-up** | Working set hữu ích đã được nạp trở lại dưới giới hạn tải chưa? | Tất cả key đã được `SET` vào Redis |

Cache warm-up là một phương tiện, **không phải mục tiêu cuối**. Có những hệ thống nên **không warm gì cả**, để traffic tự lấp cache qua single-flight khi hit rate dự kiến thấp hoặc truy vấn có cardinality rất cao.

### 2.1. Các tình huống khôi phục khác nhau

| Sự cố | Trạng thái cache sau đó | Ưu tiên đầu tiên |
| --- | --- | --- |
| Redis restart với persistence hợp lệ | Có thể còn nhiều key nhưng tuổi/version cần kiểm | Xác minh kết nối, serializer, TTL, freshness |
| Redis mất dữ liệu/keyspace trống | L2 lạnh gần toàn bộ | Bảo vệ source QPS, warm hot set có chọn lọc |
| Failover sang Redis replica | Có thể thiếu writes gần nhất hoặc lag | Xác minh consistency, đặc biệt invalidation/version |
| JVM rollout hàng loạt | Caffeine L1 lạnh, L2 có thể còn nóng | Stagger rollout, tận dụng L2, tránh cùng warm L1 |
| DB outage, Redis còn data | Có thể phục vụ một số stale theo hợp đồng | Phân loại dữ liệu, không serve stale tùy tiện |
| Network partition | Một số instance không tới Redis hoặc source | Deadline, circuit breaker, failover/fail-closed |
| Invalidation bus offline | Các L1 có thể không nhận sự kiện | Reconcile version/invalidate trước khi tin cache |
| Serializer/schema đổi | Key còn nhưng payload không đọc được | Versioned namespace, không retry decode vô hạn |

**Không chạy một playbook “flush rồi warm tất cả” cho mọi loại sự cố.** Redis còn hợp lệ và Redis mất dữ liệu hoàn toàn cần chiến lược rất khác.

## 3. Vẽ ranh giới tải của hệ thống trước khi warm

```mermaid
flowchart TB
    CLIENT[HTTP / jobs / workers] --> GATE[Ingress rate limit / overload guard]
    GATE --> APP[Spring service]
    APP --> L1{Caffeine L1}
    L1 -- hit --> OUT[Return validated value]
    L1 -- miss --> L2{Redis L2}
    L2 -- hit hợp lệ --> POP[Fill L1]
    POP --> OUT
    L2 -- miss / lỗi --> LOAD[Source read gate / bulkhead]
    LOAD --> DB[(Database / API nguồn)]
    DB --> FILL[Version-aware fill Redis + L1]
    FILL --> OUT
    WARM[Warm-up workers: bounded + throttled] --> LOAD
    REC[Recovery controller + health / metrics] --> WARM
    REC --> GATE
    L1 -.-> HEAP[JVM heap / GC]
    L2 -.-> REDIS[Redis memory / network / CPU]
    LOAD -.-> POOL[DB pool / source concurrency]
```

Sơ đồ là một **cache-aside hai tầng do ứng dụng thiết kế**; **Spring Cache không tự động ghép hai CacheManager thành một cache-aside L1→L2 có invalidation nhất quán**. Nếu dùng Spring `@Cacheable` trên các tầng, phải xác định rõ đường lookup/fill/fallback và advice/proxy behavior.

### 3.1. Hai nguồn tải phải được tính chung

```text
Tải nguồn tổng ≈
    request cache misses cần load thật
  + background warm-up reads
  + refresh/retries
  + các request không dùng cache
  + admin/batch/ETL reads
```

Đừng đặt warm-up budget bằng **toàn bộ** năng lực DB vì traffic người dùng thật vẫn đang chạy.

### 3.2. Cache hit rate giảm đột ngột

Nếu tổng ingress `R` và hit rate toàn tầng `h`, lượng request có thể đi xuống loader gần đúng:

\[
\lambda_{\text{miss}} = R(1-h)
\]

Trong trạng thái ổn định của ví dụ:

```text
R = 5.000 request/s
h = 0,95
lambda_miss ≈ 5.000 × 0,05 = 250 request/s
```

Sau sự cố, `h = 0`:

```text
lambda_miss ≈ 5.000 request/s
```

Nguồn chỉ chịu 800 read/s: **không có cấu hình tăng số thread/pool nào làm 5.000 read/s bỗng thành an toàn**. Phải hạn chế traffic xuống nguồn, shed/fallback có deadline, giảm ingress hoặc cho phép một số cached stale đã được xác minh khi hợp đồng cho phép.

**Lưu ý mẫu số:** `R(1-h)` là ước lượng **miss requests**, không nhất thiết bằng SQL QPS. Single-flight, batching và hit từ một tầng khác có thể làm số source calls thấp hơn; retries/refresh/fan-out có thể làm cao hơn. Đo `origin_read_calls_total` thật.

### 3.3. Little's Law và số loader in-flight

Trong giai đoạn đủ ổn định:

\[
L = \lambda W
\]

Với `λ = 400` loads/s và thời gian load trung bình `W = 50ms`:

```text
L ≈ 400 × 0,05 = 20 concurrent loads
```

Nếu nguồn chậm từ 50ms lên 200ms trong khi arrival chưa giảm, concurrency trung bình:

```text
L ≈ 400 × 0,20 = 80 concurrent loads
```

Hàng đợi/connection wait lại làm `W` tăng tiếp. **Không lấy Little's Law để kết luận cần mở 80 DB connections** nếu DB chỉ chịu an toàn 30 queries đồng thời; thay vào đó đặt bulkhead, hạn chế arrival và backpressure.

## 4. State machine phục hồi: không bật warm-up ngay khi Redis trả PING

Một thiết kế có thể dùng các trạng thái:

```mermaid
stateDiagram-v2
    [*] --> NORMAL
    NORMAL --> DEGRADED: Cache/source lỗi vượt ngưỡng
    DEGRADED --> PROBING: Tín hiệu hạ tầng trở lại
    PROBING --> WARMING: Đủ kiểm tra correctness & capacity
    WARMING --> NORMAL: SLO đạt ổn định trong cửa sổ quan sát
    WARMING --> DEGRADED: DB/Redis quá tải hoặc mismatch
    PROBING --> DEGRADED: Probe thất bại
    NORMAL --> WARMING: Cold rollout được phép
    DEGRADED --> [*]: Dừng service theo runbook (nếu cần)
```

### 4.1. `NORMAL`

- Caffeine/Redis phục vụ bình thường theo TTL/invalidation đã thiết kế.
- Ghi baseline: hit rates theo tầng, source QPS, p95/p99, DB pool wait, Redis latency, GC, evictions.
- Đặt sẵn warm-up controller/capacity budgets; **đừng đợi sự cố mới viết script preload không giới hạn**.

### 4.2. `DEGRADED` — ổn định trước

Khi Redis timeout hoặc DB lỗi:

- Dừng hoặc giảm mạnh **background warmers/refreshers**.
- Bật/giữ concurrency limit cho tải nguồn; hạn chế retries.
- Chọn rõ đường fail-closed, stale-on-error hoặc controlled error theo nhóm dữ liệu.
- Ngăn request queue vô hạn; dùng timeout/deadline và admission control.
- Không `FLUSHALL` Redis hay restart mọi app pods theo phản xạ.

### 4.3. `PROBING` — xác minh trở lại, chưa đẩy tải

Thử một số requests có kiểm soát:

- Redis read/write/TTL/serializer trên **test key có namespace và TTL riêng**.
- Redis Cluster/Sentinel topology, routing, auth/TLS và replication mode.
- Source read p95/p99, error rate, DB connection pool và remaining capacity.
- Cache payload schema/namespace phiên bản hiện tại.
- Quy tắc freshness, policy revision và event backlog/invalidation bị lỡ.

**Redis PING thành công chỉ chứng minh có đáp ứng ping trên một đường kết nối.** Nó không xác nhận user-data key đọc đúng, TTL đúng hay origin nguồn đã khỏe.

### 4.4. `WARMING` — khởi động từ mức tải nhỏ

- Chọn **hot keys hợp lệ** từ dữ liệu truy cập trước sự cố, không quét toàn bảng.
- Chia budget giữa user traffic và warmers.
- Giới hạn QPS, concurrency và queue; áp dụng jitter/batch.
- Ưu tiên đọc source theo version/freshness, tránh stale overwrite.
- Tăng từng bậc khi SLO, nguồn, Redis và correctness ổn định.
- Dừng hoặc giảm khi source pool wait, p99, retry/timeout hay version mismatch tăng.

### 4.5. `NORMAL` trở lại

Một service chỉ chuyển về `NORMAL` khi các mục tiêu đã đạt **qua một cửa sổ quan sát hợp lý**, không chỉ vì warm job đếm xong keys.

Điều kiện có thể gồm:

```text
Redis health:        reads/writes/latency ổn định
Source utilization:  dưới ngưỡng bảo vệ
API p99:             trong SLO
Origin QPS:          trong ngân sách
Warm working set:    phần hot có hit rate đủ tốt
Freshness:           không có mismatch vượt chính sách
Queue/retries:       không tăng liên tục
```

Ngưỡng số học cụ thể là **đặc tính workload**, không có “70% hit là đã khỏi sự cố” đúng cho mọi cache.

## 5. Recovery gates nên dựa trên metric, không chỉ đợi cố định

Một kế hoạch tăng dần minh họa:

| Giai đoạn | Warm source reads/s tối đa | Điều kiện giữ/tăng |
| --- | ---: | --- |
| 0 — Stabilize | 0 | Chặn warmers, giảm lỗi |
| 1 — Canary | 10 | Đúng schema/version, error rate thấp |
| 2 — Low load | 40 | DB/Redis p95/p99 ổn định |
| 3 — Moderate | 100 | Headroom còn đủ, cache hit hot set tăng |
| 4 — Target | 200 | Không vượt tổng source budget |
| 5 — Normal | Theo demand | Gỡ recovery warm job, giữ admission policy |

**Các số là ví dụ**, không phải tốc độ nên áp vào production. Nếu sau bước 2 origin `pool.wait.p99` tăng hoặc error rate vượt mức, quay lại 1 hoặc 0; **đừng tiếp tục theo lịch “mỗi phút tăng gấp đôi”**.

### 5.1. Điều kiện dừng (kill switch)

Warm-up phải có kill switch/feature flag rõ, ví dụ:

```text
cache.recovery.warmup.enabled = false
```

Chính sách chuyển sang `DEGRADED` khi:

- Source timeout/5xx/connection wait vượt budget.
- Redis reconnect flaps, pending commands hoặc memory/evictions tăng đột biến.
- API p99 vượt SLO vì warm-up.
- Version/serializer mismatch hoặc invalidation lag khiến key không đáng tin.
- Circuit breaker nguồn mở hoặc release/canary health bất thường.

**Một kill switch phải dừng việc nộp task mới**, còn các task đang chạy cần deadline/cancellation; tắt flag không tự hủy một triệu futures đã xếp hàng.

### 5.2. Hysteresis tránh chuyển trạng thái liên tục

Không chuyển `DEGRADED → NORMAL → DEGRADED` liên tiếp vì một vài health probes. Dùng:

- Cửa sổ quan sát đủ dài.
- Khác ngưỡng vào/ra (hysteresis).
- Tối thiểu số mẫu/thành công.
- Cooldown trước khi tăng warm budget.
- Giới hạn tốc độ thay đổi budget.

Hysteresis giúp chống nhiễu nhưng **không thay giới hạn tải cứng**. Nếu source đã bão hòa, dừng warm ngay thay vì chờ đủ một khoảng thời gian chỉ để thỏa state machine.

## 6. Kiểm kê mức độ tin cậy trước khi nạp lại dữ liệu

Cache sau outage có thể chứa dữ liệu:

1. **Hợp lệ và còn fresh:** cùng schema, version và TTL theo policy.
2. **Đã quá soft TTL nhưng còn trong hard bound:** có thể phục vụ stale cho nhóm cho phép.
3. **Hết hạn hoặc version cũ:** phải refresh/evict.
4. **Không thể giải mã:** serializer/schema mismatch, key phải được cách ly/loại.
5. **Không đủ thông tin kiểm chứng:** không tự nâng thành fresh chỉ vì Redis đọc được.

### 6.1. Freshness khác tính toàn vẹn và quyền truy cập

Một payload có CRC hợp lệ vẫn có thể là **giá v7 cũ** trong khi DB đã commit v8. Một permission cache entry `ALLOW` còn TTL nhưng quyền đã revoke không thể coi là an toàn chỉ vì Redis vừa phục hồi.

Đối với quyền truy cập, giao dịch tài chính, tồn kho hay hạn mức, cần **source version, revision/epoch hoặc authoritative read** theo hợp đồng; stale-on-error không phải fallback mặc định.

### 6.2. Redis persistence không phải snapshot của nghiệp vụ

Redis RDB/AOF/replication khôi phục dữ liệu theo cơ chế riêng; một bản Redis snapshot có thể không bao gồm những key/invalidation gần đây. Không suy:

```text
Redis PING = OK
Redis key = exists
=> Cached decision/value is current
```

Phải kiểm tra schema version, thời điểm/cache age, source revision hoặc một tiêu chuẩn freshness hợp lệ trước khi đưa key cũ trở lại phục vụ.

### 6.3. Read path phải biết bản nào là source-of-truth

Redis và Caffeine là **copies**, không mặc định trở thành quyền nguồn khi DB đang lỗi. Nếu production cho phép phục vụ một số stale data trong outage, phải có hard age, đánh dấu stale và policy riêng theo resource/action.

## 7. Chọn working set: warm đúng key, không warm mọi key

Không cần nạp lại 50 triệu entries nếu 95% traffic tập trung vào 20.000 keys.

### 7.1. Xác định hot keys bằng bằng chứng

Nguồn đề xuất:

- Top-K access counters/telemetry **trước** sự cố.
- Các keys có frequency cao trong cửa sổ gần đây.
- Các danh mục/query phổ biến ổn định.
- Data dependencies cần cho luồng quan trọng sau restart.
- Key thuộc những tenants/features có lưu lượng thật, không dựa vào một request bất thường.

Không đưa raw user IDs hoặc bí mật vào metrics có cardinality lớn; nếu danh sách hot keys là dữ liệu nhạy cảm, lưu nó trong kho có ACL/retention phù hợp.

### 7.2. Xếp mức ưu tiên

| Ưu tiên | Loại dữ liệu | Cách warm phù hợp |
| --- | --- | --- |
| P0 | Keys của luồng sống còn, biết nguồn/version | Warm có kiểm soát, đúng security policy |
| P1 | Hot read-only reference data | Warm qua source read, batch vừa phải |
| P2 | Top search/card/list DTO hợp lệ | Chỉ warm nếu key/params ổn định |
| P3 | Rarely accessed / one-hit keys | Không warm; để request tự load |
| Special | Permissions, inventory, payment balance | Thường bypass background ALLOW warm hoặc yêu cầu authoritative verification |

### 7.3. Thứ tự nóng không đồng nghĩa dữ liệu được phép dùng

Key rất hot nhưng đã bị xóa/thu hồi quyền sau outage không được đưa lại từ snapshot cũ. Warm job cần xác minh:

- Key canonical/scope và tenant/locale.
- Serializer/schema version.
- Content version/ACL policy và TTL.
- Source read access; không dùng cache hit cũ như nguồn để “warm” một bản sai.
- Không warm negative entry `NOT_FOUND` từ DB lỗi như một absence thật.

### 7.4. Warm-on-demand và prewarm là hai cơ chế bổ sung

- **Prewarm:** nạp một hot subset trước hoặc trong lúc traffic tăng, có ngân sách riêng.
- **On-demand fill:** request thật miss thì loader đi qua single-flight + bulkhead.
- **Staged warm:** làm P0, quan sát, rồi P1/P2; không cố đuổi theo toàn bộ working set ngay.

Prewarm chỉ có lợi nếu **tần suất dùng lại đủ cao** để bù chi phí đọc nguồn và ghi cache. Với queries nhiều tham số unique, prewarm có thể làm DB chậm hơn trong khi hit rate gần như không tăng.

## 8. Tính ngân sách origin cho recovery

Giả sử DB đã được benchmark chịu tối đa `800 read/s` với p99 và CPU trong ngưỡng an toàn. Ở hiện tại có:

```text
Origin sustainable capacity:               800 reads/s
Tải các đường bắt buộc không dùng cache:     100 reads/s
Tải request cache miss đang được chấp nhận: 300 reads/s
Headroom dự trữ cho burst/failure:          150 reads/s
-------------------------------------------------------
Warm-up budget tối đa sơ bộ:                250 reads/s
```

\[
B_{\text{warm}} =
\max\left(0,\ C_{\text{source}} - R_{\text{direct}}
 - R_{\text{live misses}} - R_{\text{reserve}}\right)
\]

Ở đây `C_source` là **capacity được kiểm nghiệm với latency/CPU mục tiêu**, không phải con số connection pool hay số queries từng đạt một lần trong benchmark ngắn.

### 8.1. Budget là biến động, không phải cấu hình vĩnh viễn

Khi source p99 tăng, capacity an toàn có thể giảm; khi traffic tăng, `R_live misses` cũng tăng. Recovery controller cần ưu tiên requests thật, và **warm budget phải giảm trước khi để traffic người dùng tranh hết DB pool**.

Một quy tắc điều khiển minh họa:

```text
Nếu source_error_rate > error_budget
   hoặc origin_pool_wait_p99 > threshold
   hoặc API_p99 > SLO:
      warm_budget = 0 hoặc hạ ngay

Nếu các chỉ số ổn định đủ một cửa sổ:
      tăng warm_budget một bước nhỏ
```

Đừng đặt một vòng điều khiển tự động chưa được thử nghiệm vào production; cần limits, hysteresis, audit của quyết định controller và manual override.

### 8.2. Cần tổng budget cho cả cụm

Nếu có 12 pods, mỗi pod tự đặt `warm QPS = 100`:

```text
12 × 100 = 1.200 warm reads/s
```

Nó đã vượt capacity DB 800, **chưa tính user traffic**. Phân ngân sách theo:

- Cluster-wide rate limiter/leased quotas nếu cần hard upper bound.
- Chia cố định số slot trên mỗi pod dựa trên **số replicas tối đa**, không chỉ số hiện tại.
- Một warm-up coordinator duy nhất phân key và giao bounded batches.
- Source-side admission control để chặn khi clients vượt cam kết.

Per-pod limit hữu ích nhưng **không phải global limit**. Nếu autoscaler đổi số replicas trong lúc recovery, tổng nguồn có thể tăng đột ngột.

### 8.3. Rate limit khác concurrency limit

Giới hạn `200 reads/s` vẫn có thể xuất hiện 200 requests đồng thời trong một burst ngắn. Giới hạn `20 concurrent loads` có thể tạo 2.000 reads/s nếu mỗi load hoàn thành trong 10ms.

Phải dùng cả:

1. **Rate/burst budget** (token bucket/leaky bucket).
2. **Concurrent in-flight budget** (semaphore/bulkhead).
3. **Queue capacity** và **maximum wait**.
4. **Deadline** khi gọi source.
5. **Retry budget**.

Ví dụ:

```text
Warm QPS:        <= 100 source calls/s
Warm burst:      <= 10 requests
Warm inflight:   <= 8
Warm queue:      <= 32
Source deadline: 150 ms
Retries:         <= 1, backoff có jitter
```

Những số trên chỉ minh họa cấu trúc budget, không phải cấu hình production.

## 9. Token bucket, semaphore và bounded queue phối hợp thế nào?

```mermaid
flowchart TD
    C[Warm candidate] --> D{Dedup / version hợp lệ?}
    D -- Không --> SKIP[Skip]
    D -- Có --> RATE{Token bucket còn quota?}
    RATE -- Không --> WAIT[Retry có deadline / ưu tiên khác]
    RATE -- Có --> PERMIT{Bulkhead còn permit?}
    PERMIT -- Không --> WAIT
    PERMIT -- Có --> Q{Bounded executor nhận task?}
    Q -- Không --> RET[Release permit, metric reject, retry later]
    Q -- Có --> SRC[Source load với timeout]
    SRC --> CHECK{Version / freshness vẫn hợp lệ?}
    CHECK -- Không --> DROP[Không ghi stale; retry có kiểm soát]
    CHECK -- Có --> CACHE[Cache fill / TTL]
    CACHE --> RELEASE[Release permit]
    DROP --> RELEASE
```

**Thứ tự implementation có thể khác**; điều quan trọng là không giữ permit vô hạn trong queue và không tiêu token vô nghĩa khi task đã bị từ chối. Nếu queue giữ permit từ lúc enqueue, đó cũng là một lựa chọn nhưng cần tính cả waiting tasks trong budget; nếu chỉ acquire khi task chạy thì bounded executor queue vẫn cần giới hạn riêng.

### 9.1. Token bucket

Token bucket có:

- `rate`: số token nạp mỗi giây;
- `capacity`: số token có thể giữ để cho phép burst;
- mỗi source read tiêu một token theo định nghĩa.

**Không dựa vào một `AtomicInteger` reset mỗi giây với nhiều JVM để có global QPS bound.** Đồng hồ, race và retry có thể vượt mức. Với hard cluster-wide source budget, dùng nguồn limiter có tính atomic phù hợp, lease hoặc đặt admission control ở DB/gateway.

### 9.2. Semaphore/bulkhead

Một semaphore `N` hạn chế số loader đang chạy trong vùng bảo vệ. Nó không làm SQL nhanh hơn; nó ngăn một lần cache-miss storm chiếm quá nhiều DB connections.

Nếu `N = 8` nhưng 10 pods độc lập cùng cấu hình `8`, toàn cụm vẫn có thể chạy `80` loads đồng thời. Cần tính capacity tổng và các code paths khác cùng gọi DB.

### 9.3. Bounded queue

Một queue `LinkedBlockingQueue` không khai báo capacity có thể chứa số lượng tasks rất lớn. Các task giữ references tới keys, request contexts, futures hoặc buffers; JVM có thể OOM **dù Caffeine cache đã có `maximumSize`**.

Ưu tiên bounded queue, rejection có metrics và retry có deadline. `CallerRunsPolicy` có thể làm HTTP request thread trở thành warm loader nếu warm submission xuất phát từ request; điều này thường không mong muốn cho API p99.

### 9.4. Single-flight theo key

`Caffeine.Cache.get(key, mappingFunction)` hoặc `LoadingCache` có thể phối hợp các loads cùng key trong một cache instance, tránh duplicate loads cho một hot key. Nhưng:

- Không giới hạn 10.000 **khác keys** cùng miss.
- Không single-flight giữa 12 JVM độc lập.
- Với Redis/distributed coordination phải thiết kế lock lease, timeout và version/fencing.
- Một loader ném lỗi không được cache `ERROR` thành value hợp lệ.

**Single-flight theo key kết hợp global bulkhead** chứ không thay thế nhau.

## 10. Phân bổ ưu tiên: người dùng trước, warmer sau

Khi recovery, hai loại công việc cạnh tranh:

| Loại | Mục tiêu | Ưu tiên khi thiếu nguồn |
| --- | --- | --- |
| Foreground live miss | Trả request đang chờ | Cao hơn, vẫn chịu deadline/bulkhead |
| Background warm | Tăng hit rate tương lai | Thấp; có thể pause/reject |
| Background refresh | Làm mới entry gần hết tuổi | Tùy freshness contract; thường có quota riêng |
| Batch/report/ETL | Công việc nội bộ | Có budget riêng, không được né source gate |

Ví dụ chia source budget:

```text
Tổng source read budget:    800 calls/s
Foreground/khác dự kiến:   450 calls/s
Reserve:                  150 calls/s
Warm tối đa:               200 calls/s
```

Nếu foreground tăng lên 650 calls/s, **warm xuống 0** (giữ reserve) thay vì cho cả hai tiếp tục tranh connections.

### 10.1. Kiểm soát ở nguồn để tránh bypass

Một `WarmupService` có rate limit không bảo vệ nguồn nếu:

- Request miss loader khác gọi repository trực tiếp.
- Job batch đọc DB ngoài source gate.
- Rejected tasks retry vào một HTTP endpoint riêng không có limit.
- Nhiều JVM tăng pods làm tổng QPS tăng.

Thiết kế một **source admission/bulkhead shared per dependency** hoặc một lớp facade bắt buộc để cả foreground/refresh/warm được tính ngân sách; source DB vẫn nên có pool/queue/timeout bảo vệ riêng.

### 10.2. Có cần trả `429`/`503` không?

Khi tải không thể xử lý trong deadline:

- `429 Too Many Requests` có thể phù hợp với client-specific rate limiting.
- `503 Service Unavailable` có thể phù hợp với overload tạm thời.
- `Retry-After` có thể hỗ trợ clients retry có kiểm soát khi phù hợp HTTP semantics.

Đừng áp một mã lỗi cho mọi trường hợp; chọn theo API contract. Quan trọng hơn: **client retries cần backoff/jitter** và không được tạo vòng lặp vô hạn hay retry storm.

### 10.3. Đừng trả dữ liệu cũ như một biện pháp load shedding vô điều kiện

Một product catalog có thể chấp nhận stale trong vài giây nếu đã cam kết. Nhưng quyền truy cập bị revoke, inventory cho thanh toán, số dư hoặc giá chốt đơn **không được serve stale chỉ để đạt availability**. Chính sách fail-open/fail-closed phải rõ cho từng nhóm resource/action.

## 11. TTL jitter chống đồng loạt hết hạn sau warm

Nếu prewarm 100.000 keys cùng lúc với TTL chính xác `300s`, chúng có thể **đồng loạt hết hạn sau 5 phút**, gây một đợt stampede thứ hai.

Giải pháp thường gặp: phân tán expiry:

\[
TTL_{\text{key}} = TTL_{\text{base}} + J
\]

với `J` là jitter ngẫu nhiên/ổn định theo key trong giới hạn cho phép.

### 11.1. Ví dụ

```text
base TTL    = 300s
jitter      = uniform [-30s, +30s]
effective   = 270..330s
```

**Cảnh báo correctness:** nếu 300s là **hard freshness upper bound**, cho TTL tới 330s **vi phạm hợp đồng**. Chọn jitter chỉ làm **ngắn hơn** hard TTL:

```text
hard max    = 300s
jitter      = uniform [0s, 45s]
effective   = 300s - jitter  (255..300s)
```

Với dữ liệu đặc biệt nhạy hoặc dùng lease/version, TTL phải được chọn theo quy tắc tương ứng, không chỉ theo mục tiêu phân tải.

### 11.2. Redis TTL và Caffeine TTL khác nhau

- Redis `EXPIRE`/`SET EX` thường đặt TTL trên key; Redis xác định expiration theo clock/semantics của server.
- Caffeine `expireAfterWrite`/`Expiry` được áp theo policy local; Caffeine hỗ trợ variable expiry khi cần.
- `expireAfterAccess` có thể kéo dài tuổi khi hit, **không phù hợp làm hard upper bound** cho dữ liệu đòi độ mới.

Không được ngầm giả định hai TTL ở L1/L2 phối hợp thành một upper bound duy nhất. L1 có thể sống lâu hơn Redis; invalidation/version phải xử lý trên cả hai tầng.

### 11.3. Không nhầm jitter với retry backoff

TTL jitter phân tán **thời điểm hết hạn** của cache keys. Retry backoff/jitter phân tán **thời điểm gọi lại sau lỗi**. Hệ phục hồi thường cần cả hai, nhưng mỗi thứ tác động tải theo cơ chế khác nhau.

## 12. Hot-key recovery: một key, nhiều readers

```mermaid
sequenceDiagram
    participant R1 as Request 1
    participant R2 as Request 2
    participant C as Local Caffeine
    participant G as Loader gate
    participant DB as Source
    R1->>C: get(P42)
    R2->>C: get(P42)
    C->>G: load(P42) một lần nếu provider coalesce
    G->>DB: SELECT P42
    DB-->>G: P42 v8
    G-->>C: P42 v8
    C-->>R1: v8
    C-->>R2: v8
```

Trên **một instance** và với cache/loader API hỗ trợ atomic per-key computation, chỉ một loader có thể xử lý cùng key trong khi các callers khác chờ. Nhưng:

1. Với nhiều JVM, mỗi L1 có thể cùng miss.
2. Với keys khác nhau, concurrency vẫn tăng.
3. Nếu loader chậm, request threads có thể bị giữ trong lúc chờ.
4. Nếu loader trả version cũ sau invalidate, single-flight không giải quyết consistency.

### 12.1. Distributed lock nếu thực sự cần

Một hệ nhiều JVM có thể dùng Redis lock lease với token duy nhất và timeout để giảm duplicate warm:

```text
SET warm-lock:{P42} <unique-token> NX PX <lease-ms>
```

Nhưng:

- **Chủ lease có thể hết hạn mà vẫn đang chạy**.
- Chỉ xóa lock nếu token còn khớp (atomic compare-and-delete), không `DEL` mù.
- Lock không bảo đảm cache fill đúng version: cần sourceVersion/fencing check.
- Redis outage khiến distributed lock không khả dụng; không biến lock failure thành source stampede.
- Không giữ lock quá lâu/chờ vô hạn cho một request.

Trong nhiều hệ thống, **bounded duplicate work** giữa một vài JVM + nguồn có bulkhead còn đơn giản và an toàn hơn một distributed lock khó chứng minh.

### 12.2. Per-key limiter và global limiter

```text
Per-key single-flight:
  P42 nhận 100 requests → gộp bớt duplicate loads

Global concurrency:
  P01..P99 nhận 99 requests → tổng loader <= 8

Global rate limit:
  Không vượt N source calls/s, kể cả loader hoàn tất nhanh
```

Để khôi phục ổn định, xem cả ba chiều thay vì chỉ thêm `sync=true` trên Spring Cache.

## 13. Versioned fill: tránh cache data cũ sau invalidation

Timeline:

```text
t1  Warmer đọc P42 v7 từ nguồn / replica
t2  Writer commit P42 v8 và invalidate cache
t3  Warmer PUT P42 v7 vào Redis
t4  Requests mới đọc v7 từ cache
```

Đây là **stale fill/resurrection**. Nó có thể xảy ra ngay cả khi key đã bị evict sau commit và warmer hoạt động “bình thường”.

### 13.1. Đưa version vào payload

```java
record VersionedValue<V>(
    long sourceVersion,
    V value,
    java.time.Instant loadedAt
) {}
```

Một cache entry có version giúp so sánh. Tuy nhiên **chỉ gắn số version vào value không tự ngăn stale write**; tất cả write paths phải dùng logic không cho version cũ ghi đè version mới hoặc min-known-version.

### 13.2. Conditional write trên Redis phải atomic

Một ví dụ thuật toán:

```text
cachePutIfNewer(key, version, value, ttl):
    currentVersion = READ version
    if currentVersion != null and currentVersion > version:
        return REJECT_OLD
    WRITE version, value, TTL atomically
    return ACCEPT
```

Nếu thực hiện `GET` và `SET` thành hai Redis commands độc lập, một writer khác có thể chen giữa. Với Redis, dùng **Lua script/transaction hoặc thiết kế atomic phù hợp** trên cùng shard/key; trong Redis Cluster phải chú ý hash slot nếu thao tác nhiều keys.

### 13.3. Eviction xóa luôn version thì sao?

Một câu hỏi khó:

```text
Cache v8 bị evict
Warmer v7 về sau
Không còn v8 để so
→ cachePutIfNewer có thể chấp nhận v7
```

Vì vậy đôi khi cần **min-source-version/generation token** có độ bền cao hơn data entry, hoặc đọc authoritative revision trước fill. Không thể chỉ so “version lớn nhất hiện có trong cache” nếu cache có thể mất hết dữ liệu.

### 13.4. Invalidation event có thể đến trễ

Một event `INVALIDATE P42 v8` có thể đến sau cache PUT v9. Consumer không nên mù quáng xóa hoặc hạ generation của data hợp lệ nếu schema/event semantics cho phép so revision; cần event IDs, monotonic policy và idempotent reconciliation.

### 13.5. Version cũng cần tương ứng representation

Một product DTO chứa giá, bản dịch và danh mục không thể chỉ dùng version của bảng product nếu price/translation có thể đổi riêng. Version phải bao phủ **toàn bộ dependency set** của representation; nếu không, warm entry có “version hợp lệ” nhưng body sai.

## 14. Redis quay lại: kiểm tra topology, TTL, keyspace và quyền nguồn

### 14.1. Không tự động flush

Redis keyspace sau failover có thể còn đúng một phần; lệnh phá hủy toàn bộ keys thường làm mọi service cold đồng loạt. Trước khi xóa:

- Xác định namespace/schema version nào thực sự sai.
- Đối chiếu Redis TTL/age/version với source theo sampling.
- Kiểm tra replica lag, failover promotion và write loss window.
- Chọn namespace generation mới hoặc scoped delete nếu cần.
- Lập source capacity plan cho cache misses sau invalidation.

**Không chạy `FLUSHALL` trên shared Redis như một bước khôi phục mặc định.** Nó ảnh hưởng những ứng dụng/vùng cache không liên quan.

### 14.2. Cache schema migration

Sau deployment, JSON/serializer có thể đổi:

```text
old cache key: productView:v2:tenantA:P42
new cache key: productView:v3:tenantA:P42
```

Một namespace version mới tránh đọc nhầm payload cũ nếu migration không tương thích, nhưng đồng thời tạo **cold namespace**. Điều tiết warm và tính memory của cả v2/v3 trong thời gian overlap; đừng tự động xóa cả namespace cũ nếu rollback còn cần.

### 14.3. Redis command pipelining không biến source read thành miễn phí

Khi warm Redis từ DB, pipelining nhiều `SET` có thể giảm network round trips, nhưng:

- Redis vẫn thực thi từng command.
- Client buffers và Redis output/input buffers tăng khi batch quá lớn.
- Một pipeline không tự tạo transaction all-or-nothing.
- Failover giữa batch tạo **partial success/unknown outcomes**.
- Redis Cluster routing theo hash slot có thể khiến batch chia nhiều nodes.

Giới hạn batch size, bytes/batch và timeout; instrument actual successful fills, không giả định toàn batch thành công chỉ vì đã submit.

### 14.4. Redis key scan không phải một warm source đáng tin

`SCAN` của Redis giúp duyệt keyspace theo incremental cursor, nhưng **không phải snapshot nhất quán của data source**, có thể có duplicates khi keyspace thay đổi và không cho biết keys đã mất hoàn toàn. Warm từ `SCAN` chỉ có ích cho mục đích kiểm kê/cache maintenance phù hợp, không thay danh sách hot keys ở telemetry/source.

### 14.5. Redis health và access mode

Kiểm tra:

- Credentials/TLS, connection errors và client timeouts.
- Sentinel/Cluster endpoint, primary/replica roles và failover state.
- Replication lag nếu reads sử dụng replica.
- Memory, `maxmemory-policy`, `evicted_keys`, connected clients, pending commands.
- `used_memory_rss`/fragmentation và command p99.
- Ghi thử một **namespaced test key có TTL** rồi đọc/verify expiration ở môi trường cho phép.

**Không dùng một health probe ghi test key vào production mỗi millisecond**; các probes cũng tiêu Redis capacity và có thể làm méo metrics.

## 15. Caffeine local warm sau rolling restart

Một Caffeine cache thuộc **từng JVM**, nên 12 JVM restart có thể đồng loạt tạo 12 bản copy của hot data.

### 15.1. Stagger rollout

Thay vì restart 12/12 pods cùng lúc:

1. Giữ đủ pods cũ xử lý traffic.
2. Khởi động một số pods mới ở chế độ nhận ít traffic.
3. Warm một P0 hot subset theo quota.
4. Xác minh p99, GC và source QPS.
5. Cho pods mới nhận traffic tăng dần.
6. Tiếp tục rollout theo giới hạn surge/unavailable của deployment.

**Tăng traffic không đồng nghĩa chỉ dựa trên cache hit rate**; pods phải đáp ứng liveness/readiness và source budgets.

### 15.2. Cache L1 phải không stale hơn contract

Redis L2 có TTL 30s nhưng Caffeine L1 có `expireAfterWrite(5m)` có thể phục vụ body cũ lâu hơn sau invalidation nếu không có fan-out/event/version enforcement. Warm L1 từ Redis chỉ đúng khi L2 payload được xác thực phù hợp.

### 15.3. Hạn chế hot-key duplication

Nếu 12 pods cùng warm 20.000 keys:

```text
12 × 20.000 = 240.000 warm attempts
```

Thay vì bắt tất cả pods load từ DB, có thể:

- Warm Redis L2 theo quota trước, sau đó L1 nhận từ L2 khi có traffic.
- Chia key ownership giữa pods nếu cần prewarm local.
- Chỉ warm một số top keys trên từng pod.
- Dùng jitter khi từng pod khởi động.
- Cấm quá nhiều pods cùng vào warm state tại một thời điểm.

Tất cả cách trên cần giữ source truth và invalidation contract; đừng sao chép một snapshot Redis stale vào L1 chỉ vì L2 “đã nóng”.

## 16. Spring Boot: xây warm-up coordinator có giới hạn

**Mục tiêu của ví dụ** là mô tả cấu trúc đáng kiểm thử:

- Warm-up chỉ chạy khi recovery controller cho phép.
- Không chặn HTTP request thread bằng một vòng warm hàng nghìn keys.
- Có executor với queue hữu hạn, in-flight limit và rate budget.
- Có thể từ chối task, requeue có backoff thay vì retry nóng.
- Dùng **trusted source read + version-aware cache fill**, không đọc snapshot cũ rồi ghi đè.
- Có kill switch, metrics và lifecycle shutdown.

Không có một `@Cacheable` annotation đơn lẻ tự cung cấp đầy đủ các thuộc tính trên.

### 16.1. Cấu hình executor riêng cho warm-up

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.annotation.EnableScheduling;

@Configuration
@EnableScheduling
class CacheRecoveryConfiguration {
    @Bean(destroyMethod = "shutdown")
    ThreadPoolExecutor cacheWarmExecutor() {
        return new ThreadPoolExecutor(
            2, 4, 30L, TimeUnit.SECONDS,
            new ArrayBlockingQueue<>(32),
            new ThreadPoolExecutor.AbortPolicy());
    }
}
```

Một executor như vậy có tối đa **4 active workers** và **32 waiting tasks** theo cấu hình này. Nhưng không có nghĩa nguồn bị giới hạn 4 operations trên toàn cluster. Dùng executor riêng tránh một queue refresh chiếm chung pool xử lý nghiệp vụ.

Trong production nên bổ sung:

- ThreadFactory có tên rõ để quan sát thread dumps.
- Task metrics: queued/active/rejected/wait duration.
- Đường shutdown có deadline, `awaitTermination` và `shutdownNow` khi cần.
- Error handler và tracing không log payload/key nhạy cảm.
- Ranh giới commit/version và source timeouts.

### 16.2. Các contract của ứng dụng

```java
import java.util.Optional;

record WarmKey(String tenantId, String productId) {}

record ProductSnapshot(
    long sourceVersion,
    ProductView view) {}

interface HotKeyQueue {
    // Lấy một candidate từ một queue hữu hạn, đã sắp ưu tiên.
    Optional<WarmKey> poll();

    // Requeue có backoff, giới hạn số lần, tránh loop retry nóng.
    void retryLater(WarmKey key);
}

interface WarmSource {
    // Timeout/fail-fast; đọc từ nguồn được phép cho consistency cần thiết.
    ProductSnapshot readTrusted(WarmKey key);
}

interface VersionedCacheWriter {
    // Chỉ ghi khi sourceVersion/generation hợp lệ.
    // Implementation Redis phải đảm bảo compare/write atomic.
    boolean putIfCurrent(WarmKey key, ProductSnapshot snapshot);
}

interface RecoveryRateBudget {
    // Budget được chia ở cấp cluster/source. Không chỉ per-JVM.
    boolean tryConsumeToken();
}
```

Các interface/records này là **kiểu ứng dụng tự định nghĩa**, không phải classes sẵn có của Spring/Caffeine/Redis. Chúng làm rõ contract ở đúng ranh giới để unit/integration test được.

### 16.3. Scheduler không chạy warm vô hạn

```java
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.Semaphore;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.atomic.AtomicBoolean;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

@Component
final class ControlledWarmupCoordinator {
    private final HotKeyQueue keys;
    private final WarmSource source;
    private final VersionedCacheWriter cache;
    private final RecoveryRateBudget rateBudget;
    private final ThreadPoolExecutor executor;

    private final Semaphore permits = new Semaphore(4);
    private final Set<WarmKey> inFlight = ConcurrentHashMap.newKeySet();
    private final AtomicBoolean enabled = new AtomicBoolean(false);

    ControlledWarmupCoordinator(
            HotKeyQueue keys,
            WarmSource source,
            VersionedCacheWriter cache,
            RecoveryRateBudget rateBudget,
            ThreadPoolExecutor cacheWarmExecutor) {
        this.keys = keys;
        this.source = source;
        this.cache = cache;
        this.rateBudget = rateBudget;
        this.executor = cacheWarmExecutor;
    }

    // Recovery controller thay đổi qua một đường admin có xác thực.
    void setEnabled(boolean value) {
        enabled.set(value);
    }

    @Scheduled(fixedDelay = 250)
    public void scheduleNextSmallBatch() {
        if (!enabled.get()) {
            return;
        }

        for (int i = 0; i < 4; i++) {
            if (!permits.tryAcquire()) {
                return;
            }

            var next = keys.poll();
            if (next.isEmpty()) {
                permits.release();
                return;
            }

            WarmKey key = next.get();
            if (!inFlight.add(key)) {
                permits.release();
                continue;  // Cùng key đang được warm.
            }

            if (!rateBudget.tryConsumeToken()) {
                inFlight.remove(key);
                permits.release();
                keys.retryLater(key);
                return;
            }

            try {
                executor.execute(() -> {
                    try {
                        if (!enabled.get()) {
                            return;
                        }
                        ProductSnapshot snapshot = source.readTrusted(key);
                        if (snapshot != null) {
                            cache.putIfCurrent(key, snapshot);
                        }
                    } catch (Exception ex) {
                        // Metric/log có phân loại nguyên nhân,
                        // tuyệt đối không che mọi exception thành NOT_FOUND.
                        keys.retryLater(key);
                    } finally {
                        inFlight.remove(key);
                        permits.release();
                    }
                });
            } catch (RejectedExecutionException rejected) {
                inFlight.remove(key);
                permits.release();
                keys.retryLater(key);
                // Metric: warm_rejected_total++
                return;
            }
        }
    }
}
```

### 16.4. Đọc ví dụ với đúng phạm vi

Đây là **skeletal coordinator để minh họa ranh giới**, chưa phải sản phẩm production có thể sao chép nguyên xi:

1. **Rate budget** phải được triển khai thực sự với semantics cluster-wide cần thiết; interface không tự bảo đảm global QPS.
2. `HotKeyQueue.retryLater` phải hỗ trợ delayed retries, dedup, upper bounds, retry limits và poison-key quarantine. Không được requeue ngay vô hạn.
3. `WarmSource.readTrusted` phải có deadline, security/sourceVersion và bulkhead chung cho các client khác nếu cùng DB.
4. `VersionedCacheWriter` phải thực hiện kiểm tra version atomic hoặc ràng buộc authoritative generation thích hợp.
5. `setEnabled(false)` dừng nhận task mới và làm các task chưa bắt đầu thoát; nó không tự hủy I/O đang chạy. Cần cancellation/timeout thực tế.
6. Một token được tiêu thụ trước khi submit; nếu task bị từ chối, ví dụ **không hoàn token**. Điều đó bảo thủ về rate limit nhưng có thể làm warm chậm; nếu muốn refund, implementation phải làm atomic và không bị double-spend.
7. `permits` giữ từ trước khi enqueue đến khi task kết thúc; do đó giới hạn **tổng task đã accepted nhưng chưa hoàn tất**, không chỉ active source calls. Có thể dùng source semaphore riêng nếu muốn concurrency cao hơn nhưng queue vẫn bounded.
8. Nếu `HotKeyQueue.poll()` hoặc `rateBudget.tryConsumeToken()` ném runtime exception trước `executor.execute`, bản phác thảo cần thêm `try/finally` bảo đảm giải phóng permit/inFlight và rollback/requeue hợp lệ. Bổ sung trong production và unit test đường lỗi; **không xem ví dụ là đã xử lý mọi exceptional path**.
9. Khi có nhiều replicas, mỗi replica cần recovery controller/coordination phù hợp; local `enabled` không đồng nghĩa toàn cluster.

### 16.5. Tại sao không warm trong `@PostConstruct`?

Đoạn code không nên dùng:

```java
@PostConstruct
public void init() {
    for (String id : repository.findEveryId()) {
        expensiveLoadAndCache(id);
    }
}
```

Nó có thể:

- Chặn Spring context startup hoặc kéo dài rollout.
- Làm 12 instances đồng loạt truy vấn DB khi autoscale.
- Không có kill switch khi database bị chậm.
- Nạp mọi key thay vì hot set.
- Làm app liveness/readiness không rõ nghĩa và restart loop kéo dài sự cố.

Nếu cần warm khi ứng dụng đã ready, dùng `ApplicationReadyEvent`/scheduler **để khởi động quy trình bất đồng bộ có kiểm soát**, không chạy vòng warm blocking trong thread publish event. Giữ readiness của API dựa trên **năng lực phục vụ request đúng theo policy**, không ép “cache 100% đầy” mới healthy.

## 17. Phân biệt readiness, liveness và warm progress

### 17.1. Liveness

Liveness trả lời: process có còn hoạt động, event loop/threads cơ bản có tiến triển không? Không gắn liveness vào một Redis key hay DB latency nhất thời khiến orchestrator liên tục kill pods và làm cache lạnh hơn.

### 17.2. Readiness

Readiness trả lời: instance có thể nhận traffic và đáp ứng **hợp đồng** không? Nếu một endpoint có thể trả kết quả hợp lệ với latency chấp nhận mà Caffeine cold, không nhất thiết phải chờ prewarm. Nếu một service không thể xác minh quyền truy cập khi nguồn policy hỏng, readiness có thể cần phản ánh degraded capacity.

Thiết kế theo từng hệ:

| Điều kiện | Liveness | Readiness |
| --- | --- | --- |
| Caffeine trống sau restart | Thường không ảnh hưởng | Có thể ready nếu source gate đủ tải |
| Redis đang timeout | Process vẫn sống | Tùy fallback/capacity/correctness |
| DB pool bão hòa hoàn toàn | Process có thể sống | Có thể không ready hoặc chỉ nhận phần traffic |
| Warm progress mới 10% | Process sống | Không mặc định unready |
| Sai serializer/schema không thể phục vụ đúng | Process có thể sống | Có thể phải unready/fail-closed |

### 17.3. Không dùng restart làm phương án cache recovery tự động

Nếu Redis chưa phục hồi mà mọi pod restart liên tục, Caffeine L1 ấm có thể bị xóa và tạo thêm source misses. Đặt health probes và rollout policy tránh **restart storm**; có thể giữ một phần pods phục vụ cached data hợp lệ theo policy.

## 18. Stale-while-revalidate và stale-if-error khi khôi phục

Một mô hình hai mốc:

```text
write at t0
soft freshness deadline: t0 + 30s
hard stale deadline:     t0 + 90s
```

Nếu t nằm giữa 30s và 90s, hệ thống có thể trả stale **chỉ với data class cho phép**, đồng thời làm mới background có quota. Sau 90s, entry không được trả dù source lỗi.

### 18.1. Các loại dữ liệu nên phân biệt

| Dữ liệu | Có thể phục vụ stale khi outage? | Điều kiện |
| --- | --- | --- |
| Danh mục sản phẩm công khai | Có thể | Hard age, không sai contract hiển thị |
| Thumbnail/preview không cá nhân | Có thể | Version/etag và hard TTL phù hợp |
| Bản dịch/nội dung biên tập | Có thể | Chấp nhận delayed publication |
| Quyền truy cập/ACL | Thường không với ALLOW cũ | Online revision/enforcement theo security SLA |
| Giá chốt đơn/thanh toán | Không nên dùng stale làm giá thực thi | Kiểm tra nguồn hoặc transaction guard |
| Số dư/quota/inventory để cam kết | Không nên | Atomic source decision |
| Kết quả search công khai | Có thể | Cảnh báo độ mới, giới hạn tuổi |

**Không dùng thuật ngữ “stale-if-error” để hợp thức hóa việc che lỗi bảo mật.** Stale nên là trạng thái có thể đo và có tuổi cứng, không bị trộn vào cache hits bình thường.

### 18.2. Soft expiry không thay hard expiry

Caffeine `refreshAfterWrite` có thể khởi tạo reload khi entry đủ tuổi và có request, nhưng refresh failure có thể khiến value cũ còn được phục vụ tùy policy. Nếu nghiệp vụ đặt hard stale bound, cần một **ngưỡng cứng được enforce** độc lập, ví dụ `expireAfterWrite` phù hợp và metadata loadedAt/sourceVersion.

### 18.3. Đảm bảo response có thể được phân biệt

Nếu client cần biết dữ liệu chậm cập nhật, thiết kế contract response/header/telemetry rõ:

```text
cache_result = STALE_WITHIN_BUDGET
source_version = 42
loaded_at = 2026-12-05T02:10:00Z
age_ms = 45000
```

Ví dụ chỉ minh họa metadata; không lộ internal keys hoặc thông tin nhạy cảm trong public response. Không gán một header HTTP không chuẩn rồi cho rằng mọi CDN sẽ xử lý nó như `Warning`/HTTP caching semantics.

## 19. Negative caching và lỗi nguồn trong giai đoạn recovery

Một cache-aside loader có thể phân biệt:

```text
FOUND(value)
NOT_FOUND (nguồn xác nhận không tồn tại)
TEMPORARY_ERROR (DB/Redis timeout)
PERMISSION_DENIED (quyết định nguồn quyền)
INDETERMINATE (không thể xác minh quyền)
```

**Không biến `TEMPORARY_ERROR` thành `NOT_FOUND` rồi cache 10 phút**. Nếu DB đang unreachable, hàng nghìn keys có thể bị “negative-cached” sai và tiếp tục lỗi sau khi nguồn hồi phục.

### 19.1. TTL cho NOT_FOUND

`NOT_FOUND` hợp lệ có thể được cache ngắn để giảm request lặp vào ID không tồn tại. Nhưng:

- Khi tài nguyên mới được tạo, cần invalidation.
- TTL không được dài hơn độ trễ cho phép giữa create và đọc.
- Một lỗi deserialize/timeout không phải absence thật.
- Key phải chứa tenant/locale/authorization context nếu đáp án phụ thuộc.

### 19.2. Tại sao không prewarm negative keys?

Warm lại danh sách “không tìm thấy” cũ sau outage có thể tái tạo thông tin âm không còn đúng, nhất là khi dữ liệu được tạo/xóa thường xuyên. Chỉ warm negative cache nếu có **use case cụ thể, source verification và TTL nhỏ**, không coi nó là thành phần mặc định của hot set.

## 20. Circuit breaker và warmers không được đánh nhau

Khi source chậm, circuit breaker có thể mở để dừng các calls thất bại. Nếu recovery warmer liên tục gửi probes hoặc retries riêng, nó có thể:

- Làm nguồn không có thời gian hồi phục.
- Tạo spikes khi breaker chuyển HALF_OPEN.
- Chiếm hết permitted probes, ngăn traffic người dùng.
- Che nguyên nhân với metric “warm finished” dù requests thật vẫn lỗi.

### 20.1. Dành probe quota riêng

Trong `HALF_OPEN`, cho số probe nhỏ và có timeout, có thể dành ưu tiên cho đường thực. Warmers thường nên **pause** trong lúc source breaker chưa đóng ổn định.

### 20.2. Recovery control không chỉ dựa vào một breaker

Có thể có breaker riêng cho Redis, database, external APIs. Redis breaker đóng không có nghĩa DB breaker cũng đóng. Warm job đọc DB để fill Redis phải tôn trọng **nguồn yếu nhất** trên đường đi.

### 20.3. Retry budget và sự khuếch đại

Giả sử 1.000 misses/s, mỗi layer retry 3 lần:

```text
App loader retries 3 attempts
HTTP client retries 3 attempts mỗi app attempt
Tối đa ~9 downstream calls / một request (nếu semantics như mô tả)
=> 9.000 downstream calls/s
```

Không phải mọi retry policy nhân đúng 9 vì có short circuit và success sớm, nhưng mô hình chứng minh **nested retries nguy hiểm**. Chọn một tầng chịu trách nhiệm retry và giới hạn attempts/backoff/deadline toàn đường.

## 21. Làm nóng từ đâu khi nguồn chưa sẵn sàng?

Không được ngầm xem Redis cache cũ là canonical data. Các lựa chọn:

1. **Source DB/authoritative API khỏe:** load fresh/versioned snapshots từ đó, có rate limit.
2. **Read replica đủ consistency theo SLA:** có thể dùng với non-critical cached views; với writes gần nhất/invalidation cần xét lag.
3. **Trusted precomputed snapshot:** chỉ khi có schema/version/timestamp, scope và cryptographic integrity thích hợp, cùng hợp đồng stale cho phép.
4. **Redis persisted keyspace:** có thể tái sử dụng những keys còn hợp lệ, không coi tất cả key là fresh.
5. **Không có nguồn đáng tin:** pause warm và trả degraded/error hoặc serve stale **chỉ trong phạm vi được duyệt**.

### 21.1. Snapshot ngoài Redis: kiểm tra trước khi import

Nếu warm từ một snapshot có sẵn:

- Xác nhận snapshot version và thời điểm chụp.
- Map vào current schema/serializer.
- Không nhập keys đã revoke hoặc tenant scope bị thay đổi.
- Có strategy reconcile với writes/invalidation phát sinh sau snapshot.
- Giới hạn import QPS, bytes/s và memory peak.
- Đặt TTL tương ứng **tuổi thực của dữ liệu**, không reset age thành “vừa sửa” chỉ vì mới import.

### 21.2. Không reset freshness bằng thao tác COPY

```text
Product P42 v7 được nguồn cập nhật lần cuối: t0
Warm từ snapshot v7 tại:                 t0 + 20 phút
Ghi vào Redis với TTL 30 phút từ lúc import
```

Nếu hợp đồng độ mới tối đa chỉ 5 phút kể từ source update, cách reset TTL này **sai**. `loadedAt` và `sourceUpdatedAt` phải được dùng đúng vai trò; một warm import không phải nguồn dữ liệu đã được refresh.

## 22. Observability: warm progress không đồng nghĩa hệ thống khỏe

### 22.1. Nhìn theo đúng tầng

| Tầng | Chỉ số | Vì sao quan trọng |
| --- | --- | --- |
| API/ingress | RPS accepted/rejected, p50/p95/p99, 5xx, timeout | Ảnh hưởng người dùng |
| Caffeine L1 | Hit/miss, load success/failure, estimated size, evictions | Biết L1 ấm tới đâu và heap pressure |
| Redis L2 client | Command p95/p99, timeout, reconnect, pool wait, pending commands | Redis UP chưa chắc dùng tốt |
| Redis server | CPU, `used_memory`/RSS, evictions, connected clients, replica lag | Phát hiện cluster/shard quá tải |
| Source DB/API | QPS, query p99, DB pool wait, active queries, errors | Budget nguồn có được giữ không |
| Warm controller | State, QPS budget, in-flight, queue depth, rejections | Biết recovery có bị overrun không |
| Hot set | Selected keys, attempted, verified fills, actual hits | Warm có đem lại lợi ích không |
| Retry/circuit | Retry attempts, breaker state, fallback, rejected calls | Phát hiện load amplification |
| Consistency | Source/cache version mismatch, stale served, invalidation lag | Tránh “nhanh mà sai” |
| Deployment | Pods warming, readiness, cold-start duration, restarts | Ngăn rollout thành stampede |

### 22.2. Metric đề xuất

```text
cache_recovery_state{service,cluster}
cache_recovery_transitions_total{from,to,reason}
cache_warm_budget_calls_per_second{dependency}
cache_warm_candidate_total{tier,priority}
cache_warm_attempt_total{tier,outcome}
cache_warm_verified_fill_total{tier}
cache_warm_skipped_total{reason}
cache_warm_inflight{dependency}
cache_warm_queue_depth{executor}
cache_warm_rejected_total{reason}
cache_warm_duration_seconds{phase}
cache_warm_key_load_duration_seconds{source}
cache_warm_source_calls_total{result}
cache_warm_source_bytes_total{source}
cache_source_bulkhead_rejected_total{dependency}
cache_singleflight_waiters{tier}
cache_lookup_total{cache_name,tier,result}
cache_eviction_total{cache_name,cause}
cache_stale_response_total{data_class}
cache_version_mismatch_total{data_class}
redis_command_duration_seconds{operation}
redis_reconnect_total{result}
origin_read_calls_total{dependency,reason}
origin_read_duration_seconds{dependency}
api_request_duration_seconds{route}
```

Đây là **các tên metric gợi ý để tự instrument**, không phải những metric tự xuất đầy đủ bởi Spring, Caffeine, Redis hoặc Micrometer. `route` nên là route template; **không** gắn raw cache key, product ID, tenant ID cá nhân, access token hoặc free-form exception message vào metric labels.

### 22.3. Tỷ lệ warm hoàn tất có nhiều mẫu số

```text
Hot candidates selected:     20.000
Attempted:                  15.000
Successfully fetched:       14.500
Verified fills:             14.200
Actually used after fill:    8.000
```

Các tỷ lệ tương ứng:

```text
Attempt rate       = 15.000 / 20.000 = 75%
Verified fill rate = 14.200 / 20.000 = 71%
Usefulness rate    =  8.000 / 14.200 ≈ 56,3%
```

**Warm verified fill count không đồng nghĩa cache hit rate.** Nạp 14.200 entries có thể vẫn không giúp API p99 nếu traffic chuyển sang keys khác hoặc dữ liệu bị evict ngay.

### 22.4. Đo hiệu quả bằng source QPS và bytes

Mỗi warm key có thể cần một source read và một Redis write. Để đánh giá:

- Lượng source reads thêm do warm.
- Lượng future source reads tránh được nhờ các cache hits sau warm.
- Redis bytes written/evicted và Caffeine heap retained.
- API p95/p99 trong giai đoạn warm, so với nhóm không warm/previous baseline.
- Độ mới sourceVersion và số stale fills bị từ chối.

Khi cost warm vượt benefit trong cửa sổ hữu ích, **giảm hoặc dừng warm**, không cố hoàn thành một checklist “100% nạp dữ liệu”.

### 22.5. Phát hiện recovery giả

Ví dụ:

```text
Redis GET p50: 1 ms (tốt)
Redis GET p99: 150 ms (xấu)
API p99:       900 ms (xấu)
Hit rate:       92% (trông tốt)
DB pool wait:  400 ms (xấu)
```

Không tuyên bố hệ thống bình thường chỉ từ Redis p50 và hit rate. Có thể vẫn có cold-key misses/timeout/retries gây tail latency và source congestion.

## 23. Deterministic tests: giới hạn tải và chống stale fill

### 23.1. Test nguyên tắc atomic version floor trong một JVM

Đây là mẫu local in-memory để thấy tại sao `evict` thôi chưa đủ. Với Redis nhiều JVM, cần một implementation **atomic trên Redis hoặc nguồn có thẩm quyền**, không dùng Java map này như giải pháp phân tán.

```java
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.AtomicBoolean;

record CacheSlot(long minimumVersion, ProductSnapshot value) {}

final class LocalVersionGuard {
    private final ConcurrentHashMap<WarmKey, CacheSlot> slots =
        new ConcurrentHashMap<>();

    // Revoke/invalidation: chặn mọi version thấp hơn newFloor.
    void advanceFloor(WarmKey key, long newFloor) {
        slots.compute(key, (k, current) -> {
            long floor = current == null
                ? newFloor : Math.max(current.minimumVersion(), newFloor);
            ProductSnapshot retained = current == null
                ? null : current.value();
            if (retained != null && retained.sourceVersion() < floor) {
                retained = null;
            }
            return new CacheSlot(floor, retained);
        });
    }

    boolean putIfCurrent(WarmKey key, ProductSnapshot snapshot) {
        AtomicBoolean accepted = new AtomicBoolean(false);
        slots.compute(key, (k, current) -> {
            long floor = current == null
                ? Long.MIN_VALUE : current.minimumVersion();
            if (snapshot.sourceVersion() < floor) {
                return current;  // Older loader cannot resurrect v7.
            }
            ProductSnapshot previous = current == null
                ? null : current.value();
            if (previous != null
                    && previous.sourceVersion() > snapshot.sourceVersion()) {
                return current;
            }
            accepted.set(true);
            return new CacheSlot(floor, snapshot);
        });
        return accepted.get();
    }
}
```

Trong model local, `ConcurrentHashMap.compute` cho một key cho phép chuyển slot atomically. Đối với **Redis Cluster**, version-floor và value phải được đặt trong cùng atomic operation/topology, với strategy persistence/TTL phù hợp.

### 23.2. Test loader cũ ghi sau invalidation

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class LocalVersionGuardTest {
    @Test
    void rejectOldLoadAfterNewVersionKnown() {
        WarmKey key = new WarmKey("tenantA", "P42");
        LocalVersionGuard guard = new LocalVersionGuard();

        // Warmer bắt đầu nạp v7 nhưng chưa put.
        ProductSnapshot oldLoad = new ProductSnapshot(
            7L, new ProductView("P42", "Old product"));

        // Writer commit v8, invalidation cập nhật min-known-version.
        guard.advanceFloor(key, 8L);

        // Warmer đến muộn phải bị từ chối.
        assertFalse(guard.putIfCurrent(key, oldLoad));
    }
}
```

`ProductView` ở đây là DTO minh họa do ứng dụng định nghĩa; constructor phải phù hợp với model của project. Test trên chứng minh **một thứ tự sự kiện cụ thể**; để kiểm tra concurrent interleavings thực, dùng latches/barriers và chạy với source read/write thật hoặc một mô phỏng state machine.

### 23.3. Điểm không hoàn chỉnh của version-floor khi cache bị xóa

`CacheSlot.minimumVersion` ở ví dụ giữ floor trong cùng map. Nếu `slots.remove(key)` hoặc toàn JVM restart, floor mất. Khi đó loader v7 có thể được chấp nhận nếu không có source verification. Đây là **lý do recovery không thể đặt security/correctness guarantees chỉ vào một local map volatile**.

### 23.4. Test concurrency budget

Một kịch bản:

```text
Warm concurrent max = 4
Source loader block bằng CountDownLatch
Submit 30 keys
Expected:
  active loader <= 4
  pending warm tasks <= queue budget
  thêm tasks bị requeue/reject có metric
  kill switch ngăn submissions mới
  khi release latch, mọi permit được trả về
```

Dùng `CountDownLatch` cho worker báo "started" và một latch "release", không dùng `Thread.sleep` để đoán task đã chạy. Assert semaphore/queue counters cả khi loader ném exception. Test nguồn timeout/cancel phải chứng minh không leak permits, futures hay connections.

### 23.5. Test rate budget theo thời gian giả

Với token bucket tự triển khai:

- Inject `Clock`/monotonic ticker thay vì gọi `System.currentTimeMillis()` rải rác.
- Cấp 10 tokens, bắn 100 requests đồng thời, xác minh burst không vượt 10.
- Tiến 1 giây giả, xác minh refill đúng `rate` và không double-count.
- Test clock jumps/overflow/timer race theo implementation.

Nếu limiter dùng SDK phân tán, cần integration test với Redis/network partitions; **unit test fake clock không chứng minh global QPS bound**.

## 24. Fault injection: mô phỏng recovery như production

### 24.1. Ma trận lỗi

| Tình huống | Tạo lỗi có kiểm soát | Kỳ vọng |
| --- | --- | --- |
| Redis restart giữ AOF/RDB | Restart test Redis | Xác minh key TTL/schema trước reuse |
| Redis cold keyspace | Start instance test trống | Không tạo source miss storm |
| Redis unavailable 30 giây | Network fault injection | Warm pause; request fallback theo data class |
| Redis reconnect flapping | Bật/tắt kết nối nhiều lần | Hysteresis; không oscillate warm budget |
| Failover sang replica lag | Test topology/replication delay | Không phục vụ version cũ trái SLA |
| Serializer version thay đổi | Viết key v2, chạy code v3 | Namespace version/bypass, không retry decode vô hạn |
| Caffeine 12 JVM cold đồng thời | Restart nhiều test instances | Rate/concurrency tổng không vượt budget |
| 100 hot requests cùng key | Barrier synchronized start | Per-key coalescing trong đúng scope |
| 1.000 distinct cold keys | Concurrent requests | Global bulkhead và rejection hoạt động |
| DB latency tăng 5 lần | Inject delay nguồn | Warm budget hạ, không pool/queue explosion |
| DB pool exhausted | Limit test pool | Timeout deadline, fallback/shed có kiểm soát |
| Error spikes | Source trả 5xx | Circuit breaker; warm pause |
| Retry client không backoff | Inject transient errors | Detect amplification; không bật nested retries |
| Writer cập nhật giữa warm read/put | Chèn latch | Version guard từ chối stale fill |
| Eviction mất version floor | Xóa cache state | Không dựa vào local floor như authority |
| Invalidation bus mất events | Disconnect subscriber | Revision reconciliation trước dùng old keys |
| Source metadata không tương thích | Payload/schema corruption | Không dùng payload sai |
| Warm job crash giữa batch | Kill synthetic worker | Retry idempotent, không mất budget/quyền dữ liệu |
| Warm batch quá lớn | Nạp payload test lớn | Giới hạn bytes, Redis p99 và heap |
| Negative cache sau timeout | DB báo lỗi, không phải 404 | Không cache NOT_FOUND sai |
| Kill switch khi task đang chạy | Chuyển state DEGRADED | Không submit mới; in-flight bounded + deadline |
| Rollback app version | Restore compatible serializer | Không nạp bừa key schema mới/cũ |
| Tenant/resource bị thu hồi | Revoke test document | Không warm stale permission ALLOW |

### 24.2. Phân biệt test nhất quán và test tải

Một load test đạt `p99 < 200ms` không chứng minh cache không trả dữ liệu cũ. Test cần assert:

- Payload/sourceVersion tương ứng source contract.
- Invalidations không bị stale loader ghi đè.
- Negative cache không được tạo từ lỗi.
- Quyền truy cập không bị cấp từ ALLOW cũ.
- Khi rollback/failover, schema và namespace được xử lý đúng.

Ngược lại, test correctness với 10 keys không chứng minh source chịu được 5.000 misses/s. **Cả hai lớp test đều bắt buộc trong recovery plan.**

### 24.3. Không fault inject trên production tùy tiện

Tạo Redis failover, xóa keyspace hoặc làm chậm DB thật có thể gây ảnh hưởng và mất dữ liệu. Dùng Docker/Testcontainers, staging hoặc synthetic canary có phạm vi được kiểm soát; có rollback và bảo đảm không dùng dữ liệu khách hàng thật khi không cần.

### 24.4. Test cold start cùng rollout

Một test end-to-end nên điều khiển:

1. Warm baseline bằng traffic đại diện.
2. Ghi hit rates, source QPS và cache sizes.
3. Khởi động nhiều instance mới với L1 trống.
4. Giới hạn số pods warming đồng thời.
5. Bật Redis L2 healthy hoặc thử Redis L2 cold trong thí nghiệm riêng.
6. Ghi source QPS/DB pool wait trong lúc khởi động và 5 phút sau đó.
7. Kiểm tra lần hết TTL đầu tiên sau warm có gây synchronized miss storm không.

**Đừng chỉ đo 30 giây đầu**: TTL mặc định 300s có thể gây hồi phát stampede ở phút thứ năm.

## 25. Thứ tự ưu tiên khi cache data có giá trị khác nhau

### 25.1. Tính đúng đắn trước hit rate

| Data class | Recovery strategy ưu tiên | Không nên làm |
| --- | --- | --- |
| Public reference catalog | Warm hot set từ source version đúng | Full scan DB ngay |
| Personal profile | User-scoped key, privacy directives | Chia key giữa users |
| Search/query results | Warm common normalized queries | Cache mọi unique query |
| Order summary | Versioned DTO, invalidate after commit | Phục vụ giá cũ như kết quả mới |
| Inventory/stock | Authoritative check cho commit | Dùng Redis stale làm quyết định trừ kho |
| Access decisions | Verified policy revision/deny-safe | Rewarm ALLOW từ snapshot trước revoke |
| Negative not-found | Short TTL, confirmed source absence | Cache timeout thành 404 |

### 25.2. Cơ chế recovery cho permissions

Giả sử Redis ACL cache bị mất; một chiến lược hấp tấp đọc một bản `ALLOW` snapshot 10 phút trước để đưa lại vào Redis. Admin có thể đã revoke trong khoảng đó. **Không prewarm ALLOW dựa trên snapshot stale.** Nếu decision cache được dùng, key phải gắn policy/membership/resource revision đáng tin và mọi request cần enforcement phù hợp.

### 25.3. Data cache khi source unavailable

Khi DB outage và Redis còn product view, có thể phục vụ dữ liệu stale theo hard age contract cho nhóm phù hợp. Nhưng nếu Redis cũng mất, không thể “khôi phục bằng cách warm” từ một nguồn không truy cập được. Recovery controller phải chờ source hoặc dùng trusted snapshot với staleness rõ; **không phát minh value từ lỗi**.

## 26. Runbook vận hành: 12 bước sau Redis outage

**Bước 1 — Khoanh vùng sự cố.** Xác định Redis standalone/Sentinel/Cluster, network partitions, lost keys, replica promotion và các services bị ảnh hưởng. Không đánh đồng cache outage với DB outage.

**Bước 2 — Đặt nguồn bảo vệ.** Xác nhận DB/API capacity, connection pool, source p99 và current traffic. Bật source concurrency/rate limiter, deadline và retry bounds.

**Bước 3 — Tắt background warming đang chạy.** Kích hoạt kill switch; kiểm tra pending tasks và in-flight operations giảm về mức có thể kiểm soát.

**Bước 4 — Phân loại dữ liệu.** Dữ liệu nào stale được, dữ liệu nào phải authoritative (ACL, payment, inventory)? Xác định TTL/hard age và policy error responses.

**Bước 5 — Xác minh Redis.** Kiểm tra command read/write, TTL, schema, memory, evictions, primary/replica routing và lag. Không chỉ nhìn PING.

**Bước 6 — Xác minh invalidation.** Kiểm tra outbox/events bị chậm, gap revisions và các L1 có thể giữ keys cũ. Reconcile trước khi tin những keys security-critical.

**Bước 7 — Chọn working set nhỏ.** Bắt đầu P0/P1 từ hot telemetry/source keys đáng tin; loại bỏ deleted/revoked/one-hit entries.

**Bước 8 — Đặt warm budget.** Tính origin headroom **sau** foreground load và reserve; quy đổi thành global QPS, concurrency và max queue, không chỉ per-pod.

**Bước 9 — Bật canary warming.** Khởi động một vài workers với tốc độ thấp, có TTL jitter, versioned fills và metric outcome.

**Bước 10 — Tăng theo SLO gates.** Quan sát DB pool wait, API p95/p99, Redis p99, source errors, stale mismatch và warm usefulness; giảm ngay khi bất thường.

**Bước 11 — Dừng warm đúng lúc.** Khi hot working set đã đạt lợi ích hợp lý hoặc warm còn lại không đáng cost, kết thúc job; không cần đuổi theo mọi cold key.

**Bước 12 — Kiểm tra sau sự cố.** Theo dõi ít nhất một chu kỳ TTL quan trọng và một chu kỳ rollout/canary, kiểm chứng không có delayed stampede; cập nhật runbook, budgets và rollback trigger.

### 26.1. Rollback

Nếu một bước tăng warm budget gây source saturation:

```text
WARMING -> DEGRADED
warm enabled = false
stop new submissions
drain/cancel bounded in-flight tasks
keep source bulkhead for foreground
retain only validated cache entries
route errors/stale according to data contract
```

**Rollback warm budget không phải rollback database writes.** Cache fill phải idempotent/version-aware để dừng và chạy lại an toàn. Nếu schema migration có thể phải rollback, giữ plan cho namespace v2/v3 thay vì xóa mọi key.

## 27. Bài toán định lượng đầy đủ: hồi phục Redis trên 12 JVM

Một service giả định:

```text
Replicas:                         12 Spring Boot JVMs
Ingress total:                    4.800 req/s
Effective cache hit normally:    95%
Origin read capacity tested:      900 reads/s
Direct/no-cache DB traffic:      120 reads/s
Reserved DB headroom:            180 reads/s
Source average latency healthy:  40 ms
Source average latency degraded: 150 ms
Redis L2 after restart:          5% useful keys remain
Caffeine L1:                     cold on 8 newly deployed JVMs
```

### 27.1. Tải hiện tại nếu mất gần hết hiệu quả cache

Trước sự cố:

```text
4.800 × (1 - 0,95) = 240 miss requests/s
240 + 120 direct = 360 source requests/s
```

Sau sự cố, nếu effective hit rate chỉ còn 10%:

```text
4.800 × (1 - 0,10) = 4.320 miss requests/s
4.320 + 120 direct = 4.440 potential source requests/s
```

Con số `4.440` vượt năng lực `900` rất xa. **Không thể bật warm-up 200 reads/s ngay** khi foreground misses chưa được giới hạn. Giới hạn ingress/miss work, ưu tiên phục vụ các key hợp lệ còn trong cache, và xem xét controlled `503`/throttle để bảo vệ nguồn trước.

### 27.2. Ngân sách warm khi đã ổn định nguồn

Giả sử admission control và một số cache hits giúp giữ foreground reads thực còn `350/s`, direct `120/s`, reserve `180/s`:

```text
Source capacity:      900
Foreground origin:   -350
Direct origin:       -120
Reserve:             -180
-------------------------
Warm max preliminary: 250 reads/s
```

Đây là một **maximum sơ bộ**, không phải tự động chạy 250. Có thể khởi đầu `20/s`, sau tăng `60/s → 120/s → 200/s` khi các chỉ số ổn định.

### 27.3. Phân theo pod

Với 12 JVM, nếu warm controller cho phép `120/s` toàn cụm và chia đều:

```text
120 / 12 = 10 warm source reads/s per instance
```

Nhưng autoscale từ 12 lên 20 JVM **không được giữ 10/s trên mỗi JVM** nếu tổng budget vẫn 120; phải phân phối lại khoảng 6/s mỗi JVM hoặc dùng global quota. Ngoài ra warmers không nhất thiết phải chạy trên cả 12 pods; có thể chỉ dùng 2-3 workers tập trung để tránh duplicate loads.

### 27.4. Concurrency tính từ latency

Ở `120 warm reads/s`, latency trung bình `0,04s`:

\[
L_{\text{warm}} \approx 120 \times 0{,}04 = 4{,}8
\]

Khi nguồn chậm lên `0,15s`:

\[
L_{\text{warm}} \approx 120 \times 0{,}15 = 18
\]

Đây là số in-flight trung bình **nếu throughput 120/s vẫn duy trì ổn định**, không phải giới hạn tối đa. Nếu warm pool chỉ có 8 concurrent loads, throughput sẽ không đạt 120/s khi source latency tăng: **đây là hành vi bảo vệ nguồn, không phải lỗi warm scheduler**.

### 27.5. Thời lượng warm hot set

Giả sử 18.000 hot keys còn thiếu và mỗi key đòi một origin read; warm budget hữu hiệu trung bình `150 calls/s`:

```text
18.000 / 150 = 120 seconds
```

Đây là **lower-bound lý tưởng** không gồm failures, duplicates, rate-budget thay đổi, source fan-out, serialization, retry và preemption bởi foreground traffic. Đừng hứa warm chính xác 120 giây. Nếu actual hot keys tự được phục vụ theo on-demand trong lúc recovery, số unique keys còn cần prewarm có thể giảm.

### 27.6. TTL jitter cho batch

Nếu cả 18.000 keys được fill trong khoảng thời gian ngắn với TTL 300s không jitter, nguồn có thể thấy synchronized misses sau khoảng 5 phút. Với hard TTL 300s, dùng effective TTL phân bố **240..300s** nếu freshness cho phép, tránh cộng thêm hơn hard max.

### 27.7. Điều kiện tuyên bố phục hồi

Giả sử sau 10 phút:

```text
API p99         < SLA
Source reads/s  <= sustainable budget
Redis error     thấp, ổn định
Warm tasks      không còn backlog tăng
Evicted keys    không tăng bất thường
Version mismatches = 0 vượt contract
Hit rate        về ngưỡng hữu ích cho workload
```

Cần đo kết quả qua một **cửa sổ đủ dài bao gồm TTL rotation**, không coi những con số trong ví dụ là một tiêu chuẩn SLO bất biến cho mọi ứng dụng.

## 28. Redis version guard bằng Lua: hiểu giới hạn của atomicity

Ví dụ nếu mỗi key hash lưu `version` và `payload` trên **cùng Redis key**, một Lua script có thể từ chối writer mang version thấp hơn:

```lua
-- KEYS[1] = cache data hash key
-- ARGV[1] = version số nguyên mới
-- ARGV[2] = serialized payload
-- ARGV[3] = TTL milliseconds, phải > 0
local incoming = tonumber(ARGV[1])
local current = redis.call('HGET', KEYS[1], 'version')

if current ~= false and tonumber(current) > incoming then
    return 0  -- reject stale write
end

redis.call('HSET', KEYS[1],
    'version', ARGV[1],
    'payload', ARGV[2])
redis.call('PEXPIRE', KEYS[1], ARGV[3])
return 1  -- accepted
```

**Phạm vi minh họa:** Script giả định version là integer có ordering, serialized value tương ứng cùng source entity/representation, Redis cho phép Lua và không có ứng dụng khác ghi key bỏ qua script.

**Giới hạn cần kiểm thử trước production:** Lua `tonumber` sử dụng kiểu số có thể mất độ chính xác với integer version rất lớn (chẳng hạn vượt ngưỡng biểu diễn chính xác của double). Dùng kiểu encoding/comparison hoặc source generation phù hợp nếu version có thể vượt ngưỡng đó. Script cũng chấp nhận ghi **cùng version** và reset TTL, vì vậy nó không tự enforce một hard freshness deadline tính từ source update; cần kiểm tra `sourceUpdatedAt`/hard age ở bên ngoài hoặc mở rộng điều kiện atomic nếu đó là yêu cầu nghiệp vụ. `PEXPIRE` chỉ an toàn khi TTL milliseconds đã được validate dương, không có phép suy diễn rằng script giải quyết mọi invalidation race.

### 28.1. Vì sao Lua tốt hơn GET rồi SET?

```text
Client A: GET currentVersion=7
Client B: SET version=9
Client A: SET version=8  (ghi đè v9)
```

Nếu check và write cùng atomic Redis script, writer v8 sau writer v9 sẽ bị từ chối.

### 28.2. Script chưa giải quyết key đã bị xóa

Khi key bị `EXPIRE`/evict, metadata version cũng mất. Một snapshot v7 đến sau khi DB đã commit v9 có thể được chấp nhận nếu Redis không còn biết v9.

Để có guarantee mạnh hơn, phải:

- Đọc authoritative sourceVersion hiện hành trước/đúng lúc fill.
- Hoặc duy trì **revision floor** với durability/TTL/phân quyền phù hợp, không bị xóa đồng thời với data entry.
- Hoặc dùng namespace generation do nguồn điều phối và invalidate/rekey theo generation.

Không mô tả script trên là giải pháp tổng quát bảo đảm dữ liệu mới nhất toàn hệ thống.

### 28.3. Redis Cluster và atomic multi-key

Một script atomic trên một Redis node/key không trở thành transaction toàn cluster. Nếu version floor nằm ở key khác hash slot, Redis Cluster có thể không cho thao tác atomic nhiều keys cùng script. Thiết kế key hash tags/slot và consistency policy phù hợp, hoặc di chuyển boundary kiểm tra về nguồn có thẩm quyền.

### 28.4. Ghi Redis thành công không đồng nghĩa source cập nhật

Cache fill là một **copy**. Không dùng Redis script để kết luận DB commit thành công. Với mutation nghiệp vụ, write source transaction và invalidation/version publication phải có cơ chế riêng.

## 29. Checklist trước khi bật warm-up production

- [ ] **Nguồn:** Biết sustainable reads/s, p95/p99 và source headroom khi không cache?
- [ ] **Phân loại sự cố:** Xác minh Redis keyspace còn/mất, failover hay schema mismatch?
- [ ] **Chính sách dữ liệu:** Định nghĩa stale được phép với từng resource/action?
- [ ] **Version:** Có sourceVersion/namespace generation và chống stale fill race?
- [ ] **Traffic thật:** Foreground misses dùng cùng source budget hoặc gate bắt buộc?
- [ ] **Warm cap:** Có giới hạn QPS *và* concurrent loads, không chỉ thread count?
- [ ] **Global:** Autoscale/replica count không làm budget nhân lên ngoài dự kiến?
- [ ] **Queue:** Executor bounded, reject có metric và retry có backoff?
- [ ] **Keys:** Chỉ hot set đủ tin cậy, không full scan và không warm secrets bừa bãi?
- [ ] **TTL:** Có jitter nếu cần, nhưng không vượt hard freshness upper bound?
- [ ] **Invalidation:** Có event reconciliation/outbox/version trước khi dùng keys cũ?
- [ ] **Caffeine:** Mỗi JVM có ngân sách size/weight/TTL và warm traffic riêng?
- [ ] **Redis:** Test kết nối, TTL, command p99, memory, replica lag, serializer?
- [ ] **Circuit:** Warmers pause khi source breaker mở/half-open theo policy?
- [ ] **Retry:** Không lặp ở nhiều tầng khiến attempts nhân nhau?
- [ ] **Readiness:** Không buộc mọi pod phải cache đầy để ready; tránh restart loop?
- [ ] **Kill switch:** Có thể dừng submissions mới và cancel/drain tasks trong deadline?
- [ ] **SLO gates:** API p99, origin QPS, queue wait, error/timeout và correctness?
- [ ] **Metrics:** Warm attempts, verified fills, useful hits, stale rejects được phân biệt?
- [ ] **Tests:** Có cold rollout, empty Redis, DB slowdown, cache key mismatch và races?
- [ ] **Rollback:** Có state transition, canary và namespace fallback rõ ràng?

Một checklist có nhiều ô tick không thay việc **thử tải thật và kiểm tra dữ liệu đúng**. Cấu hình capacity/TTL phải được đo bằng hệ đại diện, không sao chép những con số minh họa trong bài.

## 30. Những sai lầm thường gặp

**Sai lầm 1: “Redis trả PING nghĩa toàn hệ thống đã hồi phục.”** Command PING không chứng minh keyspace, schema, TTL, source correctness và API p99 đều đúng.

**Sai lầm 2: “Cache trống thì cứ warm tất cả keys.”** Full scan có thể làm DB quá tải và nạp hàng triệu keys không bao giờ được dùng.

**Sai lầm 3: “Warm job không cần rate limit vì chạy background.”** Background tasks vẫn tiêu DB/Redis connections, CPU, bandwidth và JVM heap.

**Sai lầm 4: “Mỗi pod được 100 QPS nên cả cluster cũng chỉ 100 QPS.”** Với 12 pods tổng có thể tới 1.200 QPS nếu không chia quota toàn cluster.

**Sai lầm 5: “Semaphore 8 là đủ bảo vệ source QPS.”** Concurrency và calls/s khác nhau; operation nhanh có thể tạo rate rất cao.

**Sai lầm 6: “Rate limit 100/s chắc chỉ có 1 request đồng thời.”** Burst và latency có thể tạo nhiều in-flight operations; cần bulkhead.

**Sai lầm 7: “Executor có 4 threads nên memory không bao giờ tăng.”** Queue/futures/payload có thể tăng nếu không bounded.

**Sai lầm 8: “`CallerRunsPolicy` luôn giúp hồi phục.”** Nó có thể đẩy blocking warm task vào request thread, làm p99 xấu.

**Sai lầm 9: “Single-flight một key giải quyết mọi stampede.”** 10.000 distinct keys vẫn có thể tạo 10.000 source reads.

**Sai lầm 10: “`@Cacheable(sync=true)` phối hợp cả 12 JVMs.”** Không mặc định; phạm vi phụ thuộc cache provider và cache instance.

**Sai lầm 11: “Đặt TTL 300s đồng loạt sau prewarm không sao.”** Nhiều keys có thể hết hạn cùng lúc và tạo wave thứ hai.

**Sai lầm 12: “Tăng jitter trên hard TTL làm dữ liệu đúng hơn.”** Nếu hard age tối đa 300s, TTL 330s vi phạm freshness contract.

**Sai lầm 13: “`expireAfterAccess` là hard expiry.”** Hit liên tục có thể kéo dài tuổi entry nếu không có giới hạn khác.

**Sai lầm 14: “Redis SET thành công nghĩa dữ liệu mới nhất.”** Cache có thể nhận stale fill từ loader bắt đầu trước DB commit.

**Sai lầm 15: “Evict key đủ ngăn loader v7 ghi lại sau v8.”** In-flight loader có thể put stale sau invalidation.

**Sai lầm 16: “So version với value đang có trong Redis là đủ mọi tình huống.”** Khi key bị evict hoặc Redis mất dữ liệu, version floor có thể biến mất.

**Sai lầm 17: “Ghi thêm version vào JSON là tự có atomic CAS.”** Các writers phải dùng atomic compare/write và nguồn version đáng tin.

**Sai lầm 18: “Đọc replica Redis luôn có cùng freshness như primary.”** Replication lag/failover có thể khiến version và invalidations chưa cập nhật.

**Sai lầm 19: “Redis SCAN tìm được mọi key cần warm sau keyspace loss.”** SCAN không là backup/authoritative hot list và không tìm lại keys đã mất.

**Sai lầm 20: “`FLUSHALL` là bước an toàn sau sự cố.”** Có thể xóa dữ liệu cache hợp lệ của nhiều services và tạo miss storm.

**Sai lầm 21: “Warm từ snapshot cũ rồi reset TTL là đã refresh data.”** Tuổi dữ liệu bắt đầu từ source version/update, không phải thời điểm copy cache.

**Sai lầm 22: “Đổi serializer và tiếp tục dùng chung namespace chẳng sao.”** Decode errors liên tục có thể tạo fallback storm và stale data.

**Sai lầm 23: “Redis timeout là NOT_FOUND nên negative cache 5 phút.”** Network/source error không phải sự xác nhận dữ liệu vắng mặt.

**Sai lầm 24: “Retry ở client, gateway và loader đều an toàn nếu mỗi tầng chỉ retry ba lần.”** Nested retries có thể nhân attempts và làm source sập thêm.

**Sai lầm 25: “Tắt readiness khi Caffeine chưa đầy sẽ tăng availability.”** Có thể tạo rollout deadlock, mất pods đang phục vụ và làm source cold lâu hơn.

**Sai lầm 26: “Redis lỗi nên liveness phải fail và restart mọi pods.”** Restart có thể xóa L1 còn hữu ích và tạo thêm cold misses.

**Sai lầm 27: “Cứ dùng stale mọi dữ liệu trong outage.”** Quyền truy cập, inventory/price commit và giao dịch cần policy mạnh, không cho stale mặc định.

**Sai lầm 28: “Warm finished 100% nghĩa API đã hồi phục.”** Cần kiểm tra hit usefulness, DB pool wait, error, p99 và consistency.

**Sai lầm 29: “Tăng warm budget sau mỗi phút không cần nhìn source.”** Một ramp cố định có thể phá SLO khi traffic hoặc source capacity thay đổi.

**Sai lầm 30: “Bật lại warm đủ nhanh sau circuit half-open giúp nguồn khỏe hơn.”** Nó có thể chiếm probe slots và tạo thác retry, nên ưu tiên source stabilization.

**Sai lầm 31: “Chỉ đo 30 giây sau restart là đủ.”** TTL 5 phút có thể tạo wave thứ hai sau khi benchmark đã kết thúc.

**Sai lầm 32: “Hồi phục cache body cũng hồi phục quyền truy cập.”** Data cache và authorization gate là hai thành phần khác nhau; cached body hit không cho phép bypass security.

## 31. Câu hỏi tự kiểm tra

**Câu 1.** Khi Redis trả `PING` thành công, vì sao chưa thể coi cache đã phục hồi?

*Đáp án gợi ý:* Còn phải kiểm tra read/write thật, TTL, keyspace, serializer, replica lag, schema/source version và API/source SLO.

**Câu 2.** Service nhận 5.000 RPS, hit 95%. Nếu mỗi miss cần một source read, miss load ước tính là bao nhiêu?

*Đáp án gợi ý:* Khoảng 250 read requests/s, trước batching/retry/refresh.

**Câu 3.** Nếu hit rate giảm về 0%, điều gì xảy ra với 5.000 RPS của câu 2?

*Đáp án gợi ý:* Potential source misses lên gần 5.000/s; không thể chỉ tăng pool để DB chịu được.

**Câu 4.** Origin capacity 800/s, direct 100/s, live misses 300/s, reserve 150/s. Warm budget sơ bộ còn bao nhiêu?

*Đáp án gợi ý:* 250 source reads/s; chỉ là ceiling sơ bộ, phải theo dõi SLO khi ramp.

**Câu 5.** Vì sao warm budget `50/s` trên mỗi pod không phải budget `50/s` trên toàn deployment?

*Đáp án gợi ý:* N pods độc lập tạo tổng tới N×50/s; phải chia/global enforce.

**Câu 6.** Token bucket và semaphore khác nhau ở điểm gì?

*Đáp án gợi ý:* Token bucket giới hạn calls/s/burst; semaphore giới hạn số loads đồng thời.

**Câu 7.** Tại sao còn cần bounded queue dù executor đã giới hạn thread?

*Đáp án gợi ý:* Pending tasks/futures có thể giữ nhiều heap và làm queue latency tăng vô hạn.

**Câu 8.** Single-flight cho hot key P42 giải quyết điều gì, không giải quyết điều gì?

*Đáp án gợi ý:* Gộp duplicate loads cùng key trong phạm vi provider; không chặn nhiều distinct keys hay phối hợp mặc định nhiều JVM.

**Câu 9.** Vì sao `refreshAfterWrite` không tương đương hard freshness deadline?

*Đáp án gợi ý:* Refresh có thể bị chậm/lỗi, old entry có thể vẫn được phục vụ; cần hard expiration/age policy riêng.

**Câu 10.** Nếu hard TTL là 300s, jitter nào an toàn hơn: 270–330s hay 255–300s?

*Đáp án gợi ý:* 255–300s vì không vượt hard upper bound.

**Câu 11.** Tại sao warm 100.000 keys với TTL đúng 5 phút cùng lúc nguy hiểm?

*Đáp án gợi ý:* Các entries có thể hết hạn cùng lúc sau 5 phút, tạo synchronized cache miss storm.

**Câu 12.** Trong Redis failover, điều gì khiến cache key còn tồn tại nhưng không nên được tin ngay?

*Đáp án gợi ý:* Replication lag, write/invalidation loss, serializer/schema mismatch, source version cũ.

**Câu 13.** Một loader đọc v7, writer commit v8 và evict, rồi loader put v7. Đây là race gì?

*Đáp án gợi ý:* Stale fill/resurrection; cần versioned key/conditional put/authoritative floor.

**Câu 14.** Lua so version current trước PUT đủ chống stale sau `FLUSH`/eviction không?

*Đáp án gợi ý:* Không; floor có thể mất, cần source revision/generation bền hơn.

**Câu 15.** Khi nào có thể phục vụ stale để giữ availability?

*Đáp án gợi ý:* Chỉ với data class/hard age/security policy cho phép, có telemetry; không dùng mặc định cho permissions/payment/inventory commit.

**Câu 16.** Vì sao DB timeout không được coi là `NOT_FOUND` để negative-cache?

*Đáp án gợi ý:* Lỗi tạm thời không phải kết quả xác nhận không tồn tại; nếu cache sẽ giữ false absence sau phục hồi.

**Câu 17.** Liveness và readiness khác nhau thế nào khi Caffeine L1 đang trống?

*Đáp án gợi ý:* Process vẫn sống; readiness phụ thuộc có phục vụ đúng theo policy/capacity, không mặc định chờ 100% warm.

**Câu 18.** Vì sao không chạy warm tất cả keys trong `@PostConstruct`?

*Đáp án gợi ý:* Chặn startup, không có quota/kill switch, rollout nhiều pods cùng gây source storm.

**Câu 19.** Nếu Redis còn data hợp lệ, nên làm gì trước khi `FLUSHALL`?

*Đáp án gợi ý:* Xác minh namespace/version/TTL, scoped migration, source capacity và chỉ xóa vùng thật sự sai nếu cần.

**Câu 20.** `SCAN` Redis có phải authoritative list để tái tạo keyspace đã mất không?

*Đáp án gợi ý:* Không; không tìm được keys đã mất và không là snapshot của nguồn/hot working set.

**Câu 21.** Vì sao một snapshot v7 import lúc 12:00 không tự trở thành dữ liệu mới được sửa lúc 12:00?

*Đáp án gợi ý:* Copy time khác source update time; TTL/hard age phải dựa vào freshness contract.

**Câu 22.** Khi circuit breaker DB đang HALF_OPEN, warmers nên làm gì?

*Đáp án gợi ý:* Thường pause hoặc giới hạn rất nhỏ, không chiếm probe slots nguồn; tôn trọng source gate.

**Câu 23.** Warm success 10.000 entries nhưng chỉ 300 được đọc lại. Kết luận gì?

*Đáp án gợi ý:* Warm có thể kém hiệu quả/working set chọn sai; so cost với future source reads saved.

**Câu 24.** Khi warm QPS được chia 120/s cho 12 pods, autoscale lên 20 pods cần điều chỉnh gì?

*Đáp án gợi ý:* Giảm quota per pod hoặc enforce global 120/s, không nhân thành 200/s.

**Câu 25.** Nếu source average load latency tăng từ 40ms lên 150ms tại 120/s, in-flight trung bình thay đổi thế nào?

*Đáp án gợi ý:* Từ khoảng 4,8 lên 18 theo Little's Law, nếu throughput vẫn duy trì.

**Câu 26.** Thế nào là warm `verified fill` so với warm attempt?

*Đáp án gợi ý:* Attempt là đã thử, verified fill là đã đọc dữ liệu hợp lệ và ghi qua version/freshness guard; không đồng nghĩa key được dùng sau này.

**Câu 27.** Một API hit 99% cache nhưng p99 vẫn xấu. Nên xem gì?

*Đáp án gợi ý:* DB misses tail, Redis p99, pool wait, GC, retries, queue/circuit states và stale errors.

**Câu 28.** Khi warm-up làm origin pool wait p99 tăng vượt ngưỡng, chuyển trạng thái thế nào?

*Đáp án gợi ý:* Giảm hoặc dừng warm, quay WARMING→DEGRADED, giữ source bulkhead và quan sát phục hồi.

**Câu 29.** Tại sao không cho phép stale ALLOW authorization decision sau revoke chỉ để tránh 503?

*Đáp án gợi ý:* Đó là cấp quyền trái policy, lỗi bảo mật; cần authoritative revision/fail-closed theo hợp đồng.

**Câu 30.** Vì sao một warm-up playbook cần thử cả lỗi Redis trống lẫn Redis còn key v7 cũ?

*Đáp án gợi ý:* Cache cold gây source overload; cache stale gây correctness violation; hai thất bại cần biện pháp khác.

## Ghi nhớ

**Khôi phục cache là một quy trình điều khiển tải và kiểm chứng dữ liệu, không phải một lệnh preload toàn bộ keyspace.** Sau sự cố, số miss có thể tăng từ vài trăm lên hàng nghìn request mỗi giây; nếu đồng thời warm tất cả keys, retry và refresh, nguồn dữ liệu có thể sập thêm lần nữa. Khôi phục theo các bước **DEGRADED → PROBING → WARMING → NORMAL**, với điều kiện chuyển trạng thái dựa trên **API p95/p99, source QPS/connection wait, Redis health, warm queue và correctness**, không chỉ `PING` hoặc phần trăm warm hoàn thành.

**Tách ngân sách background warm khỏi foreground traffic.** Hạn chế đồng thời **calls/s, in-flight loaders, queue, deadlines và retry**, tính tổng số replicas và giữ headroom cho nguồn. Chọn một **hot working set** từ telemetry đáng tin, warm theo ưu tiên, tăng tải từng bậc có kill switch, TTL jitter đúng hard freshness bound và single-flight/bulkhead chống cache stampede. Không mặc định quét toàn DB, chạy warm blocking trong `@PostConstruct`, `FLUSHALL` Redis hoặc restart mọi pods.

**Nhanh mà trả dữ liệu cũ là khôi phục thất bại.** Redis key còn tồn tại không chứng minh source version còn đúng; warm từ snapshot cũ không tự làm mới dữ liệu. Dùng **sourceVersion/generation, atomic conditional fill và invalidation reconciliation**, nhận diện stale-loader race và version-floor loss sau eviction. Với quyền truy cập, tồn kho/giao dịch và dữ liệu nhạy cảm, cần authoritative checks/fail-closed theo hợp đồng; chỉ phục vụ stale trong **hard age và data class cho phép**.

Trong **DATA_CACHING**, Caffeine, Redis và Spring Cache là công cụ giảm độ trễ/tải nguồn **khi các ngân sách và điều kiện đúng đắn được kiểm soát**. Thực hành recovery qua fault injection, cold rollout, source slowdown, Redis failover, TTL-wave và concurrent invalidation; đo **verified fills, usefulness, source calls, p99, evictions, stale rejects và khả năng dừng/rollback**. Chỉ công bố phục hồi khi người dùng nhận dịch vụ **ổn định, đúng dữ liệu và bền qua chu kỳ TTL tiếp theo**.
