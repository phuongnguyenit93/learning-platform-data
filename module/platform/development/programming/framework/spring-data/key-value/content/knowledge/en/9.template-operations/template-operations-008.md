# Xóa theo đối tượng hoặc theo ID và kiểu dữ liệu

Spring Data KeyValue cung cấp hai cách xóa dữ liệu qua `KeyValueOperations` (được triển khai bởi `KeyValueTemplate`): truyền trực tiếp đối tượng cần xóa hoặc truyền **ID cùng kiểu entity**. Hai cách gọi cùng hướng tới việc xác định một entry, nhưng chúng cung cấp thông tin đầu vào khác nhau. Khi xóa theo đối tượng, template lấy thông tin định danh và kiểu dữ liệu từ entity. Khi xóa theo ID, bạn phải truyền kiểu entity để Spring Data xác định metadata và keyspace tương ứng.

Điểm quan trọng là ID không phải lúc nào cũng duy nhất trên toàn bộ kho. Một ID có thể xuất hiện ở nhiều keyspace. Vì vậy, chỉ truyền ID là chưa đủ để xác định entry cần xóa; kiểu dữ liệu giúp xác định namespace mà entry thuộc về. Bài này trình bày cách chọn API, các trường hợp dễ xóa nhầm và cách kiểm thử hành vi xóa với Map adapter.

## 1. Hai cách xóa của KeyValueOperations

`KeyValueTemplate` cung cấp API `KeyValueOperations`. Hai dạng thao tác cần phân biệt là:

```java
operations.delete(entity);

operations.delete(id, EntityType.class);
```

| Cách gọi | Thông tin đầu vào | Cách xác định entry |
|---|---|---|
| `delete(entity)` | Một object entity | Dựa vào kiểu entity và thuộc tính ID được mapping từ object đó. |
| `delete(id, EntityType.class)` | ID và class của entity | Dựa vào ID được cung cấp cùng metadata của kiểu entity để xác định keyspace. |

Hai cách gọi không phải hai chính sách xóa khác nhau. Chúng là hai cách cung cấp thông tin để template xác định địa chỉ logic của entry. Với mô hình KeyValue, địa chỉ này gắn với keyspace và ID.

## 2. Xóa bằng đối tượng

Khi đã có entity cần xóa, có thể truyền trực tiếp object cho template:

```java
import org.springframework.data.keyvalue.core.KeyValueOperations;

void removeProduct(KeyValueOperations operations, Product product) {
    operations.delete(product);
}
```

Giả sử entity được ánh xạ như sau:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("products")
public class Product {

    @Id
    private String id;

    private String name;

    // Constructor, getter và setter được lược bỏ.
}
```

Khi nhận `Product`, template có thể dùng metadata của kiểu `Product` để xác định keyspace `products`, đồng thời đọc thuộc tính `@Id` để lấy ID. Nếu object đại diện cho sản phẩm có ID `p-42`, entry được nhắm tới là:

```text
(products, p-42)
```

Object truyền vào không cần phải là chính instance đang được giữ trong Map. Điều quan trọng là kiểu entity và giá trị định danh của nó phải đủ để xác định đúng entry theo mapping. Vì thế, một object được dựng lại từ request hoặc đọc từ nơi khác nhưng mang cùng ID vẫn có thể nhắm tới entry đó.

### 2.1. Nội dung các thuộc tính khác không phải điều kiện so khớp

Không nên hiểu `delete(entity)` là tìm một object có toàn bộ field giống hệt object được truyền vào rồi mới xóa. Trong mô hình KeyValue, thao tác xóa được định vị theo thông tin keyspace và ID. Các field như `name`, `quantity` hoặc `description` không thay thế vai trò của `@Id`.

Ví dụ, object truyền vào có thể chứa tên cũ nhưng cùng ID với entry hiện tại. Nếu template xác định được cùng cặp keyspace/ID, entry đó vẫn là mục tiêu xóa. Do đó, hãy xác nhận ID trước khi gọi `delete(entity)`.

## 3. Xóa bằng ID và kiểu dữ liệu

Nếu không có entity trong tay, có thể xóa trực tiếp theo ID và class:

```java
void removeProduct(KeyValueOperations operations, String productId) {
    operations.delete(productId, Product.class);
}
```

Với `productId = "p-42"`, template sử dụng metadata của `Product` để xác định keyspace, sau đó xóa entry tương ứng với ID `p-42`.

Cách này hữu ích khi service chỉ nhận ID từ request hoặc một sự kiện nghiệp vụ, và không cần đọc entity trước khi xóa. Nó tránh một lượt đọc không cần thiết nếu quy trình chỉ yêu cầu xóa theo định danh.

Tham số `Class` là bắt buộc về mặt ý nghĩa vì ID có thể trùng giữa các keyspace. Ví dụ:

```text
(products, 42)  -> Product
(customers, 42) -> Customer
```

Lệnh `delete("42", Product.class)` chỉ định namespace của `Product`. Lệnh `delete("42", Customer.class)` chỉ định namespace của `Customer`. Hai lệnh nhắm tới hai entry khác nhau dù ID giống nhau.

Nếu chỉ có chuỗi `"42"` mà không biết entity type, template không có đủ thông tin để suy ra keyspace một cách an toàn. Hãy giữ loại dữ liệu trong hợp đồng service hoặc chuyển ID cùng loại entity qua ranh giới gọi hàm.

## 4. So sánh với thao tác xóa qua Repository

Repository gắn với một entity type cụ thể, nên các phương thức xóa không cần truyền thêm class:

```java
import org.springframework.data.repository.CrudRepository;

public interface ProductRepository
        extends CrudRepository<Product, String> {
}
```

```java
productRepository.delete(product);
productRepository.deleteById("p-42");
```

| API | Cách xác định entity type | Khi phù hợp |
|---|---|---|
| `operations.delete(entity)` | Từ kiểu của object | Đã có entity và muốn thao tác qua template. |
| `operations.delete(id, Product.class)` | Class được truyền tường minh | Chỉ có ID nhưng cần xóa bằng template. |
| `repository.delete(entity)` | Từ entity type mà repository quản lý | Service đang sử dụng repository cho một miền cụ thể. |
| `repository.deleteById(id)` | Từ entity type của repository | Chỉ có ID và đã biết repository tương ứng. |

Repository giúp đóng gói entity type trong abstraction theo miền. Template linh hoạt hơn khi một thành phần cần thao tác với nhiều kiểu entity hoặc muốn sử dụng API KeyValue trực tiếp.

## 5. Chọn đúng keyspace khi ID bị trùng

Giả sử ứng dụng có hai entity:

```java
@KeySpace("products")
class Product {
    @Id
    private String id;
}

@KeySpace("customers")
class Customer {
    @Id
    private String id;
}
```

Hai entry sau có thể cùng tồn tại:

```text
(products, 42)
(customers, 42)
```

Để xóa sản phẩm:

```java
operations.delete("42", Product.class);
```

Để xóa khách hàng:

```java
operations.delete("42", Customer.class);
```

Không thay `Product.class` bằng `Customer.class` chỉ vì ID có cùng giá trị. Sai entity type có thể khiến thao tác nhắm vào keyspace khác và để lại entry bạn thực sự muốn xóa. Đây là lý do tham số class là một phần của định danh thao tác, không phải tham số phụ để Java suy luận kiểu trả về.

## 6. Điều kiện để xóa theo đối tượng thành công

Khi dùng `delete(entity)`, hãy kiểm tra:

- Object khác `null` và có kiểu phù hợp với metadata mapping.
- Thuộc tính được đánh dấu `@Id` có giá trị hợp lệ.
- Entity được ánh xạ vào đúng keyspace.
- ID có cùng kiểu và cách biểu diễn với ID đã dùng khi lưu.
- Object không bị nhầm với entity type khác có keyspace hoặc quy tắc ID riêng.

Nếu ID bị thiếu, template không thể xác định chính xác entry cần xóa. Cách hệ thống phản hồi trong trường hợp ID `null`, entity không được mapping hoặc entry không tồn tại có thể phụ thuộc phiên bản và adapter. Hãy kiểm tra hành vi thực tế bằng test thay vì giả định tất cả adapter đều ném cùng một exception hoặc đều im lặng.

## 7. Rủi ro khi xóa bằng object cũ hoặc stale object

Một entity đã đọc trước đó có thể trở thành stale object nếu dữ liệu được cập nhật ở nơi khác. Tuy nhiên, nếu lệnh xóa chỉ dựa trên keyspace và ID, nội dung field cũ không bảo vệ entry mới khỏi bị xóa.

Ví dụ:

1. Service A đọc Product có ID `p-42`, tên `Coffee`.
2. Service B cập nhật cùng ID thành tên `Premium Coffee`.
3. Service A vẫn giữ object cũ và gọi `operations.delete(staleProduct)`.
4. Nếu thao tác định vị theo cùng keyspace/ID, entry hiện tại có thể bị xóa dù object của A chứa dữ liệu cũ.

Vì vậy, không nên dùng object cũ như một bằng chứng rằng bản ghi chưa thay đổi. Nếu nghiệp vụ cần xóa có điều kiện, ví dụ chỉ xóa khi version vẫn là `3` hoặc trạng thái vẫn là `DRAFT`, hãy đọc/kiểm tra điều kiện và thực hiện thao tác có kiểm soát phù hợp với khả năng nguyên tử của backend. API xóa cơ bản không tự cung cấp optimistic locking hay compare-and-delete.

## 8. Xóa không đồng nghĩa với xóa vật lý trên mọi backend

`delete` diễn đạt ý định xóa một entry qua abstraction KeyValue. Cách backend thực hiện có thể khác nhau:

- Map adapter có thể loại bỏ entry khỏi cấu trúc Map trong bộ nhớ.
- Backend từ xa có thể gửi lệnh xóa tới dịch vụ lưu trữ.
- Một hệ thống khác có thể dùng tombstone, soft delete hoặc cơ chế đánh dấu xóa theo thiết kế adapter.

Không nên suy ra rằng gọi `delete` sẽ xóa sạch mọi bản sao, cache, bản backup hoặc lịch sử của dữ liệu. Hợp đồng của adapter và backend quyết định phạm vi thực tế. Nếu ứng dụng cần xóa dữ liệu theo chính sách lưu trữ hoặc tuân thủ, cần kiểm tra toàn bộ đường đi dữ liệu và cơ chế của backend.

Với Map adapter, xóa entry chỉ thay đổi trạng thái trong bộ nhớ của tiến trình. Nó không phải thao tác ghi bền vững và cũng không ảnh hưởng đến một Map khác hoặc một ApplicationContext độc lập đang giữ store riêng.

## 9. Hành vi khi entry không tồn tại

Một thao tác xóa có thể được gọi với ID chưa từng được lưu hoặc đã bị xóa trước đó. Đây là trường hợp cần được xác định trong hợp đồng ứng dụng:

- Nếu API được dùng theo hướng idempotent, gọi xóa nhiều lần có thể được xem là cùng một kết quả cuối: entry không tồn tại.
- Một adapter hoặc backend có thể báo lỗi hay trả kết quả khác khi không tìm thấy entry.
- Nếu cần phân biệt “đã xóa” với “không tồn tại”, ứng dụng cần API kiểm tra hoặc kết quả thao tác phù hợp, đồng thời cân nhắc race condition giữa kiểm tra và xóa.

Không nên viết logic nghiệp vụ dựa vào giả định rằng mọi implementation của `KeyValueOperations` xử lý missing ID giống nhau. Hãy đọc hợp đồng API và kiểm thử adapter đang dùng.

## 10. Ví dụ service với hai lựa chọn xóa

Service dưới đây minh họa hai cách nhận đầu vào. Constructor injection giúp dependency rõ ràng:

```java
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.stereotype.Service;

@Service
class ProductRemovalService {

    private final KeyValueOperations operations;

    ProductRemovalService(KeyValueOperations operations) {
        this.operations = operations;
    }

    void remove(Product product) {
        operations.delete(product);
    }

    void removeById(String productId) {
        operations.delete(productId, Product.class);
    }
}
```

Trong ứng dụng có nhiều `KeyValueOperations` bean, hãy dùng `@Qualifier` để inject đúng template. Với một service chỉ thao tác `Product`, repository có thể diễn đạt ý định miền rõ hơn; dùng template trực tiếp khi cần thao tác chung hoặc cần kiểm soát API KeyValue ở tầng hạ tầng.

Trước khi gọi hai phương thức trên, tầng nghiệp vụ nên xác thực quyền xóa và kiểm tra điều kiện cần thiết. Không để client tự quyết định entity class hoặc keyspace tùy ý, đặc biệt trong ứng dụng nhiều tenant.

## 11. Kiểm thử phạm vi xóa

Với Map adapter, hãy kiểm thử cả hai overload và tình huống ID trùng giữa keyspace:

| Trường hợp | Dữ liệu ban đầu | Thao tác | Kết quả cần xác minh |
|---|---|---|---|
| Xóa theo object | `Product` ở `(products, 42)` | `delete(product)` | Product không còn được tìm thấy. |
| Xóa theo ID/type | `Product` ở `(products, 42)` | `delete("42", Product.class)` | Product không còn được tìm thấy. |
| ID trùng keyspace | Product và Customer đều ID `42` | Xóa `Product.class` | Customer ở keyspace khác vẫn còn. |
| Sai type | Product và Customer đều ID `42` | Xóa với `Customer.class` | Chỉ entry trong keyspace Customer bị nhắm tới. |
| Entity thiếu ID | Object Product không có ID hợp lệ | `delete(product)` | Xác minh lỗi hoặc hành vi theo adapter, không giả định. |
| Không tồn tại | Không có entry cho ID | Xóa theo ID/type | Xác minh hợp đồng khi entry vắng mặt. |
| Object cũ | Đã đọc entity rồi dữ liệu được cập nhật | Xóa bằng object cũ | Xác minh thao tác có định vị chỉ theo ID hay có kiểm tra version. |

Ví dụ test khung:

```java
@Test
void deleteByIdAndTypeOnlyRemovesTheSelectedKeyspace() {
    Product product = new Product("42", "Coffee");
    Customer customer = new Customer("42", "An");

    operations.insert(product);
    operations.insert(customer);

    operations.delete("42", Product.class);

    assertNull(operations.findById("42", Product.class));
    assertNotNull(operations.findById("42", Customer.class));
}
```

Đây là khung minh họa; cần tạo context và adapter dùng chung cho cả thao tác ghi, xóa và đọc. Tùy phiên bản API, cách biểu diễn kết quả không tìm thấy có thể là `null` hoặc một kiểu wrapper ở tầng repository; điều chỉnh assertion theo chữ ký thực tế. Mục tiêu của test là chứng minh entity type chọn đúng keyspace.

## 12. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách xử lý |
|---|---|---|
| Chỉ truyền ID nhưng không có entity type | Không đủ thông tin để xác định keyspace khi dùng template | Dùng `delete(id, Entity.class)` hoặc repository gắn với entity type. |
| Truyền nhầm class | Xóa entry ở keyspace khác hoặc không xóa entry mong muốn | Kiểm tra entity type và metadata mapping. |
| Dùng object stale để xóa | Có thể xóa phiên bản mới hơn của cùng ID | Kiểm tra version/trạng thái hoặc dùng thao tác có điều kiện được backend hỗ trợ. |
| Cho rằng template so sánh toàn bộ field | Đánh giá sai phạm vi của thao tác xóa | Xác định entry bằng keyspace và ID. |
| Không kiểm tra ID null | Không thể xác định entry đáng tin cậy | Validate ID trước khi gọi delete. |
| Cho rằng delete luôn là hard delete | Hiểu sai hành vi backend hoặc cache | Kiểm tra hợp đồng adapter và chính sách lưu trữ. |
| Cho rằng delete không tồn tại luôn thành công im lặng | Có thể bỏ qua lỗi backend hoặc khác biệt implementation | Kiểm thử missing-entry behavior và xử lý kết quả rõ ràng. |

## 13. Bài tập và checklist

**Bài 1 — Xóa bằng object:** lưu Product, đọc lại rồi gọi `operations.delete(product)`. Xác nhận entry không còn trong keyspace `products`.

**Bài 2 — Xóa bằng ID/type:** xóa cùng Product bằng `operations.delete("p-42", Product.class)`. So sánh số lượt đọc và thông tin cần có giữa hai cách.

**Bài 3 — ID trùng keyspace:** lưu Product và Customer cùng ID `42`; xóa Product bằng class tương ứng và xác nhận Customer vẫn còn.

**Bài 4 — Object cũ:** đọc Product, cập nhật nó qua một luồng khác, sau đó thử xóa bằng object cũ. Ghi lại hành vi và đề xuất cách bảo vệ nếu cần kiểm tra version.

**Bài 5 — Repository:** so sánh `repository.delete(entity)` và `repository.deleteById(id)` với hai phương thức của template. Giải thích vì sao repository không cần tham số class bổ sung.

- [ ] Tôi giải thích được sự khác nhau giữa `delete(entity)` và `delete(id, Entity.class)`.
- [ ] Tôi hiểu entity type giúp xác định keyspace.
- [ ] Tôi biết ID giống nhau vẫn có thể thuộc các entry khác nhau ở keyspace khác nhau.
- [ ] Tôi hiểu xóa theo object không nhất thiết so sánh mọi thuộc tính.
- [ ] Tôi nhận diện được rủi ro xóa bằng stale object.
- [ ] Tôi xác minh được hành vi khi ID null hoặc entry không tồn tại.
- [ ] Tôi phân biệt xóa qua abstraction với hard delete và độ bền dữ liệu.
- [ ] Tôi đã kiểm thử cả hai cách xóa với adapter thực tế.

Hãy chọn overload dựa trên dữ liệu bạn đang có: dùng `delete(entity)` khi đã có entity hợp lệ; dùng `delete(id, Entity.class)` khi chỉ có ID nhưng biết rõ kiểu dữ liệu. Trong cả hai trường hợp, hãy kiểm tra đúng keyspace và ID trước khi xóa. Điều này đặc biệt quan trọng khi ứng dụng có nhiều entity hoặc nhiều tenant có thể dùng chung một giá trị ID.
