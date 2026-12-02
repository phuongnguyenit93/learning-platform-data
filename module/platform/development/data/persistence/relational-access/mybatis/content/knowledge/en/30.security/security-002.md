# Rủi ro thay thế trực tiếp chuỗi bằng `${...}`

Trong MyBatis, `${...}` chèn giá trị vào văn bản SQL. Nếu giá trị đó chịu ảnh hưởng từ dữ liệu không đáng tin cậy, nó có thể thay đổi cấu trúc câu lệnh thay vì chỉ đóng vai trò dữ liệu. Đây là một nguồn SQL injection quan trọng trong ứng dụng dùng mapper XML, annotation hoặc SQL provider.

Quy tắc xuất phát là: **giá trị dữ liệu dùng `#{...}`; các thành phần cấu trúc SQL phải được lựa chọn từ một tập đã kiểm soát**. Không thay `${...}` bằng một bước nối chuỗi khác rồi coi rủi ro đã được xử lý.

## 1. `${...}` và `#{...}` khác nhau ở thời điểm tạo SQL

Xét hai mapper:

```xml
<select id="findByEmailUnsafe"
        resultType="com.example.user.persistence.UserRow">
    SELECT id, display_name, email
    FROM app_user
    WHERE email = '${email}'
</select>
```

```xml
<select id="findByEmail"
        resultType="com.example.user.persistence.UserRow">
    SELECT id, display_name, email
    FROM app_user
    WHERE email = #{email}
</select>
```

Luồng xử lý khác nhau:

```text
${email}
    |
    v
Đưa nội dung email vào chuỗi SQL
    |
    v
JDBC nhận một câu SQL đã chứa nội dung đó
```

```text
#{email}
    |
    v
Tạo vị trí tham số trong SQL, thường là ?
    |
    v
ParameterHandler/TypeHandler gán giá trị riêng qua JDBC
```

Với `#{email}`, nội dung giá trị không được dùng để tạo thêm toán tử, từ khóa hoặc comment trong câu SQL. Với `${email}`, nội dung đã trở thành một phần của văn bản mà database sẽ phân tích.

| Đặc điểm | `#{...}` | `${...}` |
|---|---|---|
| Vai trò chính | Gán giá trị tham số | Thay văn bản trực tiếp |
| SQL nhận giá trị qua binding | Có trong cơ chế prepared statement thông thường | Không nhờ chính token `${...}` |
| Nội dung được coi là cú pháp SQL | Không, giá trị được bind riêng | Có thể |
| Dùng cho email, ID, ngày, số tiền | Nên dùng | Không dùng với dữ liệu bên ngoài |
| Dùng để thay tên bảng/cột | Không phải cơ chế thay identifier | Có thể thay văn bản nhưng phải kiểm soát nghiêm ngặt |

## 2. Một ví dụ cho thấy cấu trúc truy vấn bị đổi

Giả sử mapper không an toàn nhận giá trị giả lập sau trong một bài kiểm thử:

```text
x' OR '1'='1
```

Với:

```sql
WHERE email = '${email}'
```

SQL sau thay thế có thể là:

```sql
WHERE email = 'x' OR '1'='1'
```

Truy vấn không còn chỉ so sánh email. Một biểu thức luôn đúng đã trở thành một phần của điều kiện SQL, làm tập kết quả mở rộng ngoài dự kiến.

Với mapper tham số hóa:

```sql
WHERE email = ?
```

JDBC nhận toàn bộ chuỗi `x' OR '1'='1` như một giá trị cần so sánh. Các ký tự dấu nháy và từ `OR` không được phân tích như một điều kiện mới của truy vấn.

Ví dụ dùng dữ liệu giả để minh họa ranh giới giữa cú pháp và giá trị. Không cần nhiều câu lệnh hoặc khả năng thực thi nhiều statement để SQL injection gây hại; thay đổi một điều kiện trong một câu SELECT đã đủ làm sai phạm vi dữ liệu được đọc.

## 3. Prepared statement không cứu một SQL đã bị nối sai

Một hiểu nhầm thường gặp là:

> MyBatis dùng `PreparedStatement`, nên chèn `${...}` vào mapper vẫn an toàn.

Prepared statement chỉ giúp giữ ranh giới cho những giá trị được truyền qua vị trí tham số. Nếu ứng dụng đã tạo chuỗi SQL chứa nội dung không đáng tin trước khi gọi `prepareStatement`, database vẫn phân tích chuỗi đó như SQL.

```text
Dữ liệu không đáng tin
        |
        v
Chèn vào chuỗi SQL bằng ${...}
        |
        v
prepareStatement(chuỗi SQL đã bị thay đổi)
```

Ở thời điểm chuẩn bị statement, ranh giới đã bị mất. Việc một số giá trị khác trong cùng truy vấn dùng `#{...}` không làm phần `${...}` trở nên an toàn.

## 4. Cách viết đúng cho giá trị dữ liệu

Interface mapper:

```java
package com.example.user.persistence;

import org.apache.ibatis.annotations.Param;

public interface UserMapper {
    UserRow findByEmail(@Param("email") String email);
}
```

XML:

```xml
<mapper namespace="com.example.user.persistence.UserMapper">

    <select id="findByEmail"
            resultType="com.example.user.persistence.UserRow">
        SELECT id, display_name, email
        FROM app_user
        WHERE email = #{email}
    </select>

</mapper>
```

`UserRow` cần có cấu trúc ánh xạ phù hợp với các cột được chọn; có thể dùng `resultMap` tường minh nếu dự án không dùng quy ước ánh xạ tên cột.

Không thêm dấu nháy quanh placeholder:

```xml
WHERE email = #{email}
```

Không viết:

```xml
WHERE email = '#{email}'
```

Dấu `?` mà MyBatis tạo phải ở vị trí tham số SQL, không phải bên trong một literal có dấu nháy. Việc biểu diễn chuỗi, số, thời gian hoặc kiểu đặc thù được xử lý qua JDBC và `TypeHandler` phù hợp.

`@Param` chỉ đặt tên tham số để XML truy cập. Nó không kiểm tra độ an toàn của một giá trị nếu bạn vẫn dùng `${email}`.

## 5. `#{...}` không thay được tên bảng hoặc tên cột

Ví dụ sau không có nghĩa “sắp xếp theo cột mà client chọn”:

```xml
ORDER BY #{sortColumn}
```

Một tham số JDBC đại diện cho giá trị, không biến thành identifier SQL. Tùy database và vị trí, câu lệnh có thể bị từ chối hoặc có ý nghĩa như sắp xếp theo một giá trị, không phải theo tên cột mong muốn.

Tương tự:

```xml
SELECT * FROM #{tableName}
```

không phải cách tham số hóa tên bảng.

Vì identifier không thể được xử lý như giá trị thông thường, cần thay đổi thiết kế: chọn giữa các đoạn SQL đã biết thay vì nhận một đoạn cấu trúc SQL từ client.

## 6. Dùng `<choose>` cho lựa chọn sắp xếp

Giả sử API chỉ cho phép hai kiểu sắp xếp:

```text
NAME_ASC
CREATED_DESC
```

Mapper nhận một khóa đã được validation:

```java
List<UserRow> findUsers(
    @Param("tenantId") long tenantId,
    @Param("sortKey") String sortKey
);
```

SQL chọn các đoạn cố định:

```xml
<select id="findUsers" resultMap="userRowMap">
    SELECT id, display_name, email, created_at
    FROM app_user
    WHERE tenant_id = #{tenantId}

    ORDER BY
    <choose>
        <when test="sortKey == 'NAME_ASC'">
            display_name ASC, id ASC
        </when>
        <otherwise>
            created_at DESC, id DESC
        </otherwise>
    </choose>
</select>
```

Các tên cột và từ khóa `ASC`, `DESC` đều nằm trong mã được review. Client chỉ chọn một khóa, không cung cấp biểu thức SQL.

Ví dụ dùng thứ tự mặc định ở `<otherwise>`. Nếu hợp đồng API yêu cầu từ chối khóa lạ, validation phải làm điều đó trước khi gọi mapper; không dựa vào fallback để báo lỗi đầu vào.

Cột phân định `id` giúp thứ tự rõ khi có nhiều dòng cùng tên hoặc cùng thời điểm. Tính đúng đắn của phân trang vẫn cần được kiểm tra riêng với dữ liệu và thay đổi đồng thời.

## 7. Khi thật sự cần chèn một identifier

Một số hệ thống có nhu cầu chọn schema, bảng hoặc biểu thức từ cấu hình nội bộ. Nếu không thể biểu diễn bằng các statement cố định hoặc `<choose>`, việc thay văn bản cần đi qua một ranh giới được kiểm soát:

```text
Khóa lựa chọn từ bên ngoài
            |
            v
Kiểm tra quyền và tra bảng ánh xạ cho phép
            |
            v
Giá trị SQL cố định do ứng dụng sở hữu
            |
            v
Vị trí chèn identifier đã xác định
```

Ví dụ về bảng ánh xạ khái niệm:

| Khóa API | Biểu thức do ứng dụng định nghĩa |
|---|---|
| `name` | `u.display_name` |
| `created` | `u.created_at` |

Điều kiện để ranh giới này có ý nghĩa:

- Không dùng lại chuỗi đầu vào làm biểu thức khi không tìm thấy khóa.
- Không nối thêm một phần tùy ý từ request vào giá trị đã tra.
- Không dùng tên schema tenant chưa được xác minh quyền.
- Tập giá trị đầu ra phải nhỏ, được sở hữu và review như mã SQL.
- Đường gọi mapper không được vô tình mở cho nơi khác truyền chuỗi tự do.

Kiểm tra bằng regex như “chỉ có chữ, số và dấu gạch dưới” không thay thế allowlist. Một tên bảng nhạy cảm vẫn có thể hoàn toàn đúng regex. Identifier đúng cú pháp chưa có nghĩa người gọi được phép truy cập nó.

## 8. Không dùng `${...}` cho `LIMIT`, `OFFSET` chỉ vì chúng là số

Ví dụ không nên dùng với giá trị request:

```xml
LIMIT ${limit} OFFSET ${offset}
```

Với dialect và driver hỗ trợ binding ở các vị trí này, dùng:

```xml
LIMIT #{limit} OFFSET #{offset}
```

Đồng thời kiểm tra:

- `limit` nằm trong khoảng ứng dụng cho phép.
- `offset` không âm và không tràn kiểu khi tính.
- Có thứ tự `ORDER BY` phù hợp.
- Truy vấn không bị buộc xử lý khối lượng dữ liệu quá lớn chỉ vì đầu vào vẫn hợp lệ về cú pháp.

Nếu một cú pháp cụ thể không hỗ trợ placeholder ở vị trí cần dùng, phải thiết kế cách tạo literal từ kiểu số đã kiểm tra và thành phần nội bộ có phạm vi rõ. Không lấy giới hạn của một dialect làm lý do chèn chuỗi request thô.

Tham số hóa bảo vệ ranh giới cú pháp; validation còn bảo vệ miền giá trị và tài nguyên hệ thống. Hai trách nhiệm cần đi cùng nhau.

## 9. `LIKE` có hai loại rủi ro khác nhau

Cách ghép trực tiếp không an toàn:

```xml
WHERE display_name LIKE '%${term}%'
```

Giá trị `term` có thể phá ranh giới literal. Thay vào đó, tạo pattern rồi bind:

```xml
WHERE display_name LIKE #{pattern}
```

Nếu muốn tìm chứa chuỗi, có thể tạo `%...%` ở Java. Tuy nhiên, `%` và `_` bên trong giá trị tìm kiếm còn có ý nghĩa wildcard của `LIKE`. Đây là vấn đề ngữ nghĩa tìm kiếm, khác với SQL injection.

Nếu hợp đồng cần coi ký tự người dùng là văn bản nguyên dạng, có thể dùng một ký tự escape cố định. Ví dụ với database hỗ trợ cú pháp `ESCAPE` tương ứng:

```java
static String literalContainsPattern(String term) {
    if (term == null) {
        throw new IllegalArgumentException("term is required");
    }

    String escaped = term
        .replace("!", "!!")
        .replace("%", "!%")
        .replace("_", "!_");

    return "%" + escaped + "%";
}
```

```xml
WHERE display_name LIKE #{pattern} ESCAPE '!'
```

Thay ký tự escape trước, rồi mới thay wildcard. Cần kiểm tra cú pháp, collation và hành vi trên database mục tiêu, đồng thời giới hạn độ dài hoặc chi phí truy vấn theo yêu cầu.

Một pattern được bind vẫn có thể cho kết quả quá rộng nếu cho phép wildcard. Điều đó không có nghĩa placeholder bị phá; nó có nghĩa API chưa xác định rõ ý nghĩa của tìm kiếm.

## 10. `<bind>` không phải bộ khử SQL injection

Có thể dùng `<bind>` để tạo một giá trị rồi bind nó:

```xml
<bind name="pattern" value="'%' + term + '%'"/>

SELECT id, display_name
FROM app_user
WHERE display_name LIKE #{pattern}
```

Trong ví dụ này, ranh giới giá trị được giữ bởi `#{pattern}`. `<bind>` chỉ tạo biến bổ sung từ biểu thức đã định nghĩa trong mapper; nó không tự làm nội dung an toàn để chèn vào SQL.

Nếu đổi sang:

```xml
WHERE display_name LIKE '${pattern}'
```

thì rủi ro thay văn bản vẫn tồn tại. Tương tự, `<bind>` không tự escape `%` và `_` theo ngữ nghĩa tìm kiếm literal; nếu cần điều đó, phải thực hiện rõ như phần trước.

## 11. Danh sách giá trị dùng `<foreach>`, không nhận đoạn `IN` thô

Không nhận một chuỗi như `"1,2,3"` rồi đưa trực tiếp vào SQL:

```xml
WHERE id IN (${ids})
```

Thay vào đó, truyền collection có kiểu rõ:

```java
List<UserRow> findByIds(
    @Param("tenantId") long tenantId,
    @Param("ids") List<Long> ids
);
```

```xml
WHERE tenant_id = #{tenantId}
  AND id IN
<foreach collection="ids"
         item="id"
         open="("
         separator=","
         close=")">
    #{id}
</foreach>
```

Mỗi phần tử trở thành một giá trị được bind. Cần kiểm tra danh sách rỗng, giới hạn số phần tử và miền giá trị. Không xử lý danh sách rỗng bằng cách bỏ luôn điều kiện hạn chế dữ liệu nếu điều đó làm thay đổi phạm vi truy vấn ngoài hợp đồng.

Một tham số `#{ids}` đơn lẻ cũng không tự mở rộng một collection thành số lượng placeholder tùy ý. Nếu dùng kiểu mảng đặc thù của database, cần một thiết kế binding hoặc `TypeHandler` phù hợp riêng.

## 12. Annotation và SQL provider có cùng ranh giới

Rủi ro không chỉ nằm trong XML:

```java
@Select("SELECT id, email FROM app_user WHERE email = '${email}'")
UserRow findByEmailUnsafe(@Param("email") String email);
```

Cách dùng placeholder:

```java
@Select("SELECT id, email FROM app_user WHERE email = #{email}")
UserRow findByEmail(@Param("email") String email);
```

Với SQL provider, đoạn Java nối dữ liệu vào chuỗi SQL cũng có vấn đề tương tự:

```java
return "SELECT id FROM app_user WHERE email = '" + email + "'";
```

Chuyển từ XML sang provider không tự tạo cơ chế bảo vệ. Provider cần trả về SQL sử dụng placeholder phù hợp và để MyBatis bind giá trị, hoặc dùng một cơ chế xây dựng SQL có hợp đồng tham số hóa rõ.

Các phần SQL cố định như tên bảng, tên cột, toán tử hoặc nhánh điều kiện có thể được tạo bởi mã nguồn do nhóm sở hữu. Phần giá trị từ request vẫn phải được giữ riêng.

## 13. Dữ liệu từ database cũng có thể không đáng tin

Một giá trị đã lưu trong database chưa chắc là SQL an toàn. Nó có thể có nguồn gốc từ form, import, message hoặc hệ thống khác.

Ví dụ:

```text
Người dùng nhập một giá trị
        |
        v
Ứng dụng lưu bằng prepared statement
        |
        v
Tác vụ báo cáo đọc giá trị đó
        |
        v
Ghép bằng ${...} vào một truy vấn mới
```

Lần lưu đầu tiên an toàn không làm lần dùng sau an toàn. Ranh giới phải được giữ tại mỗi lần một giá trị đi vào câu SQL. Không dùng nhãn “dữ liệu nội bộ” thay cho việc lần theo nguồn và quyền thay đổi dữ liệu.

Tương tự, cấu hình có thể bị quản lý bằng giao diện hoặc dữ liệu từ xa. Nếu giá trị có thể được một đối tượng không được quyền viết SQL thay đổi, không coi nó như một hằng SQL đã được review.

## 14. Phân biệt `${...}` trong SQL và placeholder cấu hình

Cùng hình thức `${...}` có thể xuất hiện trong nhiều lớp cấu hình, chẳng hạn thay property khi nạp cấu hình hoặc thay văn bản trong SQL động. Khi rà soát, cần xác định:

- Token được xử lý ở giai đoạn nào?
- Giá trị đến từ file cấu hình đã kiểm soát, biến môi trường hay request?
- Ai có thể thay đổi giá trị đó?
- Kết quả có đi vào vị trí SQL có ý nghĩa cú pháp không?

Một property cố định do nhóm triển khai sở hữu khác với một biến mapper lấy từ request. Tuy nhiên, không nên đánh dấu an toàn chỉ bằng tên token như `safeTable` hoặc `internalSql`. Nguồn dữ liệu và đường đi thực tế mới quyết định rủi ro.

## 15. Vì sao escape thủ công và danh sách chặn thường thất bại?

Các cách như thay `'` bằng `''`, xóa từ `OR`, cấm dấu chấm phẩy hoặc cấm comment không tạo một lời giải tổng quát.

Chúng có các giới hạn:

- Quy tắc khác nhau giữa chuỗi, identifier và các vị trí cú pháp khác.
- Dialect, chế độ SQL và encoding có thể ảnh hưởng cách diễn giải.
- Không cần dấu chấm phẩy để thay đổi điều kiện trong một statement.
- Dữ liệu hợp lệ có thể bị phá, chẳng hạn tên có dấu nháy.
- Các phép nối hoặc nhánh SQL khác có thể bỏ qua bước xử lý.

Không cần tự xây dựng một bộ phát hiện “chuỗi giống tấn công” để quyết định giá trị nào được bind. Với giá trị dữ liệu, bind mọi giá trị bằng cùng cơ chế đúng. Validation phục vụ yêu cầu nghiệp vụ và giới hạn đầu vào, không thay thế placeholder.

## 16. Kiểm thử cấu trúc SQL không thay đổi theo dữ liệu

Có thể kiểm tra một mapped statement bằng `BoundSql`. Ví dụ minh họa với statement `findByEmail`:

```java
String statementId =
    "com.example.user.persistence.UserMapper.findByEmail";

MappedStatement statement =
    configuration.getMappedStatement(statementId);

String payload = "x' OR '1'='1";

BoundSql baseline = statement.getBoundSql(
    Map.of("email", "normal@example.test")
);
BoundSql candidate = statement.getBoundSql(
    Map.of("email", payload)
);

assertEquals(baseline.getSql(), candidate.getSql());
assertEquals(1, candidate.getParameterMappings().size());
assertEquals(
    "email",
    candidate.getParameterMappings().get(0).getProperty()
);
assertFalse(candidate.getSql().contains(payload));
```

Các kiểu `MappedStatement` và `BoundSql` thuộc `org.apache.ibatis.mapping`, `Map` thuộc `java.util`; các assertion thuộc framework kiểm thử của dự án. `configuration` là MyBatis configuration đã nạp mapper cần kiểm tra.

Kiểm thử này cho thấy giá trị không đi vào SQL văn bản và vẫn có mapping tương ứng. Nó chưa chứng minh toàn bộ truy vấn có đúng phân quyền hoặc điều kiện tenant; đó là các hợp đồng cần kiểm thử riêng.

Nên có kiểm thử tích hợp với dữ liệu giả:

- Một giá trị chứa dấu nháy không làm truy vấn lỗi do nối chuỗi.
- Một chuỗi giống biểu thức SQL không mở rộng tập kết quả.
- Giá trị không tồn tại trả kết quả rỗng hoặc `null` đúng hợp đồng.
- Các nhánh SQL động vẫn dùng placeholder.
- Sort key không hợp lệ bị từ chối hoặc xử lý theo chính sách đã định.
- Collection rỗng không làm mất điều kiện hạn chế dữ liệu.

Không ghi payload, SQL chứa dữ liệu thật hoặc toàn bộ parameter object vào log vận hành chỉ để chứng minh kiểm thử đã chạy.

## 17. Quy trình rà soát các vị trí `${...}`

Khi tìm thấy một vị trí thay văn bản, lần lượt phân loại:

| Câu hỏi | Hướng xử lý |
|---|---|
| Đây có phải giá trị dữ liệu không? | Chuyển sang `#{...}` và binding phù hợp |
| Đây là lựa chọn cột, sort hoặc nhánh cấu trúc? | Dùng SQL cố định, `<choose>` hoặc allowlist nội bộ |
| Đây là tên schema/bảng được chọn động? | Kiểm tra quyền, nguồn ánh xạ và tập identifier được phép |
| Giá trị đi qua `<bind>` hoặc provider? | Theo dõi đến điểm đưa vào SQL, không kết luận sớm |
| Nó đến từ dữ liệu đã lưu? | Vẫn xét nguồn ban đầu và giữ binding ở lần dùng mới |
| Nó là placeholder cấu hình? | Xác định giai đoạn xử lý và ai kiểm soát cấu hình |
| Không xác định được nguồn? | Chưa chấp nhận là an toàn; làm rõ đường đi dữ liệu |

Đồng thời tìm các phép nối SQL trong Java. Một lần tìm ký tự `${` không phát hiện được mọi SQL injection nếu provider hoặc helper còn nối giá trị trực tiếp.

## 18. Những lớp bảo vệ còn lại

Tham số hóa đúng cần đi cùng các biện pháp phù hợp với ứng dụng:

- Kiểm tra quyền trên đối tượng và tenant, kể cả khi ID được bind an toàn.
- Giới hạn quyền database của tài khoản ứng dụng theo nhu cầu thực tế.
- Validation miền giá trị, kích thước trang, độ dài tìm kiếm và số phần tử danh sách.
- Xử lý lỗi không làm lộ SQL, schema hoặc dữ liệu nhạy cảm cho client.
- Quan sát và kiểm thử các đường truy vấn quan trọng.

Một truy vấn dùng toàn bộ `#{...}` vẫn có thể đọc dữ liệu của người khác nếu thiếu điều kiện phân quyền. Ngược lại, phân quyền ở tầng service cũng không hợp thức hóa việc ghép dữ liệu không đáng tin vào SQL.

## 19. Tự kiểm tra kiến thức

**Tại sao `PreparedStatement` không làm `${email}` an toàn?**

Vì nội dung email đã được chèn vào SQL trước khi statement được chuẩn bị. Chỉ giá trị qua placeholder mới được giữ riêng khỏi cú pháp.

**Có thể dùng `#{columnName}` để chọn cột sắp xếp không?**

Không theo ý nghĩa thay identifier. Hãy chọn một đoạn `ORDER BY` cố định từ tập lựa chọn đã kiểm soát.

**`<bind>` có khử nguy cơ từ `${pattern}` không?**

Không. `<bind>` tạo một giá trị; điểm sử dụng giá trị đó vẫn quyết định nó được bind hay bị chèn trực tiếp.

**Một giá trị đọc từ database có thể dùng `${...}` tự do không?**

Không. Nó có thể bắt nguồn từ dữ liệu bên ngoài. Mỗi lần đưa dữ liệu vào SQL đều phải giữ ranh giới giá trị và cấu trúc.

**Dùng `#{pattern}` có tự coi `%` và `_` là ký tự thường của `LIKE` không?**

Không. Nó bảo vệ ranh giới SQL, nhưng wildcard vẫn có ngữ nghĩa của `LIKE`. Nếu muốn tìm literal, cần xử lý escape theo hợp đồng và dialect.

Trong MyBatis, SQL tường minh giúp nhìn rõ nơi dữ liệu đi vào câu lệnh. Hãy giữ giá trị ở cơ chế binding và giữ cấu trúc SQL trong phần mã hoặc cấu hình đã được kiểm soát; đó là ranh giới cốt lõi khi xử lý mọi vị trí `${...}`.