# Gán ID trước khi lưu và quy tắc nhận diện đối tượng mới

Trong module `SPRING_DATA_KEY_VALUE`, ta thực hành với entity, keyspace, `KeyValueTemplate` và repository cho dữ liệu dạng khóa–giá trị. Mỗi entity được đặt trong một keyspace và được truy cập thông qua một khóa định danh. Ứng dụng cần tạo hoặc nhận ID trước khi lưu, sau đó giữ ID ổn định trong suốt vòng đời của entity. ID trả lời câu hỏi **đối tượng nào** đang được thao tác; trạng thái mới hay đã tồn tại giúp Spring Data quyết định **nên lưu entity theo nhánh nào**. Hai khái niệm liên quan nhưng không đồng nhất.

Điểm dễ nhầm xuất hiện khi ứng dụng tự gán ID, chẳng hạn dùng UUID hoặc mã nghiệp vụ. Một entity mới có thể đã mang ID khác `null`, trong khi quy tắc mặc định của Spring Data có thể xem nó là entity đã tồn tại. Bài học này giải thích cách gán ID trước khi lưu, cách Spring Data nhận diện entity mới và cách biểu đạt trạng thái đó khi ứng dụng tự quản lý ID.

## 1. ID xác định entity trong keyspace

Một entity cần có property được đánh dấu bằng `@Id` để Spring Data nhận diện khóa:

```java
import org.springframework.data.annotation.Id;

public class Product {

    @Id
    private String id;

    private String name;
    private long price;
}
```

`id` là định danh được dùng để lưu và tìm entity trong keyspace của `Product`. `name` và `price` là thuộc tính mô tả; thay đổi chúng không làm thay đổi danh tính của sản phẩm. Với cùng một keyspace, hai entity khác nhau không nên dùng cùng một ID.

Keyspace tạo phạm vi cho khóa. Ví dụ, ID `42` trong keyspace sản phẩm và ID `42` trong keyspace khách hàng có thể chỉ hai entity khác nhau. Vì vậy, ID cần duy nhất trong phạm vi keyspace tương ứng; không nhất thiết mọi loại entity trong toàn ứng dụng phải dùng chung một dải số.

| Thành phần | Vai trò | Ví dụ |
|---|---|---|
| Entity | Đối tượng được ánh xạ và lưu trữ | `Product` |
| Keyspace | Phạm vi chứa entity cùng loại | `products` |
| ID | Định danh entity trong keyspace | `prd-8f3a...` |
| Property | Dữ liệu mô tả entity | `name`, `price` |
| Trạng thái mới/cũ | Giúp repository chọn cách lưu | `isNew()` |

Không dùng thuộc tính có thể thay đổi như tên sản phẩm làm ID nếu tên đó không được bảo đảm duy nhất và bất biến. Khi ID thay đổi, ứng dụng có thể tạo một mục lưu trữ dưới khóa mới thay vì cập nhật mục cũ; dữ liệu dưới khóa trước đó có thể vẫn còn tùy cách adapter thực thi.

## 2. Gán ID trước khi lưu

Với ID do ứng dụng quản lý, hãy tạo ID trước khi gọi repository. UUID là lựa chọn phổ biến khi cần tạo định danh ở nhiều instance mà không cần hỏi một bộ đếm tập trung:

```java
import java.util.UUID;

String id = UUID.randomUUID().toString();
Product product = new Product(id, "Keyboard", 890000);
Product saved = productRepository.save(product);
```

Một cách khác là dùng mã nghiệp vụ, ví dụ `ORDER-2026-00042`, nếu hệ thống có quy tắc cấp mã bảo đảm không trùng. Dù dùng UUID hay mã nghiệp vụ, ID nên được tạo một lần và giữ nguyên khi cập nhật entity.

Ví dụ entity có constructor nhận ID:

```java
import org.springframework.data.annotation.Id;

public class Product {

    @Id
    private String id;

    private String name;
    private long price;

    protected Product() {
    }

    public Product(String id, String name, long price) {
        this.id = id;
        this.name = name;
        this.price = price;
    }

    public String getId() {
        return id;
    }

    public String getName() {
        return name;
    }

    public long getPrice() {
        return price;
    }

    public void setPrice(long price) {
        this.price = price;
    }
}
```

Việc truyền ID qua constructor làm rõ rằng entity được tạo để lưu đã có định danh. Có thể đóng gói việc sinh ID trong factory method để các nơi tạo entity không quên bước cấp ID:

```java
import java.util.UUID;

public static Product create(String name, long price) {
    String id = UUID.randomUUID().toString();
    return new Product(id, name, price);
}
```

Không tạo UUID mới mỗi lần cập nhật. Nếu ID thay đổi ở mỗi lần gọi `save`, ứng dụng đang yêu cầu lưu một định danh khác và có thể để lại entity cũ dưới khóa trước đó. Hãy giữ ID được cấp ở lần tạo đầu tiên.

## 3. Spring Data nhận diện entity mới như thế nào?

Khi gọi `CrudRepository.save(entity)`, Spring Data cần biết entity là mới hay đã tồn tại để chọn thao tác lưu phù hợp. Quy tắc phát hiện trạng thái của Spring Data Commons được áp dụng theo thứ tự sau:

1. Nếu entity triển khai `Persistable`, Spring Data dùng kết quả từ `isNew()`.
2. Nếu không triển khai `Persistable` và có property được đánh dấu `@Version`, giá trị version được dùng để xác định trạng thái mới. Với kiểu tham chiếu như `Long`, `null` biểu thị entity mới; với kiểu số nguyên thủy, giá trị `0` được xem là mới.
3. Nếu không có `Persistable` hoặc property version, Spring Data kiểm tra ID. ID `null` biểu thị entity mới; ID khác `null` thường được xem là entity đã tồn tại.

Điều này tạo ra khác biệt quan trọng:

| Tình huống | ID | Trạng thái khi không có `Persistable` hoặc `@Version` |
|---|---|---|
| Entity chưa được gán ID | `null` | Mới |
| Entity đã được lưu và đọc lại | Có giá trị | Đã tồn tại |
| Entity mới do ứng dụng tự gán UUID | Có giá trị | Được xem là đã tồn tại |

Vì vậy, nếu ứng dụng tạo entity mới với ID có sẵn rồi gọi `save`, chiến lược mặc định dựa trên ID có thể phân loại entity đó là cũ. `save` sẽ đi theo nhánh update theo thông tin trạng thái mà repository nhận được. Hành vi cụ thể khi khóa chưa tồn tại phụ thuộc vào adapter; không nên mặc định mọi adapter đều báo lỗi hoặc đều xử lý giống nhau. Điều cần kiểm soát là trạng thái entity phải phản ánh đúng vòng đời mà ứng dụng mong muốn.

## 4. Dùng Persistable khi ID được gán thủ công

Spring Data cung cấp `Persistable<ID>` để entity tự khai báo trạng thái mới thông qua `isNew()`. Cách này hữu ích khi ID được gán trước khi lưu nhưng entity vẫn là đối tượng mới.

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Transient;
import org.springframework.data.domain.Persistable;

public class Product implements Persistable<String> {

    @Id
    private String id;

    private String name;
    private long price;

    @Transient
    private boolean newEntity;

    protected Product() {
        // Entity được ánh xạ từ store là entity đã tồn tại.
        this.newEntity = false;
    }

    private Product(String id, String name, long price) {
        this.id = id;
        this.name = name;
        this.price = price;
        this.newEntity = true;
    }

    public static Product create(String id, String name, long price) {
        return new Product(id, name, price);
    }

    @Override
    public String getId() {
        return id;
    }

    @Override
    public boolean isNew() {
        return newEntity;
    }

    public void markPersisted() {
        this.newEntity = false;
    }

    public void setPrice(long price) {
        this.price = price;
    }
}
```

Trong ví dụ:

- `Persistable<String>` cho Spring Data biết entity tự quản lý trạng thái mới.
- `getId()` trả về giá trị được đánh dấu bằng `@Id`.
- `isNew()` trả về `true` cho đối tượng vừa được tạo qua factory.
- `@Transient` của Spring Data đánh dấu `newEntity` là cờ trạng thái tạm, không phải property nghiệp vụ cần ánh xạ.
- Constructor không tham số khởi tạo cờ thành `false`, phù hợp với entity được đọc từ store.

Sau khi lưu thành công, ứng dụng chuyển cờ sang trạng thái đã tồn tại:

```java
import java.util.UUID;
import org.springframework.stereotype.Service;

@Service
public class ProductService {

    private final ProductRepository repository;

    public ProductService(ProductRepository repository) {
        this.repository = repository;
    }

    public Product create(String name, long price) {
        String id = UUID.randomUUID().toString();
        Product candidate = Product.create(id, name, price);

        Product saved = repository.save(candidate);
        saved.markPersisted();
        return saved;
    }

    public Product updatePrice(String id, long price) {
        Product product = repository.findById(id)
                .orElseThrow(() -> new IllegalArgumentException(
                        "Không tìm thấy sản phẩm: " + id
                ));

        product.setPrice(price);
        return repository.save(product);
    }
}
```

Service chỉ gọi `markPersisted()` sau khi `save` trả về thành công. Nếu thao tác lưu thất bại, entity vẫn giữ trạng thái mới để tầng gọi xử lý lỗi. Khi đọc entity từ một store ánh xạ lại đối tượng, cờ transient không được xem là dữ liệu lưu trữ; constructor hoặc cơ chế khởi tạo entity cần đặt trạng thái mặc định thành đã tồn tại. Với Map adapter lưu object trực tiếp trong bộ nhớ, cờ là trạng thái của object đang nằm trong Map, vì vậy cần chuyển cờ sang `false` sau khi lưu thành công như ví dụ trên.

`Persistable` yêu cầu ứng dụng quản lý đúng vòng đời của cờ `isNew`. Nếu cờ luôn là `true`, repository sẽ tiếp tục xem entity là mới. Hãy giữ việc tạo entity mới qua factory, chỉ đánh dấu đã lưu sau khi thao tác thành công và bảo đảm entity đọc lại bắt đầu ở trạng thái đã tồn tại.

## 5. Dùng @Version khi mô hình có version

Nếu entity đã có thuộc tính version phù hợp với adapter, Spring Data có thể dùng version để nhận diện entity mới. Ví dụ:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;

public class Product {

    @Id
    private String id;

    @Version
    private Long version;

    private String name;
}
```

Với kiểu `Long`, version ban đầu `null` cho biết entity mới theo quy tắc phát hiện trạng thái của Spring Data. Với kiểu số nguyên thủy, giá trị ban đầu `0` được xem là mới. Khi lưu thành công, store hỗ trợ version có thể cập nhật giá trị này. `@Version` cũng thường được dùng cho optimistic locking, nhưng khả năng kiểm soát đồng thời phụ thuộc adapter. Không thêm trường version chỉ để giải quyết ID tự gán nếu adapter đang dùng không hỗ trợ hành vi version như ứng dụng kỳ vọng.

Nếu không cần versioning hoặc adapter không hỗ trợ version, `Persistable` là cách tường minh để entity tự khai báo trạng thái mới. Nếu ID có thể để trống cho đến khi lưu và cơ chế sinh ID của ứng dụng phù hợp, quy tắc mặc định dựa trên ID có thể đủ dùng.

## 6. Gán ID khi dùng KeyValueTemplate

`KeyValueTemplate` cung cấp các thao tác trực tiếp trên entity. Khi dùng template, code có thể thể hiện rõ ý định bằng thao tác insert hoặc update:

```java
import org.springframework.data.keyvalue.core.KeyValueTemplate;

public class ProductWriter {

    private final KeyValueTemplate template;

    public ProductWriter(KeyValueTemplate template) {
        this.template = template;
    }

    public Product insert(Product product) {
        return template.insert(product);
    }

    public Product update(Product product) {
        return template.update(product);
    }
}
```

Entity cần có ID hợp lệ trước khi thao tác để adapter đặt giá trị vào đúng key trong keyspace. Khác với `repository.save`, khi gọi trực tiếp `insert` hoặc `update`, code ứng dụng đã chọn thao tác cần thực hiện. Hành vi khi khóa đã tồn tại hoặc chưa tồn tại phụ thuộc hợp đồng của `KeyValueAdapter` cụ thể; hãy xác minh với adapter đang cấu hình.

Với repository, `save` kết hợp cơ chế phát hiện entity mới với thao tác lưu của adapter. Với template, người viết code chịu trách nhiệm chọn `insert` hay `update` dựa trên trạng thái dữ liệu và yêu cầu nghiệp vụ. Dù dùng API nào, ID vẫn phải ổn định và gắn với đúng entity.

## 7. Quy tắc thiết kế ID

Một ID tốt giúp dữ liệu được truy cập ổn định và giảm nguy cơ ghi đè nhầm:

1. **Duy nhất trong keyspace:** không cấp cùng một ID cho hai entity khác nhau trong cùng keyspace.
2. **Ổn định:** không đổi ID trong các lần cập nhật thông thường.
3. **Có giá trị trước khi lưu:** nếu ứng dụng tự cấp ID, tạo ID trước khi gọi `save` hoặc `insert`.
4. **Không phụ thuộc dữ liệu có thể đổi:** tránh dùng tên hiển thị, trạng thái hoặc thuộc tính thường xuyên chỉnh sửa làm ID.
5. **Có chiến lược khi trùng:** xác định cách xử lý xung đột ID, retry và tính idempotent của yêu cầu tạo mới.
6. **Phù hợp với môi trường nhiều instance:** cách cấp ID cần giảm xác suất trùng khi nhiều tiến trình cùng tạo dữ liệu.

UUID thuận tiện khi cần tạo ID ở nhiều instance. Mã nghiệp vụ có thể dễ đọc hơn nhưng cần cơ chế cấp mã an toàn khi có nhiều yêu cầu đồng thời. ID tuần tự đơn giản nhưng thường đòi hỏi bộ cấp phát tập trung hoặc cơ chế đồng bộ nếu nhiều instance cùng ghi.

Không nên dùng ID ngẫu nhiên mới khi retry một yêu cầu tạo đã thất bại ở phía client nhưng có thể đã được server xử lý thành công. Nếu mỗi lần retry tạo ID mới, cùng một yêu cầu có thể tạo ra nhiều entity. Với nghiệp vụ cần idempotency, hãy giữ một request key ổn định và ánh xạ nó tới cùng kết quả tạo entity.

## 8. Các lỗi thường gặp

**Gán ID rồi cho rằng entity chắc chắn là mới.** Theo cơ chế mặc định dựa trên ID, ID khác `null` thường khiến entity được xem là đã tồn tại. Dùng `Persistable` hoặc chiến lược version phù hợp khi cần biểu đạt trạng thái mới rõ ràng.

**Sinh ID lại khi cập nhật.** ID mới khiến đối tượng được nhận diện bằng khóa khác. Hãy đọc entity theo ID cũ, thay đổi thuộc tính và giữ nguyên ID khi lưu.

**Để cờ `isNew` luôn là `true`.** Entity đọc từ store cũng có thể bị phân loại là mới nếu cờ không được khởi tạo đúng. Dùng `@Transient`, khởi tạo trạng thái đã tồn tại cho entity được ánh xạ và chuyển cờ sau khi lưu thành công.

**Coi cờ trạng thái là dữ liệu nghiệp vụ.** Cờ `isNew` chỉ phục vụ cơ chế nhận diện entity của repository. Với Map adapter lưu trực tiếp object trong bộ nhớ, cờ vẫn thuộc instance đang chạy và cần được chuyển sang `false` sau khi lưu thành công.

**Dùng `@Version` mà không kiểm tra adapter.** Phát hiện trạng thái và optimistic locking có liên quan nhưng không đồng nghĩa mọi adapter đều hỗ trợ cùng hành vi version. Kiểm tra khả năng của adapter trước khi dựa vào version cho tính đúng đắn.

**Cho rằng ID duy nhất toàn hệ thống khi chỉ duy nhất trong một keyspace.** Khi nhiều loại entity có thể dùng chung keyspace hoặc một adapter có cách phân vùng riêng, cần xem lại phạm vi duy nhất theo cấu hình thực tế.

## 9. Quy trình trước khi gọi save

Khi tạo một entity mới, có thể kiểm tra theo trình tự sau:

1. Xác định keyspace mà entity sẽ được lưu.
2. Chọn chiến lược cấp ID: UUID, mã nghiệp vụ hoặc cơ chế ID khác.
3. Gán ID ổn định vào property có `@Id`.
4. Xác định Spring Data sẽ nhận diện trạng thái mới bằng `Persistable.isNew()`, `@Version` hay ID.
5. Nếu ID được gán thủ công và entity vẫn là mới, triển khai trạng thái `Persistable` hoặc chiến lược version được adapter hỗ trợ.
6. Gọi `repository.save()` hoặc thao tác `KeyValueTemplate` phù hợp.
7. Sau khi lưu thành công, cập nhật trạng thái mới/cũ nếu entity tự quản lý `isNew`.
8. Kiểm tra đọc lại bằng đúng ID và xác minh cập nhật không tạo khóa mới ngoài ý muốn.

Gán ID trước khi lưu giúp entity có định danh rõ ràng trong keyspace. Quản lý trạng thái mới/cũ đúng cách giúp repository chọn thao tác lưu phù hợp. Khi thiết kế cả hai phần cùng nhau, ứng dụng có thể dùng ID tự cấp mà vẫn giữ vòng đời entity nhất quán với Spring Data KeyValue.
