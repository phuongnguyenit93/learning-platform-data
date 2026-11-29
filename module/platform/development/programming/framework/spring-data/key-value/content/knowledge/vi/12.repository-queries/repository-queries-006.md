# Truyền tham số và lựa chọn kiểu kết quả đơn hoặc tập hợp

Trong Spring Data KeyValue, repository query method cho phép mô tả truy vấn bằng tên phương thức. Các tham số được truyền khi gọi method sẽ cung cấp giá trị cho những điều kiện được suy ra từ tên đó. Kiểu trả về thể hiện số lượng kết quả mà use case muốn nhận: một entity (thường qua `Optional<T>`) hoặc một tập entity (`List<T>`, `Iterable<T>`).

Hai quyết định này có liên quan nhưng độc lập. Tham số xác định điều kiện tìm kiếm; kiểu trả về xác định hình dạng kết quả. Khai báo `Optional<Person>` không tự tạo ràng buộc duy nhất cho email, và khai báo `List<Person>` không tự giới hạn số lượng kết quả. Ứng dụng cần chọn kiểu phù hợp với quy tắc dữ liệu và xử lý trường hợp không tìm thấy hoặc có nhiều kết quả.

## 1. Chuẩn bị entity và repository

Ví dụ sử dụng entity `Person` trong keyspace `people`:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("people")
public class Person {

    @Id
    private String id;

    private String firstName;
    private String lastName;
    private String email;
    private String status;
    private int age;

    protected Person() {
    }

    public Person(
            String id,
            String firstName,
            String lastName,
            String email,
            String status,
            int age) {
        this.id = id;
        this.firstName = firstName;
        this.lastName = lastName;
        this.email = email;
        this.status = status;
        this.age = age;
    }

    public String getId() { return id; }
    public String getFirstName() { return firstName; }
    public String getLastName() { return lastName; }
    public String getEmail() { return email; }
    public String getStatus() { return status; }
    public int getAge() { return age; }
}
```

Khai báo repository:

```java
import java.util.List;
import java.util.Optional;

import org.springframework.data.keyvalue.repository.KeyValueRepository;

public interface PersonRepository extends KeyValueRepository<Person, String> {

    Optional<Person> findByEmail(String email);

    List<Person> findByLastName(String lastName);

    List<Person> findByStatusAndAgeGreaterThan(String status, int age);
}
```

`KeyValueRepository<Person, String>` xác định entity là `Person` và kiểu ID là `String`. Các phương thức bổ sung là derived query: Spring Data phân tích tên method, đối chiếu các property trong entity và tạo điều kiện truy vấn.

`@KeySpace("people")` xác định vùng logic mà các truy vấn của repository hướng tới. Thuộc tính `id` được đánh dấu `@Id` xác định định danh từng Person trong vùng đó. Repository và query engine xử lý dữ liệu trong phạm vi entity này, không quét mọi keyspace của ứng dụng.

## 2. Cách truyền tham số vào derived query

Xét phương thức:

```java
List<Person> findByStatusAndAgeGreaterThan(String status, int age);
```

Tên method mô tả hai điều kiện được nối bằng `And`:

1. `Status` tương ứng property `status`; toán tử mặc định là so sánh bằng.
2. `AgeGreaterThan` tương ứng property `age` với toán tử lớn hơn.

Khi gọi:

```java
List<Person> adults = personRepository
    .findByStatusAndAgeGreaterThan("ACTIVE", 18);
```

Tham số thứ nhất (`"ACTIVE"`) được gắn với điều kiện `status`; tham số thứ hai (`18`) được gắn với điều kiện `age > 18`. Thứ tự tham số trong chữ ký method phải khớp thứ tự các phần điều kiện trong tên method.

Có thể diễn giải điều kiện theo dạng logic:

```text
status = "ACTIVE" AND age > 18
```

Đây là điều kiện trên property của entity, không phải tên cột SQL. Spring Data KeyValue dùng query creator và query engine của KeyValue để chuyển điều kiện thành truy vấn phù hợp với adapter.

### Tên tham số Java không quyết định cách gắn giá trị

Trong derived query, việc gắn tham số dựa trên cấu trúc tên method và thứ tự tham số, không dựa vào tên biến cục bộ ở nơi gọi. Ví dụ, đổi tên biến `age` thành `minimumAge` không làm thay đổi điều kiện:

```java
int minimumAge = 18;
List<Person> result = personRepository
    .findByStatusAndAgeGreaterThan("ACTIVE", minimumAge);
```

Điều quan trọng là kiểu dữ liệu và thứ tự giá trị truyền vào phải phù hợp với property và toán tử tương ứng.

## 3. Chọn kiểu kết quả cho một entity

Khi use case mong đợi không quá một kết quả, có thể dùng `Optional<T>`:

```java
Optional<Person> findByEmail(String email);
```

`Optional<Person>` biểu diễn rõ hai tình huống:

- `Optional` có giá trị: tìm thấy một Person.
- `Optional.empty()`: không tìm thấy Person nào.

Cách gọi:

```java
Person person = personRepository.findByEmail("an@example.test")
    .orElseThrow(() -> new IllegalArgumentException("Không tìm thấy người dùng"));
```

Nếu method khai báo trả trực tiếp `Person`, kết quả không tìm thấy thường được biểu diễn bằng `null`. Dùng `Optional<Person>` giúp người gọi phải xử lý khả năng không có dữ liệu rõ ràng hơn.

### Khi có nhiều kết quả cho kiểu đơn

Kiểu kết quả đơn thể hiện rằng truy vấn được kỳ vọng trả về tối đa một entity. Nó không tự tạo unique index hoặc ràng buộc duy nhất cho property. Nếu dữ liệu có nhiều entity cùng email mà method khai báo `Optional<Person>`, Spring Data có thể báo lỗi số lượng kết quả không phù hợp thay vì chọn tùy ý một entity.

Vì vậy, chỉ dùng kiểu đơn khi quy tắc nghiệp vụ đảm bảo tính duy nhất hoặc truy vấn được giới hạn phù hợp. Nếu nhiều kết quả là hợp lệ, hãy dùng kiểu tập hợp.

## 4. Chọn kiểu kết quả tập hợp

Khi một điều kiện có thể khớp nhiều entity, dùng `List<T>` hoặc `Iterable<T>`:

```java
List<Person> findByLastName(String lastName);
```

Ví dụ:

```java
List<Person> people = personRepository.findByLastName("Nguyen");

for (Person person : people) {
    System.out.println(person.getFirstName());
}
```

Nếu không có entity nào khớp, kết quả tập hợp rỗng. Người gọi có thể duyệt kết quả mà không cần kiểm tra `null`.

Một lựa chọn khác là `Iterable<Person>`:

```java
Iterable<Person> findByStatus(String status);
```

`Iterable` phù hợp khi use case chỉ cần duyệt qua các phần tử. `List` phù hợp khi cần truy cập theo chỉ số hoặc dùng các thao tác của collection. Chuyển một `Iterable` thành `List` có thể materialize toàn bộ kết quả vào bộ nhớ, vì vậy cần cân nhắc kích thước tập dữ liệu.

Không nên giả định kiểu `List` bảo đảm thứ tự ổn định nếu truy vấn không khai báo hoặc adapter không hỗ trợ sắp xếp. Nếu thứ tự là yêu cầu nghiệp vụ, hãy xác định cách sắp xếp được hỗ trợ và kiểm thử trên adapter thực tế.

## 5. So sánh kiểu đơn và kiểu tập hợp

| Tình huống | Kiểu trả về thường dùng | Không tìm thấy | Nhiều kết quả |
|---|---|---|---|
| Kỳ vọng tối đa một entity | `Optional<Person>` | `Optional.empty()` | Lỗi nếu nhiều kết quả vi phạm hợp đồng đơn |
| Kỳ vọng tối đa một entity, cho phép null | `Person` | `null` | Lỗi nếu nhiều kết quả vi phạm hợp đồng đơn |
| Có thể có nhiều entity | `List<Person>` | List rỗng | Trả các entity khớp |
| Chỉ cần duyệt kết quả | `Iterable<Person>` | Iterable rỗng | Trả các entity khớp |

Chọn kiểu trả về dựa trên số lượng kết quả hợp lệ theo miền nghiệp vụ, không dựa vào số lượng bản ghi tình cờ đang có trong Map ở thời điểm viết code.

## 6. Nhiều tham số và nhiều điều kiện

Một derived query có thể kết hợp nhiều property. Ví dụ:

```java
List<Person> findByStatusAndLastName(String status, String lastName);

List<Person> findByStatusOrLastName(String status, String lastName);
```

Với `findByStatusAndLastName`, cả hai điều kiện phải khớp. Với `findByStatusOrLastName`, một trong hai điều kiện có thể khớp. Khi gọi, truyền các giá trị theo đúng thứ tự:

```java
List<Person> activeNguyen = personRepository
    .findByStatusAndLastName("ACTIVE", "Nguyen");

List<Person> activeOrNguyen = personRepository
    .findByStatusOrLastName("ACTIVE", "Nguyen");
```

Tên property trong method phải khớp với mô hình entity. Nếu entity có `lastName`, dùng `findByLastName`; không tự đổi thành tên cột hoặc tên hiển thị khác.

Các toán tử như `GreaterThan`, `LessThan`, `Like`, `In`, `Between` hoặc các từ khóa ignore-case chỉ nên dùng khi query creator và adapter của phiên bản đang sử dụng hỗ trợ. Không nên suy luận rằng mọi từ khóa trong toàn bộ hệ sinh thái Spring Data đều được hỗ trợ giống nhau trong mọi KeyValue adapter.

## 7. Truy vấn theo một giá trị và theo tập giá trị

Nếu query engine hỗ trợ toán tử `In`, có thể truyền một tập giá trị cho một property:

```java
List<Person> findByStatusIn(Iterable<String> statuses);
```

Ví dụ:

```java
List<Person> people = personRepository.findByStatusIn(
    List.of("ACTIVE", "PENDING")
);
```

Ý định là tìm những Person có status thuộc tập giá trị truyền vào. Đây là ví dụ về cách một tham số có thể là collection; cần xác nhận toán tử `In` được query engine và adapter đang dùng hỗ trợ trước khi áp dụng.

Nếu use case cần một entity cho mỗi ID đã biết, có thể dùng phương thức kế thừa `findAllById(Iterable<ID> ids)`. Phương thức này tìm theo ID, khác với derived query theo property như `findByStatusIn`.

## 8. Xử lý kết quả thiếu và kiểm tra tính duy nhất

Không tìm thấy là một kết quả bình thường của truy vấn. Cách xử lý tùy use case:

```java
Optional<Person> optional = personRepository.findByEmail(email);

if (optional.isEmpty()) {
    // Trả phản hồi không tìm thấy hoặc thực hiện luồng tạo mới.
}
```

Nếu email được xem là duy nhất, cần bảo vệ quy tắc đó ở tầng nghiệp vụ và khi ghi dữ liệu. Derived query `findByEmail` chỉ mô tả điều kiện tìm; nó không tự ngăn hai Person lưu cùng email.

Ví dụ kiểm tra trước khi tạo:

```java
public Person register(Person candidate) {
    if (personRepository.findByEmail(candidate.getEmail()).isPresent()) {
        throw new IllegalStateException("Email đã được sử dụng");
    }

    return personRepository.save(candidate);
}
```

Đây là kiểm tra nghiệp vụ đơn giản. Nếu nhiều request có thể đăng ký đồng thời, bước kiểm tra rồi lưu có thể gặp race condition. Cần cơ chế bảo vệ duy nhất phù hợp với adapter hoặc backend thực tế; một lần đọc trước khi ghi không tự tạo bảo đảm duy nhất nguyên tử.

## 9. Dùng query method trong service

Service có thể cung cấp API rõ ràng hơn cho các use case và che giấu cách repository đặt tên method:

```java
import java.util.List;
import java.util.Optional;

import org.springframework.stereotype.Service;

@Service
public class PersonSearchService {

    private final PersonRepository repository;

    public PersonSearchService(PersonRepository repository) {
        this.repository = repository;
    }

    public Optional<Person> findByEmail(String email) {
        return repository.findByEmail(email);
    }

    public List<Person> findByLastName(String lastName) {
        return repository.findByLastName(lastName);
    }

    public List<Person> findActiveAdults(int minimumAge) {
        return repository.findByStatusAndAgeGreaterThan("ACTIVE", minimumAge);
    }
}
```

Service có thể validate tham số trước khi gọi repository, ví dụ từ chối email rỗng hoặc giới hạn độ tuổi hợp lệ. Việc validate đầu vào giúp query method nhận các giá trị phù hợp với quy tắc miền.

## 10. Giới hạn của query method trong KeyValue

Derived query giúp viết truy vấn ngắn gọn, nhưng không làm cho mọi adapter có cùng khả năng hoặc hiệu năng.

- Query creator phân tích tên method và tạo điều kiện dựa trên property của entity.
- Query engine và adapter quyết định cách đánh giá điều kiện trên dữ liệu.
- Map adapter có thể phải duyệt các value cho điều kiện không tra cứu trực tiếp bằng ID.
- Không nên giả định có index, join, phân trang hoặc thứ tự kết quả nếu chưa được adapter hỗ trợ.
- Kiểu trả về tập hợp có thể yêu cầu materialize nhiều entity và tăng mức dùng bộ nhớ.

Với dữ liệu lưu trong Map của JVM, dữ liệu thường mất khi tiến trình dừng hoặc khởi động lại. Khi tập dữ liệu lớn, nhiều instance cần chia sẻ dữ liệu hoặc cần bảo đảm giao dịch và độ bền, hãy đánh giá backend khác đáp ứng yêu cầu triển khai.

## 11. Kiểm thử tham số và kiểu kết quả

Kiểm thử nên bao gồm trường hợp không có kết quả, đúng một kết quả và nhiều kết quả:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.List;
import java.util.Optional;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class PersonRepositoryTest {

    @Autowired
    PersonRepository repository;

    @Test
    void returnsOptionalForSingleResultQuery() {
        repository.save(new Person(
            "p-101", "An", "Nguyen", "an@example.test", "ACTIVE", 25
        ));

        Optional<Person> found = repository.findByEmail("an@example.test");

        assertThat(found).isPresent();
        assertThat(repository.findByEmail("missing@example.test")).isEmpty();
    }

    @Test
    void returnsCollectionForMultipleResultsQuery() {
        repository.save(new Person(
            "p-102", "Binh", "Nguyen", "binh@example.test", "ACTIVE", 30
        ));
        repository.save(new Person(
            "p-103", "Chi", "Nguyen", "chi@example.test", "ACTIVE", 22
        ));

        List<Person> found = repository.findByLastName("Nguyen");

        assertThat(found).hasSize(2);
    }

    @Test
    void bindsParametersToMatchingProperties() {
        repository.save(new Person(
            "p-104", "Dung", "Tran", "dung@example.test", "ACTIVE", 21
        ));

        List<Person> found = repository
            .findByStatusAndAgeGreaterThan("ACTIVE", 18);

        assertThat(found).extracting(Person::getId).contains("p-104");
    }
}
```

Ví dụ minh họa cần chạy trong Spring test context có repository và adapter được cấu hình. Nếu các test dùng chung Map store, cần dọn dữ liệu hoặc dùng ID/email riêng để không phụ thuộc thứ tự chạy. Khi kiểm tra trường hợp nhiều kết quả cho method trả về `Optional`, hãy xác nhận hành vi lỗi của phiên bản Spring Data đang sử dụng.

## 12. Lỗi thường gặp

**Truyền tham số sai thứ tự.** Tham số được gắn theo thứ tự property trong tên method. Hãy đọc tên method và đối chiếu từng vị trí trong chữ ký.

**Sai kiểu tham số.** Kiểu Java của tham số nên tương thích với property tương ứng. Ví dụ `age` là số nguyên thì không nên truyền chuỗi số nếu không có chuyển đổi được hỗ trợ.

**Dùng kiểu đơn khi dữ liệu có thể trùng.** `Optional<Person>` biểu diễn kết quả đơn; nó không thay thế ràng buộc duy nhất. Nếu nhiều kết quả hợp lệ, hãy dùng `List<Person>` hoặc `Iterable<Person>`.

**Dùng tập hợp khi nghiệp vụ chỉ cho phép một kết quả.** `List` che giấu việc có dữ liệu trùng. Nếu property cần duy nhất, hãy kiểm tra và bảo vệ quy tắc đó ở tầng phù hợp.

**Cho rằng `List` tự sắp xếp.** Kiểu collection không tự định nghĩa thứ tự nghiệp vụ. Cần khai báo cách sắp xếp được hỗ trợ hoặc sắp xếp rõ ràng ở tầng ứng dụng.

**Giả định mọi từ khóa đều được hỗ trợ.** Khả năng derived query phụ thuộc query creator và adapter. Kiểm thử trên adapter thật trước khi sử dụng toán tử nâng cao.

**Quên phạm vi keyspace.** Repository quản lý một kiểu entity. Tham số truy vấn không khiến repository tìm trên mọi keyspace.

## 13. Checklist thiết kế repository query method

- Tên method tham chiếu đúng property của entity.
- Số lượng, thứ tự và kiểu tham số khớp các điều kiện trong tên method.
- Dùng `Optional<T>` hoặc entity đơn khi kết quả được kỳ vọng tối đa một.
- Dùng `List<T>` hoặc `Iterable<T>` khi có thể có nhiều kết quả.
- Xác định cách xử lý không tìm thấy và dữ liệu trùng.
- Không nhầm kiểu trả về với ràng buộc duy nhất hoặc giới hạn số kết quả.
- Chỉ dùng toán tử mà query creator và adapter hỗ trợ.
- Không phụ thuộc thứ tự nếu chưa có quy tắc sắp xếp rõ ràng.
- Kiểm thử trường hợp 0, 1 và nhiều kết quả trên adapter mục tiêu.

Truyền tham số đúng và chọn kiểu kết quả phù hợp giúp repository query method diễn đạt rõ hợp đồng của use case. Trong Spring Data KeyValue, điều kiện được xây dựng từ tên method và property của entity, còn kiểu trả về cho biết ứng dụng mong đợi một kết quả hay một tập kết quả; adapter sẽ quyết định cách thực thi truy vấn trên keyspace tương ứng.
