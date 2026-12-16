# Designing Scenarios Where Multiple Requests Access the Same Resource Concurrently

> **Chapter:** Concurrency and Resources  
> **Module:** `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` — learn how to design integration tests to verify real interactions across API, service, database, messaging, and external dependencies. This lesson uses JUnit, Spring TestContext, PostgreSQL Testcontainers, fixtures, transactions, and data isolation to protect business invariants when multiple concurrent requests contend for a single resource in CI.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish between concurrent requests, race conditions, lost updates, check-then-act, double booking, write skew, deadlocks, starvation, and pool exhaustion.
2. Design two or more real HTTP requests contending for a single resource using `CountDownLatch`/barriers with deadlines instead of relying on `Thread.sleep`.
3. Define an oracle based on **business invariants**: no overselling, no two owners of an exclusive slot, non-negative balance, and one logical command having only one effect.
4. Choose a consistency solution in PostgreSQL: **atomic conditional UPDATE**, unique/exclusion constraints, optimistic versioning, `SELECT FOR UPDATE`, transaction isolation, and full-transaction retry when needed.
5. Distinguish **two different business intents** competing with each other from **two retries of the same intent** via `Idempotency-Key`.
6. Write a Spring Boot `RANDOM_PORT` + JUnit + PostgreSQL Testcontainers integration test for two requests competing for the last seat, checking HTTP 201/409 and DB state after commit.
7. Design controlled overlap at two levels: HTTP controller entry and between SELECT/UPDATE inside a transaction; understand the evidence each level provides.
8. Recognize the impact of Hikari pool, server threads, executors, Redis leases, Kafka redelivery, and schedulers when concurrency extends beyond a single Java method.
9. Keep tests stable in CI using isolated UUID fixtures, timeouts, barrier cleanup, and avoiding misplaced test-level transactions.
10. Explicitly state the verified scope: single instance, database boundary, multi-node, messaging, or external providers.

## 1. Scenario: Two Learners Compete for the Last Seat

The learning platform has a live class with only **one seat** left. Two learners, A and B, both send:

```text
POST /seats/{seatId}/reservations
Idempotency-Key: <distinct-UUID-per-request>

body A: {"learnerSub":"learner-A"}
body B: {"learnerSub":"learner-B"}

Database before:
  seat_inventory[seatId].remaining = 1
  seat_reservations for seatId = 0
```

**Business invariants:**

- A and B are **two distinct business intents**, using two distinct request IDs.
- No more than one reservation can be committed for a single seat.
- One request receives `201 Created`; the other receives `409 Conflict` according to the API contract.
- After both requests complete, `remaining=0` and `COUNT(reservations)=1`.
- Never allow a committed state to have `remaining < 0`.
- If the losing transaction rolls back, there is no reservation or outbox event for the loser.
- A retry with the **same requestId** after a lost response belongs to **a different idempotency problem**, and does not necessarily require one 201 and one 409.

A test that invokes two requests sequentially:

```java
reserve(seatId, learnerA); // 201
reserve(seatId, learnerB); // 409
```

only checks sequential seat exhaustion. A concurrency bug can occur when both requests read one available seat **before either request commits its update**.

### 1.1. Incorrect Behavior: Check-Then-Act

```java
@Transactional
public void unsafeReserve(UUID seatId) {
    int remaining = jdbc.queryForObject(
        "SELECT remaining FROM seat_inventory WHERE seat_id=?",
        Integer.class, seatId);

    if (remaining > 0) {
        // Another request can interleave between read and write.
        jdbc.update("""
            UPDATE seat_inventory
            SET remaining = ?
            WHERE seat_id = ?
            """, remaining - 1, seatId);

        jdbc.update("INSERT INTO seat_reservations ...");
    }
}
```

Under `READ COMMITTED`, two transactions can both read `remaining=1` and then attempt to write `remaining=0` based on the stale value. PostgreSQL still uses row locks for UPDATE; however, SQL `SET remaining = 0` precomputed from stale data can write the same value after waiting for the lock, and both code paths still create a reservation.

```mermaid
sequenceDiagram
    participant A as Request A
    participant D as PostgreSQL
    participant B as Request B
    A->>D: SELECT remaining=1
    B->>D: SELECT remaining=1
    Note over A,B: Both assume a seat is available
    A->>D: UPDATE remaining=0
    A->>D: INSERT reservation A
    B->>D: UPDATE remaining=0
    B->>D: INSERT reservation B
    Note over D: Two reservations may commit erroneously
```

This is a **lost-update/check-then-act race**, not because the database “lacks transactions”, but because the business algorithm does not prevent two decisions from being based on the same stale state.

### 1.2. What to Know About a Good Race Test

- A race does not require A to always win or B to always win.
- Two Java threads starting close together **do not prove** SQL executed concurrently at a specific point.
- The test must observe **both HTTP outcomes and durable data after commit**, not just an exception.
- If there is a Kafka outbox, the event-emitting side effect must match the committed reservation.
- Running a test 1,000 times hoping to “catch a race” can assist with stress testing, but does not replace **a controlled barrier/failpoint**.

## 2. Three Layers of Evidence in Concurrency Testing

| Boundary | What to Prove | Reliable Evidence |
| --- | --- | --- |
| HTTP request | At least two requests actually pass through the controller and overlap | Two HTTP clients, server-side barrier, futures |
| DB transaction | Two operations contend for **the same row/invariant** | Real PostgreSQL, SQL row count, locks, version/constraint |
| Business result | No oversell, no duplicate effect | HTTP 201/409, committed rows, invariants, outbox |

A Mockito test calling a service twice can check policy, but **does not** prove transactions, sockets, connection pools, and database concurrency. A test with two JDBC transactions can check a database race, but has not yet tested exception mapping, HTTP routing, auth, Spring TestContext, or server thread behavior.

### 2.1. Contention Depends on Resource Identity

| Resource | Two Competing Requests | Invariant |
| --- | --- | --- |
| Seat quota | Same `seat_id`, remaining 1 | At most one reservation |
| Single-use coupon | Same `coupon_code` | One redemption |
| Username | Same `(tenant_id,normalized_username)` | Unique within tenant |
| Money account | Same `account_id` | Non-negative beyond overdraft policy |
| Doctor appointment | Two overlapping intervals | No double booking |
| Inventory | Same `(sku,warehouse_id)` | Does not exceed stock |
| Background job | Same `job_id` | No two workers commit the same attempt |
| Kafka consumer effect | Same `eventId` | One logical DB effect |
| Redis lease | Same lock key | No stale worker writes after a new lease |

If A and B use **two different seat IDs**, a test with “two requests at the same time” does not test contention on resource S at all. Conversely, if usernames are unique per tenant, two different tenants can validly share the same username; do not force system-wide uniqueness when the business does not require it.

## 3. PostgreSQL Solution: Atomic Conditional UPDATE

### 3.1. One SQL Statement Replaces Check-Then-Act

Replace:

```sql
SELECT remaining FROM seat_inventory WHERE seat_id = ?;
UPDATE seat_inventory
SET remaining = :previous_value_minus_1
WHERE seat_id = ?;
```

with:

```sql
UPDATE seat_inventory
SET remaining = remaining - 1
WHERE seat_id = ?
  AND remaining > 0;
```

A transaction checks `update count`:

- `1`: claimed one seat in this transaction.
- `0`: could not decrement because no seats remain **or** the resource does not exist; map 404/409 according to the contract.
- Exception: DB operation failed; must not be treated as a successful reservation.

With PostgreSQL `READ COMMITTED`, concurrent UPDATEs on the same row must coordinate via row locks. When transaction A updates and commits, transaction B evaluates the condition against the appropriate row version; if `remaining=0`, B updates 0 rows. This is a way to protect the **row-level capacity invariant**, and does not automatically guarantee all HTTP/Kafka side effects of the entire workflow.

### 3.2. Must Write the Reservation in the Same Transaction

```text
BEGIN
    UPDATE seat_inventory ... WHERE remaining > 0;
    IF rowsChanged == 0:
        THROW NoSeatAvailable

    INSERT INTO seat_reservations (...);
COMMIT

If INSERT fails -> ROLLBACK the UPDATE as well.
```

If decrement and INSERT are split into two independent transactions, a seat can be lost without a reservation. If `201` is returned before commit and the commit then fails, the client may receive a false success.

### 3.3. A CHECK Constraint Is Not Enough to Prevent Two Reservations

`CHECK(remaining >= 0)` keeps the database from storing negative numbers. However, a buggy algorithm can write `remaining=0` **twice** and INSERT two reservations. The constraint does not prevent this case because remaining is still 0. You need an atomic DB operation, locking, an appropriate unique constraint, or another model.

## 4. Optimistic Versioning

A row has `version`:

```sql
UPDATE seat_inventory
SET remaining = remaining - 1,
    version = version + 1
WHERE seat_id = ?
  AND version = ?
  AND remaining > 0;
```

If A and B both read version 7, only one update conditioned on version 7 will succeed. The losing request can reload/retry the entire operation; however, if 0 seats remain, it must still eventually return a conflict.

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

When JPA manages the entity and writes with version checking during flush/commit, a version mismatch is detected. However, JPQL bulk updates or arbitrary JDBC SQL can bypass `@Version` if a version guard is not added. Integration tests should observe **actual transaction commit/flush**; returning from repository `save()` does not prove commit.

### 4.2. Retrying an Optimistic Conflict Must Be Bounded

If a transaction encounters an optimistic conflict, the policy needs to:

- Retry **the whole transaction** with freshly re-read state.
- Use the same business idempotency key when retrying the same intent.
- Have a maximum number of attempts, a timeout, and appropriate backoff/jitter.
- Not blindly re-invoke payment/provider HTTP calls inside the transaction.
- Distinguish a conflict caused by genuine resource exhaustion from a transient version mismatch.

Retrying does not create additional capacity and must not turn every exception into a transient error.

## 5. Pessimistic Locking and Transaction Isolation

### 5.1. SELECT FOR UPDATE

```sql
BEGIN;
SELECT remaining
FROM seat_inventory
WHERE seat_id = ?
FOR UPDATE;

-- Hold the lock within the same transaction.
-- If remaining > 0:
UPDATE seat_inventory
SET remaining = remaining - 1
WHERE seat_id = ?;

INSERT INTO seat_reservations (...);
COMMIT;
```

Benefit: provides a critical section to read/check multiple conditions and update sequentially. Risks: long lock waits, occupied connection pool, and deadlocks if locking multiple rows in different orders. Do not keep a transaction open during slow remote HTTP provider calls.

### 5.2. NOWAIT and SKIP LOCKED Are Different

- `FOR UPDATE NOWAIT`: fails immediately if the row is locked.
- `FOR UPDATE SKIP LOCKED`: skips locked rows; suitable for claiming **any available job** in a queue.
- For “must book exact seat S”, `SKIP LOCKED` can cause logic to treat a busy row as non-existent/out of seats; do not use it indiscriminately.
- Lock timeout, retry, and error mapping are part of the contract, not just performance tuning.

### 5.3. Isolation Level

| Mode / Strategy | What to Understand | Test |
| --- | --- | --- |
| READ COMMITTED + read-then-write | Read/write race can occur | Gate after SELECT |
| READ COMMITTED + conditional UPDATE | Atomic row guard | 1 × 201, 1 × 409 |
| REPEATABLE READ on PostgreSQL | Snapshot; concurrent update can abort | Detect/retry whole transaction |
| SERIALIZABLE | PostgreSQL protects serializable execution via serialization failure | Test SQLSTATE 40001, bounded retry |
| Unique/exclusion constraint | Blocks persisted duplicate/overlap | Concurrent inserts |
| `SELECT FOR UPDATE` | Serializes critical section on locked rows | Test lock wait/timeout |

### 5.4. Write Skew Differs from Lost Update

An invariant involving two rows: “there is always at least one doctor on call”. Two transactions can both read that the other doctor is on call, and then each updates their own row to go off call. There is no direct row update conflict, yet the shared invariant is broken.

Protecting a single row with a conditional UPDATE does not fix multi-row write skew. It may require an aggregate lock, an appropriate constraint, SERIALIZABLE with retry, or a different state model. Tests must contend on the **actual invariant**, not just a single SQL row out of convenience.

### 5.5. synchronized Does Not Solve Multi-Pod Concurrency

`synchronized(this)` only protects a single Java object within a single JVM. Two Spring Boot pods, two service instances, or another consumer process can still update PostgreSQL concurrently. Authoritative resources in the DB should be protected by appropriate transactions/constraints/locks/versions or coordinators, not solely a Java monitor.

## 6. Idempotency: Distinguishing Retries from Competing Requests

### 6.1. Two Distinct Intents

```text
Request A: seat=S, learner=A, Idempotency-Key=KA
Request B: seat=S, learner=B, Idempotency-Key=KB
KA != KB

capacity=1
expected: one 201, one 409
```

### 6.2. Two Submissions of the Same Intent

```text
Request 1: seat=S, learner=A, Idempotency-Key=K
Request 2: seat=S, learner=A, Idempotency-Key=K

same business intent
expected: one logical reservation;
          result is replayed/looked up per contract.
```

If the API promises idempotency, a retry request with the same key can receive the same reservation back even though capacity is now 0. It does **not** necessarily have to receive 409 like a different business intent.

### 6.3. UNIQUE(request_id) Alone Does Not Define Response Replay

A unique constraint prevents duplicate rows, but does not yet solve:

- The second request may hit a SQL exception and return 500 if code does not map/reconcile it.
- A PostgreSQL transaction after a unique violation is usually marked aborted; you cannot simply catch and immediately SELECT within the same transaction.
- If capacity is decremented before INSERT, a unique conflict must roll back the decrement.
- Same idempotency key with a different payload must be detected via request hash/semantics.
- When the first request is still in-flight, the second request needs a wait/result policy.
- If the response is lost after commit, a retry needs to look up the durable result by key.

A complete design can record `idempotency_requests(request_id, request_hash, status, result)` with uniqueness and claiming; handle concurrency/timeouts and return the prior result according to the contract. In the last-seat test case, use **two different keys** so you do not accidentally conflate idempotency testing with oversell testing.

## 7. Integration Test Walkthrough: Real Schema and Service

### 7.1. PostgreSQL Migration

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

If this is an **exclusive slot with exactly one owner**, you can make `seat_id` unique. However, with an arbitrary capacity N, multiple reservations for the same `seat_id` are valid; adding `UNIQUE(seat_id)` would break the model. Tests must understand constraints that match the resource domain.

### 7.2. DTOs and Exception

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

### 7.3. Spring Transactional Service Using Atomic Update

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

**Explicit limitation:** This code protects concurrent **distinct requests** competing for capacity. It does not implement idempotent replay when the **same requestId** retries; a duplicate key can cause a SQL unique violation or conflict instead of returning the previous result. You must add the idempotency claim/result contract from Section 6. Do not claim this demo code solves all request retries.

### 7.4. Test Gate Before the Transaction

```java
interface RequestGate {
    void beforeReservation();
}

@Component
class NoopRequestGate implements RequestGate {
    @Override
    public void beforeReservation() {
        // Production path does not block requests.
    }
}
```

This hook helps the test synchronize **HTTP request arrival**, though it does not force two SQL UPDATEs to execute at the exact same instruction. A gate before the transaction avoids the case where one server thread already holds a connection while waiting for another thread that cannot acquire a connection.

### 7.5. REST Controller and HTTP 409 Mapping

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

The demo does not include authentication, authorization, Bean Validation, or rate limiting. In production, `learnerSub` **should not be trusted** merely because the client supplies it in the body; use authenticated principal/tenant ownership validation, and test security separately. For unauthenticated requests, block them before any business side effect.

## 8. Spring Boot RANDOM_PORT and PostgreSQL Testcontainers

### 8.1. Reference Build Dependencies

Java 17+, Spring Boot 3.1+, and Gradle Kotlin DSL:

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

Depending on the Flyway version, the project may require a separate PostgreSQL module. Tests need real migrations and a Spring-managed transaction manager, without mocking the repository.

### 8.2. A Gate Using a Latch with Timeout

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

At least **two HTTP server handler threads** and **two client workers** are needed for the gate to receive two arrivals. If using Netty/WebFlux, do not block the event loop with `CountDownLatch`; use appropriate non-blocking test coordination or move the critical section onto an independent scheduler. The setting `server.tomcat.threads.max=8` only applies to embedded Tomcat.

### 8.3. Integration Test Running Two Real HTTP Requests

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

        // Fixture is committed before server requests.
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

            // Both requests must pass through the controller
            // before we allow entry into the service.
            assertThat(gate.awaitBoth(
                Duration.ofSeconds(6))).isTrue();

            gate.releaseRequests();

            ResponseEntity<String> resultA =
                a.get(12, TimeUnit.SECONDS);
            ResponseEntity<String> resultB =
                b.get(12, TimeUnit.SECONDS);

            // Do not assume A always wins.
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
            // Do not leave threads holding the gate/connection after failure.
            gate.releaseRequests();

            clients.shutdown();
            if (!clients.awaitTermination(
                    12, TimeUnit.SECONDS)) {
                clients.shutdownNow();
            }

            // Clean up only the created fixture seatId.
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

### 8.4. Evidence and Limitations

This test proves:

- Two HTTP requests pass through the real controller on `RANDOM_PORT`, targeting the same resource ID.
- Controller threads hit the gate before the service transaction.
- Real Spring/JDBC/PostgreSQL handles the conditional UPDATE.
- Response statuses consist of one success and one out-of-seats conflict.
- SQL state after both futures complete has exactly one reservation and remaining equal to 0.
- Cleanup does not delete other CI resources.

**Not yet proven:** two concurrent SQL UPDATEs executing at the exact same instruction; concurrency across **two pods**; same idempotency key; Kafka/outbox; fairness; performance under heavy load; security/tenant ownership; recovery after DB/network timeout. Those require separate tests.

### 8.5. Why Not Use @Transactional on the Test?

If a JUnit test method opens a transaction and inserts a fixture without committing, the HTTP server handling requests on different threads and transactions **may not see the fixture**. The JUnit test thread's rollback also **does not roll back** server transactions that have already committed.

Therefore, the example uses JDBC to insert a committed fixture before the two HTTP requests and performs scoped cleanup after all requests finish. Do not use `TRUNCATE CASCADE` on a shared database to clean up tests.

## 9. Testing Post-Commit State and Avoiding False Greens

### 9.1. Do Not Stop at HTTP Status

A request can return `201` even if the service created a Java object and the database commit later failed, if the code returns a response too early or fires-and-forgets. The test needs to read committed data via an independent connection.

For the last seat, after both HTTP responses complete:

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

Expectation: `remaining=0`, count=1, request_id in set {A, B}. If there is an outbox:

```sql
SELECT COUNT(*)
FROM outbox_events
WHERE aggregate_id = :seat_id
  AND event_type = 'SeatReserved';
```

The expected count reflects **logical successful reservations**, emitting no event for the rolled-back request. If relay is asynchronous and the outbox has a uniqueness policy, also verify the event ID and consumer effect according to the test's boundary.

### 9.2. Do Not Merely Compare Two Copies That Are Both Wrong

If the application returns `remaining=0` in the response and stores `remaining=0` in the DB, yet has two reservation rows, comparing response against DB will still pass. The oracle **must derive from the initial capacity fixture**:

```text
initial capacity = 1
number of successful business claims <= 1
committed reservations = 1
remaining = initial capacity - committed reservations
```

In a model with cancellation/release, the calculation must account for reserved/released/confirmed states rather than ignoring event history and using a wrong formula.

### 9.3. Testing Both Success Path and Conflict Path Must Map Correctly

Case `remaining=1`:

| Outcome | HTTP | DB Effect | Notes |
| --- | --- | --- | --- |
| Winner | 201 | INSERT 1 reservation + decrement 1 | Commit in same transaction |
| Loser | 409 | No separate reservation, no decrement | No false event |
| Dependency failure | Per error contract | Rollback/UNKNOWN at proper boundary | Do not call it out-of-seats |
| Timeout after commit | Client may not know result | Requery via request ID | Do not retry with a new key |

`409` is not the only choice for every API; however, tests must follow the published contract. `429` is rate limiting and cannot substitute for an out-of-capacity error. A `500` caused by an unmapped SQL uniqueness error may cause the test to fail even if the database preserved the invariant, and requires fixing error mapping.

## 10. Reproducing Lost Updates with a Properly Placed Hook

### 10.1. Two Different Levels of Synchronization

**Level A:** A gate at the controller (Section 8) proves 2 HTTP handler threads reach the same boundary before the transaction. It does not force both to read the same DB snapshot.

**Level B:** Place a test-only hook after `SELECT remaining` and before SQL `UPDATE` in the unsafe implementation. Only when both transactions have read `1` is the gate released to let them proceed. Level B can reproduce a check-then-act race more deterministically.

### 10.2. Pseudocode of the Buggy Algorithm Used in the Test

```java
@Transactional
public void unsafeReserveWithProbe(UUID seatId) {
    int oldValue = jdbc.queryForObject(
        "SELECT remaining FROM seat_inventory WHERE seat_id=?",
        Integer.class, seatId);

    // In tests, latch waits until both transactions have executed SELECT.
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

**Do not deploy this algorithm in production.** It only illustrates the bug when two transactions make decisions based on the same stale state. Other database constraints may block a duplicate at INSERT; in that case, the test still demonstrates an effective line of defense, not that the race does not exist.

### 10.3. Pitfalls When the Gate Is Inside a DB Transaction

- Hikari pool size 1: request A holds a connection at the gate, B cannot acquire a connection to reach the gate; the test times out due to **harness starvation**.
- JUnit test thread holds an uncommitted fixture INSERT: requests do not see the row.
- Gate uses a static `CountDownLatch` shared across tests: a thread from another test may be counted as an arrival.
- One request fails before reaching the gate, leaving the other waiting forever if there is no deadline.
- If using Netty event-loop, blocking latches stall the loop; use non-blocking coordination.
- Requests can roll back when the test closes the context before futures complete.

At least 2 JDBC connections are needed for the two transactions if the gate sits after SELECT, plus a connection for the test observer if querying mid-flight.

### 10.4. Observing Row Locks and Isolation

When two requests contend for the same `UPDATE`, PostgreSQL can serialize row writes with locks. A hook placed right **after UPDATE but before commit** will hold the winning transaction's row lock; the second request may wait on the lock and never reach the hook. Do not place a gate requiring **both transactions to have finished UPDATE** on the same row—that may be impossible before the first transaction commits. Place hooks where **both can reach** (before the lock), or have one request hold the lock while the other observes lock wait.

## 11. Capacity 0, Capacity 2, and Idempotent Retry Cases

### 11.1. Minimum Test Suite by Input Capacity

| Fixture | Request A | Request B | HTTP Outcome | Final State |
| --- | --- | --- | --- | --- |
| `remaining=0` | Distinct | Distinct | 409 + 409 | remaining=0, count=0 |
| `remaining=1` | Distinct | Distinct | 201 + 409 | remaining=0, count=1 |
| `remaining=2` | Distinct | Distinct | 201 + 201 | remaining=0, count=2 |
| `remaining=3` | Distinct | Distinct | 201 + 201 | remaining=1, count=2 |

Each test uses its own seat ID and request IDs; do not share resources across cases running in parallel. Keep the same barrier pattern or helper factory instead of random `Thread.sleep`.

### 11.2. Two Requests with the Same Idempotency Key

This is a **different test** from two competing learners:

```text
Request A1: key=K, learner=A, seat=S
Request A2: key=K, learner=A, seat=S
Expected: one logical reservation for K.
           Responses replay same result or accepted status
           per stated idempotency contract.
```

A durable pattern:

1. Canonicalize the request body and compute `request_hash`.
2. Claim `K` in a durable idempotency table using uniqueness/atomic insert.
3. If the claim is new, perform capacity decrement + reservation + result in a transaction per policy.
4. If the claim already exists, compare `request_hash` and wait/query the committed result or return `IN_PROGRESS` status per contract.
5. When the key is the same but the body differs, return a clear conflict.
6. When the caller times out after commit, retrying with the same K finds the existing result instead of creating another reservation.

In PostgreSQL, if an INSERT violates a unique constraint inside a transaction, the transaction is usually marked failed. Do not catch the error and continue executing SELECTs in the same transaction while ignoring rollback/savepoints. You can use `INSERT ... ON CONFLICT DO NOTHING` and re-read state, or handle conflict/retry at a different transaction boundary.

### 11.3. Returning 409 on the Same Key Is Not Always Right

The sample service in Section 7 prioritizes illustrating **atomic capacity decrement** for two distinct keys. It may treat a same-key retry as out-of-seats and return 409, so it **does not satisfy** an idempotency replay contract. Before using in production, add durable idempotency handling and write a separate same-key test, rather than conflating the two concepts.

## 12. Optimistic Conflicts, Unique Constraints, and Serialization Failures

### 12.1. Do Not Retry Every SQL Exception

| Error | Retryable? | Why |
| --- | --- | --- |
| Optimistic version mismatch | Yes, bounded/reload state | State has changed |
| PostgreSQL serialization failure (SQLSTATE 40001) | Yes, retry **whole transaction** | Serial order protected by DB via abort |
| Deadlock victim (40P01) | Conditionally, retry transaction | Lock cycle detected by DB |
| Unique request ID conflict | Usually lookup/idempotency handling | Retrying with a new key may duplicate intent |
| CHECK violation | No unless input/business bug is fixed | Not transient |
| DB connection lost during COMMIT | Outcome may be UNKNOWN | Must reconcile by business key |
| Resource exhausted (capacity=0) | No reason for immediate retry | Business invariant forbids more seats |

If retrying an entire transaction, ensure no non-idempotent external payment/provider was called before rollback; a local DB rollback does not undo external side effects.

### 12.2. @Version Must Be Verified at Flush/Commit

JPA may only issue SQL at `flush()` or commit. A test that calls `repository.save(entity)` and asserts on the returned object is not enough to prove an optimistic conflict. Use two real transactions and verify:

- Both read the same version.
- One transaction commits the new state.
- The other transaction detects the version mismatch per policy.
- No two committed effects exceed capacity.
- If retried, requestId and body remain unchanged.

### 12.3. Constraints for Overlapping Time Slots

Two appointments `[09:00,09:30)` and `[09:15,09:45)` have different start times yet overlap. A unique constraint on `start_at` cannot prevent this. PostgreSQL can use exclusion constraints with range types/GiST or a domain-appropriate locking/serialization strategy.

Do not conclude from a test where “two requests with the same start_at are blocked” that all overlapping intervals are blocked. Tests need multiple patterns: equal, partial overlap, adjacent, boundary/timezone conversion.

## 13. Deadlocks: Two Transactions Locking Two Rows in Opposite Order

### 13.1. Scenario

```text
Transaction T1: lock Account A -> wait Account B
Transaction T2: lock Account B -> wait Account A
```

If each transaction holds its first lock and then waits for the second lock, PostgreSQL can detect a deadlock and abort one transaction. This is not “the database randomly breaking”, but a risk of **lock ordering**.

### 13.2. Reducing Deadlocks

- Choose a canonical lock order, e.g., smaller account ID first.
- Keep transactions short; do not call HTTP providers inside a critical section.
- Have `lock_timeout`/deadlock handling and bounded transaction retries.
- For money transfers, do not just check total balance; also check non-negativity, ledger entries, and transaction counts.
- Do not overlook statement/chunk ordering when using ORM batch updates that can reorder flushes.

### 13.3. Testing with Latches Instead of Sleep

A lock contention test needs:

1. T1 opens a transaction, locks row A, and signals `lockedA`.
2. T2 then tries to acquire the same lock, or locks B before A depending on the scenario.
3. Use a latch to confirm the lock-holding point; do not rely on `Thread.sleep`.
4. Set `lock_timeout` or a finite test-level deadline.
5. Check the error type/SQLSTATE and verify the transaction rolled back.
6. Release all latches, roll back/commit, and close connections in `finally`.

Do not create `CyclicBarrier(3)` and run only two executor threads; the third task will never be scheduled to pass through the barrier.

## 14. Connection Pools, Executors, and HTTP Servers Are Shared Resources

### 14.1. Hikari Connection Pool Exhaustion

For example, Hikari `maximumPoolSize=2`. Two requests hold JDBC connections in transactions waiting at a barrier; a third request cannot obtain a connection and may time out at `connectionTimeout`.

A pool exhaustion test should:

- Use a test profile with a fixed, explicitly documented pool size.
- Create two controlled transactions holding connections for a bounded duration.
- Have a third request arrive and assert bounded error/queue/fallback behavior.
- Release the two transactions in `finally`.
- Verify that requests recover after connections are returned.
- Measure Hikari active/idle/pending metrics, distinguishing a connection leak from legitimate saturation.

Do not set connection pool size to 1 in a test that requires **two transactions to hold connections simultaneously**; the test harness will lock itself up.

### 14.2. Executor Starvation

A 2-thread executor running three tasks all waiting on `CyclicBarrier(3)` will deadlock: the third task has no thread to start. Similarly, an HTTP server with 1 worker thread and a gate requiring two server handlers cannot complete. You must account for **the number of participants needing CPU/connections simultaneously**.

### 14.3. Netty/WebFlux Differs from Servlet Threads

In Spring MVC/Tomcat, a test-only blocking latch on a handler thread can be useful if thread count is sufficient and deadlines are bounded. However, in WebFlux, blocking the event loop with `CountDownLatch.await` can stall every request on that loop. Use appropriate non-blocking synchronization/Reactive `Mono`/test hooks, or offload blocking operations onto an appropriate worker scheduler.

### 14.4. Cancellation and Cleanup

If a JUnit assertion fails before releasing the gate, two server requests may hang and keep holding sockets/locks. Always:

- Release the barrier in `finally`.
- Await/cancel futures with a timeout.
- Shut down the executor and verify termination.
- Avoid deleting DB fixtures while requests are still writing to them.
- Do not leave leaked resources because an exception was masked during teardown.
- If the test fails because threads did not stop, report the cleanup/cancellation issue clearly rather than calling the business logic passing.

## 15. Multi-Instance: One JVM Does Not Represent the Cluster

### 15.1. Two Application Instances Sharing a Database

The test in Section 8 uses one server with multiple request threads. To test multiple pods:

1. Start two separate Spring Boot application instances/processes in a controlled test environment.
2. Point both to the **same PostgreSQL Testcontainers instance**.
3. Send request A to instance 1 and request B to instance 2.
4. Use a test coordinator that supports cross-instance coordination if needed, rather than relying on a single-JVM Java static latch.
5. Assert SQL invariants after commit.
6. Start/stop instances and clean up with proper ownership.

`synchronized` on a service does not help across instances; database conditional UPDATEs/constraints still protect persisted state regardless of where requests execute.

### 15.2. Distributed Leases Do Not Replace Transactional Guards

Worker A acquires a Redis lock with a 30s lease. A suffers a long GC pause, and the lease expires. B acquires a new lock and processes. A wakes up and still tries to write. If the target resource does not check ownership/version, both can commit side effects.

```text
Worker A: lease/fencing token 41
  -> pause, lease expires

Worker B: new token 42
  -> resource accepts write token 42

Worker A resumes with token 41
  -> resource MUST reject stale token 41
```

**A fencing token is only meaningful when the target resource verifies the token/version on write.** A client-side Redis lock does not automatically make PostgreSQL or an external provider reject a stale worker. Tests must inject a controlled pause/lease expiry and assert that stale writes are blocked at the actual resource.

### 15.3. Concurrent Schedulers

`@Scheduled` runs on every Spring instance with scheduling enabled; it is not automatically a global singleton. Two pods can claim the same job/row simultaneously.

Options: PostgreSQL `FOR UPDATE SKIP LOCKED`, distributed lock/lease, Quartz cluster persistent job store, Kubernetes CronJob policy, or idempotent job design. Tests must check claim/locking **and** business effects when a worker retries after a crash, since leases/acks do not guarantee exactly-once.

## 16. Kafka Consumers and Outbox Contending for Resources

A reservation transaction can write `SeatReserved` to a transactional outbox. A relay publishes to Kafka after commit, and a consumer updates entitlements:

```mermaid
flowchart LR
    A["Two concurrent HTTP requests"] --> S["ReservationService"]
    S --> P[("PostgreSQL:<br/>inventory + reservations + outbox")]
    P --> R["Outbox relay"]
    R --> K["Kafka"]
    K --> C["Entitlement consumer"]
    C --> D[("Entitlement DB:<br/>processed_events")]
```

### 16.1. Specific Issues of At-Least-Once Delivery

The relay can publish event E, receive broker ack, and then crash before `markPublished(E)`. On retry, Kafka may receive E twice. The consumer can commit a DB effect and crash before committing its offset, causing E to be redelivered.

To avoid duplicating entitlements:

```sql
CREATE TABLE processed_events (
    consumer_name VARCHAR(120) NOT NULL,
    event_id      UUID NOT NULL,
    processed_at  TIMESTAMPTZ NOT NULL
                  DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (consumer_name, event_id)
);
```

The consumer inserts the processed marker and updates the entitlement **in the same PostgreSQL transaction**, per the idempotency policy. If the transaction fails, both marker and effect roll back; if the DB committed and Kafka redelivers, the marker prevents duplicate application.

**Do not** assume Kafka tests are covered just because the HTTP winner/loser test passes. You need Kafka Testcontainers, dedicated consumer group/keys, and redelivery/offset behavior tests if that is the goal.

### 16.2. Per-Aggregate Event Ordering

Two updates to the same resource produce events with versions 7 and 8. A multi-worker outbox relay can publish out of order if claiming/retrying does not preserve ordering. The consumer needs an aggregate version/sequence guard so an older event does not overwrite a newer projection.

Using the aggregate ID as the Kafka key provides partition locality according to the current partitioner and partition count, but does not fix cases where the producer **appends out of order**.

## 17. Spring TestContext, Fixtures, and Transaction Boundaries

### 17.1. Test-Level @Transactional Does Not Roll Back Server Transactions

In `@SpringBootTest(webEnvironment=RANDOM_PORT)`, the JUnit test thread and HTTP server threads typically use **different transactions**. `@Transactional` on a JUnit method:

- Can keep the fixture uncommitted, preventing the controller from seeing the seat row.
- Does not roll back server-committed reservations after the test.
- Can cause assertions to read from a different snapshot/connection.
- Does not replace explicit cleanup when Kafka/async side effects exist.

Use committed JDBC setup before sending requests, then query and clean up after all requests finish.

### 17.2. Isolate All Resources per Test

- Distinct seat IDs, request IDs, and correlation IDs using synthetic UUIDs.
- Query/filter by resource ID; do not rely on full-table counts when tests run in parallel.
- If using Kafka, scope topic/group/event IDs or consumer filters.
- If using Redis, namespace lock keys by run.
- If using a shared database, do not `TRUNCATE`/`DROP` schemas belonging to other runners.
- Document which resources a test owns so cleanup follows proper FK order.
- If a failure probe holds mutable state, do not share it across parallel tests.
- Testcontainers startup readiness/migrations must finish; do not guess with sleep.

### 17.3. Spring Context Cache and Container Lifecycle

A `static @Container` per test class and Spring TestContext caching can have mismatched lifecycles. A cached DataSource can point to a container that already stopped after a class finishes. Use `@DirtiesContext(AFTER_CLASS)` or an explicitly managed shared container lifecycle; do not mask errors by increasing timeouts indefinitely.

## 18. Producing and Reading Concurrency Metrics Responsibly

| Metric | When Useful | What Not to Do |
| --- | --- | --- |
| HTTP in-flight requests | Measure actual concurrent requests | Attach requestId as a tag |
| Hikari active/idle/pending | Distinguish DB saturation/leaks | Rely on a single point-in-time snapshot |
| DB lock wait/timeout | Analyze blocking | Mistake test harness starvation for a DB deadlock |
| Reservation conflicts counter | Business conflict count | Merge conflicts with 500 database errors |
| Retry attempt counter | Check bounded retries | Fail to distinguish total attempts from retries |
| Outbox pending/oldest age | Recovery after Kafka outage | Treat outbox published as consumer done |
| Kafka consumer lag | Downstream eventual consistency | Use in place of business row assertions |
| Executor queue depth | Spot starvation/backpressure | Use sleep to wait for an empty queue |

Synthetic `seatId`/`requestId` values can appear in controlled structured logs/traces, but should **not** become high-cardinality metric labels; do not log real learner PII, bearer tokens, or payment secrets.

A meaningful CI report:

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

## 19. Comprehensive Test Matrix

| Case | Resource/Situation | How to Create Contention | Expectation |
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

Select cases based on business risk, rather than running all of them on every PR. A critical seat/inventory/payments boundary usually merits dedicated concurrency integration tests plus scheduled stress/chaos tests.

## 20. Exercise: Enrollment API and the Last Seat

### 20.1. Business Requirements

A course has `capacity=1`. Two learners A/B concurrently request enrollment. The API uses an idempotency key; committing an enrollment records an `EnrollmentConfirmed` outbox event. The Billing/Progress consumer may receive duplicate events.

Invariants:

- `activeEnrolled <= capacity`.
- `remaining + activeEnrolled == capacity` when there are no complex cancellation/hold states.
- Two requests with different keys competing for one seat: one succeeds, one conflicts.
- Retrying with the **same key** does not create a second enrollment.
- No event/outbox row for a rolled-back transaction.
- Consumer `processed_events` prevents duplicate application.
- Cancellation/expiry must return the seat at most once if the business allows it.
- Identity/tenant access rights are verified; never trust a learner ID from the request body.

### 20.2. Main Tasks

1. Write migrations for `course_capacity`, `enrollments`, `idempotency_requests`, and `outbox_events`.
2. Use `@Transactional` on a Spring-managed service and a conditional UPDATE to guard capacity.
3. Use PostgreSQL Testcontainers and HTTP `RANDOM_PORT`.
4. Use two `CompletableFuture` or `ExecutorService` workers to send requests with distinct keys.
5. Place a barrier at the server before the service, await two arrivals, and release.
6. Assert statuses independently of A/B ordering.
7. Query the DB after commit: remaining=0, one enrollment with the matching learner and requestId.
8. Add a failpoint after decrement before insert/outbox and verify capacity rollback.
9. Add same-key concurrent retries, storing request hash/result to return the right enrollment.
10. Use a two-transaction gate after SELECT to reproduce the unsafe algorithm.
11. Test version mismatch, lock wait, and bounded retry.
12. If deploying multiple pods, run two app instances sharing PostgreSQL.
13. Add an outbox relay with Kafka Testcontainers and an idempotent inbox consumer test.
14. Test response timeout after commit: retry with the same key, no double enrollment.
15. Log/record safe metric IDs, cleaning up only the fixtures created in the test.

### 20.3. Solution Outline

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

### 20.4. Self-Assessment Questions

1. Why does calling API A then B sequentially fail to test a race condition?
2. What does a barrier before the service prove, and what does it not prove?
3. Why should you not assert that A always wins?
4. How does a conditional UPDATE differ from check-then-act?
5. Why is `CHECK(remaining>=0)` insufficient to prevent two reservation rows?
6. Why must the decrement and INSERT be in the same transaction?
7. Does a unique constraint alone define the idempotent replay response?
8. Why can retrying with a new key cause overselling or double charging?
9. Does the test need to await both futures before cleanup?
10. Why does test-level `@Transactional` fail to roll back an HTTP server transaction?
11. How does Hikari pool size 1 affect a gate inside a transaction?
12. When should you use `FOR UPDATE NOWAIT` instead of waiting?
13. Is `SKIP LOCKED` suitable for a work queue or for booking a specific resource?
14. Do serializable conflicts retry automatically?
15. How does write skew differ from lost update?
16. Why must JPA `@Version` be verified at flush/commit?
17. Why is `synchronized` insufficient across two pods?
18. Why does a distributed lock lease need fencing?
19. How can Kafka redelivery create a duplicate effect after DB commit before offset ack?
20. Why must testing Kafka offsets use a real consumer/broker?
21. If both HTTP requests return 500 yet the DB is safe, what does the test conclude?
22. Is SQL row count alone enough to prove no oversell?
23. When is an exclusion constraint needed for appointments?
24. Why should metrics not attach each request UUID as a tag?
25. What does a single-instance test prove for a database shared across pods?

## 21. Checklist Before Adding a Concurrent Integration Test to CI

- [ ] Resource identity, ownership/tenant, and invariants are clearly defined.
- [ ] Two **distinct business intents** are used when testing overselling/contention.
- [ ] Same-key retries are tested separately per the idempotency contract.
- [ ] HTTP clients and server handler threads are sufficient for the barrier.
- [ ] Gate has a deadline, releases in `finally`, and does not unintentionally hold a JDBC connection.
- [ ] A pre-service barrier is not misrepresented as SQL-level overlap.
- [ ] If a post-SELECT gate is needed, the database pool has enough connections and proper test isolation.
- [ ] Real PostgreSQL Testcontainers/migrations/constraints are used, without mocking the repository when testing transaction races.
- [ ] Conditional UPDATE/unique/version/locking protects invariants at the DB boundary.
- [ ] Decrement, reservation, and outbox share the same transaction when required by the domain.
- [ ] Rollback tests confirm no dangling resource decrement or erroneous outbox row remains.
- [ ] API status codes are well-defined, without returning false 201s or leaking SQL details.
- [ ] Tests assert the `{201, 409}` multiset independently of request A/B scheduling.
- [ ] After futures complete, committed DB remaining, reservation count, and winning request ID are queried.
- [ ] The oracle derives from initial capacity rather than comparing two outputs that could both be wrong.
- [ ] Optimistic/deadlock/serialization errors have bounded full-transaction retries.
- [ ] No SQL continues inside a PostgreSQL transaction already aborted by a unique error.
- [ ] Idempotency stores request hash/result or clear state; not just `UNIQUE(request_id)` returning 500.
- [ ] Multi-instance/Redis lock/Kafka/scheduler tests are separated by the resource boundary under test.
- [ ] Lease expiry has fencing/idempotency at the target resource when required.
- [ ] Kafka consumer inbox protects business effects upon message replay.
- [ ] Executor, JDBC pool, HTTP server, and queues do not cause harness-induced starvation.
- [ ] All barriers/futures/connections have deadlines and leak-free teardown.
- [ ] JUnit test method does not open a transaction that hides the fixture from the HTTP server.
- [ ] Every test `resourceId`/`requestId`/`eventId` is synthetic and test-owned.
- [ ] Never `TRUNCATE`/`DROP` shared databases or Kafka topics.
- [ ] Spring TestContext cache/Testcontainers lifecycle, dynamic ports, and readiness are properly handled.
- [ ] Tests running in parallel do not share static latch/failpoint state.
- [ ] Logs/metrics distinguish business conflicts, DB conflicts, timeouts, and pool exhaustion.
- [ ] Do not log tokens, secrets, real learner PII, or high-cardinality metric tags.
- [ ] Conclusions explicitly state how far testing verified single-instance HTTP concurrency, DB invariants, multi-pod, or downstream effects.

## Key Takeaways

Testing multiple requests accessing the same resource concurrently starts from **business invariants**, not from spawning two threads and hoping to spot a race. For a last seat, two distinct intents must produce **one successful request, one rejected request**, and PostgreSQL must have committed **one reservation with remaining=0**. Use JUnit, Spring Boot `RANDOM_PORT`, PostgreSQL Testcontainers, barriers with deadlines, and real DB queries to verify. Atomic conditional UPDATEs, unique constraints, optimistic versioning, row locks, and transaction isolation protect different kinds of invariants; `synchronized` within one JVM does not replace database protection across pods. Retries with the same idempotency key, Kafka redelivery, Redis leases, executor saturation, and cleanup each require their own boundary. A valuable integration test proves **what happened and the limits of that evidence** in CI.
