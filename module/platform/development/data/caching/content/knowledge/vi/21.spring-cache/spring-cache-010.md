# Giới hạn proxy, self-invocation và lời gọi nội bộ

> **Chương:** Spring Cache  
> **Module:** DATA_CACHING

Một ứng dụng Spring Boot có phương thức `@Cacheable` để đọc sản phẩm từ database. Khi controller gọi trực tiếp qua bean do Spring quản lý, lần đầu truy vấn nguồn, những lần tiếp theo trả từ cache. Nhưng trong một nghiệp vụ khác, lập trình viên viết `this.getProduct(id)` ngay trong cùng service. Dù lời gọi trông giống hệt, database vẫn bị truy vấn liên tục và cache metrics không ghi nhận hit. Sau đó họ thêm `@CacheEvict` vào một phương thức nội bộ để xóa cache sau ghi, nhưng phương thức ấy cũng không được interceptor thực thi: người dùng tiếp tục thấy dữ liệu cũ.

Đây là giới hạn quan trọng của **Spring AOP theo cơ chế proxy**. Annotation như `@Cacheable` không biến thân phương thức Java thành một lệnh cache. Spring đặt logic cache trong **advice/interceptor ở ranh giới lời gọi đi qua proxy**. Một lời gọi nội bộ sử dụng `this`, method reference tới `this` hoặc một số lời gọi không đi qua Spring bean proxy sẽ bỏ qua advice.

Bài học thuộc **DATA_CACHING**, module thiết kế cache để giảm độ trễ và tải nguồn mà vẫn kiểm soát tính đúng đắn, độ mới và dung lượng; thực hành cache key, TTL, eviction, invalidation, chống cache stampede, cache phân tán với **Caffeine, Redis và Spring Cache**. Trong chương **Spring Cache**, mục tiêu là hiểu rõ *khi nào annotation thực sự được thực thi*, nhận diện lỗi self-invocation và chọn cấu trúc service, kiểm thử, giám sát phù hợp.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích Spring Cache hoạt động qua **Spring AOP proxy**, không phải trực tiếp do JVM nhìn thấy annotation khi thực thi method.
2. Mô tả đường đi **caller → proxy → CacheInterceptor → target method** và sự khác biệt khi `this.method()`.
3. Phân biệt JDK dynamic proxy, class-based proxy (CGLIB) cùng giới hạn đối với interface, phương thức `final`/`private` và các cách tạo object ngoài Spring.
4. Chỉ ra hậu quả của self-invocation đối với `@Cacheable`, `@CachePut` và `@CacheEvict`, đặc biệt là stale data sau ghi.
5. Thiết kế lại service bằng **bean delegation/tách command-query**, thay vì dùng mẹo truy xuất proxy khi không cần thiết.
6. Hiểu tương tác `@Cacheable` với `@Transactional`, `@Async`, `@Retryable` và chú ý thứ tự advice.
7. Kiểm thử thực sự qua Spring context để phân biệt cache hoạt động, bị bỏ qua hoặc bị lỗi key/TTL/provider.
8. Kết hợp version, transaction boundary, tenant key, Caffeine L1/Redis L2 và metrics để bảo đảm correctness.

## 2. Spring Cache gồm những thành phần nào?

Một cấu hình tối giản:

~~~java
@Configuration
@EnableCaching
public class CacheConfiguration {
    @Bean
    CacheManager cacheManager() {
        return new ConcurrentMapCacheManager("productDetails");
    }
}
~~~

`@EnableCaching` kích hoạt cơ chế xử lý caching annotations theo cấu hình Spring tương ứng. `CacheManager` cung cấp cache được đặt tên; ví dụ dùng `ConcurrentMapCacheManager` cho mục đích minh họa, không phải cấu hình production về TTL hay capacity. Với Caffeine hoặc Redis, `CacheManager` và các thuộc tính TTL/serialization được cấu hình qua provider tương ứng.

Đường gọi khi mọi thứ hoạt động:

~~~mermaid
sequenceDiagram
    participant C as Controller
    participant P as Spring AOP proxy
    participant I as CacheInterceptor
    participant K as CacheManager / Cache
    participant T as ProductService target
    participant D as Database
    C->>P: getProduct(tenant,id)
    P->>I: Intercept call
    I->>K: cache get(key)
    alt Cache hit
        K-->>I: cached value
        I-->>C: trả value, không chạy target
    else Cache miss
        K-->>I: MISS
        I->>T: invoke getProduct
        T->>D: repository.load
        D-->>T: ProductDto
        T-->>I: ProductDto
        I->>K: cache put(key,value)
        I-->>C: ProductDto
    end
~~~

Proxy chịu trách nhiệm chặn lời gọi và áp dụng advice. **Target method không tự biết cache tồn tại**; nếu bypass proxy, nó chạy như một phương thức Java bình thường.

## 3. CacheInterceptor không hoạt động với mọi lời gọi Java

Giả sử một Spring-managed service:

~~~java
@Service
public class ProductService {
    private final ProductRepository repository;

    public ProductService(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(cacheNames = "productDetails",
               key = "#p0 + ':' + #p1")
    public ProductDto getProduct(String tenantId, long id) {
        return repository.load(tenantId, id);
    }
}
~~~

Nếu một bean khác được Spring inject `ProductService` rồi gọi `getProduct(...)`, lời gọi **thường đi qua proxy** và interceptor sẽ xử lý cache. Nhưng nếu một method trong chính `ProductService` gọi lại `getProduct` bằng `this`, nó thường **không đi qua proxy**.

~~~text
Controller
   |
   v
Spring proxy(ProductService)
   |
   +--> CacheInterceptor --> target.getProduct() --> DB    [được cache]

ProductService target:
   anotherMethod()
       |
       +--> this.getProduct() --> DB                        [bỏ qua cache advice]
~~~

Spring AOP proxy là một **ranh giới kỹ thuật giữa object caller và target**, không phải biên dịch lại mọi lời gọi method trong class. Đây là kiến thức nền để hiểu self-invocation.

## 4. Self-invocation: lỗi phổ biến nhất

~~~java
@Service
public class ProductService {
    private final ProductRepository repository;

    public ProductService(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(cacheNames = "productDetails", key = "#p0 + ':' + #p1")
    public ProductDto getProduct(String tenantId, long productId) {
        return repository.load(tenantId, productId);
    }

    public ProductDto findForDisplay(String tenantId, long productId) {
        // Self-invocation: gọi trên THIS, không phải Spring proxy.
        return this.getProduct(tenantId, productId);
    }
}
~~~

Với cấu hình caching **proxy mode** thông dụng:

~~~text
Controller -> productService.getProduct(...)  -> intercepted.
Controller -> productService.findForDisplay(...)
              -> target.findForDisplay()
              -> this.getProduct(...)         -> NOT intercepted.
~~~

Vì vậy hai lần gọi `findForDisplay` có thể tạo **hai repository loads** dù `getProduct` có `@Cacheable`. Nếu sau đó một controller khác gọi `getProduct` trực tiếp qua proxy, nó mới có thể cache kết quả của đường riêng ấy.

### Hai hiểu nhầm thường gặp

**Hiểu nhầm 1:** “Cùng class đã có `@Cacheable`, nên bất kỳ chỗ nào gọi method đó đều cache.”

Không. Trong proxy mode, yếu tố quyết định là **lời gọi có qua interceptor hay không**.

**Hiểu nhầm 2:** “Method được gọi từ một method public nên Spring sẽ tự nhận ra annotation ở callee.”

Không. Proxy chặn lời gọi vào method được gọi **trên proxy**. Khi target đang thực thi rồi gọi nội bộ bằng `this`, một lời gọi mới không tự quay ra proxy.

## 5. Không chỉ chữ this: lời gọi nội bộ có nhiều hình thức

Các kiểu dưới đây có thể dẫn tới cùng bản chất bypass:

~~~java
public ProductDto display(String tenant, long id) {
    return getProduct(tenant, id); // this ngầm định.
}

public List<ProductDto> displayMany(String tenant, List<Long> ids) {
    return ids.stream()
        .map(id -> this.getProduct(tenant, id)) // this trong lambda.
        .toList();
}

public Supplier<ProductDto> lazyRead(String tenant, long id) {
    return () -> this.getProduct(tenant, id); // capture target.
}

public ProductDto readViaMethodReference(String tenant, long id) {
    LongFunction<ProductDto> load = productId -> getProduct(tenant, productId);
    return load.apply(id);
}
~~~

Nếu method/lambda được tạo bên trong target và gọi method trên **chính target**, không có cache advice mặc dù execution có thể xảy ra sau hoặc trên thread khác.

Một lời gọi qua một bean proxy khác thì khác:

~~~java
public ProductDto findForDisplay(String tenant, long id) {
    return cachedProductReader.getProduct(tenant, id);
}
~~~

Ở đây `cachedProductReader` phải thật sự là **Spring-managed proxied bean** được inject, không phải object tự tạo bằng `new`. Đừng chỉ đổi tên biến `this` thành `delegate` mà vẫn trỏ tới target không qua proxy.

## 6. @Cacheable bị bỏ qua có thể dẫn tới điều gì?

| Tình huống | Hệ quả khi bypass advice |
| --- | --- |
| Method truy vấn DB đắt | Mọi lời gọi nội bộ vẫn tải nguồn, dù kỳ vọng cache hit |
| Redis L2 chậm và nhiều JVM | Nhiều request cùng key có thể dồn xuống Redis/DB |
| `@Cacheable(sync = true)` | Không có cơ chế đồng bộ load của cache provider ở lời gọi bypass |
| Cache key có tenant/permission | Không chạy logic cache lookup/key tại điểm đó; đường query phải tự giữ quyền |
| Cache value có TTL | Không đọc cache, nên TTL không được áp cho lời gọi nội bộ ấy |
| Cache metrics | Hit/miss không phản ánh toàn bộ lời gọi target |
| Test mock gọi method trực tiếp | Có thể bỏ sót sự khác nhau giữa gọi qua proxy và gọi nội bộ |

Đôi khi bypass cache chỉ làm **chậm** hệ thống, nhưng không sai kết quả. Ngược lại, bypass `@CacheEvict` hoặc `@CachePut` có thể dẫn tới **stale dữ liệu**, nghiêm trọng hơn nhiều.

## 7. @CacheEvict khi self-invocation: lỗi freshness

~~~java
@Service
public class ProductService {
    @CacheEvict(cacheNames = "productDetails",
                key = "#p0 + ':' + #p1")
    public void invalidateProduct(String tenant, long id) {
        // Chỉ dùng như ví dụ về method annotated.
    }

    public void changePrice(String tenant, long id, long price) {
        repository.updatePrice(tenant, id, price);
        this.invalidateProduct(tenant, id); // KHÔNG qua cache advice.
    }
}
~~~

Lệnh `this.invalidateProduct(...)` chạy thân method rỗng nhưng **không kích hoạt cache eviction**. Nếu Redis/Caffeine đã lưu giá cũ, các request sau có thể tiếp tục thấy dữ liệu stale.

~~~text
T0  @Cacheable(proxy call) fill product v7.
T1  changePrice() update DB -> v8.
T2  this.invalidateProduct() -> không CacheInterceptor.
T3  @Cacheable(proxy call) HIT product v7.
~~~

**Đây không phải lỗi của Redis TTL hay Caffeine eviction.** Cache không biết database đã đổi vì advice cần xóa key đã bị bỏ qua.

### beforeInvocation và afterInvocation

`@CacheEvict` mặc định thường thực hiện eviction **sau khi method thành công**, với `beforeInvocation=true` có thể xóa trước khi method chạy. Nhưng nếu **bypass proxy**, cả hai kiểu đều không tự xảy ra:

~~~java
@CacheEvict(cacheNames = "productDetails",
            key = "#p0 + ':' + #p1",
            beforeInvocation = true)
public void evictBefore(String tenant, long id) { }
~~~

Đừng dùng `beforeInvocation=true` như “cách sửa” self-invocation. Nó chỉ thay **thời điểm advice** khi advice thực sự được gọi, còn có thể tạo race khi transaction DB chưa commit.

## 8. @CachePut khi self-invocation: bản mới không được ghi

`@CachePut` gọi target method rồi cập nhật cache với result theo policy:

~~~java
@CachePut(cacheNames = "productDetails",
          key = "#result.tenantId() + ':' + #result.id()")
public ProductDto saveProduct(ProductInput input) {
    return repository.saveAndLoad(input);
}
~~~

Nếu một method cùng bean gọi `this.saveProduct(input)`, target vẫn lưu DB nhưng **cache put advice có thể không chạy**. Lần đọc tiếp theo có thể lấy bản cũ, trừ khi có invalidation đáng tin ở nơi khác.

### Key consistency còn quan trọng hơn annotation

Ví dụ `@Cacheable` dùng `tenant:id` nhưng `@CachePut` dùng `id`, hai entry không trùng nhau. Ngay cả khi cả hai lời gọi qua proxy, cache vẫn có thể stale. Vì thế phải kiểm tra **hai điều kiện đồng thời**:

1. Lời gọi có đi qua **Spring proxy** và advice có được áp dụng không?
2. `cacheNames`, key expression, tenant, serializer và version có đúng với entry cần cập nhật không?

Không quy mọi cache hit stale cho self-invocation khi key mapping khác nhau, transaction chưa commit hoặc L1 đa JVM cũng có thể là nguyên nhân.

## 9. Những lời gọi nào có khả năng qua Spring proxy?

| Đường gọi | Có đi qua proxy? | Ghi chú |
| --- | --- | --- |
| Controller được inject bean, gọi public annotated method | Thông thường **có** | Bean phải được Spring quản lý và caching bật |
| Bean A inject bean B rồi gọi method B | Thông thường **có** | Nếu B là bean proxy phù hợp |
| Target method A gọi `this.cachedB()` | **Không** trong proxy mode | Self-invocation |
| Target method A gọi `cachedB()` không có `this` | **Không** | `this` ngầm định |
| Target tạo lambda gọi `this.cachedB()` | **Không** | Lambda giữ target, không tự chuyển proxy |
| Object được tạo bằng `new ProductService(...)` | **Không** | Không do Spring tạo/wrap |
| Constructor gọi một method annotated | **Không dựa được vào advice** | Bean/proxy chưa ở trạng thái hoàn thiện |
| Static/private method trong class | Không nên kỳ vọng proxy cache advice | Không phải lời gọi interceptable theo proxy mode thường dùng |
| Bean được gọi qua `ApplicationContext.getBean(...)` | Có thể **có** | Chỉ nếu lấy đúng proxied bean; cách phụ thuộc container này không ưu tiên |
| Tạo `new` rồi tự gọi một method trong object ấy | **Không** | Annotation không được xử lý ngoài Spring context |

Tài liệu cần tách **khả năng intercept** khỏi **cache hit**. Một method đã qua proxy vẫn có thể miss vì TTL, eviction, key khác, `condition` không thỏa, cache provider lỗi hoặc value không được lưu.

## 10. JDK dynamic proxy và class-based proxy (CGLIB)

Spring AOP có thể proxy theo **interface** hoặc theo **class**. Cả hai đều có nguyên tắc cơ bản: lời gọi phải đi qua proxy.

| Đặc điểm | JDK dynamic proxy | Class-based proxy (CGLIB) |
| --- | --- | --- |
| Mô hình | Proxy implement interface(s) | Proxy là subclass/đại diện theo class |
| Method callable từ consumer | Các method được expose qua interface của proxy | Các method có thể được proxy theo class/khả năng override |
| Inject theo implementation type | Không phải lúc nào hợp lệ nếu bean là JDK proxy | Có thể phù hợp hơn |
| `final` method trên class | Interface proxy có thể intercept call qua interface theo cấu hình | `final` không thể được subclass override/intercept theo cách đó |
| `private` method | Không qua proxy interface | Không thể override bằng subclass |
| Self-invocation | **Vẫn bypass** | **Vẫn bypass** |
| Dấu hiệu debug | Class proxy dạng `jdk.proxy...` | Thường có tên chứa `$$SpringCGLIB$$` hoặc dạng tương tự |

Ví dụ interface:

~~~java
public interface ProductReader {
    ProductDto getProduct(String tenantId, long productId);
}

@Service
public class ProductReaderImpl implements ProductReader {
    @Override
    @Cacheable(cacheNames = "productDetails",
               key = "#p0 + ':' + #p1")
    public ProductDto getProduct(String tenantId, long productId) {
        return repository.load(tenantId, productId);
    }
}
~~~

Với JDK proxy, một consumer nên inject theo `ProductReader` (interface proxy expose được), không giả định lúc nào cũng inject được `ProductReaderImpl`. Với class-based proxy, Spring có thể expose implementation type nhưng **không vì vậy mà internal `this.getProduct` được intercept**.

### proxyTargetClass = true có sửa self-invocation?

Không.

~~~java
@EnableCaching(proxyTargetClass = true)
public class CachingConfiguration { }
~~~

Lựa chọn subclass proxy chỉ thay **kiểu proxy**, không biến method call nội bộ thành external proxy call. Đây là chỗ dễ tốn công đổi cấu hình mà không sửa nguyên nhân.

## 11. final, private, static, constructor và phương thức non-public

### final method

~~~java
public class ProductService {
    @Cacheable("productDetails")
    public final ProductDto load(long id) {
        return repository.load(id);
    }
}
~~~

Với **class-based proxy**, `final` method không override được nên không thể áp advice qua override method đó. Nếu có JDK interface proxy với method tương ứng, cách intercept có thể khác; cần kiểm tra **proxy type thực tế** thay vì kết luận “mọi final đều không cache trong mọi chế độ”.

### final class

Một `final class` không thể được CGLIB subclass. Nếu cấu hình yêu cầu class-based proxy, tạo proxy có thể thất bại hoặc không đáp ứng ràng buộc. Với interface-based proxy trong trường hợp phù hợp, vẫn có thể dùng interface; hãy xác minh bằng integration test.

### private/static/constructor

Không đặt cache logic quan trọng trên method private/static hoặc lời gọi trong constructor với kỳ vọng Spring AOP proxy sẽ intercept. Private method không thể được subclass override; static method cũng không đi qua instance method proxy thông dụng; constructor chạy trong vòng đời tạo target trước khi proxy có thể phục vụ consumer.

### protected và package-private

Hỗ trợ advice cho method non-public **phụ thuộc Spring version, proxy mode và loại annotation**; không suy từ khả năng subclass của CGLIB rằng mọi `@Cacheable` non-public chắc chắn được áp. Với Spring Cache theo proxy mode, **public method được gọi từ bean khác** là thiết kế dễ dự đoán và kiểm thử nhất.

### Kotlin và các ngôn ngữ tạo final mặc định

Kotlin classes/methods thường `final` trừ khi được đánh dấu `open` hoặc được công cụ như Kotlin Spring/all-open compiler plugin xử lý phù hợp. Khi CGLIB proxy không override được, cache advice có thể không hoạt động như mong muốn. Đừng giải quyết bằng cách mở toàn bộ API không có chủ đích; chỉ cho phép override ở những service cần proxy và kiểm thử bytecode/proxy thực tế.

## 12. Interface annotation, implementation annotation và metadata

Annotation có thể được khai báo trên interface:

~~~java
public interface ProductReader {
    @Cacheable(cacheNames = "productDetails", key = "#p0 + ':' + #p1")
    ProductDto getProduct(String tenant, long id);
}
~~~

Trong cấu hình dựa trên proxy interface, Spring có thể tìm metadata đó theo các quy tắc resolution hiện hành. Nhưng khi đổi sang **class proxy hoặc AspectJ weaving**, annotation trên interface không nên được mặc nhiên coi là luôn được nhận diện theo cùng cách. Lý do: Java annotation inheritance trên interface/method không đồng nhất với class method overrides, còn từng advice infrastructure có quy tắc resolution riêng.

**Hướng thực hành dễ kiểm soát:** đặt cache annotation ở **concrete method implementation** khi ứng dụng cần linh hoạt đổi proxy/weaving, hoặc cố định chiến lược annotation và viết integration tests chứng minh behavior. Không chỉ kiểm tra annotation có tồn tại bằng reflection; hãy kiểm tra method thật sự được cache trong Spring context.

## 13. Phương án khuyến nghị: tách bean để lời gọi thật sự qua proxy

Đặt logic đọc có cache ở một bean chuyên trách; orchestration ở bean khác:

~~~java
@Service
public class CachedProductReader {
    private final ProductRepository repository;

    public CachedProductReader(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(cacheNames = "productDetails",
               key = "#p0 + ':' + #p1")
    public ProductDto getProduct(String tenant, long id) {
        return repository.load(tenant, id);
    }
}

@Service
public class ProductDisplayService {
    private final CachedProductReader reader;

    public ProductDisplayService(CachedProductReader reader) {
        this.reader = reader;
    }

    public ProductDto display(String tenant, long id) {
        // External bean call -> đi qua proxy của CachedProductReader.
        return reader.getProduct(tenant, id);
    }
}
~~~

Đường gọi lúc này:

~~~mermaid
flowchart LR
    C[Controller] --> D[ProductDisplayService bean]
    D --> P[Proxy CachedProductReader]
    P --> I[CacheInterceptor]
    I --> K[(Caffeine hoặc Redis Cache)]
    I --> T[Target reader]
    T --> DB[(Database)]
~~~

**Ưu điểm:**

1. Không lệ thuộc vào `AopContext` hoặc bean tự inject chính nó.
2. Trách nhiệm được tách: service điều phối nghiệp vụ và reader có cache.
3. Cache abstraction là một ranh giới có thể kiểm thử và đo lường riêng.
4. Sau này có thể đổi CacheManager/Caffeine/Redis mà ít ảnh hưởng orchestration.
5. Dễ đặt authorization, tenant key, transaction policy và fallback rõ ràng.

**Cẩn trọng:** không dùng bean khác chỉ để lách proxy nếu thiết kế tạo vòng phụ thuộc khó hiểu. Tách theo năng lực thật (cached reader, writer, coordinator) sẽ bền hơn.

## 14. Tách command và query để tránh cache stale khi ghi

Với nghiệp vụ có cập nhật:

~~~text
ProductQueryService
  -> @Cacheable getProduct(tenant, id)

ProductCommandService
  -> @Transactional updatePrice(...)
  -> sau commit invalidation/update cache theo cơ chế được thiết kế
~~~

Ví dụ tách biệt:

~~~java
@Service
public class ProductQueryService {
    private final ProductRepository repository;

    public ProductQueryService(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(cacheNames = "productDetails",
               key = "#p0 + ':' + #p1")
    public ProductDto get(String tenant, long id) {
        return repository.load(tenant, id);
    }
}

@Service
public class ProductCommandService {
    private final ProductRepository repository;
    private final ApplicationEventPublisher events;

    public ProductCommandService(ProductRepository repository,
                                 ApplicationEventPublisher events) {
        this.repository = repository;
        this.events = events;
    }

    @Transactional
    public void changePrice(String tenant, long id, long newPrice) {
        long committedNextVersion =
            repository.updatePrice(tenant, id, newPrice);
        events.publishEvent(new ProductChanged(tenant, id, committedNextVersion));
    }
}
~~~

Ở ví dụ, `ProductChanged` là event giả định và được **phát trong transaction** để listener ở chế độ after-commit chạy sau khi commit hoàn tất. Event có version phải tương ứng với nguồn đúng; nếu transaction rollback, listener after-commit không được gửi invalidation. Nhưng sự kiện Spring trong bộ nhớ **không tự có delivery bền vững** nếu JVM sập ngay sau commit.

### Xử lý invalidation sau commit

~~~java
@Component
public class ProductCacheInvalidator {
    private final CacheManager cacheManager;

    public ProductCacheInvalidator(CacheManager cacheManager) {
        this.cacheManager = cacheManager;
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void onChanged(ProductChanged event) {
        Cache cache = cacheManager.getCache("productDetails");
        if (cache != null) {
            cache.evict(event.tenant() + ":" + event.id());
        }
    }
}
~~~

Method listener **không cần tự gọi một annotated eviction method trong cùng object**. Nó dùng CacheManager trực tiếp vì ở đây muốn thao tác cache một cách tường minh sau commit. Đổi lại, ứng dụng phải sở hữu logic key nhất quán giữa `@Cacheable` và invalidator. Nếu dùng L1 nhiều instance, xóa cache ở JVM hiện tại **không đủ**; cần phát event vùng/cụm hoặc version invalidation.

### Lỗi còn tồn tại dù tách bean

Xóa cache sau commit vẫn có thể có **stale repopulation race**: một loader đọc version cũ trước commit và put sau eviction. Giải pháp cần source version/generation/fencing hoặc đường đọc đủ mới, không chỉ thay đổi class layout.

## 15. Dùng CacheManager/Cache trực tiếp khi cần thao tác nội bộ

Đôi khi việc tách bean tạo nhiều ceremony mà nghiệp vụ chỉ cần một `evict` nội bộ. Có thể dùng **cache API trực tiếp**:

~~~java
@Service
public class ProductCoordinator {
    private final CacheManager manager;

    public ProductCoordinator(CacheManager manager) {
        this.manager = manager;
    }

    public void localInvalidate(String tenant, long id) {
        Cache cache = manager.getCache("productDetails");
        if (cache == null) {
            throw new IllegalStateException("Unknown cache: productDetails");
        }
        cache.evict(tenant + ":" + id);
    }
}
~~~

Không có `@CacheEvict` ở method này; vì dùng `Cache.evict` trực tiếp, nó **không phụ thuộc proxy advice cho chính thao tác đó**. Tuy nhiên, quyền kiểm tra key/tenant, transaction timing, cache manager phù hợp và xử lý lỗi provider vẫn là trách nhiệm của code.

**Tránh hai cách viết key độc lập**:

~~~text
@Cacheable key = tenant + ':' + id
Cache.evict key = tenant + '-' + id
~~~

Hai bên có thể đang đụng **hai entry khác nhau**. Với hệ thống lớn, cân nhắc một `CacheKeyFactory` dùng chung hoặc tách cache interaction thành adapter có unit/integration tests. Nếu `@Cacheable` dùng `SimpleKey` mặc định, thao tác `evict("tenant:id")` thủ công cũng có thể không trùng; phải xác minh object key thực tế.

## 16. Self-injection: có thể hoạt động nhưng nhiều đánh đổi

Một workaround hay được đề xuất:

~~~java
@Service
class ProductService {
    private final ObjectProvider<ProductService> selfProvider;

    ProductService(ObjectProvider<ProductService> selfProvider) {
        this.selfProvider = selfProvider;
    }

    @Cacheable(cacheNames = "productDetails", key = "#p0")
    public ProductDto load(long id) {
        return repository.load(id);
    }

    public ProductDto display(long id) {
        return selfProvider.getObject().load(id);
    }
}
~~~

Đây là ví dụ minh họa ý tưởng lấy **Spring-managed proxy của chính bean**. Để chạy đúng, cần xem cách bean được tạo, injection, interface/class proxy, circular dependency, nullability và lifecycle. Không mặc định `ObjectProvider<ProductService>` luôn lấy được đúng loại nếu Spring chọn JDK interface proxy.

### Vì sao không ưu tiên self-injection?

- Service bị gắn chặt với Spring container, khó unit test thuần.
- Có thể tạo vòng phụ thuộc giữa bean definition hoặc vấn đề khởi tạo.
- Khi đổi proxy type/interface, code inject chính class có thể không còn đúng.
- Người đọc code phải biết `selfProvider.getObject()` được dùng nhằm kích hoạt advice.
- Dễ gây lạm dụng: mỗi lời gọi nội bộ đều phải nhớ “đi vòng”.

Với một vài hệ thống legacy, self-proxy có thể là bước chuyển tiếp đã được test. Nhưng **tách bean theo trách nhiệm** thường rõ ràng và ít rủi ro hơn.

## 17. AopContext.currentProxy(): giải pháp phụ thuộc hạ tầng

Spring AOP có API `AopContext.currentProxy()` khi **proxy exposure được cấu hình phù hợp** và lời gọi hiện tại thật sự đang trong context của proxy:

~~~java
public ProductDto display(long id) {
    ProductService proxy =
        (ProductService) AopContext.currentProxy();
    return proxy.load(id);
}
~~~

Những điều kiện/giới hạn:

1. Cần cấu hình **exposeProxy** qua AOP infrastructure phù hợp, không mặc định bật.
2. Không phải mọi đường gọi đều có current proxy: gọi ngoài context interceptor có thể ném `IllegalStateException`.
3. Cast về concrete type có thể không phù hợp nếu đang dùng JDK interface proxy.
4. Tăng phụ thuộc Spring AOP trong business code, gây khó đọc và khó test.
5. Không sửa lỗi transaction ordering, key mismatch hoặc stale loader.

**Không dùng `AopContext.currentProxy()` làm lựa chọn đầu tiên.** Nếu chỉ cần tự gọi method trong cùng class, đó thường là dấu hiệu nên tách service/adapter hoặc dùng cache API trực tiếp.

## 18. AspectJ weaving: khi nào self-invocation có thể được intercept?

Spring hỗ trợ cơ chế caching với **AspectJ mode** (khi có cấu hình/dependency và compile-time/load-time weaving phù hợp), khác với Spring proxy mode:

~~~java
@Configuration
@EnableCaching(mode = AdviceMode.ASPECTJ)
class CachingWithAspectJConfiguration { }
~~~

Với weaving, advice được tích hợp vào các join point tương ứng trong bytecode nên có thể xử lý **lời gọi nội bộ/self-invocation** theo semantics aspect. Nhưng điều này **không chỉ là thay một enum rồi xong**:

- Cần `spring-aspects` và cấu hình AspectJ weaving phù hợp với build/runtime.
- Có ảnh hưởng class loading/build, Java agent nếu load-time weaving, đóng gói và debug.
- Cần kiểm tra proxy/advice còn lại như `@Transactional`, `@Async` đang hoạt động ở mode nào.
- Không khẳng định mọi private/final/constructor method đều tự nhiên có cache advice chỉ vì đã chuyển AspectJ; phải xem join point, annotation metadata và weaving configuration.
- Tăng độ phức tạp vận hành, không sửa key correctness hoặc source freshness.

**Chỉ cân nhắc AspectJ khi yêu cầu intercept nội bộ là có chủ đích và chi phí tái cấu trúc lớn**, có integration tests và người vận hành hiểu được weaving. Với phần lớn service Spring Boot thông thường, tách bean dễ bảo trì hơn.

## 19. @Transactional và @Cacheable: hai lớp advice khác nhau

Một method có thể có cả:

~~~java
@Transactional(readOnly = true)
@Cacheable(cacheNames = "productDetails", key = "#p0 + ':' + #p1")
public ProductDto get(String tenant, long id) {
    return repository.load(tenant, id);
}
~~~

**Cần phân biệt:**

- `@Transactional` có thể mở một transaction/connection khi advice thực thi.
- `@Cacheable` kiểm tra cache và có thể **không gọi target method** nếu hit.
- Việc transaction bắt đầu trước hay sau cache check **phụ thuộc thứ tự advice/interceptor** và cấu hình.
- Khi self-invocation bypass proxy, cả cache advice và transaction advice của callee đều có thể bị bỏ qua.

### Ví dụ lời gọi nội bộ bypass cả hai

~~~java
public ProductDto getForOrder(String tenant, long id) {
    return this.loadUnderTransaction(tenant, id);
}

@Transactional(readOnly = true)
@Cacheable(cacheNames = "productDetails", key = "#p0 + ':' + #p1")
public ProductDto loadUnderTransaction(String tenant, long id) {
    return repository.load(tenant, id);
}
~~~

Trong proxy mode, `this.loadUnderTransaction` không được intercept như lời gọi external. Nếu method caller `getForOrder` chưa có transaction, bạn không thể kỳ vọng transaction annotation ở callee tự mở transaction. Nếu caller đã nằm trong một transaction khác, callee vẫn chạy trong transaction **đang tồn tại**, nhưng annotation riêng của callee (ví dụ `REQUIRES_NEW`) không được áp như bạn tưởng.

### Không so “cache hit” với “transaction thành công”

Một cached value có thể được trả **mà không chạy code đọc DB trong target**. Nếu bạn cần transaction cho thao tác **ngoài** việc đọc cache, không nên đặt logic transaction quan trọng chỉ trong method `@Cacheable` có khả năng bị skip khi hit. Tách giao dịch nghiệp vụ khỏi cache lookup.

## 20. Thứ tự transaction–cache: commit mới là ranh giới đúng

Tình huống có write:

~~~java
@Transactional
@CacheEvict(cacheNames = "productDetails", key = "#p0 + ':' + #p1")
public void update(String tenant, long id, long price) {
    repository.updatePrice(tenant, id, price);
}
~~~

Đừng mặc nhiên cho rằng vì `@CacheEvict` chạy “sau method”, nó chắc chắn chạy **sau database commit**. Với hai advice transaction và cache, **thứ tự advice** có thể khiến cache eviction được thực thi trước lúc transaction advice commit, tùy cấu hình.

Một race:

~~~text
T1  Transaction writer update DB nhưng chưa commit.
T2  Cache bị evict.
T3  Reader miss -> đọc DB version cũ đã commit -> cache version cũ.
T4  Writer COMMIT version mới.
T5  Reader HIT cache version cũ.
~~~

Giải pháp phù hợp có thể là:

1. **Event sau commit** qua `@TransactionalEventListener(AFTER_COMMIT)`, nếu failure gap chấp nhận được.
2. **Transaction-aware cache manager/decorator** khi đáp ứng semantics cần hoãn cache operations, kèm kiểm chứng provider và operation.
3. **Transactional outbox/CDC** để sự kiện invalidation bền với transaction nguồn.
4. **Version-aware read/publish** và generation fencing chống stale loader.

Không đủ chỉ gọi `@CacheEvict(beforeInvocation=true)` hay dịch method sang bean khác. Thời điểm commit, khả năng mất event và race khi reader repopulate phải được thiết kế riêng.

### AFTER_COMMIT cũng không phải exactly-once

Nếu DB commit thành công nhưng JVM sập trước khi listener gửi Redis event, dữ liệu cache remote vẫn có thể stale. `@TransactionalEventListener` giúp ràng buộc thời điểm **trong tiến trình**, không tự cung cấp durable event delivery. Outbox/CDC và consumer retry/reconciliation là lựa chọn khi contract không chấp nhận mất thông báo.

## 21. @Async và lời gọi nội bộ

Spring `@Async` thường cũng dựa vào proxy:

~~~java
@Service
public class ProductRefreshService {
    @Async("refreshExecutor")
    public CompletableFuture<Void> refreshOne(String tenant, long id) {
        doRefresh(tenant, id);
        return CompletableFuture.completedFuture(null);
    }

    public void refreshBatch(String tenant, List<Long> ids) {
        for (long id : ids) {
            this.refreshOne(tenant, id); // Bypass @Async proxy.
        }
    }
}
~~~

Kỳ vọng “refresh chạy nền” nhưng self-invocation khiến `refreshOne` chạy **ngay trên thread caller**, trừ những cơ chế async khác nằm trong thân method. Một batch lớn có thể chiếm HTTP thread hoặc transaction hiện tại, tạo tải nguồn và GC không dự kiến.

### @Async kết hợp @Cacheable có nhiều bẫy hơn

- Cần xác định interceptor nào chạy trước: cache nhìn result dạng `CompletableFuture` hay value khi complete, theo Spring version/CacheManager.
- Callback chạy thread nào? `@Transactional` và security context có được propagate không?
- Lỗi là exception ném tại lời gọi, hay `CompletableFuture` completed exceptionally?
- Một caller cancel future có vô tình cancel load chung trong `AsyncLoadingCache` không?
- Có source timeout, bounded executor, retry budget để tránh cache stampede sau refresh không?

**Không suy từ tên annotation rằng cache, transaction và async “tự phối hợp”.** Dùng rõ một service điều phối, một cached reader và một async worker khi cần, rồi integration test đường actual.

## 22. @Retryable, @Validated và các lời khuyên AOP khác

Những annotation khác cũng có thể được triển khai qua proxy hoặc method interception. `@Retryable`, `@Validated`, custom aspects, security hoặc metrics advice đều có **ranh giới** và **thứ tự** riêng.

Ví dụ một method chứa `@Retryable` để xử lý lỗi source:

~~~java
@Retryable(retryFor = TransientDataAccessException.class)
@Cacheable(cacheNames = "productDetails", key = "#p0")
public ProductDto read(long id) {
    return repository.load(id);
}
~~~

Nếu `this.read(id)`, các advice ở method đó có thể bị bỏ qua trong proxy mode: code không còn tự retry hoặc cache như kỳ vọng. Nếu gọi qua proxy, thứ tự **retry → cache** hay **cache → retry** ảnh hưởng số lần cache lookup và liệu retry chỉ bọc source load hay toàn bộ advice.

Không khẳng định thứ tự chỉ từ thứ tự annotation viết trên method. Thứ tự advisor có thể chịu ảnh hưởng của `@Order`, proxy configuration, library và phiên bản; phải quan sát runtime và có test rõ số lượt source calls/cache lookups.

### Authorization không được chỉ nằm ở method có thể cache hit nếu scope sai

Giả sử `@Cacheable` trả dữ liệu user khi cache hit **trước khi target method có kiểm tra quyền bên trong thân method**. Nếu cache key không chứa authorization scope và quyền không được kiểm tra ở proxy layer trước cache hit, một cache hit có thể bypass kiểm tra nằm trong method. Đây không chỉ là vấn đề self-invocation: **cache có thể bỏ qua thân method theo thiết kế**.

Hãy bảo đảm quyền được kiểm tra trên mỗi request tại ranh giới phù hợp, key phản ánh tenant/permission/market/locale khi chúng ảnh hưởng result, và policy đáp ứng quyền bị thu hồi. Không dùng cache hit rate để biện minh trả dữ liệu sai người.

## 23. @Cacheable condition và unless: method có thể không cache dù qua proxy

Phải phân biệt **không qua proxy** với **qua proxy nhưng cache operation bỏ qua**:

~~~java
@Cacheable(
    cacheNames = "productDetails",
    key = "#p0 + ':' + #p1",
    condition = "#p1 > 0",
    unless = "#result == null"
)
public ProductDto read(String tenant, long id) {
    return repository.load(tenant, id);
}
~~~

- `condition` được đánh giá trước khi thực hiện cache operation, có thể tắt caching theo tham số.
- `unless` được đánh giá dựa trên result sau khi target method chạy, có thể ngăn lưu kết quả.
- Cache miss do TTL/eviction hoặc cache provider unavailable có thể làm source được gọi dù proxy có hoạt động.
- Null value semantics khác nhau tùy provider/Spring wrapper; không mặc định Redis/Caffeine xử lý `null` giống nhau.

Nếu một test thấy source được gọi hai lần, phải kiểm tra **proxy, key, cache name, condition/unless, expiration và store failure**, không kết luận ngay self-invocation.

### sync = true thay đổi semantics loading

~~~java
@Cacheable(cacheNames = "productDetails",
           key = "#p0 + ':' + #p1",
           sync = true)
public ProductDto load(String tenant, long id) {
    return repository.load(tenant, id);
}
~~~

`sync=true` yêu cầu caching provider phối hợp load cùng key khi miss; với Caffeine phù hợp có thể giảm các loader song song trong cùng JVM. Nhưng vẫn cần nguồn timeout/concurrency limit, nó không tự điều phối toàn cụm Redis và không giải quyết self-invocation.

Trong Spring Cache, `sync=true` có các giới hạn như không dùng `unless` cùng operation, thường chỉ một cache được chỉ định và không kết hợp tùy ý với các cache operations khác trên method. Kiểm tra Spring version/provider thực tế; đừng dùng nó như một cấu hình “thêm vào đâu cũng được”.

## 24. Proxy đúng nhưng key sai: phân biệt hai loại lỗi

Spring Cache có **key generation**. Với một method có một tham số và không khai báo key, mặc định thường dùng tham số đó làm key; với nhiều tham số, mặc định dùng `SimpleKey` chứa các tham số:

~~~java
@Cacheable("productDetails")
public ProductDto read(String tenant, long id) {
    return repository.load(tenant, id);
}
~~~

Nếu method khác dùng:

~~~java
@CacheEvict(cacheNames = "productDetails", key = "#p0 + ':' + #p1")
public void evict(String tenant, long id) { }
~~~

thì key `SimpleKey(tenant, id)` **khác** string `tenant + ":" + id`. Cả hai lời gọi có thể đi qua proxy đúng mà việc xóa vẫn không đụng entry đã lưu.

### Một chiến lược thống nhất

~~~java
@Cacheable(cacheNames = "productDetails",
           key = "#p0 + ':' + #p1")
public ProductDto read(String tenant, long id) {
    return repository.load(tenant, id);
}

@CacheEvict(cacheNames = "productDetails",
            key = "#p0 + ':' + #p1")
public void evict(String tenant, long id) { }
~~~

Hoặc dùng một `KeyGenerator` custom được cấu hình chung, với unit tests cho tenant/locale/schema. Không đưa raw token/secret vào key; nếu quyền ảnh hưởng response, cần định nghĩa authorization boundary đúng.

### SpEL và parameter names

`#p0`, `#p1` hoặc `#a0`, `#a1` thường tránh phụ thuộc metadata tên tham số ở compile-time. Biểu thức `#tenantId` cần metadata tên tham số có thể truy xuất qua Spring/Java configuration thích hợp. Nếu key expression sai, ứng dụng có thể gặp lỗi cache invocation hoặc dùng entry khác kỳ vọng.

**Tách vấn đề:** bypass proxy thì key expression không được xử lý; còn method qua proxy nhưng expression sai thì advice có chạy mà lấy/lưu sai key hoặc ném lỗi.

## 25. Tên cache, CacheManager và tầng cache thực tế

Một ứng dụng có thể có:

~~~text
caffeineCacheManager -> productDetails trong RAM JVM.
redisCacheManager    -> productDetails ở Redis chia sẻ.
~~~

Nếu một bean dùng `@Cacheable(cacheNames="productDetails", cacheManager="caffeineCacheManager")` còn invalidator gọi `cacheManager.getCache("productDetails")` trên Redis manager, ứng dụng có thể **xóa sai tầng** dù key đúng và lời gọi qua proxy.

Chọn manager tường minh:

~~~java
@Cacheable(
    cacheNames = "productDetails",
    cacheManager = "redisCacheManager",
    key = "#p0 + ':' + #p1"
)
public ProductDto read(String tenant, long id) {
    return repository.load(tenant, id);
}
~~~

### CompositeCacheManager không tự tạo cache hai tầng

`CompositeCacheManager` của Spring chủ yếu tìm cache theo **tên qua các CacheManager theo thứ tự**, không mặc nhiên tạo pipeline **Caffeine L1 miss → Redis L2 → database → populate hai tầng**. Caching nhiều tầng cần adapter/service điều phối với TTL, invalidation và version semantics riêng.

Nếu triển khai L1+L2:

- Spring proxy có thể intercept một method rồi gọi Cache abstraction custom.
- Cache abstraction đó phải chủ động điều phối cả hai tầng.
- Self-invocation bỏ qua proxy **ngay từ đầu** thì CacheInterceptor không chạy ở tầng nào.
- Redis L2 dùng chung không tự invalidation Caffeine tại mọi JVM.

## 26. Chẩn đoán runtime: bean đang dùng có thật là proxy?

Trong môi trường debug/test:

~~~java
import org.springframework.aop.support.AopUtils;

@Component
class ProxyInspector {
    ProxyInspector(ProductQueryService reader) {
        System.out.println("Bean type: " + reader.getClass());
        System.out.println("isAopProxy: " + AopUtils.isAopProxy(reader));
        System.out.println("isJdkProxy: " +
            AopUtils.isJdkDynamicProxy(reader));
        System.out.println("isCglibProxy: " +
            AopUtils.isCglibProxy(reader));
    }
}
~~~

Ví dụ dùng để điều tra, không nên log quá nhiều internals trên production hot path. `isAopProxy=true` chỉ chứng minh bean đang là **AOP proxy**, không chứng minh cache advice match method: proxy có thể được tạo bởi transaction/security hoặc custom advice khác.

### Ba tầng xác minh

1. **Infrastructure:** `@EnableCaching` đã có? CacheManager/cacheResolver và cache name đúng?
2. **Invocation:** caller có nhận Spring proxied bean? Có `this`, tạo object bằng `new`, final/private/non-public, hoặc đổi JDK/CGLIB?
3. **Cache operation:** key, condition/unless, provider read/write, null, TTL và eviction có cho phép hit không?

Nếu cần debug sâu, dùng log có chọn lọc của Spring caching/AOP và instrumentation repository/cache adapter theo phiên bản thực. Không suy từ một log “bean is proxy” rằng mọi phương thức đều cache đúng.

## 27. Kiểm thử qua Spring context, không chỉ gọi object bằng new

Unit test:

~~~java
var service = new ProductService(fakeRepository);
service.getProduct("acme", 42L);
service.getProduct("acme", 42L);
~~~

Object tạo bằng `new` **không được Spring wrap bằng proxy**. Đoạn này chỉ test thân method/nguồn; nó **không chứng minh annotation cache đang hoạt động**.

### Cấu hình thử nghiệm tối giản

~~~java
@Configuration
@EnableCaching(proxyTargetClass = true)
class ProxyCacheTestConfig {
    @Bean
    CacheManager cacheManager() {
        return new ConcurrentMapCacheManager("products");
    }

    @Bean
    CountingSource countingSource() {
        return new CountingSource();
    }

    @Bean
    DemoCacheService demoCacheService(CountingSource source) {
        return new DemoCacheService(source);
    }
}

final class CountingSource {
    private final AtomicInteger count = new AtomicInteger();
    String load() {
        return "value-" + count.incrementAndGet();
    }
    int calls() {
        return count.get();
    }
    void reset() {
        count.set(0);
    }
}

class DemoCacheService {
    private final CountingSource source;

    DemoCacheService(CountingSource source) {
        this.source = source;
    }

    @Cacheable(cacheNames = "products", key = "#p0")
    public String cached(long id) {
        return source.load();
    }

    public String viaThis(long id) {
        return this.cached(id);
    }
}
~~~

Ví dụ giả định các import Spring/JUnit và `AtomicInteger` được bổ sung trong file test thật. `DemoCacheService` không phải final và `cached` public, non-final để class proxy có thể intercept.

### Test external call và self-invocation đối chứng

~~~java
@SpringJUnitConfig(ProxyCacheTestConfig.class)
class ProxyCacheBehaviorTest {
    @Autowired DemoCacheService service;
    @Autowired CountingSource source;
    @Autowired CacheManager cacheManager;

    @BeforeEach
    void clearState() {
        source.reset();
        cacheManager.getCache("products").clear();
    }

    @Test
    void externalCallsAreCached() {
        assertEquals("value-1", service.cached(42L));
        assertEquals("value-1", service.cached(42L));
        assertEquals(1, source.calls());
    }

    @Test
    void internalCallsBypassCacheAdvice() {
        assertEquals("value-1", service.viaThis(42L));
        assertEquals("value-2", service.viaThis(42L));
        assertEquals(2, source.calls());
    }
}
~~~

**Kỳ vọng:** external `service.cached` qua proxy làm một load; hai `service.viaThis` calls đi vào target và `this.cached` tạo hai load. Test này chứng minh ranh giới proxy, không chỉ sự có mặt của annotation.

**Phạm vi và giới hạn:** cần `spring-test`/JUnit và imports. Với cache provider khác, phải cách ly keyspace và cache state; không xóa production. Nếu test dùng shared context hoặc dữ liệu đã nạp ở test khác, cần setup/cleanup đủ để không nhiễu. Test chưa chứng minh TTL/Redis serialization, commit hay multi-JVM.

## 28. Test @CacheEvict bị bypass: chứng minh stale data

Mở rộng service:

~~~java
class EvictionDemoService {
    private final MutableSource source;

    EvictionDemoService(MutableSource source) {
        this.source = source;
    }

    @Cacheable(cacheNames = "products", key = "#p0")
    public String read(long id) {
        return source.read(id);
    }

    @CacheEvict(cacheNames = "products", key = "#p0")
    public void invalidate(long id) { }

    public void updateAndSelfEvict(long id, String updated) {
        source.update(id, updated);
        this.invalidate(id); // Bypass CacheInterceptor.
    }
}
~~~

`MutableSource` là nguồn giả định. Trong integration test:

~~~text
1. read(42) qua proxy -> cache "old".
2. updateAndSelfEvict(42,"new") qua proxy.
3. target source update; this.invalidate(42) -> no eviction.
4. read(42) qua proxy -> HIT "old", dữ liệu stale.
5. invalidate(42) qua proxy bên ngoài.
6. read(42) qua proxy -> MISS, loader đọc "new".
~~~

Sau khi test chứng minh bug, hãy viết test **cho phiên bản refactor**: writer gọi bean khác có advice hoặc dùng `CacheManager`/outbox đúng lúc sau commit. Mục tiêu là **request sau ghi không thấy version sai**, không chỉ “annotation được gắn vào method”.

## 29. Test @Transactional và @Async ở ranh giới self-invocation

### Transaction boundary

Với `@Transactional(propagation = REQUIRES_NEW)` trên callee:

~~~text
External bean -> callee proxy -> REQUIRES_NEW theo interceptor.
Same bean -> this.callee()   -> callee chạy trực tiếp;
                               propagation của callee không áp dụng.
~~~

Một test chỉ assert `TransactionSynchronizationManager.isActualTransactionActive()` là **chưa đủ** nếu caller đã có transaction: cả đường self-invocation vẫn thấy transaction của caller. Cần kiểm tra transaction identity, rollback độc lập, connection/boundary hoặc hành vi savepoint phù hợp DB/provider.

### Async boundary

~~~text
External bean -> @Async proxy method -> chạy trên executor đã cấu hình.
Same bean -> this.asyncMethod()       -> chạy trên caller thread,
                                        trừ khi thân method tự offload.
~~~

Đo thread name/executor task count hoặc dùng latch/future để điều khiển tiến độ, thay vì `Thread.sleep(50)` dễ làm CI flaky. Chú ý `@Async` có thể bị bỏ qua nếu phương thức không proxy được hoặc Spring async chưa được bật/config đúng.

### Multiple advice

Với `@Cacheable` + `@Transactional`, test ít nhất:

- Lần đọc thứ hai có bỏ qua repository thật không?
- Transaction có bắt đầu ngay cả khi cache hit không? Điều đó phụ thuộc advice ordering.
- Exception nguồn có bị đổi sai thành `ABSENT` hoặc cache null không?
- Sau commit, key/tầng được invalidated đúng và source loader không ghi lùi?
- Lời gọi nội bộ có bypass cả cache/transaction advice không?

**Không gộp các câu hỏi này thành một test chỉ assert một lần repository được gọi.**

## 30. Logging, metrics và traces giúp phát hiện proxy bypass

| Chỉ số / nguồn | Câu hỏi trả lời |
| --- | --- |
| Cache hit/miss theo cache group | Có lookup nào thực sự qua CacheInterceptor không? |
| `repository.load.count` | Số lượt source load thật |
| `cache.load.duration` | Thời gian các cache loaders chạy |
| HTTP p95/p99 từng endpoint | Endpoint nội bộ có chậm bất thường không? |
| Redis GET/SET QPS | Có thật sự dùng remote cache không? |
| Caffeine `recordStats()` | L1 cache lookup/hit/eviction ra sao? |
| JVM CPU, allocations, GC và DB pool | Bypass có làm tăng source/GC/connection pressure? |
| Cache invalidation applied | Evict/put advice và event có thực sự làm việc không? |
| Stale version reject/RYW incidents | Có request trả bản sai sau ghi không? |

### Một tình huống đáng nghi

~~~text
Endpoint A: 5.000 req/s.
Repository.load: 5.000 calls/s.
Caffeine productDetails hits: gần như 0.
Nhiều request liên tục hỏi cùng product keys.
~~~

Có thể do self-invocation, nhưng cũng có thể vì cache chưa bật, key mỗi request khác nhau, `condition=false`, TTL quá ngắn, provider ghi lỗi hoặc value null. Cần **trace một request từ controller vào bean**, quan sát actual proxy, cache name/key và đường gọi `this`.

### Quy tắc đo

- Không lấy số repository loads làm số cache misses; lời gọi bypass không sinh cache miss event.
- Phân biệt Caffeine L1 hit và Redis L2 hit **có điều kiện trên L1 miss**.
- Không dùng raw cache key/user ID/token làm metric labels cardinality cao.
- Chia metrics theo endpoint và cache group; aggregate hit rate có thể che một endpoint bypass.
- Trong nhiều JVM/region, kiểm tra từng instance và invalidation lag, không kết luận từ một JVM.

## 31. Chẩn đoán theo cây quyết định

~~~mermaid
flowchart TD
    A[Method có @Cacheable nhưng luôn chạy repository?] --> B{Caching infrastructure bật?}
    B -->|Không| B1[Bật @EnableCaching / kiểm tra CacheManager]
    B -->|Có| C{Bean do Spring quản lý và là proxy phù hợp?}
    C -->|Không| C1[Không dùng new; kiểm tra bean registration/proxy type]
    C -->|Có| D{Caller đi qua proxy?}
    D -->|Không - this/constructor/lambda| D1[Tách bean hoặc dùng Cache API trực tiếp]
    D -->|Có| E{Method có thể intercept?}
    E -->|Không| E1[Kiểm tra final/private/visibility/interface]
    E -->|Có| F{Cache advice match và key đúng?}
    F -->|Không| F1[Kiểm tra annotation, condition, SpEL, cache name]
    F -->|Có| G{Value được lưu và tồn tại khi đọc lại?}
    G -->|Không| G1[TTL, eviction, unless, null, provider errors]
    G -->|Có| H[Đo lại hit/miss và request path]
~~~

### Các bước xử lý lần lượt

1. Tạo **test tối thiểu qua Spring context** với một source counter, không bắt đầu bằng tuning Redis.
2. Xác minh bean trong controller là proxied bean, không bị khởi tạo bằng `new`.
3. Đặt breakpoint/log tại method caller, phân biệt `this.cached()` và `cachedReader.cached()` qua injected proxy.
4. Kiểm tra method public, không final nếu dùng class proxy, đúng interface khi dùng JDK proxy.
5. Kiểm tra `@EnableCaching` và manager/cache name, key/SpEL/condition/unless.
6. Kiểm tra read/write cache provider, TTL/eviction, serialization và failure handling.
7. Kiểm tra transaction commit/invalidation nếu vấn đề là **stale data**, không chỉ cache miss.
8. Chỉ sau khi đường gọi đúng mới tối ưu hit rate, TTL, eviction hoặc async loader.

## 32. Case study: giảm DB QPS nhưng giữ cache cũ sau update

**Bối cảnh giả định:**

~~~text
Spring Boot có:
  ProductService.getProduct -> @Cacheable Redis productDetails.
  ProductService.evictProduct -> @CacheEvict Redis productDetails.
  ProductService.changePrice -> @Transactional, gọi this.evictProduct.
Traffic: 4.000 GET/s, 20 update/s.
Redis L2 TTL: 10 phút; Caffeine L1 tại nhiều JVM.
~~~

### Biểu hiện

Đường GET từ controller gọi `getProduct` qua proxy có hit rate cao, nên DB QPS giảm. Nhưng sau đổi giá, GET vẫn trả giá cũ tới 10 phút ở một số JVM. Nhóm cho rằng Redis eviction policy không hiệu quả, định giảm TTL xuống 5 giây.

### Phân tích

1. Controller gọi `getProduct` qua proxy, nên **đường đọc có cache thực sự**.
2. `changePrice` gọi `this.evictProduct`, không qua proxy; Redis entry **không được xóa**.
3. Ngay cả nếu Redis entry được xóa, Caffeine L1 **ở JVM khác** có thể vẫn giữ value cũ.
4. Invalidation nếu xảy ra trước commit có thể khiến loader nạp lại DB version cũ.
5. Một query giá trị dẫn xuất (ví dụ pricing summary) có thể dùng key khác và cần invalidation thêm.

### Cách khắc phục từng bước

1. Tách `ProductCommandService` và `ProductCacheInvalidator`; phát event sau commit hoặc dùng outbox.
2. Test `@CacheEvict` qua proxy hoặc thao tác `CacheManager` trực tiếp với key/manager thống nhất.
3. Bảo đảm invalidation L1 ở các JVM khác qua event/reconciliation hoặc version check.
4. Với user vừa cập nhật giá, dùng version barrier để không thấy value thấp hơn commit.
5. Đo Redis GET/hit, L1 hit, origin QPS, commit-to-invalidation lag và stale incidents.
6. Chỉ sau đó mới điều chỉnh TTL/capacity theo cost/freshness thật.

**Bài học:** một hệ thống có hit rate cao vẫn có thể **trả sai dữ liệu**, vì advice xóa cache không chạy hoặc chỉ chạy tại một tầng. Tối ưu TTL không giải quyết ranh giới proxy.

## 33. Những bẫy thêm khi kết hợp nhiều bean, transaction và async

### Bean được tạo trong @Bean method

Nếu object thực sự được đăng ký làm Spring bean và được container post-process/proxy, lời gọi qua bean được inject có thể nhận advice. Nhưng nếu code giữ một **tham chiếu raw object riêng** do bạn tự tạo rồi gọi nó, tham chiếu ấy không tự trở thành proxy. Khi debug, so actual object identity/type tại điểm gọi, không chỉ xem object có tạo ra trong một `@Configuration` hay không.

### @PostConstruct và khởi tạo sớm

Đừng dùng `@PostConstruct` để self-call một method `@Cacheable` rồi kỳ vọng cache đã hoạt động. Proxy có thể chưa sẵn sàng tại thời điểm target đang khởi tạo, và self-invocation vẫn bypass. Nếu cần warm-up, đặt trong một lifecycle component khác chỉ chạy khi bean đã sẵn sàng, có concurrency limit và phiên bản cache đúng.

### @Scheduled

Method được scheduler gọi có thể được gọi theo infrastructure riêng. Nhưng nếu trong thân method scheduled có `this.cachedMethod()`, đó vẫn là **lời gọi nội bộ** không tự đi qua cache proxy. Hãy thiết kế scheduled coordinator riêng gọi cached reader bean hoặc thao tác cache API tường minh.

### @EventListener và listener transaction

Đừng giả định gọi method annotated khác trong **cùng event listener class** sẽ kích hoạt `@CacheEvict` hoặc `@Transactional`. Nếu listener đã nhận event sau commit, thao tác cache cần được thực hiện qua một bean proxy khác hoặc CacheManager trực tiếp. Cần xử lý event duplicate, consumer failure và source version.

### @Async thread-local

Ngay cả khi đi qua proxy và async thực sự, transaction/security/trace contexts của request không tự nhiên đi theo task nếu framework không propagate. Cache key phải chứa tenant/context cần thiết, không dựa vào ThreadLocal có thể trống hoặc rò từ task trước.

## 34. So sánh các hướng giải quyết self-invocation

| Phương án | Ưu điểm | Đánh đổi | Khi cân nhắc |
| --- | --- | --- | --- |
| **Tách cached reader sang bean khác** | Rõ ràng, dễ test, đúng nguyên tắc proxy | Thêm bean/interface | **Mặc định nên ưu tiên** |
| **CacheManager / Cache API trực tiếp** | Không phụ thuộc advice cho thao tác tường minh | Tự quản key, TTL, failure, transaction timing | Invalidation/coordinator đặc biệt |
| **Self-injection / ObjectProvider** | Ít refactor ở code legacy | Cycle/type/lifecycle issues | Bước chuyển tiếp có integration tests |
| **AopContext.currentProxy()** | Có thể gọi current proxy nếu cấu hình đúng | Phụ thuộc AOP internals và calling context | Hiếm khi thật sự cần |
| **AspectJ weaving** | Có thể intercept self-invocation theo join points | Build/runtime weaving và debug phức tạp | Nhu cầu intercept nội bộ rộng |
| **Custom cache service/adapter** | Kiểm soát freshness, version, multi-layer | Phải tự kiểm thử protocol | Cache L1/L2, RYW, giao dịch phức tạp |

Không có lý do chuyển toàn bộ ứng dụng sang AspectJ chỉ vì hai method gọi nhau trong một class. Cũng không nên dùng **self-injection** làm convention cho mọi service: business code bị gắn với chi tiết cách tạo proxy.

### Quy tắc chọn giải pháp

1. Nếu vấn đề chỉ là **cấu trúc lời gọi**, tách bean.
2. Nếu cần **DB commit và invalidation đáng tin**, dùng after-commit event/outbox cùng cache adapter.
3. Nếu cần **read-your-writes/source version**, kiểm tra version trên đường đọc thay vì trông annotation một mình.
4. Nếu vấn đề là **key/CacheManager/TTL**, sửa đúng nơi đó; thay proxy không giúp.
5. Nếu muốn advice trên nhiều lời gọi nội bộ, đánh giá AspectJ như quyết định kiến trúc độc lập.

## 35. Ma trận lỗi Spring Cache trong thực tế

| Kịch bản | Kỳ vọng |
| --- | --- |
| Controller gọi `@Cacheable` qua bean proxy | Advice chạy nếu infrastructure/method đúng |
| Cùng bean gọi `this.cached()` | Cache advice tại callee bị bypass |
| Lambda trong bean gọi `this.cached()` | Vẫn là self-invocation |
| `@CacheEvict` gọi qua `this` | Eviction advice bị bỏ qua, có nguy cơ stale |
| `@CachePut` gọi qua `this` | Không tự update cache bằng result |
| Đổi `proxyTargetClass=true` | Không chữa self-invocation |
| CGLIB cần override final method | Không thể intercept qua override |
| JDK proxy mà inject concrete class | Có thể lỗi injection/type |
| Private/static method muốn cache | Không trông vào proxy advice |
| Gọi từ constructor/`@PostConstruct` | Không dựa vào cache advice của lời gọi nội bộ |
| Tạo object bằng `new` | Không được Spring proxy |
| `condition=false` hoặc `unless=true` | Có thể miss/không lưu dù qua proxy |
| `@Cacheable` và `@CacheEvict` dùng key khác | Evict không trúng entry |
| Caffeine manager A, evict Redis manager B | L1 còn stale |
| `@Transactional(REQUIRES_NEW)` qua `this` | Propagation của callee bị bypass |
| `@Async` qua `this` | Chạy trên caller thread nếu code không tự offload |
| Cache hit bỏ qua quyền check trong method body | Nguy cơ rò dữ liệu nếu authorization nằm sai tầng |
| Invalidation after commit nhưng event bị mất | Remote cache có thể stale, cần reconciliation |
| Loader v8 hoàn thành sau commit/evict v9 | Cần fencing/version-aware publication |
| L1 hết TTL nhưng Redis L2 còn bản cũ | Có thể nạp lại stale nếu thiếu minVersion |
| `@Cacheable(sync=true)` bị bypass | Không dùng load coalescing của provider |
| Unit test new service | Không đo proxy behavior |
| Integration test external và self | Xác minh ranh giới AOP đúng |

## 36. Bài tập tình huống có đáp án gợi ý

### Bài A — Lời gọi nội bộ

`summary()` trong `ProductService` gọi `this.getProduct(id)`, trong khi `getProduct` có `@Cacheable`. Controller gọi `summary()` hai lần. Vì sao DB vẫn được truy vấn?

**Gợi ý:** proxy chỉ intercept lời gọi vào bean qua proxy; `this.getProduct` ở target bỏ qua advice. Tách cached reader thành bean khác.

### Bài B — Chuyển proxyTargetClass

Nhóm đổi `@EnableCaching(proxyTargetClass=true)` để lời gọi nội bộ cũng cache. Điều gì thực sự thay đổi?

**Gợi ý:** kiểu proxy có thể chuyển sang class-based, nhưng **self-invocation vẫn bypass**. Cần sửa đường đi lời gọi.

### Bài C — CacheEvict không xóa

`updatePrice` ghi DB xong rồi gọi `this.evictProduct()`, method `@CacheEvict`. Người dùng vẫn thấy giá cũ. Có nên tăng TTL?

**Gợi ý:** không; TTL dài có thể tăng stale window. Cần eviction thật qua proxy/CacheManager, đúng key/tầng và sau commit.

### Bài D — Test bằng new

Unit test dùng `new CachedProductService(fakeRepository)`, gọi method hai lần vẫn load nguồn hai lần. Có khẳng định Spring Cache hỏng không?

**Gợi ý:** không. Không có Spring-managed proxy. Viết integration test với `@EnableCaching` và CacheManager.

### Bài E — final method

Bean dùng class-based proxy, method `load()` là `final` và được annotate `@Cacheable`. Có thể override method này để intercept không?

**Gợi ý:** không. CGLIB không override final method. Chuyển method/service có khả năng proxy hoặc cân nhắc interface proxy khi phù hợp.

### Bài F — JDK proxy và kiểu inject

Service implement `ProductReader`, controller inject `ProductReaderImpl`. Sau khi bật JDK proxy, injection thất bại. Cách xử lý?

**Gợi ý:** inject qua interface `ProductReader` hoặc chủ đích dùng class-based proxy; đổi proxy không tự chữa self-invocation.

### Bài G — Transaction propagation

Một method đang trong transaction gọi `this.saveRequiresNew()`; callee có `@Transactional(REQUIRES_NEW)`. Có chắc mở transaction độc lập không?

**Gợi ý:** không. Bypass interceptor của callee nên propagation riêng không áp dụng. Gọi qua proxied bean khác hoặc transaction API tường minh.

### Bài H — Async nội bộ

`refreshBatch` gọi `this.refreshOne` có `@Async`. Tại sao request thread vẫn chờ cả batch?

**Gợi ý:** self-invocation bỏ qua async proxy, method chạy trong caller trừ khi tự offload. Tách async worker bean.

### Bài I — Cache key không đồng nhất

`@Cacheable` dùng key mặc định cho `(tenant,id)` còn `@CacheEvict` dùng String `tenant + ':' + id`. Cả hai qua proxy. Có evict đúng entry không?

**Gợi ý:** thường không; `SimpleKey(tenant,id)` khác String. Dùng chung KeyGenerator/SpEL và test.

### Bài J — Race transaction

Writer có `@Transactional` và `@CacheEvict` trên cùng method. Reader miss sau eviction nhưng trước commit, nạp version cũ. Đây có phải self-invocation?

**Gợi ý:** không nhất thiết. Có thể là race transaction–eviction. Thiết kế after-commit invalidation/outbox cùng version fencing.

### Bài K — Redis có chữa proxy không?

Sau chuyển CacheManager từ Caffeine sang Redis, developer kỳ vọng `this.cached()` sẽ được cache vì Redis shared. Đúng không?

**Gợi ý:** không. Redis không thay đổi ranh giới Spring proxy.

### Bài L — condition và unless

Method được gọi qua proxy, `condition="#p0 > 0"` và `unless="#result == null"`. Một số request vẫn gọi nguồn liên tục. Có chắc do self-invocation?

**Gợi ý:** không; operation có thể không được cache theo expression/result. Kiểm tra input, return value và key.

### Bài M — sync=true không cứu DB

16 request gọi `this.getProduct(id)`; callee có `@Cacheable(sync=true)`. Có chắc chỉ một source load không?

**Gợi ý:** không. Bypass advice nghĩa là không đi vào cơ chế coalescing của provider. Sau khi sửa đường gọi vẫn cần source load budget cho nhiều key/JVM.

### Bài N — Quyền trên cache hit

`getProfile` chỉ kiểm tra quyền **bên trong thân method**, `@Cacheable` trả ngay khi hit và key chỉ có profile ID. Có nguy cơ gì?

**Gợi ý:** cache hit có thể bỏ qua quyền check trong thân method, dẫn tới lộ dữ liệu. Kiểm tra authorization trên mỗi request tại boundary phù hợp; key phản ánh tenant/permission.

### Bài O — Caffeine đa JVM

Redis L2 đã xóa product v8 sau commit v9, nhưng JVM B còn Caffeine v8. Thêm `@CacheEvict` vào writer A là đủ không?

**Gợi ý:** không. L1 local từng JVM cần event/reconciliation/TTL và version barrier khi consistency yêu cầu.

### Bài P — Tìm nguyên nhân cache bị bypass

Repository QPS tăng sau refactor; Caffeine hits giảm nhưng Redis không lỗi. Những số đo nào phân biệt self-invocation với key churn?

**Gợi ý:** proxy identity và call graph, CacheInterceptor trace, `this` path, actual cache get/miss, key cardinality, condition/unless, write errors và test external-vs-self.

## 37. Checklist triển khai production

- [ ] `@EnableCaching`/cache infrastructure và CacheManager được xác minh trong Spring context.
- [ ] Cached method quan trọng được gọi qua **Spring-managed proxy**, không phải `this`.
- [ ] Không tạo service bằng `new` rồi kỳ vọng cache advice.
- [ ] Biết proxy type JDK/CGLIB, interface được expose và kiểu bean đang inject.
- [ ] Tránh `private`/`final`/`static`/constructor cho method mong đợi class proxy advice.
- [ ] Với Kotlin/non-public method, xác minh proxy compatibility theo Spring version và bytecode.
- [ ] Không đổi `proxyTargetClass=true` với kỳ vọng tự sửa self-invocation.
- [ ] Ưu tiên tách cached reader/command/coordinator thành bean có trách nhiệm rõ.
- [ ] Nếu dùng self-injection/AopContext/AspectJ, có lý do, cấu hình và integration tests.
- [ ] `@Cacheable`, `@CachePut`, `@CacheEvict` dùng cùng CacheManager, cache name, key, tenant scope.
- [ ] Kiểm tra key mặc định `SimpleKey` và key String custom không bị lẫn.
- [ ] SpEL `#p0`/`#p1`, `condition`/`unless` được test với input/result thật.
- [ ] Null, `ABSENT`, `EMPTY` và exception có ngữ nghĩa riêng; không cache timeout thành dữ liệu vắng mặt.
- [ ] Caffeine L1, Redis L2 có TTL, capacity, version và metrics riêng, không tự suy CompositeCacheManager là two-level cache.
- [ ] Method `@CacheEvict`/`@CachePut` không bị bypass khi writer thay đổi DB.
- [ ] `@Transactional` propagation của callee không bị self-invocation làm mất.
- [ ] `@Async`/`@Retryable` có executor/retry budget và được test qua proxy.
- [ ] Không suy thứ tự advisor từ thứ tự các annotation viết trên method.
- [ ] Invalidation/update sau commit đúng contract; outbox khi cần event bền.
- [ ] Loader cũ không ghi lùi bản mới sau invalidation; có generation/fencing nếu yêu cầu.
- [ ] Multi-JVM/region L1 nhận invalidation hoặc có reconciliation/version check.
- [ ] Request yêu cầu read-your-writes từ chối cache thấp hơn committed version.
- [ ] Quyền được xác minh ở boundary chạy trên **mọi request**, không chỉ trong method có thể bị cache hit bỏ qua.
- [ ] Có integration test external proxy, self-invocation, eviction, transaction, async, key mismatch và provider failure.
- [ ] Đo cache hit/miss, origin QPS, Redis/Caffeine activity, GC/CPU, p95/p99 và stale data.
- [ ] Không dùng raw key, token, PII hoặc ID cardinality cao làm metric labels.

## Tổng kết

**Spring Cache annotations hoạt động thông qua advice**, phổ biến nhất là **Spring AOP proxy**. Một controller hoặc bean khác gọi `@Cacheable` qua Spring-managed proxy có thể nhận cache hit và chỉ tải nguồn khi cần; nhưng **self-invocation** như `this.getProduct()` không đi qua proxy nên cache advice tại callee bị bỏ qua. Hệ quả không chỉ là hiệu năng: `@CacheEvict` và `@CachePut` nội bộ có thể không cập nhật cache, khiến người dùng nhận bản dữ liệu cũ. Cùng nguyên tắc proxy cũng đáng kiểm tra với `@Transactional`, `@Async` và các advice khác.

Hãy ưu tiên **tách cached reader và service điều phối thành các Spring beans có ranh giới rõ ràng** hoặc dùng `CacheManager` trực tiếp khi cần thao tác tường minh. Khi chẩn đoán, phân biệt **lời gọi không qua proxy**, **qua proxy nhưng key/condition/provider sai**, và **cache stale dù eviction có chạy**. Với dữ liệu cập nhật, cần xác minh **transaction commit, event invalidation, Caffeine L1/Redis L2, source version và read-your-writes**, không chỉ hit rate. **Integration tests đi qua Spring context** và metrics theo endpoint là bằng chứng thực tế để đồng thời cải thiện độ trễ và bảo đảm tính đúng đắn của dữ liệu.
