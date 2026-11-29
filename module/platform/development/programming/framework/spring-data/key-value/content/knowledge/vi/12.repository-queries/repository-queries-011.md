# Phối hợp QueryCreator với QueryEngine để tránh sai kiểu tiêu chí

Trong Spring Data KeyValue, repository query thường đi qua hai bước: `QueryCreator` chuyển tên phương thức và tham số thành tiêu chí truy vấn; `QueryEngine` diễn giải tiêu chí đó để tìm dữ liệu qua adapter. Hai thành phần phải thống nhất về kiểu tiêu chí. Nếu creator tạo `Predicate` nhưng engine chỉ hiểu biểu thức SpEL dạng `String`, repository có thể lỗi khi thực thi hoặc trả kết quả sai.

Nguyên tắc thiết kế là xác định kiểu criteria mà creator sinh ra trước, sau đó chọn engine có khả năng xử lý đúng kiểu đó. Với Map repositories tiêu chuẩn, cặp mặc định thường là `PredicateQueryCreator` và `PredicateQueryEngine`. Khi dùng SpEL trực tiếp qua `KeyValueTemplate`, hãy dùng engine SpEL tương ứng.

## 1. Vai trò của QueryCreator và QueryEngine

Hai thành phần nằm ở hai phía của hợp đồng truy vấn:

- **QueryCreator** hiểu cấu trúc truy vấn ở tầng repository, chẳng hạn tên method `findByLastnameAndAgeGreaterThan`, tên thuộc tính và các tham số.
- **QueryEngine** hiểu kiểu tiêu chí được tạo ra và biết cách áp dụng điều kiện đó lên dữ liệu do adapter quản lý.
- **KeyValueQuery** đóng gói tiêu chí cùng các thông tin như sort, offset và số dòng cần lấy.
- **KeyValueAdapter** kết nối engine với backing store.
- **Repository** hoặc **KeyValueTemplate** là điểm gọi API từ ứng dụng.

Luồng query method có thể hình dung như sau:

~~~mermaid
flowchart TD
    A[Caller gọi repository method] --> B[PartTree phân tích tên method]
    B --> C[QueryCreator tạo criteria]
    C --> D[KeyValueQuery]
    D --> E[QueryEngine tương thích]
    E --> F[KeyValueAdapter]
    F --> G[(Backing store)]
    G --> H[Kết quả theo kiểu entity]
~~~

Creator và engine không cần biết chi tiết nghiệp vụ của nhau, nhưng cần cùng hiểu một kiểu tiêu chí. Đây là hợp đồng quan trọng nhất khi tùy chỉnh truy vấn.

## 2. Kiểu tiêu chí nằm trong KeyValueQuery

Tham số generic của `KeyValueQuery<T>` mô tả kiểu criteria, không phải kiểu entity. Ví dụ:

~~~java
import java.util.function.Predicate;
import org.springframework.data.keyvalue.core.query.KeyValueQuery;

// Ví dụ một tiêu chí dạng Predicate
Predicate<Person> predicate = person -> person.getAge() >= 18;

// Tiêu chí là biểu thức SpEL
KeyValueQuery<String> spelQuery =
    new KeyValueQuery<>("lastname == 'targaryen'");
~~~

Hai ví dụ trên biểu diễn điều kiện theo hai cách khác nhau:

- `Predicate<Person>` là một predicate Java có thể kiểm tra đối tượng Person.
- `String` là biểu thức SpEL cần được phân tích và đánh giá bởi engine hỗ trợ SpEL.

Không thể xem hai kiểu tiêu chí này là thay thế trực tiếp cho nhau. Một engine được thiết kế để đánh giá Predicate không tự hiểu cú pháp SpEL; engine SpEL cũng không tự biết cách thực thi một Predicate Java bất kỳ.

Trong mã thực tế, kiểu generic cụ thể còn phụ thuộc API QueryCreator và adapter của phiên bản Spring Data đang dùng. Ví dụ trên minh họa sự khác nhau về bản chất của criteria; khi triển khai, hãy dùng đúng kiểu mà creator và engine tương ứng công bố.

## 3. Cặp mặc định của Map repositories

Map repository tạo query từ tên phương thức. Với cấu hình Map repositories tiêu chuẩn, Spring Data dùng creator tạo tiêu chí dạng Predicate và engine tương ứng để thực thi.

Ví dụ entity:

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

    public int getAge() {
        return age;
    }
}
~~~

Repository:

~~~java
import java.util.List;

import org.springframework.data.keyvalue.repository.KeyValueRepository;

public interface PersonRepository
        extends KeyValueRepository<Person, String> {

    List<Person> findByLastname(String lastname);

    List<Person> findByAgeGreaterThan(int age);
}
~~~

Bật Map repositories:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.map.repository.config.EnableMapRepositories;

@Configuration
@EnableMapRepositories
class MapRepositoryConfiguration {
}
~~~

Trong cấu hình mặc định, query method được phân tích thành tiêu chí phù hợp với engine của Map repository. Ứng dụng chỉ cần gọi repository:

~~~java
List<Person> adults = people.findByAgeGreaterThan(17);
~~~

Khi cần tùy chỉnh, annotation `@EnableMapRepositories` cung cấp các thuộc tính `queryCreator` và `queryEngineFactory`. Hãy giữ cặp mặc định nếu không có lý do rõ ràng để thay đổi.

## 4. Vì sao không ghép PredicateQueryCreator với SpELQueryEngine?

Giả sử repository dùng `PredicateQueryCreator`. Creator sẽ tạo tiêu chí kiểu Predicate từ method như `findByAgeGreaterThan`. Nếu cấu hình engine chỉ hiểu biểu thức SpEL, engine không thể diễn giải tiêu chí Predicate theo hợp đồng dự kiến.

Các triệu chứng có thể gặp tùy cách adapter và engine kiểm tra kiểu:

- Lỗi ép kiểu khi engine nhận criteria không đúng kiểu.
- Lỗi không hỗ trợ tiêu chí hoặc toán tử.
- Query method được tạo nhưng lỗi khi gọi.
- Kết quả rỗng hoặc không chính xác nếu adapter bỏ qua điều kiện không nhận diện được.

Chiều ngược lại cũng có vấn đề: một SpEL string query không thể được thực thi bởi engine chỉ biết đánh giá Predicate.

Bảng sau tóm tắt cách ghép:

| QueryCreator / nguồn query | Kiểu tiêu chí | QueryEngine phù hợp |
|---|---|---|
| `PredicateQueryCreator` của Map repository | Predicate | `PredicateQueryEngine` |
| Query SpEL tạo trực tiếp cho Template | String expression | `SpelQueryEngine` |
| Creator tùy chỉnh | Kiểu criteria do creator định nghĩa | Engine tùy chỉnh phải hiểu đúng kiểu đó |

Không chọn engine chỉ dựa trên tên repository hoặc loại adapter. Hãy kiểm tra kiểu tiêu chí thực tế được tạo ra và kiểu criteria mà engine hỗ trợ.

## 5. Truy vấn SpEL trực tiếp qua KeyValueTemplate là đường riêng

Một ứng dụng có thể dùng `KeyValueTemplate` để tạo query SpEL trực tiếp, song song với việc dùng repository cho query method. Ví dụ:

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

Ở đây ứng dụng tự tạo một `KeyValueQuery<String>` chứa biểu thức SpEL và gọi template/operations. Đường truy vấn này cần engine hỗ trợ SpEL, chẳng hạn `SpelQueryEngine` trong cấu hình Map adapter tương ứng.

Cấu hình adapter tường minh có thể tạo Map adapter với engine SpEL:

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
class SpelTemplateConfiguration {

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

Cấu hình trên dành cho đường Template dùng SpEL. Nếu cùng ứng dụng cũng bật Map repositories dùng Predicate query mặc định, không nên giả định một engine SpEL duy nhất sẽ thay thế engine Predicate của repository. Hãy cấu hình repository với cặp creator/engine tương thích, hoặc tổ chức hai đường truy vấn trên các adapter/template riêng biệt nếu chúng cần semantics khác nhau.

Ngoài ra, khi dùng SpEL, các thuộc tính được biểu thức tham chiếu cần có accessor mà bộ máy biểu thức có thể truy cập. Kiểm thử cả điều kiện lọc lẫn sort trên entity thực tế.

## 6. Tùy chỉnh QueryCreator và QueryEngineFactory

Khi query method mặc định chưa đáp ứng yêu cầu, có thể cung cấp QueryCreator và QueryEngineFactory tương ứng qua cấu hình repository. Factory tạo engine để adapter dùng khi thực thi query.

Với Map repositories, cặp Predicate mặc định là điểm xuất phát:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.keyvalue.repository.query.PredicateQueryCreator;
import org.springframework.data.map.repository.config.EnableMapRepositories;
import org.springframework.data.map.repository.config.PredicateQueryEngineFactory;

@Configuration
@EnableMapRepositories(
    queryCreator = PredicateQueryCreator.class,
    queryEngineFactory = PredicateQueryEngineFactory.class
)
class PredicateRepositoryConfiguration {
}
~~~

Cấu hình tường minh này làm rõ hai thành phần được ghép với nhau. Trong dự án thông thường, nếu không cần tùy chỉnh, chỉ cần `@EnableMapRepositories` là đủ vì các giá trị mặc định đã chọn cặp phù hợp.

Nếu tạo factory riêng, hãy triển khai đúng interface `QueryEngineFactory` của phiên bản Spring Data đang dùng. Factory phải trả về engine có kiểu criteria tương thích với QueryCreator. Một số phiên bản nhận thêm `SortAccessor` khi tạo engine; vì vậy, không sao chép chữ ký factory từ phiên bản khác mà chưa kiểm tra API đang dùng.

Tương tự, QueryCreator tùy chỉnh phải tuân thủ hợp đồng của Spring Data KeyValue phiên bản tương ứng. Đừng chỉ đổi thuộc tính `queryCreator` mà giữ nguyên engine cũ nếu kiểu criteria thay đổi.

## 7. Quy trình chọn cặp tương thích

Khi thêm hoặc sửa query infrastructure, có thể làm theo trình tự sau:

1. Xác định query đến từ tên method repository hay được tạo trực tiếp qua Template.
2. Xác định creator đang được cấu hình và kiểu criteria nó tạo ra.
3. Kiểm tra QueryEngine nhận kiểu criteria nào.
4. Kiểm tra factory tạo đúng engine và truyền các thành phần phụ trợ cần thiết như sort accessor.
5. Kiểm tra adapter hỗ trợ thao tác query, sort và giới hạn kết quả mà ứng dụng yêu cầu.
6. Viết integration test với dữ liệu khớp và không khớp để xác nhận điều kiện thực sự được áp dụng.

Không nên chỉ kiểm tra ứng dụng khởi động thành công. Một cấu hình sai có thể chỉ bộc lộ khi query method được gọi lần đầu.

## 8. Kiểm thử phát hiện sai kiểu criteria

Một integration test nên gọi query method qua repository thật để kiểm tra toàn bộ đường đi từ QueryCreator đến QueryEngine:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class PersonRepositoryQueryTest {

    @Autowired
    private PersonRepository people;

    @Test
    void queryCreatorAndEngineUseCompatibleCriteria() {
        people.save(new Person("p-1", "targaryen", 22));
        people.save(new Person("p-2", "stark", 19));
        people.save(new Person("p-3", "targaryen", 15));

        List<Person> result = people.findByAgeGreaterThan(18);

        assertThat(result)
            .extracting(Person::getId)
            .containsExactlyInAnyOrder("p-1", "p-2");
    }
}
~~~

Test này xác nhận điều kiện tuổi được áp dụng trên dữ liệu, không chỉ xác nhận repository trả về một danh sách. Có thể bổ sung các trường hợp:

- Điều kiện khớp nhiều entity.
- Không có entity nào khớp.
- Kết hợp nhiều điều kiện bằng AND/OR.
- Truy vấn với sort và Pageable.
- Dữ liệu chứa nhiều subtype hoặc keyspace khác nhau.
- Query SpEL trực tiếp qua Template nếu ứng dụng có dùng đường đó.

Nếu test lỗi do criteria type, kiểm tra cấu hình creator, factory và engine trước khi sửa query method. Nếu query chạy nhưng kết quả sai, kiểm tra adapter có thực thi đầy đủ điều kiện hay không.

## 9. Những lỗi phối hợp thường gặp

**Đổi QueryCreator nhưng quên đổi QueryEngine.** Creator tạo Predicate còn engine chỉ nhận String. Cần thay cả cặp hoặc giữ creator mặc định.

**Dùng query SpEL trong repository method.** Derived query method được tạo theo QueryCreator cấu hình cho repository; không tự động biến thành SpEL chỉ vì tên method có thuộc tính.

**Nhầm generic criteria với generic entity.** `KeyValueQuery<String>` có nghĩa criteria là String, không phải entity String. Kiểu entity được truyền riêng ở lời gọi như `find(query, Person.class)`.

**Tạo nhiều cấu hình repository cùng quét một interface.** Có thể gây xung đột bean hoặc khiến repository dùng nhầm template. Hãy giới hạn package scan và chỉ định rõ adapter/operations.

**Tin rằng engine tự hỗ trợ mọi toán tử.** QueryEngine và adapter chỉ hỗ trợ tập biểu thức mà chúng triển khai. Viết test cho các toán tử quan trọng.

**Bỏ qua khác biệt phiên bản.** Chữ ký QueryEngineFactory, QueryCreator và cấu hình annotation có thể thay đổi. Luôn dùng tài liệu API đúng release train của dự án.

## 10. Checklist trước khi cấu hình

- [ ] Xác định query được tạo từ Repository hay Template.
- [ ] Xác định kiểu criteria mà QueryCreator sinh ra.
- [ ] Chọn QueryEngine nhận và xử lý đúng kiểu criteria đó.
- [ ] Giữ cặp PredicateQueryCreator/PredicateQueryEngine cho Map repository mặc định.
- [ ] Dùng SpEL engine cho query SpEL tạo trực tiếp qua Template.
- [ ] Nếu tùy chỉnh factory, kiểm tra chữ ký đúng phiên bản và sort accessor.
- [ ] Bảo đảm adapter hỗ trợ sort, paging và các toán tử cần thiết.
- [ ] Tránh cấu hình nhiều repository scan chồng lấn.
- [ ] Viết integration test để xác nhận điều kiện được thực thi, không chỉ kiểm tra khởi động.

Khi QueryCreator và QueryEngine cùng thống nhất về kiểu criteria, query method có thể được chuyển thành thao tác lưu trữ một cách nhất quán. Hãy xem kiểu tiêu chí là hợp đồng giữa hai thành phần; mọi thay đổi ở một phía cần được kiểm tra lại ở phía còn lại và trên adapter thực tế.

