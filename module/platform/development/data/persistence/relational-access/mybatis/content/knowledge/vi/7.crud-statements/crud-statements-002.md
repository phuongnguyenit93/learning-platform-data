# Chọn resultType hoặc resultMap theo hình dạng kết quả

## 1. Bắt đầu từ kết quả caller cần nhận

Trong module **MYBATIS**, lập trình viên chủ động viết SQL và dùng MyBatis để ánh xạ tham số cùng kết quả về Java. Sau khi viết một truy vấn SELECT, cần xác định dữ liệu trả về có hình dạng nào: một số đếm, một DTO phẳng, một Map theo dòng hay một đối tượng chứa nhiều phần tử con.

Bài học thuộc chương **Câu lệnh CRUD**, tập trung vào lựa chọn giữa:

- `resultType`: khai báo kiểu Java của một phần tử kết quả để MyBatis thực hiện ánh xạ phù hợp, thường dựa vào tên cột/property hoặc cơ chế chuyển kiểu.
- `resultMap`: tham chiếu một cấu hình ánh xạ được khai báo tường minh, có thể mô tả tên cột, thuộc tính, constructor, đối tượng liên quan và collection.

Không chọn chỉ theo số lượng cột. Một truy vấn nhiều cột nhưng phẳng và có alias rõ có thể dùng resultType. Một truy vấn chỉ vài cột nhưng cần constructor hoặc chuyển kiểu đặc thù có thể cần resultMap.

Sau bài học, bạn cần nhìn đồng thời ba yếu tố: **dòng/cột mà SQL trả về, cấu trúc Java mong muốn và các quy tắc chuyển đổi giữa chúng**.

## 2. resultType và resultMap làm việc ở hai mức

```mermaid
flowchart TD
    A[SQL trả các dòng và nhãn cột] --> B{Hợp đồng kết quả}
    B --> C[Giá trị đơn hoặc mô hình phẳng phù hợp]
    B --> D[Ánh xạ cần quy tắc tường minh]
    C --> E[resultType]
    D --> F[resultMap]
    E --> G[Giá trị hoặc đối tượng Java]
    F --> G
```

### resultType

```xml
<select id="countOrders" resultType="long">
    SELECT COUNT(*) FROM orders
</select>
```

Giá trị `long` ở đây là type alias của MyBatis cho kiểu tương ứng. MyBatis vẫn thực hiện chuyển dữ liệu JDBC về Java; dùng resultType không có nghĩa bỏ qua giai đoạn ánh xạ.

### resultMap

```xml
<resultMap id="orderSummaryMap" type="example.mybatis.OrderSummary">
    <id property="id" column="order_id"/>
    <result property="customerName" column="customer_name"/>
    <result property="totalAmount" column="total_amount"/>
</resultMap>
```

Statement tham chiếu bằng tên:

```xml
<select id="findSummaryById" resultMap="orderSummaryMap">
    SELECT ...
</select>
```

`resultType` nhận tên kiểu hoặc alias. `resultMap` nhận id của result map, có thể là tên đầy đủ gồm namespace khi tham chiếu phù hợp qua namespace khác. Không điền tên lớp vào resultMap chỉ vì lớp đó là kiểu cần trả.

Trên một statement SELECT thông thường, chọn một trong hai cơ chế khai báo; không cấu hình đồng thời resultType và resultMap như hai ánh xạ dự phòng cho nhau.

## 3. Bảng quyết định theo hình dạng dữ liệu

| Hình dạng kết quả | Lựa chọn thường phù hợp | Điều cần kiểm tra |
| --- | --- | --- |
| Một số, chuỗi hoặc giá trị thời gian | resultType scalar | Kiểu JDBC/Java và khả năng null |
| Một DTO phẳng có tên property khớp nhãn cột | resultType DTO | Alias và auto-mapping |
| DTO phẳng nhưng tên cột khác ý nghĩa property | resultMap hoặc alias rõ | Hợp đồng tên và mức tường minh cần có |
| Map biểu diễn một dòng | resultType map | Tên khóa theo nhãn cột, kiểu giá trị thực tế |
| Đối tượng bất biến cần constructor cụ thể | resultMap với constructor mapping | Kiểu, thứ tự/thông tin đối số theo cấu hình |
| Đối tượng có association/collection | resultMap | Khóa nhận diện, alias và quan hệ |
| Kết quả có chuyển đổi riêng theo thuộc tính | resultMap với TypeHandler khi cần | Hợp đồng chuyển kiểu và null |
| Danh sách DTO | resultType DTO hoặc resultMap DTO | Khai báo kiểu phần tử, không phải List |

Bảng là hướng lựa chọn, không phải quy tắc buộc mọi DTO phải dùng cùng một cách. Khi yêu cầu thay đổi, cần xét lại hình dạng kết quả thay vì giữ nguyên cấu hình chỉ vì truy vấn trước đó dùng như vậy.

## 4. Quy tắc quan trọng: kiểu phần tử khác kiểu collection

Mapper:

```java
List<OrderSummary> findSummaries();
```

Cấu hình theo kiểu phần tử:

```xml
<select id="findSummaries" resultType="example.mybatis.OrderSummary">
    SELECT ...
</select>
```

Hoặc:

```xml
<select id="findSummaries" resultMap="orderSummaryMap">
    SELECT ...
</select>
```

Không dùng `resultType="java.util.List"` để yêu cầu MyBatis tạo danh sách OrderSummary. MyBatis cần biết cách chuyển dữ liệu về từng phần tử, còn hình thức trả danh sách được xử lý theo API và chữ ký Mapper.

Tương tự:

```java
List<Long> findOrderIds();
```

thì kiểu kết quả phần tử là `long` hoặc tên kiểu Long tương ứng, không phải `List<Long>` viết trực tiếp vào thuộc tính resultType.

Một truy vấn trả một OrderSummary và một truy vấn trả List<OrderSummary> có thể tái sử dụng cùng resultMap. Sự khác biệt về số kết quả còn phải phù hợp với hợp đồng phương thức.

## 5. Giá trị đơn: số đếm, tổng tiền và null

Ví dụ các statement scalar:

```xml
<select id="countOrders" resultType="long">
    SELECT COUNT(*) FROM orders
</select>

<select id="sumOrderTotals" resultType="java.math.BigDecimal">
    SELECT SUM(total_amount) FROM orders
</select>
```

Mapper có thể khai báo:

```java
long countOrders();
BigDecimal sumOrderTotals();
```

`COUNT(*)` trên tập không có dòng vẫn trả một dòng giá trị đếm 0. Một phép tổng như SUM có thể trả null khi không có giá trị đầu vào theo ngữ nghĩa SQL. Nếu hợp đồng nghiệp vụ yêu cầu 0, cần quyết định chuẩn hóa ở SQL hoặc tầng ứng dụng một cách tường minh.

Đối với truy vấn tìm một scalar có thể không có dòng, chọn kiểu tham chiếu nếu cần biểu diễn null. Phương thức trả primitive không thể biểu diễn kết quả null và có thể gây lỗi khi Mapper nhận một kết quả như vậy.

Kiểu tiền nên tương thích với cột số và hợp đồng độ chính xác, chẳng hạn BigDecimal. Không chọn String chỉ vì log hiển thị tổng tiền dưới dạng chuỗi.

## 6. DTO phẳng: dùng resultType khi tên đã rõ

### 6.1. Đối tượng Java

```java
package example.mybatis;

import java.math.BigDecimal;

public class OrderSummary {
    private Long id;
    private String customerName;
    private BigDecimal totalAmount;

    public OrderSummary() {
    }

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

### 6.2. SQL dùng alias phù hợp

Ví dụ dùng PostgreSQL để giữ rõ nhãn cột camelCase bằng alias có nháy kép:

```xml
<select id="findSummaryWithAliases"
        resultType="example.mybatis.OrderSummary">
    SELECT o.id,
           c.full_name AS "customerName",
           o.total_amount AS "totalAmount"
    FROM orders o
    LEFT JOIN customers c ON c.id = o.customer_id
    WHERE o.id = #{id}
</select>
```

Mapper tương ứng khai báo phương thức `findSummaryWithAliases` và tham số `@Param("id")`. Giả định các bảng/cột đã được chuẩn bị và Mapper được đăng ký.

Kết quả vẫn phẳng: một dòng biểu diễn id đơn, tên khách và tổng tiền. Dù có JOIN, không nhất thiết phải tạo association; mô hình Java trong ví dụ chỉ cần String customerName.

Cú pháp alias có thể khác theo quy ước và hệ quản trị. Cần kiểm tra nhãn cột mà JDBC trả về, không chỉ tên cột trong bảng gốc.

### 6.3. Khi dùng mapUnderscoreToCamelCase

Nếu cấu hình:

```xml
<settings>
    <setting name="mapUnderscoreToCamelCase" value="true"/>
</settings>
```

có thể dùng nhãn `customer_name`, `total_amount` cho các property camelCase tương ứng theo cơ chế auto-mapping. Tuy nhiên, thiết lập này không suy luận ý nghĩa nghiệp vụ: cột `full_name` không tự trở thành `customerName` chỉ vì nó thuộc bảng khách hàng.

Nếu muốn giảm phụ thuộc vào thiết lập toàn cục hoặc cần mô tả ánh xạ cụ thể, dùng resultMap.

## 7. DTO phẳng: dùng resultMap để công khai hợp đồng

### 7.1. Interface

```java
package example.mybatis;

import java.math.BigDecimal;
import java.util.List;
import org.apache.ibatis.annotations.Param;

public interface OrderSummaryMapper {
    OrderSummary findSummaryById(@Param("id") long id);
    List<OrderSummary> findSummaries(
            @Param("minTotal") BigDecimal minTotal);
}
```

### 7.2. Mapper XML đầy đủ

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="example.mybatis.OrderSummaryMapper">
    <resultMap id="orderSummaryMap"
               type="example.mybatis.OrderSummary"
               autoMapping="false">
        <id property="id" column="order_id"/>
        <result property="customerName" column="customer_name"/>
        <result property="totalAmount" column="total_amount"/>
    </resultMap>

    <select id="findSummaryById" resultMap="orderSummaryMap">
        SELECT o.id AS order_id,
               c.full_name AS customer_name,
               o.total_amount
        FROM orders o
        LEFT JOIN customers c ON c.id = o.customer_id
        WHERE o.id = #{id}
    </select>

    <select id="findSummaries" resultMap="orderSummaryMap">
        SELECT o.id AS order_id,
               c.full_name AS customer_name,
               o.total_amount
        FROM orders o
        LEFT JOIN customers c ON c.id = o.customer_id
        <where>
            <if test="minTotal != null">
                o.total_amount &gt;= #{minTotal}
            </if>
        </where>
        ORDER BY o.id
    </select>
</mapper>
```

Tài nguyên XML phải được nạp qua cấu hình và namespace phải khớp interface. Hai statement dùng chung resultMap vì chúng trả cùng hình dạng cột và cùng hợp đồng DTO.

`autoMapping="false"` trong ví dụ giúp hợp đồng tường minh: các property cần đọc đã được liệt kê. Nó không phải yêu cầu bắt buộc cho mọi resultMap, nhưng hữu ích khi muốn tránh một cột mới vô tình được ánh xạ tự động vào property có tên gần giống.

### 7.3. Khi gọi trong Java thuần

```java
try (SqlSession session = factory.openSession()) {
    OrderSummaryMapper mapper =
            session.getMapper(OrderSummaryMapper.class);
    OrderSummary summary = mapper.findSummaryById(1001L);
    if (summary != null) {
        System.out.println(summary.getCustomerName());
        System.out.println(summary.getTotalAmount());
    }
}
```

`SqlSession` thuộc `org.apache.ibatis.session`. Giả định factory đã có DataSource và Mapper phù hợp. Một đối tượng đã đọc hoàn chỉnh như DTO này có thể được sử dụng theo thiết kế ứng dụng sau khi hoàn tất truy vấn; Cursor hoặc tải trì hoãn cần xem xét tài nguyên riêng.

## 8. Map theo dòng: linh hoạt nhưng hợp đồng ít rõ hơn

Ví dụ:

```xml
<select id="findSummaryRows" resultType="map">
    SELECT o.id AS order_id,
           o.total_amount,
           c.full_name AS customer_name
    FROM orders o
    LEFT JOIN customers c ON c.id = o.customer_id
    ORDER BY o.id
</select>
```

Mapper:

```java
List<Map<String, Object>> findSummaryRows();
```

Mỗi phần tử danh sách là Map biểu diễn một dòng. Khóa gắn với nhãn cột theo cơ chế ánh xạ/driver; cần dùng alias ổn định và kiểm tra tên khóa thực tế.

Không giả định `mapUnderscoreToCamelCase` sẽ biến mọi khóa Map kết quả thành tên camelCase mong muốn. Nếu hợp đồng khóa phải là `customerName`, dùng alias được kiểm soát hoặc một resultMap cho Map phù hợp.

Map còn có các giới hạn:

- Caller phải biết chuỗi tên khóa.
- Kiểu số và thời gian trong value cần được kiểm tra theo driver/ánh xạ.
- Việc giữ một entry null có thể phụ thuộc cấu hình xử lý setter/null; không mặc định mọi cột NULL đều tạo một khóa có mặt.
- Refactor tên cột dễ làm hỏng caller mà trình biên dịch không phát hiện.

Map có thể phù hợp với dữ liệu báo cáo thật sự linh hoạt. Với màn hình hoặc API có hợp đồng ổn định, DTO thường diễn đạt rõ hơn.

### resultType map không phải bản đồ theo id

Một phương thức muốn trả `Map<Long, OrderSummary>` được tổ chức theo id cần cơ chế phù hợp như `@MapKey("id")` và ánh xạ từng giá trị về OrderSummary. Nó khác với `resultType="map"` tạo Map cột/giá trị cho từng dòng.

Nếu nhiều phần tử có cùng khóa khi tổ chức Map kết quả, có nguy cơ ghi đè theo cơ chế thu thập kết quả. Chọn khóa duy nhất và kiểm thử trường hợp trùng, không dùng Map để che dữ liệu lặp do JOIN sai.

## 9. Đối tượng bất biến và constructor mapping

Một lớp chỉ có constructor nhận đủ dữ liệu có thể cần hợp đồng ánh xạ constructor rõ ràng.

```java
package example.mybatis;

import java.math.BigDecimal;

public final class OrderTotal {
    private final Long id;
    private final BigDecimal totalAmount;

    public OrderTotal(Long id, BigDecimal totalAmount) {
        this.id = id;
        this.totalAmount = totalAmount;
    }

    public Long getId() {
        return id;
    }

    public BigDecimal getTotalAmount() {
        return totalAmount;
    }
}
```

Result map theo thứ tự constructor:

```xml
<resultMap id="orderTotalMap" type="example.mybatis.OrderTotal">
    <constructor>
        <idArg column="id" javaType="java.lang.Long"/>
        <arg column="total_amount" javaType="java.math.BigDecimal"/>
    </constructor>
</resultMap>

<select id="findOrderTotal" resultMap="orderTotalMap">
    SELECT id, total_amount
    FROM orders
    WHERE id = #{id}
</select>
```

Ví dụ khai báo kiểu và thứ tự tường minh, không dựa vào suy đoán tên đối số constructor. Một số cấu hình/model có thể được ánh xạ tự động, nhưng khi constructor quan trọng với hợp đồng kết quả, resultMap giúp làm rõ cách tạo đối tượng.

Cần kiểm tra null có được constructor chấp nhận không, đặc biệt nếu chuyển sang primitive hoặc có validation bên trong constructor. MyBatis không tự làm dữ liệu nullable trở thành giá trị nghiệp vụ hợp lệ.

## 10. Một-nhiều: hình dạng Java khác hình dạng dòng SQL

Giả sử muốn đọc một đơn hàng chứa danh sách dòng hàng:

```text
OrderDetails
  ├─ id
  ├─ customerName
  └─ items
      ├─ LineView
      └─ LineView
```

SQL JOIN có thể trả nhiều dòng cho cùng một đơn. Mục tiêu Java lại là một đối tượng cha với nhiều phần tử con, nên resultMap cần mô tả cách ghép các dòng.

### 10.1. Mô hình Java

```java
package example.mybatis;

import java.util.ArrayList;
import java.util.List;

public class OrderDetails {
    private Long id;
    private String customerName;
    private List<LineView> items = new ArrayList<>();

    public Long getId() { return id; }
    public void setId(Long id) { this.id = id; }
    public String getCustomerName() { return customerName; }
    public void setCustomerName(String customerName) {
        this.customerName = customerName;
    }
    public List<LineView> getItems() { return items; }
    public void setItems(List<LineView> items) { this.items = items; }
}
```

```java
package example.mybatis;

public class LineView {
    private Long id;
    private String productName;
    private Integer quantity;

    public Long getId() { return id; }
    public void setId(Long id) { this.id = id; }
    public String getProductName() { return productName; }
    public void setProductName(String productName) {
        this.productName = productName;
    }
    public Integer getQuantity() { return quantity; }
    public void setQuantity(Integer quantity) { this.quantity = quantity; }
}
```

### 10.2. Ánh xạ collection

Đặt các phần tử dưới trong namespace của Mapper có phương thức `OrderDetails findDetailsById(@Param("id") long id)`:

```xml
<resultMap id="orderDetailsMap"
           type="example.mybatis.OrderDetails"
           autoMapping="false">
    <id property="id" column="order_id"/>
    <result property="customerName" column="customer_name"/>
    <collection property="items"
                ofType="example.mybatis.LineView"
                notNullColumn="item_id">
        <id property="id" column="item_id"/>
        <result property="productName" column="product_name"/>
        <result property="quantity" column="quantity"/>
    </collection>
</resultMap>

<select id="findDetailsById" resultMap="orderDetailsMap">
    SELECT o.id AS order_id,
           c.full_name AS customer_name,
           i.id AS item_id,
           i.product_name,
           i.quantity
    FROM orders o
    LEFT JOIN customers c ON c.id = o.customer_id
    LEFT JOIN order_items i ON i.order_id = o.id
    WHERE o.id = #{id}
    ORDER BY i.id
</select>
```

Giả định `order_items` có các cột được truy vấn. Alias `order_id` và `item_id` tách hai vai trò id, tránh việc các cột cùng tên làm đối tượng nhận nhầm dữ liệu.

`type` của result map ngoài là kiểu cha. `ofType` của collection là kiểu phần tử con, không phải kiểu List.

### 10.3. Vì sao thông tin id quan trọng?

Khóa nhận diện giúp MyBatis nhận biết các dòng nào thuộc cùng một đối tượng trong ánh xạ lồng nhau. Nếu một đơn có hai dòng hàng, mục tiêu là một OrderDetails với hai LineView, không phải hai OrderDetails mỗi đối tượng chỉ có một phần tử.

Chọn sai cột nhận diện có thể làm ghép nhầm hoặc bỏ mất đối tượng con. Nếu khóa thực tế là khóa ghép, cần phản ánh đủ các thành phần nhận diện trong mô hình và result map tương ứng.

Không dùng tên sản phẩm làm id của dòng hàng nếu nhiều dòng có thể trùng tên. Nhãn hiển thị không tự là khóa duy nhất.

### 10.4. LEFT JOIN và phần tử con không tồn tại

Khi đơn chưa có dòng hàng, LEFT JOIN tạo các cột item bằng null. `notNullColumn="item_id"` giúp thể hiện rằng phần tử con chỉ được tạo khi có giá trị nhận diện con.

Cần kiểm thử đơn không có dòng hàng để tránh một phần tử giả chứa toàn null trong collection. Đồng thời, INNER JOIN và LEFT JOIN có ngữ nghĩa trả dòng khác nhau; resultMap không khôi phục được một đơn đã bị SQL loại bỏ bởi INNER JOIN.

### 10.5. Phân trang trên JOIN một-nhiều

Giới hạn số dòng sau JOIN có thể cắt ngang các dòng của một đơn hàng. ResultMap chỉ ghép được dữ liệu SQL thực sự trả về, không tự đọc phần bị cắt.

Nếu phân trang theo đơn, có thể chọn tập id đơn của trang trước rồi tải chi tiết tương ứng hoặc thiết kế truy vấn khác phù hợp. Kiểm thử cả số đối tượng cha lẫn số phần tử con, không chỉ số dòng SQL.

## 11. Association, TypeHandler và ranh giới ánh xạ

Nếu Java cần một đối tượng khách hàng nằm trong đơn, dùng `association` phù hợp. Nếu chỉ cần tên khách hàng trên màn hình danh sách, một field String trên DTO có thể là mô hình đủ rõ.

Không tạo đồ thị đối tượng chỉ vì SQL JOIN nhiều bảng. Hình dạng Java phải phục vụ nhu cầu đọc dữ liệu của chức năng.

Với cột lưu mã trạng thái và property Java là enum hoặc kiểu nghiệp vụ, resultMap có thể khai báo TypeHandler cho thuộc tính cần chuyển đổi. Handler đó phải thực sự tồn tại, được cấu hình phù hợp và có hợp đồng rõ cho giá trị null hoặc mã lạ.

ResultMap không thực hiện thay SQL các công việc như tính tổng đúng nghiệp vụ, đảm bảo quyền truy cập hay chọn ranh giới giao dịch. Nếu SQL trả tổng sai do JOIN làm nhân dữ liệu, việc đổi ánh xạ không sửa phép tính đó.

Các chiến lược nested select có thể phát sinh truy vấn bổ sung, trong khi nested result mapping qua JOIN có đặc điểm khác. Không coi resultMap tự gây hoặc tự loại bỏ N+1; phải quan sát SQL thực thi theo chiến lược đang khai báo.

## 12. Null và không có dòng cần hợp đồng riêng

| Tình huống | Ý nghĩa cần phân biệt |
| --- | --- |
| SELECT tìm một DTO không có dòng | Thông thường trả null theo API truy vấn một kết quả |
| SELECT danh sách không có dòng | Thông thường trả danh sách rỗng |
| Có dòng, customer_name là NULL | Có thể vẫn có OrderSummary với customerName null |
| Không có dòng con sau LEFT JOIN | Collection không có phần tử thật, theo ánh xạ đã thiết kế |
| Một phép tổng trả NULL | Có dòng scalar nhưng giá trị tổng chưa có |

Các thiết lập liên quan đến setter cho null hoặc việc tạo đối tượng cho dòng toàn null có thể ảnh hưởng những trường hợp đặc biệt. Không suy ra hành vi của mọi result map từ một ví dụ có tất cả cột luôn có dữ liệu.

Với primitive, null không thể được gán như một giá trị Java thông thường. Nếu trạng thái “không có giá trị” có ý nghĩa, dùng kiểu tham chiếu hoặc thiết kế chuẩn hóa rõ ràng ở nơi phù hợp.

## 13. Cách kiểm chứng hình dạng kết quả

Dùng dữ liệu thử có chủ đích:

- Một đơn có khách hàng và không có dòng hàng.
- Một đơn có nhiều dòng hàng, gồm hai dòng trùng tên hiển thị nhưng khác id.
- Giá trị tên khách null theo kịch bản JOIN được phép.
- Một mã đơn không tồn tại.
- Tổng tiền có phần thập phân.
- Nhiều đơn cần thứ tự và phân trang ổn định.

| Kiểm tra | Bằng chứng mong đợi |
| --- | --- |
| Scalar | Đúng giá trị và kiểu nhận; xử lý null rõ |
| DTO phẳng | Mỗi cột vào đúng property, không chỉ object khác null |
| List DTO | Đúng số phần tử, đúng nội dung và thứ tự |
| Map theo dòng | Đúng nhãn khóa, kiểu value và quy tắc null |
| Constructor | Tạo đúng đối tượng với đúng đối số |
| Một-nhiều | Đúng số cha, số con và id từng phần tử |
| LEFT JOIN không có con | Không tạo phần tử giả |
| Phân trang | Không làm thiếu collection của các cha được chọn |

Kiểm thử chỉ mock Mapper không phát hiện alias hoặc resultMap sai. Cần một kiểm thử tích hợp qua MyBatis và cơ sở dữ liệu phù hợp.

Khi nghi ngờ ánh xạ, chạy và quan sát chính tập cột/nhãn cột mà SQL trả về. Không sửa property dựa trên lược đồ bảng nếu statement đã đổi alias hoặc tạo cột tính toán khác.

## 14. Các lỗi thường gặp

| Lỗi | Nguyên nhân điển hình | Cách điều chỉnh |
| --- | --- | --- |
| Có object nhưng field null | Alias/property không khớp | Dùng alias đúng hoặc resultMap tường minh |
| Dùng resultType List | Nhầm collection với kiểu phần tử | Khai báo DTO/scalar của từng phần tử |
| Điền tên lớp vào resultMap | Nhầm tên kiểu với id ánh xạ | Tham chiếu đúng result map đã đăng ký |
| Cùng cột id trong JOIN | Nhãn cột không phân biệt vai trò | Alias riêng và ánh xạ rõ |
| Collection mất phần tử | Khóa nhận diện con không đúng | Dùng id thực tế, xét khóa ghép khi cần |
| Có phần tử con toàn null | LEFT JOIN chưa được kiểm soát | Kiểm tra notNullColumn và dữ liệu nhận diện |
| Map khóa khác kỳ vọng | Giả định tự đổi nhãn cột thành tên API | Chốt alias và kiểm tra cấu trúc Map |
| Kết quả một đối tượng nhưng nhiều cha | SQL không bảo đảm cardinality phù hợp | Sửa điều kiện hoặc trả danh sách đúng hợp đồng |
| Chuyển sang resultMap mà SQL vẫn sai | Lỗi nằm ở JOIN/aggregate/phạm vi dữ liệu | Sửa SQL trước, rồi xác minh ánh xạ |

Không bật auto-mapping rộng hơn chỉ để làm một truy vấn JOIN phức tạp tình cờ điền được dữ liệu. Với nhiều đối tượng và cột trùng vai trò, ánh xạ rõ giúp giảm việc một cột bị gán vào sai đối tượng.

## 15. Quy trình lựa chọn cho một SELECT mới

1. Viết ra kiểu Java mà caller cần, gồm cả số lượng kết quả và khả năng null.
2. Xác định SQL trả scalar, dòng phẳng hay tập dòng cần ghép thành đồ thị đối tượng.
3. Đặt alias rõ và chọn đúng cột, tránh SELECT * khi hợp đồng cần ổn định.
4. Với scalar hoặc DTO phẳng khớp tên, cân nhắc resultType.
5. Với khác biệt tên quan trọng, constructor, association, collection hoặc TypeHandler riêng, dùng resultMap phù hợp.
6. Chốt khóa nhận diện cho các ánh xạ lồng nhau.
7. Kiểm thử dữ liệu thiếu, null, nhiều phần tử và cardinality của phương thức.
8. Quan sát số SQL và khối lượng dữ liệu trước khi tối ưu cache, fetch size hoặc chiến lược tải.

Dùng lại resultMap khi các statement thật sự trả cùng hợp đồng cột và cùng cấu trúc Java. Nếu một truy vấn chỉ phục vụ danh sách gọn và truy vấn khác phục vụ chi tiết nhiều cấp, hai DTO/resultMap riêng thường giúp trách nhiệm rõ hơn.

## 16. Bài thực hành và câu hỏi tự kiểm tra

Trong dự án thử:

1. Viết COUNT và SUM, kiểm tra trường hợp bảng không có dữ liệu.
2. Ánh xạ OrderSummary bằng resultType với alias, rồi bằng resultMap tường minh.
3. Giữ cùng dữ liệu đầu vào và đối chiếu giá trị của hai cách.
4. Thử Map theo dòng, quan sát tên khóa và giá trị null thực tế.
5. Tạo một đơn có hai dòng hàng và ánh xạ OrderDetails bằng collection.
6. Thử đơn chưa có dòng hàng cùng phân trang nhiều đơn để kiểm tra hình dạng đầy đủ.

Sau đó trả lời:

- Vì sao List<OrderSummary> không dẫn đến resultType bằng List?
- Một JOIN có bắt buộc dùng association không?
- Vì sao cột full_name không tự trở thành customerName chỉ nhờ chuyển snake_case?
- Khi nào constructor mapping giúp hợp đồng rõ hơn auto-mapping?
- Vì sao thông tin id ở collection ảnh hưởng số phần tử Java?
- ResultMap có tự khôi phục phần dữ liệu bị LIMIT cắt không?
- resultType map khác Map được tổ chức theo id như thế nào?
- Kiểm thử nào chứng minh kết quả đúng hình dạng thay vì chỉ khác null?

Chọn resultType hay resultMap là lựa chọn cách diễn đạt hợp đồng giữa SQL và Java. Khi hình dạng dữ liệu, tên cột, kiểu và số lượng đối tượng được mô tả rõ, các câu lệnh đọc trong MyBatis dễ kiểm thử và tiếp tục tích hợp nhất quán với SQL động, TypeHandler, giao dịch, cache, batch và Spring Boot.