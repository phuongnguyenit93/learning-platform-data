# Tổ chức tài nguyên mybatis-config.xml và Mapper XML

## 1. Mục tiêu của cách tổ chức tài nguyên

Trong module MYBATIS, ứng dụng chủ động viết SQL và dùng MyBatis để ánh xạ tham số, kết quả về đối tượng Java một cách nhất quán. SQL, result map, khai báo cache hoặc TypeHandler chỉ phát huy tác dụng khi chúng được nạp vào đúng cấu hình. Vì vậy, bố trí tài nguyên là một phần của thiết lập ứng dụng, không chỉ là lựa chọn thư mục cho đẹp.

Bài học thuộc chương **Thiết lập**, tập trung vào hai nhóm tài nguyên:

- `mybatis-config.xml`: cấu hình chung của một cấu hình MyBatis, chẳng hạn settings, alias, handler, environment và danh sách Mapper.
- Mapper XML: định nghĩa namespace, SQL, tham số, ánh xạ kết quả và những khai báo thuộc phạm vi Mapper.

Tên `mybatis-config.xml` là quy ước thông dụng. MyBatis core không tự tìm mọi file mang tên đó; ứng dụng phải truyền đúng tài nguyên vào quá trình bootstrap. Mapper XML cũng không tự được nạp chỉ vì có trong một thư mục tên `mapper`.

Sau bài học, bạn có thể bố trí một dự án Java thuần, giải thích đường dẫn classpath, chọn một cách đăng ký Mapper rõ ràng, kiểm tra tài nguyên sau đóng gói và nhận ra điểm khác biệt khi tích hợp Spring Boot.

## 2. Phân chia trách nhiệm của các file

| Tài nguyên/thành phần | Nên chứa | Không nên chịu trách nhiệm |
| --- | --- | --- |
| `mybatis-config.xml` | Settings, aliases, handlers, plugin, environment nếu dùng Java thuần, đăng ký Mapper | Mã nghiệp vụ hoặc SQL của mọi chức năng dồn vào một file |
| `CustomerMapper.xml` | Statement và result map thuộc phạm vi khách hàng | URL kết nối hay mật khẩu môi trường |
| `db.properties` | Giá trị cấu hình kết nối phù hợp với môi trường học tập | Statement SQL hoặc result map |
| `CustomerMapper.java` | Hợp đồng phương thức và tên tham số | Đường dẫn hệ điều hành đến XML |
| Lớp bootstrap hoặc tích hợp framework | Chọn tài nguyên, DataSource, factory và vòng đời | Tự dò tài nguyên theo thư mục hiện hành của shell |

Tách trách nhiệm giúp hiểu đúng lỗi. Không tìm thấy file cấu hình là lỗi định vị tài nguyên; không có statement trong cấu hình là lỗi nạp hoặc đăng ký; SQL sai là lỗi ở một lớp khác. Không giải quyết cả ba bằng cách sao chép XML sang nhiều thư mục.

## 3. Cấu trúc dự án Java thuần

Một cách bố trí dễ kiểm soát là đặt toàn bộ tài nguyên dưới `src/main/resources`, tách khỏi source Java:

```text
src/
├── main/
│   ├── java/
│   │   └── example/shop/
│   │       ├── bootstrap/MyBatisBootstrap.java
│   │       ├── customer/Customer.java
│   │       └── customer/CustomerMapper.java
│   └── resources/
│       ├── mybatis-config.xml
│       ├── db.properties
│       └── mapper/
│           └── customer/
│               └── CustomerMapper.xml
└── test/
    ├── java/
    └── resources/
        └── mybatis-config-test.xml
```

Đây là cấu trúc minh họa; bài học không yêu cầu tạo thêm file vào kho nội dung đang học. Những đường dẫn dưới đây là đường dẫn cho ứng dụng ví dụ.

Sau khi build theo cấu hình resources thông thường, nội dung trong `src/main/resources` được đưa vào classpath đầu ra. Classpath resource lúc chạy là:

```text
mybatis-config.xml
mapper/customer/CustomerMapper.xml
```

Không phải:

```text
src/main/resources/mybatis-config.xml
src/main/resources/mapper/customer/CustomerMapper.xml
```

Tương tự, `src/test/resources` phục vụ classpath kiểm thử theo cấu hình build thông thường, không phải nơi đặt tài nguyên mà ứng dụng production bắt buộc cần.

### Vì sao không đặt XML tùy ý trong src/main/java?

Nhiều công cụ build chỉ biên dịch `.java` ở source root, còn việc sao chép tài nguyên được cấu hình ở resource root. Nếu đặt XML bên cạnh Java trong `src/main/java`, IDE có thể giúp ứng dụng chạy cục bộ nhưng bản đóng gói lại thiếu XML.

Nếu muốn tài nguyên có đường dẫn tương ứng package, vẫn có thể tạo cùng cấu trúc package dưới `src/main/resources`. Cách này giữ quy tắc đóng gói tài nguyên rõ ràng mà không cần dựa vào hành vi sao chép đặc biệt của IDE.

## 4. Ví dụ cấu hình Java thuần

### 4.1. mybatis-config.xml

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE configuration
  PUBLIC "-//mybatis.org//DTD Config 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-config.dtd">
<configuration>
  <properties resource="db.properties"/>

  <settings>
    <setting name="mapUnderscoreToCamelCase" value="true"/>
  </settings>

  <typeAliases>
    <typeAlias alias="Customer"
               type="example.shop.customer.Customer"/>
  </typeAliases>

  <environments default="local">
    <environment id="local">
      <transactionManager type="JDBC"/>
      <dataSource type="POOLED">
        <property name="driver" value="org.postgresql.Driver"/>
        <property name="url" value="${db.url}"/>
        <property name="username" value="${db.username}"/>
        <property name="password" value="${db.password}"/>
      </dataSource>
    </environment>
  </environments>

  <mappers>
    <mapper resource="mapper/customer/CustomerMapper.xml"/>
  </mappers>
</configuration>
```

Ví dụ dùng PostgreSQL. Ứng dụng cần có MyBatis và JDBC driver PostgreSQL; phiên bản dependency cần phù hợp với dự án đang sử dụng.

Thứ tự phần tử cấp cao phải tuân theo cấu trúc XML MyBatis: `properties`, `settings`, `typeAliases`, `typeHandlers`, `objectFactory`, `objectWrapperFactory`, `reflectorFactory`, `plugins`, `environments`, `databaseIdProvider`, `mappers`. Các phần không dùng có thể bỏ qua, nhưng không tùy ý đảo thứ tự phần có dùng.

Alias `Customer` chỉ giúp rút gọn tên kiểu Java trong XML. Nó không đổi namespace của Mapper, không đặt tên bảng và không sinh SQL tự động.

### 4.2. db.properties

```properties
db.url=jdbc:postgresql://localhost:5432/shop
db.username=shop_app
db.password=replace_with_local_password
```

Đây là giá trị minh họa cho môi trường học tập. Thông tin xác thực thật cần đi theo cơ chế cấu hình của môi trường triển khai. Khi build, ứng dụng cũng có thể truyền đối tượng `Properties` để ghi đè placeholder; MyBatis core không tự coi `${db.password}` là yêu cầu đọc secret từ hệ điều hành.

Đường dẫn `resource="db.properties"` được tra trên classpath. Nếu chuyển cấu hình chính sang `config/mybatis-config.xml`, đường dẫn đó vẫn không tự trở thành `config/db.properties`. Khi muốn đặt properties trong `config`, phải khai báo `resource="config/db.properties"`.

### 4.3. Đối tượng kết quả

```java
package example.shop.customer;

public class Customer {
    private Long id;
    private String fullName;
    private String email;

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public String getFullName() {
        return fullName;
    }

    public void setFullName(String fullName) {
        this.fullName = fullName;
    }

    public String getEmail() {
        return email;
    }

    public void setEmail(String email) {
        this.email = email;
    }
}
```

### 4.4. Mapper interface

```java
package example.shop.customer;

import org.apache.ibatis.annotations.Param;

public interface CustomerMapper {
    Customer findById(@Param("id") long id);
}
```

Trong Java thuần, không cần annotation Spring để interface tồn tại. Việc đăng ký với MyBatis được thực hiện bằng cấu hình. Các annotation như `@Param` vẫn thuộc MyBatis và phục vụ ràng buộc tham số.

### 4.5. Mapper XML

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="example.shop.customer.CustomerMapper">
  <resultMap id="customerMap" type="Customer">
    <id property="id" column="id"/>
    <result property="fullName" column="full_name"/>
    <result property="email" column="email"/>
  </resultMap>

  <select id="findById" resultMap="customerMap">
    SELECT id, full_name, email
    FROM customer
    WHERE id = #{id,jdbcType=BIGINT}
  </select>
</mapper>
```

Tài nguyên có đường dẫn `mapper/customer/CustomerMapper.xml`, còn namespace là `example.shop.customer.CustomerMapper`. Hai chuỗi phục vụ hai việc khác nhau:

- Đường dẫn tài nguyên giúp tìm file XML.
- Namespace giúp định danh các khai báo bên trong và liên kết với interface khi dùng Mapper proxy.

Không cần đổi namespace thành `mapper.customer.CustomerMapper` chỉ để giống đường dẫn XML.

`resultMap` được viết tường minh để thể hiện rõ quan hệ `full_name` và `fullName`. Trong ví dụ đơn giản, có thể dùng `resultType` cùng cấu hình ánh xạ tên cột, nhưng cách đó không thay đổi quy tắc tìm tài nguyên.

### 4.6. Nạp cấu hình và sử dụng Mapper

```java
package example.shop.bootstrap;

import java.io.IOException;
import java.io.InputStream;
import org.apache.ibatis.io.Resources;
import org.apache.ibatis.session.SqlSession;
import org.apache.ibatis.session.SqlSessionFactory;
import org.apache.ibatis.session.SqlSessionFactoryBuilder;
import example.shop.customer.Customer;
import example.shop.customer.CustomerMapper;

public final class MyBatisBootstrap {
    private MyBatisBootstrap() {
    }

    public static SqlSessionFactory createFactory() throws IOException {
        try (InputStream input = Resources.getResourceAsStream(
                "mybatis-config.xml")) {
            return new SqlSessionFactoryBuilder().build(input);
        }
    }

    public static void main(String[] args) throws IOException {
        SqlSessionFactory factory = createFactory();

        try (SqlSession session = factory.openSession()) {
            Customer customer = session.getMapper(CustomerMapper.class)
                    .findById(1L);
            System.out.println(
                    customer == null ? "Không tìm thấy" : customer.getFullName());
        }
    }
}
```

Khởi tạo factory một lần cho cấu hình ứng dụng, sau đó mở session trong phạm vi công việc. Cấu hình ví dụ tạo pool do ứng dụng sở hữu; khi thiết kế vòng đời hoàn chỉnh, ứng dụng cần quản lý cả việc đóng pool lúc dừng. Đóng session không đồng nghĩa đóng toàn bộ DataSource.

Để truy vấn được, cần database có bảng `customer` với các cột tương ứng, chẳng hạn:

```sql
CREATE TABLE customer (
    id BIGINT PRIMARY KEY,
    full_name VARCHAR(200) NOT NULL,
    email VARCHAR(255)
);

INSERT INTO customer (id, full_name, email)
VALUES (1, 'Nguyễn Minh An', 'an@example.test');
```

Không cần database để hiểu đường dẫn tài nguyên, nhưng tạo factory và chạy truy vấn là hai mức kiểm tra khác nhau.

## 5. Classpath resource và đường dẫn hệ điều hành

### 5.1. Đọc từ classpath

Trong ví dụ:

```java
Resources.getResourceAsStream("mybatis-config.xml");
```

Chuỗi trên được dùng để tìm tài nguyên thông qua cơ chế classloader mà MyBatis hỗ trợ. Không phụ thuộc vào thư mục hiện hành của terminal. Việc chạy từ IDE, một thư mục khác hoặc JAR vẫn có thể dùng cùng tên tài nguyên nếu file được đóng gói và classloader đọc được.

Với `<mapper resource="mapper/customer/CustomerMapper.xml"/>`, tên bắt đầu từ gốc classpath, không bắt đầu từ vị trí của `mybatis-config.xml`. Nếu chuyển cấu hình chính vào `config/`, Mapper không tự đổi thành `config/mapper/customer/CustomerMapper.xml`.

Sử dụng dấu `/` trong tên resource, kể cả khi máy phát triển là Windows. Tên classpath không phải đường dẫn ổ đĩa và không cần dấu `\`.

### 5.2. Đọc file ngoài ứng dụng

Nếu chủ đích dùng cấu hình nằm ngoài bản đóng gói, ứng dụng có thể tự mở stream bằng API file rồi truyền vào builder. Đây là một chiến lược triển khai riêng, cần xác định đường dẫn và quyền truy cập.

```java
try (InputStream input = java.nio.file.Files.newInputStream(
        java.nio.file.Path.of(args[0]))) {
    SqlSessionFactory factory = new SqlSessionFactoryBuilder().build(input);
    // Truyền factory cho các thành phần sử dụng tiếp theo.
}
```

Đoạn này dùng `Path.of`, cần Java 11 trở lên và cần kiểm tra đầu vào `args` trong ứng dụng hoàn chỉnh. Việc cấu hình chính được đọc từ file ngoài không làm `<mapper resource="...">` tự chuyển sang tìm tương đối trong thư mục chứa file đó. Khai báo `resource` vẫn dùng classpath.

Không cố biến một resource trong JAR thành `File` thông thường. URL của resource có thể biểu diễn một mục trong archive; cách đọc bằng stream phù hợp hơn khi chỉ cần nội dung.

### 5.3. Những tiền tố thuộc các cơ chế khác nhau

| Nơi khai báo | Ví dụ phù hợp | Cơ chế |
| --- | --- | --- |
| MyBatis core, mapper resource | `mapper/customer/CustomerMapper.xml` | Tên tài nguyên classpath |
| MyBatis core, mapper url | URL đầy đủ như `file:///...` | Nạp theo URL; cần tài nguyên thực tế tương ứng |
| Spring, config location | `classpath:mybatis-config.xml` | Spring Resource |
| Spring, mapper locations | `classpath*:mapper/**/*.xml` | Bộ phân giải mẫu tài nguyên của Spring |

Không đặt `classpath:` vào `<mapper resource="...">` của MyBatis core rồi mong nó được hiểu như Spring Resource. Tương tự, MyBatis core không tự mở rộng `**/*.xml` trong một thuộc tính `resource`.

## 6. Chọn cách đăng ký Mapper

### 6.1. Đăng ký XML bằng resource

```xml
<mappers>
  <mapper resource="mapper/customer/CustomerMapper.xml"/>
  <mapper resource="mapper/order/OrderMapper.xml"/>
</mappers>
```

Cách này phù hợp khi XML tập trung trong thư mục `mapper`. Danh sách tường minh giúp biết tài nguyên nào được nạp, nhưng phải cập nhật khi thêm Mapper.

Khi namespace là tên một interface tồn tại, MyBatis có thể liên kết interface đó trong quá trình phân tích XML. Vì vậy, với ví dụ Java thuần, đăng ký đúng XML cùng namespace là đủ cho đường sử dụng `session.getMapper(CustomerMapper.class)`.

Một Mapper XML chỉ chứa fragment hoặc ánh xạ dùng chung cũng có thể dùng namespace không trỏ tới interface. Không bắt buộc tạo một interface rỗng chỉ để chứa các fragment XML.

### 6.2. Đăng ký interface bằng class

```xml
<mappers>
  <mapper class="example.shop.customer.CustomerMapper"/>
</mappers>
```

MyBatis phân tích annotation trên interface và có thể tìm XML theo đường dẫn tương ứng tên đầy đủ interface:

```text
example/shop/customer/CustomerMapper.xml
```

Nếu chọn cách này, bố trí tài nguyên như sau:

```text
src/main/java/example/shop/customer/CustomerMapper.java
src/main/resources/example/shop/customer/CustomerMapper.xml
```

File được đưa lên classpath cùng đường dẫn logic với package interface. XML vẫn nằm ở resource root trong source tree.

Đăng ký interface không tự tìm XML ở mọi thư mục. Nếu XML vẫn ở `mapper/customer/CustomerMapper.xml`, nó không khớp quy ước cùng package ở trên; cần một cơ chế nạp XML rõ ràng.

### 6.3. Đăng ký theo package

```xml
<mappers>
  <package name="example.shop.customer"/>
</mappers>
```

MyBatis quét để đăng ký các Mapper interface phù hợp trong package. Đây không phải phép quét mọi XML bên dưới một thư mục resource tên `mapper`.

Nếu Mapper dùng XML, quy ước cùng đường dẫn package có thể hỗ trợ tìm tài nguyên tương ứng. Nếu XML tách sang thư mục khác, cần đăng ký tài nguyên theo chiến lược phù hợp. Những file chỉ có fragment mà không có interface cũng cần được nạp bằng cơ chế riêng.

### 6.4. Một quy ước chủ đạo cho mỗi nhóm tài nguyên

Nên chọn và ghi rõ quy ước mà nhóm phát triển áp dụng:

| Nhu cầu | Cách bố trí phù hợp |
| --- | --- |
| Java thuần, ít Mapper, muốn nạp tường minh | XML trong `resources/mapper/...`, liệt kê bằng `resource` |
| Muốn interface và XML cùng đường dẫn logic | XML dưới `resources/<package>/`, đăng ký interface hoặc package |
| Spring Boot, muốn gom XML theo thư mục chức năng | Thư mục `mapper/...` và `mapper-locations` của tích hợp |
| Có SQL fragment chung, không có interface | Đăng ký resource hoặc bảo đảm bộ nạp tài nguyên có chọn file đó |

Không thêm cùng một nhóm XML vào nhiều cơ chế chỉ để bảo đảm “chắc chắn được nạp”. MyBatis có theo dõi tài nguyên đã nạp, nhưng chồng lấn cơ chế, tên tài nguyên khác nhau hoặc bản sao XML vẫn có thể gây đăng ký trùng. Cần truy được mỗi tài nguyên được phát hiện và nạp theo cách nào.

## 7. Namespace, statement ID và tham chiếu XML

### 7.1. Quan hệ với interface

Với:

```text
Interface: example.shop.customer.CustomerMapper
Method:    findById
```

Khai báo XML tương ứng là:

```xml
<mapper namespace="example.shop.customer.CustomerMapper">
  <select id="findById" resultMap="customerMap">
    ...
  </select>
</mapper>
```

ID đầy đủ là `example.shop.customer.CustomerMapper.findById`. Tên file `CustomerMapper.xml` là quy ước dễ đọc; khi nạp tường minh bằng resource, việc tìm statement phụ thuộc namespace và ID đã đăng ký, không phụ thuộc tên file đơn lẻ.

Không dùng tên package cũ sau khi di chuyển interface. Refactor Java có thể không cập nhật mọi chuỗi namespace trong XML; cần kiểm tra chúng cùng nhau.

### 7.2. Tài nguyên chung và include

Giả sử tách danh sách cột dùng chung vào `mapper/common/CustomerColumns.xml`:

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="example.shop.sql.CustomerColumns">
  <sql id="baseColumns">
    id, full_name, email
  </sql>
</mapper>
```

Trong Mapper khách hàng:

```xml
<select id="findById" resultMap="customerMap">
  SELECT
  <include refid="example.shop.sql.CustomerColumns.baseColumns"/>
  FROM customer
  WHERE id = #{id,jdbcType=BIGINT}
</select>
```

Và đăng ký cả hai tài nguyên:

```xml
<mappers>
  <mapper resource="mapper/common/CustomerColumns.xml"/>
  <mapper resource="mapper/customer/CustomerMapper.xml"/>
</mappers>
```

`refid` là định danh fragment trong namespace, không phải đường dẫn file. `<include>` không đọc một file XML tùy ý trên ổ đĩa. Tài nguyên chứa fragment cần được nạp vào cùng `Configuration`.

Ví dụ đăng ký fragment trước để dễ theo dõi phụ thuộc. Khi tham chiếu liên file phức tạp, đừng dựa vào thứ tự ngẫu nhiên của wildcard để che lỗi thiếu khai báo. Chỉ tách fragment khi có giá trị tái sử dụng rõ ràng; tách mọi cột thành một tài nguyên riêng làm việc đọc SQL khó hơn.

### 7.3. Tránh ID trùng khi chia file

Nếu hai XML cùng namespace và cùng khai báo `findById`, việc đổi tên file không làm chúng trở thành hai statement khác nhau. Hãy giữ namespace và ID duy nhất trong cấu hình.

Không chia một Mapper thành nhiều file chỉ dựa trên tên `CustomerMapper-1.xml`, `CustomerMapper-2.xml` mà thiếu quy ước sở hữu statement. Tách theo một interface/phạm vi nghiệp vụ rõ ràng thường dễ kiểm soát hơn.

## 8. Phân biệt cấu hình Java thuần và Spring Boot

### 8.1. Java thuần

Ứng dụng tự chịu trách nhiệm đọc cấu hình, chọn environment, tạo factory, quản lý session và DataSource. Phần `<environments>` ở ví dụ đầu bài có ý nghĩa trong ngữ cảnh đó.

MyBatis core không mặc định đọc `application.properties`, không tự hiểu `mybatis.mapper-locations` và không tự tạo các bean Spring.

### 8.2. Spring Boot với MyBatis starter

Khi dùng cơ chế tích hợp phù hợp, Spring Boot có thể tạo và quản lý DataSource, `SqlSessionFactory` cùng Mapper bean. Ví dụ cấu hình properties cho trường hợp một DataSource:

```properties
spring.datasource.url=jdbc:postgresql://localhost:5432/shop
spring.datasource.username=shop_app
spring.datasource.password=${DB_PASSWORD}

mybatis.config-location=classpath:mybatis-config.xml
mybatis.mapper-locations=classpath*:mapper/**/*.xml
```

Ở ví dụ này, `${DB_PASSWORD}` do cơ chế cấu hình Spring giải quyết. Không suy ra MyBatis core cũng tự đọc biến môi trường với mọi placeholder có hình thức tương tự.

File `mybatis-config.xml` có thể chỉ chứa phần cấu hình MyBatis cần thiết:

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE configuration
  PUBLIC "-//mybatis.org//DTD Config 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-config.dtd">
<configuration>
  <settings>
    <setting name="mapUnderscoreToCamelCase" value="true"/>
  </settings>
  <typeAliases>
    <typeAlias alias="Customer"
               type="example.shop.customer.Customer"/>
  </typeAliases>
</configuration>
```

Đây là **biến thể Spring** thay cho cấu hình Java thuần đầu bài. DataSource và giao dịch do tích hợp Spring quản lý; không sao chép nguyên `<environments>` để mong nó thay thế cấu hình DataSource của Spring.

Trong biến thể này, các XML ở `mapper/...` được chọn qua `mapper-locations`; không cần liệt kê lại cùng nhóm XML trong `<mappers>`. Interface được đăng ký làm Mapper bean bằng cơ chế scan, ví dụ trên một lớp cấu hình Spring:

```java
@Configuration
@MapperScan("example.shop.customer")
public class MyBatisMapperConfiguration {
}
```

Các annotation ở đây lần lượt thuộc `org.springframework.context.annotation.Configuration` và `org.mybatis.spring.annotation.MapperScan`.

Hai việc cần phân biệt:

- Scan interface giúp tạo Mapper bean có thể tiêm vào service.
- Nạp Mapper XML giúp đăng ký SQL và ánh xạ vào cấu hình tương ứng.

Có cơ chế tìm XML cùng package trong một số đường đăng ký interface, nhưng không suy luận rằng scan interface sẽ tự nạp XML ở bất kỳ thư mục nào. Quy ước `mapper-locations` giúp khai báo rõ vị trí XML tách khỏi package Java.

Khi đã dùng `config-location`, nên đặt settings trong file đó theo cách tổ chức đã chọn, tránh đồng thời cấu hình chồng lấn bằng `mybatis.configuration.*`. Cần theo hợp đồng của cơ chế tích hợp đang dùng thay vì hy vọng hai nguồn được trộn theo một thứ tự tùy ý.

### 8.3. Nhiều factory hoặc nhiều module

Với nhiều DataSource/factory, phải gắn đúng nhóm interface và đúng tập XML vào từng factory. Một Mapper được tạo từ factory A không nhìn thấy statement chỉ nạp trong factory B.

`classpath*:` của Spring cho phép tìm tài nguyên phù hợp ở nhiều vị trí classpath, hữu ích khi XML nằm trong nhiều dependency JAR. Đồng thời, mẫu quá rộng có thể nạp nhầm Mapper của module không thuộc factory hiện tại.

Nên có quy ước đủ cụ thể, chẳng hạn `mapper/customer/**` và `mapper/billing/**` cho các nhóm dữ liệu khác nhau. Với nhiều dependency có tài nguyên cùng tên, chỉ định tài nguyên bằng đường dẫn duy nhất giúp giảm xung đột.

## 9. Tổ chức cho kiểm thử và môi trường triển khai

### 9.1. Không sao chép toàn bộ Mapper sang test resources

Kiểm thử tích hợp nên sử dụng Mapper production khi mục tiêu là xác minh SQL và ánh xạ của ứng dụng. Sao chép XML sang `src/test/resources` có thể tạo một bản khác với bản triển khai thực tế.

Nếu cần cấu hình riêng, dùng tên rõ ràng như `mybatis-config-test.xml` và chọn nó tường minh. Với Java thuần, cấu hình test có thể dùng environment hoặc properties riêng nhưng vẫn tham chiếu cùng tài nguyên Mapper production.

Đặt một file cùng tên ở test resources có thể che bản production tùy thứ tự classpath. Vì vậy, test chạy được chưa chứng minh bản production đã được kiểm tra nếu cả hai chứa các XML cùng đường dẫn logic.

### 9.2. Thay giá trị, giữ hợp đồng tài nguyên

Những thứ thường thay theo môi trường là URL, thông tin xác thực và cấu hình vận hành. Namespace, statement ID và vị trí Mapper cần giữ ổn định trừ khi có chủ đích thay đổi kiến trúc.

Đừng tạo ba bộ Mapper giống nhau cho local, test và production chỉ để đổi URL kết nối. Việc đó làm SQL dễ lệch giữa môi trường. Nếu thực sự có SQL riêng theo hệ quản trị, dùng một chiến lược lựa chọn biến thể rõ ràng, chẳng hạn cấu hình `databaseIdProvider` phù hợp.

### 9.3. Sau đóng gói, kiểm tra nội dung tài nguyên

Một JAR Java thông thường có thể chứa:

```text
mybatis-config.xml
mapper/customer/CustomerMapper.xml
example/shop/customer/Customer.class
example/shop/customer/CustomerMapper.class
```

Trong executable JAR của Spring Boot, tài nguyên ứng dụng thường nằm dưới `BOOT-INF/classes/`, còn dependency nằm dưới `BOOT-INF/lib/`. Đây là cách đóng gói, không phải lý do đổi tên resource thành `BOOT-INF/classes/mapper/...` trong cấu hình. Classloader của ứng dụng cung cấp lớp trừu tượng cho việc đọc classpath.

Có thể kiểm tra danh sách mục của một JAR bằng công cụ JDK:

```text
jar tf shop-app.jar
```

Lệnh trên là hướng dẫn để người học tự kiểm tra artifact của mình. Cần tìm đúng XML, đúng chữ hoa/chữ thường và không có các bản sao ngoài dự kiến.

Nếu build tùy chỉnh chỉ giữ một số phần mở rộng resources, cần bảo đảm `.xml` không bị loại. Resource filtering cũng phải có chủ đích: công cụ build không nên vô tình thay `${...}` hoặc làm đổi encoding của Mapper trước khi MyBatis đọc nó.

## 10. Quy trình kiểm tra từ tài nguyên đến truy vấn

### Bước 1: Tài nguyên có trên classpath không?

```java
String resource = "mapper/customer/CustomerMapper.xml";
ClassLoader loader = Thread.currentThread().getContextClassLoader();
java.net.URL location = loader.getResource(resource);

if (location == null) {
    throw new IllegalStateException("Thiếu tài nguyên: " + resource);
}
System.out.println(location);
```

Đây là phép kiểm tra bằng context classloader; nếu ứng dụng dùng cơ chế classloader đặc biệt, cần kiểm tra đúng loader mà quá trình bootstrap sử dụng. URL trả về có thể chỉ tài nguyên trong JAR, không chỉ file trên ổ đĩa.

Để tìm bản sao cùng đường dẫn theo loader đó:

```java
java.util.Enumeration<java.net.URL> locations = loader.getResources(resource);
while (locations.hasMoreElements()) {
    System.out.println(locations.nextElement());
}
```

Nhiều kết quả có thể chỉ ra dependency hoặc test resources đang cung cấp thêm một bản cùng tên. Không sửa bằng cách cố định đường dẫn tuyệt đối tới máy phát triển.

### Bước 2: Cấu hình có parse được không?

Tạo factory bằng tài nguyên được chọn tường minh. Nếu lỗi, xem chuỗi nguyên nhân và tên resource đang được phân tích. XML đúng cú pháp tổng quát vẫn có thể sai cấu trúc MyBatis, sai lớp alias, thiếu fragment hoặc tham chiếu result map không tồn tại.

### Bước 3: Mapper và statement có được đăng ký không?

```java
org.apache.ibatis.session.Configuration configuration =
        factory.getConfiguration();

boolean mapperPresent = configuration.hasMapper(CustomerMapper.class);
boolean statementPresent = configuration.hasStatement(
        "example.shop.customer.CustomerMapper.findById");

System.out.println("Mapper: " + mapperPresent);
System.out.println("Statement: " + statementPresent);
```

Hai kiểm tra có ý nghĩa khác nhau. Interface có thể đã được đăng ký nhưng phương thức chưa có SQL tương ứng. Với nhiều factory, thực hiện trên đúng cấu hình mà service đang sử dụng.

### Bước 4: Truy vấn đại diện có chạy đúng không?

Sau khi xác nhận tài nguyên và đăng ký, mới kiểm tra connection, SQL và ánh xạ trên database tương ứng. Tạo factory thành công chưa bảo đảm mọi SQL đúng, database truy cập được hoặc mật khẩu hợp lệ trong mọi đường bootstrap.

Các bước này giúp tách lỗi đóng gói, lỗi cấu hình, lỗi binding và lỗi thực thi. Không dùng một truy vấn thất bại làm bằng chứng duy nhất để kết luận “MyBatis không tìm thấy XML”.

## 11. Lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách khoanh vùng |
| --- | --- | --- |
| Không tìm thấy cấu hình | Sai tên resource hoặc tài nguyên không được đóng gói | Kiểm tra classpath và nội dung JAR |
| Chạy IDE được, chạy JAR lỗi | XML đặt ở source root không được copy, dùng đường dẫn file cục bộ | Đưa XML vào resource root và đọc bằng stream |
| Không tìm thấy Mapper XML | Sai đường dẫn, dùng glob trong MyBatis core | Dùng resource chính xác hoặc bộ phân giải của tích hợp |
| `Invalid bound statement` | XML chưa nạp, namespace/ID lệch, Mapper dùng sai factory | Kiểm tra đúng `Configuration` và ID đầy đủ |
| Mapper không được Spring tiêm | Chưa scan interface hoặc scan sai package | Kiểm tra cơ chế tạo Mapper bean |
| Đăng ký trùng statement | XML bị sao chép hoặc nhiều nguồn khai báo cùng ID | Kiểm tra nguồn tài nguyên và namespace |
| Không tìm thấy fragment | File chứa `<sql>` chưa nạp hoặc `refid` sai | Kiểm tra namespace fragment và tập tài nguyên |
| Không resolve được alias | Alias chưa đăng ký trong cấu hình đang dùng | Kiểm tra alias hoặc dùng tên lớp đầy đủ để khoanh vùng |
| Máy này chạy, máy khác lỗi tên file | Khác chữ hoa/chữ thường hoặc đường dẫn `\` phụ thuộc môi trường | Dùng đúng tên và dấu `/` cho resource |
| Test qua, production thiếu SQL | Test resources che production hoặc Mapper chỉ có ở test | Kiểm tra bản đóng gói và tài nguyên mà test thực sự dùng |

## 12. Quy ước duy trì khi dự án lớn dần

Giữ một quy ước nhất quán cho đường dẫn XML, namespace, tên statement và cách đăng ký. Tổ chức `mapper/customer`, `mapper/order` theo phạm vi nghiệp vụ giúp tìm SQL nhanh hơn một thư mục chứa hàng trăm file không có nhóm.

Đặt `resultMap`, fragment và statement gần nhau khi chúng cùng thuộc một Mapper. Chỉ đưa tài nguyên dùng chung ra ngoài khi có phụ thuộc thật sự cần chia sẻ, đồng thời làm rõ namespace để người đọc lần theo tham chiếu.

Khi thêm TypeHandler hoặc plugin, đăng ký ở cấu hình chung hoặc cơ chế tích hợp phù hợp; đừng phân tán cùng một cấu hình toàn cục qua nhiều file Mapper. Khi học cache và batch, tiếp tục giữ ranh giới giữa tài nguyên khai báo và vòng đời session/giao dịch.

Những thay đổi cần đi cùng nhau khi di chuyển Mapper gồm package interface, namespace XML, đường dẫn resource, cấu hình scan hoặc mapper locations và các tham chiếu đầy đủ từ Mapper khác. Đổi tên file đơn lẻ thường không đủ.

## 13. Bài tập thực hành

1. Áp dụng cấu trúc Java thuần của ví dụ trong ứng dụng thử nghiệm riêng. Đọc `mybatis-config.xml`, xác nhận `CustomerMapper.findById` được đăng ký rồi chạy truy vấn trên bảng mẫu.
2. Chuyển cấu hình chính sang `config/mybatis-config.xml` nhưng giữ XML trong `mapper/customer`. Xác định chính xác chuỗi nào phải đổi và vì sao đường dẫn Mapper không tự được thêm tiền tố `config/`.
3. Chuyển sang đăng ký `<mapper class="..."/>`, đặt XML dưới đường dẫn package tương ứng trong resource root. Giải thích vì sao XML đặt ở thư mục `mapper/customer` cũ không tự được tìm theo quy ước này.
4. Tách fragment cột ra một Mapper dùng chung. Đăng ký tài nguyên, dùng `refid` đầy đủ rồi thử bỏ đăng ký để nhận diện lỗi tham chiếu.
5. Kiểm tra nội dung bản đóng gói và xác nhận XML có mặt. So sánh tên mục trong JAR với tên resource ứng dụng dùng, kể cả trường hợp đóng gói executable JAR.
6. Với biến thể Spring Boot, phân biệt thao tác scan interface và thao tác nạp XML. Kiểm tra đúng factory nếu ứng dụng có nhiều nguồn dữ liệu.

Bài làm đạt yêu cầu khi bạn chỉ ra được tài nguyên nằm ở đâu trong source, nó xuất hiện dưới tên nào trên classpath, cơ chế nào nạp nó và namespace/statement nào được đăng ký vào cấu hình đang sử dụng.