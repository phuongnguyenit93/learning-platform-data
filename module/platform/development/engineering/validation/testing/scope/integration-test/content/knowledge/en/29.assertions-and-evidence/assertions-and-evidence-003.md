# Verifying No Unexpected Messages, Records, or Calls Were Emitted

## 1. Why Is Proving "Nothing Happened" Difficult in Integration Tests?

A learner submits an enrollment request for a closed course. The API must return a business error, create no enrollment, emit no `EnrollmentCreated` event, make no payment service call, and send no email. At first glance, testing this seems to require only asserting the HTTP status code and verifying a database row count of 0.

In a real system, however, several boundaries can easily make that conclusion wrong:

- The API returns `409` or `403` immediately while an asynchronous worker is still processing an already-queued message.
- The request's transaction rolls back, yet an outbound HTTP call already occurred **before rollback**.
- The producer sent a Kafka message and the consumer processed it very quickly, so checking an empty queue fails to detect that the message ever existed.
- The test queries a table using a stale transaction/snapshot and misses a row committed by another thread.
- The test asserts "no message" right after the request, before the outbox publisher has had time to run.
- Two tests share a topic, queue, or WireMock; the request journal is reset or another test's consumer takes the message.
- A mock is verified with `never()`, yet the real service calls through a different unmocked HTTP client/bean.
- A retry from an earlier request runs after the test finishes and creates a side effect the test never observed.

These discrepancies lead to **false positives**: the test passes even though the system produced a forbidden side effect. Conversely, data from another test can make counts non-zero and cause **false negatives**.

This lesson belongs to the **Assertions and Evidence** chapter in the **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST** module. The module focuses on designing integration tests that verify real interactions among APIs, services, databases, messaging, and external dependencies. We use JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation to build trustworthy checks in CI.

The core focus is one skill: **proving no out-of-scope side effect was generated using sufficiently strong evidence**, rather than taking a premature snapshot of state.

### Learning Outcomes

After this lesson, you will be able to:

1. Define a negative assertion with clear **subject, prohibited action, observation window, and completion boundary**.
2. Distinguish "no final record exists" from "no write operation was ever attempted".
3. Verify no row/outbox event was generated using independent transactions, scoped queries, and worker completion confirmation.
4. Verify no unexpected Kafka/RabbitMQ message was emitted without confusing an empty queue with "never published".
5. Verify no outbound HTTP dependency call was made via the WireMock request journal while catching misconfigured stubs or routing.
6. Know when to use Mockito `verifyNoInteractions` and when to test against a real dependency boundary.
7. Design positive controls, failure injection, idempotency, and concurrency tests to prevent false positives in CI.
8. Write traceable evidence reports: `runId`, `requestId`, `eventId`, HTTP attempts, DB state, and traces/logs.

## 2. A Negative Assertion Is a Scoped Statement, Not an Infinite Truth

Stating "no message" is not enough to form a testable requirement. A verifiable claim must specify:

- **Subject:** which request, transaction, job, tenant, business key, or run ID?
- **Prohibited action:** row insert, event publish, HTTP POST, file write, or cache mutation?
- **Observation target:** which table, topic/partition, exchange/queue, or dependency endpoint?
- **Start point:** right before the trigger, after baseline, after listener attachment, or after commit?
- **End point:** API response, terminal job status, outbox drained, consumer barrier, or observation deadline expired?
- **Durability level to prove:** no committed side effect, or no attempt at all including rolled-back attempts?
- **Evidence:** independent query, append-only log, broker probe, request journal, metric, or trace?

Example testable contract:

> When an enrollment request carrying `operationId=op-42` is rejected because the course is closed, after all processing belonging to this operation reaches a terminal state, no committed enrollment exists, no `EnrollmentCreated` outbox event exists, no `EnrollmentCreated` event carrying `operationId=op-42` exists on the business topic, and no HTTP POST to the payment service exists for that operation.

This statement differs from "within the next 100 ms, the queue is empty". It specifies the data and causal scope. One cannot prove that **never in the future** will a side effect happen using a finite observation. What can be proven is that the system crossed a reliable completion boundary and no forbidden side effect occurred **within the declared scope**.

### Observation Window and Completion Boundary

```mermaid
flowchart LR
    A["Fixture/observer ready"] --> B["Trigger request"]
    B --> C["API response"]
    C --> D["Async retry / outbox / worker"]
    D --> E["Terminal state / watermark"]
    E --> F["Negative assertions"]
    F --> G["Recovery/cleanup"]
```

If an event can be emitted at step D, checking at step C is **too early**. If a job can schedule a retry minutes later, a 500 ms wait window does not guarantee the side effect won't happen later. The completion boundary must reflect the **processing and retry contract**, not just a desire to finish the test fast.

## 3. Three Forms of "Absence" Evidence

| Claim to prove | Right observation | What remains unproven |
| --- | --- | --- |
| **No bad durable state** | Final database query by business key, after commit | A rolled-back INSERT may still have been attempted |
| **No dependency call** | Request journal/recording proxy or outbound audit by operation ID | Unproven if client uses another path or journal was reset |
| **No message published** | Producer/outbox audit + consumer/probe with proper coverage, after barrier | An empty queue does not prove the producer never sent |

Add one crucial case: **no duplicate business effect**. With Kafka at-least-once, a message may be delivered twice while the consumer creates only one row. When the contract is an exactly-once **business outcome**, do not assert "broker delivers only once" if the system does not guarantee that.

Distinguish:

- *Attempt:* code tried to write the DB or send HTTP.
- *Committed effect:* transaction succeeded and durable state exists.
- *Published event:* broker accepted the message or producer committed transaction per contract.
- *Delivered message:* consumer received the delivery.
- *Applied effect:* consumer updated DB/storage.
- *Observed effect:* test actually observed the result.

A `rollback` removes committed effects but **does not unsend an already-sent HTTP request**. A producer `ack` does not mean the consumer has applied the effect.

## 4. Structure of a Reliable Assertion: Positive Control + Negative Oracle + Completion Evidence

A strong negative assertion has three parts:

1. **Positive control:** proves the observation boundary is working. For example, WireMock receives a healthy request through the same gateway, a DB query sees a committed fixture, or a Kafka test observer sees a marker.
2. **Negative oracle:** checks the exact prohibited side effect by `operationId` or business key.
3. **Completion evidence:** proves the request/worker/retry belonging to the operation finished or passed the watermark where any prior side effects would certainly be observed.

```mermaid
flowchart TD
    H["Hypothesis: rejected enrollment causes no side effect"] --> P["Positive control"]
    P --> V{"Observer working?"}
    V -->|No| X["Setup failure: cannot conclude"]
    V -->|Yes| T["Trigger rejected request"]
    T --> C["Await completion/appropriate barrier"]
    C --> N["Query DB + broker journal + HTTP journal"]
    N --> Q{"Prohibited side effects = 0?"}
    Q -->|Yes| O["PASS within defined scope"]
    Q -->|No| F["FAIL + evidence IDs"]
```

If the positive control fails, "not seeing any message" might merely prove the consumer probe subscribed to the wrong topic. In that case the test must fail or mark the setup invalid; never report green.

### Scope Matrix

| Operation | DB enrollment | Outbox `EnrollmentCreated` | Kafka message | Payment POST |
| --- | --- | --- | --- | --- |
| Valid enrollment | 1 | 1 | 1 logical event (if contracted) | Per payment workflow |
| Closed course | 0 | 0 | 0 | 0 |
| Unauthorized user | 0 | 0 | 0 | 0 |
| Duplicate request same idempotency key | Total stays 1 | Total stays 1 | No new event | No extra call if policy requires |
| Invalid input | 0 | 0 | 0 | 0 |

Do not assume HTTP status determines every cell. An API may return `202 Accepted` for an async command and later transition the job to `REJECTED`; tests must follow the actual **business contract**.

## 5. Isolating Test Identity So Zero Counts Mean Something

If a test uses `studentId="demo"`, `courseId="java"` across multiple CI shards, the DB may already contain data from another test. A query like `SELECT COUNT(*) FROM enrollments` is meaningless for proving an operation created no row.

Assign unique metadata:

```java
import java.util.UUID;

String runId = "it-" + UUID.randomUUID();
String tenantId = "tenant-" + runId;
String studentId = "student-" + runId;
String courseId = "course-" + runId;
String operationId = "enroll-" + UUID.randomUUID();
String eventId = UUID.randomUUID().toString();
```

At each boundary, metadata must reach the right observable object:

- DB: store queryable `tenant_id`, `operation_id`, or business key.
- Outbox: preserve `aggregate_id`, `event_id`, and correlation/business ID.
- Message: payload/headers carry operation ID or event ID, not relying on request thread-locals once a worker switches threads.
- Downstream HTTP: correlation ID or idempotency key if allowed by contract.
- Storage: prefix/object key tagged with run/job ID.

**Do not turn test IDs into authorization proof.** Tenant ownership must be enforced by real policy; correlation IDs only aid isolation and reconciliation. Where data is sensitive, reports retain only safe identifiers without access tokens.

### Make Ownership Explicit

Fixture A must only be created, modified, and cleaned up by test A. When sharing a `PostgreSQLContainer` or `KafkaContainer`, do not `TRUNCATE` tables, delete topics, call `resetAll()` on WireMock, `flushAll()` caches, or stop containers while other tests are using them.

## 6. Database: "No Row" Must Be Checked After Commit

For the DB, there are two distinct questions:

1. **Final state:** does a committed row exist for the rejected operation?
2. **Operation history:** was a row ever INSERTed and later rolled back or deleted?

The first question is answered by querying from an independent transaction/connection. The second requires audit logs, change data capture, triggers/audit tables, or dedicated instrumentation; final row counts cannot answer it.

Example SQL for durable state:

```sql
SELECT COUNT(*)
FROM enrollments
WHERE tenant_id = :tenant_id
  AND student_id = :student_id
  AND course_id = :course_id;

SELECT COUNT(*)
FROM outbox_events
WHERE tenant_id = :tenant_id
  AND operation_id = :operation_id
  AND event_type = 'EnrollmentCreated';
```

If the outbox event does not store `operation_id`, map from the business aggregate/event payload per the real schema. Do not invent nonexistent filters; define schema/test data so the oracle is accurate.

### Independent Connections Matter More Than Annotations

`@Transactional` on a test method only covers the transaction opened by Spring TestContext on the **test execution thread**. An HTTP controller or `@Async` worker normally runs on a different thread and opens its own transaction. They may not see uncommitted fixtures, and a test-thread rollback does not undo side effects committed on another thread.

Therefore HTTP/worker tests should:

1. Create and commit fixtures before sending the request.
2. Trigger the real API or real worker.
3. Wait for the appropriate processing boundary.
4. Query from a new transaction or JDBC connection that sees committed data.
5. Clean up by the test's own IDs after all background tasks finish.

### Example Negative DB Oracle with JDBC

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.Map;
import org.springframework.jdbc.core.namedparam.NamedParameterJdbcTemplate;

static long countForbiddenEnrollments(
        NamedParameterJdbcTemplate jdbc,
        String tenantId, String studentId, String courseId) {

    String sql = """
        SELECT COUNT(*)
        FROM enrollments
        WHERE tenant_id = :tenantId
          AND student_id = :studentId
          AND course_id = :courseId
        """;

    Long count = jdbc.queryForObject(sql,
            Map.of("tenantId", tenantId,
                   "studentId", studentId,
                   "courseId", courseId), Long.class);
    return count == null ? 0L : count;
}
```

This function only returns a DB snapshot. **Do not** call it once right after submitting an async job and conclude the job will never write a row. Completion evidence must precede the assertion.

## 7. Distinguish Clean Rollback from "Never Attempted to Write"

Transaction example:

```mermaid
sequenceDiagram
    participant API as Enrollment service
    participant DB as PostgreSQL
    participant PAY as Payment HTTP
    participant OUT as Outbox

    API->>DB: INSERT enrollment (uncommitted)
    API->>PAY: POST /charge
    PAY-->>API: 200 OK
    API->>DB: ROLLBACK due to other error
    Note over DB: No committed row remains
    Note over PAY: Payment call still occurred
    API-->>OUT: No outbox row
```

If the requirement is "do not charge when enrollment rolls back", a DB query returning 0 is **not enough**. You must verify **no payment POST occurred** or proper compensation happened per contract. If the business flow calls a dependency before commit, a saga/compensation or intermediate state may be required; the test must reflect that contract.

To verify **no INSERT was ever attempted**, use SQL recording/proxying or test instrumentation at the repository/connection layer. SQL logs can help diagnose, but should not be the sole oracle when logging may be incomplete or sampled.

## 8. Combining Terminal State and Negative Assertions

When a service creates a job and a worker processes it asynchronously, only after the job reaches `REJECTED` or `FAILED` per business policy can you check for absence of corresponding side effects.

Awaitility example:

```java
import static org.awaitility.Awaitility.await;
import static org.junit.jupiter.api.Assertions.*;

import java.time.Duration;

await()
    .atMost(Duration.ofSeconds(10))
    .untilAsserted(() -> {
        JobRecord job = jobRepository.findById(jobId).orElseThrow();
        assertEquals("REJECTED", job.getStatus());
    });

// Contract assumption: REJECTED is committed only after
// all related side effects and retries have stopped or been compensated.
assertEquals(0L, countForbiddenEnrollments(
        jdbc, tenantId, studentId, courseId));

assertEquals(0L,
        outboxRepository.countCreatedEventsFor(operationId));
```

`JobRecord`/repository are types from the illustrative application. The critical condition is in the comment: **the terminal status must be a reliable completion milestone**. If code sets `REJECTED` first and still dispatches an email on another thread, asserting after status can still be premature. You then need an outbox/worker barrier, task accounting, or another completion-reflecting state.

### A Dangerous Anti-Pattern with Awaitility

```java
// WRONG: predicate is true initially so the test finishes immediately.
await().atMost(Duration.ofSeconds(5))
       .untilAsserted(() -> assertEquals(0L, repository.countByOperationId(opId)));
```

This does not "wait 5 seconds to prove no row exists". Because the count is 0 at the start, Awaitility finishes immediately. The worker can still create the row afterward.

If the contract only requires confirming **no row within a continuous observation window**, you can use:

```java
// ONLY finite continuous observation; does not prove it will never appear.
await()
    .during(Duration.ofMillis(700))
    .atMost(Duration.ofSeconds(3))
    .pollInterval(Duration.ofMillis(50))
    .untilAsserted(() ->
            assertEquals(0L, repository.countByOperationId(opId)));
```

Limitations remain: polling can miss a row inserted and deleted between two polls. For "never occurred" invariants, you need event/audit instrumentation or a combination of barriers + durable state.

## 9. Outbox: No Emitted Message Starts with the Event Record

In a transactional outbox architecture, the typical flow is:

```text
HTTP request
  -> validate conditions and permissions
  -> DB transaction
       -> INSERT enrollment
       -> INSERT outbox event
     COMMIT
  -> publisher polls outbox
  -> publish to Kafka/RabbitMQ
  -> consumer processes
```

If a request is rejected before the transaction succeeds, a high-value negative assertion is **no matching `EnrollmentCreated` outbox event**. Be careful, however, if the publisher has another path or events are sent directly outside the outbox.

For tests using a real outbox:

- Ensure the request/transaction finished; if workers exist, enforce retry/terminal boundaries.
- Query the outbox by `operationId` or uniquely identified `aggregateId`.
- If the publisher deletes outbox rows after publishing, an empty outbox table **does not prove the event was never published**. In that case, use audit/outbox history or broker observation.
- If outbox events transition from `PENDING` to `PUBLISHED`, query **all statuses** if the contract checks that no event was ever created.
- Never run `DELETE FROM outbox_events` in cleanup on a shared DB.

### Weak vs. Better Queries

```sql
-- Weak: publisher may already have deleted sent events.
SELECT COUNT(*) FROM outbox_events WHERE status = 'PENDING';

-- Better for "no event for this operation",
-- but only when the outbox retains history long enough per contract.
SELECT COUNT(*) FROM outbox_events
WHERE operation_id = :operation_id
  AND event_type = 'EnrollmentCreated';
```

If the schema only keeps pending rows, add observation at the producer/broker instead of claiming the second query is always sufficient.

## 10. Kafka: Why an Empty Topic/Consumer Does Not Prove "Not Published"

Kafka stores records in partition logs; consumers read by offset and group. A consumer might receive no message because:

- It was not assigned the partition containing the event.
- It started at the end of the log and skipped records published before subscribing.
- It shared a group with another consumer, splitting partitions.
- It filtered event types or headers wrongly.
- It was not ready when the test started.
- The producer failed/hasn't flushed yet, or another retry will publish later.
- The test used the wrong topic or mismatched container endpoint.
- The record was published, but the test consumer polled for too short a window.

Therefore, **no record in a collector** is meaningful only if the collector has proper coverage and read past the target window.

### Steps for Controlled Kafka Observation

1. Create a test-owned topic/namespace, or use clear event IDs and partitioning strategy.
2. Prepare an observer independent of the business consumer, attached to all relevant partitions.
3. Verify the observer received assignment/seeked to the right start offset **before the trigger**.
4. Run a positive control: a valid marker/test event is observed by the observer.
5. Trigger the rejected operation.
6. Wait for API, outbox, and producer/retries to reach the contract completion point.
7. Use a valid marker/watermark or offset boundary to confirm the observer read all records up to that point.
8. Filter events by `operationId`/`eventType`, asserting no prohibited type is present.
9. Clean up the observer, test-owned group/topic, and fixtures.

### Markers Are Not "Magic"

If the test producer sends a marker to the **same partition after the operation**, under appropriate producer ordering and settings, the observer reading the marker confirms it read records appended **before the marker** on that partition. However, a marker does **not** prove:

- Records on other partitions were read.
- Another producer won't publish an event later than the marker.
- Scheduled retries after the marker won't emit an event.
- The business consumer committed all side effects.

With multiple partitions/producers or asynchronous retries, you need per-partition watermarks and upstream completion boundaries, or a dedicated single-topic test with reliable producer auditing.

### Two Properties to Separate

- **Did not publish `EnrollmentCreated` for a failed request:** requires producer/outbox/broker auditing.
- **Consumer did not apply an unexpected effect:** requires querying the target database after consumer completion.

A system might publish a bad message that the consumer happens to ignore; an empty target DB row **does not** prove the producer behaved properly.

## 11. Kafka Testcontainers: Testing a Real Broker While Keeping Scope Right

An integration test can use Kafka Testcontainers to verify serializers, headers, producers, listeners, and transaction boundaries. Layout:

```text
JUnit + SpringBootTest
  + PostgreSQLContainer:
      enrollment row, outbox, projection
  + Kafka container:
      namespaced topic
  + Real Spring producer:
      publishes from outbox
  + Observer:
      dedicated consumer/group, aware of partitions and offsets
  + Application consumer:
      updates projection
```

The oracle should include:

| Test case | Evidence |
| --- | --- |
| Valid request | Enrollment/outbox exist, observer sees exact event ID, consumer creates projection |
| Rejected request | No durable enrollment, no outbox event of that type, observer sees no event past barrier |
| Retry after transient fault | Stable logical event ID; no duplicate business effect |
| Two parallel tenants | Observer filters strictly by tenant + operation ID; DB does not mix rows |
| Consumer reconnect | No lost or duplicated business outcome beyond policy |

You do **not** have to start a new Kafka container for every negative assertion. A shared suite container works fine when tests use separate topics/groups/event IDs and do not reset offsets or delete each other's topics. Conversely, one test stopping a shared broker to prove "no message" can cause the whole suite to falsely pass because the producer can no longer publish.

### When to Use Auditing Instead of Polling

If the requirement guarantees "zero publish attempts" for an operation, a Kafka consumer might not see an attempt rejected by the broker. Use a producer interceptor/audit/test seam at the publish layer. If the requirement is "no record accepted by the broker", an observer reading the log fits better. Name tests to reflect the exact level.

## 12. RabbitMQ: Zero Queue Depth Does Not Prove Nothing Was Sent

RabbitMQ involves routing, exchanges, bindings, queues, acks, and competing consumers. An empty queue can result from:

- No message was published.
- A consumer already received and acked the message.
- The message expired or was dead-lettered.
- The routing key did not match the queue.
- Auto-delete queue or another test purged it.
- The message was delivered to a competing consumer.

To verify "no unexpected event published":

1. Use the exchange/routing defined in the contract.
2. Create an **independent audit queue** with the proper binding before triggering, or instrument the publisher.
3. Ensure no other consumer consumes from the audit queue.
4. Positive control proves the binding and observer work.
5. Wait for publisher/retries to complete.
6. Observe messages by `operationId`, event type, and defined finite window.
7. Do not conclude from `messageCount=0` on the business queue while a consumer is active.

In RabbitMQ, seeing no message in an audit queue still does not prove an event wasn't published if the audit binding is wrong, the exchange has another route, or the message has a very short TTL. Cross-check topology/routes/headers and place probes accurately.

### Testing Dead-Letters

A rejected event may validly be published to a DLT/DLQ under the **error contract**; that is not necessarily an "unexpected message". Negative assertions must name the prohibited type—e.g., "no successful `EnrollmentCreated`", while `EnrollmentRejected` or failure audit events may be valid. Asserting `all messages = 0` is often too broad and wrong.

## 13. WireMock: Checking No Outbound HTTP Call via Request Journal

In an integration test using a stubbed HTTP dependency, WireMock records incoming requests. For a test verifying payment rejection has no HTTP POST to `/payments`:

```java
import static com.github.tomakehurst.wiremock.client.WireMock.*;

void assertNoPaymentCall(
        com.github.tomakehurst.wiremock.WireMockServer payments,
        String operationId) {

    payments.verify(0, postRequestedFor(urlEqualTo("/payments"))
            .withHeader("X-Operation-Id", equalTo(operationId)));
}
```

Preconditions:

- The real client is configured with `payments.baseUrl()`, not calling an external environment.
- The `X-Operation-Id` header is actually forwarded per contract; if the code forgets the header, verify can pass **even while calling payment**.
- The journal was not reset between trigger and assert.
- No background retries are still pending.
- `WireMockServer` is owned by the test or requests are filtered by `operationId` to prevent interference.

### Two Verify Checks to Avoid Missing Calls When Correlation Headers Drop

```java
payments.verify(0, postRequestedFor(urlEqualTo("/payments"))
        .withHeader("X-Operation-Id", equalTo(operationId)));

// On a server COMPLETELY owned by this test, check more broadly:
payments.verify(0, postRequestedFor(urlEqualTo("/payments")));
```

The second check is stronger if the server belongs solely to one test and no other valid payment requests occur; on a shared server, it can cause false negatives because other tests call it. Choose between them based on **ownership and contract**, not mechanically.

### Positive Control for Correct Routing

Before testing negative scenarios, run one healthy request to the same WireMock to prove the client points to the right stub. Use the same client bean and `GET /health` or an allowed operation, then verify the journal saw the request. Calling WireMock directly with a test HTTP client only proves WireMock works, **not that the application gateway is configured to use WireMock**.

A reliable observation test has at least one positive scenario flowing through **the same application HTTP client/gateway**.

## 14. SpringBootTest Example: Rejected Response, 0 DB Rows, and 0 HTTP Calls

This is a practical skeleton with Java 17+, Spring Boot 3.x, JUnit Jupiter, PostgreSQL/JDBC, and WireMock. Types like `EnrollmentRequest`, `EnrollmentController`, and security fixtures are **components of the illustrative app**, not built-in Spring APIs.

```java
import static com.github.tomakehurst.wiremock.client.WireMock.*;
import static com.github.tomakehurst.wiremock.core.WireMockConfiguration.options;
import static org.junit.jupiter.api.Assertions.*;

import java.util.Map;
import java.util.UUID;

import com.github.tomakehurst.wiremock.WireMockServer;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.parallel.Execution;
import org.junit.jupiter.api.parallel.ExecutionMode;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.http.*;
import org.springframework.jdbc.core.namedparam.NamedParameterJdbcTemplate;
import org.springframework.test.annotation.DirtiesContext;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;

@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@Execution(ExecutionMode.SAME_THREAD)
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_CLASS)
class ForbiddenEnrollmentIT {

    static final WireMockServer payments =
            new WireMockServer(options().dynamicPort());

    static {
        payments.start();
    }

    @DynamicPropertySource
    static void downstream(DynamicPropertyRegistry registry) {
        registry.add("app.payments.base-url", payments::baseUrl);
    }

    @Autowired TestRestTemplate http;
    @Autowired NamedParameterJdbcTemplate jdbc;

    @BeforeEach
    void resetOwnedJournal() {
        payments.resetAll(); // Only this class owns this server.
    }

    @AfterAll
    static void stop() {
        payments.stop();
    }

    @Test
    void rejectedEnrollmentHasNoDurableWriteAndNoPaymentCall() {
        String suffix = UUID.randomUUID().toString();
        String tenantId = "t-" + suffix;
        String studentId = "s-" + suffix;
        String courseId = "c-" + suffix;
        String operationId = "op-" + suffix;

        // App-specific helper: create and COMMIT fixture,
        // including closed course and principal allowed to call API.
        // createCommittedClosedCourseFixture(...);

        HttpHeaders headers = new HttpHeaders();
        headers.set("X-Operation-Id", operationId);
        // Attach real test credential accepted by app;
        // @WithMockUser on test thread DOES NOT authenticate HTTP requests.
        headers.setContentType(MediaType.APPLICATION_JSON);

        var request = Map.of("tenantId", tenantId,
                             "studentId", studentId,
                             "courseId", courseId);

        ResponseEntity<String> result =
                http.exchange("/enrollments", HttpMethod.POST,
                    new HttpEntity<>(request, headers), String.class);

        assertEquals(HttpStatus.CONFLICT, result.getStatusCode());

        Long enrollments = jdbc.queryForObject("""
                SELECT COUNT(*) FROM enrollments
                WHERE tenant_id = :tenant
                  AND student_id = :student
                  AND course_id = :course
                """,
                Map.of("tenant", tenantId,
                       "student", studentId,
                       "course", courseId), Long.class);

        Long createdEvents = jdbc.queryForObject("""
                SELECT COUNT(*) FROM outbox_events
                WHERE operation_id = :operation
                  AND event_type = 'EnrollmentCreated'
                """,
                Map.of("operation", operationId), Long.class);

        assertEquals(0L, enrollments);
        assertEquals(0L, createdEvents);

        payments.verify(0, postRequestedFor(urlEqualTo("/payments")));
    }
}
```

**Limitations of the example:** The code above is an illustrative skeleton and cannot run standalone without controllers, schemas, fixtures, and security test setup. In a real app, you must:

- Create and **commit** the closed-course fixture before calling the API.
- Use a valid test token/identity or app-supported test auth config; `@WithMockUser` on the test thread does not automatically authenticate requests sent via `TestRestTemplate`.
- Use a real test DB container wired to Spring DataSource.
- Ensure `409` reflects the real business contract, not `401` due to missing credentials.
- If retries/workers exist for the operation, wait for the **processing completion milestone** before asserting zeros.
- Clean up fixtures by exact ID after all background tasks finish.
- If the outbox publisher deletes published events, supplement `outbox_events` queries with an audit/broker observer.

The focus here is the oracle structure: **HTTP result + durable DB state + outbound HTTP journal**, rather than a single `assertEquals(0, count)`.

## 15. Where `Mockito.verifyNoInteractions` Helps and Where It Falls Short

In unit/component tests, Mockito can be used:

```java
import static org.mockito.Mockito.*;

@Test
void invalidInputNeverCallsPaymentGateway() {
    PaymentGateway paymentGateway = mock(PaymentGateway.class);
    EnrollmentService service =
            new EnrollmentService(paymentGateway /* and other dependencies */);

    assertThrows(ValidationException.class,
            () -> service.enroll(invalidRequest()));

    verifyNoInteractions(paymentGateway);
}
```

This code is **illustrative pseudocode**, as constructors and helper/domain classes depend on the app. It helps verify that logic stopped before the adapter. However:

- `verifyNoInteractions` only sees calls going through that exact mock instance.
- If the real Spring service uses a different bean, another HTTP client, or self-invocation, verify can pass falsely.
- Mocks do not prove request serialization, DNS/connections, or whether the external API received anything.
- With async callbacks, verifying right after a sync method can be premature.
- `verifyNoMoreInteractions` has different semantics from `verifyNoInteractions`; it checks that beyond already-verified interactions, no extra interactions occurred on **the selected mock**.

When a test aims to verify integration with an HTTP dependency, use WireMock/recording proxy at the transport boundary to observe real requests. When the goal is purely unit logic blocking dispatch, Mockito is sufficient and faster.

### Do Not Overclaim Beyond the Mock's Scope

Calling `verifyNoInteractions(mockEmail)` does not justify concluding "the application emits no messages". It only proves `mockEmail` was not invoked during the observation window. If code publishes directly to Kafka or sends email through another bean, the mock sees nothing.

## 16. No Extra Calls: Compare Deltas Instead of Totals

Many systems have background health checks, metric scrapes, or valid requests from other tests. Asserting "WireMock has 0 total requests" can be wrong. Two appropriate approaches:

1. **Test-owned server:** reset the journal when no requests are running, trigger the operation, assert the server journal contains only permitted calls.
2. **Coordinated shared server:** filter by run/operation ID and target HTTP method/path/headers only; never reset another test's journal.

To verify "no **extra** payment call after a duplicate request", count before and after by idempotency key:

```text
First valid call:
  payment attempts for key K = 1

Duplicate call with exact key K:
  payment attempts for key K still = 1
  enrollment count still = 1
  outbox logical event count still = 1
```

If automatic HTTP retries are permitted, distinguish physical attempt count from logical payment effect. A payment system might receive two requests with the same idempotency key and return the same result; in that case assert **no second charge**, rather than asserting no second HTTP request.

## 17. Testing Replays, Duplicates, and Idempotency: "0 Newly Created" Does Not Mean Total Is 0

The duplicate request problem differs from immediately rejected requests:

| State | Before replay | After proper replay |
| --- | --- | --- |
| Durable enrollment | 1 | **Still 1** |
| Outbox `EnrollmentCreated` logical event | 1 | **Still 1** |
| Payment business charge | 1 | **Still 1** |
| Kafka physical delivery | May be >=1 | May increase due to at-least-once |
| Consumer projection | 1 | **Still 1** |

The right check is **delta = 0** for business effects that must be idempotent. For example:

```java
long before = enrollmentRepository.countByBusinessKey(key);

repeatSameRequestWithIdempotencyKey(key, idempotencyKey);
awaitRequestOrJobCompletion(operationId);

long after = enrollmentRepository.countByBusinessKey(key);
assertEquals(0L, after - before,
        "Replay must not create another enrollment");
```

This is an illustrative snippet; helpers are implemented by the application. If a job/event is still pending, reading `after` immediately creates a false positive; completion evidence must come first.

For events, match by `eventId`/`operationId`, checking deduplication records/consumer effects and the published publishing policy.

## 18. Negative Assertions Must Traverse the Same Security and Tenant Boundaries

Unauthorized requests are often the highest-priority path to guarantee **no side effects**. A request from tenant A must never create an enrollment for tenant B, even if downstream fails or the API returns an error properly.

Test matrix:

| Given | When | Then |
| --- | --- | --- |
| Unauthorized principal | POST enrollment | 403; no row, event, or payment |
| Authorized principal in tenant A | POST body spoofing tenant B | 403/404 per contract; nothing written in B |
| Invalid token | Call API | 401; no worker or downstream HTTP dispatched |
| Missing course ID | Send schema-invalid payload | 400; no outbox or business side effect |
| Closed course | POST enrollment | 409/422 per contract; no enrollment |
| Course in another tenant | POST enrollment | No reading/writing of other tenant's data |

Do not trust a `tenantId` from a request header/body to establish the test's "owner"; tests must verify authorization/membership like production. When sending real HTTP requests, use tokens or app-supported test security fixtures. If using `MockMvc`, state clearly that it tests the web layer/in-process boundary, not network communication like `TestRestTemplate`.

### Assertions Scoped by Tenant

```sql
SELECT COUNT(*)
FROM enrollments
WHERE tenant_id = :forbidden_tenant
  AND student_id = :student_id
  AND course_id = :course_id;

SELECT COUNT(*)
FROM audit_events
WHERE operation_id = :operation_id
  AND event_type = 'EnrollmentCreated';
```

It can be **valid** for the system to write `SecurityAuditDenied` for compliance. Therefore do not assert "zero audit records of any kind"; specify that **prohibited business success events** are absent, while rejection audits may be permitted effects.

## 19. Asynchronous Observation Using Markers, Status, and Controlled Draining

When a service has workers or an outbox, we need to know **when a negative observation is mature**.

Viable boundaries:

- Synchronous HTTP request completes **after** all business logic and DB commits.
- Job reaches a trustworthy terminal status with no remaining scheduled retries.
- Outbox publisher has a watermark/offset of events read up to the observation point.
- Kafka observer has read past a marker on the same partition under guaranteed ordering.
- RabbitMQ audit queue/consumer recorded a properly routed marker.
- Test-owned executor awaits completion of all futures belonging to the operation.
- Consumer side effect committed to the database with a corresponding completion signal.

However, no single signal guarantees every architecture. For instance, "queue currently empty" does not reflect an in-flight message a consumer received but hasn't acked. "Thread pool activeCount == 0" can miss scheduled retries waiting in a delay queue. "HTTP response returned" can arrive before outbox publishing.

### Concrete Barrier Flow

```mermaid
sequenceDiagram
    participant T as JUnit
    participant API as Enrollment API
    participant DB as PostgreSQL/outbox
    participant PUB as Publisher
    participant OBS as Broker observer

    T->>OBS: Subscribe/assign and verify readiness
    T->>API: POST invalid enrollment (operationId)
    API-->>T: 409 / reject
    T->>DB: Confirm terminal/committed boundary
    DB-->>T: Complete
    T->>PUB: Await producer/outbox watermark for operation
    PUB-->>T: Watermark reached
    T->>OBS: Await marker/offset boundary (if applicable)
    OBS-->>T: Observed through boundary
    T->>DB: Query no successful enrollment/outbox
    T->>OBS: Assert no prohibited event
```

If the application has no terminal marker/watermark, make a deliberate choice: add a test-observable completion seam, use bounded quiescence aligned with retry SLAs, or downgrade the claim from "never emitted" to "not observed within window X". Never name a test beyond what its evidence supports.

## 20. Limits of "Did Not Appear Within N Seconds"

Observing a negative condition continuously over a finite period does not automatically prove a long-term invariant. For example:

```text
t=0.0  API returns 409
t=0.1  Test starts checking DB count=0
t=0.7  Test concludes no record exists
t=5.0  Retry worker erroneously creates enrollment
```

If retry policy can schedule after 5 seconds, a 700 ms observation test is insufficient. You must:

- Wait for the retry chain to finish per policy.
- Check durable state and pending tasks/outbox.
- Use instrumentation/auditing to avoid missing transient events.
- Separate tests verifying **within an SLA window** from tests verifying **post-completion**.
- Keep test-harness timeouts to avoid hangs, without mistaking a timeout for proof an event never happened.

`Thread.sleep(5000)` only slows tests down and still doesn't tell you when completion occurred. Prefer observable conditions and coordination over fixed delays.

## 21. Testing Unexpected Calls After Rollback Using Fault Injection

Injecting faults at exact points uncovers side effects leaking outside transactions.

Example test flow:

1. Valid catalog allows creating an enrollment.
2. Repository prepares to INSERT enrollment inside the transaction.
3. Deliberately throw an exception before commit.
4. API returns an error per contract.
5. DB rolls back -> no durable enrollment.
6. Verify outbox/producer did not send a committed `EnrollmentCreated`.
7. Verify outbound payment/email did not run or was compensated per contract.

If payment was called before the exception, the test must **fail** the "no charge on rollback" contract even when the DB count is 0. This is why **fault injection + outbound journal + DB oracle** work together.

### Mistake When Faults Are Too Broad

Do not stop the entire Kafka broker and conclude the producer did not publish an event. The producer may have tried to send and been rejected; that tests a dependency outage, not the "do not dispatch event" branch. Place faults at the exact operation/transaction boundary while keeping the control path healthy and logging clearly.

## 22. Negative Assertions for Files, Caches, and Notifications

"No side effects" goes beyond DB/messages/HTTP:

| Boundary | What to verify | Pitfall |
| --- | --- | --- |
| File export | No new file in specific job directory | File created then deleted before assert |
| Object storage | No object key in test-owned prefix | Eventual consistency/lifecycle and wrong prefix |
| Redis/cache | No forbidden key, or old value unchanged | Key shared across tests, natural TTL expiry |
| Email | No send attempt via transport sandbox | Email mock misses another SMTP/HTTP provider |
| Payment | No new charge for idempotency key | HTTP retry does not mean new charge |
| Search index | No new document/projection | Index lag makes an early query pass falsely |
| Audit | No false **success audit** | Valid security-denial audit may exist |

For files, use `@TempDir`/a dedicated operation directory. For object storage, use a unique prefix and wait for tasks to finish; if the goal is "never created a file", use an audit/adapter recorder rather than just `Files.exists(path)==false` at the end.

For email and payment, integrating a provider sandbox/recording API can allow querying real outgoing calls by operation ID. Choosing test doubles vs. real providers depends on integration test scope; always document the verified boundary.

## 23. Traces, Logs, and Metrics: Supporting Evidence, Not Substitutes for Sources of Truth

A trace showing no `payment.charge` span **does not prove** no HTTP call happened:

- Instrumentation might not cover the HTTP client used.
- Sampling might drop the span.
- The span exporter might lag or drop data.
- Context propagation might break across threads/processes.
- Span names/tags change across library versions.

Similarly, missing "Published EnrollmentCreated" in logs can be caused by log level, async appenders, or an unlogged code path. A metrics counter not incrementing can come from label/cardinality filters or scrape timing.

Therefore, prioritize:

1. **Durable business state:** query DB/storage/provider outcomes.
2. **Boundary evidence:** broker log/audit, WireMock journal, producer acknowledgments, recording proxy.
3. **Observability correlation:** traces, structured logs, metrics to explain cause and timing.

Use `traceId`, `operationId`, and `eventId` to stitch evidence together, but never rely on the absence of a span as the sole negative oracle.

### Concise Evidence Report

```text
test=ForbiddenEnrollmentIT.rejectClosedCourse
runId=it-74a...
operationId=op-74a...
request HTTP=409
completion=validation rejected; no async task scheduled
DB enrollment count (business key)=0
outbox EnrollmentCreated count (operationId)=0
Kafka audit observer: assigned; marker reached; matching events=0
WireMock payment journal: owned server; POST /payments count=0
control request: catalog GET reached stub and returned 200
result=PASS within declared operation boundary
```

Only report `completion=no async task scheduled` when design/instrumentation evidence supports it; do not fill that line by guessing.

## 24. Concurrency Testing: Do Not Turn Duplicate Fixtures into Application Bugs

When two requests are sent concurrently, negative assertions can mean different things:

- Two requests with the same business key, one winner -> **the losing request** creates no second business effect.
- Two independent tests accidentally share a business key -> **fixture collision**; do not immediately conclude the product has a race.
- An event is replayed -> consumer adds no new projection record.
- A failed attempt is retried -> no duplicate row/message after eventual success.

### Competing Invariant Example

```text
Given:
  tenant=T, student=S, course=C
  database has no enrollment yet
  two HTTP requests with same idempotency key K

When:
  two requests arrive nearly concurrently

Then:
  enrollment count for (T,S,C) = 1
  logical EnrollmentCreated events = 1
  business payment charges = 0 or 1 per contract
  no unexpected second "success" event
```

**Note:** if an at-least-once broker delivers the same event twice, the test should assert one business effect, rather than assuming `consumer invocation count=1`. For retries, counting attempts is a separate oracle verifying policy rather than counting business side effects.

### Proper Coordination

Use `CountDownLatch`/`CyclicBarrier` and bounded-timeout Futures when actively creating overlap. Remember a start gate only makes threads start close together; it does not guarantee two transactions hit a SQL boundary simultaneously. When deterministic interleaving is needed, place controlled seams at the service/DB point under test.

## 25. Common False Positives and Better Replacements

| Weak or wrong practice | Why the test can pass falsely | Stronger oracle |
| --- | --- | --- |
| `assertEquals(0, repository.count())` right after async request | Worker has not run yet | Await terminal/barrier, then query independently |
| Awaitility `untilAsserted(count==0)` | Condition is already true initially | Await completion; `during` is only bounded observation |
| `KafkaConsumer.poll(100ms)` returns empty | Wrong group/partition/offset or unready consumer | Observer coverage + positive control + watermark |
| Rabbit queue depth == 0 | Consumer acked or wrong route | Audit queue/binding + publisher evidence |
| WireMock `verify(0)` on a server the app doesn't use | Client hits a different endpoint | Positive call through same gateway + dynamic property |
| Mockito `verifyNoInteractions(mock)` | Code may use another bean/client | Verify transport boundary if integration is the goal |
| Outbox `PENDING` == 0 | Event published and deleted/status changed | Audit/full history + broker observation |
| DB has no row | INSERTed then rolled back/deleted | Distinguish durable effect from attempt; audit if needed |
| No trace span seen | Missing sampling/instrumentation | DB, broker, request journal |
| `Thread.sleep(1s)` then assert zero | Side effect may appear after 1s | Contract completion condition/retry budget |
| Count whole topic/table | Other tests' data interferes | Scope by run/business ID |
| Test with `@Transactional` rolling back | Worker transaction is independent | Committed fixtures and post-commit queries |
| Assert only HTTP 4xx | Controller may have called external API before error | DB/outbox + outbound calls |
| Reset entire stub/topic before verify | Erases evidence | Per-test resource ownership, journal lifecycle |
| Consumer wrote no projection | Bad message may have been published and ignored | Observe both producer/broker and target DB |

You do not need every oracle in every test. Pick enough boundaries to prove the exact stated claim, then split large checks into narrowly focused tests if debugging becomes hard.

## 26. Diagnostic Procedure When a Negative Assertion Fails or Passes Suspiciously

1. **Restate the claim:** no effect of what kind, where, for which operation, until when?
2. **Check preconditions:** was the request rejected for the right business reason, or due to authentication/setup errors?
3. **Check observers:** do WireMock, broker consumer, and DB connection point to the right dependency? Is there a positive control?
4. **Read processing state:** have request/job/transaction/outbox/retries reached completion?
5. **Check query scope:** is it filtered by tenant, operation ID, event ID, and event type?
6. **Distinguish attempt from committed effect:** DB row absent yet outbound HTTP happened?
7. **Check timing:** was the probe ready before the trigger; could late side effects occur?
8. **Check parallelism:** did another test reset the journal, share a Kafka group, or clean up rows?
9. **Collect logs/traces/metrics:** align timestamps with audits and request journals to pinpoint the cause.
10. **Narrow down:** run a single test with isolated fixtures and parallelism off to diagnose, then re-enable parallelism after fixing the root cause.

### Symptoms and First Checks

| Symptom | First suspect | Evidence to inspect |
| --- | --- | --- |
| DB count=0 yet payment called | External call before rollback | Payment journal and transaction logs |
| Kafka observer misses even marker | Consumer unready/wrong route | Assignment, topic/partition/offset |
| WireMock 0 calls despite active API | Client not pointing to WireMock | Dynamic property, endpoint, control call |
| Outbox count=0 yet consumer processed event | Outbox deleted after publish or direct publish | Outbox history, broker journal |
| Passes alone, fails in suite | Fixture/resource collision | Run IDs, topic/group, context cache, reset calls |
| Passes immediately when await starts | Negative predicate true prematurely | Awaitility usage and worker state |
| Event count occasionally 1 | Retry/replay, producer duplicate, other test event | Event ID and attempts |
| Test hangs awaiting completion | Consumer/broker unready, deadlock, or unreachable marker | Thread dump, lag, transaction state |
| HTTP 401 instead of 409 | Wrong test token/Spring Security setup | Auth logs and request headers |
| Empty queue yet real email sent | Observer at wrong route/boundary | Publisher transport and provider sandbox |

## 27. Practice Exercise: "Rejected Enrollment Must Have Zero Side Effects"

### Context

The learning platform provides:

- `POST /enrollments` to enroll.
- Catalog HTTP API determining whether a course is open or closed.
- PostgreSQL storing `enrollments` and `outbox_events`.
- Kafka emitting `EnrollmentCreated`.
- Notification consumer writing `notification_jobs`.
- Payment HTTP service receiving `POST /payments`.

A learner tries to enroll in a closed course. Contract: API returns `409`, creates no enrollment, creates no `EnrollmentCreated`, sends no payment, and creates no success notification. A rejection audit may validly be recorded.

### Fixture Design

1. Assign unique `runId`, `operationId`, `tenantId`, `studentId`, and `courseId`.
2. Write/commit the course in CLOSED state in DB or configure Catalog stub to return CLOSED.
3. Use a valid token/principal so the request reaches the **business rejection path**, avoiding auth failures.
4. Start the Kafka observer and confirm partition assignment before triggering.
5. Start an isolated WireMock payment server and configure the app gateway to use its dynamic port.
6. Confirm positive controls for the HTTP route and message observer using a separate operation/test marker.
7. Record baseline counts by business key and operation ID (typically 0).

### Execution

1. Call the real HTTP API with the chosen `operationId`.
2. Assert 409 + contract error body, rejecting 401/500 substitutes.
3. Wait for request/transaction completion. If async workers exist, wait for terminal state or producer/outbox watermark.
4. Query PostgreSQL independently: enrollments == 0, `EnrollmentCreated` outbox == 0.
5. Use Kafka observer/audit to verify no matching event past the proper boundary.
6. Verify WireMock received no `POST /payments` for that operation ID or on the owned server.
7. Query `notification_jobs` by operation ID: no success job.
8. Assert `EnrollmentRejected` audit is allowed, if required by contract.
9. Send a valid request **with a different fixture** to prove producer/broker/payment observers detect the success path.
10. Resend the rejected request to verify no extra side effects; if rate-limit/retry policy applies, assert exact semantics.
11. Run concurrently with another test using distinct fixtures without shared reset/delete.
12. Clean up by ID only after related operations reach completion.

### Given–When–Then Matrix

| Given | When | Then |
| --- | --- | --- |
| Course CLOSED | Auth-valid POST enrollment | 409, no enrollment/outbox created/payment |
| Course OPEN | POST enrollment | Positive control: 1 enrollment, 1 logical event |
| Principal wrong tenant | POST enrollment | 403/404 per policy, no cross-tenant write |
| No session/token | POST enrollment | 401 and no side effect dispatched |
| Validation error | POST payload missing courseId | 400, no business event |
| Transaction rollback after preparing INSERT | POST | DB row=0 and outbound effect per policy |
| Producer retry on rejected event | Trigger | No wrong `EnrollmentCreated` after completion |
| Consumer already read message | Inspect queue | Do not conclude solely from depth=0 |
| Kafka observer unready | Trigger test | Setup fails, do not report green |
| Duplicate request | Resend same idempotency key | No new logical effect |
| Two tests running in parallel | Separate fixtures | Do not count/access each other's state |
| WireMock server wrong URL | Verify 0 requests | Positive control fails, catches bad routing |

### Self-Assessment Questions

1. Why is "message not seen" a weak statement without specifying topic, partition, and timing?
2. How do you distinguish "DB has no final row" from "INSERT never ran"?
3. Why does `await().untilAsserted(count==0)` often return prematurely?
4. When is `during(...)` useful, and why does it still not prove no future event will occur?
5. What does a Kafka producer ack prove? What does a consumer DB commit prove?
6. How can RabbitMQ queue depth=0 happen even when a message was sent?
7. Why must observer readiness be confirmed before triggering the operation?
8. What does a Kafka marker on one partition fail to prove about other partitions?
9. If WireMock `verify(0)` is green while the app calls real payment, where is the bug?
10. What does Mockito `verifyNoInteractions` prove, and what does it not prove?
11. When the outbox publisher deletes rows after publishing, is querying an empty outbox sufficient?
12. Can HTTP 409 occur after a payment call?
13. Should Kafka replay cause a test to assert physical delivery count=1?
14. Why are unique fixture IDs and tenant namespaces prerequisites for negative assertions?
15. Which signals confirm a retry chain has ended?
16. Why is a missing trace span not sufficient proof of no outbound request?
17. If auditing validly writes `EnrollmentRejected`, where is asserting "all events = 0" wrong?
18. What evidence would you gather if a test passes locally but fails under parallel CI?

## 28. Review Checklist for Negative Assertions in Integration Tests

- [ ] The "absence" claim names operation, tenant, effect type, target, and observation window.
- [ ] Dedicated fixture, request ID, event ID, business key, or run ID is used.
- [ ] Preconditions are valid: valid auth, course state/tenant policy set and committed.
- [ ] Positive control proves observers and routing work.
- [ ] API status/body verified against the business contract.
- [ ] Completion evidence precedes negative async checks.
- [ ] `Awaitility.untilAsserted(count==0)` is not used as sole evidence.
- [ ] If using `during`, it is documented as finite polling observation only.
- [ ] DB queried by business key or operation ID via an independent post-commit transaction.
- [ ] Durable DB state distinguished from INSERT-then-rollback/delete history.
- [ ] Outbox assertions account for statuses/retention properly.
- [ ] Kafka observer has right partitions/offsets, readiness, and barrier; not just an empty poll.
- [ ] RabbitMQ does not use queue depth=0 as sole proof of non-publishing.
- [ ] WireMock verifies journal from the server actually used by the application.
- [ ] Mockito assertions are not overstated beyond the mock instance scope.
- [ ] Logical business effects distinguished from physical delivery/retry attempts.
- [ ] Risks of side effects after timeouts or API responses considered.
- [ ] Concurrency/replay and ID isolation tested where in scope.
- [ ] Other tests' journals, topics, or databases are never reset/deleted.
- [ ] Cleanup awaits worker/consumer completion and touches only test-owned data.
- [ ] Logs/reports include operation ID, timestamps, DB/broker/HTTP evidence without secrets.
- [ ] If observation coverage fails, the test fails setup rather than reporting PASS.
- [ ] Conclusions are written strictly to match what was measured, without promising "never an event".

## 29. Summary

**Failing to detect a side effect is not the same as proving the side effect does not exist.** In asynchronous integrated systems, a DB count of 0, an empty Kafka poll, or a `verifyNoInteractions` each has a very narrow scope. Reliable conclusions require observers placed at the right boundary, isolated fixtures, positive controls, and evidence that relevant processing steps reached completion or passed an observation watermark.

Coordinate **HTTP response, committed database state, outbox/audit, broker observation, and outbound request journals** according to the contract. When testing retries, rollbacks, idempotency, or concurrency, separate attempts from effects, physical deliveries from logical business outcomes, and bounded observations from completion guarantees. That approach enables JUnit, Spring TestContext, and Testcontainers suites to catch unauthorized side effects without false greens from timing, transactions, or shared fixtures in CI.
