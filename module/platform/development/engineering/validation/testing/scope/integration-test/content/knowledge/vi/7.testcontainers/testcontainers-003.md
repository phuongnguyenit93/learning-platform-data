# GenericContainer và các module theo loại dịch vụ

Khi kiểm thử tích hợp, chỉ mock repository hoặc message publisher thường không phát hiện được lỗi do cấu hình kết nối, SQL dialect, transaction, serialization hay giao thức mạng. **Testcontainers** giúp JUnit khởi động các dịch vụ phụ thuộc thật trong container để kiểm tra tương tác giữa API, service, database, messaging và hệ thống bên ngoài trong một môi trường có thể tái lập.

Testcontainers cho Java có hai công cụ cần phân biệt:

- **`GenericContainer`**: lớp dùng để khởi động và cấu hình một container từ Docker image bất kỳ. Người viết test chịu trách nhiệm khai báo cổng, cấu hình, điều kiện sẵn sàng và cách ứng dụng kết nối.
- **Module theo loại dịch vụ** (*service-specific module*): cung cấp container class hoặc tiện ích biết trước đặc điểm của dịch vụ như PostgreSQL, Kafka, RabbitMQ, MongoDB hay LocalStack. Module có thể chuẩn bị các cấu hình đặc thù và cung cấp phương thức kết nối thuận tiện.

Cả hai cách đều có thể khởi động **dịch vụ thật**. Khác biệt chính nằm ở mức độ hiểu biết về dịch vụ được đóng gói trong thư viện và phần cấu hình mà người viết test phải tự duy trì. Không phải module nào cũng có sẵn cho mọi sản phẩm; một dịch vụ không có module chuyên biệt vẫn có thể kiểm thử qua `GenericContainer`.

Bài học thuộc chương **Testcontainers** của học phần `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`, với mục tiêu thực hành JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu để xác minh tương tác thật giữa API, service, database, messaging và các phụ thuộc bên ngoài trong CI.

## 1. Mô hình hoạt động của Testcontainers

Testcontainers không thay thế JUnit hoặc Spring TestContext. Nó chịu trách nhiệm **cấp phát và quản lý phụ thuộc** để những công cụ kiểm thử đó có thể chạy ứng dụng trước một dịch vụ thật.

```mermaid
sequenceDiagram
    participant J as JUnit Jupiter
    participant TC as Testcontainers
    participant D as Container runtime
    participant P as PostgreSQL/Redis/Kafka
    participant S as Spring application
    J->>TC: Khởi tạo container theo vòng đời test
    TC->>D: Pull image (nếu cần), tạo và start
    D->>P: Khởi chạy dịch vụ
    TC->>P: Kiểm tra điều kiện sẵn sàng
    TC-->>J: Host, mapped port, connection details
    J->>S: Tạo Spring TestContext với cấu hình test
    S->>P: Kết nối và thực thi tương tác thật
    J->>S: Gửi request / gọi nghiệp vụ
    S->>P: Đọc/ghi, publish/consume
    J->>P: Kiểm tra kết quả đã lưu/xử lý
    J->>TC: Kết thúc vòng đời test
    TC->>D: Dừng và dọn container
```

Tùy cơ chế khởi động Spring và cách quản lý container, chi tiết trình tự khởi tạo context có thể khác. Nguyên tắc bắt buộc vẫn là **ứng dụng phải lấy đúng thông tin kết nối của container đang chạy trước khi sử dụng datasource, client hoặc broker**.

Trong thực hành, Testcontainers thường cần:

- JUnit Jupiter để điều phối test và vòng đời container.
- Container runtime tương thích (Docker Engine hoặc môi trường được Testcontainers hỗ trợ).
- Image đúng phiên bản và kiến trúc CPU của runner.
- Cấu hình kiểm thử độc lập với production, đặc biệt là credential và dữ liệu.
- Điều kiện readiness phù hợp trước khi chạy assertion.

### 1.1. Testcontainers đem lại độ trung thực ở ranh giới nào?

| Ranh giới kiểm thử | Với mock thuần | Với container dịch vụ thật |
|---|---|---|
| Repository → database | Không chạy câu SQL thật | Chạy SQL, migration, constraint, transaction trên engine tương ứng |
| Client → Redis | Không biết key/TTL/serialization thực | Kiểm tra lệnh Redis, key và TTL trên server thật |
| Producer → Kafka/RabbitMQ | Chỉ biết có lời gọi `send`/`publish` | Kiểm tra broker, serializer, routing, acknowledgment và consumer |
| Client → HTTP service | Mock method bỏ qua HTTP | Container HTTP stub hoặc service thật nhận request qua socket |
| Service → dependency qua mạng | Không xác minh hostname/port/network | Kiểm tra cách resolve và kết nối giữa các tiến trình/container |

Tuy vậy, cùng Docker image chưa đủ để tái hiện đầy đủ production: topology mạng, TLS, cluster mode, quyền truy cập, dung lượng và tải vẫn có thể khác. Hãy dùng container thật để bảo vệ **lỗi cụ thể cần phát hiện**, đồng thời thêm một số bài kiểm thử triển khai trên môi trường phù hợp khi cần.

## 2. GenericContainer là gì và khi nào nên sử dụng?

`GenericContainer<?>` là cách dùng Testcontainers ở mức tổng quát. Nó nhận một image, khởi động container và cho phép cấu hình:

| API | Vai trò | Lưu ý |
|---|---|---|
| `new GenericContainer<>(DockerImageName.parse("..."))` | Chọn image | Ưu tiên image/version được pin có kiểm soát |
| `withExposedPorts(6379)` | Khai báo cổng **bên trong** container cần truy cập từ host test | Cổng host được map động, không mặc định là 6379 |
| `getHost()` | Host mà **JVM chạy test** dùng để kết nối | Có thể khác `localhost` khi chạy với Docker daemon từ xa |
| `getMappedPort(6379)` | Cổng host tương ứng với cổng 6379 nội bộ | Chỉ gọi sau khi container đã start |
| `withEnv("KEY", "value")` | Cung cấp biến môi trường khi container khởi tạo | Không đặt production secret trong test |
| `withCommand(...)` | Tùy biến command khởi chạy | Chỉ dùng khi image hỗ trợ command đó |
| `waitingFor(...)` | Chỉ định điều kiện dịch vụ được coi là sẵn sàng | Port đang lắng nghe chưa luôn có nghĩa ứng dụng đã sẵn sàng |
| `withNetwork(...)` / `withNetworkAliases(...)` | Cho phép các container giao tiếp qua cùng network | Container khác dùng alias và cổng nội bộ |
| `getLogs()` / `followOutput(...)` | Lấy hoặc theo dõi log để chẩn đoán | Tránh làm lộ secret trong artifact |

Dùng `GenericContainer` khi:

1. Dịch vụ chưa có module chuyên biệt ổn định.
2. Chỉ cần một image, vài port, health check và giao thức kết nối đơn giản.
3. Cần kiểm thử một adapter hoặc service nội bộ đóng gói thành Docker image.
4. Cần tự kiểm soát cấu hình mà module chuyên biệt chưa hỗ trợ.

**Không nên dùng `GenericContainer` chỉ để tự lặp lại một chuỗi cấu hình phức tạp đã được module chuyên biệt hỗ trợ.** Ví dụ PostgreSQL cần JDBC URL, username, password và readiness tương ứng; Kafka còn có advertised listeners. Module chuyên biệt giảm xác suất viết sai các chi tiết đó.

### 2.1. Ví dụ hoàn chỉnh: khởi động Redis bằng GenericContainer

Redis là ví dụ dễ hiểu: test có thể khởi động image Redis, mở cổng 6379 và dùng Redis client thật gửi `PING`, `SET`, `GET`.

Ví dụ Java dưới đây minh họa Testcontainers Java 1.x, JUnit Jupiter và Jedis; phiên bản dependency/import cần tương thích với BOM hoặc cấu hình build thực tế của dự án:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.testcontainers.containers.GenericContainer;
import org.testcontainers.containers.wait.strategy.Wait;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

import redis.clients.jedis.Jedis;

@Testcontainers
class RedisGenericContainerIT {

    private static final int REDIS_PORT = 6379;

    @Container
    static final GenericContainer<?> redis =
            new GenericContainer<>(
                    DockerImageName.parse("redis:7.4-alpine"))
                    .withExposedPorts(REDIS_PORT)
                    .waitingFor(Wait.forListeningPort());

    @Test
    void storesAndReadsValuesThroughRealRedis() {
        String key = "integration:" + UUID.randomUUID();

        // Sử dụng host/port do Testcontainers cung cấp.
        // Không giả định port của host luôn là 6379.
        try (Jedis client =
                     new Jedis(redis.getHost(), redis.getMappedPort(REDIS_PORT))) {

            assertThat(client.ping()).isEqualTo("PONG");

            try {
                client.set(key, "created");
                assertThat(client.get(key)).isEqualTo("created");
            } finally {
                client.del(key);
            }
        }
    }
}
```

Để chạy ví dụ, dự án cần test dependencies tương ứng với Testcontainers core, `junit-jupiter`, AssertJ (thường có trong Spring Boot Test) và Jedis; máy/CI cần container runtime. Ví dụ chỉ chứng minh **client thật nói chuyện được với Redis thật**. Một integration test của ứng dụng nên tiến thêm một bước: gọi `SessionService` hoặc `CacheService` của ứng dụng qua Spring bean, rồi đọc Redis để khẳng định hành vi nghiệp vụ.

**Những điểm quan trọng trong ví dụ:**

- `@Testcontainers` kích hoạt JUnit Jupiter extension; `@Container` yêu cầu extension quản lý vòng đời container.
- Trường `static` làm container dùng chung cho các test method **trong cùng một test class**. Container không tự trở thành tài nguyên chung an toàn giữa tất cả các class.
- `withExposedPorts(6379)` nói rằng Redis lắng nghe cổng 6379 **bên trong** container. Testcontainers chọn một cổng host khả dụng.
- `redis.getHost()` kết hợp `redis.getMappedPort(6379)` mới là địa chỉ ứng dụng/test JVM cần gọi.
- `Wait.forListeningPort()` là điều kiện tối thiểu. Lệnh `PING` tiếp tục xác minh Redis có thể xử lý giao thức thực tế.
- Key độc lập theo `UUID` và cleanup trong `finally` giúp fixture không phụ thuộc dữ liệu lần chạy trước.

### 2.2. Không hardcode `localhost:6379`

Cấu hình sai rất thường gặp:

```java
// Dễ sai trên máy dùng cổng động hoặc remote Docker daemon.
new Jedis("localhost", 6379);

// Dùng thông tin thực tế của container:
new Jedis(redis.getHost(), redis.getMappedPort(6379));
```

Một số máy tình cờ chạy Redis ở `localhost:6379` làm test xanh **dù container của test chưa được sử dụng**. Khi chuyển sang CI, lỗi mới xuất hiện. Nếu ứng dụng cần Redis, phải truyền đúng host/port của container vào Spring context hoặc client factory của ứng dụng.

### 2.3. Ví dụ dùng GenericContainer để kiểm HTTP service

Với một service HTTP đóng gói thành image có endpoint health, có thể chờ response theo chính giao thức HTTP:

```java
import java.time.Duration;

import org.testcontainers.containers.GenericContainer;
import org.testcontainers.containers.wait.strategy.Wait;
import org.testcontainers.utility.DockerImageName;

GenericContainer<?> service =
        new GenericContainer<>(
                DockerImageName.parse("example/internal-catalog:1.2.3"))
            .withExposedPorts(8080)
            .withEnv("APP_PROFILE", "integration-test")
            .waitingFor(
                Wait.forHttp("/actuator/health")
                    .forPort(8080)
                    .forStatusCode(200)
                    .withStartupTimeout(Duration.ofSeconds(90))
            );

// Sau service.start():
// baseUrl = "http://" + service.getHost()
//         + ":" + service.getMappedPort(8080);
```

Đây là ví dụ cấu hình: image `example/internal-catalog:1.2.3` là tên **giả định**, không phải image được yêu cầu tải. Trong code thực tế, hãy dùng image có thể truy cập được và endpoint readiness đúng của service.

Một endpoint `/actuator/health` có thể chỉ báo tiến trình đã chạy, hoặc có thể kiểm tra cả readiness tùy cấu hình. Hãy chọn điều kiện đúng với thao tác test sắp thực hiện, ví dụ đã kết nối database hoặc đã nạp schema.

## 3. Module theo loại dịch vụ đem lại điều gì?

Các module chuyên biệt mở rộng khả năng khởi tạo container bằng tri thức về giao thức và cấu hình của từng loại dịch vụ. Tên class, package hoặc artifact có thể khác giữa các **major version** của Testcontainers; dùng dependency và import cùng phiên bản dự án, tránh ghép ví dụ từ hai major khác nhau.

| Dịch vụ | Module/container thường gặp | Tiện ích đáng chú ý | Ví dụ rủi ro cần kiểm |
|---|---|---|---|
| PostgreSQL | `PostgreSQLContainer` | JDBC URL, username/password, cấu hình database | Migration, SQL dialect, constraint, transaction |
| MySQL / MariaDB | `MySQLContainer` / `MariaDBContainer` | Connection details tương ứng engine | Charset/collation, transaction, dialect |
| Microsoft SQL Server | `MSSQLServerContainer` | Khởi tạo và kết nối SQL Server theo yêu cầu image | T-SQL, schema, constraint |
| MongoDB | `MongoDBContainer` | Thông tin kết nối phù hợp cấu hình MongoDB | Document mapping, index, query |
| Kafka | Module Kafka / Confluent Kafka | Bootstrap servers và thiết lập listener phù hợp | Publish/consume, serialization, offset, retry |
| RabbitMQ | `RabbitMQContainer` | AMQP connection, cấu hình broker đặc thù | Exchange, routing key, queue, acknowledgment |
| Elasticsearch | `ElasticsearchContainer` | HTTP endpoint và thiết lập riêng cho Elasticsearch | Indexing, query, mapping |
| LocalStack | `LocalStackContainer` | Endpoint mô phỏng dịch vụ AWS được hỗ trợ | S3/SQS integration trong môi trường kiểm soát |

Bảng này biểu diễn các nhóm module phổ biến, **không** đảm bảo mọi class tồn tại dưới cùng package ở mọi phiên bản Testcontainers. Kiểm tra tài liệu/bộ dependency mà dự án thực sự dùng khi triển khai.

**Tiêu chí chọn module chuyên biệt:** nếu module cung cấp đúng chức năng cần kiểm thử, thường nên ưu tiên nó vì API kết nối rõ ràng hơn, cách chờ readiness sát dịch vụ hơn và cấu hình ít bị sao chép giữa nhiều test.

### 3.1. PostgreSQLContainer: khác biệt thực tế so với GenericContainer

Một PostgreSQL thuần qua `GenericContainer` đòi hỏi tự quyết định image, env, port 5432, JDBC URL, user/password và cơ chế readiness. Với `PostgreSQLContainer`, test có thể dùng:

```java
import org.testcontainers.containers.PostgreSQLContainer;

PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("orders_it")
            .withUsername("test_user")
            .withPassword("test_password");

// Sau postgres.start():
String jdbcUrl = postgres.getJdbcUrl();
String username = postgres.getUsername();
String password = postgres.getPassword();
```

Cấu hình này dành cho database test. Khi đưa vào ứng dụng Spring, cần khởi động container trước khi datasource sử dụng các giá trị trên. Không đưa credential của môi trường thật vào `withUsername`/`withPassword`.

**Điều module giúp giảm lỗi:** ứng dụng lấy trực tiếp `getJdbcUrl()` thay vì tự ghép hostname, mapped port, database name và driver parameters. JDBC URL cũng có thể mang những chi tiết phụ thuộc driver/container mà người viết test dễ bỏ sót.

### 3.2. Kafka: tại sao GenericContainer khó hơn?

Kafka thường phức tạp hơn PostgreSQL về endpoint vì broker trả về **advertised listener** cho client. Nếu test chỉ mở cổng Kafka trong `GenericContainer` rồi kết nối vào cổng host, client có thể bắt tay ban đầu thành công nhưng nhận địa chỉ broker khác không thể truy cập khi lấy metadata.

Module Kafka phù hợp với image và phiên bản đang dùng thường giúp cung cấp `getBootstrapServers()` đã tính tới listener/port mapping. Khi tích hợp vào Spring Kafka, khai báo `spring.kafka.bootstrap-servers` từ giá trị thực của container, không tự giả định broker luôn ở `localhost:9092`.

Nếu cần TLS/SASL, multi-broker topology hoặc behavior đặc biệt của production, phải bổ sung cấu hình/test tương ứng; có Kafka container không tự chứng minh những thuộc tính ấy.

### 3.3. Khi không có module chuyên biệt

Một hệ thống nội bộ như image `company/inventory-simulator` có thể chỉ cần:

- Mở cổng HTTP.
- Cấu hình biến môi trường.
- Chờ health endpoint.
- Dùng base URL được tính từ host và mapped port.

`GenericContainer` hoàn toàn hợp lý ở đây. Nếu nhiều test class dùng cùng setup, hãy gom phần khởi tạo vào một helper/base abstraction nhỏ, tài liệu hóa cổng và readiness, đồng thời bảo đảm không tạo singleton state khó dọn. Không cần xây một custom module phức tạp nếu chỉ có vài dòng cấu hình.

## 4. Ví dụ tích hợp Spring TestContext với PostgreSQLContainer

Ví dụ sau mô tả bài test **service → repository → PostgreSQL**, sử dụng ứng dụng Spring Boot có `OrderService` và `OrderRepository`. Giả định `CreateOrderCommand` là lệnh tạo đơn với customer ID và số lượng, service trả về `id()` là `UUID`; các class domain cần được hiện thực theo ứng dụng.

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
@SpringBootTest
class OrderPersistenceIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine")
                    .withDatabaseName("orders_it");

    @DynamicPropertySource
    static void registerDatabase(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired
    OrderService orderService;

    @Autowired
    OrderRepository orderRepository;

    @Test
    void createsOrderAndPersistsItInPostgreSQL() {
        String customerId = "integration-" + UUID.randomUUID();

        var created =
                orderService.create(new CreateOrderCommand(customerId, 2));

        var persisted = orderRepository.findById(created.id());

        assertThat(persisted).isPresent();
        assertThat(persisted.orElseThrow().getCustomerId())
                .isEqualTo(customerId);
    }
}
```

Điểm quan trọng:

1. **JUnit** quản lý container tĩnh theo vòng đời lớp test.
2. **`@DynamicPropertySource`** đưa địa chỉ/cổng database đang chạy vào cấu hình Spring, trước khi datasource lấy thông tin kết nối.
3. **Spring TestContext** tạo các bean thật của service/repository.
4. Test gọi service thật, rồi đọc repository thật để xác minh persistence.
5. Fixture tạo customer ID riêng, giúp tránh phụ thuộc một khóa cứng giữa các bài test.

Để chạy được, dự án phải có Spring Boot test starter, JUnit Jupiter, Testcontainers core/JUnit/PostgreSQL module phù hợp, PostgreSQL JDBC driver, migration hoặc schema và các class domain được sử dụng. Ví dụ không phải chương trình độc lập có thể biên dịch khi thiếu `OrderService`, `CreateOrderCommand` hoặc `OrderRepository`.

### 4.1. Không nhầm `@DynamicPropertySource` với khởi tạo datasource thủ công

`@DynamicPropertySource` khai báo supplier cho property. Trong ví dụ, các supplier đọc `getJdbcUrl`/`getUsername`/`getPassword` từ container. Hãy tránh hardcode:

```properties
spring.datasource.url=jdbc:postgresql://localhost:5432/orders_it
```

Giá trị hardcode có thể vô tình dùng PostgreSQL cá nhân thay vì container do test vừa tạo. Điều đó làm mất tính tái lập và có thể tác động dữ liệu ngoài ý muốn. Khi có nhiều datasource, cần đăng ký đúng property prefix cho từng datasource tương ứng.

### 4.2. Tùy chọn `@ServiceConnection` trong Spring Boot

Với Spring Boot hỗ trợ Testcontainers service connections (ví dụ dòng 3.1 trở lên khi có các dependency tương ứng), có thể sử dụng cơ chế `@ServiceConnection` để Spring Boot tự nhận connection details từ container chuyên biệt được hỗ trợ.

```java
// Ví dụ ý tưởng cho dự án có spring-boot-testcontainers:
// @Container
// @ServiceConnection
// static PostgreSQLContainer<?> postgres =
//         new PostgreSQLContainer<>("postgres:16-alpine");
```

Nếu lựa chọn `@ServiceConnection`, cần bảo đảm phiên bản Spring Boot và module hỗ trợ class container tương ứng. Tránh khai báo song song các property connection thủ công khi không cần vì sẽ khó xác định nguồn cấu hình đang được áp dụng. `@ServiceConnection` cũng không tự thiết lập mọi property tùy biến của ứng dụng.

### 4.3. Ghi chú về version và dependency

Các ví dụ dùng cách tổ chức API phổ biến của **Testcontainers Java 1.x** và Spring Boot 3.x. Khi dùng Testcontainers 2.x hoặc nâng major version:

- Một số tên artifact và package của module có thể thay đổi.
- Một số class theo sản phẩm có namespace mới.
- Cấu hình Spring Boot và các module tương ứng phải tương thích.

Hãy khóa toàn bộ module Testcontainers vào **cùng một bộ version do BOM/dependency management của dự án kiểm soát**. Không sao chép import cũ vào version mới rồi sửa ngẫu nhiên từng package cho đến khi compile được. Điều này quan trọng với module Kafka và các module được tổ chức lại giữa major version.

## 5. Vòng đời container và ảnh hưởng đến độ ổn định

### 5.1. Static so với instance container

Khi dùng JUnit Jupiter extension:

| Khai báo | Vòng đời điển hình | Phù hợp | Lưu ý |
|---|---|---|---|
| `@Container static` | Một container cho vòng đời một **test class** | Nhiều method cùng dùng một database/broker | Các method phải tự cô lập fixture |
| `@Container` trên instance field | Container có thể được tạo/chạy cho mỗi **test method** | Test cần môi trường mới hoàn toàn | Startup chậm, ảnh hưởng Spring context/connection |
| Container singleton hoặc cấp suite do code quản lý | Chạy xuyên nhiều class theo vòng đời được thiết kế riêng | Suite lớn muốn giảm startup | Phải quản lý shutdown, reset state và Spring context cache |
| Môi trường/container cấp CI job | Phụ thuộc sống suốt job theo script/pipeline | Các nhóm integration test chung engine | Cần ownership, cleanup và version rõ |

JUnit extension không tự khiến những test chạy song song dùng chung một container trở nên thread-safe. Hai test cùng ghi `orderId=1` vẫn có thể đè dữ liệu nhau.

### 5.2. Cẩn trọng với Spring TestContext cache

Spring TestContext có thể cache và tái sử dụng application context giữa các class có cấu hình tương đương. Nếu class A dùng `@Container static` rồi dừng PostgreSQL sau khi kết thúc, nhưng context chứa datasource đến PostgreSQL đó vẫn được cache, class B có thể nhận một context đang trỏ vào port đã đóng.

Các cách xử lý hợp lý:

- Thiết kế **vòng đời container phù hợp với vòng đời context** mà nó phục vụ.
- Nhóm những test dùng cùng cấu hình và cùng container trong phạm vi quản lý rõ ràng.
- Nếu chủ động duy trì container cấp suite, quản lý trạng thái và việc hủy/cleanup đồng bộ.
- Dùng `@DirtiesContext` khi context thật sự phải được tạo lại; không rải annotation này lên mọi test vì tốn startup.
- Không dựa vào thứ tự test class để giữ kết nối cũ còn sống.

Một lỗi chỉ xảy ra khi chạy cả suite nhưng không xảy ra khi chạy từng class riêng thường đáng kiểm tra vấn đề này trước khi tăng timeout.

### 5.3. Reuse containers có phải luôn tốt?

Testcontainers có cơ chế tái sử dụng container trong những cấu hình/phiên bản hỗ trợ. Nó có thể hữu ích cho vòng lặp phát triển cục bộ, nhưng **không nên mặc định bật reuse trong CI** khi yêu cầu môi trường sạch và sự cô lập giữa job.

Nếu reuse, cần trả lời: ai sở hữu container, lúc nào reset dữ liệu, image/migration có được cập nhật đồng bộ không và điều gì sẽ xảy ra sau test fail? Khi chưa có câu trả lời, chạy container với lifecycle rõ ràng là lựa chọn dễ chẩn đoán hơn.

## 6. Readiness: container đã chạy khác với dịch vụ đã sẵn sàng

Testcontainers có thể biết tiến trình container đã khởi động nhưng ứng dụng trong đó còn đang tạo schema, nạp dữ liệu hoặc chờ dependency. Nếu chạy assertion quá sớm, CI có thể fail vì connection refused hoặc timeout.

Các phương án chờ:

| Chiến lược | Quan sát được | Phù hợp | Giới hạn |
|---|---|---|---|
| `Wait.forListeningPort()` | Cổng nội bộ được mở để nhận kết nối | Dịch vụ có giao thức kết nối đơn giản | Port mở chưa đảm bảo DB/ứng dụng đủ sẵn sàng cho nghiệp vụ |
| `Wait.forHttp("/health")` | HTTP endpoint trả status/response mong đợi | Dịch vụ HTTP có readiness rõ ràng | Health quá nông có thể báo xanh trước khi dependency sẵn sàng |
| Log wait strategy | Log phù hợp mẫu xuất hiện | Service không có endpoint readiness | Dễ gãy khi message log đổi theo version/locale |
| Module chuyên biệt | Điều kiện dựa trên hiểu biết dịch vụ | PostgreSQL/Kafka/... có module phù hợp | Có thể vẫn cần assertion nghiệp vụ sau khi kết nối |

Ví dụ một HTTP service cần response `200` từ `/ready`:

```java
import java.time.Duration;
import org.testcontainers.containers.wait.strategy.Wait;

var readiness = Wait.forHttp("/ready")
        .forPort(8080)
        .forStatusCode(200)
        .withStartupTimeout(Duration.ofSeconds(60));
```

**Không dùng `Thread.sleep(30000)` làm cơ chế readiness mặc định.** Sleep cố định gây lãng phí khi dịch vụ sẵn sàng nhanh và gây flaky khi CI chậm. Thay vào đó, chờ điều kiện có thể quan sát, có timeout và log chẩn đoán.

Ngoài readiness lúc start, một luồng bất đồng bộ như message processing cũng cần **đợi trạng thái cuối**. Container đã sẵn sàng không có nghĩa consumer đã xử lý event mà test vừa publish.

## 7. Port mapping và network: hai địa chỉ khác nhau

Một sai lầm lớn khi tích hợp nhiều container là dùng cùng một địa chỉ cho mọi tiến trình. Cần phân biệt hai đường đi.

### 7.1. JVM trên host/runner → container

Từ test JVM hoặc Spring application chạy trên host:

```text
JVM test
   |
   +---- redis.getHost():redis.getMappedPort(6379)
   |
   +---- postgres.getJdbcUrl()
```

Dùng host và **mapped port** do Testcontainers trả về. Không giả định Docker daemon luôn chạy trên localhost, không ghim port host nếu không có lý do rất cụ thể.

### 7.2. Container A → container B trong cùng network

Nếu một service cũng chạy bên trong container, nó thường cần hostname/alias trong Docker network và **cổng nội bộ** của dependency:

```text
Container "catalog-app"
     |
     +---- redis-test:6379 (container network alias)
     |
     +---- orders-db:5432 (container network alias)
```

Ví dụ ý tưởng:

```java
import org.testcontainers.containers.GenericContainer;
import org.testcontainers.containers.Network;
import org.testcontainers.utility.DockerImageName;

Network network = Network.newNetwork();

GenericContainer<?> redis =
        new GenericContainer<>(DockerImageName.parse("redis:7.4-alpine"))
            .withNetwork(network)
            .withNetworkAliases("redis-test")
            .withExposedPorts(6379);

// Container ứng dụng khác dùng cùng network có thể kết nối:
// redis-test:6379
//
// JVM chạy test vẫn dùng:
// redis.getHost() + ":" + redis.getMappedPort(6379)
//
// Trong code thực tế, đóng network sau khi các container đã dừng.
```

`localhost` **bên trong một container** chỉ trỏ về chính container đó. Một app container dùng `localhost:6379` sẽ không thấy Redis nằm ở container khác, trừ khi có cấu hình chia sẻ network đặc biệt. Việc container start trước không đảm bảo service đã đủ sẵn sàng; vẫn cần readiness thích hợp.

## 8. Chọn GenericContainer hay module chuyên biệt theo từng tình huống

| Tình huống | Lựa chọn đề xuất | Lý do |
|---|---|---|
| Kiểm SQL PostgreSQL/JPA/transaction | `PostgreSQLContainer` | Có JDBC connection details và setup riêng cho PostgreSQL |
| Kiểm MySQL collation/constraint | `MySQLContainer` | Dùng engine và cấu hình đúng loại database |
| Kiểm Kafka producer/consumer | Module Kafka phù hợp image | Bootstrap/listener của Kafka phức tạp hơn mở một port |
| Kiểm RabbitMQ routing/ack | `RabbitMQContainer` | Hỗ trợ kết nối AMQP và cấu hình broker |
| Kiểm Redis cache/TTL | `GenericContainer` với Redis image, hoặc module phù hợp nếu phiên bản có | Redis có thể dùng cấu hình tổng quát khá gọn |
| Kiểm một internal HTTP simulator đóng image | `GenericContainer` + HTTP wait | Chưa chắc có module, chỉ cần endpoint/port/health |
| Kiểm tích hợp S3/SQS qua LocalStack | `LocalStackContainer` | Endpoint và dịch vụ mô phỏng được thiết lập phù hợp |
| Kiểm service riêng cần lệnh startup phức tạp | `GenericContainer` với helper/abstract wrapper do nhóm quản lý | Tái sử dụng setup và readiness có chủ đích |

Quy tắc chọn là **tối thiểu hóa cấu hình dễ sai mà vẫn giữ quyền quan sát và kiểm soát cần thiết**. Không phải “luôn dùng module” hoặc “luôn dùng GenericContainer”. Cần xem ranh giới thực tế mà test muốn chứng minh.

### 8.1. Một module không đảm bảo phiên bản production

Dùng `PostgreSQLContainer` với image `postgres:16-alpine` không có nghĩa tương đương tuyệt đối với production nếu production dùng extension, collation, loại storage hay version khác. Test phải thiết lập migration, schema, isolation và những cấu hình liên quan. Tương tự, Kafka container chạy một broker không thể tự tái hiện mọi đặc tính cluster nhiều broker và bảo mật.

Image có tag nên được pin/kiểm soát trong build, tránh dùng `latest` cho CI quan trọng. Khi nâng version, chạy lại test hợp đồng và migration có liên quan.

## 9. Fixture, transaction và cô lập dữ liệu khi dùng container thật

Một database container thật vẫn là **stateful dependency**. Nếu test A tạo order có mã `1` và test B cũng dùng mã `1`, việc chạy song song hoặc chạy lại có thể tạo lỗi. Container tạm thời không tự chia dữ liệu theo từng test method.

Ví dụ fixture theo nghiệp vụ:

```text
Given:
  customerId = "it-" + UUID.randomUUID()
  orderId = UUID.randomUUID()
  trạng thái đơn ban đầu = PENDING

When:
  gọi OrderService.confirmOrder(orderId)

Then:
  database lưu đúng trạng thái CONFIRMED
  chỉ có một outbox row tương ứng nếu nghiệp vụ yêu cầu
  message không chứa dữ liệu của order khác

Cleanup:
  xóa/rollback hoặc hủy database test theo phạm vi đã chọn
```

Chiến lược cô lập:

| Cách làm | Lợi ích | Hạn chế |
|---|---|---|
| ID/key riêng và query theo scope | Ít tốn chi phí, dễ debug | Có thể vẫn xung đột unique constraint hoặc config chung |
| Cleanup có thứ tự | Dùng được với transaction ứng dụng đã commit | Phải xử lý khóa ngoại và concurrency |
| Rollback transaction của test | Nhanh cho một số repository tests | Không thu hồi message/HTTP side effect hoặc transaction khác |
| Schema/database riêng theo nhóm | Tách dữ liệu tốt, chạy song song hơn | Tốn setup và migration |
| Container riêng theo test class/job | Cô lập tiến trình và trạng thái | Startup và tài nguyên lớn hơn |

**`@Transactional` trên test không phải giải pháp cleanup vạn năng.** Nếu request chạy qua server thật ở thread khác, consumer Kafka chạy bất đồng bộ, hoặc service dùng `REQUIRES_NEW`, thay đổi có thể commit ngoài transaction của method test. Rollback database cũng không thu hồi HTTP request đã gửi và event đã xuất bản.

Khi mục tiêu là xác minh commit, hãy để transaction của ứng dụng hoàn tất thật rồi đọc dữ liệu đã commit. Nếu cần kiểm rằng không có event sau rollback, hãy xác minh outbox/broker theo cơ chế hệ thống và dùng correlation ID để giới hạn phạm vi quan sát.

## 10. Bổ sung messaging mà không làm test bất ổn

Dùng module Kafka/RabbitMQ giúp chạy broker thật; để một integration test có ý nghĩa, vẫn phải xác minh những bước nghiệp vụ sau:

1. **Producer:** message được serialize đúng schema, key/topic/routing.
2. **Broker:** message được gửi qua endpoint được module cấp; publish/ack theo contract.
3. **Consumer:** nhận và deserialize message thực, xử lý đúng dữ liệu.
4. **Persistence:** thay đổi nghiệp vụ cuối cùng có thể đọc được.
5. **Lỗi:** payload sai, duplicate, timeout, retry, DLQ theo chính sách được thiết kế.

Không nên chỉ verify `producer.send(...)` được gọi, vì đó chỉ kiểm method invocation.

Để chờ consumer xử lý, dùng polling có timeout hữu hạn, ví dụ Awaitility:

```java
// Trước đó test đã publish OrderCreated với orderId riêng.
await()
    .atMost(Duration.ofSeconds(15))
    .untilAsserted(() ->
        assertThat(inventoryRepository.existsByOrderId(orderId))
            .isTrue()
    );
```

Đoạn này là ví dụ ý tưởng, cần `org.awaitility:awaitility`, bean repository và test fixture của hệ thống. Không tự động coi 15 giây là tiêu chuẩn CI; điều chỉnh theo thời gian đo thực tế và lưu event ID/correlation ID để chẩn đoán.

### 10.1. At-least-once và xử lý message lặp

Các hệ thống messaging thường có tình huống delivery lặp khi retry hoặc mất acknowledgment. Một test có broker thật nên có ít nhất một trường hợp gửi **cùng event ID** hai lần và xác minh consumer không tạo hai side effect nghiệp vụ nếu hệ thống cam kết idempotency.

Nếu cần đảm bảo chỉ publish order đã commit, kiểm tra transaction và outbox thực tế; việc dùng container broker không tự giải quyết nhất quán giữa PostgreSQL và messaging.

## 11. Dependency management và cấu hình CI

Khi bổ sung Testcontainers vào một dự án Java, quản lý đồng bộ dependency quan trọng không kém code test:

- **Testcontainers core** chứa API cơ bản như `GenericContainer`.
- **JUnit Jupiter integration** cung cấp `@Testcontainers` và `@Container`.
- **Module chuyên biệt** như PostgreSQL/Kafka/... có dependency riêng tùy major version.
- **Driver/client** thực tế (PostgreSQL JDBC, Jedis, Kafka client, RabbitMQ client) vẫn phải có trong test runtime.
- **Spring Boot Test / Spring Boot Testcontainers** cung cấp khả năng tích hợp Spring TestContext và service connections ở các phiên bản tương thích.

Ví dụ khai báo theo *mô hình* Gradle Kotlin DSL cho dự án Testcontainers Java 1.x có BOM/dependency management quản lý phiên bản:

```kotlin
dependencies {
    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.testcontainers:testcontainers")
    testImplementation("org.testcontainers:junit-jupiter")
    testImplementation("org.testcontainers:postgresql")

    // Nếu kiểm Redis bằng Jedis, thêm jedis theo version/BOM dự án.
    // Nếu dùng @ServiceConnection, thêm spring-boot-testcontainers.
}
```

Ví dụ cố ý không gắn version cụ thể vì phụ thuộc vào bộ version mà dự án đã chọn. Với Testcontainers 2.x, **kiểm tra lại tên artifact và package tương ứng** trước khi chép đoạn này; không coi đây là mẫu chạy được trên mọi major version.

### 11.1. CI runner cần những gì?

| Điều kiện | Tại sao cần |
|---|---|
| Container runtime có thể truy cập | Testcontainers phải tạo được container |
| Quyền kéo image được phê duyệt | Các dependency test đến từ image registry |
| CPU/RAM/storage đủ | PostgreSQL, Kafka, Elasticsearch có yêu cầu tài nguyên khác nhau |
| Kết nối tới image registry hoặc cache phù hợp | Tránh lỗi pull/quota hoặc thời gian setup quá lâu |
| Chính sách dọn container và network | Tránh tài nguyên mồ côi sau job bị hủy |
| Secret dành riêng cho test | Không đưa credential production vào môi trường test |
| Log và test report | Phân biệt container startup failure với lỗi nghiệp vụ |
| Cấu hình version có thể tái lập | Dev và CI dùng cùng image/driver/schema phù hợp |

Trong một số CI, việc chạy Docker-in-Docker, Docker socket hoặc runtime từ xa bị hạn chế. Cần cấu hình hợp lệ theo hạ tầng đó. Nếu không có container runtime, Testcontainers không thể khởi động dịch vụ; đây là lỗi môi trường, không tự động suy ra repository/service code sai.

Đừng vô hiệu hóa cơ chế cleanup/resource reaper chỉ để làm CI “xanh” khi chưa hiểu chính sách runner. Hãy kiểm tra chính xác nguyên nhân quyền chạy container và cách CI quản lý vòng đời, rồi cấu hình phù hợp.

### 11.2. Giữ suite nhanh và có khả năng phát hiện lỗi

Một cách phân tầng phù hợp:

| Tầng | Test | Tần suất gợi ý |
|---|---|---|
| Nhanh | Unit, slice/controller tests, validation | Mỗi commit |
| Integration database/cache | Spring context + PostgreSQL/Redis container | Mỗi PR cho các luồng quan trọng |
| Integration messaging | Producer/consumer + broker container | Mỗi PR hoặc nhóm pipeline tương ứng |
| Integration mở rộng | Nhiều service, transaction/outbox và lỗi bên ngoài | Theo lịch hoặc trước release |
| Deployment smoke | Luồng quan trọng trên môi trường đã deploy | Sau deploy |

Cần đo thời gian khởi động image/container, migration, tổng thời gian suite (p50/p95), tỷ lệ flaky và số lần rerun. Khi suite chậm, chỉ khởi động dependency cần thiết, kiểm tra việc tái sử dụng Spring context/container phù hợp, giảm fixture dư thừa và tránh nhiều bài full-stack lặp cùng assertion đã được lớp tích hợp hẹp chứng minh.

## 12. Chẩn đoán những lỗi Testcontainers thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra/khắc phục |
|---|---|---|
| “Could not find a valid Docker environment” | Runtime Docker không có hoặc không thể truy cập | Xác minh runner có runtime và quyền phù hợp |
| Chỉ chạy được nếu có PostgreSQL cài trên máy | Ứng dụng vẫn hardcode `localhost:5432` | Đăng ký JDBC URL từ container và kiểm property thực tế |
| Redis test đỏ vì connection refused | Dùng port nội bộ thay vì mapped port | `getHost()` + `getMappedPort(6379)` sau start |
| Container đã start nhưng test timeout | Dịch vụ chưa readiness hoặc query còn chờ migration | Dùng wait strategy phù hợp; xem startup log |
| Kafka client lấy metadata rồi mất kết nối | Advertised listeners/port mapping sai | Ưu tiên module Kafka và bootstrap servers từ module |
| Test chạy riêng xanh, chạy suite đỏ | Spring context cache dùng connection của container đã dừng | Đồng bộ vòng đời container/context và kiểm cache |
| Chỉ fail khi parallel | Fixture, topic, group hoặc DB schema dùng chung | Key/correlation ID riêng; cô lập tài nguyên, điều chỉnh concurrency |
| Image mới khiến test fail hàng loạt | Tag động hoặc version dịch vụ/driver thay đổi | Pin version, kiểm migration/compatibility |
| CI chậm ở giai đoạn setup | Image pull/container startup quá nhiều | Cache image, gom nhóm context, đo tài nguyên |
| Test xanh nhưng thật ra dùng DB ngoài | Property override sai thứ tự hoặc môi trường cục bộ | Log connection target an toàn, kiểm container datasource |
| Test không còn cleanup khi job bị cancel | Vòng đời runner/cleanup không phù hợp | Bổ sung lifecycle cleanup và cơ chế dọn tài nguyên mồ côi |

**Không tự động tăng timeout trước khi tìm nguyên nhân.** Nhiều sự cố có gốc ở cổng sai, container đã dừng, readiness không đúng hoặc tài nguyên dùng chung; thêm thời gian chờ chỉ làm thất bại xảy ra muộn hơn.

## 13. Bài tập thực hành: chọn cách khởi động dependency

**Bối cảnh:** một dịch vụ Spring Boot có ba nhánh tích hợp:

- `OrderRepository` lưu đơn vào PostgreSQL.
- `SessionCache` lưu khóa phiên vào Redis.
- `OrderEventPublisher` phát `OrderCreated` lên Kafka để Inventory consumer xử lý.

Hãy chọn container cho từng mục tiêu và thiết kế assertion. Một lời giải tham khảo:

| Test | Container | Assertion nghiệp vụ | Cách cô lập |
|---|---|---|---|
| Tạo đơn và đọc lại | `PostgreSQLContainer` | DB có order, item và trạng thái đã commit | ID riêng, cleanup/schema test |
| Lưu và đọc session | `GenericContainer` Redis | `SessionCache` trả dữ liệu đúng, TTL theo contract | Key prefix/UUID và cleanup |
| Publish/consume event | Module Kafka phù hợp | Inventory có đúng một reservation sau event | Event ID riêng, consumer group/topic policy |
| Redis tạm mất kết nối | Redis container hoặc công cụ mô phỏng lỗi được kiểm soát | Service fallback/timeout đúng hợp đồng | Không phá test khác đang dùng container |
| Triển khai ứng dụng nhiều service | Containerized stack hoặc môi trường tạm thời | Network/config và đường đi nghiệp vụ hoạt động | Namespace, database, broker resource theo run |

### 13.1. Yêu cầu triển khai

1. Tạo một test class Redis dùng `GenericContainer`, khai báo port và readiness.
2. Tạo một test class PostgreSQL dùng `PostgreSQLContainer` và `@DynamicPropertySource`.
3. Chạy từng test riêng rồi chạy cùng suite; so sánh thời gian và lỗi.
4. Bổ sung một bài kiểm duplicate event trên Kafka nếu bài tập có broker.
5. Thử thay giá trị kết nối JDBC/Redis bằng port cố định để hiểu vì sao test dễ phụ thuộc máy.
6. Chứng minh cleanup: chạy test hai lần liên tiếp không làm thay đổi kết quả.

Không cần phát sinh mọi dependency trong từng class. Mỗi test nên có **một rủi ro tích hợp rõ**, một bộ fixture nhỏ và một assertion chứng minh kết quả sau ranh giới.

### 13.2. Câu hỏi tự đánh giá

- Vì sao `withExposedPorts(6379)` không có nghĩa host lắng nghe đúng cổng 6379?
- Tại sao Kafka thường phù hợp với module chuyên biệt hơn một `GenericContainer` mở cổng tùy ý?
- Khi nào `Wait.forListeningPort()` là đủ và khi nào phải chờ HTTP readiness?
- Tại sao Spring TestContext cache có thể gây lỗi khi container tĩnh bị dừng sau test class?
- Khi một message được giao lại hai lần, container thật có tự bảo đảm chỉ có một side effect không?
- Khi nào cần database/container riêng thay vì chỉ tạo key UUID trong cùng database?
- Những khía cạnh nào của production chưa được kiểm chỉ bằng cách chạy image giống production?

## 14. Checklist trước khi đưa Testcontainers test vào CI

- [ ] Đã xác định ranh giới và loại lỗi cần bắt bằng phụ thuộc thật.
- [ ] Đã chọn `GenericContainer` hoặc module chuyên biệt theo mức cấu hình cần thiết.
- [ ] Image version/architecture phù hợp và được quản lý có kiểm soát.
- [ ] Client dùng connection details từ container, không dựa vào port host cố định.
- [ ] Nếu có nhiều container, đã phân biệt host mapped port và container network alias.
- [ ] Readiness kiểm đúng dịch vụ đã sẵn sàng, timeout hữu hạn và có log.
- [ ] Vòng đời container tương thích Spring TestContext/cache và nhịp JUnit.
- [ ] Fixture/key/event ID độc lập, có cleanup hoặc isolation theo phạm vi.
- [ ] Đã kiểm các hành vi transaction/commit, retry, duplicate khi thuộc rủi ro cần bảo vệ.
- [ ] Các dependency Testcontainers, driver/client và module dùng bộ version tương thích.
- [ ] CI runner có container runtime, quota, quyền image và chiến lược dọn tài nguyên.
- [ ] Có chỉ số thời gian chạy và dữ liệu chẩn đoán để phân biệt lỗi ứng dụng với lỗi môi trường.
- [ ] Test có thể chạy riêng, chạy lại và chạy cùng suite mà vẫn cho cùng kết quả.

## Kết luận

`GenericContainer` là công cụ linh hoạt để khởi chạy và cấu hình gần như mọi dịch vụ có Docker image. Các **module theo loại dịch vụ** cung cấp tri thức về kết nối và khởi tạo PostgreSQL, Kafka, RabbitMQ cùng những hệ thống quen thuộc, giúp giảm cấu hình thủ công và lỗi do endpoint/port. Để có integration test đáng tin, việc chọn đúng container mới là bước đầu: còn phải thiết lập readiness, truyền connection details vào Spring TestContext, quản lý vòng đời JUnit, cô lập fixture và xác minh tác dụng phụ sau transaction hay messaging. Khi những điều đó được thiết kế rõ ràng, Testcontainers giúp bộ test bám sát tương tác thật và vẫn đủ ổn định để chạy thường xuyên trong CI.
