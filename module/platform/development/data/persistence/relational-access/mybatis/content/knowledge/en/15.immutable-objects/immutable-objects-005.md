# Ánh xạ Java record và kiểm chứng constructor được lựa chọn

## 1. Record là một hợp đồng dữ liệu đầu ra

Một truy vấn đọc danh mục sản phẩm có thể trả về một mô hình nhỏ gồm mã định danh, SKU và đơn giá. Java record biểu diễn mô hình này ngắn gọn:

```java
package com.example.catalog;

import java.math.BigDecimal;

public record ProductRow(Long id, String sku, BigDecimal unitPrice) {
}
```

Record có constructor chuẩn, gọi là *canonical constructor*, tương ứng với danh sách component trong phần khai báo. Với ví dụ trên, chữ ký là `ProductRow(Long, String, BigDecimal)`. Accessor là `id()`, `sku()`, `unitPrice()`. Các đặc điểm này được mô tả trong [hướng dẫn Record Classes của Oracle](https://docs.oracle.com/en/java/javase/21/language/records.html).

Record phù hợp với kết quả đọc có cấu trúc rõ ràng. Khi đưa vào MyBatis, cần xác định cách tạo record từ một hàng kết quả và kiểm chứng từng giá trị truyền vào đúng component. Tên `record` trong Java không tự mô tả nhãn cột SQL, kiểu chuyển đổi JDBC hoặc quy tắc chọn một constructor bổ sung.

Bài học sử dụng Java 17 trở lên và API MyBatis 3. Khi áp dụng trong dự án, cần kiểm tra phiên bản MyBatis thực sự được nạp lúc chạy, bao gồm phiên bản do Spring Boot Starter quản lý. Các ví dụ dưới đây tập trung vào kết quả đọc một hàng, không cấu hình toàn bộ ứng dụng hoặc cơ sở dữ liệu.

## 2. Bắt đầu với constructor mapping tường minh

Để dễ đối chiếu, hãy khai báo đủ đối số canonical constructor trong `resultMap`:

```xml
<resultMap id="productRowMap"
           type="com.example.catalog.ProductRow"
           autoMapping="false">
  <constructor>
    <idArg column="product_id" javaType="java.lang.Long"/>
    <arg column="sku" javaType="java.lang.String"/>
    <arg column="unit_price" javaType="java.math.BigDecimal"/>
  </constructor>
</resultMap>
```

Các phần tử theo thứ tự `Long`, `String`, `BigDecimal` khớp chữ ký canonical constructor. `column` chỉ nhãn trong kết quả SQL. Cấu hình constructor mapping được MyBatis mô tả tại [mục constructor của Mapper XML](https://mybatis.org/mybatis-3/sqlmap-xml.html#constructor).

| Kết quả SQL | Kiểu đối số | Component của ví dụ |
| --- | --- | --- |
| `product_id` | `java.lang.Long` | `id` |
| `sku` | `java.lang.String` | `sku` |
| `unit_price` | `java.math.BigDecimal` | `unitPrice` |

Mapper Java:

```java
package com.example.catalog;

import org.apache.ibatis.annotations.Param;

public interface ProductMapper {
    ProductRow findById(@Param("id") long id);
}
```

Mapper XML hoàn chỉnh:

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">

<mapper namespace="com.example.catalog.ProductMapper">
  <resultMap id="productRowMap"
             type="com.example.catalog.ProductRow"
             autoMapping="false">
    <constructor>
      <idArg column="product_id" javaType="java.lang.Long"/>
      <arg column="sku" javaType="java.lang.String"/>
      <arg column="unit_price" javaType="java.math.BigDecimal"/>
    </constructor>
  </resultMap>

  <select id="findById" resultMap="productRowMap" useCache="false">
    SELECT product_id, sku, unit_price
    FROM catalog_product
    WHERE product_id = #{id}
  </select>
</mapper>
```

Trong ví dụ này, `autoMapping="false"` giữ hợp đồng kết quả ở đúng ba khai báo trong constructor. `useCache="false"` giúp lần đọc phục vụ quan sát không lấy kết quả từ cache cấp hai; khi quan sát cần mở phiên mới để tránh kết quả đã có trong cache cục bộ của phiên.

Việc chọn SQL vẫn thuộc trách nhiệm ứng dụng. Nếu chỉ cần ba giá trị, câu SELECT nên thể hiện rõ ba cột để người đọc có thể đối chiếu với kiểu đầu ra.

## 3. Compact constructor vẫn là canonical constructor

Record có thể kiểm tra dữ liệu trước khi hoàn tất khởi tạo:

```java
package com.example.catalog;

import java.math.BigDecimal;
import java.util.Objects;

public record ProductRow(Long id, String sku, BigDecimal unitPrice) {
    public ProductRow {
        Objects.requireNonNull(id, "id");
        Objects.requireNonNull(sku, "sku");
        Objects.requireNonNull(unitPrice, "unitPrice");
        if (unitPrice.signum() < 0) {
            throw new IllegalArgumentException("unitPrice must be non-negative");
        }
    }
}
```

Khối `public ProductRow { ... }` là cú pháp compact của canonical constructor. Nó vẫn nhận ba tham số theo danh sách component. Trong cú pháp này, trình biên dịch thực hiện phép gán vào các field sau phần thân; không thêm những dòng `this.id = id` như khi viết constructor chuẩn đầy đủ. [Oracle mô tả compact constructor và phép gán component](https://docs.oracle.com/en/java/javase/21/language/records.html).

Với mô hình trên, truy vấn phải cung cấp giá trị hợp lệ cho cả ba component. Nếu hàng dữ liệu có `unit_price = NULL`, việc khởi tạo có thể thất bại theo chính điều kiện của mô hình. Cần phân biệt tình huống này với việc không có hàng nào khớp `WHERE`, khi phương thức tìm một kết quả có thể trả `null`.

Quyết định từ chối giá trị `null` là lựa chọn của ví dụ. Một mô hình khác có thể cho phép vắng mặt ở một số component bằng wrapper hoặc kiểu tham chiếu phù hợp. Trước khi dùng primitive như `long`, hãy xác định rõ cột nguồn có thể mang SQL `NULL` hay không, kể cả khi cột đến từ một nhánh `LEFT JOIN`.

## 4. Khi record có constructor bổ sung

Giả sử cùng record cung cấp một constructor tiện lợi cho mã Java gọi trực tiếp:

```java
package com.example.catalog;

import java.math.BigDecimal;
import java.util.Objects;

public record ProductRow(Long id, String sku, BigDecimal unitPrice) {
    public ProductRow {
        Objects.requireNonNull(id, "id");
        Objects.requireNonNull(sku, "sku");
        Objects.requireNonNull(unitPrice, "unitPrice");
        if (unitPrice.signum() < 0) {
            throw new IllegalArgumentException("unitPrice must be non-negative");
        }
    }

    public ProductRow(Long id, String sku) {
        this(id, sku, new BigDecimal("0.00"));
    }
}
```

Lúc này lớp có hai chữ ký:

```text
ProductRow(Long, String, BigDecimal)  // canonical
ProductRow(Long, String)              // bổ sung
```

Hai đường gọi mang ý nghĩa khác nhau. Lời gọi ba đối số giữ đơn giá người gọi cung cấp. Lời gọi hai đối số tạo một giá trị mặc định theo quy ước của constructor tiện lợi. Trong ứng dụng thực tế, chỉ nên cung cấp giá trị mặc định này khi mô hình nghiệp vụ cho phép.

`resultMap` ở phần trước vẫn khai báo ba đối số với kiểu cụ thể, vì vậy mô tả chữ ký ba tham số. Khi thay mô hình hoặc thay truy vấn, hãy xem lại chính hợp đồng này. Không nên dựa vào giả định rằng framework luôn chọn canonical constructor chỉ vì lớp đích là record.

MyBatis có đường xử lý riêng cho constructor mapping tường minh và constructor tự động; mã nguồn `createResultObject` thể hiện việc đọc constructor mappings trước khi đi sang đường tự động khi không có mappings. Có thể đối chiếu tại [DefaultResultSetHandler](https://mybatis.org/mybatis-3/xref/org/apache/ibatis/executor/resultset/DefaultResultSetHandler.html).

## 5. Kiểm chứng bằng dữ liệu phân biệt được hai đường khởi tạo

Một hàng với giá bằng không không giúp phân biệt constructor hai đối số với constructor ba đối số trong ví dụ trên. Hãy dùng dữ liệu có giá khác không:

```sql
CREATE TABLE catalog_product (
    product_id BIGINT PRIMARY KEY,
    sku VARCHAR(40) NOT NULL,
    unit_price DECIMAL(14, 2) NOT NULL
);

INSERT INTO catalog_product (product_id, sku, unit_price)
VALUES (701, 'REC-701', 125000.50);
```

Sau khi đã tạo `SqlSessionFactory`, đăng ký Mapper/XML và chuẩn bị dữ liệu trong cơ sở dữ liệu học tập, có thể dùng một phép kiểm chứng nhỏ:

```java
import java.math.BigDecimal;
import org.apache.ibatis.session.SqlSession;
import org.apache.ibatis.session.SqlSessionFactory;

public final class RecordMappingProbe {
    private RecordMappingProbe() {
    }

    public static void verify(SqlSessionFactory factory) {
        try (SqlSession session = factory.openSession()) {
            ProductRow row = session.getMapper(ProductMapper.class)
                    .findById(701L);

            if (row == null) {
                throw new AssertionError("Expected row 701");
            }
            if (!Long.valueOf(701L).equals(row.id())) {
                throw new AssertionError("Wrong id: " + row.id());
            }
            if (!"REC-701".equals(row.sku())) {
                throw new AssertionError("Wrong sku: " + row.sku());
            }
            BigDecimal expected = new BigDecimal("125000.50");
            if (expected.compareTo(row.unitPrice()) != 0) {
                throw new AssertionError("Wrong price: " + row.unitPrice());
            }
        }
    }
}
```

Trong đoạn mã trên, `ProductRow` và `ProductMapper` được đặt cùng package với lớp quan sát hoặc được import từ package `com.example.catalog`. Đoạn mã giả định `factory` dùng chính cơ sở dữ liệu chứa hàng `701`; nó không tự tạo schema, kết nối hay đăng ký tài nguyên.

So sánh `BigDecimal` bằng `compareTo` ở đây kiểm tra giá trị số. Nếu nghiệp vụ yêu cầu cả scale, hãy thêm điều kiện riêng cho scale thay vì ngầm xem mọi dạng biểu diễn đều tương đương.

Phép kiểm chứng này cho bằng chứng rằng dữ liệu SQL đã đi vào đầy đủ ba component và giá thực không bị thay bằng mặc định của constructor hai đối số. Nó chưa phải bằng chứng tổng quát cho mọi truy vấn hoặc mọi phiên bản cấu hình. Nên bổ sung các hàng có dữ liệu khác biệt rõ, cột có thể null và trường hợp không có hàng phù hợp với phạm vi truy vấn thực tế.

## 6. Quan sát constructor tại thời điểm chạy

Khi cần biết đường gọi chính xác, debugger giúp quan sát trực tiếp:

1. Đặt breakpoint ở compact/canonical constructor và ở constructor bổ sung.
2. Mở một `SqlSession` mới rồi thực hiện duy nhất truy vấn cần quan sát.
3. Tại breakpoint canonical, xem ba tham số và call stack.
4. Kiểm tra constructor bổ sung có được gọi hay không.

Constructor bổ sung của record phải chuyển tiếp sang constructor khác. Vì vậy chỉ thấy breakpoint canonical được chạm chưa đủ để khẳng định canonical là điểm vào mà MyBatis chọn. Cần xem call stack: nếu đường gọi đi qua constructor hai tham số, canonical vẫn chạy sau phép `this(...)`.

Với constructor mapping tường minh, có thể đặt thêm breakpoint tại `DefaultResultSetHandler.createParameterizedResultObject` trong đúng source tương ứng dependency đang dùng. Quan sát `constructorArgTypes` và `constructorArgs` ngay trước lời gọi ObjectFactory. Với ví dụ chính, danh sách mong đợi là:

```text
constructorArgTypes:
  java.lang.Long
  java.lang.String
  java.math.BigDecimal

constructorArgs:
  701
  REC-701
  125000.50
```

Đây là kỹ thuật chẩn đoán trên môi trường phát triển. Tên method nội bộ và chi tiết triển khai cần đối chiếu source đúng phiên bản; không dùng chúng làm hợp đồng API của ứng dụng.

Phản chiếu Java như `ProductRow.class.getDeclaredConstructors()` chỉ cho biết các constructor tồn tại. Thứ tự trong mảng phản chiếu không nên được xem là thứ tự ưu tiên của ánh xạ. Muốn biết constructor đã được dùng cần quan sát lần tạo đối tượng thực tế hoặc bằng chứng từ hành vi đủ phân biệt.

## 7. Nếu chọn constructor auto mapping

Một câu SELECT dùng `resultType` có thể để MyBatis suy cách tạo kết quả khi không cung cấp constructor mapping. Với record có nhiều constructor, `@AutomapConstructor` cho phép chỉ định một constructor cho đường ánh xạ tự động. Annotation này thuộc đường auto mapping; nó không thay thế `column`/`javaType` đã viết trong `<constructor>`.

Ví dụ sau minh họa riêng lựa chọn auto mapping:

```java
package com.example.catalog;

import java.math.BigDecimal;
import org.apache.ibatis.annotations.AutomapConstructor;

public record ProductAutoRow(Long id, String sku, BigDecimal unitPrice) {
    @AutomapConstructor
    public ProductAutoRow {
    }

    public ProductAutoRow(Long id, String sku) {
        this(id, sku, new BigDecimal("0.00"));
    }
}
```

Nếu dùng auto mapping theo tên đối số, cấu hình tương ứng là:

```xml
<settings>
  <setting name="argNameBasedConstructorAutoMapping" value="true"/>
</settings>
```

```xml
<select id="findAutoById"
        resultType="com.example.catalog.ProductAutoRow"
        useCache="false">
  SELECT product_id AS id,
         sku,
         unit_price AS unitPrice
  FROM catalog_product
  WHERE product_id = #{id}
</select>
```

Để sử dụng ví dụ này cần khai báo thêm phương thức Mapper trả `ProductAutoRow` với tên `findAutoById` và tham số `@Param("id")`. SQL chủ động đặt alias theo tên component. Thiết lập `argNameBasedConstructorAutoMapping` được giới thiệu từ MyBatis 3.5.10 và mặc định là `false`, theo [tài liệu settings](https://mybatis.org/mybatis-3/configuration.html#settings). Dự án dùng phiên bản cũ hơn cần chọn cơ chế phù hợp với phiên bản đó.

Khi giữ auto mapping theo thứ tự cột, việc đổi vị trí các cột SELECT có thể làm thay đổi đối số nhận dữ liệu. Do đó, hãy xác định rõ đang dùng ánh xạ theo vị trí, ánh xạ tự động theo tên hay `<constructor>` tường minh trước khi sửa truy vấn. Chỉ bật `mapUnderscoreToCamelCase` không có nghĩa mọi cơ chế constructor mapping đều chuyển sang ghép theo tên.

## 8. Những dấu hiệu cần kiểm tra

| Dấu hiệu | Hướng kiểm tra |
| --- | --- |
| Lỗi tạo record | Chữ ký constructor, số cột, kiểu Java và TypeHandler |
| Có object nhưng giá trị sai | Đối chiếu từng component với dữ liệu gốc, đặc biệt các cột cùng kiểu |
| Giá trở thành mặc định | Quan sát constructor bổ sung và cấu hình thực sự được dùng |
| Canonical breakpoint chạy nhưng vẫn nghi ngờ | Xem call stack và breakpoint constructor chuyển tiếp |
| Đổi thứ tự SELECT làm sai dữ liệu | Kiểm tra constructor auto mapping theo vị trí |
| Truy vấn không chạm breakpoint | Kiểm tra cache, nhánh thực thi và Mapper/query đang gọi |
| Getter kiểu `getSku()` không tồn tại | Dùng accessor record `sku()` trong mã Java |

Record chỉ bảo đảm component field không được gán lại sau khởi tạo. Nếu component là một `List` có thể sửa, cần quyết định sao chép và kiểm soát dữ liệu lồng bên trong ở mô hình. Ví dụ bài này dùng `Long`, `String`, `BigDecimal` để giữ phần quan sát constructor đơn giản.

## 9. Tự thực hành

Hãy thêm một component `String displayName` có giá trị khác SKU, rồi sửa constructor mapping và SELECT. Quan sát hai giá trị chuỗi để phát hiện ánh xạ nhầm dù kiểu Java giống nhau. Sau đó đổi thứ tự cột SELECT trong phiên bản dùng constructor mapping tường minh và trong phiên bản auto mapping theo vị trí, ghi lại nguyên nhân kết quả khác nhau.

Cuối cùng, giữ constructor bổ sung trong record và dùng debugger xác nhận điểm vào của MyBatis. Bằng chứng cần có là câu SELECT thực sự chạy, danh sách đối số đúng, dữ liệu từng component đúng và call stack cho thấy đường khởi tạo mong đợi. Các đoạn mã trong bài là hướng dẫn để kiểm chứng trong ứng dụng học tập; chúng chưa được chạy với cấu hình hoặc driver của dự án cụ thể.
