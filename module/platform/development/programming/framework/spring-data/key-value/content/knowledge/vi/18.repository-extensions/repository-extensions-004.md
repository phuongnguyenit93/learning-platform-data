# Tái sử dụng hành vi chung bằng giao diện cơ sở và @NoRepositoryBean

Khi một ứng dụng Spring Data KeyValue có nhiều repository, các thao tác chung như tìm entity bắt buộc phải tồn tại, kiểm tra dữ liệu trước khi xóa hoặc chuẩn hóa cách xử lý ID thường được lặp lại. Có thể gom hợp đồng và hành vi dùng chung vào một **giao diện repository cơ sở** để các repository cụ thể kế thừa.

Annotation `@NoRepositoryBean` cho Spring Data biết rằng giao diện cơ sở chỉ là nền tảng để kế thừa, không phải một repository cụ thể cần tạo proxy riêng. Nhờ đó, `BaseKeyValueRepository<T, ID>` có thể giữ generic type `T` và `ID`, còn `CustomerRepository` hoặc `OrderRepository` cung cấp kiểu entity và ID thực tế.

Với Spring Data KeyValue, giao diện cơ sở nên kế thừa `KeyValueRepository<T, ID>` để giữ đúng abstraction của module. Hành vi đơn giản có thể triển khai bằng default method. Hành vi cần truy vấn riêng hoặc phụ thuộc adapter có thể được tách thành repository fragment hay custom base implementation theo extension point mà repository factory hỗ trợ.

## 1. Vì sao cần giao diện repository cơ sở?

Giả sử ứng dụng có CustomerRepository, OrderRepository và ProductRepository. Mỗi repository đều cần một phương thức lấy entity theo ID và báo lỗi nghiệp vụ nếu không tìm thấy.

Nếu mỗi service tự viết:

```java
Customer customer = customerRepository.findById(id)
        .orElseThrow(() -> new EntityNotFoundException(id));
```

```java
Order order = orderRepository.findById(id)
        .orElseThrow(() -> new EntityNotFoundException(id));
```

thì quy tắc xử lý bị lặp lại. Khi muốn thay đổi exception, log hoặc quy ước thông báo, phải sửa nhiều nơi.

Ta có thể tạo giao diện cơ sở generic chứa hành vi này một lần. Repository cụ thể kế thừa nó và nhận đúng kiểu entity cùng kiểu ID.

| Thành phần | Trách nhiệm |
|---|---|
| `KeyValueRepository<T, ID>` | Hợp đồng repository chung của Spring Data KeyValue |
| `BaseKeyValueRepository<T, ID>` | Hợp đồng và default behavior dùng chung của ứng dụng |
| `@NoRepositoryBean` | Ngăn Spring Data tạo repository proxy trực tiếp cho giao diện cơ sở |
| `CustomerRepository` | Repository cụ thể với `Customer` và `String` |
| Repository fragment | Bổ sung hành vi riêng hoặc phức tạp cho một nhóm repository |
| Custom repository base class | Thay đổi implementation cơ sở nếu repository factory hỗ trợ cấu hình đó |

Luồng kế thừa có thể hình dung như sau:

```mermaid
flowchart TD
    A[BaseKeyValueRepository<T, ID>]
    B[CustomerRepository]
    C[Customer entity, String ID]
    D[Spring Data repository proxy]
    A --> B --> C --> D
```

## 2. @NoRepositoryBean ngăn tạo repository cho giao diện trung gian

Một giao diện repository generic thường chưa xác định kiểu entity và kiểu ID cuối cùng:

```java
public interface BaseKeyValueRepository<T, ID>
        extends KeyValueRepository<T, ID> {
}
```

Nếu Spring Data coi giao diện này là repository cụ thể, nó sẽ không có đủ thông tin để tạo một repository proxy với domain type xác định. `@NoRepositoryBean` đánh dấu giao diện đó là một tầng trung gian để repository khác kế thừa.

Annotation thuộc package:

```java
import org.springframework.data.repository.NoRepositoryBean;
```

Ví dụ đầy đủ:

```java
import org.springframework.data.keyvalue.repository.KeyValueRepository;
import org.springframework.data.repository.NoRepositoryBean;

@NoRepositoryBean
public interface BaseKeyValueRepository<T, ID>
        extends KeyValueRepository<T, ID> {
}
```

`@NoRepositoryBean` không tắt repository scanning cho toàn bộ package và cũng không làm repository con ngừng hoạt động. Nó chỉ nói rằng chính giao diện được đánh dấu không phải một repository bean cần khởi tạo.

Các repository cụ thể vẫn được phát hiện khi nằm trong package được cấu hình scan và kế thừa giao diện cơ sở.

## 3. Tạo default method để tái sử dụng hành vi chung

Spring Data repository có thể sử dụng default method của Java interface. Đây là cách đơn giản để thêm hành vi dùng chung mà không cần viết một implementation class riêng.

Ví dụ định nghĩa exception của ứng dụng:

```java
public class EntityNotFoundException extends RuntimeException {

    public EntityNotFoundException(String id) {
        super("Entity not found: " + id);
    }
}
```

Giao diện cơ sở cung cấp phương thức lấy entity bắt buộc phải tồn tại:

```java
import org.springframework.data.keyvalue.repository.KeyValueRepository;
import org.springframework.data.repository.NoRepositoryBean;

@NoRepositoryBean
public interface BaseKeyValueRepository<T, ID>
        extends KeyValueRepository<T, ID> {

    default T getRequiredById(ID id) {
        return findById(id).orElseThrow(
                () -> new EntityNotFoundException(String.valueOf(id))
        );
    }
}
```

Phương thức `findById(ID)` được kế thừa từ repository contract và trả về `Optional<T>`. Default method chuyển trường hợp rỗng thành exception nghiệp vụ thống nhất.

Ưu điểm của cách làm này:

- Chỉ định nghĩa hành vi một lần.
- Không cần lặp lại implementation cho từng entity.
- Giữ nguyên kiểu generic của entity và ID.
- Có thể dùng lại trong nhiều repository cụ thể.
- Không truy cập trực tiếp vào adapter hoặc chi tiết lưu trữ.

Default method phù hợp với logic điều phối đơn giản dựa trên các phương thức repository đã có. Nếu logic cần truy vấn đặc thù, transaction, nhiều dependency hoặc thao tác adapter cấp thấp, nên chuyển sang fragment hoặc implementation chuyên biệt.

## 4. Repository cụ thể kế thừa giao diện cơ sở

Giả sử entity Customer được ánh xạ vào keyspace customers và sử dụng ID kiểu String:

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

Repository cụ thể chỉ cần khai báo kiểu:

```java
public interface CustomerRepository
        extends BaseKeyValueRepository<Customer, String> {
}
```

Với Order dùng ID kiểu UUID:

```java
import java.util.UUID;

public interface OrderRepository
        extends BaseKeyValueRepository<Order, UUID> {
}
```

Spring Data suy ra domain type và ID type từ repository cụ thể. Giao diện cơ sở không cần tạo một proxy riêng cho `T` và `ID`.

Cần bảo đảm kiểu ID trong generic khớp với property được đánh dấu `@Id` trên entity. Keyspace là metadata của entity; giao diện cơ sở không cần khai báo lại keyspace cho từng repository.

## 5. Bật Map repositories và sử dụng repository kế thừa

Với ứng dụng học tập dùng Map adapter, có thể bật Map repositories:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.map.repository.config.EnableMapRepositories;

@Configuration
@EnableMapRepositories(
        basePackages = "com.example.keyvalue.repository"
)
public class KeyValueRepositoryConfiguration {
}
```

Package scan cần chứa CustomerRepository, OrderRepository và các repository cụ thể khác. Không cần tạo repository interface cho BaseKeyValueRepository; annotation `@NoRepositoryBean` đã thể hiện rằng đây là giao diện nền.

Service có thể dùng phương thức chung:

```java
import org.springframework.stereotype.Service;

@Service
public class CustomerService {

    private final CustomerRepository repository;

    public CustomerService(CustomerRepository repository) {
        this.repository = repository;
    }

    public Customer getRequired(String id) {
        return repository.getRequiredById(id);
    }
}
```

Service không cần lặp lại logic Optional và exception. Quy tắc chung được đặt ở một vị trí và mọi repository kế thừa đều sử dụng cùng cách xử lý.

Ví dụ này dùng Map repositories. Nếu chuyển sang backend khác, cần dùng module tích hợp hoặc repository infrastructure phù hợp. Giao diện cơ sở có thể tiếp tục được tái sử dụng nếu backend cung cấp contract tương thích, nhưng adapter và khả năng truy vấn vẫn phụ thuộc store cụ thể.

## 6. Khi nào dùng default method, fragment hay custom base class?

Không phải mọi hành vi chung đều nên đặt trong một default method. Hãy chọn extension point theo mức độ phức tạp.

| Cách mở rộng | Phù hợp khi | Đặc điểm |
|---|---|---|
| Default method trong base interface | Logic ngắn, dùng các repository method đã có | Không cần implementation class |
| Repository fragment | Hành vi bổ sung có dependency hoặc logic riêng | Có interface và implementation được composition vào repository |
| Custom repository base class | Muốn thay đổi implementation nền cho nhiều repository | Phụ thuộc factory và cấu hình của module |
| Service dùng chung | Logic thuộc nghiệp vụ, không phải trách nhiệm truy cập dữ liệu | Repository giữ API lưu trữ, service điều phối nghiệp vụ |

Quy tắc thực tế:

- Dùng default method cho helper dùng chung như getRequiredById.
- Dùng fragment cho tìm kiếm hoặc thao tác riêng cần KeyValueOperations.
- Dùng custom base class khi cần thay đổi behavior nền của nhiều repository và module hỗ trợ cấu hình.
- Dùng service khi hành vi phối hợp nhiều repository hoặc chứa quy tắc nghiệp vụ.

Không nên đưa mọi logic vào một giao diện cơ sở generic. Một base interface quá lớn sẽ khiến repository đơn giản phải mang theo nhiều method không cần thiết.

## 7. Bổ sung hành vi riêng bằng repository fragment

Repository fragment cho phép kết hợp nhiều interface và implementation vào một repository cụ thể. Đây là cách phù hợp khi một nhóm repository cần hành vi mở rộng không nằm trong contract CRUD chung.

Ví dụ Customer cần một thao tác tìm kiếm riêng:

```java
import java.util.List;

public interface CustomerRepositoryExtras {

    List<Customer> findCustomersForReview();
}
```

Implementation fragment:

```java
import java.util.List;

public class CustomerRepositoryExtrasImpl
        implements CustomerRepositoryExtras {

    private final CustomerReviewService reviewService;

    public CustomerRepositoryExtrasImpl(
            CustomerReviewService reviewService) {
        this.reviewService = reviewService;
    }

    @Override
    public List<Customer> findCustomersForReview() {
        return reviewService.findCustomersForReview();
    }
}
```

Repository kết hợp base interface và fragment:

```java
public interface CustomerRepository
        extends BaseKeyValueRepository<Customer, String>,
                CustomerRepositoryExtras {
}
```

Spring Data composition ghép implementation fragment vào repository proxy theo quy tắc đặt tên và cấu hình discovery. Với postfix mặc định phổ biến là `Impl`, implementation của `CustomerRepositoryExtras` được đặt tên `CustomerRepositoryExtrasImpl`. Nếu dự án tùy chỉnh repository implementation postfix hoặc package scan, cần bảo đảm fragment được phát hiện đúng.

Ví dụ này ủy quyền phần tìm kiếm cho CustomerReviewService để minh họa composition. Trong ứng dụng thực tế, fragment có thể inject KeyValueOperations hoặc một query service chuyên biệt để thực hiện truy vấn. Không nên giả định mọi cú pháp query hoặc khả năng index đều giống nhau giữa các adapter.

## 8. Tái sử dụng default method với nhiều kiểu ID

Generic base interface giúp không phụ thuộc vào một kiểu ID cụ thể:

```java
@NoRepositoryBean
public interface BaseKeyValueRepository<T, ID>
        extends KeyValueRepository<T, ID> {

    default T getRequiredById(ID id) {
        if (id == null) {
            throw new IllegalArgumentException("ID must not be null");
        }

        return findById(id).orElseThrow(
                () -> new EntityNotFoundException(String.valueOf(id))
        );
    }
}
```

Cùng method có thể hoạt động với:

- CustomerRepository dùng String.
- OrderRepository dùng UUID.
- ProductRepository dùng Long.

Base interface không cần chuyển ID thành String để truy vấn. Việc chuyển đổi ID sang dạng khóa vật lý là trách nhiệm của mapping/adapter/backend tương ứng.

Tuy nhiên, generic ID không có nghĩa mọi kiểu Java đều được mọi backend hỗ trợ. Khi dùng backend ngoài Map, hãy xác minh khả năng serialize và chuyển đổi ID.

## 9. Không đặt @NoRepositoryBean trên repository cụ thể

Chỉ đánh dấu các giao diện trung gian chưa phải repository cụ thể. Ví dụ đúng:

```java
@NoRepositoryBean
public interface BaseKeyValueRepository<T, ID>
        extends KeyValueRepository<T, ID> {
}

public interface CustomerRepository
        extends BaseKeyValueRepository<Customer, String> {
}
```

Không đánh dấu CustomerRepository bằng `@NoRepositoryBean` nếu muốn Spring Data tạo repository bean cho nó. Nếu đánh dấu nhầm, Spring Data sẽ bỏ qua việc tạo proxy cho repository đó; khi inject CustomerRepository, ứng dụng có thể không tìm thấy bean.

Nếu có nhiều tầng kế thừa, mọi interface trung gian chưa phải repository cụ thể đều nên được đánh dấu thích hợp. Chỉ tầng cuối cùng xác định domain type và ID mới là repository được khởi tạo.

## 10. Những lỗi thường gặp

| Hiện tượng | Nguyên nhân | Cách xử lý |
|---|---|---|
| Spring cố tạo repository cho kiểu generic T | Thiếu @NoRepositoryBean trên base interface | Đánh dấu interface trung gian |
| Không inject được CustomerRepository | Repository cụ thể bị đánh dấu @NoRepositoryBean hoặc nằm ngoài package scan | Bỏ annotation khỏi repository cụ thể và kiểm tra basePackages |
| Sai kiểu ID | Generic ID không khớp property @Id | Đồng bộ kiểu ID của entity và repository |
| Default method không chạy như mong đợi | Method không phải default hoặc bị khai báo trùng với query method | Kiểm tra chữ ký và implementation |
| Fragment không được phát hiện | Sai tên implementation, package hoặc postfix | Kiểm tra quy tắc discovery của fragment |
| Bean dependency bị thiếu trong fragment | Implementation cần service nhưng service chưa được đăng ký | Đăng ký bean và kiểm tra constructor injection |
| Base interface chứa quá nhiều method | Trộn behavior không liên quan vào một abstraction | Tách fragment hoặc service theo trách nhiệm |
| Dùng JPA repository cho KeyValue | Chọn sai module repository | Kế thừa KeyValueRepository |
| Nghĩ @NoRepositoryBean bật Map adapter | Nhầm annotation marker với cấu hình storage | Bật repository infrastructure bằng cấu hình phù hợp |

## 11. Kiểm thử giao diện cơ sở và repository cụ thể

Nên kiểm tra hai tầng riêng:

1. Default method thực hiện đúng quy tắc dùng chung.
2. Repository cụ thể được Spring tạo bean và gọi được method kế thừa.

Ví dụ test default behavior:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.CALLS_REAL_METHODS;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

import java.util.Optional;
import org.junit.jupiter.api.Test;

class BaseKeyValueRepositoryBehaviorTest {

    @Test
    void returnsEntityWhenIdExists() {
        CustomerRepository repository =
                mock(CustomerRepository.class, CALLS_REAL_METHODS);

        Customer customer =
                new Customer("cus-001", "An", "an@example.com");

        when(repository.findById("cus-001"))
                .thenReturn(Optional.of(customer));

        assertEquals(customer, repository.getRequiredById("cus-001"));
    }

    @Test
    void throwsWhenIdDoesNotExist() {
        CustomerRepository repository =
                mock(CustomerRepository.class, CALLS_REAL_METHODS);

        when(repository.findById("missing"))
                .thenReturn(Optional.empty());

        assertThrows(
                EntityNotFoundException.class,
                () -> repository.getRequiredById("missing")
        );
    }
}
```

Đây là ví dụ minh họa; test cần static import mock và các matcher Mockito được sử dụng. Vì default method gọi phương thức repository thông qua instance, mock framework phải hỗ trợ gọi default method theo cấu hình test. Có thể dùng repository integration test nếu muốn xác minh hành vi trên proxy thật.

Test tích hợp với Map repositories nên kiểm tra:

- Spring tạo CustomerRepository bean.
- Repository kế thừa BaseKeyValueRepository thành công.
- save() và findById() hoạt động.
- getRequiredById() trả entity khi có ID.
- getRequiredById() ném exception khi không có ID.
- Một repository khác với kiểu ID khác vẫn dùng được base interface.
- BaseKeyValueRepository không được tạo thành bean repository riêng.

Không nên chỉ kiểm tra context khởi động. Một test gọi trực tiếp method kế thừa sẽ xác nhận composition và default behavior thực sự hoạt động.

## 12. Giới hạn và lưu ý với Map adapter

Giao diện cơ sở chỉ tái sử dụng API và behavior ở tầng repository. Nó không thay đổi khả năng lưu trữ của adapter.

Khi dùng MapKeyValueAdapter:

- Dữ liệu nằm trong bộ nhớ của JVM.
- Dữ liệu mất khi tiến trình kết thúc.
- Các instance ứng dụng không tự chia sẻ cùng một Map.
- Không có unique constraint hoặc transaction bền vững chỉ vì repository có base interface.
- Retry, concurrency và tính duy nhất vẫn phụ thuộc adapter và thiết kế ứng dụng.

Nếu base method thực hiện chuỗi find rồi save, nó không tự trở thành thao tác nguyên tử. Khi cần bảo vệ cập nhật đồng thời hoặc tạo bản ghi duy nhất, phải dùng primitive mà backend thực sự hỗ trợ.

## 13. Quy trình xây dựng base repository

1. Liệt kê các hành vi thực sự được nhiều repository sử dụng.
2. Xác định hành vi nào có thể viết bằng default method.
3. Tạo BaseKeyValueRepository<T, ID> kế thừa KeyValueRepository<T, ID>.
4. Đánh dấu interface cơ sở bằng @NoRepositoryBean.
5. Đặt default method có tên rõ nghĩa và giữ hợp đồng exception nhất quán.
6. Cho repository cụ thể kế thừa base interface và cung cấp entity type cùng ID type.
7. Bật đúng repository infrastructure, ví dụ @EnableMapRepositories khi dùng Map adapter.
8. Tách behavior cần dependency hoặc query đặc thù thành repository fragment.
9. Chỉ dùng custom base class khi factory của module hỗ trợ và đã xác minh cấu hình.
10. Kiểm thử default method, repository proxy, package scan và nhiều kiểu ID.
11. Đánh giá riêng concurrency, transaction và durability của adapter/backend.

`@NoRepositoryBean` là thành phần quan trọng khi tạo tầng repository generic trong Spring Data. Nó giúp giữ giao diện cơ sở ở vai trò hợp đồng kế thừa, còn các repository cụ thể cung cấp domain type và ID type để Spring tạo proxy. Kết hợp default method cho hành vi đơn giản và repository fragment cho phần mở rộng phức tạp giúp tái sử dụng code mà vẫn giữ rõ ranh giới giữa repository, nghiệp vụ và adapter lưu trữ.
