# Xử lý chèn trùng khóa và cập nhật đối tượng không tồn tại

Spring Data KeyValue phân biệt thao tác **chèn mới** với **cập nhật**. Khi chèn một entity vào địa chỉ `(keyspace, id)` đã tồn tại, `KeyValueTemplate` phát sinh `DuplicateKeyException`. Với `MapKeyValueAdapter`, thao tác cập nhật dùng `Map.put`; nếu key chưa có, Map sẽ tạo entry mới. Vì vậy, gọi `update` không tự động có nghĩa là “chỉ sửa bản ghi đã tồn tại”.

Ứng dụng cần xác định rõ hợp đồng nghiệp vụ: tạo mới phải từ chối ID trùng; cập nhật nghiêm ngặt phải trả lỗi khi không tìm thấy entity; còn thao tác upsert cho phép tạo mới khi key chưa tồn tại. Việc chọn đúng API và xử lý kết quả giúp tránh ghi đè dữ liệu ngoài ý muốn.

## Mục tiêu

Sau bài học, bạn có thể:

- Xác định thế nào là trùng khóa trong một keyspace.
- Giải thích khi nào `KeyValueTemplate.insert` phát sinh `DuplicateKeyException`.
- Bắt và chuyển lỗi trùng khóa thành lỗi nghiệp vụ phù hợp.
- Phân biệt update-only với upsert.
- Giải thích vì sao `update` trên Map adapter có thể tạo entry mới.
- Kiểm tra entity tồn tại trước khi cập nhật nếu nghiệp vụ yêu cầu update-only.
- Nhận biết giới hạn race condition của quy trình kiểm tra rồi cập nhật.
- Hiểu cách `CrudRepository.save` lựa chọn insert hoặc update.

## 1. Địa chỉ khóa và điều kiện trùng

Spring Data KeyValue lưu entity theo cặp **keyspace và ID**:

\[
\text{Địa chỉ} = (\text{keyspace}, \text{id})
\]

Ví dụ:

| Keyspace | ID | Ý nghĩa |
|---|---|---|
| `products` | `P-100` | Sản phẩm P-100 |
| `products` | `P-101` | Sản phẩm P-101 |
| `customers` | `P-100` | Khách hàng có ID cùng chuỗi P-100 |

Một khóa bị trùng khi cùng keyspace đã có cùng ID. Cùng chuỗi ID ở hai keyspace khác nhau không phải cùng một địa chỉ.

Ví dụ entity:

~~~java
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

    public void setName(String name) {
        this.name = name;
    }
}
~~~

Với `@KeySpace("products")` và `@Id = "P-100"`, địa chỉ logic của entity là `(products, P-100)`.

## 2. Chèn mới và DuplicateKeyException

`KeyValueOperations.insert` có hai overload phổ biến:

~~~java
// Dùng ID trên entity; nếu cần, template có thể sinh ID.
Product inserted = operations.insert(product);

// Truyền ID tường minh: tham số ID đứng trước entity.
Product insertedWithKey = operations.insert("P-100", product);
~~~

Overload một tham số cần entity có thuộc tính định danh được mapping nhận diện. Nếu ID chưa có, `KeyValueTemplate` có thể dùng `IdentifierGenerator` để tạo và gán giá trị. Overload hai tham số dùng ID được truyền làm key; hãy bảo đảm giá trị này khớp với `@Id` trên entity để dữ liệu không mang hai định danh khác nhau.

Đối số ID của `insert(id, entity)` chỉ định key cho thao tác lưu. Đừng mặc định template sẽ gán ngược ID đó vào thuộc tính `@Id` của object. Nếu hai giá trị lệch nhau, lần đọc theo key có thể trả về object mang một ID khác; các thao tác tiếp theo lấy ID từ entity có thể nhắm tới địa chỉ khác.

Khi chèn bằng một ID đã tồn tại trong cùng keyspace, `KeyValueTemplate` kiểm tra adapter và phát sinh:

```java
org.springframework.dao.DuplicateKeyException
```

Ví dụ:

~~~java
Product first = new Product("P-100", "Bàn phím");
operations.insert(first);

// Cùng keyspace products và cùng ID P-100.
Product duplicate = new Product("P-100", "Bàn phím khác");
operations.insert(duplicate); // DuplicateKeyException
~~~

Lần chèn thứ hai phải bị từ chối để không ghi đè entity trước đó. `DuplicateKeyException` thuộc Spring DAO exception hierarchy và là một dạng `DataIntegrityViolationException`.

### Bắt lỗi trùng khóa

Service có thể chuyển ngoại lệ tầng lưu trữ thành ngoại lệ nghiệp vụ:

~~~java
import org.springframework.dao.DuplicateKeyException;
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.stereotype.Service;

@Service
public class ProductService {

    private final KeyValueOperations operations;

    public ProductService(KeyValueOperations operations) {
        this.operations = operations;
    }

    public Product create(Product product) {
        try {
            return operations.insert(product);
        } catch (DuplicateKeyException ex) {
            throw new ProductAlreadyExistsException(
                product.getId(),
                ex
            );
        }
    }
}
~~~

Ngoại lệ nghiệp vụ:

~~~java
public class ProductAlreadyExistsException extends RuntimeException {

    public ProductAlreadyExistsException(String id, Throwable cause) {
        super("Sản phẩm đã tồn tại với ID: " + id, cause);
    }
}
~~~

Ở tầng HTTP, lỗi trùng thường được ánh xạ thành **409 Conflict** vì yêu cầu tạo mới xung đột với tài nguyên đã có. Không nên trả stack trace hoặc thông tin nội bộ adapter cho client.

### Không chỉ dựa vào existsById trước khi insert

Có thể kiểm tra trước để đưa ra thông báo thân thiện:

~~~java
if (repository.existsById(id)) {
    throw new ProductAlreadyExistsException(id, null);
}

repository.save(product);
~~~

Nhưng kiểm tra trước rồi ghi là hai thao tác riêng. Một request khác có thể chèn cùng ID sau bước kiểm tra nhưng trước bước ghi. Vì vậy, kiểm tra trước không thay thế xử lý `DuplicateKeyException` tại thao tác insert.

Nếu cần bảo đảm duy nhất dưới tải đồng thời, adapter hoặc kho lưu trữ phải cung cấp thao tác ghi có điều kiện nguyên tử như insert-if-absent/put-if-absent hoặc ràng buộc duy nhất tương ứng. Không nên giả định chuỗi `contains` rồi `put` tự động là nguyên tử.

## 3. Hành vi update khi key chưa tồn tại

Hợp đồng `KeyValueOperations.update` nhận entity cần cập nhật:

~~~java
operations.update(product);
~~~

Hoặc nhận ID tường minh trước entity:

~~~java
operations.update("P-100", product);
~~~

Với overload không truyền ID, template lấy ID từ metadata của entity. Với overload có ID, ID truyền vào là key dùng cho thao tác lưu. Hai giá trị nên khớp nếu entity có thuộc tính `@Id`.

Điểm quan trọng là `KeyValueTemplate.update` ủy quyền thao tác ghi cho `KeyValueAdapter.put`. Trong `MapKeyValueAdapter`, thao tác này tương ứng với `Map.put`:

- Nếu key đã có, value cũ được thay bằng value mới.
- Nếu key chưa có, một entry mới được tạo.

Do đó, với Map adapter, update trên key chưa tồn tại có hành vi **upsert-like**. Nó không mặc định phát sinh `EmptyResultDataAccessException` hoặc `ProductNotFoundException`.

Ví dụ:

~~~java
Product missing = new Product("P-404", "Sản phẩm mới");

operations.update("P-404", missing);

Product loaded = operations.findById("P-404", Product.class)
    .orElseThrow();

System.out.println(loaded.getName()); // Sản phẩm mới
~~~

Dù tên phương thức là `update`, Map adapter đã tạo entry `P-404` khi key chưa tồn tại. Hành vi này có thể khác ở adapter khác; hãy kiểm tra semantics của implementation đang dùng.

## 4. Phân biệt update-only và upsert

Hai yêu cầu nghiệp vụ cần được định nghĩa riêng:

| Hành vi | Key đã tồn tại | Key chưa tồn tại |
|---|---|---|
| Insert | Từ chối, thường là DuplicateKeyException | Tạo mới |
| Update-only | Thay đổi entity | Trả lỗi không tìm thấy |
| Upsert | Thay đổi entity | Tạo mới |

Nếu nghiệp vụ cho phép upsert, có thể dùng `update` với adapter hỗ trợ semantics đó. Nếu nghiệp vụ yêu cầu update-only, service phải xác minh entity tồn tại trước khi ghi và phát sinh lỗi nghiệp vụ khi không tìm thấy.

### Cập nhật nghiêm ngặt khi entity phải tồn tại

Ví dụ service tải entity trước, sau đó mới thay đổi và ghi:

~~~java
public Product renameExisting(String id, String newName) {
    Product current = operations.findById(id, Product.class)
        .orElseThrow(() -> new ProductNotFoundException(id));

    // Tạo object mới để không sửa trực tiếp value đang được Map giữ tham chiếu.
    Product updated = new Product(current.getId(), newName);

    return operations.update(id, updated);
}
~~~

Ngoại lệ không tìm thấy:

~~~java
public class ProductNotFoundException extends RuntimeException {

    public ProductNotFoundException(String id) {
        super("Không tìm thấy sản phẩm với ID: " + id);
    }
}
~~~

Với luồng này:

1. `findById` tìm trong keyspace products theo ID.
2. Nếu không có entity, service dừng và ném `ProductNotFoundException`.
3. Nếu có, service thay đổi thuộc tính được phép.
4. Service gọi update để ghi entity.

Với Map adapter, `findById` có thể trả về chính object đang được Map giữ. Nếu sửa trực tiếp object mutable đó, trạng thái trong Map có thể đổi ngay trước lời gọi update. Ví dụ tạo object mới như trên giúp ranh giới ghi rõ ràng hơn; với entity có thuộc tính mutable lồng nhau, cần defensive copy phù hợp.

Ở tầng HTTP, `ProductNotFoundException` thường được ánh xạ thành **404 Not Found**.

### Đừng dùng update như một phép kiểm tra tồn tại

Giá trị trả về từ `update` không phải một hợp đồng thống nhất để kết luận key cũ có tồn tại hay không. Adapter có thể trả value trước đó, hoặc không có value cũ nếu key chưa tồn tại. Hãy dùng `findById` hoặc `existsById` cho ý định kiểm tra tồn tại; đừng suy ra kết quả chỉ từ giá trị trả về của update.

## 5. Lưu ý khi dùng CrudRepository.save

Repository `save(entity)` không đơn giản gọi insert trong mọi trường hợp. Implementation `SimpleKeyValueRepository` dùng `EntityInformation.isNew(entity)` để chọn thao tác:

- Nếu entity được xem là mới, repository gọi `KeyValueOperations.insert(entity)`.
- Nếu entity được xem là đã có, repository gọi `KeyValueOperations.update(id, entity)`.

Vì vậy, `isNew` là quyết định dựa trên metadata và chiến lược nhận diện entity mới; nó không đồng nghĩa với một truy vấn kiểm tra chắc chắn rằng key đang tồn tại trong kho.

Với Map adapter, entity có ID nhưng key chưa có vẫn có thể đi vào nhánh update và được tạo mới bởi `Map.put`. Nếu cần update-only, đừng dùng riêng `save` như một bảo đảm rằng entity đã tồn tại. Hãy xác minh tồn tại trong service và áp dụng cơ chế đồng bộ phù hợp với yêu cầu đồng thời.

## 6. Xử lý ngoại lệ ở ranh giới ứng dụng

Service nên chuyển lỗi lưu trữ thành lỗi có ý nghĩa với nghiệp vụ:

~~~java
try {
    return operations.insert(product);
} catch (DuplicateKeyException ex) {
    throw new ProductAlreadyExistsException(product.getId(), ex);
}
~~~

Ở tầng web, có thể dùng `@RestControllerAdvice` để ánh xạ ngoại lệ:

~~~java
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
public class ProductExceptionHandler {

    @ExceptionHandler(ProductAlreadyExistsException.class)
    public ResponseEntity<String> handleDuplicate(
            ProductAlreadyExistsException ex) {
        return ResponseEntity.status(HttpStatus.CONFLICT)
            .body(ex.getMessage());
    }

    @ExceptionHandler(ProductNotFoundException.class)
    public ResponseEntity<String> handleNotFound(
            ProductNotFoundException ex) {
        return ResponseEntity.status(HttpStatus.NOT_FOUND)
            .body(ex.getMessage());
    }
}
~~~

Không nên bắt mọi `RuntimeException` rồi trả về 409 hoặc 404. Chỉ chuyển đổi các ngoại lệ mà service hiểu rõ; các lỗi hệ thống khác cần đi qua cơ chế xử lý lỗi chung và được ghi log phù hợp.

### DuplicateKeyException và DataIntegrityViolationException

`DuplicateKeyException` là lớp con của `DataIntegrityViolationException`. Nếu adapter tùy biến hoặc translator trả về ngoại lệ tổng quát hơn, ứng dụng có thể cần xử lý `DataIntegrityViolationException` tại ranh giới lưu trữ. Tuy nhiên, không nên coi mọi lỗi toàn vẹn dữ liệu là lỗi trùng ID: chúng có thể biểu thị các vi phạm khác.

Trong KeyValue mặc định, trường hợp trùng key khi gọi insert được biểu diễn bằng DuplicateKeyException. Một thuộc tính như `name` trùng không tự tạo ra lỗi này nếu adapter không triển khai ràng buộc duy nhất riêng cho thuộc tính đó.

## 7. Race condition khi kiểm tra rồi cập nhật

Luồng update-only ở trên thực hiện hai thao tác:

~~~text
findById(id)
update(id, entity)
~~~

Giữa hai thao tác có thể xảy ra thay đổi:

1. Request A tìm thấy entity.
2. Request B xóa entity.
3. Request A gọi update.
4. Với Map adapter, update có thể tạo lại entry vừa bị xóa.

Đây là race condition kiểu check-then-act. `ConcurrentHashMap` bảo vệ từng thao tác Map theo hợp đồng của nó, nhưng không tự biến cặp `get` rồi `put` thành một thao tác nguyên tử.

Nếu yêu cầu update-only phải đúng dưới truy cập đồng thời, cần một cơ chế có điều kiện nguyên tử ở adapter/kho dữ liệu, transaction hoặc khóa phù hợp. Khóa trong một service instance chỉ bảo vệ các luồng cùng chia sẻ khóa đó; nó không tự đồng bộ nhiều tiến trình hay nhiều instance ứng dụng.

Với Map adapter dùng cho thực hành, có thể mô phỏng kiểm tra tồn tại trong một service đơn giản. Với hệ thống nhiều instance hoặc yêu cầu nhất quán cao, hãy dùng adapter có hỗ trợ conditional update/transaction phù hợp và kiểm tra hợp đồng cụ thể.

## 8. Kiểm thử các trường hợp quan trọng

Có thể dùng JUnit để xác minh các trường hợp cơ bản trên cùng một KeyValueOperations đã cấu hình với MapKeyValueAdapter:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;
import org.springframework.dao.DuplicateKeyException;

class ProductStorageTests {

    @Test
    void insertDuplicateIdThrowsDuplicateKeyException() {
        Product first = new Product("P-100", "Bàn phím");
        Product duplicate = new Product("P-100", "Bàn phím khác");

        operations.insert(first);

        assertThrows(
            DuplicateKeyException.class,
            () -> operations.insert(duplicate)
        );
    }

    @Test
    void updateMissingIdCreatesEntryWithMapAdapter() {
        Product product = new Product("P-404", "Sản phẩm mới");

        operations.update("P-404", product);

        Product stored = operations.findById("P-404", Product.class)
            .orElseThrow();

        assertEquals("Sản phẩm mới", stored.getName());
    }
}
~~~

Trong test thực tế, inject `KeyValueOperations` từ test application context hoặc tạo một KeyValueTemplate dùng MapKeyValueAdapter riêng cho mỗi test. Cần dọn dữ liệu giữa các test để kết quả không phụ thuộc thứ tự chạy.

Với service update-only, thêm kiểm thử:

- ID chưa tồn tại phải ném `ProductNotFoundException`.
- ID tồn tại phải cập nhật đúng entity.
- Update không được âm thầm tạo entity mới trong luồng nghiệp vụ update-only.
- Hai request cùng tạo một ID phải có một kết quả xung đột được xử lý đúng theo khả năng nguyên tử của adapter.

## 9. Checklist lựa chọn thao tác

| Câu hỏi nghiệp vụ | Cách xử lý |
|---|---|
| Tôi đang tạo entity mới và phải từ chối ID đã dùng? | Dùng `insert`, bắt `DuplicateKeyException`. |
| Tôi muốn tạo ID nếu entity chưa có ID? | Dùng `insert(entity)` với mapping có thuộc tính ID và identifier generator phù hợp. |
| Tôi muốn ghi đè hoặc tạo mới nếu key vắng mặt? | Dùng upsert/update theo semantics adapter đã xác nhận. |
| Tôi chỉ cho phép sửa entity đang tồn tại? | Tìm entity trước, ném lỗi not-found nếu thiếu, sau đó cập nhật. |
| Nhiều request có thể cập nhật/xóa cùng lúc? | Dùng conditional update, transaction hoặc cơ chế đồng bộ nguyên tử mà store hỗ trợ. |
| Tôi dùng repository `save`? | Hiểu cách `isNew` chọn insert/update; không coi đó là kiểm tra tồn tại. |

## 10. Tự kiểm tra

1. Khi nào hai entity được xem là trùng khóa trong Spring Data KeyValue?
2. `DuplicateKeyException` phát sinh trong trường hợp nào khi gọi insert?
3. Với `MapKeyValueAdapter`, vì sao update một ID chưa tồn tại có thể tạo entry mới?
4. Khác biệt giữa update-only và upsert là gì?
5. Vì sao `repository.save(entity)` không bảo đảm entity đã tồn tại trước khi cập nhật?
6. Vì sao kiểm tra `findById` rồi gọi update vẫn có thể gặp race condition?
7. Lỗi trùng ID nên được ánh xạ thành HTTP status nào trong API tạo mới?
8. Nếu adapter tùy biến không ném DuplicateKeyException mà ném DataIntegrityViolationException, ứng dụng nên xử lý ở đâu?

**Gợi ý trả lời:** trùng khi cùng keyspace và cùng ID; insert kiểm tra key đã có và báo DuplicateKeyException; Map.put tạo entry nếu key chưa có; update-only từ chối bản ghi thiếu còn upsert tạo mới; save dựa vào isNew chứ không truy vấn kho để kiểm tra; entity có thể bị xóa giữa bước đọc và ghi; lỗi xung đột thường là 409; xử lý translator/ngoại lệ tại ranh giới persistence hoặc service.

## Tài liệu tham khảo

- [KeyValueTemplate API](https://docs.spring.io/spring-data/keyvalue/docs/current/api/org/springframework/data/keyvalue/core/KeyValueTemplate.html)
- [KeyValueOperations API](https://docs.spring.io/spring-data/keyvalue/docs/current/api/org/springframework/data/keyvalue/core/KeyValueOperations.html)
- [MapKeyValueAdapter API](https://docs.spring.io/spring-data/keyvalue/docs/current/api/org/springframework/data/map/MapKeyValueAdapter.html)
- [SimpleKeyValueRepository source](https://github.com/spring-projects/spring-data-keyvalue/blob/main/src/main/java/org/springframework/data/keyvalue/repository/support/SimpleKeyValueRepository.java)
- [DuplicateKeyException API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/dao/DuplicateKeyException.html)

## Kết luận

Khi insert vào địa chỉ đã tồn tại, Spring Data KeyValue báo `DuplicateKeyException` để bảo vệ bản ghi hiện có. Với MapKeyValueAdapter, update dùng thao tác put nên key chưa tồn tại có thể được tạo mới; đó là hành vi upsert-like chứ không phải update-only. Nếu nghiệp vụ yêu cầu entity phải tồn tại, service cần kiểm tra và báo lỗi not-found, đồng thời xem xét race condition giữa bước kiểm tra và ghi. Hãy chọn insert, update hoặc upsert theo hợp đồng nghiệp vụ, hiểu semantics của adapter và chuyển ngoại lệ lưu trữ thành phản hồi rõ ràng ở ranh giới ứng dụng.

