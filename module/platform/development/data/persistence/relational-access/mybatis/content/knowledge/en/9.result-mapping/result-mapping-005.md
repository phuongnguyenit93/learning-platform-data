# Xác định kiểu phần tử khi phương thức trả collection

Trong MYBATIS, lập trình viên chủ động viết SQL và khai báo cách ánh xạ kết quả về Java. Khi một truy vấn trả nhiều dòng, phương thức Mapper thường trả `List<T>`, `Set<T>` hoặc một dạng collection khác. Điều quan trọng là phân biệt **kiểu của collection chứa kết quả** với **kiểu của từng phần tử mà MyBatis phải tạo từ dữ liệu SQL**.

Bài học thuộc chương **Ánh xạ kết quả**, tập trung vào cách xác định kiểu phần tử trong chữ ký Mapper, `resultType`, `resultMap` và annotation. Nắm rõ hợp đồng này giúp dùng Mapper, SqlSession, truy vấn động và tích hợp Spring Boot nhất quán, đồng thời tránh những lỗi chỉ xuất hiện khi phía gọi lấy phần tử ra khỏi danh sách.

## 1. Mục tiêu

Sau bài học, bạn có thể:

- Phân biệt `List<ProductSummary>` với `ProductSummary` trong cấu hình ánh xạ.
- Chọn `resultType` là kiểu phần tử, không phải kiểu collection bao ngoài.
- Dùng `resultMap` để khai báo một kiểu đối tượng rồi trả nhiều đối tượng qua Mapper.
- Nhận biết sự khác nhau giữa danh sách DTO, danh sách giá trị đơn và danh sách Map.
- Phân biệt collection kết quả của phương thức với thuộc tính collection bên trong một đối tượng.
- Kiểm tra kiểu và dữ liệu của phần tử thay vì chỉ kiểm tra danh sách không rỗng.

## 2. Hai tầng kiểu trong một kết quả nhiều dòng

Xét phương thức:

```java
List<ProductSummary> findByStatus(String status);
```

Có hai tầng:

```text
List<ProductSummary>
|    |
|    +-- Kiểu của mỗi phần tử: ProductSummary
+------- Kiểu bao ngoài: List
```

Luồng xử lý cơ bản:

```text
Các dòng trong ResultSet
        |
        v
Ánh xạ từng dòng / kết quả theo cấu hình
        |
        v
ProductSummary, ProductSummary, ProductSummary
        |
        v
Tập kết quả trả cho phương thức Mapper
        |
        v
List<ProductSummary>
```

Với truy vấn phẳng trong bài học, mỗi dòng tương ứng một đối tượng. Với ánh xạ quan hệ lồng nhau, nhiều dòng SQL có thể được hợp nhất vào một đồ thị đối tượng; khi đó không thể suy ra số phần tử ngoài chỉ bằng số dòng SQL. Dù ở trường hợp nào, kiểu đối tượng được ánh xạ vẫn phải được xác định rõ.

Trong XML, khai báo thông thường là:

```xml
resultType="com.example.product.ProductSummary"
```

không phải:

```xml
resultType="java.util.List"
```

`resultType` trả lời “đối tượng kết quả có kiểu gì?”, không phải “phương thức dùng loại hộp chứa nào?”.

## 3. Ví dụ hoàn chỉnh với List<DTO>

### 3.1. Schema minh họa

```sql
CREATE TABLE product (
    id BIGINT PRIMARY KEY,
    sku VARCHAR(80) NOT NULL UNIQUE,
    product_name VARCHAR(200) NOT NULL,
    price DECIMAL(12, 2) NOT NULL,
    status VARCHAR(20) NOT NULL
);
```

Một màn hình danh sách chỉ cần id, mã sản phẩm, tên và giá. Không nhất thiết phải trả toàn bộ mô hình nghiệp vụ có nhiều thuộc tính khác.

### 3.2. DTO phần tử

```java
package com.example.product;

import java.math.BigDecimal;

public class ProductSummary {
    private Long id;
    private String sku;
    private String name;
    private BigDecimal price;

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public String getSku() {
        return sku;
    }

    public void setSku(String sku) {
        this.sku = sku;
    }

    public String getName() {
        return name;
    }

    public void setName(String name) {
        this.name = name;
    }

    public BigDecimal getPrice() {
        return price;
    }

    public void setPrice(BigDecimal price) {
        this.price = price;
    }
}
```

### 3.3. Mapper interface

```java
package com.example.product;

import java.util.List;
import org.apache.ibatis.annotations.Param;

public interface ProductMapper {
    List<ProductSummary> findByStatus(@Param("status") String status);
}
```

Generic `ProductSummary` cho phía gọi biết mỗi phần tử có kiểu gì. `@Param("status")` đặt tên rõ cho tham số SQL.

### 3.4. Mapper XML dùng resultType

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
    PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
    "https://mybatis.org/dtd/mybatis-3-mapper.dtd">

<mapper namespace="com.example.product.ProductMapper">

    <select id="findByStatus"
            resultType="com.example.product.ProductSummary">
        SELECT
            id,
            sku,
            product_name AS name,
            price
        FROM product
        WHERE status = #{status}
        ORDER BY id
    </select>

</mapper>
```

`ProductSummary` là kiểu của một phần tử. Các nhãn `id`, `sku`, `name`, `price` phù hợp với thuộc tính Java để ánh xạ tự động theo cấu hình thông thường sử dụng nhãn cột.

MyBatis nhận biết đây là một phương thức trả nhiều kết quả qua kiểu trả về của Mapper. Không cần khai báo thêm một lớp `ListProductSummary` chỉ để chứa các dòng của truy vấn.

### 3.5. Sử dụng kết quả

```java
List<ProductSummary> products = mapper.findByStatus("ACTIVE");

for (ProductSummary product : products) {
    System.out.println(product.getSku() + ": " + product.getName());
}
```

Với truy vấn collection thông thường không có dòng phù hợp, kết quả là collection rỗng. Vòng lặp xử lý được trường hợp đó mà không cần dùng `null` làm dấu hiệu “không có phần tử”.

## 4. resultMap cũng mô tả kiểu phần tử

Nếu muốn khai báo tường minh quan hệ giữa tên cột và thuộc tính, thay phần `select` bằng một `resultMap`:

```xml
<resultMap id="productSummaryMap"
           type="com.example.product.ProductSummary"
           autoMapping="false">
    <id property="id" column="id" />
    <result property="sku" column="sku" />
    <result property="name" column="product_name" />
    <result property="price" column="price" />
</resultMap>

<select id="findByStatus" resultMap="productSummaryMap">
    SELECT
        id,
        sku,
        product_name,
        price
    FROM product
    WHERE status = #{status}
    ORDER BY id
</select>
```

Đây là phương án thay thế cho statement cùng `id` ở ví dụ trước, không định nghĩa trùng cả hai.

Các tầng kiểu vẫn giữ nguyên:

```text
resultMap.type = ProductSummary
Mapper trả về = List<ProductSummary>
```

Không khai báo:

```xml
<resultMap id="wrongMap" type="java.util.List">
    <!-- Các thuộc tính id, sku, name không mô tả một List -->
</resultMap>
```

`type` của `resultMap` là đối tượng mà các khai báo `property` đang mô tả. Trong ví dụ này, đó là một sản phẩm tóm tắt, không phải danh sách sản phẩm.

Một `resultMap` có thể được nhiều truy vấn tham chiếu nếu chúng trả cùng hình dạng dữ liệu. Mỗi phương thức có thể chọn một đối tượng hoặc nhiều đối tượng làm kiểu trả về, nhưng hợp đồng số dòng phải phù hợp với cách gọi.

## 5. Các kiểu phần tử thường gặp

| Kết quả Java | Kiểu phần tử cần ánh xạ | Cấu hình điển hình |
| --- | --- | --- |
| `List<ProductSummary>` | `ProductSummary` | `resultType` DTO hoặc `resultMap` có `type` DTO |
| `List<Long>` | `Long` | `resultType="java.lang.Long"` |
| `List<String>` | `String` | `resultType="java.lang.String"` |
| `List<Map<String, Object>>` | Một Map biểu diễn một dòng | `resultType="java.util.Map"` |
| `Set<ProductSummary>` | `ProductSummary` | Vẫn ánh xạ DTO; cần xét quy tắc tập hợp |

### 5.1. Danh sách giá trị đơn

Mapper:

```java
List<Long> findIdsByStatus(@Param("status") String status);
```

XML:

```xml
<select id="findIdsByStatus" resultType="java.lang.Long">
    SELECT id
    FROM product
    WHERE status = #{status}
    ORDER BY id
</select>
```

Mỗi phần tử là một giá trị `Long`, không phải một `ProductSummary` chỉ có trường id.

Với `List<String>`, cũng nên viết một cột có ý nghĩa rõ ràng:

```xml
<select id="findNamesByStatus" resultType="java.lang.String">
    SELECT product_name
    FROM product
    WHERE status = #{status}
    ORDER BY id
</select>
```

Cần có phương thức `List<String> findNamesByStatus(...)` tương ứng khi sử dụng statement này.

Không chọn nhiều cột rồi kỳ vọng `resultType="java.lang.String"` tự ghép chúng thành một chuỗi hoặc tạo một DTO. Khi một phần tử cần nhiều thuộc tính, hãy định nghĩa kiểu phần tử phù hợp.

### 5.2. Danh sách Map, một Map cho một dòng

Mapper:

```java
List<java.util.Map<String, Object>> findRowsByStatus(
    @Param("status") String status
);
```

XML:

```xml
<select id="findRowsByStatus" resultType="java.util.Map">
    SELECT
        id AS product_id,
        sku AS product_sku,
        product_name AS product_name,
        price AS product_price
    FROM product
    WHERE status = #{status}
    ORDER BY id
</select>
```

Kiểu bao ngoài là `List`. Mỗi phần tử là một `Map` chứa dữ liệu một dòng. Các khóa Map phụ thuộc nhãn cột và cách metadata được xử lý; kiểu giá trị phụ thuộc dữ liệu và driver, không phải mọi giá trị đều là `String`.

Map có thể hữu ích với hình dạng dữ liệu linh hoạt, nhưng phía gọi phải truy cập bằng chuỗi và xử lý kiểu giá trị rõ ràng. DTO giúp kiểm tra tên thuộc tính và cách sử dụng dữ liệu tốt hơn ở thời điểm biên dịch.

Một phép ép kiểu như:

```java
Long id = (Long) row.get("product_id");
```

cần dựa vào hợp đồng đã kiểm chứng với driver, không chỉ dựa vào tên cột. Khi có yêu cầu kiểu dữ liệu ổn định trong nghiệp vụ, DTO với ánh xạ thích hợp thường rõ hơn.

### 5.3. Set không tự giải quyết lỗi join

Với:

```java
Set<ProductSummary> findDistinctProducts();
```

kiểu phần tử vẫn là `ProductSummary`. Tuy nhiên, tính duy nhất của phần tử trong Set phụ thuộc `equals` và `hashCode` của đối tượng cùng loại tập hợp được tạo.

JavaBean ví dụ chưa ghi đè `equals`/`hashCode`; hai instance khác nhau có cùng id không mặc nhiên được coi là cùng một sản phẩm theo ngữ nghĩa nghiệp vụ.

Không đổi `List` thành `Set` để che việc truy vấn join trả lặp dòng. Cần xác định dữ liệu muốn lấy, viết SQL hoặc cấu hình ánh xạ quan hệ đúng, rồi chọn collection phù hợp. Nếu thứ tự có ý nghĩa, cũng không suy ra Set bất kỳ sẽ bảo toàn thứ tự SQL.

## 6. Map kết quả theo khóa khác với List<Map>

Hai chữ ký sau không cùng ý nghĩa:

```java
List<Map<String, Object>> findRows();
```

```java
Map<Long, ProductSummary> findProductsById();
```

Chữ ký thứ nhất trả nhiều Map, mỗi Map là một dòng. Chữ ký thứ hai muốn một Map ngoài cùng, có id làm khóa và đối tượng sản phẩm làm giá trị.

Với nhu cầu thứ hai, MyBatis hỗ trợ `@MapKey`:

```java
import java.util.Map;
import org.apache.ibatis.annotations.MapKey;

@MapKey("id")
Map<Long, ProductSummary> findProductsById();
```

XML vẫn ánh xạ phần tử thành DTO:

```xml
<select id="findProductsById" resultMap="productSummaryMap">
    SELECT
        id,
        sku,
        product_name,
        price
    FROM product
</select>
```

Ở đây:

- `productSummaryMap` tạo từng `ProductSummary`.
- `@MapKey("id")` chỉ thuộc tính dùng làm khóa của Map ngoài cùng.
- Kiểu giá trị của Map là `ProductSummary`.

Đừng đổi `resultType` thành `java.util.Map` chỉ vì kiểu bao ngoài là Map. Điều đó sẽ mô tả một dạng phần tử khác.

Khóa Map ngoài phải phù hợp với dữ liệu. Nếu nhiều kết quả có cùng giá trị khóa, Map không thể giữ độc lập mọi kết quả dưới cùng một khóa; cần thiết kế rõ trước khi dùng cấu trúc này.

## 7. Annotation và khả năng suy ra kiểu phần tử

Với Mapper annotation và chữ ký generic cụ thể, MyBatis có thể xác định kiểu phần tử để ánh xạ kết quả:

```java
package com.example.product;

import java.util.List;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;

public interface ProductMapper {

    @Select("""
        SELECT
            id,
            sku,
            product_name AS name,
            price
        FROM product
        WHERE status = #{status}
        ORDER BY id
        """)
    List<ProductSummary> findByStatus(@Param("status") String status);
}
```

Text block yêu cầu phiên bản Java hỗ trợ. Với phiên bản cũ hơn, chuyển SQL sang cách viết chuỗi tương ứng.

Đây là phương án thay thế cho statement XML cùng phương thức. Nếu muốn tái sử dụng một `resultMap` đã định nghĩa, có thể tham chiếu bằng `@ResultMap` theo quy ước cấu hình của dự án.

Generic cụ thể như `List<ProductSummary>` giúp thể hiện kiểu phần tử. Những chữ ký raw type hoặc generic chưa được xác định làm hợp đồng kém rõ:

```java
List findByStatus(String status);
```

```java
List<Object> findByStatus(String status);
```

Không dùng `Object` chỉ để tránh chọn mô hình dữ liệu. Nếu truy vấn trả một hình dạng ổn định, hãy công bố đúng kiểu phần tử.

Với Mapper kế thừa generic hoặc cấu trúc trừu tượng phức tạp, cần xác nhận kiểu được giải quyết đúng theo phiên bản và cấu hình đang dùng. Ghi rõ `resultMap`/`resultType` phù hợp trong XML là một cách giữ hợp đồng dễ đọc khi cần.

## 8. Vì sao generic Java không tự sửa cấu hình ánh xạ sai?

Giả sử interface khai báo:

```java
List<ProductSummary> findByStatus(@Param("status") String status);
```

nhưng XML lại dùng:

```xml
<select id="findByStatus" resultType="java.util.Map">
    SELECT id, sku, product_name, price
    FROM product
    WHERE status = #{status}
</select>
```

Cấu hình đang yêu cầu tạo Map cho mỗi dòng, còn chữ ký công bố `ProductSummary`. Hai phía đã lệch nhau.

Do generic Java được xóa phần lớn thông tin kiểu ở runtime, một đối tượng `List` có thể đi qua ranh giới gọi trước khi từng phần tử được ép về kiểu mà phía gọi kỳ vọng. Lỗi có thể xuất hiện khi duyệt danh sách:

```java
for (ProductSummary product : mapper.findByStatus("ACTIVE")) {
    System.out.println(product.getName());
}
```

Không giải quyết bằng ép kiểu mạnh hơn hoặc bỏ cảnh báo biên dịch. Hãy làm cho kiểu phần tử do MyBatis tạo khớp kiểu mà Mapper công bố.

Tương tự, khai báo `resultType="java.util.List"` không yêu cầu MyBatis “trả nhiều DTO”. Nó đưa sai loại đối tượng vào vai trò phần tử và có thể gây lỗi khi khởi tạo hoặc ánh xạ.

## 9. Collection kết quả và thuộc tính collection bên trong đối tượng

Cần phân biệt hai bài toán:

```java
List<DepartmentView> findDepartments();
```

và:

```java
class DepartmentView {
    private Long id;
    private String name;
    private List<EmployeeView> employees;
    // Getter/setter tương ứng
}
```

Ở đây có hai tầng collection mang ý nghĩa khác nhau:

```text
List<DepartmentView>                  ← collection kết quả của phương thức
    DepartmentView
        employees: List<EmployeeView> ← collection thuộc tính bên trong
```

Một `resultMap` quan hệ có thể thể hiện hai kiểu đối tượng:

```xml
<resultMap id="departmentMap"
           type="com.example.department.DepartmentView"
           autoMapping="false">
    <id property="id" column="department_id" />
    <result property="name" column="department_name" />

    <collection property="employees"
                ofType="com.example.department.EmployeeView"
                notNullColumn="employee_id">
        <id property="id" column="employee_id" />
        <result property="name" column="employee_name" />
    </collection>
</resultMap>
```

Ví dụ là phần mở rộng về hình dạng ánh xạ, giả định có các lớp Java và một truy vấn join trả đúng các nhãn cột đã khai báo.

Đọc từng thuộc tính:

| Cấu hình | Kiểu đang mô tả |
| --- | --- |
| `resultMap type="DepartmentView"` | Đối tượng ngoài cùng được ánh xạ |
| Mapper `List<DepartmentView>` | Tập các đối tượng ngoài cùng trả cho phía gọi |
| `collection property="employees"` | Thuộc tính chứa nhiều phần tử trong mỗi phòng ban |
| `ofType="EmployeeView"` | Kiểu của từng phần tử trong thuộc tính đó |

Không dùng `ofType` ở `<select>` để khai báo kiểu phần tử của `List<DepartmentView>`. Đây là thuộc tính phục vụ cấu hình `<collection>` trong ánh xạ quan hệ.

Cũng không đặt `resultMap.type` là `List<DepartmentView>`; XML cần tên lớp/type alias của đối tượng ánh xạ, không phải cú pháp generic Java.

## 10. Chọn kiểu theo hình dạng và số lượng kết quả

### 10.1. Một dòng khác với nhiều dòng

```java
ProductSummary findById(Long id);
```

công bố một sản phẩm. Trong cách gọi Mapper thông thường, truy vấn tương ứng không nên trả tùy ý nhiều sản phẩm; nhiều kết quả cho một phương thức chọn một đối tượng sẽ vi phạm kỳ vọng.

```java
List<ProductSummary> findByStatus(String status);
```

công bố nhiều sản phẩm. Không có kết quả là danh sách rỗng, không phải một đối tượng có mọi trường `null`.

Tên `resultType` giống nhau không quyết định số lượng phần tử ngoài cùng. Nó xác định kiểu phần tử; chữ ký Mapper và cơ chế gọi quyết định cách nhận một hay nhiều kết quả.

### 10.2. Đừng dùng List<List<T>> để thay một mô hình dữ liệu

Nếu một màn hình cần nhóm sản phẩm theo danh mục, chỉ đổi chữ ký thành `List<List<ProductSummary>>` không khiến MyBatis tự hiểu cách nhóm. Cần một đối tượng nhóm có định danh rõ hoặc một bước xử lý thích hợp theo nghiệp vụ.

Một kiểu như:

```java
class CategoryProducts {
    private Long categoryId;
    private List<ProductSummary> products;
    // Getter/setter tương ứng
}
```

thể hiện cấu trúc rõ hơn nếu đây là hình dạng kết quả cần có. Cách truy vấn và ánh xạ quan hệ phải được thiết kế tương ứng.

### 10.3. Wrapper phân trang không phải phần tử

Các wrapper như `Page<ProductSummary>` hoặc `SearchResult<ProductSummary>` có thể chứa tổng số dòng, số trang và danh sách dữ liệu. MyBatis cơ bản không tự tạo mọi wrapper nghiệp vụ chỉ từ chữ ký đó.

Thông thường cần một lớp dịch vụ hoặc cơ chế/plugin được cấu hình để kết hợp dữ liệu và metadata. Dù dùng giải pháp nào, kiểu mỗi dòng dữ liệu vẫn là `ProductSummary`, không phải toàn bộ wrapper.

## 11. Khi gọi SqlSession trực tiếp

Có thể gọi statement không qua interface:

```java
List<ProductSummary> products = session.selectList(
    "com.example.product.ProductMapper.findByStatus",
    "ACTIVE"
);
```

Ví dụ này minh họa lời gọi trực tiếp dùng một giá trị chuỗi làm tham số. Với statement đang thiết kế theo tham số có tên, có thể truyền Map để thể hiện tên đó rõ ràng:

```java
java.util.Map<String, Object> parameters =
    java.util.Map.of("status", "ACTIVE");

List<ProductSummary> products = session.selectList(
    "com.example.product.ProductMapper.findByStatus",
    parameters
);
```

Kiểu generic ở biến nhận không thay đổi cấu hình `resultType` hoặc `resultMap` của statement. Nếu statement tạo Map cho mỗi dòng, việc khai báo biến là `List<ProductSummary>` không làm chúng tự chuyển thành DTO.

Mapper interface có generic cụ thể giúp đặt hợp đồng gần nơi sử dụng. Khi gọi bằng chuỗi statement id, người viết cần giữ sự nhất quán giữa tên statement, tham số và kiểu phần tử một cách cẩn thận hơn.

## 12. Kiểm chứng kiểu phần tử và dữ liệu

Đây là hướng dẫn kiểm thử cho ứng dụng học tập. Một kiểm thử tích hợp cần chuẩn bị dữ liệu, gọi Mapper thật và kiểm tra phần tử được tạo từ kết quả JDBC.

Một ca cơ bản:

```java
List<ProductSummary> products = mapper.findByStatus("ACTIVE");

assertEquals(2, products.size());

ProductSummary first = products.get(0);
assertEquals(Long.valueOf(10L), first.getId());
assertEquals("KB-001", first.getSku());
assertEquals("Bàn phím", first.getName());
assertNotNull(first.getPrice());
assertEquals(
    0,
    new java.math.BigDecimal("450000.00").compareTo(first.getPrice())
);
```

Ví dụ giả định dữ liệu đã được nạp và `ORDER BY id` làm thứ tự rõ ràng. Các hàm assert thuộc framework kiểm thử đang dùng.

Nếu đang chẩn đoán một cấu hình bị lệch kiểu, có thể quan sát phần tử mà chưa ép về DTO:

```java
List<?> products = mapper.findByStatus("ACTIVE");

assertFalse(products.isEmpty());
assertInstanceOf(ProductSummary.class, products.get(0));
```

Kiểm tra kiểu là một bước chẩn đoán; kiểm tra đúng trường dữ liệu vẫn cần thiết. Một đối tượng đúng lớp nhưng `name` chưa được ánh xạ không đáp ứng hợp đồng của truy vấn.

Các ca cần có theo phạm vi sử dụng:

- Không có dòng phù hợp: collection rỗng.
- Có một dòng: một phần tử với đủ dữ liệu mong đợi.
- Có nhiều dòng: đúng số phần tử và đúng thứ tự nếu truy vấn công bố thứ tự.
- Nhãn cột khác thuộc tính: kiểm tra alias hoặc `resultMap` đã nối đúng.
- Giá trị có thể `NULL`: chọn kiểu Java và kỳ vọng phù hợp.
- Với Set hoặc Map ngoài cùng: kiểm tra tính duy nhất và hành vi khi có khóa/phần tử trùng theo hợp đồng đã chọn.

Không chỉ assert danh sách khác `null`. Điều đó chưa xác nhận kiểu phần tử, số lượng hay chất lượng ánh xạ.

## 13. Bài tập thực hành

### Bài tập 1: sửa kiểu cấu hình

Cho Mapper:

```java
List<ProductSummary> findAll();
```

và XML:

```xml
<select id="findAll" resultType="java.util.ArrayList">
    SELECT id, sku, product_name, price
    FROM product
</select>
```

Hãy:

1. Chỉ ra tầng kiểu nào đã bị khai báo nhầm.
2. Viết lại bằng `resultType` đúng và alias phù hợp.
3. Viết một phương án khác dùng `resultMap`.

### Bài tập 2: đổi hình dạng phần tử

Cùng bảng `product`, hãy viết riêng ba phương thức và statement:

1. `List<Long>` chỉ trả id.
2. `List<ProductSummary>` trả dữ liệu danh sách sản phẩm.
3. `List<Map<String, Object>>` trả từng dòng dạng Map.

Giải thích vì sao `resultType` của ba truy vấn không giống nhau dù tất cả đều trả nhiều dòng.

### Bài tập 3: phân biệt Map ngoài và Map phần tử

So sánh:

```java
List<Map<String, Object>> findRows();
```

và:

```java
@MapKey("id")
Map<Long, ProductSummary> findByIdAsMap();
```

Chỉ rõ collection/map ngoài cùng, kiểu của một kết quả được ánh xạ và cách phía gọi lấy một sản phẩm ở mỗi phương án.

### Bài tập 4: collection lồng nhau

Một phương thức trả `List<DepartmentView>`, mỗi `DepartmentView` có `List<EmployeeView> employees`. Hãy xác định:

1. `type` của resultMap ngoài cùng.
2. `property` của `<collection>`.
3. `ofType` của phần tử bên trong.
4. Vì sao không dùng `java.util.List` làm `type` của resultMap ngoài cùng.

## 14. Ghi nhớ

Khi phương thức trả `List<T>` hoặc collection tương tự, hãy xác định rõ **T là gì**. Trong ánh xạ kết quả thông thường, `resultType` hoặc `resultMap.type` mô tả đối tượng phần tử; collection bao ngoài thuộc về cách phương thức nhận tập kết quả.

Giữ chữ ký Mapper, SQL, nhãn cột và cấu hình ánh xạ thống nhất. Generic Java giúp công bố hợp đồng, còn kiểm thử qua Mapper xác nhận những phần tử thực tế có đúng kiểu và đúng dữ liệu như hợp đồng đó hay không.