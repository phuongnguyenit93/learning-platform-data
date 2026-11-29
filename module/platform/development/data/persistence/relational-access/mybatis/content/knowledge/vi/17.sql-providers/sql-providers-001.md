# Vai trò lớp cung cấp SQL cho Mapper

SQL Provider là một lớp Java cung cấp câu SQL cho phương thức mapper. Thay vì đặt toàn bộ SQL trong `@Select`, `@Update` hoặc một script annotation dài, mapper tham chiếu tới một phương thức provider; phương thức đó trả về SQL phù hợp với đầu vào hiện tại.

Provider phụ trách tạo nội dung câu lệnh. MyBatis vẫn phụ trách bind tham số, gọi JDBC, quản lý quá trình ánh xạ kết quả và phối hợp với session, giao dịch đang được ứng dụng sử dụng.

## 1. Vì sao cần tách lớp cung cấp SQL?

Một truy vấn đơn giản có thể được khai báo ngay tại mapper:

```java
@Select("SELECT display_name FROM product WHERE id = #{id}")
String findDisplayNameById(@Param("id") long id);
```

Khi truy vấn có nhiều bộ lọc hoặc nhiều nhánh lựa chọn, annotation có thể trở nên dài và khó đọc. Nếu logic sinh SQL phù hợp với các cấu trúc Java như `if`, `switch`, vòng lặp hoặc những hàm hỗ trợ riêng, một provider cho phép tách logic đó thành lớp có trách nhiệm rõ ràng.

Sự phân công khi đó là:

| Thành phần | Câu hỏi mà thành phần trả lời |
| --- | --- |
| Phương thức mapper | Ứng dụng gọi thao tác gì, truyền những tham số nào và nhận kiểu kết quả nào? |
| SQL Provider | Với đầu vào này, câu SQL nào cần được sử dụng? |
| MyBatis và TypeHandler | Giá trị được bind, đọc và chuyển kiểu giữa JDBC với Java như thế nào? |
| Tầng dịch vụ và giao dịch | Thao tác có ý nghĩa nghiệp vụ gì và nằm trong ranh giới giao dịch nào? |

Provider không phải lớp thực thi mapper do developer tự viết. Mapper vẫn là interface được MyBatis tạo proxy như thông thường.

## 2. Luồng xử lý khi dùng provider

```text
Ứng dụng gọi mapper
    -> MyBatis xác định phương thức provider
    -> Provider đọc đầu vào và trả SQL
    -> MyBatis xử lý placeholder, tạo BoundSql
    -> Bind tham số vào JDBC
    -> Thực thi SQL trong session hiện tại
    -> Ánh xạ kết quả theo hợp đồng mapper
```

Ví dụ một lời gọi:

```java
mapper.search(10L, new BigDecimal("100000"));
```

Provider có thể tạo SQL:

```sql
SELECT id,
       display_name AS displayName,
       unit_price AS unitPrice
FROM product
WHERE 1 = 1
  AND category_id = #{categoryId}
  AND unit_price >= #{minPrice}
ORDER BY id
```

Provider trả chuỗi còn chứa `#{categoryId}` và `#{minPrice}`. Nó không cần chèn `10` hoặc `100000` trực tiếp vào SQL. Bước sau của MyBatis chuyển các placeholder thành `?` và bind những giá trị tương ứng.

Ranh giới này rất quan trọng: provider chọn cấu trúc truy vấn, còn dữ liệu vẫn đi qua cơ chế tham số của MyBatis.

## 3. Ví dụ đầy đủ với @SelectProvider

### Đối tượng nhận kết quả

Giả sử bảng `product` có các cột `id`, `category_id`, `display_name`, `unit_price`. JavaBean nhận kết quả:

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

### Mapper khai báo hợp đồng

```java
package example.persistence;

import example.model.ProductView;
import java.math.BigDecimal;
import java.util.List;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.SelectProvider;

public interface ProductMapper {

    @SelectProvider(type = ProductSqlProvider.class, method = "search")
    List<ProductView> search(
            @Param("categoryId") Long categoryId,
            @Param("minPrice") BigDecimal minPrice);
}
```

`type` chỉ lớp cung cấp SQL. `method` chỉ tên phương thức cung cấp SQL trong lớp đó. Cách khai báo tường minh này giúp đọc mapper là biết ngay nơi định nghĩa câu lệnh.

### Provider tạo SQL

```java
package example.persistence;

import java.util.Map;

public final class ProductSqlProvider {

    private ProductSqlProvider() {
    }

    public static String search(Map<String, Object> parameters) {
        StringBuilder sql = new StringBuilder();
        sql.append("SELECT id, ");
        sql.append("display_name AS displayName, ");
        sql.append("unit_price AS unitPrice ");
        sql.append("FROM product ");
        sql.append("WHERE 1 = 1 ");

        if (parameters.get("categoryId") != null) {
            sql.append("AND category_id = #{categoryId} ");
        }
        if (parameters.get("minPrice") != null) {
            sql.append("AND unit_price >= #{minPrice} ");
        }

        sql.append("ORDER BY id");
        return sql.toString();
    }
}
```

Provider dùng một phương thức `public static`, nên MyBatis không cần tạo instance của lớp này để gọi phương thức. Constructor private ngăn việc tạo instance không cần thiết từ mã ứng dụng.

Các tham số mapper đã được đặt tên bằng `@Param`. Provider đọc các tên đó từ map tham số. Chuỗi placeholder mà provider trả về cũng dùng đúng các tên ấy.

Alias `displayName`, `unitPrice` trong projection khớp thuộc tính của `ProductView`; ví dụ không phụ thuộc vào việc có bật `mapUnderscoreToCamelCase` hay không.

## 4. Điều gì xảy ra với từng đầu vào?

| `categoryId` | `minPrice` | Cấu trúc điều kiện được thêm |
| --- | --- | --- |
| `null` | `null` | Không thêm bộ lọc ngoài `1 = 1` |
| `10` | `null` | Lọc theo nhóm |
| `null` | `100000` | Lọc theo giá tối thiểu |
| `10` | `100000` | Lọc đồng thời theo nhóm và giá |

`minPrice = 0` vẫn tạo điều kiện, vì provider kiểm tra sự hiện diện bằng `!= null`, không loại giá trị số không.

`WHERE 1 = 1` ở đây là cách đơn giản để các điều kiện sau đều có thể bắt đầu bằng `AND`. Nó không phải yêu cầu của SQL Provider. Có thể dùng một danh sách điều kiện hoặc SQL builder để tránh phải quản lý từ nối theo cách này.

Nếu cả hai đầu vào đều null, truy vấn trả toàn bộ sản phẩm. API cần quyết định có cho phép tình huống đó hay không và có giới hạn tập kết quả hay không. Provider không tự thêm phân trang chỉ vì phương thức trả `List`.

## 5. Provider tạo SQL, không thực thi nghiệp vụ

Một phương thức provider tốt thường có đặc điểm:

- Đọc đầu vào cần thiết để chọn cấu trúc SQL.
- Dùng bảng, cột và các mảnh cú pháp được ứng dụng kiểm soát.
- Trả về một câu lệnh hoàn chỉnh hoặc một script được language driver phù hợp xử lý.
- Không giữ trạng thái của một lời gọi cho lời gọi khác.

Không đặt các thao tác sau vào provider chỉ vì nó nằm gần dữ liệu:

| Thao tác | Nơi thường phù hợp hơn |
| --- | --- |
| Mở `SqlSession` hoặc lấy kết nối để chạy chính câu SQL đang xây | Cơ chế thực thi của MyBatis |
| Commit hoặc rollback nghiệp vụ | Tầng quản lý giao dịch |
| Gửi thông báo sau khi cập nhật | Tầng dịch vụ hoặc cơ chế sự kiện phù hợp |
| Chuyển dòng kết quả thành DTO | Result mapping và TypeHandler |
| Quyết định người dùng có quyền thực hiện nghiệp vụ hay không | Luồng xác thực và phân quyền của ứng dụng |

Provider có thể thể hiện các điều kiện bắt buộc của truy vấn, nhưng nó không nên trở thành một tầng dịch vụ thứ hai. Việc tạo SQL cũng không phải vị trí phù hợp để gây tác dụng phụ như thay đổi dữ liệu ngoài câu lệnh được mapper quản lý.

## 6. Bind tham số vẫn là trách nhiệm phối hợp với mapper

Ở ví dụ đầu, ba chỗ phải thống nhất:

```text
@Param("categoryId")
    -> parameters.get("categoryId")
    -> #{categoryId}
```

Nếu provider đọc nhầm `parameters.get("category")`, map tham số do MyBatis tạo từ `@Param` có thể báo lỗi vì tên đó không tồn tại; không nên xem tên sai là một đầu vào null hợp lệ. Nếu SQL trả về dùng `#{category}` nhưng mapper chỉ có tên `categoryId`, MyBatis có thể báo lỗi bind tham số.

Tên trong provider không tự trở thành tham số chỉ vì một biến Java cùng tên đã được tạo:

```java
String pattern = "%keyboard%";
```

Việc có biến cục bộ `pattern` không có nghĩa SQL `#{pattern}` sẽ tự tìm thấy nó trong ngữ cảnh tham số của mapper. Nếu cần giá trị mới để bind, phải thiết kế cách cung cấp giá trị đó đúng với tham số và language driver sử dụng, chẳng hạn chuẩn bị trong đối tượng điều kiện hoặc dùng `<bind>` trong script phù hợp.

Trong bài này, provider chỉ quyết định có đưa vào các placeholder đã tồn tại trong hợp đồng mapper hay không. Đây là cách dễ kiểm tra khi bắt đầu sử dụng SQL Provider.

## 7. Không nối giá trị đầu vào vào cú pháp SQL

Provider là mã Java nên có thể nối chuỗi rất dễ dàng. Tuy nhiên, không nên làm theo dạng:

```java
sql.append("AND display_name = '")
   .append(parameters.get("displayName"))
   .append("' ");
```

Giá trị chứa dấu nháy có thể làm hỏng cú pháp; dữ liệu không được kiểm soát còn có thể làm thay đổi cấu trúc SQL. Thay vào đó, câu lệnh nên chứa:

```java
sql.append("AND display_name = #{displayName} ");
```

với tham số `displayName` đã được khai báo phù hợp ở mapper.

Việc dùng `StringBuilder`, text block hay `org.apache.ibatis.jdbc.SQL` không tự làm câu lệnh an toàn. Điều quyết định là dữ liệu được bind hay bị nối trực tiếp thành SQL.

Tên bảng, tên cột và hướng sắp xếp không phải giá trị bind thông thường. Nếu API cần lựa chọn cách sắp xếp, provider nên chọn từ các mảnh SQL cố định đã được cho phép, thay vì chèn nguyên chuỗi do request cung cấp.

Ví dụ ý tưởng lựa chọn cấu trúc:

```java
String orderBy;
if ("PRICE_ASC".equals(sortKey)) {
    orderBy = "unit_price ASC, id ASC";
} else if ("PRICE_DESC".equals(sortKey)) {
    orderBy = "unit_price DESC, id ASC";
} else {
    orderBy = "id ASC";
}
```

Đây là phần logic minh họa cho một provider mở rộng đã có đầu vào `sortKey`. Những mảnh SQL cuối cùng vẫn do developer định nghĩa, không phải nguyên văn một tên cột tùy ý từ người gọi.

## 8. Có thể dùng SQL builder trong provider

Thay vì ghép chuỗi thủ công, có thể dùng builder `org.apache.ibatis.jdbc.SQL`. Đây là một cách cài đặt thay thế cho phương thức `search`, không phải một phương thức overload cần thêm bên cạnh bản trước:

```java
package example.persistence;

import java.util.Map;
import org.apache.ibatis.jdbc.SQL;

public final class ProductSqlProvider {

    private ProductSqlProvider() {
    }

    public static String search(Map<String, Object> parameters) {
        SQL sql = new SQL();
        sql.SELECT("id, display_name AS displayName, unit_price AS unitPrice");
        sql.FROM("product");

        if (parameters.get("categoryId") != null) {
            sql.WHERE("category_id = #{categoryId}");
        }
        if (parameters.get("minPrice") != null) {
            sql.WHERE("unit_price >= #{minPrice}");
        }

        sql.ORDER_BY("id");
        return sql.toString();
    }
}
```

Builder giúp tổ chức các mệnh đề và từ nối, giảm lỗi thiếu khoảng trắng hoặc thêm `WHERE` sai chỗ. Nó không biết schema thật, không tự chọn chỉ mục và không suy luận điều kiện nghiệp vụ.

Các chuỗi truyền vào `SELECT`, `FROM`, `WHERE`, `ORDER_BY` vẫn là mảnh SQL. Tiếp tục dùng placeholder cho giá trị và chỉ tạo cấu trúc từ nguồn được kiểm soát.

## 9. Các loại annotation provider

| Annotation | Mục đích thông thường |
| --- | --- |
| `@SelectProvider` | Cung cấp SQL đọc dữ liệu |
| `@InsertProvider` | Cung cấp SQL thêm dữ liệu |
| `@UpdateProvider` | Cung cấp SQL cập nhật |
| `@DeleteProvider` | Cung cấp SQL xóa |

Cả bốn cùng thể hiện ý tưởng tách nơi tạo SQL khỏi hợp đồng mapper. Tuy vậy, khai báo một provider cho thao tác ghi vẫn cần cấu hình và kiểm tra đúng ngữ nghĩa thao tác, số dòng bị tác động, khóa sinh tự động nếu có và giao dịch của nghiệp vụ.

Một provider cho cập nhật các trường tùy chọn phải xử lý trường hợp không có phép gán nào. Một provider cho xóa theo bộ lọc phải xác định rõ điều gì xảy ra khi bộ lọc vắng mặt. MyBatis không tự thêm điều kiện bảo vệ chỉ vì SQL được sinh bởi một lớp Java.

## 10. So sánh với các nơi khai báo SQL khác

| Hình thức | Phù hợp khi | Điểm cần cân nhắc |
| --- | --- | --- |
| SQL tĩnh trong annotation | Câu lệnh ngắn, ít nhánh | Đọc trực tiếp cùng phương thức, nhưng chuỗi dài có thể khó bảo trì |
| `<script>` trong annotation | Có các điều kiện động ngắn, dễ thể hiện bằng tag | Có thêm lớp cú pháp Java và XML |
| XML mapper | SQL dài, nhiều fragment hoặc result map cần tổ chức | Tách khỏi interface, cần giữ định danh đồng bộ |
| SQL Provider | Logic sinh SQL phù hợp với Java và cần tách thành lớp | Cần kiểm soát chuỗi, tham số và các nhánh tạo SQL |

Không có yêu cầu mọi câu SQL trong một dự án phải dùng provider. Một truy vấn tìm theo khóa ngắn có thể rõ nhất khi đặt ngay trong `@Select`, trong khi một bộ truy vấn có nhiều nhánh được tổ chức tốt hơn bằng provider hoặc XML.

Cùng một SQL và cùng tham số không trở nên nhanh hơn chỉ vì chuyển từ XML sang provider. Tối ưu vẫn cần xem truy vấn thật, dữ liệu, chỉ mục, kế hoạch thực thi và lượng kết quả.

Provider là một cách tổ chức mã tạo SQL, không phải một ORM tự suy luận mọi truy vấn từ mô hình Java.

## 11. Đăng ký mapper và vòng đời provider

Ứng dụng vẫn đăng ký mapper như bình thường: dùng `Configuration.addMapper(ProductMapper.class)` khi cấu hình MyBatis trực tiếp, hoặc mapper scanning trong tích hợp Spring.

Không phải đăng ký `ProductSqlProvider` như một mapper riêng. MyBatis tìm nó thông qua thuộc tính `type` của annotation.

Ví dụ sử dụng khi đã có `SqlSessionFactory`:

```java
try (org.apache.ibatis.session.SqlSession session = factory.openSession()) {
    ProductMapper mapper = session.getMapper(ProductMapper.class);
    java.util.List<ProductView> products = mapper.search(
            10L, new java.math.BigDecimal("100000"));

    for (ProductView product : products) {
        System.out.println(product.getDisplayName());
    }
}
```

Trong ứng dụng Spring đã inject mapper, thành phần tích hợp quản lý session theo cấu hình. Không cần tạo một session khác bên trong provider.

Provider có thể dùng phương thức instance ở những cấu hình phù hợp, nhưng cần đáp ứng cách MyBatis khởi tạo lớp. Không mặc định một provider được tham chiếu bằng class trong annotation sẽ trở thành bean Spring có dependency injection như service thông thường. Ví dụ dùng static method để tránh phụ thuộc vào giả định vòng đời đó.

Không lưu `StringBuilder`, danh sách điều kiện hoặc map tham số vào biến static mutable. Mỗi lời gọi nên có dữ liệu dựng SQL riêng để các request không làm lẫn điều kiện của nhau.

## 12. Kiểm thử provider ở hai mức

### Kiểm tra logic tạo SQL

Với static method trong ví dụ, có thể gọi provider trực tiếp:

```java
java.util.Map<String, Object> parameters = new java.util.HashMap<>();
parameters.put("categoryId", 10L);
parameters.put("minPrice", null);

String sql = ProductSqlProvider.search(parameters);
```

Cần kiểm tra SQL có điều kiện nhóm, không có điều kiện giá và vẫn chứa placeholder `#{categoryId}`. Dùng `HashMap` khi đầu vào có null; các factory map bất biến thông dụng như `Map.of` không chấp nhận giá trị null.

Các nhánh đáng kiểm tra:

| Đầu vào | Điều cần xác nhận |
| --- | --- |
| Không có bộ lọc | SQL vẫn hoàn chỉnh và phạm vi đúng chính sách |
| Chỉ có nhóm | Thêm đúng điều kiện nhóm |
| Chỉ có giá tối thiểu | Thêm đúng điều kiện giá |
| Có cả hai | Các điều kiện kết hợp đúng và không thiếu từ nối |
| Giá tối thiểu bằng 0 | Không bỏ bộ lọc hợp lệ |

Không nên buộc test phụ thuộc từng ký tự xuống dòng nếu định dạng không phải hợp đồng cần bảo vệ. Tập trung vào cấu trúc có ý nghĩa hoặc chuẩn hóa khoảng trắng trước khi so sánh phù hợp.

### Kiểm tra tích hợp mapper

Gọi provider trực tiếp chưa chứng minh MyBatis tìm được đúng method, truyền đúng tham số, bind được placeholder và ánh xạ được `ProductView`.

Kiểm thử tích hợp cần đi qua mapper thật, với dữ liệu có chủ đích để xác nhận:

- Mỗi bộ lọc thực sự thay đổi tập kết quả theo mong muốn.
- Các giá trị được bind đúng tên, đúng kiểu.
- Alias hoặc result map đưa dữ liệu vào đúng thuộc tính.
- Kết quả rỗng và các giá trị SQL `NULL` được xử lý đúng hợp đồng.

Với provider cho thao tác ghi, cần kiểm tra cả số dòng và trạng thái dữ liệu trong ranh giới giao dịch của bài kiểm thử.

## 13. Những lỗi dễ gặp khi bắt đầu

| Lỗi hoặc biểu hiện | Nguyên nhân cần xem |
| --- | --- |
| MyBatis không xác định được provider method | Sai `type`, sai `method` hoặc chữ ký method không phù hợp |
| Lỗi truy cập hoặc khởi tạo provider | Method không public hoặc cấu hình instance không đáp ứng cách khởi tạo |
| Lỗi tham số hoặc thiếu bộ lọc | Tên trong map không khớp hợp đồng hoặc kiểm tra điều kiện sai |
| Không bind được placeholder | Tên trong SQL không tồn tại trong tham số mapper |
| SQL có lỗi ghép chuỗi | Thiếu khoảng trắng, từ nối, dấu ngoặc hoặc mệnh đề cần thiết |
| Một số request dùng lẫn điều kiện | Provider dùng trạng thái mutable dùng chung |
| SQL chạy nhưng DTO thiếu dữ liệu | Alias, result mapping hoặc kiểu đích chưa khớp |

Tên phương thức provider là một chuỗi trong annotation, nên đổi tên Java bằng thao tác thủ công cần cập nhật cả annotation. Cũng nên tránh overload nhiều provider method cùng tên nếu việc đó làm MyBatis không thể xác định duy nhất method cần gọi.

Khi có lỗi, tách ba câu hỏi để kiểm tra: provider có được gọi đúng không, SQL trả về có đúng không và SQL đó có được bind/ánh xạ đúng không. Cách này giúp tìm nguyên nhân tại đúng lớp trách nhiệm.

## 14. Dùng provider với một trách nhiệm rõ

Một lớp như `ProductSqlProvider` nên tập trung vào các câu SQL liên quan tới sản phẩm hoặc một nhóm projection có mục đích rõ. Nếu provider tích lũy nhiều quy tắc truy vấn không liên quan, nó có thể trở thành một khối khó kiểm tra tương tự một file annotation quá dài.

Giữ đầu vào nhỏ và có tên rõ; tạo SQL theo các nhánh được kiểm soát; để placeholder đại diện cho dữ liệu; để mapper tiếp tục thể hiện kiểu kết quả. Với ranh giới đó, SQL Provider giúp tổ chức phần tạo truy vấn bằng Java mà vẫn giữ đúng cách MyBatis phối hợp SQL, JDBC và đối tượng ứng dụng.