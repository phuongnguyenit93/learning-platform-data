# Không tìm thấy thuộc tính getter hoặc setter phù hợp

MyBatis cần đọc thuộc tính Java khi tạo SQL và gán tham số, đồng thời cần tạo đối tượng rồi ghi dữ liệu khi ánh xạ kết quả. Nếu tên thuộc tính trong mapper không khớp cấu trúc đối tượng thực tế, lỗi có thể xuất hiện dưới dạng “không có getter”, “không có setter” hoặc “không thể gán thuộc tính”.

Bài học thuộc chương **Chẩn đoán lỗi** của module **MYBATIS**. Mục tiêu là xác định MyBatis đang đọc hay ghi đối tượng nào, phân biệt tên cột SQL với tên thuộc tính Java, và sửa đúng đường dẫn thuộc tính trong Mapper, SQL động, `resultMap` hoặc cấu hình generated key.

## 1. Hai chiều truy cập thuộc tính

Một lời gọi mapper có hai chiều xử lý chính:

```text
Đối tượng đầu vào
  -> đọc thuộc tính
  -> tạo SQL động và gán tham số JDBC
  -> cơ sở dữ liệu
  -> đọc ResultSet
  -> tạo đối tượng và ghi thuộc tính kết quả
```

Ngoài ra, thao tác insert có thể ghi generated key trở lại đối tượng đầu vào. Vì vậy, lỗi setter không nhất thiết thuộc về một truy vấn SELECT.

| Vị trí sử dụng | MyBatis thường cần làm gì? | Ví dụ |
| --- | --- | --- |
| `#{user.name}` | Đọc thuộc tính đầu vào để bind tham số | Đọc `name` của tham số `user` |
| `<if test="filter.active != null">` | Đánh giá biểu thức trên đầu vào | Đọc `active` của `filter` |
| `<result property="displayName" column="display_name"/>` | Ghi kết quả vào đối tượng | Gán cột cho thuộc tính Java |
| `keyProperty="user.id"` | Ghi generated key về đầu vào | Gán id sau insert |
| Constructor mapping | Đưa giá trị vào constructor | Khởi tạo đối tượng bất biến |

Muốn sửa nhanh, trước hết xác định chiều truy cập. Thêm setter vào DTO kết quả không chữa được một đường dẫn tham số sai ở `#{...}`.

## 2. Property trong mapper là tên thuộc tính Java

Giả sử lớp Java có:

```java
public class User {
    private String displayName;

    public String getDisplayName() {
        return displayName;
    }

    public void setDisplayName(String displayName) {
        this.displayName = displayName;
    }
}
```

Tên thuộc tính là `displayName`, không phải `getDisplayName`, `setDisplayName` hay `display_name`.

Cách tham chiếu đúng:

```xml
#{displayName}
```

```xml
<result property="displayName" column="display_name"/>
```

Cách dễ gây lỗi:

```xml
#{getDisplayName}
```

```xml
<result property="display_name" column="display_name"/>
```

Trong `resultMap`, `property` thuộc mô hình Java; `column` thuộc tập kết quả SQL. Hai phía có thể khác tên và được nối bằng mapping rõ ràng.

`mapUnderscoreToCamelCase` hỗ trợ ánh xạ tự động tên cột như `display_name` sang `displayName`. Nó không tự sửa tên tham số `#{display_name}` thành `#{displayName}`, không đổi tên property trong biểu thức SQL động và không làm cho một thuộc tính Java chưa tồn tại xuất hiện.

Tên thuộc tính có phân biệt chữ hoa, chữ thường trong nhiều đường truy cập. Không dựa vào việc một cơ chế ánh xạ tự động tìm tên linh hoạt để kết luận mọi tham chiếu property đều không phân biệt hoa thường.

## 3. “Không có getter” không luôn có nghĩa là thiếu một method getX

MyBatis có lớp phản chiếu và wrapper để làm việc với bean, trường dữ liệu, map và các kiểu đối tượng khác. Với bean thông thường, cơ chế phản chiếu có thể dùng trường làm đường truy cập khi không có accessor phù hợp, tùy cấu trúc lớp và khả năng truy cập ở môi trường chạy.

Vì vậy, cần tránh hai kết luận cực đoan:

- “Không khai báo getter/setter thì MyBatis chắc chắn không chạy.”
- “MyBatis truy cập được field nên mọi DTO đều không cần hợp đồng truy cập rõ ràng.”

Khi xuất hiện thông báo thiếu getter, ý nghĩa thực tế là MyBatis không giải quyết được một đường đọc phù hợp cho tên property trên loại đối tượng đang xử lý. Nguyên nhân có thể là sai tên, sai đối tượng, sai đường dẫn hoặc cấu trúc accessor không tương thích.

Dùng JavaBean accessor rõ ràng là lựa chọn dễ đọc và dễ kiểm tra cho DTO có thể thay đổi. Với đối tượng bất biến, nên thiết kế constructor mapping thay vì dựa vào khả năng sửa field bằng reflection.

## 4. Đọc thông báo để biết đối tượng nào bị truy cập sai

Các đoạn thông báo thường gặp:

```text
There is no getter for property named 'userName' in 'class com.example.User'
```

```text
There is no setter for property named 'display_name' in 'class com.example.User'
```

```text
Could not set property 'id' of 'class com.example.User' with value ...
```

Thông báo thứ ba không đồng nghĩa thiếu setter. Nó cũng có thể do sai kiểu, giá trị không phù hợp hoặc code trong setter ném lỗi.

Ghi lại ít nhất bốn thông tin:

1. Tên property hoặc đường dẫn đang thất bại.
2. Lớp Java mà MyBatis thực sự đang truy cập.
3. Statement hoặc mapper liên quan.
4. Nguyên nhân sâu hơn, nếu có.

Nếu bạn nghĩ mapper đang nhận `UserFilter` nhưng lỗi nhắc đến `Long`, hãy ưu tiên điều tra hình dạng tham số. Nếu lỗi nhắc DTO khác với DTO dự kiến, kiểm tra `resultType`, `resultMap`, type alias và kiểu generic của method.

Trong Spring Boot, ngoại lệ này có thể bị bọc bởi lỗi truy cập dữ liệu hoặc lỗi service. Đọc tiếp cause đến `ReflectionException`, lỗi đánh giá biểu thức hoặc ngoại lệ thực sự từ setter/constructor.

## 5. Hình dạng tham số quyết định đường dẫn property

### 5.1. Một bean không có @Param

Interface:

```java
User find(UserFilter filter);
```

Nếu `UserFilter` có thuộc tính `email`, cách tham chiếu thông thường là:

```xml
WHERE email = #{email}
```

Tên biến Java `filter` trong chữ ký không tự tạo một tầng bắt buộc tên `filter` cho trường hợp một bean thông thường không có `@Param`.

Dùng `#{filter.email}` trong khi đối tượng gốc chính là `UserFilter` khiến hệ thống có thể tìm thuộc tính `filter` bên trong `UserFilter`. Nếu thuộc tính đó không tồn tại, lỗi xuất hiện dù lớp có getter `getEmail()` hoàn toàn đúng.

### 5.2. Một bean có @Param

Interface:

```java
User find(@Param("filter") UserFilter filter);
```

Lúc này dùng tên đã khai báo:

```xml
WHERE email = #{filter.email}
```

Đường dẫn gồm hai bước:

```text
tham số tên filter -> thuộc tính email của UserFilter
```

Nếu vừa thêm `@Param("filter")` vào interface nhưng không sửa XML từ `#{email}` sang `#{filter.email}`, lỗi có thể chuyển thành không tìm thấy tham số. Cần sửa hợp đồng ở cả hai đầu.

### 5.3. Nhiều tham số

Nên đặt tên rõ ràng:

```java
List<User> search(
    @Param("filter") UserFilter filter,
    @Param("limit") int limit
);
```

XML:

```xml
WHERE email = #{filter.email}
```

Giá trị `#{limit}` là tham số độc lập; `#{filter.limit}` chỉ đúng nếu chính bean có thuộc tính `limit` và bạn có ý định dùng nó.

MyBatis có cơ chế tên mặc định và có thể dùng tên tham số thực theo cấu hình, thông tin biên dịch. Với nhiều tham số, `@Param` giúp đường dẫn không phụ thuộc các chi tiết đó.

### 5.4. Tham số scalar và Map

Một tham số scalar như `Long` không phải DTO chứa thuộc tính `id`. Với một tham số đơn giản, MyBatis có thể bind trực tiếp giá trị thông qua TypeHandler. Vì vậy, không suy luận rằng mọi tên xuất hiện trong `#{...}` của trường hợp scalar đều chứng minh có một property tương ứng.

Để hợp đồng dễ hiểu, có thể dùng:

```java
User findById(@Param("id") long id);
```

```xml
WHERE id = #{id}
```

Với `Map`, các đoạn đường dẫn thường là key của map, không phải getter JavaBean. Key thiếu có thể trả về `null` hoặc gây lỗi theo loại map/wrapper và ngữ cảnh. Không thêm getter vào DTO để sửa một key map bị viết sai.

## 6. SQL động và foreach có thể đổi đối tượng đang được đọc

### 6.1. Biểu thức if phải khớp tên tham số

```java
List<User> search(@Param("filter") UserFilter filter);
```

XML:

```xml
<select id="search" resultMap="userResult">
  SELECT id, display_name
  FROM app_user
  <where>
    <if test="filter != null and filter.displayName != null">
      display_name = #{filter.displayName}
    </if>
  </where>
</select>
```

Có hai nơi cần nhất quán: biểu thức `test` và placeholder `#{...}`. Sửa một nơi nhưng bỏ quên nơi còn lại có thể khiến lỗi chỉ xảy ra với một nhánh đầu vào.

Kiểm tra `null` xử lý trường hợp đối tượng chưa có giá trị. Nó không sửa lỗi property viết sai. Ví dụ `filter.dispayName` vẫn là lỗi hợp đồng thuộc tính, dù đã có điều kiện `filter != null`.

### 6.2. item trong foreach là một đối tượng khác

Interface:

```java
int insertMany(@Param("users") List<User> users);
```

XML minh họa cho database hỗ trợ cú pháp insert nhiều hàng này:

```xml
<insert id="insertMany">
  INSERT INTO app_user (display_name)
  VALUES
  <foreach collection="users" item="user" separator=",">
    (#{user.displayName})
  </foreach>
</insert>
```

Trong vòng lặp, `user` là một phần tử `User`, còn `users` là danh sách. `#{users.displayName}` cố đọc thuộc tính từ sai đối tượng. Nếu phần tử thực tế của danh sách lại là kiểu khác dự kiến, lỗi cũng có thể xuất hiện tại đây.

Không sửa bằng cách đổi mọi tên thành `list` hoặc `item` theo một ví dụ tìm thấy ở nơi khác. Tên đúng phải theo `@Param`, `collection` và `item` của mapper đang chạy.

## 7. Lỗi setter trong resultMap

Giả sử DTO có property `displayName`, nhưng mapping ghi:

```xml
<resultMap id="userResult" type="com.example.user.User">
  <id property="id" column="id"/>
  <result property="userName" column="display_name"/>
</resultMap>
```

Nếu `User` không có đường ghi property `userName`, lỗi có thể xuất hiện lúc xây dựng hoặc sử dụng mapping, tùy phần thông tin cần phân giải. Sửa bằng tên Java đúng:

```xml
<result property="displayName" column="display_name"/>
```

Các trường hợp cần kiểm tra tiếp:

| Tình huống | Hướng sửa |
| --- | --- |
| Property viết sai | Đồng bộ tên với mô hình Java |
| Mapper dùng nhầm DTO | Sửa `type`, `resultType`, type alias hoặc chữ ký method |
| DTO bất biến | Dùng constructor mapping phù hợp |
| Nested association dùng nhầm type | Kiểm tra kiểu của đối tượng con và mapping lồng nhau |
| Cột trả về khác kiểu dự kiến | Sửa SQL, kiểu Java hoặc TypeHandler theo hợp đồng dữ liệu |
| Setter ném ngoại lệ | Đọc cause và xử lý điều kiện mà setter yêu cầu |

`javaType` hoặc `jdbcType` không tạo ra setter chưa tồn tại. Các thuộc tính đó cung cấp thông tin kiểu cho mapping; chúng không sửa tên property.

## 8. Có setter nhưng vẫn không gán được

### 8.1. Chữ ký accessor không nhất quán

Một cặp dễ hiểu là:

```java
public Long getId() {
    return id;
}

public void setId(Long id) {
    this.id = id;
}
```

Nếu getter trả `Long` nhưng setter nhận kiểu không liên quan, hoặc có nhiều setter overload khó phân giải, cơ chế phản chiếu có thể không xác định được đường truy cập thống nhất.

Ưu tiên một cặp getter/setter rõ ràng cho mỗi property. Nếu buộc phải có overload vì thiết kế khác, kiểm tra xem MyBatis nhận diện loại property nào và có thể chuyển giá trị JDBC sang loại đó không.

Với boolean, đặt tên theo quy ước bean, chẳng hạn field `active` đi cùng `isActive()` và `setActive(boolean)` cho kiểu nguyên thủy. Đừng mặc định field tên `isActive` sẽ khiến property có cùng tên trong mọi công cụ sinh accessor.

Tên viết tắt như `URL` cũng có quy tắc chữ hoa riêng của JavaBean. Hãy đối chiếu accessor được biên dịch thực tế và thống nhất tên property trong mapper thay vì suy đoán từ tên field.

### 8.2. Setter có logic và từ chối dữ liệu

```java
public void setAge(int age) {
    if (age < 0) {
        throw new IllegalArgumentException("age must be non-negative");
    }
    this.age = age;
}
```

Nếu database trả `age = -1`, lớp bọc có thể nói không thể gán property `age`. Setter tồn tại, nhưng chính logic trong setter thất bại. Thêm một setter khác hoặc đổi tên mapping sẽ che lệch vấn đề.

Cần xác định dữ liệu không hợp lệ, mô hình Java quá chặt so với hợp đồng database hay câu SQL đang chọn nhầm giá trị. Ngoại lệ từ reflection có thể có lớp bọc như `InvocationTargetException`; đọc cause để thấy `IllegalArgumentException` thực sự.

### 8.3. Kiểu nguyên thủy và null

`int` không biểu diễn `null`; `Integer` có thể. Khi cột cho phép `NULL`, hãy chọn kiểu Java theo ý nghĩa nghiệp vụ. MyBatis có quy tắc riêng về việc gọi setter khi giá trị null, và cấu hình như `callSettersOnNulls` không biến primitive thành kiểu nullable.

Không coi mọi giá trị mặc định `0` hoặc `false` là bằng chứng ánh xạ đúng. Có thể giá trị chưa được gán hoặc setter không được gọi trong nhánh xử lý null. Cần kiểm tra cả dữ liệu trả về và cấu trúc DTO.

## 9. Generated key là một đường ghi vào tham số

Interface:

```java
int insert(@Param("user") User user);
```

XML minh họa, giả định database và driver hỗ trợ lấy generated key theo cấu hình này:

```xml
<insert id="insert"
        useGeneratedKeys="true"
        keyProperty="user.id">
  INSERT INTO app_user (display_name)
  VALUES (#{user.displayName})
</insert>
```

`keyProperty` là đường dẫn thuộc tính Java được nhận generated key. Với tham số đã đặt tên `user`, đường dẫn đầy đủ `user.id` giúp chỉ rõ đối tượng cần cập nhật.

Các lỗi cần phân biệt:

- Không tìm đúng tham số `user`.
- Đối tượng `User` không có đường ghi `id` phù hợp.
- Kiểu generated key không tương thích với `id`.
- Driver/database không trả key theo cách dự kiến.
- `keyColumn` cần thiết trong cấu hình cụ thể nhưng chưa được chỉ rõ đúng.

Đổi tên cột database không tự sửa đường dẫn `keyProperty`. Ngược lại, thêm setter cho `id` không giải quyết việc driver chưa trả generated key.

Với đối tượng bất biến, cần thiết kế cách nhận id rõ ràng, chẳng hạn truy vấn trả về dữ liệu thích hợp hoặc tạo đối tượng mới từ kết quả theo khả năng của database và MyBatis đang dùng. Không mặc định cơ chế ghi key trở lại bean có thể cập nhật mọi loại đối tượng.

## 10. Constructor mapping cho đối tượng bất biến

Một DTO bất biến có thể không có setter theo chủ đích:

```java
package com.example.user;

public final class UserView {
    private final Long id;
    private final String displayName;

    public UserView(Long id, String displayName) {
        this.id = id;
        this.displayName = displayName;
    }

    public Long getId() {
        return id;
    }

    public String getDisplayName() {
        return displayName;
    }
}
```

Có thể ánh xạ bằng constructor:

```xml
<resultMap id="userViewResult" type="com.example.user.UserView">
  <constructor>
    <idArg column="id" javaType="java.lang.Long"/>
    <arg column="display_name" javaType="java.lang.String"/>
  </constructor>
</resultMap>
```

Ví dụ dùng thứ tự argument tương ứng constructor đã khai báo. Nếu dùng ánh xạ theo tên tham số constructor, cần bảo đảm cấu hình, annotation hoặc thông tin tên trong bytecode đáp ứng cách MyBatis phiên bản đó phân giải.

Với record hoặc kiểu bất biến khác, khả năng nhận diện constructor phụ thuộc phiên bản MyBatis và cấu trúc kiểu. Nguyên tắc vẫn là cung cấp đường khởi tạo phù hợp, không thêm setter chỉ để làm mất thông báo trong khi phá thiết kế bất biến.

## 11. Lombok, code sinh và class thực tế lúc chạy

Khi dùng Lombok, IDE có thể hiển thị accessor dự kiến nhưng bytecode được build hoặc artifact triển khai không chứa method như mong đợi. Các nguyên nhân cần kiểm tra gồm annotation processing, cấu hình build, artifact cũ và accessor sinh theo chế độ fluent.

Ví dụ, accessor dạng `displayName()` không giống một getter JavaBean thông thường `getDisplayName()` đối với mọi công cụ phản chiếu. Dù MyBatis có thể dùng field trong một số trường hợp, không nên suy ra cấu trúc accessor đã tương thích chỉ vì ứng dụng biên dịch.

Hướng kiểm tra:

1. Xác định class thực tế trong thông báo lỗi.
2. Xem getter/setter hoặc constructor mà artifact đã biên dịch cung cấp.
3. Đối chiếu tên và kiểu với mapper.
4. Kiểm tra ứng dụng có đang chạy bản JAR cũ hoặc class trùng từ dependency không.
5. Sau khi sửa, build lại và kiểm thử đúng mapper gây lỗi.

Không cần tắt toàn bộ cơ chế sinh code khi nguyên nhân chỉ là property viết sai trong XML. Ngược lại, sửa XML nhiều lần không giúp nếu runtime vẫn dùng class cũ.

## 12. Ví dụ nhất quán từ đầu vào đến đầu ra

DTO có thể thay đổi:

```java
package com.example.user;

public class User {
    private Long id;
    private String displayName;

    public User() {
    }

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
}
```

Mapper interface:

```java
package com.example.user;

import org.apache.ibatis.annotations.Param;

public interface UserMapper {
    User findById(@Param("id") long id);
    int insert(@Param("user") User user);
}
```

Mapper XML:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="com.example.user.UserMapper">

  <resultMap id="userResult" type="com.example.user.User">
    <id property="id" column="id"/>
    <result property="displayName" column="display_name"/>
  </resultMap>

  <select id="findById" resultMap="userResult">
    SELECT id, display_name
    FROM app_user
    WHERE id = #{id}
  </select>

  <insert id="insert"
          useGeneratedKeys="true"
          keyProperty="user.id">
    INSERT INTO app_user (display_name)
    VALUES (#{user.displayName})
  </insert>

</mapper>
```

Ví dụ giả định `app_user.id` được database sinh và JDBC driver hỗ trợ lấy generated key. Các hợp đồng được nối rõ ràng:

| Hợp đồng | Tên tương ứng |
| --- | --- |
| Tham số tìm kiếm | `@Param("id")` ↔ `#{id}` |
| Bean đầu vào insert | `@Param("user")` ↔ `#{user.displayName}` |
| Nơi nhận key | `keyProperty="user.id"` ↔ `User.setId(Long)` |
| Cột kết quả | `display_name` ↔ `property="displayName"` |
| Thuộc tính kết quả | `displayName` ↔ `User.setDisplayName(String)` |

## 13. Quy trình sửa lỗi có bằng chứng

1. Đọc nguyên nhân sâu nhất và ghi lại tên property, class, statement.
2. Xác định thao tác đọc tham số, đánh giá SQL động, ghi kết quả hay gán generated key.
3. Viết lại hình dạng tham số thực tế từ chữ ký mapper và `@Param`.
4. Đối chiếu từng đoạn của đường dẫn property với đúng đối tượng tại đoạn đó.
5. Nếu là đầu ra, đối chiếu cột, alias, `resultMap`, loại DTO và đường khởi tạo/ghi dữ liệu.
6. Nếu accessor tồn tại, đọc tiếp lỗi kiểu dữ liệu hoặc ngoại lệ trong accessor.
7. Kiểm tra artifact runtime khi mã nguồn và thông báo lỗi không khớp nhau.
8. Chạy lại mapper với dữ liệu đại diện và kiểm tra giá trị, không chỉ kiểm tra hết exception.

Kiểm thử nên bao phủ nhánh có và không có điều kiện SQL động, dữ liệu `NULL` nếu hợp đồng cho phép, phần tử collection thực tế và generated key nếu mapper dùng nó. Những ca này xác minh đường truy cập thuộc tính mà một lần khởi động ứng dụng chưa chắc đã sử dụng.

Lỗi getter/setter thường là dấu hiệu một hợp đồng tên hoặc kiểu đã bị lệch giữa Java và mapper. Khi xác định đúng đối tượng và đúng chiều truy cập, việc sửa thường rõ ràng: đồng bộ đường dẫn, chọn đúng DTO, cung cấp accessor phù hợp hoặc dùng constructor mapping theo thiết kế của đối tượng.