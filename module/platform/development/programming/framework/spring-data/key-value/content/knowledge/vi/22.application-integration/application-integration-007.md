# Phân biệt dùng KeyValue làm kho chính với dùng Spring Cache

Spring Data KeyValue và Spring Cache đều làm việc với dữ liệu dạng key–value, nhưng chúng giải quyết hai bài toán khác nhau. **Spring Data KeyValue là lớp truy cập dữ liệu**: ứng dụng lưu, đọc, cập nhật, xóa entity qua repository hoặc `KeyValueTemplate`. **Spring Cache là lớp cache ở ranh giới phương thức**: ứng dụng giữ lại kết quả của một lời gọi để lần gọi sau có thể dùng lại mà không thực hiện lại công việc.

Khi dùng KeyValue làm kho chính, dữ liệu trong đó là nguồn có thẩm quyền của nghiệp vụ. Khi dùng Spring Cache, dữ liệu cache là bản sao có thể hết hạn hoặc bị xóa và cần được tái tạo từ nguồn dữ liệu chính. Hai công nghệ có thể dùng cùng lúc: repository lưu dữ liệu chính, còn cache tăng tốc các đường đọc thường xuyên.

## Khác nhau ở mục đích và hợp đồng

| Tiêu chí | Spring Data KeyValue | Spring Cache |
|---|---|---|
| Mục đích | Truy cập và quản lý dữ liệu domain | Lưu tạm kết quả để giảm công việc lặp lại |
| API chính | `KeyValueRepository`, `KeyValueOperations`, `KeyValueTemplate` | `CacheManager`, `Cache`, `@Cacheable`, `@CachePut`, `@CacheEvict` |
| Đơn vị dữ liệu | Entity/value được định vị bằng keyspace và key | Kết quả của một lời gọi phương thức được định vị bằng cache name và cache key |
| Vòng đời | Theo chính sách lưu trữ của adapter/backend và nghiệp vụ | Theo TTL, eviction và chính sách của cache provider |
| Khi không có entry | Repository/template trả trạng thái không tìm thấy hoặc kết quả rỗng | Cache miss; phương thức được thực thi để lấy kết quả |
| Vai trò dữ liệu | Có thể là nguồn dữ liệu chính nếu backend đáp ứng yêu cầu | Thường là bản sao có thể tái tạo |
| Truy vấn | CRUD, criteria, keyspace, sort/paging tùy adapter | Tra cứu cache theo key; không thay thế query repository tổng quát |

Tên gọi key–value không có nghĩa hai abstraction có cùng ngữ nghĩa. Keyspace của Spring Data KeyValue tổ chức entity; cache name của Spring Cache phân nhóm các kết quả cache. ID của entity và cache key cũng không nhất thiết là cùng một giá trị.

## Dùng Spring Data KeyValue làm kho dữ liệu chính

Khi repository là nơi ứng dụng lưu trạng thái nghiệp vụ, service đọc và ghi dữ liệu qua repository. Ví dụ entity sản phẩm:

~~~java
import java.math.BigDecimal;

import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("products")
public class Product {

    @Id
    private String id;

    private String name;
    private BigDecimal price;

    protected Product() {
    }

    public Product(String id, String name, BigDecimal price) {
        this.id = id;
        this.name = name;
        this.price = price;
    }

    public String getId() {
        return id;
    }

    public String getName() {
        return name;
    }

    public BigDecimal getPrice() {
        return price;
    }
}
~~~

Repository khai báo kiểu domain và ID:

~~~java
import org.springframework.data.keyvalue.repository.KeyValueRepository;

public interface ProductRepository
        extends KeyValueRepository<Product, String> {
}
~~~

Với Map adapter, cấu hình repository và template có thể được khai báo như sau:

~~~java
import java.util.concurrent.ConcurrentHashMap;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.keyvalue.core.KeyValueAdapter;
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.data.keyvalue.core.KeyValueTemplate;
import org.springframework.data.keyvalue.core.SpelQueryEngine;
import org.springframework.data.map.MapKeyValueAdapter;
import org.springframework.data.map.repository.config.EnableMapRepositories;

@Configuration
@EnableMapRepositories(basePackages = "com.example.catalog")
public class KeyValueStoreConfiguration {

    @Bean
    KeyValueAdapter keyValueAdapter() {
        return new MapKeyValueAdapter(
                ConcurrentHashMap.class,
                new SpelQueryEngine()
        );
    }

    @Bean
    KeyValueOperations keyValueTemplate(KeyValueAdapter adapter) {
        return new KeyValueTemplate(adapter);
    }
}
~~~

Đây là cấu hình minh họa cho Map adapter trong một tiến trình. Khi dùng backend khác, thay adapter bằng implementation tương ứng và xác minh các repository cùng template được nối với đúng bean lưu trữ.

Service sử dụng repository cho thao tác lưu và đọc:

~~~java
import java.util.Optional;

import org.springframework.stereotype.Service;

@Service
public class ProductService {

    private final ProductRepository repository;

    public ProductService(ProductRepository repository) {
        this.repository = repository;
    }

    public Product save(Product product) {
        return repository.save(product);
    }

    public Optional<Product> findById(String id) {
        return repository.findById(id);
    }

    public void delete(String id) {
        repository.deleteById(id);
    }
}
~~~

Trong ví dụ, `products` là keyspace và `id` là key. Dữ liệu được lưu theo hợp đồng của adapter đang cấu hình. Nếu adapter là `MapKeyValueAdapter`, dữ liệu nằm trong bộ nhớ tiến trình: nó có thể phục vụ lưu trữ trong thời gian chạy nhưng không tự tồn tại sau khi tiến trình dừng và không tự chia sẻ giữa nhiều instance. Vì vậy, muốn dùng KeyValue làm kho chính cho dữ liệu cần bảo toàn, phải chọn adapter/backend có độ bền, backup, khả năng phục hồi và tính nhất quán đáp ứng yêu cầu nghiệp vụ.

Spring Data KeyValue cung cấp abstraction truy cập dữ liệu; bản thân abstraction không cam kết mọi adapter đều durable, transactional hoặc phân tán.

## Dùng Spring Cache để tăng tốc đường đọc

Spring Cache đặt cache quanh lời gọi phương thức. Ứng dụng đánh dấu phương thức cần cache, sau đó một cache provider được cấu hình để giữ kết quả. Ví dụ dùng Caffeine:

~~~java
import java.time.Duration;

import com.github.benmanes.caffeine.cache.Caffeine;
import org.springframework.cache.CacheManager;
import org.springframework.cache.annotation.EnableCaching;
import org.springframework.cache.caffeine.CaffeineCacheManager;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
@EnableCaching
public class CacheConfiguration {

    @Bean
    CacheManager cacheManager() {
        CaffeineCacheManager manager =
                new CaffeineCacheManager("products");

        manager.setCaffeine(
                Caffeine.newBuilder()
                        .maximumSize(10_000)
                        .expireAfterWrite(Duration.ofMinutes(5))
        );

        return manager;
    }
}
~~~

Ví dụ cần dependency Caffeine và Spring Cache integration tương ứng. Caffeine chỉ là provider được chọn trong ví dụ; Spring Cache có thể tích hợp provider khác. TTL và giới hạn kích thước trong đoạn mã là chính sách của Caffeine, không phải thuộc tính chung được bảo đảm bởi mọi implementation Spring Cache.

Service có thể cache kết quả đọc từ repository:

~~~java
import org.springframework.cache.annotation.CacheEvict;
import org.springframework.cache.annotation.CachePut;
import org.springframework.cache.annotation.Cacheable;
import org.springframework.stereotype.Service;

@Service
public class CachedProductService {

    private final ProductRepository repository;

    public CachedProductService(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(cacheNames = "products", key = "#id")
    public Product findById(String id) {
        return repository.findById(id).orElse(null);
    }

    @CachePut(cacheNames = "products", key = "#result.id")
    public Product save(Product product) {
        return repository.save(product);
    }

    @CacheEvict(cacheNames = "products", key = "#id")
    public void delete(String id) {
        repository.deleteById(id);
    }
}
~~~

Ba annotation có ý nghĩa khác nhau:

- `@Cacheable`: kiểm tra cache trước; nếu có entry phù hợp thì trả kết quả cache, nếu miss thì gọi phương thức và lưu kết quả theo cache key.
- `@CachePut`: luôn gọi phương thức rồi cập nhật cache bằng kết quả trả về.
- `@CacheEvict`: loại bỏ entry cache theo key hoặc xóa toàn bộ cache khi dùng `allEntries = true`.

Cache key trong ví dụ là ID vì phương thức tìm kiếm chỉ phụ thuộc vào ID. Nếu kết quả còn phụ thuộc tenant, locale, quyền truy cập hoặc tham số khác, key phải chứa đủ các yếu tố đó để không trả dữ liệu của ngữ cảnh này cho ngữ cảnh khác.

## Hai công nghệ có thể phối hợp

Một kiến trúc phổ biến là repository giữ nguồn dữ liệu chính, Spring Cache giữ bản sao của một số kết quả đọc:

~~~mermaid
flowchart TD
    A["Request"] --> B["ProductService"]
    B --> C{"Cache hit?"}
    C -->|Có| D["Trả cached Product"]
    C -->|Không| E["ProductRepository"]
    E --> F["Spring Data KeyValue"]
    F --> G["KeyValueAdapter / primary store"]
    G --> H["Product"]
    H --> I["Ghi kết quả vào cache"]
    I --> D
    B --> J["Save / Delete"]
    J --> K["Repository cập nhật primary store"]
    K --> L["CachePut / CacheEvict"]
~~~

Đường đọc theo cache-aside:

1. Service yêu cầu sản phẩm theo ID.
2. Spring Cache tìm cache key tương ứng.
3. Nếu cache hit, service nhận kết quả mà không gọi repository.
4. Nếu cache miss, phương thức gọi repository để đọc nguồn chính.
5. Kết quả được đưa vào cache rồi trả cho caller.

Đường ghi phải cập nhật nguồn chính và xử lý entry cache liên quan. Có thể dùng `@CachePut` để thay entry bằng kết quả mới hoặc `@CacheEvict` để buộc lần đọc sau lấy lại từ repository.

Nếu không cần cache hoặc dữ liệu thay đổi quá thường xuyên, chỉ dùng repository sẽ đơn giản hơn. Thêm cache cũng đồng nghĩa phải quản lý stale data, invalidation, TTL và hành vi khi cache provider lỗi.

## Không nhầm KeyValue keyspace với cache name

Ví dụ entity có:

```java
@KeySpace("products")
public class Product {
    @Id
    private String id;
}
```

Trong khi cache dùng:

```java
@Cacheable(cacheNames = "productDetails", key = "#id")
public Product findDetails(String id) {
    // Đọc dữ liệu chính.
}
```

Hai tên có thể giống hoặc khác nhau, nhưng chúng thuộc hai hệ thống namespace độc lập:

| Thành phần | Ví dụ | Ý nghĩa |
|---|---|---|
| KeyValue keyspace | `products` | Nhóm entity Product trong adapter |
| KeyValue key | `P-100` | Định danh bản ghi trong keyspace |
| Cache name | `productDetails` | Nhóm kết quả được cache |
| Cache key | `P-100` | Định danh kết quả trong cache |

Một cache key có thể dùng cùng giá trị với entity ID, nhưng đó là lựa chọn thiết kế. Nếu cache chứa kết quả tìm kiếm theo danh mục, key phải biểu diễn đủ điều kiện tìm kiếm, không thể chỉ dùng ID của một entity.

## Rủi ro stale data và invalidation

Cache có thể trả dữ liệu cũ khi nguồn chính đã thay đổi mà entry cache chưa được cập nhật hoặc xóa. Ví dụ:

1. Request A đọc Product P-100; cache lưu giá 100.
2. Request B cập nhật giá trong repository thành 120.
3. Cache không được cập nhật hoặc xóa.
4. Request C nhận giá 100 từ cache.

Để giảm rủi ro:

- Cập nhật hoặc xóa cache sau khi thao tác ghi nguồn chính thành công.
- Đặt TTL phù hợp với mức độ chấp nhận dữ liệu cũ.
- Khi cập nhật một entity làm thay đổi nhiều query result, cân nhắc xóa cả nhóm cache liên quan.
- Dùng event sau commit nếu cần đảm bảo cache chỉ được invalidated sau khi transaction nguồn chính commit.
- Với nhiều instance, chọn cache provider và cơ chế invalidation có thể chia sẻ giữa các instance.
- Không lưu object mutable dùng chung nếu nhiều caller có thể sửa trạng thái trong cache.

`@CacheEvict` mặc định thực hiện eviction sau khi phương thức hoàn tất thành công. Tuy nhiên, nếu phương thức chạy trong transaction, thứ tự giữa cache interceptor và transaction commit cần được thiết kế rõ. Với yêu cầu nhất quán chặt, hãy phối hợp invalidation sau commit hoặc dùng cơ chế đồng bộ phù hợp với backend.

TTL là giới hạn thời gian một entry được giữ, không phải bảo đảm dữ liệu luôn mới. TTL dài giảm số lần đọc nguồn chính nhưng tăng khoảng thời gian dữ liệu cũ có thể được trả về; TTL ngắn cải thiện freshness nhưng giảm cache hit.

## Cache miss, lỗi cache và khả năng phục hồi

Cache là lớp tối ưu nên ứng dụng thường cần xác định hành vi khi cache miss hoặc provider không sẵn sàng:

| Tình huống | Hướng xử lý |
|---|---|
| Cache miss | Đọc nguồn chính, sau đó có thể nạp lại cache |
| Entry hết hạn | Đọc lại nguồn chính và làm mới entry |
| Cache provider tạm lỗi | Xác định có fallback đọc nguồn chính hay trả lỗi |
| Nguồn chính lỗi | Không được xem cache là nguồn thay thế nếu dữ liệu cần tính chính xác |
| Cache bị xóa toàn bộ | Cho phép cache warm-up dần hoặc chủ động nạp lại |
| Cache chứa dữ liệu cũ | Invalidate, refresh hoặc chờ TTL theo chính sách |

Không nên dựa vào cache để bảo đảm duy nhất, tính toàn vẹn hoặc durability của dữ liệu nghiệp vụ. Nếu cache bị mất hoàn toàn, ứng dụng vẫn phải có khả năng khôi phục trạng thái từ nguồn chính.

## Proxy và cách gọi phương thức có cache

Spring Cache annotations thường được áp dụng qua Spring AOP proxy. Vì vậy, lời gọi từ một phương thức trong cùng object tới một phương thức khác trên chính object đó (self-invocation) thường không đi qua proxy và không kích hoạt interception như lời gọi từ bean khác.

Ví dụ:

~~~java
public Product loadForPage(String id) {
    return this.findById(id); // self-invocation có thể bỏ qua cache proxy
}
~~~

Nếu muốn cache được áp dụng, hãy gọi phương thức qua bean được Spring quản lý từ một collaborator khác hoặc tách logic cache vào một service riêng. Cũng cần bảo đảm method và bean đáp ứng điều kiện proxy của cấu hình đang dùng.

## Chọn công nghệ theo vai trò dữ liệu

| Nhu cầu | Lựa chọn phù hợp |
|---|---|
| Lưu entity, CRUD theo ID/keyspace | Spring Data KeyValue |
| Cần repository và truy vấn theo criteria | Spring Data KeyValue, tùy khả năng adapter |
| Cache kết quả phương thức để giảm truy cập nguồn chính | Spring Cache |
| Cần TTL, eviction, giới hạn kích thước | Spring Cache với provider hỗ trợ chính sách đó |
| Cần dữ liệu tồn tại sau restart | Adapter/backend bền vững; không mặc định dùng Map adapter |
| Cần cache dùng chung giữa nhiều instance | Provider cache phân tán hoặc cache backend dùng chung |
| Cần dữ liệu cache có thể mất và tái tạo | Spring Cache |
| Cần bảo toàn dữ liệu nghiệp vụ và khôi phục sau sự cố | Kho chính có durability, backup và recovery phù hợp |

Một ứng dụng có thể dùng Spring Data KeyValue cho dữ liệu chính và Spring Cache cho một phần kết quả đọc. Cũng có thể chỉ dùng một trong hai nếu nhu cầu đơn giản. Quyết định phải dựa trên yêu cầu về durability, consistency, truy vấn, latency và khả năng vận hành.

## Kiểm thử tích hợp và vận hành

Với Spring Data KeyValue làm kho chính, kiểm thử:

1. Lưu entity và đọc lại bằng cùng ID.
2. Cập nhật rồi xác nhận giá trị mới được lưu.
3. Xóa entity và xác nhận không còn.
4. Kiểm tra keyspace và ID được phân giải đúng.
5. Nếu cần durability, khởi động lại ứng dụng hoặc adapter/backend rồi xác minh dữ liệu còn tồn tại.

Với Spring Cache, kiểm thử:

1. Lần gọi đầu cache miss và gọi nguồn chính.
2. Lần gọi sau cùng key cache hit và không gọi lại nguồn chính.
3. `@CachePut` thay entry bằng kết quả mới.
4. `@CacheEvict` loại bỏ entry để lần đọc sau nạp lại.
5. TTL và eviction theo cấu hình provider.
6. Cache key tách biệt đúng tenant hoặc tham số ảnh hưởng kết quả.
7. Self-invocation không vô tình làm test hiểu nhầm annotation đã được áp dụng.
8. Hành vi khi cache provider hoặc nguồn chính không sẵn sàng.

Nếu dùng cả hai, cần kiểm thử luồng ghi nguồn chính và invalidation cache, bao gồm trường hợp transaction rollback và nhiều instance. Theo dõi cache hit ratio, eviction, latency và lỗi provider; đồng thời theo dõi dung lượng keyspace và heap nếu primary store dùng Map adapter.

## Kết luận

Spring Data KeyValue quản lý entity và thao tác lưu trữ qua repository/template; Spring Cache giữ kết quả phương thức để giảm công việc đọc lặp lại. Chọn KeyValue làm kho chính khi adapter/backend đáp ứng yêu cầu lưu trữ và phục hồi. Chọn Spring Cache cho bản sao có thể hết hạn, bị eviction và tái tạo. Khi phối hợp, hãy giữ repository làm nguồn dữ liệu có thẩm quyền, cập nhật hoặc invalidate cache sau khi ghi thành công, thiết kế cache key đầy đủ và kiểm thử tính nhất quán theo vòng đời ứng dụng.
