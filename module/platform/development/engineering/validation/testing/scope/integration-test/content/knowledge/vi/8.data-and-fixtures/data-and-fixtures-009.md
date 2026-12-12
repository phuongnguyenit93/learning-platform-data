# Ghi nhận đầu vào cần thiết để tái hiện kết quả thất bại

## 1. Vì sao một test đỏ chưa đủ để sửa lỗi?

Một integration test thất bại tạo ra tín hiệu quan trọng: hệ thống **không đáp ứng kỳ vọng trong một lần chạy cụ thể**. Nhưng dòng `expected 409, actual 201` hoặc `projection not found` chưa đủ để một lập trình viên khác tái hiện vấn đề. Họ còn cần biết request nào đã gửi, database chứa dữ liệu gì trước khi gửi, service ngoài trả gì, ứng dụng đang chạy phiên bản nào, transaction nào đã commit và consumer đã nhận sự kiện nào.

Trong chương **Dữ liệu và fixture** của module `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`, mục tiêu là thiết kế kiểm thử tích hợp xác minh tương tác thật giữa **API, service, database, messaging và phụ thuộc bên ngoài**. Bài thực hành liên quan đến **JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu**, với yêu cầu kết quả có thể được kiểm tra và tái lập trên CI.

**Ghi nhận đầu vào để tái hiện lỗi** (*reproduction inputs*) nghĩa là lưu lại những điều kiện đủ để chạy lại **cùng đường nghiệp vụ và ranh giới tích hợp đã lỗi**, không chỉ chụp màn hình assertion. Một bộ ghi nhận tốt phải trả lời:

1. **Given:** dữ liệu và trạng thái nào tồn tại *trước* hành động?
2. **When:** lời gọi, thông điệp, thứ tự hoặc thời điểm nào đã kích hoạt lỗi?
3. **Then:** điều gì được mong đợi, điều gì thật sự quan sát được?
4. **Environment:** phiên bản code, migration, cấu hình và dependency nào có thể làm thay đổi kết quả?
5. **Replay:** người khác có thể tái dựng điều kiện đó trong môi trường test cô lập bằng cách nào?

Điều cần lưu là **nguyên nhân có thể tái tạo**, không phải mọi dữ liệu từng xuất hiện trong log. Một tệp log khổng lồ vẫn có thể thiếu request body hoặc giá trị seed quyết định nhánh nghiệp vụ.

### Mục tiêu học tập

Sau bài này, người học có thể:

- Nhận diện các nhóm input cần thiết cho việc tái hiện lỗi HTTP, service, database và messaging.
- Phân biệt **trạng thái ban đầu**, **hành động kích hoạt**, **kết quả đã quan sát** và **dấu vết chẩn đoán**.
- Thiết kế fixture có seed, định danh và clock kiểm soát được; giữ lại dữ liệu thực sự đã dùng.
- Ghi cấu hình Spring, Testcontainers, migration và dependency test đủ để chạy lại cùng bối cảnh.
- Tạo một **reproduction bundle** tối thiểu, an toàn và có công thức replay trên máy cá nhân hoặc CI.
- Diễn giải đúng giới hạn khi lỗi phụ thuộc concurrency, timing hoặc môi trường bên ngoài.

## 2. Bản đồ đầu vào của một integration test

Xét luồng đặt hàng: HTTP client gửi `POST /api/orders`, `OrderService` kiểm tra tồn kho, ghi PostgreSQL, publish `OrderCreated` vào Kafka và consumer cập nhật projection. Một lần fail có thể phụ thuộc nhiều hơn request JSON:

```mermaid
flowchart LR
    IN["HTTP request\npath, headers, body"] --> APP["Spring Boot\ncontroller + service"]
    DB0[("PostgreSQL\nfixture trước Act")] --> APP
    EXT["Inventory/payment\nstub response hoặc sandbox"] --> APP
    APP --> DB1[("PostgreSQL\norders / outbox")]
    APP --> K[("Kafka\nrecord + consumer group")]
    K --> C["Consumer"]
    C --> DB2[("PostgreSQL\nprojection")]
    CFG["Code version / config / clock / seed"] -.-> APP
    CFG -.-> K
    CFG -.-> DB0
```

Khi test fail, hãy ghi nhận **những đầu vào thực sự ảnh hưởng đến nhánh lỗi**. Không nên chỉ lưu trạng thái cuối, vì sau khi test dọn DB hoặc consumer xử lý thêm message, trạng thái cuối có thể không còn thể hiện điều kiện ban đầu.

| Nhóm thông tin | Ví dụ cần giữ | Vì sao cần |
|---|---|---|
| Định danh tình huống | Test class/method, CI job, commit SHA, request ID | Liên kết report với đúng phiên bản và lần chạy. |
| Hành động kích hoạt | HTTP method/path/query/body/header liên quan hoặc topic/key/payload event | Cho phép gửi lại đúng thao tác và phát hiện sai hợp đồng. |
| Fixture database trước Act | Customer, SKU, tồn kho, số dư, liên hệ FK, các row đang có liên quan | Nhánh nghiệp vụ phụ thuộc trạng thái trước lời gọi. |
| Cấu hình dependency | PostgreSQL/Kafka image/tag, schema migration, topic/partition, HTTP stub mapping | Cùng payload có thể cho kết quả khác trên dependency khác. |
| Clock và randomness | Instant/zone, random seed, UUID đã sinh, giới hạn thời gian | Lỗi có thể phụ thuộc ngày hết hạn, sắp xếp hoặc dữ liệu sinh ngẫu nhiên. |
| Thứ tự và concurrency | Thứ tự request, số thread, khóa, retry, group ID, offset | Tái hiện lỗi race, duplicate, retry và eventual consistency. |
| Transaction | Đã commit fixture chưa, propagation/isolation, điểm rollback/commit | Dữ liệu có thể chưa hiển thị cho HTTP server hoặc consumer. |
| Kết quả kỳ vọng và thực tế | Expected/actual status, bản ghi DB, event, timeout và assertion | Biết điều kiện nào cần so sánh khi replay. |
| Dấu vết vận hành | SQLState, exception chain, container log, correlation ID | Hỗ trợ xác định nơi lỗi phát sinh, nhưng không thay thế input. |

**Nguyên tắc chọn độ chi tiết:** giữ thông tin đủ để tái lập vấn đề trong phạm vi test, loại bỏ dữ liệu không liên quan và che thông tin nhạy cảm. Nếu lỗi xuất hiện vì field `shippingAddress.zone`, phải giữ field đó hoặc một giá trị giả lập có cùng đặc tính; lưu toàn bộ customer record không liên quan là không cần thiết.

## 3. Phân biệt đầu vào, quan sát và kết luận

Ba loại dữ liệu thường bị trộn với nhau:

**Đầu vào / tiền điều kiện:** giá trị do test chủ động tạo hoặc trạng thái tồn tại trước Act. Ví dụ tồn kho trước Act bằng 2, request đặt 3 sản phẩm, HTTP stub trả `200` với body đã khai báo.

**Quan sát:** phản hồi HTTP 201, số row đã lưu, message Kafka đã nhận, exception và thời điểm xảy ra. Đây là điều test đo được sau khi kích hoạt.

**Kết luận:** “Service chấp nhận đặt quá tồn kho” hoặc “consumer xử lý duplicate event sai”. Kết luận phải dựa trên quan sát đúng ranh giới; một lỗi CI setup có thể khiến assertion fail mà chưa có bằng chứng về sản phẩm.

Ví dụ một bản ghi gọn:

```text
GIVEN:
  inventory[SKU-42].available = 2
  requestId = it-run-0031
  shipping service = HTTP stub trả shippingFee=15000
WHEN:
  POST /api/orders
  {"requestId":"it-run-0031","sku":"SKU-42","quantity":3}
EXPECTED:
  HTTP 409; không có row orders cho requestId
OBSERVED:
  HTTP 201; 1 row orders có quantity=3
CONCLUSION TO INVESTIGATE:
  Quy tắc từ chối đơn vượt tồn kho không được thực thi theo kỳ vọng.
```

Thông tin trên chỉ là ví dụ; để thực sự replay còn phải biết endpoint ở phiên bản ứng dụng nào, schema, cách seed tồn kho và liệu tồn kho có bị cập nhật bởi thread/consumer khác trong lúc test chạy không.

## 4. Xác định tập đầu vào tối thiểu theo rủi ro

Không có một danh sách cố định cho mọi test. Cách làm hiệu quả là bắt đầu từ **assertion đã fail** rồi lần ngược những điều kiện có thể ảnh hưởng tới nó.

### 4.1. Khi fail ở API

Ghi method, path, query parameter, content type, body thực gửi, các header **có tác động đến nghiệp vụ** (locale, tenant, idempotency key, version, correlation ID) và mô tả xác thực bằng dữ liệu thử an toàn. Phân biệt header request dự định với header HTTP client thật đã gửi; khi nghi ngờ serialization, lấy request journal của HTTP stub hoặc log đã làm sạch.

Không lưu Authorization bearer token, cookie session hoặc mật khẩu vào reproduction bundle. Thay chúng bằng **cách cấp token test mới** với cùng role/claim quan trọng. Nếu lỗi do expiry, giữ thời điểm hết hạn tương đối hoặc timestamp thử nghiệm nhưng không lưu token bí mật.

### 4.2. Khi fail ở database

Cần biết **schema và row trước hành động**: khóa chính, khóa ngoại, business key, trạng thái, các trường tham gia điều kiện query/constraint và thứ tự seed. Ghi migration version và database engine. Một row `orders` cuối cùng không cho biết `inventory.available` ở thời điểm request.

Với lỗi transaction, ghi thêm ai mở transaction, dữ liệu nào đã commit và assertion đang đọc qua kết nối/transaction nào. `@Transactional` trên test gọi service trong cùng luồng có thể rollback dữ liệu, trong khi HTTP server chạy ở luồng khác và đã commit độc lập.

### 4.3. Khi fail ở messaging

Ghi topic/queue, message key, event ID, schema version, payload đã được làm sạch, headers, partition/offset nếu đã quan sát, consumer group, offset policy, thứ tự publish và trạng thái trước khi consumer chạy. Khi replay bằng Kafka, offset vật lý có thể khác; **eventId, key và thứ tự logic** thường quan trọng hơn việc cố tạo lại offset tuyệt đối.

Nếu message bị phát trùng, cần ghi số lần gửi, thứ tự và khoảng thời gian giữa các lần, cùng trạng thái xử lý của consumer trước lần thứ hai. Chỉ lưu “event OrderCreated” là quá ít.

### 4.4. Khi fail do dependency ngoài

Với Mockito, ghi chính xác method và input được stub, giá trị hoặc exception đã cấu hình, số lần gọi dự kiến. Với WireMock/MockWebServer, ghi method, path, query/headers match, response body/status, delay, reset state và thứ tự các scenario mapping. **Stub là input của test**, không phải bằng chứng dịch vụ ngoài thực đã trả giá trị đó.

Nếu test dùng sandbox provider, ghi tên môi trường, version contract, mã test resource và cách tạo chúng; không cố chép dữ liệu hay credentials thật vào artifact.

### 4.5. Khi fail không ổn định

Ghi seed, clock, timezone, locale, mức parallelism, repeat count, lịch chạy, id của worker/consumer, thread name, retry policy và khoảng chờ. Với race, bản ghi một input đơn lẻ **có thể chưa đủ**: cần điều kiện đồng bộ/timing có thể tái dựng, ví dụ hai request đồng thời cùng `requestId` dùng barrier để vào điểm cạnh tranh.

## 5. Thiết kế fixture vừa cô lập vừa có thể phát lại

Một fixture tốt cần có **đầu vào xác định được** và **trạng thái không bị test khác làm nhiễu**.

### 5.1. Khóa dữ liệu riêng và lần chạy cụ thể

Có hai cách hợp lệ tùy mục tiêu:

- **Run isolation:** mỗi lần test sinh namespace như `it-<UUID>` để tránh trùng khóa khi chạy song song. Phải ghi lại **giá trị thực đã sinh** để theo dấu lỗi.
- **Exact replay:** chạy trên database/schema đã reset và dùng lại đúng namespace, row ID, seed hoặc requestId đã ghi. Phương pháp này gần với lần fail hơn nhưng yêu cầu môi trường hoàn toàn cô lập để không đụng dữ liệu cũ.

Ví dụ:

```java
String runId = "it-" + UUID.randomUUID();
String requestId = "order-" + runId;
String sku = "SKU-" + runId;

// Lưu runId/requestId/sku trong diagnostic context khi test fail.
// Khi tái hiện chính xác, dùng lại các giá trị đó trên DB test mới.
```

UUID giúp cô lập nhưng **không tự đảm bảo tái lập nguyên văn**: lần chạy sau sẽ có một UUID khác trừ khi dùng lại giá trị đã lưu. Với test chỉ cần tính chất duy nhất, có thể replay logic bằng một ID mới và cùng điều kiện đầu vào; trong báo cáo phải phân biệt *exact replay* với *equivalent replay*.

### 5.2. Dùng random seed kiểm soát được

Nếu fixture cần chọn số lượng, giá, số item hoặc thứ tự dữ liệu, tránh tạo ngẫu nhiên không ghi lại:

```java
long fixtureSeed = 82_041L;
Random random = new Random(fixtureSeed);
int quantity = 1 + random.nextInt(5);

// Ghi fixtureSeed và quantity thực tế.
// Java Random có thể tái lập chuỗi khi sử dụng cùng thuật toán,
// cùng thứ tự gọi và cùng code sinh dữ liệu.
```

**Ghi seed chưa phải đủ** nếu code tạo fixture, thứ tự gọi random hoặc phiên bản thư viện sinh dữ liệu đã thay đổi. Với case quan trọng, lưu cả các **giá trị đã thực sự tạo ra**; seed là chìa khóa để tạo lại quá trình sinh, không thay thế snapshot input.

### 5.3. Kiểm soát đồng hồ và timezone

Những lỗi về ngày hết hạn, cutoff billing, timezone hoặc daylight saving phụ thuộc thời điểm:

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;

Clock fixedClock = Clock.fixed(
    Instant.parse("2026-02-28T23:59:59Z"),
    ZoneOffset.UTC
);
```

Nên thiết kế ứng dụng nhận `Clock` qua dependency injection để test có thể cung cấp clock cố định. Khi test HTTP với Spring TestContext, cấu hình test bean/clock override phù hợp và ghi lại timestamp/timezone trong reproduction bundle. Không tự ý chỉnh đồng hồ hệ thống CI vì có thể tác động Docker, TLS, Kafka và các test khác.

### 5.4. Fixture phải được commit khi hệ thống đọc ở luồng khác

Ví dụ:

1. JUnit tạo row customer trong transaction của test nhưng chưa commit.
2. Test gửi HTTP đến server thực trên `RANDOM_PORT`.
3. Controller chạy ở luồng server khác và không nhìn thấy row chưa commit.
4. Endpoint trả `404 Customer not found` dù test nghĩ customer đã được tạo.

Đây là lỗi **cấu hình tiền điều kiện/transaction của test**, chưa chứng minh logic customer lookup sai. Reproduction bundle phải nêu **thời điểm commit** và cách seed. Với HTTP/consumer, ưu tiên fixture đã commit bằng SQL/setup transaction riêng rồi cleanup rõ ràng.

## 6. Mẫu ví dụ JUnit + Spring TestContext + PostgreSQL Testcontainers

Giả sử ứng dụng Spring Boot cung cấp endpoint `POST /api/orders`. Nếu `quantity` lớn hơn `inventory.available_quantity`, hợp đồng dự kiến là **HTTP 409 Conflict** và **không lưu order**. Ví dụ minh họa một test tích hợp phát hiện trường hợp ứng dụng có thể trả 201 sai.

Ứng dụng giả định có migration tạo bảng:

- `inventory(sku, available_quantity)`, `sku` là khóa duy nhất.
- `orders(id, request_id, sku, quantity)`.
- JSON request gồm `requestId`, `sku`, `quantity`; response lỗi có `code` và `message`.

Các tên bảng và DTO là **hợp đồng minh họa**, cần điều chỉnh theo dự án trước khi chạy. Ví dụ sử dụng Java 17+, Spring Boot Test, JUnit Jupiter, AssertJ, Spring JDBC và Testcontainers PostgreSQL. Không chạy test này bằng H2 nếu mục tiêu là kiểm tra hành vi thật với PostgreSQL.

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
class OrderInsufficientStockIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("orders_it");

    @DynamicPropertySource
    static void dbProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired TestRestTemplate http;
    @Autowired JdbcTemplate jdbc;

    private String requestId;
    private String sku;

    @Test
    void orderBeyondAvailableStock_mustReturn409WithoutSaving() {
        String runId = "it-" + UUID.randomUUID();
        requestId = "order-" + runId;
        sku = "SKU-" + runId;
        int available = 2;
        int requested = 3;

        // GIVEN: DB fixture đã commit, có thể đọc bởi HTTP server.
        jdbc.update(
            "INSERT INTO inventory(sku, available_quantity) VALUES (?, ?)",
            sku, available
        );

        String actualStatus = "request not sent";
        Long matchingOrders = null;

        try {
            // WHEN: gọi HTTP thật, giữ nguyên request thực đã gửi.
            var payload = new CreateOrderRequest(
                requestId, sku, requested
            );
            ResponseEntity<OrderError> response =
                http.postForEntity(
                    "/api/orders", payload, OrderError.class
                );
            actualStatus = response.getStatusCode().toString();

            // OBSERVE: truy vấn DB sau HTTP response, không dựa vào
            // object trong persistence context của service.
            matchingOrders = jdbc.queryForObject(
                "SELECT COUNT(*) FROM orders WHERE request_id = ?",
                Long.class, requestId
            );

            // THEN: kỳ vọng của hợp đồng nghiệp vụ.
            assertThat(response.getStatusCode())
                .isEqualTo(HttpStatus.CONFLICT);
            assertThat(matchingOrders).isZero();

        } catch (RuntimeException | AssertionError failure) {
            // Chỉ in dữ liệu tổng hợp đã tạo trong test, không log secret.
            System.err.printf(
                "REPRO test=OrderInsufficientStockIT " +
                "requestId=%s sku=%s available=%d requested=%d " +
                "actualHttp=%s matchingOrders=%s postgresImage=%s%n",
                requestId, sku, available, requested,
                actualStatus, matchingOrders, "postgres:16-alpine"
            );
            throw failure;
        }
    }

    @AfterEach
    void cleanup() {
        // Giả định scenario này không phát outbox/event và không có FK
        // khác. Khi có side effect async, cleanup phải bao phủ chúng.
        if (requestId != null) {
            jdbc.update(
                "DELETE FROM orders WHERE request_id = ?", requestId
            );
        }
        if (sku != null) {
            jdbc.update(
                "DELETE FROM inventory WHERE sku = ?", sku
            );
        }
    }

    record CreateOrderRequest(
        String requestId, String sku, int quantity
    ) {}

    record OrderError(String code, String message) {}
}
```

### 6.1. Đoạn code thực sự lưu được điều gì?

- **Scenario identity:** tên test và `requestId`/`sku` riêng của lần chạy.
- **Fixture trước Act:** một SKU có tồn kho đúng 2.
- **Request kích hoạt:** `POST /api/orders` với `quantity = 3`.
- **Environment:** dùng PostgreSQL 16 image `postgres:16-alpine` thông qua Testcontainers và datasource động.
- **Quan sát:** HTTP status thực và số row `orders` khớp requestId.
- **Expected:** HTTP 409 và không lưu order.

Dữ liệu được in khi failure chỉ là **một phần reproduction bundle**. Để có exact replay, CI còn nên đính kèm commit SHA, migration version và test profile, đồng thời bảo đảm việc tạo lại DB sạch có thể dùng requestId cũ. Nếu lỗi chỉ xuất hiện với chính một phiên bản image đã bị cập nhật, nên ghi image digest trong metadata chạy CI khi có thể, thay vì chỉ tên tag.

### 6.2. Tại sao tách diagnostic khỏi assertion?

`try/catch` lưu trạng thái cần tái hiện rồi **ném lại lỗi** để JUnit giữ kết quả thất bại. Không được bắt `AssertionError` rồi trả về thành công hoặc tạo response giả. Giá trị `matchingOrders` được đọc *trước* assertion để kể cả khi HTTP status sai vẫn biết đã có row hay chưa.

Đây vẫn là ví dụ tối giản: nếu lời gọi HTTP thành công nhưng `jdbc.queryForObject` lỗi vì schema chưa sẵn sàng, exception và diagnostic cho thấy đọc DB đã hỏng; không được kết luận ứng dụng đã lưu sai khi chưa quan sát được row.

### 6.3. Cleanup và lưu chứng cứ không được mâu thuẫn

`@AfterEach` chạy sau test, vì vậy thông tin cần tái hiện phải được thu **trước khi cleanup**. Trong hệ thống thật, có thể có `order_items`, outbox, Kafka event và consumer ghi projection; cần dọn theo khóa định danh và đúng thứ tự FK/async. Nếu cleanup thất bại, JUnit cần báo thêm lỗi teardown, không được che hoặc bỏ lỗi gốc.

Không nên lưu **toàn bộ DB dump không kiểm soát** chỉ để có thể tái hiện một case: dễ chứa PII và dữ liệu test khác. Ưu tiên một **recipe tạo fixture** cùng snapshot những trường thực sự tham gia điều kiện sai.

## 7. Reproduction bundle: bản ghi tối thiểu có thể chuyển giao

Một bản ghi tái hiện nên ngắn, có cấu trúc, gắn với CI artifact và tránh secret. Dưới đây là định dạng YAML minh họa, **không phải metadata của bài học**:

```yaml
reproduction:
  test: "OrderInsufficientStockIT.orderBeyondAvailableStock_mustReturn409WithoutSaving"
  ci_job: "orders-it-1842"
  commit: "<commit-sha-of-actual-failed-run>"
  profile: "integration-test"

environment:
  java: "17"
  spring_boot: "<version-from-build>"
  postgres_image: "postgres:16-alpine"
  postgres_image_digest: "<resolved-image-digest-if-recorded>"
  migrations: ["V001", "V002", "V003"]
  timezone: "UTC"
  db_isolation: "fresh-test-database"

fixture_before_act:
  inventory:
    - sku: "SKU-it-91a3"
      available_quantity: 2
  orders_for_request_id: 0
  fixture_committed: true

trigger:
  sequence: 1
  protocol: "HTTP"
  method: "POST"
  path: "/api/orders"
  content_type: "application/json"
  body:
    requestId: "order-it-91a3"
    sku: "SKU-it-91a3"
    quantity: 3

expected:
  http_status: 409
  orders_count: 0

observed:
  http_status: 201
  orders_count: 1
  request_id: "order-it-91a3"

replay:
  setup: "Khởi động DB test mới và áp dụng migrations nêu trên"
  seed: "Chèn inventory SKU-it-91a3, available_quantity=2"
  act: "Gửi lại POST trong mục trigger"
  assert: "HTTP 409 và không có row orders cho requestId"
  cleanup: "Xóa dữ liệu theo requestId/SKU trong DB test"
```

**Không chép placeholder làm dữ liệu thật**: `commit`, version, image digest và migration phải được điền từ lần CI thất bại. Nếu không thể xác định chúng, ghi `unknown` và nêu hạn chế; không tự bịa số phiên bản. `orders_for_request_id: 0` chỉ có ý nghĩa khi đã quan sát trước Act trên đúng datasource/schema.

Bản ghi YAML này không thay thế log lỗi, test source hoặc migration. Nó là **mục lục những yếu tố cần tái tạo** và đường dẫn suy luận: dữ liệu → thao tác → expected/actual.

### Dữ liệu nên giữ trực tiếp và dữ liệu nên tham chiếu

| Giữ trực tiếp trong bundle | Tham chiếu hoặc tái tạo |
|---|---|
| Test ID, requestId/eventId giả lập, giá trị fixture tổng hợp | Source test tại commit SHA; không sao chép toàn bộ repository |
| HTTP method/path và body đã làm sạch | Token test được cấp mới qua công cụ CI |
| Seed, clock, timezone, thứ tự hành động | Mật khẩu DB, API key, client secret |
| Tên image/tag/migration và trạng thái readiness | Binary image tải từ registry đã kiểm tra digest |
| Expected/actual, exception type, correlation ID | Full logs được lưu ở nơi kiểm soát truy cập và thời gian giữ |
| Stub mapping tối thiểu đã dùng | Dữ liệu thật từ production; thay bằng fixture tổng hợp cùng tính chất |

## 8. Ghi input trước Act và bằng chứng sau Act

Nếu chỉ bắt log khi assertion fail, ứng dụng có thể đã thay đổi database, phát message hoặc cleanup mất dữ liệu. Một chiến lược rõ ràng:

```mermaid
flowchart TD
    A["Tạo runId và fixture"] --> B["Ghi cấu hình + input trước Act"]
    B --> C["Commit fixture / xác minh precondition"]
    C --> D["Kích hoạt request hoặc message"]
    D --> E["Thu response, DB/broker observations"]
    E --> F{"Assertions pass?"}
    F -- "Có" --> G["Giữ log tối thiểu"]
    F -- "Không" --> H["Xuất reproduction bundle đã che secret"]
    G --> I["Cleanup"]
    H --> I
```

**Snapshot trước Act:** ghi fixture value và key, không chờ đến sau Act rồi mới đọc `inventory.available_quantity` vì business logic có thể đã giảm số tồn kho. Đối với database, có thể kiểm tra `COUNT(*)` trước và sau để chứng minh assertion không bị dữ liệu cũ làm pass sai.

**Observe sau Act:** ghi response, status, event ID, row count, SQLState hoặc consumer error kèm timestamp/ID. Đây là đầu ra cần để xác định ranh giới lỗi, không phải input gốc.

**Cleanup cuối:** thực hiện ngay cả khi fail, nhưng không xóa/rewrite bundle đã tạo. Nếu phải giữ database cho điều tra chuyên sâu, chỉ làm trong môi trường test cô lập có kiểm soát và sau khi được phép; mặc định sử dụng recipe tạo lại trạng thái sẽ an toàn và rẻ hơn.

## 9. Tái hiện thất bại do messaging, timing và concurrency

Không phải mọi lỗi chỉ cần một JSON request và một row SQL. Với messaging và concurrency, **đầu vào theo thời gian** là một phần của scenario.

### 9.1. Kafka và consumer

Giả sử test phát hai bản `OrderCreated` cùng `eventId` để xác minh idempotency. Bundle cần ghi:

- Topic, event key và `eventId`; payload/schema version của từng record.
- Thứ tự phát, số lần phát, khoảng cách tương đối hoặc điều kiện đồng bộ giữa các lần.
- Consumer group và offset policy; trạng thái DB trước khi gửi record.
- Broker/Testcontainers image và topic configuration có liên quan.
- Row/projection trước và sau khi consumer xử lý, deadline của Awaitility.
- Lỗi serialization/handler và correlation ID từ logs.

Để tái lập, tạo group ID mới hoặc reset offset trong môi trường cô lập theo mục tiêu test. Không kỳ vọng offset Kafka vật lý của lần chạy mới trùng tuyệt đối, vì nó phụ thuộc lịch sử topic.

### 9.2. Chờ bất đồng bộ bằng điều kiện được assert

```java
await()
    .atMost(Duration.ofSeconds(20))
    .pollInterval(Duration.ofMillis(200))
    .untilAsserted(() -> {
        Long count = jdbc.queryForObject(
            """
            SELECT COUNT(*) FROM order_projection
            WHERE event_id = ?
            """,
            Long.class, eventId
        );
        assertThat(count).isEqualTo(1L);
    });
```

Đoạn mã minh họa giả định có bảng `order_projection(event_id)` và `eventId` đã được tạo. Timeout sau 20 giây **không chứng minh Kafka hỏng**: có thể producer chưa gửi, consumer chưa ready, transaction chưa commit, mapping sai hoặc test probe đọc sai DB. Để replay, ghi cả điều kiện chờ, deadline, trạng thái broker và dấu vết event.

### 9.3. Race condition cần lịch thực thi có thể kiểm soát

Ví dụ hai HTTP request cùng `idempotencyKey` đi vào service song song khiến tạo hai order. Ghi một danh sách hai request không đủ nếu lỗi chỉ xảy ra khi hai transaction cùng vượt qua kiểm tra “chưa tồn tại”.

Nên xây scenario có **barrier/latch ở điểm đồng bộ đã được thiết kế cho test**, hoặc dùng executor với cơ chế phát tín hiệu hai request đã bắt đầu. Ghi số worker, isolation level, key chung, điều kiện phát cùng lúc và số lần tái hiện. Đừng sử dụng `Thread.sleep(100)` như một đảm bảo race sẽ xảy ra; đây chỉ là khoảng chờ tương đối, phụ thuộc lịch của OS và CI.

### 9.4. Thời điểm thật và thứ tự logic

Với các sự kiện async, timestamp có thể hữu ích để điều tra nhưng **thứ tự nhân quả** thường quan trọng hơn milliseconds tuyệt đối:

```text
t0: fixture inventory committed
t1: POST /orders accepted
t2: orders row committed
t3: outbox event published
t4: consumer received event
t5: projection assertion timeout
```

Nếu không quan sát được t3 hoặc t4, ghi rõ `not observed` thay vì tự điền thứ tự lý tưởng. Đây là phần quan trọng để tránh gán nhầm nguyên nhân khi replay.

## 10. Những biến môi trường thường bị quên

Mỗi trường chỉ cần ghi khi có khả năng ảnh hưởng đến test hoặc khi là điều kiện phiên bản cần thiết:

| Nhóm | Cần lưu hoặc mô tả | Cách không nên làm |
|---|---|---|
| Source/build | Commit SHA, test class/method, JDK, dependency versions cần thiết | Ghi “bản mới nhất” mà không có SHA. |
| Spring | Active profiles, feature flags, property override liên quan | Dump mọi environment variable có secret. |
| Database | Engine/image, migration identifiers, schema, transaction/isolation | Chỉ nói “PostgreSQL” khi bug liên quan schema/version. |
| HTTP | Base URL logic, port động được cấp nếu cần log, content type/contract | Hard-code host port của Testcontainers cho lần replay sau. |
| Messaging | Broker image, topic/group, serializer/schema version | Cho rằng broker started đồng nghĩa consumer đã sẵn sàng. |
| Time/locale | Clock, timezone, locale, currency/rounding policy | Dựa vào giờ hiện tại của máy CI. |
| Runtime | Parallelism, retry/backoff, timeout, test order khi nghi race | Tăng timeout vô hạn mà không điều tra. |
| External doubles | Mock stubbing, HTTP stub mappings/delay, reset state | Suy ra behavior thực của provider từ một stub. |
| Runner | OS/architecture, Docker availability, resource limit nếu ảnh hưởng | Coi mọi lần CI fail là bug sản phẩm. |

**Lưu ý cấu hình động:** `@DynamicPropertySource` và Testcontainers sinh JDBC URL, mapped port hoặc Kafka bootstrap server dựa trên lần chạy. Trong bundle, ghi **đường cấu hình** và endpoint đã chọn khi cần điều tra; lúc replay phải lấy endpoint mới do container cung cấp, không cứng hóa cổng cũ.

## 11. Quy trình thực hiện khi CI có một test thất bại

### Bước 1 — Định danh đúng lần chạy

Lưu build ID, job ID, commit SHA, tên test, thời điểm và kết quả. Nếu pipeline tự retry, phải phân biệt **lần fail đầu** và **lần retry**, không ghi đè evidence của lần fail.

### Bước 2 — Xác nhận giai đoạn fail

Xác định lỗi xảy ra ở Docker/Testcontainers startup, Spring context/migration, fixture setup, request execution, async outcome hay assertion. Nếu Docker chưa provision được, chưa có dữ liệu để kết luận sản phẩm sai; reproduction recipe lúc đó cần mô tả hạ tầng runner.

### Bước 3 — Trích đúng Given

Lưu fixture đã seed và trạng thái trước Act: số row, business key, giá trị quan trọng, commit status, stub mappings và clock. Dùng query có filter theo `requestId`/`eventId` để tránh lẫn dữ liệu của bài khác.

### Bước 4 — Trích đúng When

Ghi chính xác request/message cùng thứ tự thực thi và chính sách retry. Nếu dùng HTTP client thực, cần mô tả header/JSON thực gửi, không chỉ DTO dự định xây dựng.

### Bước 5 — Trích đúng Then

Ghi expected/actual và bằng chứng gần ranh giới lỗi: response body đã làm sạch, SQLState, message key/topic, consumer exception, trạng thái row. Gắn correlation ID để nối HTTP với database/messaging.

### Bước 6 — Giảm bộ dữ liệu mà vẫn giữ lỗi

Bắt đầu từ fixture đã fail; bỏ dần các row/field không ảnh hưởng, chạy lại trong môi trường test cô lập. Nếu bỏ một field khiến lỗi biến mất, đó là tín hiệu rằng field ấy cần giữ lại. Đây là **tối giản hóa reproduction**, không phải sửa assertion cho pass.

### Bước 7 — Thực hiện replay

Dựng đúng engine/version, chạy migrations, seed fixture đã ghi, cấu hình clock/stubs và gửi lại trigger. Theo dõi kết quả có trùng failure signature không. Nếu chưa tái hiện, ghi rõ khác biệt (timing, payload, image, profile) rồi điều tra tiếp.

### Bước 8 — Chuyển thành regression test ổn định

Sau khi sửa nguyên nhân, giữ scenario tối thiểu: Given đủ, Act qua ranh giới cần bảo vệ và Then dựa trên outcome quan sát được. Bảo đảm chạy đơn lẻ, chạy suite và CI không phụ thuộc dữ liệu cũ; lưu các yếu tố cần replay làm fixture, không phụ thuộc artifact một lần chạy.

## 12. Các sai lầm thường khiến không thể tái hiện lỗi

### 12.1. Chỉ gửi stack trace hoặc ảnh chụp assertion

`Expected 201 but was 500` không cho biết request body và database state. Bổ sung request/fixture đã làm sạch, version, correlation ID và server root cause.

### 12.2. Không lưu ID và seed đã sinh ngẫu nhiên

Test dùng `UUID.randomUUID()` hoặc Faker, rồi chỉ báo “một khách hàng bất kỳ bị lỗi”. Ghi giá trị thực, seed, thư viện/phiên bản và thứ tự sinh khi có ảnh hưởng.

### 12.3. Lưu trạng thái DB sau khi đã có side effect

Inventory còn 0 sau request không chứng minh inventory ban đầu bằng 0. Ghi snapshot/fixture **trước** Act, sau đó mới ghi postcondition.

### 12.4. Coi dữ liệu đã rollback là không liên quan

Transaction của JUnit có thể rollback trong test service cùng luồng, nhưng HTTP server và Kafka consumer có transaction riêng. Nếu data setup chưa commit, producer/consumer không nhìn thấy fixture; cần ghi transaction boundary và thời điểm commit.

### 12.5. Chỉ giữ một request khi lỗi xảy ra theo chuỗi

Bug về idempotency, retry, state machine hoặc duplicate event cần thứ tự request/message và trạng thái giữa các bước. Gói reproduction phải diễn đạt chuỗi, không tách request cuối khỏi lịch sử.

### 12.6. Chép nguyên secret/PII vào artifact CI

API key, Authorization header, cookie, dữ liệu thanh toán hoặc thông tin cá nhân không phải dữ liệu nên lưu để replay. Dùng test token được cấp lại, tài khoản giả lập, redaction và dữ liệu tổng hợp có cùng đặc trưng gây lỗi.

### 12.7. Hard-code thông tin container của lần fail

Port host của `PostgreSQLContainer` và Kafka bootstrap server có thể đổi giữa lần chạy. Khi replay lấy endpoint mới từ Testcontainers; dùng tag/digest và migrations để tái tạo dependency, không dùng nguyên host port cũ.

### 12.8. Chạy lại toàn test đến khi xanh rồi xóa log lần đầu

“Pass on retry” không chứng minh root cause đã hết. Có thể là race, fixture leak hoặc dependency readiness. Giữ bằng chứng lần fail, số lần retry và khoảng chờ.

### 12.9. Fixture builder tự tính expected bằng code sản phẩm

Nếu fixture gọi chính pricing/calculation implementation để tính expected, test có thể lặp lại lỗi và vẫn pass. Kỳ vọng phải đến từ hợp đồng nghiệp vụ độc lập; reproduction bundle nên chứa cả input và expected rõ.

### 12.10. Giữ quá nhiều dữ liệu mà không có hướng dẫn chạy lại

Một database dump hàng gigabyte không thay thế lệnh migration, fixture seed và request trigger. Người nhận cần một recipe **nhỏ, an toàn và có thứ tự**, đồng thời biết artifact nào chỉ phục vụ chẩn đoán.

## 13. Bài thực hành: tái hiện một lần fail không ổn định

**Bối cảnh:** trong CI, test `duplicateOrder_shouldNotCreateSecondOrder` thỉnh thoảng thất bại. Ứng dụng nhận hai request `POST /api/orders` cùng `requestId`, ghi PostgreSQL, phát Kafka event và consumer tạo projection.

### Đề bài

1. Hãy liệt kê **input bắt buộc** để tái hiện: requestId, body, trạng thái `orders` trước Act, phiên bản migration, test profile, Kafka topic/group, retry policy và cách hai request được phát.
2. Phân biệt những dữ liệu **đầu vào** với **bằng chứng sau Act** như HTTP status của từng request, hai orderId, outbox events và projection row count.
3. Thiết kế fixture với requestId riêng và DB cô lập. Khi replay chính xác, sử dụng lại ID cũ trong môi trường mới.
4. Viết một recipe dùng đồng bộ có kiểm soát thay vì `Thread.sleep(50)` để tăng khả năng chạm đúng điểm race.
5. Giải thích vì sao test chỉ assert “ít nhất một order tồn tại” không phát hiện duplicate, và thay bằng assertion `COUNT(*) == 1` trên đúng requestId.
6. Nêu phương án cleanup đảm bảo dữ liệu của hai request và các message async không bị để lại sau khi test fail.
7. Xác định thông tin cần che khỏi artifact CI nếu hệ thống có auth token hoặc customer data.

### Phiếu điều tra mẫu

| Trường | Giá trị hoặc việc cần thu thập |
|---|---|
| Test + commit | `duplicateOrder_shouldNotCreateSecondOrder` tại commit chạy CI thực tế |
| Given | Không có order với requestId; customer/stock fixture đã commit |
| When | Hai POST cùng requestId, payload tương ứng, thứ tự và điều kiện đồng bộ |
| Database | PostgreSQL image/version, migration, isolation level |
| Broker | Kafka image, topic/group, eventId/key, consumer trạng thái ban đầu |
| Expected | Chỉ một order, một kết quả hiệu lực nghiệp vụ theo hợp đồng idempotency |
| Observed | HTTP status từng request, order count/IDs, event/projection count |
| Timing | Concurrency level, trigger/barrier, transaction timing đã quan sát |
| Replay | Tạo DB/topic sạch, seed, phát hai request, chờ kết quả cuối, so sánh |
| Cleanup | Xóa theo test ID, chờ side effect hoặc cô lập tài nguyên và hủy |

**Hướng phân tích:** nếu gửi tuần tự hai request không tái hiện lỗi nhưng gửi đồng thời lại tạo hai order, đặc điểm concurrency là một **đầu vào quyết định**. Cần giữ điều kiện cạnh tranh trong regression test. Nếu fail chỉ vì test khác dùng chung requestId, sửa cô lập fixture chứ không suy ra lỗi idempotency của sản phẩm.

## 14. Checklist review reproduction bundle

- [ ] Có test ID, commit, CI job và failure signature rõ ràng?
- [ ] Có ghi request/message thật đã gửi, gồm method/path/body/header nghiệp vụ cần thiết?
- [ ] Fixture trước Act đủ để tạo đúng nhánh: key, FK, số lượng, trạng thái và thứ tự seed?
- [ ] Các fixture cần cho HTTP server/consumer đã commit trước khi chúng đọc?
- [ ] Các giá trị sinh ngẫu nhiên, seed, clock/timezone đã được lưu khi có liên quan?
- [ ] Có mô tả mock/stub/fake và response/delay thật sự đã cấu hình?
- [ ] Dependency engine/image, migration, Spring profile, feature flags có đủ thông tin replay?
- [ ] Với async, đã ghi topic/group/key/schema/offset policy, thứ tự publish và deadline?
- [ ] Với concurrency, đã ghi số request, điều kiện đồng bộ và điểm cạnh tranh?
- [ ] Expected và actual được tách riêng, gắn với assertion/điểm quan sát?
- [ ] Có công thức dựng môi trường sạch, seed, Act, Assert và cleanup?
- [ ] Log/artifact được làm sạch PII và secret; chỉ giữ dữ liệu tối thiểu có liên quan?
- [ ] Có phân biệt exact replay với equivalent replay và giới hạn của lần tái hiện?
- [ ] Khi retry, đã giữ kết quả thất bại đầu thay vì chỉ giữ lần pass?
- [ ] Bài regression sau sửa lỗi không còn phụ thuộc dữ liệu hoặc thứ tự test khác?

## 15. Câu hỏi tự kiểm tra

**1. Chỉ có HTTP 500 và stack trace đã đủ tái hiện lỗi chưa?** Thường chưa; cần request, trạng thái fixture trước Act, cấu hình/version và root cause để dựng lại cùng điều kiện.

**2. UUID ngẫu nhiên có giúp test tái lập tuyệt đối không?** Không. Nó giúp cô lập; muốn exact replay cần ghi ID đã sinh và dùng lại trong môi trường test sạch. Với equivalent replay có thể dùng ID mới nhưng giữ cùng đặc tính đầu vào.

**3. Vì sao phải ghi inventory trước khi gửi đơn?** Vì request có thể cập nhật inventory; giá trị sau Act không nhất thiết phản ánh tiền điều kiện khiến nhánh nghiệp vụ được chọn.

**4. Lỗi consumer Kafka timeout có thể được tái hiện chỉ bằng request HTTP không?** Không phải lúc nào cũng được; có thể cần topic, group, event payload, assignment, transaction, trạng thái consumer và thời điểm phát.

**5. Tại sao `@Transactional` của test HTTP không bảo đảm fixture đã commit hoặc cleanup mọi dữ liệu?** HTTP server xử lý ở luồng khác với transaction JUnit; dữ liệu chưa commit có thể vô hình, còn dữ liệu server đã commit không bị rollback cùng transaction test.

**6. Có nên lưu token truy cập đã dùng khi test fail?** Không. Nên giữ role/claim, thời hạn/đặc tính ảnh hưởng và cách tạo token thử mới, che token thật và thông tin cá nhân.

**7. Seed có luôn tái hiện được giá trị sinh ngẫu nhiên không?** Không nếu thuật toán, phiên bản thư viện hoặc thứ tự gọi đã thay đổi; vì vậy cần ghi cả giá trị thực sinh ra khi chúng quan trọng.

**8. Vì sao phải lưu thứ tự và điều kiện đồng bộ cho bug concurrency?** Vì hai payload giống nhau có thể cho kết quả khác khi giao dịch chạy tuần tự hoặc đồng thời; lịch thực thi là một phần của đầu vào.

**9. Khi nào nên giảm dữ liệu từ lần fail?** Sau khi đã bảo toàn reproduction và có khả năng chạy lại, loại bớt field/row không liên quan để tạo regression nhỏ, dễ hiểu, nhưng vẫn giữ được failure signature.

**Kết luận:** Muốn tái hiện kết quả thất bại của integration test, hãy ghi **đầu vào và trạng thái trước Act**, **hành động thực sự đã gửi**, **cấu hình dependency và thời gian**, cùng **expected/actual và dấu vết lỗi**. Một reproduction bundle ngắn, có fixture độc lập, transaction rõ, seed/ID kiểm soát và hướng dẫn replay giúp nhóm chuyển một lần CI đỏ thành một lỗi có thể điều tra, sửa và bảo vệ bằng regression test ổn định.
