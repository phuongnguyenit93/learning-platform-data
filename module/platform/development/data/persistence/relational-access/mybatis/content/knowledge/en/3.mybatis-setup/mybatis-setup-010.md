# Kiểm chứng SQL, tham số và dữ liệu trả về của luồng tối thiểu

## 1. Luồng tối thiểu cần chứng minh điều gì?

Ứng dụng khởi động thành công chưa chứng minh rằng một lời gọi Mapper đã chạy đúng. Có thể XML đã được nạp nhưng câu SQL truy cập sai bảng, tham số bị đảo vị trí hoặc cột kết quả không được đưa vào thuộc tính Java mong muốn.

Trong chương **Thiết lập** của module **MYBATIS**, kiểm chứng luồng tối thiểu là kiểm tra một đường đi nhỏ nhưng đầy đủ: gọi Mapper, tạo SQL, gán tham số JDBC, thực thi trên dữ liệu biết trước và đối chiếu kết quả Java.

MyBatis giúp ứng dụng chủ động viết SQL và ánh xạ tham số, kết quả nhất quán. Vì ứng dụng sở hữu SQL, việc kiểm chứng phải bao gồm cả câu lệnh lẫn phần ánh xạ, thay vì chỉ xác nhận có một object khác `null` được trả về.

Bài học tập trung vào ba câu hỏi:

1. **SQL:** statement nào thực sự được gọi và điều kiện truy vấn có đúng không?
2. **Tham số:** giá trị nào được gán vào từng placeholder, với kiểu dữ liệu nào?
3. **Kết quả:** hàng nào được chọn và từng cột được chuyển thành thuộc tính Java ra sao?

```mermaid
flowchart LR
    A[Dữ liệu mẫu biết trước] --> B[Cơ sở dữ liệu kiểm tra]
    C[Lời gọi Mapper với đầu vào cố định] --> D[SQL và parameter mapping]
    D --> E[JDBC thực thi]
    B --> E
    E --> F[ResultSet]
    F --> G[Đối tượng Java]
    G --> H[Đối chiếu từng giá trị mong đợi]
```

## 2. Chọn một truy vấn nhỏ nhưng có giá trị kiểm chứng

Dùng truy vấn tìm khách hàng theo email và trạng thái hoạt động. Ví dụ này đủ nhỏ để quan sát nhưng vẫn kiểm tra được:

- Hai tham số có tên và kiểu khác nhau.
- Giá trị chuỗi được gán qua `#{...}`.
- Điều kiện trạng thái thực sự có tác dụng.
- Tên cột `display_name` được ánh xạ sang `displayName`.
- Chuỗi tiếng Việt được đọc đúng.
- Giá trị SQL `NULL` và trường hợp không có hàng được phân biệt.

Ví dụ dùng MyBatis thuần và H2 trong bộ nhớ để mô tả một đường chạy độc lập. Các phụ thuộc cần có là MyBatis và JDBC driver H2, với phiên bản do dự án quản lý.

Khi đích triển khai là PostgreSQL, MySQL hoặc hệ quản trị khác, cần chạy thêm kiểm tra trên hệ quản trị tương ứng. H2 giúp kiểm tra đường đi cơ bản; nó không chứng minh mọi cú pháp và hành vi của cơ sở dữ liệu sản xuất đều tương đương.

## 3. Chuẩn bị dữ liệu có kết quả mong đợi rõ ràng

Schema minh họa:

```sql
CREATE TABLE customer (
    id BIGINT PRIMARY KEY,
    email VARCHAR(200) NOT NULL UNIQUE,
    display_name VARCHAR(100),
    active BOOLEAN NOT NULL
);

INSERT INTO customer (id, email, display_name, active)
VALUES (101, 'lan@example.test', 'Lan Nguyễn', TRUE);

INSERT INTO customer (id, email, display_name, active)
VALUES (102, 'minh@example.test', 'Minh Trần', FALSE);

INSERT INTO customer (id, email, display_name, active)
VALUES (103, 'an@example.test', NULL, TRUE);
```

Bảng kết quả mong đợi:

| Email đầu vào | Active đầu vào | Kết quả mong đợi |
| --- | --- | --- |
| `lan@example.test` | `true` | Khách hàng `101`, tên `Lan Nguyễn`, active `true` |
| `lan@example.test` | `false` | Không có hàng |
| `minh@example.test` | `false` | Khách hàng `102`, tên `Minh Trần`, active `false` |
| `an@example.test` | `true` | Khách hàng `103`, `displayName=null` |
| `missing@example.test` | `true` | Không có hàng |
| `x' OR '1'='1` | `true` | Không có hàng; đầu vào vẫn là một giá trị chuỗi |

Dữ liệu được chọn để phát hiện lỗi, không chỉ tạo một trường hợp thành công. Nếu chỉ có một hàng active, rất khó phát hiện câu SQL đã quên điều kiện `active`.

Ràng buộc `UNIQUE(email)` giúp lời gọi trả về một khách hàng có hợp đồng rõ ràng. Không thêm `LIMIT 1` chỉ để che việc truy vấn vốn có thể trả về nhiều hàng ngoài dự kiến.

## 4. Khai báo đối tượng kết quả và Mapper

### 4.1. Đối tượng Java

```java
package com.example.domain;

public class Customer {
    private Long id;
    private String email;
    private String displayName;
    private Boolean active;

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

    public Boolean getActive() {
        return active;
    }

    public void setActive(Boolean active) {
        this.active = active;
    }
}
```

Lớp không khai báo constructor riêng nên có constructor không tham số mặc định. Các setter cho phép MyBatis gán giá trị trong mô hình JavaBean của ví dụ.

Dùng `Long` và `Boolean` giúp phép kiểm tra nhìn thấy trạng thái `null` nếu thuộc tính chưa được ánh xạ, thay vì vô tình chấp nhận giá trị mặc định như `0` hoặc `false` của kiểu nguyên thủy.

### 4.2. Mapper interface

```java
package com.example.persistence;

import com.example.domain.Customer;
import org.apache.ibatis.annotations.Param;

public interface CustomerMapper {
    Customer findByEmailAndActive(
        @Param("email") String email,
        @Param("active") boolean active
    );
}
```

Hai annotation `@Param` thiết lập tên dùng trong XML. Nhờ đó, `#{email}` và `#{active}` không phụ thuộc vào tên tham số có được lưu trong bytecode theo cấu hình biên dịch hay không.

### 4.3. Mapper XML

Đặt tài nguyên ở `mapper/CustomerMapper.xml` từ gốc classpath:

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="com.example.persistence.CustomerMapper">
  <resultMap id="customerResult"
             type="com.example.domain.Customer"
             autoMapping="false">
    <id property="id" column="id"/>
    <result property="email" column="email"/>
    <result property="displayName" column="display_name"/>
    <result property="active" column="active"/>
  </resultMap>

  <select id="findByEmailAndActive" resultMap="customerResult">
    SELECT id, email, display_name, active
    FROM customer
    WHERE email = #{email, jdbcType=VARCHAR}
      AND active = #{active, jdbcType=BOOLEAN}
  </select>
</mapper>
```

Ví dụ dùng `resultMap` tường minh và tắt ánh xạ tự động riêng cho map này. Vì thế, nếu thiếu khai báo ánh xạ một thuộc tính, phép kiểm tra giá trị có thể phát hiện trực tiếp mà không được một quy tắc tự động khác bù vào.

Khai báo `jdbcType` diễn đạt loại JDBC mong muốn trong ví dụ. Nó không thay thế việc chọn kiểu Java phù hợp hoặc một TypeHandler tùy chỉnh khi miền dữ liệu cần quy tắc chuyển đổi riêng.

Statement đầy đủ có định danh:

```text
com.example.persistence.CustomerMapper.findByEmailAndActive
```

Cần kiểm tra đồng thời namespace, tên phương thức và `id` của statement khi lời gọi không tìm thấy SQL tương ứng.

## 5. Cấu hình luồng kiểm tra và bật quan sát SQL

Tài nguyên `mybatis-config.xml`:

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE configuration
  PUBLIC "-//mybatis.org//DTD Config 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-config.dtd">
<configuration>
  <settings>
    <setting name="logImpl" value="STDOUT_LOGGING"/>
    <setting name="localCacheScope" value="STATEMENT"/>
  </settings>

  <environments default="verification">
    <environment id="verification">
      <transactionManager type="JDBC"/>
      <dataSource type="UNPOOLED">
        <property name="driver" value="org.h2.Driver"/>
        <property name="url"
                  value="jdbc:h2:mem:minimal_flow;DB_CLOSE_DELAY=-1"/>
        <property name="username" value="sa"/>
        <property name="password" value=""/>
      </dataSource>
    </environment>
  </environments>

  <mappers>
    <mapper resource="mapper/CustomerMapper.xml"/>
  </mappers>
</configuration>
```

`STDOUT_LOGGING` giúp quan sát trong chương trình minh họa mà không phải cấu hình thêm backend log. Với ứng dụng thật, dùng hệ thống log của dự án và chỉ bật mức chi tiết trong phạm vi cần thiết.

`localCacheScope=STATEMENT` làm giảm việc tái sử dụng local cache giữa các truy vấn độc lập của ví dụ. Mapper cũng không khai báo cache cấp hai. Mục tiêu là làm đường đi tới JDBC dễ quan sát, không phải đề xuất thay toàn bộ thiết lập cache của ứng dụng đang vận hành.

Thông tin H2 và mật khẩu rỗng chỉ phục vụ cơ sở dữ liệu trong bộ nhớ của bài học. Không dùng chúng làm mẫu thông tin xác thực cho một cơ sở dữ liệu được công khai.

## 6. Đọc log theo ba lớp bằng chứng

Với lời gọi:

```java
mapper.findByEmailAndActive("lan@example.test", true);
```

Log có thể có dạng minh họa sau; định dạng chi tiết phụ thuộc cơ chế log và driver:

```text
==> Preparing: SELECT id, email, display_name, active FROM customer WHERE email = ? AND active = ?
==> Parameters: lan@example.test(String), true(Boolean)
<== Columns: ID, EMAIL, DISPLAY_NAME, ACTIVE
<== Row: 101, lan@example.test, Lan Nguyễn, TRUE
<== Total: 1
```

### 6.1. Preparing: cấu trúc SQL

Dòng `Preparing` cho biết SQL được chuẩn bị. Cần kiểm tra:

- Bảng được truy cập có đúng không.
- Các cột được chọn có đủ cho object kết quả không.
- Điều kiện lọc có đủ `email` và `active` không.
- Có join, sắp xếp hoặc giới hạn ngoài dự kiến không.
- Với SQL động, nhánh điều kiện có thực sự xuất hiện theo đầu vào không.

MyBatis không bắt buộc log một chuỗi SQL đã chèn trực tiếp mọi giá trị. Prepared statement sử dụng SQL với placeholder và các thao tác gán tham số riêng biệt.

### 6.2. Parameters: giá trị theo vị trí

Với SQL mẫu, thứ tự gán là:

| Vị trí JDBC | Biểu thức trong XML | Giá trị mẫu | Kiểu Java được quan sát |
| --- | --- | --- | --- |
| 1 | `#{email, jdbcType=VARCHAR}` | `lan@example.test` | `String` |
| 2 | `#{active, jdbcType=BOOLEAN}` | `true` | `Boolean` sau boxing |

Thứ tự placeholder được quyết định bởi vị trí biểu thức tham số trong SQL được tạo. Không suy ra vị trí gán chỉ từ thứ tự phương thức nhận tham số hoặc thứ tự key trong một `Map` của ứng dụng.

Tên và kiểu in trong log hỗ trợ chẩn đoán, nhưng không thay thế toàn bộ hợp đồng chuyển đổi của driver. Với ngày giờ, múi giờ, số thập phân hoặc kiểu tùy chỉnh, phải kiểm tra cả giá trị thực tế được lưu/đọc và TypeHandler liên quan.

### 6.3. Columns, Row, Total: dữ liệu đã đọc

Log kết quả cho biết các cột và hàng xuất hiện khi JDBC đọc dữ liệu. Tuy nhiên, nhìn thấy `DISPLAY_NAME` trong `ResultSet` chưa chứng minh `customer.getDisplayName()` đã nhận đúng giá trị.

Phép kiểm tra phải đi tới object Java cuối cùng. Đây là nơi phát hiện lỗi như nhầm `property`, bỏ sót ánh xạ hoặc chuyển đổi kiểu không đúng.

`Total: 1` cũng không có nghĩa mọi đối tượng kết quả trong mọi truy vấn đều có đúng một phần tử. Với join và ánh xạ collection, số hàng SQL và số đối tượng gốc có thể khác nhau. Luồng tối thiểu dùng một bảng để tránh trộn vấn đề đó vào bước thiết lập ban đầu.

## 7. Chạy một chương trình kiểm chứng có kết quả xác định

### 7.1. Tổ chức tài nguyên của ứng dụng minh họa

```text
src/main/java/
  com/example/MinimalFlowVerification.java
  com/example/domain/Customer.java
  com/example/persistence/CustomerMapper.java
src/main/resources/
  mybatis-config.xml
  mapper/CustomerMapper.xml
```

Chương trình bên dưới tự tạo fixture trong cùng cơ sở dữ liệu H2 mà factory đang dùng. Điều này tránh lỗi mở một công cụ SQL ở tiến trình khác rồi tưởng rằng cơ sở dữ liệu H2 trong bộ nhớ được chia sẻ giữa hai tiến trình.

Tên bảng phải chưa tồn tại trong cơ sở dữ liệu kiểm tra. Mẫu cố ý không xóa bảng hoặc dùng `IF NOT EXISTS` để che việc đang chạy nhầm trên một dữ liệu đã có. Khi chạy lại trong cùng tiến trình hoặc cùng cơ sở dữ liệu còn sống, hãy tạo một môi trường kiểm tra mới theo cơ chế của dự án.

### 7.2. Mã kiểm chứng

```java
package com.example;

import java.io.InputStream;
import java.sql.Connection;
import java.sql.Statement;
import java.util.Objects;
import com.example.domain.Customer;
import com.example.persistence.CustomerMapper;
import org.apache.ibatis.io.Resources;
import org.apache.ibatis.session.SqlSession;
import org.apache.ibatis.session.SqlSessionFactory;
import org.apache.ibatis.session.SqlSessionFactoryBuilder;

public final class MinimalFlowVerification {
    private MinimalFlowVerification() {
    }

    public static void main(String[] args) throws Exception {
        SqlSessionFactory factory = createFactory();
        initializeFixture(factory);

        try (SqlSession session = factory.openSession()) {
            CustomerMapper mapper = session.getMapper(CustomerMapper.class);

            Customer lan = mapper.findByEmailAndActive("lan@example.test", true);
            require(lan != null, "Phải tìm thấy Lan");
            equal(101L, lan.getId(), "id của Lan");
            equal("lan@example.test", lan.getEmail(), "email của Lan");
            equal("Lan Nguyễn", lan.getDisplayName(), "displayName của Lan");
            equal(Boolean.TRUE, lan.getActive(), "active của Lan");

            Customer wrongStatus =
                mapper.findByEmailAndActive("lan@example.test", false);
            equal(null, wrongStatus, "Không được bỏ qua điều kiện active");

            Customer minh =
                mapper.findByEmailAndActive("minh@example.test", false);
            require(minh != null, "Phải tìm thấy Minh đang không hoạt động");
            equal(102L, minh.getId(), "id của Minh");
            equal(Boolean.FALSE, minh.getActive(), "active của Minh");

            Customer an = mapper.findByEmailAndActive("an@example.test", true);
            require(an != null, "Hàng của An vẫn phải tồn tại");
            equal(103L, an.getId(), "id của An");
            equal(null, an.getDisplayName(), "display_name NULL");

            Customer missing =
                mapper.findByEmailAndActive("missing@example.test", true);
            equal(null, missing, "Email không tồn tại");

            Customer literal =
                mapper.findByEmailAndActive("x' OR '1'='1", true);
            equal(null, literal, "Đầu vào phải là giá trị chuỗi");
        }

        System.out.println("PASS: SQL, tham số và ánh xạ cơ bản đúng với fixture");
    }

    private static SqlSessionFactory createFactory() throws Exception {
        try (InputStream input =
                Resources.getResourceAsStream("mybatis-config.xml")) {
            return new SqlSessionFactoryBuilder().build(input);
        }
    }

    private static void initializeFixture(SqlSessionFactory factory)
            throws Exception {
        try (Connection connection = factory.getConfiguration()
                .getEnvironment().getDataSource().getConnection()) {
            connection.setAutoCommit(true);
            try (Statement statement = connection.createStatement()) {
                statement.execute("CREATE TABLE customer ("
                    + "id BIGINT PRIMARY KEY, "
                    + "email VARCHAR(200) NOT NULL UNIQUE, "
                    + "display_name VARCHAR(100), "
                    + "active BOOLEAN NOT NULL)");

                statement.executeUpdate("INSERT INTO customer "
                    + "(id, email, display_name, active) "
                    + "VALUES (101, 'lan@example.test', 'Lan Nguyễn', TRUE)");
                statement.executeUpdate("INSERT INTO customer "
                    + "(id, email, display_name, active) "
                    + "VALUES (102, 'minh@example.test', 'Minh Trần', FALSE)");
                statement.executeUpdate("INSERT INTO customer "
                    + "(id, email, display_name, active) "
                    + "VALUES (103, 'an@example.test', NULL, TRUE)");
            }
        }
    }

    private static void require(boolean condition, String label) {
        if (!condition) {
            throw new IllegalStateException(label);
        }
    }

    private static void equal(Object expected, Object actual, String label) {
        if (!Objects.equals(expected, actual)) {
            throw new IllegalStateException(
                label + ": expected=" + expected + ", actual=" + actual
            );
        }
    }
}
```

Các câu SQL dựng fixture là hằng số do người viết ví dụ kiểm soát, không được tạo từ đầu vào người dùng. Truy vấn ứng dụng vẫn đi qua Mapper với placeholder.

Helper kiểm tra ném ngoại lệ khi có sai khác. Nó không dựa vào từ khóa Java `assert`, vốn có thể bị tắt nếu tiến trình không bật kiểm tra assertion.

`Connection` JDBC trong hàm khởi tạo fixture được lấy và đóng riêng cho việc thiết lập dữ liệu. Đây không phải thao tác tự đóng kết nối mà một `SqlSession` đang quản lý. Phần đọc sau đó mở phiên riêng từ factory.

Cấu hình H2 có `DB_CLOSE_DELAY=-1` để dữ liệu fixture còn tồn tại sau khi kết nối thiết lập đóng. Đó là lựa chọn dành cho ví dụ trong bộ nhớ; cần hiểu vòng đời cơ sở dữ liệu khi chuyển sang môi trường khác.

## 8. Tại sao phải có cả trường hợp không khớp và NULL?

### 8.1. Không khớp điều kiện phát hiện WHERE bị thiếu

Nếu SQL vô tình bỏ:

```sql
AND active = ?
```

Lời gọi tìm Lan với `false` vẫn trả về khách hàng `101`. Trường hợp kiểm tra không khớp trạng thái sẽ thất bại ngay, trong khi phép kiểm tra duy nhất với `true` có thể vẫn thành công.

### 8.2. Không có hàng khác với thuộc tính NULL

Trong luồng mẫu:

- `missing@example.test` trả về `Customer` bằng `null` vì không có hàng.
- `an@example.test` trả về một `Customer` tồn tại, nhưng `displayName` bằng `null`.

Hai tình huống có ý nghĩa nghiệp vụ khác nhau. Nếu chỉ in một dòng tên mà không kiểm tra object, ứng dụng có thể nhầm “không có tên hiển thị” thành “không tìm thấy khách hàng”.

### 8.3. NULL trong điều kiện lọc có ngữ nghĩa SQL riêng

Bài mẫu không truyền `null` vào email và dùng kiểu nguyên thủy `boolean` cho trạng thái. Nếu mở rộng API để nhận email `null`, biểu thức `email = ?` với tham số SQL `NULL` không tự trở thành `email IS NULL`.

Cần xác định hợp đồng đầu vào: từ chối `null`, bỏ điều kiện hay tạo `IS NULL` bằng SQL phù hợp. Khai báo `jdbcType` giúp gán tham số null khi cần, nhưng không thay đổi ngữ nghĩa so sánh của SQL.

## 9. Kiểm chứng dấu nháy và giới hạn của một phép thử

Đầu vào `x' OR '1'='1` trong ví dụ được gán như một giá trị chuỗi. Nó không phải một phần bổ sung của cú pháp WHERE khi dùng parameter binding đúng.

Trái lại, dùng chèn chuỗi trực tiếp:

```xml
<!-- Không dùng mẫu này cho giá trị email từ bên ngoài. -->
WHERE email = '${email}'
```

khiến đầu vào tham gia vào văn bản SQL. Việc thay `#{...}` bằng `${...}` làm thay đổi cơ chế xây câu lệnh, không chỉ thay cách viết cho ngắn.

Một phép thử chứa dấu nháy hỗ trợ phát hiện lỗi trong đường gọi cụ thể, nhưng không chứng minh mọi truy vấn trong ứng dụng đều xử lý đầu vào an toàn. Cần xem xét cả cách dựng SQL, những vị trí chèn tên cột/bảng và các nhánh SQL động thực tế.

Không tạo một câu “SQL hoàn chỉnh” bằng cách tự thay từng dấu `?` bằng chuỗi để làm bằng chứng chính. Cách này dễ sai với escape, kiểu ngày giờ, dữ liệu nhị phân và chính chuỗi có dấu hỏi; SQL có placeholder và bộ tham số mới phản ánh đúng mô hình prepared statement.

## 10. Khi cần nhìn vào MappedStatement và BoundSql

Nếu log không đủ rõ, có thể quan sát siêu dữ liệu của statement:

```java
import java.util.HashMap;
import java.util.Map;
import org.apache.ibatis.mapping.BoundSql;
import org.apache.ibatis.mapping.MappedStatement;
import org.apache.ibatis.mapping.ParameterMapping;

String statementId =
    "com.example.persistence.CustomerMapper.findByEmailAndActive";

MappedStatement statement = factory.getConfiguration()
    .getMappedStatement(statementId);

Map<String, Object> parameters = new HashMap<>();
parameters.put("email", "lan@example.test");
parameters.put("active", true);

BoundSql boundSql = statement.getBoundSql(parameters);
System.out.println(boundSql.getSql());

for (ParameterMapping mapping : boundSql.getParameterMappings()) {
    System.out.println(
        mapping.getProperty() + " -> " + mapping.getJdbcType()
    );
}
```

Với statement mẫu, danh sách parameter mapping có thứ tự `email`, rồi `active`.

Đây là kiểm tra cấu trúc trước khi JDBC thực thi. Nó không chứng minh kết nối đúng, driver gán giá trị đúng hoặc `ResultMap` đã tạo object đúng. Khi SQL động có tham số bổ sung như biến do `<foreach>` sinh ra, việc chỉ đọc giá trị từ map gốc cũng có thể không phản ánh đủ ngữ cảnh gán tham số.

Không chỉnh sửa `MappedStatement`, `BoundSql` hoặc cấu hình dùng chung trong lúc kiểm tra để làm log “trông đúng”. Quan sát phải phản ánh đường chạy thực tế của ứng dụng.

## 11. Chẩn đoán theo nơi bằng chứng bắt đầu sai

| Quan sát | Khả năng cần kiểm tra | Bước xác minh tiếp theo |
| --- | --- | --- |
| Không có lời gọi SQL và báo thiếu statement | Mapper/XML chưa liên kết đúng | Namespace, statement ID, đăng ký Mapper, tài nguyên classpath |
| SQL có bảng hoặc schema ngoài dự kiến | Nạp nhầm cấu hình hoặc statement | Data source thực tế, factory được dùng, statement ID |
| SQL thiếu một điều kiện | XML hoặc nhánh SQL động sai | Đối chiếu đầu vào với SQL đã tạo |
| Báo không tìm thấy tên tham số | Tên trong XML không khớp `@Param` | So sánh `email`, `active` và các tên thực tế |
| Có đúng hai dấu hỏi nhưng tham số sai | Giá trị đầu vào hoặc đường truyền tham số sai | Log tại ranh giới gọi Mapper và dòng Parameters |
| SQL đúng, tham số đúng, không có hàng | Fixture hoặc điều kiện dữ liệu không khớp | Cùng cơ sở dữ liệu, schema, dữ liệu đã commit, chữ hoa/thường |
| ResultSet có dữ liệu nhưng thuộc tính null | Ánh xạ kết quả hoặc kiểu Java sai | `resultMap`, tên property, setter, TypeHandler |
| Boolean false bị hiểu thành chưa có dữ liệu | Giá trị mặc định hoặc logic kiểm tra sai | Dùng wrapper khi cần và so sánh giá trị cụ thể |
| Lần gọi lại không có SQL mới | Kết quả được phục vụ từ cache hoặc lời gọi không tới Mapper | Phạm vi phiên, local cache, cache cấp hai |
| IDE đúng nhưng môi trường triển khai sai | Khác tài nguyên, driver hoặc cơ sở dữ liệu | Artifact, cấu hình hiệu lực và data source thực tế |

Quy trình hữu ích là tìm **điểm đầu tiên** mà dữ liệu lệch mong đợi. Nếu tham số đã sai trước khi JDBC chạy, chỉnh `resultMap` sẽ không giải quyết nguyên nhân.

Ngược lại, nếu log hàng dữ liệu đã đúng nhưng object sai, thay WHERE hoặc tạo thêm index không sửa được lỗi ánh xạ.

## 12. Tránh kết quả kiểm chứng sai do môi trường

### 12.1. Dùng đúng cơ sở dữ liệu và schema

Một URL hợp lệ có thể trỏ tới cơ sở dữ liệu khác với nơi đã tạo fixture. Kiểm tra môi trường hiệu lực thay vì chỉ nhìn file cấu hình nguồn trong IDE.

Với H2 trong bộ nhớ, tên cơ sở dữ liệu và vòng đời tiến trình có ý nghĩa. Với cơ sở dữ liệu máy chủ, cần kiểm tra thêm database, schema và tài khoản sử dụng.

### 12.2. Dữ liệu phải nhìn thấy được từ phiên đọc

Fixture chưa commit trên một kết nối khác có thể chưa nhìn thấy từ phiên MyBatis. Chương trình mẫu dùng auto-commit cho phần thiết lập fixture để tách vấn đề này khỏi việc kiểm tra truy vấn.

Trong bộ kiểm thử có transaction do framework tạo, phải hiểu giao dịch bao ngoài ảnh hưởng thế nào đến bước chuẩn bị và xác minh dữ liệu.

### 12.3. Không để cache che việc gửi SQL

Nếu mục tiêu là chứng minh truy vấn đã tới JDBC, cần quan sát SQL thực sự. Mở phiên mới giúp tách local cache; tuy nhiên, cache cấp hai nếu được cấu hình vẫn có thể phục vụ kết quả qua nhiều phiên.

Không kết luận “Mapper không chạy” chỉ vì không thấy một dòng log lặp lại. Kiểm tra cả mức log, cache và đường gọi thực tế.

### 12.4. Chuỗi, số và ngày giờ cần dữ liệu có khả năng phát hiện lỗi

Chuỗi tiếng Việt giúp phát hiện lỗi encoding. Khi kiểm tra kiểu khác, chọn dữ liệu đủ phân biệt: số thập phân có phần lẻ, thời điểm có ngữ cảnh múi giờ, hoặc mã trạng thái cần TypeHandler.

Không tăng ngay số loại dữ liệu trong luồng khởi đầu đến mức khó biết lỗi xuất phát từ đâu. Hoàn tất luồng nhỏ trước rồi bổ sung từng kiểu theo yêu cầu nghiệp vụ.

## 13. Từ kiểm chứng tối thiểu đến kiểm thử của dự án

Khi ví dụ nhỏ đã ổn định, chuyển những điều kiện mong đợi sang bộ kiểm thử tích hợp của dự án. Giữ fixture rõ ràng và phép kiểm tra theo giá trị, không chỉ xác minh phương thức Mapper được gọi một lần.

Những mở rộng tiếp theo có thể gồm:

- Thêm một truy vấn có `resultMap` phức tạp để kiểm tra quan hệ hoặc collection.
- Kiểm tra TypeHandler với giá trị thường và `NULL` nếu kiểu dữ liệu cho phép.
- Kiểm tra thao tác ghi, số dòng cập nhật, commit và rollback bằng phiên xác minh thích hợp.
- Kiểm tra SQL động với từng nhánh có ý nghĩa, gồm trường hợp điều kiện vắng mặt.
- Kiểm tra batch sau khi flush thay vì diễn giải giá trị trả về tức thời như số dòng cuối cùng.

Hiệu năng là một lớp kiểm tra tiếp theo: kế hoạch thực thi, index, lượng hàng và số truy vấn phát sinh. SQL chạy đúng trên ba hàng fixture chưa chứng minh nó đáp ứng được lượng dữ liệu thật.

Khi tích hợp Spring Boot, giữ nguyên ba lớp bằng chứng SQL–tham số–kết quả, nhưng dùng factory, Mapper và transaction do dự án cấu hình. Không tự dựng thêm một factory bên cạnh rồi coi kết quả của nó là bằng chứng cho luồng service đang dùng factory khác.

## 14. Giới hạn log khi dùng dữ liệu thật

Log chi tiết có thể chứa email, mã định danh và giá trị tham số. Với dữ liệu kiểm tra giả lập, việc quan sát trực tiếp thường thuận tiện. Với môi trường có dữ liệu thật, cần chọn phạm vi logger, thời gian bật log và cách che giá trị phù hợp với quy định của ứng dụng.

Không bật log toàn bộ hàng kết quả lâu dài chỉ để chứng minh một truy vấn đã hoạt động. Sau khi xác nhận, giữ mức log cần thiết cho vận hành và đưa các kỳ vọng về dữ liệu vào kiểm thử có kiểm soát.

Đồng thời, không coi việc thiếu log giá trị nhạy cảm là lý do phải tự dựng SQL bằng chèn chuỗi. Có thể kiểm tra đúng cấu trúc, kiểu và kết quả trong một môi trường fixture riêng.

## 15. Bài tập củng cố

### Bài tập 1: Phát hiện điều kiện bị bỏ

Nếu xóa điều kiện `active = #{active}` khỏi Mapper, trường hợp nào trong bảng fixture chắc chắn giúp phát hiện lỗi?

**Gợi ý:** tìm `lan@example.test` với `false` phải trả về `null`; nếu vẫn nhận khách hàng `101`, điều kiện trạng thái không được áp dụng như hợp đồng.

### Bài tập 2: Tách lỗi SQL và lỗi ánh xạ

Log có hàng `101, lan@example.test, Lan Nguyễn, TRUE`, nhưng `getDisplayName()` trả về `null`. Nên kiểm tra WHERE hay resultMap trước?

**Gợi ý:** kiểm tra ánh xạ `display_name → displayName`, tên property, setter và các quy tắc xử lý kết quả. Hàng SQL đã được chọn đúng trong quan sát này.

### Bài tập 3: Phân biệt hai loại null

Khi tìm An và khi tìm email không tồn tại, phần nào của kết quả bằng `null` trong từng trường hợp?

**Gợi ý:** An có object `Customer` với `displayName=null`; email không tồn tại trả về toàn bộ `Customer=null` trong hợp đồng một kết quả của ví dụ.

### Bài tập 4: Đọc thứ tự tham số

Đổi thứ tự điều kiện SQL thành `active = #{active} AND email = #{email}` nhưng giữ nguyên thứ tự tham số Java. Dòng Parameters nên được đọc theo thứ tự nào?

**Gợi ý:** theo thứ tự placeholder trong SQL được tạo: active trước, email sau. `@Param` liên kết tên; parameter mapping quyết định thứ tự gán JDBC.

### Bài tập 5: Đánh giá bằng chứng thành công

Chương trình chỉ kiểm tra factory khác `null` rồi in “kết nối thành công”. Kết luận này đã được chứng minh chưa?

**Gợi ý:** chưa. Việc dựng factory có thể chưa cần thực hiện truy vấn. Cần mở phiên, gọi Mapper và đối chiếu kết quả thật như luồng minh họa.

## 16. Các điểm cần giữ khi hoàn tất thiết lập

Một luồng tối thiểu đáng tin cậy phải có dữ liệu biết trước, đầu vào cố định, SQL quan sát được, tham số đúng tên và kiểu, cùng phép đối chiếu từng thuộc tính quan trọng của object trả về.

Kiểm tra cả trường hợp khớp, không khớp và giá trị `NULL` giúp phát hiện lỗi mà đường thành công duy nhất có thể che khuất. Với MyBatis, sự chính xác nằm ở toàn bộ đường đi từ SQL do ứng dụng viết đến dữ liệu Java mà nghiệp vụ sử dụng.