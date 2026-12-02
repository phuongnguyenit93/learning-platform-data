# Truyền đối tượng JavaBean và truy cập thuộc tính lồng nhau

## Mục tiêu bài học

Một truy vấn thực tế thường có nhiều điều kiện liên quan: đơn vị sở hữu dữ liệu, tên khách hàng, khoảng tiền hoặc địa chỉ giao hàng. Thay vì truyền một dãy tham số rời rạc, bạn có thể gom chúng vào một JavaBean rồi để MyBatis đọc từng thuộc tính, kể cả thuộc tính của đối tượng con.

Trong chương **Tham số** của module **MYBATIS**, bài này hướng dẫn xác định đối tượng gốc và viết đúng đường dẫn thuộc tính. Cách tổ chức này giúp ứng dụng Java chủ động viết SQL, đồng thời ánh xạ tham số và kết quả nhất quán khi sử dụng Mapper, `SqlSession`, `resultMap`, SQL động, `TypeHandler`, giao dịch, cache, batch và tích hợp Spring Boot.

Sau bài học, bạn có thể:

- Truyền một JavaBean làm tham số Mapper.
- Truy cập thuộc tính trực tiếp và thuộc tính lồng nhau bằng `#{...}`.
- Giải thích khác biệt khi thêm `@Param` vào tham số đối tượng.
- Kết hợp đường dẫn thuộc tính với điều kiện SQL động.
- Xử lý null, số 0, chuỗi rỗng và điều kiện bắt buộc theo hợp đồng nghiệp vụ.
- Chẩn đoán lỗi sai tên thuộc tính hoặc sai đối tượng gốc.

## 1. JavaBean là một hợp đồng dữ liệu có tên thuộc tính

Một JavaBean thông thường biểu diễn trạng thái bằng các field và accessor tương ứng:

```java
public class CustomerFilter {
    private String namePattern;

    public String getNamePattern() {
        return namePattern;
    }

    public void setNamePattern(String namePattern) {
        this.namePattern = namePattern;
    }
}
```

Thuộc tính mà Mapper dùng là `namePattern`, không phải tên phương thức `getNamePattern`:

```xml
WHERE customer_name LIKE #{namePattern}
```

Accessor công khai, tên rõ ràng và kiểu dữ liệu cụ thể giúp hợp đồng dễ đọc. MyBatis còn có cơ chế phản chiếu có thể hỗ trợ truy cập field trong những trường hợp phù hợp, nên không nên kết luận mọi đối tượng đều bắt buộc có đủ getter/setter để dùng được. Tuy nhiên, JavaBean thông thường là lựa chọn dễ kiểm soát cho ví dụ học tập này.

Ở chiều đầu vào, MyBatis cần **đọc** dữ liệu của đối tượng để bind. Nó không tự gọi setter để điền những điều kiện còn thiếu theo ý nghĩa nghiệp vụ.

## 2. Một JavaBean không có @Param là đối tượng gốc

Xét interface:

```java
List<OrderSummary> search(OrderSearchCriteria criteria);
```

Với một tham số JavaBean thông thường, không có `@Param`, các thuộc tính của bean được truy cập từ gốc:

```xml
WHERE tenant_id = #{tenantId}
```

Không tự thêm tên biến Java `criteria` vào đường dẫn:

```xml
<!-- Sai với hợp đồng một bean gốc không có @Param ở trên. -->
WHERE tenant_id = #{criteria.tenantId}
```

Tên biến trong chữ ký phương thức không mặc nhiên trở thành một lớp bọc quanh JavaBean. Nếu đổi tên tham số Java từ `criteria` thành `query` mà vẫn giữ cùng kiểu và cách truyền, đường dẫn gốc `#{tenantId}` vẫn thể hiện thuộc tính của bean.

Đây là điểm khác biệt cần nắm trước khi thêm đối tượng con. Đường dẫn đúng luôn bắt đầu từ **cấu trúc tham số mà MyBatis nhận**, không đơn thuần sao chép biểu thức bạn thường viết trong service.

## 3. Truy cập thuộc tính lồng nhau bằng dấu chấm

Giả sử bean gốc có thuộc tính `customer`, đối tượng customer có thuộc tính `namePattern`:

```text
OrderSearchCriteria
    tenantId
    customer
        namePattern
    amount
        minimum
        maximum
```

Các biểu thức tương ứng là:

```xml
#{tenantId}
#{customer.namePattern}
#{amount.minimum}
#{amount.maximum}
```

`customer.namePattern` được hiểu là đi từ bean gốc tới thuộc tính `customer`, rồi đọc thuộc tính `namePattern` của đối tượng đó. Nó không phải tên cột SQL có dấu chấm.

Ví dụ có thể mở rộng nhiều tầng:

```text
customer.address.city
```

Muốn dùng đường dẫn này, mô hình Java thực sự phải có các thuộc tính `customer`, `address`, `city` tương ứng. Tự viết một đường dẫn trong XML không làm MyBatis tạo thêm các đối tượng hoặc mối quan hệ đó.

```mermaid
flowchart LR
    A[Bean gốc: OrderSearchCriteria] --> B[customer]
    B --> C[namePattern]
    A --> D[amount]
    D --> E[minimum]
    D --> F[maximum]
    C --> G[Bind giá trị vào JDBC]
    E --> G
    F --> G
```

Đối tượng lồng nhau chỉ là cách tổ chức dữ liệu đầu vào. Nó không có nghĩa MyBatis tự JOIN bảng, tự lưu đối tượng con hoặc tự suy ra quan hệ khóa ngoại. SQL vẫn do bạn viết.

## 4. Ví dụ hoàn chỉnh: bộ lọc tìm đơn hàng

### 4.1. Bảng minh họa

Ví dụ lưu tên khách hàng tại thời điểm lập đơn trong chính bảng đơn hàng để tập trung vào tham số:

```sql
CREATE TABLE sales_order (
    id BIGINT PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    customer_name VARCHAR(200) NOT NULL,
    total_amount DECIMAL(14, 2) NOT NULL
);

INSERT INTO sales_order (id, tenant_id, customer_name, total_amount)
VALUES (1001, 7, 'An', 500000.00);

INSERT INTO sales_order (id, tenant_id, customer_name, total_amount)
VALUES (1002, 8, 'An', 600000.00);
```

`tenant_id` là điều kiện bắt buộc để giới hạn dữ liệu của đơn vị đang làm việc. Ví dụ chỉ minh họa việc giữ điều kiện trong SQL; ứng dụng vẫn phải xác định tenant từ ngữ cảnh đã được xác thực, không tùy ý tin giá trị do người dùng gửi.

### 4.2. Đối tượng con chứa điều kiện khách hàng

```java
package vn.example.order;

public class CustomerFilter {
    private String namePattern;

    public String getNamePattern() {
        return namePattern;
    }

    public void setNamePattern(String namePattern) {
        this.namePattern = namePattern;
    }
}
```

`namePattern` là pattern của SQL LIKE. Ví dụ `An%` nghĩa là tìm theo mẫu bắt đầu bằng `An`, tùy quy tắc so sánh của DB. Nó không được đặt tên `name` rồi ngầm mang một ý nghĩa tìm kiếm khác.

### 4.3. Đối tượng con chứa khoảng tiền

```java
package vn.example.order;

import java.math.BigDecimal;

public class AmountRange {
    private BigDecimal minimum;
    private BigDecimal maximum;

    public BigDecimal getMinimum() {
        return minimum;
    }

    public void setMinimum(BigDecimal minimum) {
        this.minimum = minimum;
    }

    public BigDecimal getMaximum() {
        return maximum;
    }

    public void setMaximum(BigDecimal maximum) {
        this.maximum = maximum;
    }
}
```

Dùng `BigDecimal` để biểu diễn số thập phân chính xác theo quy tắc nghiệp vụ. `minimum=null` nghĩa là không có cận dưới trong truy vấn này; `minimum=0` là một cận dưới có giá trị thực sự.

### 4.4. Bean gốc

```java
package vn.example.order;

public class OrderSearchCriteria {
    private Long tenantId;
    private CustomerFilter customer;
    private AmountRange amount;

    public Long getTenantId() {
        return tenantId;
    }

    public void setTenantId(Long tenantId) {
        this.tenantId = tenantId;
    }

    public CustomerFilter getCustomer() {
        return customer;
    }

    public void setCustomer(CustomerFilter customer) {
        this.customer = customer;
    }

    public AmountRange getAmount() {
        return amount;
    }

    public void setAmount(AmountRange amount) {
        this.amount = amount;
    }
}
```

Hai đối tượng con mặc định có thể null. Điều đó có nghĩa nhóm điều kiện tương ứng chưa được cung cấp, không phải một lỗi bắt buộc của bean.

Ngược lại, tenant phải có giá trị trước khi gọi Mapper theo hợp đồng ứng dụng. Java type cho phép null không có nghĩa mọi trạng thái của đối tượng đều hợp lệ để truy vấn.

### 4.5. Đối tượng kết quả

```java
package vn.example.order;

import java.math.BigDecimal;

public class OrderSummary {
    private Long id;
    private String customerName;
    private BigDecimal totalAmount;

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public String getCustomerName() {
        return customerName;
    }

    public void setCustomerName(String customerName) {
        this.customerName = customerName;
    }

    public BigDecimal getTotalAmount() {
        return totalAmount;
    }

    public void setTotalAmount(BigDecimal totalAmount) {
        this.totalAmount = totalAmount;
    }
}
```

Bean tham số và bean kết quả có hai trách nhiệm khác nhau. Không cần nhét mọi điều kiện tìm kiếm vào một entity chỉ vì truy vấn đọc cùng bảng.

## 5. Mapper XML với các điều kiện lồng nhau

### 5.1. Interface

```java
package vn.example.order;

import java.util.List;

public interface OrderMapper {
    List<OrderSummary> search(OrderSearchCriteria criteria);
}
```

### 5.2. XML tương ứng

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
    PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
    "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="vn.example.order.OrderMapper">
    <resultMap id="summaryResult" type="vn.example.order.OrderSummary">
        <id property="id" column="id" />
        <result property="customerName" column="customer_name" />
        <result property="totalAmount" column="total_amount" />
    </resultMap>

    <select id="search"
            parameterType="vn.example.order.OrderSearchCriteria"
            resultMap="summaryResult">
        SELECT id, customer_name, total_amount
        FROM sales_order
        WHERE tenant_id = #{tenantId,jdbcType=BIGINT}

        <if test="customer != null
                  and customer.namePattern != null
                  and customer.namePattern != ''">
            AND customer_name LIKE #{customer.namePattern,jdbcType=VARCHAR}
        </if>

        <if test="amount != null and amount.minimum != null">
            AND total_amount &gt;= #{amount.minimum,jdbcType=DECIMAL}
        </if>

        <if test="amount != null and amount.maximum != null">
            AND total_amount &lt;= #{amount.maximum,jdbcType=DECIMAL}
        </if>

        ORDER BY id
    </select>
</mapper>
```

Những điểm cần quan sát:

- `tenantId` được đọc trực tiếp từ bean gốc.
- `customer.namePattern` và `amount.minimum` là đường dẫn thuộc tính lồng nhau.
- Mỗi nhóm tùy chọn kiểm tra đối tượng cha trước khi truy cập thuộc tính con trong điều kiện động.
- Giá trị được truyền bằng `#{...}`, không chèn trực tiếp chuỗi vào SQL.
- Dấu so sánh nhỏ hơn trong XML được viết thành `&lt;` để giữ XML hợp lệ.
- Điều kiện tenant nằm cố định trong SQL, không bị bỏ đi khi các bộ lọc tùy chọn vắng mặt.

`parameterType` ở đây mô tả kiểu đầu vào của statement. Nó có thể được bỏ khi MyBatis có thể suy ra đủ thông tin từ lời gọi và dữ liệu; không phải mọi select đều bắt buộc khai báo thuộc tính này.

Khai báo `parameterType` không tạo thêm biến tên `criteria`. Nó cũng không xác thực các ràng buộc như cận dưới nhỏ hơn cận trên.

## 6. Chuẩn bị và kiểm tra bean trước khi gọi Mapper

### 6.1. Tạo một bộ điều kiện

```java
CustomerFilter customer = new CustomerFilter();
customer.setNamePattern("An%");

AmountRange amount = new AmountRange();
amount.setMinimum(new BigDecimal("0.00"));
amount.setMaximum(new BigDecimal("1000000.00"));

OrderSearchCriteria criteria = new OrderSearchCriteria();
criteria.setTenantId(7L);
criteria.setCustomer(customer);
criteria.setAmount(amount);
```

Các kiểu nằm trong package ví dụ; `BigDecimal` thuộc `java.math`. Giá trị tenant trong đoạn thực hành được cấp sẵn; ở hệ thống thật cần lấy từ ngữ cảnh được phép sử dụng.

### 6.2. Kiểm tra các điều kiện bắt buộc

Một phương thức kiểm tra đơn giản đặt ở service:

```java
private static void validate(OrderSearchCriteria criteria) {
    if (criteria == null) {
        throw new IllegalArgumentException("Thiếu bộ điều kiện tìm kiếm");
    }
    if (criteria.getTenantId() == null || criteria.getTenantId() <= 0) {
        throw new IllegalArgumentException("Tenant không hợp lệ");
    }

    AmountRange range = criteria.getAmount();
    if (range == null) {
        return;
    }

    BigDecimal minimum = range.getMinimum();
    BigDecimal maximum = range.getMaximum();

    if (minimum != null && minimum.signum() < 0) {
        throw new IllegalArgumentException("Cận dưới không được âm");
    }
    if (maximum != null && maximum.signum() < 0) {
        throw new IllegalArgumentException("Cận trên không được âm");
    }
    if (minimum != null && maximum != null
            && minimum.compareTo(maximum) > 0) {
        throw new IllegalArgumentException("Khoảng tiền không hợp lệ");
    }
}
```

Ví dụ không giả định MyBatis tự gọi phương thức này. Tầng gọi phải thực hiện nó trước truy vấn. Nếu dự án dùng một cơ chế validation khác, vẫn cần bảo đảm cơ chế đó thực sự được kích hoạt tại ranh giới thích hợp.

### 6.3. Thực hiện truy vấn

```java
validate(criteria);

try (SqlSession session = factory.openSession()) {
    OrderMapper mapper = session.getMapper(OrderMapper.class);
    List<OrderSummary> orders = mapper.search(criteria);
    System.out.println(orders.size());
}
```

Đoạn gọi giả định factory đã kết nối DB và nạp Mapper, cùng các import `SqlSession` và `List` phù hợp. Nó thực hiện truy vấn chỉ đọc, không trình bày bootstrap hoặc giao dịch ghi.

Với bộ điều kiện ở trên, SQL gửi qua JDBC có hình dạng:

```sql
SELECT id, customer_name, total_amount
FROM sales_order
WHERE tenant_id = ?
  AND customer_name LIKE ?
  AND total_amount >= ?
  AND total_amount <= ?
ORDER BY id
```

Các giá trị được bind theo vị trí tương ứng: `7`, `An%`, `0.00`, `1000000.00`. Bean lồng nhau chỉ tổ chức nơi lấy dữ liệu; DB vẫn nhận các giá trị tham số ở những vị trí cụ thể.

## 7. Thêm @Param làm thay đổi đường dẫn gốc

### 7.1. Một bean được đặt tên tường minh

Nếu interface đổi thành:

```java
List<OrderSummary> search(
    @Param("criteria") OrderSearchCriteria criteria
);
```

thì cấu trúc tham số có tên `criteria`, và XML cần truy cập qua tên đó:

```xml
WHERE tenant_id = #{criteria.tenantId,jdbcType=BIGINT}

<if test="criteria != null
          and criteria.customer != null
          and criteria.customer.namePattern != null
          and criteria.customer.namePattern != ''">
    AND customer_name LIKE #{criteria.customer.namePattern,jdbcType=VARCHAR}
</if>
```

Đây là phương án thay thế cho hợp đồng ban đầu. Phải cập nhật nhất quán cả `#{...}` lẫn biểu thức `test` của các điều kiện khác, chẳng hạn `criteria.amount.minimum`.

Khi đầu vào được bọc theo tên qua `@Param`, thường có thể bỏ `parameterType` trên statement để không mô tả nhầm bean gốc là toàn bộ cấu trúc tham số. Không cần sửa kiểu JavaBean chỉ để tạo một thuộc tính tên `criteria` bên trong chính nó.

### 7.2. Kết hợp nhiều tham số

Ví dụ tenant được tách khỏi bộ điều kiện tùy chọn:

```java
List<OrderSummary> searchForTenant(
    @Param("tenantId") long tenantId,
    @Param("filter") OrderSearchCriteria filter
);
```

Đường dẫn lúc này là:

```xml
WHERE tenant_id = #{tenantId}

<if test="filter != null
          and filter.amount != null
          and filter.amount.minimum != null">
    AND total_amount &gt;= #{filter.amount.minimum}
</if>
```

Đây là ví dụ mở rộng để giải thích cấu trúc tham số, không thêm nguyên trạng vào Mapper chính. Với thiết kế thực tế này, nên dùng một lớp filter không còn chứa tenantId để tránh hai nguồn tenant khác nhau cạnh tranh.

### 7.3. Bảng đối chiếu nhanh

| Chữ ký Mapper | Đường dẫn tenant | Đường dẫn thuộc tính con |
| --- | --- | --- |
| `search(OrderSearchCriteria query)` | `#{tenantId}` | `#{customer.namePattern}` |
| `search(@Param("criteria") OrderSearchCriteria query)` | `#{criteria.tenantId}` | `#{criteria.customer.namePattern}` |
| `searchForTenant(@Param("tenantId") long id, @Param("filter") OrderSearchCriteria query)` | `#{tenantId}` | `#{filter.customer.namePattern}` |

Tên trong `@Param` là hợp đồng với SQL. Tên biến Java và tên thuộc tính của đối tượng là những phần khác nhau.

## 8. Null ở đối tượng gốc và đối tượng con

### 8.1. Vắng bộ lọc không phải lúc nào cũng hợp lệ

Một phương thức tìm kiếm công khai có thể cho phép không có điều kiện tùy chọn, nhưng vẫn cần tenant hoặc giới hạn kết quả. Không nên quyết định rằng `search(null)` có nghĩa lấy mọi đơn hàng chỉ vì Java cho phép truyền null.

Định nghĩa trước hợp đồng: đối tượng gốc bắt buộc hay không, nhóm điều kiện nào tùy chọn và trường nào luôn phải có. Sau đó viết kiểm tra Java và SQL cùng phản ánh hợp đồng đó.

### 8.2. Kiểm tra cha trước con trong SQL động

Với điều kiện:

```xml
<if test="amount != null and amount.minimum != null">
```

biểu thức dùng phép `and` để chỉ đọc thuộc tính con sau khi xác nhận đối tượng cha có mặt. Đây là cách diễn đạt rõ ràng cho một nhóm điều kiện tùy chọn.

Không phụ thuộc vào giả định rằng mọi thao tác truy cập lồng nhau đều xử lý null giống nhau. Đọc property, gọi method trong biểu thức và cơ chế phản chiếu ở các đường xử lý có thể khác nhau. Guard tường minh giúp SQL động thể hiện đúng ý định.

Nếu một giá trị null thực sự cần được ghi vào DB, có thể bind null với kiểu JDBC phù hợp. Điều đó khác với việc bỏ một mệnh đề lọc khi đối tượng con không được cung cấp.

### 8.3. Phân biệt null và số 0

Với `BigDecimal minimum`:

```xml
<if test="amount != null and amount.minimum != null">
```

giữ lại cận dưới `0.00`. Không kiểm tra cận dưới bằng một điều kiện chỉ mang ý nghĩa “đúng/sai” của giá trị, vì số 0 có thể là giá trị hợp lệ cần tham gia SQL.

Tương tự, wrapper như `Integer` có thể biểu diễn “không cung cấp”, còn primitive `int` luôn có một giá trị. Chọn kiểu dữ liệu dựa trên hợp đồng, không chỉ theo kiểu cột DB.

### 8.4. Phân biệt chuỗi rỗng, khoảng trắng và wildcard

Điều kiện `namePattern != ''` bỏ chuỗi rỗng nhưng không tự loại chuỗi chỉ có khoảng trắng. Chính sách chuẩn hóa nên được thực hiện ở tầng chuẩn bị dữ liệu, với quy tắc rõ ràng.

Bind bằng `#{customer.namePattern}` giữ chuỗi là một giá trị JDBC, kể cả khi nó chứa dấu nháy. Tuy nhiên `%` và `_` vẫn mang ý nghĩa wildcard trong LIKE. Nếu yêu cầu tìm chuỗi literal, cần escape theo cú pháp DB và chính sách tìm kiếm đã chọn.

Không chuyển sang `${customer.namePattern}` để việc LIKE “dễ chạy hơn”. Đó là chèn văn bản vào SQL, không giải quyết hợp đồng pattern.

## 9. Tên thuộc tính không tự đổi theo tên cột

Xét:

```text
JavaBean: customer.namePattern
SQL column: customer_name
```

Bạn viết:

```xml
customer_name LIKE #{customer.namePattern}
```

Phía trái là tên cột do SQL định nghĩa; phía phải là đường dẫn thuộc tính Java. Không đổi thành `#{customer.name_pattern}` chỉ vì DB dùng snake_case.

Setting `mapUnderscoreToCamelCase` chủ yếu phục vụ ánh xạ tên cột kết quả về thuộc tính Java trong những tình huống tương ứng. Nó không phải công cụ sửa mọi tên tham số sai trong XML.

Tương tự, `resultMap` ánh xạ đầu ra không định nghĩa alias cho đầu vào. Khai báo `<result property="customerName" column="customer_name" />` không tạo ra thuộc tính `customerName` trong bean tham số nếu bean đó không có thuộc tính ấy.

## 10. Bean tham số không tự trở thành thao tác lưu cả đồ thị đối tượng

Truyền một đối tượng như:

```text
order
    customer
    shippingAddress
    items
```

không yêu cầu MyBatis tự thêm bản ghi customer, address và mọi item. Các đường dẫn như `#{customer.id}` chỉ đọc dữ liệu để bind cho câu SQL đã khai báo.

Nếu một nghiệp vụ cần nhiều câu ghi, hãy thiết kế Mapper và ranh giới giao dịch tương ứng. Một lời gọi insert cha và các insert con phải thực sự tham gia giao dịch phù hợp nếu cần thành công hoặc thất bại cùng nhau.

Với cập nhật có điều kiện, cũng cần phân biệt “không gửi trường này” với “gửi yêu cầu đặt trường thành NULL”. Một JavaBean chỉ dùng null cho cả hai ý nghĩa có thể không đủ diễn tả hợp đồng cập nhật từng phần. Đây là vấn đề mô hình đầu vào, không phải lỗi cú pháp đường dẫn lồng nhau.

## 11. Giữ bean ổn định trong quá trình thực thi

JavaBean thường có setter nên dễ tạo và chỉnh sửa, nhưng không nên để nhiều thread cùng thay đổi một bean đang dùng cho truy vấn.

SQL động có thể đọc thuộc tính để quyết định mệnh đề, sau đó việc bind tiếp tục đọc các giá trị liên quan. Thay dữ liệu giữa các bước có thể khiến câu SQL được tạo và giá trị thực thi không còn phản ánh một bộ điều kiện thống nhất.

Một số nguyên tắc thực hành:

- Chuẩn bị và validate bộ điều kiện trước khi gọi Mapper.
- Dùng một đối tượng phù hợp với từng yêu cầu thay vì giữ một bean dùng chung để sửa liên tục.
- Giữ getter đơn giản, không có tác dụng phụ hoặc truy vấn mạng/DB.
- Không dùng getter để tạo giá trị ngẫu nhiên hoặc thay trạng thái mỗi lần được gọi.
- Khi dùng batch và cần xem kết quả hoặc lỗi sau này, đừng mặc nhiên coi tham chiếu đối tượng là bản chụp bất biến của tham số lúc xếp lệnh.

Trong Spring Boot, service được dùng lại qua nhiều yêu cầu không có nghĩa bean điều kiện cũng nên được lưu làm field dùng chung. Phạm vi của service, session và dữ liệu đầu vào là những vấn đề riêng.

## 12. Chẩn đoán lỗi truy cập thuộc tính

### 12.1. Kiểm tra theo thứ tự từ gốc tới lá

Với đường dẫn `criteria.customer.namePattern`, hãy hỏi:

1. Có lớp bọc tên `criteria` từ `@Param` hoặc cấu trúc đầu vào thực tế không?
2. Đối tượng bên trong có thuộc tính `customer` không?
3. Đối tượng customer có thuộc tính `namePattern` đúng kiểu và tên không?
4. Đối tượng cha hoặc giá trị có đang null theo một trạng thái hợp lệ không?
5. Biểu thức SQL động và placeholder bind có dùng cùng cấu trúc gốc không?

Không sửa đường dẫn bằng cách thêm hoặc bớt tiền tố ngẫu nhiên. Đối chiếu chữ ký Mapper, annotation và mô hình bean cụ thể.

### 12.2. Các dấu hiệu thường gặp

| Dấu hiệu | Điểm cần kiểm tra |
| --- | --- |
| Không có getter hoặc thuộc tính mang tên criteria | Đã thêm tiền tố biến Java vào bean gốc không có @Param |
| Không tìm thấy tenantId sau khi thêm @Param | XML chưa chuyển thành criteria.tenantId |
| Câu SQL thiếu điều kiện amount | Đối tượng amount chưa được gắn vào bean gốc hoặc thuộc tính đang null |
| Cận dưới 0 không xuất hiện | Điều kiện động đang kiểm tra truthiness thay vì kiểm tra null rõ ràng |
| Sai tên name_pattern | Nhầm tên cột SQL với thuộc tính namePattern của Java |
| SQL có dữ liệu nhưng kết quả thiếu thuộc tính | Cần kiểm tra ánh xạ đầu ra, khác với lỗi bind đầu vào |
| Cùng bộ lọc nhưng kết quả không ổn định | Dữ liệu thay đổi đồng thời, getter có tác dụng phụ hoặc không có thứ tự kết quả rõ ràng |

Lỗi cụ thể có thể được bọc trong ngoại lệ của MyBatis. Hãy đọc nguyên nhân gốc và tên thuộc tính/đường dẫn xuất hiện trong thông báo, đồng thời xem SQL cùng thông tin tham số cần thiết trên dữ liệu thử nghiệm.

Không in toàn bộ bean nếu nó có dữ liệu cá nhân hoặc thông tin bí mật. Để chẩn đoán cấu trúc, thường chỉ cần tên tham số, trạng thái có/không của nhóm điều kiện và các giá trị thử nghiệm đã chọn.

## 13. Kiểm thử hành vi tham số

Một nhóm trường hợp có ý nghĩa cho ví dụ:

| Bộ điều kiện | Hành vi mong đợi |
| --- | --- |
| Chỉ có tenantId hợp lệ | Chỉ lấy đơn của tenant đó |
| customer bằng null | Bỏ điều kiện khách hàng, giữ tenant |
| customer có pattern null hoặc rỗng | Xử lý theo chính sách đã khai báo trong XML |
| amount chỉ có minimum | Chỉ thêm cận dưới |
| amount chỉ có maximum | Chỉ thêm cận trên |
| minimum bằng 0 | Cận dưới vẫn có mặt |
| minimum lớn hơn maximum | Bị từ chối trước khi chạy Mapper |
| Bean gốc null hoặc thiếu tenant | Bị từ chối theo hợp đồng service |
| Pattern có dấu nháy | Vẫn là giá trị bind, không biến thành cấu trúc SQL |
| Thêm @Param cho bean | Cập nhật cả placeholder và test, truy vấn vẫn đúng |

Với hai đơn mẫu của tenant 7 và tenant 8, việc chỉ nhận bản ghi thuộc tenant 7 giúp kiểm tra điều kiện bắt buộc không bị mất khi các nhóm tùy chọn vắng mặt.

Kiểm thử qua DB/driver thích hợp xác nhận được SQL động, bind và kết quả. Mock Mapper chỉ giúp kiểm tra đối tượng mà service truyền đi, không chứng minh các đường dẫn trong XML đã được MyBatis đọc đúng.

## 14. Bài tập tự kiểm tra

### Bài 1 — Xác định đường dẫn gốc

Phương thức là `search(OrderSearchCriteria query)` và không có `@Param`. Bean có thuộc tính `amount` với thuộc tính con `maximum`. Placeholder nào phù hợp?

**Hướng trả lời:** `#{amount.maximum}`. Tên biến `query` không tự tạo tiền tố `query.` quanh một bean gốc.

### Bài 2 — Cập nhật sau khi thêm annotation

Đổi phương thức thành `search(@Param("filter") OrderSearchCriteria query)`. Những vị trí nào trong XML cần xem lại?

**Hướng trả lời:** mọi đường dẫn đầu vào, gồm `#{filter.tenantId}`, `#{filter.amount.maximum}` và các điều kiện như `filter != null and filter.amount != null`. Xem lại cả `parameterType` nếu nó đang mô tả bean như đối tượng gốc trực tiếp.

### Bài 3 — Giữ giá trị 0

Vì sao kiểm tra `amount.minimum != null` rõ nghĩa hơn một điều kiện chỉ dùng `amount.minimum` khi minimum có thể bằng 0?

**Hướng trả lời:** cần phân biệt “không có cận dưới” với “cận dưới bằng 0”. Số 0 là dữ liệu hợp lệ, không phải tín hiệu bỏ điều kiện.

### Bài 4 — Phân biệt tham số và quan hệ DB

Bean đầu vào có `customer.id`. MyBatis có tự tạo JOIN tới bảng customer khi gặp `#{customer.id}` không?

**Hướng trả lời:** không. Nó đọc giá trị ID để bind. JOIN, câu lệnh ghi liên quan và ranh giới giao dịch vẫn phải được thiết kế riêng.

## 15. Điểm cần ghi nhớ

Với một JavaBean đầu vào không có `@Param`, truy cập các thuộc tính trực tiếp từ bean gốc. Dấu chấm đi qua các đối tượng con; thêm `@Param` tạo tên truy cập tường minh và yêu cầu cập nhật đường dẫn tương ứng.

Hãy xác định **đối tượng gốc, từng thuộc tính trên đường dẫn và ý nghĩa của trạng thái vắng dữ liệu** trước khi viết SQL động. Một bean được chuẩn bị ổn định, validate đúng và bind qua `#{...}` giúp Mapper dễ đọc, dễ kiểm thử và giữ hợp đồng truy vấn rõ ràng.
