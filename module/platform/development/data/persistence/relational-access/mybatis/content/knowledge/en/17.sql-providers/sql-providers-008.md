# Giữ phương thức provider dễ kiểm thử và ít tác dụng phụ

Một SQL provider tốt nhận dữ liệu đầu vào, chọn các đoạn cấu trúc SQL phù hợp và trả một chuỗi có placeholder. Khi provider đồng thời đọc cơ sở dữ liệu, lấy trạng thái request từ biến toàn cục, sửa command hoặc giữ builder dùng chung, một thao tác vốn đơn giản sẽ khó kiểm thử và khó dự đoán khi chạy đồng thời.

Trong MyBatis, nên xem provider là ranh giới tạo SQL. Các quyết định nghiệp vụ và chuẩn bị dữ liệu nằm ở tầng gọi; thực thi JDBC, giao dịch và ánh xạ kết quả nằm ở MyBatis cùng cơ chế tích hợp. Sự phân chia này giúp kiểm thử phần tạo SQL mà không cần dựng toàn bộ ứng dụng, đồng thời vẫn giữ các kiểm thử tích hợp cần thiết cho đường thực thi thật.

## 1. Tác dụng phụ trong provider là gì?

Tác dụng phụ là thay đổi hoặc tương tác ngoài giá trị trả về của hàm. Trong provider, các ví dụ thường gặp là sửa object đầu vào, ghi trạng thái vào biến static, gọi repository khác hoặc phát sinh một truy vấn phụ.

| Hành vi | Hệ quả dễ gặp |
| --- | --- |
| Xóa phần tử khỏi danh sách đầu vào | MyBatis bind trên dữ liệu đã bị thay đổi ngoài dự kiến |
| Sửa trường của command | Lần gọi tiếp theo có thể tạo truy vấn khác dù caller không chủ động đổi dữ liệu |
| Dùng một `SQL` builder static | Điều kiện của request trước lọt sang request sau hoặc xảy ra race condition |
| Đọc thời gian hệ thống trong lúc tạo SQL | SQL phụ thuộc một đầu vào ẩn, kiểm thử khó ổn định |
| Gọi cơ sở dữ liệu để tra cứu trước | Số truy vấn, giao dịch và lỗi không còn thể hiện rõ ở mapper |
| Dựa vào biến context có thể thay đổi | Kết quả phụ thuộc môi trường gọi, khó tái hiện ngoài request thật |

Một hàm tạo SQL lý tưởng có tính xác định: cùng dữ liệu đầu vào liên quan đến cấu trúc thì tạo cùng SQL. Nó không làm thay đổi dữ liệu mà MyBatis sẽ dùng để bind sau đó.

Tính xác định của chuỗi SQL không có nghĩa kết quả SELECT luôn giống nhau. Dữ liệu cơ sở dữ liệu và transaction isolation vẫn quyết định nội dung đọc được. Ở đây ta đang kiểm soát phần tạo statement, không biến truy vấn thành một phép tính không phụ thuộc dữ liệu.

## 2. Tách adapter MyBatis khỏi logic tạo SQL

Phương thức provider có thể cần nhận `Map<String, Object>` vì đó là cấu trúc tham số mapper công khai. Phần kiểm tra kiểu và lấy các entry nên nhỏ, rồi chuyển sang một helper có đối số rõ ràng.

```mermaid
flowchart LR
    A[Tham số Mapper] --> B[Adapter provider]
    B --> C[Kiểm tra và lấy dữ liệu]
    C --> D[Hàm tạo SQL]
    D --> E[Chuỗi SQL có placeholder]
    E --> F[MyBatis tạo BoundSql và bind]
```

Lợi ích của cách tách này:

- Kiểm thử logic không cần dựng map cho mọi tình huống nghiệp vụ.
- Hợp đồng placeholder vẫn được kiểm tra ở lớp adapter và BoundSql.
- Không để các phép cast lan khắp những nhánh tạo SQL.
- Dễ thấy provider đang phụ thuộc chính xác vào dữ liệu nào.

Không cần tạo nhiều lớp chỉ cho một câu SELECT một dòng. Tách khi nó giúp làm rõ hai trách nhiệm thực sự tồn tại.

## 3. Ví dụ một provider không giữ trạng thái

Ví dụ sử dụng Java 17, bảng `app_account` có các cột `id`, `email`, `status`, `created_at`. Phân trang dùng `LIMIT` như PostgreSQL; với dialect khác cần điều chỉnh phần đó.

### 3.1. Tiêu chí tìm kiếm chỉ đọc

```java
package com.example.account;

public enum AccountSort {
    ID_ASC,
    NEWEST
}
```

```java
package com.example.account;

import java.util.Objects;

public final class AccountQuery {
    private final String status;
    private final String emailPattern;
    private final AccountSort sort;

    public AccountQuery(
            String status,
            String emailPattern,
            AccountSort sort) {
        this.status = status;
        this.emailPattern = emailPattern;
        this.sort = Objects.requireNonNull(sort, "sort");
    }

    public String getStatus() {
        return status;
    }

    public String getEmailPattern() {
        return emailPattern;
    }

    public AccountSort getSort() {
        return sort;
    }
}
```

`null` ở một bộ lọc nghĩa là không áp dụng điều kiện đó. Chuỗi rỗng có ý nghĩa riêng; tầng nhận yêu cầu có thể chuẩn hóa trước khi tạo `AccountQuery` nếu API quy định như vậy.

`emailPattern` là mẫu LIKE đã được chuẩn bị. Nếu nghiệp vụ tìm nguyên văn thay vì cho phép wildcard, cần xử lý escape theo dialect trước hoặc chọn một phép so sánh khác phù hợp.

### 3.2. Mapper công khai tên tham số

```java
public interface AccountMapper {
    @SelectProvider(type = AccountSqlProvider.class, method = "search")
    List<AccountRow> search(
            @Param("query") AccountQuery query,
            @Param("limit") int limit);
}
```

`@SelectProvider` và `@Param` thuộc `org.apache.ibatis.annotations`; `List` thuộc `java.util`. Trong ví dụ, `AccountRow` là JavaBean có thuộc tính `id`, `email` tương ứng các cột trả về.

### 3.3. Adapter và helper tạo SQL

```java
package com.example.account;

import java.util.Map;
import java.util.Objects;
import org.apache.ibatis.jdbc.SQL;

public final class AccountSqlProvider {
    private AccountSqlProvider() {
    }

    public static String search(Map<String, Object> parameters) {
        Objects.requireNonNull(parameters, "parameters");

        Object queryValue = parameters.get("query");
        Object limitValue = parameters.get("limit");
        if (!(queryValue instanceof AccountQuery query)) {
            throw new IllegalArgumentException("query must be an AccountQuery");
        }
        if (!(limitValue instanceof Integer limit)) {
            throw new IllegalArgumentException("limit must be an Integer");
        }

        return buildSearchSql(query, limit);
    }

    static String buildSearchSql(AccountQuery query, int limit) {
        Objects.requireNonNull(query, "query");
        if (limit < 1 || limit > 200) {
            throw new IllegalArgumentException("limit must be between 1 and 200");
        }

        SQL sql = new SQL()
                .SELECT("a.id, a.email")
                .FROM("app_account a");

        if (query.getStatus() != null) {
            sql.WHERE("a.status = #{query.status}");
        }
        if (query.getEmailPattern() != null) {
            sql.WHERE("a.email LIKE #{query.emailPattern}");
        }

        switch (query.getSort()) {
            case ID_ASC -> sql.ORDER_BY("a.id ASC");
            case NEWEST -> sql.ORDER_BY("a.created_at DESC, a.id DESC");
        }
        return sql.toString() + " LIMIT #{limit}";
    }
}
```

Builder được tạo mới trong mỗi lần gọi. Đầu vào không bị sửa. Giá trị `status`, `emailPattern` và `limit` không bị chèn vào SQL.

Helper nhận đối số có kiểu, nhưng placeholder vẫn dùng tên do mapper công khai: `query` và `limit`. Nếu đổi tên mapper thành `@Param("filter")`, cần sửa đường dẫn tương ứng; tên biến cục bộ trong helper không tự thay đổi hợp đồng bind.

Phương thức package-private `buildSearchSql` cho phép kiểm thử cùng package mà không cần công khai nó như một API ứng dụng. Có thể dùng một lớp hỗ trợ riêng nếu logic đủ lớn, nhưng không cần tạo abstraction chỉ để bọc lại một lần gọi builder.

## 4. Không dùng builder mutable dùng chung

Ví dụ có vấn đề:

```java
private static final SQL SHARED_SQL = new SQL()
        .SELECT("id, email")
        .FROM("app_account");

public static String search(Map<String, Object> parameters) {
    SHARED_SQL.WHERE("status = #{query.status}");
    return SHARED_SQL.toString();
}
```

`final` chỉ ngăn gán lại tham chiếu `SHARED_SQL`. Nó không làm builder bất biến. Các điều kiện tích lũy qua nhiều lần gọi, và nhiều luồng có thể sửa cùng object.

Không khắc phục bằng cách xóa bớt trạng thái ở cuối phương thức hoặc bọc toàn bộ provider trong một khóa đồng bộ. Cách đơn giản là tạo builder cục bộ; chi phí tạo một object nhỏ thường không phải nút thắt so với truy cập cơ sở dữ liệu.

Các hằng số chuỗi bất biến, tên cột cố định hoặc cấu hình chỉ đọc có thể dùng chung. Vấn đề là trạng thái thay đổi theo request, không phải mọi trường `static` đều sai.

## 5. Không sửa dữ liệu đầu vào trong lúc tạo SQL

Giả sử mapper nhận `@Param("ids") List<Long> ids`. Provider tạo `#{ids[0]}`, `#{ids[1]}` theo số phần tử rồi xóa các phần tử không hợp lệ trong chính list đó. Khi MyBatis bind, số lượng và chỉ số có thể không còn khớp SQL vừa tạo.

Tương tự, nếu provider sửa `query.status` thành một giá trị khác sau khi đã chọn nhánh SQL, giá trị bind thực tế có thể khác dữ liệu mà caller nghĩ mình gửi vào.

Một ranh giới rõ hơn là:

1. Tầng tiếp nhận yêu cầu kiểm tra và chuẩn hóa dữ liệu.
2. Tạo command hoặc tiêu chí tìm kiếm riêng cho lần gọi.
3. Provider chỉ đọc command để tạo cấu trúc SQL.
4. MyBatis bind từ command không bị thay đổi trong quá trình thực thi.

Nếu command chứa collection cần bất biến, sao chép phòng vệ ở thời điểm tạo command:

```java
public final class IdQuery {
    private final List<Long> ids;

    public IdQuery(List<Long> ids) {
        this.ids = List.copyOf(ids);
    }

    public List<Long> getIds() {
        return ids;
    }
}
```

`List.copyOf` không chấp nhận collection hoặc phần tử `null`. Đây là một hợp đồng hợp lý nếu các ID bắt buộc hợp lệ; nếu API có quy tắc khác, cần diễn đạt quy tắc đó rõ ràng. Bản sao này bảo vệ collection, không tự làm bất biến các phần tử mutable nói chung.

## 6. Đưa thời gian và ngữ cảnh thành đầu vào rõ ràng

Một provider tự gọi `Instant.now()` rồi ghép timestamp vào SQL vừa có đầu vào ẩn vừa làm giá trị trở thành một phần của chuỗi.

Nếu nghiệp vụ cần “lấy tài khoản được tạo trước thời điểm chốt”, hãy xác định thời điểm đó ở tầng điều phối rồi đưa vào command:

```text
SnapshotQuery
  status
  createdBefore
```

Provider chỉ thêm điều kiện cố định khi có thời điểm chốt:

```sql
created_at < #{query.createdBefore}
```

Giá trị thời gian được bind riêng. Kiểm thử có thể dùng một thời điểm cố định, còn ứng dụng có thể lấy thời gian từ `Clock` tại một ranh giới được quản lý.

Nếu nghiệp vụ thật sự cần thời gian hiện tại của cơ sở dữ liệu, sử dụng một biểu thức SQL thích hợp như `CURRENT_TIMESTAMP` có thể là chủ đích đúng. Điều cần tránh là một sự phụ thuộc thời gian ẩn hoặc việc chèn giá trị do provider tự tạo mà không có hợp đồng rõ ràng.

Tương tự với tenant, vùng dữ liệu hoặc danh tính nghiệp vụ: truyền phạm vi cần truy vấn qua command hoặc tham số có tên thay vì buộc provider truy cập một ThreadLocal ẩn. Tầng gọi chịu trách nhiệm xác định phạm vi hợp lệ; provider chịu trách nhiệm thể hiện điều kiện bắt buộc của hợp đồng đó trong SQL.

## 7. Không thực thi truy vấn phụ trong provider

Ví dụ provider gọi một mapper khác để tra ID rồi dùng ID đó tạo SQL sẽ tạo ra các vấn đề:

- Một lời gọi SELECT bên ngoài có thể thực chất gửi nhiều statement.
- Ranh giới giao dịch và session của truy vấn phụ trở nên khó theo dõi.
- Kiểm thử tạo SQL phải dựng repository hoặc cơ sở dữ liệu.
- Có thể phát sinh vòng gọi hoặc phụ thuộc khó phân giải.

Nếu cần dữ liệu tra cứu trước, service có thể điều phối các bước công khai, hoặc SQL có thể sử dụng JOIN, subquery hay CTE phù hợp. Chọn cách nào tùy nghiệp vụ và hiệu năng, nhưng việc truy cập dữ liệu phải hiện rõ trong thiết kế.

Provider không phải nơi gửi email, phát event hay ghi audit cho một câu truy vấn. Những thao tác đó thuộc luồng nghiệp vụ hoặc hạ tầng quan sát được thiết kế riêng, với thời điểm thành công và thất bại rõ ràng.

## 8. Kiểm thử logic SQL theo các thuộc tính có ý nghĩa

Không cần dựng toàn bộ Spring context để kiểm thử một hàm tạo chuỗi. Có thể gọi helper bằng dữ liệu đại diện và kiểm tra hợp đồng quan trọng.

### 8.1. Giá trị đầu vào không trở thành cấu trúc SQL

```java
@Test
void valuesRemainBoundParameters() {
    AccountQuery query = new AccountQuery(
            "ACTIVE", "%a' OR 1=1 --%", AccountSort.ID_ASC);

    String sql = AccountSqlProvider.buildSearchSql(query, 20);

    assertTrue(sql.contains("#{query.status}"));
    assertTrue(sql.contains("#{query.emailPattern}"));
    assertTrue(sql.contains("#{limit}"));
    assertFalse(sql.contains("ACTIVE"));
    assertFalse(sql.contains("OR 1=1"));
}
```

Kiểm tra này phát hiện việc nối giá trị vào chuỗi trong provider. Nó không thay thế kiểm thử bind qua MyBatis, nhưng có mục tiêu rõ hơn một phép so sánh toàn bộ chuỗi chỉ phản chiếu lại implementation.

### 8.2. Điều kiện không rò rỉ giữa các lần gọi

```java
@Test
void oneCallDoesNotLeakPredicatesIntoTheNext() {
    AccountQuery withStatus = new AccountQuery(
            "ACTIVE", null, AccountSort.ID_ASC);
    AccountQuery withoutFilters = new AccountQuery(
            null, null, AccountSort.ID_ASC);

    String first = AccountSqlProvider.buildSearchSql(withStatus, 20);
    String second = AccountSqlProvider.buildSearchSql(withoutFilters, 20);

    assertTrue(first.contains("#{query.status}"));
    assertFalse(second.contains("#{query.status}"));
    assertFalse(second.contains("#{query.emailPattern}"));
}
```

Đây là một ca kiểm tra có ích cho lỗi builder hoặc danh sách điều kiện bị dùng chung. Có thể bổ sung kiểm tra gọi lặp với cùng đầu vào cho kết quả SQL giống nhau nếu provider có nhiều nhánh.

### 8.3. Kiểm tra hợp đồng đầu vào

```java
@Test
void rejectsAnInvalidLimit() {
    AccountQuery query = new AccountQuery(
            null, null, AccountSort.ID_ASC);

    assertThrows(IllegalArgumentException.class,
            () -> AccountSqlProvider.buildSearchSql(query, 0));
}
```

Các bộ lọc tùy chọn, danh sách rỗng và mỗi lựa chọn sắp xếp cần được kiểm tra theo ranh giới mà chúng thay đổi cấu trúc SQL. Không cần kiểm tra hàng chục giá trị trạng thái khác nhau nếu chúng đều dùng cùng placeholder và không thay đổi nhánh.

## 9. Kiểm thử BoundSql mà chưa cần JDBC

Gọi trực tiếp helper không xác nhận MyBatis tìm đúng provider, truyền đúng map hoặc phân tích đúng placeholder. Có thể thêm kiểm tra ở mức `Configuration` và `MappedStatement` mà chưa cần kết nối cơ sở dữ liệu.

Ví dụ các lớp được đặt trong package `com.example.account` và mapper được định nghĩa như phần 3:

```java
@Test
void mapperResolvesProviderAndParameterPaths() {
    Configuration configuration = new Configuration();
    configuration.addMapper(AccountMapper.class);

    MappedStatement statement = configuration.getMappedStatement(
            "com.example.account.AccountMapper.search");

    Map<String, Object> parameters = Map.of(
            "query", new AccountQuery(
                    "ACTIVE", "%an%", AccountSort.ID_ASC),
            "limit", 20);

    BoundSql boundSql = statement.getBoundSql(parameters);
    List<String> properties = boundSql.getParameterMappings().stream()
            .map(ParameterMapping::getProperty)
            .toList();

    assertEquals(List.of(
            "query.status", "query.emailPattern", "limit"), properties);
    assertFalse(boundSql.getSql().contains("#{"));
    assertTrue(boundSql.getSql().contains("?"));
}
```

Các kiểu bổ sung thuộc:

```java
import org.apache.ibatis.session.Configuration;
import org.apache.ibatis.mapping.MappedStatement;
import org.apache.ibatis.mapping.BoundSql;
import org.apache.ibatis.mapping.ParameterMapping;
```

Kiểm tra này xác nhận đường khai báo provider và đường dẫn tham số đã được MyBatis phân tích theo cấu hình đang dùng. Map tự dựng phải phản ánh đúng tên mà mapper công khai bằng `@Param`.

Nó chưa chứng minh JDBC driver nhận được giá trị đúng hoặc SQL chạy được trên dialect mục tiêu. Cũng chưa thay thế kiểm thử gọi qua mapper proxy, vì mapper proxy còn tham gia tạo đối tượng tham số từ lời gọi Java thật.

## 10. Kiểm thử tích hợp cho phần provider không thể chứng minh

Những hành vi cần cơ sở dữ liệu hoặc đường thực thi thực tế gồm:

| Hành vi | Vì sao kiểm thử chuỗi chưa đủ |
| --- | --- |
| Kiểu dữ liệu JDBC | Placeholder đúng tên vẫn có thể gặp kiểu hoặc TypeHandler không phù hợp |
| Cú pháp phân trang | `LIMIT` hợp lệ ở dialect này chưa chắc hợp lệ ở dialect khác |
| Ngữ nghĩa `NULL` | Một chuỗi có `= #{value}` không bảo đảm đúng ý nghĩa khi giá trị là null |
| LIKE và collation | Wildcard, chữ hoa/thường và dấu phụ thuộc cách truy vấn cùng cơ sở dữ liệu |
| Thứ tự kết quả | SQL cần tiêu chí đủ ổn định với dữ liệu có khóa sắp xếp trùng |
| Ánh xạ object | Cột, alias, constructor hoặc setter vẫn có thể cấu hình sai |
| Giao dịch | Snapshot và các lần đọc liên quan không được quyết định bởi provider |
| Hiệu năng | SQL đúng cú pháp vẫn có thể scan quá nhiều hàng hoặc có execution plan kém |

Một tập kiểm thử hợp lý có thể gồm nhiều kiểm tra hàm tạo SQL chạy nhanh, một số kiểm tra BoundSql cho hợp đồng tham số, và các kiểm thử tích hợp đại diện cho từng hình dạng truy vấn quan trọng.

Không cần lặp lại cùng một kiểm tra chuỗi ở mọi tầng. Mỗi tầng nên giải quyết một câu hỏi khác nhau: cấu trúc có đúng không, MyBatis phân tích có đúng không, và cơ sở dữ liệu thực thi có đúng không.

## 11. Giữ provider dễ đọc khi số nhánh tăng

Một provider dài không tự trở nên dễ kiểm thử chỉ vì nó viết bằng Java. Có thể tổ chức theo các bước nhỏ:

1. Kiểm tra đầu vào bắt buộc và giới hạn.
2. Tạo phần SELECT, FROM cố định.
3. Thêm các điều kiện theo từng nhóm có ý nghĩa.
4. Chọn thứ tự từ một tập lựa chọn đóng.
5. Thêm phân trang hoặc phần phụ thuộc dialect.
6. Trả SQL chứa placeholder.

Helper nên có tên thể hiện vai trò như `applyFilters` hoặc `applyOrder`, nhận builder cục bộ của lần gọi. Việc helper sửa builder cục bộ có thể chấp nhận được nếu ranh giới sở hữu rõ ràng và builder không bị giữ lại để dùng về sau.

Không phải mọi phép thay đổi object nội bộ đều cần loại bỏ. Mục tiêu là tránh tác dụng phụ ra ngoài lần tạo SQL và tránh trạng thái dùng chung, không phải thay mọi builder bằng những phép nối chuỗi khó đọc.

Nếu provider cần quá nhiều ngữ cảnh hoặc có nhiều nhánh không liên quan, cân nhắc tách phương thức truy vấn theo mục đích. Một phương thức `searchEverything` với nhiều cờ có thể khó hiểu hơn vài phương thức có hợp đồng hẹp.

## 12. Log, cache và tối ưu nên đặt ở đúng nơi

Đo thời gian thực thi SQL nên dựa trên lớp quan sát JDBC, interceptor hoặc hạ tầng phù hợp. Thời gian provider tạo chuỗi không đại diện cho thời gian cơ sở dữ liệu xử lý truy vấn.

Nếu cần log từ provider để chẩn đoán, ưu tiên metadata hữu ích như tên truy vấn, nhánh cấu trúc hoặc số bộ lọc. Không cần biến mỗi provider thành một hệ thống audit riêng.

Không thêm cache mutable toàn cục cho SQL theo từng giá trị đầu vào chỉ vì provider có thể được gọi nhiều lần. Với các truy vấn thông thường, chi phí xây một chuỗi nhỏ thường thấp hơn đáng kể chi phí truy cập dữ liệu; cache mới còn cần khóa đúng, giới hạn bộ nhớ và cơ chế đồng thời.

Nếu thực tế đo được chi phí tạo SQL đáng kể, tối ưu trên bằng chứng và giữ nguyên hợp đồng placeholder. Không nhầm cache chuỗi SQL với local cache hoặc second-level cache kết quả của MyBatis.

## 13. Dấu hiệu cần sửa thiết kế

| Dấu hiệu | Hướng điều chỉnh |
| --- | --- |
| Muốn kiểm thử phải dựng nhiều service và repository | Đưa việc điều phối dữ liệu ra ngoài provider |
| Kết quả test phụ thuộc thời gian hiện tại | Truyền thời điểm cần dùng như dữ liệu đầu vào |
| Test chạy riêng thì đúng, chạy cùng nhau thì sai | Kiểm tra trạng thái static, builder hoặc collection dùng chung |
| Tham số bị thay đổi sau lời gọi mapper | Dừng việc chuẩn hóa hoặc sửa dữ liệu trong provider |
| Chỉ kiểm thử bằng so sánh nguyên chuỗi dài | Tập trung thêm vào predicate, placeholder, ranh giới và kết quả thật |
| SQL tạo đúng nhưng bind lỗi | Kiểm thử BoundSql và tên `@Param` |
| Provider ngày càng chứa nhiều cờ và nhánh nghiệp vụ | Thu hẹp hợp đồng, tách query hoặc chuyển phần phù hợp sang XML |

## 14. Những điểm cần nhớ

Provider nên có đầu vào rõ ràng, dùng trạng thái cục bộ và trả SQL có placeholder. Giữ nguyên dữ liệu mà MyBatis sẽ bind, không gọi thêm nguồn dữ liệu và không để request trước ảnh hưởng request sau.

Kiểm thử cần được phân tầng theo trách nhiệm: kiểm tra cấu trúc bằng hàm thuần hoặc helper, kiểm tra cách MyBatis giải quyết tham số bằng BoundSql hoặc mapper proxy, và xác nhận cú pháp, mapping cùng ngữ nghĩa dữ liệu bằng kiểm thử tích hợp. Cách tổ chức này giúp provider dễ sửa mà vẫn giữ đúng hành vi của truy vấn thực tế.