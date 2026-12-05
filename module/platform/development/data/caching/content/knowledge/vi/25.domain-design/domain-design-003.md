# Cache trang danh sách và kết quả tìm kiếm

## 1. Bài toán nghiệp vụ: một trang kết quả không phải một entity

Trong **DATA_CACHING**, cache giúp giảm độ trễ và tải nguồn dữ liệu nhưng phải kiểm soát **tính đúng đắn, độ mới và dung lượng**. Với **Caffeine, Redis và Spring Cache**, lưu một sản phẩm theo ID khá trực tiếp; lưu **trang danh sách hoặc kết quả tìm kiếm** khó hơn vì response phụ thuộc vào nhiều thực thể, thứ tự sắp xếp, phạm vi hiển thị và trạng thái index.

~~~http
GET /api/public/categories/office/products?page=0&size=20&sort=price,asc
GET /api/public/products/search?q=ban+hoc&sort=relevance&page=0
GET /api/me/orders?status=PAID&page=0
GET /api/inventory/available?sku=P42
~~~

Bốn request đều GET nhưng có **mức chấp nhận stale khác nhau**: mô tả sản phẩm công khai có thể cũ vài chục giây; kết quả relevance phụ thuộc index/ranking; đơn hàng bị ràng buộc quyền; còn tồn kho dùng cho giữ hàng phải được kiểm tra tại nguồn có thẩm quyền.

Khi sản phẩm đổi giá, nó có thể **rời khỏi trang 0 và xuất hiện ở trang 1**, đồng thời ảnh hưởng count, facet và những truy vấn có filter khoảng giá. Vì vậy **xóa cache theo ID của sản phẩm không đủ**.

> **Bất biến thiết kế:** Trước khi cache một trang, xác định được *người nào được dùng chung, điều kiện nào quyết định danh sách và thứ tự, độ cũ tối đa được chấp nhận, cách invalidation và phản ứng khi cache lỗi*. Một cache HIT nhanh nhưng nhầm người dùng, sai thứ tự hoặc sai snapshot là không thành công.

Bài thuộc chương **Thiết kế nghiệp vụ**. Trọng tâm là quyết định cache trang nào và bảo vệ đúng đắn ra sao, không chỉ chọn cú pháp cache key.

## 2. Phân loại danh sách trước khi lựa chọn công nghệ

| Dạng danh sách | Yếu tố làm thay đổi kết quả | Lựa chọn khởi đầu |
| --- | --- | --- |
| Sản phẩm công khai theo danh mục | Publish/unpublish, thay category | Cache các trang hot, TTL + generation |
| Tìm kiếm theo keyword | Analyzer, index, ranking, từ đồng nghĩa | Cache hot normalized queries với index generation |
| Top-N phổ biến | Trending window, business score | Cache theo time bucket/version |
| Facets và total count | Membership/filter scope | Key riêng, TTL theo contract |
| Autocomplete | Prefix, locale, index | Admission cho prefix hot, TTL ngắn |
| Lịch sử đơn hàng | Tenant, user, role, trạng thái | Private scoped cache hoặc bypass |
| Báo cáo kiểm toán | Snapshot và tính đầy đủ | Snapshot có thẩm quyền, không ghép các trang khác thời điểm |
| Tồn kho để chốt giữ hàng | Giao dịch đồng thời | Đọc/ghi transaction tại nguồn |

**Cùng một endpoint cũng có thể phải chia dữ liệu**: phần mô tả public cache tại CDN/Redis, phần giá thanh toán hoặc quyền hiện tại kiểm chứng tại source. Đừng tăng TTL chỉ để làm đẹp hit rate của chức năng có hậu quả nghiệp vụ.

## 3. Một bản ghi ảnh hưởng cả những query hiện chưa chứa nó

Giả sử page đầu của danh mục office:

~~~json
{
  "items":[
    {"id":42,"name":"Bàn","price":120},
    {"id":51,"name":"Đèn","price":150},
    {"id":74,"name":"Ghế","price":190}
  ],
  "page":0,
  "size":3,
  "totalElements":87
}
~~~

Sản phẩm 51 tăng giá thành 300. Nó có thể biến mất khỏi page 0 và làm sản phẩm thứ tư đi vào trang, trong khi count theo khoảng giá 100–200 và facet cũng đổi.

~~~mermaid
flowchart TD
    W["Product 51 đổi giá/status"] --> I["Chi tiết by ID"]
    W --> A["List category office page 0"]
    W --> B["List category office page 1"]
    W --> C["Search price 100..200"]
    W --> D["Search price 200..400"]
    W --> E["Count và facets"]
    W --> F["Ranking/trending"]
~~~

Chỉ lưu **dependency index từ product → những trang hiện chứa product** vẫn có thể sai: một sản phẩm có thể **di chuyển vào** trang từng không chứa nó, cần invalidation cả trang đó. Nếu update xảy ra liên tục, liệt kê mọi query liên quan có thể đắt hơn chiến lược namespace generation hoặc TTL.

## 4. Lưu nguyên trang DTO, ordered IDs hay candidate set?

Ba kiến trúc phổ biến:

**A. Cache nguyên trang DTO**

~~~text
queryKey -> {items:[ProductSummary...], total:87, page:0, generation:27}
~~~

HIT thường cần một GET; thuận lợi với hot page. Nhưng nhiều trang chứa bản sao các field của cùng product, dễ stale và tăng memory/serialization.

**B. Cache ordered IDs**

~~~text
queryKey -> {ids:[42,51,74], total:87, generation:27}
ids -> batch fetch ProductSummary từ entity cache / source
~~~

Giảm nhân bản field khi entity dùng lại nhiều nơi, nhưng membership và thứ tự **vẫn stale**; hydration thêm GET/batch và có thể dùng entity khác snapshot.

**C. Cache candidate set nhỏ rồi xử lý tại application**

~~~text
candidateKey -> [42,51,74,80,91,...]
sort/filter/page bounded candidate set in application
~~~

Hữu ích khi tập ứng viên nhỏ, đầy đủ và nhiều view dùng chung, nhưng nguy hiểm nếu chỉ lấy top-100 ứng viên rồi thực hiện filter/sort như thể đó là toàn bộ dataset.

| Tiêu chí | Nguyên trang | Ordered IDs | Candidate set |
| --- | --- | --- | --- |
| Network calls khi HIT | Ít | Có thể nhiều | Tùy thuật toán |
| Memory/payload | Lớn hơn | Nhỏ hơn | Có thể rất lớn |
| Stale membership/order | Có | Có | Có nếu tập thiếu |
| Dễ consistent snapshot | Cần thiết kế | Khó nếu hydrate khác phiên bản | Cần thiết kế |
| Phù hợp | Hot public page | Data reuse theo ID | Candidate bounded và logic rõ |

**Không có cấu trúc nào tự giải quyết invalidation**. Lựa chọn theo reuse, payload size, nguồn, yêu cầu snapshot và p95/p99 đo được.

## 5. Hợp đồng cache trang danh sách

~~~yaml
# Bản mô tả nghiệp vụ, không phải cấu hình Spring chạy trực tiếp.
useCase: published-product-search
authority: published-catalog-index-and-database
shareScope: PUBLIC_BY_MARKET_AND_LOCALE
identity:
  - market
  - visibilityScope
  - normalizedFilters
  - orderedSort
  - pageMode
  - pageIndexOrCursor
  - pageSize
  - locale
  - projectionVersion
  - searchPolicyVersion
freshness:
  maxStaleness: business-agreed
  ttl: bounded
  invalidation: publish-event-or-generation
result:
  items: immutable-page-DTO
  metadata: count-and-sourceGeneration
failure:
  cacheUnavailable: bounded-source-fallback
metrics:
  - cache-hit-miss
  - source-qps
  - api-p99
  - stale-read
~~~

TTL **không phải** cam kết dữ liệu cũ tối đa bằng TTL: DB commit → index refresh → Redis fill → Caffeine L1 → CDN có thể tạo các khoảng trễ và lần “làm mới tuổi” riêng. Hợp đồng độ mới phải tính từ **business event/commit** đến khi các đường đọc không còn phục vụ giá trị cũ.

## 6. Cache key đại diện cho membership, thứ tự, trang và quyền

Một key logic:

~~~text
list:v4:
  market=VN
  visibility=PUBLIC_PUBLISHED
  locale=vi-VN
  indexGeneration=g27
  filter=status:ACTIVE,category:office,price:[100,400]
  sort=price:ASC,id:ASC
  mode=OFFSET
  page=0
  size=20
~~~

Có thể lưu dạng digest:

~~~text
catalog:list:v4:sha256:<digest-of-canonical-query>
~~~

Nhưng hash không sửa thiếu chiều. Đầu vào canonical phải chứa **mọi yếu tố có thể đổi kết quả**:

| Chiều | Lỗi nếu bỏ |
| --- | --- |
| Tenant/market | Trộn dataset, lộ dữ liệu |
| Visibility/ACL policy | Trả data người dùng không được xem |
| Filter normalized | Sai membership |
| Sort direction/priority/tie-breaker | Sai thứ tự/trang |
| Page/cursor + size | Sai slice |
| Locale/collation | Sai ngôn ngữ/thứ tự |
| Projection/schema | Sai value type |
| Index/ranking version | Reuse ranking cũ |
| As-of/time bucket | Query `last24h` đổi nghĩa theo thời gian |

Hợp nhất hai URL raw khác thứ tự tham số **chỉ khi** query engine xem chúng tương đương. Không hợp nhất `price ASC` với `price DESC` hoặc page 0 và page 1. Hash không phải mã hóa; không log raw keyword, PII, token/permissions.

## 7. Normalize filter và sort theo cùng hợp đồng nguồn

~~~http
GET /products?status=active&category=office&size=20
GET /products?category=office&size=20&status=ACTIVE
~~~

Nếu enum status là case-insensitive, hai request có thể tạo cùng `NormalizedSearch`. Nhưng:

- List status `IN(A,B)` có thể sort/deduplicate khi là tập OR; một **danh sách priority** không được sort.
- `minPrice=0` không luôn như không có filter, nhất là khi SQL `price IS NULL`.
- `10.0` và `10.00` có thể tương đương khi `BigDecimal` cùng currency; USD và VND thì không.
- Trim/lowercase keyword, bỏ dấu tiếng Việt hoặc synonym chỉ khi search analyzer có semantics đó.
- `day=2026-12-05` theo Asia/Ho_Chi_Minh khác cùng local day theo UTC.
- Default page/sort thay đổi theo API version phải đổi `queryPolicyVersion`.
- Sort giữ **thứ tự ưu tiên** các trường, hướng ASC/DESC, collation và NULLS FIRST/LAST.

**Repository và key factory phải dùng cùng DTO đã validate**, không mỗi bên normalize một kiểu. ACL scope lấy từ security context, không lấy role tự khai của client.

## 8. Stable sort là điều kiện cần cho pagination

~~~sql
-- Thiếu tie-breaker; các sản phẩm đồng giá không có thứ tự ổn định.
SELECT id, price FROM products
WHERE category_id = :category
ORDER BY price ASC
LIMIT 20 OFFSET 20;

-- Có total order trong một snapshot nếu id là duy nhất.
SELECT id, price FROM products
WHERE category_id = :category
ORDER BY price ASC, id ASC
LIMIT 20 OFFSET 20;
~~~

Key phải giữ `sort=price ASC,id ASC`. Không tự sắp xếp danh sách sort fields theo alphabet vì `price,name` khác `name,price`.

Tie-breaker **không** đóng băng database. Nếu sản phẩm mới được chèn vào đầu danh sách giữa hai request, trang 0 cached từ T0 và trang 1 lấy tại T1 có thể chứa duplicate/missing ID.

## 9. Offset và cursor phục vụ hai hợp đồng khác nhau

**Offset pagination:**

~~~http
GET /products?sort=createdAt,desc&page=0&size=20
GET /products?sort=createdAt,desc&page=1&size=20
~~~

Page index và size phải có trong key. Giới hạn `size`, `offset` sâu; nhiều page hiếm gặp có hit rate thấp và tạo quá nhiều entries.

**Cursor/keyset pagination:**

~~~http
GET /products?sort=createdAt,desc&limit=20
GET /products?sort=createdAt,desc&limit=20&cursor=OPAQUE_TOKEN
~~~

Cursor gắn vị trí trong total order như `(createdAt,id)`, query fingerprint, tenant/ACL, expiry và có thể generation/snapshot. Token cần kiểm tra tính toàn vẹn, không chỉ base64 decode rồi tin.

| Tiêu chí | Offset | Cursor |
| --- | --- | --- |
| Jump tới page N | Dễ | Thường khó |
| Deep page | Có thể đắt | Thường tốt hơn với index |
| Insert ở đầu danh sách | Dễ trùng/bỏ sót | Giảm một số lỗi, không tạo snapshot |
| Cache reuse | Hot page 0 dễ dùng lại | Cursor khác có thể tạo rất nhiều key |
| Export đầy đủ | Cần snapshot nếu hứa không trùng/thiếu | Vẫn cần snapshot nếu dữ liệu đổi |

Cache result không tự bảo đảm snapshot-consistent pagination. Nếu nghiệp vụ yêu cầu xuất đầy đủ không trùng, cần snapshot token/index generation hoặc transaction snapshot thật, không chỉ cache page.

## 10. Relevance search: ranking là dữ liệu có phiên bản

~~~http
GET /search?q=caffeine+cache&sort=relevance&page=0&size=20
~~~

Ranking có thể đổi vì analyzer, index refresh, synonym, boosting, click/popularity, relevance model, experiment bucket, locale và cá nhân hóa. **Không có product row update vẫn có thể có result/order mới.**

Key thường cần `searchPolicyVersion`, `indexGeneration`, market/locale và bucket/ranking version khi ảnh hưởng kết quả. Với search phụ thuộc real-time trends:

1. Cache theo **time bucket** có version hoặc as-of rõ.
2. Cache candidate IDs rồi tính score mới trong phạm vi bounded.
3. TTL rất ngắn/admission chỉ cho hot queries.
4. Không cache personalized ranking có cardinality quá lớn.
5. Precompute top-N theo batch với mốc publish nguyên tử.

**Response còn TTL không chứng minh kết quả relevance mới nhất** khi index refresh bị trễ.

## 11. Facets, count và page items không cùng một khóa

~~~json
{
  "items":[{"id":42,"name":"Bàn"},{"id":51,"name":"Ghế"}],
  "page":0,
  "size":2,
  "totalElements":857,
  "facets":{"category":{"office":220,"books":180}},
  "indexGeneration":27
}
~~~

Có thể tách:

~~~text
catalog:list:v4:<hash(scope+filter+sort+page+size+generation)>
catalog:count:v3:<hash(scope+filter+generation)>
catalog:facets:v4:<hash(scope+facetPolicy+facetFilters+generation)>
~~~

Count không cần sort/page **khi nó chỉ đếm membership**; facet phải nêu rõ tính trước/sau các filter nào. Nếu items từ index g28 mà count từ g27, response có thể không nhất quán; UI discovery có thể chấp nhận count xấp xỉ, còn báo cáo kế toán thì không.

**Giá trị cache phải khớp hợp đồng query:** đừng trả `totalPages` từ size 20 cho một key size 50, hay cache facet của role editor dùng lại cho public user.

## 12. Scope quyền: cùng URL không đồng nghĩa cùng kết quả

~~~http
GET /me/orders?status=PAID&page=0
GET /admin/products?status=DRAFT&page=0
~~~

Shared cache chỉ theo URL có nguy cơ lộ dữ liệu. Cần tenant, user/row-level visibility policy hoặc bỏ cache ở lớp dùng chung. Nếu role/editor có quyền xem hai tập dữ liệu khác nhau, chỉ ghi `role=EDITOR` vào key có thể chưa đủ.

Lựa chọn:

- Cache **public published results** theo market/locale và kiểm tra truy cập phù hợp.
- Dùng scoped key theo permission fingerprint đáng tin với TTL ngắn và invalidation khi quyền đổi.
- Dùng private per-user cache khi lợi ích thực và có capacity budget.
- Bypass cache cho query quá nhạy hoặc thay đổi quyền nhanh.

Kể cả khi key có scope, **authorization vẫn phải thực hiện trước HIT**. Đừng tin `tenantId` từ query param là quyền truy cập. Các search keywords có thể nhạy cảm; tránh lưu raw keyword vào Redis key, log và metric label.

## 13. Chọn contract giữa những trang theo nhiều thời điểm

Timeline:

~~~text
T0: Page 0 ở generation g27 được cache: IDs 100..81.
T1: Insert ID 101 ở đầu danh sách.
T2: Page 1 trên generation g28: IDs 81..62.
T3: Caller thấy ID 81 hai lần khi duyệt liên tục.
~~~

Ba hợp đồng có mức chi phí khác nhau:

| Hợp đồng | Thiết kế | Đánh đổi |
| --- | --- | --- |
| Best-effort browsing | Các trang độc lập + TTL + stable sort | Có duplicate/skip khi dữ liệu đổi |
| Snapshot per session | Index generation/as-of trong cursor/key | Cần giữ snapshot/generation |
| Complete export/audit | Đọc nguồn snapshot/transaction phù hợp | Tốn lưu giữ và điều phối |

**Không hứa “không bao giờ lặp hàng” chỉ vì thêm `id` tie-breaker.** Nó tạo total order ở một snapshot, không khóa dữ liệu giữa nhiều HTTP requests.

## 14. Cache các trang có khả năng tái sử dụng, không phải mọi trang

Giả sử traffic minh họa:

~~~text
category=office, sort=popular, page=0  -> 40000 requests/day
category=office, sort=popular, page=1  -> 12000 requests/day
category=office, sort=popular, page=60 -> 7 requests/day
~~~

Trang 60 có thể được query đắt, nhưng nếu trong TTL không có request thứ hai, entry chỉ chiếm chỗ và đẩy hot data ra khỏi cache. Admission policy nên cân nhắc **tần suất query**, page depth, payload size, tính chia sẻ, chi phí truy vấn nguồn và độ cũ chấp nhận.

Một số điều kiện ban đầu:

- Cache page 0–N cho phổ biến, hot queries có khả năng reuse.
- Validate filters, size, offset trước cache lookup.
- Bypass deep/random/cá nhân hóa queries khi cardinality cao.
- Đặt max payload/entry weight, giới hạn số query keys.
- Cache count/facets tách biệt khi được reuse nhiều trang.
- Đo chứ không áp một ngưỡng pageDepth cứng cho mọi sản phẩm.

Cache **đúng logic** vẫn có thể **sai về kinh tế** nếu mỗi request tạo một fingerprint mới và hit rate gần 0.

## 15. Value của trang cần bất biến và có metadata

~~~java
public record ProductSummary(
        long id,
        String name,
        long priceMinorUnits,
        long entityVersion) {}

public record CachedPage<T>(
        List<T> items,
        int pageIndex,
        int pageSize,
        long totalElements,
        long indexGeneration,
        Instant generatedAt) {
    public CachedPage {
        items = List.copyOf(items);
    }
}
~~~

`List.copyOf` bảo vệ list khỏi sửa trực tiếp; item cũng nên immutable để Caffeine không trả object bị mutate tại chỗ. Redis cần serializer/schema version tương thích. Có thể thêm `queryPolicyVersion`, `nextCursor` và source watermark khi contract cần.

`generatedAt` là metadata nghiệp vụ/application, **không tự tương đương HTTP `Age`**. Nếu count/facets dùng snapshot khác items thì cần nêu rõ hoặc bảo vệ sự đồng bộ.

## 16. TTL, empty page và độ mới nhiều tầng

| Loại result | TTL thử nghiệm minh họa | Bảo vệ bổ sung |
| --- | --- | --- |
| Public category page ít đổi | 60–180 s | Publish event/generation |
| Hot search page | 30–90 s | Index generation/ranking policy |
| Trending theo 5 phút | Đến cuối bucket hoặc ngắn hơn | Time bucket trong key |
| Autocomplete hot prefix | 10–30 s | Admission và giới hạn key |
| Empty legitimate result | 10–30 s | Invalidation khi tạo sản phẩm |
| Đơn hàng cá nhân | Có thể bypass | ACL và after-commit |
| Tồn kho khi checkout | Không cache để chốt | Transaction nguồn |

Đây là **số giả định để thí nghiệm**, không phải SLO mặc định. Một index lag 90 giây và query cache TTL 30 giây vẫn có thể phục vụ dữ liệu đã cũ hơn 30 giây tính từ DB commit. Caffeine, Redis và CDN có các thời hạn độc lập.

**Empty page không phải error:** query trả 0 items hợp lệ có thể cache TTL ngắn. DB timeout, index unavailable, permission denied hoặc HTTP 503 **không được cache thành danh sách rỗng**.

**TTL jitter** giúp nhiều keys không hết hạn đồng thời, nhưng không ngăn một hot key bị 100 caller đồng loạt MISS. Chống stampede cần cơ chế khác.

## 17. Invalidation theo entity, category và generation

Một thay đổi sản phẩm có thể ảnh hưởng hàng trăm query combinations. Có ba nhóm chiến lược:

| Chiến lược | Nguyên lý | Thích hợp | Đánh đổi |
| --- | --- | --- | --- |
| TTL-only | Để entry tự hết freshness | Danh sách ít nhạy, thay đổi thường xuyên | Stale cho tới TTL |
| Invalidate theo scope | Bump category/tenant index version hoặc xóa cache subset | Các query có phạm vi rõ | Cần nhận diện mọi phạm vi bị ảnh hưởng |
| Dataset/index generation | Reader dùng generation mới trong key | Nhiều filter/ranking, publish theo batch | Tăng cache churn, quản lý version và snapshot |

Ví dụ namespace generation:

~~~text
catalog-search:g27:<hash-of-normalized-query>
catalog-search:g28:<hash-of-normalized-query>
~~~

Lúc dữ liệu sản phẩm đã được publish và index ở g28 sẵn sàng, reader mới dùng `g28`. Những key g27 có thể còn tồn tại nhưng không được dùng bởi reader g28; TTL/eviction sau đó thu hồi dung lượng.

~~~mermaid
sequenceDiagram
    participant W as Catalog writer
    participant DB as Database
    participant I as Search index
    participant G as Generation registry
    participant R as Redis
    participant Q as Search reader
    W->>DB: COMMIT product version 8
    W->>I: Publish/reindex product
    I-->>W: Index generation g28 queryable
    W->>G: Publish activeGeneration=g28
    Q->>G: Read activeGeneration g28
    Q->>R: GET key(g28, query)
    R-->>Q: MISS
    Q->>I: Query generation g28
    Q->>R: SET key(g28, result)
~~~

**Điểm quan trọng:** không bump active generation *trước khi index đã có dữ liệu g28* rồi cache kết quả search g27 dưới key g28. Registry/generation phải có semantics đủ bền và nhất quán; đặt nó chỉ trong một Redis key replication bất đồng bộ không tự bảo đảm version không quay lùi sau failover.

Bump generation toàn tenant mỗi lần đổi một product có thể làm mất hit rate. Có thể chọn generation theo category/collection/snapshot hoặc TTL theo loại query; tradeoff phải được đo, tránh biến cache thành tải nguồn liên tục.

## 18. After-commit không giải quyết mọi race khi search index bất đồng bộ

Một flow thường có:

~~~text
T0  DB transaction COMMIT product v8.
T1  App gửi event product.updated(v8).
T2  Redis invalidation by ID.
T3  Search index vẫn chứa v7 vì consumer chưa chạy.
T4  Cache list MISS, query index -> v7.
T5  Cache list được fill lại bằng v7.
T6  Index mới cập nhật v8.
~~~

Đó là trường hợp **invalidate quá sớm so với index publish**. Giải pháp tùy hợp đồng:

1. Nếu chấp nhận eventual consistency, dùng TTL ngắn và đo index lag/source freshness window.
2. Nếu cần list phản ánh publish mới nhất, chỉ cho phép **cache fill từ một index generation đã được công bố là sẵn sàng**.
3. Với use case cần read-your-writes, đọc nguồn có thẩm quyền, search index có minimum watermark hoặc tạm bypass cache cho người vừa update.
4. Ghi event qua **transactional outbox** để không mất yêu cầu cập nhật khi process crash sau DB commit; consumer idempotent, có retry/reconciliation.
5. Tách “DB committed” và “search published” thành **hai mốc vận hành khác nhau**; không gọi publish thành công khi index chưa queryable.

Một `@TransactionalEventListener(phase=AFTER_COMMIT)` giúp không xử lý trước commit, nhưng event chỉ trong memory không có đảm bảo delivery bền. Outbox giúp durability của ý định đồng bộ, **không tự tạo transaction nguyên tử** giữa DB, index, Redis và CDN.

## 19. Late loader và dữ liệu cũ sống lại sau eviction

Cache-aside có race cơ bản:

~~~mermaid
sequenceDiagram
    participant A as Reader A
    participant D as Source/index
    participant C as Redis
    participant B as Writer B
    A->>C: GET queryKey
    C-->>A: MISS
    A->>D: SELECT page at g27
    D-->>A: Page g27
    Note over A: Bị pause trước cache fill
    B->>D: Publish generation g28
    B->>C: Evict queryKey
    A->>C: SET queryKey=Page g27
    Note over C: g27 được ghi lại sau invalidation
~~~

Nếu key **không chứa generation**, stale result có thể sống lại sau DELETE. Khi key có `generation`:

~~~text
A cache fill -> key(g27, query)
B new reads  -> key(g28, query)
~~~

A không ghi đè key g28. Nhưng cần lưu ý:

- Generation phải được capture **trước khi query và trước khi tạo key**, không lấy một version mới ở lúc PUT mà value vẫn là g27.
- Nếu muốn đảm bảo readers không nhận stale sau khi g28 publish, chúng phải đọc được active generation mới hoặc kiểm tra minimum version.
- Nếu dùng conditional publish theo `sourceVersion`, so sánh và ghi phải **nguyên tử tại nơi nhận**, ví dụ optimistic CAS hoặc Lua trên đúng Redis key/slot; thêm field version trong JSON mà không kiểm tra khi PUT là vô ích.
- Với list key, điều kiện chỉ theo `productVersion` có thể không đủ: một list phụ thuộc nhiều product/index operations. **Dataset/index generation** thường thích hợp hơn một entity version riêng.
- Redis failover có thể khiến write/cache generation metadata chưa replicate bị mất; thiết kế bảo đảm chính phải dựa trên nguồn generation có thẩm quyền.

Cache key là một phần của giao thức nhất quán, không chỉ là chuỗi hash đẹp.

## 20. Thiết kế Spring Cache với admission policy

Giả sử đã có `NormalizedSearch` bất biến, chứa scope đã được xác thực, filter, sort, page, size, locale và generation. Định nghĩa một điều kiện chỉ cache các query phù hợp:

~~~java
public record NormalizedSearch(
        String tenantId,
        String visibilityScope,
        String locale,
        String queryPolicyVersion,
        long activeIndexGeneration,
        String canonicalFilter,
        String canonicalSort,
        int pageIndex,
        int pageSize,
        boolean personalized) {

    public boolean cacheEligible() {
        return !personalized
                && visibilityScope.equals("PUBLIC_PUBLISHED")
                && pageIndex >= 0
                && pageIndex <= 3
                && pageSize > 0
                && pageSize <= 50;
    }
}
~~~

Ví dụ một service:

~~~java
@Service
public class ProductSearchService {
    private final SearchRepository searchRepository;

    public ProductSearchService(
            SearchRepository searchRepository) {
        this.searchRepository = searchRepository;
    }

    @Cacheable(
        cacheNames = "catalogSearchPage",
        cacheManager = "redisCacheManager",
        key = "@searchKeyFactory.key(#p0)",
        condition = "#p0.cacheEligible()",
        unless = "#result == null"
    )
    public CachedPage<ProductSummary> search(
            NormalizedSearch query) {
        return searchRepository.execute(query);
    }
}
~~~

`SearchRepository`, `searchKeyFactory` và `CachedPage` là các kiểu/bean minh họa. `condition` được đánh giá trước khi cache operation, nên dùng argument đã có; `unless` kiểm tra kết quả sau method. Nếu một query không đủ điều kiện cache, method vẫn chạy và phải truy vấn nguồn với **rate limit và quyền** phù hợp.

**Không để một biến `personalized=false` do client tự khai quyết định authorization.** Scope phải có từ security context hoặc chính sách server. Key factory phải dùng **cùng NormalizedSearch** mà repository dùng, và include mọi yếu tố ảnh hưởng result.

### Cấu hình TTL nằm ở CacheManager, không nằm ở @Cacheable

~~~java
RedisCacheConfiguration pagePolicy =
        RedisCacheConfiguration.defaultCacheConfig()
                .entryTtl(Duration.ofSeconds(45))
                .disableCachingNullValues();

RedisCacheManager manager =
        RedisCacheManager.builder(redisConnectionFactory)
                .cacheDefaults(pagePolicy)
                .withInitialCacheConfigurations(
                        Map.of("catalogSearchPage", pagePolicy))
                .build();
~~~

Ví dụ cần imports và serializer/prefix/connection factory tương ứng phiên bản Spring Data Redis. **TTL 45 giây là số giả định**; phải cấu hình theo freshness/traffic thực.

Nếu có nhiều CacheManager, chỉ định manager/resolver rõ ràng. `CompositeCacheManager` không mặc định tạo pipeline Caffeine L1 → Redis L2.

## 21. Key canonical có version và fingerprint ổn định

Một key factory có thể tạo:

~~~text
catalog-search:v4:<HMAC-or-SHA256-of-canonical-query>
~~~

Canonical input:

~~~json
{
  "schema":"qkey-v4",
  "queryPolicy":"catalog-rank-v7",
  "tenant":"t7",
  "scope":"PUBLIC_PUBLISHED",
  "locale":"vi-VN",
  "indexGeneration":28,
  "filters":{"category":"office","statuses":["ACTIVE"]},
  "sort":[{"field":"price","direction":"ASC"},{"field":"id","direction":"ASC"}],
  "paging":{"type":"OFFSET","page":0,"size":20},
  "projection":"product-summary-v3"
}
~~~

Một Java key factory có thể serialize bằng Jackson trên **cấu trúc có field order cố định** và tính SHA-256:

~~~java
public final class SearchKeyFactory {
    private final ObjectMapper mapper;

    public SearchKeyFactory(ObjectMapper mapper) {
        this.mapper = mapper;
    }

    public String key(NormalizedSearch q) {
        Map<String, Object> canonical = new LinkedHashMap<>();
        canonical.put("schema", "qkey-v4");
        canonical.put("tenant", q.tenantId());
        canonical.put("scope", q.visibilityScope());
        canonical.put("locale", q.locale());
        canonical.put("policy", q.queryPolicyVersion());
        canonical.put("generation", q.activeIndexGeneration());
        canonical.put("filter", q.canonicalFilter());
        canonical.put("sort", q.canonicalSort());
        canonical.put("page", q.pageIndex());
        canonical.put("size", q.pageSize());

        try {
            byte[] bytes = mapper.writeValueAsBytes(canonical);
            byte[] digest = MessageDigest
                    .getInstance("SHA-256").digest(bytes);
            return "catalog-search:v4:" +
                    HexFormat.of().formatHex(digest);
        } catch (JsonProcessingException |
                 NoSuchAlgorithmException e) {
            throw new IllegalStateException("Key encoding failed", e);
        }
    }
}
~~~

Đoạn code là minh họa với imports Java/Jackson và một `ObjectMapper` có cấu hình serialization ổn định; không chạy lệnh hay đọc file dự án khác. `NormalizedSearch` phải chứa đủ các chiều cần thiết hoặc key factory phải nhận thêm metadata đã được xác thực. Đặc biệt, `canonicalFilter`/`canonicalSort` không được là raw URL string và không được phụ thuộc vào `Map.toString()` tùy thứ tự.

**SHA-256 không mã hóa dữ liệu**; với truy vấn dễ đoán có nguy cơ brute-force tìm raw keyword. HMAC với secret quản lý an toàn có thể phù hợp hơn nếu threat model cần che thông tin key. Dù dùng hash nào, thiếu scope/page/generation vẫn gây cache collision về **ngữ nghĩa**.

## 22. Những giới hạn của Caffeine L1 và Redis L2

~~~mermaid
flowchart TD
    U["HTTP request"] --> L["Caffeine L1: từng JVM"]
    L -->|"MISS"| R[("Redis L2: chia sẻ")]
    R -->|"MISS"| I[("Search index / Database")]
    I -->|"Page + generation"| R
    R -->|"Promote hot result"| L
~~~

Một canonical key có thể dùng ở hai tầng, nhưng **hai TTL không tự phối hợp**:

- L1 giữ một object cũ sau khi L2 DEL vì JVM khác đã update.
- L2 bản cũ do replication lag/failover có thể được promote lên L1 khi L1 MISS.
- Nạp một page 50 items tạo heap overhead; mỗi JVM nhân bộ hot set.
- `CaffeineCacheManager` và `RedisCacheManager` cùng tồn tại không tạo tự động multi-tier read-through; cần adapter/service rõ.
- Khi CDN HTTP còn HIT, request có thể không tới Spring để đọc L1/L2, nên purge CDN và invalidation server-side là hai việc khác nhau.
- Cache objects từ Redis serialize/deserialize khác Caffeine giữ Java reference; nên giữ DTO bất biến và serializer có version.

Chỉ thêm L1 nếu đo được hit rate **có điều kiện trên traffic đến JVM**, Redis QPS giảm, p99 tốt hơn và heap/GC vẫn trong ngân sách.

## 23. Cache stampede trên hot search query

Một query phổ biến:

~~~http
GET /search?q=spring+boot&category=books&page=0&size=20
~~~

Khi cache entry hết TTL, 100 caller đồng thời MISS, có thể tạo 100 lần truy vấn search index. Đây là **cache stampede** dù key canonical đúng.

Hướng xử lý:

1. **Local single-flight** theo key trong từng JVM: Caffeine `cache.get(key, loader)` hoặc `@Cacheable(sync=true)` với provider hỗ trợ và giới hạn Spring phù hợp.
2. **Redis shared cache** giúp các JVM dùng chung entry, nhưng concurrent misses vẫn có thể chạy source nhiều lần.
3. **Distributed coordination** khi số liệu duplicate loads cho thấy cần, với lease TTL, token-safe release và version fencing cho late writer khi nghiệp vụ nhạy.
4. **TTL jitter** phân tán nhiều keys đồng thời hết hạn, không gom 100 caller trên cùng một key.
5. **Rate limiter/bulkhead** để ngăn search index/DB quá tải khi Redis outage hoặc cold start.
6. **Prewarm hot queries** có điều phối thay vì mỗi JVM cùng warm toàn bộ danh sách.
7. **Stale-while-revalidate** chỉ với dữ liệu cho phép stale; vẫn cần ngân sách độ cũ cuối-cuối.

`@Cacheable(sync=true)` không mặc định tạo distributed lock trên 8 JVM, và nhiều `@Cacheable` cùng một `@Caching` có những hạn chế khi bật `sync`. Đừng dùng một global mutex khóa mọi query khác nhau.

## 24. Chi phí cardinality: filter × sort × page × tenant

Giả sử số biến thể khả dĩ trong thời gian TTL:

| Chiều | Số biến thể |
| --- | ---: |
| Category | 10 |
| Status groups | 4 |
| Sort modes | 3 |
| Pages | 30 |
| Page sizes | 2 |
| Tenant/market cohorts | 20 |

Số tổ hợp lý thuyết:

\[
K = 10\times4\times3\times30\times2\times20=144{,}000\ \text{keys}.
\]

Nếu mỗi page payload trung bình **8 KiB**, chỉ phần payload:

\[
144{,}000\times8\ \mathrm{KiB}
=1{,}152{,}000\ \mathrm{KiB}
\approx1.10\ \mathrm{GiB}.
\]

Đây là **upper bound minh họa** nếu mọi tổ hợp đều được gọi và tồn tại đồng thời, không phải số đo production. Chưa tính Redis key/allocator/serialization/replication overhead và heap/GC Caffeine. Dữ liệu truy cập thường lệch Zipf: một ít query hot, phần lớn long tail ít tái sử dụng.

**Các đòn bẩy:** admission chỉ với hot/early pages, giới hạn size/offset/filter, TTL ngắn cho long tail, maximumSize/maximumWeight, Redis maxmemory + eviction policy, tránh cache bản cá nhân hóa ít reuse, và không log từng query fingerprint làm metric label.

## 25. Đo hiệu quả và tính đúng đắn của cache danh sách

| Metric | Câu hỏi | Phân đoạn hữu ích |
| --- | --- | --- |
| Cache hit/miss | Có thật sự reuse pages? | Page depth, query family |
| Distinct query fingerprints | Có bao nhiêu result variants? | Filter bucket, market |
| Raw-to-canonical ratio | Normalization giảm key trùng nghĩa? | Policy version |
| Source QPS | Có giảm truy vấn DB/index? | Query template/endpoint |
| API p50/p95/p99 | Có giảm tail latency? | HIT/MISS/fallback |
| Cache fill size/latency | Value có quá nặng? | Page size/content type |
| Redis used_memory/evicted_keys | Có churn trước TTL? | Namespace/node |
| Caffeine size/heap/GC | L1 có thật sự đáng chi phí? | JVM/cache name |
| Index publish lag | DB commit đến index queryable bao lâu? | Dataset/region |
| Cache invalidation lag | Publish đến khi không còn stale bao lâu? | Scope/generation |
| Cross-page duplicates | Hợp đồng paging có bị vi phạm? | Offset/cursor/snapshot |
| Version mismatch | Item/count/facets có lệch generation? | Query family |
| Authorization isolation | Có trả cache nhầm scope? | Security tests |
| Stampede/source amplification | Một MISS tạo bao nhiêu loader? | Hot query bucket |

Không dùng raw keyword, user/tenant ID có cardinality cao, token hoặc từng digest làm metric label. Dùng sampling/tracing có kiểm soát và metric theo nhóm query, policy, cache/backend.

Một phép tính minh họa: với 10.000 search requests/s, hit rate `h=0.8`, khoảng 2.000 source queries/s **nếu mỗi MISS tạo một source query và không có load amplification**. Khi lỗi Redis, số source queries thực có thể tăng lên gần 10.000/s hoặc hơn do retry; do đó chỉ hit rate không đủ để đặt source capacity.

## 26. Test cache key và nội dung phải đi cùng nhau

Bộ kiểm thử:

| Tình huống | Hai truy vấn | Kỳ vọng |
| --- | --- | --- |
| Thứ tự URL params đổi | status trước category vs sau | Cùng key nếu semantics giống |
| OR-list đổi thứ tự | [ACTIVE,DRAFT] vs [DRAFT,ACTIVE] | Cùng key nếu là set |
| Sort đổi hướng | price ASC vs DESC | Khác key |
| Sort đổi ưu tiên | price,name vs name,price | Khác key |
| Page đổi | page 0 vs 1 | Khác key |
| Size đổi | size 20 vs 50 | Khác key |
| Tenant/visibility khác | t7-public vs t7-editor | Khác key |
| Locale khác | vi-VN vs en-US | Khác khi representation đổi |
| Ranking policy khác | rank-v6 vs rank-v7 | Khác key |
| Generation khác | g27 vs g28 | Khác key |
| Invalid input | size 10000, sort field không hợp lệ | Reject trước cache lookup |
| Empty valid result | Query thành công, 0 item | Cache được với TTL ngắn theo policy |
| Source timeout | DB/search lỗi | Không lưu empty result giả |

Thêm **query equivalence oracle test**: với dataset kiểm soát, thực thi hai raw queries được normalizer gộp và so **items, thứ tự, count và page metadata**. Unit test chỉ assert hai hashes giống nhau không chứng minh nguồn cũng cho cùng kết quả.

Cần có integration test với Redis serialization thật, Caffeine heap per JVM, các trường `sourceGeneration` và có Spring proxy để `@Cacheable` thực sự intercept. Kiểm tra self-invocation vì `this.search(...)` trong cùng bean ở proxy mode có thể bỏ qua caching advice.

## 27. Kiểm thử mutation, failover và race

1. **Đổi giá:** product chuyển từ page 0 sang page 1; kiểm tra scope invalidation/generation thay đổi đúng.
2. **Insert/new document:** một item mới nằm trong query trước đây empty; entry âm phải hết TTL/invalidate.
3. **Category/status change:** cả các query cũ *và query mới có thể chứa item* được xử lý.
4. **Ranking policy rollout:** v6/v7 có key tách, không reuse kết quả cũ.
5. **Index lag:** DB v8 commit nhưng index còn g27; không cache g27 dưới generation g28 đã publish sớm.
6. **Late loader:** reader g27 pause trước PUT; writer publish g28; reader không được ghi đè namespace g28.
7. **Offset concurrent insert:** ghi nhận duplicate/missing được chấp nhận hay từ chối theo contract.
8. **Cursor tampering:** token sai scope/expiry hoặc query fingerprint phải bị reject.
9. **Redis outage/failover:** MISS khác timeout; source QPS được giới hạn, cache version không quay về cũ vượt SLA.
10. **Multi-JVM:** L1 B có thể stale khi A xóa Redis; kiểm tra fanout/TTL/reconciliation.
11. **Cache stampede:** 100 caller cùng query, đo duplicate loads và hiệu quả single-flight.
12. **Cardinality attack:** nhiều page/filters ngẫu nhiên không được chiếm hết memory.
13. **Partial failure:** evict một cache thành công, cache khác timeout; kiểm tra retry/outbox và observability.
14. **Permission revoke:** query cache HIT không thể vượt qua kiểm tra scope mới.

Dùng **barrier/latch/fake clock** để chủ động tái hiện race thay vì sleep ngẫu nhiên. Với production-like testing, đo cả p99 và source QPS trong/ sau lỗi, không chỉ assert response status 200.

## 28. Case study: catalog SaaS có tìm kiếm, danh sách và gợi ý

Một ứng dụng bán hàng vận hành **8 Spring Boot replicas**, Redis shared cache và Caffeine local cache cho một số cấu hình. Catalog có 100.000 sản phẩm, nhiều tenant/market, hai search modes: browse by category và full-text. Database là nguồn có thẩm quyền; search index được cập nhật bất đồng bộ sau publish.

Các use cases:

~~~text
GET /public/products?category=office&sort=popular&page=0&size=20
GET /public/search?q=ban+hoc&sort=relevance&page=0&size=20
GET /public/search?q=ban+hoc&sort=price,asc&page=1&size=20
GET /me/favorites?page=0
POST /admin/products/42/publish
POST /checkout/hold-inventory
~~~

**Yêu cầu nghiệp vụ minh họa:**

- Browse/search công khai có thể chấp nhận kết quả cũ ngắn hạn, nhưng không lộ sản phẩm chưa publish.
- Mọi request có cùng market, locale, visibility, filter, sort và page phải có khả năng reuse kết quả.
- Khách đọc hai trang liên tiếp **có thể** thấy chút biến động vì catalog không đóng băng, trừ chế độ export có snapshot riêng.
- Publish product phải có một ranh giới rõ giữa DB commit và **search index đã queryable**, rồi mới công bố generation tương ứng.
- Page cá nhân hóa (favorites) không được đưa vào Redis shared key công khai.
- Checkout không dùng kết quả cache để quyết định giữ hàng.

**Thiết kế đề xuất:**

1. Định nghĩa `NormalizedSearch` sau parse/validation/authorization; repository và cache key đều dùng nó.
2. Cache `catalogSearchPage` ở Redis với TTL thử nghiệm 45 giây; chỉ admit page 0–3, size ≤50 và những query không personalized.
3. Với hai query cùng nghĩa nhưng thứ tự URL parameters khác nhau, tạo cùng fingerprint. Với sort/page/tenant khác nhau, tạo fingerprint khác.
4. Page DTO gồm items, total, generation, generatedAt và projectionVersion; không để DTO mutable gây side effect.
5. Gắn `searchPolicyVersion` khi đổi synonym, ranking và default sort.
6. Sau DB publish, ghi outbox event; indexer cập nhật rồi xác nhận generation g28 queryable trước khi cập nhật active generation.
7. Reader lấy g28 từ registry có nguồn đáng tin; g27 key không được chọn cho request yêu cầu generation g28.
8. Nếu cache Redis unavailable, gọi search index với giới hạn concurrency/QPS, không trả empty giả; endpoint ưu tiên correctness có thể trả lỗi có kiểm soát.
9. Caffeine local chỉ giữ feature configs và một tập hot data đã đo, không giữ mọi search pages trên 8 JVM.
10. Nếu CDN cache HTTP public page, chọn `Cache-Control`/ETag/`Vary` và purge theo publish policy; không mặc định TTL HTTP giống Redis.
11. Theo dõi hot query HIT/MISS, p99, source QPS, index lag, stale-read và memory/cache churn.
12. Kiểm thử role/tenant isolation, late loader, index refresh race, cache outage và publish burst.

### Một thay đổi xuyên các tầng

~~~mermaid
sequenceDiagram
    participant W as Admin publish
    participant DB as DB + outbox
    participant I as Search index
    participant G as Active generation
    participant R as Redis query cache
    participant CDN as CDN/browser
    W->>DB: COMMIT product version 8 + event
    DB->>I: Consumer index event v8
    I-->>G: Generation g28 queryable
    G->>G: Publish g28
    Note over R: Reader mới dùng key g28, không cần DEL từng key g27
    G-->>CDN: Purge/refresh signal nếu SLO yêu cầu
    CDN->>R: Request page thuộc g28
    R-->>CDN: MISS -> index -> result mới
~~~

Sơ đồ là **mô hình nghiệp vụ**, không phải lời hứa những hệ thống này nằm trong cùng một transaction. Outbox cần consumer idempotent, trạng thái retry/lag rõ; publish generation phải được quản lý theo logic có thẩm quyền, và CDN purge là một hệ thống phân tán khác có độ trễ.

**Kết quả cần chứng minh bằng số liệu:** khi cache HIT, giảm p95/p99 và index QPS; khi publish, stale window nằm trong SLA; khi lỗi Redis/index/CDN, không trả dữ liệu ngoài quyền, không làm nguồn quá tải.

## 29. Các anti-pattern của cache danh sách và tìm kiếm

| Anti-pattern | Hậu quả | Thay thế |
| --- | --- | --- |
| Cache mọi `GET` bằng URL thô | Trùng key vì thứ tự tham số, lọt scope | Canonical normalized query |
| Key chỉ chứa keyword | Sort/page/tenant có thể dùng chung sai | Filter+sort+page+scope+policy |
| Bỏ page size/cursor khỏi key | Sai slice, metadata | Key chứa mode và paging parameters |
| Thứ tự SQL không có tie-breaker | Trang khác nhau qua các lần thực thi | Total order có ID duy nhất |
| Cache raw search keyword trong Redis/log | Có thể lộ nội dung nhạy | Fingerprint, privacy controls |
| Hash làm cơ chế phân quyền | Người dùng có thể đọc nhầm data | Authorization và scoped key |
| Lưu full DTO trong mọi deep page | Memory/serialization tăng | Admission và lựa chọn IDs/DTO theo workload |
| Chỉ invalidate entry product-by-ID | Lists/count/facets vẫn stale | Generation hoặc invalidation graph |
| Xóa tất cả query keys mỗi update | Miss avalanche và scan/DEL tốn | Scope/generation/TTL có đo |
| Bump generation trước khi index mới queryable | Cache bản cũ vào namespace mới | Publish version sau index ready |
| Dựa vào TTL 30 s để hứa stale ≤30 s | Index/CDN/server cache có độ trễ riêng | End-to-end freshness SLO |
| Dùng 304/ETag dựa Redis stale | HTTP xác thực sai bản nghiệp vụ | Validator gắn representation/source version đúng |
| Cache timeout thành empty results | “Không có sản phẩm” giả | Cache error khác legitimate empty |
| `@Cacheable(sync=true)` coi là lock toàn cụm | Multi-JVM vẫn stampede | Source budget, coordination khi cần |
| Trả ordered IDs nhưng bỏ consistency | Hydrate value từ phiên bản khác | Snapshot/generation hoặc contract eventual |
| Tự hứa cursor luôn snapshot-consistent | Row update vẫn gây biến động | Snapshot token/DB isolation |
| Cache personalized ranking với public key | Rò rỉ/cross-user result | Private scoped key hoặc bypass |
| Chỉ đo HIT rate | Che lỗi stale/security/cost | Đo correctness, lag, p99, source QPS |

**Tối ưu sai thiết kế không thể được chữa bằng Redis mạnh hơn.** Một query cache key thiếu tenant hoặc ranking policy tạo lỗi logic ngay cả khi Redis vận hành hoàn hảo.

## 30. Checklist trước khi bật cache kết quả tìm kiếm

~~~yaml
# Phiếu kiểm tra kiến trúc, không phải file cấu hình production.
service: DATA_CACHING
chapter: Thiết kế nghiệp vụ
topic: Cache trang danh sách và kết quả tìm kiếm
purpose: reduce-latency-and-source-load-with-controlled-freshness
query:
  normalizedBy: shared-validator
  tenantScope: trusted
  acl: checked-before-cache-hit
  filter: canonical
  sort: deterministic-with-tie-breaker
  paging: offset-or-cursor-with-scope
  rankingVersion: explicit-if-needed
value:
  type: immutable-page-or-ordered-ids
  metadata: count-and-generation-if-needed
  projectionSchema: versioned
cache:
  admission: hot-public-bounded-pages
  backend: redis-shared-with-optional-caffeine-L1
  ttl: measured-and-bounded
  capacity: bounded-by-size-or-weight
freshness:
  source: authoritative
  indexLag: measured
  invalidation: after-publish-or-generation
  staleWriter: version-aware-protection
  cdn: separately-managed-if-present
resilience:
  sourceFallback: bounded
  cacheFailure: not-negative-result
  hotMiss: coalescing-and-backoff
observability:
  - cache-hit-miss
  - unique-key-count
  - source-qps
  - api-p95-p99
  - index-publish-lag
  - stale-read-and-acl-isolation
~~~

Đối chiếu thực tế:

1. **Đây là trang danh sách hay kết quả tìm kiếm?** Membership/ordering/ranking thay đổi theo yếu tố nào?
2. **Ai có quyền dùng chung kết quả?** Tenant, market, role, user-level permissions, locale, experiment bucket?
3. **Filter/sort/paging có được normalize trước key và source query không?** Hai bộ logic có thật sự tương đương?
4. **Có tie-breaker duy nhất không?** Nếu client đọc hai trang khác thời điểm, hợp đồng có cho phép trùng/thiếu?
5. **Page result gồm những gì?** Items, count, facets, nextCursor có cùng generation hay consistency policy?
6. **Nên cache nguyên DTO hay ordered IDs?** Chi phí GET/fanout/serialization và stale field thế nào?
7. **Những trang nào có đủ reuse để cache?** Có admission cho trang sâu/keyword hiếm/cá nhân hóa?
8. **TTL từ đâu?** Freshness budget có cộng index lag, Caffeine, Redis, CDN không?
9. **Sự kiện thay đổi nào phải invalidation?** Cả item vừa đi *ra* và *vào* một query list đã được tính?
10. **Generation publish khi nào?** Index mới đã queryable? Registry có thể quay lùi sau failover không?
11. **Loader bị pause có thể ghi lại kết quả cũ sau invalidation không?** Có versioned key/fencing?
12. **Một cache MISS tạo bao nhiêu source loads?** Có single-flight, limiter và warm-up điều phối?
13. **Khi Redis timeout có fallback budget không?** Có phân biệt empty legit với source error?
14. **Đã test nhiều JVM và quyền chưa?** Cache HIT có bỏ qua authorization không?
15. **Có đo chi phí và đúng đắn không?** p99, index QPS, memory, unique keys, stale read, lag?

## 31. Câu hỏi tự kiểm tra

1. Vì sao một cached page thường khó invalidation hơn product theo ID?
2. Khi product thay giá và rời page 0, vì sao dependency index chỉ ghi những trang đang chứa product vẫn có thể bỏ sót?
3. So sánh cache full page DTO và ordered IDs: điều gì tiết kiệm dung lượng nhưng tăng round trips?
4. Một candidate set chưa đầy đủ có thể dùng để tính trang chính xác cho mọi bộ lọc/sort không?
5. Vì sao cache key phải có scope quyền ngay cả khi endpoint URL giống nhau?
6. Hai URL có filter params khác thứ tự có thể dùng chung key khi nào?
7. `minPrice=0` có luôn tương đương bỏ `minPrice` không? Nêu ví dụ NULL.
8. Vì sao không được sort danh sách các `ORDER BY` fields theo alphabet khi canonicalize?
9. Tie-breaker `id ASC` giải quyết vấn đề gì, và không giải quyết điều gì khi dataset thay đổi?
10. Cursor token cần ràng buộc filter/sort/tenant/generation ra sao?
11. Với ranking search, khi nào chỉ sản phẩm không đổi nhưng result order vẫn đổi?
12. Count và facets có thể cache bằng key không chứa page/sort trong điều kiện nào?
13. Khi DB đã commit v8 nhưng index còn v7, tại sao bump active generation sớm là nguy hiểm?
14. Versioned key theo g27/g28 giúp xử lý late loader như thế nào?
15. Nếu Redis primary mới sau failover thiếu generation write gần nhất, cần bảo vệ điều gì?
16. `@Cacheable(condition=...)` được đánh giá dựa trên gì? Điều gì khác với `unless`?
17. `@Cacheable(sync=true)` có tạo single-flight cho tất cả Spring Boot replicas không?
18. Với 10 categories, 4 status groups, 3 sorts, 30 pages, 2 page sizes và 20 tenant cohorts, có bao nhiêu tổ hợp key tối đa theo phép nhân?
19. TTL 30 giây có bảo đảm stale dữ liệu không quá 30 giây tính từ DB commit không? Vì sao?
20. Một empty search result hợp lệ khác gì lỗi search index?
21. Vì sao cache HIT cao nhưng dữ liệu vượt quyền, stale hoặc sai paging vẫn là hệ thống lỗi?
22. Thiết kế kiểm thử late loader và cross-page duplicates bằng barrier/fake clock.
23. Khi nào tốt hơn là bỏ cache danh sách, và vì sao nhiều manager hơn không giải quyết vấn đề đó?
24. Nếu CDN đã purge nhưng Caffeine/Redis còn stale, người dùng có thể nhận gì từ origin?

## 32. Kết luận: cache kết quả dẫn xuất là quyết định nghiệp vụ

**Cache trang danh sách và kết quả tìm kiếm** chỉ đáng làm khi những kết quả đó được sử dụng lại đủ nhiều và có một hợp đồng rõ về **membership, order, paging, visibility, ranking version và freshness**. Không thể suy các ràng buộc này chỉ từ một URL hay một câu `@Cacheable`.

Một cache page nguyên DTO thường tối ưu network HIT nhưng nhân bản dữ liệu; ordered IDs giảm nhân bản field nhưng không tự giữ thứ tự/membership mới; candidate set chỉ phù hợp khi bounded và đầy đủ. TTL không giải quyết source-index lag, late loader, pagination snapshot hoặc quyền truy cập. Invalidation theo scope/generation phải được công bố ở đúng mốc **index/data đã sẵn sàng**, kết hợp outbox khi cần độ tin cậy.

Trong **DATA_CACHING**, hãy kết hợp **Redis shared**, Caffeine local chỉ khi đủ lợi ích, Spring Cache có cache key và admission đúng, sau đó đo **source QPS, API p95/p99, hit/miss, key cardinality, index lag, stale-read và memory**. Dữ liệu chốt giao dịch vẫn thuộc quyền của database/service có thẩm quyền.

**Một thiết kế cache danh sách tốt không đơn thuần trả trang nhanh: nó trả đúng tập kết quả cho đúng người, theo đúng thứ tự và phiên bản, trong giới hạn độ cũ và chi phí đã được đo.**
