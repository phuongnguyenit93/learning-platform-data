# Phát hiện Mapper chưa đăng ký hoặc statement bị thiếu

## 1. Hai lỗi giống nhau ở bề ngoài nhưng khác điểm đứt

Một ứng dụng có interface Mapper và file XML trong mã nguồn vẫn có thể không gọi được SQL. Điều cần xác nhận là các thành phần đó đã được nạp vào **cấu hình của factory đang thực sự phục vụ lời gọi** hay chưa.

Trong chương **Mapper** của module **MYBATIS**, hai lỗi cần tách riêng là:

- **Mapper chưa đăng ký:** MyBatis chưa biết interface cần tạo proxy trong `MapperRegistry` của cấu hình đó.
- **Statement bị thiếu:** interface có thể đã được đăng ký, nhưng phương thức đang gọi chưa tìm được câu lệnh tương ứng.

MyBatis cho phép ứng dụng Java chủ động viết SQL và ánh xạ tham số, kết quả nhất quán. Để lời gọi Java tới được câu SQL, cần liên kết đúng interface, namespace, tên phương thức, statement ID và factory.

Không xử lý cả hai lỗi bằng cách thêm ngẫu nhiên annotation hoặc đổi đường dẫn nhiều nơi cùng lúc. Chẩn đoán có giá trị bắt đầu từ điểm liên kết đầu tiên không tồn tại.

## 2. Đường đi từ interface tới statement

```mermaid
flowchart TD
    A[Ứng dụng dùng một SqlSessionFactory cụ thể] --> B[Configuration của factory]
    B --> C{Interface có trong MapperRegistry?}
    C -->|Không| D[Lỗi Mapper chưa đăng ký]
    C -->|Có| E[Tạo hoặc lấy Mapper proxy]
    E --> F[Gọi một phương thức truy vấn/cập nhật]
    F --> G{Tìm được MappedStatement tương ứng?}
    G -->|Không| H[Lỗi statement không tồn tại]
    G -->|Có| I[Dựng SQL và tham số]
    I --> J[JDBC thực thi và ánh xạ kết quả]
```

Với một phương thức được khai báo trực tiếp trên interface:

```java
package com.example.persistence;

public interface CustomerMapper {
    String findNameById(long id);
}
```

Statement ID thường được nối từ:

```text
namespace + "." + tên phương thức
```

Trong ví dụ:

```text
com.example.persistence.CustomerMapper.findNameById
```

Tên file XML không quyết định namespace. Một file tên `CustomerMapper.xml` nhưng ghi namespace khác vẫn không tạo đúng liên kết mà phương thức trên cần.

Với phương thức kế thừa, MyBatis có cơ chế tra cứu liên quan interface khai báo và các interface cha; không nên áp dụng một phép nối chuỗi đơn giản cho mọi phương thức phản chiếu mà bỏ qua cấu trúc kế thừa. Các ví dụ kiểm tra dưới đây tập trung vào phương thức được khai báo trực tiếp để đường đi dễ xác minh.

## 3. Nhận diện thông báo lỗi

| Thông báo hoặc biểu hiện điển hình | Điểm cần kiểm tra trước |
| --- | --- |
| `Type interface ... is not known to the MapperRegistry` | Interface có được đăng ký trong đúng Configuration không |
| `Invalid bound statement (not found): ...` | Statement ID, XML/annotation và factory phục vụ proxy |
| Không tìm được bean Mapper trong Spring | Quét/đăng ký bean và cấu hình tích hợp Spring |
| Không tìm thấy tài nguyên Mapper XML | Runtime classpath và đường dẫn resource |
| `Mapped Statements collection already contains key ...` | Khai báo statement trùng ID |
| Không tìm được resultMap hoặc SQL fragment được tham chiếu | Định nghĩa phụ thuộc chưa được nạp hoặc có tên sai |
| Tham số như `id` không tồn tại | Statement có thể đã được tìm thấy; kiểm tra liên kết tham số |
| Bảng hoặc cột không tồn tại | SQL đã tới tầng cơ sở dữ liệu; kiểm tra schema và SQL |

Thông báo đầy đủ có thể được bọc trong ngoại lệ của Spring hoặc tầng ứng dụng. Đọc chuỗi nguyên nhân tới lỗi MyBatis liên quan thay vì chỉ nhìn tên ngoại lệ ngoài cùng.

“Không có bean Mapper” và “MapperRegistry chưa biết interface” cũng là hai lớp khác nhau. Có thể Spring chưa tạo bean để inject, hoặc đã có một cấu hình MyBatis nhưng interface chưa được thêm vào cấu hình ấy.

## 4. Kiểm tra đúng Configuration đang dùng

Với MyBatis thuần, lấy cấu hình từ factory mà code sắp mở phiên:

```java
Configuration configuration = factory.getConfiguration();

boolean mapperRegistered =
    configuration.hasMapper(CustomerMapper.class);

System.out.println("Mapper đã đăng ký: " + mapperRegistered);
```

Nếu giá trị là `false`, chưa cần gọi JDBC để giải thích lỗi tạo Mapper proxy. Cần kiểm tra con đường đăng ký interface.

Nếu giá trị là `true`, kiểm tra statement cụ thể:

```java
String statementId =
    "com.example.persistence.CustomerMapper.findNameById";

boolean statementRegistered =
    configuration.hasStatement(statementId);

System.out.println("Statement đã đăng ký: " + statementRegistered);
```

`hasStatement` ở dạng mặc định có thể yêu cầu MyBatis hoàn tất các định nghĩa còn chờ giải quyết. Nếu một resultMap hoặc SQL fragment tham chiếu chưa hợp lệ, lời gọi này có thể phát sinh lỗi cấu hình thay vì chỉ trả `false`. Nguyên nhân đó là thông tin chẩn đoán cần giữ lại.

Có overload để quan sát mà không yêu cầu hoàn tất các statement đang chờ:

```java
boolean alreadyPresent =
    configuration.hasStatement(statementId, false);
```

`false` ở đây là lựa chọn về bước kiểm tra/hoàn tất định nghĩa, không phải “bỏ qua namespace”. Nếu trả `false` ở giai đoạn cấu hình chưa được giải quyết đầy đủ, chưa nên kết luận rằng file XML chắc chắn không tồn tại.

### Giới hạn của kiểm tra siêu dữ liệu

Mapper và statement cùng tồn tại chỉ chứng minh liên kết đã nạp. Điều đó chưa chứng minh:

- Giá trị tham số phù hợp với SQL.
- Bảng, cột và quyền truy cập hợp lệ.
- ResultMap tạo đúng object.
- Data source trỏ tới cơ sở dữ liệu mong muốn.

Sau kiểm tra cấu hình, vẫn cần một lời gọi tích hợp với dữ liệu biết trước để chứng minh luồng chạy thực tế.

## 5. Những cách đăng ký Mapper trong MyBatis thuần

### 5.1. Đăng ký bằng tài nguyên XML

```xml
<mappers>
  <mapper resource="mapper/CustomerMapper.xml"/>
</mappers>
```

MyBatis đọc tài nguyên XML, nạp statement và có thể liên kết namespace với interface tương ứng nếu interface đó tồn tại trong classpath.

Đường dẫn `resource` tính từ gốc runtime classpath, không phải đường dẫn tương đối với thư mục chứa file cấu hình. Không thêm `src/main/resources` vào chuỗi resource của ứng dụng đã đóng gói theo cấu trúc thông thường.

### 5.2. Đăng ký bằng lớp Mapper

```xml
<mappers>
  <mapper class="com.example.persistence.CustomerMapper"/>
</mappers>
```

Hoặc bằng Java:

```java
configuration.addMapper(CustomerMapper.class);
```

Cách này đăng ký interface và đọc các khai báo SQL annotation tương ứng. MyBatis còn có cơ chế tìm XML đồng vị trí logic với interface, chẳng hạn:

```text
com/example/persistence/CustomerMapper.xml
```

Điều đó không có nghĩa nó tự tìm mọi file tên `CustomerMapper.xml` trong bất kỳ thư mục nào của classpath. Nếu XML nằm ở `mapper/CustomerMapper.xml`, cần bảo đảm nó được nạp theo một con đường rõ ràng phù hợp.

### 5.3. Đăng ký theo package

```xml
<mappers>
  <package name="com.example.persistence"/>
</mappers>
```

Việc quét đăng ký interface vẫn cần các phương thức có nguồn SQL hợp lệ: annotation, XML được nạp hoặc cơ chế cung cấp SQL tương ứng.

Không coi “interface đã được quét” là bằng chứng “mọi phương thức có statement”. Một proxy có thể được tạo trước khi một phương thức thiếu SQL bị gọi.

### 5.4. @Mapper không tự khởi động cơ chế quét trong ứng dụng thuần

Annotation `org.apache.ibatis.annotations.Mapper` thường được cơ chế tích hợp nhận diện khi quét. Chỉ thêm annotation lên interface không khiến một chương trình MyBatis thuần tự tìm interface nếu không có thao tác đăng ký hoặc quét thích hợp.

Tương tự, đặt tên package chứa từ `mapper` không tự đăng ký package đó.

## 6. Ví dụ tối thiểu có liên kết đầy đủ

### 6.1. Cấu trúc nguồn và tài nguyên

```text
src/main/java/
  com/example/MapperDiagnostics.java
  com/example/persistence/CustomerMapper.java
src/main/resources/
  mybatis-config.xml
  mapper/CustomerMapper.xml
```

Ví dụ dùng MyBatis cùng JDBC driver H2 do dự án quản lý phiên bản. Factory đọc XML từ classpath; schema được chuẩn bị trước khi gọi truy vấn minh họa.

### 6.2. Interface

```java
package com.example.persistence;

import org.apache.ibatis.annotations.Param;

public interface CustomerMapper {
    String findNameById(@Param("id") long id);
}
```

### 6.3. Mapper XML

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="com.example.persistence.CustomerMapper">
  <select id="findNameById" resultType="java.lang.String">
    SELECT display_name
    FROM customer
    WHERE id = #{id}
  </select>
</mapper>
```

Ba tên cần đối chiếu trực tiếp:

| Vị trí | Giá trị |
| --- | --- |
| Interface | `com.example.persistence.CustomerMapper` |
| Namespace XML | `com.example.persistence.CustomerMapper` |
| Tên phương thức và select ID | `findNameById` |

### 6.4. Cấu hình MyBatis

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE configuration
  PUBLIC "-//mybatis.org//DTD Config 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-config.dtd">
<configuration>
  <environments default="verification">
    <environment id="verification">
      <transactionManager type="JDBC"/>
      <dataSource type="UNPOOLED">
        <property name="driver" value="org.h2.Driver"/>
        <property name="url"
                  value="jdbc:h2:mem:mapper_diagnostics;DB_CLOSE_DELAY=-1"/>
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

Thông tin H2 cục bộ chỉ phục vụ ví dụ. Không thay cấu hình nguồn dữ liệu thực tế của ứng dụng bằng ví dụ này để sửa một lỗi liên kết Mapper.

### 6.5. Mã kiểm tra bootstrap và lời gọi thật

```java
package com.example;

import java.io.InputStream;
import java.sql.Connection;
import java.sql.Statement;
import com.example.persistence.CustomerMapper;
import org.apache.ibatis.io.Resources;
import org.apache.ibatis.session.Configuration;
import org.apache.ibatis.session.SqlSession;
import org.apache.ibatis.session.SqlSessionFactory;
import org.apache.ibatis.session.SqlSessionFactoryBuilder;

public final class MapperDiagnostics {
    private MapperDiagnostics() {
    }

    public static void main(String[] args) throws Exception {
        SqlSessionFactory factory;
        try (InputStream input =
                Resources.getResourceAsStream("mybatis-config.xml")) {
            factory = new SqlSessionFactoryBuilder().build(input);
        }

        verifyRegistration(factory);
        initializeFixture(factory);

        try (SqlSession session = factory.openSession()) {
            String name = session.getMapper(CustomerMapper.class)
                .findNameById(101L);

            if (!"Lan Nguyễn".equals(name)) {
                throw new IllegalStateException("Sai kết quả của lời gọi Mapper");
            }
        }

        System.out.println("PASS: Mapper, statement và luồng truy vấn tối thiểu");
    }

    private static void verifyRegistration(SqlSessionFactory factory) {
        Configuration configuration = factory.getConfiguration();
        if (!configuration.hasMapper(CustomerMapper.class)) {
            throw new IllegalStateException("CustomerMapper chưa được đăng ký");
        }

        String statementId =
            CustomerMapper.class.getName() + ".findNameById";
        if (!configuration.hasStatement(statementId)) {
            throw new IllegalStateException("Thiếu statement: " + statementId);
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
                    + "display_name VARCHAR(100) NOT NULL)");
                statement.executeUpdate("INSERT INTO customer "
                    + "(id, display_name) VALUES (101, 'Lan Nguyễn')");
            }
        }
    }
}
```

Chương trình tạo fixture một lần trong một cơ sở dữ liệu kiểm tra mới. Không chạy bước tạo bảng này vào nguồn dữ liệu nghiệp vụ có sẵn. Các câu SQL fixture là hằng số minh họa, còn giá trị truy vấn được gán qua tham số Mapper.

Hai bước kiểm tra được tách rõ:

- `verifyRegistration` chứng minh siêu dữ liệu cần thiết đã có.
- Lời gọi Mapper chứng minh SQL, JDBC và kết quả tối thiểu hoạt động với fixture.

Việc đăng ký thiếu được phát hiện trước khi dùng dữ liệu nghiệp vụ, thay vì đợi request đầu tiên vô tình gọi phương thức đó.

## 7. Nhóm nguyên nhân: Mapper chưa được đăng ký

### 7.1. Thiếu khai báo mappers hoặc thiếu addMapper

Ứng dụng thuần tạo factory từ một Configuration không chứa interface. Dù lớp Java đã được biên dịch, `session.getMapper` vẫn không thể tạo proxy theo registry của factory đó.

Cách xử lý là chọn một con đường đăng ký phù hợp với cách tổ chức SQL. Không chỉ sửa import của interface hoặc thêm một lớp implementation thủ công.

### 7.2. Package quét không chứa interface thực tế

Ví dụ cấu hình quét `com.example.mapper` trong khi interface ở `com.example.persistence`. Cần sửa package gốc theo cấu trúc thật của ứng dụng.

Không dùng tên đường dẫn hệ thống tệp làm tên package. Package Java dùng dấu chấm; đường dẫn tài nguyên classpath dùng dấu `/`.

### 7.3. Factory A đã đăng ký nhưng phiên đến từ factory B

Ứng dụng có nhiều nguồn dữ liệu có thể dựng nhiều factory. Một interface đã có trong registry của factory A không tự xuất hiện trong factory B.

Cần kiểm tra factory mà service/DAO thực tế sử dụng, không chỉ một bean cấu hình có tên quen thuộc. Một bài kiểm tra khởi tạo factory A thành công không chứng minh đường gọi đang chạy qua A.

### 7.4. Interface trùng tên ở package khác

Hai interface cùng có tên ngắn `CustomerMapper` nhưng tên đầy đủ khác nhau là hai kiểu khác nhau. Kiểm tra import của caller và namespace XML đầy đủ.

Trong môi trường classloader phức tạp, hai lớp cùng tên đầy đủ nhưng được nạp bởi các classloader khác nhau cũng có thể có identity kiểu khác nhau. Chỉ xét khả năng này sau khi các lỗi package, factory và đóng gói phổ biến đã được loại trừ.

## 8. Nhóm nguyên nhân: interface đã có nhưng statement thiếu

### 8.1. Sai namespace

Ví dụ sai:

```xml
<mapper namespace="com.example.mapper.CustomerMapper">
  <select id="findNameById" resultType="java.lang.String">
    SELECT display_name FROM customer WHERE id = #{id}
  </select>
</mapper>
```

Trong khi interface thuộc `com.example.persistence.CustomerMapper`, câu lệnh trên được định danh trong namespace khác. Sửa namespace theo interface dự kiến và kiểm tra lại resource đã được nạp.

### 8.2. Sai statement ID hoặc sai chữ hoa/thường

Phương thức `findNameById` không tự tìm statement có `id="findNameByID"` hay `id="getNameById"`.

Trong XML Mapper gắn với interface, dùng ID cục bộ là tên phương thức, còn namespace giữ tên đầy đủ của interface. Không thêm cả tên interface lần nữa vào ID để “chắc chắn đầy đủ”.

### 8.3. XML có trên máy nhưng không có trong runtime classpath

Một file trong cây nguồn không chứng minh nó đã được đóng gói. Cần kiểm tra tài nguyên của artifact và môi trường chạy:

- Có đặt XML trong vùng resources không.
- Có bị cấu hình đóng gói loại trừ không.
- Đường dẫn resource có đúng từ gốc classpath không.
- Có nhầm file chỉ nằm trong resources của test không.
- Artifact đang chạy có chứa bản XML mới hay chưa.

Nếu chuyển cấu hình chính vào thư mục con, không tự coi Mapper resource trở thành đường dẫn tương đối theo thư mục đó.

### 8.4. Đăng ký interface nhưng XML nằm ngoài vị trí tự tìm

Đăng ký lớp Mapper có thể tìm XML ở vị trí logic cùng interface. Nó không tự tìm tài nguyên trong thư mục `mapper/` tùy ý nếu chưa có khai báo nạp tài nguyên đó.

Cách sửa là thống nhất cấu trúc hoặc nạp XML tường minh. Không sao chép cùng một XML thành nhiều bản ở nhiều nơi mà không hiểu cơ chế nạp; việc này dễ tạo xung đột hoặc chạy nhầm phiên bản SQL.

### 8.5. Phương thức thiếu annotation SQL khi không dùng XML

Một interface được đăng ký bằng Java nhưng phương thức không có XML và cũng không có annotation/provider SQL tương ứng sẽ không có statement thông thường để thực thi.

Ví dụ dùng annotation thay cho XML có thể là:

```java
@Select("SELECT display_name FROM customer WHERE id = #{id}")
String findNameById(@Param("id") long id);
```

`@Select` thuộc `org.apache.ibatis.annotations.Select`. Khi chọn cách này, không đồng thời khai báo trùng statement cùng ID ở một XML khác chỉ để phòng lỗi.

### 8.6. Overload không tạo statement ID theo chữ ký Java

Hai phương thức:

```java
Customer find(String email);
Customer find(long id);
```

không tự tạo hai ID SQL dựa trên kiểu tham số. Việc liên kết statement thông thường dựa vào tên phương thức trong namespace, nên overload như vậy dễ mâu thuẫn.

Đặt tên riêng theo ý nghĩa truy vấn như `findByEmail` và `findById`, rồi khai báo statement tương ứng.

## 9. Những trường hợp nâng cao cần đọc nguyên nhân gốc

### 9.1. databaseId khiến một biến thể không được chọn

Nếu statement chỉ có biến thể dành cho một `databaseId` cụ thể, cấu hình hiện tại có thể không chọn nó. Ví dụ statement có `databaseId="postgresql"` trong khi Configuration không có databaseId tương ứng.

Kiểm tra giá trị hiệu lực:

```java
System.out.println(factory.getConfiguration().getDatabaseId());
```

Sau đó đối chiếu provider, tên database ID đã ánh xạ và các biến thể của statement. Không xóa thuộc tính databaseId tùy tiện khi SQL thực sự có cú pháp riêng của một hệ quản trị.

### 9.2. Statement còn phụ thuộc một định nghĩa chưa hợp lệ

Một select tham chiếu `resultMap="customerResult"` nhưng resultMap thiếu hoặc sai namespace có thể chưa được hoàn tất đúng. Tương tự với SQL fragment qua `<include>` hoặc cache reference.

Lỗi này cần sửa định nghĩa phụ thuộc. Thêm lại cùng select ở chỗ khác không làm resultMap cũ trở nên hợp lệ và có thể tạo thêm lỗi trùng statement.

### 9.3. Trùng định danh không phải thiếu định danh

Nếu MyBatis báo đã tồn tại một statement ID, cần tìm nguồn đăng ký trùng hoặc tài nguyên bị nạp theo các đường khác nhau. Đây là lỗi khác với missing statement.

Một số cơ chế MyBatis theo dõi tài nguyên đã nạp để tránh đọc lặp cùng nguồn. Vì vậy, không thể kết luận cứ có hai cấu hình nhắc cùng XML là luôn sinh cùng một loại lỗi; phải kiểm tra tài nguyên thực tế và key bị báo trùng.

### 9.4. ID ngắn bị mơ hồ

Với API gọi trực tiếp `SqlSession`, nhiều namespace có thể cùng chứa một ID ngắn như `findById`. Dùng ID đầy đủ giúp tránh mơ hồ:

```java
session.selectOne(
    "com.example.persistence.CustomerMapper.findNameById",
    101L
);
```

Lời gọi trực tiếp này không phải phương pháp sửa thay cho một Mapper liên kết sai. Nó chỉ cho thấy statement được định danh theo namespace và ID; vẫn cần duy trì hợp đồng Mapper đúng trong mã ứng dụng.

## 10. Chẩn đoán trong Spring và Spring Boot

### 10.1. Quét bean Mapper và nạp XML là hai bước liên quan

Một cấu hình quét interface có thể là:

```java
import org.mybatis.spring.annotation.MapperScan;

@MapperScan("com.example.persistence")
public class PersistenceConfiguration {
}
```

Đoạn trích giả định lớp cấu hình được Spring đưa vào application context phù hợp. `@MapperScan` của MyBatis–Spring khác với việc chỉ thêm `@ComponentScan` thông thường.

Theo cách quét mặc định phù hợp, MapperScan có thể đăng ký các interface mà không bắt buộc từng interface có `@Mapper`. Nếu dự án dùng bộ lọc annotation hoặc marker interface, phải xét điều kiện lọc thực tế.

Với starter Spring Boot, annotation `@Mapper` có thể được cơ chế auto-configuration nhận diện theo điều kiện của starter. Không giả định mọi môi trường Spring đều tự quét giống nhau khi chưa biết cách cấu hình.

### 10.2. Tài nguyên XML phải được nạp bởi factory tích hợp

Ví dụ cấu hình bằng file properties trong một ứng dụng dùng starter tương ứng:

```properties
mybatis.mapper-locations=classpath*:mapper/**/*.xml
```

Đây là cú pháp tài nguyên của lớp tích hợp Spring, không phải chuỗi wildcard có thể truyền nguyên trạng cho `<mapper resource="..."/>` của MyBatis core.

Nếu dự án tự khai báo `SqlSessionFactoryBean`, phải xác nhận bean đó được cấp mapper locations đúng. Không cho rằng một property auto-configuration sẽ luôn thay đổi mọi factory được dựng thủ công.

### 10.3. Nhiều factory cần ánh xạ rõ ràng

Ví dụ khi dự án đã định nghĩa bean factory riêng:

```java
@MapperScan(
    basePackages = "com.example.orders.persistence",
    sqlSessionFactoryRef = "ordersSqlSessionFactory"
)
public class OrdersPersistenceConfiguration {
}
```

Tên `ordersSqlSessionFactory` phải khớp bean thật. Kiểm tra cả nhóm Mapper, XML thuộc nhóm đó và transaction manager/datasource tương ứng.

Khi interface được đăng ký ở một factory nhưng Mapper proxy Spring lại dùng factory khác, lỗi có thể trông giống thiếu XML dù tài nguyên đã được đọc ở một nơi khác.

### 10.4. Không mở một factory mới để né lỗi của factory hiện tại

Tự dựng factory MyBatis thuần trong service Spring có thể làm một phép thử chạy được, nhưng không sửa cấu hình Mapper được inject. Nó còn có thể tách các lời gọi khỏi giao dịch Spring đang dự kiến.

Cần kiểm tra và sửa đúng bean/factory phục vụ luồng nghiệp vụ, sau đó xác minh qua Mapper mà service thực tế nhận được.

## 11. Quan sát tài nguyên và danh sách đăng ký có kiểm soát

Để kiểm tra classpath resource của ví dụ:

```java
System.out.println(
    Resources.getResourceURL("mapper/CustomerMapper.xml")
);
```

URL cho biết tài nguyên được tìm thấy ở đâu theo cơ chế nạp tương ứng. Tìm thấy URL chưa chứng minh factory hiện tại đã đọc tài nguyên ấy.

Nếu cần quan sát các Mapper đã đăng ký:

```java
for (Class<?> mapperType : factory.getConfiguration()
        .getMapperRegistry().getMappers()) {
    System.out.println(mapperType.getName());
}
```

Với statement, ưu tiên kiểm tra một ID đầy đủ đang gặp lỗi. Khi liệt kê tên statement để chẩn đoán, cần hiểu MyBatis có thể giữ cả tên đầy đủ và các tên rút gọn phục vụ tra cứu, nên số lượng tên không nhất thiết bằng số câu SQL nghiệp vụ.

Không dump toàn bộ cấu hình kết nối hoặc mọi tham số người dùng để xử lý lỗi đăng ký. Thường chỉ cần tên factory, tên interface, statement ID và vị trí tài nguyên cần thiết.

## 12. Kiểm tra lúc khởi động và giới hạn của fail-fast

Một kiểm tra rõ ràng cho các statement bắt buộc có thể giúp lỗi xuất hiện trước khi ứng dụng phục vụ request. Ví dụ chọn một số phương thức nghiệp vụ quan trọng và kiểm tra ID đầy đủ sau khi factory dựng xong.

Không nên viết một vòng lặp máy móc qua mọi method rồi yêu cầu mỗi method đều phải có statement cùng tên. Cần phân biệt:

- Phương thức abstract đại diện truy vấn/cập nhật.
- Phương thức default có thân Java.
- Các phương thức kế thừa và quy tắc tìm statement của chúng.
- Phương thức điều khiển đặc biệt, chẳng hạn được dùng để flush.
- Phương thức không thuộc hợp đồng Mapper cần ánh xạ SQL.

Kiểm tra metadata còn không thay thế kiểm tra tích hợp. Một statement có thể tồn tại nhưng SQL sai cú pháp, sai schema hoặc ánh xạ kết quả không đúng.

Quy trình vững hơn là kiểm tra registration cho những ID cần thiết, sau đó chạy các lời gọi nhỏ có fixture và kỳ vọng kết quả rõ ràng trong môi trường kiểm thử.

## 13. Trình tự xử lý một sự cố thực tế

1. **Giữ nguyên lỗi đầy đủ:** lấy interface/statement ID từ thông báo và đọc nguyên nhân lồng bên trong.
2. **Xác định factory:** tìm factory hoặc template mà đường gọi thực tế dùng.
3. **Kiểm tra hasMapper:** nếu thiếu, sửa cơ chế đăng ký/quét và factory liên quan.
4. **Kiểm tra statement:** nếu Mapper có mà statement thiếu, đối chiếu namespace, method name và nguồn SQL.
5. **Kiểm tra tài nguyên runtime:** xác nhận XML có trong artifact và đã được factory nạp theo đường đúng.
6. **Kiểm tra trường hợp đặc biệt:** databaseId, định nghĩa chưa hoàn tất, kế thừa hoặc overload.
7. **Gọi thử có dữ liệu biết trước:** xác minh SQL, tham số và kết quả sau khi liên kết đã đúng.

Mỗi lần thay đổi nên có một giả thuyết cụ thể, chẳng hạn “XML nằm ở mapper/ nhưng chỉ đăng ký class nên không được tìm theo vị trí đồng package”. Sau sửa, kiểm tra lại đúng điểm đó và lời gọi thực tế.

Không đánh dấu thành công chỉ vì một thông báo lỗi cũ biến mất nhưng chương trình chuyển sang trả null từ một data source khác.

## 14. Bài tập củng cố

### Bài tập 1: Phân loại lỗi

`getMapper(CustomerMapper.class)` báo interface không có trong MapperRegistry. Có nên sửa ngay `resultMap` không?

**Gợi ý:** chưa. Điểm đứt nằm ở đăng ký interface trong factory đang dùng; resultMap chỉ có ý nghĩa sau khi nguồn ánh xạ đã được nạp đúng.

### Bài tập 2: Đọc liên kết tên

Interface ở `com.example.persistence.CustomerMapper`, phương thức `findNameById`, XML namespace là `com.example.mapper.CustomerMapper`. Định danh nào mà phương thức trực tiếp mong đợi, và lỗi nằm ở đâu?

**Gợi ý:** mong đợi `com.example.persistence.CustomerMapper.findNameById`; namespace XML đang khác package.

### Bài tập 3: Giải thích đăng ký chưa đủ

`hasMapper` trả true nhưng gọi phương thức vẫn báo invalid bound statement. Hãy nêu ba nguyên nhân có thể xảy ra.

**Gợi ý:** XML chưa được nạp, statement ID sai tên hoặc phương thức không có XML/annotation SQL. Ngoài ra còn phải xét factory và các định nghĩa có điều kiện như databaseId.

### Bài tập 4: Phân biệt tìm thấy file và đã nạp

`Resources.getResourceURL` tìm được Mapper XML nhưng Configuration vẫn thiếu statement. Hai kết quả này có mâu thuẫn không?

**Gợi ý:** không. Tài nguyên nhìn thấy trong classpath chưa có nghĩa factory đã đọc nó hoặc nội dung tạo đúng ID cần dùng.

### Bài tập 5: Xử lý nhiều factory

Một kiểm tra với factory A thành công, nhưng service dùng Mapper gắn với factory B vẫn lỗi. Cần sửa gì trước khi sao chép XML sang nhiều nơi?

**Gợi ý:** xác định nhóm Mapper, nguồn dữ liệu và đường đăng ký của factory B; cấu hình quét và mapper locations phải trỏ đúng chủ sở hữu dự kiến.

### Bài tập 6: Phân biệt thiếu statement và sai tham số

Thông báo cho biết tham số `customerId` không tồn tại và liệt kê các tên hiện có. Có thể kết luận statement chưa đăng ký không?

**Gợi ý:** không. Đường thực thi đã đi tới xử lý tham số; cần đối chiếu `@Param`, thuộc tính object đầu vào và biểu thức trong SQL.

## 15. Những nguyên tắc cần giữ

Đăng ký Mapper và đăng ký statement là hai điều kiện khác nhau. Kiểm tra chúng trên đúng Configuration của factory phục vụ lời gọi, rồi đối chiếu tên đầy đủ của interface, namespace và phương thức.

Tài nguyên trong cây nguồn, tài nguyên nhìn thấy ở runtime và tài nguyên đã được factory nạp là ba trạng thái cần phân biệt. Với Spring, quét bean và nạp XML cũng phải cùng hướng tới đúng factory.

Sau khi siêu dữ liệu đầy đủ, xác minh bằng một lời gọi thật với dữ liệu biết trước. Cách này tạo nền tảng rõ ràng cho các phần tiếp theo về tham số, resultMap, SQL động, TypeHandler, giao dịch và tối ưu truy vấn.