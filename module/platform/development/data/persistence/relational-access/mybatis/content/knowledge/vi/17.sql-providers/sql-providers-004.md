# Liên kết lớp và phương thức cung cấp SQL

Để một phương thức mapper lấy SQL từ provider, MyBatis phải xác định được hai thông tin: lớp chứa logic cung cấp SQL và phương thức cụ thể cần gọi trong lớp đó. Liên kết này được khai báo bằng các annotation như `@SelectProvider`, `@InsertProvider`, `@UpdateProvider`, `@DeleteProvider`.

Cách rõ ràng nhất khi bắt đầu là khai báo tường minh `type` và `method`. Kiểu kết quả và tham số vẫn nằm ở phương thức mapper; provider chỉ cung cấp câu SQL.

## 1. Hai đầu của liên kết

```java
@SelectProvider(type = ProductSqlProvider.class, method = "selectById")
ProductView findById(@Param("id") long id);
```

Khai báo này có nghĩa:

```text
ProductMapper.findById(...)
    -> ProductSqlProvider.selectById(...)
    -> Chuỗi SQL
    -> MyBatis bind tham số và thực thi
```

Tên phương thức mapper là `findById`, còn tên phương thức provider là `selectById`. Hai tên không cần giống nhau khi `method` đã được chỉ định rõ.

| Thành phần | Giá trị trong ví dụ | Ý nghĩa |
| --- | --- | --- |
| `type` | `ProductSqlProvider.class` | Lớp mà MyBatis tìm phương thức cung cấp SQL |
| `method` | `"selectById"` | Tên phương thức Java trong lớp provider |
| Phương thức mapper | `findById` | Hợp đồng ứng dụng gọi và tên dùng trong định danh statement |
| Kiểu trả về mapper | `ProductView` | Kiểu dữ liệu cần nhận sau khi thực thi và ánh xạ |

`method` chỉ là tên method, không phải định danh statement có namespace và cũng không phải tên lớp đầy đủ.

## 2. Ví dụ đầy đủ với provider static

### Đối tượng kết quả

Ví dụ giả định bảng `product` có các cột `id`, `display_name`, `unit_price`:

```java
package example.model;

import java.math.BigDecimal;

public class ProductView {
    private Long id;
    private String displayName;
    private BigDecimal unitPrice;

    public ProductView() {
    }

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public String getDisplayName() {
        return displayName;
    }

    public void setDisplayName(String displayName) {
        this.displayName = displayName;
    }

    public BigDecimal getUnitPrice() {
        return unitPrice;
    }

    public void setUnitPrice(BigDecimal unitPrice) {
        this.unitPrice = unitPrice;
    }
}
```

### Lớp provider

```java
package example.persistence;

public final class ProductSqlProvider {

    private ProductSqlProvider() {
    }

    public static String selectById() {
        return "SELECT id, "
                + "display_name AS displayName, "
                + "unit_price AS unitPrice "
                + "FROM product "
                + "WHERE id = #{id}";
    }
}
```

### Mapper

```java
package example.persistence;

import example.model.ProductView;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.SelectProvider;

public interface ProductMapper {

    @SelectProvider(type = ProductSqlProvider.class, method = "selectById")
    ProductView findById(@Param("id") long id);
}
```

Provider trả một SQL có placeholder `#{id}`. Dù phương thức `selectById()` không nhận tham số Java, MyBatis vẫn bind được `id` từ phương thức mapper sau khi lấy SQL.

Đây là hai giai đoạn riêng: gọi provider để có SQL, rồi giải quyết các placeholder bằng tham số của mapper. Không cần truyền mọi giá trị đầu vào vào provider nếu provider không dùng chúng để lựa chọn cấu trúc SQL.

Ví dụ dùng alias để khớp các thuộc tính JavaBean. Không cần thêm `@Results` chỉ để giải thích liên kết provider; trong ứng dụng có mapping riêng, `@Results` hoặc `@ResultMap` vẫn có thể được dùng cùng `@SelectProvider`.

## 3. Vì sao static method là một lựa chọn đơn giản?

Với phương thức `public static`, MyBatis có thể gọi method mà không cần tạo instance provider để thực thi nó. Lớp ví dụ có constructor private vì nó không cần được khởi tạo.

Điều kiện này áp dụng cho cách liên kết tường minh tới static method ở trên. Nếu sau đó dùng cơ chế resolver cần tạo một đối tượng provider, yêu cầu về constructor có thể khác; không nên giữ constructor private chỉ vì các method cung cấp SQL đều static.

Static không đồng nghĩa phải có trạng thái dùng chung. Trong một provider động, các biến như `StringBuilder` hoặc danh sách điều kiện nên là biến cục bộ của từng lời gọi:

```java
public static String search(java.util.Map<String, Object> parameters) {
    StringBuilder sql = new StringBuilder("SELECT id FROM product");
    if (parameters.get("categoryId") != null) {
        sql.append(" WHERE category_id = #{categoryId}");
    }
    return sql.toString();
}
```

Đoạn này minh họa một method provider khác dành cho mapper có tham số tên `categoryId`. Không đặt `StringBuilder` vào biến static rồi tiếp tục append theo từng request, vì điều kiện có thể bị lẫn giữa các lần gọi và các luồng.

## 4. Nếu dùng instance method

Một provider cũng có thể dùng method instance có thể được MyBatis gọi theo cơ chế khởi tạo thông thường:

```java
package example.persistence;

public class ProductSqlProvider {

    public ProductSqlProvider() {
    }

    public String selectById() {
        return "SELECT id, "
                + "display_name AS displayName, "
                + "unit_price AS unitPrice "
                + "FROM product WHERE id = #{id}";
    }
}
```

Đây là cách cài đặt thay thế cho lớp static trước, không phải một lớp trùng tên cần giữ đồng thời.

Provider cần có cách khởi tạo phù hợp; public constructor không tham số là lựa chọn rõ ràng cho ví dụ. Không mặc định MyBatis sẽ tìm một bean Spring cùng kiểu rồi tự inject các service hoặc dependency vào provider.

Một lớp được đánh dấu `@Component` không tự thay đổi ý nghĩa của `type = ProductSqlProvider.class` thành “lấy bean này từ Spring” trong cơ chế provider mặc định. Nếu provider cần nhiều dependency nghiệp vụ, nên xem lại ranh giới trách nhiệm trước khi tìm cách nối vòng đời framework vào việc tạo SQL.

## 5. Chữ ký provider không phải bản sao của chữ ký mapper

Ví dụ mapper:

```java
@SelectProvider(type = ProductSqlProvider.class, method = "search")
java.util.List<ProductView> search(
        @Param("categoryId") Long categoryId,
        @Param("minPrice") java.math.BigDecimal minPrice);
```

Provider có thể nhận map tham số:

```java
public static String search(java.util.Map<String, Object> parameters) {
    StringBuilder sql = new StringBuilder();
    sql.append("SELECT id, display_name AS displayName, ");
    sql.append("unit_price AS unitPrice FROM product WHERE 1 = 1 ");

    if (parameters.get("categoryId") != null) {
        sql.append("AND category_id = #{categoryId} ");
    }
    if (parameters.get("minPrice") != null) {
        sql.append("AND unit_price >= #{minPrice} ");
    }

    sql.append("ORDER BY id");
    return sql.toString();
}
```

Tên trong ba vị trí phải thống nhất:

```text
@Param("minPrice")
    -> parameters.get("minPrice")
    -> #{minPrice}
```

Method provider cần có chữ ký mà MyBatis hỗ trợ cho dạng tham số mapper đang dùng. Không phải mọi tổ hợp tham số Java tùy ý đều được tự động tiêm theo tên hay theo kiểu.

Đặc biệt, đừng nhầm tên trong `method = "search"` với việc MyBatis sẽ chọn một overload giống cách trình biên dịch Java chọn lời gọi bình thường. Liên kết provider dùng quy tắc phản chiếu riêng của MyBatis; sử dụng tên method duy nhất giúp tránh mơ hồ.

## 6. Không overload method provider để phân biệt câu lệnh

Thiết kế sau dễ gây lỗi liên kết:

```java
public static String selectById() {
    return "SELECT id FROM product WHERE id = #{id}";
}

public static String selectById(java.util.Map<String, Object> parameters) {
    return "SELECT id FROM product WHERE id = #{id}";
}
```

Cả hai đều là public method có cùng tên và đều cung cấp SQL. MyBatis có thể không xác định được duy nhất method ứng với `method = "selectById"`; nó không dùng cơ chế overload Java để suy luận từ phương thức mapper như một lời gọi viết trực tiếp.

Nên dùng tên khác theo mục đích:

```text
selectById
selectByCategory
selectForSearch
selectForExport
```

Tương tự, tránh overload nhiều phương thức mapper cùng tên với mong muốn mỗi overload có một statement độc lập. Định danh statement mapper thông thường dựa trên namespace và tên phương thức, không bao gồm danh sách kiểu tham số.

Một provider method có thể được nhiều phương thức mapper tham chiếu nếu cấu trúc SQL và hợp đồng tham số thực sự tương thích. Tuy vậy, mỗi phương thức mapper vẫn có định danh statement riêng; tên provider không thay thế định danh đó.

## 7. Phân biệt ba kiểu tên trong hệ thống

| Kiểu tên | Ví dụ | Dùng ở đâu |
| --- | --- | --- |
| Tên lớp provider | `example.persistence.ProductSqlProvider` | `type` nhận class literal của lớp |
| Tên method provider | `selectById` | `method` nhận tên method trong lớp provider |
| Định danh statement mapper | `example.persistence.ProductMapper.findById` | Cấu hình, logging và tham chiếu tới statement mapper |

Vì vậy, không viết:

```java
method = "example.persistence.ProductSqlProvider.selectById"
```

nếu mục đích là tìm method tên `selectById` trong lớp đã được chỉ định ở `type`. MyBatis không tách một tên đầy đủ như vậy thành lớp và method cho thuộc tính `method` thông thường.

Nếu dùng `@ResultMap`, định danh result map lại là một loại tên khác, ví dụ `example.persistence.ProductMapper.productViewMap`. Nó quy định cách ánh xạ dữ liệu, không chọn method provider.

## 8. type và dạng viết tắt value

Trong các API MyBatis hiện đại hỗ trợ alias này, `value` có vai trò tương đương với `type`. Có thể thấy mapper viết theo dạng:

```java
@SelectProvider(value = ProductSqlProvider.class, method = "selectById")
```

Cách viết với `type` làm rõ ý nghĩa lớp provider và được dùng nhất quán trong bài:

```java
@SelectProvider(type = ProductSqlProvider.class, method = "selectById")
```

Không khai báo `type` và `value` thành hai lớp khác nhau. Chúng không chỉ định hai provider dự phòng hay một danh sách lựa chọn; chúng là các cách biểu diễn cùng thông tin lớp provider trong API hỗ trợ tương ứng.

Với dự án đang dùng một phiên bản MyBatis cụ thể, luôn đối chiếu API thực tế trong dependency trước khi áp dụng một cách viết mới. Không cần thay đổi một liên kết tường minh đang hoạt động chỉ để dùng cú pháp ngắn hơn.

## 9. Bỏ method bằng ProviderMethodResolver

MyBatis có cơ chế resolver để chọn method provider khi không khai báo `method` tường minh. Với `ProviderMethodResolver` mặc định, một cách tổ chức thông dụng là dùng method provider trùng tên với phương thức mapper.

Ví dụ provider:

```java
package example.persistence;

import org.apache.ibatis.builder.annotation.ProviderMethodResolver;

public class ConventionProductSqlProvider implements ProviderMethodResolver {

    public ConventionProductSqlProvider() {
    }

    public static String findById() {
        return "SELECT id, "
                + "display_name AS displayName, "
                + "unit_price AS unitPrice "
                + "FROM product WHERE id = #{id}";
    }
}
```

Mapper tương ứng:

```java
@SelectProvider(type = ConventionProductSqlProvider.class)
ProductView findById(@Param("id") long id);
```

Lớp implement `ProviderMethodResolver` sử dụng quy tắc chọn method mặc định của interface. Vì mapper gọi `findById`, resolver tìm method cung cấp SQL phù hợp có tên `findById`.

Điểm khác với ví dụ static đầu bài: MyBatis cần tạo một đối tượng resolver để thực hiện bước chọn method, dù method cung cấp SQL cuối cùng là static. Vì vậy, provider ví dụ này có public constructor không tham số.

Không nên bỏ `method` rồi mặc định tên mapper luôn được sử dụng, bất kể lớp provider có resolver hay không. Khi không chỉ định method, các quy tắc resolver và quy ước mặc định của MyBatis mới quyết định cách chọn. Với một liên kết cần dễ đọc và ít ngầm định, khai báo rõ `method` vẫn là lựa chọn tốt.

Nếu dùng quy ước resolver, thao tác đổi tên phương thức mapper phải được xem xét cùng tên method provider. Compiler vẫn có thể chấp nhận mapper sau đổi tên nhưng bước liên kết không còn tìm được SQL theo quy ước cũ.

## 10. ProviderContext là metadata được MyBatis cung cấp

Trong những provider cần biết ngữ cảnh mapper, MyBatis có thể cung cấp `org.apache.ibatis.builder.annotation.ProviderContext`. Context cho biết những thông tin như interface mapper, phương thức mapper và database id đã được cấu hình.

Nó phục vụ việc lựa chọn hoặc tạo SQL theo metadata; nó không phải tham số nghiệp vụ mà người gọi phải truyền thêm vào phương thức mapper.

Ví dụ một chữ ký có thể sử dụng khi cần context:

```java
public static String selectById(
        org.apache.ibatis.builder.annotation.ProviderContext context) {
    return "SELECT id, display_name AS displayName, "
            + "unit_price AS unitPrice FROM product WHERE id = #{id}";
}
```

Ví dụ này minh họa điểm MyBatis cung cấp context; thân SQL chưa cần dùng metadata nên vẫn có thể dùng bản không tham số đơn giản hơn. Chỉ thêm context khi có nhu cầu cụ thể, chẳng hạn một quy tắc tạo SQL phụ thuộc mapper hoặc dialect đã được xác định.

Không kỳ vọng các tham số kiểu `DataSource`, service hoặc một bean tùy ý cũng tự được tiêm vào provider tương tự `ProviderContext`.

## 11. Liên kết provider không thay đổi ngữ nghĩa annotation

Bốn annotation có cùng kiểu liên kết lớp và method:

```text
@SelectProvider   -> SQL đọc
@InsertProvider   -> SQL thêm
@UpdateProvider   -> SQL cập nhật
@DeleteProvider   -> SQL xóa
```

Tên method provider không tự quyết định loại thao tác. Một method tên `updateProduct` được tham chiếu bằng `@SelectProvider` không khiến MyBatis tự đổi annotation thành `@UpdateProvider`.

Cần giữ đồng bộ ba phần: loại annotation, SQL thực sự trả về và kiểu trả về của phương thức mapper. Với thao tác ghi, còn cần xét cấu hình khóa sinh tự động nếu có và giao dịch hiện hành.

Provider không tự mở một giao dịch riêng. Dùng provider hay SQL tĩnh vẫn phải tuân theo ranh giới `SqlSession` hoặc tích hợp Spring mà ứng dụng đã cấu hình.

## 12. Đăng ký mapper và sử dụng

Với MyBatis trực tiếp, đăng ký `ProductMapper` vào `Configuration`:

```java
configuration.addMapper(ProductMapper.class);
```

Không đăng ký `ProductSqlProvider` bằng `addMapper`. Provider là lớp được annotation tham chiếu, không phải mapper interface của ứng dụng.

Khi đã có factory:

```java
try (org.apache.ibatis.session.SqlSession session = factory.openSession()) {
    ProductMapper mapper = session.getMapper(ProductMapper.class);
    ProductView product = mapper.findById(42L);

    if (product != null) {
        System.out.println(product.getDisplayName());
    }
}
```

Trong Spring Boot đã cấu hình MyBatis, mapper được đăng ký qua cơ chế scan hoặc annotation phù hợp rồi inject như bình thường. Package của provider không cần được scan như một mapper riêng; điều quan trọng là class provider được tham chiếu đúng và có mặt trên classpath.

## 13. Kiểm tra liên kết theo từng giai đoạn

| Giai đoạn | Điều được kiểm tra hoặc có thể phát sinh lỗi |
| --- | --- |
| Biên dịch Java | Lớp dùng trong class literal có tồn tại và truy cập được hay không |
| Đăng ký mapper, xây statement | Annotation có chỉ tới một provider method có thể xác định được hay không |
| Gọi provider | Chữ ký tham số và yêu cầu khởi tạo có đáp ứng được không |
| Tạo và bind SQL | SQL có placeholder phù hợp với tham số mapper không |
| Thực thi JDBC | SQL có hợp lệ với schema và dialect thật không |
| Ánh xạ kết quả | Kiểu và cấu trúc dữ liệu có khớp kiểu trả về không |

Compiler kiểm tra được `ProductSqlProvider.class`, nhưng `method = "selectById"` là chuỗi. Nếu đổi tên method provider mà không sửa annotation, Java có thể vẫn biên dịch. Lỗi chỉ xuất hiện khi MyBatis phân tích hoặc sử dụng liên kết.

Không phải mọi lỗi provider đều là lỗi SQL. Nếu method chưa được tìm thấy, chưa có lý do để sửa alias hay chỉ mục. Nếu liên kết đúng nhưng SQL không bind được, hãy đối chiếu tên tham số thay vì đổi tên method provider.

## 14. Những lỗi điển hình

| Biểu hiện | Nguyên nhân cần kiểm tra |
| --- | --- |
| Không tìm được method provider | `method` sai tên hoặc method không public |
| Có nhiều method ứng viên | Overload nhiều public method cung cấp SQL cùng tên |
| Không tạo được provider/resolver | Constructor không đáp ứng cách khởi tạo đang dùng |
| Method đã đổi tên nhưng annotation còn tên cũ | Liên kết chuỗi chưa được cập nhật |
| Resolver không tìm được method theo quy ước | Tên mapper và provider không còn khớp hoặc method không phù hợp |
| Lỗi bind tham số | Placeholder hoặc tên map không khớp `@Param` |
| SQL chạy được nhưng trường DTO null | Projection và result mapping chưa khớp |

Phương thức cung cấp SQL nên trả `String`, một dạng đáp ứng hợp đồng SQL văn bản mà MyBatis hỗ trợ. Không khai báo provider trả `ProductView` với suy nghĩ nó là implementation của mapper; đối tượng kết quả chỉ được tạo sau khi SQL thực thi.

Nếu provider có logic phức tạp, có thể gọi trực tiếp method đó để kiểm tra chuỗi SQL. Nhưng bài kiểm tra này không chứng minh annotation đã chỉ đúng method hay MyBatis đã truyền đúng đầu vào.

## 15. Kiểm thử liên kết thật

Một bộ kiểm thử hữu ích nên có hai lớp bằng chứng:

1. Kiểm thử provider với các đầu vào cần thiết, xác nhận SQL và placeholder đúng.
2. Kiểm thử mapper thật, xác nhận MyBatis tìm đúng provider, bind được tham số và trả dữ liệu đúng.

Với ví dụ `findById`, chuẩn bị một sản phẩm có mã xác định, gọi mapper và kiểm tra từng giá trị `id`, `displayName`, `unitPrice`. Thử thêm mã không tồn tại để xác nhận kết quả vắng mặt theo hợp đồng phương thức.

Nếu dùng `ProviderMethodResolver`, cần có kiểm thử khởi tạo mapper hoặc gọi mapper thực tế sau các thay đổi tên. Một unit test chỉ gọi trực tiếp `ConventionProductSqlProvider.findById()` vẫn có thể thành công khi tên phương thức mapper đã đổi và liên kết theo quy ước đã hỏng.

Giữ tên lớp provider, tên method và tên tham số như các phần của một hợp đồng. Liên kết tường minh giúp xác định nhanh SQL đến từ đâu; liên kết theo quy ước giảm phần khai báo nhưng cần kỷ luật đặt tên và kiểm thử tương ứng. Khi cả hai đầu thống nhất, mapper có thể giữ API ngắn gọn còn logic tạo SQL được tổ chức tại lớp riêng.