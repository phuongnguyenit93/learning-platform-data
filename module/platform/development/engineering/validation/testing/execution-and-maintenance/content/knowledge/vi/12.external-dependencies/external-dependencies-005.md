# Khởi chạy dependency bằng Testcontainers và kiểm tra readiness

Một integration test thường cần database, cache, message broker, search engine hoặc một dịch vụ HTTP phụ trợ. Nếu test dùng một dịch vụ đang chạy sẵn trên máy hoặc một môi trường dùng chung, kết quả có thể phụ thuộc vào dữ liệu tồn dư, phiên bản dịch vụ và trạng thái của người khác. Testcontainers giúp tạo các dependency thật trong container cho thời gian kiểm thử, cấu hình chúng theo từng test suite và thu hồi sau khi chạy.

Khởi chạy container mới chỉ là bước đầu. Một container ở trạng thái `running` chưa chắc dịch vụ đã sẵn sàng nhận truy vấn. Database có thể đang recovery, broker chưa tạo topic hoặc ứng dụng chưa hoàn tất migration. Vì vậy, bài học này tập trung vào hai việc liên quan chặt chẽ: **quản lý vòng đời dependency bằng Testcontainers và xác minh readiness theo đúng hành vi mà test cần**.

## 1. Testcontainers giải quyết vấn đề gì?

Testcontainers là thư viện hỗ trợ kiểm thử bằng cách khởi chạy dependency trong container thông qua Docker-compatible container runtime. Test có thể khai báo image, cổng, biến môi trường, volume, network và điều kiện chờ; sau đó đọc host/port được ánh xạ để kết nối đến dịch vụ.

Thay vì yêu cầu mọi lập trình viên cài cùng một phiên bản PostgreSQL hoặc Redis trên máy, test có thể yêu cầu một image cụ thể và tự tạo môi trường cần thiết. Cách này giúp:

- Kiểm tra với dependency thật thay vì chỉ dựa vào mock.
- Pin phiên bản image và cấu hình để giảm khác biệt giữa local và CI.
- Tạo môi trường tạm thời, cô lập dữ liệu giữa các lần chạy.
- Kiểm tra tích hợp ở ranh giới giao thức thực tế.
- Thu thập log container khi startup hoặc test thất bại.
- Tự động dọn tài nguyên khi test kết thúc bình thường.

Testcontainers không thay thế mọi loại test. Unit test thường vẫn nên dùng fake hoặc mock khi mục tiêu là kiểm tra logic độc lập. Testcontainers phù hợp khi cần xác minh tương tác thật với database, broker, cache hoặc service có giao thức cụ thể.

## 2. Các thành phần và vòng đời cơ bản

Một test dùng Testcontainers thường có các thành phần:

| Thành phần | Vai trò |
|---|---|
| Container image | Định nghĩa phần mềm và filesystem sẽ chạy, ví dụ PostgreSQL hoặc Redis |
| Container | Một instance được tạo từ image với cấu hình cụ thể |
| Exposed port | Cổng trong container được ánh xạ ra host để test JVM kết nối |
| Network | Mạng riêng cho các container giao tiếp với nhau bằng alias |
| Wait strategy | Điều kiện để xác định dịch vụ đã sẵn sàng theo góc nhìn của test |
| Container lifecycle | Thời điểm tạo, khởi chạy, tái sử dụng và dừng container |
| Test fixture | Cung cấp endpoint, credentials và cấu hình cho ứng dụng/test |

Vòng đời điển hình:

```mermaid
flowchart TD
    A[Test bắt đầu] --> B[Resolve image và cấu hình]
    B --> C[Tạo container]
    C --> D[Khởi chạy container]
    D --> E[Chờ readiness condition]
    E --> F{Dependency sẵn sàng?}
    F -- Không --> G[Timeout, thu thập log và báo setup failure]
    F -- Có --> H[Cấu hình ứng dụng/test]
    H --> I[Chạy integration test]
    I --> J[Thu thập report và bằng chứng]
    J --> K[Đóng container và network]
```

Nếu startup hoặc readiness thất bại, test chưa có điều kiện hợp lệ để đánh giá hành vi nghiệp vụ. Báo cáo cần phân biệt lỗi chuẩn bị môi trường với assertion thất bại sau khi dependency đã sẵn sàng.

## 3. Khai báo dependency Testcontainers

Với Java và JUnit Jupiter, thường cần module tích hợp JUnit cùng module tương ứng với dependency cần chạy. Dùng BOM để đồng bộ phiên bản các module Testcontainers.

### 3.1. Maven

Ví dụ trong `pom.xml`:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.testcontainers</groupId>
            <artifactId>testcontainers-bom</artifactId>
            <version>${testcontainers.version}</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>

<dependencies>
    <dependency>
        <groupId>org.testcontainers</groupId>
        <artifactId>junit-jupiter</artifactId>
        <scope>test</scope>
    </dependency>
    <dependency>
        <groupId>org.testcontainers</groupId>
        <artifactId>postgresql</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
```

Khai báo property `testcontainers.version` theo phiên bản đã được dự án phê duyệt. Nếu test dùng Redis, Kafka hoặc module khác, thêm module tương ứng theo tài liệu của phiên bản đang pin. Không trộn các module Testcontainers ở nhiều version khác nhau.

### 3.2. Gradle

Ví dụ trong `build.gradle`:

```groovy
dependencies {
    testImplementation platform("org.testcontainers:testcontainers-bom:${testcontainersVersion}")
    testImplementation "org.testcontainers:junit-jupiter"
    testImplementation "org.testcontainers:postgresql"
}
```

Với Kotlin DSL, dùng `testImplementation(platform("..."))` và khai báo dependency theo cú pháp Kotlin. Phiên bản BOM nên được quản lý trong version catalog hoặc một property chung để local và CI sử dụng cùng cấu hình.

### 3.3. Điều kiện runtime

Testcontainers cần truy cập được Docker API hoặc một container runtime tương thích mà phiên bản thư viện hỗ trợ. Trên máy phát triển, Docker Desktop hoặc Docker Engine thường cung cấp môi trường này. Trong CI, runner phải có quyền truy cập daemon/socket hoặc cấu hình remote Docker phù hợp.

Nếu không có runtime, Testcontainers không thể tạo dependency. Pipeline cần báo lỗi setup rõ ràng và ghi môi trường thực thi; không biến lỗi không kết nối được Docker thành lỗi chức năng của ứng dụng.

## 4. Khởi chạy PostgreSQL bằng JUnit Jupiter

Module PostgreSQL cung cấp `PostgreSQLContainer`, giúp cấu hình database mà không phải tự quản lý cổng cố định. Testcontainers sẽ ánh xạ cổng container ra một cổng host khả dụng; test cần đọc JDBC URL từ container thay vì giả định database luôn ở `localhost:5432`.

Ví dụ với Spring Test:

```java
import org.junit.jupiter.api.Test;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

@Testcontainers
class UserRepositoryIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>(DockerImageName.parse("postgres:16-alpine"))
            .withDatabaseName("app_test")
            .withUsername("test_user")
            .withPassword("test_password");

    @DynamicPropertySource
    static void databaseProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Test
    void savesAndReadsUser() {
        // Thực hiện kiểm tra repository qua ứng dụng đã được cấu hình.
    }
}
```

Ví dụ giả định dự án đã có Spring Test và cấu hình datasource theo các property trên. `@Testcontainers` kích hoạt extension của JUnit Jupiter; `@Container` đánh dấu container được extension quản lý. Container `static` được khởi chạy một lần cho lớp test và dừng sau khi lớp hoàn tất. JDBC URL, username và password được lấy trực tiếp từ instance đang chạy.

Không ghi cứng `jdbc:postgresql://localhost:5432/...` vì cổng host thường được ánh xạ động. Cũng không nên dùng image tag `latest`; hãy pin một phiên bản cụ thể và cân nhắc digest khi cần tái lập chặt chẽ hơn.

### 4.1. Static container và instance container

Với JUnit Jupiter extension:

- Trường `static @Container` có vòng đời theo lớp test: khởi chạy một lần trước các test trong lớp và dừng sau khi lớp hoàn tất.
- Trường instance `@Container` có vòng đời theo từng test method: container được tạo và dừng cho mỗi test.

Static container giảm thời gian startup khi nhiều test trong lớp dùng chung một dependency. Đổi lại, dữ liệu và trạng thái bên trong container có thể tồn tại giữa các test. Test vẫn phải reset dữ liệu, dùng schema riêng hoặc tạo fixture riêng để tránh phụ thuộc thứ tự.

Instance container tăng mức cô lập nhưng tốn thời gian khởi chạy và seed lặp lại. Chọn scope dựa trên rủi ro trạng thái, chi phí startup và nhu cầu chạy song song.

Nếu bật parallel execution, không giả định container dùng chung đồng nghĩa với dữ liệu an toàn. Kiểm tra khả năng tương thích của phiên bản JUnit/Testcontainers và cách extension quản lý lifecycle trong cấu hình dự án; đồng thời cô lập schema, key, queue và tài nguyên mutable theo test hoặc worker. Khi cần concurrency cao, cân nhắc quản lý container bằng fixture/extension riêng có ownership rõ ràng.

### 4.2. Dùng container trực tiếp không qua Spring

Nếu test không dùng Spring, có thể đọc endpoint từ container và tạo kết nối trực tiếp:

```java
import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.ResultSet;
import java.sql.Statement;

import org.junit.jupiter.api.Test;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

import static org.junit.jupiter.api.Assertions.assertTrue;

@Testcontainers
class DatabaseConnectionIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>(DockerImageName.parse("postgres:16-alpine"));

    @Test
    void acceptsSqlConnection() throws Exception {
        try (Connection connection = DriverManager.getConnection(
                postgres.getJdbcUrl(),
                postgres.getUsername(),
                postgres.getPassword());
             Statement statement = connection.createStatement();
             ResultSet result = statement.executeQuery("SELECT 1")) {

            assertTrue(result.next());
        }
    }
}
```

Đây là ví dụ kiểm tra kết nối và thực thi query cơ bản. Test nghiệp vụ thực tế nên áp dụng migration, seed dữ liệu cần thiết và kiểm tra hành vi repository/service thông qua ranh giới mà sản phẩm sử dụng.

## 5. Khởi chạy container bằng API lập trình

Không phải lúc nào cũng cần annotation JUnit. Có thể quản lý container bằng `start()` và `stop()` khi cần tạo tài nguyên theo dữ liệu runtime, tích hợp với fixture tùy chỉnh hoặc điều khiển nhiều container trong cùng một scope.

Ví dụ với Redis:

```java
import java.time.Duration;

import org.testcontainers.containers.GenericContainer;
import org.testcontainers.utility.DockerImageName;
import org.testcontainers.containers.wait.strategy.Wait;

class RedisFixtureExample {

    void runWithRedis() {
        try (GenericContainer<?> redis =
                new GenericContainer<>(DockerImageName.parse("redis:7.4-alpine"))
                    .withExposedPorts(6379)
                    .waitingFor(Wait.forListeningPort()
                        .withStartupTimeout(Duration.ofSeconds(45)))) {

            redis.start();

            String host = redis.getHost();
            Integer port = redis.getMappedPort(6379);
            // Cấu hình Redis client bằng host và port đã ánh xạ.
        }
    }
}
```

`withExposedPorts(6379)` yêu cầu ánh xạ cổng nội bộ ra host. `getHost()` và `getMappedPort(6379)` trả về địa chỉ mà tiến trình test có thể dùng. `try-with-resources` đảm bảo container được đóng khi thoát khỏi block, kể cả khi assertion hoặc thao tác bên trong phát sinh exception.

Nếu dùng API lập trình trong JUnit, có thể đặt việc tạo và đóng container trong fixture hoặc extension riêng. Tránh vừa để JUnit extension quản lý cùng một container vừa gọi `stop()` thủ công ở teardown, vì hai cơ chế cùng sở hữu một vòng đời có thể gây lỗi khó hiểu.

## 6. Phân biệt trạng thái running và readiness

Một container có thể ở trạng thái `running` nhưng dịch vụ bên trong chưa sẵn sàng. Quá trình startup có nhiều mức:

1. **Container started:** runtime đã tạo và khởi chạy container.
2. **Process started:** tiến trình chính bên trong container đã chạy.
3. **Port listening:** cổng mạng đã nhận kết nối TCP.
4. **Protocol ready:** dịch vụ phản hồi đúng giao thức, ví dụ database chấp nhận kết nối và query.
5. **Application ready:** dịch vụ đã nạp cấu hình, migration, topic, index hoặc phụ thuộc cần thiết để xử lý yêu cầu.

Test cần chờ đến mức phù hợp với thao tác đầu tiên mà nó sẽ thực hiện. Chỉ chờ container `running` hoặc port mở có thể chưa đủ.

Ví dụ, PostgreSQL mở cổng nhưng đang khởi tạo dữ liệu. Một message broker có thể nhận TCP nhưng chưa tạo topic hoặc chưa bầu xong leader. Một HTTP service có thể trả `200` cho liveness endpoint trong khi readiness endpoint vẫn báo `503` vì chưa kết nối database.

## 7. Sử dụng Wait Strategy

Testcontainers cung cấp các wait strategy để chờ một điều kiện trước khi coi container đã sẵn sàng. Chọn strategy dựa trên hợp đồng của dependency.

| Wait strategy | Điều kiện | Khi phù hợp |
|---|---|---|
| `Wait.forListeningPort()` | Cổng được expose có thể nhận kết nối | Dịch vụ có readiness đơn giản hoặc test sẽ tự xác minh protocol sau đó |
| `Wait.forHttp(path)` | HTTP endpoint trả về status mong đợi | Service có health/readiness endpoint |
| `Wait.forLogMessage(regex, count)` | Log xuất hiện theo mẫu và số lần chỉ định | Image có thông báo startup ổn định, được kiểm soát |
| `Wait.forHealthcheck()` | Docker health check của container báo healthy | Image định nghĩa `HEALTHCHECK` đáng tin cậy |
| Custom wait strategy | Điều kiện do dự án tự định nghĩa | Cần kiểm tra giao thức hoặc trạng thái nghiệp vụ đặc thù |

### 7.1. Chờ cổng lắng nghe

```java
new GenericContainer<>(DockerImageName.parse("redis:7.4-alpine"))
    .withExposedPorts(6379)
    .waitingFor(Wait.forListeningPort()
        .withStartupTimeout(Duration.ofSeconds(45)));
```

Wait strategy này xác nhận kết nối TCP đến cổng được ánh xạ. Nó không xác minh Redis đã xử lý được lệnh hoặc dữ liệu đã được nạp. Sau khi cổng mở, test có thể gửi `PING` hoặc một thao tác nhỏ để xác minh protocol.

### 7.2. Chờ HTTP readiness endpoint

Với một image HTTP service có endpoint `/health/ready`, có thể dùng:

```java
new GenericContainer<>(DockerImageName.parse("acme/mock-service:1.4.2"))
    .withExposedPorts(8080)
    .waitingFor(Wait.forHttp("/health/ready")
        .forPort(8080)
        .forStatusCode(200)
        .forResponsePredicate(body -> body.contains("\"status\":\"UP\""))
        .withStartupTimeout(Duration.ofSeconds(90)));
```

Image `acme/mock-service:1.4.2` và endpoint trong ví dụ là placeholder của dự án. Hãy thay bằng image và readiness contract thực tế. Nếu endpoint trả `200` trước khi dependency sẵn sàng, cần chọn endpoint khác hoặc kiểm tra thêm trạng thái phụ thuộc.

### 7.3. Chờ Docker health check

Nếu image có khai báo `HEALTHCHECK` trong Dockerfile, có thể chờ health status:

```java
new GenericContainer<>(DockerImageName.parse("acme/service:2.3.1"))
    .waitingFor(Wait.forHealthcheck()
        .withStartupTimeout(Duration.ofSeconds(90)));
```

Health check phải kiểm tra đúng điều kiện mà test cần. Một lệnh chỉ xác minh tiến trình tồn tại không đủ để chứng minh dịch vụ đã sẵn sàng xử lý nghiệp vụ. Nếu image không định nghĩa health check hoặc daemon không cung cấp trạng thái cần thiết, strategy này không thể thay thế bằng chứng readiness khác.

### 7.4. Chờ log startup

Có thể chờ một thông báo log ổn định:

```java
.waitingFor(Wait.forLogMessage(".*Application started.*\\n", 1)
    .withStartupTimeout(Duration.ofSeconds(60)))
```

Chỉ dùng log message khi nội dung và định dạng được kiểm soát. Thông báo `Application started` không nhất thiết chứng minh database, broker hoặc API ngoài đã sẵn sàng. Với service có health endpoint, HTTP readiness thường thể hiện điều kiện trực tiếp hơn.

### 7.5. Tùy chỉnh timeout và polling

Timeout cần đủ dài cho môi trường CI nhưng không quá dài đến mức che giấu lỗi startup. Có thể điều chỉnh startup timeout và poll interval theo đặc tính dependency, image và tài nguyên runner. Ghi timeout vào cấu hình để các lần chạy có hành vi nhất quán.

Không dùng `Thread.sleep()` cố định thay cho readiness check. Sleep có thể quá ngắn trên runner chậm hoặc lãng phí thời gian trên runner nhanh; nó cũng không xác nhận dịch vụ đã sẵn sàng. Dùng wait strategy có timeout và thông báo lỗi cụ thể.

## 8. Kiểm tra readiness ở cấp protocol và nghiệp vụ

Wait strategy chỉ là một phần của readiness. Sau khi container được coi là sẵn sàng, test nên xác minh thao tác tối thiểu qua đúng client hoặc driver mà ứng dụng sử dụng.

Ví dụ với database:

- Mở kết nối bằng JDBC URL do container cung cấp.
- Xác nhận user/password và quyền truy cập đúng.
- Chạy query đơn giản như `SELECT 1`.
- Kiểm tra schema revision hoặc migration history.
- Xác minh bảng, extension hoặc index cần thiết đã tồn tại.

Với message broker:

- Xác minh client có thể kết nối và xác thực.
- Tạo hoặc kiểm tra topic/queue cần thiết.
- Gửi một message thử nghiệm và xác nhận consumer nhận được nếu mục tiêu test cần luồng end-to-end.
- Kiểm tra consumer group hoặc partition readiness khi có liên quan.

Với cache:

- Gửi lệnh `PING`.
- Ghi rồi đọc lại một key trong namespace riêng.
- Xác minh TTL hoặc cấu hình serialization nếu test phụ thuộc.

Với HTTP service:

- Gọi readiness endpoint.
- Kiểm tra API version hoặc contract.
- Gọi một thao tác smoke an toàn để xác nhận dependency thực sự hoạt động.

Không cần chạy toàn bộ nghiệp vụ trong readiness check. Hãy chọn một thao tác nhỏ, có thể lặp lại và ít side effect để xác nhận điều kiện tối thiểu.

## 9. Kết nối nhiều container bằng Network

Một số integration test cần nhiều dependency cùng giao tiếp, ví dụ ứng dụng kết nối PostgreSQL và Redis, hoặc service A gọi service B. Testcontainers hỗ trợ tạo network và đặt network alias để container gọi nhau bằng tên ổn định thay vì IP động.

Ví dụ khởi chạy Redis và một service ứng dụng trên cùng network:

```java
import org.testcontainers.containers.GenericContainer;
import org.testcontainers.containers.Network;
import org.testcontainers.utility.DockerImageName;
import org.testcontainers.containers.wait.strategy.Wait;
import java.time.Duration;

try (Network network = Network.newNetwork();
     GenericContainer<?> redis =
         new GenericContainer<>(DockerImageName.parse("redis:7.4-alpine"))
             .withNetwork(network)
             .withNetworkAliases("redis")
             .withExposedPorts(6379)
             .waitingFor(Wait.forListeningPort()
                 .withStartupTimeout(Duration.ofSeconds(45)));
     GenericContainer<?> app =
         new GenericContainer<>(DockerImageName.parse("acme/order-api:2.1.0"))
             .withNetwork(network)
             .withEnv("REDIS_HOST", "redis")
             .withEnv("REDIS_PORT", "6379")
             .withExposedPorts(8080)
             .waitingFor(Wait.forHttp("/health/ready")
                 .forPort(8080)
                 .forStatusCode(200)
                 .withStartupTimeout(Duration.ofSeconds(90))) {

    redis.start();
    app.start();
    // Kiểm tra readiness của Redis và API trước khi chạy assertion.
}
```

Ví dụ dùng image ứng dụng minh họa; trong thực tế cần cấu hình wait strategy cho Redis và API, đồng thời bảo đảm ứng dụng chờ dependency trước khi phục vụ request. Container `app` truy cập Redis qua alias `redis` và cổng nội bộ `6379`. JVM chạy test ở host lại truy cập cổng đã ánh xạ bằng `app.getHost()` và `app.getMappedPort(8080)`.

Đừng dùng `getMappedPort()` để cấu hình giao tiếp giữa hai container cùng network khi chúng nên dùng cổng nội bộ và alias. Cổng host được ánh xạ dành cho tiến trình bên ngoài network container.

## 10. Cấu hình ứng dụng bằng endpoint động

Không giả định container luôn chạy ở cùng host hoặc port. Lấy endpoint sau khi container khởi động rồi truyền cho ứng dụng qua property, environment variable hoặc test fixture.

Với PostgreSQL:

```java
String jdbcUrl = postgres.getJdbcUrl();
String username = postgres.getUsername();
String password = postgres.getPassword();
```

Với GenericContainer:

```java
String host = redis.getHost();
int port = redis.getMappedPort(6379);
```

Nếu ứng dụng đã khởi động trước khi dependency sẵn sàng, không chỉ cập nhật property sau đó rồi kỳ vọng connection pool tự đổi. Hãy bảo đảm thứ tự khởi động và cấu hình được cung cấp trước khi application context hoặc client được tạo.

Với Spring, `@DynamicPropertySource` có thể đăng ký các property động trước khi context cần chúng. Với framework khác, dùng factory hoặc test configuration tương đương. Tránh lưu endpoint động trong static global state nếu nhiều test run có thể chạy trong cùng JVM.

## 11. Quản lý lifecycle, dữ liệu và cleanup

Testcontainers có thể tự dừng container được quản lý bởi JUnit extension hoặc đóng container qua `try-with-resources`. Dù vậy, dừng container không tự động giải quyết mọi dữ liệu và side effect bên ngoài.

### 11.1. Chọn scope theo chi phí và rủi ro

- Container per-test phù hợp khi trạng thái cần cô lập cao và startup chấp nhận được.
- Container per-class phù hợp khi nhiều test dùng chung dependency nhưng có reset dữ liệu đáng tin cậy.
- Container singleton/per-suite có thể giảm chi phí startup, nhưng cần quản lý owner và cleanup rõ ràng.
- Tài nguyên bên ngoài container như bucket, tài khoản sandbox hoặc queue cần cleanup riêng.

Với container dùng chung, dữ liệu test nên có namespace theo Test Run ID, worker hoặc test case. Nếu test ghi vào cùng database, dùng schema/database riêng, transaction hoặc fixture dữ liệu riêng phù hợp với mục tiêu kiểm thử.

### 11.2. Không để container tái sử dụng làm rò rỉ trạng thái

Testcontainers có cơ chế reusable container cho một số workflow phát triển local, nhưng đây không nên là mặc định cho CI. Reuse có thể giữ dữ liệu và cấu hình từ lần chạy trước, khiến test không còn bắt đầu từ trạng thái sạch. Nếu dự án bật reuse, cần ghi rõ phạm vi chỉ dùng local, cách reset dữ liệu và cách phát hiện version drift.

### 11.3. Cleanup khi test thất bại

JUnit extension và `try-with-resources` giúp dọn container khi test kết thúc theo vòng đời bình thường. Tuy nhiên, runner bị kill hoặc mất kết nối có thể làm quá trình thu hồi không hoàn tất. Dùng cơ chế cleanup của Testcontainers, giới hạn thời gian job và theo dõi tài nguyên còn tồn tại trên runner. Không xóa thủ công container không rõ quyền sở hữu.

Nếu cần giữ container để điều tra, bật chế độ giữ lại có chủ đích trong môi trường local hoặc pipeline điều tra, giới hạn thời gian và quyền truy cập. Ghi rõ cách thu hồi sau khi hoàn tất.

## 12. Quản lý image, version và bảo mật

Image là một phần của cấu hình môi trường. Dùng `latest` khiến cùng một commit có thể chạy với dependency khác nhau vào những thời điểm khác nhau. Hãy pin tag cụ thể hoặc digest, cập nhật có kiểm soát và ghi image thực tế vào metadata test run.

Các thực hành cần áp dụng:

- Chọn image từ registry đáng tin cậy và version còn được hỗ trợ.
- Pin tag cụ thể; dùng digest khi cần nhận diện chính xác nội dung image.
- Kiểm tra tương thích kiến trúc CPU của runner và image.
- Không đưa password thật hoặc token production vào `withEnv()` hay source code.
- Dùng credentials chỉ dành cho test, secret injection hoặc cơ chế phù hợp của CI.
- Giới hạn port expose và network access ở mức cần thiết.
- Không mount thư mục nhạy cảm của host vào container nếu test không cần.
- Cập nhật image bảo mật theo quy trình và chạy lại bộ test tích hợp liên quan.

Credentials trong ví dụ như `test_user` và `test_password` chỉ dùng cho container tạm với dữ liệu giả lập. Không tái sử dụng chúng ở môi trường dùng chung hoặc production.

## 13. Chạy Testcontainers trong CI/CD

Pipeline cần có container runtime sẵn sàng trước khi chạy test. Tùy CI provider, runner có thể truy cập Docker daemon cục bộ, socket được cấp quyền hoặc remote Docker host. Cấu hình cụ thể phụ thuộc nền tảng; không nên giả định mọi runner hosted đều hỗ trợ cùng một cách.

Trước khi chạy suite, pipeline nên:

1. Xác minh Docker API/runtime có thể truy cập.
2. Ghi phiên bản runtime và kiến trúc runner.
3. Tải hoặc cache image đã pin.
4. Cấp đủ CPU, RAM, dung lượng disk và network.
5. Cấu hình quyền để test tạo và dừng container.
6. Chạy test với timeout phù hợp và thu thập report.
7. Thu thập log container khi startup hoặc readiness thất bại.
8. Xác nhận container/network tạm đã được dọn sau job.

Nếu CI chạy nhiều worker song song, tính đến số container và mức tải tổng thể. Quá nhiều container khởi động cùng lúc có thể làm database chậm, health check timeout hoặc registry bị giới hạn tốc độ. Có thể giới hạn concurrency, cache image hoặc chia suite theo nhóm dependency.

### 13.1. Chẩn đoán lỗi Docker trong CI

Các lỗi thường gặp gồm Docker daemon không khả dụng, permission denied khi truy cập socket, không pull được image, hết disk, thiếu RAM, DNS hoặc network không ổn định. Những lỗi này cần được phân loại là lỗi hạ tầng/setup nếu chưa có test assertion được thực thi.

Ghi lại thông tin runtime, image, container logs, startup exception và wait strategy đã dùng. Không chỉ tăng timeout một cách máy móc; xác định dependency đang chậm vì khởi tạo hợp lệ hay bị lỗi cấu hình.

## 14. Phân biệt readiness của dependency với readiness của ứng dụng

Một dependency có thể healthy nhưng ứng dụng vẫn chưa sẵn sàng. Ví dụ, PostgreSQL chấp nhận kết nối nhưng ứng dụng chưa chạy migration; Redis phản hồi `PING` nhưng cache namespace chưa được khởi tạo; broker healthy nhưng consumer chưa subscribe topic.

Do đó, có thể cần hai lớp kiểm tra:

- **Dependency readiness:** container/service có thể phục vụ giao thức và cấu hình cần thiết.
- **Application readiness:** ứng dụng đã kết nối dependency, hoàn tất migration/seed, đăng ký consumer và có thể xử lý request cần cho test.

Nếu test kiểm tra API end-to-end, hãy gọi readiness endpoint của chính ứng dụng hoặc một thao tác smoke có kiểm soát sau khi các dependency đã sẵn sàng. Không dùng health check của database để kết luận toàn bộ hệ thống đã sẵn sàng.

## 15. Sai sót thường gặp và cách phòng tránh

| Sai sót | Hệ quả | Cách phòng tránh |
|---|---|---|
| Dùng `latest` cho container image | Kết quả thay đổi theo thời điểm | Pin tag hoặc digest và ghi image đã resolve |
| Giả định port cố định trên host | Test kết nối nhầm hoặc xung đột port | Dùng `getHost()` và `getMappedPort()` |
| Chỉ chờ container `running` | Test bắt đầu trước khi service sẵn sàng | Dùng wait strategy theo protocol/health |
| Dùng `Thread.sleep()` cố định | Chậm không cần thiết hoặc vẫn race trên runner chậm | Dùng readiness condition có timeout |
| Chỉ chờ port mở | TCP sẵn sàng nhưng database/API chưa xử lý được request | Thực hiện protocol hoặc application readiness check |
| Dùng static container nhưng không reset dữ liệu | Test phụ thuộc thứ tự và trạng thái tồn dư | Reset fixture, schema hoặc namespace theo test |
| Vừa dùng extension vừa stop thủ công | Lifecycle xung đột, lỗi teardown | Chỉ định một cơ chế sở hữu vòng đời |
| Chia sẻ container khi chạy song song mà không cô lập | Race condition và dữ liệu nhiễm chéo | Tách schema/key/queue hoặc giới hạn concurrency |
| CI không có quyền Docker | Test fail trước khi thực thi assertion | Xác minh runtime và permission ở bước setup |
| Không thu thập container logs | Khó điều tra startup/readiness failure | Lưu logs và metadata của container khi fail |
| Reuse container trên CI không kiểm soát | Trạng thái từ run cũ làm sai kết quả | Tránh reuse mặc định; nếu bật phải có reset và ownership rõ |

## 16. Quy trình triển khai một dependency bằng Testcontainers

1. **Xác định dependency.** Chọn database, broker, cache hoặc service thật cần cho mục tiêu integration test.
2. **Chọn image và module.** Dùng module chuyên biệt nếu có; pin version và kiến trúc tương thích.
3. **Chọn lifecycle.** Quyết định per-test, per-class hoặc scope khác dựa trên chi phí và trạng thái mutable.
4. **Cấu hình container.** Khai báo environment, port, volume, network, credentials test và alias cần thiết.
5. **Chọn readiness strategy.** Chờ port, HTTP, health check, log hoặc điều kiện tùy chỉnh phù hợp.
6. **Xác minh protocol.** Chạy thao tác nhỏ qua client/driver mà ứng dụng sử dụng.
7. **Cấp endpoint cho ứng dụng.** Dùng host/port động và cấu hình trước khi application context khởi tạo.
8. **Chuẩn bị dữ liệu.** Chạy migration, seed và namespace riêng theo test run/worker.
9. **Thực thi test.** Ghi Test Run ID, image version, endpoint metadata không nhạy cảm và kết quả.
10. **Thu thập bằng chứng và cleanup.** Lưu report/log, dừng container/network và xử lý tài nguyên bên ngoài theo owner.

## 17. Checklist trước khi đưa Testcontainers vào CI

- [ ] Đã xác định dependency thật cần kiểm tra và lý do không dùng mock cho phần đó.
- [ ] Đã thêm đúng Testcontainers module và đồng bộ version bằng BOM.
- [ ] Runner local/CI có Docker-compatible runtime và quyền truy cập cần thiết.
- [ ] Image đã được pin tag/digest, không dùng `latest`.
- [ ] Đã chọn container scope phù hợp với chi phí startup và mức cô lập.
- [ ] Port được ánh xạ động và test đọc endpoint từ container.
- [ ] Network alias được dùng cho giao tiếp container-to-container khi phù hợp.
- [ ] Wait strategy phản ánh readiness thực tế của dependency.
- [ ] Có timeout hữu hạn và log đủ để chẩn đoán startup failure.
- [ ] Đã kiểm tra protocol hoặc thao tác smoke sau khi container sẵn sàng.
- [ ] Ứng dụng chỉ khởi tạo client/context sau khi endpoint đã được cấp.
- [ ] Migration và seed hoàn tất trước khi test nghiệp vụ bắt đầu.
- [ ] Dữ liệu được cô lập theo test, worker hoặc test run khi cần.
- [ ] Chỉ một cơ chế chịu trách nhiệm start/stop container.
- [ ] Cleanup và thu hồi tài nguyên được kiểm soát khi test hoặc runner thất bại.
- [ ] CI đủ CPU, RAM, disk, network và concurrency cho số container dự kiến.
- [ ] Container logs, Test Run ID, image version và report được lưu khi cần truy vết.
- [ ] Không có secret hoặc dữ liệu production trong image config, log hay artifact.

Testcontainers giúp integration test sử dụng dependency thật trong môi trường có thể tạo và thu hồi tự động. Khi image được pin, lifecycle được quản lý rõ và readiness được xác minh ở đúng mức protocol hoặc ứng dụng cần, nhóm có thể giảm phụ thuộc vào môi trường dùng chung và tạo kết quả kiểm thử nhất quán hơn giữa local và CI/CD.
