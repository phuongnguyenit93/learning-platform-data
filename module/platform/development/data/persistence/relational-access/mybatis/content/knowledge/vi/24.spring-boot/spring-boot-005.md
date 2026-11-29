# Đăng ký package chứa bí danh kiểu và TypeHandler

Trong ứng dụng Spring Boot dùng MyBatis starter, `type-aliases-package` và `type-handlers-package` giúp đăng ký các lớp từ package Java vào cấu hình MyBatis. Hai thiết lập có tên gần nhau nhưng phục vụ hai việc khác nhau: bí danh giúp tham chiếu kiểu Java ngắn gọn, còn `TypeHandler` chuyển đổi dữ liệu giữa Java và JDBC.

Đăng ký package đúng giúp Mapper XML dễ đọc và ánh xạ kiểu dữ liệu nhất quán. Tuy nhiên, quét thấy một lớp chưa đủ để bảo đảm nó được dùng đúng: bí danh phải không xung đột, còn handler phải có hợp đồng Java type/JDBC type phù hợp với statement thực tế.

## 1. Phân biệt hai cơ chế

| Cơ chế | Trả lời câu hỏi | Ví dụ |
|---|---|---|
| Type alias | Tên ngắn nào đại diện cho lớp Java này? | `orderRow` đại diện cho `example.order.model.OrderRow` |
| TypeHandler | Chuyển một giá trị Java sang JDBC và đọc lại như thế nào? | `OrderStatus.PAID` được lưu thành chuỗi `P` |

Ví dụ:

```xml
<select id="findById" resultType="orderRow">
    SELECT id, status_code
    FROM purchase_order
    WHERE id = #{id}
</select>
```

`orderRow` chỉ là cách đặt tên lớp kết quả. Bí danh không tự làm cột `status_code` được chuyển thành một enum theo mã nghiệp vụ. Việc ánh xạ cột vào thuộc tính và chuyển đổi giá trị vẫn cần cấu hình thích hợp.

Tương tự, `TypeHandler` không đăng ký Mapper thành bean của Spring và không quyết định package nào được `@MapperScan` quét.

## 2. Cấu hình package trong application.yml

Với cơ chế tự cấu hình phù hợp của MyBatis Spring Boot starter:

```yaml
mybatis:
  mapper-locations: classpath*:mapper/**/*.xml
  type-aliases-package: example.order.model
  type-handlers-package: example.order.persistence.handler
```

Các giá trị chứa package Java, không phải vị trí file XML hoặc mẫu tên file:

```text
type-aliases-package  --> example.order.model
type-handlers-package --> example.order.persistence.handler
mapper-locations     --> classpath*:mapper/**/*.xml
```

Nếu có nhiều package, có thể khai báo danh sách phân tách bằng dấu phẩy theo cơ chế cấu hình tương ứng:

```yaml
mybatis:
  type-aliases-package: example.order.model,example.catalog.model
  type-handlers-package: example.order.persistence.handler,example.common.mybatis
```

Nên giữ phạm vi quét rõ ràng. Quét toàn bộ package gốc của ứng dụng làm tăng nguy cơ bí danh trùng tên và vô tình đăng ký handler không dành cho factory đang dùng.

Các thuộc tính này được starter áp dụng khi nó xây dựng factory theo đường tự cấu hình. Nếu ứng dụng tự tạo `SqlSessionFactory`, cần cấu hình package hoặc registry tương ứng ở chính factory đó; không mặc định YAML được áp dụng vào mọi factory thủ công.

## 3. Bí danh mặc định và @Alias

Khi một lớp được đăng ký qua package, MyBatis thông thường dùng tên lớp đơn giản làm bí danh nếu không có `@Alias` chỉ định tên khác.

```java
package example.order.model;

public class OrderRow {
    private Long id;
    private OrderStatus status;

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public OrderStatus getStatus() {
        return status;
    }

    public void setStatus(OrderStatus status) {
        this.status = status;
    }
}
```

Mapper có thể tham chiếu `orderRow`. Registry bí danh của MyBatis không phân biệt chữ hoa/chữ thường khi tra cứu; vì vậy `OrderRow` và `orderrow` không nên được thiết kế như hai bí danh khác nhau.

Muốn tên ổn định, tường minh hơn, dùng `@Alias`:

```java
package example.order.model;

import org.apache.ibatis.type.Alias;

@Alias("orderSnapshot")
public class OrderRow {
    // Các thuộc tính và accessor của model.
}
```

Đây là phương án đặt tên thay thế cho lớp phía trên, không phải hai lớp cùng tên cần đưa vào dự án. Sau khi chọn alias này, XML có thể dùng `type="orderSnapshot"` hoặc `resultType="orderSnapshot"`.

`@Alias` là metadata của MyBatis. Nó không tự biến model thành một bean Spring và không yêu cầu model có `@Component`.

## 4. Xung đột bí danh và giới hạn phạm vi

Giả sử hai package đều có `UserRow`:

```text
example.customer.model.UserRow
example.admin.model.UserRow
```

Nếu cả hai được đăng ký theo cùng tên đơn giản, chúng cùng muốn dùng bí danh `UserRow`. MyBatis không coi một bí danh là tên đại diện cho hai lớp khác nhau; cấu hình có thể thất bại vì xung đột.

Các hướng xử lý rõ ràng gồm:

- Đặt `@Alias` khác nhau, ví dụ `customerUserRow` và `adminUserRow`.
- Thu hẹp package được quét cho từng factory.
- Dùng tên lớp đầy đủ tại những vị trí cần tránh mơ hồ.

Trong các dự án có một kiểu gốc chung cho model persistence, có thể dùng thiết lập `type-aliases-super-type` để giới hạn những kiểu phù hợp khi quét. Chỉ sử dụng khi dự án thực sự có quy ước kế thừa tương ứng; không tạo quan hệ kế thừa chỉ để viết XML ngắn hơn.

Bí danh không phải bắt buộc. Dùng tên đầy đủ vẫn là lựa chọn hợp lệ và thường hữu ích khi đọc một cấu hình có nhiều miền dữ liệu.

## 5. Ví dụ TypeHandler cho enum có mã trong cơ sở dữ liệu

Giả sử nghiệp vụ dùng enum nhưng cột `status_code` lưu mã ngắn:

| Giá trị Java | Giá trị VARCHAR |
|---|---|
| `OrderStatus.NEW` | `N` |
| `OrderStatus.PAID` | `P` |
| `OrderStatus.CANCELLED` | `C` |

Enum:

```java
package example.order.model;

public enum OrderStatus {
    NEW("N"),
    PAID("P"),
    CANCELLED("C");

    private final String databaseCode;

    OrderStatus(String databaseCode) {
        this.databaseCode = databaseCode;
    }

    public String getDatabaseCode() {
        return databaseCode;
    }

    public static OrderStatus fromDatabaseCode(String code) {
        for (OrderStatus status : values()) {
            if (status.databaseCode.equals(code)) {
                return status;
            }
        }
        throw new IllegalArgumentException("Mã trạng thái không hợp lệ: " + code);
    }
}
```

Nếu chỉ dùng cơ chế enum mặc định mà không có cấu hình chuyển đổi phù hợp, không nên kỳ vọng MyBatis tự biết rằng `PAID` tương ứng chuỗi `P`. Cần một hợp đồng chuyển đổi tường minh.

## 6. Triển khai và đăng ký handler

Đặt lớp dưới package đã khai báo trong `type-handlers-package`:

```java
package example.order.persistence.handler;

import java.sql.CallableStatement;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

import example.order.model.OrderStatus;
import org.apache.ibatis.type.BaseTypeHandler;
import org.apache.ibatis.type.JdbcType;
import org.apache.ibatis.type.MappedJdbcTypes;
import org.apache.ibatis.type.MappedTypes;

@MappedTypes(OrderStatus.class)
@MappedJdbcTypes(value = JdbcType.VARCHAR, includeNullJdbcType = true)
public class OrderStatusTypeHandler extends BaseTypeHandler<OrderStatus> {

    @Override
    public void setNonNullParameter(PreparedStatement statement,
                                    int index,
                                    OrderStatus parameter,
                                    JdbcType jdbcType) throws SQLException {
        statement.setString(index, parameter.getDatabaseCode());
    }

    @Override
    public OrderStatus getNullableResult(ResultSet resultSet,
                                          String columnName)
            throws SQLException {
        return decode(resultSet.getString(columnName));
    }

    @Override
    public OrderStatus getNullableResult(ResultSet resultSet,
                                          int columnIndex)
            throws SQLException {
        return decode(resultSet.getString(columnIndex));
    }

    @Override
    public OrderStatus getNullableResult(CallableStatement statement,
                                          int columnIndex)
            throws SQLException {
        return decode(statement.getString(columnIndex));
    }

    private OrderStatus decode(String databaseCode) throws SQLException {
        if (databaseCode == null) {
            return null;
        }
        try {
            return OrderStatus.fromDatabaseCode(databaseCode);
        } catch (IllegalArgumentException ex) {
            throw new SQLException("Không đọc được mã trạng thái đơn hàng", ex);
        }
    }
}
```

Handler giữ quy tắc mã hóa và giải mã tại một chỗ. Nó xử lý SQL `NULL` thành `null`, đồng thời báo lỗi khi gặp mã không nằm trong hợp đồng thay vì âm thầm biến thành một trạng thái khác.

Lớp không chứa trạng thái theo từng truy vấn hoặc từng người dùng. Handler được đăng ký vào cấu hình và có thể được sử dụng qua nhiều lời gọi, nên không lưu `Connection`, `ResultSet` hay giá trị đang đọc vào field để dùng lại.

## 7. Ý nghĩa của MappedTypes và MappedJdbcTypes

`@MappedTypes(OrderStatus.class)` xác định kiểu Java mà handler phục vụ. `@MappedJdbcTypes(JdbcType.VARCHAR)` chỉ định kiểu JDBC liên quan.

Khi chọn handler, MyBatis xét thông tin kiểu Java, kiểu JDBC và cấu hình ánh xạ hiện có. Không nên suy luận rằng một handler đã được quét thì nó tự thay thế mọi chuyển đổi trong mọi statement.

### 7.1. includeNullJdbcType không nói về giá trị SQL NULL

Trong ví dụ, `includeNullJdbcType=true` giúp đăng ký cả trường hợp chọn handler với JDBC type không được chỉ định trong registry lookup. Trường hợp này có thể xuất hiện khi ánh xạ kết quả có Java type nhưng chưa cung cấp JDBC type tường minh.

Đây không phải cờ yêu cầu biến một giá trị `null` thành chuỗi `NULL`, cũng không phải cách bật khả năng lưu cột nullable.

Khi tham số Java bằng `null`, việc bind JDBC còn liên quan kiểu JDBC được statement khai báo và cơ chế xử lý null của MyBatis/driver. Với một tham số nullable, ghi `jdbcType` tường minh thường giúp hợp đồng rõ hơn:

```xml
#{status,jdbcType=VARCHAR}
```

### 7.2. Nhiều handler cho cùng kiểu cần chủ đích rõ ràng

Nếu một enum có hai cách lưu khác nhau ở hai cột, chỉ đăng ký hai handler tổng quát cho cùng Java/JDBC type sẽ tạo ra lựa chọn khó dự đoán hoặc phụ thuộc thứ tự cấu hình.

Có thể chọn handler tường minh ở từng mapping khi thật sự có nhiều biểu diễn. Cách này giúp người đọc SQL biết chính xác cột đó dùng quy tắc nào.

## 8. Sử dụng trong Mapper XML

Với model `OrderRow` đã đăng ký alias mặc định và handler đã có trong registry:

```xml
<mapper namespace="example.order.persistence.mapper.OrderMapper">

    <resultMap id="orderMap" type="orderRow">
        <id property="id" column="id"/>
        <result property="status"
                column="status_code"
                javaType="example.order.model.OrderStatus"
                jdbcType="VARCHAR"/>
    </resultMap>

    <select id="findById" resultMap="orderMap">
        SELECT id, status_code
        FROM purchase_order
        WHERE id = #{id}
    </select>

    <insert id="insert" parameterType="orderRow">
        INSERT INTO purchase_order (id, status_code)
        VALUES (#{id}, #{status,jdbcType=VARCHAR})
    </insert>

</mapper>
```

Interface tương ứng:

```java
package example.order.persistence.mapper;

import example.order.model.OrderRow;
import org.apache.ibatis.annotations.Param;

public interface OrderMapper {
    OrderRow findById(@Param("id") long id);

    int insert(OrderRow order);
}
```

Với `OrderStatus.PAID`, handler ghi chuỗi `P`. Khi đọc `status_code='P'`, handler trả `OrderStatus.PAID` cho thuộc tính `status`.

Nếu muốn chỉ định handler tường minh tại một điểm:

```xml
<result property="status"
        column="status_code"
        typeHandler="example.order.persistence.handler.OrderStatusTypeHandler"/>
```

```xml
#{status,jdbcType=VARCHAR,typeHandler=example.order.persistence.handler.OrderStatusTypeHandler}
```

Đây là các dạng thay thế cho mapping tương ứng, không phải yêu cầu viết lặp cả hai cách trên cùng một thuộc tính. Dùng tên đầy đủ cho handler cũng giúp phân biệt nó với alias của model kết quả.

## 9. Quét package không đồng nghĩa Spring dependency injection

Khi MyBatis tạo handler từ lớp tìm thấy trong package, không nên mặc định rằng đối tượng đó đã đi qua đầy đủ vòng đời bean Spring. Một field `@Autowired` hoặc constructor cần service bên ngoài có thể không được xử lý như khi tạo bean thông thường.

Với handler thuần chuyển đổi dữ liệu, giữ triển khai đơn giản và không phụ thuộc service thường là lựa chọn dễ kiểm soát nhất.

Nếu handler thực sự cần được Spring tạo, starter có cơ chế tích hợp các bean `TypeHandler` phù hợp. Khi dùng cách đó, cần xác định rõ nơi đăng ký và tránh quét lại cùng lớp theo một đường khác gây nhiều instance hoặc ghi đè đăng ký ngoài ý muốn.

Trong cấu hình factory thủ công, việc một `TypeHandler` là bean Spring chưa đủ chứng minh nó được đưa vào registry của mọi factory. Mã tạo factory phải liên kết các handler mong muốn.

## 10. Nhiều SqlSessionFactory

Mỗi factory có một cấu hình MyBatis cùng registry riêng. Một alias hoặc handler được đăng ký vào factory A không tự xuất hiện trong factory B.

Ví dụ một factory đọc dữ liệu bán hàng và một factory đọc báo cáo có thể cần những package handler khác nhau. Khi tự tạo từng factory, cấu hình tường minh các package hoặc handler cho mỗi bên.

Đừng dùng một cấu hình package toàn cục như lời bảo đảm rằng mọi nguồn dữ liệu trong ứng dụng đều có cùng registry. Trước hết, xác định Mapper đang dùng factory nào qua cấu hình scan và template.

## 11. Kiểm tra registry thực tế

Có thể kiểm tra cấu hình của factory đang phục vụ Mapper:

```java
Configuration configuration = sqlSessionFactory.getConfiguration();

Class<?> orderType = configuration.getTypeAliasRegistry()
        .resolveAlias("orderRow");

TypeHandler<OrderStatus> handler = configuration.getTypeHandlerRegistry()
        .getTypeHandler(OrderStatus.class, JdbcType.VARCHAR);

System.out.println(orderType.getName());
System.out.println(handler == null ? "Không có handler" : handler.getClass().getName());
```

`Configuration` ở đây là `org.apache.ibatis.session.Configuration`, không phải annotation cấu hình của Spring. `TypeHandler` và `JdbcType` thuộc `org.apache.ibatis.type`.

Nếu dùng `@Alias("orderSnapshot")`, cần tra cứu đúng alias đã chọn. Kiểm tra registry xác nhận việc đăng ký nhưng chưa thay thế thử nghiệm đọc/ghi, bởi statement vẫn có thể chọn mapping hoặc handler khác tường minh.

## 12. Kiểm chứng chuyển đổi hai chiều

Một thử nghiệm tích hợp nên xác nhận cả dữ liệu JDBC và đối tượng Java:

| Kịch bản | Kết quả cần quan sát |
|---|---|
| Ghi `OrderStatus.NEW` | Cột nhận mã `N`, không phải tên enum `NEW` |
| Đọc mã `P` | Thuộc tính nhận `OrderStatus.PAID` |
| Đọc SQL `NULL` khi schema cho phép | Thuộc tính nhận `null` theo hợp đồng |
| Đọc mã không hợp lệ | Báo lỗi có ngữ cảnh, không âm thầm đổi sang trạng thái khác |
| Dùng alias trong resultMap | Factory phân giải đúng lớp model |
| Có nhiều factory | Mỗi Mapper dùng registry của factory được chỉ định |

Khi kiểm tra ghi rồi đọc lại qua MyBatis, nên tránh để local cache che mất lần truy vấn đọc cần quan sát. Có thể đọc bằng phiên/giao dịch mới sau khi hoàn tất ghi, hoặc kiểm tra trực tiếp cột bằng một công cụ JDBC thích hợp trong phép thử.

Chỉ kiểm tra `insert` không ném lỗi chưa đủ: handler sai vẫn có thể ghi một chuỗi hợp lệ về mặt SQL nhưng sai mã nghiệp vụ. Cần kiểm tra giá trị thực sự được lưu và giá trị Java nhận lại.

## 13. Các lỗi cấu hình thường gặp

| Hiện tượng | Điểm cần kiểm tra |
|---|---|
| Không phân giải được alias | Tên package, `@Alias`, classpath và factory thực tế |
| Lỗi alias đã được ánh xạ | Các lớp trùng tên đơn giản hoặc alias trùng không phân biệt hoa/thường |
| Enum được lưu thành tên thay vì mã | Handler có được đăng ký và được chọn cho tham số không |
| Ghi đúng nhưng đọc sai | ResultMap, Java type/JDBC type và các hàm `getNullableResult` |
| Handler có field dependency bằng null | Đối tượng có thực sự do Spring tạo hay do package scan của MyBatis tạo |
| Chỉ một nguồn dữ liệu hoạt động | Registry của từng factory và Mapper scan tương ứng |
| Thêm YAML nhưng hành vi không đổi | Factory thủ công hoặc nguồn cấu hình khác đang được dùng |

Tách riêng ba câu hỏi khi chẩn đoán: lớp có được tìm thấy không, nó có được đăng ký vào đúng registry không và statement có chọn nó không. Mỗi bước có thể đúng trong khi bước tiếp theo vẫn sai.

## 14. Nguyên tắc tổ chức package

Đặt model có alias trong phạm vi dễ kiểm soát, đặt handler ở package chuyên biệt và ghi rõ hợp đồng chuyển đổi của mỗi handler. Dùng alias để làm XML dễ đọc, nhưng giữ tên đủ phân biệt giữa các miền dữ liệu.

Với TypeHandler, ưu tiên quy tắc chuyển đổi hai chiều rõ ràng, xử lý null và dữ liệu không hợp lệ có chủ đích. Sau khi đăng ký package, kiểm chứng bằng factory và SQL thật để bảo đảm cấu hình không chỉ tồn tại trong YAML mà đã tham gia đúng vào quá trình ánh xạ của ứng dụng.
