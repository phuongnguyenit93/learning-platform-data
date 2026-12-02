# Kiểm thử đơn vị tầng dịch vụ và giới hạn của repository giả lập

Khi kiểm thử ứng dụng Spring Data KeyValue, cần tách hai câu hỏi: service có thực hiện đúng quy tắc nghiệp vụ hay không, và repository/adapter có lưu trữ, truy vấn dữ liệu đúng hay không. Unit test tầng service thường dùng repository mock để cô lập logic nghiệp vụ. Cách này nhanh và tập trung, nhưng mock không chạy implementation thật của Spring Data, không kiểm tra mapping entity và cũng không chứng minh `MapKeyValueAdapter` hoạt động đúng.

Để kiểm tra đầy đủ, hãy kết hợp unit test dùng mock với integration test khởi tạo repository thật trên Map adapter. Unit test kiểm tra quyết định của service và các lời gọi repository; integration test kiểm tra repository proxy, keyspace, ID, derived query và hành vi lưu trữ thực tế. Với Map trong bộ nhớ, test còn phải tự quản lý dữ liệu giữa các lần chạy vì `@Transactional` không tự rollback thay đổi của Map.

## 1. Phân chia phạm vi kiểm thử

Mỗi tầng trả lời một nhóm câu hỏi khác nhau:

| Phạm vi | Thành phần thật | Thành phần có thể giả lập | Điều cần xác minh |
|---|---|---|---|
| Unit test service | Service và logic nghiệp vụ | Repository, clock hoặc collaborator bên ngoài | Điều kiện nghiệp vụ, kết quả, exception và lời gọi repository. |
| Repository integration test | Repository proxy, mapping, KeyValueTemplate và Map adapter | Dịch vụ bên ngoài không liên quan | `@Id`, keyspace, CRUD, derived query và semantics của adapter. |
| Application integration test | Nhiều bean trong ApplicationContext | Hệ thống bên ngoài nếu cần | Wiring, cấu hình, event, transaction boundary và luồng giữa các tầng. |

Không cần khởi động toàn bộ Spring context cho mọi unit test service. Ngược lại, không nên dùng mock repository để kết luận rằng derived query hoặc adapter đã hoạt động chính xác.

## 2. Ví dụ service cần kiểm thử

Giả sử ứng dụng quản lý số lượng sản phẩm. Service cho phép giữ hàng nếu ID tồn tại, số lượng yêu cầu hợp lệ và kho còn đủ hàng.

Entity:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("products")
public class Product {

    @Id
    private String id;

    private String name;
    private int quantity;
    private String category;

    public Product(String id, String name, int quantity, String category) {
        this.id = id;
        this.name = name;
        this.quantity = quantity;
        this.category = category;
    }

    public String getId() { return id; }
    public String getName() { return name; }
    public int getQuantity() { return quantity; }
    public String getCategory() { return category; }
    public void setQuantity(int quantity) { this.quantity = quantity; }
}
```

Repository:

```java
import java.util.List;
import org.springframework.data.repository.CrudRepository;

public interface ProductRepository extends CrudRepository<Product, String> {

    List<Product> findByCategory(String category);
}
```

Service:

```java
import org.springframework.stereotype.Service;

@Service
public class ProductService {

    private final ProductRepository products;

    public ProductService(ProductRepository products) {
        this.products = products;
    }

    public Product reserve(String id, int amount) {
        if (amount <= 0) {
            throw new IllegalArgumentException("amount must be positive");
        }

        Product product = products.findById(id)
                .orElseThrow(() -> new IllegalArgumentException("Product not found: " + id));

        if (product.getQuantity() < amount) {
            throw new IllegalStateException("Insufficient stock");
        }

        product.setQuantity(product.getQuantity() - amount);
        products.save(product);
        return product;
    }
}
```

Service này có ba nhánh cần kiểm thử: số lượng yêu cầu không hợp lệ, không tìm thấy sản phẩm và tồn kho không đủ. Với trường hợp hợp lệ, service giảm số lượng và yêu cầu repository lưu entity đã thay đổi.

## 3. Tạo unit test bằng Mockito

Unit test không cần ApplicationContext. Mockito tạo repository giả để service nhận dependency qua constructor:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import java.util.Optional;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.InjectMocks;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class ProductServiceTest {

    @Mock
    private ProductRepository products;

    @InjectMocks
    private ProductService service;

    @Test
    void reserveDecreasesQuantityAndSavesProduct() {
        Product product = new Product("p-1", "Coffee", 10, "DRINK");
        when(products.findById("p-1")).thenReturn(Optional.of(product));

        Product result = service.reserve("p-1", 3);

        assertEquals(7, result.getQuantity());
        verify(products).findById("p-1");
        verify(products).save(product);
    }

    @Test
    void reserveRejectsNonPositiveAmountBeforeRepositoryAccess() {
        assertThrows(IllegalArgumentException.class,
                () -> service.reserve("p-1", 0));

        verify(products, never()).findById("p-1");
        verify(products, never()).save(org.mockito.ArgumentMatchers.any(Product.class));
    }

    @Test
    void reserveFailsWhenProductDoesNotExist() {
        when(products.findById("missing")).thenReturn(Optional.empty());

        assertThrows(IllegalArgumentException.class,
                () -> service.reserve("missing", 1));

        verify(products, never()).save(org.mockito.ArgumentMatchers.any(Product.class));
    }

    @Test
    void reserveDoesNotSaveWhenStockIsInsufficient() {
        Product product = new Product("p-1", "Coffee", 2, "DRINK");
        when(products.findById("p-1")).thenReturn(Optional.of(product));

        assertThrows(IllegalStateException.class,
                () -> service.reserve("p-1", 3));

        verify(products, never()).save(org.mockito.ArgumentMatchers.any(Product.class));
        assertEquals(2, product.getQuantity());
    }
}
```

`@ExtendWith(MockitoExtension.class)` khởi tạo Mockito cho JUnit 5. `@Mock` tạo repository giả, còn `@InjectMocks` tạo service và inject mock vào constructor hoặc field phù hợp.

Các test kiểm tra kết quả nghiệp vụ, exception và những tương tác quan trọng với repository. Không cần verify mọi lời gọi nội bộ; chỉ xác nhận những tương tác có ý nghĩa đối với hợp đồng service, ví dụ không lưu khi tồn kho không đủ.

## 4. Stub và verify đúng cách

Mock không tự có dữ liệu. Test phải khai báo hành vi mà service cần:

```java
when(products.findById("p-1"))
        .thenReturn(Optional.of(product));
```

Sau khi gọi service, dùng `verify` để xác nhận tương tác:

```java
verify(products).save(product);
verify(products, never()).deleteById("p-1");
```

Nếu cần kiểm tra đối tượng được truyền vào repository, có thể dùng `ArgumentCaptor`:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.verify;

import org.mockito.ArgumentCaptor;

ArgumentCaptor<Product> captor = ArgumentCaptor.forClass(Product.class);
verify(products).save(captor.capture());
assertEquals(7, captor.getValue().getQuantity());
```

Captor hữu ích khi service tạo entity mới hoặc biến đổi dữ liệu trước khi lưu. Nếu service sửa chính object đã nhận từ mock, hãy nhớ mock đang trả về cùng instance do test tạo; điều đó không mô phỏng đầy đủ việc adapter chuyển đổi hoặc sao chép object.

Đừng phụ thuộc vào giá trị mặc định của mock. Phương thức chưa stub có thể trả về `null`, `false`, `0` hoặc giá trị mặc định theo kiểu trả về. Với `Optional`, collection và các lời gọi có ảnh hưởng tới nhánh nghiệp vụ, hãy stub rõ ràng để test thể hiện dữ liệu đầu vào.

## 5. Repository mock không kiểm tra được điều gì?

Mock một interface repository chỉ tạo một đối tượng giả thực hiện lời gọi theo stub. Nó không chạy repository proxy do Spring Data tạo. Vì vậy, các test service ở trên không chứng minh được:

- `@Id` được nhận diện đúng và kiểu ID của repository khớp entity.
- `@KeySpace` hoặc keyspace resolver chọn đúng namespace.
- `findByCategory` được phân tích và tạo query thành công.
- `existsById`, `count`, `save`, `delete` có semantics đúng với adapter.
- `KeyValueTemplate` truyền đúng ID, entity và keyspace xuống adapter.
- `SpelQueryEngine` đánh giá biểu thức và truy cập property đúng.
- Sort, null handling, nested property hoặc event hoạt động đúng.
- Map adapter giữ reference, xử lý key trùng hoặc truy cập đồng thời theo kỳ vọng.
- Dữ liệu có độ bền qua lần khởi động lại.

Ví dụ, một repository mock vẫn có thể được tạo dù interface khai báo `findByCatgory(...)` sai chính tả. Mockito không yêu cầu Spring Data phân tích tên method. Lỗi `PropertyReferenceException` chỉ có thể được phát hiện khi Spring tạo repository thật và phân tích derived query.

## 6. Integration test với Map repository thật

Để kiểm tra repository, hãy khởi tạo ApplicationContext với `@EnableMapRepositories` và inject repository thật:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.map.repository.config.EnableMapRepositories;

@Configuration
@EnableMapRepositories(basePackageClasses = ProductRepository.class)
class MapRepositoryTestConfiguration {
}
```

Test dùng Spring TestContext:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.List;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.test.context.junit.jupiter.SpringJUnitConfig;

@SpringJUnitConfig(MapRepositoryTestConfiguration.class)
class ProductRepositoryIntegrationTest {

    @Autowired
    private ProductRepository products;

    @BeforeEach
    void cleanStore() {
        products.deleteAll();
    }

    @Test
    void storesAndFindsProductByDerivedQuery() {
        products.save(new Product("p-1", "Coffee", 10, "DRINK"));
        products.save(new Product("p-2", "Tea", 8, "DRINK"));
        products.save(new Product("p-3", "Notebook", 20, "OFFICE"));

        List<Product> drinks = products.findByCategory("DRINK");

        assertEquals(2, drinks.size());
        assertTrue(products.existsById("p-1"));
        assertEquals(3L, products.count());
    }
}
```

`@SpringJUnitConfig` tạo Spring context cho test. `@EnableMapRepositories` đăng ký repository proxy dùng hạ tầng Map. Test trên xác minh repository thật được khởi tạo, derived query `findByCategory` chạy được và các thao tác cơ bản trả kết quả theo dữ liệu đã lưu.

Đặt `ProductRepository` trong package được cấu hình để repository scanning tìm thấy interface. Nếu cấu trúc dự án khác, điều chỉnh `basePackageClasses` hoặc `basePackages` cho đúng. Trong ứng dụng có cấu hình template tùy chỉnh, test phải import cấu hình adapter/template tương ứng thay vì vô tình kiểm tra một store mặc định khác.

## 7. Dọn dữ liệu giữa các test

Map adapter giữ dữ liệu trong bộ nhớ của ApplicationContext. Spring TestContext có thể cache và tái sử dụng context giữa các test class. Vì vậy, dữ liệu từ test trước có thể vẫn còn khi test tiếp theo chạy.

Một cách đơn giản là gọi `repository.deleteAll()` trong `@BeforeEach` hoặc `@AfterEach`. Cách khác là dùng ID duy nhất cho từng test và dọn các entry đã tạo. Chọn chiến lược phù hợp với phạm vi keyspace và cách test chạy song song.

Không dựa vào `@Transactional` trên test để rollback Map repository. `MapKeyValueAdapter` không tham gia transaction manager, nên transaction test không tự khôi phục trạng thái Map sau khi test kết thúc. Nếu test chạy song song trên cùng context, `deleteAll()` cũng có thể xóa dữ liệu test khác; hãy dùng context/store cô lập hoặc điều phối việc chạy test.

## 8. Kiểm thử mapping và keyspace

Repository integration test nên có trường hợp cùng ID xuất hiện ở hai keyspace khác nhau. Ví dụ, `Product` và `Customer` đều có ID `42`, nhưng được ánh xạ vào `products` và `customers`.

Hãy xác minh:

1. Lưu Product và Customer cùng ID.
2. Đọc Product qua Product repository và Customer qua Customer repository.
3. Xóa Product.
4. Xác nhận Customer vẫn tồn tại.

Test này dùng adapter thật để xác nhận phạm vi định danh theo `(keyspace, ID)`. Một repository mock có thể trả về bất kỳ object nào theo stub nên không kiểm tra được tính cô lập keyspace.

Ngoài ra, hãy kiểm tra kiểu ID trong generic repository khớp kiểu thuộc tính `@Id`. Với ID `UUID`, repository cần khai báo `CrudRepository<Entity, UUID>`; không dùng `String` chỉ vì ID được hiển thị dưới dạng chuỗi ở API.

## 9. Kiểm thử service và repository có mục tiêu khác nhau

| Tình huống | Unit test service với mock | Integration test repository thật |
|---|---|---|
| Số lượng đặt hàng không hợp lệ | Phù hợp | Không cần thiết để kiểm tra quy tắc này. |
| Không tìm thấy sản phẩm | Stub `Optional.empty()` và kiểm tra exception | Có thể kiểm tra hành vi `findById` với dữ liệu thiếu. |
| Không đủ tồn kho | Phù hợp để kiểm tra service không gọi save | Có thể kiểm tra persistence sau thao tác hợp lệ. |
| Derived query sai property | Không phát hiện | Phát hiện khi repository được tạo. |
| Sai `@Id` hoặc keyspace | Không phát hiện | Kiểm tra với adapter thật. |
| Keyspace khác nhau dùng cùng ID | Không chứng minh được | Có thể xác minh trực tiếp. |
| Event hoặc query engine | Chỉ test nếu mock collaborator riêng | Cần context và template/adapter thật. |
| Rollback Map | Không kiểm tra được transaction thực tế | Cần test tích hợp đúng transaction setup; Map vẫn không tự rollback. |

Unit test nên chạy nhiều và nhanh để kiểm tra nhánh nghiệp vụ. Integration test nên tập trung vào các hợp đồng persistence có nguy cơ sai do cấu hình hoặc khác biệt adapter.

## 10. Các lỗi thường gặp khi kiểm thử

| Lỗi | Vì sao không tốt | Cách khắc phục |
|---|---|---|
| Dùng mock repository để kết luận query chạy đúng | Mock không tạo repository proxy và không phân tích method name | Thêm integration test với repository thật. |
| Không stub `findById` | Mock trả giá trị mặc định, test có thể đi vào nhánh không mong muốn | Stub rõ `Optional.of` hoặc `Optional.empty`. |
| Verify mọi lời gọi nội bộ | Test phụ thuộc implementation và dễ vỡ khi refactor | Chỉ verify tương tác quan trọng với hợp đồng service. |
| Không dọn Map store | Dữ liệu test cũ làm kết quả phụ thuộc thứ tự chạy | Dùng cleanup hoặc store/context cô lập. |
| Mong `@Transactional` rollback Map | Map adapter không enlist vào transaction | Dọn dữ liệu tường minh hoặc dùng backend transactional khi cần. |
| Chỉ kiểm tra số lượng kết quả | Không xác nhận đúng entity hoặc đúng keyspace | Kiểm tra ID, field và phạm vi keyspace. |
| Dùng chung store cho test chạy song song | Cleanup của test này có thể ảnh hưởng test khác | Cô lập store hoặc tắt chạy song song cho nhóm test dùng chung. |
| Chỉ test service happy path | Bỏ sót validation, missing entity và lỗi nghiệp vụ | Bổ sung test cho từng nhánh quan trọng. |

## 11. Bài tập thực hành và checklist

**Bài 1 — Unit test service:** viết test cho `reserve` với các trường hợp thành công, amount không hợp lệ, không tìm thấy sản phẩm và không đủ tồn kho. Dùng stub và verify phù hợp.

**Bài 2 — ArgumentCaptor:** capture entity được truyền vào `save` và xác nhận số lượng mới đúng sau khi giữ hàng.

**Bài 3 — Repository integration:** khởi tạo `@EnableMapRepositories`, lưu Product và gọi `findByCategory`. Cố ý viết sai tên property để quan sát lỗi khi Spring tạo repository.

**Bài 4 — Keyspace isolation:** tạo hai entity khác loại có cùng ID trong hai keyspace. Xóa một entity và xác nhận entity còn lại không bị ảnh hưởng.

**Bài 5 — Test isolation:** chạy integration test nhiều lần và đổi thứ tự thực thi. Thử bỏ cleanup rồi quan sát dữ liệu tồn dư; khôi phục cleanup và kiểm tra lại.

**Bài 6 — Transaction misconception:** đánh dấu test hoặc service bằng `@Transactional`, ghi dữ liệu vào Map rồi làm test thất bại. Xác minh vì sao Map không được rollback và thiết kế cleanup phù hợp.

- [ ] Tôi phân biệt được unit test service và repository integration test.
- [ ] Tôi dùng Mockito để stub và verify repository dependency.
- [ ] Tôi kiểm tra cả happy path và các nhánh lỗi nghiệp vụ.
- [ ] Tôi hiểu mock repository không chạy derived query hoặc mapping thật.
- [ ] Tôi khởi tạo repository thật để kiểm tra `@Id`, keyspace và query.
- [ ] Tôi dọn dữ liệu Map giữa các test.
- [ ] Tôi không dựa vào `@Transactional` để rollback Map adapter.
- [ ] Tôi cô lập test khi chạy song song hoặc dùng context cache.

Unit test với repository mock giúp kiểm tra service nhanh và rõ, nhưng chỉ xác minh những hành vi mà test đã stub và verify. Để tin cậy vào Spring Data KeyValue, cần thêm integration test với repository proxy và adapter thật nhằm kiểm tra mapping, keyspace, query engine và semantics lưu trữ. Quản lý cleanup rõ ràng là phần bắt buộc khi test dùng Map trong bộ nhớ, vì transaction test không tự hoàn tác dữ liệu của adapter này.
