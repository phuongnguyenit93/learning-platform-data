# Phạm vi trùng ID giữa cùng và khác keyspace

Trong Spring Data KeyValue, một ID không nhất thiết phải duy nhất trên toàn bộ ứng dụng. Phạm vi định danh của một entry được xác định bởi **keyspace kết hợp với ID**. Vì vậy, hai entry có cùng ID vẫn có thể tồn tại độc lập nếu chúng thuộc hai keyspace khác nhau; ngược lại, hai đối tượng dùng cùng keyspace và cùng ID sẽ nhắm tới cùng một vị trí lưu trữ theo mô hình KeyValue.

Hiểu đúng phạm vi này giúp tránh ghi đè dữ liệu giữa các entity, thiết kế keyspace cho nhiều loại đối tượng và xác định cách cô lập dữ liệu theo tenant. Bài học sử dụng `MapKeyValueAdapter` để minh họa, đồng thời chỉ ra những điểm cần xác minh khi chuyển sang adapter hoặc backend khác.

## 1. Keyspace và ID phối hợp như thế nào?

Keyspace là không gian tên dùng để nhóm các entry có cùng mục đích hoặc cùng loại dữ liệu. ID xác định một entry bên trong không gian tên đó. Có thể biểu diễn địa chỉ logic của một entry bằng cặp:

```text
(keyspace, ID)
```

Ví dụ:

| Keyspace | ID | Entry được định vị |
|---|---|---|
| `products` | `42` | Sản phẩm có ID 42 |
| `customers` | `42` | Khách hàng có ID 42 |
| `products` | `43` | Một sản phẩm khác |

Hai entry đầu có cùng ID `42`, nhưng khác keyspace nên là hai địa chỉ logic khác nhau. Entry thứ nhất và thứ ba có cùng keyspace nhưng khác ID nên cũng là hai entry khác nhau.

Với adapter Map, có thể hình dung cấu trúc lưu trữ ở mức khái niệm như sau:

```text
store
├── products
│   ├── 42 -> Product(...)
│   └── 43 -> Product(...)
└── customers
    └── 42 -> Customer(...)
```

Sơ đồ này mô tả cách phân vùng theo keyspace và tra cứu theo ID. Adapter hoặc backend khác có thể mã hóa cặp keyspace và ID thành key vật lý theo cách riêng, nhưng ứng dụng cần hiểu rằng keyspace là một phần của phạm vi định danh.

## 2. Trùng ID trong cùng keyspace

Giả sử hai đối tượng đều thuộc keyspace `products` và cùng có ID `42`. Theo mô hình KeyValue, chúng cùng nhắm tới một entry:

```text
(products, 42)
```

Với `MapKeyValueAdapter`, keyspace hoạt động như một vùng chứa các ID. Trong cùng vùng chứa, một ID là một key của Map. Khi thao tác ghi sử dụng lại cùng cặp keyspace và ID, giá trị mới có thể thay thế giá trị đang gắn với key đó. Vì vậy, không thể xem hai đối tượng cùng cặp `(products, 42)` là hai entry độc lập.

Điều này vẫn đúng nếu hai đối tượng có kiểu Java khác nhau nhưng được ánh xạ vào cùng keyspace. Ví dụ, `Product` và `ArchivedProduct` cùng dùng keyspace `products`, đồng thời cùng có ID `42`, thì việc khác class không tự tạo ra một vùng định danh thứ hai. Có nguy cơ ghi đè, đọc nhầm kiểu hoặc lỗi chuyển đổi tùy cách adapter và template xử lý đối tượng.

Ví dụ hai entity có cấu hình dễ gây xung đột:

```java
@KeySpace("products")
class Product {
    @Id
    private String id;
    private String name;
}

@KeySpace("products")
class ArchivedProduct {
    @Id
    private String id;
    private String archivedReason;
}
```

Nếu cả hai entity đều lưu ID `42`, chúng có cùng địa chỉ logic. Nếu cần lưu độc lập, hãy dùng keyspace khác nhau hoặc thiết kế lại ID để phân biệt rõ namespace.

### 2.1. Cùng keyspace, cùng ID, cùng kiểu entity

Đây thường là trường hợp cập nhật một entry đã tồn tại. Ví dụ, sản phẩm `42` được lưu lần đầu với `quantity = 5`, sau đó ứng dụng lưu phiên bản mới với `quantity = 8`. Cả hai lần ghi đều nhắm tới `(products, 42)`.

Hành vi cụ thể khi gọi `insert`, `update` hoặc `save` còn phụ thuộc API được dùng và hợp đồng của adapter. Cần phân biệt thao tác tạo mới với cập nhật, nhưng không nên kỳ vọng cùng một ID trong cùng keyspace sẽ tạo ra một entry thứ hai.

### 2.2. Cùng keyspace, cùng ID, khác kiểu entity

Đây là tình huống rủi ro cao hơn. Nếu hai kiểu entity chia sẻ keyspace, chúng phải chia sẻ quy ước ID và mô hình dữ liệu tương thích. Nếu không có chủ đích chia sẻ namespace, hãy đặt keyspace riêng cho từng loại dữ liệu.

Không nên dựa vào tên class hoặc kiểu generic của repository để giả định adapter tự động tạo namespace riêng. Namespace cần được xác định bởi metadata/keyspace thực tế mà adapter nhận được.

## 3. Cùng ID ở các keyspace khác nhau

Khi keyspace khác nhau, cùng một ID có thể được dùng cho các loại dữ liệu độc lập:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("products")
class Product {
    @Id
    private String id;
    private String name;
}

@KeySpace("customers")
class Customer {
    @Id
    private String id;
    private String displayName;
}
```

Ứng dụng có thể lưu `Product` với ID `42` và `Customer` với ID `42`. Hai địa chỉ là:

```text
(products, 42)
(customers, 42)
```

Đây là hai entry độc lập theo mô hình keyspace. ID không cần duy nhất toàn cục nếu quy tắc của ứng dụng chỉ yêu cầu duy nhất trong từng keyspace.

Điều này cũng cho phép hai miền dữ liệu sử dụng quy tắc ID riêng. Chẳng hạn, sản phẩm có thể dùng SKU làm ID trong keyspace `products`, còn khách hàng dùng mã khách hàng trong keyspace `customers`. Tuy vậy, mỗi keyspace vẫn cần một quy ước ID nhất quán và có phạm vi duy nhất được xác định.

## 4. Ánh xạ keyspace trong Spring Data KeyValue

Spring Data KeyValue sử dụng metadata để xác định keyspace của entity. Annotation `@KeySpace` có thể khai báo tường minh tên keyspace trên kiểu dữ liệu. Thuộc tính `@Id` đánh dấu ID của từng đối tượng.

Ví dụ:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("products")
public class Product {

    @Id
    private String id;

    private String name;
}
```

Ở đây, `products` xác định namespace của `Product`, còn `id` xác định entry trong namespace đó. Nếu không khai báo `@KeySpace`, keyspace có thể được xác định bởi quy tắc mặc định hoặc cấu hình resolver của mapping context. Khi cần kiểm soát rõ phạm vi trùng ID, nên kiểm tra metadata thực tế và khai báo keyspace tường minh thay vì dựa vào giả định về tên mặc định.

Repository khai báo kiểu ID phải khớp với thuộc tính `@Id`:

```java
import org.springframework.data.repository.CrudRepository;

public interface ProductRepository
        extends CrudRepository<Product, String> {
}
```

`ProductRepository.findById("42")` tìm ID trong keyspace gắn với `ProductRepository` và entity `Product`. Nó không phải một phép tìm kiếm ID toàn cục qua tất cả keyspace.

## 5. Ví dụ thao tác qua KeyValueTemplate

Khi dùng template trực tiếp, kiểu entity được truyền vào thao tác đọc giúp xác định metadata/keyspace tương ứng:

```java
import org.springframework.data.keyvalue.core.KeyValueOperations;

void saveAndRead(KeyValueOperations operations,
                 Product product,
                 Customer customer) {

    operations.insert(product);
    operations.insert(customer);

    Product savedProduct =
            operations.findById("42", Product.class);

    Customer savedCustomer =
            operations.findById("42", Customer.class);
}
```

Giả sử cả hai đối tượng có ID `42`, `Product` thuộc keyspace `products` và `Customer` thuộc keyspace `customers`. Hai lệnh đọc sử dụng metadata của từng kiểu để tra cứu trong keyspace tương ứng.

Đoạn mã là ví dụ minh họa luồng thao tác; cần bảo đảm `operations` đã được cấu hình với adapter và mapping context phù hợp. Nếu hai kiểu dùng chung một keyspace, cùng ID sẽ không còn được phân tách chỉ bằng cách truyền hai class khác nhau.

## 6. Keyspace có thể dùng chung giữa nhiều entity không?

Có thể, nhưng chỉ nên làm khi các entity thực sự thuộc cùng một namespace dữ liệu và có quy ước ID tương thích. Việc dùng chung keyspace có nghĩa các entity tham gia chung phạm vi ID. Vì vậy, cần trả lời:

- Các entity có thể có cùng giá trị ID không?
- Nếu cùng ID, chúng có đại diện cho cùng một đối tượng hay hai đối tượng khác nhau?
- Các kiểu value có tương thích với cách đọc và ghi của template không?
- Có cần phân biệt loại entity trong ID hoặc trong cấu trúc value không?
- Repository và query method có thể hoạt động nhất quán trên namespace dùng chung không?

Nếu `Product` và `ArchivedProduct` là hai trạng thái của cùng một thực thể và ID được chia sẻ có chủ đích, có thể thiết kế một mô hình lưu trữ chung với quy tắc chuyển trạng thái rõ ràng. Nếu chúng là hai tập dữ liệu độc lập, keyspace riêng thường dễ hiểu và an toàn hơn.

Không dùng chung keyspace chỉ để giảm số lượng tên namespace. Tên keyspace là một phần của thiết kế dữ liệu và ảnh hưởng đến khả năng cô lập, truy vấn, di chuyển và vận hành.

## 7. Phạm vi ID trong ứng dụng nhiều tenant

Ứng dụng nhiều tenant thường có yêu cầu cùng một mã được phép xuất hiện ở các tenant khác nhau. Ví dụ, hai cửa hàng đều có SKU `COFFEE-250`. Nếu cả hai cùng lưu vào keyspace `products` và dùng SKU làm ID, hai entry có thể xung đột vì cùng địa chỉ `(products, COFFEE-250)`.

Có một số cách thiết kế phổ biến:

### Cách A: Dùng keyspace theo tenant

```text
(tenant-a:products, COFFEE-250)
(tenant-b:products, COFFEE-250)
```

ID được duy nhất trong từng keyspace tenant. Cách này tạo namespace riêng, nhưng cần đánh giá giới hạn số lượng keyspace, quy tắc đặt tên, vòng đời tenant và khả năng truy vấn xuyên tenant của backend.

### Cách B: Ghép tenant vào ID

```text
(products, tenant-a:COFFEE-250)
(products, tenant-b:COFFEE-250)
```

Keyspace giữ nguyên, còn ID mang thông tin phân vùng tenant. Cần quy tắc encode ổn định để tránh va chạm do ký tự phân tách và bảo đảm mọi thao tác tạo, đọc, cập nhật, xóa đều tạo cùng một ID.

### Cách C: Dùng ID kỹ thuật riêng

Mỗi sản phẩm nhận UUID riêng, còn cặp `(tenantId, sku)` được dùng làm khóa nghiệp vụ để tra cứu. Cách này tách định danh lưu trữ khỏi quy tắc nghiệp vụ, nhưng cần cơ chế truy vấn hoặc chỉ mục phù hợp để tìm sản phẩm theo tenant và SKU.

Không có một lựa chọn đúng cho mọi backend. Hãy cân nhắc kiểu truy vấn chính, giới hạn namespace, yêu cầu uniqueness, khả năng di chuyển dữ liệu và cách phân quyền. Keyspace chỉ là cách tổ chức dữ liệu; nó không tự thay thế kiểm tra quyền truy cập tenant. Ứng dụng vẫn phải xác thực tenant ở tầng nghiệp vụ và bảo vệ mọi thao tác đọc/ghi.

## 8. Keyspace không phải ranh giới bảo mật

Việc đặt dữ liệu vào keyspace khác nhau giúp phân vùng và tránh xung đột ID theo namespace. Điều đó không có nghĩa keyspace tạo ra quyền truy cập độc lập hoặc tự ngăn người dùng đọc dữ liệu của tenant khác.

Nếu ứng dụng cho phép client truyền ID hoặc keyspace, không nên tin trực tiếp giá trị đó để quyết định phạm vi truy cập. Hãy lấy tenant từ danh tính đã xác thực, kiểm tra quyền trong service và tạo keyspace/ID từ dữ liệu đã được xác minh. Nếu backend hỗ trợ ACL hoặc phân quyền theo namespace, có thể kết hợp chúng với kiểm tra ở tầng ứng dụng.

## 9. Thay đổi keyspace và di chuyển dữ liệu

Keyspace là một phần của địa chỉ logic. Nếu entity trước đây dùng `products` rồi được đổi sang `catalog-products`, entry cũ không tự động chuyển sang namespace mới. Ứng dụng có thể bắt đầu tìm ở keyspace mới và không còn thấy dữ liệu cũ dù ID không đổi.

Khi đổi keyspace, cần lập kế hoạch di chuyển:

1. Xác định keyspace nguồn và keyspace đích.
2. Đọc hoặc quét dữ liệu nguồn theo API mà adapter hỗ trợ.
3. Ghi từng entry vào keyspace mới, giữ hoặc chuyển đổi ID theo quy tắc đã định.
4. Kiểm tra số lượng, ID trùng và nội dung dữ liệu ở đích.
5. Chuyển luồng đọc/ghi sang keyspace mới theo chiến lược triển khai phù hợp.
6. Chỉ xóa dữ liệu cũ sau khi xác minh không còn thành phần nào cần dùng.

Với dữ liệu lớn hoặc hệ thống đang hoạt động, cần tính tới ghi đồng thời trong thời gian migration, khả năng chạy lại an toàn và đối soát dữ liệu. Không xem việc sửa chuỗi trong `@KeySpace` là một migration dữ liệu.

## 10. Những yếu tố backend cần xác minh

Abstraction KeyValue giúp ứng dụng làm việc theo keyspace và ID, nhưng mỗi adapter có thể có cách biểu diễn và đặc tính vận hành riêng. Khi chuyển từ Map sang backend khác, cần kiểm tra:

- Backend có thực sự tách namespace theo keyspace hay mã hóa keyspace vào key vật lý?
- Keyspace và ID có phân biệt chữ hoa/chữ thường không?
- ID được serialize như thế nào? Hai kiểu ID khác nhau có thể trở thành cùng chuỗi sau serialization không?
- Backend có giới hạn độ dài key, số lượng namespace hoặc ký tự được phép không?
- Ghi trùng một cặp keyspace/ID sẽ thay thế, báo lỗi hay áp dụng chính sách khác?
- Các thao tác kiểm tra tồn tại rồi ghi có nguyên tử không?
- Nhiều instance cùng ghi một cặp keyspace/ID được xử lý như thế nào?
- Query method có tìm trong một keyspace hay có khả năng truy vấn phạm vi rộng hơn?

Đặc biệt, không nên dùng sự khác nhau về kiểu Java như `42L` và `"42"` làm cơ chế phân vùng. Map có thể xem hai object này là hai key khác nhau, nhưng backend khác có thể serialize hoặc chuẩn hóa chúng theo cách khác. Hãy dùng kiểu ID nhất quán và quy tắc encoding rõ ràng.

## 11. Ma trận kiểm thử phạm vi trùng ID

Với adapter Map, hãy xây dựng các trường hợp kiểm thử sau:

| Trường hợp | Keyspace | ID | Kết quả mong đợi ở mức mô hình |
|---|---|---|---|
| A | `products` | `42` | Tạo entry sản phẩm đầu tiên |
| B | `products` | `43` | Entry khác với A |
| C | `customers` | `42` | Entry độc lập với A vì khác keyspace |
| D | `products` | `42` | Nhắm tới cùng entry với A; kiểm tra hành vi ghi trùng của API |
| E | `products` | `42` nhưng kiểu entity khác | Xung đột namespace; không được giả định là entry độc lập |

Trong test, hãy xác minh cả thao tác đọc và ghi. Không chỉ kiểm tra rằng lệnh lưu không ném exception; hãy đọc lại từng cặp keyspace/ID và xác nhận dữ liệu có đúng loại, đúng giá trị. Với trường hợp D và E, xác định rõ adapter đang thay thế, từ chối hay tạo ra lỗi chuyển đổi.

Một test bổ sung hữu ích là tạo hai repository cho hai entity có keyspace khác nhau, cùng ID `42`, rồi xác nhận cả hai đều đọc đúng entry. Sau đó thử cố ý đặt hai entity vào cùng keyspace để thấy vì sao namespace phải được thiết kế rõ ràng.

## 12. Những nhầm lẫn thường gặp

**Cho rằng ID phải duy nhất toàn ứng dụng.** Trong mô hình KeyValue, phạm vi định danh gắn với keyspace. Cùng ID có thể xuất hiện ở keyspace khác nhau.

**Cho rằng khác class thì tự động khác keyspace.** Hai class có thể được cấu hình cùng keyspace. Hãy kiểm tra metadata thực tế thay vì dựa vào tên class.

**Cho rằng cùng ID trong cùng keyspace vẫn tạo hai entry nếu kiểu entity khác nhau.** Cặp keyspace và ID mới là địa chỉ logic; kiểu Java không tự mở rộng namespace.

**Cho rằng `@Id` tạo unique constraint cho mọi thuộc tính.** `@Id` xác định định danh entry. Một thuộc tính nghiệp vụ khác vẫn cần cơ chế bảo vệ tính duy nhất riêng nếu miền yêu cầu.

**Cho rằng keyspace là ranh giới phân quyền.** Keyspace giúp phân vùng dữ liệu nhưng không tự xác thực tenant hay ngăn truy cập trái phép.

**Cho rằng đổi tên keyspace sẽ tự chuyển dữ liệu cũ.** Đổi keyspace làm thay đổi địa chỉ logic; cần migration có kiểm tra và đối soát.

## 13. Bài tập thực hành và checklist

**Bài 1 — Cùng ID, khác keyspace:** tạo `Product` trong keyspace `products` và `Customer` trong keyspace `customers`. Lưu cả hai với ID `42`, sau đó đọc lại qua template hoặc repository tương ứng.

**Bài 2 — Cùng ID, cùng keyspace:** tạo hai kiểu entity dùng chung keyspace `catalog`. Lưu chúng với ID `42`, quan sát kết quả và giải thích vì sao chúng không phải hai entry độc lập.

**Bài 3 — Tenant:** mô hình hóa hai tenant cùng có SKU `COFFEE-250`. Thử ba chiến lược: keyspace theo tenant, ID ghép tenant và UUID kỹ thuật. So sánh khả năng truy vấn và rủi ro va chạm.

**Bài 4 — Đổi keyspace:** đổi keyspace của entity, xác minh entry cũ không tự chuyển sang namespace mới và lập các bước migration.

- [ ] Tôi giải thích được địa chỉ logic `(keyspace, ID)`.
- [ ] Tôi phân biệt được trùng ID trong cùng keyspace và khác keyspace.
- [ ] Tôi hiểu hai entity khác class vẫn có thể xung đột nếu dùng chung keyspace và ID.
- [ ] Tôi biết kiểm tra keyspace thực tế từ metadata hoặc cấu hình mapping.
- [ ] Tôi thiết kế được namespace cho dữ liệu nhiều tenant.
- [ ] Tôi không dùng keyspace thay cho kiểm soát quyền truy cập.
- [ ] Tôi biết thay đổi keyspace cần migration dữ liệu.
- [ ] Tôi đã kiểm thử hành vi trùng ID trên adapter thực tế.

Khi thiết kế Spring Data KeyValue, hãy xem keyspace và ID như hai phần của cùng một địa chỉ lưu trữ. Quy tắc này cho phép tái sử dụng ID ở các namespace độc lập, đồng thời cảnh báo rằng mọi entity chia sẻ một keyspace cũng chia sẻ phạm vi va chạm ID. Thiết kế namespace tường minh, kiểm thử trường hợp trùng và xác minh hành vi backend sẽ giúp dữ liệu được định danh nhất quán khi ứng dụng mở rộng.
