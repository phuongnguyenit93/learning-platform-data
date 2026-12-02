# Kiểm thử đối xứng ghi–đọc và trường hợp dữ liệu không hợp lệ

Trong MYBATIS, ứng dụng chủ động viết SQL và khai báo cách chuyển tham số, kết quả về Java. TypeHandler là một phần của hợp đồng dữ liệu: nó quyết định một giá trị Java được lưu dưới dạng nào và dữ liệu trong cột được đọc lại thành đối tượng gì.

Một handler không ném lỗi chưa chắc đã đúng. Hai chiều ghi và đọc có thể cùng dùng một quy tắc sai nên test round-trip vẫn vượt qua; dữ liệu cũ hoặc dữ liệu do hệ thống khác ghi có thể bị hiểu sai. Vì vậy, cần kiểm tra cả tính đối xứng, biểu diễn lưu trữ độc lập và phản ứng khi dữ liệu không hợp lệ.

Bài học thuộc chương **TypeHandler**, tập trung vào cách thiết kế các lớp kiểm thử đó. Nội dung kết nối Mapper, resultMap, JDBC, null, đăng ký handler và vòng đời SqlSession/giao dịch, áp dụng cả trong ứng dụng Java trực tiếp lẫn Spring Boot.

## 1. Mục tiêu

Sau bài học, bạn có thể:

- Định nghĩa tính đối xứng theo giá trị nghiệp vụ, không theo tham chiếu Java.
- Phân biệt test round-trip với test định dạng ghi và dữ liệu đọc có sẵn.
- Kiểm tra SQL NULL và giá trị không nhận diện đúng chính sách.
- Dùng Mapper thật để xác nhận cấu hình và driver, bên cạnh test đơn vị handler.
- Tránh cache hoặc cách tạo fixture che việc chuyển đổi không được thực thi.
- Chọn dữ liệu biên cho số, chuỗi, enum và thời gian theo hợp đồng lưu trữ.

## 2. Tính đối xứng cần được định nghĩa theo hợp đồng

Gọi:

```text
encode: giá trị Java → biểu diễn lưu trữ
decode: biểu diễn lưu trữ → giá trị Java
```

Với một giá trị Java hợp lệ x, kỳ vọng thường là:

```text
decode(encode(x)) tương đương x về ý nghĩa cần giữ.
```

“Tương đương” có thể là:

| Loại dữ liệu | Đại lượng nên kiểm tra |
| --- | --- |
| Enum có mã cố định | Cùng hằng enum |
| Value object | Cùng giá trị nghiệp vụ |
| BigDecimal | Cùng giá trị số, scale nếu đó cũng là hợp đồng |
| Thời điểm | Cùng instant nếu DB chỉ giữ instant |
| LocalDate | Cùng ngày theo lịch |
| Dữ liệu nhị phân | Cùng nội dung byte |

Không yêu cầu đối tượng đọc lại phải là cùng instance Java. Nó thường được dựng mới từ dữ liệu.

Chiều ngược lại cần một quyết định riêng:

```text
encode(decode(y)) có phải giống nguyên văn y không?
```

Nếu hợp đồng cho phép chuẩn hóa, đầu ra có thể là một dạng chuẩn thay vì giữ nguyên văn bản ban đầu. Nếu không cho phép mất thông tin, sự khác nhau đó là lỗi. Hãy xác định điều này trước khi viết assertion.

## 3. Vì sao chỉ round-trip là chưa đủ?

Giả sử hợp đồng đúng là:

```text
NORMAL ↔ N
HIGH   ↔ H
```

Nhưng cả hai chiều handler đều bị đảo:

```text
Ghi NORMAL → H.
Đọc H → NORMAL.
```

Một test ghi NORMAL rồi đọc lại vẫn nhận NORMAL. Tuy nhiên, DB đã chứa H, và một hệ thống khác theo hợp đồng đúng sẽ hiểu là HIGH.

Cần ba phép kiểm tra bổ sung:

| Phép kiểm tra | Lỗi chủ yếu có thể phát hiện |
| --- | --- |
| Java → DB → Java | Hai chiều không khớp, lỗi JDBC/ánh xạ |
| Java → biểu diễn DB kỳ vọng | Ghi sai mã nhưng đọc lại tự bù lỗi |
| Fixture DB độc lập → Java | Đọc sai dữ liệu cũ/nguồn bên ngoài |

Những kỳ vọng mã lưu cần được viết từ hợp đồng đã công bố, không lấy bằng chính phương thức encode đang được kiểm tra.

## 4. Ví dụ: enum có mã lưu ổn định

### 4.1. Mô hình Java

```java
package com.example.shipping;

public enum DeliveryPriority {
    NORMAL("N"),
    HIGH("H");

    private final String databaseCode;

    DeliveryPriority(String databaseCode) {
        this.databaseCode = databaseCode;
    }

    public String getDatabaseCode() {
        return databaseCode;
    }

    public static DeliveryPriority fromDatabaseCode(String code) {
        if ("N".equals(code)) {
            return NORMAL;
        }
        if ("H".equals(code)) {
            return HIGH;
        }
        throw new IllegalArgumentException("Mã ưu tiên không nhận diện");
    }
}
```

Hợp đồng minh họa:

```text
N và H được chấp nhận đúng theo chữ hoa.
SQL NULL biểu diễn chưa chọn ưu tiên.
Chuỗi rỗng, mã X, chữ thường hoặc chuỗi có khoảng trắng là không hợp lệ.
Dữ liệu không hợp lệ phải báo lỗi, không tự đổi thành NORMAL.
```

Một hệ thống khác có thể chọn chuẩn hóa khoảng trắng/chữ hoa, nhưng phải công bố và kiểm tra chính sách đó. Ví dụ này cố ý chọn quy tắc chặt để phản ứng với dữ liệu sai được nhìn thấy rõ.

### 4.2. Handler đầy đủ

```java
package com.example.shipping;

import java.sql.CallableStatement;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

import org.apache.ibatis.type.BaseTypeHandler;
import org.apache.ibatis.type.JdbcType;

public class DeliveryPriorityTypeHandler
        extends BaseTypeHandler<DeliveryPriority> {

    @Override
    public void setNonNullParameter(
        PreparedStatement statement,
        int index,
        DeliveryPriority parameter,
        JdbcType jdbcType
    ) throws SQLException {
        statement.setString(index, parameter.getDatabaseCode());
    }

    @Override
    public DeliveryPriority getNullableResult(
        ResultSet resultSet,
        String columnName
    ) throws SQLException {
        return decode(resultSet.getString(columnName));
    }

    @Override
    public DeliveryPriority getNullableResult(
        ResultSet resultSet,
        int columnIndex
    ) throws SQLException {
        return decode(resultSet.getString(columnIndex));
    }

    @Override
    public DeliveryPriority getNullableResult(
        CallableStatement statement,
        int columnIndex
    ) throws SQLException {
        return decode(statement.getString(columnIndex));
    }

    private DeliveryPriority decode(String code) throws SQLException {
        if (code == null) {
            return null;
        }
        try {
            return DeliveryPriority.fromDatabaseCode(code);
        } catch (IllegalArgumentException exception) {
            throw new SQLException(
                "Dữ liệu priority_code không phù hợp hợp đồng",
                exception
            );
        }
    }
}
```

Cả ba đường đọc dùng cùng quy tắc. Handler không giữ trạng thái request hoặc bộ đếm trong field; nó có thể được tái sử dụng bởi cấu hình.

Thông báo lỗi xác định trường hợp sai mà không nhất thiết đưa nguyên dữ liệu thô vào log. Với các kiểu chứa dữ liệu nhạy cảm, cách ghi thông báo cũng là một phần cần thiết kế.

## 5. Mapper dùng để kiểm thử tích hợp

### 5.1. Schema fixture

```sql
CREATE TABLE shipping_request (
    id BIGINT PRIMARY KEY,
    priority_code VARCHAR(8)
);
```

Schema minh họa không có CHECK để mô phỏng một nguồn dữ liệu cũ có thể chứa mã sai. Độ dài 8 cho phép tạo fixture có khoảng trắng hoặc mã không nhận diện, không biến mọi ca thành lỗi độ dài trước khi handler đọc.

Trong schema sản xuất, nếu yêu cầu chỉ cho phép N/H/null, có thể dùng CHECK phù hợp sau khi dữ liệu đã được kiểm kê/làm sạch:

```sql
CHECK (priority_code IS NULL OR priority_code IN ('N', 'H'))
```

Nếu CHECK đã chặn một giá trị sai, đó là kiểm tra ràng buộc schema, chưa phải kiểm tra phản ứng của handler khi đọc dữ liệu sai. Không vô hiệu hóa ràng buộc ở hệ thống đang chạy chỉ để tạo test; hãy dùng fixture kiểm thử phù hợp hoặc kiểm tra trực tiếp đường decode ở cấp đơn vị.

### 5.2. JavaBean và interface

```java
package com.example.shipping;

public class ShippingRequestRow {
    private Long id;
    private DeliveryPriority priority;

    public Long getId() { return id; }
    public void setId(Long id) { this.id = id; }

    public DeliveryPriority getPriority() { return priority; }
    public void setPriority(DeliveryPriority priority) {
        this.priority = priority;
    }
}
```

```java
package com.example.shipping;

import org.apache.ibatis.annotations.Param;

public interface ShippingMapper {
    int insert(ShippingRequestRow row);

    ShippingRequestRow findById(@Param("id") Long id);
}
```

### 5.3. Mapper XML

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
    PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
    "https://mybatis.org/dtd/mybatis-3-mapper.dtd">

<mapper namespace="com.example.shipping.ShippingMapper">

    <resultMap id="shippingRequestMap"
               type="com.example.shipping.ShippingRequestRow"
               autoMapping="false">
        <id property="id" column="id" />
        <result property="priority"
                column="priority_code"
                javaType="com.example.shipping.DeliveryPriority"
                jdbcType="VARCHAR"
                typeHandler="com.example.shipping.DeliveryPriorityTypeHandler" />
    </resultMap>

    <insert id="insert">
        INSERT INTO shipping_request (id, priority_code)
        VALUES (
            #{id,jdbcType=BIGINT},
            #{priority,jdbcType=VARCHAR,typeHandler=com.example.shipping.DeliveryPriorityTypeHandler}
        )
    </insert>

    <select id="findById"
            resultMap="shippingRequestMap"
            useCache="false">
        SELECT id, priority_code
        FROM shipping_request
        WHERE id = #{id,jdbcType=BIGINT}
    </select>

</mapper>
```

Handler được chỉ định cục bộ để đường kiểm thử rõ ràng, không phụ thuộc một đăng ký theo kiểu còn ở nơi khác. Nếu mục tiêu là kiểm tra registry, cần có những ca sử dụng đúng cách đăng ký của ứng dụng thay vì luôn chỉ định cục bộ.

`useCache="false"` ở truy vấn minh họa tránh dùng cache cấp hai cho lần đọc xác minh. Dùng session mới cho từng bước đọc còn giúp không nhận lại kết quả từ cache cục bộ của một session trước đó.

## 6. Chuẩn bị vòng đời ghi–đọc có thể quan sát được

Các đoạn mã kiểm thử sau giả định JUnit Jupiter, schema cô lập, fixture được reset theo ca và một trường `sessionFactory` đã được khởi tạo với đúng Mapper/driver.

Helper ghi qua Mapper và commit:

```java
private void writeAndCommit(Long id, DeliveryPriority priority) {
    ShippingRequestRow row = new ShippingRequestRow();
    row.setId(id);
    row.setPriority(priority);

    try (org.apache.ibatis.session.SqlSession session =
             sessionFactory.openSession(false)) {
        try {
            ShippingMapper mapper = session.getMapper(ShippingMapper.class);
            org.junit.jupiter.api.Assertions.assertEquals(1, mapper.insert(row));
            session.commit();
        } catch (RuntimeException | Error exception) {
            session.rollback();
            throw exception;
        }
    }
}
```

Helper đọc bằng session mới:

```java
private ShippingRequestRow readMapped(Long id) {
    try (org.apache.ibatis.session.SqlSession session =
             sessionFactory.openSession()) {
        return session.getMapper(ShippingMapper.class).findById(id);
    }
}
```

Id được phía gọi cung cấp, không liên quan cơ chế nhận khóa sinh. Mỗi ca cần dữ liệu/id riêng hoặc reset fixture có kiểm soát để tránh nhầm lỗi trùng khóa với lỗi TypeHandler.

Trong kiểm thử dùng Spring quản lý giao dịch, không sao chép commit/rollback thủ công vào SqlSession do Spring quản lý. Thiết kế cách kết thúc giao dịch và phiên đọc xác minh theo cơ chế Spring thực tế, đặc biệt khi fixture thường tự rollback ở cuối ca.

## 7. Kiểm tra biểu diễn thô độc lập với handler đọc

Helper đọc chuỗi bằng JDBC trực tiếp trên kết nối của một session mới:

```java
private String readRawCode(Long id) throws java.sql.SQLException {
    try (org.apache.ibatis.session.SqlSession session =
             sessionFactory.openSession();
         java.sql.PreparedStatement statement = session.getConnection()
             .prepareStatement(
                 "SELECT priority_code FROM shipping_request WHERE id = ?"
             )) {
        statement.setLong(1, id);

        try (java.sql.ResultSet resultSet = statement.executeQuery()) {
            if (!resultSet.next()) {
                throw new AssertionError("Không có dòng fixture cần kiểm tra");
            }
            return resultSet.getString("priority_code");
        }
    }
}
```

Helper này không đi qua `DeliveryPriorityTypeHandler` ở chiều đọc. Nó cho biết cột thật chứa chuỗi nào sau khi thao tác ghi đã commit.

Khi mã là SQL NULL, `getString` trả null. Việc không có dòng được báo khác với “có dòng nhưng cột null”; nếu cả hai cùng trả null, một test null có thể che lỗi chưa chèn được dòng.

## 8. Parameterized test cho mã hợp lệ và tính đối xứng

Nguồn ca giữ kỳ vọng mã dưới dạng literal từ hợp đồng:

```java
static java.util.stream.Stream<org.junit.jupiter.params.provider.Arguments>
validPriorities() {
    return java.util.stream.Stream.of(
        org.junit.jupiter.params.provider.Arguments.of(
            100L, DeliveryPriority.NORMAL, "N"
        ),
        org.junit.jupiter.params.provider.Arguments.of(
            101L, DeliveryPriority.HIGH, "H"
        )
    );
}
```

Ca ghi–đọc và kiểm tra định dạng:

```java
@org.junit.jupiter.params.ParameterizedTest
@org.junit.jupiter.params.provider.MethodSource("validPriorities")
void writesExpectedCodeAndReadsBack(
    Long id,
    DeliveryPriority input,
    String expectedCode
) throws java.sql.SQLException {
    writeAndCommit(id, input);

    org.junit.jupiter.api.Assertions.assertEquals(
        expectedCode,
        readRawCode(id)
    );

    ShippingRequestRow actual = readMapped(id);
    org.junit.jupiter.api.Assertions.assertNotNull(actual);
    org.junit.jupiter.api.Assertions.assertEquals(input, actual.getPriority());
}
```

Không tính `expectedCode` bằng `input.getDatabaseCode()` trong chính ca này nếu mục tiêu là bảo vệ bảng mã đã công bố. Nếu getter và handler cùng bị sửa sai, một kỳ vọng sinh từ getter sẽ thay đổi theo lỗi.

Không dùng `.ordinal()` làm mã kỳ vọng cho ví dụ lưu N/H. Hai biểu diễn có hợp đồng hoàn toàn khác nhau.

## 9. Đọc fixture không được tạo bằng handler đang kiểm tra

Cần tạo dữ liệu thô để xác nhận decoder hiểu đúng nguồn bên ngoài.

Một helper minh họa ghi trực tiếp bằng JDBC trong một SqlSession tự quản lý:

```java
private void insertRawCode(Long id, String code) throws java.sql.SQLException {
    try (org.apache.ibatis.session.SqlSession session =
             sessionFactory.openSession(false)) {
        try (java.sql.PreparedStatement statement = session.getConnection()
                 .prepareStatement(
                     "INSERT INTO shipping_request (id, priority_code) VALUES (?, ?)"
                 )) {
            statement.setLong(1, id);
            if (code == null) {
                statement.setNull(2, java.sql.Types.VARCHAR);
            } else {
                statement.setString(2, code);
            }
            statement.executeUpdate();
            session.commit(true);
        } catch (java.sql.SQLException | RuntimeException exception) {
            session.rollback(true);
            throw exception;
        }
    }
}
```

`commit(true)`/`rollback(true)` trong helper buộc xử lý giao dịch vì thao tác JDBC trực tiếp không nhất thiết được MyBatis theo dõi như một lần ghi đi qua executor. Đoạn mã dành cho session do test tự quản lý, không dành cho session do Spring quản lý.

Ca đọc độc lập:

```java
insertRawCode(200L, "N");
insertRawCode(201L, "H");

assertEquals(DeliveryPriority.NORMAL, readMapped(200L).getPriority());
assertEquals(DeliveryPriority.HIGH, readMapped(201L).getPriority());
```

Fixture N/H không gọi phương thức encode hoặc Mapper insert cần kiểm tra. Vì vậy, decoder bị đảo N/H sẽ bị phát hiện ngay cả khi encoder cũng bị đảo theo.

## 10. Kiểm tra null như một giá trị hợp đồng riêng

Với schema nullable của ví dụ:

```java
writeAndCommit(102L, null);

assertNull(readRawCode(102L));

ShippingRequestRow actual = readMapped(102L);
assertNotNull(actual);
assertNull(actual.getPriority());
```

Có thể bổ sung fixture null qua `insertRawCode` để kiểm tra chiều đọc độc lập.

Null cần được phân biệt với:

```text
Chuỗi rỗng.
Chuỗi chỉ khoảng trắng.
Mã N đại diện NORMAL.
Không có dòng nào với id đang tìm.
```

Nếu schema hoặc nghiệp vụ cấm null, kỳ vọng sẽ khác: validation hoặc ràng buộc DB phải từ chối. Không viết test null round-trip thành công cho một hợp đồng thực sự NOT NULL rồi tắt ràng buộc chỉ để test vượt qua.

Với các handler số dùng `getInt`, `getLong`, cần xét thêm `wasNull()` để không biến SQL NULL thành 0. Với String trong ví dụ, `getString` cung cấp null trực tiếp, nên helper decode có thể kiểm tra giá trị đó.

## 11. Dữ liệu không hợp lệ phải tạo phản ứng cụ thể

Theo hợp đồng đã chọn, những mã như X, chuỗi rỗng, chữ thường và chuỗi có khoảng trắng bị từ chối khi đọc.

Ví dụ ca parameterized, giả định fixture id 300 được reset độc lập trước mỗi lần chạy:

```java
@org.junit.jupiter.params.ParameterizedTest
@org.junit.jupiter.params.provider.ValueSource(strings = {"X", "", " N ", "n"})
void rejectsUnsupportedDatabaseCodes(String invalidCode)
        throws java.sql.SQLException {
    insertRawCode(300L, invalidCode);

    org.apache.ibatis.exceptions.PersistenceException failure =
        org.junit.jupiter.api.Assertions.assertThrows(
            org.apache.ibatis.exceptions.PersistenceException.class,
            () -> readMapped(300L)
        );

    org.junit.jupiter.api.Assertions.assertTrue(
        hasCause(failure, java.sql.SQLException.class)
    );
}
```

Một helper duyệt nguyên nhân:

```java
private static boolean hasCause(
    Throwable failure,
    Class<? extends Throwable> expectedType
) {
    for (Throwable current = failure;
            current != null;
            current = current.getCause()) {
        if (expectedType.isInstance(current)) {
            return true;
        }
    }
    return false;
}
```

Ví dụ dùng MyBatis trực tiếp qua SqlSessionFactory nên kỳ vọng exception theo lớp đó. Với tích hợp Spring có dịch exception, cần kiểm tra đúng họ exception ở ranh giới Spring mà ứng dụng sử dụng; không cố ép mọi cấu hình phải có cùng wrapper ngoài cùng.

Chỉ assert exception bất kỳ có thể làm test vượt qua vì lỗi kết nối, bảng chưa tồn tại hoặc trùng khóa fixture. Nên xác nhận nguyên nhân và, khi cần, thông tin lỗi ổn định mà handler chủ động công bố.

Không nhất thiết kiểm tra nguyên văn toàn bộ thông báo của driver hoặc mọi tầng wrapper, vì chúng có thể thay đổi theo môi trường mà không đổi hợp đồng xử lý dữ liệu.

## 12. Dữ liệu sai ở đầu vào Java khác dữ liệu sai khi đọc DB

Với enum trong ví dụ, một giá trị DeliveryPriority hợp lệ đã thuộc tập hằng Java. Một chuỗi API như `"RUSH"` không tự trở thành một hằng enum sai để truyền vào handler.

Cần xác định tầng có trách nhiệm:

| Loại dữ liệu sai | Tầng thường cần kiểm tra |
| --- | --- |
| Chuỗi API không đổi được sang enum | Binding/validation ở ranh giới API |
| Value object không thỏa invariant | Constructor/factory hoặc validation miền |
| Giá trị vượt cột DB | Validation hợp đồng và ràng buộc schema |
| Mã cũ/không nhận diện trong DB | Decoder/TypeHandler khi đọc |
| Kiểu tham số không phù hợp | Chữ ký Mapper và cấu hình ánh xạ |

Đừng tạo một test đọc dữ liệu không hợp lệ bằng cách gọi Mapper insert với một enum hợp lệ rồi kỳ vọng tự sinh mã sai. Phải đưa fixture vào đúng lớp cần kiểm tra.

Tương tự, một handler nhận value object hợp lệ không nhất thiết chịu trách nhiệm thay mọi validation của ứng dụng. Nhưng nó phải có cách phản ứng rõ nếu dữ liệu DB không thể dựng lại value object đó.

## 13. Test đơn vị và tích hợp có vai trò khác nhau

### 13.1. Test đơn vị handler

Có thể dùng JDBC mock để xác nhận:

- Khi ghi NORMAL, gọi đúng setter với chuỗi N và đúng vị trí tham số.
- Mỗi overload đọc trả cùng kết quả cho N/H/null.
- Các mã không nhận diện tạo lỗi đúng chính sách.
- Không giữ trạng thái làm ảnh hưởng lần chuyển đổi sau.

Khi kiểm tra null của `BaseTypeHandler`, cần đi qua API xử lý tham số phù hợp như `setParameter` với JdbcType cần thiết. Không truyền null trực tiếp vào `setNonNullParameter` rồi coi phản ứng đó là hợp đồng null của cả MyBatis.

### 13.2. Test tích hợp qua Mapper thật

Cần để xác nhận:

- Placeholder và resultMap thực sự chọn handler.
- JavaType/JdbcType và kiểu cột tương thích với driver.
- Tham số null được gửi đúng.
- Chuỗi được giữ nguyên theo hợp đồng, không bị quy tắc cột như padding làm đổi ngoài ý định.
- Kết quả thật đi qua decoder.
- Giao dịch và fixture cho phép quan sát trạng thái đúng thời điểm.

Nếu ứng dụng dùng đăng ký theo package/annotation/registry, có ít nhất những ca dùng đúng con đường cấu hình đó. Chỉ định cục bộ handler trong mọi test có thể che một cấu hình quét bị thiếu ở ứng dụng.

Mock Mapper trả sẵn một ShippingRequestRow không kiểm tra bất kỳ đường chuyển đổi nào qua JDBC.

## 14. Các nguyên nhân khiến round-trip cho kết quả gây hiểu nhầm

| Tình huống | Vấn đề |
| --- | --- |
| Chỉ so sánh đối tượng input sau insert | Đối tượng vẫn có dữ liệu mà chưa cần decoder chạy |
| Đọc lại kết quả có sẵn trong cache | Có thể chưa đi qua JDBC/handler đọc như ca thử mong muốn |
| Fixture sinh bằng chính encoder | Sai bảng mã ở cả hai chiều có thể tự che nhau |
| Chỉ có một giá trị enum | Chưa xác nhận mọi mã và các trường hợp dễ đảo |
| Chỉ kiểm tra không có exception | Sai giá trị vẫn có thể được đọc thành công |
| So sánh tham chiếu Java | Không phản ánh đúng hợp đồng giá trị |
| Chuẩn hóa mọi dữ liệu sai thành mặc định | Test có thể vượt qua nhưng thông tin bị mất |
| Exception bất kỳ được chấp nhận | Lỗi thiết lập fixture có thể bị nhận nhầm là lỗi dữ liệu |
| Đọc ở kết nối khác trước commit | Không thấy dòng chưa commit theo cơ chế giao dịch |
| Test DB khác với môi trường triển khai | Kiểu, null và hành vi driver có thể khác |

Bắt đầu từ hợp đồng rồi kiểm soát đường thực thi, thay vì thêm các assertion cho đến khi test có vẻ nhiều.

## 15. Mở rộng ma trận sang các kiểu khác

Một bộ kiểm thử đối xứng cần tính cả những mất mát thông tin được phép và không được phép:

| Nhóm kiểu | Giá trị hợp lệ/biên | Trường hợp sai hoặc mất thông tin cần kiểm tra |
| --- | --- | --- |
| BigDecimal | 0, âm nếu được phép, biên precision/scale | Làm tròn ngoài chính sách, vượt miền cột |
| Chuỗi | Unicode, độ dài biên, rỗng nếu hợp lệ | Cắt dữ liệu, encoding, chuẩn hóa không công bố |
| Enum mã số/chuỗi | Mọi mã công bố, fixture lịch sử | Mã không nhận diện, nhầm ordinal với mã ổn định |
| Ngày giờ | Ngày nhuận, phần lẻ đúng precision, offset khác UTC | Mất precision, sai instant/local semantics |
| Nhị phân | Rỗng, byte không phải văn bản | Chuyển qua charset hoặc cắt dữ liệu |
| JSON/value object | Cấu trúc hợp lệ, trường tùy chọn | Nội dung không parse được, schema không phù hợp |

Với BigDecimal, `compareTo == 0` kiểm tra giá trị số; kiểm tra scale riêng khi đó là hợp đồng. Với thời điểm, so sánh cùng instant nếu DB không bảo toàn offset gốc. Không dùng cùng một kiểu assertion cho mọi loại dữ liệu.

Nếu hợp đồng chủ động chuẩn hóa, cần một test xác nhận dạng chuẩn và một test bảo vệ những phần không được mất. Không viết test chấp nhận mọi khác biệt chỉ vì “cơ sở dữ liệu có thể thay đổi”.

## 16. Phản ứng với dữ liệu cũ sai và xử lý vận hành

Một handler đọc mã không nhận diện có thể làm cả truy vấn thất bại nếu kết quả chứa dòng đó. Ứng dụng cần chọn chính sách theo nhu cầu:

- Báo lỗi và làm rõ dữ liệu cần sửa.
- Có một mô hình giá trị không nhận diện được thiết kế rõ, giữ được thông tin cần thiết.
- Dùng một luồng đọc thô/kiểm kê riêng để hỗ trợ sửa dữ liệu cũ.

Không tự trả NORMAL hoặc null chỉ để mọi truy vấn tiếp tục chạy nếu điều đó che mất lỗi và làm thay đổi quyết định nghiệp vụ.

Nếu cần làm sạch dữ liệu, kiểm kê giá trị thô và bảng mã có bằng chứng trước khi chuyển đổi. Một handler không phải nơi nên bí mật UPDATE dữ liệu trong lúc đang đọc ResultSet.

Với dữ liệu nhạy cảm, log cần đủ xác định trường/định dạng lỗi mà không phát tán nguyên nội dung. Ca kiểm thử có thể xác nhận thông báo không chứa giá trị nhạy cảm nếu đó là yêu cầu của ứng dụng.

## 17. Quy trình xây một bộ kiểm thử cho TypeHandler

1. Viết bảng Java ↔ biểu diễn lưu trữ và chính sách null.
2. Chọn đại lượng cần bảo toàn: giá trị, scale, instant, byte hoặc mã.
3. Viết các ca ghi và đối chiếu dữ liệu DB thô với kỳ vọng độc lập.
4. Tạo fixture DB không qua encoder để kiểm tra chiều đọc.
5. Bổ sung round-trip qua Mapper thật.
6. Tạo giá trị ngoài hợp đồng ở đúng tầng và xác nhận phản ứng cụ thể.
7. Kiểm soát transaction, session/cache và reset fixture.
8. Kiểm tra phạm vi đăng ký không làm những thuộc tính khác đổi hành vi.

Các bước này tạo những bằng chứng khác nhau. Không cần biến mọi quy tắc nhỏ thành một fixture lớn, nhưng phải biết ca nào đang bảo vệ thuật toán, cấu hình, driver và tương thích dữ liệu cũ.

## 18. Bài tập thực hành

### Bài tập 1: phát hiện hai chiều cùng sai

Cố ý đảo mã N/H ở cả chiều ghi và đọc trong một bản thực hành. Xác định test round-trip nào vẫn vượt qua và những ca biểu diễn thô/fixture độc lập nào sẽ phát hiện.

### Bài tập 2: null không phải mặc định

Thiết kế một handler số hoặc enum có nullable. Viết những kỳ vọng phân biệt SQL NULL, số 0 hoặc mã đầu tiên và trường hợp không có dòng trong bảng.

### Bài tập 3: dữ liệu lỗi ở đúng tầng

Một cột sản xuất có CHECK chặn mã X. Đề xuất cách kiểm tra decoder với dữ liệu cũ không hợp lệ mà không vô hiệu hóa ràng buộc ở hệ thống đang chạy, đồng thời vẫn có một test riêng cho CHECK.

### Bài tập 4: hợp đồng chuẩn hóa

Một handler cho phép chuỗi có khoảng trắng ngoài được chuẩn hóa. Viết quan hệ encode/decode mong muốn và dữ liệu giúp xác nhận chuẩn hóa có chủ đích, không làm mất nội dung bên trong.

### Bài tập 5: driver và phiên xác minh

Lập một ca ghi qua Mapper, commit, đọc thô và đọc ánh xạ ở session mới. Chỉ ra vì sao đọc khác kết nối trước commit hoặc chỉ nhìn đối tượng input chưa chứng minh được TypeHandler đúng hai chiều.

## 19. Ghi nhớ

Kiểm thử TypeHandler cần xác nhận cả tính đối xứng và hợp đồng biểu diễn dữ liệu độc lập. Ghi–đọc cùng phiên bản có thể che một bảng mã sai ở cả hai chiều.

Dùng fixture thô, kiểm tra giá trị lưu thực tế, null và phản ứng với dữ liệu không hợp lệ. Kiểm soát session/giao dịch và đi qua đúng cấu hình Mapper để kết quả kiểm thử phản ánh toàn bộ đường chuyển đổi cần tin cậy.