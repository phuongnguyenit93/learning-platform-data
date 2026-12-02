# Lựa chọn MyBatis, JDBC driver và thư viện kết nối tương thích

## Mục tiêu bài học

Để dùng MyBatis, chỉ thêm một dependency vào dự án là chưa đủ. Ứng dụng còn cần JDBC driver phù hợp với hệ quản trị, một nguồn cấp connection và, nếu sử dụng Spring, lớp tích hợp tương thích với nền tảng đang chạy.

Bài thuộc chương **Thiết lập** của module **MYBATIS**. Việc chọn đúng bộ thư viện tạo nền tảng cho quá trình chủ động viết SQL, gắn tham số, ánh xạ kết quả, quản lý giao dịch và học tiếp Mapper, `SqlSession`, `resultMap`, SQL động, `TypeHandler`, cache, batch và Spring Boot.

Sau bài học, bạn có thể:

- Phân biệt MyBatis core, JDBC driver, connection pool và thư viện tích hợp Spring.
- Lập bảng tương thích dựa trên JDK chạy thực tế, framework và phiên bản máy chủ cơ sở dữ liệu.
- Chọn dependency theo hai hướng: Java thuần hoặc Spring Boot.
- Nhận biết phạm vi dependency cần có khi biên dịch và khi chạy.
- Xác minh kết nối theo từng lớp thay vì thay phiên bản thư viện theo phỏng đoán.

## 1. Mỗi thư viện giải quyết một công việc riêng

```mermaid
flowchart TD
    A[Ứng dụng Java và Mapper] --> B[MyBatis core]
    S[Tích hợp MyBatis với Spring nếu sử dụng] --> B
    B --> C[DataSource / Connection pool]
    C --> D[JDBC driver]
    D --> E[Máy chủ cơ sở dữ liệu]
```

Trong luồng JDBC, MyBatis lấy `Connection` từ nguồn dữ liệu rồi chuẩn bị và thực thi câu lệnh. Connection pool quản lý việc cấp phát và tái sử dụng connection. Driver thực hiện giao tiếp với hệ quản trị.

| Thành phần | Vai trò | Có thay thế thành phần còn lại không? |
|---|---|---|
| MyBatis core | Mapper, SQL động, ánh xạ tham số/kết quả, session và các cơ chế thực thi | Không chứa driver cho mọi hệ quản trị |
| JDBC driver | Triển khai JDBC cho một hệ quản trị hoặc họ sản phẩm được hỗ trợ | Không tự cung cấp Mapper và quy tắc ánh xạ MyBatis |
| Connection pool | Quản lý connection, giới hạn số connection và tái sử dụng tài nguyên | Không thay thế giao thức của driver |
| MyBatis–Spring | Phối hợp MyBatis với vòng đời tài nguyên và giao dịch Spring | Không phải một hệ quản trị hoặc driver |
| MyBatis Spring Boot Starter | Đóng gói tích hợp và tự cấu hình phù hợp với Spring Boot | Không tự bảo đảm tương thích với mọi major version của Boot |
| Hệ quản trị | Lưu trữ, thực thi SQL, ràng buộc và giao dịch | Không quyết định phiên bản thư viện Java cho ứng dụng |

Ở môi trường máy chủ ứng dụng, `DataSource` có thể được cung cấp sẵn qua hạ tầng thay vì do ứng dụng tự tạo. Khi đó cần hiểu ai quản lý pool và giao dịch trước khi thêm một pool khác.

## 2. Tương thích là một chuỗi điều kiện

Một bộ dependency phù hợp phải thỏa đồng thời nhiều điều kiện:

```text
JDK chạy ứng dụng
    ↕
MyBatis + thư viện phụ thuộc
    ↕
Spring / Spring Boot / lớp tích hợp nếu có
    ↕
Connection pool + JDBC driver
    ↕
Phiên bản máy chủ + TLS + xác thực + tính năng JDBC cần dùng
```

Không thể suy ra toàn bộ chuỗi chỉ từ việc “dự án biên dịch được”. Một driver có thể có mặt lúc compile nhưng không nằm trong gói chạy; hoặc chạy được trên JDK hiện tại nhưng không hỗ trợ cấu hình xác thực của máy chủ mục tiêu.

### 2.1. JDK biên dịch và JDK chạy có thể khác nhau

Cần ghi nhận ít nhất:

- JDK dùng để biên dịch.
- Mức Java mục tiêu của mã ứng dụng.
- JDK thực sự khởi chạy ứng dụng trong IDE, container hoặc máy chủ.
- Mức Java tối thiểu của từng thư viện và các dependency bắc cầu.

Ví dụ, cấu hình compiler tạo bytecode Java 17 không làm cho một thư viện vốn được biên dịch cho Java 21 chạy được trên Java 17. Compiler không tự biên dịch lại toàn bộ JAR phụ thuộc xuống phiên bản thấp hơn.

Một số phiên bản class file thường gặp:

| Phiên bản Java | Major version của class file |
|---|---|
| Java 8 | 52 |
| Java 11 | 55 |
| Java 17 | 61 |
| Java 21 | 65 |

Nếu gặp `UnsupportedClassVersionError`, hãy kiểm tra cả JDK runtime và thư viện được nêu trong lỗi. Chỉ nâng cấu hình compiler của dự án có thể không giải quyết được nguyên nhân.

### 2.2. Khả năng hỗ trợ của driver với máy chủ

Driver và server không nhất thiết có số phiên bản giống nhau. Cần đối chiếu tài liệu hỗ trợ của chính driver với:

- Sản phẩm và phiên bản máy chủ.
- JDK được hỗ trợ.
- Phương thức xác thực.
- Yêu cầu TLS, chứng chỉ và tên máy chủ.
- Các kiểu dữ liệu và tính năng JDBC sẽ sử dụng.

Hai hệ quản trị có cú pháp SQL giống nhau không đồng nghĩa dùng chung driver được. Tương tự, một dịch vụ được mô tả là tương thích giao thức cần được kiểm chứng với đúng driver và chức năng mà ứng dụng dùng.

### 2.3. Tương thích khởi động chưa đủ

Kết nối và chạy `SELECT 1` chỉ xác nhận một phần rất nhỏ. Ứng dụng MyBatis có thể cần thêm:

- Khóa sinh tự động sau `INSERT`.
- Bind giá trị `null` với kiểu JDBC thích hợp.
- Kiểu thời gian, múi giờ và độ chính xác phần thập phân.
- Batch và cách trả kết quả cập nhật.
- Commit, rollback, mức cô lập và timeout.
- Kiểu dữ liệu đặc thù cần `TypeHandler`.

Bộ thư viện cần được xác nhận với những tính năng thực sự được sử dụng, không chỉ với một kết nối mở thành công.

## 3. Bắt đầu từ thông tin nào?

Trước khi chọn số phiên bản, lập một bảng đầu vào:

| Thông tin | Ví dụ ghi nhận | Ảnh hưởng đến lựa chọn |
|---|---|---|
| Kiểu ứng dụng | Java thuần hoặc Spring Boot | Có cần starter và transaction manager tích hợp không |
| JDK runtime | Một phiên bản Java được tổ chức sử dụng | Giới hạn mức Java tối thiểu của thư viện |
| Nền tảng framework | Phiên bản Spring/Boot cụ thể nếu có | Xác định dòng MyBatis–Spring/starter tương thích |
| Hệ quản trị | PostgreSQL, MySQL hoặc sản phẩm khác | Chọn đúng driver và URL JDBC |
| Phiên bản server | Phiên bản thực tế của môi trường đích | Đối chiếu phạm vi hỗ trợ của driver |
| Hạ tầng kết nối | Pool trong ứng dụng hoặc DataSource do máy chủ cấp | Tránh tạo thêm nguồn connection không cần thiết |
| Cơ chế bảo mật | TLS, chứng chỉ, phương thức xác thực | Chọn driver và cấu hình kết nối đáp ứng yêu cầu |
| Chức năng dữ liệu | Batch, generated keys, kiểu đặc thù | Xây dựng kiểm thử tích hợp cần thiết |

Trong dự án đã có Spring Boot, phiên bản nền tảng thường là điểm xuất phát. Trong ứng dụng Java thuần, có thể bắt đầu từ JDK runtime và hệ quản trị rồi chọn MyBatis, driver, pool phù hợp.

Không nên chọn từng JAR độc lập theo tiêu chí “số phiên bản lớn nhất”, sau đó mới cố ghép chúng lại.

## 4. Lựa chọn MyBatis core

Dependency Maven của MyBatis core:

```xml
<dependency>
    <groupId>org.mybatis</groupId>
    <artifactId>mybatis</artifactId>
    <version>${mybatis.version}</version>
</dependency>
```

`${mybatis.version}` là thuộc tính Maven phải được khai báo với phiên bản đã chọn. Các placeholder phiên bản trong bài là mẫu cấu hình cần điền, không phải một dự án có thể chạy ngay khi chưa chọn phiên bản.

Khi chọn phiên bản MyBatis:

1. Kiểm tra mức Java tối thiểu và các thay đổi tương thích của bản phát hành.
2. Nếu dùng Spring, chọn trong phạm vi mà thư viện tích hợp hỗ trợ.
3. Xem những sửa lỗi có liên quan đến Mapper, SQL động, cache, batch hoặc kiểu dữ liệu của ứng dụng.
4. Cố định một phiên bản cụ thể để build có thể lặp lại.
5. Kiểm tra phiên bản thực sự được giải quyết trong dependency graph.

MyBatis không tự sinh một mô hình ORM đầy đủ để thay thế thiết kế SQL. Chọn đúng phiên bản core không làm SQL viết cho một hệ quản trị tự chuyển đổi sang mọi hệ quản trị khác.

### Không kéo hai phiên bản MyBatis vào classpath bằng cách thủ công

Thêm một JAR vào thư mục thư viện của IDE trong khi Maven quản lý một phiên bản khác khiến kết quả chạy khó tái hiện. Trong ứng dụng thông thường, cần một phiên bản MyBatis hiệu lực được xác định rõ bằng hệ thống build và cách đóng gói.

Nếu một thư viện khác kéo MyBatis bắc cầu, hãy phân tích đường phụ thuộc trước khi ghi đè hoặc loại bỏ. Việc loại bỏ chỉ để dependency tree ngắn hơn có thể làm mất thành phần mà tích hợp cần.

## 5. Chọn đúng JDBC driver

### 5.1. Tọa độ và URL phải thuộc cùng hệ quản trị

Một số ví dụ tọa độ driver và URL phổ biến:

| Hệ quản trị | Tọa độ Maven | Mẫu URL JDBC | Lớp driver thường gặp |
|---|---|---|---|
| PostgreSQL | `org.postgresql:postgresql` | `jdbc:postgresql://host:5432/app` | `org.postgresql.Driver` |
| MySQL | `com.mysql:mysql-connector-j` | `jdbc:mysql://host:3306/app` | `com.mysql.cj.jdbc.Driver` |
| MariaDB | `org.mariadb.jdbc:mariadb-java-client` | `jdbc:mariadb://host:3306/app` | `org.mariadb.jdbc.Driver` |

Bảng định danh sản phẩm và hình thức URL cơ bản, không thay thế ma trận hỗ trợ của từng phiên bản driver. Cổng và tên cơ sở dữ liệu thực tế có thể khác ví dụ.

Với Oracle, SQL Server hoặc sản phẩm khác, cần chọn đúng artifact và biến thể driver theo JDK, cách phân phối và phiên bản server đang sử dụng.

### 5.2. Tự đăng ký driver và driverClassName

Các driver hiện đại hỗ trợ cơ chế đăng ký JDBC qua service provider. Trong nhiều cấu hình, chỉ cần driver có trên runtime classpath và URL JDBC đúng; không phải luôn gọi `Class.forName(...)` bằng tay.

Một pool hoặc framework cũng có thể suy ra driver từ URL. Chỉ khai báo `driverClassName` khi cách tích hợp hoặc driver yêu cầu, hoặc khi cần làm rõ lựa chọn. Khai báo tên lớp không bù được việc thiếu JAR.

Nếu ghi `org.postgresql.Driver` nhưng gói chạy chỉ có MySQL Connector/J, ứng dụng vẫn không có một bộ kết nối hợp lệ.

### 5.3. Phạm vi dependency của driver

Nếu mã ứng dụng chỉ sử dụng `java.sql`, `javax.sql` và cấu hình bằng URL, driver thường có thể đặt ở phạm vi `runtime` trong ứng dụng tự đóng gói:

```xml
<dependency>
    <groupId>org.postgresql</groupId>
    <artifactId>postgresql</artifactId>
    <version>${postgresql.version}</version>
    <scope>runtime</scope>
</dependency>
```

Nếu mã nguồn import trực tiếp một lớp riêng của nhà cung cấp driver, dependency đó còn cần có khi compile. Nếu container cung cấp driver, phạm vi và cách đóng gói phải theo hợp đồng triển khai của container; không áp dụng máy móc mẫu runtime của ứng dụng độc lập.

Việc test có driver không bảo đảm artifact production có driver. Dependency chỉ nằm ở phạm vi `test` sẽ không đáp ứng runtime của ứng dụng thông thường.

### 5.4. URL JDBC không nên trở thành chỗ giấu mọi cấu hình

Các tùy chọn URL thường dành riêng cho driver. Không sao chép tùy chọn của MySQL sang PostgreSQL hoặc ngược lại. Một tùy chọn không được hỗ trợ có thể bị bỏ qua hoặc gây lỗi tùy triển khai.

Với TLS, cần hiểu cách driver kiểm tra chứng chỉ và tên máy chủ. Lỗi chứng chỉ nên được xử lý theo chuỗi tin cậy và cấu hình kết nối, không bằng cách mặc định tắt xác minh cho mọi môi trường.

Tên người dùng và mật khẩu nên được cấp qua cơ chế cấu hình của môi trường; tránh đưa mật khẩu vào mã nguồn hoặc log nguyên URL nếu URL chứa thông tin xác thực.

## 6. Chọn DataSource và connection pool

`DataSource` là giao diện cung cấp connection. Nó không mặc nhiên đồng nghĩa một pool: có triển khai tạo connection mới, có triển khai dùng pool và có nguồn dữ liệu do hạ tầng quản lý.

### 6.1. MyBatis có thể làm việc với nhiều nguồn connection

Trong MyBatis thuần, có thể cấu hình các nguồn dữ liệu tích hợp như `UNPOOLED`, `POOLED` hoặc dùng nguồn dữ liệu do môi trường cung cấp. Với nhu cầu vận hành riêng, ứng dụng có thể dùng một pool bên ngoài như HikariCP rồi truyền `DataSource` cho MyBatis.

Lựa chọn nên dựa trên:

- Có bao nhiêu yêu cầu đồng thời và mức sử dụng connection.
- Giới hạn connection của máy chủ cơ sở dữ liệu.
- Nhu cầu timeout, giám sát và phát hiện tài nguyên bị giữ lâu.
- Ai chịu trách nhiệm khởi tạo và đóng pool.
- Cách transaction manager lấy connection.

Pool lớn hơn không mặc nhiên làm hệ thống nhanh hơn. Nếu mọi instance cùng tăng pool, tổng connection có thể vượt khả năng máy chủ.

### 6.2. Chọn phiên bản pool theo JDK và nền tảng

Artifact HikariCP thường dùng:

```xml
<dependency>
    <groupId>com.zaxxer</groupId>
    <artifactId>HikariCP</artifactId>
    <version>${hikaricp.version}</version>
</dependency>
```

Không suy ra mọi dòng HikariCP đều có cùng mức Java tối thiểu. Cần đối chiếu dòng phát hành với JDK runtime của dự án. Khi dùng Spring Boot, ưu tiên phiên bản được nền tảng quản lý nếu nó đáp ứng yêu cầu.

### 6.3. Tránh hai pool lồng nhau

Nếu đã tạo `HikariDataSource`, truyền chính đối tượng đó cho MyBatis. Không bọc nó bằng một pool khác hoặc đồng thời để hai phần cấu hình tự tạo hai nguồn dữ liệu cho cùng một mục đích.

Tương tự, nếu Spring Boot đã tạo `DataSource`, một file cấu hình MyBatis có phần environment tự tạo nguồn dữ liệu khác có thể khiến các thao tác đi qua những connection không như dự kiến.

Hệ quả có thể là tăng số connection, khác schema hoặc các Mapper không tham gia giao dịch mà ứng dụng đang quản lý.

## 7. Hai cách ghép dependency phổ biến

### 7.1. Hướng A: Java thuần

Với ứng dụng Java thuần, bộ tối thiểu theo lựa chọn dùng HikariCP gồm MyBatis core, pool và một driver:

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

Đây là phần dependency trong POM, chưa bao gồm toàn bộ cấu hình build, logging hoặc đóng gói. Ba thuộc tính phiên bản phải được điền từ bộ lựa chọn đã kiểm tra tương thích.

Ở hướng này, ứng dụng sở hữu việc tạo `DataSource`, tạo `SqlSessionFactory`, mở/đóng session và điều phối giao dịch. Không cần thêm Spring chỉ để sử dụng MyBatis core.

### 7.2. Hướng B: Spring Boot

Với ứng dụng đã dùng Spring Boot, thường chọn starter MyBatis tương thích với dòng Boot đang chạy:

```xml
<dependency>
    <groupId>org.mybatis.spring.boot</groupId>
    <artifactId>mybatis-spring-boot-starter</artifactId>
    <version>${mybatis-spring-boot.version}</version>
</dependency>

<dependency>
    <groupId>org.postgresql</groupId>
    <artifactId>postgresql</artifactId>
    <scope>runtime</scope>
</dependency>
```

Ví dụ giả định dự án đã sử dụng parent hoặc BOM Spring Boot quản lý phiên bản driver PostgreSQL. Nếu chưa có quản lý phiên bản đó, phải khai báo phiên bản driver một cách rõ ràng. Không thể bỏ version ở mọi dependency chỉ vì dự án có tên Spring Boot.

Phiên bản MyBatis starter phải được chọn theo phạm vi hỗ trợ của starter. Không mặc định BOM Boot quản lý phiên bản của mọi starter bên thứ ba.

Starter đưa vào lớp tích hợp và các dependency cần thiết theo phiên bản của nó. Trước khi thêm trực tiếp MyBatis core, MyBatis–Spring, Spring JDBC hoặc HikariCP với một version khác, cần xem dependency graph hiệu lực. Ghi đè riêng lẻ có thể phá bộ thư viện mà starter và nền tảng dự kiến phối hợp.

### 7.3. Đừng chỉ so tên artifact

Tương thích Spring còn phụ thuộc API, mức Java tối thiểu và các thay đổi giữa những dòng framework. Một starter có thể được tải xuống bình thường nhưng vẫn không khởi động được với major version Boot khác.

Cần đối chiếu ma trận hỗ trợ của MyBatis Spring Boot Starter, MyBatis–Spring và tài liệu phát hành của Spring Boot, thay vì giả định các số major phải trùng nhau.

Việc chuyển nhiều API Java EE sang Jakarta trong một số nền tảng không có nghĩa đổi `javax.sql.DataSource` thành `jakarta.sql.DataSource`. `java.sql` và `javax.sql` vẫn là các API JDBC thuộc Java SE.

## 8. Mẫu cấu hình kết nối trong Spring Boot

Ví dụ thuộc tính cho PostgreSQL:

```properties
spring.datasource.url=${DB_URL}
spring.datasource.username=${DB_USERNAME}
spring.datasource.password=${DB_PASSWORD}
```

Môi trường có thể cấp:

```text
DB_URL=jdbc:postgresql://localhost:5432/mybatis_lab
DB_USERNAME=mybatis_app
DB_PASSWORD=<giá trị được cấp bởi môi trường>
```

Các giá trị trên chỉ mô tả hình thức cấu hình. Cơ sở dữ liệu, tài khoản và quyền truy cập phải được tạo phù hợp trong môi trường thử nghiệm; không coi tên tài khoản ví dụ là tài khoản đã tồn tại.

Nếu Boot chọn HikariCP làm pool, các thuộc tính riêng của Hikari phải nằm trong namespace cấu hình đúng của tích hợp. Nếu sử dụng pool khác hoặc `DataSource` do ứng dụng tự khai báo, cơ chế áp dụng thuộc tính có thể khác.

Không cấu hình mật khẩu vào Mapper XML. Mapper mô tả thao tác SQL và ánh xạ, còn cấu hình kết nối thuộc nguồn dữ liệu và môi trường triển khai.

## 9. Ví dụ kiểm tra bộ thư viện trong Java thuần

Ví dụ dưới đây chọn PostgreSQL, HikariCP và MyBatis core. Nó kiểm tra lần lượt kết nối JDBC, rồi một Mapper tối giản. Tất cả dependency phải được chọn tương thích và có trên classpath trước khi chạy ví dụ.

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

public class MyBatisConnectionCheck {
    public interface ProbeMapper {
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

    public static void main(String[] args) throws Exception {
        HikariConfig poolConfig = new HikariConfig();
        poolConfig.setJdbcUrl(requiredEnv("DB_URL"));
        poolConfig.setUsername(requiredEnv("DB_USERNAME"));
        poolConfig.setPassword(requiredEnv("DB_PASSWORD"));
        poolConfig.setMaximumPoolSize(2);

        try (HikariDataSource dataSource = new HikariDataSource(poolConfig)) {
            try (Connection connection = dataSource.getConnection()) {
                DatabaseMetaData metadata = connection.getMetaData();
                System.out.println("DB product: "
                    + metadata.getDatabaseProductName());
                System.out.println("DB version: "
                    + metadata.getDatabaseProductVersion());
                System.out.println("Driver: " + metadata.getDriverName());
                System.out.println("Driver version: "
                    + metadata.getDriverVersion());
            }

            Environment environment = new Environment(
                "connection-check",
                new JdbcTransactionFactory(),
                dataSource
            );
            Configuration configuration = new Configuration(environment);
            configuration.addMapper(ProbeMapper.class);

            SqlSessionFactory factory = new SqlSessionFactoryBuilder()
                .build(configuration);

            try (SqlSession session = factory.openSession()) {
                Integer result = session.getMapper(ProbeMapper.class).ping();
                if (!Objects.equals(result, 1)) {
                    throw new IllegalStateException("Kết quả kiểm tra không đúng");
                }
                System.out.println("MyBatis Mapper: PASS");
            }
        }
    }
}
```

`SELECT 1` ở đây phù hợp với lựa chọn PostgreSQL của ví dụ. Khi chuyển hệ quản trị, cần dùng câu kiểm tra được hệ quản trị đó hỗ trợ.

### Cách đọc kết quả

1. Nếu tạo pool hoặc lấy connection thất bại, chưa cần phân tích `resultMap`; hãy kiểm tra driver, URL, mạng, TLS và tài khoản trước.
2. Nếu JDBC kết nối được nhưng Mapper thất bại, kiểm tra cấu hình MyBatis, đăng ký Mapper, statement và xung đột thư viện.
3. Nếu Mapper trả `1`, đã xác nhận một luồng truy vấn cơ bản đi qua bộ thư viện.
4. Sau đó mới kiểm tra các câu SQL và ánh xạ thuộc nghiệp vụ thật.

Ví dụ đóng connection sau bước kiểm tra JDBC, đóng session sau truy vấn và đóng pool cuối chương trình. Trong ứng dụng máy chủ, pool thường tồn tại theo vòng đời ứng dụng; không tạo một pool mới cho mỗi request hoặc mỗi lần gọi Mapper.

Chương trình chỉ đọc dữ liệu, không minh họa commit cho thao tác ghi. Muốn xác nhận giao dịch, cần một phép thử ghi/rollback riêng trên dữ liệu thử nghiệm.

## 10. Kiểm tra dependency thực tế, không chỉ file khai báo

Một POM có thể trông đúng nhưng dependency bắc cầu, dependency management hoặc profile làm thay đổi phiên bản hiệu lực.

Trong dự án Maven, các lệnh sau là công cụ để người học kiểm tra cấu hình của mình:

```text
mvn dependency:tree
mvn help:effective-pom
```

Khi đọc kết quả, chú ý:

- Phiên bản MyBatis core thực sự được chọn.
- Phiên bản MyBatis–Spring và starter nếu có.
- Driver nào có trên runtime classpath.
- Pool nào được đưa vào và pool nào thực sự được tạo.
- Dependency bị thay thế do quy tắc giải quyết xung đột.
- Những version override trong parent, BOM hoặc profile.

Không xử lý mọi xung đột bằng `exclusion`. Trước tiên cần biết thư viện bị loại bỏ có còn được thành phần khác yêu cầu hay không. Nếu bắt buộc override, phải xác nhận bộ kết quả sau override bằng kiểm thử phù hợp.

### Artifact triển khai cũng cần được kiểm tra

Chạy được trong IDE chưa chứng minh file JAR, WAR hoặc container image chứa đủ thư viện. Cần kiểm tra hình thức đóng gói và cách khởi chạy thực tế.

Các trường hợp thường gặp gồm driver chỉ có trong test, dependency được đánh dấu `provided` nhưng hạ tầng không cung cấp, hoặc cấu hình đóng gói bỏ sót JAR phụ thuộc.

## 11. Chẩn đoán lỗi theo đúng lớp

| Lỗi hoặc hiện tượng | Khả năng cần kiểm tra | Hướng xử lý đầu tiên |
|---|---|---|
| `UnsupportedClassVersionError` | Thư viện yêu cầu Java cao hơn runtime | Đối chiếu JDK chạy và baseline của dependency |
| `ClassNotFoundException` với tên driver | Thiếu driver, sai tên lớp hoặc sai phạm vi dependency | Kiểm tra runtime classpath và tọa độ artifact |
| `No suitable driver` | Driver không có, không được nạp hoặc không nhận URL | Đối chiếu driver với tiền tố URL JDBC |
| `NoSuchMethodError` | API giữa các JAR không khớp phiên bản | Xem dependency tree và các override |
| `AbstractMethodError` | Thành phần triển khai không khớp API đang dùng | Kiểm tra bộ phiên bản và nguồn JAR thực tế |
| Connection refused hoặc timeout kết nối | Sai host/cổng, server chưa sẵn sàng, mạng hoặc chính sách truy cập | Xác minh endpoint và đường kết nối |
| Lỗi xác thực | Sai thông tin đăng nhập hoặc phương thức xác thực không phù hợp | Kiểm tra tài khoản, server và hỗ trợ driver |
| Lỗi chứng chỉ TLS | Chuỗi tin cậy, tên máy chủ hoặc chế độ TLS không phù hợp | Kiểm tra chứng chỉ và cấu hình driver |
| Hết thời gian chờ lấy connection | Pool cạn, giao dịch giữ connection lâu hoặc server chậm | Xem số connection đang dùng, thời gian giữ và truy vấn chờ |
| JDBC hoạt động nhưng MyBatis báo binding lỗi | Mapper, namespace, tham số hoặc statement sai | Kiểm tra cấu hình MyBatis thay vì thay driver ngẫu nhiên |

Thông báo cụ thể phụ thuộc driver và framework. Cần đọc chuỗi nguyên nhân của ngoại lệ; lớp bọc ngoài có thể chỉ báo rằng không lấy được connection, trong khi nguyên nhân sâu hơn là xác thực hoặc TLS.

Một lỗi timeout không đủ để kết luận pool quá nhỏ. Tăng pool trước khi xác định nguyên nhân có thể làm tăng tải lên cơ sở dữ liệu đang bị nghẽn.

## 12. Quy trình chọn và xác nhận bộ thư viện

### Bước 1: cố định các ràng buộc môi trường

Ghi JDK runtime, loại ứng dụng, nền tảng Spring nếu có, hệ quản trị và phiên bản server. Xác định môi trường cung cấp `DataSource` hay ứng dụng tự tạo.

### Bước 2: chọn một đường tích hợp

- Java thuần: MyBatis core, driver và nguồn dữ liệu phù hợp.
- Spring Boot: starter tương thích, driver và cơ chế DataSource do cấu hình Boot quản lý.
- Hạ tầng quản lý sẵn: dùng đúng hợp đồng DataSource và giao dịch của hạ tầng.

### Bước 3: đối chiếu ma trận hỗ trợ

Kiểm tra yêu cầu JDK và phạm vi hỗ trợ của MyBatis, driver, pool và lớp tích hợp. Với driver, kiểm tra thêm server, TLS và xác thực.

Các thông tin này cần được xác nhận từ tài liệu chính thức của phiên bản định sử dụng. Không lấy bài hướng dẫn cũ làm bằng chứng duy nhất cho tính tương thích của một bộ phiên bản khác.

### Bước 4: cố định và giải quyết dependency

Điền version hoặc sử dụng dependency management đã xác định. Kiểm tra phiên bản hiệu lực và phạm vi compile/runtime, bao gồm những dependency bắc cầu.

### Bước 5: xác minh từ kết nối tới Mapper

Lấy connection, đọc metadata ở môi trường thử nghiệm, chạy Mapper đơn giản, sau đó chạy các truy vấn nghiệp vụ đại diện. Ghi nhận đúng phiên bản đã thử.

### Bước 6: kiểm tra những tính năng quan trọng

| Tính năng cần dùng | Điều nên xác nhận |
|---|---|
| Khóa sinh tự động | ID được trả về đúng kiểu và gán đúng thuộc tính |
| Trường nullable | Giá trị null được bind/đọc đúng, không bị hiểu thành giá trị mặc định sai |
| Kiểu thời gian | Múi giờ, độ chính xác và ý nghĩa thời điểm đúng với hợp đồng |
| Giao dịch | Nhiều thay đổi cùng commit hoặc cùng rollback theo thiết kế |
| Batch | Kết quả cập nhật, lỗi từng giai đoạn và hành vi driver phù hợp |
| Kiểu đặc thù | `TypeHandler` chuyển đổi đúng và không mất dữ liệu |
| Đóng gói | Runtime thực tế có đủ driver, pool và cấu hình |

### Bước 7: lưu bộ phiên bản đã xác nhận

Có thể dùng bảng ghi nhận:

| Thành phần | Phiên bản đã chọn | Căn cứ tương thích | Bằng chứng xác nhận |
|---|---|---|---|
| JDK runtime | Điền phiên bản | Nền tảng triển khai | Kiểm tra tiến trình chạy |
| Spring Boot nếu có | Điền phiên bản | Ràng buộc nền tảng | Khởi động và kiểm tra tích hợp |
| MyBatis/starter | Điền phiên bản | Tài liệu hỗ trợ của dòng phát hành | Mapper và giao dịch |
| JDBC driver | Điền phiên bản | JDK, server, TLS và xác thực | Metadata và các thao tác JDBC |
| Connection pool | Điền phiên bản | JDK và nền tảng quản lý | Cấp/thu hồi connection |
| Máy chủ cơ sở dữ liệu | Điền phiên bản | Môi trường đích | Truy vấn và kiểm thử nghiệp vụ |

Bảng này giúp lần nâng cấp tiếp theo có điểm so sánh. Nó cũng tách rõ “đã chọn” với “đã được kiểm tra trong môi trường của ứng dụng”.

## 13. Những lựa chọn dễ gây lỗi

**Thêm nhiều driver để thử vận may.** Nếu ứng dụng chỉ dùng một hệ quản trị, hãy chọn driver tương ứng. Nếu thực sự dùng nhiều nguồn dữ liệu, cấu hình rõ URL và DataSource cho từng nguồn.

**Đổi MyBatis core riêng trong dự án starter.** Một bản core mới có thể làm thay đổi bộ dependency đã được tích hợp kiểm tra. Cần kiểm tra phạm vi hỗ trợ và chạy kiểm thử trước khi giữ override.

**Dùng lại pool dành cho JDK khác.** Tên artifact giống nhau không chứng minh mọi phiên bản chạy được trên cùng JDK.

**Giả định JDBC làm SQL trở nên độc lập hệ quản trị.** JDBC chuẩn hóa giao diện Java; câu SQL, generated keys và kiểu dữ liệu vẫn có khác biệt.

**Tự tạo session ngoài cơ chế Spring đang quản lý.** Có thể làm thao tác đi qua tài nguyên hoặc giao dịch khác với phần còn lại của ứng dụng. Cần xác định một cơ chế sở hữu session và giao dịch rõ ràng.

**Coi log cảnh báo thiếu binding logging là lỗi driver.** Cấu hình logging là một phần khác của runtime. Hãy đọc nguyên nhân lỗi kết nối hoặc lỗi classpath cụ thể thay vì gộp mọi thông báo khởi động thành một vấn đề.

**Nâng mọi thư viện cùng lúc rồi kiểm tra bằng một truy vấn.** Khi phải nâng nhiều thành phần, cần lưu bộ phiên bản trước/sau và kiểm tra những chức năng nhạy cảm với thay đổi, đặc biệt giao dịch và kiểu dữ liệu.

## 14. Tự kiểm tra

1. Vì sao chỉ có `org.mybatis:mybatis` chưa đủ để kết nối PostgreSQL?
2. Một ứng dụng chạy bằng Java 17 có thể dùng thư viện được biên dịch riêng cho Java 21 chỉ nhờ đặt compiler release bằng 17 không?
3. Driver đặt ở scope `test` có đủ cho artifact production thông thường không?
4. Vì sao không nên tự thêm một HikariCP version khác vào mọi dự án Spring Boot?
5. Kết nối JDBC thành công nhưng Mapper báo không tìm thấy statement thì nên kiểm tra lớp nào trước?
6. Chạy `SELECT 1` thành công đã chứng minh generated keys và rollback đúng chưa?
7. Vì sao `javax.sql.DataSource` vẫn là tên hợp lệ trong ứng dụng dùng các nền tảng Jakarta?

### Gợi ý trả lời

1. MyBatis cần một nguồn connection và driver hiểu giao thức PostgreSQL. Core không chứa sẵn mọi driver.
2. Không. Mức bytecode của dependency không bị hạ xuống bởi cấu hình compiler của mã ứng dụng.
3. Không. Driver cần có ở runtime hoặc được hạ tầng cung cấp đúng theo hợp đồng triển khai.
4. Nền tảng có thể đang quản lý một bộ dependency tương thích; override cần lý do và bằng chứng kiểm thử.
5. Kiểm tra đăng ký Mapper, namespace, statement id và tài nguyên cấu hình MyBatis trước.
6. Chưa. Cần kiểm thử tích hợp riêng cho thao tác ghi, lấy khóa và ranh giới giao dịch.
7. Vì `javax.sql` là API JDBC thuộc Java SE; không phải mọi package có tiền tố `javax` đều chuyển sang `jakarta`.

Một bộ thư viện được lựa chọn có căn cứ phải phù hợp với JDK runtime, framework, driver, nguồn connection và máy chủ đích. Sau khi đã cố định bộ đó và xác minh các thao tác đại diện, việc học Mapper, SQL động, ánh xạ và tối ưu truy vấn mới có một nền tảng ổn định để dựa vào.