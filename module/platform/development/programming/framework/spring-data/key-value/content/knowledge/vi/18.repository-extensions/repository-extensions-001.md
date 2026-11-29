# Lựa chọn phương thức suy diễn, Template hoặc mã repository tùy chỉnh

Spring Data KeyValue cho phép truy cập dữ liệu qua nhiều mức trừu tượng. **Phương thức suy diễn** (derived query) phù hợp với điều kiện đơn giản, ổn định và được QueryCreator hỗ trợ. **KeyValueTemplate** phù hợp khi cần tạo Query/Criteria linh hoạt hoặc gọi trực tiếp các thao tác KeyValue. **Custom repository fragment** phù hợp khi muốn đóng gói logic truy vấn riêng sau một API repository thống nhất.

Chọn đúng cách giúp mã ứng dụng dễ đọc và dễ kiểm thử. Không cần đưa mọi truy vấn vào một phương thức repository dài; cũng không cần bỏ repository chỉ vì có một điều kiện động. Hãy dựa vào độ phức tạp của truy vấn, khả năng của adapter và nơi logic đó được tái sử dụng.

## Mục tiêu

Sau bài học, bạn có thể:

- Phân biệt derived query, KeyValueTemplate và custom repository fragment.
- Chọn cách truy vấn theo độ phức tạp và khả năng tái sử dụng.
- Khai báo phương thức repository suy diễn cho điều kiện đơn giản.
- Dùng KeyValueOperations/KeyValueTemplate để xây dựng Query và Criteria động.
- Tích hợp thao tác tùy chỉnh vào repository bằng fragment.
- Tránh phụ thuộc vòng giữa repository và fragment implementation.
- Nhận biết khi nào cần mở rộng QueryCreator hoặc adapter thay vì lọc dữ liệu thủ công.

## 1. Ba cách truy cập và mở rộng

| Cách tiếp cận | Vai trò | Nên dùng khi |
|---|---|---|
| Derived query | Spring phân tích tên phương thức và tạo truy vấn | Điều kiện đơn giản, ổn định, từ khóa được hỗ trợ |
| KeyValueTemplate / KeyValueOperations | Gọi API KeyValue và tự tạo Query/Criteria | Điều kiện động, thao tác nhiều bước hoặc cần quyền kiểm soát trực tiếp |
| Custom repository fragment | Đóng gói truy vấn tùy chỉnh sau interface repository | Logic đặc thù cần nằm trong hợp đồng repository và được tái sử dụng |

Các cách này có thể cùng tồn tại trong một repository. Một repository có thể có phương thức `findByStatus`, kế thừa một fragment cho tìm kiếm nâng cao và dùng các thao tác CRUD cơ bản từ `CrudRepository`.

## 2. Khi nào dùng derived query?

Derived query là lựa chọn gọn cho truy vấn có cấu trúc rõ ràng. Spring phân tích tên phương thức, phân giải property path và chuyển predicate thành query thông qua QueryCreator đã cấu hình.

Ví dụ entity:

~~~java
import java.math.BigDecimal;

import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("products")
public class Product {

    @Id
    private String id;

    private String name;
    private String category;
    private String status;
    private BigDecimal price;

    protected Product() {
    }

    public Product(
            String id,
            String name,
            String category,
            String status,
            BigDecimal price) {
        this.id = id;
        this.name = name;
        this.category = category;
        this.status = status;
        this.price = price;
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

    public String getStatus() {
        return status;
    }

    public BigDecimal getPrice() {
        return price;
    }
}
~~~

Repository:

~~~java
import java.math.BigDecimal;
import java.util.List;

import org.springframework.data.repository.CrudRepository;

public interface ProductRepository
        extends CrudRepository<Product, String> {

    List<Product> findByStatus(String status);

    List<Product> findByCategoryAndStatus(
        String category,
        String status
    );

    List<Product> findByStatusAndPriceGreaterThanEqual(
        String status,
        BigDecimal minimumPrice
    );
}
~~~

Các phương thức này diễn đạt điều kiện trực tiếp qua tên:

- `findByStatus`: bằng trên thuộc tính status.
- `findByCategoryAndStatus`: cả category và status phải khớp.
- `findByStatusAndPriceGreaterThanEqual`: status khớp và price lớn hơn hoặc bằng ngưỡng.

### Ưu điểm

- Interface cho thấy rõ các truy vấn mà repository cung cấp.
- Không cần viết lớp implementation riêng.
- Dễ gọi từ service và dễ mock trong unit test.
- Spring quản lý việc phân tích tên phương thức và tạo query.

### Khi nào không nên kéo dài tên phương thức?

Nếu tên phương thức có nhiều nhánh AND/OR, nhiều tham số tùy chọn hoặc biểu thức nghiệp vụ phức tạp, tên method trở nên khó đọc. Ngoài ra, từ khóa query derivation phụ thuộc QueryCreator và QueryEngine của store. Danh sách keyword chung của Spring Data không bảo đảm mọi adapter đều hỗ trợ tất cả.

Với Map repositories, hãy xác nhận QueryCreator được cấu hình và QueryEngine có thể thực thi dạng query được tạo. Khi một điều kiện không được hỗ trợ, cân nhắc dùng Query API hoặc mở rộng có chủ đích.

## 3. Khi nào dùng KeyValueTemplate trực tiếp?

KeyValueTemplate cung cấp API cấp thấp hơn repository. Ứng dụng có thể inject interface `KeyValueOperations` để tránh phụ thuộc trực tiếp vào lớp triển khai:

~~~java
import java.math.BigDecimal;
import java.util.List;

import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.data.keyvalue.core.query.Criteria;
import org.springframework.data.keyvalue.core.query.Query;
import org.springframework.stereotype.Service;

@Service
public class ProductLookupService {

    private final KeyValueOperations operations;

    public ProductLookupService(KeyValueOperations operations) {
        this.operations = operations;
    }

    public List<Product> findActiveProducts(BigDecimal minimumPrice) {
        Query query = new Query(
            Criteria.where("status").is("ACTIVE")
                .and("price").gte(minimumPrice)
        );

        return operations.find(query, Product.class);
    }
}
~~~

Template dùng metadata của `Product.class` để xác định keyspace, còn Query/Criteria mô tả điều kiện trên các thuộc tính của entity.

### Truy vấn động theo bộ lọc

Một trường hợp phù hợp với Template là khi tham số bộ lọc có thể có hoặc không:

~~~java
public record ProductFilter(
    String category,
    BigDecimal minimumPrice
) {
}
~~~

Service có thể thêm điều kiện chỉ khi người dùng cung cấp giá trị:

~~~java
public List<Product> search(ProductFilter filter) {
    Criteria criteria = Criteria.where("status").is("ACTIVE");

    if (filter.category() != null && !filter.category().isBlank()) {
        criteria = criteria.and("category").is(filter.category());
    }

    if (filter.minimumPrice() != null) {
        criteria = criteria.and("price").gte(filter.minimumPrice());
    }

    return operations.find(new Query(criteria), Product.class);
}
~~~

Nếu dùng derived query cho mọi tổ hợp bộ lọc tùy chọn, số lượng phương thức có thể tăng nhanh. Với Criteria động, service chỉ thêm điều kiện thật sự cần thiết.

### Khi nào Template phù hợp?

- Bộ lọc thay đổi theo đầu vào.
- Cần tạo Query/Criteria tại runtime.
- Cần gọi trực tiếp `insert`, `update`, `delete`, `count` hoặc các thao tác KeyValue khác.
- Logic chỉ được dùng trong một service và không cần công bố như một khả năng của repository.
- Cần kiểm soát rõ cách kết hợp điều kiện.

### Điểm cần cân nhắc

Dùng Template trực tiếp khiến service biết nhiều hơn về API lưu trữ và tên thuộc tính query. Nếu cùng truy vấn được dùng ở nhiều service hoặc là một phần hợp đồng của ProductRepository, hãy cân nhắc đưa nó vào custom repository fragment.

Template cũng không tự làm cho truy vấn nhanh hơn. MapKeyValueAdapter có thể phải duyệt các object trong bộ nhớ để đánh giá Criteria. Với adapter khác, khả năng đẩy điều kiện xuống store phụ thuộc implementation.

## 4. Khi nào tạo custom repository fragment?

Custom repository fragment cho phép thêm hành vi tùy chỉnh vào repository mà vẫn giữ interface làm điểm truy cập. Fragment hữu ích khi truy vấn:

- Có nhiều điều kiện động hoặc quy tắc nghiệp vụ riêng.
- Được dùng ở nhiều nơi và nên có một API thống nhất.
- Cần phối hợp nhiều thao tác hoặc gọi KeyValueOperations.
- Không phù hợp để biểu diễn bằng tên phương thức.

Repository infrastructure phải scan package chứa repository. Với Map store, cấu hình thường bắt đầu bằng:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.map.repository.config.EnableMapRepositories;

@Configuration
@EnableMapRepositories(basePackages = "com.example.catalog")
public class MapRepositoryConfiguration {
}
~~~

Đặt repository interface và fragment implementation trong phạm vi package được phát hiện theo quy ước của cấu hình này, hoặc điều chỉnh scan khi dự án tổ chức package khác.

### Bước 1: Khai báo fragment interface

~~~java
import java.math.BigDecimal;
import java.util.List;

public interface ProductSearch {

    List<Product> searchActive(
        String category,
        BigDecimal minimumPrice
    );
}
~~~

Fragment interface mô tả hành vi mà repository muốn bổ sung.

### Bước 2: Viết implementation

Theo quy ước mặc định, implementation dùng tên fragment interface cộng hậu tố `Impl`:

~~~java
import java.math.BigDecimal;
import java.util.List;

import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.data.keyvalue.core.query.Criteria;
import org.springframework.data.keyvalue.core.query.Query;

public class ProductSearchImpl implements ProductSearch {

    private final KeyValueOperations operations;

    public ProductSearchImpl(KeyValueOperations operations) {
        this.operations = operations;
    }

    @Override
    public List<Product> searchActive(
            String category,
            BigDecimal minimumPrice) {

        Criteria criteria = Criteria.where("status").is("ACTIVE");

        if (category != null && !category.isBlank()) {
            criteria = criteria.and("category").is(category);
        }

        if (minimumPrice != null) {
            criteria = criteria.and("price").gte(minimumPrice);
        }

        return operations.find(new Query(criteria), Product.class);
    }
}
~~~

Implementation nhận `KeyValueOperations` qua constructor. Nó không cần tự tạo adapter hoặc template, do Spring đã quản lý bean lưu trữ.

### Bước 3: Kết hợp fragment với repository

~~~java
import java.math.BigDecimal;
import java.util.List;

import org.springframework.data.repository.CrudRepository;

public interface ProductRepository
        extends CrudRepository<Product, String>, ProductSearch {

    List<Product> findByStatus(String status);

    List<Product> findByCategoryAndStatus(
        String category,
        String status
    );

    List<Product> findByStatusAndPriceGreaterThanEqual(
        String status,
        BigDecimal minimumPrice
    );
}
~~~

Repository hiện có ba loại khả năng:

- CRUD từ `CrudRepository`.
- Derived query từ các phương thức `findBy...`.
- Truy vấn động từ fragment `ProductSearch`.

Spring Data kết hợp fragment implementation vào repository proxy khi tạo repository bean.

### Quy ước tìm implementation

Theo quy ước mặc định, Spring tìm implementation có tên fragment interface cộng hậu tố `Impl`. Ví dụ:

- Fragment interface: `ProductSearch`.
- Implementation: `ProductSearchImpl`.

Implementation cần nằm trong phạm vi package mà repository infrastructure có thể phát hiện. Nếu đổi hậu tố hoặc cấu hình scan, hãy kiểm tra quy tắc tìm custom implementation của phiên bản Spring Data đang dùng.

Không nên đặt tên implementation chung chung như `ProductRepositoryImpl` khi muốn mở rộng theo fragment nếu dự án đang dùng composition theo fragment. Tên theo fragment giúp tách từng phần mở rộng và kết hợp nhiều fragment rõ ràng hơn.

Spring Data cũng hỗ trợ custom implementation cho toàn repository theo quy ước cũ dựa trên tên repository interface. Với thiết kế mới, fragment riêng thường dễ ghép nhiều phần mở rộng và tránh một lớp implementation lớn chứa mọi hành vi. Nếu cần thay đổi hành vi nền tảng cho nhiều repository cùng lúc, hãy kiểm tra khả năng cấu hình custom repository base class của repository factory đang dùng.

## 5. Tránh phụ thuộc vòng trong custom fragment

Một lỗi dễ gặp là inject chính `ProductRepository` vào `ProductSearchImpl`:

~~~java
// Không nên làm theo cách này.
public class ProductSearchImpl implements ProductSearch {

    private final ProductRepository repository;

    public ProductSearchImpl(ProductRepository repository) {
        this.repository = repository;
    }
}
~~~

Fragment implementation là một phần cấu thành ProductRepository. Inject lại repository vào chính fragment có thể tạo phụ thuộc vòng khi Spring khởi tạo bean.

Nếu fragment cần truy cập dữ liệu, hãy inject `KeyValueOperations` hoặc một service độc lập phù hợp. Khi cần gọi một hành vi dùng chung, tách hành vi đó thành bean riêng để repository và fragment cùng phụ thuộc vào bean đó.

## 6. So sánh ba cách tiếp cận

| Tiêu chí | Derived query | Template trực tiếp | Custom fragment |
|---|---|---|---|
| Nơi khai báo | Repository interface | Service hoặc component | Fragment interface |
| Nơi viết logic | Spring tạo từ tên method | Service tự tạo Query/Criteria | Fragment implementation |
| Điều kiện động | Hạn chế khi có nhiều tổ hợp | Linh hoạt | Linh hoạt |
| Khả năng tái sử dụng | Qua repository method | Tùy cách tổ chức service | Qua repository API |
| Mức độ gắn với KeyValue API | Thấp | Cao hơn | Cao trong implementation, thấp ở caller |
| Phù hợp với | Truy vấn đơn giản | Truy vấn cục bộ hoặc thao tác trực tiếp | Logic truy vấn đặc thù, tái sử dụng |

### Quy tắc lựa chọn nhanh

- Dùng **derived query** khi điều kiện ngắn, ổn định và được QueryCreator hỗ trợ.
- Dùng **Template trực tiếp** khi service cần tạo query động hoặc gọi API KeyValue mà không cần công bố thành repository method.
- Dùng **custom fragment** khi logic phức tạp cần gắn vào repository interface và được tái sử dụng.
- Nếu nhiều repository cần cùng một hành vi cơ sở, cân nhắc custom repository base class; cấu hình base class phụ thuộc repository infrastructure và phiên bản store.

## 7. Khi nào cần mở rộng QueryCreator hoặc adapter?

Custom fragment có thể tổ chức logic ứng dụng, nhưng không tự bổ sung khả năng native cho storage engine. Nếu truy vấn cần một toán tử mà QueryEngine không hỗ trợ, có ba hướng:

1. **Dùng Query/Criteria hiện có:** nếu QueryEngine đã hỗ trợ điều kiện cần thiết, tạo query trực tiếp qua Template.
2. **Viết logic ở custom fragment:** phù hợp với tập dữ liệu nhỏ hoặc nghiệp vụ cần phối hợp nhiều bước. Cần cân nhắc việc đọc toàn bộ dữ liệu rồi lọc trong Java.
3. **Mở rộng QueryCreator/QueryEngine hoặc adapter:** phù hợp khi cần toán tử mới ở tầng truy vấn hoặc muốn tận dụng khả năng native của store.

Không nên tải toàn bộ keyspace về Java chỉ để mô phỏng một truy vấn có thể được thực hiện hiệu quả hơn ở storage engine. Với Map adapter, duyệt dữ liệu có thể chấp nhận được trong ví dụ học tập hoặc dữ liệu nhỏ; với dữ liệu lớn, chi phí bộ nhớ và thời gian cần được đo lường.

### Giữ QueryCreator và QueryEngine tương thích

QueryCreator tạo cấu trúc query; QueryEngine đánh giá cấu trúc đó. Nếu thay QueryCreator để tạo loại Predicate mới nhưng QueryEngine không biết cách diễn giải, truy vấn sẽ không chạy đúng.

Tương tự, custom fragment dùng KeyValueOperations vẫn chịu khả năng và giới hạn của adapter bên dưới. Tách logic vào fragment không biến adapter thành một database có index hoặc transaction.

## 8. Kiểm thử theo từng lớp

Nên kiểm thử ba lớp riêng:

**Derived query:** tạo repository context với adapter thực tế, lưu dữ liệu mẫu và xác nhận phương thức suy diễn trả đúng kết quả. Kiểm tra cả keyword, kiểu dữ liệu và trường hợp biên.

**Template trực tiếp:** kiểm tra Criteria được tạo theo từng tổ hợp filter. Bổ sung trường hợp filter null, chuỗi rỗng, giá trị biên và không có kết quả.

**Custom fragment:** kiểm tra fragment implementation thông qua repository được Spring tạo để xác nhận việc ghép fragment và wiring đúng. Có thể kiểm thử riêng implementation nếu chỉ cần xác minh logic xây dựng query.

Ví dụ kiểm thử fragment qua repository:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.math.BigDecimal;
import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class ProductSearchTests {

    @Autowired
    private ProductRepository products;

    @Test
    void searchActiveFiltersByCategoryAndMinimumPrice() {
        products.save(new Product(
            "P-01", "Keyboard Pro", "KEYBOARD",
            "ACTIVE", new BigDecimal("1200000")
        ));

        products.save(new Product(
            "P-02", "Keyboard Mini", "KEYBOARD",
            "ACTIVE", new BigDecimal("500000")
        ));

        products.save(new Product(
            "P-03", "Mouse Pro", "ACCESSORY",
            "ACTIVE", new BigDecimal("300000")
        ));

        List<Product> result = products.searchActive(
            "KEYBOARD",
            new BigDecimal("1000000")
        );

        assertEquals(1, result.size());
        assertEquals("P-01", result.get(0).getId());
    }
}
~~~

Ví dụ giả định test đã cấu hình Map repository và dữ liệu test được cô lập. Với Map adapter, hãy làm sạch keyspace giữa các test hoặc tạo application context/store riêng để test không phụ thuộc thứ tự chạy.

## 9. Những lỗi thường gặp

**Dùng derived query cho bộ lọc có quá nhiều tổ hợp.** Tên method dài và khó hiểu. Chuyển phần điều kiện động sang Template hoặc fragment.

**Dùng Template ở nhiều service với cùng logic.** Điều kiện bị lặp và có thể lệch nhau. Đóng gói thành fragment hoặc service dùng chung.

**Tạo fragment nhưng implementation không được phát hiện.** Kiểm tra tên hậu tố, package scan và cấu hình repository.

**Inject repository vào chính fragment của repository đó.** Có thể tạo phụ thuộc vòng. Inject KeyValueOperations hoặc một collaborator độc lập.

**Cho rằng fragment mở rộng khả năng của adapter.** Fragment chỉ tổ chức logic; toán tử truy vấn vẫn phải được QueryEngine hỗ trợ.

**Lọc toàn bộ dữ liệu trong Java mà không đánh giá chi phí.** Cách này có thể phù hợp với Map nhỏ, nhưng không nên mặc định dùng cho tập dữ liệu lớn.

**Bỏ qua khác biệt phiên bản.** QueryCreator, QueryEngine và cấu hình Map repositories có thể khác giữa các phiên bản Spring Data. Kiểm tra API mà dự án đang dùng.

## 10. Tự kiểm tra

1. Khi nào derived query là lựa chọn phù hợp nhất?
2. Vì sao KeyValueTemplate phù hợp với bộ lọc có nhiều điều kiện tùy chọn?
3. Custom repository fragment bổ sung hành vi vào repository theo cách nào?
4. Với fragment interface `ProductSearch`, tên implementation mặc định là gì?
5. Vì sao không nên inject ProductRepository vào ProductSearchImpl?
6. Custom fragment có thể làm QueryEngine hỗ trợ một toán tử mới mà không cần mở rộng engine không?
7. Khi nào nên mở rộng QueryCreator hoặc adapter?
8. Vì sao không nên đọc toàn bộ keyspace rồi lọc trong Java cho mọi truy vấn?

**Gợi ý trả lời:** derived query phù hợp điều kiện đơn giản và được hỗ trợ; Template tạo Criteria động; fragment kết hợp interface và implementation vào repository proxy; implementation mặc định là ProductSearchImpl; inject repository có thể tạo vòng phụ thuộc; fragment không tự mở rộng engine; cần mở rộng khi thiếu toán tử hoặc muốn dùng native store; lọc toàn bộ có chi phí bộ nhớ và thời gian.

## Kết luận

Derived query phù hợp với điều kiện đơn giản, Template phù hợp với truy vấn động hoặc thao tác KeyValue trực tiếp, còn custom repository fragment giúp đóng gói logic đặc thù thành một phần của repository API. Hãy chọn theo độ phức tạp và nhu cầu tái sử dụng, giữ fragment implementation phụ thuộc vào KeyValueOperations thay vì chính repository, và nhớ rằng khả năng truy vấn cuối cùng vẫn do QueryCreator, QueryEngine và adapter quyết định.

