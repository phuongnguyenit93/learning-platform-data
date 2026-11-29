# Lưu bằng save và cách SimpleKeyValueRepository chọn insert hoặc update

`KeyValueRepository.save(entity)` là API quen thuộc để lưu một đối tượng miền. Tuy nhiên, `save` không đơn giản có nghĩa là “thử insert, nếu trùng thì update”. Trong implementation repository tiêu chuẩn của Spring Data KeyValue, `SimpleKeyValueRepository` hỏi metadata xem entity có mới hay không thông qua `EntityInformation.isNew(entity)`. Nếu entity mới, repository gọi `KeyValueOperations.insert(entity)`; nếu entity đã tồn tại theo chiến lược nhận diện đó, repository gọi `KeyValueOperations.update(id, entity)`.

Vì vậy, kết quả của `save` phụ thuộc cách Spring Data xác định trạng thái mới của entity. Với ID được gán thủ công, một đối tượng có ID khác `null` thường được xem là đã có định danh và đi theo nhánh update, ngay cả khi ứng dụng chưa từng lưu nó. Hiểu quy tắc này giúp tránh việc dùng `save` như một cơ chế phát hiện ID trùng.

## 1. Vai trò của SimpleKeyValueRepository

Trong ứng dụng dùng Spring Data KeyValue, repository cung cấp API theo kiểu miền và ủy quyền thao tác lưu trữ cho `KeyValueOperations` (thường được cung cấp bởi `KeyValueTemplate`). Luồng lưu cơ bản:

```text
ProductRepository.save(product)
          |
          v
SimpleKeyValueRepository
          |
          v
EntityInformation.isNew(product)
          |
      +---+---+
      |       |
    true    false
      |       |
      v       v
 operations.insert(entity)
              operations.update(id, entity)
```

`SimpleKeyValueRepository` không tự duy trì một danh sách ID đã lưu trong bộ nhớ của repository. Nó dựa trên `EntityInformation`, một abstraction của Spring Data mô tả metadata entity và cách lấy ID, để quyết định nhánh thao tác.

Hai nhánh có ngữ nghĩa khác nhau:

- `insert(entity)` yêu cầu tạo entry mới. Nếu ID đã tồn tại trong keyspace, template có thể ném `DuplicateKeyException`.
- `update(id, entity)` ghi entity tại ID được chỉ định thông qua adapter. Với Map adapter, thao tác ghi dùng ngữ nghĩa `put`, nên có thể tạo entry nếu ID chưa tồn tại.

Điều này có nghĩa `save` không phải một phép upsert có cùng hành vi cho mọi trạng thái entity. Nó chọn một trong hai thao tác dựa trên metadata.

## 2. Khai báo entity và repository

Ví dụ dùng `Product` với ID kiểu `String` và keyspace riêng:

```java
package com.example.keyvalue.product;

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

Repository:

```java
package com.example.keyvalue.product;

import org.springframework.data.keyvalue.repository.KeyValueRepository;

public interface ProductRepository
        extends KeyValueRepository<Product, String> {
}
```

`@Id` đánh dấu thuộc tính được dùng làm định danh; `@KeySpace` xác định phạm vi lưu trữ. Kiểu ID khai báo trong `KeyValueRepository<Product, String>` phải khớp với kiểu của thuộc tính `id`.

## 3. Spring Data xác định entity mới như thế nào?

Với repository dựa trên metadata Spring Data, chiến lược nhận diện entity mới thường xem xét theo thứ tự:

1. Nếu entity triển khai `Persistable`, Spring Data sử dụng `isNew()` do entity cung cấp.
2. Nếu entity không triển khai `Persistable` nhưng có thuộc tính `@Version`, metadata có thể dùng giá trị version để nhận diện trạng thái mới.
3. Nếu không có version property, Spring Data kiểm tra thuộc tính ID.

Quy tắc mặc định dựa trên ID là:

- ID kiểu tham chiếu là `null`: entity được xem là mới.
- ID kiểu nguyên thủy có giá trị mặc định `0`: entity được xem là mới.
- ID tham chiếu khác `null` hoặc ID nguyên thủy khác `0`: entity thường được xem là đã tồn tại.

Đây là cách xác định trạng thái entity từ metadata, không phải một truy vấn kiểm tra xem entry có thực sự tồn tại trong Map hay không. `isNew` trả lời câu hỏi “entity này được đánh dấu là mới theo chiến lược persistence nào?”, không phải “keyspace hiện có entry này chưa?”.

## 4. Trường hợp ID được tạo tự động hoặc chưa được gán

Nếu entity có ID tham chiếu đang là `null`, chiến lược mặc định xem entity là mới. Khi gọi `save`, `SimpleKeyValueRepository` đi theo nhánh insert.

```java
Product draft = new Product(null, "Bàn phím cơ");
Product saved = products.save(draft);
```

Ví dụ này minh họa nhánh mới dựa trên ID null. Để thao tác chạy thành công, ứng dụng phải có cơ chế cấp ID phù hợp nếu adapter/template không chấp nhận ID null. Spring Data KeyValue có thể sử dụng `IdentifierGenerator` được cấu hình cho trường hợp insert cần tạo định danh; nếu ứng dụng tự cấp ID, hãy gán ID trước khi gọi repository.

Không nên suy ra rằng mọi adapter đều tự sinh ID theo cùng một cách. Kiểm tra generator và cấu hình mapping của ứng dụng đang dùng. Nếu ID vẫn null khi insert yêu cầu một khóa cụ thể, thao tác có thể thất bại.

## 5. Trường hợp ID được gán thủ công

Một entity có ID được gán trước thường không được xem là mới theo chiến lược mặc định chỉ dựa trên ID:

```java
Product product = new Product("P-100", "Bàn phím cơ");
products.save(product);
```

Vì `id` khác `null`, `EntityInformation.isNew(product)` thường trả về `false`. `SimpleKeyValueRepository` do đó gọi `update("P-100", product)`.

Với Map adapter, `update` được ánh xạ xuống thao tác ghi theo ID. Nếu `P-100` chưa có, thao tác Map có thể tạo entry tại vị trí đó; nếu đã có, giá trị cũ được thay bằng giá trị mới. Do đó, ví dụ trên không đảm bảo ném `DuplicateKeyException` khi `P-100` đã tồn tại.

Điều này thường phù hợp với luồng “lưu trạng thái mới nhất của đối tượng theo ID”. Nhưng nếu yêu cầu nghiệp vụ là “chỉ tạo mới, ID đã tồn tại phải báo xung đột”, hãy dùng `KeyValueOperations.insert(...)` một cách tường minh hoặc định nghĩa service tạo mới riêng.

## 6. Minh họa hai nhánh của save

Giả sử `Product` không có version property và không triển khai `Persistable`:

| Trạng thái ID khi gọi `save` | `isNew` mặc định | Nhánh repository | Hành vi Map thường gặp |
|---|---:|---|---|
| `null` | `true` | `insert(entity)` | Tạo entry mới nếu có ID hợp lệ hoặc generator phù hợp |
| `P-100` | `false` | `update(P-100, entity)` | Ghi giá trị tại ID; có thể tạo mới hoặc thay thế |
| `0L` với ID kiểu `Long` | `false` | `update(0L, entity)` | Ghi theo khóa `0L` |
| `0` với ID kiểu `long` | `true` | `insert(entity)` | Đi theo nhánh insert theo quy tắc ID nguyên thủy |

Hành vi cuối cùng vẫn phụ thuộc adapter và cấu hình ID generator. Bảng tập trung vào cách Spring Data phân nhánh dựa trên metadata, không phải cam kết về tính nguyên tử hay độ bền của kho dữ liệu.

## 7. Dùng @Version để nhận diện trạng thái mới

Nếu entity có thuộc tính được đánh dấu `@Version`, chiến lược nhận diện có thể ưu tiên version trước ID. Giá trị version chưa được thiết lập thường biểu thị entity mới; với thuộc tính version nguyên thủy, giá trị mặc định `0` cũng có thể được xem là mới.

Ví dụ:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("products")
public class VersionedProduct {

    @Id
    private String id;

    @Version
    private Long version;

    private String name;

    protected VersionedProduct() {
    }

    public VersionedProduct(String id, String name) {
        this.id = id;
        this.name = name;
    }

    public String getId() {
        return id;
    }

    public Long getVersion() {
        return version;
    }

    public String getName() {
        return name;
    }
}
```

Trong ví dụ này, `version` là `Long` và ban đầu `null`, nên metadata có thể nhận diện entity là mới dù `id` đã được gán. Sau khi entity được lưu và version được thiết lập theo cơ chế mapping của hệ thống, những lần lưu tiếp theo có thể đi theo nhánh update.

Với Map adapter, không nên mặc định rằng version sẽ tự tăng hoặc được kiểm tra như một optimistic lock. Nếu adapter không thiết lập version sau insert, thuộc tính `Long version` vẫn có thể là `null`; khi đó chiến lược newness tiếp tục xem entity là mới và lần `save` tiếp theo lại đi theo insert. Hãy kiểm tra hành vi của adapter và bổ sung cơ chế version phù hợp nếu cần.

Phải phân biệt hai vai trò:

- **Newness detection:** version có thể giúp Spring Data quyết định entity mới hay đã tồn tại.
- **Optimistic locking:** kiểm tra version khi cập nhật để ngăn ghi đè thay đổi của luồng khác.

Việc có `@Version` và được dùng để xác định trạng thái mới không tự chứng minh adapter đang dùng hỗ trợ optimistic locking. Hãy kiểm tra khả năng versioning, tăng version và phát hiện xung đột của adapter cụ thể. Không dựa vào `@Version` như một bảo đảm đồng thời nếu chưa xác minh.

## 8. Dùng Persistable khi ID được gán thủ công

Một số mô hình luôn gán ID trước khi lưu, chẳng hạn UUID được tạo trong constructor hoặc mã do hệ thống nguồn cấp. Trong trường hợp đó, ID khác `null` không có nghĩa entity đã được lưu. Có thể triển khai `Persistable<ID>` để tự cung cấp trạng thái mới qua `isNew()`.

Ví dụ rút gọn:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Transient;
import org.springframework.data.domain.Persistable;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("products")
public class AssignedIdProduct implements Persistable<String> {

    @Id
    private String id;

    private String name;

    @Transient
    private boolean newEntity = true;

    protected AssignedIdProduct() {
    }

    public AssignedIdProduct(String id, String name) {
        this.id = id;
        this.name = name;
        this.newEntity = true;
    }

    @Override
    public String getId() {
        return id;
    }

    @Override
    public boolean isNew() {
        return newEntity;
    }

    public String getName() {
        return name;
    }

    public void markPersisted() {
        this.newEntity = false;
    }
}
```

Repository tương ứng phải khai báo đúng kiểu entity và ID:

```java
public interface AssignedIdProductRepository
        extends KeyValueRepository<AssignedIdProduct, String> {
}
```

Khi `isNew()` trả về `true`, `save` chọn insert dù ID đã được gán. Sau khi insert thành công, ứng dụng phải chuyển entity sang trạng thái đã lưu. Field đánh dấu được `@Transient` để không trở thành dữ liệu miền được lưu cùng entity.

Với ví dụ trên, luồng gọi có thể được biểu diễn như sau:

```java
AssignedIdProduct saved = assignedProducts.save(product);
saved.markPersisted();
```

Đoạn này chỉ minh họa cập nhật cờ sau khi insert thành công. Cần đảm bảo instance được đánh dấu là instance mà ứng dụng tiếp tục sử dụng; nếu adapter tạo bản sao hoặc tái tạo entity khi đọc, phải đồng bộ trạng thái `isNew` theo lifecycle tương ứng.

Đây là ví dụ minh họa cơ chế, không phải một lifecycle implementation hoàn chỉnh cho mọi adapter. Với Map adapter giữ cùng object reference, cờ có thể còn trên instance sau khi gọi `markPersisted()`. Với adapter tái tạo object khi đọc, cờ transient có thể trở về giá trị mặc định; ứng dụng cần callback hoặc cơ chế khởi tạo trạng thái đã lưu phù hợp. Nếu trạng thái `isNew()` không chính xác, repository có thể chọn nhầm insert hoặc update.

Không nên triển khai `Persistable` chỉ để ép `save` đi theo nhánh mong muốn mà không xác định cách cờ `isNew` được cập nhật sau insert và sau khi load. Nếu dùng cơ chế này, hãy kiểm thử cả entity mới được tạo trong ứng dụng lẫn entity đọc lại từ adapter.

## 9. Chọn insert/update không đồng nghĩa kiểm tra sự tồn tại

`EntityInformation.isNew(entity)` là quyết định dựa trên metadata hoặc hợp đồng `Persistable`. Nó không phải lời gọi `existsById`.

Điều này tạo ra các trường hợp cần lưu ý:

- Entity có ID gán sẵn nhưng không có version hoặc `Persistable`: thường được xem là đã tồn tại và đi theo update.
- Entity có ID null: thường được xem là mới và đi theo insert.
- Entity triển khai `Persistable` trả về `true`: đi theo insert, dù ID khác null.
- Entity triển khai `Persistable` trả về `false`: đi theo update, kể cả khi ID chưa có entry, tùy adapter có thể tạo entry mới.

Do vậy, không nên dùng `save` như một phép kiểm tra trùng ID tổng quát. Nếu cần quy tắc tạo mới, dùng `insert` để diễn đạt rõ yêu cầu và xử lý `DuplicateKeyException`.

## 10. Cập nhật một entity đã tồn tại

Khi entity được xác định là đã tồn tại, `SimpleKeyValueRepository` gọi `update(id, entity)`. Ví dụ:

```java
Product current = products.findById("P-100").orElseThrow();

Product changed = new Product(
        current.getId(),
        "Bàn phím không dây"
);

Product saved = products.save(changed);
```

ID vẫn là `P-100`, nên entity thường được đánh giá là đã tồn tại theo chiến lược mặc định và đi theo nhánh update. Map adapter ghi giá trị mới tại cùng vị trí. Nếu dùng adapter khác, hãy kiểm tra semantics update và các bảo đảm về transaction, versioning hoặc điều kiện cập nhật.

Ví dụ tạo object mới từ dữ liệu đã đọc chỉ giữ lại hai trường trong lớp minh họa. Trong ứng dụng thực tế, phải giữ nguyên những thuộc tính nghiệp vụ khác khi tạo bản cập nhật, hoặc thay đổi đối tượng qua phương thức miền phù hợp.

## 11. Kiểm thử nhánh insert và update của save

Một bài kiểm thử tích hợp có thể xác nhận hành vi theo chiến lược newness của entity. Ví dụ dưới đây giả định repository được cấu hình với Map adapter và `Product` có ID `String`:

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class ProductRepositorySaveTest {

    @Autowired
    private ProductRepository products;

    @BeforeEach
    void clearStore() {
        products.deleteAll();
    }

    @Test
    void saveWithAssignedIdStoresTheEntity() {
        Product product = new Product("P-100", "Bàn phím");

        products.save(product);

        assertThat(products.findById("P-100"))
                .get()
                .extracting(Product::getName)
                .isEqualTo("Bàn phím");
    }

    @Test
    void saveAgainWithSameIdReplacesTheStoredValue() {
        products.save(new Product("P-100", "Bàn phím"));

        products.save(new Product("P-100", "Bàn phím không dây"));

        assertThat(products.findById("P-100"))
                .get()
                .extracting(Product::getName)
                .isEqualTo("Bàn phím không dây");
    }
}
```

Hai test trên minh họa hành vi của entity có ID được gán thủ công và không có version property hoặc `Persistable`. Chúng không chứng minh rằng `save` từ chối ID trùng; ngược lại, chúng cho thấy nhánh update có thể thay thế giá trị tại cùng ID trong Map adapter.

Nên bổ sung kiểm thử riêng cho:

| Trường hợp | Điều cần xác nhận |
|---|---|
| ID null | `isNew` chọn insert và generator/cấu hình ID hoạt động đúng |
| ID gán sẵn, không version | Entity được đánh giá theo ID và đi theo nhánh tương ứng |
| Version null | Version metadata nhận diện entity mới nếu chiến lược đang dùng hỗ trợ |
| `Persistable.isNew() == true` | Repository chọn insert |
| `Persistable.isNew() == false` | Repository chọn update |
| ID trùng khi đi theo insert | Template phát hiện duplicate theo keyspace nếu adapter hỗ trợ |
| Update ID chưa có | Xác nhận hành vi adapter, đặc biệt Map `put` có thể tạo entry |
| Load entity rồi save lại | Trạng thái newness không bị đặt sai sau mapping |

## 12. Những lỗi thường gặp

### Nghĩ rằng save luôn insert trước

`SimpleKeyValueRepository` kiểm tra `isNew` trước. Entity có ID gán sẵn có thể đi thẳng vào update mà không gọi insert.

### Dùng save để phát hiện ID trùng

Nếu ID đã được gán và entity được xem là đã tồn tại, nhánh update có thể ghi đè giá trị cũ. Dùng `KeyValueOperations.insert` nếu cần semantics tạo mới và từ chối duplicate.

### Cho rằng ID khác null đồng nghĩa dữ liệu chắc chắn đã lưu

ID khác null chỉ là tín hiệu trong chiến lược newness mặc định. Nó không phải bằng chứng rằng keyspace đang chứa entry đó.

### Triển khai Persistable nhưng quên cập nhật isNew

Nếu `isNew()` luôn trả về `true`, mỗi lần save đều thử insert và có thể gặp duplicate. Nếu luôn trả về `false`, entity mới có thể đi theo update và bỏ qua chính sách tạo mới. Phải quản lý trạng thái này qua vòng đời entity.

### Xem @Version là bảo đảm optimistic locking

Version có thể ảnh hưởng tới cách xác định entity mới, nhưng khả năng kiểm tra phiên bản khi ghi phụ thuộc adapter. Xác minh semantics của adapter trước khi dựa vào version để ngăn lost update.

### Bỏ qua khác biệt giữa template và repository

`KeyValueTemplate.insert` và `KeyValueRepository.save` có hợp đồng khác nhau. Khi cần kiểm soát rõ tạo mới hay cập nhật, hãy chọn API có semantics đúng với yêu cầu.

## 13. Checklist trước khi dùng save

- [ ] Entity có thuộc tính `@Id` với kiểu khớp kiểu ID của repository.
- [ ] Keyspace được xác định đúng cho kiểu miền.
- [ ] Đã biết entity được nhận diện mới bằng ID, version hay `Persistable`.
- [ ] Nếu ID được gán thủ công, đã xác định `isNew` trả về gì.
- [ ] Nếu dùng `@Version`, đã xác minh cả newness detection lẫn hỗ trợ version của adapter.
- [ ] Nếu dùng `Persistable`, trạng thái `isNew` được cập nhật sau insert và sau khi load.
- [ ] Đã chọn `insert` nếu nghiệp vụ yêu cầu từ chối ID đã tồn tại.
- [ ] Đã hiểu update của adapter có thể tạo entry nếu ID chưa tồn tại.
- [ ] Có kiểm thử cho các nhánh insert và update trong cấu hình thực tế.

## 14. Bài tập tự kiểm tra

1. `SimpleKeyValueRepository.save` dựa vào thành phần nào để chọn insert hay update?
2. Vì sao entity có ID `P-100` được gán thủ công có thể đi theo nhánh update ngay trong lần lưu đầu tiên?
3. `EntityInformation.isNew` có giống `existsById` không? Giải thích.
4. `@Version` có thể ảnh hưởng tới việc xác định entity mới như thế nào?
5. Khi nào nên triển khai `Persistable`?
6. Vì sao `repository.save` không phải lựa chọn phù hợp nếu yêu cầu là tạo mới và từ chối ID trùng?
7. Vì sao phải kiểm thử entity `Persistable` sau khi đọc lại từ adapter?

**Gợi ý:** Với mỗi ví dụ, hãy ghi giá trị ID, version và kết quả `isNew()` trước khi gọi `save`. Từ đó xác định repository sẽ gọi `insert` hay `update`, rồi xét adapter xử lý thao tác đó ra sao.
