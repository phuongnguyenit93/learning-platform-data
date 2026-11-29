# Xây dựng SqlSessionFactory từ XML hoặc Configuration Java

## Mục tiêu bài học

`SqlSessionFactory` là điểm xuất phát để mở `SqlSession` trong ứng dụng dùng MyBatis trực tiếp. Muốn truy vấn chạy đúng, factory cần được xây dựng từ một cấu hình thống nhất: nguồn kết nối, cơ chế giao dịch, Mapper, ánh xạ và các tùy chọn thực thi.

Trong chương **Thiết lập** của module **MYBATIS**, bài này hướng dẫn hai cách tạo factory: đọc XML và dựng đối tượng `Configuration` bằng Java. Cả hai đều phục vụ mục tiêu chủ động viết SQL, bind tham số và ánh xạ kết quả nhất quán về đối tượng Java. Đây cũng là nền để mở rộng sang `resultMap`, SQL động, `TypeHandler`, cache, batch, kiểm thử và tích hợp Spring Boot.

Sau bài học, bạn có thể:

- Giải thích quan hệ giữa `SqlSessionFactoryBuilder`, `Configuration`, `Environment`, `SqlSessionFactory` và `SqlSession`.
- Xây dựng factory từ một tài nguyên XML trên classpath.
- Truyền properties và chọn environment rõ ràng khi khởi tạo.
- Dựng cấu hình Java tương đương và đăng ký Mapper.
- Quản lý đúng vòng đời factory, session và connection pool.
- Kiểm tra lần lượt lỗi cấu hình, kết nối, đăng ký SQL và ánh xạ dữ liệu.

## 1. Bức tranh khởi tạo MyBatis

```mermaid
flowchart TD
    A[XML và properties] --> B[SqlSessionFactoryBuilder]
    C[Configuration dựng bằng Java] --> B
    B --> D[SqlSessionFactory]
    D --> E[SqlSession theo từng đơn vị công việc]
    E --> F[Mapper]
    F --> G[SQL qua JDBC]
    H[Environment: DataSource và TransactionFactory] --> C
```

XML được phân tích để tạo cấu hình nội bộ; cấu hình Java được cung cấp trực tiếp. Hai đường đi cuối cùng đều tạo factory có thể mở session từ cấu hình đã chuẩn bị.

| Thành phần | Vai trò | Vòng đời thường dùng |
| --- | --- | --- |
| `SqlSessionFactoryBuilder` | Đọc hoặc nhận cấu hình rồi xây dựng factory | Ngắn, trong quá trình bootstrap |
| `Configuration` | Chứa settings, Mapper, mapped statement, type handler và environment | Chuẩn bị trước khi ứng dụng bắt đầu dùng factory |
| `Environment` | Gắn ID môi trường với `DataSource` và `TransactionFactory` | Cùng ngữ cảnh cấu hình factory |
| `SqlSessionFactory` | Tạo session theo cấu hình đã xây dựng | Dùng chung trong phạm vi ứng dụng và nguồn dữ liệu tương ứng |
| `SqlSession` | Thực hiện thao tác dữ liệu và quản lý ngữ cảnh làm việc | Ngắn, theo đơn vị công việc hoặc giao dịch |

Factory thường được tạo một lần cho một ngữ cảnh cấu hình, rồi dùng lại. Session thông thường không được lưu làm biến dùng chung cho mọi yêu cầu và không được chia sẻ tùy ý giữa các thread.

Việc factory đã được tạo thành công chưa chứng minh DB truy cập được. Một số nguồn dữ liệu chỉ lấy kết nối khi ứng dụng mở hoặc sử dụng session để thực thi SQL. Do đó cần một bước kiểm tra kết nối và truy vấn thực tế riêng.

## 2. Ví dụ xuyên suốt và điều kiện chuẩn bị

Ví dụ sử dụng MyBatis trực tiếp với JDBC, chưa có Spring. Để tập trung vào bootstrap, ta dùng H2 trong bộ nhớ và Mapper annotation đơn giản. XML ở đây là **tệp cấu hình MyBatis**, không bắt buộc SQL cũng phải nằm trong XML.

Cần có trên classpath:

- MyBatis với các package `org.apache.ibatis.*`.
- JDBC driver H2 với lớp `org.h2.Driver`.
- JDK tương thích với các phiên bản thư viện đã được dự án lựa chọn.

Trong dự án thực tế, khai báo và cố định phiên bản dependency theo cấu hình build của dự án. Nếu dùng MySQL, PostgreSQL hoặc DB khác, phải thay cả driver, JDBC URL và những SQL phụ thuộc dialect. Không chỉ thay tên environment.

Cấu trúc tài nguyên minh họa:

```text
src/main/java/
  example/catalog/Product.java
  example/catalog/ProductMapper.java
  example/catalog/MyBatisBootstrap.java
  example/catalog/Demo.java

src/main/resources/
  mybatis-config.xml
```

Tên tài nguyên `mybatis-config.xml` được tìm trên classpath sau khi đóng gói. Nó không phải đường dẫn tuyệt đối tới thư mục source trên máy lập trình viên.

### 2.1. Đối tượng nhận kết quả

```java
package example.catalog;

import java.math.BigDecimal;

public class Product {
    private Long id;
    private String name;
    private BigDecimal unitPrice;

    public Product() {
    }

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

### 2.2. Mapper dùng chung cho cả hai cách khởi tạo

```java
package example.catalog;

import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;

public interface ProductMapper {
    @Select("SELECT id, name, unit_price FROM product WHERE id = #{id}")
    Product findById(@Param("id") long id);
}
```

`#{id}` là tham số giá trị được bind, không phải phép nối chuỗi trực tiếp vào SQL. Cột `unit_price` sẽ được ánh xạ về thuộc tính `unitPrice` nhờ setting được bật ở cả hai cấu hình bên dưới.

Nếu không dùng setting đó, có thể chọn alias hoặc khai báo ánh xạ tường minh. Bài này cố ý giữ cùng một setting ở hai đường bootstrap để dễ đối chiếu.

## 3. Cách thứ nhất: xây dựng factory từ XML

### 3.1. Tệp mybatis-config.xml

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE configuration
    PUBLIC "-//mybatis.org//DTD Config 3.0//EN"
    "https://mybatis.org/dtd/mybatis-3-config.dtd">
<configuration>
    <settings>
        <setting name="mapUnderscoreToCamelCase" value="true" />
    </settings>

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
        <mapper class="example.catalog.ProductMapper" />
    </mappers>
</configuration>
```

Những điểm cần đọc rõ:

- `<settings>` chứa tùy chọn của MyBatis, không phải property của JDBC driver.
- `default="local"` chọn environment mặc định khi lời gọi build không chỉ định environment khác.
- `<transactionManager type="JDBC">` chọn cơ chế giao dịch JDBC cho ví dụ MyBatis trực tiếp.
- `<dataSource type="POOLED">` sử dụng pool tích hợp của MyBatis.
- `${db.url}` và các biểu thức tương tự được thay bằng biến cấu hình trong quá trình bootstrap.
- `<mapper class="...">` đăng ký interface có SQL annotation của ví dụ.

Các phần tử cấu hình phải tuân thủ thứ tự mà định dạng MyBatis quy định. Ví dụ này đặt settings trước environments và mappers sau environments. Nếu bổ sung properties, type aliases, type handlers hoặc plugins, cần đặt chúng ở vị trí hợp lệ, thay vì thêm tùy tiện ở cuối XML.

Biểu thức `${...}` trong **cấu hình bootstrap** không nên bị nhầm với việc chèn chuỗi SQL động từ đầu vào người dùng. Trong câu SQL Mapper, lựa chọn giữa `#{...}` và `${...}` có tác động trực tiếp đến cách truyền dữ liệu và nguy cơ SQL injection.

### 3.2. Đọc XML và truyền Properties

Phương thức khởi tạo cốt lõi:

```java
try (Reader reader = Resources.getResourceAsReader("mybatis-config.xml")) {
    SqlSessionFactory factory = new SqlSessionFactoryBuilder()
        .build(reader, "local", properties);
}
```

Các import tương ứng là `java.io.Reader`, `org.apache.ibatis.io.Resources` và những kiểu thuộc `org.apache.ibatis.session`.

`Reader` chỉ cần trong quá trình đọc cấu hình, nên có thể đóng sau khi build xong. Factory tiếp tục tồn tại và dùng lại được; nó không cần giữ reader mở cho mỗi lần truy vấn.

Không tạo reader rồi truyền qua nhiều lần build vì luồng đọc đã bị tiêu thụ. Nếu thực sự cần xây dựng factory khác từ cùng tài nguyên, hãy mở reader mới và cân nhắc rõ vòng đời nguồn dữ liệu được tạo thêm.

### 3.3. Lựa chọn overload của build

| Dạng gọi minh họa | Ý nghĩa |
| --- | --- |
| `build(reader)` | Dùng cấu hình từ XML và environment mặc định |
| `build(reader, "local")` | Chọn environment theo ID tường minh |
| `build(reader, properties)` | Truyền biến cấu hình, dùng environment mặc định |
| `build(reader, "local", properties)` | Chọn environment và truyền biến cấu hình |
| `build(configuration)` | Dùng đối tượng cấu hình đã dựng bằng Java |

Builder cũng có các dạng nhận `InputStream`. Chọn dạng phù hợp với nguồn tài nguyên, đồng thời quản lý vòng đời stream hoặc reader rõ ràng.

Environment truyền vào phải khớp ID được khai báo. Chọn `"production"` không làm MyBatis tự tạo môi trường production từ environment `"local"`. Với factory cần mở session JDBC, phải có environment hợp lệ chứa nguồn dữ liệu và cơ chế giao dịch phù hợp.

## 4. Properties: giá trị đến từ đâu?

### 4.1. Bộ giá trị cho H2 trong bộ nhớ

Đây là cấu hình thực hành, không phải tài khoản DB triển khai:

```java
Properties properties = new Properties();
properties.setProperty("db.driver", "org.h2.Driver");
properties.setProperty(
    "db.url", "jdbc:h2:mem:mybatis_setup;DB_CLOSE_DELAY=-1"
);
properties.setProperty("db.username", "sa");
properties.setProperty("db.password", "");
```

`DB_CLOSE_DELAY=-1` giúp H2 giữ DB trong bộ nhớ khi connection cuối cùng đóng, trong phạm vi JVM tương ứng. Cấu hình này hữu ích cho ví dụ có bước tạo bảng và bước truy vấn dùng các connection khác nhau.

Một chương trình DB client ở JVM khác không tự nhìn thấy cùng DB H2 trong bộ nhớ chỉ nhờ gõ cùng URL này. Trong bài, khởi tạo schema và truy vấn đều thực hiện trong cùng chương trình.

### 4.2. Kết hợp với phần tử properties trong XML

Có thể khai báo giá trị mặc định trực tiếp hoặc qua tài nguyên cấu hình:

```xml
<properties resource="database.properties">
    <property name="db.username" value="local_user" />
</properties>
```

Đây là biến thể minh họa, không cần thêm vào XML chính để chạy ví dụ. Nếu dùng, phần tử `<properties>` nằm trước `<settings>`, và tài nguyên được tham chiếu phải tồn tại trên classpath.

Khi phối hợp các nguồn property, thứ tự ưu tiên của MyBatis là:

1. Giá trị khai báo trong thân `<properties>` được đọc trước.
2. Giá trị nạp từ tài nguyên `resource` hoặc `url` ghi đè khóa trùng.
3. Giá trị truyền trực tiếp vào phương thức build ghi đè những nguồn trước.

Không cấu hình đồng thời `resource` và `url` trong cùng phần tử properties. Với những khóa bắt buộc như URL và driver, nên kiểm tra đầu vào và báo lỗi sớm thay vì chờ driver gặp một URL sai.

MyBatis không mặc nhiên biến mọi biến môi trường hệ điều hành thành biến `${...}`. Nếu muốn dùng `DB_URL`, ứng dụng cần đọc biến đó và đưa vào `Properties`, hoặc sử dụng cơ chế cấu hình của framework đang quản lý ứng dụng.

Ví dụ nguyên tắc truyền một biến môi trường:

```java
String dbUrl = System.getenv("DB_URL");
if (dbUrl == null || dbUrl.trim().isEmpty()) {
    throw new IllegalStateException("Thiếu DB_URL");
}
properties.setProperty("db.url", dbUrl);
```

Không in toàn bộ properties có mật khẩu ra log để kiểm tra. Có thể ghi ID environment và tên tài nguyên, đồng thời che thông tin nhạy cảm của cấu hình kết nối.

## 5. Cách thứ hai: dựng Configuration bằng Java

Các thành phần của XML được biểu diễn bằng đối tượng Java:

```text
POOLED dataSource       → PooledDataSource
JDBC transactionManager → JdbcTransactionFactory
environment local       → Environment
settings                → setter trên Configuration
mappers                 → addMapper hoặc cơ chế đăng ký phù hợp
```

Lớp dưới đây cung cấp cả hai đường xây dựng để đối chiếu. Trong một lần chạy, chỉ chọn một đường làm nguồn cấu hình chính:

```java
package example.catalog;

import java.io.IOException;
import java.io.Reader;
import java.util.Properties;
import org.apache.ibatis.datasource.pooled.PooledDataSource;
import org.apache.ibatis.io.Resources;
import org.apache.ibatis.mapping.Environment;
import org.apache.ibatis.session.Configuration;
import org.apache.ibatis.session.SqlSessionFactory;
import org.apache.ibatis.session.SqlSessionFactoryBuilder;
import org.apache.ibatis.transaction.jdbc.JdbcTransactionFactory;

public final class MyBatisBootstrap {
    private MyBatisBootstrap() {
    }

    public static Properties localProperties() {
        Properties properties = new Properties();
        properties.setProperty("db.driver", "org.h2.Driver");
        properties.setProperty(
            "db.url", "jdbc:h2:mem:mybatis_setup;DB_CLOSE_DELAY=-1"
        );
        properties.setProperty("db.username", "sa");
        properties.setProperty("db.password", "");
        return properties;
    }

    public static SqlSessionFactory fromXml(Properties properties)
            throws IOException {
        try (Reader reader = Resources.getResourceAsReader(
                "mybatis-config.xml")) {
            return new SqlSessionFactoryBuilder()
                .build(reader, "local", properties);
        }
    }

    public static SqlSessionFactory fromJava(Properties properties) {
        PooledDataSource dataSource = new PooledDataSource(
            required(properties, "db.driver"),
            required(properties, "db.url"),
            required(properties, "db.username"),
            required(properties, "db.password")
        );

        Environment environment = new Environment.Builder("local")
            .transactionFactory(new JdbcTransactionFactory())
            .dataSource(dataSource)
            .build();

        Configuration configuration = new Configuration(environment);
        configuration.setMapUnderscoreToCamelCase(true);
        configuration.addMapper(ProductMapper.class);

        return new SqlSessionFactoryBuilder().build(configuration);
    }

    private static String required(Properties properties, String key) {
        String value = properties.getProperty(key);
        if (value == null) {
            throw new IllegalArgumentException("Thiếu property: " + key);
        }
        return value;
    }
}
```

Hàm `required` trong ví dụ chỉ kiểm tra khóa có tồn tại, cho phép mật khẩu rỗng của DB H2 thực hành. Trong ứng dụng thật, cần kiểm tra thêm định dạng và quy tắc hợp lệ cho từng khóa. Không dùng một quy tắc “mọi giá trị đều không rỗng” nếu hệ thống hợp lệ cho phép một số trường rỗng.

### 5.1. Thứ tự dựng cấu hình Java

Trình tự dễ kiểm soát là:

1. Chuẩn bị và kiểm tra cấu hình đầu vào.
2. Tạo hoặc nhận `DataSource` có vòng đời rõ ràng.
3. Tạo `TransactionFactory` phù hợp.
4. Gắn hai thành phần đó vào `Environment`.
5. Tạo `Configuration`, đặt settings và những thành phần mở rộng cần thiết.
6. Đăng ký Mapper và nguồn mapped statement.
7. Build factory, kiểm tra khả năng truy cập dữ liệu rồi công bố factory cho ứng dụng.

`build(configuration)` không tự tìm thêm `mybatis-config.xml` để trộn cấu hình. `Configuration` được truyền vào phải chứa những thành phần ứng dụng cần.

Factory cũng không phải một bản sao bất biến được tách hoàn toàn khỏi cấu hình gốc. Nên hoàn tất cấu hình trước khi bắt đầu phục vụ yêu cầu, rồi coi cấu hình đã công bố là ổn định. Tránh thay Mapper hoặc settings đồng thời với các truy vấn đang chạy.

### 5.2. Nhận DataSource có sẵn

Không bắt buộc dùng `PooledDataSource`. Nếu ứng dụng đã quản lý nguồn dữ liệu phù hợp, có thể nhận nó qua tham số:

```java
public static SqlSessionFactory fromDataSource(DataSource dataSource) {
    Environment environment = new Environment.Builder("application")
        .transactionFactory(new JdbcTransactionFactory())
        .dataSource(dataSource)
        .build();

    Configuration configuration = new Configuration(environment);
    configuration.setMapUnderscoreToCamelCase(true);
    configuration.addMapper(ProductMapper.class);
    return new SqlSessionFactoryBuilder().build(configuration);
}
```

Đoạn này dùng `javax.sql.DataSource` và các import MyBatis như lớp bootstrap. Nó vẫn minh họa **MyBatis trực tiếp với giao dịch JDBC**, chưa phải cấu hình giao dịch Spring.

Khi nguồn dữ liệu được truyền vào từ thành phần khác, phải xác định bên nào sở hữu và đóng nó. Không tự tạo thêm pool chỉ để bọc một pool đã có, cũng không đóng nguồn dữ liệu dùng chung sau mỗi truy vấn.

## 6. Đăng ký Mapper: interface và SQL phải khớp nhau

Ví dụ chính có SQL annotation, nên cả hai cách đều đăng ký cùng interface:

```xml
<mapper class="example.catalog.ProductMapper" />
```

```java
configuration.addMapper(ProductMapper.class);
```

Nếu chuyển SQL sang Mapper XML, có thể dùng đăng ký tài nguyên:

```xml
<mappers>
    <mapper resource="example/catalog/ProductMapper.xml" />
</mappers>
```

Khi đó tài nguyên phải có namespace đúng với tên đầy đủ của interface, và ID câu lệnh phải khớp phương thức tương ứng. SQL và ánh xạ của Mapper XML cần được khai báo đầy đủ; đăng ký interface trống không tự sinh CRUD.

Trong cấu hình Java, `addMapper` còn có cơ chế tìm Mapper XML đồng vị trí theo tên interface trên classpath, chẳng hạn `example/catalog/ProductMapper.xml`. Nếu XML nằm ở chỗ khác, cần nạp nó bằng cơ chế đăng ký phù hợp, không mặc nhiên cho rằng MyBatis sẽ quét toàn bộ tài nguyên trong ứng dụng.

Đừng khai báo cùng một câu lệnh bằng cả annotation và XML với cùng định danh rồi mong chúng tự ghi đè theo ý muốn. Hãy chọn một nơi định nghĩa rõ ràng cho mỗi mapped statement.

| Sai lệch | Hệ quả có thể gặp |
| --- | --- |
| Interface chưa đăng ký | Không lấy được Mapper từ cấu hình |
| Có interface nhưng thiếu mapped statement | Lấy được proxy nhưng gọi phương thức báo không tìm thấy statement |
| Namespace XML sai | ID SQL không khớp hợp đồng Mapper mong đợi |
| XML không được đóng gói vào classpath | Bootstrap hoặc lần gọi Mapper thất bại tùy cách nạp |
| ID SQL khai báo trùng | Lỗi cấu hình mapped statement |

## 7. Chạy một truy vấn để xác nhận bootstrap

Lớp demo dưới đây chọn cách XML. Có thể thay một dòng để chọn cách Java, còn Mapper và bước truy vấn giữ nguyên.

Phần tạo bảng chỉ dành cho DB H2 trong bộ nhớ của bài thực hành. Chạy nó một lần trên DB mới; đây không phải cơ chế migration hay cách khởi tạo schema của hệ thống triển khai.

```java
package example.catalog;

import java.sql.Connection;
import java.sql.SQLException;
import java.sql.Statement;
import java.util.Properties;
import javax.sql.DataSource;
import org.apache.ibatis.datasource.pooled.PooledDataSource;
import org.apache.ibatis.session.SqlSession;
import org.apache.ibatis.session.SqlSessionFactory;

public final class Demo {
    public static void main(String[] args) throws Exception {
        Properties properties = MyBatisBootstrap.localProperties();
        SqlSessionFactory factory = MyBatisBootstrap.fromXml(properties);
        // Lựa chọn thay thế:
        // SqlSessionFactory factory = MyBatisBootstrap.fromJava(properties);

        try {
            initializeDatabase(factory);
            readProduct(factory);
        } finally {
            closeOwnedPool(factory);
        }
    }

    private static void initializeDatabase(SqlSessionFactory factory)
            throws SQLException {
        DataSource dataSource = factory.getConfiguration()
            .getEnvironment().getDataSource();

        try (Connection connection = dataSource.getConnection()) {
            connection.setAutoCommit(false);
            try (Statement statement = connection.createStatement()) {
                statement.executeUpdate(
                    "CREATE TABLE product ("
                    + "id BIGINT PRIMARY KEY, "
                    + "name VARCHAR(200) NOT NULL, "
                    + "unit_price DECIMAL(12, 2) NOT NULL)"
                );
                statement.executeUpdate(
                    "INSERT INTO product (id, name, unit_price) "
                    + "VALUES (101, 'Ban phim', 500000.00)"
                );
                connection.commit();
            } catch (SQLException ex) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackError) {
                    ex.addSuppressed(rollbackError);
                }
                throw ex;
            }
        }
    }

    private static void readProduct(SqlSessionFactory factory) {
        try (SqlSession session = factory.openSession()) {
            ProductMapper mapper = session.getMapper(ProductMapper.class);
            Product product = mapper.findById(101L);

            if (product == null || product.getUnitPrice() == null) {
                throw new IllegalStateException(
                    "Chưa lấy được sản phẩm hoặc ánh xạ giá chưa đúng"
                );
            }
            System.out.println(product.getName());
            System.out.println(product.getUnitPrice());
        }
    }

    private static void closeOwnedPool(SqlSessionFactory factory) {
        DataSource dataSource = factory.getConfiguration()
            .getEnvironment().getDataSource();
        if (dataSource instanceof PooledDataSource) {
            ((PooledDataSource) dataSource).forceCloseAll();
        }
    }
}
```

Các SQL cố định ở bước tạo dữ liệu không chứa đầu vào người dùng. Với giá trị đầu vào động, sử dụng tham số bind thay vì ghép chuỗi.

DDL có hành vi giao dịch riêng tùy DB; không suy ra rằng khối rollback trong bootstrap có thể hủy mọi thay đổi schema. Trong ví dụ này, lỗi khởi tạo làm dừng chương trình; lần thử mới nên bắt đầu với DB thực hành mới thay vì trông chờ schema luôn được rollback.

Kết quả mong đợi của phần đọc là tên sản phẩm và giá `500000.00`. Giá được đưa vào `BigDecimal`; việc thuộc tính `unitPrice` có giá trị xác nhận setting ánh xạ tên đã có tác dụng với truy vấn này.

Hai cách bootstrap tương đương ở mức những thành phần đã cấu hình trong bài. Điều này không có nghĩa mọi setting trong một XML bất kỳ đều tự xuất hiện trong cấu hình Java; phải khai báo tương ứng từng thành phần thực sự cần dùng.

## 8. Vòng đời, giao dịch và đóng tài nguyên

### 8.1. Dùng lại factory, mở session ngắn

Một mẫu tổ chức phổ biến:

```text
Khởi động ứng dụng
    → Đọc cấu hình
    → Tạo DataSource và SqlSessionFactory

Mỗi đơn vị công việc
    → Mở SqlSession
    → Lấy Mapper
    → Thực hiện thao tác
    → Commit hoặc rollback nếu có ghi theo giao dịch
    → Đóng SqlSession

Dừng ứng dụng
    → Đóng tài nguyên nguồn dữ liệu do ứng dụng sở hữu
```

Tạo factory trong mỗi request vừa tốn chi phí phân tích cấu hình, vừa có thể tạo thêm pool và làm vòng đời tài nguyên khó kiểm soát.

### 8.2. Đóng session không đồng nghĩa commit

Truy vấn chỉ đọc trong demo dùng try-with-resources để đóng session. Khi thêm thao tác ghi trong MyBatis trực tiếp, hãy chọn chế độ giao dịch rõ ràng:

```java
try (SqlSession session = factory.openSession(false)) {
    try {
        // Gọi các phương thức Mapper có thao tác ghi tại đây.
        session.commit();
    } catch (RuntimeException ex) {
        session.rollback();
        throw ex;
    }
}
```

`openSession(false)` chọn không auto-commit. `openSession(true)` chọn auto-commit và có ý nghĩa khác đối với một chuỗi cập nhật cần thành công hoặc thất bại cùng nhau.

Không dùng `close()` như yêu cầu commit. Đồng thời, flush batch cũng không tự hoàn tất giao dịch. Các bài giao dịch và batch sẽ đi sâu hơn vào những ranh giới này.

### 8.3. Factory không sở hữu mọi cơ chế đóng pool

Interface `SqlSessionFactory` không cung cấp một phương thức `close()` chuẩn để thay thế việc đóng tất cả nguồn dữ liệu của ứng dụng.

Trong demo, chương trình tự tạo pool tích hợp nên chủ động gọi `forceCloseAll()` khi kết thúc. Với nguồn dữ liệu khác, dùng API đóng và vòng đời của chính nguồn dữ liệu đó. Nếu container hoặc Spring sở hữu nguồn dữ liệu, để cơ chế quản lý tương ứng thực hiện việc đóng.

Đóng pool chỉ diễn ra khi không còn công việc cần sử dụng nó. Không đóng pool trong khối finally của mỗi phương thức truy vấn.

## 9. Environment và nhiều nguồn dữ liệu

Một XML có thể khai báo nhiều environment, nhưng một lần build chọn một environment cho factory được tạo ra.

Ví dụ ý tưởng:

```java
SqlSessionFactory reportingFactory;
try (Reader reader = Resources.getResourceAsReader("mybatis-config.xml")) {
    reportingFactory = new SqlSessionFactoryBuilder()
        .build(reader, "reporting", reportingProperties);
}
```

Đoạn này chỉ hợp lệ khi XML thực sự có environment `reporting`. Không áp dụng nguyên trạng vào XML của ví dụ chính, vốn chỉ khai báo `local`.

Nếu ứng dụng cần hai nguồn dữ liệu độc lập, thường cần những factory/ngữ cảnh cấu hình tương ứng và cách chọn Mapper/session rõ ràng. Hai factory không tự tạo một giao dịch nguyên tử chung cho hai DB.

ID environment cũng không phải hệ thống quản lý bí mật, profile hoặc routing hoàn chỉnh. Nó định danh nhóm cấu hình nguồn dữ liệu và giao dịch được MyBatis lựa chọn trong quá trình bootstrap.

## 10. Chọn XML hay Java?

| Tiêu chí | Cấu hình XML | Configuration Java |
| --- | --- | --- |
| Biểu diễn | Tài nguyên cấu hình khai báo | Đối tượng và phương thức Java |
| Nguồn dữ liệu | Khai báo hoặc tra cứu theo cơ chế cấu hình | Có thể truyền trực tiếp DataSource có sẵn |
| Biến cấu hình | Properties và placeholder | Đọc, kiểm tra và truyền giá trị bằng mã |
| Tái cấu trúc tên lớp | Chuỗi tên lớp trong XML cần được cập nhật đúng | Tham chiếu kiểu được compiler hỗ trợ |
| Lỗi có thể phát hiện | Lỗi XML, tài nguyên, tên lớp, statement | Lỗi kiểu Java và lỗi cấu hình lúc khởi tạo |
| SQL Mapper | Có thể dùng XML hoặc annotation | Cũng có thể dùng XML hoặc annotation |

Chọn theo cách quản lý ứng dụng và quy ước của nhóm. Điều quan trọng là giữ một nguồn cấu hình chính dễ lần theo và kiểm tra những khác biệt có chủ đích.

Nếu XML đã khai báo Mapper và settings, đừng thêm một đường Java riêng với những giá trị khác rồi không rõ factory nào đang được sử dụng. Các lỗi “đã bật setting nhưng không có tác dụng” thường cần kiểm tra đúng factory thực tế, không chỉ nhìn một tệp cấu hình tồn tại trong source.

Khi tích hợp Spring Boot, quy trình thường dùng auto-configuration hoặc `SqlSessionFactoryBean` thay cho việc tự gọi builder trong từng service. Cách nhận DataSource, transaction factory và quản lý session lúc đó cần theo cơ chế tích hợp Spring; không sao chép nguyên thiết lập `JDBC` thủ công rồi mặc nhiên coi nó tương đương.

## 11. Chẩn đoán lỗi theo từng bước

| Biểu hiện | Điểm kiểm tra trước |
| --- | --- |
| Không đọc được mybatis-config.xml | Tên tài nguyên, vị trí classpath và kết quả đóng gói |
| Lỗi phân tích XML | Cú pháp, thứ tự phần tử, thuộc tính và tên setting |
| Không tìm thấy lớp driver | JDBC driver có nằm trên runtime classpath không? |
| URL hoặc tài khoản không hợp lệ | Giá trị properties cuối cùng, DB đích và thông tin kết nối |
| Environment không phù hợp | ID truyền vào build có trùng ID khai báo không? |
| Không lấy được Mapper | Interface đã đăng ký vào đúng factory chưa? |
| Gọi Mapper nhưng không tìm thấy statement | Annotation hoặc Mapper XML có được nạp, namespace và ID có khớp không? |
| unitPrice nhận null | Tên cột, setting ánh xạ, alias hoặc resultMap thực tế |
| Chạy ngoài IDE thì mất Mapper XML | Tài nguyên có được đưa vào artifact và runtime classpath không? |
| Thay đổi dữ liệu không được lưu | Auto-commit, commit, rollback và ranh giới giao dịch |

Một trình tự xác minh hiệu quả là: đọc được cấu hình, tạo factory, lấy được connection, gọi được SQL tối thiểu, rồi kiểm tra dữ liệu ánh xạ. Không gộp tất cả lỗi vào kết luận “MyBatis không chạy”.

Với kiểm thử, ưu tiên kiểm tra hành vi có ý nghĩa: truy vấn trả đúng dữ liệu, không tìm thấy trả trạng thái mong đợi, cột snake_case được ánh xạ đúng và giao dịch ghi rollback được khi có lỗi. Chỉ xác nhận factory khác null chưa bao phủ các hành vi này.

## 12. Bài tập tự kiểm tra

### Bài 1 — Chuyển đổi hai cách bootstrap

Chạy ví dụ với XML, sau đó chọn `fromJava` trong lần chạy độc lập trên DB thực hành mới. Giải thích vì sao cùng Mapper vẫn chạy được và liệt kê từng thành phần cần tương đương.

**Hướng trả lời:** DataSource, transaction factory, environment, setting ánh xạ và đăng ký Mapper đều được cung cấp ở cả hai cách. Mapper annotation không phụ thuộc việc cấu hình tổng thể được viết bằng XML hay Java.

### Bài 2 — Tìm lỗi ánh xạ có chủ đích

Tắt `mapUnderscoreToCamelCase` ở một đường bootstrap, giữ nguyên truy vấn và JavaBean. Quan sát `unitPrice`, sau đó sửa bằng alias hoặc khai báo ánh xạ tường minh.

**Tiêu chí đạt:** giải thích được rằng connection thành công và SQL có dữ liệu chưa bảo đảm mọi thuộc tính Java đã được điền đúng.

### Bài 3 — Xác định properties có hiệu lực

Giả sử thân `<properties>` khai báo user A, tài nguyên properties khai báo user B, và tham số build khai báo user C. Giá trị nào được dùng cho cùng một khóa?

**Hướng trả lời:** C có độ ưu tiên cao nhất. Nếu không truyền khóa đó trong tham số build, B ghi đè A. Cần kiểm tra đúng nguồn cấu hình sau khi kết hợp, đồng thời tránh ghi mật khẩu ra log.

### Bài 4 — Đánh giá vòng đời tài nguyên

Một service tạo factory mới mỗi lần gọi, giữ session vào biến static và không đóng pool. Chỉ ra ba vấn đề và đề xuất cách tổ chức lại.

**Hướng trả lời:** chuyển bootstrap về vòng đời ứng dụng, dùng lại factory; mở và đóng session theo đơn vị công việc; xác định chủ sở hữu nguồn dữ liệu và đóng pool khi ứng dụng kết thúc. Session thông thường không được chia sẻ giữa các thread theo kiểu biến static.

## 13. Điểm cần ghi nhớ

Cấu hình XML và `Configuration` Java là hai cách cung cấp thông tin cho cùng cơ chế xây dựng `SqlSessionFactory`. Một thiết lập đầy đủ phải nối được nguồn dữ liệu, giao dịch, Mapper và ánh xạ, đồng thời giữ vòng đời tài nguyên rõ ràng.

Hãy xây dựng factory ở giai đoạn khởi động, kiểm tra bằng một truy vấn thực tế, dùng session ngắn theo công việc và để thành phần sở hữu nguồn dữ liệu chịu trách nhiệm đóng nó. Khi những nền tảng này đã rõ, bạn có thể mở rộng cấu hình sang SQL động, `resultMap`, `TypeHandler`, cache và batch mà vẫn theo dõi được factory nào đang điều khiển hành vi truy cập dữ liệu.
