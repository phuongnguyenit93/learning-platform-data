# Khai báo truy vấn bằng @Select

`@Select` cho phép đặt câu SQL đọc dữ liệu ngay trên một phương thức mapper Java. Khi ứng dụng gọi phương thức đó, MyBatis lấy tham số, bind vào SQL, chạy truy vấn qua JDBC rồi ánh xạ kết quả về kiểu trả về đã khai báo.

Cách này phù hợp với các truy vấn ngắn, có cấu trúc rõ và dễ đọc ngay trong mã Java. Developer vẫn chủ động viết SQL; MyBatis đảm nhiệm phần nối giữa lời gọi phương thức, tham số JDBC và đối tượng kết quả.

## 1. Hình dung luồng thực thi

Giả sử ứng dụng cần tìm tên sản phẩm theo mã định danh:

```java
package example.persistence;

import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;

public interface ProductMapper {

    @Select("SELECT display_name FROM product WHERE id = #{id}")
    String findDisplayNameById(@Param("id") long id);
}
```

Lời gọi:

```java
String name = mapper.findDisplayNameById(42L);
```

Luồng xử lý tương ứng:

```text
Gọi ProductMapper.findDisplayNameById(42L)
    -> Mapper proxy tìm câu SQL của phương thức
    -> Thay #{id} bằng placeholder JDBC ?
    -> Bind giá trị 42L vào PreparedStatement
    -> Chạy SELECT
    -> Đọc cột display_name
    -> Trả về String hoặc null nếu không có kết quả
```

Mapper là một interface; ứng dụng không phải tự viết lớp `ProductMapperImpl`. MyBatis tạo proxy thực thi interface sau khi mapper đã được đăng ký vào cấu hình.

Cần phân biệt `org.apache.ibatis.annotations.Select` với annotation từ các thư viện khác có tên gần giống. `@Select` thuộc MyBatis và phải được đặt trên phương thức mapper mà MyBatis quản lý.

## 2. Cấu trúc cơ bản của một phương thức @Select

Một phương thức gồm ba hợp đồng liên quan với nhau:

```java
@Select("SELECT id FROM product WHERE sku = #{sku}")
Long findIdBySku(@Param("sku") String sku);
```

| Thành phần | Vai trò |
| --- | --- |
| SQL trong `@Select` | Xác định bảng, cột, điều kiện, sắp xếp và phép tính |
| Tham số Java và `@Param` | Cung cấp dữ liệu cho các placeholder trong SQL |
| Kiểu trả về `Long` | Cho MyBatis biết kết quả cần được chuyển thành kiểu nào |

Annotation không tự sinh điều kiện theo tên phương thức. Tên `findIdBySku` giúp người đọc hiểu ý định, còn SQL thực sự được chạy chính là chuỗi khai báo trong `@Select`.

Một phương thức tên `findBySku` nhưng có SQL `WHERE id = #{sku}` vẫn chạy theo SQL đó. Vì vậy, việc review phải đối chiếu cả tên phương thức, tham số và nội dung SQL.

## 3. Ví dụ hoàn chỉnh: đọc sản phẩm thành đối tượng

Các ví dụ sau giả định bảng `product` có các cột:

| Cột | Ý nghĩa |
| --- | --- |
| `id` | Mã định danh sản phẩm |
| `category_id` | Nhóm sản phẩm |
| `display_name` | Tên hiển thị |
| `unit_price` | Đơn giá dạng số thập phân |

Đối tượng nhận kết quả dùng JavaBean để việc ánh xạ thuộc tính dễ quan sát:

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

Mapper khai báo SQL và ánh xạ tên cột sang tên thuộc tính:

```java
package example.persistence;

import example.model.ProductView;
import java.util.List;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Result;
import org.apache.ibatis.annotations.ResultMap;
import org.apache.ibatis.annotations.Results;
import org.apache.ibatis.annotations.Select;

public interface ProductMapper {

    @Select("""
        SELECT id, display_name, unit_price
        FROM product
        WHERE id = #{id}
        """)
    @Results(id = "productViewMap", value = {
        @Result(id = true, column = "id", property = "id"),
        @Result(column = "display_name", property = "displayName"),
        @Result(column = "unit_price", property = "unitPrice")
    })
    ProductView findById(@Param("id") long id);

    @Select("""
        SELECT id, display_name, unit_price
        FROM product
        WHERE category_id = #{categoryId}
        ORDER BY id
        """)
    @ResultMap("productViewMap")
    List<ProductView> findByCategoryId(
            @Param("categoryId") long categoryId);

    @Select("""
        SELECT COUNT(*)
        FROM product
        WHERE category_id = #{categoryId}
        """)
    long countByCategoryId(@Param("categoryId") long categoryId);
}
```

Ví dụ dùng text block, một tính năng chuẩn từ Java 15. Với dự án dùng Java cũ hơn, có thể dùng chuỗi nối hoặc mảng chuỗi như phần tiếp theo.

`@Results` định nghĩa cách đọc cột vào thuộc tính. `@ResultMap("productViewMap")` tái sử dụng ánh xạ đó cho phương thức khác trong cùng mapper. Định danh đầy đủ của result map được đặt trong namespace của mapper, nên khi tham chiếu từ mapper khác phải dùng tên đầy đủ phù hợp.

`@Result(id = true, ...)` đánh dấu thuộc tính định danh cho ánh xạ. Nó không tạo khóa chính trong cơ sở dữ liệu và không tự làm SQL chỉ trả về một dòng. Tính duy nhất của truy vấn vẫn phụ thuộc vào điều kiện và ràng buộc dữ liệu.

## 4. Viết SQL nhiều dòng trong annotation

### Dùng text block

```java
@Select("""
    SELECT id, display_name, unit_price
    FROM product
    WHERE category_id = #{categoryId}
    ORDER BY id
    """)
```

Text block giữ SQL gần với định dạng thường dùng trong công cụ truy vấn. Đây là lựa chọn thuận tiện khi phiên bản Java của dự án hỗ trợ.

### Dùng mảng chuỗi

```java
@Select({
    "SELECT id, display_name, unit_price",
    "FROM product",
    "WHERE category_id = #{categoryId}",
    "ORDER BY id"
})
```

MyBatis kết hợp các phần thành một câu SQL với khoảng trắng giữa các phần. Mỗi phần không phải một lệnh truy vấn độc lập.

### Dùng phép nối chuỗi hằng

```java
@Select("SELECT id, display_name, unit_price "
        + "FROM product "
        + "WHERE category_id = #{categoryId} "
        + "ORDER BY id")
```

Khi tự nối chuỗi, phải giữ khoảng trắng cần thiết. Thiếu khoảng trắng có thể tạo SQL như `unit_priceFROM product`, chỉ bị phát hiện khi parse hoặc thực thi SQL.

Giá trị annotation phải là biểu thức hằng hợp lệ theo quy tắc Java. Không thể đọc một biến môi trường, gọi phương thức tùy ý hoặc ghép một giá trị request vào annotation lúc chạy. Dữ liệu thay đổi theo từng lời gọi phải đi qua tham số mapper và placeholder phù hợp.

## 5. Bind tham số với #{...}

### Một tham số và tên rõ ràng

```java
@Select("SELECT display_name FROM product WHERE id = #{id}")
String findDisplayNameById(@Param("id") long id);
```

`@Param("id")` tạo tên tham số mà SQL sử dụng. Đối với một số hình thức truyền một tham số đơn giản, MyBatis có thể bind mà không cần `@Param`; tuy vậy, khai báo tên tường minh giúp mã dễ đọc và ít phụ thuộc vào việc suy luận tên.

### Nhiều tham số

```java
@Select("""
    SELECT id, display_name, unit_price
    FROM product
    WHERE category_id = #{categoryId}
      AND unit_price >= #{minPrice}
    ORDER BY id
    """)
@ResultMap("productViewMap")
List<ProductView> findByCategoryAndMinPrice(
        @Param("categoryId") long categoryId,
        @Param("minPrice") java.math.BigDecimal minPrice);
```

Ví dụ này được đặt cùng mapper đã có `productViewMap`. Hai tên trong `#{...}` khớp với hai giá trị trong `@Param`, không phụ thuộc tên biến có được lưu trong bytecode hay không.

Nếu SQL viết `#{price}` nhưng chỉ khai báo `@Param("minPrice")`, MyBatis không thể giải quyết tham số mong muốn và thường báo lỗi bind tham số trước khi có kết quả truy vấn.

Ngoài ra, truyền `minPrice = null` vào phép so sánh `unit_price >= ?` không tự có nghĩa là bỏ điều kiện. Theo ngữ nghĩa SQL, so sánh với `NULL` không chọn được các dòng như một điều kiện thông thường. Nếu tham số là bộ lọc tùy chọn, cần SQL động hoặc một thiết kế truy vấn khác có chủ đích.

### Một đối tượng chứa điều kiện

Có thể dùng một JavaBean, chẳng hạn `ProductFilter`, có getter `getCategoryId()` và `getMinPrice()`:

```java
@Select("""
    SELECT id, display_name, unit_price
    FROM product
    WHERE category_id = #{filter.categoryId}
      AND unit_price >= #{filter.minPrice}
    ORDER BY id
    """)
@ResultMap("productViewMap")
List<ProductView> findByFilter(@Param("filter") ProductFilter filter);
```

Tiền tố `filter` xuất phát từ `@Param("filter")`. Nếu đã đặt tên này, SQL nên dùng đường dẫn `filter.categoryId`, `filter.minPrice` tương ứng thay vì trộn với cách tham chiếu không có tiền tố.

## 6. Phân biệt #{...} và ${...}

Với điều kiện dữ liệu, dùng bind parameter:

```java
@Select("SELECT id FROM product WHERE display_name = #{name}")
Long findIdByName(@Param("name") String name);
```

MyBatis đưa giá trị vào `PreparedStatement`. Một tên chứa dấu nháy đơn vẫn được xử lý như dữ liệu, không phải được ghép trực tiếp vào cú pháp SQL.

Không thay bằng:

```java
@Select("SELECT id FROM product WHERE display_name = '${name}'")
```

`${name}` là thay thế văn bản. Nếu giá trị có nguồn từ bên ngoài và không được kiểm soát đúng, nó có thể thay đổi cấu trúc SQL. Thêm dấu nháy đơn quanh `${...}` không làm nó trở thành tham số bind an toàn.

Ngược lại, placeholder bind không đại diện cho tên bảng, tên cột hoặc từ khóa sắp xếp. Ví dụ:

```sql
ORDER BY #{sortColumn}
```

không có nghĩa là sắp xếp theo tên cột mà người gọi truyền vào. Nó bind một giá trị vào vị trí biểu thức, và có thể cho kết quả không đúng ý định hoặc bị hệ quản trị từ chối. Nếu cần nhiều kiểu sắp xếp, hãy chọn trong các phương án SQL cố định hoặc một danh sách cho phép được thiết kế rõ ràng.

## 7. Ánh xạ kết quả: annotation SQL chưa đủ cho mọi tên cột

`@Select` xác định SQL; việc biến một dòng thành đối tượng còn phụ thuộc vào quy tắc ánh xạ.

Có ba cách thường dùng cho cột dạng `snake_case` và thuộc tính Java dạng `camelCase`:

| Cách | Ví dụ | Điểm cần cân nhắc |
| --- | --- | --- |
| Alias trong SQL | `display_name AS displayName` | Quy tắc nằm ngay trong projection |
| `@Results` | `column = "display_name", property = "displayName"` | Tường minh và có thể tái sử dụng qua `@ResultMap` |
| `mapUnderscoreToCamelCase` | Cấu hình MyBatis để khớp `display_name` với `displayName` | Ảnh hưởng các ánh xạ tự động liên quan trong cấu hình |

Ví dụ dùng alias và ánh xạ tự động vào JavaBean:

```java
@Select("""
    SELECT id,
           display_name AS displayName,
           unit_price AS unitPrice
    FROM product
    WHERE id = #{id}
    """)
ProductView findAliasedById(@Param("id") long id);
```

Không nên mặc định mọi dự án đã bật `mapUnderscoreToCamelCase`. Trong cấu hình lõi MyBatis, tùy chọn này mặc định là `false`; ứng dụng hoặc framework tích hợp có thể cấu hình lại. Nếu chưa xác nhận cấu hình và muốn hợp đồng mapper dễ thấy, dùng alias hoặc `@Results` tường minh.

Khi join nhiều bảng có cột trùng tên như `id`, hãy chọn cột cụ thể và đặt alias riêng. `SELECT *` có thể làm kết quả khó ánh xạ và khiến thay đổi schema ảnh hưởng DTO ngoài ý muốn.

Đối với đối tượng bất biến hoặc record, cần thiết kế constructor mapping tương ứng; ví dụ JavaBean trong bài không có nghĩa là mọi kiểu đối tượng đều được dựng bằng setter.

## 8. Chọn kiểu trả về theo số dòng và ý nghĩa dữ liệu

### Một đối tượng

```java
ProductView findById(@Param("id") long id);
```

Với cơ chế mapper thông thường, phương thức trả một đối tượng dùng ngữ nghĩa lấy một kết quả:

- Không có dòng: trả `null`.
- Có một dòng: trả đối tượng đã ánh xạ.
- Có nhiều hơn một dòng: phát sinh lỗi quá nhiều kết quả, thường là `TooManyResultsException`.

Khai báo kiểu trả về là `ProductView` không tự thêm `LIMIT 1`. Nếu SQL không bảo đảm tính duy nhất, lỗi là tín hiệu cần kiểm tra lại hợp đồng truy vấn hoặc dữ liệu.

Thêm giới hạn một dòng chỉ để tránh lỗi có thể che đi dữ liệu trùng. Nếu nghiệp vụ thật sự yêu cầu “sản phẩm mới nhất”, truy vấn phải có thứ tự xác định và cú pháp giới hạn phù hợp với cơ sở dữ liệu đang dùng.

### Danh sách đối tượng

```java
List<ProductView> findByCategoryId(
        @Param("categoryId") long categoryId);
```

Khi không có dòng, kết quả danh sách thông thường là danh sách rỗng. Mỗi dòng được ánh xạ thành một phần tử. Cần `ORDER BY` nếu người gọi dựa vào thứ tự; thứ tự vật lý của dữ liệu không phải một cam kết của SQL.

Danh sách không tự được phân trang. Với truy vấn có thể trả nhiều dữ liệu, hãy thiết kế điều kiện, phân trang hoặc cơ chế đọc phù hợp thay vì tải toàn bộ chỉ vì phương thức trả `List`.

### Giá trị đơn

```java
@Select("SELECT COUNT(*) FROM product WHERE category_id = #{categoryId}")
long countByCategoryId(@Param("categoryId") long categoryId);
```

`COUNT(*)` không có `GROUP BY` vẫn trả một dòng với giá trị `0` khi không có dòng phù hợp. Vì vậy, `long` phù hợp cho ví dụ này.

Với một phép tổng có thể trả SQL `NULL`, kiểu tham chiếu thường cần thiết để bảo toàn trạng thái đó:

```java
@Select("SELECT SUM(unit_price) FROM product WHERE category_id = #{categoryId}")
java.math.BigDecimal sumPriceByCategoryId(
        @Param("categoryId") long categoryId);
```

Không dùng primitive nếu truy vấn có thể không có kết quả hoặc trả `NULL` mà chưa có chính sách chuyển đổi. Phương thức mapper trả primitive không thể trả giá trị Java `null`.

## 9. Đăng ký mapper trước khi gọi

### Dùng MyBatis trực tiếp

Ví dụ sau giả định ứng dụng đã có một `javax.sql.DataSource` được cấu hình cho cơ sở dữ liệu:

```java
import example.persistence.ProductMapper;
import javax.sql.DataSource;
import org.apache.ibatis.mapping.Environment;
import org.apache.ibatis.session.Configuration;
import org.apache.ibatis.session.SqlSession;
import org.apache.ibatis.session.SqlSessionFactory;
import org.apache.ibatis.session.SqlSessionFactoryBuilder;
import org.apache.ibatis.transaction.jdbc.JdbcTransactionFactory;

public final class ProductQueryExample {

    public static void run(DataSource dataSource) {
        Environment environment = new Environment(
                "development",
                new JdbcTransactionFactory(),
                dataSource);

        Configuration configuration = new Configuration(environment);
        configuration.addMapper(ProductMapper.class);

        SqlSessionFactory factory =
                new SqlSessionFactoryBuilder().build(configuration);

        try (SqlSession session = factory.openSession()) {
            ProductMapper mapper = session.getMapper(ProductMapper.class);
            System.out.println(mapper.countByCategoryId(10L));
        }
    }
}
```

`addMapper` đăng ký interface và các câu lệnh annotation. `getMapper` lấy proxy gắn với session hiện tại. Khối `try` có tài nguyên bảo đảm session được đóng sau khi sử dụng.

Ví dụ xây factory trong một phương thức để minh họa mối liên hệ cấu hình. Trong ứng dụng thực, thường xây và tái sử dụng một `SqlSessionFactory` theo vòng đời ứng dụng, thay vì xây mới cho mỗi truy vấn. Không chia sẻ cùng một `SqlSession` thủ công cho nhiều luồng.

### Dùng tích hợp Spring Boot

Với ứng dụng đã cấu hình MyBatis Spring Boot, mapper thường được phát hiện bằng `@Mapper` trên interface hoặc bằng `@MapperScan` trên lớp cấu hình. Sau đó ứng dụng inject mapper và để thành phần tích hợp quản lý session.

```java
import org.apache.ibatis.annotations.Mapper;

@Mapper
public interface ProductMapper {
    // Các phương thức @Select.
}
```

Không nhất thiết phải dùng đồng thời cả `@Mapper` và `@MapperScan`; chọn cách đăng ký nhất quán với cấu hình dự án. Annotation `@Mapper` cũng không thay thế cấu hình `DataSource` và các dependency tích hợp cần thiết.

Trong luồng Spring đã inject mapper, không tự mở thêm một session riêng chỉ để gọi cùng phương thức. Điều đó có thể tạo ranh giới kết nối và giao dịch khác với ranh giới mà ứng dụng đang quản lý.

## 10. Một bộ lọc tùy chọn với <script>

`@Select` có thể chứa SQL động khi dùng thẻ `<script>` với language driver XML mặc định của MyBatis. Ví dụ sau đặt cùng mapper có `productViewMap`:

```java
@Select("""
    <script>
    SELECT id, display_name, unit_price
    FROM product
    WHERE category_id = #{categoryId}
    <if test="maxPrice != null">
      AND unit_price &lt;= #{maxPrice}
    </if>
    ORDER BY id
    </script>
    """)
@ResultMap("productViewMap")
List<ProductView> findWithOptionalMaxPrice(
        @Param("categoryId") long categoryId,
        @Param("maxPrice") java.math.BigDecimal maxPrice);
```

Khi `maxPrice` là `null`, điều kiện giới hạn giá không được đưa vào SQL. Khi có giá trị, MyBatis thêm điều kiện và bind tham số như bình thường.

Trong script được parse theo XML, dấu `<` của toán tử `<=` được viết thành `&lt;`. Đây là quy tắc do lớp script XML, không phải vì Java hoặc SQL tự yêu cầu mọi toán tử `<` phải viết dạng entity. Với SQL tĩnh không bọc `<script>`, không áp dụng máy móc cách escape XML này.

Nếu điều kiện động bắt đầu chiếm phần lớn phương thức, việc đọc cả annotation, biểu thức điều kiện và SQL trở nên khó hơn. Khi đó có thể chuyển câu lệnh sang XML mapper hoặc dùng SQL provider phù hợp; interface Java vẫn giữ vai trò hợp đồng gọi truy vấn.

## 11. Những lỗi thường gặp

| Biểu hiện | Nguyên nhân cần kiểm tra | Hướng xử lý |
| --- | --- | --- |
| Không lấy được mapper | Interface chưa được đăng ký hoặc package chưa được scan | Kiểm tra cấu hình MyBatis hoặc Spring integration |
| Không tìm được tham số trong SQL | Tên `#{...}` không khớp với `@Param` hay đường dẫn thuộc tính | Đối chiếu tên và tiền tố tham số |
| Đối tượng có trường `null` dù SQL trả dữ liệu | Tên cột và thuộc tính không khớp, thiếu alias hoặc mapping | Kiểm tra projection, `@Results` và cấu hình ánh xạ tự động |
| Lỗi quá nhiều kết quả | Phương thức trả một đối tượng nhưng SQL trả nhiều dòng | Sửa tính duy nhất của truy vấn hoặc đổi hợp đồng sang danh sách |
| Lỗi cú pháp SQL | Ghép chuỗi thiếu khoảng trắng, SQL không đúng dialect | Xem câu SQL thực thi và kiểm tra cú pháp với đúng hệ quản trị |
| Danh sách thay đổi thứ tự giữa các lần chạy | Thiếu `ORDER BY` hoặc thứ tự chưa đủ xác định | Thêm tiêu chí sắp xếp phù hợp, kể cả cột phân định khi bằng nhau |
| Cấu hình báo câu lệnh trùng | Cùng định danh statement được khai báo nhiều nơi | Chọn một nơi định nghĩa SQL cho mỗi phương thức |

Hai tình huống dễ gây trùng định danh là khai báo cùng câu lệnh vừa trong annotation vừa trong XML, hoặc overload các phương thức mapper cùng tên với mong muốn chúng là các câu SQL độc lập. Định danh statement dựa trên namespace và tên phương thức, không phân biệt overload theo danh sách kiểu tham số như Java. Nên dùng tên phương thức riêng cho từng câu lệnh.

Nếu dự án đã có XML mapper, có thể kết hợp các phương thức annotation và các phương thức XML trong cùng hệ thống, nhưng không tạo hai định nghĩa cạnh tranh cho cùng một statement.

## 12. @Select không tự tối ưu hay thay đổi giao dịch

Đặt SQL trong annotation không làm cơ sở dữ liệu chạy nhanh hơn so với cùng SQL được khai báo bằng XML. Hiệu năng vẫn phụ thuộc vào điều kiện lọc, chỉ mục, số dòng, kế hoạch thực thi, lượng dữ liệu truyền và cách ứng dụng gọi mapper.

`@Select` cũng không tự thiết lập giao dịch chỉ đọc hoặc giải quyết ranh giới giao dịch của nghiệp vụ. Khi nhiều lần đọc cần một mức nhất quán cụ thể, cần quản lý giao dịch và isolation ở lớp thích hợp.

Nếu phương thức được gọi từ một transaction Spring hiện có, việc tham gia giao dịch phụ thuộc vào cấu hình MyBatis–Spring và transaction manager, không chỉ vào việc phương thức có `@Select`.

Khi truy vấn chậm, hãy kiểm tra SQL cùng tham số thực tế và kế hoạch thực thi của cơ sở dữ liệu. Đừng đổi từ annotation sang XML với kỳ vọng bản thân vị trí lưu SQL sẽ sửa vấn đề.

## 13. Kiểm thử một mapper @Select

Một bài kiểm thử tích hợp nhỏ nên chuẩn bị dữ liệu có chủ đích và xác nhận cả số dòng lẫn giá trị ánh xạ:

1. Tạo sản phẩm có tên chứa dấu nháy đơn, chẳng hạn `Bàn phím O'Key`, để kiểm tra bind tham số dữ liệu.
2. Kiểm tra tìm theo `id` tồn tại trả đúng `id`, `displayName` và `unitPrice`.
3. Kiểm tra `id` không tồn tại trả kết quả vắng mặt theo hợp đồng.
4. Kiểm tra nhóm không có sản phẩm trả danh sách rỗng và `COUNT(*) = 0`.
5. Kiểm tra truy vấn danh sách trả đúng thứ tự đã khai báo.
6. Nếu có bộ lọc tùy chọn, kiểm tra cả giá trị `null` và giá trị cụ thể.

Các kiểm tra này cần đi qua mapper thật với cơ sở dữ liệu phù hợp. Mock một `ProductMapper` rồi cấu hình nó trả đối tượng có sẵn chỉ kiểm thử mã gọi mapper; nó không xác minh annotation SQL, tên tham số hay result mapping.

## 14. Chọn @Select cho một truy vấn cụ thể

`@Select` thuận tiện khi người đọc có thể hiểu trọn câu truy vấn và hợp đồng phương thức trong một đoạn ngắn. Nó đặc biệt phù hợp với tìm theo khóa, lấy một danh sách có điều kiện rõ, đọc một projection nhỏ và các phép đếm đơn giản.

Với SQL dài, nhiều nhánh động, join phức tạp hoặc ánh xạ lồng nhau cần tái sử dụng rộng, hãy cân nhắc XML mapper hoặc provider để giữ mã dễ đọc. Đây là quyết định tổ chức SQL; các nguyên tắc về bind tham số, tính đúng của số dòng và ánh xạ kết quả vẫn giữ nguyên.

Một phương thức `@Select` tốt thể hiện rõ dữ liệu nào được đọc, tham số nào được bind, kết quả có thể có bao nhiêu dòng và từng cột đi vào đâu trong đối tượng Java. Khi bốn điểm đó thống nhất, annotation trở thành một cách khai báo truy vấn gọn và có thể kiểm chứng trong ứng dụng MyBatis.