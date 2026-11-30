# Đọc ghi tài liệu sản phẩm bằng MongoDB và Spring Data

Một trang quản trị danh mục cần tạo sản phẩm, tra cứu theo mã SKU, liệt kê sản phẩm đang bán và sửa giá mà không ghi đè thay đổi của người khác. Bài thực hành này triển khai luồng đó bằng Java, Spring Data MongoDB và MongoDB. Sản phẩm là một document; các trường thường xuất hiện cùng nhau được đọc, ghi trong cùng document.

Trong phạm vi DATA_PERSISTENCE_NON_RELATIONAL_ACCESS, đây là bài áp dụng mô hình document. Việc chọn MongoDB xuất phát từ cấu trúc sản phẩm và kiểu truy vấn cần phục vụ. Không cần đưa Redis, Cassandra hoặc Neo4j vào cùng luồng chỉ để sử dụng nhiều hệ lưu trữ: mỗi hệ chỉ nên được thêm khi có nhu cầu riêng về bộ nhớ đệm, ghi phân tán theo khóa phân vùng hoặc truy vấn quan hệ đồ thị.

## 1. Kết quả cần đạt và phạm vi bài thực hành

Sau bài học, bạn có thể:

- Ánh xạ một lớp Java thành document MongoDB, gồm ID, số tiền, thời gian và phiên bản cập nhật.
- Viết luồng tạo, đọc, sửa, xóa bằng repository và dùng MongoTemplate khi cần điều kiện cập nhật cụ thể.
- Thiết kế chỉ mục từ truy vấn đọc thực tế, kiểm soát kích thước kết quả và hiểu chi phí phân trang.
- Ngăn cập nhật mất dữ liệu bằng optimistic locking; phân biệt tính nguyên tử trên một document với giao dịch nhiều document.
- Xử lý SKU trùng, document không tồn tại, xung đột phiên bản và kết quả ghi chưa xác định khi kết nối lỗi.

Bài dùng Spring MVC với Spring Data MongoDB đồng bộ. Các đoạn Java sử dụng record cho DTO nên cần Java 17 trở lên. Khi khởi tạo dự án, chọn một bản Spring Boot được dự án hỗ trợ và để bộ quản lý dependency của Boot chọn các thư viện tương thích. Các ví dụ là những thành phần của cùng ứng dụng; đặt mỗi kiểu public trong một file Java riêng, bổ sung package và import theo dự án.

Phạm vi nghiệp vụ là quản trị danh mục. Trường stock minh họa cập nhật số lượng; một hệ thống đặt hàng thực tế còn cần quy tắc giữ hàng, hoàn hàng, chống thực hiện lặp và sổ giao dịch riêng. Không dùng ví dụ này như một thiết kế hoàn chỉnh cho thanh toán hoặc quản lý tồn kho.

## 2. Bắt đầu từ truy vấn và ranh giới document

Giả sử giao diện yêu cầu bốn thao tác chính:

| Thao tác | Điều kiện chính | Kết quả và yêu cầu |
|---|---|---|
| Tạo sản phẩm | SKU chưa tồn tại | Một document mới, có version |
| Xem chi tiết | ID hoặc SKU | Tối đa một sản phẩm |
| Liệt kê | category và active | Sắp xếp updatedAt giảm dần, mỗi lần tối đa 100 mục |
| Sửa hoặc xóa | ID và phiên bản đã đọc | Báo xung đột nếu document đã thay đổi |

Document mẫu trong mongosh:

```javascript
{
  _id: ObjectId("65d000000000000000000001"),
  sku: "KB-001",
  name: "Bàn phím cơ",
  category: "accessories",
  price: NumberDecimal("1290000.00"),
  currency: "VND",
  stock: NumberLong(20),
  active: true,
  updatedAt: ISODate("2026-01-01T10:00:00Z"),
  version: NumberLong(0)
}
```

Các hàm ObjectId, NumberDecimal và ISODate ở trên là biểu diễn của mongosh, không phải JSON thuần để gửi thẳng cho REST API. Giá trị version minh họa không phải hợp đồng về con số phiên bản đầu tiên của mọi kiểu ánh xạ; ứng dụng phải sử dụng phiên bản thực do thao tác ghi trả về.

Ở đây, tên, giá, loại tiền và trạng thái thuộc cùng một sản phẩm, nên nằm trong một document. Nếu bổ sung vài thuộc tính nhỏ có giới hạn như màu hoặc kích thước, có thể nhúng chúng. Không nhúng lịch sử thay đổi giá hoặc hàng triệu lượt xem vào một mảng tăng vô hạn: document có giới hạn kích thước và mỗi lần sửa còn làm tăng chi phí cập nhật.

Một danh mục dùng chung có vòng đời độc lập có thể được tham chiếu bằng categoryId. MongoDB cho phép linh hoạt cấu trúc, nhưng không tự duy trì khóa ngoại như một cơ sở dữ liệu quan hệ. Ứng dụng vẫn phải quyết định việc xóa danh mục ảnh hưởng đến sản phẩm như thế nào.

## 3. Chuẩn bị kết nối và dependency

Thêm các starter vào dự án Spring Boot đã có cấu hình quản lý phiên bản:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-web</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-data-mongodb</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-validation</artifactId>
    </dependency>
</dependencies>
```

Ứng dụng cần một database tên catalog. Cấu hình URI kết nối theo phiên bản Spring Boot đang dùng và nhận giá trị từ biến môi trường hoặc hệ thống quản lý bí mật của môi trường chạy. Ví dụ giá trị URI cho một replica set phát triển đã được khởi tạo:

```text
mongodb://localhost:27017/catalog?replicaSet=rs0&retryWrites=true&w=majority
```

Tên replica set phải khớp cấu hình thực tế. Chỉ thêm replicaSet=rs0 vào URI không tạo được replica set. Nếu dùng dịch vụ MongoDB được quản lý, dùng URI do dịch vụ cấp, bật TLS theo yêu cầu của nhà cung cấp và cấp quyền tối thiểu cho tài khoản ứng dụng.

Một replica set chỉ có một node hữu ích cho thực hành giao thức và retryable writes, nhưng không cung cấp khả năng chịu lỗi như một cụm nhiều node. w=majority yêu cầu mức xác nhận ghi tương ứng cấu hình cụm; hãy đặt timeout phù hợp và quan sát độ trễ. Timeout không chứng minh rằng ghi chưa xảy ra.

Spring Data sử dụng MongoDB Java Driver bên dưới. Trong ứng dụng Spring, để container quản lý MongoClient, repository và MongoTemplate; không tạo rồi đóng một MongoClient cho mỗi HTTP request. Client sở hữu pool kết nối, vì vậy vòng đời của nó thường gắn với vòng đời ứng dụng.

## 4. Ánh xạ sản phẩm và bảo vệ số tiền

Lớp domain dưới đây dùng @Id để ánh xạ id sang _id, @Version để kiểm soát cập nhật đồng thời và @Field để lưu BigDecimal bằng BSON Decimal128.

```java
import java.math.BigDecimal;
import java.time.Instant;
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.mongodb.core.mapping.Document;
import org.springframework.data.mongodb.core.mapping.Field;
import org.springframework.data.mongodb.core.mapping.FieldType;

@Document("products")
public class Product {
    @Id
    private String id;

    @Version
    private Long version;

    private String sku;
    private String name;
    private String category;

    @Field(targetType = FieldType.DECIMAL128)
    private BigDecimal price;

    private String currency;
    private long stock;
    private boolean active;
    private Instant updatedAt;

    protected Product() {
        // Dùng khi Spring Data đọc document.
    }

    public Product(String sku, String name, String category,
                   BigDecimal price, String currency, long stock,
                   Instant updatedAt) {
        this.sku = sku;
        this.name = name;
        this.category = category;
        this.price = price;
        this.currency = currency;
        this.stock = stock;
        this.active = true;
        this.updatedAt = updatedAt;
    }

    public void revise(String name, String category, BigDecimal price,
                       String currency, long stock, boolean active,
                       Instant updatedAt) {
        this.name = name;
        this.category = category;
        this.price = price;
        this.currency = currency;
        this.stock = stock;
        this.active = active;
        this.updatedAt = updatedAt;
    }

    public String getId() { return id; }
    public Long getVersion() { return version; }
    public String getSku() { return sku; }
    public String getName() { return name; }
    public String getCategory() { return category; }
    public BigDecimal getPrice() { return price; }
    public String getCurrency() { return currency; }
    public long getStock() { return stock; }
    public boolean isActive() { return active; }
    public Instant getUpdatedAt() { return updatedAt; }
}
```

Không dùng double cho giá tiền rồi chuyển sang BigDecimal: sai số nhị phân đã có thể xuất hiện trước bước chuyển đổi. Ví dụ khởi tạo một giá cố định bằng new BigDecimal("1290000.00"). Decimal128 cũng có giới hạn độ chính xác và miền giá trị; DTO cần giới hạn số chữ số theo quy tắc nghiệp vụ.

Bài dùng String cho id trong Java và để MongoDB sinh ID khi insert. Với ánh xạ @Id thông thường, chuỗi biểu diễn ObjectId hợp lệ có thể được chuyển thành BSON ObjectId. Không trộn tùy tiện document có _id dạng chuỗi và dạng ObjectId trong cùng hợp đồng API. Cần thống nhất kiểu ID khi nhập dữ liệu từ công cụ ngoài hoặc tích hợp dịch vụ khác.

@Version dùng Long để đối tượng mới có version=null. Không tự gán version cho đối tượng mới và không cho client sửa trực tiếp trường này trong entity. Sau insert hoặc save, dùng đối tượng trả về để lấy ID và version thực tế.

## 5. DTO đầu vào và repository

DTO tách các trường người dùng được phép gửi khỏi các trường hệ thống quản lý. Trong ví dụ này, SKU không được đổi qua thao tác sửa sản phẩm; nếu nghiệp vụ cho phép đổi SKU, cần một luồng riêng và vẫn chịu ràng buộc unique.

```java
import java.math.BigDecimal;
import jakarta.validation.constraints.DecimalMin;
import jakarta.validation.constraints.Digits;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Pattern;
import jakarta.validation.constraints.Size;

public record CreateProductRequest(
    @NotBlank @Size(max = 64)
    @Pattern(regexp = "[A-Za-z0-9-]+") String sku,
    @NotBlank @Size(max = 200) String name,
    @NotBlank @Size(max = 80) String category,
    @NotNull @DecimalMin("0.00") @Digits(integer = 12, fraction = 2)
    BigDecimal price,
    @NotBlank @Pattern(regexp = "[A-Z]{3}") String currency,
    @Min(0) long stock
) {}
```

```java
public record UpdateProductRequest(
    @NotNull @Min(0) Long expectedVersion,
    @NotBlank @Size(max = 200) String name,
    @NotBlank @Size(max = 80) String category,
    @NotNull @DecimalMin("0.00") @Digits(integer = 12, fraction = 2)
    BigDecimal price,
    @NotBlank @Pattern(regexp = "[A-Z]{3}") String currency,
    @Min(0) long stock,
    boolean active
) {}
```

DTO thứ hai dùng cùng các import validation và BigDecimal như DTO đầu tiên. Ràng buộc ba chữ in hoa của currency mới kiểm tra hình thức; hệ thống thực tế phải kiểm tra danh sách loại tiền được hỗ trợ và số chữ số thập phân của từng loại tiền. Hai chữ số trong ví dụ là quy ước của bài thực hành, không áp dụng mặc định cho mọi loại tiền.

Repository diễn đạt các truy vấn phổ biến:

```java
import java.util.Optional;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Slice;
import org.springframework.data.mongodb.repository.MongoRepository;

public interface ProductRepository extends MongoRepository<Product, String> {
    Optional<Product> findBySku(String sku);

    Slice<Product> findByCategoryAndActive(
        String category, boolean active, Pageable pageable);
}
```

Slice cho biết còn trang tiếp theo mà không yêu cầu tổng số bản ghi như Page. Nếu giao diện cần tổng số, chấp nhận thêm chi phí đếm và đánh giá truy vấn đếm riêng. Không trả repository.findAll() cho danh mục lớn.

## 6. Tạo chỉ mục theo hợp đồng truy vấn

Hai chỉ mục bổ sung đủ cho các truy vấn chính trong bài:

```javascript
use catalog

db.products.createIndex(
  { sku: 1 },
  { unique: true, name: "ux_products_sku" }
)

db.products.createIndex(
  { category: 1, active: 1, updatedAt: -1, _id: -1 },
  { name: "ix_products_category_active_recent" }
)
```

Đây là lệnh triển khai chủ động, chạy trên database thực hành trước khi nhận dữ liệu. Không dựa vào giả định rằng annotation trong Java luôn tự tạo chỉ mục. Trong môi trường vận hành, đưa việc tạo hoặc đổi chỉ mục vào quy trình migration có quan sát và phân quyền phù hợp; xử lý dữ liệu trùng trước khi tạo unique index.

Ứng dụng chuẩn hóa SKU thành chữ hoa trước khi ghi và trước khi tìm. Unique index trên sku sẽ bảo vệ giá trị đã lưu, kể cả khi hai request tạo cùng lúc. Một lần gọi existsBySku() trước insert chỉ hỗ trợ thông báo sớm, không thay thế được ràng buộc unique vì tồn tại khoảng trống cạnh tranh giữa hai lệnh.

Chỉ mục ghép đặt các trường lọc bằng trước, rồi đến thứ tự sắp xếp. _id làm khóa phân định khi hai sản phẩm có cùng updatedAt. Truy vấn chỉ theo active hoặc sắp xếp toàn bộ danh mục có thể cần chiến lược chỉ mục khác; không kết luận rằng chỉ mục này tối ưu cho mọi truy vấn chứa một trong các trường của nó.

Mỗi chỉ mục cần dung lượng và làm tăng công việc khi ghi. Chỉ tạo chỉ mục phục vụ nhu cầu đã xác định. Việc thay đổi thứ tự trường trong chỉ mục là một quyết định truy vấn, không phải thay đổi trình bày.

## 7. Tầng dịch vụ: tạo, đọc và sửa có phiên bản

Các ngoại lệ nghiệp vụ tối giản:

```java
public class ProductNotFound extends RuntimeException {}
```

```java
public class ProductVersionConflict extends RuntimeException {}
```

Tầng dịch vụ chuẩn hóa khóa, giới hạn phân trang và giữ việc ghi tập trung tại một nơi:

```java
import java.time.Instant;
import java.util.Locale;
import java.util.Objects;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Slice;
import org.springframework.data.domain.Sort;
import org.springframework.stereotype.Service;

@Service
public class ProductService {
    private final ProductRepository repository;

    public ProductService(ProductRepository repository) {
        this.repository = repository;
    }

    public Product create(CreateProductRequest request) {
        Product product = new Product(
            normalizeSku(request.sku()),
            request.name().strip(),
            normalizeCategory(request.category()),
            request.price(),
            request.currency(),
            request.stock(),
            Instant.now()
        );
        return repository.insert(product);
    }

    public Product get(String id) {
        return repository.findById(id).orElseThrow(ProductNotFound::new);
    }

    public Product getBySku(String sku) {
        return repository.findBySku(normalizeSku(sku))
            .orElseThrow(ProductNotFound::new);
    }

    public Slice<Product> list(String category, int page, int size) {
        if (page < 0 || page > 1000 || size < 1 || size > 100) {
            throw new IllegalArgumentException("INVALID_PAGE");
        }
        if (category == null || category.isBlank()) {
            throw new IllegalArgumentException("INVALID_CATEGORY");
        }
        Sort sort = Sort.by(Sort.Direction.DESC, "updatedAt")
            .and(Sort.by(Sort.Direction.DESC, "id"));
        return repository.findByCategoryAndActive(
            normalizeCategory(category), true,
            PageRequest.of(page, size, sort)
        );
    }

    public Product update(String id, UpdateProductRequest request) {
        Product product = get(id);
        if (!Objects.equals(product.getVersion(), request.expectedVersion())) {
            throw new ProductVersionConflict();
        }
        product.revise(
            request.name().strip(),
            normalizeCategory(request.category()),
            request.price(), request.currency(), request.stock(),
            request.active(), Instant.now()
        );
        return repository.save(product);
    }

    public void delete(String id, long expectedVersion) {
        Product product = get(id);
        if (!Objects.equals(product.getVersion(), expectedVersion)) {
            throw new ProductVersionConflict();
        }
        repository.delete(product);
    }

    private static String normalizeSku(String value) {
        return value.strip().toUpperCase(Locale.ROOT);
    }

    private static String normalizeCategory(String value) {
        return value.strip().toLowerCase(Locale.ROOT);
    }
}
```

create dùng insert để diễn đạt rõ yêu cầu tạo mới. save có thể chèn đối tượng được nhận diện là mới hoặc cập nhật đối tượng đã có; không dựng một Product từ JSON của client rồi gọi save một cách tùy ý. Khi sửa, dịch vụ đọc entity hiện tại, thay các trường được phép và giữ nguyên ID, SKU, version đã đọc.

Validation trên DTO được kích hoạt ở ranh giới HTTP bằng @Valid trong phần tiếp theo. Nếu gọi dịch vụ từ job, message consumer hoặc kiểm thử trực tiếp, cần thực thi validation tương đương tại ranh giới đó; annotation trên record không tự kiểm tra mọi lời gọi phương thức Java.

### Tại sao vẫn cần @Version sau khi đã so expectedVersion?

Xét hai người cùng đọc sản phẩm phiên bản v:

1. Người A và B đều gửi expectedVersion=v.
2. Cả hai có thể vượt qua phép so sánh trong bộ nhớ trước khi ai ghi.
3. Lần save thành công đầu tiên ghi với điều kiện phiên bản hiện tại bằng v và tăng version.
4. Lần save còn lại không còn khớp điều kiện; Spring Data báo OptimisticLockingFailureException.

Phép so sánh ở dịch vụ phát hiện request đã cũ ngay khi đọc. @Version bảo vệ khoảng thời gian từ lúc đọc đến lúc ghi. Đây là cập nhật có điều kiện trên một document, không phải khóa giữ suốt quá trình người dùng mở màn hình.

Optimistic locking cần thao tác ghi được xác nhận để thư viện phát hiện ghi không khớp. Không dùng write concern không xác nhận cho luồng này. Sau xung đột, client đọc lại dữ liệu, cho người dùng quyết định cách hợp nhất và gửi phiên bản mới; không tự tải bản mới rồi âm thầm ghi lại toàn bộ giá trị cũ.

delete(product) dùng entity có version để giữ điều kiện phiên bản. Không thay bằng deleteById(id) khi hợp đồng API yêu cầu kiểm tra cập nhật đồng thời: thao tác xóa trực tiếp theo ID không mang phiên bản người dùng đã đọc.

## 8. Đưa dịch vụ ra REST API

DTO phản hồi giúp API không phụ thuộc trực tiếp cấu trúc entity:

```java
import java.math.BigDecimal;
import java.time.Instant;

public record ProductView(
    String id, String sku, String name, String category,
    BigDecimal price, String currency, long stock, boolean active,
    Long version, Instant updatedAt
) {
    public static ProductView from(Product product) {
        return new ProductView(
            product.getId(), product.getSku(), product.getName(),
            product.getCategory(), product.getPrice(), product.getCurrency(),
            product.getStock(), product.isActive(), product.getVersion(),
            product.getUpdatedAt()
        );
    }
}
```

```java
import java.util.List;

public record ProductSlice(
    List<ProductView> items, int page, int size, boolean hasNext
) {}
```

```java
import java.net.URI;
import jakarta.validation.Valid;
import org.springframework.data.domain.Slice;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/products")
public class ProductController {
    private final ProductService service;

    public ProductController(ProductService service) {
        this.service = service;
    }

    @PostMapping
    public ResponseEntity<ProductView> create(
            @Valid @RequestBody CreateProductRequest request) {
        Product product = service.create(request);
        return ResponseEntity.created(URI.create("/products/" + product.getId()))
            .body(ProductView.from(product));
    }

    @GetMapping("/{id}")
    public ProductView get(@PathVariable String id) {
        return ProductView.from(service.get(id));
    }

    @GetMapping
    public ProductSlice list(
            @RequestParam String category,
            @RequestParam(defaultValue = "0") int page,
            @RequestParam(defaultValue = "20") int size) {
        Slice<Product> result = service.list(category, page, size);
        return new ProductSlice(
            result.getContent().stream().map(ProductView::from).toList(),
            result.getNumber(), result.getSize(), result.hasNext()
        );
    }

    @PutMapping("/{id}")
    public ProductView update(
            @PathVariable String id,
            @Valid @RequestBody UpdateProductRequest request) {
        return ProductView.from(service.update(id, request));
    }

    @DeleteMapping("/{id}")
    public ResponseEntity<Void> delete(
            @PathVariable String id, @RequestParam long version) {
        if (version < 0) {
            throw new IllegalArgumentException("INVALID_VERSION");
        }
        service.delete(id, version);
        return ResponseEntity.noContent().build();
    }
}
```

PUT ở đây yêu cầu đầy đủ các trường có thể sửa trong UpdateProductRequest. Nếu cần sửa một phần, thiết kế PATCH với cách phân biệt rõ “không gửi trường” và “gửi null”; không mặc định dùng giá trị primitive như 0 hoặc false để suy ra người dùng đã bỏ qua trường đó.

Ứng dụng thực tế cần kiểm soát quyền ở các endpoint tạo, sửa và xóa. Việc có ID sản phẩm hoặc version không chứng minh người gọi được phép thay đổi nó.

## 9. Ánh xạ lỗi thành kết quả có thể xử lý

Định nghĩa mã lỗi ổn định để client không phải phân tích chuỗi lỗi của MongoDB:

```java
import org.springframework.dao.DuplicateKeyException;
import org.springframework.dao.OptimisticLockingFailureException;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
public class ProductErrorHandler {
    public record ApiError(String code) {}

    @ExceptionHandler(ProductNotFound.class)
    public ResponseEntity<ApiError> missing(ProductNotFound exception) {
        return ResponseEntity.status(404).body(new ApiError("PRODUCT_NOT_FOUND"));
    }

    @ExceptionHandler({ ProductVersionConflict.class,
                        OptimisticLockingFailureException.class })
    public ResponseEntity<ApiError> conflict(Exception exception) {
        return ResponseEntity.status(409).body(new ApiError("PRODUCT_CHANGED"));
    }

    @ExceptionHandler(DuplicateKeyException.class)
    public ResponseEntity<ApiError> duplicate(DuplicateKeyException exception) {
        return ResponseEntity.status(409).body(new ApiError("PRODUCT_KEY_EXISTS"));
    }

    @ExceptionHandler(IllegalArgumentException.class)
    public ResponseEntity<ApiError> invalid(IllegalArgumentException exception) {
        return ResponseEntity.badRequest().body(new ApiError("INVALID_REQUEST"));
    }
}
```

Validation @Valid và lỗi chuyển đổi tham số HTTP cũng cần phản hồi 400 thống nhất trong cấu hình xử lý lỗi của ứng dụng. Đoạn advice trên tập trung vào lỗi nghiệp vụ và lỗi dữ liệu đặc trưng của bài, không thay thế toàn bộ cơ chế xử lý lỗi HTTP.

Trong ví dụ, PRODUCT_KEY_EXISTS thường do SKU trùng. Dùng tên chung vì DuplicateKeyException còn có thể đến từ một unique index khác khi mô hình thay đổi. Nếu cần mã SKU_EXISTS, chỉ ánh xạ như vậy sau khi xác định đúng ràng buộc bị vi phạm; không trả thông điệp gốc chứa chi tiết nội bộ cho client.

| Tình huống | Cách ứng xử |
|---|---|
| SKU trùng | Trả 409; giữ nguyên dữ liệu đã có |
| ID không tồn tại | Trả 404 |
| Version cũ hoặc cạnh tranh khi save/delete | Trả 409; yêu cầu đọc lại trước khi hợp nhất |
| Đầu vào không hợp lệ | Trả 400 với mã lỗi rõ ràng |
| Không chọn được server, mất kết nối hoặc hết thời gian chờ | Ánh xạ thành lỗi dịch vụ phù hợp tại lớp hạ tầng; ghi nhận loại thao tác và khả năng kết quả chưa xác định |

Không bắt mọi Exception rồi trả danh sách rỗng hoặc 404. Danh mục thực sự rỗng khác với việc database không truy cập được. Khi ghi timeout, lệnh có thể đã được áp dụng trước khi phản hồi bị mất; không báo chắc rằng sản phẩm chưa được tạo hoặc số lượng chưa thay đổi.

retryWrites của driver hỗ trợ một số thao tác và điều kiện triển khai nhất định. Nó không biến việc client gửi lại một HTTP request thành cùng một nghiệp vụ. Với create trong bài, unique SKU ngăn document trùng theo SKU, nhưng request gửi lại vẫn có thể nhận 409; muốn nhận lại cùng kết quả thành công cần thiết kế khóa idempotency và lưu kết quả theo hợp đồng riêng.

## 10. Khi cần cập nhật có điều kiện bằng MongoTemplate

Tải entity rồi save phù hợp với màn hình quản trị. Một thao tác nghiệp vụ như “giảm tồn kho đúng quantity nếu còn đủ” nên gộp điều kiện và thay đổi vào cùng một lệnh nguyên tử.

Ví dụ sau là một phương thức trong dịch vụ chuyên trách, có MongoTemplate được inject vào biến mongoTemplate. quantity phải dương, expectedVersion là phiên bản client đã đọc:

```java
import java.time.Instant;
import org.springframework.data.mongodb.core.FindAndModifyOptions;
import org.springframework.data.mongodb.core.query.Criteria;
import org.springframework.data.mongodb.core.query.Query;
import org.springframework.data.mongodb.core.query.Update;

public Product decreaseStock(String id, long quantity, long expectedVersion) {
    if (quantity <= 0 || expectedVersion < 0) {
        throw new IllegalArgumentException("INVALID_STOCK_COMMAND");
    }

    Query query = Query.query(
        Criteria.where("id").is(id)
            .and("version").is(expectedVersion)
            .and("stock").gte(quantity)
    );
    Update update = new Update()
        .inc("stock", -quantity)
        .inc("version", 1L)
        .set("updatedAt", Instant.now());

    Product changed = mongoTemplate.findAndModify(
        query, update,
        FindAndModifyOptions.options().returnNew(true),
        Product.class
    );
    if (changed == null) {
        throw new ProductVersionConflict();
    }
    return changed;
}
```

MongoTemplate sử dụng ánh xạ của Product để đổi id thành _id và chuyển giá trị ID phù hợp. Điều kiện version được viết trực tiếp trong Query; không giả định @Version sẽ tự thêm điều kiện khóa lạc quan cho mọi lệnh cập nhật viết tay. Phương thức cũng tăng version rõ ràng để những entity đã tải trước đó không còn ghi đè được số lượng mới.

Kết quả null chỉ nói rằng không document nào thỏa toàn bộ điều kiện. Nguyên nhân có thể là ID không tồn tại, thiếu hàng hoặc version đã đổi. Ví dụ gộp chúng thành xung đột; nếu cần mã lỗi riêng, có thể đọc thêm trạng thái hiện tại để giải thích, nhưng lần đọc thêm có thể nhìn thấy trạng thái khác do cạnh tranh. Quyết định nghiệp vụ vẫn phải dựa vào lệnh cập nhật có điều kiện đã thực hiện.

Lệnh giảm tồn kho không an toàn để ứng dụng tự gửi lại vô hạn khi không biết kết quả lần trước. Một retry do ứng dụng tạo ra phải có cơ chế chống thực hiện lặp, ví dụ ID lệnh được ghi nhận trong một thiết kế giao dịch phù hợp. Không thêm mảng ID lệnh tăng vô hạn vào document sản phẩm để giải quyết nhanh vấn đề này.

## 11. Tính nguyên tử, nhất quán và mở rộng

### Một document chưa cần giao dịch nhiều document

Một lần cập nhật document sản phẩm là nguyên tử ở phạm vi document đó. Các trường price, currency, active được sửa trong cùng một lần save sẽ không bị quan sát như các bước ghi riêng lẻ của chính thao tác này. Tuy nhiên, chuỗi findById rồi save là hai thao tác; @Version mới là điều kiện phát hiện thay đổi xen giữa trong ví dụ.

Nếu một nghiệp vụ phải vừa thay đổi sản phẩm vừa tạo một bản ghi khác và cả hai phải thành công cùng nhau, cân nhắc giao dịch MongoDB trên triển khai hỗ trợ, cấu hình MongoTransactionManager và phạm vi transaction rõ ràng. Chỉ thêm @Transactional vào một phương thức mà chưa cấu hình hạ tầng giao dịch không tạo ra giao dịch MongoDB đúng nghĩa.

Giao dịch MongoDB cũng không bao trùm một cuộc gọi HTTP đến dịch vụ ngoài hoặc một hệ lưu trữ khác. Khi phải phát sự kiện sau thay đổi dữ liệu, cần thiết kế như outbox cùng cơ chế phát và tiêu thụ có thể lặp, thay vì giả định việc ghi MongoDB và gửi message luôn thành công đồng thời.

### Đọc ngay sau ghi

Luồng quản trị nên trả ngay ProductView của thao tác ghi đã thành công, gồm version mới. Nếu một lần đọc sau đó được chuyển sang secondary, có thể đọc bản sao chưa theo kịp. Read preference, read concern, write concern và session phải phù hợp yêu cầu đọc sau ghi; chỉ tăng write concern không thay thế mọi bảo đảm nhân quả giữa các client và các node.

Trong thực hành ban đầu, giữ cấu hình đọc primary để giảm số biến cần quan sát. Khi tối ưu việc đọc từ bản sao, xác định trước mức dữ liệu cũ chấp nhận được và cách kiểm thử failover. Không dùng các kết quả đọc cũ để thay thế điều kiện nguyên tử khi quyết định cập nhật tồn kho.

### Phân trang và dữ liệu thay đổi

Chỉ mục giúp tìm và sắp xếp, nhưng phân trang bằng offset vẫn phải đi qua các mục bị bỏ qua. Giới hạn page trong ví dụ chỉ là hàng rào thực hành, không bảo đảm mọi trang đều nhanh. Khi duyệt sâu, dùng cursor chứa cặp updatedAt và ID cuối cùng, rồi lấy các mục đứng sau cặp đó theo cùng thứ tự.

Vì updatedAt có thể thay đổi giữa hai lần gọi, cursor này không tạo snapshot của toàn bộ danh mục: sản phẩm được sửa có thể đổi vị trí và làm xuất hiện trùng hoặc thiếu trong một lượt duyệt. Nếu cần xuất báo cáo nhất quán, phải thiết kế yêu cầu snapshot hoặc mốc dữ liệu riêng. Với giao diện danh mục thông thường, nêu rõ tính chất dữ liệu đang thay đổi và tránh giả định tổng số cố định.

### Khi dữ liệu lớn hơn một node

Đo độ trễ, số kết nối, tỷ lệ lỗi, kích thước document và chi phí chỉ mục trước khi cân nhắc sharding. Chọn shard key dựa trên phân bố dữ liệu và truy vấn; một khóa có độ lệch lớn có thể tập trung tải vào một vùng dữ liệu.

Unique index trên sku trong bài được thiết kế cho collection chưa sharding. Khi chuyển sang sharding, cần xem lại các hạn chế về unique index và shard key cũng như chiến lược duy nhất toàn cục cho SKU; không giả định chỉ mục hiện tại sẽ giữ nguyên mọi tính chất trên một cấu hình phân mảnh bất kỳ.

## 12. Tự thực hành theo một luồng có thể quan sát

Thực hiện các bước dưới đây trong database thực hành biệt lập, sau khi ứng dụng đã kết nối và hai chỉ mục đã tạo thành công.

### Bước 1: Tạo sản phẩm

Gửi POST /products với Content-Type: application/json:

```json
{
  "sku": "kb-001",
  "name": "Bàn phím cơ",
  "category": "Accessories",
  "price": 1290000.00,
  "currency": "VND",
  "stock": 20
}
```

Kỳ vọng HTTP 201, header Location và body có id, sku="KB-001", category="accessories", active=true, version và updatedAt. Ghi lại ID và version trả về. Trong mongosh, kiểm tra price là decimal và SKU đã được chuẩn hóa:

```javascript
db.products.findOne({ sku: "KB-001" })
db.products.countDocuments({ sku: "KB-001", price: { $type: "decimal" } })
```

Truy vấn đếm ở đây chỉ kiểm tra một sản phẩm thực hành; kết quả mong đợi là 1. Không suy ra từ biểu diễn JSON của HTTP rằng BSON đã lưu đúng kiểu số.

### Bước 2: Chứng minh ràng buộc unique

Gửi lại request tạo cùng SKU, rồi thử cả giá trị "KB-001". Kỳ vọng 409 và vẫn chỉ có một document mang SKU này. Khi nhiều request tới đồng thời, unique index là cơ chế quyết định cuối cùng.

### Bước 3: Đọc và sửa

Gửi GET /products/{id} và GET /products?category=accessories&page=0&size=20. Với ID vừa tạo, gửi PUT /products/{id}:

```json
{
  "expectedVersion": 0,
  "name": "Bàn phím cơ bản mới",
  "category": "accessories",
  "price": 1190000.00,
  "currency": "VND",
  "stock": 18,
  "active": true
}
```

Thay số 0 bằng version thực vừa nhận. Kỳ vọng 200 và version mới khác version cũ. Dùng lại nguyên body có expectedVersion cũ; kỳ vọng 409 và sản phẩm giữ giá trị của lần sửa đã thành công.

Để quan sát khoảng trống cạnh tranh, cho hai request PUT dùng cùng một version và thay name thành hai giá trị khác nhau. Chỉ một request được cập nhật document từ phiên bản đó. Tùy thời điểm, request còn lại bị phát hiện ở phép so sánh trong dịch vụ hoặc ở optimistic locking khi save; cả hai đều có phản hồi 409.

### Bước 4: Quan sát kế hoạch đọc

Trong mongosh:

```javascript
db.products.find({ category: "accessories", active: true })
  .sort({ updatedAt: -1, _id: -1 })
  .limit(20)
  .explain("executionStats")
```

Đọc winningPlan, totalKeysExamined, totalDocsExamined và nReturned. Với dữ liệu đại diện, kiểm tra planner có dùng chỉ mục phù hợp và có phải sắp xếp trong bộ nhớ hay không. Một collection cực nhỏ có thể khiến planner chọn cách đọc khác; không ép kết luận hiệu năng từ một document. Cũng không yêu cầu totalDocsExamined bằng 0 vì truy vấn đang trả document đầy đủ và cần nạp các trường không có trong chỉ mục.

### Bước 5: Xóa với phiên bản

Gửi DELETE /products/{id}?version={version-cu}; kỳ vọng 409 nếu sản phẩm đã đổi. Đọc lại, dùng version hiện tại để xóa; kỳ vọng 204. GET lại ID đó trả 404. Nếu có thay đổi xảy ra ngay trước lệnh xóa, optimistic locking tiếp tục bảo vệ điều kiện phiên bản.

### Bước 6: Thực hành sự cố

Trong môi trường thực hành, ngắt khả năng kết nối database rồi thực hiện một lần đọc và một lần ghi với timeout đã đặt. Quan sát loại lỗi và thời gian phản hồi. Kết quả đọc lỗi phải khác danh sách rỗng. Với ghi timeout, khôi phục kết nối và tra lại bằng SKU hoặc ID trước khi quyết định thực hiện lại.

Bài tập không yêu cầu cố ý gây sự cố trên môi trường dùng chung. Dùng database thực hành biệt lập để có thể quan sát kết quả mà không ảnh hưởng đến dữ liệu của người khác.

## 13. Những quyết định cần giải thích được

Hoàn tất bài không chỉ là nhận HTTP 200. Bạn cần giải thích được các lựa chọn sau:

| Câu hỏi | Cơ sở trả lời |
|---|---|
| Vì sao sản phẩm là một document? | Các trường được đọc, ghi cùng nhau và dữ liệu nhúng có giới hạn |
| Vì sao SKU cần chuẩn hóa lẫn unique index? | Chuẩn hóa quy tắc định danh; chỉ mục chặn cạnh tranh khi ghi |
| Vì sao dùng BigDecimal và Decimal128? | Kiểm soát biểu diễn số tiền từ Java đến BSON |
| Vì sao trả version về client? | Đối chiếu bản đã đọc và phát hiện cập nhật bị mất |
| Vì sao so version ở Java chưa đủ? | Document có thể đổi sau lần đọc và trước lần ghi |
| Vì sao cần MongoTemplate trong thao tác tồn kho? | Gộp điều kiện nghiệp vụ và thay đổi vào cùng một lệnh |
| Vì sao timeout không thể tự hiểu là thất bại hoàn toàn? | Phản hồi có thể mất sau khi server đã áp dụng ghi |
| Khi nào cần transaction? | Có bất biến phải được giữ trên nhiều document, sau khi đã xem xét ranh giới dữ liệu |
| Vì sao chỉ mục không giải quyết mọi vấn đề phân trang? | Offset sâu và dữ liệu đổi vị trí vẫn có chi phí và giới hạn riêng |

Kết quả mong đợi là một luồng sản phẩm có hợp đồng đọc, ghi rõ ràng: khóa có quy tắc chuẩn hóa, dữ liệu có kiểu lưu trữ phù hợp, truy vấn có chỉ mục tương ứng và mọi thay đổi nhạy cảm với cạnh tranh đều mang điều kiện phiên bản. Những lựa chọn này là nền tảng để phát triển tiếp danh mục sản phẩm mà vẫn nhận diện được giới hạn về nhất quán, lỗi và mở rộng.
