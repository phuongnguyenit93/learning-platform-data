# Đọc bằng `findById`, `findAll` và `findAllById`

Spring Data KeyValue cung cấp các thao tác đọc cơ bản thông qua repository để ứng dụng lấy entity theo định danh hoặc duyệt một tập entity. Ba phương thức thường dùng là `findById`, `findAll` và `findAllById`. Chúng có kiểu kết quả và hợp đồng khác nhau: tìm một ID trả về `Optional`, đọc toàn bộ trả về `Iterable`, còn đọc theo nhiều ID cũng trả về `Iterable` và có thể không tìm thấy đủ mọi ID được yêu cầu.

Với Spring Data KeyValue, repository làm việc trên kiểu entity đã khai báo. Mapping metadata xác định keyspace và thuộc tính `@Id`; adapter thực hiện việc đọc dữ liệu từ store. Vì vậy, `findById("p-101")` trong `PersonRepository` tìm entity `Person` có ID tương ứng trong keyspace của `Person`, không phải tìm một chuỗi ID trên toàn bộ mọi keyspace.

## 1. Chuẩn bị entity và repository

Ví dụ sử dụng một entity `Person` được lưu trong keyspace `people`:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("people")
public class Person {

    @Id
    private String id;

    private String name;
    private String email;

    protected Person() {
    }

    public Person(String id, String name, String email) {
        this.id = id;
        this.name = name;
        this.email = email;
    }

    public String getId() {
        return id;
    }

    public String getName() {
        return name;
    }

    public String getEmail() {
        return email;
    }
}
```

Khai báo repository:

```java
import org.springframework.data.keyvalue.repository.KeyValueRepository;

public interface PersonRepository extends KeyValueRepository<Person, String> {
}
```

Tham số generic đầu tiên là kiểu entity (`Person`), tham số thứ hai là kiểu ID (`String`). Repository cần được Spring Data KeyValue phát hiện thông qua cấu hình repository, ví dụ `@EnableMapRepositories` khi dùng Map repository.

`@KeySpace("people")` xác định vùng logic chứa các Person. `@Id` đánh dấu thuộc tính dùng làm key trong vùng đó. Khi repository đọc theo ID, metadata entity cho phép adapter xác định đúng keyspace trước khi tra cứu ID.

## 2. Đọc một entity bằng `findById`

`findById(ID id)` tìm một entity theo định danh và trả về `Optional<T>`:

```java
import java.util.Optional;

Optional<Person> result = personRepository.findById("p-101");

if (result.isPresent()) {
    Person person = result.get();
    System.out.println(person.getName());
}
```

`Optional` biểu diễn hai khả năng rõ ràng:

- `Optional` có giá trị: tìm thấy entity có ID được yêu cầu.
- `Optional.empty()`: không có entity tương ứng với ID đó.

Có thể xử lý trường hợp không tìm thấy bằng `orElse`, `orElseGet` hoặc `orElseThrow` tùy yêu cầu của use case:

```java
Person person = personRepository.findById("p-101")
    .orElseThrow(() -> new IllegalArgumentException("Không tìm thấy Person"));
```

Nếu việc không tìm thấy là tình huống bình thường, có thể giữ kết quả `Optional` để tầng gọi tự quyết định cách phản hồi. Nếu use case yêu cầu entity bắt buộc tồn tại, `orElseThrow` giúp chuyển trạng thái thiếu dữ liệu thành lỗi nghiệp vụ hoặc lỗi ứng dụng phù hợp.

### Hợp đồng đầu vào

ID truyền vào phải khác `null`. Phương thức tìm theo ID cần một định danh cụ thể; `null` không phải cách biểu diễn “không có điều kiện” hoặc “lấy tất cả”. Nếu cần đọc nhiều entity, dùng `findAll` hoặc `findAllById`.

`findById` không làm thay đổi dữ liệu. Nó chỉ đọc entity tại địa chỉ logic gồm keyspace và ID. Kết quả không tìm thấy không có nghĩa repository đã tạo một entity mới.

## 3. Đọc toàn bộ bằng `findAll`

`findAll()` trả về `Iterable<T>` chứa các entity thuộc repository:

```java
Iterable<Person> people = personRepository.findAll();

for (Person person : people) {
    System.out.println(person.getId() + " - " + person.getName());
}
```

Kết quả có thể rỗng nếu keyspace chưa có dữ liệu. Kiểu trả về là `Iterable`, vì vậy nên xử lý bằng vòng lặp hoặc chuyển đổi sang collection khi use case thực sự cần các thao tác collection.

Ví dụ chuyển kết quả thành `List`:

```java
import java.util.ArrayList;
import java.util.List;

List<Person> result = new ArrayList<>();
personRepository.findAll().forEach(result::add);
```

`findAll()` không nhận tiêu chí lọc. Nó yêu cầu repository trả về toàn bộ entity thuộc phạm vi của repository. Nếu chỉ cần một số bản ghi, nên cân nhắc truy vấn có điều kiện hoặc `findAllById` thay vì đọc toàn bộ rồi lọc ở tầng ứng dụng.

### Cẩn trọng với số lượng dữ liệu

Đọc toàn bộ có thể tốn bộ nhớ và thời gian khi keyspace lớn. Với Map adapter, dữ liệu vốn đã được giữ trong bộ nhớ của JVM; việc tạo thêm danh sách kết quả có thể làm tăng mức sử dụng heap. Không nên gọi `findAll()` trên mỗi request nếu dữ liệu có thể tăng không giới hạn.

Kiểu trả về `Iterable` không tự bảo đảm rằng dữ liệu được đọc lười, phân trang hoặc truyền theo luồng. Cách materialize kết quả phụ thuộc implementation repository và adapter. Nếu cần giới hạn số bản ghi hoặc sắp xếp, hãy kiểm tra abstraction và khả năng truy vấn mà adapter đang dùng hỗ trợ.

## 4. Đọc nhiều entity bằng `findAllById`

`findAllById(Iterable<ID> ids)` nhận một tập ID và trả về các entity được tìm thấy:

```java
import java.util.List;

List<String> ids = List.of("p-101", "p-103", "p-108");
Iterable<Person> people = personRepository.findAllById(ids);

for (Person person : people) {
    System.out.println(person.getName());
}
```

Phương thức này phù hợp khi use case đã biết những ID cần đọc. Nó thể hiện ý định truy xuất theo một tập định danh thay vì yêu cầu toàn bộ dữ liệu.

### ID không tồn tại

Nếu một hoặc nhiều ID không có trong store, phương thức trả về những entity tìm thấy; các ID không tồn tại không tạo ra entity giả và không làm phương thức thất bại chỉ vì bị thiếu. Do đó, số entity trả về có thể nhỏ hơn số ID đầu vào.

Ví dụ:

```text
IDs đầu vào:       [p-101, p-102, p-103]
Trong store có:    [p-101, p-103]
Kết quả tìm thấy:  [Person(p-101), Person(p-103)]
```

Nếu nghiệp vụ yêu cầu tất cả ID phải tồn tại, ứng dụng cần tự so sánh tập ID yêu cầu với các entity trả về và xử lý phần thiếu. `findAllById` không trả về một `Optional` riêng cho từng ID và không tự báo lỗi chỉ vì có ID không được tìm thấy.

### Hợp đồng đầu vào

Iterable ID truyền vào không được là `null` và không được chứa phần tử `null`. Nếu không có ID nào cần tìm, truyền một iterable rỗng để nhận kết quả rỗng.

### Thứ tự kết quả

Không có bảo đảm rằng thứ tự entity trả về khớp với thứ tự ID đầu vào. Ví dụ, truyền `[p-103, p-101]` không có nghĩa kết quả nhất thiết phải là `[Person(p-103), Person(p-101)]`. Cũng không nên dựa vào thứ tự nội bộ của Map hoặc adapter.

Nếu nghiệp vụ cần giữ thứ tự yêu cầu, hãy tái sắp xếp kết quả ở tầng ứng dụng dựa trên ID sau khi đọc.

## 5. So sánh ba phương thức

| Phương thức | Đầu vào | Kiểu kết quả | Phạm vi |
|---|---|---|---|
| `findById(id)` | Một ID khác `null` | `Optional<T>` | Tối đa một entity |
| `findAll()` | Không có | `Iterable<T>` | Tất cả entity của repository |
| `findAllById(ids)` | Iterable ID không null và không chứa null | `Iterable<T>` | Những entity tìm thấy trong tập ID |

Một cách chọn nhanh:

- Đã có một ID và muốn biết entity có tồn tại không: dùng `findById`.
- Cần liệt kê toàn bộ dữ liệu trong phạm vi repository và tập dữ liệu được kiểm soát: dùng `findAll`.
- Đã có một danh sách ID và chỉ muốn lấy những entity tương ứng: dùng `findAllById`.

## 6. Dùng các phương thức đọc trong service

Tầng service có thể đóng gói các thao tác repository thành các use case rõ ràng:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Optional;

import org.springframework.stereotype.Service;

@Service
public class PersonQueryService {

    private final PersonRepository repository;

    public PersonQueryService(PersonRepository repository) {
        this.repository = repository;
    }

    public Optional<Person> findOne(String id) {
        return repository.findById(id);
    }

    public List<Person> findAllPeople() {
        List<Person> result = new ArrayList<>();
        repository.findAll().forEach(result::add);
        return result;
    }

    public List<Person> findPeopleByIds(Iterable<String> ids) {
        List<Person> result = new ArrayList<>();
        repository.findAllById(ids).forEach(result::add);
        return result;
    }
}
```

Service không cần biết cấu trúc Map bên trong adapter. Nó sử dụng hợp đồng repository để đọc entity. Nếu sau này thay Map adapter bằng một adapter khác, mã gọi repository có thể giữ nguyên trong khi đặc tính hiệu năng và khả năng truy vấn có thể thay đổi.

## 7. Giữ thứ tự theo danh sách ID yêu cầu

Vì `findAllById` không cam kết thứ tự, một use case cần hiển thị kết quả theo đúng thứ tự đầu vào phải chủ động sắp xếp lại.

Ví dụ:

```java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

public List<Person> findInRequestedOrder(List<String> requestedIds) {
    List<Person> found = new ArrayList<>();
    repository.findAllById(requestedIds).forEach(found::add);

    Map<String, Person> byId = new HashMap<>();
    for (Person person : found) {
        byId.put(person.getId(), person);
    }

    List<Person> ordered = new ArrayList<>();
    for (String id : requestedIds) {
        Person person = byId.get(id);
        if (person != null) {
            ordered.add(person);
        }
    }

    return ordered;
}
```

Trong ví dụ, các ID không tồn tại được bỏ qua. Nếu nghiệp vụ cần báo lỗi khi thiếu bất kỳ ID nào, hãy kiểm tra danh sách kết quả sau khi sắp xếp và trả về lỗi chứa các ID thiếu. Cách này cũng giữ lần xuất hiện lặp lại của một ID trong danh sách yêu cầu; nếu không muốn kết quả lặp, hãy chuẩn hóa danh sách ID đầu vào trước khi truy vấn.

## 8. Xác định ID không tìm thấy

`findById` biểu diễn rõ trạng thái không tìm thấy bằng `Optional.empty()`. Với `findAllById`, kết quả chỉ chứa entity tìm thấy. Nếu cần xác định chính xác ID nào bị thiếu, có thể so sánh tập ID đầu vào với ID trong kết quả.

Ví dụ:

```java
import java.util.HashSet;
import java.util.Set;

Set<String> requested = new HashSet<>(ids);
Set<String> found = new HashSet<>();

personRepository.findAllById(requested)
    .forEach(person -> found.add(person.getId()));

requested.removeAll(found);
Set<String> missingIds = requested;
```

Sau đoạn mã, `missingIds` chứa các ID không có kết quả. Nếu cần giữ thứ tự hoặc số lần lặp của ID đầu vào, hãy dùng `List` thay cho `Set` và xây dựng phép đối chiếu phù hợp.

Không nên suy luận rằng số entity trả về luôn bằng số ID đầu vào. Một ID có thể không tồn tại; iterable đầu vào cũng có thể có ID lặp. Hãy xác định quy tắc nghiệp vụ rõ ràng trước khi kiểm tra số lượng kết quả.

## 9. Quan hệ giữa repository, keyspace và adapter

Với `PersonRepository`, mapping metadata của `Person` cho biết keyspace `people`, còn thuộc tính `id` xác định key trong keyspace. Các thao tác đọc có thể hình dung như sau:

```mermaid
flowchart TD
    A["PersonRepository"] --> B["Mapping metadata của Person"]
    B --> C["Keyspace: people"]
    C --> D["Adapter / KeyValue store"]
    D --> E["Tra cứu theo ID"]
    E --> F["Person hoặc kết quả rỗng"]
```

Với Map adapter, có thể hình dung store như một Map bao ngoài ánh xạ tên keyspace tới Map con. Map con chứa cặp ID và value:

```text
store["people"]
  ├── "p-101" -> Person(...)
  ├── "p-102" -> Person(...)
  └── "p-103" -> Person(...)
```

`findById("p-101")` cần tìm Map `people` rồi đọc entry `p-101`. `findAll()` cần lấy các entity trong phạm vi keyspace của repository. `findAllById(ids)` yêu cầu adapter tìm những ID được cung cấp trong cùng phạm vi đó.

Đây là mô hình logic; chi tiết triển khai và chi phí của mỗi phương thức phụ thuộc adapter cùng query engine. API repository thống nhất cách gọi, nhưng không bảo đảm mọi backend dùng cùng thuật toán hoặc có cùng độ phức tạp.

## 10. Giới hạn khi dùng Map trong bộ nhớ

Map adapter hữu ích cho học tập, thử nghiệm và dữ liệu tạm thời. Tuy nhiên, khi dữ liệu được giữ trong bộ nhớ của JVM:

- `findAll()` có thể trả về tập kết quả lớn và làm tăng áp lực bộ nhớ.
- `findAllById` thể hiện một yêu cầu đọc theo nhiều ID, nhưng không bảo đảm luôn được backend xử lý bằng một lần truy cập hoặc nhanh hơn vòng lặp trên mọi adapter.
- Truy vấn theo ID và truy vấn theo thuộc tính có chi phí khác nhau; query engine có thể cần duyệt dữ liệu cho điều kiện không có index.
- Dữ liệu thường mất khi tiến trình dừng hoặc khởi động lại.
- Các instance ứng dụng riêng biệt có Map riêng, trừ khi có cơ chế chia sẻ khác.
- Không nên suy ra có giao dịch, snapshot nhất quán hoặc bảo đảm đồng thời chỉ từ việc dùng `ConcurrentHashMap`.

Vì vậy, hãy cân nhắc số lượng entity và tần suất đọc trước khi dùng `findAll`. Nếu dữ liệu lớn hoặc cần phân trang, hãy chọn abstraction và backend hỗ trợ giới hạn kết quả, phân trang hoặc truy vấn phù hợp; đừng giả định `Iterable` đồng nghĩa với streaming có bộ nhớ hằng định.

## 11. Kiểm thử các thao tác đọc

Một repository test nên xác minh cả trường hợp tìm thấy và không tìm thấy:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.ArrayList;
import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class PersonRepositoryTest {

    @Autowired
    PersonRepository repository;

    @Test
    void readsOnePersonById() {
        repository.save(new Person("p-101", "An", "an@example.test"));

        assertThat(repository.findById("p-101"))
            .hasValueSatisfying(person -> assertThat(person.getName()).isEqualTo("An"));

        assertThat(repository.findById("missing")).isEmpty();
    }

    @Test
    void readsAllRequestedPeopleThatExist() {
        repository.save(new Person("p-101", "An", "an@example.test"));
        repository.save(new Person("p-102", "Binh", "binh@example.test"));

        List<Person> found = new ArrayList<>();
        repository.findAllById(List.of("p-101", "missing", "p-102"))
            .forEach(found::add);

        assertThat(found).hasSize(2);
        assertThat(found).extracting(Person::getId)
            .containsExactlyInAnyOrder("p-101", "p-102");
    }
}
```

Ví dụ minh họa dùng Spring Boot test cùng Map repository đã được cấu hình. Nếu thêm nhiều test dùng chung store trong cùng application context, cần dọn dữ liệu hoặc dùng ID riêng để test không phụ thuộc thứ tự chạy.

Ngoài các trường hợp trong ví dụ, nên kiểm tra:

1. `findAll()` trả về tập rỗng khi chưa có dữ liệu và tập entity phù hợp sau khi lưu.
2. `findAllById` xử lý iterable rỗng.
3. `findAllById` trả về kết quả thiếu khi một số ID không tồn tại.
4. Ứng dụng xử lý rõ ID đầu vào `null` theo hợp đồng API.
5. Use case cần thứ tự kết quả tự sắp xếp dựa trên ID yêu cầu.
6. Các thao tác đọc được thực hiện trên đúng keyspace của entity.

## 12. Lỗi thường gặp

**Dùng `findById` như thể nó trả trực tiếp entity.** Phương thức trả về `Optional<T>`, vì vậy cần xử lý cả trường hợp có và không có giá trị.

**Giả định `findAll` luôn trả về `List`.** Kiểu hợp đồng là `Iterable<T>`. Nếu cần `List`, hãy chuyển đổi rõ ràng và cân nhắc chi phí bộ nhớ.

**Giả định `findAllById` trả đủ số entity như số ID.** Các ID không tồn tại bị bỏ qua trong kết quả. Nếu nghiệp vụ yêu cầu tất cả phải có, ứng dụng phải đối chiếu và báo phần thiếu.

**Dựa vào thứ tự của `findAllById`.** API không bảo đảm kết quả theo thứ tự iterable đầu vào. Hãy sắp xếp lại nếu thứ tự là một phần của yêu cầu.

**Gọi `findAll` để lọc một tập ID nhỏ.** Dùng `findAllById` khi đã có danh sách ID; dùng query có điều kiện khi cần tìm theo thuộc tính.

**Cho rằng các phương thức đọc có hiệu năng như nhau trên mọi adapter.** Repository abstraction thống nhất API, còn thuật toán và chi phí phụ thuộc adapter, query engine và kích thước dữ liệu.

## 13. Checklist chọn API đọc

- Một ID cụ thể và cần biết có tồn tại hay không: `findById`.
- Cần đọc toàn bộ entity trong phạm vi repository và dữ liệu có quy mô phù hợp: `findAll`.
- Đã có tập ID và chỉ cần các entity tìm thấy: `findAllById`.
- Đã xác định cách xử lý ID không tồn tại.
- Không phụ thuộc thứ tự kết quả của `findAllById` nếu chưa tự sắp xếp.
- Không truyền ID `null` hoặc iterable chứa phần tử `null`.
- Đã đánh giá chi phí bộ nhớ và truy vấn của adapter.
- Đã kiểm thử keyspace, trường hợp rỗng và dữ liệu không tìm thấy.

Ba phương thức `findById`, `findAll` và `findAllById` là nền tảng để đọc dữ liệu qua repository của Spring Data KeyValue. Chọn đúng phương thức theo phạm vi ID cần đọc, xử lý rõ kết quả thiếu và hiểu giới hạn của adapter sẽ giúp tầng ứng dụng có hành vi dự đoán được.
