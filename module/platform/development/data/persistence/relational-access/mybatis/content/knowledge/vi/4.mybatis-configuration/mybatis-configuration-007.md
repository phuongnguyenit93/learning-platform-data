# Đăng ký Mapper bằng resource, URL, class hoặc package

## Mục tiêu bài học

Một interface có tên `CustomerMapper` chưa tự trở thành Mapper của MyBatis. Một file `CustomerMapper.xml` có trên đĩa cũng chưa tự được nạp nếu cấu hình không chỉ ra cách tìm nó. Đăng ký Mapper là bước đưa interface và các statement SQL cần thiết vào cấu hình mà `SqlSessionFactory` sử dụng.

Bài thuộc chương **Cấu hình** của module **MYBATIS**. Mục tiêu là kết nối đúng Mapper với SQL do lập trình viên chủ động viết, tạo nền tảng cho việc gắn tham số và ánh xạ kết quả trước khi học sâu `resultMap`, SQL động, `TypeHandler`, giao dịch, cache, batch và tích hợp Spring Boot.

Sau bài học, bạn có thể:

- Phân biệt đăng ký Mapper interface với nạp Mapper XML.
- Sử dụng bốn hình thức `resource`, `url`, `class` và `package` trong cấu hình MyBatis core.
- Giải thích quy ước tìm XML khi đăng ký bằng interface.
- Kiểm tra quan hệ giữa đường dẫn resource, namespace, statement id và phương thức Java.
- Chẩn đoán lỗi chưa đăng ký interface, thiếu statement, trùng statement và thiếu tài nguyên khi đóng gói.

## 1. Hai thành phần cần được kết nối

Xét interface:

```java
package example.mapper;

import example.domain.Customer;
import org.apache.ibatis.annotations.Param;

public interface CustomerMapper {
    Customer findById(@Param("id") long id);
}
```

Và Mapper XML:

```xml
<mapper namespace="example.mapper.CustomerMapper">
    <select id="findById" resultType="example.domain.Customer">
        SELECT id, email
        FROM customers
        WHERE id = #{id}
    </select>
</mapper>
```

Khi gọi:

```java
CustomerMapper mapper = session.getMapper(CustomerMapper.class);
Customer customer = mapper.findById(42L);
```

MyBatis cần biết cả hai việc:

1. Interface `example.mapper.CustomerMapper` đã được đăng ký để có thể tạo Mapper proxy.
2. Statement `example.mapper.CustomerMapper.findById` đã được nạp để phương thức có SQL tương ứng.

Đây là hai trạng thái liên quan nhưng không đồng nhất. Một interface có thể được đăng ký trong khi một phương thức vẫn chưa có statement. Ngược lại, một Mapper XML có namespace tùy ý có thể cung cấp statement cho API gọi theo chuỗi mà chưa gắn với interface nào.

```mermaid
flowchart TD
    A[Đăng ký interface] --> B[MapperRegistry]
    C[Nạp Mapper XML hoặc đọc annotation] --> D[Các MappedStatement]
    B --> E[getMapper tạo proxy]
    E --> F[Gọi phương thức Java]
    D --> F
    F --> G[Tra statement theo namespace và method]
    G --> H[Bind tham số, thực thi SQL, ánh xạ kết quả]
```

Trong các cách đăng ký thông dụng, MyBatis có cơ chế nối hai phía. Tuy nhiên, người phát triển vẫn phải đặt đúng tên, đường dẫn và cấu trúc tài nguyên.

## 2. Bốn hình thức trong phần tử mappers

Cấu hình MyBatis core hỗ trợ các hình thức:

```xml
<mappers>
    <mapper resource="mappers/CustomerMapper.xml"/>
    <mapper url="file:/opt/myapp/mappers/AuditMapper.xml"/>
    <mapper class="example.mapper.HealthMapper"/>
    <package name="example.reporting.mapper"/>
</mappers>
```

Đây là minh họa cú pháp cho các Mapper khác nhau, không phải khuyến nghị đăng ký cùng một Mapper bằng cả bốn đường.

| Hình thức | Đầu vào chỉ tới đâu? | Công việc khởi đầu |
|---|---|---|
| `resource` | Mapper XML trên classpath | Đọc và phân tích file XML |
| `url` | Mapper XML qua một URL | Mở URL và phân tích XML |
| `class` | Tên đầy đủ của một Mapper interface | Đăng ký interface, đọc annotation và tìm XML theo quy ước |
| `package` | Package chứa các Mapper interface | Quét và đăng ký các interface tìm thấy |

Mỗi phần tử `<mapper>` chọn đúng một trong `resource`, `url`, `class`. Không đặt hai thuộc tính với ý định “dùng nguồn này nếu nguồn kia không có”. `<package>` là một phần tử khác, không phải thuộc tính thứ tư của `<mapper>`.

## 3. Đăng ký bằng resource

### 3.1. Resource là tài nguyên trên classpath

```xml
<mappers>
    <mapper resource="mappers/CustomerMapper.xml"/>
</mappers>
```

Với bố cục Maven thông thường:

```text
src/main/java/
    example/mapper/CustomerMapper.java
    example/domain/Customer.java

src/main/resources/
    mybatis-config.xml
    mappers/CustomerMapper.xml
```

Tên dùng trong cấu hình là `mappers/CustomerMapper.xml`, không phải `src/main/resources/mappers/CustomerMapper.xml`.

Khi đóng gói, hệ thống build phải đưa file đó vào classpath runtime. Thư mục mã nguồn là nơi người phát triển tổ chức dự án; MyBatis lúc chạy tìm tài nguyên trong classpath, có thể nằm bên trong JAR.

Dùng dấu `/` cho đường dẫn resource. Tránh dùng đường dẫn tuyệt đối theo máy phát triển hoặc phụ thuộc thư mục làm việc hiện tại.

### 3.2. XML được nạp, interface được liên kết như thế nào?

Khi phân tích Mapper XML, MyBatis đăng ký các statement dưới namespace của file. Nếu namespace khớp tên đầy đủ của một Mapper interface có thể nạp và interface chưa được đăng ký, cơ chế liên kết của MyBatis có thể đăng ký interface đó.

Với ví dụ:

```text
namespace = example.mapper.CustomerMapper
statement id = findById
```

định danh đầy đủ của statement là:

```text
example.mapper.CustomerMapper.findById
```

Vì XML đã trỏ namespace đúng interface, cách đăng ký bằng resource thường đủ cho cả việc nạp SQL lẫn sử dụng `getMapper(CustomerMapper.class)`.

Nếu namespace bị viết thành `customerSql`, statement sẽ thuộc `customerSql.findById`. Có thể gọi nó qua API dùng chuỗi nếu được cấu hình hợp lệ, nhưng đó không phải định danh mà interface `example.mapper.CustomerMapper` cần cho phương thức `findById`.

### 3.3. Khi nào nên dùng resource?

Cách này phù hợp khi:

- Mapper XML tập trung trong một thư mục như `mappers/`.
- Muốn liệt kê tường minh những file được nạp.
- Tên hoặc vị trí XML không tuân theo đường dẫn package của interface.
- Muốn tài nguyên đi cùng artifact và được kiểm soát cùng phiên bản mã nguồn.

Trong MyBatis core, `resource` là tên một resource cụ thể. Không giả định cú pháp như `classpath*:mappers/**/*.xml` được `<mapper resource="...">` diễn giải giống bộ tìm tài nguyên của Spring.

## 4. Đăng ký bằng URL

```xml
<mappers>
    <mapper url="file:/opt/myapp/mappers/CustomerMapper.xml"/>
</mappers>
```

Khác với `resource`, `url` mở nguồn XML theo một URL. Ví dụ dùng `file:` để đọc file bên ngoài artifact.

### 4.1. URL không phải đường dẫn classpath

```text
resource="mappers/CustomerMapper.xml"
    → tìm trong classpath

url="file:/opt/myapp/mappers/CustomerMapper.xml"
    → mở URL tới file được chỉ định
```

Đường dẫn như `H:\myapp\mappers\CustomerMapper.xml` là đường dẫn Windows, không tự là một URL hợp lệ để đặt nguyên văn vào thuộc tính `url`.

Khi cần tạo URL từ đường dẫn trong Java, có thể dùng:

```java
String mapperUrl = mapperPath.toUri().toURL().toExternalForm();
```

Ở đây `mapperPath` là một `java.nio.file.Path` đã xác định đúng file. Cách chuyển qua URI giúp xử lý định dạng và ký tự như khoảng trắng rõ ràng hơn việc tự nối tiền tố `file:`.

### 4.2. Namespace và statement id không đổi quy tắc

Dù XML đến từ classpath hay URL, namespace vẫn phải khớp interface nếu muốn gọi qua Mapper proxy. File nằm ngoài JAR không tự thay đổi quan hệ giữa namespace, tên phương thức và statement.

### 4.3. Điều kiện vận hành cần xác định

Nếu nạp Mapper XML từ bên ngoài artifact, cần biết:

- Tiến trình có quyền đọc nguồn đó không.
- Nội dung có được triển khai đồng bộ với interface Java và schema không.
- Nguồn XML có được kiểm soát và xác định phiên bản không.
- Khi không đọc được nguồn, ứng dụng sẽ phát hiện lỗi ở bước khởi tạo như thế nào.

URL là cơ chế nạp tài nguyên, không phải cơ chế hot reload. Sửa file sau khi factory đã xây dựng không tự cập nhật các statement đang được sử dụng.

Không lấy vị trí hoặc nội dung Mapper XML từ đầu vào request không tin cậy. Mapper là cấu hình thực thi SQL, cần được kiểm soát như một phần của ứng dụng.

## 5. Đăng ký bằng class

```xml
<mappers>
    <mapper class="example.mapper.CustomerMapper"/>
</mappers>
```

Giá trị `class` là tên đầy đủ của Mapper interface. Không trỏ đến JavaBean kết quả, lớp service hoặc lớp triển khai DAO tùy ý.

Cách này khởi đầu từ interface. MyBatis đọc các annotation SQL trên interface và tìm Mapper XML tương ứng theo quy ước.

### 5.1. Mapper dùng annotation

Ví dụ một Mapper khác:

```java
package example.mapper;

import org.apache.ibatis.annotations.Select;

public interface HealthMapper {
    @Select("SELECT 1")
    Integer ping();
}
```

Đăng ký:

```xml
<mappers>
    <mapper class="example.mapper.HealthMapper"/>
</mappers>
```

Không cần XML cho `ping()` vì SQL đã được khai báo bằng annotation. `SELECT 1` ở đây là câu kiểm tra dùng được trên PostgreSQL của ví dụ; khi dùng hệ quản trị khác cần xác nhận cú pháp phù hợp.

### 5.2. Mapper dùng XML theo quy ước cùng đường dẫn

Với interface:

```text
example.mapper.CustomerMapper
```

MyBatis tìm XML tương ứng theo đường dẫn resource:

```text
example/mapper/CustomerMapper.xml
```

Bố cục mã nguồn phù hợp:

```text
src/main/java/example/mapper/CustomerMapper.java
src/main/resources/example/mapper/CustomerMapper.xml
```

“Cùng vị trí” ở đây là cùng đường dẫn package trên classpath sau khi build. Không bắt buộc đặt file XML vào thư mục mã nguồn Java. Nhiều hệ thống build không tự sao chép mọi file XML trong `src/main/java` sang artifact nếu chưa được cấu hình.

XML vẫn cần:

```xml
<mapper namespace="example.mapper.CustomerMapper">
```

và statement `id="findById"` nếu interface có phương thức `findById`.

### 5.3. Tại sao đăng ký class vẫn có thể thiếu statement?

Nếu XML nằm ở:

```text
mappers/CustomerMapper.xml
```

thì tên file đúng nhưng đường dẫn khác quy ước `example/mapper/CustomerMapper.xml`.

Khi chỉ dùng `<mapper class="example.mapper.CustomerMapper"/>`, MyBatis không tự tìm mọi file có cùng tên trên classpath. Interface có thể được đăng ký nhưng `findById` không có SQL, vì không có annotation và XML chưa được tìm thấy.

Hai cách giải quyết rõ ràng:

- Chuyển XML đến đường dẫn theo package và giữ cách đăng ký `class`.
- Giữ XML ở `mappers/` và chọn đăng ký bằng `resource`, với namespace đúng interface.

Không cần thêm nhiều dòng đăng ký chồng nhau chỉ để che việc chưa hiểu quy ước tìm XML.

## 6. Đăng ký bằng package

```xml
<mappers>
    <package name="example.mapper"/>
</mappers>
```

MyBatis quét package để tìm và đăng ký các Mapper interface theo cơ chế của nó, bao gồm phạm vi package con mà cơ chế quét hỗ trợ. Mỗi interface được đăng ký sẽ đi qua quá trình đọc annotation và tìm XML theo quy ước tương ứng.

### 6.1. Quét interface, không quét tùy ý mọi XML

Cách đăng ký package không có nghĩa:

```text
Tìm tất cả file *.xml trong thư mục mappers/
```

Nó bắt đầu từ các kiểu Java. Nếu Mapper XML được đặt ở thư mục riêng ngoài đường dẫn package và không được nạp qua một cơ chế khác, quét package chưa đủ để tìm SQL cho interface.

Ví dụ bố cục phù hợp:

```text
src/main/java/example/mapper/CustomerMapper.java
src/main/java/example/mapper/OrderMapper.java

src/main/resources/example/mapper/CustomerMapper.xml
src/main/resources/example/mapper/OrderMapper.xml
```

Mỗi file XML dùng namespace đúng interface của mình.

### 6.2. Không bắt buộc @Mapper trong MyBatis core

Với `<package name="example.mapper"/>` của MyBatis core, không nên giả định chỉ interface có annotation `@Mapper` mới được đăng ký.

Cần dành package đủ hẹp cho các Mapper. Nếu đặt các interface nghiệp vụ không phải Mapper trong phạm vi quét, chúng có thể bị đưa vào registry dù các phương thức không có SQL tương ứng.

`@MapperScan` và cơ chế auto-scan của Spring là một lớp tích hợp khác, có quy tắc và tùy chọn lọc riêng. Không áp nguyên giả định của một cách quét cho cách còn lại.

### 6.3. Khi nào package phù hợp?

- Dự án có nhiều Mapper cùng tuân theo một cấu trúc package thống nhất.
- Muốn giảm số dòng khai báo lặp lại.
- Có kiểm soát nội dung package được quét và cách đóng gói XML.

Nếu chỉ có một vài Mapper hoặc cần giới hạn tường minh tài nguyên được nạp, `resource` hoặc `class` có thể dễ theo dõi hơn.

## 7. Bốn tên phải khớp trong Mapper dùng interface và XML

| Thành phần | Ví dụ | Quan hệ cần đúng |
|---|---|---|
| Tên đầy đủ interface | `example.mapper.CustomerMapper` | Namespace XML phải khớp khi gọi qua interface |
| Namespace XML | `example.mapper.CustomerMapper` | Là tiền tố statement id |
| Tên phương thức | `findById` | Khớp `id` của statement tương ứng |
| Đường dẫn resource | `mappers/CustomerMapper.xml` hoặc `example/mapper/CustomerMapper.xml` | Khớp cách nạp đã chọn |

`resource` không quyết định namespace. Đặt XML trong thư mục `mappers/` không yêu cầu namespace phải là `mappers.CustomerMapper`.

Tên file XML cũng không tự đặt statement id. Một file `CustomerMapper.xml` có thể khai báo sai namespace hoặc sai `id`, và vẫn cần được kiểm tra nội dung.

### Tránh overload phương thức Mapper

Định danh mapped statement thông thường dựa trên namespace và tên phương thức, không dựa trên toàn bộ chữ ký Java.

```java
Customer findById(long id);
Customer findById(String externalId);
```

Hai phương thức này dễ cùng hướng tới một statement id và gây hợp đồng tham số mơ hồ. Nên đặt tên thể hiện hai thao tác khác nhau, chẳng hạn `findById` và `findByExternalId`.

Cơ chế chọn statement cho phương thức kế thừa có thêm chi tiết, nhưng không nên dựa vào kế thừa để bù cho namespace hoặc tên phương thức sai trong cấu hình thông thường.

## 8. Ví dụ hoàn chỉnh với cách đăng ký resource

Ví dụ sử dụng PostgreSQL và MyBatis thuần. Giả sử MyBatis core cùng driver phù hợp đã có trên runtime classpath, database và tài khoản thử nghiệm đã được chuẩn bị.

### 8.1. Schema và dữ liệu mẫu

```sql
CREATE TABLE customers (
    id BIGINT PRIMARY KEY,
    email VARCHAR(255) NOT NULL
);

INSERT INTO customers (id, email)
VALUES (42, 'demo@example.test');
```

Các lệnh trên dùng cho cơ sở dữ liệu học tập đã chọn. Nếu bảng hoặc dữ liệu đã tồn tại, cần tổ chức dữ liệu thử nghiệm phù hợp; không chạy lặp lại mù quáng.

### 8.2. JavaBean kết quả

```java
package example.domain;

public class Customer {
    private Long id;
    private String email;

    public Long getId() { return id; }
    public void setId(Long id) { this.id = id; }

    public String getEmail() { return email; }
    public void setEmail(String email) { this.email = email; }
}
```

Interface `example.mapper.CustomerMapper` sử dụng đúng phiên bản ở mục 1, không thêm annotation SQL trùng với XML.

### 8.3. File mappers/CustomerMapper.xml

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="example.mapper.CustomerMapper">
    <resultMap id="customerResultMap" type="example.domain.Customer">
        <id property="id" column="id"/>
        <result property="email" column="email"/>
    </resultMap>

    <select id="findById" resultMap="customerResultMap">
        SELECT id, email
        FROM customers
        WHERE id = #{id}
    </select>
</mapper>
```

`@Param("id")` trên phương thức tạo tên tham số mà XML tham chiếu. Đây là hợp đồng tham số, khác với namespace dùng để tìm statement.

### 8.4. File mybatis-config.xml

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE configuration
  PUBLIC "-//mybatis.org//DTD Config 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-config.dtd">
<configuration>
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
        <mapper resource="mappers/CustomerMapper.xml"/>
    </mappers>
</configuration>
```

### 8.5. Khởi tạo và gọi Mapper

```java
package example;

import java.io.Reader;
import java.util.Properties;

import example.domain.Customer;
import example.mapper.CustomerMapper;

import org.apache.ibatis.datasource.pooled.PooledDataSource;
import org.apache.ibatis.io.Resources;
import org.apache.ibatis.session.Configuration;
import org.apache.ibatis.session.SqlSession;
import org.apache.ibatis.session.SqlSessionFactory;
import org.apache.ibatis.session.SqlSessionFactoryBuilder;

public class MapperRegistrationDemo {
    private static String requiredEnv(String name) {
        String value = System.getenv(name);
        if (value == null || value.trim().isEmpty()) {
            throw new IllegalStateException("Thiếu biến môi trường: " + name);
        }
        return value;
    }

    public static void main(String[] args) throws Exception {
        Properties properties = new Properties();
        properties.setProperty("db.url", requiredEnv("DB_URL"));
        properties.setProperty("db.username", requiredEnv("DB_USERNAME"));
        properties.setProperty("db.password", requiredEnv("DB_PASSWORD"));

        SqlSessionFactory factory;
        try (Reader reader = Resources.getResourceAsReader("mybatis-config.xml")) {
            factory = new SqlSessionFactoryBuilder()
                .build(reader, "local", properties);
        }

        PooledDataSource pool = (PooledDataSource) factory.getConfiguration()
            .getEnvironment()
            .getDataSource();

        try {
            Configuration configuration = factory.getConfiguration();
            if (!configuration.hasMapper(CustomerMapper.class)) {
                throw new IllegalStateException("Mapper chưa được đăng ký");
            }
            if (!configuration.hasStatement(
                    "example.mapper.CustomerMapper.findById")) {
                throw new IllegalStateException("Statement chưa được nạp");
            }

            try (SqlSession session = factory.openSession()) {
                CustomerMapper mapper = session.getMapper(CustomerMapper.class);
                Customer customer = mapper.findById(42L);
                if (customer == null) {
                    throw new IllegalStateException("Không có dữ liệu thử nghiệm");
                }
                System.out.println("Customer ID: " + customer.getId());
            }
        } finally {
            pool.forceCloseAll();
        }
    }
}
```

Chương trình truyền các biến môi trường `DB_URL`, `DB_USERNAME`, `DB_PASSWORD` sang property cấu hình một cách tường minh. Nó kiểm tra cả interface và statement trước khi gọi truy vấn, đồng thời đóng session và pool thuộc quyền sở hữu của chương trình.

`hasMapper` và `hasStatement` giúp kiểm tra trạng thái cấu hình, nhưng chưa chứng minh SQL hợp lệ với schema hoặc ánh xạ dữ liệu đúng. Lời gọi truy vấn trên dữ liệu thử nghiệm cung cấp bằng chứng tích hợp tiếp theo.

## 9. Chuyển ví dụ sang class hoặc package

### Chuyển sang class

Thực hiện đồng thời hai thay đổi:

1. Đưa XML từ `mappers/CustomerMapper.xml` sang resource `example/mapper/CustomerMapper.xml`.
2. Thay phần đăng ký bằng:

```xml
<mappers>
    <mapper class="example.mapper.CustomerMapper"/>
</mappers>
```

Giữ namespace và các statement id như cũ.

### Chuyển sang package

Giữ bố cục XML theo đường dẫn package, rồi dùng:

```xml
<mappers>
    <package name="example.mapper"/>
</mappers>
```

Không giữ thêm dòng `resource` cho cùng Mapper chỉ vì đã dùng ở ví dụ trước. Các mẫu ở mục này là những cách thay thế cấu hình, không phải những dòng cần cộng dồn.

### Chuyển sang URL

Giữ nội dung XML nhưng đặt file ở vị trí triển khai bên ngoài đã kiểm soát, sau đó thay dòng đăng ký resource bằng URL chính xác:

```xml
<mappers>
    <mapper url="file:/opt/myapp/mappers/CustomerMapper.xml"/>
</mappers>
```

Không cần chuyển namespace sang tên đường dẫn file. Chỉ cơ chế tìm nguồn XML thay đổi.

## 10. API Java tương ứng với đăng ký interface

Khi cấu hình MyBatis bằng Java, có thể đăng ký interface hoặc package trước khi build factory:

```java
configuration.addMapper(CustomerMapper.class);
```

hoặc:

```java
configuration.addMappers("example.mapper");
```

Các cách này vẫn sử dụng quy tắc đọc annotation và tìm XML theo đường dẫn interface. `addMapper(CustomerMapper.class)` không tự tìm XML đặt ở thư mục bất kỳ.

Nếu muốn dùng một XML ở đường dẫn riêng trong cấu hình Java, cần cơ chế nạp XML tương ứng; đừng giả định một lời gọi `addMapper` đã thay thế toàn bộ việc nạp resource.

Hoàn tất đăng ký trước khi chia sẻ factory để xử lý công việc. Sửa cấu hình Mapper động trong khi các luồng đang thực thi không phải mô hình sử dụng thông thường của MyBatis.

## 11. Tránh đăng ký trùng và định nghĩa trùng statement

### 11.1. Interface bị thêm nhiều lần

```xml
<mappers>
    <mapper resource="mappers/CustomerMapper.xml"/>
    <mapper class="example.mapper.CustomerMapper"/>
</mappers>
```

Nếu XML đã liên kết và đăng ký interface, việc thêm interface lần nữa có thể gây lỗi đã biết Mapper. Một số đường nạp có kiểm tra tài nguyên đã xử lý để tránh phân tích lặp, nhưng không nên dựa vào đó để thiết kế nhiều nguồn đăng ký chồng nhau.

Thứ tự khai báo và cách nhận diện resource có thể làm triệu chứng khác nhau. Cách cấu hình dễ hiểu là chọn một đường đăng ký chính cho từng Mapper.

### 11.2. Một phương thức có SQL ở cả annotation và XML

```java
@Select("SELECT id, email FROM customers WHERE id = #{id}")
Customer findById(@Param("id") long id);
```

Nếu XML cũng khai báo `select id="findById"` trong cùng namespace, hai nguồn cùng muốn đăng ký statement:

```text
example.mapper.CustomerMapper.findById
```

Không coi đây là một cơ chế ưu tiên mà annotation hoặc XML luôn thắng. Đây là xung đột định nghĩa cần được xử lý.

Một interface có thể dùng annotation cho phương thức này và XML cho phương thức khác, miễn là các statement không bị định nghĩa trùng và cấu hình rõ ràng.

### 11.3. Hai file XML cùng namespace

Hai file cùng namespace nhưng chứa các statement khác nhau không mặc nhiên sai. Tuy nhiên, phải kiểm soát cách nạp từng file, các định danh bên trong và các tham chiếu liên quan.

Nếu cả hai cùng khai báo một statement đầy đủ giống nhau, thường sẽ có lỗi trùng cấu hình. Với người mới học, giữ một XML chính cho một Mapper giúp việc theo dõi đơn giản hơn.

## 12. Các lỗi thường gặp và cách phân biệt

| Hiện tượng | Trạng thái có thể đang sai | Điều nên kiểm tra |
|---|---|---|
| Báo interface không được biết đến trong MapperRegistry | Interface chưa đăng ký | `hasMapper`, phần `mappers`, phạm vi package |
| `Invalid bound statement (not found)` khi gọi phương thức | Interface có nhưng thiếu statement tương ứng | Namespace, method name, XML đã được nạp chưa |
| Không đọc được Mapper resource | Tài nguyên không có trên classpath hoặc sai tên | Đường dẫn resource và artifact đóng gói |
| URL không đọc được | Sai URL, file thiếu hoặc quyền truy cập | URI/URL, vị trí triển khai, quyền của tiến trình |
| Lỗi mapped statement đã tồn tại | SQL được định nghĩa nhiều lần | XML trùng, annotation trùng, nạp nhiều đường |
| Lỗi type alias hoặc không tìm thấy lớp kết quả | XML đã được đọc nhưng type sai | Tên lớp đầy đủ, alias và runtime classpath |
| Mapper gọi được nhưng tham số không tồn tại | Hợp đồng tham số không khớp | `@Param`, tên property và placeholder |
| Mapper chạy nhưng dữ liệu không ánh xạ đúng | Cấu hình kết quả hoặc tên cột sai | `resultMap`, alias cột, kiểu Java và `TypeHandler` |
| Chạy trong IDE nhưng lỗi sau đóng gói | Resource chưa được đưa vào artifact | Cấu hình copy resource và đường dẫn runtime |

`Invalid bound statement` không đồng nghĩa mất kết nối cơ sở dữ liệu. MyBatis có thể chưa tới giai đoạn lấy connection hoặc thực thi SQL khi phát hiện thiếu statement.

Ngược lại, đăng ký Mapper thành công không kiểm tra thay hệ quản trị mọi cú pháp SQL, tên bảng hoặc quyền truy cập. Những lỗi đó cần một lời gọi tích hợp thật.

### Cách truy nguyên ngắn gọn

```text
1. Interface có trong Configuration không?
2. Statement đầy đủ có trong Configuration không?
3. XML hoặc annotation nào cung cấp statement đó?
4. Đường nạp có tìm được nguồn trong artifact triển khai không?
5. Nếu cấu hình đúng, lỗi có thuộc tham số, SQL, ánh xạ hoặc kết nối không?
```

## 13. Khi tích hợp Spring Boot

Trong MyBatis thuần, `Configuration.addMapper`, `<mapper>` và `<package>` đăng ký Mapper cho cấu hình MyBatis. Chúng không tự tạo bean trong Spring ApplicationContext.

MyBatis–Spring có cơ chế tạo Mapper bean, quét interface và gắn chúng với session/factory được Spring quản lý. MyBatis Spring Boot Starter bổ sung tự cấu hình theo phạm vi hỗ trợ của phiên bản starter.

Cần phân biệt:

| Cơ chế | Phạm vi chính |
|---|---|
| `<package name="..."/>` trong MyBatis XML | Đăng ký interface trong MyBatis core |
| `@MapperScan` | Cơ chế quét và tạo Mapper bean của tích hợp Spring |
| Cấu hình mapper locations của tích hợp | Tìm và nạp các Mapper XML theo cơ chế tích hợp |

Cấu hình tìm XML theo pattern trong Spring không chứng minh pattern đó dùng được trong `resource` của MyBatis core. Tương tự, việc Spring inject được một Mapper bean không thay thế yêu cầu có statement đúng cho từng phương thức.

Khi có nhiều `SqlSessionFactory`, Mapper phải được gắn với factory thích hợp. Một interface có statement trong factory A chưa đủ nếu Mapper đang thực thi qua factory B.

## 14. Chọn cách đăng ký theo cấu trúc dự án

| Cấu trúc hoặc nhu cầu | Cách nên cân nhắc |
|---|---|
| XML tập trung trong thư mục `mappers/` | `resource` cho các file cụ thể |
| Mapper chủ yếu dùng annotation | `class` hoặc `package` |
| Nhiều interface và XML cùng đường dẫn package | `package` với phạm vi quét rõ |
| Muốn thấy danh sách interface tường minh | `class` cho từng Mapper |
| XML được triển khai ngoài artifact theo hợp đồng riêng | `url`, kèm quản lý quyền và phiên bản |
| Ứng dụng Spring Boot | Cơ chế đăng ký và nạp XML của tích hợp, tránh trộn cấu hình chồng nhau |

Quyết định nên được thể hiện thành quy ước dự án: XML đặt ở đâu, namespace viết thế nào, interface được quét hay liệt kê và mỗi Mapper có một nguồn định nghĩa statement nào. Quy ước rõ giúp phát hiện lỗi ngay từ cấu trúc tài nguyên.

## 15. Tự kiểm tra

### Tình huống 1: đúng tên file, sai đường dẫn

Interface là `example.mapper.CustomerMapper`, XML nằm ở `mappers/CustomerMapper.xml`, cấu hình chỉ dùng `class`. Vì sao `getMapper` có thể thành công nhưng `findById` thất bại?

**Gợi ý:** Interface được đăng ký, nhưng XML không nằm ở đường dẫn mặc định `example/mapper/CustomerMapper.xml`. Cần chuyển file theo quy ước hoặc chọn nạp bằng resource.

### Tình huống 2: resource được nạp nhưng namespace khác interface

XML có namespace `customerSql`, cấu hình resource đúng, interface là `example.mapper.CustomerMapper`. Có nên chỉ đổi tên file XML để sửa lỗi không?

**Gợi ý:** Không. Quan hệ namespace–interface đang sai; tên file không quyết định định danh statement mà proxy cần.

### Tình huống 3: quét package nhưng không có @Mapper

Trong MyBatis core, `<package name="example.mapper"/>` có bắt buộc mọi interface phải gắn `@Mapper` không?

**Gợi ý:** Không. Không áp điều kiện quét của một lớp tích hợp khác vào cơ chế core. Cần quét package đủ hẹp chứa đúng các Mapper.

### Tình huống 4: SQL trùng ở annotation và XML

Cùng phương thức `findById` có `@Select` và một `<select id="findById">`. Có thể dùng cách này làm fallback không?

**Gợi ý:** Không. Đây có thể là trùng định nghĩa statement, không phải cơ chế fallback giữa hai nguồn.

### Tình huống 5: Mapper đã đăng ký đầy đủ

`hasMapper` và `hasStatement` đều đúng. Điều đó đã chứng minh kết quả `Customer` luôn đúng chưa?

**Gợi ý:** Chưa. Cần kiểm thử SQL với cơ sở dữ liệu mục tiêu và xác minh tham số, ánh xạ cùng dữ liệu trả về.

Khi cấu hình Mapper, hãy kiểm tra cả đường tìm nguồn lẫn định danh bên trong nguồn đó. `resource` và `url` bắt đầu từ XML; `class` và `package` bắt đầu từ interface. Kết nối đúng hai phía giúp mỗi lời gọi Java tìm được statement SQL và tiếp tục tới bước gắn tham số, thực thi và ánh xạ kết quả.