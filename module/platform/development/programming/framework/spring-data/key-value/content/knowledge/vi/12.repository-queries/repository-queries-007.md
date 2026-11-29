# Xử lý truy vấn mong đợi một kết quả nhưng trả về nhiều đối tượng

Trong Spring Data KeyValue, kiểu trả về của phương thức repository thể hiện số lượng kết quả mà ứng dụng chấp nhận. Nếu phương thức trả về một entity `Customer` hoặc `Optional<Customer>`, Spring Data hiểu rằng truy vấn phải trả về tối đa một entity. Khi không có kết quả, phương thức trả `null` hoặc `Optional.empty()`; khi có nhiều hơn một kết quả, Spring Data ném `IncorrectResultSizeDataAccessException`.

Lỗi này thường xuất hiện khi điều kiện truy vấn không đủ cụ thể, dữ liệu đã có bản ghi trùng, hoặc kiểu trả về không phù hợp với số lượng kết quả thực tế. Cách xử lý phụ thuộc vào ý nghĩa nghiệp vụ: nếu nhiều kết quả đều hợp lệ, đổi sang `List` hoặc kiểu tập hợp; nếu nghiệp vụ yêu cầu duy nhất, sửa dữ liệu và bảo vệ quy tắc duy nhất khi ghi; nếu chỉ cần chọn một kết quả theo tiêu chí rõ ràng, dùng `First`/`Top` kết hợp sắp xếp ổn định.

## 1. Vì sao truy vấn một kết quả có thể thất bại?

Giả sử repository có phương thức:

```java
Optional<Customer> findByEmail(String email);
```

Phương thức này thể hiện kỳ vọng rằng một địa chỉ email khớp với tối đa một khách hàng. Nhưng dữ liệu trong store có thể chứa hai entity khác ID cùng email:

| ID | Email | Tên hiển thị |
| --- | --- | --- |
| `customer-101` | `an@example.test` | An Nguyen |
| `customer-205` | `an@example.test` | An N. |

Khi gọi:

```java
Optional<Customer> customer =
        customerRepository.findByEmail("an@example.test");
```

Spring Data không tự chọn một entity bất kỳ. Truy vấn trả về nhiều kết quả trong khi chữ ký phương thức chỉ cho phép tối đa một kết quả, vì vậy lời gọi phát sinh `IncorrectResultSizeDataAccessException`.

Đây là lỗi cardinality (số lượng kết quả), không phải lỗi cú pháp tên phương thức hay lỗi chuyển đổi `Optional`. Nó cho biết hợp đồng giữa truy vấn và dữ liệu không khớp.

## 2. Hiểu quy tắc theo kiểu trả về

Spring Data dùng kiểu trả về để quyết định cách chuyển đổi tập kết quả:

| Kiểu trả về | Không có kết quả | Một kết quả | Nhiều kết quả |
| --- | --- | --- | --- |
| `Customer` | `null` | Trả entity | Ném `IncorrectResultSizeDataAccessException` |
| `Optional<Customer>` | `Optional.empty()` | `Optional.of(customer)` | Ném `IncorrectResultSizeDataAccessException` |
| `List<Customer>` | Danh sách rỗng | Danh sách một phần tử | Danh sách chứa tất cả kết quả |
| `Collection<Customer>` / `Iterable<Customer>` | Tập rỗng | Tập một phần tử | Tập chứa tất cả kết quả |

`Optional<T>` có nghĩa là “không có hoặc có một kết quả”, không có nghĩa là “hãy lấy một kết quả đầu tiên nếu có nhiều”. Việc đổi `Customer` thành `Optional<Customer>` chỉ giúp biểu diễn trường hợp không tìm thấy dữ liệu an toàn hơn; nó không giải quyết trường hợp truy vấn khớp nhiều entity.

## 3. Tạo ví dụ repository có nguy cơ trả nhiều kết quả

Entity khách hàng được lưu trong keyspace `customers`:

```java
import java.time.Instant;

import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("customers")
public class Customer {

    @Id
    private String id;

    private String email;
    private String displayName;
    private String tenantId;
    private String externalCustomerCode;
    private Instant updatedAt;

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

    public String getTenantId() {
        return tenantId;
    }

    public String getExternalCustomerCode() {
        return externalCustomerCode;
    }

    public Instant getUpdatedAt() {
        return updatedAt;
    }

    public void setTenantId(String tenantId) {
        this.tenantId = tenantId;
    }

    public void setExternalCustomerCode(String externalCustomerCode) {
        this.externalCustomerCode = externalCustomerCode;
    }

    public void setUpdatedAt(Instant updatedAt) {
        this.updatedAt = updatedAt;
    }
}
```

Repository ban đầu khai báo một kết quả:

```java
import java.util.List;
import java.util.Optional;

import org.springframework.data.repository.CrudRepository;

public interface CustomerRepository extends CrudRepository<Customer, String> {

    Optional<Customer> findByEmail(String email);
    List<Customer> findAllByEmail(String email);
    Optional<Customer> findByTenantIdAndEmail(String tenantId, String email);
    Optional<Customer> findByExternalCustomerCode(String externalCustomerCode);
    Optional<Customer> findFirstByEmailOrderByUpdatedAtDescIdDesc(String email);
}
```

ID là duy nhất trong keyspace theo cách adapter lưu entry, nhưng `email` chỉ là thuộc tính thông thường. Hai entity có thể có ID khác nhau và cùng email nếu ứng dụng không kiểm soát quy tắc nghiệp vụ này. Vì vậy, truy vấn theo email có thể trả về nhiều kết quả.

## 4. Cách 1: Đổi sang kiểu tập hợp khi nhiều kết quả là hợp lệ

Nếu nghiệp vụ cho phép nhiều khách hàng dùng chung một giá trị tìm kiếm, hoặc truy vấn vốn được thiết kế để tìm nhiều entity, hãy đổi kiểu trả về sang `List<Customer>`:

```java
import java.util.List;

import org.springframework.data.repository.CrudRepository;

public interface CustomerRepository extends CrudRepository<Customer, String> {

    List<Customer> findAllByEmail(String email);
}
```

Khi đó, lời gọi trả về toàn bộ khách hàng có email tương ứng:

```java
List<Customer> matches =
        customerRepository.findAllByEmail("an@example.test");

if (matches.isEmpty()) {
    // Không có khách hàng nào khớp.
} else if (matches.size() == 1) {
    // Có đúng một khách hàng.
} else {
    // Có nhiều khách hàng; xử lý theo quy tắc nghiệp vụ.
}
```

`List` phù hợp khi cần xử lý mọi kết quả, ví dụ hiển thị danh sách, hợp nhất dữ liệu trùng hoặc chạy quy trình kiểm tra chất lượng dữ liệu. Có thể dùng `Collection`, `Iterable`, `Set` hoặc `Streamable` tùy nhu cầu và khả năng của store. Với `List`, thứ tự chỉ có ý nghĩa khi truy vấn có chỉ định sort.

Không đổi sang `List` chỉ để che giấu lỗi dữ liệu nếu email phải duy nhất theo nghiệp vụ. Khi đó, danh sách nhiều phần tử là tín hiệu cần được xử lý như một vi phạm quy tắc dữ liệu.

## 5. Cách 2: Thu hẹp điều kiện để truy vấn thực sự duy nhất

Nếu phương thức cần một entity duy nhất, hãy kiểm tra xem predicate có đủ điều kiện phân biệt bản ghi hay không. Ví dụ, email có thể không duy nhất trong toàn bộ dữ liệu nhưng duy nhất trong từng tenant:

```java
Optional<Customer> findByTenantIdAndEmail(String tenantId, String email);
```

Hoặc nếu nghiệp vụ có mã khách hàng bất biến và duy nhất, hãy tra cứu bằng mã đó:

```java
Optional<Customer> findByExternalCustomerCode(String externalCustomerCode);
```

Truy vấn theo ID nên dùng phương thức có sẵn `findById(id)`, vì ID là định danh mà repository quản lý. Cần lưu ý `findById` là phương thức dành riêng của `CrudRepository` và nhắm tới property được đánh dấu `@Id`; nó không phải derived query cho một property tình cờ có tên `id`.

Việc thêm điều kiện chỉ đúng khi điều kiện đó phản ánh quy tắc nghiệp vụ. Không nên thêm một điều kiện ngẫu nhiên như trạng thái hiện tại chỉ để làm số kết quả giảm xuống một, nếu ứng dụng không có lý do nghiệp vụ cho lựa chọn đó.

## 6. Cách 3: Dùng `First` hoặc `Top` khi thật sự muốn chọn một entity

Có những trường hợp nhiều kết quả đều hợp lệ nhưng nghiệp vụ chỉ cần một kết quả được chọn theo thứ tự cụ thể. Ví dụ, lấy khách hàng được cập nhật gần nhất trong nhóm có cùng email:

```java
import java.util.Optional;

public interface CustomerRepository extends CrudRepository<Customer, String> {

    Optional<Customer> findFirstByEmailOrderByUpdatedAtDescIdDesc(String email);
}
```

`First` giới hạn số kết quả tối đa là một. `Top` có ý nghĩa tương đương:

```java
Optional<Customer> findTopByEmailOrderByUpdatedAtDescIdDesc(String email);
```

Có thể thêm con số nếu muốn lấy nhiều hơn một kết quả:

```java
List<Customer> findTop5ByEmailOrderByUpdatedAtDescIdDesc(String email);
```

Spring Data KeyValue hỗ trợ các từ khóa `First` và `Top` trong query method derivation. Nếu không ghi số, giới hạn mặc định là một. Có thể kết hợp `Optional` với truy vấn giới hạn một kết quả.

Trong ví dụ, `updatedAt` sắp xếp khách hàng mới cập nhật lên trước. `id` là tiêu chí phụ để xác định thứ tự khi nhiều entity có cùng thời điểm cập nhật. Nếu chỉ sắp xếp theo một thuộc tính có thể trùng, kết quả được chọn có thể không ổn định khi các entity có cùng giá trị thuộc tính đó.

`First`/`Top` thể hiện ý định chọn một phần tử từ tập kết quả. Nó không sửa dữ liệu trùng và không chứng minh thuộc tính tìm kiếm là duy nhất. Chỉ dùng khi việc chọn một kết quả theo sort là đúng với nghiệp vụ, chẳng hạn “phiên hoạt động mới nhất” hoặc “bản cập nhật mới nhất”.

## 7. Sắp xếp trước khi giới hạn kết quả

Khi giới hạn kết quả xuống một entity, thứ tự cần được định nghĩa rõ. Nếu không có sort, ứng dụng đang phụ thuộc vào thứ tự mà adapter/query engine trả về. Với Map adapter, không nên xem thứ tự duyệt Map là thứ tự nghiệp vụ được bảo đảm.

Ví dụ, repository có thể định nghĩa thứ tự tĩnh ngay trong tên phương thức:

```java
Optional<Customer> findFirstByStatusOrderByUpdatedAtDescIdDesc(String status);
```

Hoặc nhận `Sort` để sắp xếp động nếu phương thức và adapter hỗ trợ:

```java
List<Customer> findByEmail(String email, Sort sort);
```

Sau đó service chọn phần tử đầu từ danh sách đã sắp xếp:

```java
Optional<Customer> findMostRecentlyUpdatedByEmail(String email) {
    return customerRepository.findByEmail(
                    email,
                    Sort.by(
                            Sort.Order.desc("updatedAt"),
                            Sort.Order.desc("id")
                    )
            )
            .stream()
            .findFirst();
}
```

Phương thức `findFirstBy...OrderBy...` thường biểu đạt ý định trực tiếp hơn vì giới hạn được đưa vào query method. Dù dùng cách nào, hãy chọn tiêu chí sắp xếp phản ánh quyết định nghiệp vụ và có tie-breaker ổn định.

## 8. Xác định nguồn gốc dữ liệu trùng

Nếu nghiệp vụ yêu cầu duy nhất mà truy vấn trả về nhiều entity, trước tiên hãy kiểm tra dữ liệu và luồng ghi. Ví dụ, có thể dùng phương thức trả về danh sách để kiểm tra các bản ghi cùng email:

```java
List<Customer> duplicates =
        customerRepository.findAllByEmail("an@example.test");

if (duplicates.size() > 1) {
    // Ghi nhận vi phạm dữ liệu và chuyển sang quy trình xử lý trùng.
}
```

Một quy trình xử lý dữ liệu trùng thường cần:

1. Xác định tiêu chí nào thực sự phải duy nhất: email, mã bên ngoài hay cặp tenant/email.
2. Tìm tất cả entity vi phạm tiêu chí đó.
3. Đối chiếu nguồn dữ liệu và thời điểm tạo/cập nhật để hiểu nguyên nhân.
4. Quyết định giữ, hợp nhất hoặc loại bỏ entity theo quy tắc nghiệp vụ.
5. Cập nhật các tham chiếu tới entity bị hợp nhất hoặc loại bỏ.
6. Sửa luồng ghi để dữ liệu trùng không tiếp tục xuất hiện.

Không tự động xóa tất cả kết quả trừ phần tử đầu tiên nếu chưa có quy tắc xác định bản ghi nào là bản chính. Hai entity có thể chứa thông tin bổ sung khác nhau; xóa tùy tiện có thể làm mất dữ liệu nghiệp vụ.

## 9. Bảo vệ quy tắc duy nhất khi ghi

Đổi kiểu trả về sang `Optional` không tạo unique constraint. Tương tự, gọi `findByEmail()` trước khi `save()` cũng chưa đủ để bảo đảm duy nhất khi nhiều request ghi đồng thời:

```java
// Không đủ an toàn nếu có nhiều request chạy đồng thời.
if (customerRepository.findByEmail(email).isEmpty()) {
    customerRepository.save(customer);
}
```

Hai request có thể cùng kiểm tra khi chưa có bản ghi, cả hai đều thấy kết quả rỗng rồi cùng ghi một entity. Đây là race condition kiểu check-then-act.

Spring Data KeyValue cung cấp abstraction chung, còn khả năng bảo đảm unique constraint phụ thuộc adapter và backend cụ thể. Map adapter mặc định định danh entry bằng ID trong keyspace; nó không tự tạo unique index cho các thuộc tính phụ như email. Nếu cần bảo đảm duy nhất trong môi trường nhiều thread hoặc nhiều instance, hãy dùng cơ chế nguyên tử ở backend, unique constraint/index của kho lưu trữ nếu có, hoặc một quy trình ghi được đồng bộ hóa với phạm vi phù hợp.

Với Map adapter trong một tiến trình, có thể dùng khóa đồng bộ hoặc một service quản lý thao tác kiểm tra và ghi để tránh hai luồng cùng tạo dữ liệu trùng trong phạm vi tiến trình đó. Tuy nhiên, đồng bộ trong một JVM không bảo vệ được nhiều instance ứng dụng và cũng không tạo độ bền sau restart. Khi yêu cầu vượt quá phạm vi một tiến trình, cần một backend hoặc cơ chế phối hợp dùng chung.

## 10. Xử lý `IncorrectResultSizeDataAccessException`

Exception nằm trong package `org.springframework.dao`:

```java
import org.springframework.dao.IncorrectResultSizeDataAccessException;
```

Đây là một `DataAccessException` không kiểm tra (unchecked). Khi một truy vấn đơn kết quả gặp nhiều entity, có thể để exception đi lên tầng xử lý lỗi chung để ghi nhận vi phạm dữ liệu. Nếu cần bổ sung ngữ cảnh nghiệp vụ, service có thể chuyển nó thành exception riêng:

```java
import org.springframework.dao.IncorrectResultSizeDataAccessException;
import org.springframework.stereotype.Service;

@Service
public class CustomerLookupService {

    private final CustomerRepository customers;

    public CustomerLookupService(CustomerRepository customers) {
        this.customers = customers;
    }

    public Customer findUniqueCustomer(String email) {
        try {
            return customers.findByEmail(email)
                    .orElseThrow(() -> new CustomerNotFoundException(email));
        } catch (IncorrectResultSizeDataAccessException ex) {
            throw new DuplicateCustomerMatchException(email, ex);
        }
    }
}
```

`CustomerNotFoundException` và `DuplicateCustomerMatchException` là exception nghiệp vụ do ứng dụng định nghĩa. Khi chuyển exception, giữ exception gốc làm cause để log và chẩn đoán vẫn có thông tin về lỗi cardinality.

Không nên bắt `IncorrectResultSizeDataAccessException` rồi trả về `null`, `Optional.empty()` hoặc phần tử đầu tiên một cách âm thầm. Cách đó biến lỗi dữ liệu thành kết quả có vẻ hợp lệ và khiến nguyên nhân khó được phát hiện.

## 11. Kiểm thử trường hợp có nhiều kết quả

Một integration test có thể xác nhận phương thức trả `Optional` phát sinh exception khi hai entity cùng thỏa predicate:

```java
import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.dao.IncorrectResultSizeDataAccessException;

@SpringBootTest
class CustomerRepositoryCardinalityTest {

    @Autowired
    CustomerRepository customers;

    @Test
    void singleResultQueryFailsWhenMultipleCustomersMatch() {
        customers.save(new Customer(
                "customer-101", "an@example.test", "An Nguyen"));
        customers.save(new Customer(
                "customer-205", "an@example.test", "An N."));

        assertThatThrownBy(() -> customers.findByEmail("an@example.test"))
                .isInstanceOf(IncorrectResultSizeDataAccessException.class);
    }

    @Test
    void collectionQueryReturnsAllMatchingCustomers() {
        customers.save(new Customer(
                "customer-301", "binh@example.test", "Binh Nguyen"));
        customers.save(new Customer(
                "customer-302", "binh@example.test", "Binh N."));

        assertThat(customers.findAllByEmail("binh@example.test"))
                .hasSize(2);
    }
}
```

Ví dụ giả định Spring context đã bật Map repositories và dùng store được cô lập cho test. Nếu test dùng chung Map store giữa các test, cần dọn dữ liệu hoặc tạo context/store riêng để kết quả không phụ thuộc thứ tự chạy test.

Nên bổ sung kiểm thử cho các trường hợp:

- Không có kết quả: `Optional.empty()` được trả về.
- Có đúng một kết quả: `Optional` chứa entity.
- Có nhiều kết quả: phương thức đơn kết quả ném `IncorrectResultSizeDataAccessException`.
- Phương thức `List` trả về đầy đủ các kết quả phù hợp.
- Phương thức `First`/`Top` trả về entity đúng theo thứ tự đã khai báo.
- Luồng ghi xử lý đúng khi hai request đồng thời tạo cùng khóa nghiệp vụ.

## 12. Chọn cách xử lý phù hợp

| Ý nghĩa nghiệp vụ | Thiết kế repository |
| --- | --- |
| Tìm theo ID duy nhất | `Optional<Customer> findById(String id)` |
| Thuộc tính phải duy nhất, không có bản ghi là bình thường | `Optional<Customer> findByEmail(String email)` và bảo vệ unique rule ở luồng ghi/backend |
| Một điều kiện có thể khớp nhiều entity | `List<Customer> findAllByStatus(String status)` |
| Cần chọn entity mới cập nhật nhất trong nhiều kết quả | `Optional<Customer> findFirstByEmailOrderByUpdatedAtDescIdDesc(String email)` |
| Cần lấy một nhóm kết quả có giới hạn | `List<Customer> findTop10ByStatusOrderByUpdatedAtDesc(String status)` |
| Cần xử lý toàn bộ kết quả theo lô | `List`, `Page`, `Slice` hoặc kiểu iterable phù hợp với yêu cầu |

Hãy trả lời ba câu hỏi trước khi đổi chữ ký phương thức:

1. Nhiều kết quả có hợp lệ theo nghiệp vụ không?
2. Nếu phải duy nhất, thuộc tính hoặc tổ hợp thuộc tính nào tạo ra quy tắc duy nhất đó và được bảo vệ ở đâu?
3. Nếu chỉ chọn một trong nhiều kết quả, tiêu chí nào xác định entity được chọn?

## 13. Những điều cần ghi nhớ

- `T` và `Optional<T>` biểu thị truy vấn có tối đa một kết quả; nhiều kết quả gây `IncorrectResultSizeDataAccessException`.
- `Optional.empty()` chỉ biểu thị không tìm thấy kết quả; `Optional` không tự bảo đảm uniqueness.
- Dùng `List`, `Collection` hoặc `Iterable` nếu nhiều kết quả là hợp lệ.
- Dùng `First`/`Top` với sort rõ ràng nếu nghiệp vụ cần chọn một entity trong nhiều kết quả.
- Nếu thuộc tính phải duy nhất, sửa dữ liệu trùng và bảo vệ quy tắc đó trong luồng ghi/backend.
- Không bắt exception rồi âm thầm lấy phần tử đầu tiên hoặc trả về kết quả rỗng.
- Kiểm thử cả trường hợp không có, một và nhiều kết quả.

`IncorrectResultSizeDataAccessException` giúp phát hiện khi truy vấn và kiểu trả về không thống nhất về số lượng. Khi xác định đúng nghiệp vụ cần một hay nhiều entity, chọn kiểu trả về tương ứng và bảo vệ quy tắc dữ liệu ở nơi ghi, repository sẽ có hợp đồng rõ ràng và dễ kiểm thử hơn.

## Tài liệu tham khảo

- [Spring Data KeyValue — Repository query return types](https://docs.spring.io/spring-data/keyvalue/reference/repositories/query-return-types-reference.html)
- [Spring Data KeyValue — Defining Query Methods](https://docs.spring.io/spring-data/keyvalue/reference/repositories/query-methods-details.html)
- [Spring Data KeyValue — KeyValue concepts and keyspaces](https://docs.spring.io/spring-data/keyvalue/reference/keyvalue.html)
- [Spring Framework — `IncorrectResultSizeDataAccessException` API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/dao/IncorrectResultSizeDataAccessException.html)
