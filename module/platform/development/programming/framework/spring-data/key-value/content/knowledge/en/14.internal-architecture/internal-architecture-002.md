# Vai trò KeyValueRepositoryFactoryBean và KeyValueRepositoryFactory

Trong module **SPRING_DATA_KEY_VALUE**, repository là giao diện mà service dùng để lưu, tìm và xóa entity theo keyspace và ID. Khi ứng dụng bật Spring Data Map repositories, Spring không tạo một implementation riêng cho từng interface bằng cách viết mã thủ công. Hạ tầng repository dùng `KeyValueRepositoryFactoryBean` để tích hợp với vòng đời bean của Spring, rồi dùng `KeyValueRepositoryFactory` để tạo repository runtime.

Hai lớp có tên gần giống nhau nhưng làm hai việc khác nhau. `KeyValueRepositoryFactoryBean` là cầu nối giữa Spring IoC container và cơ chế tạo repository. `KeyValueRepositoryFactory` là factory chuyên cho Spring Data KeyValue, chịu trách nhiệm tạo đối tượng repository dựa trên metadata entity, `KeyValueOperations` và các thành phần truy vấn tương ứng.

## 1. Bức tranh kiến trúc tổng thể

Luồng tạo repository có thể hình dung như sau:

```mermaid
flowchart TD
    A[EnableMapRepositories] --> B[Repository configuration / package scan]
    B --> C[KeyValueRepositoryFactoryBean]
    C --> D[KeyValueRepositoryFactory]
    D --> E[Repository proxy]
    E --> F[SimpleKeyValueRepository: CRUD base]
    E --> G[Query execution]
    F --> H[KeyValueOperations]
    G --> H
    H --> I[KeyValueTemplate]
    I --> J[KeyValueAdapter]
    J --> K[Map hoặc backend khác]
```

Các bước này thể hiện vai trò từng lớp:

- `@EnableMapRepositories` bật cơ chế tìm repository interface trong các package đã khai báo.
- `KeyValueRepositoryFactoryBean` đăng ký và quản lý việc tạo repository như một bean của Spring.
- `KeyValueRepositoryFactory` tạo repository proxy và kết nối các hành vi CRUD/query.
- `SimpleKeyValueRepository` cung cấp implementation cơ bản cho các thao tác KeyValue.
- `KeyValueOperations` là API thao tác kho dữ liệu; `KeyValueTemplate` là implementation thường được cấu hình với adapter.
- `KeyValueAdapter` thực hiện các thao tác trên backend, ví dụ Map trong bộ nhớ.

Tên implementation và chi tiết wiring có thể thay đổi giữa các phiên bản Spring Data. Khi cần tùy biến sâu, hãy đối chiếu API của đúng phiên bản mà dự án đang sử dụng.

## 2. KeyValueRepositoryFactoryBean là gì?

`KeyValueRepositoryFactoryBean` thuộc hạ tầng repository của Spring Data KeyValue. Nó là một Spring `FactoryBean` dành cho repository KeyValue, đồng thời tham gia cơ chế chung `RepositoryFactoryBeanSupport` của Spring Data Commons.

Một `FactoryBean` là bean đặc biệt trong Spring: container quản lý factory bean, còn đối tượng mà ứng dụng inject theo tên bean thông thường là sản phẩm do factory tạo ra. Với trường hợp này, sản phẩm là repository proxy cho interface như `CustomerRepository`.

Factory bean có các nhiệm vụ quan trọng:

1. Nhận repository interface cần tạo, ví dụ `CustomerRepository`.
2. Nhận cấu hình truy cập kho KeyValue, thường thông qua `KeyValueOperations` được cấu hình từ template.
3. Tham gia vòng đời khởi tạo của Spring Data repository thông qua `RepositoryFactoryBeanSupport`.
4. Tạo `KeyValueRepositoryFactory` để thực hiện phần tạo repository cụ thể.
5. Cung cấp repository được tạo cho Spring container để inject vào service hoặc các bean khác.

Factory bean không phải là nơi service gọi trực tiếp để thực hiện `save` hay `findById`. Service dùng repository interface; factory bean làm việc ở giai đoạn khởi tạo ứng dụng.

## 3. KeyValueRepositoryFactory là gì?

`KeyValueRepositoryFactory` là factory chuyên biệt cho repository KeyValue và được xây dựng trên cơ chế `RepositoryFactorySupport` của Spring Data Commons. Nó biết cách tạo repository implementation phù hợp với mô hình key-value.

Factory cần `KeyValueOperations` để repository được tạo có thể thao tác với kho dữ liệu. Từ operations này, factory có thể sử dụng mapping context để lấy metadata entity, xác định thông tin định danh và tạo implementation repository phù hợp.

Các trách nhiệm chính của factory gồm:

- Xác định implementation cơ sở cho repository KeyValue, thường là `SimpleKeyValueRepository`.
- Tạo thông tin entity/ID từ mapping metadata để các thao tác CRUD biết kiểu domain và định danh.
- Kết hợp implementation cơ sở với các thành phần mở rộng của Spring Data repository infrastructure.
- Cung cấp cơ chế xử lý query method theo chiến lược truy vấn mà module KeyValue hỗ trợ.
- Tạo proxy cuối cùng thực hiện interface repository mà ứng dụng khai báo.

Factory không tự lưu dữ liệu vào Map. Nó tạo repository và kết nối repository với `KeyValueOperations`; việc lưu trữ thực tế do template và adapter đảm nhận.

## 4. Phân biệt hai lớp

| Thành phần | `KeyValueRepositoryFactoryBean` | `KeyValueRepositoryFactory` |
|---|---|---|
| Vai trò | Tích hợp với Spring container | Tạo repository runtime |
| Lớp nền | Cơ chế `RepositoryFactoryBeanSupport` | Cơ chế `RepositoryFactorySupport` |
| Đầu vào quan trọng | Repository interface và KeyValue operations/configuration | `KeyValueOperations` và repository metadata |
| Thời điểm hoạt động | Trong quá trình đăng ký/khởi tạo bean | Khi factory bean yêu cầu tạo repository |
| Kết quả | Expose repository như bean Spring | Repository proxy được xây dựng từ base implementation và query support |
| Người dùng nghiệp vụ gọi trực tiếp? | Không | Không |

Có thể nhớ ngắn gọn: **FactoryBean giúp Spring quản lý sản phẩm repository; Factory xây dựng chính sản phẩm repository đó.**

## 5. Repository interface mà ứng dụng khai báo

Ví dụ entity và repository:

```java
@KeySpace("customers")
public class Customer {

    @Id
    private String id;

    private String name;
    private String status;

    protected Customer() {
    }

    public Customer(String id, String name, String status) {
        this.id = id;
        this.name = name;
        this.status = status;
    }

    public String getId() {
        return id;
    }
}

public interface CustomerRepository
        extends KeyValueRepository<Customer, String> {

    Iterable<Customer> findByStatus(String status);
}
```

`CustomerRepository` chỉ là interface. Ứng dụng không viết class `CustomerRepositoryImpl` chỉ để triển khai các thao tác CRUD thông thường. Khi repository được đăng ký đúng cách, Spring Data tạo proxy để đáp ứng interface này.

Generic thứ nhất xác định entity `Customer`; generic thứ hai xác định kiểu ID `String`. Trường `@Id` của entity cần thống nhất với kiểu ID đã khai báo. `@KeySpace` cho biết namespace logic mà entity sử dụng.

## 6. Repository scanning kích hoạt factory bean như thế nào?

Với Map adapter, cấu hình thường dùng `@EnableMapRepositories`:

```java
@Configuration
@EnableMapRepositories(
    basePackages = "com.example.app.customer.repository",
    keyValueTemplateRef = "keyValueTemplate"
)
public class CustomerRepositoryConfiguration {
}
```

Template có thể được cấu hình với Map adapter:

```java
@Configuration
public class KeyValueConfiguration {

    @Bean
    KeyValueTemplate keyValueTemplate() {
        return new KeyValueTemplate(new MapKeyValueAdapter());
    }
}
```

Khi cấu hình repository được xử lý, registrar/extension của Spring Data Map quét package đã chỉ định và phát hiện các repository interface hợp lệ. Hạ tầng đăng ký bean definition dựa trên repository factory bean phù hợp, gắn interface repository với template được tham chiếu. Đến lúc Spring khởi tạo bean, factory bean tạo `KeyValueRepositoryFactory` và nhận lại repository proxy.

Các chi tiết đăng ký bean definition nằm trong hạ tầng Spring Data. Thông thường, ứng dụng chỉ cần bật repository scanning, cung cấp template đúng tên và đặt interface trong package được quét; không cần tự gọi constructor của factory.

## 7. Repository proxy được tạo từ những phần nào?

Repository mà service nhận được thường là proxy do Spring Data tạo. Proxy kết hợp nhiều hành vi:

1. **Repository interface:** hợp đồng mà ứng dụng khai báo, ví dụ `CustomerRepository`.
2. **Base repository implementation:** cung cấp các thao tác cơ bản, thường là `SimpleKeyValueRepository` trong hạ tầng KeyValue.
3. **Query methods:** các method dẫn xuất như `findByStatus`, được phân tích và thực thi qua query infrastructure.
4. **Repository fragments/custom implementation:** các phần mở rộng do ứng dụng hoặc framework cung cấp nếu được cấu hình.
5. **Spring proxy infrastructure:** hỗ trợ các cơ chế như transaction interception, exception translation hoặc các advisor khác khi được cấu hình và hỗ trợ.

Do đó, khi gọi:

```java
customerRepository.save(customer);
customerRepository.findById("cus-1001");
customerRepository.findByStatus("ACTIVE");
```

proxy điều phối lời gọi tới hành vi phù hợp. CRUD được xử lý bởi base implementation; query method được xử lý bởi cơ chế truy vấn. Cả hai đi qua operations để truy cập backend.

## 8. Vai trò của SimpleKeyValueRepository và KeyValueOperations

`SimpleKeyValueRepository` là implementation cơ sở của repository KeyValue. Nó hiện thực các thao tác CRUD bằng cách sử dụng `KeyValueOperations` cùng metadata entity/ID.

`KeyValueOperations` là abstraction cho các thao tác trên kho key-value. Trong cấu hình thông dụng, `KeyValueTemplate` thực thi abstraction này và sử dụng `KeyValueAdapter` ở phía dưới.

```mermaid
flowchart TD
    A[CustomerRepository proxy] --> B[SimpleKeyValueRepository]
    B --> C[KeyValueOperations]
    C --> D[KeyValueTemplate]
    D --> E[MapKeyValueAdapter]
    E --> F[Concurrent Map in process]
```

Lớp repository không cần biết adapter đang dùng Map hay một backend khác. Nó gọi operations; template điều phối mapping và query; adapter thực hiện thao tác theo khả năng của backend.

Sự tách lớp này giúp thay adapter mà không nhất thiết phải thay đổi service hoặc repository interface. Tuy nhiên, khả năng truy vấn, đồng thời, độ bền và hiệu năng vẫn phụ thuộc backend mới.

## 9. Factory lấy metadata entity và ID như thế nào?

Để tạo repository đúng kiểu, Spring Data cần biết:

- Domain type: ví dụ `Customer`.
- ID type: ví dụ `String`.
- Thuộc tính được đánh dấu `@Id`.
- Keyspace của entity, khai báo bằng `@KeySpace` hoặc được xác định theo mapping convention.
- Mapping metadata cần thiết để đọc/ghi entity.

Mapping context cung cấp metadata cho factory và repository implementation. Nhờ đó, repository không phải nhận tên field ID hoặc keyspace trong từng lời gọi CRUD.

Ví dụ:

```java
@KeySpace("customers")
public class Customer {

    @Id
    private String id;

    private String name;
}

public interface CustomerRepository
        extends KeyValueRepository<Customer, String> {
}
```

Với khai báo này, repository có domain type `Customer`, ID type `String` và metadata định danh đến từ `@Id`. Nếu generic ID không khớp kiểu thuộc tính ID, lỗi có thể xuất hiện khi biên dịch hoặc khi mapping/tra cứu tùy cách sử dụng.

## 10. Query method đi qua factory và query infrastructure

Factory không chỉ tạo base CRUD repository. Spring Data repository infrastructure còn chuẩn bị cơ chế phân giải query method. Với method như:

```java
public interface CustomerRepository
        extends KeyValueRepository<Customer, String> {

    Iterable<Customer> findByStatus(String status);
}
```

Spring Data phân tích tên method, xác định property `status` và tham số tương ứng. Query được chuyển qua query infrastructure của module KeyValue để thực thi trên operations/adapter.

Đây là lý do tên thuộc tính trong method phải khớp entity metadata. Factory và query infrastructure cần metadata để tạo điều kiện phù hợp; adapter thực hiện truy vấn theo khả năng được hỗ trợ. Không nên giả định mọi query keyword hoặc hiệu năng đều giống nhau giữa các adapter.

## 11. Vòng đời tạo repository trong ứng dụng

Có thể tóm tắt vòng đời theo trình tự:

1. Ứng dụng khởi động và đọc cấu hình `@EnableMapRepositories`.
2. Repository registrar quét package và nhận diện repository interface.
3. Spring đăng ký bean definition cho factory bean của từng repository.
4. Spring khởi tạo `KeyValueRepositoryFactoryBean` và cung cấp repository interface cùng operations cần thiết.
5. Factory bean tạo `KeyValueRepositoryFactory`.
6. Factory đọc metadata entity, chọn base implementation và cấu hình query support.
7. Factory xây dựng repository proxy.
8. Spring đưa proxy vào container; service có thể inject và sử dụng.
9. Khi service gọi repository, proxy điều phối tới base implementation hoặc query method, sau đó thao tác qua `KeyValueOperations` và adapter.

```mermaid
sequenceDiagram
    participant App as ApplicationContext
    participant Scan as Repository Registrar
    participant FB as KeyValueRepositoryFactoryBean
    participant F as KeyValueRepositoryFactory
    participant P as Repository Proxy
    participant Ops as KeyValueOperations
    participant A as KeyValueAdapter
    App->>Scan: Process @EnableMapRepositories
    Scan->>App: Register repository FactoryBean definition
    App->>FB: Instantiate and configure
    FB->>F: Create repository factory
    F->>F: Resolve entity metadata and query support
    F->>P: Build repository proxy
    P-->>App: Expose repository bean
    App->>P: Inject into service
    P->>Ops: Execute CRUD/query operation
    Ops->>A: Access key-value store
```

Factory chỉ cần tạo repository một lần trong quá trình khởi tạo bean. Các request nghiệp vụ sau đó dùng proxy đã được Spring quản lý; không tạo factory mới cho mỗi lần gọi `save` hoặc `findById`.

## 12. Vì sao không nên tự khởi tạo FactoryBean hoặc Factory?

Trong ứng dụng thông thường, không nên tự viết:

```java
// Không phải cách cấu hình repository thông thường
KeyValueRepositoryFactory factory =
        new KeyValueRepositoryFactory(keyValueOperations);
```

Việc tự tạo factory bỏ qua phần tích hợp mà Spring Data repository infrastructure cung cấp, chẳng hạn repository scanning, cấu hình bean, lifecycle, query lookup strategy và các thành phần proxy. Factory cũng cần metadata và cấu hình nhất quán với context đang chạy.

Hãy để `@EnableMapRepositories` hoặc cơ chế auto-configuration phù hợp quản lý việc đăng ký repository. Chỉ tùy biến factory bean/factory khi có yêu cầu hạ tầng cụ thể và đã kiểm tra extension point của phiên bản Spring Data đang dùng.

## 13. Khi nào cần tùy biến repository factory?

Phần lớn ứng dụng chỉ cần khai báo repository interface và cấu hình template. Tùy biến factory chỉ nên cân nhắc khi cần thay đổi cách repository được tạo, ví dụ:

- Dùng base repository implementation riêng cho một nhóm repository.
- Bổ sung hành vi dùng chung mà repository fragments không đáp ứng phù hợp.
- Thay đổi cách tạo entity information hoặc tích hợp metadata đặc thù.
- Tích hợp một query execution strategy tùy chỉnh được framework hỗ trợ.

Nếu chỉ cần thêm một thao tác nghiệp vụ cho một repository, repository fragment hoặc custom implementation thường là hướng dễ kiểm soát hơn việc thay factory toàn cục.

Khi tùy biến, cần xác minh:

1. Factory bean được registrar sử dụng có thể được thay thế qua extension point chính thức hay không.
2. Constructor và phương thức factory có thay đổi giữa các phiên bản Spring Data hay không.
3. Base implementation tùy chỉnh vẫn dùng đúng `KeyValueOperations` và mapping metadata.
4. Query method, repository fragments và các advisor Spring vẫn hoạt động.
5. Cấu hình nhiều template có gắn đúng repository với đúng operations hay không.

## 14. Lỗi thường gặp trong quá trình tạo Repository

| Biểu hiện | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Không tìm thấy repository bean | Package scan sai hoặc chưa bật repository scanning | Kiểm tra `@EnableMapRepositories` và `basePackages` |
| Factory bean không khởi tạo được | Template/operations chưa được đăng ký hoặc bean ref sai | Kiểm tra `keyValueTemplateRef` và bean `KeyValueOperations` |
| Repository thao tác nhầm backend | Nhiều template nhưng repository gắn sai template | Kiểm tra cấu hình repository và tên template |
| Lỗi metadata entity | Thiếu hoặc sai `@Id`, entity mapping không hợp lệ | Kiểm tra entity class, ID type và keyspace |
| Query method không được phân giải | Property hoặc chữ ký method không hợp lệ | Đối chiếu tên property, kiểu tham số và query support |
| Tùy biến base class không có hiệu lực | Factory bean/factory được registrar dùng không phải cấu hình mong muốn | Kiểm tra extension point và cấu hình repository thực tế |

Khi điều tra lỗi, hãy đi theo luồng từ ngoài vào trong: repository scanning, factory bean, factory, repository proxy, operations, template và adapter. Cách này giúp xác định lỗi nằm ở khâu đăng ký bean, tạo proxy, mapping hay lưu trữ.

## 15. Checklist hiểu và cấu hình đúng hai lớp Factory

| Câu hỏi | Điều cần xác nhận |
|---|---|
| Repository interface đã được quét chưa? | Đúng package và đúng annotation enable repositories |
| Factory bean nào được đăng ký? | Hạ tầng KeyValue/Map dùng factory bean phù hợp |
| Factory nhận operations nào? | Đúng `KeyValueOperations`/template của repository |
| Base implementation là gì? | Repository CRUD dùng implementation KeyValue phù hợp |
| Metadata entity có đủ không? | Domain type, ID, keyspace và mapping hợp lệ |
| Query method được xử lý thế nào? | Query infrastructure nhận đúng property và tham số |
| Proxy đã được inject chưa? | Service nhận repository bean do Spring quản lý |
| Adapter đang trỏ tới đâu? | Đúng Map hoặc backend được cấu hình |

`KeyValueRepositoryFactoryBean` và `KeyValueRepositoryFactory` là hai mắt xích trong quá trình Spring Data tạo repository. Factory bean tích hợp repository với Spring container; factory chuyên biệt xây dựng proxy dựa trên metadata entity và `KeyValueOperations`. Hiểu ranh giới này giúp lần theo luồng từ interface repository tới CRUD/query implementation và adapter, đồng thời biết nên cấu hình ở repository scanning, template hay extension point khi cần thay đổi hành vi.
