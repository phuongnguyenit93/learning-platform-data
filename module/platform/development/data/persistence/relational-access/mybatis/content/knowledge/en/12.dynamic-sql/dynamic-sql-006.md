# Tùy biến tiền tố và hậu tố bằng trim

SQL động thường gặp những ký tự thừa ở ranh giới: một AND ở đầu danh sách điều kiện, một dấu phẩy ở cuối các phép gán hoặc cặp ngoặc chỉ cần xuất hiện khi có nội dung bên trong. Nếu tự xử lý những trường hợp này bằng nhiều nhánh `if`, mapper dễ trở nên khó đọc.

Trong chương **SQL động** của MYBATIS, `trim` cho phép thu thập một đoạn SQL, xử lý phần đầu và cuối rồi bổ sung tiền tố, hậu tố phù hợp. Ứng dụng Java vẫn chủ động viết SQL; MyBatis thực hiện việc ghép các đoạn và binding tham số, sau đó ánh xạ kết quả về đối tượng theo cấu hình đã chọn.

Bài học dùng ví dụ hồ sơ khách hàng để xây dựng nhóm điều kiện tùy chọn, SET động và cặp danh sách cột–giá trị trong INSERT. SQL minh họa dùng PostgreSQL với `BOOLEAN`, `LIMIT` và `OFFSET`.

## 1. trim giải quyết phần ranh giới của đoạn SQL

Ví dụ:

```xml
<trim prefix="WHERE" prefixOverrides="AND |OR ">
    <if test="name != null">
        AND display_name = #{name}
    </if>
    <if test="enabled != null">
        AND enabled = #{enabled}
    </if>
</trim>
```

Nếu chỉ có `enabled`, nội dung bên trong là:

```sql
AND enabled = ?
```

Trim có thể bỏ AND ở đầu rồi thêm WHERE:

```sql
WHERE enabled = ?
```

Nếu cả hai điều kiện đều không tạo nội dung, trim không phát ra một WHERE rỗng.

Có thể hình dung luồng xử lý:

```text
Đánh giá các phần tử con
    → gom nội dung SQL được tạo
    → xử lý khoảng trắng ngoài cùng
    → nếu có nội dung, xét phần đầu và phần cuối cần bỏ
    → thêm prefix và suffix đã khai báo
    → ghép vào câu SQL bao quanh
```

Trim không phải một bộ phân tích để hiểu toàn bộ cú pháp hay ý nghĩa SQL. Nó không tự tạo điều kiện, không quyết định tham số hợp lệ và không tự thêm mọi dấu nối ở giữa các đoạn.

## 2. Bốn thuộc tính cần phân biệt

| Thuộc tính | Vai trò | Ví dụ |
|---|---|---|
| `prefix` | Thêm nội dung ở đầu nhóm có dữ liệu | `WHERE`, `SET`, `AND (` |
| `suffix` | Thêm nội dung ở cuối nhóm có dữ liệu | `)` |
| `prefixOverrides` | Những mẫu ở đầu nội dung cần được bỏ | `AND |OR ` |
| `suffixOverrides` | Những mẫu ở cuối nội dung cần được bỏ | `,` |

Ví dụ tạo nhóm OR được nối bằng AND:

```xml
<trim prefix="AND (" suffix=")" prefixOverrides="OR ">
    <if test="name != null">
        OR display_name = #{name}
    </if>
    <if test="email != null">
        OR email = #{email}
    </if>
</trim>
```

Với hai điều kiện, nhóm tương đương:

```sql
AND (display_name = ? OR email = ?)
```

Prefix `AND (` không bị chính `prefixOverrides="OR "` xóa đi. Phần override được dùng để xử lý ranh giới của nội dung bên trong, còn prefix/suffix là phần bổ sung bao quanh.

## 3. Override là các mẫu ranh giới, không phải biểu thức chính quy

Chuỗi:

```xml
prefixOverrides="AND |OR "
```

gồm các mẫu phân cách bằng dấu `|`. Đây không phải một regex tùy ý.

Những điều cần chú ý:

- Việc đối chiếu không phân biệt chữ hoa, chữ thường theo cơ chế chuẩn của trim.
- Khoảng trắng trong mẫu là một phần đáng quan tâm của cách đối chiếu.
- Chỉ mẫu phù hợp ở ranh giới đầu hoặc cuối được xử lý; không xóa toàn bộ AND/OR hay dấu phẩy trong SQL.
- Không tự lặp đến khi mọi chuỗi ký tự thừa đều được loại bỏ.

### Vì sao nên có khoảng trắng sau AND hoặc OR?

Mẫu quá rộng như:

```xml
prefixOverrides="OR"
```

có thể khớp cả phần đầu của một tên bắt đầu bằng OR, chẳng hạn `ORDER_CODE`, nếu đoạn SQL bắt đầu bằng tên đó. Trim không tự biết đây là tên cột chứ không phải toán tử OR.

Mẫu `OR ` thể hiện một ranh giới thông thường rõ hơn. Tuy vậy, nếu SQL được định dạng thành OR rồi xuống dòng ngay, mẫu chỉ có dấu cách sau OR không phải lúc nào cũng mô tả đúng phần mở đầu thực tế.

Với các mẫu tự viết, hãy giữ cách định dạng thống nhất, chẳng hạn `OR email = ...` trên cùng dòng. Đừng cho rằng trim đã chuẩn hóa mọi dạng khoảng trắng SQL trước khi xét override.

### Không xóa dấu nối ở giữa

Nội dung sai như:

```sql
AND display_name = ? AND OR email = ?
```

không được sửa thành một biểu thức đúng chỉ bằng prefixOverrides. Trim có thể xử lý phần AND đầu; phần `AND OR` ở giữa vẫn là trách nhiệm của mapper.

## 4. Khi nào dùng where, set và khi nào dùng trim?

MyBatis có hai phần tử tiện dụng:

```xml
<where>
    ...
</where>
```

và:

```xml
<set>
    ...
</set>
```

Chúng phục vụ các mẫu thông dụng: nhóm điều kiện WHERE và nhóm phép gán SET.

Các cấu hình trim thường gặp thể hiện ý tưởng tương ứng:

```xml
<trim prefix="WHERE" prefixOverrides="AND |OR ">
    ...
</trim>
```

```xml
<trim prefix="SET" suffixOverrides=",">
    ...
</trim>
```

Phần tử `where` có xử lý những dạng khoảng trắng thường gặp sau AND/OR trong cơ chế có sẵn; một chuỗi override tự viết chỉ gồm dấu cách không nên được coi là thay thế tương đương cho mọi cách định dạng.

| Nhu cầu | Lựa chọn thường rõ ràng |
|---|---|
| Mệnh đề WHERE tùy chọn thông thường | `where` |
| Danh sách phép gán UPDATE tùy chọn | `set` |
| Nhóm `AND (...)` hoặc `OR (...)` chỉ xuất hiện khi có nội dung | `trim` |
| Danh sách cột có ngoặc và dấu phẩy động | `trim` |
| Tiền tố, hậu tố khác mẫu thông dụng | `trim` |

Không cần thay mọi `where` hoặc `set` bằng trim. Lợi ích chính của trim là khả năng tùy biến hình dạng đoạn SQL tại nơi thật sự cần.

## 5. Schema cho ví dụ hồ sơ

```sql
CREATE TABLE customer_profile (
    profile_id BIGINT PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    display_name VARCHAR(100) NOT NULL DEFAULT 'Chưa đặt tên',
    email VARCHAR(200),
    enabled BOOLEAN NOT NULL DEFAULT TRUE
);

INSERT INTO customer_profile (
    profile_id, tenant_id, display_name, email, enabled
)
VALUES
    (101, 1, 'Nguyễn An', 'an@example.test', TRUE),
    (102, 1, 'Trần Bình', NULL, FALSE),
    (201, 2, 'Nguyễn An', 'an@example.test', TRUE);
```

Mỗi truy vấn của ví dụ giữ điều kiện tenant riêng. Nhóm tìm kiếm tùy chọn không được thay thế điều kiện phạm vi đó.

Các cột `display_name` và `enabled` có default để minh họa việc bỏ cột trong INSERT. Cột email cho phép NULL, giúp phân biệt “không cập nhật email” với “cập nhật email thành NULL” ở phần PATCH.

## 6. Các đối tượng Java

### 6.1. ProfileFilter

```java
package example.profiles;

public class ProfileFilter {
    private String namePrefix;
    private String email;
    private Boolean enabled;

    public String getNamePrefix() {
        return namePrefix;
    }

    public void setNamePrefix(String namePrefix) {
        this.namePrefix = namePrefix;
    }

    public String getEmail() {
        return email;
    }

    public void setEmail(String email) {
        this.email = email;
    }

    public Boolean getEnabled() {
        return enabled;
    }

    public void setEnabled(Boolean enabled) {
        this.enabled = enabled;
    }
}
```

Quy tắc tìm kiếm của ví dụ:

```text
đúng tenant
    AND (tên khớp tiền tố OR email khớp), nếu có dữ liệu cho nhóm
    AND enabled khớp, nếu có bộ lọc trạng thái
```

Nếu không có tên lẫn email, toàn bộ nhóm ngoặc được bỏ. `Boolean enabled` được kiểm tra với NULL để vẫn áp dụng bộ lọc khi người gọi truyền `false`.

### 6.2. ProfileView

```java
package example.profiles;

public class ProfileView {
    private Long id;
    private String name;
    private String email;
    private Boolean enabled;

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public String getName() {
        return name;
    }

    public void setName(String name) {
        this.name = name;
    }

    public String getEmail() {
        return email;
    }

    public void setEmail(String email) {
        this.email = email;
    }

    public Boolean getEnabled() {
        return enabled;
    }

    public void setEnabled(Boolean enabled) {
        this.enabled = enabled;
    }
}
```

### 6.3. ProfilePatch

```java
package example.profiles;

public class ProfilePatch {
    private String name;
    private String email;
    private boolean emailSpecified;
    private Boolean enabled;

    public String getName() {
        return name;
    }

    public void setName(String name) {
        this.name = name;
    }

    public String getEmail() {
        return email;
    }

    public void setEmail(String email) {
        this.email = email;
    }

    public boolean isEmailSpecified() {
        return emailSpecified;
    }

    public void setEmailSpecified(boolean emailSpecified) {
        this.emailSpecified = emailSpecified;
    }

    public Boolean getEnabled() {
        return enabled;
    }

    public void setEnabled(Boolean enabled) {
        this.enabled = enabled;
    }
}
```

`emailSpecified` là một lựa chọn thiết kế của DTO, không phải cơ chế tự có của MyBatis:

- `false`: không sửa email.
- `true` và email khác NULL: gán email mới.
- `true` và email NULL: đặt email thành SQL NULL.

Nếu chỉ dùng `email != null`, mapper không thể biểu đạt thao tác xóa email về NULL bằng cùng quy tắc đó.

## 7. Nhóm OR động với prefix và suffix

Interface mapper:

```java
package example.profiles;

import java.util.List;
import org.apache.ibatis.annotations.Param;

public interface ProfileMapper {
    List<ProfileView> search(
        @Param("tenantId") Long tenantId,
        @Param("filter") ProfileFilter filter,
        @Param("limit") int limit,
        @Param("offset") int offset
    );

    int patch(
        @Param("tenantId") Long tenantId,
        @Param("id") Long id,
        @Param("patch") ProfilePatch patch
    );

    int insertOptional(
        @Param("tenantId") Long tenantId,
        @Param("id") Long id,
        @Param("name") String name,
        @Param("email") String email,
        @Param("enabled") Boolean enabled
    );
}
```

Mapping kết quả và truy vấn tìm kiếm:

```xml
<resultMap id="profileViewMap"
           type="example.profiles.ProfileView"
           autoMapping="false">
    <id property="id" column="profile_id"/>
    <result property="name" column="display_name"/>
    <result property="email" column="email"/>
    <result property="enabled" column="enabled"/>
</resultMap>

<select id="search" resultMap="profileViewMap">
    SELECT profile_id, display_name, email, enabled
    FROM customer_profile
    WHERE tenant_id = #{tenantId}

    <trim prefix="AND (" suffix=")" prefixOverrides="OR ">
        <if test="filter.namePrefix != null and filter.namePrefix != ''">
            OR display_name LIKE CONCAT(#{filter.namePrefix}, '%')
        </if>
        <if test="filter.email != null and filter.email != ''">
            OR email = #{filter.email}
        </if>
    </trim>

    <if test="filter.enabled != null">
        AND enabled = #{filter.enabled}
    </if>

    ORDER BY profile_id
    LIMIT #{limit} OFFSET #{offset}
</select>
```

Các khai báo XML của bài đặt trong:

```xml
<mapper namespace="example.profiles.ProfileMapper">
    <!-- ResultMap và các statement đặt tại đây. -->
</mapper>
```

Ví dụ yêu cầu `filter` không NULL. Chuỗi tìm kiếm được chuẩn hóa theo quy tắc dịch vụ trước khi gọi mapper; kiểm tra `!= ''` không tự loại mọi chuỗi chỉ gồm khoảng trắng.

### SQL tạo ra theo số điều kiện của nhóm

| Tên | Email | Đoạn từ trim |
|---|---|---|
| Không có | Không có | Không có nội dung |
| Có | Không có | `AND (display_name LIKE CONCAT(?, '%'))` |
| Không có | Có | `AND (email = ?)` |
| Có | Có | `AND (display_name LIKE CONCAT(?, '%') OR email = ?)` |

Dù nhóm OR không có nội dung, câu SQL vẫn có điều kiện tenant. Nếu có trạng thái, bộ lọc trạng thái tiếp tục được nối bằng AND.

## 8. Dấu ngoặc quyết định ý nghĩa của nhóm

Với cả tên và email, ý định là:

```sql
WHERE tenant_id = ?
  AND (display_name LIKE CONCAT(?, '%') OR email = ?)
```

Nếu bỏ cặp ngoặc rồi ghép thành:

```sql
WHERE tenant_id = ?
  AND display_name LIKE CONCAT(?, '%')
   OR email = ?
```

ưu tiên toán tử SQL có thể làm nhánh email không còn chịu cùng điều kiện tenant theo ý định ban đầu.

Trim giúp tạo ngoặc chỉ khi có nội dung, nhưng chính người viết mapper phải quyết định AND, OR và cấu trúc nhóm đúng. Nó không thể suy ra điều kiện nào là điều kiện bắt buộc của nghiệp vụ.

Không đặt một cặp ngoặc cố định bên ngoài rồi chỉ dùng trim cho các điều kiện nếu nhóm có thể rỗng:

```sql
AND ()
```

không phải một biểu thức hợp lệ. Đưa ngoặc vào `prefix` và `suffix` giúp chúng cùng phụ thuộc vào nội dung nhóm.

## 9. SET động và dấu phẩy cuối

Statement cập nhật một hồ sơ:

```xml
<update id="patch">
    UPDATE customer_profile
    <trim prefix="SET" suffixOverrides=",">
        <if test="patch.name != null">
            display_name = #{patch.name},
        </if>
        <if test="patch.emailSpecified">
            email = #{patch.email,jdbcType=VARCHAR},
        </if>
        <if test="patch.enabled != null">
            enabled = #{patch.enabled},
        </if>
    </trim>
    WHERE tenant_id = #{tenantId}
      AND profile_id = #{id}
</update>
```

Mỗi phép gán tự kết thúc bằng dấu phẩy. Trim bỏ dấu phẩy ngoài cùng ở cuối nhóm rồi thêm SET.

Ví dụ chỉ đổi tên:

```sql
UPDATE customer_profile
SET display_name = ?
WHERE tenant_id = ? AND profile_id = ?;
```

Ví dụ đổi email và trạng thái:

```sql
UPDATE customer_profile
SET email = ?, enabled = ?
WHERE tenant_id = ? AND profile_id = ?;
```

Dấu phẩy giữa hai phép gán được giữ; chỉ dấu phẩy dư ở ranh giới cuối bị xử lý.

Trong một UPDATE thông thường, có thể dùng `<set>` để biểu đạt cùng nhu cầu rõ ràng hơn. Ví dụ này dùng trim để thấy trực tiếp vai trò của `prefix` và `suffixOverrides`.

### Không có phép gán là một trường hợp phải quyết định

Nếu mọi nhánh đều không tạo nội dung, trim không thêm SET. Câu lệnh có thể thành:

```sql
UPDATE customer_profile
WHERE tenant_id = ? AND profile_id = ?;
```

Đây là SQL không hợp lệ. Trim không tự bỏ cả mapped statement hoặc biến lời gọi thành một thao tác không làm gì.

Dịch vụ có thể từ chối một patch không có trường được chỉ định:

```java
if (patch == null) {
    throw new IllegalArgumentException("Thiếu nội dung cập nhật");
}

boolean hasAssignment = patch.getName() != null
    || patch.isEmailSpecified()
    || patch.getEnabled() != null;

if (!hasAssignment) {
    throw new IllegalArgumentException("Không có trường cần cập nhật");
}
```

ID, tenant, quy tắc tên và các dữ liệu khác cũng cần hợp lệ theo hợp đồng dịch vụ. Không dùng một phép gán giả như `profile_id = profile_id` chỉ để che trường hợp rỗng mà chưa quyết định ý nghĩa của yêu cầu.

## 10. INSERT động phải giữ cột và giá trị tương ứng

Có thể chỉ truyền những cột tùy chọn đã có dữ liệu để cơ sở dữ liệu áp dụng default cho cột bị bỏ:

```xml
<insert id="insertOptional">
    INSERT INTO customer_profile
    <trim prefix="(" suffix=")" suffixOverrides=",">
        profile_id,
        tenant_id,
        <if test="name != null">
            display_name,
        </if>
        <if test="email != null">
            email,
        </if>
        <if test="enabled != null">
            enabled,
        </if>
    </trim>

    <trim prefix="VALUES (" suffix=")" suffixOverrides=",">
        #{id},
        #{tenantId},
        <if test="name != null">
            #{name},
        </if>
        <if test="email != null">
            #{email,jdbcType=VARCHAR},
        </if>
        <if test="enabled != null">
            #{enabled,jdbcType=BOOLEAN},
        </if>
    </trim>
</insert>
```

Hai nhóm luôn có `profile_id`, `tenant_id`, nên không bị rỗng khi không có trường tùy chọn. ID ở ví dụ do ứng dụng cung cấp, không phải khóa MyBatis cần lấy lại sau insert.

Nếu `name = null`, `email = null`, `enabled = null`, SQL tương đương:

```sql
INSERT INTO customer_profile (profile_id, tenant_id)
VALUES (?, ?);
```

`display_name` và `enabled` được bảng điền theo default. Cột email nhận trạng thái phù hợp với schema khi bị bỏ.

Nếu `enabled = false`, điều kiện `enabled != null` vẫn đúng, nên SQL truyền giá trị FALSE. Dùng `test="enabled"` ở đây sẽ làm FALSE bị coi như không yêu cầu cột, khiến default TRUE có thể được áp dụng trái ý định.

### Hai bất biến cần giữ

```text
Số cột được tạo = số biểu thức giá trị được tạo
Thứ tự cột      = thứ tự giá trị tương ứng
```

Điều kiện ở hai nhóm phải đồng bộ. Nếu phần cột kiểm tra `email != null` còn phần giá trị kiểm tra thêm một điều kiện khác, có thể làm lệch số cột hoặc gán giá trị sai vị trí.

Trim chỉ bỏ dấu phẩy cuối của từng nhóm. Nó không đối chiếu hai nhóm để phát hiện bất biến bị vi phạm.

### Bỏ cột khác với truyền NULL

Một default không được mặc định áp dụng cho mọi lần truyền NULL. Trong schema ví dụ, truyền NULL tường minh vào `display_name` hoặc `enabled` còn có thể vi phạm NOT NULL.

Nếu nghiệp vụ cần phân biệt bỏ qua với NULL tường minh ở INSERT, cần mô hình biểu diễn tương ứng; chỉ một thuộc tính nullable chưa chắc đủ giữ mọi trạng thái đầu vào.

## 11. Chỉ thêm tiền tố/hậu tố khi có nội dung, nhưng không hiểu nội dung đó

Một trim có toàn `if` không khớp thường không phát ra prefix hoặc suffix. Tuy nhiên, nếu bên trong có văn bản SQL cố định, nó có thể vẫn được xem là có nội dung.

Ví dụ:

```xml
<trim prefix="WHERE" prefixOverrides="AND ">
    /* optional filters */
    <if test="name != null">
        AND display_name = #{name}
    </if>
</trim>
```

Đoạn comment SQL là văn bản trong câu lệnh. Khi không có tên, trim có thể vẫn thêm WHERE cho phần comment đó, nhưng chưa có biểu thức điều kiện hợp lệ.

Comment SQL cũng có thể đứng trước AND và làm mẫu ở đầu không còn khớp vị trí dự kiến. Comment XML `<!-- ... -->` có vai trò khác vì nó không phải cùng một đoạn SQL được gửi đi như `/* ... */`.

Một nội dung không rỗng theo xử lý chuỗi không nhất thiết là một mệnh đề SQL hợp lệ. Cần nhìn SQL cuối cùng thay vì chỉ xem các thẻ XML có được đóng đúng hay không.

## 12. Trim có thể lồng nhau, mỗi nhóm có trách nhiệm riêng

Có thể viết cấu trúc tổng quát:

```xml
<where>
    tenant_id = #{tenantId}

    <trim prefix="AND (" suffix=")" prefixOverrides="OR ">
        <if test="filter.namePrefix != null">
            OR display_name LIKE CONCAT(#{filter.namePrefix}, '%')
        </if>
        <if test="filter.email != null">
            OR email = #{filter.email}
        </if>
    </trim>
</where>
```

Ở đây:

- Nhóm trong xử lý các lựa chọn OR và cặp ngoặc.
- Nhóm ngoài xử lý mệnh đề WHERE.
- Điều kiện tenant có mặt độc lập với nhóm tùy chọn.

Không tạo nhiều lớp chỉ để xử lý cùng một dấu phẩy hoặc AND mà không rõ lớp nào chịu trách nhiệm. Khi lồng nhóm, nên mô tả được SQL tạo ra cho tình huống nhóm trong rỗng nhưng nhóm ngoài vẫn có dữ liệu.

Nếu các điều kiện bên trong chỉ được phép chọn một theo ưu tiên, có thể dùng choose bên trong trim. Khi đó choose quyết định nội dung nào được chọn, còn trim xử lý ranh giới của nội dung đã được tạo. Hai cơ chế vẫn không tự sửa ý nghĩa của nhau.

## 13. Binding tham số vẫn là trách nhiệm riêng

Các giá trị người gọi cung cấp được truyền bằng:

```xml
#{filter.email}
```

hoặc:

```xml
#{patch.email,jdbcType=VARCHAR}
```

Trim không thực hiện việc escape dữ liệu thay cho binding. Nó cũng không biến dữ liệu đầu vào thành một tên cột hợp lệ.

`prefix`, `suffix` và các chuỗi override trong ví dụ là phần cấu hình cố định do mapper kiểm soát. Không cần lấy một chuỗi cú pháp tùy ý từ người gọi rồi chèn trực tiếp vào SQL để đạt được nhóm điều kiện động.

Trong truy vấn LIKE của ví dụ, ký hiệu `%` và `_` vẫn có ý nghĩa ký tự đại diện nếu xuất hiện trong tham số. Binding ngăn dữ liệu trở thành cú pháp ngoài vị trí giá trị, nhưng không tự thay đổi ngữ nghĩa mẫu LIKE. Nếu yêu cầu tìm tiền tố nguyên nghĩa, dịch vụ và SQL cần có chính sách escape phù hợp.

## 14. Gọi cập nhật email thành NULL

Đoạn mã sau giả định đã có `SqlSessionFactory sqlSessionFactory`, mapper được đăng ký và dữ liệu mẫu của tenant 1:

```java
ProfilePatch patch = new ProfilePatch();
patch.setEmailSpecified(true);
patch.setEmail(null);
patch.setEnabled(false);

try (org.apache.ibatis.session.SqlSession session =
         sqlSessionFactory.openSession()) {
    ProfileMapper mapper = session.getMapper(ProfileMapper.class);
    int affectedRows = mapper.patch(1L, 101L, patch);

    if (affectedRows != 1) {
        throw new IllegalStateException("Không cập nhật đúng một hồ sơ");
    }
    session.commit();
}
```

SQL có hai phép gán: email được đặt NULL với kiểu JDBC phù hợp, enabled được đặt FALSE. Trim bỏ dấu phẩy cuối để câu SET hợp lệ.

Giá trị trả về là số hàng bị tác động, không phải một đối tượng đã được đọc lại. Nếu tầng gọi cần trạng thái đầy đủ sau cập nhật, cần một cơ chế trả kết quả hoặc truy vấn phù hợp với giao dịch của hệ thống.

Khi tích hợp Spring Boot qua MyBatis-Spring, ranh giới giao dịch thường do dịch vụ Spring quản lý. Ví dụ SqlSession thủ công ở đây nhằm minh họa luồng MyBatis trực tiếp; không tự mở thêm session riêng trong một luồng cần tham gia giao dịch Spring hiện có.

## 15. Những trường hợp cần đối chiếu SQL tạo ra

| Tình huống | Điều cần nhìn ở SQL cuối |
|---|---|
| Nhóm điều kiện hoàn toàn rỗng | Không có tiền tố hoặc cặp ngoặc rỗng của nhóm |
| Chỉ điều kiện đầu có dữ liệu | Không có AND/OR dư ở đầu |
| Chỉ điều kiện cuối có dữ liệu | Override vẫn áp dụng cho đoạn thực sự đứng đầu |
| Có hai điều kiện OR | Giữ đúng OR giữa hai điều kiện và đủ ngoặc |
| Một phép gán UPDATE | Có SET, không có dấu phẩy trước WHERE |
| Nhiều phép gán UPDATE | Giữ dấu phẩy giữa các phép gán |
| Patch rỗng | Dịch vụ xử lý theo hợp đồng trước khi gọi mapper |
| INSERT chỉ có cột bắt buộc | Hai danh sách vẫn không rỗng và tương ứng |
| Giá trị Boolean FALSE | Không bị bỏ chỉ vì điều kiện test nhầm với truthy |
| Nội dung có comment SQL đầu nhóm | Mẫu override và ý nghĩa mệnh đề còn đúng hay không |

Ngoài hình thức SQL, cần kiểm tra thứ tự giá trị bind. INSERT có đủ số dấu hỏi nhưng cột email nhận giá trị dành cho tên vẫn là sai dữ liệu.

## 16. Lỗi thường gặp

| Hiện tượng | Nguyên nhân cần kiểm tra |
|---|---|
| WHERE vẫn có AND thừa | Override không khớp phần đầu thực tế hoặc có comment đứng trước |
| Tên cột bị mất ký tự đầu | Mẫu override quá rộng, không thể hiện ranh giới từ |
| AND/OR giữa nhóm sai | Trim không xử lý toàn bộ cú pháp ở bên trong |
| Có dấu phẩy trước WHERE | `suffixOverrides` sai hoặc dấu phẩy không ở ranh giới nhóm mong muốn |
| UPDATE rỗng bị lỗi SQL | Không có phép gán nhưng mapper vẫn được gọi |
| INSERT báo lệch số cột và giá trị | Điều kiện hoặc thứ tự ở hai trim không đồng bộ |
| Giá trị FALSE lại thành default TRUE | Dùng test trực tiếp Boolean thay vì kiểm tra khác NULL |
| Không thể xóa email về NULL | Chỉ dùng email khác NULL để xác định ý định cập nhật |
| OR làm phạm vi tenant sai | Thiếu nhóm ngoặc hoặc điều kiện chung bị đặt nhầm vị trí |
| Prefix xuất hiện dù tưởng không có điều kiện | Có văn bản cố định bên trong khiến nhóm không rỗng |

Không sửa mọi lỗi bằng cách thêm mẫu vào override. Nếu điều kiện hoặc dấu nối ở giữa bị sai, cần sửa chính cấu trúc mapper thay vì yêu cầu trim làm bộ sửa SQL tổng quát.

## 17. Bài tập thực hành

Với schema và mapper của bài:

1. Tạo ba bộ lọc: chỉ tên, chỉ email và cả hai; đối chiếu ngoặc cùng vị trí OR trong SQL.
2. Không nhập tên/email nhưng truyền enabled bằng FALSE; xác định nhóm nào bị bỏ và bộ lọc nào vẫn được áp dụng.
3. Cập nhật một trường rồi nhiều trường; giải thích dấu phẩy nào bị loại và dấu phẩy nào được giữ.
4. Biểu diễn hai yêu cầu khác nhau: không sửa email và xóa email về NULL.
5. Phân tích patch rỗng và chọn cách dịch vụ xử lý trước mapper.
6. Insert chỉ có ID, tenant rồi insert thêm enabled FALSE; đối chiếu cột, placeholder và giá trị mặc định.
7. Trong một lượt thực hành riêng, làm lệch điều kiện giữa danh sách cột và giá trị để xác định bất biến cần giữ khi sửa mapper.
8. Phân tích ảnh hưởng của một comment SQL đứng trước AND, cùng sự khác nhau giữa mẫu OR và mẫu OR có dấu cách ranh giới.

Một cấu hình trim rõ ràng cần xác định nội dung nào là động, ký tự nào có thể thừa ở hai ranh giới và phần bao quanh chỉ được thêm khi nào. Việc chọn điều kiện, giữ cột–giá trị tương ứng và giới hạn phạm vi dữ liệu vẫn phải được biểu đạt rõ trong SQL cùng hợp đồng Java của mapper.