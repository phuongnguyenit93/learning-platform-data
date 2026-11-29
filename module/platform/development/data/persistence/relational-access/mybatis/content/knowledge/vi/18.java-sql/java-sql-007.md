# Mô hình bảng và cột trong MyBatis Dynamic SQL

MyBatis Dynamic SQL sử dụng các đối tượng Java để mô tả bảng, cột và những thành phần của một câu truy vấn. Thay vì lặp lại chuỗi `app_account.id` ở nhiều nơi, ứng dụng có thể định nghĩa một lần bảng `app_account` và cột `id`, sau đó dùng chúng trong DSL tạo SELECT, INSERT hoặc UPDATE.

Mô hình này giúp tái sử dụng metadata, biểu đạt kiểu Java của cột và giảm lỗi gõ tên khi viết truy vấn. Nó không phải một ORM tự quản lý entity, không tự đồng bộ schema và không làm biến mất nhu cầu hiểu SQL.

Bài học sử dụng Java 17, thư viện MyBatis Dynamic SQL và cơ chế rendering dành cho MyBatis 3. Thư viện này là một dependency riêng, không phải lớp `org.apache.ibatis.jdbc.SQL` có sẵn trong MyBatis core.

## 1. Ba thành phần nền tảng

| Thành phần | Vai trò |
| --- | --- |
| `SqlTable` | Mô tả tên bảng hoặc nguồn dữ liệu tương ứng trong SQL |
| `SqlColumn<T>` | Mô tả cột, bảng sở hữu và kiểu Java `T`, cùng metadata như JDBC type |
| Lớp support | Gom các định nghĩa bảng và cột thành điểm dùng chung trong mã nguồn |

Một định nghĩa cột không chứa giá trị của một hàng cụ thể. Nó là metadata dùng để dựng truy vấn.

Ví dụ:

```text
AccountDynamicSqlSupport.account
  mô tả bảng app_account

AccountDynamicSqlSupport.id
  mô tả cột id của bảng đó, giá trị Java có kiểu Long
```

Object `account` không phải một tài khoản vừa đọc từ cơ sở dữ liệu. Object `id` không phải một ID đã được gán. Dữ liệu thật sẽ được bind khi dựng statement và được đọc về một DTO hoặc mô hình kết quả khác khi thực thi.

```mermaid
flowchart LR
    A[SqlTable và SqlColumn] --> B[DSL dựng truy vấn]
    C[Giá trị đầu vào] --> B
    B --> D[Render theo MYBATIS3]
    D --> E[SQL và map tham số]
    E --> F[Mapper qua SqlProviderAdapter]
    F --> G[DTO kết quả]
```

## 2. Định nghĩa support class cho một bảng

Giả sử bảng `app_account` có các cột:

```text
id            BIGINT
email         VARCHAR
 display_name VARCHAR
active        BOOLEAN
manager_id    BIGINT, có thể NULL
created_at    TIMESTAMP
```

Trong triển khai thực tế, schema còn có khóa chính, unique constraint và các ràng buộc nghiệp vụ. Support class không thay thế những ràng buộc đó.

Một mô hình viết tay có thể như sau:

```java
package com.example.account;

import java.sql.JDBCType;
import java.time.LocalDateTime;
import org.mybatis.dynamic.sql.SqlColumn;
import org.mybatis.dynamic.sql.SqlTable;

public final class AccountDynamicSqlSupport {
    private AccountDynamicSqlSupport() {
    }

    public static final Account account = new Account();

    public static final SqlColumn<Long> id = account.id;
    public static final SqlColumn<String> email = account.email;
    public static final SqlColumn<String> displayName = account.displayName;
    public static final SqlColumn<Boolean> active = account.active;
    public static final SqlColumn<Long> managerId = account.managerId;
    public static final SqlColumn<LocalDateTime> createdAt = account.createdAt;

    public static final class Account extends SqlTable {
        public final SqlColumn<Long> id = column("id", JDBCType.BIGINT);
        public final SqlColumn<String> email = column("email", JDBCType.VARCHAR);
        public final SqlColumn<String> displayName =
                column("display_name", JDBCType.VARCHAR);
        public final SqlColumn<Boolean> active = column("active", JDBCType.BOOLEAN);
        public final SqlColumn<Long> managerId =
                column("manager_id", JDBCType.BIGINT);
        public final SqlColumn<LocalDateTime> createdAt =
                column("created_at", JDBCType.TIMESTAMP);

        public Account() {
            super("app_account");
        }
    }
}
```

Các hằng số ngoài lớp giúp viết DSL ngắn bằng static import. Các trường bên trong `Account` cho phép truy cập cột qua đúng instance bảng, điều đặc biệt hữu ích khi một câu SQL dùng nhiều instance cho self join.

Thứ tự khai báo cũng rõ ràng: tạo `account` trước, rồi công khai các tham chiếu cột của nó. Không tạo các trường cột ngoài dựa vào một trường bảng chưa được khởi tạo.

### SqlTable không đọc schema lúc khởi tạo

`super("app_account")` ghi nhận tên bảng trong mô hình. Nó không mở connection và không kiểm tra bảng có tồn tại hay không. Tương tự, `column("display_name", JDBCType.VARCHAR)` không truy vấn metadata để xác nhận cột đó đúng.

Một lỗi gõ tên vẫn có thể tồn tại cho tới lúc chạy SQL. Lợi ích của mô hình là tập trung tên ở một nơi và dùng lại qua Java, không phải tự động xác minh toàn bộ schema.

## 3. Hiểu đúng generic type và JDBCType

Trong định nghĩa:

```java
SqlColumn<Long> id = column("id", JDBCType.BIGINT);
```

có hai thông tin khác nhau:

- `Long` là kiểu Java mà DSL dùng để biểu đạt giá trị của cột.
- `JDBCType.BIGINT` là metadata kiểu JDBC của cột khi render hoặc bind tương ứng.

`JDBCType` ở đây thuộc `java.sql`. Nó khác với enum `org.apache.ibatis.type.JdbcType` thường thấy trong cấu hình hoặc annotation MyBatis. Hai tên gần giống nhau nhưng không phải hai kiểu có thể thay thế trực tiếp trong Java.

| Ví dụ cột | Kiểu Java minh họa | JDBCType minh họa |
| --- | --- | --- |
| Khóa BIGINT | `Long` | `BIGINT` |
| Chuỗi VARCHAR | `String` | `VARCHAR` |
| Số tiền DECIMAL | `BigDecimal` | `DECIMAL` |
| Cờ boolean | `Boolean` | `BOOLEAN` |
| Timestamp không mang múi giờ theo mô hình đã chọn | `LocalDateTime` | `TIMESTAMP` |

Bảng này là lựa chọn mô hình minh họa. Kiểu vật lý và khả năng driver cần được kiểm tra trên hệ quản trị mục tiêu, đặc biệt với boolean và thời gian.

### Những điều generic type không bảo đảm

`SqlColumn<Long>` không tự bảo đảm cột cơ sở dữ liệu là BIGINT, không tự tạo TypeHandler mới và không tự ngăn mọi phép so sánh sai nghiệp vụ.

Nó cũng không mã hóa đầy đủ ràng buộc nullability, độ dài chuỗi, số chữ số thập phân hay miền giá trị hợp lệ. Một cột `SqlColumn<String>` vẫn có thể bị truyền một chuỗi vượt giới hạn VARCHAR nếu ứng dụng không kiểm tra và cơ sở dữ liệu sẽ xử lý theo ràng buộc của nó.

Với kiểu enum, JSON hoặc kiểu đặc thù, có thể cần cấu hình chuyển đổi hoặc TypeHandler phù hợp. Định nghĩa kiểu Java là một phần của hợp đồng, chưa phải toàn bộ đường chuyển đổi JDBC.

## 4. Dùng bảng và cột trong một SELECT

Các import chính:

```java
import static com.example.account.AccountDynamicSqlSupport.*;
import static org.mybatis.dynamic.sql.SqlBuilder.*;

import org.mybatis.dynamic.sql.render.RenderingStrategies;
import org.mybatis.dynamic.sql.select.render.SelectStatementProvider;
```

Dựng statement:

```java
SelectStatementProvider statement = select(id, email, displayName)
        .from(account)
        .where(id, isEqualTo(42L))
        .build()
        .render(RenderingStrategies.MYBATIS3);
```

Các phần có vai trò rõ ràng:

- `select(...)` chọn các đối tượng cột.
- `from(account)` chọn bảng đã mô hình hóa.
- `where(id, isEqualTo(42L))` gắn một điều kiện cùng giá trị cần bind.
- `build()` tạo mô hình statement hoàn chỉnh.
- `render(...)` tạo SQL và cấu trúc tham số theo chiến lược dành cho MyBatis.

`SelectStatementProvider` cung cấp:

```java
String sql = statement.getSelectStatement();
Map<String, Object> parameters = statement.getParameters();
```

SQL có hình dạng tương đương:

```sql
SELECT id, email, display_name
FROM app_account
WHERE id = #{parameters.p1,jdbcType=BIGINT}
```

Tên tham số render và chi tiết biểu diễn phụ thuộc phiên bản, chiến lược cùng metadata. Không tự nối giá trị 42 vào chuỗi và không buộc mã nghiệp vụ phụ thuộc tên nội bộ `p1` nếu không cần.

### Thay đổi tên trường Java khác với đổi tên cột

Trường Java `displayName` vẫn mô tả cột vật lý `display_name`. Đổi tên biến Java không tự đổi schema, còn đổi chuỗi trong `column(...)` làm SQL trỏ tới một tên cột khác.

Lớp support giúp tập trung việc khai báo tên vật lý, nhưng migrations và thay đổi mapping kết quả vẫn cần được quản lý đồng bộ.

## 5. Nối statement đã render tới Mapper

MyBatis Dynamic SQL cung cấp `SqlProviderAdapter` để tích hợp với provider annotation:

```java
package com.example.account;

import java.util.List;
import org.apache.ibatis.annotations.Result;
import org.apache.ibatis.annotations.Results;
import org.apache.ibatis.annotations.SelectProvider;
import org.mybatis.dynamic.sql.select.render.SelectStatementProvider;
import org.mybatis.dynamic.sql.util.SqlProviderAdapter;

public interface AccountMapper {
    @SelectProvider(type = SqlProviderAdapter.class, method = "select")
    @Results(id = "accountRowMap", value = {
        @Result(id = true, column = "id", property = "id"),
        @Result(column = "email", property = "email"),
        @Result(column = "display_name", property = "displayName")
    })
    List<AccountRow> selectMany(SelectStatementProvider statement);
}
```

`AccountRow` là DTO có thuộc tính `id`, `email`, `displayName` cùng getter và setter thích hợp. Nó chứa dữ liệu đọc về; support class chứa metadata bảng và cột.

Lời gọi:

```java
List<AccountRow> rows = mapper.selectMany(statement);
```

Phương thức adapter nhận statement đã render và cung cấp SQL cho MyBatis. Không cần viết một provider riêng chỉ để nối lại cùng các cột và cùng map giá trị.

Ví dụ giữ `SelectStatementProvider` làm tham số trực tiếp theo hợp đồng tích hợp thông thường. Không tự thêm wrapper `@Param` hoặc đổi đường dẫn placeholder rồi kỳ vọng cấu trúc render cũ vẫn hoạt động mà không điều chỉnh.

Mapper vẫn phải được đăng ký trong `Configuration` hoặc cơ chế quét mapper của MyBatis-Spring. Render statement không tự tạo mapper proxy, mở giao dịch hoặc thực thi truy vấn.

## 6. Alias bảng và alias cột là hai việc khác nhau

### 6.1. Alias bảng để định danh cột trong truy vấn

```java
SelectStatementProvider statement = select(account.id, account.email)
        .from(account, "a")
        .where(account.id, isEqualTo(42L))
        .build()
        .render(RenderingStrategies.MYBATIS3);
```

Alias `a` gắn với instance bảng trong query. Renderer dùng quan hệ giữa `SqlColumn` và bảng sở hữu để biểu diễn cột phù hợp trong ngữ cảnh.

Không cần đổi tên vật lý của bảng thành chuỗi `app_account a` trong support class chỉ vì một SELECT cần alias. Tên vật lý là metadata dùng chung; alias thuộc một lần dựng truy vấn.

### 6.2. Alias cột thay đổi nhãn trong ResultSet

```java
SelectStatementProvider statement = select(
            account.id.as("account_id"),
            account.email,
            account.displayName.as("account_name"))
        .from(account, "a")
        .where(account.id, isEqualTo(42L))
        .build()
        .render(RenderingStrategies.MYBATIS3);
```

Lúc này result map phải đọc các nhãn `account_id`, `email`, `account_name`. Map ở phần trước chờ `id`, `email`, `display_name`, nên không thể mặc định dùng lại nguyên trạng.

Alias cột không đổi tên cột trong bảng, không tạo thuộc tính Java mới và không tự sửa `@Results`. Nó chỉ định nhãn kết quả mà câu SELECT cung cấp.

## 7. Nhiều bảng và self join

Với JOIN nhiều bảng, truy cập cột qua instance bảng giúp giảm nhầm lẫn khi các bảng cùng có trường `id` hoặc `name`.

Một trường hợp đặc biệt là self join: `app_account` vừa đóng vai nhân viên vừa đóng vai quản lý. Cần hai instance mô hình bảng để giữ hai vai độc lập.

```java
AccountDynamicSqlSupport.Account employee =
        new AccountDynamicSqlSupport.Account();
AccountDynamicSqlSupport.Account manager =
        new AccountDynamicSqlSupport.Account();

SelectStatementProvider statement = select(
            employee.id.as("employee_id"),
            employee.email.as("employee_email"),
            manager.email.as("manager_email"))
        .from(employee, "e")
        .leftJoin(manager, "m")
        .on(employee.managerId, equalTo(manager.id))
        .build()
        .render(RenderingStrategies.MYBATIS3);
```

Cả hai instance đều có tên vật lý `app_account`, nhưng các cột gắn với hai vai bảng khác nhau. Không dùng lại cùng một instance cho mọi vai rồi mặc định renderer luôn phân biệt đúng hai alias.

Các phiên bản thư viện hiện đại còn có `AliasableSqlTable` để hỗ trợ các thao tác liên quan tới alias và biến thể tên bảng theo mô hình API của nó. Khi dùng mã được sinh tự động, có thể thấy lớp support kế thừa loại đó thay vì `SqlTable`. Hãy dùng mẫu phù hợp với phiên bản thư viện và mã sinh của dự án, không trộn các chữ ký constructor khác phiên bản.

ResultSet của self join trên là một projection khác. Cần DTO và result mapping tương ứng các nhãn `employee_id`, `employee_email`, `manager_email`; table model không tự tạo object lồng nhau cho quan hệ quản lý.

## 8. Dùng chung danh sách cột

Nếu nhiều SELECT cần cùng bộ cột, có thể tạo một hàm cung cấp danh sách:

```java
public static org.mybatis.dynamic.sql.BasicColumn[] accountSummaryColumns() {
    return org.mybatis.dynamic.sql.BasicColumn.columnList(
            id, email, displayName, active);
}
```

Sử dụng:

```java
SelectStatementProvider statement = select(accountSummaryColumns())
        .from(account)
        .where(active, isEqualTo(true))
        .build()
        .render(RenderingStrategies.MYBATIS3);
```

`BasicColumn` là giao diện mô tả phần tử có thể xuất hiện trong các vị trí cột phù hợp của DSL; không phải mọi phần tử SELECT đều nhất thiết là một `SqlColumn` đơn giản, vì có thể có biểu thức hoặc hàm.

Ví dụ trả một mảng mới mỗi lần để tránh bên gọi thay phần tử của một mảng dùng chung. Nếu mã generator công khai một mảng cột static, cần coi nó là cấu hình chỉ đọc theo quy ước; `final` trên tham chiếu mảng không làm các phần tử mảng bất biến.

Dùng chung danh sách cột nên đi cùng hợp đồng result mapping. Thêm hoặc đổi alias trong danh sách chung có thể ảnh hưởng nhiều phương thức đọc.

## 9. Những điều table model không tự làm

| Kỳ vọng dễ nhầm | Hành vi thực tế |
| --- | --- |
| Định nghĩa bảng sẽ tạo bảng trong DB | Đây là metadata Java; migration vẫn phải thực hiện riêng |
| Cột generic đúng thì DB chắc chắn tương thích | Kiểu vật lý, driver và handler vẫn cần kiểm tra |
| Có cột `managerId` thì JOIN được suy ra tự động | Quan hệ JOIN vẫn phải được mô tả trong DSL |
| Chọn cột sẽ tự đổi tên property Java | Result mapping hoặc quy tắc ánh xạ vẫn quyết định |
| Cột nullable được bảo vệ hoàn toàn bởi kiểu Java | Nullability và invariant cần được thiết kế riêng |
| Có table model thì truy vấn tự nhanh hơn | Hiệu năng vẫn phụ thuộc SQL, index, dữ liệu và execution plan |
| Alias bảng thay đổi tên bảng gốc | Alias thuộc query, tên vật lý vẫn do mô hình bảng mô tả |

Mô hình cũng không quản lý vòng đời entity, dirty checking hoặc unit of work theo kiểu ORM. Muốn cập nhật dữ liệu, ứng dụng vẫn phải dựng statement tương ứng và quyết định các cột cần ghi.

## 10. Viết tay hay sinh support class?

Có thể viết support class bằng tay cho một số bảng hoặc dùng công cụ như MyBatis Generator với cấu hình phù hợp để sinh mã.

| Cách làm | Khi có ích | Điều cần giữ nhất quán |
| --- | --- | --- |
| Viết tay | Phạm vi nhỏ, muốn kiểm soát tên và cách tổ chức | Schema, JDBC type, Java type và mapping kết quả |
| Sinh mã | Nhiều bảng, cần mẫu khai báo đồng nhất | Cấu hình generator, phiên bản, quy tắc ghi đè và phần tùy biến |

Không sửa ngẫu nhiên mã sinh rồi chạy generator lại mà không có chiến lược bảo toàn thay đổi. Có thể đặt truy vấn nghiệp vụ hoặc các helper ngoài vùng mã được sinh, tùy quy ước dự án.

Dù viết tay hay sinh, nên có một nơi sở hữu định nghĩa chính cho một bảng trong cùng phạm vi sử dụng. Nhiều support class độc lập cho cùng một bảng dễ lệch kiểu hoặc tên cột theo thời gian. Các instance riêng cho self join là vai truy vấn của cùng một định nghĩa, khác với việc duy trì nhiều bản metadata mâu thuẫn.

## 11. Kiểm thử ở ranh giới metadata, render và thực thi

### Metadata và rendering

Có thể dựng statement bằng support class rồi xác nhận:

- Tên bảng và các cột đúng như mong đợi.
- Alias bảng, alias cột phản ánh đúng vai truy vấn.
- Giá trị xuất hiện trong cấu trúc tham số thay vì bị chèn trực tiếp vào SQL.
- Self join có hai vai bảng và các cột thuộc đúng instance.

Ví dụ một kiểm tra giá trị bind có thể dựa vào nội dung tham số:

```java
SelectStatementProvider statement = select(id, email)
        .from(account)
        .where(id, isEqualTo(42L))
        .build()
        .render(RenderingStrategies.MYBATIS3);

assertTrue(statement.getParameters().containsValue(42L));
```

Kiểm tra này không cần phụ thuộc tên nội bộ `p1`. Nếu cần kiểm tra placeholder cụ thể cho tích hợp đặc thù, hãy giới hạn kỳ vọng vào hợp đồng thực sự cần giữ.

### Mapper và cơ sở dữ liệu

Kiểm thử tích hợp cần xác nhận:

| Trường hợp | Kỳ vọng |
| --- | --- |
| SELECT theo khóa | Đúng hàng, đủ thuộc tính |
| Cột đổi tên Java | `display_name` ánh xạ đúng sang `displayName` |
| Boolean false | Không bị bỏ hoặc chuyển nhầm |
| Manager không có | LEFT JOIN trả trạng thái thiếu con đúng thiết kế |
| Self join | Không lẫn email nhân viên với email quản lý |
| Thời gian | Kiểu Java, cột và driver tuân theo quy ước thời gian của ứng dụng |
| Schema sau migration | Support class không còn trỏ tới tên hoặc kiểu đã lỗi thời |

Render thành công chỉ chứng minh DSL dựng được một statement theo metadata đã khai báo. Nó không chứng minh cơ sở dữ liệu có đúng bảng và cột đó.

## 12. Những điểm cần nhớ

Trong MyBatis Dynamic SQL, `SqlTable` và `SqlColumn<T>` là mô hình cấu trúc SQL, còn DTO là mô hình dữ liệu nhận về. Lớp support tập trung tên bảng, tên cột, Java type và JDBC type để nhiều truy vấn cùng sử dụng.

Giữ rõ sự khác biệt giữa tên vật lý, tên trường Java và alias kết quả. Sử dụng instance bảng phù hợp cho từng vai JOIN, render theo chiến lược MyBatis 3 rồi đi qua adapter và mapper đúng hợp đồng. Kiểm thử cần bao phủ cả metadata được render lẫn dữ liệu được cơ sở dữ liệu thực thi và ánh xạ thật.