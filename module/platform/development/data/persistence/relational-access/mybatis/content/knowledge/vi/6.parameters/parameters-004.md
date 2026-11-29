# Truyền nhiều đối số bằng @Param

## 1. Vì sao nhiều đối số cần một hợp đồng tên rõ ràng?

Trong module MYBATIS, ứng dụng chủ động viết SQL và sử dụng MyBatis để ánh xạ tham số, kết quả về đối tượng Java. Khi một phương thức Mapper nhận nhiều đối số, phần SQL cần biết giá trị nào tương ứng với khách hàng, trạng thái, giới hạn kết quả hoặc một đối tượng điều kiện.

Java phân biệt đối số theo vị trí và kiểu trong chữ ký phương thức. SQL của MyBatis lại thường truy cập chúng qua tên như `#{customerId}` hoặc `#{filter.status}`. Annotation `@Param` tạo hợp đồng tên tường minh giữa hai phía.

```java
import org.apache.ibatis.annotations.Param;

List<OrderSummary> findByCustomer(
        @Param("customerId") long customerId,
        @Param("status") String status);
```

XML tương ứng có thể dùng:

```xml
WHERE customer_id = #{customerId}
  AND status = #{status}
```

Bài học thuộc chương **Tham số**, tập trung vào cách đặt tên, hình dạng parameter object, tham số lồng nhau, collection và những lỗi binding thường gặp. Các cơ chế TypeHandler, SQL động, giao dịch và batch chỉ được liên hệ ở mức cần thiết để hiểu đúng hợp đồng tham số.

Sau bài học, bạn có thể:

- Dùng đúng `org.apache.ibatis.annotations.Param` trên các đối số Mapper.
- Viết placeholder và biểu thức SQL động theo tên đã khai báo.
- Truyền JavaBean và danh sách trong cùng một phương thức.
- Quy định rõ ý nghĩa của `null` và danh sách rỗng.
- Chẩn đoán lỗi tên tham số mà không nhầm với lỗi SQL hoặc kiểu JDBC.

## 2. @Param đặt tên cho đối số như thế nào?

Xét chữ ký:

```java
int changeStatus(
        @Param("orderId") long orderId,
        @Param("expectedStatus") String expectedStatus,
        @Param("newStatus") String newStatus);
```

Khi gọi:

```java
mapper.changeStatus(101L, "NEW", "PAID");
```

MyBatis chuẩn hóa các đối số thành một parameter object có thể truy cập theo tên. Về mặt khái niệm:

```text
orderId        → 101L
expectedStatus → "NEW"
newStatus      → "PAID"
```

Đây là mô hình để hiểu việc binding, không phải yêu cầu ứng dụng tự tạo thêm map trước mỗi lời gọi Mapper. Mapper proxy thực hiện bước chuẩn hóa đó.

```mermaid
flowchart LR
    A[Đối số của phương thức Java] --> B[Tên từ annotation Param]
    B --> C[Parameter object của lời gọi]
    C --> D[SQL động và đường dẫn tham số]
    D --> E[ParameterHandler và TypeHandler]
    E --> F[Giá trị được ràng buộc vào JDBC]
```

Trong XML:

```xml
<update id="changeStatus">
  UPDATE purchase_order
  SET status = #{newStatus,jdbcType=VARCHAR}
  WHERE id = #{orderId,jdbcType=BIGINT}
    AND status = #{expectedStatus,jdbcType=VARCHAR}
</update>
```

Tên biến Java có thể khác tên annotation:

```java
int changeStatus(
        @Param("orderId") long id,
        @Param("expectedStatus") String before,
        @Param("newStatus") String after);
```

XML vẫn dùng `orderId`, `expectedStatus`, `newStatus`. Nếu đổi giá trị annotation mà không đổi XML, hợp đồng bị lệch dù Java vẫn có thể biên dịch.

### Dùng đúng annotation

`@Param` cần import từ MyBatis:

```java
import org.apache.ibatis.annotations.Param;
```

Các annotation của Spring MVC để đọc query parameter hoặc request body không thay thế chức năng này. Bước HTTP và bước binding SQL nằm ở hai lớp khác nhau.

## 3. Tại sao không chỉ dựa vào tên tham số Java?

MyBatis có cơ chế sử dụng tên tham số thực tế theo cấu hình và metadata biên dịch. Việc tên Java có được giữ trong bytecode phụ thuộc cách build, chẳng hạn tùy chọn `-parameters` của trình biên dịch.

Nếu không có một hợp đồng tường minh, SQL có thể phải dựa vào các tên tổng quát như `param1`, `param2` hoặc tên do cơ chế phản chiếu cung cấp. Mã chạy ở IDE không bảo đảm tên phản chiếu sẽ giống khi build trên một môi trường khác.

Với nhiều đối số nghiệp vụ, `@Param` giúp:

- XML có tên ổn định và dễ hiểu.
- Không cần suy đoán các tên theo vị trí khi đọc lỗi.
- Thay đổi tên biến Java không vô tình đổi hợp đồng SQL.
- Giảm phụ thuộc vào tùy chọn lưu tên tham số của quá trình biên dịch.

MyBatis có thể cung cấp thêm các alias tổng quát như `param1`, `param2`, nhưng không nên dùng chúng thay cho những tên nghiệp vụ đã có. Cũng không chọn chính các tên đó làm tên annotation nếu không có nhu cầu đặc biệt, vì dễ tạo sự chồng lấn khó đọc.

### Tránh chỉ đặt tên một phần

```java
// Khó duy trì: chỉ một đối số có tên tường minh.
List<OrderSummary> find(
        @Param("customerId") long customerId,
        String status,
        int limit);
```

Phương thức này vẫn có thể được MyBatis xử lý, nhưng tên của những đối số còn lại phụ thuộc cơ chế phân giải tham số. Nên đặt tên cho toàn bộ đối số dữ liệu của một phương thức có nhiều đầu vào:

```java
List<OrderSummary> find(
        @Param("customerId") long customerId,
        @Param("status") String status,
        @Param("limit") int limit);
```

## 4. Quy tắc đặt tên

### 4.1. Tên là khóa hợp đồng với XML

Với `@Param("customerId")`, dùng đúng `customerId` trong placeholder và biểu thức. Không đồng nhất quy tắc alias kiểu Java không phân biệt hoa/thường với khóa tham số: những khóa như `customerId` và `CustomerId` không phải hai cách viết an toàn để dùng thay nhau.

Ưu tiên tên có ý nghĩa như `orderId`, `expectedStatus`, `newStatus`, `filter`, `ids`, `limit`. Tránh các tên `a`, `b`, `x` khi chúng che mất vai trò dữ liệu.

Dùng tên đơn giản giống một định danh Java, không đưa dấu chấm vào tên annotation để giả lập đường dẫn lồng nhau. Dấu chấm trong `filter.status` nên biểu diễn truy cập thuộc tính `status` của đối tượng dưới khóa `filter`.

### 4.2. Mỗi đối số cần tên riêng

```java
// Sai thiết kế: hai đầu vào dùng cùng một tên hợp đồng.
int changeStatus(
        @Param("id") long orderId,
        @Param("status") String expectedStatus,
        @Param("status") String newStatus);
```

Hai giá trị khác nhau không nên được đặt chung một khóa. Việc hình thành map tham số có thể làm một giá trị ghi đè giá trị khác thay vì luôn báo lỗi ngay tại bootstrap.

Đặt tên `expectedStatus` và `newStatus` giúp SQL diễn đạt rõ điều kiện cũ và giá trị mới.

### 4.3. Tránh tên ngữ cảnh nội bộ

Không chọn các tên như `_parameter`, `_databaseId` để đặt cho dữ liệu nghiệp vụ. SQL động có những biến ngữ cảnh riêng; dùng tên nghiệp vụ rõ ràng giúp tránh nhầm lẫn hoặc chồng lấn.

Với `<foreach>`, cũng nên phân biệt tên collection và tên phần tử, chẳng hạn `ids` và `id`, hoặc `orders` và `order`.

## 5. JavaBean có @Param và đường dẫn lồng nhau

Giả sử có đối tượng `OrderFilter` chứa `status`, `minTotal`:

```java
List<OrderSummary> findByCustomer(
        @Param("customerId") long customerId,
        @Param("filter") OrderFilter filter,
        @Param("limit") int limit);
```

XML phải truy cập theo cấu trúc:

```text
customerId
filter.status
filter.minTotal
limit
```

Ví dụ:

```xml
<if test="filter != null and filter.status != null">
  AND status = #{filter.status,jdbcType=VARCHAR}
</if>
```

Nếu viết `#{status}` trong khi chỉ có đối tượng được bọc dưới `filter`, MyBatis không có lý do để tự tìm mọi đối số rồi lấy thuộc tính trùng tên.

### Một JavaBean đơn không có @Param

```java
List<OrderSummary> search(OrderFilter filter);
```

Với đầu vào JavaBean đơn thông thường, XML có thể đọc trực tiếp `#{status}`. Tên biến Java `filter` không tự tạo một lớp bọc tên `filter` trong parameter object.

Khi đổi sang:

```java
List<OrderSummary> search(@Param("filter") OrderFilter filter);
```

XML phải xét cấu trúc được bọc, chẳng hạn `#{filter.status}`. Ngay cả với một đối số, việc thêm `@Param` vẫn có thể thay đổi đường dẫn mà SQL nhìn thấy.

### parameterType không khai báo tên từng đối số

`parameterType` là thông tin kiểu cho parameter object của statement, không phải một danh sách tên đối số Java. Với nhiều đối số được bọc theo `@Param`, không mô tả toàn bộ đầu vào như thể gốc chỉ là một `OrderFilter`.

Trong nhiều Mapper kiểu này, có thể bỏ `parameterType` để MyBatis xử lý theo đầu vào thực tế, hoặc dùng khai báo phù hợp khi có lý do rõ ràng. Không dùng:

```xml
<!-- Không hợp lệ để mô tả nhiều đối số. -->
<select id="find" parameterType="long,String,int">
  ...
</select>
```

Đối số đã có kiểu ở chữ ký Java; TypeHandler và metadata tham số tham gia chuyển sang JDBC. Alias kiểu Java hay `parameterType` không tự tạo thêm các khóa `@Param`.

## 6. Null, kiểu dữ liệu và điều kiện SQL

### 6.1. @Param không thay validation

Annotation đặt tên, không bảo đảm ID dương, limit trong khoảng cho phép, trạng thái thuộc tập hợp lệ hoặc filter không `null`. Những quy tắc đó cần được kiểm tra ở lớp phù hợp của ứng dụng.

Nếu `null` nghĩa là bỏ qua bộ lọc, thể hiện bằng SQL động:

```xml
<if test="filter != null and filter.minTotal != null">
  AND total_amount &gt;= #{filter.minTotal,jdbcType=DECIMAL}
</if>
```

Nếu `null` là đầu vào không hợp lệ, từ chối trước khi gọi Mapper thay vì âm thầm bỏ điều kiện.

### 6.2. null không tự biến phép bằng thành IS NULL

```xml
AND status = #{status,jdbcType=VARCHAR}
```

Truyền `null` không làm MyBatis đổi SQL thành `status IS NULL`. Theo ngữ nghĩa SQL, so sánh với `NULL` không tương đương `IS NULL`. Nếu cần tìm dữ liệu null, thiết kế nhánh SQL hoặc tham số biểu đạt ý định rõ ràng.

### 6.3. jdbcType và TypeHandler có vai trò riêng

Ví dụ:

```xml
#{newStatus,jdbcType=VARCHAR}
#{filter.minTotal,jdbcType=DECIMAL}
```

`jdbcType` mô tả kiểu JDBC khi ràng buộc, đặc biệt hữu ích khi giá trị có thể null và driver cần kiểu rõ ràng. `@Param` chỉ cung cấp tên; nó không tự chọn chiến lược chuyển đổi cho mọi kiểu dữ liệu nghiệp vụ.

Nếu đối số là enum hoặc kiểu tùy biến, cần có cách chuyển đổi phù hợp qua handler hoặc thiết kế ánh xạ. Đặt tên annotation giống tên cột không thay thế việc đó.

### 6.4. Boolean false và số zero vẫn là giá trị

Với bộ lọc `Boolean active`, điều kiện `<if test="active">` chỉ đúng khi giá trị là true. Nếu false cũng cần được dùng làm bộ lọc, kiểm tra `active != null` rồi ràng buộc giá trị.

Tương tự, không coi mọi số zero là vắng mặt nếu nghiệp vụ cho phép zero. Hợp đồng tham số phải phân biệt dữ liệu thực với tín hiệu bỏ qua điều kiện.

## 7. Ví dụ: khách hàng, bộ lọc và giới hạn kết quả

Ví dụ sau dùng PostgreSQL. Các đoạn mã tạo thành hợp đồng Mapper cùng XML tương ứng; để thực thi trong ứng dụng thực hành riêng, cần MyBatis, JDBC driver và factory có DataSource phù hợp.

### 7.1. Schema và dữ liệu

```sql
CREATE TABLE purchase_order (
    id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    status VARCHAR(30) NOT NULL,
    total_amount NUMERIC(18, 2) NOT NULL
);

INSERT INTO purchase_order (id, customer_id, status, total_amount)
VALUES
    (101, 7, 'NEW', 120000.00),
    (102, 7, 'PAID', 350000.00),
    (103, 9, 'PAID', 500000.00);
```

### 7.2. Đối tượng điều kiện

```java
package example.mybatis;

import java.math.BigDecimal;

public class OrderFilter {
    private String status;
    private BigDecimal minTotal;

    public String getStatus() {
        return status;
    }

    public void setStatus(String status) {
        this.status = status;
    }

    public BigDecimal getMinTotal() {
        return minTotal;
    }

    public void setMinTotal(BigDecimal minTotal) {
        this.minTotal = minTotal;
    }
}
```

Trong hợp đồng ví dụ, `filter=null` hoặc một thuộc tính filter là null nghĩa là không áp dụng phần lọc tùy chọn đó. Điều kiện customer ID luôn bắt buộc.

### 7.3. Đối tượng kết quả

```java
package example.mybatis;

import java.math.BigDecimal;

public class OrderSummary {
    private Long id;
    private Long customerId;
    private String status;
    private BigDecimal totalAmount;

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public Long getCustomerId() {
        return customerId;
    }

    public void setCustomerId(Long customerId) {
        this.customerId = customerId;
    }

    public String getStatus() {
        return status;
    }

    public void setStatus(String status) {
        this.status = status;
    }

    public BigDecimal getTotalAmount() {
        return totalAmount;
    }

    public void setTotalAmount(BigDecimal totalAmount) {
        this.totalAmount = totalAmount;
    }
}
```

### 7.4. Mapper interface

```java
package example.mybatis;

import java.util.List;
import org.apache.ibatis.annotations.Param;

public interface OrderMapper {
    List<OrderSummary> findByCustomer(
            @Param("customerId") long customerId,
            @Param("filter") OrderFilter filter,
            @Param("limit") int limit);

    List<OrderSummary> findByIdsForCustomer(
            @Param("customerId") long customerId,
            @Param("ids") List<Long> ids);

    int changeStatus(
            @Param("orderId") long orderId,
            @Param("expectedStatus") String expectedStatus,
            @Param("newStatus") String newStatus);
}
```

Ba phương thức thể hiện ba tình huống: scalar cùng JavaBean, scalar cùng collection và nhiều scalar có cùng kiểu Java nhưng khác vai trò. Tên annotation làm rõ từng vai trò thay vì để SQL dựa vào vị trí.

### 7.5. Mapper XML đầy đủ

Đặt file ở `mapper/OrderMapper.xml` trên classpath:

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="example.mybatis.OrderMapper">
  <resultMap id="orderSummaryMap" type="example.mybatis.OrderSummary">
    <id property="id" column="id"/>
    <result property="customerId" column="customer_id"/>
    <result property="status" column="status"/>
    <result property="totalAmount" column="total_amount"/>
  </resultMap>

  <sql id="summaryColumns">
    id, customer_id, status, total_amount
  </sql>

  <select id="findByCustomer" resultMap="orderSummaryMap">
    SELECT <include refid="summaryColumns"/>
    FROM purchase_order
    WHERE customer_id = #{customerId,jdbcType=BIGINT}
    <if test="filter != null and filter.status != null">
      AND status = #{filter.status,jdbcType=VARCHAR}
    </if>
    <if test="filter != null and filter.minTotal != null">
      AND total_amount &gt;= #{filter.minTotal,jdbcType=DECIMAL}
    </if>
    ORDER BY id
    LIMIT #{limit,jdbcType=INTEGER}
  </select>

  <select id="findByIdsForCustomer" resultMap="orderSummaryMap">
    SELECT <include refid="summaryColumns"/>
    FROM purchase_order
    WHERE customer_id = #{customerId,jdbcType=BIGINT}
    <choose>
      <when test="ids != null and ids.size() > 0">
        AND id IN
        <foreach collection="ids" item="id"
                 open="(" separator="," close=")">
          #{id,jdbcType=BIGINT}
        </foreach>
      </when>
      <otherwise>
        AND 1 = 0
      </otherwise>
    </choose>
    ORDER BY id
  </select>

  <update id="changeStatus">
    UPDATE purchase_order
    SET status = #{newStatus,jdbcType=VARCHAR}
    WHERE id = #{orderId,jdbcType=BIGINT}
      AND status = #{expectedStatus,jdbcType=VARCHAR}
  </update>
</mapper>
```

Trong cấu hình MyBatis core đã có environment/DataSource, đăng ký tài nguyên bằng:

```xml
<mappers>
  <mapper resource="mapper/OrderMapper.xml"/>
</mappers>
```

Ví dụ dùng tên lớp đầy đủ cho result map để không cần thêm cấu hình alias. `@Param` không liên quan đến việc tên lớp kết quả có dùng alias hay không.

### 7.6. Gọi Mapper

```java
OrderFilter filter = new OrderFilter();
filter.setStatus("PAID");
filter.setMinTotal(new java.math.BigDecimal("200000.00"));

try (org.apache.ibatis.session.SqlSession session = factory.openSession()) {
    OrderMapper mapper = session.getMapper(OrderMapper.class);
    java.util.List<OrderSummary> orders = mapper.findByCustomer(7L, filter, 20);

    for (OrderSummary order : orders) {
        System.out.println(order.getId() + ": " + order.getTotalAmount());
    }
}
```

`factory` là `SqlSessionFactory` đã được ứng dụng khởi tạo. Với dữ liệu mẫu và không có thay đổi khác, truy vấn trên trả đơn `102`, không trả đơn `103` vì khác khách hàng.

Về mặt logic, SQL và thứ tự giá trị là:

```sql
SELECT id, customer_id, status, total_amount
FROM purchase_order
WHERE customer_id = ?
  AND status = ?
  AND total_amount >= ?
ORDER BY id
LIMIT ?
```

```text
1 → 7L
2 → "PAID"
3 → BigDecimal("200000.00")
4 → 20
```

Thứ tự JDBC được xác định bởi SQL sau khi xử lý động, không phải một quy tắc rằng vị trí đối số Java luôn bằng vị trí placeholder. Đối số `filter` còn cung cấp nhiều thuộc tính, nên không thể ánh xạ một đối số thành đúng một vị trí JDBC trong mọi trường hợp.

Nếu truyền `filter=null`, hai điều kiện tùy chọn được bỏ nhưng điều kiện customer vẫn giữ. Lớp gọi cần kiểm tra customer ID hợp lệ và giới hạn kết quả, chẳng hạn limit từ 1 đến 100 theo hợp đồng ví dụ.

## 8. Collection có @Param và foreach

Trong `findByIdsForCustomer`, `@Param("ids")` đặt tên collection cho XML:

```xml
<foreach collection="ids" item="id"
         open="(" separator="," close=")">
  #{id,jdbcType=BIGINT}
</foreach>
```

- `ids`: tên đầu vào chứa danh sách.
- `id`: tên một phần tử tại mỗi lượt lặp.
- `#{id}`: giá trị được ràng buộc cho phần tử đó.

Ví dụ gọi:

```java
List<OrderSummary> orders = mapper.findByIdsForCustomer(
        7L, java.util.Arrays.asList(101L, 103L));
```

Với dữ liệu mẫu, chỉ đơn `101` được trả vì `103` không thuộc khách hàng `7`. Điều kiện phạm vi vẫn nằm trong SQL; danh sách ID không tự loại bỏ điều kiện bắt buộc khác.

### Không mặc định tên list khi đã đặt tên ids

Một collection đơn không có `@Param` có thể được MyBatis bọc theo những tên quy ước như `collection` hoặc `list`, tùy loại đầu vào và đường xử lý. Khi đặt `@Param("ids")`, dùng tên tường minh đó trong `collection`.

Không suy ra rằng mọi collection có annotation vẫn chắc chắn được truy cập bằng tên `list`. Annotation công bố hợp đồng mà XML nên sử dụng.

### Quy định rõ danh sách rỗng

Trong ví dụ, danh sách null hoặc rỗng dẫn đến `AND 1 = 0`, tức không trả dòng nào. Cách này tránh cả SQL `IN ()` không hợp lệ và việc vô tình bỏ điều kiện ID rồi đọc toàn bộ đơn của khách hàng.

Nếu nghiệp vụ muốn từ chối null/rỗng, có thể kiểm tra trước khi gọi Mapper. Điều quan trọng là chọn ý nghĩa có chủ đích, không để hành vi xuất phát ngẫu nhiên từ một nhánh `<if>`.

Cũng cần quyết định có chấp nhận phần tử null, ID trùng và danh sách rất lớn không. `@Param` không kiểm tra các điều kiện này và không vượt qua giới hạn số tham số của database. Danh sách lớn có thể cần chia lô hoặc một chiến lược truy vấn khác phù hợp.

### Tham số bổ sung trong SQL động

Khi xử lý `<foreach>`, MyBatis có thể tạo các tham số bổ sung và tên nội bộ cho phần tử. Khi xem parameter mappings của `BoundSql`, không phụ thuộc vào một dạng tên nội bộ cụ thể.

`ParameterHandler` biết cách phối hợp các tham số bổ sung với parameter object gốc. Không kết luận lỗi chỉ vì một tên nội bộ không phải getter trên `OrderFilter` hoặc khóa do bạn tự thêm vào map.

## 9. Tham số đặc biệt và giới hạn của annotation

### 9.1. RowBounds và ResultHandler

`RowBounds` và `ResultHandler` là những loại tham số đặc biệt của MyBatis, không được xử lý như đối số dữ liệu thông thường trong cơ chế đặt tên để ràng buộc SQL.

Không dùng chúng để truyền một giá trị mà SQL cần đọc bằng `#{...}`. Nếu SQL viết `LIMIT #{limit}`, hãy công bố `limit` như một đối số dữ liệu hoặc thuộc tính criteria phù hợp.

`RowBounds` cũng không có nghĩa MyBatis core luôn tự chèn `LIMIT/OFFSET` vào SQL. Cần phân biệt cơ chế giới hạn kết quả của API với việc phân trang vật lý qua SQL hoặc plugin.

### 9.2. @Param không thay đổi namespace và statement ID

Một phương thức `OrderMapper.findByCustomer` vẫn cần statement có ID phù hợp trong cấu hình. Annotation trên đối số không tự đăng ký SQL, không sửa namespace XML và không phân biệt được hai phương thức overload có cùng tên statement.

Nếu lỗi là thiếu statement, sửa tên `@Param` không giải quyết vấn đề nạp Mapper.

### 9.3. @Param không biến dữ liệu thành tên cột

```xml
ORDER BY #{sortColumn}
```

Placeholder trên ràng buộc một giá trị, không biến chuỗi thành định danh cột. Dùng `${sortColumn}` với chuỗi không kiểm soát lại có nguy cơ chèn SQL.

Nếu cần sắp xếp động, thiết kế tập lựa chọn được kiểm soát ở ứng dụng và chọn nhánh SQL tương ứng. Tên annotation không phải cơ chế xác thực định danh SQL.

## 10. Cập nhật, khóa sinh tự động và giao dịch

### 10.1. Nhiều chuỗi cần tên phân biệt

`changeStatus` dùng hai giá trị String nhưng có vai trò khác nhau: trạng thái mong đợi và trạng thái mới. Với lời gọi:

```java
int changed = mapper.changeStatus(101L, "NEW", "PAID");
```

trong chế độ thực thi cập nhật thông thường, `1` cho biết một dòng khớp ID và trạng thái mong đợi đã được tác động. `0` chỉ cho biết không có dòng khớp cả hai điều kiện; không đủ để kết luận chắc chắn đơn không tồn tại hay trạng thái đã thay đổi.

Các quy tắc chuyển trạng thái hợp lệ phải được kiểm tra theo nghiệp vụ. Annotation chỉ làm rõ tham số nào được dùng ở vị trí nào của SQL.

### 10.2. DTO bọc tên và keyProperty

Giả sử một insert nhận một đối tượng được bọc:

```java
int insert(@Param("order") NewOrder order);
```

Đây là chữ ký minh họa; `NewOrder` là DTO của ứng dụng có thuộc tính nhận ID. Nếu cấu hình generated keys, đường dẫn có thể cần:

```xml
<insert id="insert" useGeneratedKeys="true" keyProperty="order.id">
  INSERT INTO purchase_order (customer_id, status, total_amount)
  VALUES (#{order.customerId}, #{order.status}, #{order.totalAmount})
</insert>
```

Đoạn insert minh họa giả định database có cơ chế sinh ID, khác bảng ví dụ đầu bài chỉ khai báo khóa chính. Muốn chạy nó phải chuẩn bị schema sinh khóa phù hợp.

Cả placeholder và `keyProperty` cần xét lớp bọc `order`. Không sao chép `keyProperty="id"` từ hợp đồng không bọc sang mọi Mapper nhiều đối số rồi kỳ vọng MyBatis luôn suy ra đích nhận.

Giá trị `int` trả về vẫn là kết quả cập nhật, không phải ID mới. Khóa được gán về đối tượng theo cơ chế đã cấu hình.

### 10.3. Annotation không mở hoặc commit giao dịch

`@Param` không thay đổi vòng đời session, auto-commit hay quy tắc rollback. Với Java thuần, đơn vị công việc cần commit/rollback rõ ràng khi thay đổi dữ liệu. Với Spring Boot, để cơ chế tích hợp và giao dịch Spring quản lý theo cấu hình đã chọn.

Executor BATCH cũng không bị thay đổi bởi annotation. Giá trị số dòng hoặc generated keys có thể chưa sẵn sàng ngay sau từng lời gọi được gom batch; hợp đồng sử dụng kết quả cần xét thời điểm flush/commit.

## 11. Gọi statement ID trực tiếp và khảo sát BoundSql

### 11.1. Session trực tiếp cần đầu vào đúng cấu trúc

Mapper proxy biết các annotation để đóng gói đối số. Khi gọi session bằng ID, ứng dụng phải tự tạo parameter object mà XML hiểu:

```java
java.util.Map<String, Object> parameters = new java.util.HashMap<>();
parameters.put("customerId", 7L);
parameters.put("filter", filter);
parameters.put("limit", 20);

List<OrderSummary> orders = session.selectList(
        "example.mybatis.OrderMapper.findByCustomer", parameters);
```

Dùng `HashMap` cho phép giữ khóa `filter` với giá trị null theo hợp đồng ví dụ. Một số tiện ích tạo map bất biến không chấp nhận null; đó là quy tắc của Java collection, không phải một cơ chế mới của MyBatis.

Không cần thêm những tên tổng quát mà SQL không dùng. Cần bảo đảm các đường dẫn `customerId`, `filter.status`, `filter.minTotal`, `limit` được giải quyết đúng.

### 11.2. Xem SQL mà chưa gọi JDBC

Với factory đã có cấu hình, có thể khảo sát metadata:

```java
org.apache.ibatis.mapping.MappedStatement statement =
        factory.getConfiguration().getMappedStatement(
                "example.mybatis.OrderMapper.findByCustomer");

org.apache.ibatis.mapping.BoundSql boundSql =
        statement.getBoundSql(parameters);

System.out.println(boundSql.getSql());
for (org.apache.ibatis.mapping.ParameterMapping mapping
        : boundSql.getParameterMappings()) {
    System.out.println(mapping.getProperty() + ": " + mapping.getJdbcType());
}
```

Đoạn này hữu ích để xem điều kiện động và đường dẫn tham số. Nó không chứng minh SQL được database chấp nhận hoặc mọi TypeHandler sẽ xử lý dữ liệu thật đúng.

Khi có `<foreach>`, một phần thông tin còn nằm trong additional parameters của `BoundSql`. Không viết bộ chẩn đoán chỉ đọc map gốc rồi báo mọi tên nội bộ là không tồn tại.

Không ghi toàn bộ giá trị tham số ra log theo mặc định. Tên statement, SQL có placeholder và tên mapping thường đã đủ giúp khoanh vùng trước khi cần xem dữ liệu cụ thể.

## 12. Lỗi binding thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Báo parameter `status` không tồn tại | Đã bọc JavaBean dưới `filter` | Dùng `filter.status` theo đúng cấu trúc |
| Báo không có getter cho `filter` | JavaBean đơn chưa bọc nhưng XML giả định có lớp bọc | Thống nhất chữ ký và đường dẫn XML |
| Một biến có giá trị khác mong đợi | Hai đối số dùng trùng tên `@Param` | Đặt tên riêng theo vai trò |
| IDE chạy, bản build khác lỗi tên | Phụ thuộc tên phản chiếu hoặc tùy chọn biên dịch | Đặt tên tường minh cho đối số dữ liệu |
| `<foreach>` không tìm thấy `list` | Đối số được đặt tên `ids` | Dùng `collection="ids"` |
| Danh sách rỗng làm SQL sai | Sinh `IN ()` hoặc bỏ điều kiện ngoài ý muốn | Quy định nhánh rỗng và viết SQL tương ứng |
| So sánh null không trả kết quả mong đợi | Dùng `= #{value}` với null | Thiết kế `IS NULL` hoặc bỏ điều kiện theo hợp đồng |
| Có lỗi JDBC kiểu dữ liệu | Tên đúng nhưng handler/kiểu JDBC không phù hợp | Kiểm tra giá trị, jdbcType và TypeHandler |
| Thiếu statement | XML/namespace/ID chưa khớp | Kiểm tra đăng ký Mapper, không chỉ annotation |
| Mapper chạy được, gọi chuỗi lỗi tham số | Parameter object trực tiếp có hình dạng khác | Tạo map/DTO phù hợp với XML thực tế |

Thông báo binding thường cho biết các tên tham số đang có. Đối chiếu những tên đó với annotation và XML trước khi thay đổi cấu hình tổng.

Không chuyển từ `#{...}` sang `${...}` để né lỗi không tìm thấy tham số. Cách thay thế chuỗi không sửa hợp đồng tên và còn thay đổi tính chất ràng buộc SQL.

Không bắt exception rồi tự trả danh sách rỗng để che lỗi binding. Danh sách rỗng là một kết quả nghiệp vụ hợp lệ, còn không giải quyết được tham số là lỗi hợp đồng cần được sửa.

## 13. Quy ước duy trì khi Mapper phát triển

Khi một phương thức có vài giá trị độc lập, đặt tên bằng `@Param` là rõ ràng. Khi danh sách bộ lọc ngày càng dài, gom chúng vào một đối tượng criteria có ý nghĩa, rồi đặt tên cho criteria nếu nó đi cùng các đối số khác.

Ví dụ `customerId`, `filter`, `limit` dễ theo dõi hơn một phương thức có hàng chục scalar. Tuy nhiên, không gom mọi thứ vào map chỉ để giảm số annotation mà làm mất thông tin kiểu.

Khi refactor, xem giá trị annotation như một phần giao diện với XML. Đổi tên biến Java có thể an toàn nếu giữ annotation, nhưng đổi annotation, cấu trúc DTO hoặc getter cần cập nhật các placeholder, biểu thức động và keyProperty liên quan.

Nếu cùng một bộ tham số được sử dụng ở nhiều phương thức, cân nhắc một DTO chung có hợp đồng ổn định. Không tái sử dụng DTO ghi dữ liệu quá lớn cho truy vấn chỉ cần vài điều kiện, vì giá trị null và thuộc tính không dùng dễ gây nhầm.

Alias kiểu Java, result map, TypeHandler và `@Param` giải quyết các phần khác nhau của bài toán ánh xạ. Giữ từng hợp đồng rõ ràng giúp việc cấu hình, kiểm thử và tối ưu SQL dễ khoanh vùng hơn.

## 14. Bài tập thực hành

1. Áp dụng Mapper của ví dụ trong ứng dụng thử nghiệm và gọi `findByCustomer(7L, filter, 20)` với trạng thái `PAID`, số tiền tối thiểu `200000.00`. Giải thích từng placeholder nhận giá trị nào.
2. Lần lượt truyền filter null, filter chỉ có status và filter chỉ có minTotal. Xác nhận điều kiện customer vẫn luôn tồn tại.
3. Đổi riêng giá trị annotation `customerId` thành tên khác nhưng chưa đổi XML để quan sát lỗi binding, rồi sửa đồng bộ.
4. Dùng danh sách `[101, 103]`, danh sách rỗng và null cho `findByIdsForCustomer`. Giải thích vì sao không có đơn của khách hàng khác lọt vào kết quả và vì sao nhánh rỗng không đọc toàn bộ dữ liệu.
5. Chuyển một JavaBean đơn không annotation sang `@Param("filter")`, cập nhật đường dẫn XML và nêu rõ parameter object thay đổi ở đâu.
6. Thực hiện một lời gọi trực tiếp bằng statement ID với map tương đương. Tạo `BoundSql` để đối chiếu SQL và parameter mappings trước khi kiểm tra với database.
7. Giải thích vì sao @Param không tự xử lý validation, chuyển enum tùy biến, giao dịch hay kết quả batch.

Bài làm đạt yêu cầu khi bạn có thể đọc một chữ ký Mapper và chỉ ra chính xác các tên gốc, đường dẫn thuộc tính và collection mà SQL được phép truy cập. Đó là nền tảng để viết tham số nhất quán khi học tiếp SQL động, TypeHandler và các thao tác dữ liệu phức tạp.