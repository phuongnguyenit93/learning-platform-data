# Chọn kiểu ID và giữ nhất quán giữa entity với repository

Trong module **SPRING_DATA_KEY_VALUE**, mỗi entity được lưu qua một keyspace và được tìm lại bằng định danh của nó. Trường `@Id` xác định giá trị khóa cho một đối tượng; kiểu ID trong khai báo repository cho Spring Data biết kiểu định danh mà các thao tác như `findById`, `existsById` và `deleteById` nhận vào.

Vì vậy, việc chọn ID cần được quyết định cùng lúc ở entity và repository. Một kiểu ID phù hợp phải biểu diễn được định danh ổn định, tránh va chạm trong phạm vi lưu trữ và tương thích với adapter đang dùng. Khi đổi adapter hoặc mở rộng ứng dụng sang nhiều instance, cách tạo ID và cách chuyển đổi ID cũng cần được xem xét.

## 1. ID có vai trò gì trong Spring Data KeyValue?

Spring Data KeyValue ánh xạ một entity vào một keyspace. Có thể hình dung một bản ghi bằng cặp **keyspace + ID**:

```text
KeyValue store
└── keyspace "customers"
    ├── "cus-1001" -> Customer
    └── "cus-1002" -> Customer
```

Trong ví dụ này, `customers` xác định nhóm dữ liệu, còn `cus-1001` là khóa của một Customer trong nhóm đó. ID phải phân biệt được các entity trong cùng keyspace. Hai keyspace khác nhau có thể có cùng một giá trị ID vì chúng thuộc những phạm vi dữ liệu khác nhau.

Spring Data nhận diện thuộc tính định danh thông qua annotation `@Id` của Spring Data:

```java
import org.springframework.data.annotation.Id;

public class Customer {

    @Id
    private String id;

    private String name;
}
```

`@Id` đánh dấu thuộc tính làm định danh của entity. Đây là annotation của Spring Data, không phải annotation `@Id` riêng của một hệ quản trị cơ sở dữ liệu. Khi dùng Spring Data KeyValue, mapping context và adapter dựa vào metadata entity để thực hiện thao tác theo ID.

Repository khai báo kiểu ID ở tham số generic thứ hai:

```java
import org.springframework.data.keyvalue.repository.KeyValueRepository;

public interface CustomerRepository
        extends KeyValueRepository<Customer, String> {
}
```

Ở đây, `Customer` là kiểu entity và `String` là kiểu ID. Hai khai báo phải nhất quán: trường `Customer.id` là `String`, repository cũng dùng `String`.

## 2. Các kiểu ID thường dùng

Không có một kiểu ID duy nhất phù hợp cho mọi ứng dụng. Hãy chọn theo nguồn định danh, yêu cầu tích hợp và adapter.

| Kiểu ID | Khi phù hợp | Điều cần lưu ý |
|---|---|---|
| `String` | Mã nghiệp vụ, mã từ hệ thống ngoài hoặc UUID được biểu diễn thành chuỗi | Dễ đọc và dễ trao đổi; cần chuẩn hóa định dạng và tránh trùng |
| `UUID` | Muốn tạo định danh duy nhất ở phía ứng dụng mà không cần bộ đếm tập trung | Kiểm tra adapter và cơ chế chuyển đổi của backend khi lưu hoặc truy vấn |
| `Long` | Hệ thống cần ID số tăng dần hoặc tương thích với nguồn dữ liệu hiện có | Cần nơi cấp số an toàn; Map adapter không tự cung cấp sequence cơ sở dữ liệu |
| `Integer` | Dữ liệu nhỏ, có miền định danh được kiểm soát | Miền giá trị hữu hạn; phải quản lý nguy cơ hết số và trùng ID |
| Kiểu giá trị tùy chỉnh | Mô hình có định danh miền nghiệp vụ phức tạp | Cần bảo đảm mapping, chuyển đổi, so sánh và hỗ trợ của adapter |

### Dùng String

`String` là lựa chọn linh hoạt khi ID đến từ hệ thống khác, mã nghiệp vụ hoặc UUID được chuyển thành chuỗi. Nó cũng thuận tiện khi cần hiển thị, ghi log hoặc truyền ID qua API.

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

    public String getId() {
        return id;
    }
}

public interface CustomerRepository
        extends KeyValueRepository<Customer, String> {
}
```

Nếu muốn tạo ID dạng UUID nhưng giữ kiểu repository là `String`, có thể sinh chuỗi trước khi lưu:

```java
String customerId = UUID.randomUUID().toString();
Customer customer = new Customer(customerId, "Lan");

customerRepository.save(customer);
Customer loaded = customerRepository.findById(customerId)
        .orElseThrow();
```

Trong ví dụ, kiểu dữ liệu xuyên suốt vẫn là `String`: thuộc tính entity, biến ID và generic của repository đều cùng kiểu.

### Dùng UUID

Nếu muốn giữ kiểu UUID trong mô hình Java, hãy khai báo `UUID` ở cả entity và repository:

```java
@KeySpace("orders")
public class Order {

    @Id
    private UUID id;

    private String description;

    protected Order() {
    }

    public Order(String description) {
        this.id = UUID.randomUUID();
        this.description = description;
    }

    public UUID getId() {
        return id;
    }
}

public interface OrderRepository
        extends KeyValueRepository<Order, UUID> {
}
```

Ứng dụng tạo UUID trước khi gọi `save`, nên ID đã có sẵn khi entity được đưa vào repository. Cách này tránh phụ thuộc vào một bộ cấp số tập trung. Tuy nhiên, khi thay adapter, cần xác minh backend có thể lưu và truy vấn UUID đúng cách hay cần converter sang chuỗi hoặc kiểu dữ liệu khác.

### Dùng Long hoặc Integer

ID dạng số phù hợp khi hệ thống đã có quy tắc cấp số, hoặc cần tương thích với một nguồn dữ liệu sử dụng khóa số.

```java
@KeySpace("inventory-items")
public class InventoryItem {

    @Id
    private Long id;

    private String sku;

    protected InventoryItem() {
    }

    public InventoryItem(Long id, String sku) {
        this.id = id;
        this.sku = sku;
    }
}

public interface InventoryItemRepository
        extends KeyValueRepository<InventoryItem, Long> {
}
```

Ví dụ này giả định ứng dụng đã nhận được ID từ một nguồn cấp số. Với Map adapter, không nên mặc định rằng khai báo `Long` sẽ tự tạo giá trị tăng dần như cột identity hoặc sequence trong cơ sở dữ liệu quan hệ. Nếu tự dùng bộ đếm trong một tiến trình, cần xử lý khởi tạo, đồng thời và nguy cơ trùng khi chạy nhiều instance. Khi có nhiều instance, bộ cấp ID phải dùng cơ chế phối hợp phù hợp hoặc chọn UUID.

Với ID số có thể chưa được gán, kiểu bao `Long` hoặc `Integer` thường thể hiện trạng thái chưa có giá trị rõ ràng hơn kiểu nguyên thủy `long` hoặc `int`, vốn luôn có giá trị mặc định là `0`.

## 3. Giữ kiểu ID nhất quán giữa Entity và Repository

Quy tắc cơ bản là kiểu của thuộc tính `@Id` phải trùng với kiểu ID được khai báo ở repository:

| Thuộc tính trong entity | Repository | Đánh giá |
|---|---|---|
| `String id` | `KeyValueRepository<Customer, String>` | Nhất quán |
| `UUID id` | `KeyValueRepository<Order, UUID>` | Nhất quán |
| `Long id` | `KeyValueRepository<InventoryItem, Long>` | Nhất quán |
| `String id` | `KeyValueRepository<Customer, Long>` | Không nhất quán |
| `UUID id` | `KeyValueRepository<Order, String>` | Không nhất quán nếu không có thiết kế chuyển đổi rõ ràng |

Khi kiểu ID không khớp, các lời gọi repository có thể không biên dịch hoặc buộc mã gọi phải chuyển đổi tùy tiện. Ngay cả khi một adapter có thể chuyển đổi một số kiểu, không nên dựa vào chuyển đổi ngầm không được quy định trong mô hình.

Các thao tác thường dùng đều nhận kiểu ID từ generic của repository:

```java
String id = "cus-1001";

customerRepository.findById(id);
customerRepository.existsById(id);
customerRepository.deleteById(id);
```

Khi repository được khai báo với `String`, hãy dùng `String` nhất quán ở service, controller, DTO và các thông điệp trao đổi. Nếu API nhận ID từ URL, chuyển đổi và kiểm tra dữ liệu tại biên ứng dụng trước khi gọi repository.

## 4. Chọn ID ổn định và không thay đổi sau khi lưu

ID là định danh của bản ghi, vì vậy cần ổn định trong suốt vòng đời entity. Nếu thay đổi ID của một entity đã lưu, thao tác lưu tiếp theo có thể tạo một khóa mới trong khi bản ghi cũ vẫn còn ở khóa trước. Hành vi chính xác phụ thuộc adapter và thao tác repository, nên không dùng việc sửa ID như cách đổi tên bản ghi.

Nếu cần thay đổi một định danh nghiệp vụ, hãy giữ ID lưu trữ ổn định và cập nhật thuộc tính nghiệp vụ riêng. Ví dụ, `customerId` có thể là UUID bất biến, trong khi email hoặc tên hiển thị được phép thay đổi.

Tránh các cách tạo ID sau:

- Dùng `hashCode()` của entity làm ID. Hash code không phải định danh duy nhất và có thể thay đổi khi thuộc tính thay đổi.
- Dùng thời gian hiện tại đơn thuần, vì nhiều thao tác có thể xảy ra trong cùng đơn vị thời gian hoặc đồng hồ giữa các máy không đồng nhất.
- Dùng email hoặc tên có thể thay đổi làm ID nếu nghiệp vụ không bảo đảm chúng bất biến và duy nhất.
- Dùng số tăng dần cục bộ trong nhiều instance mà không có cơ chế cấp số phối hợp.

Một ID tốt nên được tạo theo quy tắc rõ ràng, không phụ thuộc vào thuộc tính có thể chỉnh sửa và không thay đổi khi entity được cập nhật.

## 5. Phân biệt ID lưu trữ với mã nghiệp vụ

Mã nghiệp vụ giúp con người và hệ thống nghiệp vụ nhận biết một đối tượng. ID lưu trữ giúp adapter định vị entity. Hai giá trị có thể giống nhau nếu mã nghiệp vụ thực sự bất biến và duy nhất, nhưng không bắt buộc phải đồng nhất.

Ví dụ, một sản phẩm có thể có ID nội bộ là UUID và SKU do bộ phận kinh doanh quản lý:

```java
@KeySpace("products")
public class Product {

    @Id
    private UUID id;

    private String sku;
    private String name;
}

public interface ProductRepository
        extends KeyValueRepository<Product, UUID> {
}
```

Ở đây, repository tìm bản ghi bằng UUID. SKU là thuộc tính nghiệp vụ và có thể được dùng trong truy vấn theo thuộc tính nếu adapter hỗ trợ truy vấn tương ứng. Không nên mặc định rằng việc đánh dấu SKU là `@Id` sẽ tự tạo ràng buộc duy nhất giống một unique index của cơ sở dữ liệu.

Nếu chọn SKU làm ID, ứng dụng phải bảo đảm quy tắc chuẩn hóa và tính duy nhất của SKU trong keyspace. Ví dụ, cần quyết định chữ hoa/chữ thường có phân biệt hay không, có loại bỏ khoảng trắng hay không và điều gì xảy ra khi SKU được thay đổi.

## 6. Phạm vi duy nhất của ID và keyspace

Trong mô hình key-value, ID được hiểu trong phạm vi keyspace của entity. Ví dụ, hai nhóm `customers` và `orders` có thể cùng chứa chuỗi `1001` mà không xung đột vì chúng là hai không gian khóa khác nhau:

```text
KeyValue store
├── keyspace "customers"
│   └── "1001" -> Customer
└── keyspace "orders"
    └── "1001" -> Order
```

Nhưng hai Customer cùng keyspace `customers` không thể dùng chung một ID nếu cần được lưu như hai bản ghi độc lập. Khi lưu một entity khác với cùng cặp keyspace và ID, dữ liệu có thể ghi đè hoặc thay thế bản ghi đang tồn tại tùy adapter.

Nếu dữ liệu nhiều tenant dùng chung một keyspace, cần đưa tenant vào quy tắc định danh hoặc chọn cách phân vùng được backend hỗ trợ. Chẳng hạn, ID chuỗi có thể có dạng `tenant-42:customer-1001`. Khi ghép thành chuỗi, phải quy định cách escape dấu phân cách và chuẩn hóa thành phần để tránh hai tổ hợp khác nhau tạo ra cùng một chuỗi.

Phạm vi ID không thay thế kiểm soát truy cập. Dù ID có chứa tenant, ứng dụng vẫn phải xác thực tenant hiện tại và kiểm tra quyền truy cập trước khi đọc hoặc sửa dữ liệu.

## 7. ID ghép và kiểu định danh tùy chỉnh

Một số mô hình cần định danh gồm nhiều thành phần, ví dụ mã tenant cùng mã bản ghi. Trước khi dùng một kiểu ID tùy chỉnh, hãy kiểm tra khả năng mapping và chuyển đổi của adapter. Các thao tác repository cần dùng cùng một kiểu ID và cùng quy tắc bằng nhau (`equals`/`hashCode`) để việc tra cứu nhất quán.

Với ứng dụng nhỏ, một chuỗi chuẩn hóa có thể là lựa chọn đơn giản:

```java
String id = tenantId + ":" + customerNumber;
```

Đoạn mã trên chỉ an toàn khi hai thành phần không thể chứa dấu `:` hoặc đã có quy tắc escape rõ ràng. Nếu thành phần có thể chứa dấu phân cách, hãy dùng encoding có thể đảo ngược hoặc một kiểu ID bất biến với converter được cấu hình và kiểm thử.

Không nên đưa một class ID tùy chỉnh vào repository rồi giả định mọi adapter đều hiểu class đó. Khi đổi adapter, xác minh cách backend biểu diễn khóa, cách chuyển đổi từ giá trị bên ngoài sang kiểu Java và cách so sánh khóa khi đọc lại.

## 8. Tạo ID trước khi lưu và kiểm tra vòng đời entity

Với Map adapter, cách dễ kiểm soát là tạo ID ở phía ứng dụng trước khi gọi repository. Ví dụ sau sử dụng chuỗi UUID:

```java
import java.util.UUID;
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("notes")
public class Note {

    @Id
    private String id;

    private String content;

    protected Note() {
    }

    public static Note create(String content) {
        Note note = new Note();
        note.id = UUID.randomUUID().toString();
        note.content = content;
        return note;
    }

    public String getId() {
        return id;
    }
}

public interface NoteRepository
        extends KeyValueRepository<Note, String> {
}
```

Sử dụng:

```java
Note note = Note.create("Nội dung cần ghi nhớ");
noteRepository.save(note);

String id = note.getId();
Note loaded = noteRepository.findById(id)
        .orElseThrow();

noteRepository.deleteById(id);
```

Trong quy trình này, ID được tạo đúng một lần khi tạo entity. Khi cập nhật nội dung, giữ nguyên ID và lưu lại entity. Khi xóa, truyền đúng kiểu ID mà repository đã khai báo.

Không nên giả định Map adapter tự sinh ID giống một cơ sở dữ liệu có sequence. Nếu ứng dụng cần cơ chế sinh ID tự động chung cho nhiều loại adapter, hãy thiết kế một dịch vụ hoặc chiến lược sinh ID riêng và kiểm thử nó với backend thực tế.

## 9. Kiểm thử tính nhất quán của ID

Một kiểm thử repository nên xác minh ít nhất các hành vi sau:

1. Entity được tạo với ID khác null và đúng kiểu đã chọn.
2. `save` lưu entity vào keyspace mong muốn.
3. `findById` với đúng kiểu ID tìm lại được entity.
4. `existsById` trả về kết quả phù hợp trước và sau khi xóa.
5. Hai entity khác nhau trong cùng keyspace không dùng chung ID.
6. Entity ở keyspace khác có thể có cùng giá trị ID nếu mô hình cho phép.
7. Nếu ID được tạo từ UUID hoặc bộ cấp số, kiểm tra quy tắc sinh ID khi có nhiều thao tác đồng thời.

Ví dụ kiểm thử đơn giản với repository:

```java
@Test
void savesAndFindsCustomerByStringId() {
    Customer customer = new Customer("cus-1001", "Lan");

    customerRepository.save(customer);

    Customer loaded = customerRepository.findById("cus-1001")
            .orElseThrow();

    assertEquals("cus-1001", loaded.getId());
    assertTrue(customerRepository.existsById("cus-1001"));
}
```

Khi dùng adapter khác ngoài Map, hãy chạy lại kiểm thử với backend đó. Đặc biệt, cần xác minh ID có được chuyển đổi giống nhau khi ghi và đọc, và các giá trị có định dạng khác nhau có vô tình được coi là hai khóa riêng hay không.

## 10. Checklist lựa chọn ID

Trước khi hoàn thiện entity và repository, hãy trả lời các câu hỏi sau:

| Câu hỏi | Quyết định cần có |
|---|---|
| ID do ai tạo? | Ứng dụng, hệ thống ngoài hay dịch vụ cấp số tập trung |
| Kiểu Java là gì? | `String`, `UUID`, `Long`, `Integer` hoặc kiểu giá trị đã được hỗ trợ |
| Kiểu trong entity và repository có khớp không? | Cùng một kiểu ID ở `@Id` và generic thứ hai của repository |
| ID có ổn định không? | Không thay đổi khi thuộc tính nghiệp vụ được cập nhật |
| Phạm vi duy nhất ở đâu? | Trong keyspace, tenant hoặc phạm vi nghiệp vụ đã xác định |
| Adapter có hỗ trợ không? | Kiểm tra mapping, converter và cách backend biểu diễn khóa |
| Nhiều instance có tạo ID đồng thời không? | Dùng cơ chế sinh ID không va chạm hoặc bộ cấp số phối hợp |
| Có kế hoạch đổi kiểu ID không? | Xác định chuyển đổi, tương thích dữ liệu cũ và kiểm thử migration |

Với Spring Data KeyValue, lựa chọn ID tốt giúp entity và repository làm việc nhất quán, đồng thời giảm phụ thuộc vào chi tiết của adapter. Hãy xác định kiểu ID, quy tắc sinh và phạm vi duy nhất ngay khi thiết kế entity; sau đó giữ các quyết định đó nhất quán trong repository, service và mọi backend mà ứng dụng sử dụng.
