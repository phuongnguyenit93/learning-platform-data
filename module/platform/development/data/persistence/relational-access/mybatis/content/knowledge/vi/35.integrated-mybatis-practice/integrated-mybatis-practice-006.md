# Viết TypeHandler cho giá trị nghiệp vụ có mã riêng

Một enum Java có tên `NEW`, `PAID`, `CANCELLED`, nhưng database lưu các mã `N`, `P`, `C`. Nếu dùng ánh xạ enum theo tên, ứng dụng sẽ ghi hoặc đọc một biểu diễn không đúng với hợp đồng của cột.

Bài thực hành này xây một `TypeHandler` chuyển đổi giữa giá trị nghiệp vụ và mã lưu trữ. Handler phải làm đúng ở cả chiều ghi, chiều đọc, giá trị null và mã không được nhận biết; sau đó được kiểm thử độc lập và kiểm thử qua mapper thật.

Bài thuộc chương **Thực hành tổng hợp** của **MYBATIS**, kết hợp model Java, mapper, `resultMap`, tham số JDBC và tích hợp Spring Boot. Ví dụ dùng tập trạng thái đóng, nên enum là một mô hình phù hợp. Với một tập mã mở được quản lý động, cần cân nhắc value object hoặc mô hình tham chiếu khác thay vì mặc định mọi mã đều phải là enum.

## 1. Xác định hợp đồng mã trước khi viết handler

| Giá trị Java | Mã database | Ý nghĩa |
|---|---|---|
| `OrderStatus.NEW` | `N` | Mới tạo |
| `OrderStatus.PAID` | `P` | Đã thanh toán |
| `OrderStatus.CANCELLED` | `C` | Đã hủy |
| `null` | SQL `NULL` | Chưa có trạng thái, nếu nghiệp vụ cho phép |

Các quy tắc của bài:

- Mã là chuỗi phân biệt hoa thường, không tự trim hoặc đổi hoa thường khi đọc.
- Mã không thuộc tập được hỗ trợ phải bị phát hiện, không tự đổi thành một trạng thái hợp lệ khác.
- SQL `NULL` được giữ là Java `null`.
- Java null không được ghi thành chuỗi `"null"`, chuỗi rỗng hoặc một mã mặc định tùy ý.
- Việc đổi tên hằng enum không làm thay đổi mã lưu trữ khi thuộc tính mã vẫn được giữ nguyên.

Nếu trạng thái bắt buộc theo nghiệp vụ, service hoặc schema cần áp dụng quy tắc đó. Handler biểu diễn null đúng không có nghĩa mọi thao tác đều được phép nhận null.

## 2. Tạo enum có mã tường minh

```java
package example.order.domain;

public enum OrderStatus {
    NEW("N"),
    PAID("P"),
    CANCELLED("C");

    private final String code;

    OrderStatus(String code) {
        this.code = code;
    }

    public String getCode() {
        return code;
    }

    public static OrderStatus fromCode(String code) {
        if (code == null) {
            throw new IllegalArgumentException(
                    "Order status code must not be null");
        }

        for (OrderStatus status : values()) {
            if (status.code.equals(code)) {
                return status;
            }
        }

        throw new IllegalArgumentException(
                "Unsupported order status code");
    }
}
```

Với ba giá trị, vòng lặp này đơn giản và đủ rõ. Nếu chuyển sang map tra cứu cho một tập lớn, cần kiểm tra mã trùng khi khởi tạo thay vì để một giá trị ghi đè giá trị khác.

### Không lưu ordinal cho một hợp đồng mã riêng

`ordinal()` phụ thuộc vị trí hằng trong khai báo enum. Chèn hoặc sắp xếp lại các hằng có thể làm ý nghĩa số lưu trong database thay đổi.

Tương tự, `name()` biểu diễn tên hằng Java, không phải tự động là mã nghiệp vụ. Bài này cố ý tách:

```text
Tên hằng: PAID
Mã lưu:  P
```

`EnumTypeHandler` mặc định theo tên và `EnumOrdinalTypeHandler` theo thứ tự không thay thế được hợp đồng mã `N/P/C` đang cần.

## 3. Tạo TypeHandler với đầy đủ các đường đọc

```java
package example.order.mybatis;

import java.sql.CallableStatement;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

import example.order.domain.OrderStatus;
import org.apache.ibatis.type.BaseTypeHandler;
import org.apache.ibatis.type.JdbcType;
import org.apache.ibatis.type.MappedJdbcTypes;
import org.apache.ibatis.type.MappedTypes;

@MappedTypes(OrderStatus.class)
@MappedJdbcTypes(
    value = JdbcType.VARCHAR,
    includeNullJdbcType = true
)
public final class OrderStatusTypeHandler
        extends BaseTypeHandler<OrderStatus> {

    @Override
    public void setNonNullParameter(
            PreparedStatement statement,
            int index,
            OrderStatus parameter,
            JdbcType jdbcType) throws SQLException {
        statement.setString(index, parameter.getCode());
    }

    @Override
    public OrderStatus getNullableResult(
            ResultSet resultSet,
            String columnName) throws SQLException {
        return decode(resultSet.getString(columnName));
    }

    @Override
    public OrderStatus getNullableResult(
            ResultSet resultSet,
            int columnIndex) throws SQLException {
        return decode(resultSet.getString(columnIndex));
    }

    @Override
    public OrderStatus getNullableResult(
            CallableStatement statement,
            int columnIndex) throws SQLException {
        return decode(statement.getString(columnIndex));
    }

    private OrderStatus decode(String code) throws SQLException {
        if (code == null) {
            return null;
        }

        try {
            return OrderStatus.fromCode(code);
        } catch (IllegalArgumentException exception) {
            throw new SQLException(
                    "Unsupported order status code from database",
                    exception);
        }
    }
}
```

Handler không giữ dữ liệu của lời gọi trong field và không có trạng thái thay đổi theo request. Một instance có thể được MyBatis tái sử dụng cho nhiều lần bind hoặc đọc.

### 3.1 Vai trò của từng phương thức

| Phương thức | Được dùng để làm gì? |
|---|---|
| `setNonNullParameter` | Ghi một giá trị Java khác null vào `PreparedStatement` |
| `getNullableResult(ResultSet, String)` | Đọc cột theo nhãn hoặc tên cột |
| `getNullableResult(ResultSet, int)` | Đọc cột theo vị trí |
| `getNullableResult(CallableStatement, int)` | Đọc giá trị từ callable statement, chẳng hạn một tham số đầu ra phù hợp |

Không chỉ cài đặt một đường đọc rồi trả null ở các đường còn lại. Cách ánh xạ hoặc loại statement khác có thể sử dụng overload khác và tạo lỗi khó phát hiện.

### 3.2 Vì sao không cần wasNull sau getString?

`ResultSet.getString` trả null khi giá trị SQL là `NULL`, nên helper `decode` phân biệt được trường hợp đó trực tiếp.

Với các getter JDBC kiểu primitive như `getInt`, SQL `NULL` có thể được biểu diễn ban đầu bằng 0. Một handler đọc số phải kiểm tra `wasNull()` hoặc dùng cơ chế đọc phù hợp để không nhầm null với giá trị 0 hợp lệ.

Quy tắc xử lý null phụ thuộc API JDBC đã chọn, không phải mọi handler đều có thể sao chép cùng một mẫu đọc.

### 3.3 includeNullJdbcType không có nghĩa “chấp nhận giá trị null”

`@MappedTypes` mô tả kiểu Java mà handler xử lý. `@MappedJdbcTypes` mô tả kiểu JDBC liên quan khi đăng ký.

`includeNullJdbcType=true` cho phép đăng ký handler cho cả tình huống lựa chọn handler không chỉ định một `JdbcType` cụ thể. Nó hữu ích với một số đường phân giải mapping kết quả.

Từ `null` trong thuộc tính này nói về khóa phân giải kiểu JDBC, không phải giá trị SQL `NULL`. Việc giá trị null được đọc/ghi thế nào vẫn do handler, lớp cơ sở và cấu hình bind quyết định.

## 4. Chọn hành vi với mã không được nhận biết

Trong bài, mã `X` làm phát sinh lỗi thay vì trở thành `NEW` hoặc null.

Lý do là ba trạng thái có ý nghĩa khác nhau. Nếu dữ liệu không được hiểu mà handler tự gán một trạng thái hợp lệ, tầng nghiệp vụ có thể đưa ra quyết định sai mà không biết việc chuyển đổi đã thất bại.

Các lựa chọn khác có thể phù hợp trong một domain khác:

- Một giá trị `UNKNOWN` có ý nghĩa rõ ràng và được xử lý ở mọi nơi.
- Một value object giữ nguyên mã chưa được nhận biết để chuyển tiếp hoặc hiển thị theo chính sách.
- Một cơ chế tương thích đọc mã cũ và mã mới trong giai đoạn migration.

Không chọn fallback chỉ để làm exception biến mất. Quy tắc cho giá trị chưa biết phải là một phần của hợp đồng nghiệp vụ và tương thích phiên bản.

Lỗi đọc của `BaseTypeHandler` có thể được MyBatis bọc thêm thành `ResultMapException` hoặc exception tích hợp khác. Khi chẩn đoán, đọc nguyên nhân bên trong để phân biệt dữ liệu sai mã với lỗi truy cập cột.

## 5. Chuẩn bị bảng và đối tượng domain

Schema mẫu:

```sql
CREATE TABLE order_ticket (
    id BIGINT PRIMARY KEY,
    status_code VARCHAR(1),
    CHECK (status_code IS NULL OR status_code IN ('N', 'P', 'C'))
);
```

Cột nullable để bài thực hành kiểm tra cả nhánh null. Nếu nghiệp vụ yêu cầu bắt buộc, thêm `NOT NULL` và kiểm tra đầu vào tương ứng thay vì thay đổi handler để che null.

Dùng `VARCHAR(1)` giúp hợp đồng biểu diễn mã rõ trong ví dụ. Nếu schema dùng `CHAR` hoặc một kiểu database riêng, cần kiểm tra padding, collation và cách driver trả giá trị thay vì tự trim mọi dữ liệu.

Đối tượng:

```java
package example.order.domain;

public class Ticket {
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

Domain dùng `OrderStatus`, không buộc các service phải truyền chuỗi `"P"` hoặc so sánh mã database ở nhiều nơi. Chuyển đổi biểu diễn lưu trữ được tập trung vào handler.

## 6. Gắn handler tường minh vào mapper XML

Mapper:

```java
package example.order.persistence;

import java.util.List;

import example.order.domain.OrderStatus;
import example.order.domain.Ticket;
import org.apache.ibatis.annotations.Mapper;
import org.apache.ibatis.annotations.Param;

@Mapper
public interface TicketMapper {
    void insert(Ticket ticket);

    Ticket findById(@Param("ticketId") long ticketId);

    List<Ticket> findByStatus(@Param("status") OrderStatus status);
}
```

XML:

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
    PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
    "https://mybatis.org/dtd/mybatis-3-mapper.dtd">

<mapper namespace="example.order.persistence.TicketMapper">

    <resultMap id="ticketMap" type="example.order.domain.Ticket">
        <id property="id" column="id"/>
        <result property="status"
                column="status_code"
                javaType="example.order.domain.OrderStatus"
                jdbcType="VARCHAR"
                typeHandler="example.order.mybatis.OrderStatusTypeHandler"/>
    </resultMap>

    <insert id="insert">
        INSERT INTO order_ticket (id, status_code)
        VALUES (
            #{id,jdbcType=BIGINT},
            #{status,javaType=example.order.domain.OrderStatus,jdbcType=VARCHAR,typeHandler=example.order.mybatis.OrderStatusTypeHandler}
        )
    </insert>

    <select id="findById"
            resultMap="ticketMap"
            useCache="false">
        SELECT id, status_code
        FROM order_ticket
        WHERE id = #{ticketId,jdbcType=BIGINT}
    </select>

    <select id="findByStatus"
            resultMap="ticketMap"
            useCache="false">
        SELECT id, status_code
        FROM order_ticket
        WHERE
        <choose>
            <when test="status != null">
                status_code = #{status,javaType=example.order.domain.OrderStatus,jdbcType=VARCHAR,typeHandler=example.order.mybatis.OrderStatusTypeHandler}
            </when>
            <otherwise>
                status_code IS NULL
            </otherwise>
        </choose>
        ORDER BY id
    </select>

</mapper>
```

Cách gắn tường minh phù hợp khi muốn nhìn thấy chính xác cột nào dùng handler. Nó cũng giúp bài thực hành không phụ thuộc vào việc package scan đã đăng ký handler hay chưa.

`insert` nhận một POJO không có `@Param`, nên các thuộc tính `id` và `status` ở gốc. Hai phương thức còn lại có tên tham số rõ ràng qua `@Param`.

### Vì sao query null dùng IS NULL?

Ngay cả khi handler bind null đúng kiểu, biểu thức `status_code = NULL` không mang nghĩa tìm các dòng có cột null trong SQL.

`findByStatus(null)` trong bài được định nghĩa là tìm các ticket chưa có trạng thái, nên XML chọn `IS NULL`. Nếu domain không cho phép tìm kiểu đó, service nên từ chối null thay vì sử dụng nhánh này.

Đây là logic truy vấn, khác với logic chuyển đổi kiểu của handler.

## 7. Đăng ký tự động khi handler là quy ước của cả kiểu

Nếu mọi ánh xạ `OrderStatus` đều dùng mã này, có thể đăng ký trong registry thay vì lặp `typeHandler` ở từng chỗ.

Với MyBatis Spring Boot Starter:

```yaml
mybatis:
  mapper-locations: classpath:/mappers/*.xml
  type-handlers-package: example.order.mybatis
```

Với cấu hình MyBatis XML:

```xml
<typeHandlers>
    <typeHandler handler="example.order.mybatis.OrderStatusTypeHandler"/>
</typeHandlers>
```

Đây là hai cách cấu hình theo cơ chế tích hợp, không phải yêu cầu phải dùng đồng thời.

Các annotation `@MappedTypes` và `@MappedJdbcTypes` chỉ mô tả việc đăng ký; chúng không tự làm mọi factory tìm thấy handler nếu không có bước scan hoặc đăng ký tương ứng.

Sau khi đăng ký đúng, các mapping có thể được viết ngắn hơn:

```xml
<result property="status"
        column="status_code"
        javaType="example.order.domain.OrderStatus"
        jdbcType="VARCHAR"/>
```

```xml
#{status,javaType=example.order.domain.OrderStatus,jdbcType=VARCHAR}
```

Khi rút gọn, giữ kiểm thử tích hợp để xác nhận registry thực sự chọn handler mong muốn. Với nhiều `SqlSessionFactory`, kiểm tra từng factory cần sử dụng nó.

### Khi không nên đăng ký quá rộng

Nếu cùng một kiểu Java được lưu theo nhiều cách ở các cột khác nhau, đăng ký toàn cục có thể chọn sai biểu diễn. Khi đó dùng mapping tường minh hoặc tách kiểu nghiệp vụ cho các hợp đồng khác nhau.

Không thay `defaultEnumTypeHandler` toàn ứng dụng bằng một handler chỉ hiểu `OrderStatus` với kỳ vọng mọi enum sẽ tự dùng đúng mã. Các enum khác có thể có cấu trúc và chính sách hoàn toàn khác.

Handler này cũng không thay đổi JSON hoặc cách controller chuyển chuỗi HTTP thành enum. Đó là các cơ chế chuyển đổi khác cần được cấu hình riêng nếu hợp đồng API yêu cầu.

## 8. Kiểm thử handler độc lập

Ví dụ JUnit 5 và Mockito:

```java
package example.order.mybatis;

import java.sql.CallableStatement;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Types;

import example.order.domain.OrderStatus;
import org.apache.ibatis.executor.result.ResultMapException;
import org.apache.ibatis.type.JdbcType;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoMoreInteractions;
import static org.mockito.Mockito.when;

class OrderStatusTypeHandlerTest {

    private final OrderStatusTypeHandler handler =
            new OrderStatusTypeHandler();

    @Test
    void writesBusinessCode() throws SQLException {
        PreparedStatement statement = mock(PreparedStatement.class);

        handler.setParameter(
                statement, 1, OrderStatus.PAID, JdbcType.VARCHAR);

        verify(statement).setString(1, "P");
        verifyNoMoreInteractions(statement);
    }

    @Test
    void writesSqlNullWithDeclaredJdbcType() throws SQLException {
        PreparedStatement statement = mock(PreparedStatement.class);

        handler.setParameter(statement, 1, null, JdbcType.VARCHAR);

        verify(statement).setNull(1, Types.VARCHAR);
        verifyNoMoreInteractions(statement);
    }

    @Test
    void readsThroughAllJdbcOverloads() throws SQLException {
        ResultSet resultSet = mock(ResultSet.class);
        CallableStatement callable = mock(CallableStatement.class);
        when(resultSet.getString("status_code")).thenReturn("N");
        when(resultSet.getString(2)).thenReturn("P");
        when(callable.getString(3)).thenReturn("C");

        assertEquals(
                OrderStatus.NEW,
                handler.getResult(resultSet, "status_code"));
        assertEquals(
                OrderStatus.PAID,
                handler.getResult(resultSet, 2));
        assertEquals(
                OrderStatus.CANCELLED,
                handler.getResult(callable, 3));
    }

    @Test
    void preservesSqlNullOnRead() throws SQLException {
        ResultSet resultSet = mock(ResultSet.class);
        when(resultSet.getString("status_code")).thenReturn(null);

        assertNull(handler.getResult(resultSet, "status_code"));
    }

    @Test
    void rejectsUnknownCode() throws SQLException {
        ResultSet resultSet = mock(ResultSet.class);
        when(resultSet.getString("status_code")).thenReturn("X");

        assertThrows(
                ResultMapException.class,
                () -> handler.getResult(resultSet, "status_code"));
    }
}
```

Các test gọi API `setParameter` và `getResult` của `BaseTypeHandler`, nên có kiểm tra cả nhánh null và cách lớp cơ sở bọc lỗi đọc, không chỉ gọi helper `decode`.

Các trường hợp domain nên kiểm tra thêm:

```text
fromCode("N") -> NEW
fromCode("P") -> PAID
fromCode("C") -> CANCELLED
fromCode("n") -> bị từ chối theo hợp đồng phân biệt hoa thường
fromCode("")  -> bị từ chối
fromCode(null) -> bị từ chối ở API domain; handler xử lý SQL NULL riêng
```

Không cần một test kỳ vọng mã không hợp lệ xuất hiện được trong bảng có check constraint. Handler vẫn cần phát hiện dữ liệu ngoài hợp đồng vì có thể gặp schema cũ, dữ liệu legacy hoặc một phiên bản schema đã mở rộng mã trước reader.

## 9. Kiểm thử round trip qua mapper thật

Kiểm thử độc lập chưa xác nhận XML, registry, kiểu cột hoặc driver. Cần thêm kiểm thử tích hợp với mapper thật.

Ví dụ dùng MyBatis Spring Boot Test và một datasource kiểm thử. XML ở trên cần nằm trong đường dẫn tài nguyên mà cấu hình nạp được:

```java
package example.order.persistence;

import javax.sql.DataSource;

import example.order.domain.OrderStatus;
import example.order.domain.Ticket;
import org.junit.jupiter.api.Test;
import org.mybatis.spring.boot.test.autoconfigure.MybatisTest;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.jdbc.Sql;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;

@MybatisTest
@Sql(statements = {
    "CREATE TABLE order_ticket ("
        + "id BIGINT PRIMARY KEY, "
        + "status_code VARCHAR(1), "
        + "CHECK (status_code IS NULL "
        + "OR status_code IN ('N', 'P', 'C')))"
})
class TicketMapperTest {

    @Autowired
    private TicketMapper mapper;

    @Autowired
    private DataSource dataSource;

    @Test
    void storesCodesAndReadsDomainValues() {
        JdbcTemplate jdbc = new JdbcTemplate(dataSource);

        Ticket first = new Ticket();
        first.setId(1L);
        first.setStatus(OrderStatus.NEW);
        mapper.insert(first);

        assertEquals(
                "N",
                jdbc.queryForObject(
                        "SELECT status_code FROM order_ticket WHERE id = ?",
                        String.class,
                        1L));
        assertEquals(OrderStatus.NEW, mapper.findById(1L).getStatus());

        Ticket second = new Ticket();
        second.setId(2L);
        second.setStatus(null);
        mapper.insert(second);

        assertNull(jdbc.queryForObject(
                "SELECT status_code FROM order_ticket WHERE id = ?",
                String.class,
                2L));
        assertNull(mapper.findById(2L).getStatus());

        assertEquals(1L,
                mapper.findByStatus(OrderStatus.NEW).get(0).getId().longValue());
        assertEquals(2L,
                mapper.findByStatus(null).get(0).getId().longValue());
    }
}
```

Ví dụ giả định schema kiểm thử sạch và package mapper được quét. Nếu dự án đã tạo schema bằng migration, dùng fixture theo cơ chế đó thay vì tạo lại bảng trong test.

`JdbcTemplate` dùng cùng datasource và cơ chế transaction Spring trong test. Việc đọc cột bằng JDBC xác nhận database thật sự lưu `N`, không phải chỉ kiểm tra một vòng chuyển đổi có thể cùng sai ở cả hai chiều.

Bổ sung assertion số phần tử của các danh sách khi mở rộng fixture, để kiểm thử không vô tình bỏ qua các dòng không mong muốn.

Với driver sản phẩm, chạy thêm kiểm thử bind null và đọc mã bằng chính database/driver đích. Database nhúng hữu ích cho vòng phản hồi nhanh nhưng không thay thế việc kiểm chứng kiểu và hành vi JDBC đặc thù.

## 10. Null được xử lý ở lớp nào?

Ở đường bind thông thường:

```text
Mapper lấy giá trị status.
Nếu giá trị null và mapping thiếu jdbcType, MyBatis dùng jdbcTypeForNull.
BaseTypeHandler xử lý nhánh null bằng kiểu JDBC nhận được.
setNonNullParameter chỉ được gọi khi giá trị khác null.
```

Trong XML bài này, `jdbcType=VARCHAR` được khai báo tại placeholder. Vì vậy Java null được bind bằng kiểu phù hợp của cột, không cần dựa vào một fallback chung.

Nếu chỉ thêm logic null trong `setNonNullParameter`, logic đó không có tác dụng cho nhánh null do lớp cơ sở xử lý. Đây là lý do kiểm thử nên đi qua `setParameter`.

Ở chiều đọc, helper `decode` nhận null từ `getString` và trả Java null. Handler không tự quyết định liệu domain có cho phép trạng thái thiếu hay không; quy tắc bắt buộc thuộc về hợp đồng thao tác và schema.

## 11. Tương thích khi bộ mã thay đổi

Giả sử một release mới thêm trạng thái có mã `R`. Dù cột vẫn là `VARCHAR(1)`, reader cũ trong bài sẽ từ chối mã đó.

Một lộ trình cần xem xét:

1. Mở rộng schema hoặc constraint nếu cần.
2. Triển khai reader có thể hiểu mã mới và xử lý đúng nghiệp vụ.
3. Chỉ bật writer tạo mã mới sau khi các reader cần hỗ trợ đã tương thích.
4. Cập nhật kiểm thử cho cả dữ liệu cũ và mới.

Nếu đổi một mã đã tồn tại, cần xác định đọc được những biểu diễn nào trong giai đoạn chuyển tiếp và biểu diễn chuẩn nào sẽ được ghi. Việc hỗ trợ hai mã đầu vào không có nghĩa hai mã được coi là hai trạng thái khác nhau.

Không thay mã trong enum rồi xem dữ liệu cũ sẽ tự đổi theo. `TypeHandler` là bộ chuyển đổi tại ranh giới JDBC, không tự chạy migration trên những bản ghi đã lưu.

Nếu mã mở rộng thường xuyên bởi dữ liệu cấu hình, một value object giữ mã tường minh có thể phù hợp hơn enum. Khi đó vẫn cần xác định validation, mã chưa biết và nơi tra ý nghĩa; không đưa một truy vấn tham chiếu riêng vào mỗi lần handler đọc một dòng vì có thể tạo N+1.

## 12. Giữ handler nhỏ và có một trách nhiệm

Handler nên thực hiện chuyển đổi biểu diễn:

```text
OrderStatus <-> mã JDBC
```

Không nên đặt trong handler:

- Gọi API ngoài để tra trạng thái.
- Mở thêm session hoặc transaction.
- Tự cập nhật các bảng khác khi đọc dữ liệu.
- Quyết định quyền người dùng hoặc chuyển trạng thái nghiệp vụ.
- Giữ dữ liệu của lần gọi hiện tại trong field dùng chung.

Những việc đó làm một bước ánh xạ vốn có thể chạy cho mọi dòng trở nên khó dự đoán về hiệu năng và tác dụng phụ.

Một handler có thể được MyBatis tạo và quản lý theo cách đăng ký đã chọn. Ví dụ trong bài không có dependency bên ngoài, nên không phụ thuộc việc cơ chế đó có thực hiện injection theo Spring hay không.

## 13. Các lỗi thường gặp và cách khoanh vùng

| Triệu chứng | Điểm cần kiểm tra |
|---|---|
| Database lưu `NEW` thay vì `N` | Handler theo tên enum vẫn được chọn hoặc handler mã chưa được gắn đúng |
| Đọc mã `P` không được | ResultMap/registry có chọn đúng handler và kiểu Java không? |
| Ghi null báo lỗi JDBC | Placeholder có `jdbcType=VARCHAR` và driver có chấp nhận kiểu bind không? |
| Null trở thành một trạng thái cụ thể | Có fallback domain hoặc handler làm mất ý nghĩa null không? |
| Chỉ một số truy vấn đọc sai | Overload đọc, alias hoặc mapping của statement đó có khác không? |
| Có annotation nhưng handler không chạy | Package scan hoặc đăng ký có áp dụng vào đúng factory không? |
| Cột trả chuỗi có khoảng trắng | Kiểu cột, padding, dữ liệu và hợp đồng chuẩn hóa có khớp không? |
| Release mới làm reader cũ lỗi | Writer đã tạo mã ngoài tập reader cũ hỗ trợ chưa? |
| Một enum khác bắt đầu lỗi | Phạm vi đăng ký handler hoặc default enum handler có quá rộng không? |

Khi hoàn thành bài, cần chứng minh được ba điều: Java ghi đúng mã database, mã database đọc lại đúng giá trị nghiệp vụ và những biểu diễn ngoài hợp đồng không bị âm thầm biến thành dữ liệu hợp lệ. Một `TypeHandler` nhỏ, được gắn đúng phạm vi và có kiểm thử hai chiều sẽ giữ logic chuyển đổi nhất quán mà không làm SQL hoặc domain phải lặp lại cách xử lý mã ở nhiều nơi.