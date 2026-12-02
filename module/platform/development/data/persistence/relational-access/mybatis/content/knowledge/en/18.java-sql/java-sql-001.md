# Dựng câu lệnh bằng lớp org.apache.ibatis.jdbc.SQL

`org.apache.ibatis.jdbc.SQL` là lớp builder đi kèm MyBatis, giúp dựng câu SQL bằng các lời gọi Java như `SELECT`, `FROM`, `WHERE`, `SET` và `VALUES`. Nó quản lý cách ghép các phần của câu lệnh, để lập trình viên tập trung vào cấu trúc truy vấn thay vì tự nối dấu phẩy, từ khóa và khoảng trắng ở mọi nhánh.

Builder này tạo văn bản SQL. Nó không thực thi JDBC, không tự ánh xạ kết quả, không kiểm tra schema và không tự làm an toàn các giá trị đã bị ghép trực tiếp vào chuỗi. Khi dùng với MyBatis, dữ liệu vẫn nên được biểu diễn bằng placeholder `#{...}` và được bind ở bước thực thi sau đó.

Bài học dùng Java 17. Các ví dụ phân trang bằng `LIMIT` và `OFFSET` hướng tới dialect như PostgreSQL; cần kiểm tra phiên bản MyBatis và hệ quản trị khi sử dụng những API phân trang tương ứng.

## 1. Phân biệt các thành phần có tên gần nhau

| Thành phần | Vai trò |
| --- | --- |
| `org.apache.ibatis.jdbc.SQL` | Dựng văn bản SQL bằng builder trong thư viện MyBatis |
| `java.sql.Connection`, `PreparedStatement`, `ResultSet` | API JDBC để kết nối và thực thi với driver |
| SQL provider của MyBatis | Phương thức Java cung cấp SQL cho một mapped statement |
| MyBatis Dynamic SQL | Thư viện riêng có mô hình dựng SQL và rendering riêng |

Một provider có thể dùng lớp `SQL`, nhưng không bắt buộc. Ngược lại, một hàm Java dùng `SQL` chỉ mới tạo chuỗi; muốn MyBatis thực thi, cần đưa chuỗi đó vào cơ chế provider hoặc một cấu hình SQL source thích hợp.

```mermaid
flowchart LR
    A[Điều kiện đầu vào] --> B[SQL builder]
    B --> C[Chuỗi SQL có placeholder]
    C --> D[Provider hoặc SQL source]
    D --> E[MyBatis bind tham số]
    E --> F[JDBC thực thi]
```

## 2. Dựng SELECT cơ bản

Import đúng lớp:

```java
import org.apache.ibatis.jdbc.SQL;
```

Ví dụ:

```java
SQL sql = new SQL()
        .SELECT("a.id, a.email, a.display_name")
        .FROM("app_account a")
        .WHERE("a.id = #{id}");

String statement = sql.toString();
```

Kết quả tương đương:

```sql
SELECT a.id, a.email, a.display_name
FROM app_account a
WHERE (a.id = #{id})
```

Builder có thể thêm xuống dòng hoặc dấu ngoặc trong biểu diễn cuối cùng. Những khác biệt trình bày đó không làm thay đổi nguyên tắc: `#{id}` vẫn là placeholder, chưa phải ID đã được chèn vào câu lệnh.

### Gọi nhiều lần cho một mệnh đề

```java
SQL sql = new SQL()
        .SELECT("a.id")
        .SELECT("a.email")
        .FROM("app_account a")
        .WHERE("a.status = #{status}")
        .WHERE("a.id > #{afterId}")
        .ORDER_BY("a.id ASC");
```

Các phần SELECT được ghép bằng dấu phẩy. Các điều kiện WHERE thông thường được nối bằng `AND`. Cách gọi này hữu ích khi mỗi điều kiện được thêm trong một nhánh Java khác nhau.

Chỉ gọi `toString()` để lấy SQL sau khi đã hoàn tất các phần cần thiết cho lần dựng đó. Không giữ builder rồi sửa tiếp trong một luồng khác sau khi đã trả chuỗi cho MyBatis.

## 3. SQL động bằng điều kiện Java

Giả sử phương thức nhận hai bộ lọc tùy chọn:

```java
public static String buildSearchSql(String status, String namePattern) {
    SQL sql = new SQL()
            .SELECT("id, email, display_name")
            .FROM("app_account");

    if (status != null) {
        sql.WHERE("status = #{status}");
    }
    if (namePattern != null) {
        sql.WHERE("display_name LIKE #{namePattern}");
    }

    sql.ORDER_BY("id ASC");
    return sql.toString();
}
```

Khi không có bộ lọc, builder không tạo một `WHERE` rỗng. Khi có hai bộ lọc, nó ghép hai điều kiện bằng `AND`.

Các tham số Java ở đây được dùng để chọn hình dạng SQL. Chuỗi SQL trả về vẫn yêu cầu tham số thực thi có tên `status` và `namePattern`. Một helper tạo chuỗi không tự đăng ký những tên đó với MyBatis; Mapper phải cung cấp hợp đồng tương ứng, chẳng hạn qua `@Param`.

Nếu chỉ định nghĩa tên `filter` cho một object tiêu chí, placeholder phải đổi thành `#{filter.status}` và `#{filter.namePattern}`. Builder không biết tên tham số MyBatis để tự sửa đường dẫn.

### Không đánh đồng các đầu vào rỗng

`null`, chuỗi rỗng và một collection rỗng có thể mang ý nghĩa khác nhau. Quy định rõ đầu vào nào nghĩa là bỏ bộ lọc, đầu vào nào bị từ chối và đầu vào nào phải cho kết quả rỗng.

Ví dụ danh sách ID rỗng thường không nên khiến một điều kiện `IN` bị bỏ hoàn toàn rồi trả toàn bảng. Builder chỉ ghép những gì được yêu cầu; logic hợp đồng vẫn thuộc về người viết.

## 4. Bind giá trị thay vì nối dữ liệu

Cách đúng:

```java
sql.WHERE("email = #{email}");
```

Cách có vấn đề:

```java
sql.WHERE("email = '" + email + "'");
```

Lời gọi `WHERE` không escape giá trị và không biến một chuỗi đã ghép dữ liệu thành tham số bind. Cách thứ hai vẫn có rủi ro sai dấu nháy và SQL injection như nối chuỗi SQL trực tiếp.

Không thêm dấu nháy quanh placeholder:

```java
// Đúng
sql.WHERE("email = #{email}");

// Sai
sql.WHERE("email = '#{email}'");
```

Placeholder `#{...}` chỉ được MyBatis phân tích khi chuỗi đi qua cơ chế SQL source tương ứng. Nếu lấy chuỗi này truyền thẳng cho một JDBC `Statement`, JDBC không hiểu cú pháp `#{...}` của MyBatis.

Tên bảng và tên cột không được bind giống giá trị. Khi cần thay đổi thứ tự sắp xếp, ánh xạ một lựa chọn của ứng dụng sang đoạn SQL cố định:

```java
switch (sort) {
    case NAME -> sql.ORDER_BY("display_name ASC, id ASC");
    case NEWEST -> sql.ORDER_BY("created_at DESC, id DESC");
}
```

Không đưa chuỗi tên cột tùy ý của người dùng vào `ORDER_BY`. Builder không kiểm tra nguồn gốc hoặc tính hợp lệ của một định danh.

## 5. Nhóm điều kiện AND và OR đúng ý nghĩa

Nhiều lần gọi `WHERE` thường tương ứng với phép nối AND. Builder cũng có các phương thức hỗ trợ nối logic như `OR()` và `AND()`, nhưng chúng không hiểu quy tắc nghiệp vụ để tự nhóm biểu thức theo ý định của người viết.

Giả sử cần:

```sql
(status = firstStatus OR status = secondStatus)
AND deleted = FALSE
```

Có thể diễn đạt rõ bằng một fragment đã có dấu ngoặc:

```java
SQL sql = new SQL()
        .SELECT("id, email")
        .FROM("app_account")
        .WHERE("(status = #{firstStatus} OR status = #{secondStatus})")
        .WHERE("deleted = FALSE");
```

Nếu chỉ tạo một chuỗi điều kiện tương đương:

```sql
status = firstStatus OR status = secondStatus AND deleted = FALSE
```

thì SQL ưu tiên AND trước OR. Kết quả không còn giống hợp đồng ban đầu: một nhánh trạng thái có thể không bị điều kiện `deleted` ràng buộc như mong muốn.

Dấu ngoặc mà builder thêm quanh cả mệnh đề WHERE không thay thế dấu ngoặc nhóm bên trong. Khi kết hợp các toán tử, hãy kiểm thử dữ liệu mà hai cách nhóm cho kết quả khác nhau.

## 6. JOIN, GROUP BY và HAVING

### 6.1. JOIN dùng fragment SQL tường minh

```java
String statement = new SQL()
        .SELECT("a.id AS account_id, a.email, p.city AS profile_city")
        .FROM("app_account a")
        .LEFT_OUTER_JOIN("account_profile p ON p.account_id = a.id")
        .WHERE("a.id = #{id}")
        .toString();
```

Điều kiện ON được viết trong fragment của JOIN. Builder không suy ra quan hệ từ khóa ngoại và không tự thêm điều kiện nối khi hai bảng có cột giống tên nhau.

Đặt alias rõ giúp result mapping phân biệt các cột cha, con. Tuy nhiên, một câu JOIN có thể trả nhiều hàng cho cùng tài khoản nếu bảng profile không có quan hệ một-một thực tế. Builder không tự khử trùng hoặc lắp ghép một graph object; đó là trách nhiệm của SQL và result mapping.

Các phương thức JOIN khác có thể dùng tùy kiểu nối cần thiết, như `JOIN`, `INNER_JOIN` hoặc `RIGHT_OUTER_JOIN`. Khả năng hỗ trợ cuối cùng vẫn thuộc hệ quản trị, không phải việc builder có một phương thức cùng tên.

### 6.2. Tổng hợp với GROUP BY và HAVING

```java
String statement = new SQL()
        .SELECT("a.status, COUNT(*) AS account_count")
        .FROM("app_account a")
        .WHERE("a.created_at >= #{createdFrom}")
        .GROUP_BY("a.status")
        .HAVING("COUNT(*) >= #{minimumCount}")
        .ORDER_BY("account_count DESC, a.status ASC")
        .toString();
```

`WHERE` lọc hàng trước khi tổng hợp. `HAVING` lọc nhóm sau tổng hợp. Builder giữ chúng ở các phần tương ứng, nhưng không kiểm tra xem một biểu thức có hợp lệ với quy tắc GROUP BY của dialect hay không.

Nếu cần loại hàng trùng trong SELECT, builder có `SELECT_DISTINCT`. Không dùng DISTINCT chỉ để che một phép JOIN sai hoặc việc thiếu khóa nhận diện trong nested mapping.

## 7. Dựng INSERT

```java
String statement = new SQL()
        .INSERT_INTO("app_account")
        .VALUES("email", "#{account.email}")
        .VALUES("display_name", "#{account.displayName}")
        .VALUES("version", "0")
        .toString();
```

Kết quả tương đương:

```sql
INSERT INTO app_account (email, display_name, version)
VALUES (#{account.email}, #{account.displayName}, 0)
```

`VALUES` nhận cặp cột và biểu thức giá trị. Biểu thức có thể là placeholder hoặc một literal SQL cố định do ứng dụng kiểm soát, như số 0 trong ví dụ.

Cần phân biệt hai việc:

- Builder quyết định các cột được ghi và giá trị SQL tương ứng.
- MyBatis cùng JDBC driver thực thi INSERT, lấy số hàng tác động và xử lý generated keys nếu được cấu hình.

Dùng `SQL` không tự bật nhận khóa. Với provider INSERT, vẫn cần cấu hình như `@Options(useGeneratedKeys = true, keyProperty = "account.id", keyColumn = "id")` khi đó là chiến lược lấy khóa của ứng dụng.

Nếu thêm cột động theo giá trị, cần hiểu sự khác biệt giữa bỏ cột để cơ sở dữ liệu dùng default và ghi rõ `NULL` vào cột. Hai hành vi có thể cho kết quả khác nhau.

## 8. Dựng UPDATE và DELETE

### 8.1. UPDATE có kiểm soát version

```java
String statement = new SQL()
        .UPDATE("app_account")
        .SET("display_name = #{command.displayName}")
        .SET("version = version + 1")
        .WHERE("id = #{command.id}")
        .WHERE("version = #{command.expectedVersion}")
        .toString();
```

Các phần SET được ghép bằng dấu phẩy; các điều kiện WHERE được nối phù hợp. Khi chạy, ứng dụng kiểm tra số hàng tác động để xử lý trường hợp không còn hàng khớp expected version.

Builder không tự tăng trường version trong object Java và không tự ném lỗi khi UPDATE tác động 0 hàng. Đó là các phần của hợp đồng thực thi DML cần được triển khai riêng.

Với patch động, phải bảo đảm có ít nhất một phép gán hợp lệ. Một UPDATE có tên bảng nhưng không có SET không trở thành hợp lệ chỉ vì được dựng bằng builder.

### 8.2. DELETE theo khóa

```java
String statement = new SQL()
        .DELETE_FROM("app_account")
        .WHERE("id = #{id}")
        .toString();
```

Builder cũng cho phép tạo DELETE không WHERE nếu người viết không thêm điều kiện. Nó không phải cơ chế tự bảo vệ phạm vi ghi.

Với thao tác được thiết kế để tác động một thực thể, cần kiểm tra đầu vào bắt buộc và thêm điều kiện khóa một cách cố định. Đừng gắn điều kiện ID vào một nhánh có thể bị bỏ qua vì giá trị null rồi vô tình tạo câu xóa toàn bảng.

## 9. Phân trang và giới hạn phiên bản

Các phiên bản MyBatis hiện đại có API phân trang trong builder. Ví dụ sử dụng biểu thức placeholder:

```java
SQL sql = new SQL()
        .SELECT("id, email")
        .FROM("app_account")
        .ORDER_BY("id ASC")
        .LIMIT("#{limit}")
        .OFFSET("#{offset}");
```

Các API phân trang này được bổ sung ở các phiên bản MyBatis 3.5.x; cần kiểm tra phiên bản dự án nếu phương thức không có hoặc hành vi khác tài liệu đang dùng. Cách biểu đạt bằng chuỗi placeholder giữ việc bind giá trị ở MyBatis thay vì đưa từng số vào SQL.

Builder còn có các API cho cách biểu đạt như `OFFSET ... ROWS` hoặc `FETCH FIRST ... ROWS ONLY` ở phiên bản hỗ trợ. Chọn cú pháp đúng với hệ quản trị; builder không tự nhận dialect rồi chuyển mọi kiểu phân trang thành cú pháp tương thích.

Dù dùng API nào, cần:

- Giới hạn page size theo hợp đồng ứng dụng.
- Từ chối offset âm.
- Có ORDER BY ổn định và tiêu chí phụ khi giá trị sắp xếp trùng.
- Đánh giá offset lớn hoặc chọn keyset pagination khi phù hợp.

Phân trang một tập hàng JOIN còn phải xem xét ranh giới aggregate. Giới hạn mười hàng JOIN không nhất thiết tương đương mười đối tượng cha có đủ collection con.

## 10. Kết hợp với @SelectProvider

Ví dụ Mapper:

```java
public interface AccountMapper {
    @SelectProvider(type = AccountSqlProvider.class, method = "search")
    List<AccountRow> search(
            @Param("status") String status,
            @Param("limit") int limit,
            @Param("offset") long offset);
}
```

`AccountRow` có thuộc tính `id`, `email` phù hợp kết quả. Provider:

```java
public final class AccountSqlProvider {
    private AccountSqlProvider() {
    }

    public static String search(Map<String, Object> parameters) {
        String status = (String) parameters.get("status");
        int limit = (Integer) parameters.get("limit");
        long offset = (Long) parameters.get("offset");
        if (limit < 1 || limit > 200 || offset < 0) {
            throw new IllegalArgumentException("Invalid pagination");
        }

        SQL sql = new SQL()
                .SELECT("id, email")
                .FROM("app_account");
        if (status != null) {
            sql.WHERE("status = #{status}");
        }
        return sql.ORDER_BY("id ASC")
                .LIMIT("#{limit}")
                .OFFSET("#{offset}")
                .toString();
    }
}
```

Các import cần thiết gồm `java.util.List`, `java.util.Map`, `org.apache.ibatis.jdbc.SQL`, `org.apache.ibatis.annotations.Param` và `org.apache.ibatis.annotations.SelectProvider` trong từng file tương ứng.

Vì mapper khai báo `offset` là `long`, giá trị nằm trong map là `Long`. Không cast một `Integer` thành `Long` chỉ vì cả hai đều là số; kiểu Java trong hợp đồng vẫn có ý nghĩa.

Trong ví dụ này, khi `status` null, truy vấn trả trang dữ liệu không lọc trạng thái. Hành vi đó phải phù hợp nghiệp vụ. Provider chỉ đọc tham số, tạo builder mới và trả chuỗi; nó không sửa map hoặc gọi cơ sở dữ liệu.

## 11. Tránh double-brace initialization và trạng thái dùng chung

Một số ví dụ dùng dạng:

```java
new SQL() {{
    SELECT("id, email");
    FROM("app_account");
}}.toString();
```

Cú pháp này tạo một lớp con ẩn danh và chạy instance initializer. Nó có thể làm cách giữ tham chiếu và việc debug khó nhìn hơn so với nhu cầu dựng SQL đơn giản.

Dạng builder thông thường hoặc biến cục bộ thường rõ hơn:

```java
SQL sql = new SQL();
sql.SELECT("id, email");
sql.FROM("app_account");
return sql.toString();
```

Không đặt một builder mutable vào trường static để tái sử dụng giữa các request. Các mệnh đề sẽ tích lũy hoặc bị nhiều luồng sửa đồng thời. Các hằng số chuỗi có thể dùng chung, còn builder nên thuộc riêng một lần tạo SQL.

## 12. Kiểm thử builder ở đúng mức

### Kiểm thử cấu trúc

Có thể gọi trực tiếp hàm tạo SQL để xác nhận:

- Bộ lọc vắng mặt không tạo mệnh đề rỗng.
- Các điều kiện cùng xuất hiện được nối đúng.
- OR được nhóm đúng với AND.
- Placeholder giữ đúng đường dẫn tham số.
- Giá trị đầu vào không xuất hiện trực tiếp trong SQL.
- UPDATE có SET và thao tác ghi luôn giữ điều kiện bắt buộc.

Không cần buộc mỗi phép so sánh thất bại chỉ vì builder thay đổi xuống dòng. Có thể chuẩn hóa khoảng trắng, nhưng giữ các dấu ngoặc và toán tử có ý nghĩa.

### Kiểm thử MyBatis và cơ sở dữ liệu

Kiểm thử chuỗi không xác nhận placeholder bind được, result map đúng hoặc dialect chấp nhận SQL. Cần chạy qua mapper thật để kiểm tra các ranh giới đó.

| Trường hợp | Kỳ vọng quan trọng |
| --- | --- |
| SELECT không và có bộ lọc | Hàng trả về đúng phạm vi |
| OR kết hợp AND | Không có hàng lọt qua do thiếu dấu ngoặc |
| LIKE chứa dấu nháy | Giá trị vẫn được bind như dữ liệu |
| INSERT dùng generated keys | Khóa được gán vào đúng thuộc tính khi cấu hình yêu cầu |
| UPDATE version cũ | Không ghi đè dữ liệu mới |
| DELETE theo ID | Chỉ hàng mục tiêu bị xóa |
| Phân trang | Thứ tự ổn định, giới hạn và offset đúng |
| Gọi provider nhiều lần | Không có điều kiện rò rỉ giữa các lần gọi |

Hiệu năng còn cần đánh giá SQL cuối cùng, execution plan và số lần truy cập dữ liệu. Builder chỉ giúp cách tạo câu lệnh có cấu trúc hơn, không tự thêm index hoặc tối ưu một phép JOIN tốn kém.

## 13. Những điểm cần nhớ

`org.apache.ibatis.jdbc.SQL` giúp tổ chức các phần của câu SQL trong Java, đặc biệt khi một provider phải thêm điều kiện theo đầu vào. Dùng các API đúng vai trò, giữ placeholder cho dữ liệu và kiểm soát rõ tên tham số.

Builder không thay thế kiểm tra nghiệp vụ, quản lý giao dịch, result mapping hay hiểu biết về dialect. Một cách dùng tốt là tạo builder cục bộ cho mỗi lần gọi, thể hiện rõ các nhóm điều kiện, xác định hành vi đầu vào rỗng và kiểm thử cả chuỗi tạo ra lẫn đường thực thi MyBatis thật.