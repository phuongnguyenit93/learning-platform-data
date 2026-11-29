# Sử dụng @SelectProvider

`@SelectProvider` cho phép một phương thức Java cung cấp SQL cho phương thức SELECT trong Mapper. Thay vì đặt toàn bộ câu SQL vào `@Select` hoặc Mapper XML, ta viết logic tạo SQL trong một lớp provider, rồi để MyBatis bind tham số và ánh xạ kết quả như bình thường.

Cơ chế này hữu ích khi hình dạng truy vấn phụ thuộc vào nhiều điều kiện đầu vào và việc biểu diễn các nhánh bằng Java giúp người đọc dễ theo dõi. Provider vẫn phải giữ ranh giới giữa cấu trúc SQL và dữ liệu: Java quyết định thêm điều kiện nào, còn giá trị phải được bind qua `#{...}`.

Bài học dùng Java 17 và ví dụ truy vấn tài khoản. Phân trang trong ví dụ dùng cú pháp PostgreSQL `LIMIT ... OFFSET ...`; nếu dùng hệ quản trị khác, cần thay phần SQL phụ thuộc dialect.

## 1. Provider làm gì trong chuỗi thực thi?

```mermaid
flowchart LR
    A[Gọi Mapper method] --> B[Tham số có tên]
    B --> C[Provider tạo chuỗi SQL]
    C --> D[MyBatis phân tích placeholder]
    B --> E[Bind giá trị bằng JDBC]
    D --> E
    E --> F[Thực thi SELECT]
    F --> G[Ánh xạ kết quả về Java]
```

Provider trả SQL, không trả dữ liệu truy vấn. Nó không tự mở `SqlSession`, không tự lấy connection và không thực thi thêm câu SELECT để hoàn thành công việc.

Ví dụ tối giản:

```java
public interface AccountMapper {
    @SelectProvider(type = AccountSqlProvider.class, method = "findById")
    AccountRow findById(@Param("id") Long id);
}
```

```java
public final class AccountSqlProvider {
    private AccountSqlProvider() {
    }

    public static String findById() {
        return "SELECT id, email FROM app_account WHERE id = #{id}";
    }
}
```

Provider không cần nhận tham số nếu hình dạng SQL không phụ thuộc giá trị. Placeholder `#{id}` vẫn được MyBatis giải quyết từ tham số của Mapper. Đây là điểm quan trọng: tham số mà provider dùng để quyết định SQL và tham số dùng để bind SQL liên quan với nhau, nhưng không phải mọi giá trị bind đều phải được đọc trong Java provider.

Trong ví dụ này, `AccountRow` cần là kiểu có thể được MyBatis ánh xạ từ các cột `id`, `email`, chẳng hạn một JavaBean có getter và setter tương ứng. Với truy vấn đơn giản như vậy, `@Select` thường gọn hơn; mục đích của ví dụ là làm rõ cơ chế.

## 2. Hai thuộc tính cần xác định rõ

```java
@SelectProvider(
    type = AccountSqlProvider.class,
    method = "search"
)
```

- `type` là lớp chứa phương thức tạo SQL.
- `method` là tên phương thức provider cần gọi.

Khai báo tường minh cả hai giúp tránh phụ thuộc vào các quy ước tự tìm phương thức khác nhau giữa cấu hình hoặc phiên bản. Các phiên bản MyBatis có thêm cơ chế phân giải provider, nhưng không cần dùng chúng để triển khai một truy vấn cơ bản.

Một phương thức provider nên có tên riêng, chữ ký rõ ràng và kiểu trả về `String` hoặc dạng chuỗi được phiên bản MyBatis hỗ trợ. Không overload nhiều phương thức provider cùng tên rồi trông đợi MyBatis chọn theo quy tắc overload Java thông thường.

Phương thức `public static` là lựa chọn đơn giản cho logic tạo SQL không có trạng thái. Nếu sử dụng phương thức instance, cần hiểu MyBatis tạo provider như thế nào; không mặc định provider là một Spring bean được inject dependency tự động.

## 3. Thiết kế ví dụ tìm kiếm

Giả sử bảng có các cột sau:

```text
app_account
  id
  email
  display_name
  status
  created_at
```

Nhu cầu truy vấn:

- Có thể lọc theo trạng thái.
- Có thể lọc tên bằng một mẫu LIKE.
- Chọn một trong hai thứ tự sắp xếp đã định nghĩa.
- Trả một trang kết quả với giới hạn và offset.

Ta không cho bên gọi gửi nguyên một đoạn `WHERE` hoặc `ORDER BY`. Đầu vào chỉ mô tả các lựa chọn mà ứng dụng hỗ trợ.

### 3.1. Kiểu sắp xếp

```java
package com.example.account;

public enum AccountSort {
    NEWEST,
    NAME
}
```

### 3.2. Tiêu chí tìm kiếm

```java
package com.example.account;

import java.util.Objects;

public final class AccountSearchCriteria {
    private final String status;
    private final String namePattern;
    private final AccountSort sort;

    public AccountSearchCriteria(
            String status,
            String namePattern,
            AccountSort sort) {
        this.status = status;
        this.namePattern = namePattern;
        this.sort = Objects.requireNonNull(sort, "sort");
    }

    public String getStatus() {
        return status;
    }

    public String getNamePattern() {
        return namePattern;
    }

    public AccountSort getSort() {
        return sort;
    }
}
```

Hợp đồng ví dụ quy định `null` ở `status` hoặc `namePattern` nghĩa là không áp dụng bộ lọc tương ứng. Chuỗi rỗng không tự có nghĩa là vắng mặt; tầng nhận yêu cầu cần chuẩn hóa nó theo hợp đồng API nếu muốn hành vi khác.

`namePattern` là mẫu LIKE, chẳng hạn `%An%`. Nếu người dùng nhập chuỗi nguyên văn và ứng dụng không muốn `%` hoặc `_` mang ý nghĩa wildcard, cần xử lý escape tương ứng với dialect. Placeholder bind không tự biến mẫu LIKE thành phép so sánh chuỗi nguyên văn.

### 3.3. Kiểu kết quả

```java
package com.example.account;

public class AccountSummary {
    private Long id;
    private String email;
    private String displayName;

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

    public String getDisplayName() {
        return displayName;
    }

    public void setDisplayName(String displayName) {
        this.displayName = displayName;
    }
}
```

## 4. Khai báo Mapper và giữ tên tham số nhất quán

```java
package com.example.account;

import java.util.List;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Result;
import org.apache.ibatis.annotations.Results;
import org.apache.ibatis.annotations.SelectProvider;

public interface AccountMapper {

    @SelectProvider(type = AccountSqlProvider.class, method = "search")
    @Results(id = "accountSummaryMap", value = {
        @Result(id = true, column = "id", property = "id"),
        @Result(column = "email", property = "email"),
        @Result(column = "display_name", property = "displayName")
    })
    List<AccountSummary> search(
            @Param("criteria") AccountSearchCriteria criteria,
            @Param("limit") int limit,
            @Param("offset") long offset);
}
```

Ba tên `criteria`, `limit`, `offset` tạo thành hợp đồng tham số. Trong provider, map tham số có các khóa tương ứng; trong SQL, các placeholder sử dụng đúng những tên đó:

```text
#{criteria.status}
#{criteria.namePattern}
#{limit}
#{offset}
```

Tên thuộc tính bên trong placeholder là tên Java, không phải tên cột. Chẳng hạn cột `display_name` được so sánh với giá trị từ `criteria.namePattern`.

`@SelectProvider` không thay thế result mapping. Ví dụ vẫn dùng `@Results` để ánh xạ `display_name` sang `displayName`; cũng có thể tham chiếu một map có tên bằng `@ResultMap`, kể cả map định nghĩa trong XML.

## 5. Tạo SQL bằng lớp SQL builder

MyBatis có lớp `org.apache.ibatis.jdbc.SQL` để hỗ trợ ghép các phần của câu lệnh. Đây là builder đi kèm MyBatis, không phải thư viện MyBatis Dynamic SQL riêng biệt.

```java
package com.example.account;

import java.util.Map;
import org.apache.ibatis.jdbc.SQL;

public final class AccountSqlProvider {
    private AccountSqlProvider() {
    }

    public static String search(Map<String, Object> parameters) {
        AccountSearchCriteria criteria =
                (AccountSearchCriteria) parameters.get("criteria");
        if (criteria == null) {
            throw new IllegalArgumentException("criteria is required");
        }

        SQL sql = new SQL()
                .SELECT("a.id, a.email, a.display_name")
                .FROM("app_account a");

        if (criteria.getStatus() != null) {
            sql.WHERE("a.status = #{criteria.status}");
        }
        if (criteria.getNamePattern() != null) {
            sql.WHERE("a.display_name LIKE #{criteria.namePattern}");
        }

        switch (criteria.getSort()) {
            case NAME -> sql.ORDER_BY("a.display_name ASC, a.id ASC");
            case NEWEST -> sql.ORDER_BY("a.created_at DESC, a.id DESC");
        }

        return sql.toString() + " LIMIT #{limit} OFFSET #{offset}";
    }
}
```

`WHERE` được thêm nhiều lần sẽ kết hợp các điều kiện theo cách builder hỗ trợ. Nếu có biểu thức hỗn hợp `AND` và `OR`, vẫn cần kiểm soát dấu ngoặc và nhóm logic đúng. Builder không biết ý nghĩa nghiệp vụ để sửa thứ tự ưu tiên thay người viết.

Hai điểm cốt lõi của provider này:

1. Java dùng giá trị đầu vào để quyết định có thêm một đoạn SQL cố định hay không.
2. Java không chèn trực tiếp giá trị `status`, `namePattern`, `limit` hoặc `offset` vào chuỗi SQL.

Ví dụ tiêu chí:

```java
AccountSearchCriteria criteria = new AccountSearchCriteria(
        "ACTIVE", "%An%", AccountSort.NAME);
```

tạo hình dạng SQL tương đương:

```sql
SELECT a.id, a.email, a.display_name
FROM app_account a
WHERE a.status = #{criteria.status}
  AND a.display_name LIKE #{criteria.namePattern}
ORDER BY a.display_name ASC, a.id ASC
LIMIT #{limit} OFFSET #{offset}
```

Sau khi MyBatis phân tích, các placeholder trở thành tham số JDBC. SQL provider trả về chưa phải chuỗi SQL đã gắn sẵn giá trị cuối cùng.

### Kiểm tra giới hạn ở ranh giới gọi

Tầng service có thể áp dụng hợp đồng phân trang trước khi gọi mapper:

```java
public List<AccountSummary> search(
        AccountSearchCriteria criteria, int limit, long offset) {
    Objects.requireNonNull(criteria, "criteria");
    if (limit < 1 || limit > 200) {
        throw new IllegalArgumentException("limit must be between 1 and 200");
    }
    if (offset < 0) {
        throw new IllegalArgumentException("offset must not be negative");
    }
    return accountMapper.search(criteria, limit, offset);
}
```

Nếu mapper có nhiều nơi gọi và cần tự bảo đảm các điều kiện đó, có thể đặt kiểm tra phù hợp ngay trong provider hoặc một lớp command chung. Điều quan trọng là xác định rõ ranh giới chịu trách nhiệm, không để mỗi chỗ tự hiểu một kiểu.

## 6. Những cách ghép SQL cần tránh

### 6.1. Chèn giá trị trực tiếp

```java
// Không dùng cho dữ liệu đầu vào.
return "SELECT id, email FROM app_account WHERE email = '"
        + email + "'";
```

Cách này trộn dữ liệu với cú pháp SQL, khiến việc xử lý dấu nháy và SQL injection trở thành trách nhiệm thủ công. Hãy trả placeholder:

```java
return "SELECT id, email FROM app_account WHERE email = #{email}";
```

Tương tự, `SQL.WHERE("email = '" + email + "'")` vẫn là ghép dữ liệu trực tiếp. SQL builder không tự làm an toàn một chuỗi đã được ghép sai.

### 6.2. Bind tên cột như một giá trị

```sql
ORDER BY #{sortColumn}
```

Placeholder bind biểu diễn giá trị, không biểu diễn định danh SQL. Nó không phải cách yêu cầu sắp xếp theo một tên cột được cung cấp trong tham số.

Trong ví dụ, `AccountSort` được chuyển thành một trong hai đoạn `ORDER BY` cố định. Nếu dùng một danh sách lựa chọn khác, vẫn cần ánh xạ sang các định danh hoặc biểu thức do ứng dụng kiểm soát.

### 6.3. Đổi tên tham số chỉ ở một nơi

Nếu mapper đổi từ `@Param("criteria")` sang `@Param("filter")`, các tham chiếu sau cũng phải được cập nhật:

- `parameters.get("criteria")` trong provider.
- `#{criteria.status}` và các đường dẫn liên quan trong SQL.
- Các kiểm thử dựng map tham số để gọi trực tiếp provider.

Một provider tạo chuỗi thành công vẫn có thể tạo SQL chứa placeholder sai tên. Lỗi đó chỉ được phát hiện khi MyBatis giải quyết hoặc bind tham số.

## 7. Danh sách tham số và đầu vào rỗng

Một nhu cầu khác là tạo câu `IN (...)` theo số phần tử đầu vào. Có thể tạo các placeholder theo chỉ số, trong khi vẫn bind từng giá trị qua MyBatis.

Thêm phương thức vào Mapper:

```java
@SelectProvider(type = AccountSqlProvider.class, method = "findByIds")
@ResultMap("accountSummaryMap")
List<AccountSummary> findByIds(@Param("ids") List<Long> ids);
```

Cần import `org.apache.ibatis.annotations.ResultMap`. Provider tương ứng:

```java
public static String findByIds(Map<String, Object> parameters) {
    Object value = parameters.get("ids");
    String baseSql = "SELECT id, email, display_name FROM app_account";

    if (value == null) {
        return baseSql + " WHERE 1 = 0";
    }
    if (!(value instanceof java.util.List<?> ids)) {
        throw new IllegalArgumentException("ids must be a List");
    }
    if (ids.isEmpty()) {
        return baseSql + " WHERE 1 = 0";
    }

    java.util.StringJoiner placeholders =
            new java.util.StringJoiner(", ", "(", ")");
    for (int index = 0; index < ids.size(); index++) {
        placeholders.add("#{ids[" + index + "]}");
    }
    return baseSql + " WHERE id IN " + placeholders + " ORDER BY id";
}
```

Với ba ID, chuỗi được tạo là:

```sql
SELECT id, email, display_name
FROM app_account
WHERE id IN (#{ids[0]}, #{ids[1]}, #{ids[2]})
ORDER BY id
```

Phần ghép bằng Java chỉ gồm số chỉ mục do vòng lặp tạo, không gồm giá trị ID. MyBatis lấy giá trị thật từ danh sách ban đầu khi bind.

Ví dụ quy định `null` hoặc danh sách rỗng nghĩa là không có hàng phù hợp. Không tạo `IN ()` và không bỏ hẳn điều kiện để vô tình trả toàn bảng. Nếu API muốn coi `null` là lỗi thay vì kết quả rỗng, hãy thay hợp đồng một cách rõ ràng.

`IN` không đảm bảo thứ tự kết quả giống thứ tự ID đầu vào; ví dụ đã chủ động sắp xếp theo ID. Với danh sách lớn, kiểm tra giới hạn số bind parameter và kích thước statement của hệ quản trị. Có thể cần chia lô hoặc đổi chiến lược truy vấn.

## 8. Chữ ký provider và tên tham số

Provider có thể được thiết kế theo nhiều chữ ký mà MyBatis hỗ trợ. Với mapper có nhiều tham số được đặt tên, một phương thức nhận `Map<String, Object>` là cách thể hiện trực tiếp và dễ quan sát hợp đồng.

Một số điều cần giữ rõ:

| Tình huống | Cách tiếp cận dễ kiểm soát |
| --- | --- |
| SQL không phụ thuộc đầu vào | Provider không nhận tham số, nhưng SQL vẫn chứa placeholder |
| Một JavaBean không đặt tên | Có thể dùng chữ ký provider tương thích và placeholder theo thuộc tính gốc |
| Nhiều tham số có `@Param` | Nhận map và dùng đúng các tên được khai báo |
| Cần metadata của mapper | Thêm `ProviderContext` theo chữ ký được MyBatis hỗ trợ |

Không mặc định rằng `parameters.get("status")` sẽ tìm thấy `criteria.status`. Đó là hai cấp khác nhau: map chứa `criteria`, còn `status` là thuộc tính bên trong object criteria.

Cũng không phụ thuộc vào các khóa tổng quát như `param1` hoặc `arg0` trong code provider. `@Param` có tên có ý nghĩa giúp việc đổi thứ tự tham số ít gây ảnh hưởng ngoài dự kiến.

Nếu chọn chữ ký khác, hãy kiểm thử bằng mapper thật thay vì chỉ gọi Java trực tiếp. Một lời gọi trực tiếp có thể bỏ qua cơ chế phân giải tham số mà MyBatis thực sự sử dụng.

## 9. ProviderContext khi cần thông tin ngữ cảnh

`ProviderContext` thuộc `org.apache.ibatis.builder.annotation`. Nó cung cấp metadata như kiểu mapper, phương thức mapper và database ID ở phiên bản hỗ trợ tương ứng.

Ví dụ chữ ký:

```java
public static String search(
        Map<String, Object> parameters,
        ProviderContext context) {
    // Sinh SQL dựa trên parameters và metadata nếu thực sự cần.
    // Không mở connection hoặc thực thi SQL ở đây.
    return buildSearchSql(parameters);
}
```

Đây là một phương án thay thế chữ ký của phương thức `search`, không phải overload cần thêm bên cạnh phương thức cùng tên trong ví dụ trước. `buildSearchSql` đại diện cho logic tạo SQL đã được tách thành helper trong thiết kế đó.

Database ID là giá trị đã được cấu hình hoặc phân giải cho MyBatis; nó không tự cung cấp mọi chi tiết dialect và không tự đổi kết nối. Nếu dùng ngữ cảnh để chọn cú pháp phân trang theo hệ quản trị, cần có nhánh được kiểm thử cho từng database ID mà ứng dụng hỗ trợ.

Không nên dùng metadata để xây tên bảng hoặc cột theo suy đoán từ tên phương thức khi một khai báo tường minh sẽ dễ đọc hơn.

## 10. Vòng đời, trạng thái và giao dịch

Provider có thể được gọi khi MyBatis cần tạo SQL cho lần thực thi với bộ tham số cụ thể. Không xem nó là một hàm chỉ chạy một lần lúc ứng dụng khởi động.

Một provider nên:

- Tạo builder hoặc biến cục bộ mới cho mỗi lần gọi.
- Không giữ một `StringBuilder` hoặc `SQL` mutable dùng chung giữa các request.
- Không sửa object đầu vào chỉ để tạo SQL.
- Không truy cập service nghiệp vụ, gửi message hoặc ghi dữ liệu.
- Không phụ thuộc vào thứ tự gọi giữa các mapper method.

Những quy tắc này giúp provider hoạt động nhất quán khi ứng dụng gọi mapper đồng thời. Dùng `static` không có nghĩa mọi biến bên trong phải là trạng thái dùng chung; builder cục bộ vẫn thuộc riêng một lần gọi.

Giao dịch tiếp tục do `SqlSession` hoặc tích hợp như MyBatis-Spring quản lý. `@SelectProvider` không tạo ranh giới giao dịch mới. Nếu một nghiệp vụ gồm nhiều lần đọc cần cùng snapshot, thiết kế giao dịch và mức cô lập tại tầng điều phối phù hợp.

## 11. SQL provider và language driver

Chuỗi provider trả về còn được MyBatis xử lý để tạo SQL source và bind tham số. Với language driver phù hợp, provider cũng có thể trả một đoạn `<script>` chứa các phần tử SQL động.

Tuy nhiên, không nhất thiết phải kết hợp cả nhánh Java và nhiều nhánh XML trong cùng provider. Nếu các điều kiện đã được quyết định rõ bằng Java, trả SQL chứa placeholder thường dễ kiểm tra hơn.

Khi sử dụng `<script>`, cần tuân theo cú pháp của language driver, bao gồm cách escape ký tự XML nếu có. Không đặt raw XML động vào chuỗi rồi giả định mọi cấu hình driver sẽ phân tích giống nhau.

Việc lựa chọn provider nên giúp cấu trúc rõ hơn. Nếu nó chỉ chuyển một khối XML dài thành một chuỗi Java dài, hãy cân nhắc giữ truy vấn ở Mapper XML.

## 12. Kiểm thử theo hai lớp

### 12.1. Kiểm thử hàm tạo SQL

Provider không thực thi JDBC nên có thể gọi trực tiếp để kiểm tra hình dạng SQL. Ví dụ với JUnit 5:

```java
@Test
void searchKeepsValuesAsPlaceholders() {
    AccountSearchCriteria criteria = new AccountSearchCriteria(
            "ACTIVE", "%An%", AccountSort.NAME);

    Map<String, Object> parameters = Map.of(
            "criteria", criteria,
            "limit", 20,
            "offset", 0L);

    String sql = AccountSqlProvider.search(parameters);

    assertTrue(sql.contains("#{criteria.status}"));
    assertTrue(sql.contains("#{criteria.namePattern}"));
    assertTrue(sql.contains("#{limit}"));
    assertFalse(sql.contains("ACTIVE"));
    assertFalse(sql.contains("%An%"));
}
```

Các trường hợp nên bao phủ là không có bộ lọc, từng bộ lọc riêng, nhiều bộ lọc cùng có mặt, mỗi kiểu sắp xếp, danh sách rỗng và danh sách nhiều phần tử.

Có thể chuẩn hóa khoảng trắng khi so sánh hình dạng SQL để tránh kiểm thử chỉ thất bại vì builder xuống dòng khác. Không chuẩn hóa tới mức làm mất các dấu ngoặc hoặc toán tử có ý nghĩa.

Một kiểm tra hữu ích khác là thay giá trị tìm kiếm bằng chuỗi có dấu nháy rồi xác nhận SQL vẫn giữ nguyên hình dạng và dùng placeholder. Nó phát hiện việc vô tình ghép giá trị vào SQL ở tầng provider.

### 12.2. Kiểm thử mapper thật

Kiểm thử chuỗi không chứng minh MyBatis bind đúng tham số hoặc cơ sở dữ liệu chấp nhận SQL. Cần thêm kiểm thử tích hợp:

| Trường hợp | Điều cần xác nhận |
| --- | --- |
| Lọc trạng thái và tên | Chỉ trả hàng phù hợp, đủ thuộc tính |
| Không có bộ lọc | Hành vi toàn bộ tập dữ liệu có phân trang đúng hợp đồng |
| Sắp xếp theo tên | Thứ tự đúng và ổn định khi tên trùng nhau |
| Phân trang | Limit và offset được bind đúng kiểu, không chồng lấn ngoài thiết kế |
| Danh sách ID rỗng | Kết quả rỗng, không đọc toàn bảng |
| ID có nhiều phần tử | Placeholder chỉ số được phân giải đúng |
| Giá trị chứa dấu nháy | Được coi là dữ liệu, không đổi cấu trúc SQL |
| Không có kết quả | Trả danh sách rỗng theo hợp đồng Mapper |

Khi dùng nhiều dialect, kiểm thử các nhánh SQL tương ứng trên môi trường phù hợp. Một cơ sở dữ liệu thay thế trong test không tự bảo đảm câu phân trang hoặc kiểu dữ liệu sẽ hoạt động giống hệ quản trị triển khai.

## 13. Chẩn đoán lỗi thường gặp

| Biểu hiện | Nguyên nhân có thể có |
| --- | --- |
| Không tìm được phương thức provider | Sai `type`, sai `method`, phương thức không phù hợp hoặc overload gây mơ hồ |
| SQL được tạo nhưng bind thất bại | Placeholder dùng tên khác `@Param`, hoặc đường dẫn property sai |
| `ClassCastException` trong provider | Giả định sai kiểu object ở map tham số |
| Lỗi SQL khi danh sách rỗng | Tạo `IN ()` hoặc thiếu biểu thức sau `IN` |
| Kết quả thiếu thuộc tính | Alias và result mapping không tương thích |
| Giá trị người dùng xuất hiện trực tiếp trong SQL | Provider đang nối dữ liệu thay vì trả placeholder |
| Lúc đúng lúc sai khi tải cao | Dùng chung builder mutable hoặc sửa trạng thái giữa các lần gọi |
| SQL đúng nhưng truy vấn chậm | Vấn đề execution plan, index, số hàng đọc hoặc hình dạng điều kiện |

Khi cần chẩn đoán, quan sát cả SQL cuối cùng và danh sách tham số bind theo cấu hình log thích hợp của ứng dụng. Đừng chỉ in chuỗi provider rồi kết luận hệ thống đã bind đúng mọi giá trị.

## 14. Các điểm cần nhớ

`@SelectProvider` chuyển trách nhiệm tạo cấu trúc SQL sang một phương thức Java, còn MyBatis vẫn đảm nhiệm phân tích placeholder, bind tham số và ánh xạ kết quả. Hợp đồng tên tham số phải nhất quán giữa Mapper, provider và chuỗi SQL trả về.

Hãy giữ provider thuần về tạo SQL, sử dụng các đoạn cấu trúc do ứng dụng kiểm soát, bind dữ liệu bằng `#{...}`, quy định rõ đầu vào rỗng và kiểm thử cả chuỗi SQL lẫn mapper thật. Khi các nhánh Java giúp diễn đạt truy vấn rõ hơn, provider là lựa chọn hữu ích; khi XML thể hiện mapping hoặc SQL động dễ đọc hơn, có thể dùng XML trong cùng module.