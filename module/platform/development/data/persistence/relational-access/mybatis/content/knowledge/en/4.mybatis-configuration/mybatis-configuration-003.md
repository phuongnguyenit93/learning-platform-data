# Phân biệt placeholder cấu hình với tham số của câu lệnh SQL

## Mục tiêu bài học

Trong MyBatis, `${...}` có thể xuất hiện trong cấu hình kết nối và trong nội dung Mapper, còn `#{...}` thường được dùng trong câu SQL. Chỉ nhớ hình dạng dấu ngoặc là chưa đủ: cần xác định **biến được lấy từ đâu, được xử lý lúc nào và được đưa vào SQL bằng cách nào**.

Trong chương **Cấu hình** của module **MYBATIS**, bài này giúp bạn tách bạch biến phục vụ khởi tạo ứng dụng với dữ liệu đầu vào của từng truy vấn. Phân biệt đúng hai nhóm này giúp ứng dụng Java giữ quyền chủ động viết SQL, đồng thời ánh xạ tham số và kết quả nhất quán. Đây là nền tảng trước khi mở rộng sang Mapper, SQL động, `TypeHandler`, giao dịch, cache, batch và tích hợp Spring Boot.

Sau bài học, bạn có thể:

- Nhận diện placeholder cấu hình và tham số nghiệp vụ trong một Mapper.
- Giải thích khác biệt giữa thay thế văn bản và bind giá trị JDBC.
- Tránh ghép đầu vào không tin cậy trực tiếp vào SQL.
- Xử lý đúng tên bảng, tên cột, sắp xếp, LIKE và danh sách IN.
- Phát hiện trường hợp biến cấu hình thay thế sớm một biểu thức dự định dùng ở thời điểm gọi Mapper.

## 1. Ba cơ chế cần phân biệt

Hai ký hiệu thường gặp thực tế liên quan đến ba cơ chế:

| Cơ chế | Ví dụ | Nguồn giá trị | Thời điểm chính | Kết quả |
| --- | --- | --- | --- | --- |
| Placeholder cấu hình | `${db.url}` trong cấu hình DataSource | Properties của cấu hình MyBatis | Khi đọc và xây dựng cấu hình | Văn bản cấu hình sau thay thế |
| Bind tham số SQL | `WHERE id = #{id}` | Tham số của lần gọi Mapper | Tạo và thực thi câu lệnh cho lần gọi | Placeholder JDBC và giá trị bind riêng |
| Chèn văn bản SQL động | `ORDER BY ${sortColumn}` | Ngữ cảnh tham số của SQL động, nếu biểu thức còn ở thời điểm chạy | Khi dựng SQL của lần gọi | Văn bản SQL chứa trực tiếp giá trị được chèn |

Điểm dễ nhầm là `${...}` xuất hiện ở cả hàng đầu và hàng cuối. Ý nghĩa cụ thể phụ thuộc ngữ cảnh xử lý, không chỉ phụ thuộc ký hiệu.

`#{...}` có vai trò bind giá trị trong SQL của MyBatis. Viết `#{db.url}` trong cấu hình DataSource không biến nó thành cách đọc cấu hình; ở vị trí đó nó không được cơ chế bind SQL xử lý.

## 2. Placeholder cấu hình: chuẩn bị ứng dụng trước khi truy vấn

### 2.1. Ví dụ trong mybatis-config.xml

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE configuration
    PUBLIC "-//mybatis.org//DTD Config 3.0//EN"
    "https://mybatis.org/dtd/mybatis-3-config.dtd">
<configuration>
    <properties>
        <property name="app.schema" value="app_local" />
    </properties>

    <environments default="local">
        <environment id="local">
            <transactionManager type="JDBC" />
            <dataSource type="POOLED">
                <property name="driver" value="${db.driver}" />
                <property name="url" value="${db.url}" />
                <property name="username" value="${db.username}" />
                <property name="password" value="${db.password}" />
            </dataSource>
        </environment>
    </environments>

    <mappers>
        <mapper resource="example/customer/CustomerMapper.xml" />
    </mappers>
</configuration>
```

Ở đây `${db.url}` là chỗ trống để điền URL kết nối trước khi ứng dụng sử dụng nguồn dữ liệu. Nó không phải tham số của phương thức tìm khách hàng và không được truyền vào DB qua `PreparedStatement.setString()`.

Giả sử mã bootstrap chuẩn bị properties như sau:

```java
Properties properties = new Properties();
properties.setProperty("db.driver", "org.postgresql.Driver");
properties.setProperty("db.url", requireEnv("DB_URL"));
properties.setProperty("db.username", requireEnv("DB_USER"));
properties.setProperty("db.password", requireEnv("DB_PASSWORD"));

try (Reader reader = Resources.getResourceAsReader("mybatis-config.xml")) {
    SqlSessionFactory factory = new SqlSessionFactoryBuilder()
        .build(reader, "local", properties);
    // Lưu factory vào thành phần quản lý vòng đời ứng dụng để dùng lại.
}
```

Các import thuộc `java.util`, `java.io`, `org.apache.ibatis.io` và `org.apache.ibatis.session`. Hàm đọc biến môi trường có thể đặt trong lớp bootstrap:

```java
private static String requireEnv(String name) {
    String value = System.getenv(name);
    if (value == null || value.trim().isEmpty()) {
        throw new IllegalStateException("Thiếu biến môi trường: " + name);
    }
    return value;
}
```

Ví dụ chọn PostgreSQL để thống nhất với cú pháp phân trang ở phần sau; cần có JDBC driver và DB phù hợp. Hàm kiểm tra này giả định các giá trị kết nối bắt buộc đều không rỗng theo chính sách của ví dụ. Hệ thống cho phép trường rỗng cần kiểm tra riêng từng khóa.

MyBatis không tự đưa toàn bộ biến môi trường hệ điều hành vào properties chỉ vì chúng được viết bên trong `${...}`. Mã Java hoặc framework quản lý cấu hình phải cung cấp giá trị đó.

### 2.2. Độ ưu tiên của properties

Nếu cùng một khóa tồn tại ở nhiều nguồn, thứ tự xử lý thông thường là:

1. Giá trị khai báo trong thân phần tử `<properties>`.
2. Giá trị đọc từ tài nguyên `resource` hoặc `url` của phần tử đó, ghi đè khóa trùng.
3. Properties truyền vào phương thức build, ghi đè các nguồn trước.

Ví dụ XML khai báo `app.schema=app_local`, còn mã bootstrap truyền `app.schema=app_test`, thì cấu hình cuối cùng sử dụng `app_test` cho khóa đó.

Không khai báo đồng thời `resource` và `url` trên cùng phần tử properties. Nếu sử dụng tài nguyên properties ngoài, cần bảo đảm nó thực sự được nạp và có trên classpath hoặc địa chỉ được cấu hình.

### 2.3. Tác động của thay đổi cấu hình

Giá trị được thay thế khi đọc cấu hình không tự thay đổi theo từng lần gọi Mapper. Đổi một biến môi trường sau khi factory đã được dựng không làm SQL đã phân tích tự chuyển sang schema mới.

Tương tự, sửa một đối tượng properties mà mã ứng dụng đang giữ không phải cơ chế cấu hình lại an toàn một factory đang phục vụ truy vấn. Cấu hình nên được chuẩn bị đầy đủ trước khi công bố factory cho ứng dụng.

## 3. Tham số SQL: dữ liệu của từng lần gọi Mapper

### 3.1. Mapper nhận tham số nghiệp vụ

```java
package example.customer;

import java.util.List;
import org.apache.ibatis.annotations.Param;

public interface CustomerMapper {
    Customer findById(@Param("id") long id);

    List<Customer> findByEmailPattern(@Param("pattern") String pattern);

    List<Customer> findPage(
        @Param("sortKey") String sortKey,
        @Param("limit") int limit,
        @Param("offset") int offset
    );
}
```

Trong ví dụ, `Customer` là JavaBean có constructor không tham số, getter/setter và các thuộc tính `Long id`, `String email`, `String displayName`. Dữ liệu SQL cần ánh xạ rõ về các thuộc tính này.

`@Param` xác định tên truy cập trong Mapper. Tên `id` ở đây thuộc lần gọi Mapper, khác với các khóa cấu hình như `db.url` hoặc `app.schema`.

### 3.2. Bind một ID

Trong Mapper XML:

```xml
<select id="findById" resultMap="customerResult">
    SELECT id, email, display_name
    FROM ${app.schema}.customer
    WHERE id = #{id}
</select>
```

Giả sử `app.schema` đã được thay thành `app_local` khi nạp Mapper và ứng dụng gọi `findById(101L)`. SQL dùng cho prepared statement có hình dạng:

```sql
SELECT id, email, display_name
FROM app_local.customer
WHERE id = ?
```

Giá trị `101L` được bind riêng vào vị trí tham số. Những giá trị khác nhau có thể đi cùng hình dạng SQL đó:

```text
Lần gọi 1: SQL có dấu ?, tham số id = 101
Lần gọi 2: SQL có dấu ?, tham số id = 205
```

Kiểu dữ liệu cụ thể và cách gọi setter JDBC được MyBatis phối hợp với `TypeHandler`. `#{...}` không đơn giản là phép thêm dấu nháy quanh chuỗi đầu vào.

### 3.3. Tham số null và kiểu JDBC

Với một cột hoặc thao tác có thể nhận giá trị rỗng, cú pháp có thể bổ sung kiểu JDBC phù hợp:

```xml
UPDATE ${app.schema}.customer
SET display_name = #{displayName,jdbcType=VARCHAR}
WHERE id = #{id}
```

Đoạn này giả định phương thức tương ứng có các tham số mang tên `displayName` và `id`; nó là ví dụ riêng về bind, chưa thêm vào interface ở trên.

Khai báo kiểu cần phù hợp với cột và driver, đặc biệt khi bind `null`. Không chuyển sang `${displayName}` để né lỗi kiểu: cách đó đổi từ bind dữ liệu sang chèn văn bản SQL, không sửa nguyên nhân ánh xạ kiểu.

## 4. `${...}` trong SQL động là chèn văn bản

### 4.1. Một thay đổi ký hiệu làm thay đổi cơ chế

So sánh:

```xml
<!-- Bind giá trị đầu vào. -->
WHERE email = #{email}
```

```xml
<!-- Không dùng với đầu vào không tin cậy. -->
WHERE email = '${email}'
```

Ở biến thể thứ hai, nếu `${email}` được xử lý như biểu thức SQL động tại thời điểm gọi Mapper, văn bản trả về được đặt trực tiếp vào câu SQL. MyBatis không tự chuyển nội dung đó thành một giá trị JDBC an toàn.

Ví dụ một chuỗi chứa dấu nháy và biểu thức SQL có thể phá vỡ điều kiện dự định. Việc thêm nháy đơn bên ngoài `${email}` không tạo ra ranh giới dữ liệu như prepared statement.

Với `#{email}`, cùng chuỗi đầu vào được bind như một giá trị tìm kiếm. Nội dung của giá trị không tự trở thành toán tử hoặc cấu trúc SQL.

### 4.2. Không thêm nháy quanh placeholder bind

Viết đúng:

```xml
WHERE email = #{email}
```

Không viết:

```xml
WHERE email = '#{email}'
```

MyBatis xử lý `#{email}` thành placeholder JDBC, nhưng dấu nháy ở câu thứ hai đặt dấu hỏi vào literal SQL. Điều này có thể gây sai số lượng tham số hoặc lỗi bind; không phải cách truyền một chuỗi.

Tương tự, viết `WHERE id = #{id}` cho số. Không cần chọn cách tự ghép chuỗi khác nhau theo kiểu dữ liệu.

### 4.3. Bind tham số không thay thế kiểm tra nghiệp vụ

Một câu `WHERE tenant_id = #{tenantId}` vẫn có thể truy cập dữ liệu không được phép nếu ứng dụng cho người dùng tự chọn tenant tùy ý. Prepared statement bảo vệ ranh giới cú pháp giữa dữ liệu và SQL; việc xác thực, phân quyền và kiểm tra giá trị vẫn thuộc ứng dụng.

Đối với phân trang, cần kiểm tra `limit` trong khoảng cho phép và `offset` không âm. Bind đúng cách không ngăn một yêu cầu cố tình lấy lượng dữ liệu quá lớn.

## 5. Cùng `${...}` nhưng có hai thời điểm xử lý

### 5.1. Placeholder cấu hình cũng có thể xuất hiện trong Mapper XML

Câu SQL sau kết hợp hai cơ chế hợp lệ:

```xml
SELECT id, email, display_name
FROM ${app.schema}.customer
WHERE id = #{id}
```

Luồng xử lý:

```mermaid
flowchart TD
    A[Properties: app.schema = app_local] --> B[Nạp Mapper XML]
    B --> C[Thay placeholder cấu hình]
    C --> D[SQL còn WHERE id = # id trong cú pháp bind]
    E[Lời gọi Mapper: id = 101] --> F[Dựng SQL cho lần gọi]
    D --> F
    F --> G[SQL chứa dấu hỏi và parameter mappings]
    G --> H[Bind 101 qua JDBC]
    H --> I[DB thực thi]
```

Nhãn trong sơ đồ diễn đạt cơ chế; cú pháp bind thực tế vẫn là `#{id}` như trong code. Schema là lựa chọn triển khai đã xác định, còn ID là dữ liệu thay đổi ở từng lần gọi.

Nếu cho phép cấu hình schema, chỉ nhận các tên đã được kiểm soát và phù hợp với DB. Thay thế cấu hình vẫn là thay văn bản; nó không tự thêm quoting hoặc xác nhận một identifier SQL hợp lệ.

### 5.2. Trùng tên biến có thể làm thay thế xảy ra sớm

Giả sử properties chứa:

```properties
sortColumn=id
```

Mapper XML lại có:

```xml
ORDER BY ${sortColumn}
```

Nếu property này được áp dụng khi đọc Mapper, biểu thức có thể đã bị thay thành `ORDER BY id` trước lần gọi Mapper đầu tiên. Tham số `sortColumn` truyền từ Java sau đó không còn vị trí `${sortColumn}` để tác động như người viết dự định.

Đây là lý do không dùng chung các tên ngắn, mơ hồ cho biến cấu hình và biến của SQL động. Một quy ước dễ theo dõi là:

- Cấu hình: `db.url`, `db.username`, `app.schema`.
- Đầu vào Mapper: `id`, `pattern`, `sortKey`, `limit`, `offset`.

Quy ước tên chỉ giảm nhầm lẫn. Dữ liệu nghiệp vụ vẫn nên được bind bằng `#{...}`, và cấu trúc SQL vẫn cần được lựa chọn có kiểm soát.

### 5.3. Placeholder chưa được giải quyết không phải bằng chứng đã thành tham số

Nếu thiếu `db.url`, không nên giả định MyBatis sẽ tự tìm một tham số Mapper có tên tương ứng. Vị trí DataSource không đi qua cơ chế SQL động của Mapper; giá trị cấu hình chưa hợp lệ có thể dẫn tới lỗi khởi tạo hoặc lỗi lấy connection.

Trong Mapper XML, một `${...}` chưa được thay ở giai đoạn đọc có thể đi tiếp vào cơ chế SQL động và được đánh giá theo ngữ cảnh đầu vào, tùy vị trí và cách tạo SQL. Không dùng việc cố tình bỏ sót property làm cơ chế chọn thời điểm thay thế.

Hãy kiểm tra đầy đủ khóa cấu hình bắt buộc trước build, và dùng cú pháp rõ ràng cho tham số nghiệp vụ.

## 6. Tên bảng, tên cột và ORDER BY không phải giá trị bind

### 6.1. Vì sao không viết FROM #{tableName}?

Placeholder JDBC biểu diễn giá trị trong các vị trí được SQL cho phép. Nó không thay thế tùy ý tên bảng, tên cột, từ khóa hoặc chiều sắp xếp.

```xml
<!-- Không phải cách chọn bảng bằng tham số. -->
SELECT id FROM #{tableName}
```

Câu này tạo SQL có dấu hỏi ở vị trí tên bảng, thường không hợp lệ.

Tương tự:

```xml
ORDER BY #{sortColumn}
```

Không có nghĩa “sắp xếp theo cột có tên nằm trong tham số”. Tùy DB, câu lệnh có thể bị từ chối hoặc được hiểu theo biểu thức giá trị, nhưng không thực hiện ý định chọn identifier.

### 6.2. Chọn từ các mảnh SQL cố định

Với vài lựa chọn sắp xếp, có thể dùng `<choose>` để ứng dụng chỉ tạo ra những mảnh SQL đã viết sẵn:

```xml
ORDER BY
<choose>
    <when test="sortKey == 'name'">
        display_name ASC, id ASC
    </when>
    <otherwise>
        id ASC
    </otherwise>
</choose>
```

`sortKey` là dữ liệu điều khiển lựa chọn nhánh, không được chèn trực tiếp làm văn bản SQL. Đầu vào không khớp nhánh đã khai báo sẽ đi vào lựa chọn mặc định trong ví dụ.

Nếu yêu cầu nghiệp vụ cần báo lỗi với khóa lạ, kiểm tra ở service trước khi gọi Mapper thay vì âm thầm sử dụng mặc định. Khi cho phép cả chiều tăng/giảm, cũng chọn từ những từ khóa cố định.

### 6.3. Nếu thực sự cần chèn identifier

Một số tình huống cần tên bảng hoặc cột động mà không tiện khai báo từng nhánh. Khi đó giá trị chèn phải được ánh xạ từ danh sách cho phép do ứng dụng kiểm soát, ví dụ enum hoặc bảng ánh xạ khóa sang identifier cố định.

```java
String column;
switch (requestedSort) {
    case "name":
        column = "display_name";
        break;
    case "id":
        column = "id";
        break;
    default:
        throw new IllegalArgumentException("Khóa sắp xếp không hợp lệ");
}
```

Chỉ giá trị `column` đã được lựa chọn từ tập cố định mới có thể được cân nhắc đưa vào vị trí `${sortColumn}` của một Mapper được thiết kế cho việc đó. Không chuyển nguyên `requestedSort` sang Mapper, không chỉ kiểm tra “khác null”, và không coi việc xóa vài ký tự là giải pháp tổng quát.

Với tên schema cấu hình trong bài, có thể kiểm soát tương tự bằng tập schema triển khai được phép, chẳng hạn `app_local` và `app_test`. Không dùng tham số từ request để ghi đè schema lúc bootstrap.

## 7. Ví dụ Mapper XML đầy đủ

Ví dụ dưới đây dùng bảng PostgreSQL có các cột `id BIGINT`, `email VARCHAR` và `display_name VARCHAR` trong schema `app_local`. Schema và dữ liệu mẫu cần được tạo ở DB thử nghiệm trước khi truy vấn.

```sql
CREATE SCHEMA app_local;

CREATE TABLE app_local.customer (
    id BIGINT PRIMARY KEY,
    email VARCHAR(200) NOT NULL,
    display_name VARCHAR(200) NOT NULL
);

INSERT INTO app_local.customer (id, email, display_name)
VALUES (101, 'an@example.test', 'An');
```

Tài nguyên `example/customer/CustomerMapper.xml` dùng cùng interface đã giới thiệu:

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
    PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
    "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="example.customer.CustomerMapper">
    <resultMap id="customerResult" type="example.customer.Customer">
        <id property="id" column="id" />
        <result property="email" column="email" />
        <result property="displayName" column="display_name" />
    </resultMap>

    <select id="findById" resultMap="customerResult">
        SELECT id, email, display_name
        FROM ${app.schema}.customer
        WHERE id = #{id}
    </select>

    <select id="findByEmailPattern" resultMap="customerResult">
        SELECT id, email, display_name
        FROM ${app.schema}.customer
        WHERE email LIKE #{pattern}
        ORDER BY id
    </select>

    <select id="findPage" resultMap="customerResult">
        SELECT id, email, display_name
        FROM ${app.schema}.customer
        ORDER BY
        <choose>
            <when test="sortKey == 'name'">
                display_name ASC, id ASC
            </when>
            <otherwise>
                id ASC
            </otherwise>
        </choose>
        LIMIT #{limit} OFFSET #{offset}
    </select>
</mapper>
```

Mỗi cơ chế có một vai trò rõ ràng:

- `${app.schema}` là lựa chọn cấu hình triển khai được thay khi nạp Mapper XML.
- `#{id}`, `#{pattern}`, `#{limit}`, `#{offset}` là giá trị bind theo lần gọi.
- `<choose>` chọn cấu trúc ORDER BY từ các nhánh SQL cố định.
- `resultMap` ánh xạ dữ liệu trả về; nó không quyết định cách bind đầu vào.

Ví dụ gọi trong một session đã mở:

```java
CustomerMapper mapper = session.getMapper(CustomerMapper.class);

Customer customer = mapper.findById(101L);
List<Customer> matches = mapper.findByEmailPattern("an%");
List<Customer> page = mapper.findPage("name", 20, 0);
```

Ở tầng service, hãy kiểm tra `limit`, `offset`, khóa sắp xếp và đầu vào tìm kiếm theo hợp đồng ứng dụng. Ví dụ này tập trung vào cấu hình và tham số, không triển khai toàn bộ service hoặc quản lý session.

## 8. Hai tình huống dễ viết sai: LIKE và IN

### 8.1. LIKE cần pattern là một giá trị

Không viết:

```xml
WHERE email LIKE '%#{keyword}%'
```

Dấu nháy bao quanh placeholder bind làm câu lệnh không có ý nghĩa như mong muốn. Cách đơn giản là dựng pattern ở Java rồi bind toàn bộ:

```java
String pattern = keyword + "%";
List<Customer> customers = mapper.findByEmailPattern(pattern);
```

`keyword` cần được kiểm tra null và chính sách độ dài trước bước này. Vì `pattern` vẫn được truyền qua `#{pattern}`, dấu nháy trong nội dung không trở thành cú pháp SQL.

Tuy nhiên, ký tự `%` và `_` bên trong pattern vẫn mang ý nghĩa wildcard của LIKE. Nếu yêu cầu là tìm tiền tố theo ký tự literal, phải escape wildcard theo quy tắc và mệnh đề `ESCAPE` phù hợp với DB. Bind tham số không tự chuyển tìm kiếm wildcard thành tìm kiếm literal.

### 8.2. IN cần nhiều vị trí bind

Không dùng chuỗi CSV như một danh sách tham số:

```xml
WHERE id IN (#{ids})
```

Nếu `ids` là chuỗi `"101,102,103"`, một placeholder không tự biến thành ba giá trị số. Với collection, dùng `<foreach>`:

```xml
<select id="findByIds" resultMap="customerResult">
    SELECT id, email, display_name
    FROM ${app.schema}.customer
    WHERE id IN
    <foreach collection="ids" item="item" open="(" separator="," close=")">
        #{item}
    </foreach>
    ORDER BY id
</select>
```

Phương thức bổ sung tương ứng:

```java
List<Customer> findByIds(@Param("ids") List<Long> ids);
```

Đây là phần mở rộng tùy chọn của Mapper chính. Với ba ID, SQL có ba dấu hỏi, mỗi ID được bind riêng. Không thay bằng `${ids}` với chuỗi do người gọi tự ghép.

Phải định nghĩa hành vi cho danh sách null hoặc rỗng trước khi chạy Mapper. Một lựa chọn là trả danh sách rỗng ngay ở service; lựa chọn khác là tạo điều kiện luôn sai. Không để việc bỏ mất điều kiện vô tình biến truy vấn thành lấy toàn bảng, và không mặc nhiên kỳ vọng `IN ()` hợp lệ trên mọi DB.

## 9. Kết hợp với Spring Boot và các cơ chế cấu hình khác

Spring cũng có cú pháp placeholder `${...}` và có hệ thống cấu hình riêng. Một biểu thức được Spring xử lý không mặc nhiên là cùng quá trình xử lý properties của MyBatis.

Cần xác định chủ thể thực sự nạp cấu hình:

- Spring có thể tạo và cấu hình DataSource từ môi trường ứng dụng.
- MyBatis nhận DataSource và những properties cần thiết qua cơ chế tích hợp.
- SQL Mapper vẫn cần phân biệt bind `#{...}` với chèn văn bản `${...}`.

Không tự giả định một khóa tồn tại trong cấu hình Spring sẽ được MyBatis thay thế trong Mapper XML nếu chưa có cơ chế truyền khóa đó vào cấu hình MyBatis. Tương tự, không lẫn biểu thức của framework với tham số phương thức Mapper.

Khi có nhiều factory hoặc nhiều nguồn dữ liệu, kiểm tra Mapper đang thuộc factory nào và factory đó nhận tập properties nào. Chỉ sửa đúng tên khóa trong một tệp chưa đủ nếu tệp đó không phải nguồn cấu hình được sử dụng.

## 10. Chẩn đoán qua SQL và tham số

Một truy vấn dùng bind thường được quan sát theo hai phần:

```text
SQL: SELECT id, email FROM app_local.customer WHERE id = ?
Tham số: 101, kiểu số nguyên phù hợp
```

Log cụ thể phụ thuộc cơ chế logging. Một số công cụ hiển thị SQL đã gắn giá trị để dễ đọc, nên không thể chỉ dựa vào hình ảnh một dòng log để kết luận có dùng prepared statement hay không.

Khi chẩn đoán, tách ba lớp:

| Câu hỏi | Dữ liệu cần xem |
| --- | --- |
| Cấu hình đã được giải quyết đúng chưa? | Environment, tài nguyên đã nạp, giá trị không nhạy cảm sau kết hợp properties |
| SQL cụ thể có cấu trúc đúng chưa? | Schema, tên bảng/cột, nhánh SQL động và số placeholder |
| Giá trị bind có đúng chưa? | Tên tham số, kiểu Java/JDBC, thứ tự và giá trị phù hợp để kiểm tra |

Không log mật khẩu, token hoặc toàn bộ dữ liệu cá nhân chỉ để quan sát bind. Chọn dữ liệu thử nghiệm và mức log phù hợp trong quá trình kiểm thử.

Các dấu hiệu thường gặp:

| Dấu hiệu | Nguyên nhân cần kiểm tra |
| --- | --- |
| JDBC URL vẫn có `${db.url}` | Property chưa được cung cấp hoặc không được nạp theo dự định |
| Tên bảng tại DB chứa dấu hỏi hoặc SQL lỗi ở FROM | Dùng `#{...}` cho identifier |
| Lỗi vị trí hoặc số lượng tham số | Đặt `#{...}` trong nháy, SQL tạo ra không khớp parameter mappings |
| Truy vấn trả sai khi có dấu nháy trong đầu vào | Đang chèn trực tiếp văn bản thay vì bind giá trị |
| Đổi tham số sort nhưng SQL không đổi | Có thể đã bị thay ở giai đoạn cấu hình hoặc nhánh SQL động không đúng |
| Tham số không tìm thấy | `@Param`, tên thuộc tính và đường dẫn tham số không khớp |
| `null` gây lỗi kiểu | Kiểu cột, TypeHandler và jdbcType cần được kiểm tra |

## 11. Kiểm thử hành vi quan trọng

Một bộ tình huống nhỏ nhưng có ý nghĩa nên bao gồm:

1. **Hai giá trị ID:** cùng phương thức nhận hai ID khác nhau và trả đúng dữ liệu, không đổi cấu hình kết nối.
2. **Chuỗi có dấu nháy:** đầu vào được tìm như dữ liệu, không làm biến đổi cấu trúc điều kiện SQL.
3. **Khóa sắp xếp không hợp lệ:** service từ chối hoặc Mapper dùng nhánh mặc định đúng hợp đồng.
4. **Pattern có wildcard:** kết quả phản ánh chính sách tìm kiếm wildcard hoặc literal đã chọn.
5. **Danh sách ID rỗng:** không tạo SQL không hợp lệ hoặc vô tình bỏ điều kiện.
6. **Thiếu property bắt buộc:** bootstrap báo lỗi rõ ràng thay vì kết nối tới nơi khác do mặc định ngoài dự định.
7. **Ghi đè schema ở môi trường thử nghiệm:** Mapper dùng schema cấu hình đúng và các giá trị ID vẫn được bind theo từng lần gọi.

Kiểm thử ở DB/driver phù hợp giúp xác nhận cả SQL và cách bind. Mock Mapper chỉ xác nhận cách service gọi phương thức, không chứng minh placeholder được xử lý đúng ở JDBC.

## 12. Bài tập tự kiểm tra

### Bài 1 — Phân loại biểu thức

Phân loại các trường hợp:

```text
A. DataSource URL: ${db.url}
B. WHERE id = #{id}
C. ORDER BY ${sortColumn}
D. FROM ${app.schema}.customer
```

**Hướng trả lời:** A là cấu hình. B là bind giá trị. C có thể là chèn SQL động nếu chưa bị properties thay sớm; cần kiểm soát identifier. D được thiết kế là thay schema cấu hình trong bài, không phải bind. Với C và D, phải xác định nguồn biến cùng thời điểm xử lý, không chỉ nhìn ký hiệu.

### Bài 2 — Sửa truy vấn tìm email

Sửa câu `WHERE email = '${email}'` để nhận chuỗi có dấu nháy như dữ liệu.

**Hướng trả lời:** dùng `WHERE email = #{email}`, đặt tên tham số đúng bằng `@Param` hoặc thuộc tính đối tượng. Không thêm dấu nháy quanh placeholder bind và không tự escape chuỗi thay cho bind.

### Bài 3 — Giải thích lỗi chọn cột

Một lập trình viên dùng `ORDER BY #{sortColumn}` vì muốn tránh SQL injection. Vì sao ý định an toàn là đúng nhưng câu SQL không chọn được cột như dự định?

**Hướng trả lời:** placeholder JDBC biểu diễn giá trị, không chọn identifier. Dùng các nhánh SQL cố định hoặc ánh xạ danh sách cho phép sang tên cột được kiểm soát.

### Bài 4 — Tìm nguyên nhân thay thế sớm

Properties chứa `tableName=customer_archive`; Mapper có `FROM ${tableName}` và service truyền `tableName=customer_current`. Vì sao việc truyền từ service có thể không làm đổi bảng?

**Hướng trả lời:** biểu thức đã có thể được thay bởi property lúc nạp Mapper. Cần tách tên biến, xác định thời điểm cấu hình và tránh thiết kế chọn bảng từ đầu vào tùy ý.

## 13. Điểm cần ghi nhớ

Placeholder cấu hình chuẩn bị giá trị cho ứng dụng khi xây dựng cấu hình. Tham số SQL mang dữ liệu của từng lần gọi Mapper. Trong SQL, `#{...}` tạo cơ chế bind giá trị, còn `${...}` có thể đưa văn bản trực tiếp vào câu lệnh nếu được xử lý như SQL động.

Với mỗi biểu thức, hãy xác định **nguồn giá trị, thời điểm thay thế và vị trí trong SQL**. Dùng bind cho giá trị nghiệp vụ, lựa chọn cấu trúc SQL từ tập kiểm soát và kiểm tra cấu hình trước khi công bố factory. Cách phân biệt này giúp truy vấn dễ hiểu, ánh xạ nhất quán và hành vi dữ liệu dễ kiểm thử hơn.
