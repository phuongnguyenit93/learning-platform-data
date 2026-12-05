# Kiểm thử khóa theo tham số, quyền và đơn vị thuê

## Mục tiêu học tập

Trong chương **Kiểm thử** của module **DATA_CACHING**, việc một cache trả HIT không tự chứng minh nó đúng. Hai yêu cầu khác tenant, khác quyền hoặc khác bộ tham số có thể vô tình dùng chung một khóa rồi nhận sai dữ liệu; ngược lại hai yêu cầu có cùng ngữ nghĩa nhưng khóa khác nhau gây giảm hit rate, tăng dung lượng và tải nguồn. Đây là lý do kiểm thử khóa vừa là **kiểm thử tính đúng đắn và bảo mật**, vừa là kiểm thử khả năng tối ưu độ trễ, TTL, eviction, invalidation và cache phân tán.

Bài học xây dựng một bộ kiểm thử cho **Caffeine cục bộ, Redis shared và Spring Cache**, gồm unit test canonicalization, Spring proxy integration, bảo vệ quyền trên HIT, kiểm thử multi-tenant, kiểm thử permission revocation, concurrency và fault injection. Các đoạn mã dựa trên Java 17+, JUnit 5 và những thành phần Spring phổ biến; nơi nào là ví dụ kiến trúc sẽ ghi rõ.

Sau bài học, bạn có thể:

- Định nghĩa điều kiện hai yêu cầu được phép chia sẻ cùng cache entry và những điều kiện bắt buộc phải phân biệt.
- Xây ma trận test với **tenant đã xác thực**, principal/visibility scope, role/ACL, filter, sort, page/cursor, locale/currency và schema/version.
- Kiểm thử canonicalization, bất biến của key, tính xác định, collision do delimiter, null/default và thứ tự danh sách.
- Viết key builder dùng immutable record, kiểm tra kiểu dữ liệu và không tin input do client khai báo là quyền.
- Kiểm chứng Spring `@Cacheable` thật sự được intercept qua proxy, không bỏ qua kiểm tra quyền trên HIT.
- Đối chiếu `@Cacheable`, `@CachePut`, `@CacheEvict`, `condition` và `unless` trên cùng hợp đồng key.
- Test khác tenant cùng ID, khác quyền cùng tenant, thu hồi quyền, sourceVersion/permissionEpoch và query membership.
- Phân biệt NOT_FOUND, FORBIDDEN, TIMEOUT, cache MISS và cache ERROR.
- Dùng property/metamorphic tests, Redis integration, multi-pod test, concurrency race và HTTP/CDN variant tests.
- Đưa security invariants vào CI, đo origin loads và hit/miss đúng cách mà không log PII.

## 1. Cache key là một phần của hợp đồng bảo mật

Một yêu cầu đọc không chỉ có resource ID:

```text
GET /tenants/t1/catalog/products/123
Caller: Alice
Permission: READ_PRODUCT
Locale: vi-VN
Currency: VND
```

Khóa sai:

```text
product:123
```

có thể gây collision nếu tenant t2 cũng có product 123, hoặc user khác được phép xem một projection ít trường hơn. Cache HIT có thể đi thẳng đến response mà **không chạy SQL/RLS** hoặc method body đã được `@Cacheable` bỏ qua.

Khóa đúng cần phản ánh những yếu tố ảnh hưởng dữ liệu được phép xem. Với catalog công khai bên trong tenant, scope tenant có thể đủ sau khi luôn thực hiện authorization; với view cá nhân hóa hoặc per-resource ACL, scope còn phải mô tả audience/principal/permission phù hợp.

### 1.1. Bất biến chính

Gọi `K(R)` là key của yêu cầu `R`, và `Result(R,S)` là representation hợp lệ ở trạng thái nguồn và policy `S`:

```text
K(R1) == K(R2)
  => Result(R1,S) == Result(R2,S)
     và hai callers được phép chia sẻ representation ấy.
```

Chiều ngược lại hữu ích cho hiệu năng:

```text
R1 tương đương R2 về ngữ nghĩa
  => nên canonicalize về cùng key.
```

Lưu ý: cùng key ở hai thời điểm **không có nghĩa nguồn bất biến**. TTL/sourceVersion/invalidation/permissionEpoch vẫn bắt buộc theo consistency contract.

### 1.2. Hai lớp kiểm tra không được nhập làm một

- **Key equivalence test:** so key ở hai yêu cầu để phát hiện collision/fragmentation.
- **Application behavior test:** warm cache bằng A rồi gọi B, xem chính xác **response, authorization, source load count, freshness và scope**.

Một key khác nhau không bảo đảm application thực sự dùng key ấy; một key bằng nhau cũng có thể hợp lệ nếu representation đã được kiểm chứng là common safe view.

## 2. Ba dạng lỗi phải phát hiện

| Dạng | Ví dụ | Hậu quả |
| --- | --- | --- |
| Semantic collision | Tenant t1/t2 cùng key `product:123` | Rò rỉ dữ liệu |
| Fragmentation | Bộ brand A,B và B,A tạo key khác dù là SET | Hit thấp, memory churn |
| Stale scope/version | Permission đã revoke nhưng cached ALLOW còn hiệu lực | Truy cập trái quyền |

Thêm một lỗi không thuộc key thuần: **proxy/authorization bypass**. Khóa chứa tenant đúng nhưng controller cho user B chọn tenant t1 từ header không được kiểm chứng; hoặc cache HIT bỏ qua body kiểm tra quyền.

Một bộ test production cần phủ **tất cả các lớp**, không chỉ key string.

## 3. Thiết kế nguồn thử nghiệm

Ví dụ xuyên suốt:

```http
GET /tenants/{tenantId}/catalog/search
  ?category=keyboard
  &brand=A&brand=B
  &minPrice=100000
  &maxPrice=3000000
  &sort=price_asc
  &page=0
  &size=20
  &locale=vi-VN
  &currency=VND
```

Truy vấn phụ thuộc:

- Tenant thật được auth xác minh.
- Visibility scope: danh sách product/giá/fields mà caller có quyền xem.
- Permission epoch hoặc authorization authority khi revoke.
- Category, brand filter, khoảng giá.
- Sort priority, page/size hoặc cursor.
- Locale và currency nếu làm đổi response.
- Key schema và query/index revision nếu domain yêu cầu.
- SourceVersion, hard deadline/invalidation để giữ tính mới.

Một mô tả testable:

```text
Cache name: catalogSearch
Key: schemaVersion + verifiedTenant + visibilityScope + policyEpoch
     + canonicalFilters + sort + page + size + locale + currency
Value: immutable SearchResult with source/query revision and expiry
Authority: authorization service + authoritative query/index
Not cached: raw auth tokens, security decision that must be rechecked
Errors: forbidden != not_found != redis_error
```

### 3.1. Không sao chép toàn bộ security context vào key

Không đưa raw bearer token, email, password hash, phone, PII hoặc role claims chưa được xác minh vào key. Một opaque principal/visibility identifier được authority xác nhận có thể phù hợp hơn; key vẫn cần chính sách bảo vệ và log redaction.

## 4. Ma trận unit test chuẩn hóa khóa

| Tình huống | Kỳ vọng |
| --- | --- |
| Cùng tenant/scope/params | Key bằng nhau |
| Query params ở URL khác thứ tự | Key bằng nhau |
| `brand=A,B` và `brand=B,A` nếu brand là SET | Key bằng nhau |
| Duplicate brand A,A,B nếu brand là SET | Key bằng nhau |
| Sort `price_asc` vs `price_desc` | Key khác |
| Page 0 vs page 1 | Key khác |
| Page size 20 vs 50 | Key khác |
| Category khác thật | Key khác |
| Price min/max khác | Key khác |
| Currency VND vs USD nếu result khác | Key khác |
| Locale vi-VN vs en-US nếu representation khác | Key khác |
| Tenant t1 vs t2 cùng ID | Key khác |
| User A vs B nếu personalized | Key khác |
| Same role, different resource ACL | Không share privileged result |
| Permission epoch 42 vs 43 | Không reuse entry cũ theo policy |
| Key schema v3 vs v4 | Namespace khác |
| null/default/empty | Theo business contract rõ ràng |
| Input chứa delimiter/Unicode bất thường | Reject hoặc encode không collision |
| Input invalid: page âm/size lớn/sort ngoài allowlist | Reject, không tự key thành default |

**Tránh chỉ assert key inequality.** Ở các ca bảo mật, warm cache rồi assert response B không chứa dữ liệu A.

## 5. Canonicalization: khi nào hai tham số tương đương?

Ví dụ:

```text
?category=keyboard&brand=A&brand=B&sort=price_asc
?brand=B&sort=price_asc&brand=A&category=keyboard
```

Nếu brand là tập không thứ tự, hai requests nên tạo cùng key. Dùng raw URL string gây fragmentation. Nhưng:

```text
?sort=price_asc,name_desc
?sort=name_desc,price_asc
```

là **thứ tự sort priorities khác nhau**. Sắp xếp mọi danh sách theo alphabet có thể tạo collision.

### 5.1. Default/null/empty

```text
sort omitted
sort=newest
sort=
sort=null (literal)
```

Chỉ gộp khi domain đã định nghĩa là tương đương. Một query filter rỗng có thể nghĩa “không lọc”, nhưng cũng có thể nghĩa “giá trị empty”; test phải nói rõ.

### 5.2. Giá, ngày và timezone

- Giá nên dùng minor units + currency, không dùng string `"1.0"` vs `"1.00"` không rõ semantics.
- Mốc thời gian nên chuyển thành instant/range theo timezone contract; các ngày địa phương qua daylight saving không mặc định luôn 24 giờ.
- Locale/collation có thể làm đổi sort/matching và content.
- Negative page/size, overflow và precision loss cần bị reject.

### 5.3. Unicode và case folding

`Keyboard` và `keyboard` có thể tương đương **nếu category ID không phân biệt hoa thường**. Ngược lại, ID phân biệt hoa thường phải giữ nguyên. NFC/NFD, tiếng Việt có dấu, emoji và Unicode supplementary characters cần golden tests nếu API chấp nhận.

## 6. Delimiter collision và key serialization

Key ghép tùy tiện:

```text
tenant + ":" + resource
```

có thể collision:

```text
("a:b","c") -> "a:b:c"
("a","b:c") -> "a:b:c"
```

Giải pháp:

- Typed immutable Java record làm Caffeine key.
- Serializer có canonical encoding không nhập nhằng cho Redis: length-prefix, canonical structured bytes, hoặc validate alphabet ID.
- Version key schema.
- Nếu dùng digest/HMAC, digest phải tính **sau canonicalization đúng**; hash không chữa input thiếu tenant.
- Không dùng raw token/email làm key hoặc metrics label.

### 6.1. Tập test tấn công

```text
":", "|", ",", "/", "\\", "%3A", "%2F"
"  ", "\t", "\n", empty, null
"A" + combining mark, chữ có dấu NFC/NFD
chuỗi rất dài, emoji, surrogate pairs
duplicate filters, escaped query parameters
```

Với domain ID chỉ cho phép `[A-Za-z0-9_-]`, assertion phù hợp là **reject input ngoài alphabet**, không phải tự động hỗ trợ mọi ký tự.

## 7. Java model: tách yêu cầu chưa xác thực và scope được phép

```java
import java.util.List;

public record AuthorizedScope(
        String tenantId,
        String visibilityScopeId,
        long policyEpoch) {}

public record SearchRequest(
        String category,
        List<String> brandIds,
        long minPriceMinor,
        long maxPriceMinor,
        String sort,
        int page,
        int size,
        String locale,
        String currency) {}

public record SearchKey(
        int schemaVersion,
        String tenantId,
        String visibilityScopeId,
        long policyEpoch,
        String category,
        List<String> brands,
        long minPriceMinor,
        long maxPriceMinor,
        String sort,
        int page,
        int size,
        String locale,
        String currency) {}
```

`AuthorizedScope` phải được tạo bởi authority đáng tin **sau authorization**, không tự tạo từ input `tenantId` của client. Một role name không nhất thiết đủ để đại diện per-resource ACL; visibility scope phải mô tả đúng audience có thể thấy cùng result.

### 7.1. Immutable record chưa chắc immutable graph

`record` làm field references final, nhưng `List` bên trong vẫn có thể mutable. KeyFactory phải tạo immutable copy, không giữ list từ input rồi để caller sửa sau khi put; nếu `hashCode` thay, lookup Map/Caffeine có thể sai.

## 8. KeyFactory: input validation và canonicalization

```java
import java.util.List;
import java.util.Locale;
import java.util.Set;
import java.util.regex.Pattern;

public final class SearchKeyFactory {
    private static final int SCHEMA = 3;
    private static final Pattern SAFE_ID =
            Pattern.compile("[A-Za-z0-9_-]{1,80}");
    private static final Set<String> SORTS =
            Set.of("price_asc", "price_desc", "newest");
    private static final Set<String> LOCALES =
            Set.of("vi-VN", "en-US");
    private static final Set<String> CURRENCIES =
            Set.of("VND", "USD");

    public SearchKey create(
            AuthorizedScope scope, SearchRequest request) {
        String tenant = requiredId(scope.tenantId());
        String visibility = requiredId(scope.visibilityScopeId());
        if (scope.policyEpoch() < 0) {
            throw new IllegalArgumentException("epoch");
        }

        String category = request.category() == null
                || request.category().isBlank()
                ? "__all__"
                : requiredId(request.category()
                        .trim().toLowerCase(Locale.ROOT));

        List<String> brands = request.brandIds() == null
                ? List.of()
                : request.brandIds().stream()
                    .map(SearchKeyFactory::requiredId)
                    .distinct().sorted().toList();

        if (request.minPriceMinor() < 0
                || request.maxPriceMinor() < request.minPriceMinor()) {
            throw new IllegalArgumentException("price");
        }

        String sort = request.sort() == null
                ? "newest"
                : request.sort().trim().toLowerCase(Locale.ROOT);

        if (!SORTS.contains(sort)
                || request.page() < 0 || request.page() > 1000
                || request.size() < 1 || request.size() > 100) {
            throw new IllegalArgumentException("sort/page");
        }

        String locale = request.locale() == null
                ? "vi-VN" : request.locale();
        String currency = request.currency() == null
                ? "VND" : request.currency();

        if (!LOCALES.contains(locale)
                || !CURRENCIES.contains(currency)) {
            throw new IllegalArgumentException("locale/currency");
        }

        return new SearchKey(
                SCHEMA, tenant, visibility, scope.policyEpoch(),
                category, brands,
                request.minPriceMinor(), request.maxPriceMinor(),
                sort, request.page(), request.size(),
                locale, currency);
    }

    private static String requiredId(String value) {
        if (value == null || !SAFE_ID.matcher(value).matches()
                || value.equals("__all__")) {
            throw new IllegalArgumentException("invalid ID");
        }
        return value;
    }
}
```

**Giới hạn ví dụ:**

- `__all__` là sentinel cho no-category, bị cấm trong client-supplied IDs.
- Brand là SET, sort/unique đúng chỉ khi domain xác nhận semantics đó.
- `policyEpoch` và `visibilityScopeId` **phải do authority cấp**; format validation không thay authorization.
- Locale là allowlist nhỏ để dạy; project thật cần canonical BCP47/currency semantics theo source.
- Key có immutable list (`Stream.toList()`), không dùng raw `toString()` làm Redis serialization contract.
- Nếu query thêm filter availability, geo, owner hoặc cursor, cần bổ sung key/test hoặc chọn không cache.
- Kiểm thử status/authorization ngoài key factory; key factory không tự cấp quyền.
- Schema version cần có migration và golden serialization tests.

## 9. Unit test: canonical SET và sort separation

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.List;
import org.junit.jupiter.api.Test;

class SearchKeyFactoryTest {
    private final SearchKeyFactory factory =
            new SearchKeyFactory();
    private final AuthorizedScope scope =
            new AuthorizedScope("t1", "viewerA", 42);

    private SearchRequest query(List<String> brands, String sort) {
        return new SearchRequest(
                "keyboard", brands, 100000, 2000000,
                sort, 0, 20, "vi-VN", "VND");
    }

    @Test
    void brandSetReorderingAndDuplicatesReuseKey() {
        SearchKey a = factory.create(
                scope, query(List.of("A", "B"), "price_asc"));
        SearchKey b = factory.create(
                scope, query(List.of("B", "A", "A"), "price_asc"));

        assertEquals(a, b);
        assertEquals(List.of("A", "B"), a.brands());
    }

    @Test
    void differentSortMeansDifferentKey() {
        SearchKey a = factory.create(
                scope, query(List.of("A"), "price_asc"));
        SearchKey b = factory.create(
                scope, query(List.of("A"), "price_desc"));

        assertNotEquals(a, b);
    }

    @Test
    void brandsAreImmutableAfterKeyConstruction() {
        SearchKey key = factory.create(
                scope, query(List.of("B", "A"), "newest"));
        assertThrows(
                UnsupportedOperationException.class,
                () -> key.brands().add("C"));
    }
}
```

### 9.1. Chứng minh hiệu quả bằng test hành vi

Ngoài `assertEquals(keyA,keyB)`, cần test:

```text
Search(A) -> repository loads = 1
Search(B equivalent) -> repository loads still = 1
Search(C different sort) -> repository loads = 2
```

Nếu code thực tế không dùng KeyFactory, unit test key đẹp vẫn không chứng minh hệ thống cache đúng.

## 10. Unit test: tenant, permission epoch và page/currency

```java
@Test
void sameQueryDifferentTenantsDifferentKeys() {
    SearchRequest q =
            query(List.of("A"), "price_asc");

    SearchKey a = factory.create(
            new AuthorizedScope("t1", "viewerA", 42), q);
    SearchKey b = factory.create(
            new AuthorizedScope("t2", "viewerA", 42), q);

    assertNotEquals(a, b);
}

@Test
void permissionEpochDifferenceInvalidatesReuse() {
    SearchRequest q = query(List.of("A"), "newest");

    SearchKey before = factory.create(
            new AuthorizedScope("t1", "viewerA", 42), q);
    SearchKey after = factory.create(
            new AuthorizedScope("t1", "viewerA", 43), q);

    assertNotEquals(before, after);
}
```

Các tests dùng `factory` và `query` thuộc test class ở phần trước.

### 10.1. Những thay đổi phải thử thêm

| Tham số | Test cặp |
| --- | --- |
| Page | 0 và 1; âm; rất sâu |
| Size | 20 và 50; 0; >limit |
| Price range | min/max khác; min>max |
| Locale | vi-VN và en-US |
| Currency | VND và USD |
| Visibility scope | viewerA và viewerB |
| Category | keyboard và monitor; omitted/default |
| Brand | A và B; duplicate; order |
| Sort | asc/desc; default/newest |
| Key version | v3 vs v4 |
| Policy epoch | 42 vs 43 |

Trên key schema khác nhau, không chỉ test `String` khác: **Redis value cũ không được deserialize/serve sai representation**.

### 10.2. Defaults test

```java
@Test
void omittedSortAndExplicitNewestAreEquivalent() {
    SearchRequest missing = new SearchRequest(
            null, List.of("A"), 0, 1000000,
            null, 0, 20, null, null);
    SearchRequest explicit = new SearchRequest(
            null, List.of("A"), 0, 1000000,
            "newest", 0, 20, "vi-VN", "VND");

    assertEquals(factory.create(scope, missing),
                 factory.create(scope, explicit));
}
```

## 11. Negative tests và input validation

Những yêu cầu phải bị reject:

```text
tenant="t1:t2"
visibility="a|b"
page=-1
size=0 hoặc size>100
minPrice=-1 hoặc maxPrice<minPrice
sort="price_asc;DROP TABLE..."
locale không hỗ trợ
brand có null, whitespace, delimiter
policyEpoch<0
```

```java
@Test
void rejectsDelimiterInVerifiedTenantId() {
    AuthorizedScope bad =
            new AuthorizedScope("t1:t2", "viewerA", 42);
    assertThrows(
            IllegalArgumentException.class,
            () -> factory.create(
                    bad, query(List.of("A"), "newest")));
}
```

Lưu ý: factory không thay thế HTTP parameter validation/SQL prepared bindings. Yêu cầu không có quyền phải được xử lý bởi auth, không thể chỉ báo `"invalid key"` rồi rơi vào default tenant.

## 12. Multi-tenancy: cùng ID ở hai tenant

Giả sử:

```text
tenant=t1, product=123 -> Private Product A
tenant=t2, product=123 -> Public Product B
```

Một annotation sai:

```java
@Cacheable(cacheNames = "productById", key = "#p1")
public ProductView get(String tenant, String sku) { ... }
```

sẽ dùng SKU làm key và bỏ tenant. Cần test:

1. User A của t1 warm cache `sku=123`.
2. User B của t2 đọc cùng SKU.
3. B **không** nhận giá trị t1.
4. Verify repository query hoặc expected t2 value.
5. User của t1 thử request tenant t2 phải bị DENY nếu không được cấp quyền.
6. Cached envelope tenantId phải khớp request đã authorize.

Test không dựa vào việc t1 và t2 có IDs khác nhau: cố ý dùng **cùng ID** để lộ bug.

### 12.1. Tenant từ URL/header chưa được tin cậy

`/tenants/t1` và `X-Tenant-Id: t1` là user-controlled inputs. AuthorizedScope phải được dựng sau khi kiểm tra caller. Nếu không, t2 user có thể tự ghi header t1 rồi tìm cache key của t1.

### 12.2. Prefix không phải Redis ACL

Key có `tenant:t1` chống collision trong code đúng, nhưng shared Redis credentials vẫn có thể đọc cả t2. Cần access/namespace policy riêng ở infrastructure; test qua API không tự chứng minh Redis ACL đúng.

## 13. Role, resource ACL và common safe projection

Cùng tenant không có nghĩa cùng quyền.

```text
User A: ADMIN, thấy product.internalRisk
User B: MEMBER, chỉ thấy product.title
User C: MEMBER, không có quyền xem product
```

Có hai cách hợp lệ:

- Cache **common safe DTO** chỉ chứa trường mà tất cả caller được quyền xem; auth luôn chạy trước HIT.
- Cache representation theo **visibility scope/permission epoch** được authority xác minh.

Một key `tenant+role` chưa đủ nếu MEMBER A thuộc team finance và MEMBER B không thuộc. Test **cùng role khác ACL** và **cùng resource nhưng quyền vừa được cấp/thu hồi**.

### 13.1. Bộ test role/ownership

| Actor | Tenant | Role | ACL | Kỳ vọng |
| --- | --- | --- | --- | --- |
| A | t1 | ADMIN | Full | Full/projection được phép |
| B | t1 | MEMBER | Read | Safe view |
| C | t1 | MEMBER | Denied | DENY |
| D | t2 | ADMIN | Resource thuộc t2 | T2 view |
| E | t1 | MEMBER | Revoke sau HIT | DENY |
| F | t1 | MEMBER | Grant mới | View mới nếu được phép |

**Đừng tăng hit rate bằng cách bỏ scope khi chưa chứng minh equivalence.**

Ví dụ **cùng role nhưng khác ACL**, với authorization authority đã tạo hai visibility scopes khác nhau:

```java
@Test
void sameRoleDifferentAclCannotReusePrivilegedView() {
    SearchRequest request = query(
            List.of("A"), "newest");

    AuthorizedScope financeMember =
            new AuthorizedScope("t1", "financeDoc9", 42);
    AuthorizedScope ordinaryMember =
            new AuthorizedScope("t1", "publicDoc9", 42);

    assertNotEquals(
            factory.create(financeMember, request),
            factory.create(ordinaryMember, request));
}
```

Đây là unit test key separation. Bài kiểm thử security ở cấp use case còn phải xác nhận **người không có ACL thật sự bị DENY ngay cả khi cache đã warm**, chứ không chỉ so hai key khác nhau.


## 14. Anti-pattern: quyền nằm trong thân @Cacheable

```java
// Sai: body có thể không chạy khi HIT.
@Cacheable(cacheNames = "documents", key = "#p0")
public DocumentView read(String docId, Principal caller) {
    authorization.assertCanRead(caller, docId);
    return repository.load(docId);
}
```

Lượt đầu có thể authorize nhưng lượt sau HIT sẽ bỏ qua body. Một caller khác có thể nhận DocumentView mà không có quyền.

### 14.1. Tách ranh giới use case

```text
Controller
  -> DocumentUseCase.read(caller, tenant, docId)
       -> auth.assertCanRead(...)        // luôn thực thi
       -> CachedDocumentReader.read(Key) // có thể HIT
```

```java
@Service
public class DocumentUseCase {
    private final AuthorizationService auth;
    private final CachedDocumentReader cached;

    public DocumentUseCase(
            AuthorizationService auth,
            CachedDocumentReader cached) {
        this.auth = auth;
        this.cached = cached;
    }

    public DocumentView read(
            Principal actor, String tenant, String docId) {
        AuthorizedScope scope =
                auth.requireRead(actor, tenant, docId);
        DocumentKey key = new DocumentKey(
                scope.tenantId(), docId,
                scope.visibilityScopeId(), scope.policyEpoch());
        return cached.read(key);
    }
}
```

```java
@Service
public class CachedDocumentReader {
    private final DocumentRepository repository;

    public CachedDocumentReader(DocumentRepository repository) {
        this.repository = repository;
    }

    @Cacheable(cacheNames = "safeDocuments", key = "#p0")
    public DocumentView read(DocumentKey key) {
        return repository.loadSafeView(key);
    }
}
```

`DocumentKey`, `DocumentView` và repositories là application-specific types. Nếu an toàn của data phụ thuộc per-object ACL ngoài scope, repository và authorization cần thiết kế tương ứng.

### 14.2. Kiểm thử auth-on-HIT

```text
Request 1: Alice authorized, MISS -> auth=1, source=1
Request 2: Alice authorized, HIT  -> auth=2, source=1
Revoke: Alice không còn quyền.
Request 3: Alice denied           -> auth=3, không trả cached content
Request 4: Bob denied             -> không đọc cached content của Alice
```

Phải verify cả **authorization call counts** lẫn **repository call counts**, không chỉ HTTP status.

## 15. Permission epoch và thu hồi quyền

Một `ALLOW` nhỏ vài bytes vẫn có thể là **dữ liệu security-critical**.

```text
T0 user A được xem doc9, policyEpoch=42.
T1 entry cache tồn tại theo epoch42.
T2 admin revoke A, policyEpoch=43.
T3 A request lại.
```

Kỳ vọng:

- Authorization ở T3 từ chối nếu quyền đã bị revoke.
- Không lấy ALLOW ở epoch42 làm bằng chứng cho epoch43.
- Nếu người khác vẫn được đọc, key/visibility không cho phép chia sẻ view của A sai scope.
- Nếu epoch do Redis quản lý bị evict/restart, không reset thành giá trị cũ rồi hồi sinh key cũ.

### 15.1. Phiên bản nào cho việc gì?

| Metadata | Ý nghĩa |
| --- | --- |
| `policyEpoch` | Trạng thái quyền của principal/scope |
| `sourceVersion` | Phiên bản nội dung entity |
| `queryRevision` | Membership/order/count của query result |
| `keySchemaVersion` | Version format/serializer của khóa |

Một content v42 không chứng minh user vẫn được xem. Một user có quyền không chứng minh cached query membership còn mới.

### 15.2. TTL không thay revoke contract

Nếu requirement là revoke phải có hiệu lực ngay, ALLOW TTL=30s vẫn có cửa sổ sai. Test phải dùng authority/read barrier hoặc protocol đạt SLA; không coi một cache HIT là quyền hợp lệ.

## 16. Spring Cache: key SpEL, condition, unless

Ví dụ:

```java
@Cacheable(
    cacheNames = "productById",
    key = "#p0 + ':' + #p1"
)
public ProductView get(String tenant, String sku) { ... }
```

`#p0` và `#p1` là các tham số theo vị trí, không phụ thuộc Java parameter names. Nhưng nối delimiter chỉ an toàn nếu IDs không thể chứa delimiter, hoặc đã dùng encoded key.

### 16.1. Default KeyGenerator không tự biết security context

Nếu không có `key`, Spring Cache thường dùng `SimpleKeyGenerator` dựa trên method arguments. Một tenant lấy từ `SecurityContextHolder` nhưng không nằm trong arguments sẽ **không tự xuất hiện trong default key**.

### 16.2. Condition vs unless

```java
@Cacheable(
    cacheNames = "catalogSearch",
    key = "#p0",
    condition = "#p0.size() <= 30",
    unless = "#result == null"
)
public SearchResult search(SearchKey key) { ... }
```

- `condition` xét trước method call để quyết định cache có được dùng.
- `unless` xét result sau method call để quyết định có lưu.
- `#result` không phải giá trị đã sẵn có khi tạo key trước method call.
- Exception từ method không tự là logical NOT_FOUND; không cache lỗi thành empty.
- Test condition bypass, unless null, success HIT và failure riêng.

### 16.3. Self-invocation

`this.cachedMethod()` trong cùng Spring bean ở proxy mode thông thường có thể bỏ qua cache interceptor. Test phải lấy Spring-managed bean từ context và gọi **qua proxy**, không chỉ `new Service(...)`.

## 17. CachePut/CacheEvict phải dùng cùng hợp đồng key

Một cặp dễ lỗi:

```java
@Cacheable(
    cacheNames = "productById",
    key = "#p0 + ':' + #p1"
)
public ProductView read(String tenant, String sku) { ... }

@CacheEvict(
    cacheNames = "productById",
    key = "#p1"
)
public void update(String tenant, String sku, long newPrice) { ... }
```

`@CacheEvict` sai key vì bỏ tenant: entry cũ có thể còn dù source đã đổi.

Test:

```text
read(t1, SKU123) -> v41 (MISS)
read(t1, SKU123) -> v41 (HIT)
update(t1, SKU123, newPrice), commit
read(t1, SKU123) -> v42 (MISS/reload hoặc correct new value)
read(t2, SKU123) -> không bị ảnh hưởng nếu t2 không đổi
```

`@CachePut` luôn chạy method rồi put **giá trị trả về**; update method trả `void`/`boolean` không nên được dùng để ghi `ProductView` vào cùng cache. Test type/value/sourceVersion.

**Transactional caution:** `@Transactional` không tự làm database/cache atomic. Test rollback, after-commit invalidation, crash-before-event và loader đến muộn. `@TransactionalEventListener(AFTER_COMMIT)` không tự durable qua process crash; outbox khi cần.

## 18. Query-result cache: membership, count và thứ tự

Giả sử query:

```text
category=keyboard
price<=1000000
sort=price_asc
page=0
```

Ở T0 SKU123 giá 900.000, nằm trong page. Ở T1 giá tăng thành 1.200.000, SKU123 phải rời filter.

Chỉ cập nhật identity cache `productById` **không tự sửa**:

- IDs trong query page.
- Membership theo quyền.
- Ranking/order.
- Page boundaries/cursor.
- `totalCount` và facets.

Test một thay đổi giá/role/tenant visibility cần so result query với oracle nguồn sau commit theo SLA, không chỉ đọc Product detail mới. `queryRevision`/generation và stale-refill protection có thể cần để tránh loader cũ tái ghi danh sách cũ.

## 19. Spring proxy integration: kiểm chứng HIT thực sự

Unit test `SearchKeyFactory` không chứng minh application thực sự dùng factory hay Spring interceptor. Test đúng cần đọc qua **Spring-managed bean/proxy** với `@EnableCaching`, không gọi `new Service(...)` rồi nghĩ annotation hoạt động.

```text
Request 1, key K:
  repository calls = 1, cache MISS
Request 2, key K:
  repository calls = 1, cache HIT
Request 3, key K' khác tenant:
  repository calls = 2, source result tách scope
Request 4, key K sau invalidation:
  repository calls = 3
```

Kiểm tra cả body response, auth count và selected CacheManager. Một test giả repository luôn trả `"OK"` có thể bỏ sót collision; fake nên trả một synthetic value có tenant/visibility/filter.

### 19.1. Self-invocation và condition

Trong proxy mode thông thường, `this.cachedMethod()` có thể bỏ qua cache interceptor. Với `@Cacheable(condition="...")`, condition false có thể làm method chạy mà không lookup; `unless` sau method có thể ngăn cache PUT. Test cả HIT, bypass, negative/null, exception và self-invocation.

### 19.2. Đừng chỉ verify số calls

Nếu hai lượt request cùng key chỉ gọi repository một lần, điều đó **không chứng minh auth chạy cả hai lần**. Security test phải đo riêng `authorizationCalls=2`, `repositoryCalls=1` và thử một request DENY sau khi cache đã warm.

## 20. Mô hình code cho Spring integration test

Thiết kế:

```text
CatalogUseCase
  -> authorization.authorizeSearch(actor, requestedTenant)
  -> SearchKeyFactory.create(authorizedScope, request)
  -> CachedCatalogReader.read(SearchKey)
       @Cacheable
       -> CatalogRepository.search(SearchKey)
```

### 20.1. Domain và cached reader

```java
import java.util.List;

public record Actor(String principalId, String tenantId) {}

public interface AuthorizationGateway {
    AuthorizedScope authorizeSearch(
            Actor actor, String requestedTenant);
}

public interface CatalogRepository {
    SearchResult search(SearchKey key);
}

public record ProductCard(String sku, String title) {}

public record SearchResult(
        List<ProductCard> items, int totalCount) {
    public SearchResult {
        items = List.copyOf(items);
    }
}
```

```java
import org.springframework.cache.annotation.Cacheable;
import org.springframework.stereotype.Service;

@Service
public class CachedCatalogReader {
    private final CatalogRepository repository;

    public CachedCatalogReader(CatalogRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheNames = "catalogSearch",
        key = "#p0",
        unless = "#result == null"
    )
    public SearchResult read(SearchKey key) {
        return repository.search(key);
    }
}
```

```java
import org.springframework.stereotype.Service;

@Service
public class CatalogUseCase {
    private final AuthorizationGateway authorization;
    private final SearchKeyFactory keys;
    private final CachedCatalogReader reader;

    public CatalogUseCase(
            AuthorizationGateway authorization,
            SearchKeyFactory keys,
            CachedCatalogReader reader) {
        this.authorization = authorization;
        this.keys = keys;
        this.reader = reader;
    }

    public SearchResult search(
            Actor actor, String requestedTenant,
            SearchRequest request) {
        AuthorizedScope scope =
                authorization.authorizeSearch(
                        actor, requestedTenant);
        SearchKey key = keys.create(scope, request);
        return reader.read(key);
    }
}
```

### 20.2. Fake repository đếm calls

```java
import java.util.List;
import java.util.concurrent.atomic.AtomicInteger;

public final class CountingCatalogRepository
        implements CatalogRepository {

    private final AtomicInteger calls = new AtomicInteger();

    @Override
    public SearchResult search(SearchKey key) {
        calls.incrementAndGet();
        return new SearchResult(
                List.of(new ProductCard(
                        key.tenantId() + ":" + key.visibilityScopeId(),
                        key.category() + ":" + key.sort())),
                1);
    }

    public int calls() {
        return calls.get();
    }

    public void reset() {
        calls.set(0);
    }
}
```

Fake trả dấu ấn scope để **test**, không phải format production; không trả raw visibility IDs như data public ngoài hệ thống thử.

## 21. Cấu hình Spring/Caffeine integration test

```java
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;
import org.springframework.cache.CacheManager;
import org.springframework.cache.annotation.EnableCaching;
import org.springframework.cache.caffeine.CaffeineCacheManager;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
@EnableCaching
class CacheTestConfiguration {
    @Bean
    SearchKeyFactory searchKeyFactory() {
        return new SearchKeyFactory();
    }

    @Bean
    CountingCatalogRepository repository() {
        return new CountingCatalogRepository();
    }

    @Bean
    AuthorizationGateway authorizationGateway() {
        return (actor, tenant) -> {
            if (!actor.tenantId().equals(tenant)) {
                throw new SecurityException("tenant denied");
            }
            // Per-principal scope; conservative test default.
            return new AuthorizedScope(
                    tenant, actor.principalId(), 42);
        };
    }

    @Bean
    CachedCatalogReader reader(CountingCatalogRepository repository) {
        return new CachedCatalogReader(repository);
    }

    @Bean
    CatalogUseCase catalogUseCase(
            AuthorizationGateway authorization,
            SearchKeyFactory keys, CachedCatalogReader reader) {
        return new CatalogUseCase(
                authorization, keys, reader);
    }

    @Bean
    CacheManager cacheManager() {
        CaffeineCacheManager manager =
                new CaffeineCacheManager("catalogSearch");
        manager.setCaffeine(Caffeine.newBuilder()
                .maximumSize(1000)
                .expireAfterWrite(Duration.ofMinutes(1))
                .recordStats());
        return manager;
    }
}
```

Authorization fake chỉ xác minh tenant; production phải kiểm tra resource ACL, field visibility và permission revocation. Test này không thay HTTP/gateway security tests.

### 21.1. JUnit Spring context test

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.List;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.cache.CacheManager;
import org.springframework.test.context.junit.jupiter.SpringJUnitConfig;

@SpringJUnitConfig(CacheTestConfiguration.class)
class CatalogCacheIntegrationTest {
    @Autowired CatalogUseCase useCase;
    @Autowired CountingCatalogRepository repository;
    @Autowired CacheManager cacheManager;

    SearchRequest request() {
        return new SearchRequest(
                "keyboard", List.of("A"), 0, 2000000,
                "price_asc", 0, 20, "vi-VN", "VND");
    }

    @BeforeEach
    void reset() {
        cacheManager.getCache("catalogSearch").clear();
        repository.reset();
    }

    @Test
    void sameKeyHits() {
        Actor a = new Actor("alice", "t1");
        SearchResult first = useCase.search(a, "t1", request());
        SearchResult again = useCase.search(a, "t1", request());

        assertEquals(first, again);
        assertEquals(1, repository.calls());
    }

    @Test
    void sameFilterDifferentTenantsDoNotShare() {
        Actor a = new Actor("alice", "t1");
        Actor b = new Actor("bob", "t2");

        SearchResult t1 = useCase.search(a, "t1", request());
        SearchResult t2 = useCase.search(b, "t2", request());

        assertNotEquals(t1, t2);
        assertEquals(2, repository.calls());
        assertTrue(t1.items().get(0).sku().startsWith("t1:"));
        assertTrue(t2.items().get(0).sku().startsWith("t2:"));
    }

    @Test
    void cannotSelectAnotherTenant() {
        Actor a = new Actor("alice", "t1");
        useCase.search(a, "t1", request());

        assertThrows(SecurityException.class,
                () -> useCase.search(a, "t2", request()));
        assertEquals(1, repository.calls());
    }
}
```

Test cần dependencies JUnit 5, Spring Test, Spring Cache và Caffeine phù hợp. Nếu cache proxy bị bypass, test first assert repository calls=1 sau hai reads sẽ fail. Nếu key thiếu tenant, second test sẽ fail hoặc trả lẫn t1/t2.

## 22. Test auth-on-HIT và revoke bằng Mockito

Một test tốt đo **hai counters khác nhau**:

```text
authorization calls = số requests cần check quyền
source calls = số actual authoritative loads
```

Sau hai calls cùng key: auth=2, source=1. Sau revoke, caller bị DENY dù Caffeine còn entry.

### 22.1. Fragment Mockito

```java
when(authorization.authorizeSearch(
        eq(alice), eq("t1")))
    .thenReturn(new AuthorizedScope("t1", "alice", 42));

useCase.search(alice, "t1", request);
useCase.search(alice, "t1", request);

verify(authorization, times(2))
    .authorizeSearch(alice, "t1");
verify(repository, times(1))
    .search(any(SearchKey.class));
```

Khi revoke:

```java
doThrow(new SecurityException("revoked"))
    .when(authorization)
    .authorizeSearch(alice, "t1");

assertThrows(SecurityException.class,
    () -> useCase.search(alice, "t1", request));

verify(authorization, times(3))
    .authorizeSearch(alice, "t1");
verify(repository, times(1))
    .search(any(SearchKey.class));
```

Các fragments giả định cùng test, mocks được **inject vào Spring beans** và cache được clear ban đầu. Source không được gọi thêm trên DENY, nhưng auth vẫn chạy.

### 22.2. Revocation theo resource ACL

Còn quyền vào tenant t1 không có nghĩa còn quyền đọc doc9. Test phải thực hiện `requireReadResource` hoặc authorized query đúng domain. TTL permission ALLOW không tự bảo đảm revoke tức thì.

## 23. Test SpEL argument index, default KeyGenerator

Spring `SimpleKeyGenerator` không tự đưa tenant từ ThreadLocal vào key nếu method args thiếu tenant. Một method khác thứ tự arguments cũng dễ làm key read/write lệch.

```text
read(tenant, sku) key="#p0 + ':' + #p1"
update(sku, tenant, price) sao chép expression giống hệt
=> update key thành sku:tenant, không phải tenant:sku
```

Test read→update→read phải xác minh entry thật sự bị invalidate. Khi có nhiều methods, cân nhắc dùng typed domain KeyFactory chung hơn là copy-paste SpEL.

### 23.1. Test cache condition và unless

```text
condition=false:
  method chạy, không provider HIT/MISS

unless=true:
  method có thể chạy sau MISS, không PUT result

exception:
  không cache thành EMPTY/FORBIDDEN

self-invocation:
  trong proxy mode thường có thể bypass cache interceptor
```

Kiểm tra qua Spring-managed beans thay vì kết luận từ annotation source.

## 24. Negative caching: NOT_FOUND, FORBIDDEN và ERROR

```text
FOUND           -> cache theo scope/TTL
NOT_FOUND       -> có thể negative cache ngắn khi nguồn xác nhận
FORBIDDEN       -> security outcome, không đồng nhất NOT_FOUND toàn cục
TIMEOUT         -> ERROR, không cache như EMPTY
REDIS_ERROR     -> khác Redis MISS, fallback có budget
OVERLOADED      -> không biến thành NOT_FOUND
```

| Case | Assertion |
| --- | --- |
| Source trả NOT_FOUND hợp lệ | Negative marker TTL ngắn nếu domain cho phép |
| CREATE resource sau negative HIT | Invalidation hoặc TTL trong freshness SLA |
| A bị FORBIDDEN, B được phép | Không shared negative marker che B |
| Source TIMEOUT | Không ghi empty result vào cache |
| Redis timeout | Metric ERROR, không MISS |
| Revoke quyền | Không tiếp tục trả cached ALLOW |
| Restore quyền | Không giữ DENY cũ quá SLA |

Negative cache có thể làm lộ existence qua timing; kiểm tra response semantics, authorization và rate limits theo threat model.

## 25. Property-based và metamorphic tests

Dùng JUnit parameterized test hoặc generator như jqwik cho những invariants:

```text
P1: reorder SET filters => same key
P2: duplicate existing SET member => same key
P3: different verified tenant => different key
P4: different visibility scope => different key
P5: different permission epoch => different key
P6: different sort/page => different key when result differs
P7: mutate original request list => constructed key unchanged
P8: same canonical request => deterministic key across runs
P9: accepted tuples => unambiguous canonical encoding
P10: invalid input => rejected, no silent default
```

### 25.1. Kiểm thử không phụ thuộc chính factory cần test

Nếu test gọi `factory.create(q)` hai lần rồi assert bằng nhau, đó chỉ là determinism yếu. Dùng **oracle từ business semantics** hoặc independent golden fixtures để xác minh equivalence/separation.

### 25.2. Hash không tự chữa thiếu scope

HMAC/cryptographic digest chỉ biến canonical bytes thành digest. Nếu input thiếu tenant/permission, digest vẫn collision **về ngữ nghĩa**. Không tuyên bố test có thể chứng minh tuyệt đối không có collision cho digest hữu hạn.

## 26. Golden test cho Redis key serialization

Caffeine có thể dùng `SearchKey` record trực tiếp, nhưng Redis cần key dạng bytes/string có contract rõ. Test phải xác minh các pods và các phiên bản deploy tạo cùng canonical representation cho cùng logical request.

```text
Fixture:
  tenant=t1; visibility=viewerA; policyEpoch=42
  category=keyboard; brands={A,B}; sort=price_asc
  price=0..2000000; page=0; size=20
  locale=vi-VN; currency=VND; schemaVersion=3

Expected:
  versioned prefix + deterministic canonical encoding
  hoặc digest của canonical bytes
```

**Assertions:**

- Bộ brand SET được serialize theo thứ tự xác định.
- Default/null/empty, Unicode và numeric units thống nhất.
- Schema v3/v4 không collision namespace.
- Old/new pods decode đúng hoặc fail-safe, không trả sai tenant/visibility.
- Không chứa raw token/email/PII trong keys/logs.
- TTL không reset nguồn `validUntil` khi copy L2→L1.
- Cross-language services tạo cùng bytes nếu dùng chung cache.
- Thay serializer/key format có golden vectors và rollback tests.

Nếu dùng HMAC, golden test dùng **test secret**; HMAC không cứu được việc canonical input thiếu tenant/permission. Không dùng `record.toString()` làm serialization protocol ổn định.

## 27. Redis integration: không dùng Map mock thay backend thật

Map mock không phát hiện Redis serializer, TTL/PTTL, prefix, networking errors, schema mismatch hoặc race của Redis commands. Dùng một Redis instance cô lập trong CI bằng Testcontainers hoặc service fixture tương đương.

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;
import org.testcontainers.containers.GenericContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
class RedisFixtureTest {
    @Container
    static final GenericContainer<?> redis =
            new GenericContainer<>("redis:7-alpine")
                    .withExposedPorts(6379);

    @Test
    void hasMappedPort() {
        assertTrue(redis.getMappedPort(6379) > 0);
        // Connect a real Redis client with getHost()/getMappedPort().
        // Verify scoped keys, bytes, TTL, deserialize and errors.
    }
}
```

Đây chỉ là **sườn fixture**, chưa phải test storage hoàn chỉnh. Test thật phải kết nối client, SET/GET actual keys, verify values, TTL và cleanup. Pin image theo phiên bản đã được project kiểm chứng; không dùng Redis production.

### 27.1. Test matrix tối thiểu

```text
SET t1-key -> t1-view
SET t2-key -> t2-view

GET t1-key == t1-view
GET t2-key == t2-view
DEL t1-key -> chỉ t1 MISS

Wrong schemaVersion -> reject
Payload tenant mismatch -> reject
Redis timeout -> ERROR, not MISS
Expired value -> not valid HIT
Negative NOT_FOUND scope -> không lộ giữa principals
```

### 27.2. Multi-tier adapter phải thật sự là multi-tier

Spring `CompositeCacheManager` thường tìm CacheManager theo tên, không tự thực hiện per-key L1 MISS→L2 HIT→DB. Một integration test cần xác minh:

```text
Pod A: L1 MISS -> L2 MISS -> origin
Pod A: L1 HIT -> no Redis lookup
Pod B: L1 MISS -> L2 HIT -> no origin
Pod B: after invalidation -> no stale beyond SLA
```

## 28. Multi-pod invalidation và thời hạn nguồn

Một Redis PUT v42 tại Pod A không tự evict Caffeine v41 ở Pod B:

```text
T0: A/B có Caffeine v41.
T1: DB commit v42.
T2: Redis L2 được update/evict.
T3: Pod B vẫn có L1 v41.
```

Nếu business SLA không cho T3 serve v41, thiết kế cần event invalidation, version/generation gate, hard deadline hoặc authoritative revalidation.

### 28.1. Không reset TTL

```text
T0: Redis value validUntil = T0+60s
T+55: Pod B nạp L2 value vào L1
```

Nếu Caffeine được cấp full 60s, nó có thể serve data cũ tới T+115. Test bằng fake clock/per-entry expiry:

```text
remaining = max(0, sourceValidUntil - now)
l1Ttl = min(configuredL1Ttl, remaining)
```

Không dùng `expireAfterAccess` để chứng minh hard source-age deadline.

### 28.2. DB transaction failure windows

Test:

- Commit success → invalidate đúng.
- Rollback → không publish uncommitted state.
- Commit rồi crash trước event → retry/reconciliation/outbox.
- Duplicate/out-of-order event → không hạ generation.
- Multi-pod L1 → không serve stale quá SLA.
- Auth revoke → strict hơn catalog browse nếu domain yêu cầu.

`@TransactionalEventListener(AFTER_COMMIT)` có sequencing trong process nhưng không tự durable qua crash; transactional outbox là một chiến lược.

## 29. Concurrency: cùng key và nhiều key

Hai workload rất khác:

**100 callers cùng key:** Caffeine `Cache.get(key, loader)` có thể gộp source load trong **một cache instance**; mỗi caller vẫn phải authorize. Followers cần bounded wait/deadline và không giữ origin permits chỉ để chờ leader.

**100 callers khác keys:** single-flight gần như không giảm loads; cần global origin concurrency/rate budget, bounded queue và query admission. Rejection là OVERLOADED/ERROR, không phải NOT_FOUND.

### 29.1. Ép interleaving bằng latch

```java
CountDownLatch loaderStarted = new CountDownLatch(1);
CountDownLatch allowComplete = new CountDownLatch(1);

when(repository.search(any(SearchKey.class)))
    .thenAnswer(invocation -> {
        loaderStarted.countDown();
        if (!allowComplete.await(
                2, java.util.concurrent.TimeUnit.SECONDS)) {
            throw new AssertionError("fixture timeout");
        }
        return fixtureResult;
    });
```

Snippet Mockito giả định mock được inject, fixtureResult immutable và có executor chạy callers. Trong test dùng `finally` release latch và shutdown executor để tránh treo. Test 12 pods có thể có 12 loaders cùng key nếu chỉ coalesce trong từng JVM.

## 30. Stale loader không được ghi lùi

```mermaid
sequenceDiagram
    participant A as Loader A
    participant DB as Source
    participant W as Writer/revoke
    participant C as Redis/Caffeine
    A->>DB: Read v41
    DB-->>A: Snapshot v41
    Note over A: Loader bị giữ
    W->>DB: Commit v42 / revoke
    W->>C: Invalidate / put v42
    A->>C: Attempt put v41
    Note over C: Unconditional SET gây hồi sinh v41
```

Test race có kiểm soát:

1. A đọc v41, giữ trước publish.
2. W commit v42 và invalidate/publish.
3. B (nếu cần) load v42.
4. Thả A để thử publish v41.
5. Assert không serve v41 nếu consistency contract yêu cầu monotonic.
6. Ghi metric `publish_rejected{reason="older_version"}`.

### 30.1. Trường hợp key bị DEL

Nếu v42 entry bị evict trước lúc A PUT, compare với version **chỉ nằm trong entry** không đủ. Test thêm eviction/Delete ở giữa; cân nhắc durable watermark/tombstone/generation hoặc authoritative barrier.

### 30.2. Quyền và query membership không chung một version

`policyEpoch` bảo vệ quyền, `sourceVersion` bảo vệ nội dung, `queryRevision` bảo vệ membership/order/count. Test update giá làm item rời filter và revoke làm thay đổi tập allowed IDs; chỉ hydrate entity mới không chữa được query page cũ.

## 31. HTTP/CDN: kiểm thử biến thể và quyền

Một public catalog có hai requests:

```http
GET /public/catalog?currency=VND HTTP/1.1
Accept-Language: vi-VN
```

```http
GET /public/catalog?currency=USD HTTP/1.1
Accept-Language: en-US
```

Test:

- Currency/locale khác trả đúng payload.
- CDN cache key không bỏ query params quan trọng.
- `Vary: Accept-Language` khi response phụ thuộc header.
- `ETag`/304 đúng variant.
- Edge HIT giảm origin requests khi policy cho phép.

### 31.1. Private response

```http
GET /me/orders HTTP/1.1
Authorization: Bearer <redacted>
```

Nếu policy cấm lưu ở HTTP caches:

```http
Cache-Control: no-store
```

`no-cache` có thể lưu nhưng yêu cầu revalidate, `private` cho browser lưu. Không dùng `public` cho private data. `Vary: Authorization` không tự bảo đảm authentication ở CDN.

### 31.2. Two-account E2E

User A login/warm edge; user B login gọi cùng URL và **không được nhận body A**. Sau revoke/logout, không reuse response trái quyền. Kiểm tra qua gateway/CDN route thật, không chỉ MockMvc.

## 32. Metrics cho kiểm thử key correctness

Các metric tên minh họa:

```text
app_cache_lookup_total{cache,tier,result}
app_cache_origin_load_total{source,result}
app_cache_validation_rejected_total{reason}
app_cache_invalidation_total{event}
app_cache_publish_rejected_total{reason}
app_authorization_denied_total{route,reason_class}
```

`result` thuộc enum HIT/MISS/STALE/ERROR/BYPASS; không gắn raw key/email/token/principal ID làm labels.

Expected behavior:

```text
Same authorized key twice:
  authCalls=2; repositoryCalls=1

Different tenant:
  không nhận data t1 ở t2

Revoke:
  auth DENY ngay theo SLA; không return cached view

Redis timeout:
  ERROR khác MISS

Loader v41 tới sau v42:
  stale publish bị reject nếu invariant yêu cầu
```

MISS không luôn bằng LOAD: single-flight, batching, retries, refresh và cancellation làm counts khác nhau.

## 33. Test pyramid và CI security gates

| Tầng | Test | Gợi ý chạy |
| --- | --- | --- |
| Unit | KeyFactory canonicalization/validation | Mọi PR |
| Property-based | Equivalence, separation, fuzz | Mọi PR/định kỳ |
| Spring integration | Proxy, auth-on-HIT, repo count | Mọi PR |
| Redis integration | TTL/codec/error/namespace | PR thay caching |
| Security | Tenant/role/ACL/revoke | Mọi PR liên quan |
| Multi-instance | L1/L2/invalidation | Nightly/staging |
| Concurrency/fault | Stampede/stale loader/outage | Pre-release |
| HTTP/CDN | Vary/private/no-store/cross-account | Trước edge rollout |
| Load test | Origin QPS, p95/p99, memory | Canary |

Ba gates nên bắt buộc:

1. **Cross-tenant cùng resource ID:** không nhận chéo giá trị.
2. **Revoke-on-HIT:** warm cache rồi revoke vẫn DENY.
3. **Same-role, different ACL:** không share privileged response.

Unit test nhanh giúp định vị lỗi; full integration cần thiết để bắt proxy/backend/edge bugs. Khi đổi key schema, giữ feature flag/bypass an toàn và migration/rollback tests.

## 34. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Test |
| --- | --- | --- |
| Key chỉ SKU | Cross-tenant leak | T1/T2 cùng SKU |
| Key chỉ role | Khác ACL vẫn share | Same role different grant |
| Key raw URL | Fragmentation | Reorder query params |
| Sort mọi arrays | Sort priority đổi nghĩa | Ordered sort |
| Mutable List trong key | hashCode thay | Immutability |
| Ghép delimiter tự do | Key collision | Fuzz |
| Token/email trong key | Lộ secrets | Key/log privacy |
| Auth trong `@Cacheable` | HIT skip body | Revoke-on-HIT |
| Test `new Service` | Không test proxy | Spring context |
| Fake luôn trả constant | Che collision | Echo synthetic scope |
| Map mock cho Redis | Không test TTL/codec | Real Redis fixture |
| TIMEOUT thành EMPTY | Dữ liệu sai | Error-path |
| Evict lệch key với read | Stale value | Read-update-read |
| Chỉ update entity cache | Query page stale | Membership/count |
| TTL thay revoke | ALLOW cũ | Policy epoch/authority |
| L1 tưởng Redis đồng bộ | Pod B stale | Multi-pod |
| Chỉ đo hit rate | HIT sai vẫn cao | Security assertions |

## 35. Checklist trước khi duyệt PR

1. Đã có logical identity và cached representation contract?
2. Tenant đến từ verified auth, không chỉ header/URL?
3. Visibility bao đủ role/principal/ACL/owner?
4. Authorization/audit chạy cả HIT?
5. Revoke/permission epoch có SLA và tests?
6. Key có đủ filters, sort, page, cursor, locale, currency?
7. SET và ordered list được canonical đúng?
8. Null/default/empty/Unicode/delimiter đã test?
9. Key immutable, deterministic, versioned?
10. Redis serializer/prefix ổn định cross-pod?
11. Không raw PII/secrets trong keys/logs/metrics?
12. Spring proxy và CacheManager thật được test?
13. `@Cacheable`/`@CachePut`/`@CacheEvict` dùng chung key contract?
14. NOT_FOUND/FORBIDDEN/TIMEOUT tách?
15. Query result membership/order/count được invalidated?
16. Stale loader/sourceVersion/queryRevision/policyEpoch được test?
17. Redis errors và origin concurrency có budget?
18. CDN cache variant/private/no-store test xong?
19. CI có cross-tenant/revoke/same-role-different-ACL gates?
20. Có rollback/bypass khi phát hiện collision?

## 36. Bài tập tình huống tổng hợp

Một SaaS có 12 Spring Boot pods, Caffeine L1, Redis L2 và PostgreSQL. Product ID chỉ duy nhất trong tenant. Quyền xem product phụ thuộc role, team và ownership.

```http
GET /tenants/{tenantId}/catalog/search
  ?category=keyboard&brand=A&brand=B
  &minPrice=100000&maxPrice=3000000
  &sort=price_asc&page=0&size=20
  &locale=vi-VN&currency=VND
```

Developer tạo phản ví dụ:

```java
@Cacheable(
    cacheNames = "catalogSearch",
    key = "#p0.category() + ':' + #p0.page()")
public SearchResult search(SearchInput input) {
    authorization.requireRead(input.tenantId());
    return repository.search(input);
}
```

`SearchInput` trên đây giả định nhận tenant từ client, **không phải model an toàn AuthorizedScope**. Nhóm phát triển còn:

- Chỉ test hai requests giống nhau ở t1.
- Không test MEMBER sau ADMIN warm.
- Redis key là raw URL.
- Sau update price chỉ evict `productById`.
- FORBIDDEN và NOT_FOUND chung negative marker.
- Redis timeout đếm MISS và trả `null`.
- CDN `public` cho `/me/orders`.
- ALLOW TTL 30 phút dù revoke yêu cầu ngay.
- Loader v41 đến muộn vẫn SET sau v42.
- CI chỉ đo hit rate.

### 36.1. Câu hỏi

1. Key category+page bỏ sót tối thiểu mười thành phần nào?
2. Nêu ba collision có thể leak/trả sai.
3. Nêu ba raw URL tương đương nhưng làm fragmentation.
4. Vì sao không tin tenantId do client truyền?
5. Hai tenants cùng product ID có share key không?
6. Hai MEMBER cùng role nhưng ACL khác có share privileged DTO không?
7. Khi nào common tenant projection có thể reuse?
8. Vì sao auth trong body `@Cacheable` nguy hiểm?
9. Thiết kế đúng boundary auth→scope→key→reader ra sao?
10. Test ADMIN warm rồi MEMBER không có quyền nên assert gì?
11. Test revoke-on-HIT nên assert gì?
12. `policyEpoch`/`sourceVersion`/`queryRevision` khác nhau thế nào?
13. Vì sao brand=A,B tương đương B,A nếu SET?
14. Vì sao sort priorities không được reorder?
15. Nêu delimiter collision.
16. USD/VND ngoài key inequality cần test gì?
17. Query IDs/count/facets có thể tiết lộ membership?
18. Vì sao entity cache update không tự sửa query page?
19. Mutable List trong key gây lỗi gì?
20. Test Spring proxy cần gì?
21. Self-invocation ảnh hưởng annotation thế nào?
22. Redis integration thêm gì so với Map mock?
23. Read key tenant:SKU nhưng evict chỉ SKU gây gì?
24. NOT_FOUND/FORBIDDEN/TIMEOUT có cùng semantics?
25. Redis TIMEOUT ghi ERROR hay MISS?
26. Loader v41 sau v42 ép thứ tự và assert thế nào?
27. Nếu v42 entry bị evict trước A PUT v41, cần gì?
28. CDN public /me/orders test hai accounts thế nào?
29. Đề xuất năm metamorphic properties.
30. Source count đúng nhưng response sai tenant có PASS không?
31. Hit rate 90% chứng minh cache an toàn không?
32. Nêu ba CI security gates.
33. Revoke tức thì có dùng TTL ALLOW 30s đơn thuần được không?
34. Redis outage có được serve stale ALLOW vô hạn?
35. Key schema v4 rollout cần migration/rollback tests gì?

### 36.2. Gợi ý đáp án

1. Tenant, visibility/principal/ACL, permission epoch, brand, price bounds, sort, size, locale, currency, schema/query revision.
2. T1/T2 cùng category/page; ADMIN/MEMBER khác view; sort asc/desc cùng page.
3. Đảo query-param order, explicit defaults, đổi brand SET order.
4. Client có thể thay URL/header; auth trước lookup.
5. Không với tenant-scoped data.
6. Không, resource ACL có thể khác.
7. Khi value thực sự giống nhau và caller được auth mỗi request.
8. Cache HIT có thể skip method body.
9. UseCase authorize → verified scope → KeyFactory → Spring cachedReader → repository.
10. Không trả field A-only, DENY khi thiếu quyền.
11. Revoke rồi request phải DENY dù cache vẫn có entry.
12. Version quyền, content version, query membership/order/count revision.
13. SET không có thứ tự.
14. Sort order làm đổi ranking/result.
15. `("a:b","c")` vs `("a","b:c")` nối colon.
16. Currency conversion, minor units, source query, rounding, payload.
17. Có; IDs/count/facets có thể tiết lộ tập kín.
18. Query membership/order/count độc lập entity detail.
19. Hash/equality có thể đổi sau PUT.
20. Spring context, `@EnableCaching`, bean proxy, verify source calls.
21. `this.method()` có thể bypass proxy interceptor.
22. Real TTL/codec/errors/namespace/multi-instance.
23. Evict sai key, stale.
24. Không; FORBIDDEN thuộc quyền, TIMEOUT là hạ tầng.
25. ERROR.
26. Latch giữ A sau read v41, commit v42, release A, assert không serve v41.
27. Durable watermark/tombstone/generation hoặc authoritative barrier.
28. A warm CDN, B cùng URL không được nhận A body.
29. Reorder SET equals; duplicate equals; khác tenant/visibility/epoch khác key; khác sort/page khác key.
30. FAIL nghiêm trọng.
31. Không, hit rate không đo correctness/security.
32. Cross-tenant same ID, revoke-on-HIT, same-role different ACL.
33. Không nếu chỉ TTL, cần giao thức revoke đáp ứng SLA.
34. Không; fail-safe theo security policy.
35. Golden bytes, namespace v3/v4, decode old/new, TTL/invalidation và bypass/rollback không hồi sinh view cũ.

## Ghi nhớ

**Kiểm thử cache key là kiểm thử ngữ nghĩa, quyền truy cập và tính mới**, không chỉ số lần HIT. Hai yêu cầu chỉ được dùng chung entry khi chúng có cùng **verified tenant, visibility scope, parameter semantics và freshness contract**. Canonicalization giúp các filter tương đương tạo HIT; thiếu tenant, ACL, sort, page, currency hoặc version có thể gây **collision và rò rỉ dữ liệu**. Hãy warm cache rồi thử **khác tenant cùng ID, khác role, cùng role khác ACL, revoke sau HIT** và kiểm tra authorization chạy mỗi request. Unit tests cần đi cùng Spring proxy integration, Redis TTL/codec, multi-pod invalidation, HTTP/CDN variants và stale-loader race. Đo source loads, HIT/MISS/ERROR/STALE, auth calls, invalidation lag và version rejection; **HIT nhanh nhưng sai quyền luôn là thất bại**.


