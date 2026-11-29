# Cài đặt cùng một luồng CRUD bằng Repository và KeyValueTemplate

Trong capstone này, bạn xây dựng một mini product catalog để thực hiện cùng một luồng CRUD theo hai cách: dùng Spring Data Repository và dùng `KeyValueTemplate`. Cả hai cách thao tác trên cùng entity `Product`, cùng keyspace `products` và cùng backing store. Nhờ đó, dữ liệu tạo qua repository có thể đọc qua template, và ngược lại.

Mục tiêu không chỉ là gọi được các API. Bạn cần hiểu repository đóng gói thao tác theo entity type như thế nào, template cung cấp quyền điều khiển trực tiếp hơn ra sao, và vì sao hai thành phần phải dùng chung `KeyValueAdapter` nếu muốn nhìn thấy cùng dữ liệu.

## 1. Yêu cầu của bài capstone

Ứng dụng quản lý sản phẩm với các trường:

| Trường | Kiểu | Quy tắc |
|---|---|---|
| `id` | `String` | Định danh sản phẩm, không được null hoặc rỗng. |
| `name` | `String` | Tên sản phẩm, không được rỗng. |
| `price` | `BigDecimal` | Giá phải lớn hơn zero. |
| `stock` | `int` | Số lượng tồn kho không âm. |

Bạn cần hoàn thành các thao tác:

1. **Create:** lưu sản phẩm mới.
2. **Read:** tìm một sản phẩm theo ID.
3. **Update:** thay đổi tên, giá hoặc tồn kho của sản phẩm đã tồn tại.
4. **Delete:** xóa sản phẩm theo ID.
5. **Cross-check:** ghi bằng Repository rồi đọc bằng Template, và ghi bằng Template rồi đọc bằng Repository.

Hai cách triển khai sử dụng cùng một entity và cùng một store:

```mermaid
flowchart TD
    A[Product service] --> B[Repository API]
    A --> C[KeyValueTemplate API]
    B --> D[KeyValueTemplate dùng chung]
    C --> D
    D --> E[MapKeyValueAdapter]
    E --> F[(Keyspace products)]
    F --> G[Product theo ID]
```

Nếu mỗi API được cấu hình với một adapter Map riêng, chúng sẽ có hai backing store khác nhau. Khi đó, dữ liệu ghi qua Repository không tự xuất hiện trong Template. Việc chia sẻ cùng adapter là điều kiện của bài thực hành.

## 2. Entity dùng chung cho cả hai cách

Tạo entity `Product` với `@KeySpace` và `@Id`:

```java
import java.math.BigDecimal;
import java.util.Objects;

import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("products")
public class Product {

    @Id
    private String id;

    private String name;
    private BigDecimal price;
    private int stock;

    protected Product() {
        // Constructor mặc định phục vụ mapping.
    }

    public Product(String id, String name, BigDecimal price, int stock) {
        this.id = requireText(id, "id");
        this.name = requireText(name, "name");
        this.price = requirePrice(price);
        this.stock = requireStock(stock);
    }

    public String getId() { return id; }
    public String getName() { return name; }
    public BigDecimal getPrice() { return price; }
    public int getStock() { return stock; }

    public Product withChanges(String name, BigDecimal price, int stock) {
        return new Product(id, name, price, stock);
    }

    private static String requireText(String value, String field) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException(field + " must not be blank");
        }
        return value;
    }

    private static BigDecimal requirePrice(BigDecimal value) {
        Objects.requireNonNull(value, "price must not be null");
        if (value.signum() <= 0) {
            throw new IllegalArgumentException("price must be greater than zero");
        }
        return value;
    }

    private static int requireStock(int value) {
        if (value < 0) {
            throw new IllegalArgumentException("stock must not be negative");
        }
        return value;
    }
}
```

`@KeySpace("products")` đặt entity vào keyspace `products`. `@Id` xác định ID của từng entry. Địa chỉ logic của một sản phẩm là cặp `(products, id)`.

Phương thức `withChanges` tạo một instance mới thay vì sửa trực tiếp object vừa đọc. Cách làm này giúp luồng update thể hiện rõ thời điểm tạo trạng thái mới và tránh phụ thuộc vào việc Map adapter có thể giữ cùng object reference. Constructor mặc định và getter giúp Spring Data mapping truy cập entity theo quy ước của module.

## 3. Repository interface

Repository chỉ cần kế thừa `CrudRepository` để có sẵn các thao tác CRUD:

```java
import java.util.Optional;
import org.springframework.data.repository.CrudRepository;

public interface ProductRepository extends CrudRepository<Product, String> {

    Optional<Product> findByName(String name);
}
```

`CrudRepository<Product, String>` xác định entity type là `Product` và ID type là `String`. Các phương thức cơ bản gồm:

| Phương thức | Mục đích |
|---|---|
| `save(product)` | Lưu entity; repository chọn đường ghi phù hợp với trạng thái entity và implementation. |
| `findById(id)` | Đọc một entity theo ID, kết quả là `Optional<Product>`. |
| `existsById(id)` | Kiểm tra ID có tồn tại trong repository hay không. |
| `deleteById(id)` | Xóa entity theo ID. |
| `findAll()` | Lấy các entity trong phạm vi repository. |
| `count()` | Đếm entity thuộc repository. |

`findByName` là ví dụ derived query. Khả năng tạo và thực thi derived query phụ thuộc query creator cùng adapter đã cấu hình; trong bài này, nó là phần mở rộng để luyện tập, còn bốn thao tác CRUD là yêu cầu chính.

## 4. Cấu hình một backing store dùng chung

Khi bật Map repositories, cần bảo đảm repository và template cùng sử dụng một `KeyValueTemplate` và adapter. Cấu hình chính xác có thể thay đổi theo phiên bản Spring Data KeyValue; ví dụ dưới đây thể hiện ý tưởng wiring rõ ràng:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.keyvalue.core.KeyValueTemplate;
import org.springframework.data.map.MapKeyValueAdapter;
import org.springframework.data.map.repository.config.EnableMapRepositories;

@Configuration
@EnableMapRepositories(
        basePackageClasses = ProductRepository.class,
        keyValueTemplateRef = "keyValueTemplate"
)
class KeyValueConfiguration {

    @Bean
    MapKeyValueAdapter mapKeyValueAdapter() {
        return new MapKeyValueAdapter();
    }

    @Bean("keyValueTemplate")
    KeyValueTemplate keyValueTemplate(MapKeyValueAdapter adapter) {
        return new KeyValueTemplate(adapter);
    }
}
```

Trong dự án thực tế, đối chiếu cấu hình với phiên bản Spring Data Map đang dùng. Nếu infrastructure của `@EnableMapRepositories` đã tự đăng ký template hoặc adapter, hãy cấu hình bean theo extension point của phiên bản đó và tránh tạo thêm một adapter độc lập. Yêu cầu bắt buộc là repository factory và service dùng template phải tham chiếu cùng một store.

Inject template qua API `KeyValueOperations`:

```java
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.stereotype.Component;

@Component
class ProductTemplateGateway {

    private final KeyValueOperations operations;

    ProductTemplateGateway(
            @Qualifier("keyValueTemplate") KeyValueOperations operations) {
        this.operations = operations;
    }
}
```

`KeyValueTemplate` triển khai `KeyValueOperations`. Dùng interface ở service giúp code tập trung vào hợp đồng thao tác, trong khi bean được inject vẫn là template đã cấu hình.

## 5. Luồng CRUD qua Repository

Tạo service sử dụng `ProductRepository`:

```java
import java.math.BigDecimal;
import org.springframework.stereotype.Service;

@Service
class ProductRepositoryService {

    private final ProductRepository products;

    ProductRepositoryService(ProductRepository products) {
        this.products = products;
    }

    public Product create(
            String id, String name, BigDecimal price, int stock) {
        if (products.existsById(id)) {
            throw new IllegalArgumentException("Product already exists: " + id);
        }
        return products.save(new Product(id, name, price, stock));
    }

    public Product get(String id) {
        return products.findById(id)
                .orElseThrow(() -> notFound(id));
    }

    public Product update(
            String id, String name, BigDecimal price, int stock) {
        Product current = get(id);
        Product changed = current.withChanges(name, price, stock);
        return products.save(changed);
    }

    public void delete(String id) {
        if (!products.existsById(id)) {
            throw notFound(id);
        }
        products.deleteById(id);
    }

    private IllegalArgumentException notFound(String id) {
        return new IllegalArgumentException("Product not found: " + id);
    }
}
```

Ở đường Repository, `create` xác minh ID chưa tồn tại, tạo entity rồi gọi `save`; `get` chuyển `Optional` thành entity hoặc lỗi nghiệp vụ; `update` đọc trạng thái hiện tại, tạo instance mới rồi gọi `save`; `delete` kiểm tra tồn tại trước khi gọi `deleteById`.

`existsById` rồi `save` là hai thao tác riêng. Hai request đồng thời vẫn có thể cùng vượt qua bước kiểm tra; đoạn mã này không tạo unique constraint hay thao tác create-if-absent nguyên tử. Nếu cần bảo đảm duy nhất dưới tải đồng thời, dùng cơ chế của backend hỗ trợ constraint hoặc atomic insert.

`save` là API lưu của repository; không nên coi nó là lệnh insert-only. Với entity có ID được gán sẵn, quy tắc xác định entity mới/cũ và cách adapter thực hiện cần được xác minh theo implementation. Nếu nghiệp vụ cần semantics insert hoặc update rõ ràng, template cung cấp các thao tác tương ứng.

## 6. Cùng luồng CRUD qua KeyValueTemplate

Template cho phép chỉ định entity type trực tiếp ở những thao tác cần metadata. Ví dụ gateway sau triển khai cùng bốn use case:

```java
import java.math.BigDecimal;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.stereotype.Service;

@Service
class ProductTemplateService {

    private final KeyValueOperations operations;

    ProductTemplateService(
            @Qualifier("keyValueTemplate") KeyValueOperations operations) {
        this.operations = operations;
    }

    public Product create(
            String id, String name, BigDecimal price, int stock) {
        if (operations.contains(id, Product.class)) {
            throw new IllegalArgumentException("Product already exists: " + id);
        }
        return operations.insert(new Product(id, name, price, stock));
    }

    public Product get(String id) {
        Product product = operations.findById(id, Product.class);
        if (product == null) {
            throw notFound(id);
        }
        return product;
    }

    public Product update(
            String id, String name, BigDecimal price, int stock) {
        Product current = get(id);
        Product changed = current.withChanges(name, price, stock);
        return operations.update(changed);
    }

    public void delete(String id) {
        if (!operations.contains(id, Product.class)) {
            throw notFound(id);
        }
        operations.delete(id, Product.class);
    }

    private IllegalArgumentException notFound(String id) {
        return new IllegalArgumentException("Product not found: " + id);
    }
}
```

Các thao tác template tương ứng:

| Use case | Repository | KeyValueTemplate / KeyValueOperations |
|---|---|---|
| Create | `save(product)` | `insert(product)` |
| Read | `findById(id)` | `findById(id, Product.class)` |
| Update | Đọc, tạo entity mới, `save(changed)` | Đọc, tạo entity mới, `update(changed)` |
| Delete | `deleteById(id)` | `delete(id, Product.class)` |
| Exists | `existsById(id)` | `contains(id, Product.class)` |

Template yêu cầu truyền `Product.class` khi thao tác theo ID để Spring Data xác định metadata và keyspace. Repository đã gắn với `Product`, nên entity type được giữ trong repository abstraction.

`contains` rồi `insert` vẫn là check-then-act, không phải thao tác nguyên tử. Nếu hai request cùng tạo một ID, cần backend primitive hoặc cơ chế đồng bộ phù hợp. Không suy ra `insert` luôn có cùng chính sách duplicate-key giữa mọi adapter.

## 7. So sánh hai cách triển khai

| Tiêu chí | Repository | KeyValueTemplate |
|---|---|---|
| Entity type | Được cố định trong interface | Truyền qua class khi cần. |
| API | Theo miền, tên phương thức dễ diễn đạt use case | Tổng quát, điều khiển thao tác trực tiếp. |
| CRUD | `save`, `findById`, `deleteById` | `insert`, `findById`, `update`, `delete`. |
| Query | Derived query hoặc query method được hỗ trợ | Tạo query và truyền trực tiếp vào template. |
| Phù hợp | Service tập trung vào một entity | Thành phần hạ tầng hoặc service cần thao tác KeyValue tổng quát. |
| Độ phức tạp | Ít chi tiết lưu trữ lộ ra hơn | Caller phải cung cấp type và chọn thao tác phù hợp. |

Repository thường làm API service gọn và thể hiện ngôn ngữ miền. Template hữu ích khi cần điều khiển insert/update riêng biệt, thao tác với nhiều entity type hoặc xây một thành phần hạ tầng dùng chung.

## 8. Kiểm chứng hai API dùng chung dữ liệu

Đây là phần quan trọng nhất của capstone. Hãy kiểm tra theo cả hai chiều:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;

import java.math.BigDecimal;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.data.keyvalue.core.KeyValueOperations;

@SpringBootTest
class ProductCrudIntegrationTest {

    @Autowired
    private ProductRepository repository;

    @Autowired
    @Qualifier("keyValueTemplate")
    private KeyValueOperations operations;

    @BeforeEach
    void clean() {
        repository.deleteAll();
    }

    @Test
    void repositoryWriteCanBeReadThroughTemplate() {
        Product saved = repository.save(
                new Product("p-1", "Coffee", new BigDecimal("12.50"), 8)
        );

        Product readByTemplate =
                operations.findById("p-1", Product.class);

        assertNotNull(readByTemplate);
        assertEquals(saved.getName(), readByTemplate.getName());
        assertEquals(saved.getPrice(), readByTemplate.getPrice());
    }

    @Test
    void templateWriteCanBeReadThroughRepository() {
        Product inserted = new Product(
                "p-2", "Tea", new BigDecimal("8.00"), 15
        );
        operations.insert(inserted);

        Product readByRepository =
                repository.findById("p-2").orElseThrow();

        assertEquals("Tea", readByRepository.getName());
        assertEquals(15, readByRepository.getStock());
    }
}
```

Hai test chứng minh repository và template nhìn thấy cùng backing store. Nếu một test không đọc được dữ liệu do API kia ghi, hãy kiểm tra:

1. Hai thành phần có dùng cùng bean `KeyValueTemplate` không?
2. Repository registrar có tham chiếu đúng `keyValueTemplateRef` không?
3. Có vô tình tạo hai `MapKeyValueAdapter` riêng không?
4. Entity có cùng `@KeySpace` và `@Id` trong cả hai đường không?
5. Test có đang dùng cùng `ApplicationContext` và store không?

`repository.deleteAll()` trong setup chỉ phù hợp khi test sở hữu toàn bộ keyspace/store dùng chung. Nếu có test chạy song song hoặc dữ liệu fixture khác, cô lập context/store hoặc dọn đúng ID của test.

## 9. Kiểm thử đầy đủ luồng CRUD

Sau hai test cross-read, bổ sung một kịch bản end-to-end:

1. Tạo `p-10` qua Repository.
2. Đọc `p-10` qua Template và xác minh name, price, stock.
3. Tạo entity mới bằng `withChanges`, gọi `operations.update`.
4. Đọc lại qua Repository và xác minh giá trị mới.
5. Xóa bằng `repository.deleteById`.
6. Kiểm tra `operations.contains("p-10", Product.class)` trả `false`.

Kịch bản ngược lại cũng cần có:

1. Tạo qua Template.
2. Đọc qua Repository.
3. Update bằng `repository.save`.
4. Đọc qua Template.
5. Xóa bằng `operations.delete(id, Product.class)`.
6. Xác minh Repository không còn tìm thấy ID.

Test nên so sánh các field có ý nghĩa nghiệp vụ, không chỉ kiểm tra object khác null. Với entity mutable và Map adapter giữ object reference, tránh sửa trực tiếp instance vừa đọc nếu muốn kiểm tra ranh giới ghi; dùng `withChanges` để tạo object mới.

## 10. Xử lý lỗi và semantics khi không tồn tại

Hai API trả kết quả khác nhau:

- `repository.findById(id)` trả `Optional<Product>`.
- `operations.findById(id, Product.class)` trả entity hoặc `null` nếu không tìm thấy theo contract của template.

Hãy chuẩn hóa khác biệt này ở tầng service bằng một lỗi miền thống nhất, như `ProductNotFoundException`, để controller không cần biết service dùng Repository hay Template.

Khi xóa:

- `repository.deleteById(id)` không yêu cầu caller truyền entity type vì repository đã gắn với `Product`.
- `operations.delete(id, Product.class)` cần class để xác định keyspace.

Nếu API bên ngoài yêu cầu xóa idempotent, hãy quy định rõ xóa ID không tồn tại được xem là thành công hay trả 404. Không để hành vi của adapter vô tình quyết định HTTP contract.

## 11. Giới hạn của Map adapter cần ghi nhận

Capstone dùng Map adapter để học abstraction, vì vậy cần hiểu các giới hạn:

- **In-memory:** dữ liệu nằm trong heap JVM và mất khi process kết thúc.
- **Không có durability:** `save`, `insert` hoặc `update` không tự ghi xuống database hay file.
- **Không có transaction rollback mặc định:** `@Transactional` không biến Map adapter thành transactional resource.
- **Reference semantics:** object được lưu có thể được giữ bằng reference; sửa object đã đọc có thể làm thay đổi dữ liệu nhìn thấy trong Map trước khi gọi API ghi.
- **Concurrency:** `contains` rồi `insert` không nguyên tử; thread safety của Map không biến read-modify-write thành transaction.
- **TTL/eviction:** Map adapter mặc định không tự cung cấp TTL hoặc policy giới hạn dung lượng.

Vì thế, ví dụ này phù hợp để học Repository và Template, kiểm thử hoặc dữ liệu tạm. Nếu nghiệp vụ cần persistence, transaction, constraint, TTL native hoặc chia sẻ trạng thái giữa nhiều instance, hãy chọn backend tương ứng và kiểm tra adapter của backend đó.

## 12. Tiêu chí hoàn thành capstone

| Tiêu chí | Bằng chứng |
|---|---|
| Entity mapping | `Product` có `@KeySpace("products")` và `@Id`. |
| Repository CRUD | Service thực hiện create/read/update/delete bằng `ProductRepository`. |
| Template CRUD | Service thực hiện cùng use case bằng `KeyValueOperations`. |
| Store dùng chung | Repository write được Template read và Template write được Repository read. |
| Update tường minh | Dùng instance mới từ `withChanges` trước khi ghi. |
| Delete đúng keyspace | Template truyền `Product.class` khi xóa theo ID. |
| Validation | ID, name, price và stock được kiểm tra. |
| Test | Có integration test hai chiều và test đầy đủ CRUD. |
| Giới hạn | Giải thích được in-memory, durability, transaction và concurrency. |

## 13. Mở rộng sau capstone

Khi luồng CRUD cơ bản đã chạy, có thể mở rộng theo các hướng:

- Thêm `findByName` và kiểm tra query method trên adapter Map đang dùng.
- Thêm `Sort` cho danh sách sản phẩm và kiểm tra thứ tự ổn định bằng ID làm tie-breaker.
- Thêm trường `category` và so sánh derived query với `KeyValueQuery`.
- Tạo một adapter khác có persistence để so sánh semantics với Map.
- Bổ sung audit fields và lifecycle event để quan sát insert/update.
- Bổ sung TTL ở custom adapter hoặc backend có TTL native.
- Tạo contract test để chạy cùng bộ test CRUD trên nhiều adapter.

Contract test nên kiểm tra cùng một hành vi quan sát được thay vì phụ thuộc chi tiết nội bộ của từng adapter. Những điểm như durability, transaction, duplicate-key behavior và TTL cần có test riêng theo khả năng mà backend cam kết.

## 14. Checklist tự đánh giá

- [ ] Tôi giải thích được vai trò của `@KeySpace` và `@Id`.
- [ ] Tôi khai báo được `ProductRepository extends CrudRepository<Product, String>`.
- [ ] Tôi thực hiện được create/read/update/delete qua Repository.
- [ ] Tôi thực hiện được create/read/update/delete qua `KeyValueOperations`.
- [ ] Tôi biết khi nào dùng `save`, `insert` và `update`.
- [ ] Tôi truyền `Product.class` khi template thao tác theo ID.
- [ ] Tôi cấu hình repository và template dùng chung adapter.
- [ ] Tôi chứng minh được dữ liệu ghi qua API này đọc được qua API kia.
- [ ] Tôi xử lý thống nhất trường hợp không tìm thấy entity.
- [ ] Tôi hiểu giới hạn in-memory, transaction, concurrency và durability.

Capstone hoàn thành khi hai đường CRUD cho cùng kết quả nghiệp vụ và các bài test chứng minh chúng chia sẻ cùng một backing store. Repository cung cấp API theo entity type, còn `KeyValueTemplate` cho phép thao tác trực tiếp hơn với key-value abstraction. Khi hiểu rõ cách cấu hình store dùng chung và các giới hạn của Map adapter, bạn có thể chọn đúng abstraction cho từng tầng của ứng dụng Spring Data KeyValue.
