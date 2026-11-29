# Phân biệt SQL builder lõi với thư viện MyBatis Dynamic SQL

`org.apache.ibatis.jdbc.SQL` và MyBatis Dynamic SQL đều giúp tạo SQL bằng Java, nhưng chúng là hai công cụ khác nhau. Builder lõi tổ chức các mệnh đề từ các mảnh chuỗi SQL; thư viện MyBatis Dynamic SQL cung cấp DSL với đối tượng bảng, cột, điều kiện và bước render SQL cùng tham số.

Phân biệt đúng giúp chọn dependency, import, kiểu đối tượng trả về và cách kết nối với mapper. Cũng cần tách tên thư viện MyBatis Dynamic SQL khỏi khái niệm SQL động nói chung, chẳng hạn các thẻ `<if>` và `<foreach>` trong XML của MyBatis.

## 1. Ba khái niệm dễ bị gọi chung là “SQL động”

| Khái niệm | Ví dụ | Đặc điểm |
| --- | --- | --- |
| Dynamic SQL trong XML hoặc script annotation | `<if>`, `<where>`, `<foreach>` | Dùng các tag để tạo SQL theo tham số |
| SQL builder của MyBatis core | `org.apache.ibatis.jdbc.SQL` | Dùng method Java để ghép mệnh đề và các fragment chuỗi |
| Thư viện MyBatis Dynamic SQL | `SqlBuilder`, `SqlColumn`, `RenderingStrategies` | Dùng DSL Java, metadata và mô hình câu lệnh có bước render |

Việc một provider dùng `if` để chọn thêm `WHERE` cũng là tạo SQL động theo nghĩa thông thường. Nó không có nghĩa dự án đang dùng thư viện có tên MyBatis Dynamic SQL.

## 2. Dependency và import nhận diện công cụ

| Công cụ | Maven coordinates | Import tiêu biểu |
| --- | --- | --- |
| Builder lõi | `org.mybatis:mybatis` | `org.apache.ibatis.jdbc.SQL` |
| MyBatis Dynamic SQL | `org.mybatis.dynamic-sql:mybatis-dynamic-sql` | `org.mybatis.dynamic.sql.SqlBuilder`, `org.mybatis.dynamic.sql.SqlColumn` |

Builder lõi có trong artifact MyBatis. MyBatis Dynamic SQL là một thư viện riêng trong hệ sinh thái MyBatis; khi dùng cùng mapper MyBatis, ứng dụng cần có các dependency và cấu hình tích hợp tương ứng.

Không chỉ nhìn tên lớp ngắn trong IDE. Hai đoạn code đều có thể được gọi là “SQL builder” trong thảo luận, nhưng import `org.apache.ibatis.jdbc.SQL` khác hoàn toàn với import tĩnh từ `org.mybatis.dynamic.sql.SqlBuilder`.

Các ví dụ sau thể hiện hai API Java phổ biến; dự án cần chọn phiên bản dependency tương thích với cấu hình Java và MyBatis đang dùng. Không cần thay phiên bản dependency chỉ để chạy một cách viết cú pháp khác nếu mục tiêu hiện tại chưa yêu cầu.

## 3. SQL builder lõi: nhận fragment, trả chuỗi SQL

Ví dụ provider dùng builder lõi:

```java
package example.persistence;

import org.apache.ibatis.jdbc.SQL;

public final class CoreProductSqlProvider {

    private CoreProductSqlProvider() {
    }

    public static String findByName() {
        SQL sql = new SQL();
        sql.SELECT("id, display_name");
        sql.FROM("product");
        sql.WHERE("display_name = #{name}");
        sql.ORDER_BY("id");
        return sql.toString();
    }
}
```

Builder quản lý vị trí của `SELECT`, `FROM`, `WHERE`, `ORDER BY` và việc kết hợp các phần. Tuy nhiên, tên bảng, tên cột và biểu thức đều là chuỗi.

Ví dụ `sql.WHERE("dispay_name = #{name}")` vẫn có thể biên dịch vì compiler không biết `dispay_name` là một tên cột bị viết sai. Lỗi chỉ xuất hiện khi truy vấn gặp schema thật.

Giá trị tên sản phẩm chưa nằm trong builder. Chuỗi trả về giữ placeholder `#{name}`; MyBatis sẽ lấy giá trị từ tham số mapper để bind sau đó.

## 4. Kết nối builder lõi với mapper

Đối tượng kết quả dùng chung cho cả hai cách:

```java
package example.model;

public class ProductView {
    private Long id;
    private String displayName;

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
}
```

Mapper cho provider lõi:

```java
package example.persistence;

import example.model.ProductView;
import java.util.List;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Result;
import org.apache.ibatis.annotations.Results;
import org.apache.ibatis.annotations.SelectProvider;

public interface CoreProductMapper {

    @SelectProvider(type = CoreProductSqlProvider.class, method = "findByName")
    @Results({
        @Result(id = true, column = "id", property = "id"),
        @Result(column = "display_name", property = "displayName")
    })
    List<ProductView> findByName(@Param("name") String name);
}
```

Lời gọi:

```java
List<ProductView> products = coreMapper.findByName("Bàn phím");
```

Luồng là:

```text
Builder lõi
    -> String có #{name}
    -> MyBatis lấy name từ tham số mapper
    -> PreparedStatement và result mapping
```

Provider không phải nhận `name` nếu cấu trúc SQL luôn giống nhau. Khi cần thêm hoặc bỏ điều kiện, provider có thể nhận tham số phù hợp và dùng `if` Java, nhưng nó vẫn trả một chuỗi SQL.

## 5. MyBatis Dynamic SQL: mô tả bảng và cột bằng đối tượng

Với thư viện MyBatis Dynamic SQL, thường có một lớp hỗ trợ chứa metadata bảng và cột:

```java
package example.persistence;

import java.sql.JDBCType;
import org.mybatis.dynamic.sql.SqlColumn;
import org.mybatis.dynamic.sql.SqlTable;

public final class ProductDynamicSqlSupport {
    public static final Product product = new Product();
    public static final SqlColumn<Long> id = product.id;
    public static final SqlColumn<String> displayName = product.displayName;

    private ProductDynamicSqlSupport() {
    }

    public static final class Product extends SqlTable {
        public final SqlColumn<Long> id = column("id", JDBCType.BIGINT);
        public final SqlColumn<String> displayName =
                column("display_name", JDBCType.VARCHAR);

        public Product() {
            super("product");
        }
    }
}
```

Ở đây `id` không chỉ là chuỗi `"id"`; nó là một `SqlColumn<Long>` thuộc mô hình bảng `product`. `displayName` là một `SqlColumn<String>` mô tả cột `display_name`.

Metadata giúp DSL biểu diễn quan hệ giữa cột, kiểu Java và điều kiện. Nó có thể được viết thủ công hoặc được tạo bởi công cụ sinh mã đã cấu hình cho dự án.

Metadata không tự đọc và xác nhận schema mỗi lần biên dịch. Nếu khai báo tên cột sai hoặc metadata đã cũ so với migration, lỗi vẫn có thể xuất hiện khi chạy SQL trên cơ sở dữ liệu.

## 6. Dựng và render câu SELECT bằng DSL

```java
import static example.persistence.ProductDynamicSqlSupport.displayName;
import static example.persistence.ProductDynamicSqlSupport.id;
import static example.persistence.ProductDynamicSqlSupport.product;
import static org.mybatis.dynamic.sql.SqlBuilder.isEqualTo;
import static org.mybatis.dynamic.sql.SqlBuilder.select;

import org.mybatis.dynamic.sql.render.RenderingStrategies;
import org.mybatis.dynamic.sql.select.render.SelectStatementProvider;

SelectStatementProvider statement = select(id, displayName)
        .from(product)
        .where(displayName, isEqualTo("Bàn phím"))
        .orderBy(id)
        .build()
        .render(RenderingStrategies.MYBATIS3);
```

Có ba mức cần phân biệt:

1. DSL mô tả lựa chọn cột, bảng, điều kiện và thứ tự.
2. `build()` tạo mô hình câu lệnh.
3. `render(...)` tạo đối tượng chứa SQL cùng tham số theo chiến lược đích.

Đối tượng `SelectStatementProvider` có thể cung cấp SQL và map tham số, chẳng hạn qua `getSelectStatement()` và `getParameters()`. Placeholder được render cho MyBatis thường có dạng đường dẫn vào map tham số, ví dụ `#{parameters.p1,jdbcType=VARCHAR}`; cách đặt tên cụ thể là chi tiết do renderer quản lý.

Giá trị `"Bàn phím"` được truyền vào điều kiện DSL và được quản lý trong mô hình tham số, không phải tự ghép thành một literal SQL có dấu nháy.

`build()` và `render()` chưa chạy truy vấn. Bước thực thi vẫn cần mapper hoặc một cơ chế tích hợp mà thư viện hỗ trợ.

## 7. Mapper sử dụng statement provider và adapter

```java
package example.persistence;

import example.model.ProductView;
import java.util.List;
import org.apache.ibatis.annotations.Result;
import org.apache.ibatis.annotations.Results;
import org.apache.ibatis.annotations.SelectProvider;
import org.mybatis.dynamic.sql.select.render.SelectStatementProvider;
import org.mybatis.dynamic.sql.util.SqlProviderAdapter;

public interface DynamicProductMapper {

    @SelectProvider(type = SqlProviderAdapter.class, method = "select")
    @Results({
        @Result(id = true, column = "id", property = "id"),
        @Result(column = "display_name", property = "displayName")
    })
    List<ProductView> selectMany(SelectStatementProvider statement);
}
```

Sử dụng statement đã render:

```java
List<ProductView> products = dynamicMapper.selectMany(statement);
```

Luồng tương ứng:

```text
Metadata + DSL + giá trị
    -> Mô hình câu lệnh
    -> Render thành SQL và map tham số
    -> SelectStatementProvider
    -> SqlProviderAdapter
    -> MyBatis / JDBC / result mapping
```

Không thay mapper này thành `findByName(@Param("name") String name)` mà vẫn giữ nguyên adapter rồi kỳ vọng mọi thứ tự tương đương. Adapter làm việc với hình dạng đầu vào mà API MyBatis Dynamic SQL quy định.

Cũng không tự thêm hoặc đổi `@Param` tùy ý quanh đối tượng statement provider: việc đó có thể thay đổi đường dẫn tham số mà SQL đã render sử dụng. Giữ mapper signature phù hợp với adapter và kiểu câu lệnh của thư viện.

## 8. Ba vai trò có chữ Provider

| Tên | Vai trò |
| --- | --- |
| `CoreProductSqlProvider` trong ví dụ | Lớp do ứng dụng viết, có method trả `String` |
| `SelectStatementProvider` | Đối tượng của MyBatis Dynamic SQL mang SQL và tham số đã render |
| `SqlProviderAdapter` | Lớp tích hợp của thư viện để annotation provider MyBatis sử dụng statement đó |

Chúng không phải ba cách viết tên cho cùng một lớp. Trong ví dụ lõi, ứng dụng tự cung cấp method trả SQL. Trong ví dụ DSL, ứng dụng dựng statement còn adapter đảm nhiệm bước nối với cơ chế provider của MyBatis.

Phân biệt này đặc biệt hữu ích khi chẩn đoán lỗi. Một lỗi thiếu method trong `CoreProductSqlProvider` khác với lỗi truyền sai kiểu đầu vào vào mapper đang dùng `SqlProviderAdapter`.

## 9. So sánh theo trách nhiệm

| Tiêu chí | Builder lõi `SQL` | MyBatis Dynamic SQL |
| --- | --- | --- |
| Nơi cung cấp | Artifact MyBatis core | Thư viện riêng |
| Đơn vị xây truy vấn | Mảnh chuỗi SQL | Metadata cột/bảng và các thành phần DSL |
| Kết quả xây dựng phổ biến | `String` | Mô hình câu lệnh, rồi statement provider sau render |
| Giá trị đầu vào | Thường nằm trong tham số mapper, SQL giữ placeholder do developer viết | Điều kiện DSL thu nhận giá trị, renderer tạo tham số phù hợp |
| Tên cột | Chuỗi do developer quản lý | Thường được gom trong `SqlColumn` và lớp hỗ trợ |
| Kiểm tra kiểu | Ít ràng buộc giữa chuỗi biểu thức với kiểu Java | Có kiểm tra kiểu ở nhiều thao tác DSL thông qua generic |
| Tích hợp mapper | Provider do ứng dụng viết hoặc cơ chế khai báo SQL thích hợp | Adapter và statement provider của thư viện |
| Result mapping | Vẫn cần thiết | Vẫn cần thiết |

DSL có thể giúp compiler phát hiện một số cách kết hợp kiểu không hợp lệ, chẳng hạn dùng điều kiện không phù hợp với kiểu cột đã khai báo. Tuy vậy, không nên diễn giải “có kiểu” thành “mọi câu SQL đều đúng”.

Schema thực tế, ràng buộc dữ liệu, ngữ nghĩa join, dialect và các fragment tùy chỉnh vẫn cần kiểm thử. Cả hai công cụ đều có thể bị sử dụng sai nếu cấu trúc SQL và hợp đồng dữ liệu không rõ.

## 10. SQL động với điều kiện tùy chọn

Với builder lõi, một điều kiện tùy chọn thường được thể hiện bằng `if`:

```java
if (name != null) {
    sql.WHERE("display_name = #{name}");
}
```

Với MyBatis Dynamic SQL, thư viện có các điều kiện hỗ trợ xử lý sự hiện diện, chẳng hạn:

```java
.where(displayName,
       org.mybatis.dynamic.sql.SqlBuilder.isEqualToWhenPresent(name))
```

Không nên thay một cú pháp sang cú pháp kia chỉ bằng cách đổi tên method. Cần xác nhận chính sách khi `name` null, khi mọi điều kiện đều bị loại và khi đầu vào là một collection rỗng.

Thư viện có các cơ chế kiểm tra bảo vệ ở những trường hợp tạo câu lệnh nhất định, bao gồm các tình huống điều kiện không render. Hành vi cụ thể phải được kiểm tra với API và cấu hình dự án đang dùng; không coi sự hiện diện của thư viện là bảo đảm mọi update/delete luôn có điều kiện mong muốn.

Với cả hai công cụ, cần xác định rõ “không lọc”, “không có kết quả” và “đầu vào không hợp lệ”. Ba ý nghĩa này không được đồng nhất chỉ vì một giá trị là null hoặc một danh sách rỗng.

## 11. INSERT, UPDATE và DELETE cũng có hai mô hình API

Builder lõi dùng các method như:

```java
new org.apache.ibatis.jdbc.SQL()
        .INSERT_INTO("product")
        .VALUES("display_name", "#{displayName}")
        .toString();
```

Hoặc:

```java
new org.apache.ibatis.jdbc.SQL()
        .UPDATE("product")
        .SET("display_name = #{displayName}")
        .WHERE("id = #{id}")
        .toString();
```

MyBatis Dynamic SQL có các DSL và statement provider riêng cho insert, update, delete, với cách ánh xạ giá trị, điều kiện và render tương ứng. Không đưa một đối tượng statement của thư viện vào một provider lõi đang kỳ vọng `Map` tham số tùy ý rồi coi chúng hoán đổi trực tiếp được.

Khi chuyển một thao tác ghi từ công cụ này sang công cụ kia, phải kiểm tra lại generated keys nếu có, tên/đường dẫn tham số, nullability, điều kiện định danh và số dòng bị tác động. Giao dịch vẫn do ứng dụng cùng thành phần tích hợp MyBatis quản lý.

## 12. Những gì hai công cụ đều không tự làm

Cả `.toString()` của builder lõi lẫn `.render(...)` của DSL đều không tự commit dữ liệu. Chúng tạo biểu diễn câu lệnh để một thành phần khác thực thi.

Cả hai cũng không tự quyết định:

- Người gọi có quyền đọc hoặc sửa dữ liệu nào.
- Giá trị null có nghĩa là bỏ qua, tìm null hay xóa nội dung.
- Một dòng dữ liệu có đáp ứng điều kiện hợp lệ của đối tượng nghiệp vụ không.
- Truy vấn có dùng chỉ mục hiệu quả và trả đủ ít dữ liệu không.
- Một màn hình danh sách có cần phân trang hoặc tải quan hệ theo lô không.

MyBatis Dynamic SQL không thay thế `SqlSessionFactory`, mapper và result mapping chỉ vì nó cung cấp DSL. Tương tự, builder lõi không tự có metadata schema hoặc bảo đảm kiểu chỉ vì SQL được dựng bằng method Java.

## 13. Chọn công cụ theo nhu cầu thực tế

Builder lõi phù hợp khi dự án đã dùng MyBatis, số truy vấn dựng bằng Java còn gọn và nhóm muốn giữ kiểm soát trực tiếp các fragment SQL mà không thêm một thư viện DSL.

MyBatis Dynamic SQL đáng cân nhắc khi dự án cần mô hình bảng/cột có thể tái sử dụng, nhiều truy vấn được kết hợp bằng Java và lợi ích từ metadata cùng kiểm tra kiểu đủ lớn để bù chi phí học API và quản lý lớp hỗ trợ.

| Nhu cầu | Hướng cân nhắc |
| --- | --- |
| Một provider nhỏ có vài điều kiện | Builder lõi thường đủ để tổ chức câu lệnh |
| Nhiều thao tác lặp lại trên cùng metadata cột | DSL có thể giúp tập trung hóa định nghĩa |
| SQL đặc thù đã rõ và dài | XML hoặc SQL viết trực tiếp vẫn có thể dễ đọc hơn |
| Dự án đã có mã sinh cho MyBatis Dynamic SQL | Tiếp tục theo hợp đồng statement provider và mapper được sinh |
| Chỉ muốn bỏ việc tự nối `AND`/dấu phẩy | Không nhất thiết cần đổi toàn bộ mô hình truy vấn |

Không nên thêm dependency chỉ vì tên hai công cụ gần giống nhau hoặc có quan niệm rằng DSL tự làm SQL chạy nhanh hơn. Hiệu năng chủ yếu phụ thuộc SQL cuối cùng, giá trị bind, schema và dữ liệu.

## 14. Kiểm thử và chuyển đổi có kiểm soát

Với builder lõi, có thể kiểm tra chuỗi SQL provider trả về, sau đó gọi mapper thật để xác nhận bind và mapping.

Với MyBatis Dynamic SQL, có thể kiểm tra SQL đã render cùng map tham số, rồi gọi mapper dùng adapter để xác nhận toàn bộ luồng.

Khi chuyển đổi, nên chọn một truy vấn nhỏ và so sánh:

1. Projection gồm những cột nào và dùng alias nào.
2. Tập điều kiện, ngoặc nhóm và cách xử lý null.
3. Thứ tự sắp xếp, giới hạn và phân trang nếu có.
4. Giá trị bind và kiểu JDBC quan trọng.
5. Đối tượng hoặc số dòng nhận được từ mapper thật.

Tên tham số do renderer tạo có thể khác tên placeholder cũ; đây không nhất thiết là lỗi nếu câu lệnh và dữ liệu bind vẫn tương đương. Ngược lại, SQL nhìn gần giống nhau nhưng bỏ một điều kiện bắt buộc là thay đổi hành vi cần phát hiện.

## 15. Các nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
| --- | --- |
| Dùng `<if>` nghĩa là đang dùng thư viện MyBatis Dynamic SQL | Đó có thể chỉ là dynamic SQL của core/XML language driver |
| Import `SQL` là đủ để dùng `SqlColumn` và `RenderingStrategies` | Các kiểu DSL nằm trong dependency riêng |
| `SQL.toString()` trả cả map giá trị | Builder lõi trả chuỗi; tham số mapper được quản lý riêng |
| Statement provider đã render là kết quả truy vấn | Nó mô tả SQL và tham số, chưa phải dữ liệu đọc từ bảng |
| DSL có kiểu nên schema luôn đúng | Metadata vẫn có thể sai hoặc lạc hậu so với cơ sở dữ liệu |
| Dùng DSL thì không cần result mapping | MyBatis vẫn cần ánh xạ cột về đối tượng Java |
| Có builder là không cần quan tâm bind parameter | Các fragment tùy chỉnh vẫn phải giữ cấu trúc tách khỏi dữ liệu |

Điểm phân biệt thực hành là xem dữ liệu được tạo ra sau bước xây câu lệnh. Builder lõi cho một chuỗi SQL có các placeholder do ứng dụng quản lý. MyBatis Dynamic SQL cho một mô hình rồi render thành SQL cùng tham số theo API thư viện. Từ đó, chọn mapper, adapter và cách kiểm thử đúng với công cụ đang dùng.