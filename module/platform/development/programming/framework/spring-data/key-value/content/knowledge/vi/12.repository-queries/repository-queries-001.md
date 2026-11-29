# Nguyên tắc suy diễn truy vấn từ tên phương thức

Spring Data có thể tạo truy vấn từ tên phương thức repository. Thay vì tự viết một câu query cho từng thao tác, ta khai báo phương thức như `findByCategoryAndActive` hoặc `findByPriceGreaterThan`; Spring Data phân tích tên, nhận diện property của entity, đọc các tham số và tạo điều kiện truy vấn tương ứng.

Với `SPRING_DATA_KEY_VALUE`, cơ chế này giúp repository diễn đạt việc tìm entity theo thuộc tính trong key-value store. Tên phương thức mô tả điều kiện cần tìm; adapter và query engine đang cấu hình chịu trách nhiệm thực thi điều kiện đó. Vì thế, cần hiểu cả quy tắc đặt tên lẫn giới hạn của adapter, đặc biệt khi dùng Map-backed storage.

## 1. Cấu trúc cơ bản của tên phương thức

Một derived query thường có cấu trúc:

```text
<prefix><subject>By<predicate><OrderBy>
```

- **Prefix** cho biết loại thao tác, ví dụ `find`, `read`, `get`, `query`, `count`, `exists` hoặc `delete`.
- **Subject** là phần mô tả tùy chọn trước `By`. Phần này thường dùng để làm tên phương thức dễ đọc hơn.
- **`By`** đánh dấu điểm bắt đầu của điều kiện lọc.
- **Predicate** mô tả property và toán tử so sánh.
- **`OrderBy`** (nếu có) mô tả thứ tự kết quả.

Ví dụ:

```java
List<Product> findByCategoryAndActive(String category, boolean active);
```

Spring Data phân tích tên trên như sau:

1. `find` là prefix tìm kiếm.
2. `By` bắt đầu phần điều kiện.
3. `Category` là property thứ nhất.
4. `And` kết hợp điều kiện thứ hai.
5. `Active` là property thứ hai.
6. Hai tham số lần lượt được gắn với `category` và `active`.

Tên property trong phương thức phải khớp với mô hình entity theo quy tắc phân giải property của Spring Data. Tên property không phải tên keyspace và cũng không phải tên cột SQL.

## 2. Ví dụ entity và repository

Giả sử ứng dụng quản lý sản phẩm:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("products")
public class Product {

    @Id
    private String id;

    private String name;
    private String category;
    private String sku;
    private boolean active;
    private long price;

    protected Product() {
    }

    public Product(
            String id,
            String name,
            String category,
            boolean active,
            long price
    ) {
        this.id = id;
        this.name = name;
        this.category = category;
        this.active = active;
        this.price = price;
    }

    public String getId() {
        return id;
    }

    public String getName() {
        return name;
    }

    public String getCategory() {
        return category;
    }

    public String getSku() {
        return sku;
    }

    public void setSku(String sku) {
        this.sku = sku;
    }

    public boolean isActive() {
        return active;
    }

    public long getPrice() {
        return price;
    }
}
```

Repository có thể khai báo nhiều truy vấn theo tên:

```java
import java.util.List;
import java.util.Optional;

import org.springframework.data.repository.CrudRepository;

public interface ProductRepository
        extends CrudRepository<Product, String> {

    List<Product> findByCategory(String category);

    List<Product> findByCategoryAndActive(
            String category,
            boolean active
    );

    List<Product> findByPriceGreaterThan(long minPrice);

    List<Product> findByPriceBetween(long minPrice, long maxPrice);

    List<Product> findByNameContaining(String keyword);

    List<Product> findByCategoryOrderByPriceAscNameAsc(String category);

    Optional<Product> findBySku(String sku);
}
```

`findBySku` chỉ nên trả về `Optional<Product>` nếu `sku` được bảo đảm duy nhất theo quy tắc dữ liệu. Nếu điều kiện có thể khớp nhiều sản phẩm, hãy dùng `List<Product>` hoặc `Iterable<Product>` để thể hiện đúng số lượng kết quả có thể có.

Trong dự án thực tế, repository cần được kích hoạt với cấu hình adapter tương ứng, chẳng hạn `@EnableMapRepositories` khi dùng Map repositories. Cấu hình đó giúp Spring phát hiện interface; tên phương thức được phân tích để tạo query khi repository được khởi tạo.

## 3. Prefix và phần mô tả trước By

Các prefix phổ biến gồm:

| Prefix | Ý nghĩa thường dùng |
|---|---|
| `findBy` | Tìm một hoặc nhiều entity |
| `readBy` | Đọc entity theo điều kiện |
| `getBy` | Lấy entity theo điều kiện |
| `queryBy` | Thực hiện truy vấn |
| `countBy` | Đếm entity thỏa điều kiện |
| `existsBy` | Kiểm tra có entity thỏa điều kiện |
| `deleteBy` / `removeBy` | Xóa entity thỏa điều kiện |

Các prefix tìm kiếm như `find`, `read`, `get` và `query` thường có cùng ý nghĩa về mặt lọc; kiểu trả về quyết định cách người gọi nhận kết quả. Các prefix `count`, `exists` và `delete` biểu đạt mục đích khác. Khả năng hỗ trợ từng loại truy vấn và kiểu trả về cần được xác nhận với phiên bản Spring Data KeyValue và adapter đang sử dụng.

Phần subject trước `By` có thể chứa từ mô tả, ví dụ:

```java
List<Product> findProductsByCategory(String category);
```

Trong ví dụ này, `Products` giúp tên phương thức dễ hiểu; điều kiện vẫn bắt đầu tại `ByCategory`. Các từ như `Distinct`, `First` hoặc `Top` có ý nghĩa đặc biệt trong quy ước Spring Data, nhưng việc áp dụng cụ thể cần tương thích với query method implementation của store module. Không thêm chúng chỉ để làm tên phương thức trông có vẻ rõ nghĩa.

## 4. Phân giải property từ tên phương thức

Spring Data dùng metadata của entity để tìm property được nêu trong predicate. Ví dụ:

```java
List<Product> findByCategory(String category);
```

`Category` được phân giải thành property `category` của `Product`. Nếu entity đổi tên property thành `productType`, phương thức cần đổi thành `findByProductType(...)`; nếu không, Spring Data không thể phân giải tên property.

Với property lồng nhau, có thể dùng đường dẫn property:

```java
List<Order> findByCustomerAddressZipCode(String zipCode);
```

Ví dụ này yêu cầu entity `Order` có đường dẫn property `customer.address.zipCode`. Nếu tên property gây nhập nhằng, dấu gạch dưới có thể chỉ rõ ranh giới đường dẫn:

```java
List<Order> findByCustomer_Address_ZipCode(String zipCode);
```

Trong quy ước phân giải property của Spring Data, dấu `_` dùng để phân tách đường dẫn lồng nhau. Vì vậy, nên tránh đặt tên property có dấu gạch dưới nếu muốn dùng derived query rõ ràng.

Tên Java property mới là căn cứ phân giải. Nếu entity có `private String productCode;`, phương thức cần dùng `findByProductCode(...)`, kể cả khi adapter hoặc hệ thống bên ngoài lưu giá trị dưới tên khác.

## 5. Toán tử điều kiện thường gặp

Khi không ghi toán tử ở cuối property, Spring Data thường hiểu điều kiện là so sánh bằng. Có thể thêm keyword để biểu đạt phép so sánh:

| Keyword | Ví dụ | Ý nghĩa |
|---|---|---|
| `Is`, `Equals` | `findByCategoryIs(...)` | Bằng giá trị tham số |
| `Not` | `findByCategoryNot(...)` | Khác giá trị tham số |
| `GreaterThan` | `findByPriceGreaterThan(...)` | Lớn hơn |
| `GreaterThanEqual` | `findByPriceGreaterThanEqual(...)` | Lớn hơn hoặc bằng |
| `LessThan` | `findByPriceLessThan(...)` | Nhỏ hơn |
| `LessThanEqual` | `findByPriceLessThanEqual(...)` | Nhỏ hơn hoặc bằng |
| `Between` | `findByPriceBetween(...)` | Nằm trong khoảng hai giá trị |
| `In` | `findByCategoryIn(...)` | Thuộc một tập giá trị |
| `NotIn` | `findByCategoryNotIn(...)` | Không thuộc tập giá trị |
| `Containing` | `findByNameContaining(...)` | Chứa chuỗi hoặc phần tử phù hợp |
| `StartingWith` | `findByNameStartingWith(...)` | Bắt đầu bằng giá trị |
| `EndingWith` | `findByNameEndingWith(...)` | Kết thúc bằng giá trị |
| `IsNull` | `findByDescriptionIsNull()` | Property có giá trị null |
| `IsNotNull` | `findByDescriptionIsNotNull()` | Property khác null |
| `True`, `False` | `findByActiveTrue()` | Property boolean là true hoặc false |

Đây là các keyword phổ biến trong quy ước truy vấn Spring Data. Không phải mọi store module hoặc adapter đều triển khai đầy đủ mọi toán tử với cùng ngữ nghĩa. Đặc biệt, `Like`, so khớp không phân biệt hoa thường, toán tử trên collection và property lồng nhau cần được kiểm tra với query creator/adapter cụ thể trước khi dùng trong nghiệp vụ.

Ví dụ một số phương thức lọc:

```java
import java.util.Collection;

List<Product> findByPriceGreaterThanEqual(long minPrice);

List<Product> findByPriceBetween(long minPrice, long maxPrice);

List<Product> findByCategoryIn(Collection<String> categories);

List<Product> findByActiveTrue();
```

Tham số phương thức được ghép với điều kiện theo thứ tự xuất hiện. Số lượng và kiểu tham số cần phù hợp với property và toán tử. Với `Between`, có hai giá trị biên; với `In`, tham số thường là một collection hoặc mảng giá trị.

## 6. Kết hợp điều kiện And và Or

Có thể kết hợp nhiều điều kiện bằng `And` và `Or`:

```java
List<Product> findByCategoryAndActive(String category, boolean active);

List<Product> findByCategoryOrName(String category, String name);

List<Product> findByCategoryAndActiveOrNameContaining(
        String category,
        boolean active,
        String keyword
);
```

Trong ví dụ cuối, cấu trúc predicate được chia thành các nhóm `Or`; mỗi nhóm có thể chứa nhiều phần `And`. Có thể đọc điều kiện theo dạng:

```text
(category = ? AND active = ?) OR (name contains ?)
```

Vì vậy, khi biểu thức có nhiều nhánh, hãy đặt tên phương thức sao cho người đọc nhận ra các nhóm điều kiện. Nếu predicate quá dài hoặc khó xác định thứ tự kết hợp, nên cân nhắc dùng `KeyValueTemplate` cùng `Criteria` để biểu đạt điều kiện rõ hơn, nếu adapter hỗ trợ query đó.

## 7. Sắp xếp kết quả bằng OrderBy

`OrderBy` cho phép khai báo thứ tự tĩnh ngay trong tên phương thức:

```java
List<Product> findByCategoryOrderByPriceAsc(String category);

List<Product> findByCategoryOrderByPriceDescNameAsc(String category);
```

- `Asc` sắp xếp tăng dần.
- `Desc` sắp xếp giảm dần.
- Có thể nối nhiều property để tạo tiêu chí phụ.

Ví dụ thứ hai sắp xếp giá giảm dần; nếu hai sản phẩm cùng giá thì sắp xếp tên tăng dần. Thứ tự kết quả chỉ được bảo đảm khi query method và adapter thực sự hỗ trợ phần sort đó. Với Map-backed storage, không được suy ra rằng Map tự giữ thứ tự theo tên hoặc giá. Hãy kiểm tra hành vi trên adapter đang cấu hình.

Nếu cần thứ tự linh hoạt do người gọi lựa chọn, có thể xem xét tham số `Sort` hoặc API sorting mà repository/store module hỗ trợ. Không mặc định mọi repository KeyValue đều cung cấp cùng khả năng phân trang và sắp xếp động.

## 8. Kiểu trả về phải phù hợp với số lượng kết quả

Kiểu trả về là một phần của hợp đồng query method:

| Kiểu trả về | Dùng khi |
|---|---|
| `List<Product>` / `Iterable<Product>` | Có thể có không, một hoặc nhiều entity |
| `Optional<Product>` | Có tối đa một entity phù hợp |
| `Product` | Ứng dụng chấp nhận quy tắc trả về đơn trị của query implementation |
| `long` | Truy vấn đếm, nếu prefix/adapter hỗ trợ |
| `boolean` | Truy vấn kiểm tra tồn tại, nếu prefix/adapter hỗ trợ |

Không dùng `Optional<Product>` cho điều kiện có thể khớp nhiều sản phẩm. Nếu truy vấn đơn trị gặp nhiều kết quả, Spring Data có thể báo lỗi kích thước kết quả không phù hợp. Với truy vấn danh sách không có kết quả, collection rỗng thường là kết quả hợp lệ.

Các phương thức CRUD cơ sở như `findById`, `existsById` và `deleteById` có ý nghĩa dành riêng trong repository. `findById(ID)` là phương thức định danh của repository và truy cập property được đánh dấu `@Id`. Nếu entity có một property nghiệp vụ tên `id` nhưng property định danh lại mang tên khác, phương thức `findById` vẫn được dành cho khóa định danh. Để truy vấn property nghiệp vụ, dùng tên có phần mô tả trước `By`, chẳng hạn `findProductById(String id)`.

## 9. Tên phương thức không phải cam kết về hiệu năng

Derived query giúp mô tả điều kiện bằng tên phương thức; nó không tự tạo chỉ mục cho mọi property. Với Map adapter, tra cứu theo ID có thể dùng trực tiếp khóa Map, trong khi truy vấn theo `category`, `price` hoặc `name` thường phải kiểm tra các entity trong keyspace nếu adapter không có chỉ mục phụ.

Vì vậy:

1. Dùng `findById` khi đã biết ID.
2. Dùng derived query cho điều kiện thuộc tính dễ đọc và được adapter hỗ trợ.
3. Kiểm tra số lượng dữ liệu và chi phí lọc khi truy vấn được gọi thường xuyên.
4. Nếu một property cần được tìm kiếm ở quy mô lớn, đánh giá chỉ mục phụ hoặc adapter có khả năng truy vấn phù hợp.
5. Không suy luận rằng tên phương thức có `OrderBy` hoặc `Containing` sẽ tự động có hiệu năng tốt; hãy xác minh cách adapter thực thi.

Với một predicate phức tạp, `KeyValueTemplate` và `Criteria` có thể làm rõ điều kiện hơn tên phương thức dài. Cả hai cách đều phụ thuộc khả năng thực thi query của adapter đang dùng.

## 10. Các lỗi thường gặp

**Viết sai tên property.** `findByProductType` chỉ hợp lệ nếu entity có property `productType`. Kiểm tra tên property trong entity và cách phân giải property lồng nhau.

**Thiếu hoặc thừa tham số.** Mỗi phần điều kiện cần tham số tương ứng, trừ keyword tự mang giá trị như `True`, `False`, `IsNull` hoặc `IsNotNull`. So khớp số lượng và kiểu tham số với predicate.

**Dùng `findById` để tìm một property nghiệp vụ tên id.** Đây là tên CRUD dành riêng cho property định danh. Dùng subject mô tả, ví dụ `findProductById`, để tránh xung đột.

**Dùng kiểu trả về đơn trị cho điều kiện không duy nhất.** Nếu nhiều entity có thể khớp, hãy dùng `List` hoặc `Iterable`; chỉ dùng `Optional` khi quy tắc dữ liệu bảo đảm tối đa một kết quả.

**Giả định mọi keyword đều được adapter hỗ trợ.** Khả năng toán tử và cách xử lý kiểu dữ liệu phụ thuộc query creator và adapter. Xác minh các keyword cần dùng bằng kiểm thử tích hợp với cấu hình thật.

**Tạo tên phương thức quá dài.** Nhiều nhánh `And`/`Or` khiến predicate khó đọc và dễ sai. Chuyển sang `Criteria`/`KeyValueTemplate` khi điều kiện cần diễn đạt phức tạp.

**Cho rằng derived query luôn dùng index.** Tên phương thức không tạo chỉ mục. Đánh giá cách adapter thực thi và cân nhắc chỉ mục phụ nếu cần.

## 11. Quy trình thiết kế query method

Khi cần thêm một truy vấn vào repository, hãy đi theo các bước sau:

1. Xác định entity và property cần lọc.
2. Chọn prefix phù hợp như `find`, `count` hoặc `exists`.
3. Thêm `By` và viết predicate bằng tên property Java.
4. Chọn toán tử cho từng property, ví dụ mặc định bằng, `GreaterThan`, `Between` hoặc `In`.
5. Kết hợp điều kiện bằng `And`/`Or` và kiểm tra cách nhóm predicate.
6. Thêm `OrderBy` nếu kết quả cần thứ tự cố định và adapter hỗ trợ.
7. Chọn kiểu trả về theo số lượng kết quả có thể có.
8. Kiểm tra phương thức với dữ liệu có kết quả, không có kết quả, nhiều kết quả và giá trị biên.
9. Đánh giá chi phí truy vấn trên adapter thực tế; không mặc định có index cho property.

Khi tên phương thức phản ánh đúng property, toán tử và số lượng kết quả, repository trở thành một API dễ đọc cho tầng nghiệp vụ. Khi điều kiện vượt quá khả năng diễn đạt rõ ràng bằng tên, hãy chuyển sang query API phù hợp của Spring Data KeyValue và xác minh adapter hỗ trợ cách truy vấn đó.
