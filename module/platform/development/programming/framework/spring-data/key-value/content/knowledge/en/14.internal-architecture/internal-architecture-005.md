# Phân giải ID, kiểu dữ liệu và keyspace từ metadata

Khi một thao tác Spring Data KeyValue nhận entity hoặc kiểu entity, framework cần biết ba thông tin trước khi gọi adapter: **kiểu dữ liệu cần làm việc**, **thuộc tính định danh và giá trị ID**, cùng **keyspace chứa entity**. Những thông tin này được mô tả trong mapping metadata và được cung cấp qua `KeyValueMappingContext`, `KeyValuePersistentEntity` và `KeyValuePersistentProperty`.

Nhờ metadata, repository có thể nhận `Customer` và `String` qua generic, còn `KeyValueTemplate` có thể nhận `Customer.class` cùng một ID. Ứng dụng không phải truyền tên thuộc tính ID hay keyspace trong từng thao tác thông thường. Template dùng metadata để xác định địa chỉ logic `(keyspace, ID)`, sau đó giao việc đọc hoặc ghi value cho adapter.

## Địa chỉ dữ liệu được tạo từ đâu?

Một entity trong kho key–value được định vị bằng cặp keyspace và key:

```text
KeyValue store
└── keyspace: customers
    ├── key: C-100  -> Customer
    └── key: C-101  -> Customer
```

Trong mô hình này:

- **Kiểu entity** cho biết ứng dụng muốn đọc hoặc ghi loại đối tượng nào.
- **ID property** là thuộc tính định danh được mapping metadata nhận diện.
- **ID value** là giá trị thực tế đọc từ entity hoặc được caller truyền tường minh.
- **Keyspace** là namespace được phân giải từ metadata hoặc resolver.
- **Adapter** sử dụng keyspace, key và value để thao tác với cấu trúc lưu trữ.

Hai entity có cùng ID vẫn có thể nằm độc lập nếu keyspace khác nhau. Nếu cả keyspace và ID cùng trùng, chúng cùng chỉ đến một vị trí logic; hành vi ghi đè hay từ chối phụ thuộc adapter/backend.

## Entity khai báo metadata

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
}
```

`@Id` của Spring Data đánh dấu thuộc tính định danh. `@KeySpace("customers")` cung cấp tên namespace tường minh cho entity. Hai annotation giải quyết hai câu hỏi khác nhau: `@Id` xác định key của một entity; `@KeySpace` xác định vùng dữ liệu chứa key đó.

Repository thể hiện kiểu domain và kiểu ID trong khai báo generic:

```java
import org.springframework.data.keyvalue.repository.KeyValueRepository;

public interface CustomerRepository
        extends KeyValueRepository<Customer, String> {
}
```

Ở đây, `Customer` là domain type và `String` là ID type. Kiểu ID trong repository cần khớp với kiểu của thuộc tính ID trong metadata. Nếu entity dùng `UUID` nhưng repository khai báo `String`, ứng dụng cần một thiết kế chuyển đổi rõ ràng; không nên dựa vào ép kiểu ngầm.

## KeyValueMappingContext tạo và quản lý metadata

`KeyValueMappingContext` là implementation của Spring Data `MappingContext` dành cho mô hình KeyValue. Nó mở rộng `AbstractMappingContext` và dùng hai abstraction chuyên biệt:

| Thành phần | Vai trò |
|---|---|
| `KeyValueMappingContext` | Quản lý metadata của các kiểu entity mà ứng dụng sử dụng |
| `KeyValuePersistentEntity` | Mô tả một kiểu entity, bao gồm thuộc tính ID và keyspace |
| `KeyValuePersistentProperty` | Mô tả từng thuộc tính của entity, gồm tên, kiểu Java và annotation |
| `KeySpaceResolver` | Xác định keyspace cho một kiểu entity theo quy tắc được cấu hình |

Khi cần metadata của một kiểu, mapping context tạo persistent entity từ `TypeInformation`. Trong quá trình đó, nó tạo các persistent property tương ứng cho những thuộc tính mà mapping xem là thuộc tính lưu trữ. Metadata sau khi được tạo được quản lý trong mapping context để các thao tác tiếp theo có thể sử dụng lại.

`BasicKeyValuePersistentEntity` là implementation của `KeyValuePersistentEntity`, kế thừa `BasicPersistentEntity` của Spring Data Commons. `KeyValuePersistentProperty` kế thừa `AnnotationBasedPersistentProperty`, nhờ đó metadata thuộc tính có thể nhận diện annotation và cung cấp thông tin về kiểu, accessor và vai trò ID.

## PersistentEntity và PersistentProperty cung cấp gì?

`KeyValuePersistentEntity` mở rộng abstraction `PersistentEntity` và bổ sung thông tin keyspace. Các API metadata quan trọng gồm:

| API | Thông tin |
|---|---|
| `getType()` | Kiểu Java của entity |
| `getTypeInformation()` | `TypeInformation` mô tả kiểu entity |
| `getIdProperty()` | Thuộc tính ID, có thể null nếu không có |
| `getRequiredIdProperty()` | Thuộc tính ID bắt buộc; báo lỗi nếu không có |
| `getIdentifierAccessor(bean)` | Accessor đọc giá trị ID từ một object |
| `getKeySpace()` | Keyspace của entity, có thể null |
| `getRequiredKeySpace()` | Keyspace bắt buộc; ném `IllegalStateException` nếu chưa được xác định |

`KeyValuePersistentProperty` cung cấp metadata cho từng property, chẳng hạn:

- Tên property và kiểu Java.
- `TypeInformation` của property, bao gồm thông tin kiểu tổng quát khi có.
- Annotation được đặt trên property.
- Property có phải ID, version, transient hay association không.
- Cách đọc/ghi giá trị thông qua property accessor.

Việc phân biệt `getIdProperty()` và `getIdentifierAccessor(bean)` rất quan trọng. Phương thức đầu trả về metadata mô tả *thuộc tính nào* là ID; phương thức sau đọc *giá trị ID cụ thể* từ một entity instance.

## Phân giải ID và kiểu dữ liệu

Khi mapping context đã có metadata của `Customer`, framework có thể xác định thuộc tính ID và kiểu của nó:

1. `KeyValuePersistentEntity` đại diện cho kiểu `Customer`.
2. `getRequiredIdProperty()` trả về metadata của thuộc tính được nhận diện là ID.
3. `KeyValuePersistentProperty.getType()` cho biết kiểu Java của thuộc tính, ví dụ `String.class`.
4. `getIdentifierAccessor(customer).getIdentifier()` đọc giá trị ID thực tế, ví dụ `"C-100"`.

Đối với repository, generic ID type là một phần của hợp đồng API mà caller sử dụng. Đối với template, tham số `Class<T>` xác định kiểu entity còn ID được truyền dưới dạng object. Dù đi theo đường nào, metadata entity vẫn là nguồn để xác định thuộc tính ID và keyspace.

Nếu entity chưa có ID và ứng dụng gọi overload chèn entity để template tự xử lý, `IdentifierGenerator` có thể tạo giá trị theo kiểu của ID property. Generator nhận `TypeInformation` của ID property; nó không quyết định keyspace. Nếu caller truyền ID tường minh qua `insert(id, entity)`, giá trị caller cung cấp được dùng làm key. Nên giữ giá trị đó đồng nhất với thuộc tính `@Id` trên entity để các thao tác sau không định vị hai key khác nhau.

## Phân giải keyspace bằng KeySpaceResolver

`KeySpaceResolver` nhận kiểu entity và trả về tên keyspace cần sử dụng:

`KeySpaceResolver` có phương thức `resolveKeySpace(Class<?> type)`. Phương thức nhận kiểu entity và trả về tên keyspace dạng `String`; hợp đồng cho phép kết quả null nếu không xác định được namespace.

Các implementation dựng sẵn gồm:

| Resolver | Quy tắc |
|---|---|
| `AnnotationBasedKeySpaceResolver` | Tìm `@KeySpace` được khai báo trực tiếp hoặc qua meta-annotation; nếu không tìm thấy, dùng `Class.getName()` |
| `ClassNameKeySpaceResolver` | Dùng `Class.getName()` làm keyspace |
| `PrefixKeyspaceResolver` | Thêm prefix tĩnh vào kết quả của resolver delegate |

Với fallback dựa trên `Class.getName()`, keyspace mặc định là tên lớp đầy đủ gồm package, ví dụ `com.example.customer.Customer`, không phải chỉ tên đơn giản `Customer`. Vì vậy, thay đổi package hoặc tên lớp có thể thay đổi namespace mặc định. Khi cần giữ namespace ổn định qua refactor, nên khai báo `@KeySpace` tường minh.

`KeyValuePersistentEntity.getKeySpace()` trả về keyspace đã gắn với entity metadata. API này có thể trả về null nếu không xác định được keyspace. Từ Spring Data KeyValue 4.0, `getRequiredKeySpace()` cung cấp cách truy cập bắt buộc và ném `IllegalStateException` nếu metadata không có keyspace.

### Tùy chỉnh resolver

`KeyValueMappingContext` cho phép cấu hình `KeySpaceResolver` qua `setKeySpaceResolver(...)`. Ví dụ:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.keyvalue.core.KeyValueAdapter;
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.data.keyvalue.core.KeyValueTemplate;
import org.springframework.data.keyvalue.core.mapping.AnnotationBasedKeySpaceResolver;
import org.springframework.data.keyvalue.core.mapping.PrefixKeyspaceResolver;
import org.springframework.data.keyvalue.core.mapping.context.KeyValueMappingContext;

@Configuration
class KeyValueConfiguration {

    @Bean
    KeyValueOperations keyValueOperations(KeyValueAdapter adapter) {
        KeyValueMappingContext<?, ?> mappingContext =
                new KeyValueMappingContext<>();

        mappingContext.setKeySpaceResolver(
                new PrefixKeyspaceResolver(
                        "catalog:",
                        AnnotationBasedKeySpaceResolver.INSTANCE
                )
        );

        return new KeyValueTemplate(adapter, mappingContext);
    }
}
~~~

Resolver tùy chỉnh cần trả về tên ổn định, không rỗng và phù hợp với quy tắc namespace của adapter. Tài liệu API hiện hành lưu ý rằng việc cấu hình resolver qua `setKeySpaceResolver` sẽ tắt khả năng đánh giá SpEL của mapping context. Nếu dùng biểu thức trong giá trị `@KeySpace`, hãy kiểm tra cách cấu hình resolver và phiên bản Spring Data đang sử dụng trước khi kết hợp hai cơ chế.

## Luồng metadata từ Repository hoặc Template tới Adapter

Repository và template có đầu vào khác nhau, nhưng cuối cùng đều dựa trên metadata để định vị dữ liệu:

~~~mermaid
flowchart TD
    A["Repository<Customer, String> hoặc Customer.class"] --> B["KeyValueMappingContext"]
    B --> C["KeyValuePersistentEntity<Customer>"]
    C --> D["KeyValuePersistentProperty: ID"]
    C --> E["KeySpaceResolver / @KeySpace"]
    D --> F["IdentifierAccessor đọc ID"]
    E --> G["Keyspace"]
    F --> H["Cặp (keyspace, ID)"]
    G --> H
    H --> I["KeyValueTemplate / KeyValueOperations"]
    I --> J["KeyValueAdapter"]
    J --> K["Kho key-value"]
~~~

Luồng đọc theo ID có thể diễn giải như sau:

1. Caller gọi `findById(id)` trên repository hoặc `findById(id, Customer.class)` trên template.
2. Kiểu `Customer` được dùng để lấy persistent entity từ mapping context.
3. Metadata cung cấp keyspace; ID caller truyền vào là key.
4. Template chuyển cặp keyspace/key tới adapter.
5. Adapter đọc value; tầng mapping trả kết quả về đúng kiểu entity được yêu cầu.

Luồng ghi entity cũng dùng cùng metadata:

1. Template lấy persistent entity metadata từ kiểu object.
2. Identifier accessor đọc ID property.
3. Nếu thao tác chèn cần sinh ID và ID chưa có, generator được cấu hình có thể tạo ID theo kiểu property.
4. Persistent entity cung cấp keyspace.
5. Template gọi adapter với keyspace, key và value.

Vì vậy, cùng một entity type và cùng một ID phải được phân giải nhất quán ở thao tác ghi, đọc, cập nhật và xóa.

## Quan sát metadata qua KeyValueOperations

`KeyValueOperations` cung cấp `getMappingContext()`, vì vậy có thể kiểm tra metadata đang được template sử dụng. Ví dụ:

~~~java
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.data.keyvalue.core.mapping.KeyValuePersistentEntity;
import org.springframework.data.mapping.PersistentEntity;
import org.springframework.data.mapping.PersistentProperty;

public void inspect(Customer customer, KeyValueOperations operations) {

    PersistentEntity<?, ?> persistentEntity =
            operations.getMappingContext()
                    .getRequiredPersistentEntity(Customer.class);

    PersistentProperty<?> idProperty =
            persistentEntity.getRequiredIdProperty();

    Object id = persistentEntity
            .getIdentifierAccessor(customer)
            .getIdentifier();

    KeyValuePersistentEntity<?, ?> keyValueEntity =
            (KeyValuePersistentEntity<?, ?>) persistentEntity;

    String keySpace = keyValueEntity.getRequiredKeySpace();

    System.out.println("Domain type: " + persistentEntity.getType().getName());
    System.out.println("ID property: " + idProperty.getName());
    System.out.println("ID Java type: " + idProperty.getType().getName());
    System.out.println("ID value: " + id);
    System.out.println("Keyspace: " + keySpace);
}
~~~

Đoạn mã này dùng chính mapping context của `KeyValueOperations`, nhờ đó kết quả phản ánh cấu hình template hiện tại. Trong ứng dụng thông thường không cần tự gọi metadata cho mọi thao tác; ví dụ chỉ hữu ích khi kiểm tra mapping, viết extension hoặc chẩn đoán lỗi.

## Metadata của Repository và Template có gì khác nhau?

| Đường truy cập | Thông tin caller cung cấp | Metadata được dùng |
|---|---|---|
| `CustomerRepository extends KeyValueRepository<Customer, String>` | Domain type và ID type qua generic | Repository infrastructure dùng mapping context để lấy persistent entity, ID property và keyspace |
| `operations.findById(id, Customer.class)` | Giá trị ID và domain type | Template dùng domain type để phân giải metadata và keyspace |
| `operations.insert(customer)` | Entity instance | Template đọc ID property, có thể gọi generator nếu cần, rồi lấy keyspace |
| `operations.insert(id, customer)` | ID tường minh và entity | Template dùng ID caller cung cấp làm key, đồng thời dùng kiểu entity để lấy metadata/keyspace |

Repository generic giúp compiler kiểm tra kiểu ID mà code nghiệp vụ sử dụng. Template API linh hoạt hơn vì ID nhận dưới dạng `Object`, do đó caller cần bảo đảm kiểu ID tương thích với metadata của entity.

## Những lỗi thường gặp khi phân giải metadata

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Không tìm thấy entity dù ID đúng | Kiểu entity hoặc keyspace lúc đọc khác lúc ghi | Kiểm tra domain type, `@KeySpace` và resolver |
| Lỗi khi đọc ID | Entity thiếu ID property hoặc accessor không đọc được giá trị | Kiểm tra `@Id`, `getIdProperty()` và property accessor |
| Generic repository không nhất quán | ID type của repository khác kiểu property ID | So sánh generic thứ hai với `PersistentProperty.getType()` |
| Keyspace thay đổi sau refactor | Resolver fallback dựa trên tên đầy đủ của class | Kiểm tra `Class.getName()` và cân nhắc `@KeySpace` tường minh |
| `getRequiredKeySpace()` ném lỗi | Resolver hoặc metadata không cung cấp keyspace | Kiểm tra resolver đang cấu hình và kết quả `getKeySpace()` |
| Template và repository thấy dữ liệu khác nhau | Hai thành phần dùng mapping context hoặc adapter/store khác nhau | Kiểm tra bean `KeyValueOperations`, template và adapter được inject |
| Ghi bằng ID tường minh nhưng đọc theo ID entity không thấy | ID truyền vào khác giá trị trong thuộc tính `@Id` | Đồng bộ storage key và ID trong object |

Khi debug, nên ghi nhận domain type, tên ID property, kiểu ID, giá trị ID và keyspace đã phân giải. Tránh ghi toàn bộ entity nếu value chứa dữ liệu nhạy cảm.

## Kiểm thử metadata

Một bộ kiểm thử mapping nên xác minh cả thông tin tĩnh lẫn kết quả truy cập thực tế:

1. `Customer.class` được mapping context nhận diện thành persistent entity.
2. `getRequiredIdProperty()` trả về property `id`.
3. Kiểu của ID property khớp generic ID type trong repository.
4. `@KeySpace("customers")` được resolver phân giải thành `customers`.
5. Entity không có `@KeySpace` dùng đúng fallback resolver được cấu hình.
6. ID đọc từ identifier accessor bằng giá trị mong đợi trên object.
7. Ghi entity rồi đọc lại bằng cùng domain type và ID trả về đúng value.
8. Nếu thay resolver hoặc keyspace, kiểm thử xác nhận namespace mới và kế hoạch migration dữ liệu cũ.

Unit test cho mapping context giúp kiểm tra metadata; integration test với template và adapter xác nhận metadata thực sự điều khiển địa chỉ lưu trữ. Không dùng kết quả từ một Map adapter để kết luận backend khác có cùng hành vi hoặc độ bền.

## Kết luận

`KeyValueMappingContext` quản lý metadata; `KeyValuePersistentEntity` mô tả domain type, ID và keyspace; `KeyValuePersistentProperty` mô tả từng thuộc tính và kiểu dữ liệu; `KeySpaceResolver` quyết định namespace. Repository và template sử dụng các thông tin đó để tạo địa chỉ logic `(keyspace, ID)` rồi chuyển thao tác tới adapter. Hiểu đúng từng lớp giúp chẩn đoán lỗi ID, kiểu generic, resolver và namespace, đồng thời tránh thay đổi keyspace mà không có kế hoạch migration.

## Tài liệu tham khảo

- [KeyValueMappingContext API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/mapping/context/KeyValueMappingContext.html)
- [KeyValuePersistentEntity API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/mapping/KeyValuePersistentEntity.html)
- [BasicKeyValuePersistentEntity API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/mapping/BasicKeyValuePersistentEntity.html)
- [KeyValuePersistentProperty API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/mapping/KeyValuePersistentProperty.html)
- [KeySpaceResolver API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/mapping/KeySpaceResolver.html)
- [AnnotationBasedKeySpaceResolver API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/mapping/AnnotationBasedKeySpaceResolver.html)
- [KeyValueTemplate API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/KeyValueTemplate.html)
- [PersistentEntity API - Spring Data Commons](https://docs.spring.io/spring-data/commons/reference/api/java/org/springframework/data/mapping/PersistentEntity.html)
