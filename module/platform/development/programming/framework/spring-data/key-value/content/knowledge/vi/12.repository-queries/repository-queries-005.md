# Giá trị null, thuộc tính lồng nhau và điều kiện không được hỗ trợ

Derived query của Spring Data cho phép mô tả điều kiện truy vấn qua tên phương thức repository. Với Spring Data KeyValue, các điều kiện này được chuyển thành biểu thức truy vấn để query engine đánh giá trên dữ liệu trong keyspace của entity. Những trường hợp có giá trị `null`, property lồng nhau hoặc toán tử không được query engine hỗ trợ cần được thiết kế và kiểm thử cẩn thận.

Ba câu hỏi cần trả lời khi xây dựng một repository query là: property nào đang được truy cập, giá trị `null` được hiểu ra sao và adapter/query engine có thực thi được điều kiện đó hay không. Một phương thức có tên hợp lệ về cú pháp chưa chắc đã có ngữ nghĩa được hỗ trợ bởi mọi adapter.

## 1. Khai báo repository query cơ bản

Giả sử ứng dụng lưu thông tin người dùng và địa chỉ:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("people")
public class Person {

    @Id
    private String id;

    private String firstname;
    private String lastname;
    private String nickname;
    private Address address;

    // Constructor, getter và setter được lược bỏ.
}

public class Address {

    private String city;
    private String country;

    // Constructor, getter và setter được lược bỏ.
}
```

Repository có thể khai báo các phương thức theo property:

```java
import java.util.List;
import org.springframework.data.repository.CrudRepository;

public interface PersonRepository extends CrudRepository<Person, String> {

    List<Person> findByLastname(String lastname);

    List<Person> findByNicknameIsNull();

    List<Person> findByAddress_City(String city);
}
```

Spring Data phân tích tên phương thức, xác định property path và tạo truy vấn dựa trên query creator mà module đang dùng. Với KeyValue, khả năng thực thi cuối cùng còn phụ thuộc `QueryEngine` và adapter.

## 2. Tìm property có giá trị null

Để tìm entity có một property bằng `null`, dùng keyword `IsNull` hoặc `Null` theo cú pháp derived query được hỗ trợ:

```java
List<Person> findByNicknameIsNull();
```

Phương thức này diễn đạt điều kiện `nickname` có giá trị null. Có thể viết điều kiện ngược lại bằng `IsNotNull`:

```java
List<Person> findByNicknameIsNotNull();
```

Hai phương thức có ý nghĩa rõ ràng hơn việc truyền một tham số có thể null:

| Phương thức | Ý định |
|---|---|
| `findByNicknameIsNull()` | Chỉ định tường minh rằng nickname phải null. |
| `findByNicknameIsNotNull()` | Chỉ định tường minh rằng nickname phải khác null. |
| `findByNickname(value)` | So sánh nickname với giá trị được truyền; nếu value có thể null, cần xác minh cách query creator diễn giải. |

Khi `null` là một phần quan trọng của quy tắc nghiệp vụ, ưu tiên phương thức `IsNull`/`IsNotNull` để ý định không phụ thuộc vào cách xử lý tham số null của từng query creator.

### 2.1. Null khác chuỗi rỗng

`null`, chuỗi rỗng `""` và chuỗi chỉ chứa khoảng trắng là ba trạng thái khác nhau:

```java
person.setNickname(null);  // không có giá trị
person.setNickname("");    // chuỗi có độ dài 0
person.setNickname("   "); // có ký tự khoảng trắng
```

`findByNicknameIsNull()` chỉ biểu đạt điều kiện null. Nó không tự động tìm chuỗi rỗng hoặc chuỗi trắng. Nếu nghiệp vụ muốn xem các trạng thái này tương đương, hãy chuẩn hóa dữ liệu ở tầng ứng dụng hoặc khai báo điều kiện riêng được query engine hỗ trợ.

### 2.2. Null và property không tồn tại

Với entity Java thông thường, property được khai báo trong class và có thể mang giá trị null. Đây là điều khác với một document hoặc map động có thể không chứa field đó.

Khi dùng Map adapter để lưu object Java, property null thường là trạng thái của field trong object. Khi dùng backend serialize thành document, converter có thể bỏ qua field null hoặc biểu diễn nó theo quy tắc riêng. Vì vậy, không nên mặc định khái niệm “field không tồn tại” và “field có giá trị null” giống nhau trên mọi backend.

Nếu ứng dụng cần phân biệt ba trạng thái: chưa cung cấp, đã cung cấp null và có giá trị, hãy mô hình hóa rõ ràng ở tầng miền, ví dụ bằng wrapper/command object hoặc một trạng thái riêng; đừng dựa vào hành vi serialize ngầm.

## 3. Null parameter trong derived query

Một phương thức như:

```java
List<Person> findByNickname(String nickname);
```

có thể được gọi với tham số `null`. Cách query creator chuyển tham số đó thành điều kiện phụ thuộc implementation. Trong các derived query Spring Data phổ biến, tham số null cho phép so sánh equality có thể được chuyển thành điều kiện kiểm tra null; tuy nhiên cần kiểm tra với phiên bản Spring Data KeyValue và query engine thực tế.

Không nên dựa vào một lời gọi mơ hồ nếu ý định có thể được viết rõ:

```java
List<Person> findByNicknameIsNull();
List<Person> findByNicknameIsNotNull();
```

Nếu phương thức cần tìm theo giá trị do client gửi, hãy xác định rõ API xử lý trường hợp client bỏ qua tham số, gửi JSON `null` hoặc gửi chuỗi rỗng. Ba tình huống này có thể mang ý nghĩa nghiệp vụ khác nhau.

## 4. Truy vấn thuộc tính lồng nhau

Property path có thể đi qua object lồng nhau. Với `Person.address.city`, repository có thể khai báo:

```java
List<Person> findByAddressCity(String city);
```

Để chỉ rõ ranh giới giữa property `address` và `city`, có thể dùng dấu gạch dưới:

```java
List<Person> findByAddress_City(String city);
```

Dấu `_` giúp parser hiểu rõ đường dẫn `address.city`, đặc biệt khi entity có những property tên gần giống nhau. Ví dụ, nếu `Person` đồng thời có property `addressCity` và object `address` chứa property `city`, việc chỉ dùng camel case có thể tạo ra cách phân tích không như mong đợi. Dùng dấu `_` để chỉ định rõ traversal.

Property path phải khớp với cấu trúc entity và quy ước truy cập property mà mapping/query engine sử dụng. Hãy khai báo getter/setter phù hợp cho các property tham gia truy vấn và kiểm thử với entity thực tế.

### 4.1. Điều kiện trên property lồng nhau

Có thể kết hợp nested property với điều kiện khác:

```java
List<Person> findByAddress_CityAndAddress_Country(
        String city,
        String country
);
```

Hoặc tìm theo property lồng nhau có giá trị null:

```java
List<Person> findByAddress_CityIsNull();
```

Những phương thức này chỉ hữu ích khi query creator có thể phân tích property path và query engine có thể truy cập giá trị ở từng cấp. Hãy bắt đầu với một nested property đơn, sau đó mới kết hợp nhiều điều kiện.

### 4.2. Khi object trung gian là null

Một trường hợp cần chú ý là `Person.address == null`. Khi truy vấn `address.city`, query engine phải đi qua object `address` để đọc `city`. Nếu object trung gian null, việc truy cập property lồng nhau có thể không đánh giá được và có thể phát sinh lỗi evaluation thay vì tự động xem `city` là null.

Không giả định rằng:

```java
findByAddress_CityIsNull()
```

sẽ bao gồm cả người không có object `address`. Ngữ nghĩa phụ thuộc query creator và cách biểu thức được đánh giá. Hãy tạo test cho ít nhất ba trường hợp:

1. `address` là null.
2. `address` khác null nhưng `address.city` là null.
3. `address` và `address.city` đều có giá trị.

Nếu nghiệp vụ cần tìm cả hai trường hợp đầu, cân nhắc chuẩn hóa mô hình để luôn có object Address, lưu trạng thái riêng, hoặc viết truy vấn/logic service có xử lý null tường minh. Đừng dùng safe navigation trong một derived method name; cú pháp method name không phải biểu thức SpEL tùy ý.

## 5. Property path nhiều cấp và kiểu dữ liệu

Property lồng nhau có thể đi qua nhiều cấp, ví dụ `order.customer.address.city`. Tuy nhiên, mỗi cấp làm tăng phụ thuộc vào cấu trúc object và khả năng truy cập của query engine.

Trước khi dùng path sâu, hãy xem xét:

- Property trung gian có thể null không?
- Getter có trả về object mà query engine mong đợi không?
- Kiểu cuối cùng có hỗ trợ phép so sánh đang dùng không?
- Entity có thể thay đổi cấu trúc trong tương lai không?
- Adapter có cần duyệt toàn bộ entry để đánh giá path không?

Với property kiểu enum, ngày giờ, số hoặc kiểu miền tùy chỉnh, cần xác minh quy tắc chuyển đổi và so sánh. Không nên giả định mọi kiểu đều có thể so sánh bằng cùng toán tử hoặc cùng định dạng literal.

## 6. Điều kiện không được hỗ trợ

Tên method derived query được phân tích theo tập keyword và khả năng của query creator. Một số điều kiện có thể được parser nhận diện nhưng không được query engine hoặc adapter hiện tại thực thi. Ví dụ, backend có thể không hỗ trợ join giữa keyspace, subquery, aggregation, full-text search hoặc một toán tử đặc thù của hệ quản trị dữ liệu khác.

Các giới hạn thường gặp cần kiểm tra:

- **Join giữa các entity/keyspace:** abstraction KeyValue không tự cung cấp join quan hệ như SQL.
- **Aggregation và group-by:** đếm theo nhóm, tổng hợp nhiều trường hoặc pipeline phức tạp phụ thuộc backend/query engine.
- **Toán tử đặc thù:** regex, full-text, geo query hoặc toán tử riêng của một database không tự động có mặt trong mọi adapter.
- **Truy vấn collection phức tạp:** kiểm tra phần tử lồng nhau, nested collection hoặc kết hợp nhiều tầng có thể không được hỗ trợ.
- **Projection và fetch strategy:** khả năng chỉ lấy một phần field hoặc kiểm soát cách tải dữ liệu phụ thuộc module và backend.
- **Paging và sorting:** chữ ký API có thể tồn tại nhưng cách thực thi và chi phí phụ thuộc adapter; cần kiểm tra hỗ trợ thực tế.

Danh sách trên là các nhóm tính năng cần xác minh, không phải tuyên bố rằng mọi query engine đều thiếu chúng. Một adapter chuyên biệt có thể hỗ trợ một số tính năng bằng native query. Ngược lại, một derived query hợp lệ về cú pháp vẫn có thể thất bại khi implementation không hỗ trợ toán tử tương ứng.

### 6.1. Nhận biết lỗi không hỗ trợ

Lỗi có thể xuất hiện khi Spring tạo repository query, lúc khởi động application context hoặc chỉ khi phương thức được gọi, tùy cách query được phân tích và trì hoãn thực thi. Đọc exception để xác định phần nào thất bại:

- Parser không nhận ra tên method hoặc property path.
- Query creator không thể tạo điều kiện cho keyword.
- Query engine không thể đánh giá biểu thức.
- Adapter/backend không hỗ trợ thao tác hoặc kiểu dữ liệu.

Không nên xử lý mọi lỗi query bằng cách bắt `Exception` rồi trả về danh sách rỗng. Cách đó che giấu lỗi cấu hình và có thể làm ứng dụng báo “không có kết quả” trong khi truy vấn thực tế chưa chạy được.

## 7. Chọn giải pháp khi điều kiện không được hỗ trợ

Khi derived query không đáp ứng yêu cầu, cân nhắc theo thứ tự:

1. **Đơn giản hóa điều kiện:** tách một query phức tạp thành các bước rõ ràng nếu tập dữ liệu nhỏ và việc tải dữ liệu là chấp nhận được.
2. **Dùng query method khác:** diễn đạt bằng keyword và property path mà query creator hỗ trợ.
3. **Dùng `KeyValueTemplate`/query engine:** tạo query trực tiếp nếu query engine hiện tại hỗ trợ biểu thức đó.
4. **Dùng adapter hoặc native query chuyên biệt:** tận dụng khả năng của backend khi có yêu cầu join, index, aggregation hoặc toán tử riêng.
5. **Điều chỉnh mô hình dữ liệu:** lưu một thuộc tính dẫn xuất hoặc một read model phù hợp với mẫu truy vấn thường dùng.

Nếu phải lọc ở tầng ứng dụng, hãy giới hạn số lượng dữ liệu đọc, kiểm tra chi phí bộ nhớ và độ trễ. Không nên tải toàn bộ keyspace vào heap chỉ để thực hiện một điều kiện mà backend có thể xử lý hiệu quả hơn.

## 8. Thiết kế method name dễ hiểu

Tên method cần thể hiện đúng ý định và tránh nhập nhằng property path. Ví dụ:

```java
public interface PersonRepository extends CrudRepository<Person, String> {

    List<Person> findByNicknameIsNull();

    List<Person> findByNicknameIsNotNull();

    List<Person> findByAddress_City(String city);

    List<Person> findByAddress_CityAndAddress_Country(
            String city,
            String country
    );
}
```

Nếu tên method quá dài, đó có thể là dấu hiệu truy vấn đang gắn chặt với một object graph sâu. Khi đó, hãy cân nhắc một phương thức custom có tên nghiệp vụ rõ ràng hoặc một read model đơn giản hơn.

## 9. Kiểm thử null và nested property

Với Map adapter, hãy tạo dữ liệu có đủ trạng thái để xác nhận semantics:

| Person | nickname | address | city |
|---|---|---|---|
| P1 | `null` | object Address | `Hanoi` |
| P2 | `""` | object Address | `HCMC` |
| P3 | `"Ally"` | object Address | `null` |
| P4 | `"Bee"` | `null` | không áp dụng |

Sau đó kiểm thử:

1. `findByNicknameIsNull()` có chọn đúng P1 không?
2. `findByNicknameIsNotNull()` có trả P2, P3 và P4 theo semantics mong đợi không?
3. `findByAddress_City("Hanoi")` có chọn P1 không?
4. `findByAddress_CityIsNull()` xử lý P3 và P4 thế nào?
5. Nếu truy vấn nested property thất bại với P4, exception xuất hiện ở giai đoạn nào?
6. Query có phân biệt chuỗi rỗng với null không?

Ví dụ JUnit cho trường hợp null đơn giản:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.List;
import org.junit.jupiter.api.Test;

class PersonRepositoryTest {

    private PersonRepository people;

    @Test
    void findsPeopleWithNullNickname() {
        people.save(person("p-1", null));
        people.save(person("p-2", "Ally"));

        List<Person> result = people.findByNicknameIsNull();

        assertEquals(1, result.size());
        assertEquals("p-1", result.get(0).getId());
    }
}
```

Đây là khung test: cần inject repository từ context đã cấu hình adapter Map và tạo store cô lập cho mỗi test. Bổ sung test riêng cho nested object null thay vì suy luận từ test nickname.

## 10. Những nhầm lẫn thường gặp

| Nhầm lẫn | Thực tế | Cách xử lý |
|---|---|---|
| `IsNull` giống tìm chuỗi rỗng | Null và empty string là hai giá trị khác nhau | Kiểm thử và chuẩn hóa theo quy tắc miền. |
| Property lồng nhau null luôn được xem là null | Truy cập object trung gian null có thể lỗi khi đánh giá | Test riêng object trung gian null và property cuối null. |
| Tên method hợp lệ nghĩa là adapter hỗ trợ | Parser, query creator và backend có các giới hạn riêng | Xác minh lúc khởi động và lúc thực thi. |
| Mọi database operator đều có trong KeyValue | Adapter/query engine có thể chỉ hỗ trợ một tập điều kiện | Dùng API native hoặc thay đổi read model nếu cần. |
| Bắt mọi exception rồi trả danh sách rỗng là xử lý đúng | Lỗi truy vấn bị biến thành kết quả nghiệp vụ sai | Phân biệt lỗi parse, evaluation và backend. |
| Nested query luôn hiệu quả | Adapter có thể duyệt nhiều entry và đánh giá property path | Đo hiệu năng và cân nhắc index/denormalization. |

## 11. Bài tập và checklist

**Bài 1 — Null:** tạo hai method `findByNicknameIsNull` và `findByNicknameIsNotNull`; lưu entity có nickname null, empty và có giá trị rồi so sánh kết quả.

**Bài 2 — Nested property:** khai báo `findByAddress_City` và truy vấn theo city. Thử với `address` null và `address.city` null.

**Bài 3 — Property path nhập nhằng:** thêm property `addressCity` vào Person đồng thời giữ `address.city`. So sánh `findByAddressCity` với `findByAddress_City` và giải thích ranh giới property được parser chọn.

**Bài 4 — Điều kiện không hỗ trợ:** thử một loại điều kiện phức tạp hoặc native-specific mà adapter hiện tại không hỗ trợ. Ghi nhận lỗi xảy ra khi khởi động hay lúc gọi query và đề xuất cách thay thế.

**Bài 5 — Tối ưu mô hình:** với truy vấn thường xuyên theo `address.city`, đề xuất read model hoặc thuộc tính dẫn xuất giúp giảm traversal sâu; xác định cách giữ dữ liệu dẫn xuất nhất quán khi địa chỉ thay đổi.

- [ ] Tôi dùng được `IsNull` và `IsNotNull` để biểu đạt điều kiện rõ ràng.
- [ ] Tôi phân biệt null, chuỗi rỗng và field không tồn tại.
- [ ] Tôi tạo được property path lồng nhau bằng camel case hoặc `_`.
- [ ] Tôi kiểm thử trường hợp object trung gian null.
- [ ] Tôi biết query creator và adapter có thể không hỗ trợ mọi keyword.
- [ ] Tôi phân biệt lỗi parser, query evaluation và backend.
- [ ] Tôi biết khi nào cần native query hoặc thay đổi read model.
- [ ] Tôi không che giấu lỗi truy vấn bằng cách trả danh sách rỗng.

Khi thiết kế repository query, hãy biểu đạt null một cách tường minh, dùng property path có ranh giới rõ và kiểm thử object trung gian null. Đồng thời, coi khả năng hỗ trợ điều kiện là đặc tính của query creator và adapter đang dùng, không phải điều được bảo đảm chỉ bởi tên method. Cách tiếp cận này giúp truy vấn dễ hiểu, phát hiện sớm giới hạn backend và tránh biến lỗi kỹ thuật thành kết quả nghiệp vụ sai.
