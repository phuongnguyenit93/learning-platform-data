# Chọn kết quả có thể quan sát từ ranh giới công khai

> **Chương:** Assertion và bằng chứng  
> **Module:** `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` — học thiết kế kiểm thử tích hợp để xác minh tương tác thật giữa API, service, database, messaging và phụ thuộc bên ngoài. Thực hành JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu để tạo bộ test ổn định trong CI.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **đầu ra quan sát được theo hợp đồng** với trạng thái/method call chỉ thuộc triển khai nội bộ.
2. Xác định ranh giới công khai của một integration test: HTTP request/response, API đọc lại trạng thái, sự kiện đã phát qua broker, giao ước với external service hoặc dữ liệu bền vững tại storage boundary được chọn.
3. Xây dựng **test oracle độc lập** từ yêu cầu nghiệp vụ; chọn assertion đủ mạnh để phát hiện sai mà không quá phụ thuộc chi tiết cài đặt.
4. Giải thích khác biệt giữa `201 Created`, `202 Accepted`, method return, transaction commit, outbox persisted, broker acknowledgement và consumer projection updated.
5. Thiết kế bộ bằng chứng cho thành công, lỗi, rollback, không có side effect, retry/idempotency và eventual consistency.
6. Viết integration test Spring Boot `RANDOM_PORT` + JUnit + PostgreSQL Testcontainers, dùng HTTP thật và query state đã commit để khẳng định API và database thống nhất.
7. Kiểm tra response status, headers, media type, JSON semantic fields và địa chỉ resource một cách ổn định, tránh so raw JSON/timestamps/random IDs mù quáng.
8. Chọn đúng cách quan sát outbound HTTP bằng WireMock và Kafka bằng test consumer/consumer DB boundary, không đồng nhất `Mockito.verify` với bằng chứng đã giao tiếp thật.
9. Dùng polling có deadline, `runId`/`requestId`/`eventId` và controlled failure points để kiểm async effects mà không dựa vào `Thread.sleep`.
10. Tổ chức chứng cứ CI đủ tái lập và chẩn đoán: fixture, expected/observed, source of truth, correlation, giới hạn kết luận và thông tin không nhạy cảm.

## 1. “Có kết quả” khác “có bằng chứng về kết quả”

Giả sử nền tảng học tập có luồng đăng ký khóa học:

```text
Client
  -> POST /enrollments
      -> EnrollmentController
      -> EnrollmentService
          -> PostgreSQL enrollments
          -> PostgreSQL outbox_events
  <- HTTP 201 + Location

OutboxRelay -> Kafka EnrollmentCreated
Consumer -> LearningProgress projection
Client -> GET /enrollments/{id}
```

Một số kiểm tra thường gặp nhưng **chưa đủ**:

- `verify(service).create(any())`: chỉ chứng minh mock/spy đã thấy một method call.
- `assertThat(result).isNotNull()`: một Java object tồn tại, chưa biết database đã commit.
- `assertThat(status).isEqualTo(201)`: HTTP có success code, chưa biết row hay outbox đúng.
- `log.contains("saved")`: log có thể ghi trước commit, bị buffer hoặc sai nhánh.
- `future.isDone()`: future kết thúc, chưa biết thành công hay exception; có thể chỉ là enqueue.
- `kafkaTemplate.send(...)` được gọi: chưa chứng minh broker nhận record và consumer xử lý.
- “Chưa thấy event sau 100 ms”: chưa chứng minh event sẽ không xuất hiện sau đó.

Muốn kiểm **tích hợp**, cần chọn kết quả có thể quan sát qua một ranh giới cụ thể và gắn nó với contract: API nói gì, dữ liệu authoritative có gì, Kafka nhận gì, consumer cuối cùng thấy gì.

### 1.1. Ba câu hỏi trước khi viết assert

1. **Ai quan sát kết quả?** Client của HTTP API, consumer của Kafka, external provider hay database adapter?
2. **Ranh giới nào thuộc phạm vi test?** Request/response, business transaction, outbox, broker, downstream read model?
3. **Bằng chứng nào loại trừ lỗi cần phát hiện?** Một response field, row DB sau commit, event payload, status query hay invariant kết hợp?

Nếu lỗi cần phát hiện là “trả 201 dù transaction rollback”, chỉ xem HTTP 201 là một **oracle yếu**. Nếu mục tiêu là contract-only của một HTTP adapter, query private database schema lại có thể là **assertion không cần thiết** và làm test giòn khi refactor storage.

## 2. “Công khai” được hiểu theo **ranh giới hợp đồng**, không chỉ từ khóa public

Một method Java có modifier `public` không mặc nhiên là public boundary cho hệ thống khác. Ngược lại, một bảng PostgreSQL có thể là **ranh giới mà integration test cố ý chọn** để kiểm durability, dù bảng không phải API công khai cho end user.

Phân biệt:

| Quan sát | Đối tượng thực sự nhìn thấy | Mức ổn định kỳ vọng | Khi nên assert |
| --- | --- | --- | --- |
| HTTP status, headers, JSON body | Client bên ngoài | Cao nếu API public/đã version | Test HTTP contract |
| `GET /resources/{id}` | Client/read model của API | Cao theo contract | Verify state sau command |
| Kafka topic/key/header/payload | Consumer đã tích hợp | Cao theo event contract/version | Producer integration test |
| Provider HTTP request | External service | Cao theo provider API contract | Outbound client test với WireMock/sandbox |
| Row business DB đã commit | Storage adapter/DB và test observer | Phụ thuộc schema thuộc owner | Persistence integration test |
| Row outbox chưa publish | Outbox relay và DB owner | Nội bộ nhưng là boundary có nghĩa | Transactional outbox integration |
| Consumer projection DB | Consumer/storage owner | Theo test scope | Consumer integration/read-model test |
| Java private field/call stack | Implementation | Thấp | Thường unit test hoặc diagnostic |
| Internal method invocation count | Mock/spy | Thấp | Test orchestration, không thay network evidence |
| Console log string | Logging subsystem | Không phải business contract | Chẩn đoán; hiếm khi oracle duy nhất |

**Nguyên tắc:** Chọn **ranh giới gần nhất với mục tiêu kiểm thử nhưng đủ độc lập với implementation**. Với HTTP controller nên ưu tiên các observable của HTTP; với persistence hãy thêm truy vấn database thật; với event producer hãy đọc record thật ở Kafka nếu scope yêu cầu.

### 2.1. Một test không cần assert mọi hệ thống

Nếu chỉ kiểm controller trả `400` cho UUID sai định dạng, không cần khởi chạy Kafka để đọc topic. Nếu kiểm “business row và outbox cùng commit”, PostgreSQL real transaction + row assertions có thể đủ; không cần đợi consumer Kafka.

Mở rộng scope lên toàn bộ hệ thống không tự làm test “đáng tin” hơn: thêm dependency không cần thiết có thể làm test chậm, flaky, khó phân loại lỗi và khó cô lập fixture.

### 2.2. Quan sát được không đồng nghĩa tự chứng minh nguyên nhân

Thấy một Kafka record E không chứng minh **đường nghiệp vụ nào** đã tạo ra E nếu topic bị shared với tests khác. Thấy hai DB rows không chứng minh request nào chịu trách nhiệm nếu fixture không mang requestId. Bằng chứng cần có **định danh tương quan và phạm vi sở hữu**.

## 3. Bốn tầng bằng chứng cho cùng một business command

### 3.1. Thang quan sát theo thời gian

```mermaid
sequenceDiagram
    participant C as HTTP client
    participant A as Application
    participant DB as PostgreSQL
    participant R as Outbox relay
    participant K as Kafka
    participant P as Consumer projection
    C->>A: POST /enrollments, key=K
    A->>DB: INSERT enrollment + outbox E
    DB-->>A: COMMIT
    A-->>C: 201 Created + Location
    Note over C,A: L1: command result visible
    C->>A: GET /enrollments/{id}
    A-->>C: 200 ACTIVE
    Note over DB: L2: durable data visible
    R->>K: publish event E
    K-->>R: broker ack
    Note over K: L3: event visible to broker reader
    K->>P: deliver E
    P->>P: commit projection + inbox
    Note over P: L4: downstream effect visible
```

Bốn mức có ý nghĩa riêng:

1. **L1 — HTTP command response:** API trả status/header/body đúng contract.
2. **L2 — committed business state:** đọc lại resource hoặc DB authoritative sau commit.
3. **L3 — integration event delivered:** broker/test consumer nhìn thấy record hợp lệ với ID, key, schema.
4. **L4 — downstream effect:** consumer đã commit projection/inbox hoặc API downstream trả kết quả như quy định.

Không suy L4 từ L1. Đặc biệt với `202 Accepted`, L1 thường chỉ có nghĩa request **được nhận để xử lý**, chứ chưa có L2, L3 hoặc L4.

### 3.2. Matrix mục tiêu → điểm quan sát

| Mục tiêu | Ranh giới tối thiểu | Assertion thiết yếu | Chưa chứng minh |
| --- | --- | --- | --- |
| API tạo resource theo contract | HTTP | `201`, `Location`, body hợp lệ | DB commit nếu app trả success sai |
| POST và GET nhất quán | HTTP write/read | GET theo Location trả trạng thái mong đợi | Outbox/Kafka |
| Business + outbox atomic | PostgreSQL | Hai rows commit cùng hoặc rollback cùng | Kafka đã nhận |
| Producer phát đúng event | Kafka | Record E key/header/payload đúng | Consumer đã apply |
| Consumer idempotent | Consumer + DB | Một inbox marker, một business effect | REST upstream |
| External API nhận đúng request | WireMock/sandbox | Method, path, body, headers, số attempts | Provider production đã commit |
| Lỗi transaction không để side effect | PostgreSQL | Không có business/outbox rows sau rollback | Async worker khác nếu chưa dừng |
| Retry không double-enroll | API + authoritative state | Hai attempts cùng K, một logical effect | Provider khác ngoài scope |
| Job hoàn thành | Run status + business state | Terminal state phù hợp với transaction | Downstream async đã xong |
| Eventual read model hội tụ | Kafka/consumer/read API | Poll đến trạng thái mục tiêu trong deadline | Tail-latency SLO tổng thể |

## 4. Chuyển yêu cầu thành **test oracle** độc lập

### 4.1. Test oracle là gì?

**Oracle** là quy tắc xác định kết quả nào đúng, dựa trên đặc tả/bất biến nghiệp vụ và fixture; nó không nên được tính từ chính giá trị sai có thể sinh ra bởi hệ thống đang test.

Ví dụ khóa học có `unitPriceMinor=1500`, quantity=2:

```text
Given price = 1.500 minor units
And quantity = 2
Expected total = 3.000 minor units
```

Oracle yếu:

```java
// Cả response và DB có thể bị cùng một bug nhân sai.
assertThat(response.totalMinor())
    .isEqualTo(savedOrder.totalMinor());
```

Oracle mạnh hơn:

```java
assertThat(response.totalMinor()).isEqualTo(3000);
assertThat(savedOrder.totalMinor()).isEqualTo(3000);
```

Giá trị expected được lấy từ fixture/biz rule độc lập, không chỉ so hai outputs vốn có thể chứa cùng lỗi.

### 4.2. Năm tiêu chí của một assertion hữu ích

| Tiêu chí | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Có ý nghĩa nghiệp vụ** | Sai ở đây có làm contract sai? | Một enrollment cho một requestId |
| **Quan sát từ ranh giới phù hợp** | Client/consumer/storage owner có thấy không? | GET resource, Kafka record |
| **Phân biệt lỗi** | Có thể pass khi code sai không? | Chỉ `notNull` là quá yếu |
| **Ổn định** | Refactor hợp lệ có làm test vỡ không? | Assert JSON fields, không assert private DTO toString |
| **Đủ bằng chứng về thời gian** | Trạng thái đã commit/hội tụ chưa? | Query sau commit, bounded polling |

### 4.3. Assertion quá chặt gây brittle test

Không nên mặc định so:

- Toàn bộ raw JSON string khi key order/whitespace không thuộc contract.
- `createdAt` bằng đúng `Instant.now()` của test thread trong môi trường có lệch clock.
- UUID ngẫu nhiên bằng một UUID cố định nếu contract chỉ yêu cầu unique/valid.
- Thứ tự DB rows khi SQL không có `ORDER BY`.
- Java exception message từng ký tự nếu client chỉ thấy safe error code.
- Số private methods gọi bên trong service khi implementation có thể được refactor.
- Header không được public contract bảo đảm như một server-generated debug header.

### 4.4. Assertion quá lỏng gây false-green

Ví dụ:

```java
assertThat(response.getStatusCode().is2xxSuccessful())
    .isTrue();
assertThat(response.getBody()).isNotNull();
```

Không phân biệt `200/201/202`, không kiểm `Location`, resource ID, business status hoặc row count. Nếu contract là “create resource synchronously”, nên assert `201` + address hợp lệ + dữ liệu đúng và row authoritative.

## 5. Chọn HTTP observables: status, headers, media type, body

### 5.1. Contract của Enrollment API minh họa

Request:

```http
POST /enrollments HTTP/1.1
Content-Type: application/json
Idempotency-Key: 2a6c2a5a-3248-4cf9-8e6a-71d1d1957bbd
X-Correlation-Id: it-enroll-42

{
  "courseId": "b5d53ab4-86f9-4ac7-925a-6dc94252d61b",
  "learnerSub": "learner-it-42"
}
```

Response khi tạo đồng bộ:

```http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /enrollments/c4074cf3-afad-4855-8aab-887f2e25dbdb

{
  "enrollmentId": "c4074cf3-afad-4855-8aab-887f2e25dbdb",
  "courseId": "b5d53ab4-86f9-4ac7-925a-6dc94252d61b",
  "status": "ACTIVE"
}
```

Trong ví dụ, contract quy định `201`, media type JSON, `Location` trỏ resource mới và body gồm ID/course/status. Đây là **hợp đồng minh họa**, không phải bắt buộc mọi API phải trả body hoặc Location giống hệt.

### 5.2. Những gì nên assert

- **Exact status khi contract yêu cầu:** `201 Created`, không chỉ 2xx.
- **Content-Type:** media type tương thích `application/json`, chú ý charset/parameters khi framework thêm.
- **Location:** tồn tại, path trỏ đúng resource, không chứa ID khác body.
- **Body:** parse JSON; so semantic fields `courseId`, `status`; xác minh UUID hợp lệ, không hardcode ID ngẫu nhiên.
- **Correlation/idempotency:** nếu contract có response header, xác minh đúng quy định; không tự đòi server echo nếu API chưa hứa.
- **Read-after-write:** GET theo Location trả state hợp lệ khi synchronous consistency đã công bố.
- **Negative cases:** invalid input → 400, unauthorized → 401/403, missing → 404, duplicate/conflict → 409 theo chính sách.

### 5.3. 200, 201, 202 và 204 khác nhau

| HTTP response | Thông điệp thường gặp | Test nên chú ý |
| --- | --- | --- |
| `200 OK` | Thành công, có representation hoặc kết quả | Body theo contract |
| `201 Created` | Resource mới đã được tạo | Resource ID, Location nếu được công bố |
| `202 Accepted` | Đã nhận yêu cầu, xử lý có thể chưa hoàn thành | Status URL/job ID và eventual status |
| `204 No Content` | Thành công không có response body | Body rỗng; không yêu cầu JSON |
| `400 Bad Request` | Input không hợp lệ theo contract | Không tạo side effect |
| `401/403` | Chưa xác thực / không đủ quyền | Không vượt qua auth để tạo resource |
| `404 Not Found` | Resource không tồn tại hoặc không được phép tiết lộ theo contract | Không lộ data của user khác |
| `409 Conflict` | State conflict/idempotency mismatch | Không tạo duplicate effect |
| `429 Too Many Requests` | Rate limiting | Retry-After nếu được hỗ trợ |
| `5xx` | Lỗi server/dependency | Không suy tự động rằng DB rollback |

Một status `202` kèm `jobId` không phải bằng chứng job SUCCEEDED. Ngược lại, `201` không đủ chứng minh Kafka consumer đã cập nhật downstream projection nếu workflow bất đồng bộ.

## 6. Chọn committed-state evidence ở PostgreSQL

### 6.1. Khi API là contract, DB là bằng chứng bổ sung

Nếu bài test nhằm kiểm API contract, một GET theo `Location` là observation tự nhiên từ góc nhìn client. Nhưng nếu mục tiêu là **persistence integration** (transaction, migration, outbox), test được phép query PostgreSQL trực tiếp với `JdbcTemplate` — khi đó test cố ý xác minh storage boundary.

Đừng gọi tên cột DB nội bộ là “public HTTP contract”. Hãy ghi rõ:

> API assertions bảo vệ hành vi công khai; DB assertions bảo vệ tích hợp transaction/durability của hệ thống mà test có quyền quan sát.

### 6.2. Vì sao phải đọc **sau commit**?

Một ORM persistence context có thể chứa entity mới dù SQL chưa flush; JDBC trong cùng transaction có thể đọc row chưa commit, và Java method có thể return trong khi transaction proxy còn chưa commit hoàn chỉnh.

Một test muốn chứng minh durability cần:

- Gọi service **qua Spring proxy**/HTTP endpoint thật.
- Chờ request hoặc business transaction hoàn tất.
- Query từ **transaction/connection độc lập** hoặc từ GET API theo consistency contract.
- Không dùng `@Transactional` trên JUnit method làm fixture chưa commit hoặc che rollback ở server thread.
- Nếu có explicit `flush/clear`, dùng khi cần phân biệt ORM first-level cache với DB, nhưng flush **không đồng nghĩa commit**.

### 6.3. Các loại trạng thái cần phân biệt

```text
Java object exists
  != JPA entity managed
  != SQL statement executed
  != transaction committed
  != downstream received event
  != consumer state committed
```

Tương tự, một SQL row đã commit nhưng test query lại qua một read replica có replication lag có thể chưa thấy. Chọn đúng **authoritative source** và consistency model; không gắn nhãn bug khi việc eventual visibility là một phần contract.

### 6.4. Query theo ID test sở hữu, không đếm toàn bảng

Dễ gây flaky:

```sql
SELECT COUNT(*) FROM enrollments;
```

Nếu tests khác đang chạy, count thay đổi. Tốt hơn:

```sql
SELECT COUNT(*) FROM enrollments
WHERE request_id = ?;

SELECT id, course_id, learner_sub, status
FROM enrollments
WHERE request_id = ?;
```

`requestId` synthetic và duy nhất theo test. Nếu application multi-tenant, filter cả `tenant_id` khi đó là business boundary. Không suy từ row count **toàn bảng** về request của mình.

## 7. Thiết kế ví dụ persistence contract chạy được trong integration test

Phần này minh họa Java 17+, Spring Boot 3.1+, Spring MVC, Spring JDBC, PostgreSQL Testcontainers và migration thật. Giả định ứng dụng có `@SpringBootApplication`, Spring-managed transaction manager và các dependencies cần thiết. Không dùng migration SQL nằm trong JUnit method để thay migration sản phẩm.

### 7.1. Migration: business state và outbox

```sql
CREATE TABLE enrollments (
    id           UUID PRIMARY KEY,
    request_id   UUID NOT NULL UNIQUE,
    course_id    UUID NOT NULL,
    learner_sub  VARCHAR(160) NOT NULL,
    status       VARCHAR(20) NOT NULL
                 CHECK (status IN ('ACTIVE','CANCELLED')),
    created_at   TIMESTAMPTZ NOT NULL
                 DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX ix_enrollments_course
    ON enrollments(course_id);

CREATE TABLE outbox_events (
    event_id     UUID PRIMARY KEY,
    enrollment_id UUID NOT NULL REFERENCES enrollments(id),
    event_type   VARCHAR(120) NOT NULL,
    payload      JSONB NOT NULL,
    created_at   TIMESTAMPTZ NOT NULL
                 DEFAULT CURRENT_TIMESTAMP,
    published_at TIMESTAMPTZ
);

CREATE INDEX ix_outbox_pending
    ON outbox_events(created_at)
    WHERE published_at IS NULL;
```

Hợp đồng của ví dụ: khi tạo enrollment, business row và outbox `EnrollmentCreated` phải commit **cùng transaction**. Kafka relay có thể chạy sau đó; outbox chưa publish không tự động là failure của transaction tạo enrollment.

### 7.2. DTO và service có transaction thật

```java
import java.net.URI;
import java.util.Map;
import java.util.UUID;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

record CreateEnrollmentRequest(UUID courseId, String learnerSub) {}

record EnrollmentResponse(
    UUID enrollmentId, UUID courseId, String status) {}

@Service
class EnrollmentCommandService {

    private final JdbcTemplate jdbc;
    private final ObjectMapper mapper;

    EnrollmentCommandService(
            JdbcTemplate jdbc, ObjectMapper mapper) {
        this.jdbc = jdbc;
        this.mapper = mapper;
    }

    @Transactional(
        rollbackFor = JsonProcessingException.class)
    public EnrollmentResponse create(
            UUID requestId, CreateEnrollmentRequest command)
            throws JsonProcessingException {

        UUID enrollmentId = UUID.randomUUID();
        UUID eventId = UUID.randomUUID();

        jdbc.update("""
            INSERT INTO enrollments(
                id, request_id, course_id, learner_sub, status)
            VALUES (?, ?, ?, ?, 'ACTIVE')
            """,
            enrollmentId,
            requestId,
            command.courseId(),
            command.learnerSub());

        String json = mapper.writeValueAsString(
            Map.of(
                "eventId", eventId.toString(),
                "enrollmentId", enrollmentId.toString(),
                "courseId", command.courseId().toString(),
                "eventType", "EnrollmentCreated"));

        jdbc.update("""
            INSERT INTO outbox_events(
                event_id, enrollment_id, event_type, payload)
            VALUES (?, ?, 'EnrollmentCreated', ?::jsonb)
            """, eventId, enrollmentId, json);

        return new EnrollmentResponse(
            enrollmentId, command.courseId(), "ACTIVE");
    }
}
```

`@Transactional(rollbackFor = JsonProcessingException.class)` bảo đảm checked exception khi serialize JSON cũng rollback; unchecked database exception mặc định gây rollback theo transaction policy thông thường. Nếu bỏ annotation, business row có thể commit trước khi outbox insert gặp lỗi; test tại DB boundary phải phát hiện.

**Giới hạn:** Demo chưa hiện thực idempotent replay theo `requestId`; unique constraint ngăn duplicate row nhưng **không tự trả lại kết quả cũ** cho retry cùng key. Khi test retry, phải bổ sung idempotency command/result table và conflict policy tương ứng.

### 7.3. Query service và GET API

```java
import java.util.UUID;
import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.web.server.ResponseStatusException;

@Service
class EnrollmentQueryService {
    private final JdbcTemplate jdbc;

    EnrollmentQueryService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    EnrollmentResponse find(UUID id) {
        EnrollmentResponse result = jdbc.query("""
            SELECT id, course_id, status
            FROM enrollments
            WHERE id = ?
            """,
            rs -> rs.next()
                ? new EnrollmentResponse(
                    rs.getObject("id", UUID.class),
                    rs.getObject("course_id", UUID.class),
                    rs.getString("status"))
                : null,
            id);

        if (result == null) {
            throw new ResponseStatusException(
                HttpStatus.NOT_FOUND, "Enrollment not found");
        }
        return result;
    }
}
```

Một GET trả state bằng read path khác với command tạo; test có thể dùng nó làm observation **public API**. Ví dụ đơn giản đọc cùng primary PostgreSQL. Nếu production GET dùng read replica/cache/eventual projection, contract cần nêu consistency delay và test dùng polling thay vì đòi đọc được ngay tức thì.

### 7.4. REST controller công khai

```java
import java.net.URI;
import java.util.UUID;

import org.springframework.http.*;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/enrollments")
class EnrollmentController {

    private final EnrollmentCommandService commands;
    private final EnrollmentQueryService queries;

    EnrollmentController(
            EnrollmentCommandService commands,
            EnrollmentQueryService queries) {
        this.commands = commands;
        this.queries = queries;
    }

    @PostMapping(
        consumes = MediaType.APPLICATION_JSON_VALUE,
        produces = MediaType.APPLICATION_JSON_VALUE)
    ResponseEntity<EnrollmentResponse> create(
            @RequestHeader("Idempotency-Key")
                UUID requestId,
            @RequestBody CreateEnrollmentRequest input)
            throws Exception {

        EnrollmentResponse result =
            commands.create(requestId, input);

        URI location = URI.create(
            "/enrollments/" + result.enrollmentId());

        return ResponseEntity.created(location).body(result);
    }

    @GetMapping(
        path = "/{id}",
        produces = MediaType.APPLICATION_JSON_VALUE)
    EnrollmentResponse read(@PathVariable UUID id) {
        return queries.find(id);
    }
}
```

Controller return sau khi `commands.create` gọi qua Spring proxy hoàn tất; theo thiết kế minh họa, transaction commit trước khi response được tạo. Nếu làm asynchronous processing thì phải thay contract thành 202/job status thay vì giả định commit synchronous.

**Bảo mật:** Ví dụ không đưa vào Spring Security/Bean Validation để tập trung vào assertions. Ở sản phẩm thật, `learnerSub` nên lấy từ authenticated principal/đối chiếu tenant ownership, không tin thân request tùy ý. Test security cần kiểm không tạo dữ liệu khi 401/403.

## 8. JUnit: kiểm HTTP contract, GET và durable DB outbox

### 8.1. Thiết lập Testcontainers và Spring TestContext

Giả định Maven/Gradle đã có Spring Boot Web/JDBC, PostgreSQL driver, Flyway hoặc Liquibase, Spring Boot Test, Testcontainers PostgreSQL và JUnit Jupiter. Với version Flyway mới cần adapter PostgreSQL riêng theo BOM.

```java
import java.net.URI;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.CopyOnWriteArrayList;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;

import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.boot.test.web.client.TestRestTemplate;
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
@DirtiesContext(
    classMode = DirtiesContext.ClassMode.AFTER_CLASS)
class EnrollmentPublicEvidenceIT {

    @Container
    @ServiceConnection
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @Autowired TestRestTemplate http;
    @Autowired JdbcTemplate jdbc;
    @Autowired ObjectMapper mapper;

    // Test sở hữu các keys này. Không cleanup cả bảng.
    private final List<UUID> ownedRequestIds =
        new CopyOnWriteArrayList<>();

    @AfterEach
    void cleanupOwnedData() {
        for (UUID key : ownedRequestIds) {
            jdbc.update("""
                DELETE FROM outbox_events
                WHERE enrollment_id IN (
                    SELECT id FROM enrollments
                    WHERE request_id = ?
                )
                """, key);

            jdbc.update("""
                DELETE FROM enrollments
                WHERE request_id = ?
                """, key);
        }
    }

    @Test
    void postCreatesResourceAndPublicReadMatchesCommittedDb()
            throws Exception {

        UUID requestId = UUID.randomUUID();
        UUID courseId = UUID.randomUUID();
        ownedRequestIds.add(requestId);

        HttpHeaders headers = new HttpHeaders();
        headers.setContentType(MediaType.APPLICATION_JSON);
        headers.set("Idempotency-Key", requestId.toString());

        ResponseEntity<String> created = http.exchange(
            "/enrollments",
            HttpMethod.POST,
            new HttpEntity<>(
                Map.of(
                    "courseId", courseId.toString(),
                    "learnerSub", "learner-it"),
                headers),
            String.class);

        // Ranh giới HTTP:
        assertThat(created.getStatusCode())
            .isEqualTo(HttpStatus.CREATED);

        assertThat(created.getHeaders().getContentType())
            .isNotNull()
            .isCompatibleWith(MediaType.APPLICATION_JSON);

        URI location = created.getHeaders().getLocation();
        assertThat(location).isNotNull();

        JsonNode json = mapper.readTree(created.getBody());
        UUID enrollmentId = UUID.fromString(
            json.path("enrollmentId").asText());

        assertThat(json.path("courseId").asText())
            .isEqualTo(courseId.toString());
        assertThat(json.path("status").asText())
            .isEqualTo("ACTIVE");

        assertThat(location.getPath())
            .isEqualTo("/enrollments/" + enrollmentId);

        // Ranh giới HTTP đọc lại:
        ResponseEntity<String> read = http.getForEntity(
            location.toString(), String.class);

        assertThat(read.getStatusCode())
            .isEqualTo(HttpStatus.OK);

        JsonNode readJson = mapper.readTree(read.getBody());
        assertThat(readJson.path("enrollmentId").asText())
            .isEqualTo(enrollmentId.toString());
        assertThat(readJson.path("status").asText())
            .isEqualTo("ACTIVE");

        // Ranh giới DB sau commit:
        Map<String, Object> db = jdbc.queryForMap("""
            SELECT id, course_id, learner_sub, status
            FROM enrollments
            WHERE request_id = ?
            """, requestId);

        assertThat(db.get("id")).isEqualTo(enrollmentId);
        assertThat(db.get("course_id")).isEqualTo(courseId);
        assertThat(db.get("learner_sub"))
            .isEqualTo("learner-it");
        assertThat(db.get("status")).isEqualTo("ACTIVE");

        // Business row và durable outbox intent cùng commit.
        Integer outboxCount = jdbc.queryForObject("""
            SELECT COUNT(*) FROM outbox_events
            WHERE enrollment_id = ?
              AND event_type = 'EnrollmentCreated'
            """, Integer.class, enrollmentId);

        assertThat(outboxCount).isEqualTo(1);
    }

    @Test
    void missingIdempotencyHeaderIsRejectedBeforeWriting()
            throws Exception {

        UUID courseId = UUID.randomUUID();

        ResponseEntity<String> result = http.postForEntity(
            "/enrollments",
            Map.of(
                "courseId", courseId.toString(),
                "learnerSub", "learner-it"),
            String.class);

        // Spring MVC required @RequestHeader không được cấp.
        assertThat(result.getStatusCode())
            .isEqualTo(HttpStatus.BAD_REQUEST);

        // Scope xác minh tiêu cực: không tạo dữ liệu của
        // fixture synthetic user/course này.
        Integer count = jdbc.queryForObject("""
            SELECT COUNT(*) FROM enrollments
            WHERE course_id = ? AND learner_sub = ?
            """, Integer.class, courseId, "learner-it");

        assertThat(count).isZero();
    }
}
```

Đây là code minh họa end-to-end **trong phạm vi một application + PostgreSQL**. Cần đảm bảo migrations/beans ở mục 7 đã được đưa vào project. Mọi fixtures dùng UUID course/request IDs riêng; test `missing header` query theo course ID ngẫu nhiên nên không xóa lẫn data tests khác.

### 8.2. Điều test đã chứng minh

- HTTP server thật được chạy ở random port, `TestRestTemplate` gửi request qua network stack.
- Status, Content-Type, Location và body semantic fields đúng contract.
- GET theo Location quan sát resource vừa tạo.
- PostgreSQL được Testcontainers cung cấp, migration/transaction thật tạo row.
- Trạng thái DB sau khi POST hoàn tất trùng business oracle.
- Có một outbox record durable cho enrollment.
- Thiếu header bắt buộc bị từ chối và không tạo enrollment tương ứng.

### 8.3. Điều test **chưa** chứng minh

- Kafka broker đã nhận `EnrollmentCreated` (outbox chưa phải Kafka delivery).
- Consumer `LearningProgress` đã cập nhật read model.
- API bảo vệ authentication/authorization (demo không cấu hình security).
- Duplicate requestId trả lại kết quả cũ; demo chỉ có uniqueness, chưa có replay logic.
- Hai concurrent requests tranh seat cuối không oversell.
- Hiệu năng p95/p99 hoặc throughput production.
- External provider đã nhận request nếu có adapter riêng.

Kết luận nên mô tả chính xác những boundary đã được quan sát, không dùng một chữ `PASS` để suy cả workflow.

## 9. Assertion mạnh nhưng không giòn

### 9.1. Đừng so raw JSON nếu order/format không thuộc contract

Dễ giòn:

```java
assertThat(created.getBody()).isEqualTo(
    "{\"enrollmentId\":\"...\",\"courseId\":\"...\",\"status\":\"ACTIVE\"}");
```

Tốt hơn:

```java
JsonNode body = mapper.readTree(created.getBody());

assertThat(body.path("status").asText())
    .isEqualTo("ACTIVE");
assertThat(body.path("courseId").asText())
    .isEqualTo(courseId.toString());
UUID enrollmentId =
    UUID.fromString(body.path("enrollmentId").asText());
```

Nếu contract cố định thứ tự trong một array, **vẫn phải** kiểm thứ tự. Nếu array là set unordered, nên so tập elements/IDs, không dựa vào database row order không có `ORDER BY`.

### 9.2. Generated IDs và timestamps

- ID ngẫu nhiên: kiểm cú pháp UUID, uniqueness, nhất quán giữa Location/body/GET/DB; không assert exact random value.
- Timestamp: kiểm RFC 3339/ISO-8601 parseability, timezone, thứ tự `createdAt <= updatedAt` nếu domain hợp lệ; cho clock skew nếu nhiều nodes.
- Money: dùng `BigDecimal`/minor units và business rounding rule; không so decimal bằng `double` với precision tùy ý.
- Nullable fields: phân biệt missing field, explicit null và empty string khi contract có ý nghĩa.
- Pagination: kiểm metadata `total/count/next` và item IDs, ordering theo sort key do API công bố.
- Media type: `isCompatibleWith(application/json)` khi charset parameters không quan trọng; `application/problem+json` cho Problem Details nếu contract yêu cầu.

### 9.3. Lỗi nên assert mã ổn định, không match stacktrace

Với validation/domain error:

```json
{
  "type": "https://example.test/problems/course-full",
  "title": "Conflict",
  "status": 409,
  "code": "COURSE_FULL",
  "detail": "Course has no seats"
}
```

Khi ứng dụng thực sự công bố cấu trúc đó, test nên assert `status=409`, `code=COURSE_FULL` và context an toàn. Không assert stacktrace, class name internal hoặc message DB lỗi riêng. Đừng invent error code trong test khi API chưa có contract; bài này là ví dụ cần thống nhất với owner.

## 10. Assertion cho lỗi: thành công âm cũng là bằng chứng

### 10.1. Nếu HTTP 400, phải kiểm không có write?

Tùy scope:

- Test thuần HTTP validation có thể chỉ cần `400` và Problem Details.
- Integration test nhắm **“invalid request không tạo side effect”** phải query dữ liệu theo synthetic key và xác nhận không có row/outbox sau khi request/transaction kết thúc.
- Test security cần kiểm 401/403 **và** tài nguyên của user khác không bị sửa/trả lộ.
- Test failure transaction cần xác nhận rollback, không chỉ `assertThatThrownBy`.

Không suy “response 400” tự động có nghĩa mọi dependency chưa bị gọi; một implementation sai có thể ghi trước rồi mới validate.

### 10.2. Kiểm sự vắng mặt có giới hạn thời gian

Một assertion DB sau synchronous transaction rollback:

```java
assertThat(countEnrollments(requestId)).isZero();
assertThat(countOutboxEvents(requestId)).isZero();
```

là bằng chứng hợp lý nếu worker đã kết thúc và mọi writes mong đợi nằm trong transaction đó.

Nhưng “không có Kafka record sau 200ms” không phải bằng chứng record **sẽ không xuất hiện** khi relay async còn chạy. Phải kiểm durable source (ví dụ không có outbox event), chặn/hoàn tất worker lifecycle, hoặc giới hạn kết luận vào một bounded observation window được ghi rõ.

### 10.3. Retry và idempotency

Với client timeout sau POST, **không suy chắc DB chưa commit**. Bài test nên:

1. Dùng `requestId` ổn định qua các attempts.
2. Tiêm lỗi tại đúng ranh giới (ví dụ response lost sau DB commit).
3. Retry **cùng key** hoặc query status theo contract.
4. Assert chỉ một logical row/event và response/result nhất quán.
5. Nếu provider ngoài DB tham gia, tra cứu state/ledger bên provider thay vì chỉ DB nội bộ.
6. Phân biệt lỗi chắc rollback với kết quả `UNKNOWN` cần reconciliation.

Unique constraint có thể chặn duplicate row nhưng chưa đủ để API replay result; test muốn chứng minh idempotent client experience phải assert cả HTTP behavior và committed effect.

## 11. Một bảng lựa chọn assertion theo failure window

| Failure window | Quan sát đúng | Assertion mạnh | Assertion dễ sai |
| --- | --- | --- | --- |
| Sai JSON đầu vào, trước service | HTTP boundary | 400 + problem schema, DB không đổi nếu scope có yêu cầu | Chỉ ném exception ở mocked controller |
| DB exception trước COMMIT | DB transaction | Business+outbox rollback qua query độc lập | `service` ném exception là đủ |
| DB COMMIT xong, response mất | DB + idempotency | Query lại bằng requestId; không duplicate | Timeout nghĩa là chưa commit |
| DB business commit, Kafka chưa gửi | Outbox | Durable pending event | Không thấy consumer thì nói job FAILED |
| Broker ack nhưng relay chưa mark | Kafka + outbox | Event có thể lặp cùng eventId, consumer dedup | Producer method gọi đúng một lần |
| Consumer commit DB, offset chưa ack | Consumer DB + Kafka | Inbox một row, effect một lần sau redelivery | Offset commit là business transaction |
| External provider 503 trước effect | WireMock/stateful fake | Số attempts/key, provider state theo contract | HTTP 503 chắc không reserve |
| Provider đã effect, response timeout | Provider ledger | Lookup bằng same key, UNKNOWN/reconcile | Retry với key mới |
| Concurrency tranh seat cuối | HTTP + DB | {201,409}, remaining=0, một reservation | Cả hai status 2xx nên thành công |
| Async job chạy lâu | Status API/run table | RUNNING→terminal theo deadline, durable effect | Log `started` là finished |
## 12. Chọn Kafka event làm kết quả công khai khi scope là messaging

### 12.1. Kafka public boundary là record/contract của consumer

Nếu producer hứa phát event `EnrollmentCreated` tới topic `enrollment.events.v1`, consumer quan sát các thành phần:

- **Topic:** tên/phiên bản theo hợp đồng, không chỉ internal constant trong producer.
- **Key:** `enrollmentId`/`courseId` theo partitioning và ordering policy.
- **Value:** schema, event type, `eventId`, business IDs và semantic fields.
- **Headers:** content type, schema ID/version, correlation/trace context khi có contract.
- **Delivery condition:** sau business commit và outbox relay, trong bounded eventual window.
- **Duplication/ordering:** Kafka at-least-once và retry có thể giao trùng; không assert “exactly one physical record” nếu contract chỉ hứa logical idempotency.
- **Security:** không phát access token, password, PII ngoài data classification cho phép.

Không lấy việc gọi `kafkaTemplate.send` trong mock làm bằng chứng rằng broker nhận bytes. Với scope producer integration, **test consumer đọc record thật từ Kafka Testcontainers** là oracle ở public messaging boundary.

### 12.2. Phân biệt outbox row, Kafka ack và consumer effect

```mermaid
flowchart LR
    T["HTTP POST"] --> DB["PostgreSQL TX:<br/>enrollment + outbox"]
    DB -->|commit| O["outbox pending E"]
    O --> R["relay publish E"]
    R --> K["Kafka record E"]
    K --> C["consumer handle E"]
    C --> P["projection DB committed"]
    O -.-> A["evidence: SQL row"]
    K -.-> B["evidence: test Kafka consumer"]
    P -.-> D["evidence: query/API"]
```

Đọc một outbox row chỉ chứng minh durable **ý định gửi** event. Đọc Kafka record chứng minh broker đã có record. Đọc consumer projection/inbox sau commit chứng minh downstream **đã áp dụng nghiệp vụ**. Chọn cấp bằng chứng phù hợp với mục tiêu đã tuyên bố.

### 12.3. Đọc Kafka record thật trong integration test

Đoạn minh họa sau nằm trong test có Kafka container được quản lý sẵn, producer/relay thật và topic test riêng đã tạo. Trước khi chạy, cần cung cấp `bootstrapServers`, `topic`, `requestId`, `triggerEnrollment` và `ObjectMapper mapper`:

```java
Properties props = new Properties();
props.put(
    ConsumerConfig.BOOTSTRAP_SERVERS_CONFIG,
    bootstrapServers);
props.put(
    ConsumerConfig.GROUP_ID_CONFIG,
    "enroll-evidence-it-" + UUID.randomUUID());
props.put(
    ConsumerConfig.AUTO_OFFSET_RESET_CONFIG, "earliest");
props.put(
    ConsumerConfig.ENABLE_AUTO_COMMIT_CONFIG, "false");
props.put(
    ConsumerConfig.KEY_DESERIALIZER_CLASS_CONFIG,
    StringDeserializer.class);
props.put(
    ConsumerConfig.VALUE_DESERIALIZER_CLASS_CONFIG,
    StringDeserializer.class);

try (KafkaConsumer<String, String> consumer =
        new KafkaConsumer<>(props)) {

    consumer.subscribe(List.of(topic));

    // Trigger application / outbox relay thật.
    UUID enrollmentId = triggerEnrollment(requestId);

    long deadline =
        System.nanoTime() + Duration.ofSeconds(15).toNanos();

    JsonNode matchingEvent = null;

    while (System.nanoTime() < deadline
            && matchingEvent == null) {
        var records = consumer.poll(Duration.ofMillis(200));

        for (ConsumerRecord<String, String> record : records) {
            JsonNode event = mapper.readTree(record.value());
            if (enrollmentId.toString().equals(
                    event.path("enrollmentId").asText())) {

                assertThat(record.key())
                    .isEqualTo(enrollmentId.toString());
                assertThat(event.path("eventType").asText())
                    .isEqualTo("EnrollmentCreated");
                assertThat(event.path("eventId").asText())
                    .isNotBlank();

                matchingEvent = event;
                break;
            }
        }
    }

    assertThat(matchingEvent)
        .as("Kafka event for enrollment %s", enrollmentId)
        .isNotNull();
}
```

Đây là **mảnh code test**, không phải class độc lập; cần imports Kafka Consumer API, Duration, JsonNode, JUnit/AssertJ và helper trigger thích hợp. Nếu `mapper.readTree` throw checked exception, method test khai báo `throws Exception`. Trong môi trường thật, tạo topic/consumer group có namespace; `auto.offset.reset=earliest` với topic dùng chung có thể đọc rất nhiều event cũ nên cần filter theo stable IDs và tốt hơn là topic cô lập. Dùng callback/consumer assignment readiness nếu cần test missed-event edge cases.

### 12.4. Bằng chứng consumer xử lý event

Nếu consumer ghi:

```sql
CREATE TABLE processed_events (
    consumer_name VARCHAR(120) NOT NULL,
    event_id UUID NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL
                 DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (consumer_name, event_id)
);
```

thì test consumer integration nên assert **cả processed marker và business effect** trong DB/projection. Marker một mình chưa chắc business outcome đúng nếu transaction boundaries sai hoặc projection viết sai.

Với redelivery, contract thường là **một logical business effect**, không phải “chỉ một Kafka record vật lý”. Nếu relay publish E hai lần sau ack ambiguity, consumer inbox unique key phải giữ kết quả business không đổi ở lần replay.

### 12.5. Không test message payload bằng cách copy y nguyên producer DTO

Nếu producer DTO sai field mapping (ví dụ `courseId` bị gán nhầm `enrollmentId`) và test dùng cùng DTO/mapper để xây expected, test có thể pass sai. Tạo oracle từ **fixture/request ban đầu**: expected `courseId`, `eventType`, `requestId` và event schema contract, không chỉ so hai bản serialize của cùng object.

## 13. Outbound HTTP: bằng chứng do dependency quan sát

### 13.1. Vì sao dùng WireMock?

Khi application gọi provider bên ngoài, integration test thường không được dùng provider production. WireMock có thể làm **controlled HTTP dependency boundary**:

```text
Spring service/RestClient thật
    -> HTTP request thật
    -> WireMock dynamic port
       -> stub response
       -> request journal
```

Test có thể assert:

- Đúng method, path, query parameters và body semantic fields.
- Đúng `Content-Type`, idempotency key, auth token **test** và correlation headers theo contract.
- Số HTTP attempts thực nhận ở provider fake.
- Retry giữ nguyên logical business key.
- Không gửi request khi validation/authorization chặn từ trước.
- Một response 503/timeout được phân loại và xử lý đúng.

Khác `Mockito.verify(client).call()`: WireMock quan sát **sau HTTP client serialization**, qua socket tới server fake. Nó vẫn **không chứng minh provider thật** đã commit nghiệp vụ, trừ khi fake/sandbox model state đó và contract được verified.

### 13.2. Mẫu assertions theo HTTP provider contract

Giả sử một method gửi request giữ suất học tới `POST /v1/holds`:

```java
provider.stubFor(post(urlEqualTo("/v1/holds"))
    .willReturn(
        aResponse().withStatus(201)
        .withHeader("Content-Type", "application/json")
        .withBody("""
            {"holdId":"HOLD-IT-1","state":"HELD"}
            """)));

UUID key = UUID.randomUUID();
String correlationId = "it-" + UUID.randomUUID();

// Gọi service/client thật được trỏ vào provider.baseUrl().
HoldResponse result = inventoryService.hold(
    key, correlationId,
    new HoldRequest(courseId.toString(), 1));

assertThat(result.holdId()).isEqualTo("HOLD-IT-1");

provider.verify(1, postRequestedFor(
        urlEqualTo("/v1/holds"))
    .withHeader(
        "Idempotency-Key",
        equalTo(key.toString()))
    .withHeader(
        "X-Correlation-Id",
        equalTo(correlationId))
    .withRequestBody(
        matchingJsonPath("$.courseId",
            equalTo(courseId.toString())))
    .withRequestBody(
        matchingJsonPath("$.quantity",
            equalTo("1"))));
```

Đây là đoạn method body minh họa, giả định `WireMockServer provider` đã start ở dynamic port, Spring client URL được inject bằng `@DynamicPropertySource`, classes DTO/client phù hợp và static imports từ WireMock/AssertJ. Cần `provider.resetAll()` giữa tests để stubs/scenarios/request journal không rò qua cases.

### 13.3. Số lần gọi là contract khi nào?

Đếm request attempts ở WireMock hữu ích khi mục tiêu là **retry/idempotency/bounded calls**. Tuy nhiên đừng khăng khăng “chính xác một outbound call” cho một API chỉ công bố eventual reservation nếu retry nội bộ là một implementation detail và không gây thêm effect. Tách:

- **Transport attempts:** WireMock journal đếm số POST.
- **Logical effect:** fake ledger/provider sandbox xác nhận một hold cho key.
- **Business outcome:** enrollment/seat state đúng.

Nếu retry 503 lần đầu rồi thành công lần hai là chính sách cần kiểm, assert **2 HTTP attempts**. Nếu mục tiêu chỉ là one logical hold, assert business effect và idempotency; attempts có thể thay đổi qua refactor hợp lệ.

### 13.4. Provider commit rồi response mất

Một WireMock stub `withFixedDelay` cho thấy request đã đến server fake, nhưng không tự chứng minh **remote business effect đã commit**. Muốn test timeout-after-commit, dùng fake provider có ledger:

```text
POST K
  -> fake ledger: INSERT hold(K) and COMMIT
  -> fake delays/drops HTTP response
  -> application sees read timeout (UNKNOWN)
  -> GET hold by K returns existing reservation
```

Oracle của test phải kiểm:

1. Ledger lưu đúng một hold.
2. Application không tự tạo idempotency key mới khi retry cùng intent.
3. Reconciliation tìm được hold cũ.
4. Internal status/API response không tuyên bố “failed, no side effect” sai.
5. Không gộp remote ledger assertion với PostgreSQL local rollback như thể đó là cùng transaction.

## 14. Khi sự kiện bất đồng bộ: chọn quan sát cuối, không chờ ngủ cố định

### 14.1. Eventual consistency không có nghĩa assert ngay

Một API có thể trả `202 Accepted` và `Location: /jobs/{runId}`, sau đó worker xử lý PostgreSQL/Kafka và ghi terminal status.

```text
POST /reports -> 202 + jobId
   -> QUEUED
   -> RUNNING
   -> SUCCEEDED / FAILED / UNKNOWN
   -> GET /reports/{id} -> ready when contract says ready
```

Test nên kiểm trạng thái **từ API status đã công bố** hoặc durable run state khi đó là scope. Không assert chỉ có `Thread.sleep(1000)` rồi hy vọng job đủ nhanh trên CI.

### 14.2. Awaitility theo business key

```java
await()
    .atMost(Duration.ofSeconds(15))
    .pollInterval(Duration.ofMillis(200))
    .untilAsserted(() -> {
        Integer count = jdbc.queryForObject("""
            SELECT COUNT(*)
            FROM learning_progress
            WHERE enrollment_id = ?
              AND state = 'INITIALIZED'
            """, Integer.class, enrollmentId);

        assertThat(count).isEqualTo(1);
    });
```

Mảnh code giả định bảng/projection `learning_progress` thuộc test scope, dependency Awaitility và JdbcTemplate. Nó **đợi business effect**, không chỉ đợi queue rỗng. Nếu consumer sở hữu database riêng và test chỉ được phép dùng API, thay query bằng GET public endpoint hoặc connector/probe phù hợp.

### 14.3. GET status endpoint có thể tốt hơn query internal table

Nếu API đã công bố `GET /jobs/{id}`, test luồng client end-to-end nên poll endpoint:

```java
await()
    .atMost(Duration.ofSeconds(20))
    .pollInterval(Duration.ofMillis(250))
    .untilAsserted(() -> {
        ResponseEntity<JobStatusResponse> r =
            http.getForEntity(
                "/jobs/" + runId,
                JobStatusResponse.class);

        assertThat(r.getStatusCode())
            .isEqualTo(HttpStatus.OK);
        assertThat(r.getBody().status())
            .isEqualTo("SUCCEEDED");
    });
```

`JobStatusResponse` là DTO theo API contract. Nếu `FAILED` là terminal, chỉ poll đến `SUCCEEDED` có thể khiến test timeout mà mất nguyên nhân. Có thể viết predicate nhận terminal state, rồi assert status để báo lỗi sớm và rõ hơn; ví dụ đọc `errorCode` an toàn và last observed state, không log raw stacktrace.

### 14.4. Đừng nhầm test deadline với SLO

`await.atMost(20s)` có nghĩa **test sẽ không đợi vô hạn**. Một lần pass tại giây thứ 19 không chứng minh p95/p99 dưới 20 giây. Muốn đo latency distribution cần performance/load test riêng với đủ samples, workload, environment và consumer lag metrics.

### 14.5. Negative assertion trong hệ thống async

Giả sử muốn chứng minh “request invalid không phát Kafka event”.

Nếu lệnh invalid bị chặn trước transactional outbox, có thể assert **không có outbox row** theo requestId ngay sau transaction hoàn tất. Đó là bằng chứng mạnh cho nguồn phát sự kiện trong thiết kế đã biết.

Nếu chỉ poll Kafka 200ms mà không thấy event, bạn mới chứng minh **không quan sát thấy trong 200ms**, không chứng minh sẽ không bao giờ có. Nếu relay vẫn chạy async hoặc topic shared, muốn chứng minh chắc hơn phải:

- Định nghĩa policy của producer/relay.
- Điều khiển hoặc chờ lifecycle của công việc tạo event.
- Đọc durable source of truth/outbox theo ID.
- Dùng bounded observation window với giới hạn kết luận được nêu.
- Không tự suy “absence in the short window = impossible forever”.

## 15. Chuỗi nhân quả: correlate đúng một request với đúng một kết quả

### 15.1. Các loại ID không thay nhau

| ID | Công dụng | Không thay cho |
| --- | --- | --- |
| `requestId` | Theo dõi một logical command từ client | Kafka offset |
| `Idempotency-Key` | Nhận diện cùng business intent qua retries | Authentication token |
| `enrollmentId` | Business resource ID | HTTP attempt ID |
| `eventId` | Logical integration event qua outbox/Kafka | Partition/offset |
| `runId` | Một job execution | Business aggregate ID |
| `correlationId` | Liên kết logs/traces qua services | Idempotency guarantee |
| `traceId` | Distributed trace | Transaction commit evidence |
| Kafka topic/partition/offset | Vị trí physical record trong log | Business event identity |

Ví dụ:

```text
requestId=K
  -> enrollmentId=E
  -> outbox eventId=V
  -> Kafka record key=E
  -> consumer processed_events(eventId=V)
  -> projection enrollmentId=E
```

Test chọn IDs từ fixture hoặc response rồi mang qua các observations. Không để hai parallel tests cùng dùng `K`/`V`. Không suy từ "có một event cùng type" rằng event đó do request mình tạo.

### 15.2. Correlation không đủ thay business oracle

Một trace có đầy đủ spans POST/DB/Kafka nhưng payload có sai `courseId` vẫn là lỗi. Traces giúp truy nguyên, không thay assertion semantic. Ngược lại, DB state đúng nhưng thiếu correlation propagation có thể là bug observability nếu propagation là yêu cầu công bố.

### 15.3. Chứng minh bất biến với nhiều request cạnh tranh

Giả sử course chỉ còn một suất, hai request khác `Idempotency-Key` chạy đồng thời. Oracle:

```text
HTTP results unordered:
    {201 Created, 409 Conflict}

PostgreSQL after commit:
    remaining = 0
    count(enrollments for course) = 1

Outbox:
    count(EnrollmentCreated for winning ID) = 1
    count(EnrollmentCreated for loser ID) = 0

Downstream (if in scope):
    one logical progress initialization
```

Gate/latch giúp tạo concurrency tại boundary kiểm soát, nhưng không phải bằng chứng rằng hai SQL instructions cùng thực thi trong một nano-giây. Với mục tiêu invariant sau commit, bộ assertions trên mới là bằng chứng quan trọng.

## 16. Thử độ mạnh của oracle bằng những lỗi giả định

Trước khi viết test, hãy hỏi: **Nếu code bị lỗi cụ thể X, assertion có đỏ không?**

| Lỗi giả định | Assertion yếu có thể vẫn xanh | Assertion mạnh phải đỏ |
| --- | --- | --- |
| Controller trả 201 trước DB commit rồi rollback | Status = 201 | GET/DB row tồn tại sau request |
| Service quên ghi outbox | Enrollment có row | Outbox row theo enrollmentId count=1 |
| JSON body gán nhầm courseId | Body not null | courseId == input fixture |
| Header Location chỉ tới resource khác | Status 201 | Location path ID == body/GET/DB ID |
| Retry POST dùng key mới | Response thành công | WireMock attempts giữ same key + logical effect count=1 |
| Consumer áp dụng event hai lần | Có ít nhất một projection row | Business amount/count đúng, inbox unique |
| Test đọc row từ entity cache chưa commit | Entity status ACTIVE | Query authoritative sau commit |
| Job trả 202 nhưng không chạy | HTTP accepted | Poll job status/business effect |
| Validation ghi dữ liệu rồi báo 400 | Status 400 | No row/outbox for requestId |
| Kafka record sai schema | Một record được nhận | Parse/schema/version/semantic assertions |
| Kafka có record từ test khác | topic nonempty | eventId/enrollmentId match fixture |
| API trả array đảo thứ tự | Elements đều đúng | Assert ordering nếu contract hứa sort |
| HTTP timeout sau provider đã reserve | Exception là timeout | Reconcile provider ledger, không double effect |
| GET cross-tenant tiết lộ dữ liệu | GET trả 200 | 403/404 theo ownership policy |
| Hệ thống trả wrong currency | Total amount đúng | Currency code và minor units đúng |
| Ràng buộc unique bị bỏ | Một request vẫn thành công | Concurrent duplicate cases, row counts |

**Thực hành hữu ích:** chọn 2–3 lỗi giả định trong bảng, thay đổi nhỏ ở implementation trong một nhánh thử nghiệm hoặc dùng fault seam, quan sát test có fail với thông báo rõ không. Đây là tư duy *mutation testing* ở mức test design; không cần sửa production code để xây một bộ bài học.

### 16.1. Phủ đủ nhưng không assert tất cả chi tiết

Nếu một test cần hơn 30 assertion để so mọi field/column, thử tách theo mục tiêu:

- `EnrollmentHttpContractIT`: HTTP observable stable fields.
- `EnrollmentPersistenceIT`: transaction and migration.
- `OutboxAtomicityIT`: business/outbox same commit and rollback.
- `EnrollmentEventProducerIT`: Kafka payload/key/header.
- `ProgressConsumerIT`: inbox/projection.
- `EnrollmentEndToEndIT`: một flow xuyên boundary nếu thực sự cần.

Tách giúp failure báo **boundary bị lỗi**. Không bắt buộc mỗi test chỉ một assert; nhiều asserts cùng bảo vệ **một invariant** là hợp lý.

## 17. Các anti-pattern về bằng chứng trong integration test

### 17.1. Chỉ kiểm mock interactions

```java
verify(repository, times(1)).save(any());
verify(eventPublisher).publish(any());
```

Điều này chỉ chứng minh calls vào mocks/spies; không có bảo đảm SQL commit, Kafka ack hay public result. Hữu ích cho unit-level orchestration, không nên dùng làm kết luận persistence/messaging integration.

### 17.2. Dựa vào private implementation structure

```java
assertThat(ReflectionTestUtils.getField(
    service, "retryCount")).isEqualTo(2);
```

Nếu API contract là “retry transient 503 tối đa 2 attempts”, hãy quan sát **số HTTP attempts thực tới provider** bằng WireMock. Private field đổi tên/refactor không làm contract thay đổi.

### 17.3. So response với cùng giá trị code vừa tạo

```java
assertThat(savedEntity.getStatus())
    .isEqualTo(response.status());
```

Nếu cả hai cùng sai, test pass. Thay bằng expected business status độc lập và test fixture authoritative.

### 17.4. Không kiểm trạng thái sau commit

```java
service.create(command);
assertThat(entityManager.contains(entity)).isTrue();
```

`EntityManager.contains` cho biết entity managed, không chứng minh transaction đã commit. Với JPA, cần flush/clear khi muốn test SQL hydration, và **đọc bằng transaction độc lập sau commit** khi muốn kiểm durability.

### 17.5. Dùng sleep để đoán asynchronous result

```java
Thread.sleep(1000);
assertThat(projectionRepository.findById(id)).isPresent();
```

CI nhanh/chậm khác nhau; một giây vừa có thể thiếu vừa lãng phí. Dùng Awaitility, deadline hữu hạn, query theo correlation/business ID. Nếu có fail/terminal state thì phát hiện sớm thay vì poll vô hạn.

### 17.6. Đếm toàn hệ thống thay vì dữ liệu của test

```sql
SELECT COUNT(*) FROM outbox_events;
```

Trên Kafka/DB shared, số liệu bị ảnh hưởng bởi tests khác. Filter theo eventId, aggregateId/requestId, tenant namespace và topic/group test riêng.

### 17.7. Assertion âm vượt quá bằng chứng

Không thể từ `consumer.poll(100ms)` không thấy record mà kết luận "sẽ không bao giờ phát event". Cần durable source assertion, worker lifecycle, hoặc nêu giới hạn time window.

### 17.8. Phụ thuộc chi tiết log hoặc stacktrace

Một log `INFO Enrollment created` có thể được ghi trước commit; logging pipeline có thể buffer/sampling/drop. Logs giúp chẩn đoán nhưng không thay row/response/broker evidence. Error response public không nên chứa SQL constraint names, token hay raw stacktrace.

### 17.9. Bắt mọi exception rồi coi là đúng

```java
assertThatThrownBy(() -> callApi())
    .isInstanceOf(Exception.class);
```

Test này có thể pass vì missing Docker, connection refused, NullPointerException của harness, hoặc lỗi dependency khác — không phải failure window cần thử. Assert **exception category/status + state side effects + fault thực sự được chạm**.

### 17.10. Số lượng assertion không phải độ mạnh

Một test có nhiều `notNull` không mạnh bằng một test có ít asserts nhưng xác minh commit, semantic fields và idempotency. Đánh giá assertion theo khả năng **phân biệt kết quả đúng/sai**, không theo số lượng.

## 18. Test phải quan sát đúng lúc: synchrony, isolation, retry

### 18.1. Bảng thời điểm đọc

| Operation | Khi đọc | Điều có thể khẳng định |
| --- | --- | --- |
| Sync POST có transaction commit trước response | Sau khi nhận response | Read-after-write theo contract, DB committed nếu query authoritative |
| POST 202 enqueue | Ngay sau response | Request được nhận, chưa chứng minh job done |
| DB insert trong transaction chưa commit | Cùng connection | Thấy tentative write, không durability |
| DB query qua connection khác trước commit | Trước commit | Có thể không thấy row; không là lỗi |
| Outbox row sau business commit | Sau transaction | Durable intent phát event |
| Kafka record sau broker ack | Khi test consumer đọc | Broker delivery theo scope |
| Consumer DB projection | Sau consumer commit | Downstream business effect |
| GET qua replica/cache | Theo consistency contract | Có thể cần chờ hội tụ |
| Timeout sau remote POST | Ngay khi timeout | Outcome remote có thể UNKNOWN |
| Kafka offset commit | Sau listener process | Offset progress, không tự là business correctness |

### 18.2. Isolation level là một phần của kết luận

Trong PostgreSQL `READ COMMITTED`, mỗi SQL statement thường thấy snapshot dữ liệu committed tại lúc statement bắt đầu, với quy tắc riêng cho locking/update. Nếu JUnit test giữ transaction từ đầu và query trong snapshot cô lập khác (ví dụ repeatable read), nó có thể không thấy rows mới dù server đã commit. Chọn isolation/connection phù hợp, không tự blame application.

### 18.3. Một test về timeout không phải test về failed transaction

HTTP read timeout có thể xuất hiện **sau provider commit**. Test cần xác minh remote ledger/status bằng stable key, và application nên phân loại `UNKNOWN`/reconcile nếu outcome mơ hồ. Đừng assert “timeout ⇒ zero remote effects” trừ khi fault đặt chắc trước khi provider nhận.

### 18.4. Liveness không phải completion

Job `RUNNING` với heartbeat mới không chứng minh business transaction đã commit. Kafka consumer đang assigned partition không chứng minh event đã được apply. HTTP long-poll vẫn mở không chứng minh workflow completed. Khi cần completion, quan sát terminal state và durable effect đúng nguồn.

## 19. Bằng chứng CI có thể giải thích lại được

### 19.1. Một report tốt ghi rõ contract và source of truth

Ví dụ:

```text
test=EnrollmentPublicEvidenceIT.postCreatesResource
testRunId=it-<synthetic UUID>
scope=HTTP + PostgreSQL committed business/outbox
requestId=<synthetic UUID>
courseId=<synthetic UUID>
expectedHttp=201
observedHttp=201
locationPathMatchesBody=true
readAfterWriteStatus=ACTIVE
dbBusinessRows=1
dbOutboxRows=1
kafkaBrokerEvidence=NOT_IN_SCOPE
consumerProjectionEvidence=NOT_IN_SCOPE
result=PASS
```

Nếu test thất bại, đính kèm thông tin có ích cho root cause:

- Request metadata **đã redact**, method/path, không dump access token.
- Expected vs actual status, business fields và error code.
- `requestId`/`eventId` synthetic, correlation ID để tìm trace.
- DB SQLSTATE/error category, không log credentials/PII.
- Container readiness/migration info khi failure môi trường.
- WireMock request count và unmatched requests khi test HTTP client.
- Kafka topic/group/offset/event ID khi test messaging.
- Last observed async state và elapsed time khi Awaitility timeout.
- Cleanup/teardown errors nếu có.

### 19.2. Đừng biến evidence thành dữ liệu nhạy cảm

- Không lưu full raw JWT, Authorization header, cookies, refresh tokens.
- Không in learner email/phone/PII thật; dùng synthetic fixture IDs.
- Không đưa UUID requestId/userId vào **metric tags** gây high-cardinality; dùng low-cardinality `operation`, `outcome`, `errorCategory`.
- Logs/traces có thể chứa correlation IDs theo retention/access policy.
- Redact body/provider payload nếu có thông tin tài chính/y tế/riêng tư.
- Chỉ lưu artifacts được cần thiết để chẩn đoán, không copy database dump thật.

### 19.3. Khi test fail, bằng chứng phải nói lỗi ở ranh giới nào

Ví dụ:

```text
FAIL: HTTP status 201, Location valid
FAIL: GET /enrollments/{id} returns 404
DB: enrollment row exists
Diagnosis candidates:
    - GET reads stale replica/cache (consistency contract?)
    - GET route/query mapping wrong
    - missing tenant scoping
Do not conclude:
    - POST transaction rolled back
```

Hoặc:

```text
FAIL: POST 201, DB enrollment row exists
FAIL: outbox count=0
Diagnosis:
    - transaction not writing event intent
    - outbox statement conditional/excluded
Do not conclude:
    - Kafka broker down caused row absence
```

Việc so sánh nhiều observables **đúng scope** giúp định vị nguyên nhân thay vì một exception message mơ hồ.

## 20. Thiết kế bộ integration test không brittle trong CI

### 20.1. Fixture và resource ownership

- Mỗi test dùng `requestId`/`enrollmentId`/`courseId` synthetic và namespace riêng khi cần.
- Nếu liên quan security, tạo test principals/tenants theo setup được kiểm soát.
- Không dùng dữ liệu người dùng thật.
- Không `TRUNCATE CASCADE` shared DB hoặc xóa Kafka topic/group của test khác.
- Cleanup theo FK dependency: outbox trước enrollment, projection/child tables đúng thứ tự.
- Nếu có async consumer, đợi/quản lý worker lifecycle trước cleanup.
- Dùng migration thực thay vì giả định schema sẵn.
- Nếu sử dụng `@DirtiesContext`, hiểu chi phí startup, cache và Testcontainers lifecycle.

### 20.2. Testcontainers, dynamic config và Spring context

- PostgreSQL Testcontainers dùng `@ServiceConnection` hoặc `@DynamicPropertySource` để cung cấp JDBC URL thực.
- Kafka/Redis Testcontainers dùng bootstrap endpoints động, không hardcode `localhost:9092`/`6379`.
- WireMock server start trước khi Spring client tạo instance bằng dynamic property.
- Container readiness và migration phải xong trước khi assert; không ngủ cố định.
- Cached Spring TestContext không được giữ bean trỏ vào container đã stop từ class trước.
- Chỉ bật scheduler/outbox relay khi đó là dependency trong scope của bài test.
- Với JUnit parallel, tránh static failpoint/latch/RequestGate bị chia sẻ giữa tests không cô lập.

### 20.3. Polling và deadlines

- Poll theo authoritative ID, không quét toàn topic hay toàn table.
- Đặt deadline tổng và interval cân đối; không poll 0ms tạo tải lớn cho DB.
- Nếu terminal FAILED xuất hiện, fail sớm với error code an toàn.
- Không coi deadline là performance SLO.
- Khi test có barriers, luôn release trong `finally`.
- Khi dùng futures/executors, shutdown và đợi hoàn tất trước khi cleanup.
- Khi cần assert không có async effect, nêu rõ khoảng quan sát và kiểm durable source theo scope.

### 20.4. Phân biệt test failure với environment failure

Một assertion “không nhận event sau 15s” có thể do:

- Docker/Kafka container chưa ready.
- Consumer subscribe nhưng topic chưa được tạo/metadata chậm.
- Test group bắt đầu từ latest, bỏ qua event đã gửi.
- Producer chưa gửi vì relay scheduler bị disable.
- Kafka có event nhưng filter eventId sai.
- Application logic không tạo outbox.
- Consumer handler fail và DLT đang giữ event.
- Network/CI resource starvation.

Report cần thông tin để phân biệt; không tự kết luận “bug Kafka” từ một timeout duy nhất.

## 21. Bài tập thực hành: cùng một API, nhiều ranh giới bằng chứng

**Bối cảnh:** Enrollment API ghi enrollment, outbox `EnrollmentCreated`, relay phát Kafka, Progress Consumer tạo progress record. API hỗ trợ POST/GET, idempotency key và input validation.

### 21.1. Đề bài

Hãy thiết kế **một bộ test tích hợp phân tầng**, không chỉ một test khổng lồ, cho các yêu cầu:

1. POST hợp lệ tạo enrollment theo HTTP contract.
2. GET bằng `Location` trả state hợp lệ sau create sync.
3. Business row và outbox event commit nguyên tử.
4. Input sai bị từ chối và không tạo dữ liệu.
5. Retry cùng idempotency key không tạo logical enrollment thứ hai.
6. Event được Kafka broker nhận với key/payload/schema đúng.
7. Consumer redelivery cùng eventId không tạo progress effect hai lần.
8. Lỗi sau DB commit nhưng trước response không gây false rollback.
9. Khi downstream chậm, API và read model hội tụ trong deadline theo contract.
10. Không test nào phụ thuộc dữ liệu của test khác.

### 21.2. Ma trận bài tập

| Case | Scope | Observable | Oracle |
| --- | --- | --- | --- |
| A01 | HTTP | 201, Location, JSON body | UUID hợp lệ, courseId/status đúng fixture |
| A02 | HTTP read | GET theo Location | 200, cùng enrollment ID và status |
| A03 | PostgreSQL | Business row | Một row đã commit theo requestId |
| A04 | PostgreSQL outbox | Outbox row | Một logical event cùng enrollmentId |
| A05 | Validation | HTTP 400 và DB | Không tạo row/outbox |
| A06 | Security | 401/403 và resource | Không đọc/sửa enrollment user khác |
| A07 | Idempotent retry | Hai HTTP attempts, DB result | Một enrollment logical, replay đúng |
| A08 | Outbound provider | WireMock request journal | Đúng method/path/key/body, bounded retry |
| A09 | Kafka producer | Kafka record | eventId/key/type/schema/correlation đúng |
| A10 | Kafka consumer | Inbox + projection | Một logical progress effect sau redelivery |
| A11 | Async status | Status API / projection | Terminal success và business state hội tụ |
| A12 | DB rollback | Failpoint trước COMMIT | Không có enrollment/outbox |
| A13 | Timeout after remote effect | Provider fake ledger | UNKNOWN/reconciliation, no duplicate |
| A14 | Two concurrent enrollments | HTTP + DB | Capacity invariant, one winner |
| A15 | Message wrong schema | Consumer error/DLT | Không ghi false projection |
| A16 | CI parallel | Scoped IDs/topics/fixtures | Không đọc/xóa chéo test khác |

### 21.3. Hướng giải

**Bước 1 — Viết business oracle trước code.** Với valid POST và unique requestId, expected `status=ACTIVE`, course ID đúng input, một enrollment và một outbox event. Với invalid input, không có write nào được commit.

**Bước 2 — Chọn ranh giới tối thiểu.** HTTP contract test nên assert status/body/Location/GET; persistence test thêm DB; Kafka producer test đọc broker record; consumer test đọc inbox/projection. Chỉ tạo end-to-end test nếu mục tiêu thật sự cần toàn chuỗi.

**Bước 3 — Dùng fixtures theo identity.** Sinh UUID khác nhau, lưu `requestId` của từng test và query theo ID, không đếm toàn bảng/topic.

**Bước 4 — Định nghĩa temporal oracle.** Synchronous transaction thì query sau commit. Async workflow thì poll status/projection với deadline. Timeout-after-commit cần reconcile bằng key, không mặc định rollback.

**Bước 5 — Chọn assertions đủ chặt.** Exact status nếu contract quy định, parsed JSON semantic fields, key/header/payload của Kafka, count business effects, version/status. Tránh private field, raw JSON order và fixed timestamp millisecond.

**Bước 6 — Tiêm lỗi đúng boundary.** Throw trong transaction trước commit để kiểm rollback; mất HTTP response sau provider commit để kiểm ambiguous outcome; failpoint sau broker ack để kiểm outbox replay; đừng thay thế chúng bằng Mockito exception chung.

**Bước 7 — Tổ chức báo cáo.** Expected/actual, ranh giới, source of truth, request/event IDs synthetic, time window và những phần chưa kiểm.

### 21.4. Câu hỏi tự đánh giá

1. Vì sao `verify(repository.save)` không chứng minh database commit?
2. HTTP `201` có tự chứng minh Kafka consumer đã cập nhật projection chưa?
3. `202 Accepted` cần quan sát gì để kết luận job finished?
4. Khi nào DB query trực tiếp là oracle hợp lệ dù DB không phải API công khai cho client?
5. Tại sao một test API không cần luôn khởi chạy Kafka?
6. Vì sao chỉ so response với DB có thể cùng sai một giá trị?
7. Tại sao nên parse JSON thay vì so raw string?
8. Làm thế nào kiểm Location và body cùng chỉ tới một resource?
9. Vì sao timestamp của test thread không nên so bằng đúng timestamp server?
10. Một log `saved` có đủ bằng chứng transaction commit không?
11. Khi nào nên dùng `flush/clear` trong JPA và nó có thay commit không?
12. Điều gì khác giữa outbox row, Kafka record và consumer DB effect?
13. Kafka physical record count có nhất thiết bằng logical event effect count không?
14. Vì sao phải giữ eventId qua relay retry?
15. Thế nào là một oracle mạnh cho `totalMinor` của order?
16. HTTP 400 có tự chứng minh không có side effect không?
17. Tại sao “không thấy Kafka record trong 100ms” là assertion âm yếu?
18. Tại sao cần correlation ID và request ID khác nhau?
19. Nếu POST trả 201 nhưng GET trả 404, cần kiểm những nguyên nhân gì?
20. Vì sao metrics không nên gắn mỗi UUID requestId làm tag?
21. Khi nào WireMock tốt hơn Mockito đối với outbound HTTP?
22. WireMock 201 có chứng minh provider production đã giữ chỗ thật không?
23. Lỗi HTTP timeout sau POST có chứng minh remote transaction rollback không?
24. Làm sao hạn chế test không bị dữ liệu các tests parallel gây nhiễu?
25. `await.atMost(20s)` có phải tuyên bố p99 dưới 20 giây không?
26. Khi nào nên assert số attempts exact, khi nào chỉ assert một logical effect?
27. Vì sao test success cần thêm một số negative assertions?
28. Bằng chứng nào cần để kết luận consumer xử lý đúng một lần theo nghiệp vụ?
29. Một test có nhiều `notNull` có nhất thiết mạnh hơn một test 3 assertions semantic không?
30. Bạn sẽ viết “NOT_IN_SCOPE” cho những boundary nào nếu test chỉ chạy HTTP + PostgreSQL?

## 22. Checklist chọn kết quả có thể quan sát từ ranh giới công khai

### 22.1. Xác định hợp đồng

- [ ] Tôi biết **client/consumer nào** là người quan sát của tính năng đang test.
- [ ] Tôi đã nêu rõ HTTP/DB/Kafka/provider/status boundary thuộc scope.
- [ ] Tôi không nhầm Java `public` method với một public integration contract.
- [ ] Mỗi assertion truy về business rule hoặc published contract rõ ràng.
- [ ] Expected values được lấy từ fixture/spec, không chỉ copy actual output.
- [ ] Tôi phân biệt response accepted, durable DB commit, Kafka delivery và downstream processing.
- [ ] Những boundary không thử được ghi rõ `NOT_IN_SCOPE`.

### 22.2. HTTP và dữ liệu

- [ ] Status code cụ thể, media type, headers và body được kiểm theo API contract.
- [ ] Location path và resource ID trong body cùng trỏ một resource.
- [ ] Nếu contract yêu cầu, GET theo Location chứng minh read-after-write.
- [ ] JSON được parse semantic; không lệ thuộc object key order/whitespace.
- [ ] Dynamic IDs/timestamps được kiểm đúng tính chất, không hardcode bừa.
- [ ] Array ordering chỉ được assert khi contract hứa thứ tự.
- [ ] Error response dùng safe code/type, không assert raw SQL exception/stacktrace.
- [ ] Query DB sau transaction commit bằng authoritative connection/read path phù hợp.
- [ ] ORM first-level cache/flush không bị nhầm với durability.
- [ ] Fixture synthetic và count/query luôn lọc theo IDs/tenant của test.

### 22.3. Messaging, HTTP provider và async

- [ ] Outbox row không bị diễn giải như bằng chứng Kafka broker đã nhận.
- [ ] Kafka producer test quan sát record thật khi muốn kiểm broker boundary.
- [ ] Event type/key/header/payload/schema được đối chiếu với oracle fixture.
- [ ] Consumer test kiểm processed marker **và** business effect trong transaction đúng.
- [ ] Redelivery và idempotency được kiểm theo logical eventId, không chỉ offset.
- [ ] WireMock verify HTTP request journal/attempts khi client contract cần.
- [ ] Provider fake/sandbox có state nếu cần kiểm remote effect sau timeout.
- [ ] Không dùng mock method call để kết luận network request đã tới provider thật.
- [ ] Async state được đợi bằng polling có deadline và business ID.
- [ ] Test âm tránh kết luận “không bao giờ có” từ một khoảng chờ quá ngắn.

### 22.4. CI và diagnostics

- [ ] Testcontainers, Spring TestContext và migration được quản lý lifecycle đúng.
- [ ] Không dùng `@Transactional` ở JUnit test để giả rollback server transaction.
- [ ] Mọi waits/futures/barriers đều bounded; teardown release tài nguyên.
- [ ] Test parallel không chia sẻ request IDs, mutable failpoints, topics/group chung.
- [ ] Không `TRUNCATE` hoặc drop resource dùng chung giữa CI runners.
- [ ] Errors được phân loại ở ranh giới chính xác; không catch mọi exception rồi pass.
- [ ] Logs có correlation synthetic IDs, nhưng không lộ token, secret hoặc PII.
- [ ] UUID không được gắn vào metric labels gây high-cardinality.
- [ ] Report nêu expected/observed, authoritative source, time window và limitations.
- [ ] Khi test xanh, tôi chỉ công bố các kết luận mà assertions thực sự hỗ trợ.

## 23. Ghi nhớ

Một **integration test tốt** không nhằm đếm xem bao nhiêu method được gọi, mà chứng minh **kết quả nghiệp vụ có thể quan sát từ ranh giới đã công bố**. HTTP `201` và `Location` chứng minh hợp đồng HTTP; GET/read path hoặc row PostgreSQL sau commit chứng minh trạng thái tương ứng; outbox chứng minh durable intent; Kafka record chứng minh broker delivery; consumer projection/inbox chứng minh downstream effect khi scope yêu cầu. Hãy tạo **oracle độc lập từ yêu cầu và fixture**, assert semantic fields/bất biến thay vì chi tiết implementation, kiểm âm không có side effect đúng phạm vi, và dùng polling có deadline cho eventual consistency. Với JUnit, Spring TestContext, Testcontainers, WireMock và các IDs synthetic được cô lập, bộ bằng chứng sẽ vừa vững trước refactor hợp lệ vừa đủ sắc bén để phát hiện lỗi tích hợp thực sự trong CI.


