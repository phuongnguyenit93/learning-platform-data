# Đọc một khoảng dữ liệu bằng `findInRange`

Khi một keyspace chứa nhiều entity, ứng dụng thường chỉ cần đọc một phần kết quả tại một thời điểm. Spring Data KeyValue cung cấp `KeyValueTemplate.findInRange(...)` để lấy một khoảng kết quả theo vị trí bắt đầu và số lượng tối đa cần đọc. Phương thức này phù hợp để xây dựng các màn hình danh sách, xử lý theo lô hoặc chia dữ liệu thành từng phần.

`findInRange` nhận một `KeyValueQuery`, kiểu entity, `offset` và `rows`. Query xác định những entity đủ điều kiện; `offset` chỉ định số kết quả cần bỏ qua từ đầu; `rows` giới hạn số kết quả tối đa trả về. Phương thức trả về `Iterable<T>`, không tự tạo đối tượng `Page` có metadata tổng số trang.

## 1. Chuẩn bị entity và query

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

    public String getId() { return id; }
    public String getName() { return name; }
    public String getStatus() { return status; }
    public int getAge() { return age; }
}
```

Tạo một điều kiện truy vấn bằng `Criteria` và `KeyValueQuery`:

```java
import org.springframework.data.keyvalue.core.query.Criteria;
import org.springframework.data.keyvalue.core.query.KeyValueQuery;

KeyValueQuery<Criteria> query = new KeyValueQuery<>(
    Criteria.where("status").is("ACTIVE")
);
```

Điều kiện trên chỉ chọn Person có `status` là `ACTIVE`. Tham số kiểu `Person.class` khi gọi template giúp Spring Data xác định metadata và keyspace `people`.

## 2. Cú pháp và ý nghĩa của `findInRange`

Lời gọi có dạng:

```java
Iterable<Person> people = keyValueTemplate.findInRange(
    query,
    Person.class,
    offset,
    rows
);
```

Hai tham số cuối xác định khoảng kết quả:

| Tham số | Ý nghĩa | Ví dụ |
|---|---|---|
| `offset` | Số kết quả khớp điều kiện cần bỏ qua từ đầu | `20` bỏ qua 20 kết quả đầu |
| `rows` | Số kết quả tối đa cần lấy | `10` lấy tối đa 10 kết quả tiếp theo |

Ví dụ `offset = 20` và `rows = 10` yêu cầu khoảng kết quả từ vị trí thứ 21 đến tối đa vị trí thứ 30 trong tập kết quả đã lọc. `offset` bắt đầu từ 0.

Nếu số kết quả còn lại ít hơn `rows`, phương thức chỉ trả về số entity thực sự còn lại. Nếu offset nằm sau cuối tập kết quả hoặc query không khớp entity nào, kết quả là iterable rỗng.

## 3. Đọc một khoảng kết quả

Ví dụ lấy 10 Person đang hoạt động, bỏ qua 20 kết quả đầu:

```java
Iterable<Person> people = keyValueTemplate.findInRange(
    activePeopleQuery(),
    Person.class,
    20,
    10
);

for (Person person : people) {
    System.out.println(person.getId() + " - " + person.getName());
}
```

Trong ví dụ này:

1. `activePeopleQuery()` lọc các Person có trạng thái `ACTIVE`.
2. `Person.class` xác định loại entity và keyspace.
3. `20` bỏ qua 20 kết quả đầu của tập đã lọc.
4. `10` giới hạn số entity trả về tối đa.

`findInRange` không có nghĩa là lấy các ID từ 20 đến 30. Nó lấy một khoảng theo vị trí trong kết quả truy vấn. ID của entity có thể không liên tiếp hoặc không có quan hệ số học với offset.

## 4. Tính offset từ số trang và kích thước trang

Ở tầng ứng dụng, giao diện thường gửi số trang và kích thước trang. Có thể chuyển chúng thành offset và rows:

```java
public Iterable<Person> findActivePeople(int pageNumber, int pageSize) {
    if (pageNumber < 0) {
        throw new IllegalArgumentException("pageNumber không được âm");
    }
    if (pageSize <= 0) {
        throw new IllegalArgumentException("pageSize phải lớn hơn 0");
    }

    int offset = Math.multiplyExact(pageNumber, pageSize);

    return keyValueTemplate.findInRange(
        activePeopleQuery(),
        Person.class,
        offset,
        pageSize
    );
}
```

Công thức là:

\[
\text{offset} = \text{pageNumber} \times \text{pageSize}
\]

Với `pageNumber = 0` và `pageSize = 10`, offset là 0; trang đầu lấy tối đa 10 kết quả. Trang thứ hai có `pageNumber = 1`, offset là 10; trang thứ ba có offset là 20.

API `findInRange` dùng số nguyên cho offset và số hàng trong chữ ký được sử dụng ở đây. Cần kiểm tra đầu vào và tránh phép nhân vượt giới hạn `int`; `Math.multiplyExact` giúp phát hiện tràn số thay vì âm thầm tạo offset sai.

## 5. Phân trang có điều kiện

`findInRange` nhận một query nên có thể kết hợp lọc và giới hạn khoảng trong cùng lời gọi:

```java
private KeyValueQuery<Criteria> activeAdultsQuery() {
    return new KeyValueQuery<>(
        Criteria.where("status").is("ACTIVE")
            .and("age").greaterThan(18)
    );
}

public Iterable<Person> findActiveAdults(int offset, int limit) {
    return keyValueTemplate.findInRange(
        activeAdultsQuery(),
        Person.class,
        offset,
        limit
    );
}
```

Điều kiện query được áp dụng để xác định tập entity phù hợp; khoảng được chọn trên tập kết quả đó. Vì vậy, offset 10 ở đây có nghĩa bỏ qua 10 Person thỏa cả hai điều kiện, không phải bỏ qua 10 entity bất kỳ trong keyspace rồi mới lọc.

Các toán tử trong `Criteria` cần được query engine và adapter đang sử dụng hỗ trợ. Ví dụ `greaterThan` minh họa điều kiện tuổi lớn hơn 18; hãy kiểm thử với adapter mục tiêu nếu dùng toán tử phức tạp.

## 6. `findInRange` trả về `Iterable`, không phải `Page`

`findInRange` trả về `Iterable<T>`. Kết quả không tự chứa các thông tin như:

- Tổng số entity khớp query.
- Tổng số trang.
- Số trang hiện tại.
- Cờ cho biết còn trang tiếp theo.

Nếu API ứng dụng cần các thông tin này, có thể gọi `count(query, type)` riêng và kết hợp với khoảng kết quả:

```java
long total = keyValueTemplate.count(query, Person.class);
Iterable<Person> content = keyValueTemplate.findInRange(
    query,
    Person.class,
    offset,
    pageSize
);
```

Ví dụ DTO đơn giản:

```java
public record RangeResult<T>(
    List<T> content,
    long totalElements,
    int offset,
    int limit
) {
}
```

```java
public RangeResult<Person> searchActivePeople(int offset, int limit) {
    KeyValueQuery<Criteria> query = activePeopleQuery();

    List<Person> content = new ArrayList<>();
    keyValueTemplate.findInRange(query, Person.class, offset, limit)
        .forEach(content::add);

    long total = keyValueTemplate.count(query, Person.class);
    return new RangeResult<>(content, total, offset, limit);
}
```

Đoạn mã materialize iterable vào `List` để đưa vào DTO. Nếu chỉ cần duyệt kết quả, có thể giữ `Iterable` và tránh tạo collection bổ sung.

Hai lời gọi `findInRange` và `count` là hai thao tác riêng. Nếu dữ liệu thay đổi giữa hai lần gọi, số lượng và nội dung có thể phản ánh hai thời điểm khác nhau. Không nên coi chúng là một snapshot nhất quán nếu adapter không cung cấp cơ chế tương ứng.

## 7. Vì sao thứ tự kết quả quan trọng?

Offset phân trang theo vị trí, do đó cần một thứ tự kết quả ổn định. Nếu tập kết quả không được sắp xếp theo một quy tắc xác định, các lần gọi ở những thời điểm khác nhau có thể trả về thứ tự khác nhau. Khi đó, một entity có thể xuất hiện ở hai trang hoặc bị bỏ qua khi người dùng chuyển trang.

Ví dụ, giả sử 30 Person khớp điều kiện. Nếu lần đọc đầu trả về theo thứ tự A, B, C... và lần đọc tiếp theo trả về thứ tự khác do dữ liệu hoặc cách duyệt Map thay đổi, offset 10 không còn chỉ cùng ranh giới logic.

Khi adapter/query engine hỗ trợ sắp xếp, hãy gắn một quy tắc sort rõ ràng vào query. Nên thêm thuộc tính phân biệt duy nhất làm tiêu chí phụ, chẳng hạn `id`, để xử lý các entity có cùng giá trị thuộc tính sắp xếp.

Ví dụ về thứ tự mong muốn:

```text
ORDER BY name ASC, id ASC
```

Đây là cách diễn đạt ý định sắp xếp. Cách cấu hình `Sort` trên query và các thuộc tính sort được hỗ trợ cần được xác nhận theo API của phiên bản Spring Data KeyValue và query engine đang dùng. Không nên giả định mọi adapter đều hỗ trợ mọi biểu thức sắp xếp.

## 8. Phân trang offset có thể bị dịch chuyển

Offset-based pagination dễ hiểu nhưng có thể thay đổi khi dữ liệu được thêm hoặc xóa giữa các lần đọc.

Ví dụ:

1. Người dùng đọc trang đầu với offset 0 và limit 10.
2. Một entity mới được thêm vào đầu thứ tự sắp xếp.
3. Người dùng đọc trang hai với offset 10.
4. Một entity đã xuất hiện ở trang đầu có thể bị lặp ở trang hai vì vị trí của các entity phía sau đã dịch chuyển.

Tương tự, nếu entity bị xóa trước offset, trang sau có thể bỏ qua một entity mà người dùng chưa từng nhìn thấy. Đây là đặc tính của phân trang theo vị trí khi tập dữ liệu thay đổi, không phải lỗi riêng của `findInRange`.

Nếu use case yêu cầu duyệt ổn định trong khi dữ liệu liên tục thay đổi, hãy đánh giá cursor/keyset pagination hoặc snapshot do backend hỗ trợ. `findInRange` với offset/rows không tự cung cấp cursor hay snapshot.

## 9. Chi phí offset và giới hạn của Map adapter

Map adapter hữu ích cho thực hành và dữ liệu tạm thời, nhưng không nên suy ra rằng phân trang bằng offset luôn có chi phí thấp.

- Nếu điều kiện query phải duyệt nhiều value, engine có thể cần kiểm tra nhiều entity trước khi xác định khoảng kết quả.
- Offset càng lớn có thể càng tốn công bỏ qua nhiều kết quả, tùy cách query engine thực thi.
- Chuyển `Iterable` thành `List` làm tăng bộ nhớ sử dụng theo số entity materialize.
- Map nằm trong JVM thường mất dữ liệu khi tiến trình dừng hoặc khởi động lại.
- Nhiều instance ứng dụng có Map riêng nếu không có backend chia sẻ.

Vì vậy, `findInRange` hữu ích để đọc theo từng đoạn, nhưng không biến Map adapter thành kho dữ liệu có index, phân trang vật lý, độ bền hoặc khả năng mở rộng vô hạn. Với tập dữ liệu lớn, hãy đánh giá adapter/backend có hỗ trợ truy vấn, sort, limit và phân trang phù hợp.

## 10. Xử lý khoảng rỗng và biên

Ứng dụng nên định nghĩa rõ hành vi đầu vào trước khi gọi template:

| Trường hợp | Xử lý đề xuất |
|---|---|
| `offset < 0` | Từ chối tham số không hợp lệ |
| `rows <= 0` | Từ chối hoặc xử lý theo hợp đồng API ứng dụng |
| Offset bằng 0 | Bắt đầu từ kết quả đầu tiên |
| Offset vượt số kết quả | Nhận iterable rỗng |
| Số kết quả còn lại ít hơn `rows` | Trả phần còn lại |
| Không có entity khớp query | Trả iterable rỗng |
| Tính `pageNumber * pageSize` bị tràn | Phát hiện và trả lỗi đầu vào |

Không nên dựa vào hành vi ngầm của adapter cho các giá trị âm hoặc không hợp lệ. Validate đầu vào ở tầng service giúp API có phản hồi nhất quán giữa các adapter.

## 11. Ví dụ service hoàn chỉnh

```java
import java.util.ArrayList;
import java.util.List;

import org.springframework.data.keyvalue.core.KeyValueTemplate;
import org.springframework.data.keyvalue.core.query.Criteria;
import org.springframework.data.keyvalue.core.query.KeyValueQuery;
import org.springframework.stereotype.Service;

@Service
public class PersonRangeService {

    private final KeyValueTemplate template;

    public PersonRangeService(KeyValueTemplate template) {
        this.template = template;
    }

    private KeyValueQuery<Criteria> activePeopleQuery() {
        return new KeyValueQuery<>(
            Criteria.where("status").is("ACTIVE")
        );
    }

    public List<Person> findActivePeople(int pageNumber, int pageSize) {
        if (pageNumber < 0) {
            throw new IllegalArgumentException("pageNumber không được âm");
        }
        if (pageSize <= 0) {
            throw new IllegalArgumentException("pageSize phải lớn hơn 0");
        }

        int offset = Math.multiplyExact(pageNumber, pageSize);
        List<Person> result = new ArrayList<>();

        template.findInRange(
            activePeopleQuery(),
            Person.class,
            offset,
            pageSize
        ).forEach(result::add);

        return result;
    }
}
```

Service kiểm tra tham số, tính offset, gọi `findInRange` và chuyển kết quả thành `List` vì hợp đồng trả về của service cần collection. Nếu service chỉ cần stream qua các phần tử trong một lần xử lý, có thể trả về hoặc duyệt `Iterable` thay vì materialize.

## 12. Kiểm thử `findInRange`

Kiểm thử nên xác minh giới hạn số dòng, offset, điều kiện lọc và các trường hợp vượt biên:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.ArrayList;
import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.data.keyvalue.core.KeyValueTemplate;
import org.springframework.data.keyvalue.core.query.Criteria;
import org.springframework.data.keyvalue.core.query.KeyValueQuery;

@SpringBootTest
class PersonRangeTest {

    @Autowired
    KeyValueTemplate template;

    @Test
    void readsOnlyRequestedRange() {
        for (int i = 1; i <= 5; i++) {
            template.insert(new Person(
                "p-" + i, "Person " + i, "ACTIVE", 20 + i
            ));
        }

        KeyValueQuery<Criteria> query = new KeyValueQuery<>(
            Criteria.where("status").is("ACTIVE")
        );

        List<Person> result = new ArrayList<>();
        template.findInRange(query, Person.class, 1, 2)
            .forEach(result::add);

        assertThat(result).hasSize(2);
    }
}
```

Test trên minh họa việc yêu cầu hai kết quả sau khi bỏ qua một kết quả. Nếu cần xác minh chính xác entity nào xuất hiện, hãy cấu hình thứ tự ổn định được adapter hỗ trợ và assert theo ID. Không assert thứ tự ngầm của Map nếu chưa có hợp đồng sort.

Nên bổ sung các trường hợp:

1. `offset = 0` lấy từ đầu tập kết quả.
2. `rows` nhỏ hơn tổng số kết quả và giới hạn đúng số entity.
3. Offset gần cuối tập kết quả chỉ trả phần còn lại.
4. Offset vượt tổng số kết quả trả iterable rỗng.
5. Query không khớp entity nào trả iterable rỗng.
6. Điều kiện query được áp dụng trước khi chọn khoảng.
7. Đầu vào âm, page size bằng 0 và phép nhân tràn được xử lý ở service.
8. Sort ổn định được kiểm tra trên adapter thật nếu thứ tự là yêu cầu.

## 13. Lỗi thường gặp

**Nhầm offset với ID.** Offset là số kết quả bỏ qua, không phải ID bắt đầu hoặc số thứ tự ID.

**Nhầm rows là tổng số kết quả.** `rows` là số kết quả tối đa trong lần đọc hiện tại.

**Quên điều kiện query.** Khoảng được lấy trong tập kết quả thỏa query; thay đổi điều kiện có thể làm thay đổi nội dung từng trang.

**Cho rằng kết quả là `Page`.** `findInRange` trả về `Iterable`; tổng số phần tử cần lấy riêng bằng `count` nếu ứng dụng cần.

**Không sắp xếp trước khi phân trang.** Thứ tự không ổn định làm ranh giới offset thay đổi giữa các lần gọi.

**Cho rằng offset pagination không bị ảnh hưởng khi dữ liệu thay đổi.** Thêm hoặc xóa entity trước vị trí offset có thể làm lặp hoặc bỏ qua kết quả.

**Dùng offset lớn trên tập dữ liệu rất lớn mà không đo hiệu năng.** Query engine có thể phải duyệt nhiều phần tử để bỏ qua kết quả trước offset.

**Giả định Map adapter có độ bền.** `findInRange` chỉ giới hạn kết quả đọc; nó không thay đổi vòng đời dữ liệu trong bộ nhớ.

## 14. Checklist trước khi dùng `findInRange`

- Query xác định đúng kiểu entity và keyspace.
- Điều kiện Criteria tham chiếu đúng property và được query engine hỗ trợ.
- Offset bắt đầu từ 0 và không âm.
- Rows lớn hơn 0 và phù hợp giới hạn API.
- Phép tính offset từ page number không bị tràn số.
- Có thứ tự ổn định nếu kết quả được chia trang cho người dùng.
- Hiểu rằng phương thức trả `Iterable`, không có total count hoặc page metadata.
- Nếu cần tổng số, gọi `count` và chấp nhận đây là thao tác riêng.
- Đã đánh giá ảnh hưởng của dữ liệu thay đổi giữa các lần đọc.
- Đã đo chi phí trên adapter và kích thước dữ liệu thực tế.

`findInRange` giúp đọc một khoảng entity thỏa query bằng cách kết hợp điều kiện, offset và giới hạn số dòng. Để phân trang đáng tin cậy, ứng dụng cần xác định thứ tự ổn định, validate biên đầu vào, hiểu kết quả `Iterable` và đánh giá giới hạn của query engine cùng adapter đang sử dụng.
