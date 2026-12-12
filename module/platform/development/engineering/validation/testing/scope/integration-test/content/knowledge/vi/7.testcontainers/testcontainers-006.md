# Wait strategy, health check và thời điểm dependency sẵn sàng

## 1. “Container đã chạy” chưa có nghĩa “có thể bắt đầu test”

Một integration test có thể thất bại dù logic nghiệp vụ hoàn toàn đúng: JUnit gửi HTTP request khi server còn khởi động; Spring DataSource mở kết nối trước lúc PostgreSQL nhận JDBC; producer gửi message khi broker vừa mở TCP port nhưng chưa sẵn sàng xử lý metadata; hoặc consumer chưa được assign partition lúc test phát sự kiện. Các lỗi này thường xuất hiện không ổn định ở CI vì tốc độ máy, network và lịch khởi động thay đổi.

Trong chương **Testcontainers** của module `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`, mục tiêu là kiểm chứng tương tác thật giữa **API, service, database, messaging và dependency bên ngoài**, sử dụng **JUnit 5, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu** để có bộ test tái lập được. Vì vậy, câu hỏi “khi nào bắt đầu scenario?” phải được trả lời bằng **điều kiện readiness có thể quan sát**, thay vì suy đoán dựa trên số giây chờ.

Cần phân biệt bốn thời điểm:

1. **Container đã được tạo và đang chạy:** Docker báo trạng thái `running`; process có thể chưa bind port.
2. **Giao thức cơ bản đã tiếp nhận kết nối:** cổng TCP mở hoặc HTTP endpoint phản hồi; nghiệp vụ bên trong có thể chưa sẵn sàng.
3. **Dependency đã ready theo hợp đồng test:** kiểm tra thích hợp với loại dịch vụ thành công, như kết nối SQL được, HTTP readiness trả kết quả đạt, broker trả metadata và topic đã sẵn sàng.
4. **Kịch bản đạt kết quả cuối:** sau khi test kích hoạt hành vi, row DB, HTTP response hoặc projection của consumer có giá trị kỳ vọng. Đây là **assertion nghiệp vụ**, khác với bước đợi startup.

Một test đáng tin cậy cần có **cửa kiểm tra readiness trước Act** và **assertion sau Act**. Wait strategy giúp qua cửa thứ nhất; nó không thay thế được cửa thứ hai.

### Kết quả học tập

Sau bài này, người học có thể:

- Diễn giải sự khác nhau giữa `running`, `listening`, `healthy`, `ready` và “scenario đã hoàn thành”.
- Chọn `Wait.forListeningPort()`, `Wait.forHttp()`, `Wait.forHealthcheck()` hoặc `Wait.forLogMessage()` đúng mục đích và biết giới hạn của từng loại.
- Hiểu vai trò của Docker `HEALTHCHECK`, liveness/readiness probe và startup timeout.
- Tích hợp PostgreSQL Testcontainers với Spring `@DynamicPropertySource`, để bài test HTTP bắt đầu trên dependency đã khởi động.
- Thiết kế sự sẵn sàng bổ sung cho Kafka topic, consumer subscription, fixture và các xử lý bất đồng bộ.
- Chẩn đoán race condition khi khởi động và quản lý timeout, lifecycle, log trên CI.

## 2. Các lớp sẵn sàng trong một bài test tích hợp

Giả sử ứng dụng nhận `POST /api/orders`, ghi đơn vào PostgreSQL, phát `OrderCreated` đến Kafka rồi consumer tạo bảng `order_projection`.

```mermaid
flowchart TD
    A["Docker available"] --> B["PostgreSQL/Kafka container running"]
    B --> C["Dependency service ready"]
    C --> D["Spring context + migrations ready"]
    D --> E["Kafka topic + listener ready"]
    E --> F["Given: fixture committed"]
    F --> G["When: POST /api/orders"]
    G --> H["Then: HTTP + DB assertions"]
    H --> I["Then: Awaitility waits for projection"]
```

Các bước này có thể xảy ra đồng thời trong quá trình khởi động thực tế. Sơ đồ mô tả **điều kiện cần được đảm bảo trước khi chuyển bước**, không bắt buộc tạo mỗi điều kiện thành một lệnh ngủ hoặc một công đoạn CI riêng.

| Mức tín hiệu | Tín hiệu quan sát | Tín hiệu đó chứng minh | Tín hiệu đó **chưa** chứng minh |
|---|---|---|---|
| Docker/container | Docker trả `running` | Process container chưa bị dừng tại thời điểm kiểm tra | Port mở hoặc service đã ready. |
| TCP | Kết nối cổng thành công | Một endpoint đã nhận TCP connection | Protocol handshake, authentication, SQL/message operation thành công. |
| HTTP | `GET /health` trả status mong đợi | Endpoint đã xử lý một HTTP request | Mọi dependency và nghiệp vụ đã sẵn sàng, trừ khi endpoint kiểm tra chúng rõ ràng. |
| Docker health | `State.Health.Status == healthy` | Command trong `HEALTHCHECK` đã đạt ngưỡng cấu hình | Health check bao phủ đúng các rủi ro của scenario. |
| Database | JDBC kết nối và `SELECT 1` được | Session DB có thể chạy truy vấn đơn giản | Migration hoàn tất, đúng schema/permissions, business query hợp lệ. |
| Broker | Kafka client lấy metadata cluster được | Broker có thể xử lý một phần protocol request | Topic cần dùng có sẵn, consumer đã assign partition, message đã xử lý. |
| Application | Spring context đã khởi tạo | Các bean/startup hooks cần thiết đã chạy đến mức framework coi là hoàn tất | Mọi luồng async, downstream và fixture của scenario đều ready. |
| Outcome | DB/event/projection khớp assertion | Hành vi cụ thể đã xảy ra trong điều kiện test | Mọi trường hợp lỗi hoặc vận hành production đều đúng. |

**Một quy tắc đọc log:** “container started” là **sự kiện lifecycle**, “dependency ready” là **một điều kiện chức năng**, còn “test passed” là **kết luận dựa trên assertion**. Không thay thế ba khái niệm này cho nhau.

## 3. Wait strategy của Testcontainers làm gì?

Testcontainers Java quản lý container và có cơ chế **chờ trước khi hoàn tất lệnh start**. Với `GenericContainer`, mặc định thường sử dụng điều kiện listening-port đối với các port được expose; các module chuyên biệt như `PostgreSQLContainer` có logic startup/readiness phù hợp với công nghệ tương ứng. Khi cần một điều kiện khác, chỉ định `waitingFor(...)`.

Một cách diễn đạt thực tế:

```text
JUnit/Testcontainers extension
       |
       v
create/start container
       |
       v
wait strategy checks expected condition
       |
       +-- not satisfied before timeout --> startup failure, collect logs
       |
       +-- satisfied --> test setup may continue
                              |
                              v
                  Spring context / fixture / scenario
```

### 3.1. `Wait.forListeningPort()`: cổng có nhận kết nối chưa?

```java
import java.time.Duration;
import org.testcontainers.containers.GenericContainer;
import org.testcontainers.containers.wait.strategy.Wait;
import org.testcontainers.utility.DockerImageName;

GenericContainer<?> upstream = new GenericContainer<>(
    DockerImageName.parse("nginx:1.27-alpine")
)
    .withExposedPorts(80)
    .waitingFor(
        Wait.forListeningPort()
            .withStartupTimeout(Duration.ofSeconds(60))
    );
```

Ví dụ dùng Nginx như một **container minh họa cho port readiness**, không đại diện cho payment/inventory API của ứng dụng. `withExposedPorts(80)` cho phép Testcontainers công bố port trong container và ánh xạ động ra host. Khi dùng HTTP client từ JVM, lấy `upstream.getHost()` và `upstream.getMappedPort(80)` **sau khi start**, không tự giả định host port 80.

Listening-port check là một kiểm tra kết nối cơ bản. Với dịch vụ cần nhiều bước startup sau khi bind port, đây có thể là điều kiện quá yếu. Ví dụ server mở port 8080 trước khi migration và downstream connection hoàn tất.

### 3.2. `Wait.forHttp()`: chờ endpoint cụ thể

```java
GenericContainer<?> web = new GenericContainer<>(
    DockerImageName.parse("nginx:1.27-alpine")
)
    .withExposedPorts(80)
    .waitingFor(
        Wait.forHttp("/")
            .forPort(80)
            .forStatusCode(200)
            .withStartupTimeout(Duration.ofSeconds(60))
    );
```

`forPort(80)` chỉ **port trong container** đã expose, không phải host port ngẫu nhiên. Với image ứng dụng cung cấp endpoint readiness được định nghĩa rõ, thay đường dẫn `/` bằng endpoint ấy, chẳng hạn `/actuator/health/readiness`.

**Giới hạn:** root page trả `200 OK` chỉ cho biết web server phục vụ trang. Một reverse proxy có thể trả 200 dù service nghiệp vụ hoặc DB chưa ready. Nên kiểm tra endpoint readiness phản ánh chính xác điều kiện cần cho scenario; đồng thời không biến health check thành một bài kiểm thử nghiệp vụ đầy đủ.

### 3.3. `Wait.forHealthcheck()`: chờ trạng thái health của Docker

```java
container.waitingFor(
    Wait.forHealthcheck()
        .withStartupTimeout(Duration.ofSeconds(90))
);
```

Điều kiện này phù hợp **khi image/container thực sự được cấu hình Docker `HEALTHCHECK`**. Docker lặp lệnh kiểm tra và cập nhật trạng thái health; Testcontainers chờ đến `healthy`. Nếu image không định nghĩa health check, không nên coi `Wait.forHealthcheck()` là một giải pháp mặc định có thể hoạt động; hãy cấu hình health check hoặc dùng wait strategy khác.

### 3.4. `Wait.forLogMessage()`: tín hiệu từ log

```java
container.waitingFor(
    Wait.forLogMessage(".*Ready to accept connections.*\\n", 1)
        .withStartupTimeout(Duration.ofSeconds(60))
);
```

Ví dụ regex minh họa: chỉ dùng nếu log của đúng image/phiên bản thực sự có thông điệp đó. Log message không phải một hợp đồng giao thức ổn định: câu chữ có thể đổi theo version, có thể in sớm hơn lúc dependency ready hoặc bị in lặp. Chỉ dùng khi service không có endpoint/protocol probe đáng tin hơn; nếu có thể, xác minh thêm khả năng thực thi lệnh hoặc request cần thiết.

### 3.5. So sánh các strategy

| Strategy | Hợp với tình huống | Điểm mạnh | Rủi ro cần kiểm soát |
|---|---|---|---|
| `Wait.forListeningPort()` | TCP service đơn giản, bước chờ tối thiểu | Ít phụ thuộc app implementation | Có thể pass trước khi protocol/DB/subsystem ready. |
| `Wait.forHttp(path)` | HTTP server có health/readiness endpoint | Kiểm tra HTTP được phục vụ và status | Endpoint có thể không đại diện readiness thực; auth/TLS/redirect cần cấu hình tương ứng. |
| `Wait.forHealthcheck()` | Image có Docker HEALTHCHECK chất lượng | Chờ health theo logic Docker/image | Healthcheck có thể thiếu, quá yếu hoặc cấu hình không tương thích. |
| `Wait.forLogMessage()` | Dependency chỉ phát tín hiệu startup qua log | Thực dụng với một số service | Dễ phụ thuộc message và thời điểm log; không kiểm tra transaction/protocol. |
| Strategy có sẵn của module | PostgreSQL/Kafka hoặc module chuyên dụng | Thường phù hợp protocol và lifecycle engine | Vẫn cần kiểm tra schema/topic/fixture của scenario sau startup. |

**Quan trọng:** không tự thay strategy có sẵn của `PostgreSQLContainer` bằng listening port đơn giản chỉ để làm test khởi động nhanh hơn. Strategy mới có thể yếu hơn điều kiện module đã xây dựng.

## 4. Docker HEALTHCHECK khác gì health endpoint của ứng dụng?

Hai cơ chế thường được nhắc cùng nhau, nhưng có vai trò khác nhau:

- **Health endpoint** là một API/operation của ứng dụng: ví dụ `GET /actuator/health/readiness` hoặc một request gRPC health-check.
- **Docker HEALTHCHECK** là câu lệnh Docker định kỳ chạy **bên trong container** và đánh giá exit code để cập nhật trạng thái `starting`, `healthy` hoặc `unhealthy`.
- `Wait.forHttp()` có thể truy vấn endpoint trực tiếp qua mapped port.
- `Wait.forHealthcheck()` chờ trạng thái Docker phản ánh kết quả healthcheck đã định nghĩa.

Ví dụ **Dockerfile minh họa** cho một ứng dụng Spring Boot có actuator readiness và image đã cài `wget`:

```dockerfile
# Ví dụ này chỉ là phần cấu hình HEALTHCHECK của image ứng dụng.
# Image phải có wget và endpoint readiness phải được bật.
HEALTHCHECK --interval=5s --timeout=2s \
  --start-period=15s --retries=12 \
  CMD wget -q -O /dev/null \
  http://127.0.0.1:8080/actuator/health/readiness || exit 1
```

Nếu HTTP health endpoint trả 200 thì lệnh thoát 0. Docker chỉ đánh dấu container healthy theo quy tắc ngưỡng và chu kỳ healthcheck. **Không suy ra** healthcheck này sẽ kiểm tra DB nếu endpoint chỉ đo trạng thái nội tại của ứng dụng.

### 4.1. Liveness và readiness là hai câu hỏi khác

- **Liveness:** process còn hoạt động hay rơi vào trạng thái hỏng không thể tự phục hồi? Một dependency ngoài tạm thời không sẵn sàng chưa nhất thiết có nghĩa phải restart process.
- **Readiness:** instance hiện có đủ điều kiện nhận công việc mới không? Với integration test, điều này có thể bao gồm việc ứng dụng đã nạp cấu hình, mở listener và các dependency thiết yếu kết nối được.
- **Business outcome:** một order hợp lệ có được tạo đúng và message có được consumer xử lý không? Đây là việc của test assertion, không phải chức năng của liveness probe.

Trong Spring Boot, nhóm actuator `/actuator/health/liveness` và `/actuator/health/readiness` phụ thuộc cấu hình availability/health probes. Khi cần readiness tính cả database hoặc thành phần nào khác, phải **cấu hình health group/indicator thích hợp**, không giả định endpoint mặc định kiểm tra mọi dependency. Chỉ đưa vào readiness những điều kiện thực sự cần để nhận request; một phép kiểm tra quá nặng hoặc phụ thuộc dịch vụ không thiết yếu có thể làm test/startup mong manh.

### 4.2. Readiness test phải có hợp đồng rõ ràng

Hãy diễn đạt “ready” bằng điều kiện mà scenario cần:

```text
Đối với test API ghi đơn:
  PostgreSQL nhận connection và schema/migration đã có.
  Spring HTTP server nhận request hợp lệ.
  Fixture customer cần dùng đã được commit.

Đối với test OrderCreated qua Kafka:
  Kafka broker chấp nhận metadata/produce.
  Topic orders.created đã tồn tại theo cấu hình test.
  Consumer/listener đang hoạt động và đã subscribe/assign phù hợp.
  Projection database nhận ghi và fixture đã commit.
```

Các điều kiện này không nhất thiết đều nằm trong **một** Docker healthcheck. Chúng được đảm bảo qua **nhiều lớp**: wait strategy của container, Spring bootstrap/migration, fixture setup và test-specific gate.

## 5. Thời điểm dependency ready: database, HTTP, broker và phụ thuộc ngoài

### 5.1. PostgreSQL: mở TCP chưa đủ

Khi dùng `PostgreSQLContainer`, Testcontainers khởi động engine PostgreSQL với logic startup phù hợp. Sau đó Spring Boot cần cấu hình JDBC URL động và thực thi migration. Đường readiness tối thiểu cho một test lưu order thường là:

1. Container PostgreSQL khởi động thành công theo lifecycle Testcontainers.
2. DataSource Spring kết nối được với URL và credentials của container.
3. Migration Flyway/Liquibase đã chạy thành công trong context.
4. Fixture đầu vào được seed đúng schema, commit nếu luồng xử lý ở transaction khác.
5. Test gửi request, rồi **assert kết quả nghiệp vụ** bằng query DB.

`SELECT 1` từ JDBC là một phép **smoke probe** để xác nhận connection có thể dùng; nó không chứng minh bảng `orders` đã tồn tại hoặc schema mapping đúng. Những kiểm tra đó cần migration status/probe có chủ đích và assertion ở kịch bản tương ứng.

### 5.2. HTTP service: endpoint trả 200 có ý nghĩa gì?

Một provider giả lập như WireMock có thể đã nhận HTTP nhưng **chưa đăng ký mapping** cần cho scenario. Khi đó wait strategy HTTP thành công nhưng POST nghiệp vụ nhận 404 từ stub.

Cần tách:

- **Server ready:** WireMock/stub server chấp nhận request.
- **Test fixture ready:** mapping và response đã được cấu hình.
- **Scenario result:** ứng dụng gửi đúng path, method, headers và xử lý response đúng.

Nếu dùng HTTP stub server, cấu hình stub **trước khi kích hoạt scenario** và kiểm tra request journal sau khi chạy. Không kết luận provider thật hoạt động đúng chỉ vì stub trả 200.

### 5.3. Kafka: broker ready chưa đồng nghĩa consumer ready

Kafka có nhiều tầng:

| Mốc | Cần xác nhận | Tác hại nếu bỏ qua |
|---|---|---|
| Broker startup | Testcontainers đã khởi động broker và client kết nối được | Producer fail khi lấy metadata/kết nối. |
| Topic setup | Topic tồn tại, partitions/config phù hợp | Produce fail hoặc phụ thuộc auto-create ngoài ý muốn. |
| Producer readiness | Client có bootstrap servers đúng và có thể gửi vào topic | Timeout hoặc lỗi metadata do URL cấu hình sai. |
| Consumer readiness | Listener đã start, subscribe và được assign partition khi cần | Test gửi message sớm rồi observer bỏ lỡ hoặc assertion chạy quá sớm. |
| Event processing | Consumer nhận đúng record, commit/update projection | Test pass trên broker nhưng nghiệp vụ consumer sai. |

Với Kafka Testcontainers, endpoint lấy bằng `kafka.getBootstrapServers()`. Việc broker đã khởi động **không tự tạo topic theo hợp đồng test** và cũng không đảm bảo listener Spring đã có assignment. Có thể dùng Kafka `AdminClient` kiểm tra broker/topic, chờ listener được giao partition bằng cơ chế thích hợp của thư viện đang dùng, rồi phát event. Nếu một consumer probe độc lập cần đọc record ngay từ đầu, phải thiết lập `group.id` và offset strategy rõ ràng, chờ assignment trước khi gửi event để tránh mất dấu do timing.

**Bất đồng bộ sau Act là chuyện khác:** dù listener đã ready, message vẫn cần thời gian xử lý; phải dùng Awaitility hoặc phép chờ có điều kiện tương đương để kiểm tra **outcome**.

### 5.4. RabbitMQ và các messaging dependency khác

Với RabbitMQ, port AMQP mở là điều kiện yếu; cần kết nối bằng client, xác minh exchange/queue/binding đã tạo và listener bắt đầu consume trước khi gửi message nếu scenario đòi hỏi. Sau đó chờ kết quả tiêu thụ, ack hoặc row đích theo mục tiêu test. Tương tự, với Redis có thể dùng `PING` rồi kiểm tra key/stream consumer group; probe cần phản ánh giao thức của dependency đang được kiểm tra.

## 6. Ví dụ JUnit 5, Spring TestContext và PostgreSQL Testcontainers

Giả sử ứng dụng Spring Boot có `POST /api/orders`, trả HTTP `201 Created` với `id` và `requestId`, đồng thời lưu `orders(id, request_id, sku, quantity)` bằng JPA/JDBC. Mục tiêu là đảm bảo database sẵn sàng **trước khi chạy request**, rồi khẳng định tương tác HTTP–service–database đúng.

Đoạn code sau là **mẫu minh họa**, chỉ chạy được khi ứng dụng có controller, migration, DTO/hợp đồng như mô tả. Phụ thuộc test cần JUnit Jupiter, Spring Boot Test, AssertJ, Testcontainers PostgreSQL/JUnit integration và Docker. Sử dụng Java 17+ và PostgreSQL image đã pin cho tính tái lập.

```java
import java.util.UUID;

import org.junit.jupiter.api.AfterEach;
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

import static org.assertj.core.api.Assertions.assertThat;

@Testcontainers
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class OrderReadinessIT {

    // Module PostgreSQL của Testcontainers quản lý startup/readiness.
    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("orders_it");

    // Property supplier được Spring đọc khi cấu hình DataSource.
    @DynamicPropertySource
    static void databaseProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired TestRestTemplate http;
    @Autowired JdbcTemplate jdbc;

    private String createdRequestId;

    @Test
    void validOrder_isPersistedAfterHttpRequest() {
        String requestId = "it-" + UUID.randomUUID();
        createdRequestId = requestId;

        // Smoke probe tùy chọn: JDBC đã chạy được truy vấn.
        Integer ping = jdbc.queryForObject("SELECT 1", Integer.class);
        assertThat(ping).isEqualTo(1);

        // Khi HTTP request được gửi, Spring context đã bootstrap.
        var command = new CreateOrderRequest(requestId, "SKU-42", 2);
        ResponseEntity<OrderResponse> response =
            http.postForEntity("/api/orders", command, OrderResponse.class);

        // Outcome assertion: không thay bằng wait strategy.
        assertThat(response.getStatusCode())
            .isEqualTo(HttpStatus.CREATED);
        assertThat(response.getBody()).isNotNull();
        assertThat(response.getBody().requestId()).isEqualTo(requestId);

        Long orderId = response.getBody().id();
        assertThat(orderId).isNotNull();

        Long matchingRows = jdbc.queryForObject(
            """
            SELECT COUNT(*)
            FROM orders
            WHERE id = ? AND request_id = ?
              AND sku = ? AND quantity = ?
            """,
            Long.class, orderId, requestId, "SKU-42", 2
        );
        assertThat(matchingRows).isEqualTo(1L);
    }

    @AfterEach
    void cleanup() {
        // Ví dụ giả định không có bảng con hoặc công việc async.
        if (createdRequestId != null) {
            jdbc.update(
                "DELETE FROM orders WHERE request_id = ?",
                createdRequestId
            );
        }
    }

    record CreateOrderRequest(String requestId, String sku, int quantity) {}
    record OrderResponse(Long id, String requestId) {}
}
```

### 6.1. Điều gì được bảo đảm bởi từng tầng?

- `@Testcontainers`/`@Container`: JUnit extension quản lý vòng đời PostgreSQL container cho class test; trước khi test chạy, container phải hoàn thành startup theo module.
- `@DynamicPropertySource`: Spring TestContext nhận JDBC URL/username/password tương ứng với instance container. Dùng dynamic properties thay vì `localhost:5432` cố định.
- Spring context bootstrap: controller, service và datasource được khởi tạo; migration thường chạy ở bước khởi tạo nếu ứng dụng bật Flyway/Liquibase.
- `SELECT 1`: kiểm tra connection DB tại thời điểm test method đang thực thi. Đây chỉ là một **probe môi trường**.
- HTTP request và DB assertion: xác nhận cụ thể rằng API tạo order và row tương ứng tồn tại sau response.

Không đưa `@Transactional` lên phương thức test HTTP rồi kỳ vọng rollback sẽ dọn dữ liệu ở luồng server. Transaction request chạy độc lập; dùng cleanup theo ID hoặc database/schema cô lập. Nếu có consumer Kafka ghi dữ liệu trễ, cần chờ nó hoàn tất hoặc cô lập/dọn tài nguyên sau khi luồng async kết thúc.

### 6.2. Nếu dùng Spring Boot service connections

Các dự án Spring Boot hỗ trợ `@ServiceConnection` (Spring Boot 3.1+ cùng integration Testcontainers thích hợp) có thể nhận thông tin kết nối từ container qua `ConnectionDetails`, giảm cấu hình `@DynamicPropertySource` thủ công. Đây là **cách cấu hình kết nối**, không thay thế readiness hay assertion nghiệp vụ. Chọn một cơ chế phù hợp với phiên bản Spring Boot và test architecture; tránh khai báo hai nguồn cấu hình mâu thuẫn.

### 6.3. Có nên thêm `Wait.forHttp()` vào PostgreSQL container?

Không, vì PostgreSQL là dịch vụ database dùng protocol riêng, không cung cấp HTTP readiness theo mặc định. Hãy ưu tiên strategy có sẵn của `PostgreSQLContainer` và xác minh bằng JDBC/migration/fixture nếu cần. Chọn wait strategy theo **giao thức mà dependency thực sự cung cấp**, không gán HTTP health endpoint cho mọi container.

## 7. Bài test có cả PostgreSQL và Kafka: thứ tự nào mới an toàn?

Trong hệ thống tạo đơn và phát `OrderCreated`:

```mermaid
sequenceDiagram
    participant J as JUnit
    participant P as PostgreSQL
    participant K as Kafka
    participant A as Spring App
    participant C as Consumer

    J->>P: Start container, wait DB readiness
    J->>K: Start container, wait broker readiness
    J->>A: Spring context + datasource + Kafka config
    A->>P: Apply migrations
    A->>K: Ensure topic/listener initialized
    J->>A: Prepare/commit fixture
    J->>A: POST /api/orders
    A->>P: Commit order (and outbox if used)
    A->>K: Publish OrderCreated
    K->>C: Deliver record
    C->>P: Commit projection
    loop Poll until deadline
        J->>P: Read projection by requestId
    end
    J->>J: Assert final status and mapped fields
```

Đây là **trình tự phụ thuộc logic**, không có nghĩa JUnit phải tự thực hiện tất cả các bước bằng các lệnh chờ riêng nếu framework đã đảm bảo điều kiện. Tuy nhiên phải xác định rõ từng giả định:

- Database ready trước khi Spring khởi tạo datasource và migrations.
- Broker ready trước khi client Kafka thực hiện bước cần broker.
- Topic/listener configuration sẵn sàng trước khi scenario gửi message.
- Fixture DB đã commit trước khi HTTP server/consumer ở luồng khác cần đọc.
- Test chờ **hành vi cuối** bằng predicate cụ thể, không chỉ chờ broker start.

### 7.1. Chờ kết quả consumer bằng Awaitility

```java
String requestId = "it-" + UUID.randomUUID();

// Giả định HTTP test đã tạo đơn với requestId này.

await()
    .atMost(Duration.ofSeconds(20))
    .pollInterval(Duration.ofMillis(200))
    .untilAsserted(() -> {
        Long count = jdbc.queryForObject(
            """
            SELECT COUNT(*)
            FROM order_projection
            WHERE request_id = ? AND status = ?
            """,
            Long.class, requestId, "CREATED"
        );
        assertThat(count).isEqualTo(1L);
    });
```

Đoạn trên minh họa cách đợi **business outcome sau Act**, không phải một Testcontainers startup strategy. Khi hết deadline, `ConditionTimeoutException` có thể đến từ producer, serializer, topic, listener, transaction hoặc assertion/probe sai; đừng vội tăng timeout rồi gán lỗi là “Kafka khởi động chậm”.

### 7.2. Khi nào kiểm tra listener được assign?

Một Kafka broker ready vẫn có thể chưa có consumer. Nếu test tạo consumer **độc lập** để trực tiếp quan sát record, cần chọn group ID riêng, cấu hình offset strategy đúng và chờ partition assignment hoàn tất **trước khi** phát record. Nếu chỉ kiểm tra side effect của consumer Spring, hãy bảo đảm listener đã start, topic đã có và kiểm tra bằng điều kiện cuối; chỉ thêm kiểm tra assignment tường minh khi race tại startup là rủi ro thực tế.

## 8. Startup timeout, request timeout và outcome timeout

Các timeout có **nhiệm vụ khác nhau**. Không nên điều chỉnh một con số để chữa mọi loại lỗi.

| Loại timeout | Đặt ở đâu | Bảo vệ điều gì | Khi hết hạn điều tra |
|---|---|---|---|
| **Container startup** | `waitingFor(...withStartupTimeout(...))` | Giới hạn thời gian service đạt điều kiện startup | Image, logs, wait strategy, CPU/disk, port. |
| **Spring bootstrap** | CI/JUnit hoặc cơ chế startup thích hợp | Context, migration, listener không treo vô hạn | Bean/config, datasource, schema, Kafka client. |
| **HTTP connect** | HTTP client | TCP connection không chờ vô hạn | Host/port, server readiness, DNS/network. |
| **HTTP read** | HTTP client | Server không xử lý response vô hạn | Handler, transaction, downstream latency. |
| **Async outcome** | Awaitility/condition polling | Consumer/eventual consistency phải đạt trạng thái cuối | Broker record, consumer failure, DB state, predicate. |
| **Tổng suite** | CI job deadline | Không để pipeline chiếm runner vô hạn | Timeline để xác định giai đoạn hết ngân sách. |

Các giá trị `60s` cho HTTP container startup và `20s` cho projection trong ví dụ là **minh họa**, không phải SLA chung. Chọn dựa vào thời gian khởi động đo được, tài nguyên CI và kỳ vọng của hệ thống. Timeout quá ngắn gây fail giả; timeout quá dài khiến lỗi rõ ràng bị phát hiện muộn.

### 8.1. Chờ điều kiện, tránh `Thread.sleep(...)`

Mẫu dễ flake:

```java
postgres.start();
Thread.sleep(5000);
sendOrder();
```

Nếu PostgreSQL ready sau 1 giây thì test mất 4 giây không cần thiết; nếu CI cần 8 giây thì test vẫn fail. Testcontainers module/wait strategy sẽ chờ theo điều kiện phù hợp. Với xử lý async sau Act, dùng Awaitility để lặp assertion đến deadline. Đây là hai lớp chờ **khác thời điểm và mục tiêu**.

### 8.2. Retry có phải là wait strategy không?

Retry có thể là cách triển khai một **readiness probe có giới hạn**: kiểm tra đến khi thành công hoặc hết deadline. Nhưng retry toàn bộ test sau khi thất bại không phải là readiness đúng nghĩa, vì nó có thể:

- Gửi lặp side effect tạo order hoặc payment.
- Để lại dữ liệu và message từ lần trước.
- Che race condition ở product/consumer.
- Biến bài test flaky thành “pass on retry” mà chưa sửa nguyên nhân.

Nếu retry cả test để điều tra, cần lưu kết quả lần fail đầu và đảm bảo kịch bản idempotent hoặc isolation đúng. Không coi retry tự động là phương pháp xác nhận dependency ready.

## 9. Sai lầm phổ biến khi chọn wait strategy

### 9.1. Chỉ chờ port mở rồi gửi request nghiệp vụ

Một service có thể bind port trước khi migration, scheduler hoặc consumer hoàn tất. Sử dụng HTTP readiness endpoint/operation thực tế hơn khi cần; nếu không có, kết hợp port check với một probe API/JDBC có hạn.

### 9.2. Tin vào trang `/` trả 200

Gateway hoặc Nginx có thể trả status tốt dù downstream API chưa được kết nối. Phải biết endpoint có kiểm tra dependency quan trọng hay không. Nếu không, HTTP wait chỉ xác nhận web process.

### 9.3. Coi Docker HEALTHCHECK là thước đo mọi nghiệp vụ

Health check chỉ thực thi lệnh mà image cấu hình. Nếu chỉ chạy `ps` hoặc ping local, trạng thái `healthy` không chứng minh PostgreSQL migrations, Kafka topic hay toàn bộ pipeline đã ready. Cần thêm application-level conditions khi có lý do.

### 9.4. Dùng log message không bền

Regex quá rộng có thể khớp thông điệp “starting...”, regex quá hẹp có thể fail khi image đổi version. Log có thể xuất hiện trước khi service bắt đầu xử lý request. Ưu tiên giao thức/health probe; pin image và ghi nhận log khi buộc phải dùng.

### 9.5. Lẫn container port và mapped host port

Trong `Wait.forHttp(...).forPort(8080)`, số 8080 là port dịch vụ **bên trong container**. Khi JVM client gọi dịch vụ qua host, dùng `container.getHost()` và `container.getMappedPort(8080)` sau startup. Hard-code `localhost:8080` dễ xung đột hoặc sai trong CI chạy Docker remote.

### 9.6. Chờ Kafka ready nhưng topic/consumer chưa tồn tại

Broker có thể hoàn tất startup trước khi application tạo topic hoặc listener join group. Phải cấp phát topic đúng và kiểm tra subscription/assignment nếu kịch bản cần; message đã gửi vào broker không đồng nghĩa consumer xử lý xong.

### 9.7. Cho rằng readiness được duy trì mãi sau khi `start()` pass

Wait strategy chỉ kiểm tra một điều kiện **ở thời điểm startup**. Container có thể crash, mất kết nối hoặc chuyển `unhealthy` giữa scenario. Khi có lỗi trong Act/Assert, kiểm tra trạng thái hiện tại, exit code, application logs và network; đừng khẳng định dependency luôn ready vì từng pass wait.

### 9.8. Dùng container class lifecycle nhưng tái sử dụng Spring context cũ

`@Container` static thường có vòng đời theo test class; Spring TestContext có context cache riêng. Một context được tái dùng sau khi container của class trước đã stop có thể giữ JDBC/Kafka endpoint không còn tồn tại. Thiết kế vòng đời container/context nhất quán, không dựa vào startup sleep để chữa endpoint đã chết.

### 9.9. Tạo fixture chưa commit rồi đợi consumer nhìn thấy

Fixture được ghi trong transaction của luồng JUnit chưa commit có thể vô hình với HTTP server/consumer ở luồng khác. Dù dependency healthy, test vẫn timeout. Cần commit tiền điều kiện tại đúng điểm, hoặc seed bằng cơ chế fixture phù hợp; phân biệt rõ transaction của test với transaction request/consumer.

## 10. Chẩn đoán lỗi readiness và lỗi tích hợp sản phẩm

Đừng gắn mọi `Connection refused` hoặc `ConditionTimeoutException` với “hạ tầng chưa sẵn sàng”. Hãy xác định **lỗi xảy ra trước hay sau readiness gate**, rồi đối chiếu bằng chứng.

| Triệu chứng | Khả năng và nguyên nhân | Việc kiểm tra tiếp |
|---|---|---|
| Testcontainers không truy cập Docker | Runner/permission/daemon không đáp ứng điều kiện provision | Docker endpoint, image pull, runner, logs. |
| Container running nhưng HTTP wait timeout | Endpoint chưa ready, sai path/port, app crash hoặc status không được chấp nhận | Container logs, mapped port, HTTP status, startup timeout. |
| `Wait.forHealthcheck()` timeout | Image không có HEALTHCHECK hoặc command luôn thất bại | Docker health config, health logs, lệnh probe có tồn tại không. |
| PostgreSQL ready nhưng Flyway fail | Migration/schema/cấu hình có thể sai | Root cause SQL, version schema, DataSource URL và profile. |
| HTTP wait pass nhưng request trả 500 | Application/transaction/downstream có lỗi, hoặc health check quá yếu | Server stack trace, request ID, readiness contract. |
| Kafka container start pass nhưng producer timeout | Bootstrap config, topic/metadata/network hoặc broker lỗi sau startup | `getBootstrapServers()`, topic, producer logs và broker state. |
| Topic có nhưng test consumer không thấy record | Consumer assignment/offset, record chưa publish hoặc sai topic/group | AdminClient, consumer group, partition/offset và publish log. |
| Projection không xuất hiện trong deadline | Consumer chưa xử lý, transaction chưa commit hoặc query probe sai | EventId, listener logs, DB transaction, predicate. |
| Chạy riêng pass, chạy suite fail | Context cache/container lifecycle, fixture trùng hoặc parallel race | Vòng đời class/suite, topic/group, requestId và cleanup. |

### Mẫu báo cáo sự cố có bằng chứng

```text
TEST: OrderCreatedIT.validOrderReachesProjection
PHASE: async outcome (sau khi HTTP response)
CONTAINERS: PostgreSQL started/ready; Kafka started/ready
SPRING: context và migration thành công
ACT: POST /api/orders -> HTTP 201; orderId=9321
DATABASE: orders row đúng requestId=it-91a3
ASYNC: projection không thấy sau 20 giây
EVIDENCE NEEDED: outbox event, topic/partition/offset,
                 consumer assignment, deserialization logs
CLASSIFICATION: chưa đủ bằng chứng để quy cho startup/consumer
NEXT STEP: kiểm tra record Kafka và lỗi listener theo eventId
```

Nếu container chưa start được, scenario **chưa cung cấp bằng chứng về nghiệp vụ sản phẩm**. Nếu container đã ready, request chạy và assertion nghiệp vụ sai, điều tra sản phẩm/fixture/probe theo đường dữ liệu. Đừng chữa lỗi migration bằng cách tăng startup timeout, cũng đừng chữa broker chưa ready bằng cách sửa logic service.

## 11. Chiến lược CI để không phụ thuộc tốc độ máy

### 11.1. Chuẩn bị môi trường

- Runner có Docker/Testcontainers được hỗ trợ, đủ quyền, RAM, disk và network cho image cần dùng.
- Image/tag được chọn có chủ đích, hạn chế phụ thuộc mutable `latest`.
- Dependency test được tạo từ cấu hình rõ ràng; tránh dùng service chia sẻ ngoài CI khi cần tính tái lập.
- Container endpoint được truyền động qua `@DynamicPropertySource` hoặc cơ chế service connection phù hợp.

### 11.2. Đặt điều kiện readiness đúng lớp

- Dùng strategy/module có sẵn của database/broker khi đáp ứng yêu cầu.
- Dùng HTTP readiness endpoint thể hiện điều kiện cần thiết của ứng dụng, không chỉ trang chủ.
- Chỉ dùng `Wait.forHealthcheck()` khi image có HEALTHCHECK được kiểm chứng.
- Tạo topic, mapping stub và fixture **trước** khi Act.
- Khi cần quan sát message trực tiếp, chuẩn bị consumer và assignment trước khi phát record.
- Đặt deadline hữu hạn với log đủ để phân biệt readiness timeout và outcome timeout.

### 11.3. Tách setup khỏi assertion nghiệp vụ

```text
SETUP / READINESS:
  Start container -> wait for usable dependency
  Start Spring context + migrations
  Create topic / register HTTP stub / commit fixture

ACT:
  Send HTTP request or message

ASSERT:
  HTTP response, DB row, broker record, projection final

TEARDOWN:
  Cleanup by unique ID, close probes, stop resources at proper scope
```

Nếu kết quả `setup` thất bại, JUnit report nên giữ nguyên startup exception và container logs; không giả lập response thành công. Nếu `assert` thất bại, cần chỉ ra **expected và actual** tại ranh giới sản phẩm.

### 11.4. Log tối thiểu cần giữ

Lưu test ID, image/tag, container lifecycle, wait strategy đang dùng, thời gian startup, HTTP status, database migration result, Kafka topic/group, eventId/requestId và lỗi cuối. Che passwords, tokens và thông tin nhạy cảm trong environment variables hoặc payload. Tại CI, chỉ ghi những quan sát giúp điều tra; không dump toàn bộ log khi test pass.

## 12. Thực hành: sửa ba kịch bản khởi động không ổn định

**Bối cảnh:** một suite đặt hàng dùng Spring Boot, PostgreSQL Testcontainers, Kafka Testcontainers và HTTP stub cho shipping API.

### Kịch bản A — Port đã mở nhưng migration chưa xong

Test dùng `GenericContainer` cho ứng dụng, chờ `Wait.forListeningPort()` rồi lập tức gọi `POST /api/orders`. CI đôi khi trả `503` vì schema chưa sẵn sàng.

**Yêu cầu:** xác định readiness yếu ở đâu, đề xuất một endpoint readiness kiểm tra bootstrap/migration đã hoàn tất, và giữ assertion `POST == 201` riêng khỏi wait strategy.

**Hướng giải:** port-open chỉ xác nhận TCP. Cần `Wait.forHttp("/actuator/health/readiness")` nếu endpoint phản ánh đủ điều kiện nhận request, hoặc một probe tương đương đã được thiết kế. Sau đó vẫn gửi POST và assert HTTP/DB. Không dùng `Thread.sleep(30000)`.

### Kịch bản B — Kafka đã start nhưng không có projection

Broker Testcontainers đã ready; test publish `OrderCreated` rồi tức thì query `order_projection`. Trên laptop thường pass, CI fail.

**Yêu cầu:** phân biệt broker readiness, topic/listener readiness và outcome; sửa cách chờ.

**Hướng giải:** xác minh topic và listener sẵn sàng nếu cần, sử dụng `requestId/eventId` riêng và Awaitility chờ row projection đúng nội dung. Nếu vẫn timeout, kiểm tra producer record, consumer group và DB commit; không suy ra broker lỗi chỉ từ projection chưa xuất hiện.

### Kịch bản C — Docker HEALTHCHECK không hoạt động

Test chuyển từ `Wait.forHttp("/ready")` sang `Wait.forHealthcheck()` vì muốn dùng “health” nhưng image không khai báo HEALTHCHECK. Container đang chạy và HTTP `/ready` trả 200, song startup luôn timeout.

**Yêu cầu:** nêu nguyên nhân và hai cách sửa có thể kiểm chứng.

**Hướng giải:** `Wait.forHealthcheck()` cần Docker HEALTHCHECK được cấu hình. Một cách là giữ `Wait.forHttp("/ready")` nếu endpoint là readiness thực; cách khác là thêm Docker HEALTHCHECK sử dụng probe đáng tin (có công cụ bên trong image), kiểm tra trạng thái Docker healthy rồi mới dùng `Wait.forHealthcheck()`.

### Bài tập thiết kế nâng cao

Cho luồng `POST /orders` → PostgreSQL → Kafka → consumer, hãy viết **readiness contract** gồm các trường:

| Mục | Ví dụ câu trả lời |
|---|---|
| Dependency | PostgreSQL, Kafka, application HTTP server |
| Điều kiện sẵn sàng | JDBC connection; broker metadata; API readiness |
| Ai cung cấp điều kiện? | Testcontainers module; Spring TestContext; app endpoint |
| Timeout và quan sát lỗi | Startup timeout; container log; bean/migration error |
| Fixture trước Act | Customer đã commit; topic đã tạo; listener ready |
| Điều kiện kết quả sau Act | HTTP 201, row orders đúng, projection CREATED |
| Async deadline | Awaitility theo `requestId`, không sleep cố định |
| Cleanup | Xóa/isolating dữ liệu theo ID; chờ consumer hoàn tất trước teardown |

Giải thích vì sao `SELECT 1`, HTTP 200 readiness và Kafka cluster metadata đều có thể pass nhưng test vẫn fail do mapping JSON hoặc transaction nghiệp vụ. Điều này cho thấy **readiness là tiền điều kiện kiểm thử, còn correctness là mục tiêu kiểm thử**.

## 13. Checklist review trước khi merge integration test

- [ ] Có nêu rõ dependency nào chạy thật bằng Testcontainers và dependency nào được thay thế?
- [ ] Mỗi container có wait strategy phù hợp với giao thức và version/image được dùng?
- [ ] Có phân biệt container running, port listening, Docker healthy và app ready?
- [ ] `Wait.forHealthcheck()` chỉ dùng khi image có HEALTHCHECK?
- [ ] HTTP readiness endpoint kiểm tra đúng điều kiện test cần, không nhầm liveness với readiness?
- [ ] Database đã ready, migration hoàn thành và fixture commit trước khi request cần dữ liệu?
- [ ] Kafka topic, consumer group và assignment được xử lý phù hợp với mục tiêu test?
- [ ] Không dùng `Thread.sleep` cố định hoặc retry toàn bài test để che race?
- [ ] Startup timeout, HTTP timeout và async outcome timeout được đặt đúng lớp?
- [ ] Khi test qua HTTP thật, không dựa vào rollback của transaction JUnit để dọn dữ liệu server?
- [ ] Có xử lý các trường hợp context cache dùng lại endpoint của container đã dừng?
- [ ] Kết quả nghiệp vụ được assert độc lập với các phép kiểm tra readiness?
- [ ] Nếu fail trên CI, report có container logs, readiness outcome, error gốc và requestId/eventId?
- [ ] Test có thể chạy riêng, chạy cùng suite và chạy song song khi được cấu hình cho phép?

## 14. Câu hỏi tự kiểm tra

**1. `container.isRunning() == true` có đảm bảo SQL query chạy được không?** Không. Process đang chạy chưa có nghĩa PostgreSQL nhận connection hoặc schema đã sẵn sàng.

**2. `Wait.forListeningPort()` và `Wait.forHttp()` khác nhau thế nào?** Một bên xác nhận khả năng tiếp nhận TCP; bên kia gửi HTTP request tới endpoint và kiểm tra response theo điều kiện đã đặt.

**3. Khi nào `Wait.forHealthcheck()` thích hợp?** Khi Docker image/container có HEALTHCHECK được thiết kế đúng và kết quả healthy phản ánh điều kiện readiness mà test yêu cầu.

**4. Tại sao Spring Actuator liveness `UP` không bảo đảm database đã sẵn sàng?** Liveness đo khả năng process còn sống; các dependency thiết yếu thuộc readiness khi đã cấu hình phù hợp, còn SQL nghiệp vụ cần assertion riêng.

**5. PostgreSQL container đã ready, tại sao test vẫn fail `relation "orders" does not exist`?** Vì engine readiness không đồng nghĩa migrations/schema đã được tạo. Cần điều tra migration/profile/schema, không tăng startup timeout vô điều kiện.

**6. Kafka broker đã ready nhưng projection trống có chứng minh Kafka hỏng không?** Không. Có thể topic chưa có, listener chưa ready, producer publish sai, consumer deserialize lỗi, transaction chưa commit hoặc probe đọc sai DB.

**7. Vì sao không đặt mọi loại timeout thành 120 giây?** Mỗi timeout chặn một giai đoạn khác nhau. Một thời hạn quá dài làm chậm phát hiện lỗi thật, quá ngắn gây fail giả; cần dựa vào readiness contract và số liệu CI.

**8. Vì sao `@Transactional` trên HTTP test không bảo đảm cleanup?** Request xử lý ở luồng server khác với luồng JUnit, thường có transaction độc lập. Dữ liệu đã commit cần được dọn riêng hoặc cô lập.

**9. Sau khi wait strategy pass, container có thể chết không?** Có. Wait strategy chỉ xác minh tại startup; nếu container crash hoặc mất kết nối giữa scenario, cần đọc lại trạng thái và logs.

**Kết luận:** Testcontainers wait strategy và Docker/Spring health check là công cụ **đảm bảo tiền điều kiện sẵn sàng**, không phải chứng minh nghiệp vụ đã đúng. Chọn probe phản ánh giao thức thực, phân biệt các tầng startup–readiness–fixture–outcome, dùng timeout hữu hạn và quan sát hậu quả thật ở HTTP, database hoặc messaging. Khi quản lý vòng đời container, transaction và dữ liệu cô lập một cách rõ ràng, integration test sẽ ổn định hơn trên CI và mỗi lần thất bại cũng dễ xác định nguyên nhân hơn.
