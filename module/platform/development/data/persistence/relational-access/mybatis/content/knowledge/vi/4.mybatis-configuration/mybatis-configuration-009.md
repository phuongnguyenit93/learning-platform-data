# Đăng ký typeHandlers và phạm vi áp dụng

## Mục tiêu bài học

Một thuộc tính Java và một cột SQL không phải lúc nào cũng có cùng cách biểu diễn. Ví dụ, ứng dụng dùng enum `TicketStatus.NEW`, còn DB lưu mã `N`. MyBatis cần một quy tắc để chuyển enum thành mã khi ghi và chuyển mã thành enum khi đọc. Thành phần thực hiện quy tắc đó là **TypeHandler**.

Trong chương **Cấu hình** của module **MYBATIS**, bài này tập trung vào cách đăng ký TypeHandler và xác định phạm vi tác động. Nhờ đó, ứng dụng Java vẫn chủ động viết SQL, đồng thời ánh xạ tham số và kết quả nhất quán. Kiến thức này nối cấu hình với Mapper, `resultMap`, SQL động, giao dịch, cache, batch và tích hợp Spring Boot ở những phần tiếp theo.

Sau bài học, bạn có thể:

- Giải thích TypeHandler được dùng ở chiều ghi và chiều đọc.
- Đăng ký bằng XML, quét package hoặc cấu hình Java.
- Phân biệt đăng ký trong registry với chỉ định handler cho một ánh xạ cụ thể.
- Xác định vai trò của `javaType`, `jdbcType`, `@MappedTypes` và `@MappedJdbcTypes`.
- Xử lý `NULL`, mã không hợp lệ và nhiều cách lưu cùng một kiểu Java.
- Kiểm thử phạm vi tác động trước khi dùng một handler cho toàn bộ cấu hình.

## 1. TypeHandler tham gia vào đâu?

TypeHandler là cầu nối giữa kiểu Java và JDBC. Nó không thay thế câu SQL và không quyết định những bản ghi nào được đọc hoặc cập nhật.

```mermaid
flowchart LR
    A[Giá trị Java] --> B[TypeHandler: bind tham số]
    B --> C[PreparedStatement]
    C --> D[Cơ sở dữ liệu]
    D --> E[ResultSet hoặc CallableStatement]
    E --> F[TypeHandler: đọc giá trị]
    F --> G[Giá trị Java]
```

Hai chiều sử dụng chính:

| Chiều | Ví dụ | Công việc của handler |
| --- | --- | --- |
| Java → JDBC | Bind `TicketStatus.NEW` vào cột VARCHAR | Chuyển thành `N`, gọi setter JDBC phù hợp |
| JDBC → Java | Đọc `N` từ cột VARCHAR | Lấy chuỗi, chuyển thành `TicketStatus.NEW` |

MyBatis đã có nhiều handler cho những kiểu thông dụng như chuỗi, số, ngày giờ và enum. Chỉ viết handler riêng khi cách biểu diễn hoặc quy tắc chuyển đổi thực sự khác với handler có sẵn.

Chẳng hạn, `BigDecimal` với cột `DECIMAL` thường không cần handler tùy chỉnh chỉ để lưu tiền. Quy tắc tính tiền, scale và làm tròn vẫn phải được thiết kế ở nơi phù hợp, không mặc nhiên được giải quyết bằng việc đăng ký TypeHandler.

## 2. Registry và phạm vi cấu hình

### 2.1. TypeHandlerRegistry lưu các quan hệ kiểu

Mỗi đối tượng `Configuration` có một `TypeHandlerRegistry`. Registry giúp MyBatis chọn handler dựa trên kiểu Java, kiểu JDBC và thông tin ánh xạ có sẵn.

Có thể hình dung một quan hệ đăng ký như sau:

```text
Kiểu Java: TicketStatus
Kiểu JDBC: VARCHAR
Handler: TicketStatusTypeHandler
```

Đăng ký này có nghĩa handler là ứng viên khi MyBatis cần chuyển đổi cặp kiểu tương ứng. Nó không có nghĩa handler được chọn bằng tên cột `status` hoặc tự quét nội dung dữ liệu để đoán ý định nghiệp vụ.

### 2.2. “Toàn cục” là toàn Configuration liên quan

Trong bài, đăng ký **toàn cục** nghĩa là đăng ký vào registry của một `Configuration`. Những Mapper thuộc cấu hình đó có thể chịu tác động khi có ánh xạ kiểu phù hợp.

Điều này không có nghĩa:

- Mọi `SqlSessionFactory` trong JVM đều tự nhận handler.
- Một handler tự áp dụng cho mọi cột có cùng tên.
- Mọi cột VARCHAR đều bị chuyển thành enum.
- Handler chỉ sống trong một session hoặc một giao dịch.

Hai factory có hai cấu hình độc lập cần được cấu hình tương ứng nếu muốn dùng cùng quy tắc. Các session mở từ một factory thường sử dụng chung cấu hình và những handler đã được cấu hình cho factory đó.

Vì handler có thể được dùng đồng thời qua nhiều session, hãy thiết kế nó không giữ trạng thái thay đổi theo từng yêu cầu. Không lưu connection, tham số đang xử lý hoặc người dùng hiện tại vào field của handler.

## 3. Ví dụ: enum lưu bằng mã trong VARCHAR

### 3.1. Mô hình dữ liệu

Giả sử ứng dụng theo dõi công việc bằng enum:

```java
package example.ticket;

public enum TicketStatus {
    NEW("N"),
    IN_PROGRESS("P"),
    DONE("D");

    private final String databaseCode;

    TicketStatus(String databaseCode) {
        this.databaseCode = databaseCode;
    }

    public String getDatabaseCode() {
        return databaseCode;
    }

    public static TicketStatus fromDatabaseCode(String code) {
        for (TicketStatus status : values()) {
            if (status.databaseCode.equals(code)) {
                return status;
            }
        }
        throw new IllegalArgumentException("Mã trạng thái không hợp lệ: " + code);
    }
}
```

Bảng minh họa:

```sql
CREATE TABLE ticket (
    id BIGINT PRIMARY KEY,
    status VARCHAR(1)
);
```

Cột `status` được phép NULL trong ví dụ để quan sát đầy đủ hành vi giá trị rỗng. Nếu nghiệp vụ không cho trạng thái rỗng, hãy bổ sung `NOT NULL` và kiểm tra đầu vào thích hợp.

Không dùng `ordinal()` làm mã lưu trữ chỉ vì nó cho ra một số. Thay đổi thứ tự enum có thể làm ý nghĩa dữ liệu đã lưu thay đổi. Mã lưu trữ tường minh giúp tách biểu diễn DB khỏi vị trí hằng enum.

### 3.2. Triển khai handler

```java
package example.ticket.type;

import example.ticket.TicketStatus;
import java.sql.CallableStatement;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import org.apache.ibatis.type.BaseTypeHandler;
import org.apache.ibatis.type.JdbcType;
import org.apache.ibatis.type.MappedJdbcTypes;
import org.apache.ibatis.type.MappedTypes;

@MappedTypes(TicketStatus.class)
@MappedJdbcTypes(value = JdbcType.VARCHAR, includeNullJdbcType = true)
public final class TicketStatusTypeHandler
        extends BaseTypeHandler<TicketStatus> {

    @Override
    public void setNonNullParameter(
            PreparedStatement statement,
            int index,
            TicketStatus parameter,
            JdbcType jdbcType) throws SQLException {
        statement.setString(index, parameter.getDatabaseCode());
    }

    @Override
    public TicketStatus getNullableResult(
            ResultSet resultSet,
            String columnName) throws SQLException {
        return decode(resultSet.getString(columnName));
    }

    @Override
    public TicketStatus getNullableResult(
            ResultSet resultSet,
            int columnIndex) throws SQLException {
        return decode(resultSet.getString(columnIndex));
    }

    @Override
    public TicketStatus getNullableResult(
            CallableStatement statement,
            int columnIndex) throws SQLException {
        return decode(statement.getString(columnIndex));
    }

    private TicketStatus decode(String code) throws SQLException {
        if (code == null) {
            return null;
        }
        try {
            return TicketStatus.fromDatabaseCode(code);
        } catch (IllegalArgumentException ex) {
            throw new SQLException("Không chuyển đổi được mã trạng thái", ex);
        }
    }
}
```

Handler triển khai cả ba đường đọc để hành vi không phụ thuộc việc giá trị được lấy bằng tên cột, chỉ số cột hay tham số đầu ra của callable statement.

Với `getString`, SQL NULL được trả thành Java `null`; ví dụ kiểm tra trực tiếp chuỗi đó. Nếu dùng các getter primitive như `getInt`, cần kiểm tra `wasNull()` khi muốn phân biệt SQL NULL với số `0`.

Handler không tự đổi chuỗi rỗng, khoảng trắng hoặc mã lạ thành `NEW`. Những trường hợp đó khác với NULL và cần chính sách rõ ràng. Trong ví dụ, mã lạ làm thao tác đọc thất bại để dữ liệu sai không bị che giấu.

## 4. Đăng ký bằng XML

### 4.1. Khai báo theo lớp handler

Thêm phần tử sau vào cấu hình MyBatis:

```xml
<typeHandlers>
    <typeHandler handler="example.ticket.type.TicketStatusTypeHandler" />
</typeHandlers>
```

Đây là một đoạn trong `mybatis-config.xml`, không phải một Mapper XML độc lập. Trong thứ tự cấu hình XML, phần `typeHandlers` nằm sau `typeAliases` nếu có, và trước các phần về object factory, plugins, environments hoặc mappers tương ứng.

Với lớp ví dụ, MyBatis dùng thông tin `@MappedTypes` và `@MappedJdbcTypes` khi đăng ký. Generic `BaseTypeHandler<TicketStatus>` cũng cung cấp thông tin kiểu hữu ích cho các đường đăng ký hỗ trợ suy ra kiểu; annotation giúp ý định rõ ràng hơn.

### 4.2. Khai báo javaType và jdbcType tường minh

Cũng có thể giới hạn cặp kiểu ngay trong XML:

```xml
<typeHandlers>
    <typeHandler
        javaType="example.ticket.TicketStatus"
        jdbcType="VARCHAR"
        handler="example.ticket.type.TicketStatusTypeHandler" />
</typeHandlers>
```

Đây là lựa chọn thay thế để minh họa đăng ký tường minh. Không cần thêm cả hai đoạn chỉ để dùng một handler.

Khi khai báo `jdbcType` cụ thể trong mục đăng ký, hãy kiểm tra những ánh xạ đọc không cung cấp `jdbcType` có tìm được handler theo chính sách lựa chọn hay không. Không suy ra rằng mọi đường đăng ký đều tự tạo cùng tập khóa registry chỉ vì dùng chung một lớp có annotation.

Nếu muốn kết quả ổn định cho một result mapping quan trọng, có thể chỉ định `jdbcType` và handler ngay tại result mapping thay vì dựa vào suy luận.

### 4.3. Quét package

```xml
<typeHandlers>
    <package name="example.ticket.type" />
</typeHandlers>
```

Quét package giảm việc liệt kê từng lớp nhưng làm cấu hình phụ thuộc vào những handler thực sự được đóng gói trong package đó. Các handler được phát hiện cần cung cấp đủ thông tin kiểu để đăng ký đúng.

Nên dành package rõ ràng cho handler và tránh quét một vùng quá rộng chứa các triển khai thử nghiệm. Việc thêm một lớp mới vào package được quét có thể làm thay đổi registry dù không sửa XML.

Nếu hai handler cùng cạnh tranh một cặp kiểu, đừng dựa vào thứ tự quét package để chọn handler nghiệp vụ. Dùng kiểu Java chuyên biệt, khai báo tường minh hoặc chỉ định theo từng ánh xạ.

## 5. Đăng ký bằng Configuration Java

Với cấu hình Java, đăng ký trước khi hoàn tất bootstrap và đưa factory vào sử dụng:

```java
Configuration configuration = new Configuration(environment);

configuration.getTypeHandlerRegistry()
    .register(TicketStatusTypeHandler.class);

configuration.addMapper(TicketMapper.class);

SqlSessionFactory factory = new SqlSessionFactoryBuilder()
    .build(configuration);
```

Đoạn này giả định `environment` đã chứa DataSource và TransactionFactory phù hợp, còn các lớp đã được import. Lớp handler có annotation như ví dụ, nên registry có thông tin kiểu để đăng ký.

Thứ tự có ý nghĩa: cấu hình registry trước khi nạp những Mapper cần lựa chọn handler giúp tránh ánh xạ được xây dựng với cấu hình chưa đầy đủ. Không đăng ký thêm handler tùy tiện trong khi những thread khác đang sử dụng factory.

Có thể đăng ký cặp kiểu với một instance:

```java
configuration.getTypeHandlerRegistry().register(
    TicketStatus.class,
    JdbcType.VARCHAR,
    new TicketStatusTypeHandler()
);
```

Đây là một phương án đăng ký khác, không phải bước bắt buộc sau đoạn đăng ký theo lớp. Với cách chỉ rõ cặp kiểu, cần cân nhắc riêng việc tra cứu không có `jdbcType`; một mapping cục bộ có handler tường minh sẽ loại bỏ sự mơ hồ đó.

Mã Java cho phép ứng dụng tự tạo handler có phụ thuộc cấu hình, nhưng không có nghĩa mọi cơ chế tạo handler đều thực hiện dependency injection. Đăng ký theo tên lớp trong MyBatis thuần cần lớp có cách khởi tạo phù hợp; muốn truyền một dịch vụ hoặc cấu hình vào handler phải chủ động thiết kế cách tạo instance.

## 6. Phạm vi của javaType, jdbcType và annotation

### 6.1. javaType xác định kiểu phía Java

`javaType="example.ticket.TicketStatus"` liên quan đến kiểu giá trị được chuyển đổi. Nó không có nghĩa cột phải tên `ticket_status` hoặc bảng phải tên `ticket`.

Nếu đăng ký handler cho một kiểu quá rộng như `String`, mọi ánh xạ chuỗi phù hợp trong cấu hình có thể bị ảnh hưởng. Một quy tắc chỉ đúng cho mã trạng thái không nên được đăng ký thành quy tắc chung cho email, tên người dùng và mô tả.

Khi một ý nghĩa dữ liệu cần quy tắc riêng nhưng đang dùng cùng kiểu cơ bản, có thể cân nhắc tạo kiểu Java chuyên biệt, chẳng hạn `CustomerCode` hoặc `Money`, thay vì thay đổi toàn bộ handler của `String` hay `BigDecimal`.

### 6.2. jdbcType xác định họ biểu diễn JDBC

`JdbcType.VARCHAR` là kiểu JDBC phục vụ việc đăng ký hoặc ánh xạ. Nó không phải một tên cột và không mô tả đầy đủ mọi kiểu dữ liệu đặc thù của DB.

Một cột JSON, một domain type hoặc một kiểu do extension cung cấp có thể cần quy tắc driver riêng. Chỉ đặt `jdbcType=VARCHAR` không đảm bảo mọi DB sẽ chấp nhận cách bind tương ứng.

Ngoài ra, tham số `jdbcType` truyền vào handler không bắt buộc luôn khác null ở mọi đường gọi. Trong ví dụ, `setNonNullParameter` chủ động dùng `setString`, nên không phụ thuộc việc đọc field từ tham số đó.

### 6.3. Hai ý nghĩa khác nhau của chữ null

`includeNullJdbcType=true` rất dễ bị hiểu nhầm. Nó liên quan đến **khóa tra cứu handler khi không có jdbcType được chỉ định**, không có nghĩa “tự chuyển SQL NULL thành enum” hoặc “cho phép cột nhận NULL”.

| Tình huống | Ý nghĩa |
| --- | --- |
| Registry tra cứu với jdbcType không được chỉ định | Tìm handler theo kiểu Java mà không có khóa JDBC cụ thể |
| Giá trị tham số Java bằng null | Cần bind SQL NULL theo kiểu JDBC phù hợp |
| Cột kết quả là SQL NULL | Handler phải trả về giá trị Java theo hợp đồng, ở đây là null |

Ba tình huống này cần được xử lý riêng. Annotation đăng ký không thay thế quy tắc null trong mã handler hoặc ràng buộc của bảng.

### 6.4. Vì sao includeNullJdbcType hữu ích khi đọc?

Trong một result mapping, MyBatis có thể biết kiểu thuộc tính Java nhưng không có `jdbcType` khai báo tường minh. Vì vậy, đăng ký chỉ cho cặp `(TicketStatus, VARCHAR)` chưa diễn đạt trực tiếp khóa `(TicketStatus, không chỉ định JDBC)`.

Với cách đăng ký theo annotation của ví dụ, `includeNullJdbcType=true` bổ sung khả năng tra cứu không chỉ định JDBC. Một số tình huống registry còn có thể chọn một handler duy nhất phù hợp cho kiểu Java, nhưng không nên dựa vào điều đó khi có nhiều ứng viên.

Điều quan trọng là kiểm tra đúng đường đăng ký và mapping thực tế. Khi cần bảo đảm một cột dùng một quy tắc xác định, dùng `typeHandler` tường minh tại cột đó.

## 7. Chỉ định handler cho một tham số hoặc một kết quả

### 7.1. Tham số SQL có handler riêng

```xml
INSERT INTO ticket (id, status)
VALUES (
    #{id},
    #{status,
      javaType=example.ticket.TicketStatus,
      jdbcType=VARCHAR,
      typeHandler=example.ticket.type.TicketStatusTypeHandler}
)
```

Ở đây handler được chọn cho chính parameter mapping `status`. `jdbcType=VARCHAR` cũng giúp định rõ kiểu SQL khi giá trị Java là null.

Với `BaseTypeHandler`, giá trị null được xử lý qua đường bind null của lớp nền; `setNonNullParameter` dành cho giá trị khác null. Nếu ứng dụng muốn lưu một sentinel thay cho null, đó là chính sách khác cần thiết kế rõ, không được thực hiện bằng cách giả định `setNonNullParameter` sẽ nhận null.

### 7.2. Result mapping có handler riêng

```xml
<resultMap id="ticketResult" type="example.ticket.Ticket">
    <id property="id" column="id" />
    <result property="status"
            column="status"
            javaType="example.ticket.TicketStatus"
            jdbcType="VARCHAR"
            typeHandler="example.ticket.type.TicketStatusTypeHandler" />
</resultMap>
```

Chỉ định này áp dụng cho ánh xạ cột vào thuộc tính cụ thể. Nó không tự biến lớp handler thành mặc định cho mọi Mapper khác.

Với Mapper annotation, có các vị trí cấu hình tương ứng như thuộc tính `typeHandler` trong `@Result`. Nguyên tắc vẫn là phân biệt đăng ký rộng trong registry với lựa chọn cục bộ ở ánh xạ.

### 7.3. Một kiểu Java có hai cách lưu

Giả sử bảng mới lưu `N`, `P`, `D`, còn bảng cũ lưu tên enum `NEW`, `IN_PROGRESS`, `DONE`. Đăng ký một handler mã làm mặc định cho `TicketStatus` không thể tự biết mỗi bảng dùng định dạng nào, vì cả hai cột đều có thể là VARCHAR.

Với cột lưu tên enum, có thể chỉ định handler tên enum của MyBatis tại đúng ánh xạ:

```xml
<result property="status"
        column="status_name"
        javaType="example.ticket.TicketStatus"
        jdbcType="VARCHAR"
        typeHandler="org.apache.ibatis.type.EnumTypeHandler" />
```

Ở chiều ghi, cần chỉ định tương ứng:

```xml
#{status,
  javaType=example.ticket.TicketStatus,
  jdbcType=VARCHAR,
  typeHandler=org.apache.ibatis.type.EnumTypeHandler}
```

`EnumTypeHandler` là handler có sẵn dùng biểu diễn tên enum. Ví dụ này cần dữ liệu DB khớp tên hằng enum; nó không đọc mã `N` theo quy tắc của handler tùy chỉnh.

Đây là hai ví dụ ánh xạ cho bảng cũ, không thay đổi bảng `ticket` chỉ có cột `status` ở phần chính. Khi cho phép nhiều cách lưu, kiểm soát **cả đọc lẫn ghi** để không tạo dữ liệu mà chiều ngược lại không hiểu.

## 8. Ví dụ Mapper sử dụng đăng ký toàn cục

### 8.1. JavaBean và interface

```java
package example.ticket;

public class Ticket {
    private Long id;
    private TicketStatus status;

    public Ticket() {
    }

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public TicketStatus getStatus() {
        return status;
    }

    public void setStatus(TicketStatus status) {
        this.status = status;
    }
}
```

```java
package example.ticket;

import org.apache.ibatis.annotations.Param;

public interface TicketMapper {
    int insert(
        @Param("id") long id,
        @Param("status") TicketStatus status
    );

    Ticket findById(@Param("id") long id);
}
```

### 8.2. Mapper XML

Đoạn này giả định handler đã được đăng ký theo annotation như phần 4.1 hoặc phần 5 và Mapper được nạp vào cùng cấu hình:

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
    PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
    "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="example.ticket.TicketMapper">
    <resultMap id="ticketResult" type="example.ticket.Ticket">
        <id property="id" column="id" />
        <result property="status"
                column="status"
                javaType="example.ticket.TicketStatus"
                jdbcType="VARCHAR" />
    </resultMap>

    <insert id="insert">
        INSERT INTO ticket (id, status)
        VALUES (
            #{id},
            #{status,javaType=example.ticket.TicketStatus,jdbcType=VARCHAR}
        )
    </insert>

    <select id="findById" resultMap="ticketResult">
        SELECT id, status
        FROM ticket
        WHERE id = #{id}
    </select>
</mapper>
```

Mapper không ghi `typeHandler` tại từng vị trí, vì cặp kiểu được tra qua registry. Việc khai báo kiểu tường minh ở đây làm ví dụ dễ theo dõi và tránh phụ thuộc khả năng suy ra kiểu từ các tham số được đóng trong map của `@Param`.

### 8.3. Luồng đọc và ghi

Trong một session dùng giao dịch do ứng dụng quản lý:

```java
try (SqlSession session = factory.openSession(false)) {
    try {
        TicketMapper mapper = session.getMapper(TicketMapper.class);
        mapper.insert(101L, TicketStatus.NEW);
        Ticket ticket = mapper.findById(101L);

        if (ticket == null || ticket.getStatus() != TicketStatus.NEW) {
            throw new IllegalStateException("Kết quả chuyển đổi không đúng");
        }

        session.commit();
    } catch (RuntimeException ex) {
        session.rollback();
        throw ex;
    }
}
```

Đoạn gọi giả định factory đã được cấu hình cùng nguồn dữ liệu, bảng, handler và Mapper; các kiểu được import phù hợp. Nó minh họa luồng chuyển đổi, không thay thế mã bootstrap đầy đủ.

Khi ghi, handler chuyển `NEW` thành `N`. Khi đọc cột trạng thái, handler chuyển `N` thành `NEW`. SQL và tham số bind vẫn được giữ riêng, không cần chèn chuỗi enum bằng `${...}`.

Một lần đọc lại trong cùng session hữu ích để kiểm tra luồng, nhưng kiểm thử tích hợp nên có thêm bước đọc bằng session mới và xác nhận giá trị vật lý trong DB. Cache không nên che mất lỗi chuyển đổi hoặc lỗi commit.

## 9. MyBatis lựa chọn handler như thế nào?

Có thể dùng trình tự tư duy sau khi kiểm tra một ánh xạ:

1. **Có handler được chỉ định tường minh không?** Nếu có, xem đúng lớp và kiểu mà ánh xạ đó cung cấp.
2. **Kiểu Java thực sự là gì?** Có thể suy ra từ thuộc tính, khai báo parameter mapping hoặc dữ liệu thời điểm chạy, tùy đường xử lý.
3. **Kiểu JDBC có được chỉ định không?** Điều này ảnh hưởng khóa tra cứu và bind null.
4. **Registry của đúng Configuration có đăng ký phù hợp không?** Kiểm tra các khóa cụ thể và khả năng tra cứu không chỉ định JDBC.
5. **Có nhiều quy tắc cạnh tranh không?** Nếu có, làm rõ bằng mapping cục bộ hoặc tách kiểu dữ liệu.

Registry có cơ chế tìm cặp kiểu phù hợp, có thể dùng đăng ký không chỉ định JDBC hoặc lựa chọn duy nhất trong những trường hợp hỗ trợ. Không nên coi bảng tư duy trên là mô tả đầy đủ mọi nhánh nội bộ cho enum, kiểu chưa xác định hoặc ánh xạ tự động.

Đặc biệt, một `Map<String, Object>` có thể cung cấp ít thông tin kiểu tĩnh hơn JavaBean có thuộc tính cụ thể. Khi kiểu dữ liệu không rõ, khai báo `javaType`, `jdbcType` hoặc `typeHandler` tại vị trí quan trọng giúp giảm phụ thuộc vào suy luận.

Handler được chọn không dựa trên tên nghiệp vụ của cột. Hai cột `status` ở hai bảng khác nhau không tự nhận quy tắc khác nhau nếu registry chỉ thấy cùng một kiểu Java và JDBC.

## 10. Phạm vi trong Spring Boot và ứng dụng nhiều factory

Khi tích hợp Spring Boot, ứng dụng có thể đăng ký handler qua cơ chế quét package hoặc tùy biến cấu hình của bộ tích hợp. Điều cần xác định là registry cuối cùng của factory mà Mapper thực sự sử dụng.

Một handler có mặt trên classpath hoặc được khai báo là bean không tự chứng minh nó đã tham gia đúng `SqlSessionFactory` trong mọi cấu hình, nhất là khi ứng dụng tự tạo nhiều factory.

Với nhiều nguồn dữ liệu:

- Xác định Mapper thuộc factory nào.
- Đăng ký những handler cần thiết vào cấu hình của factory tương ứng.
- Kiểm tra mỗi DB dùng cùng hay khác cách biểu diễn dữ liệu.
- Chỉ để một thành phần rõ ràng chịu trách nhiệm thiết lập registry cho từng factory.

Không đặt việc đăng ký handler trong mỗi lời gọi service. Registry thuộc cấu hình, còn giao dịch và session thuộc ngữ cảnh làm việc; đây là những phạm vi khác nhau.

Handler cũng không nên thực hiện truy vấn phụ hoặc gọi dịch vụ mạng để chuyển một mã cơ bản. Những thao tác đó làm việc ánh xạ khó dự đoán, có thể tăng số truy vấn và gắn dữ liệu với trạng thái bên ngoài. Nếu chuyển đổi đòi hỏi nghiệp vụ hoặc tải thêm dữ liệu, cân nhắc xử lý ở tầng phù hợp hơn.

## 11. Kiểm thử cách chuyển đổi và phạm vi tác động

### 11.1. Những trường hợp dữ liệu cần có

| Trường hợp | Kết quả mong đợi của ví dụ |
| --- | --- |
| Ghi `TicketStatus.NEW` | DB lưu `N` |
| Đọc `P` | Java nhận `IN_PROGRESS` |
| Ghi trạng thái null | Bind SQL NULL với kiểu JDBC phù hợp |
| Đọc SQL NULL | Java nhận null |
| Đọc mã `X` | Báo lỗi chuyển đổi, không tự đổi thành trạng thái khác |
| Đọc chuỗi rỗng nếu DB cho phép | Xử lý theo chính sách mã không hợp lệ, khác với null |
| Cột khác có Java type String | Không tự nhận handler của TicketStatus |

Với các DB có quy tắc đặc thù về chuỗi rỗng, cần kiểm tra hành vi thực tế của DB và driver trước khi khẳng định có thể phân biệt mọi trạng thái như trên.

### 11.2. Kiểm tra cả hai chiều

Chỉ kiểm tra enum sau khi đọc chưa đủ. Cần xác nhận giá trị vật lý đã ghi vào DB để tránh trường hợp cả hai chiều cùng sử dụng một quy tắc sai nhưng tình cờ khớp nhau.

Một kiểm thử tích hợp có ý nghĩa có thể:

1. Ghi `DONE` qua Mapper và commit.
2. Kiểm tra trực tiếp cột DB chứa `D`.
3. Mở session mới và xác nhận kết quả là `DONE`.
4. Đưa mã không hợp lệ vào dữ liệu thử rồi xác nhận Mapper báo lỗi.
5. Kiểm tra một mapping cục bộ dùng tên enum để bảo đảm nó không bị quy tắc mã chi phối ngoài ý muốn.

Unit test có thể kiểm tra hàm chuyển mã hoặc tương tác setter/getter JDBC, nhưng kiểm thử với DB/driver thích hợp mới xác nhận đầy đủ bind null, kiểu cột và đường đọc thực tế.

### 11.3. Batch và lỗi chuyển đổi

Handler không tự quản lý commit hoặc rollback. Khi bind tham số lỗi, ứng dụng vẫn cần xử lý giao dịch theo cơ chế đang dùng.

Với batch, không mặc nhiên cho rằng mọi lỗi chuyển đổi đều chờ đến lúc flush: chuyển giá trị Java để bind có thể xảy ra khi tích lũy lệnh, còn lỗi DB có thể xuất hiện khi thực thi batch. Cần kiểm thử cả thời điểm phát sinh lỗi và việc rollback những thao tác liên quan.

## 12. Các lỗi thường gặp

| Dấu hiệu | Điều cần kiểm tra |
| --- | --- |
| Enum được lưu thành tên thay vì mã | Handler tùy chỉnh có được đăng ký hoặc được chọn tại parameter mapping không? |
| Ghi đúng nhưng đọc lỗi | Result mapping có dùng cùng quy tắc, javaType và jdbcType không? |
| Handler không được tìm thấy khi đọc | Đường đăng ký, tra cứu không chỉ định JDBC, includeNullJdbcType và mapping cục bộ |
| Chỉ một factory dùng đúng handler | Registry của các factory còn lại đã được cấu hình chưa? |
| Chuỗi ở nhiều cột bị chuyển đổi bất ngờ | Đăng ký quá rộng cho String hoặc kiểu cơ bản khác |
| Giá trị null gặp lỗi JDBC | jdbcType của tham số, chính sách null và driver |
| Mã sai bị biến thành trạng thái mặc định | Logic decode đang che giấu dữ liệu không hợp lệ |
| Hành vi thay đổi khi thêm một handler | Cặp kiểu cạnh tranh hoặc phụ thuộc thứ tự đăng ký/quét |
| Đúng khi chạy đơn lẻ, sai khi đồng thời | Handler đang giữ trạng thái thay đổi theo lần gọi |

Khi cần quan sát, kiểm tra lớp handler được chọn, kiểu Java/JDBC và Mapper đang sử dụng. Tránh log dữ liệu nhạy cảm chỉ để chứng minh handler đã chạy.

## 13. Bài tập tự kiểm tra

### Bài 1 — Xác định phạm vi

Một handler cho `TicketStatus` và VARCHAR được đăng ký vào factory A. Factory B có cấu hình riêng, dùng cùng interface Mapper. B có tự nhận handler không?

**Hướng trả lời:** không chỉ vì dùng cùng interface. Cần đăng ký handler vào cấu hình B hoặc chỉ định tường minh trong những mapping B nạp, rồi kiểm tra hành vi thực tế.

### Bài 2 — Phân biệt hai loại null

Giải thích vì sao `includeNullJdbcType=true` không thay thế `jdbcType=VARCHAR` ở một tham số Java có thể null.

**Hướng trả lời:** thuộc tính annotation liên quan đăng ký khóa tra cứu không có JDBC type, còn `jdbcType` ở parameter mapping giúp bind giá trị null theo kiểu SQL. Chúng giải quyết hai việc khác nhau.

### Bài 3 — Chọn phạm vi hẹp

Một bảng lưu tên enum, bảng khác lưu mã một ký tự. Cả hai cùng dùng `TicketStatus`. Có nên đăng ký hai handler cho cùng cặp kiểu và dựa vào tên bảng không?

**Hướng trả lời:** không. Registry không chọn theo tên bảng. Chỉ định handler theo từng parameter/result mapping hoặc thiết kế kiểu Java riêng phù hợp để quy tắc không mơ hồ.

### Bài 4 — Tìm lỗi che giấu dữ liệu

Một handler trả về `NEW` khi gặp mọi mã không nhận diện được. Điều gì xảy ra nếu DB đang chứa mã sai do nhập liệu hoặc do phiên bản ứng dụng khác?

**Hướng trả lời:** dữ liệu sai bị biểu diễn thành trạng thái hợp lệ, có thể làm nghiệp vụ chạy sai mà không phát hiện. Cần chính sách mã lạ rõ ràng; ví dụ trong bài chọn báo lỗi chuyển đổi.

## 14. Điểm cần ghi nhớ

Đăng ký TypeHandler là khai báo quy tắc chuyển đổi cho registry của một cấu hình. Chỉ định `typeHandler` tại tham số hoặc kết quả là lựa chọn quy tắc cho một ánh xạ cụ thể. Phạm vi càng rộng, cần kiểm tra càng kỹ những dữ liệu có thể bị ảnh hưởng.

Hãy bắt đầu từ **kiểu Java, kiểu JDBC, cách biểu diễn trong DB và chính sách null**, rồi chọn phạm vi đăng ký. Kiểm thử cả giá trị vật lý được ghi và đối tượng nhận lại giúp bạn sử dụng TypeHandler nhất quán mà không làm các Mapper khác thay đổi ngoài dự định.
