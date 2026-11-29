# Chuỗi gọi từ repository proxy đến SimpleKeyValueRepository và Template

Khi ứng dụng gọi một phương thức trên Repository, lời gọi thường đi qua một **proxy do Spring Data tạo**, sau đó được chuyển đến phần thực thi phù hợp. Với các thao tác CRUD cơ bản, đích thực thi là `SimpleKeyValueRepository`. Lớp này sử dụng hợp đồng `KeyValueOperations`; implementation thường được inject là `KeyValueTemplate`. Template tiếp tục điều phối thao tác xuống `KeyValueAdapter` để làm việc với backend.

Trong `SPRING_DATA_KEY_VALUE`, chuỗi này giải thích cách một interface Repository có thể cung cấp `save`, `findById` hoặc `deleteById` mà không cần tự viết implementation. Cần phân biệt đường CRUD cơ bản với đường query method dẫn xuất: cả hai đều bắt đầu từ proxy Repository và có thể sử dụng `KeyValueOperations`, nhưng query method được xử lý qua cơ chế thực thi truy vấn của Spring Data, không nhất thiết gọi qua `SimpleKeyValueRepository`.

## 1. Các thành phần trong chuỗi gọi

| Thành phần | Vai trò | Trách nhiệm chính |
|---|---|---|
| Repository interface | API mà service sử dụng | Khai báo kiểu entity, ID và các phương thức cần dùng |
| Repository proxy | Điểm nhận lời gọi tại runtime | Phân phối lời gọi tới CRUD target, query executor hoặc custom fragment phù hợp |
| `KeyValueRepositoryFactory` | Factory tạo repository | Tạo target repository và cung cấp cấu hình cho proxy |
| `SimpleKeyValueRepository` | CRUD implementation cơ bản | Thực thi các thao tác repository thông dụng bằng `KeyValueOperations` |
| `KeyValueOperations` | Hợp đồng thao tác | Định nghĩa API đọc, ghi, tìm kiếm, đếm và xóa dữ liệu KeyValue |
| `KeyValueTemplate` | Implementation của hợp đồng operations | Điều phối mapping, keyspace và thao tác với adapter |
| `KeyValueAdapter` | Cổng kết nối backend | Thực hiện thao tác lưu trữ cụ thể |
| Backend | Nơi giữ dữ liệu | Map trong bộ nhớ hoặc kho lưu trữ được adapter hỗ trợ |

Các thành phần này tạo thành đường đi từ API hướng domain tới thao tác lưu trữ:

```mermaid
flowchart TD
    A[Application service] --> B[Repository interface]
    B --> C[Repository proxy]
    C --> D[SimpleKeyValueRepository]
    D --> E[KeyValueOperations]
    E --> F[KeyValueTemplate]
    F --> G[KeyValueAdapter]
    G --> H[Backend: Map hoặc kho khác]
```

Trong sơ đồ, `KeyValueOperations` là interface và `KeyValueTemplate` là implementation thường được dùng. Đây không phải hai lớp xử lý độc lập bắt buộc phải tạo thành hai bước runtime; proxy và `SimpleKeyValueRepository` gọi qua hợp đồng, còn object `KeyValueTemplate` thực thi lời gọi đó.

## 2. Hạ tầng Repository được tạo khi ứng dụng khởi động

Repository interface không tự chứa mã CRUD. Spring Data phát hiện interface và đăng ký bean proxy dựa trên cấu hình repository tương ứng.

Với Map repositories, ứng dụng có thể bật repository scanning và cung cấp template:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.keyvalue.core.KeyValueTemplate;
import org.springframework.data.map.MapKeyValueAdapter;
import org.springframework.data.map.repository.config.EnableMapRepositories;

@Configuration
@EnableMapRepositories(
        basePackages = "com.example.customer.repository",
        keyValueTemplateRef = "keyValueTemplate"
)
public class KeyValueConfiguration {

    @Bean
    public KeyValueTemplate keyValueTemplate() {
        return new KeyValueTemplate(new MapKeyValueAdapter());
    }
}
```

Khi ApplicationContext được tạo, quá trình khởi tạo có thể được hiểu theo các bước:

1. `@EnableMapRepositories` kích hoạt cơ chế đăng ký Map repository và chỉ định package cần quét.
2. Repository scanner tìm các interface trong package được cấu hình.
3. Hạ tầng tạo factory bean cho từng repository interface. Factory được cấu hình để sử dụng `KeyValueOperations` tương ứng với template đã tham chiếu.
4. `KeyValueRepositoryFactory` cung cấp target CRUD cơ bản là `SimpleKeyValueRepository` và thông tin entity cần thiết.
5. `RepositoryFactorySupport` xây dựng proxy, gắn các thành phần xử lý lời gọi như interceptor cho query method và phần thực thi repository composition.
6. Bean proxy được đăng ký trong ApplicationContext và có thể được inject vào service.

Các chi tiết đăng ký bean và thành phần nội bộ có thể thay đổi theo phiên bản Spring Data. Điểm quan trọng của kiến trúc là factory tạo target repository và proxy, còn template được cung cấp như hạ tầng thao tác mà repository sử dụng.

## 3. Repository interface mà ứng dụng nhìn thấy

Ứng dụng chỉ cần khai báo interface theo kiểu domain và kiểu ID:

```java
import java.util.List;

import org.springframework.data.repository.CrudRepository;

public interface CustomerRepository
        extends CrudRepository<Customer, String> {

    List<Customer> findByStatus(CustomerStatus status);
}
```

Entity cung cấp metadata về ID và keyspace:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("customers")
public class Customer {

    @Id
    private String id;

    private CustomerStatus status;
    private String name;

    protected Customer() {
    }
}
```

Service inject interface:

```java
import org.springframework.stereotype.Service;

@Service
public class CustomerService {

    private final CustomerRepository repository;

    public CustomerService(CustomerRepository repository) {
        this.repository = repository;
    }

    public Customer save(Customer customer) {
        return repository.save(customer);
    }
}
```

Ở compile time, `repository` có kiểu `CustomerRepository`. Ở runtime, Spring inject bean proxy do repository factory tạo. Service không cần khởi tạo `SimpleKeyValueRepository` hoặc `KeyValueTemplate` trực tiếp.

## 4. Đường gọi CRUD: từ `save` đến adapter

Xét lời gọi:

```java
Customer saved = customerRepository.save(customer);
```

Luồng xử lý CRUD cơ bản:

1. Service gọi `save` trên bean Repository proxy.
2. Proxy nhận diện đây là phương thức CRUD được cung cấp bởi repository base implementation.
3. Lời gọi được chuyển tới target `SimpleKeyValueRepository`.
4. `SimpleKeyValueRepository` sử dụng entity information để xác định kiểu domain, thuộc tính ID và trạng thái mới/cũ của entity.
5. Repository gọi `KeyValueOperations` để yêu cầu insert hoặc update phù hợp.
6. `KeyValueTemplate` thực thi hợp đồng operations, phối hợp metadata/keyspace và chuyển thao tác xuống `KeyValueAdapter`.
7. Adapter thực hiện ghi vào backend. Với `MapKeyValueAdapter`, value được lưu trong cấu trúc Map thuộc adapter.
8. Kết quả quay ngược qua Template, repository target và proxy về service.

```mermaid
sequenceDiagram
    participant S as CustomerService
    participant P as Repository proxy
    participant R as SimpleKeyValueRepository
    participant O as KeyValueOperations
    participant T as KeyValueTemplate
    participant A as KeyValueAdapter
    participant B as Backend

    S->>P: save(customer)
    P->>R: dispatch CRUD method
    R->>R: kiểm tra entity information
    R->>O: insert hoặc update
    O->>T: thực thi operations
    T->>T: xử lý metadata và keyspace
    T->>A: thao tác ghi
    A->>B: lưu value theo keyspace/key
    B-->>A: kết quả ghi
    A-->>T: kết quả
    T-->>R: entity/kết quả
    R-->>P: kết quả save
    P-->>S: saved entity
```

### Vì sao `save` có thể chọn insert hoặc update?

Repository cần biết entity có được xem là mới hay đã tồn tại theo chiến lược xác định trạng thái mới của Spring Data. Với chiến lược mặc định dựa trên ID, ID null thường biểu thị entity mới; với ID số nguyên thủy, giá trị mặc định 0 cũng có thể được xem là trạng thái mới. `@Version` hoặc entity triển khai `Persistable` có thể ảnh hưởng cách xác định này.

Khi entity được xem là mới, `SimpleKeyValueRepository` dùng thao tác insert. Khi entity được xem là đã tồn tại, nó dùng thao tác update. Điều này giải thích vì sao hai object Java khác nhau nhưng cùng ID và keyspace vẫn có thể đại diện cho cùng một vị trí lưu trữ.

## 5. Đường gọi đọc theo ID

Với lời gọi:

```java
import java.util.Optional;

Optional<Customer> result = customerRepository.findById("C-100");
```

Proxy chuyển phương thức CRUD đến `SimpleKeyValueRepository`. Repository target sử dụng kiểu entity `Customer`, ID `C-100` và keyspace tương ứng để gọi `KeyValueOperations`. `KeyValueTemplate` tiếp nhận yêu cầu, xác định thông tin cần thiết rồi gọi adapter đọc value theo key.

Nếu adapter trả về value, Template và mapping infrastructure cung cấp kết quả theo kiểu entity mà caller yêu cầu. Repository đóng gói kết quả thành `Optional<Customer>`. Nếu key không tồn tại, kết quả là `Optional.empty()`.

```mermaid
sequenceDiagram
    participant App as Application
    participant Proxy as Repository proxy
    participant Repo as SimpleKeyValueRepository
    participant Template as KeyValueTemplate
    participant Adapter as KeyValueAdapter

    App->>Proxy: findById("C-100")
    Proxy->>Repo: CRUD dispatch
    Repo->>Template: findById(ID, Customer, keyspace)
    Template->>Adapter: get(keyspace, ID)
    Adapter-->>Template: value hoặc không có value
    Template-->>Repo: Customer hoặc null
    Repo-->>Proxy: Optional<Customer>
    Proxy-->>App: kết quả
```

Tên phương thức ở mức API thể hiện thao tác theo ID. Chi tiết adapter nhận keyspace/key và trả value được ẩn sau `KeyValueOperations`.

## 6. Đường query method dẫn xuất khác với CRUD target

Repository interface có thể khai báo phương thức không được kế thừa từ CRUD base:

```java
List<Customer> findByStatus(CustomerStatus status);
```

Lời gọi này cũng đi qua proxy, nhưng proxy nhận diện đây là query method. `QueryExecutorMethodInterceptor` phối hợp với query lookup strategy để tìm hoặc tạo đối tượng thực thi truy vấn tương ứng. Với query derivation, Spring Data phân tích tên method thành `PartTree`, từ đó tạo điều kiện truy vấn và thực thi qua query infrastructure của KeyValue.

Luồng khái niệm:

1. Service gọi `findByStatus` trên proxy.
2. Query interceptor nhận lời gọi thay vì chuyển thẳng đến phương thức CRUD trong `SimpleKeyValueRepository`.
3. Query lookup strategy cung cấp query implementation phù hợp; query derivation phân tích tên method và tham số.
4. Query implementation tạo yêu cầu tìm kiếm với điều kiện `status`, kiểu `Customer` và keyspace tương ứng.
5. Yêu cầu được thực thi thông qua `KeyValueOperations`/`KeyValueTemplate`.
6. Template chuyển query xuống adapter; adapter thực hiện theo năng lực của backend.
7. Kết quả được chuyển về kiểu collection hoặc kiểu trả về mà Repository khai báo.

```mermaid
sequenceDiagram
    participant App as Application
    participant Proxy as Repository proxy
    participant QI as Query executor interceptor
    participant Query as Derived query implementation
    participant Template as KeyValueTemplate
    participant Adapter as KeyValueAdapter

    App->>Proxy: findByStatus(ACTIVE)
    Proxy->>QI: dispatch query method
    QI->>Query: execute query
    Query->>Query: parse PartTree và bind tham số
    Query->>Template: find(query, Customer, keyspace)
    Template->>Adapter: thực thi query
    Adapter-->>Template: tập kết quả
    Template-->>Query: kết quả đã ánh xạ
    Query-->>QI: List<Customer>
    QI-->>Proxy: List<Customer>
    Proxy-->>App: kết quả
```

Điểm cần nhớ: query method không phải một phương thức CRUD của `SimpleKeyValueRepository`. Nó được xử lý bởi query execution path. Hai đường gọi có thể hội tụ ở `KeyValueOperations` và Template, nhưng không nên gộp chúng thành một đường duy nhất.

## 7. Proxy phân phối nhiều loại lời gọi

Một Repository proxy có thể xử lý nhiều nhóm phương thức:

| Loại phương thức | Thành phần thực thi thường gặp | Ví dụ |
|---|---|---|
| CRUD kế thừa từ repository base | Target `SimpleKeyValueRepository` | `save`, `findById`, `deleteById` |
| Query method dẫn xuất | Query executor và query implementation | `findByStatus`, `existsByEmail` |
| Query được khai báo tường minh | Query lookup/execution phù hợp với annotation hoặc cấu hình | Phương thức query có khai báo query nếu module hỗ trợ |
| Custom repository fragment | Implementation của fragment được ghép vào repository composition | `customerRepository.searchWithPolicy(...)` |
| Default method trên interface | Cơ chế gọi default method của proxy | Phương thức mặc định tự phối hợp các lời gọi repository |

Không phải mọi lời gọi đều đi qua `SimpleKeyValueRepository`. Proxy là bộ phân phối lời gọi tới phần thực thi thích hợp. Điều này cho phép Repository kết hợp CRUD base, query method và custom fragment trong cùng một interface.

## 8. Vai trò của `KeyValueOperations` và `KeyValueTemplate`

`SimpleKeyValueRepository` phụ thuộc vào `KeyValueOperations` để thực hiện các thao tác lưu trữ. Đây là abstraction giúp repository không cần biết backend cụ thể.

`KeyValueTemplate` triển khai hợp đồng operations. Nó phối hợp metadata entity, ID và keyspace, sau đó ủy quyền thao tác cho `KeyValueAdapter`. Vì vậy:

- Repository target chịu trách nhiệm ngữ nghĩa repository, chẳng hạn insert/update hoặc trả `Optional`.
- Operations/Template cung cấp API thao tác KeyValue và điều phối mapping.
- Adapter chịu trách nhiệm tương tác với backend cụ thể.

Nếu thay `MapKeyValueAdapter` bằng adapter khác mà vẫn đáp ứng hợp đồng cần thiết, phần lớn mã service và Repository interface có thể giữ nguyên. Tuy nhiên, query support, transaction, concurrency, durability và hiệu năng vẫn có thể khác.

## 9. Custom repository fragment nằm ở đâu trong kiến trúc?

Khi CRUD và query derivation không đáp ứng một yêu cầu riêng, có thể bổ sung repository fragment. Proxy sẽ phân phối lời gọi fragment tới implementation được ghép vào repository composition.

Ví dụ hợp đồng fragment:

```java
import java.util.List;

public interface CustomerSearchExtension {
    List<Customer> searchByBusinessRule(String prefix);
}
```

Repository kết hợp fragment:

```java
public interface CustomerRepository
        extends CrudRepository<Customer, String>, CustomerSearchExtension {
}
```

Implementation fragment có thể inject `KeyValueOperations` nếu cần truy cập hạ tầng KeyValue trực tiếp. Nó không bắt buộc phải gọi `SimpleKeyValueRepository`; trách nhiệm của fragment là triển khai phần mở rộng đã khai báo. Khi thao tác trực tiếp với operations, implementation cần tuân thủ keyspace, ID và query support của adapter.

## 10. Theo dấu lỗi theo từng tầng

Khi một lời gọi Repository thất bại, xác định tầng phát sinh giúp khoanh vùng nhanh hơn:

| Triệu chứng | Tầng nên kiểm tra | Nội dung xác minh |
|---|---|---|
| Repository bean không được tạo | Scanner/factory/proxy setup | Package scan, repository configuration, template bean reference và factory |
| Gọi CRUD nhưng sai hành vi insert/update | `SimpleKeyValueRepository` và entity information | ID, trạng thái mới/cũ, `@Version` hoặc `Persistable` |
| `findById` không thấy dữ liệu | Repository metadata, Template và adapter | Keyspace, ID, kiểu entity và value thực tế |
| Query method không khởi tạo | Query lookup và PartTree parsing | Tên method, property path, kiểu tham số và kiểu trả về |
| Query parse được nhưng kết quả sai | Query implementation và adapter | Predicate, cách adapter thực thi và dữ liệu trong keyspace |
| Backend phát sinh lỗi | Adapter/backend | Kết nối, thao tác, timeout và exception mapping |
| Custom method không được gọi đúng | Repository composition/proxy | Fragment interface, implementation và cấu hình ghép fragment |

Khi debug, nên lần theo đường gọi cụ thể. Ví dụ, nếu `save` không ghi đúng, bắt đầu từ trạng thái ID và nhánh insert/update; nếu `findByStatus` không trả kết quả, kiểm tra query parsing và query execution thay vì chỉ tập trung vào CRUD target.

## 11. Kiểm thử từng phần của chuỗi gọi

Có thể chia kiểm thử theo trách nhiệm:

1. **Repository configuration test:** khởi động ApplicationContext và xác nhận proxy Repository được đăng ký.
2. **CRUD integration test:** gọi `save`, `findById`, `deleteById` qua proxy để xác minh đường `SimpleKeyValueRepository` tới Template/adapter.
3. **Query method test:** gọi phương thức dẫn xuất như `findByStatus` với dữ liệu mẫu để xác minh query execution path.
4. **Template/adapter test:** xác minh keyspace, key và thao tác backend ở tầng hạ tầng.
5. **Fragment test:** xác nhận lời gọi custom method được proxy phân phối tới đúng implementation.
6. **Failure test:** tạo lỗi phù hợp để kiểm tra exception được truyền và xử lý ở tầng dự kiến.

Mock `KeyValueOperations` có thể hữu ích khi kiểm thử riêng logic của service hoặc fragment. Tuy nhiên, mock không xác minh repository factory, proxy, query parser hay adapter thật. Cần có integration test với cấu hình và adapter mà ứng dụng thực sự sử dụng.

Với `MapKeyValueAdapter`, integration test xác minh đường gọi trong bộ nhớ của tiến trình. Nó không chứng minh dữ liệu được giữ sau khi ứng dụng dừng, cũng không chứng minh một adapter khác có cùng transaction hoặc concurrency semantics.

## 12. Ghi nhớ

- Repository interface được Spring Data phát hiện và tạo bean proxy thông qua repository factory.
- Với CRUD cơ bản, proxy phân phối lời gọi tới `SimpleKeyValueRepository`; target này dùng `KeyValueOperations`.
- `KeyValueTemplate` là implementation thường dùng của `KeyValueOperations`, điều phối metadata/keyspace và gọi `KeyValueAdapter`.
- Query method dẫn xuất đi qua query executor/PartTree query path; không nên mặc định chúng gọi `SimpleKeyValueRepository` như CRUD method.
- Custom repository fragment được proxy composition phân phối tới implementation riêng và có thể sử dụng `KeyValueOperations` khi cần.
- Proxy là điểm phân phối nhiều loại phương thức; các đường thực thi có thể hội tụ ở Template nhưng có trách nhiệm riêng.
- Kiểm thử qua proxy và adapter thật mới xác minh được toàn bộ chuỗi khởi tạo và thực thi; test với Map chỉ xác minh hành vi trong bộ nhớ.

