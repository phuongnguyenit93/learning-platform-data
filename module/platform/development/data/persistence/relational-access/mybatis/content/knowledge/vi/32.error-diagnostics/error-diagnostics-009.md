# Lỗi SQL sau khi ghép nhánh động hoặc include

Một mapper XML có thể hợp lệ và ứng dụng có thể khởi động thành công, nhưng SQL chỉ sai khi một tổ hợp đầu vào cụ thể kích hoạt các nhánh `<if>`, `<choose>`, `<foreach>` hoặc các mảnh `<include>`. Cơ sở dữ liệu nhận câu SQL cuối cùng, không nhận cấu trúc XML mà lập trình viên đang đọc.

Trong chương **Chẩn đoán lỗi** của module **MYBATIS**, bài học này tập trung vào cách tìm lỗi ở SQL đã được ghép: mất điều kiện nối, thừa dấu phẩy, danh sách rỗng, thiếu khoảng trắng, sai alias và placeholder không phù hợp. Mục tiêu là giữ SQL do ứng dụng Java chủ động viết có cấu trúc đúng trong mọi nhánh được hỗ trợ, đồng thời bảo đảm tham số và kết quả vẫn được ánh xạ nhất quán.

## 1. Phân biệt ba thời điểm thất bại

| Thời điểm | Công việc chính | Ví dụ lỗi |
| --- | --- | --- |
| Nạp mapper | Đọc XML, phân giải fragment và xây dựng statement | XML sai, không tìm thấy `refid` |
| Tạo SQL theo đầu vào | Đánh giá biểu thức, chọn nhánh, duyệt collection | Property sai, biểu thức lỗi, collection không phù hợp |
| JDBC và database | Gán tham số và thực thi SQL cuối cùng | `WHERE AND`, `IN` thiếu danh sách, sai alias, sai dialect |

`<include>` được MyBatis phân giải khi xây dựng mapper. Các thẻ động có trong nội dung được include tiếp tục tham gia tạo SQL theo tham số lúc thực thi. Vì vậy, một fragment có thể được tìm thấy hoàn toàn hợp lệ nhưng vẫn tạo SQL sai trong một nhánh cụ thể.

Nếu lỗi nói không tìm thấy SQL fragment hoặc không phân giải được `refid`, ưu tiên sửa cấu hình và namespace. Nếu JDBC báo lỗi cú pháp gần `AND`, `FROM`, dấu phẩy hoặc dấu ngoặc, ưu tiên đọc SQL cuối cùng và nhánh đầu vào đã sinh ra nó.

## 2. Bắt đầu từ SQL thực tế, không chỉ từ XML

Ví dụ mapper nhìn có vẻ hợp lý:

```xml
SELECT id, name
FROM app_user
WHERE
<if test="name != null">
  name = #{name}
</if>
<if test="status != null">
  AND status = #{status}
</if>
```

Nếu `name == null` và `status != null`, SQL có thể thành:

```sql
SELECT id, name
FROM app_user
WHERE AND status = ?
```

Nếu cả hai đều null:

```sql
SELECT id, name
FROM app_user
WHERE
```

Một nhánh hợp lệ không chứng minh cả statement hợp lệ. Cần ghi lại:

- Statement id đầy đủ và mapper liên quan.
- SQL sau khi các nhánh đã được ghép.
- Nhánh được kích hoạt: điều kiện có/không, collection null/rỗng/có phần tử.
- Thứ tự mapping tham số, JDBC type hoặc Java type nếu lỗi liên quan bind.
- Database và dialect thực tế.

Dữ liệu nhạy cảm không cần xuất hiện nguyên văn trong log. Với lỗi cấu trúc SQL, hình dạng truy vấn và trạng thái nhánh thường đã đủ hữu ích.

## 3. Dùng where hoặc trim để quản lý điểm nối điều kiện

### 3.1. where xử lý tiền tố điều kiện

```xml
<select id="search" resultType="com.example.user.User">
  SELECT id, name
  FROM app_user
  <where>
    <if test="name != null">
      AND name = #{name}
    </if>
    <if test="status != null">
      AND status = #{status}
    </if>
  </where>
</select>
```

`<where>` chỉ thêm từ khóa `WHERE` khi có nội dung và loại bỏ `AND` hoặc `OR` ở đầu theo quy tắc của nó. Các nhánh có thể cùng bắt đầu bằng `AND`, giúp không phải đoán nhánh nào đứng đầu.

Điều đó không tự kiểm tra tính đúng đắn bên trong nhánh. Ví dụ `AND status =` vẫn sai; dấu ngoặc không cân bằng vẫn sai; một alias không tồn tại vẫn sai.

Nếu không có bộ lọc thì SQL không có `WHERE`. Đây là hành vi có chủ đích chỉ khi nghiệp vụ cho phép lấy toàn bộ dữ liệu. Nếu bắt buộc có bộ lọc hoặc tenant id, phải kiểm tra hợp đồng đầu vào và duy trì điều kiện bắt buộc một cách rõ ràng.

### 3.2. trim cho trường hợp cần kiểm soát riêng

Cấu trúc tương đương thường dùng:

```xml
<trim prefix="WHERE" prefixOverrides="AND |OR ">
  <if test="name != null">
    AND name = #{name}
  </if>
  <if test="status != null">
    AND status = #{status}
  </if>
</trim>
```

Khoảng trắng trong các token của `prefixOverrides` có ý nghĩa. Hãy giữ quy ước đơn giản, nhất quán; không coi thuộc tính này như một bộ phân tích cú pháp SQL có thể sửa mọi tổ hợp văn bản.

### 3.3. Dấu ngoặc quyết định cả cú pháp lẫn ý nghĩa

SQL đúng cú pháp nhưng sai nghiệp vụ cũng là lỗi ghép nhánh:

```sql
WHERE tenant_id = ? AND status = ? OR email = ?
```

Do độ ưu tiên toán tử, nhánh `OR email = ?` có thể thoát khỏi điều kiện tenant. Nếu nghiệp vụ yêu cầu giới hạn cả hai trường hợp trong tenant, cần nhóm:

```sql
WHERE tenant_id = ? AND (status = ? OR email = ?)
```

Dấu ngoặc phải được sinh cùng một đơn vị logic. Tránh mở ngoặc trong một `<if>` rồi đóng ngoặc trong một `<if>` khác có điều kiện khác.

## 4. Dấu phẩy trong UPDATE và INSERT

### 4.1. SET động dùng set

Ví dụ dễ tạo dấu phẩy thừa:

```xml
UPDATE app_user
SET
<if test="name != null">name = #{name},</if>
<if test="status != null">status = #{status},</if>
WHERE id = #{id}
```

Sửa cấu trúc:

```xml
<update id="updateUser">
  UPDATE app_user
  <set>
    <if test="name != null">name = #{name},</if>
    <if test="status != null">status = #{status},</if>
  </set>
  WHERE id = #{id}
</update>
```

`<set>` thêm `SET` khi có nội dung và loại bỏ dấu phẩy cuối phù hợp. Tuy nhiên, nếu cả `name` và `status` đều null, không có phép gán nào được sinh. Statement vẫn không có ý nghĩa UPDATE hợp lệ.

Cần chọn hợp đồng rõ ràng, chẳng hạn service từ chối yêu cầu không có trường cập nhật. Không thêm `id = id` chỉ để che trường hợp rỗng nếu nghiệp vụ chưa xác định ý nghĩa của thao tác đó.

`WHERE id = #{id}` trong ví dụ là điều kiện bắt buộc, không đặt trong nhánh tùy chọn có thể biến mất. Việc sửa dấu phẩy không đủ nếu nhánh động còn có thể làm UPDATE mất điều kiện giới hạn.

### 4.2. Danh sách cột và danh sách giá trị phải đi cùng nhau

```xml
<insert id="insertUser">
  INSERT INTO app_user
  <trim prefix="(" suffix=")" suffixOverrides=",">
    id,
    <if test="name != null">name,</if>
    <if test="status != null">status,</if>
  </trim>
  VALUES
  <trim prefix="(" suffix=")" suffixOverrides=",">
    #{id},
    <if test="name != null">#{name},</if>
    <if test="status != null">#{status},</if>
  </trim>
</insert>
```

Hai phía dùng cùng thứ tự và cùng điều kiện. Nếu một phía kiểm tra `name != null` nhưng phía kia kiểm tra `name != ''`, số cột và số giá trị có thể khác nhau với chuỗi rỗng.

Không chỉ kiểm tra số lượng; kiểm tra cả vị trí. Hai danh sách có cùng số phần tử nhưng thứ tự khác nhau có thể ghi nhầm cột hoặc gây lỗi chuyển đổi dữ liệu.

Ví dụ trên giả định `id` luôn được cung cấp. Nếu database sinh id, cần thiết kế INSERT và cơ chế nhận generated key phù hợp thay vì sao chép nguyên mẫu.

## 5. foreach và collection rỗng

Ví dụ dễ lỗi:

```xml
AND id IN
<foreach collection="ids" item="id" open="(" separator="," close=")">
  #{id}
</foreach>
```

Khi collection rỗng, không có danh sách phần tử được sinh. Phần `AND id IN` nằm bên ngoài vẫn có thể còn lại, tạo SQL không hợp lệ. Không giả định các thuộc tính `open` và `close` sẽ biến tập rỗng thành một biểu thức SQL hợp lệ.

Trước khi sửa XML, chọn ý nghĩa cho đầu vào rỗng:

| Ý nghĩa nghiệp vụ | Cách xử lý có thể chọn |
| --- | --- |
| Không cung cấp bộ lọc id | Bỏ toàn bộ điều kiện IN |
| Yêu cầu tìm trong tập không có phần tử | Sinh điều kiện luôn sai hoặc trả danh sách rỗng ở service |
| Đầu vào không hợp lệ | Từ chối ở lớp kiểm tra đầu vào |

Nếu “rỗng nghĩa là không có kết quả”, một mẫu rõ ràng là:

```xml
<choose>
  <when test="ids != null and ids.size() > 0">
    AND id IN
    <foreach collection="ids" item="id"
             open="(" separator="," close=")">
      #{id}
    </foreach>
  </when>
  <otherwise>
    AND 1 = 0
  </otherwise>
</choose>
```

Ví dụ này chủ đích coi cả null và rỗng là không có kết quả. Nếu null có nghĩa “không lọc”, cần tách trường hợp đó, không dùng mẫu nguyên xi.

Thuộc tính `nullable` của `<foreach>` ở các phiên bản hỗ trợ điều khiển cách xử lý collection null. Nó không quyết định thay nghiệp vụ của tập rỗng và không sửa phần SQL như `id IN` nằm ngoài vòng lặp.

Với danh sách lớn, còn phải xét giới hạn số tham số và giới hạn của database. Chia nhóm để đáp ứng giới hạn cũng cần nhóm `OR` bằng ngoặc đúng; đây không chỉ là vấn đề cú pháp của foreach.

## 6. include: mỗi fragment cần một trách nhiệm rõ ràng

### 6.1. Lỗi dấu phẩy ở ranh giới fragment

Fragment:

```xml
<sql id="userColumns">
  u.id, u.name,
</sql>
```

Nơi dùng:

```xml
SELECT <include refid="userColumns"/>
FROM app_user u
```

Kết quả có dấu phẩy trước `FROM`:

```sql
SELECT u.id, u.name, FROM app_user u
```

Chọn một quy ước: fragment trả toàn bộ danh sách cột không có dấu phẩy cuối, hoặc caller chịu trách nhiệm ghép các mục bằng cấu trúc trim thích hợp. Đừng để mỗi nơi sử dụng tự đoán fragment có mang dấu phẩy hay không.

Một fragment đơn giản, dễ dùng lại:

```xml
<sql id="userColumns">
  u.id, u.name, u.status
</sql>
```

### 6.2. Lỗi alias không khớp

```xml
<sql id="userColumns">
  u.id, u.name
</sql>
```

```xml
SELECT <include refid="userColumns"/>
FROM app_user usr
```

Fragment dùng alias `u` nhưng câu FROM chỉ khai báo `usr`. Include được tìm thấy và SQL có thể trông gần đúng, nhưng database không giải quyết được alias.

Có thể cố định alias nhất quán hoặc dùng property cấu hình ở include:

```xml
<sql id="columnsWithAlias">
  ${alias}.id, ${alias}.name
</sql>

<select id="findAll" resultMap="userResult">
  SELECT
  <include refid="columnsWithAlias">
    <property name="alias" value="u"/>
  </include>
  FROM app_user u
</select>
```

Ở đây `alias` là giá trị cấu hình cố định do người viết mapper cung cấp trong quá trình include. Không truyền dữ liệu yêu cầu bên ngoài vào vị trí thay văn bản này.

### 6.3. Fragment điều kiện không nên mang WHERE tùy tiện

Fragment mang `WHERE` rồi được đặt trong `<where>` có thể tạo hai từ khóa. Fragment mang `AND` rồi dùng ngay sau `FROM` có thể thiếu `WHERE`.

Một quy ước dễ kiểm soát:

- Fragment cột chỉ chứa biểu thức cột.
- Fragment điều kiện chứa các điều kiện với `AND`/`OR` theo hợp đồng đã thống nhất.
- Statement sở hữu `SELECT`, `FROM`, `<where>`, `<set>` và các điểm nối chính.

Không phải mọi dự án phải dùng cùng quy ước, nhưng mỗi fragment cần có hợp đồng rõ. Việc dùng chung fragment không loại bỏ trách nhiệm kiểm tra SQL ở từng nơi gọi.

### 6.4. Namespace của refid

Trong cùng namespace có thể dùng tên ngắn:

```xml
<include refid="userColumns"/>
```

Khi tham chiếu fragment ở namespace khác, dùng tên đầy đủ tương ứng. Nếu fragment chưa được phân giải, xử lý lỗi `refid` và tài nguyên mapper trước; đó khác với trường hợp fragment đã ghép xong nhưng SQL sai dấu phẩy.

## 7. Khoảng trắng, comment và cú pháp XML

### 7.1. Không dựa vào việc nối chuỗi sẽ tự sửa từ khóa

Khi các mảnh được ghép, hãy giữ ranh giới từ khóa và biểu thức rõ ràng. Đặc biệt thận trọng với SQL trong annotation hoặc các chuỗi do provider tạo, nơi `"FROM app_user" + "WHERE ..."` thành `FROM app_userWHERE ...` nếu thiếu khoảng trắng.

MyBatis có cơ chế nối nội dung SQL, nhưng không phải bộ sửa lỗi ngữ pháp. Hãy nhìn SQL cuối thay vì suy ra từ cách xuống dòng trong mã nguồn.

### 7.2. Comment có thể nuốt phần SQL kế tiếp

Comment `--` kéo dài đến hết dòng. Khi cấu hình hoặc công cụ khác làm thay đổi khoảng trắng, câu SQL có thể bị tác động khác với hình thức ban đầu. Không dựa vào comment cuối dòng để phân tách các mảnh động; bỏ comment không cần thiết trong quá trình tái hiện và đối chiếu SQL thực tế được gửi.

### 7.3. Toán tử nhỏ hơn trong XML

XML yêu cầu escape ký tự `<` trong nội dung văn bản phù hợp:

```xml
<if test="maxId != null">
  AND id &lt; #{maxId}
</if>
```

Có thể dùng CDATA cho đoạn văn bản SQL cần thiết, nhưng nếu đặt cả `<if>` hoặc `<foreach>` bên trong CDATA thì chúng trở thành văn bản, không còn là thẻ động được xử lý như mong muốn.

Phân biệt lỗi XML không parse được với SQL được tạo ra sai. Chúng nằm ở hai giai đoạn khác nhau và cần bằng chứng khác nhau.

## 8. Placeholder và thay thế văn bản không hoán đổi cho nhau

`#{...}` tạo parameter mapping và placeholder JDBC phù hợp cho giá trị:

```xml
AND status = #{status}
```

`${...}` chèn văn bản vào SQL. Nếu dùng cho dữ liệu yêu cầu tùy ý, nó có thể vừa phá cú pháp vừa dẫn đến SQL injection.

Các lỗi thường gặp:

```xml
ORDER BY #{sortColumn}
```

Placeholder là giá trị, không phải cách chọn một định danh cột tùy ý. Tùy database, câu này có thể bị từ chối hoặc không sắp xếp theo cột mong muốn.

Một cách chọn cột được phép:

```xml
ORDER BY
<choose>
  <when test="sort == 'NAME'">name</when>
  <when test="sort == 'STATUS'">status</when>
  <otherwise>id</otherwise>
</choose>
```

Các cột trong ví dụ là văn bản cố định của mapper. Chiều sắp xếp cũng nên chọn từ các nhánh cố định hoặc enum đã ánh xạ rõ, thay vì nối trực tiếp chuỗi từ yêu cầu.

Không đặt `#{...}` trong dấu nháy như một phần của literal:

```xml
<!-- Không tạo pattern tìm kiếm theo cách này. -->
AND name LIKE '%#{keyword}%'
```

Chuẩn bị giá trị pattern ở Java rồi bind toàn bộ:

```java
String pattern = "%" + keyword + "%";
```

```xml
AND name LIKE #{pattern}
```

Cách tạo pattern còn phải xét hợp đồng ký tự wildcard và escape nếu cần tìm `%` hoặc `_` theo nghĩa ký tự thường. Điều đó tách biệt với việc bảo đảm placeholder đứng đúng vị trí.

## 9. Xem BoundSql để kiểm tra cấu trúc đã ghép

`MappedStatement.getBoundSql(parameterObject)` cho phép quan sát SQL và parameter mapping được tạo mà chưa chạy truy vấn. Ví dụ dưới đây giả định mapper khai báo `@Param("filter")`, và XML chỉ tham chiếu đầu vào qua tên `filter`:

```java
UserSearch filter = new UserSearch();
filter.setStatus("ACTIVE");
filter.setIds(List.of(10L, 20L));

Map<String, Object> parameters = new HashMap<>();
parameters.put("filter", filter);

MappedStatement statement = sqlSessionFactory.getConfiguration()
    .getMappedStatement("com.example.user.UserMapper.search");

BoundSql boundSql = statement.getBoundSql(parameters);
System.out.println(boundSql.getSql());

for (ParameterMapping mapping : boundSql.getParameterMappings()) {
    System.out.printf("property=%s, javaType=%s, jdbcType=%s%n",
        mapping.getProperty(),
        mapping.getJavaType(),
        mapping.getJdbcType());
}
```

Các kiểu thuộc `org.apache.ibatis.mapping` là `MappedStatement`, `BoundSql` và `ParameterMapping`; ví dụ còn dùng `java.util.List`, `Map`, `HashMap`. `UserSearch` được mô tả ở ví dụ tiếp theo.

Cần truyền đúng hình dạng tham số. Với mapper có nhiều `@Param`, không đưa một bean bất kỳ rồi kết luận SQL lỗi; cấu trúc đầu vào cần tương ứng các tên mà mapper dùng.

Tham số do foreach hoặc bind tạo có thể nằm trong additional parameters của `BoundSql`, với tên nội bộ không trùng trực tiếp tên field đầu vào. Khi xây dựng công cụ chẩn đoán giá trị, phải xét cơ chế đó thay vì chỉ đọc property trên đối tượng gốc. Không sửa tên tham số nội bộ để “làm đẹp” log.

`BoundSql` giúp kiểm tra SQL động và thứ tự mapping. Nó không chứng minh SQL đúng dialect, không xác nhận schema tồn tại và chưa thực hiện mọi thao tác TypeHandler/JDBC xảy ra khi bind và đọc kết quả.

## 10. Ví dụ tổng hợp có hợp đồng null và rỗng rõ ràng

Giả định:

- `UserSearch` là JavaBean có `String status`, `List<Long> ids` và getter/setter tương ứng.
- `UserRow` có `Long id`, `String displayName`, `String status` cùng đường khởi tạo/ghi phù hợp.
- `filter` bắt buộc khác null, được kiểm tra trước khi gọi mapper.
- `ids == null` nghĩa là không lọc id; danh sách rỗng nghĩa là không có kết quả.

Interface:

```java
package com.example.user;

import java.util.List;
import org.apache.ibatis.annotations.Param;

public interface UserMapper {
    List<UserRow> search(@Param("filter") UserSearch filter);
}
```

XML:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="com.example.user.UserMapper">

  <resultMap id="userResult" type="com.example.user.UserRow">
    <id property="id" column="id"/>
    <result property="displayName" column="display_name"/>
    <result property="status" column="status"/>
  </resultMap>

  <sql id="userColumns">
    u.id, u.display_name, u.status
  </sql>

  <select id="search" resultMap="userResult">
    SELECT <include refid="userColumns"/>
    FROM app_user u
    <where>
      <if test="filter.status != null">
        AND u.status = #{filter.status}
      </if>

      <if test="filter.ids != null">
        <choose>
          <when test="filter.ids.size() > 0">
            AND u.id IN
            <foreach collection="filter.ids" item="id"
                     open="(" separator="," close=")">
              #{id}
            </foreach>
          </when>
          <otherwise>
            AND 1 = 0
          </otherwise>
        </choose>
      </if>
    </where>
    ORDER BY u.id
  </select>

</mapper>
```

Với `status = "ACTIVE"`, `ids = [10, 20]`, hình dạng SQL là:

```sql
SELECT u.id, u.display_name, u.status
FROM app_user u
WHERE u.status = ? AND u.id IN (?, ?)
ORDER BY u.id
```

Với `status = null`, `ids = []`:

```sql
SELECT u.id, u.display_name, u.status
FROM app_user u
WHERE 1 = 0
ORDER BY u.id
```

Với cả hai không có bộ lọc theo hợp đồng trên, SQL lấy toàn bộ người dùng và sắp theo id. Chỉ giữ khả năng này nếu nghiệp vụ cho phép; phân trang và phạm vi dữ liệu cần được thiết kế thêm cho truy vấn thực tế.

## 11. Kiểm thử theo ma trận nhánh

Không cần thử mọi giá trị dữ liệu để phát hiện lỗi cấu trúc, nhưng phải bao phủ các trạng thái làm SQL đổi hình dạng.

| Trường hợp | Điều cần xác nhận |
| --- | --- |
| Không có điều kiện tùy chọn | Không có `WHERE` rỗng; phạm vi dữ liệu đúng hợp đồng |
| Chỉ điều kiện đầu | Không thừa toán tử nối |
| Chỉ điều kiện sau | Không tạo `WHERE AND` |
| Nhiều điều kiện | Có khoảng nối và ngoặc đúng |
| Collection null | Hành vi đúng hợp đồng đã chọn |
| Collection rỗng | Không có `IN` thiếu toán hạng hoặc vô tình mở rộng truy vấn |
| Collection một/nhiều phần tử | Ngoặc, dấu phẩy và số placeholder đúng |
| UPDATE không có trường | Được từ chối hoặc xử lý theo hợp đồng rõ ràng |
| INSERT có các cột tùy chọn | Cột và giá trị khớp số lượng, thứ tự |
| Mỗi nơi dùng include | Alias, dấu phẩy và ranh giới SQL đúng |

Kiểm tra `BoundSql` hữu ích cho cấu trúc và parameter mapping. Kiểm thử tích hợp với database hoặc dialect tương ứng cần xác nhận cú pháp, schema và kết quả. Tránh chỉ khẳng định chuỗi SQL bằng so sánh toàn bộ khoảng trắng, vì khác biệt định dạng có thể không ảnh hưởng hành vi.

Với truy vấn đọc, chuẩn bị dữ liệu để phát hiện sai `AND`/`OR`, không chỉ phát hiện exception. Với UPDATE/DELETE, kiểm tra đúng số hàng và phạm vi bị tác động trong giao dịch kiểm thử có kiểm soát.

## 12. Quy trình điều tra một lỗi mới

1. Đọc cause JDBC để lấy vị trí hoặc token mà database từ chối.
2. Xác định statement id và SQL cuối cùng của đúng lần thất bại.
3. Ghi lại trạng thái các nhánh, độ dài collection và tên fragment liên quan.
4. Tách lỗi nạp include, lỗi đánh giá đầu vào và lỗi SQL lúc thực thi.
5. Kiểm tra điểm nối: `WHERE`, `AND`/`OR`, dấu phẩy, ngoặc, alias và placeholder.
6. Sửa hợp đồng nhánh rỗng hoặc fragment thay vì thêm ký tự để chữa một đầu vào duy nhất.
7. Xác minh lại các nhánh lân cận và chạy truy vấn trên database phù hợp.

Không thay `#{}` bằng `${}` để làm mất một lỗi bind, không thêm `WHERE 1 = 1` rồi bỏ qua phần điều kiện bắt buộc, và không xóa bộ lọc gây lỗi mà chưa kiểm tra phạm vi dữ liệu. Mỗi sửa đổi cần giữ cả cú pháp lẫn ý nghĩa truy vấn.

Lỗi SQL động được giải quyết bền vững khi mapper có hợp đồng rõ cho từng nhánh và từng fragment. SQL cuối cùng, cấu trúc tham số và dữ liệu kết quả là ba bằng chứng cần nối với nhau để xác nhận bản sửa đúng.