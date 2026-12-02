# Mapper proxy và liên kết phương thức với mapped statement

## 1. Mục tiêu và vị trí trong kiến trúc MyBatis

Trong ứng dụng Java sử dụng **MYBATIS**, một lời gọi như `userMapper.findById(10L)` trông giống lời gọi phương thức Java thông thường. Tuy nhiên, đối tượng nhận lời gọi thường là một proxy do MyBatis tạo ra, còn phần công việc truy cập dữ liệu được thực hiện thông qua một mapped statement đã đăng ký trong cấu hình.

Hiểu liên kết này giúp bạn chủ động viết SQL mà vẫn giữ được API Java rõ ràng, đồng thời biết cách MyBatis ánh xạ tham số và kết quả một cách nhất quán. Đây cũng là nền tảng để đọc đúng lỗi Mapper, hiểu SQL động, resultMap, TypeHandler, giao dịch, cache, batch và tích hợp Spring Boot ở các phần tiếp theo.

Sau bài học, bạn có thể:

- Giải thích vì sao Mapper interface không cần một lớp triển khai nghiệp vụ viết bằng tay.
- Xác định statement ID tương ứng với một phương thức Mapper.
- Phân biệt đăng ký Mapper interface với đăng ký mapped statement.
- Theo dõi tham số và kiểu trả về qua lớp proxy.
- Nhận biết giới hạn của overload, kế thừa, phương thức `default` và cấu hình XML/annotation.

Các tên lớp nội bộ trong bài mô tả cơ chế thường gặp của MyBatis 3. Chúng hữu ích khi đọc stack trace, nhưng ứng dụng nên dùng API công khai thay vì phụ thuộc trực tiếp vào các lớp triển khai này.

## 2. Bốn thành phần cần phân biệt

| Thành phần | Vai trò | Ví dụ |
| --- | --- | --- |
| Mapper interface | Khai báo API truy cập dữ liệu bằng Java | `UserMapper.findById(Long id)` |
| Mapper proxy | Nhận lời gọi interface và chuyển sang cơ chế thực thi của MyBatis | Đối tượng lấy từ `sqlSession.getMapper(UserMapper.class)` |
| Mapped statement | Mô tả một thao tác SQL đã được đăng ký | Statement có ID `example.persistence.UserMapper.findById` |
| SqlSession | Cung cấp thao tác thực thi và ngữ cảnh truy cập dữ liệu | `selectOne`, `selectList`, `update` |

Mapper proxy không chứa một bản sao kết quả truy vấn để trả về cho mọi lần gọi. Nó biết interface, có đường truy cập đến SqlSession và dùng thông tin phương thức để chọn cách thực thi.

Mapped statement cũng không chỉ là một chuỗi SQL. Một `MappedStatement` chứa hoặc tham chiếu các thông tin như:

- ID định danh trong `Configuration`.
- Loại lệnh, chẳng hạn SELECT, INSERT, UPDATE hoặc DELETE.
- `SqlSource` dùng để tạo SQL và mô tả tham số cho lần gọi cụ thể.
- Cấu hình ánh xạ kết quả.
- Một số thuộc tính liên quan đến timeout, cache, khóa sinh tự động và cách tạo JDBC statement.

Với SQL động, cấu trúc thực tế của câu SQL có thể thay đổi theo tham số dù mapped statement vẫn là cùng một đối tượng cấu hình.

## 3. Từ interface đến đối tượng có thể gọi được

### 3.1. Đăng ký interface

Trước khi lấy proxy, MyBatis phải biết Mapper interface. Trong cấu hình thuần MyBatis, có thể đăng ký theo lớp:

```xml
<mappers>
    <mapper class="example.persistence.UserMapper" />
</mappers>
```

Hoặc dùng API Java:

```java
configuration.addMapper(UserMapper.class);
```

Các ví dụ này minh họa lựa chọn cấu hình, không phải yêu cầu đăng ký cùng một interface nhiều lần. Trong ứng dụng Spring, Mapper thường được đăng ký bằng cơ chế quét và tạo bean của MyBatis-Spring.

Bên trong MyBatis, `MapperRegistry` quản lý các interface đã biết và factory tương ứng. Factory có thể tạo proxy cho interface với SqlSession được cung cấp.

### 3.2. Lấy proxy từ SqlSession

```java
try (SqlSession session = sqlSessionFactory.openSession()) {
    UserMapper mapper = session.getMapper(UserMapper.class);
    UserSummary user = mapper.findById(10L);
}
```

Đoạn mã giả định `sqlSessionFactory` đã được cấu hình, Mapper và các statement đã được nạp. Đây là ví dụ sử dụng MyBatis thuần; các lớp nghiệp vụ trong ứng dụng Spring thường nhận Mapper qua dependency injection.

MyBatis sử dụng cơ chế dynamic proxy của Java cho Mapper interface. Proxy thực hiện các interface cần thiết và chuyển lời gọi sang một invocation handler, thường là `MapperProxy`.

Việc lấy được proxy **không chứng minh rằng mọi phương thức của interface đều đã có SQL hợp lệ**. Một phương thức thiếu statement có thể chỉ gây lỗi khi được gọi.

### 3.3. Hai loại đăng ký không đồng nghĩa

Cần kiểm tra riêng hai điều kiện:

```text
Mapper interface đã được đăng ký?
    -> Có thể tạo/lấy proxy cho interface đó.

Mapped statement đã được đăng ký đúng ID?
    -> Có thể liên kết phương thức SQL với lệnh cần thực thi.
```

Một XML đã được nạp có thể cung cấp statement, nhưng điều đó không nên được hiểu là mọi interface đều tự động có proxy ở mọi cách cấu hình. Ngược lại, quét được interface không bảo đảm một file XML đặt sai vị trí đã được nạp.

Tùy cách đăng ký, MyBatis có thể tự tìm XML đồng vị trí theo quy ước tên và package của interface, hoặc ứng dụng nạp XML qua cấu hình tài nguyên. Trong Spring Boot, cách khai báo các tài nguyên Mapper cũng ảnh hưởng việc XML có mặt trong cấu hình cuối cùng hay không.

## 4. Quy tắc liên kết phương thức với statement ID

### 4.1. Namespace và tên phương thức

Quy ước phổ biến khi dùng Mapper interface là:

```text
statementId = tên đầy đủ của Mapper interface + "." + tên phương thức
```

Ví dụ:

```text
Interface: example.persistence.UserMapper
Method:    findById
ID:        example.persistence.UserMapper.findById
```

XML tương ứng:

```xml
<mapper namespace="example.persistence.UserMapper">
    <select id="findById" resultType="long">
        SELECT id FROM app_user WHERE id = #{id}
    </select>
</mapper>
```

Đoạn XML nhỏ này chỉ minh họa cách ghép ID; kiểu trả về Java tương ứng phải phù hợp với giá trị ID được đọc. Ví dụ đầy đủ sử dụng `UserSummary` sẽ được trình bày bên dưới.

Hai phần quan trọng là:

- `namespace` khớp tên đầy đủ của Mapper interface.
- `id` cục bộ khớp tên phương thức cần liên kết.

Tên file XML không trực tiếp tham gia chuỗi statement ID. Tuy nhiên, tên và vị trí file có thể quyết định việc XML được tìm thấy theo quy ước nạp tài nguyên.

### 4.2. Liên kết này không dựa vào tên bảng

MyBatis không suy ra rằng `findById` phải truy vấn bảng `user`, cũng không tự tạo WHERE từ tên phương thức như một số cơ chế repository khác.

Trong MyBatis lõi, SQL phải đến từ cấu hình đã đăng ký: XML, annotation, SQL provider hoặc một cơ chế bổ sung thích hợp. Tên phương thức xác định liên kết; SQL đã cấu hình xác định hành vi truy cập dữ liệu.

### 4.3. Kiểu tham số và kiểu trả về không tạo overload cho statement ID

Hai phương thức Java dưới đây hợp lệ về cú pháp interface, nhưng không phải cách định nghĩa hai statement độc lập trong một Mapper:

```java
UserSummary findById(Long id);
UserSummary findById(String externalId);
```

Cả hai tên phương thức đều hướng đến cùng phần ID `findById`. MyBatis không tự bổ sung `(Long)` hoặc `(String)` vào statement ID để chọn SQL theo chữ ký Java.

Hãy dùng tên biểu đạt mục đích khác nhau:

```java
UserSummary findById(Long id);
UserSummary findByExternalId(String externalId);
```

Đặt overload cho các thao tác SQL dễ dẫn đến việc dùng chung statement ngoài ý muốn hoặc xung đột khi đăng ký cấu hình. Không nên dựa vào khả năng Java phân biệt overload để suy ra rằng MyBatis cũng phân biệt được SQL tương ứng.

## 5. Luồng thực thi bên trong proxy

Đối với một phương thức truy cập dữ liệu thông thường, có thể hình dung luồng chính như sau:

```mermaid
sequenceDiagram
    participant App as Mã nghiệp vụ
    participant Proxy as Mapper proxy
    participant Method as MapperMethod
    participant Session as SqlSession
    participant Exec as Executor / JDBC
    App->>Proxy: findById(10L)
    Proxy->>Method: Lấy hoặc tạo thông tin thực thi
    Method->>Method: Xác định statement ID và tham số
    Method->>Session: selectOne(statementId, parameter)
    Session->>Exec: Thực thi theo mapped statement
    Exec-->>Session: Kết quả hoặc dữ liệu từ cache phù hợp
    Session-->>Method: Đối tượng đã ánh xạ
    Method-->>Proxy: Giá trị trả về
    Proxy-->>App: UserSummary hoặc null
```

### 5.1. Phân loại phương thức

Invocation handler cần phân biệt lời gọi SQL thông thường với những lời gọi khác, chẳng hạn phương thức của `Object` và phương thức `default` của interface.

Không phải mọi lần gọi vào proxy đều dẫn đến một câu SQL. Đặc biệt, phương thức `default` có thể chạy mã Java cục bộ, còn các lời gọi Mapper bên trong nó mới kích hoạt truy cập dữ liệu.

### 5.2. Chuẩn bị thông tin gọi

Đối với phương thức SQL thông thường, MyBatis sử dụng thông tin như `MapperMethod` để giữ:

- Lệnh cần thực thi và loại lệnh.
- Đặc điểm kiểu trả về.
- Vị trí các tham số đặc biệt như `RowBounds` hoặc `ResultHandler`.
- Cách chuyển danh sách đối số Java thành đối tượng tham số cho SqlSession.

Proxy có cơ chế tái sử dụng metadata hoặc invoker theo phương thức. Vì vậy, không nên hình dung rằng mỗi lần gọi đều đọc lại XML từ đĩa và xây dựng toàn bộ cấu hình.

Cache thông tin phương thức này khác với cache kết quả truy vấn. Tái sử dụng metadata không có nghĩa là lời gọi không truy cập cơ sở dữ liệu.

### 5.3. Chọn thao tác SqlSession

Thông tin lệnh và chữ ký phương thức giúp quyết định cách gọi SqlSession:

- SELECT trả một đối tượng thường đi qua `selectOne`.
- SELECT trả nhiều đối tượng thường đi qua `selectList` và các bước chuyển đổi thích hợp.
- SELECT dùng `Cursor` hoặc `ResultHandler` có đường xử lý riêng.
- INSERT, UPDATE và DELETE đi qua thao tác ghi tương ứng.

Tên phương thức không quyết định loại lệnh. Một phương thức tên `findSomething` nhưng liên kết với statement UPDATE vẫn được xử lý theo loại lệnh đã đăng ký; cách đặt tên như vậy gây hiểu nhầm và nên tránh.

### 5.4. Đi xuống tầng thực thi

Sau khi nhận statement ID, SqlSession làm việc với cấu hình và Executor. SQL động, tham số JDBC, TypeHandler và ánh xạ kết quả được xử lý ở những thành phần phù hợp trong pipeline đó.

Proxy không trực tiếp mở một `PreparedStatement` rồi tự gán từng tham số. Vai trò chính của nó là chuyển lời gọi Java sang thao tác MyBatis đã được định danh và cấu hình.

## 6. Ví dụ đầy đủ về liên kết XML

Ví dụ sau dùng bảng `app_user` có các cột `id`, `display_name`, `email`, `status`. Các đoạn mã thể hiện phần Mapper và mô hình kết quả; để chạy cần có nguồn dữ liệu, schema, JDBC driver, cấu hình MyBatis và dữ liệu thử phù hợp.

### 6.1. Đối tượng kết quả

```java
package example.persistence;

public class UserSummary {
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

### 6.2. Mapper interface

```java
package example.persistence;

import java.util.List;
import org.apache.ibatis.annotations.Param;

public interface UserMapper {
    UserSummary findById(@Param("id") Long id);

    List<UserSummary> findByStatus(@Param("status") String status);

    int updateEmail(
        @Param("id") Long id,
        @Param("email") String email
    );
}
```

### 6.3. Mapper XML

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="example.persistence.UserMapper">
    <resultMap id="userSummaryMap"
               type="example.persistence.UserSummary">
        <id property="id" column="id" />
        <result property="displayName" column="display_name" />
        <result property="email" column="email" />
    </resultMap>

    <select id="findById" resultMap="userSummaryMap">
        SELECT id, display_name, email
        FROM app_user
        WHERE id = #{id}
    </select>

    <select id="findByStatus" resultMap="userSummaryMap">
        SELECT id, display_name, email
        FROM app_user
        WHERE status = #{status}
        ORDER BY id
    </select>

    <update id="updateEmail">
        UPDATE app_user
        SET email = #{email}
        WHERE id = #{id}
    </update>
</mapper>
```

Bảng liên kết:

| Phương thức | Statement ID | Hướng xử lý chính |
| --- | --- | --- |
| `findById` | `example.persistence.UserMapper.findById` | SELECT một kết quả |
| `findByStatus` | `example.persistence.UserMapper.findByStatus` | SELECT danh sách |
| `updateEmail` | `example.persistence.UserMapper.updateEmail` | UPDATE, nhận số dòng ảnh hưởng theo chế độ thực thi |

`userSummaryMap` là ID của result map, không phải ID mà proxy dùng để chọn câu lệnh. Nó được statement tham chiếu nhằm xác định cách ánh xạ từng dòng kết quả.

Nếu `findById` trả nhiều hơn một dòng, kiểu trả về `UserSummary` không khiến MyBatis tự chọn dòng đầu tiên; đường xử lý một kết quả có thể phát sinh `TooManyResultsException`. Trong ví dụ, khóa duy nhất của cột `id` phải bảo đảm ý nghĩa tìm một người dùng.

## 7. Liên kết tham số: từ đối số Java đến `#{...}`

### 7.1. `@Param` đặt tên cho tham số SQL

Với phương thức:

```java
int updateEmail(
    @Param("id") Long id,
    @Param("email") String email
);
```

Lời gọi:

```java
mapper.updateEmail(10L, "new@example.com");
```

được chuyển thành một đối tượng tham số chứa các tên cần cho SQL. Vì vậy, `#{id}` và `#{email}` có thể tìm được giá trị tương ứng.

`@Param` không làm thay đổi statement ID. Nó chỉ tham gia việc đặt tên và phân giải giá trị tham số.

MyBatis cũng có thể cung cấp các tên dạng `param1`, `param2` trong trường hợp nhiều tham số. Tuy nhiên, nên dùng tên nghiệp vụ tường minh để SQL dễ hiểu và ít phụ thuộc thứ tự khai báo.

### 7.2. Không giả định tên biến Java luôn có sẵn

Việc dùng tên tham số thực từ chữ ký Java phụ thuộc cấu hình và metadata được giữ khi biên dịch, chẳng hạn tùy chọn `-parameters`.

Nếu không chủ động kiểm soát các điều kiện đó, cách viết nhiều tham số không có `@Param` rồi tham chiếu `#{email}` có thể gây lỗi không tìm thấy tham số.

Quy ước thực tế là dùng `@Param` với các tham số cần tên ổn định, nhất là khi có nhiều đối số.

### 7.3. Tham số đối tượng

Nếu dùng một đối tượng yêu cầu:

```java
int updateEmail(UpdateEmailCommand command);
```

SQL có thể tham chiếu các thuộc tính mà MyBatis đọc được từ đối tượng, ví dụ `#{id}` và `#{email}` nếu lớp đó cung cấp các thuộc tính tương ứng.

Nếu đổi chữ ký thành:

```java
int updateEmail(@Param("command") UpdateEmailCommand command);
```

đường dẫn tường minh sẽ là `#{command.id}` và `#{command.email}`. Hai cách không nên bị trộn lẫn khi đổi chữ ký phương thức.

### 7.4. Tham số đặc biệt không phải điều kiện nghiệp vụ thông thường

`RowBounds` và `ResultHandler` được nhận diện riêng trong quá trình phân tích phương thức. Chúng không đơn giản được đánh số và truyền như mọi giá trị lọc SQL.

Ngoài ra, `RowBounds` không mặc nhiên bảo đảm câu SQL được viết lại thành phân trang tại cơ sở dữ liệu. Cơ chế phân trang hiệu quả cần được đánh giá theo SQL và thành phần tích hợp thực tế.

Một lỗi cần phân biệt rõ:

```text
Không tìm thấy statement ID
    -> Lỗi liên kết phương thức với câu lệnh.

Đã tìm thấy statement nhưng không có tham số "email"
    -> Lỗi liên kết tên tham số với giá trị đầu vào.
```

Hai lỗi xuất hiện ở những bước khác nhau, nên không thể sửa bằng cùng một biện pháp.

## 8. Kiểu trả về điều khiển cách nhận kết quả

### 8.1. Một đối tượng hoặc giá trị đơn

```java
UserSummary findById(@Param("id") Long id);
```

Đường xử lý một kết quả thường có ba trường hợp:

- Không có dòng: trả `null` đối với kiểu tham chiếu thông thường.
- Có đúng một kết quả: trả đối tượng đã ánh xạ.
- Có nhiều kết quả: phát sinh lỗi do vượt quá kỳ vọng một kết quả.

Nếu phương thức SELECT khai báo kiểu nguyên thủy như `long`, nhưng truy vấn không có kết quả và đường xử lý tạo ra `null`, sẽ có lỗi vì không thể trả `null` cho kiểu nguyên thủy. Hãy chọn kiểu trả về phù hợp với khả năng không có dữ liệu.

### 8.2. Nhiều kết quả

```java
List<UserSummary> findByStatus(@Param("status") String status);
```

Phương thức này thể hiện kỳ vọng nhiều kết quả. Một SELECT không có dòng thường trả danh sách rỗng theo đường xử lý `selectList`.

Cần phân biệt danh sách với `Map`. Một `Map<String, Object>` có thể biểu diễn các cột của một dòng; cách trả map gom nhiều đối tượng theo một khóa là trường hợp riêng thường dùng `@MapKey`. Không nên chỉ nhìn thấy kiểu `Map` rồi kết luận rằng MyBatis tự gom nhiều dòng thành một bảng tra cứu theo ID.

### 8.3. Kết quả lệnh ghi

```java
int updateEmail(@Param("id") Long id,
                @Param("email") String email);
```

Trong chế độ thực thi ghi thông thường, `int` thường biểu diễn số dòng bị ảnh hưởng. MyBatis có thể chuyển đổi kết quả lệnh ghi sang một số kiểu được hỗ trợ như `int`, `long`, `boolean` hoặc bỏ kết quả với `void`.

Không nên khai báo phương thức INSERT trả về một thực thể và kỳ vọng proxy tự truy vấn lại đối tượng vừa thêm. Cơ chế lấy khóa sinh tự động thường gán khóa vào đối tượng tham số theo cấu hình; nó khác với giá trị trả về của phương thức ghi.

Với `ExecutorType.BATCH`, giá trị trả ngay từ từng lời gọi ghi không nên được diễn giải như số dòng thực tế đã được cơ sở dữ liệu xác nhận. Việc flush batch và kiểm tra kết quả có quy tắc riêng.

## 9. SQL bằng annotation và XML cùng dùng cơ chế định danh

Annotation có thể tạo mapped statement mà không cần khai báo SQL trong XML cho phương thức đó:

```java
package example.persistence;

import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;

public interface UserCountMapper {
    @Select("SELECT COUNT(*) FROM app_user WHERE status = #{status}")
    long countByStatus(@Param("status") String status);
}
```

Statement vẫn được định danh theo interface và tên phương thức:

```text
example.persistence.UserCountMapper.countByStatus
```

Khác biệt nằm ở nguồn khai báo SQL, không phải việc bỏ qua Mapper proxy.

Các annotation provider cũng dẫn đến statement được đăng ký theo cơ chế thích hợp; phương thức cung cấp SQL của provider không phải tên mà mã nghiệp vụ dùng thay cho statement ID của Mapper.

Trong một cấu hình, nên có một nguồn SQL rõ ràng cho mỗi statement ID. Nếu XML và annotation cùng khai báo SQL cho một phương thức, có thể phát sinh xung đột khi đăng ký. Không nên thiết kế với giả định rằng annotation luôn ghi đè XML hoặc XML luôn ghi đè annotation.

## 10. Kế thừa interface và phương thức `default`

### 10.1. Phương thức kế thừa

```java
public interface BaseUserMapper {
    UserSummary findById(@Param("id") Long id);
}

public interface UserMapper extends BaseUserMapper {
}
```

Trong cơ chế phân giải thông thường, MyBatis thử tìm statement theo Mapper interface đang được sử dụng. Với phương thức kế thừa, nó còn có thể tìm trong cây interface cha phù hợp với nơi khai báo phương thức.

Vì vậy, không nên khẳng định rằng statement ID trong mọi trường hợp chỉ dựa vào `method.getDeclaringClass()`, cũng không nên giả định rằng MyBatis quét mọi namespace bất kỳ cho đến khi gặp một tên trùng.

Để cấu hình dễ dự đoán:

- Xác định rõ statement nằm trong namespace của Mapper cụ thể hay interface cha.
- Không tạo nhiều định nghĩa cùng mục đích ở nhiều namespace nếu không có chủ đích rõ ràng.
- Kiểm tra trực tiếp lời gọi qua Mapper cụ thể khi thiết kế bộ Mapper kế thừa.
- Không kỳ vọng kiểu generic của Java tự tạo SQL CRUD cho từng bảng.

Ví dụ, một interface nền khai báo `findById` không đủ để MyBatis tự biết mỗi lớp con phải đọc bảng nào. Cần có mapped statement hoặc cơ chế sinh/đăng ký SQL bổ sung.

### 10.2. Phương thức `default` chạy mã Java

Một Mapper có thể có phương thức tiện ích:

```java
public interface UserMapper {
    UserSummary findById(@Param("id") Long id);

    default UserSummary requireById(Long id) {
        UserSummary user = findById(id);
        if (user == null) {
            throw new IllegalArgumentException("Không tìm thấy người dùng");
        }
        return user;
    }
}
```

Trong cơ chế hỗ trợ phương thức `default`, lời gọi `requireById` chạy phần thân Java của phương thức. Lời gọi `findById` bên trong vẫn đi qua cơ chế Mapper để thực thi statement tương ứng.

Bạn không cần tạo `<select id="requireById">` chỉ vì interface có phương thức đó. Tuy nhiên, không nên đưa các quy trình nghiệp vụ dài vào Mapper; tầng service thường là nơi thích hợp hơn để quản lý nghiệp vụ và ranh giới giao dịch.

## 11. Proxy không quyết định thay giao dịch, cache và tài nguyên

### 11.1. Vòng đời SqlSession

Trong MyBatis thuần, proxy được tạo từ một SqlSession làm việc với session đó. Không nên giữ proxy như một singleton dùng chung giữa các luồng khi nó gắn với `DefaultSqlSession` thông thường.

`SqlSessionFactory` thường được tái sử dụng, trong khi SqlSession thuần nên có phạm vi ngắn, được đóng đúng cách và không chia sẻ tùy tiện giữa các luồng.

Đóng session rồi tiếp tục gọi proxy gắn với nó là cách quản lý tài nguyên sai. Việc đối tượng proxy vẫn còn tham chiếu trong bộ nhớ không có nghĩa ngữ cảnh truy cập dữ liệu của nó còn sử dụng được.

### 11.2. Tích hợp Spring

Khi dùng MyBatis-Spring, Mapper bean thường làm việc thông qua `SqlSessionTemplate`, thành phần điều phối việc sử dụng SqlSession phù hợp với ngữ cảnh Spring.

Điều này giải thích vì sao Mapper bean có thể được inject vào service singleton mà không đồng nghĩa với việc ứng dụng đang chia sẻ một `DefaultSqlSession` cố định giữa mọi yêu cầu.

Tuy nhiên, sự tồn tại của proxy không tự tạo ra một giao dịch nghiệp vụ bao trùm nhiều lời gọi. Ranh giới giao dịch phải được cấu hình đúng, chẳng hạn tại service bằng cơ chế giao dịch của Spring và transaction manager phù hợp.

### 11.3. Cache và TypeHandler nằm ở những trách nhiệm khác

Cache metadata phương thức giúp proxy tái sử dụng thông tin gọi. Local cache và cache cấp hai liên quan đến kết quả truy vấn trong tầng thực thi. Chúng là các cơ chế khác nhau.

Tương tự, TypeHandler xử lý chuyển đổi giữa giá trị Java và JDBC ở đường tham số hoặc kết quả. TypeHandler không chọn statement thay cho quy tắc namespace và tên phương thức.

Giữ các ranh giới này rõ ràng sẽ giúp tránh sửa nhầm tầng khi gặp lỗi.

## 12. Chẩn đoán lỗi theo từng lớp liên kết

| Biểu hiện | Điều cần kiểm tra trước | Hướng xử lý |
| --- | --- | --- |
| Không lấy được Mapper từ registry | Interface đã được đăng ký chưa | Kiểm tra đăng ký Mapper hoặc quét Mapper |
| `Invalid bound statement (not found)` | Namespace, ID, tài nguyên XML và annotation đã nạp | So khớp statement ID đầy đủ với cấu hình thực tế |
| `Parameter '...' not found` | Tên `@Param`, đường dẫn thuộc tính, thay đổi chữ ký | Đồng bộ tên trong Java và SQL |
| Lỗi nhiều kết quả khi cần một kết quả | SQL và tính duy nhất của dữ liệu | Sửa điều kiện hoặc dùng kiểu trả về nhiều kết quả nếu nghiệp vụ yêu cầu |
| Lỗi trả `null` cho kiểu nguyên thủy | Khả năng truy vấn không trả dòng | Chọn kiểu tham chiếu hoặc SQL có kết quả phù hợp |
| Xung đột định nghĩa statement | XML/annotation bị khai báo trùng hoặc overload | Giữ định danh và nguồn SQL rõ ràng |
| Lỗi cú pháp SQL hoặc cột không tồn tại | Statement đã được liên kết nhưng SQL không hợp lệ | Kiểm tra SQL, schema và hệ quản trị mục tiêu |

Tên thông báo cụ thể có thể thay đổi theo đường thực thi và phiên bản, nhưng việc xác định tầng lỗi vẫn giữ nguyên giá trị.

### Quy trình điều tra một lỗi thiếu statement

Giả sử lỗi nêu tên:

```text
example.persistence.UserMapper.findById
```

Hãy lần lượt xác định:

1. Mapper thực tế có đúng package và interface đó không?
2. XML có `namespace="example.persistence.UserMapper"` không?
3. Có `<select id="findById">` hoặc khai báo SQL tương ứng không?
4. XML có thực sự được đóng gói và nạp vào SqlSessionFactory đang dùng không?
5. Nếu có nhiều nguồn dữ liệu, Mapper có được liên kết với đúng factory không?
6. Nếu phương thức được kế thừa, statement được đặt ở namespace nào?

Không nên bắt đầu bằng cách thay TypeHandler hoặc đổi `resultMap`; những cấu hình đó không khắc phục việc không tìm thấy statement ID.

## 13. Kiểm chứng liên kết trong dự án thực tế

Khi cần kiểm thử cơ chế này trong dự án, nên ưu tiên hành vi có ý nghĩa thay vì chỉ kiểm tra lớp proxy có tên gì.

Một lớp kiểm thử tích hợp có thể xác nhận:

- Lấy được Mapper qua đúng cách cấu hình mà ứng dụng sử dụng.
- Một SELECT thật chạy được và ánh xạ đúng cột.
- Hai đối số có giá trị khác nhau đi vào đúng điều kiện SQL, giúp phát hiện lỗi đặt tên tham số.
- Trường hợp không có dữ liệu phù hợp với kiểu trả về đã chọn.
- UPDATE tác động đúng đối tượng và rollback theo ranh giới giao dịch dự kiến.
- Một phương thức kế thừa hoặc `default` quan trọng hoạt động theo thiết kế.

Chỉ tạo mock cho `UserMapper` giúp kiểm thử logic service nhưng không chứng minh XML đã được nạp, ID đã khớp hoặc SQL hợp lệ. Ngược lại, chỉ kiểm tra statement tồn tại trong `Configuration` cũng chưa chứng minh mapping và câu SQL chạy đúng trên cơ sở dữ liệu.

Các kiểm chứng này là hướng dẫn áp dụng trong dự án; những đoạn mã của bài học cần được đặt vào môi trường có cấu hình và schema phù hợp trước khi thực thi.

## 14. Những ngộ nhận thường gặp

**“Interface có phương thức thì MyBatis tự sinh SQL.”** Interface tạo API Java; SQL vẫn cần nguồn khai báo hoặc cơ chế sinh SQL bổ sung.

**“Tên file XML chính là namespace.”** Namespace được khai báo trong XML. Tên và vị trí file có vai trò tìm tài nguyên nhưng không thay nội dung namespace.

**“Chữ ký Java overload sẽ chọn đúng SQL.”** Statement ID không bao gồm danh sách kiểu tham số. Hãy dùng tên phương thức khác nhau cho các thao tác SQL khác nhau.

**“Proxy có cache nên không cần lo truy vấn lặp.”** Cache metadata phương thức không phải cache dữ liệu. Số câu SQL còn phụ thuộc đường thực thi và cấu hình cache truy vấn.

**“Mapper bean là singleton nên mọi người cùng dùng một session thuần.”** Trong tích hợp Spring chuẩn, lớp điều phối SqlSession là yếu tố quyết định cách lấy session theo ngữ cảnh; không nên suy ra vòng đời session chỉ từ phạm vi bean.

**“Đổi tên phương thức Java là một refactor hoàn toàn cục bộ.”** Nếu tên phương thức là một phần statement ID, phải cập nhật khai báo SQL tương ứng và các tham chiếu có liên quan.

## 15. Tự kiểm tra

1. Với interface `com.acme.user.UserMapper` và phương thức `findEnabled`, statement ID thông thường là gì?
2. Vì sao việc lấy được `UserMapper` từ SqlSession chưa đủ chứng minh `findEnabled` sẽ chạy thành công?
3. `@Param("userId")` thay đổi statement ID hay thay đổi cách tìm giá trị tham số?
4. Vì sao hai overload `find(Long id)` và `find(String code)` không nên được dùng để định nghĩa hai SQL khác nhau?
5. Khi phương thức `default` gọi một phương thức SELECT của Mapper, cần statement cho những lời gọi nào?
6. Nếu lỗi là không tìm thấy statement, đổi kiểu thuộc tính trong DTO có giải quyết được không?

**Gợi ý trả lời:**

1. `com.acme.user.UserMapper.findEnabled`.
2. Việc đăng ký interface và việc đăng ký đúng mapped statement là hai điều kiện riêng; lỗi cũng có thể nằm ở tham số, SQL hoặc mapping khi thực thi.
3. Thay đổi cách phân giải giá trị, chẳng hạn cho biểu thức `#{userId}`; không đổi ID của statement.
4. Statement ID dựa trên namespace và tên phương thức, không phân biệt danh sách kiểu tham số của overload.
5. Phương thức `default` chạy thân Java; phương thức SQL được gọi từ đó cần statement tương ứng.
6. Không. Cần kiểm tra định danh và việc nạp statement trước khi điều tra ánh xạ kết quả.

Khi đọc một lời gọi Mapper, hãy theo dõi ba câu hỏi: **phương thức này liên kết với statement nào, đối số được đặt tên ra sao, và kiểu trả về yêu cầu cách lấy kết quả nào?** Trả lời được ba câu đó sẽ giúp bạn đi từ interface Java đến SQL thực thi mà không nhầm vai trò của proxy, SqlSession và các thành phần ánh xạ.