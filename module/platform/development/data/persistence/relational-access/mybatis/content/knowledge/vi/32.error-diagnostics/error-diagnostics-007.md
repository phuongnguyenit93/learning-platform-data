# Không tìm được constructor hay TypeHandler cho kiểu kết quả

MyBatis cần giải quyết hai việc khác nhau khi biến một hàng dữ liệu thành đối tượng Java: chuyển giá trị JDBC sang kiểu Java phù hợp và tạo đối tượng chứa các giá trị đó. Lỗi không tìm được constructor thuộc bước khởi tạo; lỗi thiếu TypeHandler thuộc bước chuyển đổi. Hai nhóm lỗi có thể xuất hiện cùng nhau khi dùng DTO bất biến, Java record, enum hoặc kiểu giá trị tự định nghĩa.

Ví dụ, một cột `VARCHAR` có thể đọc được thành `String`, nhưng MyBatis chưa chắc biết cách biến nó thành `OrderCode`. Sau khi có `OrderCode`, MyBatis vẫn phải tìm được constructor nhận đúng các kiểu như `Long`, `OrderCode` và `BigDecimal` để tạo một `OrderSummary` bất biến.

Bài này hướng dẫn tách hai vấn đề, kiểm tra ánh xạ kết quả thực tế và sửa đúng chỗ mà vẫn giữ được thiết kế kiểu dữ liệu của ứng dụng Java.

## 1. Mô hình xử lý kết quả cần nhớ

Có thể hình dung đường đi của một hàng dữ liệu như sau:

```text
ResultSet từ JDBC
       |
       | tên/nhãn cột và kiểu JDBC
       v
Ánh xạ cột -> kiểu Java
       |
       | TypeHandler đọc và chuyển giá trị
       v
Giá trị Java cho từng thành phần
       |
       | constructor hoặc khởi tạo rồi gán thuộc tính
       v
Đối tượng kết quả
```

Đây là mô hình phân tích, không mô tả mọi nhánh nội bộ theo đúng thứ tự gọi hàm. Trong thực tế, MyBatis chọn chiến lược tạo đối tượng và chuẩn bị các ánh xạ trước hoặc trong quá trình đọc kết quả.

Các hướng ánh xạ thường gặp:

| Kiểu kết quả | Cách xử lý thường dùng |
| --- | --- |
| Giá trị đơn như `String`, `Long`, `BigDecimal` | TypeHandler phù hợp đọc giá trị từ cột kết quả |
| JavaBean thông thường | Tạo đối tượng qua constructor phù hợp, thường là không tham số, rồi ánh xạ thuộc tính |
| DTO bất biến | Constructor mapping tường minh hoặc tự động ánh xạ constructor khi đủ điều kiện |
| Kiểu giá trị từ một cột như `OrderCode` | TypeHandler tùy chỉnh trong ánh xạ thuộc tính hoặc tham số constructor |
| Đối tượng gồm nhiều cột, nhiều thành phần | `resultMap`, constructor mapping, association hoặc cấu trúc ánh xạ tương ứng |

Thêm constructor không tự tạo ra phép chuyển đổi JDBC. Đăng ký TypeHandler cũng không tự chọn đúng constructor cho mọi DTO.

## 2. Đọc lỗi theo đúng tầng

Tùy phiên bản và đường ánh xạ, thông báo có thể nhắc đến:

```text
No constructor found ...
```

```text
Error instantiating class ...
```

```text
No typehandler found for property ...
```

Không nên chỉ dựa vào một câu thông báo bọc bên ngoài. Hãy lấy thêm tên lớp đích, danh sách kiểu tham số nếu có, tên cột, tên thuộc tính và nguyên nhân sâu nhất.

| Dấu hiệu | Giả thuyết cần kiểm tra |
| --- | --- |
| Không tìm được constructor phù hợp | Constructor thực tế không khớp kiểu, thứ tự, số lượng thành phần ánh xạ |
| Lỗi tạo đối tượng và có nguyên nhân từ constructor | Constructor tồn tại nhưng từ chối dữ liệu hoặc ném exception |
| Thiếu TypeHandler cho thuộc tính/constructor argument | Kiểu Java không có handler phù hợp và chưa có ánh xạ lồng tương ứng |
| `Cannot determine value type ...` hoặc lỗi chuyển đổi từ driver | Kiểu SQL/JDBC và cách handler đọc giá trị không tương thích |
| Không tìm thấy lớp result type | Tên lớp, alias hoặc dependency runtime sai; chưa phải lỗi tìm constructor |
| Statement không tồn tại | Chưa tới bước ánh xạ kết quả; kiểm tra namespace và việc nạp Mapper |
| Lỗi parameter mapping trước khi thực thi | Có thể thiếu handler cho đầu vào, không phải kiểu kết quả |

Một `TypeException` hoặc `PersistenceException` không tự xác định được lỗi nằm ở đầu vào hay đầu ra. Phải xem thao tác đang thất bại là đặt tham số cho `PreparedStatement`, đọc `ResultSet` hay gọi constructor.

## 3. Tại sao DTO bất biến dễ làm lộ lỗi constructor?

JavaBean có constructor không tham số thường dễ ánh xạ vì MyBatis có thể tạo đối tượng rồi gán các thuộc tính thích hợp. DTO bất biến dùng các trường `final` thường cần dữ liệu ngay khi khởi tạo.

Ví dụ:

```java
package com.example.order;

import java.math.BigDecimal;

public final class OrderSummary {
    private final Long id;
    private final OrderCode code;
    private final BigDecimal total;

    public OrderSummary(Long id, OrderCode code, BigDecimal total) {
        this.id = id;
        this.code = code;
        this.total = total;
    }

    public Long getId() {
        return id;
    }

    public OrderCode getCode() {
        return code;
    }

    public BigDecimal getTotal() {
        return total;
    }
}
```

Constructor yêu cầu đúng ba kiểu:

```text
java.lang.Long
com.example.order.OrderCode
java.math.BigDecimal
```

Nếu mapping lại khai báo `Integer` cho `id` hoặc `String` cho `code`, việc có cùng số lượng tham số chưa đủ để tìm đúng constructor. `Long` và `long` cũng là hai kiểu khác nhau khi xác định chữ ký constructor bằng reflection; cần đối chiếu với cơ chế và khai báo thực tế thay vì xem mọi kiểu số là có thể thay thế nhau.

Một constructor nhận `OrderCode` không đồng nghĩa JDBC có thể tự chuyển `VARCHAR` thành `OrderCode`. Đây là vị trí cần TypeHandler hoặc một bước chuyển đổi khác được thiết kế rõ ràng.

### Không vội thêm constructor rỗng

Thêm constructor không tham số có thể giúp một số JavaBean được tạo, nhưng không bảo đảm các trường sẽ được ánh xạ đúng. Với DTO bất biến, thay đổi đó còn có thể làm đối tượng tồn tại trong trạng thái chưa đủ dữ liệu.

Trước tiên, quyết định lớp này nên được ánh xạ qua thuộc tính hay qua constructor. Sau đó cấu hình đúng chiến lược thay vì thêm constructor chỉ để làm biến mất thông báo lỗi.

## 4. Kiểu giá trị tùy chỉnh cần được chuyển đổi rõ ràng

Giả sử mã đơn hàng là một kiểu riêng:

```java
package com.example.order;

import java.util.Objects;

public final class OrderCode {
    private final String value;

    public OrderCode(String value) {
        Objects.requireNonNull(value, "Order code must not be null");
        if (value.trim().isEmpty()) {
            throw new IllegalArgumentException(
                "Order code must not be blank"
            );
        }
        this.value = value;
    }

    public String value() {
        return value;
    }
}
```

Database lưu một cột `order_code VARCHAR`. Cần một quy tắc:

```text
VARCHAR không null -> String -> new OrderCode(value)
SQL NULL           -> null
OrderCode          -> chuỗi gửi xuống JDBC
```

`javaType="com.example.order.OrderCode"` chỉ nói kiểu đích là gì. Nó không tự khai báo cách chuyển đổi dữ liệu của kiểu đó.

Nếu database có thể lưu chuỗi rỗng trong khi constructor cấm chuỗi rỗng, handler có thể được tìm thấy và chạy đúng nhưng constructor `OrderCode` vẫn ném lỗi. Đó là vi phạm quy tắc dữ liệu, không phải thiếu handler. Cần phân biệt hai nguyên nhân để không thay một lỗi dữ liệu bằng một phép chuyển đổi im lặng.

## 5. Viết TypeHandler có đủ đường đọc kết quả

Ví dụ handler đọc mã đơn hàng từ `VARCHAR`:

```java
package com.example.order.type;

import java.sql.CallableStatement;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

import com.example.order.OrderCode;
import org.apache.ibatis.type.BaseTypeHandler;
import org.apache.ibatis.type.JdbcType;
import org.apache.ibatis.type.MappedJdbcTypes;
import org.apache.ibatis.type.MappedTypes;

@MappedTypes(OrderCode.class)
@MappedJdbcTypes(
    value = JdbcType.VARCHAR,
    includeNullJdbcType = true
)
public final class OrderCodeTypeHandler
        extends BaseTypeHandler<OrderCode> {

    @Override
    public void setNonNullParameter(
            PreparedStatement statement,
            int index,
            OrderCode parameter,
            JdbcType jdbcType) throws SQLException {
        statement.setString(index, parameter.value());
    }

    @Override
    public OrderCode getNullableResult(
            ResultSet resultSet,
            String columnName) throws SQLException {
        return fromDatabase(resultSet.getString(columnName));
    }

    @Override
    public OrderCode getNullableResult(
            ResultSet resultSet,
            int columnIndex) throws SQLException {
        return fromDatabase(resultSet.getString(columnIndex));
    }

    @Override
    public OrderCode getNullableResult(
            CallableStatement statement,
            int columnIndex) throws SQLException {
        return fromDatabase(statement.getString(columnIndex));
    }

    private OrderCode fromDatabase(String value) {
        return value == null ? null : new OrderCode(value);
    }
}
```

Ba phương thức đọc bao phủ cách đọc theo tên cột, vị trí cột và kết quả từ `CallableStatement`. Nếu chỉ sửa một nhánh trong một handler có sẵn, cần kiểm tra ứng dụng thực sự dùng nhánh nào.

Ở đây `getString` trả về `null` cho SQL `NULL`, nên có thể kiểm tra trực tiếp chuỗi trả về. Với các phương thức JDBC đọc kiểu nguyên thủy như `getInt` hoặc `getLong`, cần dùng `wasNull()` khi cần phân biệt SQL `NULL` với `0`.

`includeNullJdbcType=true` liên quan đến việc tra cứu handler khi khóa JDBC type trong registry là `null`, thường gặp ở mapping không khai báo `jdbcType`. Nó không có nghĩa dữ liệu SQL `NULL` sẽ được tự đổi thành một giá trị mặc định của domain.

Nếu không cần handler cho mọi mapping của `OrderCode`, có thể chỉ định handler tại từng mapping thay vì dựa vào lựa chọn toàn cục. Đây là cách hữu ích khi một kiểu Java được lưu theo nhiều biểu diễn khác nhau.

## 6. Đăng ký handler và kiểm tra phạm vi hiệu lực

Các annotation `@MappedTypes` và `@MappedJdbcTypes` mô tả handler, nhưng bản thân chúng không quét toàn bộ ứng dụng để đăng ký mọi lớp có annotation.

### 6.1. Spring Boot Starter

Ví dụ:

```yaml
mybatis:
  type-handlers-package: com.example.order.type
  mapper-locations: classpath*:/mappers/**/*.xml
```

Cấu hình package giúp cơ chế cấu hình của Starter tìm và đăng ký các handler phù hợp. Xác nhận package đúng, lớp có trong artifact và factory đang dùng thực sự được cấu hình theo các thuộc tính này.

Nếu ứng dụng tự tạo `SqlSessionFactoryBean`, phải kiểm tra đường cấu hình thủ công. Không mặc định một thuộc tính dành cho tự cấu hình sẽ tự động đi vào tất cả factory do ứng dụng tạo.

### 6.2. MyBatis thuần

Có thể đăng ký handler trong `mybatis-config.xml`:

```xml
<typeHandlers>
  <typeHandler
      handler="com.example.order.type.OrderCodeTypeHandler"/>
</typeHandlers>
```

Ví dụ dựa vào metadata annotation trên handler. Khối này nằm trong cấu hình MyBatis được dùng để tạo factory, không nằm trong Mapper XML chứa các câu SQL.

### 6.3. Chỉ định tại mapping

Với một thành phần kết quả cụ thể:

```xml
<result property="code"
        column="order_code"
        javaType="com.example.order.OrderCode"
        typeHandler="com.example.order.type.OrderCodeTypeHandler"/>
```

Đoạn trên phù hợp với chiến lược ánh xạ thuộc tính của lớp đích. Với DTO bất biến không dùng đường gán thuộc tính, chỉ định handler ở `<arg>` trong constructor mapping như phần tiếp theo.

Chỉ định trực tiếp `typeHandler` giúp mapping nói rõ cách chuyển đổi cần dùng. Nó không tương đương với việc chắc chắn đã đăng ký một handler toàn cục cho mọi cặp Java type/JDBC type.

## 7. Sửa triệt để bằng constructor mapping tường minh

Với `OrderSummary(Long, OrderCode, BigDecimal)`, khai báo:

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="com.example.order.OrderMapper">
  <resultMap id="orderSummaryMap"
             type="com.example.order.OrderSummary"
             autoMapping="false">
    <constructor>
      <idArg column="order_id"
             javaType="java.lang.Long"/>
      <arg column="order_code"
           javaType="com.example.order.OrderCode"
           typeHandler="com.example.order.type.OrderCodeTypeHandler"/>
      <arg column="total_amount"
           javaType="java.math.BigDecimal"/>
    </constructor>
  </resultMap>

  <select id="findSummary" resultMap="orderSummaryMap">
    SELECT id AS order_id,
           order_code,
           total_amount
    FROM orders
    WHERE id = #{id}
  </select>
</mapper>
```

Interface:

```java
package com.example.order;

import org.apache.ibatis.annotations.Param;

public interface OrderMapper {
    OrderSummary findSummary(@Param("id") long id);
}
```

Các điểm quyết định:

1. `type` trỏ tới đúng DTO cần tạo.
2. Thứ tự các constructor argument trong ví dụ khớp constructor Java.
3. `javaType` khớp chữ ký constructor, gồm cả kiểu domain.
4. `column` khớp nhãn cột do câu SQL trả về.
5. `OrderCode` được đọc qua handler được chỉ định.
6. Statement dùng `resultMap`, không đồng thời khai báo `resultType` cho cùng mục đích.

`autoMapping="false"` giúp ví dụ dựa hoàn toàn vào các thành phần đã chỉ định, tránh một cột bổ sung vô tình tạo thêm ánh xạ tự động.

`<idArg>` biểu thị thành phần định danh trong constructor mapping. Không nên hiểu rằng mọi cột khai báo bằng `<idArg>` sẽ được MyBatis tự biến thành một kiểu định danh domain mà không cần handler.

### Mapping theo tên tham số constructor

MyBatis còn hỗ trợ khai báo tên argument trong constructor mapping khi xác định được tên tham số. Khi dùng hướng này, cần bảo đảm thông tin tên được giữ lại theo cấu hình biên dịch hoặc được khai báo bằng annotation tham số MyBatis phù hợp.

Không giả định tên biến trong source luôn tồn tại nguyên vẹn trong bytecode. Mapping theo thứ tự và kiểu như ví dụ trên không phụ thuộc vào việc khám phá tên tham số constructor.

## 8. Khi nào cần kiểm tra constructor tự động?

Constructor mapping tự động có thể hoạt động tốt với DTO đơn giản, nhưng kết quả phụ thuộc cấu trúc lớp và các thiết lập ánh xạ của phiên bản MyBatis đang dùng.

### 8.1. Có nhiều constructor

Một DTO có nhiều constructor làm việc chọn constructor cần rõ ràng hơn:

```java
public Summary(Long id, String code) {
    // ...
}

public Summary(Long id, String code, BigDecimal total) {
    // ...
}
```

Khi sử dụng tự động ánh xạ constructor, `@AutomapConstructor` của MyBatis có thể chỉ định constructor dành cho cơ chế này:

```java
@AutomapConstructor
public Summary(Long id, String code, BigDecimal total) {
    // ...
}
```

Annotation không tạo TypeHandler, không sửa nhãn cột và không đổi một giá trị `String` thành `BigDecimal` nếu đường đọc tương ứng không phù hợp. Chọn được constructor chỉ giải quyết một phần bài toán.

Với mapping phức tạp hoặc cần ổn định khi thay đổi truy vấn, một `<constructor>` tường minh thường giúp lỗi dễ đọc hơn.

### 8.2. Thứ tự cột và thứ tự tham số không khớp

Trong chế độ tự động dựa trên vị trí, thay đổi câu SQL từ:

```sql
SELECT id, order_code, total_amount
FROM orders
```

thành:

```sql
SELECT order_code, id, total_amount
FROM orders
```

có thể làm giá trị được đọc cho các tham số khác với dự kiến. Đừng dùng `SELECT *` cho một DTO mà constructor mapping tự động phụ thuộc thứ tự cột.

Khi sử dụng chế độ tự động theo tên tham số, kiểm tra điều kiện hỗ trợ, tùy chọn cấu hình và metadata tên của chính dự án. Không bật một tùy chọn rồi bỏ qua việc đối chiếu nhãn cột.

### 8.3. `mapUnderscoreToCamelCase` không xử lý chuyển kiểu

Thiết lập này hỗ trợ quan hệ tên như `total_amount` và `totalAmount` trong những cơ chế ánh xạ phù hợp. Nó không:

- Sinh ra constructor còn thiếu.
- Đăng ký handler cho `OrderCode`.
- Chuyển một chuỗi JSON thành một kiểu domain tùy ý.
- Làm `Integer`, `Long` và mọi kiểu số trở thành cùng một chữ ký constructor.

Nếu đã khai báo `column` rõ ràng trong constructor mapping, hãy kiểm tra chính các khai báo đó trước khi thay đổi quy tắc ánh xạ tên toàn cục.

### 8.4. Java record và lớp bất biến

Java record dùng canonical constructor và không phải JavaBean có constructor không tham số. Khi dùng record, kiểm tra khả năng hỗ trợ của phiên bản MyBatis trong dự án và đường ánh xạ constructor đang áp dụng.

Không sửa record thành lớp mutable chỉ để thử vượt qua lỗi. Trước hết đối chiếu constructor, kiểu thành phần, nhãn cột và TypeHandler; dùng constructor mapping tường minh khi cần kiểm soát rõ hợp đồng kết quả.

## 9. Những nguyên nhân TypeHandler thường bị bỏ sót

### 9.1. Handler có trong source nhưng chưa nằm trong factory

Một ứng dụng nhiều datasource có nhiều `Configuration`. Handler đăng ký ở factory A không tự xuất hiện trong factory B.

Khi dựa vào registry, có thể kiểm tra cặp kiểu cần dùng:

```java
import com.example.order.OrderCode;
import org.apache.ibatis.type.JdbcType;
import org.apache.ibatis.type.TypeHandler;

TypeHandler<OrderCode> handler =
    factory.getConfiguration()
        .getTypeHandlerRegistry()
        .getTypeHandler(OrderCode.class, JdbcType.VARCHAR);

if (handler == null) {
    throw new IllegalStateException(
        "No registered handler for OrderCode/VARCHAR"
    );
}
```

Đây là kiểm tra đăng ký cho cặp kiểu cụ thể. Nếu mapping chỉ định handler trực tiếp, mapping đó có thể hoạt động dù không có đăng ký toàn cục cho cặp trên. Khi chẩn đoán phải đọc cả `resultMap`, không chỉ registry.

### 9.2. Khai báo kiểu không đúng

Khai báo `javaType="java.lang.String"` nhưng constructor nhận `OrderCode` làm hai phần của hợp đồng mâu thuẫn nhau. Tương tự, handler đăng ký cho một interface hoặc kiểu cha không nên được giả định sẽ bao phủ mọi lớp con theo cách ứng dụng mong muốn.

Hãy kiểm tra đúng lớp Java đang được mapping sử dụng, không chỉ tên ngắn trông tương tự. Hai phiên bản dependency hoặc classloader khác nhau cũng có thể làm việc đối chiếu kiểu phức tạp hơn; khi nghi ngờ, xác nhận artifact và nguồn nạp lớp đang chạy.

### 9.3. JDBC type thực tế khác giả định

Một biểu thức SQL có thể đổi kiểu của cột kết quả:

```sql
SELECT CAST(total_amount AS VARCHAR(100)) AS total_amount
FROM orders
```

Lúc này tên cột vẫn giống, nhưng kiểu và đường đọc JDBC đã khác. Chẩn đoán dựa trên cả câu SQL thực tế, metadata JDBC và handler đang được chọn.

Không thêm `jdbcType` tùy ý chỉ để dập lỗi. Nếu khai báo, giá trị phải phản ánh cách dữ liệu được đọc và chuyển đổi phù hợp.

### 9.4. Có nhiều handler cho cùng một kiểu Java

Nếu cùng một kiểu Java có nhiều cách lưu, việc MyBatis chọn handler khi JDBC type không được chỉ rõ cần được kiểm tra cẩn thận. Tránh dựa vào một handler mặc định theo suy đoán.

Chỉ định handler tại mapping khi biểu diễn dữ liệu khác nhau theo cột hoặc truy vấn. Đăng ký một handler quá rộng cho `Object` hoặc `String` có thể tác động rất nhiều mapping không liên quan.

### 9.5. Enum có giá trị không hợp lệ

MyBatis có cơ chế handler cho enum, nhưng cách lưu phải khớp cách đọc. Nếu database lưu `P` còn enum khai báo `PENDING`, handler đọc theo tên enum không tự hiểu hai giá trị đó tương đương.

Trường hợp này có thể cần handler ánh xạ mã ổn định hoặc điều chỉnh thiết kế lưu trữ. Lỗi giá trị enum không hợp lệ khác với việc không tìm được handler. Dùng ordinal còn mang rủi ro khi thứ tự enum thay đổi, nên cần chủ đích và kiểm thử rõ ràng.

### 9.6. JSON, mảng và kiểu đặc thù database

Một cột JSON không tự biến thành mọi DTO chỉ vì `resultType` trỏ đến DTO đó. Tương tự, UUID, ARRAY hoặc các kiểu đặc thù có thể phụ thuộc driver và cách đọc cụ thể.

Handler cho những kiểu này cần được kiểm thử với hệ quản trị và driver thật của dự án. Không kết luận cấu hình đúng chỉ từ một mock JDBC luôn trả về đối tượng Java mong đợi.

Với một giá trị domain được ghép từ nhiều cột, chẳng hạn số tiền và đơn vị tiền tệ, nên thiết kế `resultMap` hoặc constructor mapping thể hiện các thành phần đó. Tránh che toàn bộ quan hệ nhiều cột trong một handler vốn đang được dùng như phép chuyển đổi một cột.

## 10. SQL NULL và dữ liệu không hợp lệ

Sau khi sửa constructor hoặc handler, các trường hợp biên có thể làm lỗi chuyển dạng:

| Dữ liệu | Cần quyết định |
| --- | --- |
| SQL `NULL` cho thành phần dùng wrapper | Có chấp nhận `null` trong DTO và constructor không? |
| SQL `NULL` cho tham số constructor nguyên thủy | Không thể truyền `null` như một giá trị nguyên thủy; sửa hợp đồng dữ liệu hoặc kiểu phù hợp |
| Chuỗi rỗng cho `OrderCode` | Domain cho phép hay cần xử lý dữ liệu nguồn? |
| Giá trị số vượt phạm vi kiểu Java | Dùng kiểu phù hợp với dữ liệu thực tế |
| Một phần kết quả từ `LEFT JOIN` không tồn tại | Có cần đối tượng con hay nên để quan hệ đó là `null`? |
| Không có hàng kết quả | Phân biệt với một hàng có các cột `NULL` |

Không tự đổi SQL `NULL` thành `0`, chuỗi rỗng hoặc một enum mặc định nếu chưa có quy tắc nghiệp vụ. Phép đổi đó có thể làm ứng dụng chạy qua nhưng mất ý nghĩa dữ liệu.

Cũng cần đọc nguyên nhân từ constructor hoặc factory của domain object. Nếu constructor ném lỗi vì dữ liệu không hợp lệ, thêm một constructor rộng hơn hoặc bắt rồi trả về `null` trong TypeHandler có thể che lỗi chất lượng dữ liệu.

## 11. Quy trình chẩn đoán thực tế

### Bước 1: Xác định mapping đang được dùng

Lấy statement id, câu SQL, `resultType` hoặc `resultMap` hiệu lực và factory đang thực thi. Đảm bảo đó là artifact và profile của lần chạy bị lỗi.

### Bước 2: Xác định chiến lược tạo đối tượng

Lớp đích là scalar, JavaBean, DTO bất biến hay record? MyBatis đang dùng constructor tường minh, tự động chọn constructor hay tạo trước rồi gán thuộc tính?

### Bước 3: Đối chiếu chữ ký constructor

Liệt kê số lượng, thứ tự và kiểu tham số thực tế. So sánh với từng `<arg>`, đặc biệt kiểu số, primitive/wrapper và kiểu domain.

### Bước 4: Đối chiếu cột kết quả

Kiểm tra nhãn cột, alias và kiểu JDBC của câu SQL thực sự. Một câu truy vấn join hoặc biểu thức cast có thể tạo hợp đồng kết quả khác với cấu trúc bảng gốc.

### Bước 5: Kiểm tra đường chuyển kiểu

Với mỗi thành phần, xác định handler nào đọc dữ liệu. Nếu là kiểu tùy chỉnh, kiểm tra đăng ký trong factory hoặc `typeHandler` trực tiếp trong mapping.

### Bước 6: Tách lỗi cấu hình và lỗi dữ liệu

Nếu không tìm được handler/constructor, sửa hợp đồng ánh xạ. Nếu đã gọi được nhưng constructor hoặc parser ném lỗi, kiểm tra giá trị đầu vào và quy tắc chuyển đổi.

### Bước 7: Kiểm thử lại các trường hợp biên

Kiểm tra hàng bình thường, SQL `NULL`, giá trị sai, biểu diễn đặc thù database và dữ liệu ở giới hạn kiểu. Xác nhận đối tượng trả về đúng giá trị, không chỉ xác nhận truy vấn hết ném exception.

## 12. Kiểm thử nào cho biết bản sửa đã đúng?

Nên kiểm tra riêng hai tầng nhưng vẫn có một kiểm thử đi qua truy vấn thật.

| Kiểm tra | Mục tiêu |
| --- | --- |
| Handler đọc một giá trị hợp lệ | Xác nhận chuyển JDBC sang domain đúng |
| Handler đọc SQL `NULL` | Xác nhận chính sách null và việc dùng `wasNull()` khi cần |
| Handler gặp dữ liệu domain không hợp lệ | Xác nhận lỗi được phát hiện, không bị nuốt |
| Truy vấn dùng `resultMap` thật | Xác nhận constructor, nhãn cột và handler phối hợp đúng |
| Truy vấn trên driver mục tiêu | Xác nhận JDBC type và biểu diễn dữ liệu thật |
| Test với factory cụ thể | Phát hiện thiếu đăng ký trong cấu hình nhiều datasource |

Với ví dụ trên, chuẩn bị dữ liệu kiểm thử có `id`, `order_code`, `total_amount`, gọi `findSummary` rồi kiểm tra:

```java
OrderSummary summary = mapper.findSummary(existingOrderId);

assertNotNull(summary);
assertEquals(expectedId, summary.getId());
assertEquals("ORD-2026-001", summary.getCode().value());
assertEquals(
    0,
    expectedTotal.compareTo(summary.getTotal())
);
```

Đây là phần assertion minh họa; fixture, transaction và kết nối database cần được chuẩn bị trong kiểm thử của dự án. So sánh `BigDecimal` theo giá trị như ví dụ khi scale không thuộc hợp đồng cần kiểm tra. Nếu scale có ý nghĩa nghiệp vụ, kiểm tra thêm scale một cách tường minh.

Một unit test chỉ xác nhận handler có thể `new OrderCode(...)` chưa chứng minh MyBatis đã chọn handler đó. Ngược lại, kiểm tra registry có handler cũng chưa chứng minh constructor mapping đúng. Truy vấn tích hợp nối hai bằng chứng này với nhau.

## 13. Ba tình huống điển hình

### Tình huống A: DTO bất biến được khai báo bằng `resultType` quá đơn giản

**Quan sát:** DTO có nhiều constructor, truy vấn trả nhiều cột, lỗi không chọn được constructor phù hợp.

**Điều tra:** kiểm tra constructor nào đang được cơ chế tự động cân nhắc, thứ tự cột và các kiểu đầu vào.

**Sửa:** dùng constructor mapping tường minh hoặc cấu hình tự động có chủ đích. Không thêm constructor rỗng rồi bỏ qua việc kiểm tra giá trị các trường.

### Tình huống B: có constructor đúng nhưng thiếu handler cho kiểu domain

**Quan sát:** mapping chỉ định `OrderCode` ở một `<arg>`, nhưng không có handler phù hợp và không có ánh xạ lồng thay thế.

**Điều tra:** registry của đúng factory, package quét handler, Java type và JDBC type trong mapping.

**Sửa:** đăng ký `OrderCodeTypeHandler` hoặc chỉ định trực tiếp tại `<arg>`. Giữ constructor nhận `OrderCode` nếu đó là thiết kế domain mong muốn.

### Tình huống C: handler được gọi nhưng dữ liệu sai

**Quan sát:** nguyên nhân sâu nhất là `Order code must not be blank`, xuất phát từ `new OrderCode(value)`.

**Điều tra:** hàng dữ liệu và quy tắc cho phép chuỗi rỗng; không cần tiếp tục tìm một handler còn thiếu.

**Sửa:** xử lý dữ liệu nguồn hoặc điều chỉnh quy tắc domain nếu yêu cầu nghiệp vụ cho phép. Kiểm thử cả trường hợp hợp lệ và không hợp lệ để giữ hành vi có chủ đích.

Bản sửa hoàn tất khi MyBatis chọn đúng đường tạo đối tượng, mỗi cột được chuyển thành đúng kiểu Java và đối tượng trả về giữ đúng ý nghĩa dữ liệu, kể cả với null và giá trị không hợp lệ.