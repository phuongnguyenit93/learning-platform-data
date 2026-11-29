# Phân biệt hành vi insert khi khóa mới và khóa đã tồn tại

Trong Spring Data KeyValue, `KeyValueTemplate.insert(...)` được dùng khi ứng dụng muốn thêm một đối tượng vào keyspace với một ID chưa được sử dụng. Nếu cặp `(keyspace, id)` đã tồn tại, thao tác insert sẽ báo lỗi trùng khóa thay vì âm thầm thay thế dữ liệu hiện có. Khi muốn ghi giá trị mới vào một ID đã biết, hãy dùng `update(...)` hoặc chọn `save(...)` của repository theo đúng ngữ nghĩa nghiệp vụ.

Điểm quan trọng là phải phân biệt ba API thường gặp:

- `KeyValueOperations.insert(...)` / `KeyValueTemplate.insert(...)`: thêm mới và từ chối khóa đã tồn tại.
- `KeyValueOperations.update(...)` / `KeyValueTemplate.update(...)`: ghi giá trị tại ID được chỉ định thông qua adapter.
- `KeyValueRepository.save(...)`: chọn insert hay update dựa trên việc Spring Data đánh giá entity là mới hay đã tồn tại theo metadata của entity.

Các API này có mục đích khác nhau. Nếu dùng nhầm, ứng dụng có thể ghi đè dữ liệu mà lẽ ra phải từ chối hoặc nhận lỗi trùng khóa trong một luồng cập nhật bình thường.

## 1. Khóa được kiểm tra trong phạm vi keyspace

Spring Data KeyValue định vị một đối tượng bằng cặp `(keyspace, id)`. Keyspace xác định nhóm dữ liệu; ID xác định một entry bên trong nhóm đó.

```text
products
├── P-100 -> Product(id=P-100, name="Bàn phím")
└── P-200 -> Product(id=P-200, name="Chuột")

customers
└── P-100 -> Customer(id=P-100, name="An")
```

Trong ví dụ này, ID `P-100` xuất hiện ở cả `products` và `customers`, nhưng không trùng khóa vì hai entry thuộc hai keyspace khác nhau. Kiểm tra trùng khi insert được thực hiện trong keyspace của kiểu miền mà template xác định từ metadata mapping.

Nếu entity `Product` dùng `@KeySpace("products")`, lệnh insert sản phẩm ID `P-100` kiểm tra entry `P-100` trong keyspace `products`. Một `Customer` có cùng ID trong keyspace `customers` không ngăn thao tác đó.

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("products")
public class Product {

    @Id
    private String id;

    private String name;

    protected Product() {
    }

    public Product(String id, String name) {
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

`@Id` cung cấp định danh của đối tượng. `@KeySpace` xác định phạm vi lưu trữ. Nếu không khai báo keyspace tường minh, Spring Data sử dụng cơ chế phân giải keyspace của mapping context; không nên tự giả định tên mặc định khi ứng dụng có cấu hình resolver riêng.

## 2. `insert` với một khóa chưa tồn tại

`KeyValueOperations` cung cấp hai dạng insert:

```java
<T> T insert(T objectToInsert);
<T> T insert(Object id, T objectToInsert);
```

Dạng thứ nhất lấy định danh từ metadata của entity và có thể dùng `IdentifierGenerator` được cấu hình để cấp ID khi cần. Dạng thứ hai nhận ID tường minh; ID truyền vào không được null. Trong cả hai trường hợp, template xác định keyspace từ kiểu đối tượng rồi kiểm tra vị trí tương ứng.

Ví dụ dùng ID do ứng dụng cấp:

```java
import org.springframework.data.keyvalue.core.KeyValueOperations;

public class ProductCatalog {

    private final KeyValueOperations keyValues;

    public ProductCatalog(KeyValueOperations keyValues) {
        this.keyValues = keyValues;
    }

    public Product create(String id, String name) {
        Product product = new Product(id, name);
        return keyValues.insert(id, product);
    }
}
```

Khi keyspace `products` chưa có ID `P-100`, insert ghi đối tượng vào vị trí đó và trả về đối tượng được insert:

```text
Trước:
products = {}

insert("P-100", Product("P-100", "Bàn phím"))

Sau:
products
└── P-100 -> Product(id=P-100, name="Bàn phím")
```

Với overload nhận ID tường minh, nên bảo đảm giá trị ID truyền vào trùng với thuộc tính `@Id` của đối tượng. Nếu hai giá trị khác nhau, địa chỉ mà template sử dụng và định danh mà ứng dụng nhìn thấy trong object sẽ không nhất quán.

## 3. `insert` khi khóa đã tồn tại

Nếu keyspace đã có entry với cùng ID, `KeyValueTemplate.insert(...)` ném `org.springframework.dao.DuplicateKeyException`. Giá trị cũ được giữ nguyên; insert không dùng giá trị mới để ghi đè entry hiện có.

```java
Product first = new Product("P-100", "Bàn phím cơ");
keyValues.insert("P-100", first);

Product second = new Product("P-100", "Bàn phím không dây");
keyValues.insert("P-100", second); // DuplicateKeyException
```

Trạng thái sau hai lời gọi:

```text
products
└── P-100 -> Product(id=P-100, name="Bàn phím cơ")
```

Lời gọi thứ hai không thay tên sản phẩm thành `Bàn phím không dây`. Đây là đặc tính cần thiết khi ID phải duy nhất và thao tác tạo mới cần phát hiện dữ liệu đã tồn tại.

Có thể xử lý ngoại lệ ở tầng service để chuyển lỗi kỹ thuật thành lỗi nghiệp vụ rõ ràng:

```java
import org.springframework.dao.DuplicateKeyException;

public Product create(String id, String name) {
    Product product = new Product(id, name);

    try {
        return keyValues.insert(id, product);
    } catch (DuplicateKeyException ex) {
        throw new ProductAlreadyExistsException(id, ex);
    }
}
```

`ProductAlreadyExistsException` là ngoại lệ nghiệp vụ do ứng dụng định nghĩa. Tùy API, tầng web có thể chuyển nó thành phản hồi HTTP `409 Conflict`, hoặc một giao thức tương đương nếu thao tác được gọi qua giao diện khác.

Không nên bắt `DuplicateKeyException` rồi bỏ qua mà không có quyết định nghiệp vụ. Nếu người gọi yêu cầu tạo mới, việc ID đã tồn tại có thể là xung đột cần được thông báo. Nếu yêu cầu là cập nhật, hãy chuyển sang luồng update một cách tường minh.

## 4. `update` ghi vào khóa đã biết

`KeyValueTemplate.update(...)` dùng ID và keyspace để ghi đối tượng thông qua `KeyValueAdapter`. Với Map adapter, thao tác ghi được thực hiện bằng `put` tại vị trí tương ứng. Nếu entry đã tồn tại, giá trị mới thay thế giá trị cũ.

```java
Product changed = new Product("P-100", "Bàn phím không dây");
keyValues.update("P-100", changed);

Product loaded = keyValues.findById("P-100", Product.class)
        .orElseThrow();
```

Sau thao tác, `loaded.getName()` là `Bàn phím không dây`.

Điểm cần hiểu rõ: `update` của KeyValueTemplate không phải lúc nào cũng là một lệnh “chỉ cập nhật nếu đã tồn tại”. Trong implementation Map-backed, template chuyển thao tác sang `adapter.put`; thao tác này có thể tạo entry nếu ID chưa có. Vì vậy, ở tầng adapter, `update` có thể mang hành vi ghi vào vị trí (upsert) thay vì kiểm tra sự tồn tại trước khi ghi.

Nếu quy tắc nghiệp vụ yêu cầu chỉ cập nhật một bản ghi đang có, ứng dụng cần kiểm tra trạng thái trước khi ghi hoặc dùng một cơ chế điều kiện do adapter cung cấp:

```java
public Product renameExisting(String id, String newName) {
    Product current = keyValues.findById(id, Product.class)
            .orElseThrow(() -> new ProductNotFoundException(id));

    Product changed = new Product(current.getId(), newName);
    return keyValues.update(id, changed);
}
```

Đoạn mã trên thể hiện quy tắc nghiệp vụ, nhưng chuỗi `findById` rồi `update` không nguyên tử. Nếu nhiều luồng cùng thao tác một ID, một luồng khác có thể xóa hoặc thay đổi dữ liệu sau bước đọc. Với yêu cầu đồng thời nghiêm ngặt, cần cơ chế đồng bộ, optimistic locking hoặc tính năng có điều kiện mà adapter thực tế hỗ trợ.

## 5. So sánh `insert`, `update` và `save`

| API | Khi khóa chưa có | Khi khóa đã có | Mục đích chính |
|---|---|---|---|
| `KeyValueTemplate.insert` | Ghi entry mới | Ném `DuplicateKeyException` | Tạo mới, từ chối ID trùng |
| `KeyValueTemplate.update` | Có thể ghi tạo entry qua `put` của adapter | Ghi giá trị mới vào entry | Ghi dữ liệu tại ID xác định |
| `KeyValueRepository.save` | Chọn insert hoặc update theo trạng thái mới của entity | Thường đi theo nhánh update nếu entity được đánh giá là đã tồn tại | Lưu entity theo chiến lược repository |

`save` không đơn giản là bí danh của `insert`. Implementation repository tiêu chuẩn kiểm tra `EntityInformation.isNew(entity)`. Nếu entity được xem là mới, repository gọi `KeyValueOperations.insert(entity)`. Nếu không, repository gọi `KeyValueOperations.update(id, entity)`.

Với entity chỉ có ID được gán thủ công và không có version property, một ID khác null thường khiến entity được xem là đã có định danh và đi theo nhánh update. Do đó, gọi `repository.save(new Product("P-100", ...))` không nên được xem là cách bảo đảm phát hiện ID trùng. Chi tiết xác định “mới” còn phụ thuộc metadata version hoặc chiến lược `Persistable` mà entity sử dụng.

Ví dụ repository:

```java
import org.springframework.data.keyvalue.repository.KeyValueRepository;

public interface ProductRepository
        extends KeyValueRepository<Product, String> {
}
```

Nếu nghiệp vụ cần từ chối ID đã tồn tại, gọi `KeyValueOperations.insert(...)` tường minh hoặc xây dựng phương thức tạo mới có quy tắc rõ ràng. Đừng dựa vào `save` để thay thế chính sách duy nhất.

## 6. Kịch bản thao tác đầy đủ

Một service có thể phân chia rõ thao tác tạo và cập nhật:

```java
import java.util.Optional;

import org.springframework.dao.DuplicateKeyException;
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.stereotype.Service;

@Service
public class ProductService {

    private final KeyValueOperations keyValues;

    public ProductService(KeyValueOperations keyValues) {
        this.keyValues = keyValues;
    }

    public Product create(String id, String name) {
        Product product = new Product(id, name);
        try {
            return keyValues.insert(id, product);
        } catch (DuplicateKeyException ex) {
            throw new ProductAlreadyExistsException(id, ex);
        }
    }

    public Product updateName(String id, String newName) {
        Product current = keyValues.findById(id, Product.class)
                .orElseThrow(() -> new ProductNotFoundException(id));

        Product changed = new Product(current.getId(), newName);
        return keyValues.update(id, changed);
    }

    public Optional<Product> find(String id) {
        return keyValues.findById(id, Product.class);
    }
}
```

Trong service này, `create` diễn đạt yêu cầu tạo mới: ID đã tồn tại là xung đột. `updateName` diễn đạt yêu cầu cập nhật: ID phải được tìm thấy trước khi thay đổi tên. Hai thao tác có quy tắc nghiệp vụ riêng, dễ kiểm thử và dễ chuyển thành phản hồi API phù hợp.

Ví dụ lược bỏ constructor, package và định nghĩa các ngoại lệ nghiệp vụ để tập trung vào phần template. Trong dự án thật, hãy dùng entity đầy đủ và giữ nguyên các thuộc tính không liên quan khi tạo đối tượng cập nhật.

## 7. Không dùng kiểm tra tồn tại trước insert để thay thế xử lý xung đột

Một cách viết dễ gặp là:

```java
if (keyValues.findById(id, Product.class).isEmpty()) {
    keyValues.insert(id, product);
}
```

Đoạn mã này có thể giúp đưa ra thông báo sớm trong luồng đơn giản, nhưng không loại bỏ được race condition:

```text
Request A: đọc P-100 -> chưa tồn tại
Request B: đọc P-100 -> chưa tồn tại
Request A: insert P-100 -> thành công
Request B: insert P-100 -> xung đột
```

Vì vậy, kết quả của thao tác insert vẫn phải được xử lý. Kiểm tra trước chỉ là một lần đọc bổ sung; nó không giữ chỗ cho ID.

Trong implementation template, việc kiểm tra `adapter.contains(id, keyspace)` rồi gọi `adapter.put(...)` là hai thao tác. Dù Map mặc định có thể dùng `ConcurrentHashMap`, tính an toàn luồng của từng thao tác Map không tự làm cho chuỗi kiểm tra và ghi trở thành một thao tác nguyên tử. Khi nhiều request cùng tạo một ID, cần xác minh khả năng ghi có điều kiện của adapter, đồng bộ hóa phù hợp hoặc dùng kho có ràng buộc duy nhất nguyên tử.

Đặc tính này đặc biệt quan trọng khi chuyển từ Map adapter sang adapter khác. Một hệ thống lưu trữ có thể cung cấp lệnh insert-if-absent hoặc unique constraint, trong khi adapter khác có thể thực hiện theo quy trình riêng. Hãy kiểm tra bảo đảm của adapter trước khi dựa vào nó cho tính duy nhất trong môi trường nhiều luồng hoặc nhiều instance.

## 8. Hành vi theo keyspace

Kiểm tra duplicate không áp dụng toàn cục cho mọi loại entity. Nó áp dụng trong keyspace mà template phân giải từ kiểu miền.

Ví dụ:

```java
keyValues.insert("42", new Product("42", "Bàn phím"));
keyValues.insert("42", new Customer("42", "An"));
```

Hai thao tác có thể cùng thành công nếu `Product` và `Customer` thuộc hai keyspace khác nhau. Nếu cả hai lớp được cấu hình cùng keyspace, ID `42` sẽ trùng cùng một vị trí và thao tác insert thứ hai bị từ chối.

Khi dùng chung keyspace cho nhiều kiểu miền, hãy thiết kế ID không va chạm và cân nhắc cách template lọc kiểu khi đọc. Nếu hai tập dữ liệu độc lập, keyspace riêng thường làm phạm vi định danh dễ hiểu hơn.

## 9. Kiểm thử hành vi insert và update

Kiểm thử nên xác nhận cả kết quả ghi và giá trị còn lại sau khi có xung đột. Ví dụ với Map-backed `KeyValueOperations` đã được inject:

```java
import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.dao.DuplicateKeyException;
import org.springframework.data.keyvalue.core.KeyValueOperations;

@SpringBootTest
class ProductInsertTest {

    @Autowired
    private KeyValueOperations keyValues;

    @BeforeEach
    void clearProducts() {
        keyValues.delete(Product.class);
    }

    @Test
    void insertRejectsAnExistingIdAndKeepsOriginalValue() {
        keyValues.insert("P-100", new Product("P-100", "Bàn phím cơ"));

        assertThatThrownBy(() -> keyValues.insert(
                "P-100",
                new Product("P-100", "Bàn phím không dây")
        )).isInstanceOf(DuplicateKeyException.class);

        Product stored = keyValues.findById("P-100", Product.class).orElseThrow();
        assertThat(stored.getName()).isEqualTo("Bàn phím cơ");
    }

    @Test
    void updateReplacesValueAtTheSameId() {
        keyValues.insert("P-100", new Product("P-100", "Bàn phím cơ"));

        keyValues.update("P-100", new Product("P-100", "Bàn phím không dây"));

        Product stored = keyValues.findById("P-100", Product.class).orElseThrow();
        assertThat(stored.getName()).isEqualTo("Bàn phím không dây");
    }
}
```

Đây là ví dụ kiểm thử tích hợp. `Product` cần có keyspace, ID và constructor/getter tương ứng; test context cần cấu hình Map repository hoặc `KeyValueTemplate`. `delete(Product.class)` xóa dữ liệu thuộc keyspace được mapping cho kiểu `Product`, do đó dùng nó để cô lập trạng thái trước test. Nếu nhiều kiểu miền cố ý dùng chung keyspace, cần cân nhắc tác động của thao tác dọn dữ liệu và thiết kế fixture phù hợp.

Ngoài hai trường hợp chính, nên kiểm thử:

| Trường hợp | Kết quả mong đợi |
|---|---|
| Insert với ID chưa tồn tại | Entry được tạo |
| Insert lặp lại cùng keyspace và ID | `DuplicateKeyException`, giá trị cũ còn nguyên |
| Insert cùng ID ở keyspace khác | Có thể tạo entry độc lập |
| Update entry đang tồn tại | Giá trị tại ID được thay bằng object mới |
| Update ID chưa tồn tại | Xác nhận hành vi adapter; Map-backed implementation có thể tạo entry qua `put` |
| Insert với ID null ở overload nhận ID | Bị từ chối vì ID bắt buộc |
| Hai request insert đồng thời | Xác nhận tính duy nhất và cơ chế xử lý xung đột thực tế |
| Repository `save` với ID gán sẵn | Xác nhận nhánh insert/update theo `EntityInformation.isNew` |

## 10. Các lỗi thường gặp

### Dùng `insert` cho thao tác cập nhật

Khi ID đã tồn tại, insert báo trùng khóa. Nếu mục tiêu là thay đổi giá trị hiện tại, hãy dùng update hoặc repository save với chiến lược newness phù hợp.

### Dùng `update` với kỳ vọng nó luôn từ chối ID chưa tồn tại

Với Map adapter, update ghi bằng `put`; entry chưa có có thể được tạo mới. Nếu nghiệp vụ yêu cầu update-only, hãy kiểm tra sự tồn tại và xử lý concurrency bằng cơ chế phù hợp.

### Nghĩ `repository.save` luôn phát hiện ID trùng

`save` chọn insert hoặc update theo `EntityInformation.isNew`. Entity có ID gán sẵn thường được xem là đã có định danh và đi theo nhánh update nếu không có chiến lược version/newness khác. Muốn kiểm tra trùng theo ngữ nghĩa insert, dùng template operation tường minh.

### Chỉ gọi `exists` trước khi insert

Một request khác có thể ghi cùng ID sau lần kiểm tra. Luôn xử lý kết quả của insert và không coi lần đọc trước đó là bảo đảm duy nhất.

### Bắt mọi ngoại lệ rồi chuyển thành lỗi trùng khóa

Chỉ chuyển `DuplicateKeyException` thành lỗi nghiệp vụ “đã tồn tại”. Các lỗi khác như ID null, lỗi mapping hoặc lỗi adapter cần được xử lý riêng; không nên che giấu chúng bằng thông báo trùng ID.

### Bỏ qua keyspace khi phân tích trùng khóa

ID chỉ trùng trong phạm vi keyspace. Khi điều tra, hãy ghi lại cả keyspace và ID thay vì chỉ ghi ID trong log.

## 11. Checklist chọn thao tác

- [ ] Yêu cầu là tạo mới hay cập nhật một bản ghi hiện có?
- [ ] Keyspace được xác định đúng từ metadata của entity?
- [ ] ID truyền vào có khớp với thuộc tính `@Id` của object?
- [ ] Nếu dùng `insert`, ứng dụng đã xử lý `DuplicateKeyException`?
- [ ] Nếu dùng `update`, ứng dụng có cần xác nhận bản ghi đã tồn tại trước khi ghi?
- [ ] Nếu dùng `repository.save`, đã hiểu chiến lược `EntityInformation.isNew` của entity?
- [ ] Có kiểm thử cho ID trùng, ID khác keyspace và ID chưa tồn tại?
- [ ] Có xem xét race condition khi nhiều request tạo cùng ID?
- [ ] Adapter thực tế có bảo đảm nguyên tử hoặc ràng buộc duy nhất như nghiệp vụ cần không?

## 12. Bài tập tự kiểm tra

1. Khi `KeyValueTemplate.insert(id, object)` gặp ID đã tồn tại trong cùng keyspace, dữ liệu cũ có bị ghi đè không? Ngoại lệ nào được ném?
2. Vì sao hai entity khác keyspace có thể cùng dùng ID `42`?
3. `update` khác `insert` như thế nào khi thao tác trên Map adapter?
4. Vì sao không thể mặc định `repository.save` luôn ném lỗi khi entity có ID trùng?
5. Vì sao `findById` rồi `insert` vẫn có race condition?
6. Một Map dùng `ConcurrentHashMap` có đủ để bảo đảm chuỗi `contains` rồi `put` nguyên tử không?
7. Nếu nghiệp vụ chỉ cho phép cập nhật bản ghi đã tồn tại, cần bổ sung kiểm tra hoặc cơ chế nào?

**Gợi ý:** Với mỗi lời gọi, hãy xác định keyspace, ID, trạng thái entry trước thao tác và API đang dùng. Sau đó dự đoán kết quả trả về, ngoại lệ có thể xảy ra và giá trị còn lại trong store.
