# Phân biệt lưu trữ đối tượng với bộ nhớ đệm Spring Cache

Khi một dịch vụ cần đọc thông tin sản phẩm nhiều lần, ta có thể lưu sản phẩm trong một kho dữ liệu dạng khóa–giá trị và cũng có thể dùng Spring Cache để giữ kết quả đọc gần nơi xử lý. Hai cơ chế có thể cùng xuất hiện trong một ứng dụng, thậm chí cùng dùng Redis hoặc bộ nhớ trong, nhưng chúng giải quyết hai trách nhiệm khác nhau:

- **Spring Data KeyValue** cung cấp mô hình và API để lưu, tìm, cập nhật, xóa dữ liệu theo keyspace và khóa của đối tượng.
- **Spring Cache** cung cấp một lớp trừu tượng để lưu tạm kết quả của thao tác, thường là kết quả trả về của phương thức, nhằm tránh thực hiện lại công việc tốn kém.

Muốn chọn đúng, cần xem dữ liệu nào là trạng thái ứng dụng cần quản lý và dữ liệu nào chỉ là bản sao có thể tạo lại.

## 1. Lưu trữ đối tượng với Spring Data KeyValue

Spring Data KeyValue ánh xạ đối tượng Java vào một kho khóa–giá trị thông qua một adapter. Mỗi loại đối tượng được tổ chức trong một **keyspace**; mỗi đối tượng trong keyspace được nhận diện bằng một **ID**. Keyspace giúp phân vùng dữ liệu theo loại hoặc mục đích, còn ID xác định một bản ghi cụ thể.

Ví dụ, ứng dụng quản lý sản phẩm có thể đặt các đối tượng Product trong keyspace products:

~~~java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

import java.math.BigDecimal;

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

Repository cung cấp API CRUD quen thuộc:

~~~java
import org.springframework.data.keyvalue.repository.KeyValueRepository;

public interface ProductRepository
        extends KeyValueRepository<Product, String> {
}
~~~

Để repository được tạo, ứng dụng còn phải bật cơ chế repository cho loại store đang dùng và cung cấp adapter tương ứng. Interface trên mô tả hợp đồng thao tác với Product; nó không tự chọn backend lưu trữ.

Một dịch vụ có thể lưu, đọc và xóa bản ghi thông qua repository:

~~~java
Product saved = productRepository.save(
    new Product("p-100", "Bàn phím cơ", new BigDecimal("1250000"))
);

Product product = productRepository.findById("p-100")
    .orElseThrow();

productRepository.deleteById("p-100");
~~~

Ở mức thấp hơn, **KeyValueTemplate** và giao diện **KeyValueOperations** cho phép thao tác trực tiếp với keyspace, ID và kiểu đối tượng. Cách này hữu ích khi cần kiểm soát thao tác lưu trữ chi tiết hơn hoặc khi repository chưa biểu đạt được nhu cầu của ứng dụng.

Điểm quan trọng là Spring Data KeyValue mô tả cách ứng dụng làm việc với dữ liệu. **Adapter quyết định dữ liệu thực sự được lưu ở đâu và có những khả năng nào.** Adapter dựa trên Map phù hợp cho học tập, thử nghiệm hoặc dữ liệu tạm trong một tiến trình. Nó không tự cung cấp độ bền qua lần khởi động lại, chia sẻ dữ liệu giữa nhiều instance hay khả năng truy vấn như một cơ sở dữ liệu đầy đủ. Với adapter kết nối một kho bên ngoài, độ bền, tính sẵn sàng, khả năng truy vấn và tính nhất quán phụ thuộc vào kho đó cùng cấu hình triển khai.

Vì vậy, một repository KeyValue có thể đóng vai trò nơi lưu trạng thái ứng dụng nếu adapter được chọn đáp ứng yêu cầu vận hành. Bản thân tên Spring Data KeyValue không phải cam kết rằng dữ liệu sẽ tồn tại bền vững.

## 2. Bộ nhớ đệm với Spring Cache

Spring Cache tập trung vào việc giữ kết quả để tái sử dụng. Ứng dụng khai báo một hoặc nhiều cache thông qua **CacheManager**; mỗi cache có tên riêng và lưu các giá trị theo khóa cache. Khóa thường được tạo từ tham số phương thức bằng quy tắc mặc định hoặc biểu thức SpEL.

Spring Cache hỗ trợ các annotation thường dùng:

- **@Cacheable**: kiểm tra cache trước khi chạy phương thức. Nếu tìm thấy giá trị tương ứng, Spring trả lại giá trị đó; nếu chưa có, phương thức được chạy và kết quả trả về được đưa vào cache.
- **@CachePut**: luôn chạy phương thức rồi đưa kết quả mới vào cache. Annotation này phù hợp khi cần cập nhật giá trị cache sau thao tác ghi.
- **@CacheEvict**: xóa một mục hoặc toàn bộ mục trong cache khi dữ liệu không còn phù hợp.

Ví dụ sau bật caching và dùng ConcurrentMapCacheManager cho một cache trong bộ nhớ:

~~~java
import org.springframework.cache.CacheManager;
import org.springframework.cache.annotation.EnableCaching;
import org.springframework.cache.concurrent.ConcurrentMapCacheManager;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
@EnableCaching
public class CacheConfiguration {

    @Bean
    CacheManager cacheManager() {
        return new ConcurrentMapCacheManager("productById");
    }
}
~~~

Dịch vụ đọc sản phẩm có thể dùng @Cacheable:

~~~java
import org.springframework.cache.annotation.Cacheable;
import org.springframework.stereotype.Service;

@Service
public class ProductQueryService {

    private final ProductRepository productRepository;

    public ProductQueryService(ProductRepository productRepository) {
        this.productRepository = productRepository;
    }

    @Cacheable(cacheNames = "productById", key = "#id")
    public Product findById(String id) {
        return productRepository.findById(id)
            .orElseThrow(() ->
                new IllegalArgumentException("Không tìm thấy sản phẩm: " + id));
    }
}
~~~

Khi lời gọi đi qua Spring proxy, lần đọc đầu tiên với ID p-100 sẽ chạy thân phương thức và truy vấn repository. Nếu lời gọi thành công, kết quả được lưu trong cache productById với khóa p-100. Lần gọi tiếp theo với cùng khóa có thể nhận kết quả từ cache mà không cần gọi repository.

~~~mermaid
flowchart TD
    A[Caller gọi findById] --> B[Spring Cache kiểm tra cache]
    B -->|Có kết quả| C[Trả kết quả đã lưu]
    B -->|Cache miss| D[Chạy thân phương thức]
    D --> E[ProductRepository]
    E --> F[KeyValueAdapter]
    F --> G[(Kho khóa–giá trị)]
    G --> H[Nhận Product]
    H --> I[Lưu kết quả vào cache]
    I --> C
~~~

ConcurrentMapCacheManager trong ví dụ chỉ là lựa chọn đơn giản cho môi trường phát triển hoặc minh họa. Nó không tự cung cấp TTL, giới hạn dung lượng hay cache dùng chung giữa nhiều tiến trình. Với môi trường thực tế, cần chọn provider phù hợp, chẳng hạn Caffeine hoặc Redis, rồi cấu hình chính sách hết hạn, dung lượng, tuần tự hóa và chia sẻ cache theo nhu cầu. Các chính sách này phụ thuộc provider; annotation Spring Cache không tự áp đặt một chính sách TTL thống nhất cho mọi loại cache.

## 3. So sánh hai cơ chế

| Khía cạnh | Spring Data KeyValue | Spring Cache |
|---|---|---|
| Mục tiêu | Quản lý dữ liệu dạng khóa–giá trị của ứng dụng | Giảm chi phí khi lặp lại thao tác bằng cách tái sử dụng kết quả |
| Đơn vị được quản lý | Đối tượng hoặc bản ghi trong keyspace | Giá trị trả về của thao tác, thường là phương thức |
| Định danh | Keyspace kết hợp với ID của đối tượng | Tên cache kết hợp với khóa cache |
| API tiêu biểu | KeyValueRepository, KeyValueTemplate, KeyValueOperations | Cache, CacheManager, @Cacheable, @CachePut, @CacheEvict |
| Cách đọc | Ứng dụng chủ động gọi repository hoặc template | Spring kiểm tra cache khi phương thức được gọi qua cơ chế caching |
| Cách ghi và xóa | Ứng dụng thực hiện thao tác lưu, cập nhật hoặc xóa dữ liệu | Ứng dụng cập nhật hoặc loại bỏ bản sao cache theo chính sách |
| Truy vấn | Phụ thuộc adapter và khả năng truy vấn được hỗ trợ | Chủ yếu tra cứu theo khóa cache; không thay thế API truy vấn miền |
| Vòng đời | Theo nghiệp vụ và thao tác quản lý dữ liệu của ứng dụng | Theo chính sách hết hạn, thay thế, xóa và dung lượng của cache provider |
| Độ bền | Do kho lưu trữ và cấu hình adapter quyết định | Không được bảo đảm bởi abstraction; phụ thuộc provider và cấu hình |
| Khi mất dữ liệu | Có thể làm mất trạng thái ứng dụng nếu đây là nơi lưu chính | Thường có thể tính toán hoặc đọc lại từ nguồn dữ liệu |

Tên gọi hoặc công nghệ lưu trữ không quyết định vai trò. Một adapter KeyValue và một cache provider đều có thể dùng Map hoặc Redis. Dù vậy, hợp đồng sử dụng vẫn khác nhau: repository quản lý bản ghi theo mô hình dữ liệu; cache quản lý bản sao kết quả theo tên cache và khóa.

## 4. Phối hợp lưu trữ và cache

Một thiết kế thường gặp là dùng repository làm nơi đọc/ghi dữ liệu, còn Spring Cache tăng tốc các truy vấn lặp lại. Khi đó, luồng đọc và ghi cần phối hợp:

1. Khi đọc, Spring Cache tìm kết quả theo khóa. Nếu cache miss, phương thức truy vấn repository và kết quả được lưu vào cache.
2. Khi cập nhật, ứng dụng ghi dữ liệu mới qua repository rồi cập nhật hoặc xóa mục cache tương ứng.
3. Khi xóa, ứng dụng xóa bản ghi trong repository và loại bỏ mục cache để lần đọc sau không nhận dữ liệu cũ.

Ví dụ dùng @CachePut để thay giá trị cache sau khi lưu và @CacheEvict để loại bỏ cache sau khi xóa:

~~~java
import org.springframework.cache.annotation.CacheEvict;
import org.springframework.cache.annotation.CachePut;
import org.springframework.stereotype.Service;

@Service
public class ProductCommandService {

    private final ProductRepository productRepository;

    public ProductCommandService(ProductRepository productRepository) {
        this.productRepository = productRepository;
    }

    @CachePut(cacheNames = "productById", key = "#result.id")
    public Product save(Product product) {
        return productRepository.save(product);
    }

    @CacheEvict(cacheNames = "productById", key = "#id")
    public void delete(String id) {
        productRepository.deleteById(id);
    }
}
~~~

Với @CachePut, phương thức vẫn chạy và giá trị trả về được đưa vào cache. Biểu thức #result.id lấy ID từ đối tượng trả về. Với @CacheEvict, mục cache có khóa tương ứng được xóa sau khi phương thức xóa hoàn tất thành công theo cấu hình mặc định.

Ví dụ này minh họa việc đồng bộ một cache theo ID. Nếu ứng dụng có nhiều cache cho các dạng dữ liệu khác nhau, chẳng hạn danh sách sản phẩm, chi tiết sản phẩm và kết quả tìm kiếm, một lần cập nhật có thể làm nhiều mục cache mất hiệu lực. Khi đó cần xác định rõ các cache phụ thuộc và chọn cập nhật từng mục, xóa toàn bộ một cache, hoặc dùng cơ chế phát sự kiện vô hiệu hóa phù hợp.

Một lỗi phổ biến là ghi dữ liệu qua một đường xử lý nhưng quên cập nhật cache. Khi đó repository chứa giá trị mới trong khi cache vẫn trả giá trị cũ. Nếu nhiều instance dùng cache cục bộ riêng, việc xóa cache tại một instance cũng không tự động xóa bản sao ở instance khác. Cần dùng cache provider dùng chung hoặc một cơ chế truyền thông tin vô hiệu hóa giữa các instance.

## 5. Những điểm cần kiểm tra khi lựa chọn

**Chọn Spring Data KeyValue làm nơi lưu dữ liệu** khi ứng dụng cần quản lý các bản ghi theo ID, có thao tác tạo/đọc/cập nhật/xóa rõ ràng và adapter đáp ứng yêu cầu lưu trữ. Hãy kiểm tra độ bền, sao lưu, phục hồi, khả năng truy vấn, tính nhất quán và hành vi khi chạy nhiều instance của adapter thực tế.

**Chọn Spring Cache để tăng tốc** khi một thao tác có thể được lặp lại với cùng đầu vào, kết quả có thể tái sử dụng trong một khoảng thời gian và ứng dụng có quy tắc xác định khi nào kết quả trở nên cũ. Hãy chọn cache provider theo yêu cầu về TTL, dung lượng, phân tán, tuần tự hóa và khả năng chịu mất cache.

**Dùng cả hai** khi ứng dụng cần một nơi quản lý dữ liệu và một lớp tăng tốc đọc. Khi triển khai, cần trả lời được ba câu hỏi:

- Nguồn nào là nơi có thẩm quyền đối với dữ liệu sản phẩm?
- Những thao tác ghi nào phải cập nhật hoặc vô hiệu hóa cache?
- Nếu cache bị xóa, hết hạn hoặc khởi động lại, ứng dụng có thể tạo lại kết quả từ nguồn dữ liệu hay không?

Không nên coi cache là nơi lưu duy nhất cho dữ liệu nghiệp vụ cần tồn tại lâu dài. Ngược lại, cũng không nên thêm cache nếu chi phí đọc dữ liệu thấp hoặc dữ liệu thay đổi thường xuyên đến mức việc duy trì tính mới của cache phức tạp hơn lợi ích thu được.

Khi hai cơ chế cùng sử dụng một backend như Redis, hãy cấu hình namespace hoặc prefix riêng, quy tắc tuần tự hóa và thời hạn phù hợp cho từng mục đích. Không nên phụ thuộc vào định dạng khóa nội bộ do adapter hoặc cache provider tự sinh; định dạng đó có thể thay đổi theo phiên bản và cấu hình.

## 6. Tự kiểm tra

1. Một bản ghi Product cần được lưu và tìm lại theo ID sau khi người dùng tạo sản phẩm. API nào nên chịu trách nhiệm cho thao tác này?
2. Một phương thức đọc sản phẩm thường xuyên được gọi với cùng ID và có thể tái sử dụng kết quả. Annotation nào phù hợp để tránh truy vấn lặp lại?
3. Sau khi cập nhật một sản phẩm, vì sao chỉ gọi repository.save() có thể chưa đủ để bảo đảm lần đọc tiếp theo nhận dữ liệu mới?
4. Nếu adapter KeyValue đang dùng Map trong bộ nhớ, điều gì xảy ra với dữ liệu khi tiến trình ứng dụng dừng?
5. Nếu nhiều instance ứng dụng sử dụng cache cục bộ riêng, cần xử lý việc vô hiệu hóa cache như thế nào?

Nếu trả lời được các câu hỏi này, bạn đã phân biệt được trách nhiệm lưu trữ dữ liệu của Spring Data KeyValue và trách nhiệm tái sử dụng kết quả của Spring Cache, đồng thời hiểu vì sao một ứng dụng có thể cần phối hợp cả hai.

