# Ảnh hưởng của đổi tên lớp hoặc keyspace đến dữ liệu hiện có

Trong Spring Data KeyValue, một bản ghi được định vị bằng **keyspace** và **key**. Keyspace xác định vùng dữ liệu của một loại entity; key thường được lấy từ thuộc tính được đánh dấu `@Id`. Khi đổi tên lớp entity hoặc đổi keyspace, địa chỉ mà ứng dụng dùng để tìm dữ liệu có thể thay đổi. Nếu ứng dụng bắt đầu đọc ở địa chỉ mới trong khi dữ liệu vẫn nằm ở địa chỉ cũ, thao tác đọc sẽ không tìm thấy bản ghi.

Điểm cần kiểm tra là cách ứng dụng phân giải keyspace. Nếu keyspace được cấu hình tường minh bằng `@KeySpace`, đổi tên lớp Java có thể không làm thay đổi keyspace. Nếu resolver suy ra keyspace từ tên lớp, đổi tên hoặc chuyển package có thể làm địa chỉ thay đổi. Đổi giá trị `@KeySpace` luôn là thay đổi namespace mà metadata entity yêu cầu sử dụng.

## Mục tiêu

Sau bài học, bạn có thể:

- Giải thích keyspace là một phần của địa chỉ bản ghi.
- Phân biệt đổi tên lớp entity với đổi giá trị keyspace.
- Nhận biết khi nào đổi tên lớp làm thay đổi keyspace theo quy tắc của resolver.
- Giải thích vì sao đổi keyspace có thể khiến ứng dụng không đọc được dữ liệu cũ.
- Thiết kế quy trình di chuyển dữ liệu từ keyspace cũ sang keyspace mới.
- Lập kế hoạch tương thích khi triển khai thay đổi metadata entity.

## 1. Keyspace là một phần của địa chỉ bản ghi

Trong Spring Data KeyValue, keyspace tạo vùng tên logic cho một loại entity. ID xác định một bản ghi bên trong vùng đó.

Có thể biểu diễn địa chỉ logic như sau:

\[
\text{Địa chỉ bản ghi} = (\text{keyspace}, \text{key})
\]

Ví dụ:

| Keyspace | Key | Ý nghĩa |
|---|---|---|
| `products` | `SKU-01` | Sản phẩm có mã SKU-01 |
| `products` | `SKU-02` | Sản phẩm có mã SKU-02 |
| `customers` | `SKU-01` | Một khách hàng có ID cùng chuỗi SKU-01 |

Hai bản ghi có cùng key nhưng khác keyspace vẫn là hai địa chỉ khác nhau. Vì vậy, việc đổi keyspace có thể ảnh hưởng tới toàn bộ cách ứng dụng định vị các bản ghi thuộc entity đó.

### Metadata quyết định keyspace

Entity có thể khai báo keyspace tường minh:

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
}
~~~

Trong ví dụ này, keyspace là `products`, còn ID của từng entity được lấy từ thuộc tính `id`. Địa chỉ của sản phẩm `SKU-01` là `(products, SKU-01)`.

Nếu entity không khai báo keyspace tường minh, cách tạo keyspace phụ thuộc vào `KeySpaceResolver` đang được cấu hình. Resolver có thể sử dụng tên lớp hoặc một quy tắc khác. Vì vậy, khi đánh giá tác động của rename, hãy kiểm tra resolver thực tế của ứng dụng thay vì giả định mọi ứng dụng đều dùng cùng một quy tắc.

## 2. Đổi tên lớp entity ảnh hưởng thế nào?

Đổi tên lớp Java có hai trường hợp chính.

### Trường hợp A: Keyspace được khai báo tường minh

Giả sử trước khi refactor, lớp có tên `Product`:

~~~java
@KeySpace("products")
public class Product {
    @Id
    private String id;
}
~~~

Sau khi đổi tên lớp thành `CatalogItem`, annotation vẫn giữ nguyên:

~~~java
@KeySpace("products")
public class CatalogItem {
    @Id
    private String id;
}
~~~

Keyspace vẫn là `products`. Nếu ID vẫn là `SKU-01`, địa chỉ logic vẫn là `(products, SKU-01)`.

Như vậy, đổi tên lớp không nhất thiết làm thay đổi keyspace. Việc giữ giá trị `@KeySpace` ổn định giúp tách tên lớp trong mã nguồn khỏi namespace lưu trữ.

Tuy nhiên, còn phải kiểm tra những phụ thuộc khác vào kiểu Java. Repository generic, mapper, converter, cấu hình scan, serializer hoặc dữ liệu có lưu thông tin kiểu lớp có thể cần cập nhật. Với adapter Map giữ object Java trực tiếp, object cũ trong bộ nhớ vẫn là instance của kiểu đã được tạo trước đó; đổi tên lớp không biến instance đó thành kiểu mới.

### Trường hợp B: Keyspace được suy ra từ tên lớp

Nếu `KeySpaceResolver` của ứng dụng lấy tên lớp làm keyspace, đổi tên lớp có thể làm thay đổi namespace.

Ví dụ trước refactor:

~~~java
public class Product {
    @Id
    private String id;
}
~~~

Resolver có thể phân giải entity vào keyspace dựa trên tên `Product`. Sau khi đổi lớp thành `CatalogItem`, resolver có thể trả về keyspace mới dựa trên tên `CatalogItem`.

Khi đó, dữ liệu đã lưu ở keyspace cũ vẫn có thể còn nguyên trong adapter, nhưng truy vấn qua metadata mới sẽ tìm trong keyspace mới. Ứng dụng có thể nhận kết quả không tìm thấy dù bản ghi cũ vẫn tồn tại.

Sơ đồ:

~~~mermaid
flowchart TD
    A["Trước refactor: Product"] --> B["Resolver tạo keyspace cũ"]
    B --> C["(keyspace cũ, SKU-01)"]
    D["Sau refactor: CatalogItem"] --> E["Resolver tạo keyspace mới"]
    E --> F["(keyspace mới, SKU-01)"]
    C -. "Hai địa chỉ khác nhau" .- F
~~~

Việc đổi tên package cũng có thể tác động nếu resolver sử dụng fully qualified class name. Hãy xác minh quy tắc cụ thể trước khi di chuyển lớp.

## 3. Đổi giá trị @KeySpace ảnh hưởng thế nào?

Khác với rename class, đổi giá trị annotation là một thay đổi trực tiếp của namespace.

Trước thay đổi:

~~~java
@KeySpace("products")
public class Product {
    @Id
    private String id;
}
~~~

Sau thay đổi:

~~~java
@KeySpace("catalog-items")
public class Product {
    @Id
    private String id;
}
~~~

Một entity có ID `SKU-01` trước đây được định vị bằng:

~~~text
(products, SKU-01)
~~~

Metadata mới yêu cầu tìm theo:

~~~text
(catalog-items, SKU-01)
~~~

Key không đổi nhưng keyspace đã đổi. Template sử dụng metadata hiện tại nên không tự động tìm lại dữ liệu ở namespace cũ. Đổi annotation cũng không tự di chuyển, sao chép hay xóa dữ liệu trong adapter.

### Dấu hiệu thường gặp

Sau khi đổi keyspace, ứng dụng có thể có các biểu hiện:

- `findById(id, Product.class)` trả về không tìm thấy.
- Repository đọc entity không thấy dữ liệu đã tạo trước thay đổi.
- Dữ liệu cũ vẫn xuất hiện khi truy cập qua lớp hoặc resolver dùng keyspace cũ.
- Ứng dụng vô tình tạo bản ghi mới trong keyspace mới với cùng ID, trong khi bản cũ vẫn còn ở keyspace cũ.

Không nên kết luận dữ liệu đã mất chỉ dựa trên việc truy vấn qua metadata mới không tìm thấy. Hãy kiểm tra namespace cũ và cơ chế lưu trữ của adapter.

## 4. Phân biệt rename class, rename keyspace và đổi ID

Ba thay đổi sau tác động tới các phần khác nhau của địa chỉ:

| Thay đổi | Thành phần thay đổi | Tác động có thể xảy ra |
|---|---|---|
| Đổi tên lớp | Kiểu Java | Keyspace đổi nếu resolver dựa vào tên lớp; mapping hoặc serializer cũng có thể bị ảnh hưởng |
| Đổi `@KeySpace` | Keyspace | Template tìm ở namespace mới; dữ liệu cũ không tự chuyển |
| Đổi thuộc tính `@Id` | Key | Entity được định vị bằng key mới; key cũ có thể vẫn còn |
| Đổi thuộc tính thường như `name` | Value | Địa chỉ logic không đổi nếu keyspace và ID giữ nguyên |

Ví dụ, đổi tên sản phẩm từ `Bàn phím` thành `Bàn phím cơ` không làm thay đổi địa chỉ `(products, SKU-01)`. Nhưng đổi ID thành `SKU-02` hoặc đổi keyspace thành `catalog-items` sẽ làm thay đổi địa chỉ.

Đây là lý do cần xem keyspace và ID như hợp đồng định danh của dữ liệu. Thay đổi hợp đồng này cần được lên kế hoạch như một lần di chuyển dữ liệu.

## 5. Quy trình di chuyển sang keyspace mới

Nếu cần đổi keyspace, ứng dụng phải có kế hoạch để dữ liệu cũ được đọc, chuyển đổi và xác minh. Một quy trình tổng quát gồm các bước sau:

1. **Xác định namespace cũ và mới.** Ghi lại giá trị keyspace, quy tắc resolver và kiểu entity đang dùng.
2. **Kiểm kê dữ liệu cũ.** Xác định số lượng bản ghi, định dạng ID, phiên bản schema và những tham chiếu liên quan.
3. **Xác định chiến lược tương thích.** Quyết định có cần đọc cả hai namespace trong giai đoạn chuyển tiếp hay không.
4. **Đọc dữ liệu từ keyspace cũ.** Dùng metadata hoặc lớp tương thích trỏ tới namespace cũ.
5. **Chuyển đổi và ghi dữ liệu mới.** Ánh xạ sang entity mới và ghi vào keyspace đích.
6. **Xác minh dữ liệu đích.** Kiểm tra số lượng, ID, các thuộc tính quan trọng và khả năng đọc bằng metadata mới.
7. **Chuyển luồng đọc/ghi sang namespace mới.** Chỉ làm sau khi xác minh đạt yêu cầu.
8. **Xóa dữ liệu cũ theo chính sách.** Giữ lại bản cũ trong thời gian cần thiết để rollback hoặc đối soát.

Không nên xóa keyspace cũ ngay sau khi đổi annotation. Nếu ứng dụng có thể ghi vào cả hai nơi trong thời gian chuyển tiếp, cần xác định cách xử lý ghi trùng, lỗi một phía và xung đột cập nhật.

### Minh họa hai kiểu entity trong giai đoạn chuyển tiếp

Một lớp tương thích có thể trỏ tới keyspace cũ:

~~~java
@KeySpace("products")
public class LegacyProduct {

    @Id
    private String id;

    private String name;

    protected LegacyProduct() {
    }

    public String getId() {
        return id;
    }

    public String getName() {
        return name;
    }
}
~~~

Entity đích dùng keyspace mới:

~~~java
@KeySpace("catalog-items")
public class CatalogItem {

    @Id
    private String id;

    private String displayName;

    protected CatalogItem() {
    }

    public CatalogItem(String id, String displayName) {
        this.id = id;
        this.displayName = displayName;
    }

    public String getId() {
        return id;
    }

    public String getDisplayName() {
        return displayName;
    }
}
~~~

Với một ID cụ thể, luồng chuyển đổi có thể được minh họa như sau:

~~~java
LegacyProduct oldProduct =
    operations.findById("SKU-01", LegacyProduct.class);

if (oldProduct != null) {
    CatalogItem newItem =
        new CatalogItem(oldProduct.getId(), oldProduct.getName());

    operations.insert(newItem);

    CatalogItem verified =
        operations.findById("SKU-01", CatalogItem.class);

    if (verified == null) {
        throw new IllegalStateException("Không xác minh được dữ liệu mới");
    }

    // Chỉ xóa bản cũ sau khi xác minh và khi chính sách migration cho phép.
    operations.delete("SKU-01", LegacyProduct.class);
}
~~~

Đây là minh họa cho một bản ghi và giả định adapter hỗ trợ các thao tác được gọi. Một migration thực tế cần xử lý phân trang hoặc duyệt toàn bộ dữ liệu, lỗi từng bản ghi, ghi lặp an toàn, xung đột và khả năng tiếp tục sau khi tiến trình bị gián đoạn. Không nên dùng đoạn mã mẫu như một migration production hoàn chỉnh.

## 6. Chiến lược triển khai tương thích

Một thay đổi keyspace có thể cần nhiều phiên bản ứng dụng cùng hoạt động trong một khoảng thời gian. Cần quyết định cách các phiên bản cũ và mới truy cập dữ liệu.

### Chuyển đổi một lần khi ngừng ghi

Dừng các luồng ghi, sao lưu hoặc snapshot dữ liệu nếu adapter hỗ trợ, chạy migration, xác minh rồi triển khai phiên bản dùng keyspace mới. Cách này dễ reasoning hơn nhưng cần cửa sổ bảo trì.

### Chuyển đổi theo giai đoạn

Phiên bản mới có thể đọc keyspace mới trước và fallback sang keyspace cũ trong thời gian chuyển tiếp. Khi đọc bản ghi cũ, ứng dụng chuyển đổi và ghi lại vào namespace mới. Cần có quy tắc rõ ràng để tránh dữ liệu cũ ghi đè dữ liệu mới.

### Dual-write có kiểm soát

Trong giai đoạn chuyển đổi, ứng dụng có thể ghi cả keyspace cũ và mới. Cách này giúp phiên bản cũ tiếp tục đọc được dữ liệu, nhưng cần xử lý trường hợp một lần ghi thành công ở một nơi và thất bại ở nơi còn lại. Nếu không có transaction chung, cần cơ chế retry, đối soát hoặc log migration.

Không có một chiến lược phù hợp cho mọi adapter. Hãy cân nhắc quy mô dữ liệu, khả năng transaction, thời gian downtime, khả năng rollback và việc các phiên bản ứng dụng có chạy song song hay không.

## 7. Giới hạn khi dùng MapKeyValueAdapter

MapKeyValueAdapter lưu dữ liệu trong bộ nhớ của tiến trình. Điều này ảnh hưởng trực tiếp tới cách thực hành migration:

- Dữ liệu trong Map không tự tồn tại qua lần ứng dụng dừng hoặc khởi động lại.
- Hai application context hoặc hai tiến trình có thể có các vùng Map độc lập.
- Không thể coi việc đổi annotation rồi restart là một migration dữ liệu bền vững; dữ liệu Map cũ vốn đã mất khi tiến trình kết thúc.
- Có thể thử nghiệm việc đọc keyspace cũ và ghi keyspace mới trong cùng một tiến trình, khi cả hai metadata entity cùng truy cập adapter đang giữ dữ liệu.

Khi yêu cầu dữ liệu tồn tại lâu dài, cần dùng adapter kết nối tới kho lưu trữ có độ bền phù hợp và áp dụng chiến lược backup, migration, xác minh tương ứng với kho đó.

## 8. Checklist trước khi đổi tên lớp hoặc keyspace

Trước khi hợp nhất thay đổi vào phiên bản phát hành, hãy trả lời các câu hỏi sau:

- Resolver hiện tại lấy keyspace từ `@KeySpace`, tên lớp hay một quy tắc tùy chỉnh?
- Đổi package hoặc tên lớp có làm đổi kết quả của resolver không?
- Giá trị `@KeySpace` mới có giữ nguyên địa chỉ dữ liệu cũ không?
- Repository, converter, serializer hoặc cấu hình scan nào phụ thuộc tên lớp?
- Dữ liệu hiện có nằm ở namespace nào và có thể đọc bằng metadata cũ không?
- Migration có xử lý được dữ liệu lớn, lỗi giữa chừng và chạy lại không?
- Khi nào chuyển đọc/ghi sang namespace mới?
- Cần giữ dữ liệu cũ bao lâu để rollback hoặc đối soát?
- Adapter đang dùng có độ bền và khả năng transaction như thế nào?

Nếu chỉ muốn đổi tên lớp cho mã nguồn dễ hiểu hơn, hãy cân nhắc giữ nguyên `@KeySpace` tường minh. Nếu muốn đổi namespace vì lý do nghiệp vụ, hãy tạo một kế hoạch migration riêng.

## 9. Tự kiểm tra

1. Một entity có `@KeySpace("products")` và ID `SKU-01`. Địa chỉ logic của nó là gì?
2. Nếu đổi tên lớp `Product` thành `CatalogItem` nhưng giữ nguyên `@KeySpace("products")`, keyspace có đổi không?
3. Nếu resolver lấy tên lớp làm keyspace, đổi package có thể ảnh hưởng thế nào?
4. Vì sao đổi `@KeySpace("products")` thành `@KeySpace("catalog-items")` khiến truy vấn qua metadata mới không tìm thấy dữ liệu cũ?
5. Tại sao cần xác minh dữ liệu đích trước khi xóa keyspace cũ?
6. Vì sao restart ứng dụng dùng MapKeyValueAdapter không phải cách bảo toàn dữ liệu để migration?

**Gợi ý trả lời:** địa chỉ là cặp keyspace và ID; annotation tường minh giữ namespace ổn định qua rename class; resolver dựa trên fully qualified name có thể trả keyspace khác; metadata mới tìm namespace mới; xác minh tránh mất dữ liệu khi chuyển đổi; Map adapter không có độ bền qua lần khởi động.

## Kết luận

Keyspace là một phần của địa chỉ logic `(keyspace, key)`. Đổi tên lớp chỉ làm thay đổi keyspace khi quy tắc phân giải phụ thuộc tên lớp; khai báo `@KeySpace` tường minh giúp giữ namespace ổn định khi refactor tên Java. Đổi giá trị keyspace làm thay đổi nơi template tìm dữ liệu và không tự di chuyển bản ghi cũ. Hãy kiểm tra resolver, giữ metadata ổn định khi chỉ refactor mã nguồn và thực hiện migration có xác minh trước khi chuyển hẳn sang namespace mới.

