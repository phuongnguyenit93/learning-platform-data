# Kiểm tra tồn tại bằng existsById và đếm bằng count

Khi làm việc với repository trong Spring Data KeyValue, hai thao tác thường dùng để kiểm tra trạng thái dữ liệu là `existsById(id)` và `count()`. `existsById` trả lời câu hỏi một entity có tồn tại theo ID trong phạm vi repository hay không; `count` trả về số lượng entity mà repository quản lý. Cả hai là các phương thức kế thừa từ `CrudRepository`, vì vậy bạn có thể sử dụng chúng mà không cần tự khai báo lại trong interface repository.

Hai phương thức này cung cấp thông tin tổng quát về dữ liệu. Chúng không thay thế việc đọc entity, không tự tạo ràng buộc duy nhất và không bảo đảm một kết quả vẫn đúng sau khi có thao tác ghi đồng thời. Bài này giải thích cách sử dụng, phạm vi theo entity/keyspace, cách kiểm thử và những giới hạn cần tính đến khi dùng Map adapter hoặc backend khác.

## 1. Repository kế thừa existsById và count từ đâu?

Một repository cơ bản có thể khai báo như sau:

```java
import org.springframework.data.repository.CrudRepository;

public interface ProductRepository
        extends CrudRepository<Product, String> {
}
```

`CrudRepository` cung cấp các thao tác CRUD phổ biến, trong đó có:

```java
boolean existsById(String id);
long count();
```

Kiểu ID trong `CrudRepository<Product, String>` phải khớp với kiểu thuộc tính được đánh dấu `@Id` trong `Product`. Nếu entity dùng `UUID` làm ID, repository cần khai báo `CrudRepository<Product, UUID>`.

Ví dụ entity:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("products")
public class Product {

    @Id
    private String id;

    private String name;
    private int quantity;

    // Constructor, getter và setter được lược bỏ.
}
```

`@KeySpace("products")` xác định namespace của entity; `@Id` xác định ID của từng entry. Repository được gắn với `Product`, vì vậy các thao tác theo ID và đếm được thực hiện trong phạm vi dữ liệu mà repository này quản lý.

## 2. Kiểm tra tồn tại bằng existsById

`existsById(id)` trả về `true` nếu repository tìm thấy entity với ID được truyền vào và `false` nếu không tìm thấy.

```java
boolean exists = productRepository.existsById("p-42");

if (exists) {
    System.out.println("Sản phẩm đã tồn tại");
} else {
    System.out.println("Chưa có sản phẩm này");
}
```

Kết quả là một giá trị boolean, không phải entity. Đây là lựa chọn phù hợp khi ứng dụng chỉ cần biết một ID có hiện diện hay không và không cần sử dụng nội dung của đối tượng.

### 2.1. existsById khác findById như thế nào?

| Phương thức | Kết quả | Dùng khi |
|---|---|---|
| `existsById(id)` | `boolean` | Chỉ cần biết entity có tồn tại hay không. |
| `findById(id)` | `Optional<Entity>` | Cần lấy entity để đọc thuộc tính hoặc xử lý nghiệp vụ. |

Ví dụ:

```java
if (productRepository.existsById("p-42")) {
    // Chỉ cần kiểm tra trạng thái tồn tại.
}

Product product = productRepository.findById("p-42")
        .orElseThrow(() -> new IllegalArgumentException("Product not found"));
```

Nếu cần dùng dữ liệu của entity, gọi `findById` trực tiếp thường hợp lý hơn việc gọi `existsById` rồi gọi tiếp `findById`, vì cách thứ hai có thể tạo hai lượt truy cập và trạng thái có thể thay đổi giữa hai lần gọi.

### 2.2. Kiểm tra tồn tại trong phạm vi repository và keyspace

ID không nhất thiết duy nhất trên toàn ứng dụng. Giả sử có hai entity:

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

Nếu cả Product và Customer đều có ID `42`, chúng thuộc hai địa chỉ logic khác nhau:

```text
(products, 42)
(customers, 42)
```

`productRepository.existsById("42")` kiểm tra trong phạm vi repository Product; `customerRepository.existsById("42")` kiểm tra trong phạm vi repository Customer. Kết quả của một repository không đại diện cho toàn bộ keyspace của ứng dụng.

Điều này cũng có nghĩa cùng một giá trị ID có thể cho kết quả `true` ở nhiều repository khác nhau. Hãy xác định rõ entity type và keyspace khi diễn giải kết quả.

### 2.3. Kiểm tra ID null

ID truyền vào cần hợp lệ và khác `null`. Hợp đồng repository của Spring Data quy định ID không được null; truyền ID null có thể dẫn tới `IllegalArgumentException`. Nên kiểm tra dữ liệu đầu vào ở ranh giới service hoặc controller để trả lỗi phù hợp với API của ứng dụng.

Không nên chuyển ID null thành chuỗi `"null"` để né kiểm tra. Giá trị đó là một ID khác và có thể vô tình trỏ tới một entry thực sự tồn tại.

## 3. Đếm dữ liệu bằng count

`count()` trả về tổng số entity trong phạm vi repository:

```java
long totalProducts = productRepository.count();
System.out.println("Số sản phẩm: " + totalProducts);
```

Giá trị trả về là `long`, không phải `int`. Nên giữ kiểu `long` để phù hợp với hợp đồng API và tránh giới hạn không cần thiết khi số lượng bản ghi lớn.

Với một Map adapter và keyspace riêng cho Product, có thể hình dung `count()` là số entry trong vùng dữ liệu Product mà repository quản lý. Nếu ứng dụng có nhiều keyspace, `productRepository.count()` không có nghĩa là đếm tất cả entry của mọi loại entity trong toàn bộ ứng dụng.

Ví dụ:

```java
productRepository.save(new Product("p-1", "Coffee", 10));
productRepository.save(new Product("p-2", "Tea", 20));

long total = productRepository.count();
// total là 2 trong kho Product của ví dụ này.
```

Nếu lưu thêm một Customer trong keyspace `customers`, số đếm của `productRepository` không vì thế mà tăng lên.

### 3.1. Đếm toàn bộ khác với đếm có điều kiện

`count()` không nhận điều kiện lọc. Nếu cần đếm sản phẩm theo trạng thái hoặc danh mục, có thể xem xét query method như:

```java
long countByStatus(ProductStatus status);
```

Đây là một query method cần được query engine và adapter hỗ trợ. Khả năng phân tích và thực thi điều kiện phụ thuộc hạ tầng truy vấn của backend đang dùng; không nên giả định mọi adapter hỗ trợ mọi kiểu derived query như nhau.

Nếu cần đếm theo điều kiện phức tạp, hãy kiểm tra khả năng truy vấn của adapter hoặc triển khai truy vấn phù hợp với backend. Tránh tải toàn bộ entity về ứng dụng chỉ để đếm nếu backend có thể thực hiện phép đếm hiệu quả hơn.

## 4. Kết hợp existsById và count trong service

Một service có thể dùng `existsById` để kiểm tra trước khi thực hiện một hành động:

```java
import org.springframework.stereotype.Service;

@Service
class ProductQueryService {

    private final ProductRepository products;

    ProductQueryService(ProductRepository products) {
        this.products = products;
    }

    boolean productExists(String id) {
        return products.existsById(id);
    }

    long totalProducts() {
        return products.count();
    }
}
```

Service giữ quy tắc ứng dụng ở một nơi và không cần tự duyệt Map. Repository quyết định cách thực hiện thao tác theo adapter đã cấu hình.

### 4.1. Khi chỉ cần kiểm tra tồn tại

Ví dụ, một API chỉ trả về trạng thái có/không cho một ID. `existsById` diễn đạt đúng mục đích và tránh trả về toàn bộ entity nếu client không cần nội dung đó.

### 4.2. Khi cần đọc entity sau kiểm tra

Nếu mục tiêu cuối cùng là sử dụng tên hoặc số lượng sản phẩm, dùng `findById` một lần thường tốt hơn:

```java
Product product = products.findById(id)
        .orElseThrow(() -> new ProductNotFoundException(id));
```

Không nên viết `if (existsById(id)) { findById(id) ... }` như một quy trình bắt buộc. Ngoài chi phí truy cập bổ sung, entity có thể bị xóa hoặc thay đổi giữa hai thao tác.

## 5. existsById không thay thế ràng buộc duy nhất

Một lỗi thường gặp là dùng kiểm tra tồn tại để bảo đảm không có hai request cùng tạo một ID:

```java
if (!productRepository.existsById(id)) {
    productRepository.save(product);
}
```

Đoạn mã có một khoảng thời gian giữa lần kiểm tra và lần ghi. Hai request có thể cùng nhận kết quả `false`, sau đó cùng thực hiện `save`. Đây là race condition kiểu *check-then-act*.

`existsById` chỉ trả lời trạng thái tại thời điểm thao tác kiểm tra. Nó không khóa ID, không giữ reservation và không làm cho lần ghi tiếp theo trở thành nguyên tử.

Nếu cần bảo đảm duy nhất, hãy dùng cơ chế của backend như unique constraint, atomic put-if-absent, compare-and-set hoặc một giao dịch phù hợp nếu backend hỗ trợ. Với Map adapter dùng cho học tập, hãy nhận diện giới hạn này và không coi một đoạn `if (!existsById) save` là bảo đảm concurrency cho production.

## 6. count không phải cơ chế an toàn để áp quota đồng thời

Tương tự, không nên dùng riêng `count()` để bảo đảm một giới hạn cứng khi nhiều request có thể ghi cùng lúc:

```java
if (productRepository.count() < 100) {
    productRepository.save(product);
}
```

Hai request có thể cùng đọc `count() == 99` và đều thêm sản phẩm, khiến tổng số vượt quá 100. `count()` là phép quan sát số lượng, không phải thao tác cấp chỗ nguyên tử.

Nếu giới hạn là quy tắc bắt buộc, cần cơ chế phối hợp ghi phù hợp với backend: transaction/locking, bộ đếm nguyên tử, constraint hoặc một dịch vụ điều phối. Cách lựa chọn tùy vào khả năng thực tế của adapter và hệ thống lưu trữ.

## 7. Chi phí và hiệu năng phụ thuộc adapter

Tên phương thức `existsById` và `count` mô tả kết quả mong muốn, không cam kết độ phức tạp thuật toán giống nhau trên mọi backend.

- Một adapter Map có thể kiểm tra key trực tiếp trong cấu trúc Map, nhưng chi tiết còn tùy cách triển khai và keyspace.
- Backend có index theo ID có thể kiểm tra tồn tại hiệu quả.
- Một adapter khác có thể cần truy vấn hoặc duyệt dữ liệu để tính số lượng.
- `count()` trên tập dữ liệu lớn có thể tốn chi phí đáng kể nếu backend không duy trì số đếm sẵn.

Vì vậy, không nên suy ra `existsById` luôn O(1) hoặc `count()` luôn miễn phí. Hãy đo trên backend thực tế, với kích thước dữ liệu và tải gần với môi trường triển khai. Nếu số lượng cần hiển thị thường xuyên, cân nhắc cache hoặc bộ đếm được cập nhật có kiểm soát; đồng thời phải xác định cách đồng bộ và phục hồi khi có lỗi.

## 8. Kiểm thử existsById và count

Với repository được cấu hình dùng Map adapter, có thể kiểm tra các trường hợp cơ bản:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;

class ProductRepositoryTest {

    private ProductRepository products;

    @Test
    void checksExistenceAndCountsEntries() {
        assertFalse(products.existsById("p-42"));
        assertEquals(0L, products.count());

        products.save(new Product("p-42", "Coffee", 5));

        assertTrue(products.existsById("p-42"));
        assertEquals(1L, products.count());

        products.deleteById("p-42");

        assertFalse(products.existsById("p-42"));
        assertEquals(0L, products.count());
    }
}
```

Đây là khung test: cần khởi tạo hoặc inject `ProductRepository` từ application context đã cấu hình Map adapter. Mỗi test nên có store cô lập hoặc dọn dữ liệu để kết quả không phụ thuộc lần chạy trước.

Nên bổ sung các trường hợp sau:

1. ID tồn tại và không tồn tại.
2. ID null để xác minh hành vi đầu vào.
3. Hai entity khác keyspace có cùng ID.
4. Đếm khi repository rỗng, có một entry và có nhiều entry.
5. Xóa một entry rồi xác nhận cả `existsById` lẫn `count` thay đổi đúng.
6. Lưu lại cùng ID và xác minh số lượng theo semantics của adapter.
7. Chạy hai thao tác tạo đồng thời để kiểm tra giới hạn của check-then-act.

## 9. Những nhầm lẫn thường gặp

| Nhầm lẫn | Thực tế | Cách xử lý |
|---|---|---|
| `existsById` trả về entity | Phương thức trả về boolean | Dùng `findById` khi cần nội dung. |
| ID là duy nhất toàn ứng dụng | Phạm vi kiểm tra gắn với repository/entity/keyspace | Xác định đúng repository khi kiểm tra. |
| `count()` đếm mọi keyspace | Repository đếm trong phạm vi dữ liệu nó quản lý | Dùng repository tương ứng hoặc truy vấn riêng nếu cần số liệu toàn hệ thống. |
| `existsById` bảo đảm không thể tạo trùng | Kiểm tra và ghi là hai thao tác có thể xen kẽ | Dùng constraint hoặc thao tác nguyên tử của backend. |
| `count()` bảo đảm quota | Nhiều request có thể cùng quan sát một số đếm | Dùng cơ chế cấp chỗ hoặc bộ đếm nguyên tử. |
| `count()` luôn rất nhanh | Chi phí tùy adapter và backend | Đo hiệu năng với dữ liệu thực tế. |
| `existsById` rồi `findById` luôn tốt hơn | Có thể phát sinh hai lần truy cập và race condition | Gọi `findById` trực tiếp nếu cần entity. |

## 10. Bài tập và checklist

**Bài 1 — Kiểm tra tồn tại:** tạo `ProductRepository`, lưu một sản phẩm và kiểm tra `existsById` trước và sau khi lưu.

**Bài 2 — Đếm dữ liệu:** lưu ba sản phẩm, kiểm tra `count()`, xóa một sản phẩm và kiểm tra số lượng còn lại.

**Bài 3 — Hai keyspace:** tạo Product và Customer cùng ID `42`; kiểm tra tồn tại qua từng repository và giải thích vì sao kết quả được xác định theo entity/keyspace.

**Bài 4 — Race condition:** mô phỏng hai request cùng kiểm tra `existsById` trước khi lưu. Giải thích vì sao kiểm tra trước không thay thế unique constraint hoặc thao tác ghi nguyên tử.

**Bài 5 — Quota:** mô phỏng hai request cùng đọc `count()` khi số lượng gần giới hạn. Đề xuất cách bảo vệ quota phù hợp backend.

- [ ] Tôi biết `existsById` trả về boolean và `count` trả về long.
- [ ] Tôi khai báo repository với kiểu ID khớp thuộc tính `@Id`.
- [ ] Tôi hiểu phạm vi kiểm tra và đếm gắn với entity/repository/keyspace.
- [ ] Tôi phân biệt được `existsById` với `findById`.
- [ ] Tôi không dùng check-then-act như một bảo đảm uniqueness nguyên tử.
- [ ] Tôi không dùng `count()` đơn lẻ để áp quota đồng thời.
- [ ] Tôi hiểu chi phí hai phương thức phụ thuộc adapter/backend.
- [ ] Tôi đã kiểm thử trường hợp rỗng, tồn tại, xóa và ID trùng giữa keyspace.

Khi sử dụng `existsById` và `count`, hãy xem chúng là hai phép quan sát trạng thái repository tại thời điểm gọi. `existsById` phù hợp khi chỉ cần biết một ID có tồn tại; `count` phù hợp khi cần tổng số entity trong phạm vi repository. Các quy tắc duy nhất, giới hạn số lượng và tính đúng đắn dưới tải đồng thời vẫn cần được bảo vệ bằng cơ chế ghi phù hợp với backend.
