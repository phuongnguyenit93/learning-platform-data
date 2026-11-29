# Vai trò của @MappedTypes và @MappedJdbcTypes

Một TypeHandler viết đúng cách chuyển đổi dữ liệu vẫn có thể không được MyBatis chọn nếu phạm vi đăng ký không phù hợp. Hai annotation `@MappedTypes` và `@MappedJdbcTypes` giúp mô tả những kiểu mà handler được đăng ký để xử lý.

Chúng là metadata cho registry của MyBatis. Chúng không tự quét classpath, không sửa schema và không thay thế phần code đọc hoặc ghi JDBC bên trong handler.

Trong chương **TypeHandler** của module **MYBATIS**, hiểu hai annotation này giúp ánh xạ tham số và kết quả nhất quán, đồng thời tránh việc một handler vô tình áp dụng quá rộng hoặc không được chọn ở đường đọc.

## 1. Registry liên kết những thông tin nào?

Ở mức khái niệm, có thể hình dung TypeHandlerRegistry lưu các liên kết:

```text
(kiểu Java, JDBC type) -> TypeHandler
```

Ví dụ:

```text
(CustomerCode, VARCHAR) -> CustomerCodeTypeHandler
(CustomerCode, không chỉ định JDBC type) -> CustomerCodeTypeHandler
```

Khi dựng một ánh xạ tham số hoặc kết quả, MyBatis dùng thông tin kiểu tại vị trí đó để tìm handler phù hợp.

Thông tin đầu vào không phải lúc nào cũng đầy đủ. Một resultMap có thể biết thuộc tính là `CustomerCode` nhưng chưa khai báo JDBC type. Đây là một lý do quan trọng để hiểu cách đăng ký khi JDBC type không được chỉ định.

Registry thuộc về một `Configuration`. Nếu ứng dụng có nhiều cấu hình hoặc SqlSessionFactory, cần xác nhận handler được đăng ký trong cấu hình thực sự sử dụng statement.

## 2. @MappedTypes mô tả kiểu Java

Ví dụ:

```java
@MappedTypes(CustomerCode.class)
public class CustomerCodeTypeHandler
        extends BaseTypeHandler<CustomerCode> {
    // Các phương thức chuyển đổi.
}
```

Annotation thuộc package:

```java
org.apache.ibatis.type.MappedTypes
```

Nó cho MyBatis biết rằng khi đăng ký lớp handler qua cơ chế đọc metadata tương ứng, handler này phục vụ kiểu Java `CustomerCode`.

Nó không chỉ định:

- Tên bảng.
- Tên cột.
- Tên thuộc tính của một JavaBean.
- Tên tham số `@Param`.
- Một resultMap cụ thể.

Ví dụ `@MappedTypes(CustomerCode.class)` không có nghĩa “chỉ dùng cho cột customer_code”. Nếu nhiều thuộc tính cùng có kiểu CustomerCode, chúng có thể cùng nằm trong phạm vi đăng ký.

### Có thể suy ra kiểu từ generic

Một lớp kế thừa rõ ràng:

```java
BaseTypeHandler<CustomerCode>
```

đã cung cấp thông tin kiểu mà MyBatis có thể dùng trong những đường đăng ký phù hợp.

Vì vậy, `@MappedTypes` không bắt buộc cho mọi handler. Nó hữu ích khi muốn metadata rõ ràng hoặc khi cách tổ chức lớp làm việc suy luận kiểu khó hơn.

Không nên dùng raw type rồi giả định MyBatis luôn biết enum hoặc value object đích là gì.

### Nhiều Java type

Giá trị annotation có thể mô tả nhiều lớp Java. Tuy nhiên, handler phải thực sự có khả năng xử lý những kiểu đó.

Không liệt kê nhiều enum hoặc nhiều kiểu không tương thích chỉ để “chắc chắn được quét”. Metadata không làm một phép ép kiểu không hợp lệ trở nên an toàn.

## 3. @MappedJdbcTypes mô tả kiểu JDBC

Ví dụ:

```java
@MappedJdbcTypes(JdbcType.VARCHAR)
```

hoặc:

```java
@MappedJdbcTypes({
    JdbcType.VARCHAR,
    JdbcType.CHAR
})
```

Annotation thuộc package:

```java
org.apache.ibatis.type.MappedJdbcTypes
```

Nó mô tả những JDBC type được dùng khi đăng ký handler cho kiểu Java tương ứng.

Một kiểu Java có thể có nhiều biểu diễn lưu trữ. Chẳng hạn, một enum có cột lưu mã chuỗi và một cột lưu mã số. JDBC type có thể là một phần thông tin giúp phân biệt các handler.

Tuy nhiên, annotation này không phải một bộ kiểm tra schema:

- Không tạo hoặc sửa cột.
- Không thêm CAST vào SQL.
- Không tự đổi `setString` thành `setInt`.
- Không kiểm tra chiều dài cột.
- Không tự xác thực dữ liệu nghiệp vụ.

Nếu handler gọi `ps.setString(...)`, đó vẫn là thao tác JDBC mà code handler thực hiện. Metadata đăng ký và thuật toán chuyển đổi phải phù hợp nhau.

### Không phải danh sách cấm tuyệt đối tại runtime

Việc handler đăng ký cho VARCHAR không nên được hiểu là “nó tuyệt đối không bao giờ có thể được chọn khi JDBC type khác hoặc không được chỉ định”.

Registry còn có những quy tắc lựa chọn và dự phòng. Mapping cũng có thể chỉ định trực tiếp lớp handler.

Vì vậy, hãy coi annotation là metadata đăng ký, không phải một cơ chế cưỡng chế rằng handler chỉ có thể được sử dụng với đúng loại cột đã liệt kê.

## 4. includeNullJdbcType nghĩa là gì?

Ví dụ:

```java
@MappedJdbcTypes(
    value = JdbcType.VARCHAR,
    includeNullJdbcType = true
)
```

Ngoài liên kết cho VARCHAR, MyBatis còn đăng ký handler cho trường hợp **không chỉ định JDBC type** ở khóa tra cứu.

Có thể hình dung:

```text
(CustomerCode, VARCHAR) -> handler
(CustomerCode, null)    -> handler
```

`null` ở đây là “không có JDBC type trong metadata tra cứu”. Nó khác với giá trị SQL NULL.

| Khái niệm | Ý nghĩa |
| --- | --- |
| `includeNullJdbcType=true` | Đăng ký thêm khi khóa JDBC type của việc lựa chọn handler là null. |
| Tham số Java `null` | Dữ liệu đầu vào không có giá trị. |
| SQL NULL | Giá trị null trong cơ sở dữ liệu. |
| `JdbcType.NULL` | Một hằng trong hệ thống JDBC type, không phải khóa Java null. |
| `jdbcTypeForNull` | Cấu hình liên quan tới JDBC type dùng để bind tham số null khi thiếu khai báo phù hợp. |

Không nên dùng những khái niệm này thay cho nhau.

### Không tự thay đổi cách xử lý giá trị null

`includeNullJdbcType=true` không:

- Cho phép một cột NOT NULL nhận SQL NULL.
- Đổi Java null thành chuỗi rỗng.
- Tạo giá trị mặc định.
- Yêu cầu handler trả null ở chiều đọc.
- Thay thế kiểm tra null của getter JDBC.

Handler và cấu hình ánh xạ vẫn phải xử lý dữ liệu null theo hợp đồng riêng.

### Giá trị mặc định

`includeNullJdbcType` mặc định là false. Điều đó không có nghĩa mọi resultMap thiếu JDBC type chắc chắn không dùng được handler; còn có các quy tắc dự phòng trong registry.

Khai báo true giúp thể hiện rõ chủ định rằng handler cũng là lựa chọn phù hợp cho kiểu Java khi JDBC type chưa được nêu.

## 5. Tại sao đường đọc thường làm lộ khác biệt?

Xét resultMap:

```xml
<result property="code"
        column="customer_code"
        javaType="com.example.customer.CustomerCode"/>
```

Nó biết kiểu Java nhưng không có `jdbcType` tường minh.

Trong quá trình xây dựng ánh xạ, MyBatis có thể cần tìm handler với thông tin tương ứng:

```text
Java type = CustomerCode
JDBC type = không chỉ định
```

Nếu registry có liên kết cho khóa đó nhờ `includeNullJdbcType=true`, ý định lựa chọn rõ ràng hơn.

Một cách khác là khai báo JDBC type phù hợp:

```xml
<result property="code"
        column="customer_code"
        javaType="com.example.customer.CustomerCode"
        jdbcType="VARCHAR"/>
```

Hoặc chỉ định handler tường minh tại result mapping.

Không nên suy luận rằng vì cột thực tế trong bảng là VARCHAR nên mọi bước xây dựng resultMap đều đã có thông tin VARCHAR giống nhau. Phải xem metadata mà đường ánh xạ đang dùng có gì.

## 6. Quy tắc dự phòng khi không tìm được cặp chính xác

Ở mức khái niệm, khi tra handler cho một kiểu Java và JDBC type, registry có thể:

1. Tìm liên kết phù hợp với JDBC type yêu cầu.
2. Tìm liên kết cho trường hợp không chỉ định JDBC type.
3. Trong những trường hợp có một loại handler duy nhất phù hợp trong tập đăng ký, sử dụng lựa chọn đó.

Đây là lý do một handler chỉ khai báo VARCHAR vẫn có thể được chọn ở một số resultMap không khai báo JDBC type.

Cũng cần nhớ rằng registry có thể đã có handler mặc định hoặc handler khác được đăng ký trước đó. Không nên suy luận từ một annotation riêng lẻ mà bỏ qua trạng thái cấu hình cuối cùng.

Ví dụ khái niệm:

| Liên kết đã đăng ký cho T | Truy vấn không có JDBC type | Điều cần lưu ý |
| --- | --- | --- |
| Chỉ một loại handler cho VARCHAR | Có thể dùng quy tắc lựa chọn duy nhất. | Không dựa vào đó như hợp đồng cho mọi cấu hình. |
| Có handler tại khóa JDBC type null | Ưu tiên liên kết phù hợp này theo quy tắc tra cứu. | Có thể khác handler của VARCHAR. |
| Nhiều handler khác nhau, thiếu khóa null | Có thể không có một lựa chọn duy nhất. | Cần metadata hoặc handler tường minh. |

Đừng ghi nhớ quy tắc đơn giản như “false luôn lỗi, true luôn đúng”. Cần biết handler nào đã được đăng ký và statement có cấu hình riêng hay không.

## 7. Ví dụ hoàn chỉnh với một value object

Giả sử `CustomerCode` được lưu trong cột VARCHAR.

### Kiểu Java

```java
package com.example.customer;

public final class CustomerCode {
    private final String value;

    public CustomerCode(String value) {
        if (value == null || value.isEmpty()) {
            throw new IllegalArgumentException(
                "Customer code must not be empty"
            );
        }

        this.value = value;
    }

    public String getValue() {
        return value;
    }
}
```

Ví dụ chỉ minh họa hợp đồng nền; các giới hạn độ dài hoặc định dạng theo miền dữ liệu cần được bổ sung nếu nghiệp vụ yêu cầu.

### Handler có metadata

```java
package com.example.persistence.type;

import com.example.customer.CustomerCode;
import java.sql.CallableStatement;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import org.apache.ibatis.type.BaseTypeHandler;
import org.apache.ibatis.type.JdbcType;
import org.apache.ibatis.type.MappedJdbcTypes;
import org.apache.ibatis.type.MappedTypes;

@MappedTypes(CustomerCode.class)
@MappedJdbcTypes(
    value = JdbcType.VARCHAR,
    includeNullJdbcType = true
)
public final class CustomerCodeTypeHandler
        extends BaseTypeHandler<CustomerCode> {

    @Override
    public void setNonNullParameter(
            PreparedStatement ps,
            int index,
            CustomerCode parameter,
            JdbcType jdbcType) throws SQLException {

        ps.setString(index, parameter.getValue());
    }

    @Override
    public CustomerCode getNullableResult(
            ResultSet rs,
            String columnName) throws SQLException {

        return decode(rs.getString(columnName));
    }

    @Override
    public CustomerCode getNullableResult(
            ResultSet rs,
            int columnIndex) throws SQLException {

        return decode(rs.getString(columnIndex));
    }

    @Override
    public CustomerCode getNullableResult(
            CallableStatement cs,
            int columnIndex) throws SQLException {

        return decode(cs.getString(columnIndex));
    }

    private CustomerCode decode(String value)
            throws SQLException {

        if (value == null) {
            return null;
        }

        try {
            return new CustomerCode(value);
        } catch (IllegalArgumentException ex) {
            throw new SQLException(
                "Cannot decode CustomerCode",
                ex
            );
        }
    }
}
```

Hai annotation mô tả phạm vi đăng ký. Các phương thức mới là nơi thực hiện chuyển đổi.

## 8. Annotation không tự làm handler được phát hiện

Lớp handler có annotation nhưng không được đăng ký thì registry không tự biết rằng nó phải tìm lớp đó ở đâu.

Có thể đăng ký bằng cấu hình package:

```xml
<typeHandlers>
    <package name="com.example.persistence.type"/>
</typeHandlers>
```

Hoặc đăng ký một lớp:

```xml
<typeHandlers>
    <typeHandler
        handler="com.example.persistence.type.CustomerCodeTypeHandler"/>
</typeHandlers>
```

Hoặc qua Java:

```java
configuration.getTypeHandlerRegistry()
    .register(CustomerCodeTypeHandler.class);
```

Trong các đường đăng ký thích hợp này, MyBatis đọc metadata của handler để tạo các liên kết tương ứng.

Với Spring hoặc Spring Boot, cần dùng cơ chế đăng ký hoặc quét handler của cấu hình tích hợp đang áp dụng. Quét interface Mapper và quét TypeHandler là những việc khác nhau.

Một bean tồn tại trong container hoặc một file class tồn tại trên classpath không tự chứng minh handler đã có trong TypeHandlerRegistry.

## 9. Sử dụng handler qua registry

Mapper:

```java
public interface CustomerMapper {
    int insert(
        @Param("id") long id,
        @Param("code") CustomerCode code
    );

    CustomerRecord findById(@Param("id") long id);
}
```

`CustomerRecord` có thuộc tính `Long id` và `CustomerCode code`.

```xml
<mapper namespace="com.example.customer.CustomerMapper">

    <resultMap id="customerResult"
               type="com.example.customer.CustomerRecord">
        <id property="id" column="id"/>

        <result property="code"
                column="customer_code"
                javaType="com.example.customer.CustomerCode"/>
    </resultMap>

    <insert id="insert">
        INSERT INTO customers (id, customer_code)
        VALUES (
            #{id},
            #{code,javaType=com.example.customer.CustomerCode,jdbcType=VARCHAR}
        )
    </insert>

    <select id="findById"
            resultMap="customerResult">
        SELECT id, customer_code
        FROM customers
        WHERE id = #{id}
    </select>

</mapper>
```

Ở tham số, JDBC type được khai báo là VARCHAR. Ở resultMap, không khai báo JDBC type. Với registry đã đăng ký như ví dụ, cả hai đường có liên kết phù hợp với cùng handler.

Khai báo Java type ở ví dụ giúp làm rõ thông tin tra cứu; trong nhiều mapping, MyBatis còn có thể suy ra nó từ kiểu thuộc tính hoặc metadata phù hợp.

Mục tiêu không phải thêm annotation cho đủ bộ, mà là bảo đảm registry và statement có thông tin đúng để chọn cùng quy tắc lưu trữ.

## 10. Cấu hình tường minh có vai trò riêng

Một mapping có thể chọn lớp handler trực tiếp:

```xml
<result property="code"
        column="customer_code"
        typeHandler="com.example.persistence.type.CustomerCodeTypeHandler"/>
```

Hoặc ở tham số:

```xml
#{code,jdbcType=VARCHAR,typeHandler=com.example.persistence.type.CustomerCodeTypeHandler}
```

Đây là chỉ định tại vị trí ánh xạ. Không nên xem annotation trên handler là một bộ lọc tự động ngăn chỉ định tường minh sử dụng lớp đó.

Tương tự, một đường đăng ký cung cấp trực tiếp Java type và JDBC type có thể tạo liên kết theo các giá trị được cung cấp:

```java
configuration.getTypeHandlerRegistry().register(
    CustomerCode.class,
    JdbcType.VARCHAR,
    CustomerCodeTypeHandler.class
);
```

Không có một quy tắc đơn giản rằng annotation luôn thắng hoặc XML luôn thắng trong mọi tình huống. Cần phân biệt:

- Cách registry được đăng ký.
- Những liên kết cuối cùng trong registry.
- Mapping có chỉ định handler trực tiếp hay không.

Tránh cấu hình cùng một hợp đồng ở nhiều nơi với các giá trị mâu thuẫn rồi phụ thuộc vào thứ tự nạp để chọn kết quả.

## 11. Phạm vi đăng ký quá rộng

Giả sử một handler biến chuỗi mã khách hàng thành một biểu diễn đặc biệt và khai báo:

```java
@MappedTypes(String.class)
```

Nếu được đăng ký rộng, nó có thể ảnh hưởng nhiều tham số và cột String không phải mã khách hàng.

Vấn đề tương tự xảy ra khi cố đăng ký một handler riêng cho mọi Enum hoặc một collection tổng quát mà không có thông tin kiểu phần tử phù hợp.

Một value object như `CustomerCode` giúp biểu diễn một hợp đồng riêng bằng kiểu Java riêng. Registry có thể khoanh phạm vi mà không cần suy đoán từ tên cột.

Nếu cùng kiểu Java có nhiều hợp đồng lưu trữ, cân nhắc:

- Chỉ định handler tường minh cho từng mapping.
- Tách kiểu miền dữ liệu nếu ý nghĩa khác nhau.
- Giữ cấu hình registry hẹp và dễ quan sát.

Không dùng annotation như cách “bắt tất cả” rồi xử lý tùy tiện theo dữ liệu nhận được.

## 12. Nhiều handler và xung đột đăng ký

Có thể tồn tại:

```text
CustomerCode + VARCHAR -> HandlerA
CustomerCode + INTEGER -> HandlerB
```

Khi JDBC type được cung cấp rõ, registry có thêm thông tin để lựa chọn.

Khi không có JDBC type, cần một hợp đồng mặc định hoặc một chỉ định rõ tại mapping. Đừng kỳ vọng MyBatis đọc giá trị cột rồi tự đoán chính sách nghiệp vụ nào phù hợp.

Nếu hai handler cùng đăng ký một khóa, kết quả cấu hình có thể bị thay đổi theo quá trình đăng ký. Không nên coi thứ tự quét package là cơ chế ưu tiên nghiệp vụ.

Các dấu hiệu cần rà soát:

- Vừa cấu hình package scan vừa đăng ký thủ công nhiều lớp.
- Nhiều module cùng đăng ký handler cho một Java type phổ biến.
- Một handler thêm `includeNullJdbcType=true` và thay đổi lựa chọn mặc định.
- Mapping dựa vào quy tắc handler duy nhất trước đây, nhưng nay có thêm handler khác.

Việc thêm một handler mới có thể làm statement cũ đổi cách lựa chọn dù statement đó không được sửa.

## 13. Kiểm chứng registry sau khi cấu hình hoàn tất

Có thể quan sát lựa chọn theo từng khóa:

```java
TypeHandlerRegistry registry =
    configuration.getTypeHandlerRegistry();

TypeHandler<CustomerCode> varcharHandler =
    registry.getTypeHandler(
        CustomerCode.class,
        JdbcType.VARCHAR
    );

TypeHandler<CustomerCode> unspecifiedJdbcHandler =
    registry.getTypeHandler(
        CustomerCode.class,
        (JdbcType) null
    );
```

Cần kiểm tra kết quả có tồn tại và có đúng lớp mong đợi trong cấu hình thực tế của ứng dụng.

Tuy nhiên, registry đúng chưa chứng minh statement đang dùng handler đó. Mapping có thể chỉ định một handler khác hoặc cung cấp Java type không giống dự kiến.

Nên kiểm chứng thêm:

| Trường hợp | Điều cần xác nhận |
| --- | --- |
| Ghi giá trị không null | Đúng setter JDBC và biểu diễn lưu trữ. |
| Ghi null nếu hợp đồng cho phép | JDBC type dùng để đặt SQL NULL phù hợp. |
| ResultMap không có jdbcType | Chọn đúng handler theo chủ định. |
| ResultMap có jdbcType | Chọn đúng liên kết tương ứng. |
| Mapping có typeHandler tường minh | Quy tắc tại vị trí được áp dụng đúng. |
| Có handler thứ hai cho cùng kiểu Java | Không làm đường cũ đổi ngoài dự kiến. |
| Nhiều Configuration | Mỗi cấu hình cần dùng đều có đăng ký đúng. |

Với chiều đọc, dùng dữ liệu đã biết trong cơ sở dữ liệu. Với chiều ghi, kiểm tra biểu diễn cột độc lập với chính handler để tránh một round trip sai ở cả hai chiều vẫn trông đúng.

## 14. Chẩn đoán theo triệu chứng

| Triệu chứng | Hướng kiểm tra |
| --- | --- |
| Có annotation nhưng handler không chạy | Lớp có được đăng ký trong registry không. |
| Ghi đúng, đọc sai | ResultMap đang tra với Java type và JDBC type nào. |
| Thêm includeNullJdbcType không sửa được lỗi NULL | Có đang nhầm metadata lựa chọn với dữ liệu SQL NULL không. |
| Thêm handler mới làm mapping cũ đổi hành vi | Khóa đăng ký, lựa chọn mặc định và quy tắc dự phòng. |
| Handler áp dụng cho cột không liên quan | Phạm vi Java type quá rộng. |
| Một SqlSessionFactory đúng, factory khác sai | Cấu hình đăng ký của từng Configuration. |
| Annotation ghi VARCHAR nhưng handler gọi setter khác | Code chuyển đổi không khớp metadata. |
| Mapping tường minh vẫn dùng một handler ngoài annotation mong đợi | Kiểm tra chỉ định typeHandler tại vị trí đó. |

`@MappedTypes` trả lời handler được đăng ký cho kiểu Java nào. `@MappedJdbcTypes` bổ sung phạm vi JDBC type và lựa chọn khi không chỉ định JDBC type. Việc phát hiện lớp, đăng ký registry và chọn handler trong từng mapping vẫn cần được cấu hình và kiểm chứng.

Giữ ba việc đó rõ ràng giúp metadata phản ánh đúng hợp đồng lưu trữ, thay vì trở thành những annotation được thêm theo thử nghiệm cho đến khi một truy vấn tình cờ chạy được.
