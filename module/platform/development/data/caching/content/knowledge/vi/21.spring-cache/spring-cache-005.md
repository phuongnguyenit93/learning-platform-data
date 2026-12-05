# Dùng @CacheEvict để xóa mục hoặc toàn vùng cache

> **Module:** DATA_CACHING · **Chương:** Spring Cache
>
> Khi một bản ghi ở database được cập nhật, bản sao trong cache có thể không còn phù hợp để phục vụ người đọc. Spring Cache cung cấp annotation `@CacheEvict` để **loại một entry theo key** hoặc **xóa tất cả entry của một cache name**. Cú pháp ngắn nhưng tính đúng đắn phụ thuộc vào nhiều yếu tố: đường tạo key ở `@Cacheable`, thời điểm DB commit, cách Spring proxy chặn lời gọi, loại `CacheManager`, số lượng JVM và những reader đang nạp dữ liệu đồng thời. Bài học đi từ cách dùng cơ bản đến những tình huống thực tế với Caffeine, Redis, invalidation, TTL, cache stampede và đo lường.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt `@CacheEvict(key=...)` xóa **một entry** và `@CacheEvict(allEntries=true)` xóa **toàn bộ entry của vùng cache**.
2. Dùng đúng `cacheNames`/`value`, `key`, `condition`, `beforeInvocation`, `cacheManager`, `cacheResolver` và biết khi nào cần `@Caching`.
3. Thiết kế key của `@Cacheable` và `@CacheEvict` **trùng nhau về ngữ nghĩa, kiểu và serialization**, kể cả tenant, locale và projection.
4. Giải thích cơ chế proxy/AOP, self-invocation và vì sao gọi method trong cùng bean có thể khiến annotation không chạy.
5. Phân tích invalidation **sau DB commit**, exception/rollback, sự cố xóa cache và race giữa loader chậm với writer.
6. Phân biệt xóa trong Caffeine local, Redis dùng chung và Caffeine L1 + Redis L2 trên nhiều pod.
7. Biết khi nào xóa toàn vùng gây hàng loạt cache miss, DB overload hoặc mất khả năng quan sát; cân nhắc epoch/versioned key.
8. Xây ví dụ Java/Spring, kiểm thử tích hợp thật qua proxy và đo hit/miss, eviction, latency, source QPS, commit-to-visible.

**Câu hỏi trung tâm:** Khi source thay đổi, chính xác **entry nào không còn hợp lệ**, **xóa vào lúc nào**, và **làm sao kiểm tra các đường đọc không tiếp tục trả bản cũ quá giới hạn cho phép?**

## 2. Nhắc lại cache-aside và vai trò của eviction

Với mô hình cache-aside, ứng dụng hỏi cache trước, miss thì đọc DB/API nguồn và lưu kết quả. `@Cacheable` thực hiện pattern này ở ranh giới Spring method call, còn `@CacheEvict` khiến entry có thể được nạp lại ở lần đọc sau.

~~~mermaid
flowchart TD
    A["Client GET card 982"] --> B["CachedProductReader qua Spring proxy"]
    B --> C{"Cache key có entry?"}
    C -->|Hit| D["Trả value đã cache"]
    C -->|Miss| E["Repository đọc DB"]
    E --> F["Cache value nếu hợp lệ"]
    F --> D
    W["Admin UPDATE card 982"] --> X["DB commit"]
    X --> Y["@CacheEvict đúng key sau commit"]
    Y --> Z["Lần GET sau sẽ miss và nạp lại"]
~~~

Ba khái niệm phải tách:

| Khái niệm | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Eviction/invalidation chủ động** | Khi biết value không còn hợp lệ, bỏ cache nào? | `@CacheEvict` xóa `productCard:tenant42:id982` |
| **Expiration/TTL** | Một entry được giữ tối đa bao lâu theo policy? | Caffeine `expireAfterWrite(60s)`, Redis TTL |
| **Capacity eviction** | Khi hết dung lượng, entry nào bị đuổi? | Caffeine `maximumSize`, Redis `maxmemory-policy` |

`@CacheEvict` chỉ **làm mất hiệu lực bản cache**. Nó không thực hiện `DELETE` đối với DB, không khôi phục transaction đã commit và không tự gửi thông báo tới mọi JVM khác.

### 2.1. Không phải mọi thứ bị xóa đều là lỗi

Khi `@CacheEvict` hoạt động đúng, lần GET kế tiếp có thể **miss nhiều hơn** và đi nguồn. Đây là cái giá có chủ đích để tránh giá trị cũ. Một hệ thống tốt phải đo cả **freshness** và **nguồn QPS**: xóa quá ít làm stale, xóa quá rộng làm DB overload.

## 3. Cú pháp @CacheEvict và ý nghĩa các thuộc tính

~~~java
@CacheEvict(cacheNames = "productCards", key = "#p0")
public void invalidateOne(ProductKey key) {
    // Method body chạy theo giao thức ứng dụng.
}
~~~

| Thuộc tính | Ý nghĩa | Lưu ý |
| --- | --- | --- |
| `cacheNames` hoặc `value` | Chọn một hoặc nhiều cache name | Là **tên vùng cache**, không phải Redis key literal |
| `key` | Biểu thức Spring SpEL xác định entry cần xóa | Phải khớp cách tạo key của reader |
| `keyGenerator` | Bean tạo key khi không chỉ định SpEL `key` | Không kết hợp `key` và `keyGenerator` trong cùng operation |
| `allEntries` | `true` để xóa mọi entry thuộc cache name | Không chỉ một key; không đi cùng `key` để chọn lọc |
| `beforeInvocation` | `false` mặc định: evict sau method thành công; `true`: trước khi method chạy | Thay đổi ứng xử khi method ném exception |
| `condition` | SpEL quyết định có thực hiện eviction không | Một điều kiện sai có thể giữ stale; tránh nhầm với `unless` |
| `cacheManager` | Chọn cache manager cụ thể theo bean name | Hữu ích khi có Caffeine và Redis cùng ứng dụng |
| `cacheResolver` | Bean quyết định cache instance động theo invocation | Không khai báo cùng `cacheManager` cho cùng operation |

**Phân biệt:** `@CacheEvict` không có ý nghĩa tương đương `@CachePut`. `@CachePut` có thể đưa kết quả method vào cache; `@CacheEvict` xóa mapping, khiến request sau đọc nguồn nếu không có tầng cache khác trả hit.

### 3.1. Mặc định thực thi sau lời gọi thành công

~~~java
@CacheEvict(cacheNames = "productCards", key = "#p0")
public void update(ProductKey key) {
    repository.update(key);
}
~~~

Với `beforeInvocation=false`, interceptor caching thông thường thực hiện eviction **sau khi target method hoàn thành bình thường**. Nếu method ném exception, eviction sau invocation thường **không xảy ra**. Điều đó không tự có nghĩa DB đã rollback: nếu DB đã commit rồi một exception khác xuất hiện, cache cũ có thể còn lại. Mốc thực tế phải là **DB commit**, không chỉ “method đã return”.

### 3.2. Vùng cache là gì?

Nếu `cacheNames="productCards"`, một cache manager có thể quản lý một cache instance tên này:

~~~text
productCards
  key=tenant:42:id:982:locale:vi -> Card rev 7
  key=tenant:42:id:983:locale:vi -> Card rev 11
  key=tenant:84:id:982:locale:en -> Card rev 4
~~~

Evict một key chỉ loại một mapping. `allEntries=true` xóa **mọi mapping trong vùng `productCards` do cache manager đã chọn quản lý**, bao gồm các tenant nếu chúng dùng chung cache name. Không tự hiểu `allEntries` là “tất cả entry của tenant đang gọi”.

## 4. Xóa một mục theo key: ví dụ đọc và ghi đầy đủ

Để `@CacheEvict` thực sự xóa entry mà `@Cacheable` đã lưu, cả hai annotation phải chỉ đến **cùng cache name, cùng key và cùng cache manager**.

### 4.1. Model key và value

~~~java
// ProductKey.java - Java 17
public record ProductKey(
        long tenantId,
        long productId,
        String locale
) {}

// ProductCard.java
public record ProductCard(
        long tenantId,
        long productId,
        String locale,
        long revision,
        String title
) {}
~~~

Nếu cùng product ID xuất hiện ở nhiều tenant, cache key phải có `tenantId`. Nếu card khác theo locale, phải có `locale`. Key record nên bất biến; value cũng nên là DTO bất biến để caller không sửa reference đang được cache.

### 4.2. Repository và service đọc

~~~java
// ProductRepository.java
import java.util.Optional;

public interface ProductRepository {
    // Optional.empty() chỉ khi nguồn xác nhận không có product.
    // Lỗi DB phải throw, không được giả NotFound.
    Optional<ProductCard> findFromPrimary(ProductKey key);

    // Việc update chạy trong transaction của caller/service.
    ProductCard updateTitle(ProductKey key, String newTitle);
}
~~~

~~~java
// CachedProductReader.java
import org.springframework.cache.annotation.Cacheable;
import org.springframework.stereotype.Service;

@Service
public class CachedProductReader {
    private final ProductRepository repository;

    public CachedProductReader(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheNames = "productCards",
        key = "#p0.tenantId() + ':' + #p0.productId() + ':' + #p0.locale()",
        unless = "#result == null"
    )
    public ProductCard read(ProductKey key) {
        // Caller phải xác thực + kiểm tra quyền trước cache proxy.
        return repository.findFromPrimary(key).orElse(null);
    }
}
~~~

Ở đây `unless="#result == null"` chỉ là ví dụ tránh lưu một kết quả null như NotFound. Tùy phiên bản/`CacheManager`, Spring có thể dùng adapter null-value sentinel; **không** được suy Caffeine native lưu được null hoặc mọi nhà cung cấp tự bỏ null. Với production, kiểm thử chính sách negative cache và error mapping theo provider thực.

### 4.3. Tách transaction writer thành bean riêng

~~~java
// ProductTxWriter.java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class ProductTxWriter {
    private final ProductRepository repository;

    public ProductTxWriter(ProductRepository repository) {
        this.repository = repository;
    }

    @Transactional
    public ProductCard rename(ProductKey key, String newTitle) {
        return repository.updateTitle(key, newTitle);
    }
}
~~~

~~~java
// ProductMutationService.java
import org.springframework.cache.annotation.CacheEvict;
import org.springframework.stereotype.Service;

@Service
public class ProductMutationService {
    private final ProductTxWriter writer;

    public ProductMutationService(ProductTxWriter writer) {
        this.writer = writer;
    }

    @CacheEvict(
        cacheNames = "productCards",
        key = "#p0.tenantId() + ':' + #p0.productId() + ':' + #p0.locale()"
    )
    public ProductCard rename(ProductKey key, String newTitle) {
        // Gọi bean khác qua proxy transaction;
        // transaction của writer hoàn tất trước khi facade return.
        return writer.rename(key, newTitle);
    }
}
~~~

Điểm quan trọng của ví dụ: `CachedProductReader`, `ProductTxWriter`, `ProductMutationService` là **những bean riêng**, public method được caller gọi qua Spring proxy phù hợp. `ProductTxWriter.rename` hoàn tất transaction (bao gồm commit) trước khi façade `rename` trả về bình thường; khi đó mặc định `@CacheEvict` có thể xóa key. Đây không phải giao thức bền vững: process vẫn có thể crash sau commit trước eviction và việc xóa ở Redis có thể lỗi. Phần transaction/outbox bên dưới xử lý giới hạn đó.

### 4.4. Hai câu lệnh tạo cùng key

~~~text
Reader:
  cacheNames="productCards"
  key="#p0.tenantId() + ':' + #p0.productId() + ':' + #p0.locale()"

Writer:
  cacheNames="productCards"
  key="#p0.tenantId() + ':' + #p0.productId() + ':' + #p0.locale()"

Input ProductKey(42, 982, "vi")
=> key "42:982:vi" ở cả hai nơi
~~~

Nếu writer chỉ dùng `productId` hoặc thứ tự tham số khác mà vẫn giữ `#p0`, annotation có thể xóa **một key khác** và entry cũ tiếp tục sống. Một hệ thống lớn nên tập trung key format ở một helper/`KeyGenerator`, đặt quy tắc rõ và test cùng key ở cả hai đường.

## 5. Xóa toàn vùng bằng allEntries=true

Khi một sự kiện làm **toàn bộ nội dung cache name** không còn hợp lệ, có thể dùng `allEntries=true`:

~~~java
@CacheEvict(cacheNames = "catalogSummary", allEntries = true)
public void publishNewCatalogEdition() {
    catalogRepository.publishAndCommitNewEdition();
}
~~~

Trong ví dụ, method repository được giả định hoàn tất commit khi trả về; nếu method chạy trong transaction bên ngoài chưa commit, thời điểm cache clear có thể không phải sau commit. **Đừng sử dụng** annotation này chỉ vì không biết key cần xóa.

### 5.1. allEntries chỉ xóa vùng đã chọn, không xóa mọi cache của ứng dụng

~~~text
CacheManager
  productCards:
    K1, K2, K3
  catalogSummary:
    S1, S2
  countryCodes:
    C1

@CacheEvict(cacheNames="catalogSummary", allEntries=true)
=> catalogSummary rỗng.
=> productCards và countryCodes vẫn giữ entry.
~~~

Nếu nhiều cache names được chỉ định, hoạt động sẽ áp cho các vùng đó theo provider được chọn. Không có một transaction đa vùng cache được bảo đảm chỉ nhờ một annotation.

### 5.2. Không dùng key để thu hẹp allEntries

~~~java
// Đúng: xóa toàn vùng.
@CacheEvict(cacheNames = "catalogSummary", allEntries = true)
public void clearSummaries() {}

// Đúng: xóa một entry theo key.
@CacheEvict(cacheNames = "catalogSummary", key = "#p0")
public void clearSummary(String key) {}
~~~

`allEntries=true` không có nghĩa “xóa tất cả entry có key bắt đầu bằng tenant 42”. Thuộc tính `key` không phải bộ lọc cho clear toàn vùng; trong Spring Cache không nên kết hợp `allEntries=true` với `key` để mong quét prefix. Nếu cần xóa **một tập thuộc tenant**, xem giải pháp chọn lọc, group epoch/namespace hoặc thiết kế cache names tách biệt theo phạm vi.

### 5.3. Dùng @Caching khi các vùng có key khác nhau

~~~java
import org.springframework.cache.annotation.Caching;
import org.springframework.cache.annotation.CacheEvict;

@Caching(evict = {
    @CacheEvict(
        cacheNames = "productCards",
        key = "#p0.tenantId() + ':' + #p0.productId() + ':' + #p0.locale()"
    ),
    @CacheEvict(
        cacheNames = "tenantCatalogSummary",
        key = "#p0.tenantId()"
    )
})
public void onProductChanged(ProductKey key) {
    // Xóa card cụ thể và summary của tenant.
}
~~~

Một thay đổi product có thể ảnh hưởng cả card theo ID và summary tổng hợp theo tenant. Hai vùng dùng key khác nhau nên một `@CacheEvict(cacheNames={"productCards","tenantCatalogSummary"}, key="#p0")` không nhất thiết xóa đúng cả hai. `@Caching(evict={...})` cho phép khai báo từng quy tắc; nhưng không làm các eviction **atomic cùng DB commit** hay các cache provider.

## 6. Key phải khớp tuyệt đối giữa đường đọc và đường xóa

Một annotation `@CacheEvict` có thể thực thi bình thường nhưng xóa **sai entry** vì SpEL hoặc key generator khác reader. Đây là lỗi nguy hiểm: không báo exception, cache cũ vẫn hit, và bug chỉ tự hết khi TTL trôi qua.

### 6.1. Default key khi không chỉ định key

Theo cơ chế `SimpleKeyGenerator` mặc định của Spring Cache, ý tưởng là:

| Tham số của lời gọi method | Key mặc định khái quát |
| --- | --- |
| Không có tham số | `SimpleKey.EMPTY` |
| Một tham số không null | Chính argument đó |
| Nhiều tham số | Một `SimpleKey` chứa các argument |

Ví dụ:

~~~java
// Reader có đúng một tham số ProductKey.
@Cacheable(cacheNames = "productCards")
public ProductCard read(ProductKey key) { /* ... */ }

// Writer có ProductKey và title: dùng default key sẽ khác reader.
@CacheEvict(cacheNames = "productCards")
public void rename(ProductKey key, String title) { /* ... */ }
~~~

Đường đọc dùng `ProductKey`, đường xóa mặc định có thể dùng `SimpleKey(ProductKey, String)`. Kết quả: cache vẫn chứa card cũ. Phải chỉ định cùng `key` hoặc cùng `KeyGenerator` đã kiểm tra.

### 6.2. Dùng SpEL trên vị trí tham số cho ổn định

~~~java
@Cacheable(
    cacheNames = "productCards",
    key = "#p0.tenantId() + ':' + #p0.productId() + ':' + #p0.locale()"
)
public ProductCard read(ProductKey key) { /* ... */ }

@CacheEvict(
    cacheNames = "productCards",
    key = "#p0.tenantId() + ':' + #p0.productId() + ':' + #p0.locale()"
)
public void rename(ProductKey key, String title) { /* ... */ }
~~~

`#p0` hoặc `#a0` tham chiếu argument đầu tiên; cách này tránh phụ thuộc thông tin tên tham số có được compile giữ lại không. `#root.args[0]` cũng là một dạng truy cập argument. Ngược lại, `#key` chỉ hợp lệ khi Spring biết tên tham số là `key` theo cấu hình có metadata thích hợp.

Trong ứng dụng thật, key cần thêm đủ chiều ảnh hưởng value: currency, projection, visibility, data schema version, tenant. Nếu cached value khác nhau theo principal, đừng cache một giá trị chung mà bỏ qua authorization.

### 6.3. Tạo key ở helper dùng chung

Thay vì copy chuỗi SpEL dài tại nhiều nơi:

~~~java
// ProductCacheKeys.java
public final class ProductCacheKeys {
    private ProductCacheKeys() {}

    public static String card(ProductKey key) {
        return "card:v3:tenant:" + key.tenantId()
                + ":id:" + key.productId()
                + ":locale:" + key.locale();
    }
}
~~~

~~~java
@Cacheable(
    cacheNames = "productCards",
    key = "T(com.example.cache.ProductCacheKeys).card(#p0)"
)
public ProductCard read(ProductKey key) { /* ... */ }

@CacheEvict(
    cacheNames = "productCards",
    key = "T(com.example.cache.ProductCacheKeys).card(#p0)"
)
public void rename(ProductKey key, String title) { /* ... */ }
~~~

`com.example.cache.ProductCacheKeys` là **package minh họa**; phải thay bằng package thực tế và viết code ở vị trí tương ứng. Điểm chính là một hàm key chung được áp cho reader/writer và có test độc lập, không phải SpEL literal cố định.

### 6.4. KeyGenerator tùy biến khi có nhiều method

~~~java
// ProductCardKeyGenerator.java
import java.lang.reflect.Method;
import org.springframework.cache.interceptor.KeyGenerator;

public final class ProductCardKeyGenerator implements KeyGenerator {
    @Override
    public Object generate(Object target, Method method, Object... params) {
        if (params.length == 0 || !(params[0] instanceof ProductKey key)) {
            throw new IllegalArgumentException("Expected ProductKey at p0");
        }
        return ProductCacheKeys.card(key);
    }
}
~~~

Đăng ký bean tên `productCardKeyGenerator` và dùng:

~~~java
@Cacheable(
    cacheNames = "productCards",
    keyGenerator = "productCardKeyGenerator"
)
public ProductCard read(ProductKey key) { /* ... */ }

@CacheEvict(
    cacheNames = "productCards",
    keyGenerator = "productCardKeyGenerator"
)
public void rename(ProductKey key, String title) { /* ... */ }
~~~

Nếu method writer có tham số đầu tiên khác hoặc method reader nhận một DTO dạng khác, `KeyGenerator` trên sẽ cố ý fail; thay vì âm thầm xóa sai. **Không khai báo cùng lúc `key` và `keyGenerator`** trên một cache operation.

### 6.5. Cùng key logic nhưng khác provider vẫn chưa chắc cùng entry

Caffeine có thể dùng record key với `equals/hashCode`; Redis CacheManager có thể encode key thành chuỗi qua conversion/serialization. Phải xác minh cùng cache manager, cache name, key type và key prefix. Một eviction hướng tới Caffeine không tự xóa key Redis cùng tên, và ngược lại.

## 7. beforeInvocation và condition: thời điểm và điều kiện xóa

### 7.1. beforeInvocation=false — mặc định

~~~java
@CacheEvict(
    cacheNames = "productCards",
    key = "#p0",
    beforeInvocation = false
)
public void performUpdate(String key) {
    repository.update(key);
}
~~~

Với lời gọi qua proxy, eviction xảy ra **sau khi method trả về bình thường**. Nếu `repository.update` ném exception, annotation thường không xóa entry. Đây là lựa chọn thường gặp khi muốn chỉ xóa sau một thao tác cập nhật thành công; nhưng nếu transaction thật **chưa commit** ở thời điểm method trả về thì vẫn có cửa sổ race.

### 7.2. beforeInvocation=true — xóa trước khi method chạy

~~~java
@CacheEvict(
    cacheNames = "productCards",
    key = "#p0",
    beforeInvocation = true
)
public void performUpdate(String key) {
    repository.update(key);
}
~~~

Eviction được yêu cầu **trước target method**, kể cả method sau đó ném exception. Điều này có thể tạo miss dư thừa khi UPDATE thất bại, hoặc cho phép reader nạp **snapshot cũ trước commit** rồi lưu lại cache. Vì vậy `beforeInvocation=true` **không phải cách sửa vấn đề stale** và không phải mặc định nên dùng cho update DB.

Nó có thể phù hợp cho một số thao tác yêu cầu clear cache **dù thân method sau đó thành công hay thất bại**, nhưng phải chứng minh rằng xóa sớm không làm vi phạm dữ liệu và source QPS.

### 7.3. condition chọn có xóa hay không

~~~java
@CacheEvict(
    cacheNames = "catalogOverview",
    allEntries = true,
    condition = "#p0"
)
public void publishIfChanged(boolean changed) {
    // Giả định changed đã được kiểm tra đáng tin trước method.
}
~~~

Chỉ khi điều kiện được đánh giá true mới có eviction. Nếu `changed=false` nhưng method thực tế vẫn đổi dữ liệu, cache sẽ cũ. Đừng dùng condition chỉ để tối ưu vài lệnh cache khi không chắc ý nghĩa nghiệp vụ.

**Khác biệt quan trọng:** `unless` là khái niệm phổ biến ở `@Cacheable`/`@CachePut` để kiểm tra kết quả sau method; `@CacheEvict` dùng `condition` và `beforeInvocation`, không có cách “unless” tương đương để luôn xét result tùy ý. Với logic eviction phụ thuộc **kết quả đã commit**, có thể thực hiện điều kiện trong service/after-commit event hoặc dùng thiết kế rõ ràng khác.

### 7.4. Bảng tình huống với exception

| Cấu hình | Method thành công | Method ném exception |
| --- | --- | --- |
| Mặc định `beforeInvocation=false` | Xóa sau khi method hoàn thành bình thường | Thông thường không xóa |
| `beforeInvocation=true` | Xóa trước khi gọi method | Vẫn đã xóa trước khi exception xảy ra |
| `condition=false` | Không xóa | Không xóa |
| `condition=true` | Theo thời điểm `beforeInvocation` | Theo thời điểm `beforeInvocation` |

Đây là semantics ở **interceptor cache method call**; nó không tự phản ánh DB transaction rollback/commit ở một lớp khác, cũng không có tính nguyên tử giữa xóa nhiều cache names.

## 8. Transaction: “method return” không phải lúc nào cũng là “DB đã commit”

Hai nhóm interceptor thường tồn tại trong một Spring service:

- Spring Transaction: bắt đầu transaction, commit/rollback tại ranh giới `@Transactional`.
- Spring Cache: đọc/ghi/xóa cache tại ranh giới `@Cacheable`/`@CachePut`/`@CacheEvict`.

Nếu cả hai annotation nằm cùng method, **thứ tự advice/interceptor** quyết định thời điểm eviction so với transaction commit. Không tự suy chỉ vì có `@Transactional` và `@CacheEvict` thì “xóa luôn sau commit”. Cần kiểm chứng thứ tự thực trong cấu hình framework, hoặc thiết kế tách transaction boundary rõ ràng.

### 8.1. Race khi xóa trước commit

~~~mermaid
sequenceDiagram
    participant W as Writer
    participant D as DB primary
    participant C as Cache
    participant R as Reader
    W->>D: BEGIN; UPDATE rev 8 (chưa commit)
    W->>C: evict key (xảy ra quá sớm)
    R->>C: GET key
    C-->>R: miss
    R->>D: SELECT trong transaction khác
    D-->>R: rev 7 vẫn đã commit
    R->>C: PUT rev 7
    W->>D: COMMIT rev 8
    Note over C,D: DB rev 8 nhưng cache giữ rev 7
~~~

Khi commit xong nhưng không có thêm lần invalidate, cache có thể tiếp tục giữ revision cũ đến TTL. `beforeInvocation=true` còn làm cửa sổ này dễ xuất hiện hơn đối với thao tác ghi nguồn.

### 8.2. Xóa sau commit có ý nghĩa gì?

Một phương án là để write transaction nằm trong một bean riêng; bean façade có `@CacheEvict` chỉ return bình thường sau khi phương thức transactional ở bean kia đã commit (như mục 4). Phương án khác là đăng ký listener sau commit:

~~~java
// ProductChanged.java
public record ProductChanged(ProductKey key) {}
~~~

~~~java
// ProductCommandService.java
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class ProductCommandService {
    private final ProductRepository repository;
    private final ApplicationEventPublisher events;

    public ProductCommandService(
            ProductRepository repository,
            ApplicationEventPublisher events) {
        this.repository = repository;
        this.events = events;
    }

    @Transactional
    public void rename(ProductKey key, String newTitle) {
        repository.updateTitle(key, newTitle);
        events.publishEvent(new ProductChanged(key));
    }
}
~~~

~~~java
// ProductAfterCommitListener.java
import org.springframework.stereotype.Component;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

@Component
public class ProductAfterCommitListener {
    private final ProductCacheInvalidator invalidator;

    public ProductAfterCommitListener(ProductCacheInvalidator invalidator) {
        this.invalidator = invalidator;
    }

    @TransactionalEventListener(
        phase = TransactionPhase.AFTER_COMMIT
    )
    public void onProductChanged(ProductChanged event) {
        invalidator.evictCard(event.key());
    }
}
~~~

~~~java
// ProductCacheInvalidator.java
import org.springframework.cache.annotation.CacheEvict;
import org.springframework.stereotype.Service;

@Service
public class ProductCacheInvalidator {
    @CacheEvict(
        cacheNames = "productCards",
        key = "#p0.tenantId() + ':' + #p0.productId() + ':' + #p0.locale()"
    )
    public void evictCard(ProductKey key) {
        // Xóa xảy ra qua cache proxy khi listener gọi bean này.
    }
}
~~~

Luồng này giả định có Spring transaction đang hoạt động tại lúc `publishEvent`. Theo cấu hình mặc định, `@TransactionalEventListener` không tự chạy cho một event phát ngoài transaction nếu không bật fallback. Listener được gọi theo pha `AFTER_COMMIT`, còn thao tác `@CacheEvict` xảy ra qua **proxy ở bean khác**.

**Giới hạn:** Event Spring trong process không tự bền vững. Process crash sau DB commit nhưng trước listener làm xong có thể khiến cache chưa bị xóa. Một listener ném exception cũng không thể “undo” commit DB đã xong. Với yêu cầu invalidation đáng tin qua crash, cần **transactional outbox**, retry/consumer checkpoint hoặc reconciliation, bên cạnh TTL/hard stale age.

### 8.3. Transaction-aware CacheManager giúp đến đâu?

Một số Spring cache configurations hỗ trợ **transaction-aware cache decoration**, trì hoãn những `put/evict/clear` phù hợp cho đến sau successful transaction commit. Điều này hữu ích khi operation nằm bên trong transaction và manager hỗ trợ đúng cơ chế.

Tuy nhiên không được mặc định mọi `CacheManager` hay mọi operation đều tự transaction-aware. Cần kiểm tra việc bọc manager, khả năng trì hoãn, các thao tác không được hoãn, lỗi sau commit và tác động khi transaction không tồn tại. **Cache manager transaction-aware không làm Redis/Caffeine tham gia DB transaction theo nghĩa atomic two-phase commit.**

### 8.4. Nếu cache xóa thất bại sau commit thì sao?

~~~text
DB COMMIT rev 8: OK
Redis cache eviction: timeout
Caller nhận response: tùy API contract
Cache vẫn có thể chứa rev 7
~~~

Không được báo “DB transaction đã rollback” nếu thực tế commit đã thành công. Thiết kế cần phân biệt **business write outcome** và **cache invalidation outcome**, có metric, retry/outbox và khi cần đánh dấu pending reconciliation. Nếu phương án chọn fail request vì không bảo đảm freshness, cần cân nhắc rằng caller retry operation nghiệp vụ có thể gây side effect lặp.

## 9. Spring proxy và self-invocation: annotation có thể không hề được chạy

Spring Cache thường hoạt động thông qua **AOP proxy**. Caller phải đi qua proxy được Spring quản lý. Đây là một lỗi phổ biến:

~~~java
@Service
public class ProductService {
    @Cacheable(cacheNames = "productCards", key = "#p0")
    public ProductCard read(String key) {
        return loadFromDatabase(key);
    }

    public void rename(String key, String title) {
        updateDatabase(key, title);
        evict(key); // Gọi trực tiếp method cùng object.
    }

    @CacheEvict(cacheNames = "productCards", key = "#p0")
    public void evict(String key) {}
}
~~~

Khi `rename` gọi `this.evict(key)` (hoặc `evict(key)` ngầm định), lời gọi **không đi qua proxy** ở chế độ proxy caching thông dụng, nên annotation không thực hiện eviction. Không nhất thiết có log lỗi; entry cũ vẫn hit.

### 9.1. Cách xử lý

- Tách `ProductCacheInvalidator` thành bean riêng và gọi qua bean do Spring inject.
- Hoặc truy cập `CacheManager`/`Cache` trực tiếp để `evict(key)` tại điểm đã xác định phù hợp.
- Kiểm tra method visibility và cách bean được khởi tạo/quản lý; không dùng `new ProductService()` bên ngoài Spring rồi kỳ vọng có AOP.
- Có thể dùng cách cấu hình AOP khác (như AspectJ weaving) khi môi trường yêu cầu, nhưng không lấy đó làm mặc định để che một thiết kế bean boundary chưa rõ.

### 9.2. @Cacheable cũng có rủi ro tự gọi

Nếu method có `@Cacheable` được gọi nội bộ cùng bean, caching advice cũng có thể bị bỏ qua, làm API đọc nguồn liên tục dù có cache. Vì vậy test phải bao gồm **đường gọi thật qua proxy**, không chỉ unit test gọi method trên object Java thường.

### 9.3. Authorization không được nằm chỉ trong body của @Cacheable

Khi cache hit, method body có thể **không được thực thi**. Nếu kiểm tra quyền truy cập chỉ nằm bên trong `CachedProductReader.read` thì request nhận hit có nguy cơ bỏ qua kiểm tra đó. Phân quyền phải được thực thi tại boundary được chạy cho mọi request, trước cache lookup; key cũng phải thể hiện tenant/visibility đúng ngữ nghĩa.

## 10. Caffeine CacheManager và ý nghĩa của việc xóa local

Ví dụ cấu hình một cache Caffeine trong Spring Boot:

~~~java
// LocalCacheConfig.java
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;
import org.springframework.cache.annotation.EnableCaching;
import org.springframework.cache.caffeine.CaffeineCacheManager;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
@EnableCaching
public class LocalCacheConfig {
    @Bean("localCacheManager")
    CaffeineCacheManager localCacheManager() {
        CaffeineCacheManager manager =
                new CaffeineCacheManager(
                        "productCards", "catalogSummary");
        manager.setCaffeine(Caffeine.newBuilder()
                .maximumSize(20_000)
                .expireAfterWrite(Duration.ofSeconds(60))
                .recordStats());
        return manager;
    }
}
~~~

~~~java
@CacheEvict(
    cacheManager = "localCacheManager",
    cacheNames = "productCards",
    key = "#p0"
)
public void invalidateLocalCard(String key) {}
~~~

Trong ví dụ này, mỗi JVM quản lý các cache instance local. `@CacheEvict` vào `localCacheManager` trên pod A **không xóa** cache trong pod B. `allEntries=true` cũng chỉ clear vùng cache tương ứng trong **cache manager của pod đang chạy operation**, không tự broadcast.

### 10.1. Thêm cacheNames không tạo một cache toàn cục

Nếu service có 30 replicas, có thể có 30 bản khác nhau của `productCards` trong heap. Hai pod có thể hit revision khác nhau. Với local cache:

~~~text
Pod A: productCards["42:982:vi"] = rev 8
Pod B: productCards["42:982:vi"] = rev 7
Pod C: productCards["42:982:vi"] = miss
DB:    product 982 revision 8
~~~

`@CacheEvict` ở A không buộc B và C hội tụ. Cần event invalidation đa pod, revision/epoch check hoặc hard TTL theo yêu cầu độ mới. Nếu event mất khi pod offline, chỉ reconnect listener không tự phát lại mọi thay đổi trước đó.

### 10.2. Hai vùng cache có thể cần TTL và capacity khác nhau

Config ở trên dùng **cùng builder** cho `productCards` và `catalogSummary`. Nhưng catalog summary có thể lớn và ít được truy cập, card có thể nhỏ và hot. Khi cần policy riêng, đăng ký từng `CaffeineCache` có builder riêng hoặc dùng các cache managers có tên và mapping rõ; không dùng cùng TTL/size máy móc cho mọi cache name.

### 10.3. Evict một key và clear vùng không đồng nghĩa giải phóng heap ngay tức thì

Caffeine quản lý entry, reference và maintenance trong JVM; GC chỉ thu hồi object khi không còn reference mạnh ở nơi khác. `@CacheEvict` xóa mapping khỏi vùng cache, nhưng không đồng nghĩa heap giảm tương ứng ngay tại millisecond đó. Theo dõi `estimatedSize`, heap usage và GC thay vì diễn giải một lệnh xóa như một lần giải phóng RAM tức thời.

## 11. Redis CacheManager và allEntries trên cache chia sẻ

Với Redis làm cache provider, `@CacheEvict` được chuyển thành thao tác xóa đối với vùng Redis cache do manager đó quản lý. Redis thường có key được prefix theo cache name (ví dụ `productCards::...`), nhưng prefix, serializer và cách clear phụ thuộc cấu hình.

~~~java
// RedisCacheConfig.java - minh họa Spring Data Redis
import java.time.Duration;
import org.springframework.cache.CacheManager;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.redis.cache.RedisCacheConfiguration;
import org.springframework.data.redis.cache.RedisCacheManager;
import org.springframework.data.redis.connection.RedisConnectionFactory;

@Configuration
public class RedisCacheConfig {
    @Bean("redisCacheManager")
    CacheManager redisCacheManager(
            RedisConnectionFactory connectionFactory) {
        RedisCacheConfiguration config =
                RedisCacheConfiguration.defaultCacheConfig()
                        .entryTtl(Duration.ofSeconds(90))
                        .disableCachingNullValues()
                        .computePrefixWith(name -> "app:v3:" + name + "::");

        return RedisCacheManager.builder(connectionFactory)
                .cacheDefaults(config)
                .build();
    }
}
~~~

~~~java
@CacheEvict(
    cacheManager = "redisCacheManager",
    cacheNames = "productCards",
    key = "#p0"
)
public void evictRedisCard(String key) {}

@CacheEvict(
    cacheManager = "redisCacheManager",
    cacheNames = "catalogSummary",
    allEntries = true
)
public void evictAllRedisSummaries() {}
~~~

Ở ví dụ, `computePrefixWith` đặt prefix namespace `app:v3:` cùng cache name. Phải kiểm tra key serializer, key conversion và prefix thực được ghi vào Redis; không được giả một string SpEL nhất định luôn bằng Redis key vật lý khi có `RedisCacheConfiguration` tùy chỉnh.

### 11.1. Clear Redis có thể là thao tác quét nhiều key

Với các phiên bản/cấu hình Spring Data Redis thông dụng, xóa toàn vùng có thể dùng phương thức khám phá key theo prefix/pattern rồi xóa, chẳng hạn chiến lược dựa trên `KEYS` hoặc `SCAN` qua `RedisCacheWriter`. Sự khác biệt rất quan trọng:

- `KEYS` trên keyspace lớn có thể gây **blocking và latency spike** ở Redis node.
- `SCAN` thường cho phép duyệt từng phần nhưng phải xử lý batch, duplicates và key mới được thêm trong khi quét.
- Redis Cluster có nhiều primary; cần xác minh cache writer/driver hỗ trợ clearing trên topology hiện tại, không giả quét một node là đủ toàn cụm.
- Toàn vùng cache có thể bị clear **không nguyên tử**: reader/writer khác có thể thêm key trong lúc đang quét.

Không nên gọi `allEntries=true` ở cache Redis có hàng triệu key trên hot path chỉ vì nó tiện. Cần benchmark, chọn strategy phù hợp với Redis client/version và tính đến khả năng làm Redis lẫn DB downstream quá tải.

### 11.2. Key prefix là ranh giới an toàn quan trọng

Nếu Redis dùng chung cho nhiều cache names hoặc nhiều ứng dụng, việc **tắt prefix** hoặc cấu hình prefix quá rộng khiến clear vùng có thể ảnh hưởng các key không định xóa. Luôn kiểm tra namespace, serializer, deployment environment và pattern mà cache writer sẽ dùng. Không thiết kế `allEntries=true` như cách “xóa hết Redis” trừ khi đó đúng là mục tiêu được kiểm soát.

### 11.3. Redis không thay DB làm nguồn

`@CacheEvict` Redis thành công chỉ có nghĩa cache entry/region đã được xử lý theo provider. Nó không xác nhận DB transaction commit, không bảo đảm các L1 Caffeine nhận invalidate và không chứng minh một replica Redis không còn snapshot cũ. Với Redis Cluster, các thay đổi node/failover còn có thể khiến cache eviction timeout và kết quả không chắc chắn; phải có retry/repair theo loại thao tác.

## 12. Nhiều cache manager và nhiều tầng L1/L2

Một Spring app có thể dùng:

~~~text
CatalogReader
  +-- Caffeine L1 (localCacheManager, per pod)
  +-- Redis L2 (redisCacheManager, shared)
  +-- DB primary/source
~~~

Annotation đơn:

~~~java
@CacheEvict(
    cacheManager = "redisCacheManager",
    cacheNames = "productCards",
    key = "#p0"
)
public void invalidate(String key) {}
~~~

chỉ nhắm tới Redis manager được chọn. Nếu L1 vẫn giữ rev 7, GET ở pod B có thể hit L1 và **không hỏi Redis** dù Redis rev 8 hoặc đã bị xóa. Cần đồng bộ policy hai tầng.

### 12.1. Cách tiếp cận invalidation đa tầng

| Cách làm | Ưu điểm | Giới hạn |
| --- | --- | --- |
| Chỉ TTL ngắn ở L1 | Đơn giản, không cần event system | Stale window ít nhất có thể kéo tới TTL; read-after-write không bảo đảm |
| Event invalidate tới mọi pod | Giảm stale nhanh hơn TTL | Event có thể đến trễ, lặp, mất; cần catch-up/reconciliation |
| Redis Pub/Sub fan-out | Nhẹ cho thông báo thời gian thực | Subscriber offline có thể mất message; không có replay lịch sử |
| Durable outbox/event log + consumers | Có thể replay, retry và giám sát lag | Tăng vận hành, cần idempotency/ordering |
| Revision/epoch trên cache key/value | Giảm nguy cơ dùng snapshot sai version | Phải phân phối epoch đúng, tránh stale metadata; old keys đợi TTL/eviction |
| Đọc nguồn khi cần consistency mạnh | Bảo đảm theo transaction/source policy | Tốn latency và source load |

### 12.2. @Caching với hai cacheManager không có giao dịch atomic

~~~java
@Caching(evict = {
    @CacheEvict(
        cacheManager = "localCacheManager",
        cacheNames = "productCards",
        key = "#p0"
    ),
    @CacheEvict(
        cacheManager = "redisCacheManager",
        cacheNames = "productCards",
        key = "#p0"
    )
})
public void evictBothAtThisPod(String key) {}
~~~

Điều này có thể xóa hai cache managers **trong một JVM đang xử lý method**, nhưng không tự xóa Caffeine của các JVM khác. Nếu một eviction lỗi sau khi cái còn lại thành công, không có rollback transaction đa cache tự động. Hợp đồng phải xác định retry/reconciliation và cách client thấy dữ liệu trong cửa sổ chưa hội tụ.

## 13. Race: xóa thành công nhưng cache lại có bản cũ

`@CacheEvict` không đảm bảo một entry sau khi xóa sẽ chỉ được nạp từ phiên bản mới. Một reader có thể đã bắt đầu nạp dữ liệu cũ **trước lúc writer commit**.

~~~mermaid
sequenceDiagram
    participant R as Reader
    participant C as Cache
    participant D as DB primary
    participant W as Writer
    R->>C: @Cacheable GET K
    C-->>R: miss
    R->>D: SELECT K
    D-->>R: revision 41
    W->>D: UPDATE và COMMIT revision 42
    W->>C: @CacheEvict(K)
    Note over C: K đã được xóa
    R->>C: @Cacheable lưu revision 41 sau method
    Note over C: K lại chứa snapshot cũ
~~~

Lịch này vẫn có thể xảy ra **khi eviction ở sau commit**. `@Cacheable(sync=true)` giúp điều phối loader cùng key trong phạm vi provider hỗ trợ, nhưng **không làm load DB + eviction cache trở thành transaction**. Khi còn nhiều pod, cùng key có thể được nạp độc lập ở từng instance.

### 13.1. Những cách giảm tác hại

| Cách | Khi phù hợp | Giới hạn |
| --- | --- | --- |
| TTL ngắn/hard stale age | UI chấp nhận eventual consistency có thời hạn | Không ngăn một response stale xuất hiện sau commit |
| Invalidate theo sự kiện có retry | DB có outbox/event, nhiều cache regions | Event có độ trễ; vẫn có cửa sổ reader load cũ |
| Key theo revision/epoch | Dữ liệu có phiên bản nguồn rõ, có thể chuyển namespace | Epoch propagation có thể stale; old entries vẫn chiếm cache đến khi expire |
| Revision fence/conditional replace | Có nguồn revision đáng tin và operation so sánh an toàn | Phải giữ fence không bị mất cùng data key; phức tạp dưới phân tán |
| Source read có transaction/snapshot | Nghiệp vụ yêu cầu tính đúng tại điểm quyết định | Tốn nguồn, nhưng cache không đủ guarantee |

### 13.2. Versioned key làm thay đổi cách “xóa”

Thay vì cache key chỉ dựa vào productId:

~~~text
product-card:v3:tenant42:id982
~~~

có thể dùng một epoch/version:

~~~text
product-card:v3:epoch:41:tenant42:id982
product-card:v3:epoch:42:tenant42:id982
~~~

Khi writer commit rev/epoch 42, reader **biết epoch 42 từ nguồn đáng tin** sẽ không còn dùng key của epoch 41. Nhưng cần bảo đảm mốc epoch không bị cache stale tại client; nếu một pod vẫn lấy epoch 41 từ L1, nó vẫn có thể đọc bản cũ. Key cũ cũng không tự bị xóa: TTL và eviction phải giới hạn dung lượng old namespace.

### 13.3. Vì sao compare với value hiện tại chưa đủ?

Nếu `cache.asMap().compute` chỉ so sánh revision của value **đang tồn tại**, một `@CacheEvict` trước đó có thể đã xóa rev 42 khỏi map. Khi reader rev 41 muốn lưu trở lại, map rỗng nên phép so sánh không còn đủ thông tin để từ chối. Muốn bảo vệ chặt hơn cần **fence metadata riêng** hoặc nguồn kiểm tra revision, và cả cơ chế phân phối/failover phù hợp.

### 13.4. Xóa toàn vùng cũng có race trong lúc người khác nạp

~~~text
t0 Batch reader R đang nạp 1.000 keys từ DB snapshot cũ.
t1 Admin publish catalog epoch mới và clear catalog cache.
t2 R hoàn tất và putAll các key từ epoch cũ.
t3 UI có thể lại hit cache cũ dù thao tác clear đã thành công.
~~~

`allEntries=true` loại những entry **đã hiện diện theo cơ chế provider ở thời điểm clear**, không “đóng băng” mọi loader và writer cho đến hết request. Nếu cần chuyển đồng loạt sang một tập dữ liệu đã publish, dùng epoch/snapshot keys, gating hoặc source-consistency policy; không dùng clear toàn vùng như một giao thức snapshot atomic.

## 14. CREATE, UPDATE, DELETE và các kết quả cache dẫn xuất

Một bản ghi có thể xuất hiện trong nhiều vùng cache:

~~~text
productCards["tenant42:id982:vi"]
productDetails["tenant42:id982"]
tenantCatalogSummary["tenant42"]
searchResults["tenant42:category5:sortPopular"]
negativeProductLookup["tenant42:id982"]
~~~

Khi source thay đổi, không phải mọi vùng chỉ có một key biết trước. Hãy xác định **phụ thuộc dữ liệu** và chọn chiến lược xóa cho mỗi vùng.

| Sự kiện | Mục tối thiểu cần đánh giá | Sai lầm thường gặp |
| --- | --- | --- |
| **CREATE 982** | Negative lookup 982, list/search/summary liên quan | Chỉ evict productCards mặc dù trước đó cache Missing |
| **UPDATE title** | Card theo mọi locale, detail, search text, summary nếu phụ thuộc | Chỉ xóa một locale và giữ card khác cũ |
| **DELETE 982** | Positive card/detail, list/search và quyền/visibility | Giữ Found của đối tượng đã xóa đến TTL |
| **Đổi giá** | Price UI, summary liên quan, cache derived quote | Dùng price cache làm số tiền giao dịch cuối |
| **Đổi quyền** | Những cache phụ thuộc visibility/permission | Dựa vào hit đã cache để bỏ qua authorization |

### 14.1. Negative caching phải được định nghĩa riêng

Nếu `@Cacheable` trả `null` và provider Spring cache lưu null bằng sentinel, kết quả không tồn tại có thể trở thành cache hit. Nếu cấu hình bỏ null, request sau lại hỏi nguồn. Không nên dựa vào hành vi mặc định khi bài toán NotFound quan trọng; cần kiểm thử provider và phiên bản. Một phương án rõ là cache `Found(value) | Missing` bằng typed result, với negative TTL ngắn hơn positive TTL khi có thể và invalidate sau CREATE.

**Không bao giờ** biến timeout DB/Redis hoặc 403 thành Missing dùng chung giữa người dùng. Cache key phải giữ đúng tenant, permission scope, locale và những tham số ảnh hưởng value. Authorization kiểm tra ở điểm mà **cả cache hit lẫn miss đều đi qua**.

### 14.2. Xóa các query-cache phụ thuộc entity

Một sản phẩm có thể nằm trong hàng trăm `searchResults` với filter khác nhau; không dễ liệt kê từng key từ product ID. Các lựa chọn:

- **TTL ngắn cho query cache** nếu UI chịu stale theo khoảng được phép.
- **Epoch theo tenant/dataset/search index** để tất cả query mới sử dụng namespace mới, old keys tự hết hạn.
- **Đánh dấu dependency/index key** nếu số quan hệ thực tế có thể quản lý và phải giới hạn bộ nhớ/tính nhất quán.
- **Clear vùng** trong đợt publish hiếm, có kế hoạch tránh DB/API nguồn bị dồn tải.

Đừng lạm dụng `allEntries=true` mỗi khi một product đổi một thuộc tính nhỏ. Điều đó có thể xóa hàng triệu cache hits không liên quan và khiến nguồn bị quá tải.

### 14.3. Phạm vi tenant khi dùng allEntries

Nếu `productCards` chứa nhiều tenant, `@CacheEvict(cacheNames="productCards", allEntries=true)` sẽ tác động **toàn vùng**, không chỉ tenant đang gọi. Muốn invalidate theo tenant, cần thiết kế vùng/key/epoch theo tenant từ đầu, không thêm `condition="#tenantId"` rồi nghĩ Spring tự lọc mọi key tương ứng.

Tạo một cache name động cho **mỗi user/tenant** cũng có chi phí metadata và quản trị; không nên cho input không tin cậy tạo vô hạn cache names. Với Redis, cần cân nhắc namespace, prefix, số key và cơ chế clear/expiry của provider thực tế.

## 15. Cache stampede sau khi xóa toàn vùng

Giả sử `catalogSummary` giữ 100.000 key nóng. Admin thực hiện:

~~~java
@CacheEvict(cacheNames = "catalogSummary", allEntries = true)
public void publishNewCatalog() { /* ... */ }
~~~

Ngay sau đó hàng nghìn request đọc summary và đồng loạt miss. **Eviction đúng về mặt freshness vẫn có thể làm hệ thống chậm hoặc ngừng phục vụ** nếu DB/API nguồn không chịu nổi burst.

### 15.1. Tại sao việc clear dễ gây dồn tải?

~~~mermaid
flowchart TD
    A["Clear toàn vùng cache"] --> B["Nhiều request đồng thời cache miss"]
    B --> C["Nhiều pod cùng gọi source"]
    C --> D["DB/API nguồn hết connection/CPU"]
    D --> E["Request timeout và retry"]
    E --> F["Tải nguồn tăng tiếp, p99 xấu"]
~~~

`@Cacheable(sync=true)` có thể gộp loader cùng key ở **một cache instance** nếu provider hỗ trợ, nhưng không biến 30 pod thành một leader. Với nhiều key khác nhau, vẫn có nhiều loaders. Tương tự, Redis cache clear có thể khiến toàn cụm cùng cold miss.

### 15.2. Biện pháp phòng ngừa

1. Ưu tiên xóa **đúng entry** nếu biết key phụ thuộc, không clear cả cache name theo thói quen.
2. Chia publish thành epoch/version mới và warmup tập key quan trọng trong ngân sách nguồn trước khi chuyển traffic, khi business cho phép.
3. Giới hạn concurrent source loads theo pod và tổng cụm khi cần; có bulkhead, circuit breaker và load shedding.
4. Dùng single-flight cho hot key trong JVM; với loader phân tán, đánh giá coalescing/lease rất chọn lọc.
5. Có request deadline, retry budget, backoff+jitter; không cho các tầng tự retry nhân lên.
6. Đo DB QPS, queue, GC/memory, API p95/p99 và stale violations trong khoảng sau clear.
7. Đặt TTL/hard age làm cơ chế dự phòng khi event invalidation bị mất, nhưng không kéo dài TTL chỉ để che một hệ thống invalidation hỏng.

### 15.3. Xóa theo đợt không tương đương snapshot đồng nhất

Nếu chỉ xóa từng phần, các request có thể thấy kết quả từ version cũ và mới trong cùng batch; nếu xóa toàn vùng, reader cũ vẫn có thể repopulate. Với nghiệp vụ cần **tất cả card cùng một catalog edition**, phải dùng version/snapshot contract ở nguồn và kiểm tra epoch khi lắp kết quả, không suy tính nguyên tử từ số lượng key được xóa.

## 16. Khi nào dùng @CacheEvict, @CachePut, TTL hoặc versioned key?

Không phải mọi thay đổi nguồn đều phải giải quyết bằng cách clear cache. Các phương án phù hợp những mục tiêu khác nhau:

| Phương án | Hành động | Khi phù hợp | Rủi ro chính |
| --- | --- | --- | --- |
| `@CacheEvict(key=...)` | Bỏ một snapshot theo key | Update/Delete một entity đã biết key | Reader cũ repopulate, event miss giữa các pod |
| `@CacheEvict(allEntries=true)` | Clear một vùng cache | Publish dataset mới, migration khiến toàn vùng không hợp lệ | Miss storm, xóa quá rộng, provider clear tốn kém |
| `@CachePut` | Ghi result của method vào cache | Method trả DTO đã được commit, đầy đủ projection | Put cũ/put muộn có thể ghi lùi, sai key/TTL |
| TTL/expiry | Tự hết hạn sau một thời gian | UI chịu eventual stale có giới hạn | Không bảo đảm nhìn thấy update ngay sau commit |
| Versioned key/epoch | Chuyển reader sang namespace mới | Snapshot/catalog edition có version nguồn rõ | Phải truyền epoch đúng, tăng old-key memory |
| Bypass/nguồn có thẩm quyền | Không dựa vào cache ở đường nhạy cảm | Giao dịch, quyền bị thu hồi, read-your-writes mạnh | Source load/latency cao hơn |

### 16.1. Evict hay Put sau UPDATE?

~~~text
UPDATE DB rồi:
  Evict(K):
    + Tránh tự xây DTO đầy đủ cho cache ngay lúc write
    - Request sau có thể cache miss và tải nguồn

  Put(K, newValue):
    + Request sau có thể hit ngay
    - Cần value đúng scope, đã commit, đủ revision/projection
    - Có thể bị loader cũ ghi đè sau đó
~~~

Nếu update ảnh hưởng nhiều derived views (search index, summary, locale), một `@CachePut` trên card không đủ làm tất cả dữ liệu phụ thuộc mới. Phải liệt kê dependencies hoặc chọn epoch/invalidation cho những vùng liên quan.

### 16.2. Không gắn cả hai annotation với giả định thứ tự ngầm

Kết hợp `@CachePut`, `@CacheEvict`, `@Cacheable` trên cùng method có thể tạo những semantics khó hiểu về thứ tự và điều kiện, đặc biệt khi tên cache/key khác nhau. Thiết kế tốt thường dùng một **đường write rõ ràng**: commit nguồn → phát event/revision → update hoặc evict đúng các cache cần thiết, có test theo thứ tự thật.

### 16.3. Một decision flow đơn giản

~~~mermaid
flowchart TD
    A["Source thay đổi"] --> B{"Biết chính xác key bị ảnh hưởng?"}
    B -->|Có| C["Evict đúng key(s) sau commit"]
    B -->|Không| D{"Có epoch/version dataset?"}
    D -->|Có| E["Chuyển namespace theo version; dọn old entries theo TTL"]
    D -->|Không| F{"Clear toàn vùng có chấp nhận tải nguồn?"}
    F -->|Có| G["allEntries + giới hạn load + warmup"]
    F -->|Không| H["Thiết kế dependency index / TTL / source route khác"]
    C --> I["Đo freshness, miss burst và failure"]
    E --> I
    G --> I
    H --> I
~~~

**Điều kiện tiên quyết:** Các bước trên không thay thế quyền/transaction checks. Nếu dữ liệu không được phép stale ở điểm quyết định, cần đường nguồn bảo đảm ngay cả khi chọn key hợp lý và invalidation đã phát.

## 17. Đo lường eviction và điều tra vì sao dữ liệu vẫn stale

Một metric “evict method được gọi 100 lần” không chứng minh 100 key đúng đã mất hiệu lực ở tất cả các cache instances. Cần đo đầy đủ từ source commit đến kết quả GET.

| Nhóm | Tín hiệu | Câu hỏi cần trả lời |
| --- | --- | --- |
| Source writes | Số commit, revision mới, thời điểm commit, thất bại | Sự kiện nguồn có xảy ra thật không? |
| Annotation/proxy | Method `@CacheEvict` được gọi qua Spring proxy? | Có self-invocation hoặc bean tạo bằng `new` không? |
| Key resolution | Cache name, key generator version, key representation | Reader và writer có dùng cùng key không? |
| Eviction | Attempts/success/failure theo cache manager, scope/region | Có xóa đúng vùng tại đúng instance không? |
| Event transport | Outbox lag, delivery retry, duplicate, consumer watermark | Các pod đã nhận invalidation chưa? |
| L1/L2 | Hit/miss, invalidation count, L1 age, L2 GET/DEL | L1 có che khuất Redis mới hơn không? |
| Freshness | Commit-to-visible, min revision violation, stale read rate | Có đáp ứng SLO dữ liệu mới không? |
| Capacity | Caffeine entry count, expire/evict, Redis bytes/keys | Clear có giảm memory/working set bất thường không? |
| Source overload | DB/API QPS, pool saturation, loader duration, rejected tasks | Clear có gây cache stampede không? |
| API latency | p50/p95/p99, timeout/503, retry attempts | Người dùng có chịu tác động sau eviction không? |

### 17.1. Đo hit rate phải đúng mẫu số

~~~text
L1 hit ratio = L1 hits / (L1 hits + L1 misses)
L2 hit ratio = L2 hits / số lượt thực sự hỏi Redis L2
Source read ratio = DB reads / API requests
Stale read ratio = stale values / số read kiểm tra được revision
~~~

Một eviction chủ động sẽ làm hit rate giảm trong thời gian ngắn; điều đó có thể là **kết quả đúng** vì tránh phục vụ bản cũ. Không tối đa hóa hit rate bằng cách bỏ invalidation.

### 17.2. Độ trễ từ commit đến mọi reader thấy bản mới

~~~text
t0 DB COMMIT rev 42
t1 Event outbox được consumer đọc
t2 Redis cache region/key bị xóa
t3 Caffeine L1 ở các pod nhận invalidate
t4 Request trên từng pod không còn trả rev 41 trái hợp đồng

commit_to_visible = t4 - t0 (theo phạm vi quan sát đã định)
~~~

Thời gian t4 có thể phụ thuộc cache loader, replica lag, retry, network partition và stale repopulation. Nếu chỉ đo t2−t0, sẽ bỏ qua L1 và các client đang đọc.

### 17.3. Caffeine stats và Redis metrics

Với Caffeine cache đã `recordStats()`, có thể kiểm tra hit/miss/eviction qua native cache hoặc tích hợp Micrometer/Actuator theo stack. Trong Spring:

~~~java
org.springframework.cache.Cache springCache =
        cacheManager.getCache("productCards");
if (springCache != null) {
    Object nativeCache = springCache.getNativeCache();
    // Với CaffeineCache, native object có thể là Caffeine Cache.
    // Tránh cast mù khi provider là Redis hoặc cache wrapper khác.
}
~~~

Đối với Redis, thống kê `INFO stats`/`INFO memory` theo node giúp thấy command/eviction/expired keys, nhưng không thể tự biết một `@CacheEvict` xóa **đúng key business**. Cần đo ở lớp application/tracing và source revision; tránh log raw key chứa PII.

### 17.4. Metrics không nên có nhãn key/tenant không giới hạn

Không gắn mỗi productId, userId, token, query string hoặc raw Redis key làm nhãn Prometheus. Điều đó làm bùng cardinality và có thể rò dữ liệu. Dùng nhãn hữu hạn: `cache_name`, `provider=Caffeine/Redis`, `operation=evict/clear`, `result=success/error`, `scope=single/all`, `error_class`. Khi điều tra một key cụ thể, dùng tracing sampled và cơ chế ẩn danh/phân quyền.

### 17.5. Bảng chẩn đoán nhanh

| Triệu chứng | Nguyên nhân có thể | Hành động xác minh |
| --- | --- | --- |
| UPDATE thành công nhưng cache vẫn hit cũ | Key khác, không qua proxy, xóa nhầm manager | So sánh key thực reader/writer và trace interceptor |
| Chỉ một pod thấy dữ liệu mới | Caffeine local không broadcast | Kiểm tra event lag/TTL từng pod |
| Redis đã clear nhưng API vẫn trả rev cũ | L1 Caffeine hit trước L2 | Đọc revision ở L1 và L2, không chỉ Redis |
| Xóa xong cache lại có rev cũ | Reader load trước commit rồi put sau evict | Barrier test, revision guard/hard age |
| allEntries làm DB QPS tăng vọt | Miss storm / không có source bulkhead | Đo concurrent loaders, warmup, retry budget |
| allEntries rất chậm | Redis key scan/KEYS, cache region quá lớn | Kiểm tra cache writer batch strategy/prefix/topology |
| Chỉ có lỗi sau publish | Clear trước commit hoặc failed write | Kiểm tra thứ tự transaction advice và rollback |
| Cache NotFound sau CREATE | Negative entry chưa invalidate | Kiểm tra các cache âm, TTL/read-your-writes |

## 18. Kiểm thử tích hợp @CacheEvict qua Spring proxy

Một unit test gọi trực tiếp `new ProductMutationService(writer).rename(...)` có thể kiểm tra logic method nhưng **không chứng minh `@CacheEvict` đã chạy**, vì nó không sử dụng Spring caching proxy. Phải có ít nhất một test khởi tạo Spring context và gọi bean qua `ApplicationContext`.

### 18.1. Test tối giản cho key eviction và allEntries

Ví dụ dưới dùng `ConcurrentMapCacheManager` để tập trung kiểm tra **Spring annotation semantics**; production có thể dùng Caffeine/Redis ở những integration tests riêng. Đặt các kiểu liên quan trong một tệp test Java 17 (import cần thiết được nêu đầy đủ):

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;
import org.springframework.cache.CacheManager;
import org.springframework.cache.annotation.CacheEvict;
import org.springframework.cache.annotation.Cacheable;
import org.springframework.cache.annotation.EnableCaching;
import org.springframework.cache.concurrent.ConcurrentMapCacheManager;
import org.springframework.context.annotation.AnnotationConfigApplicationContext;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

class CacheEvictProxyTest {

    static class Store {
        final ConcurrentHashMap<String, String> values =
                new ConcurrentHashMap<>();
        final AtomicInteger loads = new AtomicInteger();

        String load(String key) {
            loads.incrementAndGet();
            return values.get(key);
        }

        void update(String key, String value) {
            values.put(key, value);
        }
    }

    public static class Reader {
        private final Store store;
        public Reader(Store store) { this.store = store; }

        @Cacheable(cacheNames = "cards", key = "#p0")
        public String read(String key) {
            return store.load(key);
        }
    }

    public static class Writer {
        private final Store store;
        public Writer(Store store) { this.store = store; }

        @CacheEvict(cacheNames = "cards", key = "#p0")
        public void update(String key, String value) {
            store.update(key, value);
        }

        @CacheEvict(cacheNames = "cards", allEntries = true)
        public void clearCards() {
            // Không cần body riêng để xóa vùng cache.
        }

        @CacheEvict(cacheNames = "cards", key = "#p0")
        public void failAfterMethod(String key) {
            throw new IllegalStateException("Update failed");
        }

        @CacheEvict(
            cacheNames = "cards", key = "#p0",
            beforeInvocation = true
        )
        public void failAfterEarlyEviction(String key) {
            throw new IllegalStateException("Update failed");
        }
    }

    @Configuration
    @EnableCaching
    static class TestConfig {
        @Bean CacheManager cacheManager() {
            return new ConcurrentMapCacheManager("cards");
        }
        @Bean Store store() { return new Store(); }
        @Bean Reader reader(Store store) { return new Reader(store); }
        @Bean Writer writer(Store store) { return new Writer(store); }
    }

    @Test
    void evictsOnlySpecifiedKeyAfterSuccessfulUpdate() {
        try (var context =
                new AnnotationConfigApplicationContext(TestConfig.class)) {
            var store = context.getBean(Store.class);
            var reader = context.getBean(Reader.class);
            var writer = context.getBean(Writer.class);
            store.update("A", "rev7");
            store.update("B", "rev3");

            assertEquals("rev7", reader.read("A"));
            assertEquals("rev3", reader.read("B"));
            assertEquals("rev7", reader.read("A")); // cache hit
            assertEquals(2, store.loads.get());

            writer.update("A", "rev8");  // evict key A
            assertEquals("rev8", reader.read("A"));
            assertEquals("rev3", reader.read("B")); // B vẫn hit
            assertEquals(3, store.loads.get());
        }
    }

    @Test
    void clearAllAndBeforeInvocationBehaveDifferently() {
        try (var context =
                new AnnotationConfigApplicationContext(TestConfig.class)) {
            var store = context.getBean(Store.class);
            var reader = context.getBean(Reader.class);
            var writer = context.getBean(Writer.class);
            store.update("A", "rev7");
            store.update("B", "rev3");
            reader.read("A");
            reader.read("B");

            store.update("A", "rev8");
            store.update("B", "rev4");
            writer.clearCards();  // allEntries=true
            assertEquals("rev8", reader.read("A"));
            assertEquals("rev4", reader.read("B"));

            assertThrows(IllegalStateException.class,
                    () -> writer.failAfterMethod("A"));
            store.update("A", "rev9");
            assertEquals("rev8", reader.read("A")); // Chưa evict

            assertThrows(IllegalStateException.class,
                    () -> writer.failAfterEarlyEviction("A"));
            assertEquals("rev9", reader.read("A")); // Miss sau early evict
        }
    }
}
~~~

**Ý nghĩa bài test:** Truy cập `Reader` và `Writer` **thông qua Spring context**, kiểm tra cache có hit rồi eviction theo một key, clear cả vùng và khác biệt khi target method ném exception. Tệp test giả định dependency Spring Cache, Spring Context và JUnit 5 đã được cấu hình; đây là ví dụ đào tạo, chưa chạy build ở STEP 4.

### 18.2. Test transaction không thể thay bằng mock mỗi method

Ngoài test annotation trên, cần integration test có database transaction thật hoặc test infrastructure tương ứng:

~~~text
Case 1:
  BEGIN UPDATE, COMMIT thành công
  AFTER_COMMIT invalidation được thực thi
  GET đi qua proxy nhận bản revision mới

Case 2:
  BEGIN UPDATE, ROLLBACK
  Không phát ra một bản cache của dữ liệu chưa commit
  Eviction trước hay sau rollback đúng contract đã chọn

Case 3:
  DB COMMIT rev 8, mô phỏng cache eviction fail
  Kiểm tra event/outbox retry, stale budget và business response

Case 4:
  Reader A SELECT rev 7, giữ bằng barrier
  Writer B COMMIT rev 8, evict key
  Thả Reader A để hoàn tất cache put
  Xác minh version guard/TTL và hành vi stale có cho phép
~~~

Phải kiểm thử **lịch cạnh tranh có barrier**, không chỉ thêm `Thread.sleep(100)` rồi kỳ vọng race xảy ra. Cần kiểm tra cả callback after commit khi process crash/retry: chỉ local event listener không chứng minh độ bền qua restart.

### 18.3. Test đúng provider Caffeine và Redis

| Test | Caffeine local | Redis CacheManager |
| --- | --- | --- |
| Evict một key đúng tenant/locale | Hai key có scope khác nhau, chỉ key mục tiêu miss | Key prefix/serializer thực khớp reader và writer |
| allEntries=true | Chỉ vùng cache name trong JVM hiện tại rỗng | Đúng region/prefix, không xóa namespace khác |
| Cùng cache name ở hai pod | Eviction ở A không tự tác động B | Cùng shared Redis region có thể được thấy ở cả pod, tùy caching topology |
| Cache L1 + L2 | L1 cũ có thể che L2 mới | Redis clear không tự evict L1 |
| Redis Cluster / dữ liệu lớn | Không áp dụng trực tiếp | Clear/SCAN/KEYS được đo và hỗ trợ trên mọi node cần thiết |
| Failed invalidation | Local exception hoặc missing region | Timeout, redirect, retry và outcome unknown |
| Cold start sau clear | Nhiều request miss, gộp loader theo key JVM | Source QPS và fan-out giữa nhiều pod phải được bảo vệ |

Với Redis Cluster, kiểm thử `allEntries=true` trên môi trường multi-primary có dữ liệu mẫu ở các slot khác nhau; đừng chứng minh correctness chỉ bằng Redis standalone nhỏ. Test phải xác minh **những key nằm ngoài cache name** không bị xóa nhầm.

## 19. Tình huống thực hành và cách phân tích

### A. UPDATE trả OK nhưng product vẫn hiện title cũ

Reader dùng:

~~~java
@Cacheable(cacheNames = "productCards", key = "#p0")
public ProductCard read(ProductKey key) { /* ... */ }
~~~

Writer dùng:

~~~java
@CacheEvict(cacheNames = "productCards")
public void rename(ProductKey key, String newTitle) { /* ... */ }
~~~

**Phân tích:** Reader mặc định dùng một `ProductKey`, writer có hai arguments nên key mặc định có thể là `SimpleKey(ProductKey, newTitle)`. Annotation thực thi nhưng không xóa entry do reader đã tạo. Chỉ định cùng SpEL/KeyGenerator và viết test với hai method signature khác nhau.

### B. @CacheEvict không chạy khi gọi this.invalidate()

Method `rename` của một bean gọi method `invalidate` có `@CacheEvict` trong chính bean đó. Trong test trực tiếp, method được gọi; ở runtime cache vẫn không thay đổi.

**Phân tích:** Chế độ proxy AOP phổ biến không chặn self-invocation. Tách invalidator thành một bean được inject rồi gọi qua proxy; hoặc dùng `CacheManager.getCache(name).evict(key)` rõ ràng khi phù hợp. Test qua `ApplicationContext`, không chỉ Java unit test.

### C. Clear cache xảy ra trước DB commit

Một method có cả `@Transactional` và `@CacheEvict`; do thứ tự interceptor, cache được xóa trước khi transaction commit. Reader miss và nạp snapshot cũ; writer commit bản mới sau đó.

**Phân tích:** Không đoán thứ tự advice. Tách transactional write bean khỏi façade evict sau completion, hoặc listener `AFTER_COMMIT`/transaction-aware cache setup với test cụ thể. Đối với lỗi event sau commit, thiết kế outbox/reconciliation khi cần.

### D. Admin thay một nhãn làm cả catalog cache trống

Developer dùng `@CacheEvict(cacheNames="productCards", allEntries=true)` mỗi khi đổi title của một product. Từ 99% hit, API giảm hit mạnh; DB QPS tăng, p99 vượt SLO.

**Phân tích:** Xóa toàn vùng quá rộng. Evict đúng ProductKey và các vùng dẫn xuất thực sự bị ảnh hưởng; giới hạn source load. Chỉ clear tất cả khi thật sự thay toàn catalog, có capacity plan/warmup và stale budget.

### E. allEntries không xóa các key của tenant cụ thể

Method `rebuildTenant(42)` gắn `@CacheEvict(cacheNames="productCards", allEntries=true, condition="#p0 == 42")`. Developer tưởng chỉ xóa các product của tenant 42, nhưng mọi entry trong region đều mất.

**Phân tích:** `condition` quyết định **có chạy eviction hay không**, không biến `allEntries` thành prefix filter. Cần tenant-scoped cache region có giới hạn, key version/epoch theo tenant hoặc explicit keys/secondary index. Luôn thử với hai tenant cùng cache name.

### F. Redis cache đã evict nhưng pod B vẫn trả bản cũ

Ứng dụng có Caffeine L1 trên mỗi pod, Redis L2 dùng chung. Method writer chỉ evict `redisCacheManager`. Pod B tiếp tục hit Caffeine rev 7 trong khi DB/Redis đã rev 8.

**Phân tích:** Redis eviction không tự làm local cache ở pod B biến mất. Thiết kế invalidation event đa pod, revision/hard TTL hoặc bypass L1 trên các đường read-your-writes; đo commit-to-visible ở từng pod.

### G. Redis clear vùng cache rất chậm và gây tăng CPU

Một cache name chứa vài triệu key. Operation `allEntries=true` gây key scan/pattern deletion, khiến Redis primary nóng và API p99 tăng.

**Phân tích:** Kiểm tra Spring Data Redis cache writer, prefix, `KEYS`/`SCAN` strategy, batch size và Redis Cluster topology. Không mặc định một Redis cluster keyspace scan có giới hạn thời gian hoặc atomic. Cân nhắc epoch namespace và TTL cho old keys, hoặc clear theo kế hoạch có giới hạn tải.

### H. CREATE thành công nhưng API tiếp tục trả NotFound

Trước khi product 982 tồn tại, một cache lookup đã lưu kết quả Missing trong cache âm. Sau CREATE, writer chỉ xóa `productCards`, không xóa `negativeProductLookup`. API vẫn trả 404.

**Phân tích:** Sự kiện CREATE phải invalidate cả cache âm tương ứng, các list/search nếu phụ thuộc, và cần read-your-writes policy. Negative TTL ngắn giảm stale nhưng không bảo đảm nhìn thấy ngay sau commit.

### I. beforeInvocation=true xóa trước thao tác thất bại

Ứng dụng đặt `beforeInvocation=true` cho method update. DB update ném exception, nhưng cache entry đã bị xóa. Một loạt request sau đó miss và tải DB.

**Phân tích:** Đây là semantics của eviction sớm, không phải lỗi Spring. Thông thường update DB muốn chỉ evict sau thành công/commit; dùng mặc định sau invocation và đúng transaction boundary, test riêng rollback/failure. Chỉ dùng beforeInvocation khi chủ đích chấp nhận miss dù method thất bại.

### J. Event invalidation bị bỏ lỡ khi pod offline

Sau DB commit, một message Pub/Sub yêu cầu xóa local cache. Pod A online nhận event; pod B mất mạng trong khoảng đó rồi reconnect, vẫn giữ entry cũ.

**Phân tích:** Subscriber reconnect không đồng nghĩa replay các message đã phát. Cần TTL dự phòng, revision/epoch hoặc durable event log/outbox và reconciliation. Nếu dữ liệu là quyền vừa thu hồi, không dùng stale value để cho phép thao tác.

### K. Reader ghi rev cũ sau khi writer evict đúng key

Reader R cache miss, đọc DB rev 41 và bị chậm. Writer commit rev 42 rồi gọi `@CacheEvict`. R hoàn tất `@Cacheable` và cache rev 41 trở lại.

**Phân tích:** Eviction đúng key và sau commit vẫn chưa đủ loại race. Dùng barrier test; tùy hợp đồng chọn TTL/hard age, revision fence, versioned key hoặc source read mạnh. `@Cacheable(sync=true)` không làm DB transaction gắn với cache.

### L. Một phép UPDATE tác động hàng loạt cache derived

Thay giá sản phẩm ảnh hưởng `productCards`, `productPriceSummary`, trang search và danh sách đề xuất. Writer chỉ có `@CacheEvict` cho card theo ID, nên UI nơi khác vẫn hiện giá cũ.

**Phân tích:** Vẽ dependency graph của source → các cache value, chọn `@Caching(evict={...})` cho các key rõ, còn cache query đa filter nên dùng dataset epoch hoặc TTL phù hợp. Không xóa toàn Redis vì thiếu danh sách dependencies.

### M. Cache eviction thất bại sau DB commit nhưng client retry write

Service đã commit thay đổi vào DB, sau đó Redis eviction timeout làm API trả 500. Client retry nguyên method update, dẫn tới sự kiện nghiệp vụ lặp hoặc số lần tăng không mong muốn.

**Phân tích:** Tách kết quả commit nguồn khỏi cache invalidation; đảm bảo write nghiệp vụ idempotent nếu caller có thể retry, phát outbox event sau commit, giám sát backlog và stale SLO. Không dùng lỗi Redis cache để khẳng định DB đã rollback.

### N. Dynamic key và prefix không khớp sau khi nâng schema

Reader mới viết key theo `card:v4:tenant...`, nhưng writer vẫn evict key `card:v3:tenant...`. Redis cùng lúc có cả key cũ/mới, và một số pod sau rolling deploy vẫn đọc v3.

**Phân tích:** Key schema/version phải có kế hoạch migration đa phiên bản, thống nhất reader/evictor hoặc dùng epoch và TTL dọn namespace cũ. Đo theo app version/pod, không mặc định tất cả instance đã deploy cùng lúc.

## 20. Checklist triển khai @CacheEvict an toàn

### 20.1. Cú pháp, key và phạm vi

- [ ] Xác định source of truth và **entry/cache name nào** đang lưu bản sao của dữ liệu sẽ đổi.
- [ ] `@CacheEvict(key=...)` được dùng khi muốn xóa **một key**, `allEntries=true` chỉ khi muốn xóa **toàn vùng cache name**.
- [ ] Không coi `allEntries=true` là filter theo prefix/tenant hay là cách xóa toàn bộ cache managers.
- [ ] Reader `@Cacheable` và writer `@CacheEvict` dùng đúng cùng **cache name, cache manager, key type và key encoding**.
- [ ] Nếu method signatures khác nhau, không dựa mù vào default `SimpleKeyGenerator`; dùng SpEL `#p0` phù hợp hoặc shared `KeyGenerator`.
- [ ] Key chứa đủ tenant, locale, currency, projection, permission/visibility khi những chiều đó làm thay đổi value.
- [ ] Đã kiểm tra prefix/schema version Redis và cache region naming; không xóa nhầm namespace khác.
- [ ] Nếu thay đổi ảnh hưởng nhiều derived caches, đã liệt kê dependencies và dùng `@Caching`/epoch/TTL đúng phạm vi.
- [ ] Không để input chưa kiểm tra tạo vô hạn cache names hoặc query keys.

### 20.2. Thời điểm, transaction và lỗi

- [ ] Xác định rõ khi nào DB **COMMIT**; không suy “method return = commit” nếu transaction boundary nằm ở ngoài.
- [ ] Hiểu `beforeInvocation=false` (mặc định, evict sau method thành công) và `beforeInvocation=true` (evict trước method kể cả sau đó lỗi).
- [ ] Đã đánh giá `condition` và kiểm thử cả true/false; không dùng condition như filter các entry khi allEntries.
- [ ] Dùng bean boundary/`AFTER_COMMIT`/transaction-aware cache theo nhu cầu, đồng thời kiểm chứng ordering thực.
- [ ] Khi cần invalidation bền qua crash, có outbox/retry/reconciliation và đo event lag.
- [ ] Phân biệt DB commit success với cache eviction failure; API không tuyên bố rollback khi DB đã commit.
- [ ] Các write nghiệp vụ có thể được caller retry đã có idempotency/transaction guard khi cần.
- [ ] Không cache null/NotFound từ timeout, 500 hoặc 403; negative cache có TTL/scope và invalidation sau CREATE.
- [ ] Đã xét reader ghi snapshot cũ **sau** `@CacheEvict` và chọn revision fence/epoch/hard stale age/source policy.

### 20.3. Spring proxy và cache provider

- [ ] Có `@EnableCaching`/auto configuration đúng; cache interceptor áp dụng trên các bean được Spring quản lý.
- [ ] `@CacheEvict` được gọi **qua proxy**, không phải self-invocation trong cùng bean.
- [ ] Method visibility, proxy mode và test context phản ánh cách gọi production.
- [ ] Nếu có nhiều `CacheManager`, annotation chọn đúng `cacheManager` hoặc `cacheResolver` theo cấu hình.
- [ ] Với Caffeine, hiểu xóa chỉ xảy ra trong **JVM hiện tại**, không tự thông báo các pod khác.
- [ ] Với Redis, đã thử key prefix/serialization, Redis Cluster routing và chiến lược clear vùng dữ liệu lớn.
- [ ] Với L1 Caffeine + L2 Redis, có invalidation/hard age cho **cả hai tầng**, không coi Redis DEL là mọi L1 đã sạch.
- [ ] Nếu Pub/Sub event có thể mất khi offline, có cơ chế hội tụ/replay/TTL thích hợp cho freshness SLO.

### 20.4. Dung lượng, vận hành và kiểm thử

- [ ] Trước khi dùng `allEntries=true`, đã đánh giá số key, thời gian clear và nguồn QPS sau cold miss.
- [ ] Có bounded loader concurrency, source timeout, retry budget và load shedding khi nhiều key bị xóa cùng lúc.
- [ ] Dữ liệu cần nhất quán tại commit (quyền quan trọng, thanh toán, tồn kho) được kiểm tra tại nguồn có thẩm quyền.
- [ ] Có metrics eviction attempts/errors, cache hit/miss, cache clear latency, DB QPS, p95/p99 và commit-to-visible.
- [ ] Không sử dụng raw cache key/user ID/token làm nhãn metrics có cardinality không giới hạn.
- [ ] Test tích hợp xác minh single-key eviction, allEntries, condition, beforeInvocation, exception và Spring proxy.
- [ ] Test có transaction thật: commit/rollback và trường hợp cache eviction fail sau commit.
- [ ] Test concurrency bằng barrier: loader rev cũ hoàn tất sau writer evict.
- [ ] Test đa instance: Caffeine mỗi pod, event lag và Redis region dùng chung.
- [ ] Test Redis region clear trên topology/volume đại diện, đảm bảo không xóa nhầm cache khác.
- [ ] Có canary, rollback/bypass cache và runbook khi miss storm hoặc dữ liệu stale vượt hợp đồng.

### 20.5. Bốn câu hỏi cuối trước khi approve thiết kế

1. **Xóa gì?** Một key rõ danh tính, nhiều key phụ thuộc, hay toàn vùng? Cache name, prefix và tenant có đúng không?
2. **Xóa khi nào?** Thời điểm relative với DB commit, exception/rollback và event delivery là gì?
3. **Ai đã nhận xóa?** Caffeine của pod hiện tại, Redis shared region, hay tất cả local caches? Có client nào còn snapshot cũ?
4. **Nếu xóa thất bại hoặc bị dồn tải thì sao?** TTL/fence/reconciliation, source budget, retry và API degraded behavior đã được định nghĩa chưa?

**Ghi nhớ:** `@CacheEvict` là công cụ **loại bỏ bản sao cache**, không phải giao thức tự động bảo đảm nhất quán giữa database, Redis và mọi JVM. Dùng `key` để xóa đúng mục; dùng `allEntries=true` khi thật sự phải xóa cả vùng và đã tính đến miss storm. Cả hai đều phải đi qua Spring proxy, dùng key đúng với `@Cacheable` và được đặt trong một quy trình **sau commit có khả năng phục hồi**. Chỉ coi thiết kế thành công khi nó giảm độ trễ và tải nguồn **mà vẫn giữ tính đúng đắn, độ mới và dung lượng** theo hợp đồng nghiệp vụ.
