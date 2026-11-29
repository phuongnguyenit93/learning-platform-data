# Cấu trúc KeyValueQuery và vai trò kiểu dữ liệu tiêu chí

Trong module **SPRING_DATA_KEY_VALUE**, `KeyValueTemplate` cung cấp API truy vấn trực tiếp trên kho key-value. Khi cần tìm entity theo thuộc tính, ứng dụng có thể mô tả điều kiện bằng `Criteria`, đóng gói điều kiện đó trong `KeyValueQuery` rồi truyền query cùng kiểu entity cho template.

Một query thường có ba thành phần cần phân biệt: **tiêu chí** mô tả điều kiện trên thuộc tính, **KeyValueQuery** giữ cấu trúc truy vấn, và **kiểu entity đích** cho biết kết quả cần ánh xạ thành loại đối tượng nào. Kiểu dữ liệu của giá trị tiêu chí cũng cần tương thích với kiểu thuộc tính được so sánh. Nếu nhầm lẫn các vai trò này, truy vấn có thể không khớp dữ liệu hoặc trả về kết quả ngoài dự kiến.

## 1. KeyValueQuery dùng để làm gì?

`KeyValueQuery` là đối tượng truy vấn của Spring Data KeyValue. Nó đóng gói một định nghĩa tiêu chí (`CriteriaDefinition`) để template hoặc lớp truy vấn có thể thực thi trên adapter đang cấu hình.

Có thể hình dung luồng truy vấn như sau:

```mermaid
flowchart LR
    A[Criteria: field + operator + value] --> B[KeyValueQuery]
    B --> C[KeyValueTemplate.find]
    D[Entity class] --> C
    C --> E[KeyValueAdapter]
    E --> F[Iterable of entity]
```

Ví dụ, cần tìm khách hàng có trạng thái `ACTIVE`:

```java
Criteria criteria = Criteria.where("status").is("ACTIVE");
KeyValueQuery<Criteria> query = new KeyValueQuery<>(criteria);

Iterable<Customer> customers =
        keyValueTemplate.find(query, Customer.class);
```

`Criteria` mô tả điều kiện `status = "ACTIVE"`. `KeyValueQuery` đóng gói tiêu chí. `Customer.class` xác định kiểu entity mà template cần đọc và ánh xạ. Template chuyển query đến adapter/query engine tương ứng.

## 2. Cấu trúc của một tiêu chí

Một tiêu chí thường mô tả ba phần:

| Thành phần | Ý nghĩa | Ví dụ |
|---|---|---|
| Tên thuộc tính | Field của entity cần kiểm tra | `status` |
| Toán tử | Cách so sánh giá trị | `is` |
| Giá trị so sánh | Giá trị dùng trong điều kiện | `"ACTIVE"` |

Với API `Criteria`, có thể tạo tiêu chí bằng phương thức `where` và nối toán tử so sánh:

```java
Criteria statusCriteria = Criteria.where("status").is("ACTIVE");
```

Tên thuộc tính trong tiêu chí phải tương ứng với thuộc tính mà mapping context nhận diện trên entity. Hãy kiểm tra chính xác tên field/property, bao gồm chữ hoa và chữ thường theo quy tắc mapping. Không dùng tên cột SQL hoặc tên khóa vật lý của backend trừ khi đó cũng là tên thuộc tính được mapping.

Ví dụ entity:

```java
@KeySpace("customers")
public class Customer {

    @Id
    private String id;

    private String name;
    private String status;
    private Integer age;

    // Constructor, getter và setter
}
```

Với entity này, `status`, `name` và `age` là các thuộc tính có thể được dùng để mô tả điều kiện, nếu adapter/query engine hỗ trợ cách so sánh tương ứng.

## 3. Vai trò của kiểu generic trong KeyValueQuery

`KeyValueQuery` có tham số kiểu đại diện cho loại định nghĩa tiêu chí mà query giữ. Với tiêu chí chuẩn của Spring Data KeyValue, tham số này thường là `Criteria` hoặc có thể được khai báo tổng quát hơn thông qua `CriteriaDefinition`.

```java
Criteria criteria = Criteria.where("status").is("ACTIVE");

KeyValueQuery<Criteria> typedQuery =
        new KeyValueQuery<>(criteria);

KeyValueQuery<?> flexibleQuery =
        new KeyValueQuery<>(criteria);
```

Tham số generic này **không phải** kiểu entity trả về và cũng **không phải** kiểu ID. Ba kiểu có vai trò riêng:

| Vị trí | Đại diện cho | Ví dụ |
|---|---|---|
| `KeyValueQuery<Criteria>` | Kiểu đối tượng tiêu chí được đóng gói | `Criteria` |
| `find(query, Customer.class)` | Kiểu entity kết quả | `Customer` |
| `KeyValueRepository<Customer, String>` | Kiểu ID của repository | `String` |

Việc khai báo `KeyValueQuery<Criteria>` giúp compiler kiểm tra kiểu tiêu chí được truyền vào query. Dùng `KeyValueQuery<?>` hữu ích khi một biến hoặc phương thức nhận nhiều loại `CriteriaDefinition` mà không cần biết kiểu cụ thể.

## 4. Vai trò kiểu dữ liệu của giá trị tiêu chí

Ngoài kiểu generic của `KeyValueQuery`, bản thân giá trị được truyền vào tiêu chí cũng có kiểu Java. Kiểu này cần phù hợp với thuộc tính của entity và phép so sánh mong muốn.

Ví dụ, nếu `age` được khai báo là `Integer`, giá trị so sánh nên là số nguyên:

```java
Criteria ageCriteria = Criteria.where("age").is(18);
```

Nếu `status` là `String`, dùng chuỗi:

```java
Criteria statusCriteria = Criteria.where("status").is("ACTIVE");
```

Tránh so sánh `Integer age` với chuỗi `"18"` chỉ vì dữ liệu đầu vào đến từ HTTP dưới dạng text. Hãy chuyển đổi và xác thực ở biên ứng dụng trước khi xây dựng tiêu chí:

```java
Integer age = Integer.valueOf(requestAge);
Criteria criteria = Criteria.where("age").is(age);
```

Đối với kiểu ngày giờ, UUID, enum hoặc kiểu miền nghiệp vụ, hãy dùng kiểu Java thống nhất với entity hoặc converter mà mapping/backend hỗ trợ. Việc một adapter có thể chuyển đổi một số kiểu không có nghĩa mọi adapter đều có cùng quy tắc chuyển đổi.

## 5. Tạo KeyValueQuery và thực thi qua Template

Ví dụ hoàn chỉnh với `KeyValueTemplate`:

```java
import org.springframework.data.keyvalue.core.KeyValueTemplate;
import org.springframework.data.keyvalue.core.query.Criteria;
import org.springframework.data.keyvalue.core.query.KeyValueQuery;
import org.springframework.stereotype.Service;

@Service
public class CustomerSearchService {

    private final KeyValueTemplate keyValueTemplate;

    public CustomerSearchService(KeyValueTemplate keyValueTemplate) {
        this.keyValueTemplate = keyValueTemplate;
    }

    public Iterable<Customer> findActiveCustomers() {
        Criteria criteria = Criteria.where("status").is("ACTIVE");
        KeyValueQuery<Criteria> query = new KeyValueQuery<>(criteria);

        return keyValueTemplate.find(query, Customer.class);
    }
}
```

Template nhận cả query và entity class. Entity class cần thiết vì query chỉ mô tả điều kiện; nó không tự cho biết kiểu đối tượng cần dựng từ dữ liệu mà adapter trả về.

Nếu service chỉ cần kết quả để duyệt, giữ kiểu trả về `Iterable<Customer>`. Nếu cần sắp xếp hoặc dùng lại nhiều lần trong một xử lý nhỏ, có thể sao chép sang collection sau khi đã cân nhắc chi phí bộ nhớ.

## 6. Kết hợp nhiều điều kiện

Một truy vấn nghiệp vụ thường cần nhiều điều kiện, chẳng hạn trạng thái và khu vực. API `Criteria` cung cấp cách xây dựng tiêu chí kết hợp; cú pháp toán tử cụ thể cần khớp phiên bản Spring Data KeyValue đang sử dụng.

Ví dụ minh họa điều kiện kết hợp:

```java
Criteria criteria = Criteria.where("status").is("ACTIVE")
        .and("region").is("north");

KeyValueQuery<Criteria> query = new KeyValueQuery<>(criteria);
Iterable<Customer> customers =
        keyValueTemplate.find(query, Customer.class);
```

Về mặt nghiệp vụ, điều kiện này yêu cầu cả `status` và `region` cùng khớp. Khi cần biểu diễn điều kiện OR, phủ định hoặc nhóm biểu thức lồng nhau, hãy kiểm tra các phép kết hợp mà `Criteria` và query engine của adapter hỗ trợ. Không nên giả định mọi backend đều thực thi toàn bộ biểu thức phức tạp giống nhau.

## 7. Chọn toán tử phù hợp với kiểu dữ liệu

Toán tử phải phù hợp với ý nghĩa của field và kiểu dữ liệu được lưu:

| Kiểu thuộc tính | Ví dụ điều kiện | Lưu ý |
|---|---|---|
| `String` | `status` bằng `"ACTIVE"` | Chú ý chuẩn hóa chữ hoa/thường và khoảng trắng |
| `Integer` / `Long` | `age` hoặc `quantity` bằng một số | Không truyền số dưới dạng chuỗi nếu field là số |
| `Boolean` | `enabled` bằng `true` hoặc `false` | Phân biệt false với giá trị không tồn tại |
| Ngày giờ | `createdAt` so với một giá trị thời gian | Thống nhất timezone và kiểu Java |
| Enum | `state` bằng một hằng enum | Kiểm tra cách adapter lưu và so sánh enum |

Ví dụ dùng enum:

```java
public enum CustomerStatus {
    ACTIVE,
    SUSPENDED
}

Criteria criteria = Criteria.where("status")
        .is(CustomerStatus.ACTIVE);
```

Ví dụ trên giả định entity cũng lưu thuộc tính `status` với kiểu `CustomerStatus`. Nếu entity lưu enum dưới dạng chuỗi, hãy truyền giá trị đã chuyển đổi tương ứng hoặc cấu hình converter nhất quán.

Không chọn toán tử chỉ dựa trên kiểu Java. Ví dụ, so sánh lớn hơn có ý nghĩa với số hoặc thời gian, nhưng không phải lúc nào cũng có ý nghĩa nghiệp vụ với mã định danh. Hãy xác nhận toán tử được hỗ trợ bởi `Criteria` và adapter, đồng thời kiểm tra hành vi thực tế bằng test.

## 8. Tên thuộc tính và đường dẫn thuộc tính

Tiêu chí thường tham chiếu thuộc tính của entity thông qua tên field/property. Nếu entity có thuộc tính lồng nhau, chẳng hạn `address.city`, khả năng truy vấn theo đường dẫn phụ thuộc query engine và adapter. Không nên tự giả định cú pháp đường dẫn lồng nhau hoặc truy cập collection lồng nhau được hỗ trợ.

Ví dụ entity:

```java
public class Address {
    private String city;
}

@KeySpace("customers")
public class Customer {
    @Id
    private String id;
    private Address address;
}
```

Trước khi viết tiêu chí như `address.city`, hãy xác minh query engine có hỗ trợ nested property và cách mapping context phân giải đường dẫn đó. Nếu không, cân nhắc lưu thuộc tính cần truy vấn ở dạng phẳng hoặc tạo một chỉ mục riêng phù hợp với backend.

## 9. KeyValueQuery và phạm vi dữ liệu

Query được thực thi trên adapter mà `KeyValueTemplate` đang sử dụng và theo metadata của entity class truyền vào. Vì vậy, kết quả chịu ảnh hưởng bởi:

1. Entity class đích, ví dụ `Customer.class`.
2. Keyspace được khai báo bằng `@KeySpace` hoặc chiến lược mapping mặc định.
3. Adapter/backend được gắn với template.
4. Tiêu chí và khả năng thực thi của query engine.

Hai template khác nhau có thể dùng hai adapter riêng. Cùng một `KeyValueQuery` chạy trên hai template không nhất thiết trả về cùng dữ liệu vì mỗi adapter có thể chứa tập dữ liệu khác nhau.

Keyspace và query không thay thế kiểm soát truy cập. Với dữ liệu nhiều tenant, phải bổ sung điều kiện tenant từ ngữ cảnh đã xác thực và kiểm tra quyền trước khi trả kết quả. Không nhận trực tiếp tên thuộc tính hoặc biểu thức query tùy ý từ client nếu chưa có whitelist và kiểm tra đầu vào.

## 10. Khả năng truy vấn phụ thuộc adapter

`KeyValueQuery` cung cấp cấu trúc truy vấn chung, nhưng không đồng nghĩa mọi adapter có cùng hiệu năng hoặc hỗ trợ cùng tập toán tử. Adapter có thể xử lý điều kiện bằng cách duyệt dữ liệu trong keyspace, sử dụng chỉ mục riêng hoặc chuyển truy vấn sang backend.

Với Map adapter, cần lưu ý:

- Tra cứu theo ID có thể sử dụng trực tiếp cấu trúc Map.
- Truy vấn theo thuộc tính có thể phải kiểm tra nhiều entity trong keyspace.
- Không mặc định có secondary index cho mọi field.
- Truy vấn phức tạp hoặc tập dữ liệu lớn có thể tốn thời gian và CPU.
- Kết quả và thứ tự không nên được coi là ổn định nếu API không cam kết.

Khi chuyển sang adapter khác, hãy kiểm thử lại các tiêu chí, toán tử, kiểu dữ liệu và converter. Cùng một `KeyValueQuery` có thể có chi phí hoặc giới hạn thực thi khác nhau trên backend khác nhau.

## 11. Kiểm thử tiêu chí và kiểu dữ liệu

Kiểm thử query nên xác minh cả dữ liệu khớp lẫn dữ liệu không khớp. Ví dụ:

```java
@Test
void findsCustomersByStatus() {
    customerRepository.save(new Customer("c-1", "Lan", "ACTIVE"));
    customerRepository.save(new Customer("c-2", "Minh", "SUSPENDED"));

    Criteria criteria = Criteria.where("status").is("ACTIVE");
    KeyValueQuery<Criteria> query = new KeyValueQuery<>(criteria);

    Iterable<Customer> result =
            keyValueTemplate.find(query, Customer.class);

    List<Customer> customers = new ArrayList<>();
    result.forEach(customers::add);

    assertEquals(1, customers.size());
    assertEquals("c-1", customers.get(0).getId());
}
```

Khi viết test thực tế, hãy bổ sung import, constructor và cấu hình adapter tương ứng. Ngoài trường hợp equality, kiểm thử kiểu số, ngày giờ, enum, giá trị null/thiếu field và các toán tử khác mà ứng dụng dự định sử dụng.

Một số trường hợp nên kiểm tra riêng:

1. Tên thuộc tính đúng và sai chính tả.
2. Giá trị tiêu chí đúng kiểu và sai kiểu.
3. Giá trị không khớp và keyspace rỗng.
4. Hai entity có cùng thuộc tính nhưng ở keyspace khác nhau.
5. Query chạy trên đúng template/adapter.
6. Kết quả khi có ghi đồng thời, nếu ứng dụng cho phép đọc và ghi song song.

## 12. Checklist xây dựng KeyValueQuery

| Câu hỏi | Điều cần xác định |
|---|---|
| Query cần tìm entity nào? | Chọn đúng class đích khi gọi `find` |
| Field nào được so sánh? | Dùng tên thuộc tính theo mapping entity |
| Toán tử nào phù hợp? | Chọn phép so sánh có ý nghĩa và được adapter hỗ trợ |
| Giá trị tiêu chí có đúng kiểu không? | Đồng bộ kiểu Java với thuộc tính entity hoặc converter |
| Generic của KeyValueQuery là gì? | Kiểu định nghĩa tiêu chí, không phải entity hoặc ID |
| Template dùng adapter nào? | Xác nhận đúng nguồn dữ liệu và keyspace |
| Truy vấn có thể tốn kém không? | Đánh giá kích thước keyspace và khả năng index |
| Có dữ liệu nhiều tenant không? | Thêm điều kiện tenant từ ngữ cảnh tin cậy và kiểm tra quyền |
| Đã kiểm thử chưa? | Kiểm tra dữ liệu khớp, không khớp và sai kiểu |

`KeyValueQuery` đóng gói tiêu chí để `KeyValueTemplate` truy vấn entity theo metadata và adapter đã cấu hình. Hiểu đúng kiểu generic của query, kiểu dữ liệu của giá trị tiêu chí và kiểu entity đích giúp truy vấn rõ ràng, an toàn kiểu và dễ kiểm thử. Khả năng toán tử, chuyển đổi và hiệu năng vẫn phụ thuộc query engine cùng adapter cụ thể mà ứng dụng sử dụng.
