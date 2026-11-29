# Thao tác nhiều đối tượng bằng saveAll và các phương thức xóa tập hợp

## Bối cảnh

Repository của Spring Data KeyValue cung cấp các phương thức làm việc với một entity và với một tập hợp entity. Khi cần ghi nhiều đối tượng, `saveAll` giúp gọi thao tác lưu theo một API thống nhất. Khi cần xóa nhiều dữ liệu, repository cung cấp `deleteAll(entities)`, `deleteAllById(ids)` và `deleteAll()`.

Các phương thức này giúp mã nghiệp vụ gọn hơn, nhưng không nên hiểu tên gọi “all” là một giao dịch nguyên tử hoặc một lệnh bulk được backend tối ưu. Với Map repositories, dữ liệu được lưu trong Map của tiến trình; thao tác trên một tập hợp vẫn phụ thuộc vào cách repository và adapter xử lý từng phần tử. Nếu một phần tử lỗi giữa chừng, ứng dụng không được mặc định rằng mọi thay đổi trước đó đã được rollback.

Module `SPRING_DATA_KEY_VALUE` thực hành entity, keyspace, `KeyValueTemplate`, repository và Map adapter. Bài này sử dụng `Customer` để trình bày cách lưu và xóa theo tập hợp, lựa chọn đúng phương thức, xử lý ID trùng hoặc không tồn tại và kiểm soát tác động của thao tác xóa.

## 1. Repository mẫu

Giả sử ứng dụng lưu khách hàng trong keyspace `customers`:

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
}
```

Repository kế thừa `CrudRepository`:

```java
import org.springframework.data.repository.CrudRepository;

public interface CustomerRepository
        extends CrudRepository<Customer, String> {
}
```

Tham số kiểu thứ nhất là entity `Customer`; kiểu thứ hai là ID `String`. Spring Data cung cấp các phương thức CRUD, bao gồm `saveAll`, `findAllById`, `deleteAll`, `deleteAll(Iterable)` và `deleteAllById(Iterable)` trong các phiên bản Spring Data Commons hỗ trợ API này.

## 2. Lưu nhiều entity bằng saveAll

`saveAll(Iterable<S> entities)` nhận một `Iterable` entity và trả về `Iterable` chứa các entity đã lưu:

```java
List<Customer> customers = List.of(
        new Customer("customer-42", "An Nguyen", "an@example.com"),
        new Customer("customer-43", "Binh Tran", "binh@example.com"),
        new Customer("customer-44", "Chi Le", "chi@example.com")
);

Iterable<Customer> saved = customerRepository.saveAll(customers);
```

Có thể duyệt kết quả trả về:

```java
for (Customer customer : saved) {
    System.out.println(customer.getId());
}
```

Nên sử dụng các entity được trả về cho các bước tiếp theo. Spring Data không yêu cầu mọi implementation phải trả lại đúng cùng object instance mà caller đã truyền vào; quá trình lưu có thể tạo hoặc trả về một instance đã thay đổi, chẳng hạn khi ID được gán bởi cơ chế mapping.

### saveAll không phải một transaction

`saveAll` là API lưu nhiều entity, nhưng hợp đồng repository không tự bảo đảm toàn bộ tập hợp được ghi như một thao tác nguyên tử. Với Map adapter, các value được ghi vào cấu trúc Map trong bộ nhớ. Ứng dụng không nên giả định có rollback cho toàn bộ tập hợp nếu một phần tử gây lỗi.

Ví dụ, nếu ba entity được xử lý lần lượt và thao tác thứ ba thất bại, hai thao tác đầu có thể đã hoàn tất. Khi cần tính nguyên tử cho cả lô, phải sử dụng backend và cơ chế transaction thực sự hỗ trợ yêu cầu đó; Map adapter trong bộ nhớ không tự cung cấp transaction nhiều entity.

### saveAll kế thừa ngữ nghĩa của save

`saveAll` áp dụng ngữ nghĩa lưu của repository cho từng entity. Tùy mapping và trạng thái ID, thao tác lưu có thể dẫn tới insert hoặc update. Vì vậy:

- Không xem `saveAll` là API insert-only.
- Không dùng `saveAll` để phát hiện mọi ID trùng trong dữ liệu đầu vào.
- Nếu cùng một ID xuất hiện nhiều lần, kết quả phụ thuộc thứ tự xử lý và semantics lưu của adapter. Với Map adapter, lần ghi sau có thể thay thế value được ghi trước.
- Nếu nghiệp vụ yêu cầu từ chối ID trùng trong cùng batch, hãy kiểm tra và loại trùng trước khi gọi repository.

Ví dụ kiểm tra ID trùng trước khi lưu:

```java
import java.util.HashSet;
import java.util.List;
import java.util.Set;

public void validateUniqueIds(List<Customer> customers) {
    Set<String> ids = new HashSet<>();

    for (Customer customer : customers) {
        if (customer.getId() == null || customer.getId().isBlank()) {
            throw new IllegalArgumentException("Customer ID is required");
        }

        if (!ids.add(customer.getId())) {
            throw new IllegalArgumentException(
                    "Duplicate customer ID: " + customer.getId());
        }
    }
}
```

Đây là kiểm tra trùng trong danh sách đầu vào. Nếu cần bảo đảm ID chưa tồn tại trong store, còn phải kiểm tra dữ liệu đã lưu hoặc dùng thao tác insert có ngữ nghĩa từ chối key trùng. Kiểm tra trước và ghi sau vẫn có thể gặp race condition khi nhiều thread cùng ghi.

## 3. Đọc lại tập hợp theo ID

Sau khi lưu hoặc trước khi xóa, có thể dùng `findAllById` để lấy các entity theo danh sách ID:

```java
List<String> ids = List.of("customer-42", "customer-43", "customer-99");

Iterable<Customer> found = customerRepository.findAllById(ids);
```

Không nên giả định kết quả chứa placeholder cho ID không tồn tại. Những ID không tìm thấy thường không xuất hiện trong kết quả. Cũng không nên dựa vào thứ tự kết quả trùng với thứ tự ID đầu vào, trừ khi implementation đang dùng có cam kết rõ ràng. Nếu cần giữ thứ tự, hãy tự lập chỉ mục kết quả theo ID hoặc dựng lại thứ tự theo danh sách yêu cầu.

## 4. Xóa theo danh sách entity bằng deleteAll(entities)

`deleteAll(Iterable<? extends T> entities)` nhận các entity đã có và xóa chúng:

```java
List<Customer> customersToDelete = List.of(customerA, customerB);

customerRepository.deleteAll(customersToDelete);
```

Cách này phù hợp khi ứng dụng đã tải các entity và muốn xóa đúng những đối tượng đó. Repository sử dụng định danh của từng entity để xác định bản ghi cần xóa. Vì vậy, entity truyền vào phải có ID hợp lệ; không nên truyền object mới chưa được lưu hoặc object không có ID.

`deleteAll(entities)` chỉ xử lý các entity trong iterable được truyền vào. Nó không có nghĩa là xóa toàn bộ keyspace. Nếu iterable rỗng, không có entity nào để xóa.

## 5. Xóa theo ID bằng deleteAllById

Nếu chỉ có danh sách định danh, không cần tải toàn bộ entity trước khi xóa. Có thể gọi `deleteAllById`:

```java
List<String> idsToDelete = List.of(
        "customer-42",
        "customer-43",
        "customer-44"
);

customerRepository.deleteAllById(idsToDelete);
```

Đây là lựa chọn phù hợp khi request hoặc tác vụ nền chỉ biết ID. Với Map adapter, mỗi ID xác định một key trong keyspace của `Customer`; adapter xóa value tại key tương ứng.

Theo hợp đồng `CrudRepository`, nếu entity theo ID không tồn tại trong store thì `deleteById` được bỏ qua một cách im lặng. Vì vậy, xóa một ID đã bị xóa trước đó thường là thao tác idempotent ở góc độ kết quả cuối: sau thao tác, key vẫn không tồn tại. Nếu ứng dụng cần báo chính xác ID nào đã tồn tại và bị xóa, cần đọc hoặc kiểm tra trạng thái trước/sau bằng một quy trình riêng.

Nếu danh sách chứa ID trùng, việc xóa lặp lại thường không thay đổi kết quả sau lần đầu. Tuy vậy, nên loại ID trùng để giảm thao tác và làm rõ số lượng bản ghi mà caller yêu cầu xóa.

## 6. Phân biệt ba cách xóa

`CrudRepository` cung cấp các cách xóa có phạm vi khác nhau:

| Phương thức | Đầu vào | Phạm vi xóa | Khi nên dùng |
| --- | --- | --- | --- |
| `deleteAll(entities)` | Iterable entity | Các entity có trong iterable | Đã có entity và muốn xóa đúng tập hợp đó |
| `deleteAllById(ids)` | Iterable ID | Các key tương ứng với ID trong iterable | Chỉ có danh sách ID, không cần tải entity |
| `deleteAll()` | Không có tham số | Tất cả entity thuộc repository/keyspace của kiểu miền | Dọn toàn bộ dữ liệu của loại entity trong môi trường có kiểm soát |

Ví dụ:

```java
customerRepository.deleteAll(List.of(customerA, customerB));

customerRepository.deleteAllById(List.of("customer-42", "customer-43"));

customerRepository.deleteAll();
```

Lệnh cuối có phạm vi rộng nhất: nó xóa toàn bộ dữ liệu mà `CustomerRepository` quản lý. Với Map repositories, điều đó tương ứng keyspace của entity `Customer`, không phải mọi keyspace trong toàn bộ adapter. Dù vậy, cần xem đây là thao tác phá hủy dữ liệu và chỉ gọi khi phạm vi đã được xác nhận.

## 7. Ví dụ service xử lý batch

Nên đặt validation và chính sách nghiệp vụ trong service thay vì để controller gọi repository tùy ý:

```java
import java.util.ArrayList;
import java.util.List;
import org.springframework.stereotype.Service;

@Service
public class CustomerBatchService {

    private final CustomerRepository customers;

    public CustomerBatchService(CustomerRepository customers) {
        this.customers = customers;
    }

    public List<Customer> saveBatch(List<Customer> input) {
        validateUniqueIds(input);

        List<Customer> saved = new ArrayList<>();
        customers.saveAll(input).forEach(saved::add);
        return saved;
    }

    public void deleteByIds(List<String> ids) {
        if (ids == null || ids.isEmpty()) {
            return;
        }

        List<String> distinctIds = ids.stream()
                .filter(id -> id != null && !id.isBlank())
                .distinct()
                .toList();

        customers.deleteAllById(distinctIds);
    }

    private void validateUniqueIds(List<Customer> input) {
        if (input == null) {
            throw new IllegalArgumentException("Customers are required");
        }

        java.util.Set<String> ids = new java.util.HashSet<>();
        for (Customer customer : input) {
            if (customer == null || customer.getId() == null
                    || customer.getId().isBlank()) {
                throw new IllegalArgumentException("Every customer needs an ID");
            }
            if (!ids.add(customer.getId())) {
                throw new IllegalArgumentException("Duplicate customer ID");
            }
        }
    }
}
```

Ví dụ dùng `Stream.toList()` nên cần Java 16 trở lên. Nếu project dùng Java 8 hoặc 11, thay bằng `collect(Collectors.toList())`. Service cũng có thể chọn chính sách khác cho ID không hợp lệ: từ chối toàn bộ request, trả danh sách lỗi theo từng phần tử hoặc lọc các ID không hợp lệ. Điều quan trọng là hợp đồng API phải rõ ràng.

## 8. Xử lý batch lớn

`saveAll` và các phương thức xóa nhận `Iterable`, nhưng điều đó không bảo đảm implementation sẽ xử lý dữ liệu theo kiểu streaming với bộ nhớ không đổi. Map adapter còn giữ toàn bộ value trong heap, nên tổng dung lượng dữ liệu vẫn tăng theo số entity được lưu.

Với batch lớn, cân nhắc:

- Chia đầu vào thành các lô có kích thước giới hạn.
- Validate từng lô trước khi ghi.
- Ghi nhận số phần tử thành công và lỗi để có thể tiếp tục hoặc đối soát.
- Không giữ đồng thời nhiều bản sao của toàn bộ batch nếu không cần thiết.
- Đo heap và thời gian xử lý với kích thước dữ liệu gần thực tế.

Ví dụ chia danh sách thành các lô:

```java
int batchSize = 500;

for (int start = 0; start < customers.size(); start += batchSize) {
    int end = Math.min(start + batchSize, customers.size());
    List<Customer> batch = customers.subList(start, end);
    customerRepository.saveAll(batch);
}
```

Đây là cách giới hạn số phần tử truyền trong mỗi lời gọi. Nó không tạo transaction giữa các lô và cũng không làm Map adapter lưu dữ liệu ra đĩa. Nếu một lô thất bại, các lô trước đó có thể đã được ghi thành công.

## 9. Lỗi giữa chừng và khả năng phục hồi

Khi một thao tác tập hợp gồm nhiều lần đọc/ghi hoặc xóa, lỗi có thể xảy ra sau khi một phần tử đã được xử lý. Ứng dụng nên xác định cách phục hồi:

1. Xác định batch có thể chạy lại an toàn hay không.
2. Ghi nhận ID của các phần tử đã xử lý nếu cần báo cáo tiến độ.
3. Dùng ID ổn định để tránh tạo dữ liệu trùng khi retry.
4. Đọc lại trạng thái sau lỗi trước khi quyết định chạy lại toàn bộ batch.
5. Nếu cần all-or-nothing, chọn backend có transaction và triển khai ranh giới transaction phù hợp.

Với Map adapter, không có transaction nhiều entity tự động. Retry một lệnh `saveAll` có thể ghi đè các key đã ghi ở lần trước; retry một lệnh xóa thường tiếp tục loại bỏ key còn tồn tại. Hãy thiết kế retry dựa trên semantics đó và không giả định rollback.

## 10. Đồng thời và xung đột dữ liệu

Map mặc định có thể dùng `ConcurrentHashMap`, nhưng khả năng thread-safe của Map không làm cho batch trở thành một thao tác nguyên tử. Hai batch cùng ghi một ID có thể thay thế value của nhau; batch xóa có thể chạy xen kẽ với batch ghi.

Nếu cùng một ID được cập nhật bởi nhiều request, kết quả có thể phụ thuộc thứ tự thao tác hoàn tất. Cần cân nhắc:

- Quy định một thành phần sở hữu quyền ghi cho từng loại dữ liệu.
- Dùng version hoặc optimistic locking nếu backend và mô hình hỗ trợ.
- Dùng primitive atomic/transaction của backend khi cần cập nhật có điều kiện.
- Tránh dựa vào `synchronized` trong một JVM nếu ứng dụng chạy nhiều instance.

Các bảo đảm này phải được kiểm tra trên adapter thực tế. Map adapter là store trong bộ nhớ của tiến trình, không cung cấp cơ chế đồng bộ phân tán.

## 11. Xóa an toàn và giới hạn phạm vi

`deleteAll()` rất dễ dùng nhầm vì không nhận tham số. Trước khi gọi, hãy xác nhận:

- Repository đang quản lý đúng kiểu entity cần dọn.
- Keyspace được resolver hoặc `@KeySpace` xác định đúng.
- Môi trường hiện tại là test/demo hay môi trường có dữ liệu cần giữ.
- Caller có quyền thực hiện thao tác xóa toàn bộ hay không.
- Có cần sao lưu hoặc xuất dữ liệu trước khi xóa không.

Với REST API, không nên tạo endpoint công khai gọi thẳng `deleteAll()` mà thiếu xác thực, phân quyền và kiểm soát môi trường. Nếu chỉ cần xóa một tập hợp, nhận danh sách ID đã được kiểm tra và dùng `deleteAllById`.

Ví dụ controller cho thao tác xóa theo ID:

```java
@DeleteMapping("/batch")
public ResponseEntity<Void> deleteCustomers(@RequestBody List<String> ids) {
    customerBatchService.deleteByIds(ids);
    return ResponseEntity.noContent().build();
}
```

Controller cần giới hạn số ID mỗi request, kiểm tra quyền trên tập hợp ID và trả lỗi phù hợp khi payload không hợp lệ. Không nên cho client truyền tên keyspace tùy ý; repository đã xác định loại entity mà endpoint quản lý.

## 12. Kiểm thử saveAll và deleteAll

Một bộ kiểm thử repository nên bao gồm:

| Trường hợp | Điều cần xác nhận |
| --- | --- |
| `saveAll` với danh sách hợp lệ | Tất cả entity có thể được đọc lại bằng ID |
| `saveAll` với entity đã có ID | Hành vi insert/update đúng với semantics của repository và adapter |
| Batch có ID trùng | Validation từ chối hoặc chính sách xử lý trùng được thực thi rõ ràng |
| `deleteAll(entities)` | Chỉ entity được truyền vào bị xóa |
| `deleteAllById(ids)` | Chỉ key thuộc các ID được chỉ định bị xóa |
| Xóa ID không tồn tại | Hành vi idempotent theo hợp đồng repository được xác nhận |
| `deleteAll()` | Toàn bộ entity trong repository/keyspace tương ứng bị xóa |
| Iterable rỗng | Không phát sinh thay đổi dữ liệu |

Ví dụ kiểm thử tích hợp:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.List;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class CustomerRepositoryBatchTest {

    @Autowired
    private CustomerRepository customers;

    @Test
    void savesAndDeletesSelectedCustomers() {
        List<Customer> input = List.of(
                new Customer("batch-1", "An", "an@example.com"),
                new Customer("batch-2", "Binh", "binh@example.com")
        );

        customers.saveAll(input);
        assertThat(customers.findAllById(List.of("batch-1", "batch-2")))
                .hasSize(2);

        customers.deleteAllById(List.of("batch-1"));

        assertThat(customers.findById("batch-1")).isEmpty();
        assertThat(customers.findById("batch-2")).isPresent();
    }
}
```

Test dùng ID có prefix riêng để tránh xung đột với dữ liệu của test khác. Trong project thực tế, nên dọn dữ liệu sau test hoặc tạo context/store riêng cho từng test. Không để thứ tự chạy test quyết định kết quả.

## 13. Luồng lựa chọn API

```mermaid
flowchart TD
    A[Thao tác với nhiều Customer] --> B{Cần lưu?}
    B -->|Có| C[Validate ID và duplicate]
    C --> D[saveAll]
    D --> E[Đọc kết quả Iterable đã lưu]
    B -->|Không, cần xóa| F{Có entity hay chỉ có ID?}
    F -->|Có entity| G[deleteAll entities]
    F -->|Chỉ có ID| H[deleteAllById ids]
    F -->|Xóa toàn bộ keyspace| I[deleteAll]
```

Chọn phương thức theo dữ liệu caller đang có và phạm vi xóa mong muốn. Nếu mục tiêu chỉ là xóa một tập hợp định danh, `deleteAllById` thường tránh được việc tải entity không cần thiết. Nếu mục tiêu là xóa toàn bộ loại entity, chỉ dùng `deleteAll()` khi đã xác nhận đúng repository và môi trường.

## Kết luận

`saveAll` giúp lưu một tập hợp entity qua repository và trả về các entity đã lưu. Các phương thức `deleteAll(entities)`, `deleteAllById(ids)` và `deleteAll()` có phạm vi khác nhau: xóa các entity đã chỉ định, xóa theo danh sách key hoặc xóa toàn bộ dữ liệu do repository quản lý.

Với Spring Data KeyValue dùng Map adapter, các API tập hợp không tự cung cấp transaction nguyên tử, rollback toàn batch hay lưu trữ bền vững. Hãy kiểm tra ID trùng, sử dụng kết quả trả về của `saveAll`, chọn đúng phạm vi xóa, chia lô khi dữ liệu lớn và thiết kế xử lý lỗi giữa chừng. Đặc biệt, `deleteAll()` cần được kiểm soát như một thao tác xóa toàn bộ keyspace của entity.

## Tài liệu tham khảo

- [Spring Data Commons — CrudRepository API](https://docs.spring.io/spring-data/commons/reference/api/java/org/springframework/data/repository/CrudRepository.html)
- [Spring Data KeyValue — Repository support](https://docs.spring.io/spring-data/keyvalue/reference/keyvalue/repositories.html)
- [Spring Data KeyValue — Map Repositories](https://docs.spring.io/spring-data/keyvalue/reference/keyvalue/repository/map-repositories.html)
