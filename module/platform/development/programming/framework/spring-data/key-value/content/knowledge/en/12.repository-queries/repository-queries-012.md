# Đọc lỗi khởi tạo repository khi tên phương thức không hợp lệ

Spring Data tạo implementation cho repository interface dựa trên metadata của entity và quy ước tên phương thức. Với derived query, tên như `findByLastname` được phân tích để xác định property `lastname`, điều kiện truy vấn và kiểu kết quả. Nếu tên phương thức viết sai, property không tồn tại hoặc cấu trúc query không phù hợp, Spring có thể không tạo được repository bean. Lỗi thường xuất hiện ngay khi `ApplicationContext` khởi tạo, trước khi ứng dụng nhận request đầu tiên.

Để chẩn đoán đúng, cần đọc chuỗi exception từ ngoài vào trong rồi tìm nguyên nhân gốc. `BeanCreationException` thường cho biết bean repository không được tạo; `QueryCreationException` cho biết Spring Data không tạo được query cho một phương thức; `PropertyReferenceException` thường chỉ ra tên property không tồn tại hoặc property path không hợp lệ. Tên exception và cách bọc lỗi có thể thay đổi theo phiên bản và thời điểm bootstrap, nhưng phần `Caused by` thường giúp xác định vấn đề cụ thể.

## 1. Derived query được tạo như thế nào?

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

    // Constructor, getter và setter được lược bỏ.
}
```

Repository khai báo các phương thức truy vấn theo quy ước:

```java
import java.util.List;
import org.springframework.data.repository.CrudRepository;

public interface PersonRepository extends CrudRepository<Person, String> {

    List<Person> findByLastname(String lastname);

    List<Person> findByLastnameAndAgeGreaterThanEqual(
            String lastname,
            int age
    );
}
```

Khi Spring Data khởi tạo repository, nó phân tích tên phương thức, xác định phần tiền tố như `findBy`, tách các điều kiện và giải quyết từng property path trên metadata của `Person`. Với Spring Data KeyValue, query creator của module tạo điều kiện mà query engine/adapter có thể thực thi.

Quy trình khái niệm:

1. Spring phát hiện repository interface qua cấu hình repository scanning.
2. Repository factory tạo proxy cho interface.
3. Spring Data phân tích các phương thức query cần derived query.
4. Property path được đối chiếu với metadata entity.
5. Query creator tạo cấu trúc query phù hợp.
6. Repository proxy được hoàn tất và có thể được inject vào service.

Nếu bước phân tích hoặc tạo query thất bại, repository có thể không được khởi tạo thành công. Vì vậy, một lỗi đặt tên method có thể làm ứng dụng dừng ngay ở giai đoạn startup.

## 2. Ví dụ tên phương thức sai property

Giả sử entity có property `lastname`, nhưng repository viết nhầm:

```java
public interface PersonRepository extends CrudRepository<Person, String> {

    List<Person> findByLastnmae(String lastname);
}
```

`Lastnmae` bị đảo vị trí ký tự. Spring Data cố gắng phân giải property `lastnmae` trên entity `Person`, nhưng entity chỉ có `lastname`. Khi query được tạo, quá trình phân tích property path có thể ném `PropertyReferenceException` với thông báo tương tự:

```text
No property 'lastnmae' found for type 'Person'
```

Thông báo có thể khác về dấu nháy, tên kiểu hoặc định dạng giữa các phiên bản. Phần quan trọng là tên property không được tìm thấy trên kiểu entity được nêu trong exception.

Sửa tên method thành:

```java
List<Person> findByLastname(String lastname);
```

Đây là lỗi phổ biến vì Java compiler vẫn biên dịch được interface. Compiler kiểm tra cú pháp Java và kiểu tham số, nhưng không biết `lastname` có phải property hợp lệ trong metadata Spring Data hay không. Lỗi chỉ xuất hiện khi Spring Data phân tích method.

## 3. Đọc chuỗi exception từ ngoài vào trong

Khi repository bean không được tạo, log có thể chứa nhiều lớp exception lồng nhau. Ví dụ khái niệm:

```text
ApplicationContext startup failed
  BeanCreationException:
    Error creating bean with name 'personRepository'
      QueryCreationException:
        Could not create query for method ...
          PropertyReferenceException:
            No property 'lastnmae' found for type 'Person'
```

Mỗi lớp cung cấp một góc nhìn:

| Exception | Ý nghĩa thường gặp | Câu hỏi cần trả lời |
|---|---|---|
| `BeanCreationException` | Spring không tạo hoặc khởi tạo được bean | Bean nào thất bại? Repository hay service phụ thuộc repository? |
| `QueryCreationException` | Spring Data không tạo được query cho method | Method nào đang được phân tích? |
| `PropertyReferenceException` | Không phân giải được property trong entity path | Property nào sai, thiếu hoặc nằm trên sai kiểu entity? |
| `UnsatisfiedDependencyException` | Một bean không thể nhận dependency cần thiết | Bean nào phụ thuộc repository đang lỗi? |

Đây là các exception thường thấy, không phải chuỗi bắt buộc trong mọi phiên bản. Có trường hợp log hiển thị `UnsatisfiedDependencyException` trước `BeanCreationException`, hoặc lỗi được bọc theo một dạng khác. Hãy đọc toàn bộ phần `Caused by`, tìm exception sâu nhất có thông tin cụ thể và đối chiếu method được nêu.

### 3.1. Không dừng ở dòng Error đầu tiên

Dòng đầu tiên thường chỉ nói startup thất bại. Nó chưa chắc cho biết nguyên nhân. Khi đọc log:

1. Tìm tên repository bean trong thông báo `Error creating bean`.
2. Tìm method được nhắc trong `Could not create query for method`.
3. Tìm exception gốc ở phần `Caused by` cuối cùng có nội dung cụ thể.
4. Ghi lại property path và entity type mà Spring Data không phân giải được.
5. Mở repository interface và entity tương ứng để đối chiếu.

Nếu log bị cắt, tăng giới hạn output hoặc chạy lại ứng dụng với log đầy đủ. Không chỉ sao chép một dòng `ApplicationContext failed to start`, vì dòng đó thường không đủ để sửa lỗi.

## 4. Các dạng tên method không hợp lệ

### 4.1. Sai chính tả property

```java
List<Person> findByLastnmae(String value);
```

Sửa thành `findByLastname`. Hãy kiểm tra tên property thực tế trong entity, không chỉ tên cột hoặc tên hiển thị trong JSON.

### 4.2. Dùng property không tồn tại

```java
List<Person> findByEmail(String email);
```

Nếu `Person` không có property `email`, query không thể được tạo theo property đó. Có thể entity chưa khai báo field, property đã đổi tên hoặc bạn đang viết query cho nhầm kiểu entity.

### 4.3. Nhầm tên getter với tên property

```java
List<Person> findByGetLastname(String lastname);
```

`getLastname()` là accessor của property `lastname`; nó không làm property có tên `getLastname`. Derived query phải dùng tên property:

```java
List<Person> findByLastname(String lastname);
```

### 4.4. Nested property path không rõ ràng

Giả sử `Person` có `address` và `Address` có `city`:

```java
List<Person> findByAddress_City(String city);
```

Dấu gạch dưới làm rõ ranh giới traversal từ `address` sang `city`. Nếu entity cũng có một property tên `addressCity`, tên method không có dấu phân tách có thể được parser diễn giải theo một đường dẫn khác. Khi có nguy cơ nhập nhằng, dùng `_` để làm rõ property path và kiểm tra metadata thực tế.

Nếu `Address` không có property `city`, lỗi sẽ chỉ ra phần path không phân giải được và kiểu entity trung gian liên quan.

### 4.5. Dùng từ khóa query không đúng vị trí

Tên method derived query có cấu trúc gồm tiền tố, `By`, property và keyword điều kiện. Ví dụ:

```java
List<Person> findByAgeGreaterThanEqual(int age);
```

Nếu đặt sai keyword hoặc viết một hậu tố mà parser hiểu là tên property, Spring Data có thể tìm một property không tồn tại thay vì hiểu đó là toán tử. Khi gặp lỗi `No property ... found`, hãy kiểm tra xem phần cuối method có bị hiểu nhầm thành property path hay không.

Không phải mọi keyword của Spring Data đều được mọi query creator hoặc adapter hỗ trợ. Cú pháp có thể được nhận diện nhưng query engine vẫn có thể không thực thi được một điều kiện nhất định. Cần phân biệt lỗi phân tích tên/property với giới hạn của query engine.

## 5. Sai số lượng tham số hoặc kiểu tham số

Mỗi điều kiện trong method name có thể yêu cầu một hoặc nhiều tham số. Ví dụ, `Between` thường cần hai biên; `GreaterThan` cần một giá trị so sánh. Method signature phải khớp với cấu trúc query mà query creator tạo ra.

```java
// Ý định khoảng tuổi: cần hai giá trị biên.
List<Person> findByAgeBetween(int minAge, int maxAge);
```

Khi số lượng hoặc kiểu tham số không phù hợp, lỗi có thể xuất hiện trong lúc tạo query hoặc khi phương thức được gọi, tùy query creator, kiểu biểu thức và phiên bản. Hãy đối chiếu từng phần điều kiện với tham số tương ứng, đồng thời xác nhận kiểu tham số tương thích với property.

Ví dụ, nếu `age` là `Integer`, không nên truyền một chuỗi định dạng tùy ý rồi mong query engine tự chuyển đổi trong mọi trường hợp. Hãy dùng kiểu phù hợp và chuyển đổi dữ liệu ở ranh giới ứng dụng.

## 6. Sai kiểu trả về hoặc cardinality không phù hợp

Kiểu trả về cần phản ánh số lượng kết quả mà phương thức truy vấn có thể tạo ra:

```java
Person findByLastname(String lastname);       // kỳ vọng một kết quả
List<Person> findAllByLastname(String lastname); // nhiều kết quả
Optional<Person> findFirstByLastname(String lastname); // tối đa một kết quả
```

Nếu điều kiện không bảo đảm duy nhất nhưng method khai báo một entity đơn, có thể phát sinh lỗi khi thực thi nếu có nhiều kết quả. Đây có thể không phải lỗi parse tên method tại startup. Hãy phân biệt lỗi tạo query với lỗi cardinality khi truy vấn thực tế chạy.

Với KeyValue, khả năng hỗ trợ return type và cách query engine xử lý kết quả còn phụ thuộc phiên bản và adapter. Khi cần một kết quả duy nhất, hãy bảo đảm điều kiện thật sự duy nhất hoặc dùng một phương thức có giới hạn kết quả phù hợp được hỗ trợ.

## 7. Vì sao lỗi có thể xuất hiện lúc startup?

Ở chế độ repository bootstrap thông thường, Spring tạo repository bean trong quá trình khởi tạo `ApplicationContext`. Khi factory phân tích query method và không tạo được query, bean repository không hoàn tất. Các bean service cần repository đó cũng có thể thất bại do dependency không được đáp ứng.

Do vậy, ứng dụng có thể dừng trước khi mở cổng HTTP. Đây là hành vi có ích: lỗi cấu hình được phát hiện sớm thay vì chỉ xuất hiện khi một endpoint hiếm khi được gọi.

Một số cấu hình hoặc chế độ bootstrap trì hoãn có thể làm thời điểm khởi tạo repository thay đổi. Với lazy/deferred initialization, lỗi có thể xuất hiện ở lần truy cập đầu tiên hoặc ở giai đoạn bootstrap sau đó. Không nên kết luận một method hợp lệ chỉ vì ứng dụng chưa báo lỗi ngay khi process bắt đầu; hãy kiểm tra repository thực sự đã được khởi tạo chưa.

Không dùng lazy initialization để che giấu lỗi tên method. Nó chỉ thay đổi thời điểm lỗi xuất hiện, không sửa query.

## 8. Quy trình chẩn đoán có hệ thống

Khi ứng dụng không khởi động do repository query, thực hiện theo thứ tự:

1. **Xác định repository bean:** đọc tên bean trong `BeanCreationException` hoặc `UnsatisfiedDependencyException`.
2. **Xác định method:** tìm đầy đủ tên method được nhắc trong `QueryCreationException`.
3. **Đọc nguyên nhân sâu nhất:** tìm `PropertyReferenceException` hoặc lỗi cụ thể của query creator/adapter.
4. **Đối chiếu entity:** xác nhận entity type, property name, kiểu dữ liệu, accessor và `@Id`.
5. **Kiểm tra property path:** với nested property, đi từng cấp và dùng `_` khi cần phân định.
6. **Kiểm tra keyword:** xác nhận keyword đúng vị trí và được query creator của module hỗ trợ.
7. **Kiểm tra tham số và return type:** số lượng, thứ tự, kiểu dữ liệu và cardinality phải phù hợp.
8. **Chạy test khởi tạo context:** để lỗi xuất hiện sớm và có log tập trung.
9. **Chạy test gọi query:** xác nhận điều kiện được thực thi đúng trên adapter đang dùng.

Ví dụ, nếu log nói `No property 'adressCity' found for type 'Person'`, hãy kiểm tra xem entity có `address` hay `adress`, `Address` có `city` hay không và method nên viết `findByAddress_City` hay không. Sửa đúng nguyên nhân trong method/entity, sau đó chạy lại context test.

## 9. Kiểm thử repository ngay khi khởi tạo context

Một bài test nhỏ có thể xác nhận repository được tạo và query method có thể được phân tích:

```java
import static org.junit.jupiter.api.Assertions.assertNotNull;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class PersonRepositoryBootstrapTest {

    @Autowired
    private PersonRepository people;

    @Test
    void repositoryIsCreated() {
        assertNotNull(people);
    }
}
```

Khi context khởi tạo, Spring phải tạo repository bean. Nếu một derived query không hợp lệ và được khởi tạo eager, test sẽ thất bại trước khi vào thân test. Điều này giúp phát hiện lỗi sớm trong CI.

Tuy nhiên, test chỉ inject repository chưa chứng minh mọi query method đều trả kết quả đúng. Hãy viết thêm integration test lưu dữ liệu mẫu và gọi từng method để kiểm tra property path, null semantics, keyword, sort và hành vi của adapter.

## 10. Phân biệt lỗi parse với lỗi thực thi

| Thời điểm | Dạng lỗi có thể gặp | Hướng điều tra |
|---|---|---|
| Repository bootstrap | Property không tồn tại, method name không parse được, query không tạo được | Đọc `QueryCreationException` và `PropertyReferenceException`, kiểm tra method/entity. |
| Lần gọi query | Kiểu dữ liệu không chuyển đổi được, property lồng nhau null, query engine không đánh giá được biểu thức | Kiểm tra dữ liệu đầu vào, object graph và exception evaluation. |
| Backend execution | Adapter/backend không hỗ trợ thao tác, lỗi kết nối hoặc lỗi native query | Kiểm tra adapter, backend log và hợp đồng query engine. |
| Sau khi có kết quả | Nhiều kết quả trong khi method mong một, conversion hoặc mapping kết quả sai | Kiểm tra cardinality, return type và mapping. |

Không phải mọi lỗi query đều là lỗi khởi tạo. Nếu repository bean đã được tạo nhưng một truy vấn thất bại khi gọi, hãy điều tra giai đoạn thực thi thay vì sửa tên method một cách ngẫu nhiên.

## 11. Những cách xử lý không nên dùng

**Không xóa method đang lỗi mà không xác định nguyên nhân.** Nếu method phản ánh nhu cầu nghiệp vụ, hãy sửa property path hoặc query phù hợp thay vì bỏ truy vấn và để thiếu chức năng.

**Không đổi tên property entity chỉ để làm vừa một method sai.** Entity nên phản ánh mô hình miền. Sửa method để khớp property thực tế, trừ khi tên property trong entity thực sự sai về thiết kế.

**Không bắt lỗi khởi tạo rồi tiếp tục với repository chưa sẵn sàng.** Nếu query không thể được tạo, việc che exception chỉ khiến lỗi xuất hiện muộn hơn và khó truy vết.

**Không coi lazy initialization là cách sửa lỗi.** Nó chỉ trì hoãn thời điểm repository được tạo.

**Không nhầm parser thành query engine.** Method có thể parse được nhưng adapter vẫn không hỗ trợ điều kiện; ngược lại, property sai có thể khiến query chưa bao giờ được thực thi.

## 12. Bài tập thực hành và checklist

**Bài 1 — Sai chính tả:** đổi `findByLastname` thành `findByLastnmae`, chạy test context và đọc exception sâu nhất. Sửa lại method rồi xác nhận ứng dụng khởi tạo được.

**Bài 2 — Property không tồn tại:** thêm `findByEmail` khi entity chưa có email. Xác định property nào bị thiếu và kiểu entity trong thông báo.

**Bài 3 — Nested path:** tạo `findByAddress_City`, sau đó cố ý viết sai `findByAdress_City`. So sánh lỗi và sửa đúng property path.

**Bài 4 — Keyword và tham số:** khai báo query dùng `Between`, thử thiếu một tham số và đổi kiểu tham số. Ghi nhận lỗi xảy ra khi bootstrap hay khi gọi method trong phiên bản đang dùng.

**Bài 5 — Parse hay execute:** tạo một method parse được nhưng dùng dữ liệu lồng nhau không hợp lệ hoặc điều kiện adapter không hỗ trợ. Phân loại lỗi theo thời điểm và nguyên nhân.

- [ ] Tôi hiểu Spring Data phân tích derived query khi tạo repository.
- [ ] Tôi nhận diện được `BeanCreationException`, `QueryCreationException` và `PropertyReferenceException`.
- [ ] Tôi biết đọc phần `Caused by` để tìm nguyên nhân gốc.
- [ ] Tôi đối chiếu được property path với entity và accessor.
- [ ] Tôi dùng `_` để làm rõ nested property khi cần.
- [ ] Tôi kiểm tra keyword, tham số và return type.
- [ ] Tôi phân biệt lỗi bootstrap với lỗi khi thực thi query.
- [ ] Tôi có test khởi tạo context để phát hiện query sai sớm.

Khi repository không khởi tạo được, hãy bắt đầu từ method được nêu trong exception và property path mà Spring Data không phân giải được. `BeanCreationException` thường cho biết bean thất bại, `QueryCreationException` chỉ ra query method, còn `PropertyReferenceException` thường xác định property sai. Sửa đúng tên method hoặc mô hình entity, sau đó xác nhận bằng context test và integration test trên adapter thực tế.
