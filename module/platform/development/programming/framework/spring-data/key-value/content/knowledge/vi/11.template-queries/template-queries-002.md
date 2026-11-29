# Kết nối KeyValueQuery với QueryEngine tương ứng

Trong Spring Data KeyValue, `KeyValueQuery` mô tả điều kiện truy vấn, còn `QueryEngine` chịu trách nhiệm diễn giải điều kiện đó và thực thi trên dữ liệu do `KeyValueAdapter` quản lý. Ba thành phần phối hợp với nhau để cùng một API truy vấn có thể làm việc trên các kiểu kho lưu trữ khác nhau.

Điểm quan trọng là kiểu tiêu chí mà query mang theo phải tương thích với QueryEngine được cấu hình. Ví dụ, query chứa biểu thức SpEL cần engine hiểu SpEL; query chứa Predicate cần engine xử lý Predicate. Nếu chọn nhầm cặp, query có thể không được thực thi hoặc lỗi khi chạy.

## 1. Vai trò của từng thành phần

| Thành phần | Trách nhiệm |
|---|---|
| `KeyValueQuery<T>` | Đóng gói tiêu chí truy vấn, sắp xếp, offset và giới hạn số dòng |
| `QueryEngine<ADAPTER, CRITERIA, SORT>` | Chuyển tiêu chí và sort thành thao tác thực thi phù hợp với adapter |
| `KeyValueAdapter` | Đọc, ghi, đếm và xóa dữ liệu trong backing store |
| `KeyValueTemplate` | Cung cấp API `KeyValueOperations`, nhận query và chuyển thao tác xuống adapter |
| `QueryCreator` | Tạo query từ tên method repository hoặc cấu trúc truy vấn của Spring Data |

`QueryEngine` là lớp trừu tượng có các tham số kiểu cho adapter, criteria và sort. Engine đọc thông tin từ `KeyValueQuery`, xác định keyspace, áp dụng điều kiện, thứ tự và giới hạn kết quả rồi trả về các đối tượng phù hợp.

Luồng truy vấn trực tiếp thường có dạng:

~~~mermaid
flowchart TD
    A[Ứng dụng tạo KeyValueQuery] --> B[KeyValueTemplate.find]
    B --> C[KeyValueAdapter.find]
    C --> D[QueryEngine]
    D --> E[Đọc tiêu chí, sort, offset, rows]
    E --> F[Thực thi trên keyspace]
    F --> G[(Backing store)]
    G --> H[Kết quả theo kiểu entity]
    H --> I[Ứng dụng]
~~~

Trong triển khai dựa trên `AbstractKeyValueAdapter`, adapter giữ một QueryEngine và ủy quyền các thao tác `find` và `count` cho engine đó. Vì vậy, cấu hình engine thường được thực hiện khi tạo adapter hoặc thông qua cấu hình repository, tùy đường tích hợp đang sử dụng.

## 2. KeyValueQuery đóng gói tiêu chí

`KeyValueQuery<T>` có tham số generic `T` là kiểu tiêu chí truy vấn, không phải kiểu entity. Với query dùng biểu thức SpEL, tiêu chí có kiểu `String`:

~~~java
import org.springframework.data.keyvalue.core.query.KeyValueQuery;

KeyValueQuery<String> query =
    new KeyValueQuery<>("lastname == 'targaryen'");
~~~

Ở đây, biểu thức yêu cầu tìm các đối tượng có thuộc tính `lastname` bằng `targaryen`. Kiểu entity chỉ được truyền khi thực thi query:

~~~java
Iterable<Person> people = operations.find(query, Person.class);
~~~

Kiểu `Person.class` giúp Spring Data phân giải keyspace và kiểu kết quả. Query không tự mang thông tin về một entity cụ thể.

Ngoài tiêu chí, `KeyValueQuery` có thể chứa sort, offset và số dòng cần lấy:

~~~java
import org.springframework.data.domain.Sort;
import org.springframework.data.keyvalue.core.query.KeyValueQuery;

KeyValueQuery<String> query =
    new KeyValueQuery<>("lastname == 'targaryen'");

query.setSort(Sort.by(Sort.Direction.DESC, "age"));
query.setOffset(0);
query.setRows(20);

Iterable<Person> people = operations.find(query, Person.class);
~~~

`offset` là số phần tử bỏ qua; `rows` là số phần tử tối đa cần đọc. Giá trị âm biểu thị không giới hạn tương ứng. Engine phải hỗ trợ sort và phân trang theo hợp đồng của nó; không nên giả định mọi adapter có cách thực thi giống nhau.

## 3. Dùng SpELQueryEngine cho truy vấn SpEL

Khi sử dụng `KeyValueTemplate` trực tiếp, engine mặc định thường dùng để xử lý query là `SpELQueryEngine`. Engine này diễn giải tiêu chí SpEL trong `KeyValueQuery`.

Ví dụ entity có các thuộc tính cần truy vấn:

~~~java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("people")
public class Person {

    @Id
    private String id;

    private String lastname;
    private int age;

    protected Person() {
    }

    public Person(String id, String lastname, int age) {
        this.id = id;
        this.lastname = lastname;
        this.age = age;
    }

    public String getId() {
        return id;
    }

    public String getLastname() {
        return lastname;
    }

    public void setLastname(String lastname) {
        this.lastname = lastname;
    }

    public int getAge() {
        return age;
    }

    public void setAge(int age) {
        this.age = age;
    }
}
~~~

Cấu hình adapter Map với engine SpEL tường minh:

~~~java
import java.util.concurrent.ConcurrentHashMap;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.keyvalue.core.KeyValueAdapter;
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.data.keyvalue.core.KeyValueTemplate;
import org.springframework.data.keyvalue.core.SpelQueryEngine;
import org.springframework.data.map.MapKeyValueAdapter;

@Configuration
class KeyValueConfiguration {

    @Bean
    KeyValueAdapter keyValueAdapter() {
        return new MapKeyValueAdapter(
            ConcurrentHashMap.class,
            new SpelQueryEngine()
        );
    }

    @Bean
    KeyValueOperations keyValueOperations(KeyValueAdapter adapter) {
        return new KeyValueTemplate(adapter);
    }
}
~~~

Sau đó có thể thực hiện truy vấn:

~~~java
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.data.keyvalue.core.query.KeyValueQuery;

public class PersonFinder {

    private final KeyValueOperations operations;

    public PersonFinder(KeyValueOperations operations) {
        this.operations = operations;
    }

    public Iterable<Person> findTargaryens() {
        KeyValueQuery<String> query =
            new KeyValueQuery<>("lastname == 'targaryen'");

        return operations.find(query, Person.class);
    }
}
~~~

Với SpEL, các thuộc tính được truy vấn hoặc dùng để sort cần có getter và setter phù hợp để bộ máy biểu thức truy cập. Nếu biểu thức dùng tên thuộc tính sai hoặc entity không cung cấp accessor cần thiết, truy vấn có thể không hoạt động như mong muốn.

Cấu hình trên chỉ minh họa đường dùng Map adapter với SpEL engine cho thao tác qua template. Khi dùng repository Map với query creator mặc định, hãy xem phần tiếp theo để bảo đảm engine tương thích với loại query mà repository tạo.

## 4. PredicateQueryEngine trong Map repositories

Map repositories có cơ chế tạo query từ tên method. Trong cấu hình mặc định hiện đại, `PredicateQueryCreator` tạo tiêu chí dạng `Predicate`; `PredicateQueryEngine` là engine xử lý query dựa trên Predicate.

Ví dụ repository:

~~~java
import java.util.List;

import org.springframework.data.keyvalue.repository.KeyValueRepository;

public interface PersonRepository
        extends KeyValueRepository<Person, String> {

    List<Person> findByLastname(String lastname);

    List<Person> findByAgeGreaterThan(int age);
}
~~~

Khi gọi `findByLastname("targaryen")`, Spring Data phân tích tên method và tham số, tạo query dạng Predicate, rồi chuyển query đến QueryEngine tương ứng. Ứng dụng không cần tự tạo `KeyValueQuery` cho các derived query này.

Cấu hình Map repository cơ bản:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.map.repository.config.EnableMapRepositories;

@Configuration
@EnableMapRepositories
class MapRepositoryConfiguration {
}
~~~

Cấu hình mặc định đã cung cấp cặp query creator và engine phù hợp. Chỉ cần tùy chỉnh khi có yêu cầu cụ thể về cách tạo hoặc thực thi query.

## 5. Tùy chỉnh QueryEngineFactory và QueryCreator

Khi cần thay đổi cách Map repository tạo hoặc thực thi query, `@EnableMapRepositories` cung cấp các thuộc tính `queryCreator` và `queryEngineFactory`. Hai cấu hình này phải tương thích: QueryCreator tạo loại tiêu chí nào thì QueryEngine phải biết xử lý loại tiêu chí đó.

Ví dụ factory tạo PredicateQueryEngine:

~~~java
import org.springframework.data.keyvalue.core.PredicateQueryEngine;
import org.springframework.data.keyvalue.core.QueryEngine;
import org.springframework.data.keyvalue.core.QueryEngineFactory;

public class PredicateQueryEngineFactory implements QueryEngineFactory {

    @Override
    public QueryEngine<?, ?, ?> create() {
        return new PredicateQueryEngine();
    }
}
~~~

Kết nối factory với query creator:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.keyvalue.repository.query.PredicateQueryCreator;
import org.springframework.data.map.repository.config.EnableMapRepositories;

@Configuration
@EnableMapRepositories(
    queryCreator = PredicateQueryCreator.class,
    queryEngineFactory = PredicateQueryEngineFactory.class
)
class PredicateMapRepositoryConfiguration {
}
~~~

Factory được cấu hình qua annotation; theo hợp đồng `QueryEngineFactory`, implementation cần constructor không tham số hoặc constructor nhận `SortAccessor` khi cấu hình sort accessor tương ứng. Ví dụ trên chủ động ghép `PredicateQueryCreator` với `PredicateQueryEngine`.

Nếu thay query creator sang loại tạo tiêu chí SpEL nhưng vẫn dùng PredicateQueryEngine, hai thành phần sẽ không tương thích. Ngược lại, engine SpEL không thể tự diễn giải một Predicate Java nếu không có hỗ trợ tương ứng.

Không cần tạo factory tùy chỉnh chỉ để lặp lại mặc định. Hãy giữ cấu hình đơn giản khi query method hiện có đáp ứng nhu cầu và chỉ thay đổi engine khi đã xác định rõ loại tiêu chí, sort và hành vi cần hỗ trợ.

## 6. Phân biệt truy vấn Template và truy vấn Repository

Hai đường truy vấn có chung adapter nhưng cách tạo query khác nhau:

| Khía cạnh | KeyValueTemplate | Map Repository |
|---|---|---|
| Cách tạo query | Ứng dụng tạo `KeyValueQuery` trực tiếp | Spring Data tạo query từ tên method hoặc cơ chế query được cấu hình |
| Kiểu tiêu chí thường gặp | SpEL expression trong `KeyValueQuery<String>` | Predicate từ `PredicateQueryCreator` |
| Engine tương ứng | `SpELQueryEngine` | `PredicateQueryEngine` |
| Điểm gọi | `operations.find(query, Person.class)` | `repository.findByLastname(...)` |
| Mức kiểm soát | Kiểm soát trực tiếp criteria, sort, offset và rows | API gọn theo nghiệp vụ và method repository |

Không nên dùng query string SpEL rồi truyền vào engine chỉ xử lý Predicate. Hãy xác định query được tạo ở đâu trước khi chọn engine.

## 7. Giới hạn thực thi và hiệu năng

QueryEngine thống nhất cách diễn giải query, nhưng không tự biến một Map thành cơ sở dữ liệu có chỉ mục. Hiệu năng phụ thuộc adapter và cách engine duyệt dữ liệu:

- **Quét dữ liệu:** Map adapter có thể phải duyệt các phần tử trong keyspace để đánh giá điều kiện. Chi phí tăng theo số lượng phần tử.
- **Sort:** nếu không có cấu trúc dữ liệu đã sắp xếp phù hợp, engine có thể phải sắp xếp kết quả sau khi đọc.
- **Phân trang:** offset lớn có thể vẫn cần duyệt qua nhiều phần tử trước khi trả về các dòng cần lấy.
- **Truy cập thuộc tính:** SpEL yêu cầu accessor phù hợp; việc đánh giá biểu thức có chi phí riêng.
- **Tính năng native:** adapter cho kho bên ngoài có thể dùng QueryEngine riêng để tận dụng khả năng truy vấn native, nhưng chỉ hỗ trợ các toán tử mà store cung cấp.

Với truy vấn SpEL chạy thường xuyên, có thể xem xét bật biên dịch biểu thức bằng tùy chọn JVM `-Dspring.expression.compiler.mode=IMMEDIATE`. Hãy đo hiệu năng trước và sau khi thay đổi trong môi trường tương ứng. Không nên bật tối ưu này chỉ vì thấy query chậm nếu nguyên nhân chính là phải quét toàn bộ Map.

Nếu hệ thống cần lọc dữ liệu lớn, join, aggregation hoặc chỉ mục phức tạp, hãy đánh giá adapter và kho lưu trữ chuyên dụng thay vì mở rộng quá nhiều logic trong Map QueryEngine.

## 8. Những lỗi cấu hình thường gặp

**QueryCreator và QueryEngine không tương thích.** QueryCreator tạo Predicate nhưng engine chỉ hiểu SpEL, hoặc ngược lại. Hãy kiểm tra kiểu criteria mà creator tạo và loại engine nhận.

**Dùng nhầm query string.** `KeyValueQuery<String>` với SpEL không phải cùng loại với `KeyValueQuery<Predicate<?>>`. Kiểu generic phản ánh criteria, không phải entity.

**Thiếu getter/setter khi dùng SpEL.** Query hoặc sort không truy cập được thuộc tính. Hãy bổ sung accessor theo yêu cầu mapping/SpEL.

**Nhầm QueryEngine với KeyValueTemplate.** Template cung cấp API thao tác; adapter giữ và ủy quyền truy vấn cho engine phù hợp. Không cấu hình engine bằng cách truyền nó vào constructor của `KeyValueTemplate` nếu API đang dùng không có constructor đó.

**Giả định query luôn có chỉ mục.** Query chạy được không có nghĩa nó được thực thi bằng index. Hãy đo số lượng bản ghi, sort và offset với dữ liệu gần môi trường thực tế.

## 9. Checklist kết nối query và engine

- [ ] Xác định query được tạo trực tiếp bằng Template hay từ Repository method.
- [ ] Xác định kiểu tiêu chí: SpEL, Predicate hoặc định dạng riêng của adapter.
- [ ] Chọn QueryEngine có khả năng xử lý đúng kiểu tiêu chí đó.
- [ ] Với adapter kế thừa `AbstractKeyValueAdapter`, cấu hình engine qua adapter.
- [ ] Với Map repositories, ghép `queryCreator` và `queryEngineFactory` tương thích.
- [ ] Truyền đúng kiểu entity khi gọi `find`, `count` hoặc `exists`.
- [ ] Kiểm tra getter/setter nếu dùng SpEL cho query hoặc sort.
- [ ] Kiểm thử sort, offset và rows trên adapter thực tế.
- [ ] Đo hiệu năng với kích thước keyspace dự kiến.

Khi kết nối đúng `KeyValueQuery` với `QueryEngine`, ứng dụng tách được phần mô tả điều kiện khỏi phần thực thi trên store. Template giữ API truy vấn trực tiếp, repository tạo query từ phương thức, adapter kết nối engine với dữ liệu; mỗi thành phần có trách nhiệm rõ ràng và có thể được thay thế theo nhu cầu lưu trữ.

