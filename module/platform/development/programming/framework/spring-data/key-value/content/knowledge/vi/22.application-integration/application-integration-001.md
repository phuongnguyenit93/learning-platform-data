# Đưa repository vào tầng dịch vụ bằng constructor injection

Trong ứng dụng Spring Data KeyValue, tầng service nên phụ thuộc vào **repository interface** để điều phối nghiệp vụ. Spring tạo repository proxy từ interface và inject proxy đó vào service qua constructor. Service gọi các phương thức repository để đọc, lưu, tìm hoặc xóa entity; controller chỉ nhận request và chuyển kết quả ra response.

**Constructor injection** làm rõ dependency bắt buộc của service, cho phép giữ reference trong field `final` và giúp unit test dễ dàng thay repository bằng mock. Cách tổ chức này giữ cho nghiệp vụ không phải tự tạo `KeyValueTemplate`, adapter hoặc repository implementation.

## Mục tiêu

Sau bài học, bạn có thể:

- Giải thích vai trò của repository trong tầng service.
- Cấu hình Spring để tạo Map repository và component service.
- Inject repository qua constructor và giữ dependency bất biến.
- Điều phối CRUD và derived query từ service.
- Xử lý `Optional`, kiểm tra đầu vào và ngoại lệ nghiệp vụ.
- Giữ controller mỏng bằng cách ủy quyền cho service.
- Viết unit test service bằng cách truyền mock repository qua constructor.
- Hiểu giới hạn của `save`, transaction và MapKeyValueAdapter khi tích hợp ứng dụng.

## 1. Luồng phụ thuộc giữa các tầng

Trong ứng dụng Spring Data KeyValue, các tầng thường có trách nhiệm:

| Tầng | Trách nhiệm |
|---|---|
| Controller | Nhận HTTP request, xác thực dữ liệu đầu vào ở mức API và trả response |
| Service | Điều phối nghiệp vụ, kiểm tra quy tắc và phối hợp các thao tác |
| Repository | Cung cấp hợp đồng CRUD và query method cho entity |
| KeyValueTemplate | Thực thi thao tác KeyValue theo metadata entity |
| KeyValueAdapter | Kết nối với Map hoặc storage backend khác |

Sơ đồ luồng gọi:

~~~mermaid
flowchart TD
    A["HTTP request"] --> B["ProductController"]
    B --> C["ProductService"]
    C --> D["ProductRepository interface"]
    D --> E["Spring Data repository proxy"]
    E --> F["KeyValueTemplate"]
    F --> G["MapKeyValueAdapter"]
    G --> H["Map theo keyspace"]
~~~

Service chỉ cần biết hợp đồng `ProductRepository`. Spring cung cấp implementation tại runtime. Khi cấu hình repository thay đổi, service thường không cần thay đổi nếu interface mà service sử dụng vẫn giữ nguyên.

## 2. Khai báo entity và repository

Ví dụ entity Product dùng keyspace tường minh:

~~~java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("products")
public class Product {

    @Id
    private String id;

    private String name;
    private String status;

    protected Product() {
    }

    public Product(String id, String name, String status) {
        this.id = id;
        this.name = name;
        this.status = status;
    }

    public String getId() {
        return id;
    }

    public String getName() {
        return name;
    }

    public String getStatus() {
        return status;
    }
}
~~~

`@KeySpace("products")` xác định vùng lưu trữ của Product; `@Id` xác định key của từng entity trong vùng đó.

Repository khai báo các thao tác mà tầng service cần:

~~~java
import java.util.List;

import org.springframework.data.repository.CrudRepository;

public interface ProductRepository
        extends CrudRepository<Product, String> {

    List<Product> findByStatus(String status);
}
~~~

Spring Data cung cấp implementation thông qua repository proxy. Không cần tự viết class triển khai ProductRepository cho các phương thức CRUD và derived query được hỗ trợ.

## 3. Cấu hình repository và service trong Spring

Với Map repositories, cấu hình cần bật repository scanning:

~~~java
import org.springframework.context.annotation.ComponentScan;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.map.repository.config.EnableMapRepositories;

@Configuration
@ComponentScan(basePackageClasses = ProductService.class)
@EnableMapRepositories(basePackageClasses = ProductRepository.class)
public class ApplicationConfiguration {
}
~~~

- `@ComponentScan` phát hiện `@Service` và các component trong package của ProductService.
- `@EnableMapRepositories` phát hiện repository interface trong package của ProductRepository và đăng ký repository proxy.
- Map repository infrastructure cung cấp KeyValueTemplate cùng MapKeyValueAdapter mặc định nếu ứng dụng không cấu hình adapter/template khác.

Trong ứng dụng Spring Boot, cấu hình này có thể nằm trong lớp cấu hình được component scan bởi `@SpringBootApplication`. Đặt package scan phù hợp với cấu trúc package thực tế; không nên đặt repository ngoài phạm vi scan rồi mong Spring tự phát hiện.

## 4. Constructor injection hoạt động thế nào?

Service khai báo repository là dependency bắt buộc:

~~~java
import org.springframework.stereotype.Service;

@Service
public class ProductService {

    private final ProductRepository products;

    public ProductService(ProductRepository products) {
        this.products = products;
    }
}
~~~

Khi Spring tạo ProductService:

1. Spring tìm bean phù hợp với kiểu ProductRepository.
2. Repository infrastructure đã đăng ký proxy cho interface này.
3. Spring truyền proxy vào constructor của ProductService.
4. Service giữ proxy trong field `final` và dùng nó khi xử lý request.

Với class chỉ có một constructor, Spring hiện đại tự chọn constructor đó để inject; không cần thêm `@Autowired`. Nếu có nhiều constructor, cần chỉ rõ constructor mà Spring phải dùng hoặc thiết kế lại để dependency bắt buộc không mơ hồ.

### Vì sao dùng field final?

- Dependency được gán ngay khi object được tạo.
- Service không tồn tại ở trạng thái thiếu repository.
- Không cần setter để thay đổi dependency sau khi khởi tạo.
- Unit test có thể tạo service trực tiếp bằng constructor.
- Mã nguồn cho thấy rõ service cần những collaborator nào.

### So sánh với field injection

Không nên dùng:

~~~java
@Service
public class ProductService {

    @Autowired
    private ProductRepository products;
}
~~~

Với field injection, dependency bị ẩn trong thân class và object được tạo bằng constructor mặc định có thể chưa sẵn sàng nếu không qua Spring. Unit test cũng phải dùng reflection hoặc Spring test context để inject field.

Constructor injection thể hiện dependency ngay trên chữ ký constructor và cho phép test khởi tạo service bình thường.

## 5. Viết service điều phối nghiệp vụ

Service nên gọi repository qua interface và giữ các quy tắc nghiệp vụ tại một nơi.

Ví dụ command dùng để tạo sản phẩm:

~~~java
public record CreateProductCommand(String name) {
}
~~~

Ngoại lệ khi không tìm thấy sản phẩm:

~~~java
public class ProductNotFoundException extends RuntimeException {

    public ProductNotFoundException(String id) {
        super("Không tìm thấy sản phẩm với ID: " + id);
    }
}
~~~

Service:

~~~java
import java.util.List;
import java.util.UUID;

import org.springframework.stereotype.Service;

@Service
public class ProductService {

    private final ProductRepository products;

    public ProductService(ProductRepository products) {
        this.products = products;
    }

    public Product create(CreateProductCommand command) {
        if (command == null
                || command.name() == null
                || command.name().isBlank()) {
            throw new IllegalArgumentException(
                "Tên sản phẩm không được để trống"
            );
        }

        String id = UUID.randomUUID().toString();
        Product product = new Product(id, command.name(), "ACTIVE");

        return products.save(product);
    }

    public Product getById(String id) {
        return products.findById(id)
            .orElseThrow(() -> new ProductNotFoundException(id));
    }

    public List<Product> findByStatus(String status) {
        if (status == null || status.isBlank()) {
            throw new IllegalArgumentException(
                "Trạng thái không được để trống"
            );
        }

        return products.findByStatus(status);
    }

    public Product rename(String id, String newName) {
        if (newName == null || newName.isBlank()) {
            throw new IllegalArgumentException(
                "Tên sản phẩm không được để trống"
            );
        }

        Product current = getById(id);

        Product updated = new Product(
            current.getId(),
            newName,
            current.getStatus()
        );

        return products.save(updated);
    }

    public void delete(String id) {
        getById(id);
        products.deleteById(id);
    }
}
~~~

Các phương thức minh họa trách nhiệm của service:

- `create` kiểm tra command, tạo ID và khởi tạo entity.
- `getById` chuyển `Optional` thành kết quả hoặc ngoại lệ nghiệp vụ.
- `findByStatus` xác thực đầu vào rồi gọi derived query.
- `rename` tải entity hiện tại, tạo object với tên mới và lưu lại.
- `delete` xác nhận entity tồn tại trước khi xóa.

Ví dụ tạo object mới khi rename giúp tránh sửa trực tiếp object mutable mà Map adapter có thể đang giữ tham chiếu. Với entity có collection hoặc object lồng nhau mutable, cần sao chép các phần đó theo quy tắc domain phù hợp.

## 6. Phân biệt vai trò save và insert

Tầng service thường gọi `repository.save(entity)` cho thao tác lưu theo hợp đồng repository. Không nên xem `save` là tên khác của `KeyValueOperations.insert`.

Trong KeyValue repository, implementation sử dụng metadata và chiến lược `isNew` để quyết định entity có được xem là mới hay không, rồi chọn thao tác lưu tương ứng. Đây không phải một lần truy vấn adapter để xác minh key đã tồn tại. Với entity được gán ID trước khi gọi `save`, chiến lược nhận diện dựa trên ID null có thể xem entity là đã có và đi theo nhánh update. Với Map adapter, thao tác update dựa trên `Map.put`; key chưa có vẫn có thể được tạo mới. Vì vậy, `save` không bảo đảm hành vi insert-only hoặc update-only.

Nếu nghiệp vụ yêu cầu **chỉ tạo mới và từ chối ID trùng**, cần dùng thao tác insert phù hợp và xử lý `DuplicateKeyException`. Nếu nghiệp vụ yêu cầu **chỉ cập nhật entity đang tồn tại**, service cần xác minh tồn tại và hiểu giới hạn đồng thời của adapter. Một lần kiểm tra `existsById` rồi mới ghi không phải thao tác nguyên tử nếu nhiều request chạy đồng thời.

## 7. Xử lý Optional và lỗi nghiệp vụ

`CrudRepository.findById` trả về `Optional<T>`. Service quyết định cách diễn giải kết quả:

~~~java
public Product getById(String id) {
    return products.findById(id)
        .orElseThrow(() -> new ProductNotFoundException(id));
}
~~~

Cách này tập trung quy tắc “không tìm thấy sản phẩm” tại service. Controller không cần tự kiểm tra Optional hoặc tự gọi repository.

Các lỗi đầu vào có thể được biểu diễn bằng `IllegalArgumentException` hoặc một ngoại lệ nghiệp vụ riêng. Không nên bắt mọi `RuntimeException` rồi chuyển thành cùng một kết quả. Hãy giữ nguyên nguyên nhân lỗi để tầng web hoặc cơ chế xử lý lỗi chung ánh xạ chính xác.

Ví dụ ánh xạ not-found ở tầng web:

~~~java
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
public class ApiExceptionHandler {

    @ExceptionHandler(ProductNotFoundException.class)
    public ResponseEntity<String> handleNotFound(
            ProductNotFoundException exception) {
        return ResponseEntity.status(HttpStatus.NOT_FOUND)
            .body(exception.getMessage());
    }
}
~~~

Service không cần phụ thuộc vào HTTP status. Nó ném lỗi theo nghiệp vụ; controller advice chịu trách nhiệm chuyển lỗi đó thành response.

## 8. Giữ controller mỏng

Controller nhận request, chuyển dữ liệu sang command và gọi service:

~~~java
import java.util.List;

import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/products")
public class ProductController {

    private final ProductService products;

    public ProductController(ProductService products) {
        this.products = products;
    }

    @PostMapping
    @ResponseStatus(HttpStatus.CREATED)
    public Product create(@RequestBody CreateProductRequest request) {
        return products.create(
            new CreateProductCommand(request.name())
        );
    }

    @GetMapping("/{id}")
    public Product getById(@PathVariable String id) {
        return products.getById(id);
    }

    @GetMapping
    public List<Product> findByStatus(@RequestParam String status) {
        return products.findByStatus(status);
    }

    @DeleteMapping("/{id}")
    @ResponseStatus(HttpStatus.NO_CONTENT)
    public void delete(@PathVariable String id) {
        products.delete(id);
    }
}
~~~

Request DTO:

~~~java
public record CreateProductRequest(String name) {
}
~~~

Controller không gọi trực tiếp ProductRepository hoặc KeyValueTemplate. Điều đó giữ logic nghiệp vụ trong service và làm cho HTTP layer có thể thay đổi mà không kéo theo cách truy cập dữ liệu.

Trong ứng dụng thực tế, có thể dùng response DTO thay vì trả entity trực tiếp để kiểm soát dữ liệu API công bố.

## 9. Unit test service bằng constructor injection

Vì ProductService nhận ProductRepository qua constructor, unit test có thể tạo service với mock repository mà không cần khởi động Spring Context:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import java.util.Optional;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class ProductServiceTest {

    @Mock
    private ProductRepository products;

    private ProductService service;

    @BeforeEach
    void setUp() {
        service = new ProductService(products);
    }

    @Test
    void returnsProductFoundById() {
        Product product =
            new Product("P-100", "Keyboard", "ACTIVE");

        when(products.findById("P-100"))
            .thenReturn(Optional.of(product));

        Product result = service.getById("P-100");

        assertEquals("P-100", result.getId());
        assertEquals("Keyboard", result.getName());
        verify(products).findById("P-100");
    }
}
~~~

Test này kiểm tra logic service và tương tác với repository contract. Nó không kiểm tra repository proxy, KeyValueTemplate hay MapKeyValueAdapter. Những thành phần đó cần integration test riêng với Spring Context và adapter thật.

Có thể thêm test cho trường hợp không tìm thấy:

~~~java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.when;

@Test
void throwsNotFoundWhenProductDoesNotExist() {
    when(products.findById("P-404")).thenReturn(Optional.empty());

    assertThrows(
        ProductNotFoundException.class,
        () -> service.getById("P-404")
    );
}
~~~

Unit test nên xác minh kết quả nghiệp vụ và các lời gọi repository cần thiết, thay vì kiểm tra chi tiết nội bộ của Spring.

## 10. Kiểm thử wiring bằng Spring Context

Một integration test nhỏ có thể xác nhận Spring tạo được cả service và repository:

~~~java
import static org.junit.jupiter.api.Assertions.assertNotNull;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.test.context.junit.jupiter.SpringJUnitConfig;

@SpringJUnitConfig(ApplicationConfiguration.class)
class ProductServiceWiringTest {

    @Autowired
    private ProductService service;

    @Autowired
    private ProductRepository repository;

    @Test
    void injectsRepositoryIntoService() {
        assertNotNull(service);
        assertNotNull(repository);
    }
}
~~~

Test này xác nhận bean wiring trong context. Để xác minh hành vi lưu trữ, hãy thêm test thao tác qua service và đọc lại entity từ repository. Nếu dùng MapKeyValueAdapter, dữ liệu vẫn chỉ ở trong bộ nhớ của context đang chạy.

## 11. Transaction và ranh giới nghiệp vụ

Một service có thể điều phối nhiều thao tác repository. Với storage hỗ trợ transaction, có thể dùng `@Transactional` để đặt ranh giới giao dịch:

~~~java
import org.springframework.transaction.annotation.Transactional;

@Transactional
public void performBusinessOperation() {
    // Đọc và ghi qua repository
}
~~~

Tuy nhiên, annotation không tự tạo transaction support cho mọi adapter. MapKeyValueAdapter giữ dữ liệu trong bộ nhớ và không tự cung cấp rollback transaction chỉ vì service được gắn `@Transactional`. Nếu nghiệp vụ cần tính nguyên tử trên nhiều thao tác, hãy xác minh transaction manager và khả năng của storage backend thực tế.

Tương tự, việc gọi hai phương thức repository trong cùng service không mặc nhiên làm hai thao tác trở thành một giao dịch nguyên tử. Hợp đồng đó phải được backend và transaction infrastructure hỗ trợ.

## 12. Những lỗi thường gặp

**Inject repository bằng field.** Dependency bị ẩn và test khó khởi tạo service trực tiếp. Dùng constructor injection với field `final`.

**Service tự tạo repository hoặc adapter.** Không gọi `new ProductRepositoryImpl()` hay tự tạo MapKeyValueAdapter trong service. Để Spring quản lý bean và inject qua constructor.

**Controller chứa nghiệp vụ.** Chuyển quy tắc kiểm tra và điều phối sang service; controller chỉ chuyển request/response.

**Service phụ thuộc vào implementation cụ thể.** Phụ thuộc interface ProductRepository giúp service không gắn với một lớp proxy hoặc adapter cụ thể.

**Nhầm save với insert-only.** Repository save có thể chọn update theo `isNew`; Map adapter có thể tạo entry khi update key chưa có. Dùng API phù hợp với yêu cầu tạo mới nghiêm ngặt.

**Xem existsById rồi save là thao tác nguyên tử.** Request đồng thời có thể thay đổi dữ liệu giữa hai bước. Cần cơ chế atomic phù hợp nếu nghiệp vụ yêu cầu.

**Dùng @Transactional mà không kiểm tra adapter.** Annotation chỉ có tác dụng khi transaction infrastructure và resource tham gia hỗ trợ.

**Unit test nhưng mong xác minh Map adapter.** Mock repository chỉ kiểm tra service. Dùng integration test với Spring Context để xác minh repository wiring và adapter thật.

**Đưa HTTP status vào service.** Service nên phát sinh lỗi theo nghiệp vụ; controller advice chuyển lỗi thành HTTP response.

## 13. Tự kiểm tra

1. Vì sao tầng service nên phụ thuộc ProductRepository interface?
2. Constructor injection giúp dependency của service rõ ràng như thế nào?
3. Vì sao field `final` phù hợp với dependency bắt buộc?
4. Spring tạo repository proxy và inject vào ProductService ở giai đoạn nào?
5. Vì sao controller nên gọi service thay vì gọi repository trực tiếp?
6. `findById` trả về kiểu dữ liệu gì và service xử lý nó như thế nào?
7. Vì sao `repository.save` không đồng nghĩa với insert-only?
8. Unit test dùng mock repository kiểm tra được điều gì và không kiểm tra được điều gì?
9. Vì sao `@Transactional` không tự bảo đảm rollback với MapKeyValueAdapter?

**Gợi ý trả lời:** service phụ thuộc contract ổn định; constructor thể hiện dependency bắt buộc và cho phép khởi tạo test trực tiếp; final ngăn thay đổi reference sau khi tạo; Spring inject khi khởi tạo bean; controller giữ vai trò HTTP; findById trả Optional; save dựa trên isNew và adapter semantics; mock test logic service nhưng không test repository proxy/adapter; Map adapter không tự tham gia transaction rollback.

## Kết luận

Đưa repository vào tầng service bằng constructor injection giúp tách nghiệp vụ khỏi chi tiết lưu trữ. ProductService phụ thuộc ProductRepository interface qua constructor, giữ dependency trong field final và điều phối CRUD/query theo quy tắc nghiệp vụ. Spring quản lý repository proxy cùng MapKeyValueAdapter, còn controller chỉ gọi service để xử lý request. Hãy kiểm thử service bằng mock repository, kiểm thử wiring bằng Spring Context và xác minh transaction/insert semantics theo adapter thực tế.

