# Tránh khai báo trùng statement giữa XML và annotation

MyBatis cho phép dùng XML và annotation trong cùng một ứng dụng, thậm chí trong cùng một Mapper. Điều cần kiểm soát là mỗi mapped statement có một định danh duy nhất trong `Configuration` đang sử dụng. Một phương thức không nên đồng thời nhận hai định nghĩa SQL có cùng định danh từ XML và annotation.

Đây không chỉ là việc tránh lặp mã. Khi hai nguồn cùng đăng ký một statement, ứng dụng có thể thất bại lúc xây dựng `SqlSessionFactory` hoặc lúc khởi tạo phần cấu hình liên quan. Cách xử lý là xác định nguồn sở hữu statement và loại bỏ định nghĩa còn lại, đồng thời giữ đúng tham số, mapping và tùy chọn thực thi.

## 1. Hiểu định danh thực sự của một statement

Với Mapper interface:

```java
package com.example.users;

public interface UserMapper {
    User findById(Long id);
}
```

Định danh dùng để bind phương thức thông thường là:

```text
com.example.users.UserMapper.findById
```

Phía XML tạo cùng định danh bằng:

```xml
<mapper namespace="com.example.users.UserMapper">
    <select id="findById" resultType="com.example.users.User">
        SELECT id, email, status
        FROM app_user
        WHERE id = #{id}
    </select>
</mapper>
```

Có thể ghi nhớ:

```text
XML        : namespace + "." + id
Annotation : tên đầy đủ Mapper interface + "." + tên phương thức
```

Tên file XML không nằm trong định danh statement. Hai file có tên khác nhau vẫn có thể đăng ký cùng một định danh nếu chúng khai báo cùng namespace và `id`.

Kiểu tham số, số lượng tham số và kiểu trả về cũng không phải phần phân biệt của ID statement annotation. Cơ chế này được thể hiện trong [MapperAnnotationBuilder của MyBatis](https://mybatis.org/mybatis-3/xref/org/apache/ibatis/builder/annotation/MapperAnnotationBuilder.html). Với XML, `id` được yêu cầu duy nhất trong namespace theo [tài liệu Mapper XML](https://mybatis.org/mybatis-3/sqlmap-xml.html#select).

Phạm vi duy nhất là một `Configuration`. Hai `SqlSessionFactory` có cấu hình độc lập có thể chứa cùng ID cho hai datasource khác nhau; khi đó phải kiểm soát việc Mapper nào được gắn với factory nào. Điều này khác với hai định nghĩa cạnh tranh trong cùng một cấu hình.

## 2. Ví dụ gây xung đột giữa XML và annotation

Giả sử `User` là JavaBean có các thuộc tính `id`, `email`, `status` và getter/setter tương ứng. Mapper có SQL annotation:

```java
package com.example.users;

import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;

public interface UserMapper {
    @Select({
        "SELECT id, email, status",
        "FROM app_user",
        "WHERE id = #{id}"
    })
    User findById(@Param("id") Long id);
}
```

Nhưng XML vẫn giữ định nghĩa cũ:

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
        "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="com.example.users.UserMapper">
    <select id="findById" resultType="com.example.users.User">
        SELECT id, email, status
        FROM app_user
        WHERE id = #{id}
    </select>
</mapper>
```

Cả hai cùng muốn đăng ký:

```text
com.example.users.UserMapper.findById
```

Việc hai câu SQL giống hệt nhau không làm chúng trở thành một khai báo hợp lệ. Tương tự, đổi câu SQL annotation thành một điều kiện khác cũng không tạo statement mới nếu tên phương thức không đổi.

Thông báo lỗi có thể chứa phần như sau, bên trong một chuỗi exception dài hơn:

```text
Mapped Statements collection already contains key
com.example.users.UserMapper.findById
```

Tùy phiên bản và ngữ cảnh tải tài nguyên, thông báo còn chỉ ra hai resource liên quan. MyBatis dùng bộ đăng ký kiểm tra trùng key; xem [Configuration.StrictMap](https://mybatis.org/mybatis-3/xref/org/apache/ibatis/session/Configuration.html).

Không nên trông chờ XML “ưu tiên hơn” annotation hoặc nguồn nạp sau “ghi đè” nguồn nạp trước. Trùng định nghĩa SQL thông thường không phải một cơ chế override được thiết kế để ứng dụng lựa chọn truy vấn theo thứ tự classpath.

## 3. Cách sửa thứ nhất: XML sở hữu statement

Nếu truy vấn được giữ trong XML, phương thức chỉ khai báo hợp đồng Java và tên tham số:

```java
package com.example.users;

import org.apache.ibatis.annotations.Param;

public interface UserMapper {
    User findById(@Param("id") Long id);
}
```

Giữ `<select id="findById">` trong XML, bỏ `@Select` khỏi phương thức.

`@Param` vẫn hữu ích và không đăng ký SQL statement. Nó đặt tên đối số để XML truy cập qua `#{id}`. Vì vậy, việc một Mapper XML có annotation `@Param`, `@Mapper` hoặc annotation của Spring không tự tạo ra xung đột statement.

Khi XML sở hữu statement, các tùy chọn thực thi nên được khai báo tại statement XML tương ứng:

```xml
<select id="findById"
        resultType="com.example.users.User"
        timeout="5"
        useCache="false">
    SELECT id, email, status
    FROM app_user
    WHERE id = #{id}
</select>
```

Không giữ `@Options(timeout = 5)` trên phương thức không có SQL annotation rồi kỳ vọng nó tự bổ sung thuộc tính cho `<select>`. Cấu hình statement XML và annotation không được trộn từng thuộc tính theo cách đó.

Quy tắc tương tự áp dụng khi chuyển các cấu hình như generated keys, `selectKey`, result mapping hoặc fetch options. Cần đặt chúng ở nơi thực sự tạo statement, thay vì để lại annotation rời rạc tạo cảm giác đã được áp dụng.

## 4. Cách sửa thứ hai: annotation sở hữu statement

Nếu truy vấn đơn giản và muốn đặt SQL ngay cạnh phương thức, giữ `@Select` và xóa đúng phần tử XML tạo statement đó:

```java
package com.example.users;

import org.apache.ibatis.annotations.Options;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;

public interface UserMapper {
    @Select({
        "SELECT id, email, status",
        "FROM app_user",
        "WHERE id = #{id}"
    })
    @Options(timeout = 5, useCache = false)
    User findById(@Param("id") Long id);
}
```

Đối với cùng phương thức, không còn `<select id="findById">` trong XML của namespace đó.

Không cần xóa toàn bộ file XML nếu file vẫn chứa statement khác, result map hoặc cấu hình được sử dụng. Mục tiêu là loại bỏ định nghĩa trùng của statement cụ thể, không phải ép cả dự án chỉ dùng một định dạng.

Nếu sau khi bỏ statement XML mà truy vấn annotation không chạy, hãy kiểm tra việc đăng ký Mapper, classpath và quá trình khởi tạo cấu hình. Đừng khôi phục hai bản SQL cùng ID chỉ để làm mất lỗi khác.

## 5. Trộn XML và annotation hợp lệ trong một Mapper

Một Mapper có thể phân chia theo phương thức:

```java
package com.example.users;

import java.util.List;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;

public interface UserMapper {
    @Select({
        "SELECT id, email, status",
        "FROM app_user",
        "WHERE id = #{id}"
    })
    User findById(@Param("id") Long id);

    List<User> search(@Param("status") String status,
                      @Param("emailPattern") String emailPattern);
}
```

XML chỉ định nghĩa `search`:

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
        "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="com.example.users.UserMapper">
    <select id="search" resultType="com.example.users.User">
        SELECT id, email, status
        FROM app_user
        <where>
            <if test="status != null">
                status = #{status}
            </if>
            <if test="emailPattern != null">
                AND email LIKE #{emailPattern}
            </if>
        </where>
        ORDER BY id
    </select>
</mapper>
```

Hai statement có ID khác nhau:

```text
com.example.users.UserMapper.findById  -> annotation
com.example.users.UserMapper.search    -> XML
```

Đây là cách kết hợp rõ trách nhiệm. Truy vấn đơn giản đặt cạnh phương thức; truy vấn có nhiều nhánh động đặt trong XML nếu nhóm thấy dễ duy trì hơn. Mỗi phương thức vẫn chỉ có một nguồn SQL.

Tương tự, SQL do `@SelectProvider`, `@InsertProvider`, `@UpdateProvider` hoặc `@DeleteProvider` sinh ra cũng đăng ký statement theo phương thức. Provider không phải một lối thoát để có thêm một bản XML cùng ID.

## 6. Dùng SQL annotation với resultMap XML không phải khai báo trùng

Tách nguồn SQL và nguồn mô tả kết quả là một cách kết hợp khác. Ví dụ XML chỉ chứa result map:

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
        "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="com.example.users.UserMapper">
    <resultMap id="userMap" type="com.example.users.User"
               autoMapping="false">
        <id column="user_id" property="id"/>
        <result column="email_address" property="email"/>
        <result column="account_status" property="status"/>
    </resultMap>
</mapper>
```

Annotation tạo SQL và tham chiếu mapping đó:

```java
@Select({
    "SELECT id AS user_id,",
    "       email AS email_address,",
    "       status AS account_status",
    "FROM app_user",
    "WHERE id = #{id}"
})
@ResultMap("com.example.users.UserMapper.userMap")
User findById(@Param("id") Long id);
```

Ở đây có hai loại đối tượng cấu hình:

```text
Mapped statement: com.example.users.UserMapper.findById
Result map      : com.example.users.UserMapper.userMap
```

Result map không phải một truy vấn thứ hai. Cách tái sử dụng result map XML qua `@ResultMap` được mô tả trong [tài liệu Mapper Annotations](https://mybatis.org/mybatis-3/java-api.html#mapper-annotations).

Điều kiện để cách này hoạt động là XML chứa mapping phải được tải vào đúng `Configuration`. Nếu file đặt cùng đường dẫn package với Mapper interface, MyBatis có cơ chế tìm XML tương ứng; nếu dùng vị trí tài nguyên khác, cần cấu hình việc nạp XML phù hợp.

Không đồng thời khai báo `<resultMap id="userMap">` và `@Results(id="userMap", ...)` trong cùng namespace với kỳ vọng hợp nhất. Result map có bộ đăng ký riêng và cũng cần một định nghĩa rõ ràng cho cùng ID.

Các fragment `<sql>` cùng `<include>` là cơ chế của XML mapper. Không mặc định rằng mọi cấu trúc XML có thể được chép vào chuỗi `@Select` để dùng lại nguyên vẹn. Tái sử dụng kết quả bằng `@ResultMap` và tái sử dụng fragment SQL là hai cơ chế khác nhau.

## 7. Vì sao đổi tên file hoặc overload phương thức không giải quyết được?

### 7.1. Đổi tên XML không đổi namespace

Hai tài nguyên sau vẫn xung đột nếu đều khai báo namespace `com.example.users.UserMapper` và statement `findById`:

```text
mappers/UserMapper.xml
legacy/UserMapper-old.xml
```

Tên `-old` không khiến file tự bị bỏ qua nếu cấu hình `mapper-locations` vẫn quét tới nó. Một bản sao dự phòng nằm trong classpath có thể trở thành một nguồn định nghĩa thật.

Đổi namespace tùy ý cũng không phải cách sửa mặc định. Mapper proxy tìm statement theo interface; namespace khác có thể khiến truy vấn không còn bind với phương thức mong muốn. Nếu thật sự cần một Mapper khác, hãy tạo ranh giới interface và ID rõ ràng theo chức năng của nó.

### 7.2. Java overload không tạo hai ID statement khác nhau

Ví dụ sau có hai phương thức Java khác chữ ký:

```java
User find(Long id);
User find(String email);
```

Nhưng tên statement thông thường vẫn là:

```text
com.example.users.UserMapper.find
```

Nếu gắn SQL annotation cho cả hai overload, chúng có thể cùng đăng ký ID đó và gây lỗi. Nếu chỉ có một statement XML tên `find`, hai lời gọi cũng không tự được phân phối đến hai câu SQL theo kiểu tham số Java.

Hãy đặt tên phân biệt:

```java
User findById(@Param("id") Long id);
User findByEmail(@Param("email") String email);
```

Tên phương thức rõ còn giúp người đọc biết ý định truy vấn và giảm nhầm lẫn khi refactor.

### 7.3. Cùng tên ngắn ở hai namespace vẫn có thể hợp lệ

Hai ID đầy đủ sau không trùng:

```text
com.example.users.UserMapper.findById
com.example.audit.AuditUserMapper.findById
```

Tuy nhiên, một lời gọi trực tiếp bằng tên ngắn `findById` có thể bị báo mơ hồ khi cấu hình có nhiều namespace cùng dùng tên đó. Với `SqlSession.selectOne(...)` hoặc tham chiếu xuyên Mapper, hãy dùng ID đầy đủ.

Lỗi “already contains key” và lỗi “is ambiguous” không phải cùng một tình huống: một bên là trùng định danh đầy đủ; bên kia có thể chỉ là thiếu namespace khi tra cứu.

## 8. Phân biệt trùng định nghĩa với việc tài nguyên được phát hiện nhiều lần

Trong quá trình tải cấu hình, MyBatis có cơ chế ghi nhận resource đã nạp để tránh parse lặp lại trong các đường tải được nhận diện. Ví dụ Mapper annotation có thể tìm XML cùng package, còn MyBatis-Spring có thể được cung cấp XML qua cấu hình tài nguyên.

Vì vậy, không nên kết luận rằng cứ thấy hai cơ chế có khả năng tìm cùng file là chắc chắn có hai statement được đăng ký. Cần quan sát resource thực tế và ID trong lỗi. Cơ chế ghi nhận resource được thể hiện trong [MapperAnnotationBuilder](https://mybatis.org/mybatis-3/xref/org/apache/ibatis/builder/annotation/MapperAnnotationBuilder.html) và [XMLMapperBuilder](https://mybatis.org/mybatis-3/xref/org/apache/ibatis/builder/xml/XMLMapperBuilder.html).

Mặt khác, hai file XML khác nhau cùng khai báo một ID vẫn là hai định nghĩa cạnh tranh dù câu SQL giống nhau. Những nguồn cần kiểm tra khi lỗi xuất hiện sau khi di chuyển tài nguyên:

- File gốc và bản sao legacy đều nằm trong phạm vi quét.
- Hai module hoặc hai JAR mang cùng namespace và cùng statement.
- Tài nguyên cũ còn trong thư mục đầu ra hoặc artifact đóng gói.
- Cấu hình nạp một bản XML ngoài dự kiến cùng với SQL annotation mới.

Trong Spring Boot, lỗi trùng Spring bean của Mapper là một lớp vấn đề khác với lỗi trùng mapped statement trong MyBatis. Cấu hình cho phép ghi đè bean hoặc thêm `@Primary` không phải cách giải quyết hai định nghĩa SQL cùng ID.

## 9. Ngoại lệ có chủ đích: biến thể databaseId

MyBatis có cơ chế chọn statement theo `databaseId`, chẳng hạn một định nghĩa chung và một định nghĩa riêng cho database cụ thể. Sau quá trình chọn biến thể, cấu hình cần có statement hiệu lực phù hợp cho ID đó.

Đây là tính năng có chủ đích, không phải bằng chứng rằng mọi khai báo XML và annotation trùng ID đều có thể sống chung. Không thêm `databaseId` tùy ý chỉ để né xung đột trong lúc di chuyển SQL. Cần có cấu hình database ID, chiến lược biến thể và kiểm chứng trên từng database đích.

Đối với ứng dụng chỉ dùng một biến thể SQL, nguyên tắc dễ duy trì nhất vẫn là một nguồn tạo statement cho mỗi phương thức. Những biến thể có chủ đích nên được thể hiện nhất quán ở nguồn sở hữu đó.

## 10. Quy trình di chuyển một statement giữa hai cách khai báo

Một lần di chuyển an toàn cần giữ đầy đủ hành vi, không chỉ chuyển chuỗi SQL.

### Bước 1: Xác định ID và nguồn đang hoạt động

Ghi nhận tên đầy đủ của Mapper, tên phương thức và statement XML tương ứng. Xem thêm các nơi tham chiếu ID, như nested select hoặc lời gọi `SqlSession` trực tiếp.

Có thể dùng tìm kiếm trong một dự án Java điển hình:

```powershell
rg -n 'namespace="com\.example\.users\.UserMapper"|id="findById"' src/main/resources
rg -n 'findById|@Select|@SelectProvider' src/main/java
```

Tìm thấy `id="findById"` ở namespace khác chưa đủ kết luận trùng; phải ghép cả namespace và ID. Cũng cần kiểm tra tài nguyên được đóng gói và cấu hình nạp thật, vì tìm kiếm mã nguồn không thấy mọi dependency JAR.

### Bước 2: Chuyển cả hợp đồng thực thi

| Nội dung | Điều cần giữ khi di chuyển |
|---|---|
| Tham số | Tên `@Param`, tiền tố đối tượng, kiểu bind và null |
| Kết quả | `resultMap`, constructor mapping, alias cột, collection |
| Khóa sinh | `useGeneratedKeys`, `keyProperty`, `keyColumn`, `selectKey` |
| Hiệu năng | `timeout`, `fetchSize`, chiến lược quan hệ nếu có |
| Cache | `useCache`, `flushCache`, namespace cache liên quan |
| SQL động | Điều kiện, cách xử lý danh sách rỗng, giá trị null |
| Database | Biến thể SQL, database ID và tính năng đặc thù |

### Bước 3: Bỏ nguồn SQL cũ trong cùng thay đổi

Nếu chuyển XML sang annotation, bỏ đúng `<select>`, `<insert>`, `<update>` hoặc `<delete>` cũ. Nếu chuyển chiều ngược lại, bỏ annotation tạo SQL hoặc provider tương ứng.

Giữ lại `@Param` nếu XML cần tên đó. Kiểm tra các annotation chỉ phục vụ statement annotation cũ và chuyển cấu hình cần thiết sang XML. Không để một nửa cấu hình ở mỗi phía với kỳ vọng tự hợp nhất.

### Bước 4: Xây dựng cấu hình và chạy ca sử dụng thật

Xác nhận không có duplicate, mapping đã được tải và lời gọi trả dữ liệu đúng. Nếu vừa di chuyển resource, dùng quá trình build sạch phù hợp của dự án để artifact kiểm chứng không chứa bản cũ ngoài dự kiến.

### Bước 5: Kiểm tra các tham chiếu và kết quả ghi

Với truy vấn đọc, xác nhận cột, null và quan hệ vẫn đúng. Với truy vấn ghi, xác nhận số dòng tác động, khóa sinh, điều kiện bảo vệ và ranh giới giao dịch. Việc ứng dụng khởi động được chỉ chứng minh một phần của hợp đồng.

## 11. Kiểm chứng ở mức Configuration và mức tích hợp

Một kiểm tra khởi tạo cấu hình tối giản có thể phát hiện nhiều lỗi annotation/XML cùng được tải:

```java
import static org.junit.jupiter.api.Assertions.assertDoesNotThrow;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.apache.ibatis.session.Configuration;
import org.junit.jupiter.api.Test;

class UserMapperConfigurationTest {
    @Test
    void registersExpectedStatement() {
        Configuration configuration = new Configuration();

        assertDoesNotThrow(() -> configuration.addMapper(UserMapper.class));
        assertTrue(configuration.hasStatement(
                "com.example.users.UserMapper.findById"));
    }
}
```

Ví dụ giả định XML cần thiết nằm đúng classpath mà `addMapper` có thể tìm được. Nếu ứng dụng nạp XML bằng cấu hình Spring Boot riêng, kiểm tra này không thay thế việc khởi tạo đúng cấu hình ứng dụng; cần một kiểm thử tích hợp dùng chính các vị trí tài nguyên đó.

Khi cấu hình đã xây dựng thành công, có thể xem resource gắn với statement để hỗ trợ chẩn đoán:

```java
String statementId = "com.example.users.UserMapper.findById";
String resource = sqlSessionFactory.getConfiguration()
        .getMappedStatement(statementId)
        .getResource();
```

Thông tin này giúp xác nhận nguồn đăng ký đang được sử dụng. Nó không chứng minh SQL đúng nghiệp vụ và cũng không giúp bỏ qua lỗi duplicate xảy ra trước khi factory được tạo thành công.

Một bộ kiểm chứng phù hợp nên bao gồm khởi tạo Mapper với tài nguyên thực tế, gọi các phương thức đã di chuyển, kiểm tra dữ liệu trả về hoặc thay đổi dữ liệu. Mock Mapper không chạy bước đăng ký statement nên không phát hiện được loại xung đột này.

| Thông báo hoặc triệu chứng | Hướng kiểm tra |
|---|---|
| `Mapped Statements ... already contains key` | Hai nguồn tạo cùng statement ID |
| `Result Maps ... already contains key` | Hai nguồn tạo cùng result map ID |
| `Invalid bound statement (not found)` | Không có statement cho Mapper/method hoặc XML chưa được tải |
| `... is ambiguous` | Tên ngắn thiếu namespace khi có nhiều tên trùng |
| Trùng bean Mapper trong Spring | Cấu hình đăng ký/quét bean, phân biệt với bộ statement MyBatis |
| Khởi động được nhưng hành vi thay đổi | Tham số, mapping, SQL và tùy chọn chưa được chuyển đầy đủ |

Một Mapper có thể kết hợp XML và annotation rất hiệu quả khi ranh giới sở hữu rõ ràng. Hãy xác định statement bằng ID đầy đủ, giữ một nguồn SQL cho mỗi phương thức và tái sử dụng result map bằng tham chiếu thay vì sao chép định nghĩa. Cách này giúp việc chủ động viết SQL trong MyBatis vẫn nhất quán khi ứng dụng thay đổi hoặc dần chuyển giữa hai cách khai báo.