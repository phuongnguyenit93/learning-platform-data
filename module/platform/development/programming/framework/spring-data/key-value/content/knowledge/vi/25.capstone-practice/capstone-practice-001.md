# Xây dựng kho danh mục sản phẩm trong bộ nhớ bằng Map repository

Bài thực hành tổng hợp này xây dựng một **Product Catalog** nhỏ bằng Spring Data KeyValue và Map repository. Ứng dụng quản lý sản phẩm theo ID, phân loại theo category, tìm sản phẩm đang kinh doanh, sắp xếp và phân trang danh sách, đồng thời cung cấp REST API để tạo, đọc, cập nhật và xóa sản phẩm.

Capstone kết hợp các phần đã học trong module **SPRING_DATA_KEY_VALUE**: entity và keyspace, cấu hình `MapKeyValueAdapter`, `KeyValueTemplate`, repository, query method, sorting/pagination, validation, exception handling, kiểm thử và giới hạn của dữ liệu trong bộ nhớ. Mục tiêu là hoàn thành một ứng dụng chạy được, hiểu rõ luồng từ HTTP request đến Map adapter và biết những gì cần thay đổi nếu sau này chuyển sang backend bền vững.

## 1. Bối cảnh và yêu cầu bài toán

Một cửa hàng nhỏ cần một kho danh mục sản phẩm phục vụ demo nội bộ. Ứng dụng chỉ chạy một instance trong môi trường thực hành; dữ liệu có thể tạo lại sau khi khởi động lại. Mỗi sản phẩm có ID, tên, category, giá, số lượng tồn kho và trạng thái kinh doanh.

### Yêu cầu chức năng

| Mã | Chức năng | Kết quả mong đợi |
|---|---|---|
| F01 | Tạo sản phẩm | Sinh ID mới và lưu sản phẩm vào keyspace `products` |
| F02 | Đọc theo ID | Trả sản phẩm nếu tồn tại; báo not found nếu không có |
| F03 | Liệt kê sản phẩm | Hỗ trợ sort và pagination |
| F04 | Tìm theo category và trạng thái | Chỉ trả sản phẩm thỏa cả hai điều kiện |
| F05 | Cập nhật sản phẩm | Chỉ cập nhật sản phẩm đã tồn tại |
| F06 | Xóa sản phẩm | Xóa theo ID và phản hồi rõ nếu ID không tồn tại |
| F07 | Kiểm tra dữ liệu | Tên/category bắt buộc, giá và stock không âm |
| F08 | Xử lý lỗi API | Chuyển lỗi nghiệp vụ thành HTTP status và payload thống nhất |

### Ràng buộc kỹ thuật

- Sử dụng Spring Data KeyValue với Map repository.
- Entity `Product` được lưu trong keyspace `products`.
- ID là `String` được sinh bằng UUID.
- Repository kế thừa `KeyValueRepository<Product, String>`.
- Không sử dụng JPA, JDBC hoặc cơ sở dữ liệu ngoài cho phần lưu trữ chính.
- Dùng repository integration test để kiểm tra query thực sự trên Map adapter.
- Chấp nhận dữ liệu mất khi JVM kết thúc; đây là giới hạn được chủ động chọn cho capstone.

## 2. Kiến trúc ứng dụng

```mermaid
flowchart TD
    A[HTTP Client] --> B[ProductController]
    B --> C[Bean Validation]
    C --> D[ProductService]
    D --> E[ProductRepository]
    E --> F[Spring Data Repository Proxy]
    F --> G[KeyValueOperations / KeyValueTemplate]
    G --> H[MapKeyValueAdapter]
    H --> I[(In-memory Map: products)]
    D --> J[ProductNotFoundException]
    J --> K[GlobalExceptionHandler]
    K --> A
```

Controller nhận request và trả response. Service điều phối nghiệp vụ. Repository cung cấp CRUD và query method. Spring Data tạo proxy cho repository; các thao tác được chuyển qua KeyValue infrastructure đến Map adapter. Map adapter giữ các entry trong bộ nhớ của tiến trình.

## 3. Cấu trúc package đề xuất

```text
src/main/java/com/example/catalog/
├── ProductCatalogApplication.java
├── config/
│   └── KeyValueConfiguration.java
└── product/
    ├── domain/
    │   └── Product.java
    ├── repository/
    │   └── ProductRepository.java
    ├── service/
    │   ├── ProductService.java
    │   └── ProductNotFoundException.java
    └── web/
        ├── ProductController.java
        ├── CreateProductRequest.java
        ├── UpdateProductRequest.java
        ├── ProductResponse.java
        ├── ApiError.java
        └── GlobalExceptionHandler.java

src/test/java/com/example/catalog/
└── product/
    ├── ProductRepositoryTests.java
    └── ProductServiceTests.java
```

Có thể điều chỉnh package theo quy ước dự án, nhưng `basePackages` của `@EnableMapRepositories` phải trỏ đúng package chứa repository interface.

## 4. Khởi tạo project và dependency

Tạo Spring Boot project có Java phù hợp với phiên bản Spring Boot đang dùng. Thêm Web, Validation, Spring Data KeyValue và Spring Data Map. Ví dụ Maven:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-web</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-validation</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.data</groupId>
        <artifactId>spring-data-keyvalue</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.data</groupId>
        <artifactId>spring-data-map</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
```

Sử dụng Spring Boot dependency management hoặc Spring Data release train tương thích để quản lý version; không tự ghép các version Spring Data khác release train. Tên artifact và package import cần khớp với phiên bản đã chọn. Không thêm `spring-boot-starter-data-jpa` vì capstone này không dùng JPA.

Lớp khởi động:

```java
@SpringBootApplication
public class ProductCatalogApplication {

    public static void main(String[] args) {
        SpringApplication.run(ProductCatalogApplication.class, args);
    }
}
```

## 5. Cấu hình MapKeyValueAdapter và repository scanning

Tạo `KeyValueTemplate` dùng `MapKeyValueAdapter`, sau đó bật Map repositories cho package repository:

```java
@Configuration
@EnableMapRepositories(
        basePackages = "com.example.catalog.product.repository",
        keyValueTemplateRef = "keyValueTemplate"
)
public class KeyValueConfiguration {

    @Bean
    KeyValueTemplate keyValueTemplate() {
        return new KeyValueTemplate(new MapKeyValueAdapter());
    }
}
```

Các import thường dùng trong Spring Data Map/KeyValue gồm:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.keyvalue.core.KeyValueTemplate;
import org.springframework.data.map.MapKeyValueAdapter;
import org.springframework.data.map.repository.config.EnableMapRepositories;
```

Nếu package của `MapKeyValueAdapter` khác trong release train dự án, dùng class tương ứng được cung cấp bởi dependency `spring-data-map`. `@EnableMapRepositories` phải trỏ đến bean template đúng tên. Không bật nhiều cấu hình repository cùng quét một package nếu chúng tạo các repository bean trùng nhau.

## 6. Xây dựng Product entity

Entity dùng `@KeySpace` để xác định keyspace và `@Id` để đánh dấu khóa định danh:

```java
@KeySpace("products")
public class Product {

    @Id
    private String id;

    private String name;
    private String category;
    private BigDecimal price;
    private int stock;
    private boolean active;

    protected Product() {
    }

    public Product(String id, String name, String category,
                   BigDecimal price, int stock, boolean active) {
        this.id = id;
        this.name = name;
        this.category = category;
        this.price = price;
        this.stock = stock;
        this.active = active;
    }

    public void updateDetails(String name, String category,
                              BigDecimal price, int stock,
                              boolean active) {
        this.name = name;
        this.category = category;
        this.price = price;
        this.stock = stock;
        this.active = active;
    }

    public String getId() { return id; }
    public String getName() { return name; }
    public String getCategory() { return category; }
    public BigDecimal getPrice() { return price; }
    public int getStock() { return stock; }
    public boolean isActive() { return active; }
}
```

Import annotation:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;
```

`BigDecimal` phù hợp với giá tiền hơn `double` vì tránh sai số nhị phân khi biểu diễn số thập phân. ID là `String` để có thể lưu UUID. Keyspace `products` tách các sản phẩm khỏi entity thuộc keyspace khác.

## 7. Khai báo ProductRepository

Repository kế thừa `KeyValueRepository` để nhận các thao tác CRUD và sorting/pagination được cung cấp bởi Spring Data:

```java
public interface ProductRepository
        extends KeyValueRepository<Product, String> {

    Iterable<Product> findByCategoryAndActive(
            String category, boolean active);

    Page<Product> findByCategoryAndActive(
            String category, boolean active, Pageable pageable);
}
```

Các import chính:

```java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.keyvalue.repository.KeyValueRepository;
```

Spring Data phân tích tên `findByCategoryAndActive` thành điều kiện equality trên hai thuộc tính. Method trả về `Page` nhận `Pageable`, nhờ đó caller có thể yêu cầu trang và thứ tự. Khả năng query method, kiểu kết quả và toán tử cần được xác nhận bằng integration test trên đúng phiên bản Map adapter đã cấu hình.

## 8. Tạo DTO cho API

Không nhận trực tiếp entity trong request. DTO giới hạn các field mà client được phép gửi và kích hoạt Bean Validation.

`CreateProductRequest`:

```java
public record CreateProductRequest(
        @NotBlank @Size(max = 120) String name,
        @NotBlank @Size(max = 60) String category,
        @NotNull @DecimalMin("0.00") BigDecimal price,
        @Min(0) int stock,
        boolean active
) {
}
```

`UpdateProductRequest`:

```java
public record UpdateProductRequest(
        @NotBlank @Size(max = 120) String name,
        @NotBlank @Size(max = 60) String category,
        @NotNull @DecimalMin("0.00") BigDecimal price,
        @Min(0) int stock,
        boolean active
) {
}
```

`ProductResponse`:

```java
public record ProductResponse(
        String id,
        String name,
        String category,
        BigDecimal price,
        int stock,
        boolean active
) {
    public static ProductResponse from(Product product) {
        return new ProductResponse(
                product.getId(),
                product.getName(),
                product.getCategory(),
                product.getPrice(),
                product.getStock(),
                product.isActive()
        );
    }
}
```

Các import validation gồm `jakarta.validation.constraints.*`. Nếu dự án muốn phân biệt không truyền `stock` với `stock = 0`, dùng `Integer` cùng `@NotNull` thay vì `int`.

## 9. Tạo exception nghiệp vụ

Khi client yêu cầu một ID không tồn tại, service ném exception có ý nghĩa rõ ràng:

```java
public class ProductNotFoundException extends RuntimeException {

    public ProductNotFoundException(String id) {
        super("Không tìm thấy sản phẩm: " + id);
    }
}
```

Không trả `null` rồi để controller tự đoán. Exception cho phép một handler tập trung ánh xạ lỗi sang HTTP response.

## 10. Xây dựng ProductService

Service điều phối thao tác và giữ các quy tắc nghiệp vụ cơ bản. ID được sinh mới khi tạo; cập nhật phải tìm entity trước khi lưu.

```java
@Service
public class ProductService {

    private final ProductRepository repository;

    public ProductService(ProductRepository repository) {
        this.repository = repository;
    }

    public Product create(CreateProductRequest request) {
        Product product = new Product(
                UUID.randomUUID().toString(),
                request.name().trim(),
                request.category().trim(),
                request.price(),
                request.stock(),
                request.active()
        );
        return repository.save(product);
    }

    public Product getRequired(String id) {
        return repository.findById(id)
                .orElseThrow(() -> new ProductNotFoundException(id));
    }

    public Page<Product> list(Pageable pageable) {
        Pageable safePageable = normalizePageable(pageable);
        return repository.findAll(safePageable);
    }

    public Page<Product> search(
            String category, boolean active, Pageable pageable) {
        Pageable safePageable = normalizePageable(pageable);
        return repository.findByCategoryAndActive(
                category, active, safePageable);
    }

    public Product update(String id, UpdateProductRequest request) {
        Product current = getRequired(id);
        current.updateDetails(
                request.name().trim(),
                request.category().trim(),
                request.price(),
                request.stock(),
                request.active()
        );
        return repository.save(current);
    }

    public void delete(String id) {
        Product current = getRequired(id);
        repository.delete(current);
    }

    private Pageable normalizePageable(Pageable pageable) {
        int page = Math.max(pageable.getPageNumber(), 0);
        int size = Math.min(Math.max(pageable.getPageSize(), 1), 100);
        return PageRequest.of(page, size, pageable.getSort());
    }
}
```

Các import chính gồm `Page`, `Pageable`, `PageRequest`, `UUID` và `@Service`. `normalizePageable` giới hạn page size từ 1 đến 100 để tránh client yêu cầu một trang quá lớn. Trong ứng dụng thực tế, cần quyết định rõ cách xử lý tham số trang không hợp lệ thay vì âm thầm chuẩn hóa nếu API contract yêu cầu trả lỗi 400.

Lưu ý: `existsById` rồi `save` không phải thao tác tạo duy nhất nguyên tử khi có nhiều writer. Capstone sinh UUID để giảm nguy cơ trùng ID trong demo; đây không phải unique constraint hoặc transaction. Map adapter cũng không cung cấp phối hợp giữa nhiều JVM.

## 11. Xây dựng ProductController

Controller cung cấp các endpoint REST:

```java
@RestController
@RequestMapping("/api/products")
public class ProductController {

    private final ProductService service;

    public ProductController(ProductService service) {
        this.service = service;
    }

    @PostMapping
    public ResponseEntity<ProductResponse> create(
            @Valid @RequestBody CreateProductRequest request) {
        Product product = service.create(request);
        return ResponseEntity.status(HttpStatus.CREATED)
                .body(ProductResponse.from(product));
    }

    @GetMapping("/{id}")
    public ProductResponse get(@PathVariable String id) {
        return ProductResponse.from(service.getRequired(id));
    }

    @GetMapping
    public Page<ProductResponse> list(
            @PageableDefault(size = 20, sort = "name") Pageable pageable) {
        return service.list(pageable).map(ProductResponse::from);
    }

    @GetMapping("/search")
    public Page<ProductResponse> search(
            @RequestParam String category,
            @RequestParam boolean active,
            @PageableDefault(size = 20, sort = "name") Pageable pageable) {
        return service.search(category, active, pageable)
                .map(ProductResponse::from);
    }

    @PutMapping("/{id}")
    public ProductResponse update(
            @PathVariable String id,
            @Valid @RequestBody UpdateProductRequest request) {
        return ProductResponse.from(service.update(id, request));
    }

    @DeleteMapping("/{id}")
    public ResponseEntity<Void> delete(@PathVariable String id) {
        service.delete(id);
        return ResponseEntity.noContent().build();
    }
}
```

Các import Spring Web thường dùng gồm `@RestController`, `@RequestMapping`, `@GetMapping`, `@PostMapping`, `@PutMapping`, `@DeleteMapping`, `@PathVariable`, `@RequestParam`, `@RequestBody`, `@Valid`, `@PageableDefault`, `ResponseEntity` và `HttpStatus`.

Spring Data Web có thể phân tích query parameter `page`, `size` và `sort` thành `Pageable` nếu dependency/configuration web phù hợp được bật. Ví dụ:

```text
GET /api/products?page=0&size=10&sort=price,desc
GET /api/products/search?category=books&active=true&page=0&size=5&sort=name,asc
```

Đường dẫn `/search` cần được khai báo sao cho không bị route `/{id}` che khuất; trong Spring MVC, mapping tĩnh thường được ưu tiên, nhưng nên kiểm tra bằng MockMvc integration test.

## 12. Xử lý lỗi tập trung

Tạo payload lỗi đơn giản:

```java
public record ApiError(String code, String message) {
}
```

Handler:

```java
@RestControllerAdvice
public class GlobalExceptionHandler {

    @ExceptionHandler(ProductNotFoundException.class)
    public ResponseEntity<ApiError> handleNotFound(
            ProductNotFoundException exception) {
        return ResponseEntity.status(HttpStatus.NOT_FOUND)
                .body(new ApiError(
                        "PRODUCT_NOT_FOUND", exception.getMessage()));
    }

    @ExceptionHandler(MethodArgumentNotValidException.class)
    public ResponseEntity<ApiError> handleValidation(
            MethodArgumentNotValidException exception) {
        return ResponseEntity.badRequest()
                .body(new ApiError(
                        "INVALID_PRODUCT",
                        "Dữ liệu sản phẩm không hợp lệ"));
    }
}
```

Trong production, có thể trả danh sách lỗi theo field thay vì một thông báo tổng quát. Không trả stack trace hoặc chi tiết nội bộ của adapter cho client.

## 13. Nạp một ít dữ liệu mẫu (tùy chọn)

Để thử API nhanh, có thể tạo một seeder chỉ bật trong profile local:

```java
@Component
@Profile("local")
public class ProductDataInitializer implements ApplicationRunner {

    private final ProductRepository repository;

    public ProductDataInitializer(ProductRepository repository) {
        this.repository = repository;
    }

    @Override
    public void run(ApplicationArguments args) {
        seedIfMissing("seed-book-001", "Spring in Action", "books",
                new BigDecimal("39.90"), 12, true);
        seedIfMissing("seed-device-001", "Wireless Mouse", "accessories",
                new BigDecimal("24.50"), 30, true);
        seedIfMissing("seed-book-002", "Java Fundamentals", "books",
                new BigDecimal("29.00"), 0, false);
    }

    private void seedIfMissing(String id, String name, String category,
                               BigDecimal price, int stock, boolean active) {
        if (!repository.existsById(id)) {
            repository.save(new Product(
                    id, name, category, price, stock, active));
        }
    }
}
```

Seeder dùng ID ổn định và chỉ tạo mục còn thiếu. Với Map adapter mới trong một JVM, dữ liệu thường được tạo lại sau restart vì Map cũ đã mất cùng tiến trình. Nếu thay bằng backend bền vững, cách create-if-missing giúp giữ các bản ghi đã tồn tại. Khi chạy nhiều instance trên backend dùng chung, `existsById` rồi `save` vẫn có race condition; cần thao tác insert-if-absent hoặc migration job được điều phối.

Để bật seeder, chạy profile `local`. Không bật dữ liệu demo trong môi trường có dữ liệu nghiệp vụ thật.

## 14. Kiểm thử repository với Map adapter thật

Repository integration test xác minh Spring Data phân tích và thực thi query method, thay vì chỉ xác minh service gọi đúng method.

```java
@SpringBootTest
class ProductRepositoryTests {

    @Autowired
    ProductRepository repository;

    @BeforeEach
    void setUp() {
        repository.deleteAll();
        repository.saveAll(List.of(
                new Product("p-01", "Keyboard", "accessories",
                        new BigDecimal("45.00"), 10, true),
                new Product("p-02", "Mouse", "accessories",
                        new BigDecimal("20.00"), 0, false),
                new Product("p-03", "Java Book", "books",
                        new BigDecimal("35.00"), 5, true)
        ));
    }

    @Test
    void findsActiveProductsInCategory() {
        Iterable<Product> result =
                repository.findByCategoryAndActive("accessories", true);

        List<String> ids = StreamSupport.stream(result.spliterator(), false)
                .map(Product::getId)
                .toList();

        assertEquals(List.of("p-01"), ids);
    }

    @Test
    void pagesProductsInRequestedOrder() {
        Pageable pageable = PageRequest.of(
                0, 2, Sort.by(Sort.Order.asc("price"), Sort.Order.asc("id")));

        Page<Product> page = repository.findAll(pageable);

        assertEquals(2, page.getContent().size());
        assertEquals("p-02", page.getContent().get(0).getId());
        assertTrue(page.hasNext());
    }
}
```

Test cần các import JUnit, Spring Boot Test, `Page`, `Pageable`, `PageRequest`, `Sort`, `StreamSupport` và collection. Nếu `toList()` không có trong Java version dự án, dùng `collect(Collectors.toList())`.

Mỗi test dọn keyspace trước khi seed fixture. Nếu adapter hoặc application context được chia sẻ giữa các test, việc cô lập dữ liệu rất quan trọng để kết quả không phụ thuộc thứ tự chạy. Nếu `findAll(Pageable)` hoặc query method có semantics khác trong version đang dùng, điều chỉnh test theo API thật và giữ nguyên tiêu chí kiểm tra kết quả.

## 15. Kiểm thử service và validation

Service unit test có thể dùng Mockito để kiểm tra logic not-found và việc repository không được gọi khi dữ liệu đầu vào sai. Ví dụ:

```java
@ExtendWith(MockitoExtension.class)
class ProductServiceTests {

    @Mock
    ProductRepository repository;

    @InjectMocks
    ProductService service;

    @Test
    void throwsNotFoundForUnknownId() {
        when(repository.findById("missing")).thenReturn(Optional.empty());

        assertThrows(ProductNotFoundException.class,
                () -> service.getRequired("missing"));
    }
}
```

Validation DTO nên được kiểm tra qua MVC test hoặc `Validator` thực tế. Tối thiểu cần xác minh tên rỗng, category rỗng, giá âm và stock âm bị từ chối trước khi service lưu dữ liệu.

## 16. Chạy và thử REST API

Chạy test:

```bash
./mvnw test
```

Trên Windows có thể dùng:

```powershell
.\mvnw.cmd test
```

Chạy ứng dụng:

```bash
./mvnw spring-boot:run
```

Tạo sản phẩm:

```bash
curl -X POST http://localhost:8080/api/products \
  -H "Content-Type: application/json" \
  -d '{
    "name": "Mechanical Keyboard",
    "category": "accessories",
    "price": 79.90,
    "stock": 15,
    "active": true
  }'
```

Response thành công có HTTP `201 Created` và ID được sinh tự động.

Liệt kê và sắp xếp:

```bash
curl "http://localhost:8080/api/products?page=0&size=10&sort=price,desc"
```

Tìm theo category và trạng thái:

```bash
curl "http://localhost:8080/api/products/search?category=accessories&active=true&page=0&size=10&sort=name,asc"
```

Đọc, cập nhật và xóa theo ID trả về từ thao tác tạo:

```bash
curl http://localhost:8080/api/products/{id}

curl -X PUT http://localhost:8080/api/products/{id} \
  -H "Content-Type: application/json" \
  -d '{
    "name": "Mechanical Keyboard Pro",
    "category": "accessories",
    "price": 99.90,
    "stock": 8,
    "active": true
  }'

curl -X DELETE http://localhost:8080/api/products/{id}
```

Thay `{id}` bằng ID thực, không gửi nguyên dấu ngoặc nhọn. Sau khi xóa, request GET cùng ID phải trả HTTP `404 Not Found`.

## 17. Tiêu chí nghiệm thu

Capstone được xem là hoàn thành khi các tiêu chí sau đều đạt:

| Nhóm | Tiêu chí |
|---|---|
| Cấu hình | Application context khởi động; Map repository được scan đúng package |
| Mapping | `Product` được lưu trong keyspace `products`, ID được mapping đúng |
| CRUD | Tạo, đọc, cập nhật và xóa sản phẩm hoạt động |
| Query | `findByCategoryAndActive` trả đúng tập sản phẩm |
| Sorting | Danh sách có thứ tự theo thuộc tính được yêu cầu |
| Pagination | Trang có đúng kích thước, metadata và trang tiếp theo phù hợp |
| Validation | Tên/category rỗng, giá âm và stock âm bị từ chối |
| Exception | ID không tồn tại trả HTTP 404; request không hợp lệ trả HTTP 400 |
| Isolation | Repository test tự chuẩn bị và dọn dữ liệu, không phụ thuộc test khác |
| Giới hạn | Có thể giải thích dữ liệu Map mất khi JVM dừng và không chia sẻ giữa instance |

## 18. Các tình huống lỗi cần tự thử

1. Gửi request tạo sản phẩm với `name` rỗng.
2. Gửi giá âm hoặc stock âm.
3. Đọc một ID không tồn tại.
4. Cập nhật một ID không tồn tại.
5. Xóa cùng một ID hai lần.
6. Gửi `size=10000` và xác minh service giới hạn page size theo chính sách đã chọn.
7. Tìm category không có sản phẩm.
8. Tạo nhiều sản phẩm cùng giá và xác minh sort có tie-breaker ID nếu cần thứ tự ổn định.
9. Khởi động lại JVM và quan sát dữ liệu Map được tạo lại hoặc mất đi tùy seeder có bật hay không.

Ghi lại request, response status và kết quả repository để giải thích lỗi phát sinh ở controller validation, service, query infrastructure hay adapter.

## 19. Những giới hạn cần hiểu sau capstone

Map repository phù hợp với bài thực hành và dữ liệu tạm trong một tiến trình. Không nên coi capstone này là cấu hình production cho danh mục sản phẩm thật nếu dữ liệu cần bền vững hoặc nhiều instance cùng truy cập.

- **Volatile:** dữ liệu trong heap mất khi tiến trình kết thúc, trừ khi ứng dụng có cơ chế lưu riêng.
- **Local:** mỗi JVM có Map riêng; hai replica không tự chia sẻ dữ liệu.
- **No automatic transaction:** nhiều lần gọi repository không tự trở thành một transaction rollback được.
- **No implicit uniqueness:** lưu cùng keyspace và ID có thể ghi đè entry; Map không tự áp dụng unique constraint cho category/name.
- **Query cost:** lọc theo field có thể quét keyspace; sort và page có thể cần collection tạm trong heap.
- **Concurrency:** cấu trúc Map an toàn đồng thời không đồng nghĩa chuỗi read-check-write nguyên tử.
- **No automatic TTL/backup:** cần tự thiết kế vòng đời dữ liệu hoặc chọn backend cung cấp các khả năng đó.

Nếu danh mục trở thành dữ liệu nghiệp vụ thật, hãy đánh giá relational/document/key-value store theo access pattern, yêu cầu index, transaction, durability, backup và khả năng vận hành. Có thể giữ application service ổn định bằng một application port và thay persistence adapter, nhưng vẫn phải kiểm thử lại mapping, query semantics và consistency.

## 20. Bài mở rộng

Sau khi hoàn thành yêu cầu chính, có thể mở rộng theo các hướng:

1. Thêm query `findByPriceBetween` và kiểm thử giá trị đúng bằng hai biên.
2. Thêm filter nhiều điều kiện như category, active và stock lớn hơn 0.
3. Thêm `Sort` nhiều thuộc tính với ID làm tie-breaker.
4. Tách `ProductStore` application port khỏi `ProductRepository` để dễ thay backend.
5. Viết một adapter riêng cho một remote key-value service giả lập và contract test cho keyspace/ID.
6. Bổ sung audit event khi sản phẩm được tạo, cập nhật hoặc xóa.
7. Thiết kế thao tác cập nhật tồn kho có kiểm soát đồng thời; giải thích vì sao `findById` rồi `save` có thể lost update.
8. Bổ sung security scope và tenant ownership nếu catalog được chia sẻ cho nhiều cửa hàng.
9. Thay Map bằng backend bền vững và viết migration/backfill có thể chạy lại.

## 21. Checklist bàn giao

| Hạng mục | Hoàn tất |
|---|---|
| Cấu hình `MapKeyValueAdapter` và `KeyValueTemplate` | ☐ |
| Bật `@EnableMapRepositories` đúng package | ☐ |
| Entity `Product` có `@KeySpace` và `@Id` | ☐ |
| Repository có CRUD và query method | ☐ |
| Service xử lý create/read/update/delete | ☐ |
| DTO có Bean Validation | ☐ |
| Controller cung cấp REST endpoints | ☐ |
| Exception handler ánh xạ lỗi | ☐ |
| Repository integration tests chạy trên Map adapter | ☐ |
| API test xác nhận validation và HTTP status | ☐ |
| Đã thử sorting và pagination | ☐ |
| Đã ghi nhận giới hạn durability/concurrency của Map | ☐ |

Hoàn thành capstone khi Product Catalog có thể chạy từ Spring Boot, repository thực sự thao tác trên Map adapter và REST API thực hiện được các luồng CRUD, tìm kiếm, sort và pagination. Bộ kiểm thử phải xác minh query trên adapter thật, validation và lỗi API. Quan trọng hơn, người học cần giải thích được vì sao Map phù hợp với demo trong một JVM và những yêu cầu nào — durability, chia sẻ nhiều instance, transaction, index hoặc atomic update — sẽ buộc ứng dụng chuyển sang kho lưu trữ chuyên dụng.
