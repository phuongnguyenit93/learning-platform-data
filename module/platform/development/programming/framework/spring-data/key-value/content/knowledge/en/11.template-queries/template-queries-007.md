# Thực thi truy vấn bằng `find`, `count` và `exists`

`KeyValueTemplate` cung cấp các thao tác truy vấn trực tiếp trên entity trong Spring Data KeyValue. Ba phương thức `find`, `count` và `exists` dùng cùng một điều kiện truy vấn để trả lời ba câu hỏi khác nhau: những entity nào khớp điều kiện, có bao nhiêu entity khớp, và có ít nhất một entity khớp hay không.

Truy vấn được xây dựng từ `KeyValueQuery` và `Criteria`. Khi thực thi, ứng dụng truyền thêm kiểu entity để Spring Data xác định metadata, keyspace và cách chuyển đổi kết quả. Adapter cùng query engine chịu trách nhiệm thực hiện điều kiện trên store cụ thể. Vì vậy, API template giúp thống nhất cách gọi, còn khả năng truy vấn và hiệu năng vẫn phụ thuộc adapter.

## 1. Chuẩn bị entity và template

Ví dụ sử dụng entity `Person` trong keyspace `people`:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("people")
public class Person {

    @Id
    private String id;

    private String name;
    private String status;
    private int age;

    protected Person() {
    }

    public Person(String id, String name, String status, int age) {
        this.id = id;
        this.name = name;
        this.status = status;
        this.age = age;
    }

    public String getId() {
        return id;
    }

    public String getName() {
        return name;
    }

    public String getStatus() {
        return status;
    }

    public int getAge() {
        return age;
    }
}
```

Giả sử ứng dụng đã cấu hình `KeyValueTemplate` với adapter phù hợp và có thể inject bean đó vào service:

```java
import org.springframework.data.keyvalue.core.KeyValueTemplate;
import org.springframework.stereotype.Service;

@Service
public class PersonQueryService {

    private final KeyValueTemplate template;

    public PersonQueryService(KeyValueTemplate template) {
        this.template = template;
    }
}
```

`@KeySpace("people")` xác định vùng logic của entity; `@Id` xác định key của từng Person trong vùng đó. Khi gọi các phương thức truy vấn, tham số `Person.class` cho template biết kiểu entity cần truy vấn.

## 2. Tạo điều kiện bằng `Criteria` và `KeyValueQuery`

`Criteria` mô tả điều kiện trên thuộc tính của entity. `KeyValueQuery` đóng gói điều kiện để truyền cho `KeyValueTemplate`.

Ví dụ tìm những người có trạng thái `ACTIVE`:

```java
import org.springframework.data.keyvalue.core.query.Criteria;
import org.springframework.data.keyvalue.core.query.KeyValueQuery;

KeyValueQuery<Criteria> query = new KeyValueQuery<>(
    Criteria.where("status").is("ACTIVE")
);
```

Trong ví dụ này, `status` là tên thuộc tính của `Person`, còn `ACTIVE` là giá trị cần so sánh. Điều kiện được xây dựng theo metadata của entity, không phải tên cột SQL hay tên keyspace.

Có thể tạo một hàm riêng để giữ quy tắc tạo truy vấn:

```java
private KeyValueQuery<Criteria> activePeopleQuery() {
    return new KeyValueQuery<>(
        Criteria.where("status").is("ACTIVE")
    );
}
```

Tách phần tạo query giúp các phương thức `find`, `count` và `exists` dùng cùng một điều kiện. Khi thay đổi tiêu chí nghiệp vụ, ta có thể cập nhật tại một nơi.

## 3. Lấy các entity khớp điều kiện bằng `find`

`find(query, type)` trả về các entity thỏa điều kiện dưới dạng `Iterable<T>`:

```java
Iterable<Person> activePeople = template.find(
    activePeopleQuery(),
    Person.class
);

for (Person person : activePeople) {
    System.out.println(person.getName());
}
```

Nếu không có entity nào khớp, kết quả là một iterable rỗng. Phương thức không trả về `Optional`, vì truy vấn có thể khớp không, một hoặc nhiều entity.

Nếu use case cần `List`, có thể chuyển đổi rõ ràng:

```java
import java.util.ArrayList;
import java.util.List;

List<Person> result = new ArrayList<>();
template.find(activePeopleQuery(), Person.class).forEach(result::add);
```

Việc chuyển đổi materialize toàn bộ kết quả vào bộ nhớ của ứng dụng. Chỉ nên làm khi use case cần collection và quy mô kết quả phù hợp.

### `find` khác `findAll` như thế nào?

`findAll(Person.class)` đọc toàn bộ entity trong phạm vi kiểu/keyspace được chỉ định. `find(query, Person.class)` áp dụng điều kiện query và trả về những entity phù hợp. Nếu chỉ cần một tập con, truy vấn có điều kiện giúp thể hiện rõ ý định và tránh yêu cầu toàn bộ dữ liệu rồi lọc thủ công ở tầng ứng dụng.

## 4. Đếm kết quả bằng `count`

`count(query, type)` trả về số lượng entity khớp điều kiện dưới dạng `long`:

```java
long activeCount = template.count(
    activePeopleQuery(),
    Person.class
);
```

Kết quả là một con số, không phải danh sách entity. Dùng `count` khi giao diện hoặc nghiệp vụ chỉ cần biết số lượng, chẳng hạn hiển thị tổng số người đang hoạt động.

Không nên gọi `find` chỉ để đếm:

```java
// Không cần tải toàn bộ entity nếu chỉ cần số lượng.
long count = template.count(activePeopleQuery(), Person.class);
```

Tuy nhiên, `count` không nhất thiết luôn rẻ. Adapter hoặc query engine có thể phải duyệt các value để đánh giá điều kiện. API trả về một con số không đồng nghĩa backend có index hoặc bộ đếm tối ưu cho mọi tiêu chí.

### Đếm toàn bộ entity của một kiểu

Khi cần số lượng tất cả entity trong phạm vi kiểu, `KeyValueTemplate` cũng cung cấp overload `count(type)`:

```java
long totalPeople = template.count(Person.class);
```

`count(Person.class)` không áp dụng điều kiện. `count(query, Person.class)` chỉ đếm những entity khớp query.

## 5. Kiểm tra có kết quả hay không bằng `exists`

`exists(query, type)` trả về `boolean`:

```java
boolean hasActivePeople = template.exists(
    activePeopleQuery(),
    Person.class
);
```

- `true`: có ít nhất một entity khớp điều kiện.
- `false`: không có entity nào khớp điều kiện.

Khi chỉ cần biết có kết quả hay không, `exists` diễn đạt đúng ý định hơn việc gọi `find` rồi kiểm tra iterable có phần tử. Adapter/query engine có thể tận dụng khả năng dừng sớm, nhưng không nên giả định mọi implementation đều có cùng mức tối ưu.

### Kiểm tra tồn tại theo ID

Ngoài query criteria, `KeyValueOperations` còn có thao tác kiểm tra một ID trong kiểu entity:

```java
boolean personExists = template.exists("p-101", Person.class);
```

Thao tác này trả lời liệu entity có ID `p-101` trong keyspace của `Person` hay không. Nó khác `exists(query, Person.class)`, vốn kiểm tra điều kiện trên thuộc tính.

## 6. Dùng cùng điều kiện cho cả ba thao tác

Một use case có thể cần danh sách kết quả, tổng số lượng và cờ cho biết có dữ liệu hay không. Hãy giữ tiêu chí truy vấn nhất quán:

```java
public class PersonQueryService {

    private final KeyValueTemplate template;

    public PersonQueryService(KeyValueTemplate template) {
        this.template = template;
    }

    private KeyValueQuery<Criteria> activePeopleQuery() {
        return new KeyValueQuery<>(
            Criteria.where("status").is("ACTIVE")
        );
    }

    public Iterable<Person> findActivePeople() {
        return template.find(activePeopleQuery(), Person.class);
    }

    public long countActivePeople() {
        return template.count(activePeopleQuery(), Person.class);
    }

    public boolean hasActivePeople() {
        return template.exists(activePeopleQuery(), Person.class);
    }
}
```

Trong một luồng nghiệp vụ, ba kết quả có ý nghĩa khác nhau:

| Phương thức | Câu hỏi | Ví dụ kết quả |
|---|---|---|
| `find` | Những Person nào đang ACTIVE? | Iterable chứa các Person phù hợp |
| `count` | Có bao nhiêu Person đang ACTIVE? | `12L` |
| `exists` | Có ít nhất một Person ACTIVE không? | `true` |

Nếu cả ba lời gọi được thực hiện ở những thời điểm khác nhau trong một store đang thay đổi, kết quả có thể khác nhau do dữ liệu thay đổi giữa các lần gọi. Không nên coi ba lời gọi riêng lẻ là một snapshot nhất quán nếu adapter không cung cấp cơ chế tương ứng.

## 7. Kết hợp nhiều điều kiện

Criteria có thể biểu đạt điều kiện trên nhiều thuộc tính. Ví dụ, tìm người vừa có trạng thái `ACTIVE` vừa có tuổi lớn hơn một ngưỡng:

```java
KeyValueQuery<Criteria> query = new KeyValueQuery<>(
    Criteria.where("status").is("ACTIVE")
        .and("age").greaterThan(18)
);
```

Tên thuộc tính phải khớp với property của entity và toán tử phải được query engine hỗ trợ. Ví dụ trên thể hiện điều kiện kết hợp; tập toán tử có thể dùng và cách xử lý phụ thuộc phiên bản Spring Data KeyValue cùng query engine được cấu hình.

Không nên giả định mọi adapter hỗ trợ đầy đủ biểu thức Criteria, toán tử so sánh, phép kết hợp hoặc truy vấn lồng nhau giống nhau. Nếu cần biểu thức phức tạp, hãy xác minh khả năng query engine và kiểm thử trên adapter thực tế.

## 8. Phạm vi truy vấn và keyspace

Tham số kiểu entity trong các phương thức `find`, `count` và `exists` rất quan trọng. Nó xác định mapping metadata và keyspace mà template cần thao tác.

Ví dụ:

```java
@KeySpace("people")
public class Person {
    @Id
    private String id;
    private String status;
}

@KeySpace("orders")
public class Order {
    @Id
    private String id;
    private String status;
}
```

Hai entity có thể cùng có thuộc tính `status`, nhưng:

```java
template.find(activePeopleQuery(), Person.class);
template.count(activeOrdersQuery(), Order.class);
```

Mỗi thao tác dùng kiểu entity khác nhau, vì vậy mapping dẫn tới keyspace tương ứng. Điều kiện `status = ACTIVE` trên `Person` không có nghĩa template quét toàn bộ keyspace và tìm mọi object có field tên `status`.

Nếu nhiều kiểu entity cố ý dùng chung keyspace, cần kiểm tra cách adapter/query engine lọc và chuyển đổi các kiểu runtime. Không nên mặc định repository hoặc template tự động phân biệt mọi kiểu con nếu backend không giữ type metadata phù hợp.

## 9. Query engine và giới hạn adapter

`KeyValueTemplate` là lớp API truy vấn; nó không biến mọi key-value store thành một hệ quản trị cơ sở dữ liệu có cùng khả năng. Adapter và query engine quyết định cách Criteria được thực thi.

Với Map adapter trong bộ nhớ:

- Truy vấn theo ID có thể tra cứu entry trong Map của keyspace.
- Truy vấn theo thuộc tính thường phải đánh giá các value theo cơ chế query engine; không nên mặc định có index cho mọi property.
- `find` có thể tạo tập kết quả cần được duyệt hoặc materialize.
- `count` cần xác định số entity khớp điều kiện; chi phí phụ thuộc cách engine thực thi.
- `exists` chỉ cần câu trả lời boolean, nhưng khả năng dừng sớm là chi tiết implementation.

Map adapter hữu ích cho học tập, kiểm thử và dữ liệu tạm thời. Dữ liệu nằm trong JVM thường mất khi tiến trình dừng hoặc khởi động lại; các instance riêng biệt cũng có Map riêng. Khi dữ liệu lớn, cần chia sẻ giữa nhiều instance hoặc cần index, giao dịch và độ bền, hãy đánh giá backend phù hợp hơn.

## 10. Lỗi thường gặp

**Nhầm `find` với `findAll`.** `find` áp dụng query; `findAll` lấy toàn bộ entity trong phạm vi kiểu.

**Dùng `find` chỉ để lấy số lượng.** Nếu không cần entity, `count` diễn đạt đúng mục tiêu và tránh phải chuyển kết quả thành collection ở tầng ứng dụng.

**Dùng `count` để kiểm tra boolean.** Nếu chỉ cần biết có kết quả hay không, `exists` diễn đạt đúng ý định. Không cần lấy số lượng rồi so sánh với 0.

**Cho rằng `exists` luôn nhanh hơn.** API trả boolean nhưng hiệu năng thực tế phụ thuộc query engine và adapter.

**Dùng tên field không đúng.** `Criteria.where("status")` cần tham chiếu property trong mô hình entity. Tên cột SQL hoặc tên keyspace không thay thế tên property.

**Giả định Criteria hỗ trợ mọi toán tử.** Kiểm tra query engine và adapter trước khi dựa vào điều kiện phức tạp.

**Quên kiểu entity khi gọi template.** `Person.class` giúp template xác định metadata và keyspace. Truyền nhầm kiểu có thể khiến truy vấn đi vào vùng dữ liệu khác.

**Coi các lời gọi find/count/exists liên tiếp là cùng một snapshot.** Nếu dữ liệu thay đổi giữa các lần gọi, kết quả có thể không còn tương ứng với cùng một trạng thái store.

## 11. Kiểm thử truy vấn

Với adapter đã cấu hình, nên kiểm thử cả kết quả khớp và không khớp:

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;

class PersonQueryTest {

    private final KeyValueTemplate template;

    PersonQueryTest(KeyValueTemplate template) {
        this.template = template;
    }

    @Test
    void findCountAndExistsUseTheSameCriteria() {
        template.insert(new Person("p-101", "An", "ACTIVE", 25));
        template.insert(new Person("p-102", "Binh", "INACTIVE", 30));

        KeyValueQuery<Criteria> query = new KeyValueQuery<>(
            Criteria.where("status").is("ACTIVE")
        );

        Iterable<Person> found = template.find(query, Person.class);

        assertThat(found).extracting(Person::getId)
            .containsExactly("p-101");
        assertThat(template.count(query, Person.class)).isEqualTo(1L);
        assertThat(template.exists(query, Person.class)).isTrue();
    }
}
```

Đây là ví dụ minh họa; test cần được cung cấp `KeyValueTemplate` đã cấu hình và cần dọn store giữa các test nếu dùng chung context. Tùy adapter, có thể cần xác minh thêm thứ tự kết quả hoặc chuyển iterable sang list trước khi assert.

Các trường hợp nên kiểm tra thêm:

1. Query không khớp trả về iterable rỗng, `count` bằng 0 và `exists` là `false`.
2. Nhiều entity khớp trả về đúng tập kết quả và số lượng.
3. Điều kiện kết hợp nhiều thuộc tính được query engine hỗ trợ.
4. Cùng một property name trong hai entity khác keyspace không làm truy vấn nhầm vùng dữ liệu.
5. Kiểm thử trên adapter mục tiêu thay vì chỉ dựa vào Map adapter nếu ứng dụng triển khai backend khác.

## 12. Checklist chọn phương thức

- Cần các entity thỏa điều kiện: dùng `find(query, type)`.
- Cần số lượng entity thỏa điều kiện: dùng `count(query, type)`.
- Chỉ cần biết có ít nhất một kết quả: dùng `exists(query, type)`.
- Cần toàn bộ entity không điều kiện: cân nhắc `findAll(type)`.
- Điều kiện Criteria tham chiếu đúng property của entity.
- Kiểu entity truyền vào đúng với keyspace cần truy vấn.
- Query engine và adapter hỗ trợ các toán tử đang sử dụng.
- Đã đánh giá chi phí truy vấn, bộ nhớ và tính nhất quán khi store thay đổi.
- Đã kiểm thử cả trường hợp có kết quả và không có kết quả.

`find`, `count` và `exists` cho phép biểu đạt ba nhu cầu đọc khác nhau trên cùng một điều kiện key-value. Chọn đúng phương thức, chỉ rõ kiểu entity và kiểm chứng khả năng của adapter sẽ giúp truy vấn qua `KeyValueTemplate` rõ ràng và có hành vi dễ dự đoán.
