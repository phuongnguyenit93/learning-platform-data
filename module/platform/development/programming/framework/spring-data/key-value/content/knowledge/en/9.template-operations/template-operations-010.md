# Đếm dữ liệu theo kiểu bằng `count`

Spring Data KeyValue cung cấp thao tác `count` để lấy số lượng entity mà một kiểu dữ liệu đang có trong kho. Với `KeyValueOperations` và `KeyValueTemplate`, lời gọi `count(Customer.class)` trả về tổng số entity có thể được ánh xạ vào kiểu `Customer`, xét cả keyspace được khai báo bằng `@KeySpace` nếu có. Khi cần đếm theo điều kiện, có thể truyền thêm `KeyValueQuery` vào `count(query, type)`. Ở tầng repository, `CrudRepository.count()` thực hiện cùng thao tác đếm theo kiểu entity mà repository quản lý.

`count` trả về `long`, vì số lượng entry có thể vượt giới hạn của `int`. Dùng API đếm trực tiếp giúp ứng dụng lấy số liệu mà không cần tải toàn bộ entity về chỉ để tính kích thước tập kết quả.

## 1. Đếm tổng số entity theo kiểu

Giả sử ứng dụng lưu khách hàng trong keyspace `customers`:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("customers")
public class Customer {

    @Id
    private String id;

    private String email;
    private String status;

    protected Customer() {
    }

    public Customer(String id, String email, String status) {
        this.id = id;
        this.email = email;
        this.status = status;
    }

    public String getId() {
        return id;
    }

    public String getEmail() {
        return email;
    }

    public String getStatus() {
        return status;
    }

    public void setStatus(String status) {
        this.status = status;
    }
}
```

Sau khi `KeyValueOperations` đã được cấu hình với adapter phù hợp, có thể đếm bằng kiểu entity:

```java
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.stereotype.Service;

@Service
public class CustomerStatisticsService {

    private final KeyValueOperations keyValues;

    public CustomerStatisticsService(KeyValueOperations keyValues) {
        this.keyValues = keyValues;
    }

    public long countCustomers() {
        return keyValues.count(Customer.class);
    }
}
```

Phương thức có chữ ký:

```java
long count(Class<?> type);
```

Tham số `type` là class entity cần đếm, ví dụ `Customer.class`. Nó phải khác null. Kết quả là một số `long` biểu thị tổng số phần tử của kiểu đó có trong store.

## 2. `count` xét keyspace và kiểu entity

Keyspace xác định vùng lưu trữ logic của entity. Nếu entity khai báo `@KeySpace("customers")`, Spring Data dùng metadata đó để xác định keyspace tương ứng khi thực hiện các thao tác theo kiểu.

Javadoc của `KeyValueOperations.count(Class<?>)` nêu rõ thao tác này tôn trọng `@KeySpace` nếu có và đếm các phần tử có thể gán cho kiểu được yêu cầu. Vì vậy, cần hiểu `count(Customer.class)` là đếm entity phù hợp với kiểu `Customer` trong phạm vi keyspace mà mapping context xác định, thay vì đếm tất cả entry trong mọi keyspace của ứng dụng.

Ví dụ, hai entity có thể được tổ chức trong các keyspace riêng:

| Entity | Keyspace | Lời gọi đếm |
| --- | --- | --- |
| `Customer` | `customers` | `keyValues.count(Customer.class)` |
| `Session` | `sessions` | `keyValues.count(Session.class)` |
| `FeatureFlag` | `feature-flags` | `keyValues.count(FeatureFlag.class)` |

Nếu nhiều kiểu entity được lưu trong cùng một keyspace, thao tác đếm theo kiểu còn xét khả năng gán của entity vào kiểu được yêu cầu. Ví dụ, khi lưu các lớp con của `Event` trong keyspace chung `events`, `count(Event.class)` có thể bao gồm các entry của các lớp con có thể gán cho `Event`. Một kiểu lớp con cụ thể chỉ đếm các entry có thể gán cho lớp con đó.

Ở tầng thấp hơn, `KeyValueAdapter` có phương thức `count(String keyspace)` để đếm số object trong một keyspace. Đây là API theo keyspace của adapter. Với code ứng dụng thông thường, ưu tiên `KeyValueOperations.count(Class<?>)` để Spring Data sử dụng metadata kiểu và keyspace nhất quán với các thao tác repository/template khác. Khi một keyspace chứa nhiều kiểu entity, đừng mặc định số đếm thô theo keyspace luôn bằng số đếm theo một kiểu cụ thể.

## 3. Đếm entity thỏa mãn điều kiện bằng `KeyValueQuery`

Khi cần biết bao nhiêu entity thỏa mãn một điều kiện, dùng overload:

```java
long count(KeyValueQuery<?> query, Class<?> type);
```

Ví dụ, đếm khách hàng đang hoạt động bằng điều kiện SpEL:

```java
import org.springframework.data.keyvalue.core.query.KeyValueQuery;

KeyValueQuery<String> activeCustomers =
        new KeyValueQuery<>("status == 'ACTIVE'");

long activeCount = keyValues.count(activeCustomers, Customer.class);
```

Tham số thứ nhất mô tả điều kiện truy vấn; tham số thứ hai xác định kiểu entity và keyspace cần xét. Kết quả là tổng số entity phù hợp với điều kiện trong phạm vi kiểu đó.

Với SpEL query engine mặc định, property được truy vấn cần có getter và setter để biểu thức có thể truy cập. Trong ví dụ `Customer`, `getStatus()` và `setStatus(...)` cung cấp cách truy cập thuộc tính `status`.

Có thể đóng gói thao tác đếm điều kiện trong service:

```java
public long countCustomersByStatus(String status) {
    KeyValueQuery<String> query = new KeyValueQuery<>(
            "status == '" + status + "'");

    return keyValues.count(query, Customer.class);
}
```

Ví dụ ghép chuỗi trên chỉ phù hợp với giá trị đã được kiểm soát. Nếu điều kiện đến từ đầu vào bên ngoài, không nối trực tiếp chuỗi người dùng vào biểu thức SpEL. Hãy kiểm tra/chuẩn hóa giá trị đầu vào hoặc dùng cơ chế query phù hợp với adapter để tránh biểu thức ngoài ý muốn.

`KeyValueQuery` có thể chứa criteria và các thuộc tính truy vấn khác. Với thao tác đếm, hãy tập trung vào criteria xác định tập entity cần đếm. Việc sắp xếp không làm thay đổi số lượng phù hợp; nếu cần phân trang dữ liệu, hãy dùng API truy vấn/phân trang tương ứng thay vì biến một truy vấn đếm thành truy vấn lấy entity.

## 4. Đếm bằng Repository

Nếu ứng dụng đã dùng repository, `CrudRepository` cung cấp sẵn `count()`:

```java
import org.springframework.data.repository.CrudRepository;

public interface CustomerRepository extends CrudRepository<Customer, String> {

    long countByStatus(String status);
}
```

Hai cách đếm có mục đích khác nhau:

```java
long allCustomers = customerRepository.count();
long activeCustomers = customerRepository.countByStatus("ACTIVE");
```

- `count()` là phương thức có sẵn của `CrudRepository`, đếm toàn bộ entity thuộc kiểu mà repository quản lý.
- `countByStatus(status)` là derived count query. Spring Data phân tích tên phương thức, tạo điều kiện theo property `status` và trả về số lượng phù hợp dưới dạng kiểu số.

Trong implementation `SimpleKeyValueRepository`, `count()` ủy quyền tới `KeyValueOperations.count(entityInformation.getJavaType())`. Như vậy, repository và template dùng cùng hạ tầng đếm theo kiểu entity. Derived count query bổ sung điều kiện theo tên phương thức.

Service có thể dùng repository mà không cần biết chi tiết KeyValueTemplate:

```java
import org.springframework.stereotype.Service;

@Service
public class CustomerReportService {

    private final CustomerRepository customers;

    public CustomerReportService(CustomerRepository customers) {
        this.customers = customers;
    }

    public CustomerCounts getCounts() {
        return new CustomerCounts(
                customers.count(),
                customers.countByStatus("ACTIVE"),
                customers.countByStatus("INACTIVE")
        );
    }
}

public record CustomerCounts(
        long total,
        long active,
        long inactive) {
}
```

Các derived query được thực thi qua query infrastructure của module. Những toán tử và biểu thức được hỗ trợ có thể phụ thuộc query engine/adapter; hãy kiểm tra khả năng của backend đang sử dụng nếu điều kiện phức tạp.

## 5. Chọn giữa `count`, `count(query, type)` và `exists`

Không phải lúc nào ứng dụng cũng cần một con số chính xác. Chọn thao tác thể hiện đúng nhu cầu:

| Nhu cầu | API phù hợp | Kết quả |
| --- | --- | --- |
| Đếm tất cả entity của một kiểu | `count(Customer.class)` | `long` |
| Đếm entity của kiểu thỏa mãn criteria | `count(query, Customer.class)` | `long` |
| Kiểm tra có ít nhất một entity thỏa criteria hay không | `exists(query, Customer.class)` | `boolean` |
| Đếm toàn bộ entity của repository | `customerRepository.count()` | `long` |
| Đếm theo điều kiện từ tên phương thức | `customerRepository.countByStatus("ACTIVE")` | Giá trị số |
| Kiểm tra một ID cụ thể có tồn tại không | `customerRepository.existsById(id)` | `boolean` |

`exists(query, type)` có trong `KeyValueOperations` từ Spring Data KeyValue 2.7. Nếu chỉ cần trả lời câu hỏi “có bản ghi nào không?”, dùng `exists` để biểu đạt đúng ý định thay vì đếm rồi so sánh với 0. Nếu cần số lượng, dùng `count`.

## 6. Không tải toàn bộ entity chỉ để lấy số lượng

Một cách làm kém hiệu quả là lấy toàn bộ dữ liệu rồi đếm số phần tử:

```java
// Không nên dùng cách này chỉ để lấy số lượng.
Iterable<Customer> customers = keyValues.findAll(Customer.class);
```

Sau đó ứng dụng phải duyệt iterable và tự tăng bộ đếm. Với tập dữ liệu lớn, cách này khiến ứng dụng phải xử lý nhiều entity hơn mức cần thiết, có thể tốn thời gian và bộ nhớ. Hãy dùng:

```java
long total = keyValues.count(Customer.class);
```

Tương tự, nếu chỉ cần số lượng khách hàng có trạng thái `ACTIVE`, dùng `count(query, Customer.class)` hoặc `countByStatus("ACTIVE")` thay vì lấy toàn bộ khách hàng rồi lọc trong service.

Điều này không có nghĩa mọi adapter đều thực hiện đếm với chi phí cố định. API `count` tránh việc trả toàn bộ entity cho caller, nhưng cách tính ở bên dưới phụ thuộc `KeyValueAdapter`, `QueryEngine` và backend. Một adapter có thể dùng thao tác count native hoặc index; Map adapter và SpEL query engine có thể cần xét các entry trong bộ nhớ để đánh giá điều kiện. Không nên giả định một truy vấn đếm theo điều kiện luôn có chi phí O(1).

## 7. Ảnh hưởng của `count` tới phân trang

Khi repository trả về `Page<T>`, Spring Data cần tổng số phần tử để tạo metadata như tổng số trang và tổng số kết quả. Implementation KeyValue repository có thể thực hiện truy vấn lấy phần nội dung trang và gọi thêm `operations.count(entityType)` để xác định tổng số entity.

Vì vậy, một endpoint trả `Page<Customer>` có thể cần cả thao tác lấy trang lẫn thao tác đếm. Với backend có chi phí count cao, metadata tổng số trang có thể làm tăng thời gian phản hồi. Nếu nghiệp vụ chỉ cần biết còn trang tiếp theo hay không, cân nhắc `Slice<T>` khi repository và adapter hỗ trợ. `Slice` không yêu cầu tổng số phần tử của toàn bộ tập kết quả theo cách `Page` cần.

## 8. Đếm theo kiểu trong Map adapter

Với Map adapter, mỗi keyspace được biểu diễn bằng cấu trúc Map trong bộ nhớ. `count(Class<?>)` sử dụng metadata entity để xác định keyspace và đếm số entry phù hợp với kiểu. Đây là lựa chọn tiện lợi cho ví dụ, prototype và kiểm thử mà không cần database ngoài.

Tuy nhiên, kết quả chỉ phản ánh dữ liệu đang có trong Map store của tiến trình hiện tại:

- Dữ liệu được seed lại khi ứng dụng khởi động sẽ làm số đếm thay đổi theo dữ liệu seed.
- Khi Map store bị dọn hoặc tiến trình JVM kết thúc, các entry trong bộ nhớ không còn để đếm.
- Nhiều instance ứng dụng có Map riêng sẽ có số đếm riêng; các instance không tự chia sẻ tổng số.
- Một count tại một thời điểm không phải snapshot transaction nếu adapter/backend không cung cấp bảo đảm tương ứng. Dữ liệu có thể thay đổi bởi thao tác ghi hoặc xóa đồng thời.

Nếu cần số liệu dùng chung giữa nhiều instance hoặc cần thống kê bền vững qua restart, hãy dùng backend chung và xác minh semantics của count cùng khả năng nhất quán của backend đó.

## 9. Lỗi thường gặp khi dùng `count`

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Kết quả bằng 0 dù có dữ liệu | Đếm sai kiểu entity hoặc metadata keyspace không khớp | Kiểm tra class truyền vào và `@KeySpace`. |
| Kết quả không bằng số entry thô trong Map | Keyspace chứa nhiều kiểu, còn count theo type chỉ đếm entity gán được cho kiểu yêu cầu | Kiểm tra kiểu entity và phân biệt count theo type với count theo keyspace ở adapter. |
| `countByStatus` không tạo được query | Tên property hoặc toán tử không hợp lệ với entity/query engine | Đối chiếu tên property, kiểu dữ liệu và toán tử được hỗ trợ. |
| Lỗi khi chạy SpEL criteria | Property không truy cập được hoặc biểu thức sai | Bổ sung getter/setter theo yêu cầu SpEL và kiểm tra cú pháp criteria. |
| Số lượng thay đổi giữa hai lần gọi | Dữ liệu được ghi/xóa đồng thời hoặc các lần gọi đi tới instance khác | Xác định phạm vi store và yêu cầu nhất quán của báo cáo. |
| Đếm chậm trên tập dữ liệu lớn | Adapter/query engine phải xét nhiều entry hoặc backend không có tối ưu count | Đo hiệu năng, cân nhắc index/query engine native hoặc mô hình lưu trữ phù hợp. |
| API trả về số lượng bị tràn khi ép kiểu | Chuyển `long` sang `int` không an toàn | Giữ kiểu `long` xuyên suốt tầng service và API nếu hợp đồng cho phép. |

## 10. Checklist sử dụng `count`

- Dùng `count(Entity.class)` khi cần tổng số entity của một kiểu.
- Dùng `count(query, Entity.class)` hoặc `countBy...` khi cần đếm theo điều kiện.
- Dùng `exists(query, Entity.class)` hoặc `existsById(id)` khi chỉ cần kết quả đúng/sai.
- Kiểm tra `@KeySpace` và kiểu entity, nhất là khi nhiều kiểu dùng chung một keyspace.
- Giữ kiểu trả về `long`; tránh ép xuống `int` nếu không có kiểm tra giới hạn.
- Không gọi `findAll()` chỉ để lấy kích thước tập kết quả.
- Đánh giá chi phí count của adapter/query engine khi dữ liệu lớn hoặc endpoint có lưu lượng cao.
- Nhớ rằng `Page<T>` có thể cần thêm count để tính tổng số trang.
- Với Map adapter, xem số đếm là trạng thái của store trong bộ nhớ hiện tại.

`count` giúp ứng dụng lấy số lượng entity theo kiểu hoặc theo điều kiện thông qua cùng abstraction KeyValue đang dùng để lưu và truy vấn dữ liệu. Chọn đúng overload, đúng kiểu entity và hiểu khả năng của adapter sẽ giúp thống kê rõ ràng, hạn chế tải dữ liệu không cần thiết và tránh giả định sai về phạm vi hoặc chi phí đếm.

## Tài liệu tham khảo

- [Spring Data KeyValue — `KeyValueOperations` API](https://docs.spring.io/spring-data/keyvalue/docs/current/api/org/springframework/data/keyvalue/core/KeyValueOperations.html)
- [Spring Data KeyValue — Template API và truy vấn SpEL](https://docs.spring.io/spring-data/keyvalue/reference/keyvalue/template.html)
- [Spring Data KeyValue — Core Concepts và derived count query](https://docs.spring.io/spring-data/keyvalue/reference/repositories/core-concepts.html)
- [Spring Data KeyValue — `KeyValueQuery` API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/query/KeyValueQuery.html)
- [Spring Data KeyValue — `SimpleKeyValueRepository` source](https://github.com/spring-projects/spring-data-keyvalue/blob/main/src/main/java/org/springframework/data/keyvalue/repository/support/SimpleKeyValueRepository.java)
