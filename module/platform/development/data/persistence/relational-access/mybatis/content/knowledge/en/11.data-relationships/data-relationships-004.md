# Truyền khóa đơn hoặc khóa ghép vào truy vấn con

Khi `association` hoặc `collection` dùng thuộc tính `select`, MyBatis lấy giá trị từ hàng kết quả cha để làm tham số cho một statement khác. Với khóa đơn, `column` chỉ nhãn cột cần đọc. Với khóa ghép, `column` có thể mô tả cách đưa nhiều cột vào những thuộc tính tham số của truy vấn con.

Bài này thuộc chương **Quan hệ dữ liệu** của module **MYBATIS**. Trọng tâm là truyền đúng dữ liệu từ ResultSet cha sang SQL con, phân biệt nhãn cột với tên tham số, giữ đủ các thành phần khóa và kiểm chứng kết quả bằng dữ liệu có thể làm lộ việc ghép nhầm quan hệ.

## 1. Truy vấn con nhận dữ liệu từ đâu?

Ví dụ khái niệm:

```xml
<collection property="orders"
            column="customer_id"
            select="selectOrders"/>
```

Luồng xử lý:

```text
Truy vấn cha trả một hàng
           |
           v
Đọc cột có nhãn customer_id
           |
           v
Chuẩn bị tham số cho statement selectOrders
           |
           v
Thực thi SQL con hoặc đăng ký việc nạp lazy
           |
           v
Gán các kết quả con vào orders
```

`column` không phải tên thuộc tính Java của đối tượng cha và không phải một biểu thức SQL được MyBatis chạy thêm. Nó chỉ ra dữ liệu lấy từ kết quả của truy vấn cha để chuẩn bị tham số.

Đối tượng cha có thuộc tính `id` nhưng SQL trả `c.id AS customer_id` thì cấu hình nguồn vẫn phải nhắc tới nhãn `customer_id` phù hợp.

## 2. Khóa đơn và khóa ghép khác nhau ở hợp đồng tham số

### Khóa đơn

```xml
column="tenant_id"
```

Nếu statement con nhận một giá trị `Long`, MyBatis có thể đọc cột `tenant_id` để tạo tham số đơn ấy.

### Khóa ghép

```xml
column="{tenantId=tenant_id,customerId=customer_id}"
```

Cú pháp trong dấu ngoặc nhọn mô tả các cặp:

```text
thuộc tính tham số = nhãn cột nguồn
```

Tương ứng:

| Phía trái | Phía phải | Ý nghĩa |
| --- | --- | --- |
| `tenantId` | `tenant_id` | Gán giá trị cột `tenant_id` vào tham số `tenantId` |
| `customerId` | `customer_id` | Gán giá trị cột `customer_id` vào tham số `customerId` |

Sau đó SQL con có thể dùng:

```sql
WHERE tenant_id = #{tenantId}
  AND customer_id = #{customerId}
```

Dấu `=` trong chuỗi `column` không phải điều kiện join SQL. Nó mô tả việc chuẩn bị tham số Java cho statement khác.

## 3. Ví dụ có cả khóa đơn và khóa ghép

Ta có nhiều tenant. Mỗi tenant có nhiều khách hàng; ID khách hàng chỉ duy nhất trong tenant. Mỗi khách hàng có nhiều đơn.

```text
CustomerDetail
├── tenantId
├── customerId
├── name
├── tenant          nạp bằng khóa đơn tenant_id
└── orders          nạp bằng cặp tenant_id + customer_id
```

Nếu chỉ dùng `customer_id` để lấy đơn, hai tenant có cùng mã khách hàng có thể bị trộn dữ liệu. Khóa ghép không chỉ là một chi tiết cú pháp; nó mô tả đủ định danh của quan hệ.

### 3.1. Schema

```sql
CREATE TABLE tenant (
    id BIGINT PRIMARY KEY,
    name VARCHAR(100) NOT NULL
);

CREATE TABLE customer (
    tenant_id BIGINT NOT NULL,
    id BIGINT NOT NULL,
    name VARCHAR(100) NOT NULL,
    PRIMARY KEY (tenant_id, id),
    FOREIGN KEY (tenant_id) REFERENCES tenant(id)
);

CREATE TABLE purchase_order (
    tenant_id BIGINT NOT NULL,
    id BIGINT NOT NULL,
    customer_id BIGINT NOT NULL,
    total_amount DECIMAL(12, 2) NOT NULL,
    PRIMARY KEY (tenant_id, id),
    FOREIGN KEY (tenant_id, customer_id)
        REFERENCES customer(tenant_id, id)
);

CREATE INDEX idx_order_customer
    ON purchase_order(tenant_id, customer_id);
```

### 3.2. Dữ liệu phân biệt tenant

```sql
INSERT INTO tenant (id, name)
VALUES (1, 'Cửa hàng A');

INSERT INTO tenant (id, name)
VALUES (2, 'Cửa hàng B');

INSERT INTO customer (tenant_id, id, name)
VALUES (1, 101, 'Linh tại A');

INSERT INTO customer (tenant_id, id, name)
VALUES (1, 102, 'An tại A');

INSERT INTO customer (tenant_id, id, name)
VALUES (2, 101, 'Linh tại B');

INSERT INTO purchase_order (
    tenant_id, id, customer_id, total_amount
)
VALUES (1, 1001, 101, 100.00);

INSERT INTO purchase_order (
    tenant_id, id, customer_id, total_amount
)
VALUES (2, 1001, 101, 900.00);
```

Cả hai tenant đều có khách hàng `101` và đơn `1001`, nhưng số tiền khác nhau. Dữ liệu này giúp phát hiện SQL con bỏ quên điều kiện tenant, thay vì để một fixture có ID duy nhất toàn hệ thống che lỗi.

## 4. Các JavaBean dùng trong ví dụ

### 4.1. Tenant

```java
package com.example.customer;

public class TenantView {
    private Long id;
    private String name;

    public TenantView() {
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

### 4.2. Đơn hàng

```java
package com.example.customer;

import java.math.BigDecimal;

public class OrderSummary {
    private Long id;
    private BigDecimal totalAmount;

    public OrderSummary() {
    }

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public BigDecimal getTotalAmount() {
        return totalAmount;
    }

    public void setTotalAmount(BigDecimal totalAmount) {
        this.totalAmount = totalAmount;
    }
}
```

### 4.3. Khách hàng

```java
package com.example.customer;

import java.util.ArrayList;
import java.util.List;

public class CustomerDetail {
    private Long tenantId;
    private Long customerId;
    private String name;
    private TenantView tenant;
    private List<OrderSummary> orders = new ArrayList<>();

    public CustomerDetail() {
    }

    public Long getTenantId() {
        return tenantId;
    }

    public void setTenantId(Long tenantId) {
        this.tenantId = tenantId;
    }

    public Long getCustomerId() {
        return customerId;
    }

    public void setCustomerId(Long customerId) {
        this.customerId = customerId;
    }

    public String getName() {
        return name;
    }

    public void setName(String name) {
        this.name = name;
    }

    public TenantView getTenant() {
        return tenant;
    }

    public void setTenant(TenantView tenant) {
        this.tenant = tenant;
    }

    public List<OrderSummary> getOrders() {
        return orders;
    }

    public void setOrders(List<OrderSummary> orders) {
        this.orders = orders;
    }
}
```

Trong ví dụ, khóa cha dùng các kiểu bao để giá trị chưa có hoặc bị thiếu không tự biến thành số không. Collection được khởi tạo để có thể biểu diễn khách hàng chưa có đơn bằng một danh sách rỗng.

## 5. Mapper hoàn chỉnh: truyền một khóa và một cặp khóa

Interface:

```java
package com.example.customer;

import java.util.List;
import org.apache.ibatis.annotations.Param;

public interface CustomerMapper {
    List<CustomerDetail> findByTenant(
        @Param("tenantId") Long tenantId
    );
}
```

XML:

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">

<mapper namespace="com.example.customer.CustomerMapper">
    <resultMap id="tenantResult"
               type="com.example.customer.TenantView"
               autoMapping="false">
        <id column="id" property="id"/>
        <result column="name" property="name"/>
    </resultMap>

    <resultMap id="orderSummaryResult"
               type="com.example.customer.OrderSummary"
               autoMapping="false">
        <id column="id" property="id"/>
        <result column="total_amount" property="totalAmount"/>
    </resultMap>

    <resultMap id="customerDetailResult"
               type="com.example.customer.CustomerDetail"
               autoMapping="false">
        <id column="tenant_id" property="tenantId"/>
        <id column="customer_id" property="customerId"/>
        <result column="customer_name" property="name"/>

        <association property="tenant"
                     column="tenant_id"
                     select="selectTenant"
                     fetchType="eager"/>

        <collection property="orders"
                    column="{tenantId=tenant_id,customerId=customer_id}"
                    select="selectOrders"
                    fetchType="eager"/>
    </resultMap>

    <select id="findByTenant"
            resultMap="customerDetailResult">
        SELECT c.tenant_id AS tenant_id,
               c.id AS customer_id,
               c.name AS customer_name
        FROM customer c
        WHERE c.tenant_id = #{tenantId}
        ORDER BY c.id
    </select>

    <select id="selectTenant"
            parameterType="java.lang.Long"
            resultMap="tenantResult">
        SELECT id, name
        FROM tenant
        WHERE id = #{id}
    </select>

    <select id="selectOrders"
            parameterType="map"
            resultMap="orderSummaryResult">
        SELECT id, total_amount
        FROM purchase_order
        WHERE tenant_id = #{tenantId}
          AND customer_id = #{customerId}
        ORDER BY id
    </select>
</mapper>
```

Hai statement con được gọi theo ID từ resultMap. Không bắt buộc phải tạo thêm phương thức interface chỉ để MyBatis tham chiếu chúng trong cấu hình này.

### Đường đi của khóa đơn

Với `selectTenant`:

```text
Cột tenant_id ở hàng cha
        -> một giá trị Long
        -> parameterType của selectTenant
        -> điều kiện WHERE id = #{id}
```

Với tham số scalar có TypeHandler phù hợp, placeholder dùng chính giá trị scalar đó. Tên `id` trong placeholder không phải một thuộc tính cần tìm trên đối tượng `Long`.

### Đường đi của khóa ghép

Với `selectOrders`:

```text
Cột tenant_id    -> key tenantId trong Map tham số
Cột customer_id  -> key customerId trong Map tham số
                          |
                          v
                WHERE tenant_id = #{tenantId}
                  AND customer_id = #{customerId}
```

Statement con khai báo `parameterType="map"` để mô tả rõ ngữ cảnh nhận hai giá trị trong ví dụ.

## 6. Khi muốn dùng tên tham số rõ ràng cho cả khóa đơn

Nếu muốn truy vấn tenant nhận một ngữ cảnh có key `tenantId` thay vì scalar, cũng có thể dùng dạng nhiều cột với chỉ một cặp:

```xml
<association property="tenant"
             column="{tenantId=tenant_id}"
             select="selectTenantByNamedKey"
             fetchType="eager"/>
```

```xml
<select id="selectTenantByNamedKey"
        parameterType="map"
        resultMap="tenantResult">
    SELECT id, name
    FROM tenant
    WHERE id = #{tenantId}
</select>
```

Hai cách đều có thể phù hợp, nhưng hợp đồng phải nhất quán:

| Cách chuẩn bị | Hình dạng tham số dự kiến |
| --- | --- |
| `column="tenant_id"` với kiểu scalar phù hợp | Một giá trị đơn |
| `column="{tenantId=tenant_id}"` với kiểu Map/bean phù hợp | Một đối tượng có key/thuộc tính `tenantId` |

Không chọn `parameterType` một cách ngẫu nhiên chỉ để statement parse được. Hãy xác định rõ truy vấn con nhận một scalar hay một đối tượng mang nhiều thuộc tính.

## 7. Dùng DTO cho khóa ghép thay cho Map

Một DTO giúp mô tả kiểu của từng thành phần khóa:

```java
package com.example.customer;

public class CustomerKey {
    private Long tenantId;
    private Long customerId;

    public CustomerKey() {
    }

    public Long getTenantId() {
        return tenantId;
    }

    public void setTenantId(Long tenantId) {
        this.tenantId = tenantId;
    }

    public Long getCustomerId() {
        return customerId;
    }

    public void setCustomerId(Long customerId) {
        this.customerId = customerId;
    }
}
```

Collection có thể tham chiếu một statement khác:

```xml
<collection property="orders"
            column="{tenantId=tenant_id,customerId=customer_id}"
            select="selectOrdersByKey"
            fetchType="eager"/>
```

Statement con:

```xml
<select id="selectOrdersByKey"
        parameterType="com.example.customer.CustomerKey"
        resultMap="orderSummaryResult">
    SELECT id, total_amount
    FROM purchase_order
    WHERE tenant_id = #{tenantId}
      AND customer_id = #{customerId}
    ORDER BY id
</select>
```

MyBatis có thể tạo đối tượng tham số phù hợp rồi gán các giá trị theo tên thuộc tính ở phía trái của chuỗi `column`.

Với cơ chế chuẩn bị composite parameter như ví dụ, hãy dùng một kiểu có thể được ObjectFactory tạo và có các thuộc tính nhận giá trị phù hợp. Đừng thay DTO bằng một record hoặc một kiểu bất biến không có đường khởi tạo tương ứng rồi mặc định nó vẫn được điền như JavaBean.

Lợi ích của DTO:

- Tên thuộc tính thể hiện hợp đồng rõ hơn key chuỗi tùy ý.
- Kiểu `Long` của từng thành phần có thể được dùng khi đọc dữ liệu.
- Có thể tái sử dụng ở những lời gọi trực tiếp cần cùng định danh.

Map vẫn phù hợp với cấu hình nhỏ hoặc khi không cần tạo thêm kiểu riêng. Chọn theo độ rõ của hợp đồng, không chỉ theo số dòng mã ít hơn.

## 8. Tên nguồn là nhãn cột, không phải biểu thức SQL

Trong truy vấn cha:

```sql
SELECT c.tenant_id AS tenant_id,
       c.id AS customer_id
FROM customer c;
```

cấu hình đúng theo các nhãn đã trả là:

```xml
column="{tenantId=tenant_id,customerId=customer_id}"
```

Không dùng:

```xml
column="{tenantId=c.tenant_id,customerId=c.id}"
```

với ý định tham chiếu lại biểu thức SQL. MyBatis đọc từ ResultSet, không gửi hai biểu thức `c.tenant_id`, `c.id` đó thành một truy vấn mới.

Cũng không dùng tên thuộc tính Java của đối tượng cha ở phía nguồn nếu SQL không có nhãn tương ứng.

Nếu đổi alias `customer_id` thành `customer_key`, cần cập nhật mọi nơi đọc nhãn ấy, gồm mapping thuộc tính cha và cấu hình truyền khóa con. SQL có thể vẫn chạy dù đường truyền khóa đã bị lệch.

`mapUnderscoreToCamelCase` không tự viết lại các cặp trong thuộc tính `column` tường minh. Hãy giữ tên tham số và tên cột rõ ràng ở đúng hai phía.

## 9. `@Param` của phương thức cha không tự truyền sang statement con

Phương thức gốc có:

```java
List<CustomerDetail> findByTenant(@Param("tenantId") Long tenantId);
```

Tên `tenantId` này phục vụ statement `findByTenant`.

Nested select không mặc định nhận nguyên bộ đối số của phương thức cha. Nó chuẩn bị tham số từ hàng ResultSet theo cấu hình `column`.

Vì vậy, dù phương thức cha có đúng tenant trong đầu vào, query cha vẫn phải trả cột cần thiết nếu nested select dùng cột đó để chuẩn bị khóa.

Tương tự, tên phía trái trong:

```xml
column="{tenantId=tenant_id,customerId=customer_id}"
```

là tên mà statement con sử dụng. Chúng không được sinh ra chỉ vì một phương thức interface nào đó có `@Param` giống tên.

Nếu statement con được gọi qua Mapper trực tiếp ở nơi khác, hãy giữ hợp đồng gọi trực tiếp nhất quán với ngữ cảnh mà nested select chuẩn bị. Đặc biệt, một lời gọi trực tiếp có thể dùng Map/DTO hoặc tham số đặt tên, trong khi nested select gọi statement theo ID mà không đi qua cùng bước xử lý annotation trên phương thức đó.

## 10. Xử lý thành phần khóa `NULL`

### 10.1. Khóa đơn null

Khi giá trị khóa đơn nguồn là SQL `NULL`, MyBatis không có một khóa có giá trị để nạp quan hệ theo đường đó; nested query có thể được bỏ qua theo cơ chế chuẩn bị tham số.

Hình dạng cuối cùng của thuộc tính còn phụ thuộc mô hình và mapping: một association có thể giữ `null`, còn collection đã được khởi tạo có thể giữ rỗng. Hãy kiểm thử đúng hợp đồng bạn muốn trả.

### 10.2. Khóa ghép không được xem là hợp lệ chỉ vì có một phần

Với composite parameter, không nên giả định MyBatis chỉ gọi truy vấn con khi **mọi** thành phần đều khác null. Cơ chế chuẩn bị tham số có thể giữ một đối tượng tham số khi đã có ít nhất một giá trị nguồn, dù thành phần khác null.

Ví dụ:

```text
tenantId = null
customerId = 101
```

không phải một khóa đầy đủ trong schema mẫu. Nếu đây là quan hệ bắt buộc, projection và dữ liệu phải bảo đảm đủ cả hai giá trị.

Các khóa của bảng mẫu đều `NOT NULL`, nên query cha trực tiếp từ bảng customer có nguồn đầy đủ. Nếu khóa đến từ `LEFT JOIN` hoặc biểu thức tùy chọn, cần thiết kế rõ ý nghĩa của trường hợp thiếu một phần.

### 10.3. Không bỏ điều kiện khóa bằng SQL động

Một cách viết nguy hiểm về tính đúng đắn là:

```xml
WHERE customer_id = #{customerId}
<if test="tenantId != null">
    AND tenant_id = #{tenantId}
</if>
```

Nếu tenant bị thiếu do lỗi projection, query bỗng mở rộng sang nhiều tenant.

Trong một quan hệ định danh bằng cặp khóa bắt buộc, hãy giữ đủ các điều kiện:

```sql
WHERE tenant_id = #{tenantId}
  AND customer_id = #{customerId}
```

và xác định chính sách phát hiện đầu vào/nguồn không hợp lệ. Không dùng việc thiếu một phần khóa như tín hiệu tự động bỏ ràng buộc truy vấn.

Các kiểu bao trong DTO khóa giúp không nhầm một thành phần chưa được gán với giá trị `0` hợp lệ hoặc một giá trị mặc định khác.

## 11. Khóa ghép phải đầy đủ ở cả schema, SQL và mapping

Tính đúng đắn cần được duy trì đồng thời:

```text
Schema:
    PRIMARY KEY (tenant_id, id)
    FOREIGN KEY (tenant_id, customer_id)

Projection cha:
    có tenant_id và customer_id

Chuỗi column:
    truyền cả tenantId và customerId

SQL con:
    lọc theo cả tenant_id và customer_id
```

Nếu một tầng bỏ một thành phần, các tầng còn lại không tự sửa được.

Ví dụ, truyền đúng Map có hai key nhưng SQL con chỉ có:

```sql
WHERE customer_id = #{customerId}
```

thì tenant trong Map không được sử dụng. Mapper có thể chạy thành công nhưng trả đơn của nhiều khách hàng khác nhau về cùng collection.

Ngược lại, SQL con có đủ placeholder nhưng query cha không trả đúng cột nguồn vẫn có thể nhận tham số thiếu hoặc sai.

Đừng ghép khóa thành một chuỗi như `1:101` chỉ để truyền qua một cột nếu hai thành phần có kiểu và ý nghĩa riêng. Cú pháp composite column giữ hợp đồng rõ hơn, tránh phải tự tách và ép kiểu không cần thiết.

## 12. Chi phí truy vấn, cache và lazy loading

Truyền khóa đúng không đồng nghĩa cách đọc đã tối ưu.

Với nhiều khách hàng, nested query đơn hàng có thể tạo một truy vấn cho mỗi khách hàng. Quan hệ tenant có thể dùng lại cùng khóa trong một phiên, nhưng số lần thực thi thực tế còn phụ thuộc cache, cấu hình và vòng đời phiên.

Không dùng cache như một lý do bỏ kiểm tra N+1. Cần quan sát các khóa phân biệt và cả trạng thái cache lạnh khi đánh giá đường đọc.

Nếu đặt `fetchType="lazy"`, tham số được chuẩn bị cho quan hệ vẫn cần đúng. Lazy loading chỉ thay thời điểm nạp; nó không bổ sung một thành phần khóa bị thiếu và không tự gom các khóa thành một câu `IN`.

Với dữ liệu nhiều, cân nhắc:

- JOIN có mapping định danh phù hợp.
- Lấy trang cha rồi nạp con theo lô.
- Chỉ lấy một projection tổng hợp nếu không cần toàn bộ collection.

Nếu nạp theo lô trong mô hình khóa ghép, vẫn phải giữ đúng cặp. Một danh sách `customer_id` không kèm tenant có thể làm mất định danh mà cấu hình nested select đang bảo vệ.

## 13. Phạm vi phiên và giao dịch

Với eager loading, các query con được thực thi trong luồng nạp kết quả theo cấu hình. Với lazy loading, việc truy cập sau đó có thể cần tài nguyên phiên và cơ chế tích hợp phù hợp.

Khi dùng `SqlSession` trực tiếp, không đóng phiên rồi mặc định mọi quan hệ lazy chưa đọc vẫn có thể được nạp đúng ở bất kỳ đâu.

Trong Spring Boot, Mapper cần tham gia đúng DataSource và transaction manager. Nếu nhiều query phải nhìn một trạng thái dữ liệu nhất quán, hãy xét ranh giới giao dịch và mức cô lập theo yêu cầu nghiệp vụ.

Cũng không nên chia sẻ một `SqlSession` thủ công giữa nhiều luồng để nạp các quan hệ song song. Vòng đời phiên cần được quản lý theo mô hình sử dụng MyBatis phù hợp.

## 14. Kiểm thử bằng dữ liệu trùng ID giữa các phạm vi

Với fixture mẫu, phần xác nhận JUnit có thể là:

```java
List<CustomerDetail> tenantA = mapper.findByTenant(1L);
assertEquals(2, tenantA.size());

CustomerDetail linhA = tenantA.get(0);
assertEquals(Long.valueOf(1L), linhA.getTenantId());
assertEquals(Long.valueOf(101L), linhA.getCustomerId());
assertEquals(Long.valueOf(1L), linhA.getTenant().getId());
assertEquals("Cửa hàng A", linhA.getTenant().getName());
assertEquals(1, linhA.getOrders().size());
assertEquals(
    0,
    new BigDecimal("100.00").compareTo(
        linhA.getOrders().get(0).getTotalAmount()
    )
);

CustomerDetail anA = tenantA.get(1);
assertEquals(Long.valueOf(102L), anA.getCustomerId());
assertNotNull(anA.getOrders());
assertTrue(anA.getOrders().isEmpty());

List<CustomerDetail> tenantB = mapper.findByTenant(2L);
assertEquals(1, tenantB.size());
assertEquals(1, tenantB.get(0).getOrders().size());
assertEquals(
    0,
    new BigDecimal("900.00").compareTo(
        tenantB.get(0).getOrders().get(0).getTotalAmount()
    )
);
```

Đoạn kiểm tra cần Mapper thật, fixture, JUnit, `BigDecimal` và vòng đời `SqlSession` hoặc ngữ cảnh Spring đã thiết lập. Việc kiểm tra theo vị trí dựa trên `ORDER BY c.id`.

Chỉ kiểm tra `customerId == 101` hoặc `orderId == 1001` sẽ không đủ trong fixture này vì cả hai tenant đều có cùng những giá trị đó. Số tiền và tenant giúp xác nhận đúng quan hệ.

Các ca nên thêm khi ứng dụng sử dụng:

- Query cha không có kết quả.
- Khóa đơn trỏ tới quan hệ tùy chọn không hiện diện.
- Một thành phần khóa ghép bị null do projection tùy chọn.
- Alias cột nguồn được đổi có chủ đích.
- Map và DTO khóa cho cùng một query, nếu cả hai cách được hỗ trợ.
- Truy cập lazy trong phạm vi phiên phù hợp.
- Số truy vấn theo số khóa phân biệt khi đánh giá hiệu năng.

Mock Mapper không chứng minh chuỗi `column` đã truyền đúng tham số. Kiểm thử tích hợp cần đi qua ResultSet cha và statement con thật.

## 15. Các lỗi thường gặp

| Hiện tượng | Cần kiểm tra |
| --- | --- |
| Query con không được nạp dù có quan hệ | Cột nguồn có giá trị không, alias có khớp không, fetch type và thời điểm truy cập |
| Query con báo thiếu tham số | Tên phía trái trong composite column, parameterType và placeholder |
| Nạp nhầm dữ liệu tenant khác | Có truyền và sử dụng đủ các thành phần khóa không? |
| SQL có tên `c.id` nhưng MyBatis không đọc được nguồn | Phải dùng nhãn ResultSet, không dùng biểu thức bảng SQL trong chuỗi column |
| DTO khóa không tạo hoặc không điền được | Constructor, setter và kiểu thuộc tính có phù hợp cơ chế tạo tham số không? |
| Một phần khóa null làm query trả dữ liệu quá rộng | SQL động đang bỏ điều kiện bắt buộc |
| Đổi tên `@Param` cha nhưng query con vẫn sai | Nested select có hợp đồng tham số riêng từ `column` |
| Đọc một danh sách gây nhiều query | N+1 từ nested select; cần đánh giá chiến lược đọc |

Khi chẩn đoán, viết ra hai thứ riêng biệt:

```text
Giá trị hàng cha:
    tenant_id = 1
    customer_id = 101

Tham số query con mong đợi:
    tenantId = 1
    customerId = 101
```

Sau đó đối chiếu SQL con có thực sự dùng cả hai hay không. Không sửa cache hoặc TypeHandler trước khi biết đường truyền khóa đã đúng.

## 16. Bài thực hành

1. Tạo schema và dữ liệu có ID khách hàng trùng giữa hai tenant.
2. Nạp tenant bằng khóa đơn từ cột `tenant_id`.
3. Nạp collection đơn bằng Map chứa cặp `tenantId`, `customerId`.
4. Chuyển truy vấn đơn sang DTO `CustomerKey`, giữ kết quả không đổi.
5. Cố ý bỏ điều kiện tenant trong một bản thử để giải thích dữ liệu sai sẽ xuất hiện như thế nào.
6. Đổi một alias nguồn, cập nhật mapping và kiểm thử tương ứng.
7. Ghi lại số query khi đọc nhiều khách hàng và đề xuất cách nạp theo lô nếu cần.

Bạn hoàn thành bài khi phân biệt được cột nguồn, tên thuộc tính tham số, kiểu đối tượng tham số và điều kiện SQL sử dụng khóa.

## 17. Các điểm cần ghi nhớ

- `column` của nested select đọc từ kết quả cha để chuẩn bị tham số cho statement con.
- Với khóa ghép, dùng dạng `{tênThamSố=nhãnCột,...}` và giữ đủ các thành phần định danh.
- Map hoặc DTO khóa cần phù hợp với `parameterType` và placeholder của query con.
- Tên nguồn là nhãn ResultSet, không phải biểu thức SQL hay tên thuộc tính Java bất kỳ.
- `@Param` của phương thức cha không tự truyền nguyên bộ đầu vào sang nested query.
- Một phần khóa null không được biến thành lý do bỏ điều kiện bắt buộc.
- Truyền khóa đúng vẫn cần kiểm soát N+1, vòng đời phiên và giao dịch.
- Kiểm thử nên có ID trùng giữa các phạm vi để phát hiện việc thiếu thành phần khóa.