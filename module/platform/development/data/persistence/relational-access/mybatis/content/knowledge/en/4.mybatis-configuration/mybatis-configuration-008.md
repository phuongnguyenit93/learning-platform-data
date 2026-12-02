# Đặt tên rút gọn cho kiểu Java bằng typeAliases

## 1. Type alias giải quyết vấn đề gì?

Trong module MYBATIS, ứng dụng chủ động viết SQL và khai báo cách ánh xạ tham số, kết quả về đối tượng Java. Khi nhiều Mapper cùng tham chiếu đến các lớp có tên package dài, XML dễ lặp lại những chuỗi như `example.shop.product.model.ProductView` ở `resultType`, `parameterType` hoặc `resultMap`.

`typeAliases` cho phép đăng ký một tên ngắn đại diện cho một kiểu Java trong cấu hình MyBatis. Ví dụ, `ProductView` có thể thay cho `example.shop.product.model.ProductView`. Đây là công cụ giúp cấu hình dễ đọc và dễ bảo trì, không thay đổi bản chất ánh xạ hay SQL.

Bài học thuộc chương **Cấu hình**, tập trung vào cách đăng ký alias, phạm vi hiệu lực, quy tắc đặt tên và xử lý xung đột. Các chủ đề Mapper, result map, TypeHandler và tích hợp Spring Boot được dùng để minh họa nơi alias có tác dụng.

Sau bài học, bạn có thể:

- Khai báo alias tường minh và dùng trong Mapper XML.
- Phân biệt đăng ký theo tên lớp, quét package và annotation `@Alias`.
- Giải thích quy tắc không phân biệt hoa thường và phạm vi registry.
- Nhận biết các alias dựng sẵn cho kiểu Java thông dụng.
- Khoanh vùng lỗi không tìm thấy alias hoặc đăng ký trùng tên.

## 2. Từ tên rút gọn đến Class Java

Không dùng alias:

```xml
<select id="findById"
        parameterType="long"
        resultType="example.shop.product.model.ProductView">
  SELECT id, name, unit_price
  FROM product
  WHERE id = #{id}
</select>
```

Sau khi đăng ký alias `ProductView`, có thể viết:

```xml
<select id="findById" parameterType="long" resultType="ProductView">
  SELECT id, name, unit_price
  FROM product
  WHERE id = #{id}
</select>
```

Cả hai khai báo đều hướng đến cùng một lớp kết quả. Trong ví dụ, `long` cũng là một alias dựng sẵn; chi tiết khác biệt giữa kiểu nguyên thủy và wrapper được giải thích ở phần sau.

Về mặt khái niệm:

```mermaid
flowchart LR
    A[Chuỗi ProductView trong Mapper XML] --> B[TypeAliasRegistry của Configuration]
    B --> C[Class ProductView]
    C --> D[Metadata ánh xạ kết quả]
    D --> E[Tạo và điền đối tượng khi đọc kết quả]
```

Khi phân tích một thuộc tính yêu cầu kiểu Java, MyBatis có thể giải quyết tên qua registry alias. Nếu chuỗi không phải alias đã đăng ký, cơ chế phân giải còn có thể thử xem đó là tên lớp đầy đủ. Vì vậy, dùng tên lớp đầy đủ vẫn là lựa chọn hợp lệ.

Alias chỉ giúp MyBatis tìm đúng `Class`. Nó không tự thêm constructor, setter, cột SQL hay TypeHandler cho mọi kiểu dữ liệu.

## 3. Alias không thay thế những tên nào?

| Thành phần | Ví dụ | Có phải type alias không? |
| --- | --- | --- |
| Kiểu kết quả | `resultType="ProductView"` | Có thể là alias |
| Kiểu tham số | `parameterType="ProductFilter"` | Có thể là alias |
| Kiểu của result map | `<resultMap type="ProductView">` | Có thể là alias |
| Namespace Mapper | `example.shop.product.ProductMapper` | Là namespace; với Mapper interface thường là tên đầy đủ interface |
| Statement ID | `findByFilter` | Là ID câu lệnh trong namespace |
| Tham chiếu result map | `resultMap="productViewMap"` | Là ID ánh xạ, không phải alias lớp |
| Tên tham số SQL | `#{minPrice}` | Là đường dẫn đến giá trị tham số |
| Tên bảng/cột | `product`, `unit_price` | Là định danh SQL của database |

Ví dụ đúng:

```xml
<mapper namespace="example.shop.product.ProductMapper">
  <resultMap id="productViewMap" type="ProductView">
    <id property="id" column="id"/>
    <result property="name" column="name"/>
    <result property="unitPrice" column="unit_price"/>
  </resultMap>

  <select id="findById" resultMap="productViewMap">
    SELECT id, name, unit_price
    FROM product
    WHERE id = #{id}
  </select>
</mapper>
```

Trong đoạn này, `ProductView` là alias kiểu, còn `productViewMap` là tên ánh xạ. Đổi `resultMap="productViewMap"` thành `resultMap="ProductView"` không có nghĩa sử dụng lớp kết quả bằng alias; MyBatis sẽ tìm một result map có ID đó.

Với Mapper interface, không đổi namespace thành alias của interface. MyBatis không tự mở rộng một namespace viết ngắn theo registry kiểu để thay cho tên interface đầy đủ.

## 4. Khai báo alias tường minh

Đặt `typeAliases` trong `mybatis-config.xml`:

```xml
<typeAliases>
  <typeAlias alias="ProductView"
             type="example.shop.product.model.ProductView"/>
  <typeAlias alias="ProductFilter"
             type="example.shop.product.query.ProductFilter"/>
</typeAliases>
```

Cách này phù hợp khi số kiểu ít hoặc cần kiểm soát chính xác những tên được công bố trong XML. Tên ngắn có thể khác tên lớp, ví dụ:

```xml
<typeAlias alias="ProductCard"
           type="example.shop.product.model.ProductView"/>
```

Khi đó, XML dùng `ProductCard` để chỉ lớp `ProductView`. Chỉ nên đặt tên khác khi nó giúp thể hiện vai trò rõ hơn; đặt tên quá chung như `Data` làm người đọc khó biết kiểu thực sự được tham chiếu.

### Vị trí trong cấu hình tổng

Thứ tự tương đối cần giữ là:

```text
properties → settings → typeAliases → typeHandlers
→ các factory mở rộng → plugins → environments
→ databaseIdProvider → mappers
```

Các phần không dùng có thể bỏ qua. Nếu có alias, đặt trước những phần cần sử dụng chúng trong tài liệu. Không đặt `typeAliases` sau `mappers` chỉ vì file vẫn là XML cân bằng thẻ; cấu trúc cấu hình MyBatis có quy tắc thứ tự riêng.

Chỉ dùng một phần chứa `typeAliases` ở cấp gốc, bên trong có thể có nhiều khai báo.

## 5. Đăng ký theo lớp và theo package

### 5.1. Bỏ thuộc tính alias, giữ type

```xml
<typeAliases>
  <typeAlias type="example.shop.product.model.ProductView"/>
</typeAliases>
```

Khi đăng ký lớp theo cách này, tên mặc định được lấy từ tên đơn giản của lớp, trừ khi lớp có annotation `@Alias` để chỉ định tên khác. Với lớp `ProductView` không có annotation, có thể tham chiếu alias `ProductView`.

Điều này khác với cách khai báo tường minh cả `alias` và `type`: khi đã cung cấp một alias cụ thể ở cấu hình, tên được chỉ định đó là tên dùng cho lần đăng ký tương ứng.

### 5.2. Quét package

```xml
<typeAliases>
  <package name="example.shop.product.model"/>
  <package name="example.shop.product.query"/>
</typeAliases>
```

MyBatis tìm các lớp phù hợp trong phạm vi package để đăng ký tên rút gọn. Với các lớp cấp cao thông thường không có `@Alias`, alias dựa trên tên đơn giản của lớp.

Cách này giảm số dòng cấu hình khi có nhiều DTO hoặc mô hình dữ liệu. Đổi lại, cần kiểm soát xung đột tên khi mở rộng package. Ví dụ hai lớp `sales.User` và `support.User` có cùng tên đơn giản, nên một registry không thể tự phân biệt bằng alias `User`.

Cơ chế quét alias mặc định bỏ qua những loại như interface, lớp anonymous và member class. Không giả định mọi kiểu lồng bên trong một lớp đều được đăng ký chỉ vì package bên ngoài được quét. Nếu cần tham chiếu một kiểu đặc biệt, kiểm tra đăng ký thực tế hoặc dùng tên lớp phù hợp.

### 5.3. Quét đúng đối tượng

| Vị trí package scan | Mục tiêu |
| --- | --- |
| `typeAliases/package` | Đăng ký tên rút gọn cho kiểu Java |
| `typeHandlers/package` | Đăng ký các handler chuyển đổi dữ liệu |
| `mappers/package` | Đăng ký Mapper interface |

Quét `example.shop.product.model` trong `typeAliases` không tạo Mapper proxy. Quét Mapper cũng không có nghĩa mọi DTO của ứng dụng tự có alias.

## 6. Annotation @Alias

```java
package example.shop.product.model;

import org.apache.ibatis.type.Alias;

@Alias("ProductCard")
public class ProductView {
    // Các thuộc tính và accessor của đối tượng kết quả.
}
```

Sau khi lớp được đăng ký theo lớp hoặc qua package scan, tên `ProductCard` được dùng thay cho tên mặc định dựa trên `ProductView`.

Điểm quan trọng là **annotation không tự kích hoạt việc đăng ký**. Chỉ thêm `@Alias` vào source rồi không khai báo lớp hoặc package liên quan không làm lớp tự xuất hiện trong mọi cấu hình MyBatis.

Annotation hữu ích khi:

- Các lớp trùng tên đơn giản cần alias khác nhau.
- Muốn giữ alias ổn định trong khi tên lớp Java có thể thay đổi.
- Chấp nhận để lớp mô hình phụ thuộc annotation MyBatis.

Khai báo XML tường minh hữu ích khi muốn giữ DTO độc lập với MyBatis hoặc cần quan sát tập alias ngay tại cấu hình. Không bắt buộc kết hợp cả hai cho mọi lớp.

Ví dụ lớp trong phần này là biến thể có annotation. Khi dùng nó trong một ứng dụng, phải thống nhất XML dùng `ProductCard` hay đăng ký thêm alias tường minh khác. Không sao chép riêng annotation rồi giữ mọi tham chiếu đến tên mặc định mà không kiểm tra registry.

## 7. Quy tắc tên và phạm vi hiệu lực

### 7.1. Không phân biệt hoa thường đối với alias

Registry alias xử lý tên theo cách không phân biệt hoa thường. Khi `ProductView` đã đăng ký, những tên như `productview` hoặc `PRODUCTVIEW` cùng tham chiếu alias đó.

Đây không phải lý do viết nhiều kiểu hoa/thường tùy ý. Nên chọn một quy ước nhất quán trong XML, chẳng hạn giữ cách viết `ProductView` giống tên kiểu Java.

Quy tắc trên áp dụng cho alias đã đăng ký. Tên lớp đầy đủ được classloader tìm theo quy tắc tên lớp Java; không suy ra rằng có thể đổi tùy ý hoa/thường của `example.shop.product.model.ProductView`.

### 7.2. Một tên không đại diện hai lớp khác nhau

Giả sử có:

```text
example.sales.User
example.support.User
```

Nếu cả hai được quét với alias mặc định `User`, MyBatis không có thông tin để chọn theo Mapper namespace. Đăng ký một alias đã trỏ đến lớp khác thường dẫn đến lỗi xung đột.

Có thể đặt tên tường minh:

```xml
<typeAliases>
  <typeAlias alias="SalesUser" type="example.sales.User"/>
  <typeAlias alias="SupportUser" type="example.support.User"/>
</typeAliases>
```

Hoặc dùng `@Alias` khác nhau trên từng lớp. Đổi `User` thành `USER` cho lớp thứ hai không giải quyết xung đột vì alias không phân biệt hoa thường.

Đăng ký lặp cùng tên cho chính cùng một lớp có thể được chấp nhận; không nên suy ra rằng mọi khai báo lặp đều sẽ lỗi. Vấn đề cần tránh là chồng lấn nguồn cấu hình và ánh xạ một tên sang các lớp khác nhau.

### 7.3. Registry thuộc Configuration

Alias thuộc `TypeAliasRegistry` của một `Configuration`. Nhiều Mapper trong cùng cấu hình sử dụng chung registry; alias không được cô lập riêng theo namespace Mapper.

Hai factory có các `Configuration` độc lập có thể có tập alias khác nhau. Đăng ký alias trong factory A không làm nó tự tồn tại ở factory B. Với ứng dụng nhiều nguồn dữ liệu, phải kiểm tra đúng factory mà Mapper sử dụng.

Nếu ứng dụng cố ý dùng chung một đối tượng `Configuration` cho nhiều factory, registry cũng gắn với đối tượng dùng chung đó. Không coi việc tạo thêm factory là thao tác tự sao chép registry thành bản độc lập.

## 8. Các alias dựng sẵn thường dùng

MyBatis đăng ký sẵn nhiều tên cho kiểu Java thông dụng. Một số ví dụ:

| Alias | Kiểu Java |
| --- | --- |
| `string` | `java.lang.String` |
| `int`, `integer` | `java.lang.Integer` |
| `_int`, `_integer` | `int` |
| `long` | `java.lang.Long` |
| `_long` | `long` |
| `boolean` | `java.lang.Boolean` |
| `_boolean` | `boolean` |
| `double` | `java.lang.Double` |
| `_double` | `double` |
| `bigdecimal`, `decimal` | `java.math.BigDecimal` |
| `date` | `java.util.Date` |
| `object` | `java.lang.Object` |
| `map` | `java.util.Map` |
| `hashmap` | `java.util.HashMap` |
| `list` | `java.util.List` |
| `arraylist` | `java.util.ArrayList` |
| `collection` | `java.util.Collection` |

Điểm dễ nhầm là `int` trong alias MyBatis trỏ đến wrapper `Integer`, còn `_int` trỏ đến primitive `int`. Tương tự với `long` và `_long`. Đây là quy ước alias, không phải quy tắc đặt tên biến Java.

Không tự đặt alias nghiệp vụ trùng các tên dựng sẵn để đổi chúng sang lớp khác. Registry sẽ không coi đây là cơ chế override tùy ý.

### resultType là kiểu mỗi phần tử, không phải toàn bộ List

Với phương thức trả `List<ProductView>`, XML thường dùng:

```xml
<select id="findAll" resultType="ProductView">
  SELECT id, name, unit_price
  FROM product
</select>
```

Không dùng `resultType="list"` chỉ vì phương thức Java trả một danh sách. MyBatis cần biết kiểu của đối tượng được tạo từ từng dòng kết quả. Collection bao ngoài được xử lý theo API session hoặc kiểu trả về của Mapper.

Alias không mang đầy đủ cú pháp generic Java. Không đăng ký hoặc viết `resultType="List<ProductView>"` rồi mong MyBatis phân tích như chữ ký Java.

Với một collection lồng trong result map, `javaType` và `ofType` cũng có vai trò khác nhau:

```xml
<collection property="items" javaType="arraylist" ofType="OrderItem">
  <!-- Ánh xạ thuộc tính của từng phần tử. -->
</collection>
```

Đây là đoạn minh họa, cần lớp cha có thuộc tính `items` và alias/lớp `OrderItem` tương ứng để dùng thực tế. `javaType` nói đến kiểu collection, còn `ofType` nói đến kiểu phần tử.

## 9. Ví dụ Java thuần đầy đủ

Ví dụ tìm sản phẩm theo giá tối thiểu, dùng alias cho cả đối tượng đầu vào và kết quả. Ứng dụng cần MyBatis, JDBC driver PostgreSQL và database tương ứng. SQL dùng `LIMIT` của PostgreSQL; nếu đổi hệ quản trị, điều chỉnh phần giới hạn kết quả phù hợp.

### 9.1. Cấu trúc ứng dụng minh họa

```text
src/main/java/example/shop/
├── Bootstrap.java
└── product/
    ├── ProductMapper.java
    ├── model/ProductView.java
    └── query/ProductFilter.java

src/main/resources/
├── mybatis-config.xml
└── mapper/ProductMapper.xml
```

Đây là cấu trúc cho ứng dụng thực hành riêng. Đường dẫn `src/main/resources` không nằm trong tên resource khi đọc ở runtime.

### 9.2. Lớp đầu vào

```java
package example.shop.product.query;

import java.math.BigDecimal;

public class ProductFilter {
    private BigDecimal minPrice;
    private int limit;

    public BigDecimal getMinPrice() {
        return minPrice;
    }

    public void setMinPrice(BigDecimal minPrice) {
        this.minPrice = minPrice;
    }

    public int getLimit() {
        return limit;
    }

    public void setLimit(int limit) {
        this.limit = limit;
    }
}
```

### 9.3. Lớp kết quả

```java
package example.shop.product.model;

import java.math.BigDecimal;

public class ProductView {
    private Long id;
    private String name;
    private BigDecimal unitPrice;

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

    public BigDecimal getUnitPrice() {
        return unitPrice;
    }

    public void setUnitPrice(BigDecimal unitPrice) {
        this.unitPrice = unitPrice;
    }
}
```

Hai lớp của ví dụ không có `@Alias`; tên rút gọn được đăng ký tường minh trong XML dưới đây.

### 9.4. Cấu hình tổng

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE configuration
  PUBLIC "-//mybatis.org//DTD Config 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-config.dtd">
<configuration>
  <properties>
    <property name="db.driver" value="org.postgresql.Driver"/>
  </properties>

  <typeAliases>
    <typeAlias alias="ProductView"
               type="example.shop.product.model.ProductView"/>
    <typeAlias alias="ProductFilter"
               type="example.shop.product.query.ProductFilter"/>
  </typeAliases>

  <environments default="local">
    <environment id="local">
      <transactionManager type="JDBC"/>
      <dataSource type="POOLED">
        <property name="driver" value="${db.driver}"/>
        <property name="url" value="${db.url}"/>
        <property name="username" value="${db.username}"/>
        <property name="password" value="${db.password}"/>
      </dataSource>
    </environment>
  </environments>

  <mappers>
    <mapper resource="mapper/ProductMapper.xml"/>
  </mappers>
</configuration>
```

URL, tài khoản và mật khẩu được truyền bằng `Properties` khi tạo factory. Alias được nạp trước Mapper; cấu hình không cần `mapUnderscoreToCamelCase` vì ánh xạ cột đã được viết tường minh ở result map.

### 9.5. Mapper interface

```java
package example.shop.product;

import java.util.List;
import example.shop.product.model.ProductView;
import example.shop.product.query.ProductFilter;

public interface ProductMapper {
    List<ProductView> findByFilter(ProductFilter filter);
}
```

Phương thức nhận một JavaBean và không bọc nó bằng `@Param`, nên XML có thể truy cập trực tiếp `minPrice` và `limit`. Nếu đổi sang `@Param("filter")`, cấu trúc tham số được bọc dưới tên đó; biểu thức và đường dẫn tham số phải đổi tương ứng. Alias không tự thích nghi đường dẫn khi hợp đồng phương thức thay đổi.

### 9.6. Mapper XML

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="example.shop.product.ProductMapper">
  <resultMap id="productViewMap" type="ProductView">
    <id property="id" column="id"/>
    <result property="name" column="name"/>
    <result property="unitPrice" column="unit_price"/>
  </resultMap>

  <select id="findByFilter"
          parameterType="ProductFilter"
          resultMap="productViewMap">
    SELECT id, name, unit_price
    FROM product
    <where>
      <if test="minPrice != null">
        unit_price &gt;= #{minPrice,jdbcType=DECIMAL}
      </if>
    </where>
    ORDER BY id
    LIMIT #{limit,jdbcType=INTEGER}
  </select>
</mapper>
```

Ở đây, `ProductFilter` và `ProductView` là alias; `productViewMap` là ID result map. Alias giúp rút gọn kiểu nhưng SQL động vẫn đọc thuộc tính của đối tượng truyền vào.

`parameterType` thường có thể được suy luận hoặc bỏ qua trong nhiều trường hợp, nhưng được giữ trong ví dụ để minh họa vị trí alias. Nó không ép mọi đối tượng truyền vào thành `ProductFilter` và không thay việc kiểm tra đầu vào của ứng dụng.

### 9.7. Bootstrap và gọi truy vấn

```java
package example.shop;

import java.io.IOException;
import java.io.InputStream;
import java.math.BigDecimal;
import java.util.List;
import java.util.Properties;
import example.shop.product.ProductMapper;
import example.shop.product.model.ProductView;
import example.shop.product.query.ProductFilter;
import org.apache.ibatis.io.Resources;
import org.apache.ibatis.session.SqlSession;
import org.apache.ibatis.session.SqlSessionFactory;
import org.apache.ibatis.session.SqlSessionFactoryBuilder;

public final class Bootstrap {
    private Bootstrap() {
    }

    public static SqlSessionFactory createFactory(Properties database)
            throws IOException {
        try (InputStream input = Resources.getResourceAsStream(
                "mybatis-config.xml")) {
            return new SqlSessionFactoryBuilder()
                    .build(input, "local", database);
        }
    }

    public static void main(String[] args) throws IOException {
        Properties database = new Properties();
        database.setProperty(
                "db.url", "jdbc:postgresql://localhost:5432/shop");
        database.setProperty("db.username", "shop_app");
        database.setProperty("db.password", "replace_with_local_password");

        SqlSessionFactory factory = createFactory(database);
        ProductFilter filter = new ProductFilter();
        filter.setMinPrice(new BigDecimal("100000.00"));
        filter.setLimit(20);

        try (SqlSession session = factory.openSession()) {
            List<ProductView> products = session.getMapper(ProductMapper.class)
                    .findByFilter(filter);
            for (ProductView product : products) {
                System.out.println(product.getName());
            }
        }
    }
}
```

Mật khẩu là placeholder, cần thay bằng cấu hình của môi trường thực hành. Lớp dịch vụ cần kiểm tra filter không `null`, limit dương và giới hạn hợp lý trước khi truy vấn. Việc alias tồn tại không thực hiện các kiểm tra nghiệp vụ này.

Factory được dùng lâu dài; session được đóng sau công việc. Với pool do ứng dụng tự tạo, cần quản lý thêm việc đóng pool khi ứng dụng dừng. Điều đó độc lập với cấu hình alias.

Bảng dữ liệu minh họa:

```sql
CREATE TABLE product (
    id BIGINT PRIMARY KEY,
    name VARCHAR(200) NOT NULL,
    unit_price NUMERIC(18, 2) NOT NULL
);

INSERT INTO product (id, name, unit_price)
VALUES
    (1, 'Bàn phím', 450000.00),
    (2, 'Sổ ghi chép', 50000.00);
```

Với giá tối thiểu trong ví dụ, truy vấn trả sản phẩm bàn phím. Nếu đổi alias sang tên khác và cập nhật đúng những vị trí sử dụng, SQL và kết quả mong đợi vẫn giữ nguyên.

## 10. Đăng ký và kiểm tra bằng Java

### 10.1. Đăng ký trước khi nạp Mapper

```java
org.apache.ibatis.session.Configuration configuration =
        new org.apache.ibatis.session.Configuration();

configuration.getTypeAliasRegistry().registerAlias(
        "ProductView", ProductView.class);
configuration.getTypeAliasRegistry().registerAlias(
        "ProductFilter", ProductFilter.class);
```

Đây là ví dụ xây dựng metadata bằng Java, chưa có environment để thực thi SQL. Sau khi đăng ký các alias, ứng dụng mới nạp những Mapper cần dùng chúng theo chiến lược cấu hình của mình.

Không trộn đoạn tạo `Configuration` mới này với giả định rằng nó tự thay đổi factory đã được tạo trước đó. Mỗi đối tượng cấu hình có registry riêng trừ khi ứng dụng chủ động dùng chung đối tượng đó.

### 10.2. Xác nhận alias của factory đang dùng

```java
org.apache.ibatis.session.Configuration configuration =
        factory.getConfiguration();

Class<?> resolved = configuration.getTypeAliasRegistry()
        .resolveAlias("ProductView");

if (!ProductView.class.equals(resolved)) {
    throw new IllegalStateException("Alias không trỏ đến kiểu mong đợi");
}
```

Có thể đọc danh sách từ `getTypeAliases()` để quan sát registry. Các khóa trong danh sách có thể được biểu diễn ở dạng chuẩn hóa chữ thường. Không cố sửa map lấy ra để tạo cơ chế thay alias lúc runtime.

Kiểm tra alias thành công chỉ xác nhận tên được giải quyết sang lớp. Nó chưa xác nhận Mapper đã được nạp, SQL hợp lệ hay database kết nối được.

### 10.3. Không thay alias trong lúc phục vụ request

Alias thường được giải quyết khi MyBatis xây dựng metadata. Sau khi result map hoặc statement đã giữ thông tin kiểu, đổi registry không đồng nghĩa những metadata đó tự được xây lại.

Hoàn tất đăng ký trước khi công bố factory cho các luồng sử dụng. Nếu cần thay cấu hình, phải thiết kế vòng đời nạp lại và quản lý tài nguyên riêng; alias không phải cơ chế chọn lớp theo từng request hay từng khách hàng.

## 11. Tích hợp Spring Boot

Khi dùng MyBatis starter phù hợp, có thể cấu hình quét alias bằng properties:

```properties
mybatis.type-aliases-package=example.shop.product.model,example.shop.product.query
mybatis.mapper-locations=classpath*:mapper/**/*.xml
```

Đây là cách cấu hình của cơ chế tích hợp Spring Boot, không phải khóa mà MyBatis core tự đọc từ một file bất kỳ. Ứng dụng vẫn cần DataSource và cơ chế đăng ký Mapper interface tương ứng.

Ví dụ dùng `@MapperScan("example.shop.product")` trên cấu hình Spring có thể phục vụ đăng ký Mapper bean. Việc đó không thay thế ý nghĩa của `type-aliases-package`:

- Quét alias chuẩn bị tên kiểu cho cấu hình.
- Quét Mapper chuẩn bị hợp đồng truy cập dữ liệu để tiêm vào service.
- `mapper-locations` chỉ nơi nạp XML câu lệnh.

Nếu đã quản lý alias trong `mybatis-config.xml`, chọn một nguồn cấu hình rõ ràng thay vì liệt kê chồng lấn không cần thiết ở nhiều nơi. Với nhiều factory tự cấu hình, phải bảo đảm từng factory nhận đúng các alias/package cần dùng; không giả định một thuộc tính chung sẽ tự áp dụng cho mọi factory do ứng dụng tạo thủ công.

`@Alias` vẫn cần lớp được đăng ký hoặc quét vào cấu hình cụ thể. Cơ chế component scan của Spring không tự biến mọi lớp có `@Alias` thành alias của mọi MyBatis factory.

## 12. Lỗi thường gặp và cách khoanh vùng

| Triệu chứng | Nguyên nhân cần kiểm tra | Cách xử lý |
| --- | --- | --- |
| Không resolve được `ProductView` | Chưa đăng ký alias hoặc cấu hình đang dùng khác dự kiến | Kiểm tra đúng registry của factory |
| Alias đã tồn tại và trỏ đến lớp khác | Hai package có lớp cùng tên, hoặc alias trùng tên dựng sẵn | Đặt tên rõ phạm vi, dùng `@Alias` hoặc tên lớp đầy đủ |
| Có `@Alias` nhưng XML vẫn báo thiếu | Lớp chưa được quét/đăng ký | Bổ sung cơ chế đăng ký lớp hoặc package |
| Đổi hoa thường vẫn xung đột | Alias không phân biệt hoa thường | Đổi sang tên khác về nội dung |
| Dùng tên lớp đầy đủ cũng lỗi | Sai package, thiếu class/dependency hoặc đóng gói không đúng | Kiểm tra classpath và tên lớp thực tế |
| Alias resolve được nhưng không có statement | Chưa nạp XML hoặc namespace/ID không khớp | Kiểm tra đăng ký Mapper độc lập với alias |
| Tìm result map không thấy sau khi dùng alias | Nhầm thuộc tính `resultMap` với `resultType` | Dùng đúng ID result map hoặc chọn `resultType` |
| Danh sách kết quả ánh xạ sai | Dùng `resultType="list"` thay kiểu phần tử | Khai báo kiểu đối tượng của mỗi dòng |
| Factory A chạy được, factory B lỗi | Alias chỉ được đăng ký ở một Configuration | Cấu hình tập alias đúng cho từng factory |
| IDE chạy được nhưng artifact lỗi lớp | Resource/class không được đóng gói hoặc dependency thiếu | Kiểm tra nội dung bản đóng gói và classpath runtime |

Khi đọc ngoại lệ, xem cả nguyên nhân gốc. Thông báo không resolve được alias có thể bao gồm lỗi tải lớp, không chỉ lỗi gõ sai tên ngắn.

Dùng tên lớp đầy đủ tạm thời có thể giúp khoanh vùng: nếu tên đầy đủ hoạt động nhưng alias không hoạt động, hãy xem đăng ký alias. Nếu cả hai đều thất bại, cần kiểm tra classpath, lớp và ngữ cảnh cấu hình trước.

## 13. Quy ước đặt tên và bảo trì

Ưu tiên tên mô tả vai trò như `ProductView`, `ProductFilter`, `SalesCustomer` thay vì `Data`, `Model` hoặc `Result` cho nhiều lớp khác nhau. Trong hệ thống nhiều module, thêm phạm vi nghiệp vụ khi có khả năng trùng tên đơn giản.

Alias có thể giúp giữ XML ổn định khi di chuyển package Java, vì chỉ cần cập nhật chỗ đăng ký alias. Tuy nhiên, việc đó không tự sửa namespace Mapper, đường dẫn XML, tên thuộc tính hoặc cấu trúc tham số. Refactor vẫn cần xem đúng những hợp đồng đã thay đổi.

Không cần đặt alias cho mọi lớp chỉ vì cơ chế cho phép. Với một kiểu ít dùng hoặc tên cần thật tường minh, tên lớp đầy đủ có thể dễ kiểm soát hơn một alias khó đoán.

Alias không phải tối ưu truy vấn. Nó không tạo index, không đổi SQL, không thay thế TypeHandler cho kiểu nghiệp vụ và không quyết định cache hoặc batch. Giá trị chính là làm metadata dễ đọc trong khi vẫn trỏ đến đúng kiểu Java.

## 14. Bài tập tự kiểm tra

1. Áp dụng ví dụ Java thuần trong ứng dụng thử nghiệm. Xác nhận alias `ProductView` trỏ đến đúng lớp trước khi chạy truy vấn đại diện.
2. Thay khai báo tường minh bằng package scan cho hai package của ví dụ. Giải thích alias nào được hình thành và vì sao Mapper namespace không cần đổi.
3. Thêm `@Alias("ProductCard")` cho lớp kết quả, dùng đăng ký theo lớp hoặc package và cập nhật XML tương ứng. Phân biệt việc annotation thay tên mặc định với việc alias được đăng ký tường minh ở cấu hình.
4. Tạo hai lớp cùng tên đơn giản trong hai package thử nghiệm. Quan sát xung đột, rồi giải quyết bằng hai alias có phạm vi rõ ràng; giải thích vì sao chỉ đổi hoa/thường không đủ.
5. Cố ý dùng `resultMap="ProductView"` khi chỉ có alias mà chưa có result map tên đó. Xác định registry hay định danh nào đang bị tìm sai.
6. Giải thích khác biệt giữa `int` và `_int`, giữa `resultType="ProductView"` và `resultType="list"` khi Mapper trả `List<ProductView>`.
7. Với hai factory có Configuration độc lập, chỉ đăng ký alias ở một nơi rồi kiểm tra cả hai registry. Mô tả vì sao alias không tự lan sang factory còn lại.

Bài làm đạt yêu cầu khi bạn chỉ ra được tên ngắn được đăng ký ở đâu, nó trỏ đến Class nào và thuộc tính XML đang dùng cần một kiểu Java hay một loại định danh khác. Phân biệt đúng ba điều này giúp việc viết Mapper, result map và cấu hình ứng dụng nhất quán hơn.