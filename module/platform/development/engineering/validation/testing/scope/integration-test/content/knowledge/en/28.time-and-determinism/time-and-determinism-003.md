# Waiting for State with Bounded Polling and Clear Failure Messages

## 1. Why Do Integration Tests Need to Wait Yet Remain Deterministic?

Consider an order creation request:

~~~text
POST /orders
  → Order API validates and writes to PostgreSQL
  → transaction COMMITs (PENDING order + outbox)
  → outbox relay sends Kafka record OrderCreated
  → consumer reads, updates inventory/payment
  → order transitions to CONFIRMED
  → projection/read API is updated
~~~

An integration test may receive `202 Accepted` while the order is still `PENDING`. The very next test line:

~~~java
assertThat(orderRepository.findStatus(orderId))
    .isEqualTo("CONFIRMED");
~~~

can fail even when the system is correct, because the listener on another thread/process has not committed yet. Replacing it with:

~~~java
Thread.sleep(5000);
assertThat(orderRepository.findStatus(orderId))
    .isEqualTo("CONFIRMED");
~~~

turns the test into a guessing game about CI speed: 5 seconds may be excessive on a personal laptop yet insufficient on a heavily loaded runner. When it fails, "expected CONFIRMED but was PENDING" also fails to tell you whether the broker never received the record, the consumer was not ready, the database rolled back, or the projection is lagging.

The solution is **bounded polling**: read state at a meaningful observation boundary, repeat within a **finite deadline**, stop immediately once the predicate is satisfied, and on expiry report **the last evidence + trace context** instead of merely "timed out".

This lesson belongs to the **Time and Determinism** chapter of module `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`: learn to design integration tests that verify real interactions across APIs, services, databases, messaging, and external dependencies; practice JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation to create stable test suites in CI.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish polling, sleeping, callback/event synchronization, command retries, and overall timeouts.
2. Choose **business predicates** instead of waiting for a method invocation or an arbitrary number of milliseconds.
3. Determine deadlines, intervals, and retry/fail-fast rules based on error semantics.
4. Write controlled Awaitility/JUnit/Spring Boot tests for PostgreSQL, APIs, Kafka, and read projections.
5. Structure diagnostics so a timeout reveals **the current state**, **the last observation**, and **which step has not completed**.
6. Write negative assertions that observe across a defined window without confusing "not seen yet" with "cannot happen".
7. Prevent polling from mutating the system: consuming messages, triggering side effects, holding stale transactions, or causing concurrency contention.
8. Control clocks, scheduling, job lifecycles, cancellation, and cleanup on test timeouts.
9. Choose CI time budgets appropriately and distinguish flaky tests from real liveness bugs.

## 2. Precisely Defining a Bounded Polling Loop

A sound polling loop requires at least six components:

| Component | Question to Answer |
| --- | --- |
| **Trigger** | Which action starts the workflow? Is it guaranteed committed/ACKed? |
| **Observation** | Which source is read? API, PostgreSQL, Redis, job table, or provider stub? |
| **Predicate** | Which condition proves the desired state was truly reached? |
| **Deadline** | How long to wait at most in monotonic elapsed time? |
| **Sampling policy** | When does polling start, at what interval, and with what backoff? |
| **Failure evidence** | On expiry, how are IDs, last state, exceptions, attempts, and observed checkpoints printed? |

Pseudocode:

~~~text
trigger()
deadline = now_monotonic() + max_wait
last_observation = none

repeat:
    observation = read_business_state()
    if observation satisfies expected_predicate:
        return PASS

    if observation is terminal_impossible_state:
        fail immediately with business diagnostics

    if monotonic_now() >= deadline:
        fail with context + last_observation

    wait at most min(poll_interval, remaining_deadline)
~~~

You do not need a dedicated standalone thread to implement the polling loop. Awaitility, a custom helper, or a status-querying API client can all implement it; what matters are the **semantics**.

### 2.1. How Does Bounded Polling Differ from Retrying a Write?

Polling should read state **without producing additional business effects**. Repeating:

~~~java
await().untilAsserted(() -> {
    orderService.createOrder(command); // Wrong: every poll issues a new command.
    assertThat(queryOrderStatus()).isEqualTo("CONFIRMED");
});
~~~

can create multiple orders/events. Better: **trigger once**, save `orderId`/`eventId`, and perform read-only checks inside the wait loop:

~~~java
UUID orderId = submitOrderOnce();

await()
    .atMost(Duration.ofSeconds(10))
    .untilAsserted(() ->
        assertThat(readStatus(orderId)).isEqualTo("CONFIRMED"));
~~~

Retrying a command can be valid for idempotency-key and retry-policy tests, but that is a *different test case*. Never let assertion repetition accidentally dictate the number of business invocations.

### 2.2. How Does Bounded Polling Differ from Individual Call Timeouts?

Example:

- Total integration assertion deadline = 12 seconds.
- Maximum per-call HTTP/DB read timeout = 1 second.
- Poll interval = 150–300 ms.
- The service under test manages its own retries; the test does not amplify them.

If a DB call has a **30-second** timeout while Awaitility `atMost` is **12 seconds**, a single poll can get stuck and make the failure path unpredictable. Configure connection/query/client timeouts to fit within the **remaining budget**; Awaitility does not replace socket, JDBC statement, or transaction timeouts.

### 2.3. Which Clock Measures the Deadline?

Measure elapsed time using a **monotonic clock** such as `System.nanoTime()` (or a library-managed monotonic timer), never by comparing `LocalDateTime.now()` inside the loop. The system clock can jump due to NTP/VM adjustments; `LocalDateTime` is also affected by time zones/DST. `Clock` can be injected to drive *business event time*; the test's wait deadline needs an elapsed time source that a frozen test business clock will not stall.

## 3. Derive Wait Conditions from Contracts, Not Mechanisms

### 3.1. Weak vs. Strong Conditions

| Condition Waited On | What It Proves | Gap |
| --- | --- | --- |
| `Thread.sleep(2000)` finishes | The test waited 2 seconds | No business outcome verified |
| `kafkaTemplate.send().get()` succeeds | Broker ACKed per `acks` config | Consumer may not have processed it |
| Consumer listener invoked | Method execution started | DB transaction may roll back |
| Kafka committed offset advances | Consumer made progress at broker | External side effect may still be wrong |
| DB order row = CONFIRMED | Order status persisted | Payment/inventory may still be wrong |
| Projection = CONFIRMED | Read model converged at read time | Older event could overwrite backwards |
| Order + reservation + payment ledger satisfy invariant | Multiple sources agree on desired state | Does not prove all interleavings |
| Job = SUCCEEDED and artifact readable | Business result ready within scope | Download auth/tenant still needs testing |

**Choose the authoritative boundary of the invariant under test.** If the test checks "consumer updates order", query the committed PostgreSQL row. If it checks "read API eventually converges", poll HTTP GET through security/filters/cache. If it checks "payment does not double-charge", inspect the remote provider simulator ledger after attempts finish; Kafka offsets or Java mock counts are insufficient.

### 3.2. Predicates Must Identify the Order and Tenant

Avoid polling a global counter:

~~~java
await().until(() -> jobRepository.countCompleted() > 0);
~~~

A job from another test can satisfy the predicate. Replace with:

~~~java
await().untilAsserted(() ->
    assertThat(jobRepository.findStatus(tenantId, jobId))
        .isEqualTo(JobStatus.SUCCEEDED));
~~~

Generate fixture IDs per scenario: `tenantId`, `orderId`, `eventId`, `requestId`, `jobId`, and Kafka topic/group. Do not share a mutable fixed ID across a parallel suite.

### 3.3. Checking Final State vs. Checking the Full Invariant

Suppose an order becomes `CONFIRMED` once it has an inventory reservation and payment authorization. A stronger predicate is:

~~~text
order(O).status == CONFIRMED
AND inventory.reservation(O).state == ACTIVE
AND payment.intent(O).state == SUCCEEDED
AND payment.successfulChargeCount(O) == 1
~~~

If each subsystem updates asynchronously, you can **wait for convergence** of valid facts, but do not let "waiting until everything looks right" mask an earlier safety violation (such as a double-charge followed by a refund). Use a ledger, DB constraints, or fault injection to catch violations that might vanish before the final read.

## 4. Time Units: Deadline, Interval, and Poll Count

Suppose:

- `T_max` = 10 seconds.
- `pollDelay` = 0 (poll immediately or when scheduler is ready).
- `pollInterval` = 200 ms.
- Each read takes roughly 20 ms.

The loop retries multiple times and stops as soon as it succeeds. Never assert an exact count like "must run 50 times": library overhead, slow callbacks, OS scheduling, and container jitter affect counts. Actual attempts should be measured and logged in diagnostics.

### 4.1. Deriving Deadlines from the CI Budget

One way to choose:

~~~text
End-to-end expected local p99 = 2.5s
Observed busy-CI p99      = 5s
Reasonable IT deadline   = 10–15s
Read timeout             = <= 1s
Poll interval            = 100–300ms
~~~

These numbers are **design examples**, not mandatory defaults. If a Kafka Testcontainers test starts the broker inside the business-outcome wait loop, separate **infrastructure startup** from the **processing deadline** so timeouts distinguish environment issues from business bugs.

### 4.2. A Deadline Is Not a Minimum Sleep

`atMost(10s)` means **wait no longer than the limit per library semantics**, not always wait 10s. If the condition passes after 200 ms, the test moves on immediately. Writing `Thread.sleep(10000)` penalizes every happy path.

### 4.3. Polling Too Frequently Backfires

Polling every 1 ms against a large PostgreSQL table can:

- Cause contention and saturate the connection pool.
- Spike CPU/IO and slow down the consumer itself.
- Turn a performance issue into a random timeout.
- Flood logs if each poll prints a stack trace.
- Trigger rate limits when polling external HTTP APIs.

Pick an interval suited to expected processing time, scope/index queries tightly, read read-only projections, and avoid N+1 queries inside the polling loop.

### 4.4. Polling Too Infrequently Impairs Diagnostics

With a 5-second deadline and a 4-second interval, a test may only observe two states. For workflows with rapid transitions, too few observations omit useful milestones. To prove **state transition history**, query an event/attempt ledger rather than cranking up poll rates to catch every transient state.

## 5. State-Machine Polling: Pass, Continue, Fail Fast

Not every unexpected state should be retried until timeout.

~~~mermaid
flowchart TD
    A[Trigger once] --> B[Read observation]
    B --> C{Read successful?}
    C -->|No, transient error| D[Record diagnostic]
    C -->|No, fatal error| F[Fail fast]
    C -->|Yes| E{Business state?}
    E -->|Desired| P[Pass]
    E -->|Retryable intermediate| D
    E -->|Terminal impossible| F
    D --> G{Deadline passed?}
    G -->|No| H[Bounded wait]
    H --> B
    G -->|Yes| T[Timeout with evidence]
~~~

Export job example:

- `QUEUED`: keep waiting.
- `RUNNING`: keep waiting.
- `RETRY_WAIT`: keep waiting if retry policy allows and test deadline suffices.
- `SUCCEEDED`: pass **only once the artifact is actually readable** if that is the contract.
- `FAILED` or `CANCELLED` when expecting `SUCCEEDED`: **fail fast**, reporting error code and attempts.
- PostgreSQL "table not found": migration bug, **fail fast** instead of retrying blindly.
- Brief HTTP 503 on read endpoint: retryable within deadline.
- HTTP 403 for a test actor expected to have permission: **fail fast**; do not assume permissions will magically appear after a few seconds.
- HTTP 404 for a newly created resource: potentially transient due to eventual visibility **only if allowed by contract**; if the authoritative resource committed yet the API says missing, distinguish each boundary.

### 5.1. Terminal Failures Must Not Turn into Generic Timeouts

Anti-pattern:

~~~java
await().atMost(Duration.ofSeconds(10))
    .untilAsserted(() ->
        assertThat(readJobStatus(jobId))
            .isEqualTo("SUCCEEDED"));
~~~

If the job transitioned to `FAILED` in the first second, the test may keep polling until second ten and then report "expected SUCCEEDED but was FAILED". Use a helper that classifies terminal states and throws an exception configured to fail fast immediately, or encode the stop condition using the appropriate library mechanism.

### 5.2. "Transient Read Errors" Must Be Explicitly Listed

Never write `catch (Exception ignored)` inside a predicate. It can mask:

- Wrong SQL column names.
- Invalid credentials.
- Schema mismatches in JSON deserialization.
- `NullPointerException` in mappers.
- `ClassCastException` from test code bugs.
- Authentication/authorization failures.

Ignore/retry only exceptions genuinely expected **at the polled boundary**; let everything else fail immediately to avoid pointless long timeouts.

## 6. Standard Awaitility Pattern for JUnit 5 + Spring Boot

Awaitility expresses condition-based waiting:

~~~java
import static org.awaitility.Awaitility.await;
import static org.assertj.core.api.Assertions.assertThat;

@Test
void eventuallyTransitionsToConfirmed() {
    UUID orderId = submitOrderAndCommitOnce();

    await("order transitions to CONFIRMED")
        .atMost(Duration.ofSeconds(12))
        .pollInterval(Duration.ofMillis(200))
        .untilAsserted(() -> {
            OrderRow row = queryOrder(orderId);
            assertThat(row.status()).isEqualTo("CONFIRMED");
        });
}
~~~

`submitOrderAndCommitOnce()` and `queryOrder()` are test-project helpers, not built-in APIs. `untilAsserted` retries assertion failures per Awaitility's contract until passing or timing out. Programming/DB mapping errors must not be silently treated as eventual states; see exception classification in later sections.

### 6.1. Use Aliases for Readable CI Failure Output

~~~java
await("payment intent " + intentId + " reaches SUCCEEDED")
    .atMost(Duration.ofSeconds(10))
    .pollInterval(Duration.ofMillis(100))
    .untilAsserted(() ->
        assertThat(readPaymentStatus(intentId))
            .isEqualTo(PaymentStatus.SUCCEEDED));
~~~

The condition alias appears in Awaitility failure diagnostics. Use synthetic IDs (no PII/tokens).

### 6.2. Do Not Overuse Global Await Defaults

Setting a global 60-second default for the entire test suite means every real failure can waste 60 seconds, slowing down builds. Prefer named defaults per test group/boundary, with per-test deadlines for special scenarios. If a project uses global defaults, document the convention and allow per-test overrides.

### 6.3. Use `Duration` Instead of Unitless Numbers

Prefer:

~~~java
.atMost(Duration.ofSeconds(10))
.pollInterval(Duration.ofMillis(150))
~~~

over a helper like `waitFor(10000, 150)` where it is unclear if the first argument is milliseconds or seconds. Avoid passing epoch timestamps as deadlines when the library expects durations.

### 6.4. Do Not Stack Overlapping Timeouts Unintentionally

For example, JUnit `@Timeout(5)` wrapping Awaitility `atMost(15s)`. JUnit can abort the test before Awaitility produces useful diagnostics and before cleanup runs. Establish a **budget hierarchy**: infrastructure startup, assertion deadline, JUnit method timeout, and build runner timeout. JUnit's timeout should leave headroom for assertions, diagnostics, and cleanup while remaining finite.

## 7. Spring TestContext + PostgreSQL Testcontainers: Testing Real Commits

With Spring Boot 3.x / JUnit Jupiter, a test class can use PostgreSQL Testcontainers:

~~~java
@SpringBootTest
@Testcontainers
class OrderStatePollingIT {

    @Container
    static final PostgreSQLContainer<?> DB =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void database(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", DB::getJdbcUrl);
        registry.add("spring.datasource.username", DB::getUsername);
        registry.add("spring.datasource.password", DB::getPassword);
    }

    @Autowired JdbcTemplate jdbc;
    @Autowired OrderCommandService command;

    @Test
    void eventuallySeesCommittedOrderOutcome() {
        UUID tenantId = UUID.randomUUID();
        UUID requestId = UUID.randomUUID();

        UUID orderId = command.submit(tenantId, requestId);

        await("committed state for order " + orderId)
            .atMost(Duration.ofSeconds(10))
            .pollInterval(Duration.ofMillis(150))
            .untilAsserted(() -> {
                String state = jdbc.queryForObject("""
                    SELECT status
                    FROM orders
                    WHERE id = ? AND tenant_id = ?
                    """, String.class, orderId, tenantId);

                assertThat(state).isEqualTo("CONFIRMED");
            });
    }
}
~~~

This is an **architectural fragment**, not a standalone runnable project: it requires migrations, business workers, transaction/fixture configuration, Spring beans, imports, and dependencies. If the order row does not exist on the first poll, `queryForObject` can throw `EmptyResultDataAccessException`. If row visibility is eventual per contract, use `COUNT(*)` or `query(...).stream().findFirst()` to represent absence cleanly instead of ignoring all data-access exceptions.

### 7.1. What Is Actually Verified?

This example guards **the committed order status in PostgreSQL as seen by the polling transaction**. It does not by itself prove:

- That a Kafka record traversed the broker if the worker uses another path.
- That inventory/payment did not apply double effects.
- That Redis/read APIs have synchronized.
- That an older event will not overwrite the state backwards after the assertion passes.

Additional tests are needed if those invariants are within scope.

### 7.2. Do Not Wrap the Test Method in a Rollback Transaction

A JUnit method annotated with `@Transactional` can hold fixture inserts uncommitted. A background consumer thread on another connection will not see those rows under normal isolation. Polling from the test thread can also read stale state inside the same transaction, skewing the oracle.

When seeding data, use `TransactionTemplate` to commit the fixture before triggering, or omit `@Transactional` on the method; clean up by IDs rather than trusting test rollback to undo Kafka/HTTP side effects.

### 7.3. Pollers Must Read a Fresh Snapshot

Each poll should open a fresh read-only query/transaction appropriate for the datasource. If a JPA persistence context keeps the same managed entity across polls, `findById()` can return a stale cached object. Use `JdbcTemplate` or repositories with explicit clear/new transactions; never assume repeated repository calls on the same persistence context re-read fresh DB state.

## 8. Bounded Polling on an HTTP Read API

A workflow returns `202 Accepted` and a `Location` header to a status endpoint:

~~~http
POST /api/orders
Idempotency-Key: 8c5d6e3a

HTTP/1.1 202 Accepted
Location: /api/orders/0fe74a9b/status

{"orderId":"0fe74a9b","status":"PENDING"}
~~~

Clients/tests need to poll the status endpoint to test the end-to-end contract. With MockMvc:

~~~java
@Test
void orderStatusApiEventuallyConfirms() throws Exception {
    UUID tenantId = UUID.randomUUID();
    UUID orderId = submitOrderOnce(tenantId);

    await("order status API: " + orderId)
        .atMost(Duration.ofSeconds(12))
        .pollInterval(Duration.ofMillis(250))
        .untilAsserted(() -> {
            mvc.perform(get(
                    "/api/tenants/{tenant}/orders/{id}/status",
                    tenantId, orderId)
                .with(testUserForTenant(tenantId)))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.orderId")
                    .value(orderId.toString()))
                .andExpect(jsonPath("$.status")
                    .value("CONFIRMED"));
        });
}
~~~

Helpers and security request post-processors are project-specific. If the real API runs over an HTTP server and network filter stack, use `@SpringBootTest(webEnvironment=RANDOM_PORT)` with `TestRestTemplate`/`WebTestClient` as suited to the app. MockMvc executes the Spring MVC chain in-process and does not replace transport/network checks when those are required.

### 8.1. APIs May Return 404 Before the Projection Appears

If the status API reads an eventual projection, 404 can be a transient state if the contract allows "resource not projected yet". Do not blindly swallow 404s by ignoring all assertions until timeout without logging. Record the last HTTP status/body and handle explicitly:

~~~text
200 + PENDING  → continue
200 + CONFIRMED → success
200 + FAILED   → fail fast
404 newly accepted, projected-later → continue if documented
401/403        → fail fast
500            → diagnostic; retry only if transient policy
~~~

### 8.2. Status API and Source of Truth Differ

A test querying PostgreSQL and seeing `CONFIRMED` does not prove the API reads the right tenant or cache. Conversely, an API returning `CONFIRMED` could be mocked or stale. Pick the oracle matching your goal: when testing projections -> read the API and cross-check the DB if needed; when testing consumer transactions -> focus on the DB.

### 8.3. Never Poll an Endpoint That Causes Side Effects

A GET status endpoint must be safe and read-only. If a GET accidentally runs `ensureProcessed()` or re-enqueues a job on every read, polling increases workload and ceases to be passive observation. Tests can catch this using a command/dispatch ledger: the number of business effects must not grow with the poll count.

## 9. Kafka: Producer ACK Is Not Business Completion

A test sends an event:

~~~java
kafkaTemplate.send(topic, orderId.toString(), payload)
    .get(10, TimeUnit.SECONDS);
~~~

This waits on the Kafka producer future per ACK policy; it does not guarantee:

- The listener has been assigned partitions.
- The consumer has polled the record.
- Deserialization succeeded.
- The consumer handler committed to the DB.
- Offsets were committed.
- Downstream APIs/caches have converged.

The proper design separates the milestones:

~~~text
1. Test creates committed fixture/order.
2. Wait for Kafka topic + listener readiness if needed.
3. Produce event E once and await broker ACK.
4. Poll authoritative DB row by orderId/eventId.
5. If in scope, poll read API/projection.
6. Assert no duplicate side effects.
7. Stop owned background tasks, then clean up.
~~~

### 9.1. Do Not Run an Observer Consumer in the Same Group

A test consumer using **the same Kafka group** as the application listener can steal partition assignments, preventing the handler from receiving records. If you need to inspect records at the broker, use a separate observer group with explicit partition assignment/offsets, or inspect broker metadata. Polling **consumer business state** in the database is usually safer and more meaningful.

### 9.2. With RabbitMQ, Never Poll the Service Queue with `basicGet`

A `basicGet` can consume and steal a delivery meant for the service listener; even with requeue, you alter test timing and ordering. Use DB state, an application completion probe, or read-only management metrics. Do not treat `queue ready=0` as business completion: messages could be unacked, dead-lettered, or unrouted.

### 9.3. Wait for Listener Assignment Before Sending

With Kafka `auto.offset.reset=latest`, a listener establishing its initial position after a record is appended can miss the event. Use per-test topics with `earliest` and clear ownership, or wait for an assignment/position barrier before producing. Polling DB state for 30 seconds cannot rescue an event dropped due to misconfigured setup.

## 10. PostgreSQL: Transaction Visibility and Stale Snapshots

If a consumer updates PostgreSQL yet the test does not see it, first check **who holds which transaction** and **which snapshot the query reads**.

~~~mermaid
sequenceDiagram
    participant T as JUnit test
    participant C as Command service
    participant DB as PostgreSQL
    participant W as Background worker
    T->>C: Create order
    C->>DB: INSERT order in uncommitted transaction
    C->>W: Trigger async work too early
    W->>DB: SELECT order by ID
    DB-->>W: Not visible / not found
    C->>DB: COMMIT
    T->>DB: Poll order status
    DB-->>T: PENDING
~~~

When a worker is triggered **before** the DB commit, it may query an order that does not yet exist to its transaction. The test can wait indefinitely without fixing the architecture. Use post-commit triggers or a transactional outbox when durability is required:

~~~java
@Transactional
public UUID createOrder(CreateOrder command) {
    UUID orderId = orderRepository.insert(command);
    applicationEventPublisher.publishEvent(
        new OrderCreatedEvent(orderId));
    return orderId;
}

@Async("orderExecutor")
@TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
public void whenCommitted(OrderCreatedEvent event) {
    processor.process(event.orderId());
}
~~~

This is illustrative; the listener must reside on a Spring-managed bean with valid event/wiring configuration. `@TransactionalEventListener(AFTER_COMMIT)` **does not** replace an outbox when workflows must survive a JVM crash between DB commit and in-memory dispatch.

### 10.1. Test-Managed Transactions Can Hide Fixtures

~~~java
@SpringBootTest
@Transactional
class MisleadingIT {
    @Test
    void createAndAwait() {
        orderRepository.save(new Order(...));
        sendKafkaEvent();
        await().untilAsserted(() -> assertThat(
            readConsumerOutcome()).isEqualTo("DONE"));
    }
}
~~~

The test method's transaction may remain uncommitted when the consumer runs on a separate thread. The consumer does not see the fixture, or the test reads cached entities from its own transaction. Seed via `TransactionTemplate.execute` and commit before triggering; query via a new transaction or `JdbcTemplate`. Clean up by IDs instead of relying on test-method rollback to erase Kafka/HTTP side effects.

### 10.2. Isolation Can Pin the Same Snapshot Across All Polls

Under PostgreSQL `REPEATABLE READ`, SELECTs within the same transaction normally see an older snapshot. If the polling loop holds that transaction open for 10 seconds, it may never see updates even after the worker commits.

- Run each poll query in a fresh transaction appropriate for the oracle.
- Do not hold onto a JPA managed entity across polls when expecting fresh state.
- With JPA, use `EntityManager.refresh()`/`clear()` or explicitly separate persistence contexts.
- With read replicas, account for replication lag and choose the proper source of truth.
- Never alter production isolation levels just to make tests pass.

### 10.3. Context Cache and Late Background Writes

Spring TestContext caches `ApplicationContext` instances while workers may keep running across test methods. Poll by exact `tenantId/orderId`; stop or await in-flight work before cleanup. Even when tests use distinct fixtures, shared background schedulers can still write late after the preceding test finishes.

## 11. Redis and Read Projections: Waiting for the Right Version to Converge

After order COMMIT:

~~~text
Authoritative DB: order O CONFIRMED version=3
Redis cache:      order O RESERVED version=2
Read API:         order O RESERVED version=2
~~~

This can be valid temporarily under eventual consistency. Poll:

~~~java
await("order projection version 3")
    .atMost(Duration.ofSeconds(12))
    .pollInterval(Duration.ofMillis(200))
    .untilAsserted(() -> {
        OrderView view = api.getOrder(tenantId, orderId);
        assertThat(view.version()).isGreaterThanOrEqualTo(3L);
        assertThat(view.status()).isEqualTo("CONFIRMED");
    });
~~~

Seeing version 3 once does not prove a late version 2 event will not overwrite state backwards. If the invariant requires monotonicity, inject an older event **after** the newer one, verify the consumer processed/skipped it, and check the version guard.

### 11.1. Oracle Independent of the Read API

Calling GET on the API twice and comparing the two responses does not prove the projection matches the authoritative DB. To test convergence:

~~~text
expected = query authoritative PostgreSQL order O
wait until read API / projection(O) matches expected
and version >= committed expected version
~~~

Wait for authoritative state to reach a terminal state before snapshotting `expected` if the state is still changing.

### 11.2. GET Status Must Be Read-Only

If every GET accidentally enqueues a refresh job, business effects can grow with the poll count. Write a test verifying the status endpoint does not alter outbox/job counts against contract; polling must be an observer.

### 11.3. Poll Storms Add Flakiness

Many parallel tests hammering Redis misses every few milliseconds can saturate the DB/connection pool and slow down consumers. Use indexed queries, sensible poll intervals, isolated fixture IDs, and avoid fanning out hundreds of GETs per iteration.

## 12. Clear Timeout Messages: Last Observation and Checkpoints

A weak error:

~~~text
ConditionTimeoutException: Condition not fulfilled within 10 seconds.
~~~

An error that pinpoints root causes:

~~~text
IT_TIMEOUT condition=order-confirmation
tenantId=T orderId=O eventId=E
budget=12s interval=200ms observations=44
expected=CONFIRMED
lastOrderStatus=RESERVED lastOrderVersion=2
lastProjectionStatus=PENDING lastProjectionVersion=1
outboxDispatched=true (not consumer completion)
consumerLastError=PAYMENT_503 attempts=2
paymentIntentStatus=RETRY_WAIT
lastReadAt=2026-12-12T04:00:00Z
hint=inspect payment provider stub journal and retry policy
~~~

**Poll only the single required source**; only upon failure gather additional read-only snapshots from the outbox, consumer, provider, or cache. If a diagnostic query is unavailable, print `unavailable` rather than replacing the original exception. Never log credentials, JWTs, signed URLs, or real PII.

### 12.1. Fields to Include

| Field | Purpose |
| --- | --- |
| Condition alias, expected | Know exactly what was being awaited |
| Tenant/job/order/event IDs | Scope down to the exact fixture |
| Deadline, interval, attempt count | Distinguish slow processing from a stuck poll |
| Last observed state/version | Distinguish pending, absent, and terminal failure |
| Last exception class/code | SQL mapping bug vs. transient HTTP failure |
| Last successful checkpoint | API accepted, DB committed, Kafka ACK, consumer done |
| Next diagnostic hint | Point to the boundary to inspect |

Without evidence, log `unknown`; never infer that the consumer processed an event just because the outbox dispatched it.

### 12.2. Capturing Snapshots Safely with `AtomicReference`

Awaitility conditions may run on another thread depending on configuration. Use an immutable DTO + `AtomicReference` and `AtomicInteger`:

~~~java
AtomicReference<JobSnapshot> last = new AtomicReference<>();
AtomicInteger observations = new AtomicInteger();

try {
    await("report job " + jobId + " becomes SUCCEEDED")
        .atMost(Duration.ofSeconds(12))
        .pollInterval(Duration.ofMillis(200))
        .until(() -> {
            JobSnapshot current = jobDao.read(tenantId, jobId);
            observations.incrementAndGet();
            last.set(current);

            if (current != null && (
                current.status() == JobStatus.FAILED ||
                current.status() == JobStatus.CANCELLED)) {
                throw new JobTerminalFailureException(
                    "Terminal state " + current.status() +
                    " errorCode=" + current.errorCode());
            }

            return current != null
                && current.status() == JobStatus.SUCCEEDED
                && storage.exists(current.resultKey());
        });
} catch (ConditionTimeoutException ex) {
    throw new AssertionError(
        "Job timeout tenant=" + tenantId +
        " job=" + jobId +
        " expected=SUCCEEDED+artifact-readable" +
        " observations=" + observations.get() +
        " last=" + safeDescribe(last.get()),
        ex);
}
~~~

`JobSnapshot`, `JobTerminalFailureException`, `jobDao`, `storage`, and `safeDescribe` are project-specific abstractions; `storage.exists` needs a per-call timeout and error classification. The terminal failure exception must not be swallowed by an `ignoreExceptions` configuration.

Example immutable snapshot:

~~~java
public record JobSnapshot(
    UUID id,
    JobStatus status,
    int attemptCount,
    String errorCode,
    String resultKey,
    Instant updatedAt
) {}
~~~

Do not hold a mutable JPA managed entity across threads; avoid putting secrets into `toString()`. On condition timeout, append safe read-only snapshots of the DB outbox, Kafka handler/assignment, provider stub journal, and projection/Redis as needed.

### 12.3. Diagnostics Need Their Own Timeout

A failure handler must not hang CI while calling an unavailable debug endpoint. Budget diagnostic collection; if unavailable, print `diagnosticsUnavailable=connection-timeout` and retain the original Awaitility exception as the cause. Never send extra Kafka events to "test if the consumer is alive" inside a timeout handler, as that mutates the state under investigation.

## 13. Fail-Fast, Retryable, and Unknown Errors

A polling loop should classify outcomes:

| Observation | Recommended Handling | Condition |
| --- | --- | --- |
| Job `QUEUED` / `RUNNING` | Continue | Not yet terminal |
| Job `RETRY_WAIT` | Continue | Recovery expected and budget remains |
| Unexpected job `FAILED` or `CANCELLED` | Fail fast | No valid automatic recovery |
| Policy-violating state transition | Fail fast | Evidence already present |
| HTTP 404 on eventual read projection | May continue | Contract allows delayed materialization |
| HTTP 401/403 with valid principal | Fail fast | Authorization is a precondition |
| HTTP 429/503 on read endpoint | May retry | Under finite quota/retry policy |
| Brief connection reset | May retry | Infrastructure genuinely transient |
| SQL syntax / unknown column | Fail fast | Query/migration bug |
| JSON/schema deserialization error | Fail fast | Contract bug |
| `NullPointerException` in predicate | Fail fast | Test/code bug |
| DB query timeout | Retry or fail | Per-call timeout, clear error classification |
| Kafka producer ACK failed | Trigger failure | Do not move on to poll an unsent event |

### 13.1. Never Ignore All Exceptions

Anti-pattern:

~~~java
await().ignoreExceptions()
    .atMost(Duration.ofSeconds(30))
    .until(() -> repository.findStatus(id)
        .equals("SUCCEEDED"));
~~~

An NPE or query mapping bug turns into a 30-second timeout. If you must ignore exceptions, restrict strictly:

~~~java
await("eventual projection")
    .ignoreExceptionsMatching(ex ->
        ex instanceof TransientDataAccessResourceException)
    .atMost(Duration.ofSeconds(10))
    .untilAsserted(() ->
        assertThat(readProjection(id).status())
            .isEqualTo("SUCCEEDED"));
~~~

This example depends on Awaitility/Spring versions and an application-appropriate classifier. Not every `TransientDataAccessResourceException` is safe to retry; null reads should explicitly represent absence instead of throwing NPE.

### 13.2. Do Not Throw `AssertionError` to "Fail Fast" Inside `untilAsserted`

`untilAsserted` is designed to retry `AssertionError` until the deadline expires. For a terminal `FAILED` job, throw a dedicated unchecked exception (not ignored) or use Awaitility's fail-fast facility for your version:

~~~java
if (snapshot.status() == JobStatus.FAILED) {
    throw new JobTerminalFailureException(
        "jobId=" + snapshot.id() +
        " terminalCode=" + snapshot.errorCode());
}
~~~

Terminal failures need to preserve stack traces and IDs rather than being disguised as "not yet succeeded".

### 13.3. Preserve the Last Transient Error

If a read endpoint repeatedly returns 503, the timeout must state `lastHttpStatus=503` and total attempts, not just `lastValue=null`. Record the (redacted) exception type or status code of the final read. Rate-limit logging rather than spamming full stack traces on every poll.

## 14. Custom Polling Helper: Monotonic Deadline

If a project does not use Awaitility, you can write a helper that reads state and stops after a deadline:

~~~java
public final class Polling {
    public static <T> T until(
            String description,
            Duration maxWait,
            Duration interval,
            Supplier<T> read,
            Predicate<T> done)
            throws InterruptedException {

        if (maxWait.isNegative() || maxWait.isZero()
                || interval.isNegative() || interval.isZero()) {
            throw new IllegalArgumentException(
                "Positive durations required");
        }

        long started = System.nanoTime();
        long maxNanos = maxWait.toNanos();
        int attempts = 0;
        T last;

        for (;;) {
            attempts++;
            last = read.get();
            long elapsed = System.nanoTime() - started;

            if (done.test(last) && elapsed <= maxNanos) {
                return last;
            }

            long remaining = maxNanos - elapsed;
            if (remaining <= 0) {
                throw new AssertionError(
                    "Timeout condition=" + description
                    + " budget=" + maxWait
                    + " attempts=" + attempts
                    + " last=" + last);
            }

            TimeUnit.NANOSECONDS.sleep(
                Math.min(remaining, interval.toNanos()));
        }
    }
}
~~~

Usage:

~~~java
JobSnapshot result = Polling.until(
    "export job " + jobId,
    Duration.ofSeconds(10),
    Duration.ofMillis(200),
    () -> jobDao.read(tenantId, jobId),
    s -> s != null && s.status() == JobStatus.SUCCEEDED);
~~~

This is an **educational skeleton**, not a production polling library. You should add per-call timeouts, transient error classification, fail-fast handling for terminal states, safe snapshot formatting, overflow handling for large `Duration.toNanos()`, attempt metrics, and interruption handling. A blocking `read.get()` can still defeat the deadline.

### 14.1. Check Deadline After Every Read

If a poll begins at second 9, the DB read stalls for 5 seconds, and returns success at second 14, a helper that checks the deadline only before the query would pass erroneously. The code above checks elapsed time after the read, though it still cannot **interrupt a hung JDBC call**. Configure sensible per-call query and socket timeouts, typically smaller than the remaining budget.

### 14.2. Do Not Swallow `Thread.interrupt`

Wrong:

~~~java
try {
    Thread.sleep(100);
} catch (InterruptedException ignored) {
}
~~~

Better: propagate `InterruptedException` or restore `Thread.currentThread().interrupt()` if the signature cannot throw it, then stop and clean up. Short sleeps inside a polling helper between checks are valid; a fixed `Thread.sleep(5000)` followed by a single assertion is a different, flawed pattern because it never checks the condition.

### 14.3. Monotonic Elapsed Time and Business Clock Are Two Layers

`System.nanoTime()` measures elapsed time; injected `Clock` governs business time such as `job.availableAt <= clock.instant()`. If the business Clock is fixed, a job will not become due even if the test polls for 60 seconds. Advance the Clock or test scheduler deliberately.

## 15. Positive, Negative, and Continuous Assertions

**Positive:** "Before the deadline, the job reaches SUCCEEDED."

~~~java
await("job " + jobId + " succeeded")
    .atMost(Duration.ofSeconds(10))
    .untilAsserted(() ->
        assertThat(readStatus(jobId))
            .isEqualTo(JobStatus.SUCCEEDED));
~~~

**Negative:** "No unauthorized charge occurs during a window after an event is rejected."

Reading the ledger once immediately after sending and seeing zero can pass even if a charge happens 100 ms later. With Awaitility 4.x:

~~~java
await("no unauthorized charge in observation window")
    .during(Duration.ofSeconds(2))
    .atMost(Duration.ofSeconds(3))
    .pollInterval(Duration.ofMillis(100))
    .untilAsserted(() ->
        assertThat(providerJournal.successfulCharges(intentId))
            .isZero());
~~~

`during` requires the condition to remain true across a sampling window; it **does not** prove an effect will never happen after the window or between samples. Check your exact Awaitility version.

### 15.1. Negative Tests Must Have a Processing Completion Marker

If you send an unauthorized Kafka event and observe 0 DB rows for 2 seconds, the test can pass simply because the consumer never received the record. Instead:

1. Trigger E once and wait for producer ACK.
2. Wait until the listener receives and finishes rejecting/skipping E, via audit/DLT or a test-owned completion probe.
3. Assert no forbidden business effect exists in the authoritative ledger.
4. If retries are pending, wait for them to settle or verify within a defined observation window.
5. Clean up by `eventId`/`tenantId`.

**"Not seen yet" is different from "processed without creating".** Negative assertions lacking completion evidence produce false greens.

### 15.2. Use a Fake Clock to Verify No Early Dispatch

~~~text
Clock = scheduledAt - 1 millisecond
Invoke trigger once → job count = 0
Clock = scheduledAt
Invoke trigger once → job count = 1
Invoke trigger again for same occurrence → count remains 1
~~~

This guards scheduler eligibility boundaries better than sleeping for cron, though verifying trigger registration/cron annotations needs a separate smoke test.

### 15.3. An Observation Window Does Not Replace a Safety Invariant

If policy forbids `FAILED -> CONFIRMED`, enforce DB/state-machine guards and write integration tests for forbidden transitions and event replay. A long observation window does not prove all future deliveries are blocked.

## 16. Stable Conditions and Oscillating States

A condition can briefly look true before regressing:

~~~text
t0: PENDING
t1: CONFIRMED
t2: RESERVED (stale event arrives)
t3: CONFIRMED (repair)
~~~

A positive `await` passing at `t1` misses the downgrade at `t2`. Distinguish:

- **Eventually true:** seen true at least once before the deadline.
- **Eventually stable:** stays true across a stability window.
- **Monotonic:** version/state never moves backwards.
- **Never bad:** no forbidden transition is ever committed under policy.

### 16.1. Verifying State After a Late Stale Event

~~~java
await("reaches CONFIRMED")
    .atMost(Duration.ofSeconds(10))
    .until(() -> readState(orderId).status() == CONFIRMED);

publishStaleEventAndAwaitHandling(orderId);

await("stays CONFIRMED after old event")
    .during(Duration.ofSeconds(1))
    .atMost(Duration.ofSeconds(2))
    .untilAsserted(() -> {
        OrderState state = readState(orderId);
        assertThat(state.status()).isEqualTo(CONFIRMED);
        assertThat(state.version()).isGreaterThanOrEqualTo(3L);
    });
~~~

`publishStaleEventAndAwaitHandling` must prove the consumer processed/skipped the stale event, not just that Kafka ACKed the producer. A finite observation window cannot prove every interleaving; version fencing and audit ledgers provide additional evidence.

### 16.2. Polling Cannot Catch Every Short-Lived Transition

If you must assert the sequence `PENDING -> RESERVED -> CONFIRMED`, polling every 100 ms can skip over `RESERVED` if it lasts only a few milliseconds. Use a durable transition audit/event ledger and check its ordering; increasing poll rates to 1 ms still cannot guarantee catching every state.

### 16.3. Read Replicas Can Cause Apparent Regressions

Two consecutive GETs hitting different read replicas with differing replication lag can see version 3 followed by version 2 even though the primary only moved forward. If the contract requires monotonic client reads, test against the real routing topology. If testing worker commits, use the primary DB as the oracle.

## 17. Causal Ordering: Waiting for the Consequence of This Test's Trigger

A scenario has correlation/ownership IDs:

~~~text
tenantId = T
requestId = K
orderId = O
eventId = E
expectedVersion = V
~~~

Poll by `(tenantId, orderId, expectedVersion)` or `eventId`. Never poll globally for "at least one CONFIRMED order" because another test could satisfy it.

### 17.1. Readiness Races Can Cause Infinite Waits

~~~text
JUnit creates Kafka topic T.
Producer sends event E and gets ACK.
Consumer group uses auto.offset.reset=latest,
  but is not yet assigned and has no position.
Consumer starts after E was appended.
E is never processed.
JUnit polls DB for 30 seconds and times out.
~~~

No timeout can rescue a record missed due to setup ordering. Measure broker readiness, topic metadata, listener assignment/initial position, producer ACK, handler processing, and DB commit separately. Use test-owned topics with `earliest` where appropriate, or wait for assignment before producing.

### 17.2. Do Not Let Shared Fixtures Cause False Greens

Polling `countCompletedJobs() > 0` can pass because of job B from another test. Every assertion and diagnostic must filter by scoped IDs. In parallel suites, avoid shared static mutable `lastStatus` fields and unintentionally shared Kafka topics/groups.

### 17.3. Outbox Dispatched Differs from Consumer Completed

`dispatched_at NOT NULL` only proves the relay marked it dispatched per implementation; it does not prove the consumer committed. When waiting for a business effect, poll the DB/provider state; when waiting for a projection, poll the read API. Separating checkpoints ensures timeouts point to the stalled boundary.

## 18. Multiple Sources: Waiting for Convergence Without Demanding an Impossible Snapshot

A business outcome may require:

~~~text
order.status == CONFIRMED
inventory.reservation == ACTIVE
payment.intent == SUCCEEDED
readProjection.version >= authoritative.version
~~~

There is no default atomic distributed snapshot spanning PostgreSQL, HTTP providers, Kafka, and Redis. Reading order version 3 and projection version 2 can be valid eventual lag. If the order advances to version 4 during polling, a moving expected target can keep the condition from ever passing.

### 18.1. Wait on Meaningful Checkpoints

1. Trigger the command with `requestId` K.
2. Wait for the authoritative order to reach its terminal outcome at version V.
3. Verify inventory/payment authoritative ledgers against invariants.
4. Wait for read projection `version >= V` and matching status, rather than chasing a continuously changing expected version.
5. If the workflow can advance further, re-query the source and check state-machine policy.
6. To verify history, read the audit/event ledger instead of trying to catch every transition via polling.

### 18.2. Awaiting Multiple Conditions When Truly Needed

~~~java
await("order settled across DB and projection")
    .atMost(Duration.ofSeconds(15))
    .untilAsserted(() -> {
        OrderState authoritative = readOrder(orderId);
        OrderView projection = readView(orderId);

        assertThat(authoritative.status())
            .isEqualTo(CONFIRMED);
        assertThat(projection.status())
            .isEqualTo(CONFIRMED);
        assertThat(projection.version())
            .isGreaterThanOrEqualTo(authoritative.version());
    });
~~~

This pattern is only appropriate when the final authoritative state is stable. If versions keep incrementing, capture a checkpoint V after the terminal state and poll the projection up to V.

### 18.3. Safety Violations Fail Fast Instead of Waiting to "Self-Heal"

If you observe `reservedUnits` exceeding capacity, that is a forbidden state, not an "eventually consistent intermediate state". The poller should fail fast and capture SQL/ledger evidence. Bounded polling handles valid intermediate states; it must never hide oversells or double-charges.

## 19. Interval, Backoff, and Jitter of the Polling Loop Itself

For short tests, a fixed 100–250 ms interval is easy to reason about. If an API is rate-limited, use capped backoff:

~~~text
Attempt 1: immediate
Attempt 2: +100ms
Attempt 3: +200ms
Attempt 4: +400ms
Attempt 5: +800ms
Later: capped at 1s
Stop: at overall deadline
~~~

**Test polling backoff** differs from **service retries**: one reads state, while the other can create business effects. Never use wait-condition retries to re-submit commands.

### 19.1. Trade-offs

| Policy | Advantage | Risk |
| --- | --- | --- |
| Fixed 100 ms | Fast detection | High DB/API query volume |
| Fixed 1 s | Lower load | Slower detection when condition becomes true |
| Exponential capped | Lower load on long workflows | Can skip over transient states |
| State-aware polling | Polls slower during `RETRY_WAIT` | Added complexity |
| Completion signal | Minimal polling needed | Observer coupling and races |

To capture every short transition, use event history rather than aggressive polling. The interval is a sampling policy, not proof that every state occurred.

### 19.2. Jitter Prevents Thundering Herds

Multiple parallel tests polling at the exact same 100 ms cadence can hit the DB in lockstep. Small jitter spreads the load; when testing a backoff algorithm itself, inject a seeded RNG or check bounds instead of asserting a random duration.

### 19.3. Count Actual Observations

A DB query can take 500 ms when the interval is 200 ms; actual poll count does not equal `deadline / interval`. Instrument attempts via `AtomicInteger` or a condition listener. Under load, cap maximum attempts/rate and optimize the read-only query.

## 20. Multi-Layer Timeouts: Budgeting Along the Dependency Chain

An integration test can span multiple phases:

~~~text
PostgreSQL/Kafka Testcontainers startup  45s
Spring context/migrations readiness     25s
Kafka listener assignment              10s
Business processing await              15s
Per JDBC/HTTP read                      1s
JUnit method timeout                   55s
CI job timeout                          5 min
~~~

Numbers are illustrative; phases may run outside the test method or overlap. Know **what each timeout covers**. Infrastructure must be ready before triggering the business request; do not let the business await swallow broker startup and report "order not confirmed".

### 20.1. Timeout Hierarchy

- Socket/JDBC query timeouts should be smaller than the remaining business budget whenever practical.
- Business await uses a finite deadline matching the workload.
- JUnit `@Timeout` leaves headroom for assertions, diagnostics, and cleanup.
- CI hard timeout is the outer safety net, not a replacement for condition-based waiting.
- A `@Timeout(5s)` method should not wrap `await().atMost(15s)` unless you intentionally want JUnit to abort early and lose diagnostics.

### 20.2. No Hard Real-Time Guarantees

Synchronous DB/HTTP calls may not respond to interruption instantaneously; OS scheduling and container load introduce variance. A Java polling loop cannot prove strict millisecond-level deadlines. Configure per-call timeouts, test-level deadlines, and CI hard limits; report clearly if a per-call read blocked.

### 20.3. Testing the Polling Helper Itself

A shared helper should have tests for:

- Condition true immediately -> does not sleep.
- False then true -> passes early.
- Always false -> times out with last value and attempts.
- Terminal failure -> fails fast, preserving stack trace.
- Transient error -> retries up to deadline.
- Thread interrupt -> stops/restores semantics properly.
- Slow query -> per-call timeout takes effect.
- Interval > remaining -> does not sleep past deadline.
- Diagnostic formatter with nulls/secrets -> does not leak sensitive data.

## 21. Virtual Time, Schedulers, and Monotonic Waits

An application using `@Scheduled`/`available_at` may inject a business `Clock`:

~~~java
Clock fixed = Clock.fixed(
    Instant.parse("2026-01-02T10:00:00Z"),
    ZoneOffset.UTC);

boolean due = !job.availableAt().isAfter(fixed.instant());
~~~

If the Clock is fixed, the job will not become due even if JUnit polls for 60 seconds. Test:

~~~text
Clock = T0; job availableAt = T0+60s.
Invoke due-job scan → job not eligible.
Advance controllable Clock to T0+60s.
Invoke scan → job eligible.
Await worker result with real monotonic elapsed deadline.
~~~

These are two distinct clocks: virtual business time controls eligibility, while monotonic elapsed time bounds waiting for execution. Never sleep for production cron/backoff durations in CI.

### 21.1. A Clock Bean Does Not Control All Schedulers

`@Scheduled`/`TaskScheduler` or Quartz may use an internal clock rather than the `Clock` injected into business services. Extract due-scanning into a directly invocable service, use a controllable scheduler, or use supported test hooks. A registration smoke test can verify cron/wiring without waiting for wall-clock fire times.

### 21.2. Zones and DST

Local-time crons can hit non-existent or repeated hours during DST. Define schedule occurrence policies and test with `ZoneId`/`ZonedDateTime`; Awaitility's elapsed clock remains monotonic and unaffected by DST/NTP.

### 21.3. Reactor Virtual Time Applies Only Within Its Boundary

`StepVerifier.withVirtualTime` controls properly wired Reactor schedulers, but it does not advance time for PostgreSQL, Redis TTL, Kafka brokers, networks, or hardcoded schedulers. When using real Testcontainers, state clearly which boundary is virtual and which remains wall time.

## 22. Concurrency: Polling Must Not Steal Consumers or Clean Up Too Early

Parallel tests can collide over static counters, Kafka groups, RabbitMQ queues, Redis keys, job table rows, or a single scheduler sweeping all jobs. If test A polls `countCompletedJobs() > 0`, a job from test B can make A pass. Poll by scoped IDs with explicit resource ownership.

### 22.1. Latches Create the Race; Polling Verifies the Outcome

~~~text
Worker A receives event E → pauses at checkpoint.
JUnit observes A reached checkpoint via CountDownLatch.
Worker B/transaction performs competing update.
JUnit releases A.
Await bounded business state.
Assert invariant + audit attempts.
~~~

Latches/barriers control ordering deterministically, and polling waits for the result once the workflow resumes. `Thread.sleep` to "hope for a race" is unreliable.

### 22.2. Never Poll with a Competing Consumer

A Kafka observer with the same group ID can steal partitions from the service listener. RabbitMQ `basicGet` on the service queue can steal deliveries intended for the handler. Use read-only DB probes, test-owned completion signals, or a dedicated Kafka observer group with deliberate offsets.

### 22.3. A Timeout Does Not Mean Background Workers Stopped

After an `await` times out, the listener may still process E and write to the DB. Stop owned workers/producers/schedulers and await completion/cancellation with a deadline before cleaning up fixtures. Never stop a global context shared by parallel tests you do not own.

## 23. Classifying CI Flakes by Last Checkpoint

| Symptom | Likely Cause | Evidence to Capture |
| --- | --- | --- |
| Row missing from the start | Trigger did not COMMIT or was rejected | HTTP status, transaction/outbox |
| Row stuck PENDING | Relay/consumer not running | Outbox, broker ACK, assignment |
| Row stuck RESERVED | Payment retry/compensation stalled | Provider ledger, retry state |
| DB CONFIRMED, API still PENDING | Projection/cache lag | Version, Redis key |
| API keeps returning 404 | Wrong tenant/ID/routing | Auth, URL, authoritative row |
| API returns 403 on every poll | Wrong test identity | Principal/authorization |
| Kafka ACKed but DB unchanged | Listener unassigned / wrong topic | Group/topic/offset logs |
| Rabbit ready=0, DB uncommitted | Unacked/DLT/unroutable | Queue state, listener logs |
| Query always returns same value | `REPEATABLE READ` / stale JPA entity | Transaction/persistence context |
| Every poll is very slow | Pool starvation / query timeout | Latency, connection metrics |
| Fails only in full suite | Shared fixture / late listener | IDs, context cache, cleanup |
| Times out only when CI is busy | Resource contention | CPU/Docker/readiness |
| Exception turned into timeout | Overly broad `ignoreExceptions` | Last exception class/stack |
| State passes then regresses | Stale event / read replica | Version history |
| CI hangs after test failure | Latch/executor not released | Thread dump / shutdown state |

### 23.1. When Is a Timeout a Real Bug?

The trigger committed, dependencies are healthy, and the business deadline elapsed, yet the order never reached a terminal outcome -> likely a liveness failure. If an oversell or double-charge is observed, that is a safety violation requiring fast failure; extending deadlines solves nothing.

### 23.2. When Is the Test Setup Wrong?

Sending a Kafka record before listener assignment with `latest` can drop the event. Leaving fixtures in an uncommitted transaction hides them from consumers. Holding a stale JPA managed entity during polling hides updates. Fix readiness, transactions, and read paths before raising timeouts.

### 23.3. Reruns Do Not Replace Root-Cause Analysis

Rerunning a flaky test can pass purely due to different timing. Preserve first-failure evidence and rerun rates; never treat a rerun pass as proof of deterministic correctness.

## 24. Example: HTTP 202 -> Job Execution -> Artifact

Report export flow:

~~~text
POST /reports → 202 + jobId=J
PostgreSQL J QUEUED (durable)
Worker claims J RUNNING
Storage uploads artifact
PostgreSQL J SUCCEEDED + result reference
GET /reports/J returns downloadable artifact
~~~

The test separates acceptance (job row committed), progress (worker claimed), completion (job `SUCCEEDED` **and** artifact readable), terminal failure (`FAILED`/`CANCELLED` fail fast), and recovery (restart does not multiply business effects).

### 24.1. Waiting Until the File Is Actually Readable

~~~java
await("report " + jobId + " downloadable")
    .atMost(Duration.ofSeconds(15))
    .pollInterval(Duration.ofMillis(250))
    .untilAsserted(() -> {
        JobRow job = readJob(jobId, tenantId);
        assertThat(job.status()).isEqualTo(SUCCEEDED);
        assertThat(job.resultReference()).isNotBlank();

        StoredObject object = storage.get(job.resultReference());
        assertThat(object.contentType()).isEqualTo("text/csv");
        assertThat(object.size()).isPositive();
    });
~~~

`readJob`, `storage`, and `StoredObject` are application helpers/types. Checking status alone is insufficient if the worker marks `SUCCEEDED` before uploading and crashes. On terminal `FAILED`, throw a dedicated exception with `jobId`/code rather than waiting the full 15 seconds.

### 24.2. Polling GET Must Not Re-Trigger the Job

A status GET could accidentally enqueue a refresh, inflating attempt counts with every poll. Verify that business effects/dispatches do not grow because of the observer. If the API contract intentionally refreshes, test refresh idempotency separately.

## 25. Choosing Deadlines Empirically in CI, Not by Intuition

Measure each segment:

- Testcontainers startup, Spring context/migrations.
- Listener readiness.
- Producer ACK -> consumer business DB commit.
- DB commit -> projection/Redis/API convergence.
- Per-call query/read latency.
- Shutdown and cleanup latency.

Measure on busy CI runners; never set global policy from a single laptop run.

### 25.1. Example Settings with Headroom

~~~text
Observed busy CI p99 business latency = 3.4s
Integration assertion deadline         = 8s
Poll interval                         = 150–250ms
JDBC/HTTP read timeout                = 0.5–1s
JUnit timeout                         = stages + diagnostics + cleanup
~~~

Numbers are illustrative. If p99 keeps climbing, investigate contention or bugs instead of raising deadlines indefinitely.

### 25.2. CI Deadlines Are Not Production SLOs

A test passing in 8 seconds against a payment stub does not prove production payments finish in 8 seconds. Production SLAs depend on vendors, networks, traffic, multi-region setups, and backpressure. Integration tests guard correctness and convergence in a controlled environment.

### 25.3. Longer Deadlines Do Not Always Slow Down Happy Paths

Awaitility returns as soon as the condition holds, so a reasonable `atMost` does not penalize passing tests. However, on real failures, overly long timeouts waste CI time. Fail-fast rules and good diagnostics cut that cost substantially.

## 26. Structured Failure Messages for CI

A reliable test does not merely pass consistently; when it fails, others must be able to **pinpoint the failing boundary** without rerunning repeatedly.

### 26.1. Distinguishing Three Failure Types

**Trigger failure** — command was never accepted:

~~~text
IT_TRIGGER_FAILED
scenario=OrderCreatedIT.reachesConfirmed
tenant=T request=K
POST /orders → HTTP 503
businessPollStarted=false
reason=API failed before durable acceptance
~~~

**Business timeout** — command accepted, outcome never appeared:

~~~text
IT_BUSINESS_TIMEOUT
scenario=OrderCreatedIT.reachesConfirmed
tenant=T order=O event=E
HTTP POST=202 orderCommitted=true
Kafka send ACK=true topic=it.orders.T partition=0 offset=24
expected=order CONFIRMED
lastObserved=RESERVED version=2
outbox=DISPATCHED
consumer=RUNNING attempt=3 lastError=PAYMENT_TIMEOUT
budget=12s attempts=48
~~~

**Terminal failure** — unexpected terminal result observed, no need to wait further:

~~~text
IT_TERMINAL_FAILURE
scenario=ReportExportIT.downloadable
tenant=T job=J
expected=SUCCEEDED+artifactReadable
actual=FAILED errorCode=INVALID_REPORT_SCHEMA
attempt=1
elapsed=430ms
~~~

You cannot collapse all three into a bare `ConditionTimeoutException` and call the message clear.

### 26.2. Causal Order for Diagnostics

If POST succeeded and DB state stays `PENDING`, investigate in causal order:

1. Did the business transaction COMMIT? Are the order/outbox rows in PostgreSQL?
2. Did the outbox relay claim/dispatch, or throw an exception?
3. Did the producer send to the right topic/queue and get a broker ACK?
4. Is the listener subscribed/assigned and able to deserialize?
5. Did the handler start, retry, or route to DLT?
6. Did the handler DB transaction COMMIT or ROLLBACK?
7. Did the read projection/cache receive the event/version?
8. Did API filters/tenant context return the right record?

Do not run expensive probes on every poll. Collect relevant checkpoints only on timeout; if fetching metadata/logs is costly, leverage pre-existing tracing/metrics and rate-limit diagnostics.

### 26.3. Preserve the Cause Chain

When wrapping an Awaitility timeout in a custom `AssertionError`, pass `cause=originalException`. If a diagnostic query fails, attach it as a suppressed note or safe text rather than overwriting the root cause of the business await. For terminal exceptions, include `errorCode`, attempts, and IDs in the message and stack trace.

### 26.4. Never Log Secrets

Fields to exclude from test failure logs:

- Authorization headers/JWTs, API keys, database passwords.
- Payment card/billing details, customer PII.
- Signed URLs / raw access tokens.
- Full broker payloads if they contain real data.
- Tenant data outside synthetic test fixtures.

Log only synthetic test IDs, statuses, versions, safe error codes, elapsed times, and boundary names.

## 27. Ensuring Timed-Out Tests Do Not Pollute the Suite

Awaitility only evaluates the test predicate; it does not own the workers. If `await` times out, the application may still be sending Kafka records or updating Redis. Teardown must be ordered.

~~~text
[1] Stop creating new test-owned commands/events.
[2] Stop test-owned outbox relay/scheduler/producers.
[3] Wait/cancel owned in-flight listeners/jobs with deadline.
[4] Record relevant last state and logs.
[5] Cleanup owned PostgreSQL/Redis rows/keys.
[6] Delete owned Kafka/Rabbit destinations if shared broker,
    or stop disposable containers.
[7] Close application context according to container lifetime.
~~~

Never stop a global listener bean if the same context serves other parallel tests; when per-test ownership is absent, run fault-injection tests sequentially or use isolated contexts/containers.

### 27.1. Async Work Escapes Test-Managed Rollback

If a JUnit test method is marked `@Transactional` and rolls back at the end, already-sent Kafka/HTTP events **do not** roll back with it. A task may keep running and write to the DB after rollback. Use dedicated fixture IDs, commit transactions when needed, and sequence cleanup after real completion states.

### 27.2. Context Cache Must Align with Container Lifetime

A static `@Container` can stop after a test class while Spring TestContext cache reuses the `ApplicationContext`/datasource client pointing to the old port. The next test class polls and times out with connection refused. Align container lifetimes with cached contexts, or explicitly isolate/dirty contexts when resources stop; never just raise poll timeouts.

### 27.3. If Cleanup Also Fails

A `finally` cleanup exception can mask the original timeout assertion. In test harnesses, attach cleanup failures as suppressed exceptions or separate error reports while preserving the original failure. Never silently swallow cleanup exceptions and leave dirty data for subsequent tests.

## 28. Fault Injection: Testing Timeout Behavior Itself

To verify polling helpers and workflows thoroughly, do not run only the happy path. Scenarios:

| Scenario | Setup | Outcome to Verify |
| --- | --- | --- |
| State already valid | DB already `CONFIRMED` | Passes early without waiting `maxWait` |
| State valid after 3 polls | Controlled worker release | Passes before deadline |
| State never changes | Worker paused | Timeout with `lastStatus`/IDs |
| Early terminal `FAILED` | Stub returns permanent error | Fails fast with error code |
| Transient HTTP 503 then 200 | Sequential stub responses | Narrow retries, passes |
| Invalid SQL syntax | Broken migration/query | Fails immediately, does not become timeout |
| Blocked read endpoint | Socket stall | Per-call timeout, no hanging thread |
| Consumer unassigned | Sent too early / `latest` | Clear readiness diagnostics |
| Late stale event | Version 2 then version 1 | No downgrade, completion marker |
| Duplicate message | Kafka redelivery | Exactly one business effect |
| Provider accepted, response lost | Stateful stub | No double-charge |
| Redis lag | Delayed projection | Read API eventually catches up |
| Test thread interrupted | JUnit cancels | Poll stops, worker cleaned up |
| Premature fixture cleanup | In-flight listener | Test detects late write |
| Parallel tests sharing ID | Deliberate collision in isolated run | Test exposes contamination |

### 28.1. Latches and Failpoints Create Repeatable Timing

~~~text
Worker reaches "before DB commit" checkpoint.
Worker signals latch STARTED.
JUnit reads DB: still PENDING.
JUnit releases worker.
Worker commits CONFIRMED.
Await bounded DB state.
~~~

Never use `Thread.sleep(300)` to guess when a worker hits a checkpoint; OS schedulers and CI load vary. When a test needs a concrete race, use scoped, bounded test hooks/barriers instead of injecting uncontrolled global latches into production paths.

### 28.2. Testing the Polling Helper with a Fake Observer

To unit-test `Polling.until`, an `AtomicInteger` can return a deterministic sequence of snapshots:

~~~java
AtomicInteger calls = new AtomicInteger();

String result = Polling.until(
    "three-step",
    Duration.ofSeconds(1),
    Duration.ofMillis(10),
    () -> switch (calls.incrementAndGet()) {
        case 1 -> "QUEUED";
        case 2 -> "RUNNING";
        default -> "SUCCEEDED";
    },
    "SUCCEEDED"::equals);

assertThat(result).isEqualTo("SUCCEEDED");
assertThat(calls.get()).isEqualTo(3);
~~~

This is a **unit test of the helper**, not an integration test across DB/broker. It proves the polling algorithm itself; actual integration tests must use real observation sources. Add corresponding tests for fail-fast, backoff, and terminal exceptions.

### 28.3. Never Turn "Negative Cases" into Mere Sleeps

If you need to prove a forbidden payment never happens when an event is rejected, you must know the event was actually processed/rejected before observing. Use an audit/attempt marker and then inspect the ledger. A long wait window does not substitute for **causal completion evidence**.

## 29. Anti-Patterns to Eliminate

| Anti-pattern | Why Dangerous | Replacement |
| --- | --- | --- |
| `Thread.sleep(5000)` then assert | Flaky in slow CI, wasteful in fast CI | Bounded condition polling |
| Fixed wait before polling | Pointless delay | Poll immediately or use readiness gate |
| `await().atMost(60s)` everywhere | Terminal bugs hidden for 60 seconds | Boundary-appropriate deadline + fail-fast |
| Unbounded `ignoreExceptions()` | Swallows SQL/schema/auth bugs | Narrow exception classifier |
| Polling POST/charge commands | Creates duplicate business effects | Trigger once, poll GET/read-only |
| Polling global completed count | Other tests cause false passes | Filter by IDs/tenant |
| Checking only Kafka ACK | Consumer may not have COMMITted | Poll business DB/ledger |
| Polling Rabbit queue with `basicGet` | Steals deliveries from service | Read-only DB/probe |
| Polling with same Kafka consumer group | Contends for partition assignment | Dedicated observer group or DB |
| Test-managed tx wrapping async flow | Consumer cannot see fixture | Commit seeded data |
| Keeping same JPA entity across polls | Stale persistence context | Fresh transaction/refresh |
| Polling source and comparing to self | Circular oracle | Independent authoritative source |
| Asserting projection right after POST 202 | System is eventual | Poll projection to checkpoint |
| Waiting for `SUCCEEDED` without checking artifact | Completion mark may be premature | Verify durable result |
| Polling only final value, ignoring duplicate history | Safety violation may vanish | Ledger/constraints/fault tests |
| Negative assert right after send | Consumer may not have received yet | Await rejection completion + no effect |
| Polling DB too aggressively | Causes load and flakiness | Sensible interval/backoff |
| Timing out before readiness settles | Missing readiness gate | Separate broker/consumer readiness |
| Missing last observation | Hard to debug in CI | Structured diagnostics |
| JUnit timeout shorter than await | Loses cause/cleanup | Consistent timeout hierarchy |
| Deleting fixtures while worker runs | Late side effects | Stop/await owned work |
| Raising deadlines indefinitely | Masks stuck workers/liveness bugs | Diagnose checkpoint/cause |
| Ignoring red test after green rerun | Flake remains hidden | Preserve first failure |

## 30. Practice Exercises

### Exercise 1 — A Long Sleep

A test calls POST, sleeps 7 seconds, and asserts `CONFIRMED`. Passes locally in 200 ms, occasionally fails in CI.

**Task:** write a bounded Awaitility assertion and explain why the happy path is faster.

**Hint:** poll by order ID, finite `atMost`, and 150–250 ms interval.

### Exercise 2 — Terminal Failure Reported as Timeout

A job turns `FAILED` at second 1, yet the test keeps waiting for `SUCCEEDED` until second 30.

**Task:** separate intermediate and terminal states to fail fast.

**Hint:** unchecked terminal exception/hook, error code, and attempt count.

### Exercise 3 — Kafka ACKed Yet Business Outcome Missing

Producer future completes, but the consumer had not yet been assigned partitions when the event arrived.

**Task:** what readiness condition is missing?

**Hint:** group/topic assignment, `auto.offset.reset`, and test-owned topics.

### Exercise 4 — Stale JPA Entity

The consumer updated the row, yet the test keeps reading a `PENDING` entity from the persistence context.

**Task:** diagnose and fix the observer.

**Hint:** new transaction/snapshot, `JdbcTemplate`, refresh/clear.

### Exercise 5 — SQL Bug Ignored

The predicate throws `BadSqlGrammarException`, but the test ignores all exceptions.

**Task:** fix fail-fast behavior and timeout diagnostics.

**Hint:** never ignore migration/query bugs.

### Exercise 6 — Negative Test Passes Because Consumer Never Ran

The test sends an unauthorized event, queries 0 ledger rows, and passes.

**Task:** add a completion marker.

**Hint:** audit rejection/DLT/consumer attempt + no forbidden effect.

### Exercise 7 — Read Model Version Regresses

The projection reaches v3 and then receives stale event v2.

**Task:** compare positive vs. stable assertions.

**Hint:** wait for v2 handling, assert version does not regress, use a version guard.

### Exercise 8 — Multi-Source Equality Fails Forever

The authoritative version keeps incrementing, and the projection always lags by one version.

**Task:** change the predicate to use a checkpoint.

**Hint:** wait for terminal V, then `projection >= V`.

### Exercise 9 — Per-Read Socket Timeout Too Large

Await uses `atMost(10s)`, while GET timeout is 45s.

**Task:** design a sensible timeout hierarchy.

**Hint:** per-call timeout, remaining deadline, JUnit headroom.

### Exercise 10 — Frozen Virtual Clock

A job's `availableAt` is in the future; the test awaits with Awaitility for 30 seconds, yet it never becomes due.

**Task:** fix how time is controlled.

**Hint:** advance Clock + trigger scan, Awaitility waits for worker outcome.

### Exercise 11 — Async Worker Keeps Running After Timeout

The test fails and cleanup deletes the order; the consumer creates a side effect afterwards.

**Task:** fix teardown lifecycle.

**Hint:** stop owned producers/listeners/async tasks, bounded drain, and exact IDs.

### Exercise 12 — Timeout Without Last State

CI prints only `ConditionTimeoutException`. Unclear whether HTTP, Kafka, or DB failed.

**Task:** design a minimal diagnostic payload.

**Hint:** condition, expected, last observed, IDs, attempts, elapsed, last error, and checkpoints.

### Exercise 13 — Polling Causes Heavy Load

200 tests poll Redis/DB every 5 ms, spiking CI CPU and slowing down consumers.

**Task:** choose a sampling strategy and alternatives.

**Hint:** interval/backoff/jitter, indexed read-only query, completion signal.

### Exercise 14 — Read-After-Write Across Replicas

GET observes v3, then the next GET sees v2 because two replicas have different lag.

**Task:** choose the oracle for checking worker commits vs. monotonic client reads.

**Hint:** primary DB vs. production read routing are different contracts.

### Exercise 15 — Writing Your Own `Polling.until`

A helper reads DB status with a monotonic deadline.

**Task:** write tests for immediate true, never true, terminal state, interruption, and slow reads.

**Hint:** fake observer, per-call timeout, and safe message formatting.

## 31. Checklist Before Marking an Integration Test Stable

- [ ] Trigger/commit/ACK are separated from background processing completion.
- [ ] Wait condition is a meaningful business predicate, not merely a method invocation.
- [ ] Observation source is the authoritative store or the read API matching the test's goal.
- [ ] Test triggers the command once; polling is strictly read-only.
- [ ] Predicate filters by the test's `tenantId`/`orderId`/`jobId`/`eventId`.
- [ ] Infrastructure readiness and consumer assignment are checked before triggering when needed.
- [ ] Fixtures are COMMITted whenever background consumers must read them.
- [ ] Polling reads a fresh transaction/snapshot rather than holding a stale JPA entity.
- [ ] Deadline is finite, interval is sensible, and no fixed sleep sits in the test body.
- [ ] Per-call query/socket timeouts are not disproportionately larger than the overall deadline.
- [ ] JUnit method timeout leaves headroom for Awaitility, diagnostics, and cleanup.
- [ ] Monotonic elapsed clock is separate from the injected business `Clock`.
- [ ] If virtual time is used, it is explicit which scheduler/broker is actually controlled.
- [ ] Cron/timezone/DST rules have dedicated tests when relevant.
- [ ] Intermediate states, terminal success, and terminal failure are classified.
- [ ] Terminal failures fail fast with error code and last state.
- [ ] Only an explicit list of transient exceptions is ignored.
- [ ] SQL/schema/authentication bugs are never converted into long timeouts.
- [ ] Positive awaits verify the right milestone without assuming all side effects were checked.
- [ ] Negative assertions wait for processing completion before concluding no effect occurred.
- [ ] Observation windows are bounded; never claim absolute "never" from a few samples.
- [ ] When monotonicity is required, stale events and version guards are tested.
- [ ] When state history is required, an audit/event ledger is used instead of ultra-fast polling.
- [ ] Multi-source convergence anchors on a stable version checkpoint.
- [ ] Observed safety violations fail fast instead of letting compensation hide them.
- [ ] Polling does not compete with the service's Kafka group or RabbitMQ queue.
- [ ] Poll intervals/backoff do not overload the DB or HTTP endpoints.
- [ ] Diagnostics report expected, last observed, IDs, deadline, attempts, and last error.
- [ ] Extra diagnostics are read-only, bounded by timeout, and redacted.
- [ ] Timeouts preserve the exception/cause chain without being masked by cleanup failures.
- [ ] Workers/background tasks are stopped/drained before deleting fixtures.
- [ ] Test containers, Spring TestContext cache, and clients share consistent lifecycles.
- [ ] Parallel tests do not share mutable probes, IDs, or global cleanups.
- [ ] CI distinguishes startup timeouts from business processing timeouts.
- [ ] JUnit/Failsafe/Gradle actually discover integration tests—no 0-test green builds.
- [ ] Flakiness is never "fixed" merely by raising timeouts or rerunning; first-failure evidence is preserved.

## 32. Conclusion

**Bounded polling is not a flexible sleep; it is an observation protocol with a deadline.** Test authors must know which business condition must hold, which source confirms it, which states may still progress, which outcomes represent unrecoverable failures, and what to report when waiting expires.

A strong integration test **triggers once -> verifies readiness/commit -> polls read-only state by correlation ID -> stops immediately when reached or fails fast on invalid terminal states -> emits last observations/checkpoints on timeout -> cleans up workers and fixtures by ownership**. Across APIs, PostgreSQL, Kafka, Redis, and background jobs, ACK, DB commit, consumer completion, and read-model convergence must stay distinct.

Combining JUnit, Spring TestContext, Testcontainers, Awaitility, virtual business Clocks, and controlled latches/barriers reduces dependence on machine speed. **Context-rich failure messages are part of determinism**: they ensure CI reports not just "10 seconds elapsed", but precisely *what was awaited, what was observed, and which boundary needs investigation*.
