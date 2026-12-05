# Xóa toàn bộ cache gây dồn tải vào nguồn

Một thao tác xóa cache có vẻ đơn giản: làm sạch entries cũ để ứng dụng đọc dữ liệu mới. Nhưng nếu hàng triệu keys cùng biến mất trong vài giây, mọi request tiếp theo đều trở thành cache miss. Những request trước đây được Caffeine, Redis hoặc một tầng cache khác phục vụ nay đồng loạt chạy xuống PostgreSQL, Elasticsearch hay API đối tác. Nguồn dữ liệu có thể phải xử lý lượng truy vấn cao gấp nhiều lần bình thường, connection pool cạn, hàng đợi tăng, p99 vượt deadline và retry tiếp tục khuếch đại tải. Một thao tác “làm mới dữ liệu” vì thế có thể gây outage rộng hơn chính sự cố đã khiến đội vận hành muốn xóa cache.

Hiện tượng này thường được gọi là **cache stampede**, **thundering herd** hoặc **cache avalanche** tùy cơ chế và phạm vi. Khi một key nóng hết hạn, nhiều request cùng nạp một value tạo stampede. Khi nhiều keys hết hạn đồng thời hoặc bị xóa hàng loạt, nhiều nhóm request cùng dồn xuống nguồn tạo avalanche. Một lệnh clear toàn bộ cache có thể kích hoạt cả hai.

Bài **“Xóa toàn bộ cache gây dồn tải vào nguồn”** thuộc chương **Lỗi thiết kế** của module **DATA_CACHING**. Mục tiêu của module là thiết kế cache để giảm độ trễ và tải nguồn dữ liệu mà vẫn kiểm soát **tính đúng đắn, độ mới và dung lượng**; thực hành cache key, TTL, eviction, invalidation, chống cache stampede, cache phân tán; áp dụng **Caffeine, Redis và Spring Cache** rồi đo hiệu quả vận hành. Bài này tập trung vào cách tránh xóa tràn lan, kiểm soát quá trình làm ấm lại cache, bảo vệ nguồn bằng single-flight/bulkhead/rate limit và phục hồi an toàn sau khi cache bị mất.

**Nguyên tắc quan trọng:** khi cache bị xóa, hệ thống phải có kế hoạch cho lượng request sẽ chuyển sang nguồn. Không được coi “clear cache thành công” là hoàn tất nếu chưa chứng minh nguồn chịu được tải miss sau đó.

## 1. Vì sao xóa toàn bộ cache có thể gây outage?

Một hệ thống đọc điển hình:

```text
HTTP request
  -> Caffeine L1 (local per JVM)
  -> Redis L2 (shared)
  -> PostgreSQL / downstream API (source of truth)
```

Khi L1 và L2 đang ấm, phần lớn request dừng ở cache. Nếu xóa cả hai tầng:

```text
Before:
  100.000 requests/s
  L1 + L2 serve 98.000 requests/s
  source receives about 2.000 requests/s

After global clear:
  L1 = empty
  L2 = empty
  nearly every eligible request becomes a source candidate
```

Nguồn có thể bất ngờ nhận gần 100.000 requests/s thay vì 2.000. Đây là **tăng 50 lần** trong ví dụ. Nếu mỗi query giữ connection 200 ms, lượng công việc đồng thời có thể tăng rất nhanh, dẫn tới cạn connection pool, CPU/IO saturation và queue buildup.

Không phải mọi request đều nhất thiết tạo một truy vấn nguồn: một số được gộp bằng single-flight, một số bị bulkhead từ chối, một số route khác không cache. Nhưng **nếu không có cơ chế bảo vệ, clear cache biến lưu lượng đã được làm phẳng thành một đợt tải đột biến**.

## 2. Phân biệt cache miss bình thường với cache avalanche

| Hiện tượng | Phạm vi | Nguyên nhân thường gặp | Dấu hiệu |
| --- | --- | --- | --- |
| Single-key stampede | Một vài key nóng | Key hết hạn, bị evict hoặc bị xóa | Nhiều loader cùng chạy cho một key |
| Cache avalanche | Nhiều keys/regions | TTL đồng bộ, flush, deploy, restart | Miss rate và source QPS tăng diện rộng |
| Cold-start storm | Một hoặc nhiều JVM | Pod restart/scale-out, L1 rỗng | L1 miss tăng, L2 có thể vẫn hit |
| L2 outage fallback storm | Nhiều pods | Redis timeout/cluster failure | L2 errors tăng và source fallback tăng |
| Hot-key refill loop | Một key/nhóm key | Value lớn, admission/eviction lặp | Cùng key liên tục miss/load/evict |
| Retry storm | Nhiều requests | Retry đồng loạt sau timeout | Physical attempts lớn hơn logical loads |

Các hiện tượng có thể cùng xảy ra. Ví dụ flush Redis làm L2 cold, trong khi rolling deployment cũng làm Caffeine L1 cold. Sau đó source chậm, clients retry và biến avalanche thành retry storm.

**Không dùng một metric `cache_miss_total` để đại diện cho tất cả.** Cần phân biệt backend MISS, backend ERROR, expiration, eviction, explicit invalidation, cold-start và fallback origin.

## 3. Những thao tác nào có thể làm cache cold diện rộng?

- Redis `FLUSHALL` xóa keyspace trên toàn bộ databases của instance.
- Redis `FLUSHDB` xóa keyspace của database được chọn.
- Xóa toàn bộ keys theo prefix của service/region.
- `@CacheEvict(allEntries = true)` hoặc `Cache.clear()` trên một region lớn.
- Xóa toàn bộ Caffeine entries khi một pod nhận event clear.
- Thay cache namespace/version khiến mọi lookup bắt đầu ở keyspace mới.
- Đổi serializer/key format làm entries cũ không đọc được.
- Restart đồng loạt mọi JVM khiến toàn bộ L1 mất.
- Redis failover/restore/reshard hoặc mất node chứa nhiều hot keys.
- TTL đồng bộ làm một lượng lớn entries hết hạn cùng thời điểm.
- Rebuild data projection rồi invalidate toàn bộ cache phụ thuộc.
- Deploy code mới thay key dimensions hoặc tenant/view scope.

**Đổi prefix không xóa bytes cũ**, nhưng với application mới, keyspace mới gần như cold. Cả hai đều có thể làm nguồn chịu tải tăng.

## 4. Một phép tính đơn giản để nhìn thấy quy mô

Giả sử API nhận 20.000 read requests/s. Trong điều kiện bình thường:

- L1 usable hit = 90%.
- Redis L2 conditional usable hit = 90% trên các request L1 miss.
- Mỗi source load trung bình cần một physical query (giả định để tính).

Khi đó:

\[
Q_{L2}=20.000(1-0{,}90)=2.000/s
\]

\[
Q_{\text{source,normal}}=2.000(1-0{,}90)=200/s
\]

Nếu xóa cả L1 và L2:

\[
Q_{\text{source,candidate}}\approx20.000/s
\]

Nguồn phải nhận khoảng **100 lần** số candidate so với bình thường, trước khi tính single-flight và limiter.

Nếu query giữ một connection trung bình 300 ms:

\[
L=\lambda W=20.000\times0{,}3=6.000
\]

Theo Little’s Law, có thể có khoảng **6.000 source operations in-flight** nếu toàn bộ candidates đều được nhận và service time giữ ở 300 ms. Thực tế khi quá tải, latency tăng, nên concurrency và queue có thể còn tệ hơn.

**Đây là phép tính capacity, không phải dự báo chính xác nếu chưa đo workload.** Một loader có thể chạy nhiều SQL queries; retries có thể làm physical attempts lớn hơn candidates; single-flight có thể giảm số leaders.

## 5. Tại sao source chậm hơn cache rất nhiều?

Cache thường tránh ít nhất một số chi phí:

- Network round trip tới database/downstream.
- SQL parsing/planning/execution hoặc remote computation.
- Index/IO access.
- Join/aggregation.
- Connection pool acquire/wait.
- Serialization từ source model.
- Rate-limit quota của partner.

Nếu cache HIT mất 1–3 ms, source load mất 100–500 ms, clear cache không chỉ tăng QPS; nó còn kéo dài thời gian mỗi operation, làm số lượng concurrent requests tăng theo.

Khi DB pool đã cạn, requests xếp hàng lâu hơn. Một request hết deadline có thể bị client retry, tạo thêm query trong khi query cũ vẫn đang chạy. **Tải tăng → latency tăng → timeout tăng → retry tăng → tải càng tăng** là vòng phản hồi dương của outage.

## 6. Xóa cache có thể làm hỏng nhiều tầng cùng lúc

```mermaid
flowchart TD
    A[Global cache clear / namespace change] --> B[Caffeine L1 cold]
    A --> C[Redis L2 cold]
    B --> D[Requests reach Redis]
    C --> E[Redis misses]
    D --> E
    E --> F[Many source-load candidates]
    F --> G[DB pool / CPU / IO saturation]
    G --> H[Latency and timeouts]
    H --> I[Client and application retries]
    I --> F
    G --> J[5xx / degraded responses]
```

Một hệ thống có L1 và L2 không tự được bảo vệ nếu cả hai bị clear cùng lúc. L1 có thể giảm Redis QPS; L2 có thể giảm source QPS. Khi cả hai cold, **toàn bộ phần tải vốn được hấp thụ ở hai tầng bị dồn xuống nguồn**.

## 7. Xóa cache không phải cách sửa dữ liệu sai duy nhất

Một số lý do thường được đưa ra để flush toàn bộ:

- “Có một entry sai, xóa hết cho sạch.”
- “Serializer vừa đổi, cứ flush để tránh lỗi.”
- “Deploy xong cần cache mới.”
- “Redis đang có memory pressure.”
- “Một tenant báo dữ liệu cũ.”
- “Dashboard hiển thị số liệu không đúng.”
- “Cache không đồng bộ sau transaction.”

Mỗi nguyên nhân có cách xử lý nhỏ hơn:

| Nguyên nhân | Cách ưu tiên |
| --- | --- |
| Một entity sai | Invalidate key/entity liên quan |
| Một tenant sai | Invalidate tenant-scoped namespace sau xác minh |
| Serializer đổi | Version namespace + migration/dual-read có kế hoạch |
| TTL quá dài | Enforce hard freshness; điều chỉnh TTL và targeted invalidate |
| Redis memory pressure | Sizing/admission/eviction policy; không flush để che capacity |
| Invalidation event bị mất | Durable outbox/reconciliation |
| Một region sai | Clear region có rate-limited recovery |
| Toàn dataset rebuild | Staged generation switch + controlled warmup |
| Security leak | Disable unsafe path ngay, incident response và source guardrails |

**Flush toàn bộ là một biện pháp phạm vi lớn, không phải default repair strategy.**

## 8. Khi nào invalidation rộng là cần thiết?

Có trường hợp một vùng dữ liệu thật sự không còn an toàn để phục vụ:

- Cache key thiếu tenant dimension và có nguy cơ cross-tenant leakage.
- Serializer decode sai có thể trả payload không đúng schema.
- Cache chứa giá trị được tính theo policy bảo mật đã thay đổi.
- Projection/source revision bị sai diện rộng.
- Một lỗi triển khai làm hàng loạt entries không thể xác minh scope/freshness.
- Một generation cũ bị xác định là invalid theo business contract.

Khi đó ưu tiên **ngăn trả dữ liệu không an toàn ngay**. Nhưng disable cache không đồng nghĩa cho phép source nhận vô hạn traffic. Cần có một trong các biện pháp: bounded source loader, degraded response, stale data chỉ trong giới hạn được business phê duyệt, queue shedding hoặc giới hạn traffic.

Nếu không thể vừa giữ cache cũ vừa đảm bảo correctness, hãy chọn đúng contract an toàn và **điều tiết lượng request được phép đọc nguồn**. Không trả dữ liệu sai chỉ để tránh database load.

## 9. Phân biệt clear toàn bộ với invalidation theo entity/version

Một key:

```text
product-card:{tenant}:{productId}:{viewVersion}
```

Khi product thay đổi, chỉ cần invalidation của entity/representation tương ứng. Nếu có dependency như category list, dashboard, search index, cần một dependency map hoặc generation key được thiết kế trước.

Các lựa chọn:

- **Key-level eviction:** xóa chính key đã thay đổi.
- **Entity-level invalidation:** xóa nhóm representations của entity.
- **Tenant-scoped invalidation:** xóa namespace tenant khi lỗi chỉ thuộc tenant.
- **Region invalidation:** xóa một cache region nếu schema/logic region hỏng.
- **Global generation switch:** chuyển readers sang generation mới, old generation hết hạn dần.
- **Global flush:** chỉ là biện pháp cuối cùng khi phạm vi lỗi thật sự global và đã có kế hoạch phục hồi.

Độ rộng invalidation nên **khớp phạm vi thay đổi hoặc phạm vi dữ liệu không còn tin cậy**.

## 10. Versioned namespace: chuyển generation thay vì xóa mọi key ngay

Một keyspace có generation:

```text
catalog:g41:tenant-A:product:p42
catalog:g41:tenant-B:product:p81
```

Khi cần rebuild, ứng dụng có thể chuyển active generation từ `g41` sang `g42`:

```text
Before:
    activeGeneration = g41
    readers use g41

During rebuild:
    populate selected hot keys in g42
    validate source revision and completeness

Cutover:
    activeGeneration = g42
    readers use g42
    g41 remains until safe expiry/cleanup
```

Ưu điểm:

- Không cần xóa hàng triệu keys đồng loạt.
- Có thể warm generation mới theo batch.
- Có đường rollback nếu g42 sai.
- Old generation có thể tự hết TTL.
- Có thể kiểm completeness/version trước cutover.

Nhược điểm:

- Tạm thời chiếm thêm RAM cho hai generations.
- Phải quản lý active generation nhất quán giữa pods.
- Cold misses trong g42 vẫn cần source budget.
- Không thể chỉ bump generation để giải quyết permission/revocation nếu readers dùng stale generation không kiểm policy.
- Rollback về g41 chỉ an toàn khi dữ liệu vẫn còn hợp lệ.

**Generation switch giảm phạm vi thao tác xóa, nhưng không tự làm generation mới có dữ liệu.** Cần staged warmup và bounded fallback.

## 11. TTL jitter để tránh nhiều keys hết hạn cùng lúc

Nếu 1 triệu keys được ghi cùng lúc với TTL 10 phút, rất nhiều entries có thể hết hạn trong một khoảng thời gian gần nhau. Có thể thêm jitter cho **physical TTL**:

\[
TTL_{\text{effective}}=TTL_{\text{base}}+U(-j,+j)
\]

Ví dụ TTL cơ sở 600 giây và jitter ±60 giây. Nhưng chỉ hợp lệ nếu hard freshness contract cho phép:

\[
TTL_{\text{effective}}\le hardDeadline-now
\]

Nếu value không được phép cũ quá 10 phút, không thể cộng jitter dương vượt quá 10 phút. Có thể dùng jitter âm hoặc đặt base TTL thấp hơn hard bound.

### Jitter giải quyết gì?

- Phân tán expiration load theo thời gian.
- Giảm nhiều keys cùng lúc chuyển thành MISS.
- Giảm refresh job đồng bộ.
- Hạn chế cache avalanche do synchronized TTL.

### Jitter không giải quyết gì?

- Không bảo vệ nguồn nếu Redis bị flush.
- Không gộp nhiều requests cho cùng một hot key.
- Không giới hạn source QPS.
- Không thay invalidation sau business update.
- Không bảo đảm mọi key có reuse tốt.

**TTL jitter là lớp giảm xác suất avalanche, không phải cơ chế bảo vệ nguồn hoàn chỉnh.**

## 12. Soft TTL và hard TTL: phục vụ stale có kiểm soát

Một envelope:

```json
{
  "sourceRevision": 1842,
  "loadedAt": "2026-12-05T03:00:00Z",
  "softExpiresAt": "2026-12-05T03:00:20Z",
  "hardExpiresAt": "2026-12-05T03:00:30Z",
  "value": {"status":"ACTIVE"}
}
```

- Trước `softExpiresAt`: value fresh, có thể phục vụ bình thường.
- Sau soft expiry nhưng trước hard expiry: có thể phục vụ stale **nếu business cho phép**, đồng thời một loader làm mới.
- Sau hard expiry: không được trả value như hợp lệ; phải load nguồn hoặc trả degraded/error theo contract.

Cách này giúp giảm request đồng loạt phải chờ source khi cache hết soft TTL. Nhưng stale-while-revalidate không phù hợp mọi dữ liệu: giá thanh toán, tồn kho, quyền truy cập và số dư có thể cần xác minh mạnh.

**Không dùng stale để che sự cố vô hạn.** Hard deadline và revision checks vẫn phải được thực thi khi Redis hoặc source lỗi.

## 13. Single-flight: một key chỉ cần một loader đang chạy trong phạm vi đã xác định

Khi cache miss cho cùng key:

```text
Request A ----\
Request B -----+--> shared in-flight load(key) --> source
Request C ----/              |
                              +--> same result to waiters
```

Một local single-flight có thể gộp các calls cùng key trong một JVM. Caffeine loading/cache APIs có thể cung cấp atomic compute/load behavior theo contract của provider. Tuy nhiên:

- Caffeine L1 ở mỗi JVM là một instance riêng.
- 20 JVM có thể tạo 20 leaders cho cùng key.
- Nếu leader thất bại, followers có thể cùng thử lại.
- Single-flight map cần cleanup sau success/error/timeout.
- Key phải bao gồm tenant, representation và scope phù hợp.
- Follower wait phải nằm trong request deadline.
- Không giữ future lỗi mãi khiến key không thể phục hồi.

**Một loader cho mỗi JVM không có nghĩa một loader cho toàn cluster.**

## 14. Distributed single-flight: lease/lock có rủi ro riêng

Có thể dùng Redis lock/lease để điều phối một loader giữa nhiều JVM, nhưng phải thiết kế đúng:

- Acquire lock bằng thao tác atomic có TTL.
- Dùng owner token ngẫu nhiên duy nhất.
- Chỉ owner được release lock.
- Không dùng `DEL lockKey` mù vì owner cũ có thể xóa lock của owner mới sau lease expiry.
- Có fencing/version nếu tác vụ ghi nguồn hoặc cache có thể chạy lâu hơn lease.
- Loader có timeout và lease renewal nếu phù hợp.
- Followers có bounded wait, sau đó dùng stale hợp lệ hoặc degraded response.
- Redis lock unavailable không được biến thành unlimited source fan-out.

Một distributed lock **không thay thế source bulkhead**. Khi Redis lock outage, client behavior vẫn phải được bảo vệ; và một lease hết hạn khi loader cũ còn chạy có thể tạo hai leaders. Nếu không cần global single-flight, local coalescing + global source limit thường đơn giản hơn.

## 15. Bulkhead: giới hạn số source loads cùng lúc

Giả sử DB chịu an toàn tối đa 120 concurrent read loads. Nếu ứng dụng có 20 JVM và mỗi JVM semaphore 10 permits:

\[
C_{\text{cluster,max}}=20\times10=200
\]

200 vượt budget 120. Local limit không tự trở thành global limit.

Các cách:

- Chọn per-instance permits dựa trên **max replicas**, không chỉ replicas hiện tại.
- Có global/token-bucket limiter nếu kiến trúc hỗ trợ.
- Dùng DB pool/source-side concurrency control.
- Phân bổ quota theo service/tenant/operation.
- Giữ queue bounded và max wait.
- Dành headroom cho các truy vấn không cache.
- Kiểm load khi autoscaling tăng số JVM.

**Bulkhead phải bảo vệ nguồn ở cấp mà nguồn thật sự bị chia sẻ.**

## 16. Rate limit: giới hạn source QPS sau clear

Concurrency limiter không trực tiếp giới hạn requests/second nếu latency thay đổi. Có thể thêm token bucket/leaky bucket:

```text
Source budget:
    sustained = 500 physical attempts/s
    burst = 100 tokens
    concurrency = 120
    queue wait <= 20ms
    overall request deadline = 250ms
```

Các giá trị trên chỉ minh họa. Rate limit cần tính cả:

- Cache misses bình thường.
- Refresh/background warmup.
- Retries.
- Other services cùng dùng source.
- Read replica/failover capacity.
- Queries có cost khác nhau.
- Peak traffic và headroom cho incidents.

Một candidate bị từ chối không được trả `NOT_FOUND`; cần explicit degraded response/503 hoặc stale trong contract. **Shed load có chủ đích tốt hơn làm sập nguồn cho mọi request.**

## 17. Queue phải bounded và follower phải có deadline

Sau clear, có thể xếp các loads vào queue để dàn tải. Nhưng queue vô hạn chỉ chuyển outage từ DB sang memory/latency của ứng dụng.

Thiết kế cần:

- Max queue length.
- Max queue wait.
- Per-key coalescing.
- Per-source concurrency.
- Request deadline propagation.
- Cancellation khi caller không còn cần.
- Không giữ hàng chục nghìn request bodies/closures trong heap.
- Phân biệt leader và followers.
- Degraded response khi hết budget.

Nếu request deadline còn 50 ms nhưng source p99 300 ms, không nên xếp nó vào queue chờ 5 giây. **Queue chỉ hữu ích khi công việc có cơ hội hoàn tất trong deadline.**

## 18. Exponential backoff và jitter sau lỗi nguồn

Nếu nguồn đang chậm, nhiều loaders cùng retry sau 100 ms có thể tạo spike thứ hai. Dùng backoff:

\[
d_n=\min(d_{\max},d_0\times2^n)\times J
\]

Trong đó `J` là jitter factor phù hợp, ví dụ random trong một khoảng quanh 1. Giá trị cụ thể phải được kiểm với request deadline và retry budget.

Quy tắc:

- Tổng attempts gồm lần đầu phải có giới hạn.
- Backoff nằm trong overall deadline.
- Không retry validation/authorization errors.
- Retry chỉ operation idempotent hoặc có idempotency contract.
- Không retry vô hạn Redis GET/DB query.
- Không retry tất cả ở nhiều layers cùng lúc.
- Có retry budget và metric amplification.
- Khi breaker OPEN, không tiếp tục gọi nguồn theo từng request.

**Retry không tạo thêm capacity; retry chỉ có thể phục hồi lỗi transient khi nguồn còn headroom.**

## 19. Circuit breaker: ngừng gọi nguồn khi đang sụp

Khi source timeout/error rate vượt ngưỡng, circuit breaker có thể mở để chặn calls trong thời gian ngắn. Hành vi fallback cần được định nghĩa:

| Điều kiện | Hành vi có thể chấp nhận |
| --- | --- |
| Cache fresh hit | Trả value theo contract |
| Cache stale trong hard deadline | Có thể trả nếu business cho phép |
| Cache miss, source healthy | Bounded load |
| Cache miss, source breaker OPEN | Degraded/503 hoặc allowed stale |
| Cache unavailable, source healthy | Bounded fallback |
| Cache unavailable, source breaker OPEN | Không giả NOT_FOUND; explicit failure/degraded |
| Permission không xác minh được | Fail-closed |

Circuit breaker không phải công cụ để giấu outage. Nó bảo vệ nguồn và giúp hệ thống phản hồi có chủ đích, trong khi metrics phải cho thấy số requests bị shed và stale served.

## 20. Pre-warm: nạp trước đúng phần hot set, không quét toàn bộ keyspace

Sau generation switch hoặc deploy, có thể pre-warm cache cho keys có giá trị cao:

- Hot products/top catalog.
- Tenant configuration thường dùng.
- Dashboard aggregates đang được truy cập nhiều.
- Reference data nhỏ, immutable.
- Những keys có source cost cao và reuse tốt.

Một warmup plan cần:

- Danh sách key lấy từ aggregates/safe inventory.
- Giới hạn concurrency/QPS.
- Batch size và pacing.
- Deadline và cancellation.
- Priority thấp hơn interactive critical reads nếu cần.
- Kiểm source budget cùng traffic bình thường.
- Chỉ ghi cache khi revision/freshness còn hợp lệ.
- Metrics riêng cho background warmup.
- Stop switch nếu DB/Redis p99 hoặc memory pressure vượt guardrail.

**Không warm tất cả keys theo danh sách đầy đủ hàng triệu entries.** Nó có thể tạo tải nguồn lớn hơn traffic thật và đẩy hot set ra khỏi cache.

## 21. Warmup không nên cạnh tranh với request thật

Một ví dụ budget:

```text
Source safe budget = 500 physical reads/s
Normal interactive reads = 300/s
Reserved headroom = 100/s
Warmup budget = at most 50/s
Remaining safety margin = 50/s
```

Đây là phép chia giả định, cần source owner phê duyệt và đo actual attempts. Nếu interactive traffic tăng lên 430/s, warmup phải giảm hoặc dừng. Có thể dùng dynamic token bucket chia budget theo traffic và health.

Không để warmup và user traffic cùng có retry policies độc lập rồi tổng attempts vượt budget. **Background load cũng là source load.**

## 22. Staged invalidation: chia nhỏ theo tenant/partition/region

Thay vì clear toàn bộ:

1. Xác định chính xác phạm vi data sai.
2. Chia theo tenant, shard, partition hoặc entity class.
3. Invalidate một batch nhỏ.
4. Chờ cache/source metrics ổn định.
5. Tiếp tục batch kế tiếp.
6. Dừng tự động khi source QPS, p99, pool wait hoặc error vượt guardrail.
7. Ghi tiến độ và idempotent batch cursor.
8. Đảm bảo retries không lặp lại batch ngoài kiểm soát.

Ví dụ:

```text
Total tenants = 10.000
Batch size = 100 tenants
Pause = controlled by source headroom
Each batch has an idempotent invalidation job id
```

Batch size/pause không nên hard-code theo cảm tính; điều tiết theo **source capacity còn lại** và mức cache refill thực tế. Với một tenant có keyspace rất lớn, chia nhỏ hơn nữa theo partition/key range.

## 23. Caffeine: invalidateAll trên mỗi JVM có thể đồng loạt làm lạnh L1

Caffeine là local cache. Gọi `invalidateAll()` ở mỗi pod làm toàn bộ local entries biến mất. Nếu một event broadcast tới 30 JVM, cả 30 L1 cùng cold.

Các điểm cần thiết kế:

- Có thật sự cần invalidate tất cả local keys không?
- Có thể invalidate theo key/tenant/region không?
- Event consumer có xử lý idempotent không?
- Broadcast có bị replay nhiều lần không?
- Pods mới khởi động có nhận active generation hiện tại không?
- Caffeine L1 có thể lấy value từ Redis L2 sau invalidation không?
- Nếu Redis L2 cũng bị clear, nguồn có đủ capacity không?
- Có jitter/staggered rollout cho local rebuild không?

Caffeine stats mỗi JVM cần được tổng hợp theo pod/region nhưng không biến pod ID cardinality cao thành label dài hạn nếu backend metrics không chịu nổi.

## 24. Redis: tránh FLUSHALL/FLUSHDB để xử lý một region

`FLUSHALL` ảnh hưởng toàn bộ databases trên Redis instance; `FLUSHDB` ảnh hưởng database được chọn. Trên shared Redis, phạm vi này có thể lớn hơn một service hoặc một cache region.

Ưu tiên:

- Versioned key prefix/generation.
- Targeted keys theo entity/tenant/region đã xác định.
- Durable invalidation events.
- TTL để old generations tự hết hạn.
- Batched `SCAN` + `UNLINK` trong runbook được kiểm soát nếu thật sự cần cleanup.
- Dry-run/count keys trước khi delete.
- Throttling, per-node observation trong Cluster.
- Owner approval và rollback/recovery plan.

Không dùng `KEYS *` trên keyspace lớn vì có thể block Redis. `SCAN` là incremental nhưng vẫn cần kiểm tra tải và cách client xử lý Cluster. `UNLINK` giảm phần blocking free của key values so với `DEL` trong một số trường hợp, nhưng **không biến cleanup hàng triệu keys thành miễn phí**.

## 25. Spring Cache: allEntries=true là thao tác phạm vi lớn

Ví dụ:

```java
@CacheEvict(
    cacheNames = "productCard",
    allEntries = true
)
public void rebuildCatalog() {
    catalogRebuilder.rebuild();
}
```

Annotation trên yêu cầu evict toàn bộ entries trong cache region được chọn theo semantics của provider/cache manager. Nếu hàng triệu keys được giữ, request tiếp theo có thể tạo miss storm.

Cần cân nhắc:

- Có thể evict theo key/entity/tenant thay vì all entries?
- Rebuild có thể version namespace không?
- `@CacheEvict` chạy trước hay sau method theo `beforeInvocation`?
- Nếu transaction rollback, invalidation có nhất quán với source không?
- Có cần publish event sau commit qua outbox?
- Nhiều pods có nhận invalidation event không?
- L1 local và L2 shared có cùng được invalidate không?
- Có rate-limited warmup và source guard sau clear không?

`@CacheEvict(allEntries=true)` không có nghĩa mọi tầng cache của hệ thống tự động clear, trừ khi cache abstraction được nối với adapter/tier orchestration tương ứng.

## 26. Transaction: invalidation đúng thời điểm, không tạo stale refill

Một race:

```mermaid
sequenceDiagram
    participant R as Reader
    participant DB as Source DB
    participant W as Writer
    participant C as Cache
    R->>C: GET K -> MISS
    R->>DB: Load old revision 8
    W->>DB: Update revision 9
    W->>DB: COMMIT
    W->>C: Invalidate K
    R->>C: PUT revision 8 (late)
    Note over C: Old value resurrected
```

Nếu clear cache quá rộng sau commit, reader cũ vẫn có thể hoàn thành và put stale value sau clear. Cần:

- Revision-aware cache writes.
- Generation/version floor.
- Compare-and-set logic nếu phù hợp.
- Tombstone hoặc invalidation marker có tuổi sống thích hợp.
- Đảm bảo event delivery/retry.
- Không dựa TTL ngắn để giải quyết mọi stale-fill race.

**Global clear không tự giải quyết consistency**; đôi khi nó làm tăng số lần reload và stale-fill races.

## 27. Outbox/CDC: invalidation event bền vững và có thứ tự

Một luồng tham khảo:

```text
DB transaction:
    update product revision 9
    insert outbox event ProductUpdated(tenant, product, rev9)
    COMMIT

Event publisher:
    deliver outbox event at least once

Cache invalidator:
    compare revision/generation
    invalidate only affected keys or advance generation
    record applied revision
    retry safely on failure
```

Event có thể được gửi nhiều lần; handler phải idempotent. Cần quan sát event lag, retry backlog, dead-letter và commit-to-visible. Nếu một event invalidates hàng triệu keys, cân nhắc generation switch hoặc partitioned invalidation.

**Không dùng một event ClearEverything cho mọi update** chỉ vì dễ code. Phạm vi event nên phản ánh dependency graph của dữ liệu.

## 28. Invalidation event bị mất khác với cache bị flush

Nếu cache bị flush, entries vắng; source load tăng. Nếu invalidation event bị mất, entries cũ có thể vẫn tồn tại và trả stale value. Đây là hai sự cố đối lập về biểu hiện nhưng có thể cùng xuất hiện trong một pipeline.

Cần:

- Watermark/revision tracking.
- Reconciliation job so nguồn với cache/projection.
- Durable outbox/CDC offsets.
- Alert invalidation lag.
- Hard freshness enforcement ở read path.
- Không chữa stale cache bằng flush toàn hệ thống nếu nguồn đang không chịu được refill.
- Có thể tạm disable region unsafe, nhưng bounded fallback hoặc degraded response phải sẵn sàng.

**Freshness correctness không thể chỉ dựa vào việc thỉnh thoảng flush Redis.**

## 29. Cấu hình giới hạn phục hồi cần được thiết kế trước sự cố

Một cache resilience policy có thể gồm:

```yaml
app:
  cache-recovery:
    source:
      max-concurrent-loads-per-instance: 8
      max-queue-wait: 20ms
      max-attempts: 1
    warmup:
      enabled: true
      max-requests-per-second: 25
      max-concurrent-loads: 4
      batch-size: 100
      jitter: 20%
    invalidation:
      batch-size: 500
      max-events-per-second: 100
```

Các field trên là **custom application schema minh họa**, không phải Spring Boot defaults hay cấu hình tự động có hiệu lực. Phải bind typed properties, validate units, kiểm tổng budget theo max replicas và instrument actual source attempts.

Một local limit 8 permits/JVM với 30 JVM có thể thành 240 concurrent source loads; cần tính global budget. `warmup` và `invalidation` cũng phải chia sẻ capacity plan.

## 30. Tại sao phải có source budget trước khi xóa cache?

Một quy trình clear chỉ nên được phê duyệt khi biết:

- Source safe QPS/concurrency.
- Baseline source QPS.
- Expected miss fraction after clear.
- Key hotness/skew.
- Loader duration p50/p95/p99.
- Number of app replicas and autoscale max.
- Single-flight scope (per JVM/per cluster).
- Retry amplification.
- Background jobs and warmup budget.
- Request deadline and degraded policy.
- DB pool headroom/read replica capacity.
- Rollback/abort conditions.

Ví dụ, nếu source safe capacity 500 physical reads/s, normal traffic đã dùng 400/s, **chỉ còn 100/s headroom**. Một global clear có thể sinh hàng nghìn candidates/s. Kế hoạch phải dàn theo batches hoặc chặn phần lớn loads và trả degraded response; không thể kỳ vọng nguồn tự co giãn vô hạn.

## 31. Một thuật toán phục hồi theo từng pha

```mermaid
flowchart TD
    A[Incident / rebuild approved] --> B[Stop broad invalidation trigger]
    B --> C[Confirm scope and source budget]
    C --> D[Create new generation or targeted batch]
    D --> E[Warm selected hot keys at bounded rate]
    E --> F[Enable small reader cohort]
    F --> G{Source and user SLO healthy?}
    G -->|No| H[Pause warmup / shed load / rollback cohort]
    H --> G
    G -->|Yes| I[Increase traffic and warmup gradually]
    I --> J{All guardrails pass?}
    J -->|No| H
    J -->|Yes| K[Complete rollout, retain old generation until safe]
```

Một sự cố đang diễn ra có thể đòi **stop warmup** trước khi bắt đầu thêm việc. Nếu DB đã quá tải, ưu tiên khôi phục source health, hạn chế retries và phục vụ stale trong giới hạn cho phép.

## 32. Abort criteria phải được định nghĩa trước

Ví dụ ngưỡng để minh họa:

- Source physical QPS > 90% safe budget trong 2 phút.
- DB pool wait p95 > 50 ms.
- Source inflight vượt concurrency budget.
- API p99 vượt objective trong 5 phút.
- 5xx/degraded rate vượt error budget.
- Freshness hard violations tăng.
- Redis command errors/evictions tăng bất thường.
- Queue wait vượt request deadline.
- Retry amplification > 1.5 physical attempts/logical load.
- Tenant scope mismatch xuất hiện dù chỉ một lần.

Ngưỡng thực phải lấy từ SLO và capacity measurement. Với correctness/security mismatch, **không đợi 2–5 phút**; phải chặn đường trả data sai ngay theo incident policy.

## 33. Cách rollback sau một đợt clear

Rollback không có nghĩa “restore mọi key cũ”:

- Nếu old generation vẫn đúng schema/freshness, có thể route lại readers.
- Nếu old generation không còn hợp lệ, không được phục vụ chỉ để giảm DB load.
- Nếu source quá tải, giới hạn admissions, queue shedding và stale hợp lệ.
- Dừng warmup không cần thiết.
- Giảm rollout/canary cohort.
- Khôi phục TTL/namespace configuration có compatibility.
- Không restore Redis snapshot cũ nếu có thể hồi sinh dữ liệu stale/permission đã revoke.
- Kiểm Caffeine local caches của pods cũ.
- Theo dõi source QPS và error budget trong recovery.

**Rollback phải giữ business correctness**; cache cũ chỉ có thể dùng lại khi revision, scope, schema và hard deadline vẫn được xác minh.

## 34. Checklist phê duyệt trước một thao tác clear lớn

- [ ] Có lý do cụ thể và bằng chứng phạm vi entries không an toàn.
- [ ] Đã xác định cache tiers/regions/tenants bị ảnh hưởng.
- [ ] Đã đánh giá targeted invalidation hoặc versioned generation.
- [ ] Có source safe QPS và concurrency budget.
- [ ] Có baseline source load và expected miss rate.
- [ ] Đã tính max replicas và local bulkheads.
- [ ] Single-flight scope và failure behavior đã biết.
- [ ] Retry/backoff/timeout nằm trong deadline.
- [ ] Warmup có giới hạn, ưu tiên hot set.
- [ ] Queue bounded và degraded response rõ.
- [ ] Hard freshness/revision/authorization không bị nới.
- [ ] Có canary/batch/abort/rollback plan.
- [ ] Metrics/alerts đã hoạt động trước thao tác.
- [ ] Redis command scope được kiểm; không flush shared instance nhầm.
- [ ] Có owner vận hành và người phê duyệt.
- [ ] Có post-change observation window.
- [ ] Không dùng `KEYS *` hoặc global flush như shortcut.

## 35. Bài toán định lượng: clear toàn bộ cache trong một cụm

Một hệ thống có:

```text
API eligible reads             = 30.000/s
L1 Caffeine usable hit         = 90%
L2 Redis conditional hit       = 95%
Normal source physical queries = 150/s (simplified)
Source safe budget             = 500/s
Source read duration           = 200ms
App replicas                   = 20 JVM
Per-JVM source semaphore       = 10
```

### Trước khi clear

\[
Q_{L2}=30.000\times0{,}10=3.000/s
\]

\[
Q_{\text{source}}=3.000\times0{,}05=150/s
\]

Concurrency trung bình gần đúng:

\[
L=150\times0{,}2=30
\]

### Sau khi clear L1 và L2

\[
Q_{\text{candidate}}\approx30.000/s
\]

Nếu mọi request được source nhận, concurrency gần đúng:

\[
L=30.000\times0{,}2=6.000
\]

Nhưng tổng local permits là:

\[
20\times10=200
\]

Local semaphore có thể giới hạn số source loads in-flight khoảng 200 (nếu mỗi permit đại diện một load), nhưng 200 vẫn có thể cho throughput cao hơn safe QPS. Từ Little’s Law, 500/s × 200 ms = 100 concurrent trung bình. Với 200 permits và service time 200 ms, throughput lý thuyết có thể gần 1.000/s. **Concurrency limit và QPS limit phải được phối hợp.**

Một kế hoạch cần global QPS budget/permits phù hợp, local limits tính theo max replicas, single-flight và explicit rejection/degraded path. Không thể chỉ dựa vào `20 × 10`.

## 36. Single-flight có thể giảm candidates, nhưng không bảo đảm đủ

Giả sử 30.000 candidates/s sau clear. Trong một khoảng tải, 80% request được gộp thành followers; 20% trở thành leaders do key diversity.

\[
Q_{\text{leaders}}\approx30.000\times0{,}20=6.000/s
\]

Vẫn cao gấp 12 lần source safe budget 500/s. Nếu keys có cardinality rất lớn, coalescing còn thấp hơn. Nếu một key nóng chiếm 80% traffic, single-flight có thể giúp nhiều hơn.

**Đo key popularity distribution và actual physical source attempts**, không đặt một giả định coalescing cố định trong capacity plan.

## 37. Redis restore/replication không phải cách warm cache tức thời an toàn

Một số đội định restore snapshot Redis cũ sau flush. Rủi ro:

- Snapshot có entries stale hoặc schema cũ.
- Permission/tenant membership đã thay đổi.
- Source revisions đã tăng.
- TTL remaining/absolute expiration semantics cần được kiểm.
- Replication/restore tạo memory/CPU spike.
- Một số entries vốn đã bị invalidation nhưng snapshot còn.
- Keyspace có thể thuộc deployment khác.

Nếu restore, phải có **validity proof** theo generation/revision/freshness và scope. Cache là bản sao có thể rebuild; không restore blindly một snapshot chỉ để tránh miss storm.

## 38. Observability: đo cả invalidation và recovery funnel

Một bộ metrics gợi ý:

```text
app_cache_lookup_total{tier,region,outcome}
app_cache_invalidation_total{region,scope,outcome}
app_cache_generation_switch_total{region,generation}
app_cache_warmup_total{region,outcome}
app_cache_warmup_inflight{region}
app_cache_singleflight_leader_total{region}
app_cache_singleflight_follower_total{region}
app_source_load_started_total{region,reason}
app_source_attempt_started_total{source,operation}
app_source_inflight{source}
app_source_bulkhead_rejected_total{source}
app_source_queue_wait_seconds{source}
app_source_load_duration_seconds{source}
app_cache_stale_served_total{region}
app_cache_stale_rejected_total{region}
app_api_degraded_total{route,reason}
```

Labels phải có cardinality hữu hạn. Không đưa raw cache key, userId, tenantId, orderId, query string hay exception message vào Prometheus labels. Dùng region, tier, bounded reason/outcome, route template và source name.

### Đơn vị phải rõ

- lookup_total: logical lookups, một final outcome mỗi lookup.
- source_load_started_total: leader load bắt đầu.
- source_attempt_started_total: physical DB/HTTP attempt thật.
- singleflight_follower_total: requests chờ leader, không phải source queries.
- warmup_total: background work, tách khỏi interactive traffic.
- invalidation_total: sự kiện xử lý, không cộng vào lookup.

## 39. PromQL: phát hiện source load tăng sau cache clear

Source physical attempts/s:

```promql
sum by (source) (
  rate(app_source_attempt_started_total[1m])
)
```

Cache lookup miss/error theo tier:

```promql
sum by (tier, region, outcome) (
  rate(app_cache_lookup_total{
    outcome=~"miss|error|invalid"
  }[1m])
)
```

Tỷ lệ source QPS so với safe budget (giả sử budget được expose thành gauge `app_source_safe_qps`):

```promql
sum by (source) (
  rate(app_source_attempt_started_total[1m])
)
/
clamp_min(app_source_safe_qps, 1)
```

Tên metric là schema custom minh họa; cần xác minh tên thực tế của Micrometer/Prometheus exporter. Nếu source load có nhiều queries mỗi logical load, dùng physical attempt counter ở driver/repository boundary.

## 40. Alert cho cache avalanche cần kết hợp cache và nguồn

Một alert đơn giản chỉ `cache_miss_rate > 50%` có thể bắn khi traffic bình thường cold-start một pod. Nên kết hợp:

- Miss rate tăng mạnh so baseline.
- Source physical QPS tăng.
- DB pool wait/inflight tăng.
- API p99/5xx/degraded tăng.
- Redis eviction/flush/config change events.
- Warmup/invalidation batch rate.
- Pod restart/scale event.
- Error budget burn.

Một ví dụ alert logic (pseudo PromQL):

```promql
(
  sum(rate(app_source_attempt_started_total[5m]))
    > 0.8 * sum(app_source_safe_qps)
)
and
(
  sum(rate(app_cache_lookup_total{outcome="miss"}[5m]))
    > 2 * sum(rate(app_cache_lookup_total{outcome="miss"}[30m]))
)
```

Biểu thức chỉ minh họa; so sánh cửa sổ khác nhau cần cẩn thận về traffic trends, labels và sample availability. **Alert nên kích hoạt khi nguồn có nguy cơ quá tải**, không chỉ khi cache miss tăng.

## 41. Runbook khi đã lỡ xóa toàn bộ cache

1. **Dừng mọi lệnh clear/flush/warmup tiếp theo.**
2. Xác định phạm vi: L1, L2, region, tenant, service hay toàn Redis.
3. Đọc source QPS, in-flight, pool wait, DB CPU/IO, API p99 và 5xx.
4. Kiểm retry amplification và request queue.
5. Tắt background warmup không critical nếu nó cạnh tranh source budget.
6. Bật/giảm source admission theo giới hạn đã được phê duyệt.
7. Dùng stale value chỉ khi hard deadline, revision và security cho phép.
8. Coalesce hot keys; tránh mọi pod cùng nạp lại.
9. Giảm traffic bằng queue shedding/rate limiting khi nguồn gần saturation.
10. Không retry vô hạn và không tăng timeout mù.
11. Chọn hot-key warmup theo budget khi nguồn ổn định.
12. Theo dõi cache usable hit, source physical attempts, stale/freshness và user impact.
13. Kiểm tra source không tạo duplicate side effects.
14. Khi ổn định, xác minh invalidation/version state và cache generation.
15. Ghi incident timeline, thao tác đã chạy và các guardrails còn thiếu.

**Ưu tiên đầu tiên là giữ nguồn sống và bảo vệ correctness**, sau đó mới tối ưu tốc độ làm ấm lại cache.

## 42. Runbook khi Redis lỗi nhưng Caffeine L1 vẫn còn

Đừng tự động clear Caffeine chỉ vì Redis L2 unavailable. L1 có thể vẫn chứa value fresh/usable và giảm source load.

- Xác minh L1 hit usable/freshness.
- Phân biệt Redis GET timeout với Redis MISS.
- Nếu L1 miss, source fallback qua bulkhead.
- Không tạo retry storm vào Redis từ mọi request.
- Giảm refresh/warmup nếu Redis unavailable.
- Khi Redis hồi phục, ghi L2 có kiểm soát và giữ hard deadline nguồn.
- Không promote stale L1 value thành một value mới chỉ bằng cách reset TTL.
- Theo dõi source QPS và Redis connection recovery.

**Giữ lại cache tầng còn hoạt động có thể là một phần của resilience**, nếu dữ liệu vẫn hợp lệ.

## 43. Runbook khi invalidation event phát hàng triệu keys

- Kiểm event producer có phát trùng hoặc sai scope không.
- Dừng producer/consumer batch theo quy trình nếu event storm là nguyên nhân.
- Đo backlog, retry và dead-letter.
- Giảm tốc consumer theo source/cache backend capacity.
- Gom nhiều entity events thành generation/version update nếu semantics cho phép.
- Không bỏ event quan trọng của permission/revocation.
- Reconcile watermark sau khi backlog giảm.
- Theo dõi Caffeine local invalidation fan-out.
- Giới hạn mỗi batch và pause có điều kiện.
- Xác nhận source load không tăng ngoài budget.

Một event “clear tenant” có thể hợp lý khi một tenant bị compromise, nhưng vẫn cần kiểm soát **phạm vi keys và tốc độ refill**.

## 44. Test strategy: chứng minh nguồn không bị stampede sau clear

| Tầng test | Kịch bản | Assertion |
| --- | --- | --- |
| Unit | Một hot key miss đồng thời trong Caffeine | Một leader theo provider contract |
| Component | Clear một region nhỏ rồi reload | Source loader được gọi, value đúng |
| Integration | Redis keys bị invalidated có kiểm soát | MISS khác ERROR, source fallback bounded |
| Multi-JVM | N pod cùng miss một key | Đo leaders/physical attempts toàn cụm |
| Load | Clear hot set dưới peak traffic | Source QPS/concurrency trong budget |
| Failure | Source chậm và cache cold | Queue bounded, deadline và degraded rõ |
| Redis outage | L2 timeout, L1 còn | L1 usable vẫn được phục vụ |
| Cold start | Rolling restart Caffeine | Redis L2 hấp thụ tải nếu còn healthy |
| Version migration | Generation g42 cold | Staged warmup và rollback |
| Invalidation race | Old loader put sau clear | Revision guard chặn stale fill |
| Security | Tenant scope mismatch | Không trả value chéo tenant |
| Recovery | Source khỏe lại | Warmup không tạo đợt spike thứ hai |

## 45. Test concurrency: kiểm single-flight theo key

Một ví dụ JUnit định hướng:

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import org.junit.jupiter.api.Test;

import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicInteger;

import static org.junit.jupiter.api.Assertions.*;

class CacheStampedeTest {
    @Test
    void concurrentSameKeyReadsShareOneLoaderInOneCache() throws Exception {
        Cache<String, String> cache = Caffeine.newBuilder()
            .maximumSize(100)
            .build();

        AtomicInteger loads = new AtomicInteger();
        CountDownLatch loaderEntered = new CountDownLatch(1);
        CountDownLatch releaseLoader = new CountDownLatch(1);
        ExecutorService pool = Executors.newFixedThreadPool(20);

        try {
            List<Future<String>> futures = new ArrayList<>();
            for (int i = 0; i < 20; i++) {
                futures.add(pool.submit(() ->
                    cache.get("hot-key", key -> {
                        loads.incrementAndGet();
                        loaderEntered.countDown();
                        try {
                            if (!releaseLoader.await(2, TimeUnit.SECONDS)) {
                                throw new IllegalStateException("timeout");
                            }
                        } catch (InterruptedException ex) {
                            Thread.currentThread().interrupt();
                            throw new RuntimeException(ex);
                        }
                        return "source-value";
                    })
                ));
            }

            assertTrue(loaderEntered.await(2, TimeUnit.SECONDS));
            releaseLoader.countDown();

            for (Future<String> future : futures) {
                assertEquals("source-value", future.get(2, TimeUnit.SECONDS));
            }
            assertEquals(1, loads.get());
        } finally {
            releaseLoader.countDown();
            pool.shutdownNow();
        }
    }
}
```

Đây là test minh họa cho **một Caffeine cache instance** với cùng key; cần pin version/provider và chạy trên test class thực. Nó không chứng minh single-flight giữa nhiều JVM hoặc behavior sau leader timeout/error. Cần bổ sung test leader fail, follower timeout, retry và cache admission rejection.

## 46. Test multi-JVM: không giả global single-flight

Một test harness có thể khởi động 3 application contexts với 3 Caffeine instances, cùng một Redis test backend và một fake source đếm physical queries.

```text
3 app instances
100 concurrent requests per instance
same key, all L1 cold, L2 cold

Measure:
    logical fallback requests
    local single-flight leaders
    distributed lock winners (if implemented)
    actual physical source attempts
    follower wait and timeout
```

Kỳ vọng phụ thuộc kiến trúc:

- Không có distributed coordination: có thể có tối đa vài leaders (thường một per JVM), không phải một global leader.
- Có distributed lock: thường một owner tại một thời điểm, nhưng lease expiry/failure có thể tạo overlap.
- Có Redis outage: distributed lock không dùng được, source guard vẫn phải bảo vệ DB.
- Cache PUT lỗi: leader không được lặp load vô hạn.

**Test phải assert source budget và correctness**, không chỉ đếm số lock winners.

## 47. Test fault injection sau global clear

Một ma trận fault:

- DB query p99 tăng 10 lần.
- DB connection pool acquire timeout.
- Redis GET timeout nhưng L1 có data.
- Redis GET timeout và cả L1 cold.
- Source trả 429/503.
- Source leader bị cancel giữa chừng.
- Một pod restart trong lúc warmup.
- Invalidation event được gửi lặp.
- Old loader hoàn thành sau generation switch.
- Warmup bị pause rồi resume.
- Circuit breaker OPEN trong khi cache cold.
- Autoscaling tăng replicas gấp đôi.
- Redis Cluster failover trong refill.

Mỗi test phải quan sát: **physical source attempts, inflight, queue, retry, freshness, API result và recovery time**. Mock một exception đơn lẻ không mô phỏng đầy đủ connection pool, cluster topology hay scheduling.

## 48. Những lỗi thiết kế thường gặp

1. Dùng `FLUSHALL` để sửa một entry sai.
2. Clear L1 và L2 cùng lúc mà không có source budget.
3. Gọi `@CacheEvict(allEntries=true)` trong request path có traffic lớn.
4. Tất cả keys dùng cùng TTL, không có jitter.
5. Warmup toàn keyspace đồng loạt sau deploy.
6. Chỉ có local semaphore nhưng không tính tổng replicas.
7. Retry ở HTTP client, repository và cache adapter cùng lúc.
8. Single-flight chỉ trong một JVM nhưng tưởng global.
9. Followers chờ không giới hạn và giữ heap/thread.
10. Không phân biệt cache MISS với Redis timeout.
11. CacheErrorHandler nuốt lỗi rồi trả null/empty.
12. Không có hard freshness khi serve stale.
13. Không version-guard old loader put sau invalidation.
14. Dùng Redis lock không có owner token/fencing semantics.
15. Đặt warmup budget độc lập với interactive source budget.
16. Không theo dõi actual physical DB attempts.
17. Không có abort criteria khi canary.
18. Restore snapshot cache cũ mà không validate revision/permissions.
19. Xóa Redis keys bằng `KEYS *` trên production lớn.
20. Không có runbook sau khi clear.

**Phần lớn lỗi không nằm ở lệnh xóa**, mà ở giả định rằng source có thể nhận mọi miss ngay lập tức.

## 49. Ma trận quyết định: nên làm gì thay vì clear toàn bộ?

| Tình huống | Hành động ưu tiên | Guardrail |
| --- | --- | --- |
| Một entity sai | Invalidate key/entity | Version-aware reload |
| Một tenant sai | Tenant-scoped generation | Verify tenant scope |
| Serializer v2 → v3 | New namespace + staged migration | Dual-read/rollback compatibility |
| Một region sai schema | Disable region có kiểm soát, rebuild region | Source bulkhead |
| TTL đồng bộ | TTL jitter, refresh-ahead | Hard freshness |
| Hot key stampede | Single-flight, stale-while-revalidate | Follower deadline |
| Redis memory pressure | Admission/weight/eviction sizing | Source QPS budget |
| Redis outage | Giữ L1 usable, bounded fallback | Circuit breaker/bulkhead |
| Toàn projection sai | New generation + staged warmup | Completeness/revision checks |
| Security scope leak | Chặn unsafe reads ngay, incident response | Fail-closed + bounded source |
| Deploy cold L1 | Rolling rollout + warm L2/hot keys | Source capacity |
| Legacy cache region | Canary bypass và retire có bằng chứng | Rollback và monitoring |

## 50. Runbook trước, trong và sau thao tác invalidation diện rộng

### Trước thao tác

- Ghi change/incident ID, owner và phạm vi.
- Xác minh cache region/tier/key namespace.
- Xác định lý do và vì sao targeted invalidation chưa đủ.
- Đo source baseline và capacity headroom.
- Chuẩn bị source limits, retry budget và circuit breaker.
- Chuẩn bị dashboard, alerts, abort/rollback.
- Chọn hot keys/partitions warmup có giá trị.
- Kiểm authorization/freshness/revision behavior.
- Xác nhận lệnh chỉ tác động đúng instance/namespace.

### Trong thao tác

- Chạy một batch nhỏ hoặc switch generation.
- Theo dõi cache miss/eviction, source attempts/inflight, API p99.
- Điều tiết batch/warmup theo headroom.
- Dừng ngay nếu correctness/security sai.
- Pause nếu source vượt budget.
- Không retry clear/delete không idempotent vô hạn.
- Ghi progress và generation hiện hành.

### Sau thao tác

- Kiểm cache usable hit hồi phục theo thời gian.
- Xác nhận source QPS/pool wait trở lại mức an toàn.
- Kiểm freshness/minRevision và invalidation backlog.
- Xác nhận không có stale-fill hoặc cross-tenant response.
- Chỉ tăng warmup/traffic khi guardrails pass.
- Ghi kết quả và cải tiến cơ chế invalidation.

## 51. Bài tập tổng hợp: phục hồi sau khi xóa Redis cache

Một dịch vụ:

```text
API reads                         = 25.000/s
Caffeine L1 usable hit             = 88%
Redis L2 conditional usable hit    = 92%
Source safe QPS                    = 600 physical queries/s
Source query duration              = 250ms
Application replicas               = 24 JVM
Per-JVM source semaphore           = 8
HTTP request deadline              = 300ms
Redis region keyspace               = 15 million entries
```

Một thao tác xóa toàn bộ Redis keyspace đã chạy, Caffeine L1 vẫn còn ấm trên các pod cũ. Sau đó 12 pods được rolling restart. Một số dashboard vẫn dùng dữ liệu cũ, nên đội định flush Caffeine trên toàn cụm.

### Câu hỏi

1. Trước khi clear Redis, L2 nhận bao nhiêu lookups/s?
2. Source candidates bình thường là bao nhiêu?
3. Sau Redis clear nhưng L1 còn ấm, source candidates tăng tới mức nào?
4. Khi 12/24 pods restart, L1 cold fraction có thể tăng ra sao?
5. Nếu toàn bộ L1 bị clear, source candidate QPS xấp xỉ bao nhiêu?
6. Tổng local semaphore permits là bao nhiêu?
7. Local concurrency 24×8 có đủ bảo vệ DB 600 QPS không?
8. Với source duration 250ms, 600 QPS tương đương concurrency trung bình bao nhiêu?
9. Nếu 70% same-key requests được coalesce, leaders còn bao nhiêu?
10. Có đủ để source budget 600/s không?
11. Vì sao không nên warm toàn bộ 15 triệu keys?
12. Có thể giữ Caffeine L1 trong lúc Redis lỗi không?
13. Vì sao flush Caffeine sau Redis clear có thể làm sự cố tệ hơn?
14. Cần những metrics nào để xác định source avalanche?
15. Nêu hai abort criteria cho warmup.
16. Redis keyspace sai dữ liệu diện rộng nên dùng generation switch thế nào?
17. Cần bảo vệ stale loader khi writer update revision mới ra sao?
18. Redis lock có bảo đảm một global leader tuyệt đối không?
19. Nếu source breaker OPEN và cache cold, API trả gì?
20. Nếu value stale trong 10 giây nhưng hard deadline 30 giây, có thể serve không?
21. Điều gì thay đổi nếu data là giá thanh toán?
22. Nếu Redis GET timeout, có thể tính như cache miss không?
23. Tại sao `@CacheEvict(allEntries=true)` không đồng nghĩa clear mọi tầng?
24. Làm sao xử lý invalidation event bị mất?
25. Nêu lộ trình trước/trong/sau clear diện rộng.

### Phân tích số học

Trước khi Redis bị clear:

\[
Q_{L2}=25.000(1-0{,}88)=3.000/s
\]

\[
Q_{\text{source}}=3.000(1-0{,}92)=240/s
\]

Nếu Redis cold nhưng L1 vẫn có hit 88%, source candidates có thể lên tới:

\[
Q_{\text{source candidates}}=3.000/s
\]

Gấp 12,5 lần baseline 240/s, trước single-flight/limiter. Nếu cả L1 cũng cold:

\[
Q_{\text{candidate}}\approx25.000/s
\]

Local permits:

\[
24\times8=192
\]

Với source duration 250 ms, 600 QPS tương đương concurrency trung bình:

\[
L=600\times0{,}25=150
\]

192 permits có thể cho phép concurrency lớn hơn mức 150 trung bình tương ứng 600 QPS. Nếu mỗi load giữ permit 250 ms, throughput lý thuyết khoảng:

\[
Q\approx192/0{,}25=768/s
\]

Vượt safe budget 600/s. Cần rate limit/global budget hoặc giảm per-instance permits theo max replicas, và còn phải chừa headroom cho source traffic không cache.

Nếu 70% candidates được coalesce:

\[
Q_{\text{leaders}}\approx3.000(1-0{,}70)=900/s
\]

Vẫn vượt budget 600/s. **Single-flight chưa đủ; bulkhead/rate limit/degraded response vẫn cần thiết.**

## 52. Checklist thiết kế để tránh avalanche do clear cache

- [ ] Mọi cache region có owner, source of truth và freshness contract.
- [ ] Phân biệt clear entity/tenant/region/global.
- [ ] Ưu tiên targeted invalidation hoặc versioned generation.
- [ ] Có source QPS/concurrency budget đã đo.
- [ ] Tính miss candidates từ L1/L2 conditional hit ratios.
- [ ] Đếm physical source attempts, không chỉ logical requests.
- [ ] Single-flight scope được xác định (JVM hay cluster).
- [ ] Follower wait có deadline và cancellation.
- [ ] Có source bulkhead và rate limit ở scope nguồn dùng chung.
- [ ] Per-JVM permits tính theo max replicas.
- [ ] Queue bounded và queue wait hữu hạn.
- [ ] Retry có budget, jitter và overall deadline.
- [ ] Circuit breaker có degraded policy rõ.
- [ ] TTL có jitter trong hard freshness bound.
- [ ] Soft/hard TTL và stale policy được phân biệt.
- [ ] Warmup chỉ nhắm hot set và có giới hạn.
- [ ] Warmup chia sẻ source budget với interactive traffic.
- [ ] Redis cleanup không dùng `FLUSHALL`/`KEYS *` tùy tiện.
- [ ] Caffeine L1 không bị clear nếu vẫn chứa usable data.
- [ ] Spring `allEntries=true` được coi là thao tác phạm vi lớn.
- [ ] Invalidation sau transaction có version guard.
- [ ] Outbox/CDC event idempotent, durable và có lag monitoring.
- [ ] Generation switch có rollback và old-generation retention policy.
- [ ] Redis lock có owner token/lease/fencing nếu được dùng.
- [ ] Observability tách MISS, ERROR, eviction, expiry và fallback reason.
- [ ] Source p99, inflight, pool wait, QPS và retry amplification có dashboard.
- [ ] Có abort thresholds được phê duyệt trước thao tác.
- [ ] Có runbook trước/trong/sau clear.
- [ ] Có test multi-JVM/cold start/Redis outage/source slow.
- [ ] Có test tenant, revision, stale fill và authorization.
- [ ] Không restore snapshot cache cũ mà thiếu validity checks.
- [ ] Có post-change review và cập nhật incident learnings.

## Kết luận

**Xóa toàn bộ cache gây dồn tải vào nguồn** vì nó làm mất cùng lúc lớp hấp thụ lưu lượng vốn ngăn phần lớn request chạm tới database hoặc downstream. Một cache miss riêng lẻ thường là bình thường; hàng triệu misses đồng thời sau `FLUSHALL`, `allEntries=true`, TTL đồng bộ, namespace switch hoặc rolling restart có thể tạo **cache avalanche**, kéo theo source saturation, timeout và retry storm.

Trong **DATA_CACHING**, cách thiết kế đúng là **invalidate theo phạm vi cần thiết**, dùng generation/version khi rebuild rộng, phân tán TTL bằng jitter, coalesce cùng-key loads, giới hạn source bằng bulkhead/rate limit, giữ queue và retries trong deadline, rồi pre-warm có chọn lọc theo ngân sách. **Caffeine** chỉ coalesce trong cache instance; **Redis** là shared tier nhưng không tự tạo global source limiter; **Spring Cache** với `allEntries=true` có thể tạo miss storm nếu không được điều phối. Cache stale chỉ được phục vụ trong hard freshness và security contract.

Trước khi xóa, phải biết source safe QPS/concurrency và lượng miss dự kiến. Trong lúc phục hồi, đo **physical source attempts, in-flight, pool wait, p99, retry amplification và freshness**, đồng thời có ngưỡng dừng rõ. Nếu nguồn không đủ tải, shed/degrade requests có chủ đích thay vì để mọi request cùng retry. **Một thao tác invalidation chỉ hoàn tất khi dữ liệu đúng, nguồn vẫn được bảo vệ và hệ thống phục hồi theo lộ trình có thể quan sát và đảo ngược.**
