# Tạo điều kiện bằng SpEL với SpelQueryEngine

Spring Data KeyValue có thể dùng Spring Expression Language (SpEL) để mô tả điều kiện truy vấn. Khi một `KeyValueAdapter` sử dụng `SpelQueryEngine`, biểu thức SpEL được đánh giá trên dữ liệu thuộc keyspace của entity để xác định những đối tượng thỏa điều kiện. Cách này cho phép viết điều kiện trực tiếp khi dùng `KeyValueTemplate`, thay vì phải tự duyệt collection và viết vòng lặp lọc trong service.

Ví dụ, biểu thức `lastname == 'targaryen'` chọn các đối tượng có thuộc tính `lastname` bằng chuỗi `targaryen`. Bài này trình bày cách tạo `KeyValueQuery`, thực thi bằng template, kết hợp điều kiện, sắp xếp, những yêu cầu đối với entity và các giới hạn về hiệu năng cũng như bảo mật.

## 1. SpEL và SpelQueryEngine có vai trò gì?

SpEL là ngôn ngữ biểu thức của Spring. Nó cho phép mô tả phép so sánh, logic và truy cập thuộc tính đối tượng. Trong Spring Data KeyValue, `SpelQueryEngine` là một implementation của `QueryEngine`, có nhiệm vụ thực thi các truy vấn dựa trên biểu thức SpEL đối với `KeyValueAdapter`.

Các thành phần liên quan:

- **`KeyValueAdapter`:** cung cấp dữ liệu và thao tác lưu trữ theo keyspace cho query engine.
- **`KeyValueQuery`:** bao bọc điều kiện truy vấn và các tùy chọn như sắp xếp.
- **`SpelQueryEngine`:** diễn giải điều kiện SpEL và đánh giá chúng trên các đối tượng trong keyspace.
- **`KeyValueTemplate`:** cung cấp API `find` để gửi query và nhận các đối tượng phù hợp.

Khi không cấu hình query engine khác, Spring Data KeyValue có thể sử dụng `SpelQueryEngine` cho truy vấn. Adapter cũng có thể cung cấp query engine riêng để tận dụng chức năng native của backend. Do đó, hãy xác minh engine thực tế của adapter nếu ứng dụng phụ thuộc vào một kiểu truy vấn cụ thể.

## 2. Tạo truy vấn đầu tiên bằng KeyValueQuery

Giả sử ứng dụng có entity `Person`:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("people")
public class Person {

    @Id
    private String id;

    private String firstname;
    private String lastname;
    private int age;

    public String getId() { return id; }
    public String getFirstname() { return firstname; }
    public String getLastname() { return lastname; }
    public int getAge() { return age; }

    public void setId(String id) { this.id = id; }
    public void setFirstname(String firstname) { this.firstname = firstname; }
    public void setLastname(String lastname) { this.lastname = lastname; }
    public void setAge(int age) { this.age = age; }
}
```

Tạo một `KeyValueQuery` chứa biểu thức SpEL, sau đó truyền query cùng kiểu entity vào `find`:

```java
import java.util.List;

import org.springframework.data.keyvalue.core.KeyValueTemplate;
import org.springframework.data.keyvalue.core.query.KeyValueQuery;

KeyValueQuery<String> query =
        new KeyValueQuery<>("lastname == 'targaryen'");

List<Person> people = template.find(query, Person.class);
```

Trong ví dụ này:

1. `KeyValueQuery<String>` giữ điều kiện dưới dạng chuỗi.
2. `lastname == 'targaryen'` là biểu thức SpEL được query engine đánh giá.
3. `Person.class` xác định kiểu dữ liệu và metadata/keyspace cần truy vấn.
4. `find` trả về danh sách các `Person` thỏa điều kiện.

Chuỗi truyền vào `KeyValueQuery` là biểu thức SpEL trực tiếp, không cần bọc thêm `#{...}`. Cú pháp `#{...}` thường gặp ở các ngữ cảnh value expression hoặc annotation khác của Spring; đừng tự động áp dụng nó vào chuỗi điều kiện `KeyValueQuery`.

## 3. Điều kiện so sánh thuộc tính

Biểu thức truy vấn thường bắt đầu bằng một phép so sánh giữa thuộc tính entity và giá trị. Ví dụ:

| Biểu thức | Ý nghĩa |
|---|---|
| `lastname == 'targaryen'` | Họ bằng `targaryen`. |
| `age >= 18` | Tuổi từ 18 trở lên. |
| `age < 65` | Tuổi nhỏ hơn 65. |
| `active == true` | Trạng thái active là `true`. |
| `nickname == null` | Thuộc tính nickname đang là `null`. |

Tên thuộc tính trong biểu thức phải tương ứng với property của entity. Với SpEL query trong Spring Data KeyValue, entity cần có getter và setter cho các property được truy vấn. Vì vậy, hãy kiểm tra JavaBean accessor của entity thay vì chỉ khai báo field private rồi kỳ vọng query engine luôn truy cập được.

Ví dụ lọc người từ 18 tuổi:

```java
KeyValueQuery<String> adultsQuery =
        new KeyValueQuery<>("age >= 18");

List<Person> adults = template.find(adultsQuery, Person.class);
```

Hãy bắt đầu với một điều kiện đơn giản, xác minh kết quả, sau đó mới kết hợp nhiều biểu thức. Khi dùng property lồng nhau hoặc kiểu dữ liệu đặc biệt, cần kiểm tra cú pháp SpEL và khả năng truy cập property của entity trong phiên bản đang dùng.

## 4. Kết hợp nhiều điều kiện

SpEL hỗ trợ các toán tử logic phổ biến như `and`, `or` và `not`. Ví dụ, tìm người có họ `targaryen` và tuổi ít nhất 18:

```java
KeyValueQuery<String> query = new KeyValueQuery<>(
        "lastname == 'targaryen' and age >= 18"
);

List<Person> adults = template.find(query, Person.class);
```

Có thể dùng ngoặc để làm rõ thứ tự kết hợp:

```java
KeyValueQuery<String> query = new KeyValueQuery<>(
        "(lastname == 'targaryen' or lastname == 'stark') and age >= 18"
);
```

Đọc biểu thức như một điều kiện boolean: mỗi property được đọc từ entity, các phép so sánh tạo ra kết quả đúng/sai, rồi toán tử logic kết hợp các kết quả đó. Việc đặt ngoặc giúp người đọc hiểu rõ nhóm điều kiện được áp dụng trước.

## 5. Ví dụ đầy đủ với KeyValueTemplate

Đoạn mã sau minh họa luồng tạo query và thực thi. Giả sử `template` là một bean `KeyValueTemplate` đã được cấu hình với adapter có hỗ trợ SpEL query:

```java
import java.util.List;

import org.springframework.data.keyvalue.core.KeyValueTemplate;
import org.springframework.data.keyvalue.core.query.KeyValueQuery;

public class PersonSearchService {

    private final KeyValueTemplate template;

    public PersonSearchService(KeyValueTemplate template) {
        this.template = template;
    }

    public List<Person> findAdultTargaryens() {
        KeyValueQuery<String> query = new KeyValueQuery<>(
                "lastname == 'targaryen' and age >= 18"
        );

        return template.find(query, Person.class);
    }
}
```

Trong ứng dụng Spring, nên inject template qua constructor như ví dụ. Nếu có nhiều template cho nhiều backend hoặc keyspace, dùng qualifier để chỉ rõ bean cần sử dụng. Không tự tạo adapter mới trong mỗi lần gọi query vì như vậy có thể truy vấn một store khác với store đang chứa dữ liệu.

## 6. Sắp xếp kết quả cùng điều kiện SpEL

`KeyValueQuery` có thể mang thêm thông tin sort. Ví dụ tìm người có họ `baratheon` và sắp xếp tuổi giảm dần:

```java
import org.springframework.data.domain.Sort;
import org.springframework.data.keyvalue.core.query.KeyValueQuery;

KeyValueQuery<String> query =
        new KeyValueQuery<>("lastname == 'baratheon'");

query.setSort(Sort.by(Sort.Direction.DESC, "age"));

List<Person> people = template.find(query, Person.class);
```

Query engine có thể thực hiện sort thông qua cơ chế comparator dựa trên property. Với SpEL sorting, entity cũng cần getter và setter cho property được dùng để sắp xếp. Khả năng và chi phí sắp xếp còn phụ thuộc adapter; một số backend có thể hỗ trợ thứ tự native, trong khi adapter khác phải xử lý kết quả ở tầng query engine.

Không nên mặc định thứ tự trả về của một truy vấn không có sort là ổn định. Nếu nghiệp vụ cần thứ tự xác định, hãy khai báo sort rõ ràng.

## 7. Giới hạn của SpEL query và hiệu năng

SpEL giúp mô tả điều kiện linh hoạt, nhưng không đồng nghĩa mọi truy vấn đều được backend thực hiện bằng index hoặc native query. Tùy adapter, query engine có thể cần duyệt các entry trong keyspace rồi đánh giá biểu thức trên từng đối tượng. Khi dữ liệu tăng, chi phí có thể tăng theo số lượng entry cần xét.

Hãy cân nhắc:

- Kiểm tra query engine mà adapter đang dùng.
- Đo thời gian thực thi với kích thước dữ liệu gần thực tế.
- Tránh biểu thức quá phức tạp nếu một query đơn giản đáp ứng yêu cầu.
- Dùng backend có index hoặc native query khi khối lượng dữ liệu và mẫu truy vấn đòi hỏi.
- Chỉ sort khi cần và kiểm tra chi phí của việc sắp xếp tập kết quả lớn.

Tài liệu Spring Data KeyValue khuyến nghị dùng SpEL expression compilation để cải thiện hiệu năng khi phù hợp. Có thể bật chế độ compiler bằng JVM system property:

```bash
-Dspring.expression.compiler.mode=IMMEDIATE
```

Hãy đo trước và sau khi bật trong phiên bản Spring Framework đang sử dụng. Compilation không biến một truy vấn quét toàn bộ keyspace thành truy vấn có index; nó chỉ có thể giảm chi phí đánh giá biểu thức.

## 8. Bảo mật: không nhận biểu thức SpEL tùy ý từ người dùng

SpEL là ngôn ngữ biểu thức mạnh, có khả năng truy cập property và trong một số evaluation context có thể gọi phương thức hoặc tham chiếu thành phần khác. Nếu ứng dụng lấy nguyên chuỗi từ HTTP request rồi đưa thẳng vào `KeyValueQuery`, người dùng có thể điều khiển logic được đánh giá.

Không làm như sau:

```java
// Không an toàn: expression đến trực tiếp từ request.
KeyValueQuery<String> query = new KeyValueQuery<>(request.getParameter("filter"));
```

Thay vào đó:

- Định nghĩa các biểu thức cố định trong mã nguồn hoặc cấu hình đáng tin cậy.
- Kiểm tra và ánh xạ lựa chọn lọc của người dùng sang những query đã được cho phép.
- Với giá trị tìm kiếm động, ưu tiên repository query method có tham số hoặc một API truy vấn có cơ chế binding an toàn phù hợp.
- Không ghép chuỗi đầu vào tùy ý vào biểu thức SpEL.
- Giới hạn dữ liệu và quyền truy cập ở tầng service; không coi việc giới hạn biểu thức là cơ chế phân quyền.

Ví dụ, nếu người dùng chỉ được chọn trạng thái `ACTIVE` hoặc `INACTIVE`, hãy kiểm tra enum đó rồi gọi một phương thức truy vấn cố định thay vì cho phép họ gửi bất kỳ biểu thức SpEL nào.

## 9. SpEL query với repository

Nếu ứng dụng sử dụng repository, có thể khai báo query method để Spring Data tạo truy vấn từ tên phương thức. Ví dụ:

```java
import java.util.List;
import org.springframework.data.repository.CrudRepository;

public interface PersonRepository extends CrudRepository<Person, String> {

    List<Person> findByLastname(String lastname);

    List<Person> findByLastnameAndAgeGreaterThanEqual(String lastname, int age);
}
```

Map repositories có thể sử dụng `SpelQueryCreator` để tạo điều kiện và sort từ tên phương thức. Đây là một đường dùng repository abstraction; khi cần viết điều kiện trực tiếp qua template, bạn có thể tạo `KeyValueQuery` với biểu thức SpEL và gọi `find`.

| Cách tiếp cận | Điểm mạnh | Cần lưu ý |
|---|---|---|
| `KeyValueQuery` + `SpelQueryEngine` | Mô tả điều kiện trực tiếp, linh hoạt khi thao tác qua template | Người viết phải quản lý biểu thức và tránh đầu vào không tin cậy. |
| Repository derived query | API theo miền, tham số được truyền tách khỏi tên phương thức | Phụ thuộc khả năng phân tích và hỗ trợ của query creator/adapter. |
| Query engine riêng của adapter | Có thể tận dụng truy vấn native hoặc index của backend | Phụ thuộc backend và implementation cụ thể. |

Chọn cách diễn đạt phù hợp với tầng ứng dụng. Repository thường thích hợp cho truy vấn nghiệp vụ lặp lại; template và query engine hữu ích khi cần điều khiển trực tiếp truy vấn ở tầng dữ liệu.

## 10. Những lỗi thường gặp

| Lỗi | Nguyên nhân | Cách xử lý |
|---|---|---|
| Dùng `#{...}` quanh toàn bộ query string | Nhầm cú pháp value expression với biểu thức `KeyValueQuery` | Truyền biểu thức SpEL trực tiếp, ví dụ `lastname == 'targaryen'`. |
| SpEL không đọc được property | Entity thiếu getter/setter hoặc tên property sai | Bổ sung accessor và kiểm tra chính tả tên property. |
| Query trả về rỗng | Dữ liệu, kiểu so sánh hoặc giá trị literal không khớp | Kiểm tra entity mẫu và thử một điều kiện đơn giản trước. |
| Truy vấn chậm khi dữ liệu lớn | Query engine/adapter phải xét nhiều entry hoặc sort tập lớn | Đo hiệu năng, xem xét index hoặc native query. |
| Ghép chuỗi request vào SpEL | Người dùng có thể điều khiển biểu thức được đánh giá | Dùng biểu thức tin cậy và ánh xạ input vào query được phép. |
| Kết quả không có thứ tự ổn định | Không khai báo sort | Thêm `Sort` khi thứ tự là yêu cầu nghiệp vụ. |
| Query hoạt động khác giữa các adapter | Query engine và khả năng backend khác nhau | Kiểm thử trên adapter thực tế và kiểm tra tài liệu backend. |

## 11. Bài tập thực hành và checklist

**Bài 1 — So sánh chuỗi:** lưu một số `Person` với các họ khác nhau, tạo `KeyValueQuery` lọc `lastname == 'targaryen'` và xác nhận kết quả.

**Bài 2 — So sánh số:** tạo query `age >= 18`, sau đó kết hợp thêm điều kiện họ bằng `and`.

**Bài 3 — Logic OR:** tìm người có họ `targaryen` hoặc `stark`, đồng thời tuổi từ 18 trở lên. Dùng ngoặc để biểu diễn đúng thứ tự logic.

**Bài 4 — Sort:** thêm `Sort` giảm dần theo tuổi và xác nhận thứ tự kết quả. Đảm bảo entity có accessor cần thiết.

**Bài 5 — So sánh cách truy vấn:** viết một derived query trong `PersonRepository` và một query trực tiếp bằng `KeyValueTemplate`; so sánh độ rõ ràng và khả năng tái sử dụng.

**Bài 6 — An toàn biểu thức:** thiết kế API lọc cho phép người dùng chọn một số trường và toán tử giới hạn. Ánh xạ lựa chọn sang query được kiểm soát, không nhận raw SpEL từ request.

- [ ] Tôi giải thích được vai trò của `KeyValueQuery` và `SpelQueryEngine`.
- [ ] Tôi tạo được biểu thức SpEL và thực thi bằng `template.find`.
- [ ] Tôi biết entity cần getter/setter cho property được query.
- [ ] Tôi kết hợp được điều kiện bằng `and`, `or` và ngoặc.
- [ ] Tôi khai báo được sort khi cần thứ tự ổn định.
- [ ] Tôi hiểu hiệu năng phụ thuộc query engine và adapter.
- [ ] Tôi không nhận raw SpEL expression từ đầu vào người dùng.
- [ ] Tôi biết khi nào nên dùng repository derived query hoặc native query của backend.

Khi dùng SpEL với Spring Data KeyValue, hãy bắt đầu bằng một biểu thức đơn giản, xác nhận property mapping và kết quả trên adapter đang sử dụng, rồi mới tăng độ phức tạp. `SpelQueryEngine` giúp diễn đạt điều kiện linh hoạt, nhưng khả năng truy vấn, hiệu năng và mức độ an toàn vẫn phụ thuộc query engine, adapter và cách ứng dụng kiểm soát biểu thức.

## Tài liệu tham khảo

- [Spring Data KeyValue — Template API](https://docs.spring.io/spring-data/keyvalue/reference/keyvalue/template.html)
- [Spring Data KeyValue — SpelQueryEngine API](https://docs.spring.io/spring-data/keyvalue/docs/current/api/org/springframework/data/keyvalue/core/SpelQueryEngine.html)
