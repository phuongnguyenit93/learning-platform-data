# Dynamic port, network alias và giao tiếp giữa các container

> **Chương:** Testcontainers  
> **Module:** `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`  
> **Phạm vi:** Thiết kế kiểm thử tích hợp để xác minh tương tác thật giữa API, service, database, messaging và phụ thuộc bên ngoài. Vận dụng JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu để tạo bộ test ổn định trong CI.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **cổng nội bộ container**, **cổng ánh xạ trên host**, **địa chỉ host** và **network alias**.
2. Dùng `withExposedPorts`, `getHost`, `getMappedPort` và các accessor chuyên dụng như `getJdbcUrl` khi JVM test gọi container.
3. Tạo mạng Docker riêng bằng `Network.newNetwork()`, đặt alias qua `withNetworkAliases` và kết nối giữa các container bằng **alias + cổng nội bộ**.
4. Phân biệt cấu hình khi Spring Boot chạy trong JVM test và khi ứng dụng chạy trong container.
5. Kiểm soát readiness, vòng đời container/network, Kafka advertised listeners và data isolation khi chạy trên CI.
6. Chẩn đoán `Connection refused`, `UnknownHostException`, sai mapped port và giao tiếp qua sai network.

## 1. Ba địa chỉ không thể dùng thay nhau

PostgreSQL trong container thường lắng nghe tại cổng **5432 bên trong container**. Nếu cổng được publish, Docker chuyển tiếp từ **một cổng host được cấp động** đến cổng 5432 đó. Một container khác trong **cùng Docker network** có thể gọi PostgreSQL bằng **network alias và cổng nội bộ**, không cần biết cổng host.

Giả sử Testcontainers khởi động PostgreSQL và Docker tình cờ cấp host port `32781` (chỉ là ví dụ; số thực tế thay đổi theo lượt chạy).

| Client ở đâu? | Endpoint phù hợp | Giải thích |
|---|---|---|
| JVM JUnit trên host | `db.getHost()` + `db.getMappedPort(5432)` | Đi qua cổng mà Docker publish; không tự giả định địa chỉ luôn là `localhost` |
| Spring Boot chạy trong JVM JUnit | `db.getJdbcUrl()` | Accessor của `PostgreSQLContainer` tạo JDBC URL dùng được từ host |
| Ứng dụng trong container cùng Docker network | `orders-db:5432` | `orders-db` là alias DNS; 5432 là cổng nội bộ |
| Container khác network, chưa nối mạng | Không thể mặc định gọi `orders-db:5432` | Alias được phân giải trong phạm vi network được kết nối |
| Process PostgreSQL bên trong container DB | `localhost:5432` | `localhost` là chính container DB |

```mermaid
flowchart LR
    J["JUnit/Spring trên host"] -->|"host + mappedPort"| H["Docker host"]
    H -->|"forward"| PG[("PostgreSQL :5432")]
    subgraph N["Docker network riêng"]
      APP["Orders app container"] -->|"orders-db:5432"| PG
    end
```

**Quy tắc cốt lõi:** từ **host đến container**, sử dụng **host address + mapped port**. Từ **container đến container cùng network**, sử dụng **network alias + internal port**. `localhost` của container A không bao giờ tự động trỏ sang container B.

## 2. Dynamic port trong Testcontainers

Với `GenericContainer`, `withExposedPorts(80)` yêu cầu publish cổng **80 bên trong container** ra host bằng cổng động. Sau khi container start, `getMappedPort(80)` trả cổng trên host; `getHost()` cho biết địa chỉ được Testcontainers xác định để JVM truy cập.

```java
import org.junit.jupiter.api.Test;
import org.testcontainers.containers.GenericContainer;
import org.testcontainers.containers.wait.strategy.Wait;
import org.testcontainers.utility.DockerImageName;
import java.net.URI;
import static org.assertj.core.api.Assertions.assertThat;

class MappedPortIT {
    @Test
    void hostJvmUsesActualMappedPort() {
        try (GenericContainer<?> web = new GenericContainer<>(
                DockerImageName.parse("nginx:1.27-alpine"))
                .withExposedPorts(80)
                .waitingFor(Wait.forHttp("/").forPort(80))) {

            web.start();
            String host = web.getHost();
            int mappedPort = web.getMappedPort(80);
            URI endpoint = URI.create("http://" + host + ":" + mappedPort);

            assertThat(mappedPort).isPositive();
            assertThat(endpoint.getScheme()).isEqualTo("http");
            // Gửi HTTP request tới endpoint khi cần xác minh ứng dụng.
        }
    }
}
```

**Đoạn mã minh họa** cần JUnit 5, AssertJ, Testcontainers và một container runtime. Nó chứng minh cách lấy endpoint; để kiểm tra nội dung HTTP cần thêm client và assertion nghiệp vụ.

Các lỗi phổ biến:

```java
// Sai: 80 là cổng trong container, không nhất thiết là cổng trên host.
String wrongUrl = "http://localhost:80/";

// Sai: cổng ánh xạ chưa có trước khi container start.
int beforeStartup = web.getMappedPort(80);
```

`getMappedPort` chỉ có giá trị sau khi container đã start. Với Docker remote, WSL, Docker Desktop hoặc CI runner, `getHost()` có thể không phải `localhost`. Không ghép URL bằng địa chỉ tự phỏng đoán.

### Phân biệt Dockerfile EXPOSE, exposed port và network

- `EXPOSE 5432` trong Dockerfile mô tả cổng dự kiến, không cấp một cổng host cố định.
- `withExposedPorts(5432)` yêu cầu Testcontainers publish cổng container ra host với mapped port.
- `withNetwork(network)` nối container vào Docker network.
- `withNetworkAliases("orders-db")` gán tên DNS trong network. Tên này **không tự trở thành hostname được JVM host phân giải**.

Nếu hai container chỉ cần giao tiếp **trong cùng network**, container nhận kết nối **không cần publish cổng ra host** để container kia gọi được cổng nội bộ đang lắng nghe.

### Vì sao không tự chọn “cổng rảnh”?

```java
// Không dùng cách này để giữ chỗ cổng cho một server khác.
try (ServerSocket socket = new ServerSocket(0)) {
    int candidate = socket.getLocalPort();
    // Sau khi đóng socket, process khác có thể chiếm candidate.
}
```

Đây là race giữa lúc kiểm tra và lúc sử dụng cổng (*time of check to time of use*). Hãy để **chính server** bind cổng 0, hoặc để Testcontainers cấp mapped port động rồi đọc kết quả.

## 3. Network alias: kết nối các container trong cùng mạng

`Network.newNetwork()` tạo một Docker network có phạm vi riêng. Container muốn tham gia phải gọi `withNetwork(network)`. Có thể chỉ định bí danh DNS bằng `withNetworkAliases("orders-db")`.

```mermaid
flowchart LR
  subgraph N["Network của integration suite"]
    API["orders-api"] -->|"jdbc:postgresql://orders-db:5432/orders_it"| DB[("PostgreSQL")]
    API -->|"http://inventory-mock:8080"| HTTP["Inventory stub"]
    API -->|"listener nội bộ phù hợp"| K[("Kafka")]
  end
  TEST["Test JVM trên host"] -->|"API host + mappedPort"| API
```

| Địa chỉ | Nơi dùng | Điều kiện |
|---|---|---|
| `orders-db:5432` | Container API | DB đặt alias `orders-db` và lắng nghe 5432 |
| `inventory-mock:8080` | Container API | Stub có alias và lắng nghe 8080 |
| `app.getHost():app.getMappedPort(8080)` | Test JVM | API container đã publish cổng 8080 ra host |
| `kafka:9092` | Kafka client trong network | Broker phải quảng bá listener có thể truy cập từ network |

Network alias có hiệu lực trong mạng được kết nối. Hai suite sử dụng **hai network khác nhau** có thể cùng dùng alias `orders-db` mà không trùng tên DNS. Tránh gán cùng một alias cho nhiều container **trong cùng network** nếu test cần kết nối tới đúng một dependency.

Đừng lấy container name hay Docker ID động để thay cho alias được cấu hình rõ ràng. Network riêng giúp tách **tên và đường kết nối**, nhưng không tự cô lập dữ liệu nếu nhiều suite vẫn kết nối tới cùng một database hoặc Kafka broker chia sẻ.

## 4. Bài thực hành bằng code: hai container nói chuyện qua alias

Một Nginx container cung cấp HTTP trên cổng nội bộ 80; một Alpine container dùng `wget` gọi nó. Nginx được publish ra host để minh họa cả hai hướng. Alpine không publish cổng nào vì chỉ làm client bên trong network.

```java
import org.junit.jupiter.api.Test;
import org.testcontainers.containers.Container;
import org.testcontainers.containers.GenericContainer;
import org.testcontainers.containers.Network;
import org.testcontainers.containers.wait.strategy.Wait;
import org.testcontainers.utility.DockerImageName;
import static org.assertj.core.api.Assertions.assertThat;

class ContainerNetworkIT {
    @Test
    void resolvesAliasOverSharedNetwork() throws Exception {
        Network network = Network.newNetwork();

        GenericContainer<?> web = new GenericContainer<>(
                DockerImageName.parse("nginx:1.27-alpine"))
            .withNetwork(network)
            .withNetworkAliases("web")
            .withExposedPorts(80)
            .waitingFor(Wait.forHttp("/").forPort(80));

        GenericContainer<?> client = new GenericContainer<>(
                DockerImageName.parse("alpine:3.20"))
            .withNetwork(network)
            .withCommand("sh", "-c", "sleep 3600");

        try {
            web.start();
            client.start();

            // Từ JVM host: địa chỉ + cổng host được ánh xạ.
            String hostUrl =
                "http://" + web.getHost() + ":" + web.getMappedPort(80);
            assertThat(hostUrl).startsWith("http://");

            // Từ Alpine container: alias + cổng nội bộ của Nginx.
            Container.ExecResult result = client.execInContainer(
                "sh", "-c", "wget -qO- http://web:80/");

            assertThat(result.getExitCode()).isZero();
            assertThat(result.getStdout()).contains("Welcome to nginx!");
        } finally {
            client.stop();
            web.stop();
            network.close();
        }
    }
}
```

Kết quả PASS chứng minh **DNS alias `web` và HTTP qua cổng nội bộ** hoạt động giữa hai container. Host port có thể thay đổi giữa các lần chạy mà không ảnh hưởng kết nối `web:80`. Đoạn minh họa dùng `wget` sẵn trong Alpine và trang mặc định Nginx; khi thay image, hãy thay endpoint, công cụ và readiness tương ứng.

**Giới hạn:** `Welcome to nginx!` không chứng minh nghiệp vụ đặt hàng, database transaction hay Kafka. Với hệ thống thực, thay Nginx bằng image API cần test và assert các trạng thái nghiệp vụ có thể quan sát.

## 5. Spring Boot chạy trong JVM test: dùng PostgreSQLContainer

Khi JUnit và Spring Boot chạy trên host, cấu hình datasource từ accessor của PostgreSQL container. Không dùng network alias như một hostname trong JVM.

```java
import com.fasterxml.jackson.databind.JsonNode;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import java.util.Map;
import java.util.UUID;
import static org.assertj.core.api.Assertions.assertThat;

@Testcontainers
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class OrderApiPostgresIT {

    @Container
    static final PostgreSQLContainer<?> db =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("orders_it")
            .withUsername("it")
            .withPassword("it");

    @DynamicPropertySource
    static void postgresProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", db::getJdbcUrl);
        registry.add("spring.datasource.username", db::getUsername);
        registry.add("spring.datasource.password", db::getPassword);
    }

    @Autowired TestRestTemplate http;
    @Autowired JdbcTemplate jdbc;

    @Test
    void postOrderPersistsInPostgres() {
        String requestId = UUID.randomUUID().toString();
        var request = Map.of("requestId", requestId,
                             "sku", "BOOK-001", "quantity", 2);
        ResponseEntity<JsonNode> response =
            http.postForEntity("/orders", request, JsonNode.class);

        assertThat(response.getStatusCode()).isEqualTo(HttpStatus.CREATED);
        assertThat(response.getBody()).isNotNull();
        UUID orderId = UUID.fromString(
            response.getBody().path("orderId").asText());

        Integer count = jdbc.queryForObject(
            "SELECT COUNT(*) FROM orders WHERE id = ? AND request_id = ?",
            Integer.class, orderId, requestId);
        assertThat(count).isEqualTo(1);
    }
}
```

**Mã có mục đích minh họa:** ứng dụng cần có `POST /orders`, schema/migration, fixture SKU hợp lệ, dependency JUnit/Spring/JDBC/AssertJ/Testcontainers và container runtime. Nếu ứng dụng gọi Inventory HTTP provider, phải dựng stub tương ứng. Đây là test HTTP → Spring → PostgreSQL thực, chưa chứng minh Kafka hay email.

Spring TestContext lấy `db.getJdbcUrl()` từ container để nối qua **mapped host port**. `RANDOM_PORT` cho phép HTTP server cũng dùng cổng host động; `TestRestTemplate` gửi request tới đúng server. Không hard-code `localhost:5432` hoặc `localhost:8080`.

### Transaction và dữ liệu riêng

Nếu HTTP request chạy ở server thread, transaction nghiệp vụ có thể commit riêng. `@Transactional` gắn trên phương thức test không tự rollback dữ liệu mà HTTP server đã commit. Tạo `requestId` riêng, query theo đúng key và cleanup có phạm vi. Muốn chứng minh rollback order/outbox, cần gây lỗi **trước commit trong cùng database transaction** và kiểm tra trạng thái sau request; không gây lỗi publish Kafka sau commit rồi kỳ vọng DB rollback.

## 6. Khi ứng dụng cũng ở trong container

Nếu Orders API là container chạy cùng network với PostgreSQL, datasource của API container phải sử dụng **network alias + internal port**:

```text
Network: testNetwork
PostgreSQL alias: orders-db
PostgreSQL internal port: 5432
Database: orders_it

SPRING_DATASOURCE_URL=jdbc:postgresql://orders-db:5432/orders_it
SPRING_DATASOURCE_USERNAME=it
SPRING_DATASOURCE_PASSWORD=it
```

Một mảnh cấu hình với Testcontainers:

```java
Network network = Network.newNetwork();

PostgreSQLContainer<?> db =
    new PostgreSQLContainer<>("postgres:16-alpine")
        .withNetwork(network)
        .withNetworkAliases("orders-db")
        .withDatabaseName("orders_it")
        .withUsername("it")
        .withPassword("it");

// app: GenericContainer của image Orders API do dự án cung cấp.
app.withNetwork(network)
   .withExposedPorts(8080)
   .withEnv("SPRING_DATASOURCE_URL",
       "jdbc:postgresql://orders-db:5432/orders_it")
   .withEnv("SPRING_DATASOURCE_USERNAME", "it")
   .withEnv("SPRING_DATASOURCE_PASSWORD", "it");

db.start();
app.start(); // Kèm Wait strategy cho readiness của app thật.
```

Đây là **mảnh cấu hình**, không phải class chạy độc lập: `app` cần được khởi tạo bằng image thật của dự án; sau test phải stop app, DB và close network kể cả khi lỗi. Credential `it` chỉ dành cho ví dụ test.

Phân biệt hai chiều:

- **Test JVM → API container:** `app.getHost()` + `app.getMappedPort(8080)`.
- **API container → DB container:** `orders-db:5432`.

Không mang `db.getJdbcUrl()` của host-side test vào API container khi API đã có một Docker network chung với DB. URL đó chứa host mapping dành cho một vị trí mạng khác.

## 7. HTTP stub container và dịch vụ chạy trên host

### Stub HTTP cũng nằm trong Docker network

Giả sử Orders API container phải gọi Inventory API. Ta có thể thay Inventory bằng HTTP stub container đặt alias `inventory-mock`. Ứng dụng dùng endpoint:

```text
INVENTORY_BASE_URL=http://inventory-mock:8080
```

Điều kiện là **Inventory stub lắng nghe cổng 8080 bên trong container** và nằm cùng network với Orders API. Nếu JVM test cần đăng ký response stub qua HTTP, có thể publish cổng quản trị của stub ra host rồi dùng `getHost()` + `getMappedPort(internalPort)`.

**Cổng động chỉ giải quyết va chạm socket.** Nếu các tests cùng dùng một HTTP stub instance, mapping, request journal và trạng thái kịch bản vẫn có thể nhiễm chéo. Hãy có stub riêng hoặc cơ chế reset/điều phối phù hợp, đồng thời assert request theo correlation ID.

### Container cần gọi service trên host

Đây là hướng ngược lại: một container cần gọi HTTP stub/server **đang chạy trên JVM hoặc máy host**. `localhost` bên trong container không phải localhost của host; tùy nền tảng, `host.docker.internal` cũng không có tính khả dụng như nhau.

Trong cấu hình Testcontainers Java hỗ trợ, có thể expose host port cho container:

```java
// hostStub đã start và đã bind một cổng động trên host.
int hostPort = hostStub.port();
Testcontainers.exposeHostPorts(hostPort);

// Container client được start sau bước expose host port.
String urlForContainer =
    "http://host.testcontainers.internal:" + hostPort;
```

Đây là đoạn cấu hình minh họa: `hostStub` là HTTP server do test quản lý; cần import `org.testcontainers.Testcontainers`. Đảm bảo service host đã lắng nghe và cơ chế host-port exposure được môi trường Docker/CI hỗ trợ trước khi container client bắt đầu dùng URL. Không dùng cách này nếu cả server và client đã có thể nối trực tiếp qua một Docker network chung.

### Ma trận kết nối theo nơi client chạy

| Client | Server | Endpoint nên dùng |
|---|---|---|
| JVM test trên host | PostgreSQL container | `db.getJdbcUrl()` |
| JVM test trên host | API/HTTP stub container | `getHost()` + `getMappedPort(...)` |
| API container | PostgreSQL container cùng network | `orders-db:5432` |
| API container | Inventory stub container cùng network | `inventory-mock:8080` |
| API container | HTTP stub chạy trên host | Cơ chế expose host port đã cấu hình |
| JVM test trên host | Spring Boot server trong cùng JVM | `TestRestTemplate` hoặc cổng thực qua `@LocalServerPort` |

Khi kết nối thất bại, **đầu tiên xác định vị trí của client**, sau đó mới chọn hostname và port. Không thể áp dụng một URL duy nhất cho mọi hướng kết nối.

## 8. Kafka: network alias không tự giải quyết advertised listeners

Kafka client kết nối tới **bootstrap server** để lấy metadata broker. Metadata chứa địa chỉ mà client dùng cho các kết nối tiếp theo. Nếu broker advertise một hostname chỉ phân giải được **trong network Docker** nhưng client chạy **trên host**, hoặc ngược lại, client có thể kết nối bootstrap ban đầu rồi thất bại ở bước truy cập broker.

```mermaid
sequenceDiagram
    participant C as Kafka client
    participant B as Bootstrap listener
    participant M as Broker qua địa chỉ advertise
    C->>B: Kết nối bootstrap
    B-->>C: Metadata: hostname/port broker
    C->>M: Kết nối theo metadata
    Note over C,M: Địa chỉ advertise phải reachable từ vị trí client
```

Vì vậy:

- **Spring Boot chạy trên host:** dùng bootstrap URL do class Kafka của Testcontainers trả về, ví dụ accessor `getBootstrapServers()` phù hợp module/version; không tự hard-code `localhost:9092`.
- **Ứng dụng nằm trong Docker network:** cần listener/advertised listener mà app container có thể truy cập. Alias `kafka` không tự sửa metadata được broker quảng bá.
- **Cả host và container đều là clients:** phải thiết kế listener/configuration cho cả hai vị trí mạng, hoặc dùng cơ chế hỗ trợ sẵn của module Testcontainers phù hợp.
- **Test messaging:** đường kết nối đúng vẫn chưa chứng minh consumer xử lý event; phải kiểm tra topic, serializer, consumer group, offset, retry và tác dụng phụ cuối.

Khi thấy `UnknownHostException` ở hostname Kafka broker dù bootstrap URL trông đúng, kiểm tra **nội dung advertised listeners và vị trí thực của client** trước khi chỉ tăng timeout.

## 9. Readiness và thứ tự khởi động dependency

Container đã ở trạng thái `running` không nhất thiết có nghĩa ứng dụng đã sẵn sàng: PostgreSQL có thể đang khởi tạo, migration chưa chạy; HTTP service chưa bind socket; Kafka topic/listener chưa sẵn sàng.

Testcontainers hỗ trợ **wait strategy**. Với một HTTP image có endpoint `/`:

```java
GenericContainer<?> web = new GenericContainer<>(
        DockerImageName.parse("nginx:1.27-alpine"))
    .withExposedPorts(80)
    .waitingFor(Wait.forHttp("/").forPort(80));
```

Nếu image ứng dụng Spring Boot thật có endpoint health:

```java
// Chỉ đúng khi ứng dụng có /actuator/health ở cổng 8080.
app.waitingFor(Wait.forHttp("/actuator/health").forPort(8080));
```

Chọn health endpoint có ý nghĩa với ứng dụng; đừng lấy một URL ngẫu nhiên rồi giả định đó là readiness. PostgreSQLContainer có startup checks của loại DB, nhưng **migration do ứng dụng áp dụng** có thể cần thời gian bổ sung trước khi request nghiệp vụ được gửi.

### Trình tự hợp lý cho DB + app

1. Tạo `Network` và cấu hình container, alias, environment variables.
2. Start PostgreSQL; xác nhận readiness.
3. Start Orders API container đã cấu hình `orders-db:5432`; đợi API ready.
4. Từ test JVM, đọc `app.getHost()` và `app.getMappedPort(8080)`, gửi HTTP thật.
5. Assert HTTP response và trạng thái DB/event theo ranh giới được kiểm tra.
6. Stop app trước, DB sau; đóng network trong khối cleanup chạy cả khi test fail.

Các dependency **độc lập** có thể khởi động song song để rút ngắn CI, nhưng phải xác nhận readiness trước khi sử dụng. Đừng lạm dụng `Thread.sleep(5000)` vì máy local và runner CI khác tốc độ.

### Với kết quả bất đồng bộ

Một publisher có thể phát event sau khi HTTP response đã trả về. Dùng polling có timeout, chẳng hạn Awaitility:

```java
await().atMost(Duration.ofSeconds(15)).untilAsserted(() -> {
    assertThat(notificationRepository.countByEventId(eventId))
        .isEqualTo(1L);
});
```

Đoạn trên giả định Kafka, listener, repository và fixture tương ứng đã tồn tại. `15` giây chỉ là giới hạn minh họa; cần hiệu chỉnh theo CI và chính sách hệ thống. Khi hết timeout phải thất bại rõ ràng, kèm event/correlation ID để chẩn đoán. Muốn chứng minh chống xử lý lặp, phải bảo đảm **lần giao lại thực sự được xử lý hoặc từ chối** rồi mới kiểm tra side effect không tăng.

## 10. Network isolation khác data isolation

Hai integration suites có thể dùng **hai Docker networks riêng** và cùng alias `orders-db`; DNS không xung đột. Tuy nhiên chúng vẫn có thể kết nối tới **cùng một dịch vụ ngoài hoặc database chung**, nên tình trạng tranh dữ liệu vẫn có thể xảy ra.

| Tài nguyên | Cách cô lập | Điều cần tránh |
|---|---|---|
| Docker network | `Network.newNetwork()` theo class/suite | Đặt alias trùng trong cùng mạng ngoài chủ đích |
| Host port | Mapped port động | Fixed host port khi chạy CI song song |
| PostgreSQL | Container/schema riêng hoặc row theo `requestId` | `TRUNCATE` bảng dùng chung khi các test chạy song song |
| HTTP stub | Stub instance riêng hoặc reset có điều phối | Reset mappings khi test khác đang gửi request |
| Kafka | Topic/group theo suite khi cần; `eventId` riêng | Dùng chung group của các tests độc lập |
| Local files | JUnit `@TempDir` | Hard-code `/tmp/...` hay `C:\temp\...` |
| Redis/object storage | Prefix hoặc namespace riêng | `FLUSHALL` hoặc xóa toàn bộ bucket chung |

Khi kiểm tra idempotency, **hai request trong cùng một scenario** phải dùng cùng khóa; **các scenario khác nhau** cần khóa riêng. Khi kiểm tra Kafka redelivery, cùng event phải giữ nguyên `eventId`, trong khi những event độc lập cần ID khác.

### Spring TestContext cache và Testcontainers lifecycle

`static @Container` của JUnit Testcontainers thường sống theo test class; Spring TestContext có thể **cache application context** giữa nhiều classes. Nếu context cũ còn giữ datasource URL của container đã dừng, test tiếp theo có thể thất bại bằng `Connection refused`.

Hãy chọn vòng đời container cùng với context/suite, hoặc bảo đảm context không được reuse khi dependency đã dừng. `@DirtiesContext` có thể giúp đóng context trong trường hợp cụ thể, nhưng dùng cho mọi class sẽ làm tăng thời gian khởi động. Khi thay đổi network/port giữa classes, cần kiểm tra Spring có thực sự tạo context với cấu hình mới hay không.

### Transaction của test không dọn được mọi dữ liệu

`@Transactional` trên một test method có thể rollback thao tác repository trong **test thread**. Nhưng request HTTP gửi tới server khác thread có thể commit transaction riêng. Rollback test thread **không xóa dữ liệu server đã commit**. Với integration test HTTP, sử dụng correlation ID riêng, cleanup theo key, hoặc hủy schema/container riêng sau suite.

## 11. Bảng chẩn đoán khi container không kết nối được

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| `getMappedPort` lỗi trước startup | Container chưa start | Chỉ đọc cổng sau `start()` |
| Host JVM gọi `orders-db:5432` bị unknown host | Docker alias không được phân giải trên host | Dùng `db.getJdbcUrl()` hoặc mapped host address |
| App container gọi `localhost:5432` bị refused | `localhost` là chính app container | Dùng `orders-db:5432` và network chung |
| App container gọi alias bị unknown host | Alias sai, chưa join network hoặc sai phạm vi DNS | Kiểm tra `withNetwork`, `withNetworkAliases` |
| Host gọi `localhost:5432` không vào Testcontainers DB | Host port khác 5432 | Dùng accessor của container |
| Kafka bootstrap được nhưng broker metadata lỗi | Advertised listener không reachable từ client | Kiểm tra listener theo vị trí host/container |
| Kết nối tới DB thành công nhưng query lỗi | Migration/fixture chưa sẵn sàng | Đợi initialization và schema readiness |
| Test chạy riêng PASS, song song FAIL | Fixed port, shared topic/group, cleanup rộng | Namespace riêng, cổng động, key riêng |
| CI/Windows khác local | Docker host, file path, runtime policy khác nhau | `getHost()`, mapped port và log môi trường thay vì đoán |

### Quy trình debug bảy bước

1. **Client đang ở đâu?** JVM host, Orders app container, worker container hay một dịch vụ bên ngoài?
2. **Server đang ở đâu?** Host, container cùng network hay dependency ngoài?
3. **Port đúng thuộc lớp nào?** Host mapped port hay cổng nội bộ?
4. **Tên đúng thuộc DNS nào?** Testcontainers host address hay Docker network alias?
5. **Dependency đã sẵn sàng chưa?** Socket, health, migration, listener, schema/topic.
6. **Giao thức/hợp đồng có đúng không?** HTTP auth, URL, TLS, Kafka listener, request mapping.
7. **Dữ liệu có độc lập không?** Correlation key, topic/group, transaction/cleanup và test song song.

Khi fail, log hostname, mapped/internal port, alias, container ID rút gọn và request/event ID. Không log password, token hay secret. Đây là thông tin quan sát để xác định lỗi, không phải yêu cầu tạo thêm file metadata.

## 12. Thực hành: thiết kế topology cho Orders API

**Bối cảnh:** một suite kiểm thử đặt hàng có Orders API container, PostgreSQL container, Inventory HTTP stub container và Kafka container. JVM test gửi `POST /orders` vào Orders API. API lưu order/outbox; publisher phát `OrderCreated`, consumer tạo bản ghi thông báo.

### Nhiệm vụ

1. Vẽ đường kết nối **JVM → API container** và **API container → PostgreSQL/Inventory**. Mỗi mũi tên phải phân loại mapped port hoặc alias/internal port.
2. Tạo Docker network riêng, đặt `orders-db` và `inventory-mock` cho hai dependency. Giải thích vì sao JVM không thể mặc định dùng `orders-db:5432`.
3. Bổ sung Kafka và xác định bootstrap URL cho host JVM và listener nội bộ cho app container. Giải thích vì sao `withNetworkAliases("kafka")` chưa giải quyết tất cả vấn đề advertised listeners.
4. Xác định startup/readiness, quy trình cleanup container trước network và cơ chế thu thập log khi fail.
5. Chạy hai scenario song song với `requestId`/`eventId` riêng. Trong scenario idempotency, giữ nguyên ID qua lần gửi lại; không chia sẻ ID với scenario khác.
6. Phân tích ba lỗi: app dùng `localhost:5432`, JVM dùng Docker alias, Kafka trả metadata không reachable. Nêu triệu chứng và cách sửa.

### Bảng kết nối tham khảo

| Nguồn | Đích | Endpoint | Bằng chứng quan sát |
|---|---|---|---|
| JVM host | Orders API container | `app.getHost()` + `app.getMappedPort(8080)` | HTTP response theo hợp đồng |
| Orders API container | PostgreSQL | `orders-db:5432` | Row order/outbox sau commit |
| Orders API container | Inventory stub | `inventory-mock:8080` | Stub nhận đúng request |
| JVM host | PostgreSQL container | `db.getJdbcUrl()` | Query trạng thái của scenario |
| App container | Kafka container | Listener nội bộ được advertise phù hợp | Publish event đúng schema |
| JVM host | Kafka container | Bootstrap URL mà Testcontainers cung cấp | Host-side test producer kết nối đúng |

**Tiêu chí đạt:** endpoint được chọn theo **vị trí thực của client**, readiness và vòng đời được giải thích rõ, assertion gắn với kết quả nghiệp vụ và dữ liệu riêng. Đổi một fixed port sang fixed port khác không được xem là cơ chế cô lập.

## 13. Checklist trước khi đưa Testcontainers networking vào CI

- [ ] Đã xác định client/server nào chạy trên host và container nào chạy trong Docker.
- [ ] Host-side client dùng `getHost()`/`getMappedPort()` hoặc accessor chuyên dụng của container.
- [ ] Container-to-container client dùng alias + internal port trong network chung.
- [ ] Network và aliases được khai báo rõ; không trùng tên ngoài chủ đích.
- [ ] Chỉ đọc mapped port sau khi container đã start.
- [ ] Spring Boot trong JVM dùng `db.getJdbcUrl()`; app trong container dùng JDBC URL theo alias.
- [ ] Kafka bootstrap và advertised listeners phù hợp với **vị trí từng client**.
- [ ] Startup order và readiness được kiểm soát; không dựa vào sleep cố định.
- [ ] Fixture, row, topic/group và request/event ID đủ cô lập khi chạy song song.
- [ ] Spring context caching không tái dùng endpoint của container đã dừng.
- [ ] Đóng container rồi network ngay cả khi assertion fail; cleanup chỉ chạm dữ liệu sở hữu.
- [ ] Log đủ thông tin kết nối/correlation để chẩn đoán mà không lộ secret.
- [ ] Test assert side effect thực ở ranh giới cần kiểm chứng, không chỉ khẳng định container đang chạy.

**Ghi nhớ:** **Dynamic port** giải quyết đường kết nối **host ↔ container**; **network alias** hỗ trợ đường kết nối **container ↔ container** trong cùng Docker network. Với Testcontainers, hãy chọn endpoint theo nơi client chạy, đợi dependency thật sự sẵn sàng và cô lập dữ liệu cho từng scenario. Những điều kiện đó giúp kiểm tra API, database, messaging và phụ thuộc ngoài với hạ tầng thật mà vẫn ổn định trong CI.
