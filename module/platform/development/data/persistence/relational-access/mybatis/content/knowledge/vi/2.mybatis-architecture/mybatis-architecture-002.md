# SqlSessionFactoryBuilder và quá trình khởi tạo

## 1. Vị trí trong kiến trúc MyBatis

Trong module MYBATIS, mục tiêu là chủ động viết SQL trong ứng dụng Java nhưng vẫn ánh xạ tham số và kết quả về đối tượng một cách nhất quán. Trước khi gọi một Mapper hoặc thực thi câu lệnh SQL, ứng dụng cần chuẩn bị cấu hình mô tả cách kết nối cơ sở dữ liệu, cách ánh xạ kiểu dữ liệu và nơi chứa các câu lệnh. `SqlSessionFactoryBuilder` là điểm vào thường dùng để biến cấu hình đó thành một `SqlSessionFactory`.

Bài học thuộc chương **Kiến trúc**, tập trung vào quá trình khởi tạo: từ tài nguyên cấu hình đến factory sẵn sàng mở session. Các chủ đề như `resultMap`, SQL động, `TypeHandler`, giao dịch, cache và batch đều dựa trên cấu hình được hình thành ở giai đoạn này; bài học giải thích vai trò của chúng trong bootstrap mà không triển khai toàn bộ từng cơ chế.

Sau bài học, bạn cần có khả năng:

- Phân biệt trách nhiệm và vòng đời của builder, configuration, factory và session.
- Khởi tạo MyBatis trong ứng dụng Java thuần bằng XML hoặc bằng Java.
- Giải thích cách chọn environment và cách ghi đè properties.
- Nhận biết vì sao tạo factory thành công chưa chứng minh truy vấn chạy thành công.
- Tổ chức bootstrap để tránh tạo nhiều connection pool hoặc chia sẻ session giữa các luồng.

## 2. Bốn đối tượng cần phân biệt

| Đối tượng | Trách nhiệm chính | Vòng đời nên dùng |
| --- | --- | --- |
| `SqlSessionFactoryBuilder` | Đọc đầu vào, xây dựng cấu hình và tạo factory | Biến cục bộ trong quá trình bootstrap |
| `Configuration` | Chứa settings, environment, registry và metadata của Mapper, statement, ánh xạ | Gắn với factory; hoàn tất cấu hình trước khi phục vụ truy vấn |
| `SqlSessionFactory` | Mở `SqlSession` theo cấu hình đã chuẩn bị | Dùng lâu dài, thường suốt vòng đời ứng dụng hoặc một cấu hình dữ liệu |
| `SqlSession` | Cung cấp thao tác SQL, Mapper và ranh giới commit/rollback trong Java thuần | Ngắn hạn, nằm trong một đơn vị công việc; luôn đóng khi hoàn tất |

`SqlSessionFactoryBuilder` không phải đối tượng để truy vấn. Nó cũng không phải connection pool. Với cách dùng chuẩn, builder trả về một `DefaultSqlSessionFactory` mang một `Configuration`; environment trong cấu hình tham chiếu đến `DataSource` và `TransactionFactory`.

`SqlSessionFactory` được thiết kế để dùng chung giữa nhiều luồng. Ngược lại, một `DefaultSqlSession` không an toàn để nhiều luồng cùng sử dụng. Mapper proxy lấy từ session thông thường gắn với session đó, nên cũng không được giữ lại để dùng sau khi session đã đóng.

Không có yêu cầu phải giữ builder làm singleton. Có thể gọi builder khi cần xây dựng factory khác, nhưng không được suy ra rằng việc gọi `build(...)` nhiều lần sẽ trả về cùng một factory. Mỗi lần bootstrap có thể tạo thêm cấu hình và nguồn kết nối riêng.

```mermaid
flowchart TD
    A[mybatis-config.xml hoặc Configuration Java] --> B[SqlSessionFactoryBuilder]
    B --> C[SqlSessionFactory]
    C --> D[SqlSession cho đơn vị công việc A]
    C --> E[SqlSession cho đơn vị công việc B]
    D --> F[Mapper proxy và thao tác SQL]
    E --> G[Mapper proxy và thao tác SQL]
```

Sơ đồ thể hiện luồng sử dụng, không có nghĩa builder giữ và quản lý mọi session đã mở. Sau khi `build(...)` kết thúc, ứng dụng thường chỉ cần giữ factory.

## 3. Những cách gọi build thường gặp

Các overload quan trọng có thể được hiểu theo nhóm sau:

```java
SqlSessionFactory build(InputStream inputStream);
SqlSessionFactory build(InputStream inputStream, String environment);
SqlSessionFactory build(InputStream inputStream, Properties properties);
SqlSessionFactory build(InputStream inputStream,
                        String environment,
                        Properties properties);

SqlSessionFactory build(Reader reader);
SqlSessionFactory build(Reader reader, String environment);
SqlSessionFactory build(Reader reader, Properties properties);
SqlSessionFactory build(Reader reader,
                        String environment,
                        Properties properties);

SqlSessionFactory build(Configuration configuration);
```

Đây là danh sách chữ ký để nhận diện API, không phải một lớp Java hoàn chỉnh để biên dịch trực tiếp.

- `InputStream` và `Reader`: đầu vào là tài liệu cấu hình XML.
- `environment`: ID môi trường cần chọn trong phần `<environments>`, không phải tên schema hay database.
- `properties`: các giá trị bên ngoài dùng thay thế placeholder như `${db.url}` khi đọc cấu hình.
- `Configuration`: cấu hình đã được ứng dụng tạo bằng Java; overload này không tự đọc XML.

Với XML, truyền `null` ở vị trí environment nghĩa là để parser sử dụng environment mặc định trong XML. Truyền một tên environment cụ thể nghĩa là chọn theo ID đó; không có cơ chế tự chuyển sang environment mặc định nếu tên được truyền bị sai.

## 4. Một ví dụ Java thuần hoàn chỉnh về bootstrap

Giả sử classpath có ba tài nguyên sau. Đây là cấu trúc minh họa cho ứng dụng học tập, không phải yêu cầu tạo thêm file trong bài học này.

```text
src/main/resources/
├── mybatis-config.xml
├── db.properties
└── mapper/
    └── ProductMapper.xml
```

Các lớp Java thuộc package `example.mybatis`. Ví dụ dùng PostgreSQL; ứng dụng cần có thư viện MyBatis và JDBC driver PostgreSQL trên classpath. Thay thông số kết nối bằng giá trị của môi trường thực tế.

### 4.1. Cấu hình mybatis-config.xml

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
    <mapper resource="mapper/ProductMapper.xml"/>
  </mappers>
</configuration>
```

`mapUnderscoreToCamelCase` cho phép ánh xạ tự động `unit_price` sang thuộc tính `unitPrice`. Đây là chính sách ánh xạ được cấu hình một lần, không phải SQL tự động do builder sinh ra.

Thứ tự các phần tử cấp cao trong XML phải tuân theo cấu trúc cấu hình MyBatis. Ví dụ, đặt `<mappers>` trước `<environments>` có thể khiến tài liệu bị từ chối khi phân tích. Không tùy ý sắp xếp lại các phần tử chỉ vì chúng có cùng mức thụt lề.

### 4.2. Giá trị properties

```properties
db.url=jdbc:postgresql://localhost:5432/shop
db.username=shop_app
db.password=replace_with_local_password
```

Mật khẩu trên chỉ là placeholder trong ví dụ. Với ứng dụng thật, lấy thông tin xác thực từ cơ chế cấu hình phù hợp của hệ thống. `SqlSessionFactoryBuilder` không tự tìm secret hoặc tự đọc biến môi trường của hệ điều hành.

### 4.3. Đối tượng kết quả và Mapper

```java
package example.mybatis;

import java.math.BigDecimal;

public class Product {
    private Long id;
    private String name;
    private BigDecimal unitPrice;

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public String getName() {
        return name;
    }

    public void setName(String name) {
        this.name = name;
    }

    public BigDecimal getUnitPrice() {
        return unitPrice;
    }

    public void setUnitPrice(BigDecimal unitPrice) {
        this.unitPrice = unitPrice;
    }
}
```

```java
package example.mybatis;

import org.apache.ibatis.annotations.Param;

public interface ProductMapper {
    Product findById(@Param("id") long id);
}
```

### 4.4. Mapper XML

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="example.mybatis.ProductMapper">
  <select id="findById" resultType="example.mybatis.Product">
    SELECT id, name, unit_price
    FROM product
    WHERE id = #{id}
  </select>
</mapper>
```

Namespace kết hợp với statement ID tạo thành định danh `example.mybatis.ProductMapper.findById`. Mapper interface và XML phải thống nhất tên đầy đủ của interface, tên phương thức và tên tham số.

`#{id}` là tham số được ràng buộc khi thực thi câu lệnh. Nó khác với `${db.url}` trong cấu hình: `${db.url}` được thay thế khi đọc cấu hình, còn giá trị `id` xuất hiện theo từng lần gọi Mapper. Không dùng phép thay thế chuỗi `${...}` để ghép trực tiếp đầu vào người dùng vào SQL.

### 4.5. Tạo factory và mở session

```java
package example.mybatis;

import java.io.IOException;
import java.io.InputStream;
import java.util.Properties;
import org.apache.ibatis.io.Resources;
import org.apache.ibatis.session.SqlSession;
import org.apache.ibatis.session.SqlSessionFactory;
import org.apache.ibatis.session.SqlSessionFactoryBuilder;

public final class MyBatisBootstrap {
    private MyBatisBootstrap() {
    }

    public static SqlSessionFactory createFactory(Properties overrides)
            throws IOException {
        try (InputStream input = Resources.getResourceAsStream(
                "mybatis-config.xml")) {
            return new SqlSessionFactoryBuilder()
                    .build(input, "local", overrides);
        }
    }

    public static void main(String[] args) throws IOException {
        Properties overrides = new Properties();
        overrides.setProperty(
                "db.url", "jdbc:postgresql://localhost:5432/shop");

        SqlSessionFactory factory = createFactory(overrides);

        try (SqlSession session = factory.openSession()) {
            ProductMapper mapper = session.getMapper(ProductMapper.class);
            Product product = mapper.findById(10L);

            if (product == null) {
                System.out.println("Không tìm thấy sản phẩm");
            } else {
                System.out.println(product.getName());
            }
        }
    }
}
```

Ứng dụng gọi `createFactory(...)` một lần trong quá trình khởi động rồi truyền factory cho lớp cần truy cập dữ liệu. Không đặt lời gọi này trong từng phương thức repository.

`Resources.getResourceAsStream(...)` đọc tài nguyên trên classpath. Chuỗi `"mybatis-config.xml"` không được hiểu như đường dẫn tương đối với thư mục đang chạy của shell.

Các overload XML của builder đóng reader hoặc stream trong quá trình kết thúc `build(...)`, kể cả khi phân tích thất bại. Việc dùng `try-with-resources` trong ví dụ vẫn làm rõ quyền sở hữu tài nguyên tại nơi mở. Không dự định tái sử dụng stream đã truyền vào builder cho tác vụ khác.

Ví dụ chỉ thực hiện `SELECT`. Với thao tác thay đổi dữ liệu trong session Java thuần có auto-commit tắt, ứng dụng cần quyết định commit hoặc rollback rõ ràng. Việc tạo factory không thay cho quản lý giao dịch của từng đơn vị công việc.

## 5. Luồng xử lý bên trong khi build từ XML

Một mô hình rút gọn của nhánh xử lý XML là:

```text
SqlSessionFactoryBuilder.build(input, environment, properties)
  → tạo XMLConfigBuilder
  → XMLConfigBuilder.parse()
      → đọc và phối hợp properties
      → đọc settings và các thành phần cấu hình
      → chọn environment
      → tạo TransactionFactory và DataSource của environment đã chọn
      → đọc databaseIdProvider nếu được cấu hình
      → nạp Mapper và metadata ánh xạ, statement
      → trả về Configuration
  → build(configuration)
  → tạo DefaultSqlSessionFactory(configuration)
```

Luồng trên lược bỏ một số chi tiết nội bộ để làm rõ trách nhiệm. `XMLConfigBuilder` thực hiện việc phân tích cấu hình; `SqlSessionFactoryBuilder` điều phối đầu vào và tạo factory từ kết quả đó. Không nên đánh đồng hai lớp chỉ vì cả hai có chữ `Builder`.

### 5.1. Tạo bộ phân tích cấu hình

Builder đưa stream hoặc reader, environment yêu cầu và properties bên ngoài vào `XMLConfigBuilder`. Parser tạo và điền một `Configuration` mới cho lần đọc này.

Một `XMLConfigBuilder` chỉ được phân tích một lần. Quy tắc đó không có nghĩa biến `SqlSessionFactoryBuilder` của ứng dụng chỉ được gọi đúng một lần trong toàn bộ đời JVM: mỗi lần build XML có thể tạo parser mới. Dù vậy, về kiến trúc ứng dụng vẫn nên bootstrap factory theo vòng đời của nguồn dữ liệu.

### 5.2. Đọc properties và settings

Các placeholder cấu hình cần được giải quyết trước khi chúng được sử dụng để tạo thành phần phụ thuộc. Chẳng hạn `${db.url}` phải có giá trị khi parser dựng `DataSource`.

Settings quyết định các chính sách như ánh xạ tên cột, hành vi cache và executor mặc định. Parser kiểm tra tên setting; gõ sai tên thuộc tính không phải cách tạo một setting tùy biến.

### 5.3. Đăng ký các thành phần mở rộng

Cấu hình có thể đăng ký type alias, `TypeHandler`, plugin và các factory phục vụ tạo hoặc phản chiếu đối tượng. Các registry này phải sẵn sàng khi metadata của Mapper được phân tích.

Ví dụ, `TypeHandler` giúp xác định cách chuyển giữa một kiểu Java và kiểu JDBC. Builder không tự đoán mọi kiểu dữ liệu nghiệp vụ; nó chuẩn bị cơ chế để lớp thực thi sau này sử dụng handler đã đăng ký.

### 5.4. Chọn environment và dựng nguồn kết nối

Một environment gồm các thông tin cần cho nguồn dữ liệu và quản lý giao dịch. Parser chỉ chọn environment phù hợp cho cấu hình đang xây dựng.

`<transactionManager type="JDBC"/>` chỉ ra việc sử dụng giao dịch JDBC trong ví dụ Java thuần. `<dataSource type="POOLED">` chỉ ra nguồn kết nối có pool của MyBatis. Hai thành phần này được cấu hình ở bootstrap nhưng connection và giao dịch cụ thể thuộc về đường thực thi sau đó.

### 5.5. Nạp Mapper và statement

Khi đọc Mapper XML, MyBatis ghi nhận namespace, cache nếu có, result map, đoạn SQL tái sử dụng và các statement. Thông tin về mỗi câu lệnh được biểu diễn qua `MappedStatement` cùng các cấu trúc liên quan như `SqlSource`.

Với SQL động, bootstrap chuẩn bị cấu trúc biểu diễn SQL. Câu SQL cụ thể và các giá trị tham số được xác định theo đầu vào khi thực thi; builder không chạy trước mọi nhánh `<if>` cho mọi bộ dữ liệu có thể có.

Các ánh xạ tham chiếu lẫn nhau có thể cần được hoàn thiện sau khi tài nguyên liên quan được đọc. Vì vậy, không phải mọi lỗi tham chiếu đều được đảm bảo lộ ra ngay tại lời gọi `build(...)`; một số lỗi có thể xuất hiện khi metadata được truy cập hoặc statement được sử dụng.

### 5.6. Trả về factory

Sau khi có `Configuration`, builder tạo factory. Factory cung cấp `openSession(...)`; nó không giữ sẵn một session dùng chung để mọi request cùng truy cập.

Có thể lấy cấu hình bằng `factory.getConfiguration()` để kiểm tra đăng ký Mapper hoặc statement. Mặc dù API cho phép truy cập đối tượng cấu hình, nên xem cấu hình đã công bố là ổn định: hoàn tất đăng ký trước khi nhiều luồng bắt đầu mở session, tránh thay đổi registry trong lúc đang phục vụ.

## 6. Quy tắc chọn environment

Giả sử phần môi trường được mở rộng như sau:

```xml
<environments default="local">
  <environment id="local">
    <transactionManager type="JDBC"/>
    <dataSource type="UNPOOLED">
      <property name="driver" value="org.postgresql.Driver"/>
      <property name="url" value="${local.url}"/>
      <property name="username" value="${db.username}"/>
      <property name="password" value="${db.password}"/>
    </dataSource>
  </environment>
  <environment id="test">
    <transactionManager type="JDBC"/>
    <dataSource type="UNPOOLED">
      <property name="driver" value="org.postgresql.Driver"/>
      <property name="url" value="${test.url}"/>
      <property name="username" value="${db.username}"/>
      <property name="password" value="${db.password}"/>
    </dataSource>
  </environment>
</environments>
```

Đây là đoạn thay thế phần `<environments>` của ví dụ, cần có các properties tương ứng để sử dụng.

| Lời gọi | Environment được yêu cầu |
| --- | --- |
| `build(input)` | `local`, lấy từ `default` |
| `build(input, "test")` | `test` |
| `build(input, null, properties)` | `local`, đồng thời nhận properties bên ngoài |
| `build(input, "production")` | Tìm `production`; không tự quay về `local` |

Nếu yêu cầu ID không tồn tại, đừng giả định chắc chắn builder sẽ ném lỗi ngay tại chỗ chọn môi trường. Cấu hình có thể chưa có `Environment` hữu dụng và lỗi chỉ xuất hiện khi cần mở session. Trong ứng dụng Java thuần cần DataSource, nên kiểm tra kết quả bootstrap:

```java
if (factory.getConfiguration().getEnvironment() == null) {
    throw new IllegalStateException(
            "Không có environment phù hợp cho cấu hình MyBatis");
}
```

Kiểm tra này chỉ xác nhận đã có environment, chưa xác nhận kết nối hoạt động. Khi cần phân biệt rõ môi trường, ứng dụng có thể kiểm tra thêm `getEnvironment().getId()` với ID được yêu cầu.

Một factory được xây dựng từ một environment đã chọn. Gọi `openSession()` không có nghĩa MyBatis luân phiên qua các environment trong XML. Nếu ứng dụng thật sự cần hai cơ sở dữ liệu với hai cấu hình độc lập, có thể quản lý hai factory và định tuyến lời gọi đến factory tương ứng.

## 7. Thứ tự ưu tiên properties

Khi cùng một khóa được cung cấp từ nhiều nguồn, nguồn được áp dụng sau ghi đè nguồn trước:

1. Các `<property>` con khai báo trực tiếp trong `<properties>`.
2. Giá trị từ `resource` hoặc `url` của `<properties>`.
3. Đối tượng `Properties` truyền vào `build(...)`.

Ví dụ:

```xml
<properties resource="db.properties">
  <property name="db.username" value="inline_user"/>
</properties>
```

```properties
# Trong db.properties
db.username=file_user
```

```java
Properties overrides = new Properties();
overrides.setProperty("db.username", "runtime_user");
```

Kết quả sử dụng là `runtime_user` nếu đối tượng trên được truyền vào build. Nếu không truyền giá trị đó, `file_user` ghi đè `inline_user`.

`resource` và `url` là hai cách chỉ nguồn properties; không cấu hình đồng thời cả hai trong cùng phần tử `<properties>`.

Properties của builder là cơ chế cấu hình lúc bootstrap. Thay đổi đối tượng `Properties` bên ngoài sau khi factory đã tạo không phải cơ chế được đảm bảo để đổi DataSource đang hoạt động. Muốn chuyển cấu hình cần có thiết kế vòng đời và quản lý tài nguyên rõ ràng.

## 8. Khởi tạo trực tiếp bằng Configuration

Ứng dụng có thể cung cấp đối tượng `Configuration` thay vì XML cấu hình tổng. Ví dụ dưới đây dùng Mapper annotation để không phụ thuộc Mapper XML trong biến thể này.

```java
package example.mybatis;

import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;

public interface AnnotatedProductMapper {
    @Select("SELECT id, name, unit_price FROM product WHERE id = #{id}")
    Product findById(@Param("id") long id);
}
```

```java
package example.mybatis;

import javax.sql.DataSource;
import org.apache.ibatis.datasource.pooled.PooledDataSource;
import org.apache.ibatis.mapping.Environment;
import org.apache.ibatis.session.Configuration;
import org.apache.ibatis.session.SqlSessionFactory;
import org.apache.ibatis.session.SqlSessionFactoryBuilder;
import org.apache.ibatis.transaction.TransactionFactory;
import org.apache.ibatis.transaction.jdbc.JdbcTransactionFactory;

public final class JavaConfigBootstrap {
    private JavaConfigBootstrap() {
    }

    public static SqlSessionFactory createFactory(
            String url, String username, String password) {
        DataSource dataSource = new PooledDataSource(
                "org.postgresql.Driver", url, username, password);
        TransactionFactory transactions = new JdbcTransactionFactory();
        Environment environment = new Environment(
                "local", transactions, dataSource);

        Configuration configuration = new Configuration(environment);
        configuration.setMapUnderscoreToCamelCase(true);
        configuration.addMapper(AnnotatedProductMapper.class);

        return new SqlSessionFactoryBuilder().build(configuration);
    }
}
```

Overload `build(Configuration)` sử dụng cấu hình đã cung cấp. Nó không tự nạp `mybatis-config.xml`, không áp dụng mặc định XML bị bỏ quên và không tự tìm tất cả Mapper trong project. Ứng dụng chịu trách nhiệm đăng ký thành phần cần dùng.

Factory chuẩn giữ tham chiếu đến cấu hình này; không nên hiểu `build(configuration)` như thao tác tạo bản sao độc lập rồi đóng băng cấu hình. Nếu dùng cùng một `Configuration` để tạo nhiều factory, các factory có thể cùng tham chiếu đến chính đối tượng cấu hình đó.

Cách Java thuận tiện khi ứng dụng đã có một `DataSource` do nơi khác quản lý. Khi đó, truyền DataSource đó vào environment thay vì vô tình tạo thêm một pool. Bên tạo hoặc sở hữu DataSource phải xác định trách nhiệm đóng nó khi ứng dụng dừng.

## 9. Build thành công chưa đủ để khẳng định database hoạt động

Cần phân biệt ba mức xác nhận:

| Mức | Điều vừa được xác nhận | Điều chưa được xác nhận đầy đủ |
| --- | --- | --- |
| Tạo factory thành công | Đầu vào đã được xử lý đủ để trả về factory | Kết nối JDBC, quyền SQL, schema và mọi câu lệnh thực tế |
| Lấy connection thành công | Driver, địa chỉ và thông tin xác thực đủ để kết nối tại thời điểm đó | Quyền trên từng bảng, tính đúng của mọi SQL và ánh xạ |
| Thực thi truy vấn đại diện thành công | Đường đi của truy vấn cụ thể, gồm SQL và ánh xạ kết quả | Mọi truy vấn, nhánh SQL động hoặc tình huống giao dịch khác |

Với DataSource thông thường của ví dụ và không có thành phần nào yêu cầu metadata sớm, tạo factory thường chưa cần mở kết nối vật lý. Thậm chí `openSession()` có thể chỉ tạo đối tượng session và giao dịch, còn connection được lấy khi thật sự cần thực thi SQL.

Tuy nhiên, không thể khẳng định bootstrap **luôn luôn** không chạm database. Ví dụ, cấu hình `databaseIdProvider` có thể cần lấy metadata từ connection để nhận diện hệ quản trị; DataSource hoặc thành phần tùy biến cũng có thể khởi tạo kết nối sớm.

Do đó, hai nhận định sau đều thiếu điều kiện:

- “Factory tạo được thì chắc chắn mật khẩu đúng.”
- “Mọi lỗi kết nối chỉ có thể xảy ra ở truy vấn đầu tiên.”

Nếu ứng dụng cần xác nhận database sẵn sàng trước khi nhận traffic, hãy thiết kế kiểm tra kết nối hoặc truy vấn đại diện phù hợp. Phân biệt kiểm tra này với việc đơn thuần parse XML.

## 10. Lỗi thường gặp và cách khoanh vùng

| Triệu chứng | Nguyên nhân cần kiểm tra | Hướng xử lý |
| --- | --- | --- |
| Không tìm thấy `mybatis-config.xml` | Tài nguyên không có trên classpath hoặc sai đường dẫn | Kiểm tra đường dẫn tài nguyên trong gói ứng dụng |
| Lỗi parse cấu hình | XML sai cấu trúc, sai thứ tự phần tử hoặc setting không hợp lệ | Đọc nguyên nhân gốc và vị trí cấu hình được báo |
| Không tạo được type alias hoặc handler | Sai tên lớp, thiếu dependency, lớp không đáp ứng yêu cầu khởi tạo | Kiểm tra lớp được cấu hình và classpath |
| Không tìm thấy Mapper resource | Đường dẫn `<mapper resource>` sai hoặc file chưa được đóng gói | Đối chiếu tên tài nguyên, kể cả chữ hoa/chữ thường |
| Mapper chưa được đăng ký | Chỉ có interface trong source nhưng chưa đăng ký | Đăng ký qua XML, annotation/package scan hoặc Java theo cấu hình đang dùng |
| `Invalid bound statement` | Interface và statement không khớp, hoặc XML không được nạp | Kiểm tra namespace, ID phương thức và tài nguyên Mapper |
| Trùng statement hoặc đăng ký trùng | Nhiều nguồn khai báo cùng định danh câu lệnh | Xác định nguồn khai báo cho từng statement |
| Mở session thất bại do thiếu environment | Chọn ID không tồn tại hoặc chưa gắn environment trong Java thuần | Kiểm tra environment của factory sau bootstrap |
| Lỗi driver, xác thực hoặc kết nối | JDBC driver, URL, tài khoản hoặc database chưa sẵn sàng | Kiểm tra ở thời điểm lấy connection thực tế |
| Lỗi cú pháp SQL hoặc không có bảng | SQL chỉ được kiểm tra bởi database khi thực thi, hoặc schema khác dự kiến | Thực thi truy vấn đại diện trên đúng database/schema |

Khi XML build thất bại, MyBatis thường bọc nguyên nhân bằng ngoại lệ tầng persistence. Chỉ đọc thông báo ngoài cùng như “Error building SqlSession” có thể chưa đủ. Cần xem chuỗi `cause`, tài nguyên đang phân tích và định danh statement liên quan nếu có.

Không sửa lỗi parse bằng cách bắt mọi exception rồi trả về `null`. Cách đó làm mất ngữ cảnh và đẩy lỗi sang thời điểm nhận request. Nếu MyBatis là phụ thuộc bắt buộc của ứng dụng, hãy để quá trình khởi động thất bại với thông báo đủ rõ.

## 11. Vòng đời và những lựa chọn dễ gây lỗi

### 11.1. Tạo factory trong từng request

```java
// Không nên đặt bootstrap ở đây.
public Product loadProduct(long id) throws Exception {
    SqlSessionFactory factory = MyBatisBootstrap.createFactory(
            new Properties());
    try (SqlSession session = factory.openSession()) {
        return session.getMapper(ProductMapper.class).findById(id);
    }
}
```

Mỗi lời gọi có thể parse lại cấu hình, đăng ký lại Mapper và tạo DataSource mới. Nếu cấu hình dùng pool, đây còn là nguy cơ tạo nhiều pool có vòng đời không được kiểm soát.

Nên khởi tạo factory một lần và truyền vào repository:

```java
package example.mybatis;

import java.util.Objects;
import org.apache.ibatis.session.SqlSession;
import org.apache.ibatis.session.SqlSessionFactory;

public final class ProductRepository {
    private final SqlSessionFactory factory;

    public ProductRepository(SqlSessionFactory factory) {
        this.factory = Objects.requireNonNull(factory);
    }

    public Product findById(long id) {
        try (SqlSession session = factory.openSession()) {
            return session.getMapper(ProductMapper.class).findById(id);
        }
    }
}
```

### 11.2. Dùng một session làm singleton

Giữ một `SqlSession` trong field dùng chung cho mọi request trộn lẫn phạm vi giao dịch, trạng thái executor và local cache giữa những công việc không liên quan. Cách tổ chức đúng trong Java thuần là chia sẻ factory, mở session cho từng đơn vị công việc và đóng trong phạm vi đó.

Đơn vị công việc có thể bao gồm nhiều lời gọi repository cần cùng một giao dịch. Khi đó, thiết kế lớp dịch vụ để chúng nhận cùng session hoặc cùng cơ chế giao dịch; không áp dụng máy móc “mỗi phương thức luôn tự mở session” nếu điều đó phá vỡ yêu cầu nguyên tử.

### 11.3. Hiểu factory như tài nguyên có close chung

Interface `SqlSessionFactory` không cung cấp phương thức `close()` chung như `SqlSession`. Đóng session trả connection theo cơ chế của DataSource nhưng không đồng nghĩa đóng toàn bộ pool.

Nếu ứng dụng tự tạo `PooledDataSource`, vòng đời dừng ứng dụng phải xử lý pool theo API tương ứng, chẳng hạn `forceCloseAll()` của loại DataSource này. Nếu pool do framework hoặc container sở hữu, để chủ sở hữu quản lý vòng đời thay vì tự đóng ở mỗi truy vấn.

### 11.4. Sửa Configuration sau khi phục vụ

Việc thay registry Mapper, interceptor hoặc settings khi request đang chạy dễ khiến các thành phần nhìn thấy cấu hình không nhất quán. Bootstrap nên hoàn tất trước khi công bố factory cho luồng xử lý nghiệp vụ. Nếu cần thay cấu hình động, phải thiết kế cơ chế thay thế và thu hồi tài nguyên riêng; builder không cung cấp sẵn một quy trình hot reload an toàn.

## 12. Liên hệ với Spring Boot

Trong ứng dụng Spring Boot tích hợp MyBatis, thường để cơ chế tích hợp dựng và đăng ký `SqlSessionFactory` trong container. MyBatis-Spring có `SqlSessionFactoryBean` hỗ trợ tạo factory từ DataSource và cấu hình do Spring quản lý.

Cần phân biệt:

- `SqlSessionFactoryBuilder`: API bootstrap thuộc MyBatis core.
- `SqlSessionFactoryBean`: thành phần tích hợp Spring để sản xuất `SqlSessionFactory`.
- `SqlSessionTemplate`: thành phần truy cập session do MyBatis-Spring quản lý, được thiết kế để dùng chung an toàn và phối hợp với giao dịch Spring.

Vì vậy, quy tắc “không dùng chung `DefaultSqlSession` giữa nhiều luồng” không được suy diễn thành “mọi đối tượng mang API session đều phải tạo thủ công cho từng request”. Trong Spring, ứng dụng thường tiêm Mapper và để framework phối hợp session với giao dịch hiện tại.

Không mang nguyên ví dụ Java thuần vào một service Spring rồi tự build thêm factory trong từng phương thức. Điều đó có thể tạo đường truy cập dữ liệu ngoài cấu hình và giao dịch mà container đang quản lý. Hiểu builder giúp giải thích quá trình khởi tạo bên dưới, còn ứng dụng phải theo vòng đời của cơ chế tích hợp đã chọn.

## 13. Tự kiểm tra mức hiểu

### Câu 1: Tại sao builder nên là biến cục bộ còn factory dùng lâu dài?

Builder chỉ cần trong giai đoạn tạo cấu hình và factory. Factory giữ cấu hình phục vụ nhiều lần mở session; tái tạo liên tục gây chi phí bootstrap và có thể nhân số lượng pool.

### Câu 2: Một file XML có hai environment thì factory dùng cả hai cùng lúc không?

Không. Lần build chọn một environment theo ID truyền vào hoặc ID mặc định. Cần hai cấu hình độc lập thì thiết kế hai factory hoặc một cơ chế định tuyến được quản lý riêng.

### Câu 3: Mật khẩu sai mà build vẫn thành công có phải MyBatis bỏ qua cấu hình không?

Không nhất thiết. Nếu bootstrap chưa cần connection, lỗi xác thực chưa có cơ hội xuất hiện. Kiểm tra kết nối hoặc truy vấn đại diện mới xác nhận được phần đó.

### Câu 4: Properties truyền vào builder có thay cho tham số của Mapper không?

Không. Properties phục vụ thay thế cấu hình trong giai đoạn khởi tạo. Tham số Mapper được truyền theo từng lời gọi và ràng buộc vào SQL khi thực thi.

### Câu 5: Chỉ gọi build(configuration) có tự tìm Mapper XML trong project không?

Không. Overload này dùng đối tượng đã cung cấp; việc đăng ký Mapper và các tài nguyên cần thiết thuộc trách nhiệm xây dựng cấu hình trước đó.

### Câu 6: Có thể trả Mapper ra ngoài try-with-resources của session không?

Không nên làm với Mapper proxy lấy từ session Java thuần. Proxy gắn với session đó; khi session đóng, proxy không còn phạm vi thực thi hợp lệ cho công việc tiếp theo.

## 14. Bài tập thực hành

Thực hiện trong một ứng dụng thử nghiệm riêng, với database và schema đã chuẩn bị:

1. Áp dụng ví dụ XML, tạo bảng `product` có các cột `id`, `name`, `unit_price`, thêm một bản ghi và gọi `findById`.
2. Kiểm tra `factory.getConfiguration().getEnvironment().getId()` sau bootstrap để xác nhận environment đã chọn.
3. Đặt `db.username` ở cả ba nguồn properties; quan sát giá trị cấu hình cuối cùng bằng một kiểm tra cục bộ không ghi mật khẩu vào log.
4. Cố ý đổi tên Mapper resource để quan sát lỗi nạp tài nguyên. Sau đó sửa lại và đổi tên statement ID để so sánh thời điểm lỗi binding xuất hiện.
5. Thử một thông tin xác thực sai, ghi nhận lỗi xuất hiện tại build, lấy connection hay truy vấn trong cấu hình thực tế của bạn. Giải thích theo thành phần có yêu cầu connection sớm hay không.
6. Chuyển sang `Configuration` Java và Mapper annotation; giữ cùng hành vi truy vấn nhưng xác định rõ nơi tạo và nơi đóng DataSource.

Kết quả cần giải thích được hai ranh giới: bootstrap chuẩn bị cấu hình để factory mở session, còn thực thi SQL và giao dịch diễn ra trong phạm vi sử dụng session. Phân biệt được hai ranh giới này là nền tảng để học tiếp executor, cache, batch và tích hợp giao dịch một cách nhất quán.