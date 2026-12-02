# Tham số nội bộ và đối tượng nguồn _parameter

## 1. Mục tiêu và phạm vi

Trong chương **Tham số** của module **MYBATIS**, `_parameter` giúp trả lời một câu hỏi quan trọng khi viết SQL động: đối tượng đầu vào gốc mà câu lệnh đang nhìn thấy thực sự là gì?

Một phương thức nhận đúng một đối số Java chưa chắc cung cấp chính đối số đó làm gốc. Khi thêm `@Param`, truyền collection hoặc dùng nhiều đối số, MyBatis có thể tạo một cấu trúc chứa các tên tham số. Nếu không nhận diện cấu trúc này, biểu thức kiểm tra NULL và đường dẫn thuộc tính rất dễ sai.

Bài học tập trung vào ngữ cảnh SQL động thông thường của MyBatis 3, nơi các thẻ như `if`, `choose`, `bind` và `foreach` được đánh giá. Việc hiểu đối tượng nguồn hỗ trợ mục tiêu của module: chủ động viết SQL đồng thời ánh xạ tham số và kết quả Java nhất quán, trước khi mở rộng sang TypeHandler, giao dịch, cache, batch và tích hợp Spring Boot.

Sau bài học, bạn có thể:

- Mô tả `_parameter` với scalar, DTO, Map và tham số có tên.
- Phân biệt NULL của đối tượng gốc với NULL của giá trị bên trong.
- Sử dụng `_parameter` trong biểu thức động và bind một cách có chủ đích.
- Nhận diện vai trò khác nhau của `_databaseId`, biến bind và biến foreach.
- Tránh dùng các tên nội bộ làm tên tham số nghiệp vụ.

## 2. Ngữ cảnh SQL động gồm những gì?

Trước khi thực thi một câu lệnh động, MyBatis đánh giá các biểu thức để quyết định phần SQL nào xuất hiện và giá trị nào cần được bind.

Có thể hình dung:

```text
Đối số phương thức Mapper
    -> Phân giải và đặt tên tham số
    -> Đối tượng tham số nguồn
    -> Ngữ cảnh SQL động
         _parameter
         _databaseId
         các tên truy cập tham số
         biến tạo bởi bind
         biến lặp của foreach
    -> SQL cuối cùng cùng các mapping tham số
    -> JDBC bind và thực thi
```

Đây là mô hình khái niệm. Các giá trị không nhất thiết đều là những trường được thêm vào DTO của ứng dụng.

Ví dụ, DTO `UserSearch` không cần khai báo một thuộc tính Java tên `_parameter`. MyBatis cung cấp tham chiếu đó trong ngữ cảnh đánh giá SQL động.

Trong XML, thuộc tính `test` và `value` của các thẻ tương ứng thường được diễn giải bằng OGNL. Chúng không phải chuỗi SQL được gửi nguyên vẹn đến cơ sở dữ liệu.

## 3. _parameter là đối tượng nguồn của câu lệnh

`_parameter` tham chiếu đối tượng tham số gốc được đưa vào ngữ cảnh động sau bước xử lý đầu vào tương ứng.

Từ “gốc” ở đây có nghĩa là gốc mà câu lệnh MyBatis nhận được, không nhất thiết là biến đầu tiên trong mã Java của người gọi.

| Chữ ký/đầu vào | Hình dạng gốc thường gặp | Đường truy cập minh họa trong ngữ cảnh động |
| --- | --- | --- |
| Một scalar trực tiếp, không @Param | Chính scalar đó | `_parameter` |
| Một DTO trực tiếp, không @Param | Chính DTO đó | `_parameter.status` |
| Một Map trực tiếp, không @Param | Map được truyền vào | `_parameter.status` theo key của Map |
| Một scalar có @Param("status") | Cấu trúc tham số có tên | `_parameter.status` |
| Một DTO có @Param("query") | Cấu trúc chứa entry query | `_parameter.query.status` |
| Nhiều đối số có @Param | Cấu trúc chứa các tên tương ứng | `_parameter.tenantId`, `_parameter.status` |
| Một collection hoặc mảng | Có thể được bọc theo quy tắc collection của MyBatis | Tham chiếu tên collection được hỗ trợ hoặc tên @Param |

Bảng mô tả các trường hợp Mapper thông thường. Nếu gọi `SqlSession` trực tiếp, đối tượng gốc còn phụ thuộc đối tượng thật mà lời gọi đó truyền vào và bước xử lý collection của API tương ứng.

Không suy ra rằng `_parameter` là một DTO hay một Map chỉ từ số lượng đối số.

## 4. Một scalar không có @Param

### 4.1. Mapper

```java
package example.persistence;

import java.util.List;

public interface UserMapper {
    List<UserRow> findByStatus(String status);
}
```

Ở trường hợp này, một giá trị String trực tiếp là nguồn tham số. Trong ngữ cảnh SQL động, `_parameter` có thể là `"ACTIVE"`, `"LOCKED"` hoặc null tùy lời gọi.

### 4.2. Dùng bind để chuẩn hóa một lần

```xml
<select id="findByStatus" resultMap="userRowMap">
    <bind name="normalizedStatus"
          value="_parameter == null ? null : _parameter.trim()" />

    SELECT id, display_name, email
    FROM app_user
    WHERE
    <choose>
        <when test="normalizedStatus != null
                    and normalizedStatus.length() &gt; 0">
            status = #{normalizedStatus, jdbcType=VARCHAR}
        </when>
        <otherwise>
            1 = 0
        </otherwise>
    </choose>
    ORDER BY id
</select>
```

Đoạn này giả định statement nằm trong namespace phù hợp và `userRowMap` đã được định nghĩa. `bind` tạo tên `normalizedStatus` trong ngữ cảnh động; nó không thêm thuộc tính vào String.

Chính sách ví dụ được chọn rõ ràng:

- Đầu vào có nội dung: bỏ khoảng trắng hai đầu rồi lọc trạng thái.
- Đầu vào null hoặc chỉ có khoảng trắng: không trả bản ghi.

Nhánh `1 = 0` không phải yêu cầu bắt buộc của MyBatis. Nó thể hiện quyết định của ví dụ để một đầu vào rỗng không vô tình biến thành truy vấn toàn bảng. Ứng dụng cũng có thể từ chối đầu vào đó ngay tại service.

### 4.3. Không diễn giải _parameter như tên cột

Biểu thức `_parameter.trim()` chạy khi tạo SQL động trong Java. Cơ sở dữ liệu không nhận một tên cột `_parameter` và cũng không cần một hàm SQL `trim` cho bước này.

Ngược lại, `status = #{normalizedStatus}` tạo một placeholder để bind giá trị đã chuẩn hóa. MyBatis không ghép trực tiếp giá trị đó vào văn bản SQL.

## 5. Một DTO trực tiếp: tên biến Java không tạo lớp bao

Xét lớp yêu cầu:

```java
package example.persistence;

public class UserSearch {
    private Long tenantId;
    private String status;
    private String keyword;

    public Long getTenantId() {
        return tenantId;
    }

    public void setTenantId(Long tenantId) {
        this.tenantId = tenantId;
    }

    public String getStatus() {
        return status;
    }

    public void setStatus(String status) {
        this.status = status;
    }

    public String getKeyword() {
        return keyword;
    }

    public void setKeyword(String keyword) {
        this.keyword = keyword;
    }
}
```

Mapper nhận một DTO không có annotation:

```java
List<UserRow> search(UserSearch query);
```

Đối tượng gốc là `UserSearch`. Trong ngữ cảnh động, có thể dùng:

```xml
<if test="_parameter != null and _parameter.status != null">
    AND status = #{status}
</if>
```

Một cách đọc ngắn thường gặp là dùng trực tiếp thuộc tính `status` khi gốc là DTO tương ứng. Tên `_parameter` hữu ích khi muốn làm rõ đang nói đến toàn bộ đối tượng gốc.

Không nên viết `_parameter.query.status` chỉ vì biến Java tên là `query`. Không có `@Param("query")` hoặc một đối tượng bao thật sự thì tên biến đó không tự trở thành thuộc tính của DTO.

Đây là khác biệt giữa **tên biến trong chữ ký Java** và **hình dạng đối tượng mà câu SQL nhận được**.

## 6. Thêm @Param làm thay đổi hình dạng gốc

### 6.1. Scalar được đặt tên

```java
List<UserRow> findByStatus(@Param("status") String status);
```

Lúc này, MyBatis có cấu trúc chứa tham số tên `status`. Trong ngữ cảnh động:

```xml
<if test="status != null">
    AND status = #{status}
</if>
```

hoặc tham chiếu tường minh qua nguồn:

```xml
<if test="_parameter.status != null">
    AND status = #{status}
</if>
```

Điểm cần chú ý: khi gọi `findByStatus(null)`, cấu trúc chứa tham số vẫn có thể tồn tại. Vì vậy:

```xml
<if test="_parameter != null">
```

không đủ để kết luận status bên trong khác null.

Phải kiểm tra đúng giá trị nghiệp vụ:

```xml
<if test="status != null and status.length() &gt; 0">
```

### 6.2. DTO được đặt tên

Thay chữ ký thành:

```java
List<UserRow> search(@Param("query") UserSearch query);
```

thì gốc chứa entry `query`. Các đường dẫn phù hợp là:

```text
query.tenantId
query.status
query.keyword

hoặc trong biểu thức động tường minh:
_parameter.query.tenantId
_parameter.query.status
_parameter.query.keyword
```

Giá trị `query` vẫn có thể null dù gốc không null. Cần kiểm tra `query != null` trước khi truy cập sâu nếu hợp đồng cho phép null.

### 6.3. Bảng so sánh cần nhớ

| Chữ ký | `_parameter` trong ngữ cảnh động | Phép kiểm tra giá trị chính |
| --- | --- | --- |
| `find(String status)` | String trực tiếp | `_parameter != null` |
| `find(@Param("status") String status)` | Cấu trúc chứa status | `status != null` |
| `search(UserSearch query)` | DTO trực tiếp | `_parameter != null` rồi kiểm tra thuộc tính |
| `search(@Param("query") UserSearch query)` | Cấu trúc chứa query | `query != null` rồi kiểm tra thuộc tính |

Khi thêm hoặc bỏ @Param, cần rà soát cả biểu thức `test`, `bind`, `foreach` và placeholder liên quan. Chữ ký Java vẫn có một đối số nhưng hợp đồng đường dẫn đã thay đổi.

## 7. Ví dụ hoàn chỉnh với DTO có tên

Ví dụ này chỉ tìm dữ liệu trong một tenant được chỉ định. `tenantId` phải đến từ ngữ cảnh được ứng dụng xác thực; việc có một điều kiện SQL không tự xác nhận người gọi được phép chọn tenant tùy ý.

### 7.1. Đối tượng kết quả

```java
package example.persistence;

public class UserRow {
    private Long id;
    private String displayName;
    private String email;

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public String getDisplayName() {
        return displayName;
    }

    public void setDisplayName(String displayName) {
        this.displayName = displayName;
    }

    public String getEmail() {
        return email;
    }

    public void setEmail(String email) {
        this.email = email;
    }
}
```

### 7.2. Interface

```java
package example.persistence;

import java.util.List;
import org.apache.ibatis.annotations.Param;

public interface TenantUserMapper {
    List<UserRow> search(@Param("query") UserSearch query);
}
```

### 7.3. XML

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="example.persistence.TenantUserMapper">
    <resultMap id="userRowMap"
               type="example.persistence.UserRow"
               autoMapping="false">
        <id property="id" column="id" />
        <result property="displayName" column="display_name" />
        <result property="email" column="email" />
    </resultMap>

    <select id="search" resultMap="userRowMap">
        SELECT id, display_name, email
        FROM app_user
        WHERE
        <choose>
            <when test="query != null and query.tenantId != null">
                tenant_id = #{query.tenantId, jdbcType=BIGINT}

                <if test="_parameter.query.status != null
                          and _parameter.query.status.length() &gt; 0">
                    AND status = #{query.status, jdbcType=VARCHAR}
                </if>

                <if test="query.keyword != null
                          and query.keyword.trim().length() &gt; 0">
                    <bind name="namePattern"
                          value="'%' + _parameter.query.keyword.trim() + '%'" />
                    AND display_name LIKE #{namePattern, jdbcType=VARCHAR}
                </if>
            </when>
            <otherwise>
                1 = 0
            </otherwise>
        </choose>
        ORDER BY id
    </select>
</mapper>
```

Bảng cần có các cột `id`, `display_name`, `email`, `tenant_id`, `status`; Mapper/XML phải được nạp vào factory cùng DataSource và JDBC driver thích hợp.

Ví dụ dùng cả `query.status` và `_parameter.query.status` để thấy hai cách truy cập cùng nguồn trong ngữ cảnh động này. Trong mã dự án, nên chọn một cách viết nhất quán thay vì thay đổi hình thức tùy ý.

Nhánh chính kiểm tra `query` trước khi đi vào các biểu thức sâu hơn. Nếu thiếu query hoặc tenantId, câu SQL trả rỗng theo chính sách đã định, thay vì bỏ điều kiện tenant.

`namePattern` được tạo từ keyword và đưa vào `#{...}`. Các ký tự `%` hoặc `_` vốn có trong keyword vẫn có ngữ nghĩa wildcard của LIKE; bind tham số không tự chuyển chúng thành ký tự tìm kiếm literal. Nếu nghiệp vụ cần tìm literal, phải có chiến lược escape LIKE phù hợp với hệ quản trị.

## 8. Nhiều đối số: gốc là cấu trúc chứa các tham số

Ví dụ:

```java
List<UserRow> findByTenantAndStatus(
    @Param("tenantId") Long tenantId,
    @Param("status") String status
);
```

Trong ngữ cảnh động có các giá trị được truy cập theo tên:

```text
_parameter.tenantId
_parameter.status

tenantId
status
```

Một biểu thức thích hợp:

```xml
<if test="status != null">
    AND status = #{status}
</if>
```

Không dùng `_parameter != null` như phép xác nhận rằng cả hai đối số đều có giá trị. Cấu trúc chứa chúng có thể tồn tại ngay cả khi một hoặc nhiều giá trị bên trong null.

MyBatis còn có thể tạo các tên chung như `param1`, `param2` theo quy tắc phân giải. Khi không dùng @Param, khả năng dùng tên đối số thực còn phụ thuộc cấu hình và metadata biên dịch.

Nên dùng tên nghiệp vụ tường minh cho nhiều đối số. Không phụ thuộc việc tham số đầu tiên ở một phiên bản chữ ký là `param1` nếu thao tác sẽ thường xuyên được refactor.

`RowBounds` và `ResultHandler` là những tham số được MyBatis xử lý đặc biệt; không đơn giản đếm mọi đối số Java như một bộ giá trị SQL cùng loại.

## 9. Collection, foreach và đối tượng nguồn

### 9.1. Một collection có thể được bọc

Trong các cách dùng MyBatis 3 hiện hành thông thường, một collection hoặc mảng đơn có thể được bọc vào cấu trúc với những tên quy ước như `collection`, `list` hoặc `array`, tùy loại đầu vào. Một số tên bổ sung còn phụ thuộc thông tin tham số và cấu hình.

Vì vậy, không nên luôn viết `_parameter.size()` với giả định gốc chắc chắn là chính List được truyền từ Java.

Khi cần hợp đồng dễ đọc, đặt tên collection:

```java
List<UserRow> findByIds(
    @Param("tenantId") Long tenantId,
    @Param("ids") List<Long> ids
);
```

### 9.2. Truy cập collection qua nguồn

Đoạn SQL động minh họa bên trong một statement có result mapping phù hợp:

```xml
SELECT id, display_name, email
FROM app_user
WHERE tenant_id = #{tenantId, jdbcType=BIGINT}
<choose>
    <when test="ids != null and ids.size() &gt; 0">
        AND id IN
        <foreach collection="_parameter.ids"
                 item="itemId"
                 open="(" separator="," close=")">
            #{itemId, jdbcType=BIGINT}
        </foreach>
    </when>
    <otherwise>
        AND 1 = 0
    </otherwise>
</choose>
```

Có thể viết `collection="ids"` cho trường hợp có @Param tương ứng. Phiên bản dùng `_parameter.ids` làm rõ List nằm trong đối tượng nguồn có tên.

Trong vòng lặp:

- `ids` là collection đầu vào.
- `itemId` là phần tử hiện tại.
- `_parameter` vẫn tham chiếu nguồn của câu lệnh, không bị đổi thành từng phần tử.

Không dùng `itemId` bên ngoài phạm vi vòng lặp như một biến tổng hợp có giá trị được bảo đảm. MyBatis có thể tạo các tên và mapping nội bộ để quản lý từng phần tử, nhưng ứng dụng không nên phụ thuộc các tên triển khai đó.

Nhánh danh sách rỗng trong ví dụ chủ động không trả dữ liệu. Chỉ bỏ cả mệnh đề IN khi danh sách rỗng sẽ tạo một hợp đồng khác: trả mọi người dùng trong tenant. Cần chọn ý nghĩa trước khi viết điều kiện động.

## 10. bind tạo tham số bổ sung, không sửa DTO

Ví dụ:

```xml
<bind name="normalizedKeyword"
      value="query.keyword == null ? null : query.keyword.trim()" />
```

Giá trị mới có thể được dùng trong biểu thức hoặc placeholder sau đó. Tuy nhiên:

- Thuộc tính `query.keyword` không tự bị thay đổi.
- DTO Java không có thêm field `normalizedKeyword`.
- Biến bind không tự trở thành dữ liệu dùng chung giữa mọi lần gọi Mapper.
- Phải bảo đảm `query` đã khác null trước khi đánh giá biểu thức trên.

Nên đặt tên bind để không trùng các tham số nghiệp vụ có sẵn. Nếu cùng một tên được tạo lại ở nhiều nơi, việc phân giải có thể gây nhầm lẫn giữa giá trị đầu vào và giá trị bổ sung của SQL động.

Những giá trị tạo thêm khi dựng SQL có thể được MyBatis chuyển vào cấu trúc tham số bổ sung liên quan đến BoundSql. Điều đó giải thích vì sao `#{namePattern}` trong ví dụ vẫn bind được dù Mapper không có đối số tên `namePattern`.

Không cần ghi giá trị này ngược vào DTO chỉ để JDBC đọc được nó.

## 11. _databaseId là ngữ cảnh loại database

Ngoài `_parameter`, MyBatis cung cấp `_databaseId` trong ngữ cảnh SQL động. Giá trị này liên quan đến database ID trong `Configuration`, thường được xác định qua `databaseIdProvider` khi được cấu hình.

Ví dụ khai báo provider trong vị trí phù hợp của cấu hình MyBatis:

```xml
<databaseIdProvider type="DB_VENDOR">
    <property name="PostgreSQL" value="postgresql" />
    <property name="Oracle" value="oracle" />
</databaseIdProvider>
```

Với tên sản phẩm mà driver báo phù hợp cấu hình trên, biểu thức như:

```text
_databaseId == 'postgresql'
```

có thể được dùng để lựa chọn phần SQL đặc thù. Nếu chưa thiết lập databaseId, không nên mặc định biến này luôn có chuỗi mong muốn; nó có thể null.

Cần phân biệt:

| Tên | Vai trò |
| --- | --- |
| `_parameter` | Nguồn tham số của lần gọi câu lệnh |
| `_databaseId` | Thông tin database ID trong cấu hình |
| Environment ID như dev/test | Chọn bộ DataSource và transaction khi xây dựng factory theo cơ chế tương ứng |
| `tenantId` | Dữ liệu nghiệp vụ của lần truy vấn |

Không dùng `_databaseId` như tenantId hoặc tên môi trường triển khai. Hai môi trường dev và production cùng chạy PostgreSQL có thể có cùng databaseId nhưng dữ liệu và cấu hình kết nối khác nhau.

Cơ chế này hỗ trợ viết biến thể SQL, không tự dịch mọi cú pháp, kiểu dữ liệu hay ngữ nghĩa giữa các hệ quản trị.

## 12. Không dùng tên nội bộ làm hợp đồng nghiệp vụ

Nên tránh đặt tên @Param, key Map hoặc biến bind là `_parameter` hay `_databaseId`. Chúng đã có vai trò trong ngữ cảnh động.

Tương tự, những tên như `_parameter`, biến bind và biến foreach không phải thuộc tính mà ứng dụng nên tự chèn vào mọi DTO để chiều theo câu SQL.

Một quy ước tên rõ ràng có thể là:

```text
Đối số nghiệp vụ: tenantId, query, status, ids
Biến bind: normalizedStatus, namePattern
Biến foreach: itemId, item
Ngữ cảnh MyBatis: _parameter, _databaseId
```

Nếu đầu vào là Map từ một nguồn không kiểm soát tên key, nên chuyển sang một cấu trúc yêu cầu có hợp đồng rõ trước khi dùng trong Mapper. Một Map tùy ý dễ tạo tên trùng và làm đường dẫn dữ liệu khó theo dõi.

## 13. Phạm vi SQL động và giới hạn của _parameter

### 13.1. Không phải mọi statement đều cần tham chiếu nội bộ

Với một DTO có thuộc tính `id`, câu SQL tĩnh thông thường có thể viết:

```xml
WHERE id = #{id}
```

Không cần đổi thành `#{_parameter.id}` chỉ để trông tường minh hơn. `_parameter` là tên ngữ cảnh động; không nên coi nó là một thuộc tính thực luôn tồn tại trên đối tượng đầu vào của mọi statement.

Trong statement không đi qua cùng ngữ cảnh động, cách phân giải placeholder và tham số bổ sung có thể khác. Quy ước an toàn là dùng đường dẫn tham số nghiệp vụ trong `#{...}`, còn dùng `_parameter` khi cần tham chiếu rõ nguồn trong các biểu thức động.

### 13.2. Không thay thế statement ID hay TypeHandler

Biết đối tượng nguồn không giúp MyBatis tìm một statement chưa được đăng ký. Namespace và ID vẫn phải khớp phương thức Mapper.

Sau khi lấy đúng giá trị, TypeHandler vẫn phải chuyển kiểu Java sang JDBC. `_parameter` không tự làm một DTO phức tạp trở thành một giá trị scalar có thể bind vào một cột.

### 13.3. Không tự đổi ngữ nghĩa NULL trong SQL

Biểu thức động có thể chọn có hay không một mệnh đề. Nhưng nếu cuối cùng vẫn tạo:

```xml
email = #{query.email, jdbcType=VARCHAR}
```

với một giá trị null, phép bằng không tự trở thành `IS NULL`. Chính sách null phải được thiết kế cả ở điều kiện OGNL lẫn câu SQL kết quả.

Đoạn này là minh họa cho một DTO có thuộc tính email; `UserSearch` của ví dụ chính không khai báo thuộc tính đó.

### 13.4. Không thay thế bind bằng ghép chuỗi

Ngay cả khi `_parameter` cho phép truy cập dữ liệu gốc, không dùng `${...}` để chèn tùy ý giá trị vào SQL thay cho `#{...}`. Truy cập được giá trị và bind giá trị an toàn là hai bước khác nhau.

Việc chuẩn hóa hoặc tính toán bằng bind cũng không tự cho phép dữ liệu đầu vào trở thành tên bảng, tên cột hoặc một đoạn SQL tùy ý.

## 14. Gọi SqlSession trực tiếp và tích hợp Spring

Nếu gọi:

```java
session.selectList(statementId, search);
```

thì phải xác định `search` thực sự là DTO, Map hay loại đầu vào nào. Annotation @Param trên một phương thức Mapper không tự áp dụng cho lời gọi trực tiếp bằng statementId, vì không có bước gọi phương thức Mapper đó.

Một statement viết cho `@Param("query")` thường mong cấu trúc chứa `query`; gọi trực tiếp với chính DTO cần được điều chỉnh theo hợp đồng thay vì mặc định nó có lớp bao như lời gọi Mapper.

Trong MyBatis-Spring hoặc Spring Boot, Mapper proxy vẫn có bước phân giải tham số trước khi SQL động được đánh giá. Cơ chế quản lý session/giao dịch của Spring không biến `_parameter` thành request HTTP hoặc tự thêm thông tin người dùng vào nguồn tham số.

Dữ liệu như tenantId phải được truyền theo hợp đồng rõ ràng hoặc qua một cơ chế tích hợp được thiết kế riêng. Không suy đoán nguồn dữ liệu nghiệp vụ từ việc session đang nằm trong giao dịch Spring.

## 15. Chẩn đoán và kiểm chứng

| Biểu hiện | Điều cần kiểm tra |
| --- | --- |
| `_parameter != null` nhưng vẫn lỗi khi đọc query | Gốc là cấu trúc chứa query còn query bên trong null |
| Biểu thức `_parameter.status` lỗi sau khi thêm @Param("query") | Đường dẫn mới cần đi qua query |
| `_parameter.query.status` không hoạt động với DTO trực tiếp | Đã giả định một lớp bao không tồn tại |
| Foreach không tìm được collection | Tên @Param, quy tắc bọc collection và đường dẫn thực tế |
| Biến bind không có trong DTO nhưng SQL vẫn dùng được | Đó là biến ngữ cảnh/bổ sung, không phải thuộc tính DTO |
| `_databaseId` là null | DatabaseId chưa được thiết lập như mong đợi |
| Null làm truy vấn trả quá nhiều dòng | Nhánh động đã bỏ điều kiện lọc quan trọng |
| Tên đúng nhưng JDBC vẫn lỗi kiểu | Kiểu Java/JDBC và TypeHandler, sau bước phân giải nguồn |

Khi kiểm chứng trong dự án, nên chọn các cặp tình huống làm lộ sự khác biệt:

1. Scalar trực tiếp có giá trị và null.
2. Scalar có @Param nhưng giá trị bên trong null.
3. DTO trực tiếp và cùng DTO được bọc bằng @Param("query").
4. DTO có keyword null, rỗng, có khoảng trắng và có ký tự wildcard.
5. Collection null, rỗng và có nhiều phần tử.
6. Thiếu tenantId không làm mất điều kiện phân vùng dữ liệu theo chính sách đã chọn.

Nên đối chiếu SQL cuối cùng, thứ tự/giá trị bind và dữ liệu kết quả. Mock Mapper không chứng minh OGNL đang nhìn đúng đối tượng nguồn.

Các ví dụ và tình huống kiểm chứng là hướng dẫn áp dụng trong dự án, chưa phải xác nhận rằng chúng đã được chạy trong môi trường hiện tại.

## 16. Tự kiểm tra

1. `_parameter` có luôn là đối số đầu tiên do người gọi truyền vào không?
2. Với `search(UserSearch query)` không có @Param, tên biến query có tự tạo một thuộc tính query trong nguồn không?
3. Vì sao `_parameter != null` không đủ để xác nhận giá trị của một đối số có @Param khác null?
4. Trong foreach, `_parameter` có tự đổi thành phần tử hiện tại không?
5. Bind tạo `namePattern` có sửa keyword trên DTO không?
6. `_databaseId` có phải environment ID dev/test không?
7. Có nên viết lại mọi placeholder thành `#{_parameter...}` không?

**Gợi ý trả lời:**

1. Không. Nó là đối tượng nguồn sau bước xử lý đầu vào tương ứng; có thể là scalar, DTO, Map hoặc cấu trúc chứa nhiều tên tham số.
2. Không. DTO trực tiếp vẫn là gốc; truy cập các thuộc tính thật của DTO.
3. Cấu trúc chứa tên có thể tồn tại dù giá trị entry bên trong null.
4. Không. Biến item mới đại diện phần tử; nguồn câu lệnh vẫn giữ vai trò riêng.
5. Không. Nó tạo giá trị trong ngữ cảnh động, không thêm hoặc sửa thuộc tính DTO theo cách tự động.
6. Không. DatabaseId liên quan đến loại/định danh database trong cấu hình, còn environment ID chọn bộ kết nối/giao dịch theo cơ chế tương ứng.
7. Không. Dùng đường dẫn tham số nghiệp vụ phù hợp; `_parameter` đặc biệt hữu ích khi cần tham chiếu nguồn trong SQL động.

Khi một biểu thức tham số khó hiểu, hãy vẽ lại **đối tượng gốc, các tên bao ngoài và thuộc tính cần đọc**. Việc xác định đúng hình dạng đó giúp viết điều kiện SQL động chính xác hơn, đồng thời giữ rõ trách nhiệm của binding JDBC, ánh xạ kết quả và quản lý giao dịch.