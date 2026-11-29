# Xử lý ID null, sai kiểu ID và entity thiếu định danh

Spring Data KeyValue định vị một đối tượng bằng keyspace và ID. Vì vậy, các thao tác lưu, đọc, cập nhật hoặc xóa cần một định danh hợp lệ theo metadata của entity và kiểu ID mà repository công bố. Ba tình huống dễ gây lỗi là ID đang null, kiểu ID truyền vào không khớp với kiểu định danh của entity, và entity không có thuộc tính định danh mà mapping có thể nhận diện.

Điều quan trọng là phân biệt **ID null**, **ID hợp lệ nhưng không tìm thấy bản ghi**, **ID sai kiểu** và **entity không có metadata ID**. Chúng không có cùng ý nghĩa và cũng không có cùng cách khắc phục.

## 1. ID nằm ở đâu trong mô hình KeyValue?

Một bản ghi được định vị bằng cặp:

~~~text
(keyspace, id)
~~~

Keyspace xác định vùng dữ liệu; ID xác định một bản ghi trong vùng đó. Với entity, Spring Data lấy ID từ thuộc tính được đánh dấu bằng annotation Spring Data **@Id**. Theo quy ước mapping, thuộc tính có tên **id** cũng có thể được nhận diện là ID khi không có thuộc tính **@Id** tường minh. Khi muốn dùng một tên khác như **productKey**, nên đánh dấu rõ ràng bằng **@Id**.

Ví dụ:

~~~java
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

    public void setId(String id) {
        this.id = id;
    }

    public String getName() {
        return name;
    }
}
~~~

Repository cần khai báo kiểu ID khớp với thuộc tính định danh:

~~~java
package com.example.keyvalue.product;

import org.springframework.data.keyvalue.repository.KeyValueRepository;

public interface ProductRepository
        extends KeyValueRepository<Product, String> {
}
~~~

Ở đây, Product.id là String, nên tham số ID của ProductRepository cũng phải là String. Keyspace products và ID P-100 cùng tạo thành địa chỉ của sản phẩm.

## 2. Phân biệt bốn trạng thái thường gặp

| Trạng thái | Ví dụ | Ý nghĩa |
|---|---|---|
| ID null | product.getId() == null | Entity chưa có giá trị định danh; có thể cần generator hoặc cấp ID trước |
| ID hợp lệ nhưng chưa có entry | ID P-404 có đúng kiểu nhưng chưa được lưu | Tra cứu hợp lệ, kết quả là Optional.empty() |
| ID sai kiểu | Entity dùng String, caller truyền 42L | Giá trị khóa không cùng kiểu với ID đã lưu; adapter có thể không tìm thấy hoặc từ chối |
| Không có thuộc tính ID | Entity không có @Id và cũng không có property id theo quy ước | Mapping không có thuộc tính để đọc hoặc gán định danh cho entity |

Không nên chuyển mọi trường hợp trên thành cùng một thông báo “không tìm thấy”. Một ID null là đầu vào không hợp lệ đối với nhiều thao tác; một ID đúng kiểu nhưng không có entry là kết quả tra cứu bình thường; còn thiếu metadata ID là vấn đề thiết kế mô hình.

## 3. Xử lý entity có ID null

Spring Data KeyValue cung cấp hai overload insert có ngữ nghĩa khác nhau:

~~~java
<T> T insert(T objectToInsert);
<T> T insert(Object id, T objectToInsert);
~~~

### Dùng insert(entity) để sinh ID

KeyValueOperations.insert(entity) yêu cầu entity có thuộc tính ID. Nếu thuộc tính chưa có giá trị, KeyValueTemplate sử dụng IdentifierGenerator được cấu hình để tạo ID phù hợp với kiểu của thuộc tính rồi gán lại vào entity.

Ví dụ:

~~~java
Product draft = new Product(null, "Bàn phím cơ");

Product inserted = operations.insert(draft);

System.out.println(inserted.getId());
~~~

Ví dụ này giả định operations là KeyValueOperations được cấu hình với một generator có thể tạo kiểu ID mà Product.id yêu cầu. Hãy kiểm tra generator đang dùng trong ứng dụng. Nếu kiểu ID không được generator hỗ trợ, hãy cấu hình IdentifierGenerator phù hợp hoặc tự cấp ID trước khi insert.

KeyValueTemplate có constructor nhận generator tường minh:

~~~java
new KeyValueTemplate(adapter, mappingContext, identifierGenerator);
~~~

Điều này cho phép ứng dụng thay đổi chiến lược cấp ID thay vì phụ thuộc vào một giả định chung về mọi kiểu dữ liệu.

### Dùng insert(id, entity) khi ứng dụng tự cấp ID

Nếu ID đến từ mã nghiệp vụ, hệ thống nguồn hoặc một dịch vụ cấp ID riêng, hãy truyền ID tường minh:

~~~java
String id = "P-100";
Product product = new Product(id, "Bàn phím cơ");

Product inserted = operations.insert(id, product);
~~~

Overload này yêu cầu cả id và objectToInsert không null. Nên đặt cùng một giá trị vào tham số ID và thuộc tính @Id của entity. Nếu hai giá trị khác nhau, bản ghi có thể được lưu dưới khóa được truyền vào, trong khi object lại tự mô tả bằng một ID khác; điều đó khiến các lần đọc hoặc xóa theo ID trong entity không còn nhất quán.

### Không truyền null vào overload ID tường minh

Lời gọi sau không hợp lệ:

~~~java
operations.insert(null, product);
~~~

Tham số ID của overload này phải khác null. Nếu muốn framework sinh ID từ thuộc tính của entity, dùng insert(product) và bảo đảm entity có ID property cùng generator phù hợp.

## 4. ID null khi dùng repository save

Với SimpleKeyValueRepository, save(entity) hỏi EntityInformation.isNew(entity) để quyết định thao tác. Theo chiến lược mặc định dựa trên ID, ID tham chiếu null thường khiến entity được xem là mới; repository chuyển sang KeyValueOperations.insert(entity).

~~~java
Product draft = new Product(null, "Bàn phím cơ");
Product saved = productRepository.save(draft);
~~~

Nếu generator được cấu hình và hỗ trợ kiểu ID, giá trị được gán vào thuộc tính định danh trong quá trình insert. Nếu không có generator phù hợp, thao tác lưu có thể thất bại.

Không nên kết luận rằng mọi entity có ID null đều luôn đi theo cùng nhánh. @Version có thể tham gia nhận diện trạng thái mới; entity triển khai Persistable có thể tự cung cấp kết quả qua isNew(). Khi dùng các cơ chế này, hãy kiểm tra chiến lược thực tế của entity.

Với ID kiểu nguyên thủy như long, Java không có giá trị null. Giá trị mặc định 0 thường được Spring Data xem là trạng thái mới trong chiến lược ID mặc định. Nếu cần biểu diễn rõ trạng thái chưa được cấp ID, kiểu wrapper như Long có thể diễn đạt null trực tiếp.

## 5. Phân biệt ID null với ID không tồn tại

Tra cứu theo ID cần một giá trị định danh không null:

~~~java
Optional<Product> found =
        operations.findById("P-404", Product.class);
~~~

Nếu P-404 có kiểu đúng nhưng không có entry trong keyspace products, kết quả là Optional.empty(). Đây là kết quả bình thường của một lần tra cứu.

Ngược lại:

~~~java
operations.findById(null, Product.class);
~~~

ID null không phải một yêu cầu tra cứu hợp lệ. API yêu cầu ID khác null và thường báo IllegalArgumentException, thay vì trả về Optional.empty().

Sự phân biệt này cũng áp dụng cho các thao tác khác:

| Thao tác | Đầu vào null | ID hợp lệ nhưng không có entry |
|---|---|---|
| findById(id, type) | Bị từ chối | Trả Optional.empty() |
| delete(id, type) | Bị từ chối | Trả null nếu không tìm thấy |
| insert(id, entity) | Bị từ chối | Có thể insert nếu ID chưa tồn tại |
| update(id, entity) | Bị từ chối | Hành vi ghi phụ thuộc adapter; Map adapter có thể tạo entry qua put |

Vì thế, hãy kiểm tra null ở biên ứng dụng trước khi gọi API, rồi xử lý riêng trường hợp ID hợp lệ nhưng không có dữ liệu.

## 6. Sai kiểu ID giữa entity và repository

Kiểu ID được khai báo ở generic của repository phải khớp với kiểu thuộc tính định danh trong entity.

~~~java
// Product có @Id String id
public interface ProductRepository
        extends KeyValueRepository<Product, String> {
}
~~~

Khai báo sau không phù hợp:

~~~java
// Không khớp với Product.id có kiểu String
public interface ProductRepository
        extends KeyValueRepository<Product, Long> {
}
~~~

Java không tự bảo đảm generic ID của repository phản ánh đúng kiểu thuộc tính @Id bên trong entity. Một khai báo không nhất quán có thể vẫn vượt qua một số bước biên dịch, nhưng gây hành vi sai khi đọc, ghi hoặc xóa.

### Sai kiểu ở tham số tra cứu

Giả sử đã lưu sản phẩm bằng ID chuỗi:

~~~java
operations.insert("42", new Product("42", "Bàn phím"));
~~~

Sau đó gọi:

~~~java
Optional<Product> result =
        operations.findById(42L, Product.class);
~~~

KeyValueOperations.findById nhận ID kiểu Object, nên lời gọi có thể biên dịch. Nhưng 42L là Long, còn khóa đã lưu là chuỗi "42". Với Map adapter, hai khóa này khác nhau theo quy tắc so sánh của Map, nên kết quả tra cứu là Optional.empty().

Với adapter khác, thao tác có thể được chuyển đổi theo quy tắc riêng hoặc bị từ chối. Không nên dựa vào việc adapter tự chuyển Long thành String hoặc ngược lại nếu chưa cấu hình và kiểm thử converter tương ứng.

### Không tự chuyển kiểu ID bằng toString()

Không nên sửa lỗi bằng cách gọi String.valueOf(id) ở mọi nơi:

~~~java
// Không nên dùng như một quy tắc chuyển đổi ID tổng quát.
operations.findById(String.valueOf(id), Product.class);
~~~

Việc chuyển đổi tùy tiện có thể làm mất thông tin kiểu, tạo khóa không nhất quán hoặc khiến hai giá trị khác nhau trở thành cùng một chuỗi. Hãy thống nhất kiểu ID ở entity, repository, service và API.

## 7. Giữ ID truyền vào và thuộc tính @Id nhất quán

Overload insert(id, entity) và update(id, entity) cho phép truyền khóa tường minh. Điều này hữu ích khi entity không chứa ID hoặc ID được quản lý ở một thành phần khác. Nhưng nếu entity có thuộc tính @Id, hãy bảo đảm nó trùng với tham số.

Ví dụ sai:

~~~java
Product product = new Product("P-100", "Bàn phím");

// Địa chỉ lưu là P-200, nhưng entity tự khai báo ID là P-100.
operations.insert("P-200", product);
~~~

Trong trường hợp này, adapter nhận khóa P-200; object lại mang P-100. Các luồng sau đó có thể gọi findById(product.getId(), Product.class) và không tìm thấy entry vừa lưu.

Ví dụ đúng:

~~~java
String id = "P-100";
Product product = new Product(id, "Bàn phím");

operations.insert(id, product);
~~~

Nếu ID được tạo bởi hệ thống bên ngoài, hãy chuyển đổi và xác thực nó một lần tại ranh giới tích hợp, sau đó dùng cùng kiểu và cùng giá trị xuyên suốt luồng xử lý.

## 8. Entity thiếu thuộc tính định danh

Một entity có thể không khai báo @Id nhưng vẫn được nhận diện ID nếu có property theo quy ước tên id. Tuy nhiên, nếu lớp không có thuộc tính @Id và cũng không có property id phù hợp, mapping không có nơi để đọc hoặc gán định danh.

Ví dụ entity không có ID:

~~~java
@KeySpace("imported-events")
public class ImportedEvent {

    private String payload;

    protected ImportedEvent() {
    }

    public ImportedEvent(String payload) {
        this.payload = payload;
    }

    public String getPayload() {
        return payload;
    }
}
~~~

Lời gọi sau không có đủ metadata để sinh ID và gán trở lại entity:

~~~java
operations.insert(new ImportedEvent("event payload"));
~~~

insert(entity) yêu cầu entity có ID property để generator gán giá trị. Khi không tìm thấy thuộc tính định danh, thao tác có thể thất bại với lỗi metadata hoặc IllegalArgumentException tùy điểm phát hiện lỗi trong phiên bản đang dùng.

### Dùng ID tường minh nếu entity cố ý không giữ ID

Nếu ID được quản lý hoàn toàn bên ngoài entity, KeyValueTemplate vẫn có overload nhận khóa tường minh:

~~~java
String eventKey = "source-a:evt-9001";
ImportedEvent event = new ImportedEvent("event payload");

operations.insert(eventKey, event);

Optional<ImportedEvent> loaded =
        operations.findById(eventKey, ImportedEvent.class);
~~~

Ở đây, keyspace được xác định theo metadata kiểu miền, còn khóa được truyền riêng. Cách làm này phù hợp với một số mô hình dữ liệu dạng value, nhưng ứng dụng phải giữ khóa bên ngoài entity để có thể cập nhật, tìm hoặc xóa bản ghi.

Nếu cần dùng repository CRUD thông thường, hãy đưa một thuộc tính ID vào entity. SimpleKeyValueRepository.save(entity) phải lấy ID từ EntityInformation; delete(entity) cũng cần định danh của đối tượng. Một repository có generic ID nhưng entity không có ID metadata là mô hình không nhất quán.

## 9. Chọn một trong hai cách khai báo định danh

### Dùng @Id với tên thuộc tính bất kỳ

Đây là lựa chọn rõ ràng nhất khi tên miền không dùng id:

~~~java
@KeySpace("products")
public class Product {

    @Id
    private String productKey;

    private String name;

    public String getProductKey() {
        return productKey;
    }
}
~~~

Repository tương ứng:

~~~java
public interface ProductRepository
        extends KeyValueRepository<Product, String> {
}
~~~

### Dùng quy ước property id

Spring Data mapping có thể nhận diện property tên id theo quy ước:

~~~java
@KeySpace("products")
public class Product {

    private String id;

    private String name;

    public String getId() {
        return id;
    }
}
~~~

Dù quy ước tên có thể hoạt động, dùng @Id tường minh giúp người đọc nhận ra ngay thuộc tính nào là định danh, đặc biệt khi lớp có nhiều trường mang tên gần giống như id, externalId hoặc productCode.

## 10. Phân biệt lỗi tham số với lỗi metadata

Các lỗi ID có thể xuất hiện ở những thời điểm khác nhau:

| Thời điểm | Vấn đề | Cách điều tra |
|---|---|---|
| Khởi tạo mapping/repository | Entity không có ID property hoặc khai báo metadata mâu thuẫn | Kiểm tra @Id, property id và kiểu generic repository |
| Insert entity | ID null nhưng generator không tạo được kiểu cần thiết | Kiểm tra IdentifierGenerator và khả năng gán lại thuộc tính |
| Insert/update với ID tường minh | Tham số ID null | Xác thực tham số trước khi gọi template |
| Find/delete theo ID | ID null | Kiểm tra dữ liệu request và tham số service |
| Find theo ID sai kiểu | Khóa không khớp hoặc adapter từ chối chuyển đổi | So sánh kiểu runtime với kiểu thuộc tính @Id |
| Đọc sau khi insert | Tham số ID khác với ID lưu thực tế | Kiểm tra cặp (keyspace, id) và giá trị trong entity |

Không nên chỉ dựa vào lớp ngoại lệ ngoài cùng. KeyValueTemplate có thể dùng PersistenceExceptionTranslator để chuyển một số runtime exception của adapter thành exception thuộc hệ thống Spring DAO. Hãy xem nguyên nhân gốc và stack trace để xác định lỗi xuất phát từ validation, mapping, generator hay backend.

## 11. Ví dụ service kiểm soát ID ở một nơi

Một service có thể gom quy tắc cấp ID, kiểm tra null và thao tác template:

~~~java
package com.example.keyvalue.product;

import java.util.Optional;

import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.stereotype.Service;

@Service
public class ProductService {

    private final KeyValueOperations operations;

    public ProductService(KeyValueOperations operations) {
        this.operations = operations;
    }

    public Product createWithGeneratedId(String name) {
        Product draft = new Product(null, name);
        return operations.insert(draft);
    }

    public Product createWithAssignedId(String id, String name) {
        if (id == null || id.isBlank()) {
            throw new IllegalArgumentException("Product ID must not be blank");
        }

        Product product = new Product(id, name);
        return operations.insert(id, product);
    }

    public Optional<Product> findById(String id) {
        if (id == null || id.isBlank()) {
            throw new IllegalArgumentException("Product ID must not be blank");
        }

        return operations.findById(id, Product.class);
    }
}
~~~

Phương thức createWithGeneratedId yêu cầu Product có ID property và generator hỗ trợ kiểu đó. Phương thức createWithAssignedId kiểm tra ID trước, sau đó dùng cùng giá trị trong entity và tham số template. findById phân biệt dữ liệu đầu vào không hợp lệ với trường hợp ID hợp lệ nhưng không tồn tại.

Trong ứng dụng thực tế, quy tắc isBlank() chỉ phù hợp với ID dạng chuỗi. Nếu ID là UUID hoặc kiểu số, hãy dùng validation tương ứng với kiểu đó thay vì chuyển mọi ID thành chuỗi.

## 12. Kiểm thử các trường hợp ID

Kiểm thử nên bao gồm cả kết quả hợp lệ và lỗi đầu vào. Ví dụ dưới đây giả định KeyValueOperations được cấu hình với Map adapter và Product dùng String ID:

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.data.keyvalue.core.KeyValueOperations;

@SpringBootTest
class ProductIdTest {

    @Autowired
    private KeyValueOperations operations;

    @BeforeEach
    void clearProducts() {
        operations.delete(Product.class);
    }

    @Test
    void findsProductWithIdOfTheDeclaredType() {
        operations.insert("P-100", new Product("P-100", "Bàn phím"));

        assertThat(operations.findById("P-100", Product.class))
                .isPresent()
                .get()
                .extracting(Product::getName)
                .isEqualTo("Bàn phím");
    }

    @Test
    void rejectsNullLookupId() {
        assertThatThrownBy(() ->
                operations.findById(null, Product.class))
                .isInstanceOf(IllegalArgumentException.class);
    }

    @Test
    void wrongRuntimeKeyTypeDoesNotMatchStringKeyInMapAdapter() {
        operations.insert("42", new Product("42", "Bàn phím"));

        assertThat(operations.findById(42L, Product.class))
                .isEmpty();
    }
}
~~~

Test wrongRuntimeKeyTypeDoesNotMatchStringKeyInMapAdapter thể hiện hành vi của Map adapter: khóa String "42" khác khóa Long 42L. Với adapter khác, hãy điều chỉnh assertion theo quy tắc chuyển đổi và lỗi mà adapter công bố.

Nên bổ sung kiểm thử cho các trường hợp:

| Trường hợp | Điều cần xác nhận |
|---|---|
| ID null và generator hợp lệ | ID được tạo và gán vào entity |
| ID null nhưng generator không hỗ trợ kiểu | Lỗi được nhận diện rõ, không ghi entry sai |
| Insert với ID tường minh | ID truyền vào khớp thuộc tính @Id |
| Insert với ID tường minh null | Bị từ chối |
| Entity không có ID property | insert(entity) không thể tự gán ID |
| Entity không có ID nhưng dùng explicit ID | Template đọc lại được bằng đúng khóa ngoài |
| Repository generic sai kiểu | Cấu hình được phát hiện trong kiểm thử mapping/repository |
| ID đúng kiểu nhưng không tồn tại | Trả Optional.empty() |
| ID trùng trong cùng keyspace | Hành vi duplicate đúng với chính sách insert |
| Cùng ID ở keyspace khác | Hai bản ghi vẫn độc lập |

## 13. Các lỗi thường gặp và cách khắc phục

### Gọi findById với null rồi mong nhận Optional.empty()

ID null là tham số không hợp lệ. Hãy xác thực trước khi gọi repository hoặc template. Chỉ dùng Optional.empty() để biểu diễn ID hợp lệ nhưng không có bản ghi.

### Dùng insert(entity) cho lớp không có ID property

Generator cần biết kiểu thuộc tính đích để tạo và gán ID. Bổ sung @Id hoặc property id, hoặc dùng overload insert(id, entity) nếu khóa được quản lý bên ngoài.

### Dùng ID generic không khớp entity

Đối chiếu kiểu thuộc tính @Id với tham số thứ hai của KeyValueRepository<T, ID>. Không dựa vào việc Java có thể biên dịch interface để kết luận metadata đúng.

### Truyền ID dạng chuỗi thay cho số hoặc ngược lại

Map adapter phân biệt các khóa theo kiểu và equality. Thống nhất một kiểu ID xuyên suốt API, entity và repository; chỉ chuyển đổi ở một ranh giới có quy tắc rõ ràng.

### Truyền ID ngoài khác ID bên trong entity

Đảm bảo tham số của insert(id, entity) hoặc update(id, entity) bằng thuộc tính @Id nếu entity có thuộc tính đó.

### Dùng kiểu primitive khi cần biểu diễn ID chưa được cấp

Kiểu nguyên thủy không thể null. Nếu cần phân biệt chưa cấp ID với giá trị hợp lệ, cân nhắc wrapper như Long và hiểu quy tắc newness tương ứng.

### Che giấu mọi lỗi ID thành “not found”

Không chuyển IllegalArgumentException, lỗi mapping hoặc lỗi chuyển đổi thành Optional.empty(). Giữ riêng lỗi đầu vào, lỗi metadata và kết quả không có dữ liệu để việc xử lý ở service/API chính xác.

## 14. Checklist trước khi lưu hoặc tra cứu

- [ ] Entity có một ID property được nhận diện bằng @Id hoặc quy ước id.
- [ ] Kiểu của ID property khớp generic ID của repository.
- [ ] Nếu ID null, thao tác insert có generator phù hợp hoặc ứng dụng đã cấp ID.
- [ ] Nếu dùng insert(id, entity), ID không null và khớp thuộc tính định danh.
- [ ] Nếu dùng findById hoặc deleteById, tham số không null và đúng kiểu.
- [ ] Đã phân biệt ID hợp lệ nhưng không có bản ghi với ID null.
- [ ] Nếu entity không có ID property, chỉ dùng explicit ID khi ứng dụng tự quản lý khóa ngoài.
- [ ] Adapter được kiểm thử với kiểu ID runtime thực tế.
- [ ] Không dựa vào chuyển đổi ID ngầm nếu chưa cấu hình converter.
- [ ] Log hoặc trace có đủ thông tin keyspace và ID để chẩn đoán.

## 15. Bài tập tự kiểm tra

1. insert(entity) xử lý ID null như thế nào và entity cần có metadata gì?
2. Vì sao insert(id, entity) không chấp nhận ID null?
3. Khác biệt giữa findById(null, Product.class) và findById("P-404", Product.class) là gì?
4. Vì sao KeyValueRepository<Product, Long> không phù hợp nếu thuộc tính @Id của Product có kiểu String?
5. Với Map adapter, "42" và 42L có thể định vị cùng một entry không?
6. Một entity không có @Id có thể dùng repository CRUD thông thường không? Cần kiểm tra quy ước nào trước?
7. Khi nào overload insert(id, entity) phù hợp với entity không lưu ID bên trong?
8. Vì sao phải giữ ID tham số và thuộc tính @Id nhất quán?

**Gợi ý:** Với mỗi lời gọi, ghi rõ kiểu Java của ID, giá trị runtime, keyspace và cách ID được lấy ra: từ entity, từ generator hay từ tham số tường minh. Sau đó xác định đây là lỗi đầu vào, lỗi metadata hay chỉ là trường hợp không có bản ghi.

## Tài liệu tham khảo

- [Spring Data KeyValue – KeyValueTemplate API](https://docs.spring.io/spring-data/keyvalue/docs/current/api/org/springframework/data/keyvalue/core/KeyValueTemplate.html)
- [Spring Data KeyValue – KeyValueOperations API](https://docs.spring.io/spring-data/keyvalue/docs/current/api/org/springframework/data/keyvalue/core/KeyValueOperations.html)
- [Spring Data KeyValue – IdentifierGenerator API](https://docs.spring.io/spring-data/keyvalue/docs/current/api/org/springframework/data/keyvalue/core/IdentifierGenerator.html)
- [Spring Data KeyValue – SimpleKeyValueRepository API](https://docs.spring.io/spring-data/keyvalue/docs/current/api/org/springframework/data/keyvalue/repository/support/SimpleKeyValueRepository.html)
- [Spring Data Commons – PersistentEntity API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/mapping/PersistentEntity.html)
- [Spring Data KeyValue – Core Concepts](https://docs.spring.io/spring-data/keyvalue/reference/repositories/core-concepts.html)
