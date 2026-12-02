# Lỗi định danh, khóa trùng và không tìm thấy dữ liệu vừa lưu

Khi một entity đã được lưu nhưng không tìm thấy khi đọc lại, nguyên nhân thường nằm ở hợp đồng định danh hoặc phạm vi lưu trữ. Spring Data KeyValue xác định vị trí một entry bằng cặp **keyspace + ID**. Nếu ID không được mapping đúng, giá trị ID thay đổi, keyspace lúc ghi khác keyspace lúc đọc hoặc hai entity dùng chung một cặp khóa, kết quả có thể là ghi đè, lỗi khóa trùng hoặc `Optional.empty()`.

Một điểm cần hiểu rõ là `repository.save(entity)` không phải lúc nào cũng là thao tác insert. Spring Data kiểm tra entity có mới hay không rồi chọn `insert` hoặc `update`. Khi chẩn đoán, hãy kiểm tra ID, keyspace và nhánh save trước khi kết luận adapter làm mất dữ liệu.

## 1. Cặp keyspace và ID xác định vị trí entity

Spring Data KeyValue phân nhóm dữ liệu theo keyspace. Mỗi entity trong keyspace được định vị bằng ID:

~~~text
products
├── p-100 -> Product
└── p-200 -> Product

customers
└── p-100 -> Customer
~~~

ID `p-100` có thể xuất hiện ở cả `products` và `customers` vì hai entry thuộc hai keyspace khác nhau. Nhưng nếu hai entity cùng ghi vào keyspace `products` với ID `p-100`, chúng đang cạnh tranh cùng một vị trí.

Keyspace mặc định được suy ra từ kiểu entity nếu không khai báo riêng. Có thể đặt tên tường minh bằng `@KeySpace`:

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

    public void setId(String id) {
        this.id = id;
    }
}
~~~

Ở đây:

- `@KeySpace("products")` xác định vùng lưu trữ của Product.
- `@Id` đánh dấu thuộc tính làm ID.
- ID phải có giá trị ổn định và duy nhất trong keyspace đó.
- Kiểu ID trong repository phải khớp kiểu thuộc tính ID.

Với Spring Data KeyValue, hãy dùng `org.springframework.data.annotation.Id` để khai báo ID cho mapping của Spring Data. Không dựa vào một annotation có cùng tên từ persistence API khác nếu mapping context của KeyValue không nhận diện annotation đó.

## 2. Repository generic phải khớp kiểu ID của entity

Nếu thuộc tính ID là String, repository nên khai báo `KeyValueRepository<Product, String>`:

~~~java
import org.springframework.data.keyvalue.repository.KeyValueRepository;

public interface ProductRepository
        extends KeyValueRepository<Product, String> {
}
~~~

Nếu entity dùng `UUID`, repository tương ứng phải khai báo `KeyValueRepository<Product, UUID>`. Không khai báo String chỉ vì request HTTP truyền ID dưới dạng chuỗi rồi giả định Map adapter sẽ tự chuyển đổi mọi giá trị.

Map sử dụng quy tắc so sánh khóa của Java. Các giá trị sau là những khóa khác nhau:

~~~java
Object first = "42";
Object second = 42L;

System.out.println(first.equals(second)); // false
~~~

Vì vậy, `findById("42")` không tìm thấy entry đã được ghi bằng ID kiểu `Long` có giá trị 42. Hãy chuyển đổi ID một lần tại biên ứng dụng và dùng cùng kiểu ở mọi đường ghi, đọc, cập nhật và xóa.

## 3. Kiểm tra cách Spring Data nhận diện entity mới

Khi gọi `save(entity)`, implementation repository dùng `EntityInformation.isNew(entity)` để quyết định thao tác:

- Entity mới: gọi `KeyValueOperations.insert(entity)`.
- Entity đã tồn tại theo chiến lược nhận diện: gọi `KeyValueOperations.update(id, entity)`.

Spring Data hỗ trợ các chiến lược nhận diện entity mới sau:

| Chiến lược | Điều kiện được xem là entity mới |
|---|---|
| Kiểm tra `@Version` | Thuộc tính version kiểu wrapper là `null`; kiểu primitive có giá trị mặc định 0 |
| Kiểm tra `@Id` | Nếu không có version property, ID kiểu wrapper là `null`; ID primitive có giá trị mặc định 0 |
| `Persistable.isNew()` | Entity tự cung cấp kết quả qua phương thức `isNew()` |

Nếu entity có `@Version`, Spring Data xét version trước ID. Vì vậy một entity có ID được gán sẵn nhưng version vẫn là `null` có thể được xem là entity mới. Ngược lại, entity có ID khác null và không có version thường được xem là đã tồn tại.

Nếu entity triển khai `Persistable`, Spring Data ủy quyền quyết định cho `isNew()` của entity. Khi đó, hãy bảo đảm trạng thái new/existing do ứng dụng trả về khớp với vòng đời thật của entity; một kết quả sai có thể khiến `save()` đi nhầm nhánh insert hoặc update.

Đây là lý do `save()` không thể được hiểu đơn giản là “ID có rồi thì insert” hoặc “ID chưa có trong Map thì tự insert”. Hãy kiểm tra chiến lược nhận diện entity của mô hình đang dùng.

## 4. Phân biệt save, insert và update

Ba thao tác có mục đích khác nhau:

| API | Vai trò | Hành vi cần nhớ |
|---|---|---|
| `repository.save(entity)` | Lưu theo trạng thái entity | Tự chọn insert hoặc update dựa trên `isNew` |
| `operations.insert(entity)` | Thêm entity mới | Có thể sinh ID nếu cần và mapping có ID property phù hợp |
| `operations.insert(id, entity)` | Thêm với ID chỉ định | ID không được null; nếu key đã tồn tại trong keyspace thì phát sinh lỗi khóa trùng |
| `operations.update(id, entity)` | Ghi cập nhật theo ID chỉ định | Dùng ID truyền vào để định vị entry |

Ví dụ repository với ID được gán trước:

~~~java
Product product = new Product("p-100", "Bàn phím");
Product saved = productRepository.save(product);
~~~

Nếu entity không có version property và ID đã khác null, chiến lược mặc định thường xem entity là đã tồn tại và đi theo nhánh update. Nếu yêu cầu nghiệp vụ là chỉ tạo mới và phải từ chối ID đã dùng, hãy gọi thao tác insert-only ở tầng phù hợp thay vì dựa vào `save()`:

~~~java
operations.insert("p-100", new Product("p-100", "Bàn phím"));
~~~

Trong `KeyValueTemplate`, insert kiểm tra ID đã tồn tại trong keyspace trước khi ghi; nếu đã có entry, thao tác insert phát sinh `DuplicateKeyException`. Hành vi này khác với `save()`, vốn có thể đi vào nhánh update khi entity được nhận diện là không mới.

Không dùng `save()` như một cơ chế bảo đảm create-only. Nếu nghiệp vụ cần chống tạo trùng, hãy chọn insert-only và vẫn xử lý lỗi cạnh tranh tại adapter/backend vì một lần kiểm tra tồn tại riêng trước khi insert không thay thế thao tác insert nguyên tử.

## 5. ID được sinh tự động và trường hợp bỏ qua giá trị trả về

`KeyValueOperations.insert(entity)` yêu cầu entity có thuộc tính ID mà `IdentifierGenerator` có thể cấp giá trị nếu ID chưa được gán. Phương thức trả về entity đã insert; hãy giữ giá trị trả về, đặc biệt khi mô hình entity bất biến hoặc mapping tạo một instance mới:

~~~java
Product draft = new Product(null, "Bàn phím");

Product saved = operations.insert(draft);

if (saved.getId() == null) {
    throw new IllegalStateException("Entity chưa có ID sau insert");
}

Product loaded = productRepository.findById(saved.getId())
    .orElseThrow();
~~~

Khả năng sinh ID phụ thuộc kiểu thuộc tính và `IdentifierGenerator` được cấu hình. Nếu dùng kiểu ID tùy chỉnh, hãy kiểm tra generator có thể tạo đúng kiểu đó hoặc cung cấp implementation phù hợp.

Một lỗi phổ biến là bỏ qua entity trả về rồi tiếp tục đọc bằng ID null:

~~~java
operations.insert(draft);

// Sai: draft có thể không phải instance mang ID đã sinh
productRepository.findById(draft.getId());
~~~

Hãy dùng entity trả về từ `insert` hoặc `save` làm nguồn ID. Nếu ID được gán tường minh, kiểm tra giá trị trước khi ghi và dùng chính giá trị đó cho thao tác đọc sau này.

## 6. Vì sao insert có thể báo khóa trùng?

Lỗi `DuplicateKeyException` ở thao tác insert cho biết keyspace đã có entry mang ID đó. Các nguyên nhân thường gặp:

- Hai request cùng tạo một ID.
- ID được gán cố định trong fixture hoặc dữ liệu seed rồi test chạy lại trên cùng store.
- Bộ sinh ID không bảo đảm duy nhất trong phạm vi keyspace.
- Hai kiểu entity dùng chung `@KeySpace` nhưng không có quy tắc ID chung.
- Dữ liệu cũ chưa được dọn khi chạy lại tác vụ khởi tạo.

Ví dụ hai kiểu entity cùng keyspace:

~~~java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("catalog")
class Product {
    @Id
    private String id;
}

@KeySpace("catalog")
class ServicePlan {
    @Id
    private String id;
}
~~~

Nếu Product và ServicePlan cùng dùng ID `item-1`, chúng có thể đụng cùng vị trí trong keyspace catalog. Tách keyspace nếu chúng có vòng đời độc lập, hoặc tạo ID duy nhất trên toàn keyspace nếu chủ đích là lưu chung.

Không nên bắt `DuplicateKeyException` rồi âm thầm chuyển sang update. Điều đó có thể ghi đè dữ liệu của request khác. Nếu nghiệp vụ cho phép upsert, hãy thể hiện rõ semantics đó trong service và kiểm tra quyền cập nhật.

## 7. Vì sao vừa lưu xong nhưng findById không thấy?

Nếu `save` hoặc `insert` không ném lỗi nhưng truy vấn không tìm thấy, hãy kiểm tra các nhóm nguyên nhân sau:

| Nguyên nhân | Dấu hiệu | Cách kiểm tra |
|---|---|---|
| ID được sinh nhưng caller dùng ID cũ/null | Entity trả về có ID khác object ban đầu | Dùng entity trả về từ save/insert |
| ID có kiểu khác | Giá trị hiển thị giống nhau nhưng runtime type khác | Log giá trị và `id.getClass()`; đồng bộ kiểu ID |
| Keyspace khác nhau | Ghi bằng một entity type, đọc bằng type khác có keyspace khác | Kiểm tra `@KeySpace` và type truyền vào |
| ID truyền vào khác ID trong entity | Template ghi bằng ID ngoài nhưng thuộc tính `@Id` mang giá trị khác | Bảo đảm ID truyền vào và ID entity trùng nhau |
| ID bị thay đổi sau khi lưu | Entry vẫn ở khóa cũ nhưng caller đọc bằng khóa mới | Xem ID là bất biến sau insert |
| Repository dùng adapter khác | Ghi và đọc qua hai template/store instance khác nhau | Kiểm tra wiring và bean repository/template |
| Dữ liệu bị ghi đè hoặc xóa | `findById` trả rỗng sau một thao tác khác | Kiểm tra duplicate ID, update, delete và lifecycle event |

`findById(id, type)` dùng cả ID lẫn kiểu entity để phân giải keyspace. Vì vậy, chỉ kiểm tra chuỗi ID trong log là chưa đủ. Cần xác nhận đúng runtime type của ID, đúng entity type và đúng keyspace.

Ví dụ ghi và đọc nên dùng cùng một repository:

~~~java
Product saved = productRepository.save(
    new Product("p-200", "Chuột không dây")
);

Product loaded = productRepository.findById(saved.getId())
    .orElseThrow(() -> new IllegalStateException(
        "Không tìm thấy sản phẩm vừa lưu: " + saved.getId()
    ));

System.out.println(loaded.getName());
~~~

Nếu đoạn code tối thiểu này hoạt động nhưng ứng dụng thực tế không tìm thấy, hãy lần theo service, mapper, adapter và bean repository đang được inject ở mỗi đường gọi.

## 8. Không đồng nhất keyspace của adapter với kiểu entity của template

Ở cấp adapter, thao tác thường nhận keyspace dạng String. Ở cấp `KeyValueOperations`, thao tác nhận `Class<?>` và template tự phân giải keyspace từ metadata.

Ví dụ:

~~~java
operations.insert(new Product("p-300", "Màn hình"));

Optional<Product> found =
    operations.findById("p-300", Product.class);
~~~

Hai lời gọi dùng cùng entity type nên template phân giải cùng keyspace. Nếu gọi:

~~~java
operations.findById("p-300", Customer.class);
~~~

template sẽ tìm trong keyspace của Customer, không phải tự suy ra rằng cần tìm Product dựa trên ID. Kết quả rỗng trong trường hợp này không chứng minh dữ liệu Product đã mất.

Khi dùng `@KeySpace` chung cho lớp cha và lớp con, API template còn áp dụng quy tắc kiểu có thể gán được. `findAll(BaseType.class)` có thể trả các instance subtype trong keyspace đó; `findAll(SubType.class)` chỉ trả các instance có thể gán cho subtype được yêu cầu. Kiểm tra class thực tế của entity khi truy vấn theo hierarchy.

## 9. Chẩn đoán theo từng bước

Khi dữ liệu vừa lưu không được tìm thấy, thực hiện theo trình tự sau:

1. **Giữ lại entity trả về:** log ID từ kết quả `save` hoặc `insert`, không chỉ log object đầu vào.
2. **Kiểm tra kiểu ID:** ghi giá trị, runtime class và cách chuẩn hóa ID.
3. **Kiểm tra mapping:** xác nhận `@Id` được Spring Data nhận diện và chỉ có một thuộc tính định danh có chủ đích.
4. **Kiểm tra trạng thái entity:** xác định `isNew` dựa trên version, ID hay `Persistable`.
5. **Kiểm tra keyspace:** xác định keyspace của entity type tại cả thao tác ghi và đọc.
6. **Kiểm tra nhánh save:** biết thao tác đi vào insert hay update; kiểm tra DuplicateKeyException nếu insert.
7. **Đọc lại qua cùng repository:** thử `existsById`, `findById`, `count` và `findAll` trong cùng application context.
8. **Kiểm tra adapter/template:** bảo đảm repository ghi và reader dùng cùng store instance hoặc cùng backend.
9. **Kiểm tra thao tác sau ghi:** tìm update, delete, clear, cleanup job hoặc event listener có thể đã thay đổi dữ liệu.
10. **Tạo test cô lập:** dùng adapter mới, ID xác định và một keyspace rõ ràng để tái hiện lỗi.

Có thể ghi log chẩn đoán có cấu trúc:

~~~java
log.debug(
    "Saving entityType={}, id={}, idType={}, keyspace={}",
    product.getClass().getName(),
    product.getId(),
    product.getId() == null ? "null" : product.getId().getClass().getName(),
    "products"
);
~~~

Tên keyspace trong log cần lấy từ metadata hoặc cấu hình thực tế của entity, không nên hard-code một giá trị nếu entity sử dụng keyspace động.

## 10. Lưu ý khi nâng cấp hoặc đổi mô hình định danh

Thay đổi tên lớp entity, package hoặc giá trị `@KeySpace` có thể làm keyspace được phân giải khác trước. Thay đổi kiểu ID hoặc quy tắc chuẩn hóa cũng có thể khiến code mới tìm bằng khóa khác với khóa đã ghi trước đó.

Ví dụ:

- Trước đây entity dùng keyspace mặc định theo tên class.
- Sau nâng cấp, class được đổi tên hoặc chuyển sang `@KeySpace("products-v2")`.
- Dữ liệu cũ vẫn nằm ở keyspace cũ nếu adapter/backend không có migration tự động.
- Repository mới đọc keyspace mới và trả về `Optional.empty()`.

Tương tự, chuyển ID từ `Long` sang `String` có thể khiến `42L` và `"42"` trở thành hai khóa khác nhau. Hãy lập kế hoạch migration thay vì giả định Spring Data tự đổi keyspace hoặc chuyển đổi toàn bộ ID đã lưu.

Một quy trình nâng cấp an toàn nên có:

1. Chốt quy tắc keyspace và ID mới.
2. Đọc dữ liệu từ keyspace/ID cũ.
3. Chuyển đổi và kiểm tra va chạm trước khi ghi.
4. Ghi sang keyspace hoặc ID mới.
5. Đối chiếu số lượng và các bản ghi mẫu.
6. Chuyển reader sang định dạng mới.
7. Chỉ xóa dữ liệu cũ sau khi xác nhận có thể rollback hoặc đã có backup phù hợp.

Với Map adapter thuần bộ nhớ, dữ liệu không tồn tại qua restart nếu không có cơ chế persistence riêng; migration chỉ có thể xử lý dữ liệu còn trong store của tiến trình hoặc nguồn dữ liệu khác đã được bảo toàn.

## 11. Kiểm thử ID và khóa trùng

Bài test cơ bản nên xác nhận ID trả về có thể đọc lại:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class ProductIdentityTest {

    @Autowired
    private ProductRepository products;

    @Test
    void savesAndReadsByTheSameId() {
        Product saved = products.save(
            new Product("p-500", "Webcam")
        );

        assertThat(saved.getId()).isEqualTo("p-500");
        assertThat(products.findById(saved.getId())).isPresent();
    }
}
~~~

Nếu cần kiểm tra insert-only và duplicate ID, dùng template/operations:

~~~java
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.dao.DuplicateKeyException;
import org.springframework.data.keyvalue.core.KeyValueOperations;

@SpringBootTest
class DuplicateProductIdTest {

    @Autowired
    private KeyValueOperations operations;

    @Test
    void insertRejectsAnExistingKey() {
        operations.insert("p-501", new Product("p-501", "Loa"));

        assertThatThrownBy(() ->
            operations.insert("p-501", new Product("p-501", "Tai nghe"))
        ).isInstanceOf(DuplicateKeyException.class);
    }
}
~~~

Các test này cần store cô lập hoặc dữ liệu được dọn giữa các lần chạy. Bổ sung trường hợp hai entity cùng keyspace, hai keyspace khác nhau, ID khác runtime type, generated ID và keyspace thay đổi sau migration.

## 12. Checklist trước khi kết luận lỗi

- [ ] Entity có đúng `org.springframework.data.annotation.Id`.
- [ ] Kiểu ID của entity khớp generic ID của repository.
- [ ] ID ổn định, không null sau insert và không bị đổi sau khi lưu.
- [ ] Dùng entity trả về từ `save` hoặc `insert` khi ID có thể được sinh.
- [ ] Hiểu `isNew` chọn insert/update theo `@Version`, `@Id` hoặc `Persistable`.
- [ ] Dùng insert-only khi nghiệp vụ cần từ chối khóa đã tồn tại.
- [ ] Không giả định `save` luôn kiểm tra duplicate như insert.
- [ ] Kiểm tra cặp keyspace + ID và các entity dùng chung keyspace.
- [ ] Dùng cùng keyspace và kiểu entity khi đọc lại.
- [ ] Kiểm tra repository/template có dùng cùng adapter/store.
- [ ] Kiểm tra update, delete, clear hoặc cleanup chạy sau thao tác ghi.
- [ ] Có migration khi thay keyspace, kiểu ID hoặc quy tắc chuẩn hóa.
- [ ] Có integration test cho save/read, generated ID và duplicate insert.

Khi chẩn đoán đúng cặp keyspace và ID, đồng thời hiểu nhánh insert/update của `save()`, bạn có thể phân biệt lỗi mapping, khóa trùng, đọc sai phạm vi và dữ liệu bị ghi đè. Hãy giữ ID ổn định, dùng cùng kiểu dữ liệu ở mọi thao tác và kiểm thử riêng hành vi create-only nếu nghiệp vụ yêu cầu không cho phép ghi đè.

## Tài liệu tham khảo

- [Spring Data KeyValue — Core Concepts](https://docs.spring.io/spring-data/keyvalue/reference/repositories/core-concepts.html)
- [Spring Data KeyValue — KeyValue Operations](https://docs.spring.io/spring-data/keyvalue/reference/keyvalue.html)
- [KeyValueTemplate API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/KeyValueTemplate.html)
- [KeyValueOperations API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/KeyValueOperations.html)
- [SimpleKeyValueRepository API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/repository/support/SimpleKeyValueRepository.html)
- [IdentifierGenerator API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/IdentifierGenerator.html)

