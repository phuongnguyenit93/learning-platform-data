# Kiểm tra readiness thay vì chỉ kiểm tra tiến trình đã khởi động

## 1. Tại sao “đã chạy” chưa chắc “đã sẵn sàng”?

Trong hệ thống dùng Spring Boot, PostgreSQL, Kafka và dịch vụ HTTP bên ngoài, integration test cần thực sự đi qua những ranh giới quan trọng giữa API, service, database và messaging. Vì vậy, bài test chỉ đáng tin cậy khi các thành phần phụ thuộc **đã sẵn sàng thực hiện thao tác mà bài test sẽ yêu cầu**, không đơn thuần là tiến trình hoặc container đã được tạo.

Ví dụ: một pipeline CI vừa khởi động PostgreSQL, Kafka và ứng dụng đặt hàng. Các lệnh kiểm tra tiến trình đều báo thành công, nhưng request `POST /orders` đầu tiên lại thất bại:

- PostgreSQL đã mở cổng 5432 nhưng migration chưa tạo bảng `orders`.
- Kafka broker đã nhận kết nối TCP nhưng topic hoặc metadata chưa sẵn sàng cho producer/consumer.
- JVM Spring Boot đã hoạt động nhưng application context chưa hoàn thành initialization.
- HTTP mock server đã mở cổng nhưng stub cho `POST /shipments` chưa được đăng ký.
- Ứng dụng trả HTTP health `200` ở một endpoint đơn giản nhưng kết nối database đang lỗi.

Lỗi này không nhất thiết nằm ở nghiệp vụ cần kiểm thử; bài test có thể thất bại chỉ vì **trạng thái môi trường tại thời điểm kích hoạt**.

Bài thuộc chương **Môi trường và dependency** của module `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`, hướng tới xây dựng bộ integration test dùng JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu để kiểm tra tương tác thật, chạy ổn định trong CI.

Sau bài học, bạn có thể:

1. Phân biệt `started`, `alive`, `ready` và khả năng hoàn thành một thao tác nghiệp vụ.
2. Xác định readiness cần kiểm tra đối với database, message broker, HTTP stub và ứng dụng Spring.
3. Lựa chọn startup strategy và readiness probe cho Testcontainers.
4. Thiết kế phép chờ có **điều kiện thành công rõ ràng, timeout hữu hạn và chẩn đoán được khi thất bại**.
5. Tránh race condition giữa khởi động hạ tầng, migrations, consumer và thực thi test.
6. Xác định readiness cần thiết cho CI mà không biến readiness check thành bài end-to-end không kiểm soát.

## 2. Bốn trạng thái dễ bị nhầm lẫn

### 2.1. Started — tiến trình đã được tạo

Tiến trình hoặc container có PID, JVM đã khởi chạy, lệnh `docker start` trả về hoặc container có trạng thái `running`. Đây là bằng chứng hệ điều hành đã chạy một tiến trình, **chưa** cho biết application có khả năng xử lý request.

### 2.2. Alive — tiến trình còn hoạt động

*Liveness* trả lời: “Ứng dụng có bị kẹt hoặc rơi vào trạng thái không thể phục hồi, cần khởi động lại không?”

Một liveness probe thường kiểm tra trạng thái nội tại có khả năng phục hồi của tiến trình. Không nên bắt liveness phụ thuộc vào sự sống của mọi hệ thống bên ngoài: khi database chung bị ngắt, việc restart đồng loạt tất cả instance thường không sửa được database và có thể khiến sự cố nặng hơn.

### 2.3. Ready — đã có thể phục vụ loại công việc được yêu cầu

*Readiness* trả lời: “Instance này có nhận loại traffic hoặc công việc dự kiến lúc này được không?”

Một instance có thể **alive nhưng chưa ready**, chẳng hạn đang kết nối database, warm cache hoặc hoàn tất một bước initialization bắt buộc. Với Kubernetes, readiness probe thường quyết định pod có được xem là endpoint sẵn sàng nhận traffic hay không. Readiness không đồng nghĩa toàn bộ chức năng của hệ thống đã được kiểm chứng.

### 2.4. Functional readiness — thao tác tích hợp mục tiêu có thể thực hiện

Đối với integration test, đôi khi cần sâu hơn một health endpoint:

- Database thực sự chạy query hoặc transaction mà bài test cần.
- Schema và migration đủ để repository hoạt động.
- Topic Kafka và serialization đủ để gửi/đọc record.
- HTTP stub đã đăng ký response đúng cho scenario.
- Consumer đã đăng ký và xử lý được message, được xác nhận bằng kết quả nghiệp vụ.

**Functional readiness không phải một thuật ngữ bắt buộc trong framework**, mà là tên gọi ở đây cho “đủ điều kiện thực hiện thao tác cụ thể đang được kiểm tra”.

| Tín hiệu | Chứng minh được | Chưa chứng minh được |
| --- | --- | --- |
| Container `running` | Tiến trình container tồn tại | Ứng dụng đã mở cổng, xác thực, schema, broker routing |
| TCP port mở | Có tiến trình nhận kết nối TCP | Protocol handshake, authorization, query hoặc business operation |
| HTTP `200` từ endpoint đơn giản | Endpoint đó phản hồi | Dependency khác và luồng nghiệp vụ hoạt động |
| Spring liveness `UP` | Trạng thái sống theo probe đã cấu hình | Có thể nhận traffic, database sẵn sàng |
| Spring readiness `UP` | Những điều kiện có trong readiness group đạt | Những dependency không được đưa vào group |
| `SELECT 1` trên PostgreSQL | Có thể kết nối và chạy một câu SQL cơ bản | Bảng nghiệp vụ, migration và constraint đúng |
| Ghi và đọc dữ liệu thử nghiệm | Có thể thực hiện đường dữ liệu cụ thể | Mọi nghiệp vụ khác cũng hoạt động |

Chọn kiểm tra sâu đến đâu phải dựa trên **mục tiêu bài test và rủi ro tích hợp**, không nhất thiết luôn gọi một flow end-to-end đầy đủ.

## 3. Dòng thời gian khởi động thực tế

Một hệ thống thường đi qua nhiều mốc khác nhau:

~~~mermaid
sequenceDiagram
    participant CI as CI/JUnit
    participant DB as PostgreSQL
    participant K as Kafka
    participant APP as Spring Boot

    CI->>DB: Start container
    CI->>K: Start container
    DB-->>CI: Container running
    K-->>CI: TCP port open
    Note over DB,K: Mới hoàn thành tín hiệu ban đầu
    CI->>DB: JDBC connect + SELECT 1
    DB-->>CI: Query thành công
    CI->>K: Query topic metadata
    K-->>CI: Topic/partition sẵn sàng
    CI->>APP: Start application context
    APP->>DB: Flyway/Liquibase migration
    DB-->>APP: Migration hoàn tất
    APP-->>CI: Application ready
    CI->>APP: Gửi request nghiệp vụ
    APP-->>CI: Kết quả cần assert
~~~

Có thể xảy ra các thứ tự khác nhau tùy cấu hình:

- Container started trước khi network service listening.
- Socket listening trước khi user/permissions/topic được khởi tạo.
- Database accepting connections trước khi schema migration chạy.
- Application context đã khởi tạo trước khi consumer group có thể xử lý message đầu tiên.
- Endpoint readiness trả `UP` trong khi các dependency **không được cấu hình vào readiness group**.

Vì vậy cần phân biệt rõ **điều kiện tiên quyết để chạy test** và **kết quả mà chính test phải xác minh**.

## 4. Readiness phải gắn với một hợp đồng cụ thể

Đặt câu hỏi:

> Bài test định thực hiện thao tác gì, phụ thuộc nào bắt buộc phải phục vụ thao tác đó, và tín hiệu nào chứng minh chúng đã đủ sẵn sàng?

Ví dụ:

| Thành phần | Điều kiện quá yếu | Kiểm tra readiness theo nhu cầu | Khi nào cần sâu hơn? |
| --- | --- | --- | --- |
| PostgreSQL | Container running/5432 mở | JDBC connection xác thực thành công và thực thi `SELECT 1` | Query bảng thật hoặc migration version khi test phụ thuộc schema |
| MySQL | `mysqld` đang chạy | Driver kết nối và thực thi query | Kiểm tra collation, isolation, schema/migration liên quan |
| Redis | Cổng 6379 mở | Client xác thực và `PING` thành công | `SET/GET` với prefix riêng nếu test cần khả năng ghi/TTL |
| Kafka | Cổng bootstrap mở | Admin client lấy metadata topic/partition cần dùng | Producer gửi record và test consumer nhận được khi đang kiểm tra messaging |
| RabbitMQ | Management port mở | Client mở connection và channel, exchange/queue cần thiết tồn tại | Publish/consume với routing key và ack thực |
| HTTP stub (WireMock) | Port stub lắng nghe | Stub server trả endpoint quản trị/ready và mapping cho scenario đã được đăng ký | Verify captured request từ application |
| HTTP provider ngoài | DNS resolve hoặc TCP connect | Test contract/sandbox riêng nếu thật sự cần | Giao dịch business cụ thể; tránh phụ thuộc vào Internet cho mọi PR |
| Spring Boot | JVM/process chạy | Application readiness state phù hợp hoặc HTTP readiness probe | Gửi request tích hợp của tính năng cần bảo vệ |
| Background consumer | Thread/listener đã được tạo | Subscription/consumer group sẵn sàng khi protocol hỗ trợ | Publish event thử và quan sát state sau xử lý |
| Migration | Migration tool đã bắt đầu | Schema version hoặc bảng liên quan đã đạt điều kiện | Chạy query/repository với schema thực |

Không đặt một readiness probe có side effect lớn (chẳng hạn tạo đơn hàng thật) vào health endpoint gọi liên tục. Nếu cần xác minh behavior, đặt nó trong **test riêng** với fixture, dữ liệu cô lập và cleanup.

## 5. Ba lớp readiness trong một bộ integration test

### Lớp 1 — Hạ tầng sẵn sàng cho protocol

Tạo được JDBC connection, mở Kafka client, Redis client hoặc HTTP stub connection. Đây là lớp tối thiểu để tránh đụng vào dịch vụ chưa thể nhận request.

### Lớp 2 — Dependency sẵn sàng cho schema/configuration

Đảm bảo những thứ test sẽ dùng đã tồn tại:

- Bảng, index, migration version đã hợp lệ.
- Topic/exchange/queue đã có cấu hình cần thiết.
- Stub mapping đúng request/response được đăng ký.
- Credentials, permission và namespace đã đúng.

### Lớp 3 — Hệ thống đủ sẵn sàng cho scenario

Gửi thao tác thật qua ranh giới định kiểm tra và assert output. Đây là **bài integration test** chứ không chỉ là readiness probe. Ví dụ, gọi API tạo đơn rồi kiểm tra database và outbox, hoặc publish message rồi đợi consumer cập nhật trạng thái.

~~~mermaid
flowchart TD
    S[Start dependency/process] --> P{Protocol ready?}
    P -- Chưa --> W[Poll với deadline và thông tin lỗi]
    W --> P
    P -- Có --> C{Schema/config sẵn sàng?}
    C -- Chưa --> W2[Poll hoặc fail-fast tùy loại lỗi]
    W2 --> C
    C -- Có --> T[Chạy integration scenario]
    T --> A{Kết quả đúng hợp đồng?}
    A -- Có --> OK[Test PASS]
    A -- Không --> FAIL[Test FAIL với log và correlation ID]
~~~

Vòng chờ readiness có **deadline hữu hạn**. Không chờ vô hạn, không che lỗi cấu hình cố định bằng retry không giới hạn. Khi dependency đã ready, bài test vẫn có thể fail vì bug nghiệp vụ; không gộp hai loại lỗi làm một.

## 6. Testcontainers: startup strategy và kiểm tra sẵn sàng

### 6.1. Docker started không phải điểm kết thúc của initialization

Testcontainers có cơ chế *wait strategy* để xác định khi nào container được xem là đã khởi động đủ để dùng:

- `Wait.forListeningPort()`: chờ cổng bên trong container lắng nghe, phù hợp với một số dịch vụ đơn giản.
- `Wait.forLogMessage(regex, times)`: chờ tín hiệu log khởi động cụ thể, cần regex ổn định theo version.
- `Wait.forHttp(path)`: chờ HTTP response đáp ứng điều kiện như status, body hoặc TLS tùy cấu hình.
- `Wait.forHealthcheck()`: dựa trên Docker HEALTHCHECK nếu image có thiết lập hợp lệ.
- Wait strategy mặc định của container chuyên biệt: một số Testcontainers module đã biết tín hiệu khởi động của dịch vụ và phù hợp hơn cách “container running”.

**Lưu ý:** cơ chế wait khi start container và việc kiểm chứng business readiness là hai tầng. Một wait strategy có thể hoàn tất nhưng schema chưa được migrate hoặc broker topic chưa được tạo.

### 6.2. Ví dụ PostgreSQL Testcontainers

Đoạn sau là một test độc lập theo giả định: ứng dụng Spring Boot dùng PostgreSQL, Flyway/Liquibase đã cấu hình tạo bảng `orders` khi Spring context khởi động, và có `POST /api/orders`. Ví dụ dùng JUnit 5, Spring Boot Test, JDBC, AssertJ và Testcontainers.

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.web.servlet.MockMvc;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@SpringBootTest
@AutoConfigureMockMvc
@Testcontainers
class OrderWithPostgresIntegrationTest {

    @Container
    static final PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void databaseProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired JdbcTemplate jdbc;
    @Autowired MockMvc mvc;

    @Test
    void acceptsOrderAfterDatabaseAndSchemaAreReady() throws Exception {
        // Kiểm tra protocol/readiness: JDBC thực hiện query được.
        Integer one = jdbc.queryForObject("SELECT 1", Integer.class);
        assertThat(one).isEqualTo(1);

        // Kiểm tra schema đã có, thay cho việc chỉ nhìn cổng 5432.
        String ordersTable = jdbc.queryForObject(
                "SELECT to_regclass('public.orders')", String.class);
        assertThat(ordersTable).isNotNull();

        // Bài integration test thực sự: kích hoạt API và quan sát DB.
        String id = UUID.randomUUID().toString();
        String json = """
            {
              "clientOrderId": "%s",
              "sku": "BOOK-001",
              "quantity": 1
            }
            """.formatted(id);

        mvc.perform(post("/api/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .content(json))
            .andExpect(status().isCreated());

        Integer count = jdbc.queryForObject(
                "SELECT COUNT(*) FROM orders WHERE client_order_id = ?",
                Integer.class, id);
        assertThat(count).isEqualTo(1);
    }
}
~~~

Đoạn này dùng container thật, Spring context thật và đường HTTP qua `MockMvc`. Nó kiểm tra **database/scheme đã có và API lưu được dữ liệu**. `MockMvc` không sử dụng socket HTTP thật; khi cần kiểm tra network/server, thay bằng `@SpringBootTest(webEnvironment = RANDOM_PORT)` và HTTP client thực.

**Điểm quan trọng về thứ tự:** với `@SpringBootTest`, Spring context phải khởi động thành công trước khi thân phương thức `@Test` chạy. Nếu migration thất bại lúc khởi động context, test sẽ fail **trước khi** vào các assertion `SELECT 1`. Điều này là tín hiệu hữu ích: readiness không đạt vì không thể dựng hệ thống; không nên cố gọi nghiệp vụ khi context lỗi.

Không mặc định thêm `@Transactional` trên test này. Nếu test transaction rollback cuối test, phép đọc cùng transaction có thể quan sát dữ liệu chưa commit; khi kiểm tra hành vi persistence bền vững cần hiểu và tách ranh giới commit.

### 6.3. Bổ sung wait strategy khi dịch vụ có HTTP readiness endpoint

Giả sử có một **dịch vụ phụ thuộc HTTP** (không phải ứng dụng Spring đang được test) exposing `GET /ready`, trả HTTP `200` chỉ khi mọi thành phần bắt buộc của nó sẵn sàng:

~~~java
import java.time.Duration;
import org.testcontainers.containers.GenericContainer;
import org.testcontainers.containers.wait.strategy.Wait;

GenericContainer<?> dependency = new GenericContainer<>("example/service:1.0")
        .withExposedPorts(8080)
        .waitingFor(
                Wait.forHttp("/ready")
                    .forPort(8080)
                    .forStatusCode(200)
                    .withStartupTimeout(Duration.ofSeconds(90))
        );
~~~

Đây là cấu hình minh họa; image `example/service:1.0` chỉ là placeholder, cần thay bằng image thực có endpoint `/ready` và timeout thích hợp. Trong Testcontainers, `forPort(8080)` dùng cổng trong container của service theo wait strategy.

Nếu endpoint chỉ phản hồi `200` trong khi service vẫn chưa khởi tạo schema thì wait strategy đó vẫn quá yếu. Ngược lại, nếu readiness endpoint đủ đúng và ổn định, dùng nó thường rõ ràng hơn việc đoán từ log startup.

### 6.4. Readiness fail phải tạo được tín hiệu dễ chẩn đoán

Khi chờ container hết hạn, lưu ý thông tin cần thu:

- Image/version đang chạy, cấu hình port, tên container và cổng map thực tế.
- Log container, đặc biệt phần khởi tạo database/broker.
- Thông báo chi tiết của wait strategy, bao gồm startup timeout.
- Các biến cấu hình kết nối đã **ẩn secret**, không in password/token trong log.
- Nếu Spring context fail: nguyên nhân ở migration, configuration, bean creation hoặc network client.

Một thông báo “port 5432 unreachable” nên được phân biệt với “relation orders does not exist”, vì cách xử lý hai lỗi khác nhau.

## 7. Spring Boot: readiness probe khác liveness probe

### 7.1. ApplicationAvailability và Spring Boot Actuator

Spring Boot cung cấp các trạng thái availability như `LivenessState` và `ReadinessState`, có thể quan sát qua health probes khi dùng Spring Boot Actuator và cấu hình phù hợp. Với Actuator health probes được bật, các endpoint thường được dùng là:

~~~text
GET /actuator/health/liveness
GET /actuator/health/readiness
~~~

Ứng dụng có thể còn sống nhưng không chấp nhận traffic: `liveness = UP` trong khi `readiness = OUT_OF_SERVICE` (HTTP code tương ứng do mapping status health và cấu hình quyết định).

Một cấu hình minh họa:

~~~yaml
management:
  endpoint:
    health:
      probes:
        enabled: true
  endpoints:
    web:
      exposure:
        include: health
~~~

Để endpoint thực sự truy cập được, Actuator phải có trong dependencies và các cấu hình security/management port/path cũng phải cho phép. Mức trạng thái và HTTP status tùy health group, status mapping và ứng dụng.

### 7.2. Readiness mặc định không tự kiểm tra mọi dependency

Readiness group tiêu chuẩn không đồng nghĩa “đã kiểm tra database, Kafka, Redis, mọi đối tác”. Trong cấu hình thông dụng của Spring Boot, readiness probe phản ánh `readinessState`; các `HealthIndicator` khác **không tự động được thêm vào readiness group**. Do đó:

- `readiness = UP` có thể cùng tồn tại với database unreachable nếu database không thuộc group và ứng dụng chưa báo trạng thái không ready.
- Muốn health readiness phản ánh DB, cần cấu hình health group, viết indicator thích hợp hoặc quản lý readiness state theo chính sách của ứng dụng.
- Không nên thêm mọi dependency ngoài hệ thống vào readiness probe một cách máy móc: một dependency dùng chung bị lỗi có thể khiến nhiều instance bị rút khỏi traffic đồng thời, gây gián đoạn lớn hơn.

Ví dụ thêm database health vào readiness group **chỉ khi database bắt buộc cho loại traffic đó và nhóm vận hành đã cân nhắc hành vi khi DB gặp sự cố**:

~~~yaml
management:
  endpoint:
    health:
      probes:
        enabled: true
      group:
        readiness:
          include: readinessState,db
  endpoints:
    web:
      exposure:
        include: health
~~~

Đây là lựa chọn thiết kế theo yêu cầu nghiệp vụ và chiến lược vận hành, không phải một mặc định bắt buộc. Trong production, có thể cần chính sách suy giảm chức năng (*graceful degradation*) thay vì đánh dấu mọi pod unready khi một dependency tùy chọn mất kết nối.

### 7.3. Ví dụ kiểm tra endpoint readiness qua HTTP thực

Nếu muốn xác nhận một Spring Boot instance thật phản hồi readiness qua HTTP server:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.http.ResponseEntity;

@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class ApplicationReadinessHttpTest {

    @Autowired TestRestTemplate rest;

    @Test
    void readinessEndpointReportsUp() {
        ResponseEntity<String> response = rest.getForEntity(
                "/actuator/health/readiness", String.class);

        assertThat(response.getStatusCode().is2xxSuccessful()).isTrue();
        assertThat(response.getBody()).contains("\"status\":\"UP\"");
    }
}
~~~

Điều kiện chạy: Actuator được cài đặt, probes được bật, endpoint không bị security chặn hoặc test có credentials phù hợp, và response JSON đúng dạng đã cấu hình. Khi API quản trị dùng management port riêng, cách gọi URL cũng phải điều chỉnh.

Test này kiểm tra **hợp đồng readiness endpoint**, chưa chứng minh tất cả business API làm việc. Một ca tạo đơn qua API và đọc database sau commit mới kiểm tra được đường đi nghiệp vụ đó.

## 8. Kubernetes: startup, liveness và readiness không thay thế nhau

Trong môi trường điều phối container, ba loại probe có nhiệm vụ khác nhau:

| Probe | Câu hỏi | Hậu quả khi thất bại |
| --- | --- | --- |
| Startup | Ứng dụng đã hoàn thành pha khởi động cần thiết chưa? | Khi startup probe chưa thành công, Kubernetes trì hoãn liveness/readiness; quá ngưỡng có thể restart container |
| Liveness | Tiến trình có cần được restart không? | Kubernetes có thể restart container |
| Readiness | Pod có sẵn sàng nhận traffic qua Service không? | Endpoint chưa ready bị loại khỏi danh sách endpoint phục vụ traffic |
 
Mẫu Kubernetes dùng Spring Boot Actuator:

~~~yaml
startupProbe:
  httpGet:
    path: /actuator/health/liveness
    port: 8080
  periodSeconds: 5
  failureThreshold: 24

livenessProbe:
  httpGet:
    path: /actuator/health/liveness
    port: 8080
  periodSeconds: 10
  failureThreshold: 3

readinessProbe:
  httpGet:
    path: /actuator/health/readiness
    port: 8080
  periodSeconds: 5
  failureThreshold: 3
~~~

Đây là phần trích minh họa bên trong Kubernetes container spec; thời gian, path, port và security phải điều chỉnh theo ứng dụng. Nếu Actuator chạy ở management port riêng, cần cân nhắc phục vụ health probes trên application port để tránh tình trạng management server ready nhưng application HTTP server không thể nhận request.

**Không coi một probe vượt qua là chứng nhận end-to-end.** Startup/liveness/readiness được thiết kế cho vòng đời và phân phối traffic; integration test vẫn phải assert từng hành vi quan trọng.

## 9. Readiness của messaging: nhận kết nối chưa đủ

### 9.1. Kafka: bootstrap khác topic metadata và consumer processing

Một cổng Kafka mở chỉ chứng minh broker hoặc proxy nhận kết nối. Với integration test của producer/consumer, cần xác nhận thêm:

- Admin client có thể giao tiếp với cluster.
- Topic yêu cầu đã tồn tại; partition và replication phù hợp môi trường test.
- Producer serialize và gửi đúng message vào topic, broker có ack theo cấu hình.
- Consumer deserialize và thực hiện tác động đúng, nếu đây là ranh giới đang kiểm tra.

Ví dụ lấy metadata topic bằng Kafka AdminClient (minh họa logic với client đã cấu hình `bootstrap.servers`):

~~~java
try (AdminClient admin = AdminClient.create(kafkaProperties)) {
    var descriptions = admin.describeTopics(
            java.util.List.of("orders.created"));
    var topic = descriptions.allTopicNames()
            .get(10, TimeUnit.SECONDS)
            .get("orders.created");

    assertThat(topic.partitions()).isNotEmpty();
}
~~~

Trong ví dụ, `kafkaProperties` phải là `Properties` hoặc `Map<String,Object>` hợp lệ cho Kafka client, có địa chỉ broker từ Testcontainers. Imports cho `AdminClient`, `TimeUnit` và AssertJ phải có trong lớp dùng code. Metadata thành công cho thấy topic sẵn sàng ở mức quản trị, **chưa chứng minh** consumer listener đã xử lý.

Nếu test yêu cầu consumer xử lý sự kiện, dùng thao tác nghiệp vụ và chờ trạng thái cuối:

~~~java
kafkaTemplate.send(
        "payments.captured", eventId, event
).get(5, TimeUnit.SECONDS); // Producer ack, chưa phải consumer done.

await()
    .atMost(Duration.ofSeconds(15))
    .pollInterval(Duration.ofMillis(200))
    .untilAsserted(() ->
        assertThat(orderProbe.statusOf(orderId)).isEqualTo("PAID"));
~~~

`await()` thuộc Awaitility. Đây là đoạn mô phỏng nằm trong scenario có fixture `orderId`, `eventId` và event đã định nghĩa, không phải một lớp JUnit độc lập.

### 9.2. Consumer group và startup race

Khi test gửi message ngay sau khi Kafka container đã ready, consumer có thể chưa được gán partition hoặc chưa subscribe thành công. Tùy semantics offset/reset và topic, record có thể được đọc muộn hoặc bị bỏ qua.

Cách giảm rủi ro:

- Đảm bảo topic được tạo trước khi producer/consumer sử dụng.
- Khi thực sự cần, đợi listener container đã start và có partition assignment bằng cơ chế của Spring Kafka (chẳng hạn truy vấn listener container/assignment).
- Dùng consumer group và offset strategy rõ ràng, không phụ thuộc vào test trước.
- Với bài test consumer, khởi tạo fixture đã commit, publish event có ID riêng, rồi chờ output nghiệp vụ có deadline.
- Không đặt `Thread.sleep(5000)` như điều kiện readiness cố định.

Nếu test nhằm kiểm tra việc consumer subscribe và xử lý message, **bản thân cơ chế chờ assignment cũng là một điều kiện tiền đề**, còn việc state chuyển đúng mới là assertion nghiệp vụ.

### 9.3. RabbitMQ và Redis

Với RabbitMQ, mở được TCP chưa chứng minh exchange/queue/binding tồn tại. Readiness có thể cần mở channel và kiểm tra queue/exchange tương ứng, sau đó thực hiện publish/consume trong test chuyên biệt.

Với Redis, `PING` giúp xác nhận protocol và authentication, nhưng không đảm bảo test có quyền ghi. Nếu bài test yêu cầu cache write, có thể ghi/đọc một key có prefix riêng kèm TTL và dọn key; đây là kiểm chứng functional ở phạm vi test, tránh `FLUSHALL` trên Redis dùng chung.

## 10. HTTP stub và dịch vụ bên ngoài: “port ready” chưa đủ mapping

Một integration test với HTTP client thật và WireMock có thể tổ chức như sau:

~~~mermaid
sequenceDiagram
    participant T as JUnit test
    participant W as WireMock
    participant A as Spring application
    participant D as Database

    T->>W: Start stub server
    W-->>T: Listening
    T->>W: Register POST /shipments mapping
    W-->>T: Mapping registered
    T->>A: Trigger create shipment
    A->>W: POST /shipments
    W-->>A: 201 + tracking code
    A->>D: Save tracking code
    T->>W: Verify captured request
    T->>D: Assert shipment state
~~~

Vấn đề ở đây là **readiness cho scenario**: WireMock đã chạy chưa đủ, mapping response phải được đăng ký trước khi app gửi request.

Tổ chức hợp lý:

1. Dựng stub server với port phù hợp.
2. Đăng ký mapping trong `@BeforeEach` hoặc bước `Given`.
3. Gửi request qua HTTP client thật của ứng dụng.
4. Assert captured request và kết quả lưu lại.
5. Reset mappings/request journal đúng phạm vi trước test kế tiếp.

Khi các test chạy song song, cấp stub server riêng hoặc chọn phương pháp cô lập request/namespace. Nếu nhiều test reset cùng một WireMock server, chúng có thể xóa mapping và journal của nhau dù server luôn “ready”.

Với provider thực, tránh để mọi PR phụ thuộc Internet hay sandbox không ổn định. Khi mục tiêu là hợp đồng của client, stub có kiểm soát thường phù hợp hơn. Dành bài kiểm thử riêng cho khả năng tương thích với hệ thống đối tác thật.

## 11. Chờ có điều kiện: polling thay vì sleep cố định

### 11.1. Vấn đề với `Thread.sleep`

Ví dụ:

~~~java
Thread.sleep(5000);
assertThat(orderProbe.statusOf(orderId)).isEqualTo("PAID");
~~~

Đoạn này có hai khuyết điểm:

- Nếu consumer xử lý xong sau 100 ms thì bài test vẫn phí gần 5 giây.
- Nếu CI quá tải và consumer cần hơn 5 giây thì bài test fail dù sản phẩm đúng.

Một `sleep` cố định không hề hỏi “hệ thống đã ready chưa?”.

### 11.2. Cấu trúc của polling đúng

Một cơ chế polling ổn định cần:

- **Điều kiện có thể kiểm tra:** ví dụ JDBC `SELECT 1`, topic metadata tồn tại, order `status = PAID`.
- **Timeout tổng:** deadline hữu hạn, phù hợp với startup hoặc operation.
- **Khoảng poll:** đủ để tránh gây tải thừa nhưng phản hồi nhanh.
- **Phân loại lỗi:** retry lỗi tạm thời (connection refused lúc startup); fail sớm với cấu hình bất hợp lệ, thiếu credentials hoặc migration sai.
- **Thông tin khi timeout:** dependency, endpoint, ID của test, thời gian, last observed state và log cần thiết.

Ví dụ Awaitility chờ một trạng thái bất đồng bộ:

~~~java
await()
    .atMost(Duration.ofSeconds(15))
    .pollInterval(Duration.ofMillis(250))
    .untilAsserted(() -> {
        String status = orderProbe.statusOf(orderId);
        assertThat(status)
            .as("order %s must become PAID", orderId)
            .isEqualTo("PAID");
    });
~~~

Nếu trạng thái không đạt, Awaitility kết thúc bằng timeout/condition failure, không treo vô thời hạn. Đối với lỗi cấu hình rõ ràng như `authentication failed` hay schema migration fail, cần xem xét fail-fast thay vì retry để chờ một lỗi không thể tự hết.

### 11.3. Startup timeout khác operation timeout

Không dùng cùng một timeout cho mọi bước:

| Thao tác | Loại timeout | Ví dụ cách thiết kế |
| --- | --- | --- |
| Khởi động PostgreSQL container | Startup timeout | Giới hạn startup ở wait strategy/Testcontainers |
| Spring context + migration | Context/build timeout | CI job timeout và startup logs; fail nếu migration lỗi |
| Đợi Kafka metadata | Bounded readiness timeout | AdminClient future có deadline |
| API trả response | HTTP client timeout | Connection + response timeout |
| Consumer cập nhật order | Business convergence timeout | Awaitility polling DB theo ID |
| Toàn CI job | Job timeout | Giới hạn cuối cùng, kèm artifacts khi thất bại |

Timeout cần được đo trên CI và điều chỉnh theo tài nguyên thực tế. Timeout rất lớn không giúp ổn định nếu nguyên nhân là startup race hay phụ thuộc sai.

## 12. Readiness và fixture phải được thiết kế cùng nhau

Có ba thời điểm tạo dữ liệu cần phân biệt:

1. **Khởi tạo hạ tầng:** database/broker/container được mở.
2. **Chuẩn bị schema/config:** migration, topic, queue, HTTP mapping, namespace sẵn sàng.
3. **Tạo fixture của scenario:** order `PENDING`, event ID, payment ID hoặc dữ liệu giả định riêng.

Nếu fixture được insert trước khi migration hoàn thành, lỗi “table not found” không nói lên chất lượng nghiệp vụ. Nếu fixture đã commit sau khi consumer bắt đầu xử lý, consumer có thể đọc trước khi row sẵn sàng.

Một chuỗi chuẩn cho consumer test:

~~~text
Start PostgreSQL + Kafka
→ Wait protocol readiness
→ Migrate schema, ensure topic
→ Start Spring listener/consumer
→ Create and COMMIT pending order fixture
→ Publish PaymentCaptured event (unique eventId)
→ Await order state = PAID
→ Assert idempotency/correlation
→ Cleanup test-owned resources
~~~

Đối với HTTP API test, không cần cố tình insert order fixture qua SQL nếu chính việc tạo order là hành vi cần kiểm tra; API phải là điểm kích hoạt chính. Readiness chỉ tạo điều kiện để bài test chạy đúng môi trường.

### 12.1. Transaction giữa test và application

Với Spring-managed transaction:

- `@Transactional` trên test thường rollback transaction test sau khi chạy, phù hợp một số repository tests.
- Xử lý qua HTTP server thật hoặc Kafka consumer có thể chạy transaction khác; rollback test không tự xóa dữ liệu của server/consumer.
- Khi cần xác nhận “đã commit”, nên đọc bằng kết nối/transaction độc lập sau khi hành vi kết thúc.
- Với logic outbox atomicity, cần test lỗi có kiểm soát để chứng minh cả order và outbox đều rollback.

Readiness database thành công không bảo đảm transaction boundary của scenario đúng. Hai mục tiêu phải được đánh giá riêng.

### 12.2. Cô lập dữ liệu khi test chạy song song

Dùng ID và namespace riêng:

~~~java
String clientOrderId = UUID.randomUUID().toString();
String eventId = UUID.randomUUID().toString();
String redisPrefix = "it:" + UUID.randomUUID() + ":";
~~~

Readiness check nên **ít tác động** tới state nhất có thể. Nếu phải ghi dữ liệu kiểm tra, dùng key/schema riêng, TTL và cleanup. Tránh `TRUNCATE` bảng chung, `FLUSHALL` hoặc reset Kafka offset/topic toàn cục khi test khác đang chạy.

## 13. Tích hợp readiness vào pipeline CI

Một pipeline có thể tổ chức:

~~~mermaid
flowchart TD
    A[CI job starts] --> B[Start Testcontainers dependencies]
    B --> C{Infrastructure readiness?}
    C -- No, timeout --> F[Fail with dependency logs]
    C -- Yes --> D[Start Spring context, migrations]
    D --> E{App / test boundary ready?}
    E -- No --> F
    E -- Yes --> T[Run integration scenarios]
    T --> R{Assertions pass?}
    R -- No --> G[Fail with test logs, correlation]
    R -- Yes --> H[Publish test report PASS]
~~~

Trong CI, áp dụng một vài nguyên tắc:

- **Dependency rõ ràng:** job cần Docker daemon/container runtime, image và network khả dụng; phát hiện lỗi môi trường sớm.
- **Tín hiệu có ý nghĩa:** dùng wait strategy hoặc health check đại diện cho giao thức mà ứng dụng thật sẽ dùng.
- **Không chạy test khi migration/context fail:** dừng với nguyên nhân gốc thay vì trả về chuỗi lỗi business giả.
- **Không phụ thuộc thứ tự test:** readiness infrastructure và fixture phải được tổ chức theo lifecycle rõ; một test riêng “warm up” không được là điều kiện ngầm cho test khác.
- **Có giới hạn thời gian:** startup/readiness deadline riêng, timeout của request và test suite riêng.
- **Lưu chẩn đoán:** JUnit report, Spring startup exception, container logs và metadata cần thiết, ẩn secret.
- **Cân nhắc chạy song song:** context/container có thể dùng chung nhưng mỗi scenario phải có dữ liệu và consumer state độc lập.
- **Kiểm tra chi phí:** không yêu cầu Kafka readiness ở một test chỉ cần PostgreSQL.

### 13.1. Health check không thể thay thế assertion nghiệp vụ

Một CI job xanh vì `curl /health/readiness` trả `200` chỉ cho biết probe thỏa điều kiện được cấu hình. Để bảo vệ nghiệp vụ tạo đơn và outbox, vẫn cần test:

~~~text
Given: request tạo order hợp lệ với clientOrderId = X
When: POST /orders
Then: HTTP 201
And: 1 order X đã được lưu trong PostgreSQL
And: 1 outbox event OrderCreated tương ứng X đã được lưu
~~~

Không đánh đồng readiness `UP` với thành công của transaction, SQL constraint, messaging hay HTTP contract.

## 14. Chẩn đoán các lỗi readiness điển hình

| Triệu chứng | Nguyên nhân có thể | Cách xác minh |
| --- | --- | --- |
| Container running nhưng JDBC refused | PostgreSQL chưa listening hoặc host/port sai | Container logs, `getJdbcUrl()`, wait strategy |
| `SELECT 1` thành công nhưng API lỗi `relation does not exist` | Migration chưa chạy, sai schema hoặc sai datasource | Flyway/Liquibase log, `current_schema()`, `to_regclass` |
| Spring readiness `UP` nhưng database down | DB không nằm trong health group | Đọc readiness group config và `/actuator/health` |
| Kafka port open nhưng producer `UNKNOWN_TOPIC_OR_PARTITION` | Topic chưa tạo hoặc metadata chưa sẵn sàng | AdminClient `describeTopics` và topic configuration |
| Producer ack thành công nhưng DB chưa đổi | Consumer chưa ready, xử lý async hoặc handler lỗi | Consumer assignment/log, poll DB theo event ID |
| WireMock đang listening nhưng app nhận 404 | Stub mapping chưa đăng ký hoặc sai URL/path | Kiểm tra stub mappings và captured requests |
| Test chỉ fail trong CI, chạy local xanh | Tải máy, race, shared state hoặc network | Correlation IDs, startup timeline, resource stats, logs |
| Test timeout sau nhiều retry | Dependency không bao giờ ready hoặc điều kiện sai | Last error, fail-fast logic, timeout theo loại thao tác |
| Test fail khi chạy song song | Cleanup/reset hoặc consumer group/shared fixture xung đột | Tách namespace, key, group, DB state và thứ tự cleanup |
| Liveness fail theo lúc database outage | Probe liveness phụ thuộc DB không phù hợp | Tách health groups và chính sách restart |

Khi phát hiện test không ổn định, xác định **readiness của gì** và **được chứng minh bằng tín hiệu nào** trước khi tăng sleep hoặc timeout.

## 15. Các phản mẫu cần tránh

### 15.1. “Start thành công là được”

~~~java
container.start();
callBusinessApi();
~~~

Cách này phụ thuộc vào mức độ “start” mà container API thực sự cam kết. Nếu dependency cần initialization sau start, phải bổ sung readiness ở đúng lớp.

### 15.2. Chờ khoảng thời gian đoán trước

~~~java
Thread.sleep(10000);
~~~

Chờ lâu không chữa lỗi cấu hình cố định, đồng thời làm test chậm. Chờ **điều kiện đã định nghĩa** có deadline.

### 15.3. Health check quá nông

~~~text
GET /health -> 200 OK
~~~

Nếu endpoint luôn trả 200 ngay khi web server mở, nó không phản ánh database, broker hoặc business readiness. Cần biết endpoint thật sự đang kiểm tra những gì.

### 15.4. Health check quá rộng và có side effect

Một readiness probe gọi toàn bộ workflow đặt hàng, thanh toán, vận chuyển mỗi vài giây gây dữ liệu rác và phụ thuộc chéo. Dùng readiness nhẹ, không phá dữ liệu; kiểm chứng nghiệp vụ qua integration scenario có fixture/cleanup.

### 15.5. Đưa mọi dependency vào liveness

Khi một shared dependency bị lỗi, toàn bộ pod restart tạo thêm tải và che triệu chứng. Liveness phục vụ quyết định restart; readiness phục vụ quyết định nhận traffic; functional tests phục vụ quyết định hệ thống thực hiện đúng hành vi.

### 15.6. Một “test setup” toàn cục chuẩn bị mọi thứ

Mỗi test chỉ cần ranh giới liên quan. Không bắt mọi test mở database, Kafka, Redis và WireMock chỉ để có một trạng thái “global ready”. Chia theo dependency set để giảm chi phí CI và cô lập lỗi.

## 16. Bài tập tình huống

### Bài 1 — PostgreSQL đã mở cổng nhưng migration lỗi

Pipeline thấy container PostgreSQL `running` và port 5432 mở. Spring Boot fail vì migration thiếu quyền tạo index. Team đề xuất thêm `Thread.sleep(30_000)` trước khi chạy test.

**Câu hỏi:** Phân loại lỗi và đề xuất điều kiện chờ đúng.

**Gợi ý:** đây là lỗi cấu hình/migration, không phải độ trễ cần chờ. JDBC readiness và Spring startup phải báo fail với migration exception; không tăng sleep để chữa lỗi quyền.

### Bài 2 — Kafka producer gửi được nhưng consumer không xử lý

Producer gửi `PaymentCaptured` và nhận ack; test đọc DB ngay, thấy order vẫn `PENDING` và fail không ổn định.

**Câu hỏi:** Cần thêm readiness nào, điểm quan sát nào và timeout nào?

**Gợi ý:** đảm bảo topic metadata và listener assignment sẵn sàng khi cần; fixture order phải commit trước khi publish. Sau producer ack, dùng polling có deadline để đợi state `PAID` theo order ID/event ID. Ack không chứng minh consumer đã xử lý.

### Bài 3 — WireMock trả 404 ngẫu nhiên

Hai test dùng chung một WireMock server và gọi `resetAll()` trong `@BeforeEach`. Khi chạy song song, test A vừa đăng ký stub thì test B reset.

**Câu hỏi:** Lỗi có liên quan readiness hay data isolation?

**Gợi ý:** server có thể hoàn toàn ready; lỗi do shared state/mapping bị xóa. Dùng stub riêng hoặc serialize/reset có kiểm soát. Readiness chỉ kiểm tra server sẵn sàng, không bảo đảm mapping không bị test khác thay đổi.

### Bài 4 — Spring Boot health `UP` nhưng API thất bại

Ứng dụng trả `/actuator/health/readiness = UP`, nhưng `POST /orders` thất bại vì database bị ngắt. Readiness group chỉ chứa `readinessState`.

**Câu hỏi:** Vì sao điều này có thể xảy ra, và nên sửa gì?

**Gợi ý:** readiness group mặc định không tự kiểm tra mọi dependency. Cân nhắc thêm `db` vào readiness group hoặc chính sách readiness phù hợp với loại traffic; đồng thời giữ integration test dùng DB thật để phát hiện lỗi persistence. Cân nhắc nguy cơ shared DB outage làm toàn bộ instance bị đánh dấu unready.

### Bài 5 — Tự thiết kế readiness contract

Một module cần PostgreSQL, Redis và HTTP stub. Nghiệp vụ đang kiểm tra là “đọc sản phẩm từ Redis; nếu cache miss thì đọc DB”. HTTP stub không nằm trong luồng.

**Nhiệm vụ:** chọn các dependency thực sự cần readiness, thao tác kiểm tra tối thiểu và business assertion.

**Gợi ý:** kiểm tra PostgreSQL và Redis theo nhu cầu; không khởi động HTTP stub chỉ vì nó có trong hệ thống. Chuẩn bị một sản phẩm theo ID riêng ở DB, đảm bảo cache miss hoặc trạng thái cache kiểm soát được, gọi service, assert kết quả và cache behavior theo hợp đồng.

## 17. Checklist trước khi chạy integration test trong CI

- [ ] Đã xác định điểm bắt đầu và các phụ thuộc thật bài test sẽ đi qua.
- [ ] Readiness contract cho từng phụ thuộc được diễn đạt bằng thao tác cụ thể.
- [ ] Không nhầm container `running`, TCP listening, liveness, readiness và business success.
- [ ] Có wait strategy hoặc probe phù hợp cho image/service đang dùng.
- [ ] Có giới hạn startup, readiness và operation timeout; không chờ vô hạn.
- [ ] Migration/schema/topic/queue/stub mapping sẵn sàng trước khi scenario sử dụng.
- [ ] Spring readiness health group có đúng nội dung cần thiết theo chính sách vận hành.
- [ ] Các dependency không bắt buộc không làm readiness/liveness fail một cách vô cớ.
- [ ] Fixture được tạo sau khi hệ thống đủ điều kiện và được commit đúng lúc.
- [ ] Test kiểm tra dữ liệu theo ID riêng, không bị dữ liệu bài khác làm pass giả.
- [ ] Với consumer bất đồng bộ, có polling theo state cuối thay cho sleep cố định.
- [ ] Không dùng transaction rollback để khẳng định dữ liệu đã commit khi đó là mục tiêu.
- [ ] Startup/config errors được phân biệt với lỗi nghiệp vụ.
- [ ] Log container, migration, context và correlation ID được thu khi fail.
- [ ] Parallel execution không làm reset schema, stub, topic hoặc cache của test khác.

## 18. Tổng kết

**Readiness phải trả lời câu hỏi “đã có thể thực hiện thao tác cần kiểm tra chưa?” chứ không chỉ “tiến trình đã khởi động chưa?”** Trong integration test, điều này nghĩa là xác minh đúng các cấp độ: service/protocol hoạt động, schema hoặc cấu hình phụ thuộc đã sẵn sàng và scenario nghiệp vụ có thể chạy qua ranh giới thật.

Testcontainers giúp quản lý vòng đời hạ tầng và wait strategy; Spring TestContext, Spring Boot Actuator và các probe cho phép quan sát readiness của ứng dụng; JUnit và Awaitility giúp chờ trạng thái rõ ràng với timeout hữu hạn. Fixture có định danh riêng, transaction đúng ranh giới và dữ liệu cô lập giữ kết quả đáng tin khi CI chạy song song.

Readiness tốt khiến test **bắt đầu đúng thời điểm**; assertion tích hợp tốt mới chứng minh hệ thống **thực hiện đúng hành vi**.
