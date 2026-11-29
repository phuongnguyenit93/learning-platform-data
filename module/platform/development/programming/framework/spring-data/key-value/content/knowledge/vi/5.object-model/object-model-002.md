# Nhận diện thuộc tính định danh bằng `org.springframework.data.annotation.Id`

Trong Spring Data KeyValue, mỗi entity được lưu trong một keyspace và cần có một giá trị định danh để phân biệt với các entity khác trong cùng vùng dữ liệu. Annotation `@Id` của Spring Data Commons đánh dấu thuộc tính mà mapping infrastructure xem là định danh của entity. Với repository, giá trị này được dùng làm ID của entity và là cơ sở cho những thao tác như `findById`, `existsById` và `deleteById`.

Annotation cần dùng là `org.springframework.data.annotation.Id`. Nó thuộc Spring Data Commons và được các module Spring Data dùng chung. Khi khai báo rõ `@Id`, người đọc và mapping infrastructure đều biết thuộc tính nào đại diện cho identity, thay vì phải dựa vào quy ước đặt tên của dự án.

## 1. ID có vai trò gì trong mô hình KeyValue?

Mô hình KeyValue tổ chức dữ liệu theo ba thành phần:

- **Keyspace:** vùng logic nhóm các entry, ví dụ `customers` hoặc `sessions`.
- **ID / key:** giá trị định danh một entity trong keyspace đó.
- **Value:** nội dung entity được lưu dưới ID tương ứng.

Ví dụ, một keyspace `customers` có thể chứa:

| Keyspace | ID (key) | Entity |
| --- | --- | --- |
| `customers` | `customer-1001` | Khách hàng có email `an@example.test` |
| `customers` | `customer-1002` | Khách hàng có email `binh@example.test` |
| `sessions` | `customer-1001` | Phiên đăng nhập của khách hàng |

ID chỉ cần duy nhất trong phạm vi keyspace. Cùng một giá trị key có thể xuất hiện ở hai keyspace khác nhau vì chúng thuộc hai vùng logic riêng. Tuy nhiên, hai entity trong cùng một keyspace không nên dùng chung ID: một key chỉ đại diện cho một entry tại một thời điểm.

ID có thể là chuỗi, số hoặc kiểu định danh khác mà mapping và adapter/backend có thể xử lý. Điều quan trọng là kiểu ID của entity phải thống nhất với kiểu ID khai báo trong repository.

## 2. Import đúng annotation `@Id`

Sử dụng annotation của Spring Data Commons:

```java
import org.springframework.data.annotation.Id;
```

Không nhầm annotation này với `jakarta.persistence.Id` hoặc `javax.persistence.Id` của JPA. Chúng thuộc các API khác nhau và mang ý nghĩa trong các mapping infrastructure tương ứng. Với entity dùng Spring Data KeyValue, hãy dùng `org.springframework.data.annotation.Id` để khai báo định danh theo metadata Spring Data.

Ví dụ một entity khách hàng:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("customers")
public class Customer {

    @Id
    private String id;

    private String email;
    private String displayName;

    protected Customer() {
    }

    public Customer(String id, String email, String displayName) {
        this.id = id;
        this.email = email;
        this.displayName = displayName;
    }

    public String getId() {
        return id;
    }

    public String getEmail() {
        return email;
    }

    public String getDisplayName() {
        return displayName;
    }

    public void setId(String id) {
        this.id = id;
    }

    public void setEmail(String email) {
        this.email = email;
    }

    public void setDisplayName(String displayName) {
        this.displayName = displayName;
    }
}
```

Trong ví dụ này, `@KeySpace("customers")` xác định keyspace, còn `@Id` xác định thuộc tính `id` được dùng làm định danh. `email` và `displayName` là các thuộc tính dữ liệu thông thường; chúng không trở thành key chỉ vì có giá trị duy nhất trong nghiệp vụ.

## 3. Mapping infrastructure nhận diện thuộc tính ID như thế nào?

Spring Data xây dựng metadata cho entity thông qua mapping context. Metadata này mô tả kiểu entity, các persistent property và thuộc tính định danh. Annotation `@Id` đánh dấu property cần được xem là ID.

Với entity `Customer` ở trên, mapping có thể được hiểu như sau:

```text
Customer
├── id            -> ID property (@Id)
├── email         -> persistent property
└── displayName   -> persistent property

Keyspace: customers
Key:      giá trị của Customer.id
Value:    entity Customer
```

Khi repository nhận một ID, Spring Data dùng metadata entity để xác định kiểu entity và keyspace liên quan, sau đó chuyển thao tác xuống KeyValue infrastructure và adapter. Ví dụ, `findById("customer-1001")` tìm entity trong keyspace của `Customer` với ID tương ứng.

Annotation có thể được đặt trên property mà mapping infrastructure nhận diện, thường là field hoặc accessor theo cách entity được khai báo. Trong ví dụ, annotation đặt trực tiếp trên field `id`, nên vị trí này thể hiện rõ property định danh.

`@Id` là metadata mapping. Nó không tự tạo ID, không tạo sequence, không bảo đảm tính duy nhất giữa các tiến trình và không bật persistence cho Map adapter. Ứng dụng chịu trách nhiệm cấp giá trị ID phù hợp trước khi lưu, trừ khi có một cơ chế tạo ID riêng được cấu hình rõ ràng.

## 4. Kết nối kiểu ID với repository

Tham số kiểu thứ hai của `CrudRepository<T, ID>` phải khớp với kiểu thuộc tính được đánh dấu `@Id`. Với `Customer.id` là `String`, repository khai báo như sau:

```java
import org.springframework.data.repository.CrudRepository;

public interface CustomerRepository extends CrudRepository<Customer, String> {
}
```

Các thao tác cơ bản sử dụng kiểu ID đó:

```java
import java.util.Optional;

import org.springframework.stereotype.Service;

@Service
public class CustomerService {

    private final CustomerRepository customers;

    public CustomerService(CustomerRepository customers) {
        this.customers = customers;
    }

    public Customer create(String id, String email, String displayName) {
        Customer customer = new Customer(id, email, displayName);
        return customers.save(customer);
    }

    public Optional<Customer> find(String id) {
        return customers.findById(id);
    }

    public boolean exists(String id) {
        return customers.existsById(id);
    }

    public void remove(String id) {
        customers.deleteById(id);
    }
}
```

Khi gọi `findById`, `existsById` hoặc `deleteById`, kiểu tham số là `String`, cùng kiểu với `Customer.id` và kiểu ID trong repository. Nếu entity dùng `UUID`, repository nên khai báo `CrudRepository<Customer, UUID>`; nếu entity dùng `Long`, repository nên khai báo `CrudRepository<Customer, Long>`.

Ví dụ với `UUID`:

```java
import java.util.UUID;

import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("orders")
public class Order {

    @Id
    private UUID id;

    private String status;

    protected Order() {
    }

    public Order(UUID id, String status) {
        this.id = id;
        this.status = status;
    }

    public UUID getId() {
        return id;
    }

    public String getStatus() {
        return status;
    }
}
```

```java
import java.util.UUID;

import org.springframework.data.repository.CrudRepository;

public interface OrderRepository extends CrudRepository<Order, UUID> {
}
```

## 5. Cấp giá trị ID cho entity

`@Id` chỉ đánh dấu thuộc tính định danh. Nó không phải annotation sinh giá trị. Với Map adapter, ví dụ đơn giản nhất là ứng dụng chủ động tạo ID trước khi lưu.

Có thể dùng UUID:

```java
import java.util.UUID;

UUID id = UUID.randomUUID();
Order order = new Order(id, "CREATED");
orders.save(order);
```

Hoặc dùng mã do nghiệp vụ cấp:

```java
Customer customer = new Customer(
        "customer-1003",
        "chi@example.test",
        "Chi Nguyen"
);

customers.save(customer);
```

ID do nghiệp vụ cấp có thể dễ đọc và thuận tiện khi tích hợp, nhưng cần có quy tắc tạo mã để tránh trùng lặp. UUID giúp tạo ID phân tán mà không cần một bộ đếm dùng chung, nhưng có kích thước lớn hơn một số dạng ID số. Lựa chọn phụ thuộc vào yêu cầu về tính duy nhất, khả năng đọc, kích thước key và backend.

Không nên giả định rằng `@Id` tự động sinh ID giống như một cơ chế sequence hoặc generator của database. Nếu ứng dụng cần tự động cấp ID, hãy thiết kế và cấu hình cơ chế sinh ID tương ứng, sau đó bảo đảm giá trị đã được gán trước khi adapter lưu entity.

## 6. ID khác với thuộc tính nghiệp vụ như thế nào?

Một thuộc tính có thể duy nhất về mặt nghiệp vụ nhưng không nhất thiết phù hợp làm ID kỹ thuật. Ví dụ email khách hàng có thể duy nhất hôm nay, nhưng khách hàng có thể đổi email. Nếu dùng email làm ID, việc đổi email cũng đồng nghĩa thay đổi định danh lưu trữ.

| Thuộc tính | Vai trò | Có nên dùng làm ID? |
| --- | --- | --- |
| `id` / UUID | Định danh ổn định của entity | Thường phù hợp. |
| `email` | Thông tin liên hệ có thể thay đổi | Chỉ khi nghiệp vụ thật sự coi email là định danh bất biến và có quy tắc duy nhất rõ ràng. |
| `displayName` | Tên hiển thị, thường không duy nhất | Không phù hợp. |
| `orderNumber` | Mã đơn hàng do nghiệp vụ cấp | Có thể phù hợp nếu bất biến và duy nhất trong keyspace đơn hàng. |

ID nên ổn định trong suốt vòng đời entity. Thay đổi `email` hoặc `displayName` chỉ cập nhật dữ liệu của entity; không nên làm thay đổi ID của nó.

## 7. Tính duy nhất và xung đột ID

Trong một keyspace, một ID xác định một vị trí lưu trữ. Nếu hai entity khác nhau được gán cùng ID trong cùng keyspace, chúng cùng nhắm tới một key. Tùy thao tác và semantics của adapter, thao tác ghi sau có thể cập nhật hoặc thay thế entry đang ở key đó. Vì vậy, không dùng ID trùng cho hai entity độc lập.

Ví dụ, hai khách hàng có cùng ID `customer-1001` trong keyspace `customers` sẽ xung đột. Nhưng key `customer-1001` có thể đồng thời tồn tại trong keyspace `sessions`, vì đó là một vùng định danh khác.

Các nguyên tắc thực hành:

- Chọn ID duy nhất trong keyspace tương ứng.
- Dùng kiểu ID nhất quán giữa entity, repository và lời gọi API.
- Kiểm tra quy tắc cấp ID nếu nhiều request hoặc nhiều instance có thể tạo entity đồng thời.
- Không dùng một giá trị mặc định hoặc chuỗi rỗng làm ID cho nhiều entity.
- Khi cần định danh duy nhất toàn hệ thống, có thể đưa namespace vào chính giá trị ID hoặc dùng keyspace riêng theo thiết kế.

## 8. Vì sao không nên thay đổi ID sau khi lưu?

ID là phần định danh vị trí entry. Khi entity đã được lưu, đổi giá trị ID có thể khiến lần ghi tiếp theo nhắm tới một key khác. Key cũ có thể vẫn còn trong store nếu không được xóa bằng ID cũ, tạo ra hai entry trỏ tới cùng dữ liệu logic hoặc khiến việc tra cứu cho kết quả khó hiểu.

Ví dụ không nên làm:

```java
Customer customer = customers.findById("customer-1001").orElseThrow();
customer.setId("customer-9000");
customers.save(customer);
```

Nếu nghiệp vụ cần đổi mã định danh, hãy xử lý như một thao tác chuyển định danh có chủ đích: kiểm tra ID đích chưa được dùng, xử lý tham chiếu liên quan, lưu entity dưới ID mới và xóa entry theo ID cũ theo đúng thứ tự. Với nhiều backend, quy trình này có thể cần transaction hoặc cơ chế bù trừ. Thiết kế tốt hơn thường là giữ ID kỹ thuật bất biến và cập nhật riêng thuộc tính mã nghiệp vụ.

## 9. Các lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Repository không tìm thấy entity vừa lưu | Giá trị ID truyền vào khác giá trị của entity hoặc khác keyspace | Kiểm tra ID thực tế và `@KeySpace` của entity. |
| Lỗi kiểu khi gọi repository | Kiểu ID generic không khớp kiểu thuộc tính `@Id` | Đồng bộ kiểu trong entity và `CrudRepository<T, ID>`. |
| Nhiều entity ghi đè cùng vị trí | ID bị trùng trong một keyspace | Cải thiện cơ chế cấp ID và kiểm tra tính duy nhất. |
| ID vẫn rỗng sau khi lưu | Ứng dụng chưa cấp giá trị và không có generator được cấu hình | Gán ID trước khi gọi `save()` hoặc cấu hình cơ chế sinh ID rõ ràng. |
| Entity xuất hiện dưới key mới sau khi đổi ID | ID bị thay đổi sau lần lưu trước | Giữ ID bất biến hoặc thực hiện quy trình chuyển ID có kiểm soát. |
| Annotation không được nhận diện như mong đợi | Import nhầm `jakarta.persistence.Id` hoặc `javax.persistence.Id` | Dùng `org.springframework.data.annotation.Id` cho Spring Data KeyValue. |

Khi debug, hãy kiểm tra ba điểm theo thứ tự: annotation import có đúng không, thuộc tính được đánh dấu có giá trị gì, và kiểu ID của repository có khớp không. Sau đó mới kiểm tra keyspace và cấu hình adapter.

## 10. Checklist thiết kế ID

- Đánh dấu thuộc tính định danh bằng `org.springframework.data.annotation.Id`.
- Khai báo `@KeySpace` phù hợp để phân vùng entity.
- Chọn kiểu ID và dùng cùng kiểu trong `CrudRepository<Entity, ID>`.
- Cấp một giá trị ID hợp lệ trước khi lưu nếu không có generator riêng.
- Bảo đảm ID duy nhất trong keyspace và ổn định trong vòng đời entity.
- Tránh dùng thuộc tính nghiệp vụ có thể thay đổi làm ID kỹ thuật.
- Không nhầm `@Id` của Spring Data với annotation ID của JPA.
- Kiểm tra hành vi của adapter/backend khi có ID trùng hoặc khi cập nhật entity.

Khi Spring Data nhận diện đúng ID property, repository có thể định vị entity nhất quán theo keyspace và ID. Đây là nền tảng cho các thao tác đọc, kiểm tra tồn tại, cập nhật và xóa trong Spring Data KeyValue; còn cách cấp ID, xử lý xung đột và độ bền dữ liệu vẫn là quyết định của ứng dụng cùng backend.
