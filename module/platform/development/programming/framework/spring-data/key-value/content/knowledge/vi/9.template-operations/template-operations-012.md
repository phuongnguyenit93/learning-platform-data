# Truy cập MappingContext và adapter khi cần mở rộng có kiểm soát

Spring Data KeyValue cung cấp các lớp trừu tượng để ứng dụng thao tác entity theo keyspace và ID. Khi nhu cầu vượt khỏi các lệnh CRUD thông thường, ta có thể cần xem metadata mapping, kiểm tra keyspace, bổ sung quy tắc lưu trữ hoặc kết nối một backend riêng. Hai thành phần cần hiểu ở tầng này là **MappingContext** và **KeyValueAdapter**.

- **MappingContext** quản lý metadata của entity và property: kiểu entity, thuộc tính ID, keyspace và thông tin mapping liên quan.
- **KeyValueAdapter** là SPI (Service Provider Interface) nối hạ tầng Spring Data KeyValue với cách lưu trữ cụ thể.
- **KeyValueTemplate** điều phối thao tác ở mức template, sử dụng mapping metadata và adapter để thực hiện các thao tác đọc/ghi.

Có thể tiếp cận hai thành phần này khi thật sự cần mở rộng. Với nghiệp vụ thông thường, repository hoặc KeyValueTemplate vẫn nên là điểm truy cập chính. Truy cập adapter trực tiếp làm ứng dụng phụ thuộc sâu hơn vào chi tiết lưu trữ và có thể bỏ qua một phần xử lý mà template cung cấp.

## 1. Kiến trúc từ entity đến nơi lưu trữ

Một luồng thao tác khái quát:

```mermaid
flowchart TD
    A["Service / mã nghiệp vụ"]
    B["KeyValueRepository hoặc KeyValueTemplate"]
    C["MappingContext"]
    D["KeyValuePersistentEntity / PersistentProperty"]
    E["KeyValueAdapter"]
    F["MapKeyValueAdapter"]
    G["Map trong bộ nhớ JVM"]
    H["Adapter tùy chỉnh / backend khác"]
    I["Hệ thống lưu trữ cụ thể"]

    A --> B
    B --> C
    C --> D
    B --> E
    E --> F --> G
    E --> H --> I
```

MappingContext và adapter đảm nhiệm hai trách nhiệm khác nhau. MappingContext mô tả **cách hiểu entity**; adapter đảm nhiệm **cách lưu và lấy dữ liệu**. Một entity có thể giữ nguyên metadata mapping trong khi adapter được thay bằng triển khai khác, miễn adapter đó tuân thủ hợp đồng mà hạ tầng Spring Data KeyValue cần.

Ví dụ, entity Customer có keyspace customers và ID cus-001. MappingContext cho biết Customer là persistent entity, thuộc keyspace nào và thuộc tính nào là ID. Adapter chịu trách nhiệm lưu hoặc lấy đối tượng theo cặp keyspace và ID theo cách triển khai của nó.

## 2. MappingContext quản lý metadata như thế nào?

MappingContext là abstraction của Spring Data Commons để quản lý thông tin mapping của các persistent entity. Spring Data KeyValue cung cấp triển khai chuyên biệt là KeyValueMappingContext.

Các metadata quan trọng gồm:

- Loại entity và thông tin persistent tương ứng.
- Các persistent property được nhận diện trong entity.
- Thuộc tính được đánh dấu @Id.
- Keyspace được khai báo bằng @KeySpace hoặc metadata liên quan.
- Thông tin cần thiết để converter và template ánh xạ dữ liệu.

MappingContext không phải kho dữ liệu và không giữ các bản ghi nghiệp vụ. Nó giữ metadata mô tả cấu trúc entity để các thành phần khác có thể làm việc nhất quán.

### 2.1. Entity minh họa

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

Trong ví dụ, @KeySpace("customers") khai báo keyspace và @Id đánh dấu thuộc tính định danh. Đây là metadata đầu vào mà MappingContext có thể sử dụng khi tạo persistent entity cho Customer.

### 2.2. Truy cập metadata bằng KeyValueMappingContext

Trong cấu hình Spring Data KeyValue, kiểu mapping context chuyên biệt là KeyValueMappingContext. Có thể inject abstraction MappingContext hoặc triển khai KeyValueMappingContext tùy nhu cầu. Nếu cần đọc metadata đặc thù của KeyValue, dùng kiểu chuyên biệt sẽ rõ ràng hơn.

Ví dụ truy cập persistent entity:

```java
import org.springframework.data.keyvalue.core.mapping.KeyValueMappingContext;
import org.springframework.data.keyvalue.core.mapping.KeyValuePersistentEntity;

public class CustomerMappingInspector {

    private final KeyValueMappingContext mappingContext;

    public CustomerMappingInspector(KeyValueMappingContext mappingContext) {
        this.mappingContext = mappingContext;
    }

    public String getCustomerKeyspace() {
        KeyValuePersistentEntity<?> entity =
                mappingContext.getRequiredPersistentEntity(Customer.class);

        return entity.getKeySpace();
    }
}
```

Đoạn mã minh họa việc lấy persistent entity tương ứng với Customer và đọc keyspace. Trong một số phiên bản Spring Data, generic của KeyValuePersistentEntity hoặc kiểu trả về cụ thể có thể khác; hãy dùng API đúng với release train mà dự án đang quản lý. Ý tưởng chính là truy cập metadata qua MappingContext thay vì tự đọc annotation bằng reflection.

Nếu chỉ cần kiểm tra kiểu entity có metadata hay không, có thể dùng các phương thức truy vấn metadata tương ứng của MappingContext. Phân biệt phương thức trả null khi chưa có metadata với phương thức yêu cầu entity phải tồn tại; dùng biến thể "required" khi việc thiếu metadata là lỗi cấu hình cần phát hiện ngay.

### 2.3. Vì sao nên dùng MappingContext thay vì reflection trực tiếp?

Có thể dùng Java reflection để tìm annotation @KeySpace và @Id, nhưng tự làm vậy dễ tạo một hệ thống mapping thứ hai song song với Spring Data. Ví dụ, reflection đơn giản có thể bỏ qua:

- Composed annotation và metadata alias qua @AliasFor.
- Quy tắc nhận diện persistent property của Spring Data.
- Các kiểu property hoặc ID được xử lý qua mapping infrastructure.
- Metadata đã được chuẩn hóa và cache bởi MappingContext.

Khi cần biết Spring Data thực sự hiểu entity như thế nào, hãy hỏi MappingContext. Nó là nguồn metadata phù hợp hơn so với việc tự phân tích annotation theo cách riêng.

## 3. KeyValuePersistentEntity và KeyValuePersistentProperty

MappingContext quản lý các persistent entity. Với KeyValue, metadata entity được biểu diễn bởi KeyValuePersistentEntity; các thuộc tính được biểu diễn bởi persistent property tương ứng.

Có thể dùng metadata entity để:

- Xem keyspace mà entity sử dụng.
- Xác định thuộc tính ID.
- Duyệt các persistent property.
- Xây dựng công cụ kiểm tra hoặc hỗ trợ mapping có kiểm soát.

Ví dụ đọc tên thuộc tính ID qua metadata:

```java
import org.springframework.data.keyvalue.core.mapping.KeyValueMappingContext;
import org.springframework.data.keyvalue.core.mapping.KeyValuePersistentEntity;
import org.springframework.data.mapping.PersistentProperty;

public class EntityMetadataReport {

    private final KeyValueMappingContext mappingContext;

    public EntityMetadataReport(KeyValueMappingContext mappingContext) {
        this.mappingContext = mappingContext;
    }

    public void inspectCustomer() {
        KeyValuePersistentEntity<?> entity =
                mappingContext.getRequiredPersistentEntity(Customer.class);

        System.out.println("Keyspace: " + entity.getKeySpace());

        PersistentProperty<?> idProperty = entity.getIdProperty();

        if (idProperty != null) {
            System.out.println("ID property: " + idProperty.getName());
        }
    }
}
```

Đây là ví dụ minh họa hướng truy cập metadata; chữ ký generic của PersistentEntity/PersistentProperty và các kiểu chuyên biệt có thể khác theo phiên bản Spring Data Commons. Khi viết tiện ích dùng lâu dài, hãy compile với dependency thực tế và dùng kiểu persistent property chuyên biệt do KeyValueMappingContext trả về.

Không nên sửa metadata entity hoặc property trong lúc ứng dụng đang hoạt động. MappingContext được dùng chung bởi các thành phần mapping; metadata cần được xem như cấu trúc mô tả ổn định sau khi context đã khởi tạo.

## 4. KeyValueAdapter là điểm nối với nơi lưu dữ liệu

KeyValueAdapter là abstraction lưu trữ cấp thấp của Spring Data KeyValue. Nó tách cách thao tác dữ liệu khỏi API template và repository.

Các thao tác cơ bản mà adapter đảm nhiệm thường xoay quanh:

| Nhóm thao tác | Ý nghĩa |
|---|---|
| Put / ghi | Lưu một đối tượng theo ID trong keyspace |
| Get / đọc | Đọc đối tượng theo ID và kiểu đích |
| Contains / tồn tại | Kiểm tra ID có hiện diện trong keyspace |
| Delete / xóa | Xóa đối tượng theo ID |
| Get all / liệt kê | Lấy các đối tượng trong keyspace |
| Count / đếm | Đếm số đối tượng thuộc keyspace |
| Clear / xóa toàn bộ | Xóa dữ liệu mà adapter quản lý, nếu triển khai hỗ trợ |

Các tên phương thức và chữ ký cụ thể cần đối chiếu Javadoc của phiên bản Spring Data KeyValue đang dùng. Không nên sao chép chữ ký từ một release train khác mà chưa kiểm tra dependency thực tế.

### 4.1. MapKeyValueAdapter

MapKeyValueAdapter là adapter lưu dữ liệu bằng Map trong bộ nhớ. Nó phù hợp cho thực hành, ví dụ, test hoặc trường hợp dữ liệu có thể tái tạo.

Đặc điểm quan trọng:

- Dữ liệu nằm trong heap của JVM.
- Dữ liệu không tự tồn tại sau khi tiến trình kết thúc.
- Mỗi instance ứng dụng thường có Map riêng.
- Không tự cung cấp persistence, replication hay backup.
- Hiệu năng và khả năng truy vấn phụ thuộc cách Map adapter tổ chức dữ liệu và query engine đi kèm.

MapKeyValueAdapter là một triển khai cụ thể của SPI, không phải định nghĩa chung của mọi backend key–value.

### 4.2. Không đồng nhất adapter với database

Một adapter là thành phần tích hợp ở phía ứng dụng. Backend là hệ thống thực sự quản lý dữ liệu. Có adapter ghi Map trong JVM, adapter khác có thể chuyển thao tác tới một kho dữ liệu bên ngoài.

Việc một sản phẩm có mô hình key–value không có nghĩa nó tương thích trực tiếp với KeyValueAdapter. Nếu dùng Redis hoặc một backend khác, cần dùng module Spring Data chuyên biệt hoặc triển khai adapter phù hợp với hợp đồng cần thiết. Không nên giả định thay MapKeyValueAdapter bằng bất kỳ client database nào là đủ.

## 5. Đăng ký adapter và template thành bean

Khi dùng template trực tiếp, nên quản lý adapter và KeyValueTemplate trong ApplicationContext để các thành phần có thể inject cùng một instance.

Ví dụ cấu hình Map adapter:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.data.keyvalue.core.KeyValueTemplate;
import org.springframework.data.keyvalue.core.KeyValueAdapter;
import org.springframework.data.map.MapKeyValueAdapter;
import org.springframework.data.keyvalue.core.mapping.KeyValueMappingContext;

@Configuration
public class KeyValueTemplateConfiguration {

    @Bean
    KeyValueMappingContext keyValueMappingContext() {
        return new KeyValueMappingContext();
    }

    @Bean
    KeyValueAdapter keyValueAdapter() {
        return new MapKeyValueAdapter();
    }

    @Bean
    KeyValueOperations keyValueOperations(
            KeyValueAdapter adapter,
            KeyValueMappingContext mappingContext) {

        return new KeyValueTemplate(adapter, mappingContext);
    }
}
```

Ví dụ trên minh họa cách kết nối bean adapter và mapping context với template. Cần xác nhận constructor và package của MapKeyValueAdapter theo phiên bản Spring Data Map/KeyValue đang dùng. Trong nhiều dự án, cấu hình repository do @EnableMapRepositories cung cấp sẵn các bean hạ tầng; không nên tạo thêm một KeyValueMappingContext hoặc KeyValueTemplate trùng vai trò nếu cấu hình repository đã đăng ký chúng.

Nếu ứng dụng chỉ cần repository, hãy dùng @EnableMapRepositories và để cấu hình của Spring Data Map quản lý hạ tầng. Nếu cần template độc lập, đăng ký các bean rõ ràng và bảo đảm không tạo hai bộ hạ tầng cùng quét một nhóm repository.

## 6. Inject MappingContext và adapter vào thành phần mở rộng

Khi viết tiện ích chẩn đoán hoặc thành phần tích hợp, có thể inject trực tiếp các abstraction cần dùng. Ví dụ:

```java
import org.springframework.data.keyvalue.core.KeyValueAdapter;
import org.springframework.data.keyvalue.core.mapping.KeyValueMappingContext;
import org.springframework.stereotype.Component;

@Component
public class KeyValueDiagnostics {

    private final KeyValueMappingContext mappingContext;
    private final KeyValueAdapter adapter;

    public KeyValueDiagnostics(
            KeyValueMappingContext mappingContext,
            KeyValueAdapter adapter) {
        this.mappingContext = mappingContext;
        this.adapter = adapter;
    }

    public void inspect() {
        var entity =
                mappingContext.getRequiredPersistentEntity(Customer.class);

        System.out.println("Entity: " + entity.getType().getName());
        System.out.println("Keyspace: " + entity.getKeySpace());
    }
}
```

Đoạn code chỉ minh họa inject và đọc metadata. Không nên expose adapter ra toàn bộ tầng nghiệp vụ chỉ để tiện gọi. Hãy giữ thành phần chẩn đoán hoặc tích hợp ở phạm vi hẹp, có interface riêng và kiểm soát ai được gọi.

Nếu có nhiều adapter hoặc nhiều keyspace backend trong cùng ứng dụng, cần đặt tên bean hoặc dùng @Qualifier rõ ràng. Việc inject theo kiểu chỉ hoạt động khi Spring có đúng một bean phù hợp hoặc đã có quy tắc lựa chọn.

## 7. Khi nào cần truy cập adapter trực tiếp?

Phần lớn nghiệp vụ không cần gọi adapter trực tiếp. Repository và KeyValueTemplate đã cung cấp API dễ hiểu hơn, giữ logic mapping tập trung và giảm phụ thuộc vào backend.

Các trường hợp có thể cân nhắc truy cập adapter:

- Viết adapter mới cho backend riêng.
- Xây dựng công cụ chẩn đoán hoặc đo đếm số lượng phần tử theo keyspace.
- Tạo lớp tích hợp cần thao tác ở mức SPI mà template chưa biểu diễn được.
- Viết test contract để xác nhận adapter đáp ứng các thao tác tối thiểu.
- Xây dựng decorator để bổ sung metric, audit hoặc chính sách giới hạn.

Tránh dùng adapter trực tiếp trong service nghiệp vụ thông thường. Làm vậy khiến mã ứng dụng phải tự quản lý keyspace, ID, kiểu dữ liệu và một phần quy tắc mapping mà template đã xử lý.

## 8. Mở rộng có kiểm soát bằng decorator

Nếu cần thêm metric hoặc log quanh adapter hiện có, decorator là một cách mở rộng ít xâm lấn. Decorator giữ một adapter delegate và chuyển tiếp các thao tác, đồng thời bổ sung hành vi ở nơi cần thiết.

Cấu trúc khái quát:

```java
public final class MeteredKeyValueAdapter implements KeyValueAdapter {

    private final KeyValueAdapter delegate;

    public MeteredKeyValueAdapter(KeyValueAdapter delegate) {
        this.delegate = delegate;
    }

    // Mỗi phương thức của KeyValueAdapter cần:
    // 1. Ghi nhận metric/log nếu phù hợp.
    // 2. Chuyển tiếp đầy đủ tham số tới delegate.
    // 3. Trả lại kết quả hoặc truyền tiếp exception.
}
```

Đây là skeleton mô tả cấu trúc, không phải lớp hoàn chỉnh để biên dịch: cần implement đầy đủ mọi phương thức của KeyValueAdapter theo chữ ký trong phiên bản dependency đang dùng. Không được bỏ sót phương thức hoặc tự đổi kiểu trả về. Đặc biệt, decorator phải giữ nguyên semantics của delegate: kết quả đọc, giá trị trả về của ghi/xóa, exception và hành vi khi keyspace không tồn tại.

Có thể đăng ký decorator như bean:

```java
@Bean
KeyValueAdapter meteredAdapter(KeyValueAdapter mapDelegate) {
    return new MeteredKeyValueAdapter(mapDelegate);
}
```

Trong ứng dụng thực tế, tránh để bean decorator inject chính nó. Hãy đặt tên bean delegate riêng và dùng @Qualifier:

```java
@Bean("mapKeyValueDelegate")
KeyValueAdapter mapKeyValueDelegate() {
    return new MapKeyValueAdapter();
}

@Bean
KeyValueAdapter meteredKeyValueAdapter(
        @Qualifier("mapKeyValueDelegate") KeyValueAdapter delegate) {
    return new MeteredKeyValueAdapter(delegate);
}
```

Sau đó template nhận bean KeyValueAdapter đã được trang trí. Nếu Spring Data repository infrastructure tự tạo adapter riêng, cần tích hợp decorator tại điểm cấu hình được hỗ trợ của infrastructure thay vì đăng ký một bean không được repository sử dụng.

Metric nên có nhãn giới hạn cardinality. Không đưa ID người dùng hoặc khóa tùy ý vào metric label vì số lượng nhãn có thể tăng không giới hạn. Log cũng cần tránh ghi payload nhạy cảm.

## 9. Triển khai adapter mới: những trách nhiệm cần đáp ứng

Khi backend không có tích hợp Spring Data KeyValue phù hợp, có thể cần triển khai KeyValueAdapter. Việc này đòi hỏi hiểu rõ hợp đồng lưu trữ và cách template sử dụng adapter.

Một adapter tùy chỉnh cần làm rõ:

1. **Phạm vi keyspace:** mỗi keyspace được ánh xạ sang namespace, collection hoặc nhóm khóa nào ở backend?
2. **Định dạng ID:** backend chấp nhận String, UUID, số hay cần chuyển thành chuỗi/byte?
3. **Chuyển đổi giá trị:** entity được lưu trực tiếp, serialize thành JSON, byte hay một cấu trúc riêng?
4. **Đọc theo kiểu đích:** thao tác get phải chuyển dữ liệu về đúng kiểu entity mà template yêu cầu.
5. **Tính duy nhất:** khóa có duy nhất trong phạm vi keyspace hay trên toàn backend?
6. **Ghi đè và cập nhật:** put có thay thế dữ liệu cũ không, và semantics có nhất quán với template không?
7. **Xóa và kết quả:** delete trả về gì khi ID không tồn tại?
8. **Liệt kê và đếm:** getAllOf/getCount có giới hạn tài nguyên hoặc phân trang không?
9. **Đồng thời:** hành vi khi nhiều request cùng ghi một ID là gì?
10. **Lỗi:** lỗi timeout, serialization và backend phải được truyền hoặc chuyển đổi có chủ đích.

Đừng chỉ triển khai các thao tác đọc/ghi cơ bản rồi giả định mọi tính năng truy vấn đều tự hoạt động. Query engine, converter và khả năng truy vấn của adapter/backend cần được xem xét riêng. Một số backend có thể không hỗ trợ truy vấn theo thuộc tính hoặc không thể thực thi một số kiểu Criteria.

## 10. Vì sao không nên bỏ qua KeyValueTemplate?

Template thường chịu trách nhiệm điều phối các lớp hạ tầng: xác định metadata entity, lấy keyspace, chuyển đổi dữ liệu, gọi adapter và thực hiện các thao tác truy vấn được hỗ trợ.

Nếu gọi adapter trực tiếp, ứng dụng có thể phải tự làm một số việc:

- Tự xác định keyspace thay vì dùng mapping metadata.
- Tự chuyển đổi ID và kiểu dữ liệu.
- Tự đảm bảo dữ liệu đọc ra được chuyển về đúng entity.
- Tự xử lý khác biệt giữa backend và hợp đồng nghiệp vụ.
- Tự tổ chức xử lý truy vấn nếu adapter không có API tương ứng.

Do đó, nên giữ KeyValueTemplate làm cổng truy cập chính. Chỉ đi xuống adapter khi có yêu cầu kỹ thuật rõ ràng, và đóng gói phần truy cập thấp đó trong một thành phần riêng để tránh lan rộng phụ thuộc.

## 11. Kiểm thử MappingContext và adapter

Nên kiểm tra riêng metadata và hành vi adapter.

### 11.1. Kiểm tra metadata keyspace

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;
import org.springframework.data.keyvalue.core.mapping.KeyValueMappingContext;
import org.springframework.data.keyvalue.core.mapping.KeyValuePersistentEntity;

class CustomerMappingContextTest {

    @Test
    void resolvesCustomerKeyspace() {
        KeyValueMappingContext context = new KeyValueMappingContext();

        KeyValuePersistentEntity<?> entity =
                context.getRequiredPersistentEntity(Customer.class);

        assertEquals("customers", entity.getKeySpace());
    }
}
```

Kiểm thử này xác nhận metadata keyspace được đọc từ entity. Nếu dự án dùng composed annotation, nên có thêm test xác nhận metadata đã hợp nhất được nhận diện đúng.

### 11.2. Kiểm tra thao tác qua template

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;

import org.junit.jupiter.api.Test;
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.data.keyvalue.core.KeyValueTemplate;
import org.springframework.data.keyvalue.core.adapter.MapKeyValueAdapter;

class KeyValueTemplateTest {

    @Test
    void storesAndReadsCustomer() {
        KeyValueOperations operations =
                new KeyValueTemplate(new MapKeyValueAdapter());

        Customer customer =
                new Customer("cus-001", "An", "an@example.com");

        operations.insert(customer);

        Customer loaded =
                operations.findById("cus-001", Customer.class);

        assertNotNull(loaded);
        assertEquals("An", loaded.getName());
    }
}
```

Đây là kiểm thử minh họa cho Map adapter. Nếu constructor hoặc package của adapter khác theo phiên bản module đang dùng, điều chỉnh theo dependency thực tế. Trong test suite, tạo adapter mới cho từng test hoặc dọn dữ liệu có phạm vi rõ ràng để tránh phụ thuộc thứ tự chạy.

### 11.3. Contract test cho adapter tùy chỉnh

Một adapter mới nên có test xác nhận ít nhất:

- Ghi rồi đọc lại cùng ID và keyspace.
- Ghi hai ID khác nhau trong cùng keyspace.
- Cùng ID ở hai keyspace khác nhau không ghi đè ngoài ý muốn.
- Kiểm tra exists/contains đúng khi có và không có dữ liệu.
- Xóa một ID không ảnh hưởng bản ghi khác.
- Đếm và liệt kê phản ánh dữ liệu thực.
- Chuyển đổi kiểu và xử lý lỗi serialization rõ ràng.
- Hành vi đồng thời đáp ứng yêu cầu của backend.

Không nên chỉ kiểm thử rằng bean được tạo thành công. Adapter có thể khởi tạo được nhưng vẫn sai semantics khi ghi, đọc, xóa hoặc chuyển đổi entity.

## 12. Giới hạn của MappingContext và adapter trong vòng đời ứng dụng

MappingContext chủ yếu là metadata; adapter mới là thành phần quản lý thao tác lưu trữ. Hai thành phần này có vòng đời bean do Spring quản lý nếu được đăng ký trong ApplicationContext.

Với MapKeyValueAdapter:

- Dữ liệu nằm trong bộ nhớ của tiến trình.
- Khởi động lại JVM làm mất dữ liệu.
- Các instance ứng dụng không tự chia sẻ cùng một Map.
- Không có backup hoặc replication bền vững tự động.
- MappingContext vẫn có thể mô tả entity dù dữ liệu trong Map đã mất.

Với adapter kết nối backend bên ngoài, độ bền phụ thuộc backend và cấu hình vận hành. Adapter không tự tạo persistence chỉ vì nó implement KeyValueAdapter. Cần kiểm tra cơ chế ghi bền vững, backup, replication, TTL, transaction và khả năng phục hồi của hệ thống thực tế.

MappingContext cũng không nên bị xem là nơi lưu trạng thái nghiệp vụ. Không lưu cache dữ liệu khách hàng hoặc dữ liệu thay đổi liên tục vào metadata entity. Hãy dùng adapter/backend hoặc cache chuyên biệt cho dữ liệu; giữ MappingContext cho mô tả cấu trúc entity.

## 13. Những lỗi thường gặp khi mở rộng

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Không tìm thấy MappingContext bean | Chưa đăng ký mapping infrastructure hoặc cấu hình repository chưa tạo bean trong context hiện tại | Kiểm tra cấu hình Spring Data và cách đăng ký bean |
| Không đọc được keyspace | Entity chưa được nhận diện hoặc annotation/meta-annotation sai | Kiểm tra @KeySpace, @Persistent và merged metadata |
| Template dùng adapter khác với adapter được inject | Có nhiều bean hoặc repository infrastructure tự tạo adapter riêng | Dùng qualifier và xác minh bean thực tế mà template nhận |
| Decorator tự inject chính nó | Cùng kiểu bean và không phân biệt delegate | Đặt tên delegate và dùng @Qualifier |
| Dữ liệu đọc ra sai kiểu | Adapter serialize/deserialize không nhất quán | Kiểm tra converter, serializer và kiểu đích |
| Repository không dùng custom adapter | Adapter được đăng ký nhưng không gắn với repository infrastructure | Dùng extension point cấu hình được hỗ trợ của module |
| Query trả thiếu dữ liệu | Backend/adapter không hỗ trợ đầy đủ query semantics | Xác định tập Criteria được hỗ trợ và kiểm thử contract |
| Dữ liệu Map mất sau restart | Map adapter chỉ lưu trong heap JVM | Dùng backend có persistence khi cần dữ liệu bền vững |

Khi debug, nên xác định rõ bean template, mapping context và adapter nào thực sự được dùng. Chỉ nhìn thấy một bean KeyValueAdapter trong ApplicationContext không đủ để kết luận repository đang sử dụng bean đó.

## 14. Quy trình mở rộng an toàn

1. Xác định yêu cầu cụ thể mà repository hoặc KeyValueTemplate hiện tại chưa đáp ứng.
2. Kiểm tra xem MappingContext đã cung cấp metadata cần thiết chưa.
3. Nếu cần đọc metadata, inject MappingContext và dùng persistent entity/property API.
4. Nếu cần thêm metric hoặc log, cân nhắc decorator giữ nguyên semantics của adapter.
5. Nếu cần backend mới, xác định hợp đồng KeyValueAdapter và khả năng query/conversion cần hỗ trợ.
6. Đăng ký bean với qualifier rõ ràng và bảo đảm template/repository infrastructure dùng đúng adapter.
7. Viết test metadata, test template và contract test adapter.
8. Kiểm tra vòng đời, tính đồng thời, lỗi backend và độ bền dữ liệu.
9. Giữ quyền truy cập adapter trực tiếp trong thành phần hạ tầng, không để lan ra toàn bộ service nghiệp vụ.

Với Spring Data KeyValue, MappingContext cho biết entity được mô tả như thế nào, còn KeyValueAdapter quyết định thao tác được chuyển tới nơi lưu trữ ra sao. Dùng đúng hai extension point này giúp mở rộng có kiểm soát, giữ mapping nhất quán và tránh làm mã nghiệp vụ phụ thuộc quá sâu vào backend.
