# Khai báo constructor, idArg và arg trong resultMap

## 1. Mục tiêu và tình huống sử dụng

Một màn hình danh mục cần đọc sản phẩm gồm mã định danh, SKU, đơn giá và số lượng tồn. Đối tượng Java phục vụ màn hình chỉ cần được tạo từ dữ liệu truy vấn rồi chuyển lên tầng dịch vụ; ứng dụng không cần thay đổi từng thuộc tính sau đó. Ta có thể biểu diễn kết quả này bằng một lớp có field `final`, constructor nhận đủ dữ liệu và chỉ cung cấp getter.

Trong MyBatis, phần `<constructor>` của `resultMap` mô tả cách đưa dữ liệu từ hàng kết quả vào constructor Java. Bên trong, `<idArg>` khai báo đối số nhận diện và `<arg>` khai báo những đối số còn lại. Cả hai đều truyền giá trị vào constructor khi đối tượng được tạo. Cấu trúc này được mô tả trong [tài liệu Result Maps của MyBatis](https://mybatis.org/mybatis-3/sqlmap-xml.html#Result_Maps).

Sau bài học, bạn có thể:

- Viết `resultMap` có `constructor`, `idArg` và `arg` cho một lớp bất biến đơn giản.
- Ghép đúng nhãn cột SQL, kiểu Java và vị trí đối số.
- Phân biệt định danh của `resultMap`, đối số nhận diện và tham số đầu vào của Mapper.
- Nhận ra những lỗi cấu hình dễ gặp trước khi mở rộng sang ánh xạ quan hệ.

## 2. Ba thành phần phối hợp như thế nào

Xét constructor sau:

```java
public ProductSnapshot(Long id, String sku,
                       BigDecimal unitPrice, Integer stock) {
    // Gán dữ liệu và kiểm tra điều kiện hợp lệ.
}
```

Hợp đồng ánh xạ cần trả lời bốn câu hỏi: tạo lớp nào, gọi constructor có chữ ký nào, lấy giá trị từ cột nào và chuyển mỗi giá trị sang kiểu Java nào.

```xml
<resultMap id="productSnapshotMap"
           type="com.example.catalog.ProductSnapshot"
           autoMapping="false">
  <constructor>
    <idArg column="product_id" javaType="java.lang.Long"/>
    <arg column="sku" javaType="java.lang.String"/>
    <arg column="unit_price" javaType="java.math.BigDecimal"/>
    <arg column="stock_quantity" javaType="java.lang.Integer"/>
  </constructor>
</resultMap>
```

Trong ví dụ tự xây dựng này, quan hệ giữa các thành phần là:

| Khai báo | Ý nghĩa trong ví dụ |
| --- | --- |
| `resultMap.id="productSnapshotMap"` | Tên cấu hình để câu `select` tham chiếu |
| `resultMap.type` | Lớp của từng phần tử kết quả |
| `constructor` | Danh sách đối số dùng khi tạo đối tượng |
| `idArg column="product_id"` | Giá trị `id` truyền vào constructor, đồng thời được đánh dấu nhận diện |
| `arg column="sku"` | Giá trị SKU truyền vào constructor |
| `javaType="java.math.BigDecimal"` | Kiểu Java của đối số đơn giá |

`productSnapshotMap` là tên một cấu hình; `product_id` là nhãn cột trong `ResultSet`; `id` là tham số Java trong constructor. Ba tên này thuộc ba vai trò khác nhau, vì vậy không có yêu cầu chúng phải giống nhau.

Khi không dùng thuộc tính `name`, hãy giữ danh sách khai báo theo thứ tự constructor. Với cấu hình trên, có thể hình dung lời gọi tạo đối tượng như sau:

```java
new ProductSnapshot(
    /* product_id */ 101L,
    /* sku */ "KB-01",
    /* unit_price */ new BigDecimal("450000.00"),
    /* stock_quantity */ 12
);
```

Đây là cách diễn giải ví dụ để hiểu dữ liệu đi đâu; MyBatis thực hiện việc đọc và tạo đối tượng thông qua hạ tầng ánh xạ của framework.

## 3. Ví dụ hoàn chỉnh: đọc một mô hình sản phẩm bất biến

### 3.1. Lớp kết quả

```java
package com.example.catalog;

import java.math.BigDecimal;
import java.util.Objects;

public final class ProductSnapshot {
    private final Long id;
    private final String sku;
    private final BigDecimal unitPrice;
    private final Integer stock;

    public ProductSnapshot(Long id, String sku,
                           BigDecimal unitPrice, Integer stock) {
        this.id = Objects.requireNonNull(id, "id");
        this.sku = Objects.requireNonNull(sku, "sku");
        this.unitPrice = Objects.requireNonNull(unitPrice, "unitPrice");
        if (unitPrice.signum() < 0) {
            throw new IllegalArgumentException("unitPrice must be non-negative");
        }
        if (stock != null && stock < 0) {
            throw new IllegalArgumentException("stock must be non-negative");
        }
        this.stock = stock;
    }

    public Long getId() {
        return id;
    }

    public String getSku() {
        return sku;
    }

    public BigDecimal getUnitPrice() {
        return unitPrice;
    }

    public Integer getStock() {
        return stock;
    }
}
```

Các kiểu giá trị sử dụng ở đây là bất biến. Vì thế, lớp không cần sao chép phòng vệ cho các field này. Nếu thay chúng bằng danh sách hoặc một kiểu dữ liệu có thể sửa nội dung, chỉ đặt field `final` chưa đủ để bảo vệ toàn bộ trạng thái.

Constructor đặt ra quy ước riêng của ví dụ: `id`, `sku`, `unitPrice` bắt buộc có giá trị; `stock` có thể vắng mặt và khi có phải không âm. Việc đặt điều kiện này trong constructor giúp đối tượng đã tạo luôn tuân thủ quy ước của mô hình. Cần bảo đảm dữ liệu truy vấn đáp ứng quy ước, kể cả khi đọc dữ liệu cũ hoặc thực hiện `LEFT JOIN`.

### 3.2. Bảng và dữ liệu minh họa

```sql
CREATE TABLE catalog_product (
    product_id BIGINT PRIMARY KEY,
    sku VARCHAR(40) NOT NULL,
    unit_price DECIMAL(14, 2) NOT NULL,
    stock_quantity INTEGER
);

INSERT INTO catalog_product (
    product_id, sku, unit_price, stock_quantity
) VALUES (
    101, 'KB-01', 450000.00, 12
);
```

Đây là dữ liệu nhỏ để theo dõi ánh xạ. Khi áp dụng trên hệ quản trị thực tế, hãy dùng DDL và kiểu dữ liệu đã thống nhất trong dự án, đặc biệt với độ chính xác tiền tệ và cơ chế sinh khóa.

### 3.3. Mapper Java

```java
package com.example.catalog;

import org.apache.ibatis.annotations.Param;

public interface ProductMapper {
    ProductSnapshot findById(@Param("id") long id);
}
```

Tham số `id` của phương thức này dùng để tìm hàng dữ liệu. Nó độc lập với đối số `id` của `ProductSnapshot`: một giá trị đi vào SQL, giá trị kia đi từ kết quả SQL vào đối tượng.

### 3.4. Mapper XML

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">

<mapper namespace="com.example.catalog.ProductMapper">

  <resultMap id="productSnapshotMap"
             type="com.example.catalog.ProductSnapshot"
             autoMapping="false">
    <constructor>
      <idArg column="product_id" javaType="java.lang.Long"/>
      <arg column="sku" javaType="java.lang.String"/>
      <arg column="unit_price" javaType="java.math.BigDecimal"/>
      <arg column="stock_quantity" javaType="java.lang.Integer"/>
    </constructor>
  </resultMap>

  <select id="findById" resultMap="productSnapshotMap">
    SELECT product_id, sku, unit_price, stock_quantity
    FROM catalog_product
    WHERE product_id = #{id}
  </select>

</mapper>
```

Giả sử tài nguyên XML đã được đăng ký trong cấu hình MyBatis, lời gọi sau đọc một sản phẩm:

```java
ProductSnapshot product = mapper.findById(101L);
if (product != null) {
    System.out.println(product.getSku());       // KB-01
    System.out.println(product.getUnitPrice()); // 450000.00
    System.out.println(product.getStock());     // 12
}
```

Phần `if` xử lý trường hợp truy vấn không có hàng. Đó là tình huống khác với một hàng tồn tại nhưng một cột của hàng mang SQL `NULL`.

`autoMapping="false"` thể hiện lựa chọn của ví dụ: toàn bộ dữ liệu cần thiết để dựng `ProductSnapshot` được khai báo ngay trong `constructor`. Khi bổ sung cột vào SQL, người đọc vẫn có thể nhìn cấu hình để xác định những giá trị tham gia tạo đối tượng.

## 4. column và javaType phải đối chiếu với hai đầu khác nhau

`column` được đối chiếu với nhãn cột kết quả; `javaType` được đối chiếu với kiểu đối số Java. Hãy đọc mỗi dòng XML theo hai đầu này thay vì suy từ tên field.

Ví dụ SQL đổi tên cột:

```sql
SELECT product_id AS product_key,
       sku,
       unit_price,
       stock_quantity
FROM catalog_product
WHERE product_id = #{id}
```

Khi đó đối số đầu đổi thành:

```xml
<idArg column="product_key" javaType="java.lang.Long"/>
```

Constructor vẫn nhận `Long id`. Không cần đổi tên tham số thành `productKey` chỉ vì nhãn SQL là `product_key`.

Trong bài này dùng tên lớp đầy đủ để làm rõ chữ ký. Khi dùng alias, cần nhớ MyBatis phân biệt alias cho wrapper và primitive: `int` đại diện `Integer`, còn `_int` đại diện primitive `int`; tương tự `long` và `_long`. Danh sách alias được nêu trong [tài liệu cấu hình MyBatis](https://mybatis.org/mybatis-3/configuration.html#typeAliases).

Với constructor `ProductSnapshot(Long, String, BigDecimal, Integer)`, bốn kiểu được khai báo phải phù hợp với đúng chữ ký đó. Không thay `java.lang.Long` bằng `_long` chỉ vì cột cơ sở dữ liệu là `BIGINT`. Kiểu SQL và kiểu tham số constructor thuộc hai lớp hợp đồng khác nhau.

## 5. idArg có thêm ý nghĩa nhận diện

Trong mô hình sản phẩm, `product_id` là lựa chọn phù hợp cho `idArg` vì một giá trị định danh một sản phẩm. Dấu nhận diện này đặc biệt đáng chú ý khi sau này ánh xạ nhiều hàng JOIN thành cấu trúc đối tượng lồng nhau. MyBatis có cơ chế tạo khóa nhận diện hàng từ mapping; có thể xem phần `createRowKey` trong [mã nguồn DefaultResultSetHandler](https://mybatis.org/mybatis-3/xref/org/apache/ibatis/executor/resultset/DefaultResultSetHandler.html).

Khi lựa chọn cột nhận diện, hãy xuất phát từ đối tượng mà `resultMap` đang mô tả. Chẳng hạn, đối tượng tồn kho tại một kho có thể cần cả mã kho và mã sản phẩm:

```java
public StockSnapshot(Long warehouseId, Long productId, Integer quantity) {
    // ...
}
```

```xml
<constructor>
  <idArg column="warehouse_id" javaType="java.lang.Long"/>
  <idArg column="product_id" javaType="java.lang.Long"/>
  <arg column="quantity" javaType="java.lang.Integer"/>
</constructor>
```

Ở đây cả hai thành phần định danh đều được đưa vào constructor trước `quantity`, đúng thứ tự chữ ký minh họa. Nếu chỉ dùng mã sản phẩm để nhận diện tồn kho, dữ liệu của hai kho sẽ mất một phần thông tin nhận diện cần thiết khi ghép cấu trúc kết quả phức tạp.

Việc đặt `idArg` không tự tạo ràng buộc `PRIMARY KEY` trong cơ sở dữ liệu, không sinh khóa mới, không tạo phương thức `equals`/`hashCode` và không thay cho điều kiện kiểm tra đầu vào trong constructor. Cũng không nên xem nó như một cam kết rằng mọi truy vấn sẽ tự loại các hàng trùng nhau. Khi SQL trả nhiều hàng cho phương thức mong đợi một kết quả, cần kiểm tra lại truy vấn và hợp đồng trả về.

## 6. name giúp mô tả đối số bằng tên

Với constructor nhiều đối số, có thể khai báo tên để giảm phụ thuộc vào thứ tự XML. Cách dùng này cần tên tham số mà MyBatis nhận biết được: chẳng hạn đặt `@Param` trực tiếp trên các tham số constructor. Một lựa chọn khác là giữ tên khi biên dịch bằng `-parameters` và bật `useActualParamName`. Cơ chế này được mô tả ở [mục constructor trong tài liệu Mapper XML](https://mybatis.org/mybatis-3/sqlmap-xml.html#constructor).

Ví dụ một constructor có tên tường minh:

```java
public ProductSnapshot(
        @org.apache.ibatis.annotations.Param("id") Long id,
        @org.apache.ibatis.annotations.Param("sku") String sku,
        @org.apache.ibatis.annotations.Param("unitPrice") BigDecimal unitPrice,
        @org.apache.ibatis.annotations.Param("stock") Integer stock) {
    // Giữ các phép gán và kiểm tra như ví dụ chính.
}
```

XML tương ứng có thể đổi vị trí hai `arg` sau đây:

```xml
<constructor>
  <idArg name="id" column="product_id" javaType="java.lang.Long"/>
  <arg name="stock" column="stock_quantity" javaType="java.lang.Integer"/>
  <arg name="sku" column="sku" javaType="java.lang.String"/>
  <arg name="unitPrice" column="unit_price" javaType="java.math.BigDecimal"/>
</constructor>
```

`name="stock"` chỉ tham số constructor; `column="stock_quantity"` chỉ nguồn dữ liệu SQL. Đặt `@Param("id")` trên phương thức `ProductMapper.findById` không cung cấp tên cho constructor của lớp kết quả. Nếu chọn chiến lược tên tường minh, cần thực hiện ở đúng constructor và khai báo nhất quán cho tất cả đối số.

## 7. NULL và quy tắc của mô hình Java

Ví dụ dùng `Integer stock` để biểu diễn khả năng không biết số lượng tồn. Khi hàng có `stock_quantity = NULL`, ứng dụng cần giữ và xử lý ý nghĩa vắng mặt đã chọn, thay vì ngầm coi đó là số không.

```java
Integer stock = product.getStock();
String stockLabel = stock == null ? "Chưa xác định" : stock.toString();
```

Nếu mô hình bắt buộc số lượng tồn luôn xác định, hãy thống nhất điều kiện này ở dữ liệu, SQL và constructor. Chẳng hạn có thể đặt cột `NOT NULL` sau khi xử lý dữ liệu cũ; hoặc truy vấn tạo giá trị thay thế nếu đó đúng là quy tắc nghiệp vụ. Tự đưa `COALESCE(stock_quantity, 0)` vào SQL chỉ để tránh lỗi có thể thay đổi ý nghĩa dữ liệu.

Tương tự, constructor của ví dụ từ chối `unitPrice = null` và giá âm. Khi việc khởi tạo thất bại, hãy xem cả dữ liệu nguồn và điều kiện của mô hình, không chỉ sửa XML đến khi hết ngoại lệ. Có thể dữ liệu thật đang vi phạm điều kiện mà ứng dụng cần làm rõ.

## 8. Những lỗi thường gặp

| Biểu hiện | Điểm cần đối chiếu |
| --- | --- |
| Không tìm được constructor phù hợp | Số đối số, thứ tự và kiểu Java của constructor so với XML |
| Hai giá trị chuỗi bị đặt nhầm vị trí | Thứ tự các `arg`, nhất là khi chúng cùng `javaType` |
| Không đọc được cột | Nhãn cột cuối cùng trong câu SELECT, bao gồm alias |
| Constructor báo dữ liệu không hợp lệ | Giá trị SQL thực tế và điều kiện trong constructor |
| Thay đổi tham số Mapper nhưng kết quả vẫn lỗi | Tách phần binding đầu vào `#{...}` khỏi mapping đầu ra |
| XML có `resultType` và `resultMap` cùng lúc | Chọn `resultMap` cho câu SELECT dùng cấu hình tường minh này |

Một lỗi dễ bỏ sót là đổi constructor từ `(Long id, String sku, String name)` thành `(Long id, String name, String sku)` nhưng giữ nguyên XML ánh xạ theo vị trí. Kiểu Java của hai đối số sau vẫn giống nhau nên kết quả có thể được tạo thành công với dữ liệu đặt sai chỗ. Vì vậy, việc quan sát một đối tượng tồn tại chưa đủ; cần đối chiếu từng giá trị với cột đã chọn.

## 9. Tự thực hành

Với ví dụ `ProductSnapshot`, hãy thực hiện lần lượt các thay đổi sau trong môi trường học tập:

1. Đổi alias SQL của `product_id` thành `product_key`, rồi cập nhật riêng `column` tương ứng.
2. Thêm trường `String displayName` vào constructor và thêm cột `display_name` vào dữ liệu truy vấn; xác định chính xác vị trí `arg` mới.
3. Chuyển sang cấu hình có `name`, dùng tên constructor tường minh và đổi thứ tự các `arg` trong XML.
4. Tạo một hàng có `stock_quantity = NULL`, rồi giải thích vì sao mô hình hiện tại có thể biểu diễn nó.
5. Thiết kế khóa nhận diện cho `StockSnapshot` khi một sản phẩm tồn tại ở nhiều kho.

Tiêu chí quan sát là từng giá trị kết quả phải đi vào đúng đối số, đối tượng tuân thủ điều kiện của constructor và ánh xạ vẫn dễ đối chiếu khi SQL thay đổi. Các ví dụ trong bài phục vụ việc học cách khai báo; việc kiểm chứng với driver, cấu hình và dữ liệu cụ thể cần được thực hiện trong ứng dụng sử dụng chúng.
