# Đánh đổi giữa lưu toàn bộ đối tượng với lưu danh sách ID

## 1. Vì sao cache kết quả truy vấn lại có hai cách lưu rất khác nhau?

Trong chương **Cache truy vấn** của module **DATA_CACHING**, một trang danh sách sản phẩm thường không đọc một sản phẩm theo ID, mà thực hiện một truy vấn có điều kiện:

~~~http
GET /products?category=ssd&brand=Acme&sort=price_asc&page=1&size=20
~~~

Giả sử database trả 20 sản phẩm có cùng cấu trúc `ProductSummary`. Hệ thống có thể cache kết quả theo hai cách:

**Cách A — lưu toàn bộ đối tượng (materialized result/page):**

~~~text
query:products:v4:tenant:42:category:ssd:brand:acme:
sort:price_asc:page:1:size:20
    -> {
         total: 148,
         items: [
           {id: "P101", name: "...", priceMinor: 540000, revision: 11},
           {id: "P205", name: "...", priceMinor: 660000, revision: 7},
           ...
         ]
       }
~~~

**Cách B — cache danh sách ID, sau đó lấy chi tiết qua entity cache:**

~~~text
query:products:v4:tenant:42:category:ssd:brand:acme:
sort:price_asc:page:1:size:20
    -> {
         total: 148,
         ids: ["P101", "P205", ...]
       }

product:v5:tenant:42:locale:vi:id:P101 -> ProductSummary(P101, revision=11)
product:v5:tenant:42:locale:vi:id:P205 -> ProductSummary(P205, revision=7)
...
~~~

Đây không chỉ là khác biệt về kiểu dữ liệu Redis. Cách A cache **một representation hoàn chỉnh của câu trả lời truy vấn**; cách B cache **membership/thứ tự kết quả**, rồi ghép dữ liệu chi tiết tại thời điểm trả về. Quyết định ảnh hưởng trực tiếp đến:

- Độ trễ của một cache hit: một lần đọc hay phải đọc thêm N đối tượng?
- Dung lượng: cùng một sản phẩm xuất hiện trong bao nhiêu trang/tổ hợp filter?
- Invalidation: sửa tên/giá sản phẩm có phải xóa mọi trang truy vấn chứa sản phẩm đó?
- Nhất quán: danh sách ID và dữ liệu chi tiết có đến từ **cùng phiên bản dữ liệu** không?
- Phân trang: xử lý item đã xóa, đổi category, đổi vị trí sort, hoặc bị ẩn thế nào?
- Vận hành: cache miss, stampede, Redis/Caffeine eviction, schema version và source QPS.

**Mục tiêu học:** chọn cấu trúc cache dựa vào access pattern, consistency/freshness contract và chi phí thực tế; không áp dụng một lựa chọn cho tất cả truy vấn.

### 1.1. Hai thuật ngữ cần tách biệt

- **Query result cache:** lưu kết quả của một truy vấn (page, ID list hoặc full objects). Khóa phụ thuộc filters, sorting, pagination, tenant và những chiều quyết định kết quả.
- **Entity/object cache:** lưu một bản biểu diễn của entity theo ID và những chiều liên quan như tenant, locale, currency, visibility/price tier, schema version.

Một ứng dụng có thể dùng **cả hai**, chỉ một trong hai hoặc bỏ qua query cache cho những truy vấn có cardinality quá lớn hay consistency quá chặt.

### 1.2. Đừng nhầm query cache với database buffer cache

PostgreSQL có shared buffers, hệ điều hành có page cache, ORM có persistence context/second-level cache tùy cấu hình. Những tầng ấy **không tự lưu** response JSON theo URL/filter của ứng dụng. Bài này xét query result caching ở tầng ứng dụng/Redis/Caffeine; chi phí DB plan/index/query vẫn quan trọng khi cache miss.

## 2. Một luồng đọc dùng full-result cache so với ID-list cache

~~~mermaid
flowchart TD
    U["GET /products?category=ssd&page=1"] --> Q["Chuẩn hóa query descriptor/key"]
    Q --> C{"Chiến lược query cache?"}
    C -->|Full objects| F{"Full-page cache hit?"}
    F -->|Có| FR["Validate age/scope; trả page DTO"]
    F -->|Không| FD["DB/search query full page"]
    FD --> FP["Cache page snapshot + TTL"]
    FP --> FR
    C -->|ID list| I{"ID-page cache hit?"}
    I -->|Không| ID["DB/search query IDs + order + count"]
    ID --> IP["Cache ordered IDs + metadata"]
    IP --> H["Resolve entity cache nhiều ID"]
    I -->|Có| H
    H --> M{"Thiếu entity/không đủ revision?"}
    M -->|Có| B["Batch load + bounded fallback"]
    M -->|Không| Z["Ghép page theo ID order"]
    B --> Z
    Z --> V["Validate membership, scope, freshness"]
    V --> R["Trả response hoặc requery theo policy"]
~~~

Sơ đồ thể hiện **hai luồng logic**; không hứa mọi provider mặc định có batch loader, phiên bản truy vấn hay consistency check. Khi một ID không còn hợp lệ sau khi query được cache, hệ phải có **policy rõ**: bỏ item, backfill, requery hay trả lỗi; không được âm thầm trả sai số lượng/thứ tự.

### 2.1. Full object: một cache hit có thể phục vụ ngay

~~~text
Request
  -> Redis GET queryKey
  -> Deserialize full SearchPage<ProductSummary>
  -> Trả HTTP response
~~~

Ưu điểm lớn nhất là **đọc một cache entry** có thể cung cấp cả danh sách items, thứ tự, tổng số kết quả và metadata. Nếu truy vấn đắt, cùng một trang được đọc nhiều lần và thay đổi ít, cách này rất hiệu quả.

Nhược điểm: một sản phẩm xuất hiện trong nhiều query pages có thể được **nhân bản rất nhiều lần**. Khi sản phẩm đổi giá, nhiều full-page entries chứa giá cũ không tự được sửa theo entity cache.

### 2.2. ID list: cache membership một lần, detail được tái sử dụng

~~~text
Request
  -> Redis GET queryKey -> [P101, P205, ...]
  -> Redis MGET / pipelined entity GETs / local Caffeine gets
  -> Batch fetch missing objects từ DB nếu cần
  -> Reorder theo ID list, kiểm scope và business rules
  -> Trả HTTP response
~~~

Một `ProductSummary(P101)` có thể được dùng bởi search, category, recommendations và trang top-selling, thay vì được serialize riêng trong mọi cached page. Đổi lại, mỗi request có thể phải resolve nhiều keys, tốn round trips/CPU và đối mặt **danh sách membership cũ kết hợp với object details mới**.

### 2.3. Bảng quyết định ban đầu

| Câu hỏi | Lưu full objects | Lưu ordered IDs + object cache |
| --- | --- | --- |
| Một lần đọc query cache đủ trả response? | Thường có | Thường chưa; cần resolve objects |
| Đối tượng được dùng lại giữa nhiều queries? | Dữ liệu có thể lặp lại | Có, nếu cùng representation/scope |
| Sửa một trường của object | Nhiều page snapshots có thể stale | Entity cache có thể cập nhật riêng, **nhưng membership/sort vẫn có thể stale** |
| Query membership/order đổi | Phải invalidate/rebuild query | Cũng phải invalidate/rebuild query ID list |
| Payload/result nhỏ, rất ít query variants | Đơn giản, thường hiệu quả | Complexity có thể không đáng |
| Result page lớn, nhiều query overlap | Duplication có thể cao | Có lợi về memory nếu reuse lớn |
| Đòi một coherent response snapshot | Dễ lưu cùng một page version hơn | Phải đồng bộ ID list với entity versions |
| Network read khi hit | Thường 1 key/response | 1 query key + N entity lookups hoặc batch |
| Missing/deleted ID | Full snapshot có thể chứa object cũ | Phải xử lý missing entity và pagination |
| Cache invalidation | Query dependencies khó nhưng kết quả đóng gói | Query dependencies **và** entity cache hai vòng đời |

Đây là hướng phân tích, không phải bảng “ID list luôn tốt hơn”. Hãy lượng hóa số query variants, overlap, object size, hit ratio theo tầng và yêu cầu độ mới.

## 3. Xác định đúng thứ đang cache: query identity và result identity

Một truy vấn phải được chuẩn hóa thành một **query descriptor** có ý nghĩa nghiệp vụ, rồi mới dùng để tạo cache key. Ví dụ:

~~~json
{
  "tenantId": "42",
  "locale": "vi",
  "currency": "VND",
  "visibilityScope": "public",
  "categoryId": "ssd",
  "brandIds": ["acme", "northstar"],
  "sortField": "priceMinor",
  "sortDirection": "ASC",
  "page": 1,
  "size": 20,
  "catalogSchema": 4
}
~~~

### 3.1. Các chiều cần đưa vào key

- **Tenant/organization:** không được trả danh sách hoặc entity của tenant khác.
- **Role/visibility/price tier:** nếu query filter hoặc projection phụ thuộc quyền/segment, phải tách key hoặc **không shared-cache**.
- **Locale/currency:** nếu tên, giá hoặc sorting thay đổi theo ngôn ngữ/tiền tệ, cả query key và entity representation phải đúng scope.
- **Filters:** category, tags, availability, brand, price range, search text, feature flags nếu ảnh hưởng result.
- **Sort:** field, direction, null handling, collation và deterministic tie-breaker.
- **Pagination:** page/offset/limit hoặc cursor, plus query snapshot token nếu có.
- **Schema/algorithm version:** khi semantics của filter/sort/projection đổi sau deploy.

Một key thiếu `tenantId`, `currency` hoặc quyền truy cập có thể gây **cross-tenant data leak** nghiêm trọng; TTL ngắn không làm một cache key sai trở nên an toàn.

### 3.2. Canonical hóa input trước khi tạo key

Hai query này có thể tương đương:

~~~text
?brand=acme&brand=northstar&size=20&page=1
?page=1&size=20&brand=northstar&brand=acme
~~~

Nếu `brand` là một **set filter**, sắp xếp và deduplicate brand IDs trước khi tạo key. Nếu thứ tự tham số **có ý nghĩa** nghiệp vụ, không được tùy tiện sort. Chuẩn hóa unicode/case, khoảng trắng, default page size, null/empty, decimal price boundaries và percent-encoding theo một quy tắc duy nhất.

**Không nối trực tiếp raw JSON/query string không giới hạn** vào Redis key. Dùng serialized canonical descriptor rồi hash/encode có version; hash collision phải nằm trong rủi ro đã được chấp nhận hoặc có đối chiếu fingerprint khi dữ liệu nhạy cảm.

### 3.3. Key của query và key của entity phải cùng hợp đồng scope

~~~text
query:v4:tenant:42:scope:public:loc:vi:cur:VND:sha256:...
product:v5:tenant:42:scope:public:loc:vi:cur:VND:id:P101
~~~

Nếu query list chỉ cho phép public products mà object cache có thể trả cả `internalCostMinor` hoặc personalized discount, cách ghép ID + object đang **mở rộng quyền truy cập**. Chỉ dùng projection được thiết kế đúng scope; có thể tạo một public DTO cache riêng thay vì cache nguyên JPA entity.

## 4. Thiết kế payload: full page và ID page phải mang metadata

### 4.1. Full-page snapshot

~~~json
{
  "schemaVersion": 4,
  "queryFingerprint": "sha256:...",
  "queryGeneratedAt": "2026-12-05T02:00:00Z",
  "freshUntil": "2026-12-05T02:00:30Z",
  "totalCount": 148,
  "pageNumber": 1,
  "pageSize": 20,
  "items": [
    {
      "id": "P101",
      "name": "SSD 1 TB",
      "priceMinor": 540000,
      "currency": "VND",
      "entityRevision": 11
    }
  ]
}
~~~

Mốc `queryGeneratedAt` là thời điểm query được thực thi/cấp snapshot, **không tự là database commit timestamp**. `freshUntil` là deadline nghiệp vụ/ứng dụng có thể phục vụ response; khi giá hiển thị có budget ngắn hơn description, nên lấy deadline chặt nhất hoặc tách fields vào representation riêng.

### 4.2. Ordered-ID page

~~~json
{
  "schemaVersion": 4,
  "queryFingerprint": "sha256:...",
  "queryGeneratedAt": "2026-12-05T02:00:00Z",
  "membershipFreshUntil": "2026-12-05T02:00:20Z",
  "sort": ["priceMinor:ASC", "productId:ASC"],
  "totalCount": 148,
  "pageNumber": 1,
  "pageSize": 20,
  "ids": ["P101", "P205", "P309"],
  "querySnapshotToken": null
}
~~~

**Quan trọng:** `membershipFreshUntil` là hạn cho **membership/order**, không tự làm cho từng ProductSnapshot còn fresh. `querySnapshotToken` chỉ có giá trị nếu DB/search layer thật sự cung cấp cơ chế snapshot/version tương ứng; **không tự bịa “global revision” từ max(entityRevision)** vì những sản phẩm khác không được truy vấn vẫn có thể ảnh hưởng kết quả.

### 4.3. ID list chưa phải là một page hoàn chỉnh

Một page có thể cần `totalCount`, `hasNext`, facet counts, cursor và sort metadata. Nếu chỉ cache mảng `[P101,P205,...]`, ứng dụng có thể phải query lại database mỗi lần để tính total/facets; khi đó lợi ích cache giảm.

Ngược lại, lưu `totalCount=148` trong ID-page mà không invalidation khi sản phẩm được thêm/xóa/đổi filter có thể khiến UI hiện số tổng sai. **Tách value payload nhỏ không làm metadata tự đúng**.

## 5. Bài toán bộ nhớ: sự trùng lặp giữa nhiều truy vấn

Giả sử có `Q` query pages được cache, mỗi page chứa `N` sản phẩm; mỗi serialized `ProductSummary` tốn trung bình `S` bytes. Một ID kèm phần metadata/phân cách tốn trung bình `I` bytes. Có `U` sản phẩm **duy nhất** xuất hiện trong tất cả các pages, và entity cache giữ một bản của mỗi sản phẩm.

**Bỏ qua overhead để thấy xu hướng:**

\[
M_{\mathrm{full}} \approx Q N S
\]

\[
M_{\mathrm{ids+entities}} \approx Q N I + U S
\]

Hai công thức trên không tính key metadata, JSON wrapper, allocator, Redis internal encoding, TTL metadata, Caffeine object graph, replication và các duplicate DTO khác. Chúng là **mô hình chi phí thô**, không phải ước lượng RAM production chính xác.

### 5.1. Ví dụ số học với các pages trùng nhiều sản phẩm

Giả định:

- `Q = 500` cached query pages.
- `N = 20` products mỗi page.
- `S = 1.200` bytes cho một ProductSummary đã serialize.
- `I = 24` bytes mỗi ID trong một cấu trúc có metadata (giả định).
- `U = 1.500` sản phẩm duy nhất.

Full objects:

\[
M_{\mathrm{full}} \approx 500 \times 20 \times 1.200
= 12.000.000\text{ bytes} \approx 12\text{ MB}
\]

ID lists + entity snapshots:

\[
M_{\mathrm{ids+entities}}
\approx 500 \times 20 \times 24
+1.500 \times 1.200
= 2.040.000\text{ bytes} \approx 2,04\text{ MB}
\]

Với overlap cao, cách B có thể giảm phần payload đáng kể. Nhưng nếu `U` tăng gần `Q×N` vì mỗi page gần như không trùng sản phẩm, ID + entities có thể **tốn hơn full page** do overhead hai lớp và thêm ID metadata.

### 5.2. Tỷ lệ trùng và kích thước object quyết định phần lớn lợi ích

| Đặc điểm workload | Tác động đến full objects | Tác động đến ID + entities |
| --- | --- | --- |
| Nhiều query filters khác nhau nhưng kết quả overlap | Lặp nhiều object copies | Reuse entity thuận lợi |
| Truy vấn trả 3 items, DTO rất nhỏ | Một payload gọn, chi phí thấp | Thêm nhiều lookups không đáng |
| Entity rất lớn, nhiều trường | Mỗi query copy tốn memory/network | Có thể reuse, nhưng object fetch cũng lớn |
| Tất cả users xem cùng top-20 page | Một cached page đã đủ tốt | Tách ID có thể làm phức tạp |
| Query cardinality cực lớn, đọc lại rất ít | Cả hai chiến lược đều churn | IDs nhỏ hơn nhưng vẫn cần giới hạn vùng query cache |
| Product thay đổi thường xuyên, query order ổn định | Full pages stale field | Entity updates dễ hơn nhưng order vẫn phải quản lý |

### 5.3. TTL và capacity làm kết quả thực tế khác công thức

Nếu full-page cache TTL 10 giây nhưng entity snapshots TTL 5 phút, số cached query pages đang tồn tại cùng lúc có thể thấp hơn `Q` trên. Nếu entity cache có `maximumSize` nhỏ, `U` giữ được đồng thời cũng giảm, dẫn tới **miss nhiều lần cho cùng entity**.

Để so sánh công bằng, cần cùng workload, time window và freshness requirement:

~~~text
memory:
  bytes ở Redis + local heap + serialized buffers
  chứ không chỉ payload JSON logical.

cache effectiveness:
  query-page hit rate
  entity-cache hit rate trên ID lookups
  DB query rate + DB batch load rate

correctness:
  served sourceRevision, membership age, out-of-order updates
~~~

### 5.4. Cache all objects một cách vô hạn cũng có rủi ro

Với ID list, entity cache có thể có 10 triệu keys do query pages tích lũy. **Không nên materialize mọi ID từ mọi page ngay khi cache ID list** nếu traffic không cần chúng. Thường chỉ tải **page items đang được yêu cầu**, có bounds, sau đó để cache admission policy quyết định giữ gì.

Một chiến lược chỉ lưu entity keys đã được truy cập có thể giảm write amplification; đánh đổi là query page hit nhưng một số entity miss vẫn phải gọi source. Cần đo L1/L2 hit distribution thay vì chỉ kiểm `queryCache.hitRate()`.

## 6. Độ trễ và mạng: một large GET so với nhiều small GET

**Full-page cache:**

~~~text
GET queryKey
  -> một serialized page ~24 KiB
  -> deserialize một page
  -> serve
~~~

**ID page + entity cache:**

~~~text
GET queryKey
  -> 20 IDs ~0,5 KiB
GET P101, P205, ... P999
  -> 20 snapshots ~24 KiB (nếu đều có)
  -> reorder, merge, validate
~~~

ID lists có thể **tiết kiệm retained memory** nhưng không tự tiết kiệm payload gửi về application ở mỗi request nếu vẫn phải trả cả 20 objects. Nếu L1 Caffeine đã giữ hầu hết objects, bước resolve có thể rất rẻ. Nếu tất cả entity reads đều từ Redis qua mạng, chi phí có thể cao hơn một GET full page.

### 6.1. N+1 cache lookups và N+1 database queries là hai vấn đề khác nhau

20 Redis `GET` tuần tự gây khoảng 20 round trips; nhưng vẫn **không đồng nghĩa 20 DB SELECT** nếu entity keys hit Redis. Ngược lại, 20 entity cache misses dẫn tới repository `findById` từng cái có thể biến thành **20 database queries**, dù query ID list đã hit.

Một pipeline tốt:

1. `GET queryKey` để lấy ID page.
2. Multi-get hoặc pipelined GET entity cache, **theo topology và client support**.
3. Thu thập các IDs bị miss.
4. `SELECT ... WHERE id IN (...) AND tenant_id = ...` **một lần/batch** để nạp nhiều objects.
5. Kiểm quyền, revision, freshness và ghép lại đúng thứ tự ID.
6. Ghi entity cache theo TTL/revision policy.

### 6.2. `MGET`, pipelining và Redis Cluster

~~~redis
MGET product:tenant42:P101 product:tenant42:P205 product:tenant42:P309
~~~

`MGET` là một lệnh giúp giảm round trips khi các keys có thể được phục vụ đúng trên Redis server/topology hỗ trợ. Trong **Redis Cluster**, multi-key commands cần tuân thủ quy tắc hash slot; một `MGET` trực tiếp cho keys ở các slots khác nhau có thể nhận lỗi `CROSSSLOT`. Client cluster-aware có thể có APIs tự chia/batch/scatter requests theo nodes; phải xác nhận contract/client version, không giả định mọi `MGET` cross-slot “tự chạy”.

Pipelining nhiều `GET` có thể giảm round trip latency, nhưng:

- Nhiều keys ở nhiều shards vẫn cần routing/batches.
- Network bytes tổng vẫn có thể gần full-page read.
- Một request 5.000 keys có thể tạo áp lực memory/buffers, socket/connection và event loop.
- Kết quả cần được re-order; response thứ tự network không được dùng làm sort order nghiệp vụ.

**Không gom toàn bộ sản phẩm của tenant vào một Redis Cluster hash slot** chỉ để `MGET` dễ dàng: một slot nóng có thể trở thành bottleneck trên primary đó.

### 6.3. Chi phí deserialize và allocation

Full page yêu cầu parse một JSON page chứa 20 objects; ID strategy parse 1 ID list và nhiều entity JSON values. Cách thứ hai có thể tận dụng **Caffeine immutable object reuse** nếu cùng JVM đã có entity DTO. Tuy nhiên, nếu mỗi request lại tạo page DTO mới và reserialize JSON, CPU/GC vẫn có thể cao.

Benchmark phải bao gồm **end-to-end API latency**, không chỉ Redis command latency. Đặc biệt đo p95/p99 khi:

- Entity cache hit ~100%.
- Entity cache hit chỉ 50%.
- Redis L2 bị cold/evict.
- Query page vừa expire trên nhiều pods.
- Redis/DB tail latency tăng.

### 6.4. Partial results và timeouts

Nếu query list có 20 IDs, 18 objects hit cache, 2 objects cần DB nhưng source timeout, hệ cần chính sách rõ: trả lỗi, stale-allowed items, hay partial result nếu API contract hỗ trợ. **Đừng im lặng trả 18 items và giữ `totalCount`/`pageSize` như một page hợp lệ** nếu người dùng kỳ vọng 20 items theo một truy vấn nhất quán.

### 6.5. So sánh qua ví dụ latency đơn giản

Giả định minh họa, **không phải benchmark Redis**:

| Thành phần | Full page | ID + entities |
| --- | ---: | ---: |
| Query-cache lookup | 1 Redis GET | 1 Redis GET |
| Entity-cache lookups | 0 | 20 logical lookups |
| Redis round trips nếu không batch | ~1 | ~21 |
| Redis round trips nếu pipelined và cùng topology | ~1 | Có thể ~2 hoặc vài batches |
| DB query khi tất cả cache hit | 0 | 0 |
| DB query khi 5 entity misses | Page miss mới gọi DB | Một batch load nếu thiết kế tốt |
| Tái sử dụng giữa nhiều queries | Tái sử dụng nguyên page | Tái sử dụng từng ProductSnapshot |

Những hàng “~2” chỉ mô tả điều kiện network có thể đạt, **không cam kết** Redis Cluster/Lettuce luôn gửi đúng hai round trips.

## 7. Chọn Redis data type và cấu trúc lưu trữ

### 7.1. Lưu full page bằng Redis String

~~~redis
SET query:v4:t42:q:A1 "{\"totalCount\":148,\"items\":[...]}" EX 30
GET query:v4:t42:q:A1
TTL query:v4:t42:q:A1
~~~

Đây là một **snapshot JSON String**; Redis không hiểu từng object field trong payload. `SET ... EX` đặt value và TTL trong một command, giúp tránh cửa sổ value mới không có TTL do client crash giữa `SET` và `EXPIRE`.

### 7.2. Lưu ordered IDs dưới dạng String

~~~redis
SET query:v4:t42:q:A1 "{\"totalCount\":148,\"ids\":[\"P101\",\"P205\"]}" EX 20
GET query:v4:t42:q:A1
~~~

Ưu điểm: một operation trả **thứ tự chính xác**, cursor/total và metadata, đơn giản versioning/serialization. Nhược điểm: thêm/xóa một ID cần serialize và thay snapshot; nhưng nếu membership do DB source query quyết định, việc sửa “thủ công” một field chưa chắc đủ đúng.

### 7.3. Set không phải ordered page

~~~redis
SADD category:v2:t42:ssd P101 P205 P309
SISMEMBER category:v2:t42:ssd P205
~~~

Redis `Set` phù hợp membership **không có thứ tự**. Nó **không bảo đảm thứ tự kết quả** của `ORDER BY price ASC, id ASC` và không thể thay một ordered ID page nếu UI cần deterministic pagination. Nếu cần membership test cho category, Set có thể là **index bổ sung**, không phải mọi query result.

### 7.4. Sorted Set khi ranking thực sự là score-based

~~~redis
ZADD ranking:v3:t42:daily 98 P101 84 P205 73 P309
ZRANGE ranking:v3:t42:daily 0 19 REV WITHSCORES
EXPIRE ranking:v3:t42:daily 300
~~~

`Sorted Set` thích hợp khi thứ hạng dựa vào một score có thể cập nhật như popularity. Nhưng:

- Score là một số (thường double semantics), **không phải mọi kiểu multi-column ORDER BY** SQL đều ánh xạ chính xác.
- Product rank tie-breaking cần được định nghĩa/tương thích business sorting.
- `ZADD` thay score không tự bảo đảm update đồng thời với DB commit và entity cache.
- `ZSET` không tự mang `totalCount`/cursor/snapshot revision cùng một transaction nếu metadata nằm key khác.
- Một ZSet chứa triệu items có thể là big key/hot slot; kiểm memory/latency và phân vùng.

Không dùng ZSet chỉ vì bạn có “một danh sách IDs”; nếu order là một kết quả query snapshot với filter phức tạp, một serialized ordered list thường dễ reasoning hơn.

### 7.5. List có thứ tự nhưng không tự giải quyết query semantics

Redis `List` lưu được thứ tự append/push và hỗ trợ range; phù hợp một số feeds đơn giản, nhưng update page theo sorting động và quản lý total/membership thường phức tạp. Không mặc định một List là bản sao của SQL `ORDER BY` được tự động đồng bộ sau DB writes.

### 7.6. Key-level TTL và invalidation

Redis `EXPIRE queryKey 20` áp dụng cho **cả ID list/full page key**, không đặt TTL riêng cho từng ID member trong value String/List/ZSet. Entity keys có TTL riêng và có thể bị evict độc lập.

Do đó:

~~~text
ID page còn fresh, entity P205 đã expired/evicted.
Entity cache chứa P309 còn fresh, ID page đã invalidated.
Redis eviction làm mất queryKey nhưng giữ mọi product keys.
~~~

Tất cả là trạng thái hợp lệ của cache nhiều vùng; đường đọc phải xử lý được từng trường hợp.

## 8. Caffeine L1, Redis L2 và vòng đời hai loại cache khác nhau

Một mô hình thường gặp:

~~~mermaid
flowchart TD
    API["API Request"] --> LQ{"Caffeine L1 query result?"}
    LQ -->|Hit| R["Full objects hoặc IDs + metadata"]
    LQ -->|Miss| RQ{"Redis L2 query key?"}
    RQ -->|Hit| R
    RQ -->|Miss| DBQ["Query source for page"]
    DBQ --> QPUT["Cache query result có TTL"]
    QPUT --> R
    R -->|Full objects| RETURN["Validate + respond"]
    R -->|IDs| LE["Resolve Caffeine L1 entity entries"]
    LE --> RE["Batch Redis L2 entity reads"]
    RE --> MISS["Batch DB load misses có giới hạn"]
    MISS --> JOIN["Ghép order + validate membership"]
    JOIN --> RETURN
~~~

Sơ đồ là **luồng khái niệm**; không có nghĩa mọi request luôn đi qua đủ cả ba bước entity lookups. Khi tất cả IDs hit Caffeine, không cần Redis hay DB.

### 8.1. Hai cache regions, hai kiểu key

~~~text
queryPages:
  maximumSize=2.000 entries
  expireAfterWrite=20s

productSummaries:
  maximumSize=50.000 entries
  expireAfterWrite=60s
~~~

Các TTL chỉ là ví dụ. Query pages có thể có **cardinality cao** do filter/page permutations, nên `maximumSize` của query region thường phải nhỏ/hợp workload. Entity region tập trung vào hot entity reuse; nếu số product IDs rất lớn, phải bảo vệ heap.

### 8.2. Không để nhiều tầng “kéo dài” data age

~~~text
T0 DB query sản sinh page IDs tại 10:00:00, freshUntil=10:00:20.
T+19s Redis L2 trả ID page cho Caffeine L1.
L1 khởi tạo expireAfterWrite=20s.
T+38s L1 vẫn có thể trả ID page cũ nếu không kiểm freshUntil.
~~~

Đó là **TTL reset qua tầng**, khiến membership vượt budget 20 giây. Phải mang absolute `membershipFreshUntil` và kiểm ở điểm phục vụ, hoặc dùng variable expiry theo thời gian còn lại. Tương tự entity `freshUntil` không được reset chỉ vì vừa load từ Redis.

### 8.3. Query và entity có freshness contracts riêng

Một query ID page từ T0 có thể nói “những sản phẩm nào thuộc category ssd” trong 20 giây; entity snapshot có thể nói “tên, giá hiển thị của P101” trong 5 giây. Nếu API trả cả hai, response chỉ đúng trong thời gian mà **tất cả constraints cần thiết** đều thỏa.

Nếu filter/order dựa vào `priceMinor` nhưng entity price được cập nhật riêng, query order có thể stale ngay khi giá đổi; không đủ để entity cache price là bản mới.

### 8.4. Distributed Caffeine invalidation không tự có

Pod A xóa `queryPages[queryKey]` ở Caffeine **không tự xóa** Pod B. Redis DEL query key cũng không lập tức xóa L1 của Pod A/B nếu request vẫn hit local. Cần domain event fanout, Redis client-side tracking được triển khai đúng, TTL ngắn với stale allowance hoặc revision check.

Pub/Sub có thể mất events khi pod offline; Redis Streams trong **một consumer group chung** thường chia message giữa consumers, không broadcast mọi invalidation cho tất cả pods. Thiết kế event distribution và reconciliation theo business requirement.

## 9. Thay đổi object và thay đổi membership là hai loại invalidation khác nhau

### 9.1. Một thay đổi giá có thể tác động ít nhất ba thứ

Query:

~~~sql
SELECT product_id, name, price_minor
FROM product
WHERE tenant_id = :tenant
  AND category_id = :category
  AND active = true
ORDER BY price_minor ASC, product_id ASC
LIMIT 20 OFFSET 0;
~~~

Giả sử `P101` đổi `priceMinor` từ 540.000 lên 900.000. Hậu quả:

1. **Detail:** giá bên trong `ProductSummary(P101)` cần mới.
2. **Order:** vị trí `P101` trong trang có thể đổi.
3. **Membership/page boundary:** sản phẩm khác có thể phải vào trang một, `P101` chuyển sang trang hai.
4. **Pagination:** `hasNext`/cursor có thể thay.
5. **Filters:** nếu query có price range, `P101` có thể ra khỏi result set.

Với **full-page cache**, query page chứa cả giá và thứ tự: phải invalidate page hoặc có cách rebuild theo source snapshot. Với **ID-only cache**, cập nhật entity `P101.price` làm giá hiển thị đúng hơn, nhưng **ID order và page boundary vẫn theo kết quả cũ**. Đây là sai lầm cốt lõi khi nghĩ “cache IDs sẽ không cần invalidation query”.

### 9.2. Phân loại write theo tác động

| Thay đổi trong DB/source | Full-page cache | ID-list + entity cache |
| --- | --- | --- |
| Sửa description không dùng filter/sort | Page chứa description stale | Có thể chỉ invalidate entity detail nếu query projection/order không phụ thuộc |
| Sửa price dùng để sort | Page value/order stale | Entity price stale **và** ID order/page stale |
| Đổi category | Item có thể biến mất/thêm vào page | Membership IDs stale dù entity category đã mới |
| Đổi active/visibility | Có nguy cơ trả item phải bị ẩn | ID list có thể giữ item; phải kiểm authorization/visibility và invalidate query |
| Delete product | Full page vẫn chứa deleted object | ID còn nhưng entity miss/tombstone |
| Insert product mới đủ filter | Cached page thiếu item mới | ID list thiếu item mới |
| Đổi field không dùng trong projection/filter/sort | Có thể không ảnh hưởng page | Có thể không ảnh hưởng cả hai |
| Đổi locale/currency policy | Variant/page cần invalidate/version | Entity representation và query order/filters có thể cần invalidate |

### 9.3. Giới hạn của dependency tracking theo những ID đã trả

Giả sử cache page đầu category SSD chứa `P101..P120`. Một product `P999` hiện **không nằm trong cached page** được đổi giá thấp hơn và lọt vào top-20. Nếu hệ chỉ biết “page phụ thuộc các IDs đã lưu”, nó **không invalidate page đó**, dù kết quả đúng đã khác.

Vì vậy dependency mapping `productId → cached query keys chứa productId` là **cần nhưng không đủ** đối với nhiều range/filter/sort queries. Phải xét:

- Những sản phẩm **chưa từng xuất hiện** trong cached page nhưng sau update có thể tham gia.
- Các range boundaries và cursor/page offsets.
- Các thay đổi trong authorization/visibility scope.
- Search index lag và query engine snapshot.

### 9.4. Các phương án invalidation query

1. **TTL ngắn:** chấp nhận stale membership/order trong một budget; dễ triển khai nhưng không cấm stale ngay sau DB commit.
2. **Broad region/tag invalidation:** update một category xóa queries trong category đó; đơn giản hơn dependency per ID nhưng gây nhiều misses.
3. **Query fingerprint/tag index:** gắn cached pages với những tags như tenant/category/brand; cần nắm ảnh hưởng của product thêm mới và giá đổi.
4. **Versioned namespace/revision token:** query key chứa một `catalogGeneration`/index version tin cậy. Khi relevant source update, generation thay, readers không dùng key cũ; cần cơ chế version state nhất quán.
5. **Incremental index maintenance:** cập nhật một Redis Set/ZSet/dedicated view theo events; chỉ phù hợp khi semantic query có thể duy trì incrementally một cách đúng đắn.
6. **Bỏ cache query:** khi invalidation quá khó hoặc yêu cầu nhất quán quá chặt so với lợi ích.

**Không nên tuyên bố chỉ cần một `@CacheEvict(key=productId)` là mọi cached search pages được cập nhật.** Entity key và query key là hai miền khác nhau.

### 9.5. Outbox event có thể giúp invalidation theo nghiệp vụ

~~~mermaid
sequenceDiagram
    participant W as Writer
    participant D as Database
    participant E as Outbox relay
    participant C as Cache invalidator
    W->>D: UPDATE P101 + INSERT outbox ProductChanged
    D-->>W: COMMIT
    E->>D: Đọc committed outbox event
    E->>C: ProductChanged(tenant=42,id=P101,rev=12)
    C->>C: Evict entity cache P101
    C->>C: Evict query pages/tags chịu ảnh hưởng
    Note over C: Fanout L1 pods / bump query generation
~~~

Outbox record phải được ghi **trong cùng DB transaction trước COMMIT**. Relay có thể gửi duplicate hoặc out-of-order; consumer cần idempotency, revision handling, retry và reconciliation. Event invalidation không tự nguyên tử với redis writes hoặc HTTP responses đang bay.

### 9.6. Đổi “field không dùng trong query” có thực sự an toàn?

Nếu ID list được tạo từ `SELECT id WHERE category=ssd ORDER BY price`, sửa description sẽ không ảnh hưởng query membership **trong mô hình nguồn rõ ràng**, nhưng có thể ảnh hưởng detail projection ở entity cache. Nếu search engine có full-text index và description là trường tìm kiếm, cập nhật description có thể **thay kết quả** dù SQL example đơn giản không hiển thị. Dependency phải xuất phát từ **query semantics thực tế**, không chỉ tên column đang nhìn.

## 10. Tính nhất quán khi ghép ID list cũ với entity snapshot mới

### 10.1. Mixed-version response

~~~text
T0 Query database -> ordered IDs [P101, P205], sort theo giá.
T1 Cache query IDs, source revision context V10.
T2 DB update P101 price + category; entity cache mới P101 v11.
T3 Request hit ID list từ T0 + entity P101 v11 + P205 v7.
T4 UI hiển thị list [P101, P205] nhưng thứ tự/filter có thể sai.
~~~

**Đúng chi tiết từng entity** không đồng nghĩa **đúng kết quả truy vấn**. Cách B có thể ghép snapshot từ các thời điểm khác nhau, thậm chí có một product đã đổi quyền/visibility giữa bước query và object resolution.

### 10.2. Full-page cache có nhất quán hơn không?

Lưu full-page snapshot làm việc “các trường trong một serialized page đã được materialize cùng lúc” dễ hơn, nhưng **không tự bảo đảm transaction snapshot**. Nếu repository đọc IDs trước rồi đọc details sau trong những DB transactions khác nhau, full page vẫn có thể là mixed-version ngay từ lúc được tạo.

Muốn coherent snapshot phải thiết kế tầng source: ví dụ **một SQL query với isolation phù hợp**, repeatable-read transaction nếu cần nhiều SELECTs, hoặc search index snapshot/cursor contract. Sau đó cache **kết quả đã được xác minh**, cùng metadata snapshot nếu có.

### 10.3. Chọn consistency contract trước

| Contract | Full page | ID + entities |
| --- | --- | --- |
| Stale hiển thị ≤ 30 giây, thứ tự có thể lệch nhẹ | TTL/validation thường đủ | Query membership + entity deadlines; cần kiểm scope |
| Một response phải biểu diễn cùng DB snapshot | Materialize bằng source snapshot, lưu nguyên page | Resolve IDs ở cùng source snapshot hoặc version-aware protocol; khó hơn |
| Read-your-writes cho user vừa update | Bypass/revalidate page hoặc version token | Bypass/revalidate query và entity liên quan |
| Không được trả sản phẩm bị ẩn/revoked | Kiểm authorization/visibility tại điểm phục vụ | Không tin stale ID list hoặc entity cache để quyết định quyền |
| Price checkout đúng tại transaction | Không dùng cache page làm nguồn quyết định | Không dùng ID+entity cache làm nguồn quyết định |

Với dữ liệu nhạy cảm, **không cho phép “lọc sau khi ghép” từ một DTO đã chứa bí mật được trả về client**. Luôn kiểm quyền trước khi xuất dữ liệu; cache key scope và projection không được làm mất ranh giới an toàn.

### 10.4. Kiểm membership lần nữa có giải quyết hoàn toàn không?

Một approach là khi entity được resolve, kiểm lại `active`/`categoryId`/`price` của từng object và bỏ những item không còn khớp filter. Cách này có thể ngăn một số items sai xuất hiện, nhưng:

- Page còn ít hơn `size=20` vì sản phẩm bị loại.
- Không tự tìm được **sản phẩm mới đủ điều kiện** mà query ID list chưa chứa.
- `totalCount`, `hasNext` và cursor có thể đã sai.
- Nếu entity snapshot cũng stale, validation không đủ.

Do đó kiểm lại fields chỉ là **phòng thủ bổ sung**, không thay query invalidation/requery khi contract đòi một page chính xác.

### 10.5. Snapshot token và revision watermark: không bịa tính toàn cục

`entityRevision(P101)=11` và `entityRevision(P205)=7` **không đại diện** một global query snapshot. Nếu dùng source có snapshot isolation/token, phải biết token bao phủ **toàn bộ predicate, order, count và object reads** hay chỉ là một cursor pagination tạm thời.

Một `queryGeneration` có thể được quản lý trong một source đáng tin hoặc cache invalidation protocol; reader phải không dùng ID list từ generation cũ. Nhưng nếu generation chỉ nằm trong Redis key vừa bị `DEL`/evict hoặc bị replica lag, nó có thể mất bảo vệ. Khi consistency quan trọng, đảm bảo nguồn kiểm version đủ tin cậy.

### 10.6. Sai số có thể chấp nhận phải được định nghĩa cụ thể

“Cache eventual consistency” không trả lời được UI chấp nhận:

- Item thiếu nhưng count đúng?
- 20 IDs nhưng chỉ hiển thị 17 items?
- Thứ tự sai khi người dùng sort theo giá?
- Giá hiện tại nhưng vị trí theo giá cũ?
- Cursor bị trùng/skip sản phẩm?

Hãy viết **user-visible invariants** và freshness windows. Với một trang khám phá sản phẩm, có thể cho phép đổi thứ tự chậm vài chục giây; với danh sách đủ điều kiện giao dịch/authorization, có thể không chấp nhận sai membership.

## 11. Phân trang, sort và các ID đã biến mất

### 11.1. Offset pagination: cache từng trang có thể lệch nhau

~~~sql
SELECT id
FROM product
WHERE category_id = :category
ORDER BY price_minor ASC, id ASC
LIMIT :limit OFFSET :offset;
~~~

Khi một sản phẩm mới được thêm vào đầu sort order giữa request trang 1 và trang 2, user có thể thấy **một ID bị lặp** hoặc **một ID bị bỏ qua**, kể cả khi mỗi cached page riêng lẻ lúc tạo ra đều đúng. Cache hai pages ở các thời điểm khác nhau làm vấn đề rõ hơn.

### 11.2. Keyset/cursor pagination giảm một số lỗi, không phải snapshot guarantee

~~~sql
SELECT id, price_minor
FROM product
WHERE tenant_id = :tenant
  AND category_id = :category
  AND (
    price_minor > :lastPrice
    OR (price_minor = :lastPrice AND id > :lastId)
  )
ORDER BY price_minor ASC, id ASC
LIMIT :limit;
~~~

Cursor cần mang toàn bộ sort tuple (bao gồm tie-breaker), filters/scope và khi cần **snapshot/version token**. Keyset pagination thường tránh chi phí OFFSET lớn và giảm một số hiện tượng duplicates do inserts trước cursor, nhưng **updates giá, deletes hoặc thay đổi membership** vẫn có thể khiến items bị skip/duplicate nếu không có snapshot semantics.

### 11.3. Cached page chỉ chứa ID đã bị delete

~~~text
Query IDs cached: [P101, P205, P309, ...]
Database: DELETE P205 committed.
Entity cache: P205 expired / invalidated.
Resolve: P205 missing.
~~~

Các lựa chọn phải được định nghĩa:

1. **Requery toàn page:** phù hợp khi response phải có đúng membership/order; chi phí DB cao hơn.
2. **Drop P205:** nhanh hơn nhưng page chỉ 19 items; `totalCount`/cursor có thể sai.
3. **Over-fetch candidates:** cache 25–30 IDs để backfill 20 display items; vẫn cần validation và không bảo đảm chính xác trong mọi write race.
4. **Return page stale với tombstone:** chỉ khi business/UX cho phép và không có dữ liệu đã bị ẩn/revoked.

**Không dùng cached P205 stale để hiển thị một product đã bị xóa hoặc bị ẩn vì lý do bảo mật chỉ để giữ page đủ 20 items**.

### 11.4. Order preservation khi batch load

SQL `WHERE id IN (...)` **không bảo đảm trả rows theo thứ tự IDs truyền vào** nếu không có ORDER BY tương ứng. Ví dụ:

~~~text
Ordered IDs:   [P101, P205, P309]
Batch DB rows: [P309, P101, P205]
API order:     [P101, P205, P309]
~~~

Đưa objects vào `Map<Id, ProductSummary>` rồi duyệt **ordered IDs** để tạo response. Đồng thời giữ duplicates nếu query semantics cho phép (thường product list nên unique IDs); không dùng `HashSet` thay ordered list rồi vô tình mất thứ tự.

### 11.5. Count và facet data cũng cần consistency

Search page có thể chứa `totalCount`, category facets, min/max price, cursor và `hasNext`. Một ID-list-only cache chỉ tiết kiệm product snapshots; nếu `totalCount`/facets được nạp từ DB mỗi request, vẫn có source cost. Nếu lưu metadata cùng ID list, metadata phải có **freshness và invalidation policy** tương xứng với predicate.

## 12. Full objects không phải cứ “đóng gói là xong”: payload, PII và schema

### 12.1. Chọn projection phù hợp cho page

Không nên cache toàn bộ JPA `ProductEntity` với hàng chục relationships khi UI chỉ cần `id, name, price, thumbnail`. Full-page cache có thể chứa **những DTO nhỏ, immutable và đúng scope**:

~~~java
record ProductCard(
    String id,
    String name,
    long displayPriceMinor,
    String currency,
    String thumbnailUrl,
    long sourceRevision
) {}
~~~

Lưu full-page **DTO projection** khác với lưu entire domain aggregate. Một query page 20 ProductCards có thể rất nhỏ và chỉ một Redis GET đã đủ, khiến ID strategy không còn nhiều lợi thế memory.

### 12.2. Serialize schema và backward compatibility

Khi deploy từ `ProductCardV4` sang `ProductCardV5`, Redis entries cũ vẫn có thể còn. Cần:

- Namespace/schema version trong query key hoặc payload.
- Serializer có khả năng đọc backward-compatible hoặc cache invalidation/rollout rõ.
- Không cache mutable JPA entities có lazy proxies/open session và PII.
- Đảm bảo enum/money types, decimal precision và timezone không bị đổi ý nghĩa.
- Có validation khi deserialize và hành vi fallback khác **NotFound**.

### 12.3. Những fields nhạy cảm không được có trong shared projection

Một full-page cache dễ bị vô tình serialize cả `internalCost`, private discount hoặc staff-only flags. Cách ID + entity cũng không tự an toàn nếu entity cache trả full object cho public API. Thiết kế DTO/visibility scope riêng và kiểm authorization **tại điểm phục vụ**; key tenant-aware chỉ là một lớp phòng vệ.

### 12.4. Compression đổi trade-off

Nén một full page lớn có thể giúp tiết kiệm Redis/network bytes nhưng tăng CPU nén/giải nén, và **N small compressed objects** có thể kém hiệu quả hơn một page lớn nén chung. Benchmark theo workload, tránh decompression bomb/untrusted payload risk và dùng memory/latency metrics thay vì chọn theo serialization size gốc.

## 13. Spring Cache: cache full page và cache ID page có thể cùng dùng `@Cacheable`

Spring Cache không tự biết “query result” hay “entity cache”: nó chỉ làm việc với `CacheManager`, cache name và key. Ta có thể dùng annotation cho hai representations, nhưng **không nên đặt cả hai dưới một cache name/key** vì serializer và invalidation semantics khác nhau.

### 13.1. Domain DTO và repository contracts

~~~java
import java.time.Instant;
import java.util.List;

record QuerySpec(
    String tenantId,
    String categoryId,
    String locale,
    String currency,
    String sort,
    int page,
    int size
) {}

record ProductCard(
    String id,
    String tenantId,
    String categoryId,
    String name,
    long priceMinor,
    String currency,
    long sourceRevision,
    Instant freshUntil
) {}

record IdPage(
    List<String> ids,
    long totalCount,
    Instant membershipFreshUntil,
    String sourceSnapshotToken
) {}

record FullPage(
    List<ProductCard> items,
    long totalCount,
    Instant freshUntil
) {}

interface CatalogReadRepository {
    // Repository tự kiểm tenant/visibility, ORDER BY có tie-breaker.
    // Nếu cần coherent snapshot, implement bằng DB snapshot tương ứng.
    FullPage findFullPage(QuerySpec query);
    IdPage findOrderedIds(QuerySpec query);
    List<ProductCard> findCardsByIds(QuerySpec query, List<String> ids);
}
~~~

**Các records/interfaces là ví dụ nghiệp vụ**, không phải classes có sẵn trong Spring. `findCardsByIds` được kỳ vọng trả những objects đáp ứng tenant/visibility scope nhưng **thứ tự từ DB không được mặc định**; caller sẽ reorder theo ID list.

### 13.2. Full-page service

~~~java
import org.springframework.cache.annotation.Cacheable;
import org.springframework.stereotype.Service;

@Service
class FullPageQueryService {
    private final CatalogReadRepository repository;

    FullPageQueryService(CatalogReadRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheNames = "queryFullPages",
        key = "@queryCacheKeys.page(#query)"
    )
    public FullPage search(QuerySpec query) {
        return repository.findFullPage(query);
    }
}
~~~

`queryCacheKeys` là **Spring bean do ứng dụng cung cấp**, tạo key canonical có đủ tenant, category, locale, currency, sorting, pagination, visibility scope và schema version. Để code chạy, cần triển khai bean này và cấu hình cache region `queryFullPages`.

Khi cache hit, method `repository.findFullPage` không chạy trong đường gọi proxy thông thường. Nhưng **Spring `@Cacheable` không tự kiểm `FullPage.freshUntil`**, trừ khi provider hoặc application có validator tương ứng. Nếu source age có hard bound, dùng wrapper kiểm deadline tại điểm phục vụ hoặc provider variable expiry được cấu hình đúng.

### 13.3. Cache ordered ID page

~~~java
import org.springframework.cache.annotation.Cacheable;
import org.springframework.stereotype.Service;

@Service
class IdPageQueryService {
    private final CatalogReadRepository repository;

    IdPageQueryService(CatalogReadRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheNames = "queryIdPages",
        key = "@queryCacheKeys.page(#query)"
    )
    public IdPage searchIds(QuerySpec query) {
        return repository.findOrderedIds(query);
    }
}
~~~

Hai methods có thể dùng cùng **string key value** vì nằm ở hai cache regions khác nhau, nhưng dùng prefix rõ cho vật lý Redis key giúp debug và tránh collision giữa serializers khi có custom manager.

### 13.4. Gọi qua Spring proxy, không self-invocation

Nếu class có `this.searchIds(query)` nội bộ, khi dùng Spring proxy mode thông thường lời gọi không qua interceptor và có thể chạy SQL mỗi lần. Tách `IdPageQueryService` khỏi response assembler hoặc inject proxy hợp lệ. Một `@Cacheable` unit test chỉ gọi method trực tiếp không chứng minh cache hoạt động.

### 13.5. TTL theo region không nằm trong annotation

~~~java
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;
import java.util.List;
import org.springframework.cache.Cache;
import org.springframework.cache.caffeine.CaffeineCache;
import org.springframework.cache.support.SimpleCacheManager;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class QueryCachesConfiguration {
    @Bean
    SimpleCacheManager cacheManager() {
        Cache fullPages = new CaffeineCache(
            "queryFullPages",
            Caffeine.newBuilder()
                .maximumSize(1_000)
                .expireAfterWrite(Duration.ofSeconds(20))
                .recordStats()
                .build()
        );
        Cache idPages = new CaffeineCache(
            "queryIdPages",
            Caffeine.newBuilder()
                .maximumSize(4_000)
                .expireAfterWrite(Duration.ofSeconds(15))
                .recordStats()
                .build()
        );
        Cache entities = new CaffeineCache(
            "productCards",
            Caffeine.newBuilder()
                .maximumSize(30_000)
                .expireAfterWrite(Duration.ofSeconds(30))
                .recordStats()
                .build()
        );

        SimpleCacheManager manager = new SimpleCacheManager();
        manager.setCaches(List.of(fullPages, idPages, entities));
        return manager;
    }
}
~~~

Cần bật `@EnableCaching` qua configuration thích hợp. Đây là **local Caffeine demo**, không phải Redis L2 hoặc multi-level cache tự động. `maximumSize` là giới hạn **mỗi cache instance**; TTL 15 giây cho ID pages và 30 giây cho entities **không thay thế** source absolute deadlines. Với RedisCacheManager, TTL per region phải cấu hình riêng bằng `RedisCacheConfiguration`.

### 13.6. Vì sao có cả `queryFullPages` và `queryIdPages` trong cùng lab?

Trong production, một request path có thể chọn **một** chiến lược theo use case hoặc chạy A/B test có quan sát. Nếu cùng một API lúc thì đọc full page, lúc thì ghép ID+entity tùy cache hit, phải thiết kế fallback và **không trả hai representations mâu thuẫn** trong cùng freshness/consistency contract.

Thường nên thử nghiệm độc lập các endpoints/traffic cohorts trước, đo rồi mới quyết định kết hợp hybrid.

## 14. Batch entity resolver: tránh N+1 và bảo toàn thứ tự

Nếu chỉ dùng `@Cacheable` trên `findById(id)` rồi gọi 20 lần, bạn đã tạo ra **20 logical lookups**; nếu cache lạnh, có thể thành 20 database queries. Cần một batch resolver biết kiểm nhiều IDs và truy vấn source theo batch.

### 14.1. Một adapter sử dụng Spring `Cache` API

~~~java
import java.time.Clock;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import org.springframework.cache.Cache;
import org.springframework.cache.CacheManager;

final class ProductCardBatchResolver {
    private final Cache cards;
    private final CatalogReadRepository repository;
    private final QueryCacheKeys keys;
    private final Clock clock;

    ProductCardBatchResolver(
        CacheManager manager,
        CatalogReadRepository repository,
        QueryCacheKeys keys,
        Clock clock
    ) {
        this.cards = Objects.requireNonNull(manager.getCache("productCards"));
        this.repository = repository;
        this.keys = keys;
        this.clock = clock;
    }

    List<ProductCard> resolve(QuerySpec query, IdPage page) {
        if (!clock.instant().isBefore(page.membershipFreshUntil())) {
            throw new StaleQueryPageException();
        }

        Map<String, ProductCard> byId = new HashMap<>();
        List<String> missing = new ArrayList<>();
        for (String id : new LinkedHashSet<>(page.ids())) {
            String key = keys.card(query, id);
            ProductCard cached = cards.get(key, ProductCard.class);
            if (cached != null &&
                    clock.instant().isBefore(cached.freshUntil())) {
                byId.put(id, cached);
            } else {
                missing.add(id);
            }
        }

        if (!missing.isEmpty()) {
            // Repository phải giới hạn số IDs và kiểm cùng tenant/scope.
            List<ProductCard> loaded =
                repository.findCardsByIds(query, missing);
            for (ProductCard card : loaded) {
                if (!query.tenantId().equals(card.tenantId())) {
                    throw new SecurityException("Cross-tenant card");
                }
                if (!clock.instant().isBefore(card.freshUntil())) {
                    continue; // Không publish snapshot đã quá hạn.
                }
                byId.put(card.id(), card);
                cards.put(keys.card(query, card.id()), card);
            }
        }

        List<ProductCard> ordered = new ArrayList<>();
        for (String id : page.ids()) {
            ProductCard card = byId.get(id);
            if (card == null) {
                throw new StaleQueryPageException();
            }
            ordered.add(card);
        }
        return List.copyOf(ordered);
    }
}
~~~

`QueryCacheKeys` và `StaleQueryPageException` là **các kiểu do ứng dụng tự định nghĩa**, không phải Spring APIs có sẵn. Ví dụ dùng `Cache.get(key, ProductCard.class)` của Spring, và tải **batch** những missing IDs thay vì gọi một query/ID.

### 14.2. Các giả định và giới hạn rất quan trọng

Đây là **skeleton giáo dục về batch loading**, chưa phải implementation consistency/authorization production-grade:

1. `CacheManager` ở đây chỉ một tầng. Nếu muốn Caffeine L1 + Redis L2, cần một coordinator riêng hoặc composite `Cache` implementation có semantics rõ.
2. `QueryCacheKeys.card` phải có scope chính xác; code chỉ kiểm tenant đơn giản, **chưa kiểm locale, price tier, active/visibility và query predicate/sort**.
3. `IdPage.membershipFreshUntil` có thể hết hạn **trong lúc batch fetch**; cần kiểm lại deadline trước khi trả nếu contract yêu cầu.
4. `repository.findCardsByIds` có thể trả duplicate/sai IDs; production phải kiểm returned IDs thuộc tập requested, scope, schema và missing/tombstones.
5. `cards.put` không atomic với DB commit/invalidation; loader cũ có thể ghi bản cũ sau invalidate. Cần revision guard/fencing hoặc contract stale cho phép.
6. Nếu cache provider lỗi mạng, `Cache.get` có thể ném exception; **không coi timeout là miss** nếu chưa có fallback budget.
7. Đọc tuần tự 20 keys từ Redis có thể chậm; cần multi-get/pipelining khi latency yêu cầu.
8. Method không tự đảm bảo response đúng SQL order khi giá/category đã đổi; cần requery/version validation ở điểm phục vụ.

### 14.3. Chống duplicate loading

Khi nhiều requests cùng hit ID list và miss `P101`, có thể có nhiều `findCardsByIds` song song. Dùng:

- Local per-key single-flight Caffeine/loading coordination nếu chỉ cần trong JVM.
- Bounded batch queue/coalescer theo tenant/scope, với deadline và backpressure.
- Cluster-level coordination nếu DB source budget yêu cầu, nhưng phải tính lease timeout/fencing/race.
- Rate-limited prewarming cho hot product keys.

**`@Cacheable(sync=true)` không phải distributed lock** xuyên nhiều pods; hỗ trợ cụ thể phụ thuộc cache provider. Một Redis outage khiến mọi pod fallback DB vô điều kiện có thể làm source bị quá tải.

### 14.4. Đừng cache giá hoặc quyền sai scope khi tái sử dụng entity

Nếu `ProductCard` chứa display price theo currency/price tier, entity key **phải chứa** những dimensions đó. Nếu response bị cá nhân hóa theo user, shared entity cache có thể không phù hợp; phải dùng projection public hoặc scope riêng bảo đảm authorization.

## 15. Hybrid caching: lưu ID list, projection, top-N hoặc cả hai có chọn lọc

Không nhất thiết mọi query dùng hoàn toàn full objects hoặc hoàn toàn IDs. Một thiết kế **hybrid** có thể chọn theo traffic và business contracts.

### 15.1. Full objects cho page phổ biến, IDs cho query long-tail

~~~text
Homepage /top-products?locale=vi
    -> full ProductCard page, TTL ngắn, rất nhiều lượt đọc.

/products?brand=...&filter=...&page=8
    -> ordered IDs + shared entity cards, TTL ngắn hơn.

/products/P123
    -> one entity/ProductDetail cache theo ID + scope.
~~~

Trang chủ 20 items được đọc hàng triệu lần có thể hiệu quả nhất bằng **một serialized page response nhỏ**. Các query long-tail có overlap cao có thể phù hợp ID pages vì entity cache tái sử dụng products.

### 15.2. Full-page “preview” + ID list

Một payload query có thể chứa cả IDs và **một số field tối thiểu**:

~~~json
{
  "ids": ["P101", "P205", "P309"],
  "preview": {
    "P101": {"name": "SSD 1TB", "thumbnail": "/img/P101.jpg"},
    "P205": {"name": "SSD 2TB", "thumbnail": "/img/P205.jpg"}
  },
  "membershipFreshUntil": "2026-12-05T02:00:20Z"
}
~~~

Điều này giảm lookups cho một số hot fields nhưng tạo **hai sources của cùng field** nếu entity cache cũng giữ name/thumbnail. Phải có revision/deadline riêng cho preview và rule rõ khi chúng mâu thuẫn. Nếu không, hybrid chỉ di chuyển lỗi stale sang format mới.

### 15.3. Materialized view cho query hẹp và ổn định

Một bảng “top sellers hôm nay” có thể được tính từ batch job và lưu **full top-20 DTO snapshot**. Khi job tạo revision mới, dùng versioned key:

~~~text
top:v3:tenant:42:day:2026-12-05:generation:83
top:v3:tenant:42:day:2026-12-05:currentGeneration -> 83
~~~

Reader cần chọn generation đáng tin và xử lý race giữa đọc pointer và full key; nếu pointer và payload nằm nhiều Redis keys không atomic, có thể thấy missing/wrong generation. Redis Cluster cross-slot constraints cũng cần được xét. Không coi một pointer cached ở L1 vô thời hạn là đủ để thấy thế hệ mới.

### 15.4. Chỉ cache hot queries

Truy vấn search tự do có hàng triệu permutations:

~~~text
q="ssd"
q="ssd nvme"
q="ssd nvme 1tb"
q="ssd nvme 1tb sale"
...
~~~

Nếu mỗi query chỉ được xem một lần, cache query pages có thể là **write amplification**: thêm serialization, memory, network writes nhưng ít hit. Cân nhắc admission threshold (“đọc lại ≥K lần mới lưu”), frequency sketch hoặc capped Caffeine/Redis regions.

Entity cache có thể vẫn có ích cho các products xuất hiện ở nhiều truy vấn, ngay cả khi query itself không được cache.

### 15.5. Chọn policy theo endpoint, không theo mong muốn đồng nhất mã nguồn

| Endpoint | Một chiến lược khởi đầu | Điều kiện đổi chiến lược |
| --- | --- | --- |
| Public top-20, ít variants | Full DTO page | Duplication/invalidations tăng hoặc cần live entity fields |
| Category browse với nhiều filters | IDs + entity cache | Entity hit thấp, nhiều lookups, p99 xấu |
| Public search long-tail | No query cache hoặc cache hot-only | Query repetition tăng, source SQL đắt |
| Personalized recommendations | Scope riêng, TTL ngắn hoặc bypass | Chứng minh auth/data isolation và reuse thật |
| Checkout eligible items | Source validation, không coi query cache là chân lý | Chỉ dùng cache làm hint để giảm UI latency |

Đây là **đề xuất để benchmark**, không phải preset áp cho mọi doanh nghiệp.

## 16. Concurrency: invalidate xong vẫn có thể bị loader cũ ghi đè

### 16.1. Race query page cũ được publish muộn

~~~mermaid
sequenceDiagram
    participant A as Query loader A
    participant D as Database
    participant W as Writer B
    participant Q as Query cache
    A->>D: SELECT ID page
    D-->>A: [P101, P205], snapshot at v10
    Note over A: Pause trước cache.put
    W->>D: COMMIT thay đổi category/price v11
    W->>Q: Invalidate query page/category
    A->>Q: PUT ID page v10 sau invalidate
    Note over Q: Membership cũ xuất hiện lại
~~~

`Cache.evict(queryKey)` và `Cache.put(queryKey,pageV10)` đều có thể thành công. Nếu put xảy ra **sau** event invalidation, old page vẫn có thể ở lại tới TTL. Full-page cache cũng có **cùng race**, chỉ khác payload.

### 16.2. Version-aware keys và atomic conditional publish

Một số kỹ thuật:

- **Generation-stamped query key:** cached page của generation 10 có key khác generation 11; reader chỉ dùng generation hiện hành.
- **Atomic version guard:** nơi publish so `queryGeneration`/revision floor với incoming value; reject phiên bản thấp. Phải kiểm và ghi trong một atomic unit của protected resource.
- **Per-key local epoch:** Caffeine loader chụp epoch trước khi load; nếu invalidation tăng epoch trước put, reject. Check epoch và local put phải atomic với handler.
- **Short bounded TTL:** chấp nhận stale trong một cửa sổ có định nghĩa, dùng khi strong consistency không khả thi/cần thiết.

Một guard chỉ nằm trong **entry vừa bị DEL/expired** có thể biến mất; Redis failover có thể làm mất write/metadata đã ACK. Không tuyên bố một Lua script check field `revision` trong empty key là bảo đảm global monotonicity tuyệt đối.

### 16.3. Race giữa ID page mới và entity cache cũ

~~~text
T0 DB commit P101 v12, query cache refresh ID page mới.
T1 Query cache có membership mới.
T2 Entity cache vẫn chứa ProductCard(P101) v11.
T3 Reader ghép ID mới với entity v11.
~~~

Một phiên bản ID page mới không tự chứng minh mọi entity value còn mới. Nếu query snapshot metadata cung cấp minimum required entity revision cho từng ID, reader có thể reject lower revisions; nhưng metadata đó tăng kích thước và phải được cấp bởi nguồn nhất quán. Với most public browse pages, **deadline + event invalidation** có thể đủ nếu business chấp nhận bounded staleness.

### 16.4. Thứ tự invalidate và DB commit

Xóa cache trước khi database commit có thể khiến reader miss, đọc **dữ liệu cũ committed**, rồi refill cache ngay trước commit mới. Một pattern bền hơn:

~~~text
BEGIN DB TRANSACTION
    UPDATE product ...
    INSERT outbox ProductChanged(...)
COMMIT

relay event sau commit -> invalidation query/entity regions
~~~

Ngay cả pattern này vẫn có **propagation lag** và race in-flight loaders; event versioning và publication guards là phần bổ sung khi cần. `@CacheEvict(beforeInvocation=false)` sau method thành công không tự đồng nghĩa sau DB transaction commit nếu transaction/proxy order khác.

### 16.5. Out-of-order và duplicate events

~~~text
ProductChanged(P101, rev=12) xử lý trước.
ProductChanged(P101, rev=11) tới muộn.
~~~

Nếu consumer nhận rev=11 rồi **viết lại object rev=11** hoặc rebuild query từ snapshot cũ, cache có thể lùi. Thiết kế idempotent invalidation, per-aggregate revision checks, event deduplication và source re-read theo đúng version boundary. Nếu chỉ `DEL` vô điều kiện, duplicate thường gây thêm misses thay vì value regression, nhưng vẫn cần bảo vệ source trước stampede và xử lý overlapping generations.

### 16.6. Stampede sau broad query invalidation

Khi một event `CatalogChanged` làm clear 50.000 cached query keys, hàng nghìn requests có thể đồng thời query DB. Bảo vệ bằng:

1. Targeted invalidation theo tags/predicate nếu có thể.
2. Single-flight theo query key **trong** mỗi pod.
3. Coordination/retry budget theo cụm nếu source capacity đòi.
4. Bounded query concurrency/connection pool và timeout.
5. Jitter TTL/warmup có giới hạn, không vượt hard freshness budget.

**Không đặt một global lock cho mọi search query** nếu nó tạo head-of-line blocking lớn. Cần scoped coordination và quan sát contention.

## 17. Source query, ORM và batching: cache tốt không chữa SQL kém

### 17.1. Full-page load cần dùng đúng projection

~~~sql
SELECT p.id, p.name, p.price_minor, p.currency, p.revision
FROM product p
WHERE p.tenant_id = :tenant
  AND p.category_id = :category
  AND p.active = true
ORDER BY p.price_minor ASC, p.id ASC
LIMIT :limit OFFSET :offset;
~~~

Đây là ví dụ cho query full-page DTO. Một số ứng dụng chạy thêm `COUNT(*)` để tạo `totalCount`; count có thể đắt và xảy ra từ source snapshot khác với page query nếu transaction không nhất quán. **Cache cả count metadata** phải chấp nhận stale policy phù hợp.

### 17.2. ID-only load giảm bytes từ DB nhưng chưa chắc giảm DB CPU

~~~sql
SELECT p.id
FROM product p
WHERE p.tenant_id = :tenant
  AND p.category_id = :category
  AND p.active = true
ORDER BY p.price_minor ASC, p.id ASC
LIMIT :limit OFFSET :offset;
~~~

Chỉ SELECT ID làm result row nhỏ hơn, nhưng database vẫn phải **filter/sort/join/scan index** để tìm top-N, và có thể mất khả năng dùng covering index tùy schema/planner. Không suy rằng SQL chỉ SELECT id luôn nhanh gấp N lần. Dùng `EXPLAIN (ANALYZE, BUFFERS)` trong lab được phép, quan sát plan và actual rows/IO.

### 17.3. Batch load entities bằng ID

~~~sql
SELECT id, tenant_id, category_id, name, price_minor,
       currency, revision
FROM product
WHERE tenant_id = :tenant
  AND id IN (:ids)
  AND active = true;
~~~

Một lần SQL batch giúp tránh N+1, nhưng phải:

- Bind parameter safely, không nối chuỗi ID trực tiếp vào SQL.
- Giới hạn batch size, không gửi vô hạn IDs.
- Xử lý vendor limits/driver parameter binding.
- Reorder kết quả theo ordered ID page tại application.
- Xử lý missing/deleted/hidden IDs, không làm giảm quyền kiểm tra.
- Với nhiều tenants/visibility scopes, không batch chung khi query semantics khác.

### 17.4. ORM lazy loading có thể phá lợi ích full page

Nếu full page chứa JPA entities có lazily loaded relationships, serializer có thể trigger thêm SQL mỗi item hoặc ném lỗi session. Dùng **explicit DTO projection** và xác định query shape; không serialize toàn entity graph vào Redis chỉ vì type hệ thống cho phép.

### 17.5. Search index là một nguồn khác với DB

Nếu ID list đến từ Elasticsearch/OpenSearch/search index eventual consistent, còn ProductCard đến từ PostgreSQL, hai nguồn có thể **lệch thời điểm**. Một ID được search index trả có thể đã bị xóa/ẩn trong DB; một sản phẩm mới đã commit có thể chưa được index. Thiết kế index lag, visibility revalidation và query snapshot semantics, không coi ID list là sự thật tuyệt đối về trạng thái DB.

## 18. Negative caching, partial cache và thất bại nhiều tầng

### 18.1. Phân biệt “không có kết quả truy vấn” và “cache miss”

~~~text
Query cache MISS:
  Chưa có snapshot hợp lệ cho filter/category/page này.

Query result EMPTY:
  Source đã xác nhận truy vấn hợp lệ hiện trả zero items.

Entity NOT_FOUND:
  DB xác nhận ID được hỏi không còn tồn tại hoặc không visible
  trong scope hiện hành; phải phân biệt hai kết luận này.

Cache UNAVAILABLE:
  Redis timeout/connection hoặc codec lỗi; không thể coi là MISS.

Source UNAVAILABLE:
  DB/search index không trả được kết quả đáng tin; không kết luận EMPTY.
~~~

Không ghi một empty ID list vào cache chỉ vì database timeout, vì sau khi nguồn phục hồi người dùng vẫn có thể thấy “không có sản phẩm”. Empty-result caching có thể hữu ích cho query hiếm, nhưng phải có **TTL riêng, source validation và invalidation khi sản phẩm mới đủ điều kiện xuất hiện**.

### 18.2. Empty query có thể nhanh chóng thành non-empty

~~~text
T0 Query category=ssd,brand=newbrand -> EMPTY.
T1 Cache EMPTY, TTL=5 phút.
T2 Writer thêm P999 thuộc newbrand.
T3 Query vẫn trả EMPTY vì cache chưa invalidated.
~~~

Ngay cả khi một cached page rỗng không có “IDs phụ thuộc”, việc insert mới vẫn thay membership. Đừng suy query rỗng không cần invalidation.

### 18.3. Nếu entity cache miss giữa một ID page còn fresh

Thiết kế quyết định **đọc DB theo batch** hoặc dùng Redis L2 trước; nếu đọc DB trả not-found, ID page có thể stale. Nhưng khi cache entity unavailable, retry tùy theo source/circuit breaker và deadline. Không biến 500 IDs thành 500 independent retries tới một Redis node đang lỗi.

### 18.4. Cache poisoning và schema mismatch

Nếu query ID page được ghi bằng schema v4 nhưng service deploy dùng serializer v5, decoder có thể bỏ qua field `membershipFreshUntil` hoặc sort semantics. Đây là lỗi schema, **không phải bằng chứng query trả empty**. Cần version namespace, fail closed cho data nhạy cảm, và fallback có rate limit khi delete/reload.

### 18.5. L1/Caffeine, L2/Redis và nguồn có những lỗi khác nhau

| Lỗi | Hệ quả với full page | Hệ quả với ID + entities |
| --- | --- | --- |
| Redis L2 unavailable, Caffeine L1 hit | Có thể trả page nếu hợp đồng freshness cho phép | Cần đủ entity L1 hoặc bounded fallback |
| Query key Redis evicted | Reload nguyên page query | Reload ID page, entity keys có thể vẫn hit |
| Một entity key Redis evicted | Full page unaffected cho đến deadline/invalidation | Một ID resolver miss, có thể batch source load |
| Source query timeout | Không thể refresh full page | Không thể refresh ID membership |
| Source entity batch timeout | Không liên quan khi page đã cache full | Có thể thiếu một số IDs; policy partial/requery/error |
| Redis failover lùi snapshot | Full page có thể lùi version | Query IDs và object versions có thể lùi **không đồng bộ** |
| Broad invalidation | Nhiều pages cold miss | Nhiều ID pages cold miss; entity cache có thể vẫn warm |

Với Redis failover/replication, cache loss hoặc state regression là rủi ro có thật trong mô hình replication bất đồng bộ; không xem cached revision là nguồn chân lý.

## 19. Benchmark hai chiến lược bằng workload và correctness metrics

### 19.1. Mô hình chi phí có điều kiện

Gọi:

- `R`: số requests/s tới một endpoint query.
- `H_q`: query-cache hit ratio.
- `N`: số IDs trung bình mỗi page.
- `H_e`: entity-cache hit ratio **trong những entity lookups thực tế xảy ra**, tính theo tầng đang xét.
- `S_q`: serialized full-page size.
- `S_i`: serialized ID-page size.
- `S_e`: serialized entity size trung bình.

Mô hình đơn giản khi **query-cache full page hit**:

\[
\text{Full-page data read bytes/request} \approx S_q
\]

Với ID-list hit, nếu mọi entity misses ở Caffeine cần Redis L2 và bỏ qua batching compression:

\[
\text{ID strategy bytes/request} \approx
S_i + N(1-H_{\mathrm{L1,entity}}) S_e
\]

Đây là **lượng bytes logic đọc tại remote entity tier**, không phải đo tổng network thực tế: protocol overhead, Redis key bytes, value compression, partial data, cache batching và retry đều có thể thay đổi. Nó cho thấy **ID list nhỏ không tự đảm bảo tổng bytes nhỏ** khi entity L1 hit thấp.

### 19.2. Mô hình số lần source query

Với full-page cache, bỏ qua refresh/invalidation retries:

\[
\mathrm{QueryLoads/s} \approx R(1-H_{\mathrm{fullPage}})
\]

Với ID strategy:

\[
\mathrm{IdQueryLoads/s} \approx R(1-H_{\mathrm{idPage}})
\]

Và số ID entries cần nạp thêm sau entity cache:

\[
\mathrm{EntityMisses/s} \approx R N (1-H_{\mathrm{entity}})
\]

**EntityMisses không bằng số DB queries.** Một batch resolver có thể hợp nhất 20 missing entities vào một SQL query; trong khi per-ID repository có thể tạo 20 queries. Concurrency, duplicate loads, TTL refresh, failed DB fetches và caching admission làm mô hình thực tế khác.

### 19.3. Ma trận workload để benchmark

| Workload | Full page có thể thuận lợi | ID + entities có thể thuận lợi |
| --- | --- | --- |
| 80% requests cùng một page, DTO 4 KiB | Rất ít reads, deserialize nhanh | Extra ID + entity lookups có thể dư |
| 100.000 query variants, overlap 80% | Duplication cao, cache churn | Entity reuse lớn, query ID lists nhỏ |
| 100.000 query variants, overlap ~0% | Không lưu quá nhiều page vẫn tốt hơn | Entity cache cũng cold, extra lookups |
| Read 95%, write 5% chỉ đổi tên không dùng filter/sort | Full pages nhiều bản cũ cần invalidation | Update entity một lần, ID list có thể giữ |
| Price filter/sort thay liên tục | Full pages nhanh stale | ID list cũng stale membership/order |
| Redis L2 RTT cao, L1 entity hit thấp | Một GET full page lợi thế | Nhiều remote lookups tốn p99 |
| Local L1 entity hit cao, Redis data memory hạn chế | Full page duplication đáng kể | Local object reuse có lợi |

### 19.4. Các metrics phải tách theo loại cache

| Nhóm | Metrics | Vì sao |
| --- | --- | --- |
| Query region | Hit/miss, admission, eviction, TTL expiry, size/bytes, query key cardinality | Query có thật được đọc lại không? |
| Entity region | Hit/miss trên ID lookups, distinct IDs, entity evictions, schema size | Reuse objects có hiệu quả không? |
| Redis | GET/MGET/pipeline QPS, bytes, p50/p95/p99, used memory, evictions, timeouts | Round trips và capacity |
| JVM | Caffeine stats, heap/GC, deserialize allocations, CPU | Object reuse có giảm tổng chi phí không? |
| Source | DB query QPS, batch size, rows scanned, execution plans, connection pressure | N+1 và query miss có gây tải không? |
| Correctness | Query membership age, source revision mismatch, out-of-order sort, missing IDs | Response có còn đúng với query/filter không? |
| Resilience | Stale-fill rejected, retries, single-flight coalescing, circuit-breaker events | Cache stampede và outage behavior |
| User impact | End-to-end p50/p95/p99, error rate, totalCount mismatch | Kết quả thật của UX/API |

Không đưa raw search text, tenant ID, product ID hoặc full cache keys vào metrics labels có cardinality cao. Chọn cache region, provider/tier, key schema version, status, error category; điều tra key cụ thể bằng sampled traces có kiểm soát.

### 19.5. Quy trình benchmark công bằng

1. Dùng **cùng dataset, source schema, sorting, filters, public/private scopes và freshness budget**.
2. Seed 500–5.000 query pages với các mức overlap kiểm soát.
3. So ba phương án: full page, ID page+entity cache, và no query cache/batch DB baseline.
4. Chạy read-only baseline; sau đó thêm writes ảnh hưởng projection, filters, sort và category.
5. Đo warm cache, cold cache, mixed 50%/90% entity hit, Redis failover.
6. Đếm mọi truy vấn DB, cả `SELECT COUNT` và batch entity loads; không chỉ số lần method `@Cacheable` miss.
7. Đo memory thực Redis/Caffeine, không chỉ JSON bytes.
8. Kiểm **response membership/order, revision, totalCount, visibility**; nếu policy sai, hiệu năng tốt không có giá trị.
9. Giữ workload/time window tương đương; chạy đủ lâu để eviction/TTL xuất hiện.
10. Ghi rõ **residual stale window** và chi phí reconciliation/invalidation của mỗi chiến lược.

### 19.6. Điểm hòa vốn không chỉ là memory

Ngay cả khi ID+entity giảm Redis memory 80%, nó có thể tăng:

- CPU parse nhiều values.
- Network requests và p99 ở cache cold.
- Source DB QPS khi entity misses.
- Invalidation coordination và operator complexity.
- Missing IDs/cursor discrepancies cần requery.

Nếu những chi phí ấy lớn hơn lợi ích memory, **full DTO page hoặc bỏ query cache** có thể là lựa chọn đúng hơn. Quyết định dựa trên end-to-end SLO và correctness, không chỉ số key/bytes.

## 20. Bộ kiểm thử đúng đắn và độ bền của hai chiến lược

### 20.1. Test A — cùng query key phải cho cùng identity

~~~text
Given:
  Query Q1 = tenant 42, category ssd, brand [A,B], sort price ASC,
             locale vi, currency VND, page 1, size 20.
  Query Q2 = cùng logical query nhưng brand input thứ tự [B,A].
Then:
  Canonicalize về cùng key nếu brand là set filter.
  Q1 và Q2 phải không trộn với tenant 99/currency USD.
~~~

Kiểm key encoder chống delimiter collisions và invalid input. Nếu `brand` có order-dependent semantics, Q1/Q2 **không** được gộp; quy tắc cần xuất phát từ business behavior.

### 20.2. Test B — full page snapshot hit/miss/expiry

~~~text
T0: Query Q miss cache -> repository.findFullPage gọi 1 lần.
T1: Query Q hit -> repository không gọi lại.
T2: Tiến clock/ticker qua expiration -> query reload.
T3: Page sourceFreshUntil đã quá hạn dù provider TTL còn ->
    service không được phục vụ như bản mới.
~~~

Với Caffeine, dùng fake `Ticker` trong unit test; với Redis, dùng test server và kiểm physical key/TTL theo serializer đúng. Test **qua Spring proxy** để xác nhận `@Cacheable` thực sự được áp dụng.

### 20.3. Test C — ID page và entity cache nóng

~~~text
1. Tải Q -> IDs [P101,P205,P309].
2. Tải ba ProductCards vào entity cache, đúng tenant/locale/currency.
3. Gọi Q lần nữa.
4. Assert:
   query DB loads = 0 ở lần hai,
   entity DB loads = 0,
   order [P101,P205,P309] được giữ,
   totalCount/cursor không bị thay đổi ngoài contract.
~~~

Đo Redis operations: một ID-page hit và một số entity cache hits, không mặc định chỉ một network request nếu Caffeine L1 chưa có.

### 20.4. Test D — entity cache cold, batch DB loading

~~~text
1. Query IDs đã cache [P101, P205, ..., P120].
2. Entity cache trống.
3. Một request resolve 20 IDs.
4. Assert: repository.findCardsByIds được gọi một lần/chia batch có giới hạn,
   không tự phát 20 SELECT riêng nếu implementation contract là batch.
5. Assert response order đúng IDs, dù DB trả rows đảo thứ tự.
~~~

Thử thêm entity IDs trùng trong input nếu query semantics cho phép, đảm bảo dedup loading **không làm mất intended output order**.

### 20.5. Test E — entity field đổi nhưng query order không phụ thuộc

~~~text
Given: Query IDs được sort theo stable creationDate, không dùng name.
When: DB commit đổi name của P101, event invalidate entity P101.
Then: ID membership có thể giữ nguyên theo contract,
      entity resolver tải name mới,
      không bắt buộc clear toàn bộ query region.
~~~

Đây là trường hợp ID strategy có lợi rõ: một thay đổi **projection-only** không phải làm hàng trăm query pages reload nếu chúng không phụ thuộc field thay đổi.

### 20.6. Test F — giá đổi làm order và page boundary thay

~~~text
Given: IDs trang 1 theo giá: [P101(100), P205(200), P309(300)].
When:  P999 từ trang 2 giảm giá xuống 50, DB commit.
Then:  Correct page 1 = [P999, P101, P205].
Assert:
  Chỉ evict P999 entity mà giữ ID page cũ KHÔNG đạt.
  Query invalidation/rebuild phải tạo đúng ordered page.
~~~

Trường hợp này bắt được lỗi “chỉ track query dependencies bằng những IDs đã xuất hiện”. `P999` chưa ở trang 1 nhưng update của nó **ảnh hưởng trang 1**.

### 20.7. Test G — delete/visibility change sau ID-page cache

~~~text
1. Cache ID page có P205.
2. DB xóa hoặc ẩn P205 theo tenant/visibility policy.
3. Cache entity P205 bị invalidated.
4. Resolve P205 từ source -> không available cho scope.
5. Assert:
   Không phục vụ ProductCard P205 cũ cho client.
   Response theo API policy: requery hoặc documented partial/error.
   totalCount, hasNext, cursor không bị âm thầm sai.
~~~

Đối với authorization, policy phải **fail closed** nếu không xác minh được scope; đừng dùng stale cache value để “hoàn thành đủ 20 items”.

### 20.8. Test H — loader cũ ghi sau event invalidation

~~~text
1. Query loader A đọc DB -> ID page version/generation 10.
2. Pause A trước cache.put.
3. Writer commit update ảnh hưởng predicate -> generation 11.
4. Invalidation đã được xử lý.
5. Resume A.
6. Assert: không đưa generation 10 trở lại cache mà readers dùng.
~~~

Thiết lập bằng latch/barrier và fake repository để tạo thứ tự **deterministic**, không chỉ gọi `Thread.sleep` rồi hy vọng tạo race. Test cho cả full-page và ID-page strategy.

### 20.9. Test I — out-of-order change events

~~~text
1. ProductChanged(P101,rev=12) đến trước.
2. ProductChanged(P101,rev=11) đến sau.
3. Assert: cache không lùi về entity v11 hoặc query generation cũ.
4. Duplicate rev=12 phải an toàn/idempotent.
~~~

Nếu policy là xóa key và reload source, kiểm **source load budget** khi duplicate events tới hàng nghìn lần; xóa idempotent về semantics không đồng nghĩa miễn phí về hiệu năng.

### 20.10. Test J — 100 requests cùng miss một hot query

~~~text
Given: Query Q rất nóng, TTL vừa hết.
When: 100 API requests đồng thời cần Q.
Then:
  Local single-flight và source bulkhead giữ query/source load
  trong ngân sách cho phép.
  Không tạo 100 large DB sorts/COUNT không giới hạn.
  Retry bounded; response đúng deadline/consistency contract.
~~~

Thử trên **8 pods** để chứng minh local `sync=true` không tự tạo distributed single-flight. Với IDs strategy, còn kiểm duplicate entity batch loads.

### 20.11. Test K — Redis unavailable, Caffeine warm/cold

~~~text
Warm L1:
  Caffeine có Q và entities còn fresh -> có thể phục vụ nếu contract cho phép.

Cold L1:
  Redis timeout -> phải phân biệt UNAVAILABLE với MISS.
  Source fallback chỉ có giới hạn concurrency/deadline; không flood DB.
~~~

Không ghi empty query results khi Redis unavailable, và không return NotFound chỉ vì Redis trả exception.

### 20.12. Test L — schema, tenant và localization

~~~text
Q(tenant=42,locale=vi,currency=VND) -> public ProductCard bản tiếng Việt.
Q(tenant=99,locale=en,currency=USD) -> scope khác.

Assert:
  Không sử dụng nhầm entity key giữa hai queries.
  Không deserialize DTO v4 như v5 thiếu trường bắt buộc.
  Query key khác khi filter/sort/page/scope khác.
  Không cache internalCost/PII trong public projections.
~~~

### 20.13. Test M — pagination changes giữa các trang

~~~text
1. Reader lấy cached page 1 từ t0.
2. Writer thêm P999 vào đầu sort order tại t1.
3. Reader lấy page 2 từ t2.
4. Quan sát duplicates/skips với offset pagination.
5. Thử keyset cursor có tie-breaker và snapshot token nếu nguồn hỗ trợ.
6. Ghi rõ residual anomalies trong API contract.
~~~

Đừng tuyên bố keyset pagination một mình tạo transaction snapshot khi sorting fields vẫn có thể bị update.

### 20.14. Test N — đo memory, network và tail latency

~~~text
Scenario 1: 1.000 query pages, 90% overlap, 95% entity L1 hit.
Scenario 2: 1.000 query pages, 5% overlap, 10% entity L1 hit.
Scenario 3: 100.000 mostly-once queries, active write load.

For each:
  full page vs ID page + entity vs no-query-cache.
  measure Redis bytes, retained memory, app GC, source QPS,
  p50/p95/p99, missing IDs, stale membership and order errors.
~~~

Thử value size nhỏ/lớn và Redis cluster topology có thật; kiểm hiệu năng thay đổi khi mảng IDs tăng từ 20 lên 200/2.000. Không lấy benchmark ở một laptop với mọi object đã warm để suy kết quả production.

## 21. Bài thực hành tổng hợp: xây API catalog với hai chiến lược query cache

### 21.1. Bối cảnh lab

Bạn triển khai module **DATA_CACHING** cho catalog có:

- PostgreSQL chứa **500.000 products** thuộc 50 tenants, nhiều categories/brands.
- 8 Spring Boot pods, Caffeine L1 per pod và Redis L2 dùng chung.
- 20.000 distinct query pages có thể xuất hiện/ngày; 500 hot query pages chiếm phần lớn lượt đọc.
- Một `ProductCard` serialized trung bình 1,2 KiB; một ID serialized trung bình 24 bytes theo phép đo giả định.
- Mỗi trang có 20 items, sorting theo giá hoặc mức độ phổ biến; API trả `totalCount` và cursor.
- Giá cập nhật hàng phút, description cập nhật ít hơn, product visibility có thể thay đổi ngay.
- Một số search queries có 80% overlap về product IDs, một số khác gần như không overlap.
- Display catalog cho phép bounded stale theo budget được đồng ý; **checkout và permissions** luôn cần nguồn nghiệp vụ đáng tin.

Team đang cân nhắc:

**Thiết kế A:**

~~~text
Redis/Caffeine queryFullPages:
  (QuerySpec) -> FullPage<ProductCard>
  TTL region ban đầu 15 giây.
~~~

**Thiết kế B:**

~~~text
Redis/Caffeine queryIdPages:
  (QuerySpec) -> IdPage(ids, totalCount, metadata)
  TTL region ban đầu 15 giây.

Redis/Caffeine productCards:
  (tenant,scope,locale,currency,id) -> ProductCard
  TTL region ban đầu 30 giây.
~~~

TTL là **giả định để khởi đầu thử nghiệm**, không phải bảo đảm freshness cuối cùng. Nếu API price budget 5 giây, cả hai thiết kế phải thêm source age/revision checks hoặc rút thời gian/đổi representation.

### Nhiệm vụ A — xây query descriptor và cache keys

Tạo canonical `QuerySpec` có:

~~~text
tenantId, auth/visibility scope, locale, currency,
categoryId, brandIds, price range, activeOnly,
sortField, sortDirection, tieBreaker,
page/size OR cursor,
querySchemaVersion.
~~~

Kiểm:

1. Hai tổ hợp brand inputs cùng set sinh **cùng key**.
2. Queries khác tenant/currency/visibility sinh **key khác**.
3. Default values được normalize trước khi hash.
4. User-controlled raw search text được canonicalize/giới hạn độ dài.
5. Không đưa sensitive token, email hoặc thông tin riêng tư vào metric labels.

### Nhiệm vụ B — cài đặt thiết kế A

~~~text
@Cacheable(queryFullPages, queryKey)
    -> source returns full ProductCard page with total/count
    -> immutable DTO, sourceReadAt/freshUntil
    -> Redis/Caffeine with TTL and bounded capacity
~~~

Đo:

- Thời gian/bytes của một full-page cache hit.
- Serialized page size theo page size 20/50/100.
- Số object copies khi cùng P101 ở 200 query pages.
- Số cached pages phải invalidate khi P101 đổi name/price/category.

### Nhiệm vụ C — cài đặt thiết kế B

~~~text
@Cacheable(queryIdPages, queryKey)
    -> query DB/search trả ordered IDs + total + membership deadline.

BatchResolver:
    -> multi-get entity cards
    -> batch DB load missing IDs with tenant/scope validation
    -> reorder exactly theo ID page
    -> validate data age, membership và sort
    -> serve hoặc requery/fail theo contract.
~~~

Đo:

- Query ID page bytes.
- Entity cache distinct-ID reuse/hit ratio.
- Redis GET/MGET/pipeline count và total bytes.
- DB batch SQL queries thay vì N+1.
- Number of missing/deleted IDs và page requery rate.

### Nhiệm vụ D — viết ba timeline lỗi

**Timeline 1 — sửa field không ảnh hưởng membership:**

~~~text
T0 Query IDs [P101, P205, P309] theo createdAt.
T1 Writer sửa ProductCard(P101).name, commit.
T2 Entity cache invalidate P101.
T3 Query IDs vẫn có thể dùng nếu sort/filter/visibility không đổi
   và membership deadline chưa hết.
~~~

**Timeline 2 — sửa giá ảnh hưởng sort:**

~~~text
T0 Query IDs page 1 theo price: [P101,P205,P309].
T1 Writer giảm giá P999 để vào top 3.
T2 Nếu chỉ evict entity P999, ID page cũ vẫn sai.
T3 Cần query invalidation/generation/rebuild.
~~~

**Timeline 3 — loader cũ tới muộn:**

~~~text
T0 Loader A đọc full/ID page từ source.
T1 Writer commit mới và consumer invalidate queryKey.
T2 A mới cache.put kết quả cũ.
T3 Bản stale fill có thể được phục vụ nếu không có guard.
~~~

Cho mỗi timeline, ghi **invariant, cơ chế phòng vệ, chi phí và residual risk**.

### Nhiệm vụ E — thiết kế invalidation theo domain events

Phát event `ProductChanged(tenant,id,oldCategory,newCategory,changedFields,revision)` từ outbox sau DB commit. Xây rule:

| Event field | Entity cache | Query page cache |
| --- | --- | --- |
| `name` | Evict/refresh relevant entity projection | Nếu search text/sort phụ thuộc name, invalidate affected queries |
| `priceMinor` | Evict/refresh price DTO | Price filter/sort/range pages có thể đổi |
| `categoryId` | Evict entity category | Old và new category queries có thể đổi |
| `active/visibility` | Evict entity and enforce authorization | Relevant query scopes phải invalidate/revalidate |
| New product | Cache entity khi được đọc | Query có thể bị ảnh hưởng dù không chứa product ID trước đó |
| Delete product | Tombstone/not-found policy | Query ID pages chứa ID và affected filters/ranges |

Đánh giá **coverage của invalidation index**: chỉ query pages đang chứa ID chưa đủ với inserts/price changes có thể đưa object mới vào page. Nếu predicate coverage khó, chọn broad invalidation theo region/tag hoặc TTL ngắn theo business contract.

### Nhiệm vụ F — benchmark capacity và độ trễ

Chạy ba biến thể:

1. Full DTO pages, fixed TTL + bounded size.
2. ID pages + entity cache, multi-get/pipelining + DB batch loader.
3. Không query cache, DB query mỗi request (baseline có index đúng).

Với mỗi biến thể, đo ở các điều kiện:

~~~text
Warm cache, read 95%, write 5%.
Cold start sau rolling restart.
Entity L1 hit 95%, 50%, 10%.
Queries overlap cao và overlap thấp.
Hot page hết TTL trên 8 pods cùng lúc.
Redis timeout/failover và DB source pressure.
User requests page 1 -> page 2 khi writer thêm sản phẩm.
~~~

Kết quả bắt buộc có **DB SQL queries per API call** và `totalCount`/sort correctness bên cạnh p99. Không chỉ so memory mà bỏ chi phí recomposition.

### Nhiệm vụ G — chọn architecture và ghi ADR

~~~text
Context:
  Query variants, overlap, serialized object size,
  read/write patterns, source query cost, staleness contract.

Decision:
  Full page / ID list + entity / hybrid / no query cache.

Cache identity:
  QuerySpec canonicalization, object key projection/scope,
  schema version, ordered IDs, count/cursor metadata.

Consistency:
  FreshUntil, membership vs entity revision,
  DB snapshot semantics, invalidation dependency coverage.

Failure behavior:
  Deleted ID, missing entity, Redis unavailable,
  stale-fill race, out-of-order event, cache stampede.

Capacity and performance:
  Redis bytes, Caffeine heap, query/entity hit rates,
  p50/p95/p99, DB QPS, batch size, retry budget.

Rollout:
  Compare canary traffic, correctness probes,
  rollback to source query when cache assumptions fail.
~~~

**Đáp án tốt** phải cho thấy trong điều kiện nào chuyển từ full page sang ID list hoặc ngược lại, dựa trên measurements, chứ không chỉ ghi “dùng Redis vì nhanh”.

## 22. Runbook: khi query cache nhanh nhưng trả danh sách sai

### 22.1. Người dùng thấy giá mới nhưng sản phẩm sai vị trí

**Dấu hiệu:** ID strategy đã refresh `ProductCard.price`, nhưng sorted ID list cũ vẫn giữ vị trí theo giá trước update.

**Điều tra:**

1. Query sort field có dùng `priceMinor` không?
2. Query page được tạo ở thời điểm nào; `membershipFreshUntil` và `queryGeneration` là gì?
3. Writer đã gửi change event nào và query invalidator nhận chưa?
4. Có page khác chứa một product **chưa từng nằm trong cached page** nhưng bây giờ đủ filter không?
5. Source DB/search index đã phản ánh commit chưa?
6. Invalidation có đến Caffeine L1 của mọi pod không?

**Hướng xử lý:** invalidate/requery các query pages chịu ảnh hưởng hoặc sử dụng source/versioned query snapshot protocol. Chỉ refresh entity price không giải quyết query ordering.

### 22.2. Page có 18 items dù `size=20`

**Dấu hiệu:** cached ID page có 20 IDs nhưng resolver không tìm được hai objects vì delete/visibility change.

**Điều tra:** missing IDs là cache expiration, Redis timeout, DB not-found hay authorization denial? Query page còn hợp lệ theo membership policy? Có cursor/totalCount đáng tin không?

**Hướng xử lý:** requery page khi contract yêu cầu đúng 20 items; hoặc áp partial result có tài liệu rõ. Không âm thầm lấy 2 objects cache stale từ một tenant/visibility khác.

### 22.3. Redis memory giảm nhưng API p99 tăng

**Dấu hiệu:** chuyển full page sang ID list, Redis retained bytes giảm 70%, nhưng p99 từ 20 ms lên 90 ms.

**Kiểm tra:**

- Entity Caffeine hit ratio có thấp không?
- Có đang gọi 20 Redis GET **tuần tự**?
- Redis Cluster có phải route nhiều shards hay không?
- DB loader có N+1 query khi một số entity miss?
- JSON decode của 20 values gây heap/GC tăng?
- Bounded batch loader có đang queue chờ quá lâu?

**Hướng xử lý:** batch reads, prewarm hot entities có giới hạn, tối ưu DTO, kiểm cluster routing hoặc dùng full-page cache cho các hot pages nếu p99 quan trọng hơn memory.

### 22.4. Một lần update làm toàn bộ cache cold

**Dấu hiệu:** `ProductChanged` khiến tất cả query keys bị clear, DB QPS spike.

**Kiểm tra:** invalidation scope quá rộng? Có cache tags/category buckets không? Source concurrency/circuit breakers có guard? Query key cardinality và TTL đồng loạt có gây thundering herd?

**Hướng xử lý:** targeted invalidation theo predicate khi đúng đắn khả thi, generation namespaces theo region cụ thể, per-key single-flight và rate-limited recovery. Không “cứ tăng TTL” nếu source freshness budget đang bị vi phạm.

### 22.5. Một số pod vẫn thấy trang cũ sau event

**Dấu hiệu:** Redis query key đã xóa, Pod A Caffeine L1 đã invalidated, Pod B vẫn hit old query page.

**Kiểm tra:** event fanout/pod offline, TTL của local cache, Redis client tracking reconnect, query key canonicalization/versions, sourceReadAt.

**Hướng xử lý:** thiết kế local event delivery/reconciliation/version validation phù hợp; nếu event có thể mất, TTL phải giới hạn residual staleness hoặc reader cần kiểm version từ nguồn đáng tin.

### 22.6. Cache result đúng nhưng tổng số `totalCount` sai

**Dấu hiệu:** entity count đã thay sau insert/delete; cached ID list giữ total cũ hoặc count lấy từ một DB snapshot khác.

**Hướng xử lý:** coi count/facets là một phần **query result metadata** có freshness và invalidation riêng. Nếu count là approximate theo product requirements, thể hiện điều đó trong API; không ghi count là số tuyệt đối khi index/eventual consistency không hỗ trợ.

### 22.7. Redis/cache error bị diễn giải thành empty query

**Dấu hiệu:** trong Redis outage, endpoint trả `{"items":[],"totalCount":0}` nhanh và tiếp tục như vậy khi Redis hồi phục.

**Hướng xử lý:** phân loại MISS/EMPTY/UNAVAILABLE thành states khác nhau, cache error handler không nuốt exception thành empty success, fallback source có budget, và không ghi negative query snapshot dựa trên timeout.

### 22.8. Chính sách cần thay đổi khi số query variants tăng

Đo số **distinct cached query keys** trong một khoảng thời gian và tỷ lệ mỗi key được hit lại. Nếu hàng triệu query keys chỉ có một hit, không nhất thiết cố giữ chúng bằng TTL dài; có thể dùng admission policy, hot query list, capped Caffeine cache hoặc không cache query result. Tăng memory không giải quyết vấn đề **low reuse**.

## 23. Checklist kiến trúc và câu hỏi tự kiểm tra

### 23.1. Checklist trước khi chọn full objects hay ordered IDs

| Hạng mục | Điều cần chứng minh |
| --- | --- |
| Cache goal | Cần giảm latency, DB CPU, Redis bytes, heap hay tất cả? |
| Query access pattern | Có bao nhiêu distinct query/page/tenant/sort combinations? |
| Result overlap | Mỗi ProductCard xuất hiện ở trung bình bao nhiêu cached pages? |
| Page size/projection | Full DTO page có nhỏ hơn hoặc tương đương lookup nhiều entities không? |
| Key identity | Canonical query filters/sort/page/tenant/locale/currency/visibility đúng? |
| Object identity | Entity key/projection có reuse an toàn giữa queries khác nhau không? |
| Ordering | Ordered IDs có tie-breaker, không dùng Set thay ordered list? |
| Pagination | totalCount/hasNext/facets/cursor và page boundaries có policy? |
| Entity misses | Batch resolver tránh N+1 DB queries, preserve ID order? |
| Redis topology | MGET/pipeline/Cluster hash slot và network round trips đã đo? |
| Query freshness | `membershipFreshUntil` và query generation có đúng contract? |
| Entity freshness | `freshUntil`/sourceRevision của từng object được kiểm? |
| Source consistency | DB query snapshot/search index lag có được hiểu đúng? |
| Invalidation coverage | Có xét objects **chưa từng nằm trong cached result** nhưng update làm chúng lọt vào? |
| Inserts/deletes | Query invalidation/negative empty cache/ID tombstones xử lý? |
| Concurrency | Có stale-fill guard cho query page và entity updates? |
| Multi-pod | Caffeine L1 invalidation/fanout/reconnect có contract? |
| Capacity | Redis maxmemory, Caffeine maximumSize/Weight và query key cardinality? |
| Failures | Redis/DB unavailable khác MISS/EMPTY/NOT_FOUND; fallback bounded? |
| Security | Không cross-tenant/user leak, không phục vụ revoked/hidden item? |
| Metrics | Query hit, entity hit, DB batch QPS, p99, memory, stale membership? |
| Recovery | Redis failover/cold cache/out-of-order event có test rõ ràng? |

### 23.2. Những nhầm lẫn cần tránh

1. **“Lưu IDs luôn tiết kiệm memory.”** Không nếu query overlap thấp, entity size nhỏ hoặc overhead của hai tầng lớn.
2. **“Lưu IDs luôn giảm latency.”** Không nếu phải GET nhiều keys hoặc entity cache cold.
3. **“Một entity price mới khiến sorted query page tự đúng.”** Không; membership/order có vòng đời riêng.
4. **“Chỉ cần invalidate pages chứa product đang đổi.”** Không đủ cho insert/range/sort làm product **mới tham gia** page.
5. **“Redis Set là ordered ID list.”** Không; Set không giữ order của SQL.
6. **“Redis ZSet tự tương đương mọi ORDER BY SQL.”** Không; score/tie-breaking/snapshot semantics khác.
7. **“MGET luôn hoạt động cross-slot trên Redis Cluster.”** Không; cần hash slot compatibility hoặc cluster-aware routing/aggregation đúng.
8. **“DB query WHERE id IN (...) trả rows theo thứ tự IDs.”** Không tự bảo đảm.
9. **“Cache ID page còn fresh thì mọi ProductCard đều fresh.”** Không; entity TTL/revision riêng.
10. **“Cache entity còn fresh thì ID page membership/order chắc đúng.”** Không; inserts/deletes/price changes.
11. **“Cache full page bảo đảm một database transaction snapshot.”** Không nếu nó được tạo từ reads không nhất quán.
12. **“Mỗi entity revision cộng lại được global query revision.”** Không; query phụ thuộc những entity chưa được đọc.
13. **“Delete một entity thì chỉ cần bỏ ID khỏi result và giữ totalCount.”** Không phải lúc nào API contract cũng cho phép.
14. **“@Cacheable sẽ tự tạo two-level Caffeine + Redis.”** Không; cần coordinator/provider rõ.
15. **“TTL của L1 có thể reset bất kể tuổi source.”** Không nếu có hard freshness budget.
16. **“Cache query rỗng không cần invalidation.”** Sai khi insert mới đủ filter.
17. **“Hit ratio cao nghĩa query results đúng.”** Không; phải đo order/membership/revision/scope.
18. **“Spring @CacheEvict(productId) tự xóa mọi cached search pages.”** Không trừ khi kiến trúc xây đúng dependency mapping.

### 23.3. Câu hỏi tự kiểm tra

1. Hai chiến lược lưu full page và ordered ID page khác nhau về representation và request path thế nào?
2. Vì sao một ProductCard xuất hiện trong nhiều query variants làm full-page memory tăng?
3. Công thức `Q×N×S` và `Q×N×I+U×S` bỏ qua những overhead nào?
4. Khi nào full-page cache chỉ một GET có thể tốt hơn ID+entities?
5. Khi nào mức reuse ProductCards đủ cao để ID strategy có lợi?
6. Những dimension nào phải có trong query key và entity key để tránh leak?
7. Vì sao query IDs phải giữ sort order, và tại sao Redis Set không thay thế được?
8. Cách batch load một tập missing entity IDs mà không bị N+1 DB queries?
9. Vì sao batch SQL trả rows có thể không theo thứ tự danh sách IDs?
10. Nếu một product không nằm trong page 1 nhưng giảm giá xuống thấp nhất, query invalidator phải làm gì?
11. Product description đổi nhưng filter/sort không dùng description: có cần invalidate ID list không?
12. Một ID page được cache 20 giây nhưng L1 nạp nó ở giây 19: có thể cấp thêm 20 giây mới không?
13. Vì sao một DB snapshot token không thể suy từ `max(entityRevision)`?
14. Khi entity bị xóa nhưng ID còn trong page, response có thể thiếu item; xử lý thế nào cho API có `totalCount` và cursor?
15. Keyset pagination giảm anomaly nào và không giải quyết anomaly nào?
16. Vì sao cache query empty từ DB timeout là bug?
17. `@Cacheable(sync=true)` có bảo vệ source khỏi cùng key miss trên tám pods không?
18. Lỗi read–invalidate–put có thể xảy ra với cả full-page và ID-page cache ra sao?
19. Nếu Redis failover trả một entity version cũ, guard nào cần được kiểm?
20. Những metrics nào chứng minh ID strategy giảm memory mà không làm p99/DB QPS hoặc stale result tăng?

### 23.4. Kết luận

**Lưu toàn bộ đối tượng trong query cache** đổi lại một lần đọc thuận tiện, representation/page metadata đóng gói và latency hit thấp, nhưng có thể nhân bản cùng ProductCard trên nhiều filters/pages, khiến chi phí memory và invalidation field updates tăng. **Lưu ordered ID list** tách query membership/order khỏi entity detail, có thể giảm duplication và reuse entity snapshots tốt hơn; đổi lại phải batch resolve nhiều IDs, bảo toàn sort/pagination, xử lý missing/deleted IDs và ngăn ghép các versions/scope mâu thuẫn.

Quyết định đúng phải xuất phát từ **truy vấn thực tế, overlap, object size, hit rates có điều kiện, TTL/eviction, khả năng invalidation theo predicate và consistency contract**. Trên nền **DATA_CACHING**, kết hợp cache keys chuẩn hóa, Caffeine L1, Redis L2, Spring Cache, source batch loaders, event/outbox và revision/freshness guards khi cần; luôn kiểm thử race và cache outages. Cuối cùng đo **end-to-end p95/p99, Redis bytes/heap, DB QPS, membership/order correctness, sourceRevision và stale age** trước khi kết luận thiết kế đã giảm độ trễ và tải nguồn mà vẫn kiểm soát tính đúng đắn, độ mới và dung lượng.
