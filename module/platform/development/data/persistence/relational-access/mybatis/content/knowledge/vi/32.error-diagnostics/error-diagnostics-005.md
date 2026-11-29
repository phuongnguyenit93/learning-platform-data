# Trùng mapped statement hoặc resultMap

Trong MyBatis, câu SQL và quy tắc ánh xạ kết quả đều được đăng ký bằng một định danh. Khi hai khai báo cố chiếm cùng định danh trong một `Configuration`, MyBatis thường dừng khởi tạo thay vì âm thầm chọn một khai báo. Đây là cơ chế bảo vệ: nếu cho phép ghi đè tùy ý, cùng một lời gọi mapper có thể chạy SQL khác nhau tùy thứ tự nạp tài nguyên.

Bài học thuộc chương **Chẩn đoán lỗi** của module **MYBATIS**. Mục tiêu là phân biệt xung đột `mapped statement`, xung đột `resultMap`, sự nhập nhằng của tên rút gọn và lỗi đăng ký mapper ở Spring; từ đó sửa đúng nguồn cấu hình thay vì chỉ đổi tên để ứng dụng khởi động được.

## 1. MyBatis định danh một khai báo như thế nào?

### 1.1. Namespace kết hợp với id

Với mapper XML:

```xml
<mapper namespace="com.example.user.UserMapper">
  <resultMap id="userResult" type="com.example.user.User">
    <id property="id" column="id"/>
    <result property="name" column="name"/>
  </resultMap>

  <select id="findById" resultMap="userResult">
    SELECT id, name
    FROM app_user
    WHERE id = #{id}
  </select>
</mapper>
```

Hai định danh đầy đủ được tạo ra là:

| Loại khai báo | Định danh đầy đủ |
| --- | --- |
| Mapped statement | `com.example.user.UserMapper.findById` |
| Result map | `com.example.user.UserMapper.userResult` |

`select`, `insert`, `update`, `delete` cùng tham gia kho mapped statement. Vì vậy, một `<select id="save">` và một `<update id="save">` trong cùng namespace vẫn xung đột; loại thao tác SQL không tạo thêm một phần của định danh.

Mapped statement và result map nằm trong hai kho riêng. Do đó, `<select id="userResult">` và `<resultMap id="userResult">` không tự xung đột với nhau chỉ vì cùng tên. Tuy nhiên, dùng tên thể hiện đúng vai trò sẽ giúp đọc lỗi nhanh hơn.

### 1.2. Phạm vi là một Configuration

Tính duy nhất được xét bên trong một `org.apache.ibatis.session.Configuration`, thường gắn với một `SqlSessionFactory`. Hai ứng dụng độc lập, hoặc hai factory có cấu hình thực sự tách biệt, có thể sử dụng cùng định danh mapper.

Trong ứng dụng nhiều datasource, vấn đề thường nằm ở việc mỗi factory nhận nhầm cùng một tập tài nguyên hoặc cùng dùng một cấu hình bị sửa nhiều lần. Chỉ tạo thêm factory không phải cách sửa xung đột hợp lý nếu ranh giới truy cập dữ liệu chưa được thiết kế rõ.

## 2. Nhận diện đúng loại thông báo

Chuỗi thông báo cụ thể có thể khác theo phiên bản và lớp tích hợp. Các đoạn thường gặp gồm:

```text
Mapped Statements collection already contains key
com.example.user.UserMapper.findById
```

```text
Result Maps collection already contains key
com.example.user.UserMapper.userResult
```

Một số phiên bản bổ sung tên tài nguyên có khai báo cũ và khai báo mới. Đây là bằng chứng có giá trị để tìm hai nguồn đăng ký.

Trong Spring Boot, lỗi gốc có thể nằm dưới nhiều lớp ngoại lệ:

```text
BeanCreationException
  -> lỗi tạo SqlSessionFactory
     -> BuilderException hoặc PersistenceException
        -> IllegalArgumentException: ... already contains key ...
```

Không dừng ở dòng “không tạo được bean”. Hãy tìm nguyên nhân sâu nhất có tên kho, định danh đầy đủ và tài nguyên liên quan. Lỗi có thể xuất hiện khi khởi tạo hoặc khi MyBatis hoàn tất việc phân giải các khai báo còn chờ; thời điểm xuất hiện không đủ để xác định nguồn trùng.

| Dấu hiệu | Ý nghĩa chính | Hướng kiểm tra đầu tiên |
| --- | --- | --- |
| `Mapped Statements ... already contains key` | Hai khai báo statement trùng định danh | XML, annotation SQL, tài nguyên được nạp |
| `Result Maps ... already contains key` | Hai khai báo result map trùng định danh | `<resultMap>`, `@Results(id=...)`, bản sao XML |
| Tên rút gọn `is ambiguous` | Nhiều định danh đầy đủ có cùng phần tên cuối | Cách tham chiếu bằng tên ngắn |
| `Invalid bound statement (not found)` | Không tìm thấy statement mong đợi | Namespace, id, tài nguyên chưa được nạp |
| Lỗi tên bean mapper ở Spring | Xung đột trong container Spring | Phạm vi scan và tên bean |

Hai hàng cuối có thể xuất hiện trong cùng dự án nhưng không đồng nghĩa với trùng kho khai báo MyBatis.

## 3. Các nguyên nhân trùng mapped statement

### 3.1. Hai statement cùng id trong cùng namespace

Ví dụ sai:

```xml
<mapper namespace="com.example.user.UserMapper">
  <select id="findById" resultType="com.example.user.User">
    SELECT id, name FROM app_user WHERE id = #{id}
  </select>

  <select id="findById" resultType="com.example.user.User">
    SELECT id, name FROM app_user WHERE id = #{userId}
  </select>
</mapper>
```

Tên tham số, kiểu kết quả hay nội dung SQL khác nhau không làm hai statement có định danh khác nhau. Cả hai đều đăng ký `com.example.user.UserMapper.findById`.

Nếu chúng phục vụ cùng một nghiệp vụ, giữ một khai báo chuẩn. Nếu chúng phục vụ hai nghiệp vụ khác nhau, đặt hai tên riêng và điều chỉnh method tương ứng, chẳng hạn `findById` và `findActiveById`.

Hai file XML khác nhau cũng có thể gây đúng lỗi này nếu chúng có cùng namespace và cùng id. Tên file và thư mục không phải một phần của khóa statement.

### 3.2. Khai báo SQL đồng thời bằng XML và annotation

Interface:

```java
package com.example.user;

import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;

public interface UserMapper {
    @Select("SELECT id, name FROM app_user WHERE id = #{id}")
    User findById(@Param("id") long id);
}
```

Nếu XML cũng có:

```xml
<mapper namespace="com.example.user.UserMapper">
  <select id="findById" resultType="com.example.user.User">
    SELECT id, name FROM app_user WHERE id = #{id}
  </select>
</mapper>
```

Cả hai nguồn đều muốn đăng ký cùng một statement. Chọn một nơi sở hữu SQL của `findById`:

- Giữ XML: bỏ annotation khai báo SQL trên method, giữ các annotation cần thiết cho tham số như `@Param`.
- Giữ annotation: bỏ statement SQL tương ứng trong XML.

Một mapper có thể dùng XML cho method này và annotation cho method khác. Điều cần tránh là hai nguồn cùng định nghĩa một định danh. Các annotation provider như `@SelectProvider`, `@InsertProvider` cũng tạo mapped statement và phải được xét khi tìm nguồn trùng.

### 3.3. Overload method không tạo định danh statement riêng

Ví dụ không phù hợp:

```java
public interface UserMapper {
    @Select("SELECT id, name FROM app_user WHERE id = #{id}")
    User find(@Param("id") long id);

    @Select("SELECT id, name FROM app_user WHERE email = #{email}")
    User find(@Param("email") String email);
}
```

Chữ ký Java khác nhau nhưng cả hai annotation đều đăng ký statement theo tên method `find`, không theo chữ ký đầy đủ. Kết quả là xung đột `com.example.user.UserMapper.find`.

Sửa thành các tên rõ nghĩa:

```java
public interface UserMapper {
    User findById(@Param("id") long id);
    User findByEmail(@Param("email") String email);
}
```

Nếu chỉ có một statement XML tên `find`, việc có nhiều method overload không nhất thiết tạo thêm đăng ký trùng. Tuy nhiên, chúng cùng hướng đến một id, dễ gây nhầm về kiểu tham số và hành vi. Không dùng overload để biểu diễn các câu SQL khác nhau.

### 3.4. Cùng tài nguyên được đưa vào nhiều đường nạp

Các tình huống cần kiểm tra:

- Một XML vừa được khai báo trong `<mappers>` của cấu hình MyBatis, vừa nằm trong tập `mapperLocations` của factory.
- Pattern tài nguyên quá rộng khiến ứng dụng và thư viện phụ thuộc cùng cung cấp bản sao mapper.
- Bản sao cũ còn trong đầu ra build hoặc trong gói triển khai.
- Hai module đóng gói hai XML khác nhau nhưng cùng namespace và id.
- Cấu hình thủ công tạo factory và cấu hình tự động chồng lấn, dẫn đến tập mapper không như dự kiến.

MyBatis có cơ chế ghi nhớ tài nguyên đã nạp, nên không phải mọi đường cấu hình lặp lại đều chắc chắn gây lỗi. Cần dựa vào định danh tài nguyên thực tế và thông tin trong ngoại lệ: hai bản sao hoặc hai tài nguyên được nhận diện khác nhau có thể đi vào cùng một `Configuration`.

Ví dụ cần xem xét kỹ:

```yaml
mybatis:
  mapper-locations: classpath*:**/*Mapper.xml
```

Pattern này có thể thu thập cả mapper từ các JAR phụ thuộc. Trong dự án có cấu trúc phù hợp, có thể thu hẹp về một thư mục được quản lý rõ:

```yaml
mybatis:
  mapper-locations: classpath*:/mybatis/user/*.xml
```

Pattern đúng phụ thuộc cách dự án đóng gói tài nguyên. Không đổi tùy tiện từ `classpath*:` sang `classpath:` chỉ để che mất một bản sao; cần xác định tài nguyên nào phải tồn tại và tài nguyên nào là ngoài ý muốn.

`@Mapper` và `@MapperScan` là cơ chế phát hiện, đăng ký mapper với Spring. Chúng không tự chứng minh có hai statement SQL trùng nhau. Khi thấy scan chồng lấn, hãy phân biệt lỗi tên bean, mapper gắn sai factory và lỗi trùng SQL trong MyBatis.

## 4. Các nguyên nhân trùng resultMap

### 4.1. Hai resultMap XML cùng id

Ví dụ sai:

```xml
<mapper namespace="com.example.user.UserMapper">
  <resultMap id="userResult" type="com.example.user.User">
    <id property="id" column="id"/>
    <result property="name" column="name"/>
  </resultMap>

  <resultMap id="userResult" type="com.example.user.User">
    <id property="id" column="user_id"/>
    <result property="name" column="user_name"/>
  </resultMap>
</mapper>
```

Hai cấu trúc cột khác nhau vẫn không thể dùng chung id trong cùng namespace. Có hai hướng sửa:

1. Chuẩn hóa bí danh cột trong SQL để tái sử dụng một result map.
2. Tạo hai result map có tên khác nhau khi cấu trúc kết quả thực sự khác nhau.

Ví dụ chuẩn hóa tên cột:

```sql
SELECT user_id AS id, user_name AS name
FROM archived_user
```

Khi đã trả về cùng hợp đồng cột `id`, `name`, SQL trên có thể dùng lại `userResult` ban đầu. Chỉ áp dụng khi ý nghĩa dữ liệu và kiểu thuộc tính tương thích.

### 4.2. Lặp lại @Results có cùng id

Khai báo `@Results(id = "userResult")` tạo một result map có tên để dùng lại. Không cần khai báo lại cấu trúc đó trên mỗi method.

Ví dụ sai:

```java
@Select("SELECT id, name FROM app_user WHERE id = #{id}")
@Results(id = "userResult", value = {
    @Result(id = true, property = "id", column = "id"),
    @Result(property = "name", column = "name")
})
User findById(@Param("id") long id);

@Select("SELECT id, name FROM app_user ORDER BY id")
@Results(id = "userResult", value = {
    @Result(id = true, property = "id", column = "id"),
    @Result(property = "name", column = "name")
})
List<User> findAll();
```

Sửa bằng cách khai báo một lần rồi tham chiếu:

```java
package com.example.user;

import java.util.List;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Result;
import org.apache.ibatis.annotations.ResultMap;
import org.apache.ibatis.annotations.Results;
import org.apache.ibatis.annotations.Select;

public interface UserMapper {
    @Select("SELECT id, name FROM app_user WHERE id = #{id}")
    @Results(id = "userResult", value = {
        @Result(id = true, property = "id", column = "id"),
        @Result(property = "name", column = "name")
    })
    User findById(@Param("id") long id);

    @Select("SELECT id, name FROM app_user ORDER BY id")
    @ResultMap("userResult")
    List<User> findAll();
}
```

Ở đây, `@Results` định nghĩa; `@ResultMap` tham chiếu. Nếu cần tham chiếu sang namespace khác, dùng tên đầy đủ của result map đó.

Một `<resultMap id="userResult">` trong XML và một `@Results(id = "userResult")` trong cùng namespace cũng có thể tranh cùng khóa. Chọn một nơi khai báo ánh xạ; ở nơi sử dụng, tham chiếu ánh xạ đó khi phù hợp với cấu hình thực tế.

### 4.3. Kế thừa ánh xạ phải dùng id mới

Có thể dùng `extends` để tái sử dụng cấu hình cơ sở, nhưng result map mở rộng vẫn cần định danh riêng:

```xml
<resultMap id="userBaseResult" type="com.example.user.User">
  <id property="id" column="id"/>
  <result property="name" column="name"/>
</resultMap>

<resultMap id="userDetailResult"
           type="com.example.user.UserDetail"
           extends="userBaseResult">
  <result property="email" column="email"/>
</resultMap>
```

Ví dụ giả định `UserDetail` có các thuộc tính tương thích `id`, `name`, `email`. Không dùng lại `id="userBaseResult"` để thể hiện “ghi đè” ánh xạ cơ sở. `extends` là cơ chế kết hợp cấu hình ánh xạ, không phải giấy phép đăng ký hai result map cùng khóa.

## 5. Tên rút gọn nhập nhằng khác với trùng khóa đầy đủ

Hai statement sau có thể cùng tồn tại:

```text
com.example.user.UserMapper.findById
com.example.order.OrderMapper.findById
```

Chúng khác namespace. Tuy nhiên, đoạn gọi bằng tên ngắn có thể nhập nhằng:

```java
sqlSession.selectOne("findById", id);
```

Sửa bằng tên đầy đủ:

```java
User user = sqlSession.selectOne(
    "com.example.user.UserMapper.findById", id
);
```

Với mapper interface, lời gọi `userMapper.findById(id)` thường là cách tự nhiên để MyBatis xác định namespace và method tương ứng.

Nguyên tắc tương tự áp dụng khi tham chiếu result map giữa các namespace:

```xml
<select id="findOwner"
        resultMap="com.example.user.UserMapper.userResult">
  SELECT id, name
  FROM app_user
  WHERE id = #{id}
</select>
```

Nếu lỗi nói tên ngắn nhập nhằng, việc thêm namespace có thể giải quyết. Nếu lỗi nói khóa đầy đủ đã tồn tại, thêm namespace vào chỗ gọi không loại bỏ hai khai báo trùng.

## 6. Trường hợp có chủ đích: databaseId

MyBatis hỗ trợ chọn statement theo loại cơ sở dữ liệu khi cấu hình `databaseIdProvider`. Vì vậy, không nên kết luận mọi lần lặp `id` trong XML đều là lỗi.

```xml
<select id="findRecent" databaseId="postgresql"
        resultType="com.example.user.User">
  SELECT id, name
  FROM app_user
  ORDER BY id DESC
  LIMIT 10
</select>

<select id="findRecent" databaseId="oracle"
        resultType="com.example.user.User">
  SELECT id, name
  FROM app_user
  ORDER BY id DESC
  FETCH FIRST 10 ROWS ONLY
</select>
```

Ví dụ giả định provider trả về đúng các giá trị `postgresql` hoặc `oracle`. MyBatis chọn khai báo phù hợp với `databaseId` hiện tại, không đăng ký mọi biến thể như những statement hoạt động đồng thời.

Cần kiểm tra ba điểm:

- `databaseIdProvider` có được cấu hình và có trả về đúng giá trị dự kiến không?
- Có hai khai báo cùng namespace, cùng id và cùng `databaseId` phù hợp không?
- Có khai báo không có `databaseId` đóng vai trò phương án chung không?

Khi tồn tại bản phù hợp với database hiện tại và bản không có `databaseId`, MyBatis ưu tiên bản dành cho database đó theo quy tắc lựa chọn của nó. Không tự xóa biến thể hợp lệ chỉ vì công cụ tìm kiếm phát hiện trùng chuỗi `id`. Cơ chế này áp dụng cho statement; không thêm thuộc tính `databaseId` vào `<resultMap>` để xử lý xung đột ánh xạ.

## 7. Quy trình chẩn đoán có thể lặp lại

### Bước 1: Ghi lại định danh và hai nguồn nghi vấn

Lấy từ nguyên nhân sâu nhất:

```text
Loại kho: Mapped Statements
Khóa: com.example.user.UserMapper.findById
Nguồn A: mapper trong ứng dụng
Nguồn B: mapper từ XML khác hoặc annotation
```

Nếu ngoại lệ chỉ hiện một tài nguyên, chưa được kết luận tài nguyên đó chứa cả hai khai báo. Nó có thể chỉ là nguồn đang đăng ký sau cùng.

### Bước 2: Tìm mọi nơi định nghĩa khóa

Tìm theo namespace, id và tên method. Với mapped statement, kiểm tra cả:

- Thẻ `select`, `insert`, `update`, `delete` trong XML.
- Annotation SQL và annotation provider trên mapper interface.
- Mapper kế thừa, method overload và cấu hình nhiều factory có liên quan.

Với result map, tìm `<resultMap id="...">`, `@Results(id = "...")` và các bản sao tài nguyên. `resultMap="..."` hay `@ResultMap` thường là nơi sử dụng, không phải nơi tạo định nghĩa mới.

### Bước 3: Kiểm tra đường nạp và bản đóng gói

Đối chiếu cấu hình XML `<mappers>`, `mapperLocations`, cấu hình Spring Boot và cấu hình Java tạo `SqlSessionFactory`. Sau đó kiểm tra tài nguyên trong đầu ra build hoặc gói triển khai để phát hiện bản cũ, JAR trùng hoặc mapper đến từ module ngoài dự kiến.

Việc mã nguồn chỉ còn một định nghĩa chưa chứng minh classpath lúc chạy chỉ có một bản. Sau khi sửa nguồn trùng, build sạch bằng công cụ của dự án và chạy lại để loại bỏ tài nguyên cũ.

### Bước 4: Chọn một chủ sở hữu cho mỗi định danh

Không chọn theo thứ tự file được nạp. Xác định cấu hình nào phản ánh hợp đồng nghiệp vụ đúng, rồi:

- Xóa khai báo lặp khi cả hai cùng một trách nhiệm.
- Đặt tên method và statement khác nhau khi trách nhiệm khác nhau.
- Dùng một result map chung khi hợp đồng kết quả giống nhau.
- Dùng result map riêng hoặc kế thừa ánh xạ khi hình dạng kết quả khác nhau.
- Thu hẹp tập tài nguyên nếu lỗi nằm ở phạm vi nạp.

Khi đổi namespace hoặc id, cập nhật cả nơi tham chiếu: mapper interface, lời gọi `SqlSession`, nested select, `resultMap`, `extends` và các kiểm thử liên quan. Đổi tên một đầu mà bỏ quên đầu kia thường biến lỗi trùng thành lỗi không tìm thấy khai báo.

### Bước 5: Xác minh hành vi sau khi khởi động

Khởi tạo thành công chỉ chứng minh không còn xung đột ngăn quá trình đó. Cần chạy một truy vấn đại diện để xác nhận statement còn lại chính là statement mong muốn và ánh xạ đúng dữ liệu.

Với trường hợp `UserMapper`, kiểm tra ít nhất:

1. Factory và mapper được tạo thành công.
2. `findById` trả đúng người dùng với id đã chuẩn bị.
3. `findAll` có thứ tự như SQL quy định và ánh xạ đủ thuộc tính.
4. Nếu có nhiều datasource, mỗi mapper dùng đúng factory và database.
5. Nếu dùng `databaseId`, mỗi cấu hình database được hỗ trợ chọn đúng biến thể.

Không sửa `StrictMap`, can thiệp reflection để ghi đè khóa hay dựa vào thứ tự nạp. Các cách đó che dấu nguồn xung đột và làm hành vi khó dự đoán hơn.

## 8. Ví dụ XML hoàn chỉnh sau khi sửa

Giả định lớp `com.example.user.User` có thuộc tính `Long id`, `String name`, constructor không tham số và getter/setter phù hợp.

Interface chỉ khai báo hợp đồng:

```java
package com.example.user;

import java.util.List;
import org.apache.ibatis.annotations.Param;

public interface UserMapper {
    User findById(@Param("id") long id);
    List<User> findAll();
}
```

Mapper XML giữ một ánh xạ và hai statement riêng biệt:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="com.example.user.UserMapper">

  <resultMap id="userResult" type="com.example.user.User">
    <id property="id" column="id"/>
    <result property="name" column="name"/>
  </resultMap>

  <select id="findById" resultMap="userResult">
    SELECT id, name
    FROM app_user
    WHERE id = #{id}
  </select>

  <select id="findAll" resultMap="userResult">
    SELECT id, name
    FROM app_user
    ORDER BY id
  </select>

</mapper>
```

Ba điểm cần giữ nhất quán:

- Namespace khớp tên đầy đủ của `UserMapper`.
- Mỗi tên method tương ứng một statement trong namespace đó.
- `userResult` được định nghĩa một lần và được nhiều statement tham chiếu.

Cấu trúc này giúp việc chủ động viết SQL của MyBatis đi cùng một hợp đồng ánh xạ rõ ràng. Nếu sau đó bổ sung giao dịch, cache, batch hoặc tích hợp Spring Boot, các cơ chế đó vẫn dựa trên định danh mapper nhất quán; chúng không giải quyết thay cho xung đột định nghĩa.

## 9. Tình huống thực tế: nâng cấp một thư viện dùng chung

Một dịch vụ khởi động bình thường trước khi nâng phiên bản thư viện truy cập dữ liệu. Sau nâng cấp, ứng dụng báo trùng `com.example.user.UserMapper.findById`.

Điều tra cho thấy:

1. Ứng dụng có `mybatis/user/UserMapper.xml`.
2. Phiên bản thư viện mới cũng đóng gói một mapper cùng namespace và id.
3. Pattern `classpath*:**/*Mapper.xml` thu thập cả hai.

Đổi id trong XML ứng dụng có thể làm hết lỗi đăng ký nhưng phá hợp đồng với method interface. Cách sửa đúng là xác định nơi sở hữu mapper: nếu ứng dụng sở hữu, loại tài nguyên thư viện ngoài phạm vi nạp hoặc sửa cách đóng gói; nếu thư viện sở hữu, bỏ bản sao trong ứng dụng và dùng hợp đồng của thư viện. Nếu hai mapper phục vụ trách nhiệm khác nhau, tách namespace và interface rõ ràng.

Sau khi sửa, kiểm tra cả bản đóng gói thực tế và truy vấn đại diện. Đó là bằng chứng rằng nguyên nhân đã được loại bỏ và ứng dụng đang chạy đúng SQL.

## 10. Tự kiểm tra

- Vì sao hai statement ở hai file khác tên vẫn có thể trùng?
- Vì sao `@Param` khác nhau không giúp phân biệt hai method overload cùng tên?
- Khi nào nên dùng `@ResultMap` thay cho khai báo lại `@Results`?
- Vì sao lỗi `findById is ambiguous` không giống lỗi khóa đầy đủ đã tồn tại?
- Khi có `databaseId`, điều gì phải kiểm tra trước khi xóa một statement cùng id?
- Vì sao việc khởi động thành công sau khi đổi pattern tài nguyên chưa đủ chứng minh truy vấn đúng?

Câu trả lời cốt lõi là MyBatis quản lý định nghĩa theo khóa, trong phạm vi một cấu hình. Hãy tìm đúng khóa, đúng nguồn đăng ký và đúng chủ sở hữu; sau đó xác minh bằng SQL cùng dữ liệu thực tế.