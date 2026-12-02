# Đặt tên tham số bằng @Param trong Mapper dùng annotation

Trong MyBatis, annotation `@Select`, `@Update`, `@Insert` hoặc `@Delete` xác định statement cần chạy. Annotation `@Param` trên tham số của phương thức xác định tên mà statement dùng để tìm giá trị đầu vào. Hai nhóm annotation này giải quyết những việc khác nhau nhưng cùng tạo thành hợp đồng giữa Java và SQL.

Ví dụ `@Param("tenantId") long organizationId` cho phép SQL dùng `#{tenantId}` dù biến Java mang tên `organizationId`. Tên trong `@Param` là một phần của hợp đồng mapping, không chỉ là ghi chú để người đọc mã dễ hiểu.

Bài học trình bày cách đặt tên rõ ràng, cách tham chiếu đối tượng và danh sách, cùng những lỗi thường xuất hiện khi thay đổi chữ ký Mapper. Các ví dụ dùng SQL viết trực tiếp trong annotation để giữ việc ánh xạ tham số nhất quán trong ứng dụng Java.

## 1. Ví dụ nền tảng: nhiều tham số có tên rõ ràng

Giả sử ứng dụng có bảng `app_user` gồm các cột `id`, `tenant_id`, `email`, `status`. Một tenant là một đơn vị dữ liệu độc lập trong ứng dụng. Truy vấn dưới đây lấy định danh người dùng thuộc đúng tenant và trạng thái:

```java
package com.example.users;

import java.util.List;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;

public interface UserMapper {
    @Select({
        "SELECT id",
        "FROM app_user",
        "WHERE tenant_id = #{tenantId}",
        "  AND status = #{status}",
        "ORDER BY id"
    })
    List<Long> findIdsByStatus(
            @Param("tenantId") long tenantId,
            @Param("status") String status);
}
```

Lời gọi:

```java
List<Long> ids = userMapper.findIdsByStatus(10L, "ACTIVE");
```

Có thể hình dung MyBatis nhận một vùng tên tham số như sau:

```text
"tenantId" -> 10L
"status"   -> "ACTIVE"
```

Đây là mô hình để giải thích cách tra cứu, không phải yêu cầu ứng dụng tự tạo `Map`. Mapper proxy xây dựng cấu trúc tham số phù hợp trước khi thực thi statement.

Đường đi của mỗi giá trị:

```text
Đối số thứ nhất -> @Param("tenantId") -> #{tenantId} -> dấu ? thứ nhất
Đối số thứ hai  -> @Param("status")   -> #{status}   -> dấu ? thứ hai
```

SQL được chuẩn bị có dạng:

```sql
SELECT id
FROM app_user
WHERE tenant_id = ?
  AND status = ?
ORDER BY id
```

`@Param` tạo tên truy cập; `#{...}` yêu cầu bind giá trị. Cơ sở dữ liệu nhận giá trị qua tham số của prepared statement, không nhận chuỗi `#{tenantId}` để tự phân giải.

MyBatis cung cấp `@Param` trong package `org.apache.ibatis.annotations`. Đừng nhầm với annotation cùng tên của thư viện khác, chẳng hạn Spring Data. Import sai có thể vẫn biên dịch nếu thư viện đó có trong classpath nhưng không tạo hợp đồng tên tham số mà MyBatis mong đợi. Xem [tài liệu Mapper Annotations của MyBatis](https://mybatis.org/mybatis-3/java-api.html#mapper-annotations).

## 2. Tên annotation độc lập với tên biến Java

Hai chữ ký sau có cùng hợp đồng tên với SQL:

```java
List<Long> findIdsByStatus(
        @Param("tenantId") long tenantId,
        @Param("status") String status);
```

```java
List<Long> findIdsByStatus(
        @Param("tenantId") long organizationId,
        @Param("status") String accountState);
```

Nếu statement vẫn dùng `#{tenantId}` và `#{status}`, việc đổi tên biến Java không làm đổi tên binding đã khai báo. Ngược lại, đổi thành `@Param("state")` nhưng giữ `#{status}` trong SQL là thay đổi không đồng bộ.

Nên chọn tên theo ý nghĩa nghiệp vụ:

| Tên ít thông tin | Tên rõ nghĩa hơn |
|---|---|
| `a`, `b` | `tenantId`, `userId` |
| `value` | `newEmail` |
| `list` | `userIds` |
| `obj` | `filter`, `command` |
| `v1`, `v2` | `expectedVersion`, `newStatus` |

Quy ước thực hành hữu ích:

- Dùng tên duy nhất trong cùng một phương thức.
- Dùng tên Java dễ đọc, thường theo camelCase.
- Đặt tên cho tất cả tham số dữ liệu khi phương thức có nhiều tham số.
- Tránh dùng `param1`, `param2` làm tên nghiệp vụ vì dễ lẫn với alias tự sinh.
- Khi đổi tên trong `@Param`, tìm mọi biểu thức đang dùng tên đó trong statement tương ứng.

Không dùng `@Param("user.id")` để diễn đạt một thuộc tính lồng nhau. Hãy đặt tên gốc `@Param("user")`, rồi truy cập thuộc tính bằng `#{user.id}`.

Tên tham số phân biệt chữ hoa/chữ thường. `tenantId`, `tenantID` và `TenantId` không nên được xem là các cách viết tương đương. Thiết lập `mapUnderscoreToCamelCase` dành cho ánh xạ kết quả không tự sửa lỗi đặt tên tham số đầu vào.

## 3. Không dùng @Param thì MyBatis dựa vào đâu?

Với nhiều tham số, MyBatis có các alias theo vị trí như `param1`, `param2`. Tên Java thực tế còn phụ thuộc cấu hình và metadata biên dịch. Vì vậy, không nên kết luận “tên biến trong mã nguồn luôn dùng được trong SQL”.

Ví dụ dễ gây phụ thuộc ngầm:

```java
@Select({
    "SELECT id FROM app_user",
    "WHERE tenant_id = #{tenantId} AND status = #{status}"
})
List<Long> findIdsByStatus(long tenantId, String status);
```

Nếu muốn dùng tên khai báo trong chữ ký mà không có `@Param`, dự án cần giữ tên tham số trong bytecode bằng tùy chọn compiler `-parameters` và bật `useActualParamName`. Setting này mặc định là `true`, nhưng riêng setting không bổ sung được metadata đã bị thiếu lúc biên dịch. Xem [cấu hình useActualParamName](https://mybatis.org/mybatis-3/configuration.html#settings).

Một statement dùng `#{param1}` và `#{param2}` có thể hoạt động:

```java
@Select({
    "SELECT id FROM app_user",
    "WHERE tenant_id = #{param1} AND status = #{param2}"
})
List<Long> findIdsByStatus(long tenantId, String status);
```

Tuy nhiên, đổi thứ tự hai tham số sẽ đổi ý nghĩa các alias theo vị trí. Với những tham số có cùng kiểu như hai `long`, trình biên dịch không phát hiện việc truyền nhầm vai trò. Tên nghiệp vụ qua `@Param` giúp câu SQL dễ kiểm tra hơn.

Khi có `@Param`, MyBatis vẫn có thể cung cấp alias `paramN` bổ sung. Hãy thống nhất dùng tên đã khai báo trong statement, tránh trộn `#{tenantId}` với `#{param2}` cho cùng một phương thức.

`RowBounds` và `ResultHandler` là tham số đặc biệt của MyBatis, không phải tham số dữ liệu thông thường để bind vào SQL. Nếu cần `limit` hoặc `offset` ngay trong câu SQL, hãy khai báo các tham số dữ liệu riêng với tên rõ ràng; đừng kỳ vọng `@Param` biến `RowBounds` thành một giá trị SQL.

## 4. Một tham số đơn vẫn có thể dùng @Param

Ví dụ chỉ nhận một định danh:

```java
@Select("SELECT email FROM app_user WHERE id = #{userId}")
String findEmail(@Param("userId") long id);
```

Tên `userId` là lựa chọn tường minh. Nếu sau này thêm `tenantId`, hợp đồng tham số cũ vẫn dễ nhận biết và cập nhật.

Một tham số scalar không có `@Param` có thể hoạt động với placeholder theo cơ chế xử lý kiểu đơn của MyBatis. Điều đó không chứng minh các tên tùy ý ấy sẽ tiếp tục hoạt động sau khi thêm tham số thứ hai hoặc bọc đầu vào thành một đối tượng có tên.

Điểm đáng chú ý hơn là một tham số đối tượng: thêm `@Param` có thể làm đổi đường dẫn truy cập thuộc tính.

### 4.1. Đối tượng không được đặt tên gốc

Giả sử `UserFilter` có getter `getStatus()` và `getMinimumId()`:

```java
@Select({
    "SELECT id FROM app_user",
    "WHERE status = #{status}",
    "  AND id >= #{minimumId}",
    "ORDER BY id"
})
List<Long> findIds(UserFilter filter);
```

Với một POJO đơn không có `@Param`, statement truy cập trực tiếp thuộc tính của đối tượng, như `#{status}`. Không cần tự thêm tiền tố `filter` chỉ vì biến Java tên là `filter`.

### 4.2. Đối tượng được đặt tên gốc

```java
@Select({
    "SELECT id FROM app_user",
    "WHERE status = #{filter.status}",
    "  AND id >= #{filter.minimumId}",
    "ORDER BY id"
})
List<Long> findIds(@Param("filter") UserFilter filter);
```

Giờ đối tượng nằm dưới tên `filter`; statement dùng `filter.status` và `filter.minimumId`. Đây là lý do không nên thêm hoặc xóa `@Param` một cách máy móc mà không kiểm tra SQL liên quan.

Có thể ghi nhớ bằng bảng:

| Chữ ký đầu vào | Đường dẫn trong statement |
|---|---|
| `find(UserFilter filter)` | `#{status}` |
| `find(@Param("filter") UserFilter filter)` | `#{filter.status}` |
| `find(@Param("tenantId") long id, @Param("filter") UserFilter filter)` | `#{tenantId}`, `#{filter.status}` |
| `find(Map<String, Object> values)` với key `status` | `#{status}` |
| `find(@Param("values") Map<String, Object> values)` | `#{values.status}` |

Một lớp DTO có kiểu cụ thể thường giúp IDE và người đọc nhận biết hợp đồng tốt hơn `Map<String, Object>`. Dù vậy, tên thuộc tính trong chuỗi SQL vẫn cần được kiểm chứng khi chạy.

Cơ chế một tham số trực tiếp và tham số được bọc theo tên được thể hiện trong [mã nguồn ParamNameResolver của MyBatis](https://mybatis.org/mybatis-3/xref/org/apache/ibatis/reflection/ParamNameResolver.html).

## 5. Kết hợp đối tượng có tên với SQL động trong annotation

Đây là `UserFilter` tối giản dùng cho ví dụ:

```java
package com.example.users;

public final class UserFilter {
    private final String status;
    private final Long minimumId;

    public UserFilter(String status, Long minimumId) {
        this.status = status;
        this.minimumId = minimumId;
    }

    public String getStatus() { return status; }
    public Long getMinimumId() { return minimumId; }
}
```

Mapper:

```java
@Select({
    "<script>",
    "SELECT id FROM app_user",
    "WHERE tenant_id = #{tenantId}",
    "<if test='filter != null and filter.status != null'>",
    "  AND status = #{filter.status}",
    "</if>",
    "<if test='filter != null and filter.minimumId != null'>",
    "  AND id &gt;= #{filter.minimumId}",
    "</if>",
    "ORDER BY id",
    "</script>"
})
List<Long> searchIds(
        @Param("tenantId") long tenantId,
        @Param("filter") UserFilter filter);
```

Trong ví dụ có hai nơi tham chiếu tên:

- `test='filter != null ...'` đánh giá biểu thức SQL động.
- `#{filter.status}` bind giá trị khi nhánh SQL được đưa vào statement.

Cả hai phải thống nhất với `@Param("filter")`. Đổi tên thành `@Param("criteria")` thì phải đổi cả biểu thức `test` lẫn placeholder.

Thẻ `<script>` cho phép dùng các thẻ SQL động trong annotation. Do nội dung được phân tích như XML, ví dụ viết toán tử so sánh bằng `&gt;=`; các ký tự như `<` và `&` cũng phải được xử lý theo quy tắc XML khi xuất hiện trong nội dung tương ứng. Xem [tài liệu script của MyBatis](https://mybatis.org/mybatis-3/dynamic-sql.html#script).

Nếu `filter` là `null`, truy vấn này vẫn giữ điều kiện tenant nhưng bỏ hai bộ lọc tùy chọn. Đó là quyết định nghiệp vụ trong ví dụ, không phải ý nghĩa mặc định mà `@Param` tự gán cho giá trị `null`.

## 6. Đặt tên danh sách để dùng foreach

Khi nhận danh sách, hãy đặt tên mô tả loại phần tử thay vì phụ thuộc tên ngầm:

```java
@Select({
    "<script>",
    "SELECT id FROM app_user",
    "WHERE tenant_id = #{tenantId}",
    "  AND id IN",
    "<foreach collection='userIds' item='userId'",
    "         open='(' separator=',' close=')'>",
    "  #{userId}",
    "</foreach>",
    "ORDER BY id",
    "</script>"
})
List<Long> findExistingIds(
        @Param("tenantId") long tenantId,
        @Param("userIds") List<Long> userIds);
```

Có ba tên với vai trò khác nhau:

| Tên | Nơi khai báo | Vai trò |
|---|---|---|
| `tenantId` | `@Param("tenantId")` | Giá trị dữ liệu cấp phương thức |
| `userIds` | `@Param("userIds")` | Collection đầu vào cho `foreach` |
| `userId` | `item='userId'` | Biến cục bộ đại diện phần tử đang lặp |

`collection='userIds'` không dùng cú pháp `#{userIds}`. Thuộc tính `collection` cần biểu thức trỏ tới collection; placeholder trong thân vòng lặp bind từng phần tử.

Ví dụ trên yêu cầu `userIds` khác `null`, không rỗng và chứa các định danh hợp lệ. Tầng ứng dụng có thể trả kết quả rỗng ngay nếu danh sách rỗng, hoặc từ chối đầu vào theo hợp đồng. Không nên để nó tạo SQL dạng `AND id IN` thiếu danh sách.

Nếu chỉ truyền một `List` không có `@Param`, MyBatis có các tên tiện ích như `list` và `collection`; với mảng có tên `array`. Khi đã đặt `@Param("userIds")`, hãy dùng chính `userIds`, không mặc định alias `list` vẫn có mặt. Quy tắc bọc collection và array nằm trong [ParamNameResolver](https://mybatis.org/mybatis-3/xref/org/apache/ibatis/reflection/ParamNameResolver.html).

Đặt tên rõ còn giúp việc thêm `tenantId` hoặc một bộ lọc thứ hai ít phụ thuộc vào các ngoại lệ của trường hợp chỉ có một collection.

## 7. Cập nhật với nhiều tham số và xử lý null rõ ràng

Cùng quy tắc tên áp dụng cho `@Update`, không chỉ `@Select`:

```java
import org.apache.ibatis.annotations.Update;

@Update({
    "UPDATE app_user",
    "SET email = #{newEmail,jdbcType=VARCHAR}",
    "WHERE tenant_id = #{tenantId}",
    "  AND id = #{userId}"
})
int changeEmail(
        @Param("tenantId") long tenantId,
        @Param("userId") long userId,
        @Param("newEmail") String newEmail);
```

Ví dụ giả định cột `email` cho phép `NULL`, và `newEmail = null` có nghĩa chủ động xóa email. `jdbcType=VARCHAR` làm rõ kiểu JDBC khi bind một giá trị null. Nếu nghiệp vụ không cho xóa email, hãy từ chối đầu vào trước khi gọi Mapper.

`@Param` không thực hiện những việc sau:

- Không tự kiểm tra chuỗi email hợp lệ.
- Không tự đổi giá trị null thành chuỗi rỗng.
- Không tự mở hoặc commit giao dịch.
- Không tự thêm điều kiện kiểm soát quyền truy cập.
- Không quyết định cách ánh xạ các cột kết quả về đối tượng Java.

Giá trị `int` trả về trong cập nhật thực thi thông thường là số dòng bị tác động. Việc coi `0` là “không tìm thấy”, “không có quyền” hoặc một kết quả nghiệp vụ khác cần được thiết kế riêng. Nếu ứng dụng dùng batch, cách nhận và kiểm tra kết quả cập nhật phải phù hợp cơ chế flush batch.

## 8. @Param không biến tên bảng hoặc tên cột thành tham số giá trị

Ví dụ sau không tạo ra việc sắp xếp động theo cột như nhiều người kỳ vọng:

```java
@Select("SELECT id FROM app_user ORDER BY #{sortColumn}")
List<Long> findSortedIds(@Param("sortColumn") String sortColumn);
```

`#{sortColumn}` là một giá trị bind. Tùy cơ sở dữ liệu, câu lệnh có thể bị từ chối hoặc không mang ý nghĩa sắp xếp theo identifier được truyền vào. Prepared statement không dùng placeholder giá trị để thay tên cột hay từ khóa SQL.

Đổi thành `${sortColumn}` là đổi sang chèn chuỗi trực tiếp. Việc có `@Param` không kiểm soát nội dung chuỗi đó. Với một tập lựa chọn sắp xếp nhỏ, có thể viết các nhánh cố định:

```java
@Select({
    "<script>",
    "SELECT id FROM app_user",
    "WHERE tenant_id = #{tenantId}",
    "<choose>",
    "  <when test='sortBy == &quot;email&quot;'>ORDER BY email, id</when>",
    "  <otherwise>ORDER BY id</otherwise>",
    "</choose>",
    "</script>"
})
List<Long> findSortedIds(
        @Param("tenantId") long tenantId,
        @Param("sortBy") String sortBy);
```

Các fragment `ORDER BY` ở đây do mã nguồn định nghĩa. `sortBy` chỉ chọn giữa các fragment đã có, không trở thành một đoạn SQL tự do. Đây là khác biệt giữa đặt tên đầu vào và quyết định đầu vào được phép điều khiển cấu trúc truy vấn đến đâu.

## 9. Chẩn đoán BindingException theo hợp đồng tên

Lỗi thường gặp có dạng:

```text
Parameter 'status' not found.
Available parameters are [tenantId, state, param1, param2]
```

Thứ tự hoặc tập tên hiển thị có thể khác tùy phương thức và cấu hình. Thông điệp trên cho biết statement đang tìm `status`, trong khi vùng tên hiện có `state`.

Ví dụ không đồng bộ:

```java
@Select({
    "SELECT id FROM app_user",
    "WHERE tenant_id = #{tenantId} AND status = #{status}"
})
List<Long> findIdsByStatus(
        @Param("tenantId") long tenantId,
        @Param("state") String status);
```

Cách sửa là chọn một hợp đồng và đồng bộ hai phía, chẳng hạn giữ `@Param("status")` với `#{status}`. Đổi tên biến Java `status` thành `state` mà giữ annotation cũ không sửa được lỗi này.

Một trình tự chẩn đoán thực tế:

1. Xác nhận import đúng `org.apache.ibatis.annotations.Param`.
2. Liệt kê tên gốc từ các `@Param` của phương thức đang được gọi.
3. So sánh với tên gốc trong `#{...}`, `test`, `collection` và `bind` nếu có.
4. Với đường dẫn lồng nhau, kiểm tra getter hoặc key tương ứng của đối tượng bên trong.
5. Kiểm tra xem thay đổi gần đây có thêm hoặc bỏ `@Param` trên một tham số POJO hay collection không.
6. Chạy đúng phương thức qua Mapper thật để quan sát lỗi binding và kết quả SQL.

Phân biệt hai nhóm lỗi:

| Biểu hiện | Hướng kiểm tra |
|---|---|
| Không tìm thấy tham số gốc như `filter` | Tên `@Param`, vùng tên nhiều tham số, tiền tố bị thiếu hoặc thừa |
| Có `filter` nhưng không đọc được `minimumId` | Thuộc tính DTO, getter, key của Map, đối tượng bên trong |
| Không tìm thấy `userIds` trong `foreach` | Tên collection và chữ ký Mapper |
| SQL thiếu phần `IN (...)` | Danh sách rỗng, SQL động và chính sách đầu vào |
| Không báo lỗi nhưng dữ liệu lọc sai | Giá trị truyền vào, điều kiện SQL, vai trò tham số bị đổi |

Không phải mọi lỗi tham số đều là lỗi tên. Nếu tên đúng nhưng giá trị có kiểu không phù hợp, hãy kiểm tra `TypeHandler`, kiểu JDBC và schema thay vì tiếp tục đổi `@Param`.

## 10. Kiểm chứng những điều trình biên dịch không thấy

Annotation chứa chuỗi SQL, nên Java compiler không đối chiếu đầy đủ `@Param("status")` với `#{status}`. Một kiểm thử chỉ mock Mapper sẽ không kiểm tra được bước này.

Với dữ liệu minh họa:

| id | tenant_id | status |
|---|---|---|
| 1 | 10 | ACTIVE |
| 2 | 10 | DISABLED |
| 3 | 20 | ACTIVE |

Các ca kiểm chứng nên bao gồm:

- `findIdsByStatus(10, "ACTIVE")` chỉ trả định danh `1`.
- Đổi thứ tự đối số khi gọi không được vô tình lọc sai tenant nếu các kiểu cho phép nhầm; dữ liệu kiểm thử cần có nhiều tenant để phát hiện điều kiện thiếu hoặc sai.
- Đổi tên biến Java nhưng giữ nguyên tên `@Param` không làm đổi hành vi binding.
- `searchIds(10, null)` tuân thủ chính sách bộ lọc tùy chọn đã định.
- `searchIds(10, filter)` dùng đúng tiền tố `filter` và các thuộc tính của DTO.
- `findExistingIds` với danh sách nhiều phần tử bind từng định danh; danh sách rỗng được xử lý trước hoặc theo chính sách SQL đã thiết kế.
- `changeEmail` xử lý giá trị null đúng hợp đồng và không ảnh hưởng người dùng thuộc tenant khác.

Các kiểm thử này nên chạy với Mapper được MyBatis đăng ký thật và cơ sở dữ liệu phù hợp với SQL đang dùng. Không cần viết kiểm thử chỉ để xác nhận annotation có tồn tại bằng reflection nếu điều cần bảo vệ là hành vi truy vấn.

Tên được khai báo bằng `@Param` là cầu nối giữa chữ ký Java và các biểu thức trong statement. Giữ tên gốc rõ ràng, đồng bộ đường dẫn thuộc tính và kiểm chứng qua truy vấn thật sẽ giúp Mapper dùng annotation dễ thay đổi mà vẫn giữ cách ánh xạ tham số nhất quán.