# Kiểm tra CRUD, khóa trùng và ID được sinh hoặc gán trước

Kiểm thử Spring Data KeyValue cần xác minh cả hợp đồng repository lẫn hành vi của adapter đang dùng. Một bài test CRUD cơ bản nên chứng minh entity được lưu, đọc lại, cập nhật và xóa đúng keyspace. Với ID, cần kiểm tra ít nhất hai trường hợp: ID chưa có để Spring Data hoặc ứng dụng tạo giá trị, và ID đã được gán trước khi gọi `save`. Trường hợp hai entity dùng cùng ID cũng cần được kiểm tra theo semantics của adapter.

Trong `SPRING_DATA_KEY_VALUE`, repository chạy trên `KeyValueTemplate`, còn `MapKeyValueAdapter` dùng Map làm store. Bài học này xây dựng kiểm thử tích hợp với Map repositories, cô lập dữ liệu giữa các test, kiểm tra CRUD, ID tự sinh, UUID/mã được gán trước và hành vi khi khóa bị trùng. Phần cuối tách rõ hành vi lưu trữ mặc định khỏi quy tắc nghiệp vụ create-only.

## 1. Chọn đúng loại kiểm thử

Có ba lớp kiểm thử thường dùng:

| Loại test | Phạm vi | Nên kiểm tra |
|---|---|---|
| Unit test | Service hoặc lớp nghiệp vụ, repository được thay bằng mock/fake | Quy tắc tạo mới, kiểm tra dữ liệu đầu vào, phản ứng khi repository báo trùng |
| Repository integration test | Repository thật cùng `MapKeyValueAdapter` | CRUD, keyspace, ID, derived query và hành vi Map khi ghi trùng |
| Adapter contract test | Adapter tùy biến hoặc store bên ngoài | Cách insert/update/delete, duplicate key, lỗi tài nguyên, mapping và concurrency theo hợp đồng adapter |

Không nên chỉ mock `CrudRepository` rồi kết luận Map adapter xử lý khóa trùng như thế nào. Mock có thể xác minh service gọi đúng phương thức, nhưng không chạy `SimpleKeyValueRepository`, `KeyValueTemplate` hoặc `MapKeyValueAdapter`.

Với Map repositories, có thể dùng JUnit Jupiter cùng Spring Test để khởi tạo một ApplicationContext nhỏ. Không cần khởi động toàn bộ web server nếu bài test chỉ kiểm tra repository.

## 2. Entity và repository dùng trong bài test

Khai báo entity có keyspace tường minh và property ID:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("products")
public class Product {

    @Id
    private String id;

    private String name;

    protected Product() {
    }

    public Product(String id, String name) {
        this.id = id;
        this.name = name;
    }

    public String getId() {
        return id;
    }

    public void setId(String id) {
        this.id = id;
    }

    public String getName() {
        return name;
    }

    public void setName(String name) {
        this.name = name;
    }
}
```

`@KeySpace("products")` giúp test làm việc với keyspace có tên xác định. `@Id` đánh dấu property dùng làm khóa. Setter cho ID cần có khi `KeyValueTemplate` được yêu cầu sinh ID và gán ngược vào entity.

Repository:

```java
import org.springframework.data.repository.CrudRepository;

public interface ProductRepository
        extends CrudRepository<Product, String> {
}
```

`CrudRepository` cung cấp `save`, `findById`, `existsById`, `count`, `deleteById` và `deleteAll`. Khi cần kiểm tra query method, có thể bổ sung phương thức như `findByName(String name)`; phần test vẫn dùng cùng cấu hình Map repositories.

## 3. Tạo ApplicationContext cho repository integration test

`@EnableMapRepositories` kích hoạt Map repository scanning. `basePackageClasses` chỉ định package chứa repository interface bằng một class marker, tránh phải viết tên package dạng chuỗi:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.map.repository.config.EnableMapRepositories;

@Configuration
@EnableMapRepositories(basePackageClasses = ProductRepository.class)
class MapRepositoryTestConfiguration {
}
```

Test class sử dụng `@SpringJUnitConfig` để tạo Spring context và inject repository:

```java
import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.test.context.junit.jupiter.SpringJUnitConfig;

@SpringJUnitConfig(MapRepositoryTestConfiguration.class)
class ProductRepositoryTest {

    @Autowired
    private ProductRepository repository;

    @Autowired
    private ManualProductRepository manualProductRepository;

    @BeforeEach
    void clearStore() {
        repository.deleteAll();
        manualProductRepository.deleteAll();
    }
}
```

Spring Test có thể tái sử dụng ApplicationContext giữa các test method. Vì Map adapter giữ dữ liệu trong bộ nhớ của context, test trước có thể để lại entity cho test sau. `deleteAll()` trong `@BeforeEach` tạo trạng thái ban đầu rỗng cho keyspace của `Product`.

Nếu bật chạy test song song, không để nhiều test cùng dùng một Map store rồi đồng thời gọi `deleteAll()`. Khi cần parallel execution, tạo store/context riêng cho từng test hoặc dùng keyspace/ID cô lập theo test. Dọn dữ liệu không an toàn nếu test khác đang sử dụng cùng store.

## 4. Kiểm tra toàn bộ vòng đời CRUD

Một test CRUD nên xác minh cả kết quả trả về lẫn trạng thái đọc lại từ repository:

```java
@Test
void shouldCompleteCrudLifecycle() {
    Product created = repository.save(
            new Product("p-100", "Keyboard")
    );

    assertEquals("p-100", created.getId());
    assertTrue(repository.existsById("p-100"));
    assertEquals(1, repository.count());

    Product loaded = repository.findById("p-100").orElseThrow();
    assertEquals("Keyboard", loaded.getName());

    loaded.setName("Mechanical Keyboard");
    repository.save(loaded);

    Product updated = repository.findById("p-100").orElseThrow();
    assertEquals("Mechanical Keyboard", updated.getName());
    assertEquals(1, repository.count());

    repository.deleteById("p-100");

    assertFalse(repository.existsById("p-100"));
    assertTrue(repository.findById("p-100").isEmpty());
    assertEquals(0, repository.count());
}
```

Test này kiểm tra:

1. Entity có ID được ghi vào keyspace.
2. `existsById` và `findById` nhìn thấy entity vừa lưu.
3. `save` với ID hiện có cập nhật dữ liệu.
4. Cập nhật không tạo thêm một entry thứ hai.
5. `deleteById` loại entity khỏi keyspace.

Với Map adapter, test nên đọc lại qua repository sau mỗi thao tác. Chỉ kiểm tra object đầu vào có giá trị đúng chưa chứng minh adapter đã lưu đúng dữ liệu.

## 5. Kiểm tra ID được sinh khi chưa có giá trị

Khi entity có property `@Id` nhưng ID đang `null`, quy tắc phát hiện trạng thái mặc định của Spring Data xem entity là mới. `SimpleKeyValueRepository.save` đi theo nhánh insert; `KeyValueTemplate.insert(entity)` có thể sinh ID qua `IdentifierGenerator` rồi gán vào property ID.

Test:

```java
@Test
void shouldGenerateIdWhenIdIsMissing() {
    Product candidate = new Product(null, "Mouse");

    Product saved = repository.save(candidate);

    assertNotNull(saved.getId());
    assertFalse(saved.getId().isBlank());
    assertTrue(repository.existsById(saved.getId()));

    Product loaded = repository.findById(saved.getId()).orElseThrow();
    assertEquals("Mouse", loaded.getName());
}
```

Test không nên phụ thuộc vào giá trị ID cụ thể nếu ID do generator sinh. Hãy kiểm tra ID có giá trị, có thể dùng để tìm lại entity và không bị thay đổi ngoài ý muốn. Kiểu ID phải được `IdentifierGenerator` đang cấu hình hỗ trợ; nếu dùng kiểu tùy chỉnh, cần cung cấp generator phù hợp.

Nếu ID được sinh ở tầng ứng dụng thay vì `KeyValueTemplate`, test nên xác minh factory/service tạo ID trước khi gọi repository:

```java
import java.util.UUID;

public Product createProduct(String name) {
    String id = UUID.randomUUID().toString();
    return repository.save(new Product(id, name));
}
```

Khi ID đã được gán, mặc định Spring Data nhận diện entity là không mới dựa trên ID khác `null`. `save` đi theo nhánh update. Với Map adapter, update ghi entity dưới khóa đó; nếu key chưa có, thao tác Map vẫn có thể tạo entry. Nếu adapter khác có semantics update khác, cần kiểm tra contract riêng.

## 6. Kiểm tra ID được gán trước khi save

ID có thể đến từ request, mã nghiệp vụ hoặc một service cấp ID. Test cần chứng minh giá trị ID không bị thay đổi và entity có thể được đọc lại bằng đúng ID:

```java
@Test
void shouldKeepIdAssignedBeforeSave() {
    String assignedId = "sku-2026-0007";
    Product candidate = new Product(assignedId, "Monitor");

    Product saved = repository.save(candidate);

    assertEquals(assignedId, saved.getId());
    assertTrue(repository.existsById(assignedId));
    assertEquals(
            "Monitor",
            repository.findById(assignedId).orElseThrow().getName()
    );
}
```

Với UUID được tạo trước khi lưu, kiểm tra tương tự nhưng không cố định UUID:

```java
import java.util.UUID;

@Test
void shouldPersistApplicationGeneratedUuid() {
    String generatedId = UUID.randomUUID().toString();
    Product saved = repository.save(new Product(generatedId, "Webcam"));

    assertEquals(generatedId, saved.getId());
    assertEquals("Webcam", repository.findById(generatedId)
            .orElseThrow()
            .getName());
}
```

Điểm quan trọng là phân biệt “ID được tạo trước khi save” với “repository xem entity là mới”. Theo chiến lược mặc định dựa trên ID, ID khác `null` khiến entity được xem là đã tồn tại. Nếu cần repository đi theo nhánh insert cho ID tự gán, hãy kiểm tra chiến lược `Persistable.isNew()` hoặc `@Version` mà entity sử dụng. Không viết test giả định mọi ID khác `null` đều kích hoạt insert.

## 7. Kiểm tra khóa trùng trên Map adapter

`save` không phải thao tác create-only. `SimpleKeyValueRepository.save` kiểm tra entity state: entity mới thì gọi `operations.insert`, entity không mới thì gọi `operations.update`. Với Map adapter, thao tác ghi cuối cùng sử dụng `Map.put` cho cặp ID/entity; nếu khóa đã có, giá trị cũ được thay thế và adapter trả lại giá trị trước đó.

Vì vậy, test dưới đây mô tả semantics của Map adapter: lưu entity thứ hai có cùng ID sẽ thay thế entity đầu tiên.

```java
@Test
void shouldReplaceExistingValueWhenSavingSameIdOnMapAdapter() {
    repository.save(new Product("p-duplicate", "First value"));

    repository.save(new Product("p-duplicate", "Second value"));

    assertEquals(1, repository.count());
    Product stored = repository.findById("p-duplicate").orElseThrow();
    assertEquals("Second value", stored.getName());
}
```

Đây là kiểm thử đặc thù cho Map-backed repository. Nó xác nhận rằng keyspace chỉ còn một entry dưới khóa `p-duplicate` và giá trị sau cùng là entity thứ hai. Không dùng test này làm hợp đồng chung cho mọi `KeyValueAdapter`: adapter khác có thể từ chối khóa trùng, ghi đè, hoặc áp dụng semantics riêng.

Nếu nghiệp vụ yêu cầu “không bao giờ ghi đè ID đã tồn tại”, hãy tạo một thao tác create-only và kiểm thử quy tắc đó riêng. Không suy ra ràng buộc duy nhất từ việc entity có `@Id`.

## 8. Kiểm tra quy tắc create-only ở service

Một service có thể từ chối ID đã tồn tại trước khi gọi repository:

```java
public class DuplicateProductIdException extends RuntimeException {

    public DuplicateProductIdException(String id) {
        super("Product ID already exists: " + id);
    }
}
```

```java
public class ProductCreationService {

    private final ProductRepository repository;

    public ProductCreationService(ProductRepository repository) {
        this.repository = repository;
    }

    public Product createOnly(Product product) {
        if (product.getId() == null || product.getId().isBlank()) {
            throw new IllegalArgumentException("Product ID is required");
        }

        if (repository.existsById(product.getId())) {
            throw new DuplicateProductIdException(product.getId());
        }

        return repository.save(product);
    }
}
```

Kiểm thử quy tắc tuần tự:

```java
@Test
void createOnlyShouldRejectAnExistingId() {
    repository.save(new Product("p-200", "Original"));
    ProductCreationService service = new ProductCreationService(repository);

    assertThrows(
            DuplicateProductIdException.class,
            () -> service.createOnly(new Product("p-200", "Replacement"))
    );

    assertEquals(
            "Original",
            repository.findById("p-200").orElseThrow().getName()
    );
}
```

Test này chứng minh quy tắc create-only ở service trong một luồng thực thi tuần tự. Nó không chứng minh an toàn khi hai request đồng thời cùng vượt qua `existsById`. Với yêu cầu chống trùng dưới tải đồng thời, cần unique constraint hoặc thao tác insert-if-absent nguyên tử tại store/adapter; Map repository mặc định không tự cung cấp ràng buộc unique chỉ từ `@Id`.

## 9. Kiểm tra Persistable khi ID được gán thủ công

Nếu entity tự quản lý trạng thái mới bằng `Persistable`, test cần xác minh cả ID và cờ `isNew`:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Transient;
import org.springframework.data.domain.Persistable;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("manual-products")
public class ManualProduct implements Persistable<String> {

    @Id
    private String id;

    private String name;

    @Transient
    private boolean newEntity;

    protected ManualProduct() {
        this.newEntity = false;
    }

    public ManualProduct(String id, String name) {
        this.id = id;
        this.name = name;
        this.newEntity = true;
    }

    @Override
    public String getId() {
        return id;
    }

    @Override
    public boolean isNew() {
        return newEntity;
    }

    public void markPersisted() {
        this.newEntity = false;
    }

    public String getName() {
        return name;
    }
}
```

Repository dành cho entity này (đặt cùng package được `basePackageClasses` trong cấu hình test quét):

```java
public interface ManualProductRepository
        extends CrudRepository<ManualProduct, String> {
}
```

Test tạo entity với ID đã có nhưng vẫn báo trạng thái mới:

```java
@Test
void shouldRespectPersistableNewStateForAssignedId() {
    ManualProduct candidate = new ManualProduct("manual-01", "Keyboard");

    assertTrue(candidate.isNew());

    ManualProduct saved = manualProductRepository.save(candidate);
    saved.markPersisted();

    assertFalse(saved.isNew());
    assertEquals("manual-01", saved.getId());
    assertTrue(manualProductRepository.existsById("manual-01"));
}
```

`Persistable` khiến Spring Data dùng `isNew()` thay vì chỉ nhìn ID. `@Transient` đánh dấu cờ trạng thái không phải property dữ liệu cần ánh xạ. Ứng dụng phải chuyển cờ sang `false` sau khi lưu thành công và bảo đảm entity được đọc lại có trạng thái đã tồn tại. Với Map adapter lưu object trực tiếp, cờ vẫn nằm trên cùng object instance; do đó cần chủ động cập nhật cờ sau khi save.

Nếu đưa `ManualProduct` vào test suite, khai báo `ManualProductRepository` riêng và bảo đảm `deleteAll()` của repository đó được gọi trước mỗi test. Không dùng cùng một repository interface với entity type khác.

## 10. Kiểm tra delete, count và dữ liệu không tồn tại

Ngoài CRUD chính, nên có test cho các trường hợp biên:

```java
@Test
void shouldHandleMissingIdAndDeleteIdempotently() {
    assertTrue(repository.findById("missing").isEmpty());
    assertFalse(repository.existsById("missing"));

    repository.deleteById("missing");
    assertEquals(0, repository.count());

    repository.save(new Product("p-300", "Mouse"));
    repository.deleteById("p-300");
    repository.deleteById("p-300");

    assertFalse(repository.existsById("p-300"));
    assertEquals(0, repository.count());
}
```

Với `CrudRepository`, `findById` trả về `Optional.empty()` khi không tìm thấy. `deleteById` có kiểu trả về `void`; test nên xác minh trạng thái sau thao tác thay vì mong đợi một boolean cho biết có xóa được hay không. Nếu adapter tùy biến có semantics khác khi xóa ID không tồn tại, hãy ghi rõ và kiểm thử theo contract của adapter đó.

## 11. Kiểm tra KeyValueTemplate trực tiếp

Repository integration test xác minh đường proxy và CRUD abstraction. Khi cần tách lỗi repository khỏi lỗi template/adapter, có thể inject `KeyValueOperations` hoặc `KeyValueTemplate` và kiểm tra cùng entity:

```java
@Autowired
private KeyValueOperations operations;

@Test
void shouldInsertAndFindThroughKeyValueOperations() {
    Product inserted = operations.insert(
            "template-01",
            new Product("template-01", "Webcam")
    );

    assertEquals("template-01", inserted.getId());
    assertEquals(
            "Webcam",
            operations.findById("template-01", Product.class)
                    .orElseThrow()
                    .getName()
    );
}
```

`KeyValueOperations.insert(id, entity)` cho phép truyền ID tường minh. Nếu kiểm tra cơ chế sinh ID của template, dùng overload `insert(entity)` với entity có property ID chưa được gán; API này yêu cầu một property ID để gán giá trị do `IdentifierGenerator` cung cấp. Kiểu ID phải phù hợp với generator đã cấu hình.

Không dùng đồng thời `operations` và repository để kiểm tra hai store khác nhau. Cả hai cần trỏ tới cùng `KeyValueTemplate`/adapter nếu muốn kết quả ghi từ một đường đọc được từ đường còn lại.

## 12. Unit test service với repository mock

Integration test phía trên xác minh adapter. Unit test service nên tập trung vào quyết định nghiệp vụ và không lặp lại toàn bộ hành vi Map adapter.

Ví dụ với Mockito:

```java
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.InjectMocks;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class ProductCreationServiceUnitTest {

    @Mock
    ProductRepository repository;

    @InjectMocks
    ProductCreationService service;

    @Test
    void shouldRejectDuplicateIdBeforeSaving() {
        Product duplicate = new Product("p-400", "Mouse");
        when(repository.existsById("p-400")).thenReturn(true);

        assertThrows(
                DuplicateProductIdException.class,
                () -> service.createOnly(duplicate)
        );

        verify(repository).existsById("p-400");
        verify(repository, never()).save(any());
    }
}
```

Unit test này nhanh và tập trung vào nhánh xử lý duplicate. Integration test vẫn cần để xác minh hành vi ghi trùng thực tế của Map adapter. Không dùng kết quả mock để khẳng định adapter ném `DuplicateKeyException` hoặc từ chối overwrite.

## 13. Các lỗi thường gặp trong test

**Không dọn dữ liệu giữa các test.** Map store sống cùng ApplicationContext; dữ liệu từ test trước có thể làm `count` hoặc kiểm tra ID trùng thất bại. Dọn đúng keyspace trong `@BeforeEach` hoặc tạo store riêng.

**Dùng ID cố định nhưng quên cleanup.** Test chạy riêng có thể pass, cả suite lại fail do ID đã tồn tại. Giữ ID cố định cùng cleanup hoặc tạo ID riêng cho từng test.

**Giả định ID có sẵn đồng nghĩa entity mới.** Mặc định Spring Data kiểm tra ID; ID khác `null` thường làm entity được xem là đã tồn tại. Nếu dùng `Persistable` hoặc `@Version`, test cần phản ánh chiến lược state detection tương ứng.

**Mong đợi save luôn báo lỗi khi trùng ID.** `save` không phải create-only. Map adapter có thể thay giá trị hiện tại dưới cùng khóa. Test duplicate phải phản ánh semantics Map hoặc quy tắc create-only của service.

**Chỉ assert object trả về.** Hãy đọc lại entity bằng `findById` để xác minh dữ liệu thật sự nằm trong adapter.

**Dùng transaction rollback để dọn Map store.** Không giả định Map adapter có transaction semantics như JPA. Dọn dữ liệu tường minh hoặc tạo store mới.

**Chạy song song test dùng chung ApplicationContext.** `deleteAll()` có thể xóa dữ liệu test khác. Dùng context/store riêng hoặc tránh chia sẻ mutable keyspace khi parallel execution.

**Dùng test Map để khẳng định adapter khác cũng giống vậy.** Hành vi duplicate, ID generation, update và delete phụ thuộc adapter. Viết adapter contract test trên đúng implementation sẽ triển khai.

## 14. Quy trình xây dựng test suite

Khi bắt đầu kiểm thử repository, hãy làm theo trình tự:

1. Khai báo entity có `@Id` và keyspace ổn định.
2. Tạo repository interface tối thiểu kế thừa `CrudRepository` hoặc `KeyValueRepository`.
3. Khởi tạo Spring Test context với `@EnableMapRepositories`.
4. Dọn keyspace trước mỗi test và không chia sẻ Map mutable giữa test chạy song song.
5. Kiểm tra CRUD bằng cách đọc lại sau save, update và delete.
6. Kiểm tra ID null để xác minh ID generator hoặc cơ chế sinh ID đã cấu hình.
7. Kiểm tra ID được tạo ở ứng dụng hoặc được gán bởi caller trước khi save.
8. Kiểm tra hai lần save cùng ID và xác nhận semantics cụ thể của Map adapter.
9. Nếu nghiệp vụ yêu cầu create-only, kiểm tra service từ chối ID trùng; đánh giá riêng yêu cầu đồng thời.
10. Nếu entity triển khai `Persistable` hoặc `@Version`, kiểm tra state detection và vòng đời version.
11. Chạy adapter contract test khi thay Map bằng adapter khác.

## 15. Tài liệu tham chiếu

- [Spring Data KeyValue: Map Repositories](https://docs.spring.io/spring-data/keyvalue/reference/keyvalue/repository/map-repositories.html)
- [Javadoc: SimpleKeyValueRepository](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/repository/support/SimpleKeyValueRepository.html)
- [Javadoc: KeyValueTemplate](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/KeyValueTemplate.html)
- [Javadoc: MapKeyValueAdapter](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/map/MapKeyValueAdapter.html)
- [Spring Data Commons: Entity State Detection](https://docs.spring.io/spring-data/keyvalue/reference/repositories/core-concepts.html#repositories.entity-state-detection-strategies)

Một test suite hữu ích phải xác minh dữ liệu sau mỗi thao tác và mô tả đúng semantics của adapter. Với Map repositories, test CRUD, ID tự sinh, ID gán trước và khóa trùng giúp phát hiện sớm lỗi state detection hoặc ghi đè ngoài ý muốn; unit test service bổ sung bảo vệ quy tắc create-only mà ứng dụng đặt ra.
