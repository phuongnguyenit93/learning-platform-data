# Đọc đối tượng bằng findById và xử lý Optional rỗng

Khi đọc một entity theo ID trong Spring Data KeyValue, ứng dụng cần xử lý hai kết quả có ý nghĩa khác nhau: tìm thấy bản ghi hoặc không có bản ghi tương ứng. Cách biểu diễn kết quả phụ thuộc API mà ta sử dụng:

- **KeyValueOperations / KeyValueTemplate:** phương thức findById(id, Entity.class) trả về entity nếu tìm thấy; khi không có bản ghi, kết quả là null.
- **KeyValueRepository:** phương thức findById(id) kế thừa hợp đồng repository của Spring Data và trả về Optional<Entity>. Không tìm thấy bản ghi được biểu diễn bằng Optional.empty().

Đây là khác biệt quan trọng khi viết service. Nếu dùng template, có thể chuyển kết quả nullable thành Optional bằng Optional.ofNullable(). Nếu dùng repository, hãy xử lý Optional được trả về trực tiếp. Trong cả hai trường hợp, không tìm thấy bản ghi là một kết quả hợp lệ của thao tác đọc; lỗi kết nối hoặc lỗi truy vấn thường được báo bằng exception và không nên bị biến thành kết quả rỗng.

## 1. Entity, keyspace và ID trong thao tác đọc

Spring Data KeyValue ánh xạ entity vào một keyspace và định danh từng entity bằng ID. Ví dụ:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("customers")
public class Customer {

    @Id
    private String id;

    private String name;
    private String email;

    protected Customer() {
    }

    public Customer(String id, String name, String email) {
        this.id = id;
        this.name = name;
        this.email = email;
    }

    public String getId() {
        return id;
    }

    public String getName() {
        return name;
    }

    public String getEmail() {
        return email;
    }
}
```

Ở ví dụ này, keyspace là customers và thuộc tính id là định danh. Khi gọi findById, API cần ID cùng kiểu entity. Mapping metadata của Customer giúp Spring Data xác định keyspace tương ứng; ta không cần truyền tên keyspace trong lời gọi findById thông thường.

Repository có thể khai báo như sau:

```java
import org.springframework.data.keyvalue.repository.KeyValueRepository;

public interface CustomerRepository
        extends KeyValueRepository<Customer, String> {
}
```

Tham số generic thứ hai (String) phải phù hợp với kiểu thuộc tính được đánh dấu @Id. Nếu ID của entity là UUID hoặc Long, kiểu ID trong repository cũng cần thay đổi tương ứng.

## 2. Đọc bằng KeyValueOperations hoặc KeyValueTemplate

KeyValueTemplate cung cấp API thao tác dữ liệu ở mức template. Có thể truy cập qua interface KeyValueOperations để giảm phụ thuộc vào lớp triển khai cụ thể.

Ví dụ khởi tạo template với Map adapter trong một ngữ cảnh học tập:

```java
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.data.keyvalue.core.KeyValueTemplate;
import org.springframework.data.keyvalue.core.adapter.MapKeyValueAdapter;

KeyValueOperations operations =
        new KeyValueTemplate(new MapKeyValueAdapter());
```

Trong ứng dụng Spring thực tế, nên đăng ký template như một bean và inject qua constructor. Ví dụ trên chỉ minh họa quan hệ giữa operations, template và adapter; Map adapter lưu dữ liệu trong bộ nhớ của tiến trình.

Lưu một entity trước khi đọc:

```java
Customer customer =
        new Customer("cus-001", "An", "an@example.com");

operations.insert(customer);
```

Đọc theo ID:

```java
Customer found =
        operations.findById("cus-001", Customer.class);

if (found == null) {
    System.out.println("Không tìm thấy khách hàng");
} else {
    System.out.println(found.getName());
}
```

Điểm cần nhớ là findById của KeyValueOperations trả về đối tượng entity hoặc null. API này không tự bọc kết quả trong Optional. Nếu không có bản ghi với ID được cung cấp trong keyspace của kiểu entity đó, kết quả là null.

Không nên gọi phương thức trên rồi lập tức truy cập thuộc tính mà không kiểm tra:

```java
// Không an toàn nếu ID không tồn tại:
String name = operations.findById(id, Customer.class).getName();
```

Nếu kết quả là null, đoạn mã sẽ ném NullPointerException. Lỗi này che khuất tình huống nghiệp vụ bình thường là khách hàng không tồn tại.

## 3. Chuyển kết quả nullable thành Optional

Optional biểu diễn một giá trị có thể hiện diện hoặc vắng mặt. Khi API nguồn trả về null, dùng Optional.ofNullable() để chuyển đổi:

```java
import java.util.Optional;

Optional<Customer> customer =
        Optional.ofNullable(
                operations.findById(id, Customer.class)
        );
```

Kết quả có hai trạng thái:

| Kết quả từ template | Optional sau chuyển đổi | Ý nghĩa |
|---|---|---|
| Entity khác null | Optional chứa entity | Tìm thấy bản ghi |
| null | Optional.empty() | Không có bản ghi phù hợp |

Optional.of(value) chỉ dùng khi chắc chắn value khác null; nếu truyền null, nó ném NullPointerException. Với kết quả có thể null từ template, Optional.ofNullable(value) là lựa chọn đúng.

Có thể đóng gói thao tác này trong một service:

```java
import java.util.Optional;
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.stereotype.Service;

@Service
public class CustomerLookupService {

    private final KeyValueOperations operations;

    public CustomerLookupService(KeyValueOperations operations) {
        this.operations = operations;
    }

    public Optional<Customer> findById(String id) {
        return Optional.ofNullable(
                operations.findById(id, Customer.class)
        );
    }
}
```

Từ góc nhìn của controller hoặc lớp nghiệp vụ gọi service, kết quả đã có hợp đồng rõ ràng: có thể có Customer hoặc không. Lớp gọi không cần biết API template bên dưới dùng null để biểu diễn trường hợp vắng mặt.

## 4. Xử lý Optional.empty() theo nhu cầu nghiệp vụ

Optional cung cấp nhiều cách xử lý kết quả mà không cần kiểm tra null thủ công. Chọn cách phù hợp với ý nghĩa của trường hợp không tìm thấy.

### 4.1. Dùng ifPresent khi chỉ cần thực hiện hành động nếu tìm thấy

```java
Optional<Customer> result = customerLookupService.findById(id);

result.ifPresent(customer ->
        auditService.recordCustomerRead(customer.getId())
);
```

Nếu Optional rỗng, lambda không chạy. Cách này phù hợp với hành động tùy chọn, chẳng hạn ghi nhận một sự kiện khi có entity.

Nếu cần xử lý cả hai nhánh, có thể dùng ifPresentOrElse() trên các phiên bản Java hỗ trợ API này:

```java
result.ifPresentOrElse(
        customer -> logFound(customer),
        () -> logMissing(id)
);
```

### 4.2. Dùng orElse khi có giá trị thay thế sẵn

```java
Customer customer = result.orElse(defaultCustomer);
```

Nếu result chứa entity, entity đó được trả về; nếu rỗng, defaultCustomer được trả về. Tham số của orElse được đánh giá trước khi phương thức được gọi, kể cả khi Optional đã có giá trị.

Không nên dùng một entity mặc định nếu nghiệp vụ cần phân biệt rõ khách hàng không tồn tại. Giá trị thay thế có thể khiến lỗi dữ liệu bị che giấu.

### 4.3. Dùng orElseGet khi cần tạo giá trị thay thế theo nhu cầu

```java
Customer customer = result.orElseGet(
        () -> createGuestCustomer()
);
```

Supplier chỉ được gọi khi Optional rỗng. Vì vậy, orElseGet phù hợp khi tạo giá trị thay thế tốn tài nguyên hoặc chỉ cần thực hiện trong nhánh vắng mặt.

Tuy nhiên, việc tạo entity mặc định khi không tìm thấy phải là quy tắc nghiệp vụ có chủ đích. Không nên tự động tạo bản ghi mới chỉ để tránh xử lý trường hợp không tồn tại.

### 4.4. Dùng orElseThrow khi bản ghi bắt buộc phải tồn tại

```java
Customer customer = result.orElseThrow(
        () -> new CustomerNotFoundException(id)
);
```

Có thể định nghĩa exception nghiệp vụ:

```java
public class CustomerNotFoundException extends RuntimeException {

    public CustomerNotFoundException(String id) {
        super("Customer not found: " + id);
    }
}
```

Cách này phù hợp khi service yêu cầu entity phải tồn tại, ví dụ cập nhật thông tin hoặc xử lý một lệnh tham chiếu đến khách hàng. Controller có thể ánh xạ exception này thành HTTP 404 nếu ứng dụng cung cấp REST API.

### 4.5. Dùng map để chuyển entity thành kiểu kết quả khác

```java
Optional<CustomerResponse> response =
        result.map(customer ->
                new CustomerResponse(
                        customer.getId(),
                        customer.getName()
                )
        );
```

Nếu Optional có Customer, hàm map chuyển entity thành CustomerResponse. Nếu Optional rỗng, kết quả vẫn là Optional.empty(); lambda không chạy.

Cách này giúp giữ trạng thái có/không có xuyên suốt chuỗi xử lý và tránh phải tạo giá trị null ở giữa.

## 5. findById của repository đã trả về Optional

Nếu sử dụng KeyValueRepository, không cần tự bọc kết quả bằng Optional.ofNullable(). Repository đã định nghĩa findById theo hợp đồng CrudRepository:

```java
import java.util.Optional;

Optional<Customer> result =
        customerRepository.findById("cus-001");
```

Xử lý trường hợp không có bản ghi:

```java
Customer customer = customerRepository.findById(id)
        .orElseThrow(() -> new CustomerNotFoundException(id));
```

Hoặc trả Optional cho lớp gọi:

```java
public Optional<Customer> findCustomer(String id) {
    return customerRepository.findById(id);
}
```

Không nên bọc thêm một Optional quanh Optional đã có:

```java
// Sai kiểu và không cần thiết:
Optional<Optional<Customer>> nested =
        Optional.of(customerRepository.findById(id));
```

Đoạn mã trên tạo Optional lồng nhau và không đem lại lợi ích. Hãy giữ nguyên Optional<Customer> do repository trả về.

## 6. So sánh hai API đọc theo ID

| Tiêu chí | KeyValueOperations / KeyValueTemplate | KeyValueRepository |
|---|---|---|
| Cách gọi | findById(id, Customer.class) | findById(id) |
| Kiểu trả về | Entity hoặc null khi không có | Optional<Entity> |
| Cần truyền kiểu entity | Có | Không, kiểu đã biết qua generic |
| Xử lý vắng mặt | Kiểm tra null hoặc bọc Optional.ofNullable | Optional.empty() |
| Mức trừu tượng | Template/API thao tác trực tiếp | Repository theo entity |
| Phù hợp | Lớp truy cập dữ liệu cần thao tác template | Service nghiệp vụ dùng repository |

Không nên kết luận một API an toàn hơn chỉ vì kiểu trả về khác nhau. Repository biểu diễn sự vắng mặt bằng Optional; template để ứng dụng xử lý kết quả nullable. Điều quan trọng là giữ hợp đồng rõ ràng ở ranh giới service và không bỏ qua trường hợp không tìm thấy.

## 7. Không tìm thấy khác với lỗi khi đọc dữ liệu

Một thao tác đọc có thể kết thúc theo nhiều cách. Cần phân biệt:

| Tình huống | Cách biểu diễn thường gặp | Ý nghĩa |
|---|---|---|
| Có bản ghi | Entity hoặc Optional có giá trị | Đọc thành công |
| Không có bản ghi | null hoặc Optional.empty() | Đọc thành công nhưng không có kết quả |
| Backend mất kết nối | Exception từ adapter/backend | Không hoàn thành thao tác đọc |
| Lỗi mapping hoặc chuyển đổi | Exception | Không thể chuyển dữ liệu thành entity |
| Tham số ID không hợp lệ | Có thể bị từ chối hoặc cho kết quả không có, tùy adapter | Cần xác thực đầu vào |

Không nên bắt mọi RuntimeException rồi trả Optional.empty(). Làm như vậy sẽ khiến lỗi hạ tầng bị hiểu nhầm là khách hàng không tồn tại, khiến hệ thống khó phát hiện sự cố.

Ví dụ xử lý có chủ đích:

```java
public Optional<Customer> findById(String id) {
    if (id == null || id.isBlank()) {
        throw new IllegalArgumentException("Customer ID must not be blank");
    }

    return Optional.ofNullable(
            operations.findById(id, Customer.class)
    );
}
```

Đoạn mã kiểm tra đầu vào trước khi gọi adapter. Nếu adapter phát sinh lỗi khi đọc, exception được truyền lên để lớp xử lý lỗi của ứng dụng quyết định cách phản hồi.

## 8. Keyspace được xác định từ kiểu entity

Lời gọi template:

```java
operations.findById("cus-001", Customer.class);
```

không nhận tham số keyspace riêng. Mapping metadata của Customer cho biết keyspace, chẳng hạn qua @KeySpace("customers"). Khi đọc một entity khác, cần truyền đúng class:

```java
Customer customer =
        operations.findById("cus-001", Customer.class);

Order order =
        operations.findById("cus-001", Order.class);
```

Dù cùng chuỗi ID, hai lời gọi hướng tới keyspace tương ứng với từng loại entity. Nếu truyền sai kiểu entity, Spring Data có thể tra cứu sai nhóm dữ liệu hoặc không tìm thấy bản ghi.

Vì vậy, không nên dùng một lớp entity chung cho nhiều loại dữ liệu chỉ để tái sử dụng lời gọi findById. Hãy giữ mapping metadata và keyspace phản ánh đúng mô hình miền.

## 9. Đọc dữ liệu trong Map adapter và giới hạn vòng đời

Với MapKeyValueAdapter, bản ghi được lưu trong Map thuộc tiến trình JVM. Một thao tác findById thành công chỉ xác nhận dữ liệu hiện diện trong Map tại thời điểm đọc.

Có một số giới hạn cần nhớ:

- Dữ liệu biến mất khi tiến trình JVM kết thúc.
- Mỗi instance ứng dụng có vùng Map riêng nếu không có cơ chế chia sẻ khác.
- Một entity có thể bị xóa hoặc thay đổi sau khi thao tác đọc hoàn tất.
- Optional có giá trị không phải là khóa giữ bản ghi; nó chỉ chứa kết quả tại thời điểm đọc.
- Map adapter không tự cung cấp persistence, replication hay giao dịch bền vững.

Do đó, không nên coi kết quả findById là bảo đảm rằng entity sẽ còn tồn tại khi một thao tác khác sử dụng nó. Nếu ứng dụng cần bảo đảm cập nhật nhất quán trong môi trường nhiều người ghi, phải xem xét khả năng của adapter/backend và thiết kế thao tác tương ứng.

## 10. Những lỗi thường gặp khi xử lý kết quả findById

| Lỗi | Hậu quả | Cách sửa |
|---|---|---|
| Gọi getName() trực tiếp trên kết quả template | NullPointerException khi không tìm thấy | Kiểm tra null hoặc dùng Optional.ofNullable |
| Dùng Optional.of() cho kết quả có thể null | Ném NullPointerException ngay khi không có entity | Dùng Optional.ofNullable() |
| Bọc Optional do repository trả về | Tạo Optional lồng nhau hoặc sai kiểu | Dùng trực tiếp Optional<Entity> |
| Gọi Optional.get() mà không kiểm tra | NoSuchElementException khi Optional rỗng | Dùng orElseThrow, ifPresent, map hoặc cách xử lý phù hợp |
| Dùng orElse tạo đối tượng tốn tài nguyên | Giá trị thay thế vẫn được tính dù Optional có giá trị | Dùng orElseGet nếu cần đánh giá lười |
| Biến mọi exception thành Optional.empty() | Che giấu lỗi backend và mapping | Chỉ biểu diễn trường hợp không có bản ghi là empty |
| Truyền sai class hoặc ID type | Không tìm thấy hoặc lỗi chuyển đổi | Dùng đúng entity class và kiểu ID |
| Giả định Optional giữ bản ghi tồn tại mãi | Dữ liệu có thể bị xóa sau khi đọc | Xử lý cạnh tranh cập nhật/xóa theo khả năng backend |

## 11. Kiểm thử cả trường hợp tìm thấy và không tìm thấy

Một kiểm thử đọc dữ liệu nên xác minh ít nhất hai trường hợp: ID đã được lưu và ID chưa tồn tại.

Ví dụ kiểm thử service bọc kết quả template:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.Optional;
import org.junit.jupiter.api.Test;

class CustomerLookupServiceTest {

    @Test
    void returnsCustomerWhenIdExists() {
        Customer customer =
                new Customer("cus-001", "An", "an@example.com");
        operations.insert(customer);

        Optional<Customer> result =
                customerLookupService.findById("cus-001");

        assertTrue(result.isPresent());
        assertEquals("An", result.orElseThrow().getName());
    }

    @Test
    void returnsEmptyWhenIdDoesNotExist() {
        Optional<Customer> result =
                customerLookupService.findById("missing-id");

        assertTrue(result.isEmpty());
    }
}
```

Đây là phần thân minh họa; test fixture cần khởi tạo operations và service bằng cùng adapter, đồng thời dùng kho dữ liệu mới hoặc dọn dữ liệu giữa các test để tránh phụ thuộc thứ tự chạy.

Với repository, có thể kiểm tra trực tiếp:

```java
assertTrue(customerRepository.findById("missing-id").isEmpty());
```

Trên Java trước phiên bản 11, có thể dùng isPresent() phủ định thay cho isEmpty(). Hãy chọn API phù hợp với mức Java mà dự án đang biên dịch.

Kiểm thử không tìm thấy rất quan trọng vì nó xác nhận service có hợp đồng rõ ràng khi ID sai hoặc dữ liệu đã bị xóa. Chỉ kiểm thử trường hợp thành công sẽ bỏ sót lỗi null thường gặp khi dùng template.

## 12. Quy tắc thiết kế service khi đọc theo ID

Một service nên quyết định rõ cách biểu diễn trường hợp không tìm thấy dựa trên nghiệp vụ:

- Trả Optional<Entity> nếu lớp gọi được phép quyết định tiếp.
- Ném exception nghiệp vụ nếu entity bắt buộc phải tồn tại.
- Trả DTO hoặc kết quả khác nếu service cần che giấu cấu trúc entity.
- Không trả entity mặc định nếu điều đó làm mất ý nghĩa của trạng thái không tìm thấy.
- Không bắt lỗi hạ tầng rồi giả vờ rằng dữ liệu không tồn tại.

Ví dụ service dùng repository:

```java
@Service
public class CustomerService {

    private final CustomerRepository repository;

    public CustomerService(CustomerRepository repository) {
        this.repository = repository;
    }

    public Customer getRequired(String id) {
        return repository.findById(id)
                .orElseThrow(() -> new CustomerNotFoundException(id));
    }

    public Optional<Customer> findOptional(String id) {
        return repository.findById(id);
    }
}
```

Hai phương thức thể hiện hai hợp đồng khác nhau. getRequired() yêu cầu entity phải tồn tại; findOptional() cho phép lớp gọi xử lý trường hợp không có dữ liệu.

Khi dùng template, có thể giữ cùng hợp đồng ở service bằng cách bọc kết quả:

```java
public Optional<Customer> findOptional(String id) {
    return Optional.ofNullable(
            operations.findById(id, Customer.class)
    );
}
```

Khi toàn bộ ứng dụng tuân thủ một hợp đồng thống nhất, controller, service và các lớp nghiệp vụ phía trên sẽ ít phải quan tâm đến chi tiết null của API template.

## 13. Checklist trước khi hoàn thành thao tác đọc

1. Đã dùng đúng kiểu ID tương ứng với entity chưa?
2. Đã truyền đúng class entity để mapping xác định keyspace chưa?
3. Nếu dùng template, đã xử lý kết quả null chưa?
4. Nếu cần Optional, đã dùng Optional.ofNullable() cho kết quả template chưa?
5. Nếu dùng repository, đã xử lý trực tiếp Optional mà repository trả về chưa?
6. Đã phân biệt Optional.empty() với exception do backend chưa?
7. Đã xác định rõ nghiệp vụ cần trả Optional hay ném exception chưa?
8. Đã kiểm thử cả ID tồn tại và ID không tồn tại chưa?
9. Đã tính đến khả năng dữ liệu thay đổi sau thời điểm đọc chưa?
10. Đã hiểu vòng đời dữ liệu của adapter đang dùng chưa?

Trong Spring Data KeyValue, findById là thao tác đọc theo ID trong keyspace của entity. KeyValueTemplate trả entity hoặc null, còn KeyValueRepository trả Optional. Khi chuyển kết quả template sang Optional.ofNullable và xử lý Optional theo đúng hợp đồng nghiệp vụ, ứng dụng tránh được lỗi null, giữ rõ trạng thái không tìm thấy và không che giấu các lỗi thực sự của adapter hoặc backend.
