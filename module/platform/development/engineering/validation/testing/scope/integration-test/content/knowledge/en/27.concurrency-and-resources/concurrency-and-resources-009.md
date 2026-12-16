# Scope Boundaries of Integration Tests vs Load Testing

> **Chapter:** Concurrency and Resources  
> **Module:** `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` — learn to design integration tests verifying real interactions across API, service, database, messaging, and external dependencies; practice JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation to build a stable CI suite.

## Learning Objectives

After this lesson, you will be able to:

1. **Clearly separate goals:** integration tests verify component interactions and business invariants across boundaries; load tests measure system capacity under a defined workload.
2. Distinguish integration, contract, end-to-end, smoke performance, benchmark, load, stress, spike, soak/endurance, and capacity tests; never apply one pass/fail standard to all.
3. Explain why **two requests competing for one seat** can prove atomicity/idempotency yet **cannot** prove the system sustains 500 RPS, p95 latency, or hours of operation.
4. Design JUnit/Spring Boot/Testcontainers tests observing **real HTTP, real DB commits, real transactions, and real Kafka/proxies when needed** with deterministic results untied to CI runner timing.
5. Use controlled concurrency to verify invariants (no oversell, one effect per `requestId`), without turning every integration test into a mini load test.
6. Choose load-test metrics: throughput, concurrency, latency distributions, error budgets, saturation, connection pools, CPU/GC, DB locks, and messaging lag.
7. Write performance acceptance criteria specifying **workload, environment, duration, warm-up, baseline, measurement, error classification, and confidence**.
8. Explain pitfalls: p95 from tiny samples, `Thread.sleep` instead of load generators, mixing fault injection with capacity, unstable CI hardware, coordinated omission, and noisy shared data.
9. Propose a tiered CI/CD pipeline: fast integration tests on pull requests; performance smoke/baselines in controlled environments; scheduled or pre-release load/soak/stress tests.
10. Write honest reports: what was **proven**, what remains **unproven**, environment limits, and follow-up testing handed to performance/reliability teams.

## 1. Which Test Type Does “Two Concurrent Requests” Belong To?

Suppose an Enrollment API accepts course registrations for a class with **one seat** left. Two learners A and B send HTTP requests concurrently:

```text
POST /courses/{courseId}/enrollments

Request A: requestId=KA, learner=A
Request B: requestId=KB, learner=B
KA != KB

Database before:
  course_capacity.remaining = 1
  enrollments for course = 0
```

A **concurrency integration test** seeks to prove:

- Both requests execute through the real Spring HTTP controller/service and PostgreSQL.
- Between the two responses, exactly one returns `201 Created` and the other returns `409 Conflict` per contract.
- After transaction commit: `remaining=0` and **exactly one enrollment**.
- The losing request leaves no enrollment or outbox event.
- If retrying with the **same `requestId`** after a lost response, the idempotency policy creates no second enrollment.
- DB/collision errors map to valid responses rather than false successes.

You do not need thousands of requests to prove these invariants. What matters is **creating contention on the exact resource** and checking post-commit data.

A **load test** asks different questions:

- At 100, 500, or 1,000 requests/second, what are p50/p95/p99 latencies?
- What are success/error rates when most requests enroll validly while a slice hits full courses?
- Do Hikari connection pools, PostgreSQL CPU, row locks, Tomcat worker threads, and Kafka outbox backlogs saturate?
- After 15–30 minutes, does throughput stay flat while heap/GC and queues avoid unbounded growth?
- With 10× more learners/courses, do queries/indexes degrade?
- How fast does the system survive and recover from a traffic spike?

**A green integration test is not a performance certificate. A load test hitting target throughput also does not prove zero races or zero lost business events.** Both test categories complement each other.

## 2. Defining Scope: Goals, Inputs, Oracles, Conclusions

| Criterion | Integration Test | Load / Performance Test |
| --- | --- | --- |
| **Primary Goal** | Verify components interact properly | Evaluate system under defined workload and resource conditions |
| **Scope** | API ↔ service ↔ PostgreSQL ↔ Kafka/providers as needed | End-to-end/critical paths under concurrency, request mix, and duration |
| **Inputs** | Small, tightly controlled fixtures, distinct request IDs | Workload model with distributions, arrival rates, duration, large datasets |
| **Concurrency** | Two or a few requests sufficient to force races | Many virtual users or arrival rates per target |
| **Oracle** | Responses, committed state, invariants, event payloads, idempotency | Throughput, latency percentiles, errors, saturation, stability, recovery |
| **Determinism** | Expected deterministic per contract | Statistical distributions requiring baselines and variance bounds |
| **Runtime** | Usually short, suitable per PR | Includes warm-up, steady state, spike/soak per scenario |
| **Environment** | Testcontainers, dynamic ports, isolated fixtures | Controlled resources, production-like topology/replicas |
| **Bugs Caught** | Broken rollbacks, wrong API mapping, duplicate consumers, lost events | Bottlenecks, tail latency, saturation, throughput collapse, memory leaks |
| **Conclusion Limit** | Cannot extrapolate production capacity | Cannot prove all business invariants without semantic assertions |

### 2.1. Examples of Matching Questions to Test Types

| Question | Preferred Test | Why |
| --- | --- | --- |
| “Does a committed order have a matching outbox record?” | Integration | Atomicity across two SQL writes |
| “Do two requests for the last seat oversell?” | Concurrent integration | Invariant under a specific concurrent schedule |
| “Does retrying a Kafka event create two invoices?” | Integration + redelivery test | Inbox/business idempotency |
| “Does the API keep p95 under 300 ms at 200 RPS?” | Load test | Requires large samples and a workload |
| “Did this build introduce an abnormally slow query vs baseline?” | Performance smoke/regression | Needs stable environment/baseline |
| “Does the system survive a spike from 50 to 800 RPS?” | Spike/stress | Recovery, queues, and autoscaling |
| “Does running 8 hours steadily grow heap?” | Soak/endurance | Time-dependent memory/resource leaks |
| “Is a new JSON serialization function faster than the old one?” | Microbenchmark/JMH | Avoid network/container noise when isolating CPU code |
| “Can the system process a 10M-row migration within SLA?” | Data-volume performance test | Data scale and query plans |
| “Does the app recover after a PostgreSQL restart?” | Resilience integration/chaos | Controlled fault boundaries and recovery |

### 2.2. Never Equate “Concurrent Test” with “Load Test”

A concurrent test only means **at least two activities overlap at an observed point**. A load test requires a workload model, e.g.:

```text
Steady state: 200 arrival requests/second
Duration: 15 minutes + warm-up
Mix:
    80% create enrollment (course has capacity)
    15% list/lookup enrollment
     5% expected conflict on full courses
Traffic distribution:
    courses follow skewed popularity distribution
Environment:
    two application replicas, one PostgreSQL instance,
    same deployed config as baseline
Measurements:
    p50/p95/p99, achieved RPS, error rate by category,
    CPU/GC, Hikari pool, DB locks, Kafka lag
```

This is an **illustrative workload**, not a universal SLO or threshold across all products.

## 3. Related Testing Taxonomy

### 3.1. From Integration to Performance Variants

| Type | Core Question | Success Signal | Avoid Inferring |
| --- | --- | --- | --- |
| Component/service test | Does one service/adapter's logic work? | Module assertions | Real network/DB guarantees |
| Contract test | Do producer and consumer share API/schema expectations? | Schemas/examples/compatibility | Provider performance |
| Integration test | Do boundaries communicate and commit properly? | Durable state + contract outcomes | Max throughput |
| End-to-end test | Does a multi-service flow complete? | Business final state | Capacity under load |
| Concurrency integration | Do invariants hold when requests overlap? | No races/duplicates/oversells | Support for 1,000 concurrent users |
| Performance smoke | Any glaring regressions under light load? | Results within wide thresholds vs baseline | Production capacity |
| Load test | Does it handle expected load? | SLOs under steady workload | Every failure window covered |
| Stress test | Where does degradation occur past design limits? | Graceful degradation, zero data corruption | Every request still succeeds |
| Spike test | How are sudden traffic surges/drops handled? | Queues, backpressure, recovery time | Steady RPS equivalence |
| Soak/endurance | Do leaks or slowdowns emerge over long runs? | Stable memory/throughput/errors over time | Peak test equivalence |
| Capacity/scalability | How do extra replicas/data affect scaling? | Throughput/latency per resource unit | Linear scaling by default |
| Chaos/resilience | Does it recover when dependencies fail? | Recovery/invariants across faults | High-load behavior if injected under light traffic |

### 3.2. Combining Them Requires Separate Criteria

A **load test with semantic checks** can simultaneously verify error responses, zero duplicate payments, and post-workload DB invariants. When doing so:

- Load generators must not reuse one `requestId` across all virtual users.
- Avoid scanning the whole DB between every request, which skews performance profiles.
- Run post-test business invariant verification in batches/by correlation after workload stops.
- Allow enough time for eventual consistency/outbox/consumers per SLA.
- Count only **unexpected errors** against error budgets; `409` on full courses can be an expected business response rather than broken infra.
- If intentionally creating conflicts/lock contention, clarify whether that tests a “hot key” stress goal or realistic distribution.

A PR integration test can also log its duration metric, yet **that timing never turns it into a load test**.

## 4. What Integration Tests Must Prove Clearly

### 4.1. Real Boundaries and Controlled Inputs

A strong integration test typically includes:

- Real Spring context and scoped MVC/WebFlux stack.
- Real PostgreSQL/MySQL/Redis/Kafka via Testcontainers when engine/protocol accuracy matters.
- Real migrations, schemas, transactions, and connection pools per test config.
- Small synthetic fixtures with distinct business keys and correlation IDs.
- WireMock or sandboxes for external dependencies when testing HTTP contracts/failures.
- Assertions on both sides of the boundary: request/response and durable state.
- Cleanup scoped strictly to test-owned data, avoiding `TRUNCATE` on shared DBs.
- Bounded Awaitility/barriers instead of `Thread.sleep`.
- Zero false greens caused by mocking the exact dependency under test.

### 4.2. Concurrency Integration Tests Have Deterministic Oracles

With `course_capacity.remaining=1`, two transactions execute an atomic conditional update:

```sql
UPDATE course_capacity
SET remaining = remaining - 1
WHERE course_id = ?
  AND remaining > 0;
```

PostgreSQL guards row-level updates and re-evaluates the condition under `READ COMMITTED` after concurrent updates settle. With two distinct business intents, one update yields row count 1 and the other yields 0 once capacity hits zero.

Within the **same transaction**, the service creates the enrollment and, if messaging applies, inserts the outbox row. If inserting fails, the decrement rolls back. Tests can assert exact post-commit counts and state without measuring throughput.

### 4.3. Never Use Latency to Prove Correctness

Wrong:

```java
long started = System.currentTimeMillis();
var response = http.postForEntity("/enrollments", command, String.class);

assertThat(response.getStatusCode())
    .isEqualTo(HttpStatus.CREATED);
assertThat(System.currentTimeMillis() - started)
    .isLessThan(100); // Assumed CI performance benchmark.
```

This fails from Docker cold starts, JVM JIT, GC, CI CPU contention, DNS/container readiness, or virtual networking. Conversely, a 30 ms response does not prove DB commits or consumer effects succeeded.

Replace with:

```java
var response = http.postForEntity(
    "/enrollments", command, String.class);

assertThat(response.getStatusCode())
    .isEqualTo(HttpStatus.CREATED);

// Query real DB after server transaction commits.
assertThat(countEnrollmentsForRequest(requestId))
    .isEqualTo(1);
```

For asynchronous effects, await business state via bounded polling. Awaitility's `atMost(20s)` is a **test deadline**, never a p95 latency claim.

### 4.4. Integration Tests Do Not Prove “Fewer Queries Scale”

A DB test can count queries to confirm no N+1 on a fixed fixture, yet:

- Counts/latencies on 3 rows say nothing about 3 million rows.
- Query planners and index choices shift as tables grow and histograms change.
- Query count = 2 does not ensure either query is fast.
- Indexes tailored for production distributions may be ignored on tiny fixtures.

Separate correctness integration tests, SQL query-plan/data-volume tests, and load tests using representative datasets.

## 5. What Load Tests Must Explicitly Define

### 5.1. Workload Model

A meaningful load test specification includes:

1. **Endpoint mix:** GET/POST, reads/writes, searches, invalid requests.
2. **Arrival model:** requests per second vs virtual-user loops (open vs closed models).
3. **Concurrency:** real in-flight requests and worker capacity.
4. **Duration:** warm-up, steady load, ramp/spike, cooldown.
5. **Dataset:** counts of users, courses, enrollments, hot keys, tenant skew.
6. **Environment:** replicas, CPU/RAM, DB size, connection pools, broker partitions.
7. **Dependencies:** provider sandboxes/fakes, caches, rate limits, external quotas.
8. **State cleanup:** data retention, per-run namespaces, quota/capacity reset policies.
9. **Observability:** HTTP, DB, Kafka, JVM, host, and network metrics.
10. **Success criteria:** expected response mix, latency percentiles, throughput, and recovery.

Without these, a pretty p95 chart cannot even be **compared across two runs**.

### 5.2. Open vs Closed Load Models

**Closed model:** N virtual users loop: send request, await response, think, repeat. When the server slows down, the loop slows down too; achieved RPS drops. This risks **coordinated omission**: the server stalls yet the generator backs off, hiding part of the tail latency.

**Open model:** generates requests at a target arrival rate, e.g., 200 req/s, largely independent of prior responses completing. When the server slows, in-flight requests and queues grow. Requires sufficient generator capacity and monitoring **dropped iterations**/generator saturation to confirm full traffic was offered.

Neither model is universally superior. Pick based on real client behavior and test goals; always document the model so comparisons stay meaningful.

### 5.3. Concurrency, Throughput, and Latency Are Related Yet Distinct

For relatively stable systems, Little's Law serves as a reference:

\[
L = \lambda W
\]

where:

- \(L\): average number of in-flight requests in the system.
- \(\lambda\): average throughput (requests/second).
- \(W\): average time spent in the system (seconds).

Example: 100 requests/second at 0.2 seconds average response time yields roughly 20 average in-flight requests under steady-state conditions.

Never infer “20 concurrent users = 100 RPS” if users have think time, don't hold one request in flight continuously, or the system isn't in steady state.

## 6. Performance Metrics Differ from Correctness Assertions

### 6.1. HTTP Metrics

| Metric | Question | Notes |
| --- | --- | --- |
| Offered/requested RPS | How much did the generator **try** to send? | Differs from achieved rate if generator chokes |
| Achieved throughput | How many req/s did the server complete? | Measured for the specific workload |
| p50 | How does a typical request behave? | Does not reflect the tail |
| p95/p99 | Where do the slowest 5%/1% begin? | Needs large samples and explicit aggregation |
| Error rate | What fraction failed outside contract? | Exclude expected 409/validation rejections |
| Timeout rate | How many requests missed deadlines? | Ambiguous outcome for POST |
| In-flight requests | How much parallel work is active? | Inspect alongside pools/queues |
| Queue wait time | How long waited before processing? | Climbs when pools saturate |
| Recovery time | How fast does baseline return after spikes/outages? | Measured per explicit definition |

### 6.2. Saturation and Dependency Metrics

| Dependency | Key Observations | Warning Sign |
| --- | --- | --- |
| Spring MVC | Active threads, request queue, 5xx | Worker starvation |
| WebFlux/Netty | Event-loop blocking, pending tasks | Blocked event loops |
| Hikari | Active/idle/pending connections, acquisition time | Pool exhaustion/leaks |
| PostgreSQL | CPU, locks, slow queries, deadlocks, transactions, WAL | Lock contention / I/O |
| JVM | Heap, allocation, GC pauses, CPU, threads | Memory/GC bottlenecks |
| Redis | Hit rates, latency, evictions, command errors | Cache avalanches/misses |
| Kafka producer | Send latency, retries, errors, buffer availability | Broker/backpressure |
| Kafka consumer | Lag, processing duration, rebalances, DLT | Downstream falling behind |
| Outbox relay | Pending counts, oldest age, publish attempts | Eventual-consistency backlogs |
| HTTP provider | Latency, 429/503, timeouts, quotas | External rate limits |

### 6.3. Percentiles Are Not Single JUnit Test Deadlines

A check like:

```java
assertThat(System.nanoTime() - started)
    .isLessThan(Duration.ofMillis(200).toNanos());
```

measures **one observation** in a noisy environment. It gives no p95/p99 and flakes constantly on shared CI.

Asserting p95 < 300 ms on workload X requires enough samples, defined aggregation methods, warm-up, steady state, and stable environments. With only 5 requests, p95 is a noisy order statistic offering zero tail guarantees.

### 6.4. Classifying Expected Conflicts

An enrollment load test might intentionally send 5% of traffic to full courses. `409` there is an **expected business rejection**, not a service availability failure.

Reports should split:

```text
valid business successes
expected domain rejections
unexpected 4xx
unexpected 5xx
network errors
timeouts
generator dropped/late requests
```

Lumping all non-2xx into “error rate” misjudges the system. Conversely, if an SLO specifies successful enrollment percentage across total traffic, follow that SLO definition strictly rather than discarding inconvenient samples.

## 7. CI Boundaries: Deadlines in the Right Place

### 7.1. Deadlines Waiting for Eventual State Are Not Performance SLOs

A Kafka integration test might run:

```java
await()
    .atMost(Duration.ofSeconds(20))
    .pollInterval(Duration.ofMillis(200))
    .untilAsserted(() -> {
        assertThat(
            projectionRepository.findByEnrollmentId(enrollmentId))
            .isPresent();
    });
```

This keeps the test from hanging forever and minimizes flakiness. Even if 99% of runs take 2 s, a 12 s run still PASSes under the goal of **eventual consistency correctness within a generous test deadline**.

Never interpret PASS as **p99 <= 20 s** or “the Kafka consumer meets a 20-second SLA”. Measuring downstream lag needs timestamps/correlation, sufficient samples, and realistic workloads.

### 7.2. Lost Responses After Commit Are Resilience, Not Just Latency

If a REST POST times out:

- The DB may have committed.
- Retries with the same `Idempotency-Key` must return the logical result or reconcile.
- Never create duplicate enrollments.
- Load tests track timeout rates and post-conditions.
- Integration tests inject the exact failure window to prove recovery.

A single timeout during concurrent requests **does not** establish throughput or availability.

### 7.3. Shared CI Runners Cause Latency Variance

CI runners experience fluctuations from:

- CPU scheduling/quotas, noisy neighbors, JVM JIT/warmup.
- Docker cold starts, registry pulls, container I/O.
- GC, OS page caches, disk latency, PostgreSQL VACUUM.
- Network virtualization, DNS, port allocation.
- Hikari pool/cache warmup states.

Hence integration tests should assert **business invariants** within reasonable deadlines rather than hardcoding “must finish under 50 ms” to grade correctness.

## 8. Concurrent Integration Testing on a Real Resource

### 8.1. Design the Oracle First

Given: course `C` has `remaining=1`; zero enrollments for C.

When: two HTTP requests with **different `requestId`s** and the same course ID release from a gate **before starting DB transactions**.

Then:

1. Response statuses form the unordered set `{201, 409}`.
2. Upon completion: `remaining = 0`.
3. Exactly one committed enrollment belonging to one of the two `requestId`s.
4. With an outbox, exactly one `EnrollmentCreated` logical event for the winner.
5. Zero persisted data from the losing request.
6. All futures/executors terminate before deleting fixtures.

### 8.2. Illustrative PostgreSQL Schema

```sql
CREATE TABLE course_capacity (
    course_id UUID PRIMARY KEY,
    remaining INTEGER NOT NULL CHECK (remaining >= 0)
);

CREATE TABLE enrollments (
    enrollment_id UUID PRIMARY KEY,
    course_id UUID NOT NULL
        REFERENCES course_capacity(course_id),
    request_id UUID NOT NULL UNIQUE,
    learner_sub VARCHAR(160) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL
        DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX ix_enrollments_course
    ON enrollments(course_id);
```

If the domain allows N enrollments per course, do not put `UNIQUE(course_id)`; that would break the model. If a course seat is an exclusive slot, business keys/indexes differ.

### 8.3. Atomic Service Using `@Transactional`

```java
import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

class CourseFull extends RuntimeException {
    CourseFull() { super("Course has no seats"); }
}

@Service
class EnrollmentCapacityService {

    private final JdbcTemplate jdbc;

    EnrollmentCapacityService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public UUID enroll(
            UUID courseId, UUID requestId, String learnerSub) {

        int changed = jdbc.update("""
            UPDATE course_capacity
            SET remaining = remaining - 1
            WHERE course_id = ?
              AND remaining > 0
            """, courseId);

        if (changed != 1) {
            throw new CourseFull();
        }

        UUID id = UUID.randomUUID();
        jdbc.update("""
            INSERT INTO enrollments(
                enrollment_id, course_id, request_id, learner_sub)
            VALUES (?, ?, ?, ?)
            """, id, courseId, requestId, learnerSub);
        return id;
    }
}
```

Both capacity update and enrollment insert share one transaction. If INSERT fails, decrement rolls back. **This illustrative service protects two intents with different keys**, yet does not implement idempotent replay for the **same `requestId`**; supporting replays requires durable key claims/results and explicit policy.

### 8.4. Gate Placed Before the Service Transaction

```java
interface RequestGate {
    void beforeService();
}

@Component
class NoopRequestGate implements RequestGate {
    @Override
    public void beforeService() {}
}

final class TwoArrivalGate implements RequestGate {

    private final CountDownLatch arrived =
        new CountDownLatch(2);
    private final CountDownLatch proceed =
        new CountDownLatch(1);

    @Override
    public void beforeService() {
        arrived.countDown();
        try {
            if (!proceed.await(8, TimeUnit.SECONDS)) {
                throw new IllegalStateException(
                    "Two-arrival gate timed out");
            }
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException(e);
        }
    }

    boolean awaitBoth() throws InterruptedException {
        return arrived.await(6, TimeUnit.SECONDS);
    }

    void release() {
        proceed.countDown();
    }
}
```

The gate has a deadline; tests create **a dedicated gate per class/context**. In Spring MVC/Tomcat, at least two server request threads are needed; in WebFlux/Netty, **never block the event loop** with a latch. Instead use non-blocking barriers or an appropriate boundary on a worker scheduler. A pre-transaction gate lets two requests enter together, yet **does not prove SQL UPDATE instruction-level overlap**.

### 8.5. Thin Controller and 409 Mapping

```java
import java.util.UUID;
import org.springframework.http.*;
import org.springframework.web.bind.annotation.*;

record EnrollRequest(String learnerSub) {}
record EnrollResult(UUID enrollmentId) {}

@RestController
@RequestMapping("/courses")
class EnrollmentCapacityController {
    private final RequestGate gate;
    private final EnrollmentCapacityService service;

    EnrollmentCapacityController(
            RequestGate gate, EnrollmentCapacityService service) {
        this.gate = gate;
        this.service = service;
    }

    @PostMapping("/{courseId}/enrollments")
    ResponseEntity<EnrollResult> enroll(
            @PathVariable UUID courseId,
            @RequestHeader("Idempotency-Key") UUID requestId,
            @RequestBody EnrollRequest input) {

        gate.beforeService();

        UUID id = service.enroll(
            courseId, requestId, input.learnerSub());

        return ResponseEntity.status(HttpStatus.CREATED)
            .body(new EnrollResult(id));
    }

    @ExceptionHandler(CourseFull.class)
    ResponseEntity<ProblemDetail> full(CourseFull ex) {
        return ResponseEntity.status(HttpStatus.CONFLICT)
            .body(ProblemDetail.forStatusAndDetail(
                HttpStatus.CONFLICT, "Course full"));
    }
}
```

This demo focuses on transactions/concurrency. In production, never trust `learnerSub` from the body as authenticated identity; enforce Spring Security/authorization, Bean Validation, tenant scoping, duplicate-request handling, and rate limiting.

### 8.6. Request-Layer and Database-Layer Integration Test

```java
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
@Import(EnrollmentConcurrencyIT.GateConfig.class)
@DirtiesContext(classMode =
    DirtiesContext.ClassMode.AFTER_CLASS)
class EnrollmentConcurrencyIT {

    @Container
    @ServiceConnection
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @TestConfiguration(proxyBeanMethods = false)
    static class GateConfig {
        @Bean @Primary
        TwoArrivalGate twoArrivalGate() {
            return new TwoArrivalGate();
        }
    }

    @Autowired TestRestTemplate http;
    @Autowired JdbcTemplate jdbc;
    @Autowired TwoArrivalGate gate;

    ResponseEntity<String> send(
            UUID courseId, UUID requestId, String learner) {
        HttpHeaders headers = new HttpHeaders();
        headers.setContentType(MediaType.APPLICATION_JSON);
        headers.set("Idempotency-Key", requestId.toString());

        return http.exchange(
            "/courses/" + courseId + "/enrollments",
            HttpMethod.POST,
            new HttpEntity<>(
                new EnrollRequest(learner), headers),
            String.class);
    }

    @Test
    void lastSeatIsNotOversold() throws Exception {
        UUID courseId = UUID.randomUUID();
        UUID requestA = UUID.randomUUID();
        UUID requestB = UUID.randomUUID();

        // JdbcTemplate on test thread commits fixture before HTTP.
        jdbc.update("""
            INSERT INTO course_capacity(course_id, remaining)
            VALUES (?, 1)
            """, courseId);

        ExecutorService clients =
            Executors.newFixedThreadPool(2);

        try {
            Future<ResponseEntity<String>> a = clients.submit(
                () -> send(courseId, requestA, "learner-it-A"));
            Future<ResponseEntity<String>> b = clients.submit(
                () -> send(courseId, requestB, "learner-it-B"));

            // Prove both server handlers reached the same gate.
            assertThat(gate.awaitBoth()).isTrue();
            gate.release();

            var resultA = a.get(12, TimeUnit.SECONDS);
            var resultB = b.get(12, TimeUnit.SECONDS);

            assertThat(List.of(
                resultA.getStatusCode(),
                resultB.getStatusCode()))
                .containsExactlyInAnyOrder(
                    HttpStatus.CREATED,
                    HttpStatus.CONFLICT);

            Integer remaining = jdbc.queryForObject("""
                SELECT remaining FROM course_capacity
                WHERE course_id = ?
                """, Integer.class, courseId);

            Integer count = jdbc.queryForObject("""
                SELECT COUNT(*) FROM enrollments
                WHERE course_id = ?
                """, Integer.class, courseId);

            UUID winner = jdbc.queryForObject("""
                SELECT request_id FROM enrollments
                WHERE course_id = ?
                """, UUID.class, courseId);

            assertThat(remaining).isZero();
            assertThat(count).isEqualTo(1);
            assertThat(winner).isIn(requestA, requestB);
        } finally {
            gate.release();
            clients.shutdown();
            if (!clients.awaitTermination(
                    12, TimeUnit.SECONDS)) {
                clients.shutdownNow();
            }

            jdbc.update(
                "DELETE FROM enrollments WHERE course_id = ?",
                courseId);
            jdbc.update(
                "DELETE FROM course_capacity WHERE course_id = ?",
                courseId);
        }
    }
}
```

This test illustrates Java 17+, Spring Boot 3.1+, JUnit Jupiter, AssertJ, Spring JDBC, PostgreSQL Testcontainers, and pre-test migrations creating the tables. `@ServiceConnection` configures the dynamic DataSource; Testcontainers needs a Docker runtime. With Flyway versions requiring a PostgreSQL extension, add the matching dependency per BOM.

**What this test proves:** two real HTTP requests on a single application instance, real service transactions + SQL engine, zero overselling, and accurate response mapping at the last seat.

**What this test does not prove:** max RPS, tail latency, multi-instance load balancers, cache hot keys, Kafka consumer lag, provider rate limits, performance on millions of rows, or production JVM tuning. That is an **intentional boundary**, not an unfinished test.

## 9. Why Not Bump JUnit Concurrency from 2 to 1,000?

Someone might write:

```java
IntStream.range(0, 1000)
    .parallel()
    .forEach(i -> http.postForEntity(
        "/enrollments", request(i), String.class));
```

Yet this does not turn into a reliable load test because:

- `parallel()` uses Java's common fork-join pool without governing arrival rates or connection behaviors.
- Varying CI runner core/thread counts change actual concurrency.
- HTTP client connection pools may cap low, serializing requests before the server.
- Testcontainers databases run on shared/virtualized Docker resources.
- A single course row creates artificial hot-row locking very different from multi-course workloads.
- No warm-up, steady state, measurement window, percentiles, or generator saturation tracking.
- Per-request assertions race with eventual side effects without proper oracles.
- Short bursts miss memory leaks, GC drift, and capacity regressions.
- It causes noisy-neighbor interference for other JUnit tests on the same runner.

When catching a **correctness race**, use a few requests with hooks/barriers **at the exact point**. When measuring throughput/latency, use load-testing tools with controlled workloads and environments.

## 10. Pitfalls That Cause Misread Integration Tests

### 10.1. `@Transactional` on the JUnit Test

Under `RANDOM_PORT` HTTP requests, test threads and server threads use separate transactions. Uncommitted `INSERT` fixtures inside test-level `@Transactional` can be invisible to the server; test rollback **never rolls back** committed server transactions.

Commit fixtures before sending requests; clean up by `courseId`/`requestId` after futures finish. Never run `TRUNCATE CASCADE` on DBs shared across CI runners.

### 10.2. Barriers Inside Transactions Starve Connection Pools

If a test gate sits inside a transactional method waiting for two requests simultaneously, Hikari pool size=1 makes the first request hold the connection while the second never reaches the gate. That is a **harness deadlock**, not proof of a database race.

Put gates **before transactions** to test HTTP overlap; place them after `SELECT` only when testing read-then-write races with sufficient pool connections and timeouts. Never add a gate requiring two requests to finish `UPDATE` on the same row before commit, because the second transaction blocks on the row lock.

### 10.3. CI Timeouts Do Not Equal Performance Failures

JUnit's `get(12, SECONDS)` is merely a hang-prevention deadline. On timeout, check:

- Did Spring server handlers reach the gate?
- Did the client thread pool have enough workers?
- Did Hikari exhaust connections?
- Was PostgreSQL waiting on a row lock or deadlock?
- Were Docker/containers ready?
- Was application logic actually stuck?

Never treat an integration-test timeout caused by harness starvation as proof that “production p95 exceeds SLA”.

### 10.4. No Event Immediately After HTTP Does Not Mean No Event Ever

With async Kafka relays, querying consumer projections immediately after HTTP responses may show un-updated state. Use bounded polling for eventual-consistency correctness; measure end-to-end lag in separate performance tests. Never rely on fixed `Thread.sleep` to infer semantics.

### 10.5. One Fast Request Does Not Prove Scalability

A query over 3 fixture rows flies because everything sits in cache. As datasets and skew grow, DB planners, index selectivity, row-lock contention, WAL/I/O, and GC push tail latencies up. Honest integration tests acknowledge this boundary.

## 11. Load Test Criteria Must Bind to a Specific Workload

### 11.1. Illustrative Acceptance Criteria, Not a Universal Standard

Suppose a team wants to verify the Enrollment API in a dedicated performance environment:

| Component | Illustrative Value |
| --- | --- |
| Environment | 2 app replicas, dedicated PostgreSQL, dedicated Kafka, fixed CPU/RAM |
| Dataset | 100,000 course records, 2 million enrollment rows, production-like indexes/migrations |
| Workload | 100 requests/sec offered rate; 70% POST enrollment, 25% GET lookup, 5% expected conflict |
| Warm-up | 2 minutes separate, excluded from acceptance metrics |
| Steady measurement | 15 minutes |
| Desired achieved rate | At least 95% of offered traffic completes per definition |
| Success latency | p95 under 400 ms, p99 under 900 ms |
| Unexpected failure | Under 0.5% for the measured workload |
| Backpressure | Stays within designed connection/executor budgets |
| Outbox/consumer | Oldest pending age/consumer lag converges within its own SLO |
| Recovery | Post-cooldown, backlogs stop growing and latency returns to baseline |

All numbers above **only illustrate how to write load criteria**. Real thresholds must derive from product SLOs, customer traffic, capacity planning, and existing benchmarks. Never treat 400 ms or 100 RPS as official baselines.

### 11.2. A Threshold Without a Workload Is Incomplete Information

Saying “p95 < 300 ms” omits:

- Which endpoint and which response categories?
- How many requests/s and how many replicas?
- Cached GETs or DB-writing POSTs?
- Real providers or stubs? Warm or cold Redis?
- Dataset size and distribution skew?
- How much concurrent traffic hits the **same** hot course row?
- Does it include Kafka backlog or only synchronous HTTP responses?
- Measurement duration and how warm-up was excluded?
- Definitions of timeouts/network errors vs expected business conflicts?
- Measured per service or end-to-end at the API gateway?

Changing any of those assumptions invalidates apples-to-apples p95 comparisons across runs.

### 11.3. Never “Optimize” a Test by Skipping the Work

A load test returning HTTP 202 when a background job merely enqueues cannot report the end-to-end workflow finished. If the business SLO covers enrollment creation, outbox publishing, and entitlement updates, measure each milestone:

```text
HTTP accepted (202)
   -> Kafka queued
   -> worker started
   -> DB business COMMIT
   -> outbox published
   -> consumer projection COMMIT
```

Measure HTTP ack latency, job completion, and eventual projection separately by business key. An API with 10 ms HTTP p95 yet 30-minute Kafka consumer lag can still **fail** the business SLO.

## 12. A Better Load Generator Than 1,000 JUnit Threads

### 12.1. Illustrative k6 Script

This script **illustrates workload design** for benchmarking Enrollment API, without replacing race integration tests. Assumptions:

- Synthetic `courseIds` are seeded with large capacity; never hammer one course and mistake massive expected 409s for business-success throughput.
- `API_BASE` targets an authorized test environment.
- `COURSE_IDS` is a comma-separated list of UUIDs.
- `RUN_UUID` is a unique UUID per run, generated beforehand by the test harness.
- `POST /courses/{courseId}/enrollments` accepts UUID `Idempotency-Key`s.
- If authenticated, the load runner receives valid sandbox tokens/credentials; examples never bypass security.
- Warm-up runs separately before measurement to avoid mixing cold-start numbers.

```javascript
import http from 'k6/http';
import exec from 'k6/execution';
import { check } from 'k6';
import { Rate, Trend } from 'k6/metrics';

const successDuration =
    new Trend('successful_enroll_duration', true);
const unexpectedResponse =
    new Rate('unexpected_enroll_response');
const businessConflict =
    new Rate('expected_course_conflict');

const BASE = __ENV.API_BASE;
const COURSE_IDS = (__ENV.COURSE_IDS || '')
    .split(',')
    .map(x => x.trim())
    .filter(Boolean);

const RUN = (__ENV.RUN_UUID || '')
    .replaceAll('-', '')
    .toLowerCase();

// Combine iterationInTest + run UUID to build valid
// synthetic UUID idempotency keys.
// Never use as security tokens or reuse across runs.
function requestUuid(iteration) {
    const prefix = (iteration >>> 0)
        .toString(16).padStart(8, '0');
    return [
        prefix,
        RUN.slice(8, 12),
        '4' + RUN.slice(13, 16),
        '8' + RUN.slice(17, 20),
        RUN.slice(20, 32),
    ].join('-');
}

export const options = {
    scenarios: {
        enrollment_steady: {
            executor: 'constant-arrival-rate',
            rate: 100,
            timeUnit: '1s',
            duration: '15m',
            preAllocatedVUs: 150,
            maxVUs: 300,
            gracefulStop: '15s',
        },
    },
    thresholds: {
        successful_enroll_duration: [
            'p(95)<400',
            'p(99)<900',
        ],
        unexpected_enroll_response: ['rate<0.005'],
        dropped_iterations: ['count==0'],
    },
};

export default function () {
    if (!BASE || COURSE_IDS.length === 0 ||
            RUN.length !== 32) {
        throw new Error('Invalid load test configuration');
    }

    const iteration = exec.scenario.iterationInTest;
    const courseId =
        COURSE_IDS[iteration % COURSE_IDS.length];
    const requestId = requestUuid(iteration);

    const params = {
        headers: {
            'Content-Type': 'application/json',
            'Idempotency-Key': requestId,
            'X-Correlation-Id': 'load-' + requestId,
        },
        tags: {
            operation: 'enroll',
            // Never tag courseId or requestId.
        },
    };

    const body = JSON.stringify({
        learnerSub: 'synthetic-' + requestId,
    });

    const result = http.post(
        BASE + '/courses/' + courseId + '/enrollments',
        body,
        params
    );

    const expected =
        result.status === 201 || result.status === 409;

    unexpectedResponse.add(!expected);
    businessConflict.add(result.status === 409);

    if (result.status === 201) {
        successDuration.add(result.timings.duration);
    }

    check(result, {
        'business status is expected': () => expected,
    });
}
```

**Practical notes before running:**

- The script covers POST enrollment; Section 11's 70/25/5 mix is **not implemented here yet**. To model the full mix, add a GET scenario and an independent expected-conflict group, adjusting total offered rate.
- `iteration >>> 0` bounds the high bits to 32 bits; fine within the stated iteration cap, not a general-purpose ID generator. Across multiple scenarios/segmented generators, namespace/allocate UUIDs to prevent collisions.
- `RUN_UUID` must be validated as a proper UUID v4/valid hex before passing to the script; `RUN.length===32` is not complete format validation.
- If the app derives learner identity from authenticated principals, supply an authorized test token/user pool rather than trusting `learnerSub`.
- k6's `http_req_failed` may count some 4xx responses as unexpected unless configured otherwise. The example uses **custom** `unexpected_enroll_response` per contract; distinguish custom metrics from default HTTP failures when reading reports.
- `successful_enroll_duration` measures only `201`; if full courses trigger many `409`s, success samples shrink and p99 becomes unreliable. Assert success sample counts and expected conflict distribution matching the workload.
- `dropped_iterations=0` flags generator starvation, yet still monitor achieved throughput, generator CPU, and dropped requests when downstream saturates.
- Real apps may enforce anti-spam rate limits; never weaken production security/rate limiting to make a benchmark look prettier.

### 12.2. Scripts Are Tools, Not Proof

Even when the tool prints “thresholds passed”, verify:

1. Offered rate vs achieved rate.
2. Actual request volume reaching the server.
3. Status code and error category distributions.
4. Resource utilization, connection pool/DB locks, and retry rates.
5. Kafka/outbox/consumer lag for async workflows.
6. Generator saturation and metric sampling.
7. Baseline runs under identical environment/datasets.
8. Committed business effects matching accepted requests per idempotency rules.

If a generator lacks VUs and fails to sustain offered rate, a clean p95 while the server sees only 20% traffic does not prove the target RPS SLO.

## 13. Avoiding Bad Measurements: Samples, Warm-Up, and Environment

### 13.1. JVM and Databases Need Targeted Warm-Up

- JVM JIT/hot methods accelerate after repeated invocations.
- Spring startup and Hikari pool initialization take time.
- PostgreSQL shared buffers/OS page cache differ on cold datasets.
- Index statistics, query plans, and autovacuum affect latency.
- Kafka producer metadata, topic assignment, and consumer group rebalances add initial latency.
- TLS, HTTP keep-alive, and pool reuse shift request timing distributions.

Steady-state benchmarks warm up separately first, yet if customer SLOs cover cold-starts/autoscaling, **measure cold paths** in a separate test. Never drop unfavorable numbers without disclosure.

### 13.2. p95/p99 Require Enough Samples and Proper Aggregation

Percentiles are estimates over observed samples. With tiny samples:

- p95 sits near the maximum and swings wildly.
- p99 over 100 requests holds too few observations for stable tail analysis.
- One request timing out flips conclusions.
- Mixing cached GETs and DB POSTs into one p95 masks slow write paths.
- Averaging per-pod `p95`s does not equal the global `p95` across **all requests**.

When aggregating histograms on dashboards, use proper methods (e.g., histogram buckets), never blindly summing/averaging percentiles. Report per-endpoint/status/sample-count when SLOs require.

### 13.3. Comparisons Require Controlled Baselines

When comparing build A vs B:

- Keep request mix and dataset size/skew identical.
- Match CPU/RAM/replicas/pool sizes and network topology.
- Keep JVM settings, broker configs, and schemas/indexes fixed, or call out intentional changes.
- Record run order and cache state; repeat runs or alternate order if needed.
- Establish acceptable variance from baseline runs.
- Inspect both latency **and** throughput; dropping throughput to make p95 look nicer is not an improvement.
- Never extrapolate workstation laptop numbers into “production capacity” when topologies differ substantially.

### 13.4. Coordinated Omission

If a closed-loop generator sends the next request **only after the prior response returns**, then during a 3-second server stall the generator pauses issuing new requests too. Real-user delays under uncontrolled arrivals get under-reported.

Mitigations:

- Pick open-arrival models when appropriate for real traffic.
- Track offered vs achieved RPS and dropped iterations.
- Measure queueing delays and in-flight requests.
- Define whether latency includes or excludes client-side waiting.
- When using closed VUs for user sessions, report think times and load models accurately.

### 13.5. Do Not Blur Resilience and Capacity Into One Vague Verdict

A test like “Kafka down for 30 seconds at 500 RPS” exercises both failure recovery and backpressure. Valuable, yet requires two oracle sets:

- **Correctness:** zero lost committed orders, outbox pending and republishing with stable event IDs, consumer dedup.
- **Performance:** degraded p95/throughput, backlog growth, recovery time, and saturation.

If code holds business transactions open waiting on Kafka, the DB pool saturates. Load metrics show the symptom; integration/failure-window tests explain the mechanism. Connect the two rather than substituting one for the other.

## 14. Testcontainers Limitations for Performance Evaluation

### 14.1. Testcontainers Excels at Protocol and Engine Correctness

For example, PostgreSQL Testcontainers uses **real PostgreSQL** to verify:

- Transaction rollback/commit.
- Atomic conditional UPDATEs.
- Unique/check/foreign-key constraints.
- SQL syntax, migrations, and query behavior.
- Concurrent row locks/serialization failures.
- Spring DataSource wiring/transaction managers.
- Cleanup/recovery with managed local resources.

Kafka Testcontainers tests producer serialization, topics/keys/headers, consumer offsets/replays, and delivery. Redis Testcontainers tests TTLs/commands/lock semantics.

### 14.2. Testcontainers Does Not Represent Production Topology

- Containers usually run single-node, lacking cluster failover/replication.
- Docker Desktop/CI CPU quotas, I/O, and networking differ from production.
- Test datasets are tiny; production has millions of rows, table bloat, and different index footprints.
- A single-broker Kafka container with few partitions does not mirror cross-AZ networking, replication, or consumer scaling.
- External provider stubs lack real latency/rate-limit/error distributions.
- Container cold starts differ from steady-state production traffic.
- CI nodes suffer noisy neighbors and shifting contention.

Never claim “PostgreSQL Testcontainers handled 500 RPS → production handles 500 RPS”. Running container benchmarks is fine when **explicitly scoped** to local baseline comparisons in a fixed environment, while clearly stating extrapolation limits.

### 14.3. Sample Data Is a Major Constraint

A SQL query over 10 rows uses a fast sequential scan; over 10 million rows it requires indexes/partitioning and switches plans. Testing against one hot course row triggers artificial contention. Realistic load tests need:

- Record counts, relationships, and column widths matching production distributions where it counts.
- Realistic mix of hot courses vs long-tail courses.
- Production-matching indexes and migrations.
- Small and large tenants, pagination, and complex query filters.
- Synthetic data free of PII.
- Enough capacity/quotas so the workload doesn't turn mostly into 409s.
- Cleanup/retention isolating subsequent runs.

## 15. Placing Concurrency Bugs and Resource Exhaustion in the Right Category

### 15.1. Overselling Is a Correctness Failure

Two requests competing for one seat returning `201, 201`, or the DB holding two enrollment rows with capacity 0, is a **business invariant bug**. A load test with strong post-run semantic checks might catch it, yet a **small, deterministic integration test** should reproduce and diagnose it directly.

### 15.2. Hikari Pool Exhaustion Can Be Correctness or Capacity Depending on Goal

**Integration/resource test:** Fix pool size 2, hold two transactions via barrier, assert the third fails/queues within deadline, and verify connections release afterward. Proves error handling/backpressure and zero permit leaks; does not measure production RPS.

**Load test:** Ramp offered RPS and monitor Hikari active/pending, acquisition times, DB CPU, throughput collapse, p95, and queue depth. Proves saturation behavior under load.

Both tests differ in **purpose, scale, data, and pass/fail criteria**.

### 15.3. Deadlocks and Retries

**Integration:** Two controlled transactions acquire locks A→B and B→A; PostgreSQL detects the deadlock and aborts one; full-transaction retry runs with a stable idempotency key. Oracles are committed invariants and bounded attempts.

**Load:** Under realistic distributions, measure deadlock rates, lock wait percentiles, and throughput. After adding an index or changing lock ordering, compare metrics across A/B runs in equivalent environments.

### 15.4. Memory Leaks and Resource Leaks

**Integration:** Verify completed/cancelled requests return connections/semaphores with no dangling threads within a reasonable deadline.

**Soak:** Run for hours observing heap/GC, connections, file descriptors, threads, consumer lag, long-lived queues, and throughput drift. A 500 ms integration test cannot rule out a memory leak surfacing after 5 hours.

## 16. CI/CD: Tiering to Balance Quality and Cost

### 16.1. One Suggested Tiering Model

```mermaid
flowchart TD
    PR["Pull request"] --> IT["JUnit integration tests<br/>API-DB-Kafka contracts, transaction, concurrency invariants"]
    IT --> M["Merge gate"]
    M --> SM["Performance smoke<br/>dedicated baseline environment"]
    SM --> NIGHT["Nightly / pre-release load test<br/>measured workload and SLO"]
    NIGHT --> STRESS["Scheduled stress/spike/soak<br/>capacity and recovery"]
    STRESS --> RELEASE["Release decision<br/>multiple evidence sources"]
```

Depending on risk/cost, teams may run performance smoke on PRs in a dedicated stable environment or on demand. This diagram is a suggested layout, not a rigid rule for every organization.

### 16.2. PR Checks

On every PR, prioritize:

- API, DB, Kafka/provider integration tests verifying contracts.
- Selected deterministic concurrency cases like `capacity=1` with two `requestId`s.
- Rollback/commit/outbox/idempotency.
- Schema migrations and fake external dependencies.
- Bounded deadlines without attempting tail percentiles from tiny samples.
- Isolated fixtures, stable container lifecycles, and clear failure diagnostics.

PR checks answer: **“Did this change break critical integration logic?”**

### 16.3. Performance Smoke

To catch glaring regressions:

- Use a relatively stable/isolated environment.
- Run a modest workload exercising connections, telemetry, and data paths.
- Compare against a baseline in the same environment.
- Set wide thresholds to avoid false alerts from minor noise.
- Alert on abnormal shifts in p95, throughput, or DB lock waits.
- Never use a short smoke run to promise production peak capacity.

Smoke results answer: **“Are there signs of a performance regression worth investigating?”**

### 16.4. Full Load Tests and Release Readiness

A pre-release or scheduled run includes:

- Formal workload model and representative dataset.
- Full documentation of resources, topology/replicas, and versions.
- Separate warm-up and steady-state windows.
- Multiple runs when feasible, tracking baselines and variance.
- Breakdown of successes, expected conflicts, and unexpected errors.
- Simultaneous HTTP + DB/JVM/Kafka/Redis/provider metrics.
- Post-run semantic checks (sampled or full) per business safety policies.
- Explicit pass/fail criteria, stop conditions, cleanup, and reporting.

This approximates the question: **“Does this build satisfy the published workload and SLO in the target environment?”**

### 16.5. Never Run Destructive Stress Tests Against Shared PR Infrastructure

Stress/chaos tests can exhaust DB connections, insert millions of rows, bloat Kafka topic retention, and disrupt unrelated jobs. Enforce resource ownership, cost budgets, rate limits, teardown, quotas, and authorized environments. Never hit production casually or stop shared PostgreSQL instances for a test.

## 17. Test Matrix: One Evidence Set per Question

| ID | Question | Primary Test | Fixture / Workload | Expected Evidence |
| --- | --- | --- | --- | --- |
| I01 | Does API insert enrollment and commit DB cleanly? | Integration | 1 valid request | 201 + committed row |
| I02 | Do two requests for one seat oversell? | Concurrent integration | Capacity 1, 2 HTTP calls, gate | `{201,409}`, remaining 0, row count 1 |
| I03 | Does same-key retry double-reserve? | Integration | 2 overlapping requests, same key | One logical enrollment |
| I04 | Are outbox insert and business state atomic? | Integration | Fault before COMMIT | Both roll back |
| I05 | Does Kafka redelivery double-grant entitlement? | Integration | Duplicate event ID | Single inbox/projection effect |
| I06 | Is provider timeout-after-effect handled safely? | Resilience integration | Stateful fake commits then drops response | UNKNOWN/reconcile, same key |
| I07 | Is PostgreSQL unique constraint enforced? | DB integration | Concurrent duplicate keys | DB uniqueness, proper error mapping |
| I08 | Do SQL migrations run on real engine? | Integration | Empty PostgreSQL container | Schema/migration validity |
| P01 | Does p95 meet target at expected 100 RPS? | Load | Representative mix, 15 min | p95, achieved RPS, errors |
| P02 | At what load does DB pool saturate? | Capacity/load | Ramp RPS | Hikari pending/acquire and throughput |
| P03 | How much row locking does a hot course cause? | Targeted load | Skew onto few course IDs | Lock waits, conflicts/latency |
| P04 | Does system recover after peak spike? | Spike | Baseline→high→baseline | Recovery time, backlog |
| P05 | Memory leak over long runtime? | Soak | Hours of steady load | Heap/GC/threads trend |
| P06 | Does scaling 2→4 replicas help? | Scalability | Same DB and load, changed replicas | Throughput vs saturation |
| P07 | Does Kafka consumer keep up with event rate? | Messaging load | Expected event throughput | Lag, outbox age, processing rate |
| P08 | How does Postgres query plan behave at 10M rows? | Data-volume performance | Seed representative rows | EXPLAIN metrics, p95 |
| R01 | If Kafka goes down and recovers, are events lost? | Resilience integration | Outbox + controlled broker outage | Pending→published, same event ID |
| R02 | Do provider 503s under load trigger retry storms? | Stress/resilience | Controlled 503 ratio + offered load | Request amplification, breakers/backoff |
| R03 | Does DB restart under traffic recover cleanly? | Chaos/recovery | Dedicated test environment | Recovery, zero data corruption |

Mark a case complete only with its **matching oracle**. Never mark `I02=PASS` and infer `P01=PASS`. Nor mark `P01=PASS` and infer `I05=PASS` if the load script only counted HTTP statuses.

## 18. Practice: Reading Reports Accurately

Suppose a team has three outputs:

<escape>**Result A:**</escape> JUnit with PostgreSQL Testcontainers, 2 concurrent HTTP requests, capacity=1. One 201 response, one 409; remaining=0; one committed enrollment.

<escape>**Result B:**</escape> k6 targeting 150 RPS for 10 minutes, achieved 148 RPS; p95=220 ms; 0.2% unexpected failures, Hikari max usage 80%.

<escape>**Result C:**</escape> Test at 300 RPS showed 0% unexpected 5xx, yet Kafka consumer lag climbed steadily and outbox oldest pending age reached 8 minutes.

### 18.1. Valid Conclusions

- A proves **one concurrency correctness scenario** at the single-instance/DB boundary for this fixture. It does not verify 150 RPS.
- B gives performance evidence for the **defined workload and environment**, yet does not prove the DB cannot oversell without post-run semantic verification.
- C may **fail end-to-end business SLOs** despite a clean HTTP error rate; inspect consumer throughput, outbox relay, and broker/DB resources.

### 18.2. Invalid Conclusions

- “All integration tests are green, so 300 RPS capacity is guaranteed safe.”
- “The load test had zero HTTP 500s, so no events could be lost.”
- “p95=220 ms on a laptop means production p95=220 ms.”
- “8-minute Kafka consumer lag doesn't matter since POST returned 201.”
- “Two HTTP requests starting together already tested peak concurrency.”
- “A 5-second test in CI means production takes 5 seconds.”

### 18.3. Standard Report Contents

```text
Test identity: P01 enrollment steady load
Code/build version: <commit>
Environment: <dedicated env + replica/CPU/RAM details>
DB snapshot/dataset: <size + index version>
Workload: <arrival model, mix, offered rate>
Warm-up: <duration, excluded/included>
Measurement window: <duration and timezone>
Responses: <by HTTP/business category>
Generator: <achieved, dropped iterations, saturation>
HTTP: <p50/p95/p99, timeouts, throughput>
Dependencies: <DB/Hikari/JVM/Kafka/provider metrics>
Correctness spot checks: <request IDs, DB/outbox invariants>
Baseline and variance: <previous comparable runs>
Pass/fail: <SLO clauses with evidence>
Limitations: <mocked provider, single-region, dataset skew>
Next action: <fix/retest/accept with owner>
```

Never include raw credentials, production access tokens, or user PII in reports. Keep synthetic `requestId`s/`correlationId`s in traces/logs rather than turning them into high-cardinality metric labels.

## 19. Practice Exercise: Separating the Two Test Types for Enrollment

### 19.1. System Requirements

The Enrollment API handles course registrations; each course has capacity, idempotency keys, PostgreSQL transactions, and `EnrollmentCreated` outbox events. A Progress consumer builds projections asynchronously.

You receive the requirement:

> “Guarantee zero overbooking and handle 200 RPS with p95 under 500 ms.”

These are **two testing goals** with distinct oracles.

### 19.2. Group A — Integration Correctness

Design cases:

1. `capacity=1`, two requests with distinct IDs hitting the gate: **`{201, 409}`**, remaining 0, one enrollment.
2. `capacity=0`, two requests: **`{409, 409}`**, zero new writes.
3. `capacity=2`, two requests: **`{201, 201}`**, remaining 0, two enrollments.
4. Two requests with **same** idempotency key/body: replay same logical result; one enrollment.
5. Same key, different body: conflict, zero extra effects.
6. Failpoint after capacity decrement before enrollment INSERT: transaction rolls back; remaining preserved.
7. Failpoint after enrollment/outbox INSERT before COMMIT: both roll back.
8. Kafka broker unavailable after DB commit: outbox stays pending and publishes eventually upon recovery.
9. Broker ACKs then relay crashes: duplicate logical event may emit, consumer inbox blocks double application.
10. HTTP returns before consumer projection: bounded polling test explicitly noting eventual consistency.

Use JUnit, Spring TestContext, PostgreSQL/Kafka Testcontainers, WireMock for providers, isolated UUID fixtures, and transaction assertions.

### 19.3. Group B — Load/Capacity

Define the workload (an **illustrative** target for learners writing tests):

- Offered rate: 200 requests/sec, split 60% POST enrollment, 30% GET, 10% expected conflicts.
- Separate warm-up and 15-minute steady measurement.
- Dataset: tens of thousands of courses at minimum, with documented hot/cold distribution.
- 2 application replicas, documented PostgreSQL/Kafka topology.
- Acceptance latency: POST success p95 under 500 ms, with p99 and error budgets agreed upfront.
- Monitoring: Hikari, PostgreSQL locks, JVM GC, Kafka outbox/consumer lag.
- Never seed a single course with capacity 1 for the entire load test; that turns nearly all traffic into 409s.
- Use k6/Gatling/JMeter or equivalent, tracking offered vs achieved rates.
- Sample/verify a set of enrollment IDs post-test to catch semantic corruption.
- Dedicated environment, synthetic dataset, and clear teardown.

### 19.4. Self-Assessment Table

| Question | Expected Answer |
| --- | --- |
| Does Group A prove the 200 RPS requirement? | No; A only proves scenario correctness |
| Does a good Group B p95 prove zero overselling? | Not without checking business invariants |
| Is one 40 ms success latency a p95? | No |
| Does Testcontainers with 3 course rows represent a production dataset? | No |
| Why compare generated vs achieved requests? | To verify the load generator sustained target traffic |
| Why classify 409 as expected in certain workloads? | It is a valid business outcome, not an infra failure |
| What if Kafka consumer lag grows indefinitely? | System may fail end-to-end business SLOs |
| If CI integration fails from a latch deadlock? | Fix test harness/threads/pool; do not infer production throughput |
| Why use distinct `requestId`s? | Avoid idempotency collisions and support post-checks |
| When should you run a soak test? | When suspecting resource leaks or time-dependent degradation |
| Why do benchmarks need warm-ups/baselines? | Avoid mistaking cold starts and noise for regressions |
| Why doesn't status 201 always mean commit success? | Must verify transaction/outbox state per contract |
| When are multi-instance tests required? | When behavior relies on local state/leases/cross-replica coordination |
| What can a combined GET+POST p95 hide? | Slow POST paths masked by a high ratio of fast GETs |

### 19.5. Submission Criteria

Deliver two separate artifacts:

1. **Integration test plan/code:** detailing boundaries, fixtures, concurrent gates, committed-state SQL assertions, failpoints, and what cannot be claimed from the tests.
2. **Load test specification/script:** detailing workload, environment, arrival rate, warm-up, measurement, percentiles, throughput, resource metrics, error classification, cleanup, and limitations.

Both documents can reference the same business invariants, yet passing one never automatically passes the other.

## 20. Checklist Separating Integration and Load Before CI Integration

### 20.1. Purpose and Scope

- [ ] Explicitly state whether the test verifies **interaction correctness** or **load capacity**.
- [ ] Never call a 2-request JUnit assertion with 1 latency sample a “performance test”.
- [ ] Never call 1,000 parallel JUnit requests a proper load test without a workload/model/metrics.
- [ ] Business invariants are defined via independent oracles (capacity, balance, events, idempotency).
- [ ] When both correctness and performance are needed, keep pass/fail criteria separate.
- [ ] Conclusions name the exact real resource/dependency boundaries exercised.

### 20.2. Integration Correctness

- [ ] Real PostgreSQL/Testcontainers, migrations, transactions, and constraints used for DB integration.
- [ ] Real `RANDOM_PORT` HTTP path used when verifying controllers/exception mapping.
- [ ] Never mock the exact dependency under test.
- [ ] Small, deterministic fixtures with dedicated synthetic IDs.
- [ ] Two concurrent requests genuinely contend on the **same resource** when testing overselling.
- [ ] Gates/latches have timeouts at proper boundaries; never self-deadlock the harness.
- [ ] Never assume request A always wins.
- [ ] Assert HTTP statuses and DB state **post-commit**.
- [ ] Same-key idempotency tested separately from distinct-key contention.
- [ ] Failure/rollback tests verify zero spurious business/outbox side effects.
- [ ] For eventual Kafka flows, use bounded polling and query projections/processed-events.
- [ ] Never put `@Transactional` on JUnit tests expecting rollback of server transactions.
- [ ] Clean up only test-owned fixtures after futures/workers complete.
- [ ] Avoid brittle tight latency thresholds tied to shared CI hardware.
- [ ] Never present test deadlines as production SLOs.

### 20.3. Load/Performance

- [ ] Workload documents endpoint mix, open/closed model, concurrency, and think times.
- [ ] Both offered and achieved throughput reported.
- [ ] Dataset is sufficiently large with realistic hot/cold key skew.
- [ ] Environment, topology, replicas, pool sizes, DB, and Kafka configs documented.
- [ ] Warm-up and measurement windows separated or explained.
- [ ] p50/p95/p99 state sample counts and aggregation methods without arbitrarily averaging percentiles.
- [ ] Error budgets separate expected business conflicts from unexpected failures.
- [ ] Generators checked against saturation and hidden dropped iterations.
- [ ] JVM, Hikari, PostgreSQL, Redis/Kafka/outbox, and provider metrics measured when relevant.
- [ ] Downstream lag measured if workflow success includes asynchronous processing.
- [ ] Baselines compared under identical conditions or changed factors called out.
- [ ] Thresholds derive from SLOs/capacity goals rather than treating illustrative numbers as standards.
- [ ] Executed in dedicated/authorized environments with quotas and safety caps.
- [ ] Results not extrapolated to production when topologies/datasets differ substantially.

### 20.4. Pipeline and Reliability

- [ ] PR gate prioritizes fast, deterministic correctness integration tests.
- [ ] Performance smoke, full load, and soak tests run on schedules/environments fitting risk.
- [ ] Never hammer shared CI runners with disruptive stress tests.
- [ ] Docker/Testcontainers runtimes and Spring context caches properly managed.
- [ ] Never use `Thread.sleep` to wait for races, crons, or eventual consistency.
- [ ] Never log secrets, bearer tokens, API keys, or real PII.
- [ ] Synthetic `requestId`s/`correlationId`s used in logs/traces, never high-cardinality metric tags.
- [ ] Conclusions explicitly state **proven** vs **unproven** instead of claiming “handles heavy load” from an integration test.
- [ ] Clear owner/action assigned whenever performance regressions or invariant failures occur.

## 21. Key Takeaways

**Integration tests** answer *“Do components collaborate properly according to business contracts and transaction boundaries?”*; **load tests** answer *“Under a specified workload, dataset, duration, and environment, how fast, stable, and scalable is the system?”*. Two requests competing for a single seat suffice to test **one concurrency invariant** given barriers and real PostgreSQL; they do not measure p95 at 200 RPS. Conversely, clean p95 under load does not guarantee zero double bookings, lost events, or idempotency bugs. Use **JUnit, Spring TestContext, Testcontainers, fixtures, and commit assertions** for correctness; use **load generators, realistic workloads, percentiles, resource metrics, and baselines** for performance. Tie every conclusion to evidence within its real scope so CI remains both stable and technically rigorous.
