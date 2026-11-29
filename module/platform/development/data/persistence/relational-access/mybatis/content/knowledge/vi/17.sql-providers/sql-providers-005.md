# Truyền tham số vào phương thức provider

Trong MyBatis, phương thức Mapper nhận dữ liệu từ ứng dụng, còn phương thức provider sử dụng dữ liệu đó để quyết định hình dạng SQL. Sau khi provider trả chuỗi, MyBatis tiếp tục giải quyết các placeholder và bind giá trị bằng JDBC.

Hai bước này dùng chung dữ liệu đầu vào nhưng có hợp đồng khác nhau. Provider có thể nhận một JavaBean, một map tham số hoặc các đối số được phân giải theo tên. Placeholder trong SQL vẫn phải bám vào cấu trúc tham số của Mapper, không tự đổi theo tên biến cục bộ trong provider.

Bài học sử dụng `@SelectProvider` để minh họa. Nguyên tắc đặt tên và truyền dữ liệu cũng áp dụng cho các provider ghi dữ liệu tương ứng.

## 1. Phân biệt ba nơi có tên tham số

Xét mapper:

```java
List<AccountRow> search(
        @Param("filter") AccountFilter filter,
        @Param("limit") int limit);
```

Có ba tầng cần tách rõ:

| Tầng | Ví dụ | Vai trò |
| --- | --- | --- |
| Tham số Mapper | `@Param("filter")` | Định nghĩa tên mà MyBatis công khai trong đối tượng tham số |
| Tham số provider | `@Param("filter") AccountFilter criteria` | Hướng dẫn lấy giá trị nào để truyền vào đối số của provider |
| Placeholder SQL | `#{filter.status}` | Đường dẫn MyBatis dùng để lấy giá trị bind cho JDBC |

Tên biến Java `criteria` trong provider không tự tạo ra một khóa tham số mới tên `criteria` cho SQL.

```mermaid
flowchart LR
    A[Mapper nhận filter và limit] --> B[Đối tượng tham số của MyBatis]
    B --> C[Provider đọc hoặc nhận các giá trị]
    C --> D[Trả SQL có placeholder]
    B --> E[MyBatis giải quyết placeholder]
    D --> E
    E --> F[Bind giá trị và thực thi JDBC]
```

Hiểu cấu trúc tham số của Mapper trước, rồi mới chọn chữ ký provider, sẽ giúp tránh phần lớn lỗi không tìm thấy tham số.

## 2. Mô hình dùng trong ví dụ

Bảng `app_account` có các cột `id`, `email`, `status`. Các ví dụ có `LIMIT` sử dụng cú pháp như PostgreSQL; cần đổi phần phân trang khi dùng dialect khác.

Đối tượng điều kiện:

```java
package com.example.account;

public final class AccountFilter {
    private final String status;
    private final String email;

    public AccountFilter(String status, String email) {
        this.status = status;
        this.email = email;
    }

    public String getStatus() {
        return status;
    }

    public String getEmail() {
        return email;
    }
}
```

Quy ước của bài: `null` trong một thuộc tính nghĩa là không áp dụng bộ lọc tương ứng. Bản thân object filter vẫn phải tồn tại.

Kiểu kết quả phẳng:

```java
package com.example.account;

public class AccountRow {
    private Long id;
    private String email;

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public String getEmail() {
        return email;
    }

    public void setEmail(String email) {
        this.email = email;
    }
}
```

Các cột `id`, `email` trùng tên thuộc tính để phần ánh xạ không làm phân tán bài toán tham số. Với quy tắc khác, có thể bổ sung `@Results` hoặc `@ResultMap` độc lập với cách truyền tham số vào provider.

## 3. Một JavaBean không có @Param

Mapper chỉ nhận một object và không đặt tên bằng `@Param`:

```java
@SelectProvider(type = AccountSqlProvider.class,
                method = "findWithDirectFilter")
List<AccountRow> findWithDirectFilter(AccountFilter filter);
```

Provider có thể nhận trực tiếp object đó:

```java
public static String findWithDirectFilter(AccountFilter filter) {
    java.util.Objects.requireNonNull(filter, "filter");

    org.apache.ibatis.jdbc.SQL sql = new org.apache.ibatis.jdbc.SQL()
            .SELECT("id, email")
            .FROM("app_account");

    if (filter.getStatus() != null) {
        sql.WHERE("status = #{status}");
    }
    if (filter.getEmail() != null) {
        sql.WHERE("email = #{email}");
    }
    sql.ORDER_BY("id");
    return sql.toString();
}
```

Các placeholder là `#{status}` và `#{email}` vì tham số gốc là `AccountFilter`, không phải một map có khóa `filter`.

Tên biến `filter` trên chữ ký Java không tự tạo wrapper. Nếu viết `#{filter.status}` trong trường hợp này, ứng dụng có thể gặp lỗi vì MyBatis cố tìm thuộc tính `filter` bên trong object `AccountFilter`.

Điểm này thường gây nhầm khi chuyển từ một tham số sang nhiều tham số. Chỉ cần thêm `@Param("filter")` hoặc thêm các đối số khác, cấu trúc tham số cần được xem lại; không chỉ sửa chữ ký provider mà giữ nguyên mọi placeholder theo thói quen.

## 4. Nhiều tham số có tên: nhận Map rõ ràng

Đối với mapper có nhiều đối số, `@Param` tạo hợp đồng tên ổn định:

```java
package com.example.account;

import java.util.List;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.SelectProvider;

public interface AccountMapper {

    @SelectProvider(type = AccountSqlProvider.class, method = "search")
    List<AccountRow> search(
            @Param("filter") AccountFilter filter,
            @Param("limit") int limit);
}
```

Provider nhận map:

```java
package com.example.account;

import java.util.Map;
import java.util.Objects;
import org.apache.ibatis.jdbc.SQL;

public final class AccountSqlProvider {
    private AccountSqlProvider() {
    }

    public static String search(Map<String, Object> parameters) {
        AccountFilter filter = (AccountFilter) parameters.get("filter");
        Integer limit = (Integer) parameters.get("limit");
        return buildNamedFilterSql(filter, limit);
    }

    private static String buildNamedFilterSql(
            AccountFilter filter, Integer limit) {
        Objects.requireNonNull(filter, "filter");
        if (limit == null || limit < 1 || limit > 200) {
            throw new IllegalArgumentException("limit must be between 1 and 200");
        }

        SQL sql = new SQL()
                .SELECT("id, email")
                .FROM("app_account");

        if (filter.getStatus() != null) {
            sql.WHERE("status = #{filter.status}");
        }
        if (filter.getEmail() != null) {
            sql.WHERE("email = #{filter.email}");
        }
        sql.ORDER_BY("id");
        return sql.toString() + " LIMIT #{limit}";
    }
}
```

Hình dung map tham số có các mục có tên:

```text
filter -> AccountFilter(...)
limit  -> Integer(...)
```

MyBatis có thể cung cấp thêm các tên tổng quát, nhưng code ứng dụng nên dựa vào những tên đã khai báo bằng `@Param`.

Primitive `int` từ mapper được đóng hộp thành `Integer` khi nằm trong map. Dùng kiểu cast phù hợp với hợp đồng chữ ký. Không mặc định mọi giá trị số trong map đều là `Long` hoặc đều có thể cast qua lại giữa các wrapper.

### Đọc object con khác với đọc khóa phẳng

Cách đúng:

```java
AccountFilter filter = (AccountFilter) parameters.get("filter");
String status = filter.getStatus();
```

Không coi đường dẫn property là một khóa map tự có:

```java
Object status = parameters.get("filter.status");
```

Map không tự chứa một entry tên `filter.status`. Đối tượng tham số của MyBatis còn có thể báo lỗi khi truy cập khóa không tồn tại, thay vì luôn trả `null` như một `HashMap` thông thường.

Ngược lại, placeholder `#{filter.status}` là một biểu thức truy cập property được MyBatis giải quyết. Nó không yêu cầu map phải có khóa nguyên văn `filter.status`.

## 5. Provider nhận từng tham số bằng @Param

Nếu không muốn cast từ map, provider có thể khai báo các đối số có tên phù hợp. Dùng một phương thức provider tên khác để không tạo overload mơ hồ:

```java
@SelectProvider(type = AccountSqlProvider.class, method = "searchTyped")
List<AccountRow> searchTyped(
        @Param("filter") AccountFilter filter,
        @Param("limit") int limit);
```

Thêm phương thức sau vào provider ở trên:

```java
public static String searchTyped(
        @Param("limit") int pageSize,
        @Param("filter") AccountFilter criteria) {
    return buildNamedFilterSql(criteria, pageSize);
}
```

Cần import `org.apache.ibatis.annotations.Param` trong lớp provider.

Ví dụ cố ý đổi thứ tự và tên biến cục bộ:

- `@Param("limit")` lấy giá trị có tên `limit`, dù biến Java gọi là `pageSize`.
- `@Param("filter")` lấy object có tên `filter`, dù biến Java gọi là `criteria`.
- SQL trả về vẫn dùng `#{filter.status}`, `#{filter.email}` và `#{limit}`.

Không đổi placeholder thành `#{criteria.status}` hoặc `#{pageSize}` chỉ vì provider dùng các tên biến đó. Khi MyBatis bind SQL, cấu trúc tham số gốc vẫn do mapper xác định.

### Vai trò của @Param ở hai vị trí

| Vị trí đặt annotation | Ý nghĩa |
| --- | --- |
| Trên tham số Mapper | Tạo tên tham số được công khai cho statement |
| Trên tham số provider | Chọn giá trị theo tên để gọi phương thức provider |

Hai annotation cùng loại nhưng tham gia hai bước khác nhau. Provider không thay đổi tên của object đầu vào cho statement chỉ vì nó đặt lại tên đối số.

Để phương thức có chữ ký rõ ràng và hoạt động ổn định qua cấu hình build, nên dùng tên tường minh thay vì phụ thuộc việc giữ tên tham số Java bằng `-parameters`.

## 6. Thêm @Param cho một object cũng thay đổi đường dẫn

Xét phiên bản có đúng một đối số nhưng được đặt tên:

```java
@SelectProvider(type = AccountSqlProvider.class, method = "findNamedFilter")
List<AccountRow> findNamedFilter(@Param("filter") AccountFilter filter);
```

Lúc này tham số đã được bọc theo tên `filter`. Một provider nhận map có thể đọc `parameters.get("filter")`, và SQL cần dùng:

```sql
WHERE status = #{filter.status}
```

Đó là điểm khác với ví dụ một JavaBean không `@Param` ở phần 3, vốn dùng `#{status}`.

Nếu provider nhận trực tiếp đối số đã được phân giải theo tên, chữ ký có thể là:

```java
public static String findNamedFilter(
        @Param("filter") AccountFilter criteria) {
    java.util.Objects.requireNonNull(criteria, "filter");
    return "SELECT id, email FROM app_account"
            + " WHERE status = #{filter.status} ORDER BY id";
}
```

Ví dụ này luôn có điều kiện trạng thái, nên hợp đồng thực tế còn cần yêu cầu `criteria.status` có giá trị nếu muốn so sánh bằng. Muốn hỗ trợ trạng thái tùy chọn, hãy dùng nhánh tạo SQL như các ví dụ trước; phép `= NULL` không tương đương `IS NULL` trong SQL.

## 7. Truyền collection nên đặt tên rõ ràng

Mapper:

```java
@SelectProvider(type = AccountSqlProvider.class, method = "findByIds")
List<AccountRow> findByIds(@Param("ids") List<Long> ids);
```

Provider nhận collection theo tên:

```java
public static String findByIds(@Param("ids") java.util.List<Long> ids) {
    String base = "SELECT id, email FROM app_account";
    if (ids == null || ids.isEmpty()) {
        return base + " WHERE 1 = 0";
    }

    java.util.StringJoiner items =
            new java.util.StringJoiner(", ", "(", ")");
    for (int index = 0; index < ids.size(); index++) {
        items.add("#{ids[" + index + "]}");
    }
    return base + " WHERE id IN " + items + " ORDER BY id";
}
```

Danh sách hai ID tạo hai đường dẫn bind:

```text
#{ids[0]}
#{ids[1]}
```

Vòng lặp ghép chỉ số do chương trình tạo, không ghép giá trị ID vào SQL. Các phần tử vẫn được lấy từ collection gốc lúc bind.

Một collection không có `@Param` có thể được MyBatis bọc bằng các tên như `collection`, `list` hoặc tên tương ứng theo loại và phiên bản. Không dựa vào những quy tắc ngầm đó nếu một tên `ids` tường minh giúp hợp đồng dễ hiểu hơn.

Ví dụ quy định `null` và collection rỗng trả kết quả rỗng. Nếu API yêu cầu coi `null` là lỗi, hãy kiểm tra và báo lỗi rõ. Không tạo `IN ()` hoặc bỏ điều kiện dẫn tới đọc toàn bảng.

Collection đầu vào cũng không nên bị sửa đồng thời trong lúc provider tạo SQL và MyBatis bind. Nếu số phần tử thay đổi giữa hai bước, số placeholder và phần tử thực tế có thể không còn khớp. Với dữ liệu do nhiều luồng chia sẻ, tạo snapshot phù hợp trước khi gọi mapper.

## 8. Một Map do ứng dụng truyền khác với map tham số MyBatis

Giả sử ứng dụng tự tạo:

```java
Map<String, Object> values = Map.of("status", "ACTIVE");
```

Có hai hợp đồng khác nhau:

| Chữ ký Mapper | Placeholder truy cập trạng thái |
| --- | --- |
| `find(Map<String, Object> values)` | `#{status}` |
| `find(@Param("values") Map<String, Object> values)` | `#{values.status}` |

Ở hàng thứ hai, một provider chỉ có tham số `Map<String, Object>` có thể đang nhận map wrapper do MyBatis tạo, trong đó `values` là map của ứng dụng. Không mặc định đó chính là map con ban đầu.

Cách đọc rõ ràng khi mapper đặt tên `values`:

```java
Map<?, ?> values = (Map<?, ?>) parameters.get("values");
Object status = values.get("status");
```

Nếu mapper không đặt tên và chỉ nhận trực tiếp map ứng dụng, provider có thể đọc `parameters.get("status")` theo cấu trúc đó.

Điều này cho thấy kiểu Java `Map` chưa đủ để mô tả hợp đồng. Cần biết map đang nằm ở gốc hay dưới một tên tham số.

## 9. Provider không bắt buộc nhận mọi giá trị bind

Một provider chỉ cần biết có bật bộ lọc hay không; những giá trị khác có thể chỉ xuất hiện trong placeholder.

Ví dụ mapper nhận `filter`, `limit` và `offset`. Provider có thể đọc filter để quyết định điều kiện rồi trả:

```sql
SELECT id, email
FROM app_account
WHERE status = #{filter.status}
ORDER BY id
LIMIT #{limit} OFFSET #{offset}
```

Provider không cần tự chuyển `limit` hoặc `offset` thành chuỗi. Nếu không dùng chúng để lựa chọn cấu trúc hoặc kiểm tra hợp đồng, provider có thể không cần đọc chúng.

Một provider không có đối số cũng có thể trả SQL tĩnh chứa placeholder hợp lệ từ mapper. Ngược lại, một provider nhận nhiều đối số không làm chúng tự xuất hiện trong SQL; chỉ placeholder hoặc cấu trúc được tạo ra mới ảnh hưởng statement.

Đừng tạo một map mới chỉ có những giá trị provider đã dùng rồi nghĩ MyBatis sẽ bind từ map mới đó. Giá trị trả về của provider là SQL; nó không phải API thay thế toàn bộ đối tượng tham số bằng một cấu trúc tùy ý.

## 10. ProviderContext là metadata, không phải dữ liệu nghiệp vụ

Có thể bổ sung `ProviderContext` vào chữ ký provider khi cần biết mapper hoặc database ID:

```java
public static String searchWithContext(
        @Param("filter") AccountFilter filter,
        @Param("limit") int limit,
        ProviderContext context) {
    // Có thể dùng context để lựa chọn cấu trúc SQL theo cấu hình.
    return buildNamedFilterSql(filter, limit);
}
```

Import:

```java
import org.apache.ibatis.builder.annotation.ProviderContext;
```

Mapper cần trỏ `method` đến `searchWithContext`, nhưng không phải thêm một đối số `ProviderContext` vào phương thức mà ứng dụng gọi. MyBatis cung cấp ngữ cảnh này cho provider.

Không viết `#{context.databaseId}` chỉ vì provider có biến tên `context`. Nó không phải tham số nghiệp vụ trong đối tượng đầu vào của Mapper.

Database ID trong context là metadata MyBatis đã xác định theo cấu hình. Nếu dùng nó để chọn dialect, cần kiểm thử từng giá trị được ứng dụng hỗ trợ. Nó không tự chuyển DataSource hoặc đảm bảo cùng một câu phân trang hoạt động trên mọi hệ quản trị.

## 11. Dữ liệu nullable, kiểu primitive và tác dụng phụ

### Null cần có ý nghĩa rõ

Phân biệt:

- Object filter không tồn tại.
- Object tồn tại nhưng một thuộc tính là `null`.
- Collection tồn tại nhưng rỗng.
- Giá trị rỗng như chuỗi `""`.

Chúng không tự mang cùng ý nghĩa. Provider nên tuân theo hợp đồng của command hoặc service, tránh mỗi nhánh tự chuẩn hóa khác nhau.

Nếu một đối số provider là primitive, MyBatis không thể truyền `null` vào nó. Chọn wrapper khi `null` là trạng thái hợp lệ; chọn primitive cùng validation khi giá trị bắt buộc phải tồn tại.

### Không sửa tham số khi tạo SQL

Provider nên đọc dữ liệu và tạo SQL bằng biến cục bộ. Không đổi trạng thái filter, không xóa phần tử list và không gắn thêm giá trị vào map gốc như một cách giao tiếp ẩn với bước bind.

Sửa dữ liệu có thể làm kết quả phụ thuộc thứ tự gọi, gây lỗi khi caller tái sử dụng object hoặc khi provider được gọi nhiều lần để tạo BoundSql. Với dữ liệu cần chuẩn hóa, thực hiện tại một ranh giới rõ ràng trước khi gọi mapper hoặc tạo một command mới.

## 12. Bảng đối chiếu đường dẫn tham số

| Đầu vào Mapper | Cấu trúc cần hình dung | Placeholder mẫu |
| --- | --- | --- |
| Một JavaBean, không `@Param` | JavaBean ở gốc | `#{status}` |
| Một JavaBean, `@Param("filter")` | Map chứa `filter` | `#{filter.status}` |
| Nhiều đối số có `@Param` | Map chứa các tên đã khai báo | `#{filter.status}`, `#{limit}` |
| Một map không `@Param` | Các entry map ở gốc | `#{status}` |
| Một map có `@Param("values")` | Map wrapper chứa map `values` | `#{values.status}` |
| List có `@Param("ids")` | Map chứa list `ids` | `#{ids[0]}` |

Bảng mô tả đường dẫn bind. Chữ ký provider có thể chọn nhận toàn bộ cấu trúc hoặc nhận các đối số được phân giải theo tên, nhưng không làm đường dẫn bind tự thay đổi.

## 13. Kiểm thử đúng ranh giới

### Kiểm thử trực tiếp provider

Ví dụ map tương ứng mapper có `@Param("filter")` và `@Param("limit")`:

```java
@Test
void providerUsesMapperParameterPaths() {
    AccountFilter filter = new AccountFilter("ACTIVE", "an@example.com");
    Map<String, Object> parameters = Map.of(
            "filter", filter,
            "limit", 20);

    String sql = AccountSqlProvider.search(parameters);

    assertTrue(sql.contains("#{filter.status}"));
    assertTrue(sql.contains("#{filter.email}"));
    assertTrue(sql.contains("#{limit}"));
    assertFalse(sql.contains("an@example.com"));
}
```

Đối với provider nhận từng đối số, một lời gọi Java trực tiếp chỉ kiểm tra logic tạo SQL. Nó không kiểm tra MyBatis có phân giải đúng `@Param` để truyền các đối số đó hay không.

### Kiểm thử tích hợp bằng Mapper thật

| Trường hợp | Điều cần xác nhận |
| --- | --- |
| JavaBean không `@Param` | Placeholder thuộc tính gốc bind đúng |
| JavaBean có tên | Đường dẫn `filter.property` hoạt động |
| Provider nhận map | Lấy đúng các khóa Mapper công khai |
| Provider nhận từng đối số có tên | Thứ tự provider khác mapper vẫn nhận đúng giá trị |
| List nhiều phần tử | Placeholder có chỉ số được bind đầy đủ |
| List rỗng hoặc null | Hành vi đúng hợp đồng đã chọn |
| Map ứng dụng có wrapper | Phân biệt đúng `status` với `values.status` |
| Null ở thuộc tính tùy chọn | SQL bỏ hoặc xử lý điều kiện đúng thiết kế |
| Đổi tên biến provider | Placeholder vẫn dùng hợp đồng tên của Mapper |

Nên dùng dữ liệu có giá trị khác nhau rõ ràng để phát hiện việc truyền nhầm đối số. Nếu hai bộ lọc đều nhận cùng một chuỗi, một lỗi đảo tham số có thể không bị nhận ra.

Kiểm thử mock mapper không đủ để xác nhận phần phân giải tham số của MyBatis. Ít nhất các dạng chữ ký provider thực sự dùng trong dự án cần có đường kiểm thử đi qua mapper proxy và cấu hình thật.

## 14. Chẩn đoán lỗi thường gặp

| Biểu hiện | Nguyên nhân nên kiểm tra |
| --- | --- |
| Không tìm thấy tham số `filter` | Mapper không có tên đó hoặc provider đang nhận cấu trúc khác dự kiến |
| Không tìm thấy getter cho `filter` | Dùng `filter.status` trong khi JavaBean đang ở gốc |
| `ClassCastException` khi đọc map | Cast sai wrapper hoặc nhầm map wrapper với map của ứng dụng |
| Không truyền được null vào provider | Đối số primitive nhưng dữ liệu thực tế nullable |
| SQL sinh ra đúng nhưng bind thất bại | Placeholder theo tên biến provider thay vì tên Mapper |
| Cùng provider lúc đúng lúc sai | Đầu vào hoặc builder dùng chung bị sửa giữa các lần gọi |
| Phương thức provider không được chọn đúng | Sai `method`, chữ ký không hỗ trợ hoặc overload gây mơ hồ |

Khi gặp lỗi, hãy ghi ra sơ đồ tham số mong đợi trước: object gốc là gì, có những tên nào, mỗi tên chứa kiểu nào. Đối chiếu sơ đồ đó với chữ ký Mapper, chữ ký provider và placeholder thường nhanh hơn việc thay tên ngẫu nhiên tới khi câu lệnh chạy được.

## 15. Những điểm cần nhớ

Tên tham số ở Mapper là hợp đồng cho statement. Provider nhận dữ liệu để tạo SQL, còn placeholder được MyBatis giải quyết từ cấu trúc đầu vào của Mapper. Hai bước không tự đổi tên cho nhau.

Với nhiều tham số, dùng `@Param` tường minh và chọn một chữ ký provider dễ kiểm tra: nhận map có tên hoặc nhận các đối số có tên tương ứng. Đặt quy tắc rõ cho null, collection rỗng và dữ liệu bắt buộc, giữ provider không có tác dụng phụ, rồi kiểm thử cả logic tạo SQL và đường gọi qua MyBatis thật.