# Dựng bộ lọc tìm kiếm bằng Specification với các điều kiện tùy chọn

## Mục tiêu thực hành

Trong bài thực hành này, bạn sẽ xây dựng API tìm kiếm sản phẩm bằng Java và Spring Data JPA `Specification`. Khi hoàn thành, bạn có thể:

- Mô hình hóa từng điều kiện tìm kiếm thành một đặc tả có thể tái sử dụng.
- Chỉ thêm điều kiện khi người dùng thực sự truyền giá trị.
- Kết hợp các điều kiện bằng `AND`, đồng thời dùng `OR` bên trong một điều kiện tìm kiếm nhiều trường.
- Tách mô tả điều kiện khỏi cách truy vấn và thực thi của cơ sở dữ liệu.
- Thêm phân trang, sắp xếp có kiểm soát và kiểm thử nhiều tổ hợp bộ lọc.

## 1. Bài toán và kết quả mong đợi

Một cửa hàng có danh mục sản phẩm lớn. Màn hình tìm kiếm cho phép người dùng kết hợp các tiêu chí tùy ý: từ khóa, danh mục, trạng thái và khoảng giá. Có người chỉ tìm theo từ khóa; người khác lọc theo danh mục và trạng thái; một số người kết hợp tất cả tiêu chí.

Ta cần cung cấp endpoint:

```http
GET /api/products?keyword=bluetooth&category=audio&status=ACTIVE&minPrice=500000&maxPrice=2000000&page=0&size=20&sortBy=price&direction=asc
```

Mỗi tham số bộ lọc đều tùy chọn. Nếu tham số không được gửi, API không áp dụng điều kiện tương ứng. Khi nhiều điều kiện được gửi, một sản phẩm phải thỏa mãn tất cả điều kiện đó. Riêng `keyword` phải khớp tên **hoặc** mô tả sản phẩm.

Kết quả là một trang dữ liệu, gồm danh sách sản phẩm và thông tin phân trang. Ví dụ rút gọn:

```json
{
  "content": [
    {
      "id": 12,
      "name": "Tai nghe Bluetooth",
      "category": "audio",
      "price": 1250000.00,
      "status": "ACTIVE"
    }
  ],
  "number": 0,
  "size": 20,
  "totalElements": 1,
  "totalPages": 1
}
```

Trong bài này, `Specification` là cách diễn đạt điều kiện truy vấn bằng Criteria API. Ta mô tả *sản phẩm nào phù hợp*; Spring Data JPA chuyển đặc tả thành truy vấn và nhà cung cấp JPA tạo SQL phù hợp với cơ sở dữ liệu.

## 2. Chuẩn bị dự án và mô hình dữ liệu

Ví dụ dùng Java 17 trở lên, Spring Boot 3.x, Spring Data JPA và Jakarta Persistence. Dự án cần các dependency do Spring Boot quản lý phiên bản:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-web</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-data-jpa</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-validation</artifactId>
    </dependency>
    <dependency>
        <groupId>com.h2database</groupId>
        <artifactId>h2</artifactId>
        <scope>test</scope>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
```

Tạo enum trạng thái:

```java
package com.example.catalog.product;

public enum ProductStatus {
    DRAFT,
    ACTIVE,
    DISCONTINUED
}
```

Tạo entity `Product`. Các trường `name`, `description`, `category`, `price` và `status` phục vụ bộ lọc; `createdAt` được dùng làm giá trị sắp xếp mặc định nếu muốn mở rộng API.

```java
package com.example.catalog.product;

import jakarta.persistence.*;
import java.math.BigDecimal;
import java.time.LocalDateTime;

@Entity
@Table(name = "products")
public class Product {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, length = 160)
    private String name;

    @Column(length = 2000)
    private String description;

    @Column(nullable = false, length = 80)
    private String category;

    @Column(nullable = false, precision = 12, scale = 2)
    private BigDecimal price;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false, length = 24)
    private ProductStatus status;

    @Column(nullable = false)
    private LocalDateTime createdAt;

    protected Product() {
        // JPA cần constructor không tham số.
    }

    public Product(String name, String description, String category,
                   BigDecimal price, ProductStatus status,
                   LocalDateTime createdAt) {
        this.name = name;
        this.description = description;
        this.category = category;
        this.price = price;
        this.status = status;
        this.createdAt = createdAt;
    }

    public Long getId() { return id; }
    public String getName() { return name; }
    public String getDescription() { return description; }
    public String getCategory() { return category; }
    public BigDecimal getPrice() { return price; }
    public ProductStatus getStatus() { return status; }
    public LocalDateTime getCreatedAt() { return createdAt; }
}
```

Giữ giá dưới dạng `BigDecimal` để tránh sai số nhị phân của `float`/`double` khi so sánh tiền. Trạng thái được lưu bằng `EnumType.STRING` để dữ liệu không phụ thuộc vị trí ordinal của enum.

## 3. Khai báo đầu vào tìm kiếm

Tạo record nhận các tham số bộ lọc. Giá tối thiểu và tối đa có thể vắng mặt; nếu được gửi, chúng phải không âm.

```java
package com.example.catalog.product;

import jakarta.validation.constraints.DecimalMin;
import java.math.BigDecimal;

public record ProductSearchRequest(
    String keyword,
    String category,
    ProductStatus status,
    @DecimalMin(value = "0.00", message = "Giá tối thiểu phải không âm")
    BigDecimal minPrice,
    @DecimalMin(value = "0.00", message = "Giá tối đa phải không âm")
    BigDecimal maxPrice
) {}
```

Đây là dữ liệu đầu vào, chưa phải câu truy vấn. Không ghép chuỗi SQL từ những giá trị này. Ta sẽ chuyển từng giá trị hợp lệ thành một `Specification` và để Criteria API tạo biểu thức truy vấn có tham số.

## 4. Viết các Specification nhỏ

Tạo `ProductSpecifications`. Mỗi phương thức trả về một điều kiện độc lập. Việc tách nhỏ giúp kiểm thử, tái sử dụng và đọc ý nghĩa truy vấn dễ hơn.

```java
package com.example.catalog.product;

import org.springframework.data.jpa.domain.Specification;

import java.math.BigDecimal;
import java.util.Locale;

public final class ProductSpecifications {
    private ProductSpecifications() {}

    public static Specification<Product> nameOrDescriptionContains(String keyword) {
        String normalized = escapeLike(keyword.trim().toLowerCase(Locale.ROOT));
        String pattern = "%" + normalized + "%";

        return (root, query, cb) -> cb.or(
            cb.like(cb.lower(root.<String>get("name")), pattern, '\\'),
            cb.like(cb.lower(root.<String>get("description")), pattern, '\\')
        );
    }

    public static Specification<Product> categoryEquals(String category) {
        String normalized = category.trim().toLowerCase(Locale.ROOT);
        return (root, query, cb) -> cb.equal(
            cb.lower(root.<String>get("category")), normalized
        );
    }

    public static Specification<Product> statusEquals(ProductStatus status) {
        return (root, query, cb) -> cb.equal(root.get("status"), status);
    }

    public static Specification<Product> priceAtLeast(BigDecimal minPrice) {
        return (root, query, cb) -> cb.greaterThanOrEqualTo(
            root.<BigDecimal>get("price"), minPrice
        );
    }

    public static Specification<Product> priceAtMost(BigDecimal maxPrice) {
        return (root, query, cb) -> cb.lessThanOrEqualTo(
            root.<BigDecimal>get("price"), maxPrice
        );
    }

    private static String escapeLike(String value) {
        return value.replace("\\", "\\\\")
                    .replace("%", "\\%")
                    .replace("_", "\\_");
    }
}
```

Hãy chú ý hai điểm:

- `nameOrDescriptionContains` dùng `OR`: từ khóa có thể xuất hiện trong tên hoặc mô tả. Các bộ lọc độc lập sẽ được nối với nhau bằng `AND` ở bước tiếp theo.
- `escapeLike` giữ `%` và `_` do người dùng nhập như ký tự thông thường. Nếu không escape, hai ký tự này có ý nghĩa wildcard trong biểu thức `LIKE`. Ký tự `\\` được truyền làm ký tự escape cho Criteria API.

`root.get("name")` tham chiếu thuộc tính entity, không phải tên cột SQL. Với dự án lớn, có thể bật JPA static metamodel để thay chuỗi bằng `Product_` và phát hiện lỗi tên thuộc tính ngay khi biên dịch.

## 5. Kết hợp các điều kiện tùy chọn

Tạo phương thức dựng đặc tả tổng hợp. Bắt đầu bằng `cb.conjunction()`, tương đương điều kiện đúng, nên khi không có bộ lọc nào thì truy vấn trả về mọi sản phẩm phù hợp với quyền truy cập và phạm vi dữ liệu của ứng dụng.

```java
public static Specification<Product> from(ProductSearchRequest filter) {
    Specification<Product> spec = (root, query, cb) -> cb.conjunction();

    if (filter.keyword() != null && !filter.keyword().isBlank()) {
        spec = spec.and(nameOrDescriptionContains(filter.keyword()));
    }
    if (filter.category() != null && !filter.category().isBlank()) {
        spec = spec.and(categoryEquals(filter.category()));
    }
    if (filter.status() != null) {
        spec = spec.and(statusEquals(filter.status()));
    }
    if (filter.minPrice() != null) {
        spec = spec.and(priceAtLeast(filter.minPrice()));
    }
    if (filter.maxPrice() != null) {
        spec = spec.and(priceAtMost(filter.maxPrice()));
    }

    return spec;
}
```

Thêm phương thức `from` vào bên trong lớp `ProductSpecifications` ở phần trước, ngay trước dấu `}` cuối cùng của lớp. Các đoạn `if` ở đây chỉ quyết định điều kiện nào được đưa vào đặc tả; chúng không tự tạo SQL hay quy định thứ tự đọc từng bản ghi. Khi chạy, Spring Data JPA kết hợp các predicate và gửi truy vấn đến database.

Ta có thể hình dung biểu thức tổng hợp như sau:

```text
keyword (name LIKE ... OR description LIKE ...)
    AND category = ...
    AND status = ...
    AND price >= ...
    AND price <= ...
```

Những dòng ứng với tham số bị bỏ trống sẽ không xuất hiện trong biểu thức. Đây là điểm cốt lõi của bài tập: đặc tả kết quả cần tìm được tạo từ tập điều kiện thực sự có mặt.

## 6. Kết nối Specification với repository

Kế thừa `JpaSpecificationExecutor<Product>` để repository có thể nhận đặc tả.

```java
package com.example.catalog.product;

import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.JpaSpecificationExecutor;

public interface ProductRepository extends
        JpaRepository<Product, Long>,
        JpaSpecificationExecutor<Product> {
}
```

Khi gọi `findAll(specification, pageable)`, Spring Data JPA tạo truy vấn dữ liệu và truy vấn đếm cho trang kết quả. Ta không phải viết một phương thức repository riêng cho từng tổ hợp bộ lọc.

## 7. Xử lý phân trang và sắp xếp an toàn

Tạo service để kiểm tra quy tắc nghiệp vụ của bộ lọc, giới hạn kích thước trang và danh sách thuộc tính được phép sắp xếp. Người dùng chỉ được chọn những trường đã công bố; không chuyển trực tiếp một chuỗi tùy ý thành đường dẫn thuộc tính.

```java
package com.example.catalog.product;

import org.springframework.data.domain.*;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.web.server.ResponseStatusException;

import java.util.Set;

@Service
public class ProductSearchService {
    private static final Set<String> SORTABLE_FIELDS =
        Set.of("name", "price", "createdAt");

    private final ProductRepository repository;

    public ProductSearchService(ProductRepository repository) {
        this.repository = repository;
    }

    public Page<Product> search(ProductSearchRequest filter,
                                int page, int size,
                                String sortBy, String direction) {
        if (page < 0) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST,
                "page phải lớn hơn hoặc bằng 0");
        }
        if (size < 1 || size > 100) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST,
                "size phải nằm trong khoảng 1 đến 100");
        }
        if (filter.minPrice() != null && filter.maxPrice() != null
                && filter.minPrice().compareTo(filter.maxPrice()) > 0) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST,
                "minPrice không được lớn hơn maxPrice");
        }
        if (sortBy == null || !SORTABLE_FIELDS.contains(sortBy)) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST,
                "Trường sắp xếp không được hỗ trợ");
        }

        Sort.Direction sortDirection;
        try {
            sortDirection = Sort.Direction.fromString(direction);
        } catch (IllegalArgumentException ex) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST,
                "direction chỉ nhận asc hoặc desc");
        }

        Pageable pageable = PageRequest.of(
            page, size, Sort.by(sortDirection, sortBy)
        );
        return repository.findAll(ProductSpecifications.from(filter), pageable);
    }
}
```

Kiểm tra `minPrice` và `maxPrice` ở tầng service vì đây là quy tắc liên quan đồng thời hai trường. Việc giới hạn `sortBy` ngăn người dùng yêu cầu sắp xếp theo thuộc tính nội bộ hoặc thuộc tính không được hỗ trợ. Giá trị bộ lọc vẫn được Criteria API xử lý như dữ liệu tham số.

## 8. Công bố endpoint tìm kiếm

Tạo DTO phản hồi để không trả entity JPA trực tiếp ra API:

```java
package com.example.catalog.product;

import java.math.BigDecimal;

public record ProductResponse(
    Long id,
    String name,
    String category,
    BigDecimal price,
    ProductStatus status
) {
    public static ProductResponse from(Product product) {
        return new ProductResponse(
            product.getId(), product.getName(), product.getCategory(),
            product.getPrice(), product.getStatus()
        );
    }
}
```

Controller nhận record bộ lọc từ query parameters và trả về trang DTO:

```java
package com.example.catalog.product;

import jakarta.validation.Valid;
import org.springframework.data.domain.Page;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api/products")
public class ProductController {
    private final ProductSearchService searchService;

    public ProductController(ProductSearchService searchService) {
        this.searchService = searchService;
    }

    @GetMapping
    public Page<ProductResponse> search(
            @Valid @ModelAttribute ProductSearchRequest filter,
            @RequestParam(defaultValue = "0") int page,
            @RequestParam(defaultValue = "20") int size,
            @RequestParam(defaultValue = "createdAt") String sortBy,
            @RequestParam(defaultValue = "desc") String direction) {

        return searchService.search(filter, page, size, sortBy, direction)
            .map(ProductResponse::from);
    }
}
```

Đảm bảo dự án đã bật Bean Validation thông qua `spring-boot-starter-validation`. Với cấu hình Spring MVC thông thường, `@Valid` kích hoạt kiểm tra `@DecimalMin` trên record. Service tiếp tục kiểm tra các quy tắc chéo và giới hạn phân trang.

## 9. Kiểm thử các tổ hợp điều kiện

Kiểm thử tích hợp repository bằng `@DataJpaTest`. Ta cần chứng minh ba hành vi: không có bộ lọc thì không vô tình loại dữ liệu; nhiều điều kiện được nối bằng `AND`; từ khóa tìm trên cả tên lẫn mô tả.

```java
package com.example.catalog.product;

import jakarta.persistence.EntityManager;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.orm.jpa.DataJpaTest;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Sort;

import java.math.BigDecimal;
import java.time.LocalDateTime;

import static org.assertj.core.api.Assertions.assertThat;

@DataJpaTest
class ProductSpecificationTest {
    @Autowired
    private ProductRepository repository;

    @Autowired
    private EntityManager entityManager;

    @BeforeEach
    void setUp() {
        LocalDateTime now = LocalDateTime.of(2026, 12, 1, 9, 0);
        entityManager.persist(new Product(
            "Tai nghe Bluetooth", "Chống ồn chủ động", "audio",
            new BigDecimal("1200000"), ProductStatus.ACTIVE, now));
        entityManager.persist(new Product(
            "Loa mini", "Kết nối Bluetooth 5.3", "audio",
            new BigDecimal("800000"), ProductStatus.ACTIVE, now.plusDays(1)));
        entityManager.persist(new Product(
            "Tai nghe có dây", "Dành cho chơi game", "audio",
            new BigDecimal("400000"), ProductStatus.ACTIVE, now.plusDays(2)));
        entityManager.persist(new Product(
            "Tai nghe Bluetooth Pro", "Phiên bản mới", "audio",
            new BigDecimal("1500000"), ProductStatus.DRAFT, now.plusDays(3)));
        entityManager.flush();
    }

    @Test
    void returnsAllProductsWhenNoFilterIsProvided() {
        ProductSearchRequest filter = new ProductSearchRequest(
            null, null, null, null, null);

        Page<Product> result = repository.findAll(
            ProductSpecifications.from(filter), PageRequest.of(0, 20));

        assertThat(result.getTotalElements()).isEqualTo(4);
    }

    @Test
    void combinesFiltersAndMatchesKeywordInNameOrDescription() {
        ProductSearchRequest filter = new ProductSearchRequest(
            "bluetooth", "audio", ProductStatus.ACTIVE,
            new BigDecimal("800000"), new BigDecimal("1200000"));

        Page<Product> result = repository.findAll(
            ProductSpecifications.from(filter),
            PageRequest.of(0, 20, Sort.by("price")));

        assertThat(result.getContent())
            .extracting(Product::getName)
            .containsExactly("Loa mini", "Tai nghe Bluetooth");
    }

    @Test
    void appliesOnlyTheMinimumPriceWhenMaximumIsAbsent() {
        ProductSearchRequest filter = new ProductSearchRequest(
            null, null, null, new BigDecimal("1000000"), null);

        Page<Product> result = repository.findAll(
            ProductSpecifications.from(filter), PageRequest.of(0, 20));

        assertThat(result.getTotalElements()).isEqualTo(2);
    }
}
```

Ở bài kiểm thử thứ hai, sản phẩm `Tai nghe Bluetooth` khớp từ khóa qua tên, còn `Loa mini` khớp qua mô tả. Cả hai đều nằm trong danh mục `audio`, có trạng thái `ACTIVE` và giá nằm trong khoảng đóng `[800000, 1200000]`. Sản phẩm giá thấp hơn và sản phẩm `DRAFT` bị loại bởi các điều kiện tương ứng.

Chạy kiểm thử bằng lệnh Maven:

```bash
mvn test -Dtest=ProductSpecificationTest
```

Nếu dự án dùng Gradle, chạy task kiểm thử tương ứng của dự án. Bài thực hành tập trung xác minh kết quả truy vấn ở repository; không cần kết nối cơ sở dữ liệu production.

## 10. Thử API bằng các tình huống

Sau khi khởi động ứng dụng và nạp dữ liệu mẫu, thử các yêu cầu sau:

| Tình huống | Query string | Kết quả cần quan sát |
|---|---|---|
| Không lọc | `/api/products` | Trả về mọi sản phẩm mà người gọi được phép xem, theo trang mặc định |
| Chỉ tìm từ khóa | `/api/products?keyword=bluetooth` | Tìm trong tên hoặc mô tả, không phân biệt chữ hoa/thường |
| Một điều kiện phân loại | `/api/products?category=audio` | Chỉ trả sản phẩm thuộc danh mục `audio` |
| Kết hợp trạng thái và giá | `/api/products?status=ACTIVE&minPrice=500000&maxPrice=2000000` | Mọi điều kiện được áp dụng đồng thời |
| Phân trang và sắp xếp | `/api/products?page=1&size=10&sortBy=price&direction=desc` | Trả trang thứ hai, tối đa 10 phần tử, giá giảm dần |
| Khoảng giá không hợp lệ | `/api/products?minPrice=2000000&maxPrice=500000` | Trả HTTP 400 với thông báo quy tắc khoảng giá |
| Trường sắp xếp không hỗ trợ | `/api/products?sortBy=internalNote` | Trả HTTP 400; không đưa thuộc tính tùy ý vào `Sort` |

Đối chiếu số lượng kết quả, thứ tự, `totalElements`, `totalPages` và mã HTTP. Nếu dữ liệu mẫu khác ví dụ, hãy ghi lại dữ liệu đã nạp trước khi kết luận truy vấn sai.

## 11. Những điểm cần cân nhắc khi mở rộng

**Bộ lọc rỗng và null.** Quyết định rõ chuỗi rỗng được xem như không có bộ lọc hay là giá trị cần tìm. Trong bài này, `keyword` và `category` rỗng hoặc chỉ có khoảng trắng được bỏ qua; enum và giá trị số chỉ được bỏ qua khi là `null`.

**Quan hệ giữa các bảng.** Nếu danh mục là entity riêng, có thể dùng `root.join("category", JoinType.INNER)` rồi lọc theo thuộc tính của entity danh mục. Khi join quan hệ một-nhiều, một sản phẩm có thể xuất hiện nhiều lần trong kết quả; cân nhắc `query.distinct(true)` và kiểm tra truy vấn đếm khi phân trang.

**Phân trang và fetch.** Không nên tùy tiện thêm fetch join cho quan hệ collection vào truy vấn phân trang. Điều đó có thể làm nhân bản hàng hoặc khiến ORM phải phân trang trong bộ nhớ. Có thể dùng projection, truy vấn hai bước hoặc chiến lược tải dữ liệu riêng sau khi đã lấy trang ID.

**Hiệu năng.** Dùng `EXPLAIN` trên database thực để xem kế hoạch thực thi. Cân nhắc index cho các cột thường lọc như `status`, `category`, `price`; tìm kiếm `%keyword%` có thể không dùng B-tree index thông thường hiệu quả. Với nhu cầu tìm kiếm văn bản lớn, cân nhắc full-text search hoặc search engine chuyên dụng.

**Bảo mật và phạm vi dữ liệu.** Parameter binding giúp giá trị lọc không trở thành cú pháp SQL. Tuy nhiên, bộ lọc không thay thế kiểm soát quyền. Nếu người dùng chỉ được xem sản phẩm của cửa hàng hoặc tenant mình, điều kiện tenant/authorization phải luôn được thêm từ ngữ cảnh xác thực ở server, không nhận `tenantId` tùy ý từ query string. Danh sách trường sắp xếp cần allow-list như ví dụ.

**Kiểm thử.** Ngoài các ca mẫu, hãy kiểm tra chuỗi có `%`, `_`, dấu gạch chéo ngược, chữ hoa/thường, giá trị bằng đúng ngưỡng, không có kết quả, enum sai, trang vượt giới hạn và bộ lọc có nhiều điều kiện cùng lúc.

## 12. Bài tập mở rộng

Hoàn thiện các yêu cầu sau trong dự án:

1. Thêm `createdFrom` và `createdTo` kiểu `LocalDate` vào request. Chuyển ngày đầu thành đầu ngày và ngày cuối thành cuối ngày theo một múi giờ được quy định rõ, rồi tạo Specification cho khoảng thời gian.
2. Thêm `hasDescription` kiểu `Boolean`. Khi là `true`, chỉ lấy sản phẩm có mô tả khác null và không rỗng; khi là `false`, chỉ lấy sản phẩm không có mô tả. Chú ý `false` là một giá trị được gửi, không được xử lý như trường hợp không có giá trị.
3. Cho phép lọc theo nhiều trạng thái. Dùng `IN` trong Criteria API và xác định rõ danh sách rỗng có nghĩa là bỏ qua bộ lọc hay không trả kết quả.
4. Viết kiểm thử cho khoảng giá đảo ngược, từ khóa chỉ chứa khoảng trắng, ký tự `%`/`_`, trang vượt giới hạn và trường sắp xếp không nằm trong allow-list.
5. Đo kế hoạch truy vấn với dữ liệu lớn hơn; ghi lại index được dùng, thời gian truy vấn và ảnh hưởng của tìm kiếm chứa từ khóa.

Với mỗi phần mở rộng, giữ nguyên nguyên tắc: một điều kiện nghiệp vụ có tên rõ ràng, được biểu diễn thành Specification riêng, chỉ ghép vào truy vấn khi đầu vào có ý nghĩa và được kiểm thử độc lập cũng như trong tổ hợp.

## 13. Tiêu chí hoàn thành

- [ ] API tìm kiếm chạy được với tất cả tham số tùy chọn.
- [ ] Không truyền bộ lọc thì không tự thêm điều kiện lọc ngoài phạm vi truy cập bắt buộc.
- [ ] Từ khóa khớp tên hoặc mô tả; các tiêu chí khác được kết hợp bằng `AND`.
- [ ] `minPrice` và `maxPrice` là hai biên bao gồm; khoảng đảo ngược trả HTTP 400.
- [ ] Phân trang có giới hạn kích thước; sắp xếp chỉ nhận trường trong allow-list.
- [ ] Kiểm thử chứng minh kết quả khi không có bộ lọc, khi kết hợp nhiều điều kiện và khi chỉ có một biên giá.
- [ ] Không ghép trực tiếp dữ liệu người dùng thành SQL hoặc tên thuộc tính sắp xếp tùy ý.

## Kết luận

`Specification` biến bộ lọc tìm kiếm thành tập các điều kiện có thể kết hợp. Mỗi điều kiện mô tả một quy tắc, còn Spring Data JPA và Criteria API chịu trách nhiệm chuyển chúng thành truy vấn. Cách tổ chức này giúp thêm hoặc bỏ tiêu chí mà không phải tạo một phương thức repository cho từng tổ hợp, đồng thời tạo ranh giới rõ ràng để kiểm thử ngữ nghĩa, kiểm soát đầu vào và đánh giá hiệu năng.
