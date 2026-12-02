# Cập nhật đối tượng bằng update và xử lý khóa chưa tồn tại

## Bối cảnh

Trong Spring Data KeyValue, `KeyValueTemplate` cung cấp API thao tác trực tiếp với entity thông qua `KeyValueOperations`. Khi tạo dữ liệu, ứng dụng thường dùng `insert`; khi thay đổi dữ liệu đã có, ứng dụng có thể dùng `update`. Tuy nhiên, cách xử lý khi key chưa tồn tại phụ thuộc vào ngữ nghĩa của adapter đang dùng.

Với `MapKeyValueAdapter`, thao tác ghi cuối cùng dựa trên `Map.put`. Theo ngữ nghĩa của Java Map, `put` thêm entry mới nếu key chưa có và thay thế value nếu key đã tồn tại. Vì vậy, khi dùng Map adapter, gọi `update` với một key chưa tồn tại có thể tạo entry mới. Nếu nghiệp vụ yêu cầu chỉ được cập nhật bản ghi đã tồn tại, service cần kiểm tra điều kiện đó và hiểu rõ giới hạn đồng thời của thao tác kiểm tra rồi cập nhật.

Module `SPRING_DATA_KEY_VALUE` thực hành entity, keyspace, `KeyValueTemplate`, repository và lưu trữ Map. Bài này dùng entity `Customer` để phân biệt `insert` với `update`, giải thích các overload của API và xây dựng cách xử lý khi khóa chưa tồn tại.

## 1. Entity và cấu hình template

Ví dụ sử dụng một entity khách hàng có ID tường minh:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("customers")
public class Customer {

    @Id
    private String id;

    private String fullName;
    private String email;

    protected Customer() {
    }

    public Customer(String id, String fullName, String email) {
        this.id = id;
        this.fullName = fullName;
        this.email = email;
    }

    public String getId() {
        return id;
    }

    public String getFullName() {
        return fullName;
    }

    public String getEmail() {
        return email;
    }

    public void setFullName(String fullName) {
        this.fullName = fullName;
    }

    public void setEmail(String email) {
        this.email = email;
    }
}
```

`@KeySpace("customers")` xác định namespace chứa khách hàng; `@Id` xác định key của từng entity. Template cần một adapter để giao tiếp với store:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.data.keyvalue.core.KeyValueTemplate;
import org.springframework.data.map.MapKeyValueAdapter;

@Configuration
class KeyValueConfiguration {

    @Bean
    KeyValueOperations keyValueOperations() {
        return new KeyValueTemplate(new MapKeyValueAdapter());
    }
}
```

Trong các ví dụ tiếp theo, service inject `KeyValueOperations`. Đây là interface được triển khai bởi `KeyValueTemplate`, nên service không phải phụ thuộc trực tiếp vào lớp template cụ thể.

## 2. Phân biệt insert và update

Hai thao tác có mục đích khác nhau:

| Thao tác | Mục đích | Hành vi với Map adapter |
| --- | --- | --- |
| `insert(id, entity)` | Thêm một entity với key chỉ định | Từ chối nếu key đã tồn tại; không ghi đè bản ghi cũ |
| `insert(entity)` | Thêm entity và để cơ chế ID của template cấp ID nếu cần | Thêm mới; ID được gán theo cấu hình generator khi phù hợp |
| `update(id, entity)` | Ghi entity tại key chỉ định | Ghi đè value nếu key tồn tại; với Map adapter, `put` cũng tạo entry nếu key chưa có |
| `update(entity)` | Cập nhật entity dựa trên ID trong entity | Dùng ID của entity làm key; với Map adapter, key thiếu vẫn có thể được tạo |

Ví dụ thêm mới:

```java
Customer customer = new Customer(
        "customer-42",
        "An Nguyen",
        "an@example.com");

operations.insert(customer.getId(), customer);
```

`insert` phù hợp khi ứng dụng muốn bảo đảm key chưa được sử dụng. Nếu key đã tồn tại, Spring Data KeyValue báo lỗi trùng key thay vì âm thầm thay thế value.

Ví dụ cập nhật:

```java
Customer customer = operations
        .findById("customer-42", Customer.class)
        .orElseThrow(() -> new IllegalArgumentException("Customer not found"));

customer.setEmail("an.new@example.com");
operations.update(customer);
```

Ở đây, service đọc entity, thay đổi thuộc tính và ghi lại entity bằng `update`. Với Map adapter, thao tác ghi đặt value mới tại key tương ứng.

## 3. Hai overload của update

`KeyValueOperations` cung cấp hai cách gọi:

```java
operations.update(customer);
operations.update("customer-42", customer);
```

`update(customer)` lấy ID từ entity thông qua metadata mapping. Dùng overload này khi object đã có ID đúng và ID đó là định danh mà service muốn cập nhật.

`update(id, customer)` nhận key tường minh. Hãy bảo đảm `id` đúng với ID nghiệp vụ của entity. Nếu truyền `id` khác với `customer.getId()`, dữ liệu có thể được ghi dưới key được truyền trong khi thuộc tính ID bên trong object lại thể hiện giá trị khác. Sự lệch này làm cho việc đọc, cập nhật hoặc xóa về sau khó dự đoán.

Với cả hai overload, ID và entity không được null. `update` không phải nơi cấp ID cho entity mới; nếu cần ID được sinh tự động, hãy dùng luồng `insert(entity)` và kiểm tra ID được gán trên object trả về.

## 4. Điều gì xảy ra khi key chưa tồn tại?

Tên phương thức `update` dễ khiến người đọc nghĩ rằng thao tác luôn yêu cầu bản ghi đã tồn tại. Cần tách hợp đồng ở tầng template khỏi hành vi cụ thể của adapter.

`KeyValueTemplate` giao việc ghi cho `KeyValueAdapter`. Với `MapKeyValueAdapter`, adapter ghi qua Map; API `put(id, item, keyspace)` thêm object tại key đã cho. Theo quy tắc `Map.put`:

- Nếu key đã có, value cũ được thay bằng value mới.
- Nếu key chưa có, một entry mới được tạo.
- Giá trị trả về của `Map.put` là value trước đó; nếu key chưa có thì kết quả là `null`.

Do đó, với Map adapter, `update(id, entity)` có hành vi gần với *upsert*: key có thì thay thế, key chưa có thì thêm. Không nên khái quát hành vi này cho mọi adapter. Adapter khác có thể có cách triển khai riêng, và ứng dụng cần kiểm tra tài liệu của backend đang sử dụng.

Ví dụ gọi update trực tiếp với ID mới:

```java
Customer customer = new Customer(
        "customer-99",
        "Binh Tran",
        "binh@example.com");

operations.update("customer-99", customer);
```

Với Map adapter, lời gọi này có thể tạo key `customer-99` dù trước đó chưa có bản ghi. Nếu yêu cầu nghiệp vụ là “không tìm thấy thì báo lỗi”, không gọi update trực tiếp mà không kiểm tra điều kiện đó.

## 5. Kiểm tra key trước khi cập nhật

API `findById` trả về `Optional`, vì vậy có thể dùng nó để phân biệt bản ghi có tồn tại hay không:

```java
import java.util.Optional;
import org.springframework.stereotype.Service;
import org.springframework.data.keyvalue.core.KeyValueOperations;

@Service
public class CustomerService {

    private final KeyValueOperations operations;

    public CustomerService(KeyValueOperations operations) {
        this.operations = operations;
    }

    public Customer updateEmail(String id, String newEmail) {
        Customer customer = operations.findById(id, Customer.class)
                .orElseThrow(() -> new CustomerNotFoundException(id));

        customer.setEmail(newEmail);
        return operations.update(customer);
    }
}
```

`CustomerNotFoundException` là exception do ứng dụng định nghĩa. Cách làm này thể hiện rõ chính sách: chỉ cập nhật khi service tìm được entity. Nếu key không tồn tại, service dừng trước khi gọi `update`.

Đối với API cập nhật nhiều trường, nên nhận một command/DTO chứa các trường được phép thay đổi, đọc entity hiện tại, áp dụng các thay đổi lên entity rồi ghi lại:

```java
public Customer updateCustomer(String id, UpdateCustomerCommand command) {
    Customer customer = operations.findById(id, Customer.class)
            .orElseThrow(() -> new CustomerNotFoundException(id));

    customer.setFullName(command.fullName());
    customer.setEmail(command.email());

    return operations.update(customer);
}
```

`UpdateCustomerCommand` là kiểu dữ liệu đầu vào của ứng dụng. Ví dụ này ghi lại toàn bộ entity sau khi thay đổi. Không nên tạo entity mới chỉ chứa một vài field rồi gọi `update` nếu không muốn các thuộc tính còn lại bị ghi thành `null` hoặc giá trị mặc định.

## 6. Update là thay thế value, không mặc định là patch

Trong Map adapter, value là đối tượng được lưu tại key. Khi gọi `update`, adapter ghi object được truyền vào. Vì vậy, cần phân biệt:

- **Thay thế entity:** tạo hoặc tải một object đầy đủ rồi ghi object đó tại key.
- **Patch một phần:** chỉ thay đổi một số thuộc tính, giữ nguyên những thuộc tính còn lại.

`KeyValueOperations.update` không nên được hiểu như một lệnh tự động merge từng field với value cũ. Nếu muốn cập nhật một phần, cách rõ ràng là đọc entity hiện tại, thay đổi đúng field và gọi update với entity hoàn chỉnh.

Ví dụ không nên dùng cho cập nhật email đơn lẻ:

```java
Customer partial = new Customer("customer-42", null, "new@example.com");
operations.update(partial);
```

Nếu object này thay thế value cũ, `fullName` có thể bị ghi thành `null`. Thay vào đó, đọc object hiện có và chỉ thay đổi email:

```java
Customer current = operations.findById("customer-42", Customer.class)
        .orElseThrow(() -> new CustomerNotFoundException("customer-42"));

current.setEmail("new@example.com");
operations.update(current);
```

Một số backend cung cấp API partial update riêng. Hãy sử dụng API đó khi cần cập nhật trường có chọn lọc và backend hỗ trợ; đừng suy ra tính năng patch từ phương thức `update` tổng quát.

## 7. Xử lý từng chính sách khi không tìm thấy key

Ứng dụng nên chọn hành vi dựa trên yêu cầu nghiệp vụ:

| Chính sách | Cách triển khai | Trường hợp sử dụng |
| --- | --- | --- |
| Báo không tìm thấy | `findById` rồi ném exception hoặc trả kết quả not found | API cập nhật entity bắt buộc phải tồn tại |
| Tạo mới nếu chưa có | Dùng `insert` khi chưa có, `update` khi đã có theo quy trình được kiểm soát | Nghiệp vụ cho phép create-or-update |
| Ghi đè bất kể trước đó có hay không | Gọi `update` trực tiếp với Map adapter | Dữ liệu dạng cache hoặc trạng thái có thể tái tạo |
| Bỏ qua nếu không tồn tại | Kiểm tra trước và trả kết quả không thay đổi | Thao tác best-effort hoặc đồng bộ dữ liệu tùy chọn |

Ví dụ service trả về `Optional` để caller quyết định:

```java
public Optional<Customer> tryUpdateEmail(String id, String email) {
    Optional<Customer> existing = operations.findById(id, Customer.class);

    if (existing.isEmpty()) {
        return Optional.empty();
    }

    Customer customer = existing.get();
    customer.setEmail(email);
    return Optional.of(operations.update(customer));
}
```

Trong REST API, controller có thể chuyển `Optional.empty()` thành HTTP 404. Với lệnh nội bộ, service có thể dùng exception miền nghiệp vụ hoặc kết quả kiểu `UpdateResult` để mô tả rõ trạng thái.

## 8. Phân biệt khóa chưa tồn tại và ID không hợp lệ

Hai trường hợp này khác nhau:

- **ID không hợp lệ:** ID là `null`, rỗng hoặc sai định dạng theo quy tắc của ứng dụng. Nên từ chối trước khi truy cập store.
- **ID hợp lệ nhưng chưa tồn tại:** ID có định dạng đúng, nhưng `findById` trả về `Optional.empty()`.

Ví dụ kiểm tra đầu vào:

```java
private void validateId(String id) {
    if (id == null || id.isBlank()) {
        throw new IllegalArgumentException("Customer ID is required");
    }
}
```

Không dùng một ID rỗng hoặc null để biểu diễn “chưa tìm thấy”. `KeyValueOperations` yêu cầu ID không null trong các thao tác theo key. Định dạng ID cụ thể như UUID, mã nghiệp vụ hoặc chuỗi có prefix cần được kiểm tra ở tầng service.

## 9. Vấn đề đồng thời khi kiểm tra rồi cập nhật

Đoạn mã sau thể hiện đúng chính sách về mặt logic:

```java
if (operations.findById(id, Customer.class).isEmpty()) {
    throw new CustomerNotFoundException(id);
}

operations.update(id, customer);
```

Nhưng đây là hai thao tác riêng biệt. Một thread khác có thể xóa key sau bước `findById` và trước khi `update` chạy. Với Map adapter, `update` có thể tạo lại entry vừa bị xóa. Đây là race condition giữa bước kiểm tra và bước ghi.

`ConcurrentHashMap` bảo vệ các thao tác trên cấu trúc Map theo hợp đồng của nó, nhưng không biến chuỗi “đọc rồi ghi” thành một thao tác nguyên tử. Nếu nghiệp vụ yêu cầu chắc chắn key vẫn tồn tại tại thời điểm ghi, cần một cơ chế đồng bộ bao trùm cả quy trình hoặc một adapter/backend cung cấp thao tác có điều kiện/atomic phù hợp.

Khóa `synchronized` trong một service chỉ điều phối các thread cùng dùng monitor trong một JVM. Nó không bảo vệ dữ liệu khi có nhiều instance ứng dụng, process khác hoặc client khác cùng truy cập backend. Với hệ thống nhiều instance, hãy dùng primitive nguyên tử, transaction hoặc cơ chế khóa do backend hỗ trợ; không dựa vào kiểm tra trước như một bảo đảm phân tán.

## 10. Xử lý lỗi và phản hồi từ service

Nên biểu diễn rõ các kết quả có thể xảy ra:

- Cập nhật thành công: trả entity sau cập nhật hoặc DTO phản hồi.
- Không tìm thấy: trả lỗi miền nghiệp vụ hoặc `Optional.empty()`.
- ID không hợp lệ: trả lỗi validation.
- Trùng key khi insert: chuyển lỗi duplicate thành phản hồi phù hợp, chẳng hạn HTTP 409.
- Lỗi adapter: chuyển thành lỗi hạ tầng, ghi log có ngữ cảnh và áp dụng chính sách retry chỉ khi thao tác an toàn.

Ví dụ controller có thể ánh xạ lỗi không tìm thấy thành HTTP 404:

```java
@PutMapping("/{id}/email")
public ResponseEntity<CustomerResponse> updateEmail(
        @PathVariable String id,
        @RequestBody UpdateEmailRequest request) {

    Customer updated = customerService.updateEmail(id, request.email());
    return ResponseEntity.ok(CustomerResponse.from(updated));
}
```

`CustomerNotFoundException` có thể được xử lý tập trung bằng `@ControllerAdvice`. Cách tổ chức này giúp service giữ quy tắc nghiệp vụ, còn controller tập trung vào HTTP.

## 11. Kiểm thử hành vi với key đã có và key còn thiếu

Kiểm thử nên xác nhận cả hai nhánh:

1. Khi key đã tồn tại, `update` thay value và lần đọc tiếp theo trả về dữ liệu mới.
2. Khi key chưa tồn tại, hành vi của Map adapter được xác nhận là tạo entry khi gọi `update` trực tiếp.
3. Service áp dụng chính sách strict update phải trả not found trước khi ghi nếu không tìm thấy entity.
4. `insert` với key đã tồn tại phải báo duplicate thay vì ghi đè.
5. Khi cập nhật một field, các field khác vẫn được giữ nguyên vì service sửa entity hiện có.

Ví dụ kiểm thử cho Map adapter và template đã được Spring cấu hình:

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.data.keyvalue.core.KeyValueOperations;

@SpringBootTest
class CustomerUpdateTest {

    @Autowired
    private KeyValueOperations operations;

    @Test
    void updateCreatesEntryWhenMapKeyDoesNotExist() {
        Customer customer = new Customer(
                "customer-99", "Binh Tran", "binh@example.com");

        operations.update(customer);

        assertThat(operations.findById("customer-99", Customer.class))
                .contains(customer);
    }
}
```

Test này minh họa hành vi của Map adapter. Trong bộ test thực tế, cần dùng ID riêng, cô lập dữ liệu giữa các test và xác nhận cấu hình đang dùng đúng `MapKeyValueAdapter`. Không dùng kết quả này để khẳng định adapter khác cũng có cùng hành vi.

## 12. Quy trình lựa chọn thao tác

Khi xây dựng service, có thể áp dụng quy tắc sau:

```mermaid
flowchart TD
    A[Nhận entity và ID] --> B{ID hợp lệ?}
    B -->|Không| C[Từ chối validation]
    B -->|Có| D{Mục đích là tạo mới?}
    D -->|Có| E[insert]
    E --> F{Key đã tồn tại?}
    F -->|Có| G[Xử lý duplicate]
    F -->|Không| H[Hoàn tất tạo mới]
    D -->|Không, cập nhật| I[findById]
    I --> J{Có entity?}
    J -->|Không| K[Not found hoặc chính sách create]
    J -->|Có| L[Thay đổi entity hiện có]
    L --> M[update]
    M --> N[Trả entity đã cập nhật]
```

Sơ đồ thể hiện chính sách strict update phổ biến. Nếu nghiệp vụ muốn upsert, hãy mô tả rõ điều đó trong tên phương thức service, chẳng hạn `saveOrUpdate`, để caller hiểu key chưa tồn tại sẽ tạo bản ghi mới.

## Kết luận

`insert` và `update` thể hiện hai ý định khác nhau: thêm mới và ghi thay đổi. `insert` của Spring Data KeyValue kiểm tra key trùng và báo lỗi; `update` chuyển object tới adapter để ghi. Với Map adapter, thao tác ghi dựa trên `Map.put`, nên key chưa tồn tại sẽ được tạo mới. Đây là lý do không nên dựa vào tên `update` để giả định thao tác chỉ sửa bản ghi đã có.

Nếu nghiệp vụ yêu cầu strict update, hãy tìm entity bằng `findById`, xử lý trường hợp `Optional.empty()`, sửa object hiện có rồi gọi `update`. Cách kiểm tra này vẫn có khoảng thời gian race giữa đọc và ghi; khi tính đúng đắn phụ thuộc vào việc key không bị thay đổi đồng thời, cần cơ chế atomic/transaction/lock phù hợp với adapter và phạm vi triển khai. Với backend khác, luôn xác minh semantics của adapter trước khi dựa vào hành vi khi key chưa tồn tại.

## Tài liệu tham khảo

- [Spring Data KeyValue — Template API](https://docs.spring.io/spring-data/keyvalue/reference/keyvalue/template.html)
- [KeyValueOperations API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/KeyValueOperations.html)
- [KeyValueAdapter API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/KeyValueAdapter.html)
- [MapKeyValueAdapter API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/map/MapKeyValueAdapter.html)
