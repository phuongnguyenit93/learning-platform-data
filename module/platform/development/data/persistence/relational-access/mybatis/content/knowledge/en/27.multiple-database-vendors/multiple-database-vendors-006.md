# Khác biệt kiểu boolean, ngày giờ và số chính xác

Cùng một thuộc tính Java không bảo đảm có cùng biểu diễn và ngữ nghĩa trên mọi hệ quản trị. Boolean có thể được lưu bằng kiểu logic, bit, số hoặc ký tự; một cột mang tên `DATE` có thể có khả năng chứa thời gian khác nhau; kiểu số chính xác có thể khác giới hạn precision, scale và cách xử lý giá trị vượt phạm vi.

Với MyBatis, cần thiết kế từ ý nghĩa nghiệp vụ đến kiểu Java, kiểu SQL và hành vi JDBC/TypeHandler. Chỉ làm cho câu INSERT chạy được chưa đủ: phải kiểm tra giá trị đọc lại có giữ đúng null, thời điểm, độ chính xác và quy tắc so sánh hay không.

## 1. Bốn lớp phải có cùng hợp đồng

```mermaid
flowchart LR
    D[Ý nghĩa dữ liệu nghiệp vụ] --> J[Kiểu Java]
    J --> H[MyBatis TypeHandler và JDBC]
    H --> S[Kiểu SQL và constraint]
    S --> R[Đọc lại và đối chiếu ngữ nghĩa]
```

Ví dụ một trường `enabled` cần trả lời:

- Chỉ có true/false hay còn trạng thái chưa biết?
- Cột DB dùng boolean, số 0/1 hay ký tự Y/N?
- Giá trị null được giữ hay bị chuyển thành false?
- Nếu dữ liệu lưu 2 hoặc một ký tự khác thì xử lý thế nào?

Một trường thời gian cần trả lời nó là ngày trên lịch, giờ địa phương hay một thời điểm tuyệt đối. Một trường số cần xác định số chữ số, số lẻ và quy tắc làm tròn. Những quyết định đó không nên bị giao ngầm cho driver.

## 2. Boolean không có một biểu diễn SQL chung cho mọi schema

| Hệ quản trị hoặc kiểu schema | Biểu diễn thường gặp cần kiểm tra |
|---|---|
| PostgreSQL | Kiểu `boolean` |
| MySQL | Khai báo boolean có quan hệ với kiểu số nhỏ; metadata và cách Java nhìn giá trị còn phụ thuộc driver/cấu hình |
| SQL Server | Kiểu `bit` |
| Oracle và schema tương thích nhiều phiên bản | Có thể dùng số 0/1 hoặc ký tự; khả năng kiểu boolean SQL còn phụ thuộc phiên bản được hỗ trợ |
| Schema cũ hoặc đa vendor | `NUMBER(1)`, `SMALLINT`, `CHAR(1)` với quy ước riêng |

Không quyết định chỉ dựa trên tên `BOOLEAN` trong một file migration của vendor khác. Cần xem kiểu thực tế, constraint và metadata mà JDBC trả về.

Một schema lưu bằng số nên có quy tắc dữ liệu rõ ràng, chẳng hạn chỉ 0 và 1, có hoặc không cho null. Nếu không có constraint, các giá trị khác có thể xuất hiện và được driver chuyển đổi theo cách ứng dụng không mong muốn.

## 3. Boolean nguyên thủy và Boolean nullable

Java có hai lựa chọn khác nhau:

```java
private boolean enabled;
```

```java
private Boolean enabled;
```

Nếu cột cho phép null có ý nghĩa “chưa biết” hoặc “chưa được cung cấp”, dùng `boolean` làm mất khả năng biểu đạt trạng thái đó. Cũng không nên để một phép đọc JDBC biến null thành false mà không kiểm tra.

Các phương thức JDBC như `getBoolean()` hoặc `getInt()` cần kết hợp `wasNull()` khi phải phân biệt null với giá trị mặc định. Một TypeHandler tùy chỉnh bỏ qua bước này có thể làm dữ liệu ba trạng thái thành hai trạng thái.

Nếu nghiệp vụ chỉ có hai trạng thái, có thể thiết kế `NOT NULL` và giá trị mặc định phù hợp ở schema, thay vì để null tồn tại rồi âm thầm đổi sang false trong mọi tầng.

## 4. TypeHandler cho boolean lưu bằng số 0/1

Ví dụ dưới đây chỉ dành cho các cột số được quy ước 0/1. Nó không phải handler chung để thay thế mọi Boolean trên mọi vendor.

```java
package com.example.types;

import java.sql.CallableStatement;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import org.apache.ibatis.type.BaseTypeHandler;
import org.apache.ibatis.type.JdbcType;

public class NumericBooleanTypeHandler extends BaseTypeHandler<Boolean> {
    @Override
    public void setNonNullParameter(PreparedStatement ps, int index,
                                   Boolean value, JdbcType jdbcType)
            throws SQLException {
        ps.setInt(index, value ? 1 : 0);
    }

    @Override
    public Boolean getNullableResult(ResultSet rs, String column)
            throws SQLException {
        int value = rs.getInt(column);
        return decode(value, rs.wasNull());
    }

    @Override
    public Boolean getNullableResult(ResultSet rs, int column)
            throws SQLException {
        int value = rs.getInt(column);
        return decode(value, rs.wasNull());
    }

    @Override
    public Boolean getNullableResult(CallableStatement cs, int column)
            throws SQLException {
        int value = cs.getInt(column);
        return decode(value, cs.wasNull());
    }

    private Boolean decode(int value, boolean wasNull) throws SQLException {
        if (wasNull) {
            return null;
        }
        if (value == 0) {
            return false;
        }
        if (value == 1) {
            return true;
        }
        throw new SQLException("Giá trị boolean dạng số không hợp lệ: " + value);
    }
}
```

Dùng tường minh trong mapper dành cho schema số:

```xml
<resultMap id="numericFlagMap" type="com.example.model.FlagRow">
    <result property="enabled"
            column="enabled"
            jdbcType="NUMERIC"
            typeHandler="com.example.types.NumericBooleanTypeHandler"/>
</resultMap>
```

Khi ghi:

```xml
UPDATE feature_flag
SET enabled = #{enabled,
                javaType=java.lang.Boolean,
                jdbcType=NUMERIC,
                typeHandler=com.example.types.NumericBooleanTypeHandler}
WHERE id = #{id}
```

`jdbcType` phải khớp schema/driver mục tiêu, nhất là khi bind null. Với một cột INTEGER hoặc một kiểu khác, cần dùng khai báo tương ứng đã kiểm chứng.

Không đăng ký handler số cho mọi `Boolean` toàn cục nếu một factory còn có cột boolean native hoặc cột Y/N. Việc thu hẹp theo mapping/schema giúp tránh đổi hành vi ngoài ý muốn.

## 5. Boolean trong SQL cũng khác giữa các vendor

SQL dạng:

```sql
WHERE enabled = TRUE
```

không tự tương đương với mọi schema lưu `enabled` bằng 1 hoặc `'Y'`.

Có thể dùng tham số Boolean và một mapping phù hợp để driver bind giá trị, nhưng cú pháp SQL và kiểu cột vẫn phải tương thích. Với khác biệt lớn, tách statement hoặc nhánh dialect rõ ràng, không thay mọi literal bằng chuỗi nội suy từ request.

Giữ cùng ý nghĩa cho giá trị mặc định, null và điều kiện lọc. Ví dụ “không bật” có bao gồm null không là một quyết định nghiệp vụ; `enabled = false` và `enabled IS NULL OR enabled = false` không có cùng tập kết quả.

## 6. Ngày trên lịch, giờ địa phương và thời điểm tuyệt đối

| Ý nghĩa nghiệp vụ | Kiểu Java thường phù hợp | Điều không nên tự giả định |
|---|---|---|
| Ngày sinh, ngày hiệu lực | `LocalDate` | Không tự thêm giờ/múi giờ chỉ để lưu như timestamp |
| Giờ trong ngày | `LocalTime` | Kiểu SQL cùng tên luôn có đúng semantics giờ trong ngày |
| Ngày giờ địa phương chưa gắn múi giờ | `LocalDateTime` | Không thể tự suy ra một thời điểm tuyệt đối duy nhất |
| Thời điểm một sự kiện đã xảy ra | `Instant`, hoặc mapping offset phù hợp | Không dựa vào timezone mặc định của máy để khôi phục ý nghĩa |
| Ngày giờ kèm offset | `OffsetDateTime` | Offset không phải tên vùng múi giờ với quy tắc lịch sử/DST |
| Lịch hẹn tương lai theo vùng | Dữ liệu địa phương cùng `ZoneId` theo hợp đồng | Chỉ một offset hiện tại không lưu đầy đủ quy tắc vùng |

Chọn kiểu trước khi chọn TypeHandler. Một handler không thể phục hồi thông tin timezone đã bị loại bỏ khỏi schema.

## 7. Tên DATE và TIMESTAMP cần đọc theo từng DB

Một số khác biệt quan trọng:

- `DATE` trong nhiều hệ quản trị biểu đạt ngày không có giờ; `DATE` của Oracle còn có thể chứa thành phần thời gian đến giây.
- `TIMESTAMP` không timezone và các kiểu datetime địa phương không tự biểu đạt một instant.
- Các kiểu timestamp có timezone/offset không nhất thiết lưu nguyên tên vùng hoặc offset ban đầu.
- MySQL có khác biệt semantics giữa các kiểu datetime/timestamp và tương tác với timezone của phiên kết nối.
- SQL Server có các kiểu ngày giờ khác nhau về precision và khả năng giữ offset.
- Oracle có các biến thể timestamp với timezone hoặc local timezone cần hiểu đúng cơ chế chuyển đổi.

Ví dụ, PostgreSQL `timestamp with time zone` biểu đạt một thời điểm; không nên dùng nó như nơi lưu nguyên nhãn vùng hoặc offset mà người dùng đã nhập. Nếu thông tin đó có ý nghĩa nghiệp vụ riêng, hãy lưu riêng.

Không chọn kiểu Java chỉ bằng cách nhìn tên kiểu SQL giống một từ tiếng Anh quen thuộc. Cần xem semantics của chính DB và cách driver chuyển giá trị.

## 8. Đặt quy tắc timezone tại ranh giới rõ ràng

Một hợp đồng có thể là:

```text
Thời điểm sự kiện được lưu và so sánh như instant
Dữ liệu hiển thị được chuyển theo timezone của người dùng
Nếu cần tên vùng gốc, lưu riêng ZoneId
```

Khi đó, các tầng phải thống nhất:

- Kiểu cột và mapping JDBC có giữ được instant không?
- Session timezone của DB ảnh hưởng đọc/ghi/hiển thị thế nào?
- JDK hoặc container có timezone mặc định khác môi trường phát triển không?
- Giá trị đầu vào có offset hay chỉ có ngày giờ địa phương?

Không dùng `ZoneId.systemDefault()` trong một chuyển đổi quan trọng mà không muốn kết quả phụ thuộc máy chạy. Một `LocalDateTime` cần một vùng hoặc offset theo hợp đồng để trở thành instant, và ở vùng có DST có thể gặp giờ không tồn tại hoặc giờ xuất hiện hai lần.

MyBatis có TypeHandler cho nhiều kiểu `java.time`, nhưng khả năng hỗ trợ còn phụ thuộc JDBC driver và kiểu cột. Không suy ra rằng mọi tổ hợp `Instant`, `OffsetDateTime` và mọi kiểu timestamp đều có cùng hành vi trên mọi vendor.

## 9. Precision thời gian ảnh hưởng kiểm thử và so sánh

Java có thể giữ độ phân giải nhỏ hơn mức mà cột SQL hoặc driver hỗ trợ. Khi ghi một giá trị có nanosecond, DB có thể làm tròn hoặc cắt theo precision của cột.

Vì vậy, kiểm thử round-trip cần xác định:

```text
Precision được schema cho phép
Quy tắc làm tròn/cắt được chấp nhận
Kiểu Java sau đọc
Tiêu chí so sánh theo instant hay theo cả local time/offset
```

Không assert giữ nguyên nanosecond nếu hợp đồng schema chỉ giữ mức thấp hơn. Ngược lại, đừng bỏ qua phần lẻ trong mọi test chỉ để che mất precision mà nghiệp vụ thực sự cần.

Hai `OffsetDateTime` có offset khác nhau có thể biểu đạt cùng instant. So sánh đối tượng theo đầy đủ giá trị và so sánh `toInstant()` là hai yêu cầu khác nhau; chọn tiêu chí theo ý nghĩa dữ liệu.

## 10. Dùng BigDecimal cho số thập phân chính xác

Với các đại lượng cần biểu diễn thập phân chính xác, dùng `BigDecimal` và kiểu SQL như `DECIMAL`/`NUMERIC` theo schema mục tiêu.

```java
java.math.BigDecimal amount = new java.math.BigDecimal("1234.50");
```

Không khởi tạo từ một literal `double` nếu muốn giữ đúng biểu diễn thập phân ban đầu:

```java
// Có thể mang theo sai số từ biểu diễn nhị phân của double.
new java.math.BigDecimal(0.1);
```

Việc dùng BigDecimal không tự làm mọi phép tính đúng. Cần quy định precision trung gian, scale lưu trữ, bước làm tròn và cách xử lý chia không hữu hạn theo hợp đồng nghiệp vụ.

`float`/`double` có mục đích riêng, nhưng không nên dùng chúng chỉ vì một cột SQL được gọi chung là “số” trong một DTO chưa được thiết kế.

## 11. Precision và scale của DECIMAL không giống nhau

Ví dụ:

```sql
amount DECIMAL(19, 2)
```

Ý nghĩa mô hình là tối đa 19 chữ số tổng, trong đó 2 chữ số phần thập phân. Phần nguyên cần nằm trong phạm vi còn lại theo quy tắc kiểu dữ liệu đó.

Các DB có giới hạn và hành vi khác nhau khi:

- Khai báo NUMERIC/NUMBER không ghi precision/scale.
- Ghi giá trị có quá nhiều chữ số phần lẻ.
- Ghi giá trị vượt phạm vi phần nguyên.
- Tính toán biểu thức DECIMAL với precision/scale trung gian khác nhau.

Không giả định một khai báo số không giới hạn rõ ở vendor A tương đương một `DECIMAL` mặc định ở vendor B. Hãy mô tả schema tường minh theo yêu cầu và kiểm thử các giá trị biên.

## 12. Kiểm tra hoặc làm tròn trước khi lưu theo chính sách

Nếu hợp đồng chỉ cho hai chữ số lẻ và không cho làm tròn ngầm:

```java
java.math.BigDecimal normalized = amount.setScale(
    2, java.math.RoundingMode.UNNECESSARY
);
```

Giá trị cần thay đổi về mặt số để đạt scale 2 sẽ làm phép kiểm tra thất bại. Nếu nghiệp vụ cho phép làm tròn, chọn một `RoundingMode` được thống nhất thay vì để mỗi tầng hoặc DB tự áp dụng khác nhau.

Scale cũng ảnh hưởng `equals`:

```java
var a = new java.math.BigDecimal("1.0");
var b = new java.math.BigDecimal("1.00");

boolean sameRepresentation = a.equals(b);    // false
boolean sameNumericValue = a.compareTo(b) == 0; // true
```

Trong test đọc lại, dùng tiêu chí phù hợp: so sánh giá trị số nếu scale không thuộc hợp đồng, hoặc kiểm tra cả scale nếu nó có ý nghĩa và phải được giữ.

Không bỏ qua mọi khác biệt scale một cách mặc định. Khác biệt đó có thể là dấu hiệu schema hoặc phép tính không đúng với yêu cầu.

## 13. Khai báo JDBC type không tự tạo quy tắc nghiệp vụ

Mapper:

```xml
<insert id="insertAmount">
    INSERT INTO amount_record (id, amount)
    VALUES (#{id}, #{amount,jdbcType=DECIMAL})
</insert>
```

`jdbcType=DECIMAL` giúp biểu đạt kiểu JDBC, đặc biệt hữu ích khi bind null theo yêu cầu driver. Nó không:

- Tạo cột DECIMAL trong database.
- Bảo đảm scale bằng 2.
- Tự kiểm tra tổng số chữ số theo schema.
- Thay thế quy tắc làm tròn của ứng dụng.

Nếu không chỉ rõ JDBC type khi bind null, cấu hình mặc định có thể không phù hợp với một số driver. Hãy kiểm tra các cột nullable theo từng vendor thay vì đổi `jdbcTypeForNull` toàn cục mà chưa đánh giá các mapping khác.

Một TypeHandler có thể chuyển đổi định dạng, nhưng không nên giấu một phép làm tròn mất dữ liệu hoặc đổi null thành số 0 khi hợp đồng không yêu cầu.

## 14. Tách mapping theo schema khi cần

Có thể giữ DTO nghiệp vụ chung nhưng dùng mapping khác nhau cho các vendor, ví dụ Boolean native ở một DB và số 0/1 ở DB khác.

Các lựa chọn gồm:

- Statement hoặc result map theo cấu hình vendor.
- TypeHandler tường minh ở cột/tham số cần chuyển đổi.
- Factory riêng với registry handler phù hợp nếu ứng dụng đồng thời truy cập nhiều schema khác nhau.

`_databaseId` có thể giúp chọn cú pháp SQL, nhưng không tự biến mọi kiểu cột và metadata thành một mô hình tương đương. Nếu factory dùng registry handler toàn cục không phù hợp, nhánh SQL đúng vendor vẫn có thể đọc sai dữ liệu.

Không thay TypeHandler registry hoặc database ID trên một factory dùng chung theo từng request. Cấu hình chia sẻ cần được thiết kế ổn định cho đường truy cập đó.

## 15. Ma trận kiểm thử round-trip đa hệ quản trị

Một phép round-trip nên ghi dữ liệu, hoàn tất transaction rồi đọc bằng session mới có kiểm soát cache. Nếu chỉ đọc lại từ local cache, test có thể chưa đi qua chuyển đổi JDBC/DB thật.

| Nhóm | Giá trị/kịch bản cần kiểm tra |
|---|---|
| Boolean | true, false, null nếu cho phép, dữ liệu mã hóa ngoài tập hợp lệ |
| Ngày | Ngày cuối tháng, năm nhuận, không đổi ngày do timezone ngoài ý muốn |
| Thời điểm | Cùng instant dưới session timezone khác nhau |
| Ngày giờ địa phương | Không tự gắn/đổi timezone khi hợp đồng không yêu cầu |
| Vùng có DST | Giờ bị khuyết hoặc lặp nếu nghiệp vụ nhận thời gian theo vùng |
| Precision thời gian | Phần lẻ ở ranh giới precision được schema hỗ trợ |
| Số chính xác | 0, âm nếu cho phép, giá trị lớn gần biên, số lẻ vượt scale, null |
| So sánh số | Phân biệt numeric equality và scale equality |
| Migration | Schema từng vendor có cùng bất biến và tập giá trị được chấp nhận |

Chạy trên các phiên bản DB/driver được dự án hỗ trợ. Một database nhúng hoặc chế độ mô phỏng dialect không đủ chứng minh mọi chuyển đổi kiểu giống hệ quản trị mục tiêu.

Cũng cần kiểm tra SQL lọc/sắp xếp/tổng hợp trên chính cột đó, không chỉ INSERT rồi SELECT. Hai mapping cùng đọc được giá trị không có nghĩa phép so sánh, timezone conversion hoặc biểu thức số trên DB luôn có cùng semantics.

## 16. Nguyên tắc thiết kế

Đối với boolean, giữ rõ tập giá trị và null. Đối với ngày giờ, xác định dữ liệu là ngày, giờ địa phương hay instant trước khi chọn cột. Đối với số chính xác, quy định precision, scale và làm tròn rồi dùng BigDecimal cùng schema phù hợp.

MyBatis cung cấp đường bind và ánh xạ, còn tính tương đương giữa các vendor phải được thiết kế và kiểm chứng. Hợp đồng dữ liệu rõ ràng cùng các test round-trip thực sự đi qua DB giúp tránh những lỗi chỉ xuất hiện khi đổi driver, timezone hoặc hệ quản trị.