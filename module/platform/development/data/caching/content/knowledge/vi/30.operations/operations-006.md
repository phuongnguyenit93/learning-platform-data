# Làm nóng có kiểm soát trước khi tăng lưu lượng

> **Module:** DATA_CACHING · **Chương:** Vận hành
>
> Một cache có hit ratio 98% ở trạng thái ổn định có thể trở thành điểm yếu khi triển khai phiên bản mới, thêm pod, chuyển vùng, Redis failover hoặc xóa namespace. Lúc cache **chưa có các khóa thường dùng**, mỗi request sẽ trở thành một lượt đọc nguồn và có thể tạo *cache stampede*: HikariCP/JDBC pool đầy, database tăng p99, Redis nhận hàng loạt SET, CPU/GC tăng, client retry khiến sự cố lan rộng. **Làm nóng có kiểm soát** (*controlled cache warmup / prewarming*) là quá trình nạp **đúng tập dữ liệu hữu ích** với **giới hạn tổng tải** và **độ mới được xác minh**, sau đó mới **nâng lưu lượng từng nấc**. Mục tiêu không phải đạt hit rate 100% mà là tăng availability và giảm độ trễ mà không vượt ngân sách nguồn, bộ nhớ hoặc freshness contract.
>
> Bài sử dụng Caffeine (cache nội bộ JVM), Redis (cache phân tán), Spring Cache và Java để phân tích từng tình huống. Các thời gian, dung lượng và tỷ lệ lưu lượng chỉ là số minh họa: production phải đo capacity, SLO, tenant scope và failure behavior trước khi áp dụng.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **warmup chủ động**, **lazy cache-aside**, **refresh**, **preload**, **restore** và **tăng lưu lượng**; nêu khi nào mỗi cách phù hợp.
2. Ước tính tải lên database/Redis khi hàng chục pods có L1 Caffeine rỗng, khi Redis L2 cold, và khi một namespace vừa bị invalidated.
3. Lựa chọn **hot keys/projections** để làm nóng từ dữ liệu đo được, thay vì scan toàn dataset, lấy keys thô từ user input hoặc tạo dữ liệu không ai đọc.
4. Lập source budget về QPS, concurrency, query cost, deadlines, retry và connection headroom; phối hợp foreground traffic với warmup jobs.
5. Thiết kế các đợt *staged rollout*: khởi động pod → readiness cơ bản → warmup trong ngân sách → canary nhỏ → kiểm tra SLO → nâng traffic theo nấc.
6. Phân biệt warm Redis L2 **một lần có điều phối** và warm Caffeine L1 **theo từng pod**; không cho mỗi pod khởi động cùng lúc quét dữ liệu và nhân tải nguồn.
7. Kiểm tra tenant, locale, auth visibility, schema version, source revision/epoch, TTL và source provenance của entries được nạp.
8. Xây một warmup runner Java có bounded work queue, rate/concurrency limiter, per-key coalescing, retry có giới hạn, cancellation và số liệu outcome.
9. Biết khi nào **không nên** làm nóng: dữ liệu một lần, nhạy cảm, biến thể quá nhiều, source đang yếu, replica stale, cache không có headroom.
10. Kiểm thử cold-start, Redis failover, HPA scale-out, rollback, namespace switch, deadline, eviction churn và stale fills; xây runbook cho nhân sự trực vận hành.

**Câu hỏi trung tâm:** Nếu hệ thống có 40 pod mới, Redis vừa mất 80% keyspace và traffic dự kiến tăng 10 lần, ta nạp những gì, nhanh đến đâu, bằng quyền nào, và dựa vào tín hiệu nào để quyết định **được phép tăng lưu lượng**?

## 2. Làm nóng cache là gì — và không phải là gì?

### 2.1. Phân biệt các chiến lược

| Chiến lược | Thời điểm | Cách hoạt động | Rủi ro chính |
| --- | --- | --- | --- |
| **Lazy cache-aside** | Request đầu tiên | MISS → source read → PUT | Cold miss storm khi nhiều requests đến cùng lúc |
| **Controlled prewarming** | Trước/tại giai đoạn nâng traffic | Chọn hot keys; nạp trong quota; validate; dừng tại ngưỡng | Gây tải nguồn nếu prewarm quá rộng hoặc trùng lặp |
| **Refresh** | Sau entry tồn tại gần soft TTL | Reload/refresh có điều phối | Queue, source p99 và stale completion race |
| **Prefetch theo hành vi** | Trước request dự đoán được | Nạp các keys liên quan từ session/UI | Nhiều key không được dùng, lộ phạm vi dữ liệu |
| **Cache restore/snapshot** | Sau restart/failover | Đưa lại dữ liệu đã lưu từ một bản snapshot | Dữ liệu/schema/TTL cũ; ảnh hưởng security/invalidation |
| **Traffic ramp** | Sau khi khởi động release | Chuyển một phần traffic về pod/region mới | Không tự làm ấm cache; cold cache có thể gây overload |

Warmup không thay thế expiry/invalidation và không biến cache thành nguồn có thẩm quyền. Một entry được warm có thể bị writer cập nhật ngay sau đó; reader vẫn phải tuân thủ freshness contract và đường ghi phải invalidate/advance epoch.

### 2.2. Readiness chưa chắc nghĩa là cache đủ nóng

Một HTTP readiness probe chỉ xác nhận process có thể phục vụ request theo định nghĩa của ứng dụng. Pod có JVM/HTTP healthy nhưng Caffeine rỗng và chưa tạo Redis connections. Ngược lại, ép phải warm **tất cả keys** trước readiness có thể khiến rollout không bao giờ hoàn tất, đặc biệt khi một khóa lỗi hoặc Redis outage. Thiết kế cần tách:

- **Process readiness**: những dependency và tính năng thiết yếu đủ khả năng nhận traffic có kiểm soát.
- **Warmup progress**: tập khóa ưu tiên đã được nạp/kiểm chứng với tỷ lệ thành công và budget xác định.
- **Traffic eligibility**: được nhận bao nhiêu lưu lượng theo source headroom, p99, lỗi và độ mới của nhóm workload quan trọng.

**Không chuyển một tỷ lệ hit quan sát từ traffic giả thành chỉ số duy nhất của readiness:** khi chưa có user traffic, hit ratio có thể không có mẫu hoặc bị warmup requests làm đẹp giả tạo.

## 3. Vì sao cold cache có thể khiến hệ thống quá tải?

### 3.1. Kịch bản minh họa

Trước rollout, API xử lý 8.000 requests/s. L1 + L2 cache phục vụ khoảng 95% truy cập phù hợp; nguồn phải xử lý xấp xỉ 400 reads/s (bỏ qua retry, read amplification và refresh). Sau khi triển khai 40 pods mới và Redis mất nhiều khóa, phần lớn traffic có thể đi vào source.

~~~text
Trước:
  API reads/s                         8.000
  Effective cache hit                95%
  Source reads/s                     ~400

Sau cold start (không kiểm soát):
  Effective cache hit còn            20%
  Source reads/s                     ~6.400
  Source amplification vs baseline   ~16 lần
~~~

Nếu source chỉ chịu an toàn thêm vài trăm reads/s, 6.400 reads/s không phải “giai đoạn tải tạm” có thể cứ để DB tự xử lý. Query latency tăng dẫn đến giữ connections lâu hơn, khiến hàng đợi API và gateway retries nhân tải.

~~~mermaid
flowchart TD
    A["Rollout / failover / Redis cold"] --> B["Caffeine L1 và/hoặc Redis L2 MISS"]
    B --> C["Nhiều source loaders chạy đồng thời"]
    C --> D["DB pool/CPU/IOPS bão hòa"]
    D --> E["p99 và timeout tăng"]
    E --> F["Gateway/client retries"]
    F --> C
    B --> G["Warmup có source budget + cohort"]
    G --> H["Nạp hot entries ưu tiên"]
    H --> I["Canary rồi tăng traffic từng nấc"]
    I --> J["Đo SLO, source load và freshness"]
~~~

### 3.2. Caffeine và Redis có phạm vi “ấm” khác nhau

| Hệ thống | Điều gì bị cold? | Khả năng chia sẻ |
| --- | --- | --- |
| Caffeine L1 | Mỗi JVM/pod mới khởi động có local cache riêng | **Không chia sẻ** tự động giữa pods |
| Redis L2 | Keyspace trên một hoặc nhiều Redis nodes/shards bị mất/evict | Các pods có thể đọc chung nếu key/namespace hợp lệ |
| HTTP/CDN/browser | URL variants, POPs, cache headers/age khác nhau | Phục vụ ở edge/client nhưng có freshness riêng |
| DB read model/search index | Materialized views/index warm hoặc stale | Có thể phải warm query plans/index pages riêng |

Nếu Redis L2 đã có hot keys, nạp Caffeine L1 bằng **đọc Redis** thường ít tốn DB hơn. Nếu Redis L2 cold, mỗi pod cố warm cùng một bộ keys bằng DB là rất nguy hiểm. Thứ tự, coordination và source admission phải được thiết kế theo **nơi dữ liệu thật sự còn tồn tại**.

### 3.3. Không được nhầm healthy Redis với warm Redis

`PING` thành công xác nhận Redis trả lời, không xác nhận cache hit rate đủ cao. Sau failover, Redis có thể khỏe về network nhưng keyspace ít dữ liệu; khi tăng traffic, GET MISS vẫn đẩy load về DB. Dashboard cần phân biệt:

~~~text
Redis network health: OK
Redis command latency: OK
Redis cache keyspace hot coverage: LOW
DB fallback QPS: HIGH
~~~

### 3.4. Little's Law cho thấy pool có thể cạn rất nhanh

Trong điều kiện gần ổn định, số công việc đang thực thi xấp xỉ:

\[
L \approx \lambda W
\]

Với `λ` là source reads/s và `W` là thời gian nguồn xử lý trung bình tính bằng giây. 800 reads/s, mỗi đọc 80 ms → khoảng 64 reads in-flight. Nếu DB chậm thành 300 ms, con số tăng thành 240. Tăng Hikari pool từ 40 lên 240 để “chữa” không bảo đảm DB có đủ CPU/IOPS; có thể làm contention tệ hơn. Cần **admission trước source**, không để queue/connection tăng không giới hạn.

## 4. Những thời điểm nên chuẩn bị warmup

| Tình huống | Phạm vi cache nguy cơ cold | Quyết định warmup |
| --- | --- | --- |
| Rolling deployment phiên bản API | L1 của pods mới; L2 có thể còn nguyên | Warm L1 có chọn lọc từ Redis L2 |
| Blue/green hoặc canary release | L1 mới; key schema có thể đổi | Prewarm namespace mới theo source budget; gate canary |
| Redis primary failover | L2 có thể còn phần lớn keys hoặc bị mất một số | Đo coverage thực, tránh warm full keyspace theo phỏng đoán |
| DR chuyển vùng | L1/L2/DB replica/source có thể khác generation | Validate provenance, quyền và revision trước fill |
| HPA từ 10 lên 50 pods | 40 L1 mới | Tránh 40 prewarm workers cùng đọc DB |
| Expiry hàng loạt / epoch advance | Một region hoặc dataset query namespace đổi | Staged warm hot keys, TTL jitter và bounded loader |
| Sau purge theo sự cố bảo mật | Các giá trị cũ bị loại có chủ đích | Không restore/warm lại dữ liệu đã bị thu hồi |
| Bắt đầu chiến dịch bán hàng | Tập sản phẩm phổ biến dự đoán được | Warm curated hot keys trước peak với thời gian/expiry phù hợp |
| Ra tính năng search mới | Không gian query có thể vô hạn | Chỉ warm curated queries; không scan mọi filter |
| Dữ liệu nhạy, thay đổi từng giây | Giá checkout, tồn kho reserve, quyền duyệt | Warm display hint nếu contract cho phép; quyết định phải đi authority |

Warmup phải có mục tiêu rõ: giảm **cold-start misses ở workload đã biết**, không phải sinh hàng triệu key chỉ để cache “đầy”.

## 5. Chọn tập khóa làm nóng: đúng workload, đúng scope, có giới hạn

### 5.1. Nguồn chọn hot keys

Một warmup job cần một **manifest** được phê duyệt hoặc một danh sách ứng viên được tổng hợp an toàn từ dữ liệu sử dụng:

- Các sản phẩm/danh mục công khai thường được đọc theo window đại diện (ví dụ tuần gần nhất, đỉnh giờ trưa).
- Homepage, top categories, page đầu của curated filters và các summary/lookup có tỷ lệ tái sử dụng cao.
- Những key có source loader tương đối đắt nhưng **đáng cache**, có TTL/freshness và dependency rõ.
- Key được ứng dụng mới sử dụng sau thay đổi schema/projection, **không** copy key của ứng dụng cũ và giả deserialize được.
- Các tenants/workloads được chọn công bằng, không để một khách hàng chiếm toàn warmup quota.

**Không nên** lấy Redis `KEYS *` làm công thức tạo manifest: keyspace có thể chứa stale generations, một lần tìm kiếm khổng lồ gây tải server, và keys của user riêng tư không nên được nạp hàng loạt. Có thể dựa vào thống kê request theo template/feature và bounded hot-key sketch, nhưng chỉ giữ **opaque identity/projection** hợp lệ, không ghi raw query strings/PII trong file công khai.

### 5.2. Ưu tiên theo giá trị, không chỉ tần suất

Một key được đọc thường xuyên nhưng có value 20 MiB, biến động từng giây và thuộc tenant nhạy cảm có thể không đáng warm. Một ranking thực tế cần cân nhắc:

| Tiêu chí | Ví dụ | Ảnh hưởng |
| --- | --- | --- |
| Tần suất đọc | Đọc 5.000 lần/phút | Tăng lợi ích cache hit |
| Giá nguồn | Query join 200 ms thay vì point lookup 2 ms | Nên warm nếu source budget cho phép |
| Kích thước value | 1 KiB so với 8 MiB | Ảnh hưởng memory/cost/network |
| Tính ổn định | Catalog title đổi hàng ngày vs stock đổi mỗi giây | Quyết định TTL/freshness |
| Độ tái sử dụng | 100 người cùng đọc vs một query dùng một lần | Chống cache pollution |
| Rủi ro bảo mật | Public catalog vs per-user entitlement | Xác định có được prewarm shared cache không |
| Chi phí invalidation | Query membership phụ thuộc nhiều bảng | Dễ stale và nhiều generations |
| Lợi ích chiến dịch | Sản phẩm sắp được mở bán | Warm theo thời điểm, không warm quá sớm |

### 5.3. Dạng manifest có thể kiểm toán

~~~yaml
# Ví dụ manifest vận hành, không phải file do bài học tạo.
warmupId: catalog-2026-sale-a
schemaVersion: 4
targetLayer: redis-l2
dataset: public-product-cards
tenantScope: PUBLIC_ONLY
minimumDatasetEpoch: 418
maximumCandidates: 10000
batchSize: 100
sourceReadsPerSecondBudget: 80
sourceMaxInFlight: 8
valueMaxBytes: 262144
ttlSeconds: 300
candidatePolicy:
  kind: CURATED_TOP_KEYS
  stableScope: product-cards-v4
~~~

Manifest minh họa này cố ý **không liệt kê raw user data**; danh sách candidate identities có thể nằm ở nơi được kiểm soát truy cập, đã được lọc theo tenant/projection. Các khóa YAML không phải một API framework tự động: đội vận hành phải định nghĩa schema validation, owner và executor tương ứng. `minimumDatasetEpoch` chỉ có nghĩa nếu nguồn và cache cùng tuân theo epoch contract đáng tin.

### 5.4. Hot-key list cũng có thể bị poisoning

Nếu danh sách hot keys lấy trực tiếp từ query strings do khách gửi, kẻ tấn công có thể tạo traffic ngẫu nhiên để đẩy keys giả lên đầu danh sách, khiến warmup đốt DB vào những queries không hữu ích. Nên:

1. Chỉ nhận **cache-eligible** canonical queries đã qua auth/input validation.
2. Kết hợp đủ số readers/tenant class, frequency/decay và value cost; không dựa vào một số đếm đơn giản có thể bị spam.
3. Giới hạn candidates per tenant/query class và tổng manifest.
4. Dùng review/allowlist với dữ liệu nhạy, expensive aggregations hoặc chiến dịch lớn.
5. Đo post-warm **actual reuse** để loại các entries không có lợi ích.

### 5.5. Không tạo một entry riêng cho mỗi biến thể không cần thiết

Ví dụ `locale` có hai giá trị `vi` và `en`, trang catalog có ba `sort` hợp lệ, page size 20 cố định, page index 0–2. Có thể warm một tập tổ hợp hữu hạn. Nhưng keyword tự do, timestamp, `X-Request-ID`, cursor độc nhất hoặc tracking URL parameter có thể làm keyspace vô hạn. Dùng canonical key và cache admission như một phần của **warmup eligibility**, không dùng warmup để né kiểm soát đầu vào.

## 6. Tính ngân sách làm nóng từ năng lực nguồn

### 6.1. Phân biệt khả năng tổng và headroom thực

Giả sử DB có **measured safe throughput** khoảng 1.500 point lookups/s trong tải đại diện, trong giờ hoạt động đã dùng 850 reads/s. Nếu cần giữ 250 reads/s headroom cho writes/đột biến thì ngân sách đọc bổ sung an toàn là:

~~~text
Measured safe lookup capacity:   1.500/s
Current foreground reads:          850/s
Reserved critical headroom:        250/s
Raw remaining:                     400/s
Warmup proposed rate:               80/s (ví dụ có margin)
~~~

`80/s` không phải công thức khuyến nghị chung: query classes khác nhau có CPU/IOPS/locks khác nhau, batch reads có thể rẻ hoặc đắt hơn point reads, và source demand có thể thay đổi trong khi warmup. **Budget cần thích nghi theo chỉ số live**, dừng khi error/p99/pool pending vượt ngưỡng, không chỉ chạy hết danh sách.

### 6.2. Tổng pods nhân local settings

Nếu 40 pods cùng thực hiện warmup 80 reads/s/pod, nguồn có thể nhận **3.200 reads/s**, không phải 80. Nếu ngân sách toàn cụm là 80 reads/s, chỉ một coordinator/job nên sinh source reads trong giới hạn đó, hoặc phân bổ quota theo max replicas/partition độc lập.

| Mẫu triển khai | Có nhân tải DB không? | Điều kiện |
| --- | --- | --- |
| Một warmup coordinator L2 | Không tự nhân theo pod | Có leader/fencing, bounded QPS |
| Mỗi pod warm L1 từ Redis L2 | Nhân Redis reads, thường không nhân DB nếu L2 đã hit | Redis budgets, no unbounded fallback to DB |
| Mỗi pod warm L1 từ DB | Có, tỷ lệ với số pod | Tránh; hoặc quota cực nhỏ và global admission |
| Mỗi pod request cùng Redis key cold | Có thể nhân loads nếu không coalesce/fence | Single-flight + source quotas |
| Warm via HTTP API | Có thể nhân đầy đủ middleware/network/DB work | Phải auth, route scope, đo source attempts |

### 6.3. Concurrency và Little's Law

Nếu warmup target 80 requests/s, source p95 khoảng 120 ms, lượng in-flight trung bình xấp xỉ `80 × 0,12 = 9,6` nếu dùng thời gian 120 ms làm phép ước lượng bảo thủ; lưu ý Little's Law dùng **mean**, không phải p95. Khi source p99 tăng mạnh, phải giảm rate/concurrency. Một semaphore 8 permits có thể giới hạn đồng thời nhưng **không giới hạn tốc độ** nếu query rất nhanh; nên có cả token rate budget và in-flight bound.

### 6.4. Tính thời lượng lý thuyết và thời gian deadline

~~~text
Number of candidates:            10.000
Admitted warm source reads/s:        80
Ideal minimum processing window:   ~125 giây
Overhead: pagination, retries, Redis PUT, validation,
          startup readiness và periods of lower source capacity
=> Thời gian thực tế thường dài hơn phép chia lý tưởng.
~~~

Nếu một đợt traffic bắt đầu sau 30 giây, không thể kỳ vọng warm 10.000 entries từ DB trong quota 80/s trước deadline. Lúc đó cần **rút tập ứng viên** xuống hot cohort đủ nhỏ, dùng Redis L2 đã warm, hoặc giữ traffic ở mức canary cho tới khi đạt ngưỡng phục vụ.

### 6.5. Bảo vệ Hikari/JDBC pool và write path

Warmup jobs là background workloads nhưng vẫn tiêu thụ Hikari connections và DB locks/IOPS. Nếu API checkout sử dụng cùng primary, không nên để warmup dùng toàn bộ pool. Giới hạn **source permits riêng cho warmup**, reserved capacity cho foreground, query timeout và cancellation. Đặt timeout tổng cho từng task và **không retry vô hạn** khi DB đã chậm; retry có thể nhân công việc hơn số candidates.

### 6.6. Cost-based admission cho query nặng

Không coi mọi key có cùng “1 read cost”. Một product lookup 2 ms khác aggregation 1 giây. Có thể quản lý quotas theo query class/weighted work units, tách budget cho search/analytics, ưu tiên người dùng thật hơn prewarm, hoặc xây precomputed snapshot bằng batch job ngoài peak. Nếu tăng batch size để giảm RTT, vẫn phải đo bytes/rows/CPU và stop khi source saturate.

### 6.7. Memory và network budgets cũng là ràng buộc

Warm 100.000 entries × payload trung bình 4 KiB ≈ 390 MiB **chỉ tính payload**, chưa có key/allocator/serialization/replicas, và mỗi pod Caffeine lại có object graph riêng. Redis maxmemory/eviction, network bandwidth, JVM heap và GC phải có headroom. Một job PUT nhanh làm Redis eviction churn và đẩy hot entries cũ ra ngoài **có thể tệ hơn không warm**.

## 7. Kiến trúc warmup: tách control plane với đường phục vụ request

### 7.1. Hai luồng cần điều phối

~~~mermaid
flowchart TD
    M["Manifest đã duyệt + rollout identifier"] --> C["Warmup coordinator / scheduler"]
    C --> A["Admission: global rate + concurrency + tenant quota"]
    A --> W["Bounded source loader + cache fill"]
    W --> V{"Validate revision/tenant/schema/size?"}
    V -->|Pass| R["Redis L2 key/epoch có TTL"]
    V -->|Fail| X["Reject stale/unsafe fill + metric"]
    R --> L["Mỗi pod warm L1 từ L2 trong quota riêng"]
    L --> G["Traffic gate: canary → ramp"]
    U["User requests"] --> G
    G --> P["Spring API"]
    P --> I["Caffeine L1"]
    I --> R
    I -->|Miss| S["Foreground source admission"]
    R -->|Miss| S
    S --> D[("DB / authoritative source")]
    W --> D
    G --> Q["SLO/DB QPS/Redis p99/freshness observability"]
    Q --> C
~~~

**Đường warmup** và **đường request** dùng chung source/cache nên phải chịu cùng ngân sách tổng; nhưng **ưu tiên và hành vi khi quá tải** khác nhau. User request đang cần câu trả lời có thể nhận phần quota foreground, warmup task thì bị hoãn/hủy. Khi Redis L2 cold, worker L1 không được tự bỏ qua toàn bộ admission và gọi DB cho mỗi key.

### 7.2. Trách nhiệm của warmup coordinator

Một coordinator thực tế cần:

- Chỉ nhận manifest từ operator/CI/CD đã xác thực và đã validate (`warmupId`, target region/layer, schema/epoch, data scope).
- Deduplicate keys trong manifest, sắp theo priority/tier, giới hạn `maximumCandidates` và value bytes.
- Có global budget (source QPS, concurrent loads, Redis PUT/s, total warmup memory weight), trừ foreground demand thực.
- Không phát task vô hạn; bounded task queue/batch và các worker threads được quản lý.
- Có checkpoint tiến độ hoặc khả năng chạy lại an toàn theo idempotent/conditional cache fills; không coi “đã gửi task” là “đã warm”.
- Chặn nạp stale revision, sai tenant, sai projection hoặc phiên bản serializer.
- Export metrics theo cache region/workload và traffic gate; hủy khi source bắt đầu chậm.
- Quyết định hạ ưu tiên hoặc dừng warmup nếu sự kiện cập nhật dữ liệu, failover hoặc rollback thay namespace.

### 7.3. Coordinator có thể chết giữa chừng

Nếu một leader warmup mất kết nối, phải tránh hai leader cùng tiếp tục nạp source với quota mỗi người 80/s mà hệ thống tưởng tổng vẫn 80. Dùng **leader lease kèm fencing token** và idempotent job identity, hoặc một scheduler/queue có single active worker và global admission không phụ thuộc Redis đang outage. Một lease đã hết hạn **không** có nghĩa công việc cũ đã thật sự dừng; stale leader phải bị chặn tại nơi apply công việc khi fencing token không còn hợp lệ.

### 7.4. Warmup không nên được giấu trong request path

Một anti-pattern:

~~~java
// Mẫu KHÔNG NÊN áp dụng.
@PostConstruct
void loadEverything() {
    allProducts.forEach(id -> repository.findById(id));
}
~~~

Nó khiến mọi pod khởi động cùng lúc quét DB, không có cancellation, quota, tenant validation hoặc kiểm soát readiness. Với data lớn, ứng dụng có thể bị crash/không ready; nếu pod bị restart liên tục, quá trình lại lặp. Sử dụng một job được điều phối hoặc warm L1 từ L2 trong quota nhỏ, **không gọi repository hàng loạt từ mỗi pod**.

### 7.5. Khi nhiều lớp cache, cần hai kế hoạch riêng

| Mục tiêu | L2 Redis shared | L1 Caffeine local |
| --- | --- | --- |
| Owner | Warmup coordinator toàn deployment/region | Warmup từng pod với quota nhỏ |
| Nguồn ưu tiên | DB/source đã xác thực revision | Redis L2 đã warm |
| Fanout | Có thể nạp một lần cho nhiều pods | Mỗi pod có bộ nhớ riêng |
| TTL | Phù hợp freshness/namespace và Redis memory | Thường ngắn hơn hoặc có revision validation |
| Failover | Redis unavailable → không bỏ qua source quota | Có thể warm một cohort rất nhỏ local nếu cần |
| Observability | Warm hit coverage, PUT errors, source QPS | L1 hit ratio, heap/GC, pod-by-pod load |
| Điểm dừng | Budget/source/capacity hoặc manifest completed | Pod eligibility, cohort threshold, RAM quota |

### 7.6. Không tạo “bảo đảm đầy đủ” từ việc warm một tập hữu hạn

Ngay cả khi 10.000 hot product IDs đã warm, search queries, cold tenants và pages ít đọc vẫn miss. Vì vậy traffic ramp phải bảo vệ **all-cache-miss path**, không giả mọi request về cohort đã nạp. Monitor miss classes và source budget ngay cả sau khi warmup báo 100% ứng viên hoàn thành.

## 8. Quy trình tăng lưu lượng theo từng nấc

### 8.1. Năm cổng quyết định

~~~mermaid
flowchart TD
    S["1. Process healthy + dependency checks"] --> A{"Cấu hình/source safe?"}
    A -->|Không| STOP["Giữ traffic cũ / fail rollout"]
    A -->|Có| B["2. Warmup hot cohort trong quota"]
    B --> C{"Pass coverage + freshness + resource gates?"}
    C -->|Không| PAUSE["Giữ canary nhỏ, điều tra hoặc degrade"]
    C -->|Có| D["3. Canary 1–5% theo kế hoạch minh họa"]
    D --> E{"SLO, source, memory, error gates?"}
    E -->|Không| R["Stop ramp / rollback traffic có kiểm soát"]
    E -->|Có| F["4. Ramp theo các nấc đã duyệt"]
    F --> G{"Mỗi nấc đạt gates?"}
    G -->|Không| R
    G -->|Có| H["5. Full traffic + post-ramp monitoring"]
~~~

Các tỷ lệ canary chỉ là ví dụ; với nguồn có rất ít headroom, ngay 1% traffic cũng có thể gây quá tải nếu requests nặng. Chọn traffic step và thời gian quan sát đủ để bao phủ latency, TTL refresh, database pooling, event lag và HPA behavior.

### 8.2. Một bảng rollout minh họa

| Pha | Traffic về phiên bản mới | Warmup/điều kiện lên pha |
| --- | --- | --- |
| P0 — Preflight | 0% hoặc riêng traffic synthetic có quota | Check auth, schemas, source epoch, Redis connectivity, DB headroom, metrics |
| P1 — Warm L2 | 0% | Coordinator load top hot cohort dưới source limit; đo Redis PUT/cache fill |
| P2 — Warm L1 | Chưa nhận user hoặc canary rất nhỏ | Mỗi pod đọc một tập L2 nhỏ; theo dõi heap/GC và Redis latency |
| P3 — Canary | Ví dụ 1% | p99, error rate, stale violation, source fallback QPS đạt điều kiện |
| P4 — Ramp | Ví dụ 5% → 15% → 35% → 60% | Mỗi nấc có observation window; không nhảy qua gate |
| P5 — Full | 100% theo lịch rollout | Monitor cold misses/refresh/eviction và làm sạch old generations có pacing |

Không bắt buộc phải dùng đúng sáu pha ở mọi sản phẩm: cấu trúc hợp lý hơn cho hệ thống nhỏ có thể gộp bước, nhưng **giới hạn tải và điểm dừng** vẫn cần rõ.

### 8.3. Chọn điều kiện tăng traffic theo nhiều chiều

~~~text
Traffic gate PASS khi đồng thời:

  Application:
    - API p95/p99 và error/degraded rate trong ngưỡng đã duyệt
    - không có cache serialization/schema errors

  Source:
    - DB QPS / CPU / IOPS dưới safe budget
    - Hikari active/pending không đi vào xu hướng cạn pool
    - write/checkout paths giữ headroom

  Cache:
    - hot-key cohort đạt target usable coverage
    - Redis GET/PUT p99, timeout, eviction và RSS ổn
    - Caffeine JVM heap/GC và per-pod warm progress ổn

  Correctness:
    - source revision/epoch hợp lệ, không stale fill current key
    - tenant/permission isolation, negative cache, query membership đúng
    - freshness SLA và CDC/invalidation lag không bị vi phạm
~~~

`Hot-key coverage` ở đây là tỉ lệ entries trong manifest được **kiểm chứng có thể dùng** cho scope/version và TTL, không phải `hits/requests` toàn ứng dụng. Một job PUT thành công không chứng minh reader thực tế dùng key nếu cache key contract/serializer không trùng.

### 8.4. Thời gian quan sát phải tương thích với TTL và sự kiện

Nếu TTL 2 phút và mỗi traffic step chỉ quan sát 10 giây, có thể không thấy làn sóng refresh/expiry ở phút thứ hai. Nếu CDC lag bình thường 30 giây, 10 giây không đủ xác định sự kiện đã hội tụ. Chọn cửa sổ quan sát bao quát **least stable dependency**, nhưng cũng có giới hạn thời gian dừng/rollback khi nguồn bắt đầu quá tải. Không mặc định “5 phút là chuẩn”; đo workload thực.

### 8.5. Stop/ramp-down không nhất thiết là xóa cache

Khi source QPS vượt safe budget, nên **giảm traffic, tạm dừng warmup/retries, giữ last-known-good hợp lệ** và điều tra. Xóa cache diện rộng sẽ tạo thêm cold misses; nếu buộc purge vì security/correctness, phải có phương án admission và degraded behavior trước khi xóa.

### 8.6. Rollback cần xét schema và namespace

Rollout mới dùng key schema `v4`, bản cũ `v3`. Nếu rollback traffic về v3, có thể Redis v3 đã expire, nên rollback cũng tạo **cold cache** và DB miss storm. Giữ một lượng warm v3 có giới hạn khi rollout chưa chắc ổn; hoặc có kế hoạch warm-back v3 dưới source quota. Tuyệt đối không dùng v4 values trên v3 key nếu serializer/projection khác hoặc vượt visibility scope.

## 9. Điều khiển tốc độ, concurrency và queue warmup

### 9.1. Ba ngân sách độc lập

Một job warmup không nên chỉ dùng `ExecutorService.newFixedThreadPool(50)` rồi đẩy 500.000 keys vào queue. Cần:

| Giới hạn | Đo lường | Bảo vệ |
| --- | --- | --- |
| **Source rate** | Lượt đọc/giây hoặc weighted query units | DB CPU/IOPS/query budgets |
| **Source concurrency** | Số loads in-flight | Connections, locks, memory, p99 |
| **Task backlog** | Queue depth/oldest task age | JVM heap, deadlines, worker overload |

Giới hạn Redis `PUT/s`/bytes/s và cache weight thường cũng cần riêng. Một truy vấn nhỏ và một aggregate dài có thể cần quota lớp khác nhau.

### 9.2. Token bucket Java 17 minh họa

~~~java
// LocalWarmupRateLimiter.java
package example.warmup;

public final class LocalWarmupRateLimiter {
    private final double maxTokens;
    private final double refillPerSecond;
    private double tokens;
    private long lastRefillNanos;

    public LocalWarmupRateLimiter(
            int burstSize, double refillPerSecond) {
        if (burstSize <= 0 || refillPerSecond <= 0) {
            throw new IllegalArgumentException("Invalid warmup budget");
        }
        this.maxTokens = burstSize;
        this.refillPerSecond = refillPerSecond;
        this.tokens = burstSize;
        this.lastRefillNanos = System.nanoTime();
    }

    public synchronized boolean tryAcquire() {
        long now = System.nanoTime();
        long elapsed = Math.max(0L, now - lastRefillNanos);
        tokens = Math.min(maxTokens,
                tokens + elapsed / 1_000_000_000.0 * refillPerSecond);
        lastRefillNanos = now;

        if (tokens < 1.0) {
            return false;
        }
        tokens -= 1.0;
        return true;
    }
}
~~~

`tryAcquire()` **không chờ** khi thiếu token; job scheduler có thể hoãn/retry task trong một tổng deadline hoặc đánh dấu `DEFERRED_BY_BUDGET`. Điều này tránh để 100.000 tasks đứng chờ permit trên 100.000 threads. Token bucket là **local process**; khi chạy hai coordinators, hai quota vẫn cộng lại. Nếu cần giới hạn toàn cụm, phải dùng một scheduler duy nhất có fencing hoặc một global admission service có failure policy an toàn.

### 9.3. Semaphore giới hạn concurrent source loads

~~~java
// SourceLoadGate.java
package example.warmup;

import java.util.concurrent.Semaphore;
import java.util.function.Supplier;

public final class SourceLoadGate {
    private final Semaphore permits;
    private final LocalWarmupRateLimiter rate;

    public SourceLoadGate(
            int maxConcurrent,
            LocalWarmupRateLimiter rate) {
        if (maxConcurrent < 1) {
            throw new IllegalArgumentException("maxConcurrent < 1");
        }
        this.permits = new Semaphore(maxConcurrent);
        this.rate = rate;
    }

    public <T> T load(Supplier<T> sourceCall) {
        // Rate budget dùng trước, nhưng đây là một lựa chọn:
        // khi concurrency full, token sẽ bị tính dù chưa đọc nguồn.
        // Production có thể trả token bằng limiter hỗ trợ reservation.
        if (!rate.tryAcquire()) {
            throw new WarmupDeferredException("Source rate exhausted");
        }
        if (!permits.tryAcquire()) {
            throw new WarmupDeferredException("Source busy");
        }
        try {
            return sourceCall.get();
        } finally {
            permits.release();
        }
    }
}
~~~

~~~java
// WarmupDeferredException.java
package example.warmup;

public final class WarmupDeferredException
        extends RuntimeException {
    public WarmupDeferredException(String reason) {
        super(reason);
    }
}
~~~

Một hạn chế được công khai trong ví dụ: token tính trước semaphore có thể mất dù không xảy ra source call, dẫn đến **ít tải hơn ngân sách**. Điều đó an toàn về tải nhưng làm giảm tốc độ warmup. Khi production cần sử dụng quota chính xác, dùng limiter có reservation/refund hoặc thứ tự **permit → token** với release tức thì khi không có token. Không giữ semaphore permit trong lúc chờ lâu lấy token; đó có thể gây starvation.

### 9.4. Foreground có quyền ưu tiên

Nếu nguồn an toàn ở mức 900 reads/s mà traffic người dùng tăng từ 500 lên 850 reads/s, warmup không thể cố giữ nguyên 300 reads/s đã đặt lúc không có traffic. Warmup cần được **throttle thích ứng** theo source p99, CPU, Hikari pending, RPS từ request thật hoặc qua priority partition. Khi tạm dừng warmup, foreground có thể vẫn miss và dùng source admission riêng. Không cho jobs đã queue giữ toàn bộ DB connections và bắt request chờ phía sau.

### 9.5. Bounded task queue và chính sách khi đầy

~~~java
// WarmupExecutorConfig.java
package example.warmup;

import java.util.concurrent.*;

public final class WarmupExecutorConfig {
    public static ThreadPoolExecutor create() {
        return new ThreadPoolExecutor(
                2,
                4,
                30, TimeUnit.SECONDS,
                new ArrayBlockingQueue<>(200),
                r -> {
                    Thread t = new Thread(r, "cache-prewarm-worker");
                    t.setDaemon(true);
                    return t;
                },
                new ThreadPoolExecutor.AbortPolicy());
    }
}
~~~

Queue `200` và pool `2–4` là con số minh họa; với Java `ThreadPoolExecutor` + bounded queue, pool thường sử dụng queue trước khi tăng từ core lên max. `AbortPolicy` báo reject rõ thay vì giữ backlog vô hạn. Đội vận hành phải kiểm soát lifecycle/shutdown/exceptions. Nếu dùng `CallerRunsPolicy`, chính thread submit task có thể phải chạy source load, làm coordinator/API latency tăng; không mặc định coi policy đó luôn an toàn.

### 9.6. Retry có giới hạn và không nhân tải

Chỉ retry lỗi **transient** với số attempts, exponential backoff + jitter và tổng deadline. Không retry input invalid, schema mismatch, auth failure, value oversized hoặc source revision dưới minimum liên tục mà không có điều kiện tiến triển. Một task thất bại có thể được đưa lại vào scheduler có budget; **không** dùng recursion retry tức thì:

~~~text
Task #A:
  Attempt 1 -> source timeout
  Backoff có jitter trong deadline
  Attempt 2 -> source timeout
  Stop / DEFERRED, phát metric và giữ traffic gate nếu cần

Không có:
  while(true) { try { load(); } catch (...) {} }
~~~

### 9.7. Deadline và việc hết giá trị

Một task warm `product:982:epoch41` sau 30 giây chờ queue có thể đã lỗi thời vì epoch đã lên 42. **Ngay trước source load và cache fill**, so manifest epoch với canonical epoch hiện tại; nếu outdated, skip hoặc lấy task thuộc namespace mới. Cần phân biệt user load/authoritative write với background task có thể bỏ, không bao giờ “skip” mutation làm mất dữ liệu.

## 10. Xây một warmup runner Java minh họa

### 10.1. Những interface tách biệt cho testability

~~~java
// WarmCandidate.java
package example.warmup;

public record WarmCandidate(
        long tenantId,
        long entityId,
        String locale,
        long datasetEpoch
) {}
~~~

~~~java
// WarmValue.java
package example.warmup;

import java.time.Instant;

public record WarmValue(
        long tenantId,
        long entityId,
        String locale,
        long datasetEpoch,
        long entityRevision,
        Instant sourceAsOf,
        String title
) {}
~~~

~~~java
// WarmupPorts.java
package example.warmup;

public final class WarmupPorts {
    private WarmupPorts() {}

    public interface Authority {
        // Trả authoritative snapshot, throw typed error khi nguồn lỗi.
        WarmValue read(WarmCandidate candidate);
        long currentEpoch(long tenantId);
    }

    public interface CacheWriter {
        // Chỉ put nếu dữ liệu và namespace hợp lệ.
        boolean putIfEligible(
                WarmCandidate candidate, WarmValue value);
    }
}
~~~

`WarmupPorts.Authority` và `CacheWriter` chỉ là hợp đồng ứng dụng, không phải Spring/Redis classes có sẵn. Producer của `WarmCandidate` phải lấy từ manifest đã verify, **không chuyển raw query request thành nhiệm vụ warm**.

### 10.2. Validate độ mới và tenant trước khi cache fill

~~~java
// WarmupValidator.java
package example.warmup;

import java.time.Clock;
import java.time.Duration;

public final class WarmupValidator {
    private final Clock clock;
    private final Duration maxSourceAge;

    public WarmupValidator(
            Clock clock, Duration maxSourceAge) {
        this.clock = clock;
        this.maxSourceAge = maxSourceAge;
    }

    public boolean usable(
            WarmCandidate c,
            WarmValue v,
            long currentEpoch) {
        if (c == null || v == null || v.sourceAsOf() == null) {
            return false;
        }
        if (v.tenantId() != c.tenantId()
                || v.entityId() != c.entityId()
                || !c.locale().equals(v.locale())
                || currentEpoch != c.datasetEpoch()
                || v.datasetEpoch() != c.datasetEpoch()
                || v.entityRevision() < 0) {
            return false;
        }
        Duration age = Duration.between(
                v.sourceAsOf(), clock.instant());
        return !age.isNegative() && !maxSourceAge.isNegative()
                && age.compareTo(maxSourceAge) <= 0;
    }
}
~~~

**Không đồng nhất entity revision với dataset epoch:** chúng có thể tăng theo miền khác nhau. Validator trên kiểm tra epoch equality và entity revision không âm; nếu nghiệp vụ yêu cầu `minimumEntityRevision` riêng, bổ sung vào manifest/validator và so với source revision có cùng ordering. `sourceAsOf` phải đến từ nguồn đáng tin, không lấy từ thời điểm Java put vào Redis. Đồng hồ nhiều node có skew; với yêu cầu consistency chặt cần revision/generation gate hơn là chỉ thời gian.

### 10.3. Một lượt warm có kết quả rõ ràng

~~~java
// WarmOutcome.java
package example.warmup;

public enum WarmOutcome {
    WARMED,
    SKIPPED_EPOCH_CHANGED,
    REJECTED_UNSAFE_VALUE,
    DEFERRED_BY_BUDGET,
    REJECTED_BY_CACHE,
    FAILED_SOURCE
}
~~~

~~~java
// WarmupTask.java
package example.warmup;

public final class WarmupTask {
    private final WarmupPorts.Authority authority;
    private final WarmupPorts.CacheWriter writer;
    private final WarmupValidator validator;
    private final SourceLoadGate sourceGate;

    public WarmupTask(
            WarmupPorts.Authority authority,
            WarmupPorts.CacheWriter writer,
            WarmupValidator validator,
            SourceLoadGate sourceGate) {
        this.authority = authority;
        this.writer = writer;
        this.validator = validator;
        this.sourceGate = sourceGate;
    }

    public WarmOutcome warm(WarmCandidate candidate) {
        if (authority.currentEpoch(candidate.tenantId())
                != candidate.datasetEpoch()) {
            return WarmOutcome.SKIPPED_EPOCH_CHANGED;
        }

        WarmValue value;
        try {
            value = sourceGate.load(
                    () -> authority.read(candidate));
        } catch (WarmupDeferredException admissionError) {
            return WarmOutcome.DEFERRED_BY_BUDGET;
        } catch (RuntimeException sourceError) {
            // Trong production ghi metrics/typed error classification.
            // Không ghi "not found" giả vào cache.
            return WarmOutcome.FAILED_SOURCE;
        }

        // Kiểm tra LẠI epoch sau source read:
        long current = authority.currentEpoch(candidate.tenantId());
        if (current != candidate.datasetEpoch()) {
            return WarmOutcome.SKIPPED_EPOCH_CHANGED;
        }
        if (!validator.usable(candidate, value, current)) {
            return WarmOutcome.REJECTED_UNSAFE_VALUE;
        }

        // CacheWriter phải có CAS/epoch fence thực tế.
        // Check-before-put ở đây KHÔNG đủ để chống epoch đổi
        // ngay sau check mà trước network PUT.
        return writer.putIfEligible(candidate, value)
                ? WarmOutcome.WARMED
                : WarmOutcome.REJECTED_BY_CACHE;
    }
}
~~~

Đây là một **task sync** có giới hạn nguồn local. Trong production, `authority.currentEpoch` tự nó có thể là một remote call/DB read, nên cần mô hình tải cho metadata, timeout và tính nhất quán; một call này có thể bị race với writer ngay sau check. Vì vậy **`CacheWriter.putIfEligible` phải kiểm tra epoch/revision nguyên tử với cache write** bằng versioned namespace/CAS/fence, không dựa vào hai lần đọc epoch ở application.

Nếu nguồn đọc từ replica mà epoch metadata lấy từ primary, snapshot phải đạt minimum revision/version đã công bố trước khi put hoặc serve; nếu không, một cache key “mới” có thể chứa value “cũ”. `FAILED_SOURCE` không đồng nghĩa “không tìm thấy sản phẩm” hay “đã warm”.

### 10.4. Runner có queue bounded và tiến độ có thể đo

~~~java
// WarmupBatchRunner.java
package example.warmup;

import java.util.Collection;
import java.util.EnumMap;
import java.util.Map;
import java.util.concurrent.*;

public final class WarmupBatchRunner implements AutoCloseable {
    private final ThreadPoolExecutor executor =
            WarmupExecutorConfig.create();
    private final WarmupTask task;

    public WarmupBatchRunner(WarmupTask task) {
        this.task = task;
    }

    public Map<WarmOutcome, Integer> runBoundedBatch(
            Collection<WarmCandidate> batch,
            long timeoutMillis) throws InterruptedException {
        if (batch.size() > 100 || timeoutMillis <= 0) {
            throw new IllegalArgumentException("Invalid batch policy");
        }
        // invokeAll chờ batch hoàn tất hoặc timeout;
        // batch size nhỏ, không submit toàn manifest một lúc.
        var calls = batch.stream()
                .<Callable<WarmOutcome>>map(
                        candidate -> () -> task.warm(candidate))
                .toList();
        var futures = executor.invokeAll(
                calls, timeoutMillis, TimeUnit.MILLISECONDS);

        Map<WarmOutcome, Integer> counts =
                new EnumMap<>(WarmOutcome.class);
        for (Future<WarmOutcome> future : futures) {
            WarmOutcome outcome;
            if (future.isCancelled()) {
                outcome = WarmOutcome.FAILED_SOURCE;
            } else {
                try {
                    outcome = future.get();
                } catch (ExecutionException failed) {
                    outcome = WarmOutcome.FAILED_SOURCE;
                }
            }
            counts.merge(outcome, 1, Integer::sum);
        }
        return counts;
    }

    @Override
    public void close() {
        executor.shutdownNow();
    }
}
~~~

Mã minh họa cách bounded batch size hạn chế task submission và ánh xạ outcome; nó chưa có global scheduler, per-tenant fairness, metrics/traces, adaptive quota, single-flight hay durable checkpoint. `invokeAll` có thể chờ tới timeout và cancel futures; **Java cancellation không bảo đảm hủy JDBC query đang chạy**. Nguồn thật phải có driver/query deadlines. Nếu background task đã bị interrupt nhưng còn SQL, global source gate cần phản ánh công việc thực chưa dừng, nếu không tưởng pool đã rảnh.

`Collection` nên được validate không trùng keys và hợp manifest/tenant trước khi gọi; nếu một batch đầy 100 candidate đến cùng lúc, source gate có thể trả `DEFERRED_BY_BUDGET` cho hầu hết tasks: scheduler cần **thử lại có pacing** khi budget còn, không mark manifest completed. Đừng coi `WARMED` count cao là thành công nếu entries ngay sau đó bị eviction hoặc sai key/epoch.

### 10.5. Một ứng dụng production nên bổ sung

1. Global coordinator/lease với fencing + `warmupId` và key manifest dedup.
2. Một worker queue có limits per tenant/workload, priority và cancellation token.
3. Rate/concurrency budgets theo source class và cluster, đồng bộ với frontend source admission.
4. Timeout/retry policy có **cumulative retry budget**, không nhân sources calls theo số pods.
5. Cache write CAS và giá trị có revision, source provenance; rejection reason.
6. Value serialized size check và Redis put bytes/s/eviction budget.
7. Progress gauges/counters theo `candidate→validated→written→readback verified`.
8. Run-state và checkpoints có thể resuming sau process crash mà không nhân nạp lại nguồn.
9. Pause/resume/abort thủ công cho operator, cùng auto stop khi SLO hỏng.
10. Test cùng Redis/Spring Cache/provider version thật trước khi canary.

## 11. Redis L2: warm với TTL, namespace và revision có kiểm soát

### 11.1. Key và serializer phải khớp ứng dụng

~~~text
catalog:card:v4:tenant42:locale_vi:epoch418:product982
catalog:card:v4:tenant42:locale_vi:epoch418:product983
~~~

Đây là dạng dễ đọc, không nhất thiết dùng raw user input. Nếu key có tenant hoặc dữ liệu riêng tư, kiểm tra auth/visibility, không đưa PII/secrets vào Redis key/logs. Cache key factory của ứng dụng **và warmup** phải cùng canonical dimensions, serializer, TTL và source generation; nếu warmup viết namespace khác, ứng dụng vẫn MISS 100%.

### 11.2. Viết TTL ngay cùng cache SET

~~~redis
SET catalog:card:v4:tenant42:locale_vi:epoch418:product982 payload EX 300
TTL catalog:card:v4:tenant42:locale_vi:epoch418:product982
~~~

Lệnh chỉ minh họa; `payload` là serialized DTO đã được validate. TTL phải là **chính sách business freshness** (và có thể thêm jitter ngẫu nhiên có ràng buộc), không phải “300s luôn tốt”. Redis key có TTL 300s không chứng minh `sourceAsOf` cũng mới trong 300s. Với cache derived data, nếu không có TTL/quota rõ, một prewarm run có thể giữ old generations rất lâu sau rollout.

### 11.3. Dùng SET NX không đủ để đảm bảo nguồn mới

~~~text
Writer COMMIT rev42, advance epoch42.
Warmup A nạp rev41 từ replica cũ.
Key epoch42 chưa tồn tại.
SET keyEpoch42 rev41 NX EX 300  -> thành công, nhưng sai!
~~~

`NX` chỉ ngăn ghi nếu key đã tồn tại, không biết revision của nguồn. Với versioned key, phải kiểm tra source revision/generation **đúng scope** trước khi put và có fence/CAS nếu epoch có thể đổi sau check. Không tạo giá trị `cachedAt=now` để “làm mới” dữ liệu cũ.

### 11.4. Lua CAS/fence minh họa cho một key state

Khi một current key cần bảo vệ trước concurrent loaders/writers, dùng một Redis hash giữ `floor` và `payloadRevision`; cả check và put ở cùng Lua operation. Một script đơn giản:

~~~lua
-- KEYS[1] = Redis hash scoped bởi tenant/entity/projection.
-- ARGV[1] = candidate source revision (numeric).
-- ARGV[2] = serialized payload.
local revision = tonumber(ARGV[1])
if revision == nil or revision < 0 then
    return redis.error_reply("invalid revision")
end
local floor = tonumber(
        redis.call("HGET", KEYS[1], "floor") or "-1")
local current = tonumber(
        redis.call("HGET", KEYS[1], "payloadRevision") or "-1")
if revision < floor or revision < current then
    return 0
end
redis.call("HSET", KEYS[1],
        "payloadRevision", tostring(revision),
        "payload", ARGV[2])
return 1
~~~

Một script riêng do **writer/consumer có thẩm quyền** thực hiện khi DB COMMIT phải advance `floor` đơn điệu và clear payload cũ. Redis Lua xử lý nguyên tử với Redis key đó, nhưng **không tạo distributed transaction với DB**; nếu commit xảy ra trước khi event tới Redis, cache có cửa sổ stale theo contract. Cũng cần quản lý lifecycle của floor; đừng `DEL` toàn hash làm old loader ghi lại khi đang in-flight.

### 11.5. Redis Cluster, pipelining và multi-key

Khi warm hàng nghìn keys, batching/pipelining có thể giảm RTT nhưng:

- Không đồng nghĩa một batch là atomic transaction.
- Batch lớn có thể tăng Redis input/output buffers, memory và p99; đặt max bytes/keys per batch.
- Trong Redis Cluster, keys ở nhiều hash slots/shards có thể cần tách pipelines; Lua multi-key yêu cầu keys cùng slot.
- Một hash tag như `{tenant42}` ép nhiều keys cùng slot có thể tạo hot shard; cân nhắc phân bố workload.
- Redis replica read có thể lag; cache write/epoch protocol phải dùng source đáng tin.
- Nếu Redis `maxmemory` gần giới hạn, prewarm nhiều keys mới có thể evict hot existing keys; **dừng warmup** khi memory/eviction guard kích hoạt.

### 11.6. Không warm Redis bằng cách RESTORE snapshot thiếu xác minh

Một dump cũ có thể chứa session data, stale authorization, serializer/schema khác, keys của tenant đã xóa hoặc epoch trước migration. Nếu dùng restore/seed, xác minh nguồn gốc, data classification, expiry, schema version, tenant scope, encryption/access controls và revision/freshness. Đừng coi Redis warmup như cơ hội copy toàn bộ bộ nhớ cache từ production vùng khác mà không có quyền và compliance review.

## 12. Caffeine L1 và Spring Cache: warm đúng pod mà không tạo DB storm

### 12.1. Caffeine là cache local

~~~java
// CatalogL1Config.java — Java 17, Spring Boot.
package example.warmup;

import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class CatalogL1Config {
    @Bean
    public Cache<String, WarmValue> catalogCardL1() {
        return Caffeine.newBuilder()
                .maximumSize(10_000)
                .expireAfterWrite(Duration.ofSeconds(45))
                .recordStats()
                .build();
    }
}
~~~

`maximumSize=10000` không bảo đảm một ngưỡng RAM cố định vì value size khác nhau; nếu data size biến thiên mạnh cần `maximumWeight`/`weigher` và profiling. Caffeine L1 không truyền entries từ pod mới sang pod khác; mỗi pod cần một chiến lược warm/traffic riêng.

### 12.2. Warm L1 bằng Redis L2, không tự động gọi DB khi L2 miss

~~~java
// WarmL2Reader.java
package example.warmup;

import java.util.Optional;

public interface WarmL2Reader {
    // Phân biệt MISS với lỗi Redis ở implementation.
    Optional<WarmValue> lookup(WarmCandidate candidate);
}
~~~

~~~java
// PodL1Warmer.java
package example.warmup;

import com.github.benmanes.caffeine.cache.Cache;

public final class PodL1Warmer {
    private final Cache<String, WarmValue> local;
    private final WarmL2Reader redis;
    private final WarmupPorts.Authority authority;
    private final WarmupValidator validator;

    public PodL1Warmer(
            Cache<String, WarmValue> local,
            WarmL2Reader redis,
            WarmupPorts.Authority authority,
            WarmupValidator validator) {
        this.local = local;
        this.redis = redis;
        this.authority = authority;
        this.validator = validator;
    }

    public boolean warmFromRedis(WarmCandidate candidate) {
        long currentEpoch =
                authority.currentEpoch(candidate.tenantId());
        if (currentEpoch != candidate.datasetEpoch()) {
            return false;
        }
        var found = redis.lookup(candidate);
        if (found.isEmpty()) {
            // Quan trọng: không fallback ngầm vào DB tại đây.
            return false;
        }
        WarmValue value = found.get();
        if (!validator.usable(candidate, value,
                authority.currentEpoch(candidate.tenantId()))) {
            return false;
        }
        local.put(warmKey(candidate), value);
        return true;
    }

    private String warmKey(WarmCandidate c) {
        return "catalog:v4:t" + c.tenantId()
                + ":l" + c.locale()
                + ":e" + c.datasetEpoch()
                + ":p" + c.entityId();
    }
}
~~~

**Giới hạn minh họa:** key builder ở ví dụ dùng simple components, chỉ phù hợp nếu `locale` và IDs đã được normalize/validate từ manifest; production nên tái dùng **cùng CacheKeyFactory** với service đọc. Hai lần lấy epoch trong Java **không bảo đảm atomic** nếu writer đổi epoch trước local.put; reader thực cần kiểm tra minEpoch/entry revision theo hợp đồng trước khi trả hit. Nếu `authority.currentEpoch` gọi DB, việc gọi nó cho mỗi candidate vẫn là tải nguồn cần quota — nên lấy epoch canonical theo batch/manifest hoặc metadata service đáng tin và recheck tại điểm read. Redis GET timeout là lỗi có metrics, **không mặc định** nạp DB từ mọi pod.

### 12.3. Không dùng @Cacheable để prewarm mù

~~~java
// Anti-pattern minh họa:
for (Long id : allIds) {
    productService.cachedProduct(id); // có thể @Cacheable
}
~~~

Điều này chỉ tạo cache hits nếu lời gọi đi qua đúng Spring proxy/cache manager và cache key/condition; nó có thể gọi DB hàng loạt khi miss, có self-invocation bypass AOP, thiếu tenant scope và không có global source rate limit. Với prewarm chủ động, tốt hơn là dùng **warmer service riêng** có admission, source port rõ ràng, transactional read policy và cache writer kiểm tra version.

### 12.4. Spring CaffeineCacheManager ví dụ

~~~java
// SpringLocalCacheManager.java
package example.warmup;

import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;
import org.springframework.cache.CacheManager;
import org.springframework.cache.caffeine.CaffeineCacheManager;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class SpringLocalCacheManager {
    @Bean(name = "catalogCaffeineManager")
    public CacheManager manager() {
        CaffeineCacheManager manager =
                new CaffeineCacheManager("publicCatalogV4");
        manager.setCaffeine(Caffeine.newBuilder()
                .maximumSize(10_000)
                .expireAfterWrite(Duration.ofSeconds(45))
                .recordStats());
        return manager;
    }
}
~~~

`Spring CacheManager` và native `Caffeine Cache` ở các ví dụ trên là **hai cách trình bày**, không được tự giả chúng dùng chung một underlying cache instance nếu cấu hình cả hai beans. Trong ứng dụng thật, chọn cấu hình provider/manager thống nhất, hoặc lấy native cache từ Spring `CaffeineCache.getNativeCache()` khi cần; bảo đảm warmup writes đi vào **chính cache mà `@Cacheable` reader sử dụng**. Prewarm vào nhầm manager/region không giúp giảm miss.

### 12.5. Spring @Cacheable(sync=true) không giải quyết mọi warmup race

`@Cacheable(sync=true)` có thể đồng bộ load cùng key tùy provider, giúp giảm hot-key stampede trong một JVM. Nhưng nó không làm nhiều pods chia sẻ L1, không tự giới hạn source QPS toàn cụm và không tạo transactional consistency với DB writer. Kiểm thử provider/version, đặc biệt đường `Cache.get(key, Callable)`, loader exception handling và cache error fallback.

### 12.6. Readiness và lifecycle hooks của Spring

`@PostConstruct` chạy quá sớm cho công việc remote dài, không phù hợp nạp full cache. Có thể phát warmup sau `ApplicationReadyEvent` **nếu deployment traffic gate vẫn giữ pod ở canary/quota thích hợp**; nhưng Spring Boot có thể đã đánh dấu readiness khi sự kiện ready phát, nên hook này **không tự ngăn traffic**. Nếu muốn chặn traffic tới khi đạt một cohort, cần readiness state machine/application availability integration rõ và kế hoạch timeout/degrade; không buộc mọi key phải nạp trước khi pod ready.

### 12.7. L1 warming và autoscaling

Nếu HPA tăng 10 → 40 pods, 30 pod mới mỗi pod warm 1.000 L1 keys = 30.000 Redis GETs. Nếu Redis L2 đã warm, đây chủ yếu là Redis load; nếu L2 misses → 30.000 DB calls là sự cố. Dùng per-pod L1 warm quotas, stagger startup/jitter, sample 50–200 hot keys thay vì full 1.000 khi cần, và chỉ tăng traffic theo source/Redis headroom.

## 13. TTL jitter, eviction và revision consistency trong warmup

### 13.1. Tại sao TTL đồng loạt gây làn sóng thứ hai?

Giả sử coordinator warm 60.000 keys trong 10 giây, tất cả `EX 60`. Khoảng 60 giây sau, nhiều keys hết hạn đồng loạt và source nhận wave mới khi user traffic vẫn cao. Dù warmup ban đầu không làm DB overload, **expiry burst** có thể xóa lợi ích ngay sau khi tăng lưu lượng.

~~~text
12:00:00  60.000 keys được put với TTL 60s
12:01:00  Keys đồng loạt hết hạn
12:01:01  Thousands of GET MISS + source reload
12:01:02  Hikari pool pending; p99 spike
~~~

### 13.2. Jitter có giới hạn, không làm vượt freshness contract

Một kỹ thuật đơn giản: chọn TTL ngẫu nhiên trong khoảng `baseTTL ± jitter`, **nhưng upper bound không được vượt hard maximum age** mà business đã duyệt. Nếu policy cho phép dữ liệu cũ tối đa 60s từ source snapshot, không tự lấy TTL random 50–70s từ thời điểm cache PUT: TTL 70s có thể vượt 60s, đặc biệt nếu snapshot đã 20s tuổi khi warm.

~~~java
// TtlPolicy.java
package example.warmup;

import java.time.Duration;
import java.util.concurrent.ThreadLocalRandom;

public final class TtlPolicy {
    public static Duration ttlWithJitter(
            Duration base, Duration maxAllowed) {
        if (base.isNegative() || base.isZero()
                || maxAllowed.isNegative() || maxAllowed.isZero()) {
            throw new IllegalArgumentException("Invalid TTL");
        }
        // Chỉ rút ngắn base TTL 0..20%, không kéo dài quá base.
        long baseMillis = Math.min(
                base.toMillis(), maxAllowed.toMillis());
        if (baseMillis < 2) {
            return Duration.ofMillis(1);
        }
        long minMillis = Math.max(1L,
                baseMillis - baseMillis / 5);
        long selectedMillis = ThreadLocalRandom.current()
                .nextLong(minMillis, baseMillis + 1);
        return Duration.ofMillis(selectedMillis);
    }
}
~~~

Ví dụ này chỉ tạo **độ dài TTL cache** trong `[0.8×base, base]`, không tự trừ source snapshot age. Trong code thật:

~~~text
remainingFreshness = businessHardAge - (now - sourceAsOf)
effectiveTTL = min(jitteredTTL, remainingFreshness)
if effectiveTTL <= 0: SKIP cache fill
~~~

Không tạo `EX 0` khi còn ≤0; xử lý skip rõ. Khi keys có TTL ngắn, cache sẽ miss sớm hơn; source headroom và proactive refresh cần thiết kế đủ.

### 13.3. Eviction churn khi warm quá nhiều

Nếu Redis đã ở 90% `maxmemory` và warm thêm keys chưa từng được đọc, Redis có thể evict hot entries, làm hit ratio giảm. Caffeine `maximumSize`/`maximumWeight` cũng có thể loại hot entries do warmup traffic; nên có admission theo reuse/cost, per-tier capacity và stop khi eviction rate/RSS/GC bắt đầu xấu.

**Không nên** cố đạt 100% cache occupancy. Dung lượng trống có giá trị để ứng dụng hấp thụ thay đổi working set, rollout/epoch mới và burst refresh.

### 13.4. Warmup không thay thế invalidation sau DB COMMIT

~~~text
Warm task reads product rev41, pauses.
Writer DB COMMIT rev42, advances epoch/fence.
Warm task resumes with rev41.
~~~

Nếu warm task chỉ `SET key=rev41`, nó có thể phục hồi dữ liệu cũ sau invalidation. Warmup phải dùng **cùng revision/epoch/CAS guard** với foreground cache loader, không được đặc quyền bỏ validation vì là “background maintenance”. Test race này bằng latch trước cache PUT.

### 13.5. Negative cache và “không thấy sản phẩm”

Warmup với một manifest chứa ID không tồn tại không nên cache `NotFound` từ DB timeout/replica lag. Negative cache cần typed authoritative NotFound, admission/TTL khác và invalidation khi CREATE; với hot cohort theo curated products, thường **loại Missing candidates ra khỏi warmup** và báo manifest drift.

### 13.6. Tính nhất quán của danh sách/truy vấn

Warm query `ACTIVE, sort=price, page0` tại dataset epoch418, rồi một product mới gia nhập filter ở epoch419. Chỉ xóa cache theo product ID không đủ cho query membership; cached query của epoch418 không được dùng cho reader epoch419 theo freshness contract. Warm list/query cần đúng dataset generation, scope filters, count/page/sort và invalidation graph.

### 13.7. Old namespace cleanup cần an toàn

Versioned keys giúp old loader không điền vào current namespace, nhưng làm nhiều epochs cùng tồn tại. Giữ TTL/cleanup theo safe retention, không `FLUSHALL` để dọn một namespace. Khi rollback app version, old namespace có thể vẫn hữu ích nhưng chỉ được dùng nếu data/schema/security contract còn hợp lệ. Đo old/new generations memory và source QPS khi switch.

## 14. Điều phối nhiều pod, canary, failover và khôi phục sau cold cache

### 14.1. Một manifest, một kế hoạch toàn vùng

Rolling deployment có thể tăng từ 10 đến 40 pods; nạp Redis L2 nên có **một kế hoạch toàn vùng**, không có 40 job độc lập cùng scan nguồn. Nếu cần nhiều workers, phân chia candidates không trùng và dùng global quota, thay vì nhân quota mỗi worker.

~~~text
Regional coordinator:
  - verifies warmupId, schema, epoch, tenant/projection scope
  - partitions hot-key manifest into bounded batches
  - grants global source QPS/concurrency budget
  - stores validated checkpoint + rejection reasons

Pod-specific warmer:
  - reads a small L1 cohort from Redis L2
  - has local heap and Redis GET budget
  - never bypasses source admission when Redis misses
  - reports readiness/coverage by pod
~~~

### 14.2. Leader election không đủ nếu không có fencing

~~~text
Leader A owns warmup lease, begins DB reads.
Network partition prevents A from renewing lease.
Leader B takes over and begins same candidates.
Leader A still has in-flight reads and cache writes.
=> Source QPS multiplied; stale epoch could be filled late.
~~~

Khi thay leader, phải có job identity/manifest dedup, **fencing token** được cache writer kiểm tra và global source limit không chỉ dựa vào leader-local semaphore. Một lease hết hạn không làm các thread trên leader A dừng ngay. Nếu không xây distributed fencing, có thể chọn mô hình đơn giản: một job orchestrated bên ngoài, chạy ở worker được kiểm soát với readback/checkpoint rõ.

### 14.3. Redis vừa failover: xử lý ba trạng thái

| Giai đoạn | Redis | Nguồn | Chiến lược |
| --- | --- | --- | --- |
| Redis unavailable | GET/PUT timeout | Có thể đang bị dồn tải | Source limiter, L1 last-known-good hợp lệ, reject/degrade khi hết budget |
| Redis healthy nhưng cold | GET/PUT thành công, miss cao | Vẫn nguy cơ quá tải | Warm hot cohort có pacing, giữ source admission |
| Redis đã warm đủ | Hot hit cải thiện, miss giảm | Có headroom | Nâng traffic theo canary gate, theo dõi TTL wave |

Không hạ cache breaker **và** tắt source limiter ngay khi Redis `PING` trả lời. Redis L2 trống vẫn có thể tạo stampede giống outage.

### 14.4. Control plane cũng có thể bị lỗi

- Không cho unlimited DB reads chỉ vì không lấy được global token.
- Dừng/pause background warmup; foreground vẫn qua rate/concurrency bound bảo thủ.
- Không chấp nhận epoch/tenant/schema chưa xác minh để warm.
- Nếu cache L2/metadata không thể xác minh, tránh nạp value vào namespace mặc định hoặc trả stale cho quyết định nhạy.
- Giữ metrics và incident signals độc lập trong mức có thể, không chỉ phụ thuộc Redis đang lỗi.

### 14.5. Thêm pod không tự giải quyết nghẽn DB

HPA tăng replicas có thể khiến tổng Redis connections, Caffeine memory và warmup jobs tăng; database primary vẫn cùng CPU/IOPS. Tính `maxHpaReplicas × perPodJDBCMaxPoolSize` và `maxHpaReplicas × perPodSourceLimit` trước rollout. Mỗi pod warm 10 reads/s, 50 pods đã có thể tạo 500 reads/s nếu không điều phối.

### 14.6. Quyền của warmup worker phải tối thiểu

- Chỉ đọc sources/projections được phê duyệt, không có quyền sửa business data hay đọc toàn bộ tenants.
- Không dùng service token superuser để lấp shared cache bằng dữ liệu người dùng riêng tư.
- Xác nhận tenant/visibility/scope trước source read **và** cache fill.
- Dùng Redis ACL hạn chế prefix/commands nếu cần; không cấp `FLUSHALL`/`KEYS *` cho runner.
- Không đưa raw PII, tokens, auth decisions, email hoặc full SQL query vào manifest/log/metric labels.
- Có purge/rollback đúng sau revoke; không warm lại entry thuộc nguồn đã bị thu hồi.

### 14.7. Warmup cần kiểm chứng read path thật

Đừng chỉ đếm Redis SET thành công. Sau mỗi cohort, sample read bằng **cùng cache-key factory và serializer của API**:

~~~text
Manifest candidate → canonical key từ real reader
                   → Redis L2 GET → decode DTO schema v4
                   → validate tenant+locale+epoch+source age
                   → optional L1 Caffeine fill → API response
~~~

Nếu warmup ghi 10.000 values vào `product-v4:*` nhưng API đọc `catalog-v4:*`, warmup báo “100% viết thành công” mà hit vẫn 0. Đọc lại một mẫu với size giới hạn là một phần của **usable coverage**.

### 14.8. Warmup trước sự kiện theo lịch

Với campaign bắt đầu lúc 10:00, warm product lúc 08:00 với TTL 30 phút khiến đến 10:00 entry đã hết hạn. Warm sau 09:59 khi nguồn cần 5 phút thì không kịp. Lập lịch theo **source cost, TTL/hard age, tốc độ warm và thời điểm traffic**, có thể refresh cohort ngay trước sự kiện với rate/TTL jitter. Inventory/price final vẫn cần authority.

## 15. Metrics: làm sao biết đã đủ nóng để tăng lưu lượng?

### 15.1. Tách submit, write và entry dùng được

| Metric đề xuất | Mục đích | Vì sao không được gộp |
| --- | --- | --- |
| `warmup.candidates.total` | Tổng keys đã duyệt | Không phải số tasks được submit |
| `warmup.tasks.started` | Work đã bắt đầu | Không có nghĩa nguồn đọc thành công |
| `warmup.source.reads` | Lượt nguồn thật sự được gọi | Thấy retry amplification |
| `warmup.source.errors` | Timeout/NotFound/permission issues | Phân biệt lỗi nguồn và manifest drift |
| `warmup.cache.put.accepted` | Cache writer nhận fill | Chưa chứng minh usable khi API đọc |
| `warmup.cache.put.rejected_stale` | Từ chối dưới epoch/revision | Dấu hiệu guard hoạt động |
| `warmup.cache.put.failed` | Redis noeviction/timeout/serialization | Cần stop/repair |
| `warmup.readback.usable` | Sample keys đọc đúng schema/epoch/scope | Chứng minh một phần coverage |
| `warmup.tasks.deferred` | Quota nguồn/Redis đã hết | Không được coi completed |
| `warmup.tasks.retried` | Attempts/candidate | Đo tác động retries |
| `warmup.queue.depth`/`oldest.age` | Backlog và tuổi công việc | Queue sâu có thể làm task obsolete |
| `warmup.active.workers` | Work đang chạy | Theo dõi concurrency thực |

Đây là **custom metrics gợi ý**, không phải series mặc định của Spring Cache/Redis. Số source reads cần đếm ở source adapter/bulkhead, không chỉ `WarmupTask.warm()` calls.

### 15.2. Metrics ngoài warmup

| Hệ thống | Tín hiệu | Quyết định traffic gate |
| --- | --- | --- |
| API | p95/p99, 5xx/429, degraded responses | Không tăng khi SLO bị vi phạm |
| Redis | GET/PUT p99, errors, miss rate, used/RSS, eviction | Không warm nếu Redis overloaded/churn |
| Caffeine | Estimated size, hit/miss, JVM heap/GC | Không ép mọi pod nạp đến OOM |
| Hikari/DB | Active/pending, source QPS, p99/CPU/locks | Dừng warmup nếu source near limit |
| CDC/invalidation | Source→applied lag, revision gap, replay errors | Không coi entry đủ mới khi pipeline lag |
| Deployment | Ready pods, canary traffic %, HPA replicas, crashes | Điều tiết pods và tổng loads |
| Business | Read-your-writes failures, stale violations, auth policy errors | Hủy ramp dù hit ratio cao |

### 15.3. Uptime, submitted, written, usable là bốn khái niệm

~~~text
warmup_submission_ratio = submitted / candidates
warmup_written_ratio    = cachePutAccepted / candidates
warmup_usable_ratio     = validatedReadable / candidates
real_hot_hit_ratio      = requestHitsForHotCohort / requestsForHotCohort
~~~

`warmup_usable_ratio` có thể dựa vào sample hoặc full check, phải ghi sample size và confidence. `real_hot_hit_ratio` chỉ có ý nghĩa sau traffic đại diện; synthetic warmup GETs có thể làm hit ratio đẹp giả.

### 15.4. PromQL mẫu: xác minh series ở exporter

~~~promql
# Source read attempts do warmup tạo trong 5 phút.
sum(rate(app_warmup_source_reads_total[5m]))

# Redis cache put failures do warmup.
sum(rate(app_warmup_cache_put_failed_total[5m]))

# Hikari pending connections theo pool.
max by (pool) (hikaricp_connections_pending)

# HTTP latency p99 khi histogram được bật.
histogram_quantile(
  0.99,
  sum by (le) (rate(http_server_requests_seconds_bucket[5m]))
)
~~~

Đây là ví dụ, không bảo đảm tên series/hậu tố luôn đúng ở mọi version Micrometer/Prometheus. Xem `/actuator/metrics`, `/actuator/prometheus` và exported histograms; khi histogram không bật, không thể tính p99 như trên từ một counter. Không gắn raw cache key/productId/tenantId tùy ý vào metric labels vì sẽ tạo cardinality explosion.

### 15.5. Điều kiện cảnh báo kết hợp

~~~text
WARN:
  Redis RSS tiến sát cgroup memory limit.
  Warmup deferred tăng, backlog oldest age lớn.
  Hikari pending xuất hiện kéo dài nhiều cửa sổ.

STOP RAMP:
  Source QPS/p99 vượt safe threshold đã đo.
  Redis GET/PUT timeout hoặc eviction churn tăng mạnh.
  API p99/5xx vượt SLO ở canary.
  Freshness violation / unauthorized response xuất hiện.
  Pods có GC pause/OOM/restarts bất thường.

RESUME:
  Tín hiệu ổn định qua observation window;
  source headroom còn; usable coverage đạt target;
  epoch/schema và API readback đạt.
~~~

Không dùng ngưỡng `hit ratio < 90%` làm trigger tuyệt đối: cache mới/tenant ít traffic có thể hit thấp mà vẫn đúng. Ngược lại, hit 99% nhưng authorization sai là thất bại rollout.

### 15.6. Đừng để warmup che deployment bug

Warm một tập top keys có thể làm canary nhanh, trong khi phần lớn requests sau tăng traffic thuộc cold query classes. Dashboard nên phân **warm cohort/outside cohort**, endpoint, layer, query cost, pod và region; canary phải phản ánh workload thực, không chỉ các requests vào keys vừa warm.

## 16. Kiểm thử trước rollout: warm đúng, không quá tải và không ghi stale

### 16.1. Test validator với clock cố định

~~~java
// WarmupValidatorTest.java — JUnit 5.
package example.warmup;

import static org.junit.jupiter.api.Assertions.*;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import org.junit.jupiter.api.Test;

class WarmupValidatorTest {
    private static final Instant NOW =
            Instant.parse("2026-12-05T10:00:00Z");
    private final WarmupValidator validator =
            new WarmupValidator(
                    Clock.fixed(NOW, ZoneOffset.UTC),
                    Duration.ofMinutes(5));

    @Test
    void rejectsOldSnapshotOrWrongScope() {
        WarmCandidate c = new WarmCandidate(42, 982, "vi", 418);

        WarmValue fresh = new WarmValue(
                42, 982, "vi", 418, 77,
                NOW.minusSeconds(30), "Desk");
        WarmValue stale = new WarmValue(
                42, 982, "vi", 418, 77,
                NOW.minusSeconds(600), "Desk");
        WarmValue wrongTenant = new WarmValue(
                99, 982, "vi", 418, 77,
                NOW.minusSeconds(30), "Desk");

        assertTrue(validator.usable(c, fresh, 418));
        assertFalse(validator.usable(c, stale, 418));
        assertFalse(validator.usable(c, wrongTenant, 418));
        assertFalse(validator.usable(c, fresh, 419));
    }

    @Test
    void futureTimestampIsNotConsideredFresh() {
        var c = new WarmCandidate(42, 982, "vi", 418);
        var future = new WarmValue(
                42, 982, "vi", 418, 77,
                NOW.plusSeconds(60), "Desk");
        assertFalse(validator.usable(c, future, 418));
    }
}
~~~

Test dùng `Clock.fixed` để kiểm tra đúng ranh giới hard age mà không ngủ. Nó không chứng minh source timestamp đã được DB bảo đảm hay revision monotonic; cần test provenance/serialization/source adapter riêng.

### 16.2. Test warmup không đọc nguồn nếu epoch đã đổi

~~~java
// WarmupEpochRaceTest.java — JUnit 5.
package example.warmup;

import static org.junit.jupiter.api.Assertions.*;
import java.time.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.*;
import org.junit.jupiter.api.Test;

class WarmupEpochRaceTest {
    @Test
    void dropsCandidateWhenEpochChangesDuringLoad()
            throws Exception {
        AtomicLong epoch = new AtomicLong(418);
        AtomicInteger writes = new AtomicInteger();
        CountDownLatch loaded = new CountDownLatch(1);
        CountDownLatch release = new CountDownLatch(1);
        Instant now = Instant.parse("2026-12-05T10:00:00Z");

        WarmupPorts.Authority source = new WarmupPorts.Authority() {
            @Override
            public long currentEpoch(long tenant) {
                return epoch.get();
            }
            @Override
            public WarmValue read(WarmCandidate c) {
                loaded.countDown();
                try {
                    if (!release.await(3, TimeUnit.SECONDS)) {
                        throw new IllegalStateException("Test hook timeout");
                    }
                } catch (InterruptedException e) {
                    Thread.currentThread().interrupt();
                    throw new IllegalStateException(e);
                }
                return new WarmValue(
                        c.tenantId(), c.entityId(), c.locale(),
                        418, 77, now, "Desk");
            }
        };

        WarmupPorts.CacheWriter writer = (candidate, value) -> {
            writes.incrementAndGet();
            return true;
        };

        WarmupTask warmer = new WarmupTask(
                source, writer,
                new WarmupValidator(
                        Clock.fixed(now, ZoneOffset.UTC),
                        Duration.ofMinutes(5)),
                new SourceLoadGate(1,
                        new LocalWarmupRateLimiter(1, 1)));

        ExecutorService pool = Executors.newSingleThreadExecutor();
        try {
            Future<WarmOutcome> future = pool.submit(
                    () -> warmer.warm(
                            new WarmCandidate(42, 982, "vi", 418)));
            assertTrue(loaded.await(3, TimeUnit.SECONDS));

            // Mô phỏng writer COMMIT + publish canonical epoch419.
            epoch.set(419);
            release.countDown();

            assertEquals(WarmOutcome.SKIPPED_EPOCH_CHANGED,
                    future.get(3, TimeUnit.SECONDS));
            assertEquals(0, writes.get());
        } finally {
            release.countDown();
            pool.shutdownNow();
        }
    }
}
~~~

Đây là test **một lịch có điều phối**, không dùng `Thread.sleep`. Nó chứng minh `WarmupTask` không gọi cache writer nếu epoch đổi **trước lần kiểm tra lại**. Nó **không chứng minh** cache an toàn khi epoch đổi **sau kiểm tra nhưng trước PUT**; phải test tiếp CAS/fencing tại `CacheWriter`, Redis Lua hoặc versioned namespace. Kết quả test PASS không phải giấy chứng nhận linearizability xuyên DB/Redis.

### 16.3. Test tốc độ/concurrency và queue bounded

~~~text
Given:
  Source safe budget: 20 reads/s, 4 concurrent.
  Warmup coordinator queue capacity: 200 tasks.
  10.000 manifest candidates, 20 worker pods.

When:
  All pods become ready and manifest is released.

Then:
  - Aggregate DB read attempts by warmup stay in global budget.
  - Per-source query classes respect concurrency limit.
  - Warm queue cannot grow beyond configured bound.
  - Deferred tasks are retried with pacing, not all at once.
  - Foreground checkout retains reserved connections/headroom.
  - Warmup can be paused without losing business writes.
~~~

Đừng chỉ assert `Semaphore.availablePermits() >= 0`; đó là tính chất nội bộ, không phản ánh DB query attempts khi driver/gateway retry. Theo dõi source QPS/thời gian chờ connection và queue oldest age ở **tổng cụm**. Nếu global limiter phụ thuộc Redis đang outage, test failure policy của limiter.

### 16.4. Kiểm thử Redis và serializer readback trong môi trường tích hợp

Với Redis Testcontainers/server test, tạo:

~~~text
1. WARM candidate product982 epoch418 vào cache với TTL.
2. GET qua API CacheKeyFactory và codec production.
3. ASSERT tenant/locale/schema/epoch/value revision đúng.
4. Advance epoch419; old warm task cố ghi rev của epoch418.
5. ASSERT current namespace epoch419 không bị lấp bằng value cũ.
6. Redis noeviction / command timeout -> warm deferred/failed,
   source read retry không vượt budget.
7. Redis failover/cold keyspace -> traffic gate không bỏ source quota.
~~~

Đừng dùng một test chỉ gọi `StringRedisTemplate.opsForValue().set` rồi đọc lại chính cùng key do test tạo — điều đó không chứng minh **Spring Cache reader** dùng đúng region/serializer. Test qua API method và Spring proxy thực, khi ứng dụng có nhiều cache managers.

### 16.5. Test cold start nhiều pod

| Fault/thay đổi | Kỳ vọng |
| --- | --- |
| 40 pods start cùng lúc, Redis đã warm | L1 warm lấy từ L2 với Redis GET bound; không nhân DB loads |
| Redis L2 cold và source healthy | Coordinator warm top cohort trong quota; pods không tự fallback full list |
| Redis unavailable 30 giây | Pause warmup, giữ source admission; không unlimited DB fallback |
| HPA tăng từ 10 → 50 | Tổng source warmup QPS không nhân theo số pods |
| Cache region schema đổi v3 → v4 | Reader v4 đọc đúng v4; v3 không được deserialize nhầm |
| DB read replica lag | Value dưới minimum revision bị reject; không cache dưới epoch mới |
| Redis memory sắp đầy | Stop PUT/prewarm khi eviction/RSS alarm; không evict hot cohort hàng loạt |
| Event invalidation lag | Warmup không tuyên bố freshness nếu epoch/source watermark chưa đạt |
| Rollback release | Old namespace/schema chỉ dùng nếu còn hợp lệ; rollback không gây mass DB miss |
| Source p99 tăng đột biến | Giảm/pause warmup, giữ critical foreground budgets |

### 16.6. Test TTL wave sau rollout

Không chỉ đo 30 giây đầu: chạy load test qua ít nhất một (hoặc nhiều) chu kỳ TTL/refresh của cohort đang warm. Kiểm tra expired keys rate, Redis/DB QPS, Hikari pending, p99 và Caffeine GC. Với deterministic unit test, dùng fake ticker/clock để kiểm tra policy; với Redis real TTL, đo thời gian server thực và có observation window. Nếu keys expiry đồng loạt, điều chỉnh jitter hoặc warm pacing theo business hard age.

### 16.7. Test cold queries ngoài manifest

Một cohort 10.000 sản phẩm có thể đạt 100% usable coverage, nhưng 10% requests canary đến từ free-text search, deep pages và tenants không được warm. Test **hot và wide-key traffic** riêng: nguồn vẫn phải có admission, negative-cache policy và load shedding. Warmup không bao giờ bảo đảm mọi API request đều hit.

### 16.8. Không để test tạo hậu quả ngoài sandbox

Kiểm thử Redis `FLUSHALL`, force failover, stop network hoặc DB query overload chỉ nên làm trong môi trường test đã được phép và có isolation; không gây gián đoạn production/shared Redis. Với production canary, dùng source/traffic budget đã duyệt, cleanup theo namespace được sở hữu và có rollback operator phê duyệt.

## 17. Runbook triển khai làm nóng có kiểm soát

Đây là quy trình thao tác mẫu cho on-call và release owner. Cần điền threshold, chủ sở hữu, cache regions, vùng triển khai và công cụ orchestration theo hệ thống thật; không coi ví dụ như lệnh tự động áp dụng production.

### 17.1. Trước giờ rollout

1. **Định danh:** mã rollout/warmup ID, schema version, target layer/region, tenant scope và candidate manifest đã duyệt.
2. **Xác minh bảo mật:** permissions đọc nguồn và ghi cache tối thiểu, không có raw PII/tokens trong manifest; auth/canonical key contract đã có test.
3. **Chốt freshness:** source revision/epoch/generation, hard age, invalidation/outbox coverage, dữ liệu nào cấm stale.
4. **Đo headroom:** Redis used/RSS/maxmemory/evictions, Caffeine heap/GC, Hikari active/pending, DB QPS/p99, source query classes và critical write demand.
5. **Chốt warmup quotas:** source QPS/concurrency toàn vùng, Redis GET/PUT bytes/s, max tasks/queue, batch size, maximum candidates, retry budget.
6. **Chốt traffic gates:** bước canary, thời gian quan sát, SLO p95/p99, alert thresholds và người có quyền rollback.
7. **Chuẩn bị rollback:** giữ namespace/keys cũ đúng retention nếu vẫn hợp lệ, tránh xóa sạch dự phòng; soạn kế hoạch warm-back trong quota.

### 17.2. P0 — Kiểm tra dependency và readiness

~~~text
Check Redis:
  command RTT/error rate, memory headroom, keyspace cold/hot.

Check DB:
  query p95/p99, Hikari pool, CPU/IOPS, replication lag.

Check app:
  schema+codec version, cache manager names, key factory,
  auth/tenant scope, source epoch/watermark, canary route.

STOP nếu:
  security/correctness policy conflict, source near saturation,
  Redis unsafe to fill, invalid manifest hoặc thiếu metrics.
~~~

### 17.3. P1 — Nạp Redis L2 hot cohort

- Chạy **một coordinator có fencing** cho vùng cần warm.
- Đặt admission budgets trước khi submit candidates.
- Nạp theo priority: core public cards/categories trước, optional query variants sau.
- Kiểm tra value bytes, source provenance, epoch/revision và TTL/hard-age trước CAS/PUT.
- Ghi accepted/rejected/retried/failed counts, source attempts và Redis PUT errors.
- Sample readback qua application key factory/codec.
- Dừng nếu Redis eviction tăng hoặc DB Hikari pending tiến vào nguy hiểm.

### 17.4. P2 — Warm Caffeine L1 trên pod mới

Mỗi pod chọn **cohort nhỏ** theo manifest, dùng Redis L2 làm nguồn ưu tiên. Đo Redis GET load tổng, Caffeine estimatedSize/heap/GC theo pod. Nếu L2 miss, **không ném tất cả keys vào DB**; ghi skip/deferred để coordinator L2 xử lý. Pod có thể nhận canary nhỏ nếu API miss path được bảo vệ, không phải chờ toàn dataset.

### 17.5. P3 — Canary có quan sát

~~~text
Canary illustrative target: 1% traffic.

Observation window covers:
  - peak request/service latency behavior
  - Redis GET/PUT throughput/latency/errors
  - DB source QPS and Hikari pending
  - L1 heap/GC and per-pod eviction
  - CDC/invalidation lag and revision-gated correctness
  - warm cohort vs outside-cohort hit/miss

Gate result:
  PASS -> next traffic step
  HOLD -> keep canary; lower warm rate/repair
  FAIL -> halt ramp, shift traffic safely / rollback
~~~

**Không** dùng một HTTP 200 synthetic endpoint làm đại diện cho checkout, search, report, catalog và auth. Canary workload phải bao gồm routes có nguồn đắt, tenant variants và cache miss path, không chỉ những hot keys đã được prewarm.

### 17.6. P4 — Tăng lưu lượng theo nấc

Một lịch minh họa `1% → 5% → 15% → 35% → 60% → 100%` chỉ hợp lệ nếu mỗi nấc qua gates đã duyệt. Khi nâng traffic:

- Recalculate foreground source consumption và **giảm warmup quota** nếu cần.
- Monitor miss ratio theo cohort, DB pool, Redis RSS/eviction, p99 và errors.
- Theo dõi timeout/retries không làm nhân source QPS.
- Không tăng replica count/pod traffic đồng thời với xóa cache region và TTL migration nếu có thể tách các thay đổi.
- Quan sát đủ lâu để có thể thấy TTL wave, refresh queue và CDC lag.
- Có thể **giữ traffic ở một nấc** nếu warmup usable coverage chậm nhưng nguồn vẫn ổn, thay vì bắt đầu full prewarm vô hạn.

### 17.7. P5 — Sau khi lên full traffic

Đo post-ramp 1–2 TTL/refresh cycles hoặc cửa sổ phù hợp, kiểm tra source QPS quay về vùng baseline. Dừng/coalesce warmup jobs còn thừa để foreground cache tự điều chỉnh working set; **không ép cache phải nạp mọi candidate** nếu nhu cầu thực không có. Dọn old namespaces theo policy có pacing, xác nhận rollback window đã hết và không có L1 stale pods/CDC backlog.

### 17.8. Khi gặp lỗi trong bất kỳ pha nào

| Triệu chứng | Hành động đầu tiên | Điều không nên làm |
| --- | --- | --- |
| Redis GET timeout | Pause warmup, kiểm tra Redis/server/client/pool | Fallback toàn bộ requests vào DB |
| Redis noeviction/PUT errors | Ngừng cache fills, kiểm tra capacity/TTL | Retry SET vô hạn |
| Redis eviction churn | Giảm admission, ưu tiên hot cohort, kiểm tra maxmemory | Warm thêm toàn bộ dataset |
| Hikari pending tăng | Dừng/giảm nguồn background, bảo vệ writes | Tăng connection pool trên mọi pod |
| DB p99/CPU cao | Giảm source rate/concurrency, load shedding | Thêm hàng đợi task vô hạn |
| Freshness violations | Stop ramp, reject stale fill, kiểm tra epoch/replica/CDC | “Reset cachedAt” để làm value mới |
| Pods GC/OOM | Giảm L1 cohort/value weight, rollback pod traffic | Ép Caffeine đầy hơn |
| Key schema mismatch | Sửa factory/codec/namespace; purge có chọn lọc | Serve old value với new schema |
| CDC lag lớn | Kiểm tra commit/applied revisions, replay, readiness | Cho phép sensitive action dùng stale |
| Canary SLO fail | Giữ/hạ traffic, rollback có quota | Tăng lên 100% vì warmup job đã báo done |

### 17.9. Hủy warmup vẫn phải an toàn

Khi abort:

1. Ngừng **submit** work mới.
2. Hủy queued tasks obsolete, tránh chạy mãi sau deadline.
3. Giới hạn in-flight source queries và chờ/quan sát completion/cancellation; `Future.cancel` không luôn hủy JDBC query.
4. Giữ các entries **hợp lệ** đã warm nếu không có lý do purge security/correctness; không `FLUSHALL` tự động.
5. Ghi checkpoint/outcomes; một lần resume không nên re-read mọi keys đã usable.
6. Xác minh foreground source admission và traffic route vẫn bảo vệ DB sau khi background jobs dừng.

### 17.10. Hậu kiểm

Lưu lại manifest version, source budgets, actual source QPS, Redis GET/PUT/p99, Caffeine heap/GC, warmup outcomes, usable coverage, canary progression, traffic-related errors, stale violations và rollback/drain time. Đánh giá **cold-start miss penalty**, **chi phí warm** và **giá trị tái sử dụng thực**; nếu prewarm 50.000 keys nhưng chỉ 500 keys được đọc, cần thu nhỏ manifest lần sau.

## 18. Các anti-pattern vận hành và cách sửa

| Anti-pattern | Hậu quả | Cách làm tốt hơn |
| --- | --- | --- |
| `@PostConstruct` quét full DB trên mọi pod | Startup storm, DB pool cạn, readiness treo | Coordinator L2 + per-pod L1 cohort nhỏ |
| Redis PING OK → cho 100% traffic | Keyspace cold, source MISS hàng loạt | Dùng hot coverage/readback + source headroom gate |
| Warm mọi key tìm thấy bằng `KEYS *` | Redis CPU cao, cache pollution, stale generations | Curated manifest có budget và scope |
| Token bucket đặt **mỗi pod** theo budget global | Tổng QPS nhân số replicas | Global admission/fencing hoặc local quota theo max pods |
| Warmup dùng Redis limiter cùng Redis đang outage | Limiter hỏng → allow all hoặc deadlock | Fallback conservative/independent control plane |
| Lưu vào cache ngay khi source SELECT xong | Old loader ghi lại sau DB COMMIT/invalidate | Epoch/monotonic revision CAS/fence |
| Chỉ dùng `SET NX` để “chống ghi cũ” | Fresh key nhưng value stale từ replica vẫn được nhận | Validate source provenance/revision |
| Đặt `cachedAt=now` cho snapshot cũ | Giả tạo freshness | Dùng sourceAsOf/revision, hard age |
| TTL cố định và warm cùng lúc | Expiry burst sau một chu kỳ TTL | Jitter có giới hạn, paced warm |
| Tăng source worker count để queue ngắn | Chuyển backlog sang Hikari/DB | Concurrency bound, priority, source rate budget |
| Mỗi pod warm L1 bằng repository trực tiếp | Source QPS nhân pods | Warm L1 từ L2, skip khi L2 miss |
| Warm nhiều query ngẫu nhiên để “tăng hit” | Eviction churn và DB load | Cache admission/curated queries |
| Xóa Redis toàn vùng để xử lý warmup sai | Mất hot keys, tạo massive miss storm | Targeted epoch/namespace cleanup có pacing |
| Dùng warmup done làm traffic gate duy nhất | Schema mismatch, p99 fail hoặc DB overloaded vẫn rollout | Multi-dimensional SLO/correctness/source gates |
| Prewarm value có quyền cao hơn API reader | Rò dữ liệu giữa tenant/principal | Auth/scope validation, no shared sensitive cache |
| Rollback mà không giữ kế hoạch cache v3 | Old version cũng cold và tạo DB storm | Rollback namespace plan + bounded warm-back |
| Không giới hạn value bytes/Redis PUT throughput | RSS tăng, noeviction, p99 Redis xấu | Weight/byte limits + Redis capacity guard |
| Prewarm khi Redis nearly full | Evict hot entries hiện hữu | Reserve headroom và stop-on-eviction |
| Retry lỗi NotFound/schema vô hạn | Source không bao giờ hồi phục qua retry | Typed outcomes, max attempts + stop |
| Leader lease hết hạn nhưng stale worker vẫn ghi | Double source load và late stale fills | Fencing token + CAS/epoch + in-flight monitoring |

### 18.1. Năm sai lầm có thể kết hợp thành cascade

~~~mermaid
flowchart TD
    A["Triển khai 40 pods đồng thời"] --> B["Mỗi pod prewarm 5000 keys từ DB"]
    B --> C["DB QPS x40, Hikari pending"]
    C --> D["Source latency tăng, warm jobs retry"]
    D --> E["Redis PUT tăng + keyspace phình"]
    E --> F["Eviction các hot keys"]
    F --> G["Real user GET miss, DB thêm tải"]
    G --> C
    C --> H["API p99/5xx vượt SLO"]
~~~

Khi đã có feedback loop, không thể chữa chỉ bằng tăng Redis memory hoặc số DB connections; phải **ngăn nguồn công việc mới**, giảm warmup concurrency/rate, giữ foreground headroom và điều tiết traffic canary.

### 18.2. Vì sao “đầy cache trước khi mở traffic” không phải mục tiêu?

Một cache có thể chứa rất nhiều values mà người dùng không đọc, kéo GC/eviction tăng. Nếu mục tiêu “100% manifest” quá rộng, rollout có thể kẹt khi source gặp một key lỗi. Mục tiêu hợp lý hơn là **usable hot cohort coverage đủ theo workload ưu tiên**, kèm **cold miss path vẫn an toàn**. Khi API phục vụ traffic thật, mới có thể đánh giá reuse và điều chỉnh working set.

### 18.3. Warmup đôi khi làm kết quả xấu hơn không warm

Ví dụ chiến dịch mới có 100.000 sản phẩm nhưng chỉ 100 hot products. Prewarm tất cả 100.000 mất nhiều thời gian/source QPS, đẩy hot entries cũ khỏi Redis và khiến DB nghẽn trước giờ sự kiện. Warm 100 hot products, canary và demand-driven load có quota có thể tốt hơn. **Chi phí warmup phải có ROI**: giảm nguồn reads và p99 ở traffic thực nhiều hơn chi phí nạp + eviction + memory overhead.

## 19. Tình huống thực hành: chọn cách warmup và quyết định tăng traffic

### A. Rolling deploy 30 pods, Redis vẫn có đủ hot keys

Service tăng từ 10 lên 40 pods; Redis L2 vẫn có 95% hot entries. Mỗi pod mới Caffeine L1 trống.

**Quyết định:** Ưu tiên warm L1 từ Redis với cohort nhỏ và Redis GET budget, không prewarm lại toàn bộ L2 từ DB. Stagger pod startup/traffic ramp. Theo dõi L1 heap/GC, Redis p99 và source QPS để phát hiện L2 misses ngoài dự kiến.

### B. Redis failover thành công nhưng keyspace gần rỗng

Redis trả PING, network latency thấp, nhưng phần lớn keys biến mất. HPA vừa mở thêm pods.

**Quyết định:** Giữ source limiter, không tăng 100% traffic ngay. Coordinator warm top L2 cohort từ authority trong safe QPS, pods chỉ warm L1 từ L2. Đo usable coverage và DB/Hikari/p99 trước mỗi traffic step.

### C. 20 pods cùng @PostConstruct scan database

Mỗi pod quét 10.000 product IDs tại startup, tưởng rằng local Caffeine sẽ đẩy phần lớn requests khỏi DB.

**Quyết định:** Tổng có thể 200.000 source reads cộng retry. Chuyển sang coordinator L2 có source quotas và L1 warm theo pod từ Redis; không cố warm full cache trước readiness.

### D. Làm nóng lúc 08:00, chương trình mở lúc 10:00

TTL product card là 30 phút. Warmup hoàn tất lúc 08:30, đến giờ mở bán tất cả entries đã hết hạn.

**Quyết định:** Tính ngược từ event start, hard freshness và warm throughput. Nạp cohort gần giờ bắt đầu hoặc refresh có pacing/TTL jitter trong ngân sách. Không kéo TTL vượt policy chỉ để cache còn vào giờ sự kiện.

### E. Redis memory gần maxmemory trước khi warm

Redis chiếm 93% `maxmemory`, eviction rate đang tăng. Manifest mới dự kiến thêm 500.000 keys.

**Quyết định:** Dừng/pause prewarm, tính bytes/entry, reserve memory headroom, giảm candidates hoặc dùng partition/cluster capacity mới đã được duyệt. Warm lúc này có thể evict hot data hiện hữu và làm source load tệ hơn.

### F. Top query list bị user spam random filter

Manifest tự xây từ recent query keys; một client tạo hàng trăm nghìn filter variants, khiến hot-key ranking bị polluted.

**Quyết định:** Chỉ nhận canonical/cache-eligible queries, bounded sketch và per-tenant quotas. Curate/protect hot manifest; không đưa random free-text/deep pagination vào warm job nếu không chứng minh reuse.

### G. Value có cache key epoch419 nhưng source trả epoch418

DB primary đã commit dataset epoch419, read replica chậm, loader đọc snapshot418 và cố ghi vào key mới để tăng warm coverage.

**Quyết định:** Reject fill. Đợi replica watermark trong deadline, route primary trong quota hoặc defer; không ghi outdated snapshot dưới epoch419. Đặt `sourceAsOf=now` không sửa được revision mismatch.

### H. Warm task bắt đầu trước một update sản phẩm

Task A đọc rev41; writer COMMIT rev42 và invalidate; A hoàn tất sau đó và `SET` rev41 trở lại.

**Quyết định:** Dùng versioned namespace/CAS fence **ở cache writer**, test latch after-source-read-before-put. Readback current epoch không được nhận rev41; không chỉ đặt after-commit listener rồi coi race biến mất.

### I. TTL jitter được thêm thành 60–80 giây dù hard age 60 giây

Hệ thống muốn tránh expiration đồng loạt, tăng TTL ngẫu nhiên tới 80s; giá hiển thị không được cũ quá 60s.

**Quyết định:** Chọn jitter **rút ngắn** trong hard allowance hoặc tính remainingFreshness từ sourceAsOf rồi cap effectiveTTL. Nếu business không cho stale sau 60s, không được kéo dài TTL bằng lý do performance.

### J. Spring prewarm báo 100% nhưng API cache hit 0%

Warmer ghi native Caffeine bean `productCards`, còn `@Cacheable` của API dùng Redis CacheManager tên `publicCatalogV4` với key factory khác.

**Quyết định:** Kiểm tra exact cache manager, region name, key factory, serializer và resolver của API; integration test readback qua Spring proxy. Không coi số PUT thành công là usable coverage.

### K. Canary chỉ đo các khóa đã được warm

Traffic synthetic canary chỉ gọi top 100 hot product IDs vừa được nạp; p99 thấp và hit rate 99%. Khi tăng 50% traffic, search/free-text ngoài cohort miss liên tục.

**Quyết định:** Canary phải đại diện nhiều query classes, tenants và nguồn đắt; dashboard phân warm cohort vs outside cohort. Giữ source admission cho mọi miss path, không tăng traffic chỉ dựa trên hot-cohort hit.

### L. Source đã quá tải nhưng coordinator cứ chạy đúng 100 reads/s

Ban đầu source an toàn thêm 300 reads/s; warmup sử dụng 100/s. Đột nhiên foreground traffic tăng và nguồn chỉ còn 40/s headroom.

**Quyết định:** Source budget phải thích nghi; pause hoặc hạ xuống ≤ headroom theo SLO/pending, không xem “chạy đúng config 100/s” là an toàn. Foreground/critical writes có ưu tiên.

### M. HPA tăng 10 lên 60 pods làm rate limit nhân sáu

Mỗi pod có warmup limiter 10 reads/s; ở 10 pods thành 100/s, khi mở lên 60 pods thành 600/s dù DB budget vẫn 100/s.

**Quyết định:** Local limiter không phải global quota. Coordinator duy nhất hoặc global admission/fencing; khi phải phân bổ local, dùng worst-case max replicas và trừ other sources/retries.

### N. Coordinator mất lease, hai leader cùng chạy

Leader A bị partition nên lease hết hạn, B nhận lease mới. A vẫn còn 1.000 source reads đang chạy và cache fill muộn.

**Quyết định:** Fencing token/manifest checkpoints, cache writer CAS và global source quota; stop/cancel old tasks khi A phục hồi. Không chỉ assert lease mới có owner rồi giả old leader đã ngừng mọi tác vụ.

### O. Một warm task báo “success” sau Redis PUT timeout

Redis đã nhận SET nhưng phản hồi bị mất; client timeout và retry. Tùy key policy, retry có thể kéo TTL dài hơn hoặc overwrite value mới nếu không có fence.

**Quyết định:** Phân biệt ambiguous outcome, readback/conditional put và retry idempotent theo epoch/revision. Không ghi `WARMED` chỉ vì đã gửi SET hoặc tự retry plain SET vô hạn.

### P. Warmup của phiên bản mới làm rollback bị cold

Release v4 dùng schema mới, job xóa namespace v3 ngay sau khi canary pass 1%. Một lỗi lớn buộc rollback về v3 nhưng mọi keys đã mất.

**Quyết định:** Giữ v3 data có TTL/retention phù hợp trong rollback window nếu không vi phạm security; có kế hoạch warm-back trong quota. Không giữ mãi old keys nếu tăng memory hay có thay đổi quyền.

### Q. Warm quyền truy cập từ snapshot cũ

Coordinator dùng token admin để đọc entitlement của hàng triệu users và nạp shared Redis cho “login nhanh”. Một quyền bị thu hồi sau đó nhưng old values vẫn được dùng cho approve.

**Quyết định:** Dữ liệu security-sensitive cần contract riêng, không prewarm dưới quyền superuser rồi chia sẻ thiếu principal scope. Authorization decision phải được authority/generation kiểm chứng tại action boundary; không dùng cached stale allow để bảo đảm availability.

### R. Warm product availability như một cam kết giữ hàng

L1 đã warm `available=1`. Hai khách cùng submit checkout và cả hai được chấp nhận do service dựa vào cached stock.

**Quyết định:** Cache warm chỉ phù hợp **availability hint** nếu contract cho phép. Reserve phải atomic/conditional tại nguồn inventory; source unavailable thì fail/degrade đúng policy. Hit ratio không chứng minh không oversell.

### S. Job queue rất sâu nhưng còn đủ memory

Queue capacity 100.000, chứa 20.000 tasks, completion rate 100/s. Các task cuối phải đợi nhiều phút trong khi manifest epoch thay đổi mỗi 30 giây.

**Quyết định:** Queue depth dưới capacity chưa chắc tốt. Đo oldest age, deadline, source generation và skip obsolete tasks; giảm batch/submission, tăng scheduler pacing chứ không tăng vô hạn concurrency lên DB.

### T. Readback kiểm tra value mà quên tenant scope

Warmup đọc được JSON sản phẩm theo `productId=982`, không kiểm tra tenant/locale. Ứng dụng tenant B dùng trùng key với tenant A và nhận nhầm giá riêng.

**Quyết định:** Cache-key contract phải bao gồm các chiều ảnh hưởng response/permission, validate tenant/visibility/locale trước fill và hit. Test cross-tenant isolation là điều kiện tăng traffic, không chỉ kiểm tra JSON deserialize.

### U. Dừng warmup bằng Future.cancel nhưng DB vẫn chậm

Operator hủy tasks sau khi source p99 vượt SLO; Java futures báo cancelled nhưng JDBC queries đã phát vẫn giữ connections thêm 30 giây.

**Quyết định:** Timeout/cancellation ở driver/query và source work-in-flight là chỉ số quan trọng. Không reset source permits mù chỉ vì Future cancelled; theo dõi active SQL, Hikari pending và xác minh nguồn thật sự drain trước resume.

### V. Cache warm lúc chuẩn bị mở campaign nhưng data đã bị purge

Một security incident buộc xóa dataset/tenant cũ khỏi cache, trong khi manifest của rollout trước đó vẫn đang chạy và có thể put các keys cũ.

**Quyết định:** Invalidate/revoke manifest generation, cancel workers, dùng writer fence để từ chối old tasks, kiểm tra source lineage và tenant access. Không dùng backup/restore hay warmup để hồi sinh dữ liệu đã được yêu cầu purge.

### W. TTL wave chỉ xuất hiện sau canary window

Canary chạy 20 giây, TTL hot cohort là 60 giây. Tăng full traffic, đúng phút thứ hai Redis keys đồng loạt hết hạn và DB pool bị tràn.

**Quyết định:** Chọn observation windows đủ bao quát chu kỳ TTL/refresh, đo expired keys và source QPS. Dùng jitter có hard-age cap và stagger warm; không coi canary ngắn là bằng chứng rollout ổn định.

### X. Giữ quyền cho canary dù cache thiếu nguồn cấp dữ liệu

Đội muốn pod luôn ready nên khi authority epoch provider lỗi, warmer dùng epoch 0 mặc định, nạp value dưới namespace bất kỳ và mở traffic.

**Quyết định:** Epoch không kiểm chứng phải **defer/stop**; không tự điền namespace mặc định. Foreground phải có fallback theo business contract và source budget, với sensitive reads fail closed hoặc authority path rõ. Readiness không được đạt bằng cách che giấu tính đúng đắn.

## 20. Checklist triển khai làm nóng có kiểm soát trước khi tăng lưu lượng

### 20.1. Xác định workload và dữ liệu được phép warm

- [ ] Đã định danh owner, `warmupId`, release version, region/layer, tenant/visibility scope và expected source epoch.
- [ ] Chỉ chọn hot/cache-eligible queries có reuse được đo; không dùng raw user input làm manifest.
- [ ] Đã ưu tiên keys theo frequency, source cost, bytes/value, stability và business impact.
- [ ] Có upper bound `maximumCandidates`, số variants, batch size, payload bytes và TTL/retention.
- [ ] Có quyết định rõ với public catalog, search, dashboard và sensitive auth/checkout/inventory.
- [ ] Canonical cache key/serializer/schema/projection/locale/permission scope được chia sẻ với real reader.
- [ ] Không đưa raw secrets, PII hay tenant IDs vô hạn vào logs và metric labels.

### 20.2. Ngân sách nguồn và điều phối đa pod

- [ ] Đã đo source QPS/concurrency/CPU/IOPS/locks và Hikari pool theo query class ở peak traffic.
- [ ] Có headroom cho foreground và critical writes, không dùng tất cả DB capacity cho warmup.
- [ ] Source rate, concurrency và global limits được tính theo max HPA replicas, retries và các workers khác.
- [ ] Warmup coordinator có ownership/lease **và fencing** khi cần, cùng manifest dedup/checkpoint để tránh double-load.
- [ ] Job queue và worker pool bounded; rejected/deferred tasks có metrics và retry pacing theo deadline.
- [ ] Có source query timeout và cancellation behavior được kiểm thử, không coi `Future.cancel` là hủy SQL chắc chắn.
- [ ] Khi source p99/pending tăng, warmup tự hạ rate/pause; không giữ cấu hình cứng gây overload.
- [ ] Limiter cứu nguồn không phụ thuộc duy nhất vào Redis đang outage rồi fail-open unlimited.

### 20.3. Cache L1/L2, version và TTL

- [ ] Redis L2 được warm có điều phối; L1 Caffeine per-pod lấy từ L2 trước, không nhân DB reads.
- [ ] Redis key, cache name, Spring CacheManager, serializer/codec và source schema được kiểm chứng qua API readback.
- [ ] Cached value có source revision/generation/as-of đáng tin; không reset tuổi source khi PUT.
- [ ] Epoch/minRevision validation chạy trước fill và trên reader hits; CAS/versioned key bảo vệ race khi writer commit.
- [ ] Loader đọc replica lagging không đưa rev cũ vào namespace mới hoặc trả dữ liệu sai freshness contract.
- [ ] Redis TTL/eviction và Caffeine maximumSize/maximumWeight có memory headroom theo value sizes thực.
- [ ] TTL jitter/ramp pacing không vượt business hard age tính từ source snapshot.
- [ ] Negative cache, query membership, count, sort/page và change dependencies có invalidation phù hợp.
- [ ] Old namespace retention/cleanup và rollback schema/version được tính trước khi đổi traffic.
- [ ] Redis failover hoặc cold L2 không làm tất cả pods bỏ source limiter và gọi DB.

### 20.4. Traffic ramp và điều kiện dừng

- [ ] Process readiness, warmup progress và traffic eligibility được phân biệt; không dùng hit ratio synthetic làm cổng duy nhất.
- [ ] Có lịch preflight → L2 cohort → L1 per-pod → canary → traffic steps → post-ramp.
- [ ] Mỗi step có observation window đủ bao quát source latency, TTL/refresh, CDC/invalidation lag và HPA effects.
- [ ] Gates dựa trên API p95/p99/5xx, DB QPS/Hikari pending, Redis p99/RSS/evictions, L1 heap/GC và freshness.
- [ ] Canary gồm cả traffic warm cohort và ngoài cohort; không chỉ benchmark keys vừa nạp.
- [ ] Có operator owner và stop/hold/rollback criteria rõ, cùng khả năng giảm warmup rate độc lập với traffic.
- [ ] Rollback không giả old cache namespace còn warm; có plan warm-back trong source quota.
- [ ] Không `FLUSHALL` hay xóa full region chỉ vì warm job fail; cleanup có scope và pacing.
- [ ] Sau full traffic, theo dõi 1–2 chu kỳ TTL/refresh hoặc thời gian phù hợp, không chỉ vài giây đầu.

### 20.5. Kiểm thử, failure injection và quan sát

- [ ] Test `WarmupValidator` với clock fixed: đúng tenant/locale/epoch/source age, dữ liệu stale bị reject.
- [ ] Test race epoch đổi giữa source read và cache PUT bằng latch/barrier; writer CAS chặn old fill ở điểm ghi.
- [ ] Test L2 Redis cold, failover, timeout, noeviction và key schema/serializer mismatch trong môi trường an toàn.
- [ ] Test Caffeine L1 ở nhiều pods, autoscale burst, Redis GET quota, cache hit/miss/eviction/GC theo pod.
- [ ] Test source QPS global, concurrency/pool headroom, wide-key misses, retry amplification và queue memory bound.
- [ ] Test TTL synchronized expiry wave và controlled jitter không vượt hard freshness age.
- [ ] Test canary traffic ngoài manifest, rollout stop/rollback, leader failover với old in-flight work và fencing.
- [ ] Test ứng dụng thực qua Spring Cache proxy/cache manager, không chỉ Redis SET/GET tự tạo trong test.
- [ ] Đo `submitted`, `written`, `usable readback`, `real cohort hit` riêng; không gộp thành một tỷ lệ “warm done”.
- [ ] Export metrics bounded tags, source attempts, Redis memory/RSS/evictions, Hikari pending, API p99 và freshness violations.
- [ ] Có runbook khi Redis unavailable, DB overloaded, epoch mismatch, pod OOM, cache PUT errors và control-plane failure.
- [ ] Warmup job không có quyền ghi business source data, không lưu secrets/PII thô và không bỏ qua tenant/permission scope.

### 20.6. Bốn câu hỏi cuối trước khi nâng traffic

1. **Nếu tất cả entries vừa warm biến mất lúc này, DB chịu được bao nhiêu MISS/s?** Source admission, retries và reserved write headroom đã kiểm thử chưa?
2. **Những keys nào thật sự giúp traffic sẽ đến?** Hot cohort readback có đúng schema/tenant/epoch/TTL và có reuse không?
3. **Khi source/Redis bắt đầu chậm, điều gì ngừng trước?** Warmup queue/rate, background refresh và traffic ramp có stop gate tự động lẫn người phụ trách không?
4. **Nếu cần rollback, những giá trị nào vẫn an toàn để dùng?** Namespace v3/v4, revision/epoch, quyền truy cập, hard freshness age và kế hoạch warm-back đã rõ chưa?

### 20.7. Tóm tắt quyết định theo tình trạng hệ thống

~~~text
Redis healthy + L2 hot, new pods L1 cold:
  Warm small L1 cohorts from Redis; stagger pods, limited GET/s.

Redis healthy + L2 cold, DB has headroom:
  One coordinated L2 hot-key warmup under global source quota.
  Readback schema/revision; canary traffic in steps.

Redis unavailable or source near saturation:
  Pause background warmup, preserve admission/load shedding.
  Serve valid last-known-good only within business hard age.

Epoch/revision mismatch or tenant scope invalid:
  Reject cache fill, fix source/manifest/schema, hold traffic.

Cache usable coverage sufficient + source p99/DB pool healthy:
  Progress to next traffic step; monitor TTL refresh wave.

Canary SLO/freshness/security gate failed:
  Stop ramp, lower source load, rollback with versioned namespace
  and controlled warm-back if needed.
~~~

**Ghi nhớ:** Trong DATA_CACHING, làm nóng cache thành công **không** có nghĩa “đưa càng nhiều khóa vào Redis/Caffeine càng tốt”. Cần nạp **đúng dữ liệu, đúng phiên bản, đúng phạm vi**, giữ **source QPS/concurrency, Redis memory, JVM heap và queue** trong giới hạn, kiểm tra **readback qua đường API thật**, rồi **tăng lưu lượng từng nấc** dựa trên SLO và nguồn có thẩm quyền. Warmup phải được **dừng, giảm tốc, tiếp tục hoặc rollback** một cách có kiểm soát; một cache cold được xử lý đúng vẫn phải bảo vệ nguồn và tính đúng đắn, ngay cả khi không đạt hit ratio cao trong những phút đầu.
