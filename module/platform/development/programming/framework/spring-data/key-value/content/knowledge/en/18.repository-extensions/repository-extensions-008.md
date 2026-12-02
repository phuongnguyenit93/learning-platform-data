# Giữ ranh giới giữa nghiệp vụ, repository và chi tiết adapter

Trong Spring Data KeyValue, repository là ranh giới để tầng nghiệp vụ làm việc với tập hợp đối tượng miền; adapter là thành phần hạ tầng thực hiện việc đọc và ghi vào kho lưu trữ. Một thiết kế dễ bảo trì giữ quy tắc nghiệp vụ trong entity hoặc service, giữ các thao tác truy cập dữ liệu trong repository, và giữ chi tiết của Map, Redis hay backend khác ở tầng adapter.

Khi repository cơ bản chưa đủ, Spring Data cho phép mở rộng repository bằng custom fragment. Fragment giúp thêm truy vấn hoặc thao tác lưu trữ đặc thù mà không buộc service biết cách query engine hay adapter thực hiện chúng. Service tiếp tục gọi một API theo ngôn ngữ miền; repository implementation phối hợp với KeyValueOperations để làm việc với store.

## 1. Vì sao cần giữ ranh giới?

Hãy xem một yêu cầu nghiệp vụ: tạo sản phẩm mới, từ chối mã đã được sử dụng, và cung cấp danh sách sản phẩm đang hoạt động theo thứ tự tên.

Nếu controller hoặc service tự thao tác với Map, code nghiệp vụ phải biết tên keyspace, kiểu Map, cách tạo key, cách kiểm tra trùng và cách duyệt dữ liệu. Khi chuyển sang adapter khác, nhiều nơi trong ứng dụng sẽ phải thay đổi.

Nếu service gọi trực tiếp MapKeyValueAdapter, nó lại phụ thuộc vào một implementation cụ thể. Nếu repository chứa luôn quy tắc như “sản phẩm ngừng kinh doanh không được kích hoạt lại”, repository sẽ trộn quy tắc miền với persistence.

Một phân lớp rõ ràng có thể biểu diễn như sau:

~~~text
HTTP / giao diện / message consumer
              |
              v
       ProductController
              |
              v
        ProductService
       /              \
      v                v
 Product entity    ProductRepository
                       |
                       v
             Custom repository fragment
                       |
                       v
               KeyValueOperations
                       |
                       v
                KeyValueAdapter
                       |
                       v
               Map / backend khác
~~~

Mỗi tầng trả lời một câu hỏi khác nhau:

| Tầng | Câu hỏi mà tầng đó giải quyết | Ví dụ |
|---|---|---|
| Entity / mô hình miền | Đối tượng hợp lệ và chuyển trạng thái ra sao? | Product.activate() |
| Service / use case | Cần phối hợp những bước nào để hoàn thành nghiệp vụ? | Tìm sản phẩm, kích hoạt, lưu lại |
| Repository | Ứng dụng cần đọc hoặc ghi những tập hợp dữ liệu nào? | add(), findActiveProducts() |
| Template / mapping | ID, keyspace và query được chuyển thành thao tác persistence thế nào? | KeyValueOperations |
| Adapter | Thao tác được thực hiện trên backend cụ thể ra sao? | MapKeyValueAdapter |

Không phải dự án nào cũng cần một interface riêng cho từng tầng. Điều quan trọng là phụ thuộc phải hướng về abstraction có ý nghĩa với tầng đang sử dụng, và các quyết định thuộc backend không rò rỉ vào logic nghiệp vụ.

## 2. Entity giữ trạng thái và bất biến của đối tượng

Entity biểu diễn một đối tượng miền có định danh. Nó có thể cung cấp phương thức để bảo vệ các chuyển trạng thái hợp lệ. Những quy tắc chỉ phụ thuộc vào trạng thái của chính đối tượng thường phù hợp với entity.

Ví dụ, sản phẩm có ID, tên và trạng thái hoạt động:

~~~java
package com.example.keyvalue.product;

import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("products")
public class Product {

    @Id
    private String id;

    private String name;
    private boolean active;

    protected Product() {
    }

    public Product(String id, String name) {
        if (id == null || id.isBlank()) {
            throw new IllegalArgumentException("id must not be blank");
        }
        if (name == null || name.isBlank()) {
            throw new IllegalArgumentException("name must not be blank");
        }

        this.id = id;
        this.name = name;
        this.active = false;
    }

    public String getId() {
        return id;
    }

    public String getName() {
        return name;
    }

    public boolean isActive() {
        return active;
    }

    public void activate() {
        this.active = true;
    }

    public void deactivate() {
        this.active = false;
    }
}
~~~

Ở đây, entity giữ trạng thái và cung cấp hành vi thay đổi trạng thái. Nếu quy tắc kích hoạt phức tạp hơn, chẳng hạn sản phẩm phải có giá hoặc phải qua kiểm duyệt, có thể đặt kiểm tra tương ứng trong domain method hoặc một domain policy.

Entity không cần biết dữ liệu đang được giữ trong Map hay backend từ xa. Annotation @Id và @KeySpace cung cấp metadata cho Spring Data mapping; chúng không yêu cầu entity phụ thuộc vào MapKeyValueAdapter.

## 3. Service điều phối use case

Service thực hiện một hành động nghiệp vụ bằng cách phối hợp entity, repository và các thành phần cần thiết khác. Service không nên tự lấy Map, ghép keyspace hoặc viết query theo cú pháp của adapter.

Ví dụ, service tạo và kích hoạt sản phẩm:

~~~java
package com.example.keyvalue.product;

import java.util.List;

import org.springframework.dao.DuplicateKeyException;
import org.springframework.stereotype.Service;

@Service
public class ProductService {

    private final ProductRepository products;

    public ProductService(ProductRepository products) {
        this.products = products;
    }

    public Product create(String id, String name) {
        Product product = new Product(id, name);

        try {
            return products.add(product);
        } catch (DuplicateKeyException ex) {
            throw new ProductAlreadyExistsException(id, ex);
        }
    }

    public Product activate(String id) {
        Product product = products.findById(id)
                .orElseThrow(() -> new ProductNotFoundException(id));

        product.activate();
        return products.save(product);
    }

    public List<Product> listActiveProducts() {
        return products.findActiveProducts();
    }
}
~~~

ProductAlreadyExistsException và ProductNotFoundException là các ngoại lệ nghiệp vụ do ứng dụng định nghĩa. Service chuyển kết quả persistence thành kết quả có ý nghĩa với use case: tạo sản phẩm, báo xung đột ID, hoặc báo không tìm thấy sản phẩm.

Trong ví dụ này, service biết repository có thao tác add và findActiveProducts, nhưng không biết add được thực hiện bằng KeyValueTemplate.insert hay một lệnh của backend. Đó là chi tiết của repository implementation.

Nếu một quy tắc cần phối hợp nhiều entity hoặc nhiều repository, service thường là nơi điều phối. Nếu quy tắc chỉ kiểm tra trạng thái nội tại của một entity, ưu tiên đặt hành vi trong entity để mọi caller đều phải tuân theo cùng một bất biến.

## 4. Repository là abstraction theo ngôn ngữ miền

Repository cung cấp một giao diện giống tập hợp đối tượng miền. Với Spring Data KeyValue, repository cơ bản có thể kế thừa KeyValueRepository:

~~~java
package com.example.keyvalue.product;

import org.springframework.data.keyvalue.repository.KeyValueRepository;

public interface ProductRepository
        extends KeyValueRepository<Product, String> {
}
~~~

KeyValueRepository cung cấp các thao tác CRUD, đếm, kiểm tra tồn tại và những phương thức đọc có hỗ trợ sorting/paging theo API của Spring Data. Generic đầu tiên là kiểu entity; generic thứ hai là kiểu ID, cần khớp với thuộc tính @Id.

Tên repository nên phản ánh tập hợp miền mà nó quản lý. Service gọi products.findById(...) hoặc products.findActiveProducts(), thay vì tự yêu cầu “lấy Map tên products rồi đọc khóa P-100”.

Một repository interface có thể kết hợp:

- Các thao tác chung được kế thừa từ KeyValueRepository.
- Query method được suy ra từ tên method khi phù hợp.
- Custom repository fragment cho truy vấn hoặc thao tác đặc thù.

Không cần tạo custom implementation chỉ để bọc lại một phương thức CRUD đã có. Hãy mở rộng khi repository cần một truy vấn hoặc thao tác có ý nghĩa và không được diễn đạt gọn bằng API hiện có.

## 5. Mở rộng repository bằng custom fragment

Spring Data hỗ trợ composition: repository interface kế thừa một hoặc nhiều fragment interface, và Spring ghép implementation tương ứng vào repository proxy.

Tạo fragment interface:

~~~java
package com.example.keyvalue.product;

import java.util.List;

public interface ProductRepositoryCustom {

    Product add(Product product);

    List<Product> findActiveProducts();
}
~~~

Repository chính kết hợp fragment với KeyValueRepository:

~~~java
package com.example.keyvalue.product;

import org.springframework.data.keyvalue.repository.KeyValueRepository;

public interface ProductRepository
        extends KeyValueRepository<Product, String>, ProductRepositoryCustom {
}
~~~

Implementation của fragment có thể dùng KeyValueOperations:

~~~java
package com.example.keyvalue.product;

import java.util.ArrayList;
import java.util.List;

import org.springframework.data.domain.Sort;
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.data.keyvalue.core.query.KeyValueQuery;
import org.springframework.stereotype.Repository;

@Repository
public class ProductRepositoryCustomImpl
        implements ProductRepositoryCustom {

    private final KeyValueOperations operations;

    public ProductRepositoryCustomImpl(KeyValueOperations operations) {
        this.operations = operations;
    }

    @Override
    public Product add(Product product) {
        return operations.insert(product);
    }

    @Override
    public List<Product> findActiveProducts() {
        KeyValueQuery<String> query =
                new KeyValueQuery<>("active == true");

        query.setSort(Sort.by(
                Sort.Order.asc("name"),
                Sort.Order.asc("id")
        ));

        Iterable<Product> matches = operations.find(query, Product.class);
        List<Product> result = new ArrayList<>();
        matches.forEach(result::add);
        return result;
    }
}
~~~

Fragment implementation này có hai trách nhiệm persistence:

- add dùng insert của KeyValueOperations, do đó một ID đã tồn tại trong cùng keyspace có thể tạo DuplicateKeyException.
- findActiveProducts tạo KeyValueQuery, sắp xếp theo name rồi id, và chuyển Iterable thành List để phù hợp hợp đồng fragment.

Tên implementation mặc định được ghép từ tên fragment interface với hậu tố Impl. Vì vậy, ProductRepositoryCustom thường được ghép với ProductRepositoryCustomImpl. Implementation cần nằm trong phạm vi package được repository scanning phát hiện; hậu tố có thể được cấu hình nếu dự án dùng quy ước khác.

Đây là custom fragment theo cơ chế composition hiện đại của Spring Data. Với repository cũ dùng một lớp implementation gắn trực tiếp với tên repository, cần kiểm tra quy ước discovery của phiên bản và cấu hình dự án trước khi áp dụng.

## 6. Vì sao implementation dùng KeyValueOperations?

KeyValueOperations là abstraction thao tác KeyValue mà KeyValueTemplate hiện thực. Nó cung cấp các phương thức như insert, update, findById, find, count, exists, delete và truy vấn theo kiểu miền.

Khi custom fragment dùng KeyValueOperations:

- Mapping context tiếp tục chịu trách nhiệm xác định ID và keyspace.
- Query được biểu diễn bằng API của Spring Data KeyValue.
- Repository implementation không cần biết MapKeyValueAdapter hoặc cấu trúc Map lồng nhau.
- Có thể thay adapter mà ít ảnh hưởng tới service và repository contract, nếu adapter mới hỗ trợ semantics mà ứng dụng sử dụng.

Một repository implementation không nên truy cập trực tiếp MapKeyValueAdapter chỉ vì ứng dụng hiện tại đang dùng Map. Làm vậy biến chi tiết cấu hình hiện tại thành phụ thuộc của repository.

Truy cập trực tiếp KeyValueAdapter chỉ nên xuất hiện trong một thành phần hạ tầng thực sự cần thao tác nằm ngoài API KeyValueOperations, và thành phần đó phải được cô lập sau một abstraction phù hợp. Đừng để controller hoặc domain service nhận adapter làm dependency.

## 7. Đặt quy tắc ở đúng tầng

Một cách quyết định nhanh là xem quy tắc cần dữ liệu hoặc kiến thức nào:

| Quy tắc hoặc thao tác | Nơi phù hợp | Lý do |
|---|---|---|
| Tên sản phẩm không được rỗng | Entity / value object | Bất biến của dữ liệu miền |
| Sản phẩm ngừng kinh doanh không thể kích hoạt | Entity hoặc domain policy | Quy tắc chuyển trạng thái |
| Tạo sản phẩm rồi ghi vào kho | Service + repository | Use case phối hợp miền và persistence |
| Tìm sản phẩm theo ID | Repository | Truy cập dữ liệu theo định danh |
| Tìm sản phẩm đang hoạt động, sắp xếp theo tên | Repository query/custom fragment | Truy vấn thuộc tập hợp dữ liệu |
| Một request cần cập nhật nhiều entity | Service | Điều phối nhiều đối tượng và repository |
| Chọn collection/prefix vật lý | Adapter | Chi tiết backend |
| Chuyển object thành document hoặc bytes | Converter/adapter | Chi tiết lưu trữ và biểu diễn |
| Dùng lệnh atomic riêng của backend | Adapter-specific port ở hạ tầng | Khả năng không có trong abstraction chung |

Không có quy tắc máy móc rằng mọi method chứa chữ “business” phải nằm trong service. Hãy xem nơi nào sở hữu dữ liệu và nơi nào có đủ thông tin để bảo vệ bất biến. Một entity có thể tự bảo vệ trạng thái; service phối hợp nhiều entity; repository truy xuất tập hợp.

## 8. Không để chi tiết adapter rò rỉ qua repository contract

Một repository contract tốt thường trả về entity, value object, Optional hoặc collection có ý nghĩa với ứng dụng. Tránh để service phụ thuộc vào các kiểu chỉ tồn tại vì backend hiện tại:

- Map hoặc ConcurrentHashMap.
- KeySpaceStore.
- Map.Entry hoặc cấu trúc lưu trữ nội bộ.
- Cursor hoặc handle kết nối riêng của backend.
- Tên collection, table, prefix hoặc namespace vật lý.

Ví dụ không nên:

~~~java
public interface ProductRepository {

    Map<Object, Object> getRawProductMap();
}
~~~

Method này buộc caller hiểu cấu trúc vật lý của Map adapter. Nếu thay adapter bằng một kho từ xa, contract không còn phù hợp.

Thay vào đó, cung cấp thao tác theo miền:

~~~java
public interface ProductRepository {

    Optional<Product> findById(String id);

    List<Product> findActiveProducts();
}
~~~

Repository có thể dùng Map, KeyValueTemplate hoặc backend khác bên trong; caller chỉ nhận dữ liệu miền.

## 9. Khi abstraction chung không đủ cho thao tác atomic

Có những yêu cầu mà API repository/template chung không diễn đạt đầy đủ, ví dụ “chỉ ghi sản phẩm nếu ID chưa tồn tại và thao tác kiểm tra cùng ghi phải nguyên tử trên backend”. Chuỗi exists rồi insert không tự bảo đảm nguyên tử khi có nhiều request đồng thời.

Nếu backend cung cấp một primitive atomic riêng, không nên đưa MapKeyValueAdapter hoặc client Redis trực tiếp vào ProductService. Hãy định nghĩa một port theo khả năng mà use case cần:

~~~java
package com.example.keyvalue.product;

public interface ProductAtomicWriter {

    boolean insertIfAbsent(Product product);
}
~~~

Một implementation hạ tầng có thể dùng lệnh atomic của backend hiện tại:

~~~java
import org.springframework.stereotype.Component;

@Component
public class BackendProductAtomicWriter implements ProductAtomicWriter {

    private final BackendClient client;

    public BackendProductAtomicWriter(BackendClient client) {
        this.client = client;
    }

    @Override
    public boolean insertIfAbsent(Product product) {
        // Chuyển Product sang định dạng backend và gọi primitive atomic.
        return client.putIfAbsent(
                "products",
                product.getId(),
                product
        );
    }
}
~~~

BackendClient và putIfAbsent trong ví dụ là abstraction giả định, không phải API Spring Data KeyValue. Implementation thật phải dùng primitive được backend bảo đảm là atomic và phải xác định cách serialize, keyspace cùng ID.

Service có thể phụ thuộc vào ProductAtomicWriter nếu atomic insert là yêu cầu của use case. Tầng nghiệp vụ chỉ thấy khả năng “thêm nếu chưa tồn tại”; nó không biết lệnh vật lý hoặc thư viện client. Nếu chuyển backend, thay implementation của port và giữ contract nghiệp vụ ổn định.

Không nên giả định MapKeyValueAdapter mặc định cung cấp primitive insert-if-absent nguyên tử chỉ vì Map mặc định là ConcurrentHashMap. Một chuỗi kiểm tra và ghi gồm nhiều lời gọi vẫn có thể gặp race condition.

## 10. Phân biệt custom query với business orchestration

Custom repository fragment phù hợp với truy vấn cần truy cập dữ liệu theo một cách riêng. Ví dụ:

- Lọc sản phẩm đang hoạt động.
- Sắp xếp theo nhiều thuộc tính.
- Tìm dữ liệu theo một property path.
- Kết hợp các thao tác đọc/ghi ở tầng persistence thành một API repository rõ ràng.

Service phù hợp với luồng công việc có nhiều bước:

~~~java
public Product publish(String id) {
    Product product = products.findById(id)
            .orElseThrow(() -> new ProductNotFoundException(id));

    product.activate();
    Product saved = products.save(product);

    auditService.recordPublished(saved.getId());
    notificationService.notifyPublished(saved);

    return saved;
}
~~~

Đoạn service này điều phối đọc sản phẩm, chuyển trạng thái, lưu lại, ghi audit và gửi thông báo. Repository không nên nhận trách nhiệm gửi thông báo hoặc quyết định chính sách phát hành.

Ngược lại, nếu một custom query cần lấy tập bản ghi theo điều kiện, việc đưa toàn bộ logic query vào service sẽ khiến service phụ thuộc vào cú pháp SpEL, Sort hoặc chi tiết query engine. Hãy đóng gói truy vấn ở repository.

## 11. Ranh giới transaction và giới hạn của Map adapter

Service thường là nơi xác định ranh giới use case và transaction nếu hệ thống lưu trữ hỗ trợ transaction. Tuy nhiên, việc đặt @Transactional trên service không tự tạo transaction cho mọi adapter KeyValue.

MapKeyValueAdapter lưu object trong bộ nhớ tiến trình. Nó không tự cung cấp transaction bền vững, rollback nhiều thao tác, replication hoặc khôi phục dữ liệu sau khi JVM dừng. Nếu use case cần bảo đảm nguyên tử giữa nhiều thao tác, phải xác minh khả năng của adapter và transaction manager đang cấu hình.

Ví dụ, service gọi:

~~~java
public void transferCategory(String sourceId, String targetId) {
    Product source = products.findById(sourceId).orElseThrow();
    Product target = products.findById(targetId).orElseThrow();

    source.deactivate();
    target.activate();

    products.save(source);
    products.save(target);
}
~~~

Hai lời gọi save không tự trở thành một thao tác nguyên tử chỉ vì chúng nằm trong cùng một method service. Nếu lần ghi thứ hai thất bại sau lần ghi thứ nhất, trạng thái có thể chỉ được cập nhật một phần, trừ khi adapter và transaction manager cung cấp bảo đảm tương ứng.

Ranh giới tầng giúp đặt transaction đúng nơi, nhưng không thay thế khả năng transaction thực tế của backend.

## 12. Kiểm thử từng ranh giới riêng

Tách tầng giúp kiểm thử dễ hơn vì mỗi test có một mục tiêu:

| Loại kiểm thử | Thành phần chính | Điều cần xác nhận |
|---|---|---|
| Unit test entity | Product | Bất biến và chuyển trạng thái |
| Unit test service | ProductService + fake/mock repository | Use case gọi đúng thao tác và xử lý kết quả |
| Repository integration test | ProductRepository + Map adapter | Query, mapping, insert/update và keyspace hoạt động đúng |
| Adapter contract test | Adapter cụ thể | Hợp đồng put/get/delete/find/count được giữ đúng |
| Application integration test | Spring context | Repository fragment được phát hiện và ghép vào proxy |

### Unit test cho entity

~~~java
@Test
void activateChangesProductState() {
    Product product = new Product("P-100", "Keyboard");

    product.activate();

    assertThat(product.isActive()).isTrue();
}
~~~

Test này không cần khởi tạo Spring hoặc Map adapter vì chỉ kiểm tra hành vi của entity.

### Unit test cho service

~~~java
@Test
void activateLoadsChangesAndSavesProduct() {
    Product product = new Product("P-100", "Keyboard");
    when(products.findById("P-100")).thenReturn(Optional.of(product));
    when(products.save(product)).thenReturn(product);

    Product result = service.activate("P-100");

    assertThat(result.isActive()).isTrue();
    verify(products).save(product);
}
~~~

Test này tập trung vào use case. Nó không cần biết repository implementation gọi KeyValueTemplate hay adapter nào.

### Integration test cho custom fragment

~~~java
@SpringBootTest
class ProductRepositoryIntegrationTest {

    @Autowired
    private ProductRepository products;

    @BeforeEach
    void clearStore() {
        products.deleteAll();
    }

    @Test
    void findsActiveProductsInNameOrder() {
        Product keyboard = new Product("P-2", "Keyboard");
        Product adapter = new Product("P-1", "Adapter");

        keyboard.activate();
        adapter.activate();

        products.add(keyboard);
        products.add(adapter);

        List<Product> result = products.findActiveProducts();

        assertThat(result)
                .extracting(Product::getId)
                .containsExactly("P-1", "P-2");
    }
}
~~~

Test này xác nhận Spring phát hiện fragment implementation, query active == true được thực thi, và Sort theo name rồi id được áp dụng. Nó kiểm tra integration với Map adapter đang cấu hình, không chứng minh backend khác có cùng hiệu năng hoặc semantics.

Nếu repository fragment không được phát hiện, kiểm tra package của fragment interface, implementation name, repository scan base package và hậu tố implementation đang cấu hình. Đừng khắc phục bằng cách chuyển logic query sang service; đó là lỗi discovery của repository infrastructure.

## 13. Những dấu hiệu ranh giới đang bị phá vỡ

### Service phụ thuộc trực tiếp vào MapKeyValueAdapter

Service đang biết backend cụ thể. Thay adapter sẽ kéo theo thay đổi use case. Chuyển thao tác về repository hoặc một port có ý nghĩa nghiệp vụ.

### Service tự ghép keyspace và ID

Service đang đảm nhận việc mapping lưu trữ. Để repository/template xác định keyspace và ID từ metadata entity.

### Repository thực hiện quy tắc nghiệp vụ nhiều bước

Repository đang làm cả vai trò service. Đưa orchestration lên service; giữ repository tập trung vào truy vấn và persistence.

### Repository trả về Map hoặc cursor backend

Contract đang rò rỉ chi tiết lưu trữ. Trả về entity, value object hoặc kiểu kết quả có ý nghĩa với caller.

### Service tự viết SpEL cho từng use case

Service đang biết query engine. Đóng gói biểu thức và Sort trong repository method có tên theo miền.

### Custom fragment chỉ bọc lại CRUD có sẵn

Implementation mới không thêm hành vi hoặc abstraction có giá trị. Dùng API kế thừa từ KeyValueRepository trực tiếp.

### Giả định mọi adapter có transaction và độ bền giống nhau

Abstraction chuẩn hóa API, không đồng nghĩa chuẩn hóa mọi bảo đảm vận hành. Xác minh transaction, atomicity, durability và consistency của backend cụ thể.

## 14. Checklist khi mở rộng repository

- [ ] Repository contract dùng tên và kiểu dữ liệu có ý nghĩa với miền.
- [ ] CRUD cơ bản được kế thừa từ KeyValueRepository khi phù hợp.
- [ ] Custom fragment chỉ bổ sung truy vấn hoặc thao tác persistence thực sự cần thiết.
- [ ] Fragment implementation được đặt đúng package và theo quy ước discovery.
- [ ] Repository implementation dùng KeyValueOperations thay vì phụ thuộc MapKeyValueAdapter khi không cần API đặc thù.
- [ ] Entity bảo vệ bất biến và chuyển trạng thái nội tại.
- [ ] Service điều phối use case và xử lý kết quả persistence.
- [ ] Chi tiết keyspace, Map, prefix, collection và cursor không rò rỉ vào service.
- [ ] Nếu cần atomic primitive riêng, có port hạ tầng được cô lập với domain/service.
- [ ] Transaction và durability được xác minh theo adapter thực tế.
- [ ] Có unit test cho entity/service và integration test cho repository fragment.

## 15. Bài tập tự kiểm tra

1. Vì sao ProductService nên phụ thuộc ProductRepository thay vì MapKeyValueAdapter?
2. Quy tắc “tên sản phẩm không được rỗng” nên được bảo vệ ở entity, service hay repository? Vì sao?
3. Khi nào nên tạo custom repository fragment thay vì viết query trong service?
4. Spring Data ghép fragment interface với implementation theo quy ước nào?
5. Vì sao KeyValueOperations là dependency phù hợp hơn MapKeyValueAdapter trong một custom repository implementation dùng API KeyValue chung?
6. Nếu backend có lệnh atomic insert-if-absent nhưng KeyValueOperations không biểu diễn được, nên tổ chức dependency thế nào?
7. Vì sao @Transactional trên service không tự bảo đảm rollback khi dùng MapKeyValueAdapter?
8. Test nào nên xác nhận repository fragment được Spring phát hiện và ghép vào repository proxy?

**Gợi ý:** Với mỗi hành động, hãy lần theo dependency từ service xuống repository và adapter. Nếu service phải biết Map, tên keyspace, SpEL hoặc client backend, hãy xem có thể chuyển trách nhiệm đó xuống abstraction phù hợp hơn hay không.

## Tài liệu tham khảo

- [Spring Data Commons – Custom Repository Implementations](https://docs.spring.io/spring-data/commons/reference/repositories/custom-implementations.html)
- [Spring Data KeyValue – KeyValueRepository API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/repository/KeyValueRepository.html)
- [Spring Data KeyValue – KeyValueOperations API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/KeyValueOperations.html)
- [Spring Data KeyValue – Map Repositories](https://docs.spring.io/spring-data/keyvalue/reference/4.1/keyvalue/repository/map-repositories.html)
