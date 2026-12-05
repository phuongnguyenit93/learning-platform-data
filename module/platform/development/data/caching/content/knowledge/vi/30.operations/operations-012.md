# Đánh giá định kỳ vùng cache không còn mang lại lợi ích

Một vùng cache thường ra đời để giải quyết vấn đề cụ thể: truy vấn database chậm, API downstream tốn chi phí, dashboard nhiều người đọc, hoặc một khóa nóng gây hàng nghìn lượt nạp cùng lúc. Sau sáu tháng, truy vấn đã được tối ưu, dữ liệu chuyển sang materialized view, traffic của tính năng giảm, Redis có thêm phí vận hành, nhưng cache cũ vẫn tồn tại. Đội vận hành tiếp tục duy trì TTL, memory quota, mã serializer, logic invalidation và dashboard chỉ vì “cache đã có từ trước”.

Tình huống ngược lại cũng phổ biến: một cache có tỷ lệ hit thấp nên bị coi là vô dụng, nhưng mỗi hit tránh được một truy vấn tổng hợp mất vài giây hoặc bảo vệ một downstream API có quota nghiêm ngặt. Xóa nó có thể làm giảm một ít RAM nhưng gây timeout, tăng chi phí nguồn và phá SLO. **Vì vậy, tỷ lệ hit đơn lẻ không đủ để quyết định giữ hay bỏ cache.**

Bài **“Đánh giá định kỳ vùng cache không còn mang lại lợi ích”** thuộc chương **Vận hành** của module **DATA_CACHING**. Trong phạm vi học thiết kế cache để giảm độ trễ và tải nguồn mà vẫn kiểm soát **tính đúng đắn, độ mới và dung lượng**, bài này phát triển phương pháp đánh giá định kỳ cache key, TTL, eviction, invalidation, bảo vệ stampede, cache phân tán và các hiện thực **Caffeine, Redis, Spring Cache**. Mục tiêu không phải xóa thật nhiều cache, mà là **chứng minh vùng cache còn tạo giá trị biên**, lựa chọn thay đổi đúng đắn và tháo bỏ vùng không còn cần thiết mà không làm quá tải nguồn hoặc phá vỡ nghiệp vụ.

## 1. Cache region là một giả thuyết hiệu năng có chi phí duy trì

Một vùng cache (*cache region*) là một nhóm entries có chung phạm vi chức năng, chính sách lưu trữ và trách nhiệm vận hành. Ví dụ:

```text
product_card             -> DTO sản phẩm đọc nhiều
merchant_dashboard       -> báo cáo tổng hợp theo merchant
negative_product_lookup  -> cache kết quả NOT_FOUND ngắn
exchange_rate_snapshot   -> tỷ giá tham khảo theo nguồn/version
legacy_customer_search   -> kết quả tìm kiếm của tính năng cũ
```

Mỗi region có một giả thuyết:

> Giữ một bản sao tạm thời của kết quả đọc sẽ tiết kiệm đủ độ trễ, công việc và chi phí nguồn để bù cho tài nguyên cache, vận hành và rủi ro dữ liệu cũ.

Giả thuyết này phải được **đo và xem lại** khi traffic, nguồn dữ liệu, hạ tầng và business contract thay đổi.

Một region không còn có lợi nếu chi phí giữ nó lớn hơn giá trị biên của nó **trong workload và SLO thực tế**, hoặc nếu nó vi phạm yêu cầu an toàn/tính đúng đắn mà không thể khắc phục hợp lý.

## 2. Bốn nhóm giá trị và bốn nhóm chi phí cần so sánh

| Khía cạnh | Giá trị cache có thể tạo | Chi phí hoặc rủi ro |
| --- | --- | --- |
| **Độ trễ** | Giảm thời gian trả response, đặc biệt p95/p99 | Cache network hop, serialize/deserialize, lock/wait |
| **Tải nguồn** | Tránh DB queries, remote calls, computation | Miss/refresh/retry tạo thêm công việc, stampede |
| **Khả năng chịu lỗi** | Cho phép stale trong hợp đồng khi nguồn tạm chậm | Fallback sai, invalidation lỗi, điểm phụ thuộc mới |
| **Chi phí hạ tầng** | Giảm CPU/IO nguồn, egress và quota API | Redis RAM/replicas, Caffeine heap/GC, vận hành |
| **Tính đúng đắn** | Có thể giữ snapshot có version và dễ đọc lại | Giá trị cũ, negative cache sai, stale-fill |
| **Bảo mật** | Không phải mục tiêu tự thân của cache | Cross-tenant/user leaks, dữ liệu nhạy cảm lưu thêm |
| **Phát triển** | Tái sử dụng kết quả, đơn giản hóa đường đọc nhất định | Code invalidation/serialization/tests/rollback |
| **Khả năng vận hành** | Giảm tác động source spikes | Thêm topology, metrics, alarms và incident paths |

Bốn nhóm lớn cần thảo luận riêng là **user experience, source protection, infrastructure cost và correctness/security risk**. Một region có thể tốt ở nhóm này nhưng xấu ở nhóm khác; quyết định cuối cùng cần cân bằng theo mục tiêu dịch vụ.

## 3. Định nghĩa “không còn mang lại lợi ích” đủ chặt

Các biểu hiện **cần điều tra**, không phải bằng chứng tự động nên xóa:

- Gần như không còn request đọc region.
- Có lưu entries nhưng rất ít HIT hợp lệ.
- Query nguồn đã tối ưu nên source load rẻ hơn trước.
- TTL quá ngắn so với tần suất đọc lại.
- Key cardinality quá cao, mỗi key gần như chỉ đọc một lần.
- Payload quá lớn, làm tăng GC hoặc memory/fragmentation.
- Một region có hit cao nhưng chủ yếu lưu dữ liệu sai/không còn được dùng.
- Eviction rate cao khiến hot entries hiếm khi sống đủ lâu.
- Invalidation/write overhead lớn hơn lợi ích tránh read.
- Region chỉ còn serving một tính năng đã bị ngừng.
- Cùng kết quả được cache ở nhiều tầng/regions nhưng giá trị tăng thêm rất thấp.
- Source materialized view mới đã giúp p99 đạt SLO mà không cần region cũ.

**Kết luận “có thể gỡ” chỉ hợp lệ sau khi kiểm đường đọc, tác động nguồn, correctness, khả năng phục hồi và thực nghiệm an toàn.**

## 4. Khác nhau giữa region chưa dùng, ít hit và không đáng tiền

Ba trường hợp:

**A. Region không còn được gọi**

```text
productLegacyCard:
    0 cache lookup / 30 ngày
    2 GiB keys Redis cũ còn TTL dài
    0 active callers theo tracing/route inventory
```

Ứng viên retire rõ, nhưng vẫn cần kiểm **background jobs, ít gặp traffic và consumers chưa được instrument**.

**B. Region được gọi nhưng ít hit**

```text
merchantCustomReport:
    500 requests / ngày
    5% usable hit
    Each source load costs 3s and expensive OLAP quota
```

25 hits/ngày có thể vẫn có ý nghĩa, nhất là lúc workload source đạt trần.

**C. Region hit cao nhưng không có lợi ích biên**

```text
productSmallFlag:
    50.000 hits/s
    source lookup already from cheap in-process immutable map
    Redis GET adds network hop and serialization overhead
```

Hit rate cao không chứng minh cache tốt. Cần xem **counterfactual**: nếu bypass region, độ trễ, nguồn, RAM và rủi ro thay đổi ra sao?

## 5. Một region phải có owner và hợp đồng đánh giá

Trước khi đo, lập danh mục:

| Trường | Câu hỏi |
| --- | --- |
| Region / version | Định danh ổn định, cache name/key namespace nào? |
| Business owner | Ai quyết định freshness và hậu quả dữ liệu cũ? |
| Engineering owner | Ai bảo trì loader, invalidation và tests? |
| Source of truth | PostgreSQL, service HTTP hay warehouse nào? |
| Read paths | REST, GraphQL, batch, scheduled refresh? |
| Data audience | Public, tenant-wide, user-specific, permission-scoped? |
| L1/L2 topology | Caffeine, Redis, CDN, ORM hay kết hợp? |
| Cache policy | TTL, size/weight, admission, stale allowance? |
| Consistency contract | minRevision, maxAge, invalidation event? |
| SLO | p99, source QPS, freshness, user availability? |
| Operating cost | Heap, Redis RAM, network, backup/replica, alerts? |
| Last review | Khi nào đánh giá, quyết định nào, khi nào kiểm lại? |

Đây là **tài sản quản trị vận hành**; không nhất thiết phải tạo thêm một JSON metadata chung cho bài học. Trong dự án thực, có thể lưu ở catalog/tài liệu service hoặc một registry được quản trị.

**Không có owner là dấu hiệu cần xác định trách nhiệm**, không phải lý do bỏ ngay một cache đang bảo vệ hệ thống.

## 6. Quy trình đánh giá định kỳ ở mức tổng quan

```mermaid
flowchart TD
    S[Đến kỳ review / có thay đổi workload] --> I[Inventory & xác minh active callers]
    I --> M[Đo giá trị: usable hits, latency, avoided work]
    M --> C[Đo chi phí: memory, network, writes, incidents]
    C --> R[Đánh giá correctness / privacy / resilience]
    R --> D{Đủ bằng chứng?}
    D -->|Chưa| OBS[Instrument thêm / lấy mẫu chu kỳ đủ dài]
    OBS --> M
    D -->|Rồi| OPT{Giữ, tối ưu, hợp nhất hay retire?}
    OPT -->|Giữ| DOC[Chốt owner, SLO và ngày review kế tiếp]
    OPT -->|Tối ưu| EXP[Canary thay TTL, capacity, key, admission]
    OPT -->|Retire| BYP[Guarded cache bypass + source budget]
    EXP --> EVAL[Đo tác động so với control]
    BYP --> EVAL
    EVAL --> G{Đạt guardrails?}
    G -->|Không| RB[Rollback an toàn]
    G -->|Có| COMMIT[Rollout, dọn vòng đời, theo dõi hậu đổi]
    COMMIT --> DOC
    RB --> DOC
```

Kết quả review phải ghi **định nghĩa metric, kỳ quan sát, traffic mẫu, rủi ro, quyết định và điều kiện đảo ngược**. Không nên chỉ ghi “hit ratio thấp — xóa”.

## 7. Lập inventory khi có nhiều tầng cache

Một service có thể đi qua:

```text
Browser / CDN cache
  -> API local Caffeine
  -> shared Redis
  -> Hibernate entity/query cache
  -> PostgreSQL read replica
```

Khi review một region, cần biết **bản sao thực sự nằm ở đâu**. Nếu Caffeine L1 hit 95%, Redis L2 chỉ xử lý 5% traffic. Redis L2 có thể rẻ và hữu ích trong cold restart; cũng có thể mang chi phí cao hơn incremental gain thường ngày.

Đặc biệt:

- `@Cacheable(cacheNames="productCard")` chọn một `CacheManager` cụ thể.
- Hai `CacheManager` không tự tạo L1/L2.
- Nếu có custom multi-level adapter, phải đo từng tier.
- ORM L2 cache có thể cache cùng entity dù app đã bypass Spring Cache.
- GraphQL DataLoader memoize trong phạm vi request có thể làm nguồn nhìn ít calls hơn.
- HTTP CDN cache có thể chặn traffic trước khi tới API, nên API hit metrics không mô tả tất cả client requests.

**Không xóa Redis region dựa trên tỷ lệ hit thấp tại API mà chưa kiểm nó có ý nghĩa cho các đường ít traffic nhưng quan trọng.**

## 8. Đo physical hit, usable hit và data age riêng

Một value có mặt trong Redis chưa chắc dùng được. Ví dụ:

```json
{
  "tenantId": "tenant-A",
  "viewVersion": 4,
  "sourceRevision": 91,
  "asOf": "2026-12-05T03:00:00Z",
  "hardExpiresAt": "2026-12-05T03:00:30Z",
  "payload": {"status":"ACTIVE"}
}
```

Khi đọc tại T+45s, Redis có thể vẫn trả bytes nếu TTL vật lý dài. Nhưng **business usable hit** là false vì quá hard deadline.

Các số liệu cần:

- `lookup.hit_physical`: provider tìm thấy key.
- `lookup.hit_usable`: giá trị đáp ứng scope/schema/revision/freshness.
- `lookup.invalid_scope`: value tenant/audience sai — sự cố cần điều tra.
- `lookup.invalid_revision`: không đáp ứng minRevision.
- `lookup.stale_rejected` và `stale_served_allowed`.
- `lookup.miss`: backend trả vắng entry.
- `lookup.error`: backend không trả lời/không hợp lệ do lỗi hạ tầng.

**Region có physical hit 95% nhưng usable hit 20% có thể đang lãng phí RAM và tạo chi phí đọc/deserialize**, trong khi source vẫn bị gọi.

## 9. Hit rate có mẫu số đúng mới có ý nghĩa

Nếu `H` là hit usable, `M` là miss hợp lệ, `I` là invalid, `E` là error:

\[
H_{\text{usable among attempted}}
=\frac{H}{H+M+I+E}
\]

Một hit rate provider thường dùng:

\[
H_{\text{provider}}
=\frac{H_{\text{physical}}}
{H_{\text{physical}}+M_{\text{provider}}}
\]

Hai công thức không giống nhau khi có invalid/error hoặc provider khác nhau.

Ví dụ:

```text
Physical HIT=9.000
Physical MISS=1.000
Trong số HIT: 3.000 quá revision/freshness hoặc sai schema
Redis logical ERROR=500
```

Usable HIT=6.000; attempted logical operations=10.500 nếu errors là additional lookups:

\[
H_{\text{usable}}=6.000/10.500\approx57{,}14\%
\]

Physical hit rate trên 10.000 successful backend hit/miss là 90%.

**Đánh giá business value bằng usable hits và avoided work**, không chỉ Caffeine `hitRate()` hoặc Redis `keyspace_hits`.

## 10. Redis server metrics không tự đại diện cho một region

Redis `INFO stats` có `keyspace_hits`, `keyspace_misses`, `evicted_keys` và các counters khác. Nhưng Redis server không biết:

- Region `productCard` hay `customReport`.
- Caffeine L1 đã phục vụ bao nhiêu requests.
- User có còn quyền xem value không.
- Entry có đáp ứng minRevision/hard freshness không.
- Cache hit có tránh được DB query hay không.
- Multiple services cùng dùng cluster hay không.

Vì thế cần **application metrics theo region và tier**, còn Redis server metrics để kiểm CPU, RAM, eviction, fragmentation, connection và cluster health. Không cộng server `keyspace_hits` với app hit counter như cùng đơn vị.

## 11. “Một cache hit” không nhất thiết tiết kiệm “một DB query”

Một result cache:

```text
Request:
    GET /dashboard
Cache HIT:
    no dashboard aggregate recomputation
    but application still loads permissions, merchant scope, quotas
```

Một cache hit có thể tránh 0, 1 hoặc 15 SQL statements tùy data flow. Một fallback loader có thể dùng DB index rất rẻ, hoặc đọc từ một in-memory read model.

Muốn tính **source work avoided**, cần đo ở source boundary:

- SQL query counts/CPU/IO cho nhóm query.
- Downstream calls thật.
- Source loader leaders vs coalesced followers.
- Payload bytes/compute thời gian.
- Connection pool wait, p95/p99.
- Cache hit bypass logic có thể khác source path.

Đặc biệt khi query nguồn đã được tối ưu, chi phí source load có thể giảm mạnh mà cache region chưa thay đổi. **Đánh giá phải dùng chi phí hiện hành**, không lấy performance của một năm trước.

## 12. Tính giá trị biên của L2 Redis sau Caffeine L1

Giả sử:

```text
API reads = 40.000/s
Caffeine L1 usable hit = 90%
Redis L2 conditional usable hit = 80%
```

Redis nhận:

\[
Q_{L2}=40.000(1-0{,}90)=4.000/s
\]

Redis tránh số source fallback candidates xấp xỉ:

\[
Q_{\text{avoided by L2}}=4.000\times0{,}80=3.200/s
\]

Nếu bỏ L2 nhưng giữ L1, trong mô hình đơn giản:

\[
Q_{\text{source,without L2}}\approx4.000/s
\]

thay vì 800/s bình thường. Tức **3.200 physical source candidates/s tăng thêm**, trước khi tính coalescing, retries và workload variation.

Dù toàn API đã hit L1 90%, L2 vẫn có thể là một thành phần bảo vệ nguồn cực lớn. **Không đánh giá một tầng bằng lưu lượng của toàn hệ thống mà bỏ qua conditional hit denominator.**

## 13. Chi phí cache gồm nhiều phần dễ bị bỏ quên

Đối với Redis L2:

- RAM cho key, value, metadata, allocator/fragmentation.
- Replication/HA capacity, failover headroom.
- CPU commands/serialization.
- Network traffic, TLS, connection pools.
- Redis Cluster slot skew và rebalancing.
- Monitoring, log, backup/snapshot nếu được cấu hình.
- Chi phí instance managed Redis và hỗ trợ vận hành.
- Secrets/ACL/TLS, rotation, certificates.
- Incident load khi Redis unavailable.
- Error handling/retry/backoff/cache stampede.
- Code invalidation, serializer migrations và regression tests.

Đối với Caffeine L1:

- Java heap và object graph resident.
- GC pauses, memory fragmentation/peak allocations.
- Trọng số logic `maximumWeight` chưa hẳn đo heap.
- Số bản sao nhân theo JVM replicas.
- Local stale windows và invalidation fan-out.
- Cold cache sau restart/rolling deploy.

**Không chỉ lấy giá thuê Redis instance chia cho số regions** rồi kết luận tiết kiệm khi bỏ một region. Cloud billing có thể tính theo instance size tier; xóa 1 GB data không giảm bill nếu cluster vẫn giữ nguyên plan và phải có headroom cho vùng khác.

## 14. Mô hình lợi ích ròng không cần giả độ chính xác quá cao

Một mô hình trong kỳ đo:

\[
V_{\text{net}} =
V_{\text{source saved}}+
V_{\text{latency and availability}}-
C_{\text{cache infrastructure}}-
C_{\text{maintenance}}-
C_{\text{risk}}
\]

Các thành phần có đơn vị khác nhau; không nên ép mọi giá trị UX/risk thành tiền nếu không có phương pháp đáng tin.

Một mô hình hẹp để tính cost:

\[
C_{\text{saved source}}
= N_{\text{avoided physical source work}}\times
c_{\text{source per unit}}
\]

\[
C_{\text{net infra}}
= C_{\text{source saved}}-
(C_{\text{memory}}+C_{\text{cache CPU/network}})
\]

Nhưng:

- `c_source` là **chi phí biên**, không tự bằng tổng hóa đơn DB chia queries.
- Cache có thể giảm **peak source capacity** đáng kể dù savings trên hóa đơn hiện tại thấp.
- Lợi ích availability/freshness cần đánh giá theo SLO riêng.
- Incident risk là bất định, không nên tự gán một số tiền đẹp mắt để ra quyết định.
- Chi phí engineering maintenance có thể rất quan trọng nhưng cần ước lượng và ghi assumptions.

**Ghi ranges và độ bất định**, không trình bày ROI giả chính xác đến hai chữ số thập phân.

## 15. Một phép tính tiền minh họa và các giới hạn

Giả sử region xử lý 5 triệu logical reads/ngày, 70% là usable hits và đo được 1 hit tránh đúng một HTTP request tới downstream có giá **0,0002 USD/call** theo hợp đồng trả phí.

\[
N_{\text{avoided}}=
5.000.000\times0{,}70
=3.500.000 \text{ calls/day}
\]

\[
V_{\text{API calls saved}}=
3.500.000\times0{,}0002
=700\ \text{USD/day}
\]

Nếu region tăng Redis bill incremental 40 USD/ngày và vận hành ước tính 20 USD/ngày, **lợi ích trực tiếp theo giả định** khoảng 640 USD/ngày, **chưa tính** độ trễ, lỗi và các tác động khác.

Nhưng nếu downstream API không được tính theo mỗi call và source đang dưới capacity, tiết kiệm bill thực có thể gần 0; dù 3,5 triệu calls avoided vẫn giúp giảm peak load. **Không chuyển một giá proxy thành savings tài chính chắc chắn**.

## 16. Khi nào một cache hit có giá trị cao dù hiếm?

Ví dụ một báo cáo:

```text
Requests/day       = 100
Usable hits        = 5
Source cost/miss   = 30 seconds CPU-heavy aggregation
Cache lookup       = 5 ms
Payload            = 10 KiB
TTL                = 2 hours, correct invalidation
```

Dù hit rate chỉ 5%, năm lượt hit có thể tránh tổng khoảng 150 giây source computation/ngày và có thể bảo vệ một user-critical path. Giá trị phụ thuộc source capacity và p99 deadline.

Đừng tự động xóa vùng cache ít hit nếu:

- Source query rất đắt.
- Có một nhóm khách hàng quan trọng dùng lại cùng key.
- Cache bảo vệ rate-limited partner.
- Cold start của source có chi phí lớn.
- Hit xuất hiện ở **giờ cao điểm**, không nhiều ở daily average.
- Hệ thống dùng cache để chịu lỗi nguồn khi business cho phép stale.

**Đánh giá theo giá trị của avoided work, không chỉ số hit.**

## 17. Khi nào hit rate cao vẫn không đáng cache?

Một ví dụ khác:

```text
In-process config map source lookup: ~0.03 ms
Redis GET + deserialize:             ~2 ms
Cache region hit rate:               99%
Data updated every 5s
Every write needs Redis put/invalidate
```

Nếu ứng dụng gọi Redis để cache một map đã nằm trong cùng tiến trình, Redis có thể **tăng latency** và network dependence. Cần đo end-to-end bằng benchmark controlled; số trên chỉ minh họa.

Tương tự, cache một `boolean featureFlag` cá nhân hóa theo user nhưng phải kiểm permission/backend khác trước khi dùng có thể tạo thêm không gian key lớn mà không tránh được nhiều work.

**Đừng bỏ qua source lookup path mới khi đánh giá region cũ**: dữ liệu có thể đã trở thành rẻ nhờ materialization/indexing.

## 18. So sánh latency phải dùng p95/p99 và cùng điều kiện

Một region có:

```text
Cache HIT latency      = 3 ms
Cache MISS+source      = 90 ms
Overall request p99    = 160 ms
Without region:
    source read p99    = 20 ms after indexing optimization
```

Đây là hai thời điểm khác nhau, nên không kết luận “cache tốt vì HIT nhanh hơn MISS 90 ms” nếu MISS measurement đã cũ. Cần **thực nghiệm gần thời gian hiện tại**, cùng traffic mix, load/source state và SLO.

Các phép so sánh:

- p50/p95/p99 API latency per route/cohort.
- Time spent cache lookup, deserialize, source load.
- Source pool wait và query service time riêng.
- Cache get/put/invalidation error rates.
- User-visible degraded/freshness violations.
- Tail under source peak và cache cold.
- Caffeine GC impact.
- Multi-tenant fairness.

**Phân vị của nhiều stage không cộng trực tiếp thành p99 API**. Sử dụng distributed traces để phân tích đường đi thực tế.

## 19. Quan sát theo chu kỳ tải, không chọn mỗi giờ yên tĩnh

Một review hàng tuần có thể bỏ sót:

- Báo cáo đóng sổ cuối tháng.
- Black Friday/chiến dịch giảm giá.
- Import data cuối ngày.
- Scheduled reconciliation.
- Cold start sau weekly deploy.
- Backup/maintenance window của DB.
- Seasonal product catalog.
- Launch product mới.
- Chu kỳ thu hồi quyền và invalidation.

Giả sử `legacyMonthlyReport` không có request trong 25/30 ngày, nhưng 5 ngày cuối tháng có lượng lớn source aggregation. **Không nhìn 7 ngày ít traffic rồi gỡ**.

Nên chọn **period cover complete business cycle** hoặc ghi rõ rủi ro nếu chưa đủ dữ liệu. Với những vùng hiếm dùng nhưng critical, dựa trên runbook/owner và controlled synthetic test chứ không chỉ recent hit count.

## 20. Cache region dưới 1% tổng traffic vẫn có thể là critical path

Một region có 2% traffic, nhưng chỉ phục vụ operations bắt buộc có độ trễ rất thấp, ví dụ xác minh tồn kho tham khảo trước checkout hoặc tính giá hợp đồng. Tỷ lệ traffic thấp không có nghĩa impact thấp.

Định nghĩa cohort:

- User journey/business capability.
- Route and operation type.
- Peak vs off-peak.
- Tenant class/plan, nhưng metric labels cardinality thấp.
- Freshness/latency SLO.
- Data source/downstream dependency.
- Incident failure mode.

Nếu muốn giữ cache region vì critical-path value, **phải chứng minh nguồn vẫn được xác minh đúng ở các thao tác cần strong consistency**; cache không thể thay domain invariant.

## 21. Đánh giá key reuse trước khi đổi TTL hoặc capacity

Một key:

```text
region = merchant_dashboard
key = tenant + merchant + date + arbitrary filters + page
```

Nếu tổ hợp filters gần như luôn mới, cache có thể chứa rất nhiều entries chỉ đọc một lần.

Các chỉ số:

- Distinct keys trong window (đếm approximate nếu cần).
- Requests per key distribution/histogram.
- One-hit wonders: entries bị evict/expire trước lần hit thứ hai.
- Retention time.
- Payload size distribution.
- Caffeine/Redis admission/eviction events.
- Key generation rate per request.
- Cacheable vs uncacheable traffic.
- Filter canonicalization: cùng query logic có tạo keys khác không?

**Không dùng raw key/user/tenant ID làm Prometheus labels**. Dùng sampled fingerprints, aggregates và privacy controls.

## 22. TTL ngắn có thể làm region “không có lợi”

Giả sử key nhận một request mỗi 20 giây, TTL chỉ 5 giây. Nó hiếm khi có HIT; cache mỗi lần nạp xong lại expire trước lần đọc tiếp theo.

Có thể:

1. Tăng TTL **nếu freshness contract cho phép**.
2. Chọn refresh-ahead/stale-while-revalidate có deadline.
3. Dùng materialized view/cache cho tập dữ liệu ít thay đổi.
4. Chỉ cache hot keys.
5. Bỏ cache nếu source rẻ.
6. Dùng per-key TTL nếu domain semantics khác.

Không được tăng TTL từ 5 giây lên 2 giờ chỉ để nâng hit rate khi business maxAge=30 giây. **Physical TTL không cấp quyền trả data quá hard freshness**.

## 23. Negative cache: lợi ích khác cache positive

Một region lưu `NOT_FOUND` đã được source xác minh có thể:

- Chặn truy vấn lặp cho ID thực sự không tồn tại.
- Hữu ích trong traffic enumeration hoặc client polling.
- Giảm DB load với negative TTL ngắn.

Nhưng rủi ro:

- Object mới được tạo mà negative entry chưa invalidated.
- Kết quả `FORBIDDEN` từ U1 bị cache chung thành `NOT_FOUND` cho U2.
- Redis timeout hoặc DB outage bị nhầm thành domain `NOT_FOUND`.
- Key thiếu tenant scope.
- Negative TTL dài làm user không thấy dữ liệu mới.
- Cache không phân biệt empty list/zero với miss.

Khi đánh giá, dùng metrics:

```text
negative_hits_verified
negative_source_rechecks
false_negative_window
negative_cache_scope_failures
source_queries_avoided
```

Một region negative ít hit nhưng chặn query rất đắt có thể vẫn tốt. Một region negative “hit cao” do cùng một kết quả 404 sai bị reuse nhiều lần là **rủi ro correctness** chứ không phải thành công.

## 24. Region có yêu cầu cập nhật phức tạp có chi phí cao hơn nhìn thấy

Một cache `merchant_dashboard` có thể cần invalidation sau:

```text
OrderCreated
OrderPaid
OrderRefunded
OrderCancelled
MerchantTransferred
TenantPermissionChanged
ExchangeRateUpdated
```

Đường write có thể làm:

- Ghi/evict nhiều key theo dependency graph.
- Publish CDC/outbox events.
- Retry invalidation khi Redis unavailable.
- Đảm bảo version monotonic.
- Reconcile missed events.
- Refresh L1 nhiều JVM.
- Theo dõi commit-to-visible lag.
- Giữ code serializer backward compatible.

**Nếu mỗi lần source update phải invalidate hàng nghìn entries và region chỉ tránh vài source reads**, maintenance/consistency tax có thể vượt lợi ích. Nên cân nhắc materialized aggregate, cache theo bucket hoặc bỏ cache query-level.

## 25. Freshness và correctness là điều kiện chặn trước quyết định kinh tế

Một region không được “giữ vì rẻ” khi:

- Có cross-tenant/user disclosure.
- Trả dữ liệu sau quyền bị revoke theo SLO nghiêm.
- Vi phạm hard freshness bound.
- Ghi lại source revision cũ sau invalidate.
- Tạo 404/count=0 giả khi nguồn lỗi.
- Đang giữ token/secret không cần thiết.
- Dựa vào Redis best-effort như state bền vững cho payment/order/inventory.
- Không thể chứng minh nguồn có thẩm quyền và đường phục hồi.

Trong một sự cố bảo mật, có thể cần **disable unsafe cache path ngay**, nhưng vẫn phải bảo vệ source capacity và thực hiện incident response. Chi phí nhỏ không biện minh cho bug quyền.

## 26. Caffeine: dùng stats để bắt đầu, không dừng ở provider stats

Một native Caffeine cache:

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;

Cache<String, ProductCard> cache = Caffeine.newBuilder()
    .maximumSize(10_000)
    .expireAfterWrite(java.time.Duration.ofSeconds(30))
    .recordStats()
    .build();
```

Stats thường có:

- Hit count, miss count, hitRate.
- Eviction count/weight tùy API/version.
- Load success/failure/time khi loader thực hiện qua provider.
- Approximate size, nếu được truy vấn.

Các giới hạn:

- Đây là **một cache instance/JVM**.
- `estimatedSize()` không phải resident heap bytes.
- Provider hit không biết tenant/scope/revision/freshness.
- Nếu adapter tự gọi source rồi `put`, native load stats có thể không phản ánh actual source calls.
- Rolling restart làm counters reset/reinitialize.
- Source leader/follower và physical retries cần instrument ngoài Caffeine.
- Một value mutable có thể làm weight sau put không còn phản ánh payload.

**Kết luận đánh giá không thể chỉ dựa vào `cache.stats().hitRate()`.**

## 27. Caffeine L1 nên được đánh giá theo chi phí nhân với replicas

Giả sử:

```text
50 app JVM
Local cache productCard max logical weight = 40 MiB/JVM
Observed actual JVM cache footprint around 70 MiB/JVM
```

Tổng footprint ước lượng:

\[
50\times70=3.500\ \text{MiB}
\approx3{,}42\ \text{GiB}
\]

Lợi ích phải so với:

- Giảm Redis requests và source reads.
- GC p99/memory headroom.
- Autoscaling maximum replicas.
- Local invalidation consistency.
- Startup warmup cost.
- Container OOMKill risk.
- SLO tại những pods có hot-key distribution khác nhau.

Nếu giảm L1 từ 40 MiB logical xuống 10 MiB cải thiện heap/GC mà hit rate chỉ giảm 0,2%, có thể là tối ưu tốt. Nhưng phải đo **tác động Redis/DB QPS**, không chỉ tỷ lệ hit tại JVM.

## 28. Redis L2 có thể hữu ích khi L1 rất tốt vào steady state

Một L1 hit ratio 98% không bảo đảm L2 thừa. Khi:

- Có rolling restart làm L1 cold.
- Một request đến pod mới chưa có key.
- L1 capacity nhỏ trên pods memory-constrained.
- Nhiều JVM có tập hot keys giao nhau.
- DB source limit thấp.
- Source outage cho phép stale fallback trong hợp đồng.

Redis shared L2 giúp các JVM chia sẻ kết quả, giảm stampede cross-pod. Cần đánh giá bằng **steady state và fault/restart scenarios**, vì xóa L2 có thể không ảnh hưởng p50 bình thường nhưng làm p99 cực xấu khi triển khai.

## 29. Redis memory bill không luôn giảm khi xóa một region

Một Redis Cluster managed service có:

```text
6 master nodes × fixed instance size
Region A uses about 2 GiB
Region B uses about 0.5 GiB
Region C uses about 0.2 GiB
```

Nếu xóa B nhưng vẫn phải giữ 6 masters vì A, **bill có thể không đổi**. Tuy vậy, B retirement có thể giúp:

- Tăng headroom.
- Giảm eviction cạnh tranh với A.
- Giảm replication/network.
- Giảm failover/recovery time.
- Tránh phải nâng instance tier khi growth.

Phải phân biệt **marginal cash savings**, **resource headroom** và **operational simplification**. Đánh giá savings nên nhờ infrastructure owner xác minh billing/placement policy, không ước lượng từ `bytes × unit price` khi billing không linear.

## 30. Scorecard tối thiểu cho một lần review

| Trường scorecard | Nội dung cần ghi |
| --- | --- |
| Review window | Từ ngày nào tới ngày nào, có đủ business cycle? |
| Ownership | Business + engineering + operations |
| Active traffic | Logical requests/s, peak và monthly usages |
| Valid hits | HIT usable, negative HIT, stale allowed |
| Avoided work | DB/HTTP calls và compute tránh được |
| Source stress | Max physical QPS/inflight, p99, quota |
| Cache cost | Caffeine heap/GC, Redis bytes/CPU/commands |
| Failure overhead | Cache errors/retries/refresh/invalidation |
| Correctness | minRevision, hard deadline, stale errors |
| Security | Tenant/policy validation, PII/credentials |
| Alternatives | Query optimization, admission, materialization |
| Experiment | Control/treatment và safety limits |
| Decision | KEEP / TUNE / MERGE / RETIRE / OBSERVE |
| Follow-up | Owner, thời hạn, rollback và next review |

**Ghi “không đủ dữ liệu” khi chưa có telemetry hoặc chu kỳ phù hợp** thay vì tự điền zero vào các cột unknown.

## 31. Ví dụ scorecard: ba regions có giá trị khác nhau

| Region | Usable hit | Tải nguồn tránh được | Tài nguyên | Rủi ro nổi bật | Gợi ý |
| --- | ---: | --- | --- | --- | --- |
| ProductCard | 94% | Nhiều source reads/s | Caffeine + Redis vừa phải | Invalidation cần version | Giữ, tối ưu size |
| CustomReport | 8% | Ít calls, nhưng mỗi call 6s | Payload lớn/GC cao | Cardinality theo filters | Thử materialized buckets/bypass |
| LegacySearchV1 | Gần 0 trong 90 ngày | Chưa có bằng chứng | Redis keyspace cũ | Consumer chưa rõ | Xác minh và thử retire |

Các số là **ví dụ giả định**, không phải phán quyết chung. Trong trường hợp `CustomReport`, cần biết calls trúng cache xảy ra lúc source quá tải không; trong `LegacySearchV1` phải kiểm monthly batch jobs và dashboards cũ trước khi gỡ.

## 32. Chỉ số “không dùng” phải được định nghĩa kỹ

Một cache region có 0 `@Cacheable` calls theo annotation logs có thể vẫn được đọc qua:

- Native Caffeine API.
- `RedisTemplate` trực tiếp.
- Background job.
- GraphQL resolver.
- Scheduled refresh.
- Batch import/reconciliation.
- Mobile clients phiên bản cũ.
- Endpoint ít dùng cuối quý.
- Một service khác dùng cùng Redis key prefix.

Trước khi tuyên bố unused:

1. Inventory callers qua code/architecture ownership, trong **phạm vi service được phép**.
2. Bật telemetry per region ở adapter boundary.
3. Quan sát đủ business cycle.
4. Hỏi business owner về planned future usage.
5. Kiểm source fallback khi không còn region.
6. Đặt decision “candidate retire” trước khi xóa data.

**Zero requests trong metrics có thể nghĩa không được instrument**, không nhất thiết nghĩa không có consumer.
## 33. Decision framework: KEEP, TUNE, MERGE, RETIRE hay OBSERVE

Đề xuất năm quyết định:

| Quyết định | Khi nào hợp lý | Hành động |
| --- | --- | --- |
| **KEEP** | Cache tạo avoided work rõ, bảo vệ source/SLO, rủi ro được kiểm soát | Giữ policy và hẹn review |
| **TUNE** | Có lợi ích nhưng TTL, capacity, key, admission chưa tối ưu | Thay một policy có canary |
| **MERGE** | Nhiều regions lưu cùng dữ liệu/view với duplication không cần thiết | Hợp nhất key/serializer/invalidation có migration |
| **RETIRE** | Không còn usage/benefit, có đường source đáp ứng SLO và đủ headroom | Guarded bypass → xóa code/policy → dọn keys |
| **OBSERVE** | Chưa đủ dữ liệu hoặc cycle chưa bao phủ | Bổ sung instrument, đặt review deadline |

Cảnh báo: **MERGE không có nghĩa đưa dữ liệu theo user vào một key tenant-wide**. Hợp nhất chỉ an toàn nếu các representations thực sự có thể dùng chung theo authorization/tenant/view và consistency contracts.

### Một nguyên tắc ra quyết định

Nếu region giúp giữ một invariant hoặc bảo vệ nguồn ở thời điểm hiếm nhưng critical, không nên retire chỉ vì một score trung bình thấp. Ngược lại, nếu region chứa data sai scope, câu hỏi có thể là **disable ngay** chứ không chờ review score.

## 34. Scorecard trọng số là công cụ trao đổi, không phải sự thật toán học

Một đội có thể chấm:

```text
- Source work avoided          0..5
- User latency/SLO value       0..5
- Resilience protection        0..5
- Infrastructure cost penalty  0..5
- Maintenance complexity       0..5
- Correctness/security risk    0..5
```

Sau đó đưa trọng số theo mục tiêu dịch vụ, nhưng cần thận trọng:

- Không một con số tổng hợp nào được override **security blocking issue**.
- Hai reviewers có thể chấm khác nhau; ghi assumptions.
- Điều kiện lựa chọn phải dựa trên **quan sát trước/sau thử nghiệm**, không chỉ điểm.
- Không dùng để so regions thuộc business journeys rất khác nhau khi SLO khác.
- Chi phí tiền tệ và rủi ro có thể định lượng khác nhau; tránh ngụy tạo độ chính xác.
- Có thể xếp nhóm `low benefit/high risk` để ưu tiên audit trước.

**Bảng điểm có ích để ưu tiên review, nhưng bằng chứng thực nghiệm mới xác nhận an toàn của việc bỏ cache.**

## 35. Không xóa region trực tiếp: tạo đường bypass có kiểm soát

Một lộ trình retire an toàn:

```mermaid
flowchart TD
    INVENTORY[Region candidate] --> PRE[Preflight source budget / correctness]
    PRE --> FLAG[Feature flag: cached vs bypass]
    FLAG --> CANARY[1% low-risk traffic with bounded source load]
    CANARY --> CHECK{SLO + source + correctness pass?}
    CHECK -->|No| ROLLBACK[Restore cached path]
    CHECK -->|Yes| RAMP[5% -> 10% -> 25% -> 50%]
    RAMP --> CHECK2{Pass at each ramp?}
    CHECK2 -->|No| ROLLBACK
    CHECK2 -->|Yes| FULL[100% bypass under monitoring]
    FULL --> GRACE[Observation window / noncache dependencies]
    GRACE --> CODE[Remove code/config/metrics carefully]
    CODE --> TTL[Let Redis keys expire or scoped cleanup]
```

Các mốc phần trăm là ví dụ và phải theo source capacity. Bắt đầu ở **0,1% hoặc synthetic traffic** nếu mỗi miss rất đắt, hoặc không nên chạy live experiment khi nguồn không có headroom.

### Tại sao cần kill switch?

Khi source QPS tăng, có thể quay lại cached path mà không chờ code redeploy. Nhưng feature flag phải có:

- Owner và permission để bật/tắt.
- Audit/rollout revision.
- Safe default khi flag service unavailable.
- Deadline/TTL cho thử nghiệm.
- Cơ chế canary consistent, không drift theo mỗi request một cách khó theo dõi.
- Source limiter trước unbounded load.
- Monitoring guardrails độc lập.

## 36. Spring `@Cacheable(condition=...)` giúp thử bypass nhưng không bảo vệ nguồn tự động

Một mẫu annotation có điều kiện:

```java
@Cacheable(
    cacheNames = "productCard",
    cacheManager = "localCacheManager",
    key = "#p0.tenantId() + ':' + #p0.productId()",
    condition = "@regionPolicy.cacheEnabled('productCard')"
)
public ProductCard load(ProductKey query) {
    return sourceRepository.loadProduct(
        query.tenantId(), query.productId());
}
```

Khi condition false, lời gọi đi tới method loader mà không thực hiện việc cache theo annotation cho invocation đó. **Nếu toàn bộ traffic đi qua method này, tắt cache có thể nhân source load**. `@Cacheable(condition=...)` không tự có bulkhead/rate limit hoặc bảo đảm một request chỉ tạo một truy vấn.

Lưu ý:

- Method cần được gọi qua Spring proxy; self-invocation không áp interceptor.
- SpEL bean `regionPolicy` và key phải được bind/test đúng.
- Authorization phải chạy trước cached reader, không nằm chỉ trong thân method có thể bị skip khi cache HIT.
- Key cần tenant/resource/representation scopes thực.
- `unless` chạy sau method result, khác `condition` trước invocation; không dùng như một flag bypass source an toàn.
- Không đặt flag code đọc trực tiếp env biến trong mỗi request mà không có quản lý consistency/rollback.

**Đường bypass cần source admission guard riêng**, không chỉ boolean ở annotation.

## 37. Thiết kế façade cho cached/bypass route và source limiter

Một kiến trúc dễ lý giải:

```text
ProductServiceFacade
    -> authorize principal/tenant/product
    -> choose treatment (cached or bypass) under signed config
    -> if cached: CachedProductReader (Spring Cache/Caffeine/Redis)
    -> if bypass: BoundedProductLoader
    -> both paths enforce source tenant predicates
    -> both paths produce same domain outcome
```

Ví dụ pseudocode:

```java
final class ProductServiceFacade {
    private final ProductAccessPolicy policy;
    private final CachedProductReader cached;
    private final BoundedProductLoader boundedSource;
    private final RegionExperiment experiment;

    ProductCard get(UserPrincipal principal, ProductKey query) {
        policy.assertCanRead(principal, query);

        if (experiment.isBypassCohort(
                "product_card", principal, query)) {
            return boundedSource.load(
                query, "region_retire_canary");
        }

        return cached.read(query);
    }
}
```

Các interface/class cần triển khai trong ứng dụng; pseudocode không có imports/DI đầy đủ. **Cohort determination** không được cấp quyền; authorization vẫn chạy trong cả hai đường và source luôn dùng authorized tenant.

### BoundedProductLoader nên làm gì?

- Kiểm tổng request deadline.
- Giới hạn physical source concurrent loads và QPS (theo service/global capacity).
- Phân biệt `FOUND`, `NOT_FOUND`, `TIMEOUT`, `REJECTED`.
- Không đổi Redis timeout thành business NOT_FOUND.
- Có retry idempotent bounded nếu cần, không nested retry storm.
- Cân nhắc single-flight nếu cùng key bị gọi nhiều.
- Log/metric source attempts theo reason và cohort.
- Không giữ report/query source không cần thiết trong RAM quá lâu.

## 38. Không dùng endpoint nguồn của production làm phòng thí nghiệm không giới hạn

Một phép thử bỏ Redis L2 có thể đưa hàng nghìn QPS về PostgreSQL. Trước khi thử:

1. Đo physical DB attempts hiện tại.
2. Đo pool saturation/concurrency an toàn.
3. Xác định headroom **trong giờ cao điểm**.
4. Tính tăng tải dự kiến theo tỷ lệ canary.
5. Giới hạn tỷ lệ traffic treatment và permits.
6. Có alert và auto/manual abort runbook.
7. Có quyền của source owner đối với change.
8. Dự phòng khi cache outage trùng thời điểm experiment.
9. Đảm bảo không ảnh hưởng payment/stock invariant.
10. Bắt đầu staging/controlled test trước nếu có thể.

**Một quyết định muốn “tiết kiệm Redis” không được đổi lấy rủi ro làm database mất khả dụng.**

## 39. Công thức ước tính tăng source load khi tắt một region

Giả sử region nhận `R` eligible requests/s, usable hit rate `h`, và mỗi usable hit tránh trung bình `q` physical source operations. Nếu không có reuse ở các tầng khác:

\[
\Delta Q_{\text{source}}
\approx R\times h\times q
\]

Ví dụ:

```text
R = 4.000 eligible lookups/s
h = 0,40 usable hit
q = 1 DB query per avoided load (giả định)
```

\[
\Delta Q\approx4.000\times0{,}40=1.600\text{ queries/s}
\]

Đây chỉ là **ước lượng sơ bộ**. Khi cache bị bypass, single-flight, query batching, ORM caching, TTL, downstream backpressure và request behavior có thể làm physical attempts khác. Nên đo thực tế qua experiment thay vì chỉ tính.

### Với canary 1%

Ước lượng tăng trung bình:

\[
\Delta Q_{1\%}\approx1.600\times0{,}01=16/s
\]

Nếu source hiện đã gần ngưỡng, 16/s vẫn có thể quan trọng. Nếu canary chọn không đều vào hot keys hoặc tenants có query đắt, công thức có thể sai nhiều; cần stratification và direct measurements.

## 40. Causal experiment: before/after đơn giản có thể sai

Một cách làm thiếu chặt:

```text
Tháng 10: cache enabled, DB CPU 80%
Tháng 11: cache disabled, DB CPU 50%
=> bỏ cache giảm DB CPU?
```

Không thể kết luận, vì tháng 11 có thể traffic giảm, query index mới được thêm, source capacity tăng hoặc route thay đổi.

Để so công bằng:

- Control (cache on) và treatment (bypass) ở **cùng thời gian** khi có thể.
- Cùng version của app/query logic.
- Phân phối request type/tenant class/key size tương đương.
- Ghi cache/server/DB health trong thời gian experiment.
- Tránh một cohort luôn rơi vào pod chậm hoặc shard nóng.
- Theo dõi cả API p99 và source QPS/concurrency.
- Xem cross-cohort interference vì cùng dùng DB/Redis.
- Không chỉ nhìn average, phải có peak/uncertainty.

**Mục đích canary là tạo bằng chứng về tác động của thay đổi**, không chứng minh từ hai biểu đồ có nhiều yếu tố cùng thay đổi.

## 41. Holdout cohort: giữ ổn định và không gây rò dữ liệu

Một chiến lược:

```text
Use server-controlled experiment flag
BYPASS = hash(stable authorized principal/tenant cohort id + experiment salt)
         falls within approved treatment allocation
```

Lưu ý:

- Hash chỉ dùng chọn cohort, **không thay authorization**.
- Không dùng raw tenant ID làm metric label.
- Nếu dữ liệu phân phối skew theo tenant, randomization theo request có thể tạo duplicate requests và cache warmup confounding; chọn stratification phù hợp.
- Cohort ổn định để so latency theo thời gian.
- User trải nghiệm có thể khác nhau; cân nhắc consistency nếu cùng user đi hai đường đọc có freshness semantics khác.
- Không expose experiment salt/secret trong logs nếu nó ảnh hưởng chống gaming.
- Đừng đưa checkout/inventory strong-consistency decisions vào thử nghiệm thiếu approval.

Nếu treatment và control cùng dùng source DB, treatment có thể làm chậm control; đây là **interference** phải đo, không giả các cohort độc lập.

## 42. Chọn test thời gian đủ dài để tránh bias

Một experiment 2 phút có thể chỉ đo:

- Caffeine L1 còn ấm.
- Redis L2 vẫn ấm từ trước.
- DB page cache đang tốt.
- Không có refresh/invalidation peak.
- Không có daily report traffic.

Nên gồm:

1. Warmup và steady-state.
2. Giờ cao điểm và thấp điểm.
3. Một chu kỳ TTL liên quan.
4. Workload gồm hot, warm và cold keys.
5. Rolling pod restart ít nhất một lần ở staging nếu relevant.
6. Data update/invalidation.
7. Source slow/error simulation an toàn.
8. Query/payload size distribution.
9. Tenant scope và security regression.
10. Ngưỡng confidence/sample size và thống kê test phù hợp.

**Kỳ test nên theo biến động workload**, không chọn một số ngày “chuẩn” chung cho mọi region.

## 43. Đừng đo quyết định retire bằng một metric hit rate duy nhất

Một dashboard compare **control/treatment** nên có:

| Metric | Vì sao cần |
| --- | --- |
| Eligible request QPS | Mẫu số và traffic mix |
| Cache usable hit | Những reads thực sự tránh nguồn |
| Source physical attempts | Tránh nhầm logical request với DB calls |
| Source CPU/IO/pool wait | Biết tải tài nguyên tăng |
| API p95/p99 | Trải nghiệm người dùng |
| User-visible 5xx/degraded | Availability |
| Freshness/minRevision violations | Độ mới, read-your-writes |
| Cache errors/retries | Chất lượng dependency |
| L1 heap/GC | Chi phí Caffeine |
| Redis bytes/CPU/evictions | Chi phí L2 |
| Invalidation lag/backlog | Consistency tax |
| Data scope/authz errors | Bảo mật |
| Cost estimate confidence | Savings có đo được không |
| Rollback duration | Khả năng phục hồi khi kết quả xấu |

**Nếu treatment giảm Redis calls nhưng tăng DB p99 từ 100ms lên 900ms**, region có thể vẫn đáng giữ dù bill Redis cao.

## 44. Micrometer: công cụ đo cho review theo region

Ví dụ tự instrument adapter, không phụ thuộc mọi cache provider có sẵn metrics:

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.Timer;

import java.time.Duration;
import java.util.Set;

final class RegionReviewMetrics {
    private static final Set<String> OUTCOMES =
        Set.of("hit_usable", "miss", "invalid", "error");

    private final MeterRegistry registry;

    RegionReviewMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    void lookup(String region, String tier, String outcome) {
        String safe = OUTCOMES.contains(outcome)
            ? outcome : "error";

        Counter.builder("app.cache.region.lookup")
            .tag("region", region)
            .tag("tier", tier)
            .tag("outcome", safe)
            .register(registry)
            .increment();
    }

    void sourceAttempt(String region, String reason) {
        Counter.builder("app.source.attempt")
            .tag("region", region)
            .tag("reason", reason)
            .register(registry)
            .increment();
    }

    void latency(String region, String path, Duration elapsed) {
        Timer.builder("app.cache.path.duration")
            .tag("region", region)
            .tag("path", path)
            .register(registry)
            .record(elapsed);
    }
}
```

**Ví dụ là skeleton giáo dục**. Trong ứng dụng thật:

- Allowlist `region`, `tier`, `reason`, `path` để giới hạn cardinality.
- Dùng duration/histogram bucket hợp SLO.
- Đếm logical cache lookup **một lần**, không double count retry.
- Phân biệt source started vs completed/failed và actual physical attempts.
- Không gắn raw key/user/tenant/exception text vào labels.
- Kiểm tên series Prometheus thật theo Micrometer registry/exporter/version.
- Không coi metric tự instrument này là sự thật nếu bypass path không được instrument.

## 45. PromQL: đếm lưu lượng và hit usable của từng region

Giả sử Micrometer export:

```text
app_cache_region_lookup_total{
    region="product_card",
    tier="l2",
    outcome="hit_usable|miss|invalid|error"
}
```

Lượt lookup/s của region:

```promql
sum by (region, tier) (
  rate(app_cache_region_lookup_total[5m])
)
```

Usable hit ratio trên **mọi logical lookups đã phân loại**:

```promql
sum by (region, tier) (
  rate(app_cache_region_lookup_total{
    outcome="hit_usable"
  }[5m])
)
/
clamp_min(
  sum by (region, tier) (
    rate(app_cache_region_lookup_total[5m])
  ),
  1e-9
)
```

Giả sử mỗi lookup có đúng một final outcome. Khi region không có traffic, denominator gần 0 có thể làm dashboard hiển thị 0 hoặc thiếu series; thêm **minimum-traffic check** để không kết luận “region vô dụng” từ thiếu dữ liệu.

## 46. PromQL: đo source work do cache miss/bypass

Ví dụ:

```text
app_source_attempt_total{
    region="product_card",
    reason="cache_miss|cache_error|retire_canary|refresh|other"
}
```

Source QPS theo lý do:

```promql
sum by (region, reason) (
  rate(app_source_attempt_total[5m])
)
```

Compare cache-enabled và canary treatment cần metric request cohort riêng ở **API/loader boundary**, không chỉ nhìn `reason=retire_canary` nếu source có những operation khác.

Một chỉ số “saved work” **không thể trực tiếp đếm mỗi time cache hit** trừ khi xác minh cached result thật sự tránh nguồn. Đối với truy vấn nguồn đắt, có thể thêm measured cost per source operation/class và sampling trace query.

## 47. PromQL: memory, eviction và invalidation cost

Ví dụ nếu Redis exporter có các series tương ứng:

```promql
sum by (instance) (
  rate(redis_evicted_keys_total[5m])
)
```

```promql
redis_memory_used_bytes
```

Với Caffeine trong app, metrics tên có thể khác do registry; nếu có `cache_size` và `cache_evictions_total` hãy xác minh tags/cache manager binding thực.

Không lấy Redis `evicted_keys` server-wide rồi quy hết cho một region trong shared Redis. Nếu có cache prefix classification thống kê riêng, phải thận trọng chi phí/key scan; không chạy lệnh `KEYS *` trên production để đánh giá tốn bộ nhớ.

### Invalidation overhead

Đo:

- `cache_invalidation_event_total`.
- `cache_invalidation_attempt_total` và failure.
- `cache_invalidation_pending`.
- `commit_to_visible_lag_seconds`.
- `stale_write_rejected_total`.
- Source write latency có/không invalidation.

Nếu một region ít read nhưng mỗi source write gửi hàng nghìn invalidations, nó có thể đang tạo **write amplification** đáng kể.

## 48. Trace một request HIT và một request bypass

Ví dụ:

```text
Cached path:
HTTP GET /products/{id}              10ms
  authorization                      2ms
  Caffeine get                        0.3ms HIT
  response projection                 2ms
  other overhead                      ...

Bypass path:
HTTP GET /products/{id}              35ms
  authorization                      2ms
  source bulkhead wait                2ms
  PostgreSQL read                    20ms
  response projection                 2ms
  other overhead                      ...
```

Các durations chỉ minh họa; spans có thể overlap và tổng không khớp chính xác do overhead.

Gắn trace attributes cardinality thấp:

```text
cache.region = product_card
cache.tier = l1
cache.outcome = hit_usable
cache.experiment = control
source.reason = retire_canary
config.revision = stable-revision
```

Các tên này là **custom schema ví dụ**, không khẳng định OTel chuẩn mặc định. Không đưa raw key/PII, tenant/user IDs vào attributes nếu chưa có privacy policy.

## 49. L2 retirement phải xem đóng góp vào restart và outage

Một thử nghiệm chỉ tắt L2 ở steady state có thể đạt SLO. Nhưng khi Caffeine L1 mất sau 20 pods restart, Redis L2 có thể đang là bộ đệm nguồn duy nhất. Cần đo:

```text
Steady:
    L1 usable hit = 97%
    L2 conditional hit = 90%

Rolling deployment:
    L1 usable hit may drop temporarily to 30%
    L2 conditional hit can remain high
```

Nếu tắt L2, source candidates có thể tăng mạnh trong rollout dù steady-state delta nhỏ.

Kịch bản bắt buộc trước L2 retire:

- One-pod cold restart.
- Rolling deployment nhiều pods.
- Pod autoscaling.
- Redis/outside cache latency spikes.
- Daily workload chuyển hot keys.
- Multi-JVM hot-key miss.
- DB maintenance/replica failover.

**Cache có thể cung cấp giá trị ở tail scenarios hơn là average throughput.**

## 50. Nếu gỡ Caffeine L1 nhưng giữ Redis L2

Tác động dự kiến:

- Mọi request trước đó hit local giờ cần Redis GET.
- Redis network QPS và tail latency tăng.
- Redis connection/pool saturation có thể xuất hiện.
- Caffeine heap/GC giảm; JVM footprint nhỏ hơn.
- Redis L2 hit ratio conditional thay đổi denominator.
- Multi-JVM consistency có thể đơn giản hơn vì giảm stale L1.
- Source loads có thể không tăng lớn nếu Redis rất khỏe, nhưng sẽ tăng khi Redis unavailable.

Một thí nghiệm đúng phải đo:

\[
\Delta Q_{\text{Redis}}\approx
Q_{\text{former L1 usable hits}}
\]

trong giả định đơn giản rằng mọi former L1 hit nay đi Redis. Nhưng hãy đo actual Redis commands, vì request paths có thể thay đổi và Redis retry tạo amplification.

**Một cải thiện heap không tự chứng minh gỡ L1 là tốt** nếu Redis RTT/p99 hoặc network bill tăng mạnh.

## 51. Nếu gỡ Redis L2 nhưng giữ Caffeine L1

Tác động dự kiến:

- Redis RAM/CPU/network có thể giảm.
- L1 cold misses phải đi source hoặc tầng cache khác.
- Cross-JVM reuse giảm.
- Source QPS/connection pool/compute tăng.
- Single-flight Caffeine trong một JVM **không** bảo vệ toàn cụm.
- Source failover và cold deployments dễ bị burst.
- Invalidation pipeline có thể đơn giản hơn, nhưng cần xem L1 local invalidation vẫn hoạt động.
- Nếu Caffeine không nhận được event revoke/change, L1 correctness risk vẫn còn.

**Điều kiện retire L2** phải gồm source capacity dưới failure/restart load, không chỉ source QPS steady-state.

## 52. Đánh giá xóa caching cả hai tầng

Nếu không còn cache L1/L2, trước hết phải xác minh:

- Database query/HTTP source có throughput và latency budget phù hợp.
- Source vẫn được bảo vệ bằng bulkhead/rate limit.
- Không mất negative caching bảo vệ enumeration/polling.
- Không làm upstream API hết rate quota.
- Endpoint không trở thành N+1 queries.
- Query read replica hoặc materialized view có đúng freshness.
- Authorization và tenant predicates vẫn ở source.
- Response/request deadlines có thể đáp ứng.
- Tải nguồn khi autoscale/peak không vượt dự phòng.
- Incident/retry storms không phá hệ thống.
- Operational cost savings có thật sau hạ instance size/giảm pods.

**Một cache region được retire vì performance cải thiện là tin tốt nếu nguồn thực sự đáp ứng được**, nhưng chỉ được kết luận sau canary có guardrails.

## 53. Không gộp một result cache với một state store quan trọng

Một Redis instance có thể chứa:

```text
product_result_cache
permission_generation
idempotency_dedup_marker
distributed_lock_lease
session_state
```

Một số keys không phải best-effort result cache. Nếu “region ít dùng” là `idempotency_dedup_marker`, xóa nó có thể làm event redelivery tạo double effect dù hit rate rất thấp.

Phân loại:

| Loại | Tiêu chí retire |
| --- | --- |
| Best-effort cache-aside | Có source authoritative và bounded fallback |
| Authorization decision cache | Revocation/fail-closed và security review |
| Lock/lease | Coordination semantics, fencing, failure modes |
| Dedup/idempotency marker | Replay window + durable identity/outcome |
| Session state | Authentication/session contract |
| Materialized projection | Rebuild pipeline, watermark, durable source |
| Rate-limit counter | Enforcement security/abuse semantics |
| Ordinary key-value source | Không được coi là cache có thể evict |

**Không đánh giá mọi Redis key bằng “hit rate so với memory”**. Loại data quyết định điều kiện an toàn.

## 54. Khi một region trùng lặp với materialized view

Ví dụ cũ:

```text
merchantDashboard Redis:
    cache SQL SUM/COUNT over orders
    TTL=10s
    invalidation on many order events
```

Hệ thống mới có:

```text
merchantMetricsDaily PostgreSQL projection:
    incremental aggregate by tenant/merchant/day
    CDC watermark
    indexed read, p99=15ms
```

Có thể thay query result cache bằng đọc trực tiếp projection nếu:

- View có completeness/freshness contract đáp ứng.
- Source query cost thấp sau index.
- Traffic QPS đủ nguồn chịu.
- Projection được cập nhật/rebuild sau CDC events.
- Không xuất số liệu cũ do watermark lag.
- Tenant authorization trong query/read model đúng.
- Cache bypass không chuyển từ aggregate stale 10s sang projection stale 5 phút.

Đôi khi giải pháp tốt là **giữ một Caffeine L1 rất nhỏ trên projection** thay vì Redis L2 nhiều invalidation; cần A/B thử.

## 55. Hợp nhất regions: tránh duplicate storage và invalidation

Hai regions:

```text
productCardSummary: key tenant+product, TTL 30s
productListCard:    key tenant+product, TTL 30s
```

Nếu cả hai dùng **đúng cùng DTO/visibility/source revision**, có thể hợp nhất để giảm duplicate entries. Nhưng:

- Summary view có thể ẩn giá mua, list view chứa giá khác.
- Quyền người dùng có thể khác.
- Locale/currency/schema có thể khác.
- Một region refresh nhanh hơn.
- Invalidation dependencies khác.
- Cache hit từ một role không được reuse cho role khác.
- API field projections có thể khác response semantics.

**Chỉ hợp nhất khi payload và quyền tái sử dụng được chứng minh**, hoặc cache raw tenant entity trong protected layer rồi filter per request với boundaries được kiểm soát.

## 56. Tối ưu TTL thường tốt hơn xóa toàn region

Nếu cache ít HIT vì expiration quá sớm:

```text
Requests/key every 15s
Current physical TTL 5s
Business maxAge 60s
Invalidation reliable
```

Tăng TTL lên 20s **có thể** tạo reuse tốt hơn, nhưng phải thử:

- Độ mới thực tế và hardExpiresAt.
- Invalidation after source commit.
- Redis memory residency/eviction.
- Negative cache creation behavior.
- Jitter/soft refresh.
- Rollback old entries.
- Source QPS and p99.

Nếu tăng TTL làm hit ratio tăng nhưng giữ outdated price hoặc permission quá lâu, **không chấp nhận**. Với dữ liệu nhạy cảm, freshness/security là hard guardrail.

## 57. Tối ưu key cardinality trước khi kết luận cache vô dụng

Một key:

```text
t:tenant-A:merchant:17:
filters=sort-by-created&page=0&limit=20&
locale=vi-VN&currency=VND&role=viewer
```

Có thể bị tạo thành nhiều bản khi:

- Query params đổi thứ tự nhưng semantics giống.
- Default filter explicit/implicit không được canonicalize.
- Unicode/casing khác trong IDs.
- Timestamp chi tiết đến milliseconds không cần thiết.
- Pagination/sort làm hàng nghìn variants ít reuse.
- Role được gắn quá cụ thể hoặc thiếu scope.
- Prefix/schema version thay liên tục.

Hướng cải thiện:

- Canonical typed query identity.
- Normalize chỉ khi semantics cho phép.
- Cache aggregate/materialized buckets thay mọi arbitrary filter combination.
- Admission cho keys có reuse.
- Giảm payload hoặc field projection.
- Giữ tenant/permission scope đúng khi hợp nhất.

**Không cắt tenant/user scope khỏi key chỉ để tăng hit ratio**. Đó là đường dẫn tới cross-tenant leakage.

## 58. Tối ưu capacity và admission trước khi retire

Một region có:

```text
100.000 unique keys/day
95% keys read once
Caffeine maxEntries=200.000
Redis stores all payloads with TTL 24h
```

Có thể đang giữ dữ liệu cold không đem lại hit. Thử:

- Giảm `maximumSize`/`maximumWeight`.
- Caffeine admission/eviction phù hợp workload.
- Bypass oversize values.
- Không cache one-off report keys.
- Lưu hot subset theo business.
- Sử dụng negative TTL khác positive TTL.
- Giảm Redis TTL physical dưới hard deadline.
- Tách hot regions khỏi noisy neighbors.
- Dùng sampled capacity curves trước khi đổi.

**Một region có thể đáng giữ với 1/10 dung lượng cũ**. Tối ưu chi phí đôi khi ít rủi ro hơn xóa hẳn.

## 59. Thời điểm review: cố định và theo sự kiện

Một cadence gợi ý, không phải bắt buộc:

| Khi nào | Mục tiêu |
| --- | --- |
| Hàng tuần | Quan sát anomalies: error, eviction, memory, source QPS |
| Hàng tháng | Review regions lớn hoặc rủi ro cao, tính benefit/cost |
| Hàng quý | Rà soát mọi regions, owners, unused candidates |
| Sau product sunset | Xác minh vùng cache của feature cũ |
| Sau DB/materialization optimization | Đo incremental avoided work mới |
| Sau Redis instance resize/cost change | Kiểm savings/capacity headroom |
| Sau stale/security incident | Kiểm hợp đồng và có cần disable region |
| Sau traffic pattern shift | Rà soát TTL/capacity/admission |
| Sau đổi Redis topology/hạ tầng | So per-shard cost và failure protection |
| Trước capacity budget renewal | Xác định regions cần giữ hoặc thu gọn |

**Đánh giá theo sự kiện** thường quan trọng không kém calendar review; một region đúng năm trước có thể không đúng sau khi data pipeline đổi.

## 60. Chuẩn hóa biên bản review và ownership

Một template ngắn:

```text
Region:
Owner:
Business capability:
Source of truth:
Review window:
Next review:
Traffic and cohorts:
Usable hits / error rate:
Avoided source work (measured/estimated):
Incremental CPU/RAM/network cost:
Operational code/invalidation complexity:
Freshness/security risks:
Alternative path:
Safe source budget:
Experiment design (control/treatment):
Decision:
Approval:
Rollback owner/runbook:
Post-decision metrics:
```

Một biên bản tốt có **link/citation tới dashboard/traces trong hệ thống nội bộ** và phiên bản cấu hình, thay vì chỉ ảnh chụp một biểu đồ. Không cần lưu raw cache keys hoặc PII để chứng minh hiệu quả.

### Vai trò phê duyệt

- Business owner: freshness/SLO/user impact.
- Engineering owner: source correctness và code removal.
- SRE/platform: Redis/DB capacity, error budget, rollout.
- Security/privacy nếu data chứa thông tin nhạy cảm.
- Data owner nếu cache liên quan projections/analytics.

Không phải mọi thay đổi cần một hội đồng; quy trình nên **tương xứng rủi ro**.

## 61. Thiết kế cảnh báo khi thử retire một region

Khi treatment bypass cache, cần cảnh báo:

- `source_attempts_per_sec` vượt preflight budget.
- DB connection pool wait/inflight tăng bất thường.
- API p99/timeout/degraded vượt guardrail.
- Downstream 429/5xx hoặc rate quota cạn.
- User-visible correctness/freshness differences.
- Tenant scope mismatch, 403/404 changes bất thường.
- Retry amplification và circuit breaker opens.
- GC/heap hoặc Redis memory nếu thực nghiệm đổi tier.
- Unexpected backend GET/SET vẫn còn ở region định retire.
- Unknown callers hoặc background jobs dùng key prefix cũ.

**Ngưỡng phải gắn với SLO/source headroom thực**, ví dụ “abort khi DB inflight vượt 80% safe capacity trong 5 phút” chỉ là một rule nếu đã đo 80% có ý nghĩa. Không copy ngưỡng chung vào production.

## 62. Phân biệt một thay đổi có lợi với cannibalization

Ví dụ retire một Redis region làm RAM giảm, nhưng:

- Region khác bị evict ít hơn nên hit ratio tăng.
- Source QPS region bị retire tăng.
- Caffeine L1 bị giữ lâu hơn vì heap/GC tốt.
- DB pool queues tăng.
- Cache connection counts giảm.

Một kết quả “Redis memory giảm 500 MiB” không thể tự nhận là toàn hệ thống tốt hơn nếu source CPU tăng 40% và API p99 xấu.

Kết luận cần tính **whole-system delta**: source, cache, app, vận hành, user SLO và freshness. Đôi khi giảm một region giúp nhiều vùng còn lại hoạt động tốt hơn; đây cũng là giá trị cần đo, không chỉ bytes trực tiếp.

## 63. Một case định lượng: region thật sự nhỏ nhưng đang bảo vệ DB

Giả sử:

```text
Product query traffic         = 10.000 reads/s
Caffeine L1 usable hit         = 85%
Redis L2 conditional hit       = 90%
Source physical query budget   = 600/s
Source read time               = 200ms
```

Trong mô hình đơn giản:

\[
Q_{L2}=10.000(1-0{,}85)=1.500/s
\]

\[
Q_{\text{source,normal}}=1.500(1-0{,}90)=150/s
\]

Nếu gỡ Redis L2 mà giữ Caffeine L1:

\[
Q_{\text{source,without L2}}\approx1.500/s
\]

Gấp **10 lần** baseline và **2,5 lần** safe budget. Dù Redis L2 chỉ nhận 15% API requests, nó vẫn tránh khoảng 1.350 source candidates/s.

### Concurrency

Nếu source read giữ slot ~200ms:

\[
L_{\text{normal}}\approx150\times0{,}2=30
\]

\[
L_{\text{without L2}}\approx1.500\times0{,}2=300
\]

Nếu source chỉ chịu 100 concurrent reads, treatment không an toàn nếu không có coalescing, limiter hoặc query/source optimization.

**Decision: KEEP/TUNE**, không retire dựa trên 15% L2 traffic. Các phép tính là mô hình candidates; actual physical queries cần xác minh ở source boundary.

## 64. Một case định lượng: cache kết quả rẻ và tốn RAM

Giả sử region `searchSuggestion`:

```text
Queries/day                    2.000.000
Usable hit                     3%
Unique keys/day                1.700.000
Average Redis resident bytes   1.200 bytes/key
Source query p99               4ms
Cache lookup p99               2ms
Cache invalidation events/day  900.000
Source spare query capacity    High (đã đo)
```

Usable hits/ngày:

\[
2.000.000\times0{,}03=60.000
\]

Số resident bytes nếu giả toàn bộ 1,7 triệu keys cùng tồn tại:

\[
1.700.000\times1.200
=2.040.000.000\text{ bytes}
\approx1{,}90\text{ GiB}
\]

Đây là **upper-bound scenario từ concurrent residency giả định**; không phải mọi unique daily key sẽ sống đồng thời nếu TTL ngắn/eviction xảy ra. Cần đo actual occupied bytes.

Nếu loại bỏ cache, source có thể tăng khoảng 60.000 queries/ngày nếu mỗi hit tránh đúng một query, trung bình:

\[
60.000/86.400\approx0{,}69\text{ queries/s}
\]

Tuy nhiên peak skew có thể lớn hơn average; phải đo. Với nguồn nhanh/còn headroom, và invalidation rất nhiều, region này là ứng viên **TUNE hoặc RETIRE có canary**. Không quyết định chỉ từ p99 4ms vs 2ms nếu user latency objective rất nghiêm.

## 65. Một case định lượng: region ít dùng nhưng peak-critical

Ví dụ region `monthlySettlementPreview`:

```text
Daily average requests        10
End-of-month requests         100.000 trong 1 giờ
Source cost                   500ms mỗi query
Cache usable hit at peak      95%
Source safe QPS               10/s
```

Trong 1 giờ:

\[
Q_{\text{peak}}\approx100.000/3.600=27{,}78/s
\]

Nếu không cache và mỗi request mở nguồn, peak vượt source budget 10/s.

Nếu cache tránh 95% ở peak:

\[
Q_{\text{source,peak}}\approx27{,}78(1-0{,}95)=1{,}39/s
\]

Đây là mô hình lý tưởng nếu mỗi miss tạo một query, source capacity 10/s. Region có thể gần như “không dùng” phần lớn tháng nhưng **rất cần thiết** khi đóng sổ. Thời gian quan sát review phải bao phủ peak, và không retire khi thiếu sự kiện đại diện.

## 66. Đánh giá độ tin cậy của dữ liệu observability

Một scorecard cần ghi độ tin cậy:

| Mức | Bằng chứng |
| --- | --- |
| **HIGH** | Instrumented request/source boundaries, đủ chu kỳ, controlled experiment |
| **MEDIUM** | Counters đầy đủ, chi phí nguồn ước lượng với đo mẫu, chưa có canary |
| **LOW** | Chỉ có Redis server metrics, chưa biết consumers hoặc source work |
| **UNKNOWN** | Thiếu metrics, counter reset, telemetry lỗi hoặc traffic không đại diện |

Cách xử lý:

- HIGH: có thể quyết định dựa trên guardrails.
- MEDIUM: chuẩn bị canary/staging để xác minh.
- LOW: ưu tiên observability và ownership.
- UNKNOWN: không ghi “0 hit”, không retire khi có critical unknowns.

**Không đưa missing values thành số 0 trong báo cáo**, vì làm đánh giá sai về lượng truy cập và lợi ích.
## 67. Retire là một quá trình có nhiều bước, không phải một lệnh xóa Redis

Một lộ trình an toàn có thể chia thành sáu trạng thái:

```text
ACTIVE
  -> MEASURING
  -> BYPASS_CANARY
  -> BYPASS_ALL
  -> CODE_RETIRED
  -> CACHE_DATA_EXPIRED / CLEANED
```

Ở mỗi trạng thái phải biết:

- Mã ứng dụng nào còn đọc/ghi region.
- Cache entries cũ có thể sống đến khi nào.
- Cấu hình region còn được tạo bởi manager nào.
- Traffic nguồn bị ảnh hưởng bao nhiêu.
- Rollback có thể thực hiện bằng flag hay cần redeploy.
- Monitoring/alerts phải tồn tại tới khi nào.
- Background jobs/CDC consumers có còn phát invalidation.
- Cơ chế authorization/freshness còn được bảo vệ không.

**Gỡ annotation không tự xóa Redis keys cũ; xóa keys cũ không chứng minh không còn code gọi region.**

## 68. Giai đoạn shadow/measurement khi chưa được phép bypass rộng

Khi chưa đủ source headroom, có thể đo trước:

- Cache HIT/MISS và usable snapshot metadata.
- Source cost trên **các cache misses tự nhiên**.
- Small, bounded synthetic source probes nếu được phép.
- DB EXPLAIN/query stats hoặc profiling trên môi trường riêng.
- Simulated replay workload trong staging.
- Memory occupancy và key reuse sample.
- Invalidation and serialization overhead.

**Shadow read** (thực hiện source read ngoài đường phục vụ client) có thể hữu ích để so correctness, nhưng vẫn tiêu DB QPS, có thể có side effects ở source nếu API không thật sự read-only, và dễ tạo tải khổng lồ. Chỉ dùng với budget riêng và các phép đọc idempotent đã xác minh.

### Giới hạn của shadow

Nó không đo đầy đủ user latency của bypass path vì response vẫn đến từ cache; cũng không tự chứng minh treatment có thể chạy 100% traffic. **Cần một canary thực hoặc load test tương đương để xác nhận tác động.**

## 69. Giai đoạn chỉ ngừng ghi cache có thể khác ngừng đọc cache

Có đội chọn:

```text
Stop cache PUT/refresh:
    existing entries gradually expire
    lookups continue until entries gone
```

Ưu điểm: hạn chế đột biến source loads so với bỏ toàn bộ HIT ngay lập tức. Nhưng:

- Redis keys có TTL dài có thể sống lâu hơn quan sát.
- Một số keys không có TTL sẽ không tự biến mất.
- Cache GET vẫn có thể trả stale/unsafe entries nếu validation yếu.
- Invalidation sau source commit vẫn phải giữ tới khi không còn entry có thể được phục vụ.
- Multiple app versions có thể vẫn ghi key.
- Source load tăng theo đường expiry/eviction, không đều theo thời gian.

**Chỉ dùng “stop writes first” nếu old cached values vẫn an toàn và có giới hạn freshness rõ**. Với lỗ hổng cross-tenant, phải chặn read sai ngay chứ không đợi TTL.

## 70. Giai đoạn bỏ đọc cache phải có quyền rollback

Tại 100% bypass:

- API vẫn phải kiểm authorization, minRevision và domain outcomes.
- Source loader có bounded rate/concurrency.
- Cache HIT counters về 0 là dự kiến, không có nghĩa metric pipeline hỏng.
- Bypass events phải được đếm.
- Source physical attempts và p99 cần theo dõi liên tục.
- Redis backend không còn nhận GET cho region, trừ background consumers/other services.
- Feature flag rollback phải còn hoạt động trong grace window.
- Quy trình rollback phải tránh hồi sinh old stale entries hoặc schema cũ.

### Một trường hợp rollback khó

Region cũ chứa payload serializer v3; sau khi code mới bỏ cache, source/view chuyển sang v4. Nếu bật lại flag và code cũ đọc v3 mà không validate, có thể trả dữ liệu sai. **Rollback không chỉ là bật lại cache**, cần bảo đảm key namespace/format/hard deadline vẫn tương thích.

## 71. Gỡ code Spring Cache phải kiểm mọi đường sử dụng

Một kế hoạch sau khi bypass đã ổn định:

1. Xác minh không còn `@Cacheable`/`@CachePut`/`@CacheEvict` hoặc native APIs cho region.
2. Kiểm scheduled refresh/warmup jobs.
3. Kiểm CDC/outbox invalidation consumers.
4. Kiểm source repository calls có được gộp thành một method không còn cache.
5. Không xóa policy checks trước cached method nếu chúng còn bảo vệ source access.
6. Kiểm `CacheManager` registration và cache-name map.
7. Xóa config TTL/maxSize/serializer chỉ khi không còn consumers.
8. Kiểm monitoring dashboards/alerts tham chiếu region.
9. Giữ regression tests cho source semantics và tenant scope.
10. Canary release và rollback plan khi code chính thức gỡ.

Không đổi một `@Cacheable` method thành method khác tên mà bỏ sót private call sites hoặc transaction behavior. **Sửa code gỡ cache phải được review như thay đổi đường đọc nghiệp vụ**, không chỉ dọn dependency.

## 72. Redis data cleanup: TTL trước, scoped cleanup sau nếu cần

Nếu keys cũ có TTL, lựa chọn ít rủi ro nhất thường là **ngừng ghi và để tự expire** theo policy/retention đã kiểm chứng.

Nếu cần thu hồi bộ nhớ sớm:

- Xác nhận prefix độc quyền cho region và không trùng service khác.
- Xác định key version/tenant scope.
- Kiểm tất cả app versions đã ngừng đọc/ghi.
- Có approval từ owner/backend operations.
- Dùng **batched SCAN + throttled UNLINK/DEL** với kiểm soát phạm vi khi thực hiện trong công cụ vận hành thích hợp.
- Xác nhận Redis Cluster có nhiều nodes và SCAN từng node hoặc client/tool hiểu Cluster.
- Giới hạn rate, số key, thời gian, metrics memory/latency.
- Không dùng `KEYS *` trên production lớn.
- Không dùng `FLUSHALL` trên shared Redis để retire một region.
- Không để script tự động xóa key có prefix mơ hồ mà không dry-run.

**Đây là checklist thiết kế runbook**, không có lệnh xóa được thực thi trong bài. Redis cache data có thể tồn tại trong snapshots/backups theo retention policy; nếu có nghĩa vụ deletion/privacy, cần xem lifecycle ngoài keyspace sống.

## 73. Caffeine L1 sau retirement: khi nào RAM thực sự được giải phóng?

Một ứng dụng có thể bỏ region khỏi code mới, nhưng:

- JVM cũ vẫn chạy bean/cache cũ.
- Static map giữ references.
- CacheManager còn tạo native cache khi tên được yêu cầu.
- Pending async refresh tasks còn giữ objects.
- In-flight requests còn tham chiếu cached values.
- JVM GC chưa thu hồi ngay.
- Rolling deployment chưa hoàn tất.

Kiểm RAM/GC sau **đủ số pod versions đã đổi**, không chỉ sau khi flag tắt. Với Caffeine native cache, `cleanUp()` không đồng nghĩa giải phóng toàn bộ heap ngay lập tức; cần đo retained objects/GC và số lượng cache instances.

**Savings của L1 nên kiểm ở mức heap/pod và replicas**, không suy từ `maximumSize` bị xóa khỏi một file cấu hình.

## 74. Giữ regression tests ngay cả khi cache đã bị gỡ

Một bài test chỉ kiểm Redis HIT trở nên lỗi thời sau retirement, nhưng các điều kiện sau vẫn bắt buộc:

- Tenant A/B cùng resource ID không bị trộn.
- Role/revocation được thực thi.
- Source `NOT_FOUND` khác `SOURCE_UNAVAILABLE`.
- Giá trị `COUNT=0` và collection rỗng được trả đúng.
- Read-your-writes/minRevision.
- Transaction source consistency.
- API status codes/response shape.
- Pagination/filter sort identity.
- Fault timeout/bulkhead.
- Retry idempotency cho source writes (nếu đường business liên quan).
- Tracing/metric source attempts.
- P99/availability/freshness SLO.

**Gỡ cache không phải gỡ kiểm thử bảo mật và nghiệp vụ**. Thực tế một số test correctness đơn giản hơn khi không còn cached stale state, nhưng source access vẫn cần kiểm.

## 75. Ma trận kiểm thử khi đánh giá và retire cache region

| Case | Thiết lập | Điều cần chứng minh |
| --- | --- | --- |
| 01 | Region không có traffic trong 7 ngày | Không kết luận unused nếu business cycle dài hơn |
| 02 | Counter missing hoặc exporter down | Không biến unknown thành zero |
| 03 | Physical HIT nhưng stale | Không tính usable hit |
| 04 | HIT nhưng wrong tenant | Chặn data leak, không tính benefit |
| 05 | Redis nil | MISS hợp lệ, không phải error |
| 06 | Redis timeout | ERROR và bounded fallback |
| 07 | Cache negative `NOT_FOUND` | Domain semantics và tenant scope đúng |
| 08 | Cache result `COUNT=0` | HIT value=0, không fake miss |
| 09 | Caffeine-only bypass | Redis QPS tăng được đo |
| 10 | Redis-only bypass | Source leaders/physical attempts tăng đúng |
| 11 | Both tiers bypass | Source budget và user p99 không vượt guardrail |
| 12 | Single hot key after bypass | Single-flight/limiter tránh stampede |
| 13 | High-cardinality cold keys | Admission/capacity experiment có ý nghĩa |
| 14 | Large payload/costly serialization | GC/RAM impact đo được |
| 15 | Query source optimized | Incremental value đo lại với query mới |
| 16 | Source QPS at peak | Treatment không quá safe capacity |
| 17 | Source concurrency/pool saturation | Có queue bounds và timeout |
| 18 | App rolling restart | L2 protect cold L1 được kiểm |
| 19 | App autoscale burst | Source permits theo replicas không vỡ budget |
| 20 | Downstream 429/5xx quota | Thử retreat không làm hết quota |
| 21 | Cache invalidation after source commit | Correctness khi giữ/tune/retire |
| 22 | Old loader stale-fill race | Revision guard vẫn hoạt động |
| 23 | Source read replica lag | Freshness/minRevision đúng |
| 24 | Bypass cohort assigned incorrectly | Không bypass authz hoặc leak tenant |
| 25 | Metrics labels include raw key | Test cardinality/privacy fail |
| 26 | Background job còn PUT vào region | Retire không được coi hoàn tất |
| 27 | Old Redis keys have no TTL | Cleanup explicit review, không auto delete |
| 28 | Key prefix collision | Không xóa region khác |
| 29 | `@Cacheable` self-invocation | Không lấy stats sai do proxy bypass |
| 30 | Different Caffeine managers | Xác minh đúng cache instance |
| 31 | Redis Cluster reshard | Bypass/degraded không fake source outcomes |
| 32 | Security-sensitive permission region | Revocation/fail-closed được giữ |
| 33 | Feature flag service unavailable | Safe default theo policy, không crash cascade |
| 34 | Canary p99 error threshold reached | Abort và rollback có kiểm chứng |
| 35 | Restart while bypass | No hidden dependency on old cache |
| 36 | Stale value after rollback | Không được phục vụ sai generation |
| 37 | Error budget consumed | Rollout dừng đúng rule |
| 38 | Cache cost billing is fixed-tier | Không tuyên bố tiết kiệm tiền chưa xác minh |
| 39 | Rare monthly report burst | Review bao phủ tháng/chu kỳ |
| 40 | Entire region retired | Config/code/metrics/keys lifecycle thống nhất |

**Một test “feature flag false → repository được gọi” không chứng minh an toàn dưới tải thật**. Cần test source saturation, concurrent misses và cross-tenant paths.

## 76. JUnit: unit test chọn bypass nhưng không bỏ kiểm quyền

Một skeleton:

```java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

// Phần này minh họa interface trong service,
// cần định nghĩa UserPrincipal, ProductKey, ProductCard,
// AccessPolicy, CachedReader, BoundedSourceLoader, Experiment.
class RegionRetirementFacadeTest {

    @Test
    void bypassStillRequiresAuthorization() {
        AccessPolicy policy = mock(AccessPolicy.class);
        CachedReader cached = mock(CachedReader.class);
        BoundedSourceLoader source = mock(BoundedSourceLoader.class);
        Experiment experiment = mock(Experiment.class);

        UserPrincipal user = new UserPrincipal("u1");
        ProductKey key = new ProductKey("tenant-A", "p42");

        doThrow(new AccessDeniedException("Forbidden"))
            .when(policy).assertCanRead(user, key);

        ProductFacade facade =
            new ProductFacade(policy, cached, source, experiment);

        assertThrows(
            AccessDeniedException.class,
            () -> facade.get(user, key)
        );

        verifyNoInteractions(cached, source);
    }
}
```

Đây là **pseudocode test fixture**: các classes/constructors cần được hiện thực trong code thật; không thể copy thành một test chạy độc lập khi chưa có domain objects.

Điều cần nhấn mạnh: trước cả khi chọn cohort cached/bypass, façade phải kiểm quyền. Một integration test cần chạy thêm **Spring proxy/Redis/Caffeine hit path thật**, không chỉ Mockito, để phát hiện authorization nằm nhầm trong method `@Cacheable`.

## 77. Kiểm thử source budget trong canary bằng đồng hồ và permits

Một acceptance test:

```text
Given:
    source safe rate = 500 physical reads/s
    source safe concurrency = 100
    steady source work = 300 reads/s
    bypass region expected delta = +800 reads/s at 100%

When:
    enable bypass for 1% traffic
    run peak-distribution replay in isolated staging
Then:
    source attempts <= safe budget for test conditions
    source inflight <= concurrency budget
    no unbounded queue/retry storm
    API freshness and authorization preserved
    source throttled requests produce explicit degraded outcome
    metrics distinguish cache miss from source rejected
```

Nếu ở treatment 1% thấy delta ~8/s, tăng lên 25% **có thể** tạo +200/s, đưa nguồn tới 500/s đúng trần, nhưng tail latency có thể tăng phi tuyến do queuing. Vì vậy, không extrapolate tuyến tính khi tiến gần saturation.

**Nguồn ở ngưỡng 500/s không đồng nghĩa source còn headroom để chịu một incident đồng thời**. Cần safety margin và chính sách rollback.

## 78. Runbook khi experiment retire làm nguồn quá tải

1. Xác định treatment allocation và thời điểm flag đổi.
2. Đo actual source physical attempts, concurrency và pool wait.
3. So API p99/5xx, downstream 429/503 và freshness.
4. Kiểm cache HIT/MISS/ERROR đã được phân loại.
5. Dừng ramp và quay về last safe allocation; không tiếp tục nếu error budget vượt.
6. Nếu cache path cũ có lỗi correctness/security, **không bật lại unsafe cache**; thay bằng protected degraded mode/source admission.
7. Giới hạn retries và nguồn vào bulkhead.
8. Tạm dừng background warmup/reconciliation không critical nếu có thẩm quyền/quy trình.
9. Xác minh source giảm load và phục hồi.
10. Kiểm keys/serializer/hard deadline trước khi rollback cached path.
11. Đánh giá cohort và key distribution làm ước lượng lệch.
12. Ghi lại experiment results, không tuyên bố region “không có lợi” khi test bị abort vì source capacity.
13. Thử tối ưu TTL/admission/query source nếu muốn giảm cost mà không gỡ.
14. Cập nhật runbook và review date.

**Không giải quyết DB overload bằng cách tăng timeout để giữ nhiều queries lâu hơn**, vì nó có thể làm queue/p99 xấu thêm.

## 79. Runbook khi region có hit rate đẹp nhưng user vẫn chậm

Một tình huống:

```text
Caffeine provider hitRate = 98%
API p99                  = 900ms
Redis GET p99            = 10ms
DB p99                   = 20ms
```

Các khả năng:

- 98% là hit của cache region ít quan trọng, còn endpoint chậm dùng region khác.
- HIT vật lý nhưng payload invalid làm source load.
- Serialization/JSON mapping rất lớn.
- Caffeine object mutation hoặc GC pauses.
- Authorization/external API khác đang chiếm p99.
- Prometheus denominator sai hoặc requests không đại diện.
- Single-flight follower waits/locks.
- Cache keys tạo từ quá nhiều dimensions, dẫn đến cache hit chỉ trong một cohort.

Hướng điều tra:

1. Xác nhận per-route/cache-region attribution.
2. Trace request chậm và branch thật.
3. Tách physical vs usable hits.
4. Đo deserialize/lock/follower wait.
5. Kiểm GC/CPU/executor saturation.
6. So controlled bypass tại source-safe scope.
7. Nếu region không ở critical path, có thể giảm capacity/retire; nếu có, tối ưu branch đúng.

**Cache HIT cao không thể che một user SLO tệ**. Đánh giá value dựa trên end-to-end latency và source protection.

## 80. Một quyết định KEEP cũng cần hành động vận hành

Giữ region không có nghĩa “không làm gì”. Review có thể kết luận:

```text
KEEP productCard Redis L2 because:
    avoids ~3.200 source candidates/s
    protects DB during L1 rolling restarts
    correctness version floor confirmed
    Redis incremental memory ~1 GiB per cluster (measured)
    no current viable source optimization

Actions:
    tighten cache key namespace version
    cap cold filter variants
    fix invalidation lag instrumentation
    measure per-shard memory and replicas
    set next review in 3 months
```

Kết luận KEEP có căn cứ giúp đội ngừng cuộc tranh luận lặp lại và bảo vệ resource budget. **Cache region có lợi cũng cần owner, cảnh báo và định kỳ đánh giá lại.**

## 81. Bài tập tổng hợp: review danh mục cache cho một SaaS

Một dịch vụ có:

```text
Module: DATA_CACHING
Spring Boot JVMs: 30
L1: Caffeine per JVM
L2: Redis Cluster, 3 master shards
Source: PostgreSQL read model, safe physical query budget 500/s

Business contracts:
    ProductCard       max data age 30s, tenant-specific
    MerchantDashboard max data age 15s, merchant authorization
    NegativeProduct   NOT_FOUND max age 5s, invalidate after CREATE
    PaymentDedup      exactly-once business identity at durable DB

Measured 30 days:
    ProductCard:
        40.000 reads/s at peak
        L1 usable hit=92%
        L2 conditional usable hit=95%
        Redis memory ~2 GiB allocated region-related
        Invalidation lag p99 <5s

    MerchantDashboard:
        800 reads/s at peak
        usable hit=8%
        each source query CPU-heavy, p99=700ms
        payload 1 MiB
        invalidation events 10.000/minute

    NegativeProduct:
        500 reads/s at peak
        usable negative hit=70%
        source lookup p99=2ms
        about 100 MiB Redis memory

    LegacySearchV1:
        no observed traffic for 45 days
        Redis memory ~800 MiB
        remaining keys may have TTL 180 days

    PaymentDedup:
        only 2 duplicate events/day
        Redis marker hit rate extremely low
        durable DB idempotency record exists
```

### Câu hỏi

1. Region nào có vẻ ít có lợi nhất từ số liệu hiện có?
2. Có thể kết luận LegacySearchV1 không còn caller chỉ vì 45 ngày không traffic không?
3. Với ProductCard, số L2 lookups/s ở peak là bao nhiêu?
4. ProductCard Redis L2 tránh khoảng bao nhiêu source candidates/s?
5. Xóa ProductCard Redis sẽ tác động DB budget 500/s như thế nào?
6. MerchantDashboard 8% hit nên xóa ngay không? Tại sao?
7. Nếu merchantDashboard có source p99 700ms, nên thử giải pháp nào trước?
8. Cần đo gì để định lượng invalidation cost?
9. NegativeProduct 70% hit với nguồn p99=2ms có thể ít giá trị nhưng vì sao chưa nên gỡ?
10. Negative cache phải phân biệt gì với Redis timeout?
11. PaymentDedup hit rate thấp có nghĩa marker được phép bị evict không?
12. Source DB durable idempotency record có thể thay đổi thiết kế marker thế nào?
13. Cache nào cần kiểm permission scope mạnh trước canary?
14. Nếu MerchantDashboard cached raw PII, review cần thêm bước nào?
15. Có thể coi 2 GiB Redis memory là chi phí incremental 2 GiB × unit bill không?
16. Nếu giảm ProductCard L1 capacity một nửa, nên monitor các biến nào?
17. Làm sao thiết kế experiment để so source query p99 với/không cache?
18. Những yếu tố theo chu kỳ tháng cần đưa vào review?
19. Viết điều kiện abort canary bảo vệ DB.
20. Vì sao feature flag disable không đủ nếu nguồn không có limiter?
21. Cần kiểm gì khi xóa `@Cacheable` khỏi một bean?
22. Làm sao dọn legacy Redis keys mà không tác động cache khác?
23. Nếu một consumer background còn ghi LegacySearchV1, quyết định thay đổi thế nào?
24. Khi Redis Cluster failover, số liệu steady-state có dự báo full impact không?
25. Hãy lập scorecard và quyết định KEEP/TUNE/MERGE/RETIRE/OBSERVE cho từng region.
26. Những số liệu nào là high/medium/low confidence?
27. Sau gỡ một region, cần theo dõi bao lâu và với guardrails nào?
28. Nếu canary có API p99 tốt hơn nhưng source QPS tăng gấp 4, nên làm gì?
29. Khi rollback, tại sao không được đọc lại old cached values vượt hard deadline?
30. Nêu ba dấu hiệu cho thấy “cache ROI dương” thực ra bị đo sai.

### Phân tích định lượng

Với ProductCard:

\[
Q_{L2}=40.000(1-0{,}92)=3.200/s
\]

\[
Q_{\text{source,baseline}}=3.200(1-0{,}95)=160/s
\]

Nếu bỏ Redis L2 mà giữ Caffeine L1:

\[
Q_{\text{source,candidates}}\approx3.200/s
\]

Tăng khoảng 3.040 candidates/s, cao gấp 20 lần baseline 160/s và gấp 6,4 lần safe source budget 500/s nếu mỗi candidate thành một physical query. **ProductCard Redis L2 nên được giữ hoặc tối ưu, không retire trực tiếp.**

MerchantDashboard: 8% của 800 peak reads/s là khoảng 64 usable hits/s. Nếu mỗi hit tránh một truy vấn nguồn 700ms p99 rất tốn CPU, 64/s có thể đáng kể; tuy nhiên nhiều keys 1 MiB và invalidation 10.000/min có thể tốn. Cần đo actual source CPU, query cost và working set; cân nhắc **TUNE/materialized view/size admission**.

NegativeProduct: 70% của 500/s là 350 negative lookups tránh source nếu cùng đơn vị và snapshot hợp lệ. Nguồn 2ms vẫn có thể chịu được nếu capacity đủ, nhưng negative cache cũng có thể chống enumeration/peak. **Cần canary có giới hạn**, không chỉ nhìn latency.

LegacySearchV1: ứng viên retire rõ nhất, nhưng 45 ngày có thể bỏ sót quý/feature fallback. Cần owner confirmation và instrument background consumers.

PaymentDedup: **không được đánh giá như best-effort cache**. Vì durable DB idempotency record đã có, có thể cân nhắc Redis marker chỉ là optimization, nhưng phải test replay window/unknown outcome/ordering trước khi bỏ; không cho Redis eviction phá business correctness.

## 82. Bảng nghiệm thu một quyết định RETIRE

| Điều kiện | Bằng chứng cần có |
| --- | --- |
| Không còn benefits cần thiết | Source cost/latency đã đo, đầy đủ chu kỳ |
| Source đủ capacity | Physical attempts/concurrency + headroom ở peak |
| Source correctness | Domain, tenant, permissions, revisions |
| Fault tolerance | Redis/DB failures, bounded retries/bulkhead |
| Canary có kết quả | Control vs treatment cùng điều kiện, sufficient traffic |
| Source workload không lệch | Query/tenant/peak distribution được xem |
| User SLO đạt | p99, availability và freshness |
| Cost delta có thật | RAM/bill/headroom/maintenance phân loại |
| Background dependencies rõ | Jobs, mobile clients, other services |
| Rollback an toàn | Flag/code, namespace/schema, old entries deadline |
| Cleanup có phạm vi | Region prefix, TTL/SCAN plan, no FLUSHALL |
| Monitoring hậu retirement | DB/Redis/API traces, alerts và owner |
| Audit decision | Review window, assumptions, approval |
| Security/legal | Privacy, retained sensitive cache artifacts, deletion |

**Đạt bảng này là cơ sở rollout, không phải bảo đảm tuyệt đối rằng workload tương lai sẽ không đổi.** Review vẫn phải được kích hoạt lại khi feature/source/traffic thay đổi.

## 83. Checklist định kỳ cho toàn danh mục cache

- [ ] Mỗi region có business owner, engineering owner và source of truth.
- [ ] Inventory đủ L1/L2/ORM/CDN/Redis native consumers.
- [ ] Đã xác minh source traffic theo active callers, gồm background jobs.
- [ ] Review window bao phủ peak/daily/monthly/seasonal workload phù hợp.
- [ ] Biết key scope theo tenant/user/role và representation.
- [ ] Có phân biệt HIT vật lý với HIT usable.
- [ ] MISS hợp lệ không bị gộp vào CACHE_UNAVAILABLE.
- [ ] Negative NOT_FOUND khác source timeout và permission denial.
- [ ] Zero/empty business values không bị coi là MISS.
- [ ] Đo actual physical source attempts và peak concurrency.
- [ ] Đo source work cost hiện hành sau index/materialization.
- [ ] Đo API latency p95/p99, không chỉ cache GET time.
- [ ] Đo freshness, minRevision và commit-to-visible lag.
- [ ] L1 Caffeine footprint nhân theo JVM replicas được xem xét.
- [ ] Redis RAM, replication/fragmentation và per-shard skew được đo.
- [ ] Metrics per region có units/denominators rõ.
- [ ] Invalidation/write amplification được phân tích.
- [ ] Key reuse/cardinality và oversized values được xem.
- [ ] Caching logic complexity, serializer migration và incident costs được ghi.
- [ ] Redis billing savings khác headroom savings được phân biệt.
- [ ] Regions low-hit nhưng high-source-cost được đánh giá riêng.
- [ ] Các state stores quan trọng không bị phân loại nhầm như cache best-effort.
- [ ] Đã xem alternatives: optimize source, materialization, TTL, admission, merge.
- [ ] Có decision KEEP/TUNE/MERGE/RETIRE/OBSERVE với lý do.
- [ ] Unknown data không được thay bằng số 0.
- [ ] Canary/bypass treatment được giới hạn theo source budget.
- [ ] Source bulkhead/rate limit và deadline tồn tại trước khi bypass.
- [ ] Có kill switch với audit và safe default.
- [ ] Control/treatment so trong cùng traffic/time window.
- [ ] Có test cold start, rolling deploy, autoscale và Redis outage.
- [ ] Có authorization/tenant/security regression tests.
- [ ] Có stop/rollback thresholds đã được owner phê duyệt.
- [ ] Sau retire, code/annotation/CacheManager/TTL/config được dọn có kiểm soát.
- [ ] Redis key cleanup theo TTL hoặc scoped operation được phê duyệt.
- [ ] Không chạy `FLUSHALL` hoặc `KEYS *` phá hoại trên shared production.
- [ ] Chỉ gỡ alerts/telemetry sau grace observation window.
- [ ] Ghi config revision và decision audit trail.
- [ ] Có ngày review kế tiếp khi KEEP/TUNE.
- [ ] Có runbook khi source quá tải hoặc cached rollback value đã stale.
- [ ] Đã kiểm các ràng buộc bảo mật, retention và dữ liệu riêng tư.

## 84. Quy tắc kết luận sau một vòng review

Một kết luận tốt không phải:

```text
Hit rate 4% -> cache vô dụng -> DELETE
```

Nên viết:

```text
Region legacy_customer_search:
    90 ngày không có active consumer đã được xác minh
    Source path hiện tại p99 18ms, peak headroom > dự kiến delta
    Redis keyspace dùng ~600 MiB (measured)
    Không có correctness-critical state
    Canary bypass từ 1% đến 100% qua một chu kỳ business: PASS
    Source p99/inflight dưới abort thresholds
    Không có cross-tenant mismatch hoặc stale regression
    Decision: RETIRE
    Cleanup: stop writes, grace window, expire scoped keys
    Rollback: old compatible cache path gated, hard deadlines enforced
    Owner/next check: ...
```

Các con số và quyết định trong ví dụ đều **giả định**; ý chính là làm rõ **bằng chứng**, **điều kiện** và **trách nhiệm**. Đối với region đang bảo vệ nguồn, một kết luận KEEP có dữ liệu định lượng cũng đáng giá như một quyết định RETIRE.

## Kết luận

**Đánh giá định kỳ vùng cache không còn mang lại lợi ích** là quy trình quản trị hiệu quả của từng cache region qua thời gian. Trong **DATA_CACHING**, cần đo cache giúp giảm bao nhiêu **độ trễ và công việc nguồn thực sự**, so với chi phí **RAM, CPU, network, invalidation, độ phức tạp và rủi ro dữ liệu cũ hoặc sai phạm vi**. Các chỉ số **hit rate, key count, Redis used memory** đều hữu ích nhưng không đủ nếu thiếu định nghĩa usable hit, incremental source work, peak behavior và source capacity.

Với **Caffeine**, tính chi phí mỗi JVM, GC và cold restart. Với **Redis**, đánh giá đóng góp của L2 sau L1, RAM/node, key churn và failover protection. Với **Spring Cache**, xác minh vùng thực sự được gọi qua `CacheManager`/proxy, kiểm authorization trên cache hit và không nghĩ rằng bỏ annotation tự giải quyết toàn bộ đường đọc. Với cache phân tán, cần bảo vệ single-flight, source bulkhead và deadline; với TTL/eviction/invalidation, cần giữ đúng hard freshness, version guard và read-your-writes contract.

Một region có thể được **giữ, tối ưu, hợp nhất, tạm quan sát hoặc ngừng sử dụng**. Nếu chọn ngừng, hãy dùng **guarded bypass, canary có control, đo source physical attempts, kiểm SLO/freshness/security, rollback an toàn và cleanup theo phạm vi**. Không dùng thao tác xóa toàn Redis hay tắt cache đột ngột để chứng minh hiệu quả. **Cache có giá trị khi nó còn tạo lợi ích đo được trong workload thực; cache được gỡ đúng cách khi hệ thống vẫn phục vụ an toàn, đúng dữ liệu và trong ngân sách nguồn sau khi không còn bản sao ấy.**
