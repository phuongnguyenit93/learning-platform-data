# Đọc `BoundSql` mà không làm lộ dữ liệu nhạy cảm

`BoundSql` là nơi MyBatis giữ câu SQL đã hình thành cho một lần thực thi, danh sách ánh xạ tham số và đối tượng tham số liên quan. Nó rất hữu ích khi viết plugin, chẩn đoán SQL động hoặc kiểm tra một truy vấn. Cũng chính vì đứng gần dữ liệu thật, việc đưa nguyên `BoundSql` hoặc đối tượng đi kèm vào log có thể làm lộ thông tin cá nhân, bí mật nghiệp vụ và thông tin xác thực.

Mục tiêu của bài này là đọc đúng cấu trúc `BoundSql`, chọn phần thông tin cần cho quan sát và xây dựng một đầu ra có giới hạn rõ ràng. Ví dụ giữ nguyên SQL, tham số, `TypeHandler` và kết quả mapper; plugin chỉ xuất một số metadata đã chọn.

## 1. `BoundSql` chứa những gì?

Một mapped statement có thể đi qua SQL động trước khi MyBatis tạo `BoundSql`:

```text
MappedStatement + tham số đầu vào
                |
                v
         SqlSource tạo SQL
                |
                v
             BoundSql
                |
                +-- SQL đã hình thành
                +-- ParameterMapping theo thứ tự
                +-- Đối tượng tham số gốc
                +-- Additional parameter của SQL động
                |
                v
       ParameterHandler + TypeHandler
                |
                v
       Gán tham số vào JDBC statement
```

Những API cần phân biệt:

| API hoặc thành phần | Nội dung | Rủi ro khi đưa vào log |
|---|---|---|
| `getSql()` | Chuỗi SQL sau khi SQL động tạo xong | Có thể chứa literal, comment hoặc dữ liệu được chèn trực tiếp |
| `getParameterMappings()` | Các mô tả tham số theo vị trí | Tên property và kiểu có thể tiết lộ cấu trúc dữ liệu; không nên xuất toàn bộ |
| `getParameterObject()` | Đối tượng tham số gốc | Có thể chứa email, số điện thoại, token, mật khẩu hoặc nhiều trường không dùng trong SQL |
| `hasAdditionalParameter(name)` | Kiểm tra một additional parameter có được nhận diện không | Chỉ là thông tin tồn tại; không phải phép kiểm tra độ an toàn |
| `getAdditionalParameter(name)` | Đọc giá trị additional parameter | Có thể là chính giá trị nhạy cảm của SQL động |

`ParameterMapping` mô tả cách tham số được gán, chẳng hạn property, `JdbcType`, mode và `TypeHandler`. Nó không phải một bản sao an toàn của giá trị đã được xử lý. Không suy ra rằng “chỉ là metadata” thì có thể tự do serialize mọi thuộc tính.

## 2. Có dấu `?` không đồng nghĩa SQL không chứa dữ liệu nhạy cảm

Với mapper dùng `#{email}`:

```xml
<select id="findByEmail" resultType="com.example.user.User">
    SELECT id, display_name
    FROM app_user
    WHERE email = #{email}
</select>
```

SQL trong `BoundSql` thường có dạng:

```sql
SELECT id, display_name
FROM app_user
WHERE email = ?
```

Giá trị email được gán riêng vào JDBC statement. Tuy nhiên, điều đó chỉ mô tả cách `#{...}` hoạt động. Các đoạn khác trong SQL vẫn có thể chứa dữ liệu:

```xml
<select id="unsafeSearch" resultType="com.example.user.User">
    SELECT id, display_name
    FROM app_user
    WHERE email = '${email}'
</select>
```

Trong ví dụ thứ hai, `${email}` là thay thế văn bản trực tiếp. Chuỗi SQL sau xử lý có thể chứa nguyên email trước khi bạn gọi `getSql()`. Cách viết này còn tạo rủi ro SQL injection khi dữ liệu không được kiểm soát.

Dữ liệu cũng có thể xuất hiện qua:

- Một SQL provider tự nối literal vào câu SQL.
- Một plugin sửa SQL bằng cách chèn giá trị trực tiếp.
- Comment chứa request, tên người dùng hoặc mã khách hàng.
- Literal được ghi sẵn trong một cấu hình hoặc được mã nguồn xây dựng động.

Vì vậy, quy tắc “không log giá trị parameter nhưng được log toàn bộ `getSql()`” chưa đủ. Mặc định an toàn hơn cho môi trường vận hành là **không xuất nguyên SQL**, chỉ xuất các trường quan sát đã được cho phép.

## 3. Phân biệt bốn lớp thông tin

Khi thiết kế log, tách rõ bốn lớp:

1. **Định danh thao tác**: một nhãn như `user_search` do ứng dụng kiểm soát.
2. **Hình dạng truy vấn**: nhánh SQL động được chọn, số mapping, số nhóm điều kiện.
3. **SQL văn bản**: tên bảng, cột, literal, comment và cấu trúc SQL thực tế.
4. **Giá trị tham số**: dữ liệu nghiệp vụ được truyền vào câu lệnh.

Nhu cầu “biết truy vấn nào chậm” thường có thể đáp ứng bằng nhãn thao tác, thời gian và trạng thái thành công. Nó không tự tạo nhu cầu biết địa chỉ email hoặc nội dung SQL.

Ngay cả lớp hình dạng cũng cần chọn lọc. Ví dụ, số phần tử của điều kiện `IN` có thể cho biết quy mô một nhóm khách hàng. Metadata thường ít nhạy cảm hơn giá trị nhưng không mặc nhiên vô hại trong mọi hệ thống.

Một chính sách khởi đầu có thể là:

| Trường muốn xuất | Chính sách mặc định |
|---|---|
| Nhãn thao tác từ danh sách cho phép | Cho phép |
| Thời gian và trạng thái thành công | Cho phép |
| Tổng số `ParameterMapping` | Chỉ cho phép nếu đáp ứng nhu cầu quan sát |
| Số mapping có khả năng nhận giá trị OUT | Chỉ cho phép nếu cần phân tích stored procedure |
| Tên property của từng mapping | Không xuất mặc định |
| Chuỗi SQL đầy đủ | Không xuất mặc định |
| Đối tượng tham số hoặc additional parameter | Không xuất |
| Exception message từ JDBC hoặc SQL provider | Không xuất mặc định trong sự kiện này |

Chính sách cần dựa trên dữ liệu và người có quyền đọc đầu ra. Không thêm trường vào log chỉ vì nó đã có sẵn trên `BoundSql`.

## 4. Ví dụ SQL động và additional parameter

Xét một mapper tìm người dùng theo tenant, email tùy chọn và danh sách trạng thái:

```xml
<select id="searchUsers" resultType="com.example.user.User">
    SELECT id, display_name
    FROM app_user
    WHERE tenant_id = #{tenantId}

    <if test="email != null">
        AND email = #{email}
    </if>

    <if test="statuses != null and !statuses.isEmpty()">
        AND status IN
        <foreach collection="statuses"
                 item="status"
                 open="("
                 separator=","
                 close=")">
            #{status}
        </foreach>
    </if>
</select>
```

Khi có email và hai trạng thái, hình dạng SQL có thể tương đương:

```sql
SELECT id, display_name
FROM app_user
WHERE tenant_id = ?
  AND email = ?
  AND status IN (?, ?)
```

Các mapping được tạo phù hợp với nhánh SQL thực sự xuất hiện. Tham số từ `<foreach>` có thể được MyBatis quản lý qua additional parameter và tên property phát sinh nội bộ. `<bind>` cũng có thể tạo giá trị bổ sung phục vụ SQL động.

Điều này dẫn đến hai hệ quả:

- Chỉ đọc `getParameterObject()` có thể chưa phản ánh toàn bộ nguồn giá trị mà bộ gán tham số sử dụng.
- Không nên dựa vào tên property phát sinh nội bộ để quyết định “đây chắc chắn là dữ liệu không nhạy cảm”.

Trong cơ chế gán tham số, MyBatis còn phải xét additional parameter, trường hợp đối tượng có `TypeHandler` trực tiếp và trường hợp đọc property từ đối tượng phức tạp. Không cần mô phỏng toàn bộ quá trình đó để tạo metadata quan sát. Tránh viết một “parameter dumper” rồi hy vọng xóa dữ liệu nhạy cảm ở bước cuối.

## 5. Đọc `BoundSql` ở đâu?

Vị trí đọc quyết định bạn đang quan sát đối tượng nào và có phải tạo thêm công việc hay không.

### 5.1. Đọc từ `StatementHandler`

`StatementHandler` có API:

```java
BoundSql boundSql = statementHandler.getBoundSql();
```

Nếu intercept `StatementHandler.prepare(Connection, Integer)`, bạn có thể lấy `BoundSql` của handler sắp chuẩn bị JDBC statement mà không tự dựng lại SQL từ đầu.

Đây là điểm thuận tiện để quan sát thông tin chuẩn bị statement. Nó không đại diện cho mọi lời gọi mapper:

- Truy vấn được phục vụ hoàn toàn từ cache có thể không đi tới bước chuẩn bị JDBC statement.
- Cơ chế reuse hoặc batch có thể tái sử dụng statement; số lần `prepare` không nhất thiết bằng số lần gán tham số hoặc số thao tác nghiệp vụ.
- Plugin khác có thể sửa `BoundSql` trước hoặc sau điểm bạn quan sát, tùy chuỗi wrapper và vị trí xử lý.

### 5.2. Nhận từ overload `Executor.query` sáu tham số

Overload sau nhận `BoundSql` trực tiếp:

```java
query(
    MappedStatement ms,
    Object parameter,
    RowBounds rowBounds,
    ResultHandler resultHandler,
    CacheKey cacheKey,
    BoundSql boundSql
)
```

Nếu lời gọi này đi qua proxy đã khai báo signature tương ứng, có thể đọc `BoundSql` từ đối số. Tuy nhiên, lời gọi nội bộ đến overload này không phải lúc nào cũng đi qua proxy của plugin; chỉ thêm signature không bảo đảm bạn sẽ quan sát được mọi truy vấn tại đây.

### 5.3. Tự gọi `MappedStatement.getBoundSql(parameter)`

API này hữu ích khi chủ động nghiên cứu hoặc kiểm thử một mapped statement. Trong plugin quan sát, gọi thêm nó có thể khiến SQL động được đánh giá lại. SQL provider, biểu thức hoặc quá trình tạo SQL có thể có chi phí hay hành vi không mong muốn khi chạy thêm lần nữa.

Nếu đã có `BoundSql` của đường thực thi hiện tại, ưu tiên đọc đối tượng đó. Không tạo một bản mới chỉ để lấy chuỗi SQL phục vụ log.

## 6. Ví dụ plugin chỉ xuất metadata đã chọn

Ví dụ sau dùng `StatementHandler.prepare`. Nó chỉ đọc danh sách `ParameterMapping`, đếm tổng số mapping và số mapping có mode `OUT` hoặc `INOUT`. Nó không gọi `getSql()`, không đọc giá trị parameter và không xuất tên property.

Số mapping là số mô tả trong danh sách, không phải phép đếm ký tự `?` trong chuỗi SQL, không phải số dòng kết quả và cũng không phải số phần tử của toàn bộ đối tượng đầu vào.

```java
package com.example.mybatis;

import java.sql.Connection;
import java.util.List;
import java.util.Properties;
import java.util.concurrent.TimeUnit;
import java.util.logging.Level;
import java.util.logging.Logger;

import org.apache.ibatis.executor.statement.StatementHandler;
import org.apache.ibatis.mapping.BoundSql;
import org.apache.ibatis.mapping.ParameterMapping;
import org.apache.ibatis.mapping.ParameterMode;
import org.apache.ibatis.plugin.Interceptor;
import org.apache.ibatis.plugin.Intercepts;
import org.apache.ibatis.plugin.Invocation;
import org.apache.ibatis.plugin.Plugin;
import org.apache.ibatis.plugin.Signature;

@Intercepts({
    @Signature(
        type = StatementHandler.class,
        method = "prepare",
        args = {Connection.class, Integer.class}
    )
})
public final class SafeBoundSqlObserver implements Interceptor {

    private static final Logger LOG =
        Logger.getLogger(SafeBoundSqlObserver.class.getName());

    @Override
    public Object intercept(Invocation invocation) throws Throwable {
        if (!LOG.isLoggable(Level.FINE)) {
            return invocation.proceed();
        }

        StatementHandler handler =
            (StatementHandler) invocation.getTarget();
        String summary = safeSummary(handler.getBoundSql());

        long startedAt = System.nanoTime();
        boolean success = false;

        try {
            Object result = invocation.proceed();
            success = true;
            return result;
        } finally {
            long elapsedMicros = TimeUnit.NANOSECONDS.toMicros(
                System.nanoTime() - startedAt
            );

            LOG.log(
                Level.FINE,
                "event=mybatis_prepare, {0}, elapsedMicros={1}, success={2}",
                new Object[] {summary, elapsedMicros, success}
            );
        }
    }

    static String safeSummary(BoundSql boundSql) {
        List<ParameterMapping> mappings =
            boundSql.getParameterMappings();

        int mappingCount = mappings == null ? 0 : mappings.size();
        int outputMappingCount = 0;

        if (mappings != null) {
            for (ParameterMapping mapping : mappings) {
                ParameterMode mode = mapping.getMode();
                if (mode == ParameterMode.OUT
                        || mode == ParameterMode.INOUT) {
                    outputMappingCount++;
                }
            }
        }

        return "parameterMappingCount=" + mappingCount
            + ", outputMappingCount=" + outputMappingCount;
    }

    @Override
    public Object plugin(Object target) {
        return Plugin.wrap(target, this);
    }

    @Override
    public void setProperties(Properties properties) {
        // Ví dụ không nhận thuộc tính cấu hình.
    }
}
```

Một sự kiện có thể có dạng:

```text
event=mybatis_prepare, parameterMappingCount=4, outputMappingCount=0, elapsedMicros=238, success=true
```

Đây là thời gian đi qua phương thức `prepare` ở vị trí plugin đang bọc. Nó không phải thời gian hoàn tất toàn bộ truy vấn, đọc result set hoặc commit giao dịch.

Plugin không truyền `Throwable` vào log của sự kiện này. Exception vẫn được đưa về bên gọi qua `invocation.proceed()`, nhưng message của nó không được tự động gắn thêm vào phần quan sát metadata. Cách ứng dụng xử lý lỗi ở tầng khác vẫn cần được kiểm tra riêng.

## 7. Vì sao ví dụ không gọi `getSql()`?

Nếu đầu ra chỉ cần số lượng mapping và thời gian chuẩn bị statement, đọc SQL văn bản không đem lại thông tin cần thiết. Bỏ hẳn việc đọc và xuất SQL giúp giảm số đường dữ liệu phải bảo vệ.

Không nên hiểu rằng `getSql()` là API nguy hiểm không được dùng. Có thể dùng nó trong bộ phân tích SQL, kiểm thử SQL động hoặc plugin cần xử lý cấu trúc câu lệnh. Ranh giới cần giữ là:

```text
Đọc trong bộ nhớ cho mục tiêu xác định
                |
                v
Chọn các thuộc tính được phép xuất
                |
                v
Tạo một sự kiện chỉ gồm các thuộc tính đó
```

Tránh ranh giới ngược lại:

```text
Serialize toàn bộ SQL và tham số
                |
                v
Cố gắng tìm rồi che dữ liệu nhạy cảm bằng regex
```

Một chuỗi đầy đủ đã đi vào message, attribute hoặc object chờ serialize có thể bị logger, debugger, telemetry exporter hay xử lý lỗi ghi lại trước khi cơ chế che dữ liệu chạy xong.

## 8. Không dựng lại “SQL cuối cùng” để log

Một cách làm thường gặp là lấy SQL có dấu `?`, đọc các giá trị mapping rồi thay từng dấu `?` bằng giá trị tương ứng. Không nên dùng cách này cho quan sát thông thường.

### Rủi ro dữ liệu

Kết quả trở thành một chuỗi chứa trực tiếp giá trị nghiệp vụ. Mật khẩu, token, số tài khoản hoặc nội dung tự do có thể xuất hiện trong log và hệ thống tìm kiếm log.

### Rủi ro tính đúng đắn

Dấu `?` có thể xuất hiện trong literal, comment hoặc cú pháp đặc thù của hệ quản trị cơ sở dữ liệu. `replaceFirst` hoặc phép tách chuỗi đơn giản không hiểu ngữ pháp SQL.

### Rủi ro diễn giải kiểu

Giá trị Java chưa chắc giống biểu diễn trên JDBC. `TypeHandler` có thể chuyển enum, thời gian, JSON, dữ liệu nhị phân hoặc kiểu tùy chỉnh theo quy tắc riêng. Nối `value.toString()` không mô phỏng quá trình đó.

Với prepared statement, thao tác đúng là SQL với vị trí tham số cùng các lệnh gán tham số riêng. Không cần có một chuỗi duy nhất chứa đầy đủ giá trị để JDBC thực thi an toàn.

Nếu cần tái hiện một lỗi trong môi trường kiểm thử, dùng bộ dữ liệu giả hoặc dữ liệu đã được xử lý theo quy trình thích hợp và lưu fixture có kiểm soát. Không biến việc dựng lại SQL chứa dữ liệu thật thành tính năng log mặc định.

## 9. Che dữ liệu theo tên trường chưa đủ

Một danh sách chặn như sau có thể có ích nhưng không bảo đảm bao phủ:

```text
password, token, email, phone, secret
```

Nó dễ bỏ sót khi:

- Giá trị nhạy cảm được đặt trong `param1`, `value`, một map hoặc danh sách.
- SQL động tạo tên mapping nội bộ.
- Đối tượng đầu vào có trường lồng nhau như `customer.contact.primary`.
- Một literal đã nằm trong SQL trước khi tạo `BoundSql`.
- Getter, `toString()` hoặc `TypeHandler` tạo một biểu diễn khác.

Chính sách cho phép một tập trường đầu ra nhỏ rõ ràng thường dễ kiểm tra hơn chính sách đưa mọi thứ vào rồi chặn các tên được biết trước. Ví dụ plugin trên chỉ cho ra số đếm, thời gian và boolean; các giá trị khác không có đường đi vào message.

Không dùng serializer tổng quát để biến `BoundSql`, `MappedStatement` hoặc parameter object thành JSON cho log. Các object này chứa nhiều thông tin hơn nhu cầu quan sát của một sự kiện.

## 10. Hash SQL hoặc hash giá trị có giải quyết vấn đề không?

Hash có thể che chuỗi gốc khỏi người đọc trực tiếp, nhưng không biến mọi dữ liệu thành không nhạy cảm:

- Cùng đầu vào tạo cùng hash, nên có thể liên kết các sự kiện.
- Dữ liệu có miền giá trị nhỏ có thể bị đoán rồi so sánh hash.
- Hash nguyên SQL có thể thay đổi theo literal hoặc hình dạng SQL động, tạo nhiều nhóm chỉ số.
- Hash giá trị nhận dạng có thể vẫn cho phép theo dõi một cá nhân xuyên suốt nhiều sự kiện.

Nếu mục tiêu chỉ là gom nhóm truy vấn, ưu tiên một nhãn thao tác từ danh sách cho phép. Khi cần fingerprint cấu trúc SQL, phải xác định rõ thuật toán chuẩn hóa, hỗ trợ dialect, nơi lưu, ai đọc và mục đích liên kết sự kiện. Không gọi một chuỗi hash là “đã ẩn danh” chỉ vì không nhìn thấy bản rõ.

Tương tự, xóa literal bằng một regex đơn lẻ không phải bộ chuẩn hóa SQL đáng tin cậy cho mọi dialect. Chuỗi escape, comment và cú pháp đặc thù có thể làm phép thay thế sai hoặc để lọt dữ liệu.

## 11. Gắn nhãn mapper mà không đọc tham số

`StatementHandler` không cung cấp một getter công khai trực tiếp cho `MappedStatement` trong interface của nó. Không nên dùng đường dẫn reflection nội bộ chỉ để thêm trường log nếu nhu cầu có thể đáp ứng theo cách ổn định hơn.

Nếu quan sát ở tầng `Executor`, có thể lấy `MappedStatement` từ đối số của các phương thức phù hợp rồi ánh xạ `getId()` sang một nhãn cố định:

```java
private static String operationLabel(String statementId) {
    if ("com.example.user.UserMapper.searchUsers".equals(statementId)) {
        return "user_search";
    }
    if ("com.example.order.OrderMapper.findById".equals(statementId)) {
        return "order_lookup";
    }
    return "other";
}
```

Đoạn này chỉ minh họa phép chọn nhãn, không yêu cầu nối plugin executor với plugin handler bằng trạng thái toàn cục. Nếu thiết kế cần truyền context giữa các tầng, phải xét thực thi lồng nhau, dọn context và ranh giới thread trước khi triển khai.

Nhãn đầu ra nên do ứng dụng kiểm soát. Không ghép tên người dùng, tenant, email hoặc giá trị request vào nhãn. Các trường đó vừa có nguy cơ lộ dữ liệu vừa tạo số lượng giá trị khác nhau rất lớn trong hệ thống metrics.

## 12. Kiểm thử ranh giới đầu ra bằng dữ liệu đánh dấu

Một kiểm thử có ích là đưa các chuỗi đánh dấu riêng vào ba vị trí: SQL literal, tham số gốc và additional parameter. Sau đó xác nhận bộ tóm tắt chỉ xuất các trường đã cho phép.

Ví dụ dùng JUnit 5, đặt cùng package với interceptor để truy cập `safeSummary`:

```java
package com.example.mybatis;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;

import java.util.Collections;

import org.apache.ibatis.mapping.BoundSql;
import org.apache.ibatis.mapping.ParameterMapping;
import org.apache.ibatis.session.Configuration;
import org.apache.ibatis.type.JdbcType;
import org.junit.jupiter.api.Test;

class SafeBoundSqlObserverTest {

    @Test
    void summaryMustExcludeSqlAndAllParameterValues() {
        Configuration configuration = new Configuration();

        ParameterMapping mapping = new ParameterMapping.Builder(
            configuration,
            "email",
            String.class
        )
            .jdbcType(JdbcType.VARCHAR)
            .build();

        BoundSql boundSql = new BoundSql(
            configuration,
            "SELECT id FROM app_user "
                + "WHERE email = ? AND note = 'SQL_LITERAL_CANARY'",
            Collections.singletonList(mapping),
            Collections.singletonMap("email", "VALUE_CANARY")
        );
        boundSql.setAdditionalParameter(
            "generatedEmail",
            "ADDITIONAL_CANARY"
        );

        String summary = SafeBoundSqlObserver.safeSummary(boundSql);

        assertEquals(
            "parameterMappingCount=1, outputMappingCount=0",
            summary
        );
        assertFalse(summary.contains("SQL_LITERAL_CANARY"));
        assertFalse(summary.contains("VALUE_CANARY"));
        assertFalse(summary.contains("ADDITIONAL_CANARY"));
        assertFalse(summary.contains("email"));
    }
}
```

Kiểm thử này bảo vệ hợp đồng của hàm tóm tắt. Nó chưa chứng minh toàn bộ ứng dụng không log dữ liệu, vì một logger JDBC hoặc telemetry agent khác vẫn có thể xuất SQL và tham số ở đường khác.

Nên có thêm kiểm thử tích hợp thu đầu ra của logger hoặc exporter thực tế, rồi kiểm tra dữ liệu đánh dấu không xuất hiện trong message lẫn các attribute. Các tình huống cần chọn gồm:

| Tình huống | Đường rò rỉ cần phát hiện |
|---|---|
| `#{...}` với giá trị đánh dấu | Parameter object bị serialize |
| SQL literal chứa đánh dấu | `getSql()` bị xuất nguyên văn |
| `<foreach>` hoặc `<bind>` | Additional parameter bị bỏ quên trong chính sách |
| Lỗi từ driver hoặc provider | Exception message bị đưa vào sự kiện |
| Dữ liệu chứa xuống dòng | Giá trị người dùng đi vào message và tạo dòng log giả |
| Nhiều lần thực thi đồng thời | Trạng thái của lời gọi này bị gắn sang lời gọi khác |

Không dùng dữ liệu thật để kiểm tra cơ chế chống rò rỉ. Chuỗi giả có đặc điểm dễ tìm giúp kiểm chứng cả đường thành công và đường lỗi mà không phát sinh thêm bản sao dữ liệu nhạy cảm.

## 13. Kiểm tra toàn bộ đường log

Plugin an toàn không tự vô hiệu hóa các nguồn log khác. Trong ứng dụng MyBatis cần xem đồng thời:

- Log SQL và tham số do MyBatis phát ở mức đang bật.
- JDBC proxy, datasource wrapper hoặc công cụ ghi nhận truy vấn.
- APM, tracing agent và các thuộc tính gắn lên span.
- Bộ xử lý exception, error response và log ở service hoặc controller.
- Công cụ xuất log ra kho tìm kiếm, nơi có thể giữ dữ liệu lâu hơn ứng dụng dự kiến.

Đặc biệt, mức log chi tiết của MyBatis có thể làm xuất hiện SQL và tham số ngay cả khi plugin của bạn chỉ tạo metadata. Khi cần chẩn đoán một sự cố, thay đổi mức log phải đi cùng việc hiểu chính xác các logger sẽ ghi gì.

Quyền truy cập và thời gian lưu cũng cần phù hợp với mục tiêu quan sát. Tuy nhiên, giới hạn quyền đọc không thay thế cho việc giảm dữ liệu ngay tại nguồn; một giá trị chưa được ghi ra sẽ không tiếp tục được sao chép qua các hệ thống log.

## 14. Những cách làm cần thay đổi

| Cách làm | Vấn đề | Cách thay thế |
|---|---|---|
| `log.debug("sql={}", boundSql.getSql())` cho mọi truy vấn | SQL có thể chứa literal nhạy cảm | Xuất nhãn và metadata được chọn |
| Log `getParameterObject()` | Lộ cả trường không tham gia SQL | Không serialize đối tượng tham số |
| Ghép từng giá trị vào dấu `?` | Lộ dữ liệu và có thể sai ngữ pháp | Giữ riêng SQL, mapping và quá trình binding |
| Dùng `toString()` của mọi giá trị | Không phản ánh đầy đủ `TypeHandler`, dễ lộ dữ liệu | Không đọc giá trị nếu chỉ cần quan sát hình dạng |
| Chỉ che property tên `password` | Bỏ sót alias, map, nested object và additional parameter | Dùng danh sách trường đầu ra được cho phép |
| Coi hash là đã ẩn danh | Vẫn có thể đoán hoặc liên kết | Đánh giá mục tiêu và dùng nhãn cố định khi đủ |
| Đếm ký tự `?` để suy ra số binding | Không hiểu literal và dialect | Dùng metadata phù hợp và gọi đúng ý nghĩa của số đếm |
| Log toàn bộ exception kèm sự kiện SQL | Driver có thể đưa SQL hoặc dữ liệu vào message | Tách chính sách xử lý lỗi khỏi metadata SQL |

## 15. Tự kiểm tra kiến thức

**Có thể log `BoundSql.getSql()` vì MyBatis đã đổi mọi giá trị thành `?` không?**

Không. `#{...}` tạo vị trí tham số, nhưng `${...}`, provider, plugin và literal có thể khiến chuỗi SQL chứa dữ liệu trực tiếp.

**Additional parameter có chắc chỉ chứa thông tin kỹ thuật không?**

Không. Chúng có thể chứa giá trị phát sinh từ SQL động và dữ liệu của vòng lặp. Không log giá trị chỉ vì nó nằm ở vùng additional parameter.

**Tại sao dùng `getParameterMappings().size()` thay vì đếm dấu `?`?**

Vì danh sách mapping là metadata MyBatis dùng cho tham số, còn dấu `?` trong chuỗi có thể thuộc literal hoặc cú pháp khác. Tuy nhiên, số mapping vẫn phải được gọi đúng tên, không mặc định xem là số truy vấn hay số tham số đầu vào nghiệp vụ.

**Plugin ở `StatementHandler.prepare` có đo được mọi lần gọi mapper không?**

Không. Cache, reuse, batch và đường thực thi cụ thể ảnh hưởng đến số lần chuẩn bị statement. Chỉ số của điểm này mô tả hoạt động prepare.

**Một bộ tóm tắt an toàn đã đủ bảo đảm ứng dụng không lộ dữ liệu chưa?**

Chưa. Cần kiểm tra logger, exporter và các nguồn SQL log khác, đặc biệt ở đường lỗi. Phạm vi bảo đảm của bộ tóm tắt chỉ là đầu ra mà chính nó tạo ra.

Khi làm việc với `BoundSql`, hãy bắt đầu từ câu hỏi cần quan sát, chọn dữ liệu tối thiểu để trả lời rồi tạo đầu ra chỉ gồm những trường đó. Không lấy toàn bộ dữ liệu thực thi làm nguyên liệu mặc định cho log.