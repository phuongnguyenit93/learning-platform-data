# Khai báo ánh xạ bằng @Results và @Result

Câu SQL xác định dữ liệu được đọc; ánh xạ kết quả xác định dữ liệu đó đi vào đâu trong đối tượng Java. Trong MyBatis, `@Results` và `@Result` cho phép mô tả hợp đồng này ngay trên phương thức mapper, đặc biệt khi tên cột khác tên thuộc tính hoặc cần cấu hình kiểu dữ liệu và quan hệ một cách tường minh.

Bài học sử dụng các truy vấn sản phẩm để làm rõ cách ánh xạ một dòng, tái sử dụng mapping và xử lý những khác biệt giữa cấu trúc SQL với cấu trúc đối tượng.

## 1. Phân biệt SQL với ánh xạ kết quả

Giả sử bảng `product` có các cột:

```text
id
category_id
display_name
unit_price
```

Đối tượng Java lại có các thuộc tính:

```text
id
displayName
unitPrice
```

Danh sách thuộc tính thực sự cần ánh xạ là `id`, `displayName`, `unitPrice`. `display_name` và `displayName` diễn đạt cùng một thông tin nhưng không có cùng tên. Nếu không có alias, quy tắc ánh xạ tự động phù hợp hoặc cấu hình tường minh, ứng dụng có thể nhận một đối tượng chưa có giá trị ở thuộc tính mong đợi.

Có thể mô tả ánh xạ như sau:

```text
ResultSet                          ProductView
---------                          -----------
id                ------------->  id
display_name      ------------->  displayName
unit_price        ------------->  unitPrice
```

`@Select` cung cấp câu SQL; `@Results` chứa tập quy tắc; mỗi `@Result` mô tả một quy tắc đọc cột vào thuộc tính hoặc đọc quan hệ.

## 2. Ví dụ đầy đủ với JavaBean

Đối tượng nhận kết quả:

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

Mapper:

```java
package example.persistence;

import example.model.ProductView;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Result;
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
}
```

Ví dụ dùng text block, có trong Java từ phiên bản 15. Nếu dự án dùng phiên bản cũ hơn, có thể thay SQL bằng chuỗi nối hoặc mảng chuỗi trong `@Select`.

Khi truy vấn trả một dòng, MyBatis đọc cột `display_name` và gán giá trị cho thuộc tính `displayName`. Với JavaBean này, setter tương ứng là `setDisplayName`. MyBatis có khả năng truy cập thuộc tính theo cơ chế phản chiếu, nhưng cung cấp JavaBean rõ ràng giúp hợp đồng ánh xạ và việc sử dụng đối tượng dễ hiểu hơn.

Trong ví dụ, MyBatis có thể suy ra kiểu của `unitPrice` là `BigDecimal` từ mô hình Java. Không phải mọi `@Result` đều cần khai báo lại `javaType` hoặc `jdbcType`.

## 3. Hai loại id khác nhau

Trong cùng ví dụ có hai nơi sử dụng từ `id`:

```java
@Results(id = "productViewMap", value = {
    @Result(id = true, column = "id", property = "id")
})
```

Chúng có ý nghĩa khác nhau:

| Khai báo | Ý nghĩa |
| --- | --- |
| `@Results(id = "productViewMap")` | Đặt tên cho toàn bộ result map để có thể tham chiếu và tái sử dụng |
| `@Result(id = true, ...)` | Đánh dấu thuộc tính này là thành phần định danh của đối tượng được ánh xạ |
| `column = "id"` | Tên cột hoặc nhãn cột trong kết quả truy vấn |
| `property = "id"` | Tên thuộc tính Java nhận giá trị |

`id = true` không tạo khóa chính trong bảng, không thêm `DISTINCT`, không giới hạn số dòng và không tự loại mọi phần tử trùng trong một danh sách kết quả phẳng. Nó cung cấp thông tin định danh cho cơ chế result mapping, đặc biệt có ý nghĩa khi MyBatis tổ chức các đối tượng trong ánh xạ lồng nhau.

Tính duy nhất của dòng truy vấn vẫn do SQL và ràng buộc cơ sở dữ liệu quyết định. Nếu đối tượng có khóa ghép, có thể đánh dấu nhiều `@Result` tương ứng với các thành phần định danh.

## 4. Các thuộc tính quan trọng của @Result

| Thuộc tính | Dùng để làm gì | Khi nào cần chú ý |
| --- | --- | --- |
| `column` | Chỉ cột hoặc alias được đọc từ `ResultSet` | Phải khớp projection thực tế của SQL |
| `property` | Chỉ thuộc tính trên đối tượng kết quả | Không phải tên cột hoặc tên getter đầy đủ |
| `id` | Đánh dấu thành phần định danh | Nên phản ánh khóa xác định đối tượng |
| `javaType` | Chỉ rõ kiểu Java dùng cho ánh xạ | Hữu ích khi suy luận kiểu không đủ rõ, ví dụ một số ánh xạ vào map |
| `jdbcType` | Chỉ rõ kiểu JDBC cho lựa chọn xử lý dữ liệu | Không phải cách thay `NULL` bằng mặc định |
| `typeHandler` | Chọn lớp chuyển đổi giữa JDBC và Java | Dùng khi kiểu hoặc quy ước lưu trữ cần xử lý riêng |
| `one` | Cấu hình ánh xạ một đối tượng liên quan | Thường dùng với `@One` và một truy vấn liên quan |
| `many` | Cấu hình ánh xạ một tập đối tượng liên quan | Thường dùng với `@Many` và một truy vấn liên quan |

Thuộc tính `property` thường dùng tên như `displayName`, không phải `setDisplayName` và cũng không phải `display_name` nếu mô hình Java không có thuộc tính đó.

Không cần điền mọi thuộc tính chỉ để mapping trông đầy đủ. Khai báo những gì giúp xác định đúng hợp đồng, còn các kiểu dữ liệu thông thường có thể để MyBatis suy luận qua mô hình.

## 5. column tham chiếu nhãn cột của kết quả truy vấn

Một mapping được định nghĩa cho hình dạng của kết quả, không chỉ cho bảng gốc.

Ví dụ truy vấn đặt alias để tránh trùng tên khi join:

```java
@Select("""
    SELECT p.id AS product_id,
           p.display_name AS product_name,
           p.unit_price AS product_price
    FROM product p
    JOIN category c ON c.id = p.category_id
    WHERE c.code = #{categoryCode}
    ORDER BY p.id
    """)
@Results(id = "aliasedProductMap", value = {
    @Result(id = true, column = "product_id", property = "id"),
    @Result(column = "product_name", property = "displayName"),
    @Result(column = "product_price", property = "unitPrice")
})
java.util.List<ProductView> findByCategoryCode(
        @Param("categoryCode") String categoryCode);
```

Với cấu hình MyBatis thông thường dùng nhãn cột, `column` phải nhận `product_id`, `product_name`, `product_price`. Không dùng `p.id` vì đó là biểu thức trong SQL, không phải nhãn cột đã được đặt trong kết quả.

Khi join, nên liệt kê cột và đặt alias duy nhất thay vì `SELECT *`. Hai bảng cùng có cột `id` hoặc `name` có thể làm việc đọc kết quả không rõ ràng. `@Result` không tự đoán bảng nguồn của một nhãn bị trùng.

Nếu cấu hình `useColumnLabel` đã được thay đổi so với mặc định, cần kiểm tra hành vi thực tế của driver và projection. Trong phần lớn mapper thông thường, giữ nhãn cột rõ ràng và nhất quán là cách dễ kiểm soát.

## 6. Tái sử dụng bằng @ResultMap

Sau khi đặt tên `productViewMap`, phương thức khác trong cùng mapper có thể dùng lại:

```java
import java.util.List;
import org.apache.ibatis.annotations.ResultMap;

@Select("""
    SELECT id, display_name, unit_price
    FROM product
    WHERE category_id = #{categoryId}
    ORDER BY id
    """)
@ResultMap("productViewMap")
List<ProductView> findByCategoryId(
        @Param("categoryId") long categoryId);
```

Đoạn phương thức này được thêm vào `ProductMapper` đã có mapping ở trên; các import thuộc về phần đầu file interface.

Tên đầy đủ của result map bao gồm namespace của mapper:

```java
@ResultMap("example.persistence.ProductMapper.productViewMap")
```

Dạng đầy đủ hữu ích khi tham chiếu từ mapper khác. Result map đó phải được cấu hình và đăng ký trong cùng `Configuration` mà truy vấn sử dụng.

Tái sử dụng chỉ đúng khi các truy vấn trả những cột hoặc alias mà mapping cần:

```text
productViewMap yêu cầu:
    id
    display_name
    unit_price
```

Nếu một truy vấn mới đổi alias thành `product_name` nhưng vẫn dùng mapping đọc `display_name`, hợp đồng đã bị phá vỡ. Việc cùng trả về `ProductView` không đủ để bảo đảm hai projection dùng chung được mapping.

`@ResultMap` cũng có thể tham chiếu một result map được định nghĩa trong XML nếu nó đã được đăng ký đúng. Một dự án có thể chọn annotation cho câu SQL ngắn và XML cho cấu trúc mapping phức tạp, miễn là định danh và nơi định nghĩa được quản lý nhất quán.

## 7. Ánh xạ tường minh và ánh xạ tự động có thể cùng hoạt động

Khai báo một vài `@Result` không đồng nghĩa MyBatis chỉ được gán đúng những thuộc tính đó. Các cột chưa được ánh xạ tường minh vẫn có thể tham gia ánh xạ tự động, tùy cấu hình `autoMappingBehavior` và cấu trúc result map.

Ví dụ, một mapping chỉ ghi:

```java
@Results({
    @Result(column = "display_name", property = "displayName")
})
```

vẫn có thể nhận thêm giá trị `id` qua auto mapping khi điều kiện phù hợp. Do đó, không nên xem danh sách `@Result` như một danh sách cột được phép công khai hoặc một rào chắn ngăn mọi thuộc tính khác được gán.

Nếu muốn kiểm soát dữ liệu trả ra API, hãy thiết kế projection và DTO rõ ràng. Chọn những cột thật sự cần trong SQL, thay vì truy vấn toàn bộ rồi trông chờ danh sách annotation tự loại phần còn lại.

Đối với `snake_case`, có ba lựa chọn phổ biến:

| Lựa chọn | Ví dụ |
| --- | --- |
| Alias trong SQL | `display_name AS displayName` |
| `@Result` | `column = "display_name", property = "displayName"` |
| Cấu hình tự động | Bật `mapUnderscoreToCamelCase` khi phù hợp với quy ước dự án |

Không nên dựa vào một tùy chọn toàn cục mà chưa biết dự án có bật hay không. Với `@Result` tường minh, người đọc có thể nhìn ngay ra quy tắc tại mapper. Khi kết hợp nhiều cách, cần giữ nhất quán để tránh mapping có các alias và tên cột mâu thuẫn.

## 8. Kiểu Java, kiểu JDBC và giá trị NULL

Có thể khai báo kiểu rõ hơn khi cần:

```java
@Result(
    column = "unit_price",
    property = "unitPrice",
    javaType = java.math.BigDecimal.class,
    jdbcType = org.apache.ibatis.type.JdbcType.DECIMAL
)
```

Đối với JavaBean đã có `BigDecimal unitPrice` và một cột số thập phân thông thường, cấu hình này thường không bắt buộc. Nó thể hiện rõ kiểu mong muốn nhưng không thay đổi giá trị nghiệp vụ.

Đặc biệt, `jdbcType = DECIMAL` không có nghĩa là SQL `NULL` sẽ thành `BigDecimal.ZERO`. Một giá trị thiếu vẫn cần một chính sách: cho phép `null`, từ chối dữ liệu thiếu hoặc dùng giá trị thay thế được nghiệp vụ chấp nhận.

Các kiểu wrapper như `Long`, `Integer`, `Boolean` có khả năng giữ trạng thái Java `null`; primitive như `long`, `int`, `boolean` thì không. Khi ánh xạ vào JavaBean có thuộc tính primitive, việc không gán được null có thể khiến giá trị mặc định ban đầu như `0` hoặc `false` còn lại. Vì vậy, không nên chọn primitive cho trường có thể thiếu chỉ vì muốn tránh nhìn thấy `null`.

`callSettersOnNulls` ảnh hưởng việc gọi setter với giá trị null trong ánh xạ thuộc tính; nó không tạo ý nghĩa nghiệp vụ cho dữ liệu thiếu và không khiến primitive chứa được null.

Khi query dùng `LEFT JOIN`, các cột của phía không khớp có thể là `NULL` dù cột tương ứng trong bảng gốc có ràng buộc `NOT NULL`. Luôn đánh giá nullability theo kết quả SQL, không chỉ theo định nghĩa từng bảng.

## 9. Khi nào chỉ định TypeHandler

Một `TypeHandler` chuyển đổi biểu diễn giữa JDBC và Java. Ví dụ, cột chứa mã trạng thái `A` hoặc `I`, còn Java dùng một enum nghiệp vụ với tên không trùng các mã này. Khi đó cần một quy tắc chuyển đổi riêng thay vì mong `@Result` tự suy luận ý nghĩa của mã.

Có thể chỉ định handler trên đúng thuộc tính cần xử lý:

```java
@Result(
    column = "status_code",
    property = "status",
    javaType = ProductStatus.class,
    typeHandler = ProductStatusTypeHandler.class
)
```

Đây là phần cấu hình cho một mô hình mở rộng có thuộc tính `status`; `ProductStatus` và `ProductStatusTypeHandler` là các kiểu do ứng dụng định nghĩa, không phải lớp có sẵn trong MyBatis. Chỉ thêm mapping này khi các kiểu đó đã được triển khai và truy vấn có trả cột `status_code`.

Handler cần xử lý rõ ba tình huống: giá trị hợp lệ, SQL `NULL` và mã không được nhận biết. Không nên âm thầm đổi mọi mã lạ thành một trạng thái hợp lệ vì như vậy có thể che lỗi dữ liệu.

Chỉ định handler ở một `@Result` giúp giới hạn quy tắc vào mapping đó. Đăng ký handler theo kiểu Java trên toàn hệ thống có phạm vi tác động rộng hơn và cần phù hợp với mọi nơi dùng kiểu đó.

Nếu handler đọc bằng `ResultSet.getInt()` hoặc một getter JDBC primitive tương tự, phải kiểm tra `wasNull()` khi cần phân biệt SQL `NULL` với giá trị `0`. Mapping tường minh không thể khôi phục thông tin đã bị custom handler làm mất.

## 10. Ánh xạ một đối tượng liên quan bằng @One

Một sản phẩm có thể thuộc một nhóm. Với nested select, truy vấn sản phẩm lấy `category_id`, sau đó dùng giá trị đó làm tham số cho một mapper khác.

Đối tượng nhóm:

```java
package example.model;

public class CategoryView {
    private Long id;
    private String name;

    public CategoryView() {
    }

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public String getName() {
        return name;
    }

    public void setName(String name) {
        this.name = name;
    }
}
```

Một DTO chi tiết mở rộng từ `ProductView` của ví dụ chính:

```java
package example.model;

public class ProductDetails extends ProductView {
    private CategoryView category;

    public CategoryView getCategory() {
        return category;
    }

    public void setCategory(CategoryView category) {
        this.category = category;
    }
}
```

Mapper đọc nhóm:

```java
package example.persistence;

import example.model.CategoryView;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Result;
import org.apache.ibatis.annotations.Results;
import org.apache.ibatis.annotations.Select;

public interface CategoryMapper {

    @Select("SELECT id, name FROM category WHERE id = #{id}")
    @Results({
        @Result(id = true, column = "id", property = "id"),
        @Result(column = "name", property = "name")
    })
    CategoryView findById(@Param("id") long id);
}
```

Trong mapper sản phẩm, bổ sung phương thức sau cùng các import tương ứng:

```java
import example.model.ProductDetails;
import org.apache.ibatis.annotations.One;
import org.apache.ibatis.mapping.FetchType;

@Select("""
    SELECT id, display_name, unit_price, category_id
    FROM product
    WHERE id = #{id}
    """)
@Results(id = "productDetailsMap", value = {
    @Result(id = true, column = "id", property = "id"),
    @Result(column = "display_name", property = "displayName"),
    @Result(column = "unit_price", property = "unitPrice"),
    @Result(
        column = "category_id",
        property = "category",
        one = @One(
            select = "example.persistence.CategoryMapper.findById",
            fetchType = FetchType.EAGER
        )
    )
})
ProductDetails findDetailsById(@Param("id") long id);
```

Ở `@Result` cuối cùng, `column` không được gán trực tiếp vào một `Long category`. Giá trị cột là đầu vào cho câu truy vấn chỉ định trong `@One`, còn đối tượng trả về của truy vấn đó được gán vào `category`.

Cả hai mapper phải được đăng ký. Tên trong `select` là định danh statement gồm namespace mapper và tên phương thức, không phải một câu SQL được viết trực tiếp trong `@One`.

`FetchType.EAGER` làm yêu cầu tải quan hệ ngay trở nên tường minh trong ví dụ. Nếu chuyển sang lazy loading, cần hiểu cấu hình proxy, thời điểm truy cập và vòng đời session; thay annotation không làm chi phí truy vấn biến mất.

## 11. Ánh xạ tập đối tượng bằng @Many và chi phí N+1

Với một nhóm có nhiều sản phẩm, một mapping nested select có thể có hình dạng:

```java
@Result(
    column = "id",
    property = "products",
    many = @org.apache.ibatis.annotations.Many(
        select = "example.persistence.ProductMapper.findByCategoryId",
        fetchType = org.apache.ibatis.mapping.FetchType.EAGER
    )
)
```

Mapping này giả định DTO nhóm đã được bổ sung thuộc tính `List<ProductView> products` có getter/setter, và `findByCategoryId` là phương thức mapper đã khai báo ở phần tái sử dụng mapping. Giá trị `id` của dòng nhóm trở thành tham số truy vấn danh sách sản phẩm.

Không khai báo đồng thời `one` và `many` cho cùng một thuộc tính. Chọn theo hình dạng của quan hệ và kết quả mà câu truy vấn liên quan trả về.

Nested select dễ đọc với một đối tượng đơn lẻ nhưng có thể gây N+1:

```text
1 truy vấn lấy N sản phẩm
+ các truy vấn lấy nhóm tương ứng
```

Trong trường hợp các khóa liên quan khác nhau và chưa được đáp ứng từ cache, tổng số truy vấn có thể lên tới `1 + N`. Local cache có thể tránh một số truy vấn lặp cho cùng khóa trong cùng session, nhưng không nên dựa vào đó để bỏ qua thiết kế tải dữ liệu.

Với màn hình danh sách, cân nhắc một projection join lấy đúng dữ liệu cần hiển thị hoặc tải các quan hệ theo lô. Ánh xạ đối tượng lồng nhau phức tạp từ kết quả join có thể được tổ chức rõ hơn bằng XML result map. Cần đo số câu SQL thực tế; một phương thức Java trả danh sách không có nghĩa hệ thống chỉ chạy một SQL.

## 12. Đối tượng bất biến cần hợp đồng constructor rõ ràng

`@Result(property = "...")` mô tả một thuộc tính đích. Nó không khai báo thứ tự và kiểu của tham số constructor như các annotation chuyên cho constructor mapping.

Nếu DTO là record hoặc lớp bất biến, nên thiết kế ánh xạ constructor bằng `@ConstructorArgs` và `@Arg`, hoặc một cơ chế constructor mapping đã được cấu hình, kiểm chứng phù hợp. Không nên biến đối tượng thành mutable chỉ để giữ nguyên một mapping viết cho JavaBean.

Cần phân biệt hai trách nhiệm:

| Trách nhiệm | Công cụ điển hình |
| --- | --- |
| Cột nào gán vào thuộc tính nào | `@Results`, `@Result` |
| Cột nào đi vào tham số constructor nào | `@ConstructorArgs`, `@Arg` |
| Giá trị nào được coi là hợp lệ | Constructor, value object hoặc bước chuyển đổi nghiệp vụ |

Dù dùng cách nào, annotation ánh xạ không tự bảo đảm tên không rỗng, giá không âm hoặc quan hệ bắt buộc luôn tồn tại. Các điều kiện nghiệp vụ phải được thể hiện ở nơi phù hợp của mô hình.

## 13. Chẩn đoán lỗi mapping theo hợp đồng

Khi kết quả không đúng, nên kiểm tra theo thứ tự sau:

1. Chạy đúng SQL với tham số tương ứng và xem các nhãn cột thực tế.
2. Đối chiếu từng `column` với projection, đặc biệt sau khi đổi alias hoặc thêm join.
3. Đối chiếu từng `property` với kiểu trả về thực tế và thuộc tính của đối tượng.
4. Kiểm tra kiểu Java, TypeHandler và giá trị SQL `NULL`.
5. Kiểm tra result map tham chiếu có đúng namespace và đã được đăng ký hay không.
6. Nếu có quan hệ, kiểm tra statement con, kiểu tham số và số câu SQL phát sinh.

Các biểu hiện thường gặp:

| Biểu hiện | Điều cần kiểm tra |
| --- | --- |
| Thuộc tính nhận `null` ngoài ý muốn | Sai tên cột, thiếu ánh xạ, dữ liệu thật sự null hoặc handler trả null |
| Lỗi không tìm thấy setter/thuộc tính | Sai `property`, sai kiểu đối tượng hoặc dùng mapping JavaBean cho mô hình không phù hợp |
| Lỗi đọc cột | `column` không có trong kết quả hoặc alias không đúng |
| Lỗi chuyển đổi kiểu | Kiểu Java và dữ liệu JDBC không tương thích, handler chưa phù hợp |
| Không tìm được result map | Sai định danh hoặc mapper/XML chứa định nghĩa chưa được đăng ký |
| Danh sách chạy chậm dù SQL chính nhanh | Nested select phát sinh thêm nhiều truy vấn |

Không tự động bật thêm nhiều cấu hình toàn cục để chữa một lỗi chưa rõ nguyên nhân. Một mapping sai tên cột cần được sửa tại hợp đồng cột, còn một dữ liệu thiếu cần chính sách xử lý dữ liệu; hai vấn đề này không được giải quyết bởi cùng một tùy chọn.

## 14. Những tình huống nên kiểm thử

Một kiểm thử tích hợp mapper nên xác nhận giá trị thực sự trong đối tượng, không chỉ xác nhận phương thức không ném lỗi:

| Trường hợp | Kỳ vọng cần kiểm tra |
| --- | --- |
| Tên cột khác tên thuộc tính | `display_name` đi đúng vào `displayName` |
| Giá có phần thập phân | `unitPrice` giữ đúng giá trị và kiểu `BigDecimal` |
| Có SQL `NULL` | Kết quả theo đúng chính sách nullability |
| Tái sử dụng result map | Mọi truy vấn liên quan trả đúng các cột mapping yêu cầu |
| Join có cột trùng tên | Alias duy nhất và từng giá trị vào đúng đối tượng |
| Quan hệ không tồn tại hoặc khóa liên quan null | Trạng thái vắng mặt được xử lý đúng hợp đồng |
| Danh sách có nhiều quan hệ | Số truy vấn phù hợp với thiết kế, không phát sinh N+1 ngoài dự kiến |

Với `BigDecimal`, khi mục tiêu là so sánh giá trị số, cần chú ý `equals` còn so sánh scale. Chẳng hạn `10.0` và `10.00` bằng nhau về giá trị số nhưng không bằng nhau theo `BigDecimal.equals`. Chọn phép khẳng định phù hợp với hợp đồng dữ liệu, tránh coi một khác biệt scale không liên quan là lỗi mapping.

Mock mapper không kiểm tra được `@Results` hay `@Result` vì nó bỏ qua quá trình đọc `ResultSet`. Kiểm thử ánh xạ phải đi qua MyBatis và một cơ sở dữ liệu có hành vi phù hợp với môi trường triển khai.

## 15. Quy tắc thực hành

Giữ projection SQL và result map như hai phần của cùng một hợp đồng. Khi đổi alias, kiểu cột hoặc kiểu DTO, hãy kiểm tra các mapping và các phương thức đang tái sử dụng chúng.

Dùng `@Results` và `@Result` để làm rõ những khác biệt thực sự giữa dữ liệu quan hệ và đối tượng Java. Đặt tên result map khi cần tái sử dụng, đánh dấu đúng thành phần định danh, xử lý `NULL` theo ý nghĩa dữ liệu và xem xét chi phí của các quan hệ nested select. Với các điều kiện đó, mapping bằng annotation vừa gọn vừa đủ tường minh để kiểm tra trong mã nguồn.