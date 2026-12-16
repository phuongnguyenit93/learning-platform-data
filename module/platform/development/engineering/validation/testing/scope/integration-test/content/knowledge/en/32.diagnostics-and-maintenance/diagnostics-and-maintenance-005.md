# Minimal Reproduction While Preserving Relevant Integration Boundaries

## 1. The Problem: "Shrinking" a Test Can Accidentally Make the Bug Disappear

An integration test on a learning platform verifies the enrollment flow:

1. HTTP `POST /enrollments` receives a request from a learner.
2. The controller calls the service to verify the course and write `enrollments` to PostgreSQL.
3. The transaction simultaneously creates an `EnrollmentCreated` outbox event.
4. The outbox publisher sends the event to Kafka.
5. The consumer processes the event, writes the projection, and dispatches a notification through an HTTP dependency.
6. JUnit awaits the final result and inspects the database, messages, and HTTP call count.

In CI, the test fails because the notification is sent **twice** when the Kafka consumer redelivers an event. The team tries to "minimize" it by replacing PostgreSQL with a `Map`, Kafka with a mock, and calling `NotificationService.send()` directly. The new test is just 20 lines long, runs super fast, and always passes.

The problem is that the test **deleted the very boundaries that caused the bug**: transaction commit, at-least-once delivery, consumer offsets, the idempotency table, and the real HTTP client. A short test that skips the failure mechanism **is not a minimal reproducer of the original defect**.

Conversely, you do not need to run the entire platform, dozens of courses, thousands of learners, and every background worker just to reproduce a duplicate notification. The goal is to build a **minimal faithful integration reproducer**: as small as possible in fixtures, steps, components, and latency, while keeping enough **causal boundaries** for the failure to be observed and diagnosed accurately.

This lesson belongs to the **Diagnostics and Maintenance** chapter of the **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST** module. The module focuses on integration test design that verifies real interactions across API, service, database, messaging, and external dependencies with JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation for a stable CI suite.

### Learning Objectives

After this lesson, you can:

1. Define the **failure signature** and business invariant before shrinking an integration test.
2. Map the causal chain, identifying which boundaries must stay real and which can use test doubles.
3. Reduce data, request counts, Spring configuration, containers, retries, concurrency, and time without altering semantics.
4. Use JUnit, `SpringBootTest`, Testcontainers, committed fixtures, HTTP clients, PostgreSQL/Kafka, and WireMock to build standalone reproducers.
5. Apply controlled **delta debugging** and detect false minimization.
6. Verify positive/negative controls and post-commit oracles, especially with asynchronous side effects.
7. Package the command, seed, topology, and evidence so others can rerun it locally and in CI.
8. Convert a reproducer into a stable regression test after fixing the bug, or keep a time-bounded diagnostic case.

## 2. Defining "Minimal" Properly for Integration Testing

A good reproducer satisfies four conditions:

- **Small:** keeps only the components, data, and steps required for the defect.
- **Faithful:** preserves the semantics of every relevant boundary (HTTP, DB, transaction, broker, scheduler, dependency side effect).
- **Deterministic or controllable:** when triggered under the right conditions, the failure appears reliably enough to inspect and explain; rare races may need synchronization seams.
- **Evidentiary:** the test asserts the exact business invariant and captures state/attempts proving the failure, not merely matching an exception class name.

Minimality **does not mean fewest lines of code, fewest containers, or a single test method**. A 200-line test keeping one `PostgreSQLContainer` and one `KafkaContainer` with faithful semantics can be a better reproducer than a 15-line mocked test.

### Defining Scope by Defect Type

| Original Failure | Boundaries to Preserve | Can Be Trimmed |
| --- | --- | --- |
| Wrong SQL unique key in real transaction | PostgreSQL engine, schema, constraint, transaction/commit | UI, email, Kafka if unrelated |
| Duplicate event from outbox retry | DB/outbox, publisher, broker acknowledgment or equivalent seam | Catalog HTTP, file exports |
| Lost consumer idempotency on redelivery | Real Kafka/RabbitMQ delivery and DB deduplication | External APIs and unrelated event types |
| HTTP client retries too many times | Real HTTP client, retry config, WireMock request journal | Uninvolved broker and database |
| Tenant data leak via cache | API/security boundary, real cache key/adapter | Mailer, object storage |
| Background worker misses fixture | Transaction commit/connection isolation, worker threading | HTML rendering, cron schedule if triggered directly |
| Timeout from real transport | Real HTTP socket/client, WireMock delay or Toxiproxy | Unrelated fake business time |
| Seat-count update race | DB transactions/concurrency, unique/check constraints | Broker if not on the failure path |

**Decision question:** if we replace this boundary with a mock, does the same bug mechanism still occur? If not, **do not cut** that boundary.

## 3. Distinguishing Four Bug-Related Artifacts

Do not conflate:

1. **Bug report:** "Expected 1 notification, actual 2," stack trace, CI shard, timestamp.
2. **Failure signature:** observable pattern distinguishing this defect from others, e.g., two HTTP POSTs to the mailer with the same `operationId` after a Kafka replay.
3. **Reproducer:** test + fixture + dependency topology + trigger + oracle sufficient to recreate the signature.
4. **Regression test:** standardized test after the fix, asserting the invariant under isolated conditions and sustainable in CI long-term.

An initial reproducer may use fault injection or instrumentation to bring a rare defect to light. The final regression test should be durable and focused, avoiding reliance on a lucky race whenever a deterministic interleaving can be constructed.

### A Concrete Failure Signature

```text
Scenario:
  duplicate delivery of EnrollmentCreated event e-42

Evidence:
  inbound eventId e-42 observed twice by consumer
  DB notification_jobs count(operationId=op-42) = 2
  WireMock POST /mail count(X-Operation-Id=op-42) = 2

Invariant:
  exactly one logical notification effect per eventId

Non-equivalent failures:
  Kafka cannot start
  HTTP 401 due to invalid test credentials
  PostgreSQL connection refused
  Awaitility timed out before consumer assignment
```

A shrunken test that merely produces `Connection refused` is not a reproduction of the double-notification bug, even though it is "red."

## 4. Capturing Evidence Before Modifying the Test

Shrinking immediately by deleting code before understanding the mechanism erases clues. Record first:

- Test class/method, commit SHA, Gradle task, JUnit selector, Spring profile, shard manifest, and parallel settings.
- Assertion/exception, stack trace, SQLSTATE, HTTP status, error body, or broker exception.
- `runId`, `tenantId`, `operationId`, `eventId`, `traceId` owned by the run.
- Database row/outbox/projection state **after commit**, plus schema and transaction isolation if relevant.
- Kafka topic/partition/group/offset or RabbitMQ exchange/queue/routing/ack state.
- WireMock request journal or recording proxy, including request count/attempts and correlation headers.
- Timestamps when producer/consumer/workers became ready, pending operations, retry/backoff/timeouts.
- Testcontainers images, startup/readiness, and CI resource pressure if contention is suspected.

Never log credentials, JWTs, pre-signed storage URLs, or real learner data. Use safe IDs or masking. If a log source is unavailable, mark **unknown** rather than filling in guesses.

### Recording Topology Before Cutting

```mermaid
flowchart LR
    HTTP["HTTP API"] --> S["EnrollmentService"]
    S --> DB[("PostgreSQL enrollments")]
    S --> OUT[("Transactional outbox")]
    OUT --> PUB["Outbox publisher"]
    PUB --> K["Kafka topic"]
    K --> C["Enrollment consumer"]
    C --> DEDUP[("Deduplication table")]
    C --> MAIL["HTTP notification gateway"]
    MAIL --> W["WireMock request journal"]
```

Logically highlight the edges **carrying failure evidence**: DB commit, outbox publish, Kafka delivery, deduplication, and outbound HTTP. These are the edges prioritized for preservation when reducing topology.

## 5. Choosing "Cuts" Based on Causal Boundaries

Reduction can be viewed as a directed graph:

- **Nodes:** API, service, DB, publisher, broker, consumer, external service.
- **Edges:** HTTP call, SQL transaction, broker publish/delivery, scheduler trigger.
- **Observation:** where the error surfaces, such as a duplicate row or two HTTP requests.
- **Cause candidate:** suspected defect zone, such as "marking dedup after calling HTTP."

A reproducer does not have to keep every node from UI to notification. It needs the **causal path from trigger to observation**, plus the edges that preserve failure semantics.

For example, if the bug lives purely in Kafka consumer idempotency:

```mermaid
flowchart LR
    T["JUnit test"] --> K["Kafka container"]
    K --> C["Real consumer"]
    C --> DB[("PostgreSQL dedup + projection")]
    C --> H["Real HTTP client"]
    H --> WM["WireMock"]
```

You can **drop the API and outbox publisher** if sending a schema-valid record straight to Kafka reproduces the same bug. Yet if the bug is the producer writing two events due to an outbox transaction race, dropping the outbox is **wrong**. Which boundaries stay is decided by the **failure hypothesis under test**, not the production architecture diagram.

### Expressing Required Boundaries as a Contract

```text
Boundary contract:
  Source: Kafka topic enrollment-events
  Input: one logical eventId, possibly delivered twice
  Real component: Spring Kafka listener + deserializer
  Transactional target: PostgreSQL deduplication table
  External effect: HTTP POST to WireMock via real gateway bean
  Oracle: exactly one logical notification, no duplicate row/charge
  Excluded: enrollment API, catalog lookup, object storage export
```

Naming the **intentionally excluded** components helps readers see what the test proves and what it does not prove.

## 6. Choosing Reproduction Level: Unit, Slice, Component, or Full Integration?

| Level | Example | When Appropriate | Insufficient When |
| --- | --- | --- | --- |
| Unit | Call `DeduplicationPolicy` with fake repo | Pure logic, branch conditions | Bug involves transactions/broker |
| Spring component | Small context with real service + DB | Wiring, database semantics | Bug involves HTTP network/consumer |
| Integration slice | Real Kafka listener + Postgres + WireMock | Event delivery/idempotency bugs | Bug depends on outbox producer |
| API-to-DB | Real HTTP server + Postgres | Commit/HTTP contract bugs | Bug involves Kafka redelivery |
| End-to-end subset | API + Postgres + outbox + Kafka + consumer | Cross-transaction/broker bugs | Smaller boundary already suffices |

You can start from full integration and trim down to an integration slice. When removing a component makes the failure disappear, there are two possibilities:

1. That component **participates in the failure mechanism** and must stay.
2. Cutting it altered timing, fixtures, configuration, or observation even though the component is not essential.

Run a control check to distinguish these two cases before immediately concluding "component X is the root cause."

## 7. Shrinking Along Multiple Axes, One Axis at a Time

Bloated integration suites usually have multiple shrinkable dimensions:

| Axis | From | To | What to Verify |
| --- | --- | --- | --- |
| Data | 100 learners, 30 courses | 1–2 learners, 1 course | Business keys and failing constraints remain |
| Calls | 50 API requests | 1 trigger + 1 replay | Required sequence/overlap remains |
| Dependencies | Multiple HTTP services | One WireMock endpoint | Transport semantics remain for HTTP bugs |
| Broker | Multiple topics/consumer groups | One dedicated topic and group | Offsets, ack/redelivery remain |
| Database | Many tables | Relevant tables + schema migration | Unique/index/foreign key/transactions remain |
| Workers | All schedulers and batch jobs | Trigger target worker/service | Does not mask trigger/scheduling bugs |
| Time | Multi-minute waits | Controlled test clock/scheduler | Does not fake DB/broker clocks |
| Parallelism | 20 threads | 2 threads with barrier | Critical interleaving remains |
| Infrastructure | Many containers | Only relevant Postgres/Kafka | Does not swap real engine for mock |
| Assertions | 40 assertions | One invariant and controls | Still matches exact failure signature |

**Suggested order:** trim unrelated logs/UI/peripherals → shrink fixtures → reduce requests → drop unrelated classes/background workers → slim dependency topology. Rerun after each step and compare the **same failure signature**, not just the exit code.

## 8. A Controlled Minimization Algorithm

A pragmatic version of *delta debugging*:

1. Freeze the original test and execution metadata; never edit in place and lose the baseline.
2. Define the predicate `failsSameWay(candidate)` based on the oracle and signature.
3. Partition an input set (fixtures, actions, classes, config) into chunks.
4. Try removing one chunk; if an **equivalent failure still occurs**, keep the reduction.
5. Otherwise, restore the chunk; try smaller chunks or a different split.
6. Repeat until no smaller part can be removed while preserving the signature.
7. Perform a final check under identical topology, seed, CI/local command, and dependency versions.

```text
Baseline: 6 HTTP requests, 7 fixture rows, 4 background jobs
  remove extra learners -> SAME_FAILURE    keep reduction
  remove enrollment API -> SAME_FAILURE     if consumer bug, keep reduction
  replace Kafka with mock -> NO_FAILURE     restore Kafka
  remove dedup table -> DIFFERENT_FAILURE  restore table
  shrink to 1 event + 1 replay -> SAME_FAILURE
  remove replay -> NO_FAILURE              keep replay

Candidate:
  1 Kafka topic
  1 real listener
  1 PostgreSQL schema
  1 eventId delivered twice
  1 WireMock endpoint
```

This algorithm yields a "**1-minimal**" candidate relative to the tried splits, without guaranteeing a global minimum. That matters especially when elements interact: removing A or B alone may lose the bug while removing **both together** preserves it. Document scope limits instead of claiming an absolute "smallest possible reproducer."

### Non-Deterministic Failures: Do Not Judge from One Run

If the baseline fails only 1 in 20 times, a candidate passing 3 times does not prove you removed the cause. You can:

- Run multiple iterations under identical recorded seeds/timeouts.
- Compare reproduction rates and failure signatures rather than single-run pass/fail.
- Use barriers or fault injection to make race conditions deterministic when possible.
- Record `confidence` and trial counts; never claim a "safe cut" without enough evidence.

Complex statistical tests are unnecessary for every case, yet **honesty about evidence stability** is mandatory.

## 9. Start with a Clear Business Invariant

Suppose `EnrollmentCreated` has a unique ID `event-17`. The rule:

> Even if Kafka redelivers the event, the system must create **at most one notification job or one logical external notification** for that event, per product contract.

Define "one" precisely:

- **Physical deliveries:** Kafka may deliver the same record multiple times; do not assert `consumer invocation count=1` when at-least-once delivery is allowed.
- **Logical event:** the event ID identifies one business meaning.
- **Durable effect:** `notification_jobs` must never contain two rows with the same `eventId`.
- **Outbound attempts:** an HTTP gateway may retry twice per policy; if the contract permits idempotent retries, two POST attempts do not mean two logical charges/emails.
- **External effect:** when the provider supports an idempotency key, observe the corresponding outcome instead of merely counting calls.

A reproducer must not manufacture false failures by demanding "Kafka must deliver exactly once" when the system only promises an exactly-once **business outcome**.

## 10. Designing Minimal Fixtures with Real Transactions and Ownership

Minimal fixture for duplicate consumer handling:

```text
Test namespace: it-<random token>
Tenant: tenant-<token>
Student: student-<token>
Course: course-<token>
Event: event-<token>
Operation: op-<token>

PostgreSQL:
  1 tenant (if schema requires)
  1 student
  1 course
  0 notification jobs
  0 deduplication rows

Kafka:
  1 topic owned by test/context
  1 consumer group owned by listener/context
  1 schema-compatible event record
  no pre-existing offsets/records from other tests

WireMock:
  1 /notifications endpoint
  request journal enabled
```

If foreign-key tables require extra parent rows, keep the **minimum rows needed to satisfy the real schema**. Never drop foreign keys or unique constraints just to simplify seeding, because those constraints themselves may participate in the bug.

Create fixtures **committed** before the consumer reads them. `@Transactional` on a JUnit test method does not expose uncommitted rows to worker threads, and test-end rollback does not roll back transactions executed by a Kafka listener. With Testcontainers PostgreSQL, seed fixtures via `TransactionTemplate` or a repository service with explicit transaction management.

### Pattern for Creating Committed Fixtures

```java
import org.springframework.transaction.support.TransactionTemplate;

void seedCommittedFixture(TransactionTemplate transactions,
                         Runnable insertFixture) {
    transactions.executeWithoutResult(status -> insertFixture.run());
    // TransactionTemplate completes (commits or throws)
    // before the method returns.
}
```

This pattern illustrates the transaction boundary; in real code, `insertFixture` must use the right transaction manager/DataSource and must not escape asynchronously before commit. Afterwards, emit events over Kafka/HTTP from an independent boundary.

## 11. Keep Real PostgreSQL When the Bug Involves Transactions/SQL

A HashMap or in-memory H2 can differ from PostgreSQL in:

- Isolation levels, `SELECT ... FOR UPDATE`, advisory locks.
- Unique/partial indexes, `ON CONFLICT`, and constraint timing.
- Transaction snapshots and cross-connection visibility.
- Row-level locking, deadlock detection, serialization failures.
- Timestamp types/precision and `now()` semantics.
- Outbox pollers using `SKIP LOCKED` or batch updates.

If the original defect appeared when two transactions contended on a unique constraint, **do not replace PostgreSQL with a mock repository**. A proper reproducer can use `PostgreSQLContainer` with only the minimal tables, indexes, and queries, provided migrations stay compatible with the relevant production schema.

### A SQL Oracle Over an Independent Connection

```sql
SELECT COUNT(*)
FROM notification_jobs
WHERE tenant_id = :tenant_id
  AND event_id = :event_id;

SELECT COUNT(*)
FROM processed_events
WHERE consumer_name = :consumer_name
  AND event_id = :event_id;
```

These two queries verify only final durable state at query time. If the bug was an INSERT followed by rollback, add audit/instrumentation to observe attempts; if the bug dispatched HTTP before rollback, keep the HTTP request journal.

## 12. Keep the Real Broker When the Bug Depends on Delivery and Offsets

A mocked `KafkaTemplate` or direct `listener.onMessage(record)` call can test logic inside the listener, yet fails to reproduce:

- Consumer group/partition assignment.
- Offset commits and redelivery after restart/failure.
- Serializers/deserializers, headers, and schemas.
- Partition ordering, retry topics/DLT.
- Transaction boundaries across listener, DB, and broker.
- Background scheduling and consumer lifecycle.

Therefore, to test **at-least-once delivery and idempotency** defects, keep real Kafka via Testcontainers (or real RabbitMQ if the system uses RabbitMQ). You do not have to keep the **entire** production broker cluster if one partition and one consumer suffice to trigger the defect, as long as the relevant semantics remain intact.

### Two Ways to Trigger Duplicates That Must Be Distinguished

1. **Sending two records with the same logical event ID:** tests `eventId`-based idempotency easily, yet **does not prove** the consumer handled Kafka redelivery from an uncommitted offset/ack failure.
2. **Sending one record and intentionally failing before offset commit:** closer to real redelivery mechanics, requiring fault injection and verification that the listener ran while the offset remained uncommitted.

If the bug report states "duplicate on broker redelivery," publishing two separate records with the same ID can help isolate the policy, yet you need a **second test** keeping the redelivery/offset boundary when confirming the production root cause.

## 13. Do Not Confuse "Same Event Twice" with "Same Logical Effect Twice"

| Observation | Potentially Valid? | Appropriate Oracle |
| --- | --- | --- |
| Kafka listener receives same event twice | Yes, under at-least-once | Count deliveries to verify test setup |
| DB writes two `processed_events` with same key | Usually no, per schema | Unique key/count by eventId |
| Business notification created twice | Usually no if contract is idempotent | Durable job/provider outcome |
| HTTP client retries request after timeout | Possibly allowed | Check idempotency key and business effect |
| An `EnrollmentRejected` audit event appears | Possibly valid | Do not assert every message = 0 |

Do not shrink a test by stripping event headers or idempotency keys: if deduplication relies on them, you are altering input semantics and may create a different failure.

## 14. Choose Testcontainers by Cause, Not Full-System Diagram

A reproducible integration slice may need only:

```text
JUnit Jupiter
  + SpringBootTest / minimal Spring context
  + PostgreSQLContainer
  + Kafka container
  + WireMockServer

No external catalog
No object storage
No production scheduler running every minute
One test namespace / topic / group / database fixture
```

**Reduce containers to what is needed**, while confirming:

- The application/DataSource actually points to `PostgreSQLContainer`, not H2.
- The Kafka listener subscribes to the configured topic namespace **before the Spring context is created**.
- The WireMock request journal belongs to the server the real HTTP gateway calls.
- Resource lifecycles do not end before background workers finish.
- Testcontainers images are pinned per project policy and available in CI/local.
- Other classes do not share the topic/group or reset WireMock/Redis while the test runs.

A suite-shared container can be faster than container-per-method; isolation via unique schemas/topic IDs may suffice. Conversely, a fault test that restarts the broker needs its own container so it does not break other tests.

## 15. Spring TestContext: Slim Configuration Without Breaking the Wiring Path

Three common options:

| Approach | Preserves | Risk |
| --- | --- | --- |
| Full `@SpringBootTest` | Real wiring, proxies, listeners, transactions | Slower startup, extra out-of-scope beans |
| Selective configuration imports | Needed services/adapters/transaction managers | Accidentally omitting AOP/security/retry config |
| Unit/component test with mocks | Fast logic, easy isolation | May eliminate the bug-inducing boundary |

If the bug involves `@Transactional`, `@Retryable`, `@Async`, validation, or Spring AOP, calling `new Service(...)` directly bypasses proxies and makes the bug vanish. Do not strip down the Spring context before knowing whether it participates in the failure signature.

### Be Careful When Replacing Beans in Tests

`@MockBean`, `@MockitoBean`, or test configurations may apply depending on Spring Boot/Spring Framework versions; never assume an API exists identically across versions. If you mock a gateway bean while the code actually uses a different HTTP client (or calls through another bean), verifying the mock can pass falsely. For outbound HTTP bugs, WireMock/recording boundaries plus positive controls stay far closer to production.

### TestContext Cache

Spring caches `ApplicationContext` by configuration; if a class changes test properties, topics, or container endpoints while reusing a cached context, listeners may read old topics. Namespaces must align with **context lifetime**. `@DirtiesContext` can prevent stale reuse at a runtime cost; do not treat it as a universal cure for fixture collisions.

## 16. Example: A Reproducer Preserving HTTP and PostgreSQL Boundaries

Suppose the original bug is: two concurrent HTTP requests enrolling the same learner/course create **two enrollment rows** due to an unsafe check-then-insert. Kafka is unnecessary if messaging is not involved in the broken invariant; you need only the real API server, service, PostgreSQL, and two requests.

Layout:

```mermaid
flowchart LR
    TEST["JUnit: 2 HTTP clients + barrier"]
    TEST --> API["Spring Boot random port"]
    API --> SERVICE["EnrollmentService + Tx proxy"]
    SERVICE --> DB[("PostgreSQLContainer")]
    DB --> ASSERT["Query after commit"]
```

JUnit/Spring Boot skeleton (types, repositories, and fixture helpers belong to the illustrative application):

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.UUID;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.Future;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.http.ResponseEntity;

@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class ConcurrentEnrollmentReproIT {

    @Autowired TestRestTemplate http;
    @Autowired EnrollmentFixture fixture;
    @Autowired EnrollmentRepository repository;

    @Test
    void concurrentEnrollmentsMustNotCreateTwoRows() throws Exception {
        String token = UUID.randomUUID().toString();
        String studentId = "student-" + token;
        String courseId = "course-" + token;

        // Fixture helper must commit before server threads access it.
        fixture.createCommittedStudentAndCourse(studentId, courseId);

        var start = new CountDownLatch(1);
        ExecutorService pool = Executors.newFixedThreadPool(2);
        try {
            java.util.concurrent.Callable<ResponseEntity<String>> call = () -> {
                if (!start.await(5, TimeUnit.SECONDS)) {
                    throw new IllegalStateException("Start gate timeout");
                }
                var body = java.util.Map.of(
                        "studentId", studentId,
                        "courseId", courseId);
                return http.postForEntity(
                        "/enrollments", body, String.class);
            };

            Future<ResponseEntity<String>> one = pool.submit(call);
            Future<ResponseEntity<String>> two = pool.submit(call);
            start.countDown();

            // Test asserts outcomes per contract (success/conflict/
            // idempotent response), not necessarily two HTTP 201s.
            ResponseEntity<String> r1 = one.get(15, TimeUnit.SECONDS);
            ResponseEntity<String> r2 = two.get(15, TimeUnit.SECONDS);

            assertNotNull(r1.getStatusCode());
            assertNotNull(r2.getStatusCode());
        } finally {
            pool.shutdownNow();
            if (!pool.awaitTermination(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException("Executor did not stop");
            }
        }

        // Query after requests/transactions finish; helper
        // must use an independent transaction/connection.
        assertEquals(1L,
                repository.countCommittedByStudentAndCourse(
                        studentId, courseId));
    }
}
```

**This is a Java 17+ skeleton requiring project adaptation.** `EnrollmentFixture`, `EnrollmentRepository`, and the endpoint are not built into JUnit/Spring. A real test must supply PostgreSQL/Testcontainers wiring, HTTP auth credentials if security is enabled, HTTP client timeouts, and dedicated fixture cleanup. The `finally` block releases the executor even when Future/response assertions fail; see further notes in the next section.

**Important limitation:** a start gate only launches two requests close together; it does not force both to read "no enrollment" before either inserts. For rare bugs, add a test seam/barrier **at the check-then-insert point** while keeping real transactions and DB. Never take a single pass as proof the race is fixed.

## 17. Java 17: Explicit Executor and Timeout Management

In Java 17, manage executors with `finally` rather than `try-with-resources`:

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

ExecutorService pool = Executors.newFixedThreadPool(2);
try {
    // Submit two concurrent HTTP calls, release start latch,
    // wait on Future.get(timeout) and assert the DB invariant.
} finally {
    pool.shutdownNow();
    if (!pool.awaitTermination(5, TimeUnit.SECONDS)) {
        // Report resource teardown error so leaked threads do not
        // keep mutating fixtures of other tests.
        throw new IllegalStateException("Executor did not stop");
    }
}
```

This snippet shows lifecycle management only; in real code, a teardown exception can mask an initial assertion exception. Preserve/suppress cleanup failures appropriately or use a test extension that aggregates failures. Also, `shutdownNow` does not guarantee interrupting blocked socket/DB operations; configure HTTP client timeouts at the transport layer and ensure background work stops cleanly.

Never use `Thread.sleep(200)` to "create overlap." Assert the business invariant in the DB after commit, and control interleaving explicitly when deterministic reproduction is needed.

## 18. Criteria for "Do Not Cut" on APIs and Transactions

Certain conditions make calling a service directly **non-equivalent**:

- **Security filters/tenant context:** the bug appears only when a principal lacks permissions or a tenant ID flows from HTTP tokens through filters.
- **Serialization/validation:** JSON mapping, null/default values, and validation annotations produce inputs different from a hand-built Java object.
- **Transaction proxy:** the controller invokes the service via a Spring-managed bean, whereas `new Service` skips `@Transactional`.
- **Request scope:** correlation/tenant contexts have lifecycles tied to HTTP requests and threads.
- **Transport timeouts/retries:** the HTTP client handles sockets differently from method calls.
- **Commit visibility:** the HTTP thread and JUnit thread use different transactions, whereas direct service calls might share a transaction.
- **Error mapping:** the API returns 409/422 via exception handlers, whereas the service method just throws an exception.

Therefore, if the failure signature involves response codes, security, transactions, or HTTP serialization, keep the real API boundary via `TestRestTemplate`, `WebTestClient`, or your stack's HTTP client. If the bug lives solely in repository SQL, you can reduce to a data-access integration test on PostgreSQL without an HTTP server.

## 19. Example: Reproducing a Kafka Consumer Idempotency Bug Without the Full API

Suppose the defect is isolated to `EnrollmentCreatedConsumer`: on receiving the same `eventId` a second time, the consumer still creates an extra notification job. A reproducer can shrink the full workflow to:

- Real PostgreSQL with `notification_jobs` and `processed_events` tables.
- Real Kafka with a dedicated topic and consumer group.
- Real Spring listener, transaction service, and serializer.
- One valid event payload sent twice.
- Post-commit DB oracle.

```mermaid
sequenceDiagram
    participant T as JUnit
    participant K as Dedicated KafkaContainer topic
    participant C as Spring Kafka listener
    participant DB as PostgreSQLContainer

    T->>DB: Insert fixture and COMMIT
    T->>K: Send eventId=E
    K->>C: Deliver E
    C->>DB: Commit first logical effect
    T->>DB: Await first completion
    T->>K: Send same logical eventId=E again
    K->>C: Deliver E again
    C->>DB: Dedup check + transaction
    T->>DB: Await second processing boundary
    T->>DB: Assert jobs count(E) = 1
```

**Mandatory condition:** after the second send, there must be **evidence the consumer processed or rejected E**, rather than querying `count=1` right after publishing and turning green prematurely. You can use an audit `consumer_attempts` table in test fixtures, a test metric/latch hook, or a reliable offset/watermark observer.

### Test Skeleton Using `KafkaTemplate` and PostgreSQL

```java
import static org.awaitility.Awaitility.await;
import static org.junit.jupiter.api.Assertions.*;

import java.time.Duration;
import java.util.UUID;
import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.kafka.core.KafkaTemplate;

@SpringBootTest
class DuplicateEventReproIT {

    @Autowired KafkaTemplate<String, EnrollmentCreated> events;
    @Autowired CommittedFixture fixture;
    @Autowired NotificationJobQueries jobs;
    @Autowired ConsumerAttemptProbe attempts;
    @Autowired TestTopicSettings topics;

    @Test
    void replayMustNotCreateSecondNotificationJob() throws Exception {
        String operationId = UUID.randomUUID().toString();
        String eventId = UUID.randomUUID().toString();
        String topic = topics.enrollmentCreated();

        fixture.createCommittedEnrollment(operationId);

        var event = new EnrollmentCreated(eventId, operationId);

        events.send(topic, eventId, event).get(10, TimeUnit.SECONDS);

        await().atMost(Duration.ofSeconds(10))
            .untilAsserted(() -> {
                assertEquals(1L, jobs.countCommittedByEventId(eventId));
                assertTrue(attempts.countFor(eventId) >= 1L);
            });

        events.send(topic, eventId, event).get(10, TimeUnit.SECONDS);

        // Observe the *second processing attempt* committed or
        // recorded by the probe after listener runs, not just DB poll.
        await().atMost(Duration.ofSeconds(10))
            .untilAsserted(() ->
                assertTrue(attempts.countFor(eventId) >= 2L));

        assertEquals(1L, jobs.countCommittedByEventId(eventId));
    }
}
```

**This is an illustrative skeleton, not a standalone runnable file.** `EnrollmentCreated`, `CommittedFixture`, `NotificationJobQueries`, `ConsumerAttemptProbe`, and `TestTopicSettings` must be defined by the application or test-support code. The probe should record attempts **after the listener enters the target code path** and be observable across threads; counting in-memory on a different listener inside another Spring context can mislead.

`KafkaTemplate.send(...).get()` reports only the producer acknowledgment result; it does **not** wait for the consumer to commit to the DB. Two records with the same logical ID are useful for checking deduplication policy, yet do not reproduce the exact Kafka mechanism of *redelivering one record due to an uncommitted offset*. If the root cause requires that mechanism, keep a dedicated restart/nack/commit-offset test.

## 20. Creating Deliberate Redelivery Without Random Sleeps

For bugs occurring only when a consumer processes a record and crashes before committing the offset:

1. Create a topic and consumer group with dedicated ownership; confirm the listener is assigned.
2. Publish **one** valid event with a unique `eventId`.
3. Block/inject a failure after one side effect at the target point, before the expected offset commit.
4. Wait for consumer failure/rebalance/restart **by explicit state or event**.
5. Let the same record be redelivered according to the listener/ack/retry configuration under test.
6. Prove two consumer attempts occurred for the **same topic/partition/offset or eventId**, matching the redelivery mechanism.
7. Verify committed DB/external effects still satisfy the invariant.
8. Remove the fault, await quiescence, and clean up the owned namespace.

Never assume all Spring Kafka listeners commit offsets at the same instant: ack modes, transaction managers, error handlers, and retry topics vary by configuration. The test must record those exact settings.

### Preserving the Right Failure Signature

```text
EXPECTED REPRO SIGNATURE:
  Kafka record topic/partition/offset = X/Y/Z
  delivery attempt >= 2 for same record
  logical eventId = E
  notification job count(E) = 2  <-- bug

NOT EQUIVALENT:
  Two *different* event IDs published
  Consumer never received first event
  Kafka broker unavailable
  Test fixture not committed
```

**Only reduce the experiment in ways consistent with what you are proving.** If two delivery attempts come from publishing two separate records, the report must call that "idempotency under duplicate logical inputs" rather than claiming to have reproduced offset redelivery.

## 21. Keeping Real HTTP Dependencies at the Transport Layer Without Calling Live Providers

When a bug involves external calls (payment, notification, catalog), it is usually best to keep the **production HTTP client adapter** and replace the server with WireMock:

```text
Real Service -> Real RestClient / WebClient / Feign
             -> HTTP socket
             -> WireMockServer
             -> request journal + stub responses
```

You can cut out the real authentication server or live payment provider because real charges or emails are unnecessary. Yet never replace the HTTP client with Mockito if the failure signature involves retries, timeouts, header propagation, or serialization.

### Example Request Count Verification

```java
import static com.github.tomakehurst.wiremock.client.WireMock.*;

void verifyOneLogicalNotification(
        com.github.tomakehurst.wiremock.WireMockServer mailStub,
        String operationId) {

    mailStub.verify(1,
        postRequestedFor(urlEqualTo("/notifications"))
            .withHeader("X-Operation-Id", equalTo(operationId)));
}
```

Physical HTTP POST count = 1 holds only if the contract **forbids retry attempts**. If the client is allowed to retry with the same idempotency key, one logical notification effect can produce more than one HTTP attempt. In that case, use a provider sandbox/audit or a stub with idempotency semantics to verify the **logical effect**, and measure attempt counts separately.

### Positive Control

If the WireMock journal records 0 requests, do not conclude "notification was not called" until verifying the app actually points to `mailStub.baseUrl()`. A positive scenario through the same application gateway proves the transport observer works.

## 22. Fault Injection: Preserving the Exact Failure Phase

Multiple injection points produce similar HTTP 500 symptoms yet differ in root cause:

| Fault | Failure Phase | Consequence to Preserve |
| --- | --- | --- |
| Repository throws before INSERT | Before DB write | No DB attempt or commit |
| Throws after INSERT before commit | Inside transaction | Row may roll back |
| HTTP timeout after server received request | Network/read | External effect may already have occurred |
| Kafka producer fails before ack | Publish | Unknown whether broker received record |
| Consumer throws before DB commit | Consume transaction | DB rolls back; offset semantics per config |
| Consumer crashes after DB commit before offset commit | Cross-boundary | Can redeliver and duplicate effect |
| Broker down/rebalance | Infrastructure | Liveness/retry, requires real broker |
| Storage write then error | File/object | Must check effect and compensation |

Shrinking a test by changing **"consumer crashes after DB commit"** into **"service throws before transaction"** completely shifts the commit boundary; it is no longer an equivalent reproducer.

### Placing Faults at Test-Owned Seams

You can use test-only latches, adapter wrappers, Toxiproxy, or WireMock faults. Never block using `synchronized` on a resource whose lock a worker needs, which creates a test-induced deadlock. Give barriers finite timeouts and always release in `finally`.

## 23. Shrinking Does Not Mean Removing All Async Handling

A small test may still need JUnit to await producer/consumer completion. Common mistake:

```java
// Weak: asserts too early after publish/HTTP 202.
publishEvent(event);
assertEquals(0L, repository.countByEventId(eventId));
```

A more suitable approach when the system exposes a terminal status:

```java
import static org.awaitility.Awaitility.await;
import static org.junit.jupiter.api.Assertions.*;

await().atMost(Duration.ofSeconds(10))
       .untilAsserted(() ->
           assertEquals("PROCESSED",
               jobRepository.findStatusByEventId(eventId)));

assertEquals(1L,
    notificationJobs.countCommittedByEventId(eventId));
```

**Limitation:** `PROCESSED` is valid completion evidence only if that status is committed **after** all relevant side effects and no asynchronous retries remain. If status updates before HTTP dispatch, it is insufficient.

### Negative Assertions Must Have an Observation Boundary

`await().untilAsserted(count==0)` can pass at the very first instant. If the defect is "no event must be emitted," wait until the upstream operation/outbox/retry reaches a terminal state or watermark, then query the DB/broker/journal within the right scope. Observing "none in 500 ms" is valid only within that window, never proof that nothing will ever publish.

Keeping the right completion boundary is part of **faithfulness**, not an optional extra you can drop to keep the test tiny.

## 24. Virtual Time vs Real Time: Minimizing Duration Without Changing Semantics

You can shrink a 15-minute business expiry to microseconds **if the policy uses an injectable Clock**. However:

- `Clock.fixed`/`MutableClock` does not change PostgreSQL `now()`.
- Kafka retention, RabbitMQ TTL, Redis TTL, and HTTP socket timeouts still run on external timers.
- Reactor `VirtualTimeScheduler` controls only operators/schedulers inside its virtualized scope.
- JUnit/Awaitility timeouts for networks/workers still run on real elapsed time.
- Spring `@Scheduled` does not automatically fire when you advance an app Clock bean unless the scheduler is explicitly driven.

When shrinking test timeouts/retries:

1. Identify which timers belong to application policy and can be virtualized.
2. Identify which timers belong to real DB/broker/HTTP clients.
3. If test config shortens dependency TTLs/backoffs, **document that this config was altered** and confirm the invariant does not depend on exact production values.
4. Do not shrink timeouts so close to CI latency that scheduler load causes flakiness.
5. If the root cause is production backoff ordering or timeout budgets, keep the relevant logic values or a proven equivalent ratio.

"The test runs fast" is worthless if fake time wiped out the retry/timing behavior that triggers the bug.

## 25. Reducing Concurrency from 20 Requests to Two Requests

For a race bug like "two enrollment rows for one business key," 20 requests are rarely necessary. If two transactions suffice to create a conflict, keep two requests and control the overlap:

```mermaid
sequenceDiagram
    participant T as JUnit gate
    participant A as Request A
    participant B as Request B
    participant DB as PostgreSQL

    T->>A: Release
    T->>B: Release
    A->>DB: SELECT no enrollment
    B->>DB: SELECT no enrollment
    A->>DB: INSERT + COMMIT
    B->>DB: INSERT/UPDATE competing
    DB-->>T: Final committed rows
```

### Two Distinct Oracles

- **Business invariant:** committed enrollments for `(tenant, student, course)` are at most 1.
- **Overlap evidence:** A and B genuinely entered the same check-then-act region or lock/transaction window together.

Without overlap evidence, a test can pass simply because A finished before B started, proving nothing about concurrency handling. When the code relies on a unique index, the DB rejects duplicates; tests should also check API responses, idempotency, and error mapping per contract, not merely row counts.

### Do Not Try to Create Concurrency with `Thread.sleep`

`Thread.sleep(50)` between two requests depends on CPU/CI load and is hard to reproduce reliably. A start latch/barrier increases overlap, yet guaranteeing both pass read-before-write requires a boundary seam or database-level coordination. Always enforce timeouts to prevent test deadlocks.

## 26. Isolating the Reproducer from Other Tests

A minimal reproducer should not create side effects on shared fixtures. Assign a dedicated namespace:

```text
testRunId = it-<uuid>
PostgreSQL schema or tenant IDs = unique per test
Kafka topic = it.enrollment.<uuid>
Kafka group = it.consumer.<uuid>
Rabbit queue = it.notifications.<uuid>
Redis prefix = it:<uuid>:
Filesystem root = @TempDir / <uuid>
WireMockServer = dynamicPort, owned by test/context
```

Depending on scope, not all of these may be needed. What matters is that **every remaining resource** has a single owner and clean teardown.

Never run `TRUNCATE CASCADE`, `redis FLUSHDB`, Kafka topic deletion, or WireMock `resetAll()` on resources shared with other tests. If a test requires destructive migrations, broker restarts, or network partitions, give it its own container/proxy.

### Cleanup After Async Work

Clean up only after:

1. HTTP requests/transactions have finished.
2. Listeners/workers have reached terminal state or stopped safely.
3. The oracle has observed final state.
4. Owner-managed consumers/subscriptions are closed.
5. File streams and connections are released.

Deleting a topic or row while a worker is still retrying can manufacture **new test-harness errors**, obscuring reproduction of the original bug.

## 27. Decision Matrix: What to Keep, What Can Be Replaced?

| Component | If Bug Mechanism Depends on It | If Only Unrelated Input/Peripheral |
| --- | --- | --- |
| HTTP API | Keep real server + HTTP client | Can invoke service/consumer directly |
| Spring AOP/transactions | Keep Spring-managed beans/proxies | Can slim context for pure logic |
| PostgreSQL | Keep engine, schema, isolation/constraints | Can use fake repo for policy tests |
| Kafka/RabbitMQ | Keep when redelivery/offset/ack/routing matter | Can publish directly to isolate handler, noting changed scope |
| Redis/cache | Keep if key/TTL/eviction is the cause | Can omit if cache does not affect the bug |
| WireMock/HTTP transport | Keep if retry/timeout/header/serialization matter | Mock adapter if external call is purely input |
| Cron scheduler | Keep if trigger/misfire is the bug | Manually trigger service if testing business cleanup only |
| Object storage | Keep if upload/presigned URL is the bug | Fake storage if unrelated |
| Concurrency | Keep overlap/interleaving causing race | Run single-threaded if bug is purely sequential |
| Full dataset | Keep only condition-triggering rows | Shrink to minimal schema-valid fixtures |

Always judge by the **failure signature**. A service may appear "unrelated to logic" yet keep a transaction open for an extra 300 ms that exposes a race; removing it can drop the timing condition. In that case, try replacing it with a controlled delay/test seam and check whether the same bug mechanism still triggers, rather than dragging along an entire external service solely for its latency.

## 28. Using A/B Controls to Verify a Cut Is Valid

When removing dependency X:

1. Run the baseline with X, recording signature and state.
2. Replace X with a test double or remove it entirely.
3. Run the candidate with the **same trigger, seed, and business IDs under an equivalent strategy**.
4. Compare failure type, business invariant, transaction timing, and boundary evidence.
5. If the candidate still fails the exact same way, X may be unnecessary for this reproducer.
6. If it stops failing, do not immediately assume X holds the bug; latency, wiring, or lifecycle may have changed. Continue A/B controls or restore X.

### Categorizing Outcomes Instead of Binary Pass/Fail

| Candidate Result | Meaning |
| --- | --- |
| `SAME_FAILURE` | Reduction acceptable after sufficient verification runs |
| `DIFFERENT_FAILURE` | Candidate violated a precondition or introduced a new error |
| `PASS_STABLE` | Likely removed the cause or eliminated the trigger condition |
| `PASS_INTERMITTENT` | Insufficient data; likely a subtle race |
| `INFRA_FAILURE` | No evidence regarding the original bug |
| `INCOMPLETE_OBSERVATION` | Probe/barrier failed to fire; inconclusive |

Maintain a reduction changelog:

```text
Candidate C0: 5 services + DB + Kafka, 2 notifications => SAME_FAILURE
C1: remove object storage => SAME_FAILURE
C2: remove catalog HTTP => SAME_FAILURE
C3: remove outbox publisher, publish direct => SAME_FAILURE
C4: replace Kafka with mock => PASS_STABLE; restore broker
C5: drop dedup constraint => DIFFERENT_FAILURE; restore constraint
Result: Kafka listener + PostgreSQL + notification WireMock
```

Conclusions should explicitly state "this reproducer proves consumer idempotency" rather than claiming "the outbox publisher is bug-free" just because the publisher was cut from the test.

## 29. Making It Runnable Locally and in CI via an Execution Contract

A minimal test is useful only if someone else can rerun it under the same conditions. Record:

```yaml
reproducer:
  name: "DuplicateNotificationReproIT"
  targetFailure: "duplicate logical notification for same eventId"
  gradleTask: ":backend:integrationTest"
  selector: "com.example.it.DuplicateNotificationReproIT"
  sourceCommit: "<commit-sha>"
  javaRuntime: "21"
  springProfile: "integration"
  parallelism:
    junit: "disabled for this deterministic reproducer"
    gradleForks: 1
  dependencies:
    postgres: "<pinned image reference>"
    kafka: "<pinned image reference>"
    wireMock: "test owned dynamic port"
  fixture:
    namespace: "generated per run"
    seed: 41852
    requiresCommittedData: true
  observation:
    - "two consumer attempts for eventId"
    - "one committed notification job expected"
  artifacts:
    - "JUnit XML"
    - "eventId + topic/offset evidence"
    - "PostgreSQL rows"
    - "WireMock journal"
```

These parameters are a template; task names, test classes, and container refs must come from the real project. Never store secrets or personal data in an execution contract.

### Example Single-Class Run Commands

Linux/macOS:

```bash
./gradlew :backend:integrationTest \
  --tests 'com.example.it.DuplicateNotificationReproIT' \
  --stacktrace
```

Windows PowerShell:

```powershell
.\gradlew.bat :backend:integrationTest --tests "com.example.it.DuplicateNotificationReproIT" --stacktrace
```

These are **illustrative commands**, not executed while authoring this lesson. Ensure the task exists and JUnit XML actually shows executed tests; Gradle exiting 0 with 0 tests is not evidence of a reproducible regression.

## 30. From Reproducer to Maintainable Regression Test

Once the bug is fixed:

1. Keep the business invariant and necessary boundaries as a long-term test.
2. Remove fault injection **used solely to force the bug** if it no longer serves regression value; or keep it clearly named "recovery after offset commit failure" when that itself is a requirement.
3. Eliminate fragile sleeps and tight thresholds; use barriers/terminal markers.
4. Enforce dedicated namespaces and idempotent cleanup.
5. Verify baseline green on fixed code and red on old code if safe to validate (*mutation/bug repro validation*).
6. Run repeatedly with JUnit method/class parallelism enabled to verify stability.
7. Name the test after the invariant rather than a ticket number or cryptic symptom.
8. Capture artifacts on failure: correlation IDs, DB state, broker offsets, and request journals.
9. Place the test in the right layer/task; do not cram every reproducer into a heavy E2E suite when a slice proves the invariant.
10. Document why each dependency is kept in a short comment or test doc so a future maintainer does not "simplify" away the critical boundary.

### Maintenance Plan When a Bug Cannot Yet Be Reproduced

If a bug appeared only in CI, do not merge a reproducer that **always passes** and declare regression coverage added. You may retain a temporary diagnostic test in a separate task/profile with an owner, expiry deadline, and evidence requirements. Never quarantine indefinitely or discard CI evidence.

## 31. Practice Exercise: Shrinking a Duplicate Notification Bug

### Context

An end-to-end test involves six services, PostgreSQL, Redis, Kafka, WireMock, and object storage. Failure signature: a retried `EnrollmentCreated` event produces two `notification_jobs` rows with the same `eventId`. CI runs sharded and fails 1 in 10 runs.

### Practice Tasks

1. Capture the CI execution record: commit, Gradle task, JUnit selector, JDK, Spring profile, images, retry policy, and parallel settings.
2. Record the failure signature including event ID, DB row count, HTTP journal count, and consumer state.
3. Draw the graph API → DB/outbox → Kafka → consumer → notification DB/HTTP.
4. Formulate two hypotheses: duplicate producer publish vs broken consumer idempotency.
5. Shrink fixtures to one tenant, one student, one course, and one logical event ID; commit them.
6. Remove object storage and verify `SAME_FAILURE`.
7. Remove catalog HTTP via pre-seeded fixtures and verify.
8. Try publishing directly to Kafka to isolate the consumer. If the signature persists, state explicitly that this **does not prove the producer is bug-free**.
9. Try real Kafka with one record redelivered due to a fault; compare with sending two records sharing a logical ID.
10. Keep real PostgreSQL schema/unique constraints and transaction manager.
11. When the HTTP side effect is the oracle, configure WireMock through the real gateway with a positive control.
12. Wait for two consumer attempts or a terminal marker before querying final state.
13. Reduce concurrent requests/partitions to the minimum still triggering the defect.
14. Run baseline and candidates repeatedly; record `SAME_FAILURE`/`DIFFERENT_FAILURE`/`PASS`.
15. Assign dedicated namespaces for DB/topic/group/HTTP journal; verify zero interference in the full suite.
16. After fixing the bug, turn the final candidate into a regression test and verify CI stability.

### Given–When–Then

| Case | Given | When | Then |
| --- | --- | --- | --- |
| CI Baseline | Full workflow | Kafka replay | Reproduces exact duplicate notification signature |
| Without object storage | Same business event | Replay | Signature unchanged if storage is unrelated |
| Without catalog HTTP | Committed course fixture | Replay | Same failure if catalog only supplied inputs |
| Kafka replaced by mock | No broker/offset | Direct listener call | Cannot claim redelivery was tested |
| Real PostgreSQL | Constraints/dedup schema | Two deliveries | Business effect <= 1 after fix |
| Real Kafka | Record received twice by listener | Commit/redelivery | Proves same event ID and boundary |
| WireMock | App gateway points to stub | Processing event | Request journal reflects outbound attempts |
| Worker incomplete | Probe count not yet 2 | DB query | Do not conclude prematurely |
| Uncommitted fixture | Consumer reads | Setup probe | Setup/transaction visibility failure |
| Full-suite run | Dedicated test namespace | Parallel execution | Does not affect other tests' DB/topics |
| Cleanup A | Namespace B still active | Delete A | B is not deleted by mistake |
| Fixed code | Minimal reproducer | Repeated runs | Invariant holds and test is stable |

### Self-Assessment Questions

1. What is a **minimal faithful integration reproducer**?
2. Why can replacing Kafka with a mock lose an idempotency bug caused by redelivery?
3. How does a failure signature differ from the final assertion?
4. Why must CI logs and commit details be captured before shrinking a test?
5. If removing catalog HTTP makes the failure vanish, can you immediately conclude catalog contains the bug?
6. Why must a Kafka test prove the consumer processed the event a second time before asserting DB count?
7. Is sending two records with the same event ID equivalent to the broker redelivering the same record?
8. When can you drop the HTTP API from a test while preserving the exact failure?
9. Why can a `@Transactional` test fixture be invisible to worker threads?
10. For a check-then-insert race, does a start latch guarantee interleaving at the SQL boundary?
11. If production uses PostgreSQL, what semantics can switching to H2 lose?
12. Why cannot `Clock.fixed` fast-forward Kafka retention or Redis TTL?
13. When is a WireMock request journal stronger than a Mockito mock?
14. How do you distinguish a false negative from observing the wrong topic vs never publishing?
15. When cutting a component triggers `Connection refused`, is that the same failure?
16. How should reduction be evaluated when a reproducer fails only 1 in 20 times?
17. Is the test with the fewest lines always the best reproducer?
18. What metadata must be saved so local and CI runs execute the same reproducer?
19. When should fault injection remain in a long-term regression test?
20. Why verify post-commit results from an independent connection/transaction?
21. Why can running cleanup while a consumer is still retrying produce false failures?
22. How do you turn a reproducer into a maintainable asset instead of a throwaway script nobody understands?

## 32. Checklist Before Accepting a Minimal Reproducer

- [ ] Business invariant and failure signature are explicitly described.
- [ ] Failing baseline exists with evidence from the exact commit, task, and profile.
- [ ] Failure mechanism and trigger → observation path are mapped clearly.
- [ ] Dependencies/fixtures are trimmed only after verifying the same failure.
- [ ] DB engine and transaction semantics are preserved when the bug depends on the database.
- [ ] Broker redelivery/ack/offset semantics are not mocked when they cause the failure.
- [ ] HTTP adapter/network boundaries stay real when timeouts/retries/headers are central.
- [ ] Spring proxies, transactional annotations, and security filters are preserved when relevant.
- [ ] Minimal fixtures still satisfy schema, FKs, and unique constraints.
- [ ] Fixtures are committed before server/consumer threads access them.
- [ ] Each test owns its own namespace for rows, topics, groups, queues, caches, and files where used.
- [ ] Producers, consumers, and subscriptions are ready before triggering.
- [ ] Async effect assertions have terminal/completion evidence.
- [ ] Negative oracles do not merely poll empty or assert zero count immediately.
- [ ] Physical deliveries/attempts are distinguished from logical business effects.
- [ ] Faults are injected at the exact failure phase without changing the error class.
- [ ] Virtual clocks and external dependency timers are not conflated.
- [ ] Positive controls exist for the right DataSource, topic, and HTTP gateway.
- [ ] Concurrency is controlled at the right boundary without guesswork sleeps.
- [ ] Passing a few runs of a rare failure is not treated as ruling out the cause.
- [ ] Report records candidate reductions and `SAME_FAILURE`/`DIFFERENT_FAILURE` results.
- [ ] Cleanup deletes only owner resources after background completion.
- [ ] Gradle/JUnit selector, commit, image refs, and local/CI commands are explicit.
- [ ] Tests are genuinely discovered and executed, not merely Gradle exit 0.
- [ ] After the fix, the reproducer becomes a stable regression test named after its invariant.
- [ ] Specialized academic Content QA is not run during the authoring phase; the subsequent QA workflow handles domain review.

## 33. Summary

**A trustworthy minimal reproducer is small in scope yet exact in integration boundaries.** Trimming unrelated data, requests, and dependencies speeds up root-cause analysis; dropping PostgreSQL transactions, Kafka offsets/redelivery, HTTP transport, or Spring proxies when they drive the defect turns the integration test into a different test and invites false greens.

Start with **failure signature + causal graph**, shrink one dimension at a time using controlled delta debugging, keep the business invariant and post-commit oracle, await async completion via barriers/terminal evidence, and re-measure stability under the exact same command and environment. Use JUnit, Spring TestContext, Testcontainers, fixture namespaces, and owner-scoped cleanup to transform elusive CI failures into concise, diagnosable, and long-term maintainable regression tests that faithfully verify real interactions across API, service, database, messaging, and external dependencies.
