# Cấu hình thuộc tính được xét hoặc bỏ qua trong Query by Example

## Mục tiêu

Khi xây dựng truy vấn bằng **Query by Example (QBE)** trong Spring Data JPA, `probe` thường là một instance của JPA Entity nên có thể chứa nhiều thuộc tính hơn những gì người dùng thực sự muốn lọc: khóa chính `id`, cột `@Version`, timestamp audit (`createdAt`, `updatedAt`), giá trị khởi tạo mặc định trong field/constructor, hoặc các trường kỹ thuật nội bộ. Nếu không kiểm soát rõ thuộc tính nào được đưa vào điều kiện `WHERE` và thuộc tính nào phải bỏ qua, truy vấn có thể lọc nhầm, trả thiếu dữ liệu hoặc vô tình tạo ra điều kiện `IS NULL`.

Bài học này giải thích cách `ExampleMatcher` quyết định thuộc tính được xét hay bị bỏ qua trong QBE. Sau khi học xong, bạn có thể:

- Hiểu quy tắc mặc định về việc xét thuộc tính khác `null` và bỏ qua thuộc tính `null` của `ExampleMatcher`.
- Sử dụng `withIgnorePaths(...)` để loại bỏ các thuộc tính kỹ thuật hoặc thuộc tính không tham gia bộ lọc ngay cả khi chúng có giá trị.
- Phân biệt rõ cách dùng `withIgnoreNullValues()` và `withIncludeNullValues()`, cũng như cách kết hợp an toàn với `withIgnorePaths(...)`.
- Cấu hình đường dẫn thuộc tính lồng nhau (`address.city`, `department.code`) và hiểu mức độ ưu tiên khi phối hợp với `withMatcher(...)`.
- Tạo danh sách thuộc tính bỏ qua động từ request DTO một cách an toàn và kiểm thử bằng `@DataJpaTest`.

Ví dụ dùng Java 17+, Spring Boot 3.x (`spring-boot-starter-data-jpa`), Jakarta Persistence 3.1 và Spring Data JPA 3.x.

## 1. Cách ExampleMatcher quyết định thuộc tính nào tham gia truy vấn

Khi gọi `Example.of(probe, matcher)`, Spring Data JPA duyệt các persistent property của entity `probe` và đối chiếu với cấu hình trong `ExampleMatcher` để sinh predicate Criteria API.

Một thuộc tính của `probe` sẽ **được xét** làm điều kiện truy vấn khi thỏa đồng thời hai điều kiện:

1. Đường dẫn thuộc tính (property path) **không nằm trong danh sách `ignoredPaths`** của `ExampleMatcher`.
2. Giá trị của thuộc tính phù hợp với chế độ xử lý `null` (`NullHandler`):
   - Với `withIgnoreNullValues()` (mặc định): thuộc tính có giá trị **khác `null`** được đưa vào `WHERE`; thuộc tính `null` bị bỏ qua.
   - Với `withIncludeNullValues()`: cả thuộc tính có giá trị lẫn thuộc tính **`null`** đều được đưa vào `WHERE` (thuộc tính `null` tạo điều kiện `IS NULL`).

Luồng quyết định cho từng thuộc tính trong `probe`:

```mermaid
flowchart TD
    A[Kiểm tra property path trên probe] --> B{Nằm trong ignoredPaths?}
    B -- Có --> C[Bỏ qua hoàn toàn]
    B -- Không --> D{Giá trị property == null?}
    D -- Khác null --> E[Tạo predicate theo PropertySpecifier / matcher chung]
    D -- Bằng null --> F{NullHandler == INCLUDE?}
    F -- Có --> G[Tạo predicate IS NULL]
    F -- Không / IGNORE --> C
```

Điểm quan trọng cần nhớ: `withIgnorePaths(...)` luôn có độ ưu tiên cao nhất ở bước loại trừ. Nếu một đường dẫn đã nằm trong `ignoredPaths`, thuộc tính đó bị loại hoàn toàn bất kể nó mang giá trị `null`, giá trị thực, hay có cấu hình `withMatcher(...)` riêng.

## 2. Entity và Repository minh họa

Giả sử ứng dụng quản lý sản phẩm `Product` có thông tin nhúng `SupplierInfo`, trường kỹ thuật `id`, `version`, `createdAt` và trường dữ liệu nghiệp vụ:

```java
package com.example.catalog;

import jakarta.persistence.Column;
import jakarta.persistence.Embeddable;
import jakarta.persistence.Embedded;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Version;
import java.time.Instant;

@Embeddable
public class SupplierInfo {

    @Column(name = "supplier_code", length = 40)
    private String code;

    @Column(name = "supplier_country", length = 60)
    private String country;

    protected SupplierInfo() {
    }

    public SupplierInfo(String code, String country) {
        this.code = code;
        this.country = country;
    }

    public String getCode() {
        return code;
    }

    public void setCode(String code) {
        this.code = code;
    }

    public String getCountry() {
        return country;
    }

    public void setCountry(String country) {
        this.country = country;
    }
}
```

Entity `Product`:

```java
package com.example.catalog;

import jakarta.persistence.Column;
import jakarta.persistence.Embedded;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Version;
import java.time.Instant;

@Entity
@Table(name = "products")
public class Product {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Version
    private Long version;

    @Column(nullable = false, length = 60)
    private String sku;

    @Column(nullable = false, length = 150)
    private String name;

    @Column(length = 60)
    private String category;

    private Boolean active = Boolean.TRUE;

    @Column(name = "created_at", nullable = false, updatable = false)
    private Instant createdAt = Instant.now();

    @Embedded
    private SupplierInfo supplier;

    protected Product() {
    }

    public Product(
            String sku,
            String name,
            String category,
            Boolean active,
            SupplierInfo supplier) {
        this.sku = sku;
        this.name = name;
        this.category = category;
        this.active = active;
        this.supplier = supplier;
    }

    public Long getId() { return id; }
    public void setId(Long id) { this.id = id; }
    public Long getVersion() { return version; }
    public void setVersion(Long version) { this.version = version; }
    public String getSku() { return sku; }
    public void setSku(String sku) { this.sku = sku; }
    public String getName() { return name; }
    public void setName(String name) { this.name = name; }
    public String getCategory() { return category; }
    public void setCategory(String category) { this.category = category; }
    public Boolean getActive() { return active; }
    public void setActive(Boolean active) { this.active = active; }
    public Instant getCreatedAt() { return createdAt; }
    public void setCreatedAt(Instant createdAt) { this.createdAt = createdAt; }
    public SupplierInfo getSupplier() { return supplier; }
    public void setSupplier(SupplierInfo supplier) { this.supplier = supplier; }
}
```

Repository:

```java
package com.example.catalog;

import org.springframework.data.jpa.repository.JpaRepository;

public interface ProductRepository extends JpaRepository<Product, Long> {
}
```

Hãy chú ý hai bẫy sẵn có trong entity `Product` ở trên khi làm probe:

- `active` được khởi tạo mặc định là `Boolean.TRUE`.
- `createdAt` được khởi tạo mặc định là `Instant.now()`.

Chỉ cần gọi `new Product()`, hai trường này đã **khác `null`**! Nếu không xử lý hoặc không bỏ qua bằng `withIgnorePaths(...)`, QBE sẽ tự động thêm `AND active = true AND created_at = <thời điểm tạo probe>` khiến truy vấn hầu như không bao giờ khớp bản ghi nào trong database!

## 3. Bỏ qua thuộc tính bằng `withIgnorePaths(...)`

`ExampleMatcher.withIgnorePaths(String... ignoredPaths)` nhận danh sách tên thuộc tính Java (property path) cần loại trừ khỏi câu truy vấn:

```java
Product probe = new Product();
probe.setCategory("KEYBOARD");

ExampleMatcher matcher = ExampleMatcher.matchingAll()
        .withIgnorePaths("id", "version", "createdAt", "active");

Example<Product> example = Example.of(probe, matcher);
List<Product> keyboards = productRepository.findAll(example);
```

Với cấu hình trên:

- `category = "KEYBOARD"` trở thành điều kiện `category = 'KEYBOARD'`.
- `active` (đang là `TRUE`) và `createdAt` (đang mang `Instant.now()`) bị bỏ qua hoàn toàn nhờ `withIgnorePaths`.
- `sku`, `name`, `supplier` đang là `null` nên bị bỏ qua bởi hành vi mặc định (`IGNORE` null).

### Quy tắc đặt tên path trong `withIgnorePaths`

1. **Dùng tên thuộc tính Java, không dùng tên cột SQL:** Entity có `@Column(name = "created_at") private Instant createdAt;` thì phải truyền `"createdAt"`, không truyền `"created_at"`.
2. **Hỗ trợ dot path cho thuộc tính lồng nhau:** Có thể bỏ qua riêng thuộc tính con bên trong `@Embedded` hoặc quan hệ to-one, ví dụ `"supplier.country"`, trong khi vẫn giữ `"supplier.code"` làm điều kiện lọc.
3. **Kiểm tra kỹ chính tả:** Nếu viết sai tên path trong `withIgnorePaths`, Spring Data không nhất thiết báo lỗi vì path đó đơn giản không khớp khi duyệt thuộc tính probe — khiến thuộc tính thật vẫn âm thầm tham gia điều kiện lọc!

## 4. Phối hợp `withIgnoreNullValues()` và `withIncludeNullValues()`

Mặc định `ExampleMatcher` hoạt động ở chế độ `NullHandler.IGNORE` (`withIgnoreNullValues()`). Khi cần tìm các bản ghi có cột mang giá trị `NULL` trong database (ví dụ tìm sản phẩm chưa phân loại `category IS NULL`), bạn chuyển sang `withIncludeNullValues()`:

```java
Product probe = new Product();
probe.setCategory(null);
probe.setActive(true);

ExampleMatcher matcher = ExampleMatcher.matchingAll()
        .withIncludeNullValues()
        .withIgnorePaths("id", "version", "sku", "name", "createdAt", "supplier");

List<Product> uncategorizedActive =
        productRepository.findAll(Example.of(probe, matcher));
```

Ý nghĩa SQL tương đương:

```sql
WHERE category IS NULL
  AND active = true
```

### Rủi ro khi quên `withIgnorePaths` lúc bật `withIncludeNullValues()`

Nếu bạn bật `.withIncludeNullValues()` nhưng **quên** liệt kê `"id", "version", "sku", "name", "createdAt", "supplier"` vào `withIgnorePaths(...)`, thì mọi trường đang `null` trên `probe` (bao gồm `id IS NULL`, `sku IS NULL`, `name IS NULL`) đều bị biến thành điều kiện `IS NULL` trong mệnh đề `WHERE`! Vì cột `id` hay `sku` có ràng buộc `NOT NULL`, câu truy vấn sẽ trả về danh sách rỗng.

Quy tắc an toàn khi dùng `withIncludeNullValues()`:

- Luôn liệt kê **tất cả** các thuộc tính không tham gia điều kiện tìm kiếm vào `withIgnorePaths(...)`.
- Hoặc tốt hơn: nếu nghiệp vụ có nhiều bộ lọc tùy chọn và chỉ một vài trường cần kiểm tra `IS NULL`, hãy cân nhắc dùng `Specification` thay vì bật `withIncludeNullValues()` cho cả `ExampleMatcher`.

## 5. Xử lý thuộc tính lồng nhau (`@Embedded` và quan hệ đơn)

Khi `probe` chứa `@Embedded` (như `SupplierInfo`) hoặc quan hệ to-one (`@ManyToOne` / `@OneToOne`), bạn có thể chọn lọc chính xác thuộc tính con nào được xét và thuộc tính con nào bị bỏ qua:

```java
SupplierInfo supplierProbe = new SupplierInfo();
supplierProbe.setCode("SUP-VN");
supplierProbe.setCountry("Vietnam");

Product probe = new Product();
probe.setSupplier(supplierProbe);

ExampleMatcher matcher = ExampleMatcher.matchingAll()
        .withIgnorePaths("id", "version", "createdAt", "active", "supplier.country")
        .withMatcher("supplier.code", match -> match.exact().ignoreCase());

List<Product> items = productRepository.findAll(Example.of(probe, matcher));
```

Trong ví dụ trên, dù `supplierProbe` có cả `code` và `country`, chỉ `supplier.code` được dùng làm điều kiện truy vấn vì `"supplier.country"` đã nằm trong `withIgnorePaths`.

Lưu ý quan trọng:

- Nếu `probe.getSupplier()` là `null`, QBE mặc định bỏ qua toàn bộ nhánh `supplier` (trừ khi bật `withIncludeNullValues()` và không ignore `"supplier"`).
- Nếu `probe` là một đối tượng được tạo từ constructor có sẵn hoặc được sao chép từ entity khác, hãy kiểm tra cả các trường bên trong object con để tránh lọt điều kiện ngoài ý muốn.

## 6. Mức độ ưu tiên giữa `withIgnorePaths`, `withMatcher` và `withTransformer`

Khi cấu hình cùng lúc nhiều tùy chọn trên `ExampleMatcher`, cần hiểu rõ thứ tự hiệu lực:

| Tình huống | Kết quả thực thi |
|---|---|
| Property nằm trong `withIgnorePaths("name")` và cũng cấu hình `withMatcher("name", ...)` | Thuộc tính `name` **vẫn bị bỏ qua**; `withIgnorePaths` thắng. |
| Property có `withTransformer("name", opt -> Optional.empty())` với `NullHandler.IGNORE` | Sau biến đổi giá trị trở thành rỗng (`Optional.empty()`), nên thuộc tính `name` bị bỏ qua như `null`. |
| Property có `withTransformer("name", opt -> Optional.empty())` với `NullHandler.INCLUDE` | Giá trị sau biến đổi là rỗng nên với `INCLUDE`, điều kiện trở thành `IS NULL`. |
| Gọi `withIgnorePaths("a")` rồi gọi tiếp `withIgnorePaths("b")` | `ExampleMatcher` là **immutable** và cộng dồn ignored paths trong bản mới trả về (`a` và `b` đều bị ignore nếu gán lại biến matcher). |

Ví dụ dùng `withTransformer` để tự động bỏ qua chuỗi chỉ chứa khoảng trắng bằng cách trả về `Optional.empty()`:

```java
ExampleMatcher matcher = ExampleMatcher.matchingAll()
        .withIgnoreNullValues()
        .withIgnorePaths("id", "version", "createdAt", "active")
        .withTransformer("name", value -> value
                .map(Object::toString)
                .map(String::strip)
                .filter(s -> !s.isEmpty())
                .map(s -> (Object) s))
        .withMatcher("name", match -> match.contains().ignoreCase());
```

Nếu người dùng gửi `name = "   "`, transformer biến đổi thành `Optional.empty()`. Dưới `withIgnoreNullValues()`, QBE bỏ qua thuộc tính `name` thay vì tìm kiếm chuỗi `"   "`.

## 7. Xây dựng danh sách thuộc tính bỏ qua động và an toàn từ Search DTO

Trong ứng dụng web, không bao giờ bind trực tiếp request JSON/form vào JPA Entity làm `probe` (vì client có thể tự gửi thêm `id`, `version`, `active`, `tenantId`). Thay vào đó, hãy dùng Search DTO chỉ chứa các trường được phép lọc, khởi tạo `probe` sạch (gán `null` các field mặc định không dùng), và chỉ định rõ thuộc tính nào được xét:

```java
package com.example.catalog;

import java.util.ArrayList;
import java.util.List;
import org.springframework.data.domain.Example;
import org.springframework.data.domain.ExampleMatcher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

public record ProductSearchRequest(
        String name,
        String category,
        String supplierCode,
        Boolean active,
        boolean onlyUncategorized
) {
}

@Service
public class ProductQueryService {

    private final ProductRepository repository;

    public ProductQueryService(ProductRepository repository) {
        this.repository = repository;
    }

    @Transactional(readOnly = true)
    public List<Product> search(ProductSearchRequest req) {
        Product probe = new Product();
        probe.setCreatedAt(null); // Xóa giá trị mặc định của field initializer nếu không ignore cố định

        List<String> ignored = new ArrayList<>(List.of("id", "version", "createdAt"));

        probe.setName(blankToNull(req.name()));
        if (req.active() == null) {
            ignored.add("active"); // Tránh mặc định Boolean.TRUE tham gia lọc
        } else {
            probe.setActive(req.active());
        }

        if (req.supplierCode() != null && !req.supplierCode().isBlank()) {
            SupplierInfo supplier = new SupplierInfo();
            supplier.setCode(req.supplierCode().trim());
            probe.setSupplier(supplier);
        } else {
            ignored.add("supplier");
        }

        ExampleMatcher matcher = ExampleMatcher.matchingAll()
                .withIgnorePaths(ignored.toArray(String[]::new))
                .withMatcher("name", m -> m.contains().ignoreCase())
                .withMatcher("supplier.code", m -> m.exact().ignoreCase());

        if (req.onlyUncategorized()) {
            probe.setCategory(null);
            // Khi bật includeNullValues, phải ignore mọi trường còn lại nếu không muốn IS NULL ngoài ý muốn
            if (probe.getName() == null) ignored.add("name");
            matcher = matcher
                    .withIgnorePaths(ignored.toArray(String[]::new))
                    .withIncludeNullValues();
        } else {
            probe.setCategory(blankToNull(req.category()));
        }

        return repository.findAll(Example.of(probe, matcher));
    }

    private String blankToNull(String value) {
        if (value == null || value.isBlank()) {
            return null;
        }
        return value.strip();
    }
}
```

Nhận xét thiết kế: nếu một nghiệp vụ vừa cần lọc trường chọn lọc vừa thường xuyên kiểm tra `IS NULL` kết hợp điều kiện tùy chọn khác, `Specification` sẽ gọn và ít rủi ro sót `ignorePaths` hơn nhiều so với bật `withIncludeNullValues()` động.

## 8. Kiểm thử với `@DataJpaTest`

```java
package com.example.catalog;

import static org.assertj.core.api.Assertions.assertThat;

import java.util.List;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.orm.jpa.DataJpaTest;
import org.springframework.data.domain.Example;
import org.springframework.data.domain.ExampleMatcher;

@DataJpaTest
class ProductQbeIgnorePathsTest {

    @Autowired
    private ProductRepository repository;

    @Test
    void ignoresDefaultInitializedFieldsWhenConfiguredInIgnorePaths() {
        repository.save(new Product("SKU-1", "Mechanical Keyboard", "KEYBOARD", true, new SupplierInfo("SUP-1", "VN")));
        repository.save(new Product("SKU-2", "Office Keyboard", "KEYBOARD", false, new SupplierInfo("SUP-1", "VN")));
        repository.flush();

        Product probe = new Product();
        probe.setCategory("KEYBOARD");
        // probe.active mặc định là TRUE và probe.createdAt mặc định là Instant.now()

        ExampleMatcher matcher = ExampleMatcher.matchingAll()
                .withIgnorePaths("id", "version", "createdAt", "active");

        List<Product> found = repository.findAll(Example.of(probe, matcher));

        assertThat(found).hasSize(2);
    }

    @Test
    void matchesNullCategoryWhenIncludeNullValuesAndIgnoreOtherFields() {
        repository.save(new Product("SKU-3", "Draft Item", null, true, new SupplierInfo("SUP-1", "VN")));
        repository.save(new Product("SKU-4", "Active Mouse", "MOUSE", true, new SupplierInfo("SUP-1", "VN")));
        repository.flush();

        Product probe = new Product();
        probe.setCategory(null);

        ExampleMatcher matcher = ExampleMatcher.matchingAll()
                .withIncludeNullValues()
                .withIgnorePaths("id", "version", "sku", "name", "active", "createdAt", "supplier");

        List<Product> uncategorized = repository.findAll(Example.of(probe, matcher));

        assertThat(uncategorized)
                .extracting(Product::getSku)
                .containsExactly("SKU-3");
    }
}
```

## 9. Lỗi thường gặp và Checklist kiểm tra

| Hiện tượng | Nguyên nhân | Cách khắc phục |
|---|---|---|
| Query luôn trả về 0 kết quả dù DB có dữ liệu khớp | Entity có field khởi tạo sẵn (`Instant.now()`, `Boolean.TRUE`, `UUID.randomUUID()`) hoặc primitive mặc định (`0`, `false`) không được ignore | Đưa các field kỹ thuật/mặc định vào `withIgnorePaths(...)` hoặc gán `null` cho probe |
| Bật `withIncludeNullValues()` trả về rỗng | Các trường `null` khác trên probe (như `id`, `sku`, `name`) bị biến thành `IS NULL` | Ignore tường minh mọi trường không lọc hoặc chuyển sang `Specification` |
| `withIgnorePaths("created_at")` không có tác dụng | Truyền tên cột SQL thay cho tên thuộc tính Java | Dùng tên property Java (`"createdAt"`) |
| `withIgnorePaths` gọi rời không có hiệu lực | Quên gán lại kết quả vì `ExampleMatcher` là immutable | Gán lại biến `matcher = matcher.withIgnorePaths(...)` |
| Client lọc được dữ liệu ẩn (`tenantId`, `deleted`) | Bind trực tiếp Entity từ request JSON làm probe | Dùng Search DTO riêng và map tường minh các trường được phép |

Checklist nhanh:

- [ ] Tách Search DTO khỏi Entity probe để chỉ cho phép các thuộc tính công khai tham gia lọc.
- [ ] Liệt kê đầy đủ `id`, `@Version`, audit fields và các field có giá trị khởi tạo sẵn vào `withIgnorePaths(...)`.
- [ ] Luôn dùng tên property Java (hoặc dot path như `"supplier.country"`) thay cho tên cột SQL.
- [ ] Không bật `withIncludeNullValues()` nếu chưa kiểm soát hết các field `null` còn lại bằng `withIgnorePaths(...)`.
- [ ] Viết `@DataJpaTest` kiểm tra cả trường hợp chỉ điền một field lẫn trường hợp lọc giá trị `null`.
