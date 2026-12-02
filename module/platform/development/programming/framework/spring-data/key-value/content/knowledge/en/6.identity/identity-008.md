# Khóa trùng, ID null và khác biệt giữa kiểu nguyên thủy với kiểu bao

Trong Spring Data KeyValue, ID của entity được dùng làm key để định vị value bên trong một keyspace. Vì vậy, hai entity có cùng ID trong cùng keyspace sẽ cạnh tranh cùng một vị trí lưu trữ. ID null cũng gây vấn đề vì hệ thống không có giá trị định danh ổn định để tạo key. Khi chọn kiểu ID, cần hiểu thêm khác biệt giữa kiểu nguyên thủy như `long` và kiểu bao như `Long`: kiểu nguyên thủy luôn có giá trị mặc định, còn kiểu bao có thể biểu diễn trạng thái chưa được gán.

Với module `SPRING_DATA_KEY_VALUE`, các quy tắc này ảnh hưởng trực tiếp tới cách Repository xác định entity mới hay đã tồn tại, cách `save` lựa chọn thao tác ghi, và cách `KeyValueTemplate` cùng adapter xử lý trùng key. `MapKeyValueAdapter` lưu dữ liệu trong bộ nhớ, nhưng quy tắc định danh theo keyspace và ID vẫn cần được thiết kế rõ ràng.

## 1. ID định danh một entity trong keyspace

Spring Data nhận diện thuộc tính ID qua `@Id`. Keyspace xác định nhóm dữ liệu, còn ID xác định một value trong nhóm đó. Có thể hình dung địa chỉ của một entity là cặp `(keyspace, id)`:

```text
customers
  C-100 -> Customer(id=C-100, name=Linh)
  C-101 -> Customer(id=C-101, name=Minh)

orders
  C-100 -> Order(id=C-100, total=1250000)
```

ID `C-100` xuất hiện ở cả `customers` và `orders` không nhất thiết là xung đột vì hai entity thuộc hai keyspace khác nhau. Nhưng hai `Customer` cùng dùng ID `C-100` trong keyspace `customers` sẽ trỏ tới cùng một vị trí logic.

Ví dụ entity:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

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

    public String getName() {
        return name;
    }
}
```

`@KeySpace("customers")` xác định keyspace cho entity; `@Id` đánh dấu thuộc tính được dùng làm định danh. Nếu không chỉ định keyspace tường minh, quy tắc mặc định của mapping context/adapter sẽ quyết định keyspace. Không nên tự suy luận keyspace từ tên bảng SQL hay tên repository.

## 2. Hai entity cùng ID có thể ghi đè cùng một value

Xét hai đối tượng:

```java
Customer first = new Customer("C-100", "Linh");
Customer second = new Customer("C-100", "Minh");
```

Cả hai có cùng keyspace `customers` và cùng ID `C-100`. Nếu thao tác ghi là một phép cập nhật/đặt value theo key, lần ghi sau có thể thay value trước đó. Hệ thống không tự tạo một bản ghi thứ hai chỉ vì hai object Java khác nhau.

Điều này đặc biệt quan trọng khi dùng `save`. Với repository KeyValue thông thường, `save` dựa vào thông tin entity để xác định entity mới hay đã tồn tại: entity mới được chuyển qua thao tác insert; entity đã có ID được chuyển qua thao tác update. Do đó, hai object có cùng ID khác null thường được xem là cùng một định danh và thao tác save sau có thể cập nhật value đang nằm ở key đó.

### Phân biệt `insert`, `update` và `save`

| Thao tác | Ý nghĩa | Hành vi với key đã tồn tại |
|---|---|---|
| `insert` | Thêm một entity mới với định danh chưa được dùng | Theo hợp đồng insert của KeyValueTemplate, key đã tồn tại được xem là trùng và có thể phát sinh `DuplicateKeyException` |
| `update` | Ghi nội dung mới cho định danh đã xác định | Value ở key tương ứng được thay bằng entity được cập nhật |
| Repository `save` | Chọn insert hoặc update dựa trên trạng thái mới/cũ của entity | Nếu entity được nhận diện là cũ, save đi theo nhánh update; không phải cơ chế phát hiện hai object Java có cùng ID |

Vì vậy, cần phân biệt hai tình huống: gọi `insert` vào một key đã có dữ liệu là vi phạm ngữ nghĩa thêm mới; gọi `save` với một entity có ID đã được gán thường là yêu cầu lưu/cập nhật value tại ID đó. Nếu nghiệp vụ cần từ chối mọi lần ghi trùng, hãy dùng thao tác thêm mới phù hợp và xác minh adapter/backend bảo đảm tính duy nhất theo yêu cầu.

Một bước `exists` hoặc `findById` trước khi ghi có thể giúp hiển thị thông báo thân thiện, nhưng kiểm tra rồi ghi là hai thao tác riêng. Khi có nhiều luồng cùng ghi, cả hai có thể cùng thấy key chưa tồn tại. Bảo đảm chống trùng trong môi trường đồng thời cần thao tác nguyên tử hoặc constraint do backend cung cấp; không nên coi một lần kiểm tra ở tầng service là ràng buộc duy nhất tuyệt đối.

## 3. ID null không phải một chiến lược định danh

ID null có nghĩa entity chưa mang giá trị định danh. Khi Repository cần quyết định entity mới hay cũ, giá trị null thường được dùng để nhận diện entity mới. Nhưng điều đó không có nghĩa mọi adapter tự động sinh ID.

Với thao tác insert entity, Spring Data cần lấy ID để kết hợp với keyspace và xác định vị trí ghi. Nếu ID vẫn null, thao tác có thể bị từ chối vì không thể tạo key hợp lệ theo hợp đồng lưu trữ. `MapKeyValueAdapter` không nên được xem là bộ sinh ID chung cho mọi entity.

Một cách đơn giản là ứng dụng gán ID trước khi gọi `save`:

```java
import java.util.UUID;

Customer customer = new Customer(
        UUID.randomUUID().toString(),
        "Linh"
);

customerRepository.save(customer);
```

Với cách này, ID đã tồn tại trên entity trước khi Repository chọn nhánh insert/update. Nếu ứng dụng dùng một bộ sinh ID khác, cần bảo đảm ID được gán đúng thời điểm và không va chạm trong phạm vi keyspace.

### Đừng nhầm ID null với chuỗi rỗng hoặc số 0

`null`, `""`, `0` và `"0"` là các giá trị khác nhau. Nếu ID là chuỗi, chuỗi rỗng vẫn là một giá trị đã được gán; nếu ID là kiểu số, số 0 vẫn là một giá trị số. Việc một giá trị có được xem là “mới” hay không phụ thuộc kiểu ID và chiến lược xác định trạng thái mới của Spring Data.

Không nên dùng chuỗi rỗng hoặc số 0 làm ký hiệu chưa gán ID trừ khi ứng dụng đã định nghĩa và kiểm soát rõ quy tắc đó. Hãy dùng `null` với kiểu bao khi cần biểu diễn trạng thái chưa có ID, rồi gán một ID hợp lệ trước khi lưu.

## 4. Kiểu nguyên thủy và kiểu bao có trạng thái mặc định khác nhau

Trong Java, kiểu nguyên thủy không thể nhận `null`. Một thuộc tính `long` chưa được gán có giá trị mặc định `0`. Kiểu bao `Long` có thể là `null` cho đến khi ứng dụng gán giá trị.

| Khai báo ID | Giá trị mặc định của field | Có thể biểu diễn chưa gán bằng `null`? |
|---|---:|---|
| `long id` | `0L` | Không |
| `Long id` | `null` | Có |
| `int id` | `0` | Không |
| `Integer id` | `null` | Có |
| `String id` | `null` | Có |
| `UUID id` | `null` | Có |

Ví dụ với kiểu nguyên thủy:

```java
@KeySpace("legacy-customers")
public class LegacyCustomer {

    @Id
    private long id;

    private String name;
}
```

Một object mới tạo bằng constructor mặc định có `id == 0L`, dù ứng dụng chưa chủ động gán ID. Theo chiến lược xác định entity mới mặc định của Spring Data, giá trị số 0 trên thuộc tính ID nguyên thủy thường được xem là dấu hiệu entity mới.

Với kiểu bao:

```java
@KeySpace("customers")
public class CustomerRecord {

    @Id
    private Long id;

    private String name;
}
```

Object mới có `id == null`, nên trạng thái chưa được gán có thể được biểu diễn trực tiếp. Sau khi gán `id = 0L`, đây là một ID có giá trị; nó không còn tương đương với `null`.

### Hệ quả khi ID bằng 0

Với ID kiểu nguyên thủy, `0` là giá trị mặc định và thường được Spring Data xem là dấu hiệu entity mới theo chiến lược mặc định. Nếu miền nghiệp vụ cho phép ID số 0 là một định danh hợp lệ, điều này có thể gây nhầm lẫn: entity có thể liên tục bị phân loại là mới thay vì đã tồn tại.

Kiểu bao `Long` cho phép phân biệt rõ `null` (chưa gán) với `0L` (ID hợp lệ). Đây là một lý do thực tế để ưu tiên kiểu bao khi ID có thể được sinh sau khi tạo object hoặc khi số 0 có ý nghĩa nghiệp vụ.

Lưu ý: Spring Data có thể sử dụng `@Version` hoặc entity tự triển khai `Persistable` để xác định trạng thái mới theo chiến lược khác. Khi có các cơ chế này, cần kiểm tra chiến lược thực tế thay vì chỉ nhìn ID. Quy tắc ID null/primitive zero mô tả cách xác định phổ biến mặc định.

## 5. Ví dụ Repository và cách ID ảnh hưởng đến `save`

Repository có thể khai báo như sau:

```java
import org.springframework.data.repository.CrudRepository;

public interface CustomerRecordRepository
        extends CrudRepository<CustomerRecord, Long> {
}
```

Với entity dùng `Long`:

```java
CustomerRecord customer = new CustomerRecord();
customer.setName("Linh");

// id đang null: entity thường được nhận diện là mới.
// Ứng dụng cần gán ID trước khi thao tác insert nếu không có cơ chế sinh ID.
customer.setId(100L);
customerRecordRepository.save(customer);
```

Khi tải entity và thay đổi thuộc tính:

```java
CustomerRecord existing = customerRecordRepository.findById(100L)
        .orElseThrow();

existing.setName("Linh Nguyen");
customerRecordRepository.save(existing);
```

ID vẫn là `100L`, nên Repository xem đây là entity đã có định danh và đi theo nhánh update. Nếu một object khác được tạo với ID `100L` rồi gọi `save`, nó cũng trỏ tới cùng keyspace/key. Nếu mục tiêu là thêm bản ghi mới, cần cấp ID mới.

Các đoạn mã trên minh họa luồng khái niệm; constructor, getter/setter và cấu hình repository cần được bổ sung theo cấu trúc ứng dụng thực tế.

## 6. Quy tắc thiết kế ID an toàn

Khi thiết kế entity KeyValue, hãy xác định rõ các quy tắc sau:

1. **Phạm vi duy nhất:** ID có duy nhất trong một keyspace hay phải duy nhất trên toàn ứng dụng? KeyValue thường định vị theo cặp keyspace và ID; nếu cần phạm vi rộng hơn, phải thiết kế namespace hoặc quy tắc ID tương ứng.
2. **Thời điểm sinh ID:** ID được tạo tại ứng dụng, tại một dịch vụ ID, hay bởi backend? Chỉ dựa vào cơ chế đã cấu hình và kiểm thử.
3. **Giá trị chưa gán:** chọn kiểu bao nếu cần biểu diễn trạng thái chưa có ID; tránh dùng giá trị mặc định của primitive như một sentinel không được kiểm soát.
4. **Hành vi khi trùng:** quyết định trường hợp trùng phải bị từ chối hay được cập nhật; chọn `insert` hoặc `save` theo ngữ nghĩa nghiệp vụ.
5. **Tính đồng thời:** nếu nhiều tiến trình có thể cấp hoặc ghi cùng ID, cần cơ chế tạo ID ít va chạm và bảo đảm uniqueness nguyên tử ở backend nếu nghiệp vụ yêu cầu.
6. **Tính ổn định:** sau khi lưu, không thay ID của entity một cách tùy tiện. Đổi ID thực chất là di chuyển value từ key cũ sang key mới và có thể cần cập nhật tham chiếu liên quan.

UUID thường phù hợp khi muốn sinh ID ở ứng dụng mà không cần bộ đếm trung tâm. ID số tăng dần có thể thuận tiện khi cần thứ tự hoặc hiển thị ngắn, nhưng việc cấp phát an toàn giữa nhiều instance cần một cơ chế phối hợp. Dù chọn kiểu nào, vẫn phải xác định phạm vi duy nhất và cách xử lý va chạm.

## 7. Kiểm thử khóa trùng, null và kiểu ID

Nên kiểm thử các trường hợp sát với quy tắc định danh của ứng dụng:

| Trường hợp | Điều cần xác nhận |
|---|---|
| Hai entity cùng ID, cùng keyspace | Lần insert thứ hai được xử lý theo ngữ nghĩa duplicate; save/update có thể thay value hiện tại |
| Hai entity cùng ID, khác keyspace | Không bị nhầm thành cùng một địa chỉ lưu trữ nếu adapter phân tách keyspace đúng |
| Entity có ID null | Repository nhận diện trạng thái mới; thao tác insert không âm thầm tạo một định danh không mong muốn |
| Entity có ID kiểu `Long` bằng `0L` | Giá trị 0 được xử lý như ID đã gán theo chiến lược mặc định |
| Entity có ID kiểu `long` chưa gán | Giá trị mặc định 0 được tính đến trong chiến lược xác định entity mới |
| Hai luồng cùng cấp một ID | Backend có bảo đảm chống ghi trùng nguyên tử theo yêu cầu không |
| Đổi ID sau khi đã lưu | Ứng dụng xử lý key cũ, key mới và các tham chiếu liên quan ra sao |

Với `MapKeyValueAdapter`, các bài kiểm thử có thể xác nhận hành vi trong bộ nhớ của adapter đang dùng. Chúng không chứng minh rằng một adapter khác có cùng cách xử lý duplicate, transaction hay đồng bộ giữa nhiều instance. Cần kiểm thử lại trên backend thực tế trước khi dựa vào các bảo đảm đó.

## 8. Ghi nhớ

- Địa chỉ logic của entity là cặp `(keyspace, id)`; trùng ID trong cùng keyspace có thể ghi vào cùng một vị trí.
- `insert` mang ngữ nghĩa thêm mới và có thể báo `DuplicateKeyException` khi key đã tồn tại; `update` thay value; Repository `save` chọn nhánh dựa trên trạng thái mới/cũ.
- ID null thường biểu thị entity mới, nhưng không có nghĩa mọi adapter tự sinh ID. Hãy cấp ID trước khi lưu nếu không cấu hình cơ chế sinh ID.
- `long` và `int` không thể null, có giá trị mặc định 0; `Long` và `Integer` có thể null. Theo chiến lược mặc định, primitive numeric ID bằng 0 thường được xem là mới.
- Kiểu bao giúp phân biệt rõ ID chưa gán với ID hợp lệ bằng 0. Cân nhắc dùng `Long`, `Integer`, `String` hoặc `UUID` khi cần trạng thái chưa gán.
- `@Version` hoặc `Persistable` có thể thay đổi cách xác định entity mới; cần xác minh chiến lược đang áp dụng.
- Kiểm tra tồn tại trước khi ghi không thay thế cho bảo đảm nguyên tử chống trùng của backend khi có ghi đồng thời.

