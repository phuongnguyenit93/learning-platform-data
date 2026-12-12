# Thiết kế tình huống nhiều request cùng truy cập một tài nguyên

> **Chương:** Đồng thời và tài nguyên  
> **Module:** `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` — học thiết kế kiểm thử tích hợp để xác minh tương tác thật giữa API, service, database, messaging và phụ thuộc bên ngoài. Bài học sử dụng JUnit, Spring TestContext, PostgreSQL Testcontainers, fixture, transaction và cô lập dữ liệu để bảo vệ những bất biến nghiệp vụ khi nhiều request đồng thời cạnh tranh một tài nguyên trong CI.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt concurrent requests, race condition, lost update, check-then-act, double booking, write skew, deadlock, starvation và pool exhaustion.
2. Thiết kế hai hoặc nhiều HTTP requests thật cùng tranh một tài nguyên, dùng `CountDownLatch`/barrier có deadline thay vì dựa vào `Thread.sleep`.
3. Định nghĩa oracle theo **bất biến nghiệp vụ**: không bán quá số lượng, không có hai owners của slot độc quyền, số dư không âm, một logical command chỉ có một effect.
4. Chọn giải pháp nhất quán ở PostgreSQL: **atomic conditional UPDATE**, unique/exclusion constraint, optimistic versioning, `SELECT FOR UPDATE`, transaction isolation và retry toàn transaction khi cần.
5. Phân biệt **hai ý định nghiệp vụ khác nhau** đang cạnh tranh với **hai bản gửi lại của cùng ý định** qua `Idempotency-Key`.
6. Viết integration test Spring Boot `RANDOM_PORT` + JUnit + PostgreSQL Testcontainers cho hai request tranh suất cuối, kiểm HTTP 201/409 và DB state sau commit.
7. Thiết kế controlled overlap ở hai mức: HTTP controller entry và đoạn giữa SELECT/UPDATE trong transaction; hiểu bằng chứng mỗi mức cung cấp.
8. Nhận diện ảnh hưởng của Hikari pool, server threads, executor, Redis lease, Kafka redelivery và scheduler khi concurrency vượt ra ngoài một Java method.
9. Giữ test ổn định trong CI bằng fixture UUID riêng, timeout, barrier cleanup, không dùng test-level transaction sai chỗ.
10. Ghi rõ phạm vi được xác minh: một instance, database boundary, multi-node, messaging hay provider ngoài hệ thống.

## 1. Tình huống: hai học viên tranh một suất cuối

Nền tảng học tập có lớp học trực tiếp chỉ còn **một suất**. Hai học viên A và B cùng gửi:

```text
POST /seats/{seatId}/reservations
Idempotency-Key: <distinct-UUID-per-request>

body A: {"learnerSub":"learner-A"}
body B: {"learnerSub":"learner-B"}

Database before:
  seat_inventory[seatId].remaining = 1
  seat_reservations for seatId = 0
```

**Bất biến nghiệp vụ:**

- A và B là **hai business intents khác nhau**, dùng hai request IDs khác nhau.
- Không thể có hơn một reservation được commit cho một suất.
- Một request nhận `201 Created`; request kia nhận `409 Conflict` theo API contract.
- Sau khi cả hai request hoàn tất, `remaining=0` và `COUNT(reservations)=1`.
- Không bao giờ để một trạng thái đã commit có `remaining < 0`.
- Nếu transaction thua cuộc rollback, không có reservation/outbox event cho người thua cuộc.
- Một lần retry **cùng requestId** sau khi response mất thuộc **bài toán idempotency khác**, không phải cứ bắt buộc một 201 và một 409.

Một bài test gọi hai requests tuần tự:

```java
reserve(seatId, learnerA); // 201
reserve(seatId, learnerB); // 409
```

chỉ kiểm kiểm tra hết suất theo thứ tự. Lỗi concurrency có thể xảy ra khi cả hai request đều đọc thấy một suất **trước khi một request commit cập nhật**.

### 1.1. Hành vi sai: check-then-act

```java
@Transactional
public void unsafeReserve(UUID seatId) {
    int remaining = jdbc.queryForObject(
        "SELECT remaining FROM seat_inventory WHERE seat_id=?",
        Integer.class, seatId);

    if (remaining > 0) {
        // Request khác có thể chen vào giữa read và write.
        jdbc.update("""
            UPDATE seat_inventory
            SET remaining = ?
            WHERE seat_id = ?
            """, remaining - 1, seatId);

        jdbc.update("INSERT INTO seat_reservations ...");
    }
}
```

Dưới `READ COMMITTED`, hai transactions có thể cùng đọc `remaining=1` rồi cố ghi `remaining=0` dựa vào giá trị cũ. PostgreSQL vẫn dùng row locks cho UPDATE; tuy vậy SQL `SET remaining = 0` được tính trước từ dữ liệu cũ có thể ghi cùng một giá trị sau khi phải chờ lock, và hai code paths vẫn tạo reservation.

```mermaid
sequenceDiagram
    participant A as Request A
    participant D as PostgreSQL
    participant B as Request B
    A->>D: SELECT remaining=1
    B->>D: SELECT remaining=1
    Note over A,B: Cả hai cùng cho rằng còn suất
    A->>D: UPDATE remaining=0
    A->>D: INSERT reservation A
    B->>D: UPDATE remaining=0
    B->>D: INSERT reservation B
    Note over D: Hai reservations có thể commit sai
```

Đây là **lost-update/check-then-act race**, không phải vì database “không có transaction”, mà vì thuật toán nghiệp vụ không ngăn hai decisions dựa vào cùng một trạng thái cũ.

### 1.2. Điều cần biết về một race test tốt

- Race không yêu cầu A luôn thắng hoặc B luôn thắng.
- Hai Java threads khởi chạy gần nhau **không chứng minh** SQL chạy đồng thời ở một mốc xác định.
- Test cần quan sát **cả kết quả HTTP và dữ liệu bền vững sau commit**, không chỉ một exception.
- Nếu có Kafka outbox, side effect gửi sự kiện phải đồng nhất với reservation đã commit.
- Chạy test 1000 lần để “hy vọng bắt race” có thể hỗ trợ stress testing, nhưng không thay **barrier/failpoint có kiểm soát**.

## 2. Ba lớp bằng chứng của kiểm thử đồng thời

| Ranh giới | Điều cần chứng minh | Bằng chứng đáng tin |
| --- | --- | --- |
| HTTP request | Ít nhất hai requests thực sự đi qua controller và overlap | Hai HTTP clients, barrier tại server, futures |
| DB transaction | Hai operations tranh **cùng row/invariant** | PostgreSQL thật, SQL row count, locks, version/constraint |
| Business result | Không oversell, không duplicate effect | HTTP 201/409, committed rows, invariants, outbox |

Một test Mockito gọi service hai lần có thể kiểm policy nhưng **không** tự chứng minh transaction, socket, connection pool và database concurrency. Một bài test hai JDBC transactions có thể kiểm database race nhưng chưa thử exception mapping, HTTP routing, auth, Spring TestContext hay server thread behavior.

### 2.1. Khả năng cạnh tranh phụ thuộc resource identity

| Tài nguyên | Hai requests cạnh tranh | Bất biến |
| --- | --- | --- |
| Seat quota | Cùng `seat_id`, còn 1 | Tối đa một reservation |
| Coupon một lần | Cùng `coupon_code` | Một redemption |
| Username | Cùng `(tenant_id,normalized_username)` | Unique trong tenant |
| Tài khoản tiền | Cùng `account_id` | Không âm ngoài overdraft policy |
| Doctor appointment | Hai intervals chồng lấn | Không double booking |
| Inventory | Cùng `(sku,warehouse_id)` | Không vượt stock |
| Job nền | Cùng `job_id` | Không hai workers commit cùng attempt |
| Kafka consumer effect | Cùng `eventId` | Một logical DB effect |
| Redis lease | Cùng lock key | Không stale worker ghi sau lease mới |

Nếu A và B dùng **hai seat IDs khác nhau**, một test “hai requests cùng lúc” không hề kiểm contention trên resource S. Ngược lại, nếu username unique theo tenant, hai tenants khác nhau có thể hợp lệ cùng tên; không ép uniqueness toàn hệ thống khi business không yêu cầu.

## 3. Giải pháp PostgreSQL: atomic conditional UPDATE

### 3.1. Một SQL statement thay check-then-act

Thay:

```sql
SELECT remaining FROM seat_inventory WHERE seat_id = ?;
UPDATE seat_inventory
SET remaining = :previous_value_minus_1
WHERE seat_id = ?;
```

bằng:

```sql
UPDATE seat_inventory
SET remaining = remaining - 1
WHERE seat_id = ?
  AND remaining > 0;
```

Một transaction kiểm `update count`:

- `1`: đã claim được một suất trong transaction này.
- `0`: không thể decrement vì hết suất **hoặc** resource không tồn tại; map 404/409 theo contract.
- Exception: DB operation thất bại; không được coi như một reservation thành công.

Với PostgreSQL `READ COMMITTED`, concurrent UPDATE cùng row phải phối hợp qua row locks. Khi transaction A cập nhật và commit, transaction B xét điều kiện của row version phù hợp; nếu `remaining=0`, B update 0 rows. Đây là một cách bảo vệ **bất biến capacity trên row**, không tự bảo đảm mọi side effects HTTP/Kafka của cả workflow.

### 3.2. Phải ghi reservation trong cùng transaction

```text
BEGIN
    UPDATE seat_inventory ... WHERE remaining > 0;
    IF rowsChanged == 0:
        THROW NoSeatAvailable

    INSERT INTO seat_reservations (...);
COMMIT

Nếu INSERT fail -> ROLLBACK luôn UPDATE.
```

Nếu tách decrement và INSERT sang hai independent transactions, có thể mất một suất nhưng không có reservation. Nếu trả `201` trước commit rồi commit fail, client có thể nhận success giả.

### 3.3. CHECK constraint không đủ để chống hai reservations

`CHECK(remaining >= 0)` giúp database không lưu số âm. Nhưng thuật toán sai có thể ghi `remaining=0` **hai lần** và INSERT hai reservations. Constraint không ngăn case này vì remaining vẫn bằng 0. Cần thêm DB atomic operation, locking, unique constraint phù hợp hoặc model khác.

## 4. Optimistic versioning

Một row có `version`:

```sql
UPDATE seat_inventory
SET remaining = remaining - 1,
    version = version + 1
WHERE seat_id = ?
  AND version = ?
  AND remaining > 0;
```

Nếu A và B cùng đọc version 7, chỉ một update dựa vào version 7 sẽ thành công. Request thua có thể reload/retry toàn operation; nhưng nếu chỉ còn 0 suất, cuối cùng vẫn phải trả conflict.

### 4.1. JPA @Version

```java
@Entity
class SeatInventory {
    @Id
    UUID seatId;

    int remaining;

    @Version
    long version;
}
```

Khi JPA quản lý entity và ghi có kiểm version qua flush/commit, version mismatch được phát hiện. Nhưng JPQL bulk update hoặc JDBC SQL tùy ý có thể bypass `@Version` nếu không thêm version guard. Integration test nên quan sát **transaction commit/flush** thật; việc repository `save()` return không chứng minh đã commit.

### 4.2. Retry optimistic conflict phải bounded

Nếu transaction có optimistic conflict, policy cần:

- Retry **toàn transaction** với state vừa đọc lại.
- Sử dụng cùng business idempotency key khi retry cùng ý định.
- Có số attempts tối đa, timeout và backoff/jitter hợp lý.
- Không gọi lại payment/provider HTTP bên trong transaction một cách mù quáng.
- Phân biệt conflict vì resource thực sự hết với transient version mismatch.

Retry không tạo thêm capacity và không được biến mọi exception thành lỗi transient.

## 5. Pessimistic locking và transaction isolation

### 5.1. SELECT FOR UPDATE

```sql
BEGIN;
SELECT remaining
FROM seat_inventory
WHERE seat_id = ?
FOR UPDATE;

-- Giữ lock trong cùng transaction.
-- Nếu remaining > 0:
UPDATE seat_inventory
SET remaining = remaining - 1
WHERE seat_id = ?;

INSERT INTO seat_reservations (...);
COMMIT;
```

Lợi ích: có critical section đọc/kiểm nhiều điều kiện và update theo thứ tự. Rủi ro: chờ lock lâu, connection pool bị chiếm, deadlock nếu khóa nhiều rows khác thứ tự. Không giữ transaction mở trong lúc gọi remote HTTP provider lâu.

### 5.2. NOWAIT và SKIP LOCKED khác nhau

- `FOR UPDATE NOWAIT`: trả lỗi ngay nếu row đang bị lock.
- `FOR UPDATE SKIP LOCKED`: bỏ qua rows đang bị lock; hợp với claim **một job bất kỳ** trong queue.
- Với “phải đặt đúng seat S”, `SKIP LOCKED` có thể khiến logic coi row đang bận như không tồn tại/hết suất; không dùng bừa.
- Lock timeout, retry và error mapping là một phần contract, không chỉ tinh chỉnh performance.

### 5.3. Isolation level

| Chế độ/chiến lược | Điều cần hiểu | Test |
| --- | --- | --- |
| READ COMMITTED + read-then-write | Có thể xảy ra read/write race | Gate sau SELECT |
| READ COMMITTED + conditional UPDATE | Atomic row guard | 1 × 201, 1 × 409 |
| REPEATABLE READ trên PostgreSQL | Snapshot; concurrent update có thể abort | Detect/retry toàn transaction |
| SERIALIZABLE | PostgreSQL bảo vệ serializable execution bằng cơ chế serialization failure | Test SQLSTATE 40001, bounded retry |
| Unique/exclusion constraint | Chặn persisted duplicate/overlap | Concurrent inserts |
| `SELECT FOR UPDATE` | Serialize critical section trên locked rows | Test lock wait/timeout |

### 5.4. Write skew khác lost update

Một invariant liên quan hai rows: “luôn còn ít nhất một bác sĩ trực”. Hai transactions có thể cùng đọc rằng người kia đang trực, rồi mỗi người cập nhật row riêng để nghỉ. Không có row update conflict trực tiếp nhưng invariant chung bị phá.

Bảo vệ một row bằng conditional UPDATE không tự sửa write skew liên nhiều rows. Có thể cần aggregate lock, constraint phù hợp, SERIALIZABLE và retry, hoặc model trạng thái khác. Test phải cạnh tranh trên **đúng invariant**, không chỉ một SQL row vì tiện viết.

### 5.5. synchronized không giải quyết multi-pod

`synchronized(this)` chỉ bảo vệ một Java object trong một JVM. Hai Spring Boot pods, hai service instances hoặc consumer process khác vẫn có thể cùng update PostgreSQL. Resource authoritative ở DB nên được bảo vệ bởi transaction/constraint/lock/version hoặc coordinator phù hợp, không chỉ Java monitor.

## 6. Idempotency: phân biệt retry và request cạnh tranh

### 6.1. Hai ý định khác nhau

```text
Request A: seat=S, learner=A, Idempotency-Key=KA
Request B: seat=S, learner=B, Idempotency-Key=KB
KA != KB

capacity=1
expected: one 201, one 409
```

### 6.2. Hai lần gửi của cùng ý định

```text
Request 1: seat=S, learner=A, Idempotency-Key=K
Request 2: seat=S, learner=A, Idempotency-Key=K

same business intent
expected: một logical reservation;
          kết quả được replay/tra cứu theo contract.
```

Nếu API hứa idempotency, một request retry cùng key có thể nhận lại cùng reservation dù capacity giờ bằng 0. Nó **không** bắt buộc phải nhận 409 như một business intent khác.

### 6.3. UNIQUE(request_id) không tự định nghĩa response replay

Một unique constraint chặn duplicate rows nhưng chưa giải quyết:

- Request thứ hai có thể bị SQL exception và trả 500 nếu code không map/reconcile.
- Transaction PostgreSQL sau unique violation thường bị đánh dấu aborted; không thể đơn giản catch rồi SELECT ngay trong cùng transaction.
- Nếu decrement capacity trước INSERT, unique conflict phải rollback decrement.
- Cùng idempotency key nhưng payload khác phải bị phát hiện bằng request hash/semantics.
- Khi first request còn in-flight, request thứ hai cần wait/result policy.
- Nếu response lost sau commit, retry cần lookup durable result theo key.

Một design đầy đủ có thể ghi `idempotency_requests(request_id, request_hash, status, result)` với uniqueness và claim; xử lý concurrency/timeout và trả lại kết quả cũ theo contract. Trong case test suất cuối, dùng **hai keys khác nhau** để không vô tình trộn bài idempotency với bài oversell.

## 7. Bài integration test: schema và service thật

### 7.1. PostgreSQL migration

```sql
CREATE TABLE seat_inventory (
    seat_id    UUID PRIMARY KEY,
    remaining  INTEGER NOT NULL CHECK (remaining >= 0),
    version    BIGINT NOT NULL DEFAULT 0
);

CREATE TABLE seat_reservations (
    reservation_id UUID PRIMARY KEY,
    seat_id        UUID NOT NULL
                   REFERENCES seat_inventory(seat_id),
    request_id     UUID NOT NULL UNIQUE,
    learner_sub    VARCHAR(160) NOT NULL,
    created_at     TIMESTAMPTZ NOT NULL
                   DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX ix_reservations_seat
    ON seat_reservations(seat_id);
```

Nếu đây là slot **độc quyền đúng một owner**, có thể dùng unique `seat_id`. Nhưng với capacity N bất kỳ, nhiều reservations cho cùng `seat_id` là hợp lệ; thêm `UNIQUE(seat_id)` sẽ sai mô hình. Test phải hiểu constraint phù hợp với resource domain.

### 7.2. DTO và exception

```java
import java.util.UUID;

record ReserveSeatRequest(String learnerSub) {}

record ReserveSeatResult(
    UUID reservationId,
    UUID seatId) {}

class NoSeatAvailable extends RuntimeException {
    NoSeatAvailable(UUID seatId) {
        super("No remaining seat for " + seatId);
    }
}
```

### 7.3. Spring transactional service dùng atomic update

```java
import java.util.UUID;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class SeatReservationService {

    private final JdbcTemplate jdbc;

    SeatReservationService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public ReserveSeatResult reserve(
            UUID seatId, UUID requestId, String learnerSub) {

        int updated = jdbc.update("""
            UPDATE seat_inventory
            SET remaining = remaining - 1,
                version = version + 1
            WHERE seat_id = ?
              AND remaining > 0
            """, seatId);

        if (updated != 1) {
            throw new NoSeatAvailable(seatId);
        }

        UUID reservationId = UUID.randomUUID();

        jdbc.update("""
            INSERT INTO seat_reservations(
                reservation_id, seat_id,
                request_id, learner_sub)
            VALUES (?, ?, ?, ?)
            """, reservationId, seatId,
                 requestId, learnerSub);

        return new ReserveSeatResult(
            reservationId, seatId);
    }
}
```

**Giới hạn minh bạch:** Code này bảo vệ concurrent **distinct requests** tranh capacity. Nó chưa hiện thực idempotent replay khi **cùng requestId** thử lại; duplicate key có thể gây SQL unique violation hoặc conflict thay vì trả lại kết quả cũ. Cần thêm idempotency claim/result contract ở mục 6. Không gọi code demo này là đã giải quyết mọi request retry.

### 7.4. Test gate ở trước transaction

```java
interface RequestGate {
    void beforeReservation();
}

@Component
class NoopRequestGate implements RequestGate {
    @Override
    public void beforeReservation() {
        // Production path không chặn requests.
    }
}
```

Hook này giúp test đồng bộ **HTTP request arrival**, nhưng không làm hai SQL UPDATE phải xảy ra chính xác cùng một instruction. Gate trước transaction tránh trường hợp mỗi server thread đã chiếm connection rồi chờ một thread khác không lấy được connection.

### 7.5. REST controller và HTTP 409 mapping

```java
import java.util.UUID;

import org.springframework.http.*;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/seats")
class SeatReservationController {

    private final RequestGate gate;
    private final SeatReservationService service;

    SeatReservationController(
            RequestGate gate, SeatReservationService service) {
        this.gate = gate;
        this.service = service;
    }

    @PostMapping("/{seatId}/reservations")
    ResponseEntity<ReserveSeatResult> reserve(
            @PathVariable UUID seatId,
            @RequestHeader("Idempotency-Key") UUID requestId,
            @RequestBody ReserveSeatRequest body) {

        gate.beforeReservation();

        ReserveSeatResult result = service.reserve(
            seatId, requestId, body.learnerSub());

        return ResponseEntity.status(HttpStatus.CREATED)
            .body(result);
    }

    @ExceptionHandler(NoSeatAvailable.class)
    ResponseEntity<ProblemDetail> noCapacity(
            NoSeatAvailable failure) {

        ProblemDetail detail =
            ProblemDetail.forStatusAndDetail(
                HttpStatus.CONFLICT, "No seat available");

        return ResponseEntity.status(HttpStatus.CONFLICT)
            .body(detail);
    }
}
```

Demo chưa có authentication, authorization, Bean Validation hoặc rate limiting. Trong production, `learnerSub` **không nên được tin** chỉ vì client khai trong body; dùng authenticated principal/tenant ownership validation, và test security riêng. Với unauthenticated request, chặn trước business side effect.

## 8. Spring Boot RANDOM_PORT và PostgreSQL Testcontainers

### 8.1. Build dependencies tham khảo

Java 17+, Spring Boot 3.1+ và Gradle Kotlin DSL:

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.boot:spring-boot-starter-jdbc")
    implementation("org.flywaydb:flyway-core")
    runtimeOnly("org.postgresql:postgresql")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.boot:spring-boot-testcontainers")
    testImplementation("org.testcontainers:junit-jupiter")
    testImplementation("org.testcontainers:postgresql")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher")
}

tasks.withType<Test>().configureEach {
    useJUnitPlatform()
}
```

Tùy version Flyway, dự án có thể cần module PostgreSQL riêng. Test cần migration thật và Spring-managed transaction manager, không mock repository.

### 8.2. Một gate dùng latch có timeout

```java
import java.time.Duration;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

final class CoordinatingGate implements RequestGate {

    private volatile CountDownLatch arrived =
        new CountDownLatch(2);
    private volatile CountDownLatch proceed =
        new CountDownLatch(1);

    void reset() {
        arrived = new CountDownLatch(2);
        proceed = new CountDownLatch(1);
    }

    @Override
    public void beforeReservation() {
        CountDownLatch localArrived = arrived;
        CountDownLatch localProceed = proceed;
        localArrived.countDown();

        try {
            if (!localProceed.await(8, TimeUnit.SECONDS)) {
                throw new IllegalStateException(
                    "Concurrency gate timed out");
            }
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException(
                "Concurrency gate interrupted", interrupted);
        }
    }

    boolean awaitBoth(Duration timeout)
            throws InterruptedException {
        return arrived.await(
            timeout.toMillis(), TimeUnit.MILLISECONDS);
    }

    void releaseRequests() {
        proceed.countDown();
    }
}
```

Cần ít nhất **hai HTTP server handler threads** và **hai client workers** để gate có hai arrivals. Nếu sử dụng Netty/WebFlux, không block event loop bằng `CountDownLatch`; dùng non-blocking test coordination phù hợp hoặc đưa critical section vào scheduler độc lập. Dòng cấu hình `server.tomcat.threads.max=8` chỉ phù hợp embedded Tomcat.

### 8.3. Integration test chạy hai HTTP requests thật

```java
import java.time.Duration;
import java.util.List;
import java.util.UUID;
import java.util.concurrent.*;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.context.annotation.*;
import org.springframework.http.*;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.annotation.DirtiesContext;

import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.*;

import static org.assertj.core.api.Assertions.*;

@Testcontainers
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT,
    properties = "server.tomcat.threads.max=8")
@Import(SeatConcurrencyIT.GateTestBeans.class)
@DirtiesContext(
    classMode = DirtiesContext.ClassMode.AFTER_CLASS)
class SeatConcurrencyIT {

    @Container
    @ServiceConnection
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @TestConfiguration(proxyBeanMethods = false)
    static class GateTestBeans {
        @Bean
        @Primary
        CoordinatingGate coordinatingGate() {
            return new CoordinatingGate();
        }
    }

    @Autowired TestRestTemplate http;
    @Autowired JdbcTemplate jdbc;
    @Autowired CoordinatingGate gate;

    private ResponseEntity<String> postReservation(
            UUID seatId, UUID requestId, String learner) {

        HttpHeaders headers = new HttpHeaders();
        headers.setContentType(MediaType.APPLICATION_JSON);
        headers.set(
            "Idempotency-Key", requestId.toString());

        return http.exchange(
            "/seats/" + seatId + "/reservations",
            HttpMethod.POST,
            new HttpEntity<>(
                new ReserveSeatRequest(learner),
                headers),
            String.class);
    }

    @Test
    void lastSeatOnlyOneOfTwoConcurrentRequestsWins()
            throws Exception {

        UUID seatId = UUID.randomUUID();
        UUID requestA = UUID.randomUUID();
        UUID requestB = UUID.randomUUID();

        // Fixture đã commit trước server requests.
        jdbc.update("""
            INSERT INTO seat_inventory(seat_id, remaining)
            VALUES (?, 1)
            """, seatId);

        gate.reset();

        ExecutorService clients =
            Executors.newFixedThreadPool(2);

        try {
            Future<ResponseEntity<String>> a =
                clients.submit(() ->
                    postReservation(
                        seatId, requestA, "learner-it-A"));

            Future<ResponseEntity<String>> b =
                clients.submit(() ->
                    postReservation(
                        seatId, requestB, "learner-it-B"));

            // Cả hai requests phải đi qua controller
            // trước khi ta cho phép vào service.
            assertThat(gate.awaitBoth(
                Duration.ofSeconds(6))).isTrue();

            gate.releaseRequests();

            ResponseEntity<String> resultA =
                a.get(12, TimeUnit.SECONDS);
            ResponseEntity<String> resultB =
                b.get(12, TimeUnit.SECONDS);

            // Không giả định A luôn thắng.
            assertThat(List.of(
                resultA.getStatusCode(),
                resultB.getStatusCode()))
                .containsExactlyInAnyOrder(
                    HttpStatus.CREATED,
                    HttpStatus.CONFLICT);

            Integer remaining = jdbc.queryForObject("""
                SELECT remaining FROM seat_inventory
                WHERE seat_id = ?
                """, Integer.class, seatId);

            Integer reservationCount =
                jdbc.queryForObject("""
                SELECT COUNT(*) FROM seat_reservations
                WHERE seat_id = ?
                """, Integer.class, seatId);

            assertThat(remaining).isZero();
            assertThat(reservationCount).isEqualTo(1);

            UUID winningRequest = jdbc.queryForObject("""
                SELECT request_id
                FROM seat_reservations
                WHERE seat_id = ?
                """, UUID.class, seatId);

            assertThat(winningRequest)
                .isIn(requestA, requestB);
        } finally {
            // Không để threads giữ gate/connection sau failure.
            gate.releaseRequests();

            clients.shutdown();
            if (!clients.awaitTermination(
                    12, TimeUnit.SECONDS)) {
                clients.shutdownNow();
            }

            // Chỉ cleanup đúng fixture seatId được tạo.
            jdbc.update("""
                DELETE FROM seat_reservations
                WHERE seat_id = ?
                """, seatId);
            jdbc.update("""
                DELETE FROM seat_inventory
                WHERE seat_id = ?
                """, seatId);
        }
    }
}
```

### 8.4. Bằng chứng và giới hạn

Bài test này chứng minh:

- Hai HTTP requests đi qua controller thực ở `RANDOM_PORT`, cùng resource ID.
- Controller threads chạm gate trước khi service transaction.
- Spring/JDBC/PostgreSQL thật xử lý conditional UPDATE.
- Response statuses gồm một thành công và một hết suất.
- Trạng thái SQL sau khi cả hai futures hoàn thành có đúng một reservation và remaining 0.
- Cleanup không xóa resource khác của CI.

**Chưa chứng minh:** hai SQL UPDATE đồng thời chạy tại cùng instruction; concurrency giữa **hai pods**; cùng idempotency key; Kafka/outbox; fairness; performance dưới load lớn; security/tenant ownership; recovery sau DB/network timeout. Những thứ đó cần test riêng.

### 8.5. Tại sao không dùng @Transactional trên test?

Nếu JUnit test method mở transaction và insert fixture nhưng chưa commit, HTTP server xử lý request trên threads và transactions khác **có thể không nhìn thấy fixture**. Rollback của JUnit test thread cũng **không rollback** server transactions đã commit.

Vì vậy ví dụ dùng JDBC insert fixture đã commit trước hai HTTP requests và cleanup có scope sau khi mọi requests kết thúc. Không dùng `TRUNCATE CASCADE` trên database dùng chung để dọn test.

## 9. Kiểm thử trạng thái sau commit và tránh false-green

### 9.1. Không dừng ở HTTP status

Một request có thể trả `201` dù service đã tạo Java object nhưng database commit sau đó thất bại, nếu code trả response quá sớm hoặc fire-and-forget. Test cần đọc dữ liệu đã commit qua connection độc lập.

Với suất cuối, sau khi cả hai HTTP responses hoàn thành:

```sql
SELECT remaining
FROM seat_inventory
WHERE seat_id = :seat_id;

SELECT COUNT(*)
FROM seat_reservations
WHERE seat_id = :seat_id;

SELECT request_id, learner_sub
FROM seat_reservations
WHERE seat_id = :seat_id;
```

Kỳ vọng: `remaining=0`, count=1, request_id thuộc tập A/B. Nếu có outbox:

```sql
SELECT COUNT(*)
FROM outbox_events
WHERE aggregate_id = :seat_id
  AND event_type = 'SeatReserved';
```

Kỳ vọng count phản ánh **logical successful reservation**, không phát event cho request đã rollback. Nếu relay bất đồng bộ và outbox có uniqueness policy, kiểm cả event ID và consumer effect theo boundary của test.

### 9.2. Không chỉ so hai bản sao cùng sai

Nếu ứng dụng trả response `remaining=0` và lưu DB `remaining=0` nhưng có hai reservation rows, so response với DB vẫn pass. Oracle **phải dựa vào capacity fixture ban đầu**:

```text
initial capacity = 1
number of successful business claims <= 1
committed reservations = 1
remaining = initial capacity - committed reservations
```

Với mô hình có cancellation/release, tính toán cần bao gồm trạng thái reserved/released/confirmed, không bỏ qua events history để dùng công thức sai.

### 9.3. Test success path và conflict path cần map đúng

Case `remaining=1`:

| Outcome | HTTP | DB effect | Ghi chú |
| --- | --- | --- | --- |
| Winner | 201 | INSERT 1 reservation + decrement 1 | Commit cùng transaction |
| Loser | 409 | Không có reservation riêng, không decrement | Không có false event |
| Dependency failure | Theo error contract | Rollback/UNKNOWN đúng boundary | Không gọi là hết suất |
| Timeout sau commit | Client có thể không biết kết quả | Requery qua request ID | Không retry với key mới |

`409` không phải lựa chọn duy nhất cho mọi API; nhưng test cần theo contract đã công bố. `429` là rate limiting, không tự thay được lỗi đã hết suất. `500` do SQL uniqueness không được map có thể làm test fail dù database vẫn giữ invariant, và cần sửa error mapping.

## 10. Reproduce lost-update bằng hook đúng mốc

### 10.1. Hai mức đồng bộ khác nhau

**Mức A:** Gate tại controller (mục 8) chứng minh 2 HTTP handler threads đến cùng boundary trước transaction. Nó không ép cả hai đọc cùng một DB snapshot.

**Mức B:** Đặt một test-only hook sau lệnh `SELECT remaining` nhưng trước SQL `UPDATE` trong unsafe implementation. Khi hai transactions đã cùng đọc `1`, giải phóng gate mới cho chúng tiếp tục. Mức B có thể tái hiện check-then-act race xác định hơn.

### 10.2. Pseudocode của thuật toán sai dùng trong bài kiểm

```java
@Transactional
public void unsafeReserveWithProbe(UUID seatId) {
    int oldValue = jdbc.queryForObject(
        "SELECT remaining FROM seat_inventory WHERE seat_id=?",
        Integer.class, seatId);

    // Trong test, latch đợi hai transaction đều đã SELECT.
    afterReadProbe.awaitBothReaders(seatId);

    if (oldValue > 0) {
        jdbc.update("""
            UPDATE seat_inventory
            SET remaining = ?
            WHERE seat_id = ?
            """, oldValue - 1, seatId);

        jdbc.update("INSERT INTO seat_reservations ...");
    }
}
```

**Không triển khai thuật toán này trong production.** Nó chỉ minh họa lỗi khi hai transactions ra quyết định dựa trên cùng trạng thái cũ. Database constraints khác có thể chặn duplicate ở INSERT; khi đó test vẫn cho thấy một tuyến phòng thủ hiệu quả, không có nghĩa race không tồn tại.

### 10.3. Bẫy khi gate nằm trong DB transaction

- Hikari pool size 1: request A giữ connection ở gate, B không lấy được connection để tới gate; test timeout do **starvation của harness**.
- JUnit test thread giữ một uncommitted INSERT fixture: requests không nhìn thấy row.
- Gate dùng static `CountDownLatch` chia sẻ giữa tests: thread của test khác có thể bị tính thành arrival.
- Một request thất bại trước khi tới gate khiến bên kia chờ mãi nếu không có deadline.
- Nếu dùng Netty event-loop, blocking latch làm nghẽn loop; phải dùng non-blocking coordination.
- Các requests có thể rollback khi test đóng context trước khi futures hoàn tất.

Cần ít nhất 2 JDBC connections dành cho hai transactions nếu gate nằm sau SELECT, cộng connection cho test observer nếu cần query tại thời điểm giữa.

### 10.4. Quan sát row lock và isolation

Khi hai requests tranh cùng `UPDATE`, PostgreSQL có thể serialize row writes bằng lock. Một hook ngay **sau UPDATE nhưng trước commit** sẽ giữ row lock của transaction thắng; request thứ hai có thể chờ lock và chưa đến hook. Đừng đặt gate yêu cầu **hai transactions đều đã UPDATE xong** trên cùng row — điều đó có thể không xảy ra trước commit của transaction đầu. Đặt hook ở nơi **cả hai có thể đến được** (trước lock) hoặc dùng một request giữ lock và request khác quan sát lock wait.

## 11. Trường hợp capacity 0, capacity 2 và idempotent retry

### 11.1. Bộ test tối thiểu theo input capacity

| Fixture | Request A | Request B | Kết quả HTTP | State cuối |
| --- | --- | --- | --- | --- |
| `remaining=0` | Distinct | Distinct | 409 + 409 | remaining=0, count=0 |
| `remaining=1` | Distinct | Distinct | 201 + 409 | remaining=0, count=1 |
| `remaining=2` | Distinct | Distinct | 201 + 201 | remaining=0, count=2 |
| `remaining=3` | Distinct | Distinct | 201 + 201 | remaining=1, count=2 |

Mỗi test dùng seat ID và request IDs riêng; không chia sẻ resource giữa cases chạy parallel. Giữ cùng barrier pattern hoặc helper factory thay vì ngẫu nhiên `Thread.sleep`.

### 11.2. Hai requests cùng idempotency key

Đây là **test khác** với hai học viên cạnh tranh:

```text
Request A1: key=K, learner=A, seat=S
Request A2: key=K, learner=A, seat=S
Expected: one logical reservation for K.
           Responses replay same result or accepted status
           per stated idempotency contract.
```

Một pattern bền vững:

1. Chuẩn hóa request body và tính `request_hash`.
2. Claim `K` trong durable idempotency table bằng uniqueness/atomic insert.
3. Nếu claim mới, thực hiện capacity decrement + reservation + result trong transaction theo policy.
4. Nếu claim đã tồn tại, so `request_hash` và đợi/query committed result hoặc trả trạng thái `IN_PROGRESS` theo contract.
5. Khi same key nhưng body khác, trả conflict rõ ràng.
6. Khi caller timeout sau commit, retry cùng K tìm được result cũ thay vì tạo reservation khác.

Trên PostgreSQL, nếu một INSERT vi phạm unique constraint trong transaction, transaction thường bị đánh dấu failed. Không catch lỗi rồi tiếp tục SELECT trên cùng transaction mà bỏ qua rollback/savepoint. Có thể dùng `INSERT ... ON CONFLICT DO NOTHING` và đọc lại state, hoặc xử lý conflict/retry ở transaction boundary khác.

### 11.3. Return 409 khi same key không phải luôn đúng

Service mẫu ở mục 7 ưu tiên minh họa **atomic capacity decrement** cho hai keys khác nhau. Nó có thể coi retry same key là hết suất và trả 409, nên **không thỏa** idempotency replay contract. Trước khi dùng trong production, bổ sung durable idempotency handling và viết bài same-key test riêng, không đánh đồng hai khái niệm.

## 12. Optimistic conflict, unique constraint và serialization failure

### 12.1. Không retry mọi SQL exception

| Lỗi | Có thể retry? | Vì sao |
| --- | --- | --- |
| Optimistic version mismatch | Có, bounded/reload state | State đã thay đổi |
| PostgreSQL serialization failure (SQLSTATE 40001) | Có, retry **toàn transaction** | Serial order được DB bảo vệ qua abort |
| Deadlock victim (40P01) | Có điều kiện, retry transaction | Lock cycle được DB phát hiện |
| Unique request ID conflict | Thường lookup/idempotency handling | Retry key mới có thể duplicate intent |
| CHECK violation | Không nếu input/business bug chưa sửa | Không phải transient |
| DB connection lost trong COMMIT | Outcome có thể UNKNOWN | Cần reconcile bằng business key |
| Resource exhausted (capacity=0) | Không có lý do retry ngay | Bất biến nghiệp vụ cấm thêm suất |

Nếu retry cả transaction, phải chắc không đã gọi external payment/provider không-idempotent trước rollback; local DB rollback không đảo tác động ngoài.

### 12.2. @Version phải kiểm lúc flush/commit

JPA có thể chỉ phát SQL khi `flush()` hoặc commit. Một bài test gọi `repository.save(entity)` và assert object vừa trả không đủ để chứng minh optimistic conflict. Dùng hai transactions thật và verify:

- Cả hai đọc cùng version.
- Một transaction commit state mới.
- Transaction còn lại bị phát hiện version mismatch theo policy.
- Không có hai effects đã commit vượt capacity.
- Nếu retry, requestId và body giữ nguyên.

### 12.3. Constraint cho time slot chồng lấn

Hai appointments `[09:00,09:30)` và `[09:15,09:45)` có thời điểm bắt đầu khác nhau nhưng overlap. Unique trên `start_at` không chặn được. PostgreSQL có thể dùng exclusion constraints với range types/GiST hoặc một lock/serialization strategy đúng domain.

Không suy từ test “hai requests cùng start_at bị chặn” rằng mọi khoảng thời gian chồng lấn đều được chặn. Test cần nhiều patterns: equal, partial overlap, adjacent, boundary/zone conversion.

## 13. Deadlock: hai transactions lock hai rows khác thứ tự

### 13.1. Tình huống

```text
Transaction T1: lock Account A -> wait Account B
Transaction T2: lock Account B -> wait Account A
```

Nếu mỗi transaction giữ lock thứ nhất rồi chờ lock thứ hai, PostgreSQL có thể phát hiện deadlock và abort một transaction. Đây không phải “database ngẫu nhiên bị hỏng”, mà là rủi ro của **lock ordering**.

### 13.2. Giảm deadlock

- Chọn thứ tự lock canonical, ví dụ account ID nhỏ trước.
- Giữ transaction ngắn, không gọi provider HTTP trong critical section.
- Có `lock_timeout`/deadlock handling và bounded transaction retry.
- Nếu transfer tiền, không chỉ kiểm tổng balance; cũng kiểm no-negative, ledger entries và transaction count.
- Không quên statement/chunk order khi dùng ORM batch updates có thể đổi thứ tự flush.

### 13.3. Test bằng latch thay vì sleep

Một test lock contention cần:

1. T1 mở transaction, lock row A và báo `lockedA`.
2. T2 sau đó cố lấy cùng lock hoặc lock B trước A tùy scenario.
3. Dùng latch xác nhận mốc giữ lock; không dựa vào `Thread.sleep`.
4. Đặt `lock_timeout` hoặc test-level deadline hữu hạn.
5. Kiểm loại lỗi/SQLSTATE và transaction bị rollback.
6. Release mọi latches, rollback/commit và close connections trong `finally`.

Đừng tạo `CyclicBarrier(3)` rồi chạy chỉ hai executor threads; task thứ ba không bao giờ được schedule để đi qua barrier.

## 14. Connection pool, executor và HTTP server là tài nguyên chung

### 14.1. Hikari connection pool exhaustion

Ví dụ Hikari `maximumPoolSize=2`. Hai requests đang giữ JDBC connections trong transactions chờ một barrier; request thứ ba không lấy được connection và có thể timeout ở `connectionTimeout`.

Test pool exhaustion nên:

- Dùng profile test với pool size cố định và được ghi rõ.
- Tạo hai transactions có kiểm soát, giữ connections có thời hạn.
- Cho request thứ ba đến, assert bounded error/queue/fallback.
- Giải phóng hai transactions trong `finally`.
- Kiểm request phục hồi sau khi connections được trả.
- Đo Hikari active/idle/pending metrics, phân biệt connection leak với saturation hợp lệ.

Không để connection pool size 1 trong test đòi **hai transactions cùng giữ connection**; test harness tự khóa mình.

### 14.2. Executor starvation

Một executor 2 threads chạy ba tasks cùng chờ `CyclicBarrier(3)` sẽ deadlock: task thứ ba không có thread để bắt đầu. Tương tự server HTTP có 1 worker thread và gate yêu cầu hai server handlers không thể hoàn tất. Phải tính **số participants đang cần CPU/connection đồng thời**.

### 14.3. Netty/WebFlux khác Servlet threads

Trong Spring MVC/Tomcat, test-only blocking latch ở handler thread có thể hữu ích nếu số threads đủ và deadline hữu hạn. Nhưng với WebFlux, block event-loop bằng `CountDownLatch.await` có thể làm mọi requests trên loop đó đứng yên. Dùng non-blocking synchronization/Reactive `Mono`/test hooks thích hợp hoặc đưa blocking operation ra worker scheduler phù hợp.

### 14.4. Cancellation và cleanup

Nếu JUnit assertion fail trước khi release gate, hai server requests có thể bị treo và giữ sockets/locks. Luôn:

- Release barrier trong `finally`.
- Chờ/cancel futures có timeout.
- Shutdown executor rồi xác minh termination.
- Tránh xóa DB fixture trong khi request vẫn đang ghi vào nó.
- Không tạo resource bị bỏ quên do exception che mất trong teardown.
- Nếu test thất bại vì threads không dừng, báo rõ cleanup/cancellation issue chứ không gọi business logic pass.

## 15. Multi-instance: một JVM không đại diện cả cluster

### 15.1. Hai application instances chung database

Bài test mục 8 dùng một server với nhiều request threads. Để thử nhiều pods:

1. Tạo hai Spring Boot application instances/processes riêng trong test environment được kiểm soát.
2. Cả hai trỏ tới **cùng PostgreSQL Testcontainers**.
3. Gửi request A vào instance 1 và request B vào instance 2.
4. Dùng coordinator test hỗ trợ cross-instance nếu cần, không dựa vào một Java static latch trong một JVM.
5. Assert SQL invariants sau commit.
6. Khởi động/dừng instances, cleanup đúng ownership.

Một `synchronized` trên service không giúp giữa instances; database conditional UPDATE/constraint vẫn bảo vệ persisted state dù request chạy ở đâu.

### 15.2. Distributed lease không thay transactional guard

Một worker A nhận Redis lock có lease 30s. A bị GC pause dài, lease hết hạn. B nhận lock mới, xử lý. A tỉnh lại và vẫn cố ghi. Nếu resource đích không kiểm ownership/version, cả hai có thể commit side effects.

```text
Worker A: lease/fencing token 41
  -> pause, lease expires

Worker B: new token 42
  -> resource accepts write token 42

Worker A resumes with token 41
  -> resource MUST reject stale token 41
```

**Fencing token chỉ có ý nghĩa khi resource nhận write xác minh token/version.** Một Redis lock client-side không tự khiến PostgreSQL hay external provider từ chối stale worker. Test cần tiêm pause/lease expiry có kiểm soát, rồi assert stale write bị chặn ở resource thực.

### 15.3. Concurrent schedulers

`@Scheduled` chạy trên mỗi Spring instance có scheduling enabled; nó không tự là global singleton. Hai pods có thể cùng claim một job/row.

Các lựa chọn: PostgreSQL `FOR UPDATE SKIP LOCKED`, distributed lock/lease, Quartz cluster persistent job store, Kubernetes CronJob policy hoặc idempotent job design. Test phải kiểm claim/locking **và** business effect khi worker retry sau crash, vì lease/ack không bảo đảm exactly-once.

## 16. Kafka consumer và outbox cùng tranh resource

Một reservation transaction có thể ghi `SeatReserved` vào transactional outbox. Relay phát Kafka sau commit, consumer cập nhật entitlement:

```mermaid
flowchart LR
    A["Two concurrent HTTP requests"] --> S["ReservationService"]
    S --> P[("PostgreSQL:<br/>inventory + reservations + outbox")]
    P --> R["Outbox relay"]
    R --> K["Kafka"]
    K --> C["Entitlement consumer"]
    C --> D[("Entitlement DB:<br/>processed_events")]
```

### 16.1. Vấn đề riêng của at-least-once delivery

Relay có thể publish event E, broker ack, rồi relay crash trước `markPublished(E)`. Khi retry, Kafka có thể nhận E hai lần. Consumer có thể commit DB effect rồi crash trước offset commit, khiến E được giao lại.

Để không duplicate entitlement:

```sql
CREATE TABLE processed_events (
    consumer_name VARCHAR(120) NOT NULL,
    event_id      UUID NOT NULL,
    processed_at  TIMESTAMPTZ NOT NULL
                  DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (consumer_name, event_id)
);
```

Consumer insert processed marker và update entitlement **trong cùng PostgreSQL transaction**, theo idempotency policy. Nếu transaction fail, cả marker/effect rollback; nếu DB đã commit rồi Kafka redeliver, marker ngăn apply trùng.

**Không** suy ra Kafka test đã được bao phủ chỉ vì HTTP test thắng/thua đúng. Cần Kafka Testcontainers, consumer group/key riêng, test redelivery/offset behavior nếu đó là mục tiêu.

### 16.2. Event ordering theo aggregate

Hai cập nhật của cùng resource tạo events với version 7 rồi 8. Outbox relay nhiều workers có thể publish ngược thứ tự nếu claim/retry không bảo vệ ordering. Consumer cần aggregate version/sequence guard để event cũ không ghi đè projection mới.

Kafka key bằng aggregate ID giúp locality trong partition theo partitioner/partition count hiện hành, nhưng không sửa được nếu producer **append sai thứ tự**.

## 17. Spring TestContext, fixture và transaction boundaries

### 17.1. Test-level @Transactional không rollback server transactions

Trong `@SpringBootTest(webEnvironment=RANDOM_PORT)`, JUnit test thread và HTTP server threads thường dùng **các transactions khác nhau**. `@Transactional` trên JUnit method:

- Có thể giữ fixture uncommitted, khiến controller không nhìn thấy seat row.
- Không rollback reservation commit của server sau test.
- Có thể làm assertions đọc từ snapshot/connection khác.
- Không thay thế cleanup explicit khi có Kafka/async side effects.

Dùng committed JDBC setup trước khi gửi requests, rồi query/cleanup sau khi mọi requests hoàn tất.

### 17.2. Isolate mọi resource theo test

- Seat IDs, request IDs và correlation IDs riêng bằng UUID synthetic.
- Query/filter theo resource ID, không dựa vào count toàn bảng khi tests parallel.
- Nếu dùng Kafka, topic/group/event IDs hoặc consumer filters có scope.
- Nếu dùng Redis, lock key namespace theo run.
- Nếu dùng database dùng chung, không `TRUNCATE`/`DROP` schema của runner khác.
- Ghi rõ test sở hữu resource nào để cleanup đúng FK order.
- Nếu failure probe có mutable state, không chia sẻ giữa tests chạy song song.
- Testcontainers startup readiness/migration phải xong; không đoán bằng sleep.

### 17.3. Spring context cache và container lifecycle

`static @Container` theo test class và Spring TestContext cache có thể có lifecycle khác nhau. DataSource cached có thể trỏ vào container đã dừng sau class. Dùng `@DirtiesContext(AFTER_CLASS)` hoặc shared container lifecycle được quản lý rõ; không chữa lỗi bằng tăng timeout vô hạn.

## 18. Tạo và đọc metric concurrency có trách nhiệm

| Metric | Khi hữu ích | Không nên làm |
| --- | --- | --- |
| HTTP in-flight requests | Đo concurrent requests thực | Gắn requestId làm tag |
| Hikari active/idle/pending | Phân biệt DB saturation/leak | Chỉ dựa một snapshot sát thời điểm |
| DB lock wait/timeout | Phân tích blocking | Nhầm test harness starvation thành DB deadlock |
| Reservation conflicts counter | Số business conflicts | Gộp conflict với lỗi database 500 |
| Retry attempt counter | Kiểm bounded retry | Không phân biệt attempts tổng và retries |
| Outbox pending/oldest age | Phục hồi sau Kafka outage | Gọi outbox published là consumer done |
| Kafka consumer lag | Downstream eventually consistent | Dùng thay business row assertion |
| Executor queue depth | Thấy starvation/backpressure | Dùng sleep để chờ queue rỗng |

Thông tin `seatId`/`requestId` synthetic có thể nằm trong structured logs/traces được kiểm soát, nhưng **không** nên thành nhãn metric cardinality cao; không log real learner PII, bearer token hoặc payment secret.

Một báo cáo CI có ý nghĩa:

```text
test=lastSeatOnlyOneOfTwoConcurrentRequestsWins
resource=seat_inventory
seatId=<synthetic UUID>
initialCapacity=1
concurrentHttpRequests=2
gateArrivals=2
observedStatuses=[201,409]
remainingAfterCommit=0
reservationRowsAfterCommit=1
outboxBoundary=not_in_scope
multiInstanceBoundary=not_in_scope
result=PASS
```

## 19. Test matrix tổng hợp

| Case | Resource/situation | Cách tạo tranh chấp | Kỳ vọng |
| --- | --- | --- | --- |
| C01 | Seat remaining=1, two keys | HTTP gate | 201+409, one reservation |
| C02 | Seat remaining=2, two keys | HTTP gate | 201+201, two reservations |
| C03 | Seat remaining=0 | HTTP gate | 409+409, no rows |
| C04 | Same key/body replay | Durable idempotency gate | Same logical result, one reservation |
| C05 | Same key/different body | Same ID, different payload hash | Conflict, no new effect |
| C06 | Username same tenant | Concurrent INSERT | Unique constraint holds |
| C07 | Overlapping appointment intervals | Concurrent interval claim | No overlap rows |
| C08 | Unsafe read-then-write | Gate after SELECT | Detect race/constraint protection |
| C09 | Optimistic version | Two readers same version | One update, one version conflict |
| C10 | Pessimistic lock | Hold lock across two transactions | Wait/timeout per policy |
| C11 | Deadlock A→B vs B→A | Two transactions/latches | Abort one, retry whole tx |
| C12 | SERIALIZABLE write skew | Concurrent aggregate changes | 40001 handling and invariant |
| C13 | Hikari exhausted | Hold connections and third requester | Bounded timeout, recovered pool |
| C14 | HTTP worker exhaustion | Saturate executor | Backpressure/error mapping |
| C15 | Multi-pod seat race | Two instances, one DB | Invariant across pods |
| C16 | Lease expiry | Pause stale worker | Fencing rejects stale write |
| C17 | Kafka replay | Duplicate event ID | One processed effect |
| C18 | Scheduler overlap | Two job claimers | No double-process |
| C19 | Timeout after reservation commit | Lost HTTP response | Retry same key/reconcile |
| C20 | Cancellation with locks held | Cancel one request | Rollback, release resource |
| C21 | Concurrent cancel/reserve | Different operations on same seat | Correct capacity/state machine |
| C22 | Tenant/auth conflict | Cross-user request to same resource | 403 before mutation |

Chọn cases theo business risk, không phải chạy hết trong mọi PR. Một critical seat/inventory/payments boundary thường xứng đáng có concurrency integration tests riêng và stress/chaos tests theo lịch.

## 20. Bài tập: Enrollment API và suất học cuối cùng

### 20.1. Yêu cầu nghiệp vụ

Một khóa học có `capacity=1`. Hai học viên A/B cùng yêu cầu ghi danh. API có idempotency key; enrollment commit kèm outbox `EnrollmentConfirmed`. Billing/Progress consumer có thể nhận event trùng.

Bất biến:

- `activeEnrolled <= capacity`.
- `remaining + activeEnrolled == capacity` khi không có cancellation/hold state phức tạp.
- Hai requests khác keys tranh một suất: một success, một conflict.
- Retry **cùng key** không tạo enrollment thứ hai.
- No event/outbox row cho transaction rollback.
- Consumer `processed_events` ngăn apply trùng.
- Cancellation/expiry phải trả suất đúng một lần nếu business cho phép.
- Identity/tenant quyền truy cập được kiểm, không tin learner ID từ request body.

### 20.2. Bài tập chính

1. Viết migration `course_capacity`, `enrollments`, `idempotency_requests` và `outbox_events`.
2. Dùng `@Transactional` ở Spring-managed service và conditional UPDATE bảo vệ capacity.
3. Dùng PostgreSQL Testcontainers và HTTP `RANDOM_PORT`.
4. Dùng hai `CompletableFuture` hoặc `ExecutorService` workers gửi requests khác keys.
5. Đặt barrier tại server trước service, đợi hai arrivals rồi release.
6. Assert statuses không phụ thuộc thứ tự A/B.
7. Query DB sau commit: remaining=0, một enrollment đúng learner và requestId.
8. Thêm failpoint sau decrement trước insert/outbox, kiểm rollback capacity.
9. Thêm same-key concurrent retries, lưu request hash/result để trả lại đúng enrollment.
10. Dùng two-transactions gate sau SELECT để tái hiện unsafe algorithm.
11. Thử version mismatch, lock wait và bounded retry.
12. Nếu có nhiều pods, chạy hai app instances dùng chung PostgreSQL.
13. Thêm outbox relay Kafka Testcontainers và inbox idempotent consumer test.
14. Kiểm response timeout sau commit: retry cùng key, không double enrollment.
15. Ghi log/metric safe IDs, cleanup chỉ đúng fixtures tạo trong test.

### 20.3. Lời giải phác thảo

```text
Given capacity(S)=1
A: requestId KA; B: requestId KB; KA != KB

HTTP controller A -------+
                         +--> two-arrival gate
HTTP controller B -------+
                           release

@Transactional ReservationService:
  UPDATE capacity
  SET remaining=remaining-1
  WHERE resource_id=S AND remaining>0

  if rowsUpdated==0:
      throw NoCapacity (maps HTTP 409)
  else:
      INSERT enrollment
      INSERT outbox EnrollmentConfirmed
  COMMIT

Expected statuses:
  {201, 409} regardless of who wins

Expected durable state:
  remaining(S)=0
  COUNT(enrollments[S])=1
  COUNT(outbox successful confirmation[S])=1

Retry same business command KA:
  idempotency claim/result by KA
  matching payload -> same logical enrollment
  different payload -> conflict
  no capacity double-decrement

Kafka duplicate event E:
  INSERT inbox(consumer,E) ON CONFLICT DO NOTHING
  apply projection only when inbox insert succeeded
  same PostgreSQL transaction
```

### 20.4. Câu hỏi tự đánh giá

1. Vì sao gọi API A rồi B tuần tự không kiểm được race?
2. Barrier trước service chứng minh điều gì, và không chứng minh điều gì?
3. Vì sao không nên assert A luôn thắng?
4. Conditional UPDATE khác check-then-act thế nào?
5. Vì sao CHECK(remaining>=0) không đủ chặn hai reservation rows?
6. Decrement và INSERT phải nằm trong cùng transaction vì sao?
7. Một unique constraint có tự định nghĩa idempotent replay response không?
8. Tại sao retry với key mới có thể oversell hoặc double charge?
9. Bài test có cần đợi cả hai futures trước cleanup không?
10. Vì sao test-level `@Transactional` không rollback HTTP server transaction?
11. Hikari pool size 1 ảnh hưởng gate trong transaction thế nào?
12. Khi nào dùng `FOR UPDATE NOWAIT` thay vì wait?
13. `SKIP LOCKED` phù hợp work queue hay đặt đúng resource?
14. Serializable conflict có tự retry không?
15. Write skew khác lost update ra sao?
16. Tại sao JPA `@Version` phải được kiểm lúc flush/commit?
17. Vì sao `synchronized` không đủ cho hai pods?
18. Tại sao distributed lock lease cần fencing?
19. Kafka redelivery có thể tạo effect trùng sau DB commit trước offset ack thế nào?
20. Vì sao muốn kiểm Kafka offset phải dùng consumer/broker thật?
21. Nếu cả hai HTTP requests trả 500 nhưng DB an toàn, test kết luận gì?
22. SQL row count một mình đủ chứng minh no oversell không?
23. Khi nào cần exclusion constraint cho appointment?
24. Vì sao metrics không nên gắn mỗi request UUID thành tag?
25. Một test chỉ một instance chứng minh được gì với database shared across pods?

## 21. Checklist trước khi đưa concurrent integration test vào CI

- [ ] Đã định nghĩa resource identity, ownership/tenant và invariant rõ ràng.
- [ ] Có hai **business intents riêng** khi test oversell/cạnh tranh.
- [ ] Same-key retry được test riêng theo idempotency contract.
- [ ] HTTP clients và server handler threads đủ cho barrier.
- [ ] Gate có deadline, release trong finally và không giữ JDBC connection vô ý.
- [ ] Barrier trước service không bị quảng cáo là SQL-level overlap.
- [ ] Nếu cần gate sau SELECT, database pool đủ connections và test isolation chính xác.
- [ ] PostgreSQL Testcontainers/migration/constraints thật, không mock repository khi kiểm transaction race.
- [ ] Conditional UPDATE/unique/version/locking bảo vệ invariant tại DB boundary.
- [ ] Decrement, reservation, outbox cùng transaction khi domain yêu cầu.
- [ ] Rollback test xác nhận không còn resource decrement hoặc outbox sai.
- [ ] API trả status được định nghĩa rõ, không báo false 201 hoặc lộ SQL details.
- [ ] Test assert multiset 201/409 không phụ thuộc request A/B scheduling.
- [ ] Sau futures, query committed DB remaining, reservation count và winning request ID.
- [ ] Oracle derived từ initial capacity, không chỉ so hai outputs có thể cùng sai.
- [ ] Optimistic/deadlock/serialization errors có bounded retry toàn transaction.
- [ ] Không tiếp tục SQL trong transaction PostgreSQL đã abort vì unique error.
- [ ] Idempotency lưu request hash/result hoặc state rõ; không chỉ UNIQUE(request_id) rồi trả 500.
- [ ] Multi-instance/Redis lock/Kafka/scheduler test được tách theo resource boundary cần thử.
- [ ] Lease expiry có fencing/idempotency tại resource đích nếu cần.
- [ ] Kafka consumer inbox bảo vệ business effect khi message replay.
- [ ] Executor, JDBC pool, HTTP server và queue đều không tự gây starvation do harness.
- [ ] Tất cả barriers/futures/connections có deadline và teardown không rò tài nguyên.
- [ ] JUnit test method không mở transaction làm fixture HTTP server không thấy.
- [ ] Mỗi resourceId/requestId/eventId của test là synthetic và thuộc sở hữu test.
- [ ] Không TRUNCATE/drop database hay Kafka topic dùng chung.
- [ ] Spring TestContext cache/Testcontainers lifecycle, dynamic ports và readiness đúng.
- [ ] Test chạy parallel không dùng chung static latch/failpoint state.
- [ ] Logs/metrics phân biệt business conflict, DB conflict, timeout và pool exhaustion.
- [ ] Không log token, secret, real learner PII hoặc metric tag cardinality cao.
- [ ] Kết luận nêu rõ đã thử one-instance HTTP concurrency, DB invariant, multi-pod hay downstream effect đến đâu.

## Ghi nhớ

Kiểm thử nhiều requests cùng truy cập một tài nguyên bắt đầu từ **bất biến nghiệp vụ**, không phải từ việc chạy hai threads rồi hy vọng thấy race. Với một suất cuối, hai ý định khác nhau phải có **một request thành công, một request bị từ chối** và PostgreSQL đã commit **một reservation, remaining=0**. Dùng JUnit, Spring Boot RANDOM_PORT, PostgreSQL Testcontainers, barrier có deadline và query DB thật để xác nhận. Atomic conditional UPDATE, unique constraints, optimistic versioning, row locks và transaction isolation bảo vệ các loại invariant khác nhau; `synchronized` chỉ trong một JVM không thay bảo vệ database across pods. Retry cùng idempotency key, Kafka redelivery, Redis lease, executor saturation và cleanup mỗi thứ cần boundary riêng. Một integration test có giá trị phải chứng minh **điều xảy ra và giới hạn của bằng chứng ấy** trong CI.

