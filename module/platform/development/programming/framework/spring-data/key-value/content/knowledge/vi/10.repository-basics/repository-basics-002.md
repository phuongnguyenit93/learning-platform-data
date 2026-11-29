# Lựa chọn CrudRepository hoặc KeyValueRepository theo nhu cầu

Trong module **SPRING_DATA_KEY_VALUE**, repository giúp ứng dụng thao tác với entity được lưu trong keyspace thông qua Spring Data. Khi khai báo repository, hai interface thường được nhắc đến là `CrudRepository` và `KeyValueRepository`. Chúng có quan hệ kế thừa: `KeyValueRepository` là interface dành cho mô hình lưu trữ KeyValue và kế thừa hợp đồng CRUD chung từ `CrudRepository`.

Vì vậy, đây không phải hai bộ API CRUD hoàn toàn tách biệt. `CrudRepository` mô tả các thao tác tạo, đọc, cập nhật và xóa ở mức chung của Spring Data; `KeyValueRepository` thể hiện rõ repository thuộc hệ sinh thái KeyValue để hạ tầng repository tương ứng nhận diện và cấu hình. Khi tạo repository cụ thể cho Map-backed storage, lựa chọn thông thường là `KeyValueRepository`. Khi muốn mã ở tầng ứng dụng chỉ phụ thuộc vào hợp đồng CRUD chung, có thể thiết kế service hoặc abstraction dựa trên `CrudRepository`.

## 1. CrudRepository cung cấp hợp đồng CRUD chung

`CrudRepository<T, ID>` thuộc Spring Data Commons. Nó định nghĩa các thao tác cơ bản trên entity kiểu `T` với kiểu định danh `ID`, không gắn với một backend cụ thể.

Các phương thức thường dùng gồm:

| Phương thức | Mục đích |
|---|---|
| `save(entity)` | Lưu một entity |
| `saveAll(entities)` | Lưu nhiều entity |
| `findById(id)` | Tìm entity theo ID, trả về `Optional<T>` |
| `existsById(id)` | Kiểm tra ID có tồn tại hay không |
| `findAll()` | Đọc toàn bộ entity, trả về `Iterable<T>` |
| `findAllById(ids)` | Đọc các entity theo danh sách ID |
| `count()` | Đếm số entity |
| `deleteById(id)` | Xóa theo ID |
| `delete(entity)` | Xóa entity được truyền vào |
| `deleteAll()` | Xóa toàn bộ entity trong phạm vi repository |

Ví dụ một interface khai báo trực tiếp theo hợp đồng chung:

```java
import org.springframework.data.repository.CrudRepository;

public interface CustomerCrudRepository
        extends CrudRepository<Customer, String> {
}
```

Khai báo này mô tả repository CRUD cho `Customer` có ID kiểu `String`. Bản thân `CrudRepository` không chỉ định dữ liệu sẽ được lưu bằng Map, JPA, Redis hay một backend nào khác. Việc tạo implementation và đăng ký repository phụ thuộc vào module Spring Data cùng cấu hình store tương ứng.

## 2. KeyValueRepository thể hiện repository thuộc Spring Data KeyValue

`KeyValueRepository<T, ID>` thuộc Spring Data KeyValue và kế thừa hợp đồng CRUD từ `CrudRepository<T, ID>`. Interface này thể hiện rõ ý định sử dụng repository với một kho dữ liệu key-value.

```java
import org.springframework.data.keyvalue.repository.KeyValueRepository;

public interface CustomerRepository
        extends KeyValueRepository<Customer, String> {
}
```

Repository trên có các thao tác CRUD như `save`, `findById`, `findAll`, `count` và `deleteById` thông qua quan hệ kế thừa. Ứng dụng không cần khai báo lại các phương thức đó.

Trong cấu hình Map repository, Spring Data Map sử dụng hạ tầng repository dành cho KeyValue. Ví dụ:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.map.repository.config.EnableMapRepositories;

@Configuration
@EnableMapRepositories(
    basePackages = "com.example.app.repository",
    keyValueTemplateRef = "keyValueTemplate"
)
public class MapRepositoryConfiguration {
}
```

Repository `CustomerRepository` nằm trong package được quét sẽ được đăng ký với template đã chỉ định. Dùng `KeyValueRepository` giúp khai báo đúng loại repository mà cấu hình Spring Data KeyValue/Map mong đợi.

## 3. Quan hệ kế thừa giữa hai interface

Có thể hình dung quan hệ như sau:

```mermaid
classDiagram
    class CrudRepository~T, ID~ {
        <<interface>>
        +save(entity)
        +findById(id)
        +findAll()
        +deleteById(id)
    }
    class KeyValueRepository~T, ID~ {
        <<interface>>
    }
    KeyValueRepository --|> CrudRepository
```

`KeyValueRepository` kế thừa hợp đồng CRUD chung. Vì vậy:

- Một `KeyValueRepository<Customer, String>` cũng là một `CrudRepository<Customer, String>`.
- Mã chỉ cần thao tác CRUD có thể sử dụng những phương thức kế thừa mà không phụ thuộc vào chi tiết Map adapter.
- Interface repository cụ thể vẫn nên thể hiện store mà nó được đăng ký với, đặc biệt khi dùng repository scanning chuyên biệt như `@EnableMapRepositories`.

Điểm khác biệt chính nằm ở vai trò trong hạ tầng Spring Data: `CrudRepository` là hợp đồng chung; `KeyValueRepository` là interface theo store KeyValue. Hãy kiểm tra API của đúng phiên bản Spring Data đang dùng nếu dự án có cấu hình repository tùy chỉnh.

## 4. Chọn interface cho repository cụ thể

Với ứng dụng sử dụng Spring Data KeyValue và Map adapter, thường khai báo repository cụ thể bằng `KeyValueRepository`:

```java
@KeySpace("customers")
public class Customer {

    @Id
    private String id;

    private String name;

    protected Customer() {
    }

    public Customer(String id, String name) {
        this.id = id;
        this.name = name;
    }
}

public interface CustomerRepository
        extends KeyValueRepository<Customer, String> {
}
```

Khai báo này thể hiện đủ ba phần:

1. `Customer` là kiểu entity.
2. `String` là kiểu ID và phải khớp với thuộc tính `@Id`.
3. `KeyValueRepository` cho biết repository thuộc hạ tầng Spring Data KeyValue.

Nếu chỉ khai báo interface cụ thể kế thừa trực tiếp `CrudRepository`, không nên mặc định rằng repository scanner chuyên biệt cho KeyValue sẽ nhận diện nó. `@EnableMapRepositories` được thiết kế để đăng ký repository cho Spring Data Map; hãy dùng interface store-specific theo yêu cầu của extension và xác minh với phiên bản đang chạy trước khi thay đổi kiểu kế thừa.

## 5. Khi nào nên dùng CrudRepository ở tầng ứng dụng?

Một service có thể chỉ cần các thao tác CRUD và không cần biết backend thực tế là Map hay một store khác. Khi đó, có thể phụ thuộc vào hợp đồng tổng quát `CrudRepository` hoặc một interface do ứng dụng tự định nghĩa.

Ví dụ, repository cụ thể vẫn dùng `KeyValueRepository`:

```java
public interface CustomerRepository
        extends KeyValueRepository<Customer, String> {
}
```

Trong khi service chỉ sử dụng các thao tác CRUD chung:

```java
@Service
public class CustomerService {

    private final CrudRepository<Customer, String> customers;

    public CustomerService(
            CrudRepository<Customer, String> customers) {
        this.customers = customers;
    }

    public Optional<Customer> findCustomer(String id) {
        return customers.findById(id);
    }

    public Customer save(Customer customer) {
        return customers.save(customer);
    }
}
```

`CustomerRepository` triển khai hợp đồng `CrudRepository` thông qua kế thừa, nên service có thể chỉ nhìn thấy kiểu CRUD chung. Trong ứng dụng thực tế, nếu có nhiều repository cùng kiểu entity và ID, cần đặt tên bean hoặc qualifier phù hợp để Spring inject đúng bean.

Một lựa chọn khác là tạo application port do dự án sở hữu:

```java
public interface CustomerStore {

    Optional<Customer> findById(String id);

    Customer save(Customer customer);
}
```

Service phụ thuộc vào `CustomerStore`; adapter ở tầng hạ tầng gọi `CustomerRepository` để thực hiện. Cách này hữu ích khi muốn giữ mô hình nghiệp vụ độc lập với Spring Data và có thể thay backend mà không thay đổi service.

## 6. Bảng lựa chọn theo nhu cầu

| Nhu cầu | Lựa chọn phù hợp | Lý do |
|---|---|---|
| Tạo repository cụ thể cho Spring Data KeyValue/Map | `KeyValueRepository<T, ID>` | Thể hiện store-specific repository và kế thừa CRUD |
| Chỉ cần hợp đồng CRUD dùng chung trong mã ứng dụng | `CrudRepository<T, ID>` | Không gắn hợp đồng gọi với một store cụ thể |
| Muốn service độc lập Spring Data | Interface port do ứng dụng định nghĩa | Chỉ công khai các thao tác nghiệp vụ cần thiết |
| Cần thao tác đặc thù của template hoặc adapter | Inject `KeyValueOperations`/`KeyValueTemplate` ở lớp phù hợp | Repository CRUD chung không biểu diễn mọi thao tác cấp thấp |
| Cần truy vấn, phân trang hoặc sắp xếp nâng cao | Chọn repository interface và API được store hỗ trợ | `CrudRepository` chỉ tập trung vào CRUD cơ bản |

Trong module SPRING_DATA_KEY_VALUE, lựa chọn mặc định cho repository lưu bằng Map là `KeyValueRepository`. `CrudRepository` vẫn hữu ích ở ranh giới ứng dụng vì nó là hợp đồng chung mà `KeyValueRepository` kế thừa.

## 7. CRUD cơ bản qua KeyValueRepository

Ví dụ service sử dụng repository KeyValue:

```java
@Service
public class CustomerService {

    private final CustomerRepository customerRepository;

    public CustomerService(CustomerRepository customerRepository) {
        this.customerRepository = customerRepository;
    }

    public Customer create(Customer customer) {
        return customerRepository.save(customer);
    }

    public Optional<Customer> find(String id) {
        return customerRepository.findById(id);
    }

    public boolean exists(String id) {
        return customerRepository.existsById(id);
    }

    public void delete(String id) {
        customerRepository.deleteById(id);
    }
}
```

Các thao tác CRUD này được thừa hưởng từ `CrudRepository`. Repository KeyValue không yêu cầu service phải biết Map được tổ chức nội bộ như thế nào.

## 8. Phạm vi của CrudRepository và những gì nó không cung cấp

`CrudRepository` tập trung vào CRUD cơ bản. Không nên suy ra rằng nó tự cung cấp mọi khả năng của một cơ sở dữ liệu:

- `findAll()` đọc toàn bộ đối tượng và không tự giới hạn số lượng kết quả.
- Hợp đồng CRUD cơ bản không bảo đảm kết quả có thứ tự.
- Không tự tạo chỉ mục phụ cho thuộc tính entity.
- Không tự bảo đảm phân trang, lọc phức tạp hoặc truy vấn theo nhiều điều kiện.
- Không tự cung cấp transaction hoặc rollback cho mọi adapter.
- Không thay thế các yêu cầu về độ bền, backup và đồng bộ giữa nhiều instance.

Nếu ứng dụng cần phân trang hoặc sắp xếp, hãy xem các repository interface mở rộng tương ứng và xác minh adapter có hỗ trợ hay không. Với Map adapter, việc đọc toàn bộ dữ liệu rồi lọc hoặc phân trang trong bộ nhớ có thể tốn nhiều heap và thời gian.

## 9. Những lỗi thường gặp khi chọn Repository

| Biểu hiện | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Repository không được đăng ký | Interface không nằm trong package scan hoặc không phù hợp loại repository mà extension nhận diện | Kiểm tra `basePackages` và dùng `KeyValueRepository` cho Map repository |
| Không inject được repository | Bean chưa được tạo, scan sai package hoặc generic type không khớp | Kiểm tra cấu hình `@EnableMapRepositories` và kiểu entity/ID |
| Service phụ thuộc quá chặt vào KeyValue | Service gọi trực tiếp API store-specific dù chỉ cần CRUD chung | Phụ thuộc `CrudRepository` hoặc application port phù hợp |
| Nhầm `CrudRepository` với repository scanner | Nghĩ rằng mọi interface kế thừa `CrudRepository` đều được Map registrar nhận diện | Phân biệt hợp đồng CRUD với identifying type của store extension |
| Mong `findAll` có phân trang | Chỉ dùng hợp đồng CRUD cơ bản | Chọn API phân trang phù hợp và xác minh adapter |
| Kiểu ID không nhất quán | Generic ID khác kiểu thuộc tính `@Id` | Đồng bộ kiểu ID giữa entity và repository |

Khi repository không hoạt động, kiểm tra theo thứ tự: interface kế thừa, package scan, `keyValueTemplateRef`, entity metadata và kiểu ID. Không nên sửa bằng cách thay interface ngẫu nhiên trước khi xác định nguyên nhân đăng ký repository.

## 10. Quy trình quyết định

Khi tạo repository cho một entity trong Spring Data KeyValue, hãy thực hiện theo trình tự:

1. Xác định entity và kiểu thuộc tính `@Id`.
2. Nếu repository được Spring Data Map/KeyValue quản lý, khai báo interface cụ thể kế thừa `KeyValueRepository<Entity, IdType>`.
3. Cấu hình `@EnableMapRepositories` để quét đúng package và tham chiếu đúng `KeyValueTemplate`.
4. Dùng các phương thức CRUD kế thừa từ `CrudRepository` cho thao tác thông thường.
5. Nếu service cần độc lập store, phụ thuộc vào hợp đồng CRUD chung hoặc application port do dự án định nghĩa.
6. Nếu cần truy vấn nâng cao, xác minh khả năng của adapter và chọn API tương ứng.
7. Kiểm thử việc lưu, tìm, đọc toàn bộ, kiểm tra tồn tại và xóa với adapter thực tế.

`CrudRepository` là nền tảng CRUD dùng chung của Spring Data; `KeyValueRepository` kế thừa nền tảng đó và thể hiện rõ repository thuộc Spring Data KeyValue. Chọn `KeyValueRepository` cho repository cụ thể dùng Map adapter, rồi dùng hợp đồng CRUD chung ở tầng ứng dụng khi muốn giảm phụ thuộc vào chi tiết lưu trữ. Cách tổ chức này giữ đúng yêu cầu đăng ký repository và giúp mã nghiệp vụ tập trung vào các thao tác mà nó thực sự cần.
