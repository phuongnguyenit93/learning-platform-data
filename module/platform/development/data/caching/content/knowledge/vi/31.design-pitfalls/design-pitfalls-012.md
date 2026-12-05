# Thêm nhiều tầng cache khi chưa giải quyết đồng bộ và quan sát

> **Chương:** Lỗi thiết kế  
> **Module:** `DATA_CACHING`

## 1. Tình huống: thêm cache để giảm latency, rồi tạo ra lỗi khó giải thích hơn

Một API danh mục sản phẩm ban đầu đọc từ PostgreSQL. Khi lượng truy cập tăng, nhóm thêm Redis để cache-aside. Độ trễ giảm rõ rệt. Sau đó mỗi JVM được thêm Caffeine L1 để giảm network round trip tới Redis; phía trước API lại có CDN/reverse proxy cache cho một số responses.

Kiến trúc nhanh chóng trở thành:

```mermaid
flowchart TD
    U[Client / Browser] --> E[CDN / HTTP cache]
    E --> A[API Gateway]
    A --> S[Spring Boot service]
    S --> L1[Caffeine L1 per JVM]
    L1 --> L2[Redis L2 shared]
    L2 --> DB[(PostgreSQL)]
    DB --> W[Write transaction]
    W --> E
    W --> L2
    W --> L1
```

Trong thực tế, các mũi tên từ write tới từng cache không tự xuất hiện. Mỗi tầng có cách lưu, thời hạn, phạm vi và cơ chế invalidation khác nhau. CDN có thể giữ response theo HTTP headers; Caffeine giữ object trong heap từng JVM; Redis giữ serialized values dùng chung; DB là nguồn dữ liệu có thẩm quyền.

Một lỗi giá xuất hiện: người dùng cập nhật giá từ 100 lên 120, nhưng một số requests vẫn thấy 100. Nhóm kiểm tra Redis thấy giá 120, nên cho rằng cache đã đúng. Một JVM vẫn trả object cũ từ Caffeine. Một CDN edge còn giữ response cũ. Dashboard chỉ có một dòng “cache hit rate 99%”, không cho biết tầng nào trả dữ liệu và dữ liệu có đúng phiên bản không.

Nhóm tăng thêm một lớp cache để “giảm DB load”, nhưng không biết:

- Cache nào đang là nguồn trả lời cho request?
- Một lần invalidation đã lan đến tất cả các JVM chưa?
- Redis cập nhật trước hay sau DB commit?
- Một loader chậm có thể ghi đè lại value mới bằng value cũ không?
- CDN có cache response chứa dữ liệu theo user/tenant không?
- Hit rate 99% tính trên lookup nào và mẫu số nào?
- Khi Redis lỗi, các L1 caches có làm source stampede không?
- Có bao nhiêu dữ liệu stale được trả mà không có metric phát hiện?

**Nhiều tầng cache chỉ có ích khi có mô hình nhất quán, hợp đồng freshness và observability cho toàn đường đọc/ghi.** Nếu chưa giải quyết ba việc đó, mỗi tầng mới tăng thêm một bản sao dữ liệu, một nơi có thể stale và một đường lỗi khó quan sát.

Trong **DATA_CACHING**, mục tiêu là giảm độ trễ và tải nguồn dữ liệu trong khi kiểm soát tính đúng đắn, độ mới và dung lượng. Cache key, TTL, eviction, invalidation, chống stampede, cache phân tán, Caffeine, Redis và Spring Cache đều là những phần của cùng một hệ thống. Bài này tập trung vào một lỗi thiết kế phổ biến: **xếp thêm tầng cache trước khi biết cách đồng bộ và đo chúng**.

### Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt cache hierarchy, cache replication và multi-layer cache implementation.
2. Định nghĩa rõ consistency, freshness, invalidation và source of truth.
3. Phân tích read/write paths qua CDN, Caffeine, Redis và database.
4. Nhận diện stale-read, stale-resurrection, lost invalidation và out-of-order events.
5. Chọn chiến lược cache-aside, write-through, versioned keys hoặc invalidation events theo data class.
6. Thiết kế propagation cho L1 caches trên nhiều JVM và hiểu giới hạn của Pub/Sub.
7. Xác định TTL, hard freshness bound và stale-if-error policy phù hợp.
8. Đo hit/miss/error từng tầng, logical request hit rate, source load và invalidation lag.
9. Dùng metrics labels bounded, traces/logs có kiểm soát và kiểm thử stale data.
10. Quyết định khi nào nên thêm tầng cache, khi nào nên tối ưu tầng hiện có.

## 2. Phân biệt các khái niệm trước khi thêm tầng

### 2.1. Source of truth

**Source of truth** là nơi có thẩm quyền xác định giá trị hiện hành theo nghiệp vụ. Trong ví dụ sản phẩm, PostgreSQL là nguồn dữ liệu chuẩn cho giá đã commit. Redis/Caffeine là các bản sao dẫn xuất phục vụ đọc nhanh.

Không phải lúc nào DB cũng là nguồn duy nhất: một số hệ dùng event log, authoritative service hoặc versioned object store. Nhưng phải chỉ rõ nơi nào có quyền quyết định và nơi nào chỉ giữ bản sao.

### 2.2. Cache hierarchy

Một hierarchy là thứ tự lookup:

```text
L1 Caffeine → L2 Redis → Source DB
```

L1 có thể nhanh nhất nhưng chỉ nằm trong một process. L2 chia sẻ giữa nhiều process nhưng có network latency. Source có chi phí cao hơn và cung cấp dữ liệu authoritative.

Hierarchy trả lời **đọc ở đâu trước và fallback đi đâu**. Nó chưa trả lời cách các bản sao được đồng bộ sau write.

### 2.3. Cache replication

Replication là việc duy trì nhiều bản sao của dữ liệu cache, ví dụ Redis primary/replica hoặc L1 caches trên nhiều JVM. Các bản sao có thể có replication lag, message loss hoặc failover semantics riêng.

Có hai vấn đề khác nhau:

- **Data replication trong Redis:** Redis duy trì bản sao node theo cơ chế của topology.
- **Application-level L1 invalidation:** service phải thông báo cho các JVM khác rằng một entry local đã cũ.

Redis replica không tự invalidation Caffeine L1.

### 2.4. Consistency và freshness

**Consistency** mô tả quan hệ giữa các lần đọc/ghi và những phiên bản dữ liệu được quan sát. **Freshness** mô tả độ cũ của một value so với nguồn authoritative hoặc mốc nghiệp vụ.

Ví dụ:

```text
DB committed version: v8
Redis value:          v8
Caffeine on pod A:    v7
Caffeine on pod B:    v8
CDN edge:             v6
```

Redis đúng không đồng nghĩa request đi qua pod A hoặc CDN sẽ đúng. Mỗi tầng có thể trả một phiên bản khác.

### 2.5. Invalidation và update

- **Invalidation:** đánh dấu/xóa một cache entry để lần đọc sau lấy dữ liệu mới.
- **Update/write-through:** ghi giá trị mới vào cache sau hoặc cùng quá trình cập nhật nguồn.
- **Versioning:** phân biệt các thế hệ dữ liệu bằng revision/generation.
- **Expiration:** tự ngừng dùng value sau một thời hạn.

Invalidation không tự bảo đảm mọi reader đã nhìn thấy value mới. Nó chỉ có tác dụng khi message đến đúng cache, đúng key, đúng phiên bản và không bị loader cũ ghi lại sau đó.

### 2.6. Observability

Observability phải trả lời được:

- Request đã đi qua tầng nào?
- Tầng nào trả kết quả?
- Cache hit có hợp lệ theo version/freshness không?
- Miss có xuống source không?
- Invalidation đã lan đến bao nhiêu nodes và mất bao lâu?
- Redis timeout được tính là error hay miss?
- Source QPS tăng do cold start, expiry, invalidation hay cache outage?

Một con số hit rate tổng không trả lời được các câu hỏi này.

## 3. Nhiều tầng cache làm thay đổi xác suất và latency như thế nào?

Giả sử request đọc theo thứ tự L1 → L2 → source. Định nghĩa:

- `h_1`: xác suất L1 hit trên tất cả logical reads.
- `h_2`: xác suất L2 hit **có điều kiện trên các request L1 miss**.

Tỷ lệ logical reads được phục vụ mà không chạm source:

\[
h_{\text{effective}}=h_1+(1-h_1)h_2
\]

Tỷ lệ requests cần source:

\[
m_{\text{source}}=(1-h_1)(1-h_2)
\]

Ví dụ:

```text
Logical reads:           10.000
L1 hits:                  7.000  (70%)
L1 misses:                3.000
Redis hits:               2.400  (80% of L1 misses)
Redis misses:               600
```

Do đó:

\[
h_{\text{effective}}=0{,}70+(1-0{,}70)\times0{,}80=94\%
\]

Chỉ 6% logical reads đi đến source, nếu không có đường đọc khác.

**Không cộng 70% + 80% thành 150%.** Hai tỷ lệ có mẫu số khác nhau.

### 3.1. Latency trung bình theo đường đọc

Nếu:

- L1 hit mất `t_1`.
- L1 miss cần thêm L2 lookup `t_2`.
- L2 miss cần thêm source load `t_s`.

Thì latency kỳ vọng đơn giản:

\[
E[T]=h_1t_1+(1-h_1)\left[h_2(t_1+t_2)
+(1-h_2)(t_1+t_2+t_s)\right]
\]

Đây là mô hình **mean latency theo các nhánh tuần tự**, giả định mỗi nhánh có latency cố định và không có concurrency/queue/retry. Không suy ra p99 từ công thức này.

### 3.2. Ví dụ latency

```text
L1 lookup:          0,2 ms
Redis lookup:       2,0 ms
Source load:       35,0 ms
L1 hit:             70%
Redis conditional hit: 80%
```

Kỳ vọng:

\[
E[T]=0{,}7(0{,}2)+0{,}3[0{,}8(2{,}2)+0{,}2(37{,}2)]
=2{,}90\text{ ms}
\]

Kết quả minh họa cho thấy L1 có thể giảm latency, nhưng **một phần nhỏ source misses vẫn có thể chi phối p99**. Phải đo phân phối thật và theo từng nhánh.

### 3.3. Thêm tầng làm hit rate cao hơn, nhưng chi phí cũng tăng

Mỗi tầng có:

- Lookup CPU và latency.
- Network/serialization nếu là remote cache.
- Memory và replication.
- TTL/eviction/invalidation policy.
- Metrics, logs và failure modes.

Một tầng chỉ đáng thêm nếu **lợi ích giảm latency/source load lớn hơn chi phí và rủi ro vận hành**. Hit rate cao hơn tự nó không chứng minh kiến trúc tốt hơn.

## 4. Khi nào nhiều tầng cache hợp lý?

Nhiều tầng có thể hợp lý khi các tầng có mục tiêu khác nhau và semantics rõ:

| Tầng | Mục tiêu thường gặp | Rủi ro cần quản lý |
| --- | --- | --- |
| Browser/HTTP cache | Giảm round trips từ client | User scope, `Cache-Control`, `Vary`, revoke/purge |
| CDN/reverse proxy | Cache public content gần client | Purge propagation, cache key và `Vary` |
| Caffeine L1 | Giảm Redis network, giữ hot objects | Mỗi JVM một bản sao, invalidation fan-out |
| Redis L2 | Chia sẻ cache giữa services/instances | Network, failover, memory, replica lag |
| Database buffer/query cache | Giảm I/O ở source | Không thay thế app cache correctness |

### 4.1. Dữ liệu immutable hoặc versioned

Nhiều tầng dễ quản lý hơn khi key chứa content version/hash và value bất biến:

```text
product:tenantA:P42:v8:locale=vi
```

Khi v9 được publish, request tra key v9; key v8 có thể hết hạn theo retention. Tuy nhiên, metadata/current-version pointer vẫn cần cập nhật nhất quán và có thể trở thành điểm kiểm soát.

### 4.2. Có freshness contract cụ thể

Ví dụ:

```text
Public catalog description:
  eventual freshness <= 60s

Displayed price:
  must revalidate before checkout/commit

Authorization / revocation:
  never serve stale ALLOW after revocation contract
```

Các lớp data khác nhau có thể có policy khác nhau. Không dùng một TTL cho tất cả regions.

### 4.3. Có thể đo từng nhánh

Nếu hệ thống có:

- L1 hit/miss/error.
- L2 conditional hit/miss/error.
- Source calls.
- Stale/version rejects.
- Invalidation propagation lag.
- API p95/p99.

thì có thể xác định tầng nào giúp ích hoặc gây vấn đề. Nếu chỉ có `cache_hit_total` không rõ tier/denominator, thêm L1 thường khiến số liệu khó hiểu hơn.

### 4.4. Có owner và runbook cho từng tầng

Mỗi tầng cần owner, capacity budget, configuration, alert, failure policy, TTL semantics và cách purge/invalidate. Nếu CDN do một nhóm quản lý, Redis do nhóm khác và Caffeine nằm trong từng service, phải có **contract chung** về version, key và invalidation.

## 5. Khi nào chưa nên thêm cache layer?

Trì hoãn thêm tầng nếu:

- Tầng hiện tại chưa có hit/miss/latency/error metrics tin cậy.
- Chưa biết source load nào đang gây bottleneck.
- Cache key còn sai scope hoặc không canonicalized.
- Invalidation đang best-effort và chưa đo lag/loss.
- Dữ liệu có freshness requirement nghiêm ngặt nhưng chưa có version/validation.
- Source không chịu được cold-start fallback.
- Chưa có test race giữa loader và writer.
- Redis đang memory/CPU/network-bound nhưng chưa phân tích per shard.
- Thêm L1 sẽ tạo quá nhiều bản sao hoặc làm invalidation fan-out quá phức tạp.
- Team chưa có ownership/runbook cho tầng mới.

**Tối ưu cache-aside hiện có trước:** sửa key, chọn TTL, giới hạn admission, giảm payload, giải quyết source query/index, single-flight, bulkhead và đo latency. Một query DB được tối ưu có thể rẻ hơn một tầng cache mới với consistency cost lớn.

## 6. Bẫy thiết kế: coi mọi cache như một bản sao có thể xóa tùy ý

### 6.1. Cache không phải lúc nào cũng chỉ chứa dữ liệu có thể rebuild

Redis có thể đang được dùng chung cho:

- Cache product views.
- Session state.
- Rate limit counters.
- Distributed locks.
- Idempotency records.
- Temporary workflow state.

`FLUSHALL` hoặc eviction policy toàn server có thể xóa cả những state không thể rebuild an toàn. Phân tách Redis workloads theo data criticality và eviction semantics; không giả định “Redis là cache” nghĩa mọi key đều disposable.

### 6.2. Không đồng nhất cache invalidation với database transaction

Một transaction DB commit không tự atomic với Redis delete, Caffeine invalidation hay CDN purge. Nếu code thực hiện:

```text
BEGIN DB
UPDATE product
DELETE Redis key
COMMIT DB
```

thì Redis delete có thể thành công nhưng DB transaction rollback; hoặc process chết sau commit trước khi gửi invalidation. Không có một transaction phân tán mặc định bao trùm DB + Redis + mọi JVM + CDN.

### 6.3. Không giả định invalidation event luôn được giao đúng một lần

Pub/Sub, message broker và event consumers có thể có:

- At-most-once hoặc at-least-once delivery.
- Duplicate events.
- Out-of-order events.
- Consumer downtime/reconnect.
- Retry và poison messages.
- Rebalance/partition ownership changes.

Consumer nên idempotent; event nên mang **entity identity + revision/generation**, không chỉ “xóa một key” không có version context.

### 6.4. Không dùng TTL làm lời hứa đồng bộ tức thì

TTL giới hạn tuổi cache theo policy của từng entry/provider. TTL không tự lan sự kiện write sang các tiers; hai layers có TTL khác nhau có thể trả versions khác nhau. Nếu freshness cần trong 2 giây, TTL 60 giây không đáp ứng yêu cầu đó dù Redis và Caffeine đều “có TTL”.

## 7. Race condition: invalidation đúng nhưng value cũ sống lại

Một lỗi nguy hiểm là **stale resurrection**: loader bắt đầu đọc phiên bản cũ, writer cập nhật DB và xóa cache, sau đó loader cũ hoàn tất và ghi lại value cũ.

### 7.1. Trình tự xảy ra

```mermaid
sequenceDiagram
    participant R as Reader / loader
    participant DB as Database
    participant W as Writer
    participant C as Redis cache
    R->>DB: SELECT product (v7, slow)
    W->>DB: UPDATE product → v8
    DB-->>W: COMMIT v8
    W->>C: DEL product:P42
    C-->>W: deleted
    DB-->>R: old snapshot v7
    R->>C: SET product:P42 = v7
    Note over R,C: stale v7 resurrected after invalidation
```

Chỉ kiểm tra “DB commit xong rồi delete Redis” vẫn chưa đủ. Một read transaction hoặc query đã bắt đầu trước commit có thể trả v7 sau khi cache đã bị xóa.

### 7.2. Cách xử lý: version/fencing

Một cách thiết kế là gắn revision tăng đơn điệu vào source và cache:

```text
DB product P42:
  revision = 8
  payload = ...

Cache envelope:
  revision = 8
  payload = ...

Invalidation event:
  entity = P42
  revision = 8
```

Loader chỉ được publish value nếu revision vẫn hợp lệ so với generation hiện tại. Có thể dùng:

- Versioned cache keys: key chứa revision.
- Per-entity generation/fencing token.
- Atomic compare-and-set/Redis Lua để không cho write version thấp hơn generation.
- Recheck authoritative revision trước khi publish, nếu latency/consistency budget cho phép.

**Không giả định chỉ lưu `sourceVersion` trong JSON là đã giải quyết race.** Nếu code không so sánh version trước khi ghi/đọc, field đó chỉ là metadata.

### 7.3. Versioned keys

Thay vì:

```text
productView:v4:tenantA:P42
```

có thể dùng:

```text
productView:v4:tenantA:P42:revision=8
```

Khi pointer/current revision chuyển sang 9, readers dùng key v9. Loader cũ ghi v7/v8 không ghi đè value v9. Old keys cần TTL/cleanup để không tăng vô hạn.

Nhược điểm: phải quản lý **current revision pointer**. Nếu pointer được cache ở L1 và stale, request vẫn có thể chọn key cũ. Pointer có thể cần authoritative lookup, short TTL, event invalidation hoặc generation fencing.

### 7.4. Compare-and-set là một hợp đồng, không phải chỉ một lệnh

Khi dùng Redis Lua/transaction để chỉ nhận value revision >= current revision, phải xác định:

- Revision là integer/sequence có thứ tự hay opaque UUID?
- Equal revision có cho phép overwrite không?
- Revision pointer sống lâu hơn value bao lâu?
- Missing pointer sau failover được xử lý thế nào?
- DB rollback hoặc event duplicate có thể giảm version không?
- Các JVM L1 có dùng cùng semantics hay chỉ Redis?

Một CAS đúng ở Redis nhưng Caffeine vẫn chấp nhận v7 không giải quyết consistency end-to-end.

### 7.5. Không phải mọi data class cần cùng mức consistency

| Data class | Ví dụ policy |
| --- | --- |
| Public description | Eventual consistency có giới hạn tuổi |
| Product display price | Hiển thị có thể eventual, checkout phải revalidate |
| Inventory reservation | Giao dịch cần kiểm tra authoritative |
| Permission/revocation | Không phục vụ stale ALLOW vượt contract |
| Immutable reference data | Versioned keys và long retention có thể phù hợp |

Policy là yêu cầu nghiệp vụ. Đừng áp một pattern cache versioned cho mọi dữ liệu mà không xác định hard freshness.

## 8. Write strategies và thứ tự đồng bộ các tầng

### 8.1. Cache-aside

Read:

```text
GET cache
  HIT  → return
  MISS → read source → populate cache → return
```

Write:

```text
UPDATE source
COMMIT
INVALIDATE or UPDATE cache
```

Ưu điểm: đơn giản, cache chỉ chứa dữ liệu được truy cập. Rủi ro: source commit và cache invalidation không atomic; race với loaders; cold misses có thể gây stampede.

### 8.2. Write-through

Ứng dụng cập nhật source và cache trong write path:

```text
validate request
commit authoritative data
write/update cache with committed revision
return
```

Nếu DB commit thành công nhưng Redis update thất bại, caller phải biết trạng thái thực: DB đã đổi, cache chưa đổi. Không trả một error chung khiến client retry write và tạo side effects trùng lặp mà không có idempotency.

Write-through có thể giảm cache miss ngay sau write, nhưng vẫn cần đồng bộ L1 caches và xử lý partial failures.

### 8.3. Write-behind

Write-behind ghi cache/queue trước rồi flush về source sau. Nó thay đổi **source of truth tạm thời**, thứ tự ghi, durability và recovery. Không chọn cho price/permission/financial/inventory writes nếu chưa có log durable, replay, idempotency, ordering và data-loss contract rõ.

### 8.4. Transactional outbox

Một transaction DB có thể ghi đồng thời:

```text
UPDATE product SET price=120, revision=8 WHERE id='P42';
INSERT INTO outbox(event_type, entity_id, revision, payload)
VALUES ('ProductChanged', 'P42', 8, ...);
COMMIT;
```

Vì row và outbox event cùng commit, process chết sau commit vẫn để lại event cho relay xử lý. Relay publish event có thể retry; consumer phải idempotent và chịu duplicate/out-of-order events.

**Outbox bảo đảm event được ghi cùng transaction nguồn; không tự bảo đảm mọi cache đã nhận event ngay tại thời điểm commit.** Nó giúp delivery có thể phục hồi, nhưng propagation vẫn eventual trong khoảng relay/consumer lag.

### 8.5. `@TransactionalEventListener(AFTER_COMMIT)` có giới hạn

Spring có thể phát local event sau transaction commit để xóa cache. Đây là lựa chọn hữu ích cho best-effort/local work, nhưng nếu process chết sau commit trước khi listener chạy thì event có thể mất. Nó không thay thế durable outbox khi invalidation là yêu cầu reliability.

Advisor ordering giữa transaction và cache annotations cũng cần xác minh theo code/config thực tế. Không suy ra rằng một `@CacheEvict` luôn chạy đúng sau DB commit chỉ từ annotation.

### 8.6. Thứ tự update/invalidation gợi ý

Một flow eventual consistency:

1. Validate và commit DB cùng outbox revision N.
2. Relay publish event `EntityChanged(id, revision=N)`.
3. Redis consumer cập nhật generation hoặc invalidates old value.
4. Consumer phát/relay invalidation tới các L1 instances.
5. CDN purge theo surrogate key/tag nếu response public được cache.
6. Consumers ghi nhận processed revision và propagation lag.
7. Readers không dùng revision cũ vượt hard freshness contract.

Thứ tự này là kiến trúc tham khảo; thực tế có thể thay đổi tùy event broker, source topology và data consistency requirements.

### 8.7. Không xóa cache trước commit nếu không có cơ chế phục hồi

Nếu xóa trước commit rồi transaction rollback, cache miss mới có thể reload old value. Điều này thường chỉ giảm hit rate, nhưng nếu loader đọc snapshot không nhất quán hoặc update path khác nhau, behavior phức tạp hơn. Ưu tiên commit + durable event/version protocol, trừ khi có một chiến lược write protocol cụ thể đã được kiểm chứng.

## 9. Đồng bộ Caffeine L1 giữa nhiều JVM

Giả sử 12 pods mỗi pod có Caffeine L1. Redis được update v8, nhưng mỗi pod có một local copy:

```text
Pod A: L1 P42 v7
Pod B: L1 P42 v7
Pod C: L1 P42 v8
...
Pod L: L1 P42 v7
```

Delete Redis chỉ ảnh hưởng L2; nó không tự xóa 11 local copies.

### 9.1. Pub/Sub invalidation

Một Redis Pub/Sub channel có thể broadcast:

```text
channel: cache-invalidation
message:
  region: productViews
  entityId: P42
  revision: 8
```

Mỗi pod subscribe và evict local entry. Ưu điểm: đơn giản, latency thấp. Hạn chế: Pub/Sub thường không phải durable event log; subscriber disconnected có thể bỏ lỡ message. Redis Pub/Sub delivery không đồng nghĩa exactly-once, persistent replay.

### 9.2. Pub/Sub phải có safety net

Các biện pháp bổ sung:

- L1 TTL hard bound ngắn theo data class.
- Version/generation check trước khi trả dữ liệu nhạy cảm.
- Reconnect reconciliation hoặc periodic invalidation/version refresh.
- Durable stream/outbox để replay event bị lỡ nếu consistency yêu cầu.
- Alert theo consumer lag/disconnect và event delivery.

TTL là safety net cho stale age, **không biến Pub/Sub thành reliable delivery**.

### 9.3. Duplicate và out-of-order invalidations

Consumer nên idempotent:

- Event revision 8 đến hai lần: xử lý lần sau không gây side effect xấu.
- Event revision 7 đến sau revision 8: không hạ generation về 7.
- Event invalidation chỉ evict value nếu value revision nhỏ hơn hoặc bằng event revision, theo contract.

Nếu event chỉ chứa `DELETE key` và không có revision, consumer có thể evict đúng value mới vừa được fill bởi request khác. Đây có thể chỉ gây miss thừa, nhưng cũng có thể tạo load spikes.

### 9.4. L1 cache manager cần API invalidation rõ

Trong service, tạo abstraction như:

```java
public interface LocalCacheInvalidator {
    void invalidateProduct(String tenantId, String productId,
                           long committedRevision);
}
```

Implementation có thể map resource identity sang key thật và xóa entry. Không để nhiều nơi tự ghép key strings khác nhau; mismatch giữa writer key và reader key làm invalidation vô tác dụng.

### 9.5. Invalidation all entries vs targeted

`invalidateAll()` trên toàn region có thể gây cold start lớn. Khi một tenant cập nhật một product, evict toàn bộ productViews trên 12 pods có thể tạo source spike. Ưu tiên targeted invalidation hoặc generation-based namespace nếu semantics cho phép; có rate/size limits cho bulk invalidation.

### 9.6. Scale-out cần đăng ký subscriber trước khi nhận traffic

Pod mới có thể bắt đầu nhận requests trước khi subscription active hoặc warm state được thiết lập. Thiết kế readiness/startup:

1. Khởi tạo client và subscription.
2. Xác nhận subscriber/consumer readiness.
3. Đồng bộ generation snapshot hoặc bắt đầu ở chế độ L1 cold có source gate.
4. Sau đó mới đưa pod vào load balancer.

Không giả định process đã listen HTTP thì invalidation channel cũng sẵn sàng.

## 10. HTTP/CDN cache là một tầng có semantics khác

CDN/browser caches không dùng cùng API với Caffeine/Redis. Chúng dựa vào HTTP caching semantics, headers, URL, `Vary`, authorization, surrogate keys và purge APIs.

### 10.1. Public và private responses

- `Cache-Control: public` có thể cho shared caches lưu response nếu các điều kiện khác cho phép.
- `private` giới hạn response cho private/user-agent cache, không cho shared cache dùng như public object.
- `no-store` yêu cầu không lưu response theo HTTP caching semantics.
- `no-cache` yêu cầu revalidation trước khi reuse; không có nghĩa “không được lưu”.
- `s-maxage` điều khiển freshness lifetime cho shared caches theo HTTP semantics.

Phải xác minh gateway/CDN behavior thực tế và không cache response có user/tenant-specific content bằng key chỉ chứa URL public.

### 10.2. `Vary` và cache key

Nếu response khác theo `Accept-Language`, encoding hoặc request headers, cache key/`Vary` phải phản ánh đúng chiều ảnh hưởng. Nếu bỏ `Vary: Accept-Language`, user nhận locale khác. Nếu thêm quá nhiều headers vào key, cardinality tăng và hit rate giảm.

`Vary: Cookie`/Authorization cần cân nhắc rất kỹ; nhiều CDN không nên shared-cache personalized response nếu không có policy explicit.

### 10.3. Purge/invalidation propagation

CDN purge có thể bất đồng bộ và mất thời gian lan ra edge locations. Nếu giá thay đổi, Redis invalidated không có nghĩa CDN đã purge. Cần:

- Surrogate key/tag hoặc versioned URL phù hợp.
- Purge API acknowledgement và propagation monitoring.
- Short TTL cho data class cần freshness nhanh.
- Revalidation/ETag/version check.
- Không trả stale content vượt hard contract.

### 10.4. Stale-while-revalidate và stale-if-error

HTTP/CDN hoặc application caches có thể hỗ trợ stale-serving directives/policies. Chỉ sử dụng khi nghiệp vụ chấp nhận:

```text
Public article thumbnail:
  stale for a short window may be acceptable

Price before checkout:
  revalidate against authoritative source

Authorization / access grant:
  do not reuse stale ALLOW after revocation
```

Stale serving là một quyết định product/data correctness, không chỉ là performance switch.

### 10.5. ETag và conditional requests

ETag/Last-Modified có thể giúp client/CDN revalidate mà không tải lại full body nếu nội dung không đổi. ETag cần đại diện đúng version/content; weak/strong validators có semantics khác. Không dùng ETag của response tổng hợp nếu các thành phần có version/freshness khác nhau mà validator không phản ánh chúng.

### 10.6. Browser cache không thể bị server purge như Redis

Một response đã lưu ở browser có thể tồn tại tới freshness lifetime và server không luôn có cơ chế xóa chủ động trên mọi client. Với data cần revoke nhanh, thiết kế TTL/revalidation và authoritative checks phù hợp; không gửi user-specific secrets vào public cacheable responses.

## 11. Observability: đo từng tầng và toàn logical request

Một hệ multi-layer cần **hai cấp quan sát**:

1. **Provider-level:** Caffeine, Redis hoặc CDN đã xử lý lookup như thế nào?
2. **Logical request-level:** API request cuối cùng được phục vụ từ tầng nào, có phải chạm source không, và có đáp ứng freshness/correctness không?

Không cộng các counters ở hai cấp với nhau như thể chúng cùng mẫu số.

### 11.1. Metrics tối thiểu theo tầng

```text
cache_lookup_total{
  cache_name="productViews",
  tier="l1",
  outcome="hit|miss|error"
}

cache_lookup_total{
  cache_name="productViews",
  tier="redis",
  outcome="hit|miss|error"
}

cache_source_calls_total{
  dependency="catalog-db",
  reason="on_demand|refresh|warmup",
  result="success|error"
}

cache_stale_reject_total{
  cache_name="productViews",
  reason="revision|age|scope"
}

cache_invalidation_total{
  cache_name="productViews",
  result="processed|duplicate|rejected"
}
```

Đây là **schema metrics minh họa**, không phải tên bắt buộc của Micrometer/Prometheus exporter. Giữ `cache_name`, `tier`, `outcome`, `reason` ở tập giá trị bounded. Không thêm raw cache key, user ID, tenant ID, query text hoặc exception message vào labels.

### 11.2. Logical request outcome

Một API request có thể tạo:

```text
1 L1 lookup → MISS
1 Redis lookup → HIT
0 source calls
1 HTTP response → SUCCESS
```

Nên có metric logical path hoặc trace attribute bounded để xác định:

- `l1_hit`
- `l2_hit`
- `source_load`
- `stale_rejected`
- `cache_error_fallback`

Một request có thể tạo nhiều lookup; do đó `sum(L1 hits + Redis hits) / API requests` không phải hit rate hợp lệ.

### 11.3. Tính effective source avoidance

Nếu có:

```text
Logical reads: 10.000
L1 hits:        7.000
L1 misses:      3.000
Redis hits:     2.400
Redis misses:     600
```

Effective source avoidance:

\[
\frac{7.000+2.400}{10.000}=94\%
\]

Đo thêm **actual source calls/s** vì single-flight, batching, refresh, retries và loader fan-out làm số source calls khác số logical misses.

### 11.4. Phân biệt miss với error

Redis GET key không tồn tại là miss. Redis timeout, connection reset hoặc auth failure là error. Nếu gộp error thành miss:

- Dashboard hit rate giảm nhưng không chỉ ra outage.
- App có thể fallback DB cho mọi request.
- Origin QPS tăng và che nguyên nhân gốc.

Giữ outcome `hit|miss|error` riêng; source fallback cần reason riêng.

### 11.5. Đo invalidation lag

Với event có revision/timestamp:

```text
outbox_created_at
event_published_at
consumer_received_at
redis_generation_updated_at
l1_invalidated_at per consumer instance (sampled/aggregated)
```

Có thể đo:

\[
L_{\text{propagation}}=
t_{\text{consumer processed}}-t_{\text{source commit}}
\]

Thời gian này cần được ghi rõ điểm bắt đầu/kết thúc, clock synchronization và sampling. Nếu consumer không thể xác nhận từng pod, dùng heartbeats/consumer offsets hoặc bounded status metrics để phát hiện nodes chưa theo kịp.

### 11.6. Đo stale served và stale rejected

Một hệ chỉ đo stale rejected có thể không biết có stale values nào đã được trả. Cần thiết kế test/telemetry để phân biệt:

- Value revision thấp hơn authoritative revision.
- Value quá hard age.
- Value scope/tenant không hợp lệ.
- Value bị từ chối trước response.
- Value stale thực sự đã được trả theo stale-if-error policy.

Với data class nhạy cảm, metric `stale_served` phải có mục tiêu bằng 0 theo contract. Không log raw payload hoặc IDs để chứng minh.

## 12. Metric cardinality và tracing trong multi-layer cache

### 12.1. Labels nên là dimension vận hành

Tốt:

```text
cache_name = productViews | referenceData | searchSummary
tier       = l1 | redis | http
operation  = get | put | invalidate
outcome    = hit | miss | error
reason     = on_demand | refresh | warmup
```

Tránh:

```text
cache_key = productView:tenantA:P42
tenant_id = tenant-12345
user_id = user-998877
request_id = ...
trace_id = ...
query = full user search text
exception_message = ...
```

Các giá trị động tạo high-cardinality series, tăng registry/TSDB cost và có thể làm lộ metadata. Hash raw key một-một vẫn giữ cardinality gần bằng số keys.

### 12.2. Trace một request qua nhiều tầng

Một trace nên thể hiện các spans có ý nghĩa:

```text
HTTP GET /products/{id}
  ├─ authorization check
  ├─ caffeine.lookup
  ├─ redis.get
  ├─ source.load (only if required)
  ├─ cache.populate
  └─ response.serialize
```

Attributes nên bounded như `cache.tier`, `cache.name`, `cache.outcome`, `data.class`. Nếu cần liên kết một resource cụ thể, dùng sampled/secured logs hoặc trace attributes theo privacy policy; đừng đưa identifier vào metric labels.

### 12.3. Không tạo spans cho mọi thao tác nhỏ nếu chi phí vượt lợi ích

Sampling theo request, errors hoặc latency có thể giúp giữ trace volume trong budget. Đo sampling rate và biết rằng sampled traces **không đại diện đầy đủ** cho toàn bộ frequency/hot-key distribution.

### 12.4. Không bind trùng provider và application metrics

Micrometer/Actuator có thể auto-bind Caffeine statistics; custom wrappers lại đo cùng lookup. Nếu dashboard cộng cả hai families, số hits bị double-count. Định nghĩa rõ:

- Provider lookup counters.
- Application logical path counters.
- Actual source calls.

Kiểm tra metrics endpoint/exporter version và tên metric thực tế trước khi tạo alert.

### 12.5. Dashboard theo tầng và theo tác động

Một dashboard nên có:

| Panel | Câu hỏi |
| --- | --- |
| L1 hit/miss/error | Pod-local cache có hữu ích? |
| Redis conditional hit/miss/error | L2 có phục vụ L1 misses? |
| Source calls/s by reason | Cache đang giảm tải nguồn hay tạo warm/retry load? |
| API p95/p99/errors | Người dùng có bị ảnh hưởng? |
| Invalidation lag/consumer health | Các replicas có theo kịp writes? |
| Stale served/rejected | Freshness contract có bị vi phạm? |
| Entries/bytes/evictions | Cache capacity có phù hợp? |
| Series count/scrape health | Telemetry có đáng tin và bounded? |

### 12.6. Alert vào hành vi, không chỉ hit rate

Một alert hữu ích có thể kết hợp:

```text
API p99 above target
AND origin calls/s above sustainable budget
AND Redis error rate or L1 cold misses increasing
AND traffic above minimum observation threshold
```

Ngưỡng phải lấy từ SLO/load test của service. Hit rate giảm trong lúc traffic thấp không nhất thiết là incident; hit rate cao nhưng stale served tăng có thể là incident nghiêm trọng.

## 13. Failure modes khi một tầng cache gặp sự cố

### 13.1. Redis timeout không phải miss

Khi Redis timeout, app không biết key có tồn tại hay không. Nếu xử lý timeout như miss, mỗi request có thể đọc DB:

```mermaid
flowchart TD
    R[Request] --> L1{Caffeine hit?}
    L1 -->|Yes| OK[Return valid value]
    L1 -->|No| L2{Redis available?}
    L2 -->|Yes| HIT{Redis hit?}
    HIT -->|Yes| FILL[Fill L1 and return]
    HIT -->|No| SRC[Controlled source load]
    L2 -->|No| CB[Circuit breaker / bulkhead]
    CB --> STALE{Stale permitted?}
    STALE -->|Yes| S[Serve within hard age]
    STALE -->|No| D[Controlled degraded response]
```

Chỉ cho phép stale response nếu data class và contract chấp nhận. Authorization, revocation, financial decisions hoặc inventory commits không được stale-ALLOW tùy tiện.

### 13.2. L1 có thể che Redis outage trong một thời gian

Khi Caffeine đang warm, Redis outage có thể không ảnh hưởng ngay các keys hot. Khi entries hết TTL/evict, request bắt đầu đi tới Redis fail path hoặc source. Vì vậy alert chỉ dựa API p99 ban đầu có thể phát hiện quá muộn.

Theo dõi Redis connectivity/latency độc lập với logical API hit rate.

### 13.3. Fallback DB không giới hạn

Nếu 12 pods mỗi pod fallback 500 source loads/s, tổng có thể đạt 6.000/s. Mỗi pod không thể tự quyết định nguồn chịu được toàn cluster. Source budget phải **global hoặc phân bổ rõ theo replicas**, có bounded queues và retry limits.

### 13.4. Retry amplification

Một Redis timeout có thể kích hoạt:

```text
HTTP client retry
× API gateway retry
× application Redis retry
× source client retry
```

Nhiều lớp retry nhân số attempts. Dùng deadline end-to-end, retry budget, jitter/backoff và tránh retry đồng thời ở mọi tầng. Không retry một operation idempotency-unsafe nếu chưa có request key.

### 13.5. Circuit breaker không đồng nghĩa cache correctness

Circuit breaker có thể ngăn gọi Redis liên tục khi đang lỗi, nhưng:

- Nó không biết cache value nào stale.
- Nó không bảo đảm source capacity.
- Nó không invalidation L1.
- Nó không khôi phục events bị lỡ.

Kết hợp circuit breaker với freshness validation, bulkhead, source admission và telemetry.

### 13.6. Negative caching

Có thể cache NOT_FOUND để giảm repeated lookups, nhưng phải phân biệt:

```text
authoritative NOT_FOUND
source timeout
permission denied
serialization error
dependency unavailable
```

Không cache timeout/500 thành NOT_FOUND. TTL negative cache thường cần policy riêng và phải xử lý resource vừa được tạo.

### 13.7. Cache stampede sau invalidation

Một bulk invalidation có thể làm hàng triệu L1 entries miss đồng thời. Biện pháp:

- Targeted invalidation theo resource/region.
- Staggered TTL/jitter trong hard freshness bounds.
- Per-key single-flight.
- Global source concurrency/rate budgets.
- Bounded background warm-up.
- Admission và load shedding theo priority.

Single-flight trong một JVM không tự gộp loaders trên tất cả pods.

### 13.8. Recovery cũng là một workload

Khi Redis phục hồi, không prewarm toàn keyspace ngay. Ramp theo budget:

```text
Phase 1: serve foreground traffic with source gate
Phase 2: warm top hot set under low concurrency
Phase 3: observe source and Redis p99
Phase 4: increase warm budget gradually
Phase 5: stop when benefit is low or source headroom shrinks
```

Mọi bước cần stop criteria, owner và rollback.

## 14. Chọn consistency model cho từng data class

Không cần mọi cache có strong consistency, nhưng phải nói rõ **độ trễ đồng bộ tối đa và hành vi khi vượt ngưỡng**.

### 14.1. Một ma trận policy mẫu

| Data class | Tolerance | Chiến lược tham khảo | Khi cache/propagation lỗi |
| --- | --- | --- | --- |
| Public description | Có thể stale ngắn | Versioned key + event invalidation + TTL bound | Có thể serve stale trong hard age |
| Search result | Eventual theo query/data version | Short TTL + selective admission | Rebuild theo budget |
| Product display price | Stale ngắn có thể hiển thị | Version/event + freshness metadata | Checkout revalidate |
| Checkout price | Không chấp nhận giá sai khi commit | Authoritative validation trong transaction | Fail closed/controlled error |
| Inventory reservation | Strong business guard | DB/authoritative reservation operation | Không dùng stale cache để commit |
| Permission/revocation | Revocation có deadline chặt | Authoritative/version check hoặc bounded invalidation | Không stale ALLOW |
| Immutable reference data | Ít thay đổi | Versioned namespace, long retention có thể phù hợp | Dùng version hiện hành |
| User preference | Scope riêng, freshness theo product | Tenant/user key + invalidation + TTL | Chỉ stale nếu contract cho phép |

Đây là ma trận minh họa. Product owner/security/domain owner phải xác nhận freshness, revocation và stale-serving policies cho hệ thật.

### 14.2. Eventual consistency phải có giới hạn

“Eventually consistent” không phải một deadline. Hãy định nghĩa:

```text
Normal propagation target: p99 <= 2s
Hard maximum stale age:    10s
If event lag > 2s:         alert
If age > 10s:              reject / authoritative revalidate
```

Các ngưỡng minh họa; không dùng nguyên xi cho mọi service. Nếu hệ không thể đo age/revision hoặc không thể reject stale, không thể chứng minh hard maximum stale age.

### 14.3. Read-your-writes

Người dùng vừa cập nhật giá và ngay sau đó đọc lại có thể cần thấy version mới. Một chiến lược:

- Write response trả committed revision.
- Read sau write mang expected revision/token.
- Cache layer chỉ trả value có revision >= expected.
- Nếu cache chưa có revision mới, đọc source hoặc chờ event theo deadline.

Không phụ thuộc vào việc load balancer route read về đúng pod đã xử lý write; request tiếp theo có thể vào pod khác.

### 14.4. Monotonic reads

Một người dùng không nên thấy v8 rồi sau đó thấy v7 nếu product yêu cầu monotonic reads. Lưu minimum observed revision trong request/session context hoặc dùng versioned source lookup; chỉ thực hiện nếu chi phí state/scope hợp lý. Không dùng session token làm metrics label.

### 14.5. Strong consistency không thể được tuyên bố chỉ vì TTL rất ngắn

TTL 1 giây vẫn cho phép stale trong cửa sổ 1 giây và có thể bị delay cleanup; event/loader race vẫn xảy ra. Strong consistency cần protocol đọc/ghi có thẩm quyền phù hợp, không phải giảm TTL đến một con số nhỏ.

## 15. Code pattern: outbox và consumer idempotent

Ví dụ dưới đây minh họa **shape của thiết kế**. Entity, repository, transaction management và broker API cần được điều chỉnh theo stack/version thực tế.

### 15.1. Ghi source và outbox trong cùng transaction

```java
@Service
public class ProductWriter {
    private final ProductRepository products;
    private final OutboxRepository outbox;

    public ProductWriter(ProductRepository products,
                         OutboxRepository outbox) {
        this.products = products;
        this.outbox = outbox;
    }

    @Transactional
    public long changePrice(String productId, BigDecimal newPrice) {
        Product product = products.findByIdForUpdate(productId)
            .orElseThrow();

        product.changePrice(newPrice);
        long revision = product.nextRevision();
        products.save(product);

        outbox.save(OutboxEvent.productChanged(
            productId, revision, Instant.now()));

        return revision;
    }
}
```

`@Transactional` ở đây bao trùm update source và insert outbox **nếu cả hai repositories tham gia cùng transaction manager/database transaction**. Nếu outbox nằm ở database khác, tính atomic không còn như ví dụ.

### 15.2. Relay phải xử lý retry và duplicate

Relay đọc các outbox rows chưa publish, publish event và đánh dấu trạng thái. Có thể xảy ra:

```text
publish event succeeded
process crashed before marking row published
relay restarts
same event is published again
```

Do đó consumer phải idempotent theo event ID/revision. Tránh thiết kế dựa vào “exactly once” end-to-end nếu broker + DB + cache không cung cấp transaction chung.

### 15.3. Consumer không được hạ revision

Pseudo-code:

```java
public void onProductChanged(ProductChanged event) {
    generationStore.advanceIfGreater(
        event.productId(), event.revision());

    localCaches.invalidateIfRevisionAtMost(
        event.productId(), event.revision());
}
```

`generationStore` và `localCaches` là abstraction của ứng dụng, không phải API built-in. Implementation phải bảo đảm update generation atomic theo key và local invalidation không xóa một value mới hơn event.

### 15.4. Event schema nên có version

```json
{
  "eventId": "opaque-event-id",
  "eventType": "ProductChanged",
  "schemaVersion": 1,
  "entityType": "Product",
  "entityId": "P42",
  "revision": 8,
  "occurredAt": "2026-12-05T04:00:00Z"
}
```

Payload ví dụ dùng synthetic ID. Trong production event cần có partition/ordering key, tenant scope nếu domain yêu cầu, compatibility policy và privacy controls. Không đưa toàn bộ sensitive payload nếu consumer chỉ cần identity/revision để invalidate.

### 15.5. Không lưu mọi invalidation vô thời hạn

Generation metadata có thể tạo key riêng và tăng cùng entity count. Đặt lifecycle/retention phù hợp:

- Generation phải tồn tại lâu hơn các stale values/old loaders có thể quay lại.
- Nếu generation hết hạn trước old loader, stale resurrection có thể tái xuất hiện.
- Nếu generation không bao giờ expire, metadata keyspace có thể tăng theo mọi entity từng tồn tại.
- Có thể dùng durable authoritative version hoặc bounded namespace/version strategy thay vì một pointer không giới hạn.

Đây là tradeoff cần được benchmark và review consistency; không có một TTL generation universal.

## 16. Spring Cache: những điều annotation không tự giải quyết

### 16.1. `@Cacheable` là abstraction, không phải distributed coherence protocol

```java
@Cacheable(
    cacheNames = "productViews",
    key = "#tenantId + ':' + #productId + ':' + #locale"
)
public ProductView getProduct(
        String tenantId, String productId, String locale) {
    return repository.loadView(tenantId, productId, locale);
}
```

Annotation mô tả cache method invocation. Nó không tự:

- Tạo L1→L2 hierarchy.
- Broadcast invalidation sang mọi JVM.
- Giải quyết stale resurrection.
- Bảo đảm transaction commit ordering.
- Revalidate authorization ở cache hit.
- Đo logical request source avoidance.

### 16.2. Self-invocation có thể bypass proxy

Spring Cache annotation thường được áp dụng qua proxy. Nếu một method trong cùng class gọi trực tiếp method `@Cacheable`, call có thể không đi qua proxy và không kích hoạt caching như mong đợi. Test integration phải đi qua đúng bean/proxy path.

### 16.3. `sync=true` không đồng bộ mọi instances

`@Cacheable(sync = true)` có thể giúp phối hợp load cùng key theo capabilities của provider/cache implementation. Không mặc định nó tạo distributed lock/single-flight giữa mọi JVM. Với Redis-backed cache cần xác minh provider semantics và failure behavior.

### 16.4. `@CacheEvict` timing không thay thế outbox

`@CacheEvict` có thể được cấu hình trước/sau invocation, nhưng transaction advice ordering quyết định quan hệ với DB commit. Local cache eviction cũng không tự purge Redis/CDN hoặc các L1 khác. Nếu invalidation cần durable propagation, ghi event trong transaction và dùng consumer protocol.

### 16.5. CacheResolver/CacheManager động là rủi ro capacity

Nếu code tạo cache region theo tenant hoặc request:

```text
cacheName = "productViews:" + tenantId
```

thì số native caches, metric series và lifecycle objects có thể tăng theo tenants. Giữ regions cố định; phân biệt data bằng keys chứa đúng scope.

### 16.6. Multi-cache annotation không chứng minh hierarchy

Một method gắn nhiều cache names không nên được hiểu là L1 rồi L2 với semantics đầy đủ. Hành vi lookup/update phụ thuộc Spring Cache abstraction/provider và cấu hình; hãy kiểm tra implementation thật hoặc viết một cache manager/decorator rõ ràng.

### 16.7. Kiểm tra auth trước khi dùng cached body

Nếu authorization chỉ chạy bên trong method được `@Cacheable` intercept, cache hit có thể bỏ qua method body. Đặt authorization ở security boundary chạy trên mọi request hoặc thiết kế key/validation theo principal scope đã được tin cậy; không tin header tenant/user do caller tự gửi.

## 17. Thiết kế observability bằng Micrometer với labels cố định

Một registry counter đơn giản:

```java
enum CacheTier {
    L1("l1"), REDIS("redis");
    final String label;
    CacheTier(String label) { this.label = label; }
}

enum CacheOutcome {
    HIT("hit"), MISS("miss"), ERROR("error");
    final String label;
    CacheOutcome(String label) { this.label = label; }
}
```

Đăng ký trước các counters theo tập hữu hạn:

```java
Counter counter = Counter.builder("cache.lookup")
    .tag("cache_name", "productViews")
    .tag("tier", tier.label)
    .tag("outcome", outcome.label)
    .register(registry);
```

Trong request chỉ increment counter đã đăng ký. **Không** làm:

```java
Counter.builder("cache.lookup")
    .tag("cache_key", cacheKey)
    .tag("tenant_id", tenantId)
    .register(registry)
    .increment();
```

Mỗi tổ hợp label mới có thể tạo time series mới. Một triệu keys không nên tạo một triệu metric series.

### 17.1. Metrics cho invalidation

Các metric families có thể gồm:

```text
cache_invalidation_events_total{cache_name,result}
cache_invalidation_lag_seconds{cache_name}
cache_consumer_last_processed_revision{cache_name}
cache_stale_reject_total{cache_name,reason}
cache_generation_mismatch_total{cache_name}
```

Metric revision gauge chỉ có ý nghĩa nếu revision là số có thứ tự và labels bounded; không thêm entity ID/revision động làm label.

### 17.2. PromQL minh họa

L1 hit rate:

```promql
sum by (cache_name) (
  rate(cache_lookup_total{tier="l1",outcome="hit"}[5m])
)
/
clamp_min(
  sum by (cache_name) (
    rate(cache_lookup_total{tier="l1",outcome=~"hit|miss"}[5m])
  ),
  1e-9
)
```

Redis conditional hit rate:

```promql
sum by (cache_name) (
  rate(cache_lookup_total{tier="redis",outcome="hit"}[5m])
)
/
clamp_min(
  sum by (cache_name) (
    rate(cache_lookup_total{tier="redis",outcome=~"hit|miss"}[5m])
  ),
  1e-9
)
```

Đây là tỷ lệ theo lookup của từng tier; Redis mẫu số chỉ gồm những lookup thực sự đến Redis. Tách error rate và logical request source avoidance; khi không có traffic, không diễn giải mẫu số gần 0 thành cache hỏng.

### 17.3. Invalidation lag histogram

Dùng Timer/Histogram để đo khoảng thời gian từ source commit đến consumer processed. Định nghĩa rõ:

- Timestamp có đồng bộ clock không?
- Lag đo tới Redis update hay tới L1 invalidation cuối cùng?
- Consumer ack có đảm bảo local cache đã evict không?
- Nếu không có per-pod acknowledgement, metric đại diện population nào?

Đừng đặt pod ID/entity ID vào mọi metric labels chỉ để đo từng instance/resource; dùng consumer health/offsets và bounded instance labels.

## 18. Kiểm thử tính đúng đắn của cache nhiều tầng

Một benchmark chỉ đo RPS và p99 không chứng minh các tiers đồng bộ. Cần deterministic tests cho các race và integration tests cho propagation thực tế.

### 18.1. Test stale resurrection bằng barrier

Thiết kế test:

1. Seed DB/cache revision 7.
2. Reader bắt đầu load v7 nhưng dừng trước khi publish cache.
3. Writer commit v8 và phát invalidation revision 8.
4. Xác nhận Redis/L1 generation đã lên 8.
5. Cho reader cũ tiếp tục publish v7.
6. Assert cache không chấp nhận v7 và request mới không trả v7.

Pseudo-code:

```java
CountDownLatch oldReadCompleted = new CountDownLatch(1);
CountDownLatch allowOldLoaderToPublish = new CountDownLatch(1);

// Fake source trả snapshot v7 và dừng trước cache.put().
Future<Void> oldLoad = executor.submit(() -> {
    ProductView stale = source.loadSnapshot("P42"); // v7
    oldReadCompleted.countDown();
    allowOldLoaderToPublish.await();
    cacheWriter.putIfCurrentRevision("P42", stale);
    return null;
});

oldReadCompleted.await();
writer.commitRevision("P42", 8);
invalidation.handle(new ProductChanged("P42", 8));
allowOldLoaderToPublish.countDown();
oldLoad.get();

assertEquals(8, cacheReader.get("P42").revision());
```

Đây là **skeleton kiểm thử**, không chạy được nguyên xi nếu thiếu fixture/abstractions; test method cần khai báo `throws Exception` và import các kiểu `CountDownLatch`, `Future`/`ExecutorService`. Điểm quan trọng là cố định thứ tự interleaving để test không phụ thuộc may rủi của scheduler.

### 18.2. Test duplicate và out-of-order events

Input:

```text
event P42 revision 8
event P42 revision 8 (duplicate)
event P42 revision 7 (late)
event P42 revision 9
```

Expected:

```text
generation: 8 → 8 → 8 → 9
never moves backward
consumer processing is idempotent
L1 v9 is not removed by stale event v7
```

### 18.3. Test missed Pub/Sub event

1. Tạo hai application instances A/B.
2. A subscribe thành công, B tạm ngắt subscription.
3. Writer commit v8 và publish invalidation.
4. A nhận event, B bỏ lỡ.
5. Reconnect B.
6. Chạy reconciliation/version refresh.
7. Assert B không phục vụ v7 vượt hard freshness.

Nếu thiết kế không có replay/reconciliation và TTL là safety net duy nhất, test phải chứng minh **stale age không vượt bound** trong các điều kiện đã giả định.

### 18.4. Test write transaction rollback

Giả lập:

```text
UPDATE source v7 → v8
INSERT outbox event
transaction rollback
```

Expected: DB vẫn v7, outbox event không được relay như một committed update. Nếu cache đã bị invalidated trước transaction rollback, đó có thể chỉ tạo miss thừa; nhưng test cần xác minh không có event “v8” sai.

### 18.5. Test process crash sau commit

Giả lập DB + outbox commit thành công, process chết trước relay publish. Sau restart, relay phải tìm thấy event pending và publish. Đây là tình huống chứng minh lợi ích durability của outbox.

### 18.6. Test event consumer crash/retry

Consumer nhận event, update generation thành công, crash trước ack. Khi redelivery:

- Generation update phải idempotent.
- Không hạ revision.
- Không tạo duplicate side effects nguy hiểm.
- Lag/failed attempts phải quan sát được.

### 18.7. Test authorization trên mọi tầng

Seed cùng resource ID trong hai tenants:

```text
tenant A / P42 → price=100 / revision=8
tenant B / P42 → price=200 / revision=3
```

Đọc qua:

- Caffeine hit.
- Redis hit.
- Source fallback.
- CDN/HTTP cache nếu response có thể shared.

Assert không có response nào dùng value tenant A cho tenant B. Revoke access giữa lúc L1/CDN đã warm và xác minh không stale-ALLOW ngoài policy.

## 19. Integration test và ma trận lỗi

| Scenario | Cách dựng | Điều phải xác minh |
| --- | --- | --- |
| L1 hit | Warm Caffeine | Không chạm Redis/source; auth vẫn chạy |
| L1 miss/L2 hit | Evict L1, giữ Redis | L1 refill đúng revision |
| L1/L2 miss | Cold test namespace | Source load được giới hạn |
| Redis timeout | Inject network timeout | Error khác miss; source gate hoạt động |
| Redis failover | Controlled failover | Client reconnect, replica lag được quan sát |
| L1 Pub/Sub disconnect | Ngắt subscriber một pod | Reconciliation/TTL hard bound hoạt động |
| Duplicate event | Publish lại event | Consumer idempotent |
| Out-of-order event | Gửi revision 8 rồi 7 | Generation không lùi |
| Stale loader | Pause loader v7, commit v8 | Không stale resurrection |
| DB rollback | Rollback source/outbox transaction | Không phát invalidation revision sai |
| Process crash after commit | Dừng relay sau commit | Outbox event được publish sau restart |
| Consumer crash before ack | Retry event | Không duplicate side effect |
| Bulk invalidation | Invalidate region có kiểm soát | Source load không vượt budget |
| TTL expiry wave | Đồng bộ một nhóm expiry | Miss rate/source p99 vẫn trong envelope |
| Cold pod scale-out | Thêm JVM mới | Redis/source QPS không bùng nổ |
| CDN stale | Giữ edge object, purge | Propagation/age theo contract |
| `Vary` mismatch | Locale/header khác | Không trả content sai representation |
| Private response | Personalized/authenticated body | Shared cache không rò data |
| Negative cache | NOT_FOUND rồi tạo resource | New resource xuất hiện trong freshness bound |
| Source outage | DB timeout | Không cache timeout thành NOT_FOUND |
| Metrics cardinality | Nhiều keys/tenants | Series count vẫn bounded |
| Telemetry loss | Scrape/collector lỗi | Alert telemetry health riêng |

### 19.1. Đo trên nhiều JVM, không chỉ unit test

Một test dùng `SimpleMeterRegistry` hoặc in-memory cache không mô phỏng Redis network, pub/sub reconnect, process restart và CDN purge. Dùng test topology có ít nhất hai application instances để kiểm tra **cross-instance invalidation**.

### 19.2. Không chạy fault injection phá hủy trên shared production

Redis failover, DB pause, bulk invalidation và cache purge có thể ảnh hưởng service khác. Chạy trên dedicated staging/canary với blast radius, owner, rate limits, stop conditions và rollback rõ.

### 19.3. Định nghĩa consistency SLO

Ví dụ:

```text
For public product descriptions:
  p99 invalidation propagation <= 2s
  max stale age <= 10s

For permission revocation:
  no stale ALLOW after authoritative revoke acknowledgement

For checkout price:
  commit uses authoritative revision/price
```

Đây là mẫu cách viết contract, không phải target áp dụng cho mọi hệ. Đo đúng semantics của mỗi data class.

## 20. Chọn số tầng bằng decision record, không bằng xu hướng

Trước khi thêm tầng mới, viết decision record ngắn:

```text
Problem:
  Which source workload or latency is above target?

Evidence:
  API p99, source calls/s, cache hit by tier, DB pool wait

Candidate:
  optimize current cache / add L1 / add CDN / optimize source

Consistency:
  freshness, invalidation, version, read-your-writes

Observability:
  metrics, traces, invalidation lag, stale served/rejected

Failure:
  Redis down, L1 cold, event lost, source overloaded

Capacity:
  heap copies, Redis bytes, network, source headroom

Validation:
  race tests, multi-JVM integration, load/failover test

Owner and rollback:
  ...
```

### 20.1. So sánh lựa chọn

| Lựa chọn | Lợi ích | Chi phí/rủi ro |
| --- | --- | --- |
| Tối ưu SQL/index | Giảm source latency/load | DB schema/query tuning |
| Giảm payload | Giảm network/memory/serialization | API DTO/version migration |
| Cải thiện Redis hiện có | Ít tầng hơn, shared cache | Network vẫn có |
| Thêm Caffeine L1 | Local hits nhanh | L1 copies, invalidation fan-out |
| Thêm CDN | Giảm origin traffic gần client | HTTP cache scope/purge/headers |
| Versioned immutable objects | Đồng bộ đơn giản hơn | Version pointer/retention |
| Event invalidation | Propagation nhanh | Delivery/ordering/replay |

### 20.2. Tính lợi ích ròng

Ước lượng:

\[
\text{Net benefit}=
\text{source cost saved}+\text{latency value}
-\text{memory/network/CPU cost}
-\text{operations/consistency risk}
\]

Không phải mọi thành phần đều dễ quy thành tiền. Có thể dùng SLO/error budget, capacity headroom và complexity as explicit criteria thay vì bịa một số ROI chính xác.

### 20.3. Khi L1 đáng thêm

L1 có cơ sở khi:

- Redis p95/p99 là phần đáng kể của API latency.
- Working set hot đủ lớn và reuse đủ cao.
- Heap còn headroom sau khi tính object footprint/GC.
- Có invalidation/revision contract cho mọi instances.
- Cold-start source budget đã được kiểm chứng.
- Metrics cho biết L1 giúp giảm Redis calls thực sự.

### 20.4. Khi CDN đáng thêm

CDN phù hợp hơn cho public, cacheable content có URL/version/header semantics rõ. Không đặt CDN shared cache trước personalized response chỉ để giảm origin traffic nếu cache key chưa phân biệt đúng scope và authorization.

### 20.5. Khi nên dừng ở một tầng

Nếu Redis đã đáp ứng p99/source load, Caffeine không cải thiện đáng kể trong A/B test, hoặc invalidation cost vượt lợi ích, giữ một tầng có thể là lựa chọn tốt hơn. **Số tầng ít không phải mục tiêu tự thân; tính đúng đắn và chi phí vận hành mới quyết định.**

## 21. Rollout một tầng cache mới theo từng bước

Không triển khai L1, Redis invalidation protocol và CDN cùng một lần. Khi có nhiều thay đổi, nếu stale data xuất hiện sẽ khó biết tầng nào gây ra.

### 21.1. Giai đoạn 0: baseline và contract

Trước khi viết cache code:

- Định nghĩa source of truth, revision và data class.
- Ghi freshness/stale-serving contract.
- Xác định logical key schema, tenant/locale/auth scope.
- Đo API p95/p99, source calls, Redis latency và current cache hit.
- Xác nhận source sustainable capacity khi cache cold.
- Viết test stale resurrection, duplicate/out-of-order events.
- Đặt owner và runbook cho invalidation.

### 21.2. Giai đoạn 1: sửa consistency ở tầng hiện có

Trước khi thêm L1:

1. Đảm bảo Redis key/value có schema/version rõ.
2. Ghi source revision trong cache envelope.
3. Đưa invalidation event vào transactional outbox nếu cần durability.
4. Xử lý consumer idempotency và out-of-order revisions.
5. Đo propagation lag.
6. Xác nhận Redis cache-aside đã xử lý loader/write race.

Nếu tầng Redis hiện tại chưa đúng, thêm Caffeine sẽ nhân stale copies.

### 21.3. Giai đoạn 2: triển khai L1 nhưng ban đầu không phục vụ traffic

Có thể deploy L1 instrumentation/feature flag trước:

```text
L1 read disabled
L1 write disabled or shadow populate
invalidation subscriber active
metrics and traces enabled
```

Kiểm tra subscription, event ordering, memory budget, cache names và telemetry. Nếu dùng shadow mode, đảm bảo nó không tạo source loads ngoài budget.

### 21.4. Giai đoạn 3: canary đọc L1

Cho một tỷ lệ nhỏ traffic:

- Enable L1 reads theo cohort/canary.
- Kiểm tra authorization trên cache hit.
- So sánh response revision với Redis/source sample.
- Theo dõi Redis QPS giảm bao nhiêu.
- Đo L1 hit rate, p99, heap/GC và invalidation lag.
- Kiểm tra source misses khi canary pod restart.

Không dùng user ID làm metric label cho cohort; dùng bounded cohort hoặc routing flag.

### 21.5. Giai đoạn 4: tăng traffic có stop criteria

Tăng từng bước khi:

```text
API p99 and errors within SLO
L1 stale served = 0 for strict data classes
invalidation propagation within contract
Redis/source load improves as expected
JVM heap/GC remains within budget
no cross-tenant or authorization mismatch
```

Nếu bất kỳ điều kiện correctness nào fail, dừng rollout ngay cả khi p99 tốt hơn.

### 21.6. Giai đoạn 5: thêm CDN sau khi HTTP contract rõ

Chỉ cache public/eligible responses. Kiểm tra:

- `Cache-Control`, `Vary`, ETag/Last-Modified.
- URL/version/cache-key canonicalization.
- Public/private response classification.
- Purge propagation và stale policy.
- Authenticated/personalized response không lọt shared cache.

CDN có thể được rollout riêng sau L1/Redis để giữ nguyên khả năng xác định nguyên nhân.

### 21.7. Rollback không được làm lạnh tất cả tiers cùng lúc

Nếu L1 có lỗi:

- Tắt L1 reads theo feature flag hoặc route traffic dần.
- Giữ Redis L2 nếu nó vẫn đúng.
- Giới hạn Redis/source fallback để không tạo stampede.
- Không xóa Redis keyspace hoặc restart mọi pods đồng thời.
- Kiểm tra các L1 values còn stale trước khi bật lại.

Rollback code không đồng nghĩa xóa mọi cache; hãy giữ version compatibility và invalidation contract.

## 22. Runbook: dữ liệu stale hoặc invalidation không lan tới mọi tầng

**Bước 1 — Xác nhận data class và mức ảnh hưởng.** Giá hiển thị, checkout, inventory, permission hay public description? Kiểm tra stale có vượt hard freshness hoặc tạo security impact không.

**Bước 2 — Tìm authoritative revision.** Xác định DB/source committed version, timestamp và transaction ID qua công cụ audit được phép.

**Bước 3 — Xác định tầng trả response.** Trace request cho biết CDN, Caffeine, Redis hay source; không suy từ việc Redis đang chứa giá mới.

**Bước 4 — So sánh revisions/age.** Kiểm tra version của value ở tầng nghi vấn và mốc source commit. Không dump raw sensitive payload.

**Bước 5 — Kiểm tra outbox.** Event có được commit cùng transaction không, relay publish chưa, retry/DLQ có pending không?

**Bước 6 — Kiểm tra event consumer.** Consumer lag, disconnect, duplicate, out-of-order, rejected event hoặc lỗi decode?

**Bước 7 — Kiểm tra Redis generation/value.** Generation có monotonic không? Value revision thấp có được ghi lại sau invalidation không?

**Bước 8 — Kiểm tra L1 instances.** Có pod nào chưa subscribe/reconcile? Pod mới có readiness trước subscription không? Có event bị lỡ khi reconnect?

**Bước 9 — Kiểm tra CDN/browser layer.** HTTP cache headers, `Vary`, ETag, surrogate key và purge status có đúng không?

**Bước 10 — Áp dụng response policy theo data class.** Reject stale, authoritative revalidate hoặc controlled error nếu contract yêu cầu; không stale-ALLOW sensitive data.

**Bước 11 — Khắc phục có giới hạn.** Targeted invalidation/version bump/purge theo resource; tránh `invalidateAll()` hoặc purge toàn CDN nếu không cần.

**Bước 12 — Bảo vệ nguồn.** Single-flight, global source bulkhead, bounded queue và warm-up quota; không để tất cả pods reload cùng lúc.

**Bước 13 — Xác minh propagation.** Theo dõi revision/generation, consumer lag, L1 stale rejects và source QPS đến khi các tầng theo kịp.

**Bước 14 — Ghi nhận root cause.** Lost event, ordering, stale loader, key mismatch, TTL mismatch, CDN header hay auth bypass?

**Bước 15 — Thêm regression test và cập nhật contract.** Tạo deterministic race/event-loss test và alert để sự cố được phát hiện sớm hơn.

### 22.1. Khi có stale ALLOW sau revocation

Đây là sự cố correctness/security. Dừng serving stale authorization grants theo incident policy, dùng authoritative check/deny path và xử lý theo security incident process. Không xem đây chỉ là cache miss/latency issue.

### 22.2. Khi invalidation lag tăng nhưng chưa có stale served

Kiểm tra event backlog/consumer health và hard-age guard. Nếu age sắp vượt contract, có thể chủ động reject/revalidate nhóm dữ liệu liên quan hoặc giảm traffic/warm tasks theo policy. Không chờ tới khi người dùng báo sai dữ liệu.

### 22.3. Khi source QPS tăng sau bulk invalidation

Pause background warm, giữ global source budget, xác định hot set và dùng targeted/staggered refill. Không tăng retries hay prewarm toàn keyspace để ép hit rate lên ngay.

### 22.4. Khi metrics không còn dữ liệu

Kiểm tra telemetry pipeline riêng: scrape errors, exporter, cardinality filters và collector. **Không suy “không thấy stale metric” nghĩa không có stale values** nếu metric pipeline đang lỗi.

## 23. Checklist trước khi chấp nhận một kiến trúc nhiều tầng

### 23.1. Data contract

- [ ] Source of truth được xác định cho từng data class.
- [ ] Hard freshness/stale-serving policy được domain owner xác nhận.
- [ ] Tenant, user, locale, permission và version nằm trong key/scope đúng.
- [ ] Có source revision/generation khi cần chống stale resurrection.
- [ ] Negative cache phân biệt authoritative NOT_FOUND với dependency errors.
- [ ] Read-your-writes/monotonic reads được mô tả nếu nghiệp vụ yêu cầu.

### 23.2. Write và invalidation

- [ ] DB commit và invalidation event có durability phù hợp.
- [ ] Event mang identity, revision và schema version.
- [ ] Consumer idempotent, chịu duplicate/out-of-order.
- [ ] L1 instances nhận/reconcile events.
- [ ] Loader cũ không thể publish revision thấp hơn generation hiện tại.
- [ ] CDN/browser policy có purge/revalidation/TTL contract.
- [ ] Event lag và stale served/rejected được đo.

### 23.3. Failure và capacity

- [ ] Redis timeout được phân biệt với miss.
- [ ] Global source bulkhead/rate budget có giới hạn.
- [ ] Per-key single-flight không bị nhầm là global protection.
- [ ] Retry/deadline policy không nhân attempts qua nhiều tầng.
- [ ] Cold start/rolling restart/Redis failover đã được test.
- [ ] Bulk invalidation và recovery warm-up có quota.
- [ ] Caffeine heap, Redis memory, replicas và network có budget.

### 23.4. Observability

- [ ] Hit/miss/error được đo theo từng tier.
- [ ] Logical request path và actual source calls có semantics rõ.
- [ ] L1/L2 conditional hit rates có mẫu số riêng.
- [ ] Invalidation propagation lag có định nghĩa.
- [ ] Metrics labels bounded; không có raw key/user/tenant IDs.
- [ ] Provider auto-binding không double-count custom metrics.
- [ ] Dashboard/alerts có API SLO, source load, stale và telemetry health.

### 23.5. Rollout và ownership

- [ ] Baseline trước thay đổi đã lưu.
- [ ] L1/CDN được rollout riêng theo canary.
- [ ] Có feature flag và rollback không cần flush toàn cache.
- [ ] Có owner cho mỗi tier và invalidation path.
- [ ] Runbook có stop criteria và escalation.
- [ ] Integration test chạy trên ít nhất hai instances.
- [ ] Regression tests cho stale resurrection, event loss và auth scope.

Nếu một mục correctness/security chưa đạt, không bù bằng hit rate hay p99 tốt.

## 24. Những sai lầm thường gặp

**Sai lầm 1: “Thêm L1 luôn làm hệ thống nhanh hơn.”** L1 có thể giảm Redis round trips nhưng thêm heap copies, invalidation fan-out và cold-start load.

**Sai lầm 2: “Redis đúng thì request nào cũng đúng.”** Caffeine local hoặc CDN có thể vẫn giữ revision cũ.

**Sai lầm 3: “Hai tầng cùng TTL thì đã đồng bộ.”** TTL chỉ giới hạn age theo từng tầng, không đảm bảo propagation tức thì hay cùng phiên bản.

**Sai lầm 4: “Hit rate tổng 99% nghĩa cache hiệu quả.”** Không biết tier, denominator, source avoidance và stale correctness thì tỷ lệ đó ít ý nghĩa.

**Sai lầm 5: “L1 hit và Redis hit có thể cộng phần trăm.”** Redis hit thường có mẫu số là L1 misses; cần tính trên logical requests.

**Sai lầm 6: “Redis keyspace hit counter là app logical hit rate.”** Nó có thể bao gồm nhiều clients/commands và không tính Caffeine.

**Sai lầm 7: “Redis timeout chỉ là một miss.”** Timeout là error; fallback DB vô hạn có thể tạo source overload.

**Sai lầm 8: “Xóa cache sau DB commit luôn giải quyết stale data.”** Loader đã đọc snapshot cũ có thể ghi lại sau khi invalidation hoàn tất.

**Sai lầm 9: “Chỉ lưu sourceVersion trong JSON là chống stale resurrection.”** Cần so sánh revision/generation trước khi publish/serve.

**Sai lầm 10: “Pub/Sub bảo đảm mọi JVM nhận invalidation.”** Subscriber disconnected có thể bỏ lỡ event; cần reconciliation, replay hoặc hard TTL safety net.

**Sai lầm 11: “Pub/Sub là durable event log.”** Pub/Sub không mặc định lưu event để consumer offline replay.

**Sai lầm 12: “Exactly-once delivery giải quyết mọi duplicate.”** DB, broker và cache không tự có một transaction end-to-end; consumer vẫn cần idempotency.

**Sai lầm 13: “Event revision cũ đến muộn cứ xóa cache.”** Event out-of-order có thể evict value mới hoặc hạ generation nếu logic sai.

**Sai lầm 14: “Invalidation event chỉ cần entity ID.”** Revision/generation giúp chống out-of-order và xác định value nào được phép tồn tại.

**Sai lầm 15: “Outbox publish xong là tất cả caches đã đồng bộ.”** Outbox bảo đảm event được ghi bền cùng transaction; consumers vẫn cần xử lý và propagation lag.

**Sai lầm 16: “Local AFTER_COMMIT listener thay được outbox.”** Process crash sau commit có thể làm mất local callback/event.

**Sai lầm 17: “Ghi Redis trước DB commit là an toàn.”** Transaction có thể rollback sau khi cache đã đổi; phải có write protocol/fencing rõ.

**Sai lầm 18: “Write-through tự atomic với DB.”** DB commit và Redis update thường là hai hệ thống khác nhau; partial failure cần được xử lý.

**Sai lầm 19: “Write-behind phù hợp mọi dữ liệu vì nhanh.”** Nó thay đổi durability/order/source-of-truth semantics, rủi ro với dữ liệu giao dịch.

**Sai lầm 20: “Một Caffeine invalidation trên pod writer đủ.”** Các JVM khác vẫn giữ local entries.

**Sai lầm 21: “invalidateAll là cách chắc chắn để sửa một key.”** Nó có thể tạo cold-cache stampede và source QPS spike.

**Sai lầm 22: “sync=true tạo distributed single-flight.”** Phạm vi phụ thuộc provider/instance; không mặc định phối hợp mọi JVM.

**Sai lầm 23: “Spring Cache annotation tự tạo L1→L2.”** Abstraction/provider configuration không tự cung cấp hierarchy và coherence.

**Sai lầm 24: “Self-invocation luôn đi qua Spring Cache proxy.”** Call nội bộ cùng class có thể bypass proxy.

**Sai lầm 25: “Authorization nằm trong method cacheable vẫn chạy trên cache hit.”** Cache hit có thể bỏ qua method body; auth phải ở boundary chạy mọi request.

**Sai lầm 26: “Key chỉ cần product ID.”** Thiếu tenant/locale/authorization scope có thể trộn dữ liệu giữa callers.

**Sai lầm 27: “CDN chỉ cache theo URL nên không có vấn đề scope.”** Headers, cookies, authorization và Vary ảnh hưởng cache key/eligibility.

**Sai lầm 28: “private và no-cache có cùng nghĩa.”** HTTP caching directives có semantics khác; cần hiểu shared/private storage và revalidation.

**Sai lầm 29: “Purge CDN đồng bộ tức thì mọi edge/browser.”** Purge propagation có thể bất đồng bộ; browser caches không luôn bị server xóa chủ động.

**Sai lầm 30: “stale-while-revalidate an toàn cho mọi data class.”** Stale permission, checkout price hoặc inventory có thể vi phạm nghiệp vụ/security.

**Sai lầm 31: “TTL 1 giây nghĩa strong consistency.”** TTL ngắn vẫn có stale window, cleanup delay và loader/event race.

**Sai lầm 32: “Cache timeout thành NOT_FOUND để tăng negative hit rate.”** Dependency errors không phải authoritative absence.

**Sai lầm 33: “Mọi cache value đều có thể xóa bất kỳ lúc nào.”** Redis có thể chứa session, locks, counters và idempotency state không thể rebuild tùy tiện.

**Sai lầm 34: “FLUSHALL chỉ xóa product cache.”** Nó có thể xóa nhiều applications/namespaces trên server dùng chung.

**Sai lầm 35: “Một metric cache_hit_total là đủ cho hệ nhiều tầng.”** Cần per-tier outcomes, logical request path, source calls và freshness/invalidation metrics.

**Sai lầm 36: “Đưa cache key vào metric để tìm hot keys.”** High-cardinality labels làm series explosion và có thể lộ identifiers.

**Sai lầm 37: “Hash key làm metric cardinality thấp.”** Hash một-một vẫn tạo một series cho mỗi key.

**Sai lầm 38: “Cộng provider counters và application counters.”** Có thể double-count cùng một lookup khi Actuator auto-binding và wrapper cùng instrument.

**Sai lầm 39: “Không thấy stale metrics nghĩa là không có stale data.”** Telemetry pipeline có thể drop/scrape fail; cần health monitoring riêng.

**Sai lầm 40: “Thêm cache layer trước rồi nghĩ cách đo sau.”** Không có baseline và per-tier observability thì không chứng minh được tầng mới mang lại lợi ích hay tạo lỗi.

## 25. Câu hỏi tự kiểm tra

**Câu 1.** Cache hierarchy trả lời câu hỏi gì?

*Đáp án gợi ý:* Thứ tự lookup và fallback giữa L1, L2 và source; không tự giải quyết đồng bộ write/invalidation.

**Câu 2.** Redis primary/replica có tự invalidation Caffeine trên mọi JVM không?

*Đáp án gợi ý:* Không; application-level L1 invalidation cần event/propagation/reconciliation riêng.

**Câu 3.** Phân biệt consistency và freshness.

*Đáp án gợi ý:* Consistency nói về quan hệ giữa các reads/writes/versions; freshness nói value cũ bao lâu so với source hoặc mốc nghiệp vụ.

**Câu 4.** Nếu L1 hit 70%, Redis conditional hit 80%, effective source avoidance là bao nhiêu?

*Đáp án gợi ý:* 70% + 30%×80% = 94%; không cộng hai percentages trực tiếp.

**Câu 5.** Với L1=0,2ms, Redis=2ms, source=35ms, hit rates như câu 4, mean latency đơn giản là bao nhiêu?

*Đáp án gợi ý:* Khoảng 2,90ms theo mô hình nhánh cố định, chưa tính queues/serialization/network ngoài giả định.

**Câu 6.** Vì sao mean latency công thức không cho biết p99?

*Đáp án gợi ý:* p99 phụ thuộc phân phối tail, queueing, retries, GC và variance; cần histogram/trace measurements.

**Câu 7.** Stale resurrection là gì?

*Đáp án gợi ý:* Loader bắt đầu đọc v7, writer commit v8 và invalidates cache, rồi loader cũ ghi v7 trở lại sau invalidation.

**Câu 8.** Vì sao cache envelope có sourceVersion chưa đủ?

*Đáp án gợi ý:* Code phải so sánh revision/generation trước khi ghi/serve; field metadata đơn thuần không ngăn stale writes.

**Câu 9.** Versioned keys giúp gì và còn rủi ro nào?

*Đáp án gợi ý:* Key theo revision không bị loader cũ ghi đè version mới; current-version pointer vẫn có thể stale và old keys cần cleanup.

**Câu 10.** Transactional outbox giải quyết vấn đề nào?

*Đáp án gợi ý:* Ghi source update và event trong cùng DB transaction để process crash sau commit không làm mất ý định publish; consumer vẫn eventual và phải idempotent.

**Câu 11.** Vì sao local AFTER_COMMIT listener không luôn đủ?

*Đáp án gợi ý:* Process có thể crash sau commit trước khi listener chạy; outbox lưu event bền hơn.

**Câu 12.** Redis Pub/Sub có đảm bảo subscriber offline nhận lại invalidation không?

*Đáp án gợi ý:* Không; cần durable replay/reconciliation hoặc TTL/version safety net.

**Câu 13.** Consumer xử lý event revision 8 rồi event revision 7 phải làm gì?

*Đáp án gợi ý:* Không hạ generation; xử lý idempotent và không xóa value mới hơn theo stale event.

**Câu 14.** Vì sao bulk invalidation có thể gây stampede?

*Đáp án gợi ý:* Nhiều L1 entries bị xóa cùng lúc, nhiều pods miss rồi load Redis/source đồng thời.

**Câu 15.** Per-key single-flight có bảo vệ source khỏi 10.000 distinct misses không?

*Đáp án gợi ý:* Không; cần global bulkhead/rate budget/bounded queue.

**Câu 16.** Vì sao Redis timeout phải tách khỏi cache miss?

*Đáp án gợi ý:* Timeout không biết key có tồn tại; gộp thành miss có thể fallback DB và gây overload.

**Câu 17.** Outbox publish thành công nhưng process crash trước khi đánh dấu row published gây gì?

*Đáp án gợi ý:* Event có thể publish lần nữa; consumer phải idempotent theo event ID/revision.

**Câu 18.** Read-your-writes có thể được bảo đảm thế nào qua nhiều pods?

*Đáp án gợi ý:* Write trả committed revision; read mang expected revision và chỉ chấp nhận cache value đủ mới, nếu không thì source/revalidate.

**Câu 19.** Tại sao Spring Cache annotation không phải coherence protocol?

*Đáp án gợi ý:* Nó mô tả method caching, không tự tạo distributed invalidation, version fencing, L1/L2 hierarchy hoặc transaction ordering.

**Câu 20.** Vì sao self-invocation có thể bỏ qua caching?

*Đáp án gợi ý:* Spring annotation thường qua proxy; internal call cùng class có thể không đi qua proxy.

**Câu 21.** sync=true có mặc định distributed lock trên mọi JVM không?

*Đáp án gợi ý:* Không; semantics phụ thuộc provider/cache instance, cần kiểm chứng.

**Câu 22.** Vì sao authorization cần chạy trên mọi cache hit?

*Đáp án gợi ý:* Cache body có thể bỏ qua method body; quyền có thể đã bị revoke hoặc caller scope khác.

**Câu 23.** `private` và `no-cache` trong HTTP caching khác nhau thế nào?

*Đáp án gợi ý:* private giới hạn shared cache storage; no-cache cho phép lưu nhưng yêu cầu revalidation trước reuse.

**Câu 24.** `Vary` giúp gì cho CDN/browser?

*Đáp án gợi ý:* Phân biệt representations theo request headers như Accept-Language; thiếu Vary có thể trả sai locale/encoding.

**Câu 25.** Vì sao browser cache khó purge như Redis?

*Đáp án gợi ý:* Server không luôn có control plane để xóa object trên mọi client; phải dùng freshness/revalidation và không cache secrets.

**Câu 26.** Những metrics nào cần để quan sát invalidation?

*Đáp án gợi ý:* Events total/result, propagation lag, consumer health/offset, generation mismatch và stale served/rejected.

**Câu 27.** Tại sao không dùng `cache_key` làm Prometheus label?

*Đáp án gợi ý:* Mỗi key tạo label value/series mới, gây cardinality explosion và rò metadata.

**Câu 28.** Vì sao cần phân biệt provider hit rate và logical request hit rate?

*Đáp án gợi ý:* Một request có thể lookup nhiều tầng; mẫu số per-tier khác mẫu số logical requests.

**Câu 29.** Khi Redis lỗi nhưng L1 còn warm, tại sao không thể kết luận hệ thống an toàn?

*Đáp án gợi ý:* Khi L1 expiry/eviction hoặc pod restart, requests sẽ gặp Redis error/source fallback; cần kiểm tra failure/recovery và source headroom.

**Câu 30.** Khi nào nên thêm tầng cache?

*Đáp án gợi ý:* Khi có evidence bottleneck, lợi ích latency/source load rõ, consistency/freshness protocol, observability, capacity/failure budget và tests chứng minh; không chỉ vì muốn tăng hit rate.

## Ghi nhớ

**Thêm tầng cache là thêm một bản sao dữ liệu và một đường có thể trả lời stale.** L1 Caffeine, L2 Redis, CDN/browser và database có scope, lifecycle, TTL, replication và failure semantics khác nhau. Redis cập nhật không tự xóa local Caffeine; DB commit không atomic với Redis delete, Pub/Sub hay CDN purge. Một loader cũ có thể ghi lại revision cũ sau invalidation. Muốn nhiều tầng an toàn, cần **source of truth rõ, version/generation, event delivery có thể phục hồi, consumer idempotent và hard freshness contract theo data class**.

**Đo toàn đường đọc/ghi thay vì một hit rate tổng.** Tách provider hit/miss/error theo từng tier khỏi logical request path và actual source calls; đo invalidation propagation lag, stale served/rejected, API p95/p99, capacity và consumer health. Dùng bounded metric labels, trace spans có kiểm soát và không đưa raw cache keys/user/tenant IDs vào time series. Redis timeout là error, không phải miss; Pub/Sub có thể mất event khi subscriber offline; Spring Cache không tự xây distributed coherence.

Trong **DATA_CACHING**, hãy sửa cache key, freshness, write ordering, invalidation và source protection ở tầng hiện có trước khi thêm L1/CDN. Nếu thêm tầng, rollout theo canary, test stale resurrection, duplicate/out-of-order/missed events, multi-JVM invalidation, authorization và failure recovery. Giữ source bulkhead, bounded warm-up và rollback không flush toàn cache. **Nhiều tầng chỉ đáng giữ khi chúng giảm latency/tải nguồn mà vẫn bảo đảm dữ liệu đúng, freshness có giới hạn và sự cố có thể quan sát, khôi phục được.**
