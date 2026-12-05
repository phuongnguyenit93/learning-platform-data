# Cache thực thể theo danh tính và cache kết quả truy vấn

## Mục tiêu học tập

Trong chương **Cache truy vấn** thuộc module **DATA_CACHING**, bài học này so sánh hai loại cache được sử dụng rất phổ biến nhưng dễ bị nhầm thành một: **cache thực thể theo danh tính** (*entity/identity cache*) và **cache kết quả truy vấn** (*query-result cache*). Cả hai đều có thể giảm độ trễ và tải database, nhưng **key, đơn vị dữ liệu, tần suất tái sử dụng và quy tắc invalidation** không giống nhau.

Module DATA_CACHING tập trung vào thiết kế key, TTL, eviction, invalidation, chống cache stampede, cache phân tán và vận hành Caffeine/Redis/Spring Cache. Với cache truy vấn, mục tiêu là tận dụng dữ liệu đã nạp **mà không trả sai tenant, trả sai bộ lọc, thứ tự hay số lượng bản ghi** khi nguồn thay đổi.

Sau bài học, bạn có thể:

- Phân biệt key theo **danh tính thực thể** với key theo **hàm truy vấn**; lựa chọn cache phù hợp cho từng read path.
- Hiểu **identity cache**, **query cache toàn snapshot** và **query cache danh sách ID** cùng các đánh đổi.
- Thiết kế key canonical cho filter, sort, page/cursor, locale, tenant, visibility, index version và projection version.
- Giải thích vì sao cập nhật một thực thể có thể ảnh hưởng **membership, ordering, totalCount, facets và phân trang** của rất nhiều query results.
- Tránh đưa **JPA managed entity**, mutable graph hoặc kết quả phụ thuộc persistence context vào shared cache một cách tùy tiện.
- Phối hợp **Spring Cache**, **Caffeine L1** và **Redis L2** với TTL, sourceVersion, generation và invalidation đúng phạm vi.
- Nhận diện rủi ro **stale refill, cache stampede, cache penetration, cache cardinality explosion, key collision và cross-tenant leakage**.
- Viết các ví dụ Java/Spring có key ổn định và policy khác nhau cho entity/query caches.
- Thiết kế metrics và kiểm thử khi INSERT/UPDATE/DELETE, thay đổi filter/sort, rollback, race, Redis failure và nhiều pod.
- Quyết định khi nào **không nên cache truy vấn** vì chi phí duy trì vượt lợi ích.

## 1. Hai câu hỏi khác nhau mà cache phải trả lời

Giả sử ứng dụng có hai API:

```http
GET /tenants/t1/products/SKU-123

GET /tenants/t1/products?category=keyboard&brand=A
    &sort=price_asc&page=2&size=20
```

API thứ nhất hỏi: **“Sản phẩm có danh tính SKU-123 thuộc tenant t1 hiện có những thông tin nào?”**

API thứ hai hỏi: **“Những sản phẩm nào thuộc tập kết quả của truy vấn này, theo thứ tự và trang yêu cầu?”**

Hai loại cache tương ứng:

```text
Entity/identity cache:
  product:t1:SKU-123 -> ProductSnapshot(v42)

Query-result cache:
  search:t1:<digest-canonical-query> ->
    QueryPage(ids=[SKU-123, SKU-999, ...], total=517, revision=18)
```

Khi sản phẩm SKU-123 đổi tên:

- Identity cache của SKU-123 cần update/evict.
- Query cache **có thể** không đổi membership nếu query chỉ lọc theo category, sort theo giá.
- Nhưng nếu query tìm theo tên, đổi tên có thể làm SKU-123 **vào hoặc ra** kết quả.
- Nếu query sort theo tên, thứ tự thay đổi.
- Nếu query có pagination, một item đổi vị trí có thể làm **nhiều trang** thay đổi.

**Đây là khác biệt cốt lõi:** identity cache bảo vệ **giá trị theo một ID**; query-result cache bảo vệ **kết quả của một phép chọn/lọc/sắp xếp/tổng hợp**.

```mermaid
flowchart TD
    A[GET Product by ID] --> B[Identity key: tenant + productId]
    B --> C[Entity snapshot]
    D[Search/list request] --> E[Canonical query: filter/sort/page/scope]
    E --> F[Query result key]
    F --> G[IDs hoặc snapshot trang + total/facets]
    G -.->|Nếu lưu IDs| B
    C --> H[Response projection]
    G --> H
```

## 2. Định nghĩa chính xác từng loại cache

### 2.1. Cache thực thể theo danh tính

Một cache entry đại diện cho thực thể hoặc read model ổn định được xác định bởi **một identity**:

```text
Key   = catalog:prod:product:detail:k3:tenant-t1:SKU-123
Value = ProductSnapshot(
          tenantId=t1,
          sku=SKU-123,
          name="Bàn phím cơ",
          priceMinor=1090000,
          sourceVersion=42
        )
```

Một logical ID thường gồm tenant/domain ID, entity ID và những scope thực sự làm dữ liệu khác nhau. Nếu product ID chỉ duy nhất **trong tenant**, bỏ tenant khỏi key có thể gây leak hoặc trả nhầm dữ liệu.

**Thường phù hợp:** product detail, category metadata, store configuration, customer entitlement snapshot theo scope rõ, một read model được nhiều endpoint sử dụng.

### 2.2. Cache kết quả truy vấn

Một entry đại diện cho **output của một truy vấn đã được chuẩn hóa**, không nhất thiết tương ứng với một thực thể:

```text
Query:
  tenant=t1
  category=keyboard
  brands={A,B}
  stockOnly=true
  sort=price_asc
  page=2
  size=20
  visibility=public

Key:
  catalog:prod:product:search:k5:tenant-t1:sha256-...

Value:
  QueryPage(
      ids=[SKU-123, SKU-222, ...],
      total=517,
      queryRevision=18,
      generatedAt=...
  )
```

**Thường phù hợp:** bộ lọc nhiều điều kiện, top-N, thống kê dashboard, kết quả search, trang danh sách, facets hoặc các phép tổng hợp tốn chi phí cao.

### 2.3. Query không có nghĩa luôn là SQL

“Query cache” ở đây là cache **kết quả của một lời hỏi có tham số**, dù nguồn là:

- SQL/JPA repository.
- Elasticsearch/OpenSearch index.
- REST/gRPC API downstream.
- Một service tổng hợp nhiều nguồn.
- Aggregation có lọc và phân nhóm.
- In-memory query tốn CPU.

Điều quyết định cache key là **semantics của truy vấn và output**, không phải nguồn dùng SQL hay API.

## 3. So sánh nhanh: Identity vs Query cache

| Tiêu chí | Identity cache | Query-result cache |
| --- | --- | --- |
| Identity của key | Tenant + entity ID (+ projection scope) | Filter + sort + page/cursor + scope + revision |
| Output điển hình | Một immutable DTO hoặc NOT_FOUND | List IDs, page snapshot, count/facets/aggregate |
| Khả năng tái sử dụng | Nhiều API cùng hỏi một ID | Nhiều request có cùng query canonical |
| Cardinality | Gần số thực thể được truy cập | Có thể bùng nổ theo tổ hợp filters/pages |
| Invalidation khi UPDATE | Thường xác định được key thực thể | Phải xem membership, sort, projection, aggregate |
| Invalidation khi CREATE | Có thể xóa negative marker của ID | Các query có thể thêm item hoặc đổi total |
| Invalidation khi DELETE | Xóa key ID | Các query có thể mất item, dồn trang |
| TTL | Theo entity freshness | Theo query/index freshness, thường ngắn hơn |
| Size/value | Thường nhỏ, tương đối ổn định | Có thể lớn, phụ thuộc page size |
| Rủi ro nhất quán | Version regression, stale entity | Stale membership/order/count/page |
| Khó khăn phân tán | L1/L2 invalidation theo ID | Dependency graph và query generation |
| Đo hiệu quả | Hit ratio theo IDs nóng | Hit ratio theo query class + origin cost saved |

**Một ứng dụng có thể và thường nên dùng cả hai**, nhưng tránh cùng lúc cache hai phiên bản dữ liệu mà không có chiến lược đồng bộ.

## 4. Chọn đơn vị dữ liệu cho identity cache

Không phải “đưa nguyên JPA Entity vào Redis” là cache thực thể đúng.

Một entity domain có thể:

- Được JPA quản lý bởi một persistence context.
- Có lazy collections, dirty tracking hoặc object graph nhiều chiều.
- Là object mutable; cùng reference trong Caffeine có thể bị một request sửa trực tiếp.
- Chứa field nhạy cảm không cần cho API.
- Không biểu diễn rõ sourceVersion hoặc thời hạn hợp lệ.

Một **immutable read model** an toàn hơn:

```java
public record ProductSnapshot(
        String tenantId,
        String sku,
        String title,
        long priceMinor,
        String currency,
        long sourceVersion,
        long validUntilEpochMillis
) {}
```

### 4.1. Identity vẫn cần scope

```text
product:SKU-123                      <- dễ sai trong hệ multi-tenant
product:t1:SKU-123                   <- phân tenant
product:t1:SKU-123:vi-VN             <- nếu title đã được dịch
product:t1:SKU-123:VND:public        <- nếu projection phụ thuộc tiền tệ/scope
```

Nếu snapshot gốc **không phụ thuộc locale/currency**, đừng đưa các phần đó vào key một cách máy móc; có thể cache snapshot chung rồi projection riêng theo request.

### 4.2. Negative entity cache

Khi nguồn xác nhận SKU không tồn tại, có thể cache:

```json
{
  "status": "NOT_FOUND",
  "sourceVersion": 75,
  "validUntil": "2026-12-05T03:00:20Z"
}
```

Nhưng:

- `NOT_FOUND` phải đến từ nguồn có thẩm quyền, không phải DB timeout.
- Nên dùng TTL ngắn và invalidation khi CREATE/RESTORE.
- Một tenant không có SKU khác với tenant khác có SKU đó.
- Permission denied không đồng nghĩa entity không tồn tại, trừ khi domain cố ý định nghĩa response theo security policy.
- Không cache Java `null` tràn lan nếu cần phân biệt miss, negative marker và error.

## 5. Ba cách biểu diễn query-result cache

Một query page có thể được cache dưới ít nhất ba mô hình.

### 5.1. Cache cả snapshot của kết quả

```json
{
  "querySchemaVersion": 5,
  "indexRevision": 18,
  "total": 517,
  "items": [
    {
      "sku": "SKU-123",
      "title": "Bàn phím cơ",
      "priceMinor": 1090000,
      "sourceVersion": 42
    }
  ]
}
```

**Ưu điểm:** một lượt cache hit có thể dựng response nhanh, ít round trips; phù hợp với page ổn định và TTL ngắn.

**Đánh đổi:**

- Nhiều query pages giữ các **bản sao** của cùng item.
- Update một product khiến nhiều snapshot trong nhiều query keys có thể stale.
- Payload và memory lớn hơn.
- Query result cần version/freshness riêng vì sourceVersion từng item không phản ánh toàn bộ membership của query.

### 5.2. Chỉ cache danh sách ID + metadata

```json
{
  "querySchemaVersion": 5,
  "indexRevision": 18,
  "total": 517,
  "ids": ["SKU-123", "SKU-222", "SKU-987"],
  "sort": "price_asc",
  "page": 2
}
```

Sau đó hydrate từ identity cache:

```text
Query cache HIT -> [SKU-123, SKU-222, SKU-987]
                   |
                   +-> identity cache/multi-get
                   |       |
                   |       +-> missing IDs -> source
                   v
                 Assemble response
```

**Ưu điểm:** giảm trùng lặp payload; update product detail có thể chỉ update identity entry.

**Đánh đổi:**

- Nhiều lượt đọc cache/nguồn; N+1 nếu hydrate từng ID không batch.
- Membership/order của ID list vẫn stale khi filter/sort thay đổi.
- Một ID có thể đã bị xóa hoặc không còn quyền hiển thị.
- Items hydrated ở các sourceVersion khác nhau có thể tạo view không nhất quán với `total`/ranking.
- Độ mới của query result **không được đảm bảo** chỉ vì từng entity đang mới.

### 5.3. Cache aggregate hoặc projection có chọn lọc

Ví dụ top-10 sản phẩm theo điểm bán chạy:

```text
top-products:t1:category-keyboard:revision18 ->
  [(sku, score, displayFields), ...]
```

Có thể cache một **projection nhẹ**, chỉ gồm field cần cho list, rồi đọc thêm detail khi người dùng mở item. Lựa chọn này cân bằng memory, latency và invalidation nếu UI không yêu cầu tất cả field.

### 5.4. Chọn mô hình dựa trên đường đọc

| Workload | Mô hình nên thử |
| --- | --- |
| Detail API đọc lặp theo ID | Identity cache |
| Page ít biến động, cần latency thấp | Full result snapshot |
| Nhiều query overlap cùng tập sản phẩm | IDs + identity cache hoặc projection nhẹ |
| Kết quả search thay đổi liên tục theo ranking | TTL ngắn hoặc không cache query |
| Dashboard aggregate tốn nhiều phép tính | Query/aggregate cache có revision |
| API cần snapshot điểm thời gian chính xác | Query snapshot gắn revision/transaction, không hydrate tùy thời điểm |

Không có lựa chọn tốt nhất nếu không đo **hit rate, payload bytes, round trips, origin QPS, consistency SLA và memory**.

## 6. Query key phải phản ánh đủ hàm truy vấn

Một endpoint:

```http
GET /products?
    category=keyboard
    &brand=A&brand=B
    &inStock=true
    &minPrice=500000
    &maxPrice=2000000
    &sort=price_asc
    &page=2
    &size=20
```

Một result phụ thuộc ít nhất:

- Tenant/data partition.
- Category, brands, stock filter, price range.
- Search keyword hoặc normalized tokens.
- Sort fields, direction, tie-breaker.
- Page index/page size hoặc cursor.
- Locale và currency nếu giá/tiêu đề/filter phụ thuộc.
- Visibility/permission scope nếu body hoặc membership khác.
- Index/schema version và các feature flags ảnh hưởng query semantics.

**Thiếu một trường làm thay đổi output có thể tạo cache key collision về nghiệp vụ**: hai query khác nhau trả chung result.

### 6.1. Không dùng raw query string

```text
?category=keyboard&brand=A&brand=B&page=2
?brand=B&page=2&category=keyboard&brand=A
```

Hai chuỗi có thể là **một truy vấn logic** nếu brands là một tập không có thứ tự. Nếu lấy nguyên chuỗi làm key:

- Tạo hai entries cho cùng result.
- Hit rate thấp và memory tăng.
- Client library khác nhau có thể tạo encoding/order khác nhau.
- Default values, null và case dễ không nhất quán.

Cần một **canonical query representation** trước khi tính key.

### 6.2. Nhưng không được sắp xếp mọi thứ tùy tiện

- Sort fields `[(price,asc),(name,desc)]` có thứ tự ưu tiên; **đổi thứ tự làm đổi kết quả**.
- Brands filter kiểu tập có thể sắp xếp nếu thứ tự không có nghĩa.
- Search phrase `"java spring"` khác `"spring java"` nếu search engine xử lý position.
- Cursor/offset khác nhau phải giữ nguyên.
- SKU có thể phân biệt hoa/thường theo source.

Canonicalization phải theo **semantics của domain/index**, không phải “mọi list đều sort alphabetically”.

## 7. Thiết kế canonical query representation

Một dạng canonical JSON:

```json
{
  "tenantId": "t1",
  "category": "keyboard",
  "brands": ["A", "B"],
  "inStock": true,
  "price": {
    "minMinor": 500000,
    "maxMinor": 2000000,
    "currency": "VND"
  },
  "sort": [
    {"field": "priceMinor", "direction": "asc"},
    {"field": "sku", "direction": "asc"}
  ],
  "page": 2,
  "size": 20,
  "visibility": "public",
  "indexRevision": 18,
  "querySchemaVersion": 5
}
```

### 7.1. Quy tắc chuẩn hóa

1. **Dùng type có cấu trúc** thay vì nối raw URL.
2. **Giữ field order ổn định** khi serialize; với JSON, cấu hình canonical serializer.
3. **Chuẩn hóa default values**: vắng `page` phải tương đương `page=0` nếu API định nghĩa vậy.
4. **Giữ number là number** và đơn vị tiền rõ ràng, tránh float currency.
5. **Sắp xếp/deduplicate các tập hợp** nếu domain coi chúng là set.
6. **Giữ thứ tự sort priorities**.
7. **Chuẩn hóa case/Unicode** chỉ theo hợp đồng identity.
8. **Phân biệt null, empty, absent** khi chúng có semantics khác.
9. **Đưa authorization scope** vào key nếu nó ảnh hưởng danh sách trả về.
10. **Gắn query schema/index revision** để tránh dùng lại result cũ sau thay query semantics/index.

### 7.2. Hash canonical bytes để key gọn

```text
logicalQuery = canonical JSON bytes UTF-8
digest       = SHA-256(logicalQuery)
physicalKey  =
  catalog:prod:search:result:q5:t1:sha256-<hex-digest>
```

Hash chỉ làm ngắn và ổn định key, **không phải mã hóa để bảo vệ PII**. Một query với email/số điện thoại dễ đoán vẫn có thể bị dò từ điển nếu dùng SHA-256 không có secret. Tốt hơn là không cache data nhạy cảm theo raw input hoặc dùng opaque IDs và privacy policy phù hợp.

### 7.3. Cẩn thận với digest rút gọn

Một digest bị cắt còn quá ngắn có xác suất collision tăng khi số lượng query keys lớn. Nếu dùng SHA-256 đầy đủ, xác suất va chạm ngẫu nhiên rất nhỏ đối với quy mô thông thường; nếu cắt, phải tính risk theo số distinct keys và tolerance.

**Digest key phải bao gồm toàn bộ canonical query**, không chỉ filter. Sort/page/tenant/schema đều ảnh hưởng kết quả.

## 8. Java: query key builder ổn định

Đây là ví dụ minh họa cách tạo một key từ cấu trúc đã được validate và chuẩn hóa. Ví dụ dùng Java 17+, không tự động giải quyết tất cả semantics của search engine.

```java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.ArrayList;
import java.util.Collections;
import java.util.HexFormat;
import java.util.List;
import java.util.Objects;
import java.util.regex.Pattern;

public record SearchKeySpec(
        String tenantId,
        String category,
        List<String> brandIds,
        String sort,
        int page,
        int pageSize,
        long indexRevision) {

    private static final Pattern SAFE_ID =
            Pattern.compile("[A-Za-z0-9_-]{1,80}");
    public SearchKeySpec {
        Objects.requireNonNull(tenantId);
        Objects.requireNonNull(category);
        Objects.requireNonNull(brandIds);
        Objects.requireNonNull(sort);

        if (page < 0 || pageSize < 1 || pageSize > 100) {
            throw new IllegalArgumentException("invalid paging");
        }
        if (!SAFE_ID.matcher(tenantId).matches()
                || !SAFE_ID.matcher(category).matches()) {
            throw new IllegalArgumentException("invalid scope");
        }
        if (!List.of("price_asc", "price_desc", "newest")
                .contains(sort)) {
            throw new IllegalArgumentException("invalid sort");
        }

        // Hợp đồng: brandIds là SET, không có thứ tự nghiệp vụ.
        List<String> brands = new ArrayList<>(brandIds);
        if (brands.stream().anyMatch(x ->
                x == null || !SAFE_ID.matcher(x).matches())) {
            throw new IllegalArgumentException("invalid brand");
        }
        Collections.sort(brands);
        brandIds = brands.stream().distinct().toList();
    }
}

public final class SearchKeys {
    private SearchKeys() {}

    // Minh họa khóa canonical đơn giản cho tập ID được kiểm soát.
    // Production nên dùng encoding thành phần không mơ hồ.
    public static String redisKey(SearchKeySpec q) {
        String canonical = String.join("|",
                "search-q5",
                q.tenantId(),
                q.category(),
                String.join(",", q.brandIds()),
                q.sort(),
                Integer.toString(q.page()),
                Integer.toString(q.pageSize()),
                Long.toString(q.indexRevision()));

        try {
            byte[] bytes = canonical.getBytes(
                    StandardCharsets.UTF_8);
            byte[] hash = MessageDigest.getInstance("SHA-256")
                    .digest(bytes);
            return "catalog:prod:search:q5:"
                    + q.tenantId() + ":"
                    + HexFormat.of().formatHex(hash);
        } catch (NoSuchAlgorithmException ex) {
            throw new IllegalStateException(ex);
        }
    }
}
```

### 8.1. Giới hạn của bản minh họa

Ví dụ trên giới hạn tenant, category và brand IDs theo `[A-Za-z0-9_-]{1,80}`, nên các thành phần này không thể chứa dấu phân cách `|` và `,`. Đây chỉ là hợp đồng ID hạn chế của ví dụ. Với identity Unicode tự do hoặc filter text có thể chứa dấu phân cách:

- Dùng canonical structured JSON/CBOR hoặc encoding theo độ dài từng thành phần.
- Bảo đảm serializer ổn định qua hai phiên bản code.
- Bao đủ mọi field ảnh hưởng output.
- Không tạo key từ bản `toString()` của DTO không có canonical contract.
- Test hai request tương đương ra **cùng** bytes; hai request khác semantics ra **khác** bytes.

Trong ứng dụng thực, có thể dùng typed key builder nhận validated SearchCriteria thay vì tự parse raw request string từ controller.

### 8.2. Không đánh đồng indexRevision với sourceVersion

`indexRevision` trong ví dụ là **phiên bản của tập dữ liệu/query index hoặc generation** theo cơ chế ứng dụng quản lý, không phải lúc nào bằng `sourceVersion` của một product. Nếu không có nguồn revision đáng tin, phải chọn TTL/invalidation/reconciliation phù hợp, không tự gán một số giả.

## 9. Pagination làm query cache phức tạp hơn

Query cache thường giữ các page:

```text
search:q5:...:page0 -> IDs [A, B, C]
search:q5:...:page1 -> IDs [D, E, F]
search:q5:...:page2 -> IDs [G, H, I]
```

Một INSERT mới được sort vào đầu có thể đẩy toàn bộ kết quả:

```text
Trước INSERT:
  page0 = [A, B, C]
  page1 = [D, E, F]

Sau INSERT X đứng đầu:
  page0 = [X, A, B]
  page1 = [C, D, E]
  page2 bắt đầu bằng F
```

**Dù A, B, C không đổi identity data**, page membership đã thay đổi. Chỉ evict identity cache của X hoặc A **không sửa** query cache page0/page1.

### 9.1. Offset pagination

`page=10, size=20` dựa trên thứ tự tại một mốc. Với dataset biến động thường xuyên:

- Thêm/xóa item trước offset gây dồn các trang.
- Sort không ổn định có thể làm item lặp hoặc bị bỏ qua.
- Cache nhiều page keys làm dependency invalidation rộng.
- `totalCount` có thể đổi ngay cả khi page ID list ít thay đổi.

Thường nên dùng **sort xác định có tie-breaker duy nhất**, ví dụ `price ASC, sku ASC`, để cùng snapshot/revision tạo cùng thứ tự.

### 9.2. Cursor/keyset pagination

Cursor có thể gắn với:

```text
lastPriceMinor=1090000
lastSku=SKU-123
queryRevision=18
```

Cursor giúp phân trang ổn định hơn trước một số thao tác insert so với offset, nhưng **không tự tạo snapshot nhất quán** nếu dữ liệu giá/ranking thay đổi. Cursor phải bao gồm query identity/revision nếu cần và không được dùng như token phân quyền vô điều kiện.

### 9.3. Query cache của Page không chỉ có list

Một Spring `Page<T>` hoặc API response thường có:

- `content`.
- `totalElements`.
- `totalPages`.
- `pageNumber` và `pageSize`.
- `sort`/cursor.
- Facets hoặc aggregations.

Cache content mới nhưng totalCount cũ làm UI hiển thị pagination sai. Nếu các phần cùng đại diện một logical snapshot, hãy cache hoặc version hóa chúng **nhất quán**.

## 10. Filter membership, ranking và projection có quy tắc invalidation khác nhau

Khi một product thay đổi, hỏi: **query result có phụ thuộc field đó theo cách nào?**

| Thay đổi nguồn | Identity cache | Query result có thể bị ảnh hưởng |
| --- | --- | --- |
| Đổi mô tả, query chỉ lọc/sort theo category, price | Detail cần fresh | Nếu chỉ lưu IDs có thể không đổi; nếu lưu full DTO phải refresh |
| Đổi category keyboard → mouse | Detail mới | Membership của hai category, count/facets, page shifts |
| Đổi giá 1.0m → 1.2m | Detail/price mới | Price range membership, sorting, ranking, facets |
| Stock 1 → 0 | Inventory snapshot mới | `inStock=true` lists, count, sort theo availability |
| Đổi tên | Detail mới | Text search matching, sort tên, locale view |
| Thêm sản phẩm | Tạo identity entry/evict NOT_FOUND | Query membership, total, pagination |
| Xóa sản phẩm | Evict identity entry | Remove from queries, shift pages và count |
| Đổi quyền/visibility | Identity/entitlement scope mới | Query membership và security isolation |
| Index rebuild/relevance algorithm đổi | Entity có thể không đổi | Search order/scores và toàn query revision |
| Thay exchange rate/currency conversion | Entity gốc có thể không đổi | Query price filters/sort trong tiền tệ đích |

**Cập nhật entity cache không tự cập nhật query-result cache.** Và việc evict query cache cũng không làm entity snapshot trong L1/Redis tự mới.

### 10.1. Ba loại phụ thuộc của query

1. **Projection dependency:** field hiển thị thay đổi; query IDs có thể vẫn đúng.
2. **Membership dependency:** item vào/ra vì filter thay đổi.
3. **Ordering/aggregate dependency:** rank/page/total/facets thay đổi.

Một invalidation policy tối ưu phải nhận biết loại phụ thuộc; invalidation quá hẹp gây stale, quá rộng gây cache storm và tăng tải nguồn.

## 11. Ví dụ sự cố: thay đổi giá làm sai cả hai cache

Giả sử:

```text
Product v41:
  SKU-123 price=900000, category=keyboard

Query:
  category=keyboard AND price<=1000000
  sort=price_asc
  -> [SKU-123, SKU-456, ...]

Entity cache:
  SKU-123 -> price=900000 v41
```

Sau DB commit v42:

```text
Product v42:
  SKU-123 price=1200000
```

Nếu chỉ thực hiện:

```text
Evict entity cache SKU-123
```

thì query cache **vẫn chứa SKU-123 trong filter <= 1.000.000**. Dù hydrate từ identity cache đã lấy v42, UI có thể hiển thị product giá 1,2m trong danh sách “dưới 1m”.

**Hydrate ID mới không tự sửa membership cũ.**

### 11.1. Nếu cache full query snapshot

Ngoài membership sai, toàn object `SKU-123 v41` còn nằm trong payload của query entry. Cần evict/replace query key, không chỉ entity key.

### 11.2. Nếu query cache chỉ lưu IDs

Identity cache có thể trả v42 đúng, nhưng danh sách vẫn sai filter. Có thể thêm bước kiểm tra filter sau hydrate, nhưng:

- Không tự lấp được item khác từ page tiếp theo.
- `totalElements`/`totalPages` vẫn sai.
- Thứ tự rank/page có thể sai.
- Làm query cache mất tính nhất quán mà không giải quyết trọn vẹn.

Kiểm tra lại filter sau hydrate có thể là **phòng vệ**, không thay thế query invalidation/snapshot consistency khi page phải chính xác.

## 12. Các chiến lược invalidation cho query cache

Không có chiến lược duy nhất cho mọi query. Có thể chọn theo độ mới, fan-out, kích thước keyspace và tính sẵn có của dependency information.

### 12.1. TTL ngắn và chấp nhận eventual consistency

```text
Identity cache TTL: 2 phút
Query cache TTL:    15 giây
```

Đây là **ví dụ**, không phải cấu hình mặc định.

Ưu điểm: đơn giản; query caches tự hết hạn. Hạn chế: UPDATE có thể làm stale membership tới TTL; nếu yêu cầu độ mới thấp hơn, cần event/version.

Nếu query result được tạo từ stale entity data, tổng độ cũ có thể **lớn hơn TTL của một tầng**, cần tính hard freshness từ source timestamp/revision.

### 12.2. Invalidate trực tiếp known query keys

Nếu số view hữu hạn như:

```text
category-keyboard:top20
category-mouse:top20
product:SKU-123
```

có thể evict đúng keys sau update, đặc biệt khi event chứa **old category và new category**.

Ưu điểm: chính xác khi dependency set nhỏ. Hạn chế: không biết mọi arbitrary filter query nếu số tổ hợp lớn.

### 12.3. Reverse dependency index

Lưu ánh xạ:

```text
dep:product:SKU-123 -> {queryKeyA, queryKeyB, queryKeyC}
```

Khi product đổi, tìm query keys phụ thuộc để invalidate.

Ưu điểm: có thể xóa chính xác hơn khi số query keys bị ảnh hưởng có giới hạn.

Đánh đổi:

- Phải cập nhật reverse index khi query key được tạo/xóa/expire.
- Có rủi ro dangling references và race giữa query registration và invalidation.
- Một product hot có thể xuất hiện trong rất nhiều queries.
- Khi CREATE làm item **mới đủ điều kiện vào query trước đó không chứa nó**, index theo “products đã xuất hiện trong result” sẽ **không biết query nào phải invalidate**.

**Reverse index của returned IDs không đủ để xử lý mọi membership change**; cần index theo dependency predicate/domain hoặc chiến lược khác.

### 12.4. Namespace generation/index revision

Một cách phù hợp với nhiều arbitrary query:

```text
Control:
  catalog:prod:search:tenant-t1:revision = 18

Data key:
  catalog:prod:search:q5:t1:r18:<digest>
```

Khi domain thay đổi dữ liệu ảnh hưởng query group, nâng generation/revision đáng tin:

```text
revision=19
=> mọi query request mới tìm key r19
=> key r18 không còn được tham chiếu, tự expire/cleanup
```

Ưu điểm: không phải liệt kê/xóa hàng triệu keys đồng loạt; giảm race khi key cũ vẫn tồn tại.

Đánh đổi:

- Mỗi query cần biết revision hiện hành.
- Khi control key mất/reset, có thể **trỏ về generation cũ**.
- Tăng generation quá thường xuyên làm query cache luôn lạnh.
- Một change nhỏ có thể invalidate toàn group dù chỉ ảnh hưởng một số query.
- Nếu revision đến từ event lặp/out-of-order, phải xử lý monotonic/idempotent.
- Không tự có atomic transaction giữa DB commit và Redis revision update.

### 12.5. Không dựa vào `KEYS search:*` như transaction invalidation

`KEYS` trên Redis production lớn có thể gây tải/block đáng kể. `SCAN` duyệt tăng dần hữu ích cho vận hành/dọn rác có giới hạn, nhưng:

- Không tạo snapshot keyspace tại một thời điểm.
- Có thể trả duplicates.
- Không chặn stale loaders ghi lại keys sau khi scan.
- Không tạo atomic update qua Redis Cluster và database.

Nếu correctness yêu cầu **ngay lập tức mọi query mới thấy revision mới**, thiết kế generation/validation/authoritative read rõ hơn là quét xóa theo prefix.

## 13. Sự kiện thay đổi dữ liệu: cần old state và new state

Một message:

```json
{
  "type": "ProductPriceChanged",
  "tenantId": "t1",
  "sku": "SKU-123",
  "sourceVersion": 42,
  "oldPriceMinor": 900000,
  "newPriceMinor": 1200000,
  "categoryId": "keyboard",
  "committedAt": "2026-12-05T03:00:00Z"
}
```

Thông tin **old + new** cho phép biết:

- Query filter price band cũ có thể mất item.
- Query filter band mới có thể thêm item.
- Sorting theo price có thể đổi rank.
- Count/facets/aggregate theo band có thể thay đổi.

Tương tự khi đổi category: cần biết **oldCategory và newCategory**, vì invalidation chỉ theo category mới sẽ bỏ sót query cũ đang chứa item.

### 13.1. Event cần idempotent và version-aware

Một event bus thường có thể giao lặp/đến ngoài thứ tự. Consumer cần:

- Không giảm generation/source watermark khi thấy event cũ.
- Phân biệt event đã xử lý và event mới.
- Ghi metric event lag, retry và dead letter.
- Có reconciliation nếu event bị mất.
- Không giả định `INCR generation` mỗi khi nhận event duplicate là lý tưởng; duplicate vẫn làm cache lạnh thêm nếu tăng vô ích.
- Không dùng sourceVersion của entity này để so với entity khác nếu các version không cùng domain thứ tự.

### 13.2. Commit trước, invalidate sau

Nếu cache bị invalidated **trước DB commit**, một reader giữa khoảng có thể miss và load snapshot cũ rồi giữ lại. Mô hình phổ biến:

```text
DB transaction:
  UPDATE product v42
  INSERT outbox ProductChanged(v42)
  COMMIT

Dispatcher/consumer:
  invalidate identity cache
  advance affected query revision(s)
  propagate L1 invalidation
```

**Transactional outbox** giúp event không bị mất khi application crash sau DB commit nếu dispatcher có cơ chế retry; một `@TransactionalEventListener(AFTER_COMMIT)` chạy trong process không tự durable như outbox.

Consistency chặt hơn eventual invalidation cần thêm read validation/source watermark.

## 14. Race: stale query loader hồi sinh kết quả cũ

Một timeline:

```mermaid
sequenceDiagram
    participant A as Loader A
    participant B as Writer / event
    participant DB as Database / index
    participant C as Query cache
    A->>DB: Search ở revision 18
    DB-->>A: IDs [SKU-123,...], r18
    Note over A: A xử lý chậm
    B->>DB: Commit thay giá, index revision 19
    B->>C: Invalidate query cache/revision r19
    Note over C: Reader mới dùng r19
    A->>C: Ghi result r18 muộn
    Note over C: Nếu dùng key r18, reader r19 không lấy nhầm
```

Với **generation key**:

- A đọc generation r18 rồi chỉ được ghi vào **key r18**.
- Reader sau khi đã chọn r19 không sử dụng key r18.
- Không được để loader A đọc r18 nhưng khi ghi lại tự sử dụng **generation r19**, vì như vậy dữ liệu cũ sẽ lấp vào namespace mới.

### 14.1. Generation không phải phép màu

Một reader có thể đã đọc generation r18 **ngay trước khi** event tăng r19. Nó vẫn có khả năng hoàn tất request ở r18 theo eventual consistency. Nếu yêu cầu không stale sau một commit cụ thể, cần một protocol validation/read barrier mạnh hơn.

Tương tự, nếu process crash làm mất revision control và trở lại 18, các key r18 cũ có thể được nhìn thấy lại. Generation control cần nguồn tin cậy, không reset lùi, và recovery semantics rõ.

### 14.2. Entity cache cũng có stale refill

```text
Loader A đọc Product v41
DB commit Product v42
Loader B ghi cache v42
Loader A ghi cache v41 muộn
```

Unconditional `cache.put`/Redis `SET` có thể gây **version regression**. Nếu domain yêu cầu sourceVersion không giảm:

- Caffeine cần atomic compute/entry update có so version.
- Redis có thể dùng Lua compare-and-publish theo metadata và TTL trong cùng slot.
- Khi entry bị evict/DEL, version so ngay trong entry đã mất không đủ chặn hồi sinh; có thể cần generation/tombstone/watermark.

**Query cache generation và entity cache sourceVersion giải quyết những bài toán liên quan nhưng khác nhau.**

## 15. Nhất quán giữa danh sách IDs và các entity được hydrate

Mô hình “query cache chỉ chứa IDs” tiết kiệm bộ nhớ, nhưng phải xét **consistency của toàn response**.

Giả sử query page ở revision 18:

```text
Query IDs: [A, B, C]
totalElements=37
sort=price_asc
```

Khi hydrate:

```text
A: price 900k v41
B: price 950k v42
C: price 1000k v38
```

Nếu B đã tăng giá lên 1,4m và không còn phù hợp filter `price<=1m`, page sau hydrate có thể sai.

### 15.1. Ba chiến lược thường gặp

**A — Chấp nhận snapshot không nguyên tử trong SLA ngắn:**

- Query cache có TTL ngắn.
- Identity cache có TTL/version riêng.
- UI chấp nhận thay đổi nhỏ trong một cửa sổ.
- Có event invalidation và monitoring.

**B — Bind result vào index snapshot/revision:**

- Query IDs, sort, facets và detail projection được tạo từ cùng index snapshot/revision.
- Reader giữ revision của query khi dựng response hoặc trả serialized page projection đi kèm.
- Phù hợp khi index/search hỗ trợ point-in-time semantics.

**C — Revalidate membership hoặc refetch:**

- Nếu hydrated item không còn thỏa predicate/version, bỏ query result hiện tại và tải lại một page từ nguồn.
- Cần giới hạn số retry; không tự loại item mà quên bổ sung page count.
- Có thể mất lợi ích latency khi query biến động liên tục.

### 15.2. “Tất cả entity mới nhất” không có nghĩa “page đúng”

Nếu query cache giữ **đúng danh sách IDs của r18** nhưng tất cả detail được cập nhật tới v43, thứ tự theo giá của r18 vẫn có thể sai ở r19.

Để có page chính xác theo source, cần nhất quán **query membership/order/count** cùng với data projection, không chỉ freshness của từng Product.

### 15.3. Hibernate first-level cache, second-level cache và query cache

Cần phân biệt:

- **JPA/Hibernate first-level cache:** persistence context theo EntityManager/transaction; giữ managed entities theo identity trong phạm vi đó.
- **Hibernate second-level cache:** tùy cấu hình, có thể cache entity/collection giữa sessions, cần provider và concurrency strategy.
- **Hibernate query cache:** có thể cache identifiers/scalars cho kết quả query theo cơ chế và vùng cache riêng; phải phối hợp cache entity và invalidation/timestamps theo provider.

**Spring `@Cacheable` không tự chính là Hibernate L1/L2/query cache.** Nếu bật đồng thời các tầng, phải biết mỗi tầng lưu gì, invalidation theo provider có đảm bảo ra sao và source transaction consistency thế nào.

Không “chuyển một entity managed từ EntityManager vào Redis rồi hydrate nó như đang managed”: đó không còn là JPA persistence context object an toàn. Với API cache, thường ưu tiên immutable read DTO.

## 16. Spring Cache: tách identity reader và query reader

Với read path tương đối đơn giản, có thể dùng hai Spring beans hoặc hai methods có cache name khác nhau.

```java
import org.springframework.cache.annotation.Cacheable;
import org.springframework.stereotype.Service;
import java.util.List;

@Service
public class CatalogReadService {
    private final CatalogRepository repository;

    public CatalogReadService(CatalogRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheNames = "productById",
        key = "#p0 + ':' + #p1",
        unless = "#result == null"
    )
    public ProductSnapshot getProduct(
            String tenantId, String sku) {
        return repository.loadSnapshot(tenantId, sku);
    }

    @Cacheable(
        cacheNames = "productSearchPage",
        keyGenerator = "searchKeyGenerator",
        unless = "#result == null"
    )
    public SearchPage search(SearchCriteria criteria) {
        return repository.search(criteria);
    }
}
```

`CatalogRepository`, `SearchPage` và `SearchCriteria` là các kiểu ứng dụng minh họa, không phải API sẵn có. `SearchCriteria` phải immutable/canonical, gồm tenant/visibility/filter/sort/page, tránh hash từ một object mutable có equality không ổn định.

### 16.1. Vì sao hai cache names?

```text
productById:
  key = tenant+SKU
  value = ProductSnapshot
  TTL = có thể dài hơn
  capacity = hot product IDs

productSearchPage:
  key = canonical query + revision
  value = SearchPage
  TTL = thường ngắn hơn
  capacity = bounded search keys
```

Nếu dùng cùng cache name và default key generator cho hai loại, có thể gây:

- Key collision/tạo entry sai type.
- Cùng TTL/eviction policy cho dữ liệu rất khác.
- Không biết metric hit rate thuộc loại nào.
- Invalidation không phân biệt entity/query dependencies.

### 16.2. Chú ý security boundary

Nếu `search` hoặc `getProduct` chứa bước **bắt buộc phải chạy trên mọi request** như authorization, quota, audit, đặt `@Cacheable` bao toàn method có thể khiến bước đó bị skip trên HIT.

Mô hình an toàn hơn:

```text
ProductQueryUseCase:
  authorize caller, tenant, visibility
  -> CachedCatalogReader.search(canonicalCriteria)
  -> per-request projection

CachedCatalogReader:
  method @Cacheable chỉ nạp shared read model khi MISS
```

Nếu search result phụ thuộc entitlement của user, key cần scope đúng hoặc không cache shared projection. Cache theo tenant không tự bảo đảm mọi user trong tenant được xem cùng dữ liệu.

### 16.3. Spring proxy và self-invocation

```java
public SearchPage searchInside(SearchCriteria c) {
    return this.search(c);
}
```

Trong Spring proxy mode thông thường, lời gọi nội bộ `this.search(c)` có thể **bỏ qua cache interceptor**. Để chứng minh caching hoạt động, integration test phải gọi **bean từ Spring context**, không chỉ new service object bằng constructor.

### 16.4. @CachePut cho identity không thay @CacheEvict cho query result

Ví dụ một đường force-refresh chỉ cập nhật **snapshot theo ID**:

```java
@CachePut(
    cacheNames = "productById",
    key = "#p0 + ':' + #p1"
)
public ProductSnapshot refreshProduct(
        String tenantId, String sku) {
    return repository.loadAuthoritativeSnapshot(tenantId, sku);
}
```

`@CachePut` vẫn thực thi method rồi dùng **giá trị trả về** để cập nhật entry. Nó **không tự sửa** các query result đang lưu IDs, price range, rank hoặc totalCount. Nếu một tập cache truy vấn rất nhỏ và có thể xóa toàn bộ sau write, có thể minh họa:

```java
@Caching(evict = {
    @CacheEvict(
        cacheNames = "productById",
        key = "#p0 + ':' + #p1"),
    @CacheEvict(
        cacheNames = "productSearchPage",
        allEntries = true)
})
public void updatePrice(
        String tenantId, String sku, long newPriceMinor) {
    repository.updatePrice(tenantId, sku, newPriceMinor);
}
```

Đây là **mô hình minh họa annotation**, giả định các imports và repository đã có. `allEntries=true` làm lạnh **toàn cache name** tại CacheManager được chọn, có thể xóa kết quả của nhiều tenant và gây tải lớn; **không khuyến nghị cho search keyspace lớn**. Các operation này không tự tạo transaction chung với database, không đảm bảo after-commit trong mọi cấu hình, không chống stale loader và không tự lan tới Caffeine ở JVM khác. Với production nhiều query filters và pods, dùng **domain event sau commit, generation, version/fencing hoặc cache adapter** theo SLA thay vì chỉ thêm `@Caching` để giải quyết consistency.


## 17. Cấu hình Caffeine cho hai cache khác nhau

Một cấu hình minh họa:

```java
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;
import org.springframework.cache.CacheManager;
import org.springframework.cache.caffeine.CaffeineCacheManager;
import org.springframework.context.annotation.Bean;

@Bean
CacheManager cacheManager() {
    CaffeineCacheManager manager =
            new CaffeineCacheManager();
    manager.setAllowNullValues(false);

    manager.registerCustomCache(
            "productById",
            Caffeine.newBuilder()
                    .maximumSize(30_000)
                    .expireAfterWrite(Duration.ofMinutes(3))
                    .recordStats()
                    .build());

    manager.registerCustomCache(
            "productSearchPage",
            Caffeine.newBuilder()
                    .maximumSize(2_000)
                    .expireAfterWrite(Duration.ofSeconds(20))
                    .recordStats()
                    .build());

    return manager;
}
```

Ví dụ sử dụng Spring Framework phiên bản có `registerCustomCache`, Caffeine và cơ chế `@EnableCaching` đã bật. Các giá trị **30.000/3 phút** và **2.000/20 giây** chỉ để giải thích phân loại, không phải recommendation cứng.

### 17.1. Caffeine chỉ là L1 cục bộ

Trong hệ thống 8 pod, có **8 cache maps độc lập**. Khi Pod A evict productById, Pod B vẫn có thể giữ entry cũ.

Cần:

- Local invalidation event đến từng pod nếu freshness SLA yêu cầu.
- Hard TTL/sourceVersion kiểm tra trong read path.
- Redis L2 shared nếu muốn reuse cross-pod.
- Cân nhắc memory nhân theo số pod.
- Đo stats per pod và tổng fleet đúng số requests.

### 17.2. ExpireAfterAccess có rủi ro với query nóng

Nếu query key được truy cập liên tục và dùng `expireAfterAccess(30m)`, mỗi HIT có thể làm entry sống lâu hơn. Một search result đã bị thay membership có thể tiếp tục được dùng nếu không có hard freshness/invalidation.

Với query membership thay đổi, **expireAfterWrite** hoặc hard deadline/epoch là điểm khởi đầu dễ kiểm soát hơn, tùy SLA.

### 17.3. `@Cacheable(sync = true)` và cache stampede

Với một hot query cùng key bị miss ở cùng JVM:

```java
@Cacheable(
    cacheNames = "productSearchPage",
    keyGenerator = "searchKeyGenerator",
    sync = true
)
public SearchPage search(SearchCriteria criteria) {
    return repository.search(criteria);
}
```

Khi provider hỗ trợ atomic `Cache.get(key, Callable)`, Caffeine có thể gộp nhiều loader **trong một JVM**. Lưu ý:

- Không gộp loader giữa 8 pod.
- Không giới hạn hàng nghìn queries **khác key**.
- Spring `sync=true` có ràng buộc khi dùng `unless` và nhiều cache operations; ví dụ cố ý không dùng `unless`.
- Không bảo đảm dataset/query revision mới nhất khi nguồn/replica bị lag.

## 18. Redis L2 cho query cache và identity cache

Một Redis namespace rõ ràng:

```text
catalog:prod:product:detail:k3:t1:SKU-123
catalog:prod:search:page:q5:t1:r18:SHA256...
catalog:prod:search:revision:t1:category-keyboard
```

Redis nên dùng:

- TTL khi ghi: `SET key value EX ...` hoặc API tương đương có TTL nguyên tử.
- Serializer có schemaVersion/type rõ.
- Chính sách memory/eviction và payload limits.
- Metrics decode errors, Redis GET/SET p95/p99.
- Invalidation/generation theo domain/tenant/query group.

### 18.1. Spring RedisCacheManager là một provider riêng

`RedisCacheManager` có thể được cấu hình cho cache names và TTL khác nhau, nhưng một `@Cacheable` chọn một cache manager cụ thể. **Đừng mặc định CompositeCacheManager tự tạo đường L1→L2**; composite manager thường chọn cache theo tên, không tự GET L1 rồi GET L2 theo từng key.

Đối với L1 Caffeine → L2 Redis → source, cần cache adapter rõ:

```mermaid
flowchart TD
    A[Request đã authorize + canonicalize] --> B{Caffeine L1 HIT và fresh?}
    B -->|Có| C[Return snapshot/page]
    B -->|Không| D{Redis L2 HIT và fresh?}
    D -->|Có| E[Populate L1 với remaining TTL]
    E --> C
    D -->|Không| F[Per-key single-flight + source limiter]
    F --> G[Source query với revision]
    G --> H[Conditional publish đúng revision]
    H --> C
```

### 18.2. L2 hit không chứng minh query còn đúng

Một cached query page r18 ở Redis có thể còn TTL sau khi source index đã lên r19. Nếu reader không biết revision mới:

- Redis trả HIT về mặt storage.
- Query semantics có thể đã sai.
- Caffeine L1 sau đó có thể “gia hạn” độ cũ.

Vì vậy, cache adapter có thể cần đọc revision/generation đáng tin và kiểm tra result freshness trước khi coi một Redis value là **logical HIT**.

## 19. Biến thể key: key của dữ liệu và key điều khiển

Một query cache theo generation có hai bước:

```text
1. Read currentRevision(group=tenant:t1:category:keyboard)
   => r18

2. Build canonical query key using revision:
   search:q5:t1:keyboard:r18:<digest>

3. GET result from cache
   => HIT hoặc MISS

4. Nếu MISS, nạp nguồn và publish vào key r18,
   không được tự “nâng” ghi thành r19 từ loader r18.
```

### 19.1. Kiểm soát race đọc revision

Nếu revision đổi r19 giữa bước 1 và bước 4, một loader r18 có thể vẫn ghi **r18 key**, nhưng reader mới chọn r19 nên không lấy result cũ đó.

Nếu cần ngăn trả stale ngay cả cho request đang chạy khi revision đổi, phải **validate lại revision trước khi response được chấp nhận**, hoặc dùng snapshot/read barrier theo consistency SLA.

### 19.2. Control key mất hoặc evict

Redis có `maxmemory`, TTL và failover. Nếu revision control key bị evict hoặc mất khi Redis restart:

- Reader không được mặc định r0 và vô tình dùng key cũ r0 nếu có.
- Cần nguồn đáng tin để reconstruct monotonic revision, hoặc semantics “unknown revision ⇒ bypass/rebuild”.
- Có thể dùng namespace epoch từ hệ thống source/index deployment với durability phù hợp.
- Đặt retention/eviction policy của control state theo vai trò; nếu mất state ảnh hưởng correctness, không còn là cache data thông thường.

### 19.3. Canonical digest và revision là hai thành phần khác nhau

`digest(criteria)` giúp nhận diện query; `revision` xác định **thế hệ dữ liệu/query semantics**. Cùng query có thể có r18 và r19 với kết quả khác nhau; không trộn chúng thành một thứ khó vận hành nếu cần inspect/debug.

## 20. Cache query nào đem lại lợi ích thật?

Không phải mọi query đều nên cache.

Một search endpoint cho phép:

- Từ khóa ngẫu nhiên tự do.
- 20 filters mỗi filter hàng trăm giá trị.
- Offset/cursor tới hàng triệu vị trí.
- Sort theo điểm realtime.
- Kết quả cá nhân hóa theo user.

Có thể tạo vô số keys, hầu hết chỉ có **một lần truy cập**.

### 20.1. Admission policy

Cân nhắc chỉ cache nếu:

- Query thuộc tập phổ biến (top categories, predefined reports).
- Kết quả không quá lớn.
- Query tốn chi phí nguồn đáng kể và có khả năng được hỏi lại.
- TTL đủ dài cho ít nhất một lần tái sử dụng.
- Có plan invalidation/consistency chấp nhận được.
- Data scope không quá cá nhân hóa.

Có thể bỏ qua cache khi:

- Page offset rất sâu.
- Query trả hàng chục MiB.
- Filters quá hiếm hoặc có user-specific scope rộng.
- Source xử lý nhanh hơn chi phí serialization/Redis/network.
- Query membership thay đổi từng vài mili-giây.
- Invalidation fan-out không thể vận hành trong SLO.

### 20.2. Đừng biến miss thành cache entry chỉ vì có thể

```text
Query mới 1:
    MISS -> query DB 30ms -> store 100KB
Query mới 2:
    MISS -> query DB 30ms -> store 100KB
...
Mỗi query chỉ xuất hiện đúng 1 lần
```

Cache có thể tăng write QPS, memory và eviction mà **không tiết kiệm lần đọc nào**. Do đó cần đo **reuse rate / hit count per key or query class**, không chỉ số lượng entries.

## 21. Ước lượng chi phí và lợi ích

Một mô hình minh họa:

```text
Entity cache:
  lookup 20.000/s
  HIT 90%
  source cost 5ms/call

Query cache:
  lookup 1.000/s
  HIT 40%
  source cost 70ms/call
```

Với mô hình đơn giản một miss dẫn tới một origin call:

```text
Entity origin calls/s ≈ 20.000 × (1 - 0,90) = 2.000
Query origin calls/s  ≈ 1.000 × (1 - 0,40)  =   600
```

Nếu bỏ entity cache:

```text
Entity source calls/s tăng lý thuyết ≈ 18.000
```

Nếu bỏ query cache:

```text
Query source calls/s tăng lý thuyết ≈ 400
```

Nhưng `400` query calls có thể đắt hơn mỗi call entity rất nhiều. Với chi phí nguồn giả định:

```text
Entity saved source time/s:
  18.000 × 5ms = 90.000 ms CPU/service-time-equivalent

Query saved source time/s:
     400 × 70ms = 28.000 ms CPU/service-time-equivalent
```

**Không cộng các “ms dịch vụ” này thành CPU time thực** nếu call có I/O/parallelism/lock/wait. Đây chỉ là đơn vị minh họa mức việc nguồn được tránh; cần đo CPU, IOPS, DB query plans, memory và end-to-end p95/p99 thực.

### 21.1. Đánh giá thêm chi phí cache

- Redis network round-trip và serialization.
- Caffeine heap/GC.
- Query result payload bytes.
- Tần suất invalidation và reload sau events.
- Cold start khi deploy/eviction.
- Cache consistency errors.
- Tải source khi nhiều misses cùng thời điểm.
- Chi phí phát/nhận invalidation cross-pod.

Một query cache 40% hit có thể vẫn rất giá trị nếu nguồn đắt; một entity cache 95% hit có thể ít giá trị nếu source rẻ và cache tăng GC/p99.

## 22. Bảo vệ cache miss và query stampede

Giả sử một dashboard query phổ biến có TTL 20 giây, mỗi lần hết hạn 300 requests cùng tới.

### 22.1. Cùng key trong một JVM

Native Caffeine `Cache.get(key, mappingFunction)` có semantics atomic mapping phù hợp; Spring `@Cacheable(sync=true)` có thể yêu cầu provider gộp loader trong phạm vi cache object.

### 22.2. Nhiều pods cùng query

8 pod có thể đồng thời MISS Redis L2 một key. Per-JVM single-flight chỉ gộp nội bộ; có thể cần:

- Single-flight/coalescing theo key ở tầng Redis/coordination.
- Redis lease ngắn có token/fencing hoặc công cụ distributed single-flight phù hợp.
- Double-check Redis sau khi lấy quyền load.
- Rate/concurrency limits tới database/search index.
- Timeout, bounded queue, backoff+jitter.
- Fallback chỉ khi freshness SLA cho phép.
- Không giữ distributed lock trong mọi I/O không có timeout/fencing.

### 22.3. Nhiều queries khác key cùng miss

Nếu search key cardinality cao, `single-flight(key)` không cứu nguồn khỏi hàng nghìn query khác nhau. Cần global budget và admission policy.

### 22.4. Cache penetration

Một query không có kết quả có thể được gọi lặp:

```text
search(t1, category=unknown) -> []
```

Có thể cache một **EMPTY result** với TTL ngắn, nhưng:

- Phân biệt empty đúng từ nguồn với search service ERROR.
- CREATE có thể làm query từ empty thành non-empty.
- Không dùng empty list làm mặt nạ cho permission denied.
- Không giữ empty result quá lâu nếu inventory/index thay đổi nhanh.

## 23. Source version, index revision và freshness deadline

Một query cache có thể chứa:

```json
{
  "querySchemaVersion": 5,
  "indexRevision": 18,
  "generatedAt": "2026-12-05T03:00:00Z",
  "validUntil": "2026-12-05T03:00:20Z",
  "total": 517,
  "ids": ["SKU-123", "SKU-222"]
}
```

Một identity cache có thể chứa:

```json
{
  "schemaVersion": 3,
  "sourceVersion": 42,
  "validUntil": "2026-12-05T03:02:00Z",
  "payload": {
    "tenantId": "t1",
    "sku": "SKU-123",
    "priceMinor": 1090000
  }
}
```

**Đừng nhầm**:

| Metadata | Dùng để làm gì? |
| --- | --- |
| Entity `sourceVersion` | Biết snapshot của một entity là version nào |
| Query `indexRevision` | Biết tập membership/order/facets dựa trên revision nào |
| `schemaVersion` | Biết cách decode payload |
| `querySchemaVersion` | Biết query semantics/canonical key schema |
| `validUntil` | Hard freshness deadline theo SLA/nguồn |
| `generatedAt` | Timestamp tạo snapshot, không tự chứng minh mới |
| `cacheWrittenAt` | Thời điểm put vào cache, không phải thời điểm nguồn thay đổi |

### 23.1. Remaining TTL khi chuyển tầng

```text
L2 Redis query result r18 được tạo T0, hard deadline T0+20s.
T+15s một pod mới đọc Redis và populate Caffeine.
Nếu Caffeine được cấp full 20s, nó có thể trả tới T+35s.
```

Cần:

```text
remainingTTL = max(0, validUntil - now)
ttlL1       = min(localCacheMaxTTL, remainingTTL)
```

Nếu adapter/annotation không hỗ trợ TTL theo result, kiểm tra `validUntil` trên mọi read hoặc dùng Caffeine `Expiry` và Redis `SET PX/EX` với remaining TTL.

### 23.2. Source/index lag

Search index có thể cập nhật bất đồng bộ sau DB commit. Cache query mới theo `indexRevision=18` không phải bản “database latest” nếu index chưa có product v42. Freshness SLA cần xác định **index lag chấp nhận**, không chỉ cache TTL.

## 24. Kiểm thử đúng key, membership và race

Kiểm thử identity cache chỉ theo get/put là chưa đủ. Với query-result cache, cần kiểm tra các tình huống thay đổi tập kết quả.

### 24.1. Golden key tests

- Filter order khác nhau nhưng semantically equivalent → **cùng key**.
- Brand set không thứ tự → sắp xếp/deduplicate giống nhau.
- Sort priority khác nhau → **khác key**.
- Page/cursor khác nhau → khác key.
- Tenant/locale/currency/visibility ảnh hưởng result → khác key.
- Raw input có delimiter/Unicode/special characters → không collision.
- Default page size và explicit default → cùng key nếu API định nghĩa như vậy.
- Query schema revision mới → namespace/key khác.
- Search index revision r18 và r19 → khác data key.
- Negative/empty response không bị nhầm Redis error.

### 24.2. Test membership và ordering

1. Cache query `category=keyboard`, tạo product keyboard mới → total/page thay đổi đúng.
2. Đổi category keyboard→mouse → query cũ và mới được invalidated.
3. Đổi giá để product vượt price filter → query membership thay đổi đúng.
4. Đổi giá làm thay sorting → rank/page đúng.
5. DELETE một item đầu page0 → page1 shift hoặc result revision mới.
6. RENAME sản phẩm → text search và sort theo tên thay đổi đúng.
7. Thay permission/visibility → không leak cross-user/tenant.
8. Update field không liên quan → không invalidate quá rộng nếu thiết kế tối ưu.
9. Query cache IDs + identity updated → phát hiện result không còn thỏa filter; reload phù hợp.
10. Query `Page` giữ `content`, `totalElements`, `sort` cùng revision.

### 24.3. Concurrency và sự cố

| Kịch bản | Điều kiện PASS |
| --- | --- |
| Loader r18 hoàn tất sau invalidation r19 | Không ghi result r18 vào key reader r19 sử dụng |
| Entity v41 hoàn tất sau v42 | Không ghi lùi sourceVersion nếu invariant yêu cầu |
| DB commit, event chậm | Stale window trong SLA; monitoring có event lag |
| Event duplicate | Idempotent; không làm tăng generation vô hạn vô ích |
| Event out-of-order | Không giảm watermark/query revision |
| Redis control generation bị evict | Không quay về revision cũ nguy hiểm |
| Query result TTL hết trong khi đang load | Reader không coi result quá hạn là hit |
| Redis timeout | ERROR khác MISS, fallback/circuit breaker |
| Search index lag | Response phản ánh revision contract |
| Concurrent hot query misses | Gộp loaders trong phạm vi hỗ trợ, giới hạn origin |
| Nhiều cold queries khác key | Global origin concurrency/rate limit |
| Multi-pod L1 cache stale | Invalidation/TTL/version bảo vệ theo SLO |
| Source returns partial page or timeout | Không cache như kết quả thành công đầy đủ |
| Deserialize schema mismatch | Không phục vụ data sai, ghi decode metric |
| Query key có tenant sai | Test isolation không cho leak |
| Cache invalidation trước transaction commit | Không refill old data trái hợp đồng sau rollback/commit |

### 24.4. Integration test với Spring Cache

Một skeleton JUnit 5/Mockito khi dùng bean Spring-managed:

```java
// Pseudocode test fixture: khai báo @EnableCaching, CacheManager,
// mock CatalogRepository, inject CatalogReadService từ Spring context.

ProductSnapshot p41 = new ProductSnapshot(
        "t1", "SKU-123", "Keyboard", 900000L,
        "VND", 41L, futureDeadline);

when(repo.loadSnapshot("t1", "SKU-123"))
        .thenReturn(p41);

assertEquals(p41, service.getProduct("t1", "SKU-123"));
assertEquals(p41, service.getProduct("t1", "SKU-123"));

verify(repo, times(1)).loadSnapshot("t1", "SKU-123");

// Sau UPDATE/evict bằng đúng cache name+key,
// lần đọc kế tiếp phải load lại source.
```

Đây là **sườn test**, không phải class Java tự biên dịch nếu chưa có fixtures/imports/beans. Muốn test annotation thực sự, phải gọi qua Spring proxy và kiểm tra cache key.

Đối với query result, thêm test **hai SearchCriteria tương đương sinh cùng key**, cùng truy vấn khác page không bị dùng chung, INSERT/UPDATE/DELETE gây invalidation và page/count/ordering đúng.

## 25. Quan sát và metrics: tách entity hit với query hit

Nếu gộp mọi cache metrics thành “cache hit rate 95%”, có thể che giấu:

- Entity cache hit cao, nhưng search query cache gần như luôn miss.
- Query cache hit cao vì stale results không bao giờ invalidated.
- Redis decode errors bị đếm là MISS.
- Query cache memory/GC tăng nhưng origin savings nhỏ.
- Một hot query key gây stampede khi expire dù average hit rate đẹp.

### 25.1. Bộ metric tối thiểu

| Metric | Ý nghĩa |
| --- | --- |
| `entity_cache_hit/miss` | Mức reuse theo entity identity |
| `query_cache_hit/miss` | Mức reuse theo canonical query class |
| `query_cache_distinct_keys` | Cardinality/nhu cầu admission |
| `query_result_bytes_p95` | Payload và network/memory footprint |
| `entity_snapshot_bytes_p95` | Size của identity DTO |
| `query_origin_duration_p95/p99` | Query miss tốn chi phí bao nhiêu? |
| `entity_origin_duration_p95/p99` | Entity load cost |
| `query_invalidations_total` | Fan-out/churn sau domain events |
| `query_generation_advance_total` | Tốc độ đổi revision, cache lạnh |
| `query_stale_rejected_total` | Bị loại vì revision/deadline sai |
| `entity_version_regression_prevented` | Có loader cũ bị chặn không? |
| `origin_calls/s` | Cache giảm tải nguồn thực tế hay không |
| `Redis_GET/SET latency p95` | L2 overhead/network |
| `Caffeine_evictions, heap, GC p99` | Chi phí L1 local và capacity |
| `search_index_lag` | Query consistency với DB |
| `invalidation_lag` | Delay từ commit tới cache update |
| `negative_cache_hit` | EMPTY/NOT_FOUND có đang giúp hay che CREATE |
| `cache_error/decode_error` | Lỗi backend khác MISS |

Tên metrics chỉ là **đề xuất instrumentation**, không phải các metric mặc định có trong Spring/Caffeine/Redis.

### 25.2. Hit rate chỉ là chỉ số trung gian

Với mỗi cache:

```text
successful_hit_rate
  = hits / (hits + misses)
```

Không nhập Redis errors vào mẫu số như MISS nếu mục tiêu là tỷ lệ thành công của cache lookups; hãy đo **error rate riêng**. Nếu không có attempts, báo **N/A**, không tự gán 100%.

**Lợi ích cache** nên được đánh giá bằng origin QPS/CPU/DB latency giảm, API p95/p99 tốt hơn, bytes/heap hợp lý và **không vi phạm freshness/security**.

### 25.3. Đừng dùng raw query digest làm metric label

Một search endpoint có hàng triệu query keys có thể làm time-series cardinality nổ nếu gắn `queryKey` hoặc `digest` vào labels.

Dùng low-cardinality labels:

```text
cache_name, provider, tier, query_class, outcome,
schema_version, environment
```

Nếu cần điều tra một key cụ thể, dùng logs/trace **được lấy mẫu, redacted**, có quyền truy cập thích hợp.

## 26. Những sai lầm phổ biến

| Sai lầm | Hệ quả | Cách tránh |
| --- | --- | --- |
| Cache query như cache entity theo SKU | Mất filter/page/sort identity | Query key canonical đủ tham số |
| Cache entity thiếu tenant | Dữ liệu các tenant có thể lẫn | Key có tenant/scope |
| Dùng raw URL query string | Same query nhiều keys | Canonicalization trước hash |
| Sort mọi list trước hash | Đổi ý nghĩa sort priority/search phrase | Chỉ sort unordered sets |
| Bỏ pageSize hoặc cursor khỏi key | Trả sai trang | Bao đủ pagination |
| Bỏ visibility/locale/currency | Trả sai data scope/biến thể | Key/projection đúng hợp đồng |
| Hash email rồi coi là bí mật | Có thể bị dò | Opaque ID/HMAC theo threat model |
| Cache JPA managed entity trực tiếp | Lazy/mutable/session race | Immutable DTO |
| Query cache full payload cho mọi filter | RAM/network và invalidation fan-out lớn | IDs/projection nhẹ hoặc selective caching |
| Query IDs rồi tin hydrated entity mới là page đúng | Membership/order/count còn cũ | Revision/snapshot consistency |
| Chỉ evict entity khi đổi giá | Price-filter/search cache stale | Dependency invalidation |
| Chỉ evict queries chứa returned ID | Bỏ sót queries sẽ thêm item sau CREATE/update | Predicate/group revision |
| Invalidation scan `KEYS *` | Redis tải lớn, stale refill vẫn xảy ra | Group generation/event/TTL |
| Generation bị reset khi key evict | Cache quay lại r cũ | Durable monotonic control hoặc fail-safe |
| Loader r18 ghi vào key r19 | Hồi sinh query result cũ | Bind loader vào revision đã đọc |
| SourceVersion v42 coi là query index revision | Query membership chưa chắc cùng version | Version riêng entity/query |
| Query TTL dài không có event | Stale membership/ordering | TTL phù hợp + invalidation |
| L1 copy full TTL mới từ L2 | Kéo dài độ cũ | Remaining hard deadline |
| Spring @Cacheable chứa authorization | HIT bỏ qua kiểm tra quyền | Auth ngoài cached method |
| Self-invocation qua `this` | Interceptor bị bypass | Bean/proxy/adapter riêng |
| CompositeCacheManager coi là L1→L2 | Không có per-key multi-tier orchestration | Custom cache adapter |
| Chỉ dùng single-flight khi tất cả queries khác key | Origin vẫn quá tải | Global limiter, admission |
| Cache DB timeout thành empty list | Sai kết quả và che outage | Tách EMPTY/MISS/ERROR |
| Không đo per-cache metrics | Không biết query cache có lợi | Hit, origin saved, cost và stale |
| Cache mọi truy vấn một lần | Cache churn, eviction | Admission policy theo reuse |
| Cache full Page nhưng total không cùng revision | UI pagination sai | Snapshot/version metadata đồng nhất |
| Ẩn PII bằng SHA-256 unsalted | Không bảo mật trước dictionary | Không cache PII hoặc dùng opaque ID |

## 27. Checklist thiết kế trước khi rollout

1. **Nguồn dữ liệu:** database/index/API nào là authority của entity và query result?
2. **Scope:** tenant, locale, currency, permission và personalization có ảnh hưởng value?
3. **Đơn vị cache:** entity snapshot, full page, list IDs hay aggregate?
4. **Key identity:** có canonicalization, default normalization, sort/paging, index/query version?
5. **DTO:** immutable, schema version, sourceVersion/indexRevision và hard deadline?
6. **Thời hạn:** TTL entity và query khác nhau theo freshness và reuse?
7. **Dung lượng:** value bytes, maximumSize/weight, Redis maxmemory/admission?
8. **Negative:** NOT_FOUND/EMPTY cache được phân biệt rõ với ERROR và permission denied?
9. **Membership:** CREATE/UPDATE/DELETE có thay filter/sort/page/total/facets?
10. **Invalidation:** direct keys, domain dependency, reverse index, generation hay TTL?
11. **Old/new state:** event có đủ metadata để invalidate cả nhóm cũ/mới?
12. **Race:** stale refill, out-of-order events, version regression đã được kiểm soát?
13. **Control state:** revision/generation bị evict/restart phải fail-safe ra sao?
14. **Consistency:** IDs hydrated có cần cùng snapshot/revision hay eventual view được chấp nhận?
15. **Spring proxy:** @Cacheable có đúng bean/method, không skip auth/side effects?
16. **Distributed tiers:** Caffeine L1 và Redis L2 có cùng key/TTL/version contract?
17. **Stampede:** hot query và nhiều distinct query misses có origin limiter?
18. **Error handling:** Redis timeout/source timeout có bị coi thành MISS/EMPTY không?
19. **Golden tests:** cùng query semantically equivalent có cùng key và các variants khác nhau có khác key?
20. **Fault tests:** partial index lag, DB commit + event delay, cold restart, eviction, rollback?
21. **Monitoring:** entity/query hit rates tách riêng, origin QPS, memory/GC, stale và query size?
22. **Rollback:** khi key schema/revision thay đổi, pod cũ/mới có đọc chung key sai không?
23. **Security:** cache hit có thể vượt tenant/authorization boundary không?
24. **Giá trị:** cache này tiết kiệm đủ source cost để bù storage/serialization/invalidation không?

## 28. Bài tập tình huống

Một nền tảng thương mại điện tử có 8 pod Spring Boot, Caffeine L1 từng JVM và Redis L2 dùng chung. Database lưu Product, còn search index cập nhật bất đồng bộ. Hệ thống có API:

```http
GET /tenants/t1/products/SKU-123

GET /tenants/t1/search?category=keyboard
    &brand=B&brand=A
    &minPrice=500000&maxPrice=1000000
    &sort=price_asc&page=1&size=20
```

Developer hiện cache:

```text
Entity key:
  product:SKU-123

Query key:
  search:<raw-query-string>

Query value:
  IDs [SKU-123, SKU-456, ...], totalCount=517

TTL:
  Entity 5 phút
  Search 2 phút

Invalidation khi giá đổi:
  DEL product:SKU-123
```

Sau khi SKU-123 tăng từ 900.000 lên 1.200.000, các hiện tượng xảy ra:

- GET detail trả giá mới nhưng search filter “giá tối đa 1m” vẫn chứa SKU-123.
- Một page hiển thị 19 item nhưng `totalCount` vẫn là 517.
- Hai search URL đổi thứ tự brand A/B tạo hai Redis keys.
- Một pod có search result revision 18; pod khác có revision 19.
- Một search loader cũ r18 hoàn thành sau khi invalidation đã lên r19.
- Redis memory tăng khi người dùng truy vấn các filter và page sâu không lặp lại.
- Nhóm chỉ theo dõi Redis global hit rate và cho rằng giải pháp ổn.

### 28.1. Câu hỏi

1. Phân biệt logical identity của Product detail và logical identity của search result.
2. Vì sao `product:SKU-123` chưa đủ an toàn trong hệ thống multi-tenant?
3. Vì sao `search:<raw-query-string>` làm giảm hit rate ngay cả khi hai request cùng semantics?
4. Hãy thiết kế một canonical query gồm tenant/category/brands/price range/sort/page/size và query revision.
5. Khi nào được sort brands trước hash, và tại sao không được tự sort danh sách sort-priorities?
6. Cache full page snapshot hay chỉ IDs có ưu/nhược điểm nào về latency, memory và invalidation?
7. Vì sao identity snapshot mới không tự bảo đảm page IDs còn đúng filter?
8. Đổi giá có thể ảnh hưởng những thành phần nào ngoài entity detail?
9. INSERT sản phẩm mới gây loại invalidation nào mà reverse index dựa trên returned IDs **không thể phát hiện**?
10. Vì sao DELETE item đầu page0 có thể làm page1 stale?
11. Nếu query result `totalCount`/facets khác revision với list IDs, điều gì xảy ra?
12. Hãy chọn TTL entity/query ban đầu theo hướng kiểm chứng, không cần đưa con số mặc định.
13. Nếu dùng generation r18/r19, tại sao loader đọc r18 phải ghi vào r18 key?
14. Nếu generation control key bị evict và trở về r0, nguy cơ là gì?
15. Nếu query cache IDs r18 hydrate Product v43 từ identity cache, nó có thể vẫn sai ở đâu?
16. Khi nào chọn `@Cacheable` trên Spring query reader và khi nào cần cache adapter rõ ràng?
17. Caffeine L1 có tự invalidate trên 8 pod khi Redis DEL một key không?
18. `@Cacheable(sync=true)` gộp được những tải nào và không giải quyết tải nào?
19. Nêu các trường hợp không nên cache arbitrary search queries.
20. Đề xuất ít nhất 8 metrics và 6 tests cần có trước rollout.

### 28.2. Gợi ý đối chiếu

1. Entity = tenant+SKU (+ scope); Query = canonical filter/sort/page/cursor/index revision (+ scope).
2. SKU có thể trùng giữa tenants, gây data leak/cross-tenant collision.
3. Thứ tự parameters khác nhau tạo key khác, dù logical query giống.
4. Canonical typed criteria, brands là set sorted nếu unordered, sort tie-breaker xác định, source/index revision và schema version.
5. Unordered brand set có thể sort; danh sách sort-priorities có thứ tự nghiệp vụ phải giữ nguyên.
6. Full snapshot ít round trips nhưng payload duplication/invalidation rộng; IDs nhẹ hơn nhưng hydrate nhiều, page consistency phức tạp.
7. Query membership/order/count được quyết định tại index revision, độc lập với freshness của detail.
8. Price filters, sorting/ranking, facets, page shifts, totalCount và aggregates.
9. Query **trước đó không chứa sản phẩm mới** vẫn phải được invalidated nếu item mới thỏa predicate.
10. Offset pagination dồn item từ các trang sau lên; cache page cũ không tự sửa.
11. UI pagination/facets sai hoặc item count không khớp.
12. TTL theo source freshness và query reuse, có event invalidation khi cần; thường query result thay đổi thường hơn detail.
13. Để data r18 không bị ghi vào namespace r19 dành cho reader mới.
14. Reader có thể thấy/stale resurrect keys từ revision cũ; control phải monotonic/fail-safe.
15. Filter/order/total/facets của r18 có thể không còn đúng, dù Product v43 là mới.
16. Annotation cho read simple/pure, key+TTL rõ; adapter cho L1/L2, CAS generation, per-result deadline, complex invalidation.
17. Không, L1 mỗi JVM riêng; cần event/version/TTL propagation.
18. Coalesce same-key load trong một provider/JVM; không coalesce toàn cluster, không limit nhiều distinct queries.
19. High-cardinality, one-off, deep page, huge payload, personal/private không đủ scope, query thay đổi quá nhanh, origin rẻ.
20. Entity/query hit/miss, distinct keys, bytes, origin QPS/latency, Redis p99, Caffeine GC/evictions, invalidation lag, stale version, generation churn; golden key tests, update price/category, INSERT/DELETE, rollback/event delay, r18/r19 race, Redis outage/eviction, multi-pod key isolation.

## Ghi nhớ

**Cache thực thể theo danh tính** trả lời “đối tượng ID này có snapshot nào?”, còn **cache kết quả truy vấn** trả lời “truy vấn filter/sort/page này hiện gồm những đối tượng nào theo thứ tự nào và metadata gì?”. Hai cache không thể được xem như một: **cập nhật identity entry không tự sửa membership/order/count của query results**, đặc biệt khi giá, category, stock, quyền hoặc search index thay đổi. Thiết kế query key cần **canonicalization của filters, sort, page/cursor, tenant, visibility, index revision và schema**, không dùng raw URL tùy tiện. Lựa chọn giữa **full page snapshot, IDs + identity hydration hoặc projection nhẹ** dựa trên latency, memory và consistency SLA; hydration các entity mới nhất vẫn không cứu được một page ID list đã sai. Dùng **TTL, domain event, dependency invalidation hoặc generation/versioned keys** để kiểm soát độ mới; chống stale refill và out-of-order event, không để control revision reset lùi. Khi kết hợp **Spring Cache, Caffeine L1, Redis L2**, cần giữ rõ proxy/auth boundary, per-tier TTL, origin limiter và quan sát **entity/query hit rates riêng, origin QPS, p95/p99, memory và stale violations**. Cache tốt không chỉ nhanh: nó phải giữ đúng tập kết quả và đúng phạm vi dữ liệu.
