# Lập ma trận khóa, TTL, vô hiệu hóa và đường dự phòng

## 1. Cache policy là một quyết định nghiệp vụ, không chỉ là một cấu hình thư viện

Trong phần **Thiết kế nghiệp vụ** của module **DATA_CACHING**, một hệ thống dùng Spring Boot, Caffeine và Redis có thể đặt cache cho hàng chục loại dữ liệu. Vấn đề không phải chỉ là chọn `expireAfterWrite(30s)` hay `@Cacheable`, mà là trả lời đồng thời bốn câu hỏi:

1. **Khóa (key):** Hai yêu cầu nào có quyền nhận **chính xác cùng một giá trị**?
2. **TTL/độ mới:** Một bản sao được phép cũ tới đâu so với nguồn dữ liệu nghiệp vụ?
3. **Vô hiệu hóa (invalidation):** Những thay đổi nào khiến giá trị hoặc tập kết quả cũ trở nên sai, và thông tin thay đổi đi tới các tầng cache ra sao?
4. **Đường dự phòng (fallback):** Khi cache miss, nguồn chậm, Redis hỏng, thông báo bị mất hay dữ liệu quá hạn thì phục vụ gì, dừng ở đâu và bảo vệ nguồn thế nào?

Một giá sản phẩm đang hiển thị trên trang danh mục có thể chịu được độ trễ cập nhật ngắn; giá để **chốt đơn** phải được kiểm trong luồng giao dịch phù hợp. Một mô tả sản phẩm có thể dùng stale snapshot giới hạn khi Redis lỗi; quyết định **thu hồi quyền truy cập** thì không được dùng một bản cache cũ như nguồn cho phép truy cập. Cùng một bản ghi PostgreSQL nhưng các **use case** có thể cần các chính sách hoàn toàn khác.

**Ma trận chính sách cache** là bảng ra quyết định có chủ sở hữu, áp dụng theo loại dữ liệu hoặc endpoint, với các cột về nguồn chân lý, key, freshness, invalidation, fallback, consistency, dung lượng và quan sát vận hành. Nó giúp nhóm ứng dụng, database, security và SRE nhìn thấy cùng một hợp đồng thay vì mỗi service tự chọn TTL không nhất quán.

### 1.1. Tình huống xuyên suốt bài học

Một nền tảng bán hàng có 8 pod Spring Boot:

- PostgreSQL lưu catalog, price rules, inventory và quyền; một search index phục vụ tìm kiếm.
- Mỗi pod có Caffeine L1; Redis là cache dùng chung L2.
- Các trang công khai dùng HTTP cache/CDN cho một số response.
- Người dùng tìm kiếm, xem sản phẩm, thêm vào giỏ và chốt đơn.
- Writers có thể cập nhật giá, tồn kho, trạng thái hiển thị, thông tin danh mục và quyền truy cập.

Thiết kế cần giảm p95/p99 latency, Redis/DB QPS và chi phí nguồn mà **không làm sai nghiệp vụ**. Toàn bộ TTL và số liệu trong ví dụ là **giả định để học**, không phải ngưỡng mặc định áp cho sản phẩm thật.

### 1.2. Bốn kết quả phải có của một bản thiết kế

~~~text
Business contract
    |
    +-- Cache-key contract: ai/điều kiện nào dùng chung value?
    +-- Freshness contract: stale tối đa bao lâu, theo mốc nào?
    +-- Invalidation contract: event -> keys/regions/tầng nào?
    +-- Fallback contract: miss/unavailable/stale -> hành động nào?
    |
    v
Policy matrix -> implementation -> fault tests -> telemetry -> review
~~~

Ma trận không chỉ ghi “Redis TTL = 60 giây”. Một dòng đầy đủ phải kiểm chứng được câu: **Sau một thay đổi nghiệp vụ hoặc sự cố cụ thể, hệ thống phục vụ đúng dữ liệu trong giới hạn đã hứa và không làm quá tải nguồn.**

## 2. Từ hợp đồng nghiệp vụ tới chính sách cache: phân loại trước khi viết key

Trước khi điền bảng, liệt kê **từng cách dùng dữ liệu**, không chỉ từng bảng database. Một đối tượng `Product` có thể dùng ở trang danh sách, trang chi tiết, checkout và dashboard nội bộ, mỗi nơi dùng projection, scope và độ mới khác nhau.

| Thuộc tính cần chốt | Câu hỏi hướng dẫn | Ví dụ |
| --- | --- | --- |
| **Use case** | Ai gọi và ra quyết định gì? | Hiển thị giá hoặc chốt giá đơn hàng |
| **Source of truth** | Nguồn nào quyết định đúng/sai? | PostgreSQL price version; stock transaction |
| **Projection** | Trả những field nào? | Public card không chứa internal cost |
| **Sharing scope** | Ai được phép dùng cùng value? | Tenant, locale, currency, price tier |
| **Consistency** | Cần bounded stale hay read-after-write/transactional validation? | Browse vs checkout |
| **Freshness origin** | Tuổi đo từ cache put, source read hay commit? | `sourceReadAt`/`freshUntil` |
| **Write events** | Những thay đổi nào ảnh hưởng value, membership, order? | `PriceChanged`, `ProductHidden` |
| **Failure semantics** | Khi thiếu/không rõ dữ liệu có được dùng stale không? | Mô tả: có giới hạn; quyền: không |
| **Cost** | Khi cache miss, nguồn chịu được bao nhiêu loads? | Batch DB limit, search index QPS |
| **Ownership** | Ai duyệt TTL, key scope, incident recovery? | Catalog owner/Security/SRE |

### 2.1. Không dùng một chính sách cho mọi field của cùng entity

Ví dụ `ProductView` chứa:

~~~json
{
  "productId": "P123",
  "name": "Ổ SSD 1 TB",
  "description": "Thông tin công khai",
  "displayPriceMinor": 1250000,
  "availabilityHint": "IN_STOCK",
  "checkoutEligible": true
}
~~~

- `name`, `description`: có thể chấp nhận bounded stale tùy nghiệp vụ.
- `displayPriceMinor`: có thể cần cập nhật nhanh hơn mô tả.
- `availabilityHint`: là gợi ý UI, **không phải lệnh giữ hàng**.
- `checkoutEligible`: không được dùng một boolean cache cũ làm quyết định cuối cùng nếu phụ thuộc tồn kho, hạn mức, quyền hoặc các quy tắc giao dịch.

Nếu ghép tất cả vào một cache value/TTL, **trường nhạy nhất chi phối độ mới cho toàn bộ representation**. Một lựa chọn khác là tách `ProductDescription`, `DisplayPrice` và hành động `ReserveStock` thành các luồng rõ ràng.

### 2.2. Phân loại các cấp độ consistency

| Cấp độ | Hợp đồng khả thi | Ví dụ |
| --- | --- | --- |
| **Best-effort hint** | Có thể bỏ qua cache hoặc phục vụ hint cũ, không dùng để quyết định giao dịch | “Sản phẩm phổ biến” |
| **Bounded staleness** | Tuổi bản sao không vượt `freshUntil` hoặc thời hạn nguồn đã chấp nhận | Product summary, category label |
| **Session read-your-writes** | User vừa sửa phải thấy phiên bản ít nhất bằng write của mình | Trang profile sau cập nhật |
| **Quyết định có điều kiện** | Phải kiểm version/invariant tại nguồn khi ghi hoặc cho phép | Giá chốt đơn, giữ tồn kho, revoke quyền |
| **Snapshot coherent** | Các phần của response cần cùng một source snapshot/version | Báo cáo tài chính, bảng phân trang nhất quán |

Một TTL 1 giây không biến eventual consistency thành giao dịch nguyên tử. Nếu **không được phép trả stale**, hãy chỉ định cách đọc/khẳng định từ nguồn đáng tin ở đúng điểm quyết định.

### 2.3. Viết rõ cái gì không được cache

Một ma trận có giá trị khi ghi rõ **BYPASS** cho những dữ liệu không đáng/không an toàn để cache. Ví dụ số dư khả dụng tại điểm chuyển tiền hay kiểm tra quyền tức thời có thể cần transaction/source authorization, trong khi trang UI có thể dùng cache làm gợi ý không có thẩm quyền. “Không cache” cũng là một kết quả thiết kế có chủ ý.

## 3. Ma trận tổng hợp mẫu: khóa, TTL, vô hiệu hóa và fallback

Ma trận sau là **bản khởi đầu** để thảo luận với owners. TTL và stale budget không phải khuyến nghị production; mỗi dòng cần thay bằng số liệu và hợp đồng của hệ thống thực.

| Use case / nguồn | Khóa và scope | TTL / độ mới minh họa | Vô hiệu hóa | Khi cache/nguồn lỗi |
| --- | --- | --- | --- | --- |
| **Public product description** / DB | `desc:v3:{tenant}:{locale}:{productId}` | L1 20s, L2 60s; hard `freshUntil` 60s từ source read | `ProductDescriptionChanged`, hide/delete | L1/L2 fresh → trả; Redis lỗi → DB có giới hạn; nếu DB lỗi chỉ stale *khi có policy grace riêng* |
| **Display price** / price source | `displayPrice:v5:{tenant}:{currency}:{priceTier}:{productId}` | L1 2s, L2 5s; hard deadline 5s | `PriceRuleChanged`, `PromotionChanged`, tier version | Source khi quá hạn; không trả giá cũ ngoài budget; checkout không tin UI cache |
| **Category label** / DB | `categoryName:v2:{tenant}:{locale}:{categoryId}` | L1 5m, L2 15m; deadline source 15m | `CategoryRenamed`/`Deleted` | Fresh cache; lỗi nguồn có thể dùng stale grace giới hạn nếu UI cho phép |
| **Search ID page** / search index | Hash của canonical tenant/scope/filter/sort/page/cursor | L1 5s, L2 20s; membership deadline 20s | Thay category, visibility, price filter/sort, index generation | Batch requery bounded; error/partial chỉ khi API cho phép; không coi timeout là kết quả rỗng |
| **Public ProductCard** / DB | `card:v4:{tenant}:{locale}:{currency}:{tier}:{id}` | L1 10s, L2 30s, source deadline 30s | Relevant `ProductChanged`; visibility | Revalidate scope; batch DB fallback; không phục vụ hidden item cũ |
| **Availability hint** / inventory read model | `stockHint:v2:{tenant}:{warehouse}:{sku}` | L1 1s, L2 3s; *chỉ gợi ý* | `StockChanged`/`ReservationChanged` | Trả “không xác định” nếu nguồn lỗi; đặt hàng xác minh tồn kho |
| **Reserve/checkout stock** / transactional DB | **BYPASS authoritative cache** | Không dùng TTL làm quyết định | Giao dịch cập nhật nguồn, event cho hint | Nếu source không xác nhận được, từ chối/đợi retry có idempotency; không tự chấp thuận |
| **Authorization decision** / policy service | Tùy contract; thường **BYPASS** ở điểm bảo vệ nhạy cảm | Không coi TTL ngắn là revoke barrier | `RoleRevoked`, token/policy version nếu cache được phép | Fail closed, không cấp quyền chỉ vì cached allow |
| **Public recommendations** / read model | `rec:v3:{tenant}:{segment}:{locale}:{modelVersion}` | L1 30s, L2 3m; bounded stale theo UX | New model build, product hidden, policy change | Có thể trả danh sách ít hơn hoặc bản trước *đã được lọc an toàn* |
| **Negative product lookup** / DB | `notfound:v2:{tenant}:{visibility}:{productId}` | 2–5s nếu hợp đồng chấp nhận | `ProductCreated`/`VisibilityChanged` | Redis/DB timeout **không** có nghĩa NOT_FOUND; không cache failure |

**Cách đọc:** một ô “L1 20s/L2 60s” chỉ mô tả **TTL của hai provider**, không có nghĩa response luôn đúng trong 60s tính từ DB commit. Mỗi dòng phải chỉ rõ mốc nguồn, hard deadline, đường invalidation và fallback. Riêng các use cases có quyền, tiền hoặc tồn kho, **nguồn giao dịch** chi phối quyết định cuối cùng.

### 3.1. Mở rộng bảng trong tài liệu thiết kế thật

Nếu triển khai, nên có các cột bổ sung: `owner`, `cacheName`, `schemaVersion`, `keyCanonicalization`, `valueProjection`, `nullPolicy`, `capacityBudget`, `expectedQPS`, `sourceTimeout`, `singleFlight`, `fallbackTTL`, `eventLagSLO`, `revisionSource`, `loadTestLink` và `reviewDate`. Đừng nhồi toàn bộ thông tin kỹ thuật vào chuỗi “Key/TTL” không thể test.

### 3.2. Ma trận là một hợp đồng, không phải bảng cấu hình duy nhất

Một bản ghi ma trận tốt có thể ánh xạ tới Java `CachePolicy`, Redis TTL config, Spring `CacheManager`, Caffeine builder, event consumer, runbook và test case. Nhưng không nên biến bảng thành **một tập số giây được apply mù quáng**. Business contract phải được duyệt trước, rồi mới chọn cơ chế provider đáp ứng được.

## 4. Thiết kế cột khóa: cùng key phải có quyền dùng cùng value

Cache key không chỉ là cách tìm entry nhanh. Nó là **đường biên sharing/identity**. Một lỗi thiếu dimension trong key có thể trả dữ liệu của tenant khác, sai giá tiền tệ, sai chính sách giảm giá hoặc cả một phiên bản schema không tương thích.

### 4.1. Xác định identity và representation

Ví dụ public description:

~~~text
desc:v3:t:42:loc:vi:product:P123
~~~

Với một price tier:

~~~text
displayPrice:v5:t:42:cur:VND:tier:retail:product:P123
~~~

Với search result, key phải bao trùm **toàn bộ predicate và order**:

~~~json
{
  "tenant": "42",
  "scope": "public",
  "locale": "vi",
  "currency": "VND",
  "category": "ssd",
  "filters": {
    "brands": ["acme", "northstar"],
    "minPriceMinor": 500000
  },
  "sort": ["priceMinor:asc", "id:asc"],
  "page": 1,
  "size": 20,
  "querySchema": 4
}
~~~

Một key dạng `query:v4:sha256(canonicalDescriptor)` có thể giúp tránh key quá dài. Nhưng **hash không sửa được descriptor thiếu scope**, và mỗi serializer/normalization version phải có quy tắc rõ.

### 4.2. Quy tắc canonicalization

- Sort và deduplicate `brandIds` **chỉ khi đó thực sự là tập hợp**; không sort nếu thứ tự có ý nghĩa.
- Chuẩn hóa default `page=1`, `size=20`, currency/locale, whitespace, case và Unicode theo nghiệp vụ.
- Mọi thành phần chuỗi có delimiter cần encode không gây collision; không nối raw `tenant + ":" + id` nếu dữ liệu đầu vào có thể chứa `:` mà không có escaping.
- Tách key schema version khi fields, sort logic hoặc serialization thay đổi.
- Không dùng Java object's default `toString()`, mutable request objects hoặc tham số không có stable hash/equality làm identity cache lâu dài.
- Hạn chế PII/token trong physical Redis keys và metrics; hash không tự tạo tính bảo mật hoặc ẩn danh.

### 4.3. Một test bắt buộc: hai requests không được dùng chung key

~~~text
Request A:
  tenant=42, currency=VND, tier=retail, product=P123
Request B:
  tenant=42, currency=USD, tier=retail, product=P123
Request C:
  tenant=99, currency=VND, tier=retail, product=P123
Request D:
  tenant=42, currency=VND, tier=partner, product=P123

Expected:
  key(A) != key(B)
  key(A) != key(C)
  key(A) != key(D)
~~~

Nếu các field này ảnh hưởng price representation, dùng chung key là lỗi tính đúng đắn và có thể là sự cố dữ liệu. Ma trận nên ghi **key invariant** và test tương ứng, không chỉ tên prefix.

### 4.4. Key của query và object khác miền phụ thuộc

~~~text
query:v4:{tenant}:{filterHash}:{sortHash}:{page}
productCard:v5:{tenant}:{locale}:{currency}:{tier}:{productId}
~~~

Nếu một `ProductCard` xuất hiện trong hàng trăm queries, entity cache cho phép reuse. Nhưng thay đổi giá có thể thay **thứ tự/membership** của query ID page: cập nhật entity không tự invalidate query. Ma trận cần đánh dấu **invalidation type: value, membership, order, count**.

### 4.5. Namespace version giúp rollout nhưng không tự dọn memory

Khi đổi `v4` sang `v5`, readers mới không dùng entries cũ nếu key có version. Tuy nhiên `v4` vẫn có thể tồn tại đến TTL/eviction, chiếm dung lượng. Đặt TTL/cleanup policy có giới hạn; không dùng version namespace mà quên capacity budget.

## 5. Thiết kế cột TTL: mốc tuổi, hard deadline và stale grace

### 5.1. TTL ở provider khác business freshness

Ba thời điểm:

~~~text
T0 = sourceReadAt        (DB/search trả snapshot)
T1 = Redis L2 SET        (snapshot được lưu shared)
T2 = Caffeine L1 PUT    (sau Redis GET)
~~~

Nếu TTL Redis là 60s tính từ T1 và Caffeine TTL 20s tính từ T2, thì tại T2 gần T1+59s, Caffeine có thể giữ snapshot tới T1+79s. **Nếu business freshness budget chỉ 60s tính từ T0**, L1 đã vượt ngưỡng dù “L1 TTL ngắn hơn L2”.

Thiết kế đúng là mang metadata:

~~~java
record VersionedSnapshot<T>(
    T data,
    long sourceRevision,
    java.time.Instant sourceReadAt,
    java.time.Instant freshUntil
) {}
~~~

Trước khi trả bản cache, service kiểm `now < freshUntil` theo time source/clock policy hợp lý. Nếu dùng provider per-entry expiration, thời gian TTL của entry mới bằng:

\[
TTL_{\text{effective}}
=\min(TTL_{\text{region}},\,freshUntil-now)
\]

Nếu remaining ≤ 0, **không publish/serve như fresh**. TTL provider có thể sớm hơn hard deadline do capacity eviction; điều này chỉ ảnh hưởng hit ratio và source load.

### 5.2. Phân biệt các mô hình TTL

| Chính sách | Ý nghĩa | Rủi ro cần xét |
| --- | --- | --- |
| `expireAfterWrite` (Caffeine) | Hết hạn từ lần entry write/update | Nạp từ L2 có thể “trẻ hóa” bản snapshot cũ |
| `expireAfterAccess` (Caffeine) | Hết hạn nếu key không được truy cập trong khoảng | Hot key có thể tồn tại mãi theo access nếu không có hard freshness |
| Redis key TTL | `EX/PX` hoặc manager TTL | Redis `GET` thông thường không tự reset TTL |
| Per-entry expiry | Duration phụ thuộc value/source deadline | Phụ thuộc provider API/version; clock và overflow cần test |
| Hard `freshUntil` | Business deadline kèm snapshot | Phải kiểm tại điểm serve, không chỉ lúc cache put |
| Stale grace | Có thể dùng snapshot đã quá fresh deadline khi **đủ điều kiện rõ** | Không được áp cho correctness-critical decisions |
| Negative TTL | Giữ kết luận nguồn “không tồn tại” trong khoảng ngắn | Entity mới được tạo sẽ bị che tới TTL nếu thiếu invalidation |

### 5.3. Cách chọn TTL từ hợp đồng và số liệu

Chọn một `freshnessBudget` theo nghiệp vụ, rồi đo:

1. Tần suất thay đổi dữ liệu và loại thay đổi có thể làm sai response.
2. P95/p99 **event propagation lag** từ commit tới các readers.
3. Cache reload/source latency và khả năng nguồn khi nhiều keys expire.
4. Page/user session lifetime, read/write ratio, hot-key skew.
5. Chi phí memory và probability eviction trước TTL.
6. Quyền quyết định: UI hint có thể stale; checkout permission/stock không.

Một TTL không nên được chọn chỉ vì “Redis GET nhanh”; Redis hit rate cao không chứng minh giá hay quyền đúng.

### 5.4. TTL ngẫu nhiên (jitter) chống đồng loạt hết hạn

Nếu hàng trăm nghìn products được nạp lúc deploy với TTL chính xác 60s, chúng có thể expire cùng lúc, gây **cache stampede**. Với dữ liệu cho phép, chọn một TTL ngắn hơn hard budget kèm jitter:

~~~text
region TTL ceiling: 60s
actual TTL per key: 45s + random(0..10s)
max actual 55s <= hard deadline budget 60s
~~~

Jitter không cho phép cộng thêm tùy ý vượt `freshUntil`; phải **cap vào remaining source freshness**. Đặc biệt không dùng random TTL để làm mềm quy tắc revoke quyền hoặc điều kiện giao dịch.

### 5.5. TTL còn phải nói rõ khi nào bằng 0

Redis expiration bằng 0 hoặc negative duration có semantics khác nhau tùy command/driver. Caffeine expiry negative/zero duration cũng cần hiểu theo API. Định nghĩa rõ trong ma trận: **remaining ≤ 0 → không cache/không phục vụ fresh**, thay vì gửi một “TTL 0” không chắc provider hiểu như mong muốn.

## 6. Thiết kế cột vô hiệu hóa: từ nghiệp vụ tới mọi key phụ thuộc

Đổi dữ liệu nguồn không tự làm cache biết nó sai. **Invalidation** phải nêu rõ **sự kiện nào**, **đối tượng phụ thuộc nào**, **nơi nhận**, **khi nào** và **nếu bỏ lỡ thì khôi phục ra sao**.

### 6.1. Ma trận change event → cache regions

| Domain event sau commit | Entity/value cache | Query/page/derived cache | Rủi ro nếu thiếu |
| --- | --- | --- | --- |
| `ProductDescriptionChanged` | `desc(product,locale)` | Public full-page cards nếu chứa description | Page vẫn chứa văn bản cũ |
| `PriceChanged` | `displayPrice(product,currency,tier)` | Price-filter/sort pages; promotion results | Giá mới nhưng vị trí/eligibility cũ |
| `CategoryChanged` | `categoryName`, `productCard` | Old/new category queries | Product bị hiển thị sai danh mục |
| `ProductCreated` | Negative `notFound(product)` | Queries mà product mới có thể tham gia | Cached empty/top page không thấy product |
| `ProductHidden` / `Deleted` | Product/entity + hint caches | Search/category/recommendation results | Hiển thị item không còn được phép thấy |
| `StockChanged` | Availability hints | Các public list dựa trên availability filter | UI hint sai; checkout vẫn phải validate |
| `RoleRevoked` | Cached authorization state nếu được phép | Query/projections bị scope thay đổi | Có nguy cơ cấp quyền sai |
| `PromotionChanged` | Price tier/discount calculations | Product pricing card, sorting/filtering | Giá hiển thị mâu thuẫn |
| `RecommendationModelPublished` | Model/segment cache | Recommendation lists theo model version | Thuật toán mới không được sử dụng |

### 6.2. Chỉ track IDs đang có trong query không đủ

Một trang top-20 sản phẩm theo giá lưu `[P101..P120]`. Product `P999` không nằm trong page, nhưng writer giảm giá `P999` xuống thấp nhất. **Trang top-20 đã thay đổi**, dù dependency index “IDs hiện diện trong page” không chứa `P999`.

Vì vậy query invalidation có thể cần bucket/tag theo tenant/category, version theo search index generation, requery có điều kiện hoặc TTL ngắn. Chỉ `evict(productId)` không chứng minh membership/order của một page vẫn đúng.

### 6.3. Điểm phát sự kiện phải dựa trên commit

~~~mermaid
sequenceDiagram
    participant W as Writer
    participant D as Database
    participant O as Outbox relay
    participant I as Cache invalidator
    participant R as Redis L2
    participant L as Caffeine L1 pods
    W->>D: UPDATE product + INSERT outbox event
    D-->>W: COMMIT cả hai
    O->>D: Đọc committed event
    D-->>O: PriceChanged(P123, revision=22)
    O->>I: Publish event (retry/idempotent)
    I->>R: DEL affected cache keys/regions
    I-->>L: Fanout invalidate/value generation
    Note over I,L: Chấp nhận độ trễ có giới hạn, có reconciliation
~~~

Một `@TransactionalEventListener(AFTER_COMMIT)` trong process có thể hữu ích nhưng **không bền nếu process chết sau DB commit trước khi publish**. Transactional outbox/CDC giải quyết cửa sổ mất event ở mức tốt hơn khi outbox row ghi cùng DB transaction; consumer vẫn phải xử lý duplicate, reorder, lag và Redis outages.

### 6.4. Sự kiện tới muộn, mất hoặc trùng

~~~text
T0: Source commit product revision 22.
T1: Source commit product revision 23.
T2: Consumer nhận rev23 trước rev22.
T3: Consumer rev22 xử lý muộn.
~~~

Nếu consumer **rebuild và put** response theo event rev22, cache có thể lùi. Cần revision watermark/source reread guard, idempotent operations và test reorder. Nếu chỉ `DEL` vô điều kiện, duplicate thường tạo thêm misses; không phải tự đảm bảo hoàn toàn an toàn khi source đang căng.

### 6.5. Redis L2 bị evict không tự xóa mọi Caffeine L1

Mỗi pod giữ Caffeine riêng. Redis L2 `DEL` hoặc hết TTL **không tự lan** tới local keys. Có thể:

- Fanout domain events tới mọi pods và chấp nhận bounded delay.
- Redis client-side tracking nếu driver/topology/reconnect semantics được triển khai đúng.
- Dùng L1 TTL ngắn kết hợp absolute `freshUntil`.
- Đọc trusted generation/revision khi cần chặt hơn.

Pub/Sub không replay khi pod offline; một Redis Streams consumer group chung thường **chia công việc**, không tự gửi cùng một invalidation tới tất cả pods. Ma trận cần ghi rõ **missed-event recovery**.

### 6.6. Xóa trước commit có thể nạp lại bản cũ

~~~text
Writer: UPDATE P123 v23 (chưa COMMIT)
Writer: Cache DEL P123
Reader: MISS, SELECT thấy committed v22, PUT v22
Writer: COMMIT v23
~~~

Vì vậy phải phân tích **thời điểm xóa so với commit** và race loaders. Xóa sau commit tốt hơn nhưng vẫn có propagation lag; với dữ liệu quan trọng, chỉ dựa vào ordering không đủ, cần version/fencing hoặc kiểm source tại điểm quyết định.

### 6.7. Read–invalidate–put vẫn có thể hồi sinh dữ liệu cũ

~~~mermaid
sequenceDiagram
    participant A as Reader loader
    participant D as Database
    participant W as Writer
    participant C as Cache
    A->>D: SELECT P123
    D-->>A: v22
    Note over A: Dừng trước cache.put
    W->>D: COMMIT P123 v23
    W->>C: Invalidate P123
    A->>C: Put v22 muộn
    Note over C: v22 xuất hiện lại sau invalidation
~~~

Một cách phòng vệ là **revision floor/epoch token**: loader chụp generation trước read và chỉ publish nếu generation chưa đổi. Check và put phải nguyên tử tương đối với handler của invalidation; chỉ `if (version == oldVersion) cache.put` mà không đồng bộ sẽ vẫn có race. Guard ở JVM không sửa được event **chưa đến** hoặc **bị mất**.

### 6.8. Định nghĩa quyền sở hữu invalidation

Ma trận nên có field `eventOwner` và `cacheOwner`. Team catalog chịu trách nhiệm phát `ProductChanged`; team pricing hiểu price-rule dependencies; team search biết predicate/index generation; team platform vận hành Redis/CDN. Không giao “xóa cache” cho một service không biết tất cả key variants, vì đó là nguồn lỗi stale khó tìm.

## 7. Thiết kế cột đường dự phòng: thiếu cache khác với nguồn không đáng tin

Fallback không phải `try Redis; catch Exception -> query DB` cho mọi trường hợp. Với Redis outage, hàng nghìn requests cùng đi xuống DB có thể **biến lỗi cache thành lỗi nguồn**. Với dữ liệu cần chặt, trả stale có thể sai nghiệp vụ nghiêm trọng.

### 7.1. Phân biệt trạng thái trước khi quyết định

~~~text
CACHE_HIT_FRESH       Bản cache hợp scope/schema, chưa quá freshUntil.
CACHE_HIT_STALE       Có bản cũ, nhưng business deadline đã qua.
CACHE_MISS            Không có entry hợp lệ ở tầng được hỏi.
CACHE_UNAVAILABLE     Redis timeout/network/codec/connection lỗi.
SOURCE_NOT_FOUND      Source đã xác nhận entity không tồn tại trong scope.
SOURCE_UNAVAILABLE    Source không đủ điều kiện trả lời đáng tin.
SOURCE_CONFLICT       Write/conditional update bị conflict, cần xử lý riêng.
INVALIDATION_UNTRUSTED Pod mất tín hiệu fanout/reconnect, L1 không đáng tin.
~~~

Một lỗi kết nối Redis **không phải** cache miss hợp lệ; database timeout **không phải** `NotFound`. Nếu handler gộp các trạng thái, có thể cache kết luận “không có hàng” do timeout hoặc trả giá stale bất chấp policy.

### 7.2. Ma trận failure mode → hành động

| Điều kiện | Dữ liệu bounded-stale public | Giá chốt đơn / stock / authorization |
| --- | --- | --- |
| L1 fresh hit, scope hợp lệ | Trả ngay | Chỉ làm hint, vẫn kiểm nguồn tại điểm quyết định |
| L1 miss, L2 fresh hit | Trả, có thể nạp L1 với remaining TTL | Không lấy làm commit authority |
| L2 miss | Single-flight/batch source load, cache nếu đúng | Kiểm nguồn giao dịch |
| Redis timeout, source healthy | Bounded fallback với bulkhead/deadline | Bypass cache, dùng nguồn theo giao thức, có deadline |
| Source timeout, cache fresh | Trả trong freshness contract | Không được tự xác nhận giao dịch |
| Source timeout, cache stale | Chỉ stale grace nếu đã được chủ nghiệp vụ phê duyệt | Fail closed/return retryable error; idempotent write |
| Pod mất fanout hoặc reconnect | Clear/revalidate local cache; bounded refill | Không tin local allow/price/stock |
| Redis failover/replica lag | Kiểm source revision khi policy yêu cầu, cap age | DB/source transaction hoặc compare-and-set đáng tin |
| Entity thật sự không tồn tại | Có thể negative cache TTL ngắn nếu phù hợp | Trả 404/deny đúng scope; không gộp với outage |
| Cache/DB cùng unavailable | Error hoặc allowed stale grace theo policy | Không “succeed” bằng stale data |

Ma trận fallback phải ghi **chính xác response behavior** (ví dụ HTTP 503/timeout, “giá đang được cập nhật”, giỏ hàng vẫn hiển thị hint) và giới hạn retry/concurrency, không chỉ “fallback to DB”.

### 7.3. Stale grace khác fresh TTL

~~~text
freshUntil = 10:00:30
staleGraceUntil = 10:01:00

10:00:20  -> fresh, có thể phục vụ.
10:00:40  -> stale, chỉ dùng nếu lỗi upstream phù hợp
             và endpoint cho phép stale grace.
10:01:01  -> không được phục vụ theo hợp đồng này.
~~~

Nếu value đã bị **thu hồi quyền**, **ẩn theo chính sách**, hoặc hiển thị giá gây tác hại không được chấp nhận, stale grace không áp dụng ngay cả khi hệ thống đang lỗi. Grace cũng không phải chứng minh dữ liệu đúng; nó là **quyết định đánh đổi availability lấy bounded staleness** có chủ sở hữu.

### 7.4. Trả lỗi có kiểm soát là một fallback đúng

Với `ReserveStock(sku, qty)`, nếu DB không thể kiểm tra và cập nhật tồn kho, trả một lỗi retryable theo contract có thể đúng hơn trả “Đặt hàng thành công” dựa trên cached hint. Request ghi phải có idempotency key và cơ chế kiểm trạng thái để tránh double reservation khi client retry sau timeout.

### 7.5. Retry budget và source protection

~~~text
Cache miss -> DB query
  timeout=150ms
  max in-flight per domain=40
  single-flight per hot key
  retry=bounded (nếu operation idempotent)
  circuit breaker / backoff / jitter
  source overload -> shed load hoặc safe error
~~~

Con số là giả định để minh họa. Timeout/retry phải chia sẻ **end-to-end request deadline**; ba tầng mỗi tầng retry 3 lần có thể khuếch đại thành nhiều lần tải nguồn. Không áp retry mù quáng cho các write operations có side effects.

## 8. Quy trình dựng ma trận từ use case đến một cache policy có thể kiểm chứng

Ma trận thường thất bại khi được lập từ tên bảng database thay vì **luồng nghiệp vụ**. Một quy trình hữu ích gồm bảy lượt:

### Lượt 1 — Chọn quyết định người dùng thật sự đang làm

Thay vì một dòng “Product cache”, hãy tạo các use cases:

~~~text
U1: Browse catalog (public)
U2: View display price (by tenant/currency/tier)
U3: Checkout price validation
U4: Availability badge
U5: Reserve inventory
U6: Browse search/category results
U7: Evaluate role/permission
~~~

Chủ sản phẩm phân loại mức rủi ro và allowable staleness của **response**. Một business entity có thể xuất hiện ở nhiều dòng nếu cách dùng khác nhau.

### Lượt 2 — Tìm nguồn chân lý và đọc/ghi hiện tại

Với mỗi use case, chỉ rõ:

- PostgreSQL primary, read replica, search index, external API hay derived read model?
- Lệnh ghi nào tạo ra thay đổi có ý nghĩa?
- Có `sourceRevision`, `updatedAt` hoặc version ID tin cậy không?
- Reader cần một snapshot nhất quán giữa nhiều tables/requests không?
- Source có giới hạn concurrency, throughput, timeout và cost ra sao?

Nếu source là read replica lag, một cache value vừa được load có thể **mới theo thời điểm cache nhưng cũ theo DB commit**. TTL cần được suy từ độ mới thật, không chỉ thời điểm `repository.find(...)` trả về.

### Lượt 3 — Viết key contract và security invariant

Viết một hàm từ request/identity → canonical key. Cùng key **chỉ** nếu hai requests được phép dùng chung output giống nhau. Test các cặp tenant, locale, currency, role, price tier, feature flags và query filters khác nhau.

### Lượt 4 — Chốt freshness budget và TTL theo tầng

Xác định stale budget của kết quả nghiệp vụ, rồi mới chọn:

~~~text
source read/version metadata
  -> hard freshUntil
  -> optional staleGraceUntil
  -> L2 Redis max TTL (bounded by remaining freshness)
  -> L1 Caffeine max TTL (bounded by remaining freshness)
  -> HTTP browser/CDN TTL nếu response public
~~~

HTTP `max-age`/`s-maxage` cũng có thể khiến browser/CDN phục vụ response **không đi vào ứng dụng để kiểm source deadline**. Phải đảm bảo HTTP response freshness window không vượt business contract hoặc có cơ chế URL/version/revalidation phù hợp; purge edge không tự xóa fresh browser response.

### Lượt 5 — Liệt kê sự kiện làm value hoặc tập kết quả sai

Từ các lệnh write, vẽ event → entity cache keys → query pages → L1 pods/CDN. Các đối tượng **chưa nằm trong page** có thể làm result thay đổi (ví dụ product mới vào top-20). Với event delivery không bền, phải có TTL/version reconciliation.

### Lượt 6 — Định nghĩa fallback ở từng failure state

Viết tách:

~~~text
cache miss
cache unavailable
fresh cache but source unavailable
stale cache with/without approved grace
source not-found
source timeout
invalidation stream untrusted
schema/key version mismatch
~~~

Cho từng trạng thái, nêu hành động, deadline, retry limits, response behavior và **kiểu dữ liệu được phép trả**. Không chỉ ghi “DB fallback”.

### Lượt 7 — Ước lượng cost, viết test, duyệt owner

Một policy chưa có test cho **bị cache nhầm tenant**, **hết hạn giữa L2→L1**, **DB rollback**, **invalidation bỏ lỡ** và **Redis outage** thì chưa sẵn sàng rollout. Owners ký xác nhận acceptable stale, source overload budget và các trường hợp fail closed.

## 9. Tách ba loại ma trận để tránh nhồi một bảng khó hiểu

Với hệ lớn, nên giữ một **bảng policy tổng hợp** và hai bảng phụ:

### 9.1. Ma trận canonical cache key

| Cache name | Key identity | Canonicalize | Projection/scope | Version |
| --- | --- | --- | --- | --- |
| `productDescription` | tenant, locale, productId | Encode từng segment, normalize locale | Public description | v3 |
| `displayPrice` | tenant, currency, priceTier, productId | Currency uppercase; tier ID chuẩn | Display price, không checkout authorization | v5 |
| `queryIdPages` | tenant, scope, filters, sort, page/cursor | Sort set filters, fill defaults, hash canonical descriptor | Ordered IDs + count, cùng visibility | v4 |
| `availabilityHint` | tenant, warehouse, sku | Canonical SKU và warehouse | UI hint | v2 |
| `negativeProductLookup` | tenant, visibility, productId | Same domain key encoder | `NotFound` đã được source xác nhận | v2 |

### 9.2. Ma trận event dependencies

| Thay đổi | Key trực tiếp | Derived keys/query regions | Delivery requirement |
| --- | --- | --- | --- |
| Product name | Description/card by ID | Full-page cards/search nếu sort/filter name | Outbox + bounded lag |
| Price change | Price/card by tier/currency | Price-filter/top-price pages | Outbox + revision floor |
| Product hidden | Product representation/negative | Category/search/recommendations | Fast propagation, fail-closed at sensitive endpoints |
| New product | Invalidate negative cache | Query buckets kể cả page không chứa ID trước đó | Query generation/region invalidation |
| Revoke role | Auth state | All affected scope-dependent projections | Authorization validation không chỉ dựa vào event |

### 9.3. Ma trận fallback & operations

| Lỗi | Phát hiện | Quyết định | Guard | Metric |
| --- | --- | --- | --- | --- |
| Redis timeout | Client exception/timeout | Bounded source load; không coi MISS | Bulkhead/deadline | `cache_unavailable_total` |
| DB timeout, UI hint stale | Source timeout | Optional stale grace | Max age + endpoint allowlist | `stale_grace_served_total` |
| DB timeout, checkout | Transaction/source unavailable | Fail closed/retry later | Idempotency/transaction | `checkout_source_error_total` |
| Lost event listener | Connection/liveness state | Mark L1 untrusted, clear/revalidate | Generation token | `l1_untrusted_seconds` |
| Cache key schema mismatch | Decoder/version check | Evict/reload safe | No false NotFound, retry budget | `cache_decode_error_total` |
| Mass cache eviction | Redis/Caffeine metrics | Rate-limit refill | Per-key single-flight | `db_load_after_eviction` |

### 9.4. Có thể dùng một bảng quản trị nhưng đừng đánh mất semantics

Một spreadsheet hoặc policy registry có thể chứa tất cả cột; nhưng từng ô phải có dạng **kiểm chứng được**. Ví dụ:

~~~text
Policy ID: CATALOG_DISPLAY_PRICE_V5
Owner: Pricing
Key: tenant + currency + priceTier + productId + schema V5
Fresh: sourceReadAt + 5s
L1: <= 2s; L2: <= 5s; both capped by freshUntil
Invalidate: PriceChanged, PromotionChanged, TierPolicyChanged
Fallback: source with 100ms deadline and bulkhead;
          if unavailable -> error/unknown price; no stale at checkout
Correctness test: tier isolation + version monotonic + outage
~~~

Policy ID/owner giúp trace một quyết định từ yêu cầu đến mã và dashboard. Đặc biệt cần phân biệt **display price** với **checkout price**, ngay cả khi cùng số tiền trong một vài requests.

## 10. Tầng lưu trữ và đường đọc: một ma trận dùng cho nhiều nơi

~~~mermaid
flowchart TD
    U["API request theo use case"] --> C{"Caffeine L1 fresh và trusted?"}
    C -->|Có| A["Trả projection hợp scope"]
    C -->|Không| R{"Redis L2 có snapshot fresh?"}
    R -->|Có| P["Kiểm source deadline/revision, nạp L1"]
    P --> A
    R -->|MISS| S["Single-flight + source loader có hạn"]
    R -->|UNAVAILABLE| F["Fallback decision theo matrix"]
    S --> D{"Source response tin cậy?"}
    D -->|Có| V["Validate scope/schema/deadline"]
    V --> W["Publish L2/L1 có guard"]
    W --> A
    D -->|Không| F
    F --> G["Allowed stale grace / safe error / bypass"]
~~~

Sơ đồ là luồng khái niệm; Spring `@Cacheable` với hai `CacheManagers` không tự tạo multi-level coordinator hoặc version guard. Mỗi nhánh cần được hiện thực theo provider/driver cụ thể và test ở runtime.

### 10.1. Caffeine L1

- Phù hợp hot object reads trong một JVM, tránh network RTT.
- `maximumSize`/`maximumWeight` và `expireAfterWrite`/`expireAfterAccess` là chính sách **Caffeine**.
- L1 của pod A không biết L1 pod B đã invalidate nếu không có giao thức fanout.
- JVM heap, GC, object mutability và per-key single-flight có thể ảnh hưởng p99.

### 10.2. Redis L2

- Shared cache giữa các pods, TTL key từ `EX/PX` hoặc Spring Data Redis `RedisCacheConfiguration`.
- Redis `maxmemory-policy` có thể evict key trước TTL; `noeviction` có thể làm writes lỗi nếu memory budget bị chạm.
- Replication/failover không tự đảm bảo cache value monotonic theo DB revision.
- `GET`/`MGET` round trips, serialization, key prefix/schema, connection pool và cluster hash slots phải được kiểm.

### 10.3. HTTP/CDN (nếu public response)

- Browser `max-age` và shared `s-maxage` là một tầng khác, không tự theo Caffeine/Redis TTL.
- CDN purge không thu hồi fresh HTTP copy đã nằm trong browser.
- `private/no-store` phải bảo vệ personalized data; không dùng `public` cho một response phụ thuộc user/session.
- ETag/304 revalidation tiết kiệm bytes nhưng không chứng minh underlying DB snapshot mới nếu origin cache stale.

### 10.4. Source layer

Source có thể là PostgreSQL primary, read replica, search index hoặc external API. Cache miss path phải **trả đúng semantic result**: found, not found, unavailable, permission denied, conflict. Source consistency/replica lag có thể làm “cache vừa load” vẫn stale. Ma trận nên có cột `sourceReadPolicy`: primary/replica/snapshot, revision floor và deadline.

### 10.5. Multi-tier TTL không được gia hạn nguồn

Ví dụ:

~~~text
10:00:00  Source read v20, freshUntil 10:00:30.
10:00:25  Redis L2 GET v20; còn 5 giây.
10:00:26  Caffeine L1 put v20 với expireAfterWrite=20 giây.
10:00:45  L1 TTL chưa hết, nhưng sourceFreshUntil đã quá.
~~~

Điểm đọc phải kiểm `freshUntil` hoặc provider phải dùng per-entry expiry còn ≤ 4 giây. Đây là yêu cầu của **ma trận freshness**, không thể sửa chỉ bằng đặt `L1 TTL < L2 TTL`.

## 11. Đưa ma trận thành một mô hình policy Java có thể kiểm tra

Thay vì hardcode TTL ở mỗi service method, có thể khai báo **typed policy registry** để review và test:

~~~java
import java.time.Duration;
import java.util.Set;

enum CacheRegion {
    PRODUCT_DESCRIPTION,
    DISPLAY_PRICE,
    CATEGORY_LABEL,
    QUERY_ID_PAGE,
    AVAILABILITY_HINT
}

enum FailurePolicy {
    BOUNDED_SOURCE_LOAD,
    ALLOW_APPROVED_STALE_GRACE,
    FAIL_CLOSED
}

record DomainCachePolicy(
    CacheRegion region,
    String owner,
    Duration l1MaxTtl,
    Duration l2MaxTtl,
    Duration freshnessBudget,
    Duration staleGrace,
    int maxLocalEntries,
    Set<String> invalidationEvents,
    FailurePolicy failurePolicy
) {
    DomainCachePolicy {
        if (l1MaxTtl.isNegative() || l2MaxTtl.isNegative()
                || freshnessBudget.isNegative()
                || staleGrace.isNegative()) {
            throw new IllegalArgumentException("Negative duration");
        }
        if (maxLocalEntries < 0) {
            throw new IllegalArgumentException("Negative capacity");
        }
    }
}
~~~

Các types là **mẫu thiết kế ứng dụng**, không phải API có sẵn của Spring Cache. Một `DomainCachePolicy` chưa đủ để mô tả tất cả security/source semantics; ở hệ thật có thể cần `keyStrategy`, `valueSchema`, `sourceConsistency`, retry budget, `allowNegative`, `httpCachePolicy` và `policyVersion`.

### 11.1. Tạo registry ví dụ, tránh nhầm các use cases

~~~java
import java.util.Map;

Map<CacheRegion, DomainCachePolicy> policies = Map.of(
    CacheRegion.PRODUCT_DESCRIPTION,
    new DomainCachePolicy(
        CacheRegion.PRODUCT_DESCRIPTION, "Catalog",
        Duration.ofSeconds(20), Duration.ofSeconds(60),
        Duration.ofSeconds(60), Duration.ofSeconds(15),
        20_000, Set.of("ProductDescriptionChanged", "ProductHidden"),
        FailurePolicy.ALLOW_APPROVED_STALE_GRACE
    ),
    CacheRegion.DISPLAY_PRICE,
    new DomainCachePolicy(
        CacheRegion.DISPLAY_PRICE, "Pricing",
        Duration.ofSeconds(2), Duration.ofSeconds(5),
        Duration.ofSeconds(5), Duration.ZERO,
        30_000, Set.of("PriceChanged", "PromotionChanged"),
        FailurePolicy.BOUNDED_SOURCE_LOAD
    )
);
~~~

Đây là các **illustrative configurations**; một policy cho checkout không được suy ra từ `DISPLAY_PRICE`. Policy registry nên được test rằng mọi region được deploy có owner, key contract, metrics labels, failure rule và event mappings đầy đủ.

### 11.2. Không biến policy registry thành một enum TTL thuần túy

Nếu registry chỉ có `Duration ttl`, mỗi đội vẫn sẽ tự xử lý lỗi và invalidation khác nhau. Các trường quan trọng là:

~~~text
policyId, owner, sourceOfTruth, useCase,
key schema & canonicalization, value projection & scope,
source freshness and staleness contract,
L1/L2/cache-manager configuration,
invalidation event and fanout/replay,
source fallback & timeout & retry budget,
metrics and fault-test requirements.
~~~

Registry có thể là Java code, YAML riêng trong dự án, tài liệu ADR hoặc hệ thống cấu hình nội bộ; bản chất là **một hợp đồng có thể xác minh**.

## 12. Ví dụ key builder Java: scope rõ và tránh collision

Các kiểu dữ liệu sử dụng trong ví dụ:

~~~java
record PriceKey(
    String tenantId,
    String currency,
    String priceTier,
    String productId
) {}

final class PriceCacheKeys {
    static String physicalKey(PriceKey input) {
        return "displayPrice:v5:"
            + segment("tenant", input.tenantId())
            + segment("currency",
                      input.currency().toUpperCase(java.util.Locale.ROOT))
            + segment("tier", input.priceTier())
            + segment("product", input.productId());
    }

    private static String segment(String label, String raw) {
        if (raw == null || raw.isBlank()) {
            throw new IllegalArgumentException("Missing " + label);
        }
        // Length-prefixed segments: unambiguous within one codec.
        return label + ":" + raw.length() + ":" + raw + "|";
    }
}
~~~

Length-prefix làm các segments không mơ hồ **trong phạm vi cùng normalization/encoding**; `String.length()` đếm UTF-16 code units, không phải Redis byte length. Nếu nhiều languages/client implementations cùng tạo key, phải chuẩn hóa **byte encoding (thường UTF-8)** và length-prefix theo bytes hoặc dùng canonical binary serialization/hash. Điều quan trọng là **một hợp đồng liên ngôn ngữ**, không phải đúng một kiểu nối chuỗi.

### 12.1. Những test key tối thiểu

~~~text
tenant "a:b" / ID "c" != tenant "a" / ID "b:c"
currency VND != USD khi giá khác
tier retail != partner khi giá khác
tenant 42 != 99
price key schema v5 != v4
same normalized input -> same key across pods/releases
~~~

Không dùng key fingerprint để che lỗi authorization. Nếu representation chứa dữ liệu theo user, cần chỉ rõ việc cache theo user có an toàn hay không; đôi khi **không cache dùng chung** là lựa chọn tốt hơn.

## 13. Java reader skeleton: phân biệt FRESH, MISS, UNAVAILABLE và STALE

Một lợi ích lớn của ma trận là bắt ứng dụng **không đánh đồng lỗi Redis với kết quả không tồn tại**. Ví dụ dưới đây tách phần phân loại trạng thái khỏi Redis driver và Caffeine internals.

### 13.1. Snapshot và cache lookup result

~~~java
import java.time.Clock;
import java.time.Instant;

record CacheEnvelope<T>(
    T value,
    String scopeFingerprint,
    long sourceRevision,
    Instant sourceReadAt,
    Instant freshUntil,
    Instant staleGraceUntil
) {
    boolean isFresh(Instant now) {
        return now.isBefore(freshUntil);
    }

    boolean withinGrace(Instant now) {
        return now.isBefore(staleGraceUntil);
    }
}

sealed interface CacheLookup<T> {
    record Hit<T>(CacheEnvelope<T> snapshot) implements CacheLookup<T> {}
    record Miss<T>() implements CacheLookup<T> {}
    record Unavailable<T>(Throwable reason) implements CacheLookup<T> {}
}

interface DomainCachePort<T> {
    CacheLookup<T> read(String canonicalKey);
    void put(String canonicalKey, CacheEnvelope<T> value);
    void invalidate(String canonicalKey);
}

interface SourcePort<T> {
    // Trả bản có source revision/timestamp đáng tin khi thành công.
    CacheEnvelope<T> load(String canonicalKey);
}
~~~

Các interfaces là **hợp đồng ứng dụng**, không phải API có sẵn của Spring. `Miss` chỉ có nghĩa cache không có value; `Unavailable` có nghĩa **không thể tin vào kết quả kiểm cache**. `SourcePort` triển khai thực tế phải phân biệt nguồn xác nhận not-found với nguồn timeout/error, chứ không tùy tiện trả `null` cho mọi tình huống.

### 13.2. Pseudocode cho luồng đọc có chính sách rõ

~~~text
read(useCase, key, requestDeadline):
    policy = policyRegistry.require(useCase)
    validate key scope and request authorization
    snapshot = L1.getIfPresent(key)

    if L1 is trusted AND snapshot fresh AND scope matches:
        return snapshot.value

    try L2 GET(key), within cache timeout:
        if L2 snapshot fresh + matching scope/schema:
            publish L1 with remaining source TTL (guarded)
            return snapshot.value
        if L2 missing:
            continue to source
        if L2 unavailable:
            apply policy-defined fallback path

    singleFlight(key) with deadline and source bulkhead:
        sourceResult = source.load(key)
        if authoritative not-found:
            optionally cache negative value only if policy allows
        if source unavailable:
            serve approved stale grace ONLY if retained copy
            is still within grace and request allows stale;
            otherwise safe error
        validate snapshot scope/schema/revision/freshUntil
        conditionalPublish to L2 and L1 (no stale fill)
        return snapshot.value

    if cache/schema/source state uncertain:
        do not silently convert to empty/not-found/success
~~~

**Nguồn stale grace phải còn tồn tại.** Nếu provider đã xóa entry đúng lúc `freshUntil`, không còn body để phục vụ trong grace; có thể thiết kế retained stale store riêng hoặc provider retention tới `staleGraceUntil` nhưng **luôn kiểm `freshUntil` trước khi trả như fresh**. Không có “grace tự động” chỉ vì ghi một cột trong policy.

### 13.3. Java orchestration minh họa với một cache port

~~~java
import java.time.Clock;
import java.time.Instant;
import java.util.Objects;

final class PolicyAwareReader<T> {
    private final DomainCachePort<T> cache;
    private final SourcePort<T> source;
    private final Clock clock;

    PolicyAwareReader(
        DomainCachePort<T> cache,
        SourcePort<T> source,
        Clock clock
    ) {
        this.cache = Objects.requireNonNull(cache);
        this.source = Objects.requireNonNull(source);
        this.clock = Objects.requireNonNull(clock);
    }

    T readFresh(String key, String expectedScope) {
        Instant now = clock.instant();
        CacheLookup<T> result = cache.read(key);

        if (result instanceof CacheLookup.Hit<T> hit) {
            CacheEnvelope<T> item = hit.snapshot();
            if (!expectedScope.equals(item.scopeFingerprint())) {
                throw new SecurityException("Invalid cache scope");
            }
            if (item.isFresh(now)) {
                return item.value();
            }
        }

        if (result instanceof CacheLookup.Unavailable<T> unavailable) {
            // Do not misclassify Redis error as a cache miss.
            throw new CacheProviderUnavailableException(
                unavailable.reason()
            );
        }

        // Đây là đường load tối giản. Production phải bảo vệ
        // bằng single-flight, bulkhead, request timeout và retry budget.
        CacheEnvelope<T> loaded = source.load(key);
        if (!expectedScope.equals(loaded.scopeFingerprint())) {
            throw new SecurityException("Invalid source scope");
        }
        if (!loaded.isFresh(clock.instant())) {
            throw new ExpiredSourceSnapshotException();
        }

        // Production: put-if-version-current và giới hạn TTL theo
        // remaining freshUntil, để tránh stale-fill khi event tới xen kẽ.
        cache.put(key, loaded);
        return loaded.value();
    }
}
~~~

`CacheProviderUnavailableException` và `ExpiredSourceSnapshotException` là **domain exceptions tự định nghĩa**. Ví dụ là skeleton cho đường **fresh-only** và chủ động **không nuốt exception**, không có fallback grace hay multi-tier coordination hoàn chỉnh. Không copy nguyên code vào production rồi coi nó đã có atomic put/version guard; chính nhận xét `put-if-version-current` là **phần cần triển khai và test thêm**.

### 13.4. Vì sao không tự thêm `catch (Exception) { return stale; }`?

Một exception có thể là:

- Redis timeout, codec lỗi hoặc TLS/auth failure.
- Key scope mismatch/serialization version mismatch.
- Source trả permission denied hoặc data integrity error.
- Business rule conflict khi người dùng chốt đơn.

Chỉ **một tập lỗi đã được policy phê duyệt** mới có thể kích hoạt stale grace, và chỉ với use case cho phép. Catch-all sẽ vô tình che lỗi bảo mật hoặc lỗi dữ liệu. Hãy dùng typed failures và deadline, log/metric có phân loại, không để retry vô tận.

### 13.5. Atomic publish cần nằm cùng domain version contract

Một event đã invalidate key lúc loader đang chạy có thể bị ghi đè bởi `cache.put` muộn. Để tránh:

~~~text
On loader start:
    capture generation G for key K.

On invalidation(K):
    atomically increment generation(K), evict K.

On load complete:
    atomically check generation(K)==G
    and sourceRevision >= known floor(K)
    before publishing snapshot.
~~~

Nếu Redis L2 là shared writer, kiểm/put có thể cần transaction hoặc Lua/script với **đúng keys và hash slots**, và version floor tồn tại ngoài data entry đã bị DEL. Trong JVM, per-key gate/epoch phải xử lý lifecycle để không leak metadata hoặc mắc ABA. Việc chặn stale-fill **sau invalidation đã quan sát** vẫn không tạo strict read-after-write nếu event có thể bị chậm/mất.

## 14. Cấu hình Spring Cache, Caffeine và Redis theo đúng cột ma trận

Spring `@Cacheable` diễn đạt **khi nào cache được hỏi**, nhưng TTL, eviction và serialization là **khả năng của provider**. Cùng một annotation không đồng nghĩa Caffeine, Redis và ConcurrentMapCache có chung semantics.

### 14.1. Ví dụ hai Caffeine regions với TTL khác nhau

~~~java
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;
import java.util.List;
import org.springframework.cache.Cache;
import org.springframework.cache.caffeine.CaffeineCache;
import org.springframework.cache.support.SimpleCacheManager;
import org.springframework.cache.annotation.EnableCaching;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
@EnableCaching
class LocalCachePolicyConfiguration {
    @Bean("localCacheManager")
    SimpleCacheManager localCacheManager() {
        Cache descriptions = new CaffeineCache(
            "productDescription",
            Caffeine.newBuilder()
                .maximumSize(20_000)
                .expireAfterWrite(Duration.ofSeconds(20))
                .recordStats()
                .build()
        );

        Cache prices = new CaffeineCache(
            "displayPrice",
            Caffeine.newBuilder()
                .maximumSize(30_000)
                .expireAfterWrite(Duration.ofSeconds(2))
                .recordStats()
                .build()
        );

        SimpleCacheManager manager = new SimpleCacheManager();
        manager.setCaches(List.of(descriptions, prices));
        return manager;
    }
}
~~~

Đây là **L1 local**: mỗi pod có các caches riêng. TTL chỉ do Caffeine xử lý; `@CacheEvict` trên pod A không tự xóa pod B. `maximumSize` áp trên từng cache instance; nó không phải dung lượng chung toàn service.

### 14.2. Redis TTL per region bằng RedisCacheManager

~~~java
import java.time.Duration;
import java.util.Map;
import org.springframework.context.annotation.Bean;
import org.springframework.data.redis.cache.RedisCacheConfiguration;
import org.springframework.data.redis.cache.RedisCacheManager;
import org.springframework.data.redis.connection.RedisConnectionFactory;

@Bean("sharedRedisCacheManager")
RedisCacheManager sharedRedisCacheManager(RedisConnectionFactory factory) {
    RedisCacheConfiguration defaults =
        RedisCacheConfiguration.defaultCacheConfig()
            .entryTtl(Duration.ofSeconds(30))
            .disableCachingNullValues();

    return RedisCacheManager.builder(factory)
        .cacheDefaults(defaults)
        .withInitialCacheConfigurations(Map.of(
            "productDescription",
            defaults.entryTtl(Duration.ofSeconds(60)),
            "displayPrice",
            defaults.entryTtl(Duration.ofSeconds(5))
        ))
        .build();
}
~~~

Đoạn code minh họa APIs phổ biến; cần đối chiếu **Spring Data Redis version, serializers, key prefix, null caching và Redis Cluster topology** ở project thật. Redis `maxmemory-policy` nằm ở server config, không nằm trong `entryTtl`. Một `StringRedisTemplate#set` trực tiếp không tự thừa hưởng TTL đã cấu hình cho `RedisCacheManager`.

### 14.3. Có hai managers không có nghĩa đã có L1→L2

~~~java
@Cacheable(
    cacheManager = "localCacheManager",
    cacheNames = "productDescription",
    key = "@domainCacheKeys.description(#tenant, #locale, #id)"
)
public ProductDescription description(
    String tenant, String locale, String id
) {
    return repository.loadDescription(tenant, locale, id);
}
~~~

Ví dụ `@domainCacheKeys` là bean của ứng dụng. Annotation chọn **localCacheManager**, **không tự gọi sharedRedisCacheManager khi local miss**, không tự lan invalidation giữa các pods, không kiểm `sourceRevision` nếu không được tích hợp. Nếu muốn L1 + L2, cần `Cache` adapter/coordinator có **hợp đồng rõ** hoặc code orchestration explicit. Nhiều CacheManagers thậm chí còn có nguy cơ annotation chọn nhầm manager và dùng sai TTL.

### 14.4. `@CacheEvict` là application invalidation

~~~java
@CacheEvict(
    cacheManager = "localCacheManager",
    cacheNames = "productDescription",
    key = "@domainCacheKeys.description(#tenant, #locale, #id)"
)
public void invalidateDescription(
    String tenant, String locale, String id
) {
    // Spring proxy sẽ xử lý eviction theo policy mặc định.
}
~~~

`@CacheEvict` là lệnh **vô hiệu hóa chủ động**, khác với Caffeine `maximumSize` hoặc Redis maxmemory eviction. Nó không tự chạy khi database đổi ở một service khác; phải gọi đúng proxy/event handler. `beforeInvocation=false` mặc định nghĩa eviction sau method thành công theo interceptor semantics, **không tự chứng minh sau database COMMIT**.

### 14.5. TTL per-entry và cacheable nulls

Nếu business `freshUntil` khác nhau cho từng value, fixed TTL tại region không đủ: cần **provider variable expiry** hoặc kiểm deadline trong service trước trả response. Spring `@Cacheable` chuẩn không có một thuộc tính TTL thống nhất cho mọi provider. Null caching cũng khác giữa các managers; phân biệt `NotFound` từ source với Redis/DB timeout, không dùng null vì lỗi tạm thời.

### 14.6. Self-invocation và `sync=true`

Nếu service gọi `this.description(...)` trực tiếp trong cùng bean ở Spring proxy mode, cache interceptor thường không chạy. `@Cacheable(sync=true)` có thể phối hợp loading theo key khi provider hỗ trợ, **không là distributed lock** trên 8 pods. Luồng source fallback vẫn cần bulkhead/timeout và khi cần distributed coalescing.

## 15. Event-driven invalidation, transactions và các cửa sổ lỗi phải có trong ma trận

Ma trận không thể kết thúc ở ô “invalidate on ProductChanged”. Cần biết **ProductChanged được phát khi nào**, event có thể mất không, key được xóa ở tầng nào và loader cũ có thể put sau event không.

### 15.1. Chuỗi commit → event → cache

~~~text
BEGIN DB TRANSACTION
    UPDATE product SET price_minor = :newPrice,
                       revision = revision + 1
    INSERT INTO outbox(event_id, aggregate_id, revision, payload)
COMMIT (cả update và outbox row cùng thành công hoặc rollback)

Asynchronous relay:
    đọc committed outbox
    publish event theo retry/backoff

Invalidator:
    validate event version/tenant
    invalidate displayPrice and affected query caches
    fanout to all local L1 consumers or bump generation
    record metrics and reconciliation status
~~~

Không cập nhật Redis trước khi DB commit rồi tuyên bố đó là nguồn đã ghi. Một `@CachePut` xảy ra trước rollback có thể khiến cache chứa value **chưa bao giờ committed**. Nếu require read-your-writes, request của writer có thể cần revision token hoặc bypass cache trên đường đọc sau ghi.

### 15.2. Kiểm soát thứ tự event và phạm vi invalidation

Sự kiện nên có fields đủ để xác định scope mà không nhét PII không cần thiết:

~~~json
{
  "eventId": "evt-123",
  "type": "ProductPriceChanged",
  "tenantId": "42",
  "productId": "P123",
  "sourceRevision": 23,
  "changedFields": ["priceMinor", "promotionGroup"],
  "before": {"categoryId": "ssd"},
  "after": {"categoryId": "ssd"}
}
~~~

Nếu changed fields ảnh hưởng `priceTier` và currency-specific representation, invalidator phải biết tất cả affected variants hoặc đổi shared price-policy generation. Nếu dùng event chỉ ghi `productId`, có thể không đủ để biết một sản phẩm vừa chuyển khỏi category nào.

### 15.3. Event delivery là at-least-once hoặc best-effort, không phải transaction chung

Outbox relay thường cho phép **at-least-once delivery** khi retry, nên duplicate event là bình thường. Pub/Sub có thể mất notification khi pod offline; Streams cần topology broadcast đúng nếu mọi pod đều có L1. Không có transaction nguyên tử mặc định giữa PostgreSQL commit, Redis DEL và xóa Caffeine trên mọi JVM.

Vì thế policy phải có:

- `maxEventLag` và alert.
- Bounded residual stale window khi event chậm hoặc mất.
- Revision/generation check nếu cần monotonicity.
- Reconciliation (rebuild versions/clear local cache) sau reconnect.
- Retry/dead-letter và operator runbook khi invalidation consumer ngừng.

### 15.4. TTL là “lưới an toàn”, không là chứng minh sau commit

Nếu event bị mất, L1 TTL cùng hard `freshUntil` có thể giới hạn thời gian một **bản snapshot** còn được dùng. Nhưng TTL tính từ source read **không trực tiếp giới hạn stale time từ write bất kỳ** nếu nguồn đọc từ replica đã lag hay sourceRevision không cập nhật đúng. Hợp đồng nghiêm ngặt cần source version checks/correct read policy.

### 15.5. Xóa toàn bộ region và “thế hệ” phiên bản

Khi thay đổi giá toàn catalog, xóa hàng triệu keys có thể tạo bão miss. Có thể dùng `pricePolicyGeneration` trong key, ví dụ:

~~~text
displayPrice:v5:t42:gen83:curVND:tierRetail:P123
~~~

Reader phải đọc generation đáng tin theo contract. Generation thay đổi khiến **keys cũ không còn được request mới truy cập**, nhưng chúng còn chiếm RAM tới TTL/eviction. Nếu generator chỉ lưu ở Redis key đã bị evict hoặc replica cũ, khả năng monotonicity cũng có thể mất; cần cân nhắc nguồn đáng tin cho watermark.

## 16. Negative cache, empty result và dữ liệu bị ẩn

Một trong những lỗi nghiệp vụ dễ bỏ sót là gộp `not found` với `source error`.

### 16.1. Có ba trạng thái khác nhau

~~~text
FOUND(P123)     -> Source có entity đúng scope.
NOT_FOUND(P123) -> Source xác nhận entity không tồn tại/không visible
                   theo policy và scope; hai lý do có thể cần tách.
UNAVAILABLE     -> Không thể kết luận do DB/Redis/search outage.
~~~

Nếu một `findById` ném timeout mà handler trả `null` rồi `@Cacheable` cache null trong 5 phút, API có thể tiếp tục trả `404` sau khi DB hồi phục. Đây là lỗi nghiêm trọng về **semantic fallback**.

### 16.2. Negative TTL ngắn và invalidation khi create

~~~text
T0: DB xác nhận P999 không tồn tại ở tenant 42.
T1: Cache NOT_FOUND(tenant=42,P999) TTL=3s.
T2: Writer tạo P999, DB commit.
T3: ProductCreated event invalidate negative key.
~~~

Nếu event chậm/mất, negative TTL giới hạn cửa sổ tồn tại của kết luận cũ. Tuy nhiên nếu `P999` bị ẩn theo quyền, caching “không visible” theo một `public` key có thể khiến user được cấp quyền mới vẫn nhìn thấy `NOT_FOUND`; cần scope/version đúng hoặc không cache negative kết luận nhạy cảm.

### 16.3. Empty query cũng có dependency

Query `category=ssd,brand=newbrand` trả `[]` ở T0, nhưng một product mới tham gia ở T1. Cached empty result đã sai dù không có entity ID nào để track. Vì vậy `ProductCreated` phải invalidate relevant **query predicate/page** hoặc TTL của empty result phải đáp ứng freshness contract.

### 16.4. Định nghĩa ẩn/xóa: không dùng stale data để lấp chỗ trống

Khi product bị ẩn do chính sách, một query ID page cũ có thể chứa nó. Đọc entity cache stale để giữ trang đủ 20 items có thể làm lộ sản phẩm không còn được phép hiển thị. Với authorization/security requirements, reader cần xác minh visibility và requery/return safe error; không cho phép stale grace bypass security.

### 16.5. Grace chỉ áp cho kết quả đủ điều kiện

Không nên áp `staleGrace=30s` cho `NOT_FOUND` nếu event create phải được phản ánh tức thì; cũng không mặc định cho mọi public price. Ma trận cần ghi **grace allowed types** (positive snapshot, public description, UI hint) và **grace forbidden types** (cached permission allow, committed stock, payment decision, security revocation).

## 17. Dung lượng, eviction và chống cache stampede là cột cần tính toán

TTL đặt giới hạn độ mới, còn **capacity/eviction** quyết định entry nào vẫn có mặt để hit trước TTL. Hai vấn đề khác nhau: Caffeine `maximumSize` có thể loại item sớm; Redis `maxmemory` có thể evict một key còn TTL.

### 17.1. Lập budget memory từng tầng

Giả định:

- 8 pods Caffeine, mỗi pod chứa tối đa 30.000 ProductCards.
- Mỗi ProductCard immutable có retained memory trung bình **1 KiB theo phép đo thử**.
- Redis giữ 200.000 serialized ProductCards, trung bình **0,8 KiB**, chưa tính overhead.

Ước lượng rất thô:

\[
M_{\mathrm{L1,perPod}} \approx 30.000 \times 1\text{ KiB}
\approx 29,3\text{ MiB}
\]

\[
M_{\mathrm{Redis,payload}} \approx 200.000 \times 0,8\text{ KiB}
\approx 156,3\text{ MiB}
\]

**Không lấy những số này làm Redis `maxmemory` hoặc heap setting**: phải cộng key bytes, object headers, allocator overhead, fragmentation, Redis metadata, replication buffer, GC/heap headroom và nhiều cache regions khác. Nếu Caffeine giữ JPA graph thay vì DTO nhỏ, retained size có thể lớn hơn nhiều.

### 17.2. Thời gian expire nên đa dạng thay vì đồng loạt

Một đợt deploy nạp 100.000 keys cùng TTL 60s có thể tạo expire wave. TTL jitter phù hợp **phải nằm dưới hard freshUntil**. Với read-heavy hot keys, `singleFlight` ở JVM giảm duplicate loads; Redis L2 miss giữa 8 pods vẫn có thể có 8 source loads nếu không có cross-pod coordination.

### 17.3. Ma trận capacity và fallback cần liên kết

| Triệu chứng | Nguyên nhân khả dĩ | Thay đổi chính sách cần cân nhắc |
| --- | --- | --- |
| L1 hit giảm, Redis GET tăng | Caffeine maxSize thấp/admission không hợp hot set | Tune size/weight hoặc projection |
| Redis evicted keys tăng | `maxmemory` pressure hoặc dùng chung workload | Tune capacity/isolate caches |
| DB QPS spike theo chu kỳ | TTL đồng bộ, purge-all, cold start | Jitter, targeted invalidation, single-flight |
| JVM GC p99 tăng | Value quá lớn/mutable graph | Immutable DTO, bounded region, weight policy |
| Cache invalidation rate vượt read rate | Event quá rộng/write-heavy | Giảm phạm vi/tag, cân nhắc bỏ cache region |
| Cache hit cao nhưng response stale | TTL/freshness/event sai | Sửa correctness contract; hit ratio không đủ |

### 17.4. Không tạo retry storm nhiều tầng

~~~text
API retry 3 lần
  Redis client retry 3 lần
    DB loader retry 3 lần
=> có thể khuếch đại số attempt nghiêm trọng
~~~

Retry budget nên được **chia sẻ end-to-end**, chọn operation idempotent, có jitter/backoff và circuit breaker/bulkhead. Nếu source không chịu thêm requests, **trả safe error** tốt hơn làm service chính sập theo.

### 17.5. Fallback bản stale cần retention đúng

Nếu `freshUntil=10:00:30` và `staleGraceUntil=10:01:00`, giữ stale value từ 10:00:30 tới 10:01:00 cần chính sách **retained copy** có memory cap. Nếu provider expiration xóa ngay tại 10:00:30, fallback không thể lấy lại copy. Nếu giữ value tới 10:01:00, mọi read path phải kiểm freshness để không vô tình trả stale như fresh khi source vẫn healthy.

## 18. Đo lường từng cột ma trận: hit ratio chỉ là một phần

Một policy tốt cần quan sát đồng thời **độ mới, correctness, hit/miss, tải nguồn và thất bại**. Chỉ thấy `Redis hit rate = 99%` chưa đủ để chứng minh data correctness hoặc UX latency.

### 18.1. Dashboard theo region và từng tầng

| Lĩnh vực | Metrics/traces | Câu hỏi vận hành |
| --- | --- | --- |
| **Key** | Cache key schema version, cache name, normalized scope mismatch | Có dùng nhầm variant/tenant/locale/currency không? |
| **L1 Caffeine** | Hit/miss, estimated size, eviction count, heap/GC | Local cache có thật giảm network, không vượt heap? |
| **L2 Redis** | GET/MGET QPS, bytes, keyspace hits/misses, expired/evicted keys, p99 | L2 có tiết kiệm DB load và chịu capacity không? |
| **TTL/freshness** | Served snapshot age, `freshUntil` violations, early eviction | Bao nhiêu response quá business deadline? |
| **Invalidation** | Event lag từ commit, handler lag, fanout failures, revision-reject count | Event đã đến các pods chưa và chậm bao lâu? |
| **Fallback** | L1→L2→source transitions, cache unavailable, stale-grace served, safe errors | Có trả đúng theo hợp đồng khi hỏng? |
| **Source** | DB QPS, batch queries, active DB connections, timeout/retry counts | Cache loss có khuếch đại tải nguồn? |
| **Business correctness** | Price mismatch, stale permission decision incidents, wrong query order | Có sai nghiệp vụ dù cache hit cao? |
| **User impact** | HTTP p50/p95/p99, error rate, end-to-end freshness | Người dùng có nhận đúng và nhanh hơn? |

Chọn labels có cardinality thấp như `cacheRegion`, `tier`, `policyVersion`, `failureCategory`, `deploymentZone`. Không đưa raw user ID, tenant ID không giới hạn, PII, full cache key hoặc token vào mỗi metric label. Dùng sampled traces/log có kiểm soát để điều tra một key cụ thể.

### 18.2. Đếm hits có điều kiện, tránh cộng % sai

Giả sử:

- `R = 1.000` catalog reads/s.
- `H_1 = 80%` là hit ratio L1 trên tất cả requests của endpoint.
- `H_2 = 90%` là Redis L2 hit ratio **chỉ trên những requests miss L1**.

Nếu mỗi request cần một logical key, bỏ qua retries, refresh và background loads:

\[
\mathrm{SourceLoads/s} \approx
R(1-H_1)(1-H_2)
= 1.000 \times 0,2 \times 0,1
= 20
\]

Đây là mô hình **ước lượng**, không phải thực tế chắc chắn: một miss có thể hợp nhất qua single-flight, cũng có thể tạo nhiều DB attempts vì retries/parallel requests; search page có thể gọi nhiều SQL queries. Đo **actual source loader invocations và DB query counts**.

### 18.3. Event propagation lag không phải response age

~~~text
sourceCommitAt = 10:00:00.000
outboxPublishedAt = 10:00:00.008
L2InvalidatedAt = 10:00:00.015
L1HandlerAppliedAt = 10:00:00.025
~~~

Event lag ở L1 là khoảng 25 ms trong ví dụ, nhưng user có thể đã nhận value cũ trong khoảng đó. `freshUntil` tính từ source read, còn age của HTTP response/CDN lại là một mốc khác. Với clock skew, cần tracing/correlation IDs, đồng hồ đáng tin hoặc version-based probes; không suy chính xác mili-giây từ các timestamp không đồng bộ.

### 18.4. Khi nào policy phải tự vô hiệu hóa?

Đặt alert/guard có thể hành động:

~~~text
if invalidation_listener_missing:
    mark L1 untrusted; clear or version-revalidate

if revision_regression_observed:
    stop publishing lower revision, investigate source/failover

if stale_response_budget_violated:
    bypass risky cache route / shorten allowed freshness
    according to incident runbook

if fallback DB concurrency exceeds budget:
    shed load; do not increase retries
~~~

Ngưỡng vận hành cần do source owner/SRE xác định. Tăng cache TTL để “hạ DB QPS” khi đã có stale violations có thể làm correctness tệ hơn; cải thiện batch loading, coalescing, source capacity hoặc read model mới là các lựa chọn cần cân nhắc.

### 18.5. Đo cost của invalidation quá rộng

Một product update gây xóa 50.000 query keys có thể tạo Redis writes/DB loads lớn hơn giá trị cache tiết kiệm. Theo dõi:

- `evictedQueryKeysPerDomainEvent`.
- Request coalescing efficiency khi có fanout.
- Number of DB loaders per invalidated hot key.
- p99 và error rate ngay sau mass invalidation.
- Residual stale window trên các pod/offline subscribers.

Nếu một vùng cache có write rate cao, invalidation nhiều hơn hit, **không cache vùng đó** hoặc dùng một read model tốt hơn có thể là quyết định hợp lý.

## 19. Bộ kiểm thử quyết định chính sách: test ma trận, không chỉ test hàm

Những ca sau dùng **điều kiện đầu vào → hành động → kỳ vọng** để chứng minh mỗi cột của ma trận. Có thể dùng JUnit 5, Caffeine FakeTicker/test Clock, Redis test instance/Testcontainers và fake event bus; không thao tác production.

### 19.1. Test A — key phân biệt tenant/currency/tier

~~~text
Given product P123 có các bản giá theo tenant/currency/tier.
When  tạo keys cho tenant42/VND/retail,
      tenant42/USD/retail,
      tenant42/VND/partner,
      tenant99/VND/retail.
Then  mọi key có dữ liệu khác nhau phải khác nhau.
And   cùng logical input sau canonicalization tạo cùng key.
~~~

Thử IDs có dấu phân cách, Unicode, null/defaults và schema version; đảm bảo không collision giữa các fields. Đây là test **security boundary**, không chỉ convenience.

### 19.2. Test B — TTL qua Redis L2 và Caffeine L1

~~~text
T0 source read v20; freshUntil = T0 + 30s.
T+25s Redis trả snapshot v20.
T+26s Caffeine L1 nạp v20.
T+31s request đọc từ Caffeine.

Assert:
  Không trả v20 như fresh dù Caffeine expireAfterWrite(20s)
  chưa hết; phải reload/revalidate hoặc fallback đúng policy.
~~~

Không chỉ test TTL ở thời điểm entry put; test absolute source age bằng deterministic clock.

### 19.3. Test C — expiration và eviction độc lập

~~~text
Caffeine maximumSize = 100, expireAfterWrite = 60s.
Insert 10.000 distinct keys trong lab, tạo capacity pressure.
Assert: cache có thể evict keys trước 60s và memory bounded.
Do not assert exact victim ordering unless provider contract says so.
~~~

Redis `maxmemory-policy` test tương ứng trong môi trường cách ly; đừng dùng `FLUSHALL` trên instance chung.

### 19.4. Test D — write rollback không publish dữ liệu mới

~~~text
Given DB revision20, cache revision20.
When  writer bắt đầu transaction sửa revision21 rồi ROLLBACK.
Then  DB vẫn revision20, cache không được chứa revision21
      như một committed value.
~~~

Nếu cache evicted trước commit, đó có thể là miss không cần thiết; nếu `@CachePut` đã publish v21 rồi rollback, đó là lỗi tính đúng đắn.

### 19.5. Test E — source commit, outbox và fanout nhiều pod

~~~text
Given pod A/B/C đều giữ ProductDescription(P123) revision20.
When  writer commit revision21 + outbox event.
Then  relay phát event, L2 và mọi L1 liên quan được invalidate
      hoặc version-revalidate trong event-lag contract.
And   các requests sau freshness/consistency barrier phù hợp
      không nhận revision20.
~~~

Kiểm pod C **offline trong lúc phát event**: nếu bus không replay cho từng pod, reconnect phải mark L1 untrusted, clear/revalidate hoặc dùng trusted version token. Đừng chỉ đo subscriber connected.

### 19.6. Test F — read–invalidate–put race

~~~text
1. Loader A SELECT P123 revision20; pause trước put.
2. Writer commit revision21, invalidation handler đã chạy.
3. Resume A.
4. Assert A không publish revision20 vào key/generation mới.
5. Retry bounded, không spin vô hạn khi writer liên tục update.
~~~

Dùng latch/barrier, không dựa vào `Thread.sleep` ngẫu nhiên. Test cả Redis conditional publish và Caffeine L1 nếu dùng hai tiers.

### 19.7. Test G — Redis unavailable không tự động là MISS

~~~text
CachePort.read throws/returns UNAVAILABLE do Redis timeout.
Source healthy, policy allows bounded load:
  fallback chạy tối đa theo source concurrency/deadline.

Source cũng unavailable:
  public description có thể stale grace nếu retained và permitted;
  checkout/authorization không được trả success từ cached allow.
~~~

Kiểm số **DB attempts**, không chỉ HTTP status. Một handler `catch(Throwable) -> repository.find(...)` không có budget sẽ fail performance test.

### 19.8. Test H — negative caching và create event

~~~text
T0 DB xác nhận P999 NOT_FOUND trong tenant42.
T1 Cache negative key TTL 3s.
T2 Writer tạo P999, commit.
T3 ProductCreated invalidates negative key.
T4 Reader phải thấy P999 đúng contract.

Separately:
  DB timeout tại T0 -> không được ghi NOT_FOUND.
~~~

Nếu record bị ẩn theo authorization, test rằng cached negative value không rò/che quyền của user được phép sau policy change.

### 19.9. Test I — query membership không chỉ phụ thuộc IDs đã có

~~~text
Query top-20 by price cached, gồm P101..P120.
P999 hiện ngoài top-20, writer giảm giá P999 để vào top-20.
Assert:
  Query page phải invalidated/rebuilt theo price predicate.
  Chỉ evict entity P999 KHÔNG đủ.
~~~

Đây là regression test có giá trị cao cho cả full-page cache và ordered ID-page cache.

### 19.10. Test J — source cache data age và replica lag

~~~text
DB primary commit revision21.
Replica vẫn revision20, reader nạp snapshot từ replica.
Even if cache SET just happened:
  nếu contract yêu cầu revision>=21,
  reader phải revalidate/bypass hoặc không trả v20.
~~~

Một fresh Redis TTL/`sourceReadAt=now` trên một replica lag **không chứng minh** data đúng theo primary. Test cần định nghĩa consistency expectation theo endpoint.

### 19.11. Test K — invalidation rộng và cache stampede

~~~text
Given 8 pods, mỗi pod giữ 2.000 hot keys.
When một event thay đổi price policy invalidate cả price region.
Then:
  Redis/Caffeine misses tăng nhưng DB max concurrency trong budget.
  Có per-key single-flight, bounded retries và rate-limited warmup.
  Không tự tạo 16.000 DB queries đồng thời.
~~~

Kiểm source load QPS, p99, Redis network bytes và thời gian phục hồi hot set. Không chỉ thấy invalidate thành công rồi kết luận đủ.

### 19.12. Test L — fallback grace có retention và deadline

~~~text
Snapshot public description:
    freshUntil = 10:00:30
    staleGraceUntil = 10:01:00

Source outage at 10:00:40:
    Cho phép stale chỉ nếu snapshot còn được retained
    và endpoint policy cho phép.

At 10:01:05:
    Không được phục vụ snapshot theo grace cũ.

For checkout permission:
    Grace must NOT grant access/approve transaction.
~~~

Kiểm riêng việc provider có xóa entry tại `freshUntil` hay retention còn tới `staleGraceUntil`; một policy grace không có nơi lưu snapshot chỉ tồn tại trên giấy.

### 19.13. Test M — lỗi serializer/key version

~~~text
Redis chứa cache payload schema v3.
App mới dùng schema v4 với field bắt buộc khác.
Decoder nhận schema mismatch.

Assert:
    Không trả object thiếu field như hợp lệ.
    Không chuyển schema error thành NotFound.
    Bounded requery/repopulate bằng key namespace v4.
~~~

Đây là test có ích khi rolling deployment nhiều pod versions cùng chạy.

### 19.14. Test N — TTL không thay authorization boundary

~~~text
T0 User có quyền xem item P123.
T1 Cached allow/visibility snapshot tồn tại.
T2 Admin thu hồi quyền, commit.
T3 User gọi endpoint nhạy cảm.
Assert:
    Authorization source/role-version check đạt policy.
    Không tự cho phép chỉ vì cached allow còn TTL.
~~~

Nếu use case cho phép caching authorization, phải định nghĩa cụ thể revocation barrier/version check. Đây là vấn đề **security contract**, không có lời giải chung bằng một TTL bé.

### 19.15. Test O — kiểm traffic phân tầng

Giả định `R=10.000 requests/s` và một logical key/request. Chạy baseline **không cache**, sau đó Caffeine L1, rồi Caffeine+Redis L2, với cùng workload:

~~~text
measure:
    L1 hit/miss
    Redis L2 hit conditional on L1 miss
    source loader calls and database SQL QPS
    API p50/p95/p99
    stale budget violations
    heap/GC, Redis memory/evictions

fault injection:
    Redis unavailable
    event consumer disconnected
    source timeout
    mass invalidation
~~~

Chỉ kết luận thành công khi **cả hiệu năng và correctness** đạt; một đường fallback sai nhưng chỉ xảy ra khi lỗi nguồn vẫn phải được kiểm thử.

## 20. Bài thực hành: hoàn thiện ma trận cho một hệ thống bán hàng

### 20.1. Tập yêu cầu

Một hệ có:

- 8 Spring Boot pods, Caffeine per pod và Redis shared.
- PostgreSQL primary là nguồn sản phẩm/giá/tồn kho; search index phục vụ truy vấn.
- 50.000 products, 2.000 hot products chiếm 75% lượt đọc.
- Browse description cho phép một khoảng stale ngắn; display price cần fresh hơn description.
- Checkout price và inventory không được quyết định bằng cached UI hint.
- Phải bảo vệ tenant isolation và không lộ private discount.
- DB có thể chịu tối đa một ngân sách concurrent reads do SRE thiết lập.
- ProductChanged events được ghi bằng outbox trong transaction và relay xử lý có thể bị delayed/duplicate.

Đây là **các giả định lab**, không phải cam kết của một deployment có thật.

### Nhiệm vụ A — chọn đúng đơn vị ma trận

Tạo **sáu dòng riêng** cho:

1. Product description trên catalog public.
2. Display price theo currency/price tier.
3. Search ID page với filter/sort/pagination.
4. Availability badge/hint.
5. Checkout stock reservation.
6. Authorization decision khi role bị revoke.

Nếu một owner đề xuất một dòng “Product TTL 60s” cho cả sáu use cases, hãy nêu ít nhất **ba lỗi nghiệp vụ** mà chính sách đó có thể gây ra.

### Nhiệm vụ B — điền key matrix

Dùng table:

| Policy ID | Scope | Canonical key fields | Projection | Ví dụ negative |
| --- | --- | --- | --- | --- |
| `CATALOG_DESCRIPTION` | Public theo tenant/locale | tenant, locale, productId, schema | Public description | Product không tồn tại |
| `PRICE_DISPLAY` | Price tier/currency | tenant, tier, currency, productId, schema | Display price | Tránh cache lỗi như giá bằng 0 |
| `SEARCH_PAGE` | Tenant/visibility/filter | tenant, scope, filters, sort, page/cursor | IDs/count/cursor | Empty query có TTL riêng |
| `STOCK_HINT` | Tenant/warehouse | tenant, warehouse, SKU | Non-authoritative hint | Unknown ≠ 0 stock |
| `RESERVE_STOCK` | Giao dịch | BYPASS authoritative cache | Transaction result | Không dùng cached approval |
| `AUTH_CHECK` | User/role/resource | BYPASS hoặc validated policy version | Authorization result | Cached deny/allow cần hợp đồng riêng |

Viết các **key isolation tests** cho tenant, currency, price tier và visibility.

### Nhiệm vụ C — điền TTL/freshness matrix

Giả sử:

~~~text
Description: source-freshness budget 60 giây.
Display price: source-freshness budget 5 giây.
Search membership: budget 20 giây.
Availability hint: budget 3 giây, chỉ hiển thị.
Checkout/auth: phải revalidate nguồn theo đúng business decision.
~~~

Hãy chọn L1/L2 TTL **không vượt hạn nguồn**, định nghĩa `freshUntil`/stale grace riêng và giải thích:

- Nạp L1 ở giây 59 của snapshot description TTL 60s có được cấp lại 20s không?
- Redis key bị evicted ở giây 10 dù TTL là 60s sẽ phải fallback thế nào?
- Nếu event invalidation trễ 25s mà giá chỉ cho stale 5s, có thể dựa vào event một mình không?
- Availability hint được cache có làm thay đổi transaction giữ tồn kho không?

### Nhiệm vụ D — vẽ invalidation dependencies

Tạo bảng event:

~~~text
PriceChanged -> displayPrice keys (currency/tier variants)
             -> query pages sorted/filtered by price
             -> CDN/public page response if applicable

ProductCreated -> negative lookup
               -> search/category pages even when
                  new product ID was not in cached page

ProductHidden -> ProductCard/description
              -> search/category/recommendation views
              -> authorization/visibility guard

RoleRevoked -> policy version/authorization source validation
~~~

Định nghĩa event owner, invalidation consumer, outbox/relay handling, liveness/fanout và cơ chế reconcile pod offline. **Không bỏ qua derived query results** chỉ vì entity cache đã xóa.

### Nhiệm vụ E — viết fallback decision table

Điền cho mỗi use case:

~~~text
Cache hit fresh + scope matches:
Cache hit stale + source healthy:
Cache hit stale + source unavailable:
Cache miss + source healthy:
Cache miss + source unavailable:
Cache provider timeout:
Source returns authoritative NotFound:
Invalidation listener untrusted:
~~~

Mỗi ô phải ghi **hành động, retry budget, response semantics, log/metric và owner**. Với checkout/auth, không được trả “success” dựa trên cached approval cũ khi source không xác minh được.

### Nhiệm vụ F — triển khai skeleton theo policy registry

- Viết `DomainCachePolicy`/`PriceCacheKeys` cho price display.
- Cấu hình Caffeine và Redis TTL per region ở Java/Spring Boot.
- Trả `CacheEnvelope<ProductPrice>` có `sourceRevision`, `freshUntil` và scope.
- Tạo test TTL propagation L2→L1 ở cuối hạn nguồn.
- Dùng `CacheLookup.Hit/Miss/Unavailable` hoặc kết quả tương đương để không nuốt Redis timeout.
- Viết consumer `PriceChanged` và một guard chặn stale-fill khi event đã áp dụng.
- Với checkout, implement source/transaction read và idempotent reservation **tách khỏi cache display**.

### Nhiệm vụ G — chạy fault matrix

Chạy các tình huống:

~~~text
1. Redis down, DB healthy.
2. Redis healthy, DB down.
3. Pod A offline khi PriceChanged được publish.
4. DB rollback một price update.
5. Query loader cũ put sau khi event invalidate.
6. Redis failover trả revision cũ hơn DB.
7. Caffeine maximumSize bị chạm, hot keys bị evict.
8. 8 pods cùng cold start / key hot vừa hết TTL.
9. Product hidden nhưng search ID page còn chứa ID.
10. Permission revoke khi cached authorization hint chưa expire.
~~~

Theo dõi **response revision và scope**, DB attempts, p99, memory/GC, event lag, TTL remaining, error class và stale-budget violations.

### Nhiệm vụ H — trình bày quyết định kiến trúc (ADR)

~~~text
Decision:
    Policy IDs và owner; use-case-specific cache regions.

Key:
    Canonical representation, tenant/visibility dimensions,
    schema version, collision tests.

Freshness:
    Source of truth, sourceReadAt/revision,
    hard freshUntil, per-tier TTL, optional stale grace.

Invalidation:
    Domain events/outbox, dependency index, fanout,
    missed-event recovery, stale-fill guards.

Fallback:
    MISS vs UNAVAILABLE vs NOT_FOUND,
    source deadlines, bulkheads, safe error vs approved stale.

Operations:
    Capacity budget, per-region metrics, fault tests,
    runbook, rollback criteria and remaining risks.
~~~

Kết quả mong đợi không chỉ là một ma trận đẹp. Mỗi dòng phải có **đường đọc và đường ghi thực thi được**, test chứng minh không vượt correctness contract và dashboard đủ chỉ số để điều chỉnh policy.

## 21. Runbook: khi ma trận trên giấy không khớp thực tế

### 21.1. Cache có dữ liệu cũ dù “TTL đã đặt 5 giây”

Điều tra từ điểm phục vụ:

1. Đường API có đi qua Spring Cache proxy hay còn self-invocation?
2. `CacheManager` thực tế là Caffeine, Redis, ConcurrentMapCache hay một custom adapter?
3. TTL của region có đúng bean/configuration đang chạy không?
4. Có writer nào `SET` Redis value mà không đặt TTL, hoặc layer nào refresh write timestamp?
5. L1 có nạp một L2 snapshot gần hết source deadline rồi reset TTL không?
6. `freshUntil` được đo từ source read hay chỉ từ cache write?
7. Source read có đi từ replica/search index đang lag không?
8. Invalidation event tới pod hiện tại chưa, hay listener mất kết nối?

Không vội giảm TTL xuống 1 giây nếu **vấn đề thật là sai key, stale-fill, replica lag hoặc cache manager khác đang chạy**.

### 21.2. Hệ thống giảm Redis QPS nhưng DB QPS tăng mạnh

Có thể xảy ra khi:

- L1 cache quá nhỏ làm key churn; Redis L2 cũng bị evict nhiều.
- Source fallback coi **Redis timeout** là MISS và để nhiều requests vào DB.
- TTL đồng loạt expire, hoặc invalidation broad region quá thường xuyên.
- `@Cacheable(sync=true)` chỉ hợp nhất theo pod; nhiều pods vẫn query source.
- Loader có retry khuếch đại, SQL N+1 hoặc serialization lỗi làm cache không được ghi.

**Hành động:** đo miss reason, source attempts, timeout/queue và query plans. Áp single-flight/bulkhead/TTL jitter theo budget; không tăng retry khi DB đã quá tải.

### 21.3. Một giá đã thay nhưng top-price page vẫn giữ thứ tự cũ

Sửa `ProductPrice(P123)` ở entity cache **không tự sắp xếp lại** query ID list theo giá. Kiểm query predicate/sort dependency, page generation, index lag, negative/empty pages và các products **mới tham gia result**. Invalidate/rebuild đúng query regions hoặc dùng snapshot/versioned read model nếu contract yêu cầu.

### 21.4. Pod A và B cho response khác nhau sau DB update

~~~text
DB source revision23.
Redis L2 đã invalidate/repopulate revision23.
Pod A Caffeine hit revision23.
Pod B Caffeine vẫn hit revision22.
~~~

Kiểm local TTL, event fanout/reconnect, Caffeine key schema, pod deployment version và `sourceRevision`. Redis L2 đã mới **không chứng minh** L1 ở mọi pod đã mới. Nếu event mất, mark untrusted và clear/revalidate theo policy.

### 21.5. Redis failover khiến cache “lùi” revision

Redis primary cũ ACK `SET v23` nhưng replica được promote chỉ có `v22` (replication bất đồng bộ). Client reconnect và GET v22 không có nghĩa database thật sự lùi. Với correctness-critical endpoints, dùng trusted revision floor/source check; với bounded-stale UI, đảm bảo snapshot age vẫn nằm trong budget và theo dõi version regression. Redis tracking/reconnect không phải một DB commit barrier.

### 21.6. Giá hoặc dữ liệu private bị trả nhầm người dùng

Đây là sự cố scope/security. Ngay khi xác nhận cross-tenant/user contamination:

- Bypass/disable cache route có vấn đề theo quy trình xử lý sự cố.
- Kiểm key canonicalization, price tier/tenant/locale, body projection, cache names và CDN `public/private`.
- Purge hoặc version namespace những cached objects bị ảnh hưởng đúng phạm vi.
- Xác minh authorization tại source/endpoint, điều tra dữ liệu đã lộ theo policy nội bộ.
- Viết regression test hai tài khoản/tenants trước rollout lại.

Không coi TTL ngắn là biện pháp đủ cho cross-user leak.

### 21.7. Permission revoke mà cache vẫn cấp quyền

Đường bảo vệ phải **không tin một cached allow cũ** nếu không thỏa revocation contract. Kiểm role/policy version, token/session state, authorization source, propagation delay và nơi cache quyết định. Nếu nguồn kiểm quyền unavailable, xử lý fail closed phù hợp; không tăng TTL hay stale grace để che lỗi.

### 21.8. “Stale grace” không hoạt động dù bảng ghi cho phép

Kiểm snapshot có còn được **retained** khi đã stale không. Nếu Caffeine/Redis TTL xóa ngay tại `freshUntil`, không thể lấy lại value. Nếu giữ tới `staleGraceUntil`, phải có guard phân biệt fresh và stale, endpoint allowlist, origin failure classification và metric `stale_grace_served_total`.

### 21.9. Cache update gây DB lỗi hàng loạt

Nếu `purge all` hoặc category-level event làm một hot set lớn cold đồng thời, triển khai:

- Targeted invalidation theo key/tag/generation khi dependency coverage đáng tin.
- Per-key single-flight và bounded source concurrency.
- Rate-limited hot-key prewarming (không làm source quá tải).
- Backoff/jitter, shed load/error contract khi nguồn vượt ngưỡng.
- Dashboard p99, DB QPS và cache refill rate sau mỗi invalidation.

Đừng chỉ nhìn cache eviction count giảm sau khi tăng memory mà quên rằng workload có thể tăng cùng kỳ.

## 22. Checklist hoàn thành ma trận và câu hỏi tự kiểm tra

### 22.1. Checklist của một policy row sẵn sàng triển khai

| Thành phần | Tiêu chí PASS |
| --- | --- |
| **Use case** | Mô tả rõ hành động, endpoint, user impact và owner |
| **Truth** | Nguồn chân lý + source read consistency/replica/index lag được xác định |
| **Scope** | Tenant, locale, currency, price tier, authorization/visibility scope đầy đủ |
| **Key** | Canonical key schema version, normalization, collision/security tests |
| **Value** | Immutable DTO/projection, không lộ PII/fields không thuộc scope |
| **Freshness** | Hard deadline theo nguồn + provider TTL L1/L2; tránh reset tuổi |
| **Grace** | Chỉ có khi owner cho phép; retention & stale deadline implement được |
| **Invalidation** | Domain events, related entity/query/derived caches đầy đủ |
| **Commit boundary** | Event sau commit/outbox; rollback không publish value chưa commit |
| **Event reliability** | Duplicate/out-of-order/missing-event/reconnect có quy tắc |
| **Stale-fill** | Loader chậm không được ghi đè invalidation đã xử lý nếu policy cấm |
| **Fallback** | Phân biệt HIT, MISS, UNAVAILABLE, NOT_FOUND, STALE và nguồn lỗi |
| **Risk** | Checkout/stock/auth không dùng cache hint làm quyết định giao dịch |
| **Capacity** | Bounded Caffeine heap/Redis memory, admission và eviction metrics |
| **Source protection** | Deadline, bulkhead, retry budget, batching, single-flight |
| **Tests** | Key scope, TTL multi-tier, rollback, outbox, failover, missed event, outage |
| **Observability** | Hit/miss per region/tier, p99, DB QPS, stale age, event lag |
| **Operations** | Policy owner, review date, rollback procedure và incident runbook |

### 22.2. Những nhầm lẫn thường gặp

1. **“Cache key là bảng + ID.”** Không đủ khi value phụ thuộc tenant, locale, currency, tier, role hoặc query filter.
2. **“TTL là thời gian dữ liệu chắc chắn đúng.”** Không; source có thể thay đổi trước TTL.
3. **“L1 TTL ngắn hơn L2 là đủ.”** Không nếu L1 reset lifetime của snapshot gần hết hạn ở L2.
4. **“Chỉ cần invalidate entity key.”** Không nếu query membership/order/count cũng thay đổi.
5. **“Redis DEL tự xóa mọi Caffeine L1.”** Không; mỗi pod có local cache riêng.
6. **“Event outbox nghĩa là không còn sự kiện trễ/trùng.”** Không; relay/consumer vẫn phải xử lý lag, duplicate và reorder.
7. **“Sau method thành công là sau DB commit.”** Không tự suy được từ `@CacheEvict(beforeInvocation=false)`.
8. **“Redis timeout là cache miss.”** Không; đó là unavailable, fallback phải có guard.
9. **“DB timeout có thể cache thành NOT_FOUND.”** Không; source chưa kết luận.
10. **“Stale grace chỉ cần đặt TTL lớn hơn.”** Không; phải retain snapshot và kiểm fresh/grace state tại điểm serve.
11. **“Mọi lỗi đều fallback xuống DB.”** Có thể tạo overload và sai security/transaction contract.
12. **“Hit ratio 99% nghĩa là policy thành công.”** Không nếu stale, data leak, p99 hoặc DB QPS vi phạm SLO.
13. **“@Cacheable tạo Caffeine L1 + Redis L2 tự động.”** Không; cần coordinator/provider đúng.
14. **“Redis cache mới nhất vì vừa SET.”** Không nếu nguồn replica lag hoặc Redis failover hồi quy revision.
15. **“Không cache là thất bại thiết kế.”** Không; có những quyết định tiền/quyền/tồn kho phải xác minh nguồn.
16. **“Cached EMPTY query không phụ thuộc entity nào.”** Sai khi insert/update khiến một entity mới đủ filter.

### 22.3. Câu hỏi tự kiểm tra

1. Vì sao một entity `Product` có thể cần nhiều policy rows theo từng use case?
2. Bốn cột lõi của ma trận là gì, và mỗi cột phải có test nào?
3. Những field nào phải có trong key của display price và search page?
4. Cùng key được phép chia sẻ value theo invariant nào?
5. Vì sao cần version hóa key/schema khi rolling deployment?
6. `expireAfterAccess` của Caffeine có bảo đảm maximum age cho hot key không?
7. Tại sao `freshUntil` quan trọng khi chuyển snapshot từ Redis L2 sang Caffeine L1?
8. TTL jitter phải bị giới hạn bởi điều gì?
9. Một price update có thể ảnh hưởng query order dù entity card đã được refresh như thế nào?
10. Tại sao các objects chưa nằm trong cached top-20 vẫn có thể làm top-20 sai?
11. Sự khác nhau giữa evict sau method và event sau DB commit là gì?
12. Outbox giải quyết cửa sổ lỗi nào, và không giải quyết được điều gì?
13. Redis Pub/Sub/Streams consumer group có tự broadcast mọi event tới mọi L1 pods không?
14. Race read–invalidate–put xảy ra thế nào và guard cần tính nguyên tử ở điểm nào?
15. Khi source trả timeout, vì sao không được ghi negative cache?
16. Thế nào là fallback có guard, và tại sao stale grace không áp cho checkout permission?
17. Nếu Redis key bị evict trước TTL, hệ thống cần phản ứng ra sao để không flood DB?
18. Vì sao một cache hit vừa được load từ replica lag vẫn có thể sai revision?
19. Policy registry Java giúp tránh những lỗi cấu hình nào nhưng chưa tự giải quyết điều gì?
20. Khi nào việc bỏ query cache lại có thể là quyết định tối ưu đúng?
21. Những metrics nào đo hiệu năng và tính đúng đắn của cache cùng lúc?
22. Nếu một incident liên quan cross-tenant key, cần ưu tiên biện pháp xử lý nào?

### 22.4. Kết luận

**Ma trận khóa, TTL, vô hiệu hóa và đường dự phòng** biến lựa chọn cache từ các thông số rời rạc thành **một hợp đồng nghiệp vụ có thể kiểm chứng**. Khóa nói ai được phép dùng cùng representation; TTL và `freshUntil` nói bản sao còn đủ mới trong bối cảnh nào; invalidation phản ánh những thay đổi của nguồn và phụ thuộc query; fallback quy định phải làm gì khi cache, nguồn hoặc kênh event không đáng tin.

Trong module **DATA_CACHING**, hãy dùng Caffeine để giảm truy cập mạng, Redis để chia sẻ bản sao và Spring Cache để diễn đạt đường truy cập, nhưng không đánh đồng khả năng của ba công nghệ. Kết hợp canonical keys, immutable snapshots, versioning, absolute freshness, after-commit outbox, bounded source loading, race guards và quan sát đa tầng. Khi review và kiểm thử từng ô trong ma trận, hệ thống mới có cơ sở **giảm độ trễ và tải nguồn dữ liệu mà vẫn kiểm soát tính đúng đắn, độ mới và dung lượng**.
