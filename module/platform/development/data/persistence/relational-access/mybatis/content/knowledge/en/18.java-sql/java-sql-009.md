# Kết xuất SQL cùng tham số để gọi Mapper

Trong MyBatis Dynamic SQL, mô hình truy vấn cần được kết xuất, hay render, thành SQL và dữ liệu tham số trước khi gửi tới mapper. Kết quả của bước này không chỉ là một chuỗi: với truy vấn select, đó là `SelectStatementProvider`, đối tượng mang câu lệnh cùng các tham số tương ứng.

Khi gọi mapper, ứng dụng nên truyền toàn bộ statement provider theo hợp đồng của thư viện. `SqlProviderAdapter` lấy SQL, còn MyBatis tiếp tục bind giá trị và ánh xạ kết quả.

Bài học này dùng thư viện riêng MyBatis Dynamic SQL, với các package `org.mybatis.dynamic.sql.*`. Builder lõi `org.apache.ibatis.jdbc.SQL` có mô hình khác: nó tạo chuỗi bằng `toString()` và không có bước `render(...)` như DSL được sử dụng ở đây.

## 1. Ba biểu diễn của cùng một truy vấn

Một truy vấn đi qua ba mức:

| Mức | Nội dung | Đã thực thi JDBC chưa? |
| --- | --- | --- |
| DSL và mô hình câu lệnh | Bảng, cột, điều kiện, giá trị và thứ tự | Chưa |
| Statement provider đã render | SQL theo chiến lược đích cùng tham số | Chưa |
| `BoundSql` và lời gọi JDBC của MyBatis | SQL có `?`, thông tin parameter mapping và giá trị bind | Chỉ thực thi khi mapper tiếp tục gọi JDBC |

Luồng tổng thể:

```text
Metadata bảng/cột + DSL + giá trị
    -> build()
    -> render(RenderingStrategies.MYBATIS3)
    -> SelectStatementProvider
    -> Mapper + SqlProviderAdapter
    -> MyBatis bind tham số vào JDBC
    -> Ánh xạ các dòng kết quả
```

`build()` và `render()` không tự mở kết nối, chạy truy vấn hoặc commit giao dịch.

## 2. Khai báo metadata bảng và cột

Giả sử bảng `product` có `id`, `category_id`, `display_name`, `unit_price`. Lớp hỗ trợ mô tả các cột:

```java
package example.persistence;

import java.math.BigDecimal;
import java.sql.JDBCType;
import org.mybatis.dynamic.sql.SqlColumn;
import org.mybatis.dynamic.sql.SqlTable;

public final class ProductDynamicSqlSupport {
    public static final Product product = new Product();
    public static final SqlColumn<Long> id = product.id;
    public static final SqlColumn<Long> categoryId = product.categoryId;
    public static final SqlColumn<String> displayName = product.displayName;
    public static final SqlColumn<BigDecimal> unitPrice = product.unitPrice;

    private ProductDynamicSqlSupport() {
    }

    public static final class Product extends SqlTable {
        public final SqlColumn<Long> id = column("id", JDBCType.BIGINT);
        public final SqlColumn<Long> categoryId =
                column("category_id", JDBCType.BIGINT);
        public final SqlColumn<String> displayName =
                column("display_name", JDBCType.VARCHAR);
        public final SqlColumn<BigDecimal> unitPrice =
                column("unit_price", JDBCType.DECIMAL);

        public Product() {
            super("product");
        }
    }
}
```

Metadata cung cấp tên SQL cùng thông tin kiểu cho DSL. Nó không tạo bảng và không xác nhận schema thật đã có các cột đó. Migration và kiểm thử cơ sở dữ liệu vẫn cần bảo đảm metadata khớp môi trường chạy.

Các ví dụ dùng artifact `org.mybatis.dynamic-sql:mybatis-dynamic-sql` bên cạnh MyBatis và driver JDBC phù hợp. Những import này không có chỉ bằng việc sử dụng `org.apache.ibatis.jdbc.SQL` của core.

## 3. Tạo mô hình và render cho MyBatis

```java
import static example.persistence.ProductDynamicSqlSupport.categoryId;
import static example.persistence.ProductDynamicSqlSupport.displayName;
import static example.persistence.ProductDynamicSqlSupport.id;
import static example.persistence.ProductDynamicSqlSupport.product;
import static example.persistence.ProductDynamicSqlSupport.unitPrice;
import static org.mybatis.dynamic.sql.SqlBuilder.isEqualTo;
import static org.mybatis.dynamic.sql.SqlBuilder.isGreaterThanOrEqualTo;
import static org.mybatis.dynamic.sql.SqlBuilder.select;

import java.math.BigDecimal;
import org.mybatis.dynamic.sql.render.RenderingStrategies;
import org.mybatis.dynamic.sql.select.render.SelectStatementProvider;

long requiredCategoryId = 10L;
BigDecimal minimumPrice = new BigDecimal("100000");

SelectStatementProvider statement = select(id, displayName, unitPrice)
        .from(product)
        .where(categoryId, isEqualTo(requiredCategoryId))
        .and(unitPrice, isGreaterThanOrEqualTo(minimumPrice))
        .orderBy(id)
        .build()
        .render(RenderingStrategies.MYBATIS3);
```

`isEqualTo(requiredCategoryId)` và `isGreaterThanOrEqualTo(minimumPrice)` nhận giá trị Java. Renderer tạo cách biểu diễn tham số phù hợp với MyBatis, thay vì biến các giá trị thành literal nối vào SQL.

`RenderingStrategies.MYBATIS3` là một phần của hợp đồng tích hợp. Một chiến lược tạo named parameter cho một cơ chế khác, chẳng hạn Spring JDBC, không được thay vào tùy ý rồi vẫn gọi mapper MyBatis với kỳ vọng placeholder được xử lý giống nhau.

## 4. Statement provider chứa gì?

Với select, có thể xem hai thành phần:

```java
String renderedSql = statement.getSelectStatement();
java.util.Map<String, Object> parameters = statement.getParameters();
```

SQL thường có hình dạng tương tự:

```sql
SELECT id, display_name, unit_price
FROM product
WHERE category_id = #{parameters.p1,jdbcType=BIGINT}
  AND unit_price >= #{parameters.p2,jdbcType=DECIMAL}
ORDER BY id
```

Map tham số tương ứng có thể biểu diễn:

```text
p1 -> 10L
p2 -> BigDecimal("100000")
```

Tên như `p1`, `p2`, cách định dạng khoảng trắng hoặc một số chi tiết render là do thư viện quản lý. Không nên tự viết mã nghiệp vụ dựa vào giả định rằng “tham số nhóm luôn luôn tên p1” trong mọi truy vấn.

Điểm cần bảo toàn là SQL và tập tham số thuộc cùng một lần render. Nếu lấy SQL của truy vấn này nhưng ghép với map của truy vấn khác, placeholder có thể trỏ tới sai giá trị hoặc không tìm được giá trị.

Không dùng `statement.toString()` như một cách thay thế mặc định cho API lấy SQL. Hãy dùng getter hoặc truyền statement provider trực tiếp cho mapper theo API đã thiết kế.

## 5. Đối tượng nhận kết quả

Ví dụ dùng JavaBean để tách vấn đề render SQL khỏi constructor mapping:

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

Statement provider không phải `ProductView` và không chứa các dòng được đọc từ bảng. Nó chỉ là đầu vào cho việc thực thi truy vấn; đối tượng kết quả được tạo ở bước ánh xạ sau đó.

## 6. Mapper nhận toàn bộ SelectStatementProvider

```java
package example.persistence;

import example.model.ProductView;
import java.util.List;
import org.apache.ibatis.annotations.Result;
import org.apache.ibatis.annotations.Results;
import org.apache.ibatis.annotations.SelectProvider;
import org.mybatis.dynamic.sql.select.render.SelectStatementProvider;
import org.mybatis.dynamic.sql.util.SqlProviderAdapter;

public interface ProductMapper {

    @SelectProvider(type = SqlProviderAdapter.class, method = "select")
    @Results({
        @Result(id = true, column = "id", property = "id"),
        @Result(column = "display_name", property = "displayName"),
        @Result(column = "unit_price", property = "unitPrice")
    })
    List<ProductView> selectMany(SelectStatementProvider statement);
}
```

Lời gọi:

```java
List<ProductView> products = mapper.selectMany(statement);
```

Có ba trách nhiệm riêng:

| Thành phần | Trách nhiệm |
| --- | --- |
| `SelectStatementProvider` | Mang SQL đã render cùng các giá trị tham số |
| `SqlProviderAdapter.select` | Cung cấp SQL cho cơ chế provider của MyBatis |
| MyBatis | Giải quyết đường dẫn tham số, bind JDBC, đọc và ánh xạ kết quả |

Mapper nhận một statement provider, không nhận riêng một `String`. Không sửa chữ ký thành `selectMany(String sql)` mà vẫn giữ adapter trên.

Cũng không tự thêm `@Param("query")` hoặc đổi cấu trúc tham số mà không kiểm tra hợp đồng adapter. Các placeholder đã render có thể dùng đường dẫn như `parameters.p1` từ đối tượng gốc; bọc đầu vào dưới một tên khác có thể làm đường dẫn không còn khớp.

## 7. Vì sao không tách chuỗi SQL khỏi map khi gọi mapper?

Một ý tưởng dễ gặp là lấy:

```java
statement.getSelectStatement();
statement.getParameters();
```

rồi thiết kế mapper tùy ý có hai tham số SQL và map. Cách đó yêu cầu một cơ chế provider và đường dẫn bind khác được thiết kế chính xác; nó không còn mặc nhiên là hợp đồng mapper chuẩn của `SqlProviderAdapter` cho statement provider.

Đối với luồng thông thường, truyền nguyên đối tượng đã render giúp giữ SQL và tham số đồng bộ, đồng thời sử dụng đúng adapter thư viện cung cấp.

Không nối các giá trị trong map vào placeholder để tạo một SQL “hoàn chỉnh” rồi thực thi. MyBatis cần giữ dữ liệu tách khỏi cú pháp và bind theo kiểu JDBC. Một tên chứa dấu nháy đơn, số thập phân hoặc thời gian không nên được định dạng thành SQL thủ công chỉ vì renderer đã tạo ra chuỗi.

## 8. Đăng ký mapper và thực thi trong session

Với MyBatis trực tiếp, mapper vẫn cần được đăng ký trong `Configuration`:

```java
configuration.addMapper(ProductMapper.class);
```

Không đăng ký `ProductDynamicSqlSupport` như một mapper. Nó chỉ chứa metadata bảng/cột. Cũng không cần tự đăng ký `SqlProviderAdapter` như một mapper của ứng dụng.

Khi đã có `SqlSessionFactory` phù hợp:

```java
try (org.apache.ibatis.session.SqlSession session = factory.openSession()) {
    ProductMapper mapper = session.getMapper(ProductMapper.class);
    java.util.List<ProductView> products = mapper.selectMany(statement);

    for (ProductView item : products) {
        System.out.println(item.getDisplayName());
    }
}
```

Trong Spring Boot đã cấu hình MyBatis, có thể inject mapper và để thành phần tích hợp quản lý session. Việc xây và render statement không tự tạo một giao dịch riêng, cũng không làm thay đổi ranh giới giao dịch hiện tại.

## 9. Điều kiện tùy chọn và tham số sau render

Giả sử giá tối thiểu có thể vắng mặt. Có thể dùng điều kiện phù hợp của DSL:

```java
.and(unitPrice,
     org.mybatis.dynamic.sql.SqlBuilder
         .isGreaterThanOrEqualToWhenPresent(minimumPrice))
```

Nếu `minimumPrice` null, điều kiện này không được render. Điều kiện nhóm bắt buộc vẫn được giữ trong ví dụ, nên truy vấn không trở thành không có bộ lọc chỉ vì thiếu giá tối thiểu.

Hệ quả là map tham số và số placeholder có thể khác giữa hai lần render. Không dùng lại map cũ với SQL mới và không hard-code số tham số cho mọi nhánh.

Với danh sách mã rỗng hoặc toàn bộ điều kiện tùy chọn vắng mặt, cần xác định chính sách đầu vào và kiểm tra hành vi API thư viện đang dùng. Cơ chế bảo vệ của thư viện ở một số trường hợp không thay thế quyết định nghiệp vụ về phạm vi truy vấn.

`0` vẫn là một giá trị hiện diện. Nếu giá tối thiểu bằng không là đầu vào hợp lệ, điều kiện nên được giữ, không bị bỏ chỉ vì một kiểm tra truthiness tùy ý ở tầng gọi.

## 10. Quan sát BoundSql trước khi thực thi

Để kiểm tra cách MyBatis hiểu statement đã render, có thể dùng cấu hình chứa mapper:

```java
org.apache.ibatis.mapping.MappedStatement mappedStatement =
        configuration.getMappedStatement(
                "example.persistence.ProductMapper.selectMany");

org.apache.ibatis.mapping.BoundSql boundSql =
        mappedStatement.getBoundSql(statement);

System.out.println(boundSql.getSql());
for (org.apache.ibatis.mapping.ParameterMapping mapping
        : boundSql.getParameterMappings()) {
    System.out.println(mapping.getProperty());
}
```

SQL lúc này có thể có dạng:

```sql
SELECT id, display_name, unit_price
FROM product
WHERE category_id = ?
  AND unit_price >= ?
ORDER BY id
```

Các parameter mapping trỏ vào cấu trúc của statement provider, chẳng hạn `parameters.p1`, `parameters.p2` theo kết quả render tương ứng.

Đây là sự khác biệt giữa hai tầng quan sát:

| Quan sát | Có thể xác nhận |
| --- | --- |
| SQL và map từ statement provider | DSL đã render cấu trúc và dữ liệu nào |
| `BoundSql` | MyBatis đã chuyển placeholder thành parameter mapping như thế nào |
| Kết quả gọi mapper thật | JDBC, schema và result mapping phối hợp đúng hay chưa |

Không thể chỉ nhìn chuỗi SQL chứa `?` rồi kết luận bị mất giá trị. `?` là kết quả bình thường của bind parameter; giá trị được truyền riêng qua driver.

## 11. Tương tự với UPDATE, nhưng dùng đúng loại statement

Các thao tác khác có kiểu statement provider và adapter method tương ứng:

| Thao tác | Kiểu phổ biến | Method trên adapter |
| --- | --- | --- |
| Select | `SelectStatementProvider` | `select` |
| Update | `UpdateStatementProvider` | `update` |
| Delete | `DeleteStatementProvider` | `delete` |
| Insert một đối tượng | `InsertStatementProvider<T>` | `insert` |

Ví dụ một update có điều kiện định danh bắt buộc:

```java
org.mybatis.dynamic.sql.update.render.UpdateStatementProvider updateStatement =
        org.mybatis.dynamic.sql.SqlBuilder.update(product)
                .set(displayName).equalTo("Bàn phím cơ")
                .where(id, isEqualTo(42L))
                .build()
                .render(RenderingStrategies.MYBATIS3);
```

Mapper bổ sung method phù hợp:

```java
@org.apache.ibatis.annotations.UpdateProvider(
    type = SqlProviderAdapter.class,
    method = "update"
)
int update(
    org.mybatis.dynamic.sql.update.render.UpdateStatementProvider statement);
```

Sau đó gọi `mapper.update(updateStatement)`. Không đưa `UpdateStatementProvider` vào method mapper khai báo nhận `SelectStatementProvider`.

Không khái quát rằng mọi loại statement có cùng cấu trúc map và cùng getter như select. Insert có mô hình hàng dữ liệu và cấu hình liên quan riêng; generated keys cần được thiết lập theo hợp đồng mapper, driver và cơ sở dữ liệu, không tự xuất hiện chỉ vì đã render.

Với thao tác ghi, số dòng bị tác động và commit/rollback vẫn phải được xử lý đúng ranh giới giao dịch của ứng dụng.

## 12. Kết quả vẫn cần mapping riêng

SQL đã render đúng không đồng nghĩa `ProductView` tự có mọi giá trị. Cột `display_name` vẫn khác thuộc tính `displayName`, nên ví dụ mapper đã khai báo `@Results`.

Các cách hợp lệ khác có thể là alias projection hoặc một cấu hình tự động ánh xạ thích hợp. Với record và lớp bất biến, cần hợp đồng constructor mapping tương ứng.

Nếu mapper trả một đối tượng đơn thay vì danh sách, còn phải xác định số dòng hợp lệ. Statement provider không tự thêm giới hạn một dòng chỉ vì kiểu trả về Java là một đối tượng.

Nếu danh sách cần thứ tự xác định, giữ `ORDER BY` phù hợp. Nếu tập kết quả lớn, cần thiết kế phân trang hoặc giới hạn theo nhu cầu thực tế; render không tự áp dụng phân trang.

## 13. Các lỗi thường gặp

| Biểu hiện | Điểm cần đối chiếu |
| --- | --- |
| Không tìm thấy `render` trên builder | Đang dùng builder lõi `SQL` thay vì API MyBatis Dynamic SQL hoặc dùng sai giai đoạn DSL |
| Không tìm được adapter | Thiếu dependency hoặc import sai package |
| SQL chứa cú pháp placeholder không hợp với MyBatis | Dùng rendering strategy của cơ chế thực thi khác |
| Lỗi lấy tham số | Mapper signature, `@Param` hoặc đối tượng gốc đã làm đổi đường dẫn placeholder |
| SQL có tham số nhưng bind sai giá trị | SQL và map không thuộc cùng một lần render hoặc bị sửa thủ công |
| Method provider không phù hợp | Adapter method không khớp loại statement provider |
| SQL chạy nhưng DTO thiếu trường | Result mapping hoặc projection không khớp |
| Dữ liệu ghi chưa được lưu bền vững | Kiểm tra giao dịch và commit, không chỉ bước render |

Khi lỗi, nên lưu một ví dụ nhỏ gồm DSL, SQL đã render, các kiểu/giá trị tham số cần thiết và chữ ký mapper. Sau đó xác định lỗi xuất hiện ở render, chuyển qua adapter, bind JDBC hay mapping kết quả.

## 14. Kiểm thử luồng kết xuất và gọi mapper

Một kiểm thử có ý nghĩa nên bao phủ cả hai mặt:

1. Xác nhận SQL render chứa những cột, điều kiện và thứ tự mong muốn, còn map chứa đúng các giá trị đầu vào.
2. Gọi mapper thật với statement đó và kiểm tra dữ liệu kết quả trên cơ sở dữ liệu phù hợp.

Các trường hợp nên có:

| Đầu vào | Kỳ vọng |
| --- | --- |
| Nhóm và giá tối thiểu hợp lệ | Hai điều kiện được render, giá trị bind đúng kiểu |
| Bộ lọc giá tùy chọn null | Điều kiện giá vắng mặt, điều kiện nhóm vẫn giữ |
| Giá tối thiểu bằng 0 | Giá trị 0 được giữ như một điều kiện thực |
| Không có dòng phù hợp | Danh sách kết quả rỗng |
| Tên hoặc chuỗi có dấu nháy trong truy vấn mở rộng | Vẫn được bind như dữ liệu |
| Thay đổi projection | Mapping kết quả vẫn đúng với cột/alias mới |

Không buộc kiểm thử phụ thuộc một tên tham số tự sinh cụ thể nếu điều đó không phải hợp đồng cần bảo vệ. Hãy kiểm tra giá trị, kiểu và cấu trúc có ý nghĩa; dùng `BoundSql` khi cần xem cách MyBatis nối với renderer.

Một mock mapper có thể kiểm tra tầng dịch vụ truyền một statement, nhưng không chứng minh adapter và JDBC đã phối hợp đúng. Bài kiểm thử tích hợp cung cấp bằng chứng cho phần đó.

## 15. Giữ statement như một đơn vị đồng bộ

Sau render, coi SQL và tham số là một đơn vị và truyền đúng kiểu statement provider vào mapper tương ứng. Để adapter cung cấp SQL, MyBatis bind dữ liệu và result mapping tạo đối tượng đích.

Cách làm này giữ rõ các ranh giới: DSL biểu diễn ý định truy vấn, renderer tạo cú pháp phù hợp MyBatis, statement provider mang dữ liệu thực thi, còn mapper tiếp tục là hợp đồng truy xuất dữ liệu của ứng dụng.