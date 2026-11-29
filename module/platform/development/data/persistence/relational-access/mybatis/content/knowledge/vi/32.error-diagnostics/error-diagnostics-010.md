# Lỗi jdbcType khi truyền null

Một mapper có thể chạy bình thường khi nhận chuỗi hoặc số, nhưng thất bại ngay khi cùng tham số đó nhận `null`. Trong nhiều trường hợp, câu SQL không sai và cột cũng cho phép `NULL`; vấn đề là JDBC driver không chấp nhận kiểu SQL mà MyBatis dùng khi bind giá trị null.

Thông báo thường có dạng:

```text
Error setting null for parameter #1 with JdbcType OTHER.
Try setting a different JdbcType for this parameter
or a different jdbcTypeForNull configuration property.
```

Phần nguyên nhân sâu hơn có thể chứa thông báo riêng của JDBC driver về kiểu cột hoặc kiểu tham số không được hỗ trợ. Cần đọc cả chuỗi nguyên nhân để phân biệt lỗi bind với lỗi ràng buộc dữ liệu.

Bài học thuộc chương **Chẩn đoán lỗi** của **MYBATIS**, tập trung vào cách MyBatis ánh xạ một giá trị Java `null` sang thao tác JDBC, cách khai báo `jdbcType` tại placeholder và cách sử dụng cấu hình `jdbcTypeForNull` có chủ đích.

## 1. Vì sao null cần thông tin kiểu?

Với một giá trị khác null, `TypeHandler` có thể gọi một phương thức JDBC có kiểu rõ ràng:

```java
preparedStatement.setString(1, "Ghi chú mới");
preparedStatement.setLong(2, 42L);
```

Khi tham số là `null`, không có một đối tượng Java thực tế để đại diện cho chuỗi, số hay thời gian. JDBC cung cấp thao tác:

```java
preparedStatement.setNull(parameterIndex, sqlType);
```

Trong đó `sqlType` là một mã thuộc `java.sql.Types`, chẳng hạn:

```java
Types.VARCHAR
Types.BIGINT
Types.TIMESTAMP
Types.NULL
Types.OTHER
```

Driver có thể cần thông tin này để biểu diễn và gửi tham số đúng cách tới database. Mức hỗ trợ cho một kiểu null tổng quát không giống nhau giữa mọi driver.

Trong MyBatis, `JdbcType.VARCHAR` tương ứng với mã JDBC `Types.VARCHAR`. Đây không phải giá trị chuỗi `"VARCHAR"` được ghi vào cột, mà là metadata dùng khi bind tham số.

## 2. MyBatis chọn jdbcType nào khi giá trị là null?

Ở đường bind tham số thông thường của MyBatis, có thể hình dung quy trình như sau:

```mermaid
flowchart TD
    A[Lấy giá trị của tham số] --> B{Giá trị có null?}
    B -->|Không| C[TypeHandler bind giá trị khác null]
    B -->|Có| D{Placeholder khai báo jdbcType?}
    D -->|Có| E[Dùng jdbcType của placeholder]
    D -->|Không| F[Dùng cấu hình jdbcTypeForNull]
    E --> G[TypeHandler xử lý null]
    F --> G
    G --> H[JDBC driver nhận setNull với mã kiểu tương ứng]
```

Với các handler kế thừa `BaseTypeHandler`, nhánh null thông thường sử dụng `PreparedStatement.setNull`. Một handler tùy chỉnh có thể có cách xử lý riêng nếu nó tự triển khai đầy đủ hợp đồng `TypeHandler`.

Cấu hình mặc định `jdbcTypeForNull` của MyBatis là `OTHER`. Một số driver chấp nhận nó cho tình huống đang dùng; driver khác có thể từ chối. Vì vậy:

- Không phải mọi tham số null đều gây lỗi.
- Không phải cột cho phép `NULL` thì mọi cách bind null đều được driver chấp nhận.
- Một mapper chạy được với H2 chưa chứng minh cách bind đó phù hợp với driver của môi trường triển khai.

Tên kiểu trong thông báo, chẳng hạn `JdbcType OTHER`, giúp xác định MyBatis đã lựa chọn metadata gì tại thời điểm bind.

## 3. Tái hiện bằng một thao tác cập nhật ghi chú

Mapper:

```java
package example.persistence;

import org.apache.ibatis.annotations.Param;

public interface UserProfileMapper {
    int updateNote(
            @Param("userId") Long userId,
            @Param("note") String note);
}
```

SQL ban đầu:

```xml
<mapper namespace="example.persistence.UserProfileMapper">
    <update id="updateNote">
        UPDATE user_profile
        SET note = #{note}
        WHERE user_id = #{userId}
    </update>
</mapper>
```

Lời gọi có giá trị:

```java
mapper.updateNote(42L, "Ưu tiên liên hệ buổi sáng");
```

Lời gọi muốn xóa nội dung ghi chú:

```java
mapper.updateNote(42L, null);
```

Nếu placeholder không khai báo `jdbcType`, MyBatis sẽ dùng `jdbcTypeForNull` cho giá trị `note` null. Khi driver không chấp nhận kiểu fallback đó, lỗi xuất hiện ở bước bind.

Cách khai báo rõ ràng, giả sử cột `note` là kiểu văn bản tương ứng `VARCHAR`:

```xml
<update id="updateNote">
    UPDATE user_profile
    SET note = #{note,jdbcType=VARCHAR}
    WHERE user_id = #{userId,jdbcType=BIGINT}
</update>
```

Giờ đây, khi `note` là null, kiểu được yêu cầu tại placeholder là `VARCHAR`, không phải fallback `OTHER`.

`userId` ở ví dụ được khai báo kiểu số tương ứng với cột. Tuy nhiên, ID là điều kiện bắt buộc của thao tác cập nhật và vẫn nên được kiểm tra khác null ở tầng ứng dụng. Việc bind được null không làm một điều kiện định danh thiếu giá trị trở nên hợp lệ về nghiệp vụ.

### Với SQL trong annotation

Cùng nguyên tắc áp dụng cho annotation SQL:

```java
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Update;

public interface UserProfileMapper {

    @Update("UPDATE user_profile "
            + "SET note = #{note,jdbcType=VARCHAR} "
            + "WHERE user_id = #{userId,jdbcType=BIGINT}")
    int updateNote(
            @Param("userId") Long userId,
            @Param("note") String note);
}
```

Không thay `#{...}` bằng `${...}` để xử lý null. `${...}` là thay thế chuỗi SQL, không phải cơ chế bind giá trị có kiểu qua prepared statement.

## 4. javaType, jdbcType và TypeHandler có vai trò khác nhau

Ba khái niệm thường bị trộn lẫn:

| Thành phần | Vai trò | Ví dụ |
|---|---|---|
| `javaType` | Mô tả kiểu Java dùng trong ánh xạ và lựa chọn handler | `java.lang.String`, `java.math.BigDecimal` |
| `jdbcType` | Mô tả kiểu JDBC của tham số | `VARCHAR`, `DECIMAL`, `TIMESTAMP` |
| `typeHandler` | Thực hiện chuyển đổi và gọi các API JDBC tương ứng | `StringTypeHandler`, handler riêng cho một kiểu nghiệp vụ |

Một thuộc tính POJO được khai báo là `String` không đồng nghĩa placeholder đã khai báo `jdbcType=VARCHAR`. MyBatis có thể chọn được `StringTypeHandler`, nhưng khi giá trị là null và thiếu `jdbcType`, nhánh bind vẫn có thể dùng kiểu fallback từ cấu hình.

Vì vậy, chỉ thêm `parameterType` không bảo đảm sửa lỗi này:

```xml
<update id="updateProfile" parameterType="example.domain.UserProfile">
    UPDATE user_profile
    SET note = #{note}
    WHERE user_id = #{userId}
</update>
```

`parameterType` giúp mô tả đối tượng tham số; nó không phải khai báo kiểu SQL cho từng cột có thể nhận null.

Với một map chứa các giá trị có kiểu không rõ ràng, có thể khai báo cả kiểu Java và JDBC khi cần:

```xml
#{amount,javaType=java.math.BigDecimal,jdbcType=DECIMAL}
```

Không cần thêm `javaType` vào mọi placeholder theo thói quen. Chỉ bổ sung khi việc phân giải kiểu thực sự cần thông tin đó; phần quyết định kiểu null trong ví dụ này vẫn là `jdbcType=DECIMAL`.

## 5. Chọn jdbcType theo schema và driver

Một số tương ứng thường dùng:

| Dữ liệu Java | Kiểu JDBC thường phù hợp | Lưu ý |
|---|---|---|
| `String` | `VARCHAR` | Kiểu văn bản Unicode, CLOB hoặc kiểu đặc thù có thể cần lựa chọn khác |
| `Long` | `BIGINT` | Đối chiếu kiểu số thực tế của cột |
| `Integer` | `INTEGER` | Không dùng chỉ vì giá trị đang nhỏ nếu cột có hợp đồng khác |
| `BigDecimal` | `DECIMAL` hoặc `NUMERIC` | Phù hợp với schema và handler đang sử dụng |
| `LocalDate` | `DATE` | Cần phiên bản MyBatis và driver có hỗ trợ kiểu ngày tương ứng |
| `LocalDateTime` | `TIMESTAMP` | Không tự biểu diễn đầy đủ mọi chính sách múi giờ |
| `byte[]` | `VARBINARY` hoặc kiểu nhị phân phù hợp | BLOB và các kiểu nhị phân có thể cần cách xử lý riêng |

Bảng này là điểm xuất phát, không phải phép suy diễn duy nhất từ lớp Java. Cùng một `String` có thể đại diện cho `VARCHAR`, `CHAR`, JSON hoặc một kiểu do database định nghĩa. Kiểu JDBC và handler phải phù hợp với schema và driver cụ thể.

`jdbcType` cũng không khai báo độ dài chuỗi, precision, scale hoặc ràng buộc `NOT NULL` thay cho DDL. Bind đúng kiểu không bảo đảm mọi giá trị đều thỏa mãn ràng buộc của cột.

## 6. Khi nào thay đổi jdbcTypeForNull?

Nếu ứng dụng có chính sách bind null chung đã được kiểm chứng với driver, có thể cấu hình fallback thay vì để mặc định `OTHER`.

Trong `mybatis-config.xml`:

```xml
<settings>
    <setting name="jdbcTypeForNull" value="NULL"/>
</settings>
```

Trong cấu hình MyBatis Spring Boot Starter:

```yaml
mybatis:
  configuration:
    jdbc-type-for-null: 'NULL'
```

Giá trị `'NULL'` được đặt trong dấu nháy để YAML coi đây là một chuỗi tên enum, tránh bị hiểu là một giá trị null của chính cấu hình YAML.

Hai ví dụ trên biểu diễn cùng ý định: khi một tham số có giá trị null và placeholder không chỉ định kiểu, sử dụng `JdbcType.NULL` làm fallback.

### Cấu hình toàn cục không thay thế hoàn toàn khai báo cục bộ

Cần phân biệt:

```xml
#{note,jdbcType=VARCHAR}
```

và:

```xml
#{note}
```

Placeholder thứ nhất đã có kiểu cụ thể, nên không cần lấy kiểu null từ `jdbcTypeForNull`. Placeholder thứ hai phụ thuộc fallback khi giá trị là null.

Không có một giá trị fallback được bảo đảm đúng cho mọi database, mọi driver và mọi kiểu cột. Trước khi thay `OTHER` bằng `NULL`, cần kiểm thử với các loại tham số null mà ứng dụng thực sự sử dụng.

Đặt fallback toàn cục thành `VARCHAR` để sửa một cột ghi chú có thể khiến các tham số số, ngày hoặc kiểu đặc thù khác nhận metadata không phù hợp. Khi chỉ một vài cột có yêu cầu rõ ràng, khai báo `jdbcType` tại placeholder thường thể hiện hợp đồng chính xác hơn.

Nếu dùng nhiều `SqlSessionFactory`, xác nhận cấu hình được áp dụng vào đúng factory của mapper. Một cấu hình YAML đúng nhưng bị factory tự cấu hình bỏ qua sẽ không thay đổi hành vi thực tế.

## 7. Phân biệt lỗi bind null với các lỗi khác

### 7.1 Cột không cho phép NULL

Ví dụ:

```xml
INSERT INTO user_profile (user_id, note)
VALUES (#{userId,jdbcType=BIGINT}, #{note,jdbcType=VARCHAR})
```

Nếu cột `note` có ràng buộc `NOT NULL`, driver có thể bind null thành công nhưng database từ chối khi thực thi.

Đây là lỗi hợp đồng dữ liệu hoặc ràng buộc, không phải do thiếu metadata JDBC. Thêm `jdbcType` không thể biến `NULL` thành một giá trị đáp ứng `NOT NULL`.

Cần quyết định theo nghiệp vụ: yêu cầu đầu vào, đặt giá trị mặc định phù hợp hoặc thay đổi schema khi quy tắc dữ liệu thay đổi.

### 7.2 So sánh bằng với NULL không phải tìm các dòng NULL

SQL:

```xml
WHERE note = #{note,jdbcType=VARCHAR}
```

Khi `note` null, bind đúng kiểu vẫn không làm phép so sánh `note = NULL` trở thành phép kiểm tra “cột đang null”. SQL sử dụng logic ba giá trị và phép kiểm tra phù hợp là `IS NULL`.

Nếu API cần hai ý nghĩa rõ ràng:

```xml
<choose>
    <when test="note != null">
        note = #{note,jdbcType=VARCHAR}
    </when>
    <otherwise>
        note IS NULL
    </otherwise>
</choose>
```

Ví dụ này giả định null có nghĩa là tìm các dòng có `note IS NULL`. Nếu null có nghĩa là không áp dụng bộ lọc, SQL động phải thể hiện chính sách khác. Cần xác định ý nghĩa trước khi sửa điều kiện.

### 7.3 Tên tham số sai

Mapper có `@Param("note")` nhưng SQL dùng `#{remark}` có thể gây lỗi không tìm thấy tham số. Đây là lỗi tên, không phải lỗi driver không biết kiểu null.

Với một map thường, một khóa không tồn tại có thể được đọc thành null. Khi đó lỗi bind có thể là dấu hiệu tiếp theo của việc chuẩn bị sai map đầu vào. Hãy kiểm tra cả tên khóa và sự hiện diện của khóa, không chỉ sửa kiểu JDBC rồi bỏ qua nguồn gốc giá trị null.

### 7.4 Java primitive không biểu diễn null

Một thuộc tính `long` không có trạng thái null như `Long`. Nếu ứng dụng cần biểu diễn dữ liệu thiếu hoặc một cột nullable, chọn kiểu Java phù hợp với hợp đồng dữ liệu.

Lỗi phát sinh khi gán null vào primitive hoặc khi mapper phải trả null cho một kiểu primitive là một nhóm lỗi khác. `jdbcTypeForNull` không giải quyết khả năng biểu diễn giá trị của kiểu Java.

### 7.5 Chuỗi rỗng và null có thể không tương đương

Thay null bằng `""` chỉ để tránh lỗi có thể làm thay đổi dữ liệu nghiệp vụ. Ngoài ra, cách database xử lý chuỗi rỗng phụ thuộc hệ quản trị và kiểu cột.

Không dùng một phép thay thế giá trị chung để sửa một vấn đề metadata nếu null là trạng thái dữ liệu hợp lệ cần được giữ nguyên.

## 8. Null trong thao tác cập nhật một phần

Một lỗi thiết kế thường đi cùng lỗi bind là dùng null cho hai ý nghĩa:

1. Không cập nhật trường này.
2. Cập nhật trường này thành SQL `NULL`.

Ví dụ:

```xml
<if test="note != null">
    note = #{note,jdbcType=VARCHAR},
</if>
```

Khi `note` null, nhánh này bị bỏ qua. Nó tránh bind null, nhưng đồng thời khiến API không thể xóa ghi chú. Đây không phải cách sửa đúng nếu người dùng cần đặt ghi chú về null.

Một mô hình cập nhật một phần có thể lưu riêng việc trường đó có được cung cấp hay không:

```java
public final class ProfilePatch {
    private boolean notePresent;
    private String note;

    public boolean isNotePresent() {
        return notePresent;
    }

    public void setNotePresent(boolean notePresent) {
        this.notePresent = notePresent;
    }

    public String getNote() {
        return note;
    }

    public void setNote(String note) {
        this.note = note;
    }
}
```

Nếu patch nhận tên `patch` qua `@Param`, điều kiện cập nhật có thể là:

```xml
<if test="patch.notePresent">
    note = #{patch.note,jdbcType=VARCHAR},
</if>
```

- `notePresent=false`: không cập nhật trường.
- `notePresent=true`, `note` khác null: đặt giá trị mới.
- `notePresent=true`, `note=null`: đặt cột về SQL `NULL`.

Đây là fragment cho một câu update động. Khi ghép vào `<set>`, tầng ứng dụng phải bảo đảm có ít nhất một trường được chọn cập nhật, tránh tạo câu update không có phần gán.

Với một thao tác chuyên biệt `updateNote(userId, note)`, bản thân việc gọi phương thức có thể đã biểu diễn ý định cập nhật. Khi đó để `note` null được bind trực tiếp bằng kiểu phù hợp là cách đơn giản hơn một cấu trúc patch tổng quát.

## 9. Null trong insert và giá trị mặc định của database

Hai thao tác sau không có cùng ý nghĩa:

```sql
INSERT INTO user_profile (user_id, note)
VALUES (?, NULL);
```

```sql
INSERT INTO user_profile (user_id)
VALUES (?);
```

Ở trường hợp thứ nhất, ứng dụng cung cấp một giá trị SQL `NULL` cho `note`. Ở trường hợp thứ hai, cột không có mặt trong danh sách insert; database có thể áp dụng default theo định nghĩa schema.

Nếu quy tắc là “không truyền note thì sử dụng default”, việc luôn bind null không tự yêu cầu database dùng default. Cần thiết kế SQL insert và hợp đồng đầu vào theo ý nghĩa đó.

Ngược lại, nếu cần lưu null có chủ đích, việc bỏ cột để né lỗi JDBC có thể làm database điền một giá trị mặc định không mong muốn.

## 10. TypeHandler tùy chỉnh cần chú ý nhánh null

Một handler kế thừa `BaseTypeHandler<T>` thường cài đặt:

```java
@Override
public void setNonNullParameter(
        PreparedStatement statement,
        int index,
        DomainValue value,
        JdbcType jdbcType) throws SQLException {
    // Chuyển đổi DomainValue khác null sang giá trị JDBC.
}
```

Tên phương thức đã thể hiện giới hạn: nó xử lý giá trị khác null. Nếu lỗi nằm ở nhánh null của `BaseTypeHandler`, chỉ thêm logic vào `setNonNullParameter` sẽ không làm logic đó được gọi khi đối số là null.

Trước hết, khai báo `jdbcType` hoặc cấu hình fallback đúng. Nếu một kiểu database đặc thù thực sự yêu cầu cách bind null riêng, thiết kế handler theo hợp đồng driver và kiểm thử trực tiếp trường hợp đó. Không thay mọi thao tác bind bằng `setObject(index, null)` với giả định driver nào cũng tự suy ra đúng kiểu.

Với tham số OUT hoặc INOUT của stored procedure, `jdbcType` còn có vai trò đăng ký kiểu tham số đầu ra. Đây là một yêu cầu khác với ví dụ bind một tham số IN null trong bài; không suy ra rằng cấu hình fallback có thể thay mọi khai báo kiểu của stored procedure.

## 11. Quy trình chẩn đoán từ thông báo lỗi

### Bước 1: Xác định lỗi xảy ra ở giai đoạn nào

Tìm các thông tin như `setting parameters`, `Error setting null`, `JdbcType OTHER` và exception JDBC bên trong. Phân biệt với lỗi database báo vi phạm `NOT NULL`, lỗi tên tham số hoặc lỗi khi ánh xạ kết quả.

### Bước 2: Xác định placeholder theo thứ tự SQL thực tế

`parameter #1` thường chỉ vị trí bind JDBC trong câu SQL đã tạo, không phải đối số thứ nhất của phương thức mapper. SQL động và `foreach` có thể làm thứ tự placeholder khác suy đoán từ chữ ký Java.

Ví dụ:

```xml
UPDATE user_profile
SET note = #{note,jdbcType=VARCHAR}
WHERE user_id = #{userId,jdbcType=BIGINT}
```

Ở đây vị trí 1 là `note`, dù phương thức Java nhận `userId` trước.

### Bước 3: Đối chiếu mapping và kiểu cột

Kiểm tra thuộc tính đang bind, giá trị có thực sự null không, `jdbcType` khai báo tại placeholder và kiểu cột trong schema.

Trong debugger hoặc mã chẩn đoán của môi trường kiểm thử, `BoundSql.getParameterMappings()` giúp xem thứ tự mapping. Tuy nhiên, một `ParameterMapping` có `jdbcType=null` chưa có nghĩa driver sẽ nhận một mã kiểu null: `DefaultParameterHandler` còn áp dụng fallback từ cấu hình khi bind giá trị null.

### Bước 4: Chọn phạm vi sửa

Nếu một tham số cụ thể có hợp đồng kiểu rõ ràng, khai báo `jdbcType` tại placeholder. Nếu cần chính sách chung và đã kiểm chứng driver, xem xét `jdbcTypeForNull`.

Không thay fallback toàn ứng dụng chỉ dựa trên một cột nếu chưa biết ảnh hưởng tới các kiểu khác.

### Bước 5: Kiểm tra lại cả null và khác null

Đảm bảo thao tác vẫn ghi đúng giá trị khi khác null, lưu đúng SQL `NULL` khi cần và giữ nguyên chính sách nghiệp vụ. Nếu trường là bắt buộc, kiểm tra rằng đầu vào thiếu bị từ chối ở vị trí phù hợp thay vì chỉ đẩy lỗi xuống JDBC.

## 12. Kiểm thử kiểu JDBC được truyền khi bind null

Một kiểm thử không cần database có thể xác nhận MyBatis gọi `setNull` với mã kiểu nào. Ví dụ sau sử dụng JUnit 5 và Mockito, đi qua `DefaultParameterHandler` thật thay vì tự gọi `PreparedStatement.setNull` trong mã kiểm thử.

```java
package example.persistence;

import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.sql.Types;
import java.util.Collections;
import java.util.HashMap;
import java.util.Map;

import org.apache.ibatis.builder.StaticSqlSource;
import org.apache.ibatis.mapping.MappedStatement;
import org.apache.ibatis.mapping.ParameterMapping;
import org.apache.ibatis.mapping.SqlCommandType;
import org.apache.ibatis.scripting.defaults.DefaultParameterHandler;
import org.apache.ibatis.session.Configuration;
import org.apache.ibatis.type.JdbcType;
import org.junit.jupiter.api.Test;

import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;

class NullParameterBindingTest {

    @Test
    void explicitJdbcTypeOverridesFallback() throws SQLException {
        Configuration configuration = new Configuration();
        configuration.setJdbcTypeForNull(JdbcType.OTHER);
        PreparedStatement jdbcStatement = mock(PreparedStatement.class);

        createHandler(configuration, JdbcType.VARCHAR)
                .setParameters(jdbcStatement);

        verify(jdbcStatement).setNull(1, Types.VARCHAR);
    }

    @Test
    void missingJdbcTypeUsesConfiguredFallback() throws SQLException {
        Configuration configuration = new Configuration();
        configuration.setJdbcTypeForNull(JdbcType.NULL);
        PreparedStatement jdbcStatement = mock(PreparedStatement.class);

        createHandler(configuration, null)
                .setParameters(jdbcStatement);

        verify(jdbcStatement).setNull(1, Types.NULL);
    }

    private static DefaultParameterHandler createHandler(
            Configuration configuration,
            JdbcType declaredType) {
        ParameterMapping mapping = new ParameterMapping.Builder(
                configuration, "note", String.class)
                .jdbcType(declaredType)
                .build();

        StaticSqlSource sqlSource = new StaticSqlSource(
                configuration,
                "UPDATE user_profile SET note = ? WHERE user_id = 42",
                Collections.singletonList(mapping));

        MappedStatement mappedStatement = new MappedStatement.Builder(
                configuration,
                "example.persistence.UserProfileMapper.updateNote",
                sqlSource,
                SqlCommandType.UPDATE)
                .build();

        Map<String, Object> parameters = new HashMap<>();
        parameters.put("note", null);

        return new DefaultParameterHandler(
                mappedStatement,
                parameters,
                mappedStatement.getBoundSql(parameters));
    }
}
```

Kiểm thử thứ nhất chứng minh kiểu cụ thể của placeholder được ưu tiên hơn fallback. Kiểm thử thứ hai chứng minh cấu hình fallback được sử dụng khi mapping không có `jdbcType` và giá trị là null.

Các kiểm thử này không chứng minh driver đích chấp nhận `Types.NULL` hoặc `Types.VARCHAR` cho một cột cụ thể. Cần kiểm thử tích hợp với database và driver thực tế, gọi mapper dùng XML hoặc annotation thật, rồi đọc lại để xác nhận cột đã được đặt về SQL `NULL`.

Trong kiểm thử tích hợp, nên bao phủ ít nhất một lần ghi giá trị khác null, một lần xóa thành null và một trường hợp cột bắt buộc từ chối null theo đúng quy tắc. Không dùng kết quả thành công trên database giả lập để kết luận mọi kiểu đặc thù của database sản phẩm đã tương thích.

## 13. Các cách sửa cần tránh

| Cách xử lý | Vì sao chưa đúng | Hướng xử lý phù hợp |
|---|---|---|
| Thay null bằng chuỗi rỗng ở mọi nơi | Thay đổi ý nghĩa dữ liệu | Giữ null nếu hợp lệ và bind với kiểu đúng |
| Đổi `#{...}` thành `${...}` | Bỏ cơ chế bind có kiểu và chèn chuỗi trực tiếp | Giữ placeholder và khai báo `jdbcType` |
| Chỉ thêm `parameterType` | Không khai báo kiểu JDBC cho từng giá trị null | Đặt `jdbcType` tại tham số cần thiết |
| Thêm `jdbcType` nhưng bỏ qua tên map sai | Giá trị null có thể xuất phát từ đầu vào không đúng | Kiểm tra tên và sự hiện diện của tham số |
| Bỏ nhánh update khi null | Có thể làm mất khả năng xóa giá trị | Tách ý nghĩa không cập nhật và cập nhật thành null |
| Đặt fallback thành `VARCHAR` cho toàn ứng dụng | Có thể không phù hợp với cột số, ngày hoặc kiểu đặc thù | Chọn phạm vi sửa theo schema và driver |
| Cho rằng bind đúng sẽ vượt qua `NOT NULL` | Ràng buộc dữ liệu vẫn được database áp dụng | Sửa hợp đồng đầu vào hoặc schema theo nghiệp vụ |

Khi chẩn đoán lỗi null, hãy tách ba câu hỏi: **giá trị null có đúng ý định nghiệp vụ không, kiểu JDBC nào đang được dùng khi bind, và cột có chấp nhận giá trị đó không?** Trả lời đúng từng câu sẽ giúp chọn giữa sửa đầu vào, khai báo `jdbcType`, điều chỉnh fallback hoặc sửa SQL mà không làm thay đổi dữ liệu ngoài ý muốn.