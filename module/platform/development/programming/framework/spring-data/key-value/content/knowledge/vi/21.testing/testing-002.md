# Kiểm thử tích hợp với Spring Context và MapKeyValueAdapter thật

Kiểm thử tích hợp Spring Data KeyValue cần xác minh cả quá trình khởi tạo Spring lẫn hành vi lưu trữ. Một bài test chỉ gọi repository mock không kiểm tra được repository proxy, cấu hình keyspace, KeyValueTemplate hoặc adapter. Với **Spring Context** và **MapKeyValueAdapter thật**, test có thể xác nhận Spring phát hiện repository, inject đúng bean, lưu entity vào Map trong bộ nhớ và đọc lại dữ liệu qua API repository.

MapKeyValueAdapter phù hợp cho bài kiểm thử vì không cần cài đặt database riêng. Dữ liệu của adapter chỉ tồn tại trong bộ nhớ của context/tiến trình, vì vậy test cần tự cô lập dữ liệu và không được dựa vào transaction rollback để dọn Map.

## Mục tiêu

Sau bài học, bạn có thể:

- Phân biệt unit test với integration test dùng Spring Context.
- Cấu hình Map repositories để Spring tạo repository proxy.
- Xác nhận test đang dùng MapKeyValueAdapter thật thay vì mock.
- Kiểm tra CRUD qua repository và truy vấn qua KeyValueTemplate.
- Kiểm tra derived query trên dữ liệu đã lưu trong Map.
- Quản lý dữ liệu test để các test không phụ thuộc thứ tự chạy.
- Hiểu giới hạn của MapKeyValueAdapter về persistence, transaction và concurrency.
- Chọn giữa `@SpringJUnitConfig` và `@SpringBootTest` theo phạm vi test.

## 1. Integration test cần kiểm tra điều gì?

Một integration test cho Spring Data KeyValue nên xác minh các thành phần thực sự kết nối được với nhau:

1. Spring Context khởi tạo thành công.
2. Repository interface được scan và tạo thành proxy bean.
3. Repository sử dụng KeyValueTemplate được cấu hình cho Map store.
4. KeyValueTemplate gọi MapKeyValueAdapter thật.
5. Metadata entity xác định đúng keyspace và ID.
6. Dữ liệu ghi vào Map có thể được đọc, truy vấn và xóa.
7. Derived query trả về đúng entity theo điều kiện.

Luồng kiểm thử:

~~~mermaid
flowchart TD
    A["JUnit test"] --> B["Spring TestContext"]
    B --> C["ApplicationContext"]
    C --> D["Repository proxy"]
    D --> E["KeyValueTemplate"]
    E --> F["MapKeyValueAdapter thật"]
    F --> G["Map trong bộ nhớ"]
    G --> H["Kết quả kiểm thử"]
~~~

Nếu thay adapter bằng Mockito mock, test chỉ xác minh cách các lớp gọi nhau theo hành vi đã định nghĩa trong mock. Nó không chứng minh MapKeyValueAdapter hoạt động đúng. Vì vậy, integration test này cần để Spring tạo và sử dụng adapter thật.

## 2. Chuẩn bị dependency kiểm thử

Dự án cần các thành phần tương ứng với phiên bản Spring Data đang dùng:

| Thành phần | Mục đích |
|---|---|
| Spring Data KeyValue và Map repositories | KeyValueTemplate, MapKeyValueAdapter, repository infrastructure |
| Spring Test | Tạo và quản lý Spring TestContext |
| JUnit Jupiter | Chạy test và assertion |
| Spring Boot Test (nếu dự án dùng Boot) | Cung cấp `@SpringBootTest` và tiện ích kiểm thử Boot |

Không trộn các phiên bản Spring Data khác nhau. Hãy để Spring Boot dependency management hoặc Spring Data BOM quản lý phiên bản đồng bộ. Nếu dự án không dùng Spring Boot, khai báo phiên bản tương thích của Spring Data và Spring Test theo dependency management hiện tại.

## 3. Khai báo entity và repository

Ví dụ dùng entity Product có keyspace tường minh:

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

    public void setId(String id) {
        this.id = id;
    }

    public String getName() {
        return name;
    }

    public void setName(String name) {
        this.name = name;
    }

    public String getStatus() {
        return status;
    }

    public void setStatus(String status) {
        this.status = status;
    }
}
~~~

`@KeySpace("products")` xác định vùng dữ liệu của entity; `@Id` đánh dấu thuộc tính định danh. Trong MapKeyValueAdapter, địa chỉ của một entity là cặp keyspace và ID.

Repository:

~~~java
import java.util.List;

import org.springframework.data.repository.CrudRepository;

public interface ProductRepository
        extends CrudRepository<Product, String> {

    List<Product> findByStatus(String status);
}
~~~

Repository có CRUD từ CrudRepository và một derived query để kiểm tra truy vấn theo thuộc tính. Query method cụ thể cần được QueryCreator/QueryEngine của phiên bản đang dùng hỗ trợ.

## 4. Cấu hình Spring Context với Map repositories

Với test không cần khởi động toàn bộ ứng dụng, dùng một cấu hình Spring nhỏ:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.map.repository.config.EnableMapRepositories;

@Configuration
@EnableMapRepositories(basePackageClasses = ProductRepository.class)
public class MapRepositoryTestConfiguration {
}
~~~

`@EnableMapRepositories` kích hoạt repository scanning cho Map store. Infrastructure của Map repositories thiết lập MapKeyValueAdapter và KeyValueTemplate mặc định nếu ứng dụng không cung cấp cấu hình thay thế.

Dùng `basePackageClasses` để chỉ định package chứa ProductRepository. Cách này tránh ghi cứng tên package thành chuỗi và giúp refactor package an toàn hơn.

Nếu repository được đặt ở package khác, hãy chỉ định package phù hợp hoặc thêm marker class trong package cần scan.

## 5. Tạo integration test bằng @SpringJUnitConfig

`@SpringJUnitConfig` kết hợp Spring TestContext với JUnit Jupiter. Annotation này nạp cấu hình Spring đã chỉ định, tạo ApplicationContext và inject các bean vào test.

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.List;
import java.util.Optional;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.data.keyvalue.core.KeyValueAdapter;
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.data.map.MapKeyValueAdapter;
import org.springframework.test.context.junit.jupiter.SpringJUnitConfig;

@SpringJUnitConfig(MapRepositoryTestConfiguration.class)
class ProductRepositoryIntegrationTest {

    @Autowired
    private ProductRepository products;

    @Autowired
    private KeyValueAdapter adapter;

    @Autowired
    private KeyValueOperations operations;

    @AfterEach
    void cleanUp() {
        products.deleteAll();
    }

    @Test
    void contextUsesRealMapKeyValueAdapter() {
        assertNotNull(adapter);
        assertTrue(adapter instanceof MapKeyValueAdapter);
    }

    @Test
    void savesAndLoadsProductThroughRepository() {
        Product product =
            new Product("P-100", "Keyboard", "ACTIVE");

        products.save(product);

        Optional<Product> result = products.findById("P-100");

        assertTrue(result.isPresent());
        assertEquals("Keyboard", result.orElseThrow().getName());
        assertEquals("ACTIVE", result.orElseThrow().getStatus());
    }

    @Test
    void findsProductsByDerivedQuery() {
        products.save(new Product("P-101", "Keyboard", "ACTIVE"));
        products.save(new Product("P-102", "Mouse", "INACTIVE"));
        products.save(new Product("P-103", "Headset", "ACTIVE"));

        List<Product> activeProducts = products.findByStatus("ACTIVE");

        assertEquals(2, activeProducts.size());
    }

    @Test
    void deletesProductThroughRepository() {
        products.save(new Product("P-104", "Webcam", "ACTIVE"));

        products.deleteById("P-104");

        assertTrue(products.findById("P-104").isEmpty());
    }
}
~~~

Các test minh họa năm điều:

- Spring Context inject được repository và adapter.
- Bean adapter thực tế là MapKeyValueAdapter.
- Repository ghi và đọc được entity.
- Derived query lọc được các entity đã lưu trong Map.
- Repository xóa được entity theo ID.

Nếu test không khởi tạo được context, hãy xem nguyên nhân ở bước scan repository, bean KeyValueTemplate, dependency version và cấu hình query creator trước khi kiểm tra assertion.

## 6. Kiểm tra trực tiếp KeyValueOperations trong cùng Context

Ngoài repository, có thể inject `KeyValueOperations` để kiểm tra template và adapter ở mức API KeyValue:

~~~java
@Test
void readsEntityThroughKeyValueOperations() {
    Product product =
        new Product("P-200", "Monitor", "ACTIVE");

    operations.insert(product);

    Product loaded = operations.findById("P-200", Product.class)
        .orElseThrow();

    assertEquals("Monitor", loaded.getName());
}
~~~

Test này kiểm tra đường đi qua KeyValueOperations/KeyValueTemplate mà không cần đi qua repository proxy. Nó hữu ích khi cần xác định lỗi nằm ở repository configuration hay ở tầng template/adapter.

Không cần viết lại mọi test CRUD qua cả hai API. Chỉ thêm test trực tiếp cho các hành vi KeyValue quan trọng mà repository không thể thể hiện rõ.

## 7. Kiểm tra keyspace và ID

Với entity có `@KeySpace("products")` và `@Id = "P-100"`, dữ liệu được định vị trong keyspace products bằng ID P-100.

Có thể kiểm tra rằng cùng một ID ở keyspace khác không xung đột bằng cách tạo một entity type khác với keyspace riêng. Ví dụ:

~~~java
@KeySpace("customers")
public class Customer {

    @Id
    private String id;

    private String name;

    protected Customer() {
    }

    public Customer(String id, String name) {
        this.id = id;
        this.name = name;
    }

    public String getId() {
        return id;
    }

    public String getName() {
        return name;
    }
}
~~~

Khi Product và Customer cùng dùng ID P-100, hai địa chỉ logic là:

| Entity | Keyspace | ID |
|---|---|---|
| Product | products | P-100 |
| Customer | customers | P-100 |

Đây là hai entry khác nhau vì keyspace là một phần của địa chỉ. Nếu muốn kiểm thử tình huống này qua repository, hãy khai báo CustomerRepository và bảo đảm package scan bao gồm cả hai repository.

## 8. Dọn dữ liệu và cô lập test

MapKeyValueAdapter giữ dữ liệu trong bộ nhớ. Khi Spring TestContext tái sử dụng ApplicationContext giữa nhiều phương thức test, các phương thức đó có thể dùng chung một adapter và một Map.

Có ba cách phổ biến để giữ test độc lập:

**Dọn dữ liệu sau mỗi test**

~~~java
@AfterEach
void cleanUp() {
    products.deleteAll();
}
~~~

Đây là lựa chọn đơn giản khi một repository chỉ quản lý một keyspace và test chạy tuần tự.

**Dùng ID riêng cho từng test**

Dùng ID có tiền tố hoặc UUID để tránh trùng với dữ liệu do test khác tạo ra. Cách này hữu ích khi test cần giữ dữ liệu của nhiều entity hoặc nhiều repository.

**Tạo Context mới khi cần**

Có thể dùng `@DirtiesContext` khi test làm thay đổi cấu hình hoặc trạng thái context đến mức không thể dọn bằng API thông thường. Annotation này khiến Spring đóng và tạo lại context; không nên dùng sau mọi test nếu việc dọn dữ liệu đơn giản đã đủ.

### Không dựa vào thứ tự chạy

JUnit không bảo đảm thứ tự test method theo cách ứng dụng nên phụ thuộc. Mỗi test cần tự tạo dữ liệu nó sử dụng và dọn dữ liệu của mình. Không viết test kiểu “test B chỉ chạy đúng nếu test A đã insert trước”.

Nếu bật chạy song song, các test cùng context có thể cùng truy cập Map. Khi một test gọi `deleteAll()`, nó có thể xóa dữ liệu test khác đang dùng. Hãy dùng store/context riêng, khóa đồng bộ phù hợp hoặc tắt parallel execution cho nhóm test dùng chung trạng thái.

## 9. MapKeyValueAdapter không phải database bền vững

MapKeyValueAdapter lưu dữ liệu trong bộ nhớ tiến trình. Vì vậy:

- Dữ liệu không tự tồn tại sau khi JVM dừng.
- Context mới có thể tạo adapter mới với Map trống.
- Nhiều application context hoặc tiến trình không tự chia sẻ cùng một Map.
- Không có persistence, replication hay backup như một database bền vững.
- Kết quả test chỉ xác nhận hành vi trong adapter Map của context đang chạy.

Không dùng integration test với MapKeyValueAdapter để kết luận adapter production có cùng transaction, durability, locking, index hoặc query performance.

Map adapter phù hợp để kiểm tra mapping, repository wiring và logic KeyValue cơ bản. Nếu ứng dụng triển khai trên một storage adapter khác, cần có integration test riêng với backend đó.

## 10. Transaction và rollback trong test

Không nên giả định `@Transactional` sẽ tự rollback các thao tác trên MapKeyValueAdapter. Việc rollback chỉ có tác dụng khi thao tác lưu trữ tham gia vào transaction manager và resource được hỗ trợ tương ứng.

MapKeyValueAdapter thông thường giữ dữ liệu trong Map; việc thêm `@Transactional` vào test không tự khôi phục Map về trạng thái trước test. Hãy dọn dữ liệu bằng repository hoặc dùng một context/adapter mới.

Nếu storage adapter thực tế có transaction support, kiểm thử transaction behavior riêng với transaction manager và adapter đó.

## 11. Dùng @SpringBootTest khi nào?

Nếu cần xác minh toàn bộ cấu hình của ứng dụng Spring Boot, dùng `@SpringBootTest`:

~~~java
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class ProductRepositoryApplicationIntegrationTest {

    @Autowired
    private ProductRepository products;

    @Test
    void applicationContextCreatesRepository() {
        assertNotNull(products);
    }
}
~~~

`@SpringBootTest` nạp ApplicationContext theo cấu hình ứng dụng, thường rộng hơn cấu hình test chỉ có `@SpringJUnitConfig`.

| Annotation | Phạm vi | Phù hợp khi |
|---|---|---|
| `@SpringJUnitConfig` | Context test được chỉ định rõ | Kiểm tra Map repositories với cấu hình nhỏ |
| `@SpringBootTest` | Context ứng dụng Spring Boot | Kiểm tra repository trong cấu hình thực tế của ứng dụng |

Không cần dùng `@SpringBootTest` chỉ để chứng minh MapKeyValueAdapter hoạt động. Chọn context nhỏ giúp test chạy nhanh và làm rõ những bean thực sự tham gia.

## 12. Kiểm tra lỗi và tình huống biên

Ngoài luồng thành công, nên kiểm tra các trường hợp quan trọng:

| Tình huống | Điều cần xác minh |
|---|---|
| ID không tồn tại | `findById` trả Optional rỗng |
| Xóa ID không tồn tại | Hành vi phù hợp với hợp đồng repository |
| Chèn trùng ID | `insert` qua KeyValueOperations báo DuplicateKeyException |
| Cùng ID, khác keyspace | Hai entity không ghi đè nhau |
| Query không khớp | Trả danh sách rỗng |
| Query có nhiều kết quả | Tập kết quả đúng điều kiện |
| Dọn dữ liệu | `deleteAll` không để lại entry cho test sau |
| Context mới | Map adapter mới không tự có dữ liệu của context cũ |

Ví dụ kiểm tra chèn trùng:

~~~java
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.springframework.dao.DuplicateKeyException;

@Test
void insertWithExistingKeyThrowsDuplicateKeyException() {
    operations.insert(new Product("P-300", "Keyboard", "ACTIVE"));

    assertThrows(
        DuplicateKeyException.class,
        () -> operations.insert(
            new Product("P-300", "Another keyboard", "ACTIVE")
        )
    );
}
~~~

Lưu ý: test này kiểm tra semantics của thao tác `insert`. Repository `save` có thể chọn update tùy cơ chế xác định entity mới, vì vậy không dùng `save` để chứng minh hành vi từ chối key trùng.

## 13. Những lỗi thường gặp

**Chỉ mock repository trong integration test.** Mock không kiểm tra repository proxy, Spring Context hoặc MapKeyValueAdapter. Dùng adapter thật cho bài test tích hợp.

**Repository không được scan.** Kiểm tra package chứa repository và cấu hình `@EnableMapRepositories`.

**Test inject nhầm adapter.** Kiểm tra bean thực tế là MapKeyValueAdapter; tránh khai báo mock hoặc custom adapter trong context test này.

**Dùng query method không được hỗ trợ.** Kiểm tra QueryCreator, QueryEngine và phiên bản Spring Data đang dùng. Bắt đầu bằng điều kiện đơn giản như equality.

**Dữ liệu rò rỉ giữa các test.** Dọn keyspace sau test hoặc dùng ID riêng; không dựa vào thứ tự thực thi.

**Dựa vào @Transactional để rollback Map.** MapKeyValueAdapter không tự tham gia transaction chỉ vì test có annotation này.

**Cho rằng Map có durability.** Dữ liệu biến mất khi tiến trình/context tương ứng kết thúc.

**Dùng @DirtiesContext quá nhiều.** Tạo lại context có chi phí; chỉ dùng khi cần reset trạng thái hoặc cấu hình toàn context.

**Đếm toàn bộ dữ liệu dùng chung.** Test có thể bị ảnh hưởng bởi entry của test khác. Dùng ID riêng và assertion trên tập kết quả xác định.

## 14. Tự kiểm tra

1. Vì sao integration test cần Spring Context thay vì chỉ tạo repository mock?
2. `@EnableMapRepositories` đảm nhiệm việc gì?
3. Làm thế nào xác nhận test đang dùng MapKeyValueAdapter thật?
4. Vì sao cần `@AfterEach` hoặc một chiến lược cô lập dữ liệu?
5. `@SpringJUnitConfig` khác `@SpringBootTest` ở phạm vi nào?
6. Vì sao không nên mặc định `@Transactional` sẽ rollback dữ liệu Map?
7. MapKeyValueAdapter có bảo đảm dữ liệu tồn tại sau khi JVM dừng không?
8. Vì sao cần test riêng với adapter production nếu ứng dụng dùng một storage khác?

**Gợi ý trả lời:** Spring Context tạo repository proxy và inject template/adapter thật; EnableMapRepositories scan repository và cấu hình Map infrastructure; inject KeyValueAdapter rồi xác nhận instance là MapKeyValueAdapter; context có thể được tái sử dụng nên cần dọn Map; SpringJUnitConfig nạp cấu hình test cụ thể còn SpringBootTest nạp context ứng dụng; Map adapter không tự tham gia transaction; dữ liệu chỉ ở bộ nhớ; adapter production có semantics transaction, query, durability và concurrency riêng.

## Kết luận

Integration test với Spring Context và MapKeyValueAdapter thật xác minh được repository scanning, bean wiring, metadata entity và hành vi KeyValue trong bộ nhớ. Hãy dùng cấu hình test nhỏ với `@SpringJUnitConfig` khi chỉ cần kiểm tra Map repositories, hoặc `@SpringBootTest` khi cần kiểm tra toàn bộ ứng dụng. Dọn dữ liệu rõ ràng giữa các test, không dựa vào transaction rollback và luôn nhớ MapKeyValueAdapter không cung cấp durability như một storage bền vững.

