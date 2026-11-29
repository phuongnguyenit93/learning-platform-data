# Khởi tạo DataSource và môi trường độc lập

## Mục tiêu bài học

Trong ứng dụng Java độc lập, không có Spring Boot tự tạo nguồn dữ liệu hoặc transaction manager cho bạn. Ứng dụng cần khởi tạo `DataSource`, gắn nó vào môi trường MyBatis, xây dựng `SqlSessionFactory`, rồi quản lý các session được mở trong quá trình xử lý.

Bài thuộc chương **Thiết lập** của module **MYBATIS**. Đây là bước chuẩn bị để chủ động viết SQL và ánh xạ tham số, kết quả một cách nhất quán trước khi đi sâu vào Mapper, `resultMap`, SQL động, `TypeHandler`, giao dịch, cache, batch và tích hợp Spring Boot.

Sau bài học, bạn có thể:

- Phân biệt `DataSource`, connection pool, `Environment` và `SqlSessionFactory`.
- Khởi tạo một môi trường MyBatis thuần bằng cấu hình Java hoặc XML.
- Cấp thông tin kết nối từ bên ngoài mã nguồn.
- Quản lý đúng vòng đời pool, connection, session và giao dịch.
- Kiểm tra kết nối theo từng lớp và xác định nơi cần xử lý khi khởi tạo thất bại.

## 1. “Môi trường độc lập” có nghĩa là gì?

Trong bài, môi trường độc lập là một chương trình Java tự khởi tạo MyBatis và các tài nguyên kết nối, không dựa vào cơ chế quản lý tài nguyên của Spring hoặc một máy chủ ứng dụng.

Ví dụ có thể là ứng dụng dòng lệnh, chương trình xử lý dữ liệu định kỳ hoặc một dịch vụ nhỏ có cơ chế khởi động riêng. Độc lập không có nghĩa cơ sở dữ liệu phải chạy trên cùng máy, cũng không có nghĩa bắt buộc dùng cơ sở dữ liệu nhúng.

Các thành phần chính:

```mermaid
flowchart TD
    A[Cấu hình từ môi trường triển khai] --> B[DataSource / Connection pool]
    J[JDBC driver] --> B
    B --> E[Environment]
    T[TransactionFactory] --> E
    E --> C[Configuration của MyBatis]
    M[Mapper và các thiết lập ánh xạ] --> C
    C --> F[SqlSessionFactory]
    F --> S[SqlSession cho đơn vị công việc]
    S --> Q[Mapper và SQL]
    Q --> D[Hệ quản trị cơ sở dữ liệu]
```

`Environment` liên kết một `DataSource` với một `TransactionFactory` và một định danh môi trường. Nó không phải tập biến môi trường của hệ điều hành và không tự quản lý toàn bộ vòng đời ứng dụng.

## 2. DataSource không đồng nghĩa một connection

`javax.sql.DataSource` là giao diện cấp `java.sql.Connection`:

```java
Connection connection = dataSource.getConnection();
```

Một `DataSource` có thể tạo connection mới mỗi lần, quản lý một pool hoặc đại diện cho nguồn dữ liệu do hạ tầng cung cấp.

| Thành phần | Trách nhiệm | Vòng đời điển hình trong ứng dụng độc lập |
|---|---|---|
| JDBC driver | Giao tiếp với hệ quản trị qua JDBC | Có trên runtime classpath |
| `DataSource` có pool | Cấp phát, thu hồi và tái sử dụng connection | Tồn tại theo vòng đời ứng dụng |
| `Connection` | Tài nguyên JDBC cho một quá trình làm việc/giao dịch | Được mượn và trả theo đơn vị công việc |
| `Environment` | Gắn nguồn dữ liệu với cơ chế giao dịch MyBatis | Được cấu hình khi tạo factory |
| `SqlSessionFactory` | Tạo session với cấu hình đã chuẩn bị | Thường dùng chung lâu dài |
| `SqlSession` | Thực hiện thao tác MyBatis trong một ngữ cảnh làm việc | Ngắn, có điểm mở và đóng rõ ràng |
| Mapper lấy từ session | Giao diện gọi statement qua session đó | Dùng trong vòng đời session tương ứng |

Trong pool, `Connection.close()` trên connection được bọc thường trả connection về pool. Đóng pool mới là bước giải phóng các tài nguyên kết nối mà pool quản lý.

Không tạo một pool cho mỗi lần gọi Mapper. Việc đó biến một tài nguyên có chi phí khởi tạo lớn thành đối tượng dùng thoáng qua, làm tăng số kết nối và khó kiểm soát giao dịch.

## 3. Chuẩn bị đầu vào cho ví dụ

Ví dụ chính chọn:

- PostgreSQL làm hệ quản trị.
- JDBC driver PostgreSQL trên runtime classpath.
- HikariCP làm pool.
- MyBatis core với cấu hình Java.
- `JdbcTransactionFactory` cho giao dịch cục bộ do ứng dụng điều phối.

Cần chọn phiên bản các thư viện tương thích với JDK và máy chủ mục tiêu. Mẫu dependency Maven:

```xml
<dependencies>
    <dependency>
        <groupId>org.mybatis</groupId>
        <artifactId>mybatis</artifactId>
        <version>${mybatis.version}</version>
    </dependency>
    <dependency>
        <groupId>com.zaxxer</groupId>
        <artifactId>HikariCP</artifactId>
        <version>${hikaricp.version}</version>
    </dependency>
    <dependency>
        <groupId>org.postgresql</groupId>
        <artifactId>postgresql</artifactId>
        <version>${postgresql.version}</version>
        <scope>runtime</scope>
    </dependency>
</dependencies>
```

Ba thuộc tính phiên bản phải được khai báo trong POM sau khi chọn bộ tương thích. Đây là mẫu dependency, chưa phải toàn bộ cấu hình build và đóng gói của một dự án.

Thông tin kết nối được cấp từ môi trường chạy:

```text
DB_URL=jdbc:postgresql://localhost:5432/mybatis_lab
DB_USERNAME=mybatis_app
DB_PASSWORD=<mật khẩu được cấp bởi môi trường>
```

Cơ sở dữ liệu và tài khoản phải tồn tại, có quyền phù hợp trước khi chạy chương trình. Driver không tự tạo database chỉ vì URL nhắc đến tên đó.

Không ghi mật khẩu vào Mapper XML hoặc đưa nguyên cấu hình có thông tin xác thực ra log. Nếu URL chứa tham số nhạy cảm, cũng cần che các tham số đó khi ghi log.

## 4. Khởi tạo bằng Java: từ DataSource tới Mapper

### 4.1. Ví dụ tự chứa cho bước kiểm tra kết nối

Chương trình dưới đây chỉ chạy `SELECT 1`, không cần tạo bảng nghiệp vụ:

```java
package example;

import java.sql.Connection;
import java.sql.DatabaseMetaData;
import java.util.Objects;

import com.zaxxer.hikari.HikariConfig;
import com.zaxxer.hikari.HikariDataSource;

import org.apache.ibatis.annotations.Select;
import org.apache.ibatis.mapping.Environment;
import org.apache.ibatis.session.Configuration;
import org.apache.ibatis.session.SqlSession;
import org.apache.ibatis.session.SqlSessionFactory;
import org.apache.ibatis.session.SqlSessionFactoryBuilder;
import org.apache.ibatis.transaction.jdbc.JdbcTransactionFactory;

public class StandaloneMyBatisApp {
    public interface ConnectivityMapper {
        @Select("SELECT 1")
        Integer ping();
    }

    private static String requiredEnv(String name) {
        String value = System.getenv(name);
        if (value == null || value.trim().isEmpty()) {
            throw new IllegalStateException("Thiếu biến môi trường: " + name);
        }
        return value;
    }

    private static HikariDataSource createDataSource() {
        HikariConfig config = new HikariConfig();
        config.setJdbcUrl(requiredEnv("DB_URL"));
        config.setUsername(requiredEnv("DB_USERNAME"));
        config.setPassword(requiredEnv("DB_PASSWORD"));
        config.setMaximumPoolSize(4);
        config.setConnectionTimeout(10_000);
        config.setPoolName("mybatis-standalone");
        return new HikariDataSource(config);
    }

    private static SqlSessionFactory createSessionFactory(
            HikariDataSource dataSource) {
        Environment environment = new Environment(
            "local",
            new JdbcTransactionFactory(),
            dataSource
        );

        Configuration configuration = new Configuration(environment);
        configuration.addMapper(ConnectivityMapper.class);

        return new SqlSessionFactoryBuilder().build(configuration);
    }

    public static void main(String[] args) throws Exception {
        try (HikariDataSource dataSource = createDataSource()) {
            try (Connection connection = dataSource.getConnection()) {
                DatabaseMetaData metadata = connection.getMetaData();
                System.out.println("Database: "
                    + metadata.getDatabaseProductName());
                System.out.println("Driver: " + metadata.getDriverName());
            }

            SqlSessionFactory factory = createSessionFactory(dataSource);

            try (SqlSession session = factory.openSession()) {
                ConnectivityMapper mapper = session.getMapper(
                    ConnectivityMapper.class
                );
                Integer result = mapper.ping();
                if (!Objects.equals(result, 1)) {
                    throw new IllegalStateException("Kết quả kiểm tra không đúng");
                }
                System.out.println("MyBatis connection check: PASS");
            }
        }
    }
}
```

`SELECT 1` phù hợp với PostgreSQL trong ví dụ. Khi chọn hệ quản trị khác, câu kiểm tra và URL phải phù hợp với hệ quản trị đó.

### 4.2. Giải thích các điểm khởi tạo

**`HikariConfig`** chứa thông tin kết nối và các thiết lập pool. Giá trị pool size bằng 4, timeout bằng 10 giây chỉ là thông số minh họa cho chương trình nhỏ, không phải cấu hình mặc định nên áp dụng cho mọi hệ thống.

**`HikariDataSource`** là nguồn cấp connection. Driver thường được tìm theo URL và cơ chế đăng ký JDBC khi driver phù hợp có trên classpath. Không bắt buộc luôn gọi `Class.forName(...)` hoặc luôn khai báo tên lớp driver bằng tay.

**`Environment("local", ...)`** đặt tên môi trường là `local`, gắn nguồn dữ liệu với `JdbcTransactionFactory`. Tên `local` không tự đổi host hay thông tin đăng nhập; các giá trị đó đến từ `DataSource` đã truyền vào.

**`Configuration`** giữ cấu hình MyBatis và đăng ký Mapper. Nếu không đăng ký Mapper bằng cách phù hợp, việc có một DataSource hợp lệ chưa đủ để `getMapper(...)` hoạt động.

**`SqlSessionFactoryBuilder`** xây dựng factory. Sau khi tạo xong, ứng dụng giữ factory để mở session; không cần giữ builder cho từng request.

### 4.3. Vì sao kiểm tra JDBC trước Mapper?

Bước lấy connection và đọc metadata giúp tách lỗi kết nối cơ bản khỏi lỗi MyBatis:

```text
Không lấy được connection
    → driver / URL / mạng / xác thực / TLS / pool

Lấy được connection nhưng Mapper không chạy
    → đăng ký Mapper / statement / SQL / cấu hình MyBatis
```

Connection của bước kiểm tra được trả về pool trước khi mở session. Khi thực thi truy vấn, session sử dụng nguồn connection đã cấu hình; đây không phải việc buộc session dùng lại chính đối tượng connection kiểm tra trước đó.

Khởi tạo `SqlSessionFactory` thành công cũng chưa luôn chứng minh truy vấn chạy được. Thời điểm mở connection còn phụ thuộc nguồn dữ liệu và cách sử dụng, nên cần một thao tác xác minh thực tế.

## 5. Environment và TransactionFactory phối hợp như thế nào?

Một MyBatis `Environment` bao gồm ba thành phần chính:

```text
id
transactionFactory
dataSource
```

Trong ứng dụng độc lập dùng giao dịch JDBC cục bộ, `JdbcTransactionFactory` là lựa chọn tự nhiên. Nó cung cấp cơ chế để MyBatis làm việc với commit, rollback và connection theo cách quản lý giao dịch JDBC.

Ứng dụng vẫn quyết định khi nào một đơn vị công việc thành công hoặc thất bại. `TransactionFactory` không hiểu quy tắc “tạo khách hàng và ghi lịch sử phải thành công cùng nhau” nếu ứng dụng chia chúng thành hai session độc lập.

### Phân biệt JDBC và MANAGED

| Lựa chọn | Ý nghĩa sử dụng |
|---|---|
| `JDBC` / `JdbcTransactionFactory` | MyBatis phối hợp trực tiếp với commit và rollback JDBC theo yêu cầu của ứng dụng |
| `MANAGED` / `ManagedTransactionFactory` | Giao việc hoàn tất giao dịch cho môi trường quản lý bên ngoài |

Không chọn `MANAGED` chỉ vì muốn MyBatis “tự quản lý mọi thứ”. Trong chương trình Java độc lập không có bộ quản lý giao dịch bên ngoài, lựa chọn đó có thể khiến ứng dụng không có chủ thể hoàn tất giao dịch theo dự định.

Khi dùng `MANAGED`, quyền sở hữu việc đóng connection cũng cần được cấu hình theo môi trường. Đây là tình huống tích hợp hạ tầng, không phải cách thay thế trực tiếp cho ví dụ JDBC cục bộ.

## 6. Một giao dịch ghi trong môi trường độc lập

### 6.1. Chuẩn bị bảng thử nghiệm

Với PostgreSQL, tạo bảng trong cơ sở dữ liệu học tập:

```sql
CREATE TABLE demo_customer (
    id BIGINT PRIMARY KEY,
    email VARCHAR(255) NOT NULL
);
```

Ví dụ dùng ID do bên gọi cung cấp để tập trung vào giao dịch. Nó không minh họa chiến lược sinh khóa tự động.

Mapper:

```java
package example;

import org.apache.ibatis.annotations.Insert;
import org.apache.ibatis.annotations.Param;

public interface CustomerMapper {
    @Insert("INSERT INTO demo_customer (id, email) VALUES (#{id}, #{email})")
    int insert(@Param("id") long id, @Param("email") String email);
}
```

Đăng ký Mapper khi tạo cấu hình, trước khi build factory:

```java
configuration.addMapper(CustomerMapper.class);
```

### 6.2. Service sở hữu ranh giới giao dịch

```java
package example;

import org.apache.ibatis.session.SqlSession;
import org.apache.ibatis.session.SqlSessionFactory;

public class CustomerService {
    private final SqlSessionFactory factory;

    public CustomerService(SqlSessionFactory factory) {
        this.factory = factory;
    }

    public void create(long id, String email) {
        if (email == null || email.trim().isEmpty()) {
            throw new IllegalArgumentException("Email không được rỗng");
        }

        try (SqlSession session = factory.openSession(false)) {
            try {
                CustomerMapper mapper = session.getMapper(CustomerMapper.class);
                int affected = mapper.insert(id, email.trim());
                if (affected != 1) {
                    throw new IllegalStateException("Số dòng ghi không đúng");
                }
                session.commit();
            } catch (RuntimeException ex) {
                try {
                    session.rollback();
                } catch (RuntimeException rollbackEx) {
                    ex.addSuppressed(rollbackEx);
                }
                throw ex;
            }
        }
    }
}
```

`openSession(false)` yêu cầu session không chạy theo chế độ auto-commit. Trong đường sử dụng JDBC của ví dụ, ứng dụng gọi `commit()` khi toàn bộ công việc thành công, hoặc `rollback()` khi phát hiện lỗi.

Nếu có hai thao tác phải nguyên tử cùng nhau, lấy các Mapper từ cùng session này và thực hiện trước commit. Hai lời gọi nằm trong cùng một phương thức service nhưng mỗi lời gọi tự mở session riêng chưa đủ để có chung một giao dịch.

### 6.3. Đóng session không thay thế thiết kế commit

`try-with-resources` giúp đóng session kể cả khi có lỗi. Tuy nhiên, không nên coi việc rời khỏi khối `try` là tín hiệu tự commit giao dịch.

Trong ví dụ, commit và rollback được thể hiện tường minh để người đọc biết điểm hoàn tất đơn vị công việc. Cơ chế đóng session còn thực hiện xử lý tài nguyên theo trạng thái của session và transaction; nó không phải quy tắc nghiệp vụ thay thế cho lựa chọn thành công/thất bại.

Nếu lỗi mạng xảy ra trong lúc commit, gọi rollback sau đó không chứng minh chắc chắn máy chủ chưa commit. Những nghiệp vụ cần thử lại phải có cơ chế nhận diện yêu cầu hoặc thiết kế xử lý lặp phù hợp.

### 6.4. Giao dịch không vượt qua mọi tài nguyên bên ngoài

Giao dịch JDBC cục bộ quản lý những thao tác thực sự dùng connection của giao dịch đó. Nó không tự rollback một email đã gửi hoặc một lời gọi HTTP đã được dịch vụ khác xử lý.

Tương tự, tự mở hai session từ hai factory trỏ đến hai cơ sở dữ liệu không tạo ra một giao dịch chung. Những trường hợp đó cần thiết kế phối hợp riêng.

## 7. Cách thay thế: cấu hình DataSource bằng XML

Nếu muốn khai báo nguồn dữ liệu trong file cấu hình MyBatis, có thể dùng data source `POOLED` tích hợp sẵn cho bài thực hành. Đây là một lựa chọn thay thế cho cách tạo HikariCP ở mục 4; không tạo cả hai pool cho cùng một đường kết nối.

### 7.1. File mybatis-config.xml

Giả sử file đặt ở `src/main/resources/mybatis-config.xml`:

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
                <property name="poolMaximumActiveConnections" value="4"/>
            </dataSource>
        </environment>
    </environments>
    <mappers>
        <mapper class="example.CustomerMapper"/>
    </mappers>
</configuration>
```

Ở đây Mapper dùng annotation như mục 6 nên đăng ký bằng `class`. Nếu chuyển sang Mapper XML, cần đăng ký resource hoặc dùng cơ chế đăng ký thích hợp, đồng thời bảo đảm namespace và statement id khớp interface.

Các placeholder `${db.url}` trong file cấu hình này là thay thế thuộc tính khi đọc cấu hình. Chúng không phải ví dụ chèn đầu vào người dùng vào SQL Mapper bằng `${...}`.

### 7.2. Cấp Properties khi build factory

```java
import java.io.Reader;
import java.util.Properties;

import org.apache.ibatis.io.Resources;
import org.apache.ibatis.session.SqlSessionFactory;
import org.apache.ibatis.session.SqlSessionFactoryBuilder;

Properties properties = new Properties();
properties.setProperty("db.url", requiredEnv("DB_URL"));
properties.setProperty("db.username", requiredEnv("DB_USERNAME"));
properties.setProperty("db.password", requiredEnv("DB_PASSWORD"));

SqlSessionFactory factory;
try (Reader reader = Resources.getResourceAsReader("mybatis-config.xml")) {
    factory = new SqlSessionFactoryBuilder()
        .build(reader, "local", properties);
}
```

Đoạn mã trên dùng lại hàm `requiredEnv` đã trình bày ở mục 4. Reader có thể đóng sau khi factory được xây dựng; reader không phải tài nguyên dùng để thực thi từng truy vấn sau đó.

Tên resource là đường dẫn trên classpath, không phải đường dẫn tùy ý của thư mục đang chạy. Cần bảo đảm hệ thống build đóng gói file tài nguyên vào artifact cuối cùng.

Biến môi trường hệ điều hành không tự trở thành các property `db.url`, `db.username`, `db.password`. Đoạn Java đã thực hiện việc chuyển từ các biến `DB_*` sang các property này một cách rõ ràng.

### 7.3. Đóng pool POOLED khi kết thúc

`SqlSessionFactory` không cung cấp một phương thức đóng pool chung cho mọi loại `DataSource`. Với ví dụ XML sử dụng đúng `PooledDataSource` của MyBatis, có thể giải phóng connection của pool khi ứng dụng kết thúc:

```java
import org.apache.ibatis.datasource.pooled.PooledDataSource;

PooledDataSource pool = (PooledDataSource) factory.getConfiguration()
    .getEnvironment()
    .getDataSource();

try {
    CustomerService service = new CustomerService(factory);
    service.create(1001L, "demo@example.test");
} finally {
    pool.forceCloseAll();
}
```

Lệnh gọi service này thực sự commit một bản ghi nếu thành công. Chạy lại cùng ID có thể vi phạm khóa chính; hãy sử dụng dữ liệu thử nghiệm phù hợp, không chạy trên nguồn dữ liệu nghiệp vụ thật chỉ để kiểm tra cấu hình.

Phép ép kiểu chỉ hợp lệ vì ví dụ đã biết nguồn dữ liệu là `POOLED` của MyBatis. Với HikariCP, đóng `HikariDataSource`; với nguồn dữ liệu do hạ tầng sở hữu, tuân theo vòng đời mà hạ tầng quy định.

## 8. Chọn môi trường và tách cấu hình triển khai

Trong XML, `default="local"` chỉ định môi trường mặc định khi không truyền lựa chọn khác. Tham số `"local"` trong lệnh build ở mục 7 chọn tường minh môi trường có cùng ID.

Một file có thể khai báo nhiều `environment`, nhưng một `SqlSessionFactory` được xây dựng để sử dụng môi trường đã chọn. Nó không tự chuyển giữa các environment theo từng Mapper hoặc từng request.

| Tình huống | Cách tổ chức phù hợp |
|---|---|
| Cùng cấu trúc ứng dụng, khác host giữa local và test | Cấp bộ thuộc tính kết nối khác nhau khi khởi tạo |
| Cần nhiều cấu hình môi trường trong XML | Đặt ID rõ và truyền đúng ID khi build |
| Một tiến trình cần truy cập hai nguồn dữ liệu độc lập | Tạo nguồn dữ liệu và factory riêng, quản lý ranh giới giao dịch riêng |
| Cần đổi connection của một request theo tenant | Cần thiết kế định tuyến tài nguyên cụ thể; nhiều environment XML chưa tự giải quyết việc đó |

Không lưu nhiều mật khẩu môi trường trong file XML đóng gói chung. Tách bí mật khỏi mã nguồn và kiểm soát cách tiến trình nhận cấu hình.

Khi cấu hình bắt buộc bị thiếu, nên báo lỗi rõ từ lúc khởi tạo. Một giá trị mặc định âm thầm trỏ đến database khác có thể làm ứng dụng kết nối thành công nhưng ghi sai nơi.

## 9. Quản lý vòng đời và luồng xử lý

### 9.1. Thứ tự khởi động

```text
1. Đọc và kiểm tra cấu hình.
2. Khởi tạo DataSource.
3. Xây dựng Environment và Configuration.
4. Đăng ký Mapper và các ánh xạ.
5. Build SqlSessionFactory.
6. Xác minh kết nối và truy vấn đại diện.
7. Bắt đầu nhận công việc.
```

Nếu bước sau thất bại, những tài nguyên đã tạo trước đó vẫn cần được đóng. Ví dụ HikariCP ở mục 4 đặt cả bước build factory bên trong `try-with-resources` của data source để xử lý trường hợp này.

### 9.2. Trong mỗi đơn vị công việc

```text
Mở session
    → lấy Mapper
    → chạy các thao tác liên quan
    → commit hoặc rollback theo kết quả
    → đóng session
```

`SqlSessionFactory` thường được dùng chung giữa các luồng sau khi cấu hình hoàn tất. Một `SqlSession` thông thường không phải đối tượng chia sẻ tùy tiện giữa các luồng.

Không lưu Mapper lấy từ một session sắp đóng vào biến toàn cục để dùng cho các công việc sau. Mapper đó gắn với session đã cấp nó. Khi chuyển sang tích hợp Spring, vòng đời Mapper được quản lý theo cơ chế khác; không trộn hai mô hình.

### 9.3. Thứ tự dừng ứng dụng

```text
Ngừng nhận công việc mới
    → chờ hoặc kết thúc các công việc đang xử lý theo chính sách
    → đóng các session còn thuộc quyền sở hữu ứng dụng
    → đóng DataSource/pool do ứng dụng tạo
```

Đóng pool khi các request vẫn đang sử dụng connection có thể làm các thao tác đang chạy thất bại. Trong chương trình CLI ngắn, các khối `try` lồng nhau thường đủ để thể hiện thứ tự. Trong dịch vụ chạy lâu, cần gắn bước đóng vào cơ chế shutdown của ứng dụng.

Không mặc định mọi `DataSource` đều có `close()`. Giao diện `DataSource` không quy định một phương thức đóng chung; cách giải phóng tài nguyên phụ thuộc triển khai và quyền sở hữu.

## 10. Thiết lập pool và timeout có ý nghĩa gì?

Các giá trị timeout ở những lớp khác nhau không đồng nghĩa:

| Loại thiết lập | Phạm vi chính |
|---|---|
| Thời gian chờ lấy connection của pool | Đợi pool cấp một connection có thể dùng |
| Timeout thiết lập kết nối của driver | Quá trình kết nối tới máy chủ theo driver |
| Timeout đọc/socket của driver | Hoạt động giao tiếp mạng theo khả năng và cấu hình driver |
| Statement timeout | Thời gian thực thi câu lệnh theo hỗ trợ của JDBC/driver/hệ quản trị |
| Giới hạn giao dịch hoặc khóa phía server | Quy tắc thực thi của hệ quản trị |

Trong ví dụ, `setConnectionTimeout(10_000)` của HikariCP không có nghĩa mọi câu SQL sẽ bị hủy sau 10 giây. Để kiểm soát thời gian truy vấn, cần thiết lập ở đúng lớp và xác nhận hành vi thực tế.

Kích thước pool phải tính theo tổng số instance và giới hạn máy chủ:

```text
Tổng connection tối đa do các instance dự kiến dùng
    ≈ số instance × maximumPoolSize mỗi instance
```

Đây chỉ là ước lượng cho các pool tương đương; còn phải cộng các pool khác, công cụ vận hành và tác vụ nền. Pool cạn cũng có thể do session không đóng hoặc giao dịch chờ khóa lâu, không nhất thiết vì pool quá nhỏ.

## 11. Chẩn đoán lỗi khởi tạo và kết nối

| Hiện tượng | Cần kiểm tra trước |
|---|---|
| Thiếu biến `DB_*` | Cách tiến trình nhận cấu hình trong IDE, terminal hoặc môi trường triển khai |
| Không tìm thấy driver | Runtime dependency, tên lớp nếu có cấu hình tường minh và gói triển khai |
| `No suitable driver` | URL JDBC có khớp driver và driver có được nạp không |
| Connection refused | Host, cổng, server và đường kết nối mạng |
| Lỗi xác thực hoặc TLS | Tài khoản, quyền, phương thức xác thực, chứng chỉ và cấu hình driver |
| Không có environment được chọn | ID được truyền khi build, ID trong XML và giá trị default |
| Không tìm thấy resource cấu hình | File trên classpath và cách đóng gói tài nguyên |
| Mapper chưa được biết đến | Cơ chế đăng ký Mapper trong Configuration hoặc XML |
| Không tìm thấy statement | Namespace, method và cấu hình SQL tương ứng |
| Lấy connection bị timeout | Pool đang dùng, thời gian giữ connection, session chưa đóng và truy vấn đang chờ |
| Ghi dữ liệu nhưng không thấy ở session khác | Commit, database/schema đang truy cập và cơ chế đọc của giao dịch |

Cần đọc nguyên nhân sâu trong chuỗi ngoại lệ. Một lỗi bên ngoài ghi “không thể mở session” có thể bắt nguồn từ driver, xác thực hoặc cấu hình nguồn dữ liệu; không nhất thiết do session API.

Nếu JDBC kết nối thành công nhưng SQL nghiệp vụ thất bại, đối chiếu thêm schema hiện tại, quyền bảng, cú pháp SQL và dữ liệu bind. Không thay hàng loạt dependency khi bằng chứng đang chỉ ra một lỗi cấu hình cụ thể.

## 12. Xác minh môi trường trước khi triển khai nghiệp vụ

Một bộ kiểm tra có ích gồm nhiều mức:

1. **Cấu hình:** thiếu giá trị bắt buộc phải bị phát hiện rõ; không vô tình trỏ sang database khác.
2. **JDBC:** lấy được connection, đọc đúng sản phẩm và metadata cần thiết.
3. **Mapper:** chạy truy vấn đại diện và ánh xạ kết quả đơn giản.
4. **Giao dịch:** một phép ghi thử thành công được commit; một đơn vị công việc bị lỗi không để lại thay đổi ngoài dự kiến.
5. **Tài nguyên:** session đóng sau khi dùng; pool không tiếp tục giữ tài nguyên sau khi ứng dụng kết thúc.
6. **Triển khai:** artifact cuối cùng có driver, thư viện và tài nguyên cấu hình cần thiết.

Muốn kiểm tra rollback, hãy dùng dữ liệu thử nghiệm riêng và đọc lại bằng một session mới sau khi session ghi đã rollback, đóng. Không dùng kết quả đọc trong cùng session làm bằng chứng duy nhất về dữ liệu đã commit, vì session có thể đọc thấy thay đổi chưa commit của chính giao dịch đó.

MyBatis cache cũng có thể ảnh hưởng cách quan sát dữ liệu trong những bài kiểm tra phức tạp. Cần biết câu đọc được thực thi từ đâu thay vì chỉ suy từ giá trị trả về.

Kiểm tra kết nối không thay thế kiểm thử `resultMap`, SQL động, batch hoặc kiểu dữ liệu nghiệp vụ. Những chức năng đó cần các tình huống riêng sau khi nền tảng khởi tạo đã ổn định.

## 13. Tự kiểm tra

1. Vì sao không tạo `HikariDataSource` mới trong từng phương thức DAO?
2. `Environment` có ID `production` có tự đổi URL JDBC sang máy chủ production không?
3. Trong ứng dụng độc lập, vì sao không chọn `MANAGED` chỉ để tránh viết commit và rollback?
4. Đóng `SqlSession` có đồng nghĩa đóng toàn bộ pool không?
5. Vì sao một Mapper lấy từ session cũ không nên được giữ để dùng sau khi session đã đóng?
6. `connectionTimeout` của pool có phải timeout thực thi mọi câu SQL không?
7. Khi kiểm tra rollback, vì sao cần đọc lại bằng session mới?

### Gợi ý trả lời

1. Pool nên được tái sử dụng theo vòng đời ứng dụng; tạo liên tục làm tăng chi phí và khó quản lý connection.
2. Không. ID chỉ chọn cấu hình; endpoint thực tế đến từ DataSource và các thuộc tính của nó.
3. `MANAGED` giao việc hoàn tất giao dịch cho môi trường bên ngoài; chương trình độc lập phải có chủ thể quản lý giao dịch thực sự.
4. Không. Session giải phóng tài nguyên của đơn vị công việc; pool có vòng đời và cách đóng riêng.
5. Mapper gắn với session đã cấp nó trong mô hình MyBatis thuần.
6. Không. Nó chủ yếu giới hạn thời gian chờ lấy connection từ pool, khác với statement timeout và timeout mạng.
7. Session mới giúp xác minh trạng thái dữ liệu ngoài giao dịch đã kết thúc và tránh dựa vào trạng thái của session ghi trước đó.

Một môi trường MyBatis độc lập hoạt động đúng cần có nguồn connection rõ ràng, cơ chế giao dịch phù hợp và quyền sở hữu tài nguyên cụ thể. Giữ pool cùng factory theo vòng đời ứng dụng, giữ session theo đơn vị công việc và kiểm tra từng lớp sẽ giúp các phần SQL, ánh xạ và tối ưu tiếp theo dễ triển khai hơn.