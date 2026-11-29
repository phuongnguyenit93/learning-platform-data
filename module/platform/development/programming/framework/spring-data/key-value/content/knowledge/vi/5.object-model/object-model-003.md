# Vai trò của kiểu thuộc tính, getter và setter khi truy vấn

## Bối cảnh

Trong Spring Data KeyValue, entity là mô hình đối tượng được ánh xạ vào các value nằm trong keyspace. Khi ứng dụng tìm kiếm theo thuộc tính, điều kiện truy vấn phải khớp với tên property và giá trị thực tế của đối tượng. Vì vậy, kiểu dữ liệu, cách đặt tên thuộc tính, getter và setter đều ảnh hưởng tới khả năng đọc, ghi và truy vấn dữ liệu.

Module `SPRING_DATA_KEY_VALUE` thực hành với entity, keyspace, `KeyValueTemplate` và repository cho dữ liệu dạng khóa–giá trị. Bài này tập trung vào một phần dễ gây lỗi khi xây dựng mô hình: Spring Data nhận diện property như thế nào, query engine đọc giá trị ra sao và vì sao một getter hoặc kiểu thuộc tính không phù hợp có thể làm truy vấn trả về kết quả sai hoặc không tìm thấy dữ liệu.

Ta sẽ dùng entity `Customer` có các thuộc tính `email`, `age`, `active` và `address`. Những ví dụ repository dùng Map repositories; truy vấn trực tiếp dùng API KeyValue để minh họa biểu thức trên property. Chi tiết hỗ trợ của query method và biểu thức có thể phụ thuộc phiên bản Spring Data cùng adapter, vì vậy cần xác minh trên adapter thực tế của ứng dụng.

## 1. Property trong mô hình entity

Một property là thuộc tính có tên và giá trị trong mô hình đối tượng. Với JavaBean, property thường được thể hiện qua một getter và có thể có setter:

| Property | Getter | Setter | Kiểu dữ liệu ví dụ |
| --- | --- | --- | --- |
| `email` | `getEmail()` | `setEmail(String)` | `String` |
| `age` | `getAge()` | `setAge(Integer)` | `Integer` |
| `active` | `isActive()` | `setActive(boolean)` | `boolean` |
| `address` | `getAddress()` | `setAddress(Address)` | `Address` |

Tên property là `email`, không phải `getEmail`. Trong query method, tên thuộc tính được dùng để tạo truy vấn cũng là tên property, ví dụ `findByEmail`, chứ không phải `findByGetEmail`.

Property cần có kiểu dữ liệu phù hợp với ý nghĩa nghiệp vụ. Tuổi nên là kiểu số, trạng thái bật/tắt nên là boolean, thời điểm nên dùng kiểu ngày giờ và mã định danh nên có kiểu ổn định. Lưu một giá trị số dưới dạng chuỗi có thể làm cho so sánh hoặc sắp xếp không còn mang ý nghĩa số học.

## 2. Entity mẫu

Ví dụ dưới đây khai báo entity khách hàng với keyspace tường minh:

```java
package com.example.keyvaluestore.model;

import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("customers")
public class Customer {

    @Id
    private String id;

    private String email;
    private Integer age;
    private boolean active;
    private Address address;

    protected Customer() {
    }

    public Customer(String id, String email, Integer age,
                    boolean active, Address address) {
        this.id = id;
        this.email = email;
        this.age = age;
        this.active = active;
        this.address = address;
    }

    public String getId() {
        return id;
    }

    public String getEmail() {
        return email;
    }

    public Integer getAge() {
        return age;
    }

    public boolean isActive() {
        return active;
    }

    public Address getAddress() {
        return address;
    }

    public void setEmail(String email) {
        this.email = email;
    }

    public void setAge(Integer age) {
        this.age = age;
    }

    public void setActive(boolean active) {
        this.active = active;
    }

    public void setAddress(Address address) {
        this.address = address;
    }
}
```

```java
package com.example.keyvaluestore.model;

public class Address {

    private String city;
    private String postalCode;

    protected Address() {
    }

    public Address(String city, String postalCode) {
        this.city = city;
        this.postalCode = postalCode;
    }

    public String getCity() {
        return city;
    }

    public String getPostalCode() {
        return postalCode;
    }

    public void setCity(String city) {
        this.city = city;
    }

    public void setPostalCode(String postalCode) {
        this.postalCode = postalCode;
    }
}
```

Trong ví dụ, `Customer` là entity được lưu trong keyspace `customers`; `Address` là đối tượng lồng nhau. `@Id` xác định thuộc tính định danh. Các getter cung cấp cách đọc property theo quy ước JavaBean; setter cho phép cập nhật property khi cơ chế ánh xạ sử dụng property access.

## 3. Spring Data ánh xạ field và property như thế nào?

Spring Data xây dựng metadata cho entity để biết kiểu entity, ID và các property có thể được ánh xạ. Cần phân biệt hai khái niệm:

- **Mapping access** quyết định cách Spring Data đọc và ghi giá trị khi chuyển đổi giữa entity và cấu trúc lưu trữ.
- **Query property access** quyết định cách query engine lấy giá trị của property để đánh giá điều kiện truy vấn.

Theo mặc định, Spring Data thường sử dụng field access cho việc ánh xạ: framework có thể đọc hoặc ghi trực tiếp field mà không cần gọi setter. Có thể chọn property access bằng `@AccessType` nếu muốn việc ánh xạ đi qua getter/setter:

```java
import org.springframework.data.annotation.AccessType;

@AccessType(AccessType.Type.PROPERTY)
public class Customer {

    private String email;

    public String getEmail() {
        return email;
    }

    public void setEmail(String email) {
        this.email = email;
    }
}
```

Ví dụ rút gọn này minh họa lựa chọn property access. Khi dùng cách đó, setter cần có khả năng nhận giá trị mà mapping framework ghi vào; getter cần trả về giá trị mà framework cần đọc. Hãy kiểm tra package và API `@AccessType` tương ứng với phiên bản Spring Data mà project đang dùng.

Query engine của Map adapter có thể sử dụng cơ chế truy cập property của SpEL để đọc giá trị trên đối tượng. Với kiểu truy vấn này, getter JavaBean rõ ràng giúp biểu diễn property dễ hiểu và dễ kiểm chứng. Không nên suy ra rằng setter luôn bắt buộc để truy vấn đọc được property: setter chủ yếu liên quan tới khả năng ghi giá trị khi dùng property-based mapping hoặc khi ứng dụng cần cập nhật đối tượng.

Một entity chỉ có field và không có getter/setter vẫn có thể được ánh xạ bằng field access trong những trường hợp phù hợp. Tuy nhiên, nếu query expression cần đọc một property qua cơ chế property accessor mà không tìm thấy accessor tương ứng, truy vấn có thể không hoạt động như mong đợi. Nên thiết kế entity với accessor nhất quán, đặc biệt khi dùng query theo thuộc tính.

## 4. Getter ảnh hưởng tới việc đọc property

Getter là phương thức không tham số trả về giá trị của property. Các dạng phổ biến:

```java
public String getEmail() {
    return email;
}

public Integer getAge() {
    return age;
}

public boolean isActive() {
    return active;
}
```

Với JavaBean, `getEmail()` biểu diễn property `email`; `isActive()` thường biểu diễn property boolean `active`. Có thể dùng `getActive()` cho boolean trong một số mô hình, nhưng nên chọn một quy ước nhất quán và tránh khai báo nhiều getter cạnh tranh cho cùng property.

Getter nên trả về đúng giá trị của property, ổn định và không gây tác dụng phụ. Không nên viết getter truy vấn dịch vụ khác, thay đổi trạng thái entity hoặc trả về giá trị biến đổi theo thời gian. Nếu query engine gọi getter trong lúc lọc nhiều entity, getter có logic phụ có thể làm kết quả khó dự đoán và khiến truy vấn tốn kém.

Ví dụ không nên dùng:

```java
public String getEmail() {
    // Không nên truy cập mạng hoặc thay đổi dữ liệu tại đây.
    return emailService.loadCurrentEmail(id);
}
```

Getter phù hợp chỉ nên trả về trạng thái của đối tượng:

```java
public String getEmail() {
    return email;
}
```

### Quy tắc đặt tên

- Dùng `getXxx()` cho property thông thường.
- Dùng `isXxx()` cho property boolean theo JavaBean.
- Tên property bắt đầu bằng chữ thường theo quy ước, chẳng hạn `email`, `displayName`, `active`.
- Tránh getter có tham số hoặc nhiều getter cùng tên property nhưng trả về kiểu khác nhau.
- Với acronym như `URL` hoặc `ID`, cần chú ý quy tắc JavaBeans khi suy ra tên property; cách đơn giản là đặt tên field và accessor rõ ràng như `url`/`getUrl()` hoặc `id`/`getId()`.

Các thư viện sinh mã như Lombok có thể tạo getter/setter, nhưng cần kiểm tra tên phương thức sau khi biên dịch. Cấu hình fluent accessor như `email()` thay cho `getEmail()` không tuân theo JavaBean thông thường và có thể không được một số cơ chế introspection hoặc property accessor nhận diện như mong đợi.

## 5. Setter ảnh hưởng tới việc ghi và cập nhật property

Setter là phương thức nhận một giá trị và cập nhật property tương ứng:

```java
public void setEmail(String email) {
    this.email = email;
}

public void setAge(Integer age) {
    this.age = age;
}
```

Setter có vai trò rõ nhất khi mapping sử dụng property access, khi ứng dụng cần thay đổi entity sau khi tạo hoặc khi một framework cần gán giá trị qua JavaBean. Setter cần nhận kiểu dữ liệu phù hợp với property và cập nhật đúng field.

Một số nguyên tắc nên tuân thủ:

- Không hoán đổi field khi gán, ví dụ `this.email = age`.
- Không âm thầm bỏ qua giá trị hợp lệ mà mapping cần ghi.
- Nếu cần xác thực, hãy giữ quy tắc đơn giản và rõ ràng; cân nhắc đặt kiểm tra nghiệp vụ ở constructor hoặc service.
- Không trả về một kiểu khác hoặc thực hiện chuyển đổi ngầm không được mô tả.
- Với property bất biến, dùng constructor/factory phù hợp với mapping thay vì tạo setter giả chỉ để làm hài lòng framework.

Setter không phải điều kiện bắt buộc cho mọi entity. Với field access, Spring Data có thể ghi trực tiếp vào field. Với entity bất biến, Spring Data có thể dùng constructor hoặc cơ chế tạo đối tượng phù hợp nếu metadata và constructor binding được khai báo đúng. Quan trọng là cách tạo và ghi entity phải nhất quán với chiến lược mapping đang dùng.

## 6. Kiểu dữ liệu ảnh hưởng tới điều kiện truy vấn

Query engine đánh giá điều kiện dựa trên giá trị thực tế của property. Kiểu dữ liệu phải phù hợp với toán tử và literal trong biểu thức.

| Kiểu property | Ví dụ điều kiện | Lưu ý |
| --- | --- | --- |
| `String` | `email == 'an@example.com'` | Chuỗi đặt trong dấu nháy; phân biệt hoa/thường phụ thuộc toán tử và query engine. |
| `Integer` | `age >= 18` | Dùng literal số, không đặt trong dấu nháy nếu muốn so sánh số học. |
| `boolean` | `active == true` | Dùng literal boolean. |
| `BigDecimal` | `balance >= 100.00` | Giữ kiểu số thập phân nhất quán và kiểm tra cách so sánh của adapter. |
| `LocalDate` hoặc kiểu thời gian | Điều kiện theo ngày/giờ | Kiểm tra hỗ trợ chuyển đổi và cách biểu diễn literal của query engine. |
| Enum | So sánh trạng thái | Cần dùng cách biểu diễn enum được adapter và expression hỗ trợ; nên kiểm thử rõ ràng. |

Ví dụ, nếu `age` được khai báo là `Integer`, truy vấn `age >= 18` diễn đạt phép so sánh số. Nếu lưu `age` thành `String`, dữ liệu có thể được so sánh theo quy tắc chuỗi hoặc không được chuyển đổi như mong đợi. Với các kiểu phức tạp, không nên dựa vào chuyển đổi ngầm nếu chưa kiểm chứng.

Kiểu wrapper như `Integer`, `Long` hoặc `Boolean` có thể biểu diễn `null`; kiểu primitive như `int` và `boolean` luôn có giá trị mặc định. Chọn kiểu nào phụ thuộc việc miền nghiệp vụ có phân biệt “chưa có giá trị” với `0` hoặc `false` hay không.

## 7. Truy vấn bằng repository

Với Map repositories, có thể khai báo repository theo property:

```java
package com.example.keyvaluestore.repository;

import java.util.List;
import org.springframework.data.repository.CrudRepository;
import com.example.keyvaluestore.model.Customer;

public interface CustomerRepository
        extends CrudRepository<Customer, String> {

    List<Customer> findByEmail(String email);
}
```

`findByEmail` tham chiếu property có tên `email`. Spring Data phân tích tên phương thức để tạo truy vấn dựa trên metadata của entity. Kiểu tham số `String` cũng khớp với kiểu của property `email`.

Một service có thể gọi repository như sau:

```java
List<Customer> customers = customerRepository.findByEmail("an@example.com");
```

Nếu property đổi tên từ `email` thành `contactEmail`, cần cập nhật entity và các query method liên quan, chẳng hạn `findByContactEmail`. Việc đổi tên getter đơn thuần mà không hiểu property mapping có thể làm thay đổi cách framework nhận diện property, đặc biệt nếu entity dựa vào property access.

Query derivation có thể hỗ trợ nhiều toán tử và property path tùy query creator. Không nên giả định mọi keyword đều được mọi adapter hỗ trợ giống nhau. Khi sử dụng toán tử nâng cao, nested path hoặc sắp xếp, hãy kiểm tra tài liệu đúng phiên bản và viết kiểm thử xác nhận hành vi trên adapter đang dùng.

## 8. Truy vấn trực tiếp qua KeyValueTemplate

Khi cần biểu diễn điều kiện trực tiếp, ứng dụng có thể dùng `KeyValueOperations`/`KeyValueTemplate` cùng `KeyValueQuery`:

```java
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.data.keyvalue.core.query.KeyValueQuery;

public class CustomerSearch {

    private final KeyValueOperations operations;

    public CustomerSearch(KeyValueOperations operations) {
        this.operations = operations;
    }

    public Iterable<Customer> findAdults() {
        KeyValueQuery<String> query =
                new KeyValueQuery<>("age >= 18");

        return operations.find(query, Customer.class);
    }
}
```

Trong Map adapter, biểu thức truy vấn được đánh giá trên property của value. Ví dụ `age >= 18` yêu cầu property `age` có giá trị có thể so sánh theo toán tử lớn hơn hoặc bằng. Nếu property không tồn tại, getter không thể được phân giải hoặc kiểu dữ liệu không tương thích, truy vấn có thể phát sinh lỗi hoặc không cho kết quả mong đợi.

Ví dụ truy vấn chuỗi:

```java
KeyValueQuery<String> query =
        new KeyValueQuery<>("email == 'an@example.com'");

Iterable<Customer> customers = operations.find(query, Customer.class);
```

Biểu thức này sử dụng tên property `email`, không dùng tên field có tiền tố hay tên phương thức getter. Cú pháp và tập toán tử khả dụng cần được kiểm tra theo query engine của adapter.

Không nối trực tiếp dữ liệu người dùng chưa tin cậy vào chuỗi biểu thức SpEL. Việc ghép input tùy ý vào expression có thể làm thay đổi ý nghĩa biểu thức và tạo rủi ro thực thi biểu thức ngoài dự kiến. Với điều kiện lấy từ request, ưu tiên query method có tham số hoặc API truy vấn có cơ chế truyền giá trị an toàn được phiên bản đang dùng hỗ trợ; đồng thời xác thực và giới hạn input.

## 9. Property lồng nhau

Entity có thể chứa một đối tượng khác, ví dụ `Customer.address.city`. Nếu query engine và adapter hỗ trợ truy cập property lồng nhau, biểu thức có thể tham chiếu theo đường dẫn property:

```java
KeyValueQuery<String> query =
        new KeyValueQuery<>("address.city == 'Da Nang'");

Iterable<Customer> customers = operations.find(query, Customer.class);
```

Để đường dẫn này hoạt động, `Customer` phải cung cấp property `address`, còn `Address` phải cung cấp property `city` theo cách mà property accessor nhận diện được. Nếu `address` là `null`, việc đọc `address.city` có thể không đánh giá được như mong muốn; cần xác định cách xử lý giá trị thiếu và kiểm thử trường hợp này.

Truy vấn property lồng nhau không đồng nghĩa với join giữa hai entity độc lập. `address.city` là truy cập một đối tượng nằm trong value của `Customer`; còn `customerId` trỏ tới entity khác cần một thao tác đọc riêng do ứng dụng điều phối.

## 10. Sắp xếp cũng sử dụng tên property

Khi yêu cầu sắp xếp, tên thuộc tính được dùng để chỉ property cần so sánh. Ví dụ với API hỗ trợ `Sort`:

```java
import org.springframework.data.domain.Sort;

Iterable<Customer> customers =
        operations.findAll(Sort.by(Sort.Direction.ASC, "age"), Customer.class);
```

Property `age` phải có giá trị so sánh được. Nếu dữ liệu chứa cả `null`, nhiều kiểu không tương thích hoặc getter trả về giá trị biến đổi, kết quả sắp xếp có thể không đáp ứng kỳ vọng. Hãy giữ kiểu dữ liệu đồng nhất và kiểm thử các trường hợp biên.

Sắp xếp theo thuộc tính không tự tạo chỉ mục. Với Map adapter, việc lọc và sắp xếp có thể cần duyệt hoặc xử lý nhiều value trong bộ nhớ, nên chi phí tăng theo số lượng phần tử.

## 11. Các lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Query method không tìm thấy property | Sai tên property hoặc sai cách phân tách tên phương thức | Đối chiếu tên property trong entity và tên trong method. |
| Kết quả truy vấn luôn rỗng | Giá trị lưu khác kiểu, khác định dạng hoặc khác chữ hoa/thường | Đọc lại entity đã lưu; so sánh kiểu và giá trị thực tế. |
| Expression báo không đọc được property | Getter/property accessor không được nhận diện hoặc property path sai | Kiểm tra getter, tên property, quyền truy cập và biểu thức tối giản. |
| Giá trị sau khi đọc bị thiếu | Mapping access không khớp với constructor, field hoặc setter | Kiểm tra chiến lược field/property access và constructor binding. |
| Truy vấn số cho kết quả lạ | Số được lưu thành chuỗi hoặc có kiểu không đồng nhất | Kiểm tra khai báo kiểu và dữ liệu được ghi vào Map. |
| Property boolean không được nhận diện | Getter không theo quy ước hoặc có getter trùng lặp | Kiểm tra `isActive()`/`getActive()` và tên property. |
| Nested query lỗi với một số bản ghi | Đối tượng trung gian là `null` hoặc adapter không hỗ trợ đường dẫn đó | Kiểm tra dữ liệu thiếu và thử query trên một entity đầy đủ. |
| Sắp xếp không như mong muốn | Kiểu dữ liệu không đồng nhất, giá trị null hoặc getter biến đổi | Kiểm tra kiểu, giá trị và tính ổn định của getter. |

Một cách chẩn đoán hiệu quả là giảm truy vấn về một điều kiện đơn giản trên property `String`, sau đó thêm dần property số, boolean và nested property. Đồng thời đọc lại entity sau khi lưu để xác nhận dữ liệu thực tế giống với dữ liệu đầu vào. Cách này giúp phân biệt lỗi ánh xạ khi ghi với lỗi property access khi truy vấn.

## 12. Kiểm thử hành vi property

Kiểm thử nên xác nhận cả việc lưu/đọc entity và kết quả truy vấn. Ví dụ dưới đây minh họa một bài kiểm thử ở mức repository; cách tạo repository test context cụ thể tùy cấu hình ứng dụng:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.List;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class CustomerRepositoryTest {

    @Autowired
    private CustomerRepository customers;

    @Test
    void findsCustomerByEmailProperty() {
        Customer customer = new Customer(
                "customer-42",
                "an@example.com",
                25,
                true,
                new Address("Da Nang", "550000"));

        customers.save(customer);

        List<Customer> result = customers.findByEmail("an@example.com");

        assertThat(result).hasSize(1);
        assertThat(result.get(0).getAge()).isEqualTo(25);
        assertThat(result.get(0).isActive()).isTrue();
    }
}
```

Ví dụ giả định test nằm trong package được component scan và ứng dụng đã bật Map repositories. `@SpringBootTest` khởi tạo context thật để Spring cung cấp `CustomerRepository`; trong project lớn, có thể dùng test slice hoặc cấu hình context tối giản nếu hạ tầng cho phép. Nên dùng ID riêng cho từng test và dọn dữ liệu sau kiểm thử nếu Map store được chia sẻ giữa nhiều test.

Nên có thêm trường hợp kiểm thử cho:

- Property có giá trị `null` nếu miền nghiệp vụ cho phép.
- Kiểu số và boolean với các giá trị biên.
- Getter trả về đúng giá trị sau khi lưu và đọc lại.
- Setter cập nhật property khi mapping sử dụng property access.
- Nested property có đối tượng con đầy đủ và đối tượng con `null`.
- Query method với tên property sai phải được phát hiện khi khởi tạo repository hoặc khi chạy kiểm thử.

## Kết luận

Kiểu thuộc tính xác định ý nghĩa và cách so sánh dữ liệu; getter cung cấp đường đọc property theo quy ước JavaBean; setter hỗ trợ cập nhật khi ứng dụng hoặc chiến lược mapping cần ghi qua property. Spring Data có thể dùng field access mặc định, vì vậy không nên coi setter là điều kiện bắt buộc cho mọi entity. Tuy nhiên, property access và query engine cần metadata cùng accessor nhất quán để đọc đúng giá trị.

Khi viết query method hoặc biểu thức cho Spring Data KeyValue, hãy dùng tên property, chọn kiểu dữ liệu phù hợp, giữ getter ổn định và kiểm thử trên adapter thực tế. Với Map adapter, query theo thuộc tính thường phải xử lý các value trong bộ nhớ và không tự tạo chỉ mục. Một mô hình đối tượng rõ ràng giúp truy vấn dễ hiểu, giảm lỗi ánh xạ và giữ hành vi dữ liệu có thể dự đoán.
