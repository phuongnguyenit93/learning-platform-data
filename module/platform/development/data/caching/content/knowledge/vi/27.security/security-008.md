# Ngăn đầu vào tạo số lượng khóa không kiểm soát

> **Module:** DATA_CACHING · **Chương:** Bảo mật
>
> Cache được tạo để giảm độ trễ và tải nguồn, nhưng chính nó có thể trở thành mục tiêu của một cuộc tấn công tài nguyên: đối tượng gửi hàng nghìn biến thể URL, từ khóa, bộ lọc, ID, header hoặc tenant không hợp lệ để ứng dụng liên tục sinh **khóa mới, ít khi được đọc lại**. Redis tăng bộ nhớ, Caffeine churn/GC, hit rate sụt giảm và database bị dồn tải vì mọi request đều miss. Đó là **cache key cardinality explosion / cache pollution**, một vấn đề vừa hiệu năng vừa bảo mật. Muốn phòng ngừa, phải kiểm soát **không gian đầu vào được phép biến thành khóa**, **những request được nhận vào cache**, **dung lượng theo phạm vi** và **số lượt chạm nguồn**; TTL hoặc hash key đơn thuần không đủ.

Trong DATA_CACHING, mục tiêu không phải cấm mọi query có thể khác nhau, mà là phục vụ người dùng hợp lệ, bảo vệ dữ liệu giữa các tenant/principal, giảm chi phí trên Caffeine/Redis/Spring Cache/HTTP cache, đồng thời giữ tính đúng đắn và độ mới của kết quả. Các con số trong bài là ví dụ thiết kế, cần đo theo workload và ngân sách thực.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **cache key dài**, **số khóa độc nhất lớn**, **tốc độ tạo khóa mới** và **tỷ lệ tái sử dụng thấp**; hiểu vì sao mỗi vấn đề cần một cơ chế kiểm soát khác nhau.
2. Nhận diện đường tấn công qua search text, filter, sort, pagination, user-controlled ID, locale, header, query-string và cache name động.
3. Ước lượng key cardinality theo tích các chiều biến thể, kích thước value và tốc độ sinh key; không nhầm TTL với chặn tấn công.
4. Kiểm tra/chuẩn hóa input theo **ngữ nghĩa truy vấn thực** trước khi tạo key, giới hạn độ dài, số giá trị, số chiều và phạm vi được phép.
5. Thiết kế **canonical cache key** cố định cấu trúc, tách tenant/permission, kiểm soát schema version và không đưa secrets/PII thô vào key.
6. Áp dụng **cache admission policy**: không phải request hợp lệ nào cũng đáng lưu; đặc biệt tránh lưu các query ngẫu nhiên/chỉ dùng một lần.
7. Kết hợp Caffeine `maximumSize`/`maximumWeight`/eviction, Redis TTL/`maxmemory`/eviction, quota per tenant và giới hạn cache writes; biết giới hạn từng công cụ.
8. Dùng Spring Cache và đường truy vấn có **validation/auth trước cache hit**, không lạm dụng `@Cacheable` cho input tùy ý.
9. Phân biệt bảo vệ **dung lượng cache** với bảo vệ **DB/source QPS** khi đối tượng chủ động gửi những key luôn miss.
10. Thiết kế kiểm thử cạnh tranh, kiểm thử phân lập tenant, cảnh báo cardinality/eviction và runbook khi cache bị lấp đầy.

**Câu hỏi trung tâm:** Nếu một client gửi một triệu request đều hợp lệ về cú pháp nhưng mỗi request sinh một khóa khác nhau, điều gì ngăn client đó chiếm hết cache, đẩy mất hot keys của người khác và khiến mỗi request phải đọc nguồn?

## 2. Cách đầu vào trở thành một cuộc tấn công tài nguyên

### 2.1. Một cache key nhỏ vẫn có thể gây DoS

Giả sử controller:

~~~java
@Cacheable(
    cacheNames = "productSearch",
    key = "#keyword + ':' + #page + ':' + #size"
)
public SearchResult search(String keyword, int page, int size) {
    return repository.search(keyword, page, size);
}
~~~

Nếu client gửi `keyword=abc000001`, `keyword=abc000002`, ... mỗi lượt sẽ có một key mới. Không cần chuỗi rất dài: **một triệu khóa ngắn** vẫn tiêu thụ lớn bộ nhớ, metadata Redis, heap Caffeine và năng lực nguồn. Ngoài ra key này còn **thiếu tenant, locale, sort, permission scope** nếu những trường đó ảnh hưởng dữ liệu, dẫn đến lỗi đúng đắn/bảo mật khác.

### 2.2. Tấn công có thể dùng input hoàn toàn hợp lệ

~~~text
GET /api/search?q=desk-a1b2c3&page=0
GET /api/search?q=desk-a1b2c4&page=0
GET /api/search?q=desk-a1b2c5&page=0
...
~~~

Mỗi request có thể qua validation thông thường (ít ký tự, không SQL injection), nhưng kết quả hiếm khi được dùng lại. Cache trở thành nơi giữ “rác hợp lệ”; hit rate giảm và workload thường xuyên phải truy vấn DB. **Chống injection** và **chống cache key explosion** là hai mục tiêu khác nhau.

### 2.3. Sơ đồ chuỗi khuếch đại

~~~mermaid
flowchart TD
    U["Client gửi input nhiều biến thể"] --> V["API parse + validation"]
    V --> K["Tạo key mới cho từng biến thể"]
    K --> C["Caffeine/Redis MISS"]
    C --> D["DB/search index load"]
    D --> P["PUT value + metadata vào cache"]
    P --> M["Bộ nhớ và key count tăng"]
    M --> E["Eviction các hot keys hợp lệ"]
    E --> C
    C --> L["Latency/pool saturation/timeout"]
    L --> R["Retry amplification"]
    R --> U
~~~

Tuyến rủi ro chính: **key-space amplification → cache pollution → eviction churn → source overload**. Một quota bộ nhớ có thể khiến hệ thống không OOM, nhưng khi key ngẫu nhiên liên tục đẩy hot entries ra ngoài, hit ratio vẫn giảm và database vẫn có thể sập.

## 3. Phân biệt bốn chỉ số quan trọng

| Chỉ số | Ý nghĩa | Ví dụ tấn công | Biện pháp chính |
| --- | --- | --- | --- |
| **Key length** | Số byte của một key | Input 1 MB bị ghép nguyên vào Redis key | Giới hạn input, canonical fingerprint, reject payload quá dài |
| **Distinct key cardinality** | Số khóa khác nhau đang/đã xuất hiện | 500.000 tìm kiếm khác nhau | Cache admission, quota theo scope, capacity bound |
| **New-key rate** | Số key chưa từng thấy trong cửa sổ thời gian | 10.000 khóa mới/giây | Rate limit/abuse detection, write admission, source bulkhead |
| **Reuse frequency** | Bao nhiêu lượt đọc lại mỗi key | Mỗi key chỉ dùng một lần | Không cache one-off queries; ưu tiên hot keys |

Một key hash SHA-256 có chiều dài cố định **chỉ giải quyết độ dài/định dạng**, không biến một triệu input khác nhau thành một key. Một Redis `EX 60` chỉ đặt tuổi tồn tại của từng key; **không ngăn 60 giây tiếp theo có hàng trăm nghìn key mới**.

### 3.1. Phép tính dung lượng thô

Giả sử một endpoint nhận 4.000 request/s, trong đó 60% là các key chưa từng xuất hiện và được đưa vào cache với TTL 120 giây:

~~~text
New keys/s                   = 4.000 × 60% = 2.400
Số keys sống xấp xỉ         = 2.400 × 120 = 288.000
Ước tính mỗi entry          = 1,5 KiB (key + value + overhead, giả định)
Dung lượng lý tưởng         ≈ 432.000 KiB ≈ 422 MiB
~~~

Đây **không phải** phép đo Redis/Caffeine thực: overhead phụ thuộc allocator, encoding, object graph, replication, fragmentation, key/value size, serialization và eviction. Nếu traffic tiếp tục tăng, nhiều key cùng hết hạn rồi được thay bởi key mới, churn/CPU có thể cao ngay cả khi memory nhìn như ổn định.

### 3.2. Tích số chiều cấu hình có thể tạo tổ hợp khổng lồ

~~~text
100 categories
× 4 cách sort
× 50 page indexes
× 20 page sizes
× 8 locales
= 3.200.000 tổ hợp key có thể có
~~~

Không có nghĩa tất cả 3,2 triệu tổ hợp thực sự được truy cập, nhưng nó cho thấy **nguy cơ** khi cache key ghép mọi tham số mà không có admission/budget. Nếu thêm keyword tự do, token phiên hoặc timestamp dạng query param, không gian có thể gần như vô hạn.

## 4. Liệt kê tất cả điểm đầu vào ảnh hưởng key

| Nguồn đầu vào | Ví dụ | Vì sao có nguy cơ |
| --- | --- | --- |
| Search keyword tự do | `q=abc123...` | Gần như mỗi request tạo keyword độc nhất |
| Filter ranges | `minPrice=10001&maxPrice=20993` | Hai số nguyên có vô số tổ hợp |
| Sort và order | `sort=price,-rating,...` | Sort chain tùy ý tăng số permutations |
| Offset/page/cursor | `page=1000000`, cursor UUID ngẫu nhiên | Truy vấn sâu, kết quả một lần, chi phí nguồn lớn |
| Page size | `size=1...10000` | Mỗi size sinh một biến thể và value size khác |
| Locale/currency | `lang=vi-VN-xxxx` | Header tự do, variant explosion nếu không allowlist |
| Request headers | `User-Agent`, `X-Request-ID`, `Accept-Language` | Header có độ độc nhất cao nếu dùng trực tiếp làm key |
| Path parameter | `/products/random-uuid` | Miss/negative cache penetration cho IDs không tồn tại |
| Tenant/user scope | Arbitrary `tenantId`/`userId` từ client | Không chỉ tăng keys mà còn nguy cơ dữ liệu chéo tenant |
| HTTP cache/CDN | Query-string tracking params, `Vary: *`/Cookie | CDN variants phân mảnh, giảm hit và tăng chi phí edge |
| App cache regions | Cache name tạo động theo user/filter | Nhiều cache instances/regions, khó áp quota tổng |

**Yêu cầu bảo mật:** Tenant/identity phải xác định từ authenticated context đã được kiểm tra, không tin user-supplied `tenantId` làm quyền đọc. Đồng thời, một key có scope đúng vẫn có thể bị lạm dụng để tạo nhiều biến thể; **cô lập tenant** và **hạn chế cardinality** là hai lớp bảo vệ khác nhau.

## 5. Giảm không gian đầu vào trước khi nghĩ tới cache

### 5.1. Kiểm tra theo hợp đồng endpoint

Mỗi tham số cần một giới hạn có ý nghĩa từ nghiệp vụ, không chỉ một regex chung:

| Tham số | Nguyên tắc đề xuất | Ví dụ minh họa |
| --- | --- | --- |
| `category` | Chọn từ enum/danh mục có quyền truy cập | `DESK`, `CHAIR`, `LAMP` |
| `sort` | Allowlist các thứ tự có index/query plan phù hợp | `POPULAR`, `PRICE_ASC`, `PRICE_DESC` |
| `size` | Hạn chế tối đa value size và query cost | 10, 20, 50; không phải 10.000 |
| `page` | Max page hoặc cursor chính thức, giới hạn deep pagination | 0–20 cho dữ liệu duyệt công khai |
| `locale` | Parse theo chuẩn rồi map vào tập locale hỗ trợ | `vi` hoặc `en` |
| `keyword` | Giới hạn UTF-8 bytes và code points; xác định khi nào bypass cache | Tối đa 64 code points, 256 bytes; arbitrary keyword không cache |
| `filter count` | Giới hạn số điều kiện, số lựa chọn và độ sâu logic | Không nhận biểu thức filter tùy ý lồng hàng chục cấp |
| `tenant` | Lấy từ identity đã xác thực, kiểm tra quyền | Không dùng query param làm nguồn quyền |

Những giá trị cụ thể ở bảng chỉ là **ví dụ**, không phải chuẩn chung cho mọi ứng dụng. Một API tra cứu luật dài có thể cần keyword dài hơn; một API tìm kiếm log có thể cần offset/cursor khác. Quan trọng là có **hợp đồng chi phí** và policy không lưu mọi biến thể ngẫu nhiên.

### 5.2. Reject trước cache lookup và trước truy vấn nguồn

Một request `page=-1`, `size=500000` hoặc `sort=random-expression` nên bị từ chối từ boundary với lỗi validation phù hợp **trước khi** tạo cache key, allocate kết quả hoặc gọi database. Tương tự, phải giới hạn kích thước request line/query string tổng thể tại gateway/framework và số query parameters, không đợi tới SpEL hoặc Redis mới phát hiện.

Lưu ý: từ chối input không hợp lệ chỉ ngăn **một lớp** tấn công. Input dài 8 ký tự nhưng ngẫu nhiên vẫn có thể tạo hàng triệu key hợp lệ. Vì vậy validation phải đi cùng **admission policy**.

### 5.3. Chuẩn hóa dựa trên ngữ nghĩa truy vấn

Nếu repository định nghĩa tìm kiếm không phân biệt hoa/thường và trim khoảng trắng đầu-cuối, `Desk`, ` desk ` và `DESK` có thể được normalize về một canonical search term. Nếu query phân biệt hoa/thường, **không** được tự lowercase vì sẽ ghép các truy vấn khác nghĩa. Tương tự:

- Unicode NFC/NFKC: chỉ chọn normalization phù hợp với cách database/search engine so khớp; không tự đồng nhất ký tự có nghĩa khác.
- Sort default: nếu không truyền sort đúng bằng `POPULAR`, có thể dùng cùng canonical value; không làm mất sort direction.
- Filter list không có thứ tự: có thể sort + deduplicate sau validation; nếu thứ tự thực sự ảnh hưởng kết quả, phải giữ.
- Giá và thời gian: chuẩn hóa cùng đơn vị/currency/timezone với source query, không bỏ precision có tác dụng nghiệp vụ.
- URL: tránh parse khác nhau giữa gateway, app, CDN, nhất là encoded slash, duplicate params và query-key normalization.

**Phải bảo toàn tính đúng đắn:** Hai request chỉ được dùng chung cache key nếu kết quả mà chúng được phép nhìn **thực sự giống nhau theo contract**, bao gồm tenant, quyền, projection, locale và snapshot/version.

## 6. Thiết kế chiến lược: request hợp lệ chưa chắc đáng cache

Một request có thể hợp lệ, phục vụ bằng source trong ngân sách, nhưng vẫn **không được admit vào shared cache**. Quyết định “đọc từ nguồn” và “lưu lại vào cache” nên tách rời.

| Request | Được xử lý? | Có nên cache? | Lý do |
| --- | --- | --- | --- |
| Browse category phổ biến, page 0, sort mặc định | Có | Thường có | Nhiều lượt dùng lại cùng result |
| Browse category page 1–2, size chuẩn | Có | Có thể | Tái sử dụng đáng kể nếu quan sát được |
| Search từ khóa tùy ý rất hiếm | Có, sau admission nguồn | Thường không | Key one-off; cache pollution |
| Search theo curated hot keywords | Có | Có thể | Từ khóa trong allowlist hoặc đã chứng minh đủ reuse |
| Pagination rất sâu, đắt | Có thể từ chối hoặc xử lý riêng | Thường không | Giảm rủi ro DB/cursor amplification |
| Bất kỳ request chứa random tracking header | Bỏ qua header không ảnh hưởng content | Không tạo variant từ header đó | Không làm phát sinh key vô nghĩa |
| Request có input không hợp lệ | Từ chối | Không | Không tạo key/DB work |
| Truy vấn quyền/tài khoản nhạy | Chỉ sau auth | Theo chính sách bảo mật riêng hoặc không cache | Không dùng shared cache cross-principal |

### 6.1. Ba tầng bảo vệ khác nhau

~~~mermaid
flowchart TD
    U["Untrusted HTTP input"] --> V{"Parse/validate/normalize"}
    V -->|"Invalid"| X["400/422 hoặc lỗi phù hợp, không tạo key"]
    V -->|"Valid"| A["AuthN/AuthZ + tenant scope"]
    A --> Q{"Cache eligible?"}
    Q -->|"Curated / reused query"| C["Bounded Caffeine/Redis lookup"]
    Q -->|"Ad hoc / one-off query"| S["Source admission, không cache put"]
    C -->|"Hit đúng scope/version"| H["Trả value"]
    C -->|"Miss"| S
    S --> B{"Source budget còn?"}
    B -->|"Không"| R["429/503/degrade đúng contract"]
    B -->|"Có"| DB["DB/search index có deadline"]
    DB --> P{"Eligible + fill budget + value bounded?"}
    P -->|"Có"| PUT["Admit cache có TTL/capacity"]
    P -->|"Không"| Y["Trả result, bỏ cache fill"]
~~~

**Không được bỏ nguồn admission** cho các query bypass cache. Nếu chỉ quyết định “không cache keyword ngẫu nhiên” nhưng vẫn thực hiện một truy vấn DB đắt cho mọi keyword, đối tượng vẫn có thể tấn công nguồn. Dữ liệu không phù hợp để cache phải có rate/bulkhead/query-cost limit riêng.

### 6.2. Admission theo tần suất: cần giới hạn cả bộ đếm

Một cách là chỉ cache query sau khi fingerprint xuất hiện ít nhất hai lần trong một cửa sổ. Nhưng nếu lưu một counter chính xác cho **mọi** fingerprint mới, chính counter map trở thành cache cardinality DoS thứ hai. Có thể dùng một sketch/counter có memory bound, doorkeeper sampling hoặc window với eviction và quota. Tất cả có false positives/negatives; đo hiệu quả thay vì cho rằng một thuật toán bảo đảm loại được mọi one-off key.

### 6.3. Danh sách query được phép thường đơn giản hơn thuật toán phức tạp

Với catalogue, có thể chỉ cache các query được UI thiết kế sẵn: category + sort hợp lệ, size cố định, page đầu. Search từ khóa nhập tự do đi source/search service có ngân sách, hoặc cache chỉ các truy vấn đã được xác nhận hot theo thống kê an toàn. Một chính sách **static allowlist** thường dễ kiểm toán hơn một admission engine quá thông minh khi mới triển khai.

## 7. Java: parse, chuẩn hóa và xác định cache eligibility

Ví dụ Java 17 minh họa một endpoint danh mục công khai. Các giá trị từ authentication context phải được cung cấp từ server; không lấy `tenantId` của khách hàng làm bằng chứng quyền.

~~~java
// CatalogSort.java
package com.example.caching;

public enum CatalogSort {
    POPULAR,
    PRICE_ASC,
    PRICE_DESC;

    public static CatalogSort parse(String raw) {
        if (raw == null || raw.isBlank()) {
            return POPULAR;
        }
        try {
            return valueOf(raw.strip().toUpperCase(
                    java.util.Locale.ROOT));
        } catch (IllegalArgumentException invalid) {
            throw new IllegalArgumentException("Unsupported sort");
        }
    }
}
~~~

~~~java
// VerifiedCatalogQuery.java
package com.example.caching;

public record VerifiedCatalogQuery(
        long tenantId,
        String category,
        String keyword,
        CatalogSort sort,
        int page,
        int size,
        String locale,
        long datasetEpoch,
        boolean cacheEligible
) {}
~~~

~~~java
// CatalogQueryValidator.java
package com.example.caching;

import java.nio.charset.StandardCharsets;
import java.text.Normalizer;
import java.util.Locale;
import java.util.Set;

public final class CatalogQueryValidator {
    private static final Set<String> CATEGORIES =
            Set.of("DESK", "CHAIR", "LAMP");

    public VerifiedCatalogQuery verify(
            long authenticatedTenantId,
            String categoryRaw,
            String keywordRaw,
            String sortRaw,
            int page, int size,
            String localeRaw,
            long datasetEpoch) {

        if (authenticatedTenantId <= 0 || datasetEpoch < 0) {
            throw new IllegalArgumentException("Invalid scope");
        }
        if (page < 0 || page > 20) {
            throw new IllegalArgumentException("Page exceeds policy");
        }
        if (size != 10 && size != 20 && size != 50) {
            throw new IllegalArgumentException("Unsupported page size");
        }

        String category = categoryRaw == null
                ? "DESK"
                : categoryRaw.strip().toUpperCase(Locale.ROOT);
        if (!CATEGORIES.contains(category)) {
            throw new IllegalArgumentException("Unsupported category");
        }

        String locale = localeRaw == null
                ? "vi"
                : localeRaw.strip().toLowerCase(Locale.ROOT);
        if (!locale.equals("vi") && !locale.equals("en")) {
            throw new IllegalArgumentException("Unsupported locale");
        }

        String keyword = keywordRaw == null
                ? ""
                : Normalizer.normalize(
                        keywordRaw.strip(), Normalizer.Form.NFC);
        if (keyword.codePointCount(0, keyword.length()) > 64
                || keyword.getBytes(StandardCharsets.UTF_8).length > 256
                || keyword.codePoints()
                          .anyMatch(Character::isISOControl)) {
            throw new IllegalArgumentException("Invalid keyword");
        }

        CatalogSort sort = CatalogSort.parse(sortRaw);
        // Curated browse queries có nhu cầu reuse.
        // Free-text search hợp lệ vẫn đi nguồn, không cache.
        boolean cacheEligible = keyword.isEmpty()
                && page <= 3;

        return new VerifiedCatalogQuery(
                authenticatedTenantId,
                category,
                keyword,
                sort,
                page,
                size,
                locale,
                datasetEpoch,
                cacheEligible);
    }
}
~~~

**Các điều kiện phải xác minh trước production:** Source query phải dùng đúng `category`/`sort`/`locale` đã chuẩn hóa; các keyword có ký tự phân tách hoặc khoảng trắng nội bộ được xử lý theo search semantics; servlet/gateway giới hạn cả HTTP request size và số params; kiểm tra quyền tenant **trước** khi dùng verified query. Ví dụ kiểm tra byte length và control characters nhưng không tự chặn mọi Unicode confusion hay spam từ keyword ngẫu nhiên. `page<=3` là quyết định admission minh họa, không thay thế source rate limit.

## 8. Tạo key ổn định, giới hạn độ dài nhưng không làm mất phạm vi bảo mật

### 8.1. Không ghép chuỗi input tùy tiện

~~~text
Sai:
  "search:" + userQuery + ":" + sort + ":" + page

Vấn đề:
  - Key phình theo input.
  - Dấu ':' trong input có thể tạo ambiguity.
  - Thiếu tenant/locale/permission scope/dataset revision.
  - Tham số chưa chuẩn hóa tạo duplicate logical keys.
  - Có thể để lộ keyword, email, token trong Redis/logs.
~~~

Một key tốt phản ánh **selected result** theo domain: version schema/serializer, tenant/visibility, query normalized, sort, pagination, locale, dataset epoch và các chiều thực sự ảnh hưởng output. Một query user-specific cần quyết định có được shared cache hay không **trước** khi sinh key; hashing tên user không biến một cached result riêng tư thành public.

### 8.2. Canonical encoding có length-prefix rồi fingerprint

~~~java
// CatalogKeyFactory.java (Java 17)
package com.example.caching;

import java.io.ByteArrayOutputStream;
import java.io.DataOutputStream;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;

public final class CatalogKeyFactory {
    private CatalogKeyFactory() {}

    public static String key(VerifiedCatalogQuery q) {
        if (q == null) {
            throw new IllegalArgumentException("Missing verified query");
        }
        try {
            ByteArrayOutputStream buffer = new ByteArrayOutputStream();
            DataOutputStream data = new DataOutputStream(buffer);

            writeField(data, "catalog-search-schema-v4");
            data.writeLong(q.tenantId());
            writeField(data, q.category());
            writeField(data, q.keyword());
            writeField(data, q.sort().name());
            data.writeInt(q.page());
            data.writeInt(q.size());
            writeField(data, q.locale());
            data.writeLong(q.datasetEpoch());
            data.flush();

            byte[] digest = MessageDigest.getInstance("SHA-256")
                    .digest(buffer.toByteArray());
            return "catalog-search:v4:" + HexFormat.of().formatHex(digest);
        } catch (IOException | NoSuchAlgorithmException error) {
            throw new IllegalStateException("Cannot create cache key", error);
        }
    }

    private static void writeField(
            DataOutputStream data, String value) throws IOException {
        if (value == null) {
            throw new IllegalArgumentException("Null key dimension");
        }
        byte[] bytes = value.getBytes(StandardCharsets.UTF_8);
        data.writeInt(bytes.length);
        data.write(bytes);
    }
}
~~~

`length-prefix` tránh nhập nhằng khi giá trị chứa ký tự phân tách; dữ liệu số được encode rõ kiểu và thứ tự. SHA-256 tạo fingerprint có chiều dài cố định, giảm khả năng trùng hash vô tình tới mức rất nhỏ trong thiết kế thông thường, **nhưng không ngăn hàng triệu fingerprint khác nhau**. Không dùng SHA-256 để khẳng định key đã ẩn danh tuyệt đối: đầu vào có entropy thấp có thể bị thử đoán ngoại tuyến; hạn chế xuất thông tin ra log/metrics và cân nhắc HMAC cho mục tiêu riêng về che giấu giá trị khi có key secret được quản lý đúng.

### 8.3. Key phải đồng bộ với mọi tầng cache

Nếu Caffeine key chỉ gồm `category+page` còn Redis key gồm `tenant+category+page`, L1 có thể phục vụ response của tenant khác dù Redis đã tách đúng. Nếu HTTP/CDN cache `/search?q=x` không phân biệt locale/visibility đúng, lỗi cũng lặp lại ở tầng ngoài. Tạo một **cache-key contract** có test chung cho L1/L2 và định nghĩa riêng cho HTTP cache khi cần.

### 8.4. Key hashing không thay thế kiểm tra quyền

~~~text
Authorization:
  verify authenticated principal can read tenant 42.

Canonical query:
  tenant=42, category=DESK, page=0, locale=vi.

Cache lookup:
  use fingerprint of approved scope.
~~~

Đừng lấy tenant từ query string rồi dùng key hash “đã mã hóa” như bằng chứng được truy cập. Người dùng vẫn có thể đoán tenant khác; auth phải được thực thi **trước cache hit**, với request-scope phù hợp. Nếu query chứa hàng cá nhân được lọc theo vai trò, tránh shared cache hoặc đưa đúng permission/visibility scope có version vào key và vẫn kiểm tra quyền tại điểm sử dụng.

### 8.5. Một cache name cố định, không tạo vùng theo input

Không tạo:

~~~java
// Mẫu KHÔNG NÊN dùng với input không đáng tin.
Cache cache = cacheManager.getCache("search-" + rawKeyword);
~~~

Một số cache manager có chế độ tạo region động; input đa dạng có thể tạo vô số vùng cache, mỗi vùng có metadata/structures riêng và khó áp tổng quota. Dùng những **cache names cố định đã cấu hình** như `catalogSearchV4`, sau đó áp key có namespace/tenant, capacity và admission trong vùng đó. Nếu thực sự cần cache region theo tenant, phải có vòng đời, allowlist tenant và hạn mức số regions rõ ràng.

## 9. Giới hạn per tenant: cô lập chi phí cũng là yêu cầu bảo mật

Một global `maximumSize=100000` bảo vệ tổng heap nhưng không ngăn tenant A điền 95.000 one-off keys làm đẩy hot keys của tenant B ra ngoài. Quota cần xem xét **cả dung lượng cache và chi phí nguồn**:

| Budget | Theo tenant/nhóm workload | Hậu quả khi vượt |
| --- | --- | --- |
| Request rate | Số search/lookup được phục vụ mỗi giây | Reject/throttle theo policy |
| Unique-key admission | Số fingerprint mới được xét trong cửa sổ | Không cache query mới, vẫn có source admission |
| Cache entries/weight | Số lượng hoặc bytes của entries được giữ | Skip puts/evict trong partition được phép |
| Source QPS/concurrency | Số DB/search calls thực tế | Bounded queue/reject/degrade |
| Refresh/warmup | Số background jobs đang chạy | Hoãn hoặc bỏ refresh ít quan trọng |

### 9.1. Một bảng quota minh họa

~~~text
Tenant class: standard
  HTTP search requests: <= 20/s (burst có giới hạn)
  New cacheable fingerprints: <= 5/s
  Approximate cache bytes retained: 8 MiB
  Fallback DB queries: <= 3/s khi Redis lỗi

Tenant class: enterprise
  Budgets khác theo hợp đồng và capacity chung.
~~~

Đây không phải giá trị khuyến nghị cố định. Quota per tenant có thể cần kết hợp quotas **toàn cụm** vì 20 pod đều cho 5 keys/s sẽ thành tối đa 100 keys/s nếu không điều phối. Hãy tính theo HPA max replicas, batch retries và khả năng DB thật.

### 9.2. Đừng dùng map vô hạn để đếm unique keys

~~~java
// Không an toàn nếu fingerprints đến từ input không giới hạn.
Map<String, Integer> seenCount = new ConcurrentHashMap<>();
seenCount.merge(userFingerprint, 1, Integer::sum);
~~~

Map này tự trở thành mục tiêu của DoS bộ nhớ. Chỉ dùng bounded sketches/windows, TTL+max-size counters có eviction, hoặc một cơ chế rate limiter/admission chặt với memory budget. Nếu mất một số thông tin do eviction, cần biết chính sách false-positive/false-negative và không tự khẳng định quota được đảm bảo tuyệt đối.

### 9.3. Shared Redis không tự thực thi quota per tenant

Một key prefix `tenant42:` giúp tổ chức dữ liệu và debug, **không** là quota isolation của Redis. `maxmemory` và eviction của một Redis instance áp ở cấp instance/policy, không tự đảm bảo tenant B giữ được 8 MiB. Muốn quota thực, triển khai admission/counter atomic hoặc partition/instance phù hợp, quan sát lỗi và xử lý khi quota service unavailable. Tránh mỗi request gọi `SCAN tenant:*` để đếm keys: SCAN toàn keyspace tạo tải lớn và việc đếm không phải snapshot nguyên tử.

### 9.4. Per-user key thường làm giảm hit của shared cache

Nếu kết quả catalog công khai giống nhau cho mọi người, đưa `userId` vào key khiến mỗi user có một bản, tăng cardinality và giảm reuse. Ngược lại, nếu output phụ thuộc user/permission, **bỏ user scope để tăng hit** là lỗi rò dữ liệu. Chọn granularity theo **điều kiện thực sự ảnh hưởng biểu diễn**, không theo duy nhất mục tiêu hit ratio.

## 10. Caffeine: bounded heap là phòng tuyến cần nhưng chưa đủ

### 10.1. Giới hạn theo size và TTL

~~~java
// LocalCacheConfig.java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;

public final class LocalCacheConfig {
    public Cache<String, String> newLocalSearchCache() {
        return Caffeine.newBuilder()
                .maximumSize(20_000)
                .expireAfterWrite(Duration.ofSeconds(45))
                .recordStats()
                .build();
    }
}
~~~

`maximumSize` giới hạn số entries (theo policy/maintenance của thư viện) để không giữ vô hạn, còn `expireAfterWrite` đặt tuổi sống từ lần ghi. Không đồng nhất 20.000 entries với một ngưỡng RAM cố định: value có thể là một chuỗi JSON 2 KB hoặc 2 MB, và heap overhead khác nhau. Một đối tượng liên tục gửi key mới có thể làm cache **đảo entries liên tục** và đẩy hot keys ra dù maximumSize đang được tôn trọng.

### 10.2. Dùng maximumWeight cho value thay đổi kích thước

~~~java
// WeightedLocalSearchCache.java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;

public final class WeightedLocalSearchCache {
    public Cache<String, String> newCache() {
        return Caffeine.newBuilder()
                .maximumWeight(64L * 1024 * 1024)
                .weigher((String key, String json) -> {
                    long estimate = 128L
                            + 2L * key.length()
                            + 2L * json.length();
                    return (int) Math.min(Integer.MAX_VALUE, estimate);
                })
                .expireAfterWrite(Duration.ofSeconds(45))
                .recordStats()
                .build();
    }
}
~~~

Trọng số `2 × chars + 128` **chỉ là ước lượng**; JVM có compact strings, object references, indexing overhead, GC, value DTO nested, serialization và fragmentation. Với JSON thực, có thể đo `UTF-8 bytes` hoặc sử dụng cách tính memory đại diện cho loại value cụ thể, nhưng vẫn phải benchmark heap sau GC. Caffeine eviction có thể diễn ra trong quá trình bảo trì nội bộ, không nên suy là quota byte tuyệt đối tại mọi nanosecond.

### 10.3. Chính sách admission vẫn quan trọng

Caffeine có các thuật toán ưu tiên entry hữu ích (ví dụ TinyLFU trong cơ chế eviction/admission), nhưng **không thay thế** việc từ chối cache query ngẫu nhiên và giới hạn chi phí nguồn. Cache bị one-off keys liên tục miss có thể bảo toàn một số hot keys tốt hơn LRU thuần, song DB vẫn chịu mỗi request miss. Đừng bật `refreshAfterWrite` cho mọi unique key mà không giới hạn refresh concurrency.

### 10.4. Số pod nhân lượng heap cache

20 pods × 64 MiB target cache weight là khoảng 1,28 GiB mục tiêu phân tán trên các JVM, chưa tính object overhead và việc mỗi pod có nhiều cache regions. Thêm autoscaling làm tổng memory footprint tăng; **local bounded cache không phải global per-tenant quota**.

## 11. Redis: TTL, maxmemory và eviction không tự chặn key explosion

### 11.1. Dùng key/value với giới hạn rõ

~~~redis
SET catalog-search:v4:12ab... "{\"items\":[...]}" EX 45
TTL catalog-search:v4:12ab...
MEMORY USAGE catalog-search:v4:12ab...
~~~

Các lệnh minh họa; key `12ab...` và JSON rút gọn chỉ là placeholder trình bày, không phải fingerprint hợp lệ cho ứng dụng. Với Redis client thật, phải serialize value đúng codec, đặt TTL atomically khi ghi (ví dụ `SET ... EX`), giới hạn kích thước payload trước khi viết và không dùng vòng gọi `KEYS *` ở production để đo số khóa.

### 11.2. Các lựa chọn eviction

| Chính sách Redis | Tác dụng khi đạt ngưỡng bộ nhớ | Điều phải cân nhắc |
| --- | --- | --- |
| `noeviction` | Từ chối lệnh ghi gây tăng bộ nhớ khi giới hạn đạt | PUT cache lỗi; handler và source fallback phải an toàn |
| `allkeys-lru` | Cố gắng loại key ít dùng gần đây | One-off traffic gây churn; không bảo đảm fairness |
| `allkeys-lfu` | Ưu tiên key được sử dụng nhiều hơn theo frequency approximation | Hữu ích cho hot keys nhưng không chặn source load do keys mới |
| `volatile-lru`/`volatile-ttl` | Chọn eviction trong nhóm keys có expiry | Nếu các keys khác không có TTL có thể không còn ứng viên eviction phù hợp |

Redis còn có các chính sách khác tùy phiên bản; phải kiểm tra thực tế cấu hình và workload. **Không** để chung dữ liệu cache best-effort với coordination state cần durability/atomicity rồi chọn `allkeys-*` tùy tiện: eviction có thể làm mất state nghiệp vụ.

### 11.3. TTL giới hạn tuổi entry, không giới hạn tốc độ sinh key

Một đối tượng gửi 5.000 key mới/s, TTL=60s có thể giữ xấp xỉ 300.000 keys cùng lúc trong trạng thái gần ổn định. Đổi TTL thành 30s giảm số keys sống xấp xỉ một nửa nhưng **source vẫn nhận 5.000 misses/s** nếu mỗi key chỉ đọc một lần. Cần cache admission, request rate limit và bounded source reads.

### 11.4. maxmemory không phải quota cứng cho mọi chi phí

`maxmemory`/eviction kiểm soát một phần bộ nhớ Redis nhưng còn CPU, allocator fragmentation, replica buffers, metadata, network và background persistence. Có thành phần bộ nhớ được Redis quản lý khác cách accounting của eviction; cần headroom và quan sát `used_memory`, `used_memory_rss`, fragmentation, `evicted_keys`, `expired_keys`, `keyspace_hits/misses`, latency và command rates. Không coi “Redis chưa OOM” là “không có cache pollution”.

### 11.5. Không dùng SCAN per request để đếm quota

~~~text
Mỗi GET/PUT:
  SCAN MATCH tenant42:* COUNT ...
  nếu thấy dưới 5000 keys thì SET mới
~~~

Cách này đắt khi keyspace lớn, phép quét không phải snapshot nguyên tử, có thể đếm trùng và gặp race giữa nhiều writers. Quota thật cần admission state đồng bộ, thiết kế atomic update cho counter và kiểm soát vòng đời, hoặc phân vùng tài nguyên đủ độc lập. Một approximate unique-key budget nên được mô tả là **ước lượng**, không hứa hard cap nếu không có cơ chế enforce.

### 11.6. Redis Cluster và namespace

Nếu dùng Redis Cluster, một tenant cực lớn có thể tập trung vào một shard nếu hash tag như `{tenant42}` ép toàn bộ keys cùng slot. Điều đó dễ hỗ trợ multi-key atomic operations cùng slot nhưng cũng tạo **hot shard**. Đừng thêm hash tag theo tenant chỉ để nhóm tên key mà không có nhu cầu giao dịch theo slot; cân nhắc hash-distribution, quota per logical tenant và giới hạn workloads ở app. Một key prefix dễ đọc **không** thay đổi cách Redis Cluster tính hash slot nếu không có hash tag.

## 12. Spring Cache: chỉ cache các query đã được admit

### 12.1. Tách façade bảo mật khỏi cached loader

Với Spring AOP, code bên trong `@Cacheable` có thể **không chạy khi cache hit**. Vì vậy phải đặt identity validation, tenant authorization và chuẩn hóa input **trước** khi gọi cached bean. Cách tiếp cận:

~~~mermaid
sequenceDiagram
    participant U as Client
    participant F as SearchFacade
    participant A as Auth + Validator
    participant C as Spring Cache Proxy
    participant S as SourceLimiter
    participant DB as Database
    U->>F: GET /catalog/search?...
    F->>A: Auth tenant + parse/validate/canonicalize
    A-->>F: VerifiedCatalogQuery
    F->>C: search(verified)
    alt cacheEligible and hit
        C-->>F: Stored result for approved scope
    else cache bypass or miss
        C->>S: Admission request
        S->>DB: Bounded source query
        DB-->>S: Result
        S-->>C: Result
        C-->>F: Result; optional cache fill
    end
    F-->>U: Response
~~~

### 12.2. Spring service với condition trước lookup

~~~java
// CachedCatalogSearch.java
package com.example.caching;

import org.springframework.cache.annotation.Cacheable;
import org.springframework.stereotype.Service;

@Service
public class CachedCatalogSearch {
    private final BoundedCatalogSearchSource source;

    public CachedCatalogSearch(BoundedCatalogSearchSource source) {
        this.source = source;
    }

    @Cacheable(
        cacheNames = "catalogSearchV4",
        key = "T(com.example.caching.CatalogKeyFactory).key(#p0)",
        condition = "#p0.cacheEligible()",
        unless = "#result == null"
    )
    public SearchPage search(VerifiedCatalogQuery q) {
        // Vẫn đi qua source admission nếu condition=false hoặc miss.
        return source.searchWithinBudget(q);
    }
}
~~~

~~~java
// SearchFacade.java
package com.example.caching;

import org.springframework.stereotype.Service;

@Service
public class SearchFacade {
    private final TenantAccessGuard guard;
    private final CatalogQueryValidator validator;
    private final DatasetVersionProvider versions;
    private final CachedCatalogSearch cached;

    public SearchFacade(
            TenantAccessGuard guard,
            CatalogQueryValidator validator,
            DatasetVersionProvider versions,
            CachedCatalogSearch cached) {
        this.guard = guard;
        this.validator = validator;
        this.versions = versions;
        this.cached = cached;
    }

    public SearchPage find(
            UserIdentity user, long tenantId,
            String category, String keyword,
            String sort, int page, int size, String locale) {
        // Không tin tenantId như bằng chứng quyền:
        guard.requireRead(user, tenantId);
        long epoch = versions.currentEpoch(tenantId);
        VerifiedCatalogQuery verified = validator.verify(
                tenantId, category, keyword, sort,
                page, size, locale, epoch);
        return cached.search(verified);
    }
}
~~~

Các kiểu `BoundedCatalogSearchSource`, `SearchPage`, `TenantAccessGuard`, `DatasetVersionProvider` và `UserIdentity` là **application interfaces/DTOs cần tự triển khai**, không phải class dựng sẵn của Spring. `SearchFacade` được gọi qua Spring service và `CachedCatalogSearch` là bean riêng để lời gọi cache đi qua proxy; source adapter phải thực thi timeout, rate/concurrency budget, authorization constraints của SQL và typed errors.

### 12.3. condition và unless có semantics khác nhau

| Spring Cache option | Thời điểm đánh giá | Có giải quyết key explosion không? |
| --- | --- | --- |
| `condition` | Trước bước cache lookup đối với lời gọi được xử lý | Có thể **skip lookup và put** cho query không đủ điều kiện |
| `unless` | Sau khi method tạo result | Có thể từ chối lưu kết quả quá lớn/không phù hợp, nhưng source đã chạy |
| `key`/`KeyGenerator` | Tạo key cho cache operations | Giúp key ổn định nhưng không hạn chế distinct keys |
| `CacheManager`/TTL/max size | Vòng đời/capacity cache | Ngăn tăng vô hạn một số tài nguyên, không đảm bảo nguồn an toàn |

`condition=false` **không từ chối request**, mà khiến method chạy không cache theo đường thông thường: nguồn vẫn phải có admission. `unless` có thể chọn không cache response quá lớn hoặc chưa hoàn chỉnh, nhưng nếu JSON nặng đã được tạo thì CPU/DB cost đã phát sinh. Không giả `unless` được hỗ trợ trong mọi biến thể annotation: chẳng hạn `@Cacheable(sync=true)` có các hạn chế riêng về `unless` và đường provider `Cache.get(key, Callable)` cần kiểm thử.

### 12.4. Giá trị quá lớn cũng cần skip caching

Có thể thiết kế `SearchPage.estimatedBytes()` và đặt `unless = "#result == null || #result.estimatedBytes() > 262144"` khi type/method hỗ trợ. Nhưng đây chỉ chặn lưu **một value lớn** sau khi đã compute; không chống millions of small unique keys hay tải source. Đo kích thước serialized byte thực, không tin một biến từ client như `estimatedBytes`.

### 12.5. Tránh per-user CacheManager/CacheResolver tự sinh vùng

`CacheResolver` không nên tạo tên cache dựa trực tiếp vào raw search term, user id hoặc token. Dùng whitelist cache regions; giới hạn bộ nhớ và lifecycle của region. Nếu ứng dụng chọn RedisManager cho shared public data và CaffeineManager cho local sensitive data, cấu hình chính sách riêng theo loại và test cross-user isolation.

## 13. HTTP cache/CDN: query params và Vary cũng tạo key explosion

Không gian khóa không chỉ nằm trong Redis. Browser và CDN lưu **HTTP responses** theo URI và selection metadata như `Vary`. Nếu hệ thống sinh hàng triệu URL mang các tracking parameters, hoặc thay đổi một request header độc nhất mỗi lượt, edge cache có thể mất lợi ích tương tự.

### 13.1. Tracking params không ảnh hưởng body không nên phân mảnh CDN

~~~http
GET /api/public/catalog?category=desk&utm_campaign=abc HTTP/1.1
Host: catalog.example.test
Accept-Language: vi
~~~

~~~http
GET /api/public/catalog?utm_campaign=xyz&category=desk HTTP/1.1
Host: catalog.example.test
Accept-Language: vi
~~~

Nếu `utm_campaign` thực sự không ảnh hưởng response, CDN có thể dùng **allowlist các query params có ý nghĩa** để tạo cache key chung cho hai URL sau khi xác minh origin dùng cùng semantics. Nhưng nếu `currency`, `sort`, `tenant` hoặc `locale` có ảnh hưởng output mà edge loại bỏ, hai request khác nghĩa sẽ cùng cache key và phục vụ sai nội dung. CDN key normalization phải được **định nghĩa và kiểm thử cùng API**.

### 13.2. Vary theo header không ổn định tạo bùng nổ biến thể

~~~http
Vary: User-Agent, X-Request-ID
~~~

Đây là cấu hình nguy hiểm nếu mỗi request có `X-Request-ID` mới, dù body không phụ thuộc header đó. Cache phải so khớp những request headers được liệt kê, dẫn đến nhiều variants không bao giờ được dùng lại. Chỉ đưa header vào `Vary` khi origin thực sự dùng nó chọn representation (ví dụ `Accept-Encoding`, `Accept-Language`). `Vary: Cookie` có thể làm cardinality rất lớn và **không thay thế** kiểm soát auth.

### 13.3. Bảo mật của shared cache quan trọng hơn hit rate

Một personalized response `/api/account` không được ép vào shared CDN chỉ để giảm key count. Với dữ liệu người dùng riêng tư, cân nhắc `Cache-Control: private` hoặc `no-store` theo contract, kiểm tra authorization trước khi trả nội dung và không dùng `ETag` làm bằng chứng quyền. `Cache-Control: public` không tự an toàn khi body phụ thuộc principal.

### 13.4. 304 tiết kiệm body bytes nhưng không giảm key cardinality

ETag/`If-None-Match` giúp revalidate **một stored response đã có**; nó không làm một triệu URL độc nhất trở thành cùng response. Cache fresh hit và 304 là hai tình huống khác nhau. Nếu request mang timestamp/random nonce trong URL nhưng output giống nhau, mỗi URL có thể thành key mới khiến client/CDN tiếp tục miss. Sửa cache key contract đúng trước khi kỳ vọng HTTP revalidation tiết kiệm nguồn.

### 13.5. Cần thống nhất normalization ở từng hop

~~~text
Browser:
  URI, request method, Vary metadata.
CDN:
  Custom query allowlist, accept-language normalization.
Spring:
  VerifiedCatalogQuery, ACL và CacheKeyFactory.
Redis:
  Key hashed từ normalized representation scope.
DB:
  Predicate, collation, sort, projection.
~~~

Nếu CDN bỏ một tham số mà Spring/DB vẫn đọc để chọn nội dung, cache có thể phục vụ sai; nếu Redis key giữ một tham số DB bỏ qua, nó tạo dư thừa cardinality. Cả **quá nhiều biến thể** và **thiếu biến thể** đều cần test. Không tự cấu hình “sort all query params” để bỏ qua duplicate-param semantics nếu gateway và app parse khác nhau.

## 14. Negative caching và cache penetration từ ID ngẫu nhiên

Tấn công không nhất thiết dùng search. Một client có thể gửi liên tục `GET /products/<random-id>`, làm DB tốn lượt lookup với các ID không tồn tại. Đây thường gọi là **cache penetration** nếu cache không giữ negative result; nhưng cache mọi 404 lại sinh hàng triệu **negative entries**.

### 14.1. Chọn chính sách cân bằng

1. Kiểm tra định dạng ID, độ dài, phạm vi và quyền trước lookup.
2. Throttle requests theo authenticated principal/IP/tenant class phù hợp; một IP không đủ đại diện cho người dùng vì NAT, và đối tượng có thể đổi IP.
3. Với resource thực sự không tồn tại được xác nhận bởi nguồn có thẩm quyền, có thể negative-cache thời gian ngắn **nếu workload có reuse**.
4. Giới hạn số lượng/weight của negative entries, tốt nhất tách capacity để chúng không đẩy hết hot positive entries.
5. Invalidate negative key khi `CREATE`, `IMPORT` hay thay đổi visibility; phân biệt `NotFound` với `Unauthorized` và `SourceUnavailable`.
6. Với ID ngẫu nhiên gần như không lặp, ưu tiên bypass cache âm và dùng source admission để bảo vệ DB, thay vì tạo một entry mới cho mỗi 404.

### 14.2. Không cache lỗi dưới dạng “không tìm thấy”

~~~text
Redis GET timeout
  -> DB request timeout
  -> code catch(Exception) -> Optional.empty()
  -> @Cacheable lưu negative result
  -> mọi người nhìn thấy 404 giả cho product có thật
~~~

Khi cache hoặc DB lỗi, phải giữ typed outcome tương ứng, không chuyển thành `Missing` để tăng hit rate. Redis error, DB error, quyền bị từ chối và resource thực sự không tồn tại **không có cùng semantics**. Một miss do key bị từ chối admission cũng không có nghĩa resource không tồn tại.

### 14.3. Bloom filter không thay thế nguồn có thẩm quyền

Một Bloom filter xây từ tập IDs hợp lệ có thể giúp giảm một số lookup không tồn tại, nhưng có false positives; nếu filter stale không có ID mới sau CREATE thì có thể tạo **false negative ở lớp membership thực tế** khi ứng dụng coi “không có trong filter” như không tồn tại. Phải có chiến lược rebuild/update và không dùng nó làm quyết định bảo mật hay bằng chứng resource không tồn tại. Filter cũng có memory/dataset scope, có thể bị input ngẫu nhiên đốt CPU kiểm tra dù bitset bounded.

### 14.4. Key existence có thể rò dữ liệu

Đừng dùng một cached 404 global để phản ánh tồn tại của tài nguyên thuộc tenant khác. Đường kiểm tra quyền và error mapping phải ngăn người dùng suy ra ID/email/tài khoản dựa vào khác biệt response hoặc cache timing khi đó là yêu cầu bảo mật. Cache key đúng phạm vi, giới hạn enumeration, và không log raw sensitive identifiers.

## 15. Giới hạn tải nguồn trong khi hạn chế cache admission

Nếu hệ thống bỏ cache các query one-off nhưng **vẫn chạy DB không giới hạn**, tấn công chỉ chuyển từ Redis memory sang DB CPU/IOPS. Source admission là phòng tuyến bắt buộc cùng cache admission.

### 15.1. Hai ngân sách độc lập

~~~text
Cache-admission budget:
  Bao nhiêu entry/bytes mới có thể được lưu mỗi giây?
  Bao nhiêu keys/weight có thể tồn tại theo tenant/workload?

Source-execution budget:
  Bao nhiêu queries/giây và queries đồng thời?
  Query costs theo filter/page/index?
  Khi budget hết, API trả lỗi hay degraded thế nào?
~~~

Giới hạn PUT cache giúp giảm key count, **không tự giảm số cache misses**; nếu mỗi miss vẫn đi DB, cần source rate limiter/bulkhead, cost-based query limits và bounded retries.

### 15.2. Ví dụ source bulkhead Java 17

~~~java
// BoundedCatalogSearchSource.java
package com.example.caching;

import java.util.concurrent.Semaphore;
import org.springframework.stereotype.Service;

@Service
public final class BoundedCatalogSearchSource {
    private final Semaphore permits = new Semaphore(12);
    private final CatalogSearchRepository repository;

    public BoundedCatalogSearchSource(
            CatalogSearchRepository repository) {
        this.repository = repository;
    }

    public SearchPage searchWithinBudget(VerifiedCatalogQuery q) {
        if (!permits.tryAcquire()) {
            throw new SourceBusyException("Source budget exhausted");
        }
        try {
            return repository.search(q);
        } finally {
            permits.release();
        }
    }
}
~~~

`CatalogSearchRepository`, `SearchPage` và `SourceBusyException` là những kiểu do ứng dụng định nghĩa; ví dụ này giả định đã có implementation. `tryAcquire` trả false ngay khi hết permits, tránh queue vô hạn. Driver/query vẫn cần timeout và khả năng cancel; nếu source mất 30 giây, 12 permits có thể bị giữ 30 giây.

**Giới hạn quan trọng:** 12 permits **mỗi pod** không phải global budget: 40 pods có thể cho 480 queries in-flight. Phân bổ theo max replicas, gateway/global limiter độc lập hoặc kiểm soát total source capacity; một client có thể gửi rất nhiều queries khác nhau cùng lúc dù từng query được bypass cache.

### 15.3. Giới hạn retries và cache stampede

Khi quá nhiều key miss, driver retry hoặc gateway retry có thể nhân tải nguồn. Dùng deadline đầu-cuối, bounded attempts/backoff+jitter và source admission tính **lượt đọc thực**. Với hot key, single-flight gộp loaders trong một JVM; với hàng nghìn **distinct** keys, single-flight không giải quyết vấn đề. Không dùng distributed lock đặt trên cùng Redis đang outage như cơ chế cứu tải duy nhất.

### 15.4. Rate limiter cũng phải chịu lỗi

Nếu global limiter của bạn lưu token trên Redis đang bị quá tải, bộ giới hạn có thể biến mất cùng cache. Không mặc định “limiter error → allow all” khiến toàn bộ tải dồn vào DB. Cần local conservative fallback, control plane độc lập, hoặc policy từ chối tạm thời theo mức quan trọng nghiệp vụ. Với nguồn có quyền quyết định payment/auth, không dùng cache lỗi làm lý do bỏ kiểm soát.

## 16. Phát hiện cache-key explosion bằng số liệu, không chỉ bằng memory

### 16.1. Đo “key có ích” và “key chỉ dùng một lần”

Một cache đầy chưa chắc bị tấn công: catalog phổ biến có nhiều entities cũng có thể hợp lệ. Cần kết hợp **số keys mới, tỷ lệ key được dùng lại, eviction churn, lượng traffic theo scope và tải nguồn**.

| Tín hiệu | Câu hỏi | Dấu hiệu cần điều tra |
| --- | --- | --- |
| `new_fingerprints/s` | Bao nhiêu logical keys mới xuất hiện? | Tăng đột biến dù RPS không tăng tương ứng |
| `unique_keys / total_requests` | Bao nhiêu request tạo key chưa gặp? | Tiệm cận 1 kéo dài ở endpoint vốn có hot queries |
| Cache hit/miss và fill | Query có được tái sử dụng? | Miss/PUT cao, read hit không tăng |
| `evicted_keys`/Caffeine eviction | Bao nhiêu entry bị đẩy ra? | Eviction tăng cùng tốc độ tạo key mới |
| Redis memory/RSS | Key count và bytes có tăng? | Pressure/fragmentation tăng hoặc eviction liên tục |
| Source QPS/concurrency | Cache pollution có làm dồn DB? | DB reads tăng dù traffic thực tế gần như không đổi |
| Query size/latency | Keys mới có tương quan với query đắt? | Deep-page/filter random làm query p99 tăng |
| Per tenant/workload | Có tenant/workload chiếm tài nguyên? | Một scope gây phần lớn new keys |
| Rejection/throttling | Policy admission có chặn không? | Reject tăng đột ngột, có nguồn tấn công hay rollout lỗi |
| Freshness/evictions | Hot keys có bị đẩy ra quá nhanh? | Tăng cache reload và stale/timeout sau eviction |

### 16.2. Ước lượng distinct fingerprints bằng cấu trúc bounded

HyperLogLog hoặc streaming sketch có thể ước lượng số fingerprint độc nhất trong cửa sổ thời gian mà không lưu danh sách mọi fingerprint. Ví dụ ý tưởng Redis:

~~~redis
PFADD cache-cardinality:search:minute-001 6f... 7a... 9b...
PFCOUNT cache-cardinality:search:minute-001
EXPIRE cache-cardinality:search:minute-001 600
~~~

Đây là minh họa: fingerprint ngắn là placeholder; tên bucket phải có vòng đời bounded, ví dụ time bucket ổn định, không tạo bucket mới theo mỗi raw user string. HyperLogLog là **ước lượng, không có exact membership** và không dùng làm cơ chế enforcement hard per-tenant quota. Nếu Redis chính là thành phần đang bị tấn công hoặc outage, metrics không được phụ thuộc hoàn toàn vào nó; có thể đo ở gateway/app với bounded instrumentation.

**Cẩn trọng:** Tạo một HLL riêng cho **mọi** tenant nhỏ, mọi keyword, mọi request ID lại sinh cardinality metadata thứ hai. Có thể đo global + số scope có lượng traffic lớn + sampled/hashed buckets với cardinality giới hạn; chỉ drill-down cụ thể trong hệ thống điều tra có phân quyền.

### 16.3. Công thức tỷ lệ hữu ích

~~~text
unique_ratio = distinct_query_fingerprints / search_requests
fill_ratio   = successful_cache_puts / cache_lookups
reuse_factor = cache_lookups / distinct_query_fingerprints
source_ratio = actual_DB_reads / HTTP_search_requests
~~~

Các công thức cần cùng time window và cùng scope; distinct estimate có sai số, lookup có thể bao gồm nhiều tầng và DB reads có thể bị retries. Không dùng một tỷ lệ đơn lẻ để chặn tất cả người dùng: một chiến dịch search mới hợp lệ cũng làm số fingerprint tăng.

### 16.4. Cảnh báo có điều kiện thay vì ngưỡng tuyệt đối duy nhất

Một alert ví dụ: `unique_ratio > 0.85` trong 5 phút **và** `eviction_rate` tăng mạnh **và** `source_QPS` tiến gần safe budget. Những ngưỡng này là giả định; hãy đặt theo baseline thực của từng endpoint. Dùng tín hiệu đa chiều để giảm false positives, nhưng khi source saturation đe dọa toàn cụm, admission/load shedding phải hoạt động **tự động**, không phụ thuộc người trực ca đọc dashboard.

### 16.5. Chống metric-cardinality explosion

Không gắn raw keyword, URL đầy đủ, tenantId không giới hạn, productId, userId, cache key hoặc digest độc nhất vào labels Prometheus/Micrometer. Nếu một triệu cache keys tạo một triệu time series, **hệ thống observability cũng trở thành nạn nhân**. Sử dụng labels hữu hạn như `cache_name`, `route_template`, `policy_class`, `layer`, `admission_outcome`, `error_class`, `tenant_tier`. Điều tra cụ thể qua sampled logs/traces có redaction và quyền truy cập.

## 17. Kiểm thử an toàn, phân lập tenant và sức chịu tải

### 17.1. Unit test validation/canonicalization

~~~java
// CatalogKeySecurityTest.java (JUnit 5, Java 17)
package com.example.caching;

import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class CatalogKeySecurityTest {
    private final CatalogQueryValidator validator =
            new CatalogQueryValidator();

    @Test
    void equivalentBrowseInputsShareKey() {
        var a = validator.verify(
                42, "DESK", "", "POPULAR",
                0, 20, "vi", 77);
        var b = validator.verify(
                42, " desk ", null, null,
                0, 20, "vi", 77);

        assertTrue(a.cacheEligible());
        assertEquals(CatalogKeyFactory.key(a),
                CatalogKeyFactory.key(b));
    }

    @Test
    void tenantPageAndEpochCannotShareKeys() {
        var original = validator.verify(
                42, "desk", "", "POPULAR",
                0, 20, "vi", 77);
        var otherTenant = validator.verify(
                43, "desk", "", "POPULAR",
                0, 20, "vi", 77);
        var otherPage = validator.verify(
                42, "desk", "", "POPULAR",
                1, 20, "vi", 77);
        var newerEpoch = validator.verify(
                42, "desk", "", "POPULAR",
                0, 20, "vi", 78);

        assertNotEquals(CatalogKeyFactory.key(original),
                CatalogKeyFactory.key(otherTenant));
        assertNotEquals(CatalogKeyFactory.key(original),
                CatalogKeyFactory.key(otherPage));
        assertNotEquals(CatalogKeyFactory.key(original),
                CatalogKeyFactory.key(newerEpoch));
    }

    @Test
    void rejectsUnsafeRangesAndBypassesAdHocKeywords() {
        assertThrows(IllegalArgumentException.class,
                () -> validator.verify(42, "desk", "",
                        "POPULAR", 21, 20, "vi", 77));
        assertThrows(IllegalArgumentException.class,
                () -> validator.verify(42, "desk", "",
                        "POPULAR", 0, 5000, "vi", 77));

        var oneOff = validator.verify(
                42, "desk", "random-search-007",
                "POPULAR", 0, 20, "vi", 77);
        assertFalse(oneOff.cacheEligible());
    }
}
~~~

Test trên chỉ kiểm tra **một phần** contract. Cần thêm sort direction, locale, filter combinations, Unicode normalization, duplicate query params, invalid UTF-8/request-size, cross-tenant authorization và representation/projection version. Khác hash trong hai input không chứng minh auth đúng; **kiểm tra quyền cần integration test độc lập**.

### 17.2. Integration test Spring proxy và cache admission

~~~text
Given:
  Spring ApplicationContext có @EnableCaching.
  CacheManager cố định name catalogSearchV4.
  Source adapter fake có counting calls và admission bound.

Case 1:
  Hai request curated đã normalize tương đương.
  Kỳ vọng cùng key; request sau cache hit.

Case 2:
  Hai request keyword ngẫu nhiên khác nhau, đều hợp lệ.
  Kỳ vọng CachedCatalogSearch vẫn gọi method,
  nhưng cache lookup/PUT bị skip vì condition=false.

Case 3:
  Source đã đạt quota, request random query mới đến.
  Kỳ vọng rejected/degraded, không đưa thêm query vào DB.

Case 4:
  User tenant42 yêu cầu dữ liệu tenant84.
  Access guard từ chối trước cache hit/lookup.
~~~

**Phải test qua Spring-managed proxy**: gọi `new CachedCatalogSearch(...)` trực tiếp sẽ bypass `@Cacheable`, làm mọi kết luận về `condition` hoặc `key` trở nên sai.

### 17.3. Load test hỗn hợp hot-key và one-off-key

~~~text
Scenario A (normal):
  80% requests chọn trong 100 curated keys.
  20% requests search tự do có admission.

Scenario B (adversarial mix):
  10% hot curated keys, 90% query fingerprints độc nhất.
  Tăng traffic từng nấc theo source safe budget.

Quan sát đồng thời:
  Redis key count/used_memory/RSS/evictions
  Caffeine weight/entry count/hit/GC
  distinct fingerprints/lookup và cache write rate
  DB/search QPS, p99 và connection pool
  request rejected/degraded, per-tenant fairness
~~~

Tiêu chí thành công: input arbitrary không khiến cache entries tăng vượt capacity/admission budget; nguồn vẫn trong QPS/concurrency budget; các hot keys hợp lệ tiếp tục có hit hợp lý; không phục vụ chéo tenant hoặc giảm độ mới/đúng của dữ liệu. Một test chỉ đo memory sau khi Redis eviction đã loại rất nhiều hot keys có thể **bỏ sót source overload**.

### 17.4. Test one-off IDs và negative cache

Sinh một tập lớn IDs hợp lệ về format nhưng không tồn tại, kèm vài IDs thực đã biết. Xác minh: invalid IDs bị reject sớm; IDs không tồn tại được xử lý đúng NotFound sau authority check; negative cache có admission/TTL/size riêng; cache 404 không đẩy hết hot positives; source rate limiter chặn enumeration overload; sau CREATE đúng ID, response không tiếp tục trả cached Missing quá contract.

### 17.5. Test race với input canonical và authorization

Hai request có cùng cache key chỉ khi có cùng scope kết quả. Test tenant A và B, principal được/không được cấp quyền, session role đổi sau revoke; cache hit không được bypass access check. Nếu request có filter visibility mới mà key chưa phản ánh, phải phát hiện collision logical key bằng test expected result separation; **hashing không cứu key dimension bị thiếu**.

### 17.6. HPA và global quota

Nếu per-pod source limit là 15 calls in-flight và HPA có thể mở rộng 50 pods, tổng có thể đến 750 concurrent calls. Kiểm tra safe global source budget, queuing, driver retries và shared workloads. Tương tự, local per-tenant new-key admission không tự tạo quota toàn cụm; chạy integration/load test với nhiều instances, không chỉ một JVM.

### 17.7. Fault injection và recovery

Kiểm tra Redis `noeviction` trả lỗi ghi, Redis `allkeys-lfu` bị churn, Caffeine full, DB chậm và cache region clear sau rollout. Hệ thống không được biến cache PUT failure thành business failure không rõ nguồn, hoặc bypass admission để thử DB vô hạn. Sau khi chặn traffic xấu, hot keys cần có chiến lược phục hồi dần; không prewarm toàn bộ dataset đồng thời trên mọi pod.

## 18. Runbook xử lý khi số khóa mới tăng đột ngột

### 18.1. Phân biệt sự cố hợp lệ và lạm dụng

Một đợt ra mắt sản phẩm, thay đổi frontend query params hoặc rollout tính năng tìm kiếm có thể làm cache key count tăng mà không có tác nhân xấu. Triage:

~~~text
Trigger:
  distinct fingerprints/min tăng
  + cache hit ratio giảm
  + eviction hoặc DB QPS tăng

Kiểm tra:
  - Endpoint/query class nào sinh keys mới?
  - Có deploy thay key schema/URL query normalization không?
  - Input hợp lệ nhưng one-off, hay invalid bị lọt vào cache?
  - Số pods/HPA và retry amplification có tăng không?
  - Per-tenant workload nào vượt baseline (thông tin có phân quyền)?
  - Cache memory, Redis evictions, Caffeine churn và source latency?
~~~

Đừng phân loại hành vi là tấn công chỉ vì có nhiều unique queries; đánh giá theo lịch triển khai, nhu cầu sử dụng và tác động tài nguyên. Trong khi điều tra vẫn cần guardrails tự động để bảo vệ nguồn.

### 18.2. Bảo vệ DB trước, rồi sửa cache

1. **Bật/siết source admission:** rate/concurrency quota, query cost limits, bounded retries và backpressure; giữ capacity cho writes và endpoint trọng yếu.
2. **Hạ cache admission cho input tùy ý:** tạm chỉ cache curated filters/hot keys, ngừng lưu random search và negative lookups one-off.
3. **Chặn input không hợp đồng:** giới hạn keyword/page/size/filter count ở gateway/application, trả lỗi rõ; không tạo khóa.
4. **Cô lập workload gây tốn kém:** per-tenant/per-route limits, bảo vệ user hợp lệ khỏi một scope chiếm hết nguồn.
5. **Giám sát cache healthy:** Redis memory, eviction/expiry, CPU, latency; Caffeine heap/GC; không giả cache ổn chỉ vì memory dưới maxmemory.
6. **Xác minh correctness:** tenant/visibility key separation, invalidation, read-your-writes và giá trị không bị trộn do canonicalization sai.
7. **Phục hồi có pacing:** khi traffic xấu giảm, warm một tập hot keys đủ nhỏ theo admission budget, không clear toàn cache rồi làm DB miss storm.

Nếu limiter dùng Redis đang outage, áp local conservative limits hoặc một cơ chế cô lập khác. Không mặc định “không đo được quota thì cho phép toàn bộ DB fallback”.

### 18.3. Không vội FLUSHALL hoặc xóa toàn bộ cache

Nếu Redis đang có nhiều key rác nhưng vẫn giữ hot entries, `FLUSHALL`/clear cả region sẽ xóa cả hot values và đẩy **mọi request** về nguồn cùng lúc. Ngoài ra Redis có thể chứa state không phải derived cache (idempotency, session, rate limit, lock) không được xóa tùy tiện. Nếu cần cleanup, chọn đúng namespace/capacity, xác minh vùng sở hữu và dùng rate-limited invalidation/epoch switch; bảo vệ nguồn trước khi tạo cold cache.

### 18.4. Giảm key cardinality bằng thay đổi contract, không chỉ đổi hash

Thay SHA-256 bằng MD5 hoặc cắt key ngắn hơn chỉ làm giảm số byte/key, **không giảm số biến thể**; cắt quá ngắn còn tăng nguy cơ collision và trả nhầm dữ liệu. Chữa tận gốc bằng việc giới hạn biến thể có nghĩa, ổn định normalization, bỏ input không ảnh hưởng body, từ chối hoặc bypass query one-off và đặt budget đủ chặt.

### 18.5. Sau sự cố

| Câu hỏi hậu kiểm | Bằng chứng |
| --- | --- |
| Bao nhiêu keys mới được tạo? | Distinct estimate, write rate, entry count |
| Cache có bảo vệ hot traffic? | Hit/reuse ratio của curated workload trước/sau |
| Tài nguyên nào bị dồn tải? | Redis CPU/memory/RSS, JVM GC, DB QPS/p99 |
| Có dữ liệu trộn giữa tenants? | Auth + cache key contract tests, incident traces được bảo vệ |
| Chính sách nào chặn tải? | Validation rejects, admission skips, rate/bulkhead rejection |
| Có false positives với người dùng hợp lệ? | Error rates theo workflow/tenant tier, feedback |
| Đã xử lý old keys/schema versions? | TTL/epoch/cleanup progress, capacity budget |
| Cần thay đổi điều gì? | Cache admission rule, gateway limits, query planner, quota và owner |

### 18.6. Khi nào cần rollback chính sách mới?

Nếu một thay đổi canonicalization làm ghép những query khác nghĩa vào cùng key, gây trộn locale/currency/tenant/permission hoặc làm kết quả sai, ưu tiên **rollback/disable cache path đó** và xác minh nguồn; không tiếp tục rollout chỉ vì hit ratio tăng. Ngược lại, một quy tắc bypass quá rộng có thể làm source QPS tăng nguy hiểm: rollback/bổ sung admission limits trước khi mở hoàn toàn.

## 19. Tình huống thực hành: nhận diện các kiểu key explosion

### A. Một triệu keyword ngắn, SHA-256 key cố định

Client gửi 1.000.000 keyword khác nhau, mỗi keyword chỉ 12 ký tự. Key factory băm SHA-256 và lưu Redis 60 giây, nghĩ đã tránh rủi ro vì key luôn ngắn.

**Chẩn đoán:** Đã khống chế **key length** nhưng chưa khống chế **distinct key count**. Không cache mọi keyword one-off, áp rate/source admission, memory capacity và per-tenant quota. SHA-256 không làm các nội dung khác nhau thành cùng key.

### B. Tham số tracking khiến CDN miss liên tục

Frontend thêm `?utm_id=<random>` vào mọi URL catalog. Origin bỏ qua tham số này, nhưng CDN đưa toàn query-string vào cache key.

**Chẩn đoán:** Cache-key fragmentation. Có thể cấu hình CDN allowlist only query params ảnh hưởng representation sau khi kiểm thử app semantics; không bỏ `locale`/`currency`/`sort` nếu chúng thay đổi body.

### C. Page size và page index không có giới hạn

Endpoint cho `size=100000` và `page=99999`, rồi cache mọi kết quả. Key count, value size và DB latency đều tăng.

**Chẩn đoán:** Validate `size/page`, giới hạn deep pagination/cursor, kiểm tra query cost, chỉ cache curated pages có reuse. Memory maxSize một mình không ngăn một query rất đắt làm nguồn quá tải.

### D. Cache name động theo keyword

Code gọi `cacheManager.getCache("search-" + q)` cho mỗi query, khiến cache manager tạo nhiều regions.

**Chẩn đoán:** Dùng cache name cố định và canonical per-request key; apply memory bound cho cache region và hạn chế region lifecycle. Một vùng cho mỗi keyword có thể tạo memory/management overhead ngoài value entries.

### E. Nhiều keys nhưng Redis memory không tăng

Redis `allkeys-lfu` giữ memory gần `maxmemory`; dashboard đánh giá “không còn vấn đề”. Nhưng `evicted_keys` tăng rất nhanh, hot queries bị đẩy ra và DB QPS tăng.

**Chẩn đoán:** Eviction churn. Theo dõi new-key rate, hit/reuse, source QPS và latency; chặn cache pollution/admission tại app. Memory ổn không có nghĩa hiệu năng và khả năng chịu lỗi ổn.

### F. Chỉ giảm TTL 60 giây xuống 5 giây

Người dùng gửi 6.000 queries/s đều khác nhau. Redis key count giảm mạnh sau khi TTL hạ, nhưng DB vẫn nhận 6.000 misses/s.

**Chẩn đoán:** TTL giải quyết **retention**, không giải quyết **source execution rate**. Cần source admission, cache eligibility và query cost limit. TTL quá ngắn còn có thể làm giảm hit của queries hợp lệ.

### G. Bỏ tenant khỏi key để tăng hit rate

Team thấy cùng keyword từ các tenants khác nhau, bèn tạo `key=hash(keyword)`. Tenant B có thể nhận kết quả hoặc giá trị riêng của tenant A.

**Chẩn đoán:** Lỗi cô lập dữ liệu. Key phải phản ánh tenant/visibility/permission scope đúng, auth trước cache lookup; không được hy sinh bảo mật để giảm cardinality. Nếu dữ liệu thật sự public/shared, contract có thể cho phép loại tenant, nhưng phải chứng minh output không phụ thuộc tenant.

### H. Thêm userId vào key của dữ liệu hoàn toàn public

Trang hiển thị danh mục công khai giống nhau cho mọi người, nhưng key chứa `userId`. Một sản phẩm có thể bị lưu thành hàng trăm nghìn bản cho các users khác nhau.

**Chẩn đoán:** Over-scoping làm giảm reuse. Dùng public content scope nếu cùng representation cho mọi user, vẫn kiểm tra quyền khi endpoint thực sự yêu cầu. Không tự bỏ userId ở endpoint có personalization.

### I. Validator normalize category khác DB

App lowercase mọi `category` để gộp keys, nhưng DB collation/query quy định `ABC` và `abc` là hai category khác nhau.

**Chẩn đoán:** Canonical collision theo **ngữ nghĩa**, không phải SHA collision. Cache có thể trả sai data. Chuẩn hóa dựa trên semantics DB/API đã xác nhận; test các trường hợp Unicode/case và filter ordering.

### J. Redis key chứa raw email và token

Service dùng `"profile:" + email + ":" + bearerToken` làm cache key; log Redis slowlog/monitoring lộ thông tin nhạy, và token rotation sinh vô số keys.

**Chẩn đoán:** Vi phạm privacy/security và cardinality. Không đưa secrets/PII thô vào key; cache scope bằng opaque identity/version phù hợp và lifecycle có kiểm soát, kiểm tra quyền trước hit. Hash không tự giải quyết rotation hoặc nguy cơ đoán lại đầu vào entropy thấp.

### K. Dùng Map để đếm unique queries, RAM vẫn tăng

Service giải quyết Redis key explosion bằng `ConcurrentHashMap<fingerprint,count>` để chỉ cache keyword xuất hiện hai lần. Đối tượng gửi 10 triệu fingerprints khác nhau, map đếm không có TTL/capacity.

**Chẩn đoán:** Đã chuyển cache pollution sang **admission metadata pollution**. Dùng bounded sketch/window, approximate frequency admission có giới hạn hoặc static query allowlist; chính bộ đếm cũng cần quota và metric.

### L. Negative-cache mọi ID không tồn tại

Để tránh SQL query liên tục cho IDs giả, service cache `Missing` với TTL 10 phút cho mọi ID hợp lệ về format. Người gửi IDs ngẫu nhiên làm Redis chứa hàng triệu negative keys.

**Chẩn đoán:** Rate limit ID enumeration, validation, short negative TTL và bounded negative cache admission; không ghi mọi 404 one-off. Sau CREATE, invalidation phải xử lý negative key. Redis/DB timeout không được biến thành NotFound.

### M. Redis noeviction trả lỗi ghi, source fallback bùng nổ

Redis đạt memory limit với `noeviction`. GET vẫn có thể hoạt động với existing keys, nhưng nhiều cache PUT mới bị từ chối; mỗi unique query tiếp tục miss rồi đọc DB.

**Chẩn đoán:** PUT failures phải có metrics và không làm hỏng kết quả nguồn nếu cache best-effort, nhưng **source admission** vẫn là điều kiện bắt buộc. Hạn chế cache puts từ one-off input, cap capacity, kiểm tra memory headroom và tránh retry PUT vô hạn.

### N. Rate limiter lệ thuộc Redis đang outage

Một token bucket phân tán ở Redis giới hạn fallback DB. Khi Redis mất kết nối, limiter default “allow all”, mọi request search random được gửi vào DB.

**Chẩn đoán:** Đường bảo vệ nguồn không nên chỉ phụ thuộc vào failure domain của cache. Dùng local conservative quota, global limiter đáng tin độc lập hoặc policy reject/degrade; không “fail open” vô giới hạn ở lớp admission.

### O. Spring Cache condition=false nhưng DB vẫn bị đánh

Team đặt `@Cacheable(condition="#q.cacheEligible()")` cho keyword tự do và thấy Redis key count giảm. Tuy nhiên 100% requests one-off vẫn gọi repository, làm DB pool đầy.

**Chẩn đoán:** Condition chỉ bỏ cache lookup/put, **không chặn thực thi method**. Source method phải có rate/concurrency admission, query cost limit, timeout; khi quá tải phải reject/degrade đúng API contract.

### P. Vary: Cookie gây số HTTP variants tăng

CDN lưu một response catalog công khai nhưng origin trả `Vary: Cookie`; mỗi người dùng có cookie session khác nhau, edge hit ratio giảm, origin QPS tăng.

**Chẩn đoán:** Chỉ dùng `Vary` cho những request headers thực sự ảnh hưởng representation; nếu catalog hoàn toàn public, thiết kế cache key tách khỏi session trong phạm vi an toàn. Nếu body có personalization, **không** bỏ Cookie/permission scope chỉ để tăng hit — dùng `private`/`no-store` hoặc tách endpoints.

### Q. HPA scale-out nhân quota per-pod

Limiter giới hạn 10 new cache keys/s/pod. HPA tăng từ 10 lên 60 pods khi có traffic tấn công; new-key throughput được phép từ 100 lên 600 keys/s.

**Chẩn đoán:** Local quotas chỉ là local guardrail, cần tính theo max replicas hoặc có global admission/quota. Autoscale của API không có nghĩa Redis/DB cũng tăng khả năng chịu tải tương ứng.

### R. Tên cache schema mới bị đổi liên tục theo build

Mỗi deployment gắn build timestamp vào cache name; rolling deploy 100 pods sinh nhiều vùng/bộ key namespace, old generations không được dọn, hit ratio giảm.

**Chẩn đoán:** Version hóa key/schema có chủ đích và theo thay đổi representation thực sự, không theo mọi request hoặc timestamp build vô nghĩa. Cấu hình TTL/cleanup của old generations, rollout/rollback theo contract, giới hạn số cache regions.

### S. Một value rất lớn đẩy nhiều entry nhỏ ra ngoài

Input `size=5000` không bị chặn, endpoint lưu JSON vài MB vào Caffeine với `maximumSize=20000`. Một số entries nặng gây heap pressure dù key count vẫn thấp.

**Chẩn đoán:** Key count và value weight đều phải được kiểm soát. Giới hạn page size và projected fields, skip cache oversized responses, dùng `maximumWeight` với weigher hợp lý, đo heap/GC và serialized bytes.

### T. Cache key ổn định nhưng invalidation sai và stale lâu

Ứng dụng đã giới hạn cardinality tốt. Tuy nhiên product đổi category, cache list được key theo filter vẫn chứa product ở category cũ đến khi TTL hết, hoặc schema/version không đổi khiến client đọc value cũ.

**Chẩn đoán:** Kiểm soát số keys không tự giải quyết **độ mới**. Cần dependency-based invalidation, dataset epoch/TTL và source version; một cached list có thể stale membership khi entity gia nhập hoặc rời filter. Giữ freshness contract và test query correctness cùng cache admission.

## 20. Checklist thiết kế ngăn cache key explosion

### 20.1. Kiểm soát đầu vào và chọn đúng semantic key

- [ ] Đã liệt kê **mọi tham số** có thể ảnh hưởng cache key từ URI, query string, headers, tenant/user, locale, pagination, search và dynamic cache name.
- [ ] Input được parse/validate tại boundary trước cache lookup và DB call; giới hạn request size, số params, depth filter và số values.
- [ ] Có allowlist cho sort, category, locale, projection và page size; page/cursor có giới hạn theo query cost.
- [ ] Search text tự do có giới hạn bytes/code points và quy tắc admission riêng; không mặc định cache mọi keyword hợp lệ.
- [ ] Canonicalization (case, Unicode, whitespace, duplicate filters) **khớp ngữ nghĩa source**, không gộp các query khác nhau.
- [ ] Query key phản ánh đủ tenant, visibility/permission scope, locale, sort, page, projection, schema version và dataset epoch khi chúng ảnh hưởng kết quả.
- [ ] Authentication/authorization được thực hiện trước cache hit; không tin tenantId hoặc principalId do client tự khai báo.
- [ ] Không đặt secrets, token, email hay PII thô vào key hoặc metric/log; fingerprint không được coi là cấp quyền.
- [ ] Key có format ổn định/length-prefix/hash nếu cần, nhưng hiểu rõ hash **không giới hạn distinct key count**.
- [ ] Chỉ dùng cache names đã cấu hình, không tạo một cache region cho mỗi user/query từ input chưa kiểm chứng.

### 20.2. Cache admission, quota và capacity

- [ ] Có quy tắc **cache eligible** riêng với quy tắc **request valid**; one-off/ad hoc queries có thể được xử lý nhưng không được lưu.
- [ ] Admission theo tần suất/window có bounded metadata; không dùng map đếm fingerprint vô hạn.
- [ ] Có ngân sách new-key rate, entries/bytes và source reads theo workload/tenant class; cân nhắc global quotas khi nhiều pods.
- [ ] Quota không dựa hoàn toàn vào Redis vừa là cache và vừa là failure domain cần bảo vệ.
- [ ] Caffeine có `maximumSize` hoặc `maximumWeight` và TTL phù hợp; hiểu memory estimate/eviction khác hard byte quota.
- [ ] Redis có `maxmemory`/eviction policy phù hợp với loại dữ liệu; không trộn cache best-effort với durable coordination state thiếu bảo vệ.
- [ ] Mọi cached value có giới hạn kích thước; một entry rất lớn không được gây heap/Redis pressure vô hạn.
- [ ] Negative cache có TTL, scope và quota riêng, không lưu mọi ID giả hoặc lỗi nguồn thành NotFound.
- [ ] Có chiến lược cleanup old key/schema/epoch generations; TTL không được reset vô hạn khi serve snapshot stale.
- [ ] HPA max replicas, cache regions và retries được tính vào budget tổng cụm.

### 20.3. Bảo vệ nguồn và khả năng chịu lỗi

- [ ] Một query không được cache vẫn phải qua source admission/rate limit/bulkhead; `condition=false` không tự chặn DB work.
- [ ] Hot-key single-flight chỉ là tối ưu per key; wide-key random traffic vẫn phải bị giới hạn ở mức tổng.
- [ ] Source query có deadline, retry budget, query plan/cost limit và bounded queue; không có fallback vô hạn khi Redis lỗi.
- [ ] Cache error, cache miss, negative cache hit và source timeout được phân biệt; không chuyển lỗi thành cached Missing/404.
- [ ] Khi hết quota, endpoint có response phù hợp (throttling, degraded hoặc 503) chứ không để queue/threads tăng vô hạn.
- [ ] Recovery sau cache clear/eviction storm có warmup có điều phối; không `FLUSHALL` toàn Redis khi chưa đánh giá ảnh hưởng.
- [ ] Đã kiểm tra quyền và freshness contract cả khi Caffeine/Redis/HTTP cache hit, không chỉ trong body của `@Cacheable`.
- [ ] Nếu Redis Cluster có hash tag, đã kiểm tra không dồn mọi key tenant hot vào một slot/shard.

### 20.4. Spring và HTTP/CDN

- [ ] `@Cacheable(condition=...)` dùng VerifiedQuery từ boundary đáng tin; mọi source method vẫn có quota.
- [ ] `unless` chỉ loại cache fill sau khi tính result; không được coi là phòng thủ trước DB load.
- [ ] `@Cacheable(sync=true)` được kiểm tra theo giới hạn framework/provider, không suy `unless` chạy bình thường.
- [ ] Test qua Spring proxy/ApplicationContext; không gọi Java bean trực tiếp rồi kết luận AOP đã chạy.
- [ ] CDN chỉ đưa query params thực sự ảnh hưởng representation vào cache key, không bỏ param bảo mật/locale/currency quan trọng.
- [ ] `Vary` không chứa các headers độc nhất không dùng chọn representation như `X-Request-ID`; auth-sensitive response không public-cache nhầm.
- [ ] HTTP `Cache-Control`/ETag/304 được thiết kế theo freshness và privacy; chúng không tự chặn key cardinality explosion.

### 20.5. Kiểm thử, quan sát và vận hành

- [ ] Test 10.000+ synthetic distinct queries trong môi trường an toàn; đo new-key rate, admission skips và Redis/Caffeine capacity.
- [ ] Test hot-key vs wide-key load, negative ID enumeration, oversized values và per-tenant fairness.
- [ ] Test canonical equality/difference cho locale, tenant, sort, page, epoch, visibility và Unicode/case.
- [ ] Test auth trước cache hit và phân lập dữ liệu cross-tenant; không có logical key collision do thiếu chiều dữ liệu.
- [ ] Test Redis noeviction, allkeys eviction churn, cache PUT errors và cold recovery khi source có giới hạn.
- [ ] Giám sát distinct fingerprint estimate, reuse, hit/miss, new fills, evictions, value weight, DB QPS/p99 và throttling.
- [ ] Metrics labels cardinality bounded; raw request strings/fingerprints không làm nổ time series.
- [ ] Runbook có bước bảo vệ nguồn trước, rồi giảm cache admission, kiểm tra rollout và cleanup an toàn.
- [ ] Có owner chịu trách nhiệm policy, tiêu chí rollback và ghi nhận false positive khi chặn người dùng hợp lệ.

### 20.6. Năm câu hỏi trước khi phê duyệt một cache key mới

1. **Những input nào thực sự thay đổi kết quả và quyền được xem?** Đã mã hóa đầy đủ các chiều đó mà không thêm noise chưa?
2. **Có bao nhiêu tổ hợp key có thể xuất hiện?** Nếu một triệu input hợp lệ khác nhau đến, cache và nguồn phản ứng thế nào?
3. **Có đáng lưu entry này không?** Query có reuse, value đủ nhỏ và freshness rõ, hay đây là one-off?
4. **Ai có thể chiếm cache của ai?** Có per-tenant fair budget, bounded Caffeine/Redis memory và auth isolation không?
5. **Khi không lưu cache, DB có được bảo vệ không?** Admission, deadlines, rate limit và error policy đã được thử với nhiều pods chưa?

**Ghi nhớ:** Bảo vệ cache khỏi input không kiểm soát là một bài toán **an ninh tài nguyên và tính đúng đắn**. Giới hạn key length hoặc đổi sang SHA-256 không đủ: hàng triệu đầu vào hợp lệ khác nhau vẫn có thể sinh hàng triệu khóa, làm eviction churn, giảm hit và dồn tải về DB. Hãy **validate và canonicalize theo ngữ nghĩa**, **admit chỉ những query đáng cache**, áp **quota theo phạm vi và giới hạn dung lượng**, bảo vệ **nguồn trước mọi cache miss**, đo distinct-key rate và luôn kiểm tra tenant/permission. Một thiết kế DATA_CACHING tốt giảm độ trễ và tải nguồn mà không để đầu vào của một client phá vỡ **bộ nhớ, độ mới, dữ liệu riêng tư hoặc trải nghiệm của tất cả người dùng**.
