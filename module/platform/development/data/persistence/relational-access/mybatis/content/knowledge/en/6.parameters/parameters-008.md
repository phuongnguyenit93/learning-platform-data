# Ràng buộc giá trị bằng placeholder #{...}

## Mục tiêu bài học

Khi đưa một địa chỉ email, ID hoặc số tiền từ Java vào SQL, bạn cần truyền chúng như **dữ liệu**, thay vì ghép chúng thành một phần cú pháp câu lệnh. Placeholder `#{...}` là cơ chế MyBatis thường dùng để thực hiện việc bind giá trị đó qua JDBC.

Trong chương **Tham số** của module **MYBATIS**, bài này giải thích cách viết và kiểm tra placeholder để SQL được chủ động kiểm soát, còn tham số và kết quả được ánh xạ nhất quán về đối tượng Java. Kiến thức này được dùng xuyên suốt Mapper, `SqlSession`, `resultMap`, SQL động, `TypeHandler`, giao dịch, cache, batch và tích hợp Spring Boot.

Sau bài học, bạn có thể:

- Giải thích `#{...}` được chuyển thành placeholder JDBC và giá trị bind như thế nào.
- Dùng placeholder với tham số có tên, JavaBean và thuộc tính lồng nhau.
- Chọn `jdbcType` hoặc `javaType` khi cần làm rõ ánh xạ kiểu.
- Phân biệt bind null với phép kiểm tra SQL NULL.
- Tránh các lỗi đặt nháy, ghép chuỗi và dùng placeholder cho identifier.
- Kiểm thử cả cấu trúc SQL lẫn ý nghĩa dữ liệu sau khi bind.

## 1. `#{...}` là tham số giá trị, không phải nối chuỗi

Xét Mapper XML:

```xml
SELECT id, email, display_name
FROM customer
WHERE email = #{email}
```

Với đường thực thi prepared statement thông thường, MyBatis tạo SQL có hình dạng:

```sql
SELECT id, email, display_name
FROM customer
WHERE email = ?
```

Sau đó giá trị email được truyền riêng vào vị trí tham số qua JDBC. Có thể hình dung thao tác tương đương ở mức khái niệm:

```java
PreparedStatement statement = connection.prepareStatement(sql);
statement.setString(1, email);
```

MyBatis còn quản lý parameter mappings, lựa chọn `TypeHandler` và vòng đời tài nguyên liên quan. Đoạn JDBC chỉ giúp thấy ranh giới giữa **cấu trúc SQL** và **giá trị đầu vào**.

Nếu email là `o'hara@example.test`, dấu nháy bên trong không tự kết thúc một literal SQL do ứng dụng ghép. Nó thuộc giá trị được bind.

`#{email}` không có nghĩa thay chuỗi đó bằng `'o''hara@example.test'` rồi nối vào SQL bằng mã Java. Một công cụ log có thể dựng câu SQL hiển thị theo cách như vậy, nhưng đó không phải mô tả đầy đủ cơ chế thực thi prepared statement.

## 2. Luồng xử lý từ Mapper tới DB

```mermaid
flowchart TD
    A[Lời gọi phương thức Mapper] --> B[Xác định đối tượng tham số]
    B --> C[Xử lý cấu trúc SQL động nếu có]
    C --> D[SQL chứa dấu hỏi và parameter mappings]
    D --> E[Đọc từng giá trị đầu vào]
    E --> F[TypeHandler bind qua JDBC]
    F --> G[DB thực thi câu lệnh]
    G --> H[Ánh xạ kết quả hoặc trả số dòng tác động]
```

Với SQL động, không phải mọi placeholder trong source XML đều chắc chắn xuất hiện ở lần gọi cụ thể. Một nhánh `<if>` không được chọn sẽ không đóng góp phần SQL và tham số của nhánh đó.

Ví dụ:

```xml
SELECT id, email, display_name
FROM customer
WHERE id = #{id}
<if test="email != null">
    AND email = #{email}
</if>
```

Nếu email null, SQL có một vị trí bind. Nếu email có giá trị, SQL có hai vị trí bind. MyBatis quản lý các vị trí theo SQL đã được tạo, không yêu cầu người dùng tự đếm rồi gọi setter JDBC.

Trong các ví dụ của bài, statement sử dụng kiểu prepared statement thông thường. Nếu tự thay `statementType` sang `STATEMENT`, không nên mặc nhiên kỳ vọng mọi cú pháp bind giữ nguyên cơ chế hoạt động. `CALLABLE` lại có yêu cầu riêng cho stored procedure và tham số IN/OUT.

## 3. Tên bên trong placeholder lấy từ đâu?

### 3.1. Tham số được đặt tên bằng @Param

```java
Customer findByEmail(@Param("email") String email);
```

XML dùng:

```xml
WHERE email = #{email}
```

Tên trong `@Param` là hợp đồng tường minh với SQL. Nếu annotation đổi thành `@Param("address")`, placeholder tương ứng phải đổi thành `#{address}`.

Với nhiều tham số, đặt tên rõ ràng giúp không phụ thuộc vào việc giữ tên tham số khi biên dịch hoặc những tên tổng quát do cơ chế tham số cung cấp:

```java
int updateDisplayName(
    @Param("id") long id,
    @Param("displayName") String displayName
);
```

```xml
UPDATE customer
SET display_name = #{displayName,jdbcType=VARCHAR}
WHERE id = #{id}
```

### 3.2. Một JavaBean làm đối tượng gốc

```java
int insert(Customer customer);
```

Với một bean thông thường không có `@Param`, truy cập trực tiếp các thuộc tính của nó:

```xml
VALUES (#{id}, #{email}, #{displayName,jdbcType=VARCHAR})
```

Không tự thêm tên biến Java thành `#{customer.email}` nếu đối tượng gốc không thực sự có lớp bọc hoặc thuộc tính `customer`.

Nếu đổi phương thức thành:

```java
int insert(@Param("customer") Customer customer);
```

thì đường dẫn có tên tường minh sẽ là:

```xml
VALUES (
    #{customer.id},
    #{customer.email},
    #{customer.displayName,jdbcType=VARCHAR}
)
```

### 3.3. Thuộc tính lồng nhau

Nếu bean gốc có đối tượng `contact` với thuộc tính `email`, có thể bind:

```xml
WHERE email = #{contact.email,jdbcType=VARCHAR}
```

Đường dẫn phải phản ánh mô hình đầu vào thực tế. Khi nhóm dữ liệu tùy chọn có thể vắng mặt, hãy xác định hợp đồng null và guard đối tượng cha trong những biểu thức SQL động liên quan.

Tên cột SQL và tên thuộc tính Java là hai phía khác nhau. `display_name = #{displayName}` là cách viết hợp lệ; không đổi placeholder thành `#{display_name}` chỉ vì DB dùng snake_case.

### 3.4. Tên không phải biểu thức tính toán tùy ý

Không dùng `#{price * quantity}` như một nơi thực thi biểu thức nghiệp vụ Java tùy ý. Phần chính của placeholder thông thường là tên/đường dẫn giá trị cùng các tùy chọn ánh xạ được hỗ trợ.

Nếu cần một giá trị đã tính, hãy chuẩn bị nó ở Java hoặc dùng cơ chế SQL động thích hợp, rồi bind bằng một tên rõ ràng. Nếu muốn DB thực hiện phép toán, viết phép toán trong SQL, chẳng hạn `stock = stock - #{quantity}`.

## 4. Cú pháp và các tùy chọn thường dùng

Dạng cơ bản:

```text
#{đườngDẫnThuộcTính}
```

Dạng bổ sung thông tin ánh xạ:

```xml
#{displayName,javaType=java.lang.String,jdbcType=VARCHAR}
```

| Thành phần | Vai trò |
| --- | --- |
| Đường dẫn thuộc tính | Chọn giá trị từ cấu trúc tham số |
| `javaType` | Làm rõ kiểu Java khi cần |
| `jdbcType` | Làm rõ kiểu JDBC, đặc biệt hữu ích khi bind null |
| `typeHandler` | Chọn handler chuyển đổi riêng cho parameter mapping đó |

Không phải mọi placeholder đều cần liệt kê tất cả tùy chọn. Khi thuộc tính có kiểu rõ ràng và handler phù hợp, dạng ngắn thường đủ.

Với `Map<String, Object>`, các giá trị null hoặc cấu trúc đầu vào thiếu thông tin kiểu tĩnh, khai báo kiểu tại vị trí quan trọng có thể giúp tránh suy luận mơ hồ.

`jdbcType=VARCHAR` phải là tên kiểu JDBC hợp lệ; nó không phải tên lớp Java, tên cột hoặc lời yêu cầu driver tự chuyển mọi dữ liệu thành chuỗi. Kiểu Java, handler và kiểu cột cần tương thích với nhau.

Nếu chỉ định `typeHandler`, phải bảo đảm handler đọc đúng kiểu Java và thực hiện cách bind phù hợp. Thêm handler riêng không làm SQL sai cú pháp trở thành hợp lệ.

## 5. Ví dụ hoàn chỉnh: lưu và tìm khách hàng

### 5.1. Bảng dữ liệu

```sql
CREATE TABLE customer (
    id BIGINT PRIMARY KEY,
    email VARCHAR(200) NOT NULL UNIQUE,
    display_name VARCHAR(200)
);
```

ID trong ví dụ do ứng dụng cung cấp để tập trung vào bind tham số. Cột `display_name` cho phép NULL; email bắt buộc có giá trị và không được trùng theo ràng buộc đã khai báo.

### 5.2. JavaBean

```java
package vn.example.customer;

public class Customer {
    private Long id;
    private String email;
    private String displayName;

    public Customer() {
    }

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public String getEmail() {
        return email;
    }

    public void setEmail(String email) {
        this.email = email;
    }

    public String getDisplayName() {
        return displayName;
    }

    public void setDisplayName(String displayName) {
        this.displayName = displayName;
    }
}
```

### 5.3. Interface Mapper

```java
package vn.example.customer;

import org.apache.ibatis.annotations.Param;

public interface CustomerMapper {
    int insert(Customer customer);

    Customer findByEmail(@Param("email") String email);

    int updateDisplayName(
        @Param("id") long id,
        @Param("displayName") String displayName
    );
}
```

### 5.4. Mapper XML

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
    PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
    "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="vn.example.customer.CustomerMapper">
    <resultMap id="customerResult" type="vn.example.customer.Customer">
        <id property="id" column="id" />
        <result property="email" column="email" />
        <result property="displayName" column="display_name" />
    </resultMap>

    <insert id="insert" parameterType="vn.example.customer.Customer">
        INSERT INTO customer (id, email, display_name)
        VALUES (
            #{id,jdbcType=BIGINT},
            #{email,jdbcType=VARCHAR},
            #{displayName,jdbcType=VARCHAR}
        )
    </insert>

    <select id="findByEmail" resultMap="customerResult">
        SELECT id, email, display_name
        FROM customer
        WHERE email = #{email,jdbcType=VARCHAR}
    </select>

    <update id="updateDisplayName">
        UPDATE customer
        SET display_name = #{displayName,jdbcType=VARCHAR}
        WHERE id = #{id,jdbcType=BIGINT}
    </update>
</mapper>
```

`parameterType` trong insert mô tả bean đầu vào, không tạo một biến tên `customer`. Hai statement dùng `@Param` dựa trên cấu trúc tên tham số tương ứng; chúng không cần khai báo `parameterType` chỉ để SQL có thể đọc giá trị.

`resultMap` chịu trách nhiệm chiều đọc dữ liệu về Java. Nó không đặt tên lại các placeholder đầu vào và không thay thế `@Param`.

### 5.5. Lời gọi sử dụng dấu nháy trong dữ liệu

Đoạn sau giả định factory đã kết nối DB, nạp Mapper và dùng cơ chế thực thi cho phép kiểm tra số dòng ngay, chẳng hạn `SIMPLE`:

```java
Customer customer = new Customer();
customer.setId(101L);
customer.setEmail("o'hara@example.test");
customer.setDisplayName("O'Hara");

try (SqlSession session = factory.openSession(false)) {
    try {
        CustomerMapper mapper = session.getMapper(CustomerMapper.class);

        if (mapper.insert(customer) != 1) {
            throw new IllegalStateException("Không thêm được khách hàng");
        }

        Customer found = mapper.findByEmail("o'hara@example.test");
        if (found == null || !customer.getEmail().equals(found.getEmail())) {
            throw new IllegalStateException("Kết quả tìm kiếm không đúng");
        }

        if (mapper.updateDisplayName(101L, null) != 1) {
            throw new IllegalStateException("Không cập nhật được khách hàng");
        }

        session.commit();
    } catch (RuntimeException ex) {
        session.rollback();
        throw ex;
    }
}
```

`SqlSession` được import từ `org.apache.ibatis.session`; các kiểu còn lại theo package ví dụ. Trong hệ thống thật, cần validation đầu vào phù hợp trước khi gọi Mapper.

Không có bước tự thêm dấu nháy hoặc escape email ở Java. Giá trị null khi đổi tên được bind theo `VARCHAR` và cột cho phép nhận NULL.

Ví dụ dùng MyBatis trực tiếp với giao dịch do ứng dụng quản lý. Khi tích hợp Spring, hãy dùng cơ chế session và transaction manager của bộ tích hợp thay vì tự chèn thao tác commit vào Mapper đang tham gia giao dịch Spring.

## 6. Null: bind dữ liệu và điều kiện SQL là hai việc khác nhau

### 6.1. Bind null cho một cột

```xml
SET display_name = #{displayName,jdbcType=VARCHAR}
```

Nếu `displayName` là null, MyBatis sử dụng đường xử lý bind null phù hợp. Với handler dựa trên `BaseTypeHandler`, đường bind null khác với `setNonNullParameter` dành cho giá trị không null.

Khai báo `jdbcType` tại tham số có thể null giúp xác định kiểu JDBC rõ ràng. Tuy nhiên, cột `NOT NULL` vẫn có thể từ chối dữ liệu; kiểu bind đúng không vô hiệu hóa ràng buộc DB.

Không thay null bằng chuỗi `"null"` trừ khi nghiệp vụ thật sự muốn lưu bốn ký tự đó. SQL NULL, chuỗi rỗng và chuỗi `"null"` là các trạng thái khác nhau.

### 6.2. Bind null không biến dấu bằng thành IS NULL

```xml
WHERE display_name = #{displayName,jdbcType=VARCHAR}
```

Khi tham số là null, biểu thức này vẫn là phép so sánh với SQL NULL qua một tham số; nó không tự chuyển thành `display_name IS NULL`. Trong mệnh đề WHERE thông thường, phép so sánh đó không chọn các dòng NULL như người viết có thể dự định.

Nếu hợp đồng muốn null nghĩa là tìm cột NULL, cần tạo cấu trúc SQL phù hợp:

```xml
<choose>
    <when test="displayName == null">
        WHERE display_name IS NULL
    </when>
    <otherwise>
        WHERE display_name = #{displayName,jdbcType=VARCHAR}
    </otherwise>
</choose>
```

Đoạn này dành cho một statement tìm theo displayName có tham số tương ứng; nó không phải phần thay thế của `findByEmail` trong Mapper chính.

Một hợp đồng khác có thể quy định null là bỏ điều kiện lọc. Hai hợp đồng tạo hai truy vấn khác nhau, nên cần quyết định trước khi viết SQL động.

## 7. Không đặt dấu nháy quanh placeholder bind

Đúng:

```xml
WHERE email = #{email}
```

Sai với ý định bind chuỗi thông thường:

```xml
WHERE email = '#{email}'
```

MyBatis vẫn phân tích biểu thức placeholder, nhưng dấu nháy ngoài làm dấu hỏi nằm trong literal SQL. Driver có thể không xem nó là vị trí tham số, dẫn tới lỗi số lượng/vị trí bind hoặc kết quả không như dự định.

Tương tự, không viết:

```xml
WHERE display_name LIKE '%#{keyword}%'
```

Cách đơn giản là chuẩn bị toàn bộ pattern rồi bind:

```java
String pattern = keyword + "%";
```

```xml
WHERE display_name LIKE #{pattern,jdbcType=VARCHAR}
```

Đây là ví dụ riêng, cần tham số tên `pattern`. Kiểm tra keyword null và chính sách tìm kiếm trước khi tạo pattern.

Bind không loại bỏ ý nghĩa wildcard của `%` và `_` trong LIKE. Nếu yêu cầu tìm ký tự literal, cần escape theo DB và dùng mệnh đề ESCAPE thích hợp. Đây là vấn đề ý nghĩa tìm kiếm, khác với bảo vệ ranh giới cú pháp SQL.

## 8. Placeholder không thay thế tên bảng, tên cột hoặc từ khóa

`#{...}` biểu diễn giá trị tại các vị trí SQL cho phép tham số. Nó không phải cơ chế thay mọi phần của ngôn ngữ SQL.

| Cách viết | Vì sao không thực hiện ý định? |
| --- | --- |
| `FROM #{tableName}` | Placeholder không phải tên bảng |
| `ORDER BY #{columnName}` | Bind một giá trị không tự chọn cột có tên tương ứng |
| `ORDER BY id #{direction}` | Placeholder không thay từ khóa ASC hoặc DESC |
| `WHERE #{condition}` | Một giá trị bind không tự trở thành cả biểu thức điều kiện |

Với lựa chọn sắp xếp, có thể tạo những nhánh cấu trúc SQL đã viết sẵn:

```xml
ORDER BY
<choose>
    <when test="sortKey == 'email'">
        email ASC, id ASC
    </when>
    <otherwise>
        id ASC
    </otherwise>
</choose>
```

Nếu thật sự cần chèn identifier bằng `${...}`, phải ánh xạ lựa chọn sang tập identifier được kiểm soát, không truyền nguyên văn đầu vào không tin cậy. Không chuyển toàn bộ truy vấn sang `${...}` chỉ vì một vị trí cấu trúc không thể dùng bind.

Ở vị trí dữ liệu như `WHERE id = #{id}` hoặc `SET display_name = #{displayName}`, tiếp tục dùng bind như bình thường.

## 9. Một placeholder không đại diện cả danh sách IN

Giả sử cần tìm theo các ID `101`, `102`, `103`. Không truyền chuỗi CSV rồi kỳ vọng:

```xml
WHERE id IN (#{ids})
```

tự mở rộng thành ba giá trị số. Một placeholder thông thường biểu diễn một giá trị bind, không phải một danh sách cú pháp SQL.

Với collection, dùng `<foreach>` để tạo số vị trí phù hợp:

```xml
WHERE id IN
<foreach collection="ids" item="item" open="(" separator="," close=")">
    #{item,jdbcType=BIGINT}
</foreach>
```

Phương thức cho tình huống này có thể nhận:

```java
List<Customer> findByIds(@Param("ids") List<Long> ids);
```

Đó là phần mở rộng riêng, cần statement, result mapping và import `List` tương ứng. Với ba ID, SQL có dạng `WHERE id IN (?, ?, ?)` và ba giá trị bind.

Phải xác định hành vi cho danh sách rỗng hoặc null. Có thể trả danh sách rỗng trước khi gọi Mapper; không để việc bỏ mất điều kiện IN vô tình biến thành truy vấn toàn bảng. Với danh sách rất lớn, còn phải xem giới hạn tham số và chiến lược truy vấn của DB.

## 10. Cùng giá trị xuất hiện nhiều lần và thứ tự bind

Một tham số có thể được dùng ở nhiều vị trí:

```xml
WHERE email = #{text}
   OR display_name = #{text}
```

SQL tương ứng có hai dấu hỏi:

```sql
WHERE email = ? OR display_name = ?
```

Giá trị `text` được bind cho từng vị trí. Không cần tạo hai trường Java khác nhau chỉ vì câu SQL tham chiếu cùng một dữ liệu hai lần.

Ngược lại, thứ tự field trong JavaBean hoặc thứ tự khai báo tham số trong interface không phải lý do để tự đoán vị trí JDBC. Parameter mappings được xây dựng theo câu SQL cụ thể của lần gọi.

Khi kiểm tra lỗi, xem SQL đã tạo và cấu trúc tên tham số. Không tự thêm dấu hỏi vào XML để bù cho một placeholder bị viết sai mà không cung cấp mapping tương ứng.

## 11. TypeHandler, prepared statement và những điều không tự được bảo đảm

### 11.1. Chuyển kiểu là một phần của bind

MyBatis chọn handler dựa trên thông tin kiểu và ánh xạ phù hợp. Một enum lưu bằng mã, một kiểu domain hoặc giá trị ngày giờ đặc thù có thể cần handler riêng hoặc cấu hình rõ ràng.

Nếu lỗi kiểu xảy ra, hãy kiểm tra kiểu thuộc tính Java, `jdbcType`, handler và kiểu cột. Dùng `${...}` để né lỗi bind làm thay đổi cơ chế thực thi và có thể tạo thêm lỗi, thay vì sửa nguyên nhân chuyển kiểu.

### 11.2. Bind không bảo đảm cùng một statement vật lý được dùng mãi

Cùng hình dạng SQL với các giá trị khác nhau tạo điều kiện cho những cơ chế tái sử dụng thích hợp. Tuy nhiên, việc statement, server-side prepared statement hoặc kế hoạch thực thi được tái sử dụng đến đâu còn phụ thuộc Executor, driver, pool và DB.

Không kết luận `#{...}` tự bảo đảm một lần prepare cho cả ứng dụng. Cũng không kết luận mọi đầu vào đều tạo cùng SQL nếu có SQL động, danh sách IN hoặc cấu trúc tùy chọn.

### 11.3. Bind không quyết định commit hoặc số dòng hợp lệ

Một update bind đúng vẫn có thể tác động `0` dòng vì điều kiện không khớp. Việc đó không luôn là lỗi JDBC, nhưng có thể là thất bại nghiệp vụ cần xử lý.

Với `BATCH`, giá trị trả về tức thời từ lời gọi update chưa phải số dòng thực tế của từng lệnh. Cần xử lý kết quả sau flush theo chiến lược batch và khả năng driver. Đặc điểm bind không làm mất khác biệt này.

Các thao tác bind và thực thi cũng không tự tạo ranh giới giao dịch nghiệp vụ. Commit, rollback và phối hợp nhiều câu ghi phải được quản lý theo cơ chế ứng dụng sử dụng.

### 11.4. Bind không thay thế xác thực và phân quyền

`WHERE tenant_id = #{tenantId}` vẫn có thể đọc dữ liệu không được phép nếu service nhận tenant tùy ý từ người dùng. Placeholder bảo vệ cách truyền giá trị vào cú pháp SQL; ứng dụng vẫn cần xác định người gọi được phép sử dụng giá trị đó hay không.

## 12. Quan sát và kiểm thử

### 12.1. Đọc SQL cùng thông tin tham số

Một dạng quan sát về mặt khái niệm:

```text
SQL: SELECT id, email, display_name FROM customer WHERE email = ?
Tham số: o'hara@example.test, kiểu chuỗi
```

Định dạng log thực tế tùy thư viện logging và driver/proxy. Một số công cụ hiển thị SQL đã ghép giá trị phục vụ đọc log, nên không dùng một dòng hiển thị làm bằng chứng duy nhất về cơ chế bind.

Không ghi mật khẩu, token hoặc dữ liệu cá nhân không cần thiết vào log. Với bài thực hành, chọn dữ liệu mẫu có chủ đích để theo dõi tham số.

### 12.2. Những trường hợp kiểm thử có ý nghĩa

| Tình huống | Điều cần xác nhận |
| --- | --- |
| Chuỗi bình thường | Tìm/ghi đúng dữ liệu |
| Chuỗi có dấu nháy | Vẫn là một giá trị, không làm đổi cấu trúc điều kiện |
| Chuỗi Unicode | Dữ liệu được lưu và đọc đúng theo DB/driver/encoding |
| displayName null | SQL NULL được bind đúng và cột cho phép nhận |
| Điều kiện bằng null | Hợp đồng IS NULL hoặc bỏ điều kiện được xử lý rõ ràng |
| Sai tên @Param | Lỗi được xác định là lỗi hợp đồng tên tham số |
| Danh sách ID rỗng | Không tạo SQL sai hoặc lấy toàn bộ dữ liệu ngoài ý định |
| Update không khớp ID | Số dòng 0 được diễn giải đúng theo nghiệp vụ |

Kiểm tra qua DB/driver thích hợp giúp xác nhận cú pháp SQL, kiểu bind và dữ liệu thực tế. Mock Mapper không chứng minh placeholder trong XML đã được MyBatis xử lý đúng.

Với thao tác ghi, nên có kiểm tra sau commit bằng session hoặc kết nối độc lập, đồng thời kiểm tra rollback khi xảy ra lỗi. Một đối tượng Java đang giữ đúng giá trị không chứng minh dữ liệu đã lưu thành công.

## 13. Các lỗi thường gặp

| Dấu hiệu | Điểm cần kiểm tra |
| --- | --- |
| Không tìm thấy tham số email | @Param hoặc cấu trúc bean/map có đúng tên không? |
| Không có thuộc tính customer | Có thêm sai tiền tố tên biến Java cho bean gốc không? |
| Lỗi vị trí tham số JDBC | Placeholder có bị đặt trong dấu nháy hoặc SQL tạo ra không khớp mappings không? |
| Lỗi kiểu khi truyền null | jdbcType, handler và ràng buộc cột |
| Truy vấn không tìm thấy các dòng NULL | Đang dùng dấu bằng thay vì IS NULL theo hợp đồng mong muốn |
| ORDER BY không chọn đúng cột | Dùng bind giá trị cho identifier |
| IN nhận một chuỗi thay vì nhiều ID | Cần collection và foreach thay cho CSV trong một placeholder |
| Đúng trong source nhưng sai ở runtime | XML thực tế được nạp, filtering và factory đang sử dụng |

Hãy đọc nguyên nhân gốc của ngoại lệ và đối chiếu SQL cụ thể của lần gọi. Một lỗi tên tham số, một lỗi kiểu JDBC và một lỗi cú pháp SQL cần các cách sửa khác nhau.

## 14. Bài tập tự kiểm tra

### Bài 1 — Giải thích phép bind

Mapper có `WHERE email = #{email}` và đầu vào chứa dấu nháy. Vì sao không cần tự thêm nháy quanh placeholder hoặc thay dấu nháy trong Java?

**Hướng trả lời:** giá trị được bind riêng qua JDBC. Dấu nháy nằm trong dữ liệu, không được ghép thành cấu trúc SQL bằng mã ứng dụng.

### Bài 2 — Sửa lỗi chuỗi

Sửa `WHERE display_name = '#{name}'` cho phương thức có `@Param("name") String value`.

**Hướng trả lời:** dùng `WHERE display_name = #{name}`. Placeholder lấy tên từ `@Param`, không lấy tên biến `value` và không cần dấu nháy ngoài.

### Bài 3 — Xác định ý nghĩa null

Một chức năng muốn tìm khách hàng chưa có tên hiển thị. Truyền null vào `WHERE display_name = #{displayName}` có tự tìm đúng những dòng đó không?

**Hướng trả lời:** không. Cần cấu trúc `display_name IS NULL` khi hợp đồng tìm kiếm yêu cầu như vậy; bind null không tự đổi toán tử SQL.

### Bài 4 — Chọn cột sắp xếp

Vì sao `ORDER BY #{column}` không phải giải pháp chọn tên cột an toàn và đúng ý nghĩa?

**Hướng trả lời:** bind biểu diễn giá trị chứ không chọn identifier. Cần nhánh SQL cố định hoặc ánh xạ từ tập lựa chọn được kiểm soát sang identifier phù hợp.

### Bài 5 — Đếm vị trí tham số

SQL có `WHERE email = #{text} OR display_name = #{text}`. Có bao nhiêu vị trí bind và cần bao nhiêu thuộc tính Java tên khác nhau?

**Hướng trả lời:** hai vị trí bind, nhưng chỉ cần một giá trị tên `text` được dùng ở cả hai nơi.

## 15. Điểm cần ghi nhớ

`#{...}` diễn đạt một giá trị cần được MyBatis lấy từ cấu trúc tham số và bind vào câu lệnh JDBC. Nó giữ dữ liệu tách khỏi cấu trúc SQL, phối hợp với TypeHandler để chuyển kiểu và không cần được bọc trong nháy đơn.

Hãy dùng placeholder cho **giá trị**, giữ tên bảng/cột và những nhánh cấu trúc trong phạm vi kiểm soát, đồng thời định nghĩa rõ null và kiểu dữ liệu. Khi đọc đúng tên tham số và kiểm tra cả SQL lẫn giá trị bind, bạn có nền tảng vững để viết Mapper nhất quán và kiểm thử truy cập dữ liệu có ý nghĩa.
