# Ánh xạ đơn hàng cùng các dòng hàng từ kết quả JOIN

Một JOIN giữa đơn hàng và dòng hàng trả về các hàng phẳng: thông tin đơn hàng lặp lại ở mỗi dòng con. Mục tiêu của bài là biến tập hàng đó thành `List<OrderView>`, trong đó mỗi đơn hàng chỉ xuất hiện một lần và có collection dòng hàng đúng.

Bài sử dụng MyBatis thuần, H2 trong bộ nhớ và Java 17. Bạn sẽ viết SQL, resultMap, model và một chương trình kiểm tra trực tiếp các tình huống dễ sai: đơn hàng không có dòng, hai dòng có cùng SKU, id giống nhau ở hai tenant và phân trang theo đơn hàng thay vì theo hàng JOIN.

## 1. Hợp đồng dữ liệu cần giữ

Kết quả mong muốn:

```text
OrderView
  tenantId
  id
  number
  customerName
  createdAt
  lines: List<OrderLineView>
```

Mỗi `OrderLineView` có id, SKU, tên sản phẩm, số lượng và đơn giá. Hai dòng cùng SKU nhưng khác id vẫn là hai dòng độc lập.

Các quy tắc:

- Chỉ trả dữ liệu của tenant được yêu cầu.
- Order không có line vẫn xuất hiện với collection rỗng.
- Một trang giới hạn theo số order, không theo số hàng sau JOIN.
- Thứ tự order và line ổn định.
- Một câu SQL JOIN thực hiện phần tải quan hệ; không dùng nested select cho từng order.

Cấu trúc dự án:

```text
mybatis-order-join/
├── pom.xml
└── src/main/
    ├── java/com/example/orders/
    │   ├── OrderView.java
    │   ├── OrderLineView.java
    │   ├── OrderMapper.java
    │   └── Main.java
    └── resources/
        ├── mybatis-config.xml
        ├── schema.sql
        └── mappers/OrderMapper.xml
```

## 2. Chuẩn bị Maven

POM tối thiểu cho bộ ví dụ:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
  <groupId>com.example</groupId>
  <artifactId>mybatis-order-join</artifactId>
  <version>1.0-SNAPSHOT</version>

  <properties>
    <maven.compiler.release>17</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
  </properties>

  <dependencies>
    <dependency>
      <groupId>org.mybatis</groupId>
      <artifactId>mybatis</artifactId>
      <version>3.5.19</version>
    </dependency>
    <dependency>
      <groupId>com.h2database</groupId>
      <artifactId>h2</artifactId>
      <version>2.3.232</version>
      <scope>runtime</scope>
    </dependency>
  </dependencies>

  <build>
    <plugins>
      <plugin>
        <groupId>org.apache.maven.plugins</groupId>
        <artifactId>maven-compiler-plugin</artifactId>
        <version>3.13.0</version>
      </plugin>
    </plugins>
  </build>
</project>
```

Các version cố định bộ ví dụ; khi đổi version hoặc chuyển sang driver/server khác, kiểm thử lại thay vì giả định mọi hành vi JDBC giống H2.

## 3. Schema và dữ liệu kiểm tra

Tạo `schema.sql`:

```sql
CREATE TABLE sales_order (
    tenant_id BIGINT NOT NULL,
    id BIGINT NOT NULL,
    order_number VARCHAR(32) NOT NULL,
    customer_name VARCHAR(100) NOT NULL,
    created_at TIMESTAMP NOT NULL,
    PRIMARY KEY (tenant_id, id),
    UNIQUE (tenant_id, order_number)
);

CREATE TABLE sales_order_line (
    tenant_id BIGINT NOT NULL,
    id BIGINT NOT NULL,
    order_id BIGINT NOT NULL,
    sku VARCHAR(64) NOT NULL,
    product_name VARCHAR(120) NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price DECIMAL(12, 2) NOT NULL CHECK (unit_price >= 0),
    PRIMARY KEY (tenant_id, id),
    FOREIGN KEY (tenant_id, order_id)
        REFERENCES sales_order (tenant_id, id)
);

INSERT INTO sales_order
    (tenant_id, id, order_number, customer_name, created_at)
VALUES
    (7, 1001, 'ORD-1001', 'An',   TIMESTAMP '2026-11-20 09:00:00'),
    (7, 1002, 'ORD-1002', 'Binh', TIMESTAMP '2026-11-20 10:00:00'),
    (7, 1003, 'ORD-1003', 'Chi',  TIMESTAMP '2026-11-20 11:00:00'),
    (9, 1001, 'PRIVATE-1001', 'Other tenant',
        TIMESTAMP '2026-11-20 12:00:00');

INSERT INTO sales_order_line
    (tenant_id, id, order_id, sku, product_name, quantity, unit_price)
VALUES
    (7, 11, 1001, 'KEYBOARD', 'Keyboard', 1, 450.00),
    (7, 12, 1001, 'MOUSE',    'Mouse',    2, 100.00),
    (7, 13, 1001, 'MOUSE',    'Mouse',    1, 100.00),
    (7, 14, 1003, 'CABLE',    'Cable',    3,  20.00),
    (9, 11, 1001, 'PRIVATE',  'Private item', 1, 999.00);
```

Dữ liệu được chọn để kiểm tra:

| Trường hợp | Ý nghĩa |
| --- | --- |
| Tenant 7, order 1001 có 3 line | Nhiều hàng JOIN phải ghép thành một order |
| Hai line 12 và 13 cùng SKU `MOUSE` | Không được dùng SKU làm định danh dòng hàng |
| Order 1002 không có line | `LEFT JOIN` và collection rỗng phải hoạt động |
| Order 1003 nằm sau trang đầu | Kiểm tra giới hạn trang theo root |
| Tenant 9 cũng có order 1001 và line 11 | JOIN phải dùng đủ tenant và id |

Các id là dữ liệu fixture cố định, không dùng generated keys trong bài này. Database mới được tạo trong bộ nhớ mỗi lần chạy JVM.

## 4. Tạo các lớp kết quả

### 4.1. `OrderView.java`

```java
package com.example.orders;

import java.time.LocalDateTime;
import java.util.ArrayList;
import java.util.List;

public class OrderView {
    private Long tenantId;
    private Long id;
    private String number;
    private String customerName;
    private LocalDateTime createdAt;
    private List<OrderLineView> lines = new ArrayList<>();

    public OrderView() {
    }

    public Long getTenantId() {
        return tenantId;
    }

    public void setTenantId(Long tenantId) {
        this.tenantId = tenantId;
    }

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public String getNumber() {
        return number;
    }

    public void setNumber(String number) {
        this.number = number;
    }

    public String getCustomerName() {
        return customerName;
    }

    public void setCustomerName(String customerName) {
        this.customerName = customerName;
    }

    public LocalDateTime getCreatedAt() {
        return createdAt;
    }

    public void setCreatedAt(LocalDateTime createdAt) {
        this.createdAt = createdAt;
    }

    public List<OrderLineView> getLines() {
        return lines;
    }

    public void setLines(List<OrderLineView> lines) {
        this.lines = lines;
    }
}
```

### 4.2. `OrderLineView.java`

```java
package com.example.orders;

import java.math.BigDecimal;

public class OrderLineView {
    private Long id;
    private String sku;
    private String productName;
    private Integer quantity;
    private BigDecimal unitPrice;

    public OrderLineView() {
    }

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

    public String getProductName() {
        return productName;
    }

    public void setProductName(String productName) {
        this.productName = productName;
    }

    public Integer getQuantity() {
        return quantity;
    }

    public void setQuantity(Integer quantity) {
        this.quantity = quantity;
    }

    public BigDecimal getUnitPrice() {
        return unitPrice;
    }

    public void setUnitPrice(BigDecimal unitPrice) {
        this.unitPrice = unitPrice;
    }
}
```

Đây là các DTO đọc dữ liệu, không giữ session hay `ResultSet`. Collection được khởi tạo rỗng để order không có line có hợp đồng sử dụng rõ ràng.

`BigDecimal` giữ giá trị tiền theo kiểu thập phân. `LocalDateTime` phù hợp cột `TIMESTAMP` không mang timezone trong bộ ví dụ; nếu mô hình thời gian khác, cần chọn kiểu và handler tương ứng.

## 5. Khai báo Mapper

Tạo `OrderMapper.java`:

```java
package com.example.orders;

import java.util.List;

import org.apache.ibatis.annotations.Param;

public interface OrderMapper {
    OrderView findById(
        @Param("tenantId") long tenantId,
        @Param("orderId") long orderId
    );

    List<OrderView> findPage(
        @Param("tenantId") long tenantId,
        @Param("afterId") long afterId,
        @Param("pageSize") int pageSize
    );
}
```

`findById` trả một root object dù SQL có nhiều hàng vật lý. MyBatis cần gom các hàng về đúng một order trước khi trả kết quả method.

`findPage` dùng keyset đơn giản theo id tăng dần. Mã gọi phải kiểm tra kích thước trang là số dương và có giới hạn phù hợp; ví dụ chương trình dùng cố định 2.

## 6. Viết resultMap có định danh và prefix rõ ràng

Tạo `mappers/OrderMapper.xml`:

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="com.example.orders.OrderMapper">
  <resultMap id="orderLineMap"
             type="com.example.orders.OrderLineView"
             autoMapping="false">
    <id property="id" column="id"/>
    <result property="sku" column="sku"/>
    <result property="productName" column="product_name"/>
    <result property="quantity" column="quantity"/>
    <result property="unitPrice" column="unit_price"/>
  </resultMap>

  <resultMap id="orderMap"
             type="com.example.orders.OrderView"
             autoMapping="false">
    <id property="tenantId" column="order_tenant_id"/>
    <id property="id" column="order_id"/>
    <result property="number" column="order_number"/>
    <result property="customerName" column="order_customer_name"/>
    <result property="createdAt" column="order_created_at"/>

    <collection property="lines"
                resultMap="orderLineMap"
                columnPrefix="line_"
                notNullColumn="id"/>
  </resultMap>

  <sql id="orderLineColumns">
    o.tenant_id AS order_tenant_id,
    o.id AS order_id,
    o.order_number AS order_number,
    o.customer_name AS order_customer_name,
    o.created_at AS order_created_at,
    l.id AS line_id,
    l.sku AS line_sku,
    l.product_name AS line_product_name,
    l.quantity AS line_quantity,
    l.unit_price AS line_unit_price
  </sql>

  <select id="findById"
          resultMap="orderMap"
          resultOrdered="true">
    SELECT <include refid="orderLineColumns"/>
    FROM sales_order o
    LEFT JOIN sales_order_line l
           ON l.tenant_id = o.tenant_id
          AND l.order_id = o.id
    WHERE o.tenant_id = #{tenantId}
      AND o.id = #{orderId}
    ORDER BY o.tenant_id, o.id, l.id
  </select>

  <select id="findPage"
          resultMap="orderMap"
          resultOrdered="true">
    WITH page_orders AS (
      SELECT tenant_id, id, order_number, customer_name, created_at
      FROM sales_order
      WHERE tenant_id = #{tenantId}
        AND id &gt; #{afterId}
      ORDER BY id
      LIMIT #{pageSize}
    )
    SELECT <include refid="orderLineColumns"/>
    FROM page_orders o
    LEFT JOIN sales_order_line l
           ON l.tenant_id = o.tenant_id
          AND l.order_id = o.id
    ORDER BY o.tenant_id, o.id, l.id
  </select>
</mapper>
```

CTE và `LIMIT` dùng được trong H2 của bộ ví dụ và một số hệ quản trị khác. Khi chuyển database, điều chỉnh cú pháp theo dialect và kiểm tra kế hoạch thực thi.

### 6.1. Vì sao root có hai `<id>`?

Định danh order là `(tenant_id, id)`. Khai báo cả hai thành phần giúp MyBatis nhận diện root bằng đầy đủ khóa thay vì vô tình xem cùng id số ở hai tenant là cùng đối tượng trong một tập kết quả có nhiều tenant.

Line được nhận diện trong ngữ cảnh root bằng `id` của line. Hai line có cùng SKU vẫn có id 12 và 13 khác nhau nên phải được giữ đủ.

`<id>` trong resultMap là metadata nhận diện để ghép kết quả. Nó không tạo primary key hoặc unique constraint trong database.

### 6.2. `columnPrefix` làm gì?

`orderLineMap` khai báo cột cục bộ `id`, `sku`, `product_name`... Khi được dùng với `columnPrefix="line_"`, các nhãn được đọc là:

```text
id           -> line_id
sku          -> line_sku
product_name -> line_product_name
```

Nhờ đó resultMap con có thể tái sử dụng mà không nhầm cột id của order.

`notNullColumn="id"` cũng được áp dụng trong ngữ cảnh prefix nên kiểm tra `line_id`. Trong cấu hình này không viết `notNullColumn="line_id"`, vì prefix sẽ làm đường cột không còn đúng như mong đợi.

### 6.3. Vì sao cần `notNullColumn`?

Một order không có line vẫn tạo một hàng `LEFT JOIN`, với mọi cột `line_*` là null. Ta chỉ muốn một order có danh sách rỗng, không muốn thêm một object line không có id.

Kiểm tra cột định danh con không null thể hiện rõ điều kiện có line. Đồng thời, collection rỗng trong model giúp phía sử dụng không cần suy ra “không có dòng hàng” từ một phần tử chứa toàn null.

### 6.4. `resultOrdered` không tự sắp xếp SQL

`resultOrdered="true"` cam kết rằng các hàng của một root được đặt liền nhau; khi chuyển sang root mới sẽ không gặp lại root cũ ở phía sau. `ORDER BY` trong hai câu SQL bảo đảm cách nhóm đó.

Cờ này có thể giúp MyBatis giải phóng bớt trạng thái nhận diện các nhóm đã xử lý. Nếu SQL trả A, B rồi lại A, khai báo cờ như trên có thể làm kết quả ghép sai. Nó không phải lựa chọn bật tùy ý để giảm bộ nhớ.

Đầu ra là `List<OrderView>`, nên toàn bộ đồ thị của trang vẫn được giữ trong danh sách sau khi đã ghép xong.

## 7. Tại sao phân trang phải đặt trong CTE của root?

Với dữ liệu fixture, order 1001 có 3 line và order 1002 không có line. Trang hai order đầu cần đọc 4 hàng vật lý:

```text
1001 + line 11
1001 + line 12
1001 + line 13
1002 + các cột line null
```

Nếu đặt `LIMIT 2` ở cuối JOIN, database chỉ trả hai hàng đầu. Kết quả có thể chỉ còn order 1001 và thiếu line 13; order 1002 không xuất hiện.

CTE `page_orders` chọn hai root trước, sau đó JOIN toàn bộ line của hai root đó. `LIMIT` không được đặt thêm ngoài JOIN để cắt lại các hàng con.

Nếu dùng plugin phân trang, cần kiểm tra SQL cuối cùng và hợp đồng tương tự. Một giới hạn số hàng vật lý không tự hiểu cấu trúc object graph của resultMap.

## 8. Cấu hình MyBatis và datasource

Tạo `mybatis-config.xml`:

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE configuration
  PUBLIC "-//mybatis.org//DTD Config 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-config.dtd">
<configuration>
  <environments default="local">
    <environment id="local">
      <transactionManager type="JDBC"/>
      <dataSource type="POOLED">
        <property name="driver" value="org.h2.Driver"/>
        <property name="url"
                  value="jdbc:h2:mem:order_join;DB_CLOSE_DELAY=-1"/>
        <property name="username" value="sa"/>
        <property name="password" value=""/>
      </dataSource>
    </environment>
  </environments>
  <mappers>
    <mapper resource="mappers/OrderMapper.xml"/>
  </mappers>
</configuration>
```

Mapper XML nằm trên classpath tại `mappers/OrderMapper.xml`. Namespace trỏ đúng tên interface để MyBatis liên kết các method với statement.

Bài dùng mapping tường minh, không cần dựa vào `mapUnderscoreToCamelCase` để phân biệt các cột cha/con. Quy tắc chuyển tên không giải quyết được hai cột cùng tên đến từ hai bảng.

## 9. Chạy chương trình kiểm chứng

Tạo `Main.java`:

```java
package com.example.orders;

import java.io.Reader;
import java.math.BigDecimal;
import java.nio.charset.StandardCharsets;
import java.sql.Connection;
import java.util.List;

import javax.sql.DataSource;

import org.apache.ibatis.datasource.pooled.PooledDataSource;
import org.apache.ibatis.io.Resources;
import org.apache.ibatis.jdbc.ScriptRunner;
import org.apache.ibatis.session.SqlSession;
import org.apache.ibatis.session.SqlSessionFactory;
import org.apache.ibatis.session.SqlSessionFactoryBuilder;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) throws Exception {
        Resources.setCharset(StandardCharsets.UTF_8);
        SqlSessionFactory factory;
        try (Reader reader =
                Resources.getResourceAsReader("mybatis-config.xml")) {
            factory = new SqlSessionFactoryBuilder().build(reader);
        }

        DataSource dataSource = factory.getConfiguration()
            .getEnvironment()
            .getDataSource();

        try {
            initializeSchema(dataSource);
            verifyMapping(factory);
            System.out.println("JOIN mapping: OK");
        } finally {
            if (dataSource instanceof PooledDataSource pooled) {
                pooled.forceCloseAll();
            }
        }
    }

    private static void initializeSchema(DataSource dataSource)
            throws Exception {
        try (Connection connection = dataSource.getConnection();
             Reader reader = Resources.getResourceAsReader("schema.sql")) {
            ScriptRunner runner = new ScriptRunner(connection);
            runner.setAutoCommit(true);
            runner.setStopOnError(true);
            runner.setLogWriter(null);
            runner.runScript(reader);
        }
    }

    private static void verifyMapping(SqlSessionFactory factory) {
        try (SqlSession session = factory.openSession()) {
            OrderMapper mapper = session.getMapper(OrderMapper.class);

            List<OrderView> page = mapper.findPage(7L, 0L, 2);
            check(page.size() == 2, "Expected two root orders");

            OrderView first = page.get(0);
            OrderView empty = page.get(1);
            check(first.getId().equals(1001L), "Wrong first order");
            check(first.getTenantId().equals(7L), "Wrong tenant");
            check("ORD-1001".equals(first.getNumber()), "Wrong order number");
            check(first.getLines().size() == 3, "Expected three lines");
            check(first.getLines().get(0).getId().equals(11L), "Wrong line order");
            check(first.getLines().get(1).getId().equals(12L), "Missing line 12");
            check(first.getLines().get(2).getId().equals(13L), "Missing line 13");
            check(
                first.getLines().get(1).getSku().equals(
                    first.getLines().get(2).getSku()
                ),
                "Fixture should contain two different lines with one SKU"
            );
            check(
                first.getLines().get(0).getUnitPrice()
                    .compareTo(new BigDecimal("450.00")) == 0,
                "Wrong decimal mapping"
            );

            check(empty.getId().equals(1002L), "Wrong second order");
            check(empty.getLines() != null, "Collection must not be null");
            check(empty.getLines().isEmpty(), "Empty order has a fake line");

            OrderView single = mapper.findById(7L, 1001L);
            check(single != null, "Missing single order");
            check(single.getLines().size() == 3, "Single lookup lost lines");
            check(mapper.findById(7L, 9999L) == null, "Missing order must be null");

            OrderView otherTenant = mapper.findById(9L, 1001L);
            check(
                "PRIVATE-1001".equals(otherTenant.getNumber()),
                "Order data crossed tenants"
            );
            check(otherTenant.getLines().size() == 1, "Line data crossed tenants");
            check(
                "PRIVATE".equals(otherTenant.getLines().get(0).getSku()),
                "Wrong item for the other tenant"
            );

            List<OrderView> next = mapper.findPage(7L, 1002L, 2);
            check(next.size() == 1, "Wrong next page size");
            check(next.get(0).getId().equals(1003L), "Wrong keyset continuation");
            check(next.get(0).getLines().size() == 1, "Missing next-page line");
        }
    }

    private static void check(boolean condition, String message) {
        if (!condition) {
            throw new IllegalStateException(message);
        }
    }
}
```

Chạy từ thư mục POM, ví dụ trong PowerShell:

```powershell
mvn compile org.codehaus.mojo:exec-maven-plugin:3.3.0:java "-Dexec.mainClass=com.example.orders.Main"
```

Khi mọi kiểm tra đi qua, chương trình in:

```text
JOIN mapping: OK
```

Chương trình chạy nhiều lời gọi Mapper để kiểm chứng các tình huống. Riêng một lần `findPage` hoặc `findById` dùng một statement JOIN; resultMap không phát sinh truy vấn con theo từng order.

## 10. Cách MyBatis ghép bốn hàng thành hai order

Với trang đầu:

| Hàng JDBC | Root key | Child key | Hành động logic |
| --- | --- | --- | --- |
| 1 | `(7,1001)` | `11` | Tạo order 1001 và line 11 |
| 2 | `(7,1001)` | `12` | Dùng order 1001, thêm line 12 |
| 3 | `(7,1001)` | `13` | Dùng order 1001, thêm line 13 |
| 4 | `(7,1002)` | `null` | Tạo order 1002, giữ collection rỗng |

MyBatis dùng thông tin mapping và định danh để nhận diện các phần đã xuất hiện. Bạn không cần tự quét danh sách Java để gom từng hàng khi nested result mapping đã được khai báo đúng.

Tuy vậy, database và driver vẫn xử lý đủ bốn hàng. Với số line lớn, payload và chi phí mapping tăng dù kết quả chỉ có hai root object.

## 11. Lọc dòng con cần giữ đúng ý nghĩa

Nếu muốn giữ mọi order nhưng chỉ đưa vào collection các line đạt điều kiện, đặt điều kiện con phù hợp trong `ON`:

```sql
LEFT JOIN sales_order_line l
       ON l.tenant_id = o.tenant_id
      AND l.order_id = o.id
      AND l.quantity >= ?
```

Nếu đặt `l.quantity >= ?` ở `WHERE`, các hàng không có line đạt điều kiện có thể bị loại, làm mất order mà bạn muốn giữ.

Một nhu cầu khác là chọn các order có ít nhất một line phù hợp nhưng vẫn trả toàn bộ line của các order đó. Khi đó điều kiện chọn root nên được thể hiện riêng, chẳng hạn bằng `EXISTS` trong phần chọn trang cha, rồi JOIN lấy đầy đủ con ở bên ngoài.

Hai yêu cầu “lọc order theo con” và “lọc các con nằm trong collection” không tương đương. Chốt hợp đồng trước khi sửa SQL hoặc thêm plugin phân trang.

## 12. Các lỗi thường gặp và cách kiểm tra

| Lỗi | Biểu hiện | Cách kiểm tra |
| --- | --- | --- |
| Hai bảng cùng trả `id` không alias rõ | Thuộc tính cha/con nhầm hoặc khó xác định | Liệt kê nhãn cột và đối chiếu từng mapping |
| Dùng SKU làm `<id>` của line | Hai dòng cùng SKU có thể bị gom sai | Dữ liệu line 12/13 phải được giữ đủ |
| Thiếu thành phần tenant ở JOIN | Kéo dòng từ tenant khác | Test tenant 7 và 9 cùng order id |
| `notNullColumn` sai với prefix | Lỗi cột hoặc xử lý collection không đúng | Theo dõi tên cuối cùng sau khi áp prefix |
| LIMIT đặt sau JOIN | Trang thiếu root hoặc thiếu line | So số root và đầy đủ child, không chỉ số hàng JDBC |
| `resultOrdered=true` nhưng hàng xen kẽ | Root/collection bị ghép sai | Kiểm tra ORDER BY thực tế và nhóm hàng |
| Sai namespace/id | Không tìm được mapped statement | Đối chiếu tên đầy đủ của interface và method |
| Dựa vào DISTINCT để chữa nhân hàng | Dữ liệu vẫn nhiều hoặc mất thông tin | Kiểm tra khóa và hình dạng quan hệ trước |

`autoMapping="false"` giúp bài dễ kiểm chứng vì mỗi thuộc tính đều có mapping cụ thể. Nếu bật tự động ánh xạ trong dự án thật, vẫn cần alias và định danh rõ cho quan hệ JOIN.

## 13. Đánh giá hiệu năng và hướng mở rộng

Khi dữ liệu tăng, quan sát:

- Số root, số child và số hàng vật lý sau JOIN.
- Độ rộng các cột được chọn, đặc biệt text/JSON lớn.
- Kế hoạch truy cập root theo tenant/id và child theo tenant/order id.
- Bộ nhớ trong lúc dựng collection và serialize response.
- Tính ổn định của trang khi dữ liệu thay đổi giữa các lần gọi.

Một trang ít root không bảo đảm ít dữ liệu nếu một root có rất nhiều line. Có thể cần phân trang line, projection riêng hoặc tải collection theo lô tùy hợp đồng API.

Nếu thêm một collection độc lập như payments vào cùng JOIN, số hàng có thể tăng theo tích số line và payment. Khi đó cần đánh giá tách tải theo lô thay vì chỉ mở rộng resultMap.

Bài hoàn tất khi các kiểm tra phân biệt được root với hàng vật lý, giữ đủ line theo id, bảo vệ tenant, xử lý order rỗng và phân trang đúng trên tập order. Những bằng chứng đó quan trọng hơn việc một JSON mẫu trông có vẻ đúng.