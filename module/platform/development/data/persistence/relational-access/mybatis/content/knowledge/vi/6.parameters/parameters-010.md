# Khai báo javaType, jdbcType và TypeHandler cho tham số

## 1. Ba thông tin cùng tham gia việc gán tham số

Khi gặp `#{totalAmount}`, MyBatis phải lấy giá trị từ đối tượng đầu vào rồi chọn cách gán nó vào JDBC statement. Tên property chỉ giải quyết việc tìm dữ liệu; việc dữ liệu được truyền xuống cơ sở dữ liệu như thế nào còn phụ thuộc kiểu và bộ chuyển đổi.

Trong chương **Tham số** của module **MYBATIS**, ba khái niệm cần tách rõ là:

- **javaType:** kiểu Java mà khai báo tham số mô tả, chẳng hạn `java.lang.String` hoặc `java.math.BigDecimal`.
- **jdbcType:** loại JDBC liên quan, chẳng hạn `VARCHAR`, `NUMERIC` hoặc `TIMESTAMP`.
- **TypeHandler:** thành phần thực hiện việc gán giá trị Java vào JDBC và có thể đọc giá trị JDBC về Java.

MyBatis cho phép ứng dụng chủ động viết SQL và ánh xạ dữ liệu nhất quán. Ba thông tin này làm rõ hợp đồng chuyển đổi tại từng vị trí tham số, đặc biệt khi dữ liệu có thể null, đầu vào là Map hoặc kiểu miền dữ liệu không lưu trực tiếp theo dạng mặc định.

Ví dụ đầy đủ:

```xml
#{customerNote, javaType=java.lang.String, jdbcType=VARCHAR}
```

Ví dụ có bộ chuyển đổi riêng:

```xml
#{status, javaType=com.example.domain.OrderStatus, jdbcType=VARCHAR,
  typeHandler=com.example.persistence.type.OrderStatusTypeHandler}
```

Không cần khai báo tất cả các thuộc tính ở mọi placeholder. Cần biết khi nào MyBatis đã suy ra đủ thông tin và khi nào khai báo tường minh giúp tránh mơ hồ hoặc đáp ứng hợp đồng lưu trữ.

## 2. Đường đi từ placeholder đến JDBC

```mermaid
flowchart TD
    A[Biểu thức tham số trong SQL] --> B[ParameterMapping]
    B --> C[Lấy giá trị từ đối tượng đầu vào]
    B --> D[Thông tin javaType, jdbcType và handler]
    C --> E[TypeHandler xử lý]
    D --> E
    E --> F{Giá trị có null?}
    F -->|Không| G[Gán bằng phương thức JDBC thích hợp]
    F -->|Có| H[Gán SQL NULL với loại JDBC phù hợp]
    G --> I[PreparedStatement thực thi]
    H --> I
```

Trong đường thực thi prepared statement thông thường, `#{...}` tạo placeholder `?` và một bản mô tả gán tham số. TypeHandler sử dụng các thao tác JDBC như `setString`, `setLong`, `setBigDecimal` hoặc thao tác khác phù hợp.

`jdbcType` là đầu vào cho việc chọn/xử lý kiểu; nó không tự tạo một câu SQL có phép ép kiểu. Chỉ viết `jdbcType=NUMERIC` không biến một chuỗi không hợp lệ thành số chính xác theo nghiệp vụ.

Tương tự, `javaType` trong XML mô tả kiểu được kỳ vọng; nó không tự biến object đầu vào sai kiểu thành object thuộc lớp đó.

## 3. Khi nào có thể để MyBatis suy ra kiểu?

Giả sử một JavaBean có các property:

```java
private Long id;
private String customerNote;
private BigDecimal totalAmount;
```

Khi MyBatis biết kiểu đầu vào và đọc được kiểu property, nhiều tham số thông thường có thể viết gọn:

```xml
WHERE id = #{id}
```

Hoặc:

```xml
VALUES (#{id}, #{totalAmount})
```

MyBatis có registry TypeHandler và các cơ chế suy ra kiểu từ khai báo hoặc giá trị thực tế. Vì thế, không cần lặp `javaType=java.lang.Long` ở mọi nơi chỉ vì cột là BIGINT.

Tuy nhiên, việc suy ra có thể ít rõ ràng hơn trong các trường hợp:

- Đầu vào là `Map<String, Object>` với value có kiểu khác nhau.
- Property được khai báo quá tổng quát như Object.
- Giá trị là null nên không có runtime class để quan sát.
- Có nhiều lựa chọn chuyển đổi cho cùng một kiểu Java.
- Kiểu miền dữ liệu cần cách lưu riêng, như enum lưu bằng mã một ký tự.

Khai báo tường minh đúng vị trí giúp mô tả ý định. Nó không thay thế kiểm tra đầu vào hoặc ràng buộc schema.

## 4. javaType mô tả kiểu Java của giá trị

### 4.1. Cú pháp

```xml
#{id, javaType=java.lang.Long}
#{totalAmount, javaType=java.math.BigDecimal}
```

Có thể dùng alias đã được MyBatis hỗ trợ hoặc đăng ký, nhưng tên đầy đủ giúp ví dụ dễ đọc mà không cần dựa vào một cấu hình alias ngoài bài.

`javaType` đặc biệt có ích với Map:

```java
Map<String, Object> values = new HashMap<>();
values.put("id", 101L);
values.put("totalAmount", new BigDecimal("120.50"));
values.put("customerNote", null);
```

Placeholder tương ứng có thể là:

```xml
#{totalAmount, javaType=java.math.BigDecimal, jdbcType=NUMERIC}
```

### 4.2. Khai báo kiểu không phải phép ép kiểu dữ liệu

Nếu Map chứa:

```java
values.put("totalAmount", "một trăm hai mươi");
```

thì thêm `javaType=java.math.BigDecimal` không tạo ra một BigDecimal hợp lệ. Handler được chọn có thể nhận object không đúng hợp đồng và gây lỗi chuyển đổi hoặc ép kiểu.

Chuyển dữ liệu đầu vào sang kiểu miền dữ liệu phù hợp trước khi gọi Mapper. Với số tiền, dùng BigDecimal được tạo theo quy tắc rõ ràng, ví dụ từ chuỗi thập phân hợp lệ, thay vì dựa vào một phép chuyển đổi mơ hồ trong SQL.

### 4.3. parameterType là một phạm vi khác

`parameterType` trên `<insert>` hoặc `<select>` mô tả đối tượng tham số tổng thể khi được khai báo. `javaType` bên trong `#{...}` mô tả giá trị của vị trí tham số cụ thể.

Khai báo `parameterType` không tự tạo key còn thiếu trong Map và không đổi cấu trúc tên do `@Param` tạo ra. Vấn đề tên property và vấn đề kiểu dữ liệu cần được kiểm tra riêng.

## 5. jdbcType và trường hợp giá trị NULL

### 5.1. JDBC cần biết loại để gán null

Với một giá trị không-null, runtime object và TypeHandler thường cung cấp đủ cơ sở để gọi phương thức gán thích hợp. Với null, MyBatis không thể đọc runtime class từ giá trị đó.

Khai báo:

```xml
#{customerNote, jdbcType=VARCHAR}
```

cho biết loại JDBC dùng khi gán một ghi chú null. Trong đường BaseTypeHandler thông thường, giá trị null được xử lý trước khi gọi phương thức dành cho giá trị không-null.

Điều này đặc biệt quan trọng với driver không chấp nhận một loại null tổng quát cho vị trí đang gán.

### 5.2. jdbcTypeForNull là giá trị dự phòng toàn cục

MyBatis có thiết lập:

```xml
<settings>
  <setting name="jdbcTypeForNull" value="OTHER"/>
</settings>
```

`OTHER` là giá trị mặc định thông thường của thiết lập này. Khi một tham số null chưa có jdbcType riêng, MyBatis có thể sử dụng giá trị dự phòng để gán null theo cơ chế tương ứng.

Một số driver hoặc loại cột có yêu cầu khác. Có thể chọn dự phòng khác khi phù hợp với toàn bộ môi trường, nhưng không đổi toàn cục chỉ vì một cột đặc biệt đang gặp lỗi mà chưa xem xét các tham số còn lại.

Khai báo jdbcType tại placeholder giúp mô tả chính xác hơn cho cột có hợp đồng riêng:

```xml
#{totalAmount, jdbcType=NUMERIC}
#{customerNote, jdbcType=VARCHAR}
```

### 5.3. Gán NULL không thay đổi ngữ nghĩa điều kiện SQL

SQL:

```xml
WHERE customer_note = #{customerNote, jdbcType=VARCHAR}
```

với đầu vào null không tự trở thành:

```sql
WHERE customer_note IS NULL
```

`jdbcType` giải quyết cách gán tham số, không thay đổi toán tử so sánh. Nếu nghiệp vụ muốn tìm hàng có cột null, phải viết SQL động hoặc một statement có `IS NULL` phù hợp.

### 5.4. Không dùng primitive để biểu diễn giá trị có thể thiếu

Một tham số `long` không nhận được null theo hợp đồng Java thông thường. Nếu giá trị có thể thiếu, cân nhắc Long và kiểm tra ý nghĩa null ở tầng ứng dụng.

Việc cho phép Java null không đồng nghĩa cột chấp nhận SQL NULL. Ràng buộc NOT NULL của schema vẫn có thể khiến câu lệnh thất bại dù binding đã thành công.

## 6. Một số cặp kiểu thường gặp

| Giá trị Java | JDBC thường tương ứng | Điều cần chú ý |
| --- | --- | --- |
| `String` | `VARCHAR`, `CHAR` hoặc kiểu chuỗi phù hợp | CHAR có thể có quy tắc đệm khoảng trắng; dữ liệu Unicode phụ thuộc schema/driver |
| `Long` | `BIGINT` | Không dùng để chứa số vượt phạm vi Long |
| `Integer` | `INTEGER` | Kiểm tra phạm vi và khả năng null |
| `BigDecimal` | `NUMERIC`, `DECIMAL` | Precision, scale và quy tắc làm tròn vẫn cần quản lý |
| `Boolean` | `BOOLEAN`, hoặc cách biểu diễn riêng của hệ quản trị | Cột dạng mã Y/N thường cần handler riêng |
| `LocalDate` | `DATE` | Cần phiên bản MyBatis/driver hỗ trợ kiểu Java thời gian tương ứng |
| `LocalDateTime` | `TIMESTAMP` | Không tự mang múi giờ; không dùng thay cho mọi loại thời điểm tuyệt đối |
| `byte[]` | `VARBINARY`, `BLOB` theo nhu cầu | Kích thước, cách đọc và driver ảnh hưởng hành vi |
| Enum nghiệp vụ | `VARCHAR`, `INTEGER` hoặc dạng mã riêng | Chọn rõ tên enum, ordinal hay mã nghiệp vụ |

Đây là bảng định hướng, không phải bảng ép kiểu áp dụng giống nhau cho mọi hệ quản trị. Schema thật, JDBC driver và TypeHandler cùng quyết định hành vi cuối cùng.

Đặc biệt, khai báo `jdbcType=DECIMAL` không tự giới hạn BigDecimal về đúng hai chữ số thập phân. Nếu nghiệp vụ cần scale cụ thể, chuẩn hóa hoặc từ chối giá trị sai theo quy tắc trước khi ghi; đồng thời đặt precision/scale phù hợp trong schema.

## 7. TypeHandler là nơi thực hiện chuyển đổi

TypeHandler kết nối Java và JDBC theo hai chiều:

- Gán tham số vào PreparedStatement.
- Đọc dữ liệu từ ResultSet hoặc CallableStatement về Java.

Khi đã biết kiểu, MyBatis tìm handler phù hợp trong TypeHandlerRegistry, hoặc dùng handler được chỉ định trực tiếp. Chi tiết lựa chọn còn có các đường xử lý cho kiểu chưa xác định và giá trị thực tế.

Một số điều cần giữ rõ:

- `javaType` hỗ trợ xác định kiểu Java cần xử lý.
- `jdbcType` có thể tham gia việc chọn handler và cách xử lý null.
- `typeHandler` chỉ định trực tiếp bộ xử lý cho vị trí đang khai báo.
- Một handler cho kiểu String thường gán giá trị bằng phương thức String phù hợp; đổi mỗi nhãn jdbcType không bảo đảm một phép chuyển đổi nghiệp vụ khác sẽ tự xảy ra.

Đối với giá trị null, `setNonNullParameter` của BaseTypeHandler không được dùng theo đường xử lý null thông thường. Vì vậy, không đặt quy tắc chuyển null thành mã mặc định chỉ bên trong phương thức có tên này rồi mong nó áp dụng cho null.

Nếu nghiệp vụ cần giá trị mặc định, nên xác định rõ đó là trách nhiệm của đầu vào, SQL, schema hay một cơ chế handler được thiết kế và kiểm tra riêng.

## 8. Ví dụ: enum lưu bằng mã nghiệp vụ

### 8.1. Hợp đồng lưu trữ

Giả sử trạng thái đơn hàng Java gồm:

| Enum Java | Mã trong cột status |
| --- | --- |
| `DRAFT` | `D` |
| `CONFIRMED` | `C` |
| `CANCELLED` | `X` |

Đây là mã nghiệp vụ, không phải `enum.name()` và không phải vị trí ordinal trong enum.

Schema minh họa:

```sql
CREATE TABLE purchase_order (
    id BIGINT PRIMARY KEY,
    total_amount DECIMAL(12, 2) NOT NULL,
    status VARCHAR(1) NOT NULL,
    customer_note VARCHAR(200),
    CONSTRAINT purchase_order_status_valid CHECK (status IN ('D', 'C', 'X'))
);
```

Chỉ định `javaType=OrderStatus` không tự dạy MyBatis rằng CONFIRMED phải lưu thành C. Cần một TypeHandler thể hiện hợp đồng đó.

### 8.2. Enum

```java
package com.example.domain;

public enum OrderStatus {
    DRAFT("D"),
    CONFIRMED("C"),
    CANCELLED("X");

    private final String code;

    OrderStatus(String code) {
        this.code = code;
    }

    public String getCode() {
        return code;
    }
}
```

### 8.3. TypeHandler tùy chỉnh

```java
package com.example.persistence.type;

import java.sql.CallableStatement;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import com.example.domain.OrderStatus;
import org.apache.ibatis.type.BaseTypeHandler;
import org.apache.ibatis.type.JdbcType;
import org.apache.ibatis.type.MappedJdbcTypes;
import org.apache.ibatis.type.MappedTypes;

@MappedTypes(OrderStatus.class)
@MappedJdbcTypes(value = JdbcType.VARCHAR, includeNullJdbcType = true)
public class OrderStatusTypeHandler extends BaseTypeHandler<OrderStatus> {
    @Override
    public void setNonNullParameter(
            PreparedStatement statement,
            int index,
            OrderStatus parameter,
            JdbcType jdbcType) throws SQLException {
        statement.setString(index, parameter.getCode());
    }

    @Override
    public OrderStatus getNullableResult(ResultSet resultSet, String columnName)
            throws SQLException {
        return decode(resultSet.getString(columnName));
    }

    @Override
    public OrderStatus getNullableResult(ResultSet resultSet, int columnIndex)
            throws SQLException {
        return decode(resultSet.getString(columnIndex));
    }

    @Override
    public OrderStatus getNullableResult(
            CallableStatement statement, int columnIndex) throws SQLException {
        return decode(statement.getString(columnIndex));
    }

    private OrderStatus decode(String code) throws SQLException {
        if (code == null) {
            return null;
        }
        for (OrderStatus status : OrderStatus.values()) {
            if (status.getCode().equals(code)) {
                return status;
            }
        }
        throw new SQLException("Mã trạng thái đơn hàng không được hỗ trợ");
    }
}
```

Đọc qua `getString` cho phép phân biệt SQL NULL bằng giá trị null trả về. Với các phương thức JDBC đọc kiểu nguyên thủy, handler phải xử lý quy tắc `wasNull()` phù hợp để không nhầm null với 0 hoặc false.

Handler không giữ tham số hoặc ResultSet vào field instance. Một handler được đăng ký có thể được nhiều phiên dùng lại, nên dữ liệu của từng lần xử lý phải nằm trong đối số và biến cục bộ.

Chọn ném lỗi cho mã lạ làm hợp đồng dữ liệu được bộc lộ rõ. Không tự đổi mã không biết thành DRAFT nếu nghiệp vụ chưa định nghĩa quy tắc đó.

## 9. Chỉ định handler ngay tại tham số

### 9.1. JavaBean đầu vào

```java
package com.example.domain;

import java.math.BigDecimal;

public class PurchaseOrder {
    private Long id;
    private BigDecimal totalAmount;
    private OrderStatus status;
    private String customerNote;

    public Long getId() { return id; }
    public void setId(Long id) { this.id = id; }
    public BigDecimal getTotalAmount() { return totalAmount; }
    public void setTotalAmount(BigDecimal totalAmount) {
        this.totalAmount = totalAmount;
    }
    public OrderStatus getStatus() { return status; }
    public void setStatus(OrderStatus status) { this.status = status; }
    public String getCustomerNote() { return customerNote; }
    public void setCustomerNote(String customerNote) {
        this.customerNote = customerNote;
    }
}
```

Mapper:

```java
package com.example.persistence;

import com.example.domain.PurchaseOrder;
import org.apache.ibatis.annotations.Param;

public interface PurchaseOrderMapper {
    int insert(PurchaseOrder order);
    PurchaseOrder findById(@Param("id") long id);
}
```

Một JavaBean duy nhất không có `@Param` được sử dụng trực tiếp trong ví dụ insert. Vì thế placeholder là `#{status}`, không phải `#{order.status}`. Nếu thêm `@Param("order")`, phải điều chỉnh đường dẫn tham số tương ứng.

### 9.2. Mapper XML có cả chiều ghi và đọc

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="com.example.persistence.PurchaseOrderMapper">
  <resultMap id="orderResult" type="com.example.domain.PurchaseOrder">
    <id property="id" column="id"/>
    <result property="totalAmount" column="total_amount"/>
    <result property="customerNote" column="customer_note"/>
    <result property="status" column="status"
            javaType="com.example.domain.OrderStatus"
            jdbcType="VARCHAR"
            typeHandler="com.example.persistence.type.OrderStatusTypeHandler"/>
  </resultMap>

  <insert id="insert" parameterType="com.example.domain.PurchaseOrder">
    INSERT INTO purchase_order (id, total_amount, status, customer_note)
    VALUES (
      #{id, javaType=java.lang.Long, jdbcType=BIGINT},
      #{totalAmount, javaType=java.math.BigDecimal, jdbcType=DECIMAL},
      #{status, javaType=com.example.domain.OrderStatus, jdbcType=VARCHAR,
        typeHandler=com.example.persistence.type.OrderStatusTypeHandler},
      #{customerNote, javaType=java.lang.String, jdbcType=VARCHAR}
    )
  </insert>

  <select id="findById" resultMap="orderResult">
    SELECT id, total_amount, status, customer_note
    FROM purchase_order
    WHERE id = #{id, jdbcType=BIGINT}
  </select>
</mapper>
```

Ví dụ cố ý viết đủ thông tin ở các placeholder để nhìn rõ vai trò. Với các kiểu JavaBean thông thường đã suy ra chính xác, có thể rút bớt javaType sau khi hợp đồng đã rõ; giữ những khai báo cần thiết cho null và chuyển đổi đặc thù.

Chỉ định handler ở placeholder điều khiển chiều gán tham số tại vị trí đó. Nó không tự áp dụng cho mọi cột kết quả của mọi truy vấn. Vì vậy, ví dụ khai báo cả chiều đọc trong resultMap để mã C trở lại enum CONFIRMED.

Đồng thời, handler có phương thức hỗ trợ null không có nghĩa schema cho phép status null. Cột status ở đây là NOT NULL; đầu vào vẫn cần được kiểm tra theo hợp đồng nghiệp vụ.

## 10. Đăng ký TypeHandler để tái sử dụng

Nếu muốn dùng cùng quy tắc cho nhiều statement, có thể đăng ký handler khi dựng cấu hình:

```xml
<typeHandlers>
  <typeHandler handler="com.example.persistence.type.OrderStatusTypeHandler"/>
</typeHandlers>
```

Các annotation `@MappedTypes` và `@MappedJdbcTypes` của handler cung cấp thông tin đăng ký trong cách này. Phần `typeHandlers` phải được đặt đúng thứ tự trong cấu trúc `mybatis-config.xml`, trước các nhóm như environments và mappers.

`includeNullJdbcType=true` cho phép đăng ký handler cả cho trường hợp tra cứu theo kiểu Java mà loại JDBC chưa được chỉ định. Nó không có nghĩa biến mọi giá trị SQL NULL thành một enum mặc định.

Annotation trên một lớp nằm trong classpath chưa tự bảo đảm lớp đó được đăng ký. Cần một con đường nạp, chẳng hạn khai báo typeHandler, quét package handler qua cơ chế hỗ trợ hoặc đăng ký bằng Java:

```java
configuration.getTypeHandlerRegistry()
    .register(OrderStatusTypeHandler.class);
```

Thực hiện đăng ký trong bootstrap trước khi sử dụng factory, không sửa registry tùy tiện trong lúc nhiều request đang chạy.

Khi đăng ký toàn cục, đánh giá ảnh hưởng tới mọi vị trí sử dụng cùng kiểu Java. Nếu cùng một enum được lưu bằng hai biểu diễn khác nhau ở hai cột, khai báo handler riêng ở từng vị trí hoặc thiết kế kiểu miền dữ liệu phù hợp thay vì để một lựa chọn toàn cục làm một nửa statement sai.

## 11. Quan sát chiều ghi và chiều đọc

Giả định factory đã nạp Mapper, handler nhìn thấy trong classpath và schema đã được chuẩn bị trong cơ sở dữ liệu kiểm tra:

```java
PurchaseOrder input = new PurchaseOrder();
input.setId(101L);
input.setTotalAmount(new BigDecimal("120.50"));
input.setStatus(OrderStatus.CONFIRMED);
input.setCustomerNote(null);

try (SqlSession session = factory.openSession(ExecutorType.SIMPLE, false)) {
    try {
        int changed = session.getMapper(PurchaseOrderMapper.class).insert(input);
        if (changed != 1) {
            throw new IllegalStateException("Không ghi được đúng một đơn hàng");
        }
        session.commit();
    } catch (RuntimeException failure) {
        try {
            session.rollback();
        } catch (RuntimeException rollbackFailure) {
            failure.addSuppressed(rollbackFailure);
        }
        throw failure;
    }
}

try (SqlSession session = factory.openSession()) {
    PurchaseOrder stored = session.getMapper(PurchaseOrderMapper.class)
        .findById(101L);

    if (stored == null
            || stored.getStatus() != OrderStatus.CONFIRMED
            || stored.getCustomerNote() != null
            || stored.getTotalAmount().compareTo(new BigDecimal("120.50")) != 0) {
        throw new IllegalStateException("Sai hợp đồng chuyển đổi dữ liệu");
    }
}
```

`BigDecimal` thuộc `java.math`, còn các kiểu phiên/executor thuộc `org.apache.ibatis.session`. Các lớp domain và Mapper là những lớp đã khai báo trong ví dụ.

Đọc bằng phiên mới giúp tách phép kiểm tra khỏi local cache của phiên ghi. Cần kiểm tra thêm dữ liệu thô của cột status nếu muốn chứng minh biểu diễn lưu trữ là C chứ không chỉ thấy enum Java quay về đúng:

```sql
SELECT status, customer_note, total_amount
FROM purchase_order
WHERE id = 101;
```

Kỳ vọng là status `C`, customer_note SQL NULL và tổng `120.50` theo kiểu số của schema. Một phép round-trip đơn thuần có thể bỏ sót việc cả chiều ghi lẫn chiều đọc cùng sử dụng một quy tắc sai nhưng đối xứng.

## 12. Lỗi thường gặp và cách xác định

| Biểu hiện | Nguyên nhân cần xem xét | Cách kiểm tra |
| --- | --- | --- |
| Chỉ lỗi khi tham số null | Driver không chấp nhận jdbcType dự phòng hoặc cột không cho null | Placeholder jdbcType, jdbcTypeForNull và ràng buộc schema |
| Lỗi ép kiểu trong handler | Giá trị đầu vào không đúng javaType/handler kỳ vọng | Kiểu runtime của value, nhất là khi dùng Map |
| Lưu tên CONFIRMED thay vì mã C | Handler tùy chỉnh chưa được chọn | Đăng ký handler hoặc chỉ định tại placeholder |
| Ghi được nhưng đọc enum lỗi | Chiều đọc dùng handler khác hoặc dữ liệu có mã lạ | ResultMap, registry và giá trị thô trong cột |
| Cột null nhưng object nhận 0/false | Handler đọc primitive chưa xử lý wasNull đúng | Mã getNullableResult và kiểu wrapper |
| Không tìm được handler | Kiểu Java/JDBC hoặc đăng ký chưa phù hợp | Tên lớp, classpath, registry và tổ hợp kiểu |
| Parameter không tồn tại | Sai tên hoặc đường dẫn đầu vào | `@Param`, DTO, Map và placeholder; chưa phải lỗi chuyển đổi JDBC |
| Giá trị bị làm tròn hoặc bị từ chối | Precision/scale và quy tắc cơ sở dữ liệu | Kiểm tra BigDecimal trước khi ghi và schema thật |

Nếu lỗi chỉ xuất hiện với một driver, không mặc định kết luận SQL Mapper sai hoặc handler phải đổi toàn cục. Kiểm tra cụ thể kiểu null và các thao tác JDBC mà driver hỗ trợ.

Nếu đã khai báo `jdbcType` đúng mà giá trị vẫn bị từ chối, xem tiếp độ dài, phạm vi số, ràng buộc và trạng thái dữ liệu. Binding đúng không làm một dữ liệu ngoài hợp đồng trở nên hợp lệ.

## 13. Những cách sửa dễ gây hiểu nhầm

### 13.1. Đổi sang chèn chuỗi không sửa kiểu tham số

Không thay:

```xml
#{totalAmount, jdbcType=DECIMAL}
```

bằng:

```xml
${totalAmount}
```

để né lỗi TypeHandler. `${...}` tham gia vào văn bản SQL thay vì đi qua cùng cơ chế gán giá trị prepared statement; nó không khắc phục dữ liệu sai kiểu và còn thay đổi hợp đồng xử lý đầu vào.

### 13.2. Không đặt dấu nháy quanh placeholder giá trị

Viết:

```xml
VALUES (#{customerNote, jdbcType=VARCHAR})
```

thay vì đặt `#{...}` bên trong dấu nháy SQL. Placeholder JDBC phải là vị trí tham số; chuỗi có dấu nháy được driver xử lý khi gán giá trị, không cần ứng dụng tự chèn dấu nháy bao quanh.

### 13.3. jdbcType không phải tên kiểu DDL bất kỳ

Dùng tên của enum `org.apache.ibatis.type.JdbcType` như VARCHAR hoặc DECIMAL. Không thay trực tiếp bằng tên cột hoặc một chuỗi khai báo kiểu riêng của database rồi mong MyBatis hiểu theo mọi hệ quản trị.

### 13.4. numericScale không thay thế kiểm tra nghiệp vụ cho mọi IN parameter

Một số thuộc tính parameter mapping phục vụ các ngữ cảnh cụ thể như tham số thủ tục và giá trị số. Không coi việc thêm `numericScale=2` là cơ chế phổ quát ép mọi BigDecimal đầu vào thành tiền hai chữ số thập phân.

Hãy chuẩn hóa scale hoặc báo lỗi ở nơi có quy tắc làm tròn rõ ràng, rồi kiểm tra cách JDBC và schema xử lý giá trị đó.

## 14. Phạm vi trách nhiệm của một TypeHandler tốt

Một handler nên tập trung vào biểu diễn dữ liệu giữa Java và JDBC. Không đặt các công việc sau vào handler chỉ vì nó nằm trên đường truy cập dữ liệu:

- Mở giao dịch và tự commit một phần nghiệp vụ.
- Gọi một Mapper khác để tra cứu dữ liệu cho mỗi giá trị.
- Giữ tenant hiện tại hoặc giá trị tham số gần nhất trong field mutable dùng chung.
- Tự sửa dữ liệu không hợp lệ thành trạng thái nghiệp vụ khác mà caller không biết.

Các hành vi đó làm mất ranh giới chuyển đổi, gây truy vấn ẩn hoặc trộn trạng thái giữa nhiều phiên.

Handler có thể giữ cấu hình ổn định phù hợp, nhưng dữ liệu của một lời gọi phải đi qua tham số phương thức và biến cục bộ. Các thành phần hỗ trợ như formatter cũng phải phù hợp với việc sử dụng đồng thời nếu handler được tái dùng.

Trong Spring Boot, handler có thể được đăng ký bằng cấu hình/quét của lớp tích hợp. Dù dùng cách nào, kiểm tra factory thực tế đã nạp đúng handler; việc một class xuất hiện trong mã nguồn chưa chứng minh nó được áp dụng cho statement đang chạy.

## 15. Kiểm tra hợp đồng kiểu dữ liệu

Các trường hợp có giá trị cho ví dụ đơn hàng gồm:

1. Ghi từng trạng thái DRAFT, CONFIRMED và CANCELLED rồi đối chiếu mã D, C, X trong cơ sở dữ liệu.
2. Đọc từng mã hợp lệ và nhận đúng enum.
3. Ghi customerNote null và không-null, xác nhận phân biệt SQL NULL với chuỗi rỗng theo hệ quản trị đang dùng.
4. Kiểm tra mã không được hỗ trợ theo hợp đồng handler bằng một lớp kiểm thử chuyển đổi hoặc fixture phù hợp; nếu schema đã chặn mã lạ, không bỏ ràng buộc thật chỉ để tạo dữ liệu sai.
5. Kiểm tra số thập phân ở biên precision/scale theo nghiệp vụ.
6. Với đầu vào Map, kiểm tra cả giá trị đúng kiểu và sai kiểu để lỗi xuất hiện tại ranh giới rõ ràng.
7. Với dữ liệu thời gian hoặc kiểu đặc thù, chạy trên driver và hệ quản trị mục tiêu.

Chỉ dùng mock để xác nhận gọi `setString` là chưa đủ cho mọi yêu cầu tích hợp. Cũng cần quan sát dữ liệu thực được lưu và object Java được đọc lại khi hợp đồng phụ thuộc driver, null hoặc schema.

Log có thể giúp thấy tham số, nhưng không nên xuất toàn bộ dữ liệu nhạy cảm chỉ để kiểm tra handler. Dùng fixture giả lập với giá trị biết trước và thông tin kiểu cần thiết.

## 16. Bài tập củng cố

### Bài tập 1: Phân biệt ba thuộc tính

Trong placeholder của status, thuộc tính nào mô tả kiểu enum Java, thuộc tính nào mô tả loại JDBC chuỗi và thành phần nào chuyển CONFIRMED thành C?

**Gợi ý:** javaType mô tả OrderStatus, jdbcType mô tả VARCHAR, còn OrderStatusTypeHandler thực hiện chuyển đổi sang mã C.

### Bài tập 2: NULL trong WHERE

Đã có `jdbcType=VARCHAR`, nhưng tìm bằng `customer_note = #{customerNote}` với null không trả các hàng có cột null. Vì sao?

**Gợi ý:** gán null đúng kiểu không đổi ngữ nghĩa so sánh SQL. Nghiệp vụ cần `IS NULL` hoặc SQL động phù hợp.

### Bài tập 3: Map sai kiểu

Map chứa totalAmount là chuỗi mô tả bằng chữ; XML thêm javaType BigDecimal. Điều này có đủ để chuyển thành số hợp lệ không?

**Gợi ý:** không. Cần chuyển/kiểm tra dữ liệu đầu vào theo quy tắc nghiệp vụ trước khi gọi Mapper.

### Bài tập 4: Chỉ cấu hình chiều ghi

Insert sử dụng handler mã trạng thái nhưng select để mặc định đọc enum. Điều gì cần kiểm tra nếu mã C không được đọc thành CONFIRMED?

**Gợi ý:** handler chiều đọc trong resultMap hoặc đăng ký registry. Chỉ định ở placeholder không tự phủ mọi kết quả select.

### Bài tập 5: Null trong BaseTypeHandler

Đặt logic xử lý null bên trong setNonNullParameter có bảo đảm nó chạy khi giá trị tham số null không?

**Gợi ý:** không. Đường null của BaseTypeHandler được xử lý riêng. Phải xác định hợp đồng null và nơi thực hiện quy tắc đó một cách rõ ràng.

### Bài tập 6: Handler dùng chung

Một handler lưu ResultSet vừa đọc vào field để phương thức khác dùng sau. Vì sao điều này không phù hợp?

**Gợi ý:** tài nguyên thuộc lần thực thi cụ thể, có thể đã đóng và có thể bị luồng khác ghi đè khi handler được tái sử dụng.

## 17. Các điểm cần ghi nhớ

javaType mô tả giá trị Java, jdbcType mô tả loại JDBC liên quan và TypeHandler thực hiện chuyển đổi. Khi MyBatis đã suy ra chính xác, placeholder có thể gọn; khi null, Map hoặc kiểu nghiệp vụ đặc thù tạo mơ hồ, khai báo tường minh đúng phạm vi giúp giữ hợp đồng ổn định.

Kiểm tra cả dữ liệu thô trong cơ sở dữ liệu lẫn object Java sau khi đọc. Với custom handler, giữ quy tắc hai chiều nhất quán, xử lý null đúng hợp đồng và không mang trạng thái request vào thành phần dùng chung.