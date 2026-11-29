# Sinh ID tự động và các kiểu ID được hỗ trợ theo phiên bản

Trong Spring Data KeyValue, một bản ghi được định danh bằng **keyspace** và **ID**. Keyspace xác định nhóm dữ liệu, còn ID xác định một entity trong nhóm đó. Khi dùng repository, ID thường được khai báo bằng annotation \`@Id\` của Spring Data.

Điểm cần phân biệt là **khai báo trường ID**, **sinh giá trị ID** và **lưu bản ghi** là ba việc khác nhau. Annotation \`@Id\` giúp Spring Data nhận diện thuộc tính định danh; nó không tự quy định một chiến lược sinh ID chung cho mọi adapter. Với Map adapter, ứng dụng thường nên tạo ID trước khi gọi \`save()\`. Nếu muốn dùng cơ chế sinh ID của Spring Data Commons hoặc một backend khác, phải kiểm tra hỗ trợ của đúng release train và adapter đang sử dụng.

## 1. Keyspace và ID tạo thành định danh logic

Ví dụ entity khách hàng:

\`\`\`java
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
\`\`\`

Trong ví dụ:

- \`@KeySpace("customers")\` đặt entity vào keyspace \`customers\`.
- \`@Id\` đánh dấu thuộc tính định danh của entity.
- Giá trị \`id\` phân biệt các khách hàng bên trong keyspace đó.

Có thể hình dung định danh logic của bản ghi là cặp:

\`\`\`text
(keyspace, id)
("customers", "cus-001")
("customers", "cus-002")
("products",  "cus-001")
\`\`\`

Hai entity ở hai keyspace khác nhau có thể dùng cùng giá trị ID mà vẫn thuộc hai nhóm dữ liệu khác nhau. Vì vậy, ID cần duy nhất trong phạm vi keyspace mà ứng dụng sử dụng, trừ khi backend có quy tắc phạm vi khác.

Keyspace không phải ID và cũng không phải chiến lược sinh ID. Đổi keyspace không tự tạo một ID mới; sinh một UUID cũng không quyết định entity được lưu vào keyspace nào.

## 2. Khai báo ID cho repository

Kiểu ID trong generic của repository cần khớp với kiểu thuộc tính được đánh dấu \`@Id\`:

\`\`\`java
import org.springframework.data.keyvalue.repository.KeyValueRepository;

public interface CustomerRepository
        extends KeyValueRepository<Customer, String> {
}
\`\`\`

Ở đây, \`Customer\` là kiểu entity và \`String\` là kiểu ID. Nếu entity dùng \`UUID\`, repository nên khai báo \`KeyValueRepository<Customer, UUID>\`; nếu dùng \`Long\`, kiểu generic tương ứng là \`Long\`.

Nên dùng annotation \`org.springframework.data.annotation.Id\` của Spring Data. Annotation \`jakarta.persistence.Id\` thuộc JPA và không phải annotation định danh của mô hình Spring Data KeyValue.

## 3. Sinh ID ở tầng ứng dụng

Với Map adapter, cách đơn giản và dễ kiểm soát là tạo ID trong service trước khi lưu. UUID là lựa chọn phù hợp khi cần ID gần như duy nhất mà không cần bộ đếm dùng chung giữa nhiều instance.

Ví dụ entity dùng \`String\`:

\`\`\`java
import java.util.UUID;
import org.springframework.stereotype.Service;

@Service
public class CustomerService {

    private final CustomerRepository repository;

    public CustomerService(CustomerRepository repository) {
        this.repository = repository;
    }

    public Customer create(String name, String email) {
        String id = UUID.randomUUID().toString();

        Customer customer = new Customer(id, name, email);

        return repository.save(customer);
    }
}
\`\`\`

Quy trình diễn ra như sau:

1. Service tạo UUID.
2. UUID được chuyển thành chuỗi và gán vào thuộc tính \`id\`.
3. Repository nhận entity đã có ID và lưu entity vào keyspace tương ứng.
4. Giá trị trả về từ \`save()\` được dùng làm kết quả của thao tác lưu.

Nên trả về entity do \`save()\` trả lại thay vì mặc định tiếp tục dùng đối tượng đầu vào. Một số store có thể trả về một instance đã được cập nhật hoặc chuyển đổi.

Cách làm này có các ưu điểm:

- Không cần truy vấn bộ đếm trước khi tạo bản ghi.
- Có thể tạo ID ở nhiều instance mà không cần đồng bộ bộ đếm.
- Có thể tạo ID trước khi ghi, thuận tiện cho log, sự kiện và liên kết giữa các đối tượng.
- Không phụ thuộc vào một tính năng auto-increment riêng của database.

UUID không bảo đảm tuyệt đối không trùng, nhưng xác suất va chạm của UUID ngẫu nhiên được thiết kế rất thấp. Nếu hệ thống có yêu cầu định dạng ID riêng, có thể dùng ULID, Snowflake ID hoặc một bộ sinh ID khác; những cơ chế đó cần thư viện hoặc logic bổ sung, không phải kiểu ID được Spring Data KeyValue tự sinh mặc định.

## 4. Các kiểu ID thường dùng

Spring Data KeyValue dùng kiểu ID tổng quát trong API repository và adapter. Với Map adapter, khóa Map là đối tượng Java; do đó các kiểu có quy tắc \`equals()\` và \`hashCode()\` ổn định thường có thể dùng làm ID. Backend khác có thể giới hạn kiểu ID hoặc cần chuyển đổi/tuần tự hóa theo cách riêng.

| Kiểu ID | Ví dụ | Khi nào nên dùng | Lưu ý |
|---|---|---|---|
| \`String\` | \`"cus-001"\` hoặc UUID dạng chuỗi | ID dễ đọc, dễ truyền qua REST và log | Cần quy định định dạng, độ dài và chuẩn hóa |
| \`UUID\` | \`UUID.randomUUID()\` | Sinh ID phân tán mà không cần bộ đếm chung | Backend ngoài phải hỗ trợ hoặc chuyển đổi UUID |
| \`Long\` | \`10001L\` | ID số do ứng dụng hoặc hệ thống khác cấp | Map adapter không tự tạo sequence chỉ vì kiểu là Long |
| \`Integer\` | \`1001\` | Dữ liệu nhỏ hoặc ID tương thích hệ thống cũ | Miền giá trị giới hạn; cần kiểm soát tràn số |
| Kiểu tùy chỉnh | \`TenantCustomerId\` | Khi miền nghiệp vụ cần ID có cấu trúc | Cần \`equals()\`, \`hashCode()\` ổn định và hỗ trợ chuyển đổi của adapter |

### 4.1. ID kiểu UUID

Có thể khai báo ID bằng kiểu \`UUID\` thay vì chuyển thành chuỗi:

\`\`\`java
import java.util.UUID;
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("customers")
public class UuidCustomer {

    @Id
    private UUID id;

    private String name;

    protected UuidCustomer() {
    }

    public UuidCustomer(UUID id, String name) {
        this.id = id;
        this.name = name;
    }

    public UUID getId() {
        return id;
    }
}
\`\`\`

Khi tạo entity:

\`\`\`java
UUID id = UUID.randomUUID();
UuidCustomer customer = new UuidCustomer(id, "An");
\`\`\`

Với Map adapter, UUID là một đối tượng khóa hợp lệ nếu được dùng nhất quán. Khi chuyển sang backend ngoài, hãy xác minh backend và serializer có thể lưu/đọc kiểu UUID đó; một số hệ thống chỉ làm việc trực tiếp với chuỗi hoặc byte.

### 4.2. ID kiểu Long

Nếu nghiệp vụ yêu cầu ID tăng dần, có thể tự quản lý bộ đếm trong một tiến trình cho ví dụ học tập:

\`\`\`java
import java.util.concurrent.atomic.AtomicLong;
import org.springframework.stereotype.Component;

@Component
public class LocalCustomerIdGenerator {

    private final AtomicLong sequence = new AtomicLong(0);

    public long nextId() {
        return sequence.incrementAndGet();
    }
}
\`\`\`

Service có thể dùng giá trị đó để tạo entity:

\`\`\`java
long id = idGenerator.nextId();
CustomerWithLongId customer =
        new CustomerWithLongId(id, "An");
repository.save(customer);
\`\`\`

Bộ đếm này chỉ an toàn cho các luồng trong cùng một instance của ứng dụng. Nó bắt đầu lại từ 0 khi JVM khởi động lại và hai instance khác nhau có thể sinh cùng một giá trị. Không dùng bộ đếm trong bộ nhớ làm sequence production khi có nhiều instance hoặc cần dữ liệu bền vững.

Nếu cần ID tăng dần trong môi trường thực tế, hãy dùng sequence hoặc cơ chế cấp phát ID có tính nguyên tử từ hệ thống lưu trữ phù hợp, hoặc một dịch vụ cấp ID dùng chung. Map adapter không tự cung cấp sequence bền vững.

### 4.3. Tránh dùng kiểu nguyên thủy khi cần nhận biết ID chưa được gán

Thuộc tính \`long\` luôn có giá trị mặc định là \`0\`, còn \`Long\` có thể là \`null\`. Nếu logic kiểm tra entity mới dựa vào ID null, kiểu wrapper giúp biểu diễn rõ trạng thái chưa có ID:

\`\`\`java
@Id
private Long id;
\`\`\`

Tuy nhiên, dùng \`Long\` không đồng nghĩa Spring Data tự sinh số. Ứng dụng vẫn phải cấp ID hoặc dùng cơ chế được backend hỗ trợ. Cần thống nhất quy ước ID chưa gán, vì một số hệ thống có thể xem 0 là giá trị hợp lệ.

## 5. Spring Data có tự sinh ID không?

Không nên suy luận rằng cứ đánh dấu \`@Id\` thì Spring Data KeyValue sẽ tự sinh giá trị. \`@Id\` chỉ cung cấp metadata để nhận diện trường định danh. Cơ chế tạo ID còn phụ thuộc vào phiên bản Spring Data Commons, cách mapping context được cấu hình và khả năng của adapter hoặc store.

Với Map adapter, phương án có thể dự đoán được là ứng dụng gán ID trước khi gọi \`insert()\` hoặc \`save()\`. Nếu ID đang null, đừng giả định Map tự tăng số hoặc tự cấp UUID. Hãy kiểm tra hành vi của phiên bản đang dùng và viết một kiểm thử nhỏ để xác nhận.

Cũng cần phân biệt hai thao tác:

- **Sinh ID:** tạo ra một giá trị định danh mới.
- **Nhận biết entity mới:** quyết định repository nên insert hay update entity.

Một entity có ID không null thường được xem là đã có định danh, nhưng quy tắc xác định entity mới còn tùy \`EntityInformation\`, \`Persistable.isNew()\` hoặc cấu hình của store. Việc repository nhận entity mới không tự chứng minh rằng nó sẽ sinh ID.

## 6. Lưu ý về IdentifierGenerator và thay đổi theo phiên bản

Spring Data Commons có bổ sung abstraction \`IdentifierGenerator\` cho các trường hợp cần tùy biến việc tạo định danh trong mapping infrastructure. API này xuất hiện ở các dòng Spring Data Commons mới hơn (từ nhánh 3.4). Tuy nhiên, có API chung không có nghĩa mọi store, adapter hoặc phiên bản Spring Data KeyValue đều tự động gọi generator theo cùng một cách.

Khi muốn sử dụng cơ chế này:

1. Xác định phiên bản Spring Data Commons thực tế từ BOM hoặc dependency tree.
2. Kiểm tra Javadoc và reference documentation của đúng release train.
3. Xác nhận module KeyValue và adapter đang dùng có điểm tích hợp với generator đó.
4. Kiểm tra kiểu đối tượng generator trả về có thể gán hoặc chuyển đổi sang kiểu thuộc tính \`@Id\`.
5. Viết kiểm thử xác nhận ID được tạo, lưu và đọc lại như mong đợi.

Các dòng cũ hơn không nên được giả định có cùng SPI. Với dự án cần tương thích nhiều release train, sinh ID ở tầng ứng dụng thường đơn giản và ổn định hơn việc phụ thuộc vào API mới.

Không nên thêm một annotation kiểu JPA như \`@GeneratedValue\` rồi kỳ vọng Spring Data KeyValue áp dụng chiến lược \`IDENTITY\`, \`SEQUENCE\` hoặc \`TABLE\`. Đó là cơ chế của JPA provider; Spring Data KeyValue không định nghĩa một hợp đồng auto-increment chung như vậy.

| Khía cạnh | Các dòng Spring Data cũ | Các dòng Spring Data Commons mới có IdentifierGenerator |
|---|---|---|
| Nhận diện ID bằng \`@Id\` | Có | Có |
| Repository dùng kiểu ID tổng quát | Có | Có |
| SPI chung cho generator | Không nên giả định có | Có abstraction \`IdentifierGenerator\` từ Commons 3.4 |
| Tự động sinh ID cho mọi KeyValue adapter | Không | Không được bảo đảm chỉ bởi sự tồn tại của SPI |
| Cách an toàn, dễ dự đoán | Gán ID trong ứng dụng hoặc dùng khả năng riêng của adapter | Kiểm tra tích hợp theo release train; có thể cấu hình generator nếu module hỗ trợ |

Bảng này mô tả hợp đồng ở mức Spring Data Commons và KeyValue. Hãy dùng dependency tree để xác định đúng phiên bản đang chạy; không chỉ dựa vào phiên bản Spring Boot khai báo trong file build vì BOM có thể quản lý một phiên bản Spring Data khác với suy đoán ban đầu.

## 7. Kiểm tra ID trước khi lưu

Nên kiểm tra ID ngay tại biên service để tránh tạo bản ghi không có định danh hoặc ghi đè nhầm một bản ghi đã tồn tại.

Ví dụ một hàm kiểm tra đơn giản:

\`\`\`java
import java.util.Objects;
import java.util.UUID;

public class CustomerFactory {

    public Customer create(String name, String email) {
        String id = UUID.randomUUID().toString();

        if (id.isBlank()) {
            throw new IllegalStateException("Generated customer ID is blank");
        }

        return new Customer(id, name, email);
    }
}
\`\`\`

Khi lưu, có thể xác nhận entity được trả về có ID:

\`\`\`java
Customer saved = customerRepository.save(customer);

if (saved.getId() == null || saved.getId().isBlank()) {
    throw new IllegalStateException("Customer ID was not assigned");
}
\`\`\`

Đây là kiểm tra ở tầng ứng dụng. Nếu ID được sinh bởi backend hoặc mapping infrastructure, hãy đọc giá trị ID trên đối tượng trả về và kiểm tra theo hợp đồng của store.

Để kiểm tra tính duy nhất trong phạm vi keyspace, có thể thử tìm trước khi lưu, nhưng thao tác "đọc rồi ghi" không bảo đảm tránh trùng khi nhiều tiến trình cùng chạy. Khi tính duy nhất là yêu cầu bắt buộc, cần cơ chế cấp ID có xác suất va chạm phù hợp hoặc ràng buộc duy nhất do backend thực thi.

## 8. ID tùy chỉnh và composite ID

Một lớp ID tùy chỉnh có thể hữu ích khi muốn gói nhiều thành phần của định danh nghiệp vụ:

\`\`\`java
import java.util.Objects;

public final class CustomerId {

    private final String tenant;
    private final String value;

    public CustomerId(String tenant, String value) {
        this.tenant = Objects.requireNonNull(tenant);
        this.value = Objects.requireNonNull(value);
    }

    public String getTenant() {
        return tenant;
    }

    public String getValue() {
        return value;
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) {
            return true;
        }
        if (!(other instanceof CustomerId that)) {
            return false;
        }
        return tenant.equals(that.tenant) && value.equals(that.value);
    }

    @Override
    public int hashCode() {
        return Objects.hash(tenant, value);
    }
}
\`\`\`

Nếu dùng kiểu này làm ID, entity có thể khai báo:

\`\`\`java
@Id
private CustomerId id;
\`\`\`

Với Map adapter, \`equals()\` và \`hashCode()\` quyết định cách Map nhận diện khóa. Vì vậy, không sửa các trường tham gia định danh sau khi đối tượng đã được dùng làm key. Nếu backend lưu trữ cần serialize ID, phải cấu hình converter/serializer tương ứng.

Composite ID không phải lúc nào cũng được hỗ trợ trực tiếp bởi mọi adapter. Một số backend chỉ nhận chuỗi hoặc khóa có định dạng nhất định. Khi đó, nên chuyển ID miền nghiệp vụ thành một chuỗi chuẩn hóa, ví dụ \`tenant-42:cus-001\`, và kiểm soát quy tắc escape để tránh nhập nhằng.

## 9. Những lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| ID null sau khi gọi save | Ứng dụng chưa gán ID và adapter không tự sinh | Tạo ID trước khi lưu hoặc cấu hình cơ chế generator được hỗ trợ |
| Hai bản ghi ghi đè nhau | Dùng cùng ID trong cùng keyspace | Dùng bộ sinh ID phù hợp và kiểm tra tính duy nhất |
| Repository generic không khớp entity | Kiểu ID trong repository khác kiểu thuộc tính \`@Id\` | Đồng bộ kiểu generic và kiểu trường ID |
| Tìm không thấy bản ghi | ID khi đọc khác kiểu hoặc khác giá trị so với lúc ghi | Dùng cùng kiểu, chuẩn hóa chuỗi và kiểm tra keyspace |
| Map không tìm được khóa tùy chỉnh | \`equals()\`/\`hashCode()\` không ổn định hoặc bị thay đổi | Dùng ID bất biến với quy tắc equality ổn định |
| ID Long trùng sau restart | Bộ đếm chỉ tồn tại trong heap | Dùng sequence bền vững hoặc ID phân tán |
| Backend từ chối UUID hoặc object ID | Adapter/serializer chỉ hỗ trợ một số kiểu khóa | Chuyển đổi ID hoặc dùng kiểu được backend hỗ trợ |
| Nghĩ rằng \`@GeneratedValue\` có hiệu lực | Nhầm annotation JPA với Spring Data KeyValue | Gán ID ở ứng dụng hoặc dùng SPI/adapter đúng phiên bản |

## 10. Quy tắc chọn chiến lược ID

- Dùng **String UUID** khi cần ID dễ truyền qua API, log và lưu trữ.
- Dùng **UUID** khi các lớp trong ứng dụng có thể làm việc trực tiếp với kiểu UUID và backend hỗ trợ chuyển đổi.
- Dùng **Long** khi ID được cấp bởi một sequence hoặc dịch vụ có tính nhất quán; không dùng \`AtomicLong\` cục bộ cho hệ thống nhiều instance.
- Dùng **ID tùy chỉnh** khi miền nghiệp vụ thực sự cần cấu trúc riêng và adapter hỗ trợ kiểu đó.
- Chỉ dựa vào **IdentifierGenerator** sau khi xác minh API và tích hợp của đúng phiên bản Spring Data đang chạy.

Khi thiết kế định danh, hãy xác định rõ phạm vi duy nhất, kiểu dữ liệu, nơi sinh ID và cách backend biểu diễn khóa. Trong Spring Data KeyValue, \`@Id\` cung cấp metadata định danh và keyspace phân nhóm entity; chiến lược sinh ID cần được lựa chọn riêng để phù hợp với phiên bản, adapter và vòng đời dữ liệu của ứng dụng.
