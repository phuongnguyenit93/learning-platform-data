# Cấp phát cổng, đường dẫn và tài nguyên không xung đột

> **Chương:** Môi trường và dependency  
> **Module:** `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`  
> **Trọng tâm:** Thiết kế kiểm thử tích hợp xác minh tương tác thật giữa API, service, database, messaging và phụ thuộc bên ngoài. Vận dụng JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu nhằm tạo bộ test ổn định trong CI.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt xung đột **cổng mạng**, **đường dẫn**, **database/schema**, **topic/consumer group** và **trạng thái dùng chung** giữa các integration test.
2. Cấp phát cổng động cho HTTP server, HTTP stub và container; lấy endpoint đúng thay vì tự đoán số cổng.
3. Tạo thư mục riêng bằng JUnit `@TempDir`, quản lý fixture và cleanup theo vòng đời tài nguyên.
4. Thiết kế namespace, khóa tương quan và cơ chế cô lập dữ liệu PostgreSQL, Kafka, Redis hoặc dịch vụ ngoài.
5. Kiểm soát tương tác giữa lifecycle Testcontainers, Spring TestContext cache và các test chạy song song trong CI.
6. Chẩn đoán test flaky do bind conflict, shared state, thời điểm khởi tạo dependency hoặc cleanup ngoài phạm vi sở hữu.

## 1. Vì sao tài nguyên tích hợp dễ xung đột?

Integration test thường khởi động thành phần thật: API server, PostgreSQL, Kafka, HTTP stub và cả các tiến trình phụ trợ. Các thành phần này sử dụng **tài nguyên có tên hoặc địa chỉ**, ví dụ `localhost:8080`, `/tmp/orders/fixture.json`, database `orders_test`, Kafka topic `orders-it` và consumer group `orders-it`.

Hãy xét hai test tạo đơn chạy đồng thời:

- Cả hai cố mở HTTP server trên cổng `8080`.
- Cả hai dùng HTTP stub Inventory trên `localhost:9000`.
- Cả hai ghi file `order-response.json` trong cùng một thư mục.
- Cả hai tạo dữ liệu với `requestId = "test-order"`.
- Cả hai tiêu thụ sự kiện từ cùng Kafka topic **và** consumer group.

Khi chạy từng test, chúng có thể xanh. Khi chạy song song, một server không bind được cổng, fixture bị ghi đè, row trùng khóa, hoặc consumer của test A nhận message mà test B dự kiến xử lý.

**Xung đột tài nguyên** xảy ra khi các lượt test cùng truy cập một định danh/trạng thái có thể thay đổi, trong khi ít nhất một lượt giả định nó sở hữu riêng tài nguyên đó. Cũng có những trường hợp **chia sẻ có chủ đích**: nhiều test cùng dùng một PostgreSQL container nhưng mỗi test có row hoặc schema riêng. Vấn đề là thiếu quy định về **sở hữu, định danh, vòng đời và quyền thay đổi trạng thái**.

```mermaid
flowchart LR
  A[Test A] --> P[HTTP port 8080]
  B[Test B] --> P
  A --> D[Database orders_test]
  B --> D
  A --> K[Kafka topic/group chung]
  B --> K
  P --> E1[BindException]
  D --> E2[Dữ liệu nhiễm chéo]
  K --> E3[Nhận nhầm message]
```

### Dấu hiệu thường gặp

| Dấu hiệu | Nguyên nhân khả dĩ | Điều cần kiểm tra |
|---|---|---|
| `Address already in use` / `BindException` | Hai process bind cùng host/port | `server.port`, stub port, fixed Docker port |
| `Connection refused` ngẫu nhiên | Client dùng endpoint cũ, dependency chưa sẵn sàng hoặc đã dừng | Endpoint thực, thứ tự start/stop, context cache |
| Chạy riêng PASS, chạy cả suite FAIL | Dữ liệu, tên topic, file hoặc cleanup trùng nhau | Namespace, key, parallel execution |
| Consumer chỉ nhận một phần event | Test khác dùng chung group và chia partition | Group ID, topic, offset, readiness |
| File bị khóa trên Windows | Stream chưa đóng, fixture/output cùng path | Try-with-resources, `@TempDir` |
| Test chạy lần đầu PASS, lần sau FAIL | State cũ, topic/row/file chưa xóa | Cleanup và vòng đời resource |
| Test PASS bằng dữ liệu không do mình tạo | Assertion đếm toàn cục thay vì lọc theo key | Request ID, event ID, khóa nghiệp vụ |

## 2. Nguyên tắc cấp phát an toàn

1. **Để hệ thống sở hữu socket cấp cổng.** Cấu hình `port=0`, `RANDOM_PORT` hoặc mapped port động; sau khi start, đọc cổng thực tế.
2. **Cấp tên tài nguyên theo phạm vi.** Mỗi scenario, class hoặc CI job có namespace/ID riêng khi ghi state có thể ảnh hưởng nhau.
3. **Cấu hình dependency bằng endpoint đã cấp phát.** Không hard-code `localhost:5432` cho Testcontainers; không truyền URL của stub trước khi stub sẵn sàng.
4. **Thực thi và assert theo khóa của chính scenario.** Mỗi test dùng `requestId`/`eventId` riêng; việc dùng ID riêng không thay thế kiểm tra idempotency hoặc constraint.
5. **Cleanup trong phạm vi mình sở hữu.** Không `TRUNCATE` bảng dùng chung hoặc xóa toàn bộ thư mục gốc khi test chạy song song.
6. **Khớp vòng đời tài nguyên với context/client.** Tránh Spring context được cache nhưng datasource/HTTP URL trỏ tới container hoặc stub đã dừng.

### Phân loại quyền sở hữu

| Phạm vi | Ví dụ tài nguyên | Chi phí/lưu ý |
|---|---|---|
| **Theo test method** | `@TempDir`, requestId, eventId, fixture riêng | Cô lập mạnh; không nên tạo broker mới cho mọi assertion nhỏ |
| **Theo test class** | `static @Container`, HTTP stub, schema riêng | Các method cùng class vẫn có thể tranh trạng thái |
| **Theo Spring context** | Datasource, listener, cấu hình endpoint | Context cache có thể sống lâu hơn container của class |
| **Theo test suite / CI job** | Kafka broker, DB container, prefix tài nguyên | Cần namespace tách các job chạy song song |
| **Theo môi trường chia sẻ** | Staging, sandbox provider | Cần quyền sở hữu, chính sách cleanup và cô lập ngoài JVM |

Test càng nặng càng có động cơ tái sử dụng container hoặc context, nhưng phải đo được chi phí đổi lấy tính cô lập. Nếu một test thao tác toàn cục như reset topic hoặc dọn toàn bảng, resource dùng chung sẽ không còn an toàn.

## 3. Cổng HTTP: cho Spring Boot chọn cổng

Với HTTP integration test, dùng `SpringBootTest.WebEnvironment.RANDOM_PORT`:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;

import static org.assertj.core.api.Assertions.assertThat;

@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class OrderApiPortIT {
    @Autowired TestRestTemplate http;

    @Test
    void createsOrder() {
        // requestBody() là fixture do test định nghĩa.
        ResponseEntity<String> response =
            http.postForEntity("/orders", requestBody(), String.class);
        assertThat(response.getStatusCode()).isEqualTo(HttpStatus.CREATED);
    }
}
```

Đoạn ví dụ giả định ứng dụng đã có endpoint `POST /orders`. Với `RANDOM_PORT`, Spring Boot khởi động server trên cổng khả dụng; `TestRestTemplate` được cấu hình để gọi đúng server thử nghiệm. Nhiều class có thể chạy cạnh nhau mà không tranh cổng `8080` cố định.

Khi cần tạo base URI thủ công:

```java
@LocalServerPort
int port;

URI baseUri = URI.create("http://localhost:" + port);
```

Đoạn trên nằm trong test class dùng `RANDOM_PORT` và sử dụng `org.springframework.boot.test.web.server.LocalServerPort` với phiên bản Spring Boot tương ứng. Đọc `port` **sau khi context/server khởi động**, không đoán giá trị trước.

**Khác biệt quan trọng:** `MockMvc` đi qua web layer của Spring theo cách mô phỏng request, **không mở TCP socket**. Nếu mục tiêu chỉ là route/validation/controller, đây có thể là phạm vi phù hợp. Khi muốn kiểm tra network server, port binding, HTTP client thật hoặc callback URL, cần test khởi động server thực.

### Không “đặt trước” cổng bằng cách kiểm tra cổng trống

```java
// Không dùng như cơ chế bảo đảm giữ cổng cho server khác.
int candidate;
try (ServerSocket socket = new ServerSocket(0)) {
    candidate = socket.getLocalPort();
}
// Đến lúc server bind candidate, process khác đã có thể chiếm cổng.
```

Mở socket lấy cổng rồi đóng trước khi start server tạo ra race *time of check → time of use*. Cách đúng là để **server thật bind với port 0** và đọc cổng sau khi start, hoặc dùng cơ chế cấp phát động đã được framework cung cấp.

Không nên dùng `8080 + threadIndex` hoặc một số ngẫu nhiên trong dải cổng làm “giải pháp chắc chắn”: con số vẫn có thể trùng process khác.

## 4. Docker/Testcontainers: cổng trong container khác cổng host

PostgreSQL thường lắng nghe `5432` **bên trong container**. Testcontainers ánh xạ ra một cổng động trên host. Ứng dụng chạy ở JVM ngoài container phải dùng địa chỉ host và mapped port, không mặc định `localhost:5432`.

```mermaid
flowchart LR
  J[Spring test JVM] -->|getHost + mappedPort| H[Docker host]
  H -->|forward| DB[(PostgreSQL :5432 trong container)]
  C[Container cùng Docker network] -->|alias + :5432| DB
```

Các quy tắc:

- **JVM trên host:** dùng `container.getJdbcUrl()` hoặc `container.getHost()` + `container.getMappedPort(5432)` khi cần.
- **Container khác cùng Docker network:** dùng network alias và **internal port**; `localhost` trong container thường chỉ chính container đó.
- **Kafka:** ưu tiên API trả về bootstrap endpoint đúng, vì broker có thể dùng advertised listeners và nhiều địa chỉ.
- **Không hard-code host port cố định.** Testcontainers có cơ chế ánh xạ động nhằm tránh va chạm giữa các container chạy đồng thời.
- **Chỉ truy vấn mapped port khi container đã start.** Giá trị sẽ phụ thuộc vào runtime và có thể thay đổi giữa các lần chạy.

## 5. Ví dụ hoàn chỉnh một lát cắt HTTP → Spring → PostgreSQL

Giả sử dự án có `POST /orders` nhận `clientRequestId`, `customerId`, `sku`, `quantity` và trả JSON chứa `orderId`; migration tạo bảng `orders(id UUID, client_request_id TEXT, quantity INT)`. Test sẽ sử dụng server và database thật, nhưng mỗi scenario có khóa riêng.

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
class OrderResourceIsolationIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("orders_it")
            .withUsername("it")
            .withPassword("it");

    @DynamicPropertySource
    static void registerDatabase(DynamicPropertyRegistry properties) {
        properties.add("spring.datasource.url", postgres::getJdbcUrl);
        properties.add("spring.datasource.username", postgres::getUsername);
        properties.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired TestRestTemplate client;
    @Autowired JdbcTemplate jdbc;

    @Test
    void eachRequestHasIndependentData() {
        String requestId = "it-" + UUID.randomUUID();
        var request = Map.of(
            "clientRequestId", requestId,
            "customerId", "customer-001",
            "sku", "BOOK-001",
            "quantity", 2
        );

        ResponseEntity<JsonNode> response =
            client.postForEntity("/orders", request, JsonNode.class);

        assertThat(response.getStatusCode()).isEqualTo(HttpStatus.CREATED);
        assertThat(response.getBody()).isNotNull();
        UUID orderId =
            UUID.fromString(response.getBody().path("orderId").asText());

        Integer rows = jdbc.queryForObject(
            "SELECT COUNT(*) FROM orders " +
            "WHERE id = ? AND client_request_id = ? AND quantity = ?",
            Integer.class, orderId, requestId, 2
        );
        assertThat(rows).isEqualTo(1);
    }
}
```

**Điều kiện để chạy thực tế:** ứng dụng cần endpoint, schema/migration, các dependency Spring Boot Test/JDBC, JUnit 5, AssertJ, Testcontainers và fixture SKU hợp lệ. Nếu `OrderService` còn gọi Inventory API, hãy cấu hình HTTP stub phù hợp; đoạn trên chỉ minh họa cách cấp phát endpoint và cô lập data.

### Vì sao ví dụ tránh được va chạm?

1. `RANDOM_PORT` để server HTTP tự nhận một cổng khả dụng.
2. `PostgreSQLContainer` giữ cổng `5432` bên trong container nhưng dùng mapped port động ở host.
3. `@DynamicPropertySource` đưa datasource URL **từ container đang chạy** vào Spring context.
4. `requestId` khác nhau giữa các test methods; query lọc đúng khóa của scenario.
5. Assertion đọc **dữ liệu đã lưu** qua JDBC thay vì dựa vào một mock hoặc tổng số row của toàn database.

Test này **chưa xác minh Kafka, email provider, hay rollback khi ghi outbox thất bại**. Mục tiêu là tạo đường HTTP → persistence thật với endpoint và data không xung đột.

### Spring TestContext cache và lifecycle container

Spring TestContext có thể cache application context giữa các test class. Trong khi đó, `static @Container` do JUnit Testcontainers extension quản lý thường dừng sau class. Nếu class khác tái sử dụng context cached nhưng datasource vẫn trỏ tới container đã dừng, test có thể báo `Connection refused` ngẫu nhiên.

Giải pháp là **đồng bộ lifecycle** container với context: dùng container sống cùng context/suite, hoặc chủ động đóng context phù hợp khi container kết thúc. Không áp dụng `@DirtiesContext` cho mọi test mà chưa đo chi phí; việc tạo lại hàng loạt context có thể làm CI rất chậm. Các property thay đổi theo từng test class cũng cần được xét khi framework quyết định reuse context.

## 6. Thư mục và file tạm: ưu tiên `@TempDir`

Hard-code `/tmp/orders/result.json` hoặc `C:\temp\orders\result.json` gây hai vấn đề: test chạy đồng thời ghi đè nhau, và đường dẫn có thể không tồn tại hoặc không có quyền truy cập trên hệ điều hành khác.

JUnit 5 hỗ trợ cấp thư mục tạm qua `@TempDir`:

```java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

import static org.assertj.core.api.Assertions.assertThat;

class ExportFileIT {
    @Test
    void writesToOwnDirectory(@TempDir Path tempDir) throws Exception {
        Path file = tempDir.resolve("result.json");
        Files.writeString(
            file, "{\"eventId\":\"demo\"}", StandardCharsets.UTF_8
        );

        assertThat(Files.readString(file, StandardCharsets.UTF_8))
            .contains("eventId");
    }
}
```

Ở ví dụ này `@TempDir` được inject theo method, JUnit quản lý phạm vi và cleanup thư mục tạm. Trong dự án thực, hãy truyền `tempDir` vào component xuất báo cáo hoặc cấu hình output directory trước khi chạy hành vi cần kiểm chứng; đoạn code trên chỉ minh họa thao tác file.

### Dựng path bằng API, không ghép chuỗi

```java
Path reportDir = tempDir.resolve("reports");
Files.createDirectories(reportDir);
Path reportFile =
    reportDir.resolve("order-" + UUID.randomUUID() + ".json");
```

`Path.resolve` làm việc ổn định trên Windows/Linux. Với tên file nhận từ dữ liệu không tin cậy, phải kiểm tra để tránh path traversal; ID được sinh trong test có thể dùng mẫu tên an toàn. Cần phân biệt **path trong container** và **path trên host**, vì Linux container không tự nhìn thấy `C:\...` của Windows host nếu không mount/copy qua cơ chế phù hợp.

Các lưu ý khác:

- Dùng try-with-resources để đóng `InputStream`/`OutputStream` và file handle; đặc biệt quan trọng với Windows file locking.
- Khi dùng `@TempDir` ở cấp class, nhiều methods có thể chia sẻ directory; phải tạo tên riêng hoặc điều phối ghi đồng thời.
- Không xóa thư mục workspace chung để dọn fixture; cleanup chỉ tác động vào path đã cấp cho test.
- Nếu ứng dụng dùng cache/temp file toàn cục, `@TempDir` riêng cho output chưa đủ; cần cấu hình cả cache root.
- Không tham chiếu field instance `@TempDir` từ `@DynamicPropertySource` static rồi giả định context đã có giá trị, vì vòng đời cấp path và vòng đời xây Spring context khác nhau.

## 7. Database: cô lập container, schema hay row?

| Cách cô lập | Khi phù hợp | Rủi ro |
|---|---|---|
| **Container riêng** theo class/suite | Test migration, constraint hoặc transaction DB thật | Startup tốn tài nguyên, phải khớp context lifecycle |
| **Schema/database riêng** trong một server DB | Muốn reuse container nhưng tách bảng/trạng thái | Migration, quyền, `search_path`, connection pool |
| **Row riêng theo khóa** trên cùng schema | Nhiều scenario độc lập, fixture đơn giản | FK, sequence, cleanup rộng hoặc unique key chung |

Với các test gọi repository trong cùng Spring test transaction, `@Transactional` trên method có thể rollback sau test. Nhưng với `@SpringBootTest(RANDOM_PORT)`, HTTP request xử lý ở **server thread** và thường có transaction riêng. Rollback test thread **không xóa row mà server đã commit**.

Vì vậy nếu test dùng HTTP thật, hãy có một trong các cơ chế:

- Cấp DB/schema riêng và hủy theo vòng đời suite.
- Sinh `clientRequestId` riêng rồi cleanup chính xác theo key.
- Dùng fixture và kịch bản idempotent bảo đảm rerun không ảnh hưởng test khác, kèm chính sách xóa dữ liệu cũ.

Tránh lệnh `TRUNCATE orders` trong `@AfterEach` nếu những test khác đang dùng cùng bảng. Nó có thể xóa dữ liệu giữa lúc test khác đang assert và gây lỗi flaky rất khó truy vết.

**Phân biệt setup và assertion:** tạo trước row fixture qua SQL có thể phù hợp, nhưng hành vi cần kiểm tra (ví dụ `POST /orders`) phải được kích hoạt qua điểm vào công khai. Dữ liệu fixture có thể dùng chung nếu thật sự bất biến; mọi trạng thái có thể thay đổi cần được phân tách.

## 8. HTTP stub: dynamic port chưa phải toàn bộ isolation

Đối với Inventory API hoặc payment provider bên ngoài, HTTP stub cho phép kiểm soát `200`, `429`, `503`, malformed response và timeout. Dùng dynamic port cho stub:

```java
import com.github.tomakehurst.wiremock.WireMockServer;
import static com.github.tomakehurst.wiremock.core.WireMockConfiguration.options;

WireMockServer stub = new WireMockServer(options().dynamicPort());
stub.start();
try {
    String baseUrl = stub.baseUrl();
    // Tạo/cấu hình HTTP adapter của ứng dụng dùng baseUrl.
    // Stub response và gọi adapter thật.
} finally {
    stub.stop();
}
```

Ví dụ là **khung lifecycle**, không phải một test hoàn chỉnh. `baseUrl()` được lấy sau khi server đã start. Khi dùng Spring TestContext, cần cấu hình dependency URL **trước khi context/HTTP client đọc property**. Có thể dùng JUnit extension hoặc initializer phù hợp để đồng bộ thứ tự start và injection; đừng để `@DynamicPropertySource` đọc một stub chưa được khởi động.

Port riêng không đảm bảo **stub state riêng**: nếu cùng một WireMockServer được nhiều scenario dùng chung, mappings, request journal, scenario state và reset cũng cần được quản lý. Không reset stub trong lúc test khác còn gửi request qua nó. Verify request tại stub theo correlation key hoặc path riêng.

## 9. Kafka: namespace logic khác endpoint mạng

Ngay cả khi Kafka chạy bằng Testcontainers với bootstrap endpoint động, hai test vẫn có thể nhiễm chéo nếu cùng topic, group hoặc event ID.

| Định danh | Mục đích | Chiến lược |
|---|---|---|
| **Topic** | Luồng message | Tách theo suite/scenario khi broker được chia sẻ |
| **Consumer group ID** | Phân công partition và lưu offset | Tách các consumer test độc lập; giữ nguyên trong scenario kiểm tra restart |
| **Message key** | Chọn partition, duy trì thứ tự trong cùng partition | Dùng khóa nghiệp vụ (ví dụ `orderId`), không ngẫu nhiên nếu cần ordering |
| **Event ID** | Chống xử lý lặp và truy vết | Riêng mỗi event/scenario; **giữ nguyên** khi test redelivery |
| **Correlation/request ID** | Kết nối HTTP request và event | Riêng scenario và xuất hiện trong log/assertion |

Ví dụ tạo tên:

```java
String suiteId = UUID.randomUUID().toString().replace("-", "");
String topic = "orders.it." + suiteId;
String groupId = "orders-consumer-it-" + suiteId;
String eventId = UUID.randomUUID().toString();
```

**Chỉ tạo chuỗi chưa tạo Kafka topic.** Test phải tạo topic bằng Kafka AdminClient/`NewTopic` hoặc cấu hình quản trị phù hợp, và truyền đúng topic/group vào cả producer và listener **trước khi consumer start**.

Ví dụ listener đọc cấu hình:

```java
@KafkaListener(
    topics = "${it.orders.topic}",
    groupId = "${it.orders.group-id}"
)
public void onOrderCreated(OrderCreated event) {
    // ...
}
```

Khi Spring context đã cache với listener cấu hình topic/group cũ, việc thay property theo class có thể chưa làm listener đổi đích. Phải thiết kế context cache, container lifecycle và namespace nhất quán.

### Không nhầm consumer group với broadcast

Hai consumers **trong cùng group** thường chia nhau partition; không có bảo đảm cả hai sẽ nhận mỗi message. Nếu hai tests độc lập muốn cùng đọc event, hãy tách group hoặc topic thích hợp. Nếu mục tiêu là thử rebalance giữa hai consumer trong cùng group, việc chia partition lại chính là hành vi cần assert.

### Chờ kết quả bất đồng bộ đúng cách

```java
await().atMost(Duration.ofSeconds(15)).untilAsserted(() -> {
    assertThat(notificationRepository.countByEventId(eventId))
        .isEqualTo(1);
});
```

Đoạn này giả định có Kafka Testcontainers, listener thật, repository và Awaitility đã được cấu hình. Sử dụng polling có timeout thay cho `Thread.sleep` cố định. Muốn chứng minh idempotency, publish lại **cùng event ID** rồi quan sát bằng chứng lần xử lý thứ hai đã diễn ra; kiểm tra một row quá sớm có thể cho kết quả xanh giả.

Ưu tiên lấy Kafka bootstrap endpoint do Testcontainers trả về (phương thức cụ thể tùy module/version). Hard-code `localhost:9092` có thể sai vì advertised listeners hoặc cổng host mapping.

## 10. Phụ thuộc khác cũng cần namespace

| Dependency | Tài nguyên dễ xung đột | Cách tổ chức |
|---|---|---|
| Redis | Key, pub/sub channel, distributed lock | Prefix riêng, TTL hoặc cleanup theo prefix có chủ |
| S3/MinIO/LocalStack | Bucket, object key, queue, table | Bucket hoặc prefix riêng theo suite/job |
| Elasticsearch/OpenSearch | Index, alias | Index riêng; cleanup đúng index do test tạo |
| SMTP sandbox | Recipient, message ID, inbox | Recipient/test tag riêng và verify đúng message |
| Scheduler | Job ID, trigger, lock row | Tên job riêng hoặc scheduler được cô lập |
| File watcher/cache | Directory, watch handle, cache root | Temp directory và resource handle riêng |
| Service discovery | Service registration name, address | Namespace riêng và deregister khi kết thúc |

Không gian tên riêng chưa đủ nếu test thực hiện thao tác **toàn cục**. Ví dụ `FLUSHALL` Redis hoặc xóa toàn bộ bucket có thể phá dữ liệu test khác bất kể prefix. Cần cleanup đúng resource thuộc quyền sở hữu.

## 11. Song song trong JVM khác song song giữa CI jobs

Có ít nhất hai lớp concurrency:

1. **Trong JVM:** JUnit chạy nhiều class/method cùng lúc; static field, Spring context hoặc resource manager có thể dùng chung.
2. **Giữa process/job:** Maven/Gradle fork, CI matrix hoặc hai pipelines chạy trên cùng máy; các JVM không chia sẻ khóa nội bộ.

`@ResourceLock` của JUnit có thể điều phối các tests trong cùng phạm vi runner hỗ trợ, nhưng **không phải distributed lock giữa hai CI jobs**. Nếu cần bảo vệ môi trường staging dùng chung, phải có namespace riêng, cơ chế điều phối thực sự hoặc lịch chạy không trùng.

Container độc lập giúp giảm nhiễm state, nhưng hàng chục containers mở cùng lúc có thể làm CI hết CPU, RAM, disk hoặc giới hạn network. Hãy đo hiệu năng và đặt giới hạn parallelism phù hợp. Timeout do máy CI cạn tài nguyên vẫn cần chẩn đoán, không nên tự động quy thành lỗi nghiệp vụ.

### Độ sẵn sàng khác với cổng đã mở

Một dependency có thể đã mở socket nhưng chưa chạy migration, chưa tạo topic hoặc listener chưa subscribe. Test nên đợi điều kiện **readiness thực sự** liên quan hành vi: DB chấp nhận kết nối và migration xong, broker có metadata/topic, consumer listener sẵn sàng.

Đừng chữa tình huống bằng `Thread.sleep(5000)` khắp test. Sử dụng readiness/check/poll có giới hạn và ghi log nguyên nhân khi hết timeout.

## 12. Vòng đời tài nguyên: acquire → configure → use → release

```mermaid
flowchart LR
  A[Acquire: cấp resource] --> B[Configure: endpoint và namespace]
  B --> C[Use: kích hoạt và assert]
  C --> D[Release: đóng/xóa đúng scope]
  D --> E[Verify: không rò state]
```

**Acquire:** hệ thống cấp cổng, thư mục tạm, container hoặc namespace.  
**Configure:** truyền URL/port, topic/group, DB/schema và file path cho ứng dụng **trước khi component sử dụng**.  
**Use:** gửi request thật, publish event hoặc gọi public API; kiểm tra dữ liệu đúng theo correlation ID.  
**Release:** đóng HTTP stub, stream, client/consumer và để framework dọn tài nguyên nó sở hữu.  
**Verify:** khi lỗi, lưu log về endpoint/namespace, ranh giới và trạng thái cleanup; không log secret.

Tài nguyên tự quản lý phải được đóng kể cả khi assertion thất bại, qua `finally` hoặc try-with-resources. Tài nguyên do JUnit/Testcontainers quản lý không nên bị đóng thủ công trái lifecycle đã chọn.

### Cleanup an toàn theo phạm vi

Không thực hiện:

```sql
-- Không dùng khi nhiều test chung database và chạy song song:
TRUNCATE TABLE orders;
```

Thay vào đó, khi có ràng buộc và quyền sở hữu rõ:

```sql
-- Chỉ ví dụ: xóa row thuộc đúng request test đang sở hữu,
-- theo thứ tự bảng con/bảng cha phù hợp FK của schema thật.
DELETE FROM orders WHERE client_request_id = ?;
```

Đoạn SQL là minh họa, không dùng nguyên văn nếu có FK/outbox hoặc schema khác; cleanup phải tính toán thứ tự bảng và trạng thái liên quan. Trong nhiều trường hợp, **hủy schema/container riêng** sau suite an toàn và đơn giản hơn cleanup từng bảng.

## 13. Chẩn đoán ba tình huống thực tế

### Tình huống A: hai test tranh cổng 8080

**Hiện tượng:** test A và B chạy riêng xanh, chạy đồng thời thì một bên ném `BindException`.

**Khắc phục:** đổi server `@SpringBootTest(RANDOM_PORT)`, dùng `TestRestTemplate` hoặc `@LocalServerPort` đọc địa chỉ thực. Nếu HTTP stub cũng bị cố định port, chuyển stub sang dynamic port. Đổi sang `8081` chỉ dời xung đột sang vị trí khác.

### Tình huống B: Kafka gửi thành công nhưng test nhận sai sự kiện

**Hiện tượng:** producer nhận acknowledgment, nhưng test A không thấy event, test B nhận message “lạ”.

**Điều tra:** kiểm tra topic, group ID, offset, listener readiness, correlation ID và việc test khác reset topic/journal. Hai consumers trong một group có thể chia nhau partition. Tách namespace, quan sát theo `eventId`, chờ side effect có timeout.

### Tình huống C: file fixture lỗi trên Windows

**Hiện tượng:** `AccessDeniedException`, file locked hoặc `/tmp/orders` không tồn tại.

**Khắc phục:** `@TempDir Path`, `resolve` để tạo path và try-with-resources để đóng stream. Nếu container cần đọc file, mount/copy từ host sang path trong container theo cơ chế được hỗ trợ; không giả định host path tồn tại ở bên trong.

## 14. Bài thực hành: thiết kế suite không xung đột

**Bối cảnh:** ba bài kiểm thử tạo đơn đang dùng `localhost:8080`, PostgreSQL `localhost:5432`, Kafka `localhost:9092`. Hai bài ghi `C:\temp\orders.json`. Cả ba dùng `requestId="test-order"`; Kafka listener cùng group `orders-it`.

### Nhiệm vụ

1. Lập danh mục tài nguyên có thể xung đột, đánh dấu cái nào thuộc method, class, Spring context và CI job.
2. Chuyển HTTP server sang `RANDOM_PORT`, PostgreSQL sang Testcontainers và truyền `getJdbcUrl()` cho Spring datasource.
3. Dùng `@TempDir` để ghi file riêng, nêu cách cleanup khi test thất bại.
4. Cấp topic/group Kafka theo namespace thích hợp; giải thích khi nào giữ cùng group để test restart/rebalance.
5. Chạy song song hai request với `requestId` khác nhau; assert row/event theo đúng key của scenario.
6. Đề xuất bước điều tra nếu suite vẫn flaky: readiness, context cache, cleanup, topic offset, CPU/memory và file handle.

| Tài nguyên | Phân bổ đề xuất | Bằng chứng |
|---|---|---|
| HTTP server | `RANDOM_PORT` theo Spring context | HTTP client gọi đúng server |
| PostgreSQL | Mapped port động; lifecycle hợp context | Datasource URL do container cấp |
| Inventory stub | Dynamic port theo class/context | HTTP request được verify tại stub |
| File output | `@TempDir` theo method | File chỉ nằm trong path riêng |
| Kafka topic/group | Namespace riêng cho consumer test độc lập | Listener đọc đúng event |
| Request/event ID | UUID riêng theo scenario | Assertion lọc chính ID |

**Tiêu chí đánh giá:** giải thích được ai cấp phát, khi nào endpoint sẵn sàng, nơi cấu hình client, chủ sở hữu và cleanup, khả năng chạy song song cùng oracle. Không coi việc đổi một port cố định sang port cố định khác là giải pháp.

## 15. Checklist để integration test ổn định trong CI

- [ ] HTTP server, HTTP stub và container dùng cổng động hoặc có điều phối tài nguyên rõ ràng.
- [ ] Client lấy endpoint từ resource thực tế đã start; không hard-code cổng của dependency.
- [ ] Spring TestContext và dependency lifecycle tương thích; context không giữ địa chỉ container đã dừng.
- [ ] Fixture/file output dùng `@TempDir` hoặc thư mục riêng do test sở hữu.
- [ ] PostgreSQL data, schema hoặc container được cô lập; cleanup không xóa data test khác.
- [ ] Topic, consumer group, message key và `eventId` có phạm vi rõ ràng.
- [ ] Assertion lọc dữ liệu theo correlation ID và kiểm tra tác dụng phụ thật.
- [ ] Dependency đã readiness trước khi thực thi; polling bất đồng bộ có timeout.
- [ ] Có giới hạn concurrency phù hợp CPU/RAM/container runtime của CI.
- [ ] Đóng file handles, HTTP stub, consumer và tài nguyên tự quản lý khi test thất bại.
- [ ] Log endpoint/namespace/correlation ID để chẩn đoán mà không làm lộ mật khẩu hoặc token.
- [ ] Test chạy đơn lẻ và chạy song song có cùng điều kiện pass/fail theo hợp đồng.

**Ghi nhớ:** Cô lập tài nguyên tích hợp là thiết kế đồng bộ **định danh, cấp phát endpoint, cấu hình, vòng đời và oracle**. Cổng động tránh tranh socket, `@TempDir` tránh ghi đè file, namespace riêng tránh nhiễm dữ liệu DB/broker. Khi mỗi test biết chính xác tài nguyên nào thuộc mình, bộ test sẽ phản ánh hành vi thật mà vẫn ổn định trong CI.
