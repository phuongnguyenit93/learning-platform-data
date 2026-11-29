# Tạo điều kiện bằng Predicate với bộ máy truy vấn hỗ trợ

Spring Data KeyValue cho phép đóng gói điều kiện truy vấn trong một KeyValueQuery rồi chuyển điều kiện đó đến QueryEngine do adapter sử dụng. Khi query engine hỗ trợ java.util.function.Predicate, ứng dụng có thể viết điều kiện bằng lambda hoặc method reference, sau đó dùng KeyValueOperations để tìm, đếm hoặc kiểm tra sự tồn tại của entity phù hợp.

Điểm quan trọng là kiểu điều kiện trong KeyValueQuery phải tương thích với query engine. PredicateQueryEngine xử lý các truy vấn chứa Java Predicate; SpELQueryEngine xử lý điều kiện SpEL. Việc tạo một lambda đúng kiểu Java chưa đủ nếu adapter đang được cấu hình với engine chỉ hiểu một dạng criteria khác.

## Vai trò của KeyValueQuery và QueryEngine

Các thành phần có trách nhiệm riêng:

| Thành phần | Vai trò |
|---|---|
| Predicate&lt;T&gt; | Mô tả điều kiện trả về true hoặc false cho một đối tượng |
| KeyValueQuery&lt;T&gt; | Đóng gói criteria cùng tùy chọn sort, offset và giới hạn số hàng |
| QueryEngine | Diễn giải criteria và thực thi truy vấn trên adapter |
| PredicateQueryEngine | Query engine thực thi KeyValueQuery có criteria là Java Predicate |
| KeyValueAdapter | Cung cấp dữ liệu trong keyspace cho query engine |
| KeyValueOperations | API để ứng dụng gọi find, count và exists |
| KeyValueTemplate | Triển khai KeyValueOperations, điều phối truy vấn xuống adapter |

Luồng xử lý khái quát:

~~~mermaid
flowchart TD
    A["Java Predicate"] --> B["KeyValueQuery"]
    B --> C["KeyValueOperations"]
    C --> D["KeyValueTemplate"]
    D --> E["KeyValueAdapter"]
    E --> F["PredicateQueryEngine"]
    F --> G["Lấy value trong keyspace"]
    G --> H["Đánh giá Predicate"]
    H --> I["Kết quả phù hợp"]
~~~

Query engine là thành phần quyết định cách criteria được diễn giải. Adapter có thể cung cấp query engine mặc định hoặc được cấu hình với engine khác. Vì vậy, cần chọn engine tương ứng với loại criteria mà ứng dụng tạo ra.

## Cấu hình adapter dùng PredicateQueryEngine

Ví dụ sau cấu hình MapKeyValueAdapter với PredicateQueryEngine, sau đó tạo KeyValueTemplate và công bố bean dưới interface KeyValueOperations:

~~~java
import java.util.concurrent.ConcurrentHashMap;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.keyvalue.core.KeyValueAdapter;
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.data.keyvalue.core.KeyValueTemplate;
import org.springframework.data.keyvalue.core.PredicateQueryEngine;
import org.springframework.data.map.MapKeyValueAdapter;
import org.springframework.data.map.repository.config.EnableMapRepositories;

@Configuration
@EnableMapRepositories(basePackages = "com.example.catalog")
public class KeyValueConfiguration {

    @Bean
    KeyValueAdapter keyValueAdapter() {
        return new MapKeyValueAdapter(
                ConcurrentHashMap.class,
                new PredicateQueryEngine()
        );
    }

    @Bean
    KeyValueOperations keyValueTemplate(KeyValueAdapter adapter) {
        return new KeyValueTemplate(adapter);
    }
}
~~~

Constructor của MapKeyValueAdapter nhận loại Map nền và query engine. Trong ví dụ, ConcurrentHashMap là cấu trúc lưu trữ, còn PredicateQueryEngine là thành phần thực thi criteria dạng Predicate. Nếu dùng một adapter khác, hãy kiểm tra adapter đó có hỗ trợ hoặc cho phép đăng ký query engine tương ứng hay không.

Tài liệu Template API mô tả SpELQueryEngine là lựa chọn mặc định khi không tùy chỉnh query engine. Do đó, khi muốn truyền Java Predicate qua KeyValueQuery, hãy cấu hình engine tương thích như ví dụ. Không dùng một predicate lambda với adapter đang chỉ được cấu hình cho criteria SpEL.

## Khai báo entity mẫu

Giả sử ứng dụng quản lý sản phẩm:

~~~java
import java.math.BigDecimal;

import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("products")
public class Product {

    @Id
    private String id;

    private String category;
    private BigDecimal price;
    private boolean active;

    public String getId() {
        return id;
    }

    public String getCategory() {
        return category;
    }

    public BigDecimal getPrice() {
        return price;
    }

    public boolean isActive() {
        return active;
    }

    // Constructor và setter được lược bỏ.
}
~~~

Metadata @KeySpace("products") cho biết namespace của entity. Khi truy vấn với kiểu Product.class, KeyValueTemplate dùng mapping metadata để xác định keyspace và chỉ trả về các phần tử có thể gán cho kiểu được yêu cầu.

## Tạo Predicate bằng lambda

Một Java Predicate nhận một đối tượng và trả về giá trị boolean. Ví dụ, tìm sản phẩm đang hoạt động thuộc danh mục books và có giá không vượt quá giới hạn:

~~~java
import java.math.BigDecimal;
import java.util.function.Predicate;

Predicate<Product> criteria = product ->
        product.isActive()
        && "books".equals(product.getCategory())
        && product.getPrice().compareTo(new BigDecimal("500000")) <= 0;
~~~

Có thể tách điều kiện thành các predicate nhỏ để tái sử dụng và kết hợp bằng and, or hoặc negate:

~~~java
Predicate<Product> active = Product::isActive;
Predicate<Product> inBooks = product -> "books".equals(product.getCategory());
Predicate<Product> affordable =
        product -> product.getPrice().compareTo(new BigDecimal("500000")) <= 0;

Predicate<Product> criteria = active.and(inBooks).and(affordable);
~~~

Cách kết hợp này giúp điều kiện dài dễ đọc hơn và cho phép kiểm thử từng phần. Predicate nên tập trung vào việc kiểm tra dữ liệu, không thay đổi trạng thái của entity hoặc thực hiện side effect trong logic nghiệp vụ.

## Đóng gói Predicate trong KeyValueQuery

Sau khi tạo điều kiện, truyền predicate vào constructor của KeyValueQuery:

~~~java
import java.util.function.Predicate;

import org.springframework.data.keyvalue.core.query.KeyValueQuery;

KeyValueQuery<Predicate<Product>> query =
        new KeyValueQuery<>(criteria);
~~~

KeyValueQuery giữ criteria và cũng cung cấp các thuộc tính truy vấn khác như sort, offset và số hàng tối đa. Kiểu generic của query phản ánh loại criteria mà query engine cần xử lý.

Sau đó, dùng KeyValueOperations.find để lấy các sản phẩm phù hợp:

~~~java
Iterable<Product> products = operations.find(query, Product.class);
~~~

Kết quả là một Iterable&lt;Product&gt;. Nếu không có phần tử khớp, API trả về iterable rỗng. Có thể chuyển thành List khi ứng dụng cần truy cập theo chỉ số hoặc xử lý nhiều lần, nhưng cần cân nhắc lượng dữ liệu được giữ trong bộ nhớ.

## Tìm, đếm và kiểm tra tồn tại

Một query có thể được dùng cho nhiều mục đích:

~~~java
Iterable<Product> matches = operations.find(query, Product.class);

long total = operations.count(query, Product.class);

boolean anyMatch = operations.exists(query, Product.class);
~~~

- find(query, Product.class) trả về các entity khớp điều kiện.
- count(query, Product.class) trả về số entity khớp điều kiện.
- exists(query, Product.class) cho biết có ít nhất một entity phù hợp hay không.

Nếu chỉ cần biết có kết quả hay không, dùng exists thay vì lấy toàn bộ danh sách. Nếu cần số lượng, dùng count thay vì tải entity rồi tự đếm. Cả ba thao tác đều nhận cùng một kiểu KeyValueQuery, giúp tránh việc định nghĩa lại điều kiện ở nhiều nơi.

## Phân trang và sắp xếp

KeyValueQuery có các tùy chọn skip, limit và orderBy. Ví dụ về cách biểu diễn offset và giới hạn:

~~~java
KeyValueQuery<Predicate<Product>> query =
        new KeyValueQuery<>(criteria)
                .skip(0)
                .limit(20);
~~~

Khả năng áp dụng sort phụ thuộc vào sort accessor và query engine được cấu hình. Nếu cần sắp xếp theo thuộc tính entity, hãy xác minh adapter có sort accessor tương thích và kiểm thử kết quả trên phiên bản đang dùng. Đừng giả định mọi query engine tùy chỉnh đều hỗ trợ cùng kiểu sort.

Khi phân trang, nên chọn một thứ tự xác định và có tiêu chí phụ duy nhất nếu nhiều phần tử có cùng giá trị sort. Offset pagination cũng có thể dịch chuyển kết quả khi dữ liệu thay đổi giữa các lần gọi. Predicate chỉ xác định phần tử khớp điều kiện; nó không tự tạo snapshot ổn định cho nhiều trang.

## Predicate trực tiếp và query method của Repository

Hai cách sử dụng có thể cùng dựa trên cơ chế Predicate nhưng khác cách tạo criteria:

| Cách dùng | Cách tạo điều kiện | Điểm gọi |
|---|---|---|
| Template trực tiếp | Ứng dụng tự tạo java.util.function.Predicate và bọc trong KeyValueQuery | operations.find(query, Product.class) |
| Derived query của Map Repository | PredicateQueryCreator phân tích tên phương thức và tham số | repository.findByCategoryAndActiveTrue(...) |

Map repositories mặc định dùng PredicateQueryCreator để tạo điều kiện từ tên phương thức. Ví dụ:

~~~java
import java.util.List;

import org.springframework.data.keyvalue.repository.KeyValueRepository;

public interface ProductRepository
        extends KeyValueRepository<Product, String> {

    List<Product> findByCategoryAndActiveTrue(String category);
}
~~~

Tên phương thức được phân tích thành property path và các điều kiện. Query engine phải hiểu được kiểu criteria do query creator tạo ra. Nếu tùy chỉnh QueryCreator hoặc QueryEngine qua @EnableMapRepositories, hai thành phần phải tương thích với nhau; cấu hình lệch kiểu criteria có thể khiến truy vấn thất bại khi khởi tạo hoặc thực thi.

## Phân biệt Java Predicate và Querydsl Predicate

Tên Predicate cũng xuất hiện trong Querydsl, nhưng đó là một API khác:

- java.util.function.Predicate&lt;T&gt; là interface Java có phương thức test(T), dùng trực tiếp với PredicateQueryEngine và KeyValueQuery.
- com.querydsl.core.types.Predicate là kiểu điều kiện của Querydsl, được dùng với QuerydslPredicateExecutor và phần tích hợp QuerydslKeyValuePredicateExecutor.

Querydsl integration của Spring Data KeyValue sử dụng CollQuery để áp dụng predicate lên dữ liệu dạng collection. PredicateQueryEngine của Template và Querydsl Predicate Executor là hai đường thực thi khác nhau. Không truyền một Querydsl Predicate vào KeyValueQuery đang được cấu hình cho java.util.function.Predicate nếu chưa có lớp chuyển đổi hoặc query engine tương thích.

## SpELQueryEngine và PredicateQueryEngine

| Tiêu chí | SpELQueryEngine | PredicateQueryEngine |
|---|---|---|
| Criteria | Biểu thức Spring Expression Language | java.util.function.Predicate |
| Cách viết | Chuỗi biểu thức như price <= 500000 | Lambda hoặc method reference |
| Đóng gói | KeyValueQuery&lt;String&gt; hoặc criteria SpEL tương ứng | KeyValueQuery&lt;Predicate&lt;Product&gt;&gt; |
| Điều kiện sử dụng | Adapter có SpELQueryEngine | Adapter có PredicateQueryEngine |
| Điểm cần chú ý | Truy cập thuộc tính theo yêu cầu SpEL, thường cần getter/setter | Predicate phải kiểm tra đúng kiểu đối tượng và xử lý null rõ ràng |

Ví dụ SpEL:

~~~java
KeyValueQuery<String> query =
        new KeyValueQuery<>("category == 'books' && active == true");

Iterable<Product> products = operations.find(query, Product.class);
~~~

Ví dụ Predicate:

~~~java
Predicate<Product> criteria =
        product -> "books".equals(product.getCategory()) && product.isActive();

KeyValueQuery<Predicate<Product>> query = new KeyValueQuery<>(criteria);
Iterable<Product> products = operations.find(query, Product.class);
~~~

Hai đoạn mã biểu diễn cùng ý định nghiệp vụ nhưng dùng hai loại criteria khác nhau. Chỉ dùng dạng phù hợp với query engine được đăng ký trên adapter.

## Giới hạn và lưu ý hiệu năng

Predicate giúp biểu diễn điều kiện linh hoạt bằng Java, nhưng không đồng nghĩa với một truy vấn được đẩy xuống backend như SQL. Với Map adapter, cần xem xét chi phí đánh giá predicate trên tập dữ liệu trong keyspace và không giả định có index cho mọi thuộc tính.

Một số điểm cần kiểm tra:

1. **Kích thước keyspace:** điều kiện càng phải xét nhiều value thì chi phí truy vấn càng tăng.
2. **Tính null-safe:** getter có thể trả về null; predicate cần xử lý rõ trước khi gọi phương thức trên giá trị đó.
3. **Kiểu dữ liệu:** dùng phép so sánh phù hợp, ví dụ BigDecimal.compareTo cho tiền thay vì so sánh chuỗi.
4. **Side effect:** tránh sửa object hoặc trạng thái bên ngoài trong Predicate.test, vì query engine có thể đánh giá nhiều lần hoặc theo thứ tự không được đảm bảo.
5. **Thread safety:** không chia sẻ predicate có trạng thái mutable giữa nhiều truy vấn đồng thời nếu chưa có đồng bộ phù hợp.
6. **Sort và paging:** xác minh sort accessor, thứ tự kết quả và hành vi khi dữ liệu thay đổi giữa các trang.
7. **Backend khác:** query engine và adapter riêng có thể có cách tối ưu hoặc giới hạn khác; phải kiểm thử với backend thật.

Nếu predicate được đánh giá trong ứng dụng trên toàn bộ value, một truy vấn nhỏ về số lượng kết quả vẫn có thể cần xét nhiều phần tử. Với dữ liệu lớn hoặc truy vấn thường xuyên, cân nhắc adapter có query engine tận dụng khả năng lọc/index của backend, hoặc mô hình dữ liệu hỗ trợ truy cập trực tiếp hơn.

## Kiểm thử Predicate query

Một kiểm thử nên tạo dữ liệu bao gồm cả trường hợp khớp và không khớp:

| ID | Category | Price | Active | Kết quả mong đợi |
|---|---|---:|---|---|
| P-01 | books | 120000 | true | Khớp |
| P-02 | books | 650000 | true | Không khớp vì vượt giới hạn giá |
| P-03 | games | 180000 | true | Không khớp vì khác danh mục |
| P-04 | books | 200000 | false | Không khớp vì không hoạt động |

Kiểm tra ít nhất các trường hợp:

1. find trả đúng P-01.
2. count trả về 1.
3. exists trả về true.
4. Predicate không khớp phần tử nào thì find trả iterable rỗng và exists trả false.
5. Giá trị thuộc tính null được xử lý theo quy tắc của predicate.
6. Query engine được cấu hình là PredicateQueryEngine; chạy cùng query với SpELQueryEngine để xác nhận không dùng nhầm criteria.
7. Nếu có sort hoặc paging, kiểm tra thứ tự, offset, giới hạn và dữ liệu thay đổi giữa các lần gọi.

Kiểm thử tích hợp nên khởi tạo adapter, template và mapping context như môi trường chạy thật. Một unit test chỉ kiểm tra lambda không chứng minh cấu hình query engine hoặc keyspace đã đúng.

## Tài liệu tham khảo

- [Template API - Spring Data KeyValue](https://docs.spring.io/spring-data/keyvalue/reference/keyvalue/template.html)
- [Map Repositories - Spring Data KeyValue](https://docs.spring.io/spring-data/keyvalue/reference/keyvalue/repository/map-repositories.html)
- [PredicateQueryEngine API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/PredicateQueryEngine.html)
- [KeyValueOperations API](https://docs.spring.io/spring-data/keyvalue/docs/current/api/org/springframework/data/keyvalue/core/KeyValueOperations.html)

## Kết luận

Để truy vấn bằng Predicate qua Template, hãy tạo java.util.function.Predicate, bọc nó trong KeyValueQuery và gọi find, count hoặc exists qua KeyValueOperations. Adapter phải dùng PredicateQueryEngine hoặc query engine khác hiểu đúng kiểu criteria đó. Hãy phân biệt Predicate này với SpEL criteria và Querydsl Predicate, xử lý null rõ ràng, tránh side effect trong lambda và kiểm thử chi phí truy vấn trên quy mô dữ liệu thực tế.
