# Truyền một giá trị đơn vào câu lệnh

## 1. Mục tiêu và phạm vi

Trong chương **Tham số** của module **MYBATIS**, trường hợp khởi đầu là một phương thức Mapper nhận một giá trị đơn, chẳng hạn ID kiểu `Long`, email kiểu `String` hoặc một ngưỡng tiền kiểu `BigDecimal`.

MyBatis cho phép lập trình viên chủ động viết SQL, đồng thời đảm nhiệm việc lấy giá trị Java, chuyển đổi bằng TypeHandler và bind vào câu lệnh JDBC. Với giá trị đầu vào, cách biểu đạt thông thường là `#{...}` để giữ SQL và dữ liệu tham số ở hai vai trò riêng.

Sau bài học, bạn có thể:

- Khai báo Mapper nhận đúng một giá trị đơn.
- Viết placeholder tham số mà không tự thêm dấu nháy.
- Giải thích tên bên trong `#{...}` khi tham số đơn được truyền trực tiếp.
- Phân biệt trường hợp không có `@Param` với trường hợp có `@Param`.
- Xử lý đầu vào NULL và phân biệt với truy vấn không tìm thấy dòng.
- Tránh nhầm `parameterType`, tên biến Java, tên cột và tên tham số.

Bài tập trung vào tham số đầu vào của câu lệnh chuẩn bị sẵn theo cách dùng thông thường của MyBatis 3. Các ví dụ không yêu cầu SQL động phức tạp, batch hoặc kiểu dữ liệu tùy chỉnh.

## 2. Thế nào là một giá trị đơn?

Một giá trị đơn thường là giá trị có thể được một TypeHandler phù hợp chuyển trực tiếp thành một tham số JDBC.

| Giá trị Java | Nhu cầu minh họa |
| --- | --- |
| `Long` hoặc `Integer` | ID, số lượng hoặc mã dạng số |
| `String` | Email, trạng thái hoặc từ khóa |
| `BigDecimal` | Giá trị tiền hoặc ngưỡng số thập phân |
| Kiểu thời gian được hỗ trợ | Mốc thời gian lọc dữ liệu |
| Enum có handler thích hợp | Trạng thái được biểu diễn theo quy ước lưu trữ |

Không nên đồng nhất “một đối số Java” với “một giá trị đơn”. Một phương thức nhận một DTO có nhiều thuộc tính vẫn chỉ có một đối số, nhưng SQL sẽ đọc các thuộc tính của DTO. Danh sách hoặc mảng cũng có cách bọc và truy cập riêng.

Trong bài này, ví dụ chính dùng `Long` và `String` để làm rõ cách bind một giá trị mà không có đối tượng yêu cầu bao ngoài.

## 3. Luồng từ đối số đến placeholder JDBC

Xét Mapper:

```java
UserRow findById(Long id);
```

và SQL:

```xml
SELECT id, display_name
FROM app_user
WHERE id = #{id}
```

Khi gọi:

```java
mapper.findById(101L);
```

luồng khái niệm là:

```text
Đối số Java: Long có giá trị 101
    -> Mapper/SqlSession nhận đối tượng tham số
    -> MyBatis xác định giá trị và TypeHandler
    -> SQL chuẩn bị: WHERE id = ?
    -> JDBC bind giá trị 101 vào placeholder
    -> Database thực thi câu lệnh
```

MyBatis không thay `#{id}` bằng chuỗi `101` trong mã SQL theo kiểu nối chuỗi ứng dụng. Nó tạo placeholder và gán giá trị qua cơ chế JDBC tương ứng.

TypeHandler là mắt xích chuyển Java sang JDBC. Ví dụ với kiểu Long thích hợp, đường xử lý thông thường có thể sử dụng thao tác như `PreparedStatement.setLong`.

Quyết định commit hoặc rollback, lấy kết quả và đóng SqlSession thuộc các trách nhiệm khác. Tham số được bind thành công không có nghĩa một thao tác ghi đã được commit.

## 4. Ví dụ đầy đủ với một tham số trực tiếp

Giả sử bảng `app_user` có các cột `id`, `display_name`, `email`, `status`. Cột `id` là khóa chính và email được thiết kế duy nhất theo hợp đồng của ví dụ.

### 4.1. Đối tượng kết quả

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

### 4.2. Mapper interface

```java
package example.persistence;

import java.util.List;

public interface UserMapper {
    UserRow findById(Long id);

    UserRow findByEmail(String email);

    List<UserRow> findByStatus(String status);
}
```

Mỗi phương thức ở đây nhận một giá trị đơn trực tiếp và chưa dùng `@Param`.

### 4.3. Mapper XML

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="example.persistence.UserMapper">
    <resultMap id="userRowMap"
               type="example.persistence.UserRow"
               autoMapping="false">
        <id property="id" column="id" />
        <result property="displayName" column="display_name" />
        <result property="email" column="email" />
    </resultMap>

    <select id="findById"
            parameterType="java.lang.Long"
            resultMap="userRowMap">
        SELECT id, display_name, email
        FROM app_user
        WHERE id = #{id}
    </select>

    <select id="findByEmail"
            parameterType="java.lang.String"
            resultMap="userRowMap">
        SELECT id, display_name, email
        FROM app_user
        WHERE email = #{email}
    </select>

    <select id="findByStatus"
            parameterType="java.lang.String"
            resultMap="userRowMap">
        SELECT id, display_name, email
        FROM app_user
        WHERE status = #{status}
        ORDER BY id
    </select>
</mapper>
```

`parameterType` được ghi tường minh để người học thấy loại đầu vào. Trong nhiều trường hợp thông thường có thể bỏ thuộc tính này vì MyBatis có thể xác định kiểu qua ngữ cảnh và giá trị thực tế. Không cần tạo một Map hoặc DTO chỉ để truyền ID duy nhất.

### 4.4. Gọi Mapper

```java
try (SqlSession session = factory.openSession()) {
    UserMapper mapper = session.getMapper(UserMapper.class);

    UserRow byId = mapper.findById(101L);
    UserRow byEmail = mapper.findByEmail("an@example.com");
    List<UserRow> activeUsers = mapper.findByStatus("ACTIVE");
}
```

Ví dụ cần import `SqlSession`, `List` và các lớp tương ứng. Factory phải được xây dựng, Mapper/XML phải được nạp và bảng phải có sẵn.

Một phương thức trả nhiều kết quả vẫn có thể chỉ nhận một giá trị đầu vào. Số lượng tham số và số lượng kết quả là hai khía cạnh độc lập.

## 5. Tên bên trong #{...} có ý nghĩa gì với scalar trực tiếp?

Đây là điểm dễ gây hiểu nhầm nhất ở trường hợp một tham số đơn.

Với một scalar trực tiếp không có `@Param`, nếu MyBatis có TypeHandler phù hợp cho chính kiểu đối tượng đầu vào, nó có thể bind cả giá trị tham số mà không cần đọc một thuộc tính Java tên `id` trên đối tượng Long.

Vì vậy, đối với câu SQL thông thường:

```java
UserRow findById(Long id);
```

các placeholder như `#{id}` hoặc một tên khác có thể vẫn bind cùng giá trị Long trong trường hợp trực tiếp này. Điều đó không có nghĩa Long có một thuộc tính Java tên `id`, và cũng không có nghĩa MyBatis luôn đối chiếu placeholder với tên biến nguồn Java.

Nên vẫn dùng tên có ý nghĩa:

```xml
WHERE id = #{id}
```

thay vì một tên tùy tiện:

```xml
WHERE id = #{someValue}
```

Lý do là hợp đồng sẽ dễ đọc hơn và ít gây bất ngờ khi chuyển sang `@Param`, thêm đối số hoặc bọc đầu vào bằng DTO.

### 5.1. Không mở rộng quy tắc này sang mọi kiểu đầu vào

| Đầu vào | Cách hiểu tên thường gặp |
| --- | --- |
| Một scalar trực tiếp có handler phù hợp | Có thể bind chính giá trị đối tượng đầu vào |
| Scalar có `@Param("id")` | Tìm giá trị theo tên `id` trong đối tượng tham số được đặt tên |
| Một DTO trực tiếp | Đọc thuộc tính của DTO |
| Một Map trực tiếp | Đọc entry tương ứng của Map |
| Nhiều đối số | Cần hiểu bộ tên tham số do MyBatis tạo hoặc do @Param đặt |

Một placeholder tình cờ hoạt động với scalar không phải bằng chứng nó sẽ tiếp tục hoạt động khi thay chữ ký phương thức.

### 5.2. Tên tham số Java thực không phải điều kiện bắt buộc của ví dụ scalar

Metadata tên đối số từ trình biên dịch và cấu hình `useActualParamName` quan trọng trong những tình huống phân giải tên thích hợp. Tuy nhiên, đừng giải thích việc bind một Long trực tiếp đơn giản bằng giả định bắt buộc rằng trình biên dịch đã giữ tên biến `id`.

Chính sự khác nhau này giải thích vì sao một phương thức có thể hoạt động khi chỉ có một scalar, nhưng bắt đầu báo lỗi tên tham số sau khi thêm đối số thứ hai.

## 6. Dùng @Param để đặt tên tường minh

Có thể thay chữ ký bằng:

```java
import org.apache.ibatis.annotations.Param;

UserRow findById(@Param("id") Long id);
```

SQL tương ứng:

```xml
<select id="findById" resultMap="userRowMap">
    SELECT id, display_name, email
    FROM app_user
    WHERE id = #{id}
</select>
```

Đây là lựa chọn thay thế cho phương thức cùng tên ở ví dụ trước, không phải overload để khai báo song song.

Khi có `@Param`, MyBatis tổ chức tham số với tên được đặt. Nếu đổi thành:

```java
UserRow findById(@Param("userId") Long id);
```

thì SQL nên đổi thành:

```xml
WHERE id = #{userId}
```

Không tiếp tục dựa vào tính chất “tên placeholder nào cũng lấy cùng scalar” của trường hợp truyền trực tiếp.

`@Param` không đổi statement ID. Phương thức vẫn liên kết với `example.persistence.UserMapper.findById`; annotation chỉ thay cách truy cập giá trị đầu vào.

### 6.1. Có bắt buộc dùng @Param cho một scalar không?

Không bắt buộc cho ví dụ đơn giản. Một quy ước hợp lý có thể là:

- Dùng scalar trực tiếp cho thao tác rất nhỏ, một đầu vào rõ ràng.
- Dùng `@Param` nếu muốn tên truy cập tường minh và ổn định trong Mapper.
- Khi chữ ký thay đổi, kiểm tra lại placeholder và biểu thức SQL động.

Nếu thêm `@Param` vào một statement đang ghi `parameterType` của scalar, nên xem lại cấu hình đó vì đối tượng tham số chuyển qua Mapper nay đã có lớp tên bao ngoài. Thường có thể bỏ `parameterType` để MyBatis phân giải theo ngữ cảnh, hoặc khai báo thông tin kiểu cho mapping tham số cụ thể khi cần.

Không cần thêm `@Param` chỉ để chữa một lỗi thực chất là XML chưa được nạp hoặc statement ID không khớp.

## 7. Không đặt dấu nháy quanh #{...}

Cách đúng với chuỗi:

```xml
WHERE email = #{email}
```

Cách không phù hợp:

```xml
WHERE email = '#{email}'
```

MyBatis chuyển placeholder thành `?`. Nếu bọc trong dấu nháy, SQL có thể trở thành:

```sql
WHERE email = '?'
```

Ký tự `?` lúc này nằm trong literal SQL, không còn là placeholder theo nghĩa mong muốn. Driver có thể báo lỗi số lượng tham số hoặc câu lệnh có hành vi không đúng.

Không tự thêm dấu nháy cho String, không tự escape dấu nháy đơn rồi đưa chuỗi đó vào `#{...}`. Hãy truyền giá trị nguyên bản và để binding xử lý ranh giới dữ liệu.

Ví dụ:

```java
mapper.findByEmail("o'hara@example.com");
```

Dấu nháy đơn là một phần giá trị email được bind. Bạn không cần biến nó thành hai dấu nháy trước khi truyền vào Mapper theo cơ chế prepared statement thông thường.

## 8. #{...} và ${...} phục vụ hai việc khác nhau

| Cú pháp | Vai trò chính trong SQL Mapper |
| --- | --- |
| `#{value}` | Tạo placeholder và bind giá trị qua JDBC |
| `${value}` | Thay nội dung trực tiếp vào văn bản SQL |

Đối với ID, email, trạng thái và các giá trị lọc thông thường, hãy dùng `#{...}`.

Ví dụ không nên dùng cho dữ liệu đầu vào tùy ý:

```xml
WHERE email = '${email}'
```

Cách này ghép nội dung vào SQL, có thể làm thay đổi cấu trúc câu lệnh và tạo lỗi hoặc SQL injection. Nó cũng không phải cùng đường bind giá trị và TypeHandler như `#{...}`.

Ngược lại, placeholder JDBC không dùng để thay mọi thành phần cấu trúc SQL. Ví dụ:

```xml
ORDER BY #{columnName}
```

không có nghĩa giá trị chuỗi sẽ trở thành tên cột để sắp xếp theo ý muốn. Nếu cần lựa chọn tên cột hoặc chiều sắp xếp, phải thiết kế danh sách lựa chọn được kiểm soát hoặc SQL động phù hợp. Đó là bài toán cấu trúc câu lệnh, khác với bind một giá trị.

## 9. parameterType, kiểu Java và kiểu JDBC

### 9.1. parameterType không đặt tên cho tham số

```xml
parameterType="java.lang.Long"
```

mô tả kiểu đầu vào của statement trong ngữ cảnh cấu hình thích hợp. Nó không tạo ra một tham số tên `Long`, không đổi tên `id` và không quyết định cột nào được lọc.

Câu SQL mới quyết định điều đó:

```xml
WHERE id = #{id}
```

### 9.2. Kiểu Java nên phù hợp với ý nghĩa dữ liệu

Nếu khóa của ứng dụng là Long, nên truyền Long thay vì truyền chuỗi số rồi trông chờ database ép kiểu:

```java
mapper.findById(101L);
```

Cách này làm hợp đồng Java rõ ràng và giảm khác biệt hành vi chuyển kiểu giữa các hệ quản trị.

Với tiền, `BigDecimal` thường phù hợp hơn một phép chuyển chuỗi tùy ý hoặc giá trị dấu phẩy động khi nghiệp vụ cần độ chính xác thập phân. Tuy nhiên, quy tắc scale, làm tròn và đơn vị tiền tệ vẫn phải được thiết kế riêng.

### 9.3. Chỉ định jdbcType khi cần

Có thể ghi:

```xml
WHERE id = #{id, jdbcType=BIGINT}
```

hoặc:

```xml
WHERE email = #{email, jdbcType=VARCHAR}
```

Thông tin JDBC giúp xác định cách bind trong những trường hợp cần thiết, đặc biệt khi giá trị có thể null và driver cần kiểu SQL thích hợp.

`jdbcType=BIGINT` không phải lệnh `CAST` trong SQL, cũng không tự biến một đầu vào không hợp lệ thành ID hợp lệ. `TypeHandler` thực hiện chuyển đổi theo hợp đồng kiểu, còn kiểm tra đầu vào thuộc logic ứng dụng.

## 10. NULL: bind được không có nghĩa điều kiện có ngữ nghĩa đúng

### 10.1. Phân biệt ba tình huống

```text
Tham số đầu vào null
    -> Ứng dụng chưa có giá trị để tìm.

Cột database là SQL NULL
    -> Bản ghi có giá trị rỗng tại cột đó.

SELECT không tìm thấy dòng
    -> Không có kết quả thỏa điều kiện.
```

Ba tình huống này không đồng nghĩa và không nên bị xử lý chung chỉ vì Java có thể biểu diễn một số trường hợp bằng null.

### 10.2. So sánh bằng với NULL

Nếu `email` đầu vào là null, câu:

```xml
WHERE email = #{email, jdbcType=VARCHAR}
```

có thể bind SQL NULL đúng kỹ thuật, nhưng phép so sánh bằng với NULL không có nghĩa “tìm các dòng email IS NULL”.

Muốn tìm cột rỗng cần SQL có ngữ nghĩa `IS NULL`. Muốn null nghĩa là “không lọc theo email” cần thiết kế điều kiện tùy chọn khác. MyBatis không tự suy ra một trong các ý nghĩa đó từ một giá trị null.

### 10.3. Chặn null khi tham số bắt buộc

Với API tìm theo ID bắt buộc:

```java
public UserRow findRequiredById(Long id) {
    if (id == null || id <= 0L) {
        throw new IllegalArgumentException("ID phải là số dương");
    }

    try (SqlSession session = factory.openSession()) {
        UserMapper mapper = session.getMapper(UserMapper.class);
        return mapper.findById(id);
    }
}
```

Ví dụ đặt trong lớp đã có trường `factory` và các import phù hợp. Tên phương thức ở đây biểu thị ID đầu vào bắt buộc; việc không tìm thấy người dùng vẫn cần hợp đồng riêng nếu ứng dụng muốn ném lỗi thay vì trả null.

Dùng kiểu nguyên thủy `long` có thể ngăn việc truyền Java null ở chữ ký thông thường, nhưng nó không tự chứng minh ID dương hoặc bản ghi tồn tại.

## 11. Một scalar được dùng nhiều lần trong SQL

Bạn có thể sử dụng cùng giá trị đầu vào ở nhiều vị trí:

```xml
<select id="findInvolvedTransfers" resultType="map">
    SELECT id, sender_id, receiver_id
    FROM money_transfer
    WHERE sender_id = #{accountId}
       OR receiver_id = #{accountId}
    ORDER BY id
</select>
```

Phương thức minh họa:

```java
List<Map<String, Object>> findInvolvedTransfers(
    @Param("accountId") Long accountId
);
```

Cần có bảng `money_transfer`, các import và đăng ký statement tương ứng để thực thi. Ví dụ chỉ nhấn mạnh cách tái sử dụng một giá trị.

SQL chuẩn bị có hai placeholder, và cả hai được bind cùng accountId:

```sql
WHERE sender_id = ? OR receiver_id = ?
```

Số placeholder JDBC không bắt buộc bằng số đối số của phương thức Java. Một giá trị có thể xuất hiện nhiều lần; MyBatis vẫn thiết lập từng vị trí cần thiết.

## 12. Khi có SQL động hoặc gọi SqlSession trực tiếp

### 12.1. Tham chiếu đối tượng gốc trong SQL động

Với một scalar trực tiếp không có `@Param`, `_parameter` là cách tham chiếu đối tượng tham số gốc trong ngữ cảnh SQL động của MyBatis.

Ví dụ ý tưởng kiểm tra scalar gốc:

```xml
<if test="_parameter != null">
    AND status = #{status}
</if>
```

Đoạn này chỉ minh họa cách kiểm tra; cần đặt trong một câu SQL có cấu trúc đúng. Nếu null làm điều kiện lọc biến mất, truy vấn có thể trả nhiều dữ liệu hơn dự kiến. Chỉ dùng hành vi đó khi hợp đồng nghiệp vụ thật sự muốn điều kiện tùy chọn.

Với `@Param("status")`, nên viết biểu thức theo tên đã đặt:

```xml
<if test="status != null">
    AND status = #{status}
</if>
```

Không dùng `_parameter != null` như phép kiểm tra giá trị status trong mọi trường hợp, vì đối tượng gốc lúc này có thể là cấu trúc chứa các tham số được đặt tên và vẫn tồn tại dù status bên trong là null.

### 12.2. Truyền scalar qua SqlSession

Không bắt buộc gọi statement qua Mapper interface:

```java
UserRow user = session.selectOne(
    "example.persistence.UserMapper.findById",
    101L
);
```

Lời gọi này truyền trực tiếp Long vào statement. Annotation `@Param` nằm trên một phương thức Mapper không tự được áp dụng cho lời gọi SqlSession bằng chuỗi, vì lời gọi không đi qua bước xử lý đối số của phương thức đó.

Nếu SQL được thiết kế cho một cấu trúc tham số có tên hoặc đường dẫn, bên gọi trực tiếp phải cung cấp đối tượng tương ứng. Không suy ra rằng mọi cách gọi cùng statement đều có cùng lớp bao tham số.

## 13. Các lỗi thường gặp và cách phân biệt

| Biểu hiện | Điều cần kiểm tra |
| --- | --- |
| Lỗi không tìm thấy statement | Namespace, ID và tài nguyên Mapper; chưa phải lỗi bind scalar |
| Lỗi không tìm thấy tên tham số sau khi thêm @Param | Placeholder có khớp tên đã đặt không |
| Lỗi tên tham số sau khi thêm đối số thứ hai | Quy tắc tham số đã thay đổi; cần đặt tên tường minh |
| Driver báo vị trí/số lượng tham số không hợp lệ | Có đặt dấu nháy quanh `#{...}` hoặc sửa SQL sai không |
| ID nhìn giống số nhưng SQL ép kiểu bất ngờ | Kiểu Java và kiểu cột có thống nhất không |
| Truyền null không tìm thấy các hàng cột NULL | Phân biệt `=` với `IS NULL` |
| Chuỗi có dấu nháy làm SQL lỗi | Có dùng `${...}` hoặc tự ghép chuỗi không |
| Tên đúng nhưng chuyển đổi kiểu thất bại | TypeHandler, JDBC type và dữ liệu thực tế |
| Một đầu vào trả nhiều dòng nhưng phương thức trả một đối tượng | Điều kiện SQL và tính duy nhất của kết quả |

Nên điều tra theo thứ tự: statement đã được chọn chưa, đối tượng tham số thật là gì, giá trị được lấy theo tên nào, handler nào chuyển đổi và SQL có đúng ngữ nghĩa không.

Đừng đổi resultMap để chữa lỗi không tìm được tham số. ResultMap điều khiển chiều nhận kết quả; lỗi đầu vào cần được xử lý ở hợp đồng tham số hoặc mapping tham số.

## 14. Những tình huống cần kiểm chứng khi áp dụng

Một kiểm thử tích hợp cho scalar nên có dữ liệu xác định trước và kiểm tra:

1. ID tồn tại trả đúng người dùng.
2. ID không tồn tại trả kết quả theo hợp đồng một dòng.
3. String có ký tự đặc biệt vẫn được bind như dữ liệu.
4. Trạng thái lọc trả đúng tập kết quả, không chỉ đúng số lượng.
5. Null bị từ chối hoặc được xử lý theo chính sách đã thiết kế.
6. Khi thêm `@Param`, placeholder và biểu thức động vẫn dùng đúng tên.
7. Kiểu Java của giá trị phù hợp với schema và driver mục tiêu.

Không chỉ kiểm tra một chuỗi log trông như SQL đã ghép giá trị. Log có thể là biểu diễn hỗ trợ quan sát; cơ chế thực thi cần được hiểu theo SQL có placeholder và thao tác bind JDBC.

Mock Mapper hữu ích cho logic service nhưng không chứng minh placeholder, TypeHandler hoặc driver đã hoạt động đúng. Các ví dụ trong bài là tài liệu hướng dẫn, chưa phải xác nhận đã chạy kiểm thử trong môi trường hiện tại.

## 15. Tự kiểm tra

1. Một phương thức nhận `Long` trực tiếp có bắt buộc tạo DTO chỉ chứa ID không?
2. Vì sao `#{id}` có thể dùng với Long dù Long không có thuộc tính id?
3. Sau khi đặt `@Param("userId")`, SQL nên tham chiếu tên nào?
4. Vì sao không viết `WHERE email = '#{email}'`?
5. Bind Java null có tự biến `=` thành `IS NULL` không?
6. `parameterType="java.lang.Long"` có đặt tên tham số là Long không?
7. Một đối số có thể được bind vào hai placeholder không?
8. Tại sao `_parameter != null` chưa chắc kiểm tra được giá trị bên trong @Param?

**Gợi ý trả lời:**

1. Không. Scalar có handler phù hợp có thể được truyền trực tiếp.
2. Trong trường hợp scalar trực tiếp, MyBatis có thể dùng chính giá trị đối tượng đầu vào thay vì đọc thuộc tính theo tên placeholder.
3. Dùng `#{userId}` và tên tương ứng trong các biểu thức động.
4. Placeholder JDBC không được đặt trong literal chuỗi; MyBatis và driver đảm nhiệm bind giá trị String.
5. Không. Ngữ nghĩa SQL phải được thiết kế riêng.
6. Không. Nó mô tả kiểu, không tạo tên hoặc điều kiện lọc.
7. Có. Cùng một giá trị có thể được gán vào từng vị trí JDBC cần thiết.
8. Đối tượng gốc có thể là cấu trúc chứa tham số; cấu trúc đó khác null trong khi giá trị mang tên bên trong vẫn null.

Với một giá trị đơn, hãy giữ rõ ba quyết định: **giá trị Java nào được truyền, MyBatis lấy nó trực tiếp hay qua tên nào, và câu SQL dùng nó với ngữ nghĩa gì**. Khi ba điểm này nhất quán, Mapper có thể giữ chữ ký gọn mà vẫn bind tham số rõ ràng và an toàn.