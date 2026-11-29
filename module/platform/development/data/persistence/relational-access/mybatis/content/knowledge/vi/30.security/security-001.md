# Ràng buộc giá trị bằng #{...} để hạn chế SQL injection

Trong MyBatis, `#{...}` là cách thông thường để đưa **giá trị** vào câu SQL thông qua cơ chế binding của JDBC. Với statement dùng `PreparedStatement`, MyBatis tạo placeholder `?` trong SQL và truyền giá trị riêng qua `TypeHandler`.

Sự tách biệt giữa cấu trúc SQL và giá trị là nền tảng để hạn chế SQL injection. Chuỗi người dùng nhập có thể chứa dấu nháy hoặc trông giống một biểu thức SQL, nhưng nó vẫn được truyền như một giá trị, thay vì được ghép thành cú pháp của câu lệnh.

Cách làm này cần được áp dụng nhất quán ở XML, annotation, provider và các thành phần dựng SQL. Nó cũng có giới hạn rõ: binding giá trị không tự giải quyết tên cột động, phân quyền dữ liệu hoặc những đoạn SQL thô được ghép ở nơi khác.

## 1. SQL injection xảy ra khi dữ liệu trở thành cấu trúc SQL

Xét cách viết không an toàn:

```xml
<!-- Không dùng dữ liệu chưa tin cậy theo cách này. -->
<select id="unsafeFindByName" resultType="map">
  SELECT id, display_name
  FROM account
  WHERE display_name = '${displayName}'
</select>
```

`${displayName}` thay nội dung trực tiếp vào chuỗi SQL. Nếu đầu vào chứa dấu nháy và những thành phần cú pháp khác, database có thể hiểu chúng như một phần câu lệnh thay vì chỉ là tên cần tìm.

Vấn đề không chỉ là một chuỗi “xấu” cụ thể. Chính thiết kế cho phép dữ liệu thay đổi cú pháp là nguyên nhân. Một tên hợp lệ như `O'Reilly` cũng cho thấy việc tự ghép chuỗi không xử lý đúng ranh giới giá trị.

Đừng đặt mục tiêu nhận diện mọi chuỗi có vẻ giống tấn công. Hãy chọn API giữ dữ liệu ở đúng vị trí giá trị ngay từ đầu.

## 2. #{...} tạo placeholder và binding

Cách thông thường cho một truy vấn chính xác theo tên:

```xml
<select id="findByDisplayName" resultMap="accountSummaryMap">
  SELECT
    a.id,
    a.display_name,
    a.state
  FROM account a
  WHERE a.tenant_id = #{tenantId}
    AND a.display_name = #{displayName}
</select>
```

Về mặt ý nghĩa, SQL gửi qua JDBC có dạng:

```sql
SELECT a.id, a.display_name, a.state
FROM account a
WHERE a.tenant_id = ?
  AND a.display_name = ?;
```

MyBatis chọn TypeHandler để đưa giá trị vào các vị trí tương ứng. Database không được yêu cầu diễn giải nội dung tên như một mảnh điều kiện SQL.

Có thể hình dung:

```text
SQL:       ... tenant_id = ? AND display_name = ?
Giá trị:   [tenantId, displayName]
             |          |
             +----------+--> binding theo vị trí và kiểu
```

Không cần tự thêm nháy đơn quanh giá trị trước khi truyền vào mapper. Cũng không cần tự thay dấu nháy trong tên người dùng chỉ để “giúp” `#{...}`. Làm vậy có thể thay đổi dữ liệu hợp lệ thay vì tăng mức an toàn.

## 3. Giữ đúng kiểu statement

Cơ chế trên áp dụng cho statement thông thường dùng `PreparedStatement`, là hướng sử dụng phổ biến của MyBatis.

Không đổi query giá trị sang `statementType="STATEMENT"` rồi giả định các placeholder vẫn được bind theo cùng cách. `Statement`, `PreparedStatement` và `CallableStatement` có hợp đồng khác nhau.

Với stored procedure, tham số có thể đi qua `CallableStatement`, nhưng việc procedure nhận một giá trị đã bind không chứng minh mọi SQL bên trong procedure đều an toàn. Nếu procedure tự nối giá trị đó thành dynamic SQL, ranh giới dữ liệu/cấu trúc có thể bị phá ở tầng bên trong.

Nguyên tắc cần được giữ đến nơi câu SQL cuối được dựng và thực thi, không chỉ tại cửa vào mapper.

## 4. #{...} và ${...} không thay thế cho nhau

| Cú pháp | Cơ chế | Cách dùng cần ưu tiên |
|---|---|---|
| `#{value}` | Tạo placeholder và bind giá trị qua cơ chế JDBC phù hợp | Giá trị trong điều kiện, insert/update, giới hạn nếu vendor hỗ trợ binding ở vị trí đó |
| `${text}` | Thay văn bản vào chuỗi SQL | Chỉ các mảnh cấu trúc đã được hệ thống kiểm soát chặt; không đưa dữ liệu chưa tin cậy trực tiếp vào |

Một số ví dụ:

```xml
<!-- Giá trị: dùng binding. -->
WHERE a.id = #{id}

<!-- Không an toàn khi name đến từ đầu vào chưa tin cậy. -->
WHERE a.display_name = '${name}'

<!-- Không biến tên cột thành identifier bằng binding. -->
ORDER BY #{columnName}
```

Ở ví dụ cuối, `#{columnName}` là một giá trị. Nó không có nghĩa “dùng cột có tên bằng chuỗi này”. Database có thể xử lý nó như một biểu thức giá trị hoặc báo lỗi tùy vị trí và vendor.

Tương tự, tên bảng không được giải quyết bằng `FROM #{tableName}`. Những thành phần cấu trúc cần một thiết kế khác, thường là chọn từ các nhánh SQL tĩnh được cho phép.

## 5. Không đặt nháy SQL quanh placeholder

Sai:

```xml
WHERE a.display_name = '#{displayName}'
```

Dấu nháy thuộc cú pháp SQL sẽ làm phần bên trong trở thành chuỗi literal; đó không phải cách khai báo một tham số JDBC. Kết quả có thể là SQL không có placeholder tại vị trí mong muốn và lỗi khi bind.

Đúng:

```xml
WHERE a.display_name = #{displayName}
```

Tương tự với INSERT:

```xml
<insert id="insertAccount">
  INSERT INTO account (
    tenant_id, display_name, state
  ) VALUES (
    #{tenantId}, #{displayName}, #{state}
  )
</insert>
```

Các giá trị chuỗi không cần nháy riêng trong XML. MyBatis và driver xử lý việc truyền chúng như dữ liệu theo kiểu tương ứng.

## 6. Đặt tên tham số rõ bằng @Param

Mapper có nhiều tham số nên khai báo tên rõ:

```java
public interface AccountQueryMapper {
    List<AccountSummary> findByDisplayName(
        @Param("tenantId") long tenantId,
        @Param("displayName") String displayName
    );
}
```

XML sử dụng đúng tên:

```xml
WHERE a.tenant_id = #{tenantId}
  AND a.display_name = #{displayName}
```

Nếu truyền một đối tượng có tên:

```java
List<AccountSummary> search(
    @Param("tenantId") long tenantId,
    @Param("criteria") AccountSearchCriteria criteria
);
```

thì truy cập thuộc tính theo hợp đồng đó:

```xml
WHERE a.tenant_id = #{tenantId}
<if test="criteria.state != null">
  AND a.state = #{criteria.state}
</if>
```

Đặt tên rõ giúp tránh lỗi bind sai thuộc tính hoặc dựa vào những tên tham số ngầm khó duy trì. Nó không tự thay cho kiểm tra quyền hoặc xác thực giá trị.

## 7. SQL động vẫn dùng binding cho các giá trị

SQL động không đồng nghĩa với ghép dữ liệu thành SQL thô. Có thể chọn các mảnh cấu trúc tĩnh rồi bind từng giá trị:

```xml
<select id="searchAccounts" resultMap="accountSummaryMap">
  SELECT a.id, a.display_name, a.state
  FROM account a
  WHERE a.tenant_id = #{tenantId}
  <if test="state != null and state != ''">
    AND a.state = #{state}
  </if>
  <if test="displayName != null and displayName != ''">
    AND a.display_name = #{displayName}
  </if>
  ORDER BY a.id
</select>
```

Mỗi nhánh thêm một cấu trúc do lập trình viên định nghĩa. Nội dung đầu vào vẫn đi qua placeholder.

Điều kiện tenant trong ví dụ là bắt buộc. Không bọc nó bằng một `<if>` khiến thiếu `tenantId` đồng nghĩa bỏ giới hạn tenant. Service cần lấy ngữ cảnh tenant hợp lệ và từ chối lời gọi không đáp ứng hợp đồng.

Tương tự, các query cập nhật/xóa phải giữ điều kiện giới hạn cần thiết. Binding an toàn không ngăn một câu `UPDATE` thiếu `WHERE` tác động quá nhiều hàng.

## 8. Tìm kiếm LIKE: an toàn cú pháp khác với nghĩa wildcard

Có thể bind một pattern:

```xml
WHERE a.display_name LIKE #{pattern}
```

Trong Java:

```java
String pattern = "%" + keyword + "%";
```

Hoặc dùng `<bind>` để tạo một giá trị rồi bind giá trị đó:

```xml
<bind name="namePattern" value="'%' + keyword + '%'"/>
WHERE a.display_name LIKE #{namePattern}
```

Các cách trên không đưa `keyword` vào cấu trúc SQL. Tuy nhiên, `%` và `_` trong keyword vẫn có nghĩa wildcard theo quy tắc `LIKE` của database.

Nếu API cho phép người dùng chủ động tìm bằng wildcard, đó có thể là hành vi mong muốn. Nếu cần tìm chuỗi literal, phải escape wildcard theo hợp đồng vendor.

Ví dụ với quy tắc escape bằng `!`, có thể chuẩn bị giá trị:

```java
static String escapeLikeLiteral(String value) {
    return value
        .replace("!", "!!")
        .replace("%", "!%")
        .replace("_", "!_");
}

String pattern = "%" + escapeLikeLiteral(keyword) + "%";
```

Và SQL tương ứng, chẳng hạn trên PostgreSQL:

```xml
WHERE a.display_name LIKE #{pattern} ESCAPE '!'
```

Cần kiểm tra cú pháp và quy tắc escape trên database đang sử dụng. Việc escape wildcard phục vụ nghĩa tìm kiếm; nó không phải một cách thay thế binding để chống SQL injection.

Chuỗi tìm kiếm quá rộng vẫn có thể đọc rất nhiều dữ liệu. Giới hạn độ dài, kích thước trang và thời gian truy vấn là các yêu cầu tài nguyên riêng.

## 9. IN với nhiều giá trị: dùng foreach và bind từng phần tử

Không nối một chuỗi ID từ request vào `IN (${ids})`. Thay vào đó, nhận collection có kiểu phù hợp và tạo placeholder cho từng phần tử:

```xml
<select id="findAccountsByIds" resultMap="accountSummaryMap">
  SELECT a.id, a.display_name, a.state
  FROM account a
  WHERE a.tenant_id = #{tenantId}
  <choose>
    <when test="ids != null and ids.size() > 0">
      AND a.id IN
      <foreach collection="ids"
               item="id"
               open="(" separator="," close=")">
        #{id}
      </foreach>
    </when>
    <otherwise>
      AND 1 = 0
    </otherwise>
  </choose>
  ORDER BY a.id
</select>
```

Ở ví dụ này, danh sách null/rỗng có nghĩa không trả hàng nào. Service cũng có thể trả ngay danh sách rỗng hoặc từ chối đầu vào, tùy hợp đồng.

Điều cần tránh là khi collection rỗng thì bỏ hoàn toàn điều kiện ID và vô tình mở rộng truy vấn. Với thao tác ghi, lỗi đó có thể tác động hàng loạt dù mọi giá trị đều đã bind đúng.

`IN (#{ids})` cũng không tự tách một collection thành nhiều giá trị SQL. Cần dùng cơ chế collection phù hợp hoặc một kiểu JDBC/vendor được thiết kế rõ.

Đồng thời giới hạn kích thước collection và xét giới hạn tham số của driver/database. Binding không làm một danh sách cực lớn trở thành chi phí nhỏ.

## 10. ORDER BY và identifier động phải chọn từ tập cho phép

Nếu API hỗ trợ sắp xếp theo tên hoặc theo ID, có thể chọn nhánh tĩnh:

```xml
<choose>
  <when test="sort == 'NAME_ASC'">
    ORDER BY a.display_name ASC, a.id ASC
  </when>
  <when test="sort == 'NAME_DESC'">
    ORDER BY a.display_name DESC, a.id ASC
  </when>
  <otherwise>
    ORDER BY a.id ASC
  </otherwise>
</choose>
```

Service nên chuyển giá trị request sang enum hoặc một tập lựa chọn đã định nghĩa. Mỗi lựa chọn ánh xạ tới cấu trúc do ứng dụng sở hữu.

Không dùng trực tiếp:

```xml
ORDER BY ${sortFromRequest}
```

Việc đầu vào chỉ chứa chữ và dấu gạch dưới cũng chưa chứng minh người dùng được phép chọn mọi cột hoặc biểu thức. Danh sách cho phép giúp kiểm soát cả cú pháp lẫn bề mặt tính năng.

Với bảng hoặc schema động, cần cách ánh xạ từ một lựa chọn nghiệp vụ sang identifier đã được kiểm soát và cấu hình phù hợp. Không xem tên bảng do client gửi là một giá trị có thể bind thông thường.

## 11. Annotation cũng cần giữ cấu trúc và giá trị riêng

Mapper annotation an toàn theo cùng nguyên tắc:

```java
@Select("""
    SELECT id, display_name, state
    FROM account
    WHERE tenant_id = #{tenantId}
      AND display_name = #{displayName}
    """)
List<AccountSummary> findByDisplayName(
    @Param("tenantId") long tenantId,
    @Param("displayName") String displayName
);
```

Text block trong ví dụ cần phiên bản Java hỗ trợ; có thể dùng chuỗi Java thông thường nếu dự án không dùng cú pháp này.

Một provider cũng nên trả cấu trúc SQL có placeholder:

```java
public final class AccountSqlProvider {
    public String findByDisplayName() {
        return "SELECT id, display_name, state FROM account "
            + "WHERE tenant_id = #{tenantId} "
            + "AND display_name = #{displayName}";
    }
}
```

Việc nối những chuỗi SQL hằng trong ví dụ không đưa đầu vào vào cấu trúc câu lệnh. Nguy cơ xuất hiện khi provider nối trực tiếp `displayName`, điều kiện hoặc fragment chưa tin cậy vào SQL trả về.

Khi một provider đã ghép đầu vào thành SQL thô, việc dùng MyBatis để thực thi kết quả không tự sửa được ranh giới đã bị phá đó.

## 12. Kiểu Java, TypeHandler và null vẫn cần đúng

`#{...}` không có nghĩa mọi giá trị được chuyển thành chuỗi. MyBatis dùng kiểu và TypeHandler để truyền dữ liệu theo contract JDBC.

Có thể cần khai báo JDBC type ở một vị trí nullable:

```xml
<update id="updateDisplayName">
  UPDATE account
  SET display_name = #{displayName,jdbcType=VARCHAR}
  WHERE tenant_id = #{tenantId}
    AND id = #{id}
</update>
```

`VARCHAR` chỉ phù hợp nếu kiểu cột và hợp đồng thực tế tương ứng. Không dùng một JDBC type duy nhất cho mọi tham số chỉ để tránh lỗi driver.

Null còn có nghĩa SQL riêng:

```sql
column = NULL
```

không phải cách kiểm tra cột null tương đương `IS NULL`. Nếu API cần tìm các giá trị thiếu, phải viết nhánh SQL có nghĩa phù hợp. Đây là tính đúng đắn của query, khác với việc giá trị được bind an toàn.

Một TypeHandler tùy biến nên chuyển đổi giá trị. Nếu nó hoặc một thành phần khác bắt đầu xây và thực thi SQL từ dữ liệu, phần SQL mới đó lại cần được xem xét theo nguyên tắc tách cấu trúc và giá trị.

## 13. Binding không thay cho kiểm tra đầu vào

Kiểm tra đầu vào vẫn cần để giữ hợp đồng và kiểm soát tài nguyên:

| Loại đầu vào | Kiểm tra có thể cần |
|---|---|
| ID | Đúng kiểu, miền giá trị và quyền truy cập |
| Trạng thái | Thuộc tập trạng thái API cho phép |
| Chuỗi tìm kiếm | Độ dài, null/rỗng và nghĩa wildcard |
| Kích thước trang | Số dương, giới hạn tối đa |
| Collection ID | Số phần tử tối đa, null/rỗng, trùng lặp nếu liên quan |
| Sort | Một lựa chọn cấu trúc trong danh sách cho phép |

Không dùng blacklist như “cấm từ SELECT” hoặc “xóa mọi dấu nháy” làm lớp bảo vệ chính. Những quy tắc đó vừa không mô tả hết cú pháp SQL, vừa có thể phá dữ liệu hợp lệ.

Một tên có dấu nháy không tự là dữ liệu xấu. Một chuỗi chỉ có chữ cái cũng không tự được phép chọn một bảng hoặc cột nhạy cảm.

## 14. Binding không thay cho phân quyền dữ liệu

Query sau có binding nhưng vẫn có thể cho phép đọc sai tài khoản:

```xml
WHERE a.id = #{id}
```

Nếu người dùng chỉ được đọc tài khoản trong tenant hoặc phạm vi cụ thể, query hoặc cơ chế kiểm soát liên quan phải thực thi điều đó:

```xml
WHERE a.tenant_id = #{tenantId}
  AND a.id = #{id}
```

`tenantId` phải đến từ ngữ cảnh đáng tin cậy theo thiết kế, không đơn thuần sao chép từ request rồi coi như đã phân quyền.

Các dấu ngoặc logic cũng quan trọng. Ví dụ tìm theo tên hoặc email trong một tenant nên giữ đúng nhóm:

```xml
WHERE a.tenant_id = #{tenantId}
  AND (
    a.display_name = #{term}
    OR a.email = #{term}
  )
```

Binding không sửa được lỗi ưu tiên `AND`/`OR`, thiếu điều kiện quyền hoặc việc chọn nhầm statement có quyền rộng hơn.

## 15. Xem xét toàn bộ đường dựng SQL

Một mapper XML dùng `#{...}` vẫn có thể bị ảnh hưởng bởi một thành phần khác:

- Plugin nối điều kiện tenant hoặc phân trang từ chuỗi chưa được kiểm soát.
- Provider nhận nguyên một fragment SQL từ request.
- API DSL hoặc SQL builder cho phép chèn biểu thức/raw fragment.
- Stored procedure tự dựng dynamic SQL bằng nối chuỗi.
- Một cấu hình hoặc giá trị đã lưu trong database được đưa lại vào `${...}`.

Dữ liệu lấy từ database không tự trở thành cấu trúc đáng tin cậy. Nó có thể bắt nguồn từ người dùng ở một lần ghi trước. Khi nội dung đã lưu được ghép thành SQL ở lần đọc sau, nguy cơ vẫn tồn tại.

Review cần lần từ nguồn đầu vào tới ranh giới thực thi cuối. Một lần bind ở tầng ngoài không bảo vệ những câu SQL mới được xây không an toàn ở tầng sau.

## 16. Kiểm thử bằng dữ liệu có dấu nháy và chuỗi giống cú pháp

Một bộ dữ liệu thử nghiệm hữu ích có:

- Tên bình thường.
- Tên hợp lệ chứa dấu nháy, chẳng hạn `O'Reilly`.
- Chuỗi thử có hình thức như `x' OR '1'='1`, được dùng như dữ liệu kiểm thử.
- Unicode và giá trị rỗng/null theo hợp đồng.
- Hai tenant có các giá trị tên giống nhau để kiểm tra phạm vi quyền.

Với query khớp chính xác theo tên, kỳ vọng là chỉ hàng có đúng giá trị đó trong phạm vi cho phép được trả về. Không kỳ vọng query trả nhiều hàng chỉ vì nội dung trông giống một điều kiện SQL.

Nếu lớp API từ chối một số chuỗi theo quy tắc nghiệp vụ, vẫn có thể kiểm tra mapper trực tiếp trong môi trường tích hợp để xác nhận binding. Mục đích là kiểm tra cả ranh giới truy cập dữ liệu, không chỉ lớp validation trước nó.

Không cần dùng dữ liệu thật hoặc mục tiêu ngoài hệ thống để thực hiện các kiểm tra này. Schema và dữ liệu thử nghiệm cô lập đã đủ để đối chiếu hành vi.

## 17. Kiểm tra BoundSql và kiểm tra thực thi bổ sung cho nhau

Với một statement có hai giá trị, có thể kiểm tra hai đầu vào khác nhau tạo cùng cấu trúc SQL:

```java
MappedStatement statement = configuration.getMappedStatement(
    "example.account.AccountQueryMapper.findByDisplayName"
);

Map<String, Object> normalParameters = new HashMap<>();
normalParameters.put("tenantId", 7L);
normalParameters.put("displayName", "Mai");

Map<String, Object> unusualParameters = new HashMap<>();
unusualParameters.put("tenantId", 7L);
unusualParameters.put("displayName", "x' OR '1'='1");

BoundSql normal = statement.getBoundSql(normalParameters);
BoundSql unusual = statement.getBoundSql(unusualParameters);

// Assertions theo framework kiểm thử của dự án:
// normal.getSql() bằng unusual.getSql().
// unusual có hai ParameterMapping tương ứng.
// Chuỗi displayName không bị chèn trực tiếp vào unusual.getSql().
```

Đây là một kiểm tra cấu trúc có ích, nhưng chưa chứng minh driver bind và query thực thi đúng trong mọi đường.

Kiểm thử tích hợp với mapper thật cần đối chiếu:

| Tình huống | Điều cần xác nhận |
|---|---|
| Tên có dấu nháy | Đọc đúng giá trị literal, không lỗi cú pháp do tự ghép chuỗi |
| Chuỗi giống cú pháp | Không làm rộng tập kết quả ngoài điều kiện đã định |
| Hai tenant cùng tên | Không trả hàng tenant khác |
| IN nhiều phần tử | Mỗi phần tử được bind, danh sách rỗng không mở rộng query |
| LIKE có `%`/`_` | Đúng nghĩa wildcard hoặc literal mà API đã chọn |
| Sort không hợp lệ | Bị từ chối hoặc về lựa chọn an toàn theo hợp đồng |
| Nhánh SQL động | Mọi giá trị ở mọi nhánh đều giữ đúng binding |
| Provider/plugin | SQL cuối không đưa dữ liệu chưa tin cậy thành cấu trúc |

Nếu plugin tiếp tục biến đổi `BoundSql`, kiểm tra ở giai đoạn phù hợp hoặc thực thi toàn luồng để bao phủ cả phép biến đổi đó.

## 18. Log và thông báo lỗi không được làm lộ dữ liệu ngoài ý định

Khi chẩn đoán, statement ID, nhánh query, số tham số và kiểu dữ liệu thường đã giúp khoanh vùng vấn đề. Không luôn cần ghi nguyên tên, email, token hoặc dữ liệu nhạy cảm vào log.

Một số công cụ hiển thị SQL đã nội suy để dễ đọc. Hình thức đó không tự chứng minh JDBC đã thực thi bằng ghép chuỗi; cần kiểm tra cơ chế binding thật. Ngược lại, một log có dấu hỏi cũng chưa bảo đảm plugin hoặc procedure bên dưới không dựng SQL mới theo cách khác.

Không trả thông báo lỗi database nguyên văn cho client như giao diện lỗi mặc định. Chi tiết schema và SQL có thể phục vụ chẩn đoán nội bộ, trong khi response cần theo hợp đồng lỗi của ứng dụng.

Đây là các yêu cầu xử lý thông tin bổ sung. Chúng không thay thế việc sửa một vị trí nối đầu vào vào SQL.

## 19. Những lớp bảo vệ bổ sung có vai trò riêng

Có thể kết hợp binding với:

- Quyền database vừa đủ cho tài khoản ứng dụng.
- Tách tài khoản chạy migration/generator khỏi tài khoản phục vụ request nếu thiết kế yêu cầu.
- Giới hạn tài nguyên truy vấn và kích thước dữ liệu đầu vào.
- Phân quyền theo use case và phạm vi dữ liệu.
- Review các raw SQL fragment, plugin và provider.

Tắt khả năng chạy nhiều statement trong một lần gọi, nếu driver có tùy chọn đó, không phải một cách thay cho binding. Chỉ thay đổi điều kiện trong một SELECT cũng có thể gây đọc sai dữ liệu mà không cần thêm statement thứ hai.

Không coi việc dùng MyBatis là một bảo đảm tổng quát chống mọi SQL injection. Mức an toàn phụ thuộc cách ứng dụng sử dụng các điểm dựng và thực thi SQL.

## 20. Lỗi thường gặp và cách chỉnh

| Cách viết hoặc giả định | Cách chỉnh |
|---|---|
| `WHERE name = '${name}'` | Dùng `WHERE name = #{name}` cho giá trị |
| `WHERE name = '#{name}'` | Bỏ nháy SQL quanh placeholder |
| `IN (${ids})` nhận chuỗi request | Nhận collection có kiểu và bind từng phần tử bằng foreach |
| `ORDER BY #{column}` để chọn cột | Chọn nhánh SQL tĩnh từ tập được phép |
| `ORDER BY ${requestSort}` | Không đưa trực tiếp đầu vào cấu trúc; dùng mapping/choose được kiểm soát |
| Provider nối nội dung người dùng | Trả cấu trúc SQL với placeholder tương ứng |
| Xóa dấu nháy ở mọi đầu vào | Giữ dữ liệu hợp lệ và dùng binding; validation theo nghĩa nghiệp vụ |
| Tenant rỗng thì bỏ điều kiện | Từ chối ngữ cảnh không hợp lệ hoặc xử lý theo contract an toàn |
| Chỉ kiểm tra mapper XML | Kiểm tra cả plugin, provider, DSL và SQL bên trong procedure |
| Mọi giá trị đã bind nên quyền đã đúng | Kiểm tra riêng điều kiện tenant, ownership và logic AND/OR |

Khi sửa một vị trí không an toàn, tìm những đường dựng SQL cùng kiểu trong phạm vi mã liên quan. Sửa nguyên tắc ở đúng tầng tốt hơn thay một chuỗi mẫu rồi để các biến thể khác tiếp tục dùng nối dữ liệu.

## 21. Nguyên tắc áp dụng

Dùng `#{...}` cho giá trị ở những statement có cơ chế binding phù hợp, giữ SQL cấu trúc do ứng dụng kiểm soát và chọn identifier động từ các lựa chọn được phép. Không đặt nháy quanh placeholder và không tự escape chuỗi để thay cho binding.

Kiểm tra riêng validation, phân quyền và tài nguyên. Kiểm thử bằng dữ liệu có dấu nháy, chuỗi giống cú pháp và các nhánh SQL động thực tế để chứng minh đầu vào vẫn được xử lý như giá trị đến tận ranh giới thực thi.