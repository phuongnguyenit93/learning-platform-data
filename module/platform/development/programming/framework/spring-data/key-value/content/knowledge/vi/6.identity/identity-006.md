# Truyền ID tường minh khi thao tác với KeyValueTemplate

Trong Spring Data KeyValue, một entity được định vị bằng key trong một keyspace. Khi dùng repository hoặc các thao tác template tự suy ra metadata, Spring Data lấy keyspace từ cấu hình entity và lấy ID từ thuộc tính được đánh dấu bằng `@Id`. Tuy nhiên, có những luồng xử lý cần chỉ định rõ keyspace và ID tại thời điểm ghi. `KeyValueOperations`, được triển khai bởi `KeyValueTemplate`, cung cấp overload cho phép truyền các giá trị này tường minh.

ID tường minh hữu ích khi ứng dụng đã có định danh từ hệ thống khác, cần dùng một key ổn định theo quy tắc nghiệp vụ hoặc muốn thể hiện rõ vị trí lưu trữ ngay tại lời gọi. Khi sử dụng cách này, cần giữ nhất quán giữa ID trong entity, key được truyền vào template và keyspace mà các thao tác đọc/xóa sử dụng.

## ID, key và keyspace

Ba khái niệm này có quan hệ gần nhau nhưng có vai trò riêng:

| Khái niệm | Ý nghĩa |
|---|---|
| ID của entity | Thuộc tính định danh trong mô hình đối tượng, thường được đánh dấu bằng `@Id` |
| Key | Giá trị được adapter dùng để định vị một value trong keyspace |
| Keyspace | Không gian tên nhóm các value cùng loại hoặc cùng phạm vi lưu trữ |

Địa chỉ logic của một entity là cặp `(keyspace, key)`. Ví dụ, sản phẩm có ID `p-100` trong keyspace `products` được định vị bằng `(products, p-100)`. Hai entity có cùng key nhưng thuộc hai keyspace khác nhau có thể là hai bản ghi khác nhau; hai entity cùng keyspace và cùng key sẽ nhắm đến cùng một vị trí lưu trữ.

Trong cấu hình thông thường, metadata giúp Spring Data suy ra keyspace và ID. Khi gọi overload có ID tường minh, mã ứng dụng chỉ định trực tiếp key dùng cho thao tác ghi. Vì vậy, hãy xem giá trị ID truyền vào là một phần của hợp đồng lưu trữ và quản lý nó như định danh ổn định.

## Entity và metadata định danh

Ví dụ entity sản phẩm khai báo keyspace và ID:

```java
import java.math.BigDecimal;

import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("products")
public class Product {

    @Id
    private String id;

    private String name;
    private BigDecimal price;

    public Product(String id, String name, BigDecimal price) {
        this.id = id;
        this.name = name;
        this.price = price;
    }

    public String getId() {
        return id;
    }

    // Getter và setter cho các thuộc tính còn lại được lược bỏ.
}
```

`@Id` đánh dấu thuộc tính định danh của entity. `@KeySpace("products")` cung cấp keyspace cho entity khi các thao tác sử dụng metadata. Ví dụ này dùng kiểu ID `String` để thể hiện rõ key như `p-100`; ứng dụng cũng có thể chọn kiểu khác nếu adapter và quy tắc mapping hỗ trợ.

ID nên ổn định trong suốt vòng đời bản ghi. Không nên dùng một thuộc tính có thể thay đổi thường xuyên như tên hiển thị làm ID, vì đổi giá trị đó có thể khiến ứng dụng ghi vào một key khác và để lại dữ liệu ở key cũ.

## Khai báo KeyValueOperations

`KeyValueTemplate` triển khai interface `KeyValueOperations`. Service có thể phụ thuộc vào interface để sử dụng các thao tác key–value:

```java
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.stereotype.Service;

@Service
public class ProductStore {

    private final KeyValueOperations operations;

    public ProductStore(KeyValueOperations operations) {
        this.operations = operations;
    }
}
```

Bean `KeyValueOperations` cần được cấu hình với adapter mà ứng dụng đang sử dụng. Ví dụ, cấu hình Map có thể cung cấp một `KeyValueTemplate` sử dụng `MapKeyValueAdapter`. Việc truyền ID tường minh không thay đổi adapter hoặc làm cho dữ liệu trong Map trở nên bền vững; nó chỉ làm rõ key được sử dụng trong thao tác.

## Ghi entity với keyspace và ID tường minh

`KeyValueOperations` cung cấp overload `insert(object, keyspace, id)` và `update(object, keyspace, id)`. Tham số keyspace xác định namespace, còn tham số ID xác định key trong namespace đó.

```java
import java.math.BigDecimal;

import org.springframework.stereotype.Service;
import org.springframework.data.keyvalue.core.KeyValueOperations;

@Service
public class ProductStore {

    private static final String PRODUCT_KEYSPACE = "products";

    private final KeyValueOperations operations;

    public ProductStore(KeyValueOperations operations) {
        this.operations = operations;
    }

    public Product create(String id, String name, BigDecimal price) {
        Product product = new Product(id, name, price);

        return operations.insert(product, PRODUCT_KEYSPACE, id);
    }

    public Product change(Product product) {
        return operations.update(
                product,
                PRODUCT_KEYSPACE,
                product.getId()
        );
    }
}
```

Trong lời gọi `insert`, ứng dụng truyền cả object, keyspace và ID. Lời gọi `update` cũng chỉ rõ cùng keyspace và ID để thao tác nhắm đến cùng vị trí. Việc đặt tên hằng số cho keyspace giúp tránh gõ sai namespace ở nhiều nơi.

Tên `insert` và `update` thể hiện ý định của ứng dụng. Cách adapter xử lý key đã tồn tại hoặc chưa tồn tại phụ thuộc hợp đồng và implementation của adapter. Không nên tự suy ra rằng mọi adapter đều áp dụng quy tắc ràng buộc duy nhất như cơ sở dữ liệu quan hệ. Nếu nghiệp vụ yêu cầu từ chối ID trùng, hãy xác minh hành vi của backend hoặc thực hiện kiểm tra/đồng bộ phù hợp với mức đồng thời của ứng dụng.

## Đọc và xóa theo ID

Khi đọc entity, thao tác `findById` nhận ID và kiểu entity. Keyspace được xác định từ metadata của kiểu entity, vì vậy keyspace được dùng khi ghi tường minh phải tương ứng với keyspace mà metadata/resolver của entity cung cấp.

```java
public Product find(String id) {
    return operations.findById(id, Product.class);
}

public void remove(String id) {
    operations.delete(id, Product.class);
}
```

Trong ví dụ, `Product` khai báo `@KeySpace("products")`, trùng với `PRODUCT_KEYSPACE` được truyền khi ghi. Nhờ đó, thao tác đọc và xóa theo kiểu entity sẽ định vị đúng keyspace. Nếu ghi vào một keyspace tùy ý khác với keyspace được phân giải từ entity, các thao tác đọc/xóa dựa trên metadata có thể tìm ở namespace khác. Khi cần keyspace tùy biến, phải cấu hình resolver và cách truy cập tương ứng thay vì chỉ thay chuỗi ở một lời gọi ghi.

## ID tường minh và ID trong object phải nhất quán

Giả sử entity có `product.getId() == "p-100"` nhưng ứng dụng gọi:

```java
operations.insert(product, "products", "external-900");
```

Lúc này, key được truyền vào lời gọi là `external-900`. Không nên mặc định rằng template sẽ tự sửa thuộc tính `product.id` thành giá trị đó. Nếu object vẫn mang ID `p-100`, mã ứng dụng có thể gặp hai định danh khác nhau: key thực tế dùng để lưu và ID được đọc từ entity. Điều này làm cho các thao tác đọc, cập nhật, xóa hoặc trả dữ liệu cho client trở nên khó dự đoán.

Quy tắc an toàn là dùng cùng một giá trị cho ID của entity và tham số ID tường minh:

```java
String id = product.getId();
operations.insert(product, "products", id);
Product loaded = operations.findById(id, Product.class);
```

Nếu hệ thống ngoài cấp định danh, hãy gán định danh đó vào entity trước khi lưu rồi truyền cùng giá trị vào template. Nếu ứng dụng chủ ý dùng storage key khác domain ID, cần mô hình hóa rõ quan hệ giữa hai giá trị, giữ một nơi chịu trách nhiệm ánh xạ và bảo đảm mọi thao tác sau đó đều dùng đúng storage key.

## Chọn kiểu ID và quy tắc tạo ID

ID có thể là chuỗi, số hoặc một kiểu định danh khác mà adapter hỗ trợ. Việc chọn kiểu cần xét cách tạo, cách serialize và khả năng giữ nguyên giá trị khi đọc lại.

- **ID từ nghiệp vụ:** dễ đọc và thuận tiện tích hợp hệ thống ngoài, nhưng cần bảo đảm không trùng trong keyspace.
- **UUID:** giảm khả năng va chạm khi nhiều instance cùng tạo ID mà không cần một bộ đếm tập trung.
- **ID tăng dần:** dễ sắp xếp và ngắn gọn, nhưng cần một cơ chế cấp phát an toàn khi có nhiều instance.
- **ID ghép:** có thể biểu diễn nhiều thành phần nghiệp vụ, nhưng cần quy tắc mã hóa ổn định để tránh va chạm do nối chuỗi không phân biệt ranh giới.

Ví dụ, nếu ghép mã cửa hàng và mã sản phẩm, chuỗi `AB-12` có thể mơ hồ nếu từng thành phần cho phép chứa dấu gạch ngang. Có thể dùng định dạng có phân tách/escape rõ ràng hoặc một cấu trúc mã hóa ổn định. Không thay đổi thuật toán tạo ID khi dữ liệu đã tồn tại nếu chưa có kế hoạch di trú key.

## Những lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Đọc không thấy entity vừa ghi | Ghi vào keyspace khác với keyspace metadata dùng khi đọc | Đồng bộ keyspace tường minh với `@KeySpace` hoặc resolver |
| Cập nhật tạo thêm vị trí dữ liệu | ID truyền vào khi update khác ID dùng lúc insert | Dùng một nguồn ID nhất quán |
| Entity trả về có ID khác storage key | Tham số ID tường minh khác thuộc tính `@Id` | Gán ID vào entity trước khi ghi hoặc quản lý ánh xạ riêng |
| Hai entity ghi đè nhau | Trùng cặp `(keyspace, id)` | Thiết kế quy tắc ID duy nhất trong từng keyspace |
| ID thay đổi làm mất khả năng tìm bản ghi cũ | Dùng thuộc tính có thể thay đổi làm ID hoặc đổi thuật toán tạo ID | Giữ ID ổn định và lập kế hoạch di trú |
| Nghĩ rằng insert luôn từ chối ID trùng | Giả định ngữ nghĩa từ tên phương thức | Kiểm tra hành vi adapter/backend và bổ sung bảo vệ cần thiết |

Một cặp `(keyspace, id)` là đơn vị định vị bản ghi. Khi điều tra dữ liệu bị ghi đè hoặc không tìm thấy, hãy kiểm tra cả hai thành phần thay vì chỉ kiểm tra giá trị ID.

## Kiểm thử thao tác ID tường minh

Một kiểm thử tích hợp nên xác nhận toàn bộ vòng đời cơ bản trên adapter đang dùng:

1. Tạo entity có ID đã biết, ví dụ `p-100`.
2. Gọi `insert(entity, "products", "p-100")`.
3. Đọc lại bằng `findById("p-100", Product.class)`.
4. Thay đổi một thuộc tính rồi gọi `update(entity, "products", "p-100")`.
5. Đọc lại để xác nhận cập nhật được nhìn thấy.
6. Xóa theo ID và xác nhận bản ghi không còn.
7. Thử ID trùng, ID khác với thuộc tính `@Id`, keyspace sai và ID không tồn tại để quan sát hành vi thực tế của adapter.

Với Map adapter, các kiểm thử này xác nhận hành vi trong cùng tiến trình. Chúng không chứng minh dữ liệu tồn tại sau khi ứng dụng khởi động lại hoặc được chia sẻ giữa các instance. Những yêu cầu đó cần được kiểm tra với backend có đặc tính lưu trữ tương ứng.

## Kết luận

Truyền ID tường minh qua `KeyValueTemplate` giúp ứng dụng kiểm soát rõ keyspace và key được dùng khi ghi entity. Để các thao tác ghi, đọc và xóa nhất quán, keyspace phải khớp với metadata được dùng khi định vị entity và ID tường minh nên đồng nhất với thuộc tính `@Id`. Hãy thiết kế ID ổn định, xác minh ngữ nghĩa insert/update của adapter và kiểm thử các trường hợp trùng ID, sai keyspace cùng thay đổi định danh trước khi đưa cấu hình vào sử dụng.
