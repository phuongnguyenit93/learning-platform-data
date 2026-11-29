# TypeHandler trong đường ghi tham số và đọc kết quả

## 1. Mục tiêu và phạm vi

Trong chương **Kiến trúc** của module **MYBATIS**, TypeHandler là thành phần nối kiểu dữ liệu Java với cách đọc và ghi giá trị qua JDBC. Nó giúp câu SQL do lập trình viên chủ động viết có thể làm việc với các đối tượng Java theo một quy ước chuyển đổi nhất quán.

Ví dụ, ứng dụng dùng enum `OrderStatus.PAID`, nhưng cơ sở dữ liệu lưu ký tự `P`. Mapper xác định câu SQL, tên tham số và cấu trúc kết quả; TypeHandler chịu trách nhiệm chuyển `PAID` thành `P` khi bind tham số và chuyển `P` thành `PAID` khi đọc kết quả.

Sau bài học, bạn có thể:

- Xác định vị trí TypeHandler trên đường truyền tham số và đường nhận kết quả.
- Phân biệt kiểu Java, kiểu JDBC và kiểu cột thực tế.
- Đọc và triển khai các phương thức chính của `BaseTypeHandler`.
- Hiểu cách MyBatis chọn handler bằng registry hoặc cấu hình tường minh.
- Thiết kế chính sách đối với SQL NULL và dữ liệu không hợp lệ.
- Giải thích vì sao TypeHandler không thay thế SQL động, resultMap, giao dịch, cache hay batch.

Bài sử dụng mô hình API của MyBatis 3. Những đoạn mã tập trung vào cơ chế chuyển đổi; để thực thi cần có cấu hình nguồn dữ liệu, JDBC driver, schema và Mapper được nạp đúng.

## 2. Ba hệ kiểu cùng tham gia

| Hệ kiểu | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| Kiểu Java | `String`, `Long`, `BigDecimal`, `OrderStatus` | Giá trị và mô hình trong ứng dụng |
| Kiểu JDBC | `VARCHAR`, `BIGINT`, `DECIMAL` | Phân loại kiểu trong API JDBC; MyBatis biểu diễn bằng `JdbcType` |
| Kiểu cột của hệ quản trị | Cột ký tự, số, thời gian hoặc kiểu riêng của nhà cung cấp | Cách lưu trữ và quy tắc của cơ sở dữ liệu thực tế |

Ba hệ kiểu liên quan nhưng không đồng nhất. Một kiểu riêng của hệ quản trị có thể được driver biểu diễn bằng `OTHER`; hai driver cũng có thể có khác biệt khi xử lý cùng một nhóm dữ liệu.

TypeHandler làm việc trực tiếp với API JDBC như `PreparedStatement.setString`, `ResultSet.getString` hoặc `CallableStatement.getString`. Nó không tự thay đổi kiểu cột, bổ sung ràng buộc schema hoặc làm cho mọi kiểu dữ liệu đặc thù trở nên di động giữa các hệ quản trị.

Đặc biệt, thuộc tính `jdbcType` trong một mapping không phải phép ép kiểu SQL. Đặt `jdbcType=VARCHAR` không có nghĩa MyBatis đã thêm `CAST(... AS VARCHAR)` vào câu lệnh.

## 3. Vị trí trong đường đi của dữ liệu

### 3.1. Đường ghi tham số

Ở đây, “ghi tham số” là bind giá trị vào JDBC statement. Nó xảy ra cả trong SELECT có điều kiện, không chỉ ở INSERT hoặc UPDATE.

```text
Lời gọi Mapper với đối số Java
    -> Phân giải tham số và SQL động
    -> BoundSql cùng các ParameterMapping
    -> ParameterHandler lấy giá trị cho từng vị trí
    -> TypeHandler.setParameter(...)
    -> PreparedStatement.setXxx(...)
    -> JDBC driver và cơ sở dữ liệu
```

Với đoạn SQL:

```sql
SELECT id FROM purchase_order WHERE status = #{status}
```

MyBatis chuẩn bị SQL có placeholder JDBC:

```sql
SELECT id FROM purchase_order WHERE status = ?
```

Sau đó handler phù hợp chuyển giá trị Java và gán nó vào vị trí tham số. Chỉ số tham số JDBC bắt đầu từ **1**.

TypeHandler không được kỳ vọng trả về một mảnh SQL để chèn vào câu lệnh. Việc chuyển enum thành chuỗi vẫn là bind một giá trị, không phải ghép chuỗi SQL.

### 3.2. Đường đọc kết quả

```text
JDBC ResultSet
    -> ResultSetHandler xác định mapping
    -> TypeHandler.getResult(...)
    -> ResultSet.getXxx(...)
    -> Giá trị Java đã chuyển đổi
    -> Gán thuộc tính hoặc tham số constructor của đối tượng kết quả
```

`resultMap` quyết định cột nào tương ứng với thuộc tính nào. TypeHandler quyết định đọc giá trị cột đó thành kiểu Java nào và theo quy tắc chuyển đổi nào.

Nếu đọc được `P` nhưng gán nhầm vào thuộc tính không liên quan, đó là lỗi mapping. Nếu đúng cột `status` nhưng mã `P` bị chuyển nhầm thành `CANCELLED`, đó là lỗi chuyển đổi. Hai trách nhiệm cần được phân biệt khi chẩn đoán.

### 3.3. Hai chiều không nhất thiết được cấu hình giống nhau

Bạn có thể cấu hình handler riêng cho một tham số mà chưa cấu hình handler tương ứng ở resultMap. Khi đó ghi thành công không chứng minh đọc sẽ thành công, và ngược lại.

Để tạo một quy ước ổn định, phải xét cả hai chiều:

```text
Java -> JDBC: OrderStatus.PAID -> "P"
JDBC -> Java: "P" -> OrderStatus.PAID
```

Đối với dữ liệu hợp lệ, thường mong muốn phép ghi rồi đọc lại giữ nguyên ý nghĩa của giá trị ban đầu. Điều này không tự đúng nếu hai chiều dùng những handler khác nhau.

## 4. Hợp đồng TypeHandler và BaseTypeHandler

Interface `TypeHandler<T>` có các điểm vào chính tương đương:

```java
void setParameter(PreparedStatement ps, int index,
                  T parameter, JdbcType jdbcType) throws SQLException;

T getResult(ResultSet rs, String columnName) throws SQLException;

T getResult(ResultSet rs, int columnIndex) throws SQLException;

T getResult(CallableStatement cs, int columnIndex) throws SQLException;
```

Ba biến thể đọc phục vụ các đường sử dụng khác nhau: đọc theo tên cột, theo chỉ số cột và đọc giá trị từ `CallableStatement`, chẳng hạn tham số OUT của thủ tục lưu trữ khi được cấu hình phù hợp.

Thay vì triển khai trực tiếp toàn bộ interface, một handler tùy chỉnh thường kế thừa `BaseTypeHandler<T>` và triển khai:

```java
void setNonNullParameter(PreparedStatement ps, int index,
                         T parameter, JdbcType jdbcType) throws SQLException;

T getNullableResult(ResultSet rs, String columnName) throws SQLException;

T getNullableResult(ResultSet rs, int columnIndex) throws SQLException;

T getNullableResult(CallableStatement cs, int columnIndex) throws SQLException;
```

Tên `setNonNullParameter` có ý nghĩa cụ thể: với cách dùng thông thường của `BaseTypeHandler`, nhánh này dành cho tham số Java khác `null`. Nhánh bind SQL NULL được xử lý ở `setParameter` của lớp nền.

Tên `getNullableResult` không có nghĩa lớp nền sẽ tự kiểm tra NULL thay cho mọi triển khai. Handler phải đọc và giữ đúng ngữ nghĩa NULL của loại dữ liệu mà nó xử lý.

## 5. MyBatis chọn TypeHandler như thế nào?

### 5.1. Registry là nơi tra cứu handler

`TypeHandlerRegistry` chứa thông tin đăng ký handler theo kiểu Java và, khi cần, kiểu JDBC. MyBatis đã cung cấp nhiều handler cho những kiểu phổ biến như chuỗi, số và các kiểu thời gian được hỗ trợ.

Một cách hình dung:

```text
Kiểu Java + thông tin JDBC khả dụng
    -> Tra cứu registry hoặc dùng handler chỉ định tường minh
    -> Chuyển đổi giá trị tại lúc bind/đọc
```

Đây là mô hình khái niệm. Thông tin kiểu thực tế phụ thuộc vào vị trí mapping, chữ ký, đối tượng tham số và metadata kết quả; không phải mọi tình huống đều có sẵn đầy đủ cùng một cặp kiểu.

### 5.2. Chỉ định tường minh trong mapping

Ở tham số XML có thể viết:

```xml
#{status,
  jdbcType=VARCHAR,
  typeHandler=example.persistence.OrderStatusTypeHandler}
```

Trong resultMap:

```xml
<result property="status"
        column="status"
        javaType="example.persistence.OrderStatus"
        jdbcType="VARCHAR"
        typeHandler="example.persistence.OrderStatusTypeHandler" />
```

Cách này làm lựa chọn handler rõ ràng ngay tại câu SQL hoặc ánh xạ kết quả. Nó đặc biệt hữu ích khi cùng một kiểu Java được lưu theo nhiều định dạng ở những cột khác nhau.

### 5.3. Đăng ký cho một kiểu Java

Annotation thường dùng trên lớp handler gồm:

- `@MappedTypes`: khai báo kiểu Java mà handler phục vụ.
- `@MappedJdbcTypes`: giới hạn hoặc mô tả kiểu JDBC được liên kết.

Những annotation này cung cấp thông tin cho quá trình đăng ký. Chúng không tự khiến lớp handler xuất hiện trong mọi `Configuration`; vẫn phải đăng ký lớp hoặc quét package bằng cơ chế cấu hình tương ứng.

Ví dụ cấu hình Java:

```java
configuration.getTypeHandlerRegistry()
             .register(OrderStatusTypeHandler.class);
```

Hoặc khai báo trong phần tương ứng của cấu hình MyBatis XML:

```xml
<typeHandlers>
    <typeHandler handler="example.persistence.OrderStatusTypeHandler" />
</typeHandlers>
```

Hai đoạn trên biểu diễn các lựa chọn đăng ký. Không cần áp dụng cả hai chỉ để đăng ký cùng một handler.

Trong tích hợp Spring Boot, việc quét package TypeHandler là một cách cấu hình thường dùng. Nguyên tắc vẫn là handler phải được đưa vào đúng `Configuration` của `SqlSessionFactory` mà Mapper sử dụng, đặc biệt khi ứng dụng có nhiều nguồn dữ liệu.

### 5.4. Ý nghĩa của includeNullJdbcType

Khi phân giải một số result mapping, MyBatis có thể biết kiểu Java nhưng không có kiểu JDBC được chỉ định tại thời điểm chọn handler. Khi ấy, việc tra cứu có thể diễn ra với khóa JDBC là `null`.

Annotation:

```java
@MappedJdbcTypes(value = JdbcType.VARCHAR, includeNullJdbcType = true)
```

cho phép đăng ký thêm trường hợp tra cứu không có kiểu JDBC cụ thể. Giá trị `null` ở đây là **thiếu thông tin kiểu khi tra cứu**, không phải ô dữ liệu SQL NULL.

Không nên nhầm `includeNullJdbcType=true` với việc tự động biến NULL thành một giá trị mặc định. Nó không thay đổi chính sách dữ liệu rỗng trong handler.

Registry còn có những cơ chế lựa chọn dự phòng tùy tập handler được đăng ký. Khi có nhiều handler cho cùng một kiểu Java, nên ưu tiên cấu hình tường minh ở các mapping có yêu cầu khác nhau, thay vì dựa vào một lựa chọn ngầm khó nhìn thấy.

## 6. Ví dụ: enum Java và mã ký tự trong cơ sở dữ liệu

### 6.1. Quy ước dữ liệu

Giả sử bảng `purchase_order` có cột `status` thuộc nhóm kiểu ký tự và dùng các mã:

| Giá trị Java | Mã lưu trong cột status | Ý nghĩa |
| --- | --- | --- |
| `OrderStatus.NEW` | `N` | Đơn mới |
| `OrderStatus.PAID` | `P` | Đã thanh toán |
| `OrderStatus.CANCELLED` | `C` | Đã hủy |
| `null` | SQL NULL | Chưa có trạng thái, chỉ hợp lệ nếu schema và nghiệp vụ cho phép |

Chính sách của ví dụ là:

- Giữ nguyên SQL NULL thành Java `null`.
- Không tự coi chuỗi rỗng là NULL.
- Không tự chuyển chữ thường thành chữ hoa.
- Ném lỗi khi đọc mã ngoài tập `N`, `P`, `C`.

Các lựa chọn này cần thống nhất với dữ liệu thực tế. Nếu hệ thống cũ có khoảng trắng hoặc mã bổ sung, phải thiết kế cách xử lý rõ ràng, không âm thầm đoán ý nghĩa.

### 6.2. Enum chứa mã lưu trữ ổn định

```java
package example.persistence;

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
}
```

Dùng mã riêng tách tên enum Java khỏi định dạng lưu trữ. Đổi tên `NEW` trong Java không nhất thiết buộc thay mã `N`, miễn là quy ước dữ liệu vẫn được duy trì.

### 6.3. Handler cho cả đường ghi và đường đọc

```java
package example.persistence;

import java.sql.CallableStatement;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

import org.apache.ibatis.type.BaseTypeHandler;
import org.apache.ibatis.type.JdbcType;
import org.apache.ibatis.type.MappedJdbcTypes;
import org.apache.ibatis.type.MappedTypes;

@MappedTypes(OrderStatus.class)
@MappedJdbcTypes(value = JdbcType.VARCHAR, includeNullJdbcType = true)
public final class OrderStatusTypeHandler
        extends BaseTypeHandler<OrderStatus> {

    @Override
    public void setNonNullParameter(
            PreparedStatement ps,
            int index,
            OrderStatus parameter,
            JdbcType jdbcType) throws SQLException {
        ps.setString(index, parameter.getDatabaseCode());
    }

    @Override
    public OrderStatus getNullableResult(
            ResultSet rs,
            String columnName) throws SQLException {
        return decode(rs.getString(columnName));
    }

    @Override
    public OrderStatus getNullableResult(
            ResultSet rs,
            int columnIndex) throws SQLException {
        return decode(rs.getString(columnIndex));
    }

    @Override
    public OrderStatus getNullableResult(
            CallableStatement cs,
            int columnIndex) throws SQLException {
        return decode(cs.getString(columnIndex));
    }

    private OrderStatus decode(String code) throws SQLException {
        if (code == null) {
            return null;
        }

        for (OrderStatus status : OrderStatus.values()) {
            if (status.getDatabaseCode().equals(code)) {
                return status;
            }
        }

        throw new SQLException("Mã trạng thái đơn hàng không hợp lệ");
    }
}
```

`getString` trả `null` khi giá trị đọc là SQL NULL, nên ví dụ không cần gọi `wasNull()` sau khi đọc chuỗi. Với các getter JDBC trả kiểu nguyên thủy như `getInt`, cách xử lý sẽ khác và được giải thích ở phần sau.

Handler không giữ trạng thái thay đổi theo từng yêu cầu. Các đối tượng handler đã đăng ký có thể được dùng lại; thiết kế không có dữ liệu mutable dùng chung giúp tránh lỗi cạnh tranh giữa các lời gọi.

Thông báo lỗi ở đây đủ để báo chuyển đổi thất bại. Trong sản phẩm thực tế, việc bổ sung ngữ cảnh quan sát cần tuân theo cách ghi log của ứng dụng và tránh đưa tùy tiện dữ liệu nhạy cảm vào ngoại lệ.

### 6.4. Đối tượng kết quả và Mapper

```java
package example.persistence;

public class OrderSnapshot {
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

```java
package example.persistence;

import org.apache.ibatis.annotations.Param;

public interface OrderMapper {
    OrderSnapshot findById(@Param("id") Long id);

    int insert(
        @Param("id") Long id,
        @Param("status") OrderStatus status
    );

    int updateStatus(
        @Param("id") Long id,
        @Param("status") OrderStatus status
    );
}
```

### 6.5. XML chỉ rõ hai chiều chuyển đổi

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="example.persistence.OrderMapper">
    <resultMap id="orderSnapshotMap"
               type="example.persistence.OrderSnapshot">
        <id property="id" column="id" />
        <result property="status"
                column="status"
                javaType="example.persistence.OrderStatus"
                jdbcType="VARCHAR"
                typeHandler="example.persistence.OrderStatusTypeHandler" />
    </resultMap>

    <select id="findById" resultMap="orderSnapshotMap">
        SELECT id, status
        FROM purchase_order
        WHERE id = #{id, jdbcType=BIGINT}
    </select>

    <insert id="insert">
        INSERT INTO purchase_order (id, status)
        VALUES (
            #{id, jdbcType=BIGINT},
            #{status, jdbcType=VARCHAR,
              typeHandler=example.persistence.OrderStatusTypeHandler}
        )
    </insert>

    <update id="updateStatus">
        UPDATE purchase_order
        SET status = #{status, jdbcType=VARCHAR,
                       typeHandler=example.persistence.OrderStatusTypeHandler}
        WHERE id = #{id, jdbcType=BIGINT}
    </update>
</mapper>
```

Ở đây, handler được chỉ định tường minh để có thể nhìn thấy ngay quy tắc chuyển đổi trên từng đường đi. Nếu đã đăng ký toàn cục đúng cho `OrderStatus` và kiểm chứng lựa chọn handler, một số khai báo `typeHandler` có thể được lược bỏ.

Việc chọn đăng ký toàn cục hay cấu hình cục bộ là quyết định về phạm vi. Không cần dùng cả hai cách như một điều kiện bắt buộc để ví dụ hoạt động.

### 6.6. Theo dõi một lần ghi rồi đọc

Giả sử gọi:

```java
mapper.insert(1001L, OrderStatus.PAID);
OrderSnapshot order = mapper.findById(1001L);
```

Trong một ngữ cảnh giao dịch và cấu hình phù hợp:

1. Mapper chọn statement `OrderMapper.insert` theo namespace đầy đủ.
2. Tham số `status` có giá trị `OrderStatus.PAID`.
3. Handler gọi `ps.setString` với giá trị `P` ở đúng vị trí placeholder.
4. Khi đọc bản ghi, resultMap chọn handler cho cột `status`.
5. Handler đọc chuỗi `P` rồi trả `OrderStatus.PAID`.
6. MyBatis gán enum vào thuộc tính `status` của `OrderSnapshot`.

Commit, rollback, kiểm tra ID trùng và quyền chuyển trạng thái vẫn thuộc các trách nhiệm khác. TypeHandler chỉ bảo đảm quy ước biểu diễn giá trị tại ranh giới Java–JDBC.

## 7. SQL NULL: điểm dễ mất dữ liệu ngữ nghĩa

### 7.1. Bind một giá trị null

Với cách dùng thông thường của `BaseTypeHandler`, nếu tham số là Java `null`, lớp nền thực hiện nhánh bind SQL NULL thay vì gọi `setNonNullParameter`.

Vì vậy, thêm đoạn sau vào `setNonNullParameter` không giải quyết chính sách NULL như nhiều người tưởng:

```java
if (parameter == null) {
    // Không nên kỳ vọng nhánh này xử lý NULL trong luồng chuẩn của lớp nền.
}
```

Khi bind NULL, JDBC driver có thể cần kiểu SQL phù hợp. Khai báo `jdbcType=VARCHAR` cho tham số nullable giúp diễn đạt kiểu cần dùng. Nếu mapping không chỉ định, MyBatis có cấu hình `jdbcTypeForNull` làm phương án chung, nhưng một giá trị chung không nhất thiết phù hợp với mọi cột và mọi driver.

Nếu thật sự cần cách ghi NULL đặc thù, phải thiết kế ở hợp đồng thích hợp, chẳng hạn kiểm soát đầy đủ `setParameter`, thay vì chỉ sửa `setNonNullParameter`. Tuy nhiên, chính sách nghiệp vụ như “không truyền trạng thái thì giữ giá trị cũ” thường nên được diễn đạt bằng câu UPDATE hoặc logic service, không giấu trong handler.

### 7.2. Đọc kiểu nguyên thủy từ JDBC

Ví dụ một getter JDBC:

```java
int value = rs.getInt(columnName);
```

có thể trả `0` khi cột là SQL NULL. Nếu handler lập tức trả `Integer.valueOf(value)`, dữ liệu NULL đã bị đổi thành số 0.

Cách giữ ngữ nghĩa:

```java
int value = rs.getInt(columnName);
return rs.wasNull() ? null : Integer.valueOf(value);
```

`wasNull()` phản ánh lần đọc cột gần nhất, nên cần kiểm tra ngay sau getter liên quan. Các getter kiểu tham chiếu như `getString` thường đã trả `null` trực tiếp khi gặp SQL NULL.

Trong MyBatis 3.5 trở đi, không nên dựa vào `BaseTypeHandler` để tự thực hiện `wasNull()` thay cho phần đọc tùy chỉnh. Handler con phải chịu trách nhiệm xử lý đúng trường hợp đó.

### 7.3. NULL, chuỗi rỗng và giá trị mặc định

Ba giá trị dưới đây có thể có ý nghĩa khác nhau:

```text
SQL NULL    -> không có giá trị
""          -> có chuỗi nhưng độ dài bằng 0
"N"         -> có mã trạng thái NEW
```

Hành vi với chuỗi rỗng còn có thể khác theo hệ quản trị. Không nên mặc định mọi hệ đều lưu và đọc chuỗi rỗng giống nhau.

Nếu handler biến mọi giá trị lạ thành `NEW`, ứng dụng có thể che giấu lỗi dữ liệu. Nếu nghiệp vụ cần trạng thái `UNKNOWN`, hãy định nghĩa chính sách rõ ràng và chấp nhận rằng việc chuyển mọi mã lạ sang cùng một giá trị có thể làm mất thông tin khi ghi ngược lại.

### 7.4. Giá trị null của handler và việc gán thuộc tính

Handler trả `null` chưa phải toàn bộ câu chuyện ánh xạ. MyBatis còn có quy tắc về việc gọi setter cho giá trị null, thuộc tính nguyên thủy, đối tượng kết quả và constructor mapping.

Do đó, nếu đối tượng Java có giá trị khởi tạo mặc định cho một thuộc tính, hãy kiểm tra cả cấu hình gán null của mapping. Đừng chỉ kiểm tra handler riêng lẻ rồi kết luận đối tượng cuối cùng chắc chắn có cùng giá trị.

## 8. TypeHandler khác gì resultMap và SQL động?

| Thành phần | Câu hỏi nó trả lời | Ví dụ |
| --- | --- | --- |
| Mapper/mapped statement | Thao tác nào được gọi? | `OrderMapper.updateStatus` |
| SQL động | Những phần SQL nào xuất hiện ở lần gọi này? | Có thêm điều kiện lọc `status` hay không |
| Parameter mapping | Lấy giá trị nào cho placeholder nào? | Thuộc tính `status` gắn với vị trí tham số thứ hai |
| TypeHandler | Đọc/ghi giá trị đó qua JDBC như thế nào? | `PAID` chuyển thành `P` |
| resultMap | Cột nào đi vào thuộc tính hoặc constructor nào? | Cột `status` đi vào `OrderSnapshot.status` |
| Transaction | Những thao tác nào cùng commit hoặc rollback? | Thêm đơn và cập nhật tồn kho |

Một trường hợp dễ nhầm là lọc theo trạng thái nullable:

```xml
WHERE status = #{status, jdbcType=VARCHAR,
                 typeHandler=example.persistence.OrderStatusTypeHandler}
```

Nếu `status` là null, handler có thể bind SQL NULL đúng kỹ thuật. Tuy nhiên, biểu thức `status = NULL` không có ngữ nghĩa tìm các hàng có NULL như `status IS NULL`.

Muốn phân biệt “không lọc”, “lọc một trạng thái” và “lọc các dòng có NULL”, cần thiết kế tham số và SQL động phù hợp. TypeHandler không tự đổi toán tử `=` thành `IS NULL`.

Tương tự, TypeHandler chỉ tham gia đường bind của `#{...}`. `${...}` là thay nội dung trực tiếp vào SQL, không phải cách gửi giá trị qua TypeHandler như prepared statement. Không dùng `${...}` để thay cho chuyển đổi kiểu.

## 9. Enum mặc định và lý do dùng mã riêng

MyBatis cung cấp handler enum có sẵn. `EnumTypeHandler` thông thường làm việc với tên enum; `EnumOrdinalTypeHandler` làm việc với vị trí enum theo thứ tự khai báo.

Nếu Java có:

```java
enum OrderStatus {
    NEW, PAID, CANCELLED
}
```

thì tên `PAID`, vị trí số tương ứng và mã nghiệp vụ `P` là ba quy ước khác nhau. Cột đang lưu `P` không tự trở thành tương thích chỉ vì kiểu Java là enum.

Đặc biệt, lưu ordinal gắn dữ liệu với thứ tự khai báo. Thêm hoặc sắp xếp lại enum có thể làm số cũ mang ý nghĩa khác nếu không được quản lý chặt chẽ.

Handler dùng mã riêng hữu ích khi:

- Schema có sẵn đã định nghĩa mã khác tên Java.
- Nhiều ứng dụng dùng chung một quy ước mã ổn định.
- Cần đổi tên enum trong Java mà giữ nguyên biểu diễn dữ liệu.

Không cần viết handler tùy chỉnh nếu handler có sẵn đã đáp ứng đúng hợp đồng lưu trữ. Mỗi handler bổ sung là một phần mã chuyển đổi phải duy trì và kiểm thử.

## 10. Phạm vi và giới hạn thiết kế

### 10.1. Một kiểu Java có thể có nhiều biểu diễn

Nếu cột `order_status` lưu `N/P/C` nhưng cột trong hệ thống tích hợp lưu `NEW/PAID/CANCELLED`, việc đăng ký một handler toàn cục cho mọi `OrderStatus` có thể quá rộng.

Các phương án gồm:

- Chỉ định handler riêng tại từng mapping.
- Dùng các kiểu Java khác nhau khi chúng thực sự đại diện cho hợp đồng dữ liệu khác nhau.
- Chuẩn hóa schema khi điều kiện dự án cho phép.

Không nên dựa vào thứ tự đăng ký nhiều handler cho cùng một kiểu để tạo ra hành vi khó dự đoán.

### 10.2. Handler chuyển một giá trị ở ranh giới JDBC

TypeHandler phù hợp với việc chuyển một giá trị Java sang một giá trị JDBC hoặc ngược lại. Nó không phải cơ chế tổng quát để tách một đối tượng thành nhiều cột hoặc ghép cả một quan hệ nhiều bảng.

Nếu một value object cần hai cột `amount` và `currency`, mapping thuộc tính, constructor mapping hoặc mô hình trung gian thường phù hợp hơn việc cố giấu cả cấu trúc đó trong handler của một cột.

### 10.3. Không đưa nghiệp vụ và truy vấn phụ vào handler

Handler không nên kiểm tra “người dùng này có được phép hủy đơn không”, gọi dịch vụ mạng hoặc truy vấn thêm bảng khác trong lúc chuyển đổi mã trạng thái.

Những hành vi đó làm thời gian xử lý khó đoán, tăng nguy cơ lỗi tài nguyên và che giấu các lần truy cập dữ liệu. Quy tắc chuyển trạng thái và phân quyền thuộc tầng nghiệp vụ; handler chỉ biểu diễn giá trị.

### 10.4. Hiệu năng gắn với số lần chuyển đổi

Khi đọc hàng nghìn dòng, handler có thể được gọi nhiều lần. Chuyển đổi nên đơn giản, không tạo tài nguyên đắt tiền cho từng giá trị và không giữ bộ đệm mutable dùng chung thiếu đồng bộ.

Ví dụ enum có ba mã dùng vòng lặp nhỏ để dễ đọc. Với tập mã lớn và đo đạc cho thấy cần tối ưu, có thể dùng cấu trúc tra cứu bất biến được khởi tạo một lần.

Không nên tối ưu bằng cách biến handler thành nơi cache dữ liệu nghiệp vụ. Cache truy vấn và cache ứng dụng có vòng đời, nhất quán và trách nhiệm khác.

## 11. Giao dịch, batch, cache và thời gian

**Giao dịch:** một giá trị đã được handler bind thành công chưa có nghĩa thao tác đã commit. Driver, ràng buộc dữ liệu hoặc lệnh khác trong cùng giao dịch vẫn có thể thất bại.

**Batch:** handler tham gia lúc thiết lập giá trị tham số; lỗi do dữ liệu tại cơ sở dữ liệu có thể chỉ lộ ra khi batch được thực thi hoặc flush. Cần phân biệt lỗi chuyển đổi trong Java với lỗi thực thi lô ghi.

**Cache:** một số lần đọc có thể được phục vụ từ cache thay vì ResultSet mới, nên không nên dùng số lần handler đọc được gọi như bộ đếm chính xác cho mọi lời gọi Mapper.

**Kiểu thời gian:** chọn đúng handler cho `LocalDateTime`, `Instant` hoặc các kiểu khác không tự giải quyết toàn bộ quy ước múi giờ. Phải thống nhất ý nghĩa cột, kiểu JDBC, khả năng driver và hợp đồng nghiệp vụ. Không gán một múi giờ tùy ý chỉ để làm cho phép chuyển đổi chạy qua.

Những điểm này cho thấy TypeHandler là một mắt xích của cơ chế ánh xạ nhất quán, còn tính đúng của toàn bộ thao tác cần được bảo đảm xuyên suốt pipeline.

## 12. Chẩn đoán lỗi theo đường đi

| Biểu hiện | Nguyên nhân cần xét | Điều nên kiểm tra |
| --- | --- | --- |
| Ghi enum thành tên thay vì mã | Handler mong muốn chưa được chọn | Đăng ký, kiểu Java và cấu hình tham số |
| Ghi được nhưng đọc enum lỗi | Mapping chiều đọc dùng quy ước khác | resultMap và handler dùng khi đọc |
| Không tìm được handler cho kiểu Java | Chưa đăng ký hoặc thông tin kiểu không phù hợp | Đúng Configuration, Java type và JDBC type |
| Bind null bị driver từ chối | Kiểu JDBC cho NULL không phù hợp | `jdbcType` cục bộ và `jdbcTypeForNull` |
| NULL biến thành số 0 | Getter JDBC nguyên thủy không được kiểm tra `wasNull()` | Phần đọc nullable của handler |
| Mã cũ bị hiểu thành trạng thái khác | Dùng ordinal hoặc thay đổi hợp đồng mã | Dữ liệu lịch sử và chiến lược tương thích |
| Handler đọc không được gọi ở mọi lần SELECT | Kết quả có thể đến từ cache | Đường thực thi và cấu hình cache |
| Một nguồn dữ liệu hoạt động, nguồn khác lỗi | Registry hoặc driver khác nhau | Factory thực tế và cấu hình từng nguồn |

Khi gặp lỗi, nên xác định tuần tự:

1. Statement và parameter/result mapping nào đang được thực thi?
2. Giá trị và kiểu Java thực tế là gì?
3. Mapping đã chọn handler nào?
4. Handler gọi phương thức JDBC nào và với kiểu gì?
5. Driver hoặc dữ liệu trong cột có tuân theo quy ước dự kiến không?

Không nên sửa SQL và handler cùng lúc theo phỏng đoán. Xác định đúng ranh giới bị sai sẽ giúp thay đổi nhỏ hơn và dễ kiểm chứng hơn.

## 13. Những tình huống cần kiểm thử khi áp dụng

Một handler đúng cần được kiểm tra cả logic chuyển đổi lẫn tích hợp với MyBatis và driver mục tiêu.

| Tình huống | Kết quả mong đợi của ví dụ |
| --- | --- |
| Ghi `OrderStatus.NEW` | Bind chuỗi `N` |
| Ghi `OrderStatus.PAID` | Bind chuỗi `P` |
| Ghi `OrderStatus.CANCELLED` | Bind chuỗi `C` |
| Ghi Java `null` với mapping VARCHAR | Bind SQL NULL theo kiểu phù hợp |
| Đọc các mã `N`, `P`, `C` | Nhận đúng enum |
| Đọc SQL NULL | Nhận Java `null` theo chính sách mapping |
| Đọc mã `X` hoặc chuỗi rỗng | Báo lỗi chuyển đổi theo chính sách đã chọn |
| Ghi rồi đọc lại qua Mapper | Giữ nguyên ý nghĩa trạng thái |
| Đổi nguồn dữ liệu hoặc driver | Kiểm chứng lại hành vi kiểu cột và NULL |

Kiểm thử đơn vị có thể xác nhận handler gọi đúng phương thức JDBC và giải mã đúng giá trị. Tuy nhiên, chỉ kiểm thử handler riêng chưa chứng minh MyBatis đã chọn nó trong Mapper thực tế.

Kiểm thử tích hợp cần dùng cấu hình ứng dụng thực tế hoặc cấu hình đại diện, đúng Mapper và hệ quản trị mục tiêu. Nên xác nhận giá trị thô đã lưu trong cột, không chỉ đọc lại qua cùng một handler; nếu cả hai chiều cùng sai nhưng sai tương thích với nhau, phép round-trip đơn thuần có thể bỏ sót lỗi hợp đồng lưu trữ.

Các tình huống trên là hướng dẫn cho dự án áp dụng bài học, không phải xác nhận rằng các đoạn mã đã được chạy trong môi trường hiện tại.

## 14. Tự kiểm tra kiến thức

1. Vì sao SELECT có điều kiện `WHERE status = #{status}` vẫn sử dụng đường ghi tham số của TypeHandler?
2. `resultMap` và TypeHandler chia nhau trách nhiệm thế nào khi ánh xạ cột `status` vào enum?
3. Vì sao viết nhánh `parameter == null` trong `setNonNullParameter` không phải cách chuẩn để xử lý NULL khi dùng `BaseTypeHandler`?
4. `includeNullJdbcType=true` có biến SQL NULL thành enum mặc định không?
5. Nếu `ResultSet.getInt` trả 0, làm thế nào phân biệt số 0 thực với SQL NULL?
6. Vì sao kiểm tra ghi rồi đọc lại chưa đủ để chứng minh cơ sở dữ liệu đang lưu đúng mã `P`?
7. Nếu hai cột dùng hai quy ước mã khác nhau cho cùng một enum, nên cân nhắc phạm vi đăng ký handler ra sao?

**Gợi ý trả lời:**

1. Cần bind giá trị enum vào placeholder JDBC trước khi thực thi SELECT; bind tham số không đồng nghĩa với ghi bản ghi.
2. resultMap chọn cột và đích nhận giá trị; handler chuyển biểu diễn JDBC của cột thành giá trị Java.
3. Lớp nền có nhánh riêng cho tham số null và thông thường không chuyển null vào `setNonNullParameter`.
4. Không. Nó mở rộng trường hợp đăng ký/tra cứu khi chưa có thông tin kiểu JDBC cụ thể.
5. Gọi `wasNull()` ngay sau getter liên quan.
6. Hai chiều chuyển đổi có thể cùng dùng một biểu diễn sai so với hợp đồng; cần đối chiếu giá trị thô đã lưu.
7. Cấu hình handler theo từng mapping hoặc dùng kiểu biểu diễn phù hợp; tránh một đăng ký toàn cục áp sai cho cả hai cột.

Khi theo dõi dữ liệu qua MyBatis, hãy tách rõ **chọn SQL, chọn vị trí tham số hoặc thuộc tính, chuyển đổi giá trị và quản lý giao dịch**. TypeHandler làm tốt một phần việc cụ thể: giữ cho biểu diễn Java và JDBC tương ứng với nhau theo hợp đồng đã thiết kế.