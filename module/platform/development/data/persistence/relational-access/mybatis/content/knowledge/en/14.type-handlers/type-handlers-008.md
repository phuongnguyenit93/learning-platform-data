# Viết TypeHandler tùy biến bằng BaseTypeHandler

Một cơ sở dữ liệu cũ có thể lưu trạng thái đơn hàng bằng các mã N, P, C trong khi mã Java sử dụng enum CREATED, PAID, CANCELLED. Handler theo tên enum không tự hiểu rằng P tương ứng PAID. Ứng dụng cần một quy tắc chuyển đổi riêng và áp dụng nhất quán ở cả tham số lẫn kết quả.

Trong chương **TypeHandler** của MYBATIS, `BaseTypeHandler<T>` là lớp nền thường dùng để triển khai việc chuyển đổi đó tại ranh giới JDBC. MyBatis vẫn chịu trách nhiệm thực hiện Mapper, SqlSession, SQL động và resultMap; handler tập trung vào cách ghi một giá trị Java vào tham số và đọc một giá trị JDBC về kiểu Java tương ứng.

Bài học triển khai một handler hoàn chỉnh cho enum có mã ổn định, cấu hình mapper và giải thích chính sách NULL, lỗi chuyển đổi, phạm vi đăng ký. Ví dụ SQL dùng PostgreSQL với cột VARCHAR thông thường.

## 1. Khi nào cần handler tùy biến?

Một handler riêng phù hợp khi kiểu hoặc quy ước lưu trữ cần cách chuyển đổi khác handler sẵn có, chẳng hạn:

- Enum dùng mã nghiệp vụ riêng thay cho name() hoặc ordinal().
- Một value object được lưu trong một cột có biểu diễn đã xác định.
- Dữ liệu legacy cần cách giải mã có quy tắc rõ ràng.
- Kiểu dữ liệu đặc thù của JDBC driver cần cách đọc hoặc ghi riêng.

Không cần viết handler chỉ để đổi tên cột `status_code` thành thuộc tính `status`. Quan hệ tên thuộc resultMap; quan hệ giá trị N thành CREATED mới là phần chuyển đổi của handler.

Handler cũng không nên trở thành nơi kiểm tra quyền, mở một SqlSession mới hoặc quyết định một giao dịch được commit hay rollback. Những trách nhiệm đó thuộc luồng xử lý ở tầng phù hợp.

## 2. Xác định hợp đồng trước khi viết lớp

Ví dụ chọn hợp đồng:

| Giá trị Java | Chuỗi lưu trong cột |
|---|---|
| `OrderStatus.CREATED` | `N` |
| `OrderStatus.PAID` | `P` |
| `OrderStatus.CANCELLED` | `C` |
| NULL | SQL NULL nếu schema cho phép |

Các quy tắc bổ sung:

- Mã được so khớp chính xác, không tự trim hoặc đổi chữ hoa/thường.
- Chuỗi rỗng và mã không biết là dữ liệu không hợp lệ.
- Không tự đổi dữ liệu không hợp lệ thành NULL hoặc một trạng thái mặc định.
- Ba đường đọc JDBC phải có cùng chính sách giải mã.
- Mỗi hằng enum có một mã riêng để chuyển đổi hai chiều không mơ hồ.

Có thể mô tả hai chiều:

```text
OrderStatus.PAID
    → encode
    → "P"
    → PreparedStatement
    → cột VARCHAR

Cột VARCHAR
    → ResultSet hoặc CallableStatement
    → "P"
    → decode
    → OrderStatus.PAID
```

Tính chất cần giữ với giá trị hợp lệ:

```text
decode(encode(value)) = value
```

Nếu chính sách có chuẩn hóa, còn phải định nghĩa biểu diễn nào là biểu diễn chuẩn được ghi lại.

## 3. Tạo enum có mã lưu trữ

```java
package example.orders;

public enum OrderStatus {
    CREATED("N"),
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
        for (OrderStatus status : values()) {
            if (status.code.equals(code)) {
                return status;
            }
        }
        throw new IllegalArgumentException(
            "Không nhận diện mã trạng thái: " + code
        );
    }
}
```

Hàm fromCode giải quyết quan hệ mã–enum, không phụ thuộc JDBC. Handler sẽ xử lý SQL NULL trước khi gọi hàm này.

Với một tập mã lớn, có thể dùng một map tra cứu bất biến và kiểm tra trùng mã khi khởi tạo. Với ba giá trị ở ví dụ, vòng lặp giúp quy tắc dễ đọc.

Tên PAID có thể thay đổi theo một kế hoạch refactor mà mã P vẫn được giữ nếu đó là hợp đồng được chọn. Tuy nhiên, thay chính mã P vẫn là thay đổi dữ liệu cần phối hợp với các bên đọc và ghi.

## 4. Bốn phương thức của BaseTypeHandler

Khi kế thừa `BaseTypeHandler<OrderStatus>`, cần triển khai:

| Phương thức | Ngữ cảnh |
|---|---|
| `setNonNullParameter` | Ghi một giá trị Java khác NULL vào PreparedStatement |
| `getNullableResult(ResultSet, String)` | Đọc theo tên hoặc nhãn cột |
| `getNullableResult(ResultSet, int)` | Đọc theo vị trí cột |
| `getNullableResult(CallableStatement, int)` | Đọc tham số kết quả của CallableStatement |

Tên getNullableResult nhắc rằng đường đọc phải có chính sách cho dữ liệu SQL NULL. Không chỉ viết một phương thức theo tên cột rồi để những phương thức khác trả NULL hoặc ném lỗi chưa hỗ trợ nếu handler được dự định dùng đầy đủ.

BaseTypeHandler cung cấp phần khung gọi và xử lý tham số NULL theo cơ chế TypeHandler. Phần chuyển giá trị thực tế vẫn nằm trong triển khai của ứng dụng.

## 5. Handler hoàn chỉnh

```java
package example.mybatis;

import example.orders.OrderStatus;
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
public class OrderStatusCodeTypeHandler
        extends BaseTypeHandler<OrderStatus> {

    @Override
    public void setNonNullParameter(
            PreparedStatement ps,
            int parameterIndex,
            OrderStatus parameter,
            JdbcType jdbcType) throws SQLException {
        ps.setString(parameterIndex, parameter.getCode());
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

    private OrderStatus decode(String rawCode) throws SQLException {
        if (rawCode == null) {
            return null;
        }

        try {
            return OrderStatus.fromCode(rawCode);
        } catch (IllegalArgumentException ex) {
            throw new SQLException(
                "Không thể đọc mã trạng thái đơn hàng: " + rawCode,
                "22000",
                ex
            );
        }
    }
}
```

Ba phương thức đọc đều gọi cùng decode, nên cùng giải quyết NULL, chuỗi rỗng và mã lạ. Việc giữ quy tắc một nơi tránh trường hợp đọc theo tên chấp nhận một giá trị nhưng đọc theo vị trí lại cho kết quả khác.

SQLState 22000 trong ví dụ thể hiện nhóm lỗi dữ liệu chung cho lỗi chuyển đổi do handler phát hiện. Ứng dụng có thể chọn chính sách chẩn đoán phù hợp, nhưng không nên che nguyên nhân bằng cách trả một trạng thái mặc định tùy ý.

Handler không có trạng thái riêng của một request. Nó không lưu ResultSet, parameterIndex hay giá trị cuối cùng vào field của instance.

## 6. Những việc lớp nền làm và những việc handler phải làm

### 6.1. Chiều ghi NULL

Trong luồng MyBatis thông thường, khi tham số Java là NULL, cơ chế binding xử lý SQL NULL theo JdbcType của parameter mapping hoặc cấu hình liên quan. `setNonNullParameter` dành cho giá trị khác NULL.

Vì vậy, handler trên không cần tự gọi `parameter.getCode()` cho một tham số NULL. Placeholder sẽ khai báo `jdbcType=VARCHAR` để hợp đồng rõ ràng.

Khai báo này không cho phép ghi NULL vào một cột NOT NULL. Schema và validation vẫn quyết định dữ liệu nào được chấp nhận.

### 6.2. Chiều đọc NULL

`ResultSet.getString(...)` và `CallableStatement.getString(...)` trả NULL cho giá trị SQL NULL, nên decode kiểm tra trực tiếp rawCode.

Nếu một handler khác đọc bằng phương thức trả primitive, như getInt, giá trị số 0 có thể xuất hiện cho SQL NULL. Khi cần phân biệt, phải kiểm tra wasNull ngay sau lần đọc đó:

```java
int raw = rs.getInt(columnIndex);
if (rs.wasNull()) {
    return null;
}
// Chuyển raw sang kiểu Java đích theo hợp đồng.
```

Đây là minh họa cho handler số khác, không phải phần thêm vào handler chuỗi của bài. Không dựa vào giả định BaseTypeHandler luôn tự kiểm tra wasNull thay cho mọi triển khai getNullableResult.

### 6.3. Đóng tài nguyên

Handler đọc/ghi trên statement và result set được truyền vào. Nó không tự đóng các tài nguyên đó vì vòng đời thuộc luồng JDBC do MyBatis quản lý.

Đóng ResultSet sau khi đọc một cột có thể làm các thuộc tính tiếp theo hoặc các hàng sau không đọc được. Handler cũng không gọi commit hay rollback trên connection.

## 7. Ý nghĩa của các annotation đăng ký

```java
@MappedTypes(OrderStatus.class)
```

mô tả kiểu Java mà handler phục vụ khi nó được đăng ký theo cơ chế tương ứng.

```java
@MappedJdbcTypes(value = JdbcType.VARCHAR, includeNullJdbcType = true)
```

mô tả các khóa JdbcType liên quan khi đăng ký. `includeNullJdbcType=true` cho phép đăng ký thêm trường hợp việc tra cứu handler không chỉ định một JdbcType cụ thể.

Điểm cần phân biệt:

```text
JdbcType chưa được chỉ định trong tra cứu handler
    khác với
Giá trị cột SQL là NULL
```

`includeNullJdbcType` không phải thiết lập cho phép một cột nhận NULL và cũng không thay thế logic decode(NULL).

Các annotation không tự làm một lớp bất kỳ trên classpath được nạp vào mọi SqlSessionFactory. Cần có cơ chế đăng ký, quét package hoặc lựa chọn cục bộ để MyBatis thực sự dùng handler.

## 8. Schema và đối tượng Java của ví dụ

### 8.1. Bảng order_record

```sql
CREATE TABLE order_record (
    order_id BIGINT PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    status_code VARCHAR(1),
    total NUMERIC(15, 2) NOT NULL,
    CONSTRAINT ck_order_record_status_code
        CHECK (status_code IN ('N', 'P', 'C'))
);

INSERT INTO order_record (
    order_id, tenant_id, status_code, total
)
VALUES
    (1001, 1, 'N', 250000.00),
    (1002, 1, NULL, 120000.00);
```

Cột status_code cho phép NULL để minh họa. Nếu trạng thái bắt buộc trong domain, cần NOT NULL và validation tương ứng.

CHECK bảo vệ tập mã lưu trữ của bảng trong ví dụ. Handler vẫn cần xử lý mã không biết vì nó có thể được dùng với dữ liệu legacy hoặc một projection SQL khác không đi qua ràng buộc này.

### 8.2. OrderRecord

```java
package example.orders;

import java.math.BigDecimal;

public class OrderRecord {
    private Long id;
    private Long tenantId;
    private OrderStatus status;
    private BigDecimal total;

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public Long getTenantId() {
        return tenantId;
    }

    public void setTenantId(Long tenantId) {
        this.tenantId = tenantId;
    }

    public OrderStatus getStatus() {
        return status;
    }

    public void setStatus(OrderStatus status) {
        this.status = status;
    }

    public BigDecimal getTotal() {
        return total;
    }

    public void setTotal(BigDecimal total) {
        this.total = total;
    }
}
```

Tên cột status_code và thuộc tính status khác nhau. ResultMap chỉ quan hệ tên đó; handler chỉ quan hệ giá trị mã–enum.

## 9. Chọn handler cục bộ trong mapper

Interface:

```java
package example.orders;

import java.util.List;
import org.apache.ibatis.annotations.Param;

public interface OrderRecordMapper {
    int insert(OrderRecord order);

    OrderRecord findById(
        @Param("tenantId") Long tenantId,
        @Param("id") Long id
    );

    List<OrderRecord> findByStatus(
        @Param("tenantId") Long tenantId,
        @Param("status") OrderStatus status
    );
}
```

XML:

```xml
<mapper namespace="example.orders.OrderRecordMapper">
    <resultMap id="orderRecordMap"
               type="example.orders.OrderRecord"
               autoMapping="false">
        <id property="id" column="order_id"/>
        <result property="tenantId" column="tenant_id"/>
        <result property="status"
                column="status_code"
                javaType="example.orders.OrderStatus"
                jdbcType="VARCHAR"
                typeHandler="example.mybatis.OrderStatusCodeTypeHandler"/>
        <result property="total" column="total"/>
    </resultMap>

    <insert id="insert" parameterType="example.orders.OrderRecord">
        INSERT INTO order_record (
            order_id, tenant_id, status_code, total
        )
        VALUES (
            #{id},
            #{tenantId},
            #{status,javaType=example.orders.OrderStatus,jdbcType=VARCHAR,typeHandler=example.mybatis.OrderStatusCodeTypeHandler},
            #{total,jdbcType=NUMERIC}
        )
    </insert>

    <select id="findById" resultMap="orderRecordMap">
        SELECT order_id, tenant_id, status_code, total
        FROM order_record
        WHERE tenant_id = #{tenantId}
          AND order_id = #{id}
    </select>

    <select id="findByStatus" resultMap="orderRecordMap">
        SELECT order_id, tenant_id, status_code, total
        FROM order_record
        WHERE tenant_id = #{tenantId}
        <choose>
            <when test="status == null">
                AND status_code IS NULL
            </when>
            <otherwise>
                AND status_code = #{status,javaType=example.orders.OrderStatus,jdbcType=VARCHAR,typeHandler=example.mybatis.OrderStatusCodeTypeHandler}
            </otherwise>
        </choose>
        ORDER BY order_id
    </select>
</mapper>
```

Cấu hình cục bộ làm rõ cả ba vị trí quan trọng:

- INSERT dùng mã riêng khi ghi.
- ResultMap dùng mã riêng khi đọc.
- Điều kiện tìm kiếm bind enum thành cùng mã riêng.

Nếu chỉ thêm handler vào resultMap, tham số INSERT hoặc WHERE có thể vẫn được chuyển bằng handler khác. Một quy tắc chuyển đổi hai chiều cần được áp dụng nhất quán ở những vị trí sử dụng tương ứng.

## 10. Ghi và đọc lại một giá trị

Đoạn mã sau giả định `SqlSessionFactory sqlSessionFactory` đã cấu hình và đăng ký mapper:

```java
OrderRecord input = new OrderRecord();
input.setId(2001L);
input.setTenantId(1L);
input.setStatus(OrderStatus.PAID);
input.setTotal(new java.math.BigDecimal("350000.00"));

try (org.apache.ibatis.session.SqlSession session =
         sqlSessionFactory.openSession()) {
    OrderRecordMapper mapper = session.getMapper(OrderRecordMapper.class);
    int affectedRows = mapper.insert(input);

    if (affectedRows != 1) {
        throw new IllegalStateException("Không thêm được đơn hàng");
    }
    session.commit();
}

try (org.apache.ibatis.session.SqlSession session =
         sqlSessionFactory.openSession()) {
    OrderRecordMapper mapper = session.getMapper(OrderRecordMapper.class);
    OrderRecord stored = mapper.findById(1L, 2001L);

    if (stored == null) {
        throw new IllegalStateException("Không tìm thấy đơn đã lưu");
    }

    System.out.println(stored.getStatus() == OrderStatus.PAID);
    System.out.println(stored.getStatus().getCode());
}
```

Kết quả mong muốn là true và P. Câu SQL trực tiếp đọc status_code của hàng 2001 cần thấy P, không phải PAID.

Dùng một session mới cho chiều đọc giúp quan sát dữ liệu đã commit theo luồng minh họa, thay vì chỉ xem giá trị enum còn nằm trong đối tượng input.

Nếu Spring quản lý giao dịch qua MyBatis-Spring, cách tổ chức dịch vụ có thể khác ví dụ SqlSession trực tiếp. Handler vẫn chỉ chuyển giá trị trên các lời gọi JDBC được MyBatis cung cấp; không tự tạo thêm giao dịch.

## 11. Đăng ký theo kiểu Java để giảm khai báo lặp

Nếu mọi cột dùng OrderStatus trong một Configuration đều có cùng biểu diễn N/P/C, có thể đăng ký handler theo kiểu:

```xml
<typeHandlers>
    <typeHandler javaType="example.orders.OrderStatus"
                 handler="example.mybatis.OrderStatusCodeTypeHandler"/>
</typeHandlers>
```

Hoặc sử dụng cơ chế quét package handler của môi trường tích hợp đã được cấu hình. Annotation trên lớp cung cấp thông tin kiểu/JdbcType cho cơ chế đăng ký tương ứng.

Sau khi đăng ký đúng và xác minh lựa chọn handler, những mapping phù hợp có thể không cần lặp typeHandler tại mọi vị trí. Tuy nhiên, ví dụ chính giữ khai báo cục bộ để phạm vi chuyển đổi dễ quan sát.

### Khi cùng enum có nhiều biểu diễn

Giả sử bảng mới lưu PAID bằng tên, còn bảng legacy lưu P. Đăng ký handler mã P cho toàn bộ OrderStatus có thể ảnh hưởng các mapper đang đọc bảng mới.

Trong tình huống đó, có thể chọn handler cục bộ cho những cột và tham số đặc biệt hoặc thiết kế kiểu Java phù hợp với các hợp đồng khác nhau. Không mở rộng phạm vi đăng ký chỉ để xóa vài đoạn cấu hình lặp.

Mỗi SqlSessionFactory có Configuration riêng. Handler được đăng ký ở factory này không tự xuất hiện ở factory khác chỉ vì chúng dùng cùng một lớp enum.

## 12. Xử lý mã không hợp lệ mà không che dữ liệu lỗi

Handler của bài có chính sách:

| Giá trị JDBC | Kết quả |
|---|---|
| `N` | CREATED |
| `P` | PAID |
| `C` | CANCELLED |
| NULL | Java NULL |
| Chuỗi rỗng | Lỗi chuyển đổi |
| `p` | Lỗi chuyển đổi theo chính sách phân biệt cách viết |
| `X` | Lỗi chuyển đổi |

Một SQLException do decode tạo có thể tiếp tục được MyBatis hoặc framework bọc thành lỗi đọc kết quả. Cần giữ nguyên nguyên nhân để chẩn đoán, không catch mọi lỗi rồi trả CREATED hoặc NULL.

Trả NULL cho mã X sẽ làm lẫn hai trạng thái:

```text
Cột SQL thật sự không có giá trị
    và
Cột có dữ liệu nhưng ứng dụng không hiểu
```

Nếu nghiệp vụ cần khả năng đọc tương thích nhiều mã cũ/mới, có thể thiết kế một bảng chuyển đổi rõ ràng. Không tự trim hoặc chấp nhận mọi chữ thường như một biện pháp chung nếu điều đó làm mất dấu hiệu dữ liệu sai mà hệ thống cần phát hiện.

Ràng buộc CHECK của bảng chính không cho insert X. Một projection thử nghiệm độc lập có thể trả một mã lạ mà không sửa ràng buộc:

```sql
SELECT
    9999 AS order_id,
    1 AS tenant_id,
    'X' AS status_code,
    0.00 AS total;
```

Khi được ánh xạ qua resultMap dùng handler, hàng này phục vụ việc quan sát chính sách mã không biết. Nó không phải dữ liệu được phép thêm vào bảng nghiệp vụ của ví dụ.

## 13. Handler nên nhỏ và không giữ trạng thái theo request

Một TypeHandler có thể được MyBatis tái sử dụng cho nhiều lần thực thi. Các field như:

```text
lastValue
currentUserId
currentConnection
lastColumnIndex
```

không phù hợp để giữ thông tin riêng của một lần đọc/ghi trên một instance dùng chung.

Handler của bài chỉ chứa hành vi chuyển đổi và sử dụng dữ liệu cục bộ trong phương thức. Điều đó giúp nó không phụ thuộc vào thứ tự request hoặc thứ tự cột được đọc.

Những việc không nên đưa vào handler này:

- Truy vấn thêm bảng trạng thái cho từng ô dữ liệu.
- Gửi thông báo khi đọc một trạng thái cụ thể.
- Kiểm tra người dùng có được chuyển trạng thái hay không.
- Tự retry một câu UPDATE hoặc điều khiển giao dịch.
- Đóng statement/result set do MyBatis cung cấp.

Ví dụ, chuyển CREATED sang CANCELLED có được phép hay không là quy tắc nghiệp vụ. Handler chỉ biết CANCELLED được biểu diễn bằng C.

## 14. Chọn đúng phương thức JDBC và loại cột

Handler dùng `setString` và `getString`, phù hợp hợp đồng cột VARCHAR của bài. Nó không được thiết kế như một handler nhận mọi loại JdbcType tùy ý.

Nếu cột đổi sang số nguyên hoặc một kiểu enum native, cần xem lại:

- Phương thức binding tham số.
- Kiểu mà JDBC driver trả về.
- Cách nhận biết SQL NULL.
- Đăng ký JdbcType và cấu hình từng mapping.
- Cú pháp hoặc phép cast SQL cần thiết theo hệ quản trị.

Thêm annotation hỗ trợ một JdbcType khác không tự biến phần thân setString/getString thành một cách chuyển đổi đúng cho mọi kiểu dữ liệu.

Với mã một ký tự, VARCHAR(1) trong ví dụ giúp tránh một số giả định về padding của kiểu CHAR. Nếu schema thực tế dùng CHAR và driver trả khoảng trắng theo cách khác, cần xác định quy tắc dữ liệu đó trước khi quyết định có trim hay không.

## 15. Những khía cạnh nên được xác minh khi phát triển handler

Một handler tùy biến cần được xem theo các đường đi có ý nghĩa:

| Nhóm | Điều cần xác minh |
|---|---|
| Encode | Mỗi hằng Java tạo đúng mã SQL |
| Decode | Mỗi mã hợp lệ trả đúng enum |
| NULL | Không lẫn SQL NULL với mã rỗng hoặc mã không biết |
| Ba đường đọc | Theo tên, theo vị trí và CallableStatement cùng chính sách |
| Binding | Tham số dùng đúng phương thức JDBC và JdbcType liên quan |
| Tích hợp mapper | Parameter mapping và result mapping thật sự chọn handler mong muốn |
| Giao dịch | Lỗi chuyển đổi được truyền về đúng luồng xử lý, không bị biến thành dữ liệu mặc định |

Có thể xác minh phần chuyển mã độc lập với cơ sở dữ liệu, sau đó quan sát binding và kết quả qua môi trường JDBC phù hợp. Chỉ kiểm tra OrderStatus.fromCode chưa chứng minh MyBatis đã đăng ký và chọn đúng handler ở một mapper cụ thể.

Nếu ứng dụng thực sự dùng tham số OUT, cần có một trường hợp phù hợp để đi qua đường CallableStatement; ba phương thức giống nhau về code không thay thế việc hiểu đường sử dụng thực tế.

## 16. Lỗi thường gặp

| Hiện tượng | Điều cần kiểm tra |
|---|---|
| Bảng vẫn lưu PAID thay vì P | Parameter mapping có dùng handler mới hay vẫn dùng EnumTypeHandler theo tên |
| Insert đúng mã nhưng đọc lại lỗi | ResultMap đã chọn cùng hợp đồng decode chưa |
| Tìm theo PAID không ra hàng P | Điều kiện WHERE có bind enum bằng handler mã riêng không |
| NULL bị biến thành một enum mặc định | Decode hoặc giá trị khởi tạo của đối tượng có đang gộp trạng thái không |
| Đọc theo tên đúng, đọc theo vị trí khác | Ba overload có dùng cùng hàm chuyển đổi không |
| Handler có annotation nhưng không được dùng | Lớp đã được đăng ký/quét trong đúng Configuration chưa |
| Một mapper khác bị thay đổi hành vi | Phạm vi đăng ký handler có quá rộng cho enum đó không |
| Giá trị 0 bị nhầm thành NULL trong handler số khác | Có kiểm tra wasNull sau getter primitive không |
| Các cột sau không đọc được | Handler có tự đóng ResultSet/statement không |
| Lỗi thay đổi theo request đồng thời | Có state riêng của lần gọi được lưu trong field của handler không |

Khi chẩn đoán, nên lần theo đủ kiểu Java, JdbcType, parameter/result mapping và lớp handler được chọn. Chỉ nhìn tên lớp handler trong source chưa chứng minh luồng thực thi đang dùng nó.

## 17. Bài tập thực hành

Với enum, handler và mapper của bài:

1. Ghi một đơn PAID rồi đọc bằng session mới, đối chiếu chuỗi P trong cột với enum Java.
2. Đọc bản ghi status_code NULL, phân biệt nó với mã lạ và chuỗi rỗng.
3. Gọi findByStatus với PAID và với NULL; chỉ ra phần việc của handler và phần lựa chọn SQL IS NULL.
4. Đối chiếu ba overload getNullableResult và xác định vì sao dùng chung decode giữ chính sách nhất quán.
5. Quan sát một projection trả mã X qua resultMap, giữ nguyên nguyên nhân lỗi thay vì trả một giá trị mặc định.
6. Thiết kế cấu hình cho cùng enum xuất hiện ở hai bảng có biểu diễn khác nhau; chọn phạm vi đăng ký phù hợp.
7. Phân tích một handler số dùng getInt, xác định cách giữ sự khác nhau giữa SQL NULL và số 0.
8. Lập danh sách những thao tác phải ở tầng dịch vụ thay vì đưa vào handler khi nghiệp vụ thay đổi trạng thái.

Một BaseTypeHandler tốt có hợp đồng chuyển đổi nhỏ, đầy đủ đường đọc/ghi, xử lý NULL và lỗi rõ ràng, cùng phạm vi đăng ký có chủ đích. Khi mapper và schema sử dụng cùng biểu diễn, việc chuyển dữ liệu qua JDBC trở thành một phần có thể kiểm soát của ứng dụng MyBatis.