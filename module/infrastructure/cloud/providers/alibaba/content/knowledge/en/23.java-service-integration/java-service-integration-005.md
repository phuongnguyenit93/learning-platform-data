# Kết nối RDS hoặc PolarDB bằng JDBC và HikariCP

## 1. Bối cảnh và mục tiêu

Trong mô-đun **CLOUD_PROVIDERS_ALIBABA**, người học xây dựng và vận hành ứng dụng trên Alibaba Cloud: từ mạng VPC, ECS, phân quyền, cơ sở dữ liệu đến container, giám sát và kiểm soát chi phí. Ở chương **Tích hợp dịch vụ trong Java**, bài này tập trung vào việc cho một ứng dụng Java/Spring Boot kết nối an toàn, ổn định đến **ApsaraDB RDS** hoặc **PolarDB** qua **JDBC**, đồng thời dùng **HikariCP** để tái sử dụng kết nối.

Ví dụ xuyên suốt: một dịch vụ đơn hàng chạy trên ECS hoặc ACK trong VPC, đọc/ghi dữ liệu đơn hàng ở RDS for MySQL hoặc PolarDB for MySQL. Nếu chọn biến thể PostgreSQL, ứng dụng đổi JDBC driver và URL, nhưng vẫn dùng cùng nguyên tắc quản lý `DataSource` và pool.

Sau khi học, bạn có thể:

- Chọn đúng engine, endpoint, port, đường mạng và quyền truy cập khi kết nối RDS/PolarDB.
- Phân biệt JDBC driver, `DataSource`, kết nối vật lý, HikariCP pool và transaction.
- Cấu hình Spring Boot với MySQL hoặc PostgreSQL JDBC driver, môi trường hóa mật khẩu và xác thực TLS.
- Đọc dữ liệu bằng JDBC an toàn, đóng tài nguyên đúng cách, dùng transaction qua Spring.
- Chọn giới hạn pool và timeout có cơ sở, nhận biết các lỗi kết nối phổ biến.
- Kiểm thử lỗi mạng, failover, cạn pool, rotate credentials và giám sát hoạt động kết nối.

## 2. JDBC và HikariCP nằm ở đâu trong kiến trúc?

**JDBC** là API chuẩn trong Java cho thao tác với cơ sở dữ liệu quan hệ: mở `Connection`, chạy `PreparedStatement`, đọc `ResultSet` và quản lý transaction. **JDBC driver** chuyển lời gọi Java thành giao thức của một engine cụ thể. **HikariCP** là connection pool: tạo và giữ một số kết nối có thể tái sử dụng, giúp ứng dụng không cần handshake TCP/TLS và xác thực mới cho mọi truy vấn.

```mermaid
flowchart LR
    A["Dịch vụ Java / Spring Boot<br/>ECS hoặc ACK"] --> B["DataSource: HikariCP<br/>pool kết nối"]
    B --> C["JDBC driver<br/>MySQL hoặc PostgreSQL"]
    C --> D["VPC / endpoint nội bộ<br/>TLS + kiểm soát IP"]
    D --> E["ApsaraDB RDS<br/>hoặc PolarDB"]
    S["Secret manager / biến môi trường"] -. "DB credentials" .-> A
    O["Metrics, logs, traces"] -. "Quan sát" .-> B
```

Một `Connection` trả về bởi HikariCP thường là **kết nối được bọc**. Khi mã Java gọi `connection.close()`, HikariCP đưa nó về pool nếu vẫn hợp lệ; hành vi đó không đồng nghĩa luôn đóng socket vật lý. Pool không bảo đảm transaction đang chạy vẫn sống khi mạng hoặc primary node bị lỗi.

### RDS và PolarDB khác nhau ở khâu chọn endpoint

| Dịch vụ/engine | JDBC driver | Port tham khảo | Endpoint phù hợp |
| --- | --- | --- | --- |
| RDS for MySQL | MySQL Connector/J, `com.mysql.cj.jdbc.Driver` | 3306 (thông dụng) | Internal instance endpoint; có thể dùng proxy endpoint khi đã bật database proxy. |
| PolarDB for MySQL | MySQL Connector/J | 3306 (mặc định phổ biến) | **Cluster endpoint** được Alibaba Cloud khuyến nghị; primary/custom endpoint khi có yêu cầu định tuyến rõ ràng. |
| RDS for PostgreSQL | PostgreSQL JDBC, `org.postgresql.Driver` | 5432 cho instance mới; instance cũ có thể khác | Internal endpoint của instance hoặc endpoint tương ứng với edition/proxy. |
| PolarDB for PostgreSQL | PostgreSQL JDBC (theo biến thể engine) | Xem **port thực tế** trong console; phiên bản/kiến trúc có thể khác | Cluster/primary endpoint theo loại cluster và yêu cầu ứng dụng. |

Đừng tự ghép hostname từ ID tài nguyên hay cố định port từ bảng: **sao chép endpoint và port trong mục Database Connections/Database Connection của chính instance hoặc cluster**. Với RDS PostgreSQL và PolarDB PostgreSQL, Alibaba Cloud từng thay đổi port mặc định từ 1921 sang 5432 cho các instance/cluster mới; một số cấu hình/phiên bản dùng port riêng. Phần còn lại của bài dùng **3306 cho ví dụ MySQL** và **5432 chỉ là ví dụ PostgreSQL**.

Với PolarDB for MySQL, cluster endpoint có thể định tuyến đọc/ghi qua proxy. Điều này không tự đảm bảo mọi thao tác đọc sau ghi luôn nhìn thấy dữ liệu mới nhất nếu cấu hình phân tách đọc/ghi và độ trễ replica không phù hợp; cần nắm chính sách nhất quán và khả năng định tuyến transaction.

## 3. Chuẩn bị tài nguyên Alibaba Cloud

Trước khi viết Java, kiểm tra lần lượt:

1. **Đúng engine và database:** đã tạo RDS/PolarDB, database (ví dụ `orders`) và database account riêng cho ứng dụng; cấp quyền vừa đủ trên schema/table cần dùng. Tránh sử dụng tài khoản quản trị để chạy dịch vụ.
2. **Đúng VPC và đường đi:** ưu tiên endpoint **private/internal** từ ECS/ACK trong mạng được định tuyến đến database; triển khai cùng region/VPC khi khả thi. Nếu khác VPC, phải có peering/CEN và route, security policy tương ứng. Endpoint private không truy cập được từ máy cá nhân ngoài mạng nếu thiếu VPN/bastion/đường mạng riêng.
3. **Đúng kiểm soát truy cập:** thêm đúng IP nguồn/CIDR của ứng dụng vào whitelist của database, hoặc cơ chế gắn security group nếu edition hỗ trợ. Kiểm tra cả egress từ máy chạy ứng dụng và firewall/NACL. Không dùng `0.0.0.0/0` làm whitelist vận hành.
4. **Đúng endpoint/port:** lấy hostname nội bộ và port từ console; chỉ xin public endpoint nếu có nhu cầu hợp lệ, giới hạn IP và dùng TLS. Không giữ IP vật lý cố định do DNS có thể thay đổi sau bảo trì/failover.
5. **Đúng TLS và quyền:** bật SSL/TLS ở dịch vụ theo khả năng engine, lấy CA chain/cert phù hợp, dùng xác minh máy chủ; bảo vệ mật khẩu qua secret manager hoặc cơ chế cung cấp secrets của nền tảng. Chọn chính sách đổi mật khẩu và cập nhật kết nối của pool.

Ví dụ nhanh từ một máy ECS có quyền kiểm tra mạng, **không nhúng mật khẩu vào dòng lệnh**:

```bash
# Kiểm tra phân giải DNS (hostname lấy từ console):
getent hosts <db-private-endpoint>

# Kiểm tra TCP tới port đã cấu hình:
nc -vz <db-private-endpoint> 3306
```

Kết quả TCP thành công mới chứng minh **cổng có thể truy cập**, chưa chứng minh database account, TLS và quyền SQL hợp lệ. Có thể dùng DMS/`mysql`/`psql` với công cụ và CA thích hợp để phân biệt lỗi mạng với lỗi xác thực.

## 4. Khai báo JDBC driver

Spring Boot có thể tự cấu hình HikariCP khi ứng dụng khai báo `spring-boot-starter-jdbc` và driver tương ứng. Với Maven dùng Spring Boot parent hoặc BOM để quản lý phiên bản tương thích; ví dụ chỉ chọn **một** driver theo engine.

**Phần chung:**

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-jdbc</artifactId>
</dependency>
```

**RDS/PolarDB for MySQL:**

```xml
<dependency>
    <groupId>com.mysql</groupId>
    <artifactId>mysql-connector-j</artifactId>
    <scope>runtime</scope>
</dependency>
```

**RDS/PolarDB for PostgreSQL:**

```xml
<dependency>
    <groupId>org.postgresql</groupId>
    <artifactId>postgresql</artifactId>
    <scope>runtime</scope>
</dependency>
```

Các ví dụ trên dựa vào dependency management của Spring Boot; nếu không dùng BOM thì phải chỉ định phiên bản driver và HikariCP đã kiểm chứng tương thích với JDK và database engine. Một số biến thể đặc thù như PolarDB for PostgreSQL (Compatible with Oracle) có thể yêu cầu driver/hướng dẫn riêng, không áp dụng máy móc lựa chọn mặc định.

## 5. Tạo JDBC URL và bật xác thực TLS

JDBC URL nói cho driver biết **giao thức, endpoint, port, database** và các tùy chọn kết nối. Không đặt username, password hoặc token trong query string vì URL dễ xuất hiện ở log, trace hay màn hình chẩn đoán.

### 5.1. MySQL: RDS hoặc PolarDB

```properties
# Ví dụ minh họa: thay <host> bằng private endpoint trong console.
DB_JDBC_URL=jdbc:mysql://<host>:3306/orders?sslMode=VERIFY_IDENTITY&connectTimeout=5000&socketTimeout=30000
DB_USERNAME=orders_app
DB_PASSWORD=<secret-do-he-thong-cap>
```

- `sslMode=VERIFY_IDENTITY` yêu cầu kết nối TLS, xác minh chuỗi chứng chỉ CA và hostname. Cần **bật hỗ trợ SSL/TLS phía RDS/PolarDB**, cài CA/truststore tương thích và sử dụng endpoint khớp chứng chỉ. Nếu môi trường chưa cấu hình TLS chuẩn, lệnh phải thất bại để người vận hành sửa cấu hình; không tắt xác minh chứng chỉ chỉ để vượt qua lỗi.
- `connectTimeout=5000` là thời gian timeout tạo kết nối ở MySQL Connector/J, tính bằng **mili giây**.
- `socketTimeout=30000` giới hạn thời gian đọc qua socket sau khi kết nối, tính bằng **mili giây**; chọn theo thời gian truy vấn thực tế và SLA, tránh đặt quá ngắn với truy vấn dài.
- `sslMode=PREFERRED` có thể rơi về kết nối không mã hóa, còn `sslMode=REQUIRED` mã hóa nhưng không xác minh đầy đủ danh tính server; dùng `VERIFY_IDENTITY` khi chính sách bảo mật yêu cầu.

RDS for MySQL có hướng dẫn tải CA chain và cấu hình SSL chính thức. Với MySQL Connector/J, khi CA không có trong truststore mặc định, cấu hình truststore của JVM/driver theo tài liệu tương ứng và quản lý file/secret bằng cơ chế deploy, **không commit cert nội bộ hay mật khẩu truststore** vào repository. PolarDB cần đối chiếu tính năng SSL của phiên bản/engine đang dùng.

### 5.2. PostgreSQL: RDS hoặc PolarDB

```properties
# Chọn port từ console; 5432 chỉ là ví dụ.
DB_JDBC_URL=jdbc:postgresql://<host>:5432/orders?sslmode=verify-full&sslrootcert=/etc/db-certs/ca.pem&connectTimeout=5&socketTimeout=30
DB_USERNAME=orders_app
DB_PASSWORD=<secret-do-he-thong-cap>
```

- `sslmode=verify-full` xác minh CA **và hostname** qua PostgreSQL JDBC driver (pgJDBC); file `sslrootcert` phải tồn tại tại máy/container chạy Java và chỉ có quyền đọc cần thiết.
- `connectTimeout=5` và `socketTimeout=30` ở ví dụ PostgreSQL được tính bằng **giây**. Không sao chép số timeout của MySQL sang PostgreSQL mà không đổi đơn vị.
- Cấu hình TLS/server certificate có thể khác theo edition; sử dụng endpoint được chứng chỉ bảo vệ và CA đúng theo hướng dẫn của RDS/PolarDB.
- Trên hệ thống có path chứa khoảng trắng hoặc ký tự đặc biệt, encode tham số URL đúng chuẩn; có thể truyền thuộc tính qua `DataSource`/`Properties` của driver thay vì ghép chuỗi.

**Không nhầm `sslmode=require` với `verify-full`:** `require` chỉ yêu cầu mã hóa mà không xác thực đầy đủ hostname/CA. Với PostgreSQL JDBC, hãy ưu tiên `verify-full` trong môi trường sản xuất.

## 6. Cấu hình Spring Boot để dùng HikariCP

Trong `src/main/resources/application.yml`, khai báo cấu hình **chỉ là mẫu**, nhận dữ liệu kết nối từ môi trường chạy:

```yaml
spring:
  datasource:
    url: ${DB_JDBC_URL}
    username: ${DB_USERNAME}
    password: ${DB_PASSWORD}
    hikari:
      pool-name: orders-db-pool
      maximum-pool-size: 8
      minimum-idle: 2
      connection-timeout: 3000
      validation-timeout: 1000
      idle-timeout: 600000
      max-lifetime: 1500000
      keepalive-time: 120000
```

Spring Boot chọn HikariCP khi có trên classpath (thường được kéo vào từ `spring-boot-starter-jdbc`). Ứng dụng **không cần tự tạo thêm `HikariDataSource`** nếu chỉ có một database và auto-configuration đã đủ. JDBC driver thường được suy ra từ tiền tố `jdbc:mysql:` hoặc `jdbc:postgresql:`; có thể đặt thêm `spring.datasource.driver-class-name` nếu cần.

Giải thích từng thông số (thời gian cấu hình Hikari trong YAML ở đây đều là **mili giây**):

| Thuộc tính | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| `maximum-pool-size` | `8` | Số kết nối tối đa HikariCP giữ/mượn tại **một instance ứng dụng**. |
| `minimum-idle` | `2` | Mục tiêu số kết nối nhàn rỗi tối thiểu; nhỏ hơn max để pool có thể giảm kết nối khi tải thấp. |
| `connection-timeout` | `3000` | Thời gian **chờ mượn** một connection từ pool trước khi báo timeout; không phải timeout mở socket của JDBC driver. |
| `validation-timeout` | `1000` | Thời gian kiểm tra connection hợp lệ; phải nhỏ hơn `connection-timeout`. |
| `idle-timeout` | `600000` | Thời gian idle trước khi pool cân nhắc thu hẹp kết nối; chủ yếu có tác dụng khi min idle nhỏ hơn max. |
| `max-lifetime` | `1500000` | Tuổi thọ tối đa kết nối trong pool; chọn thấp hơn giới hạn timeout của database/proxy/network. Kết nối đang dùng không bị HikariCP cắt ngang chỉ vì chạm ngưỡng này. |
| `keepalive-time` | `120000` | Kiểm tra định kỳ kết nối **đang nhàn rỗi**; phải nhỏ hơn `max-lifetime` và đạt ngưỡng tối thiểu HikariCP yêu cầu. |

Các số trên là **giá trị khởi đầu để đo kiểm**, không phải chuẩn chung cho mọi hệ thống. Với workload ổn định, HikariCP còn khuyến nghị để mặc định `minimumIdle = maximumPoolSize` nhằm duy trì pool cố định; tùy chọn `minimum-idle: 2` trong ví dụ nhằm minh họa pool co giãn theo tải. Tránh chỉnh hàng loạt tham số nếu chưa có số liệu.

### 6.1. Phân biệt ba nhóm timeout

1. **Chờ pool:** `spring.datasource.hikari.connection-timeout`. Nếu toàn bộ connection đang bận, yêu cầu có thể timeout dù DB và mạng vẫn hoạt động.
2. **Mở TCP/TLS:** `connectTimeout` của driver (đơn vị khác nhau giữa MySQL/PostgreSQL). Nếu endpoint sai, chặn whitelist hoặc mạng không thông, lỗi có thể xảy ra ở đây.
3. **Đợi dữ liệu/truy vấn:** `socketTimeout` của driver và thời gian thực thi truy vấn/statement. HikariCP không tự giới hạn thời gian chạy mọi SQL; dùng `Statement#setQueryTimeout` hoặc transaction/query timeout ở tầng thích hợp nếu cần.

Một `socketTimeout` quá nhỏ có thể làm hỏng connection trong lúc query nặng; một `connectionTimeout` quá dài làm request HTTP bị treo khi pool cạn. Luôn đặt timeout tương thích với ngân sách thời gian của API gọi vào.

### 6.2. Khi không dùng Spring Boot

Với Java ứng dụng thuần, có thể cấu hình HikariCP trực tiếp. Tạo pool **một lần** khi khởi động và đóng lúc dừng dịch vụ, tuyệt đối không tạo pool mới cho từng request:

```java
import com.zaxxer.hikari.HikariConfig;
import com.zaxxer.hikari.HikariDataSource;
import java.sql.Connection;
import java.sql.ResultSet;
import java.sql.PreparedStatement;

public class DbSmokeTest {
    public static void main(String[] args) throws Exception {
        HikariConfig config = new HikariConfig();
        config.setJdbcUrl(System.getenv("DB_JDBC_URL"));
        config.setUsername(System.getenv("DB_USERNAME"));
        config.setPassword(System.getenv("DB_PASSWORD"));
        config.setMaximumPoolSize(8);
        config.setConnectionTimeout(3_000);

        try (HikariDataSource pool = new HikariDataSource(config);
             Connection connection = pool.getConnection();
             PreparedStatement statement =
                     connection.prepareStatement("SELECT 1");
             ResultSet rows = statement.executeQuery()) {
            if (!rows.next() || rows.getInt(1) != 1) {
                throw new IllegalStateException("Database ping failed");
            }
            System.out.println("JDBC connection OK");
        }
    }
}
```

Ví dụ yêu cầu dependency `com.zaxxer:HikariCP`, JDBC driver và logging adapter tương thích. Trong ứng dụng phục vụ lâu dài, `pool` là thành phần theo vòng đời của ứng dụng, còn mỗi request chỉ mượn/trả `Connection`.

## 7. Truy vấn JDBC đúng cách trong ứng dụng

### 7.1. Mượn và trả connection

Nếu chỉ cần kiểm tra kết nối ở tầng JDBC, có thể inject `DataSource` do Spring Boot quản lý và dùng `try-with-resources`:

```java
import org.springframework.stereotype.Component;
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

@Component
public class DatabaseProbe {
    private final DataSource dataSource;

    public DatabaseProbe(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public boolean check() throws SQLException {
        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement =
                     connection.prepareStatement("SELECT 1");
             ResultSet result = statement.executeQuery()) {
            return result.next() && result.getInt(1) == 1;
        }
    }
}
```

`try-with-resources` giải phóng `ResultSet`, `PreparedStatement` và trả `Connection` cho pool khi hoàn thành hoặc phát sinh lỗi. Hãy chạy phép kiểm tra này ở môi trường test hoặc một health indicator được bảo vệ; tránh tạo endpoint `/ping-db` công khai hay thực thi truy vấn kiểm tra trên **mọi** HTTP request.

### 7.2. Đọc dữ liệu nghiệp vụ và quản lý transaction

Trong Spring Boot, `JdbcTemplate` dùng `DataSource` chung và tích hợp với `PlatformTransactionManager`; điều này giảm lỗi quản lý transaction khi phương thức được đánh dấu `@Transactional`.

Giả định bảng `orders` có cột `id` và `status`:

```java
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;
import java.util.List;
import java.util.Optional;

@Repository
public class OrderRepository {
    private final JdbcTemplate jdbc;

    public OrderRepository(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    public Optional<String> statusById(long orderId) {
        List<String> statuses = jdbc.query(
                "SELECT status FROM orders WHERE id = ?",
                (rs, rowNum) -> rs.getString("status"),
                orderId
        );
        return statuses.stream().findFirst();
    }
}
```

Ký tự `?` được driver bind bằng tham số, giúp tránh SQL injection khi dữ liệu đến từ người dùng. Với luồng cập nhật nhiều bảng, đặt `@Transactional` ở **service layer**, sử dụng cùng `JdbcTemplate`/transaction manager; các thao tác JDBC sẽ dùng connection gắn với transaction do Spring quản lý.

**Lưu ý về transaction:** không tùy tiện gọi trực tiếp `dataSource.getConnection()` trong một phương thức `@Transactional` rồi mở transaction JDBC riêng; kết nối đó có thể không tham gia transaction Spring đang quản lý. Ưu tiên `JdbcTemplate` hoặc `DataSourceUtils` theo cách sử dụng của Spring. Không giữ connection qua các bước HTTP/gRPC chậm hoặc chờ tương tác người dùng.

## 8. Chọn kích thước pool, retry và xử lý failover

### 8.1. Pool size là tổng của mọi replica

Giả sử hệ thống có 6 pod Spring Boot, mỗi pod đặt `maximum-pool-size: 8`:

```text
Số kết nối tối đa theo cấu hình ≈ 6 pod × 8 = 48 connection
```

Nếu thêm worker background, một ứng dụng batch và phiên quản trị, tổng kết nối có thể cao hơn 48. Hãy tính cả giới hạn connection của database/cluster/proxy, số replica trong autoscaling, tỷ lệ query đang chạy và phần dự phòng cho quản trị/failover. **Không tăng maxPoolSize vô hạn** để chữa chậm truy vấn: pool quá lớn làm database tốn memory/context switching và cạnh tranh lock.

Một công thức kiểm tra sức chứa ban đầu:

```text
Σ (số instance mỗi dịch vụ × maximumPoolSize của dịch vụ)
    + kết nối từ job/BI/quản trị
    < ngưỡng kết nối thực tế database chịu được, sau khi trừ dự phòng
```

Không nhất thiết mọi slot đều được mở cùng lúc; công thức giúp nhìn thấy **giới hạn trên** trước khi tăng số replica.

### 8.2. Failover không đồng nghĩa transaction hoàn tất

Trong sự cố chuyển primary của RDS/PolarDB:

- Kết nối TCP cũ có thể bị reset, query đang chạy thất bại, transaction chưa commit có thể bị rollback hoặc **trạng thái commit không rõ** nếu lỗi xảy ra sau khi server xử lý nhưng trước khi client nhận kết quả.
- Endpoint dạng tên miền/proxy giúp định tuyến **kết nối mới** theo kiến trúc dịch vụ; driver và pool vẫn phải tạo lại connection hỏng, đồng thời tuân thủ DNS TTL và chính sách của nền tảng.
- HikariCP có thể phát hiện/bỏ kết nối lỗi khi mượn hoặc sử dụng; nó không thay ứng dụng quyết định retry một thao tác ghi.
- Retry tự động chỉ phù hợp khi thao tác **an toàn để thực hiện lại** (ví dụ một truy vấn đọc idempotent hoặc lệnh ghi có khóa idempotency/unique constraint và kiểm tra trạng thái). Không lặp vô điều kiện lệnh trừ tiền, tạo đơn hoặc ghi dữ liệu khi kết quả commit đang không chắc chắn.
- Với PolarDB cluster endpoint có read/write splitting, kiểm thử đọc sau ghi, transaction, độ trễ replica và thiết lập nhất quán trên endpoint/proxy đang dùng. Không giả định mọi `SELECT` luôn truy cập primary.

Hệ thống có thể dùng timeout hợp lý, retry có giới hạn và jitter, circuit breaker, queue để điều tiết lỗi ngắn hạn; mỗi kỹ thuật cần dựa trên ngữ nghĩa nghiệp vụ và lỗi thực tế.

## 9. Giám sát và bảo vệ kết nối

Trong ứng dụng Spring Boot có Micrometer/Actuator và cấu hình quan sát phù hợp, theo dõi các nhóm số liệu:

| Nhóm | Chỉ số/quan sát | Ý nghĩa |
| --- | --- | --- |
| Pool | `active`, `idle`, `pending`, `total` connections | Biết kết nối đang dùng, chờ và phần dư của pool. |
| Pool acquisition | thời gian chờ mượn connection, số lần timeout | Đo cạn pool/tắc nghẽn ứng dụng. |
| Database | số session, CPU, memory, slow SQL, locks, IOPS | Phân biệt nghẽn pool với nghẽn database. |
| Driver/network | số lỗi TLS, timeout, reset connection, DNS | Phát hiện lỗi phân giải tên, đường mạng hoặc failover. |
| Nghiệp vụ | độ trễ truy vấn/transaction, tỷ lệ lỗi API | Đánh giá tác động với người dùng cuối. |

Các metric Hikari thường có tên nhóm `hikaricp.connections.*` khi đã tích hợp Micrometer; tên đầy đủ phụ thuộc registry/phiên bản, cần quan sát thực tế. Nếu `pending` cao kéo dài cùng `active` gần max, kiểm tra SQL chậm, leak, transaction giữ connection quá lâu và giới hạn database trước khi tăng pool.

**Bảo mật log:** chỉ ghi loại lỗi, SQLState, mã lỗi vendor, endpoint ở mức đã kiểm soát, thời điểm, trace/correlation ID; không log `spring.datasource.password`, JDBC URL chứa secret, kết quả query nhạy cảm hay SQL với tham số thật. Thông điệp/stack trace `SQLException` cũng có thể chứa thông tin nội bộ: cấu hình phân quyền nơi thu log.

**Credentials:** quản lý tài khoản riêng, quyền tối thiểu và rotate password theo chính sách. Khi rotate, các connection đang mở có thể vẫn xác thực bằng phiên cũ; cần cập nhật nguồn secret và làm mới/tái tạo pool có kiểm soát để tránh lỗi khi pool mở thêm connection.

## 10. Chẩn đoán lỗi kết nối phổ biến

| Dấu hiệu | Nguyên nhân có thể | Kiểm tra ưu tiên |
| --- | --- | --- |
| `Connection timed out`, `Communications link failure`, `The connection attempt failed` | Endpoint/port sai, DNS, VPC route, security group, whitelist, proxy hay firewall | Xác minh endpoint private/public; DNS và TCP từ **chính host chạy app**; kiểm tra outbound và whitelist. |
| `Access denied` (MySQL) hoặc `password authentication failed` (PostgreSQL) | Tên tài khoản, mật khẩu, host restriction hoặc quyền đăng nhập | Kiểm tra account của database và secret runtime, tránh hiển thị mật khẩu trong log/terminal. |
| `SSLHandshakeException` / `certificate verify failed` | Chưa bật TLS phía server, CA sai, chứng chỉ hết hạn, hostname không khớp | Đối chiếu cert/CA và endpoint, đồng bộ thời gian; giữ xác minh CA/hostname. |
| `Connection is not available, request timed out` từ HikariCP | Pool hết connection rảnh, query/transaction lâu, connection leak | Kiểm tra `active/pending`, SQL chậm, thread dump, đường xử lý exception, pool size. |
| `Too many connections` / giới hạn session | Quá nhiều replica/pool, kết nối batch hoặc quản trị | Tính lại tổng pool theo số instance; kiểm tra max connections của database/proxy và connection không trả. |
| `Connection is closed` / broken pipe / socket reset sau bảo trì | Connection cũ không còn hợp lệ, chuyển primary, proxy/LB timeout | Điều chỉnh lifetime/keepalive, DNS/reconnect, retry idempotent có giới hạn. |
| Query ghi lỗi qua cluster endpoint nhưng query đọc vẫn chạy | Endpoint read-only, account thiếu quyền, định tuyến đọc/ghi | Kiểm tra loại endpoint và quyền ứng dụng; thử thao tác write qua endpoint có quyền ghi. |

Thứ tự chẩn đoán giảm nhiễu:

1. **Lớp mạng:** DNS → TCP → VPC/route/whitelist → port.
2. **Lớp bảo mật:** TLS handshake và chứng chỉ → account/password → quyền SQL.
3. **Lớp pool/driver:** Hikari borrow timeout → driver connect/socket timeout → phiên bản JDBC driver.
4. **Lớp truy vấn/DB:** lock, slow query, giới hạn session, disk/CPU và kế hoạch thực thi.
5. **Lớp failover:** thời điểm sự cố, kết nối cũ, retry và trạng thái transaction/idempotency.

Khi sự cố xảy ra, phân biệt lỗi **mượn connection** và lỗi **chạy SQL**. Một truy vấn chậm kéo dài có thể làm cạn pool rồi khiến request mới báo “cannot acquire connection”; tăng `connection-timeout` chỉ trì hoãn triệu chứng.

## 11. Bài thực hành

### Bài A — Kết nối thành công

1. Chuẩn bị RDS hoặc PolarDB có database `orders` và account chỉ có quyền cần thiết. Chọn MySQL hoặc PostgreSQL.
2. Đảm bảo máy ECS/ACK pod có route nội bộ và đã được cho phép trong whitelist/security group database.
3. Cài JDBC driver tương ứng; cấu hình `DB_JDBC_URL`, `DB_USERNAME`, `DB_PASSWORD` qua môi trường hoặc secret store, xác minh CA/TLS.
4. Chạy `DatabaseProbe.check()` để thực thi `SELECT 1`. Xác minh `true` và không có secret trong log.
5. Lặp với engine còn lại bằng cách thay dependency và JDBC URL; ghi nhận khác biệt về port, TLS option và đơn vị timeout.

### Bài B — Kiểm tra pool và SQL an toàn

1. Tạo bảng `orders` trong schema test và thêm dữ liệu giả; gọi `OrderRepository.statusById(id)` với giá trị ID khác nhau.
2. Xác minh truy vấn dùng parameter binding; kiểm tra connection trả pool qua chỉ số `active` trước/sau lời gọi.
3. Tạo 5–10 request đồng thời trên môi trường thử nghiệm, ghi thời gian mượn kết nối. Không dùng kịch bản gây cạn kiệt trên database sản xuất.
4. Tăng giảm `maximum-pool-size` có chủ đích, đo độ trễ ứng dụng và số session DB. Giải thích vì sao tăng pool không nhất thiết tăng throughput.

### Bài C — Thử khả năng chịu lỗi

1. Dùng môi trường thử nghiệm để chặn kết nối mạng trong thời gian ngắn hoặc cấu hình endpoint sai; phân biệt lỗi TCP với timeout từ pool.
2. Thử sai mật khẩu, thiếu whitelist và sai CA trong môi trường giả lập. Xác minh báo lỗi đủ chẩn đoán nhưng không lộ secret.
3. Thử ngắt kết nối đang nhàn rỗi, xác minh pool phục hồi bằng kết nối mới. Nếu có môi trường failover test, chỉ chạy dưới kế hoạch thử nghiệm được phép.
4. Với thao tác ghi, thiết kế khóa idempotency/unique constraint rồi mới thử retry; ghi lại trạng thái khi không chắc transaction đã commit hay chưa.

### Checklist nghiệm thu

- [ ] Dùng đúng JDBC driver và endpoint/port lấy từ console.
- [ ] Kết nối từ đường mạng nội bộ đã giới hạn quyền truy cập; không dùng whitelist mở toàn Internet.
- [ ] Credential ở nguồn secret an toàn; TLS được cấu hình và xác minh chứng chỉ/hostname.
- [ ] Có đúng một pool theo vòng đời ứng dụng (cho mỗi DataSource), không tạo pool trên từng request.
- [ ] Truy vấn có `PreparedStatement`/parameter binding, đóng tài nguyên, transaction do Spring quản lý khi thích hợp.
- [ ] Pool size được tính theo số replica và giới hạn DB; timeout driver và timeout pool không bị nhầm đơn vị.
- [ ] Ghi log/metric đủ điều tra mà không chứa mật khẩu hoặc tham số truy vấn nhạy cảm.
- [ ] Có kế hoạch reconnect/failover; chỉ retry tác vụ ghi nếu đã bảo đảm idempotency.

## 12. Câu hỏi tự kiểm tra

1. Vì sao `getConnection()` từ HikariCP nhanh hơn việc tạo JDBC connection mới cho mỗi truy vấn, và `close()` có ý nghĩa gì?
2. Một dịch vụ chạy 12 pod, mỗi pod đặt `maximum-pool-size=20` thì tổng connection lý thuyết là bao nhiêu? Có những nguồn connection nào khác cần tính?
3. Nếu TCP tới endpoint RDS thành công nhưng Spring Boot báo `Access denied`, bước điều tra tiếp theo là gì?
4. MySQL `connectTimeout=5000` khác PostgreSQL `connectTimeout=5` ở điểm nào?
5. Vì sao `sslMode=VERIFY_IDENTITY` hoặc `sslmode=verify-full` an toàn hơn chế độ chỉ mã hóa?
6. Sau khi chuyển primary, một lệnh tạo đơn báo mất kết nối đúng lúc commit. Vì sao không thể retry mù lệnh tạo đơn?
7. Khi Hikari `pending` cao, tăng `maximumPoolSize` có thể gây hệ quả gì đối với RDS/PolarDB?

## 13. Tài liệu tham khảo

Đọc thêm theo đúng engine, edition và phiên bản driver đang triển khai:

1. [Alibaba Cloud — Connect to an RDS for MySQL instance](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/use-a-client-or-cli-to-connect-to-an-apsaradb-rds-for-mysql-instance) — private endpoint, network, whitelist, tài khoản.
2. [Alibaba Cloud — Connect to PolarDB for MySQL](https://www.alibabacloud.com/help/en/polardb/polardb-for-mysql/user-guide/connect-to-polardb/) — cluster endpoint và Java JDBC.
3. [Alibaba Cloud — Connect to PolarDB for PostgreSQL](https://www.alibabacloud.com/help/en/polardb/polardb-for-postgresql/connect-to-polardb/) — endpoint, port, psql/Java.
4. [Alibaba Cloud — RDS for PostgreSQL: endpoint and port](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-postgresql/view-and-change-the-endpoints-and-port-numbers-of-an-apsaradb-rds-for-postgresql-instance) — địa chỉ nội bộ, công khai và proxy.
5. [Alibaba Cloud — RDS for MySQL over SSL](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/ssl-connect-to-the-rds-mysql-database) — CA, TLS và Connector/J.
6. [MySQL Connector/J — Connecting securely using SSL](https://dev.mysql.com/doc/connector-j/en/connector-j-reference-using-ssl.html) — `sslMode` và xác minh server.
7. [PostgreSQL JDBC — Using SSL](https://jdbc.postgresql.org/documentation/ssl/) — `verify-full`, `sslrootcert` và TLS.
8. [Spring Boot — SQL Databases](https://docs.spring.io/spring-boot/reference/data/sql.html) — `spring.datasource`, JDBC và HikariCP auto-configuration.
9. [HikariCP — Configuration](https://github.com/brettwooldridge/HikariCP#configuration-knobs-baby) — pool size, `maxLifetime`, `keepaliveTime` và timeout.
