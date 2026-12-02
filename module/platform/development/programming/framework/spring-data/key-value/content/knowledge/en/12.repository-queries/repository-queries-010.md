# Vai trò PredicateQueryCreator và khác biệt với SpelQueryCreator

## Bối cảnh

Spring Data KeyValue hỗ trợ truy vấn dẫn xuất từ tên phương thức repository. Khi khai báo `findByEmail`, `findByAgeGreaterThan` hoặc `findByEmailAndActiveTrue`, Spring Data phân tích tên phương thức thành các điều kiện và chuyển chúng thành một `KeyValueQuery` để query engine thực thi trên keyspace.

Hai thành phần thường được nhắc đến trong quá trình này là `PredicateQueryCreator` và `SpelQueryCreator`. Cả hai đều tạo truy vấn từ `PartTree` và tham số của phương thức, nhưng biểu diễn điều kiện theo hai cách khác nhau:

- `PredicateQueryCreator` tạo `KeyValueQuery` chứa một `java.util.function.Predicate`.
- `SpelQueryCreator` tạo `KeyValueQuery` chứa một `SpelExpression`.

Sự khác biệt này kéo theo query engine, cách truy cập property và yêu cầu cấu hình khác nhau. Với Map repositories hiện nay, `PredicateQueryCreator` là mặc định. `SpelQueryCreator` vẫn là lựa chọn có thể cấu hình khi ứng dụng cần duy trì hoặc chủ động sử dụng cách thực thi dựa trên SpEL.

Module `SPRING_DATA_KEY_VALUE` giúp thực hành entity, keyspace, `KeyValueTemplate`, repository, truy vấn và adapter. Bài này tập trung vào vai trò của query creator, cách nó phối hợp với query engine và những điểm cần kiểm tra khi chọn hoặc chuyển đổi giữa Predicate và SpEL.

## 1. Repository method được chuyển thành truy vấn như thế nào?

Ví dụ entity `Customer`:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("customers")
public class Customer {

    @Id
    private String id;

    private String email;
    private int age;
    private boolean active;

    protected Customer() {
    }

    public Customer(String id, String email, int age, boolean active) {
        this.id = id;
        this.email = email;
        this.age = age;
        this.active = active;
    }

    public String getId() {
        return id;
    }

    public String getEmail() {
        return email;
    }

    public int getAge() {
        return age;
    }

    public boolean isActive() {
        return active;
    }

    public void setEmail(String email) {
        this.email = email;
    }

    public void setAge(int age) {
        this.age = age;
    }

    public void setActive(boolean active) {
        this.active = active;
    }
}
```

Repository khai báo các phương thức tìm kiếm:

```java
import java.util.List;
import org.springframework.data.repository.CrudRepository;

public interface CustomerRepository
        extends CrudRepository<Customer, String> {

    List<Customer> findByEmail(String email);

    List<Customer> findByAgeGreaterThan(int minimumAge);

    List<Customer> findByEmailAndActiveTrue(String email);
}
```

Khi Spring Data khởi tạo repository, hạ tầng query derivation phân tích phần tên phương thức sau `By` thành `PartTree`. `PartTree` mô tả property, toán tử và cách kết hợp điều kiện. `ParameterAccessor` cung cấp các giá trị được truyền vào khi gọi phương thức. Query creator dùng hai đầu vào này để tạo `KeyValueQuery`.

Ví dụ, `findByEmailAndActiveTrue` được phân tích thành điều kiện so sánh property `email` với tham số, kết hợp điều kiện property `active` là `true`. Tên phương thức mô tả ý định tìm kiếm; query creator quyết định cách biểu diễn điều kiện đó cho query engine.

## 2. Phân biệt QueryCreator và QueryEngine

Hai thành phần có trách nhiệm khác nhau:

| Thành phần | Trách nhiệm | Đầu vào và đầu ra |
| --- | --- | --- |
| `PartTree` | Mô tả cấu trúc điều kiện được phân tích từ tên repository method | Tên phương thức → các `Part`, nhóm `And`/`Or`, sort |
| `ParameterAccessor` | Cung cấp giá trị đối số của phương thức truy vấn | Đối số lúc gọi method → iterator/giá trị tham số |
| `QueryCreator` | Chuyển `PartTree` và tham số thành criteria có kiểu cụ thể | `PartTree` + `ParameterAccessor` → `KeyValueQuery` |
| `QueryEngine` | Thực thi criteria và sort trên keyspace thông qua adapter | Criteria + sort + keyspace → kết quả hoặc count |
| `KeyValueAdapter` | Cung cấp thao tác với store cụ thể | Đọc value trong keyspace và cung cấp dữ liệu cho engine |

Query creator không trực tiếp đọc Map hoặc database. Query engine không phân tích tên repository method. Hai phần phải dùng cùng một kiểu criteria: engine phải hiểu được criteria mà creator tạo ra.

```mermaid
flowchart TD
    A[Repository method] --> B[PartTree]
    A --> C[ParameterAccessor]
    B --> D[QueryCreator]
    C --> D
    D --> E[KeyValueQuery]
    E --> F[QueryEngine]
    F --> G[KeyValueAdapter]
    G --> H[Keyspace và các value]
    H --> I[Kết quả truy vấn]
```

## 3. PredicateQueryCreator hoạt động như thế nào?

`PredicateQueryCreator` kế thừa `AbstractQueryCreator` và tạo `KeyValueQuery` dựa trên `Predicate<?>`. Mỗi điều kiện trong `PartTree` được chuyển thành một predicate; các điều kiện `And` được kết hợp bằng `Predicate.and`, còn các nhánh `Or` được kết hợp bằng `Predicate.or`.

Ví dụ repository:

```java
List<Customer> findByEmailAndActiveTrue(String email);
```

Ở mức khái niệm, creator tạo một điều kiện tương đương:

```java
Predicate<Customer> criteria = customer ->
        email.equals(customer.getEmail()) && customer.isActive();
```

Đây là cách diễn đạt logic để hiểu ý nghĩa truy vấn, không phải đoạn mã mà ứng dụng phải tự viết hoặc chính xác là implementation nội bộ của Spring Data. `PredicateQueryCreator` tạo criteria từ metadata property và các tham số thực tế.

`PredicateQueryEngine` là engine tương ứng. Nó nhận `Predicate<?>`, comparator dùng để sắp xếp, offset, số dòng và keyspace; sau đó thực thi truy vấn trên `KeyValueAdapter`. Predicate biểu diễn điều kiện bằng Java API thay vì một chuỗi biểu thức SpEL.

### Đặc điểm của Predicate

- Điều kiện được biểu diễn bằng đối tượng `Predicate`, có thể kết hợp theo logic `and` và `or`.
- Giá trị tìm kiếm đến từ `ParameterAccessor` của repository method.
- Không cần tạo một chuỗi SpEL để mô tả mỗi điều kiện dẫn xuất.
- Query engine phải hỗ trợ criteria kiểu Predicate.
- Khả năng truy vấn vẫn phụ thuộc adapter. Với Map adapter, việc đánh giá predicate có thể phải duyệt các value trong keyspace; predicate không tự tạo index.

Predicate là một interface Java, không phải câu truy vấn SQL hay lệnh native gửi tới database. Việc dùng Predicate không đồng nghĩa với truy vấn được thực thi ở phía máy chủ hoặc được tối ưu bằng chỉ mục.

## 4. SpelQueryCreator hoạt động như thế nào?

`SpelQueryCreator` cũng nhận `PartTree` và `ParameterAccessor`, nhưng tạo `KeyValueQuery<SpelExpression>`. Creator chuyển các property path, toán tử và tham số thành một biểu thức SpEL. Biểu thức được phân tích thành `SpelExpression` để engine thực thi.

Ví dụ repository:

```java
List<Customer> findByAgeGreaterThan(int minimumAge);
```

Biểu thức được tạo có ý nghĩa tương đương với điều kiện `age > giá_trị_tham_số`. Creator sử dụng giá trị tham số từ `ParameterAccessor` để xây dựng criteria. Ứng dụng vẫn gọi repository method bình thường; không cần tự nối tên property và input thành một chuỗi SpEL.

`SpelQueryEngine` là engine tương ứng. Criteria được chuyển qua `SpelCriteria`, một đối tượng giữ `SpelExpression` và `EvaluationContext`, rồi engine đánh giá biểu thức trên value trong keyspace. Cách tiếp cận này sử dụng cơ chế expression evaluation của Spring Framework.

### Đặc điểm của SpEL

- Criteria là `SpelExpression`, không phải `Predicate<?>`.
- `SpelCriteria` mang biểu thức cùng `EvaluationContext` tới query processor.
- Việc đọc property dựa trên cơ chế property access của SpEL.
- Khi truy vấn hoặc sắp xếp property bằng SpEL, tài liệu Spring Data KeyValue yêu cầu entity có getter và setter phù hợp.
- SpEL hỗ trợ cách biểu diễn biểu thức linh hoạt, nhưng phải chú ý cú pháp, kiểu dữ liệu và evaluation context.

Không nên nhầm `SpelQueryCreator` với việc nhận một chuỗi SpEL tùy ý từ client. Creator này vẫn bắt đầu từ tên repository method và tham số đã khai báo. Rủi ro ghép input trực tiếp vào expression thường xuất hiện ở luồng tự xây dựng `KeyValueQuery<String>` hoặc expression động không kiểm soát.

## 5. So sánh hai cách tạo query

| Tiêu chí | `PredicateQueryCreator` | `SpelQueryCreator` |
| --- | --- | --- |
| Kiểu criteria | `Predicate<?>` | `SpelExpression` |
| Query engine tương ứng | `PredicateQueryEngine` | `SpelQueryEngine` |
| Cách kết hợp điều kiện | Kết hợp Predicate bằng `and`/`or` | Tạo biểu thức SpEL từ các phần của `PartTree` |
| Giá trị tham số | Được dùng khi tạo predicate | Được dùng khi tạo expression từ `PartTree` |
| Property access | Theo cơ chế property path của Predicate/query engine | Theo cơ chế property access của SpEL |
| Sắp xếp | Có thể dùng `SortAccessor` và `PropertyPathComparator` | Có thể dùng `SpelSortAccessor` và `SpelPropertyComparator` |
| Getter/setter | Phụ thuộc cách property path được truy cập và mapping | Tài liệu yêu cầu getter/setter khi query hoặc sort property bằng SpEL |
| Điểm cần lưu ý | Không phải truy vấn native hoặc index tự động | Cần quản lý SpEL expression và evaluation context đúng cách |

Hai cách có chung mục tiêu: chuyển tên repository method thành criteria để tìm dữ liệu. Chúng khác nhau ở biểu diễn criteria và engine chịu trách nhiệm đánh giá criteria đó.

## 6. PredicateQueryCreator là mặc định của Map repositories hiện nay

Với các phiên bản Spring Data KeyValue hiện hành, `@EnableMapRepositories` mặc định dùng `PredicateQueryCreator`. Tài liệu API ghi nhận query creator này từ Spring Data KeyValue 3.3 và thuộc tính `queryCreator` của `@EnableMapRepositories` có mặc định là `PredicateQueryCreator` từ 3.3.1.

Cấu hình cơ bản vì thế có thể giữ đơn giản:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.map.repository.config.EnableMapRepositories;

@Configuration
@EnableMapRepositories
class KeyValueRepositoryConfiguration {
}
```

Với cấu hình mặc định, Spring Data sử dụng cặp query creator và query engine tương thích cho Map repositories. Khi tự thay một thành phần, phải bảo đảm engine hiểu kiểu criteria mà creator tạo ra.

Các tài liệu của những nhánh Spring Data KeyValue cũ từng mô tả `SpelQueryCreator` là mặc định. Vì vậy, khi đọc tutorial cũ hoặc nâng cấp phiên bản, cần đối chiếu release train thực tế được Spring Boot quản lý thay vì sao chép mặc định từ một tài liệu khác phiên bản.

## 7. Cấu hình SpelQueryCreator khi cần

Nếu ứng dụng cần giữ cách tạo query dựa trên SpEL, hãy cấu hình cả `SpelQueryCreator` và một `QueryEngineFactory` tạo `SpelQueryEngine` tương ứng.

Ví dụ factory:

```java
import org.springframework.data.keyvalue.core.QueryEngine;
import org.springframework.data.keyvalue.core.QueryEngineFactory;
import org.springframework.data.keyvalue.core.SpelQueryEngine;

public class SpelQueryEngineFactory implements QueryEngineFactory {

    @Override
    public QueryEngine<?, ?, ?> create() {
        return new SpelQueryEngine();
    }
}
```

Khai báo cấu hình repository:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.keyvalue.repository.query.SpelQueryCreator;
import org.springframework.data.map.repository.config.EnableMapRepositories;

@Configuration
@EnableMapRepositories(
        queryCreator = SpelQueryCreator.class,
        queryEngineFactory = SpelQueryEngineFactory.class
)
class SpelRepositoryConfiguration {
}
```

Factory ở ví dụ là một class công khai có constructor không tham số để hạ tầng cấu hình có thể khởi tạo. `QueryEngineFactory` cũng cho phép factory nhận `SortAccessor` qua constructor khi cần tùy chỉnh việc sắp xếp.

Không cấu hình `SpelQueryCreator` cùng một engine chỉ xử lý `Predicate<?>`. Tương tự, không đưa `Predicate<?>` vào `SpelQueryEngine`. Khi đổi creator, phải đổi hoặc xác nhận engine hỗ trợ đúng loại `KeyValueQuery` được tạo.

## 8. QueryCreator của repository khác với truy vấn trực tiếp qua KeyValueTemplate

`PredicateQueryCreator` và `SpelQueryCreator` là thành phần tạo truy vấn dẫn xuất từ tên repository method. Trong khi đó, `KeyValueTemplate` cho phép ứng dụng tự tạo `KeyValueQuery` và truyền vào `find`.

Ví dụ truy vấn trực tiếp bằng SpEL:

```java
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.data.keyvalue.core.query.KeyValueQuery;

public Iterable<Customer> findActiveCustomers(KeyValueOperations operations) {
    KeyValueQuery<String> query = new KeyValueQuery<>("active == true");
    return operations.find(query, Customer.class);
}
```

Trong luồng template này, criteria là chuỗi biểu thức và query engine được adapter cấu hình sẽ quyết định cách thực thi. Với cấu hình query engine mặc định dành cho template, tài liệu KeyValue mô tả `SpELQueryEngine` cho các truy vấn SpEL trực tiếp.

Do đó, việc Map repository hiện dùng `PredicateQueryCreator` không có nghĩa mọi truy vấn qua `KeyValueTemplate` đều tự động trở thành Predicate. Repository derivation và template query là hai đường sử dụng API khác nhau, dù cùng đi qua `KeyValueOperations`, adapter và query engine.

## 9. Khác biệt trong sắp xếp và property access

Query method có thể chứa phần sắp xếp, ví dụ:

```java
List<Customer> findByActiveTrueOrderByAgeDesc();
```

Query creator đưa thông tin sort vào `KeyValueQuery`. Query engine dùng `SortAccessor` để chuyển `Sort` thành comparator phù hợp:

- Predicate path có thể sử dụng `PropertyPathComparator`, comparator lấy giá trị theo `PropertyPath`.
- SpEL path có thể sử dụng `SpelPropertyComparator`, comparator dựa trên `SpelExpression`.

Khi dùng SpEL, cần bảo đảm entity có getter và setter theo yêu cầu property access của SpEL. Với Predicate, cần bảo đảm property path hợp lệ theo metadata entity và cơ chế truy cập của query engine. Không nên giả định hai engine có cùng hành vi với property lồng nhau, giá trị null, kiểu dữ liệu hoặc sort.

Sắp xếp trên Map adapter thường phải so sánh các value trong bộ nhớ. Nó không tự tạo index hoặc bảo đảm thứ tự được duy trì khi ghi. Hãy kiểm thử với dữ liệu thật và xác nhận adapter đang dùng hỗ trợ property path cùng sort direction cần thiết.

## 10. Toán tử và khả năng tương thích

Tên repository method được phân tích thành `Part` theo quy tắc của Spring Data Commons. Tuy nhiên, khả năng thực thi mỗi loại `Part` còn phụ thuộc query creator và query engine đang cấu hình.

Các ví dụ phổ biến:

| Repository method | Ý nghĩa điều kiện |
| --- | --- |
| `findByEmail(String email)` | Property `email` bằng tham số |
| `findByAgeGreaterThan(int age)` | Property `age` lớn hơn tham số |
| `findByEmailAndActiveTrue(String email)` | Email khớp và active là true |

Bảng trên minh họa cú pháp query method; không thay thế việc xác minh operator trên phiên bản và engine cụ thể. Một số toán tử, xử lý ignore-case, null hoặc property path có thể khác nhau giữa các creator. Khi chuyển engine, hãy kiểm thử từng method quan trọng thay vì chỉ kiểm tra repository khởi tạo thành công.

## 11. Hiệu năng và giới hạn thực thi

Predicate và SpEL đều là criteria được query engine đánh giá trên dữ liệu thuộc keyspace. Với Map adapter, truy vấn theo property thường phải duyệt các value và đánh giá điều kiện trong bộ nhớ. Vì vậy:

- Predicate không tự động nhanh hơn SpEL trong mọi workload.
- SpEL có chi phí phân tích/đánh giá expression; tài liệu Spring Data KeyValue khuyến nghị cân nhắc compiled SpEL expression khi dùng SpEL.
- Sort có thể cần duyệt và sắp xếp kết quả trong bộ nhớ.
- `PredicateQueryEngine` hoặc `SpelQueryEngine` không tự bổ sung index cho Map store.
- Adapter khác có thể cung cấp query engine riêng để chuyển criteria sang native query hoặc khả năng truy vấn của backend.

Hãy đo hiệu năng trên adapter thực tế, với số lượng entity, độ sâu property path, điều kiện lọc và sort gần với workload của ứng dụng. Không chọn creator chỉ dựa trên tên gọi hoặc giả định rằng Predicate luôn được backend tối ưu.

## 12. An toàn khi xử lý tham số

Với repository-derived query, tham số method được cung cấp qua `ParameterAccessor`; query creator dùng các giá trị đó để tạo criteria. Đây là luồng phù hợp hơn so với việc nhận một chuỗi expression tùy ý từ HTTP request.

Nếu dùng truy vấn trực tiếp bằng SpEL qua `KeyValueTemplate`, không nối input không tin cậy vào query text:

```java
// Không nên: input được chèn trực tiếp vào biểu thức.
String expression = "email == '" + emailFromRequest + "'";
KeyValueQuery<String> query = new KeyValueQuery<>(expression);
```

Hãy ưu tiên repository method có tham số hoặc một API query có cơ chế bind giá trị được phiên bản đang dùng hỗ trợ. Không giả định `KeyValueQuery` có placeholder kiểu SQL nếu API không cung cấp hợp đồng đó. Đồng thời, giới hạn property, toán tử và sort mà client được phép chọn.

Điểm cần phân biệt: `SpelQueryCreator` tạo SpEL từ `PartTree` và tham số method; đây không giống việc tự ghép chuỗi SpEL từ input tùy ý. Dù vậy, vẫn cần kiểm thử các giá trị biên và property access của entity.

## 13. Quy trình chọn và kiểm thử QueryCreator

Khi xây dựng repository, có thể theo quy trình sau:

1. Xác định phiên bản Spring Data KeyValue do dependency management của project sử dụng.
2. Kiểm tra query creator mặc định của `@EnableMapRepositories` trong phiên bản đó.
3. Liệt kê repository method và các loại `Part` đang dùng.
4. Chọn cặp query creator/query engine tương thích.
5. Kiểm tra property access, getter/setter và nested path cần thiết.
6. Viết test cho từng operator, giá trị null, kiểu dữ liệu, `And`/`Or` và sort.
7. Đo hiệu năng với số lượng value thực tế nếu truy vấn chạy trên Map adapter.
8. Khi nâng cấp hoặc đổi creator, chạy lại bộ test truy vấn để phát hiện khác biệt semantics.

Ví dụ kiểm thử repository:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.List;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class CustomerRepositoryQueryTest {

    @Autowired
    private CustomerRepository customers;

    @Test
    void derivesPredicateFromEmailAndActiveParts() {
        customers.save(new Customer(
                "customer-1", "an@example.com", 25, true));
        customers.save(new Customer(
                "customer-2", "an@example.com", 30, false));
        customers.save(new Customer(
                "customer-3", "binh@example.com", 28, true));

        List<Customer> result =
                customers.findByEmailAndActiveTrue("an@example.com");

        assertThat(result).extracting(Customer::getId)
                .containsExactly("customer-1");
    }
}
```

Ví dụ giả định test context đã bật Map repositories và dùng `Customer` cùng repository ở các phần trước. Trong project thực tế, hãy cô lập store giữa các test hoặc dùng ID riêng để không phụ thuộc thứ tự chạy.

## Kết luận

`PredicateQueryCreator` và `SpelQueryCreator` đều chuyển `PartTree` cùng tham số repository thành `KeyValueQuery`, nhưng chúng tạo criteria khác nhau. Predicate creator tạo `Predicate<?>` để `PredicateQueryEngine` thực thi; SpEL creator tạo `SpelExpression` để `SpelQueryEngine` đánh giá qua `SpelCriteria` và `EvaluationContext`.

Với Map repositories hiện nay, `PredicateQueryCreator` là mặc định từ Spring Data KeyValue 3.3.1. `SpelQueryCreator` vẫn có thể được cấu hình, nhưng phải đi cùng query engine hiểu SpEL criteria. Cần phân biệt query derivation của repository với truy vấn SpEL trực tiếp qua `KeyValueTemplate`, đồng thời kiểm tra operator, property access, sorting và hiệu năng trên adapter thực tế.

## Tài liệu tham khảo

- [Spring Data KeyValue — Map Repositories](https://docs.spring.io/spring-data/keyvalue/reference/keyvalue/repository/map-repositories.html)
- [PredicateQueryCreator API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/repository/query/PredicateQueryCreator.html)
- [SpelQueryCreator API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/repository/query/SpelQueryCreator.html)
- [PredicateQueryEngine API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/PredicateQueryEngine.html)
- [SpelQueryEngine API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/SpelQueryEngine.html)
- [EnableMapRepositories API](https://docs.spring.io/spring-data/keyvalue/docs/current/api/org/springframework/data/map/repository/config/EnableMapRepositories.html)
