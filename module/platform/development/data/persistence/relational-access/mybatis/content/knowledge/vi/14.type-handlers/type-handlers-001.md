# Vai trò của TypeHandler khi ghi tham số và đọc kết quả

Trong MyBatis, một thuộc tính Java và một cột cơ sở dữ liệu không phải lúc nào cũng có cùng cách biểu diễn. Một `BigDecimal` cần được truyền theo cơ chế JDBC phù hợp với số thập phân; một enum có thể được lưu dưới dạng mã; một đối tượng nhỏ có thể được biểu diễn trong một cột chuỗi.

`TypeHandler` là thành phần đứng ở ranh giới đó. Nó quy định cách MyBatis đưa một giá trị Java vào JDBC statement và cách đọc một giá trị JDBC trở lại Java.

Trong chương **TypeHandler** của module **MYBATIS**, nắm được vai trò hai chiều này giúp viết SQL chủ động mà vẫn ánh xạ dữ liệu nhất quán. TypeHandler xử lý biểu diễn của giá trị; cấu trúc SQL, quan hệ dữ liệu và nghiệp vụ vẫn có những thành phần chịu trách nhiệm riêng.

## 1. Hai chiều chuyển đổi

```text
Chiều tham số
Giá trị Java
    -> TypeHandler
    -> PreparedStatement
    -> Cơ sở dữ liệu

Chiều kết quả
Cột trong ResultSet hoặc tham số OUT
    -> TypeHandler
    -> Giá trị Java
    -> Thuộc tính hoặc kết quả Mapper
```

### Chiều ghi tham số

Mapper có:

```xml
WHERE total >= #{minTotal}
```

Nếu `minTotal` là `BigDecimal`, MyBatis chọn handler phù hợp để gán giá trị vào placeholder JDBC.

Về ý tưởng:

```java
preparedStatement.setBigDecimal(parameterIndex, minTotal);
```

Ứng dụng không cần tự gọi phương thức JDBC này khi đã dùng Mapper, nhưng lựa chọn thao tác tương ứng là trách nhiệm của handler.

“Ghi tham số” không chỉ xảy ra với INSERT hoặc UPDATE. Một SELECT có `WHERE id = #{id}` cũng cần bind giá trị trước khi thực thi.

### Chiều đọc kết quả

Khi đọc cột `total` vào thuộc tính `BigDecimal total`, handler sử dụng thao tác JDBC phù hợp, chẳng hạn:

```java
BigDecimal value = resultSet.getBigDecimal("total");
```

Giá trị trả về sau đó được MyBatis sử dụng trong quá trình ánh xạ đối tượng.

Hai chiều phải tuân thủ cùng hợp đồng dữ liệu. Nếu ghi enum thành mã `"P"` nhưng đọc bằng quy tắc mong đợi tên enum `"PAID"`, SQL có thể chạy thành công mà quá trình ánh xạ vẫn thất bại.

## 2. TypeHandler khác resultMap ở điểm nào?

Xét:

```xml
<resultMap id="orderResult"
           type="com.example.order.OrderRecord">
    <id property="id" column="id"/>
    <result property="status" column="status_code"/>
</resultMap>
```

`resultMap` nói rằng:

```text
cột status_code -> thuộc tính status
```

TypeHandler nói rằng:

```text
giá trị JDBC "P" -> giá trị Java OrderStatus.PAID
```

| Thành phần | Trách nhiệm |
| --- | --- |
| SQL | Chọn cột, lọc hàng, JOIN, cập nhật dữ liệu. |
| `#{...}` | Khai báo vị trí và thông tin tham số cần bind. |
| `resultMap` | Liên kết cột kết quả với thuộc tính hoặc đối số khởi tạo. |
| TypeHandler | Chuyển biểu diễn của từng giá trị tại ranh giới JDBC. |
| Service | Xác thực và thực hiện quy tắc nghiệp vụ. |

Một TypeHandler không sửa được việc resultMap trỏ tới sai tên cột. Ngược lại, một resultMap đúng cột cũng không đủ nếu quy tắc chuyển đổi giá trị bị sai.

Handler cũng không phải nơi nạp quan hệ khách hàng, gom nhiều hàng thành một collection hoặc gọi thêm một truy vấn để hoàn chỉnh đối tượng.

## 3. Những phương thức cốt lõi của TypeHandler

Interface `TypeHandler<T>` thể hiện hai chiều bằng các nhóm phương thức:

```java
void setParameter(
    PreparedStatement ps,
    int index,
    T parameter,
    JdbcType jdbcType
) throws SQLException;

T getResult(
    ResultSet rs,
    String columnName
) throws SQLException;

T getResult(
    ResultSet rs,
    int columnIndex
) throws SQLException;

T getResult(
    CallableStatement cs,
    int columnIndex
) throws SQLException;
```

Ý nghĩa:

- `setParameter` ghi giá trị vào placeholder có chỉ số bắt đầu từ 1.
- Hai biến thể đọc `ResultSet` hỗ trợ đọc theo nhãn cột hoặc chỉ số cột.
- Biến thể `CallableStatement` phục vụ đọc giá trị từ tham số đầu ra của lời gọi thủ tục.

Trong nhiều ứng dụng, handler tùy chỉnh kế thừa `BaseTypeHandler<T>` để dùng phần xử lý chung của MyBatis.

Lúc đó cần triển khai:

```java
setNonNullParameter(...)
getNullableResult(ResultSet, String)
getNullableResult(ResultSet, int)
getNullableResult(CallableStatement, int)
```

Không nên chỉ viết một phương thức đọc theo tên cột rồi bỏ qua các biến thể khác. Chúng là các đường truy cập thuộc cùng hợp đồng chuyển đổi.

## 4. Handler có sẵn và handler tùy chỉnh

MyBatis có nhiều handler cho các kiểu thông dụng như String, các kiểu số, Boolean, dữ liệu nhị phân, thời gian và enum. Không cần viết handler mới cho mọi field.

Handler tùy chỉnh hữu ích khi cách biểu diễn của ứng dụng khác với cách biểu diễn mặc định, ví dụ:

| Kiểu Java | Biểu diễn lưu trữ | Nhu cầu chuyển đổi |
| --- | --- | --- |
| Enum nghiệp vụ | Mã VARCHAR ngắn | Mã ổn định thay vì tên hoặc vị trí enum. |
| Một kiểu định danh riêng | Chuỗi hoặc số | Bọc và mở giá trị nền. |
| Một đối tượng nhỏ | Một cột JSON | Mã hóa và giải mã theo schema được quy định. |
| Boolean nghiệp vụ | Ký tự Y/N trong hệ thống cũ | Chuyển đổi theo quy ước cột. |

Việc cơ sở dữ liệu có thể tự ép kiểu không có nghĩa nên dựa hoàn toàn vào ép kiểu ngầm. Hợp đồng rõ giúp lỗi được phát hiện sớm và hành vi ít phụ thuộc driver hơn.

Mặt khác, handler tùy chỉnh chỉ nên được dùng khi có nhu cầu cụ thể. Ghi đè handler toàn cục cho một kiểu Java rất phổ biến có thể làm thay đổi nhiều cột ngoài dự kiến.

## 5. Ví dụ: enum được lưu bằng mã

Giả sử cột `status_code` lưu các mã:

| Mã trong cơ sở dữ liệu | Enum Java |
| --- | --- |
| `N` | `NEW` |
| `P` | `PAID` |
| `C` | `CANCELLED` |

Enum:

```java
package com.example.order;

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
}
```

Nếu dùng cách biểu diễn tên enum, giá trị có thể là `"PAID"`, không phải `"P"`. Nếu dùng thứ tự enum, giá trị lại là một con số phụ thuộc vị trí khai báo.

Với schema trên, cần một quy tắc mã hóa và giải mã riêng.

### Handler hai chiều

```java
package com.example.persistence.type;

import com.example.order.OrderStatus;
import java.sql.CallableStatement;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import org.apache.ibatis.type.BaseTypeHandler;
import org.apache.ibatis.type.JdbcType;

public class OrderStatusCodeTypeHandler
        extends BaseTypeHandler<OrderStatus> {

    @Override
    public void setNonNullParameter(
            PreparedStatement ps,
            int index,
            OrderStatus parameter,
            JdbcType jdbcType) throws SQLException {

        ps.setString(index, parameter.getCode());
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

    private OrderStatus decode(String code)
            throws SQLException {

        if (code == null) {
            return null;
        }

        for (OrderStatus status : OrderStatus.values()) {
            if (status.getCode().equals(code)) {
                return status;
            }
        }

        throw new SQLException(
            "Unknown order status code: " + code
        );
    }
}
```

Các lựa chọn trong ví dụ:

- Chiều ghi dùng `setString` vì cột lưu mã chuỗi.
- Chiều đọc dùng `getString` rồi giải mã.
- SQL NULL được chuyển thành Java `null`.
- Mã không được hỗ trợ gây lỗi, không tự biến thành một trạng thái hợp lệ khác.

Nếu hệ thống cần một giá trị enum như `UNKNOWN` để tương thích dữ liệu, đó phải là chính sách có chủ định. Không nên mặc định đổi dữ liệu lạ thành `NEW`, vì điều đó làm mất thông tin và có thể thay đổi nghiệp vụ.

## 6. Chọn handler rõ ràng ở tham số và kết quả

Để thấy chính xác phạm vi sử dụng, có thể chỉ định handler tại từng vị trí.

### Mapper Java

```java
public interface OrderMapper {
    int updateStatus(
        @Param("id") long id,
        @Param("status") OrderStatus status
    );

    OrderRecord findById(@Param("id") long id);
}
```

`OrderRecord` là JavaBean có `Long id` và `OrderStatus status`.

### Mapper XML

```xml
<mapper namespace="com.example.order.OrderMapper">

    <resultMap id="orderResult"
               type="com.example.order.OrderRecord">
        <id property="id" column="id"/>

        <result property="status"
                column="status_code"
                javaType="com.example.order.OrderStatus"
                jdbcType="VARCHAR"
                typeHandler="com.example.persistence.type.OrderStatusCodeTypeHandler"/>
    </resultMap>

    <update id="updateStatus">
        UPDATE orders
        SET status_code =
            #{status,jdbcType=VARCHAR,typeHandler=com.example.persistence.type.OrderStatusCodeTypeHandler}
        WHERE id = #{id}
    </update>

    <select id="findById"
            resultMap="orderResult">
        SELECT id, status_code
        FROM orders
        WHERE id = #{id}
    </select>

</mapper>
```

Với:

```java
mapper.updateStatus(100L, OrderStatus.PAID);
```

giá trị JDBC cho `status_code` là `"P"`.

Khi đọc hàng có `status_code="P"`, thuộc tính Java nhận `OrderStatus.PAID`.

### Cấu hình một chiều không tự cấu hình chiều còn lại

Chỉ khai báo handler ở:

```xml
#{status,typeHandler=...}
```

không có nghĩa mọi resultMap đọc enum đó tự động dùng cùng handler.

Tương tự, chỉ định handler trong một `<result>` không làm mọi tham số enum ở các statement khác dùng handler ấy.

Đoạn `...` ở trên chỉ minh họa vị trí cấu hình; khi sử dụng thực tế cần tên lớp handler hợp lệ.

Có thể đăng ký handler vào registry để nhiều vị trí cùng dùng theo kiểu dữ liệu, nhưng phạm vi đăng ký cần được thiết kế rõ. Chỉ định tường minh ở ví dụ giúp tránh ảnh hưởng các cột enum có hợp đồng lưu trữ khác.

## 7. MyBatis dựa vào thông tin nào để chọn handler?

Việc chọn handler phụ thuộc thông tin tại vị trí ánh xạ. Những nguồn quan trọng gồm:

| Thông tin | Vai trò |
| --- | --- |
| Kiểu Java | Kiểu tham số, thuộc tính hoặc kết quả cần tạo. |
| JDBC type | Loại JDBC được khai báo hoặc xác định khi có thông tin phù hợp. |
| Handler tường minh | Chọn một lớp handler cho vị trí cụ thể. |
| Registry trong Configuration | Cung cấp các handler đã đăng ký cho những kiểu tương ứng. |
| Metadata và giá trị runtime | Có thể tham gia xác định cách xử lý khi thông tin tĩnh chưa đủ. |

Không nên hiểu rằng MyBatis chỉ nhìn tên cột `status_code` rồi tự biết `"P"` có nghĩa là `PAID`.

Tên cột, tên thuộc tính và quy tắc mã hóa là ba loại thông tin khác nhau.

### javaType, jdbcType và typeHandler

```xml
<result property="status"
        column="status_code"
        javaType="com.example.order.OrderStatus"
        jdbcType="VARCHAR"
        typeHandler="com.example.persistence.type.OrderStatusCodeTypeHandler"/>
```

- `javaType` mô tả kiểu Java của giá trị cần ánh xạ.
- `jdbcType` cung cấp thông tin loại JDBC.
- `typeHandler` chỉ định quy tắc chuyển đổi.

Khai báo `jdbcType=VARCHAR` không tự viết một thuật toán giải mã enum. Nó cũng không sửa schema hay thêm một phép CAST vào SQL.

Nếu handler gọi `setString`, hành vi ghi vẫn theo code của handler. Không nên khai báo một JDBC type không phù hợp rồi kỳ vọng MyBatis tự sửa mọi mâu thuẫn.

## 8. Null ở chiều tham số

Khi kế thừa `BaseTypeHandler`, phương thức `setNonNullParameter` được dùng cho giá trị không `null`.

Với giá trị `null`, phần xử lý chung dùng cơ chế JDBC đặt SQL NULL. Do đó, viết logic trong `setNonNullParameter` không phải cách xử lý trường hợp tham số Java `null`.

Khai báo:

```xml
#{status,jdbcType=VARCHAR,typeHandler=com.example.persistence.type.OrderStatusCodeTypeHandler}
```

giúp có JDBC type rõ ràng khi cần bind SQL NULL.

Nếu không khai báo, cấu hình như `jdbcTypeForNull` và hành vi driver có thể ảnh hưởng cách bind. Một số driver yêu cầu thông tin kiểu phù hợp cho tham số `null`.

Cần tách ba câu hỏi:

1. Nghiệp vụ có cho phép thiếu trạng thái không?
2. Cột có cho phép SQL NULL không?
3. JDBC cần loại nào để bind giá trị NULL?

TypeHandler không tự quyết định rằng một field bắt buộc được phép thiếu. Nếu trạng thái là bắt buộc, service cần xác thực trước khi thực thi.

Cũng không nên đổi Java `null` thành chuỗi `"null"`, chuỗi rỗng hoặc mã mặc định nếu schema và nghiệp vụ chưa quy định như vậy. Những giá trị đó khác SQL NULL.

## 9. Null ở chiều kết quả

Một JDBC getter trả kiểu nguyên thủy có thể không phân biệt được giá trị mặc định với SQL NULL nếu không kiểm tra thêm.

Ví dụ đọc một cột số vào `Integer`:

```java
int value = rs.getInt(columnName);

if (rs.wasNull()) {
    return null;
}

return value;
```

`wasNull()` cần được kiểm tra cho lần đọc vừa thực hiện; nó không phải cờ chung cho toàn bộ hàng.

Ở handler enum phía trên:

```java
String code = rs.getString(columnName);
```

`getString` trả về `null` cho SQL NULL, nên helper `decode` có thể xử lý trực tiếp.

Khi viết các phương thức `getNullableResult`, handler cần tự bảo đảm phân biệt SQL NULL đúng theo getter JDBC đang dùng. Không nên mặc định lớp cơ sở sẽ tự thêm kiểm tra `wasNull()` cho mọi cách triển khai.

### Kiểu primitive trong đối tượng Java

Một thuộc tính `int` hoặc `boolean` không biểu diễn được Java `null`. Nếu cột có thể NULL, cần cân nhắc kiểu wrapper hoặc một hợp đồng khác.

Việc handler trả `null` và việc MyBatis có gọi setter với `null` hay không còn liên quan quá trình ánh xạ cùng cấu hình của nó. Handler không tự quyết định toàn bộ trạng thái cuối của JavaBean.

Vì vậy, cần kiểm chứng cả giá trị handler trả về và đối tượng Mapper thực sự tạo ra.

## 10. Handler nên nhỏ và không giữ trạng thái theo request

Một handler có thể được cấu hình và tái sử dụng cho nhiều statement, nhiều lần gọi hoặc nhiều luồng. Cách triển khai nên an toàn khi dùng chung.

Nên:

- Giữ quy tắc chuyển đổi rõ ràng và ổn định.
- Dùng biến cục bộ cho dữ liệu của lần gọi hiện tại.
- Báo lỗi có ý nghĩa khi dữ liệu không hợp lệ.
- Giữ chính sách null nhất quán giữa các phương thức đọc.
- Chỉ sử dụng JDBC resource được truyền vào theo phạm vi trách nhiệm.

Tránh:

- Giữ “giá trị vừa đọc” trong field của handler.
- Lưu tenant hoặc người dùng hiện tại trong một field có thể thay đổi.
- Gọi thêm Mapper, dịch vụ ngoài hoặc một truy vấn khác.
- Commit hoặc rollback giao dịch.
- Đóng ResultSet, PreparedStatement hay Connection do MyBatis quản lý.
- Dùng tiện ích định dạng có trạng thái dùng chung mà không xử lý an toàn luồng.

Handler là bộ chuyển đổi giá trị, không phải service và không phải bộ điều phối tài nguyên.

## 11. Các giới hạn của TypeHandler

### Không thay thế ánh xạ quan hệ

Một thuộc tính `Customer customer` lấy từ nhiều cột JOIN thường cần resultMap hoặc constructor mapping phù hợp. TypeHandler không phải cơ chế chung để gom tùy ý nhiều cột và nhiều hàng thành một đồ thị đối tượng.

Một đối tượng được mã hóa trọn trong một cột JSON là trường hợp khác: handler có thể xử lý biểu diễn của chính một giá trị cột đó.

### Không tự thay đổi SQL

Handler không quyết định thêm WHERE, JOIN hoặc ORDER BY. Nó nhận vị trí JDBC cần ghi hoặc vị trí cột cần đọc.

Nếu câu SQL trỏ tới cột sai, handler không nên cố truy vấn thêm để sửa ngữ cảnh.

### Không chạy ở mọi lần truy cập thuộc tính

Sau khi kết quả đã được ánh xạ, gọi getter trên đối tượng Java không có nghĩa handler lại chuyển đổi giá trị.

Nếu kết quả được phục vụ từ cache, đường đi cũng có thể không đọc lại ResultSet. Không đặt tác dụng phụ nghiệp vụ vào handler rồi kỳ vọng nó chạy mỗi lần ứng dụng “đọc” một đối tượng.

### Không thay thế serializer HTTP

Quy tắc chuyển enum thành JSON cho API là một ranh giới khác. Handler lưu enum bằng mã `"P"` không tự quy định HTTP response phải dùng cùng mã đó.

Có thể cần những hợp đồng khác nhau cho lưu trữ và giao tiếp API, miễn là chúng được thiết kế rõ.

## 12. Kiểm chứng cả ghi và đọc

Một kiểm thử round trip thường làm:

```text
Java PAID -> ghi -> đọc -> Java PAID
```

Nó hữu ích nhưng chưa đủ. Nếu cả chiều ghi và đọc cùng áp dụng một quy tắc sai, kiểm thử vẫn có thể đi hết vòng mà không phát hiện hợp đồng lưu trữ bị lệch.

Nên kiểm chứng độc lập:

| Tình huống | Điều cần xác nhận |
| --- | --- |
| Ghi `PAID` | Cột thực tế chứa `P`, không phải `PAID` hoặc ordinal. |
| Dữ liệu có sẵn là `C` | Đọc thành `CANCELLED`. |
| SQL NULL được cho phép | Đọc thành `null`, ghi bằng SQL NULL. |
| Mã không được hỗ trợ | Có lỗi hoặc giá trị dự phòng theo chính sách rõ ràng. |
| Đọc theo các đường JDBC khác nhau | Các phương thức của handler tuân thủ cùng quy tắc. |
| Cột khác có hợp đồng khác | Không bị một đăng ký handler quá rộng làm thay đổi. |
| Điều kiện SELECT dùng enum | Giá trị lọc cũng được mã hóa đúng, không chỉ UPDATE. |

Có thể kiểm tra giá trị cột bằng một truy vấn JDBC thông thường không dùng chính handler đang được kiểm chứng, và chuẩn bị dữ liệu đầu vào trực tiếp bằng mã đã biết.

Kiểm thử với cơ sở dữ liệu cùng driver thực tế còn giúp phát hiện khác biệt về NULL, kiểu cột, giới hạn chuỗi hoặc hỗ trợ kiểu JDBC.

Khi kiểm chứng chiều đọc, bảo đảm tình huống thực sự đọc từ cơ sở dữ liệu nếu mục tiêu là kiểm tra chuyển đổi ResultSet, thay vì vô tình nhận kết quả đã có trong cache.

## 13. Chẩn đoán lỗi tại đúng ranh giới

| Triệu chứng | Hướng kiểm tra |
| --- | --- |
| Lỗi trước khi SQL thực thi khi gán tham số | Handler chiều ghi, JDBC type, giá trị null và setter JDBC. |
| SQL chạy nhưng ánh xạ kết quả lỗi | Handler chiều đọc, nhãn cột và dữ liệu thực tế. |
| Enum code được ghi đúng nhưng đọc thất bại | Chiều đọc chưa dùng cùng handler hoặc mã không được hỗ trợ. |
| Giá trị NULL thành 0 hoặc false ngoài ý muốn | Getter nguyên thủy, wasNull và kiểu thuộc tính Java. |
| Handler viết đúng nhưng không được dùng | Cấu hình tại mapping hoặc phạm vi đăng ký registry. |
| Thay handler làm nhiều cột đổi hành vi | Đăng ký quá rộng cho cùng Java type. |
| Một truy vấn đọc đúng, truy vấn khác sai | Hai statement có metadata hoặc mapping khác nhau. |
| Lỗi chỉ xuất hiện với driver thực tế | Cách bind NULL, JDBC type hoặc phương thức JDBC không phù hợp. |

MyBatis có thể bọc lỗi JDBC hoặc lỗi chuyển đổi bằng exception ở tầng ánh xạ. Khi chẩn đoán, cần xem statement, tên tham số hoặc cột và nguyên nhân gốc, thay vì chỉ nhìn thông báo ngoài cùng.

TypeHandler giữ cho một giá trị có cùng ý nghĩa khi đi qua ranh giới Java và JDBC. Chọn đúng handler ở cả tham số lẫn kết quả, xử lý null có chủ định và kiểm chứng biểu diễn lưu trữ giúp ứng dụng MyBatis chủ động viết SQL mà vẫn giữ được dữ liệu nhất quán.
