# KeyValueMappingContext, PersistentEntity và PersistentProperty

Spring Data KeyValue cần biết cấu trúc entity trước khi có thể lưu, đọc hoặc truy vấn dữ liệu. Thông tin đó được mô tả bằng mapping metadata của Spring Data Commons. Ba abstraction quan trọng là **MappingContext**, **PersistentEntity** và **PersistentProperty**:

- **MappingContext** quản lý metadata của các kiểu entity mà ứng dụng sử dụng.
- **PersistentEntity** mô tả một kiểu entity, gồm các property được ánh xạ, thuộc tính định danh và metadata keyspace.
- **PersistentProperty** mô tả một property cụ thể, gồm tên, kiểu dữ liệu và vai trò của nó trong entity.

Trong Spring Data KeyValue, triển khai chuyên biệt là `KeyValueMappingContext`, `KeyValuePersistentEntity` và `KeyValuePersistentProperty`. Chúng cung cấp metadata cho `KeyValueTemplate`, repository infrastructure, converter và query engine.

Các abstraction này không lưu dữ liệu nghiệp vụ. Chúng mô tả cách Spring Data hiểu entity. Adapter như `MapKeyValueAdapter` mới chịu trách nhiệm lưu trữ thực tế; backend và adapter quyết định dữ liệu nằm trong Map của JVM hay một hệ thống lưu trữ khác.

## 1. Vai trò của ba abstraction

Có thể xem ba thành phần theo mối quan hệ sau:

```mermaid
flowchart TD
    A["Entity class: Customer"]
    B["KeyValueMappingContext"]
    C["KeyValuePersistentEntity<Customer>"]
    D["KeyValuePersistentProperty"]
    E["KeyValueTemplate / Repository"]
    F["Mapping và query infrastructure"]
    G["KeyValueAdapter"]
    H["Map hoặc backend lưu trữ"]

    A --> B
    B --> C
    C --> D
    C --> E
    D --> F
    E --> F
    F --> G
    G --> H
```

| Thành phần | Câu hỏi mà nó trả lời | Ví dụ |
|---|---|---|
| `KeyValueMappingContext` | Spring Data quản lý metadata cho những entity nào? | Metadata của Customer, Order |
| `KeyValuePersistentEntity` | Entity này có keyspace và định danh ra sao? | Customer thuộc keyspace customers, ID là id |
| `KeyValuePersistentProperty` | Property này có tên, kiểu và vai trò gì? | email là String, id là property định danh |

MappingContext quản lý và tra cứu metadata theo kiểu entity. PersistentEntity là mô tả metadata ở cấp lớp. PersistentProperty là mô tả metadata ở cấp thuộc tính. Tách riêng ba trách nhiệm giúp Spring Data có thể dùng cùng một mô hình mapping cho nhiều thao tác và nhiều adapter.

## 2. Entity cung cấp metadata đầu vào

Giả sử ứng dụng có entity Customer:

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

Các annotation cung cấp metadata:

- `@KeySpace("customers")` khai báo keyspace logic cho entity.
- `@Id` đánh dấu property định danh.
- Các property còn lại mô tả dữ liệu của entity theo quy tắc mapping của Spring Data.

Trong mô hình này, cặp keyspace và ID tạo thành định danh logic của một bản ghi. Ví dụ `("customers", "cus-001")`. Keyspace cho biết nhóm dữ liệu; ID phân biệt entity bên trong nhóm đó.

`@Id` ở đây là annotation của Spring Data Commons (`org.springframework.data.annotation.Id`). Không nhầm nó với annotation `jakarta.persistence.Id` của JPA khi đang dùng Spring Data KeyValue.

## 3. KeyValueMappingContext quản lý metadata entity

`KeyValueMappingContext` là triển khai MappingContext dành cho Spring Data KeyValue. Nó quản lý metadata cho các kiểu entity theo mô hình KeyValue, bao gồm keyspace và các property của entity.

Khi một thành phần yêu cầu metadata cho một kiểu, MappingContext có thể tạo hoặc trả về metadata tương ứng. Metadata được quản lý để các thành phần mapping khác dùng chung thay vì mỗi service tự phân tích annotation.

Ví dụ tạo context và yêu cầu metadata:

```java
import org.springframework.data.keyvalue.core.mapping.KeyValueMappingContext;
import org.springframework.data.keyvalue.core.mapping.KeyValuePersistentEntity;

KeyValueMappingContext mappingContext =
        new KeyValueMappingContext();

KeyValuePersistentEntity<?> entity =
        mappingContext.getRequiredPersistentEntity(Customer.class);
```

`getRequiredPersistentEntity(Customer.class)` yêu cầu metadata của Customer và trả về persistent entity. Nếu kiểu không thể được quản lý theo mapping context, phương thức required sẽ báo lỗi thay vì âm thầm trả về một metadata không tồn tại.

Trong ứng dụng Spring, MappingContext thường được quản lý như một bean trong hạ tầng Spring Data. Nếu bật Map repositories bằng cấu hình chuyên biệt, repository infrastructure sẽ thiết lập các thành phần mapping cần thiết. Không nên tạo thêm một MappingContext độc lập trong từng service nếu mục tiêu chỉ là đọc metadata, vì các context khác nhau có thể giữ trạng thái metadata và cấu hình mapping riêng.

## 4. PersistentEntity mô tả entity ở cấp lớp

`KeyValuePersistentEntity` là metadata chuyên biệt cho entity của Spring Data KeyValue. Nó kế thừa mô hình persistent entity chung của Spring Data và bổ sung thông tin cần thiết cho key-value storage, nổi bật là keyspace.

Từ persistent entity, ứng dụng hoặc hạ tầng có thể tra cứu:

- Kiểu Java được mô tả.
- Keyspace của entity.
- Property định danh.
- Các persistent property.
- Property theo tên.
- Metadata phiên bản hoặc các metadata mapping khác nếu kiểu entity hỗ trợ.

Ví dụ đọc kiểu entity, keyspace và ID property:

```java
import org.springframework.data.mapping.PersistentProperty;
import org.springframework.data.keyvalue.core.mapping.KeyValueMappingContext;
import org.springframework.data.keyvalue.core.mapping.KeyValuePersistentEntity;

KeyValuePersistentEntity<?> entity =
        mappingContext.getRequiredPersistentEntity(Customer.class);

String typeName = entity.getType().getName();
String keyspace = entity.getKeySpace();

PersistentProperty<?> idProperty = entity.getIdProperty();

String idPropertyName =
        idProperty == null ? null : idProperty.getName();
```

Kết quả mong đợi về mặt ý nghĩa:

| Giá trị | Kết quả |
|---|---|
| typeName | Tên đầy đủ của lớp Customer |
| keyspace | customers |
| idPropertyName | id |

Ví dụ dùng `getKeySpace()` để đọc keyspace từ metadata. Nếu dự án sử dụng phiên bản Spring Data có chữ ký API khác, hãy đối chiếu Javadoc đúng phiên bản mà BOM đang quản lý.

PersistentEntity mô tả cách entity được ánh xạ; nó không phải một bản ghi Customer và không chứa giá trị name hay email của một khách hàng cụ thể.

## 5. PersistentProperty mô tả property ở cấp thuộc tính

`KeyValuePersistentProperty` là abstraction chuyên biệt của KeyValue cho metadata property. Nó dựa trên mô hình `PersistentProperty` chung của Spring Data.

Metadata property có thể cho biết:

- Tên property trong mô hình Java.
- Kiểu property.
- Property có phải ID hay không.
- Property có bị loại khỏi mapping hay không.
- Property có phải property của entity liên quan hay không.
- Annotation và thông tin truy cập mà mapping infrastructure cần.

Ví dụ đọc metadata của property:

```java
import org.springframework.data.mapping.PersistentProperty;

PersistentProperty<?> emailProperty =
        entity.getPersistentProperty("email");

if (emailProperty != null) {
    String propertyName = emailProperty.getName();
    Class<?> propertyType = emailProperty.getType();
    boolean isId = emailProperty.isIdProperty();
}
```

Trong ví dụ, `emailProperty` mô tả property email của Customer. Ta có thể dùng metadata này để xây dựng công cụ kiểm tra entity hoặc tạo thông tin chẩn đoán.

Đọc property metadata khác với đọc giá trị property trên một object. `emailProperty.getType()` trả về kiểu Java của property, không trả về email của một Customer cụ thể. Muốn đọc giá trị trên object, cần dùng accessor/converter hoặc API mapping phù hợp.

## 6. Duyệt các persistent property

PersistentEntity cung cấp API để duyệt các property mà Spring Data nhận diện trong entity. Có thể dùng `doWithProperties(...)` để thực hiện một hành động trên từng property.

Ví dụ:

```java
entity.doWithProperties(property -> {
    System.out.println(
            property.getName() + " : " + property.getType().getSimpleName()
    );
});
```

Với Customer, kết quả có thể liệt kê các property persistent như id, name và email, tùy cấu hình mapping và annotation trên entity.

Không nên giả định mọi field Java đều trở thành persistent property. Spring Data áp dụng quy tắc mapping, loại trừ property transient và các kiểu đơn giản theo metadata của nó. Do đó, kết quả từ PersistentEntity phản ánh mô hình mapping của Spring Data, không nhất thiết trùng với danh sách field trả về từ Java Reflection.

Nếu cần tìm một property cụ thể, có thể dùng `getPersistentProperty("email")`. Nếu kết quả có thể không tồn tại, hãy kiểm tra null trước khi đọc metadata.

## 7. Annotation ảnh hưởng đến metadata

Các annotation Spring Data cung cấp tín hiệu để MappingContext xây dựng persistent entity và property metadata.

| Annotation | Phạm vi | Tác dụng chính |
|---|---|---|
| `@KeySpace` | Type | Khai báo keyspace cho entity |
| `@Id` | Property | Đánh dấu property định danh |
| `@Transient` | Property | Loại property khỏi persistent mapping |
| `@Persistent` | Type / meta-annotation | Đánh dấu metadata persistent chung |
| `@TypeAlias` | Type | Cung cấp alias cho kiểu khi mapping/conversion cần lưu thông tin type |

Ví dụ property chỉ dùng trong ứng dụng và không cần đưa vào persistent mapping:

```java
import org.springframework.data.annotation.Transient;

@Transient
private String temporaryDisplayLabel;
```

`@Transient` của Spring Data khác với `transient` keyword của Java ở mục đích metadata mapping. Khi cần Spring Data bỏ qua một property, hãy dùng annotation phù hợp trong mô hình Spring Data và kiểm tra metadata sau khi MappingContext đã phân tích entity.

`@TypeAlias` chỉ hữu ích khi cơ chế mapping/conversion có lưu hoặc đọc thông tin kiểu. Nó không thay thế keyspace và cũng không phải ID của entity.

## 8. Metadata được sử dụng bởi Template và Repository

Khi service gọi repository hoặc KeyValueTemplate, mapping metadata được dùng để hiểu kiểu entity, keyspace và property định danh. Một luồng đọc/ghi khái quát:

```mermaid
sequenceDiagram
    participant S as Service
    participant T as KeyValueTemplate
    participant M as MappingContext
    participant A as KeyValueAdapter
    participant B as Backend

    S->>T: save / findById
    T->>M: lấy metadata của Customer
    M-->>T: keyspace, ID property, property metadata
    T->>A: thao tác theo keyspace + ID
    A->>B: lưu hoặc đọc dữ liệu
    B-->>A: kết quả
    A-->>T: entity/dữ liệu
    T-->>S: kết quả thao tác
```

Repository cung cấp API theo entity. KeyValueTemplate thực hiện thao tác ở mức template. Cả hai sử dụng mapping infrastructure để xác định metadata và làm việc với adapter.

Ví dụ repository:

```java
import org.springframework.data.keyvalue.repository.KeyValueRepository;

public interface CustomerRepository
        extends KeyValueRepository<Customer, String> {
}
```

Ví dụ thao tác đọc bằng template:

```java
Customer customer =
        operations.findById("cus-001", Customer.class);
```

Template nhận kiểu entity để có thể tra cứu metadata. Repository đã biết entity và kiểu ID từ generic, nên người gọi không cần truyền class ở mỗi thao tác.

## 9. MappingContext không phải adapter hay database

Cần giữ ranh giới giữa metadata và lưu trữ:

| Thành phần | Chứa metadata? | Lưu dữ liệu nghiệp vụ? | Vai trò |
|---|---:|---:|---|
| KeyValueMappingContext | Có | Không | Quản lý mapping metadata |
| KeyValuePersistentEntity | Có | Không | Mô tả một entity |
| KeyValuePersistentProperty | Có | Không | Mô tả một property |
| KeyValueTemplate | Sử dụng metadata | Không trực tiếp | Điều phối thao tác |
| KeyValueAdapter | Không phải mapping context | Có, thông qua backend | Thực hiện thao tác lưu trữ |
| MapKeyValueAdapter | Dùng metadata qua hạ tầng | Có, trong Map JVM | Adapter lưu trong bộ nhớ |
| Database key-value | Không phải mapping metadata Spring | Có | Hệ thống lưu trữ thực tế |

Khi dùng `MapKeyValueAdapter`, dữ liệu nằm trong bộ nhớ của JVM và mất khi tiến trình kết thúc. MappingContext vẫn có thể mô tả Customer sau khi Map đã rỗng; metadata entity không biến mất chỉ vì dữ liệu nghiệp vụ không còn trong adapter.

Nếu thay adapter bằng một backend có độ bền, metadata mapping vẫn mô tả entity, còn backend quyết định cách lưu vật lý và chính sách phục hồi. Không nên suy luận độ bền dữ liệu từ việc ứng dụng có MappingContext hoặc PersistentEntity.

## 10. Vòng đời và hiệu năng của metadata

MappingContext thường được quản lý theo vòng đời ApplicationContext. Khi Spring tạo và sử dụng metadata, nó có thể giữ metadata để tái sử dụng cho những thao tác sau. Vì vậy, không nên tạo MappingContext mới cho từng request.

Một số nguyên tắc:

- Dùng bean MappingContext được repository/template infrastructure quản lý nếu có.
- Nếu cần truy cập metadata trong thành phần riêng, inject MappingContext hiện có.
- Không thay đổi cấu trúc entity hoặc annotation khi ứng dụng đang chạy.
- Tránh quét metadata lặp lại bằng reflection ở mỗi lần đọc/ghi.
- Chỉ thêm entity vào cấu hình khởi tạo trước nếu phiên bản và cấu hình module hỗ trợ cơ chế đó.
- Đo thời gian khởi tạo khi ứng dụng có số lượng entity rất lớn.

Metadata được tái sử dụng giúp giảm công việc phân tích kiểu và annotation. Tuy nhiên, MappingContext không thay thế cache entity hoặc cache kết quả truy vấn.

## 11. Mở rộng MappingContext có kiểm soát

Thông thường, ứng dụng không cần kế thừa MappingContext. Hãy dùng API metadata công khai trước khi nghĩ đến việc thay đổi hạ tầng mapping.

Một số tình huống có thể cần mở rộng:

- Công cụ kiểm tra entity để phát hiện thiếu ID hoặc keyspace.
- Sinh tài liệu metadata cho các entity trong ứng dụng.
- Tạo validation quy ước tên keyspace và property.
- Tích hợp converter hoặc mapping behavior đặc thù.
- Hỗ trợ adapter mới cần đọc metadata của entity.

Ví dụ một component kiểm tra entity:

```java
import org.springframework.data.keyvalue.core.mapping.KeyValueMappingContext;
import org.springframework.data.keyvalue.core.mapping.KeyValuePersistentEntity;
import org.springframework.stereotype.Component;

@Component
public class EntityMetadataValidator {

    private final KeyValueMappingContext mappingContext;

    public EntityMetadataValidator(KeyValueMappingContext mappingContext) {
        this.mappingContext = mappingContext;
    }

    public void validate(Class<?> type) {
        KeyValuePersistentEntity<?> entity =
                mappingContext.getRequiredPersistentEntity(type);

        if (entity.getKeySpace() == null
                || entity.getKeySpace().isBlank()) {
            throw new IllegalStateException(
                    "Missing keyspace for " + type.getName()
            );
        }

        if (entity.getIdProperty() == null) {
            throw new IllegalStateException(
                    "Missing @Id property for " + type.getName()
            );
        }
    }
}
```

Đây là ví dụ về validation quy ước ở tầng ứng dụng. Không phải mọi store hoặc phiên bản đều yêu cầu keyspace phải khai báo tường minh theo cách này; nếu dự án có resolver mặc định thì validator cần phản ánh đúng quy tắc đó. Hãy tránh áp đặt quy ước riêng lên toàn bộ entity nếu backend có cơ chế hợp lệ khác.

Không nên sửa trực tiếp PersistentEntity hoặc PersistentProperty để ép metadata thay đổi sau khi context đã xây dựng. Nếu cần quy tắc mapping khác, hãy xem xét annotation, converter, custom resolver hoặc extension point được phiên bản Spring Data hỗ trợ.

## 12. Kiểm thử metadata

Metadata có thể được kiểm thử độc lập với adapter. Điều này giúp phát hiện lỗi annotation và cấu trúc entity trước khi chạy test lưu trữ.

Ví dụ:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;

import org.junit.jupiter.api.Test;
import org.springframework.data.mapping.PersistentProperty;
import org.springframework.data.keyvalue.core.mapping.KeyValueMappingContext;
import org.springframework.data.keyvalue.core.mapping.KeyValuePersistentEntity;

class CustomerMappingMetadataTest {

    @Test
    void exposesKeyspaceAndIdProperty() {
        KeyValueMappingContext context = new KeyValueMappingContext();

        KeyValuePersistentEntity<?> entity =
                context.getRequiredPersistentEntity(Customer.class);

        assertEquals("customers", entity.getKeySpace());

        PersistentProperty<?> id = entity.getIdProperty();

        assertNotNull(id);
        assertEquals("id", id.getName());
    }

    @Test
    void exposesEmailProperty() {
        KeyValueMappingContext context = new KeyValueMappingContext();

        KeyValuePersistentEntity<?> entity =
                context.getRequiredPersistentEntity(Customer.class);

        PersistentProperty<?> email =
                entity.getPersistentProperty("email");

        assertNotNull(email);
        assertEquals(String.class, email.getType());
    }
}
```

Các test này kiểm tra metadata keyspace, ID property và property email. Chúng không xác nhận adapter lưu dữ liệu thành công. Cần có integration test riêng để xác minh repository hoặc template dùng metadata đó khi ghi và đọc entity.

Nếu context được cấu hình với converter, custom type holder hoặc resolver riêng, test nên khởi tạo context với cùng cấu hình đó để kết quả phản ánh ứng dụng thực tế.

## 13. Lỗi thường gặp khi đọc metadata

| Hiện tượng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Không lấy được PersistentEntity | Kiểu chưa được MappingContext nhận diện hoặc không phải persistent entity | Kiểm tra class, annotation và cấu hình mapping |
| Keyspace rỗng hoặc khác dự kiến | Thiếu @KeySpace, resolver khác hoặc metadata annotation không được nhận diện | Kiểm tra keyspace metadata và resolver của context |
| Không tìm thấy ID property | Thiếu @Id hoặc dùng nhầm annotation JPA | Dùng org.springframework.data.annotation.Id |
| Property không xuất hiện | Property bị loại khỏi mapping hoặc kiểu/visibility không được nhận diện như dự kiến | Kiểm tra @Transient, accessor và quy tắc mapping |
| Giá trị property không đọc được | Nhầm metadata với giá trị trên object | Dùng accessor/converter để đọc dữ liệu entity |
| Tạo nhiều MappingContext | Tự khởi tạo context ở nhiều service | Inject bean hạ tầng hiện có |
| Metadata khác giữa test và runtime | Test tạo context với cấu hình khác ứng dụng | Dùng cùng mapping configuration |
| Metadata đúng nhưng dữ liệu không lưu | Lỗi thuộc adapter/backend hoặc converter | Kiểm tra adapter, query và conversion riêng |

Khi debug, hãy xác định lỗi xảy ra ở tầng metadata, conversion hay adapter. Metadata đúng không bảo đảm backend ghi thành công; ngược lại, adapter có thể lưu dữ liệu nhưng query vẫn sai nếu metadata keyspace hoặc ID không đúng.

## 14. Quy trình kiểm tra một entity trong Spring Data KeyValue

1. Xác định entity class và annotation Spring Data đang dùng.
2. Lấy KeyValueMappingContext do ứng dụng quản lý.
3. Yêu cầu KeyValuePersistentEntity cho kiểu entity.
4. Kiểm tra keyspace và ID property.
5. Duyệt các PersistentProperty để xác nhận property cần lưu được nhận diện.
6. Kiểm tra property transient và các kiểu dữ liệu đặc biệt.
7. Xác minh repository hoặc template sử dụng cùng mapping infrastructure.
8. Chạy test metadata độc lập.
9. Chạy integration test với adapter thực tế.
10. Đánh giá riêng vòng đời và độ bền của backend.

KeyValueMappingContext quản lý metadata, PersistentEntity mô tả entity và PersistentProperty mô tả từng thuộc tính. Khi hiểu ranh giới này, ta có thể kiểm tra mapping, xây dựng công cụ hỗ trợ và mở rộng Spring Data KeyValue mà không trộn metadata với dữ liệu nghiệp vụ hoặc chi tiết lưu trữ của adapter.
