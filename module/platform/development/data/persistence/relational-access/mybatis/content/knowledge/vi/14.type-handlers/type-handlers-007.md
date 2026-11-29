# Thiết kế TypeHandler cho enum có mã nghiệp vụ

Một enum trong Java có thể được lưu bằng tên hằng, thứ tự khai báo hoặc một mã riêng. Với dữ liệu nghiệp vụ, mã riêng thường là một phần hợp đồng lưu trữ: `"N10"` biểu diễn đơn mới, `"P20"` biểu diễn đã thanh toán và `"C90"` biểu diễn đã hủy.

MyBatis không tự suy luận mối quan hệ giữa mã đó và enum. Cần một TypeHandler quy định cả hai chiều: enum thành giá trị JDBC khi ghi tham số và giá trị cột thành enum khi đọc kết quả.

Trong chương **TypeHandler** của module **MYBATIS**, bài này tập trung vào thiết kế một phép chuyển đổi rõ ràng, có chính sách null và dữ liệu lạ, đồng thời giữ phạm vi áp dụng nhất quán giữa các Mapper.

## 1. Phân biệt tên, ordinal và mã nghiệp vụ

Giả sử enum có:

```java
NEW
PAID
CANCELLED
```

Ba cách biểu diễn là:

| Cách lưu | Ví dụ cho PAID | Đặc điểm |
| --- | --- | --- |
| Tên enum | `PAID` | Gắn dữ liệu với tên hằng Java. |
| Ordinal | `1` | Gắn dữ liệu với vị trí khai báo bắt đầu từ 0. |
| Mã nghiệp vụ | `P20` | Gắn dữ liệu với một giá trị được quy định riêng. |

Nếu lưu ordinal, chèn hoặc sắp lại các hằng có thể làm dữ liệu cũ mang nghĩa khác.

Nếu lưu tên, đổi tên hằng có thể đòi hỏi xử lý tương thích dữ liệu.

Mã riêng giúp tách hợp đồng lưu trữ khỏi tên và vị trí của hằng. Điều đó chỉ có giá trị khi mã được quản lý ổn định: không đổi mã hoặc tái sử dụng mã cũ cho một ý nghĩa mới một cách tùy tiện.

Tên hiển thị cho người dùng cũng nên tách riêng. Nhãn có thể được dịch hoặc đổi cách diễn đạt mà không làm thay đổi mã lưu trữ.

## 2. Xác định hợp đồng trước khi viết handler

Ví dụ dùng bảng mã:

| Enum Java | Mã VARCHAR |
| --- | --- |
| `NEW` | `N10` |
| `PAID` | `P20` |
| `CANCELLED` | `C90` |

Những quyết định cần rõ:

- Mỗi mã thuộc đúng một hằng enum.
- Mã phân biệt hoa thường hay không?
- Khoảng trắng có được phép không?
- SQL NULL có nghĩa gì?
- Mã không được hỗ trợ phải gây lỗi hay trở thành giá trị dự phòng?
- Khi ghi, có chỉ một mã chuẩn cho mỗi hằng không?
- Tất cả cột dùng kiểu enum này có cùng hợp đồng không?

Trong bài, chọn chính sách:

```text
Mã chuẩn: N10, P20, C90
So sánh chính xác chuỗi
Không tự trim hoặc đổi hoa thường
SQL NULL <-> Java null ở lớp chuyển đổi
Mã không được hỗ trợ -> lỗi
```

Việc cột có cho phép NULL hay không được xác định riêng ở schema và nghiệp vụ. Handler có thể định nghĩa cách chuyển null dù một cột cụ thể là NOT NULL.

## 3. Thiết kế enum với phép tra cứu ngược

Enum giữ mã trong field bất biến và có bảng tra cứu từ mã về hằng.

```java
package com.example.order;

import java.util.Collections;
import java.util.HashMap;
import java.util.Map;

public enum OrderStatus {
    NEW("N10"),
    PAID("P20"),
    CANCELLED("C90");

    private final String code;

    private static final Map<String, OrderStatus> BY_CODE;

    static {
        Map<String, OrderStatus> valuesByCode = new HashMap<>();

        for (OrderStatus status : values()) {
            if (status.code == null || status.code.isEmpty()) {
                throw new IllegalStateException(
                    "OrderStatus code must not be empty"
                );
            }

            OrderStatus previous =
                valuesByCode.put(status.code, status);

            if (previous != null) {
                throw new IllegalStateException(
                    "Duplicate OrderStatus code: " + status.code
                );
            }
        }

        BY_CODE = Collections.unmodifiableMap(valuesByCode);
    }

    OrderStatus(String code) {
        this.code = code;
    }

    public String getCode() {
        return code;
    }

    public static OrderStatus fromCode(String code) {
        if (code == null) {
            return null;
        }

        OrderStatus status = BY_CODE.get(code);

        if (status == null) {
            throw new IllegalArgumentException(
                "Unknown OrderStatus code: " + code
            );
        }

        return status;
    }
}
```

### Vì sao kiểm tra mã trùng?

Nếu hai hằng cùng có mã `"P20"`, chiều ghi có thể hoạt động nhưng chiều đọc không có cách xác định duy nhất hằng nào được lưu.

Bảng tra cứu không nên âm thầm giữ phần tử cuối. Ví dụ trên báo lỗi khi enum được khởi tạo, giúp phát hiện một khai báo không hợp lệ.

### Vì sao không dùng toString?

`toString()` thường phục vụ biểu diễn đọc được hoặc được tùy chỉnh để log. Nếu dùng nó làm mã lưu trữ, một thay đổi trình bày có thể trở thành thay đổi dữ liệu.

Phương thức riêng như `getCode()` thể hiện rõ đây là giá trị của hợp đồng lưu trữ.

### Vì sao không tự chuẩn hóa mọi đầu vào?

Tự gọi `trim()` hoặc đổi hoa thường có thể che dữ liệu không tuân thủ hợp đồng. Nó cũng có thể gộp những mã vốn phải được phân biệt.

Nếu schema cũ dùng CHAR có padding hoặc hệ thống quy định mã không phân biệt hoa thường, hãy thiết kế chuẩn hóa như một chính sách rõ ràng và kiểm chứng trên driver thực tế. Không thêm nó chỉ để một dữ liệu lạ “đọc được”.

## 4. Viết handler hai chiều

Với cột VARCHAR, handler dùng `setString` khi ghi và `getString` khi đọc.

```java
package com.example.persistence.type;

import com.example.order.OrderStatus;
import java.sql.CallableStatement;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import org.apache.ibatis.type.BaseTypeHandler;
import org.apache.ibatis.type.JdbcType;

public final class OrderStatusCodeTypeHandler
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

        try {
            return OrderStatus.fromCode(code);
        } catch (IllegalArgumentException ex) {
            throw new SQLException(
                "Cannot decode OrderStatus from database code: "
                    + code,
                ex
            );
        }
    }
}
```

Ba phương thức đọc cùng dùng một helper để tránh khác biệt chính sách giữa đọc theo nhãn cột, chỉ số cột và tham số OUT.

Lỗi mã không hợp lệ được đưa về lỗi đọc dữ liệu có nguyên nhân gốc. MyBatis có thể tiếp tục bọc nó trong exception của tầng ánh xạ, nhưng thông tin chuyển đổi vẫn được giữ lại.

Handler không có field thay đổi theo lần gọi. Bảng tra cứu trong enum là bất biến. Thiết kế này phù hợp với việc handler được dùng lại cho nhiều statement và nhiều luồng.

## 5. Null trong BaseTypeHandler

`setNonNullParameter` chỉ xử lý tham số không null.

Khi tham số là Java `null`, `BaseTypeHandler` xử lý việc đặt SQL NULL thông qua JDBC. Vì vậy, một nhánh kiểm tra null bên trong `setNonNullParameter` không phải nơi quyết định chính sách null cho mọi trường hợp.

Khi dùng:

```xml
#{status,jdbcType=VARCHAR,typeHandler=com.example.persistence.type.OrderStatusCodeTypeHandler}
```

JDBC type được nêu rõ, hữu ích khi cần bind SQL NULL.

Ở chiều đọc, `getString` trả `null` cho SQL NULL, rồi `fromCode(null)` trả Java `null`.

Điều đó không có nghĩa ứng dụng phải cho phép thiếu trạng thái. Nếu trạng thái bắt buộc:

- Service từ chối đầu vào thiếu.
- Schema có thể khai báo NOT NULL.
- Handler vẫn giữ hợp đồng chuyển đổi null rõ ràng.

Không nên đổi SQL NULL thành `NEW` chỉ để đối tượng luôn có enum. Việc đó biến dữ liệu vắng thành một trạng thái nghiệp vụ có nghĩa.

## 6. Áp dụng tường minh ở cả tham số và kết quả

Giả sử bảng có cột:

```sql
status_code VARCHAR(3) NOT NULL
```

và có thể có ràng buộc phù hợp:

```sql
CHECK (status_code IN ('N10', 'P20', 'C90'))
```

Cú pháp cùng cách thực thi ràng buộc cần theo cơ sở dữ liệu thực tế. Quy tắc collation và so sánh chuỗi cũng cần phù hợp với hợp đồng mã của ứng dụng.

### Mapper Java

```java
public interface OrderMapper {
    int insert(
        @Param("id") long id,
        @Param("status") OrderStatus status
    );

    OrderRecord findById(@Param("id") long id);

    List<OrderRecord> findByStatus(
        @Param("status") OrderStatus status
    );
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

    <insert id="insert">
        INSERT INTO orders (id, status_code)
        VALUES (
            #{id},
            #{status,jdbcType=VARCHAR,typeHandler=com.example.persistence.type.OrderStatusCodeTypeHandler}
        )
    </insert>

    <select id="findById"
            resultMap="orderResult">
        SELECT id, status_code
        FROM orders
        WHERE id = #{id}
    </select>

    <select id="findByStatus"
            resultMap="orderResult">
        SELECT id, status_code
        FROM orders
        WHERE status_code =
            #{status,jdbcType=VARCHAR,typeHandler=com.example.persistence.type.OrderStatusCodeTypeHandler}
        ORDER BY id
    </select>

</mapper>
```

Lưu ý handler được dùng cả trong điều kiện SELECT. Nếu chỉ cấu hình khi INSERT, truy vấn theo `PAID` có thể không bind `"P20"` như schema yêu cầu.

### Một chiều không tự cấu hình chiều khác

Chỉ định handler trong `<result>` không tự thay đổi mọi `#{status}` của ứng dụng.

Tương tự, chỉ định handler trong một placeholder không tự làm các resultMap khác đọc mã bằng cùng quy tắc.

Nếu chọn cấu hình tường minh, cần kiểm tra mọi đường ghi, điều kiện tìm kiếm và đường đọc có liên quan.

## 7. Đăng ký vào registry khi hợp đồng thật sự thống nhất

Khi toàn bộ giá trị `OrderStatus` trong một Configuration dùng cùng biểu diễn, có thể đăng ký handler để giảm lặp cấu hình.

Một cách là cung cấp metadata trên lớp handler:

```java
@MappedTypes(OrderStatus.class)
@MappedJdbcTypes(
    value = JdbcType.VARCHAR,
    includeNullJdbcType = true
)
public final class OrderStatusCodeTypeHandler
        extends BaseTypeHandler<OrderStatus> {
    // Giữ các phương thức chuyển đổi như đã trình bày.
}
```

Các annotation thuộc package `org.apache.ibatis.type`.

Sau đó đăng ký qua cơ chế của dự án, ví dụ quét package handler trong cấu hình MyBatis:

```xml
<typeHandlers>
    <package name="com.example.persistence.type"/>
</typeHandlers>
```

Annotation không tự làm lớp xuất hiện trong registry nếu ứng dụng chưa đăng ký hoặc quét nó.

`includeNullJdbcType=true` giúp metadata đăng ký bao phủ cả trường hợp lựa chọn handler không có JDBC type tường minh phù hợp trong ngữ cảnh ánh xạ. Vẫn cần kiểm tra lựa chọn thực tế ở các statement của ứng dụng.

### Khoanh phạm vi đăng ký

Không đăng ký một handler mã nghiệp vụ riêng cho mọi String hoặc mọi Enum chỉ để giảm cấu hình. Nó có thể làm những cột không liên quan bị chuyển đổi sai.

Nếu một cột lưu `OrderStatus` bằng `N10/P20/C90`, còn một cột khác lưu tên enum, cần:

- Chỉ định handler tường minh theo cột, hoặc
- Tách mô hình kiểu nếu chúng đại diện những hợp đồng khác nhau.

Một lớp enum giống nhau ở Java không tự chứng minh mọi cột sử dụng cùng biểu diễn lưu trữ.

## 8. Xử lý mã không được hỗ trợ

Giả sử cơ sở dữ liệu có:

```text
X99
```

Có ba nhóm chính sách thường gặp.

### Báo lỗi

Handler ở bài này chọn báo lỗi. Phù hợp khi mã không hợp lệ cho thấy dữ liệu hỏng hoặc phiên bản ứng dụng không hiểu một trạng thái cần xử lý chính xác.

Điểm mạnh là không che lỗi. Đổi lại, một hàng có mã lạ có thể làm cả truy vấn không hoàn tất.

### Trả một hằng UNKNOWN

Một số màn hình đọc có thể cần tiếp tục hiển thị dữ liệu với trạng thái không nhận biết.

Tuy nhiên, enum `UNKNOWN` tự nó không giữ được mã gốc `X99`. Nếu đối tượng sau đó được ghi lại, mã lạ có thể bị thay bằng mã của UNKNOWN.

Không dùng chính sách đó mà bỏ qua nhu cầu bảo toàn dữ liệu hoặc kiểm soát quyền thực hiện nghiệp vụ.

### Giữ mã thô cùng giá trị đã biết

Nếu phải tương thích với mã tương lai và không được mất mã gốc, một value object chứa mã thô cùng trạng thái nhận biết có thể phù hợp hơn một enum thuần.

Đó là thay đổi mô hình dữ liệu cần được thiết kế ở tầng ứng dụng, không phải một nhánh mặc định nhỏ trong handler.

Dù chọn cách nào, không tự đổi mã lạ thành một trạng thái thông thường như NEW hoặc PAID.

## 9. Khi bổ sung hoặc thay đổi mã

Thêm hằng enum mới có thể ảnh hưởng:

- Dữ liệu lưu trong bảng.
- Ràng buộc CHECK hoặc bảng tham chiếu.
- Các phiên bản ứng dụng cùng truy cập dữ liệu.
- Tác vụ nền và báo cáo.
- API hoặc sự kiện có hợp đồng liên quan.

Nếu phiên bản mới bắt đầu ghi mã mới trước khi phiên bản cũ có thể đọc, phiên bản cũ có thể lỗi.

Một quá trình tương thích cần xem xét thứ tự:

1. Cho phép các thành phần đọc hiểu dữ liệu mới khi cần.
2. Chuẩn bị schema hoặc ràng buộc tương ứng.
3. Cho phép đường ghi phát sinh mã mới.
4. Theo dõi và xử lý những thành phần còn dùng hợp đồng cũ.

Thứ tự cụ thể phụ thuộc cách triển khai, nhưng không nên coi thêm một hằng là thay đổi chỉ nằm trong Java.

### Chấp nhận mã cũ nhưng ghi mã chuẩn

Trong một đợt chuyển đổi, có thể cần đọc cả mã cũ và mã mới về cùng enum, trong khi chiều ghi luôn dùng mã chuẩn.

Đó là một ánh xạ nhiều-một có chủ định, khác với việc hai hằng dùng trùng một mã. Nên khai báo alias chuyển đổi rõ ràng và có kế hoạch xử lý dữ liệu cũ.

Không tái sử dụng mã đã bỏ cho một ý nghĩa khác nếu dữ liệu lịch sử vẫn còn mang mã đó.

## 10. Mã số cần chính sách JDBC khác

Nếu mã nghiệp vụ là số nguyên, có thể dùng:

```java
ps.setInt(index, parameter.getCode());
```

và đọc bằng getter phù hợp.

Khi dùng `getInt`, phải phân biệt SQL NULL với số 0:

```java
int code = rs.getInt(columnName);

if (rs.wasNull()) {
    return null;
}

return decode(code);
```

Không bỏ qua `wasNull()` rồi coi 0 là mã của dữ liệu vắng.

Cũng cần xác định mã thực sự là số hay là định danh dạng chuỗi. Mã `"010"` có thể cần giữ số 0 đầu. Đổi nó thành số 10 làm mất biểu diễn có ý nghĩa.

Chọn kiểu Java, JDBC và cột theo hợp đồng mã, không chỉ theo việc các ký tự hiện tại đều là chữ số.

## 11. Handler không xác thực chuyển trạng thái nghiệp vụ

Handler chỉ biết:

```text
PAID <-> P20
```

Nó không tự biết một đơn CANCELLED có được phép chuyển sang PAID hay không, người dùng có quyền sửa không hoặc version của hàng còn hợp lệ không.

Những quy tắc đó thuộc service và SQL có điều kiện phù hợp.

Không thêm truy vấn hoặc gọi service trong handler để kiểm tra chuyển trạng thái. Việc đó làm bước bind hoặc đọc cột phát sinh I/O ngoài dự kiến và gây phụ thuộc khó kiểm soát.

Handler cũng không commit, rollback hoặc đóng các JDBC resource được MyBatis truyền vào.

## 12. Cân nhắc handler riêng và handler tổng quát

Khi nhiều enum có mã, có thể muốn viết một handler tổng quát. Ý tưởng này cần xử lý những khác biệt thật sự:

- Enum nào đang được chuyển đổi?
- Kiểu mã là String hay số?
- Phương thức lấy mã và tra cứu ngược là gì?
- Chính sách null và mã lạ có giống nhau không?
- Registry cung cấp thông tin kiểu cụ thể ra sao?

Một handler không có thông tin về enum đích không thể chỉ dựa vào mã `"A"` để biết phải tạo hằng nào của enum nào.

Có thể dùng một interface chung cùng một lớp cơ sở được thiết kế rõ, hoặc những handler mỏng riêng cho từng enum. Không cần tổng quát hóa trước khi các hợp đồng thực sự thống nhất.

Handler riêng như `OrderStatusCodeTypeHandler` có lợi thế là phạm vi và metadata rõ, dễ kiểm tra và không phải suy đoán kiểu đích từ một giá trị Object.

## 13. Kiểm chứng hợp đồng hai chiều

Những kiểm chứng nền tảng:

| Trường hợp | Kỳ vọng |
| --- | --- |
| Ghi từng hằng enum | Đúng mã chuẩn tương ứng. |
| Đọc từng mã chuẩn | Đúng hằng enum. |
| Mã không được hỗ trợ | Chính sách lỗi hoặc dự phòng đã chọn. |
| SQL NULL | Không biến thành mã mặc định ngoài chủ định. |
| Mã trùng trong khai báo | Bị phát hiện khi enum được khởi tạo. |
| Chuỗi rỗng, khác hoa thường, có khoảng trắng | Được xử lý đúng hợp đồng. |
| SELECT theo trạng thái | Tham số lọc dùng cùng quy tắc mã hóa. |
| Mapping khác có cùng enum | Không bị chọn nhầm handler. |

Đừng chỉ kiểm tra round trip:

```text
PAID -> ghi -> đọc -> PAID
```

Nếu cả chiều ghi và đọc cùng dùng một mã sai, round trip vẫn có thể thành công.

Cần kiểm chứng độc lập:

1. Ghi PAID rồi đọc cột trực tiếp bằng JDBC để xác nhận có `P20`.
2. Chuẩn bị hàng có mã `C90` rồi đọc qua Mapper để xác nhận CANCELLED.
3. Chuẩn bị mã lạ để xác nhận chính sách lỗi.
4. Kiểm tra bind SQL NULL ở lớp chuyển đổi và ràng buộc NOT NULL của cột theo đúng phạm vi.

Các phương thức đọc theo tên cột, chỉ số cột và CallableStatement cần dùng cùng quy tắc. Nếu ứng dụng có thủ tục với tham số OUT, kiểm thử tích hợp nên bao phủ đường đó.

Khi mục tiêu là kiểm tra đọc từ ResultSet, cần bảo đảm kết quả không chỉ được lấy từ cache.

## 14. Chẩn đoán lỗi lựa chọn và chuyển đổi

| Triệu chứng | Nguyên nhân cần kiểm tra |
| --- | --- |
| Ghi ra PAID thay vì P20 | Tham số chưa dùng handler mã nghiệp vụ. |
| Ghi ra số ordinal | Đang chọn handler theo thứ tự enum. |
| Đọc lỗi với P20 | Đường đọc dùng quy tắc tên enum hoặc chưa đăng ký handler. |
| Insert đúng nhưng SELECT theo status không có kết quả | Tham số WHERE chưa được mã hóa cùng cách. |
| SQL NULL thành trạng thái khác | Chính sách null hoặc getter kiểu nguyên thủy sai. |
| Chỉ một resultMap đọc đúng | Cấu hình handler giữa các mapping không nhất quán. |
| Dữ liệu mã mới làm phiên bản cũ lỗi | Chưa thiết kế tương thích triển khai. |
| Handler đúng nhưng không được dùng | Kiểm tra registry, JDBC type và cấu hình tại vị trí ánh xạ. |

Một TypeHandler cho enum có mã nghiệp vụ cần thể hiện một hợp đồng lưu trữ ổn định: mã duy nhất, chiều ghi rõ, chiều đọc rõ và dữ liệu ngoài hợp đồng có cách xử lý chủ định.

Khi enum, schema, metadata MyBatis và các Mapper cùng tuân thủ hợp đồng đó, ứng dụng có thể thay đổi tổ chức code mà vẫn giữ nguyên ý nghĩa dữ liệu đã lưu.
