# Tra cứu trực tiếp theo khóa và tìm kiếm theo thuộc tính

Trong Spring Data KeyValue, một đối tượng được lưu trong một **keyspace** và được nhận diện bằng một **khóa**. Khi đọc dữ liệu, ta thường cần giải quyết hai câu hỏi khác nhau:

- Đã biết khóa của đối tượng: lấy đúng đối tượng đó.
- Chỉ biết một vài đặc điểm của đối tượng: tìm những đối tượng có thuộc tính phù hợp.

Hai thao tác này có mục đích và chi phí khác nhau. Tra cứu theo khóa dùng định danh của entity để truy cập một bản ghi. Tìm kiếm theo thuộc tính dùng điều kiện trên các property đã ánh xạ và có thể trả về nhiều kết quả. Hiểu rõ ranh giới này giúp chọn API phù hợp và tránh thiết kế một key-value store như thể nó là cơ sở dữ liệu quan hệ có đầy đủ chỉ mục.

## 1. Khóa, keyspace và thuộc tính

Giả sử ứng dụng quản lý sản phẩm. Một entity có thể được mô tả như sau:

```java
import org.springframework.data.annotation.Id;

public class Product {

    @Id
    private String id;

    private String name;
    private String category;
    private String status;

    protected Product() {
    }

    public Product(String id, String name, String category, String status) {
        this.id = id;
        this.name = name;
        this.category = category;
        this.status = status;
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

    public String getStatus() {
        return status;
    }
}
```

`@Id` đánh dấu property làm định danh của entity. Giá trị `id` là khóa dùng khi gọi `findById`. `name`, `category` và `status` là các thuộc tính dữ liệu; chúng chỉ trở thành điều kiện tìm kiếm khi ta đưa chúng vào một query hoặc khai báo phương thức truy vấn tương ứng trong repository.

**Keyspace** là vùng logic chứa các giá trị cùng một loại entity. Keyspace được xác định từ metadata ánh xạ và cơ chế phân giải keyspace của adapter. Khi gọi API với `Product.class`, Spring Data KeyValue có đủ thông tin kiểu để xác định vùng dữ liệu cần thao tác. Vì vậy, cùng một chuỗi ID ở hai keyspace khác nhau không nhất thiết đại diện cho cùng một đối tượng.

| Thành phần | Ý nghĩa | Ví dụ |
|---|---|---|
| Keyspace | Nhóm dữ liệu của một loại entity | Các sản phẩm |
| Key | Định danh một entity trong keyspace | `product-100` |
| Property | Dữ liệu mô tả entity | `category = "BOOKS"` |
| Query | Điều kiện lọc các entity | `category = "BOOKS"` |

Một thuộc tính như `category` không tự động là khóa. Nếu nhiều sản phẩm có cùng category, truy vấn theo category có thể trả về nhiều sản phẩm. Chỉ nên dùng một thuộc tính làm ID khi ứng dụng thực sự bảo đảm giá trị đó duy nhất, ổn định và phù hợp với vòng đời của entity.

## 2. Tra cứu trực tiếp bằng khóa

`KeyValueTemplate` cung cấp API thao tác trên dữ liệu key-value. Khi đã biết ID và kiểu entity, dùng `findById`:

```java
import org.springframework.data.keyvalue.core.KeyValueTemplate;

public class ProductLookupService {

    private final KeyValueTemplate template;

    public ProductLookupService(KeyValueTemplate template) {
        this.template = template;
    }

    public Product findProduct(String id) {
        return template.findById(id, Product.class);
    }
}
```

Tham số thứ nhất là giá trị khóa; tham số thứ hai là kiểu entity cần đọc. Kiểu entity giúp Spring Data KeyValue xác định metadata và keyspace tương ứng. Nếu không có entity mang khóa đó, kết quả tra cứu là `null`; tầng dịch vụ nên xử lý trường hợp này rõ ràng thay vì mặc định rằng dữ liệu luôn tồn tại.

Ví dụ kiểm tra sự tồn tại trước khi thực hiện một thao tác tiếp theo:

```java
public boolean productExists(String id) {
    return template.contains(id, Product.class);
}
```

Việc kiểm tra tồn tại và việc đọc dữ liệu là hai thao tác riêng. Nếu dữ liệu có thể thay đổi đồng thời, kết quả của `contains` không bảo đảm rằng lần đọc ngay sau đó chắc chắn thành công. Trong luồng xử lý thông thường, có thể gọi thẳng `findById` rồi xử lý kết quả `null` để tránh tạo thêm một lượt truy cập.

Tra cứu trực tiếp phù hợp khi ID đã có từ URL, thông điệp, quan hệ tham chiếu hoặc kết quả của một thao tác trước đó. Ví dụ, API `GET /products/{id}` thường chuyển `{id}` vào `findById`.

```java
@GetMapping("/products/{id}")
public ResponseEntity<Product> getProduct(@PathVariable String id) {
    Product product = productLookupService.findProduct(id);
    return product == null
            ? ResponseEntity.notFound().build()
            : ResponseEntity.ok(product);
}
```

Đoạn controller chỉ minh họa cách xử lý kết quả. Trong ứng dụng thực tế, có thể chuyển việc ánh xạ `null` sang lỗi nghiệp vụ hoặc `404` vào exception handler chung.

## 3. Tìm kiếm theo thuộc tính bằng Criteria và Query

Khi người dùng chỉ cung cấp điều kiện như trạng thái hoặc danh mục, ta chưa biết ID của các entity phù hợp. Khi đó, dùng query trên property đã ánh xạ.

Spring Data KeyValue cung cấp `Criteria`, `Query` và `KeyValueQuery` để biểu diễn điều kiện tìm kiếm. Ví dụ tìm mọi sản phẩm đang hoạt động:

```java
import org.springframework.data.keyvalue.core.KeyValueTemplate;
import org.springframework.data.keyvalue.core.query.Criteria;
import org.springframework.data.keyvalue.core.query.KeyValueQuery;
import org.springframework.data.keyvalue.core.query.Query;

public Iterable<Product> findActiveProducts(KeyValueTemplate template) {
    Query criteriaQuery = new Query(
            Criteria.where("status").is("ACTIVE")
    );

    KeyValueQuery<?> query = new KeyValueQuery<>(criteriaQuery);
    return template.find(query, Product.class);
}
```

Trong ví dụ này:

1. `Criteria.where("status")` chỉ định property cần kiểm tra.
2. `.is("ACTIVE")` đặt điều kiện so khớp giá trị.
3. `Query` đóng gói biểu thức điều kiện.
4. `KeyValueQuery` chuyển query sang dạng mà KeyValue operations sử dụng.
5. `find(query, Product.class)` thực hiện tìm kiếm trong keyspace của `Product` và trả về các entity phù hợp.

Có thể kết hợp nhiều điều kiện khi cần lọc chặt hơn. Chẳng hạn, chỉ lấy sản phẩm vừa có trạng thái `ACTIVE`, vừa thuộc danh mục `BOOKS`:

```java
Criteria criteria = Criteria.where("status").is("ACTIVE")
        .and("category").is("BOOKS");

Query criteriaQuery = new Query(criteria);
Iterable<Product> products = template.find(
        new KeyValueQuery<>(criteriaQuery), Product.class
);
```

Tên trong `Criteria.where(...)` là tên property của entity theo metadata ánh xạ, không mặc nhiên là tên cột trong một bảng SQL. Khi đổi tên property hoặc thay đổi mapping, cần rà soát cả những query tham chiếu đến property đó.

### Khi nào dùng truy vấn thuộc tính?

Truy vấn thuộc tính phù hợp với màn hình lọc, tìm kiếm quản trị hoặc tác vụ cần lấy tập entity thỏa một số điều kiện. Ví dụ:

- Lấy tất cả sản phẩm có `status` bằng `ACTIVE`.
- Lấy sản phẩm thuộc một `category` cụ thể.
- Kết hợp trạng thái và danh mục để thu hẹp kết quả.

Không nên giả định rằng mọi adapter đều hỗ trợ cùng một tập toán tử, cách so sánh hoặc cách xử lý property lồng nhau. Cú pháp query có thể giống nhau ở tầng Spring Data, trong khi khả năng thực thi và tối ưu phụ thuộc adapter và query engine được cấu hình.

## 4. Dùng repository để diễn đạt truy vấn theo nghiệp vụ

Nếu ứng dụng đã dùng Spring Data repository, có thể đặt các truy vấn thường gặp thành phương thức có tên theo quy ước. Với repository key-value, ví dụ:

```java
import org.springframework.data.keyvalue.repository.KeyValueRepository;

public interface ProductRepository
        extends KeyValueRepository<Product, String> {

    Iterable<Product> findByStatus(String status);

    Iterable<Product> findByCategoryAndStatus(
            String category,
            String status
    );
}
```

`KeyValueRepository<Product, String>` khai báo kiểu entity và kiểu ID. Tên `findByStatus` biểu đạt truy vấn theo property `status`; `findByCategoryAndStatus` kết hợp hai điều kiện. Cách khai báo này giúp tầng dịch vụ gọi một phương thức mang ý nghĩa nghiệp vụ thay vì tự lắp ghép query ở mọi nơi.

Ví dụ sử dụng:

```java
public Iterable<Product> listActiveBooks(ProductRepository repository) {
    return repository.findByCategoryAndStatus("BOOKS", "ACTIVE");
}
```

Các repository cần được kích hoạt và gắn với cấu hình adapter phù hợp trong ứng dụng. Khả năng phân tích tên phương thức, các toán tử được hỗ trợ và cách thực thi vẫn phụ thuộc vào cấu hình Spring Data KeyValue đang dùng. Với một truy vấn phức tạp hoặc cần kiểm soát biểu thức rõ ràng, có thể chọn API `KeyValueTemplate` và `Criteria`.

## 5. So sánh hai cách truy cập

| Tiêu chí | Tra cứu theo khóa | Tìm kiếm theo thuộc tính |
|---|---|---|
| Đầu vào | ID và kiểu entity | Property cùng điều kiện |
| Kết quả thường gặp | Một entity hoặc không có | Không, một hoặc nhiều entity |
| API tiêu biểu | `findById`, `contains` | `find` với `KeyValueQuery`; repository query method |
| Mục đích | Lấy một đối tượng đã biết định danh | Tìm đối tượng theo dữ liệu mô tả |
| Cấu trúc dữ liệu cần thiết | Ánh xạ khóa tới giá trị | Cơ chế đánh giá điều kiện trên property |
| Điểm cần kiểm tra | Kiểu ID, keyspace, trường hợp không tồn tại | Property hợp lệ, toán tử được hỗ trợ, chi phí lọc |

Với một Map-backed adapter, truy cập theo khóa thường tận dụng cấu trúc map để tìm phần tử theo key. Ngược lại, tìm kiếm theo thuộc tính thường phải kiểm tra các giá trị trong keyspace để xác định phần tử phù hợp, trừ khi adapter có cơ chế chỉ mục hoặc tối ưu riêng. Vì vậy, không nên gán cho mọi truy vấn thuộc tính chi phí tương đương một lần tra cứu ID.

## 6. Thiết kế khi một thuộc tính được tra cứu thường xuyên

Giả sử hệ thống thường xuyên tìm sản phẩm theo `category`. Có ba hướng thiết kế chính:

1. **Chấp nhận truy vấn lọc:** phù hợp khi số lượng entity nhỏ, tần suất tìm kiếm thấp hoặc adapter thực hiện truy vấn đủ nhanh.
2. **Dùng thuộc tính đó làm khóa:** chỉ phù hợp nếu mỗi giá trị là duy nhất và ổn định. Nếu có nhiều sản phẩm cùng category, category không thể thay thế ID của từng sản phẩm.
3. **Tạo chỉ mục phụ hoặc chọn adapter có hỗ trợ chỉ mục:** phù hợp khi truy vấn theo thuộc tính là đường đi thường xuyên và dữ liệu đủ lớn để chi phí quét trở thành vấn đề.

Nếu tự duy trì chỉ mục phụ, ứng dụng phải cập nhật chỉ mục đồng bộ với dữ liệu chính khi thêm, sửa hoặc xóa entity. Ví dụ, khi `category` của sản phẩm thay đổi, ID phải được gỡ khỏi nhóm category cũ và thêm vào nhóm mới. Nếu chỉ cập nhật một phía, kết quả tìm kiếm có thể chứa ID cũ hoặc bỏ sót sản phẩm. Cần xác định rõ cách xử lý lỗi giữa hai thao tác cập nhật, chiến lược phục hồi và khả năng tái tạo chỉ mục.

Trong một ứng dụng dùng Map adapter để học hoặc thử nghiệm, truy vấn thuộc tính giúp hiểu cách lọc dữ liệu. Tuy nhiên, không nên suy ra rằng mô hình Map trong bộ nhớ sẽ có hiệu năng, độ bền hoặc khả năng truy vấn giống một hệ thống key-value chuyên dụng khi triển khai thật.

## 7. Những lỗi thường gặp

**Dùng property thường như thể đó là ID.** `findById("BOOKS", Product.class)` chỉ tìm entity có ID là `BOOKS`; nó không tìm tất cả sản phẩm có `category = "BOOKS"`. Muốn lọc theo category, hãy dùng query hoặc repository method.

**Truyền sai kiểu ID.** Kiểu ID khai báo trong repository và kiểu giá trị dùng để tra cứu phải nhất quán. Nếu entity dùng ID dạng `String`, hãy chuẩn hóa đầu vào trước khi gọi API.

**Cho rằng query thuộc tính luôn trả về một kết quả.** Một điều kiện như `status = ACTIVE` thường khớp với nhiều entity. Nếu nghiệp vụ yêu cầu duy nhất, cần thể hiện và bảo vệ quy tắc duy nhất ở tầng mô hình hoặc cơ chế lưu trữ phù hợp.

**Cho rằng có chỉ mục tự động cho mọi property.** Khả năng tìm kiếm không đồng nghĩa với việc adapter đã tạo chỉ mục. Hãy đánh giá chi phí trên loại adapter, số lượng phần tử và tần suất truy vấn thực tế.

**Bỏ qua trường hợp không tìm thấy.** `findById` có thể không trả về entity. Tầng gọi cần quyết định rõ đó là kết quả bình thường, lỗi nghiệp vụ hay phản hồi HTTP `404`.

**Dùng query không tương thích với adapter.** Một biểu thức có thể hợp lệ ở tầng API nhưng adapter cụ thể có giới hạn về toán tử, kiểu dữ liệu hoặc cách xử lý property. Hãy xác nhận hành vi bằng tài liệu của adapter và kiểm thử tích hợp với đúng cấu hình đang triển khai.

## 8. Quy trình chọn API

Khi triển khai một yêu cầu đọc dữ liệu, có thể đi theo trình tự sau:

1. Xác định đã có ID của entity hay chưa.
2. Nếu đã có ID, dùng `findById(id, Entity.class)` và xử lý trường hợp không tồn tại.
3. Nếu chỉ có điều kiện trên property, dùng `Criteria`/`KeyValueQuery` hoặc repository query method.
4. Xác định kết quả có thể có bao nhiêu phần tử; không giả định điều kiện lọc là duy nhất.
5. Kiểm tra chi phí truy vấn với adapter thực tế. Nếu một property được tra cứu thường xuyên, cân nhắc chỉ mục phụ hoặc adapter có hỗ trợ chỉ mục.
6. Kiểm thử cả trường hợp có kết quả, không có kết quả, nhiều kết quả và dữ liệu thay đổi trong lúc truy vấn.

Tra cứu theo khóa là lựa chọn tự nhiên khi định danh đã biết. Tìm kiếm theo thuộc tính là lựa chọn khi yêu cầu được diễn đạt bằng dữ liệu mô tả. Việc chọn đúng cơ chế giúp code thể hiện rõ ý định và giữ cho mô hình key-value phù hợp với đặc tính của adapter đang sử dụng.
