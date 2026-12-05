# Thiết kế khóa cho tìm kiếm, sắp xếp và phân trang

## 1. Bài toán tích hợp: một query, nhiều cách biểu diễn, một kết quả cache đúng

Trong chương **Thực hành tổng hợp** của **DATA_CACHING**, ta áp dụng cache key vào một chức năng rất dễ tạo lỗi: **tìm kiếm, sắp xếp và phân trang**. Mục tiêu của module là giảm độ trễ và tải nguồn dữ liệu nhưng vẫn kiểm soát **tính đúng đắn, độ mới và dung lượng**, nên key phải đại diện chính xác cho ý nghĩa của truy vấn.

Một API danh mục có thể nhận:

~~~http
GET /products/search?q=keyboard&category=accessories&brand=acme
    &sort=price,asc&sort=name,asc&page=2&size=20
    &locale=vi-VN&currency=VND
~~~

Hai requests có thể khác cách viết nhưng cùng ý nghĩa:

~~~text
Request A:
  q = "  keyboard "
  category = ["accessories", "audio"]
  sort = [price ASC, name ASC]
  page = 2, size = 20

Request B:
  q = "keyboard"
  category = ["audio", "accessories"]
  sort = [price ASC, name ASC]
  page = 2, size = 20
~~~

Nếu category là một tập điều kiện OR không có thứ tự, A và B tương đương và nên tạo cùng key sau canonicalization. Nhưng nếu sort order bị đảo, page/size khác, locale/currency khác hoặc tenant khác, kết quả có thể khác và **phải tạo key khác**.

### 1.1. Sơ đồ đường đi

~~~mermaid
flowchart TD
    REQ["HTTP search request"] --> AUTH["Authenticate and authorize"]
    AUTH --> PARSE["Parse typed query"]
    PARSE --> NORM["Normalize only semantics-preserving fields"]
    NORM --> KEY["Build canonical SearchKey"]
    KEY --> CACHE{"Caffeine L1 / Redis L2"}
    CACHE -- HIT --> VALID["Validate scope, revision, freshness"]
    CACHE -- MISS --> SRC["Search DB / search index"]
    SRC --> PAGE["Apply stable sort and pagination"]
    PAGE --> PUT["Populate cache with TTL/version"]
    PUT --> RESP["Return page response"]
    VALID --> RESP
~~~

Key là **định danh của một kết quả có thể tái sử dụng**. Nó phải phản ánh tất cả input làm thay đổi kết quả hoặc quyền được xem kết quả. Bỏ sót một chiều tạo cache collision về mặt ngữ nghĩa; đưa mọi chi tiết không ổn định vào key lại gây cardinality explosion và cache gần như không bao giờ HIT.

### 1.2. Mục tiêu thực hành

Sau bài này, bạn có thể:

1. Phân biệt request URL, query plan, cache key và physical Redis key.
2. Chuẩn hóa query/filter mà không làm đổi semantics tìm kiếm.
3. Thiết kế key bao gồm tenant, quyền truy cập, locale, currency, sort và pagination.
4. Bảo đảm sort ổn định bằng tie-breaker duy nhất.
5. Chọn offset pagination hay cursor/keyset pagination và hiểu tác động lên cache key.
6. Canonicalize map, set, null, default và các kiểu dữ liệu trước khi serialize.
7. Dùng hash/schema version để tạo key gọn, deterministic giữa JVMs.
8. Áp dụng Spring Cache, Caffeine và Redis theo cùng một key contract.
9. Xử lý invalidation khi source/search index thay đổi.
10. Kiểm thử equivalence, isolation, pagination stability, cardinality và stale results.
11. Đo source QPS, hit rate, p95/p99 và memory để đánh giá key design.
12. Tạo một bài thực hành có thể triển khai, đo và kiểm chứng.

## 2. Cache key đại diện cho semantics, không đại diện cho chuỗi URL thô

### 2.1. Phân biệt bốn lớp

| Lớp | Ví dụ | Vai trò |
| --- | --- | --- |
| HTTP request | Query params, headers, authenticated principal | Đầu vào từ client |
| Normalized query | Typed filters, canonical sort, page/cursor | Ý nghĩa truy vấn đã parse |
| Logical cache key | Tenant + query + filters + sort + page + version | Định danh kết quả |
| Physical cache key | Prefix + hash/canonical encoding | Key lưu trong Caffeine/Redis |

Không dùng raw URL làm key theo thói quen. URL có thể chứa parameter order khác nhau, percent-encoding khác nhau, whitespace, repeated parameters, defaults hoặc cursor token không deterministic. Hai URLs khác chuỗi chưa chắc khác truy vấn; hai URLs giống nhau cũng chưa chắc cùng quyền truy cập nếu response phụ thuộc authenticated principal.

### 2.2. Hai lỗi đối nghịch

**Key thiếu chiều:**

~~~text
search:keyboard:page=0:size=20
~~~

Nếu key không có tenant, locale, currency hoặc sort, nhiều truy vấn khác nghĩa có thể đụng cùng entry.

**Key chứa quá nhiều chi tiết:**

~~~text
search:<raw-url-with-random-trace-id-and-request-timestamp>
~~~

Mỗi request tạo key khác dù query semantics không đổi, làm hit rate thấp và Redis memory tăng. Request ID, trace ID, header transport không ảnh hưởng kết quả thì không thuộc key.

### 2.3. Nguyên tắc thiết kế

Một cache key đúng phải có các thuộc tính:

- **Complete:** bao gồm mọi dimension có thể làm kết quả hoặc quyền truy cập thay đổi.
- **Canonical:** input tương đương theo semantics tạo cùng biểu diễn.
- **Deterministic:** mọi JVM/version được phép đọc cùng cache tạo cùng key.
- **Unambiguous:** không có collision do delimiter hoặc serialization mơ hồ.
- **Bounded:** query/filter/page size được giới hạn để tránh key/value cardinality vô hạn.
- **Versioned:** thay đổi query semantics, analyzer hoặc schema có thể tách namespace.
- **Safe:** không lộ secrets/PII qua key names, metrics hay logs.

Không phải mọi endpoint đều cần cache. Query quá cá nhân hóa, high-cardinality hoặc cần strong consistency có thể không phù hợp cache kết quả toàn trang.

### 2.4. Query result cache và entity cache là hai loại khác nhau

**Search result cache** thường lưu một trang kết quả, danh sách IDs, total count hoặc projection theo query. **Entity/object cache** lưu dữ liệu một sản phẩm theo ID/revision.

~~~text
Search result:
  key = tenant + query + filters + sort + page/cursor
  value = [product IDs/projections, total, snapshot metadata]

Entity cache:
  key = tenant + product ID + entity revision
  value = Product DTO
~~~

Khi sản phẩm thay đổi, một entity key có thể invalidate dễ dàng theo ID; nhưng nhiều search result keys có thể chứa sản phẩm đó, và total count/sort position cũng có thể thay đổi. Vì vậy không dùng một key đơn giản cho cả hai lớp.

### 2.5. Cache trang kết quả hay cache toàn bộ ID set?

Có hai chiến lược:

- **Cache từng page:** value chỉ chứa một trang, total count và metadata. Key phải chứa offset/cursor và page size. Dung lượng từng entry nhỏ hơn nhưng nhiều page variants.
- **Cache result set/ordered IDs:** key chỉ chứa query/filter/sort/snapshot; page được cắt từ danh sách. Có thể giảm repeated searches nhưng value lớn, dễ vượt memory và giới hạn result count.

Một hệ có hàng triệu kết quả không nên cache toàn bộ IDs chỉ để phục vụ page đầu. Chọn theo cardinality, access pattern, payload size và source cost.

## 3. Xác định mọi dimension làm thay đổi kết quả

### 3.1. Ma trận thành phần của SearchKey

| Dimension | Ví dụ | Khi nào bắt buộc |
| --- | --- | --- |
| Cache region/schema version | `search-page:v3` | Luôn có namespace/version |
| Trusted tenant scope | `tenant=t17` | Data/visibility phụ thuộc tenant |
| Authorization scope/version | Role/policy epoch | Result khác theo quyền |
| Locale/language | `vi-VN` | Text, collation hoặc labels khác |
| Currency/price list | `VND`, contract tier | Giá hiển thị phụ thuộc currency/price list |
| Normalized query | `keyboard` | Text search |
| Filters | category, brand, availability | Mọi điều kiện lọc |
| Sort specification | price ASC, id ASC | Thứ tự kết quả |
| Pagination | page/offset/limit hoặc cursor | Trang trả về |
| Snapshot/index generation | index generation 482 | Consistency và freshness |
| Search analyzer version | analyzer-v5 | Tokenization/normalization đổi |
| Projection/fields | card vs full DTO | Response fields khác |
| Feature/config version | ranking-v2 | Ranking/feature ảnh hưởng kết quả |
| Time bucket/timezone | date range, local day | Kết quả phụ thuộc thời gian |

Không cần nhét mọi dimension vào mọi key nếu chúng không ảnh hưởng value. Nhưng quyết định loại bỏ dimension phải dựa trên semantics và test, không dựa trên giả định “thường thì giống nhau”.

### 3.2. Tenant phải lấy từ security context đáng tin

Nếu API nhận `tenantId` từ query parameter nhưng không kiểm caller có quyền tenant đó, việc đưa parameter vào cache key không sửa được authorization bug. Tenant scope nên được resolve từ authenticated context/membership check và truyền xuống key factory dưới dạng **trusted scope**.

~~~text
caller token -> authenticate
              -> resolve allowed tenant
              -> authorize requested search
              -> build key with trusted tenant
              -> cache lookup
~~~

Không đặt kiểm quyền chỉ trong method `@Cacheable` có thể bị bỏ qua trên HIT. Cache key phân tách dữ liệu là một lớp bảo vệ bổ sung; nó không thay thế authorization.

### 3.3. Authorization scope: role, permission epoch hay user ID?

Nếu mọi người trong tenant đều thấy cùng catalog public, tenant scope có thể đủ. Nếu kết quả lọc theo role/entitlements, cần đưa **authorization scope/version** vào key hoặc cache riêng theo user khi thực sự cần.

Ví dụ:

~~~text
tenant=t17, policyEpoch=41, roleScope=buyer
tenant=t17, policyEpoch=42, roleScope=buyer
~~~

Sau khi quyền thay đổi, policy epoch mới tạo namespace mới hoặc buộc revalidation. Nếu key chỉ theo tenant, cache có thể trả tập IDs của người có quyền rộng hơn. Nếu key theo raw user ID cho mọi query, cardinality tăng mạnh. Có thể dùng opaque permission-scope fingerprint với lifecycle rõ; fingerprint không thay việc kiểm quyền thực tế.

### 3.4. Locale, timezone và collation

Locale có thể làm thay đổi:

- Text fields được search.
- Accent/case folding.
- Alphabetical sort/collation.
- Labels và response representation.
- Quy tắc ngày tháng nếu filter là “hôm nay” theo timezone.

Nếu chỉ đổi display label ở tầng ngoài, locale có thể không cần trong result-set key nhưng có thể cần ở projection cache. Nếu search index dùng analyzer theo locale, phải đưa locale/analyzer version vào key. Một filter local date nên canonicalize thành khoảng instant theo timezone semantics đã chốt, không coi mọi `2026-12-05` trên toàn thế giới là cùng một khoảng thời gian.

### 3.5. Currency và price list

Một query sắp xếp theo price có thể khác theo currency, exchange-rate snapshot, tenant contract price list hoặc VAT rules. Key chỉ chứa `sort=price,asc` không đủ nếu nguồn giá phụ thuộc currency/price list.

Nếu exchange rate thay đổi mà response phải reflect ngay, thêm rate revision hoặc không cache giá theo TTL dài. Nếu giá chỉ để hiển thị trong một freshness window, include price-list version/rate bucket theo hợp đồng.

### 3.6. Projection và feature/ranking version

Nếu một API trả `ProductCard` còn API khác trả full product details, đừng dùng cùng key nếu value khác schema/projection. Ranking algorithm hoặc feature flag thay đổi thứ tự cũng làm query result khác. Dùng **projection ID/ranking version** có giá trị hữu hạn, tránh đưa raw header hoặc toàn bộ request metadata vào key.

### 3.7. Time-dependent query

Query như `availableNow`, “trending this hour”, “deal ends today” phụ thuộc thời gian. Đưa timestamp chính xác từng request vào key sẽ làm cache không HIT; bỏ thời gian hoàn toàn lại có thể phục vụ dữ liệu hết hạn. Chọn **time bucket** có ý nghĩa (ví dụ minute/hour) hoặc explicit expiry/freshness rule; bucket phải phù hợp business semantics.

### 3.8. Source/index revision và freshness

Với search engine cập nhật bất đồng bộ, DB commit rev11 chưa chắc search index đã refresh. Cache key có thể chứa `indexGeneration` hoặc snapshot ID để không trộn kết quả của các thế hệ index. Chỉ advance generation khi dữ liệu ở search backend đã thực sự nhìn thấy theo consistency contract; nếu advance quá sớm, key mới vẫn có thể chứa kết quả cũ.

## 4. Chuẩn hóa query text mà không đổi ý nghĩa tìm kiếm

### 4.1. Trim whitespace chỉ khi semantics cho phép

Nếu analyzer bỏ whitespace đầu/cuối, `" keyboard "` và `"keyboard"` có thể canonicalize cùng query. Nhưng whitespace bên trong có thể có nghĩa phrase search, quoted expression hoặc token separation. Không xóa mọi whitespace hay punctuation tùy tiện.

### 4.2. Unicode normalization và case folding phải khớp search analyzer

Hai chuỗi nhìn giống nhau có thể có Unicode code point sequences khác nhau (ví dụ ký tự có dấu ghép và ký tự dựng sẵn). NFKC/NFC/case folding có thể giúp canonicalization, nhưng **chỉ dùng đúng transformation mà search engine áp dụng**. Không tự bỏ dấu tiếng Việt nếu analyzer vẫn phân biệt dấu; không dùng default JVM locale cho case folding.

### 4.3. Ví dụ canonicalizer có chủ đích

~~~java
public final class QueryNormalizer {
    private final Locale searchLocale;

    public QueryNormalizer(Locale searchLocale) {
        this.searchLocale = searchLocale;
    }

    public String normalize(String raw) {
        if (raw == null) {
            return "";
        }
        String unicode = Normalizer.normalize(
            raw, Normalizer.Form.NFC);
        String trimmed = unicode.strip();
        return trimmed.toLowerCase(searchLocale);
    }
}
~~~

Đây chỉ là ví dụ khi search contract xác nhận **case-insensitive theo locale đó** và NFC/strip tương thích với analyzer. Không áp dụng một canonicalizer global cho mọi ngôn ngữ hoặc loại truy vấn. Với query syntax có quoted phrases, operators hoặc case-sensitive tokens, parse thành AST/query model trước khi chuẩn hóa.

### 4.4. Phân biệt absent, empty và null

Các input sau có thể khác semantics:

~~~text
category absent     -> không lọc category
category=[]         -> không có category nào được chọn?
category=null       -> client gửi null?
q absent            -> browse/default query
q=""                -> match all hay invalid?
q=" "               -> normalized empty?
~~~

API phải quy định rõ. Nếu absent và empty tương đương, canonicalizer map về một biểu diễn. Nếu chúng khác, key phải giữ khác biệt. Không để framework bind tất cả thành null rồi vô tình hợp nhất hai truy vấn.

### 4.5. Numeric/date values cần biểu diễn canonical

- Decimal price filter: `10.0` và `10.00` có cùng nghĩa nếu scale không quan trọng; normalize theo domain precision.
- Currency: số tiền không thể normalize độc lập khỏi currency.
- Instant: serialize UTC ISO-8601 hoặc epoch theo precision đã định; không để timezone host ảnh hưởng.
- Local date: cần timezone nếu range được diễn giải theo local day.
- Range: phân biệt inclusive/exclusive bounds; `[10,20]` khác `(10,20]`.
- Boolean/default: `false` khác absent nếu default semantics khác.

### 4.6. Query length và syntax limits

Đặt max query length, số filter terms, số sort terms và giới hạn page size. Query quá dài/regex wildcard rộng có thể tiêu tốn search engine, tạo key cardinality cao và khó cache. Validate query AST/operator allowlist trước cache lookup; không dùng raw query để tạo SQL fragments hay sort column động.

### 4.7. Không normalize theo transport headers không liên quan

Trace ID, request ID, User-Agent, connection ID, header ordering và client timestamp thường không làm thay đổi search result. Không đưa chúng vào key. Nếu một header thực sự thay đổi representation (ví dụ API version hoặc locale), đưa **giá trị semantics đã validate** vào key, không copy toàn bộ headers.

## 5. Chuẩn hóa filters và collections theo semantics

### 5.1. Filter map phải có thứ tự ổn định

Hai maps có cùng entries nhưng insertion order khác nhau phải tạo cùng canonical representation nếu map order không ảnh hưởng query:

~~~text
A = {brand=acme, category=audio}
B = {category=audio, brand=acme}
~~~

Không dựa vào `HashMap.toString()` hoặc thứ tự iteration của map để tạo key. Dùng sorted map/explicit field ordering.

### 5.2. Set filter và ordered filter khác nhau

Nếu `category IN (audio, accessories)` là một set, thứ tự values không quan trọng:

~~~text
category=[audio, accessories]
category=[accessories, audio]
=> same canonical filter
~~~

Nhưng một filter kiểu “boost brands theo thứ tự ưu tiên” có thể là list có thứ tự:

~~~text
boost=[acme, zen]
boost=[zen, acme]
=> different query semantics, different key
~~~

Canonicalizer phải biết từng field là **set-valued** hay **ordered**. Không sort mọi list một cách mù quáng.

### 5.3. Filter cần typed operator

Chỉ lưu `field=value` chưa đủ. Các điều kiện sau khác nhau:

~~~text
price > 100
price >= 100
price IN [100, 200]
price BETWEEN [100, 200] inclusive
price BETWEEN (100, 200] exclusive/inclusive
~~~

Key phải bao gồm operator, normalized values, inclusivity và field type. Với nested filters, parse thành AST có cấu trúc; nếu AND terms có thể commute thì canonicalize child order, còn OR/priority/ranking semantics phải được giữ đúng. Chỉ reorder node khi đã chứng minh phép biến đổi tương đương với query engine.

### 5.4. Repeated query parameters có semantics riêng

HTTP query:

~~~http
?category=audio&category=accessories
~~~

có thể nghĩa OR trong một API, AND trong API khác hoặc lỗi validation. Tương tự `tag=a,b` có thể khác `tag=a&tag=b`. Parse theo API contract trước khi tạo key; đừng tự chuyển repeated params thành set nếu backend hiểu chúng theo thứ tự hoặc AND.

### 5.5. Default values phải được canonicalize có chủ đích

Nếu API mặc định `sort=createdAt,desc` khi client bỏ sort, request absent và request gửi explicit default có thể cùng kết quả. Hãy map cả hai về cùng typed `SortSpec` trước key creation. Nếu default sort thay đổi theo API version, **key schema/query semantics version** phải đổi để không đọc entries cũ.

### 5.6. Ví dụ canonical filter model

~~~java
enum FilterOperator {
    EQ, IN, GT, GTE, LT, LTE, RANGE
}

record FilterTerm(
    String field,
    FilterOperator operator,
    List<String> canonicalValues,
    boolean lowerInclusive,
    boolean upperInclusive
) {}

record SortTerm(
    String field,
    String direction,
    String nullOrder,
    String collation
) {}
~~~

Các strings ở ví dụ cần được validate và map từ enums/allowlists thực. Không chấp nhận field/operator tùy ý do client cung cấp để ghép SQL hoặc search query. `canonicalValues` phải dùng representation theo kiểu dữ liệu (decimal precision, UTC instant, currency, case policy).

### 5.7. Canonicalization là phép biến đổi có thể test

| Kiểu | Canonical form | Lỗi nếu làm sai |
| --- | --- | --- |
| Set of categories | Unique sorted values | Key khác nhau cho cùng tập |
| Ordered ranking list | Original validated order | Hợp nhất truy vấn khác thứ tự |
| Decimal amount | Fixed domain scale + currency | `10.0`/`10.00` lệch hoặc currency collision |
| Instant | UTC + precision cố định | JVM timezone làm key khác |
| Local date | Date + timezone/range semantics | “Today” khác vùng giờ |
| Boolean | `true`/`false` | Absent và false bị nhập nhằng |
| Range | Operator + bounds + inclusivity | Range semantics collision |
| Enum | Stable external code | Enum rename làm thay key ngoài ý muốn |

## 6. Sort specification phải đầy đủ và có thứ tự ổn định

### 6.1. Thứ tự sort là một phần của kết quả

~~~text
sort=price ASC, name ASC
sort=name ASC, price ASC
~~~

Hai truy vấn có thứ tự ưu tiên khác nhau, nên keys phải khác. Sort terms là **ordered list**, không được sắp xếp alphabetically trong canonicalizer như set filters.

### 6.2. Chỉ cho phép sort fields đã định nghĩa

Client có thể gửi `sort=price,asc` nhưng backend phải map từ allowlist:

~~~java
enum ProductSortField {
    PRICE, NAME, CREATED_AT, POPULARITY, PRODUCT_ID
}

enum Direction {
    ASC, DESC
}
~~~

Map enum sang database column/search field cố định. Không đưa raw client string vào SQL `ORDER BY`, vì parameter binding thường không áp dụng cho column identifiers. Validate direction/null ordering/collation; reject field không hợp lệ.

### 6.3. Tie-breaker duy nhất giúp phân trang ổn định

Sort theo price có nhiều sản phẩm cùng giá. Nếu query:

~~~sql
ORDER BY price ASC
LIMIT :limit OFFSET :offset
~~~

thứ tự giữa các rows cùng price không được bảo đảm nếu không có tie-breaker. Một execution có thể trả row X ở page 2, execution khác đưa X sang page 3. Dùng sort ổn định:

~~~sql
ORDER BY price ASC, product_id ASC
LIMIT :limit OFFSET :offset
~~~

Key cần chứa **toàn bộ sort tuple**, kể cả tie-breaker và direction. Với null values, xác định `NULLS FIRST/LAST`; với text, xác định collation/analyzer; không để DB collation version thay kết quả nhưng key không đổi.

### 6.4. Tie-breaker không nhất thiết luôn là ID

Dùng một field duy nhất, immutable và có total ordering. Có thể là composite `(created_at, id)` nếu `created_at` không unique; phần cuối phải đủ để phân biệt mọi rows. Nếu tie-breaker có thể đổi khi update, cursor/page consistency sẽ khó giữ.

### 6.5. Sort theo relevance/ranking cần version

Search engine có thể xếp theo score/relevance; score có thể phụ thuộc analyzer, model, feature flags hoặc index snapshot. Key nên bao gồm **ranking algorithm version**, analyzer/index generation và mọi tuning parameter làm thứ tự thay đổi. Không dùng một string `sort=relevance` chung qua nhiều model versions.

### 6.6. Sort theo field nhạy cảm hoặc phụ thuộc quyền

Nếu người dùng chỉ được sort theo fields trong scope quyền, validate permission trước khi query và cache. Không để cached sorted IDs của một role rộng được tái sử dụng cho role hẹp. Include permission scope/version khi thứ tự hoặc tập kết quả phụ thuộc quyền.

### 6.7. Sort normalization mẫu

~~~text
Input:
  sort=price,ASC
  sort=productId,asc

Canonical:
  [PRICE:ASC:NULLS_LAST:NUMERIC,
   PRODUCT_ID:ASC:NOT_NULL:IDENTITY]
~~~

Ví dụ quy ước null/collation là minh họa. Chuẩn hóa case của direction/field theo allowlist; **không đổi thứ tự terms**. Nếu hệ tự append `productId ASC` làm tie-breaker, append trước khi tạo key để mọi callers dùng cùng stable order.

### 6.8. Sort key phải tương thích query execution

Nếu key chứa `NAME ASC COLLATION vi-VN`, query engine phải thật sự chạy đúng collation đó. Đừng ghi metadata trong key nhưng thực thi SQL với default collation khác. Có thể test bằng fixtures có dấu, chữ hoa/thường và strings có cùng collation weight.

## 7. Pagination: offset, keyset và cursor tạo key khác nhau

### 7.1. Offset pagination cần page và size

Với page index zero-based:

~~~text
page=0, size=20 -> offset=0
page=1, size=20 -> offset=20
page=2, size=20 -> offset=40
~~~

Page number/offset và page size ảnh hưởng tập records trả về; **phải có trong page cache key**. Page 2 size 20 khác page 2 size 50. Kiểm max page size để ngăn client yêu cầu response quá lớn.

### 7.2. Deep offsets có thể tốn DB dù cache HIT tổng cao

`OFFSET 100000 LIMIT 20` có thể khiến DB/search engine phải duyệt/skip rất nhiều records tùy query plan. Cache chỉ giúp nếu page đó đã warm; deep pages thường ít được truy cập, tạo long-tail MISS đắt. Cần đo latency theo offset buckets, index/query plan và source work. Đừng cache mọi page number vô hạn.

### 7.3. Keyset pagination dùng sort tuple

Nếu sort `createdAt DESC, productId DESC`, cursor position có thể là:

~~~json
{
  "createdAt": "2026-12-05T03:00:00Z",
  "productId": 4821
}
~~~

Next page query:

~~~sql
WHERE (created_at, product_id) < (:cursorCreatedAt, :cursorId)
ORDER BY created_at DESC, product_id DESC
LIMIT :pageSize
~~~

Đây là ví dụ cho DB hỗ trợ row-value comparison; với null/order semantics hoặc dialect khác, biểu thức cần điều chỉnh. Cursor chứa **mọi sort fields và tie-breaker**. Key phải có canonical cursor position và page size, cùng query/filter/sort/snapshot context.

### 7.4. Cursor token opaque không nhất thiết là canonical position

API có thể gửi một signed token chứa sort values, query fingerprint, expiry và snapshot. Token có thể khác bytes do nonce/signature rotation dù cùng position. Nên validate/decode token, kiểm chữ ký và scope, sau đó tạo cache key từ **semantic cursor state** đã canonicalize, không dựa vào raw token string nếu token không deterministic.

Nếu cursor token là bearer capability, không log nó hoặc đưa nguyên token vào metrics. Đừng chấp nhận cursor thuộc tenant/filter/sort khác.

### 7.5. Bind cursor vào query và quyền truy cập

Một cursor hợp lệ cần ràng buộc với tenant/auth scope, normalized query và filters, sort tuple/direction/null policy, page size/maximum window, index/snapshot generation khi có, cùng expiry/version/signature. Nếu client dùng cursor từ query category=audio cho category=video, reject. Nếu role bị revoke, cursor cũ không được bỏ qua authorization.

### 7.6. Inserts/deletes giữa các pages có thể gây duplicate hoặc skip

Offset pagination không snapshot có thể thay đổi khi rows được insert/delete trước offset. Ví dụ page 0 đã trả rows 1–20; trước page 1 có row mới chèn lên đầu; offset 20 có thể trả lại row 20 hoặc bỏ row 21 tùy DB ordering. Keyset ổn định hơn với sort tuple nhưng vẫn cần snapshot semantics nếu update sort fields có thể di chuyển rows.

Khi yêu cầu một search session nhất quán, dùng snapshot/index generation/point-in-time handle nếu backend hỗ trợ, và đưa snapshot identity vào cursor/key. Nếu chấp nhận eventual pagination, document rằng các pages phản ánh dữ liệu theo thời điểm mỗi request.

### 7.7. Page response thường gồm cả items và total count

~~~json
{
  "items": ["..."],
  "page": 2,
  "size": 20,
  "totalElements": 4832,
  "hasNext": true,
  "snapshot": "idx-482"
}
~~~

`totalElements` có thể được tính bằng query khác và có chi phí riêng. Nếu page items và total count có freshness khác nhau, không nên cache chúng như một value bất biến chung mà không có revision/snapshot. Với một search index eventual, total count có thể thay đổi sau refresh dù IDs của page vẫn giống.

### 7.8. Page size và total count phải có guardrails

Đặt maximum page size, giới hạn offset/deep page hoặc yêu cầu cursor, giới hạn số filter clauses/wildcards, có budget cho exact count, dùng approximate count nếu API contract cho phép, không cache result pages vô hạn cho arbitrary cursors và dùng TTL/cardinality controls.

### 7.9. Cache result-set key và page key

~~~text
result-set key:
  tenant + query + filters + sort + snapshot

page key:
  result-set fingerprint + offset/cursor + pageSize
~~~

Result-set value có thể lưu ordered IDs và page cache chỉ cắt phần cần thiết. Hoặc cache từng page trực tiếp với toàn bộ query context. Tách tầng tăng khả năng reuse nhưng cũng tăng invalidation/metadata complexity; đo value size, page reuse và total count freshness.

### 7.10. Cursor pagination không làm cache key đơn giản hơn nếu cursor thay đổi liên tục

Một cursor mỗi lần next-page có vị trí khác nên page key khác là đúng. Cursor chứa timestamp chính xác hoặc random token cần được canonicalize về semantic position/snapshot. Đừng bỏ cursor khỏi key để “tăng HIT”; điều đó có thể trả cùng trang cho mọi vị trí.


## 8. Canonical serialization và physical cache key

### 8.1. Không nối chuỗi bằng delimiter tùy tiện

Ví dụ:

~~~text
tenant + ":" + query + ":" + filters
~~~

có thể collision nếu value chứa dấu `:` hoặc list dùng cùng delimiter. Không dựa vào `HashMap.toString()`, `record.toString()` hay object identity. Dùng typed structured serialization hoặc encoding có length/type boundaries.

### 8.2. Canonical JSON là một lựa chọn

Canonical serializer phải ổn định về property/field order, map key order, enum representation, decimal/date/time formats, null/absent/default semantics, list order theo query semantics, UTF-8 encoding và canonicalization/schema version.

Jackson có thể cấu hình sorted properties và map entries, nhưng cấu hình serializer không tự biết filter list nào là set và list nào có thứ tự. Normalize query **trước serialization**.

### 8.3. SearchKey typed model

~~~java
record SearchKey(
    int keySchemaVersion,
    String tenantScopeFingerprint,
    String authorizationEpoch,
    String locale,
    String currency,
    String normalizedQuery,
    SortedMap<String, List<String>> filters,
    List<SortTerm> sort,
    Integer page,
    Integer size,
    String cursorPosition,
    String snapshotId,
    String analyzerVersion,
    String projection
) {}

record SortTerm(
    String field,
    String direction,
    String nullOrder,
    String collation
) {}
~~~

Đây là model minh họa. Nên dùng enums/value objects, validate mọi field và tránh nullable fields nhập nhằng. Page hoặc cursor tùy mode; không cho cả hai mang giá trị mâu thuẫn. Map đã sorted; từng filter list có thể sorted hoặc giữ thứ tự tùy semantics. Sort terms luôn giữ thứ tự ưu tiên.

### 8.4. Hash canonical representation để key gọn

~~~text
canonical SearchKey
       |
       v
canonical UTF-8 bytes
       |
       v
SHA-256
       |
       v
search:v3:<hex digest>
~~~

SHA-256 full digest là lựa chọn đơn giản, dễ review. Hash tránh physical key quá dài và giảm lộ raw query/tenant trong key names, nhưng **không mã hóa dữ liệu**: dictionary attack có thể đoán query phổ biến. Không log canonical plaintext. Nếu threat model yêu cầu chống guessing offline, cân nhắc HMAC với secret được quản lý/rotate và versioned namespace.

### 8.5. Java code tạo digest

~~~java
public final class SearchCacheKeyFactory {
    private final ObjectMapper canonicalMapper;

    public SearchCacheKeyFactory(ObjectMapper canonicalMapper) {
        this.canonicalMapper = canonicalMapper;
    }

    public String redisKey(SearchKey key) {
        try {
            byte[] canonical =
                canonicalMapper.writeValueAsBytes(key);
            byte[] digest = MessageDigest
                .getInstance("SHA-256")
                .digest(canonical);
            return "search:v" + key.keySchemaVersion()
                + ":" + HexFormat.of().formatHex(digest);
        } catch (JsonProcessingException | NoSuchAlgorithmException e) {
            throw new IllegalStateException(
                "Cannot create canonical search key", e);
        }
    }
}
~~~

Code lược imports/bean wiring. `canonicalMapper` phải được cấu hình và test deterministic; nếu default mapper serialize map/records khác nhau qua JVM versions, digest có thể lệch. Không nuốt exception rồi trả một constant key vì như vậy mọi requests có thể đụng một entry.

### 8.6. Cấu hình Jackson là một phần của contract

~~~java
ObjectMapper canonicalMapper = JsonMapper.builder()
    .enable(MapperFeature.SORT_PROPERTIES_ALPHABETICALLY)
    .enable(SerializationFeature.ORDER_MAP_ENTRIES_BY_KEYS)
    .build();
~~~

API/config names phụ thuộc Jackson version. Ngoài map/property order, canonicalizer vẫn phải tự sort set-valued filter values, normalize decimals/timezones, preserve sort term order và biểu diễn absent/default đúng semantics. Pin schema version và tạo **golden test vectors** để mọi JVM tính ra cùng digest.

### 8.7. Physical key prefix tách region và schema

~~~text
data-cache:search-page:v3:<sha256>
data-cache:search-set:v3:<sha256>
data-cache:product-card:v4:<sha256>
~~~

Prefix gồm cache region và key schema version. Tránh raw search text, email hoặc session token trong physical key. Nếu cần debug, dùng protected fingerprint metadata trong logs với retention/access controls; không đưa canonical plaintext vào metrics.

### 8.8. Redis Cluster hash tags chỉ khi cần atomic multi-key operations

Redis Cluster route keys theo hash slot. Nếu Lua script/MULTI cần nhiều keys cùng slot, có thể dùng:

~~~text
search:{<digest>}:value
search:{<digest>}:generation
~~~

Không dùng hash tag chỉ là tenant ID cho mọi queries của tenant lớn nếu điều đó dồn keys vào một shard. Chọn hash tag theo **atomicity boundary** nhỏ nhất. Nếu chỉ GET/SET một key, thường không cần tag đặc biệt.

### 8.9. Hash collision và HMAC

SHA-256 full digest có collision risk rất thấp cho cache key thông thường; không tự truncate còn 32 bits để tiết kiệm vài bytes. Nếu truncate, phân tích xác suất collision theo số lượng keys và consequence. HMAC giảm khả năng người có Redis read access đoán query từ digest, nhưng secret rotation làm physical keys đổi và cần migration/version strategy. Hash/HMAC không thay Redis ACL, encryption at rest hay authorization.

### 8.10. Không đưa digest vào metric labels

`search:v3:<digest>` có cardinality gần bằng số queries. Metrics chỉ nên dùng labels hữu hạn như `cache=searchPage`, `tier=redis`, `outcome=hit|miss|error`, `route=/products/search`, `sort_class=price|relevance`. Không gắn raw key, query, tenant ID hoặc cursor token vào Prometheus labels.

## 9. Tích hợp Spring Cache: canonicalize trước proxy, cache sau authorization

### 9.1. Pipeline đúng thứ tự

~~~text
HTTP request
  -> authenticate caller
  -> resolve trusted tenant and authorization scope
  -> parse/validate filters, sort and pagination
  -> normalize semantics
  -> construct canonical SearchKey
  -> call separate Spring-managed cached bean
       -> @Cacheable proxy
            -> HIT: return cached page
            -> MISS: execute repository/search source
~~~

Authorization phải xảy ra trước cache lookup nếu value private. Đừng đặt check quyền duy nhất bên trong body method `@Cacheable` vì body có thể không chạy trên HIT.

### 9.2. Key factory nhận trusted context

~~~java
public SearchKey create(
        AuthenticatedUser caller,
        SearchRequest request,
        SearchContext context) {

    String tenant = authorization.requireSearchTenant(
        caller, request.tenantHint());

    SortedMap<String, List<String>> filters =
        filterCanonicalizer.canonicalize(request.filters());

    List<SortTerm> sort =
        sortCanonicalizer.withStableTieBreaker(
            request.sort(), ProductSortField.PRODUCT_ID);

    String query = queryNormalizer.normalize(
        request.query(), context.locale());

    return new SearchKey(
        3,
        context.opaqueTenantScope(tenant),
        context.authorizationEpoch(caller, tenant),
        context.locale().toLanguageTag(),
        context.currencyCode(),
        query,
        filters,
        sort,
        request.page(),
        request.size(),
        context.canonicalCursor(request.cursor()),
        context.searchSnapshot(),
        context.analyzerVersion(),
        request.projection()
    );
}
~~~

Đây là pseudocode gần Java, lược constructors/types. `opaqueTenantScope` và `authorizationEpoch` là dữ liệu nội bộ có kiểm soát; không lấy tenant/role tùy tiện từ request. `canonicalCursor` phải verify signature/scope trước khi dùng. Filter canonicalizer cần biết field nào set-valued; sort canonicalizer giữ thứ tự và append tie-breaker duy nhất.

### 9.3. Tách facade khỏi cached loader

~~~java
@Service
public class ProductSearchFacade {
    private final AuthorizationService authorization;
    private final SearchKeyFactory keyFactory;
    private final CachedSearchPage cachedPage;

    public ProductSearchFacade(
            AuthorizationService authorization,
            SearchKeyFactory keyFactory,
            CachedSearchPage cachedPage) {
        this.authorization = authorization;
        this.keyFactory = keyFactory;
        this.cachedPage = cachedPage;
    }

    public SearchPage search(
            AuthenticatedUser caller,
            SearchRequest request) {
        SearchContext context =
            authorization.authorizedSearchContext(caller, request);
        SearchKey key = keyFactory.create(caller, request, context);
        return cachedPage.load(key);
    }
}
~~~

`CachedSearchPage` phải là Spring-managed bean khác để invocation đi qua proxy. Đừng gọi một method `this.load()` trong cùng bean rồi kỳ vọng `@Cacheable` luôn áp dụng.

### 9.4. Custom KeyGenerator dùng digest

~~~java
@Configuration
public class SearchCacheConfiguration {
    @Bean("searchKeyGenerator")
    KeyGenerator searchKeyGenerator(
            SearchCacheKeyFactory keyFactory) {
        return (target, method, params) -> {
            SearchKey key = (SearchKey) params[0];
            return keyFactory.redisKey(key);
        };
    }
}
~~~

Đây là ví dụ Spring `KeyGenerator`, lược imports. Method được cache phải nhận đúng một `SearchKey` hoặc generator phải validate argument types. Không đưa toàn bộ `SearchKey.toString()` làm key; chỉ dùng canonical digest.

### 9.5. Cached loader và source query

~~~java
@Service
public class CachedSearchPage {
    private final ProductSearchRepository repository;

    public CachedSearchPage(ProductSearchRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheNames = "searchPage",
        cacheManager = "searchCacheManager",
        keyGenerator = "searchKeyGenerator",
        unless = "#result == null")
    public SearchPage load(SearchKey key) {
        return repository.search(
            key.normalizedQuery(),
            key.filters(),
            key.sort(),
            key.page(),
            key.size(),
            key.cursorPosition(),
            key.snapshotId(),
            key.locale(),
            key.currency()
        );
    }
}
~~~

Đây là minh họa API; cần cache manager/bean, repository mapping và imports thực tế. `unless` tránh cache null result, nhưng không tự xử lý exceptions. Không cache timeout/HTTP 5xx như empty page. Nếu method trả Optional, reactive publisher hoặc asynchronous value, semantics caching phải được xác minh theo Spring version/provider.

### 9.6. Không dùng object mutable làm cache key

Sau khi tạo SearchKey, mọi nested collections phải immutable/copy defensively. Nếu list/map thay đổi sau khi hash, cùng object có thể đại diện semantics khác nhau trong lúc cache call. Dùng `List.copyOf`, unmodifiable sorted maps hoặc immutable value objects.

### 9.7. @Cacheable không tự bảo đảm multi-tier coherence

Một `searchCacheManager` có thể backing Redis hoặc custom Caffeine+Redis tier. Chỉ khai báo `cacheManager` không làm hai tầng tự invalidated. Nếu có L1 Caffeine, cần test local TTL, invalidation broadcast, reconnect/revision check và đo L1/L2 outcomes riêng. Một L1 HIT không nhất thiết chạm Redis.

### 9.8. @Cacheable(sync=true) không phải distributed lock mặc định

`sync=true` có semantics tùy provider. Nó có thể giảm duplicate loading trong phạm vi implementation, nhưng không được mặc định phối hợp mọi JVM. Nếu query đắt và hot key, cần explicit single-flight/lease hoặc source admission theo thiết kế, cùng fencing/version checks khi stale loader nguy hiểm.

### 9.9. Cache empty pages có chủ đích

Một query không có kết quả có thể được cache ngắn hạn để tránh lặp source query. Nhưng phân biệt empty result đã xác thực, invalid filter/query syntax, authorization denied, search backend timeout và partial result khi shard lỗi. Chỉ cache **authoritative empty result** theo scope và TTL; không cache backend error thành empty page để nâng HIT rate giả tạo.

### 9.10. Cache result IDs và entity values có thể tách riêng

Một page có thể cache ordered product IDs và metadata; ProductCard DTO nằm ở entity cache. Khi một product đổi tên/price, entity cache và page sort position có invalidation khác nhau. Nếu sort theo price/name, mutation có thể làm product chuyển page; chỉ update DTO cache mà không refresh search result pages sẽ để pagination sai.

## 10. Invalidation khi dữ liệu tìm kiếm thay đổi

### 10.1. Một mutation có thể ảnh hưởng nhiều search keys

Một product đổi price có thể làm thay đổi trang sort theo price, query filter `price < 500000`, query filter category/availability nếu fields thay đổi, total count, ranking theo popularity/relevance và search suggestions/facets/aggregations.

Không thể chỉ evict `product:42` rồi cho rằng mọi search pages liên quan đã cập nhật. Search result cache có **fan-out invalidation problem**: một mutation có thể ảnh hưởng rất nhiều query combinations mà hệ không lưu lại đầy đủ danh sách keys.

### 10.2. Generation/version namespace tránh phải xóa mọi page key

Một cách tiếp cận là gắn search index generation:

~~~text
search:v3:idx-482:<query-digest>
search:v3:idx-483:<query-digest>
~~~

Khi search index đã refresh xong và generation mới visible, các requests tạo key mới. Entries cũ trở thành unreachable theo read path và tự hết TTL/được cleanup. Cách này giúp tránh scan/xóa hàng triệu query keys, nhưng tạm thời giữ cả hai generations và cần memory/retention budget.

### 10.3. Chỉ advance generation sau khi source/index có dữ liệu mới

Sai thứ tự:

~~~text
DB commit rev11.
Immediately set indexGeneration=483.
Search index still contains rev10.
New key idx-483 loads old rev10 result.
~~~

Generation mới không làm search backend tự cập nhật. Với indexing bất đồng bộ, chỉ advance watermark khi refresh/commit point tương ứng đã được xác nhận; hoặc đưa explicit source revision/snapshot vào consistency gate. Nếu API chấp nhận lag, document freshness SLO và không tuyên bố read-after-write mạnh hơn thực tế.

### 10.4. Transactional outbox nối DB mutation với index update

~~~mermaid
sequenceDiagram
    participant API as Writer API
    participant DB as Database
    participant O as Outbox worker
    participant IDX as Search index
    participant GEN as Generation store
    API->>DB: Update Product42 rev11
    API->>DB: Insert ProductChanged event
    API->>DB: Commit transaction
    O->>DB: Read durable event
    O->>IDX: Update document / wait refresh
    IDX-->>O: New revision visible
    O->>GEN: Advance search generation
~~~

Outbox lưu event cùng transaction để giảm nguy cơ commit DB nhưng mất intent cập nhật index. Worker có thể retry/duplicate; xử lý phải idempotent và generation monotonic. Nếu worker advance generation trước khi index visible, key mới vẫn trả data cũ.

### 10.5. Exact invalidation và generation strategy có tradeoff

| Cách | Ưu điểm | Rủi ro/chi phí |
| --- | --- | --- |
| Delete từng query key | Chính xác nếu biết đủ keys | Khó tìm mọi query phụ thuộc; fan-out lớn |
| Short TTL | Dễ triển khai | Stale window và MISS load |
| Index generation namespace | Không cần enumerate mọi query keys | Old/new generations cùng tồn tại; phụ thuộc watermark |
| Per-tenant generation | Giới hạn blast radius | Tenant lớn có hot generation key |
| Per-category/partition generation | Invalidation hẹp hơn | Một query có nhiều partitions; atomic composition phức tạp |
| Source revision check | Stronger freshness gate | Có thể phải query metadata/source mỗi read |

Không có chiến lược chung tốt nhất. Chọn dựa trên update rate, query fan-out, freshness contract, Redis capacity và nguồn nào có thể cung cấp revision đáng tin.

### 10.6. Authorization epoch là một invalidation dimension riêng

Khi permission thay đổi, cache key có thể gồm authorization epoch mới để không dùng results được tạo theo policy cũ. Nhưng old entries vẫn tồn tại và không được phục vụ; authorization phải được kiểm trước cache. Với revoke cần hiệu lực ngay, phải có nguồn quyền authoritative hoặc cơ chế fail closed phù hợp, không chỉ chờ TTL.

### 10.7. Sort/filter field updates phải làm thay đổi result-set generation

Nếu Product42 đổi từ category audio sang video, nó phải rời khỏi tập kết quả audio và có thể xuất hiện trong video. Nếu đổi price, nó có thể chuyển từ page 1 sang page 4. Nếu chỉ cập nhật entity cache, search result page vẫn có ordered IDs/count cũ. Mutation event phải làm mới index/query generation hoặc invalidate các partitions đủ rộng.

### 10.8. Total count và facets cũng là cached outputs

Một search response có thể gồm items, total count, facets và aggregations. Chúng có thể dùng cùng snapshot nhưng có query costs khác nhau. Nếu cache riêng, keys phải phản ánh đúng aggregation filters/projection; nếu cache chung, payload có thể lớn. Kiểm count/facets sau mutations, không chỉ danh sách IDs.

### 10.9. TTL fallback không được che invalidation failure

Nếu event consumer lỗi, short TTL có thể giới hạn stale duration cho public content, nhưng phải ghi invalidation lag/error và cảnh báo. Với permission-sensitive data hoặc checkout-critical search results, stale fallback có thể không được phép. Không ghi `invalidation=success` chỉ vì outbox event đã được enqueue; phân biệt produced, consumed, index-visible và generation-advanced.

## 11. Cardinality, TTL và cache stampede của search keys

### 11.1. Search key cardinality tăng rất nhanh

Một query search có thể kết hợp 100.000 query strings khác nhau, hàng chục category/brand combinations, nhiều sort orders, page sizes và cursor positions, locales/currencies/tenants, cùng index/policy/schema generations. Tích Descartes của các dimensions có thể rất lớn.

Canonical key đúng vẫn có thể tạo **quá nhiều unique keys**. Hit rate thấp không nhất thiết do canonicalization lỗi; có thể workload vốn quá đa dạng để cache result pages hiệu quả.

### 11.2. Cache admission thay vì cache mọi query

Các chiến lược có thể thử:

- Cache queries phổ biến/đủ lặp, bypass one-off queries.
- Không cache arbitrary deep offsets hoặc huge page sizes.
- Giới hạn query length/filter count/wildcard patterns.
- TTL theo class (hot catalog vs personalized search).
- Cache first pages nhiều hơn deep pages nếu access pattern chứng minh.
- Admission theo estimated source cost/popularity, không chỉ frequency.
- Đặt maximum weight/size và eviction policy.

Không bỏ qua correctness/authorization khi bypass cache; bypass vẫn chạy cùng query semantics và validation.

### 11.3. Hash key không làm cardinality biến mất

Hash rút key dài thành digest ngắn nhưng mỗi query khác vẫn tạo một entry riêng. SHA-256 giảm bytes của key string, **không giảm số lượng keys hoặc value memory**. Cần theo dõi entry count, unique key creation rate, entry size p50/p95/p99, eviction/expiration rates, hit ratio by query class, Redis memory và fragmentation.

### 11.4. TTL đồng loạt có thể tạo MISS avalanche

Nếu nhiều pages được populate cùng một lúc với TTL cố định, chúng có thể hết hạn cùng lúc. Deploy đổi schema/index generation cũng tạo một namespace cold. Đo MISS/s và source QPS theo **cửa sổ ngắn**, không chỉ hit rate trung bình một giờ. TTL jitter có thể phân tán expiration nhưng không vượt freshness bound.

### 11.5. Stampede cùng query và stampede nhiều queries

~~~text
Same query:
  500 requests for identical SearchKey -> duplicate search loads

Many queries:
  500 distinct SearchKeys -> 500 different source/search requests
~~~

Per-key single-flight chỉ giảm duplicate loads của cùng key; nó không giới hạn 500 distinct searches. Cần source admission/bulkhead theo search cluster, query complexity budget và request deadlines. Distributed lease phải có owner token/expiry/guard, không tự bảo đảm stale loader không ghi đè result mới.

### 11.6. Stale-while-revalidate chỉ dùng khi business cho phép

Một search page có thể phục vụ snapshot stale ngắn trong lúc refresh nền nếu public catalog contract cho phép. Nhưng page có thể chứa sản phẩm đã hết hàng, giá đã thay hoặc quyền đã bị thu hồi. Phân biệt `freshUntil`, `staleUntil`, source/index generation và response semantics. Không dùng stale-while-revalidate cho private/critical results chỉ để giữ HIT cao.

### 11.7. Negative caching và empty search results

Empty results có thể lặp nhiều, nhất là typo hoặc query không phổ biến. Cache authoritative empty result với TTL ngắn có thể giảm source load. Nhưng query backend timeout, partial shard failure, invalid filter và access denied không được biến thành empty page. Key phải có tenant/auth scope, query, filters, locale và generation giống search results khác.

### 11.8. Memory budget tính cả page size và generations

Một page 100 results × 5 KiB DTO ≈ 500 KiB payload chưa kể serialization metadata; 10.000 such entries đã khoảng 5 GiB bytes payload. Thêm nhiều generations/schema versions và replicas, memory tăng nhanh. Đây là phép tính minh họa; đo serialized bytes thực và Redis memory overhead. Cân nhắc cache IDs/projections nhỏ hơn, maximum page size và TTL/eviction.

### 11.9. Không cache mọi cursor token

Mỗi cursor position có thể tạo key riêng, và một token random/signature có thể khác bytes cho cùng position. Decode/verify cursor rồi canonicalize semantic position. Cache first page hoặc hot continuation pages theo observed reuse; bypass cursor pages gần như luôn unique nếu chi phí source thấp hơn cost lưu/cache churn.

## 12. Observability: biết key nào được tái sử dụng và request nào chậm

### 12.1. Metrics cần đo logical outcomes

Một taxonomy hữu ích:

| Outcome | Ý nghĩa |
| --- | --- |
| `hit_valid` | Value decode/validate/scope/freshness hợp lệ và được dùng |
| `miss` | Cache key absent/expired |
| `negative_hit` | Empty result đã được nguồn xác nhận và cache có chủ đích |
| `decode_error` | Bytes tồn tại nhưng không decode được |
| `stale_rejected` | Entry cũ vượt freshness/revision contract |
| `scope_mismatch` | Tenant/permission scope không khớp |
| `io_error` | Redis/network/auth command error |
| `bypass` | Policy chủ động không cache query |
| `source_error` | Search backend/source lỗi |

Không gộp `io_error`, `decode_error` hoặc `stale_rejected` vào `miss` rồi báo hit rate cao hơn thực tế.

### 12.2. Metric names minh họa

~~~text
search_cache_lookup_total{cache,tier,outcome,route}
search_cache_lookup_duration_seconds{cache,tier,outcome}
search_cache_key_build_duration_seconds{route}
search_cache_entry_bytes{cache}
search_source_query_total{source,outcome,query_class}
search_source_query_duration_seconds{source,query_class}
search_cache_generation_lag_seconds{index}
search_cache_stale_rejected_total{cache,reason}
search_page_size{route}
search_offset_bucket{route}
~~~

Tên cụ thể tùy Micrometer/Prometheus registry. Labels phải có cardinality hữu hạn. Không dùng raw search text, filters, cursor token, tenant ID, cache digest hoặc SQL literal làm labels.

### 12.3. Đo latency theo từng tầng và API route

Cần histogram API p50/p95/p99/p99.9 theo route/status; key canonicalization duration; Caffeine L1 lookup; Redis L2 GET, connection pool wait và bytes; decode/validation; search source query; serialization/response size; fallback/retry/wait duration.

Một key factory chậm vì canonical JSON + hashing một query 50 KiB cũng có thể trở thành bottleneck dù cache HIT 100%. Đo chính quá trình tạo key.

### 12.4. Trace logical search cache và source query

~~~text
HTTP SERVER GET /products/search
  ├─ authorization.check
  ├─ search.key.build
  ├─ cache.lookup [tier=l1, outcome=miss]
  ├─ cache.lookup [tier=l2, outcome=hit]
  │    └─ Redis GET CLIENT
  └─ response.serialize
~~~

Trên source MISS:

~~~text
HTTP SERVER
  ├─ search.key.build
  ├─ cache.lookup [miss]
  │    └─ Redis GET
  ├─ search.source.query
  │    └─ JDBC SELECT / search HTTP CLIENT
  ├─ cache.populate
  │    └─ Redis SET
  └─ response.serialize
~~~

Instrument cache lookup **quanh Cache.get/interceptor**, không chỉ trong method body `@Cacheable` vì body không chạy trên HIT. Sampling traces dùng điều tra critical path; metrics đếm mọi lookup/source calls.

### 12.5. Đừng ghi raw query/cursor vào spans hoặc logs

Search terms có thể chứa personal data hoặc thông tin nội bộ; filters có thể tiết lộ contract/price/tenant. Ghi query class, filter count, sort class, page-size bucket, outcome và một opaque fingerprint có access control nếu thật sự cần. Không log cursor bearer token, raw key hoặc complete request body.

### 12.6. Exemplars nối histogram với trace mẫu

Nếu backend hỗ trợ exemplars, có thể mở sampled trace từ histogram p99. Trace giải thích một request: Redis pool wait, query plan, decode, DB wait hoặc response serialization. Nhưng exemplar không đại diện toàn bộ p99 distribution; giữ histogram/metrics làm nguồn đo, trace làm bằng chứng điều tra.

### 12.7. Key build determinism là một metric/test riêng

Theo dõi số key build errors và compatibility test giữa application versions. Không cần metric per-digest; dùng golden test vectors xác nhận A/B cùng key cho cùng semantic query. Nếu A/B build khác key vì serializer/version mismatch, cache hit rate có thể giảm đột ngột dù Redis khỏe.

## 13. Kiểm thử key semantics, pagination và interoperability

### 13.1. Test equivalence: input khác cú pháp nhưng cùng semantics

Ví dụ nếu category là set, query case-insensitive và default sort được canonicalize:

~~~text
Request A:
  q="  Keyboard "
  category=[audio, accessories]
  sort omitted
  page=0,size=20

Request B:
  q="keyboard"
  category=[accessories, audio]
  sort=createdAt,DESC (explicit default)
  page=0,size=20

Expected:
  same canonical SearchKey and same digest
~~~

Test này chỉ đúng khi search analyzer thực sự bỏ outer whitespace, case-fold và default sort đúng như trên. Nếu không, **đừng ép hai requests thành cùng key**.

### 13.2. Test non-equivalence: dimension đổi thì key đổi

| Thay đổi | Kỳ vọng |
| --- | --- |
| Tenant t17 → t18 | Key khác |
| Permission epoch 41 → 42 | Key khác khi result phụ thuộc policy |
| Locale vi-VN → en-US | Key khác khi search/projection/collation khác |
| Currency VND → USD | Key khác nếu giá/response khác |
| Filter category audio → video | Key khác |
| Filter operator GT → GTE | Key khác |
| Sort price ASC → DESC | Key khác |
| Sort terms đảo thứ tự | Key khác |
| Page 1 → page 2 | Page key khác |
| Size 20 → 50 | Page key khác |
| Cursor position thay đổi | Page key khác |
| Snapshot/index generation đổi | Key khác |
| Analyzer/ranking version đổi | Key khác |
| Trace ID đổi | Key giống |
| Request ID/User-Agent đổi | Key giống nếu không làm thay representation |

### 13.3. Property-based tests cho canonicalizer

Có thể sinh random requests để kiểm các property:

- Permute insertion order của filter map → digest không đổi.
- Permute values của set-valued filter → digest không đổi.
- Permute ordered sort terms → digest thay đổi.
- Thay tenant/scope/permission epoch → digest thay đổi.
- Thêm/bỏ default explicit theo contract → digest giữ nguyên.
- Thay operator/inclusivity/page size/cursor/snapshot → digest thay đổi.
- Cùng SearchKey trên JVMs/builds được phép interoperate → digest giống nhau.
- Không có collision trong generated test corpus có semantics khác.

Không thể chứng minh không có SHA-256 collision bằng một test corpus hữu hạn; test tập trung vào **canonicalization bugs và serialization drift**.

### 13.4. Golden test vectors bảo vệ key schema

~~~json
{
  "schemaVersion": 3,
  "locale": "vi-VN",
  "currency": "VND",
  "query": "keyboard",
  "filters": {
    "brand": ["acme"],
    "category": ["accessories", "audio"]
  },
  "sort": [
    {"field":"PRICE","direction":"ASC"},
    {"field":"PRODUCT_ID","direction":"ASC"}
  ],
  "page": 0,
  "size": 20,
  "snapshotId": "idx-482"
}
~~~

Lưu canonical bytes/digest expected trong test fixture version-controlled **không chứa PII/secret**. Khi nâng Jackson/JDK/enum/schema, test phải cho biết key có thay đổi hay không. Nếu thay đổi có chủ ý, bump key schema version và kế hoạch migration; không âm thầm phá interoperability.

### 13.5. Test cross-JVM key determinism

Khởi động hai app versions/containers được phép chia sẻ Redis:

1. Gửi cùng semantic query tới A và B.
2. Lấy key fingerprint đã redact qua test-only diagnostic hoặc ghi từ source test hook.
3. Assert canonical digest giống nhau.
4. A populate; B phải đọc được entry nếu schema/namespace tương thích.
5. Cùng query nhưng khác tenant/sort/page phải tạo digest khác.
6. Đổi application version để xác minh key schema version/serializer migration.

Không expose physical key/canonical query diagnostics trên production public API.

### 13.6. Test pagination stability

Dùng fixtures có nhiều rows cùng sort value:

~~~text
price=100:
  Product 10
  Product 11
  Product 12

price=200:
  Product 20
  Product 21
~~~

Với `price ASC, productId ASC`, page size 2:

~~~text
page 0: 10, 11
page 1: 12, 20
page 2: 21
~~~

Assert không duplicate/skip khi dataset không đổi. Sau insert/delete/update sort field, test snapshot contract: hoặc pages giữ cùng snapshot, hoặc API document eventual behavior và cursor/snapshot invalidation rõ.

### 13.7. Test cursor binding và tampering

- Cursor query A dùng lại với filters B → reject.
- Cursor tenant t17 dùng ở tenant t18 → reject.
- Cursor sort ASC dùng cho DESC → reject.
- Cursor signature sửa byte → reject.
- Cursor expired/snapshot retired → restart pagination hoặc controlled error.
- Cursor có null sort values → comparator/continuation predicate đúng.
- Cursor chứa timestamp/decimal → canonical precision không làm duplicate/skip.

Không log token trong test output; dùng synthetic fixtures.

### 13.8. Test security scope trước cache HIT

Warm cache với tenant t17, sau đó:

~~~text
Request A: authenticated t17, Product42 -> own page/value.
Request B: authenticated t18, Product42 -> only t18 data.
Request C: t17 after permission revoke -> denied/fresh policy.
~~~

Test cả thứ tự ngược và sau khi cả L1/L2 đã warm. Không chỉ test cold MISS, vì authorization bypass thường lộ khi cache HIT làm method body không chạy.

### 13.9. Test cache invalidation khi sort/filter fields thay đổi

Một product đổi price/category/name có thể di chuyển page hoặc rời result set. Test:

1. Warm pages 0, 1 và total count.
2. Update product để thay filter membership/sort position.
3. Đợi index refresh/required generation theo contract.
4. Đọc lại pages qua node khác.
5. Assert không stale membership/order/count ngoài freshness bound.
6. Đo old generation retention và new generation source loads.

### 13.10. Test query failure không bị cache thành empty result

Cho source stub trả lần lượt timeout, partial shard failure, invalid syntax, authoritative empty và successful page. Assert chỉ authoritative empty được cache theo policy. Backend errors không được biến thành empty page/total=0 và làm các requests sau HIT sai.

### 13.11. Test cardinality/admission

Sinh hàng nghìn one-off queries, deep offsets và cursor tokens. Kiểm admission policy bypass những requests không có reuse/cost hợp lý, cache size/weight không vượt budget, TTL/eviction đúng và source vẫn có limiter. Không để metrics labels tăng theo query strings/digests.

### 13.12. Test TTL bằng đồng hồ phù hợp

Unit tests có thể dùng fake clock cho canonicalizer/freshness policy. Redis TTL integration tests dùng server clock thật và bounded polling; Caffeine tests có thể dùng ticker/fake ticker nếu provider API hỗ trợ. Không cho rằng advance JVM clock làm Redis TTL hết hạn. Assert TTL range thay vì mili giây chính xác.

## 14. Các lỗi thiết kế thường gặp và cách tránh

### 14.1. Key chỉ chứa query string

**Sai:** cùng text query nhưng khác tenant, filter, sort, locale, currency, page hoặc authorization scope vẫn trùng key.

**Sửa:** build typed SearchKey từ mọi dimensions ảnh hưởng result và permission; kiểm bằng non-equivalence tests.

### 14.2. Key chứa raw URL

**Sai:** query parameter order, percent encoding, defaults và cursor tokens khiến cùng semantics tạo nhiều keys.

**Sửa:** parse thành typed request, canonicalize semantics rồi serialize/hash.

### 14.3. Sort list bị sort alphabetically khi canonicalize

**Sai:** `price ASC, name ASC` bị nhập với `name ASC, price ASC`.

**Sửa:** giữ thứ tự sort terms; chỉ sort map/set filter khi semantics unordered.

### 14.4. Thiếu stable tie-breaker

**Sai:** các rows bằng giá có thứ tự không deterministic, page boundaries thay đổi.

**Sửa:** append immutable unique tie-breaker và đưa vào cursor/key.

### 14.5. Bỏ page/cursor khỏi key để tăng HIT

**Sai:** page 0 và page 5 cùng nhận một response.

**Sửa:** include page/offset/size hoặc semantic cursor position/size/snapshot.

### 14.6. Dùng cursor token thô làm semantics

**Sai:** token random/signature khác nhau làm duplicate cache entries, hoặc cursor cũ được dùng với query khác.

**Sửa:** verify signature/scope, decode semantic position, canonicalize và bind với query/sort/snapshot.

### 14.7. Đưa raw tenant/user vào key mà không kiểm quyền

**Sai:** key scope có thể đúng nhưng caller vẫn truy cập trái phép; hoặc key dùng tenant hint không đáng tin.

**Sửa:** authorize trước cache, resolve trusted tenant/permission epoch, test warmed HIT và revoke.

### 14.8. Để map/list serialization không deterministic

**Sai:** A/B dùng HashMap insertion order khác nhau tạo digest khác, làm cache HIT giảm.

**Sửa:** canonical sorted maps, typed filters, deterministic JSON/encoding và golden test vectors.

### 14.9. Không version key khi analyzer/ranking/schema đổi

**Sai:** app mới đọc page result được tạo bởi query semantics cũ.

**Sửa:** include key schema, analyzer, ranking/projection version và migration/retention plan.

### 14.10. Evict entity nhưng quên search result pages

**Sai:** Product đã đổi price/name/category nhưng vẫn nằm ở page cũ hoặc total count cũ.

**Sửa:** generation/index refresh, dependency-aware invalidation và cross-page regression tests.

### 14.11. Advance index generation trước khi refresh visible

**Sai:** key mới nhưng search source vẫn trả index cũ.

**Sửa:** advance watermark sau visibility acknowledgment hoặc dùng explicit consistency gate.

### 14.12. Cache backend error như empty page

**Sai:** timeout/partial search bị lưu thành no results, tạo negative HIT giả.

**Sửa:** phân biệt authoritative empty, validation error, permission denied và infrastructure failure.

### 14.13. Cache mọi query và mọi cursor

**Sai:** unique keys tăng nhanh, eviction/churn/Redis memory cao, hit rate vẫn thấp.

**Sửa:** admission, page-size/offset limits, TTL/weight budget và bypass one-off requests.

### 14.14. Dùng hit rate làm metric thành công duy nhất

**Sai:** không đo key build cost, Redis RTT, decode, source QPS, API p99, stale và authorization.

**Sửa:** route/tier/outcome histograms, good-event SLO, source load/cost và correctness assertions.

### 14.15. Đặt kiểm quyền trong @Cacheable method body

**Sai:** Spring caching proxy có thể trả HIT mà không gọi method body.

**Sửa:** authorization trước proxy và key scope phù hợp; test sau warm cache.

### 14.16. Cho rằng Redis invalidation tự xóa Caffeine L1

**Sai:** node khác có thể HIT local stale mà không gọi Redis.

**Sửa:** L1 coherence, event fan-out/reconnect, revision validation và post-invalidation read tests.

### 14.17. Dùng quá nhiều dimensions không có ý nghĩa

**Sai:** request ID/timestamp/random nonce làm mọi key unique, tăng cardinality và giảm reuse.

**Sửa:** chỉ include semantic inputs; dùng bounded time bucket khi dữ liệu thực sự time-dependent.

### 14.18. Không giới hạn truy vấn đắt

**Sai:** wildcard/regex/deep offset/page size lớn vẫn có thể chạy nguồn rất tốn dù cache key đúng.

**Sửa:** query complexity budget, maximum page size, offset limit/cursor, timeout và source admission.

### 14.19. Runbook khi page trả sai hoặc cache key không HIT như kỳ vọng

1. Ghi lại route, app version, cache region, outcome L1/L2 và snapshot/index generation; không log raw query/cursor/tenant secret.
2. So canonical SearchKey fields của request với golden vector, đặc biệt tenant/policy epoch, normalized filters, ordered sort terms, tie-breaker, page/cursor, locale/currency và projection.
3. Kiểm A/B tạo cùng digest cho cùng semantics; xác minh Redis endpoint, prefix, schema và serializer.
4. Nếu trả sai page/order, so source query và sort tuple thực tế; kiểm null ordering, collation, unique tie-breaker và cursor continuation predicate.
5. Nếu stale sau mutation, kiểm outbox produced/consumed, index refresh visibility, generation advance và L1 invalidation lag.
6. Nếu cross-tenant/scope mismatch, xử lý như security incident; kiểm authorization trước cache HIT và không phục vụ entry sai scope.
7. Nếu source QPS tăng, kiểm unique-key rate, TTL burst, deep offsets, cache admission, duplicate loaders và global source budget.
8. Reproduce bằng deterministic fixtures/barriers, kiểm API response cuối và sửa regression test trước khi đóng sự cố.

Không kết luận chỉ từ Redis GET/SET hoặc cache hit ratio; cần kiểm response semantics, source/index state và quyền truy cập.

## 15. Thực hành tích hợp: API tìm kiếm Product Catalog

### 15.1. Yêu cầu nghiệp vụ

Thiết kế endpoint:

~~~http
GET /products/search?q=keyboard
    &category=accessories
    &brand=acme
    &sort=price,asc
    &page=0&size=20
    &locale=vi-VN&currency=VND
~~~

API phải trả đúng products caller được phép xem trong tenant đã xác thực; search query theo analyzer đã cấu hình; filters/sort theo semantics được document; sort price tăng dần với tie-breaker Product ID tăng dần; pagination ổn định trên một snapshot index; cache result page bằng Redis L2 và tùy chọn Caffeine L1; không cache lỗi search backend thành empty page.

### 15.2. Request typed model

~~~java
record SearchRequest(
    String query,
    List<CategoryId> categories,
    List<BrandId> brands,
    List<SortSpec> sort,
    Integer page,
    Integer size,
    String cursor,
    String locale,
    String currency
) {}

record SortSpec(
    ProductSortField field,
    Direction direction,
    NullOrder nullOrder
) {}
~~~

Đây là model minh họa. API parser validate enum values, duplicate filters, page bounds, locale/currency allowlist và query length. Category/brand lists là sets nếu semantics OR không phụ thuộc thứ tự; sort là ordered list.

### 15.3. Search context từ trusted server state

~~~text
authenticated principal
    -> authorize tenant membership
    -> resolve trusted tenant scope fingerprint
    -> resolve permission policy epoch
    -> resolve locale/currency policy
    -> read visible search index generation
    -> resolve analyzer/ranking version
~~~

Không để client tự khai báo `policyEpoch`, `indexGeneration` hoặc trusted tenant scope. Context phải được cấp từ service có thẩm quyền và cache key factory nhận context đã xác thực.

### 15.4. SearchKey canonical form

~~~json
{
  "keySchemaVersion": 3,
  "tenantScopeFingerprint": "opaque-tenant-scope",
  "authorizationEpoch": "policy-42",
  "locale": "vi-VN",
  "currency": "VND",
  "normalizedQuery": "keyboard",
  "filters": {
    "brand": ["acme"],
    "category": ["accessories"]
  },
  "sort": [
    {"field":"PRICE","direction":"ASC","nullOrder":"LAST"},
    {"field":"PRODUCT_ID","direction":"ASC","nullOrder":"NOT_NULL"}
  ],
  "page": 0,
  "size": 20,
  "cursorPosition": null,
  "snapshotId": "catalog-index-482",
  "analyzerVersion": "product-analyzer-v5",
  "projection": "product-card-v2"
}
~~~

Các values chỉ là fixtures. Filter map/set values canonicalized; sort order được giữ; tie-breaker đã append; page size, snapshot, locale/currency, scope và versions đều được xác định trước khi serialize.

### 15.5. Physical cache key

~~~text
search-page:v3:<sha256(canonical-search-key)>
~~~

Digest là ví dụ, không phải digest tính từ JSON ở trên. Cùng SearchKey canonical phải cho cùng digest trên A/B; thay tenant, filter, sort, page, snapshot hoặc analyzer version phải tạo digest khác. Không log canonical JSON/physical key vào public API.

### 15.6. Source query phải dùng đúng sort và pagination

Offset variant:

~~~sql
SELECT product_id, name, price_minor_units, currency
FROM product_search_view
WHERE tenant_scope = :trustedTenant
  AND category_id = ANY(:categories)
  AND brand_id = ANY(:brands)
  AND search_document @@ :validatedQuery
ORDER BY price_minor_units ASC, product_id ASC
LIMIT :size OFFSET :offset;
~~~

SQL chỉ minh họa một dialect. Trusted tenant scope được cấp sau authorization; validated query là typed/parameterized search expression. Không nối client strings vào SQL identifiers/expressions. Indexes, row-level security và query plan phải được thiết kế theo DB thực tế.

Keyset variant cho sort tuple phù hợp:

~~~sql
SELECT product_id, name, price_minor_units, currency
FROM product_search_view
WHERE tenant_scope = :trustedTenant
  AND category_id = ANY(:categories)
  AND brand_id = ANY(:brands)
  AND search_document @@ :validatedQuery
  AND (price_minor_units, product_id) > (:lastPrice, :lastId)
ORDER BY price_minor_units ASC, product_id ASC
LIMIT :size;
~~~

Nếu nulls, mixed ASC/DESC hoặc DB dialect không hỗ trợ row-value comparison, xây continuation predicate đúng theo từng sort term. Cursor phải ký và bind với query fingerprint/snapshot/tenant.

### 15.7. End-to-end read flow

~~~text
1. Authenticate + authorize.
2. Parse request into typed SearchRequest.
3. Canonicalize query/filter/sort/page/cursor.
4. Resolve trusted tenant/policy/index context.
5. Build immutable SearchKey.
6. Compute deterministic SHA-256 physical key.
7. Try Caffeine L1 if enabled.
8. On L1 MISS, try Redis L2.
9. On usable HIT, return cached page after required validation.
10. On MISS, execute parameterized source/search query.
11. Validate page revision/snapshot/scope.
12. Populate Redis/Caffeine with TTL and generation metadata.
13. Serialize response and record route/tier/source metrics.
~~~

Bước validation cần theo contract; không phải mọi public DTO đều cần query nguồn lại trên HIT. Nhưng permission, freshness hoặc snapshot checks không được bỏ nếu business yêu cầu.

### 15.8. Mutation và generation flow

~~~text
Writer updates Product42 price/category/name.
DB transaction updates row and inserts outbox event.
DB COMMIT.
Indexer consumes event idempotently.
Search document updated.
Search index refresh confirms new revision visible.
Generation store advances from idx-482 to idx-483.
New requests build keys under idx-483.
Old page keys expire/evict by retention policy.
~~~

Không advance generation ngay sau DB commit nếu index chưa visible. Nếu cần read-after-write mạnh hơn index refresh lag, dùng authoritative overlay/revision check hoặc query path riêng theo contract.

### 15.9. Cache TTL/admission policy minh họa

| Query class | Admission | TTL gợi ý để thử | Lưu ý |
| --- | --- | --- | --- |
| Public catalog first page, popular | Cache | 30–120 s | Index generation/freshness |
| Deep offset, low reuse | Bypass hoặc short TTL | 5–15 s | Query source có thể đắt |
| Personalized/private search | Scope-specific hoặc bypass | Theo policy | Authorization/tenant isolation |
| Empty authoritative result | Cache có điều kiện | Ngắn | Không cache backend error |
| Relevance ranking | Cache theo ranking/index version | Theo update cadence | Ranking version |
| Checkout-critical price | Không dùng stale search page để chốt | Không áp dụng | Authoritative price validation |

Các TTL chỉ là **giả thuyết thử nghiệm**, không là cấu hình mặc định an toàn. Chọn sau khi xác định update frequency, freshness SLO, source capacity và Redis memory.

### 15.10. Acceptance criteria

Một triển khai chỉ đạt khi:

- Requests tương đương tạo cùng canonical key/digest.
- Requests khác tenant/filter/sort/page/cursor/snapshot tạo key khác.
- Stable sort có tie-breaker; pagination không duplicate/skip trên snapshot.
- A/B processes tạo cùng key cho cùng semantics và tái sử dụng shared Redis.
- Authorization chạy trước cache HIT; không có cross-tenant data.
- Index generation chỉ advance sau visibility ACK theo contract.
- Update sort/filter field không để page membership/count stale quá bound.
- Errors/partial search không được cache như empty result.
- Cardinality, TTL, source QPS, Redis memory và JVM heap trong budget.
- API p95/p99/SLO được đo trên workload tương đương.

## 16. Bài thực hành, bài tập và tự đánh giá

### 16.1. Nhiệm vụ A — Xây canonicalizer

Tạo typed models cho SearchRequest, FilterTerm, SortTerm, PaginationSpec và SearchContext. Viết canonicalizer có quy tắc riêng cho:

1. Unicode/query normalization theo analyzer.
2. Set-valued vs ordered filters.
3. Decimal/date/range values.
4. Default sort và stable tie-breaker.
5. Locale/currency/timezone.
6. Page offset hoặc semantic cursor.
7. Tenant/policy/index/analyzer/projection versions.

Tạo golden vectors và property-based tests; không dùng raw request URL làm cache key.

### 16.2. Nhiệm vụ B — Chứng minh key equivalence/non-equivalence

Chuẩn bị tối thiểu 20 pairs:

- 10 pairs tương đương sau canonicalization.
- 10 pairs khác semantics phải khác key.

Có thể gồm whitespace/case (nếu analyzer cho phép), filter map order, set order, default explicit, sort term order, direction, null ordering, page size, cursor, tenant, locale, currency, authorization epoch và index generation.

Báo cáo pair, expected result, actual digest equality và lý do semantics.

### 16.3. Nhiệm vụ C — Tích hợp Spring Cache

1. Tạo facade kiểm authorization và tạo SearchKey.
2. Tạo cached loader là bean riêng dùng `@Cacheable`.
3. Tạo custom KeyGenerator trả digest.
4. Cấu hình Redis L2 TTL/serializer và optional Caffeine L1.
5. Kiểm Spring proxy thực sự chạy; không gọi self-invocation.
6. Kiểm source counter giảm khi cùng query được gọi lặp.
7. Kiểm errors không được cache thành empty result.

### 16.4. Nhiệm vụ D — Tính ổn định sort và pagination

Tạo fixture có ties, null values và update giữa các pages. Thử:

- Offset page 0/1/2 với unique tie-breaker.
- Deep offset và query plan.
- Keyset cursor cho composite sort.
- Cursor reuse sai filters/tenant/sort.
- Insert/delete/update sort fields giữa pages.
- Snapshot generation và retired cursor behavior.

Đo source latency theo offset bucket và page size.

### 16.5. Nhiệm vụ E — Invalidation sau update

1. Warm page results cho category audio và sort price.
2. Update một product chuyển từ audio sang video và đổi price.
3. Commit DB + outbox event.
4. Indexer cập nhật document và xác nhận refresh.
5. Advance generation.
6. Read từ JVM khác, kiểm page membership/order/total.
7. Kill worker trước ACK rồi replay event; xử lý phải idempotent.
8. Không advance generation trước index visibility.

### 16.6. Nhiệm vụ F — Cardinality và stampede

Dùng workload gồm hot queries, long-tail, nhiều cursor positions và nhiều tenants. Đo unique keys/s, entry bytes, eviction, source max in-flight và p99. Thử admission/bypass, TTL jitter và per-key coalescing. Kiểm global source bulkhead khi nhiều SearchKeys khác nhau cùng MISS.

### 16.7. Nhiệm vụ G — Security và privacy

- Warm cache query ở tenant A rồi đọc cùng query ở tenant B.
- Revoke permission sau khi page đã warm.
- Thử cursor tampering/expired/wrong snapshot.
- Kiểm raw query, token, tenant IDs và physical keys không lộ trong logs/metric labels.
- Kiểm HTTP CDN/browser cache policy nếu endpoint có public/private variants.

### 16.8. Nhiệm vụ H — Đo hiệu quả

So ba phương án trên cùng offered load và data distribution:

~~~text
P0: no result cache.
P1: Redis L2 only.
P2: Caffeine L1 + Redis L2.
~~~

Điền số thực:

| Metric | P0 | P1 | P2 |
| --- | --- | --- | --- |
| API p50/p95/p99/p99.9 | Đo | Đo | Đo |
| Usable L1/L2 HIT | Không áp dụng | L2 | L1 + L2 |
| Source queries/s | Đo | Đo | Đo |
| Search query p99 | Đo | Đo | Đo |
| Key build duration p99 | Đo | Đo | Đo |
| Redis bytes/RTT/evictions | Không áp dụng | Đo | Đo |
| Caffeine heap/GC | Không áp dụng | Không áp dụng | Đo |
| Invalidation lag/stale violations | Đo | Đo | Đo |
| Unique keys/entry size | Không áp dụng | Đo | Đo |
| Estimated total cost | Đo/ước lượng | Đo/ước lượng | Đo/ước lượng |

Không điền số giả. Giữ query mix, source data, concurrency, number of JVMs và freshness contract giống nhau khi so sánh.

### 16.9. Câu hỏi tự đánh giá

- Vì sao raw URL không phải canonical cache key?
- Khi nào hai filter lists có thể được sort trước khi hash?
- Vì sao sort terms luôn phải giữ thứ tự?
- Vì sao `price ASC` cần unique tie-breaker để phân trang?
- Key của page phải chứa page size không?
- Cursor token khác semantic cursor position như thế nào?
- Khi nào locale/timezone/currency phải là key dimensions?
- Tại sao tenant hint từ client không phải trusted scope?
- Authorization có thể đặt duy nhất trong `@Cacheable` method body không?
- Vì sao map insertion order có thể làm A/B tạo digest khác?
- SHA-256 làm giảm key cardinality không?
- Khi nào cần HMAC thay hash thường?
- Vì sao key schema/analyzer/ranking version cần được version hóa?
- Offset pagination deep page có thể chậm dù page cache hit rate cao thế nào?
- Keyset pagination cần những sort fields nào trong cursor?
- Vì sao inserts/deletes giữa pages gây duplicate/skip?
- Snapshot ID có vai trò gì trong page key?
- Vì sao index generation không được advance trước khi search index refresh?
- Một product đổi price có thể ảnh hưởng những cached pages nào?
- Transactional outbox giải quyết điều gì và không giải quyết điều gì?
- Khi nào cache empty search results an toàn?
- Vì sao timeout/partial shard failure không được cache như empty result?
- Per-key single-flight có đủ giới hạn source load cho nhiều queries khác nhau không?
- Vì sao TTL jitter không được vượt freshness bound?
- Làm thế nào đo cardinality mà không dùng raw key làm metric label?
- Vì sao cache HIT có thể vẫn tốn nhiều Redis RTT?
- Test nào chứng minh canonical key deterministic giữa hai JVM?
- Test nào chứng minh tenant isolation trên warmed HIT?
- Những metric nào cần để so P0/P1/P2?
- Điều kiện nào đủ để kết luận cache key design đạt mục tiêu?

**Kết luận:** Thiết kế khóa cho **tìm kiếm, sắp xếp và phân trang** bắt đầu từ việc xác định chính xác semantics của một kết quả: trusted tenant/authorization scope, query và filters đã canonicalize, sort tuple ổn định, page/cursor, locale/currency, snapshot/index generation và schema/analyzer version. Các requests tương đương phải tạo cùng key; bất kỳ dimension nào làm thay đổi tập kết quả, thứ tự, trang hoặc quyền truy cập phải làm key khác. Cùng lúc, key cần deterministic giữa JVMs, có encoding không mơ hồ, bounded cardinality và versioning rõ. Khi tích hợp Caffeine, Redis và Spring Cache, authorization phải chạy trước HIT, sort phải có tie-breaker, cursor phải bind với query/snapshot, và invalidation phải theo index visibility/generation chứ không chỉ xóa entity key. **Đo source queries, key build cost, p95/p99, memory, invalidation lag và correctness** mới cho biết thiết kế có giảm tải và độ trễ mà vẫn giữ tính đúng đắn, độ mới và dung lượng hay không.
