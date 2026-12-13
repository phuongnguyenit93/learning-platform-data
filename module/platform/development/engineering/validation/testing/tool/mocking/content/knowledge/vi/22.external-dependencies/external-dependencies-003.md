# Mock repository và lựa chọn fake hoặc cơ sở dữ liệu thật

> **Chương:** Phụ thuộc bên ngoài. **Module:** `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`. Bài học hướng dẫn chọn cách cô lập repository trong unit test Java: dùng **Mockito mock** khi kiểm tra logic service và tương tác với cổng dữ liệu, dùng **fake in-memory** khi cần một triển khai đơn giản có trạng thái, và dùng **cơ sở dữ liệu thật** trong integration test khi cần xác minh SQL, mapping, constraint hoặc transaction. Trọng tâm là hiểu điều gì được kiểm tra ở mỗi lựa chọn, tránh nhầm test service với test persistence và giữ test double phù hợp hợp đồng.

## 1. Repository là ranh giới giữa nghiệp vụ và lưu trữ

Một repository thường cung cấp API để nghiệp vụ tìm, lưu hoặc cập nhật dữ liệu mà không phải biết dữ liệu nằm trong PostgreSQL, MySQL, MongoDB hay một nguồn khác.

Ví dụ:

```java
public interface ProductRepository {
    Optional<Product> findBySku(String sku);
    Product save(Product product);
}
```

Service có thể dùng hợp đồng đó mà không biết cách truy vấn SQL. Chính vì repository là một ranh giới, ta có thể thay nó bằng nhiều loại test double.

Ba lựa chọn phổ biến:

- **Mock repository:** Mockito tạo một đối tượng giả; test quyết định lời gọi nào trả dữ liệu nào, rồi có thể verify service đã yêu cầu dữ liệu hoặc lưu dữ liệu ra sao.
- **Fake repository:** một implementation chạy được, thường lưu trạng thái trong bộ nhớ; lời gọi save và find thực sự tương tác với cùng một cấu trúc dữ liệu.
- **Database thật:** chạy repository adapter thật với database thực tế hoặc cùng engine trong môi trường kiểm thử; xác minh câu SQL, mapping, constraint, transaction và hành vi của hệ quản trị.

Không có lựa chọn nào luôn đúng. Cần hỏi **test đang muốn bảo vệ trách nhiệm nào**:

| Mục tiêu test | Lựa chọn thường phù hợp |
| --- | --- |
| Service xử lý đúng khi tìm thấy/không tìm thấy sản phẩm? | Mock repository |
| Service gọi đúng repository với SKU đã chuẩn hóa? | Mock repository, verify đối số có ý nghĩa |
| Một luồng nghiệp vụ nhiều bước cần lưu rồi đọc lại trạng thái? | Fake in-memory có thể rõ ràng hơn nhiều stub |
| SQL, ORM mapping, unique constraint hoặc transaction có đúng? | Database thật trong integration test |
| Repository adapter có triển khai đúng hợp đồng không? | Database thật; có thể chạy chung contract test |
| Logic domain thuần, không cần persistence? | Đối tượng thật; không cần mock repository |

## 2. Phân biệt mock, fake và database thật

| Cách thay thế | Có trạng thái hoạt động thật? | Ai quyết định phản hồi? | Kiểm tra được điều gì? | Không chứng minh được điều gì? |
| --- | --- | --- | --- | --- |
| **Mockito mock** | Không có hành vi lưu trữ mặc định; chỉ ghi nhận invocation và trả default/stub | Test qua stubbing | Logic service, dữ liệu service gửi tới repository, nhánh lỗi | SQL, schema, mapping, transaction |
| **Fake in-memory** | Có; thường dùng Map, List hoặc cấu trúc trong bộ nhớ | Code fake theo quy tắc đã viết | Tương tác nhiều bước, trạng thái quan sát được, logic phối hợp | Hành vi đặc thù của database production |
| **Database thật** | Có; lưu trữ bằng engine thực | Database và repository adapter | Truy vấn, mapping, constraint, transaction, locking, migration | Không nhất thiết là lựa chọn rẻ nhất cho mọi test service |

**Mock và fake không phải hai tên gọi cho cùng một thứ.** Mock thường được cấu hình theo lời gọi và có thể dùng verify; fake thực hiện một hợp đồng đơn giản và giữ state. Một fake có thể trả dữ liệu khác nhau vì dữ liệu đã được lưu trước đó, không phải vì test khai báo một stub cho từng invocation.

Database thật không có nghĩa phải kết nối môi trường production. Dùng database cô lập dành riêng cho test, thường khởi tạo bằng container hoặc dịch vụ test tạm thời, rồi dọn dữ liệu sau mỗi test hoặc transaction.

## 3. Ví dụ production: service phụ thuộc vào ProductRepository

Ta xây dựng một service đăng ký sản phẩm. Quy tắc:

- SKU và tên phải có nội dung; giá không âm.
- SKU được chuẩn hóa bằng cách bỏ khoảng trắng ở hai đầu.
- Nếu SKU đã tồn tại, service từ chối đăng ký.
- Nếu chưa tồn tại, service lưu sản phẩm đã chuẩn hóa và trả lại sản phẩm được repository xác nhận.

Đặt các kiểu trong package `training.repositorytesting`. Dùng Java 17 trở lên.

```java
package training.repositorytesting;

import java.util.Objects;
import java.util.Optional;

public record Product(String sku, String name, long priceCents) {}

public interface ProductRepository {
    Optional<Product> findBySku(String sku);
    Product save(Product product);
}

public final class DuplicateProductException
        extends RuntimeException {
    public DuplicateProductException(String sku) {
        super("Product already exists: " + sku);
    }
}

public final class ProductService {
    private final ProductRepository repository;

    public ProductService(ProductRepository repository) {
        this.repository = Objects.requireNonNull(repository, "repository");
    }

    public Product register(Product input) {
        validate(input);

        String normalizedSku = input.sku().trim();
        Product normalized = new Product(
                normalizedSku,
                input.name().trim(),
                input.priceCents()
        );

        if (repository.findBySku(normalizedSku).isPresent()) {
            throw new DuplicateProductException(normalizedSku);
        }

        return repository.save(normalized);
    }

    public Optional<Product> find(String sku) {
        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException("SKU is required");
        }
        return repository.findBySku(sku.trim());
    }

    private void validate(Product product) {
        if (product == null
                || product.sku() == null || product.sku().isBlank()
                || product.name() == null || product.name().isBlank()
                || product.priceCents() < 0) {
            throw new IllegalArgumentException("Invalid product");
        }
    }
}
```

Trong ứng dụng thật, nên tách các kiểu public thành các file Java riêng tương ứng; đoạn trên gộp để minh họa hợp đồng và luồng xử lý.

**SUT** là ProductService thật. ProductRepository là dependency. Test của service không cần biết repository sử dụng JdbcTemplate, JPA, SQL thuần hay một hệ thống lưu trữ khác.

Một lưu ý về tính đồng thời: bước findBySku rồi save không tự bảo đảm duy nhất khi hai request cùng đăng ký một SKU. Database vẫn cần unique constraint và adapter cần xử lý xung đột phù hợp. Unit test service không thay thế kiểm tra race condition ở tầng persistence.

## 4. Dùng Mockito mock để kiểm tra logic service

Mock repository phù hợp khi ta muốn ép các kết quả mà service có thể nhận được: tìm thấy sản phẩm, không tìm thấy, hoặc lưu trả về một sản phẩm đã được persistence xác nhận.

Đặt test trong `src/test/java/training/repositorytesting/ProductServiceMockTest.java`:

```java
package training.repositorytesting;

import java.util.Optional;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.never;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class ProductServiceMockTest {
    @Mock
    ProductRepository repository;

    private ProductService sut;

    @BeforeEach
    void setUp() {
        sut = new ProductService(repository);
    }

    @Test
    void dangKySanPhamMoiThiLuuSkuDaChuanHoa() {
        Product input = new Product(" SKU-1 ", " Keyboard ", 120_000L);
        Product expected = new Product("SKU-1", "Keyboard", 120_000L);

        when(repository.findBySku("SKU-1")).thenReturn(Optional.empty());
        when(repository.save(expected)).thenReturn(expected);

        Product actual = sut.register(input);

        assertEquals(expected, actual);
        verify(repository).findBySku("SKU-1");
        verify(repository).save(expected);
    }

    @Test
    void skuDaTonTaiThiKhongLuuSanPhamMoi() {
        Product existing = new Product("SKU-2", "Existing", 50_000L);
        Product input = new Product("SKU-2", "Another name", 60_000L);

        when(repository.findBySku("SKU-2"))
                .thenReturn(Optional.of(existing));

        assertThrows(DuplicateProductException.class,
                () -> sut.register(input));

        // Chỉ xác minh side effect bị cấm.
        verify(repository).findBySku("SKU-2");
        verify(repository, never()).save(any(Product.class));
    }

    @Test
    void inputKhongHopLeThiKhongGoiRepository() {
        ProductService service = new ProductService(repository);
        Product invalid = new Product(" ", "Keyboard", 10_000L);

        assertThrows(IllegalArgumentException.class,
                () -> service.register(invalid));

        verifyNoInteractions(repository);
    }

    @Test
    void timSanPhamChuanHoaSku() {
        Product expected = new Product("SKU-3", "Mouse", 30_000L);
        when(repository.findBySku("SKU-3"))
                .thenReturn(Optional.of(expected));

        assertEquals(Optional.of(expected), sut.find(" SKU-3 "));
        verify(repository).findBySku("SKU-3");
    }
}
```

### Test mock đang chứng minh điều gì?

- Service kiểm tra đầu vào trước khi chạm repository.
- Service chuẩn hóa SKU trước khi tìm.
- Service từ chối sản phẩm trùng theo kết quả mà repository trả về.
- Service lưu đúng sản phẩm đã chuẩn hóa và trả về kết quả của save.

Những test này **không chứng minh** repository thật có câu SQL đúng, có unique index hay thực sự ghi được dữ liệu. Khi test dùng:

```java
when(repository.findBySku("SKU-1")).thenReturn(Optional.empty());
```

thì Optional.empty() là dữ liệu test quyết định. Mock không truy vấn database để tìm sản phẩm.

### Không verify mọi chi tiết nội bộ

Không nhất thiết thêm verifyNoMoreInteractions(repository) sau mọi test. Nếu service được refactor để gọi thêm existsBySku hoặc một truy vấn cache hợp lệ, test có thể fail dù contract không đổi. Chỉ verify tương tác có ý nghĩa như SKU được chuẩn hóa hoặc không lưu khi trùng.

## 5. Vì sao mock repository có thể tạo cảm giác an toàn giả?

Một test có thể xanh ngay cả khi repository implementation bị hỏng, vì mock thay thế toàn bộ repository thật.

Ví dụ:

```java
when(repository.findBySku("SKU-1"))
        .thenReturn(Optional.of(product));

assertEquals(Optional.of(product), sut.find("SKU-1"));
```

Test trên kiểm tra service trả lại kết quả từ repository. Nó không kiểm tra:

- SQL có truy vấn đúng bảng/cột không.
- Tên cột trong mapping có khớp schema không.
- LIKE, collation hoặc phân biệt chữ hoa/chữ thường có đúng không.
- Unique constraint có thực sự được database thực thi không.
- Transaction có rollback khi lỗi không.
- Pagination và sorting có đúng theo engine không.
- Generated ID hoặc timestamp có được gán đúng không.

Một anti-pattern khác là mock repository ngay trong test của repository:

```java
@Test
void repositoryTimSanPham() {
    ProductRepository repository = mock(ProductRepository.class);
    when(repository.findBySku("SKU-1"))
            .thenReturn(Optional.of(product));

    assertTrue(repository.findBySku("SKU-1").isPresent());
}
```

Đoạn này chỉ kiểm tra Mockito stub hoạt động. Nó **không gọi implementation repository cần kiểm thử**. Muốn kiểm tra repository, phải tạo implementation thật và kết nối nó với database hoặc một môi trường persistence phù hợp.

## 6. Fake in-memory: khi test cần một kho có trạng thái

Fake phù hợp khi service hoặc một luồng nghiệp vụ cần nhiều thao tác lưu/đọc trong cùng kịch bản. Thay vì stub từng lần gọi, ta dùng một implementation đơn giản của ProductRepository.

Ví dụ fake:

```java
package training.repositorytesting;

import java.util.HashMap;
import java.util.Map;
import java.util.Optional;

public final class InMemoryProductRepository
        implements ProductRepository {

    private final Map<String, Product> products = new HashMap<>();

    @Override
    public Optional<Product> findBySku(String sku) {
        return Optional.ofNullable(products.get(sku));
    }

    @Override
    public Product save(Product product) {
        if (products.containsKey(product.sku())) {
            throw new DuplicateProductException(product.sku());
        }
        products.put(product.sku(), product);
        return product;
    }

    public int size() {
        return products.size();
    }
}
```

Fake này có hành vi thực:

- save(product) cập nhật map.
- findBySku(sku) đọc chính map đã lưu.
- Nhiều lời gọi liên tiếp quan sát cùng một trạng thái.
- Không cần cấu hình when(...).thenReturn(...) cho từng lần đọc.

Test service với fake:

```java
package training.repositorytesting;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class ProductServiceFakeTest {

    @Test
    void dangKyXongCoTheTimLaiSanPham() {
        InMemoryProductRepository repository =
                new InMemoryProductRepository();
        ProductService sut = new ProductService(repository);

        Product saved = sut.register(
                new Product(" SKU-10 ", " Monitor ", 2_500_000L)
        );

        assertEquals(
                new Product("SKU-10", "Monitor", 2_500_000L),
                saved
        );
        assertEquals(
                saved,
                sut.find("SKU-10").orElseThrow()
        );
        assertEquals(1, repository.size());
    }

    @Test
    void dangKyTrungSkuThiFakeVanBaoTonTrangThaiCu() {
        InMemoryProductRepository repository =
                new InMemoryProductRepository();
        ProductService sut = new ProductService(repository);

        Product original =
                sut.register(new Product("SKU-11", "Keyboard", 100_000L));

        assertThrows(DuplicateProductException.class,
                () -> sut.register(
                        new Product("SKU-11", "Changed", 200_000L)
                ));

        assertEquals(original, sut.find("SKU-11").orElseThrow());
        assertEquals(1, repository.size());
    }
}
```

Test trên chạy ProductService thật cùng fake repository. Nó hữu ích khi muốn kiểm tra một chuỗi thao tác có trạng thái: đăng ký rồi tìm lại, thử đăng ký trùng rồi xác nhận dữ liệu ban đầu còn nguyên.

### Fake không tự động mô phỏng database

Fake ở trên dùng Map, nên có các khác biệt quan trọng:

- Không có transaction và rollback.
- Fake kiểm tra trùng SKU bằng Map, nhưng đó là logic Java của fake, không phải unique constraint do database thực thi.
- Không mô phỏng concurrency, lock hoặc isolation.
- Không mô phỏng SQL, collation, index, query planner hay pagination của database.
- Không tự tạo ID, trigger, default value hoặc timestamp như schema thật.
- Có thể có semantics khác khi so sánh SKU, null hoặc dữ liệu trùng.

Đây là một fake nhỏ cho **hợp đồng tối thiểu của ví dụ**, không phải bản sao database. Fake từ chối SKU trùng để phản ánh quy tắc insert của repository, nhưng nó không chứng minh unique index thật hoạt động hoặc hai transaction đồng thời không thể tạo race condition.

## 7. Làm fake trung thực hơn bằng hợp đồng repository

Fake chỉ hữu ích khi hành vi của nó đủ gần với contract mà code tiêu thụ mong đợi. Trước khi viết fake, hãy ghi rõ các quy tắc:

| Hành vi | Contract cần xác định |
| --- | --- |
| findBySku | SKU có phân biệt hoa/thường không? Có trim không? Không tìm thấy trả Optional.empty() hay exception? |
| save | Insert hay upsert? Trùng khóa ném exception hay cập nhật? Trả entity đã persist hay chỉ nhận entity? |
| ID | ID do caller cấp, fake tự tạo hay database sequence tạo? |
| Thứ tự | Truy vấn danh sách có thứ tự mặc định hay phải yêu cầu sort? |
| Transaction | Khi một bước lỗi, các thay đổi trước đó có rollback không? |
| Null | null bị từ chối ở service, repository hay database? |
| Concurrency | Có bảo đảm unique/optimistic locking nào cần kiểm tra? |

Nếu contract của repository là save từ chối SKU đã tồn tại, fake có thể triển khai:

```java
@Override
public Product save(Product product) {
    if (products.containsKey(product.sku())) {
        throw new DuplicateProductException(product.sku());
    }
    products.put(product.sku(), product);
    return product;
}
```

Nhưng nếu contract là upsert, đoạn trên lại sai. **Fake phải phản ánh contract được chọn**, không phải tự ý áp đặt quy tắc vì tiện viết test.

Một thực hành hữu ích là viết một bộ contract test chạy trên cả fake và repository adapter thật. Bộ test dùng chung các thao tác và kỳ vọng, còn từng implementation cung cấp fixture riêng. Khi đó fake và adapter được kiểm tra cùng một hợp đồng cơ bản, dù database vẫn cần các integration test chuyên biệt cho transaction, index và SQL.

## 8. Khi nào cần database thật?

Dùng database thật khi câu hỏi test liên quan tới hành vi chỉ database mới có thể xác nhận:

- Query SQL hoặc JPQL có đúng và chạy được không.
- Mapping entity, column, enum, relationship, converter có đúng không.
- Unique, foreign key, check constraint có hoạt động không.
- Transaction commit/rollback và propagation có đúng không.
- Locking, isolation, concurrent update hoặc optimistic version có đúng không.
- Pagination, sorting, null ordering, collation và kiểu dữ liệu có đúng không.
- Migration tạo schema đúng trên engine production không.

Một test dùng mock repository không thể phát hiện Column mapping bị sai nếu mock bỏ qua toàn bộ mapping. Fake map cũng không phát hiện được cột bị thiếu hoặc unique index chưa tạo.

**Ưu tiên dùng cùng loại database engine với production** khi test dựa vào semantics riêng của engine. H2 có thể rất hữu ích cho một số kiểm thử nhanh, nhưng không thay thế PostgreSQL/MySQL khi ứng dụng phụ thuộc hành vi cụ thể của engine đó.

### Integration test cần cô lập và dọn dữ liệu

Một integration test tốt cần:

1. Database dành riêng cho test, không dùng dữ liệu production.
2. Schema được tạo từ migration hoặc cơ chế schema mà ứng dụng thật sử dụng.
3. Dữ liệu test có ID/SKU riêng, không phụ thuộc thứ tự test.
4. Dọn dữ liệu bằng transaction rollback hoặc cleanup có chủ đích.
5. Chạy được lặp lại và không phụ thuộc test khác.
6. Xác nhận cả thao tác đọc/ghi thật và lỗi constraint cần bảo vệ.

Không phải mọi test đều phải khởi động database container. Chọn một số test đại diện cho adapter và các rủi ro persistence quan trọng, còn phần lớn logic service có thể được kiểm tra nhanh với mock/fake.

## 9. Ví dụ integration test với database thật

Nếu ứng dụng dùng Spring Data JPA và PostgreSQL, có thể dùng Testcontainers để khởi động PostgreSQL riêng cho test. Ví dụ sau là **khung integration test**; cần dependency Spring Boot Test, Spring Data JPA, PostgreSQL JDBC driver và Testcontainers tương thích với dự án.

Entity và repository minh họa:

```java
package training.repositorytesting;

import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "products")
public class ProductEntity {
    @Id
    private String sku;

    private String name;
    private long priceCents;

    protected ProductEntity() {}

    public ProductEntity(String sku, String name, long priceCents) {
        this.sku = sku;
        this.name = name;
        this.priceCents = priceCents;
    }

    public String getSku() { return sku; }
    public String getName() { return name; }
    public long getPriceCents() { return priceCents; }
}
```

```java
package training.repositorytesting;

import org.springframework.data.jpa.repository.JpaRepository;

public interface ProductJpaRepository
        extends JpaRepository<ProductEntity, String> {
}
```

Adapter chuyển giữa domain model và entity JPA:

```java
package training.repositorytesting;

import java.util.Optional;

final class JpaProductRepositoryAdapter implements ProductRepository {
    private final ProductJpaRepository jpaRepository;

    JpaProductRepositoryAdapter(ProductJpaRepository jpaRepository) {
        this.jpaRepository = jpaRepository;
    }

    @Override
    public Optional<Product> findBySku(String sku) {
        return jpaRepository.findById(sku).map(this::toDomain);
    }

    @Override
    public Product save(Product product) {
        ProductEntity entity = new ProductEntity(
                product.sku(), product.name(), product.priceCents()
        );
        return toDomain(jpaRepository.save(entity));
    }

    private Product toDomain(ProductEntity entity) {
        return new Product(
                entity.getSku(), entity.getName(), entity.getPriceCents()
        );
    }
}
```

Integration test:

```java
package training.repositorytesting;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.BeforeEach;
import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.jdbc.AutoConfigureTestDatabase;
import org.springframework.boot.test.autoconfigure.orm.jpa.DataJpaTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.junit.jupiter.api.Assertions.assertEquals;

@DataJpaTest
@AutoConfigureTestDatabase(replace = AutoConfigureTestDatabase.Replace.NONE)
@Testcontainers
class ProductJpaRepositoryIntegrationTest {

    @Container
    static final PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine")
                    .withDatabaseName("catalog_test")
                    .withUsername("test")
                    .withPassword("test");

    @DynamicPropertySource
    static void databaseProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired
    ProductJpaRepository jpaRepository;

    @PersistenceContext
    EntityManager entityManager;

    private ProductRepository repository;

    @BeforeEach
    void setUp() {
        repository = new JpaProductRepositoryAdapter(jpaRepository);
    }

    @Test
    void saveVaFindDocLaiDuLieuTuPostgres() {
        repository.save(new Product("SKU-DB-1", "Keyboard", 120_000L));

        // Flush SQL xuống database rồi clear persistence context để lần đọc
        // tiếp theo không chỉ lấy entity từ first-level cache.
        entityManager.flush();
        entityManager.clear();

        Product actual = repository.findBySku("SKU-DB-1").orElseThrow();

        assertEquals("Keyboard", actual.getName());
        assertEquals(120_000L, actual.getPriceCents());
    }
}
```

Ví dụ này chạy repository Spring Data JPA thật trên PostgreSQL container. Nó có thể phát hiện vấn đề mapping/schema mà mock repository không thấy. Tuy nhiên, để phản ánh production chính xác hơn, dự án nên chạy migration thật thay vì chỉ dựa vào Hibernate tự tạo schema; đồng thời cần test riêng các constraint/transaction quan trọng.

@DataJpaTest thường chạy trong transaction test và rollback sau mỗi test method theo cấu hình mặc định. Hãy xác nhận cấu hình datasource/schema của dự án, vì migration và test transaction có thể được tùy biến. Nếu cần kiểm tra commit, isolation hoặc hành vi nhiều transaction, một test rollback mặc định chưa đủ; cần thiết kế integration test tương ứng.

## 10. Ba tầng test bổ sung cho nhau

```text
                    Unit test service
                 ProductService thật
                    + Mockito mock
                  /      |       \
       input validation  duplicate  normalized SKU
                  \      |       /
                   +-----+------+

                  Stateful service test
                 ProductService thật
                    + fake in-memory
                  /      |       \
                save   find again  state changes

                  Persistence integration
               Repository adapter thật
                    + database thật
                  /      |       \
                SQL    mapping    constraints
               transaction / migration
```

Mỗi tầng phát hiện một nhóm lỗi:

| Tầng | Nhanh/chậm tương đối | Lỗi thường phát hiện tốt |
| --- | --- | --- |
| Unit với mock | Nhanh | Sai nhánh service, sai đối số, quên gọi side effect |
| Test với fake | Nhanh đến trung bình | Luồng nhiều bước, tương tác với trạng thái, lỗi phối hợp |
| Integration với DB thật | Chậm hơn | SQL, mapping, schema, constraint, transaction, engine behavior |

Không cần mọi test lặp lại cùng một assertion ở mọi tầng. Một test service với mock tập trung vào quyết định nghiệp vụ; một test fake tập trung vào stateful workflow; integration test tập trung vào adapter và database.

## 11. Những lựa chọn dễ gây test sai

### 11.1. Mock repository rồi gọi verify như thể đã lưu dữ liệu

```java
verify(repository).save(product);
```

Dòng này chỉ xác nhận service đã gọi method save trên mock với đối số tương ứng. Nó **không chứng minh dữ liệu đã được ghi vào database**. Muốn xác nhận lưu thật, cần test adapter/database hoặc một fake có trạng thái (với giới hạn của fake).

### 11.2. Dùng fake rồi khẳng định SQL đúng

Một fake sử dụng HashMap không chạy SQL. Nếu truy vấn production có ORDER BY sai, fake vẫn có thể trả kết quả đúng theo cách Map được viết. Đừng dùng fake để thay thế integration test khi mục tiêu là SQL/mapping.

### 11.3. Dùng database thật cho mọi nhánh service

Nếu test chỉ cần ép findBySku trả Optional.empty() hoặc ném lỗi, việc khởi động database cho từng trường hợp làm suite chậm và setup phức tạp. Mock phù hợp hơn để kiểm tra cách service phản ứng với kết quả đó.

### 11.4. Fake quá thông minh

Nếu fake cố tái tạo toàn bộ database, transaction manager, locking, query planner và mapping, nó trở thành một database thứ hai có thể sai khác với production. Giữ fake nhỏ theo contract cần cho test. Những semantics riêng của database phải được kiểm tra bằng database thật.

### 11.5. Verify quá nhiều tương tác

Tránh kiểm tra thứ tự gọi từng method repository khi thứ tự không thuộc contract. Ví dụ service có thể thay đổi từ findBySku sang existsBySku hoặc thêm cache mà vẫn giữ hành vi người dùng. Hãy verify đầu vào quan trọng và side effect thật sự cần bảo vệ; dùng assertion kết quả để giữ test ổn định qua refactor.

## 12. Transaction, concurrency và unique constraint

Một mock hoặc fake không thể tự chứng minh các tính chất giao dịch của database thật.

Ví dụ, hai request đồng thời cùng đăng ký SKU-20:

1. Request A gọi findBySku và nhận empty.
2. Request B cũng gọi findBySku và nhận empty.
3. Cả hai cùng cố save.

Unit test với mock có thể xác minh service xử lý một phản hồi duplicate exception nếu repository ném exception. Nhưng để chứng minh database chỉ cho phép một hàng có SKU đó, cần unique constraint thật và test tích hợp chạy hai transaction/concurrency có kiểm soát.

Các vấn đề cần test ở tầng database:

- Unique index/constraint.
- Foreign key và check constraint.
- Transaction rollback khi một bước sau ghi thất bại.
- Locking, isolation level và lost update.
- Deadlock/timeout nếu là rủi ro quan trọng.
- Migration từ schema phiên bản trước.

**Không dựa vào check-then-save trong service như bảo đảm duy nhất.** Kiểm tra trước giúp thông báo thân thiện, nhưng constraint của database là ranh giới bảo vệ cuối cùng khi có race condition.

## 13. Chẩn đoán test repository và service

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Unit test service pass nhưng production không tìm được dữ liệu | Mock luôn trả kết quả đã stub; query thật có thể sai | Thêm integration test cho repository adapter trên DB phù hợp. |
| verify(repository).save(...) pass nhưng hàng không xuất hiện trong DB | Verify chỉ xác nhận invocation trên mock | Kiểm tra bằng repository adapter thật và database test. |
| Fake test pass nhưng unique constraint production không hoạt động | Fake không chạy constraint DB hoặc semantics fake khác | Tạo integration test kiểm tra insert trùng với database thật. |
| Test dùng mock có quá nhiều stubbing | Test đang mô phỏng cả persistence thay vì chỉ điều khiển boundary | Giữ stub cần cho nhánh service; cân nhắc fake cho stateful flow. |
| Test phụ thuộc thứ tự hoặc dữ liệu test trước | Shared fake/mock/database state không được reset | Tạo fixture riêng, transaction/cleanup rõ ràng, dữ liệu định danh duy nhất. |
| Test fake ghi đè bản ghi trùng trong khi DB báo lỗi | Fake chưa phản ánh contract duplicate | Sửa fake theo hợp đồng hoặc không dùng fake để kiểm tra constraint đó. |
| Integration test chậm do tạo context/container liên tục | Cấu hình context khác nhau hoặc lifecycle container không được tái sử dụng | Tối ưu cấu hình/cache có kiểm soát; không bỏ integration coverage quan trọng. |
| H2 pass nhưng PostgreSQL/MySQL fail | Khác biệt SQL, kiểu dữ liệu, collation hoặc transaction engine | Chạy test trên engine production, ví dụ Testcontainers. |
| Test transaction rollback nhưng message/email vẫn gửi | Side effect ngoài DB không tham gia transaction | Mock publisher trong unit test; dùng outbox/transactional messaging và integration test phù hợp. |
| Test song song gây duplicate hoặc flakiness | Dữ liệu chung, khóa hoặc cleanup đụng nhau | Dùng schema/database/container cô lập, key riêng, đồng bộ có chủ đích. |
| PotentialStubbingProblem | Lời gọi thực tế khác đối số mock đã stub | Kiểm tra dữ liệu service truyền đi; không dùng matcher rộng để che lỗi. |
| UnnecessaryStubbingException | Stub không được sử dụng trong kịch bản | Xóa hoặc chuyển stub vào test cần; tránh lenient đại trà. |

## 14. Quy trình chọn cách test repository

Trước khi viết test, hãy đi theo thứ tự:

1. **Xác định lớp cần kiểm tra.** Nếu là service, giữ service thật. Nếu là repository adapter, giữ adapter thật.
2. **Xác định điều đang muốn chứng minh.** Nhánh nghiệp vụ, stateful flow, hay SQL/transaction?
3. **Chọn test double nhỏ nhất đáp ứng mục tiêu.** Mock cho phản hồi đơn lẻ và verify; fake cho stateful behavior đơn giản.
4. **Chọn database thật cho semantics persistence.** Dùng engine phù hợp production nếu test phụ thuộc engine.
5. **Đặt assertion ở đúng tầng.** Unit test assert output/service effects; fake test assert state; DB test assert persisted rows/constraints/transaction.
6. **Giữ fixture độc lập.** Không phụ thuộc thứ tự test, không chia sẻ mutable mock/fake/database state ngoài ý muốn.
7. **Tránh over-verification.** Chỉ verify lời gọi là một phần contract; không khóa toàn bộ trình tự nội bộ của repository.

```text
Cần kiểm tra logic service?
   -> Service thật + mock repository

Cần kiểm tra nhiều thao tác lưu/đọc trong một luồng?
   -> Service thật + fake in-memory

Cần kiểm tra SQL, mapping, constraint, transaction?
   -> Repository adapter thật + database thật

Chỉ cần test thuật toán domain thuần?
   -> Object thật + JUnit assertion
```

## 15. Bài thực hành tự kiểm tra

### Bài A — Chọn đúng test double

Một OrderService dùng OrderRepository, PaymentGateway, Clock và OrderEventPublisher.

Đề xuất lựa chọn cho unit test của service:

- Repository trả về đơn có/không có.
- Gateway thành công hoặc ném timeout.
- Clock quyết định đơn đã hết hạn.
- Event publisher ghi nhận thông báo đã phát.

Giải thích khi nào dùng mock, khi nào dùng Clock.fixed(...), và vì sao không cần database thật cho mọi nhánh service.

### Bài B — Viết unit test với mock repository

Với ProductService ở mục 3, viết test:

1. SKU mới: findBySku trả empty, save trả product đã chuẩn hóa.
2. SKU trùng: findBySku trả product hiện có, service ném DuplicateProductException.
3. SKU không hợp lệ: ném IllegalArgumentException trước khi gọi repository.

Giữ service thật và chỉ mock ProductRepository.

### Bài C — Viết fake có state

Dùng InMemoryProductRepository để đăng ký hai sản phẩm rồi tìm lại từng SKU. Thử đăng ký trùng SKU và xác định fake có đang mô phỏng đúng contract không. Nếu save phải từ chối duplicate, sửa fake để ném exception thay vì âm thầm ghi đè.

### Bài D — Tìm false confidence

Một test gọi verify(repository).save(product) rồi kết luận “database đã lưu sản phẩm”. Giải thích vì sao kết luận sai. Đề xuất integration test chạy repository adapter thật để đọc lại bản ghi từ database.

### Bài E — Test unique constraint

Thiết kế một integration test chèn hai hàng cùng SKU vào database test. Xác định exception hoặc lỗi constraint mà adapter nhận được. Nêu vì sao fake Map hoặc mock repository không chứng minh unique index production hoạt động.

### Bài F — So sánh H2 và engine production

Ứng dụng dùng PostgreSQL nhưng integration test chạy H2. Nêu ít nhất ba khác biệt có thể khiến test xanh trên H2 nhưng production lỗi: cú pháp SQL, kiểu dữ liệu, collation, locking/isolation, sequence hoặc constraint behavior. Chọn một số test quan trọng chạy PostgreSQL thật bằng Testcontainers.

### Bài G — Giảm over-verification

Một unit test verify toàn bộ thứ tự findBySku, existsBySku, save, findBySku và verifyNoMoreInteractions. Sau refactor service dùng cache và không gọi existsBySku, test fail dù người dùng vẫn nhận đúng kết quả. Viết lại để bảo vệ kết quả và tương tác bắt buộc, không khóa các lời gọi nội bộ không quan trọng.

## 16. Checklist trước khi chọn mock, fake hoặc database thật

- [ ] Tôi xác định rõ đang kiểm tra service hay repository adapter.
- [ ] Tôi giữ SUT thật và thay đúng dependency cần cô lập.
- [ ] Tôi dùng Mockito mock để điều khiển phản hồi và verify interaction có ý nghĩa.
- [ ] Tôi dùng fake khi cần stateful behavior qua nhiều thao tác và fake phản ánh contract rõ ràng.
- [ ] Tôi không coi fake Map là database tương đương production.
- [ ] Tôi dùng database thật khi cần kiểm tra SQL, mapping, constraint, transaction, locking hoặc migration.
- [ ] Tôi chọn database engine gần production khi semantics engine quan trọng.
- [ ] Tôi không kết luận verify(repository).save(...) nghĩa là dữ liệu đã persist.
- [ ] Tôi không dùng mock repository trong test của chính repository adapter.
- [ ] Tôi đặt stub gần test cần và tránh stubbing thừa trong setup chung.
- [ ] Tôi không verify mọi lời gọi nội bộ nếu chúng không thuộc contract.
- [ ] Tôi cô lập dữ liệu và cleanup để test lặp lại độc lập.
- [ ] Tôi kiểm tra race condition/unique constraint ở tầng database, không dựa vào check-then-save.
- [ ] Tôi hiểu transaction rollback không tự rollback message/email ngoài database.
- [ ] Tôi duy trì integration test đại diện dù unit test với mock/fake đã bao phủ nhiều nhánh.

**Kết luận:** Mock repository giúp test service phản ứng đúng với dữ liệu và lỗi từ dependency; fake in-memory giúp kiểm tra luồng có trạng thái bằng một implementation đơn giản; database thật giúp xác minh SQL, mapping, constraint và transaction. Ba cách này bổ sung cho nhau. Hãy chọn theo **trách nhiệm đang kiểm tra**, giữ mock ở ranh giới phù hợp, giữ fake nhỏ theo contract và dành integration test cho những hành vi chỉ database thật mới chứng minh được. Như vậy test suite vừa nhanh ở phần lớn kịch bản, vừa có bằng chứng đáng tin cậy cho tầng persistence.

