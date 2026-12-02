# Giữ nguyên cơ chế ràng buộc tham số khi dựng SQL bằng Java

Dựng SQL bằng Java không có nghĩa phải tự chèn giá trị vào chuỗi truy vấn. Với MyBatis, Java nên quyết định **fragment SQL nào xuất hiện**, còn các giá trị đầu vào vẫn được biểu diễn bằng `#{...}` để MyBatis bind qua JDBC.

Một Provider có thể trả về chuỗi chứa `#{query.status}` giống như SQL trong XML. Sau đó MyBatis tạo dấu `?`, ghi nhận cách lấy giá trị từ đối tượng tham số và dùng `TypeHandler` để gán vào prepared statement. Giữ nguyên đường đi này giúp các truy vấn động không làm mất hợp đồng tên, kiểu dữ liệu và cách xử lý null đã được thiết kế.

## 1. Tách cấu trúc truy vấn khỏi giá trị dữ liệu

Hai phần của một truy vấn có vai trò khác nhau:

```text
Cấu trúc SQL:
  SELECT, FROM, JOIN, tên cột, phép so sánh, số lượng placeholder

Giá trị:
  tenantId, email, trạng thái, thời điểm, số tiền, từng id trong danh sách
```

Ví dụ đúng:

```java
SQL sql = new SQL()
        .SELECT("u.id")
        .FROM("app_user u")
        .WHERE("u.tenant_id = #{tenantId}")
        .WHERE("u.email = #{email}");
return sql.toString();
```

Ví dụ làm mất binding:

```java
return "SELECT id FROM app_user WHERE tenant_id = " + tenantId
        + " AND email = '" + email + "'";
```

Ở ví dụ sau, email đã trở thành một phần của cú pháp SQL. Dấu nháy trong dữ liệu có thể làm câu lệnh hỏng hoặc đổi ý nghĩa. Việc tự thay dấu nháy bằng các chuỗi escape không thay thế đầy đủ cơ chế bind của JDBC.

Lớp `org.apache.ibatis.jdbc.SQL` chỉ ghép các mệnh đề. Nó không tự phân biệt một fragment an toàn với một fragment chứa dữ liệu bị nội suy. Cách dùng builder với placeholder được minh họa trong [tài liệu SQL Builder](https://mybatis.org/mybatis-3/statement-builders.html).

## 2. Đường đi của một placeholder trong MyBatis

```text
Mapper nhận đối số
    -> Hình thành đối tượng/vùng tên tham số
    -> Provider tạo SQL còn #{...}
    -> MyBatis tạo BoundSql và ParameterMapping
    -> PreparedStatement nhận SQL có dấu ?
    -> TypeHandler gán từng giá trị
    -> Database thực thi
```

Nếu Provider trả:

```sql
SELECT id FROM app_user
WHERE tenant_id = #{query.tenantId}
  AND status = #{query.status,jdbcType=VARCHAR}
```

thì JDBC nhận SQL dạng:

```sql
SELECT id FROM app_user
WHERE tenant_id = ?
  AND status = ?
```

Thông tin `query.tenantId` và `query.status` không biến mất; nó được giữ trong mapping để MyBatis tìm đúng giá trị cho từng vị trí. Xem [tài liệu tham số của MyBatis](https://mybatis.org/mybatis-3/sqlmap-xml.html#parameters).

Không tự thay `#{...}` bằng dấu `?` bên trong Provider chỉ vì JDBC cuối cùng dùng `?`. Với cách dùng MyBatis thông thường, một dấu `?` được viết tay không tự có `ParameterMapping` tương ứng để MyBatis biết cần lấy thuộc tính nào và gán kiểu gì.

Cũng không gọi `toString()` trên ngày giờ hoặc số tiền để ghép vào SQL. Giữ các kiểu Java phù hợp như `BigDecimal`, kiểu thời gian hoặc wrapper số để MyBatis và driver thực hiện chuyển đổi theo mapping đã cấu hình.

## 3. Phân biệt #{...}, ${...} và dấu nháy

| Cách biểu diễn | Vai trò |
|---|---|
| `#{email}` | Placeholder giá trị do MyBatis bind |
| `${email}` | Chèn nội dung vào chuỗi SQL, không phải bind giá trị |
| `?` viết tay trong Provider | Dấu tham số JDBC nhưng chưa tự có mapping thuộc tính MyBatis |
| `'#{email}'` | Đặt placeholder trong dấu nháy SQL, làm sai cách dùng binding |

Không bọc placeholder bằng dấu nháy:

```java
// Đúng
sql.WHERE("u.email = #{query.email,jdbcType=VARCHAR}");

// Sai cách dùng
sql.WHERE("u.email = '#{query.email}'");
```

MyBatis không cần dấu nháy để biết đó là chuỗi. Kiểu giá trị và `TypeHandler` quyết định cách gán vào statement. Dấu nháy quanh placeholder có thể khiến database/driver nhìn dấu `?` như một ký tự trong literal hoặc phát sinh lỗi số lượng tham số.

Với `LIKE`, tạo pattern như một giá trị đầu vào rồi bind cả pattern:

```java
sql.WHERE("u.email LIKE #{query.emailPattern,jdbcType=VARCHAR}");
```

Không tạo mẫu SQL dạng `LIKE '%#{term}%'`. Nếu ứng dụng cần tìm literal chứa `%` hoặc `_`, còn phải có chính sách escape wildcard của `LIKE`; đó là vấn đề ngữ nghĩa tìm kiếm, khác với việc bind để tách dữ liệu khỏi cấu trúc SQL.

## 4. Tên placeholder phải theo cấu trúc tham số của Mapper

Ví dụ Mapper:

```java
@SelectProvider(type = UserSqlProvider.class, method = "search")
List<Long> search(@Param("query") UserSearch query);
```

Đối tượng tìm kiếm nằm dưới tên gốc `query`. Provider có thể nhận đối tượng đó:

```java
public static String search(@Param("query") UserSearch query) {
    return "SELECT id FROM app_user "
            + "WHERE tenant_id = #{query.tenantId}";
}
```

Có hai hợp đồng tên cần giữ:

1. Tên giúp MyBatis chọn đối số cho phương thức Provider, ở đây là `@Param("query")`.
2. Đường dẫn placeholder trong SQL, được giải theo cấu trúc tham số của phương thức Mapper.

Dù thân Provider đang nhận trực tiếp biến `UserSearch query`, SQL trả về vẫn bind từ lời gọi Mapper ban đầu. Vì vậy, `#{query.tenantId}` là đường dẫn phù hợp; không tự đổi thành `#{tenantId}` chỉ vì đã vào phương thức Provider.

Cách tạo `BoundSql` tiếp tục dùng đối tượng tham số được thể hiện trong [ProviderSqlSource của MyBatis](https://mybatis.org/mybatis-3/xref/org/apache/ibatis/builder/annotation/ProviderSqlSource.html).

Một số hình dạng đầu vào:

| Chữ ký Mapper | Placeholder thông thường |
|---|---|
| `find(@Param("tenantId") Long tenantId)` | `#{tenantId}` |
| `find(UserSearch query)` với một POJO không đặt tên | `#{tenantId}` theo thuộc tính của POJO |
| `find(@Param("query") UserSearch query)` | `#{query.tenantId}` |
| Nhiều đối số có `@Param` | Dùng từng tên đã khai báo, như `#{tenantId}`, `#{status}` |
| Một Map có tên `query` | `#{query.keyName}` theo key thật sự có trong Map |

Đổi tên biến Java không nhất thiết đổi tên đã khai báo bằng `@Param`. Ngược lại, thêm `@Param` cho một POJO có thể làm thay đổi tiền tố cần dùng. Khi refactor, kiểm tra cả chữ ký Mapper, chữ ký Provider và placeholder.

## 5. Biến cục bộ của Provider không tự trở thành tham số SQL

Ví dụ sau tạo một giá trị Java cục bộ:

```java
String normalizedEmail = query.getEmail().trim().toLowerCase(java.util.Locale.ROOT);
```

Nhưng viết `#{normalizedEmail}` trong SQL không làm MyBatis tự truy cập được biến cục bộ đó. Binding không đọc các biến trên stack của phương thức Provider.

Nếu cần một giá trị đã chuẩn hóa, nên đưa giá trị ấy vào đối tượng tham số trước khi gọi Mapper:

```text
Request
   -> Kiểm tra và chuẩn hóa theo nghiệp vụ
   -> UserSearch chứa email chuẩn hóa
   -> Mapper
   -> Provider chỉ chọn cấu trúc SQL
```

Không âm thầm sửa đối tượng đầu vào hoặc thêm các key tùy tiện vào một Map dùng chung trong Provider chỉ để tạo biến bind mới. Những thiết kế có tham số bổ sung cần sử dụng cơ chế rõ ràng, có thể kiểm chứng; một phương thức Provider trả `String` không đồng thời trả một Map tham số mới thay cho đối tượng Mapper.

`ProviderContext` cũng không tự trở thành key `context` trong SQL. Nó có thể giúp chọn fragment theo metadata, nhưng giá trị request vẫn cần được truyền qua hợp đồng tham số Mapper.

## 6. Ví dụ đầy đủ: bộ lọc tùy chọn và danh sách id

Giả sử bảng `app_user` có `tenant_id`, `id`, `status`. Hợp đồng tìm kiếm:

- Tenant luôn bắt buộc.
- `status == null`: không thêm bộ lọc trạng thái.
- `ids == null`: không yêu cầu lọc theo danh sách id.
- `ids` rỗng: yêu cầu một tập ứng viên rỗng, nên kết quả phải rỗng.
- `ids` có phần tử: bind từng id riêng.

### 6.1. Đầu vào có kiểu và giữ danh sách ổn định

```java
package com.example.users;

import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

public final class UserSearch {
    private final Long tenantId;
    private final String status;
    private final List<Long> ids;

    public UserSearch(Long tenantId, String status, List<Long> ids) {
        if (tenantId == null || tenantId <= 0) {
            throw new IllegalArgumentException("Tenant không hợp lệ");
        }
        this.tenantId = tenantId;
        this.status = status;

        if (ids == null) {
            this.ids = null;
        } else {
            List<Long> copy = new ArrayList<>(ids);
            for (Long id : copy) {
                if (id == null || id <= 0) {
                    throw new IllegalArgumentException("Danh sách id không hợp lệ");
                }
            }
            this.ids = Collections.unmodifiableList(copy);
        }
    }

    public Long getTenantId() { return tenantId; }
    public String getStatus() { return status; }
    public List<Long> getIds() { return ids; }
}
```

Sao chép danh sách giúp tránh tình huống cấu trúc SQL được tạo theo kích thước danh sách tại một thời điểm, còn phần bind nhìn thấy danh sách đã bị bên ngoài thay đổi.

### 6.2. Mapper

```java
package com.example.users;

import java.util.List;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.SelectProvider;

public interface UserMapper {
    @SelectProvider(type = UserSqlProvider.class, method = "search")
    List<Long> search(@Param("query") UserSearch query);
}
```

### 6.3. Provider giữ nguyên placeholder

```java
package com.example.users;

import java.util.List;
import java.util.Objects;
import java.util.StringJoiner;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.jdbc.SQL;

public final class UserSqlProvider {
    private UserSqlProvider() {}

    public static String search(@Param("query") UserSearch query) {
        Objects.requireNonNull(query, "Thiếu điều kiện tìm kiếm");

        SQL sql = new SQL()
                .SELECT("u.id")
                .FROM("app_user u")
                .WHERE("u.tenant_id = #{query.tenantId,jdbcType=BIGINT}");

        if (query.getStatus() != null) {
            sql.WHERE("u.status = #{query.status,jdbcType=VARCHAR}");
        }

        List<Long> ids = query.getIds();
        if (ids != null) {
            if (ids.isEmpty()) {
                sql.WHERE("1 = 0");
            } else {
                StringJoiner in = new StringJoiner(", ", "u.id IN (", ")");
                for (int i = 0; i < ids.size(); i++) {
                    in.add("#{query.ids[" + i + "],jdbcType=BIGINT}");
                }
                sql.WHERE(in.toString());
            }
        }

        sql.ORDER_BY("u.id ASC");
        return sql.toString();
    }
}
```

Phần nối chuỗi trong vòng lặp chỉ tạo **đường dẫn placeholder có chỉ số**. Nó không chèn giá trị của `ids.get(i)` vào SQL.

Với tenant `10`, trạng thái `ACTIVE`, danh sách `[2, 7]`, Provider tạo nội dung tương đương:

```sql
SELECT u.id
FROM app_user u
WHERE u.tenant_id = #{query.tenantId,jdbcType=BIGINT}
  AND u.status = #{query.status,jdbcType=VARCHAR}
  AND u.id IN (
      #{query.ids[0],jdbcType=BIGINT},
      #{query.ids[1],jdbcType=BIGINT}
  )
ORDER BY u.id ASC
```

JDBC nhận bốn vị trí bind: tenant, trạng thái, id thứ nhất và id thứ hai.

## 7. Không bind cả danh sách như một giá trị scalar của IN

Cách sau không tự mở rộng collection thành nhiều placeholder:

```java
sql.WHERE("u.id IN (#{query.ids})");
```

Một collection Java không mặc nhiên tương đương danh sách scalar trong cú pháp SQL `IN`. Tùy database và kiểu dữ liệu, có thể có cơ chế array chuyên biệt, nhưng cần SQL/TypeHandler riêng và không giống việc mở rộng `IN` thông thường.

Cũng không chuyển danh sách thành chuỗi `"2,7"` rồi bind vào một `?` với kỳ vọng database hiểu thành hai số. Đó vẫn là một giá trị, không phải hai phần tử cú pháp SQL.

Trong ví dụ, mỗi phần tử có một placeholder theo chỉ số. Một lựa chọn khác là Provider trả một `<script>` dùng `<foreach>` khi LanguageDriver và cách thiết kế của dự án phù hợp. Dù chọn cách nào, cần giữ sự tương ứng giữa từng placeholder và dữ liệu được bind.

Danh sách rất lớn còn bị giới hạn bởi số bind parameter, độ dài statement và khả năng tối ưu của database. Khi đó cần đánh giá chia tập, bảng tạm, array hoặc một chiến lược khác phù hợp. Không giải quyết giới hạn bằng cách bỏ binding rồi ghép toàn bộ giá trị vào chuỗi.

## 8. Null, jdbcType và TypeHandler vẫn giữ vai trò cũ

Dựng SQL bằng Java không làm mất các tùy chọn trong placeholder:

```java
sql.SET("note = #{command.note,jdbcType=VARCHAR}");
```

Khi `note` là null và hợp đồng cho phép xóa ghi chú, MyBatis vẫn có thông tin kiểu JDBC để bind giá trị null phù hợp. Nếu không khai báo `jdbcType`, hành vi null còn phụ thuộc cấu hình như `jdbcTypeForNull` và driver.

`TypeHandler` tiếp tục chuyển giá trị Java sang thao tác gán JDBC thích hợp. Không cần tự gọi `setString`, `setLong` hoặc serialize mọi giá trị trong Provider. Cơ chế lấy giá trị, chọn kiểu và gọi handler được thể hiện trong [DefaultParameterHandler](https://mybatis.org/mybatis-3/xref/org/apache/ibatis/scripting/defaults/DefaultParameterHandler.html).

Với kiểu tùy biến như JSON hoặc enum có quy tắc lưu riêng, có thể dùng handler đã đăng ký hoặc chỉ rõ `typeHandler` theo hợp đồng của dự án. Chuỗi SQL do Java tạo không phải lý do để bỏ handler rồi ghép kết quả `toString()` của đối tượng vào SQL.

Cần phân biệt hai câu hỏi:

1. Điều kiện/cột có xuất hiện trong SQL không?
2. Nếu xuất hiện, giá trị được bind là gì, với kiểu nào?

Ví dụ bỏ qua bộ lọc khi `status` null khác hoàn toàn với sinh `status IS NULL`. Tương tự, bỏ cột khỏi `INSERT` để dùng default khác với chèn SQL `NULL`.

## 9. Tên bảng, tên cột và hướng sắp xếp là cấu trúc SQL

Giá trị không thể thay mọi thành phần của SQL bằng placeholder:

```java
// Không tạo ra việc chọn bảng và sắp xếp theo identifier được truyền vào.
return "SELECT id FROM #{tableName} ORDER BY #{sortColumn}";
```

Tên bảng, tên cột và từ khóa `ASC`/`DESC` thuộc cấu trúc truy vấn. Nếu cần lựa chọn động, ánh xạ một tập lựa chọn hợp lệ sang fragment cố định:

```java
switch (sort) {
    case EMAIL:
        sql.ORDER_BY("u.email ASC", "u.id ASC");
        break;
    case ID:
        sql.ORDER_BY("u.id ASC");
        break;
    default:
        throw new IllegalArgumentException("Cách sắp xếp chưa hỗ trợ");
}
```

Đoạn này giả định `sort` là enum nghiệp vụ có các giá trị `EMAIL`, `ID`. Dữ liệu lọc như tenant, trạng thái, email vẫn dùng `#{...}`. Không dùng `${...}` hoặc nối nguyên chuỗi từ request chỉ vì placeholder không thể bind identifier.

Giữ tập fragment cấu trúc nhỏ và được mã nguồn kiểm soát làm ranh giới giữa “SQL động” và “SQL tùy ý” dễ kiểm tra hơn.

## 10. Kiểm chứng BoundSql để phát hiện mất binding

Chỉ in chuỗi Provider trả về chưa đủ. Cần kiểm tra sau khi MyBatis đã phân tích placeholder, vì lỗi có thể nằm ở đường dẫn tham số hoặc mapping kiểu.

Ví dụ JUnit 5 cho Mapper và Provider ở trên:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;

import java.util.Arrays;
import java.util.Collections;
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;
import org.apache.ibatis.mapping.BoundSql;
import org.apache.ibatis.mapping.ParameterMapping;
import org.apache.ibatis.session.Configuration;
import org.junit.jupiter.api.Test;

class UserSqlBindingTest {
    @Test
    void keepsNamedBindingsForEveryValue() {
        Configuration configuration = new Configuration();
        configuration.addMapper(UserMapper.class);

        UserSearch query = new UserSearch(
                10L, "ACTIVE", Arrays.asList(2L, 7L));
        Map<String, Object> params = Collections.singletonMap("query", query);

        BoundSql boundSql = configuration.getMappedStatement(
                "com.example.users.UserMapper.search")
                .getBoundSql(params);

        List<String> properties = boundSql.getParameterMappings().stream()
                .map(ParameterMapping::getProperty)
                .collect(Collectors.toList());

        assertEquals(Arrays.asList(
                "query.tenantId",
                "query.status",
                "query.ids[0]",
                "query.ids[1]"), properties);
        assertFalse(boundSql.getSql().contains("#{"));
        assertFalse(boundSql.getSql().contains("ACTIVE"));
    }
}
```

Kiểm chứng này xác nhận từng giá trị vẫn có mapping và trạng thái không bị nội suy vào SQL. Nó không thay thế việc thực thi trên database để kiểm tra kiểu JDBC, cú pháp và kết quả.

Trong bài, `params` là Map mô phỏng đúng tên gốc `query` mà `@Param` tạo. Truyền trực tiếp một `UserSearch` vào `getBoundSql` trong kiểm thử này có thể không mô phỏng đúng lời gọi Mapper thực tế.

Nếu dùng `<foreach>` hoặc `<bind>`, `BoundSql` có thể chứa các tham số bổ sung do LanguageDriver tạo. Khi chẩn đoán một trường hợp như vậy, không chỉ tìm giá trị trong POJO gốc rồi kết luận binding bị thiếu.

## 11. Các tình huống kiểm thử tích hợp quan trọng

| Tình huống | Điều cần xác nhận |
|---|---|
| Chuỗi có dấu nháy đơn | Giá trị được bind và truy vấn vẫn đúng cú pháp |
| Chuỗi có nội dung giống SQL | Được xử lý như dữ liệu, không thay cấu trúc câu lệnh |
| Status null | Không có placeholder trạng thái ngoài ý muốn |
| ids null | Không thêm bộ lọc id theo hợp đồng |
| ids rỗng | Trả tập rỗng, không mở rộng phạm vi truy vấn |
| ids nhiều phần tử | Mỗi phần tử có một binding đúng kiểu |
| Hai tenant có cùng id | Điều kiện tenant vẫn có mặt và nhận đúng giá trị |
| Cập nhật giá trị thành null | Cột nhận SQL NULL theo hợp đồng và driver |
| Đổi tên @Param | Kiểm thử phát hiện đường dẫn placeholder không còn khớp |
| Danh sách đầu vào bị sửa từ bên ngoài | Đối tượng tham số giữ tập giá trị ổn định như thiết kế |

Các lỗi thường có hướng kiểm tra khác nhau:

| Biểu hiện | Khả năng cần xem xét |
|---|---|
| `Parameter ... not found` | Sai tên gốc, thiếu hoặc thừa tiền tố `@Param` |
| Không đọc được thuộc tính lồng nhau | Getter/key, đường dẫn hoặc chỉ số collection sai |
| Driver báo chỉ số tham số không hợp lệ | Placeholder có dấu nháy hoặc tự viết `?` không khớp mapping |
| Lỗi gán null | JDBC type, handler, cấu hình và khả năng của driver |
| SQL chứa nguyên giá trị đầu vào | Có nội suy/nối chuỗi ở Provider hoặc helper |
| Chuỗi SQL có vẻ đúng nhưng lọc sai | Giá trị bind, kiểu dữ liệu hoặc logic điều kiện chưa đúng |

Khi xem log, nên phân biệt SQL có placeholder với danh sách giá trị và kiểu được bind. Một log đã render giá trị để dễ đọc không đồng nghĩa MyBatis thực thi bằng cách nối chuỗi; ngược lại, một Provider có builder cũng không chứng minh nó đang bind đúng. Hãy kiểm tra mapping và hành vi thực tế.

Quy tắc xuyên suốt là để Java quyết định hình dạng truy vấn, giữ `#{...}` cho dữ liệu và để MyBatis thực hiện binding. Khi đường dẫn tham số, kiểu dữ liệu và quy tắc null còn nguyên, việc chuyển SQL từ XML sang Java không làm thay đổi hợp đồng truy cập dữ liệu của ứng dụng.