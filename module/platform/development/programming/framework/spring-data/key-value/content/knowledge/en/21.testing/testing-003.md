# Tạo dữ liệu mẫu và cô lập adapter giữa các phép thử

Kiểm thử Spring Data KeyValue đáng tin cậy cần hai điều: dữ liệu đầu vào phải có thể tái tạo, và mỗi phép thử phải biết rõ adapter đang giữ trạng thái nào. Với Map adapter, dữ liệu được lưu trong bộ nhớ của đối tượng store và có thể tồn tại xuyên suốt nhiều method test nếu Spring TestContext tái sử dụng cùng application context. Vì vậy, một test có thể đọc thấy dữ liệu do test trước để lại nếu không chủ động dọn keyspace hoặc tạo adapter/store mới.

Hãy chuẩn bị fixture với ID xác định, tạo entity mới cho mỗi lần chạy, và chọn chiến lược cô lập phù hợp với loại test. Repository integration test thường dọn đúng keyspace trước mỗi method; adapter contract test có thể tạo một `MapKeyValueAdapter` cùng `KeySpaceStore` mới cho từng test. Cách làm này giúp kết quả không phụ thuộc thứ tự chạy test.

## 1. Vì sao dữ liệu mẫu và isolation quan trọng?

Giả sử một test lưu sản phẩm P-100, còn test tiếp theo cũng dùng ID đó. Nếu cả hai dùng chung Map store, kết quả test sau có thể phụ thuộc vào trạng thái test trước:

~~~text
Test A
  save(P-100)
  assertion PASS
       |
       v
Map store vẫn giữ P-100
       |
       v
Test B
  insert(P-100)
  DuplicateKeyException
~~~

Ngay cả khi test B chỉ truy vấn, dữ liệu cũ cũng có thể làm số lượng kết quả hoặc assertion sai. Một test có thể PASS khi chạy riêng nhưng FAIL khi chạy cùng suite.

Các nguồn gây nhiễm trạng thái thường gặp:

- Một singleton adapter hoặc store được giữ trong Spring application context.
- Spring TestContext cache tái sử dụng context giữa nhiều test class có cùng cấu hình.
- Fixture dùng ID cố định nhưng không xóa dữ liệu trước khi chạy.
- Test dùng static Map, static List hoặc object mutable dùng chung.
- Test chạy song song trên cùng keyspace.
- Test gọi clear() và vô tình xóa dữ liệu của repository khác dùng chung adapter.

Isolation là một phần của thiết kế test. Không nên giả định mỗi method test tự động nhận một Map store mới.

## 2. Tạo fixture với ID xác định

Fixture là dữ liệu được chuẩn bị để một test có thể tập trung vào hành vi cần kiểm tra. Fixture tốt có các đặc điểm:

- Có ID và giá trị rõ ràng, dễ đọc trong assertion.
- Mỗi lần tạo trả về object mới, tránh dùng chung entity mutable.
- Chỉ chứa dữ liệu cần cho kịch bản.
- Có thể tạo lại theo cùng một cách ở mọi lần chạy.
- Không phụ thuộc vào thứ tự test hoặc dữ liệu ngoài môi trường.

Ví dụ entity:

~~~java
package com.example.keyvalue.product;

import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("products")
public class Product {

    @Id
    private String id;

    private String name;
    private String category;
    private boolean active;

    protected Product() {
    }

    public Product(String id, String name, String category, boolean active) {
        this.id = id;
        this.name = name;
        this.category = category;
        this.active = active;
    }

    public String getId() {
        return id;
    }

    public String getName() {
        return name;
    }

    public String getCategory() {
        return category;
    }

    public boolean isActive() {
        return active;
    }
}
~~~

Repository dùng trong test:

~~~java
package com.example.keyvalue.product;

import org.springframework.data.keyvalue.repository.KeyValueRepository;

public interface ProductRepository
        extends KeyValueRepository<Product, String> {
}
~~~

Tạo fixture factory:

~~~java
package com.example.keyvalue.product;

import java.util.List;

public final class ProductFixtures {

    private ProductFixtures() {
    }

    public static Product keyboard() {
        return new Product("P-100", "Keyboard", "accessories", true);
    }

    public static Product mouse() {
        return new Product("P-200", "Mouse", "accessories", true);
    }

    public static Product monitor() {
        return new Product("P-300", "Monitor", "display", false);
    }

    public static List<Product> catalog() {
        return List.of(keyboard(), mouse(), monitor());
    }
}
~~~

catalog() gọi các factory method để tạo entity mới mỗi lần. Không giữ một static final List<Product> chứa các instance mutable rồi dùng chung giữa các test. Nếu test thay đổi một entity trong list đó, test sau có thể nhận trạng thái đã bị biến đổi.

ID cố định giúp assertion dễ hiểu. Với test kiểm tra thứ tự, hãy chọn tên hoặc giá trị khác nhau để kết quả không phụ thuộc vào thứ tự iteration của Map.

## 3. Dọn đúng keyspace trước mỗi repository test

Repository test thường dùng Spring context để xác nhận mapping, repository proxy, query derivation và adapter cùng hoạt động. Spring TestContext có thể cache application context; các singleton bean trong context đó tiếp tục sống giữa các method test.

Với repository cho Product, có thể dọn dữ liệu của keyspace tương ứng qua deleteAll():

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.ArrayList;
import java.util.List;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.data.domain.Sort;
import org.springframework.test.context.junit.jupiter.SpringJUnitConfig;

@SpringJUnitConfig(ProductRepositoryTest.TestConfig.class)
class ProductRepositoryTest {

    @Autowired
    private ProductRepository products;

    @BeforeEach
    void setUp() {
        products.deleteAll();
        products.saveAll(ProductFixtures.catalog());
    }

    @AfterEach
    void cleanUp() {
        products.deleteAll();
    }

    @Test
    void findsProductById() {
        assertThat(products.findById("P-100"))
                .get()
                .extracting(Product::getName)
                .isEqualTo("Keyboard");
    }

    @Test
    void sortsProductsByName() {
        Iterable<Product> sorted = products.findAll(Sort.by("name"));
        List<String> ids = new ArrayList<>();
        sorted.forEach(product -> ids.add(product.getId()));

        assertThat(ids).containsExactly("P-100", "P-300", "P-200");
    }

    @org.springframework.context.annotation.Configuration
    @org.springframework.data.map.repository.config.EnableMapRepositories(
            basePackages = "com.example.keyvalue.product")
    static class TestConfig {
    }
}
~~~

Ví dụ dùng EnableMapRepositories để bật Map repositories cho package chứa ProductRepository. Nếu dự án đã có cấu hình Spring Boot hoặc cấu hình repository riêng, dùng cấu hình hiện có của ứng dụng thay vì khai báo thêm một cấu hình trùng lặp.

deleteAll() ở repository xóa dữ liệu của tập hợp entity do repository đó quản lý. Đây là lựa chọn phù hợp khi nhiều repository hoặc entity cùng dùng một adapter. AfterEach dọn trạng thái sau test; BeforeEach vẫn cần thiết để test bắt đầu từ trạng thái sạch ngay cả khi một lần chạy trước đó bị dừng giữa chừng.

Nếu không cần kiểm tra cleanup sau test, chỉ dùng BeforeEach cũng có thể đủ cho một suite cô lập. Dùng cả hai giúp giảm dữ liệu tồn dư khi cùng store được tái sử dụng trong quá trình phát triển.

## 4. Phân biệt deleteAll và clear

deleteAll() trên repository làm việc trong phạm vi repository/keyspace của entity. KeyValueAdapter.clear() xóa dữ liệu của toàn bộ store mà adapter quản lý.

| Thao tác | Phạm vi | Khi nên dùng |
|---|---|---|
| products.deleteAll() | Các sản phẩm trong keyspace products | Dọn fixture của Product repository |
| operations.delete(Product.class) | Dữ liệu thuộc kiểu Product | Dọn theo entity khi dùng template |
| adapter.deleteAllOf("products") | Một keyspace cụ thể | Adapter-level test hoặc code hạ tầng có chủ đích |
| adapter.clear() | Tất cả keyspace trong adapter | Chỉ khi test sở hữu riêng toàn bộ adapter/store |

Không gọi clear() trên adapter singleton dùng chung nếu test khác đang lưu Customer, Session hoặc một entity khác. Một test dọn dữ liệu của mình không được xóa fixture thuộc test khác.

Nếu test cần gọi trực tiếp clear(), hãy tạo một adapter/store riêng cho test đó. Khi store chỉ thuộc quyền sở hữu của test, thao tác clear toàn bộ mới có phạm vi an toàn và dễ hiểu.

## 5. Cấu hình Map repositories cho integration test

EnableMapRepositories đăng ký repository dựa trên Map adapter. Trong test tích hợp, có thể tạo một context tối giản chỉ quét package repository cần kiểm tra:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.map.repository.config.EnableMapRepositories;

@Configuration
@EnableMapRepositories(basePackages = "com.example.keyvalue.product")
class ProductMapTestConfiguration {
}
~~~

Test sử dụng context:

~~~java
@SpringJUnitConfig(ProductMapTestConfiguration.class)
class ProductRepositoryIntegrationTest {

    @Autowired
    ProductRepository products;

    @BeforeEach
    void clean() {
        products.deleteAll();
    }
}
~~~

Nếu cần cấu hình một MapKeyValueAdapter hoặc KeySpaceStore riêng, đăng ký bean đó trong test configuration theo cách mà phiên bản Spring Data KeyValue của dự án yêu cầu. Không tạo adapter mới trong mỗi method test rồi mong repository proxy tự động chuyển sang adapter đó; repository được kết nối với các bean trong application context khi context được khởi tạo.

Với repository integration test, cleanup theo keyspace là cách đơn giản nhất khi adapter được quản lý bởi Spring context. Với adapter contract test không cần repository proxy, tạo adapter mới trực tiếp thường gọn hơn.

## 6. Tạo adapter riêng cho từng adapter-level test

Khi kiểm thử hành vi của MapKeyValueAdapter, có thể tạo một adapter cùng KeySpaceStore mới trong mỗi method test:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.data.map.KeySpaceStore;
import org.springframework.data.map.MapKeyValueAdapter;

class MapKeyValueAdapterIsolationTest {

    private MapKeyValueAdapter adapter;

    @BeforeEach
    void setUp() {
        adapter = new MapKeyValueAdapter(KeySpaceStore.create());
    }

    @Test
    void storesAndReadsAnEntry() {
        Product product = ProductFixtures.keyboard();

        adapter.put(product.getId(), product, "products");

        assertThat(adapter.get("P-100", "products"))
                .isSameAs(product);
    }

    @Test
    void startsWithAnEmptyStore() {
        assertThat(adapter.get("P-100", "products")).isNull();
        assertThat(adapter.count("products")).isZero();
    }
}
~~~

Mỗi method nhận một MapKeyValueAdapter mới cùng store mới, nên entry của test trước không được chia sẻ với test sau. Đây là isolation ở cấp adapter, không cần dựng Spring application context.

Nếu muốn xác nhận hai adapter độc lập:

~~~java
@Test
void separateAdaptersDoNotShareEntries() {
    MapKeyValueAdapter first =
            new MapKeyValueAdapter(KeySpaceStore.create());
    MapKeyValueAdapter second =
            new MapKeyValueAdapter(KeySpaceStore.create());

    Product product = ProductFixtures.keyboard();
    first.put(product.getId(), product, "products");

    assertThat(first.get("P-100", "products")).isSameAs(product);
    assertThat(second.get("P-100", "products")).isNull();
}
~~~

Đây là test cho thấy hai store được tạo độc lập không chia sẻ entry. Nó không kiểm tra repository scanning, mapping entity hay query method; các nội dung đó cần repository integration test.

## 7. Tạo dữ liệu mẫu theo mục tiêu test

Không nên dùng một fixture khổng lồ cho mọi test. Hãy tạo dữ liệu vừa đủ để chứng minh hành vi cần kiểm tra.

| Mục tiêu test | Fixture nên có |
|---|---|
| Tra cứu theo ID | Một entity với ID xác định |
| ID không tồn tại | Store sạch hoặc ID chưa được tạo |
| Insert trùng ID | Hai lần insert cùng ID trong cùng keyspace |
| Cô lập keyspace | Hai entity type khác nhau nhưng có cùng ID |
| Query theo trạng thái | Ít nhất một entity thỏa và một entity không thỏa |
| Sort | Nhiều giá trị khác nhau; nếu test tie-breaker thì có giá trị trùng ở tiêu chí chính |
| Pagination | Đủ entity để có ít nhất hai trang và có tie-breaker ổn định |
| Object graph | Entity có object lồng nhau hoặc collection đại diện cho trường hợp cần kiểm tra |

Ví dụ fixture cho query trạng thái cần cả hai loại:

~~~java
List<Product> products = List.of(
        new Product("P-100", "Keyboard", "accessories", true),
        new Product("P-200", "Mouse", "accessories", true),
        new Product("P-300", "Monitor", "display", false)
);
~~~

Nếu chỉ tạo sản phẩm active, test query active == true không chứng minh được điều kiện lọc loại bỏ sản phẩm inactive.

Nếu test sort theo giá, hãy tạo ít nhất hai sản phẩm cùng category nhưng khác giá để kiểm tra tiêu chí phụ. Nếu test tie-breaker, tạo hai sản phẩm có cùng giá và category nhưng ID khác nhau.

## 8. Dùng fixture builder cho object graph phức tạp

Khi entity có nhiều field, builder giúp test chỉ định rõ những field liên quan. Ví dụ:

~~~java
public final class ProductFixtureBuilder {

    private String id = "P-100";
    private String name = "Keyboard";
    private String category = "accessories";
    private boolean active = true;

    public ProductFixtureBuilder withId(String id) {
        this.id = id;
        return this;
    }

    public ProductFixtureBuilder withName(String name) {
        this.name = name;
        return this;
    }

    public ProductFixtureBuilder inactive() {
        this.active = false;
        return this;
    }

    public Product build() {
        return new Product(id, name, category, active);
    }
}
~~~

Dùng builder:

~~~java
Product activeKeyboard = new ProductFixtureBuilder()
        .withId("P-100")
        .withName("Keyboard")
        .build();

Product inactiveMouse = new ProductFixtureBuilder()
        .withId("P-200")
        .withName("Mouse")
        .inactive()
        .build();
~~~

Builder phải tạo object mới mỗi lần gọi build(). Nếu builder trả lại cùng một instance đã tạo trước đó, test vẫn có thể bị ảnh hưởng bởi mutation.

Với entity có collection, hãy tạo collection riêng cho từng object nếu test cần sửa nội dung. Tránh chia sẻ một ArrayList mutable giữa nhiều fixture trừ khi chính việc chia sẻ đó là nội dung test.

## 9. Không phụ thuộc thứ tự chạy test

Mỗi test phải tự thiết lập dữ liệu cần thiết. Không viết test B dựa vào việc test A đã chạy trước và lưu một entity.

Ví dụ không tốt:

~~~java
@Test
void createProduct() {
    products.save(ProductFixtures.keyboard());
}

@Test
void readsProductCreatedByPreviousTest() {
    assertThat(products.findById("P-100")).isPresent();
}
~~~

Hai test này có quan hệ ngầm qua store. Khi chạy riêng test thứ hai, nó thất bại; khi đổi thứ tự hoặc chạy song song, kết quả không xác định.

Mỗi test nên tự tạo fixture:

~~~java
@Test
void readsProductAfterSavingIt() {
    Product product = ProductFixtures.keyboard();
    products.save(product);

    assertThat(products.findById("P-100")).isPresent();
}
~~~

Test tự chứa dữ liệu và hành động cần thiết, nên có thể chạy độc lập.

## 10. Cô lập khi test chạy song song

Nếu nhiều test dùng cùng Spring application context và cùng keyspace, cleanup trong BeforeEach không đủ để ngăn race condition khi các test chạy đồng thời:

~~~text
Test A: deleteAll()
Test B: save(P-200)
Test A: save(P-100)
Test B: findAll()  -> có thể thấy cả P-100
~~~

Các chiến lược phù hợp:

1. Tạo adapter/store riêng cho từng test hoặc từng test class.
2. Dùng keyspace riêng nếu cấu hình cho phép và test thực sự cần tách namespace.
3. Không chạy song song các test chia sẻ cùng store, hoặc dùng cơ chế khóa tài nguyên của test framework.
4. Dùng context riêng khi cần kiểm tra cấu hình Spring khác nhau.

ID duy nhất cho từng test chỉ ngăn ghi đè khóa. Nó không ngăn query findAll() hoặc query theo điều kiện nhìn thấy dữ liệu của test khác trong cùng keyspace. Vì vậy, unique ID không thay thế isolation.

Với JUnit Jupiter, có thể dùng ResourceLock để tuần tự hóa các test chia sẻ một tài nguyên:

~~~java
import org.junit.jupiter.api.parallel.ResourceLock;

@ResourceLock("spring-data-keyvalue-products")
class ProductRepositoryParallelTest {
    // Các test trong lớp dùng chung Product keyspace.
}
~~~

Resource lock chỉ phối hợp những test cùng khai báo đúng tên lock. Mọi test class cùng truy cập store phải tuân theo một quy ước chung; nếu một class bỏ qua lock, race condition vẫn có thể xảy ra.

## 11. Khi nào nên dùng @DirtiesContext?

@DirtiesContext đánh dấu application context là không còn dùng được và yêu cầu Spring TestContext loại bỏ context khỏi cache. Lần test tiếp theo cần context mới.

Có thể cân nhắc:

- Test làm thay đổi cấu hình singleton bean hoặc trạng thái toàn cục không thể dọn bằng API thông thường.
- Test cần xác nhận lifecycle khi context bị đóng.
- Một test cố ý làm hỏng trạng thái của context.

Không nên dùng @DirtiesContext sau mọi method chỉ để dọn vài entity. Khởi tạo lại context tốn thời gian và có thể làm suite chậm đáng kể. Với Map repository thông thường, deleteAll() theo keyspace hoặc store mới cho adapter-level test thường đủ.

## 12. Không dựa vào @Transactional để rollback Map store

Một số test database dùng @Transactional để rollback dữ liệu sau mỗi test. Không nên tự động áp dụng giả định đó cho Map adapter.

MapKeyValueAdapter lưu dữ liệu trong Map của tiến trình. Nó không tự cung cấp transaction manager hoặc rollback semantics cho các thay đổi Map. Đặt @Transactional trên test không tự khôi phục Map về trạng thái trước test nếu không có transaction integration thực sự hỗ trợ adapter.

Với Map adapter:

- Chủ động dọn dữ liệu qua repository hoặc template.
- Tạo adapter/store riêng khi cần isolation mạnh.
- Kiểm thử transaction riêng nếu adapter tùy biến có tích hợp transaction manager.
- Không dùng rollback test database làm bằng chứng rằng Map store đã được dọn.

## 13. Kiểm thử theo từng tầng

Fixture và adapter isolation cần được áp dụng phù hợp với mục tiêu test:

| Loại test | Cách chuẩn bị dữ liệu | Cách cô lập |
|---|---|---|
| Unit test entity | Tạo object trực tiếp | Không cần adapter |
| Unit test service | Tạo entity fixture và mock/fake repository | Mock không chia sẻ store |
| Repository integration test | Fixture factory + repository thật | deleteAll() theo keyspace trước mỗi test |
| Adapter contract test | Entity hoặc object đơn giản | Tạo adapter/store mới mỗi test |
| Context/lifecycle test | Dữ liệu tối thiểu trong Spring context | Context riêng hoặc @DirtiesContext có chủ đích |
| Parallel test | Fixture độc lập và namespace rõ | Adapter riêng hoặc resource lock |

Không cần khởi tạo Spring context để kiểm tra một entity factory. Ngược lại, một unit test gọi mock repository không thể chứng minh EnableMapRepositories đã tạo đúng repository proxy hoặc query engine hoạt động.

## 14. Ví dụ test hoàn chỉnh với fixture và cleanup

Ví dụ sau kết hợp fixture factory, cleanup trước/sau mỗi test và assertion không phụ thuộc thứ tự iteration khi không kiểm tra sorting:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.ArrayList;
import java.util.List;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.data.domain.Sort;
import org.springframework.test.context.junit.jupiter.SpringJUnitConfig;

@SpringJUnitConfig(ProductMapTestConfiguration.class)
class ProductRepositoryFixtureTest {

    @Autowired
    private ProductRepository products;

    @BeforeEach
    void prepareStore() {
        products.deleteAll();
        products.saveAll(ProductFixtures.catalog());
    }

    @AfterEach
    void removeFixtureData() {
        products.deleteAll();
    }

    @Test
    void fixtureContainsExpectedProducts() {
        assertThat(products.count()).isEqualTo(3);
        assertThat(products.findById("P-100"))
                .get()
                .extracting(Product::getName)
                .isEqualTo("Keyboard");
    }

    @Test
    void sortedReadUsesTheRequestedProperty() {
        List<String> names = new ArrayList<>();
        products.findAll(Sort.by("name"))
                .forEach(product -> names.add(product.getName()));

        assertThat(names).containsExactly("Keyboard", "Monitor", "Mouse");
    }
}
~~~

ProductMapTestConfiguration là cấu hình test đã bật EnableMapRepositories cho package repository. Nếu dùng cấu hình này trong nhiều test class, Spring có thể tái sử dụng context; cleanup theo keyspace vẫn cần thiết.

Test thứ nhất xác nhận fixture được nạp đúng. Test thứ hai xác nhận sort theo tên. Mỗi test bắt đầu với cùng một trạng thái dữ liệu được tạo mới, không phụ thuộc method nào chạy trước.

## 15. Các lỗi thường gặp

### Dùng static entity hoặc collection mutable cho fixture

Một test thay đổi entity có thể làm thay đổi dữ liệu test khác. Factory nên tạo instance mới; nếu dùng builder, mỗi lần build() cũng phải tạo instance mới.

### Chỉ xóa dữ liệu ở cuối test

Nếu test trước bị dừng bất thường hoặc tiến trình test kết thúc trước cleanup, dữ liệu có thể còn trong store. Dọn trước mỗi test để bảo đảm trạng thái đầu vào.

### Gọi clear trên adapter dùng chung

Clear có thể xóa dữ liệu của tất cả keyspace. Dùng deleteAll() của repository hoặc deleteAllOf(keyspace) khi chỉ cần dọn một vùng.

### Dùng ID duy nhất nhưng không dọn keyspace

ID duy nhất tránh collision nhưng query vẫn có thể thấy dữ liệu của test khác. Cần cô lập cả phạm vi query.

### Dựa vào thứ tự iteration của Map

Nếu test không kiểm tra sorting, dùng assertion không phụ thuộc thứ tự. Nếu kiểm tra sorting, truyền Sort rõ ràng và assertion thứ tự mong đợi.

### Dùng @Transactional như cơ chế rollback mặc định

Map adapter không tự có transaction rollback. Dọn dữ liệu hoặc tạo store mới.

### Dùng @DirtiesContext cho mọi test

Context reload tốn thời gian. Chỉ dùng khi trạng thái context thực sự cần được loại bỏ.

### Chạy song song các test cùng keyspace mà không khóa

Cleanup, insert và query có thể xen kẽ. Dùng store riêng hoặc resource lock thống nhất.

## 16. Checklist tạo fixture và cô lập adapter

- [ ] Fixture có ID và dữ liệu xác định, có thể tái tạo.
- [ ] Mỗi lần tạo fixture trả về entity mới.
- [ ] Mỗi test tự chuẩn bị dữ liệu mà nó cần.
- [ ] Repository test dọn đúng keyspace trước khi nạp fixture.
- [ ] Cleanup không xóa keyspace của repository khác.
- [ ] clear() chỉ được dùng khi test sở hữu riêng toàn bộ adapter/store.
- [ ] Adapter-level test tạo KeySpaceStore và adapter mới khi cần isolation.
- [ ] Test không phụ thuộc thứ tự chạy hoặc dữ liệu của test khác.
- [ ] Assertion không phụ thuộc thứ tự Map nếu không kiểm tra sorting.
- [ ] Test chạy song song dùng adapter riêng hoặc resource lock chung.
- [ ] Không giả định @Transactional tự rollback Map store.
- [ ] @DirtiesContext chỉ dùng khi cần loại bỏ application context.

## 17. Bài tập tự kiểm tra

1. Vì sao Map store có thể giữ dữ liệu sau khi một method test kết thúc?
2. Spring TestContext cache ảnh hưởng thế nào tới singleton adapter?
3. Vì sao nên dùng fixture factory thay cho một static List<Product> chứa object mutable?
4. products.deleteAll() khác adapter.clear() ở phạm vi nào?
5. Khi nào nên tạo MapKeyValueAdapter và KeySpaceStore mới cho từng test?
6. Vì sao ID duy nhất không đủ để cô lập query findAll()?
7. Khi nào ResourceLock hữu ích cho test chạy song song?
8. Vì sao @Transactional không tự rollback thay đổi của Map adapter?
9. Trường hợp nào phù hợp để dùng @DirtiesContext?

**Gợi ý:** Chạy một test riêng, chạy cả class và chạy cả suite. Nếu kết quả khác nhau, kiểm tra store dùng chung, cleanup, static fixture và parallel execution trước khi sửa assertion.

## Tài liệu tham khảo

- [Spring Data KeyValue – Map Repositories](https://docs.spring.io/spring-data/keyvalue/reference/4.1/keyvalue/repository/map-repositories.html)
- [Spring Data KeyValue – MapKeyValueAdapter API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/map/MapKeyValueAdapter.html)
- [Spring Framework – Testing and the TestContext Framework](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework.html)
- [JUnit 5 – Parallel Execution and Resource Locks](https://junit.org/junit5/docs/current/user-guide/#writing-tests-parallel-execution)
