# Kiểm tra outbox hoặc Saga khi có lỗi giữa chừng

> **Chương:** Thực hành tổng hợp  
> **Module:** `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` — học thiết kế kiểm thử tích hợp để xác minh tương tác thật giữa API, service, database, messaging và phụ thuộc bên ngoài. Bài kết hợp JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu để tạo bộ test có giá trị trong CI.

## Mục tiêu học tập

Sau bài thực hành, bạn có thể:

1. Phân biệt **transactional outbox** với **Saga**: bài toán nào dùng mỗi mẫu và vì sao một mẫu không thay thế hoàn toàn mẫu kia.
2. Vẽ timeline từ HTTP request đến commit PostgreSQL, ghi outbox, Kafka broker acknowledgement, consumer effect, hoặc chuỗi reserve–charge–compensate.
3. Liệt kê **failure window** trước commit, sau commit, trong gửi message, sau broker ACK nhưng trước khi mark đã gửi, và sau remote side effect nhưng trước response.
4. Thiết kế **oracle độc lập** từ yêu cầu nghiệp vụ, chọn đúng boundary để assert: HTTP, business DB, outbox, Kafka record, inbox/consumer DB, provider ledger và Saga state.
5. Dùng Spring Boot/JUnit, Testcontainers PostgreSQL, Spring transaction và kiểm soát failpoint để làm lỗi xảy ra ở một mốc cụ thể thay vì sleep ngẫu nhiên.
6. Chứng minh **business write + outbox insert cùng commit hoặc rollback cùng nhau**, không suy durability từ `repository.save` hay response code đơn độc.
7. Kiểm tình huống publish thất bại, relay retry và broker nhận cùng logical event nhiều lần; dùng `eventId` ổn định để chống **double business effect** ở consumer.
8. Viết một Saga có **trạng thái bền vững**, idempotency key, bước bù trừ, deadline và xử lý kết quả remote `UNKNOWN`; tránh giả định compensation là database rollback toàn cục.
9. Dùng WireMock hoặc stateful fake để mô phỏng provider báo lỗi trước tác động, timeout sau tác động, response mất và compensation thất bại.
10. Phân biệt at-least-once delivery, exactly-once **logical effect**, event duplicate, ordering và thời điểm xác nhận kết quả.
11. Cô lập dữ liệu, Kafka topic/group, provider fake và worker scheduler để suite có thể chạy ổn định trong CI.
12. Ghi report có expected/actual, error stage, correlation IDs, retries, final state và giới hạn kết luận; không lộ token, secret hoặc dữ liệu cá nhân.

## 1. Bối cảnh thực hành: đăng ký khóa học có thanh toán

Hệ thống có chức năng đăng ký khóa học:

- Client gửi `POST /enrollments` với một `Idempotency-Key`.
- Ứng dụng ghi `enrollments` và một `EnrollmentCreated` trong bảng outbox **cùng PostgreSQL transaction**.
- Relay đọc outbox và gửi sự kiện vào Kafka.
- Consumer `LearningProgress` nhận sự kiện và tạo progress record. Kafka có thể giao lại record.
- Nếu khóa học có phí, một workflow khác cần **giữ chỗ** tại Inventory Service, **thu tiền** tại Payment Service và **xác nhận** enrollment. Các bước có remote effects nên cần Saga/compensation.

Hai luồng:

```mermaid
flowchart LR
    C["Client POST enrollment"] --> A["Enrollment API"]
    A --> T[("PostgreSQL: enrollments + outbox")]
    T --> R["Outbox Relay"]
    R --> K["Kafka EnrollmentCreated"]
    K --> P["Progress Consumer"]
    P --> D[("Progress + Inbox DB")]
```

```mermaid
flowchart LR
    C["Client starts paid enrollment"] --> S["Saga orchestrator"]
    S --> I["Inventory: reserve seat"]
    I --> M["Payment: charge"]
    M --> F["Enrollment: confirm"]
    M -. "Failure / uncertain outcome" .-> Q["Query / reconcile"]
    Q -. "Compensate when required" .-> B["Release seat / refund payment"]
    B --> S
```

**Phân biệt:** Outbox giải quyết việc **atomic persist một business state và ý định phát message** trong cùng một database. Saga quản lý **một business transaction phân tán** gồm nhiều local transactions, có thể phải bù trừ khi có lỗi. Một Saga có thể dùng transactional outbox để phát commands/events bền vững; đây là hai mẫu **bổ trợ nhau**, không phải hai cách gọi cho cùng cơ chế.

## 2. Đề bài, phạm vi và giả định

### 2.1. Contract cơ bản

Giả định enrollment command có dữ liệu:

```json
{
  "courseId": "bc5d1335-dd10-47fd-a393-14678344c90c",
  "learnerSub": "synthetic-learner-01"
}
```

Với một `Idempotency-Key=K` chưa dùng, API tạo enrollment `E`, response:

```http
HTTP/1.1 201 Created
Location: /enrollments/8caa16ac-e64e-4b0c-bf98-e124c17fc18f
Content-Type: application/json

{
  "enrollmentId": "8caa16ac-e64e-4b0c-bf98-e124c17fc18f",
  "status": "PENDING_ACTIVATION"
}
```

Hợp đồng minh họa cho biết command đã tạo **enrollment local** và outbox intent; **không** bảo đảm consumer downstream xử lý xong ở thời điểm 201. Nếu sản phẩm định nghĩa kết quả khác, test phải theo contract thực thay vì lấy ví dụ này làm chuẩn bắt buộc.

### 2.2. Bất biến bắt buộc

| Bất biến | Ký hiệu | Khi quan sát |
| --- | --- | --- |
| Không có outbox `EnrollmentCreated` nếu enrollment transaction rollback | O1 | Sau transaction |
| Có đúng một business row và một **logical outbox intent** khi command commit | O2 | PostgreSQL primary sau response |
| Event có `eventId`/`enrollmentId` không đổi qua relay retry | O3 | Outbox → Kafka |
| Kafka giao trùng không tạo hai progress business effects | O4 | Consumer DB/inbox sau redelivery |
| Saga không xác nhận enrollment khi chưa có inventory hold + payment outcome đã xác minh | S1 | Saga state và remote ledgers |
| Sau lỗi thu tiền chắc chắn trước remote effect, chỗ giữ phải được release/bù trừ | S2 | Inventory ledger + Saga state |
| Khi remote request đã có thể tạo effect nhưng response mất, không kết luận “không bị thu tiền” | S3 | Provider lookup/reconciliation |
| Saga compensation cũng có thể fail; trạng thái phải **có thể retry/recover** | S4 | Durable Saga state + attempts |
| Mỗi test chỉ sửa/xóa dữ liệu nó sở hữu | I1 | Test setup/teardown |

**Oracle** lấy từ fixture/business rules và state machine, không chỉ so hai values do cùng implementation tạo ra. Nếu response và DB cùng sai status, phép so response==DB vẫn có thể pass.

### 2.3. Không kiểm những gì?

Bài tập minh họa **không** chứng minh:

- Exactly-once physical Kafka delivery.
- Atomic transaction giữa PostgreSQL và Kafka.
- Distributed ACID rollback giữa Inventory, Payment và Enrollment.
- SLA/p95 latency production.
- Authentication/authorization đa tenant trừ khi bổ sung security tests riêng.
- Nhà cung cấp thật đã commit side effect nếu chỉ dùng WireMock không có stateful ledger.
- Khả năng survive process crash nếu scheduler/worker chỉ sống trong memory và không có recovery worker.

Ghi rõ các boundary không kiểm là `NOT_IN_SCOPE` trong CI report.

## 3. Cắt timeline thành các failure window

### 3.1. Outbox timeline

```mermaid
sequenceDiagram
    participant C as Client
    participant A as Enrollment API
    participant D as PostgreSQL
    participant R as Relay
    participant K as Kafka broker
    participant P as Progress Consumer
    C->>A: POST, Idempotency-Key=K
    A->>D: BEGIN; INSERT enrollment E
    A->>D: INSERT outbox event V
    A->>D: COMMIT
    D-->>A: COMMIT OK
    A-->>C: HTTP 201 / E
    R->>D: Read pending outbox V
    R->>K: Send V
    K-->>R: ACK
    R->>D: Mark V published
    K->>P: Deliver V (possibly redeliver)
    P->>P: Upsert progress + inbox(V) transaction
```

Các fault windows quan trọng:

- **W0 — trước business INSERT:** validate/auth reject. Không ghi row/outbox.
- **W1 — sau business INSERT nhưng trước outbox INSERT:** exception phải rollback business row.
- **W2 — sau outbox INSERT nhưng trước COMMIT:** exception phải rollback **cả hai**.
- **W3 — sau COMMIT nhưng HTTP response thất lạc:** database có thể commit dù client timeout; dùng stable idempotency key/query.
- **W4 — relay gặp lỗi trước Kafka ACK:** outbox vẫn pending/retryable, có thể chưa có broker record hoặc ACK chưa tới; không tự khẳng định zero messages.
- **W5 — Kafka đã ACK nhưng relay chết trước mark published:** broker có record, outbox vẫn pending; retry có thể gửi **trùng logical event V**.
- **W6 — consumer commit business effect nhưng offset ACK fail:** Kafka có thể redeliver V, inbox phải chặn duplicate.
- **W7 — consumer nhận record sai schema/payload:** không commit sai progress; xử lý retry/DLT theo contract.

### 3.2. Saga timeline

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Saga DB/Orchestrator
    participant I as Inventory
    participant P as Payment
    C->>S: Start enrollment saga K
    S->>S: Persist STARTED
    S->>I: Reserve seat, key=K:reserve
    I-->>S: Hold H
    S->>S: Persist SEAT_HELD + H
    S->>P: Charge, key=K:charge
    P-->>S: Charge accepted / receipt R
    S->>S: Persist CHARGED + R
    S->>S: Confirm enrollment
    S->>S: Persist COMPLETED
    Note over S,I: On known charge failure: release H
    Note over S,P: On timeout: outcome UNKNOWN, reconcile by key
```

Những đoạn khó:

- Reserve có effect, response lost: inventory hold có thể tồn tại dù Saga chưa ghi `holdId`.
- Charge có effect, response lost: **không retry với key mới**, không tự refund nếu chưa biết trạng thái charge.
- Sau charge thành công nhưng confirm enrollment lỗi: cần compensation (refund + release) hoặc quy trình reconcile, có thể phải retry compensation.
- Compensation trả timeout: release/refund có thể đã xảy ra; query trạng thái bằng stable key.
- Orchestrator restart sau mỗi bước: phải đọc state bền vững để tiếp tục đúng stage, không chạy lại với random key.
- Remote timeouts không có nghĩa remote operation đã rollback.

## 4. Chọn mức kiểm thử và điểm quan sát

| Mục tiêu | Hạ tầng thật/giả phù hợp | Assertion mạnh | Không được suy |
| --- | --- | --- | --- |
| O1/O2 atomic outbox | Spring transaction + PostgreSQL Testcontainers | Committed business/outbox rows theo `requestId` | Kafka đã nhận |
| W3 response lost | HTTP + PostgreSQL | Query theo idempotency key, không duplicate | Timeout = rollback |
| W4 publish failure | Relay + Kafka/fault adapter + DB | Outbox retryable, attempts/effect scoped | Broker tuyệt đối chưa nhận |
| W5 ACK-before-mark | Kafka Testcontainers + relay faultpoint | Same `eventId` có thể xuất hiện hai physical records | Consumer double effect |
| W6 consumer redelivery | Kafka + consumer DB | Một inbox key, một progress effect | Chỉ một Kafka record |
| S2 known payment failure | Stateful provider fake + Saga DB | Hold được release, terminal compensated | ACID rollback trên cả hệ thống |
| S3 payment response lost | Stateful fake ledger + Saga | `UNKNOWN` → lookup by key → đúng result | Timeout = không thu tiền |
| S4 compensation failure | Saga DB + failure injection | Durable retry state, eventual compensated | Bù trừ phải ngay lập tức thành công |
| CI isolation | Synthetic IDs/topic/group/provider data | Tests độc lập, cleanup scoped | Container riêng cho mọi method là cần thiết |

Nên chia bài tập thành các test classes có scope rõ ràng: `EnrollmentOutboxIT`, `EnrollmentRelayKafkaIT`, `ProgressConsumerIT`, `PaidEnrollmentSagaIT`. Không cần nhồi mọi dependency vào một `@SpringBootTest` khổng lồ chỉ để gọi là “end-to-end”.

## 5. Chuẩn bị project và dependency

### 5.1. Stack tham khảo

- Java 17+, Spring Boot 3.2+; JDBC + Spring Transaction.
- JUnit Jupiter, AssertJ, Awaitility, Spring TestContext.
- PostgreSQL 16 Testcontainers; Flyway hoặc Liquibase chạy migration thật.
- Kafka broker/Testcontainers và Spring Kafka **chỉ cho bài relay/consumer**.
- WireMock tại dynamic port hoặc provider fake có ledger **cho Saga**.
- Docker daemon/CI runner hỗ trợ Testcontainers.
- Test data synthetic, không dùng token/PII production.

Thí dụ Gradle Kotlin DSL:

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.boot:spring-boot-starter-jdbc")
    implementation("org.springframework.kafka:spring-kafka")
    implementation("org.flywaydb:flyway-core")
    runtimeOnly("org.postgresql:postgresql")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.boot:spring-boot-testcontainers")
    testImplementation("org.testcontainers:junit-jupiter")
    testImplementation("org.testcontainers:postgresql")
    testImplementation("org.testcontainers:kafka")
    testImplementation("org.awaitility:awaitility")
    testImplementation("org.wiremock:wiremock:3.9.2")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher")
}

tasks.withType<Test>().configureEach {
    useJUnitPlatform()
}
```

Đây là cấu hình tham khảo: các versions/BOM, tên artifact Kafka container và WireMock có thể khác theo project; dùng dependency management thống nhất, kiểm phiên bản thích hợp trước khi build. Với một số Flyway version mới, PostgreSQL adapter có thể phải khai báo riêng. Bài này không chạy build; snippets cần được đặt vào source files/migration của project mẫu trước khi biên dịch.

### 5.2. Luật fixture và CI

- Mỗi test có `testRunId`, `requestId`, `enrollmentId`/`eventId` synthetic.
- Không đếm tất cả rows trên database/topic dùng chung; luôn filter theo ID của test.
- Không `TRUNCATE CASCADE` shared DB.
- Không reset WireMock server shared trong hai tests parallel.
- Kafka test consumer dùng group riêng, offset/readiness được xác định.
- Test thực sự tạm dừng worker tại failpoint: phải release trong `finally`.
- Không đặt `@Transactional` trên JUnit test method rồi kỳ vọng server thread/Kafka consumer bị rollback.
- Không chứa secret/auth token hoặc dữ liệu học viên thật trong logs, CI reports.
- Với chaos/restart test: dùng container/broker riêng hoặc group CI riêng.

## 6. Phần A — Outbox schema và business transaction

### 6.1. Migration PostgreSQL

Mô hình giản lược có `enrollments`, `outbox_events` và `learning_progress`. Trong production, consumer thường sở hữu database khác; đặt progress trong schema cùng container ở đây **chỉ để dạy test orchestration** và phải ghi rõ scope.

```sql
CREATE TABLE enrollments (
    enrollment_id UUID PRIMARY KEY,
    request_id UUID NOT NULL UNIQUE,
    course_id UUID NOT NULL,
    learner_sub VARCHAR(160) NOT NULL,
    status VARCHAR(24) NOT NULL
           CHECK (status IN (
               'PENDING_ACTIVATION','ACTIVE','CANCELLED')),
    created_at TIMESTAMPTZ NOT NULL
               DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE outbox_events (
    event_id UUID PRIMARY KEY,
    aggregate_id UUID NOT NULL
                 REFERENCES enrollments(enrollment_id),
    event_type VARCHAR(100) NOT NULL,
    payload JSONB NOT NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'PENDING'
           CHECK (status IN ('PENDING','SENT')),
    attempts INTEGER NOT NULL DEFAULT 0,
    published_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL
               DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX ix_outbox_events_pending
    ON outbox_events(created_at)
    WHERE status='PENDING';

CREATE TABLE processed_events (
    consumer_name VARCHAR(120) NOT NULL,
    event_id UUID NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL
                 DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (consumer_name,event_id)
);

CREATE TABLE learning_progress (
    enrollment_id UUID PRIMARY KEY,
    state VARCHAR(20) NOT NULL,
    initialized_at TIMESTAMPTZ NOT NULL
                   DEFAULT CURRENT_TIMESTAMP
);
```

Một outbox state có hai giá trị `PENDING/SENT` đủ cho bài tập **một relay worker**. Production cần xử lý **claim lease**, concurrent relays, retry backoff, poison records, retention, broker ambiguity và DLT; mục 10 sẽ phân tích ranh giới của mô hình giản lược.

### 6.2. Business request, response và event

```java
import java.util.UUID;

record CreateEnrollmentRequest(
    UUID courseId, String learnerSub) {}

record EnrollmentResponse(
    UUID enrollmentId, String status) {}

record EnrollmentCreatedEvent(
    UUID eventId,
    UUID enrollmentId,
    UUID courseId,
    String eventType) {}
```

`requestId` đến từ HTTP header `Idempotency-Key`, được lưu trong database. Ví dụ này kiểm uniqueness nhưng **chưa** triển khai đầy đủ response replay cho cùng key. Nếu client timeout sau commit, cần API/status lookup hoặc idempotency result table khi triển khai production.

### 6.3. Test seam tiêm lỗi có địa chỉ

Không dùng global `static boolean failNext` khi suite chạy song song; một test khác có thể bị nhận lỗi. Dùng key đúng request:

```java
import java.util.Set;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;

interface EnrollmentFaultProbe {
    void afterBusinessInsert(UUID requestId);
    void afterOutboxInsert(UUID requestId);
}

final class ControlledEnrollmentFaults
        implements EnrollmentFaultProbe {

    private final Set<UUID> afterBusiness =
        ConcurrentHashMap.newKeySet();

    private final Set<UUID> afterOutbox =
        ConcurrentHashMap.newKeySet();

    void failAfterBusiness(UUID key) {
        afterBusiness.add(key);
    }

    void failAfterOutbox(UUID key) {
        afterOutbox.add(key);
    }

    @Override
    public void afterBusinessInsert(UUID key) {
        if (afterBusiness.remove(key)) {
            throw new IllegalStateException(
                "synthetic failure after business insert");
        }
    }

    @Override
    public void afterOutboxInsert(UUID key) {
        if (afterOutbox.remove(key)) {
            throw new IllegalStateException(
                "synthetic failure after outbox insert");
        }
    }

    void reset() {
        afterBusiness.clear();
        afterOutbox.clear();
    }
}
```

Trong production có thể cung cấp bean no-op triển khai interface; test dùng `@TestConfiguration` và `@Primary` để ghi đè. Faultpoint chạy **bên trong transaction** và ném unchecked exception; rollback cần được xác nhận bằng DB query độc lập, không chỉ bằng exception.
## 7. Triển khai transaction local và outbox intent

### 7.1. No-op probe cho production

```java
import java.util.UUID;
import org.springframework.stereotype.Component;

@Component
class NoopEnrollmentFaultProbe
        implements EnrollmentFaultProbe {

    @Override
    public void afterBusinessInsert(UUID requestId) { }

    @Override
    public void afterOutboxInsert(UUID requestId) { }
}
```

Khi chạy thật, các hooks không thay đổi business behavior; trong test chỉ có `ControlledEnrollmentFaults` được chọn bằng `@Primary`. Không để test-only failure injection được kích hoạt từ HTTP header do người dùng bên ngoài kiểm soát.

### 7.2. Service: hai INSERT trong cùng transaction

```java
import java.util.UUID;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class EnrollmentCommandService {

    private final JdbcTemplate jdbc;
    private final ObjectMapper mapper;
    private final EnrollmentFaultProbe faults;

    EnrollmentCommandService(
            JdbcTemplate jdbc,
            ObjectMapper mapper,
            EnrollmentFaultProbe faults) {
        this.jdbc = jdbc;
        this.mapper = mapper;
        this.faults = faults;
    }

    @Transactional(rollbackFor = Exception.class)
    public EnrollmentResponse create(
            UUID requestId,
            CreateEnrollmentRequest input)
            throws JsonProcessingException {

        UUID enrollmentId = UUID.randomUUID();
        UUID eventId = UUID.randomUUID();

        jdbc.update("""
            INSERT INTO enrollments(
                enrollment_id, request_id,
                course_id, learner_sub, status)
            VALUES (?, ?, ?, ?, 'PENDING_ACTIVATION')
            """,
            enrollmentId,
            requestId,
            input.courseId(),
            input.learnerSub());

        faults.afterBusinessInsert(requestId);

        EnrollmentCreatedEvent event =
            new EnrollmentCreatedEvent(
                eventId,
                enrollmentId,
                input.courseId(),
                "EnrollmentCreated");

        String json = mapper.writeValueAsString(event);

        jdbc.update("""
            INSERT INTO outbox_events(
                event_id, aggregate_id,
                event_type, payload)
            VALUES (?, ?, 'EnrollmentCreated', ?::jsonb)
            """,
            eventId, enrollmentId, json);

        faults.afterOutboxInsert(requestId);

        return new EnrollmentResponse(
            enrollmentId, "PENDING_ACTIVATION");
    }
}
```

Cả hai INSERT thuộc transaction do Spring quản lý. `rollbackFor=Exception.class` làm checked exception khi serialize JSON cũng rollback; `RuntimeException` mặc định đã rollback theo Spring policy thông thường. Bằng chứng chính không phải có annotation, mà là test **đọc committed PostgreSQL rows sau khi lời gọi kết thúc**.

**Một chi tiết quan trọng:** Không dùng `@Transactional` trên JUnit method gọi HTTP `RANDOM_PORT` rồi trông chờ nó rollback transaction của server thread. Test phải tạo fixture đã commit, gửi request thật và cleanup theo ownership.

### 7.3. HTTP endpoint và Location

```java
import java.net.URI;
import java.util.UUID;

import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/enrollments")
class EnrollmentController {

    private final EnrollmentCommandService commands;

    EnrollmentController(EnrollmentCommandService commands) {
        this.commands = commands;
    }

    @PostMapping
    ResponseEntity<EnrollmentResponse> create(
            @RequestHeader("Idempotency-Key")
                UUID requestId,
            @RequestBody CreateEnrollmentRequest request)
            throws Exception {

        EnrollmentResponse created =
            commands.create(requestId, request);

        URI location = URI.create(
            "/enrollments/" + created.enrollmentId());

        return ResponseEntity.created(location).body(created);
    }
}
```

Ví dụ cho phép learner identity từ input để minh họa test; sản phẩm thật phải xác thực principal/tenant và validate quyền truy cập. Response `201` chỉ có thể được tạo sau khi `commands.create` qua Spring proxy hoàn tất transaction trong thiết kế này. Nếu trả `202 Accepted` và chạy worker async, contract và assertions cần thay tương ứng.

### 7.4. Vì sao không gọi Kafka trực tiếp trong `@Transactional`?

Một implementation dễ gặp:

```java
@Transactional
void unsafeCreate(...) {
    jdbc.update("INSERT INTO enrollments ...");
    kafkaTemplate.send("enrollment.events.v1", payload);
}
```

Nếu Kafka send thành công rồi transaction PostgreSQL rollback, consumer có thể thấy event cho enrollment không tồn tại. Nếu DB commit nhưng publish fail, sự kiện bị mất. Không có distributed ACID transaction tự nhiên giữa JDBC/PostgreSQL và Kafka chỉ vì cả hai nằm trong một Spring service method.

Outbox lưu event intent **cùng local transaction**. Relay độc lập gửi message sau commit. Cái giá là eventual delivery, retry, duplicate và operational monitoring, cần test riêng.

## 8. Integration test cho atomic outbox và rollback

### 8.1. Cấu hình PostgreSQL Testcontainers

Trong ví dụ này, Testcontainers Jupiter static `@Container` sống theo test class; để tránh cached Spring context giữ DataSource sau khi container được stop, dùng `@DirtiesContext(AFTER_CLASS)`. Không cấu hình testcase chạy parallel với một extension/container bị shared theo cách chưa được hỗ trợ. Các tests trong class này chạy tuần tự mặc định.

Test configuration:

```java
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Primary;

@TestConfiguration(proxyBeanMethods = false)
class OutboxFaultTestConfiguration {

    @Bean
    @Primary
    ControlledEnrollmentFaults controlledFaults() {
        return new ControlledEnrollmentFaults();
    }
}
```

`@Primary` chọn test probe thay no-op production; không cần dùng Mockito mock service/repository vì mục tiêu là **transaction và PostgreSQL thật**.

### 8.2. JUnit test class

```java
import java.net.URI;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.UUID;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;

import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.context.annotation.Import;
import org.springframework.http.*;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.annotation.DirtiesContext;

import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.assertj.core.api.Assertions.*;

@Testcontainers
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@Import(OutboxFaultTestConfiguration.class)
@DirtiesContext(
    classMode = DirtiesContext.ClassMode.AFTER_CLASS)
class EnrollmentOutboxIT {

    @Container
    @ServiceConnection
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @Autowired TestRestTemplate http;
    @Autowired JdbcTemplate jdbc;
    @Autowired ObjectMapper mapper;
    @Autowired ControlledEnrollmentFaults faults;

    private final List<UUID> ownedRequestIds =
        new ArrayList<>();

    private ResponseEntity<String> post(
            UUID requestId, UUID courseId) {
        ownedRequestIds.add(requestId);

        HttpHeaders headers = new HttpHeaders();
        headers.setContentType(MediaType.APPLICATION_JSON);
        headers.set("Idempotency-Key", requestId.toString());

        return http.exchange(
            "/enrollments",
            HttpMethod.POST,
            new HttpEntity<>(
                new CreateEnrollmentRequest(
                    courseId, "learner-it-" + requestId),
                headers),
            String.class);
    }

    private int businessRows(UUID requestId) {
        return jdbc.queryForObject("""
            SELECT COUNT(*)
            FROM enrollments
            WHERE request_id=?
            """, Integer.class, requestId);
    }

    private int outboxRows(UUID requestId) {
        return jdbc.queryForObject("""
            SELECT COUNT(*)
            FROM outbox_events
            WHERE aggregate_id IN (
                SELECT enrollment_id
                FROM enrollments
                WHERE request_id=?
            )
            """, Integer.class, requestId);
    }

    @Test
    void committedCommandHasBusinessRowAndOutboxIntent()
            throws Exception {

        UUID requestId = UUID.randomUUID();
        UUID courseId = UUID.randomUUID();

        ResponseEntity<String> response =
            post(requestId, courseId);

        assertThat(response.getStatusCode())
            .as("requestId=%s HTTP create", requestId)
            .isEqualTo(HttpStatus.CREATED);

        JsonNode body = mapper.readTree(response.getBody());
        UUID enrollmentId = UUID.fromString(
            body.path("enrollmentId").asText());

        URI location = response.getHeaders().getLocation();
        assertThat(location).isNotNull();
        assertThat(location.getPath())
            .isEqualTo("/enrollments/" + enrollmentId);

        assertThat(body.path("status").asText())
            .isEqualTo("PENDING_ACTIVATION");

        assertThat(businessRows(requestId))
            .as("requestId=%s committed business rows",
                requestId)
            .isEqualTo(1);

        assertThat(outboxRows(requestId))
            .as("requestId=%s committed outbox rows",
                requestId)
            .isEqualTo(1);

        Map<String,Object> row = jdbc.queryForMap("""
            SELECT event_id, payload, status
            FROM outbox_events
            WHERE aggregate_id=?
            """, enrollmentId);

        assertThat(row.get("status")).isEqualTo("PENDING");
        UUID eventId = (UUID) row.get("event_id");

        JsonNode payload = mapper.readTree(
            row.get("payload").toString());

        assertThat(payload.path("eventId").asText())
            .isEqualTo(eventId.toString());
        assertThat(payload.path("enrollmentId").asText())
            .isEqualTo(enrollmentId.toString());
        assertThat(payload.path("courseId").asText())
            .isEqualTo(courseId.toString());
        assertThat(payload.path("eventType").asText())
            .isEqualTo("EnrollmentCreated");
    }

    @Test
    void failureAfterBusinessInsertRollsBackEverything() {
        UUID requestId = UUID.randomUUID();
        faults.failAfterBusiness(requestId);

        ResponseEntity<String> result =
            post(requestId, UUID.randomUUID());

        assertThat(result.getStatusCode())
            .as("requestId=%s injected W1 error", requestId)
            .isEqualTo(HttpStatus.INTERNAL_SERVER_ERROR);

        assertThat(businessRows(requestId)).isZero();
        assertThat(outboxRows(requestId)).isZero();
    }

    @Test
    void failureAfterOutboxInsertAlsoRollsBackBothRows() {
        UUID requestId = UUID.randomUUID();
        faults.failAfterOutbox(requestId);

        ResponseEntity<String> result =
            post(requestId, UUID.randomUUID());

        assertThat(result.getStatusCode())
            .as("requestId=%s injected W2 error", requestId)
            .isEqualTo(HttpStatus.INTERNAL_SERVER_ERROR);

        assertThat(businessRows(requestId)).isZero();
        assertThat(outboxRows(requestId)).isZero();
    }

    @AfterEach
    void cleanupOnlyOwnedRows() {
        // Worker relay chưa được bật trong class này.
        for (UUID requestId : ownedRequestIds) {
            jdbc.update("""
                DELETE FROM outbox_events
                WHERE aggregate_id IN (
                    SELECT enrollment_id
                    FROM enrollments
                    WHERE request_id=?
                )
                """, requestId);

            jdbc.update("""
                DELETE FROM enrollments WHERE request_id=?
                """, requestId);
        }

        faults.reset();
        ownedRequestIds.clear();
    }
}
```

Đây là ví dụ một class **dùng HTTP thật + PostgreSQL thật** và đọc state sau transaction. Để chạy, cần project cung cấp các beans/migrations đúng mục 6–7, dependency test phù hợp, không có scheduler relay tự động đọc outbox trong khi test này đang assert `PENDING`.

### 8.3. Điều kiện về lỗi trả HTTP 500

Khi `IllegalStateException` từ faultpoint không được handler chuyển thành lỗi khác, Spring Boot/MVC thường trả 500 theo error handling. Nếu project có `@ControllerAdvice` riêng, response status thực tế có thể khác. **Oracle không chỉ là mã 500**: bằng chứng quyết định cho W1/W2 là không có **bất kỳ committed business hoặc outbox row** theo request ID.

### 8.4. Lỗi giữa hai INSERT không giống lỗi sau COMMIT

Trên W1/W2, transaction rollback được vì lỗi xảy ra trước commit. Trên W3 (client timeout sau server commit), một request có thể đã tạo row và outbox. Test cần có phương thức lookup theo `Idempotency-Key` hoặc API query resource, và phải kiểm không có duplicate effect sau retry. Đừng dùng `catch TimeoutException` rồi assert DB count=0: assumption đó sai trong failure window W3.

### 8.5. Vì sao query DB theo request ID?

`SELECT COUNT(*) FROM outbox_events` trên shared database có thể thấy event của tests khác. Test chỉ được assert/xóa dữ liệu nó sở hữu. Nếu outer business row không tồn tại do rollback, subquery trả zero; nó không chứng minh một orphan outbox không liên quan đến enrollment tồn tại hay không. Với foreign key hiện tại, outbox gắn aggregate row nên orphan không hợp lệ. Với thiết kế khác, có thể thêm `requestId` trực tiếp trong payload/outbox để truy dấu rollback/cleanup.

### 8.6. Bài tập mở rộng W3

Thêm idempotency table:

```sql
CREATE TABLE command_results (
    request_id UUID PRIMARY KEY,
    enrollment_id UUID NOT NULL
                  REFERENCES enrollments(enrollment_id),
    response_status INTEGER NOT NULL,
    completed_at TIMESTAMPTZ NOT NULL
                 DEFAULT CURRENT_TIMESTAMP
);
```

Khi POST với K đã commit và response bị mất:

1. Client retry **cùng K**, không tạo K mới.
2. Service nhận biết K trước/đồng thời xử lý concurrency và trả lại logical result cũ theo contract; unique constraint đơn lẻ **không đủ** để replay response.
3. Query `enrollments` và `command_results`: một logical enrollment.
4. Query outbox: một logical `EnrollmentCreated` intent.
5. Nếu response status khi replay được contract cho phép khác 201 (ví dụ 200), assert đúng chính sách đã công bố, không giả định.

Không triển khai “check then insert” không khóa: hai retries concurrent có thể đều thấy K chưa tồn tại. Dùng unique constraint + transaction conflict handling/row lock hoặc state machine idempotency có thiết kế rõ.
## 9. Phần B — Relay, Kafka ACK và bản ghi trùng

### 9.1. Relay một worker để tái hiện các failure windows

Để làm rõ **W4/W5**, ví dụ này giả định **một relay worker duy nhất**, không có scheduler/concurrent publisher khác đang đọc cùng outbox row. Đây là giới hạn test harness, không phải thiết kế relay production có thể scale ngang.

Mỗi lần `publish(eventId)`:

1. Đọc row outbox còn `PENDING`.
2. Tăng `attempts`, giữ nguyên `eventId`, key và payload.
3. Gửi Kafka record, **đợi broker ACK** trong một deadline.
4. Gọi fault hook sau ACK nhưng trước khi mark `SENT`.
5. Nếu hook không fail, mark row `SENT` và `published_at`.
6. Nếu lỗi trước hoặc sau ACK, row có thể vẫn `PENDING`; lần sau gửi lại **cùng** logical event.
7. Nếu send timeout, không kết luận Kafka chắc chắn chưa nhận record.

### 9.2. Fault probe gắn với event ID

```java
import java.util.Set;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;

interface RelayFaultProbe {
    void afterAckBeforeMark(UUID eventId);
}

final class ControlledRelayFaults implements RelayFaultProbe {

    private final Set<UUID> failOnce =
        ConcurrentHashMap.newKeySet();

    void failAfterAckOnce(UUID eventId) {
        failOnce.add(eventId);
    }

    @Override
    public void afterAckBeforeMark(UUID eventId) {
        if (failOnce.remove(eventId)) {
            throw new IllegalStateException(
                "synthetic failure after broker ACK");
        }
    }

    void reset() {
        failOnce.clear();
    }
}
```

Trong production cung cấp no-op bean; test dùng `@Primary` override. Không dùng global Boolean `failNext` vì test khác có thể nhận nhầm fault.

### 9.3. Relay với KafkaTemplate thật

```java
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.TimeUnit;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.kafka.core.KafkaTemplate;
import org.springframework.stereotype.Service;

@Service
class SingleWorkerOutboxRelay {

    private final JdbcTemplate jdbc;
    private final KafkaTemplate<String, String> kafka;
    private final RelayFaultProbe faults;
    private final String topic;

    SingleWorkerOutboxRelay(
            JdbcTemplate jdbc,
            KafkaTemplate<String, String> kafka,
            RelayFaultProbe faults,
            @Value("${demo.enrollment-topic:enrollment.events.v1}")
                String topic) {
        this.jdbc = jdbc;
        this.kafka = kafka;
        this.faults = faults;
        this.topic = topic;
    }

    void publish(UUID eventId) {
        Map<String, Object> row = jdbc.queryForMap("""
            SELECT aggregate_id, payload, status
            FROM outbox_events
            WHERE event_id=?
            """, eventId);

        if (!"PENDING".equals(row.get("status"))) {
            return;
        }

        jdbc.update("""
            UPDATE outbox_events
            SET attempts=attempts+1
            WHERE event_id=? AND status='PENDING'
            """, eventId);

        try {
            // CompletableFuture: wait for broker send result.
            kafka.send(
                topic,
                row.get("aggregate_id").toString(),
                row.get("payload").toString())
                .get(5, TimeUnit.SECONDS);
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException(
                "relay interrupted", interrupted);
        } catch (Exception failure) {
            throw new IllegalStateException(
                "relay broker ACK not confirmed", failure);
        }

        // Fault after broker ACK, before DB status update.
        faults.afterAckBeforeMark(eventId);

        jdbc.update("""
            UPDATE outbox_events
            SET status='SENT',
                published_at=CURRENT_TIMESTAMP
            WHERE event_id=? AND status='PENDING'
            """, eventId);
    }
}
```

**Giới hạn quan trọng:** `SELECT` rồi gửi Kafka chưa có **atomic claim/lease** nên không an toàn với nhiều relay workers. Production cần thiết kế `FOR UPDATE SKIP LOCKED`, lease/heartbeat/fencing, backoff, retry budget, monitoring và poison-record policy. Không giữ một PostgreSQL transaction mở xuyên qua network call rồi giả định đã tạo distributed ACID; ở đây **at-least-once delivery** và consumer dedup là yêu cầu thực tế.

`kafka.send(...).get` chờ Kafka send result theo producer configuration (acks/retry/idempotence); nó không chứng minh consumer đã hoàn tất business effect. Exception sau ACK ở fault hook mô phỏng điểm crash hợp lý, nhưng không thay test phục hồi sau process kill thật.

### 9.4. Matrix mong đợi

| Fault | DB outbox sau lỗi | Kafka broker | Retry | Điều cần bảo vệ |
| --- | --- | --- | --- | --- |
| Không thể gửi chắc chắn trước broker nhận | PENDING | Không có theo faultpoint xác định | Có | Durable intent không mất |
| Send timeout, ACK không rõ | PENDING | Có thể 0 hoặc ≥1 | Có, cùng eventId | Không kết luận quá bằng chứng |
| ACK rồi fault trước mark | PENDING | Ít nhất một record | Có thể gửi trùng | Logical effect một lần |
| Send + mark thành công | SENT | Có record | Không poll từ row này | Event contract đúng |
| DB mark fail sau ACK | PENDING | Có record | Có thể gửi trùng | Consumer dedup |

Outbox giúp không làm mất **ý định gửi** sau business commit, nhưng không bảo đảm một Kafka record vật lý duy nhất.

## 10. Kafka Testcontainers: thử lỗi sau ACK

### 10.1. Setup class

Dùng PostgreSQL + Kafka containers thuộc class, Spring Kafka và `@DynamicPropertySource` để điền Kafka bootstrap/topic. Ví dụ dùng Testcontainers KafkaContainer API với Confluent image; tùy version có thể chuyển sang `ConfluentKafkaContainer`. Không mix container class và image không tương thích.

```java
import java.util.UUID;

import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.context.annotation.Import;
import org.springframework.test.annotation.DirtiesContext;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;

import org.testcontainers.containers.KafkaContainer;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

@Testcontainers
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.NONE,
    properties = {
        "spring.kafka.producer.key-serializer=" +
          "org.apache.kafka.common.serialization.StringSerializer",
        "spring.kafka.producer.value-serializer=" +
          "org.apache.kafka.common.serialization.StringSerializer"
    })
@Import(RelayFaultTestConfiguration.class)
@DirtiesContext(
    classMode = DirtiesContext.ClassMode.AFTER_CLASS)
class EnrollmentRelayKafkaIT {

    static final String TOPIC =
        "enrollment-it-" + UUID.randomUUID();

    @Container
    @ServiceConnection
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @Container
    static KafkaContainer kafka =
        new KafkaContainer(
            DockerImageName.parse(
                "confluentinc/cp-kafka:7.6.1"));

    @DynamicPropertySource
    static void kafkaProperties(
            DynamicPropertyRegistry props) {
        props.add(
            "spring.kafka.bootstrap-servers",
            kafka::getBootstrapServers);
        props.add(
            "demo.enrollment-topic", () -> TOPIC);
    }

    // Add fields and methods below.
}
```

Test config cho relay hook:

```java
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Primary;

@TestConfiguration(proxyBeanMethods = false)
class RelayFaultTestConfiguration {

    @Bean
    @Primary
    ControlledRelayFaults controlledRelayFaults() {
        return new ControlledRelayFaults();
    }
}
```

Production no-op:

```java
import java.util.UUID;
import org.springframework.stereotype.Component;

@Component
class NoopRelayFaultProbe implements RelayFaultProbe {
    @Override
    public void afterAckBeforeMark(UUID eventId) { }
}
```

### 10.2. Tạo topic riêng và test observer

```java
import java.util.List;
import java.util.Map;
import java.util.Properties;
import java.util.UUID;
import java.util.concurrent.TimeUnit;

import org.apache.kafka.clients.admin.AdminClient;
import org.apache.kafka.clients.admin.AdminClientConfig;
import org.apache.kafka.clients.admin.NewTopic;
import org.apache.kafka.clients.consumer.*;
import org.apache.kafka.common.serialization.StringDeserializer;
import org.junit.jupiter.api.BeforeAll;

@BeforeAll
static void createTestTopic() throws Exception {
    try (AdminClient admin = AdminClient.create(
            Map.of(
                AdminClientConfig.BOOTSTRAP_SERVERS_CONFIG,
                kafka.getBootstrapServers()))) {

        admin.createTopics(List.of(
            new NewTopic(TOPIC, 1, (short) 1)))
            .all()
            .get(15, TimeUnit.SECONDS);
    }
}

private KafkaConsumer<String, String> observer() {
    Properties props = new Properties();
    props.put(
        ConsumerConfig.BOOTSTRAP_SERVERS_CONFIG,
        kafka.getBootstrapServers());
    props.put(
        ConsumerConfig.GROUP_ID_CONFIG,
        "observe-" + UUID.randomUUID());
    props.put(
        ConsumerConfig.AUTO_OFFSET_RESET_CONFIG,
        "earliest");
    props.put(
        ConsumerConfig.ENABLE_AUTO_COMMIT_CONFIG,
        "false");
    props.put(
        ConsumerConfig.KEY_DESERIALIZER_CLASS_CONFIG,
        StringDeserializer.class);
    props.put(
        ConsumerConfig.VALUE_DESERIALIZER_CLASS_CONFIG,
        StringDeserializer.class);

    KafkaConsumer<String, String> consumer =
        new KafkaConsumer<>(props);
    consumer.subscribe(List.of(TOPIC));
    return consumer;
}
```

`@BeforeAll` dùng container đã start theo extension. Nếu cần consumer chỉ đọc records **sau** thời điểm cụ thể, đồng bộ assignment rồi `seek` đúng offset; ở đây `earliest` với topic riêng giúp đọc hai records sau publish. Topic/container không bị xóa bởi test khác.

### 10.3. Consumer đọc theo event ID có deadline

```java
import java.time.Duration;
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;

import com.fasterxml.jackson.databind.JsonNode;
import org.apache.kafka.clients.consumer.*;

private List<ConsumerRecord<String, String>> findEvents(
        KafkaConsumer<String, String> observer,
        UUID eventId,
        int wanted,
        Duration deadline) throws Exception {

    List<ConsumerRecord<String, String>> found =
        new ArrayList<>();
    long stop =
        System.nanoTime() + deadline.toNanos();

    while (System.nanoTime() < stop
            && found.size() < wanted) {
        ConsumerRecords<String, String> records =
            observer.poll(Duration.ofMillis(200));

        for (ConsumerRecord<String, String> record : records) {
            JsonNode event = mapper.readTree(record.value());
            if (eventId.toString().equals(
                    event.path("eventId").asText())) {
                found.add(record);
            }
        }
    }

    return found;
}
```

Đây là method bổ sung vào class có `@Autowired ObjectMapper mapper` và Kafka observer ở trên. Nếu một record có payload sai schema/JSON, không silently skip: báo lỗi parser/event contract rõ.

### 10.4. Test: ACK xong nhưng chưa mark SENT

```java
@Autowired JdbcTemplate jdbc;
@Autowired ObjectMapper mapper;
@Autowired SingleWorkerOutboxRelay relay;
@Autowired ControlledRelayFaults relayFaults;

@Test
void ackThenFaultMakesRetrySendSameEventTwice()
        throws Exception {

    UUID requestId = UUID.randomUUID();
    UUID enrollmentId = UUID.randomUUID();
    UUID courseId = UUID.randomUUID();
    UUID eventId = UUID.randomUUID();

    jdbc.update("""
        INSERT INTO enrollments(
            enrollment_id, request_id, course_id,
            learner_sub, status)
        VALUES (?, ?, ?, ?, 'PENDING_ACTIVATION')
        """, enrollmentId, requestId, courseId,
        "synthetic-learner");

    String eventJson = mapper.writeValueAsString(
        new EnrollmentCreatedEvent(
            eventId, enrollmentId, courseId,
            "EnrollmentCreated"));

    jdbc.update("""
        INSERT INTO outbox_events(
            event_id, aggregate_id, event_type, payload)
        VALUES (?, ?, 'EnrollmentCreated', ?::jsonb)
        """, eventId, enrollmentId, eventJson);

    try (KafkaConsumer<String, String> reader =
            observer()) {
        relayFaults.failAfterAckOnce(eventId);

        assertThatThrownBy(() -> relay.publish(eventId))
            .isInstanceOf(IllegalStateException.class)
            .hasMessageContaining("after broker ACK");

        assertThat(jdbc.queryForObject("""
            SELECT status FROM outbox_events
            WHERE event_id=?
            """, String.class, eventId))
            .isEqualTo("PENDING");

        relay.publish(eventId);

        assertThat(jdbc.queryForObject("""
            SELECT status FROM outbox_events
            WHERE event_id=?
            """, String.class, eventId))
            .isEqualTo("SENT");

        var matching =
            findEvents(
                reader, eventId, 2,
                Duration.ofSeconds(15));

        assertThat(matching)
            .as("eventId=%s broker receives two " +
                "physical records on ACK-before-mark retry",
                eventId)
            .hasSize(2);

        assertThat(matching)
            .allSatisfy(record -> {
                assertThat(record.key())
                    .isEqualTo(enrollmentId.toString());
                assertThat(record.value())
                    .contains(eventId.toString());
            });
    } finally {
        relayFaults.reset();
        jdbc.update("""
            DELETE FROM outbox_events WHERE event_id=?
            """, eventId);
        jdbc.update("""
            DELETE FROM enrollments
            WHERE enrollment_id=?
            """, enrollmentId);
    }
}
```

Tất cả members trong 10.2–10.4 ghép vào một test class; không copy từng block nguyên vẹn thành Java file độc lập. Với một broker container và producer config ổn định, hai lời gọi Kafka send có broker ACK trong fault injection này có thể quan sát thành hai records. Trong môi trường network/broker không ổn định, đừng dùng số physical records như invariant tổng quát: invariant đáng giữ là **same eventId**, và downstream dedup theo event ID.

### 10.5. Điều test đã và chưa chứng minh

**Đã chứng minh:**

- Outbox vẫn `PENDING` sau lỗi ở mốc **sau broker ACK**.
- Retry dùng cùng payload, key và `eventId`.
- Broker thực có record đúng schema.
- Relay cuối cùng mark `SENT`.

**Chưa chứng minh:**

- Consumer đã commit progress effect.
- Relay claim lease an toàn nhiều instances.
- Kafka broker cluster chịu failover/replication production.
- Không bao giờ có Kafka duplicate vật lý.
- Tốc độ eventual delivery đáp ứng SLO dưới tải.

Phần C tiếp theo sẽ dùng inbox và business effect để kiểm **idempotency ở consumer**.
## 11. Phần C — Consumer inbox và một logical business effect

### 11.1. Consumer cần bảo đảm gì?

Kafka có thể redeliver một record sau network error, offset commit fail hoặc consumer rebalance. Nếu handler nhận lại `EnrollmentCreated(eventId=V)`, business effect `initializeProgress(E)` không được nhân đôi theo contract.

Một thiết kế cơ bản:

```text
Kafka record (eventId=V, enrollmentId=E)
    -> BEGIN consumer local transaction
        INSERT processed_events(consumer_name, V)
            ON CONFLICT DO NOTHING
        if newly inserted:
            INSERT learning_progress(enrollmentId=E)
    -> COMMIT
    -> acknowledge/commit Kafka offset
```

`processed_events` và `learning_progress` phải được commit cùng nhau trong một database transaction. Nếu marker commit nhưng business effect rollback, lần redelivery có thể bị bỏ qua và dữ liệu bị mất. Nếu business effect commit nhưng marker rollback, redelivery có thể tạo effect hai lần.

### 11.2. Handler có inbox dedup

```java
import java.util.UUID;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.support.TransactionTemplate;

@Service
class ProgressEventHandler {

    private final JdbcTemplate jdbc;
    private final TransactionTemplate transaction;

    ProgressEventHandler(
            JdbcTemplate jdbc,
            TransactionTemplate transaction) {
        this.jdbc = jdbc;
        this.transaction = transaction;
    }

    void handle(EnrollmentCreatedEvent event) {
        transaction.executeWithoutResult(status -> {

            int claimed = jdbc.update("""
                INSERT INTO processed_events(
                    consumer_name, event_id)
                VALUES ('learning-progress', ?)
                ON CONFLICT DO NOTHING
                """, event.eventId());

            if (claimed == 0) {
                // Event already completed by this consumer.
                return;
            }

            jdbc.update("""
                INSERT INTO learning_progress(
                    enrollment_id, state)
                VALUES (?, 'INITIALIZED')
                """, event.enrollmentId());
        });
    }
}
```

**Điểm quan trọng:** Không đặt `ON CONFLICT DO NOTHING` chỉ trên progress row rồi coi đó là đủ cho mọi side effects; nếu consumer còn gửi HTTP, email hoặc charge payment, phải thiết kế idempotency cho những boundaries đó. Tên consumer trong inbox namespace làm một event có thể hợp lệ được xử lý độc lập bởi nhiều consumers khác nhau.

### 11.3. Integration test của handler tại PostgreSQL boundary

```java
@Test
void redeliveredEventCreatesOneLogicalProgressEffect() {

    UUID eventId = UUID.randomUUID();
    UUID enrollmentId = UUID.randomUUID();
    UUID courseId = UUID.randomUUID();

    EnrollmentCreatedEvent event =
        new EnrollmentCreatedEvent(
            eventId, enrollmentId, courseId,
            "EnrollmentCreated");

    try {
        handler.handle(event);
        handler.handle(event);  // intentional redelivery

        Integer inbox = jdbc.queryForObject("""
            SELECT COUNT(*) FROM processed_events
            WHERE consumer_name='learning-progress'
              AND event_id=?
            """, Integer.class, eventId);

        Integer progress = jdbc.queryForObject("""
            SELECT COUNT(*) FROM learning_progress
            WHERE enrollment_id=?
            """, Integer.class, enrollmentId);

        assertThat(inbox)
            .as("eventId=%s processed marker count",
                eventId)
            .isEqualTo(1);

        assertThat(progress)
            .as("eventId=%s logical progress effect count",
                eventId)
            .isEqualTo(1);
    } finally {
        jdbc.update("""
            DELETE FROM learning_progress
            WHERE enrollment_id=?
            """, enrollmentId);
        jdbc.update("""
            DELETE FROM processed_events
            WHERE consumer_name='learning-progress'
              AND event_id=?
            """, eventId);
    }
}
```

Đây là method body trong test có `@Autowired ProgressEventHandler handler`, `JdbcTemplate jdbc` và PostgreSQL Testcontainers. **Nó không tự kiểm Kafka listener deserialization/offset handling**; muốn kiểm cả broker → listener, publish hai records thật và chờ handler projection, hoặc dùng listener container với topic/group test riêng.

### 11.4. Thử lỗi giữa inbox INSERT và business effect

Thêm test hook `afterInboxInsert(eventId)` vào handler **bên trong** `TransactionTemplate` và ném `RuntimeException` đúng một lần:

```text
First attempt:
  INSERT processed_events(V)     -- uncommitted
  injected failure
  ROLLBACK
Expected:
  inbox count(V)=0
  progress count(E)=0

Second attempt / redelivery:
  INSERT processed_events(V)
  INSERT learning_progress(E)
  COMMIT
Expected:
  inbox count(V)=1
  progress count(E)=1
```

Nếu `inbox count=1` sau lần lỗi mà `progress count=0`, có lỗi transaction boundary. Chỉ assert handler ném exception là oracle yếu. Hook dùng eventId riêng, không global mutable flag.

### 11.5. Consumer offset acknowledgement

Thông thường chỉ ACK/commit offset **sau** khi transaction side effect hoàn tất, theo error handler/container configuration. Nếu crash sau DB commit nhưng trước offset commit, broker có thể redeliver event; inbox giúp tránh double effect. Nếu offset commit xảy ra trước DB commit và DB fail, record có thể bị bỏ qua vĩnh viễn — test cần chủ động quan sát listener policy khi scope yêu cầu.

Các lựa chọn Kafka transactions/exactly-once processing có semantics và giới hạn riêng, **không** mặc định biến business database và external providers thành một distributed ACID transaction.

### 11.6. Nên lưu payload hash trong inbox khi nào?

Một eventId bị gửi lại với **payload khác** là vi phạm event identity/contract nghiêm trọng. Inbox chỉ `(consumer,eventId)` sẽ bỏ qua payload khác mà không cảnh báo. Nếu domain cần phát hiện, lưu thêm `payload_hash`/schemaVersion và so khi duplicate cùng eventId; đừng để test lặng lẽ pass chỉ vì unique marker có sẵn.

## 12. Phần D — Saga: nhiều local transactions và compensation

### 12.1. Khi Outbox không đủ

Outbox không tự rollback charge đã commit ở Payment Service khi Enrollment Service gặp lỗi. Với paid enrollment, người dùng cần quy tắc:

- Inventory reserve seat.
- Payment charge thành công.
- Enrollment được confirm.
- Nếu charge bị **decline chắc chắn trước effect**, release seat.
- Nếu confirm thất bại **sau charge**, refund rồi release theo policy.
- Nếu không biết charge đã commit hay chưa, query provider bằng stable idempotency key trước khi hành động khác.
- Nếu compensation lỗi, lưu durable state để retry/reconcile.
- Mỗi bước có thể chạy lại sau restart mà không tạo duplicate effect.

**Saga** là một chuỗi local business transactions có trạng thái và các bước bù trừ; nó cung cấp **business-level eventual consistency**, không phải rollback nguyên tử xuyên các DB/services.

### 12.2. State machine tối thiểu

```mermaid
stateDiagram-v2
    [*] --> STARTED
    STARTED --> RESERVE_UNKNOWN: reserve timeout
    STARTED --> SEAT_HELD: reserve confirmed
    RESERVE_UNKNOWN --> SEAT_HELD: lookup confirms hold
    RESERVE_UNKNOWN --> MANUAL_REVIEW: unresolved beyond policy
    SEAT_HELD --> CHARGE_UNKNOWN: charge timeout
    SEAT_HELD --> CHARGED: charge confirmed
    SEAT_HELD --> COMPENSATING: charge declined
    CHARGE_UNKNOWN --> CHARGED: lookup confirms charge
    CHARGE_UNKNOWN --> COMPENSATING: lookup proves no charge
    CHARGE_UNKNOWN --> MANUAL_REVIEW: unresolved
    CHARGED --> COMPLETED: enrollment confirmed
    CHARGED --> COMPENSATING: confirmation failed
    COMPENSATING --> COMPENSATION_PENDING: refund/release fails
    COMPENSATION_PENDING --> COMPENSATED: retry succeeds
    COMPENSATING --> COMPENSATED: refund/release succeed
    COMPENSATION_PENDING --> MANUAL_REVIEW: retry budget exceeded
    COMPLETED --> [*]
    COMPENSATED --> [*]
    MANUAL_REVIEW --> [*]
```

**Chú ý:** `MANUAL_REVIEW` không có nghĩa side effects đã được rollback. Nó chỉ có nghĩa hệ thống chưa thể kết thúc tự động và cần xử lý có kiểm soát. Không để Saga ở `FAILED` chung chung rồi xóa state, vì mất khả năng biết đã thu tiền/chưa refund.

### 12.3. Stable keys cho từng remote effect

Với `sagaId=S` (UUID synthetic):

| Operation | Idempotency key | Vì sao cần |
| --- | --- | --- |
| Inventory reserve | `S:reserve` | Retry không giữ nhiều chỗ |
| Payment charge | `S:charge` | Retry không thu tiền hai lần |
| Payment refund | `S:refund` | Compensation retry không refund lặp |
| Inventory release | `S:release` | Compensation retry không release lặp |
| Enrollment confirm | `S:confirm` | Resume không tạo enrollment trùng |

Idempotency key phải được **lưu bền vững hoặc suy deterministic từ sagaId**. Không tạo UUID mới cho một lần retry của cùng intent. Trường hợp provider không hỗ trợ idempotency/status lookup, Saga không thể hứa exactly-once effect; cần policy reconcile/manual intervention rõ.

### 12.4. Persist state trước và sau remote operation

Một chuỗi bền vững thường có:

```text
BEGIN DB transaction:
  persist sagaId, stage STARTED, reserveKey
COMMIT

Remote inventory.reserve(reserveKey)
  -> possible success / failure / timeout

BEGIN DB transaction:
  persist SEAT_HELD + holdId
COMMIT

Remote payment.charge(chargeKey)
  -> possible success / decline / timeout

BEGIN DB transaction:
  persist CHARGED + paymentId
COMMIT

Confirm enrollment in local DB transaction,
then persist COMPLETED
```

**Không** mở một PostgreSQL transaction rồi giữ lock xuyên mọi remote HTTP calls để trông như distributed transaction. Một network timeout có thể xuất hiện **sau remote commit**; local rollback không thu hồi remote hold/payment. Dùng remote idempotency keys + status lookup + durable state.

### 12.5. Migration Saga state

```sql
CREATE TABLE paid_enrollment_sagas (
    saga_id UUID PRIMARY KEY,
    request_id UUID NOT NULL UNIQUE,
    course_id UUID NOT NULL,
    stage VARCHAR(40) NOT NULL,
    reserve_key VARCHAR(100) NOT NULL UNIQUE,
    charge_key VARCHAR(100) NOT NULL UNIQUE,
    refund_key VARCHAR(100) NOT NULL UNIQUE,
    release_key VARCHAR(100) NOT NULL UNIQUE,
    hold_id VARCHAR(120),
    payment_id VARCHAR(120),
    error_code VARCHAR(100),
    attempts INTEGER NOT NULL DEFAULT 0,
    version BIGINT NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL
               DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL
               DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX ix_paid_enrollment_sagas_active
    ON paid_enrollment_sagas(stage, updated_at)
    WHERE stage NOT IN (
        'COMPLETED','COMPENSATED','MANUAL_REVIEW');
```

Production schema cần check constraints, stage transition guards, lease/recovery metadata, compensation history, provider response normalization và audit policy phù hợp. `version` dùng optimistic locking khi nhiều Saga workers có thể resume cùng saga; update nên có `WHERE version=?` và `version=version+1`.

### 12.6. Saga transition matrix

| Stage hiện tại | Kết quả operation | Stage kế | Durable effect/oracle |
| --- | --- | --- | --- |
| STARTED | Reserve thành công | SEAT_HELD | Inventory hold lookup thấy một hold |
| STARTED | Reserve timeout | RESERVE_UNKNOWN | Không tạo reserve key mới |
| RESERVE_UNKNOWN | Lookup thấy hold | SEAT_HELD | Ghi holdId đã tồn tại |
| SEAT_HELD | Charge thành công | CHARGED | Payment ledger có một charge |
| SEAT_HELD | Declined chắc chắn | COMPENSATING | Không có charge, phải release hold |
| SEAT_HELD | Charge timeout | CHARGE_UNKNOWN | Outcome chưa rõ, không kết luận 0 charge |
| CHARGE_UNKNOWN | Lookup xác nhận đã charge | CHARGED | Không charge thêm với key mới |
| CHARGE_UNKNOWN | Lookup xác nhận chưa charge | COMPENSATING | Không refund charge không tồn tại |
| CHARGED | Confirm thành công | COMPLETED | Enrollment active + remote effects |
| CHARGED | Confirm thất bại | COMPENSATING | Bắt đầu refund và release |
| COMPENSATING | Bù trừ thành công | COMPENSATED | Không còn hold/charge cuối |
| COMPENSATING | Bù trừ timeout/fail | COMPENSATION_PENDING | Giữ intent và keys để retry |
| COMPENSATION_PENDING | Retry thành công | COMPENSATED | Remote ledgers khớp expected |
| UNKNOWN quá deadline | Không reconcile được | MANUAL_REVIEW | Không tuyên bố rollback |

**Ý nghĩa kiểm thử:** Trong Saga, điểm quan sát là **durable stage + remote ledger/business effect**. Một stage `COMPENSATED` không đủ nếu giả lập/provider thực vẫn giữ seat hoặc payment charged.
## 13. Phần E — Thiết kế fault injection cho Saga

### 13.1. Hai cách fake dependency khác nhau

**WireMock:** Mô phỏng HTTP request/response ở network boundary. Bạn kiểm method, path, headers, body, retry count và timeouts thật từ HTTP client. Tuy nhiên một stub trả 201 hoặc ngủ rồi timeout **không tự chứng minh remote business effect đã commit**.

**Stateful fake ledger:** Lưu state của Inventory/Payment trong một map/database test, có thể cố ý:

- Commit một hold/charge rồi mất response.
- Trả `DECLINED` trước khi charge.
- Trả timeout khi refund dù refund đã xảy ra.
- Tạm fail release, rồi thành công ở lần retry.
- Tra cứu kết quả bằng idempotency key.

Stateful fake cho phép kiểm **business effect** và tính bù trừ; nếu fake chỉ là in-memory Java bean, test chưa kiểm HTTP serialization. Có thể triển khai fake như một HTTP server thật (WireMock extension/stateful fake service) để kiểm đồng thời network và business ledger, nhưng cần định nghĩa chính xác thời điểm fake commit.

### 13.2. Provider contract test harness

```java
import java.util.Optional;
import java.util.UUID;

record Hold(String holdId, String reserveKey) {}
record Charge(String paymentId, String chargeKey) {}

interface InventoryGateway {
    Hold reserve(String reserveKey, UUID courseId);
    Optional<Hold> findHold(String reserveKey);
    void release(String releaseKey, String holdId);
    boolean isHeld(String holdId);
}

interface PaymentGateway {
    Charge charge(String chargeKey, long amountMinor);
    Optional<Charge> findCharge(String chargeKey);
    void refund(String refundKey, String paymentId);
    boolean isRefunded(String paymentId);
}

class RemoteOutcomeUnknown extends RuntimeException {
    RemoteOutcomeUnknown(String message) {
        super(message);
    }
}

class PaymentDeclined extends RuntimeException {
    PaymentDeclined() {
        super("payment declined before charge");
    }
}

class CompensationTemporarilyUnavailable
        extends RuntimeException {
    CompensationTemporarilyUnavailable() {
        super("compensation dependency unavailable");
    }
}
```

`amountMinor` là minor currency units (ví dụ 1500 = 15.00 nếu currency có 2 decimal places). Business amount/currency phải lấy từ fixture/spec độc lập, không hardcode từ response provider nếu test muốn bảo vệ business oracle.

### 13.3. Stateful Payment fake: commit rồi mất ACK

```java
import java.util.Map;
import java.util.Optional;
import java.util.Set;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;

final class PaymentLedgerFake implements PaymentGateway {

    private final Map<String, Charge> chargesByKey =
        new ConcurrentHashMap<>();

    private final Set<String> loseChargeAckOnce =
        ConcurrentHashMap.newKeySet();

    private final Set<String> declineOnce =
        ConcurrentHashMap.newKeySet();

    private final Set<String> failRefundOnce =
        ConcurrentHashMap.newKeySet();

    private final Set<String> refundKeys =
        ConcurrentHashMap.newKeySet();

    private final Set<String> refundedPayments =
        ConcurrentHashMap.newKeySet();

    void loseAckAfterCharge(String chargeKey) {
        loseChargeAckOnce.add(chargeKey);
    }

    void declineBeforeCharge(String chargeKey) {
        declineOnce.add(chargeKey);
    }

    void failNextRefund(String refundKey) {
        failRefundOnce.add(refundKey);
    }

    @Override
    public Charge charge(String chargeKey, long amountMinor) {
        if (declineOnce.remove(chargeKey)) {
            throw new PaymentDeclined();
        }

        // Provider ledger has a stable idempotent effect.
        Charge charge = chargesByKey.computeIfAbsent(
            chargeKey,
            key -> new Charge(
                "PAY-" + UUID.randomUUID(), key));

        if (loseChargeAckOnce.remove(chargeKey)) {
            // Effect exists, but caller does not see response.
            throw new RemoteOutcomeUnknown(
                "charge committed, response lost");
        }

        return charge;
    }

    @Override
    public Optional<Charge> findCharge(String chargeKey) {
        return Optional.ofNullable(chargesByKey.get(chargeKey));
    }

    @Override
    public void refund(
            String refundKey, String paymentId) {
        if (failRefundOnce.remove(refundKey)) {
            throw new CompensationTemporarilyUnavailable();
        }

        refundKeys.add(refundKey);
        refundedPayments.add(paymentId);
    }

    @Override
    public boolean isRefunded(String paymentId) {
        return refundedPayments.contains(paymentId);
    }

    int countChargesByKey(String key) {
        return chargesByKey.containsKey(key) ? 1 : 0;
    }

    void clearOnly(String chargeKey, String refundKey) {
        Charge previous = chargesByKey.remove(chargeKey);
        if (previous != null) {
            refundedPayments.remove(previous.paymentId());
        }
        loseChargeAckOnce.remove(chargeKey);
        declineOnce.remove(chargeKey);
        failRefundOnce.remove(refundKey);
        refundKeys.remove(refundKey);
    }
}
```

Giới hạn của fake:

- `computeIfAbsent` biểu diễn một logical charge theo key; nó không mô phỏng DB transaction của provider thật, multi-node race hay double-charge bug bên ngoài.
- `findCharge` trả kết quả mạnh ngay trong cùng JVM. Provider thật có thể trả trạng thái eventual/UNKNOWN; khi đó Saga không được coi `Optional.empty` là “chắc chưa charge” nếu contract lookup không đủ mạnh.
- `refund` idempotent trong fake bằng state `refundedPayments`; production phải dùng key/policy của provider và kiểm trạng thái refund có thể pending.
- Code trên chưa lưu amount/currency vào ledger, nên **chưa** kiểm duplicate key với amount khác. Test production contract phải thêm amount/currency và reject mismatched reuse.
- Fake trả `PaymentDeclined` trước side effect, còn `RemoteOutcomeUnknown` **sau** side effect. Đây là sự phân biệt quan trọng nhất của failure-window test.

### 13.4. Stateful Inventory fake

```java
import java.util.Map;
import java.util.Optional;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;

final class InventoryLedgerFake implements InventoryGateway {

    private final Map<String, Hold> holdsByKey =
        new ConcurrentHashMap<>();

    private final Map<String, Boolean> heldById =
        new ConcurrentHashMap<>();

    @Override
    public Hold reserve(String key, UUID courseId) {
        Hold hold = holdsByKey.computeIfAbsent(
            key,
            k -> new Hold("HOLD-" + UUID.randomUUID(), k));

        heldById.putIfAbsent(hold.holdId(), true);
        return hold;
    }

    @Override
    public Optional<Hold> findHold(String key) {
        return Optional.ofNullable(holdsByKey.get(key));
    }

    @Override
    public void release(String releaseKey, String holdId) {
        // Repeated release is a no-op for the same hold.
        heldById.put(holdId, false);
    }

    @Override
    public boolean isHeld(String holdId) {
        return Boolean.TRUE.equals(heldById.get(holdId));
    }

    void clearOnly(String reserveKey) {
        Hold hold = holdsByKey.remove(reserveKey);
        if (hold != null) {
            heldById.remove(hold.holdId());
        }
    }
}
```

Fake cố ý giữ API đơn giản để dễ nhìn **hold state**. Production phải xác minh capacity/TTL/ownership, identity của release operation và race giữa multiple holds. Một fake chỉ là ledger trong JVM không thay DB/broker tests cho Inventory Service.

### 13.5. Test-only dependency injection

Trong `@SpringBootTest` có thể dùng:

```java
@TestConfiguration(proxyBeanMethods = false)
class SagaProviderTestConfiguration {

    @Bean
    @Primary
    InventoryLedgerFake fakeInventory() {
        return new InventoryLedgerFake();
    }

    @Bean
    @Primary
    PaymentLedgerFake fakePayment() {
        return new PaymentLedgerFake();
    }
}
```

Hai classes triển khai interfaces Gateway nên Spring inject chúng vào Saga orchestrator thay HTTP clients production. Khi cần kiểm **RestClient serialization** riêng, không override Gateway bằng in-memory fake; thay endpoint bằng WireMock real server. Không trộn hai scopes rồi báo rằng một test đã kiểm cả HTTP network nếu thực tế chỉ gọi Java interface.

## 14. Saga orchestrator: lưu trạng thái trước khi gọi remote

### 14.1. Vai trò của các thành phần

Một kiến trúc có thể tách:

```text
PaidEnrollmentController
    -> PaidEnrollmentSagaService
       -> SagaRepository (PostgreSQL)
       -> InventoryGateway (HTTP or test fake ledger)
       -> PaymentGateway (HTTP or test fake ledger)
       -> EnrollmentConfirmation (local DB transaction)
       -> Scheduler/Reconciler (durable resume)
```

Tính đúng dựa trên **durable transition** và **stable keys**; không dựa trên việc toàn bộ method `resume()` chạy một mạch không crash.

### 14.2. Skeleton orchestrator theo từng stage

```java
// Skeleton: interfaces SagaRepository and ConfirmationService
// are owned by the application and must be implemented
// against PostgreSQL with transaction/optimistic locking.

@Service
class PaidEnrollmentSagaService {

    private final SagaRepository sagas;
    private final InventoryGateway inventory;
    private final PaymentGateway payment;
    private final ConfirmationService confirmation;

    // Constructor injection omitted for lesson focus.

    UUID start(UUID requestId, UUID courseId) {
        // Persist STARTED, stable keys, resource ownership.
        return sagas.createStarted(requestId, courseId);
    }

    void advanceOnce(UUID sagaId) {
        SagaState saga = sagas.load(sagaId);

        switch (saga.stage()) {
            case STARTED -> {
                try {
                    Hold hold = inventory.reserve(
                        saga.reserveKey(), saga.courseId());

                    sagas.markSeatHeld(
                        sagaId, saga.version(), hold.holdId());
                } catch (RemoteOutcomeUnknown uncertain) {
                    sagas.markReserveUnknown(sagaId);
                }
            }
            case SEAT_HELD -> {
                try {
                    Charge charge = payment.charge(
                        saga.chargeKey(), saga.amountMinor());

                    sagas.markCharged(
                        sagaId, saga.version(),
                        charge.paymentId());
                } catch (PaymentDeclined declined) {
                    sagas.markCompensating(
                        sagaId, "PAYMENT_DECLINED");
                } catch (RemoteOutcomeUnknown uncertain) {
                    sagas.markChargeUnknown(
                        sagaId, "PAYMENT_OUTCOME_UNKNOWN");
                }
            }
            case CHARGED -> {
                try {
                    // Confirm enrollment + mark COMPLETED
                    // in one local DB transaction.
                    confirmation.confirmAndComplete(saga);
                } catch (KnownPreCommitFailure failure) {
                    sagas.markCompensating(
                        sagaId, "CONFIRMATION_FAILED");
                }
            }
            case COMPENSATING, COMPENSATION_PENDING ->
                attemptCompensation(sagaId);
            case CHARGE_UNKNOWN ->
                reconcileChargeByStableKey(sagaId);
            case RESERVE_UNKNOWN ->
                reconcileReserveByStableKey(sagaId);
            case COMPLETED, COMPENSATED, MANUAL_REVIEW -> {
                // Terminal according to domain policy.
            }
        }
    }

    // Implement these with durable saga state and
    // provider lookup/compensation contracts.
    void attemptCompensation(UUID sagaId) { /* ... */ }
    void reconcileChargeByStableKey(UUID sagaId) { /* ... */ }
    void reconcileReserveByStableKey(UUID sagaId) { /* ... */ }
}
```

**Đây là skeleton thiết kế, không phải source code hoàn chỉnh để copy/build trực tiếp.** Cần định nghĩa `SagaState`, `SagaRepository`, `KnownPreCommitFailure`, constructor injection, optimistic-lock CAS, transaction boundaries và retry/job lease policy. Bài thực hành tập trung vào **những hành vi phải kiểm**, không giả vờ một switch statement ngắn đã xử lý hết các lỗi phân tán.

### 14.3. Trạng thái cần persist **trước hoặc sau** mỗi remote call

Một orchestrator không nên chỉ giữ `holdId` và `paymentId` trong local Java variables. Nếu process restart sau remote effect trước khi lưu value, chỉ còn stable key để tra cứu. Saga store phải lưu key **trước remote call** và cập nhật outcome ở local transaction **sau response đã xác minh**.

Khi nhiều workers có thể resume cùng Saga, dùng `version` CAS hoặc lease/fencing để tránh hai workers cùng gửi remote commands với keys khác nhau. Retry dùng cùng key vẫn giúp chống duplicate remote effects, nhưng không thay state transition concurrency control trong DB.

### 14.4. Compensation phải có state bền vững

Quy tắc gợi ý:

```text
If payment confirmed and enrollment confirm failed:
  persist COMPENSATING
  refund using stable refundKey
  if refund confirmed:
      release using stable releaseKey
  if both confirmed:
      persist COMPENSATED
  if either result failed/unknown:
      persist COMPENSATION_PENDING
      schedule retry/reconcile with same keys
```

**Không** mark `COMPENSATED` trước khi cả refund và release đạt outcome theo contract. Nếu refund timeout sau khi đã được thực hiện, lookup/refund idempotency giúp resume, không gửi refund với key mới. Nếu provider không thể trả trạng thái chắc chắn, chuyển manual review thay vì xóa Saga.

### 14.5. Case “đã thu tiền nhưng chưa confirm”

Khi xác nhận enrollment lỗi **trước local commit**, có thể retry confirmation với cùng key nếu policy cho phép, hoặc compensation nếu workflow quyết định không tiếp tục. Khi lỗi rơi **trong COMMIT** và không biết transaction đã commit hay chưa, không nên refund ngay: tra cứu trạng thái enrollment authoritative bằng Saga/confirm key trước. Đây là analog của payment timeout-after-effect.

### 14.6. Các bài test phải nhìn cả Saga DB và remote ledger

Một assertion `saga.stage == COMPENSATED` không đủ nếu fake provider vẫn có payment charged hoặc inventory seat held. Oracle tốt:

```text
saga.stage == COMPENSATED
AND inventory.isHeld(holdId) == false
AND payment.isRefunded(paymentId) == true
AND no confirmed enrollment for sagaId
```

Với known decline trước charge:

```text
saga.stage == COMPENSATED
AND inventory.isHeld(holdId) == false
AND payment.findCharge(chargeKey) == empty
```

Nếu charge outcome UNKNOWN:

```text
saga.stage == CHARGE_UNKNOWN
AND same chargeKey kept
AND no automatic claim that "charge absent"
```

Trong production, “findCharge empty” có thể là eventual lookup lag chứ không xác nhận mạnh **không có charge**. Test fake phải mô hình lookup contract rõ.
## 15. JUnit Saga: các phép kiểm lỗi giữa chừng

### 15.1. Test class sử dụng real Saga DB và fake ledgers

Phần này trình bày **mẫu viết integration test** cho `PaidEnrollmentSagaService` sau khi người học đã hiện thực `SagaRepository`, state machine, `ConfirmationService` và các methods ở skeleton mục 14. Không coi các phương thức chưa được hiện thực đó là code biên dịch được sẵn.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;

import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.context.annotation.Import;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.annotation.DirtiesContext;

import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.assertj.core.api.Assertions.*;

@Testcontainers
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.NONE)
@Import(SagaProviderTestConfiguration.class)
@DirtiesContext(
    classMode = DirtiesContext.ClassMode.AFTER_CLASS)
class PaidEnrollmentSagaIT {

    @Container
    @ServiceConnection
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @Autowired PaidEnrollmentSagaService sagas;
    @Autowired JdbcTemplate jdbc;
    @Autowired InventoryLedgerFake inventory;
    @Autowired PaymentLedgerFake payment;

    private final List<UUID> ownedSagaIds =
        new ArrayList<>();

    private UUID begin() {
        UUID sagaId = sagas.start(
            UUID.randomUUID(), UUID.randomUUID());
        ownedSagaIds.add(sagaId);
        return sagaId;
    }

    private String stage(UUID sagaId) {
        return jdbc.queryForObject("""
            SELECT stage FROM paid_enrollment_sagas
            WHERE saga_id=?
            """, String.class, sagaId);
    }

    private String holdId(UUID sagaId) {
        return jdbc.queryForObject("""
            SELECT hold_id FROM paid_enrollment_sagas
            WHERE saga_id=?
            """, String.class, sagaId);
    }

    private String paymentId(UUID sagaId) {
        return jdbc.queryForObject("""
            SELECT payment_id FROM paid_enrollment_sagas
            WHERE saga_id=?
            """, String.class, sagaId);
    }

    @AfterEach
    void cleanupOwnedSagas() {
        for (UUID id : ownedSagaIds) {
            // Ensure async workers are stopped or terminal
            // before deleting durable state in a real suite.
            payment.clearOnly(
                id + ":charge", id + ":refund");
            inventory.clearOnly(id + ":reserve");

            jdbc.update("""
                DELETE FROM paid_enrollment_sagas
                WHERE saga_id=?
                """, id);
        }
        ownedSagaIds.clear();
    }
}
```

**Ràng buộc:** `SagaRepository.createStarted` phải trả đúng `sagaId` và tạo key deterministic từ saga ID (ví dụ `S:reserve`/`S:charge`); trong các tests bên dưới giả định implementation đã đáp ứng. Provider fakes là Java in-memory ledger với IDs tách biệt, **không phải HTTP integration**.

### 15.2. Case S2: payment bị từ chối trước effect

```java
@Test
void declinedChargeReleasesExistingInventoryHold() {

    UUID sagaId = begin();

    // STARTED -> SEAT_HELD
    sagas.advanceOnce(sagaId);
    assertThat(stage(sagaId)).isEqualTo("SEAT_HELD");

    String hold = holdId(sagaId);
    assertThat(inventory.isHeld(hold)).isTrue();

    payment.declineBeforeCharge(sagaId + ":charge");

    // SEAT_HELD -> COMPENSATING
    sagas.advanceOnce(sagaId);
    assertThat(stage(sagaId))
        .isEqualTo("COMPENSATING");

    // COMPENSATING -> COMPENSATED
    sagas.advanceOnce(sagaId);

    assertThat(stage(sagaId))
        .as("sagaId=%s expected compensated", sagaId)
        .isEqualTo("COMPENSATED");

    assertThat(inventory.isHeld(hold))
        .as("sagaId=%s hold must be released", sagaId)
        .isFalse();

    assertThat(payment.findCharge(
        sagaId + ":charge")).isEmpty();
}
```

Nếu test chỉ assert Saga stage, code có thể mark `COMPENSATED` nhưng quên gọi Inventory release. Test kiểm **remote ledger**, vì Saga compensation là business operation, không phải rollback SQL.

### 15.3. Case S3: charge commit xong response mất

```java
@Test
void lostChargeResponseIsReconciledByStableKey() {

    UUID sagaId = begin();
    sagas.advanceOnce(sagaId); // seat held

    String chargeKey = sagaId + ":charge";
    payment.loseAckAfterCharge(chargeKey);

    sagas.advanceOnce(sagaId);

    assertThat(stage(sagaId))
        .as("sagaId=%s ambiguous remote payment", sagaId)
        .isEqualTo("CHARGE_UNKNOWN");

    assertThat(payment.countChargesByKey(chargeKey))
        .as("charge was committed at fake provider")
        .isEqualTo(1);

    // A later reconciliation uses the SAME chargeKey.
    sagas.advanceOnce(sagaId);

    assertThat(stage(sagaId)).isEqualTo("CHARGED");
    assertThat(payment.countChargesByKey(chargeKey))
        .isEqualTo(1);

    // CHARGED -> COMPLETED after local confirmation.
    sagas.advanceOnce(sagaId);
    assertThat(stage(sagaId))
        .isEqualTo("COMPLETED");
}
```

Mục tiêu là phát hiện implementation sai kiểu “timeout ⇒ chưa charge ⇒ tạo payment key mới”. Sau lookup, không nên charge lại với key mới hoặc refund một charge vẫn cần cho enrollment thành công.

**Giới hạn fake:** `findCharge` ở đây trả kết quả mạnh tức thì. Nếu provider lookup thật eventual, khi trả “not found” có thể vẫn chưa xác nhận absence; Saga phải tiếp tục ở `CHARGE_UNKNOWN` đến khi có kết quả chắc chắn/theo policy.

### 15.4. Case S4: compensation thất bại một lần

Giả định `ConfirmationService` có failpoint theo sagaId ném lỗi **trước local commit** và code Saga đã lưu `COMPENSATING`:

```java
@Test
void compensationFailureRemainsRetryable()
        throws Exception {

    UUID sagaId = begin();

    sagas.advanceOnce(sagaId); // STARTED -> SEAT_HELD
    sagas.advanceOnce(sagaId); // SEAT_HELD -> CHARGED

    String hold = holdId(sagaId);
    String chargedPaymentId = paymentId(sagaId);

    confirmationFaults.failBeforeCommit(sagaId);
    sagas.advanceOnce(sagaId);

    assertThat(stage(sagaId))
        .isEqualTo("COMPENSATING");

    payment.failNextRefund(sagaId + ":refund");

    sagas.advanceOnce(sagaId);

    assertThat(stage(sagaId))
        .isEqualTo("COMPENSATION_PENDING");

    assertThat(payment.isRefunded(chargedPaymentId))
        .isFalse();

    // Retry uses same refund/release keys.
    sagas.advanceOnce(sagaId);

    assertThat(stage(sagaId))
        .isEqualTo("COMPENSATED");
    assertThat(payment.isRefunded(chargedPaymentId))
        .isTrue();
    assertThat(inventory.isHeld(hold))
        .isFalse();
}
```

Test này cần thêm test-managed bean `confirmationFaults` trong project; nó là skeleton bài tập, **không thể chạy nguyên xi** nếu chưa cài đặt failpoint và `ConfirmationService`. Nếu saga implementation chọn thứ tự compensation khác (release trước refund), expected intermediate ledger có thể khác; bất biến cuối vẫn là **refund/release theo business policy và durable retry state**.

### 15.5. Case xác nhận enrollment thất bại trong COMMIT

Lỗi trước commit có outcome rõ: local confirmation rollback. Nhưng nếu DB connection mất đúng khi COMMIT, result có thể `UNKNOWN`; Saga không được tự động chuyển sang compensation trước khi query state authoritative theo Saga/confirmation key.

Test phải có hai faultpoints **khác nhau**:

1. `beforeCommitFailure`: xác nhận chắc chắn không commit; phép thử rollback + compensation.
2. `commitOutcomeAmbiguous`: không khẳng định đã rollback; phép thử reconciliation/read-your-writes với key ổn định.

Không dùng một `RuntimeException` tùy tiện để giả cả hai semantics.

### 15.6. Case restart/resume

Để kiểm recovery:

1. Persist `SEAT_HELD` hoặc `CHARGE_UNKNOWN` ở PostgreSQL.
2. Kết thúc/cancel worker trước đó, không xóa database.
3. Khởi động lại Saga worker hoặc dựng context mới trỏ vào **cùng test-owned database**.
4. Load saga state và keys từ DB, không lấy state cũ từ Java singleton field.
5. Gọi resume, assert không tạo thêm hold/charge với key mới.
6. Kiểm stage cuối và remote ledger.

Một test chỉ gọi `advanceOnce` hai lần trong cùng JVM chứng minh logic resume theo trạng thái nhưng **chưa** chứng minh phục hồi sau process crash thật. Để thử crash recovery cần process/container lifecycle được kiểm soát và database còn sống qua restart.

## 16. Kiểm HTTP provider adapter bằng WireMock

### 16.1. Ranh giới khác với fake ledger

Nếu `PaymentGateway` production dùng RestClient gọi HTTP:

```text
Saga orchestrator
  -> PaymentGateway adapter / RestClient
     -> HTTP POST /v1/charges
        -> WireMock dynamic port
```

Test với WireMock thật bảo vệ URL, HTTP method, serialization, headers, timeout và retry. Dùng WireMock request journal; không lấy Mockito verify làm network evidence.

### 16.2. HTTP request với key đúng

```java
provider.stubFor(post(urlEqualTo("/v1/charges"))
    .withHeader(
        "Idempotency-Key",
        equalTo(chargeKey))
    .willReturn(
        aResponse()
            .withStatus(201)
            .withHeader(
                "Content-Type", "application/json")
            .withBody("""
                {"paymentId":"PAY-IT","state":"CHARGED"}
                """)));

// Invoke Spring RestClient-based payment adapter.
Charge receipt = paymentAdapter.charge(chargeKey, 1500);

assertThat(receipt.paymentId()).isEqualTo("PAY-IT");

provider.verify(1, postRequestedFor(
        urlEqualTo("/v1/charges"))
    .withHeader(
        "Idempotency-Key",
        equalTo(chargeKey))
    .withRequestBody(
        matchingJsonPath("$.amountMinor",
            equalTo("1500"))));
```

Snippet giả định `WireMockServer provider` đã start ở dynamic port, adapter đã được trỏ tới `provider.baseUrl()` qua dynamic property trước Spring context init, và dùng imports WireMock/AssertJ. Trong parallel tests, không dùng shared `resetAll` để xóa stubs/journal của test khác; chọn server riêng hoặc matcher theo synthetic chargeKey.

### 16.3. Known failure và outcome UNKNOWN không đồng nghĩa

Một stub trả HTTP 402/declined theo **contract chắc không charge** có thể được Saga phân loại `PaymentDeclined` và bắt đầu release hold.

Một stub đặt delay lớn hơn HTTP client read timeout chỉ chứng minh **client không có response đúng hạn**. Nó không tạo ledger charge bền vững theo mặc định. Nếu muốn kiểm W3/S3 “payment đã commit rồi response mất”, phải có stateful fake HTTP server ghi ledger **trước** khi delay/drop response hoặc provider sandbox có query API. Oracle phải đọc ledger, không suy từ delay.

### 16.4. Kiểm retry semantics ở WireMock

```java
var calls = provider.findAll(
    postRequestedFor(urlEqualTo("/v1/charges")));

assertThat(calls)
    .as("sagaId=%s HTTP charge attempts", sagaId)
    .hasSize(expectedAttempts);

assertThat(calls)
    .allSatisfy(call ->
        assertThat(call.getHeader("Idempotency-Key"))
            .isEqualTo(sagaId + ":charge"));
```

Số HTTP attempts chỉ là transport observation. Một Saga có thể hợp lệ retry hai lần với **một logical payment effect** nếu provider tôn trọng idempotency. Cần provider ledger để assert effect count.

### 16.5. Thực hành mở rộng HTTP stateful fake

Có thể triển khai một fake provider HTTP bằng controller test riêng:

```text
POST /v1/charges
  -> fake ledger UPSERT by Idempotency-Key
  -> if test scenario=LOSE_ACK:
       sleep/drop HTTP response AFTER ledger commit

GET /v1/charges/by-key/{key}
  -> read fake ledger with defined consistency

POST /v1/refunds
  -> UPSERT refund by Idempotency-Key
  -> optionally fail/drop reply AFTER effect
```

Nếu dùng WireMock extension với custom stateful transformer, phải test chính transformer/ledger để chắc fault window ở đúng thứ tự. Test không gửi các request này tới provider production. Đừng để fake provider thực thi logic dựa vào secret HTTP test header mà ứng dụng production có thể nhận từ client ngoài.
## 17. Ma trận thực hành tổng hợp: lỗi ở đâu, assert ở đâu?

Đây là **test plan** được thiết kế để mỗi case trả lời một câu hỏi rõ. Không phải mọi case phải khởi chạy toàn bộ Kafka, PostgreSQL, HTTP và external fake cùng lúc.

| ID | Failure point / scenario | Điểm quan sát | Expected invariant |
| --- | --- | --- | --- |
| O01 | POST hợp lệ, không fault | HTTP + PostgreSQL | 201, Location hợp lệ, 1 enrollment, 1 outbox |
| O02 | Fault sau business INSERT | PostgreSQL | 0 committed enrollment, 0 outbox |
| O03 | Fault sau outbox INSERT trước COMMIT | PostgreSQL | Cả business và outbox rollback |
| O04 | SQL JSON serialization/constraint failure | PostgreSQL | Cùng transaction rollback đúng |
| O05 | Client mất HTTP response sau DB commit | PostgreSQL + idempotency lookup | Request K có 1 logical enrollment/event |
| O06 | Relay lỗi chắc chắn trước send | Outbox row | PENDING/retryable; chưa mất intent |
| O07 | Kafka send ACK ambiguous | Outbox + Kafka evidence nếu có | Không tự khẳng định zero broker record |
| O08 | ACK rồi relay fault trước mark | Kafka + PostgreSQL | Cùng eventId có thể publish lại; cuối cùng SENT |
| O09 | Hai relay workers claim cùng row | DB claim/lease + Kafka | Retry/lease không làm mất event; monitor duplicates |
| O10 | Consumer xử lý record một lần | Inbox + progress | 1 processed marker, 1 progress effect |
| O11 | Consumer redelivery cùng eventId | Inbox + progress | Vẫn 1 logical effect |
| O12 | Fault sau inbox insert trước business effect | PostgreSQL transaction | Rollback cả inbox và progress, retry thành công |
| O13 | Consumer commit effect nhưng offset chưa ACK | Kafka listener + DB | Redelivery không double apply |
| O14 | EventId giống nhau nhưng payload khác | Event contract + inbox hash | Detect mismatch, không silently overwrite |
| S01 | Inventory reserve thành công | Inventory fake ledger + Saga DB | 1 hold, SEAT_HELD |
| S02 | Reserve timeout trước/hoặc sau effect | Saga + Inventory lookup | RESERVE_UNKNOWN, stable reserve key |
| S03 | Payment DECLINED chắc trước effect | Saga + ledgers | Release hold, COMPENSATED, no charge |
| S04 | Payment charge commit rồi ACK lost | Saga + Payment ledger | CHARGE_UNKNOWN, 1 charge, reconcile |
| S05 | Payment status lookup trả UNKNOWN | Saga DB | Không tự refund/charge key mới |
| S06 | Confirm enrollment fail trước local commit | Saga + DB + ledgers | Chuyển compensation/retry theo policy |
| S07 | Confirm DB COMMIT outcome ambiguous | Primary DB + Saga | Reconcile, không tự xác nhận rollback |
| S08 | Refund fail một lần | Saga + ledger | COMPENSATION_PENDING, retry same refund key |
| S09 | Refund ACK lost sau refund commit | Saga + Payment status | Không refund hai logical lần |
| S10 | Release hold fail một lần | Saga + Inventory ledger | Retry release same key; không mark COMPENSATED sớm |
| S11 | Saga worker restart sau CHARGE_UNKNOWN | Durable Saga DB + ledgers | Resume không tạo new charge key |
| S12 | Hai workers resume cùng saga | Optimistic lock/lease + ledgers | Không double transition/effect |
| I01 | Hai tests chạy parallel với UUID riêng | Database/topic/fakes | Không xóa/đọc lẫn fixture |
| I02 | CI preflight không có Docker | Pipeline lifecycle | NOT_EXECUTED, không báo product bug |
| I03 | Test timeout nhưng provider đã effect | Ledger + error state | Không suy timeout là rollback |

### 17.1. Ưu tiên làm các case nào trước?

Với một bài workshop 90–120 phút, có thể thực hiện theo mức độ:

1. **Bắt buộc:** O01/O02/O03 — PostgreSQL atomicity và fault injection.
2. **Bắt buộc:** O08/O11 — Kafka duplicate và idempotent consumer effect.
3. **Bắt buộc:** S03/S04/S08 — known failure, unknown outcome và compensation retry.
4. **Nâng cao:** O09/O13/S07/S11/S12 — concurrency, Kafka offset, commit ambiguity và crash recovery.
5. **CI audit:** I01/I02/I03 — isolation và pipeline classification.

Các case nâng cao cần nhiều infrastructure/harness hơn và **không thể suy pass** từ các case cơ bản.

## 18. CI: chạy đúng scope và giữ bằng chứng

### 18.1. Chia test suites theo dependency

```text
compile / unitTest
    |
    +-- outbox-db-it
    |     PostgreSQL Testcontainers
    |     business + outbox transaction/rollback
    |
    +-- outbox-kafka-it
    |     PostgreSQL + Kafka Testcontainers
    |     relay send/ACK/duplicate
    |
    +-- consumer-it
    |     PostgreSQL (+ Kafka if testing listener)
    |     inbox transaction + redelivery
    |
    +-- saga-it
          PostgreSQL + controlled fake ledgers
          optionally WireMock for real HTTP adapter
```

Các nhóm có thể chạy song song nếu resource IDs, topics, context/container lifecycles và CI budgets được kiểm soát; **không** cho destructive broker restart test dùng chung Kafka container với tests khác.

### 18.2. Cấu hình tags JUnit

```java
@Tag("integration")
@Tag("outbox")
class EnrollmentOutboxIT { /* ... */ }

@Tag("integration")
@Tag("messaging")
class EnrollmentRelayKafkaIT { /* ... */ }

@Tag("integration")
@Tag("saga")
class PaidEnrollmentSagaIT { /* ... */ }
```

Khi Gradle/Maven chọn theo tag, phải chắc build tool thật sự chạy các classes đó; test không discovered có thể làm pipeline “xanh” giả. Không tắt Saga tests vì khó ổn định mà không có quarantine/coverage policy rõ.

### 18.3. Pipeline provider-neutral

```yaml
stages:
  - name: compile
    run: gradle compileTestJava

  - name: environment_preflight
    check:
      - docker daemon reachable
      - image registry accessible
      - enough disk and memory

  - name: outbox_db_it
    run: integration tests tagged outbox

  - name: messaging_it
    run: integration tests tagged messaging

  - name: saga_it
    run: integration tests tagged saga

  - name: collect
    always: true
    artifacts:
      - JUnit XML
      - build logs
      - test container logs (redacted)

  - name: aggregate
    require:
      - all mandatory suites passed
      - required tests discovered
      - environment preflight passed
```

Đây là **sơ đồ pseudoconfiguration**, không phải cú pháp chạy trực tiếp của GitHub Actions/GitLab/Jenkins. Pipeline thật phải dùng cơ chế `always` để thu artifacts khi test fail và bảo toàn exit code. Đừng set `ignoreFailures=true` rồi coi toàn bộ build PASS nếu không có bước aggregate test results.

### 18.4. Định danh và isolation cho CI

- `runId` riêng cho mỗi CI job/fork.
- UUID riêng cho `requestId`, `eventId`, `enrollmentId`, `sagaId`.
- Kafka topic/group theo test class/run hoặc record filter theo ID; không dùng `auto.offset.reset=latest` nếu event có thể publish trước assignment.
- PostgreSQL Testcontainers theo class/context với lifecycle tương thích Spring context cache; không để DataSource trỏ container đã stop.
- WireMock scenario fake theo request key hoặc server riêng; không resetAll shared instance khi tests parallel.
- Fake ledgers không dùng static global state không có ownership; cleanup theo keys của test.
- Nếu dùng `@Execution(CONCURRENT)`, audit toàn bộ mutable state; các samples dùng static `@Container` theo Jupiter extension nên thận trọng với parallel execution của extension tùy phiên bản.
- Failpoint keyed theo resource ID, không có nút “fail next payment” toàn cục.
- Không delete topic/bucket/DB schema của test khác.
- Với Saga async worker, đợi terminal hoặc dừng worker/futures trước teardown.

### 18.5. Chờ bounded, không ngủ cố định

```java
await()
    .alias("sagaId=" + sagaId +
           " must be COMPENSATED")
    .atMost(Duration.ofSeconds(15))
    .pollInterval(Duration.ofMillis(200))
    .untilAsserted(() -> {
        String actual = jdbc.queryForObject("""
            SELECT stage FROM paid_enrollment_sagas
            WHERE saga_id=?
            """, String.class, sagaId);

        assertThat(actual)
            .as("sagaId=%s expected=COMPENSATED " +
                "actual=%s; source=PostgreSQL",
                sagaId, actual)
            .isEqualTo("COMPENSATED");
    });
```

Poll đúng **durable Saga stage**. Sau khi terminal, kiểm luôn provider ledgers; một DB stage đúng nhưng hold/charge vẫn chưa được bù trừ là bug. Deadline test không phải guarantee p95/p99; để đo latency SLO cần workload/metrics riêng.

### 18.6. Báo cáo expected/actual và failure window

```text
test=PaidEnrollmentSagaIT.lostChargeResponseIsReconciled
sagaId=<synthetic UUID>
failureWindow=PAYMENT_COMMITTED_RESPONSE_LOST
expectedStageAfterFault=CHARGE_UNKNOWN
actualStageAfterFault=CHARGE_UNKNOWN
expectedPaymentEffects=1
actualFakePaymentEffects=1
reconciliationKey=<sagaId>:charge
expectedFinalStage=COMPLETED
actualFinalStage=COMPLETED
postgresEvidence=PASS
providerFakeLedgerEvidence=PASS
realHttpProviderEvidence=NOT_IN_SCOPE
result=PASS
```

Một report Kafka:

```text
test=EnrollmentRelayKafkaIT.ackThenFault
eventId=<synthetic UUID>
expectedOutboxAfterFault=PENDING
actualOutboxAfterFault=PENDING
source=PostgreSQL
expectedBrokerDelivery=at least one before retry
actualMatchingKafkaRecords=2 (controlled experiment)
finalOutboxStatus=SENT
consumerBusinessEffect=NOT_EVALUATED
result=PASS
```

**Không** ghi consumer effect PASS khi không có consumer test. Phân biệt `NOT_IN_SCOPE`, `NOT_EVALUATED` và `UNKNOWN`. Nếu timeout test mà broker ACK status không rõ, đừng ghi “Kafka no event” khi chỉ biết call không có response.

## 19. Anti-patterns cần tránh

### 19.1. Lầm tưởng `@Transactional` bao trùm remote calls

```java
@Transactional
void payAndReserve() {
    inventory.reserve(...);  // remote side effect
    payment.charge(...);     // remote side effect
    jdbc.update("INSERT ...");
}
```

Nếu JDBC rollback, remote hold/charge **không tự được hoàn tác**. Dùng Saga/compensation, stable keys và status lookup.

### 19.2. Publish Kafka trước local commit

Nếu send đã ACK rồi DB rollback, consumer có thể xử lý event cho aggregate không tồn tại. Dùng transactional outbox hoặc cơ chế nhất quán được thiết kế rõ; đừng suy từ transaction annotation là Kafka và DB commit chung.

### 19.3. Chỉ assert response status

HTTP 201 không chứng minh outbox row đã commit; HTTP timeout không chứng minh DB rollback. Query authoritative source sau request theo business key, ghi rõ scope.

### 19.4. Dùng Mockito verify thay broker evidence

`verify(kafkaTemplate).send(...)` chứng minh call vào mock, không chứng minh broker ACK. Với messaging integration hãy đọc record thật từ Kafka Testcontainers. Với consumer effect, kiểm inbox/projection DB nữa.

### 19.5. Đòi đúng một Kafka record trong at-least-once

Trong ACK-before-mark, duplicate physical records là kết quả có thể xảy ra. Invariant thường là **một logical effect**, không phải one physical delivery; dùng event ID và inbox.

### 19.6. Mark outbox SENT trước khi Kafka ACK

Nếu mark SENT rồi send fail, event bị mất. Test failure window phải bắt được trạng thái SENT nhưng broker không có record. Relay ở mục 9 cố ý mark sau ACK.

### 19.7. Tạo eventId mới khi retry

Nếu cùng outbox intent retry bằng event ID mới, consumer inbox khó dedup. Giữ nguyên `eventId` của logical event; physical Kafka offset có thể khác.

### 19.8. Retry remote payment bằng key mới sau timeout

Remote charge có thể đã commit. Key mới có thể tạo charge lần hai. Dùng stable key và lookup/reconcile trước khi quyết định.

### 19.9. Mark Saga COMPENSATED trước provider compensation ACK/verification

Compensation cũng có timeout/unknown; lưu `COMPENSATION_PENDING`, retry bằng stable keys, kiểm remote ledger. Không xóa Saga row khi state còn unresolved.

### 19.10. Dùng WireMock delay làm bằng chứng charge đã commit

Một HTTP stub delay chỉ chứng minh response không đến kịp. Muốn biết business effect, cần **stateful fake ledger** hoặc provider status API. Không gộp network observation với business observation.

### 19.11. Dọn DB khi worker vẫn chạy

`@AfterEach` xóa enrollment/outbox/Saga ngay khi `POST 202` trả về có thể làm worker fail giữa chừng và ảnh hưởng test sau. Đợi terminal/futures hoặc quản lý worker lifecycle trước cleanup.

### 19.12. Test đủ mọi dependency trong cùng một case

Một integration test chỉ kiểm local outbox rollback không cần Kafka. Tách theo boundary để error message nói được lỗi ở transaction, relay, consumer hay Saga. Chỉ thêm một số end-to-end cases xuyên toàn chuỗi khi cần.

### 19.13. Catch mọi Exception rồi báo “timeout”

Một `NullPointerException` trong helper hoặc HTTP 401 không nên bị che bởi `ignoreExceptions()` rộng. Chỉ retry lỗi transient được định nghĩa, giữ cause khi wrap timeout, in last actual state và expected condition.

### 19.14. Khẳng định “exactly once” mà không định nghĩa cấp

Cần phân biệt:

- Một outbox **logical intent** per command.
- Số Kafka **physical records** có thể lớn hơn một.
- Một consumer **processed marker** per event ID.
- Một **business effect** per event ID.
- Provider **idempotent charge/refund** per operation key.

Test chỉ nên khẳng định lớp nó đã quan sát được.
## 20. Bài tập cuối chương: tự xây test suite và chấm kết quả

### 20.1. Đề bài

Cho hệ thống paid enrollment như ở mục 1. Hãy tổ chức một bài thực hành độc lập thành **bốn phần**:

**Phần A — Transactional outbox (PostgreSQL)**

- Tạo migration `enrollments` và `outbox_events`.
- Implement service tạo enrollment và outbox trong một transaction.
- Thêm failpoints keyed theo requestId sau business INSERT và sau outbox INSERT.
- Viết ít nhất ba integration tests `O01/O02/O03`.
- Kiểm thông tin HTTP + committed DB state, không chỉ ném exception.

**Phần B — Broker relay và consumer**

- Implement relay gửi cùng `eventId`, chờ Kafka ACK rồi mark SENT.
- Thêm faultpoint sau broker ACK/trước DB mark.
- Dùng Kafka Testcontainers; test đọc event payload/key thật từ broker.
- Implement consumer inbox + progress effect cùng local DB transaction.
- Redeliver cùng eventId, assert một processed marker và một progress effect.
- Ghi rõ đâu là at-least-once physical delivery, đâu là logical effect.

**Phần C — Saga có lỗi giữa chừng**

- Tạo Saga table có stage/keys bền vững và optimistic version.
- Implement InventoryGateway và PaymentGateway (test fake ledger).
- Test charge declined trước effect → release hold.
- Test charge đã commit rồi response lost → `CHARGE_UNKNOWN` và lookup bằng key cũ.
- Test refund fail một lần → `COMPENSATION_PENDING` rồi retry thành công.
- Kiểm final Saga stage **và** remote ledger state.
- Nếu có thời gian, thay Java fake bằng HTTP stateful fake + WireMock adapter test.

**Phần D — CI và diagnostics**

- Tách test tags/suites theo PostgreSQL, Kafka, Saga.
- Không dùng global cleanup giữa parallel test methods.
- Thu JUnit XML và container logs khi fail.
- Cho mỗi test report `requestId/eventId/sagaId` synthetic, expected/actual/source/deadline.
- Phân loại lỗi hạ tầng khác business assertion failure.

### 20.2. Quy trình từng bước

1. **Vẽ business invariants.** Viết O1–O4 và S1–S4 trước khi code.
2. **Chia failure windows.** Đặt faultpoints đúng W1/W2/W5 và Saga charge/refund windows.
3. **Chọn authoritative observation.** HTTP response, DB committed rows, Kafka consumer records, remote ledger và state machine.
4. **Chuẩn bị hạ tầng thật theo scope.** PostgreSQL Testcontainers/migration cho Outbox; Kafka Testcontainers chỉ cho relay/consumer.
5. **Tạo fixtures unique.** UUID request/enrollment/event/saga/transaction keys; không dùng dữ liệu người thật.
6. **Viết happy path trước.** O01 và Saga completed không fault.
7. **Viết rollback tests.** O02/O03 failpoint bên trong transaction.
8. **Viết relay ambiguity test.** ACK trước mark, retry giữ eventId.
9. **Viết consumer idempotency test.** Redelivery và lỗi trong inbox transaction.
10. **Viết Saga unknown/compensation tests.** Tách known decline, timeout-after-effect và refund retry.
11. **Audit cleanup.** Worker terminal trước DB delete; consumer closed; fake ledger clear theo keys.
12. **Chạy từng test, toàn class và suite.** Nếu có parallel, audit shared state trước khi bật.
13. **Kiểm report.** Không chỉ `PASS/FAIL`, phải có expected/actual và boundary.
14. **Rerun failures có kiểm soát.** Giữ first failure, không retry mù quáng đến khi xanh.
15. **Nêu giới hạn.** Không báo đã kiểm crash recovery thật nếu chỉ dùng in-process fault hook.

### 20.3. Thang đánh giá 100 điểm

| Tiêu chí | Điểm tối đa | Đạt khi |
| --- | ---: | --- |
| Business invariants/oracle | 15 | Expected độc lập, scope rõ |
| Outbox transaction rollback | 20 | O01/O02/O03 có DB readback sau commit |
| Kafka relay ACK/duplicate | 15 | W5 faultpoint, eventId giữ nguyên, broker evidence |
| Consumer inbox idempotency | 15 | Marker + effect cùng transaction, redelivery |
| Saga known vs unknown failure | 15 | Known decline khác timeout-after-effect |
| Compensation retry | 10 | Durable pending state và remote ledgers đúng |
| Isolation/CI/evidence | 10 | Scoped fixtures, bounded waits, JUnit XML, report |
| **Tổng** | **100** | Các phần có bằng chứng tương ứng |

Đây là rubric học tập, không phải policy CI bắt buộc. Một test có rất nhiều assertions nhưng không phân biệt đúng failure window vẫn có thể không đạt rubric.

### 20.4. Một ví dụ submission report

```yaml
lesson: "Kiểm tra outbox hoặc Saga khi có lỗi giữa chừng"
testRunId: "<synthetic UUID>"

outbox:
  businessCommitAndEventIntent: PASS
  rollbackAfterBusinessInsert: PASS
  rollbackAfterOutboxInsert: PASS
  brokerAckBeforeMark:
    source: "Kafka + PostgreSQL"
    expected: "same eventId re-deliverable"
    actual: "2 physical records with one eventId"
    result: PASS
  consumerLogicalEffect:
    source: "consumer PostgreSQL"
    expected: 1
    actual: 1
    result: PASS

saga:
  knownChargeDecline:
    expected: "COMPENSATED, hold released, no charge"
    actual: "COMPENSATED, released=true, chargeCount=0"
    result: PASS
  lostChargeResponse:
    expected: "CHARGE_UNKNOWN then reconcile"
    actual: "CHARGE_UNKNOWN then CHARGED"
    result: PASS
  refundRetry:
    expected: "COMPENSATION_PENDING then COMPENSATED"
    actual: "COMPENSATION_PENDING then COMPENSATED"
    result: PASS

notInScope:
  - "real production payment provider"
  - "multi-node broker failover"
  - "full process crash/restart"
status: COMPLETED
```

Dùng **actual lấy từ run thật** khi viết report; các values ở đây chỉ là mô phỏng dạng báo cáo. Trường `status: COMPLETED` ở **bản report minh họa**, không liên quan tới trường status của YAML metadata bài học.

## 21. Bảng xử lý sự cố khi test lỗi

| Triệu chứng | Khả năng | Kiểm tra tiếp |
| --- | --- | --- |
| O01 trả 201 nhưng outbox=0 | Business+outbox không cùng code path hoặc transaction | SQL, transaction proxy, after-commit behavior |
| O02 còn business row sau exception | Transaction không active, auto-commit hoặc self-invocation | Spring proxy, `@Transactional`, DB read after commit |
| O03 business=0 nhưng outbox=1 | Outbox không cùng transaction hoặc schema khác | Transaction manager, DataSource, FK/scope |
| HTTP timeout nhưng enrollment tồn tại | Response lost after commit | Query by requestId/idempotency result |
| Kafka send method được gọi nhưng no record | Send chưa ACK, broker/serialization/topic fail | Future result, bootstrap, topic metadata |
| Outbox SENT mà Kafka không có event | Mark trước ACK hoặc sai topic/group/offset | Mark timing, producer logs, observer assignment |
| Relay sau ACK fault nhưng outbox SENT | Faultpoint đặt sau mark hoặc mark đã commit trước | Code ordering, SQL state |
| Two broker records cùng eventId | At-least-once retry/ACK ambiguity | Consumer logical effect, không tự coi bug |
| Consumer progressCount=2 | Inbox transaction/idempotency sai | Unique key, processed marker, side effects |
| Inbox count=1, progressCount=0 | Marker commit trước business effect | Transaction boundary, failpoint after inbox |
| Kafka event sai courseId | Mapping/schema bug | Fixture-driven oracle, raw payload đã redact |
| Kafka poll timeout | Consumer assignment/offset, relay off, topic sai | Topic/group/offset/outbox status |
| Saga CHARGE_UNKNOWN nhưng Payment fake có charge | **Expected** sau ACK lost | Reconcile by stable charge key |
| Saga tự release hold khi payment UNKNOWN | Quá sớm khi outcome chưa xác định | Lookup provider, state guards |
| Saga COMPENSATED nhưng hold vẫn active | Missing/failed release | Inventory ledger + compensation state |
| Saga COMPENSATED nhưng payment chưa refund | Compensation marked too soon | Payment ledger/receipt/retry |
| Refund gọi hai lần và tạo double refund | Key không ổn định/provider không idempotent | Stable refund key + ledger |
| Test pass riêng, fail khi chạy cùng suite | Shared fixture/fault hooks | IDs, static state, WireMock reset, Kafka topic |
| Test container running nhưng JDBC fail | Readiness/port/connection details mismatch | Docker logs, mapped host/port, Spring context |
| Kafka consumer test chậm trong CI | Resource budget/assignment/large topic | Own topic, group readiness, Docker CPU |
| Saga test PASS nhưng chỉ dùng Java fake | HTTP boundary chưa kiểm | Thêm WireMock adapter test, nêu NOT_IN_SCOPE |
| Database cleanup FK fail | Async worker còn chạy hoặc sai thứ tự xóa | Wait terminal; child-before-parent |
| JUnit XML thiếu vì test JVM exit 137 | OOM/resource termination | Runner/container memory, forks |
| Provider stub trả 503, test báo payment declined | Error classification sai | Provider contract, safe error code, retry policy |
| Test đợi mãi ở PENDING | Scheduler disabled/lease stuck | Worker status, queue, timeout budget |

### 21.1. Những chẩn đoán không nên vội kết luận

- `Connection refused` chưa đủ để nói Docker down: có thể stale host/port hoặc Spring bean config.
- HTTP `500` chưa đủ để nói sản phẩm sai: có thể fixture trùng key hoặc migration thiếu.
- Kafka timeout chưa đủ để nói broker chưa nhận: consumer assignment/offset/filter có thể sai.
- Payment timeout chưa đủ để nói không charge: fake ledger hoặc provider lookup mới xác nhận được.
- `COMPENSATION_PENDING` chưa phải failure vĩnh viễn: có thể đúng expected state trước retry.
- Rerun xanh không tự chứng minh lần trước là lỗi hạ tầng: có thể race ở application/test.

## 22. Câu hỏi tự đánh giá

1. Vì sao outbox và Saga không đồng nghĩa?
2. Outbox giữ atomicity giữa những writes nào?
3. Outbox có bảo đảm PostgreSQL và Kafka nằm trong cùng transaction không?
4. Nếu Kafka send đã ACK nhưng outbox chưa mark, lần retry có thể làm gì?
5. Vì sao `eventId` phải giữ nguyên qua retry?
6. Khi nào nên assert một Kafka record, khi nào phải assert một logical business effect?
7. Consumer inbox marker và business effect nên commit thế nào?
8. Vì sao consumer offset commit trước business transaction có nguy cơ mất effect?
9. Nếu test chỉ `verify(kafkaTemplate.send)`, còn thiếu boundary nào?
10. Khi server POST commit rồi client timeout, có thể suy rollback không?
11. Dùng `Idempotency-Key` có đủ nếu không có DB uniqueness/replay logic không?
12. Một `@Transactional` ở JUnit test có rollback server HTTP thread không?
13. Fault sau business INSERT và fault sau outbox INSERT cần oracle gì?
14. Vì sao query DB theo `requestId` riêng thay vì `COUNT(*)` toàn bảng?
15. Khi nào cần Kafka topic/group riêng, khi nào filter eventId đủ?
16. Saga là distributed ACID transaction hay business compensation?
17. Vì sao `PaymentDeclined` khác `RemoteOutcomeUnknown`?
18. Provider fake trả timeout có tự chứng minh payment đã commit không?
19. Làm sao giả lập “commit rồi mất response” cho đúng?
20. Khi charge đã commit nhưng response lost, nên dùng key cũ hay key mới?
21. Vì sao `findCharge=empty` ở provider eventual chưa chắc là confirmed absent?
22. Saga có thể mark `COMPENSATED` trước refund/release confirmation không?
23. Nếu refund timeout sau effect, phải xử lý thế nào?
24. Khi nào cần `MANUAL_REVIEW` thay vì tiếp tục retry tự động?
25. Saga worker restart cần đọc những state/keys nào từ database?
26. Điều gì khác giữa failpoint trước commit và COMMIT outcome ambiguity?
27. Vì sao static global failpoint không phù hợp với JUnit parallel?
28. `@DirtiesContext` có tự dọn Kafka records hoặc PostgreSQL rows không?
29. Một CI report cần ghi evidence ở ranh giới nào?
30. Làm sao phân biệt lỗi test harness với lỗi sản phẩm từ một HTTP 500?
31. Khi test pass với Java fake ledgers, có được tuyên bố đã test HTTP provider không?
32. Tại sao deadline Awaitility không phải performance SLO?
33. Vì sao test quarantine/rerun xanh không thay xử lý root cause?
34. Khi report có `NOT_EVALUATED` khác `NOT_IN_SCOPE` thế nào?
35. Bạn sẽ lựa chọn ba bài test ít tốn tài nguyên nhất nhưng có khả năng phát hiện lỗi outbox/Saga nào?

## 23. Checklist trước khi hoàn thành bài thực hành

### 23.1. Contract và failure windows

- [ ] Tôi đã xác định client/consumer/provider nào nhìn thấy kết quả.
- [ ] Tôi viết oracle độc lập từ invariant, không chỉ so response và DB với nhau.
- [ ] Tôi phân biệt outbox local transaction với Saga multi-service transactions.
- [ ] Tôi đánh dấu faultpoints W1/W2/W3/W4/W5/W6 và Saga charge/compensation.
- [ ] Tôi phân biệt known failure, timeout/ACK ambiguity và confirmed remote effect.
- [ ] Tôi ghi rõ boundaries nào thuộc và không thuộc scope của từng test.

### 23.2. Outbox và PostgreSQL

- [ ] Business row và outbox intent nằm trong **một** Spring-managed local transaction.
- [ ] Lỗi giữa hai INSERT rollback cả business row và outbox.
- [ ] Test đọc committed state sau method/HTTP transaction, không chỉ ORM managed entity.
- [ ] Test dùng `requestId`/`eventId` synthetic và query theo owner.
- [ ] Không dùng `@Transactional` ở JUnit test để giả rollback server thread.
- [ ] Payload event có key/type/schema/aggregate ID đúng fixture.
- [ ] Outbox intent không bị nhầm với Kafka broker delivery.
- [ ] Thực tế có timeout sau commit thì test không suy database chắc rollback.

### 23.3. Relay và consumer

- [ ] Relay mark `SENT` **sau** khi broker ACK được xác nhận.
- [ ] Lỗi sau ACK trước mark có thể retry cùng logical eventId.
- [ ] Nếu relay có nhiều workers, cần claim/lease/fencing đúng, không dùng SELECT rồi gửi bừa.
- [ ] Kafka test dùng broker thật và đọc record theo event ID/topic/key đúng.
- [ ] Kafka consumer group/offset/assignment readiness được kiểm soát.
- [ ] Consumer inbox marker và business effect nằm trong cùng DB transaction.
- [ ] Redelivery cùng eventId không tạo double logical effect.
- [ ] Consumer failure sau inbox insert phải rollback và retry được.
- [ ] Tests không đòi exactly-once physical Kafka delivery khi contract chỉ hứa at-least-once.

### 23.4. Saga và compensation

- [ ] Saga state, keys và attempts được lưu bền vững.
- [ ] Reserve/charge/refund/release dùng stable idempotency keys.
- [ ] Known payment decline được phân loại khác payment response timeout.
- [ ] Sau charge outcome UNKNOWN, có provider lookup/reconcile trước compensation.
- [ ] Refund/release có thể thất bại; state `COMPENSATION_PENDING` không bị xóa.
- [ ] Saga chỉ `COMPENSATED` khi provider effect được bù trừ theo contract.
- [ ] Confirmation lỗi trước local commit khác outcome COMMIT ambiguous.
- [ ] Nếu multiple workers resume cùng saga, có optimistic locking/lease.
- [ ] Trong recovery test, restart/resume đọc durable state, không dựa vào Java object cũ.
- [ ] Test kiểm remote ledgers và Saga DB, không chỉ stage field.

### 23.5. CI, isolation và báo cáo

- [ ] Tôi dùng Testcontainers đúng lifecycle, Spring context không trỏ container đã stop.
- [ ] Fixtures/messaging resources/failpoints cô lập per test/run.
- [ ] Không `TRUNCATE`/drop resource shared.
- [ ] Không `resetAll` WireMock chung giữa parallel tests.
- [ ] Background workers/futures được dừng hoặc chờ terminal trước cleanup.
- [ ] Awaitility, Kafka polling và barrier đều có deadline.
- [ ] Khi fail, message ghi expected/actual/source/requestId/eventId/sagaId.
- [ ] JUnit XML, logs và container diagnostics được thu sau failure.
- [ ] Docker/registry/readiness failure không bị gộp với business assertion failure.
- [ ] Không dùng retry mù quáng để che root cause.
- [ ] Logs/artifacts không chứa auth token, payment secret, cookie hoặc PII thật.
- [ ] Không suy SLO từ một test deadline hoặc một run xanh.
- [ ] Report dùng `UNKNOWN`/`NOT_EVALUATED`/`NOT_IN_SCOPE` đúng nghĩa.
- [ ] Tôi có thể giải thích test nào chứng minh local atomicity, broker delivery và Saga compensation.

## 24. Ghi nhớ

**Transactional outbox** giúp giữ **business row và event intent** nhất quán trong **một database transaction**. Nó không tạo transaction giữa PostgreSQL và Kafka. Khi relay gặp lỗi sau broker ACK trước mark, **hai Kafka physical records có thể xuất hiện**; consumer inbox và local business transaction phải ngăn **double logical effect**.

**Saga** xử lý các bước đã có remote effects như giữ chỗ và thu tiền. Một timeout không có nghĩa remote operation chưa xảy ra; Saga phải giữ durable state, stable idempotency keys, query/reconcile outcome và thực hiện **compensation có thể retry**. Không được gọi compensation là ACID rollback xuyên hệ thống.

Đối với cả hai mẫu, integration test có giá trị khi fault được đặt **đúng failure window**, oracle quan sát **đúng ranh giới** (HTTP, PostgreSQL, Kafka, inbox, provider ledger), test data được cô lập và CI report nói rõ expected/actual/nguồn quan sát. Làm được các điều đó giúp bộ kiểm thử phát hiện mất event, duplicate business effect, rollback sai, bù trừ thiếu và trạng thái UNKNOWN bị xử lý sai — những lỗi khó thấy nếu chỉ kiểm một status code hoặc một method invocation.














