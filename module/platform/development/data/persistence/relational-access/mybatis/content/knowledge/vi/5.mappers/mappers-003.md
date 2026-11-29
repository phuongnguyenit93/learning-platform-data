# Liên kết statement id với tên phương thức

## 1. Mục tiêu của bài học

Trong chương **Mapper** của module **MYBATIS**, một phương thức Java cần liên kết được với đúng câu lệnh SQL đã đăng ký. Quy tắc định danh là phần nối giữa hai phía: interface diễn đạt API truy cập dữ liệu, còn mapped statement mô tả SQL và cách xử lý tham số, kết quả.

Ví dụ, lời gọi `mapper.findById(10L)` không khiến MyBatis tự suy ra câu SELECT từ tên phương thức. MyBatis tìm một statement theo quy tắc định danh, rồi thực thi SQL được khai báo cho statement đó.

Hiểu quy tắc này giúp bạn giữ quyền chủ động viết SQL mà vẫn tổ chức Mapper nhất quán. Nó cũng giúp phân biệt lỗi liên kết với lỗi resultMap, SQL động, TypeHandler, giao dịch, cache hoặc batch trong các phần khác của module.

Sau bài học, bạn có thể:

- Tính statement ID đầy đủ từ một Mapper interface và tên phương thức.
- Viết XML khớp với interface mà không nhầm namespace, tên file và ID.
- Giải thích vì sao overload không tạo ra các SQL riêng theo chữ ký Java.
- Phân biệt statement ID với ID của resultMap hoặc SQL fragment.
- Kiểm tra liên kết và cập nhật đúng khi refactor Mapper.

## 2. Statement ID gồm hai phần

Với phương thức truy cập dữ liệu được khai báo trực tiếp trên Mapper interface, quy tắc thông thường là:

```text
statement ID đầy đủ = namespace + "." + tên phương thức
```

Khi sử dụng Mapper interface, namespace tương ứng với tên đầy đủ của interface, gồm cả package.

Ví dụ:

```text
Package:        example.persistence
Interface:      UserMapper
Phương thức:    findById
Namespace:      example.persistence.UserMapper
Statement ID:   example.persistence.UserMapper.findById
```

XML tương ứng cần có:

```xml
<mapper namespace="example.persistence.UserMapper">
    <select id="findById" resultType="java.lang.String">
        SELECT display_name
        FROM app_user
        WHERE id = #{id}
    </select>
</mapper>
```

Đoạn XML nhỏ này minh họa liên kết với một phương thức trả tên người dùng dạng chuỗi. Ví dụ đầy đủ ở phần sau sẽ dùng đối tượng `UserRow` và một mapping riêng.

Hai điểm phải đồng bộ:

1. `namespace` khớp tên đầy đủ của Mapper interface.
2. `id` của phần tử câu lệnh khớp tên phương thức.

Các tên này phải khớp chính xác; không dựa vào cách tìm thuộc tính không phân biệt hoa thường để suy ra rằng statement ID cũng được đối chiếu theo cách đó.

## 3. Những tên giống nhau nhưng có vai trò khác nhau

| Tên | Vai trò | Có trực tiếp tạo liên kết phương thức không? |
| --- | --- | --- |
| Tên interface `UserMapper` cùng package | Xác định namespace của Mapper | Có |
| Tên phương thức `findById` | Xác định phần tên lệnh trong quy tắc thông thường | Có |
| Tên file `UserMapper.xml` | Tài nguyên chứa khai báo SQL | Không trực tiếp; có thể ảnh hưởng cách tìm tài nguyên |
| Tên bảng `app_user` | Đối tượng database được SQL truy cập | Không |
| ID `userRowMap` | Định danh một resultMap | Không phải statement để gọi từ phương thức thông thường |
| ID `userColumns` | Định danh SQL fragment dùng bởi include | Không phải statement thực thi độc lập |
| Tên tham số `id` trong `@Param` | Tên để lấy giá trị cho placeholder SQL | Không đổi statement ID |

Tên file thường được đặt trùng với interface để dễ tổ chức. Tuy nhiên, nếu một tài nguyên XML được nạp tường minh từ đường dẫn khác, nội dung namespace vẫn là yếu tố định danh liên kết, không phải tên file.

Ngược lại, tên file và vị trí sai có thể làm XML không được nạp theo quy ước tự tìm. Khi đó namespace viết đúng trong file chưa được nạp vẫn không giúp statement xuất hiện trong cấu hình.

## 4. Ví dụ đầy đủ: một interface, ba statement

Giả sử bảng `app_user` có các cột `id`, `display_name`, `status`. Cột `id` là khóa chính.

### 4.1. Đối tượng kết quả

```java
package example.persistence;

public class UserRow {
    private Long id;
    private String displayName;
    private String status;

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

    public String getStatus() {
        return status;
    }

    public void setStatus(String status) {
        this.status = status;
    }
}
```

### 4.2. Mapper interface

```java
package example.persistence;

import java.util.List;
import org.apache.ibatis.annotations.Param;

public interface UserMapper {
    UserRow findById(@Param("id") Long id);

    List<UserRow> findByStatus(@Param("status") String status);

    int updateDisplayName(
        @Param("id") Long id,
        @Param("displayName") String displayName
    );
}
```

### 4.3. Mapper XML

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="example.persistence.UserMapper">
    <resultMap id="userRowMap" type="example.persistence.UserRow">
        <id property="id" column="id" />
        <result property="displayName" column="display_name" />
        <result property="status" column="status" />
    </resultMap>

    <sql id="userColumns">
        id, display_name, status
    </sql>

    <select id="findById" resultMap="userRowMap">
        SELECT <include refid="userColumns" />
        FROM app_user
        WHERE id = #{id}
    </select>

    <select id="findByStatus" resultMap="userRowMap">
        SELECT <include refid="userColumns" />
        FROM app_user
        WHERE status = #{status}
        ORDER BY id
    </select>

    <update id="updateDisplayName">
        UPDATE app_user
        SET display_name = #{displayName}
        WHERE id = #{id}
    </update>
</mapper>
```

Các statement được liên kết:

| Phương thức Java | Statement ID đầy đủ | Loại lệnh |
| --- | --- | --- |
| `findById` | `example.persistence.UserMapper.findById` | SELECT |
| `findByStatus` | `example.persistence.UserMapper.findByStatus` | SELECT |
| `updateDisplayName` | `example.persistence.UserMapper.updateDisplayName` | UPDATE |

`userRowMap` và `userColumns` cũng được đặt trong phạm vi namespace, nhưng thuộc các nhóm cấu hình khác. Không cần thêm phương thức `userRowMap()` hoặc `userColumns()` vào interface chỉ vì XML chứa các ID đó.

Ví dụ chưa bao gồm DataSource, schema, JDBC driver và bước xây dựng factory. Các điều kiện này cùng với việc nạp Mapper phải sẵn sàng trước khi gọi các phương thức.

## 5. Từ lời gọi Java đến statement đã đăng ký

Với lời gọi:

```java
UserRow user = mapper.findById(10L);
```

có thể theo dõi các bước:

```text
1. Mapper proxy nhận phương thức findById.
2. MyBatis xác định namespace/interface và tên phương thức.
3. Tìm mapped statement có ID đầy đủ tương ứng.
4. Phân giải đối số 10L theo tên tham số đã khai báo.
5. Thực thi SELECT và ánh xạ kết quả bằng userRowMap.
6. Trả UserRow hoặc null theo dữ liệu và hợp đồng phương thức.
```

Nếu không tìm được statement ở bước 3, MyBatis chưa thể thực thi SQL của phương thức đó. Thay đổi setter của `UserRow` hoặc viết lại điều kiện WHERE không giải quyết lỗi thiếu định danh.

Nếu tìm được statement nhưng `#{id}` không có tham số tương ứng, lỗi nằm ở bước phân giải đầu vào. Đó là vấn đề khác với namespace hoặc statement ID.

Nếu đã bind tham số rồi database báo không có bảng, lỗi đã đi xuống tầng SQL/schema. Phân biệt các giai đoạn giúp tránh sửa cấu hình không liên quan.

## 6. Liên kết theo tên, không suy diễn SQL từ tên

Các tên `findById`, `selectById`, `loadUser` đều có thể dùng nếu XML khai báo ID khớp tương ứng. MyBatis lõi không yêu cầu mọi SELECT phải bắt đầu bằng một tiền tố cụ thể.

Ví dụ:

```java
UserRow loadUser(@Param("id") Long id);
```

thì SQL cần liên kết dưới ID `loadUser` trong namespace tương ứng, không tiếp tục dùng `findById` chỉ vì câu lệnh vẫn tìm theo ID.

Loại thao tác đến từ mapped statement, chẳng hạn `<select>` hoặc `<update>`, không đến từ tiền tố phương thức. Tên `findSomething` liên kết với UPDATE sẽ gây hiểu nhầm dù việc phân giải có thể tìm được statement.

Một quy ước dễ đọc là:

- Phương thức đọc mô tả đối tượng hoặc tiêu chí tìm.
- Phương thức ghi mô tả thay đổi cụ thể.
- Mỗi tên có một mục đích SQL rõ ràng.
- Không dùng cùng tên để che nhiều thao tác khác bản chất.

## 7. Overload không tạo SQL khác nhau theo chữ ký Java

Java cho phép:

```java
UserRow find(Long id);
UserRow find(String email);
```

Nhưng statement ID thông thường cho cả hai đều kết thúc bằng `.find`. Danh sách kiểu tham số không được tự nối vào ID thành `.find(Long)` hoặc `.find(String)`.

Hệ quả có thể là:

- Hai phương thức cùng hướng đến một statement dù mục đích khác nhau.
- Annotation SQL trên các overload tạo xung đột định danh khi đăng ký.
- Tham số của một overload không phù hợp với SQL đang được dùng chung.

Nên đổi thành:

```java
UserRow findById(@Param("id") Long id);
UserRow findByEmail(@Param("email") String email);
```

và khai báo hai statement `findById`, `findByEmail` riêng.

Ngay cả khi chỉ có một SQL có vẻ dùng được cho hai overload, thiết kế như vậy vẫn khiến việc đọc cấu hình và refactor khó dự đoán hơn. Một tên phương thức cho một mục đích truy cập dữ liệu sẽ rõ ràng hơn.

## 8. @Param và kiểu trả về là các hợp đồng đi kèm

### 8.1. Đổi @Param không đổi statement ID

```java
UserRow findById(@Param("userId") Long id);
```

Statement vẫn là:

```text
example.persistence.UserMapper.findById
```

Nhưng placeholder cần dùng tên đã đặt:

```xml
WHERE id = #{userId}
```

Nếu SQL vẫn dùng `#{id}`, việc tìm statement có thể thành công rồi mới thất bại ở tham số.

Không nên giải quyết lỗi này bằng cách đổi `<select id="findById">` thành `id="userId"`. Một bên định danh thao tác, bên còn lại định danh giá trị đầu vào.

### 8.2. Kiểu trả về không tạo ID mới

Đổi từ:

```java
UserRow findById(@Param("id") Long id);
```

sang một kiểu trả về khác không tự đổi statement ID. Tuy nhiên, kiểu trả về ảnh hưởng cách MyBatis nhận và chuyển kết quả.

Ví dụ, phương thức trả một `UserRow` không có nghĩa MyBatis tự lấy dòng đầu khi SQL trả nhiều người dùng. Đường xử lý một kết quả có thể ném lỗi nếu có nhiều kết quả.

Tương tự, một lệnh UPDATE khai báo trả `int` thường biểu diễn số dòng bị ảnh hưởng trong chế độ ghi thông thường. Đổi kiểu trả về thành `UserRow` không khiến MyBatis tự SELECT lại người dùng sau cập nhật.

Đối với batch, cách nhận kết quả ghi còn có quy tắc riêng; không dùng sự tồn tại của statement ID làm bằng chứng rằng giá trị trả ngay đã là số dòng được database xác nhận.

## 9. Nạp XML và đăng ký Mapper

Một statement chỉ có thể được tìm thấy nếu cấu hình chứa khai báo của nó. Namespace đúng trong một file chưa được nạp không tạo ra liên kết.

Một lựa chọn là nạp tài nguyên XML qua phần mappers của cấu hình:

```xml
<mappers>
    <mapper resource="example/persistence/UserMapper.xml" />
</mappers>
```

Một lựa chọn khác là đăng ký interface theo lớp:

```xml
<mappers>
    <mapper class="example.persistence.UserMapper" />
</mappers>
```

Khi đăng ký interface, MyBatis có cơ chế tìm XML đồng vị trí theo quy ước package và tên Mapper. Nếu XML nằm ngoài quy ước đó, cần cơ chế nạp tài nguyên phù hợp.

Việc đọc XML có namespace trỏ đến một Mapper interface có thể đồng thời dẫn đến đăng ký interface đó theo cơ chế của MyBatis. Vì vậy, hai điều kiện “interface được biết” và “statement được nạp” có thể được đáp ứng trong cùng một đường cấu hình; không cần đăng ký trùng mọi thứ một cách máy móc.

Với Spring Boot/MyBatis-Spring, việc quét interface và việc nạp các tài nguyên XML phải phù hợp với factory đang được dùng. Có thể inject được Mapper bean nhưng một XML bị thiếu khỏi tài nguyên vẫn làm một phương thức không tìm được statement.

### 9.1. Đường dẫn tài nguyên không phải đường dẫn source code

Ví dụ cấu trúc thường gặp:

```text
src/main/java/example/persistence/UserMapper.java
src/main/resources/example/persistence/UserMapper.xml
```

Đường dẫn resource khi nạp là:

```text
example/persistence/UserMapper.xml
```

Không phải `src/main/resources/example/persistence/UserMapper.xml` trong classpath ứng dụng đã đóng gói.

Tên file và thư mục cần được đóng gói đúng, nhất là khi môi trường triển khai phân biệt hoa thường. Việc một IDE tìm được tài nguyên không thay thế kiểm tra ứng dụng đã đóng gói.

## 10. Annotation SQL vẫn có statement ID

Một interface dùng annotation:

```java
package example.persistence;

import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;

public interface UserCountMapper {
    @Select("SELECT COUNT(*) FROM app_user WHERE status = #{status}")
    long countByStatus(@Param("status") String status);
}
```

vẫn tạo liên kết theo ID:

```text
example.persistence.UserCountMapper.countByStatus
```

Khác biệt là nguồn khai báo SQL nằm trong annotation thay vì XML. Proxy vẫn cần statement đã được đăng ký để thực hiện thao tác.

Không nên khai báo thêm SQL trong XML cho cùng một statement ID rồi giả định một nguồn sẽ luôn ghi đè nguồn kia. Định nghĩa trùng có thể gây lỗi khi xây dựng cấu hình.

Với SQL provider, tên phương thức provider dùng để cung cấp SQL không thay thế tên phương thức Mapper trong quy tắc statement ID. Mã nghiệp vụ gọi Mapper, không gọi statement bằng một tên tùy ý lấy từ provider.

## 11. Kế thừa và phương thức default

### 11.1. Phương thức kế thừa có đường phân giải riêng

```java
public interface BaseUserMapper {
    UserRow findById(@Param("id") Long id);
}

public interface UserMapper extends BaseUserMapper {
}
```

Khi lấy proxy cho `UserMapper`, MyBatis có thể tìm statement theo namespace Mapper cụ thể trước, rồi xem các interface cha phù hợp với phương thức kế thừa theo cơ chế phân giải.

Vì vậy, công thức namespace cộng tên phương thức là điểm bắt đầu tốt cho phương thức khai báo trực tiếp, nhưng không nên biến nó thành giả định rằng mọi trường hợp kế thừa đều chỉ dùng đúng interface khai báo gốc hoặc chỉ dùng đúng interface con.

Với một bộ Mapper kế thừa, cần quy định rõ statement dùng chung nằm ở namespace nào và statement riêng từng Mapper nằm ở đâu. Một kiểm thử qua đúng Mapper con giúp xác nhận kết quả thực tế.

Generic như `BaseMapper<T>` không tự khiến MyBatis biết tên bảng cho mọi kiểu `T`. Nếu muốn tự sinh CRUD cần một cơ chế bổ sung; đó không phải khả năng phát sinh chỉ từ quy tắc statement ID.

### 11.2. Không phải mọi phương thức đều cần statement

Phương thức `default` có thân Java có thể làm công việc tiện ích:

```java
default UserRow requireById(Long id) {
    UserRow user = findById(id);
    if (user == null) {
        throw new IllegalArgumentException("Không tìm thấy người dùng");
    }
    return user;
}
```

Đoạn này đặt trong interface đã có `findById`. MyBatis có cơ chế gọi thân phương thức default; lời gọi `findById` bên trong vẫn cần statement tương ứng.

Không thêm một SELECT tên `requireById` chỉ vì interface xuất hiện phương thức default đó. Các phương thức thuộc `Object` cũng không nên được xem như các thao tác SQL cần tạo statement.

## 12. Refactor Mapper phải cập nhật những gì?

### 12.1. Đổi tên phương thức

Trước:

```text
Java: findByStatus
XML:  <select id="findByStatus">
```

Sau khi đổi thành `findActiveByStatus`, phải đồng bộ:

```text
Java: findActiveByStatus
XML:  <select id="findActiveByStatus">
```

Các lời gọi statement bằng chuỗi đầy đủ, nếu có, cũng cần đổi. Công cụ refactor Java không phải lúc nào cũng cập nhật các chuỗi cấu hình hoặc XML tùy cách tổ chức dự án.

### 12.2. Đổi package hoặc tên interface

Đổi `example.persistence.UserMapper` thành `example.account.AccountUserMapper` kéo theo namespace tương ứng. Cũng cần xem:

- Đường dẫn XML nếu dựa vào quy ước đồng vị trí.
- Khai báo Mapper trong cấu hình hoặc phạm vi quét của Spring.
- Các tham chiếu statement, resultMap hoặc fragment liên namespace.
- Kiểm thử hoặc mã trực tiếp dùng statement ID đầy đủ.

### 12.3. Đổi tên tham số

Đổi `@Param("displayName")` thành `@Param("name")` không đổi ID thao tác, nhưng phải đổi placeholder và các biểu thức SQL động dùng tên đó.

### 12.4. Đổi hình dạng kết quả

Nếu statement vẫn cùng tên nhưng SQL đổi cột trả về, cần kiểm tra resultMap, DTO, TypeHandler và kiểu trả về. Liên kết tên có thể vẫn đúng trong khi hợp đồng dữ liệu đã sai.

Điều cần kiểm chứng sau refactor gồm cả **định danh** và **hành vi**, không chỉ việc Java biên dịch được.

## 13. Kiểm tra statement trong Configuration

Có thể xác nhận một ID mong đợi đã xuất hiện trong cấu hình:

```java
String statementId = "example.persistence.UserMapper.findById";

if (!factory.getConfiguration().hasStatement(statementId)) {
    throw new IllegalStateException("Thiếu statement: " + statementId);
}
```

Ví dụ giả định `factory` đã được xây dựng và tài nguyên Mapper đã được nạp. Bước tra cứu cấu hình cũng có thể làm lộ những khai báo còn chưa hoàn tất trong quá trình phân giải.

Có thể kiểm tra thêm loại lệnh khi cần:

```java
import org.apache.ibatis.mapping.SqlCommandType;

SqlCommandType commandType = factory.getConfiguration()
    .getMappedStatement(statementId)
    .getSqlCommandType();

if (commandType != SqlCommandType.SELECT) {
    throw new IllegalStateException("Statement không phải SELECT");
}
```

Các kiểm tra này xác nhận sự tồn tại và loại lệnh; chúng chưa chứng minh:

- Placeholder tìm được đúng giá trị.
- SQL hợp lệ trên hệ quản trị mục tiêu.
- ResultMap ánh xạ đúng dữ liệu.
- Giao dịch được commit/rollback theo nghiệp vụ.
- Truy vấn có hiệu năng phù hợp.

Do đó, cần kết hợp với việc gọi Mapper trong kiểm thử tích hợp có dữ liệu xác định trước. Mock interface không thể chứng minh XML đã được nạp hoặc namespace đã khớp.

### 13.1. Khi gọi SqlSession trực tiếp bằng chuỗi

Mapper interface không phải con đường duy nhất để gọi statement:

```java
UserRow user = session.selectOne(
    "example.persistence.UserMapper.findById",
    java.util.Collections.singletonMap("id", 10L)
);
```

Đoạn mã dùng đúng ID đầy đủ đã đăng ký. Khi trực tiếp dùng chuỗi, nên luôn dùng tên đầy đủ để tránh phụ thuộc một tên ngắn có thể trùng giữa các namespace.

Hai Mapper khác nhau có thể cùng có phương thức `findById` vì namespace phân biệt chúng. Một tên rút gọn chỉ có `findById` không thể hiện rõ hợp đồng đó và có thể trở nên mơ hồ.

## 14. Chẩn đoán lỗi liên kết theo thứ tự

| Biểu hiện | Điều cần kiểm tra trước |
| --- | --- |
| Không lấy được Mapper từ registry | Interface đã được đăng ký trong factory này chưa |
| `Invalid bound statement (not found)` | ID đầy đủ, namespace, tên phương thức và tài nguyên SQL đã nạp |
| Lỗi định nghĩa statement trùng | XML/annotation trùng nguồn, tài nguyên trùng hoặc overload |
| `Parameter '...' not found` | Tên @Param và biểu thức tham số/SQL động |
| Không thấy bảng hoặc cột | Database/schema và nội dung SQL, sau khi đã qua liên kết |
| Có kết quả nhưng thuộc tính sai | ResultMap, tên cột và TypeHandler |
| Một Mapper hoạt động ở factory này nhưng không ở factory khác | Cấu hình Mapper và tài nguyên của từng factory |

Ví dụ thông báo chỉ ra:

```text
example.persistence.UserMapper.findByStatus
```

hãy kiểm tra tuần tự:

1. Interface đang dùng có đúng package và tên không?
2. XML có namespace chính xác không?
3. Có statement `id="findByStatus"` không?
4. Tài nguyên đó có thực sự được nạp vào factory hiện tại không?
5. Có đổi tên phương thức nhưng quên cập nhật XML không?
6. Nếu có kế thừa, statement nằm ở namespace nào?
7. Nếu có nhiều DataSource/factory, Mapper có được gắn đúng cấu hình không?

Không cần thay transaction manager hoặc bật cache để khắc phục một ID không được tìm thấy. Những thành phần đó có vai trò khác trong pipeline truy cập dữ liệu.

## 15. Tự kiểm tra

1. Interface `com.acme.orders.OrderMapper` có phương thức `findRecent`; statement ID thông thường là gì?
2. Tên file XML có trực tiếp thay thế namespace không?
3. Đổi `@Param("id")` thành `@Param("orderId")` có đổi statement ID không?
4. Vì sao hai overload `find(Long)` và `find(String)` không tạo hai statement độc lập theo chữ ký?
5. Có cần phương thức Java cho từng `<resultMap>` và `<sql>` không?
6. Nếu `hasStatement` trả true, có thể kết luận SQL và ánh xạ đều đúng chưa?
7. Khi chuyển Mapper sang package mới, chỉ sửa các import Java đã đủ chưa?

**Gợi ý trả lời:**

1. `com.acme.orders.OrderMapper.findRecent`.
2. Không. Namespace nằm trong nội dung XML; tên và vị trí file ảnh hưởng cách nạp tài nguyên.
3. Không đổi ID, nhưng phải đồng bộ placeholder và biểu thức dùng tên tham số.
4. Quy tắc ID dựa trên namespace và tên phương thức, không tự thêm danh sách kiểu đối số.
5. Không. Chúng là cấu hình hỗ trợ, không phải statement thực thi tương ứng với phương thức SQL thông thường.
6. Chưa. Cần kiểm tra tham số, SQL, kết quả và giao dịch bằng hành vi thực tế phù hợp.
7. Chưa. Phải kiểm tra namespace, tài nguyên XML, đăng ký/quét Mapper và các tham chiếu định danh liên quan.

Một liên kết dễ duy trì có interface, namespace và statement ID khớp nhau, cùng một nguồn SQL rõ ràng cho mỗi thao tác. Khi những tên này được quản lý như một hợp đồng, việc viết SQL chủ động và ánh xạ dữ liệu bằng MyBatis sẽ dễ đọc, dễ refactor và dễ chẩn đoán hơn.