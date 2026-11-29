# Tùy chỉnh chiến lược sinh khóa bằng `IdentifierGenerator`

Spring Data KeyValue cho phép tạo ID khi chèn một entity chưa có giá trị định danh. Thành phần quyết định giá trị được tạo là `IdentifierGenerator`, một interface trong package `org.springframework.data.keyvalue.core`. Bằng cách cung cấp implementation riêng và truyền nó vào `KeyValueTemplate`, ứng dụng có thể kiểm soát định dạng ID, chọn thuật toán phù hợp với từng kiểu ID hoặc tích hợp một bộ cấp số tập trung.

`IdentifierGenerator` chỉ chịu trách nhiệm tạo giá trị định danh. Nó không quyết định keyspace, không tự lưu entity và không bảo đảm tính duy nhất ở backend. Những trách nhiệm đó vẫn thuộc mapping metadata, `KeyValueTemplate`, adapter và kho lưu trữ được sử dụng.

## 1. Khi nào cần tùy chỉnh bộ sinh ID?

Nếu chiến lược mặc định của phiên bản Spring Data đang dùng đáp ứng yêu cầu định danh, ứng dụng có thể giữ cấu hình đó. Tuy nhiên, có những yêu cầu khiến chiến lược sinh ID cần được kiểm soát:

- ID cần có tiền tố theo loại entity, ví dụ `CUS-...` cho khách hàng và `ORD-...` cho đơn hàng.
- ID phải là UUID hoặc một kiểu dữ liệu cụ thể theo hợp đồng tích hợp.
- ID cần lấy từ bộ cấp số tập trung để tạo chuỗi tăng dần.
- ID cần chứa thông tin phân vùng hoặc node để hỗ trợ phân phối dữ liệu.
- Ứng dụng muốn chuẩn hóa cách sinh ID và kiểm thử độc lập với phần lưu trữ.

Không phải mọi yêu cầu đều cần custom generator. Nếu ID đã được nghiệp vụ cấp từ trước, ứng dụng có thể gán ID đó trực tiếp lên entity. Nếu chỉ cần một ID ngẫu nhiên và kiểu dữ liệu đã được hỗ trợ bởi generator mặc định của phiên bản Spring Data đang dùng, hãy cân nhắc giữ cấu hình mặc định để giảm phần mã phải duy trì.

## 2. Hợp đồng của `IdentifierGenerator`

Interface nằm trong package:

```java
import org.springframework.data.keyvalue.core.IdentifierGenerator;
import org.springframework.data.util.TypeInformation;
```

Hợp đồng có một phương thức:

```java
public interface IdentifierGenerator {

    <T> T generateIdentifierOfType(TypeInformation<T> type);
}
```

`TypeInformation<T>` mô tả kiểu của thuộc tính ID mà mapping metadata đã nhận diện. Generator phải trả về một giá trị tương thích với kiểu đó. Ví dụ, nếu thuộc tính ID là `String`, generator trả về `String`; nếu thuộc tính ID là `UUID`, generator trả về `UUID`.

Vì phương thức được gọi trong lúc chèn entity, implementation nên:

- Kiểm tra kiểu ID được yêu cầu.
- Trả về giá trị không null, đúng kiểu và hợp lệ với adapter/backend.
- Báo lỗi rõ ràng nếu kiểu ID không được hỗ trợ.
- An toàn khi nhiều request gọi đồng thời nếu generator được dùng như một Spring singleton.
- Tạo ID đủ duy nhất trong phạm vi keyspace mà ứng dụng yêu cầu.

## 3. Khi nào `KeyValueTemplate` gọi generator?

`KeyValueOperations` cung cấp hai cách chèn:

```java
// Chèn entity; ID được sinh nếu entity chưa có ID.
<T> T insert(T objectToInsert);

// Chèn entity bằng ID do caller cung cấp.
<T> T insert(Object id, T objectToInsert);
```

Với `insert(entity)`, `KeyValueTemplate` đọc ID property từ metadata entity. Nếu ID đã có giá trị, giá trị đó được giữ lại. Nếu ID chưa có, template gọi `IdentifierGenerator.generateIdentifierOfType(...)`, gán kết quả vào ID property rồi thực hiện thao tác chèn.

Nếu muốn generator điền ID còn thiếu, nên dùng kiểu wrapper như `Long` hoặc `Integer` thay cho kiểu nguyên thủy `long` hoặc `int`. Wrapper có thể biểu diễn trạng thái chưa có ID bằng `null`; kiểu nguyên thủy luôn có giá trị mặc định như `0`, nên template có thể xem đó là một ID đã được cung cấp.

Với `insert(id, entity)`, caller đã cung cấp key tường minh nên generator không cần tham gia. Đây là cách phù hợp khi ID đến từ một hệ thống khác hoặc đã được nghiệp vụ cấp. Overload này dùng `id` làm key lưu trữ; nếu các phần khác của ứng dụng cần đọc ID từ chính entity, caller cũng nên gán cùng giá trị vào ID property trước khi chèn.

Repository Map cũng sử dụng `KeyValueOperations`. Khi `save(entity)` xác định entity là mới, implementation repository chuyển sang thao tác insert entity và do đó có thể sử dụng generator được cấu hình trong `KeyValueTemplate`. Với entity đã có ID và được xem là đã tồn tại, repository đi theo nhánh cập nhật; không nên kỳ vọng generator thay đổi ID hiện hữu mỗi lần gọi `save()`.

## 4. Viết generator tạo ID có tiền tố

Ví dụ sau tạo ID khách hàng có tiền tố `CUS-` và UUID ngẫu nhiên. Generator chỉ hỗ trợ `String` và `UUID`; kiểu khác bị từ chối ngay với thông báo rõ ràng:

```java
import java.util.UUID;

import org.springframework.data.keyvalue.core.IdentifierGenerator;
import org.springframework.data.util.TypeInformation;

public final class CustomerIdentifierGenerator implements IdentifierGenerator {

    @Override
    public <T> T generateIdentifierOfType(TypeInformation<T> type) {
        Class<T> idType = type.getType();

        if (String.class.equals(idType)) {
            return idType.cast("CUS-" + UUID.randomUUID());
        }

        if (UUID.class.equals(idType)) {
            return idType.cast(UUID.randomUUID());
        }

        throw new IllegalArgumentException(
                "Unsupported identifier type: " + idType.getName());
    }
}
```

`TypeInformation<T>` cho phép cùng một implementation phục vụ nhiều kiểu ID. Nếu ứng dụng chỉ sử dụng một kiểu ID, có thể giới hạn generator ở kiểu đó để hợp đồng đơn giản hơn. Không nên ép kiểu tùy tiện hoặc trả về chuỗi cho thuộc tính ID kiểu số, vì lỗi kiểu có thể xuất hiện muộn trong quá trình lưu hoặc đọc dữ liệu.

## 5. Truyền generator vào `KeyValueTemplate`

`KeyValueTemplate` có constructor nhận ba thành phần: adapter, mapping context và `IdentifierGenerator`. Constructor này được cung cấp từ Spring Data KeyValue 2.4. Cấu hình có thể tạo một template riêng như sau:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.keyvalue.core.IdentifierGenerator;
import org.springframework.data.keyvalue.core.KeyValueAdapter;
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.data.keyvalue.core.KeyValueTemplate;
import org.springframework.data.keyvalue.core.mapping.context.KeyValueMappingContext;
import org.springframework.data.map.MapKeyValueAdapter;

@Configuration
public class KeyValueConfiguration {

    @Bean
    KeyValueAdapter keyValueAdapter() {
        return new MapKeyValueAdapter();
    }

    @Bean
    IdentifierGenerator identifierGenerator() {
        return new CustomerIdentifierGenerator();
    }

    @Bean
    KeyValueOperations customKeyValueTemplate(
            KeyValueAdapter adapter,
            IdentifierGenerator identifierGenerator) {

        return new KeyValueTemplate(
                adapter,
                new KeyValueMappingContext(),
                identifierGenerator
        );
    }
}
```

Điểm quan trọng là generator được truyền trực tiếp vào constructor của template. Chỉ đăng ký một bean có kiểu `IdentifierGenerator` trong Spring context chưa đủ để bảo đảm một `KeyValueTemplate` đang tồn tại sẽ tự động sử dụng bean đó. Hãy kiểm tra cách tạo template và truyền generator vào đúng constructor.

## 6. Dùng template tùy chỉnh cho Map repositories

Nếu repository cần dùng cùng generator, hãy trỏ `@EnableMapRepositories` tới bean `KeyValueOperations` vừa tạo bằng thuộc tính `keyValueTemplateRef`:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.map.repository.config.EnableMapRepositories;

@Configuration
@EnableMapRepositories(
        basePackageClasses = CustomerRepository.class,
        keyValueTemplateRef = "customKeyValueTemplate"
)
public class CustomerRepositoryConfiguration {
}
```

Tên `customKeyValueTemplate` phải khớp tên bean. Khi repository được đăng ký, các thao tác của nó đi qua `KeyValueOperations` bean đã chọn và do đó dùng generator gắn với template đó.

Entity và repository minh họa:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("customers")
public class Customer {

    @Id
    private String id;

    private String email;

    protected Customer() {
    }

    public Customer(String email) {
        this.email = email;
    }

    public String getId() {
        return id;
    }

    public String getEmail() {
        return email;
    }

    public void setId(String id) {
        this.id = id;
    }
}
```

```java
import org.springframework.data.repository.CrudRepository;

public interface CustomerRepository extends CrudRepository<Customer, String> {
}
```

Vì `Customer.id` là `String`, `CustomerIdentifierGenerator` có thể tạo ID có tiền tố `CUS-`. Nếu thêm entity có ID kiểu khác vào cùng template, generator phải hỗ trợ kiểu đó hoặc ứng dụng cần cấu hình template/generator phù hợp cho module tương ứng.

## 7. Gọi trực tiếp `KeyValueOperations.insert()`

Có thể kiểm tra generator mà không cần đi qua repository:

```java
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;

@Service
public class CustomerRegistrationService {

    private final KeyValueOperations keyValues;

    public CustomerRegistrationService(
            @Qualifier("customKeyValueTemplate") KeyValueOperations keyValues) {
        this.keyValues = keyValues;
    }

    public Customer register(String email) {
        Customer customer = new Customer(email);
        return keyValues.insert(customer);
    }
}
```

Sau lời gọi `insert(customer)`, thuộc tính ID của object được gán giá trị do generator trả về. Có thể dùng ID đó để đọc lại entity:

```java
Customer saved = customerRegistrationService.register("an@example.test");

Customer loaded = keyValues
        .findById(saved.getId(), Customer.class)
        .orElseThrow();
```

Nếu caller đã có ID, hãy gán ID lên entity trước khi chèn hoặc dùng overload `insert(id, entity)`. Generator được thiết kế để bổ sung ID còn thiếu, không phải để thay thế định danh đã được caller cung cấp.

## 8. Chọn chiến lược sinh ID phù hợp

Không có một thuật toán ID tối ưu cho mọi hệ thống. Hãy chọn dựa trên quy mô triển khai, yêu cầu tích hợp, khả năng chạy nhiều instance và cách xử lý retry.

| Chiến lược | Đặc điểm | Điểm cần cân nhắc |
| --- | --- | --- |
| UUID ngẫu nhiên | Tạo ID phân tán, không cần bộ đếm dùng chung | ID dài và khó đọc; xác suất trùng rất thấp nhưng vẫn nên xử lý xung đột ở tầng lưu trữ. |
| Tiền tố + UUID | Dễ nhận diện loại entity và vẫn sinh độc lập giữa các instance | Tiền tố chỉ giúp phân loại; tính duy nhất chủ yếu đến từ phần UUID. |
| Bộ đếm tăng dần trong một JVM | Dễ đọc, dễ sắp xếp và triển khai bằng `AtomicLong` | Có thể trùng giữa các instance và sau restart nếu bộ đếm bắt đầu lại; không phù hợp làm bộ cấp số phân tán. |
| Bộ cấp số tập trung | Nhiều instance nhận số từ một nguồn cấp phát chung | Cần xử lý độ sẵn sàng, tính nguyên tử, độ trễ và khoảng số bị bỏ trống. |
| ID dựa trên thời gian/node | Có thể hỗ trợ sắp xếp gần theo thời gian và phân phối | Cần xử lý đồng hồ lệch hoặc quay ngược, node ID và giới hạn số lượng ID trong cùng đơn vị thời gian. |
| ID xác định từ khóa nghiệp vụ | Cùng đầu vào chuẩn hóa có thể tạo cùng ID, hỗ trợ idempotency | Cần quy tắc chuẩn hóa, xử lý va chạm và kiểm soát thay đổi dữ liệu đầu vào. |

Với hệ thống nhiều instance, tránh dùng một `AtomicLong` cục bộ như thể nó tạo ra số duy nhất toàn hệ thống. Nếu cần số tăng dần, hãy dùng bộ cấp số có thao tác tăng nguyên tử ở một backend chung. Nếu yêu cầu chỉ là ID duy nhất và không cần tuần tự, UUID hoặc một thuật toán ID phân tán có thể đơn giản hơn.

## 9. Các nguyên tắc khi triển khai generator

**Tính duy nhất:** ID phải duy nhất trong keyspace mục tiêu. Nếu generator chỉ tạo ID duy nhất trong một tiến trình, cần nói rõ giới hạn đó và không triển khai nó như một cơ chế phân tán.

**An toàn đồng thời:** một bean generator thường được dùng chung giữa nhiều request. Tránh trạng thái mutable không được đồng bộ. Nếu phải duy trì counter, hãy dùng cơ chế atomic phù hợp với phạm vi triển khai; atomic trong JVM vẫn không thay thế bộ cấp số phân tán.

**Kiểu dữ liệu:** generator cần hỗ trợ chính xác các kiểu ID mà entity sử dụng. Nên từ chối kiểu không được hỗ trợ thay vì trả về một giá trị không tương thích.

**Giá trị đã tồn tại:** generator chỉ nên được gọi khi ID property chưa có giá trị. Nếu caller đã gán ID, giữ nguyên ID đó để không phá vỡ định danh do nghiệp vụ quản lý.

**Retry và idempotency:** nếu mỗi lần retry đều tạo UUID mới, một yêu cầu nghiệp vụ có thể tạo nhiều entity khác nhau. Với thao tác cần idempotent, cân nhắc nhận idempotency key từ caller hoặc dùng ID xác định từ một khóa nghiệp vụ đã chuẩn hóa.

**Không chứa bí mật:** ID có thể xuất hiện trong URL, log hoặc hệ thống quan sát. Không đưa token, thông tin xác thực hay dữ liệu cá nhân nhạy cảm vào ID.

**Không nhầm với độ bền:** ID duy nhất không làm Map adapter trở thành kho bền vững. Generator chỉ tạo key; vòng đời và độ bền của value phụ thuộc adapter/backend.

## 10. Kiểm thử generator

Nên kiểm tra generator độc lập và kiểm tra tích hợp với `KeyValueTemplate`.

Kiểm tra độc lập với kiểu `String`:

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.data.util.TypeInformation;

class CustomerIdentifierGeneratorTest {

    private final CustomerIdentifierGenerator generator =
            new CustomerIdentifierGenerator();

    @Test
    void createsCustomerIdWithPrefix() {
        String id = generator.generateIdentifierOfType(
                TypeInformation.of(String.class));

        assertThat(id).startsWith("CUS-");
    }
}
```

Kiểm tra tích hợp qua `KeyValueOperations`:

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.data.keyvalue.core.KeyValueOperations;

@SpringBootTest
class CustomerIdentifierIntegrationTest {

    @Autowired
    @Qualifier("customKeyValueTemplate")
    KeyValueOperations keyValues;

    @Autowired
    CustomerRepository customers;

    @Test
    void assignsGeneratedIdWhenInsertingCustomerWithoutId() {
        Customer customer = new Customer("an@example.test");

        keyValues.insert(customer);

        assertThat(customer.getId()).startsWith("CUS-");
        assertThat(keyValues.findById(customer.getId(), Customer.class))
                .isPresent();
    }

    @Test
    void repositoryUsesTheConfiguredTemplateAndGenerator() {
        Customer customer = customers.save(new Customer("binh@example.test"));

        assertThat(customer.getId()).startsWith("CUS-");
        assertThat(customers.findById(customer.getId())).isPresent();
    }
}
```

Trong dự án thực tế, hãy dùng test framework phù hợp để khởi tạo Spring context và inject bean. Nếu dùng store Map, mỗi test nên có dữ liệu cô lập hoặc dọn store sau khi chạy để tránh ảnh hưởng giữa các lần kiểm thử.

Các trường hợp cần kiểm tra thêm:

- Generator trả về đúng kiểu ID cho mọi entity được hỗ trợ.
- Kiểu ID không hỗ trợ tạo lỗi rõ ràng.
- ID đã được gán trước khi insert không bị thay đổi.
- Nhiều lần sinh ID không tạo trùng trong phạm vi yêu cầu.
- Nhiều thread gọi generator đồng thời không làm hỏng trạng thái nội bộ.
- Repository thực sự dùng `KeyValueTemplate` đã cấu hình qua `keyValueTemplateRef`.

## 11. Lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Entity vẫn dùng generator mặc định | Custom generator chỉ được đăng ký thành bean nhưng chưa truyền vào `KeyValueTemplate` | Tạo template bằng constructor ba tham số. |
| Repository không dùng generator tùy chỉnh | Repository đang tham chiếu template bean khác | Kiểm tra `keyValueTemplateRef` và tên bean. |
| Lỗi kiểu khi lưu entity | Generator trả về kiểu không khớp ID property | Kiểm tra `TypeInformation<T>` và hỗ trợ kiểu tường minh. |
| ID null sau khi insert | Entity không có ID property phù hợp hoặc generator trả về null | Kiểm tra metadata `@Id`, giá trị trả về và mapping context. |
| ID trùng giữa các instance | Generator chỉ dùng counter trong bộ nhớ của từng JVM | Dùng UUID hoặc bộ cấp số tập trung có tính nguyên tử. |
| ID thay đổi ngoài ý muốn | Generator được kỳ vọng chạy cả khi ID đã tồn tại | Giữ nguyên ID đã có; chỉ sinh khi ID còn thiếu. |
| Retry tạo nhiều entity | Mỗi lần thử lại sinh một ID ngẫu nhiên mới | Dùng idempotency key hoặc chiến lược ID xác định theo yêu cầu nghiệp vụ. |

## 12. Checklist trước khi đưa generator vào ứng dụng

- Chọn chiến lược dựa trên yêu cầu duy nhất, thứ tự, khả năng đọc và số instance.
- Triển khai `IdentifierGenerator.generateIdentifierOfType(TypeInformation<T>)`.
- Trả về giá trị đúng kiểu và không null cho mọi kiểu ID được hỗ trợ.
- Truyền generator vào constructor ba tham số của `KeyValueTemplate`.
- Nếu dùng repository, cấu hình `@EnableMapRepositories(keyValueTemplateRef = "...")` trỏ tới template đó.
- Giữ nguyên ID do caller hoặc nghiệp vụ cấp trước khi insert.
- Kiểm tra an toàn đồng thời, retry và phạm vi duy nhất của thuật toán.
- Viết test cho kiểu hợp lệ, kiểu không hỗ trợ, ID có sẵn và luồng tích hợp repository.

`IdentifierGenerator` tạo điểm mở rộng nhỏ nhưng quan trọng trong Spring Data KeyValue. Khi generator được nối đúng vào `KeyValueTemplate`, ứng dụng có thể chuẩn hóa cách cấp ID mà vẫn giữ nguyên API repository và mô hình keyspace–key–value. Hiệu quả của lựa chọn này phụ thuộc vào việc thuật toán có đáp ứng đúng phạm vi triển khai và yêu cầu định danh của backend hay không.

## Tài liệu tham khảo

- [Spring Data KeyValue — `IdentifierGenerator` API](https://docs.spring.io/spring-data/keyvalue/docs/current/api/org/springframework/data/keyvalue/core/IdentifierGenerator.html)
- [Spring Data KeyValue — `KeyValueTemplate` API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/KeyValueTemplate.html)
- [Spring Data KeyValue — `KeyValueOperations` API](https://docs.spring.io/spring-data/keyvalue/docs/current/api/org/springframework/data/keyvalue/core/KeyValueOperations.html)
- [Spring Data KeyValue — `EnableMapRepositories` API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/map/repository/config/EnableMapRepositories.html)
