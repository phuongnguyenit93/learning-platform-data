# Truy cập thuộc tính lồng nhau và xử lý đường dẫn không hợp lệ

Khi truy vấn bằng `KeyValueTemplate`, biểu thức có thể đọc thuộc tính của entity và đi sâu vào các object lồng nhau. Với Map adapter sử dụng `SpelQueryEngine` mặc định, Spring Expression Language (SpEL) cho phép viết đường dẫn theo cú pháp dấu chấm, chẳng hạn `address.city`. Đường dẫn chỉ hoạt động khi từng thuộc tính tồn tại trên kiểu object tương ứng và có thể được SpEL truy cập theo quy tắc accessor của JavaBean.

Một đường dẫn sai tên, đi qua một kiểu không có thuộc tính tiếp theo hoặc truy cập vào object trung gian đang `null` có thể làm quá trình đánh giá biểu thức thất bại. Cần phân biệt lỗi cú pháp biểu thức, lỗi phân giải thuộc tính và trường hợp dữ liệu hợp lệ nhưng có giá trị `null`; mỗi trường hợp cần cách xử lý khác nhau.

## 1. Thuộc tính lồng nhau trong mô hình miền

Giả sử ứng dụng quản lý người dùng. Mỗi `Person` có một `Address`, và `Address` chứa thành phố cùng mã quốc gia. Mô hình có thể biểu diễn như sau:

```text
Person
├── id
├── firstname
└── address: Address
    ├── city
    └── countryCode
```

Tạo lớp `Address`:

```java
package com.example.keyvalue.person;

public class Address {

    private String city;
    private String countryCode;

    public Address() {
    }

    public Address(String city, String countryCode) {
        this.city = city;
        this.countryCode = countryCode;
    }

    public String getCity() {
        return city;
    }

    public void setCity(String city) {
        this.city = city;
    }

    public String getCountryCode() {
        return countryCode;
    }

    public void setCountryCode(String countryCode) {
        this.countryCode = countryCode;
    }
}
```

Tạo lớp `Person`:

```java
package com.example.keyvalue.person;

import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("persons")
public class Person {

    @Id
    private String id;

    private String firstname;
    private Address address;

    protected Person() {
    }

    public Person(String id, String firstname, Address address) {
        this.id = id;
        this.firstname = firstname;
        this.address = address;
    }

    public String getId() {
        return id;
    }

    public void setId(String id) {
        this.id = id;
    }

    public String getFirstname() {
        return firstname;
    }

    public void setFirstname(String firstname) {
        this.firstname = firstname;
    }

    public Address getAddress() {
        return address;
    }

    public void setAddress(Address address) {
        this.address = address;
    }
}
```

`Person.address` là object trung gian. `Address.city` là thuộc tính cần truy cập ở cấp tiếp theo. Đường dẫn đầy đủ từ root object `Person` tới thành phố là `address.city`.

Khi dùng SpEL trong truy vấn và sắp xếp của Spring Data KeyValue, cần có getter và setter phù hợp cho các thuộc tính được truy cập. Vì vậy, cả `Person` lẫn `Address` đều cung cấp các accessor JavaBean cho những field liên quan.

## 2. Dùng KeyValueQuery để truy vấn thuộc tính lồng nhau

`KeyValueTemplate` cung cấp các phương thức `find`, `count` và `exists` nhận `KeyValueQuery`. Với SpEL query engine, chuỗi truy vấn được đánh giá trên từng đối tượng trong keyspace của kiểu miền.

Ví dụ tìm người có địa chỉ ở Hà Nội:

```java
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.data.keyvalue.core.query.KeyValueQuery;

public class PersonLookup {

    private final KeyValueOperations template;

    public PersonLookup(KeyValueOperations template) {
        this.template = template;
    }

    public Iterable<Person> findPeopleInHanoi() {
        KeyValueQuery<String> query =
                new KeyValueQuery<>("address.city == 'Ha Noi'");

        return template.find(query, Person.class);
    }
}
```

Trong biểu thức `address.city == 'Ha Noi'`:

- `address` là thuộc tính của root object `Person`.
- `city` là thuộc tính của object `Address` được lấy từ `Person.address`.
- Dấu chấm thể hiện thao tác đi từ object cha tới thuộc tính con.
- Chuỗi `'Ha Noi'` là literal của SpEL và được đặt trong dấu nháy đơn.

Có thể kết hợp nhiều thuộc tính lồng nhau:

```java
KeyValueQuery<String> query = new KeyValueQuery<>(
        "address.city == 'Ha Noi' and address.countryCode == 'VN'");

Iterable<Person> people = template.find(query, Person.class);
```

Biểu thức trên yêu cầu cả hai điều kiện đều đúng. Đường dẫn `address.countryCode` bắt đầu từ cùng object trung gian `address` rồi đọc field `countryCode`.

Ngoài `find`, cùng một query có thể dùng để đếm hoặc kiểm tra có kết quả hay không:

```java
long total = template.count(query, Person.class);
boolean hasPeople = template.exists(query, Person.class);
```

`find` trả về các đối tượng phù hợp; `count` đếm số đối tượng; `exists` trả về `true` nếu có ít nhất một kết quả. Cả ba thao tác đều dùng keyspace tương ứng với kiểu `Person`.

## 3. Đường dẫn lồng nhau khi sắp xếp

Đường dẫn thuộc tính dạng dấu chấm cũng có thể được dùng trong `Sort`. Với SpEL sorting mặc định, Spring Data KeyValue sử dụng comparator đọc giá trị theo property path.

Ví dụ sắp xếp người ở Việt Nam theo tên thành phố:

```java
import org.springframework.data.domain.Sort;
import org.springframework.data.keyvalue.core.query.KeyValueQuery;

KeyValueQuery<String> query = new KeyValueQuery<>(
        "address.countryCode == 'VN'");

query.setSort(Sort.by(Sort.Direction.ASC, "address.city"));

Iterable<Person> people = template.find(query, Person.class);
```

`address.city` được dùng làm đường dẫn sort. Điều kiện lọc và đường dẫn sắp xếp là hai phần khác nhau: điều kiện nằm trong biểu thức `KeyValueQuery`, còn thứ tự được đặt qua `setSort`.

Đường dẫn sort cũng phải hợp lệ. Nếu `address` không tồn tại trên `Person`, hoặc `Address` không có `city`, comparator không thể lấy giá trị để so sánh. Hãy kiểm thử cả query path lẫn sort path với dữ liệu đại diện, đặc biệt khi có thuộc tính lồng nhau có thể `null`.

## 4. Phân biệt đường dẫn hợp lệ, đường dẫn sai và giá trị null

Ba tình huống dưới đây thường bị nhầm lẫn:

| Tình huống | Ví dụ | Ý nghĩa |
|---|---|---|
| Đường dẫn hợp lệ, giá trị có dữ liệu | `address.city` trả về `Ha Noi` | Có thể so sánh hoặc lọc theo giá trị |
| Đường dẫn hợp lệ, giá trị null | `address.city` tồn tại nhưng bằng `null` | Mô hình hợp lệ; cần định nghĩa cách xử lý null |
| Đường dẫn không hợp lệ | `address.town` nhưng `Address` không có `town` | SpEL không thể phân giải thuộc tính |

Giá trị `null` không có nghĩa đường dẫn bị sai. Nếu `Address.city` là field hợp lệ nhưng chưa có giá trị, biểu thức đang truy cập một thuộc tính có thật với giá trị rỗng. Ngược lại, nếu lớp `Address` không có thuộc tính `town`, đường dẫn `address.town` sai về cấu trúc bất kể dữ liệu hiện tại có giá trị hay không.

Tương tự, nếu `Person.address` bằng `null`, đường dẫn `address.city` có một thuộc tính đầu tiên hợp lệ nhưng object trung gian không có instance để tiếp tục đọc `city`. Đây là vấn đề dữ liệu null ở giữa đường dẫn, không phải lỗi chính tả tên thuộc tính.

## 5. Xử lý object trung gian null

Nếu `address` có thể không tồn tại, cần quyết định rõ truy vấn muốn làm gì với người chưa có địa chỉ.

### Lọc riêng các đối tượng không có địa chỉ

Có thể kiểm tra trực tiếp thuộc tính trung gian:

```java
KeyValueQuery<String> query = new KeyValueQuery<>("address == null");

Iterable<Person> peopleWithoutAddress =
        template.find(query, Person.class);
```

Đây là cách rõ ràng khi nghiệp vụ cần tìm người chưa khai báo địa chỉ.

### Dùng safe navigation khi đọc thuộc tính con

SpEL hỗ trợ toán tử safe navigation `?.`. Toán tử này tránh việc tiếp tục truy cập khi object ở bên trái đang `null`:

```java
KeyValueQuery<String> query = new KeyValueQuery<>(
        "address?.city == 'Ha Noi'");

Iterable<Person> people = template.find(query, Person.class);
```

Nếu `address` là `null`, biểu thức `address?.city` trả về `null`; phép so sánh với chuỗi `'Ha Noi'` không khớp. Safe navigation hữu ích khi dữ liệu có thể thiếu object trung gian nhưng truy vấn vẫn cần chạy trên toàn bộ tập dữ liệu.

Safe navigation chỉ xử lý trường hợp object trung gian có giá trị `null`. Nó không sửa được tên thuộc tính sai. Nếu `Address` không có `city`, `address?.city` vẫn là một đường dẫn không hợp lệ khi `address` có object thực tế.

### Không biến mọi lỗi thành kết quả rỗng

Không nên bắt mọi ngoại lệ khi truy vấn rồi trả về danh sách rỗng. Cách đó làm lỗi chính tả, lỗi mapping hoặc lỗi cấu hình trông giống như “không có bản ghi phù hợp”. Hãy xử lý null theo biểu thức và để lỗi đường dẫn sai được phát hiện trong quá trình phát triển, kiểm thử hoặc vận hành.

## 6. Các dạng đường dẫn không hợp lệ thường gặp

### Sai tên thuộc tính ở root object

```java
new KeyValueQuery<String>("firstName == 'An'");
```

Nếu entity chỉ khai báo `firstname`, biểu thức `firstName` không khớp với tên property. Tên thuộc tính SpEL cần phù hợp với JavaBean property mà lớp thực sự cung cấp.

### Sai tên thuộc tính ở cấp lồng nhau

```java
new KeyValueQuery<String>("address.town == 'Ha Noi'");
```

Nếu `Address` chỉ có `city`, đường dẫn `address.town` không hợp lệ. Sửa tên thành `address.city` hoặc bổ sung property `town` vào mô hình nếu đó thực sự là dữ liệu nghiệp vụ.

### Đi sâu qua một kiểu không có thuộc tính tiếp theo

Giả sử `Person.address` là `Address`, còn `Address.city` là `String`. Đường dẫn `address.city.name` không hợp lệ vì `String` không có property nghiệp vụ `name` theo ý định của truy vấn. Khi thiết kế path, cần kiểm tra kiểu của từng mắt xích, không chỉ kiểm tra đoạn cuối.

### Thiếu getter hoặc setter cần thiết

Nếu field tồn tại nhưng lớp không cung cấp accessor mà SpEL cần, truy vấn hoặc sắp xếp có thể không đọc được property. Kiểm tra getter và setter ở cả root object lẫn từng object lồng nhau. Tránh chỉ kiểm tra lớp ngoài vì `address.city` cần truy cập được `Person.address` và `Address.city`.

### Dùng tên field thay cho tên JavaBean property

SpEL truy cập property theo cơ chế property accessor. Nếu field là `countryCode`, tên đường dẫn nên là `address.countryCode`; không tự đổi thành tên cột database, tên JSON hoặc tên hiển thị trên giao diện trừ khi mô hình thực sự khai báo property tương ứng.

### Viết sai cú pháp biểu thức

```java
new KeyValueQuery<String>("address.city = 'Ha Noi'");
```

Trong SpEL, toán tử so sánh bằng là `==`. Dấu `=` được dùng cho phép gán trong ngữ cảnh SpEL và không thể thay thế tùy tiện cho phép so sánh. Ngoài ra, cần đóng đủ dấu nháy, ngoặc và viết đúng toán tử logic.

## 7. Nhận diện lỗi cú pháp và lỗi đánh giá

SpEL xử lý biểu thức qua hai giai đoạn có thể tạo ra hai nhóm lỗi:

| Nhóm lỗi | Ví dụ | Cách hiểu |
|---|---|---|
| Lỗi phân tích cú pháp | Thiếu dấu nháy hoặc viết biểu thức sai cấu trúc | SpEL không thể phân tích chuỗi thành expression |
| Lỗi đánh giá | `address.town` khi `Address` không có `town` | Expression hợp cú pháp nhưng không đọc được property trên object thực tế |
| Lỗi truy cập qua null | `address.city` khi `address == null` | Object trung gian không tồn tại tại thời điểm đánh giá |

Lỗi cú pháp thường liên quan tới `SpelParseException`; lỗi khi đọc property thường liên quan tới `SpelEvaluationException`. Tùy adapter và exception translator, lỗi có thể được truyền ra hoặc được bọc trong một ngoại lệ persistence khác. Khi chẩn đoán, hãy xem cả exception gốc (`cause`) thay vì chỉ dựa vào lớp ngoại lệ ngoài cùng.

Với query engine đánh giá biểu thức trên các đối tượng trong keyspace, lỗi property có thể chỉ xuất hiện khi một object thực tế được đưa vào đánh giá. Do đó, kiểm thử đường dẫn với dữ liệu có đủ object lồng nhau và dữ liệu null sẽ hữu ích hơn việc chỉ tạo một `KeyValueQuery` rồi kiểm tra đối tượng query đã khởi tạo.

## 8. Quy trình kiểm tra một property path

Khi truy vấn báo lỗi hoặc trả về kết quả không như mong đợi, hãy kiểm tra theo thứ tự:

1. **Xác định root type:** query đang chạy với kiểu miền nào, ví dụ `Person.class`?
2. **Tách từng đoạn path:** với `address.city`, đoạn đầu là `address`, đoạn sau là `city`.
3. **Kiểm tra kiểu trung gian:** `Person.address` có kiểu `Address` như dự kiến không?
4. **Kiểm tra accessor:** `Person` có `getAddress()`/`setAddress()` và `Address` có `getCity()`/`setCity()` không?
5. **Kiểm tra null:** có bản ghi nào có `address == null` không?
6. **Kiểm tra biểu thức:** dấu nháy, toán tử so sánh và toán tử logic có đúng cú pháp SpEL không?
7. **Kiểm tra sort riêng:** nếu query lọc đúng nhưng sắp xếp lỗi, xác minh từng path trong `Sort`.
8. **Đọc exception gốc:** phân biệt lỗi phân tích cú pháp với lỗi đánh giá property hoặc lỗi do adapter.

Với đường dẫn dài, hãy thử từ ngắn tới dài. Ví dụ kiểm tra `address` trước, sau đó `address.city`, cuối cùng mới thêm điều kiện kết hợp. Cách này giúp xác định chính xác đoạn path gây lỗi.

## 9. Kiểm thử truy vấn thuộc tính lồng nhau

Nên có kiểm thử tích hợp với ít nhất một entity có địa chỉ và một entity không có địa chỉ. Ví dụ:

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.data.keyvalue.core.query.KeyValueQuery;

@SpringBootTest
class PersonNestedQueryTest {

    @Autowired
    private KeyValueOperations template;

    @BeforeEach
    void setUp() {
        template.delete(Person.class);
        template.insert("U-1", new Person(
                "U-1", "An", new Address("Ha Noi", "VN")));
        template.insert("U-2", new Person(
                "U-2", "Binh", new Address("Da Nang", "VN")));
        template.insert("U-3", new Person(
                "U-3", "Chi", null));
    }

    @Test
    void findsPersonByNestedCity() {
        KeyValueQuery<String> query =
                new KeyValueQuery<>("address.city == 'Ha Noi'");

        Iterable<Person> result = template.find(query, Person.class);

        assertThat(result)
                .extracting(Person::getId)
                .containsExactly("U-1");
    }

    @Test
    void safeNavigationSkipsPeopleWithoutAddress() {
        KeyValueQuery<String> query =
                new KeyValueQuery<>("address?.city == 'Da Nang'");

        Iterable<Person> result = template.find(query, Person.class);

        assertThat(result)
                .extracting(Person::getId)
                .containsExactly("U-2");
    }
}
```

Đây là ví dụ kiểm thử tích hợp; `Person` và `Address` cần đúng các constructor, accessor và annotation đã trình bày. Test context phải cấu hình `KeyValueOperations` với adapter có query engine hỗ trợ SpEL. Nếu implementation trả về một `Iterable` không được AssertJ xử lý trực tiếp trong phiên bản đang dùng, chuyển kết quả sang `List` trước khi assertion.

Nên kiểm tra đường dẫn sai bằng một test riêng để lỗi không bị bỏ qua:

```java
KeyValueQuery<String> invalidQuery =
        new KeyValueQuery<>("address.town == 'Ha Noi'");

// Khi query được đánh giá trên Person có Address,
// đường dẫn town không tồn tại sẽ làm phát sinh lỗi SpEL.
template.find(invalidQuery, Person.class);
```

Trong test thực tế, có thể dùng `assertThatThrownBy` và kiểm tra exception gốc là lỗi đánh giá SpEL. Lớp exception ngoài cùng có thể phụ thuộc exception translator của adapter, vì vậy không nên giả định mọi cấu hình đều ném cùng một wrapper.

## 10. Tránh nhầm Template SpEL với derived query method

Spring Data KeyValue còn hỗ trợ query method được tạo từ tên phương thức repository. Cơ chế này phân tích tên method thành property path trước khi tạo query. Ví dụ:

```java
public interface PersonRepository
        extends KeyValueRepository<Person, String> {

    List<Person> findByAddressCity(String city);
}
```

`findByAddressCity` có thể được phân tích thành đường dẫn `address.city`. Nếu mô hình có property `addressCity` ở root và tên method trở nên mơ hồ, có thể dùng dấu gạch dưới để chỉ rõ ranh giới traversal:

```java
List<Person> findByAddress_City(String city);
```

Đây là quy tắc phân tích tên method của Spring Data repository. Nó khác với truy vấn template dùng biểu thức SpEL, nơi ta viết trực tiếp `address.city` trong `KeyValueQuery`. Không dùng dấu gạch dưới trong chuỗi SpEL để thay cho dấu chấm của property navigation.

## 11. Giới hạn khi truy cập collection lồng nhau

Một đường dẫn đơn như `address.city` phù hợp khi `address` là một object đơn. Nếu thuộc tính là collection, chẳng hạn `List<Address> addresses`, biểu thức `addresses.city` không có nghĩa là tự động lấy `city` của mọi phần tử.

Khi cần lọc theo phần tử trong collection, phải chọn cách biểu diễn truy vấn mà query engine hỗ trợ, hoặc duyệt/lọc ở tầng ứng dụng. SpEL có các toán tử selection và projection, nhưng khả năng dùng trong truy vấn cần được kiểm tra với phiên bản Spring Framework và `QueryEngine` cụ thể. Đừng giả định mọi adapter KeyValue đều hỗ trợ cùng biểu thức hoặc có hiệu năng tương đương.

Nếu truy vấn collection là nghiệp vụ thường xuyên và dữ liệu lớn, cân nhắc thiết kế lại mô hình hoặc chọn adapter có khả năng truy vấn phù hợp. Map adapter và SpEL query engine mặc định hướng tới cấu trúc trong bộ nhớ, không tự cung cấp index cho mọi đường dẫn lồng nhau.

## 12. Hiệu năng và khả năng bảo trì

Với Map adapter, query engine mặc định sử dụng SpEL để đánh giá điều kiện trên các đối tượng trong keyspace. Truy cập nhiều cấp làm tăng số bước property access cho mỗi đối tượng được xét. Nếu keyspace có nhiều bản ghi, chi phí duyệt và đánh giá biểu thức có thể trở thành đáng kể.

Một số nguyên tắc:

- Giữ object graph có độ sâu hợp lý và tên property rõ ràng.
- Dùng getter/setter đơn giản, tránh gọi mạng hoặc truy vấn khác trong accessor.
- Tránh lặp lại những đường dẫn dài, dễ sai trong nhiều truy vấn.
- Viết kiểm thử cho các path quan trọng và các trường hợp null.
- Với query SpEL được dùng thường xuyên, cân nhắc bật chế độ biên dịch SpEL theo hướng dẫn của Spring Framework và đo hiệu năng trước/sau.
- Nếu cần truy vấn sâu, lọc collection hoặc sắp xếp trên tập dữ liệu lớn, đánh giá adapter/query engine khác thay vì mặc định Map là đủ.

Không nên tối ưu bằng cách tạo property giả chỉ để truy vấn dễ hơn nếu property đó không có ý nghĩa trong mô hình miền. Nếu một giá trị được truy vấn thường xuyên, có thể cân nhắc một thuộc tính dẫn xuất được cập nhật có kiểm soát, nhưng phải bảo đảm giá trị dẫn xuất không lệch khỏi dữ liệu gốc.

## 13. Kiểm soát đường dẫn do người dùng cung cấp

Không nên nhận một chuỗi bất kỳ từ request rồi ghép trực tiếp vào biểu thức SpEL hoặc đường dẫn sort. Tên property hợp lệ nên được chọn từ danh sách cho phép trong ứng dụng.

Ví dụ, thay vì chuyển nguyên `sortField` từ HTTP request vào `Sort.by(sortField)`, hãy ánh xạ giá trị API sang các path đã định nghĩa:

```java
String propertyPath = switch (requestedSort) {
    case "city" -> "address.city";
    case "firstName" -> "firstname";
    default -> throw new IllegalArgumentException("Unsupported sort field");
};

Sort sort = Sort.by(Sort.Direction.ASC, propertyPath);
```

Danh sách cho phép giúp tránh lỗi path do người dùng nhập tùy ý và giới hạn bề mặt biểu thức mà ứng dụng đánh giá. Với giá trị lọc, hãy dùng cơ chế truyền giá trị an toàn phù hợp với API query đang dùng; tránh nối chuỗi input thô vào biểu thức SpEL.

## 14. Checklist trước khi dùng nested property path

- [ ] Root type của query đã được xác định đúng.
- [ ] Mỗi đoạn trong đường dẫn tồn tại trên kiểu của object trước đó.
- [ ] Tên path khớp với JavaBean property, không phải tên cột hoặc tên hiển thị.
- [ ] Getter/setter cần thiết có mặt ở root object và object lồng nhau.
- [ ] Đã xác định object trung gian có thể `null` hay không.
- [ ] Đã dùng safe navigation hoặc điều kiện null khi nghiệp vụ yêu cầu.
- [ ] Biểu thức SpEL có cú pháp đúng và dùng đúng toán tử.
- [ ] Đường dẫn sort được kiểm tra độc lập với điều kiện lọc.
- [ ] Kiểm thử có dữ liệu lồng nhau hợp lệ, dữ liệu null và path sai.
- [ ] Không nối trực tiếp property path hoặc biểu thức từ input không tin cậy.
- [ ] Đã đánh giá chi phí query trên kích thước keyspace thực tế.

## 15. Bài tập tự kiểm tra

1. Với `Person.address.city`, root object là kiểu nào và object trung gian là kiểu nào?
2. Vì sao `address.city` có thể hợp lệ khi `city == null`, nhưng `address.town` lại là path sai nếu `Address` không khai báo `town`?
3. Safe navigation `address?.city` xử lý trường hợp nào? Nó có sửa được lỗi chính tả property không?
4. Vì sao SpEL query và derived query method dùng hai cách viết property path khác nhau?
5. Nếu query lọc đúng nhưng `Sort.by("address.city")` lỗi, cần kiểm tra những gì?
6. Vì sao không nên nhận trực tiếp sort path từ request rồi đưa vào SpEL comparator?
7. Khi nào nên chuyển truy vấn collection lồng nhau sang adapter/query engine khác?

**Gợi ý:** Với mỗi path, hãy vẽ chuỗi kiểu từ root tới property cuối, rồi đánh dấu nơi có thể `null`. Cách này giúp phân biệt lỗi cấu trúc của đường dẫn với dữ liệu thiếu giá trị.

## Tài liệu tham khảo

- [Spring Data KeyValue – Template API](https://docs.spring.io/spring-data/keyvalue/reference/keyvalue/template.html)
- [Spring Data KeyValue – KeyValueTemplate API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/KeyValueTemplate.html)
- [Spring Data Commons – Defining Query Methods / Property Expressions](https://docs.spring.io/spring-data/keyvalue/reference/data-commons/repositories/query-methods-details.html)
- [Spring Framework – Spring Expression Language](https://docs.spring.io/spring-framework/reference/core/expressions.html)
