# Testing Duplicate Requests and Idempotency

In a system with retries, a request may be sent multiple times even when a user initiated only a single business action. The server may have committed while the response was lost; the client may have timed out and retried; a message broker may redeliver an event; or a transaction may have hit a deadlock and the application re-ran the entire operation. If each execution creates a new effect, the system can create two orders, deduct money twice, or send duplicate notifications.

Idempotency testing must prove that multiple submissions of the same business intent produce a **single business effect**, even when requests arrive concurrently or the first attempt's outcome is ambiguous. Tests must verify API behavior, database constraints, transaction handling, and external side effects outside the database.

## 1. Define What Must Be Protected

Before writing tests, clearly specify the operation's idempotency contract. Example payment creation API:

```http
POST /payments
Idempotency-Key: 9f2c1a1e-7b6a-4d7c-a3c0-4d8f8a2e7c11
Content-Type: application/json

{
  "orderId": "ORD-125",
  "amount": 500000,
  "currency": "VND"
}
```

If the client resends the same key and same body, the API must recognize it as the same intent. The outcome may be replayed from the first execution, or the API may return an in-progress status per the defined contract. If the same key is reused with a different payload, the API must reject the key misuse.

A test should specify observable conditions upfront:

- Only one business payment/order is created for that key within its defined scope.
- Amount, order, and business attributes match the original request.
- Resubmissions with the same payload receive the same resource ID or stored business outcome.
- Requests with the same key but a different payload produce no additional effect and return an appropriate conflict error.
- If the first transaction rolls back before commit, a competing request can take over and succeed.
- Side effects like emitting events or calling a payment provider are not unintentionally repeated.

Do not check only HTTP status codes. Two `200 OK` responses do not prove the database holds only one payment. Conversely, `201 Created` on the first call and `200 OK` on a retry can both be valid if both represent the exact same payment.

## 2. Categorize Scenarios to Test

| Scenario | What Must Be Proven |
|---|---|
| Same key, same payload, sequential | Subsequent call replays the result; no new effect created |
| Same key, same payload, concurrent | UNIQUE constraint/claim logic allows only one effective execution |
| Same key, different payload | Fingerprint mismatch detected and request rejected |
| Different keys, same payload | Two independent requests processed per business rules; never merged just because bodies match |
| First transaction commits, response lost | Retry retrieves the committed outcome |
| First transaction rolls back before commit | Subsequent request can claim the key and proceed |
| Request arrives while status is in progress | API returns in-progress status or waits per contract; side effects do not run twice |
| Message redelivered | Consumer applies database effects only once for the same event ID |
| Worker dies after publishing, before ACK/marking complete | Event may be resent, but consumer deduplicates it |
| Key retention expires | Behavior matches retention policy and long-term business constraints |

These tests should be split across unit tests, real-database integration tests, API tests, and message-flow tests. Do not cram every case into one giant, hard-to-diagnose test.

## 3. Testing Sequential Same-Key, Same-Payload Requests

This is the foundational test, confirming replay logic before testing concurrency.

Procedure:

1. Generate a new idempotency key.
2. Send the create-payment request for the first time.
3. Record the payment ID and business response.
4. Resend the same key and same payload one or more times.
5. Query the database and verify only one payment exists.
6. Compare the responses across calls.

Illustrative Java/JUnit pseudocode:

```java
@Test
void replaysResultForSameKeyAndPayload() {
    String key = UUID.randomUUID().toString();
    CreatePaymentRequest request =
        new CreatePaymentRequest("ORD-125", 500_000, "VND");

    PaymentResponse first = paymentClient.create(key, request);
    PaymentResponse second = paymentClient.create(key, request);
    PaymentResponse third = paymentClient.create(key, request);

    assertThat(second.paymentId()).isEqualTo(first.paymentId());
    assertThat(third.paymentId()).isEqualTo(first.paymentId());
    assertThat(paymentRepository.countByOrderId("ORD-125")).isEqualTo(1);
    assertThat(idempotencyRepository.countByKey(key)).isEqualTo(1);
}
```

This snippet only illustrates test structure; class and repository names depend on your project. If business rules allow multiple payment attempts per order, assertions must count by idempotency key or payment attempt rather than assuming one payment per order.

### Which Response Fields to Compare?

Compare fields belonging to the business outcome:

- `paymentId` or `orderId`.
- Final `status`.
- `amount`, `currency`, and transaction identifiers.
- Result code or response body that the API contract promises to replay.

You need not compare request processing timestamps, per-HTTP-call request IDs, or tracing headers since those can vary across calls. The API contract must state which fields are replayed and which are freshly generated per transmission.

## 4. Testing Same Key with a Different Payload

An idempotency key represents one business intent. If a key was already used for `ORD-125`, a subsequent request must not reuse that key to create `ORD-126` or alter the amount.

Example:

```java
@Test
void rejectsDifferentPayloadForSameKey() {
    String key = UUID.randomUUID().toString();

    paymentClient.create(
        key,
        new CreatePaymentRequest("ORD-125", 500_000, "VND")
    );

    ApiException error = catchThrowableOfType(
        () -> paymentClient.create(
            key,
            new CreatePaymentRequest("ORD-126", 900_000, "VND")
        ),
        ApiException.class
    );

    assertThat(error.statusCode()).isEqualTo(409);
    assertThat(paymentRepository.count()).isEqualTo(1);
}
```

Tests must verify:

- The server compares a fingerprint of the canonicalized payload.
- Mismatched requests are rejected per contract, typically `409 Conflict`.
- No second payment exists.
- The original outcome is not overwritten.

Include tests for both meaningful and non-meaningful differences. For example, if JSON property order or whitespace does not change meaning, those payloads may canonicalize to the same fingerprint. Conversely, changing `amount`, `currency`, `orderId`, or business-significant fields must produce a different fingerprint.

## 5. Testing Different Keys with Identical Payloads

Never accidentally merge two independent requests merely because their bodies look identical. If a customer genuinely creates two separate payment intents with two distinct keys, the system must apply the appropriate business rules.

```java
@Test
void differentKeysRepresentDifferentRequests() {
    CreatePaymentRequest request =
        new CreatePaymentRequest("ORD-125", 500_000, "VND");

    PaymentResponse first = paymentClient.create(
        UUID.randomUUID().toString(), request);
    PaymentResponse second = paymentClient.create(
        UUID.randomUUID().toString(), request);

    assertThat(first.paymentId()).isNotEqualTo(second.paymentId());
}
```

Exact assertions depend on business rules. If the system has `UNIQUE(order_id)` and forbids paying an order twice, the second request will be rejected by that domain constraint. The goal of this test is distinguishing two protection layers: idempotency keys detect retries of the same request; order/payment constraints enforce "at most one payment per order" if that rule exists.

## 6. Testing Two Concurrent Requests with the Same Key

This is the most critical test for idempotency in a concurrent environment. Two requests with the same key must genuinely execute through two independent transactions and database connections.

### Using a Barrier to Start Simultaneously

Use `CyclicBarrier` or `CountDownLatch` to synchronize threads before invoking the service:

```java
@Test
void concurrentRequestsWithSameKeyCreateOnePayment() throws Exception {
    String key = UUID.randomUUID().toString();
    CreatePaymentRequest request =
        new CreatePaymentRequest("ORD-125", 500_000, "VND");

    int workers = 2;
    ExecutorService pool = Executors.newFixedThreadPool(workers);
    CountDownLatch ready = new CountDownLatch(workers);
    CountDownLatch start = new CountDownLatch(1);

    try {
        List<Future<PaymentResponse>> futures = new ArrayList<>();

        for (int i = 0; i < workers; i++) {
            futures.add(pool.submit(() -> {
                ready.countDown();
                start.await();
                return paymentService.create(key, request);
            }));
        }

        assertThat(ready.await(5, TimeUnit.SECONDS)).isTrue();
        start.countDown();

        PaymentResponse first = futures.get(0).get(10, TimeUnit.SECONDS);
        PaymentResponse second = futures.get(1).get(10, TimeUnit.SECONDS);

        assertThat(first.paymentId()).isEqualTo(second.paymentId());
        assertThat(paymentRepository.countByOrderId("ORD-125")).isEqualTo(1);
        assertThat(idempotencyRepository.countByKey(key)).isEqualTo(1);
    } finally {
        start.countDown();
        pool.shutdownNow();
        assertThat(pool.awaitTermination(5, TimeUnit.SECONDS)).isTrue();
    }
}
```

A barrier only aligns start times; it does not strictly guarantee both threads hit the INSERT at the exact same nanosecond. Still, it is useful for inducing repeatable contention without `Thread.sleep`. For finer control, place a test hook or latch at the repository boundary after the first transaction claims the key but before commit, then let the second request enter. Hooks belong strictly to tests and must stay out of production paths.

### What to Guarantee in the Test

- Each thread uses a separate transaction and connection.
- Never share a non-thread-safe EntityManager/session across threads.
- Do not wrap the test in an outer test-framework transaction when worker threads must commit independently.
- The connection pool must have enough connections for all workers; otherwise the test waits on the pool instead of testing lock contention.
- Add timeouts on `Future.get` and `await` so tests never hang forever.
- Use a fresh key per run so prior test data never skews outcomes.

In Spring Test, a transaction started by `@Transactional` on the test thread does not automatically propagate into `ExecutorService` threads. Concurrent tests should normally let each service call open its own transaction via the transaction manager, then query results after all Futures complete.

## 7. Testing When the First Request Rolls Back

If the first transaction claims a key and then rolls back before commit, the second request must have a chance to execute the operation. This verifies a key is never permanently stranded by a failed transaction.

The test can use a hook inside the service/repository:

1. T1 begins a transaction and inserts the idempotency record.
2. T1 pauses at a test hook before creating the payment/committing.
3. T2 sends the same key and blocks waiting on the unique conflict.
4. The test forces T1 to throw an exception so it rolls back.
5. T2 proceeds, inserts the key, and creates the payment.
6. Verify T2 succeeds and only one payment exists.

```text
T1: INSERT key K ── test hook ── ROLLBACK
                         │
T2: INSERT key K ────────┴── waits ── insert succeeds
                                      creates payment
                                      COMMIT
```

This test is especially vital if your implementation relies on a unique index to coordinate contention. When T1 rolls back, the DBMS must release the uncommitted claim so T2 can proceed.

Never use `sleep(500)` hoping T2 is already waiting at the right spot. Use latches, barriers, or test-hook signals to establish state. Also ensure hooks are always released in `finally`, even if assertions fail.

## 8. Testing Timeout After Commit but Before Response

This scenario frequently causes double charges in practice:

1. The server creates the payment and saves the idempotency response.
2. The database commit succeeds.
3. A simulated failure drops the response before the client receives it.
4. The client resends the same key and payload.
5. The server returns the already-existing payment.

Inject the fault at the boundary **after the transaction commits but before the HTTP response is sent**. You can use a decorator, interceptor, or test-only hook so the first call throws an error simulating a post-commit connection drop.

Assertions:

- On the first call, the client sees a timeout or transport error.
- The database still contains one committed payment.
- The retry request with the same key receives the same payment ID.
- Payment count and idempotency record count remain 1.
- Business events contain only one logical event ID for that payment.

Do not simulate a timeout by forcing the transaction to roll back. Those are two different scenarios: timeouts can happen post-commit, whereas rollback means changes were never confirmed. Tests must cover both.

## 9. Testing Failures Before Commit and After Commit

A fault-injection test can place failures at distinct points across the transaction:

| Fault Injection Point | Expected State |
|---|---|
| Before inserting idempotency record | No record, no payment |
| After inserting key, before inserting payment | Both key and domain changes roll back |
| After inserting payment, before saving response | Both payment and key roll back if in same transaction |
| After saving response, before commit | Entire transaction rolls back |
| After commit, before HTTP response | Record and payment exist; retry replays outcome |
| After commit, before message ACK | Message may be redelivered; consumer deduplicates |

In an atomic transaction model, pre-commit failures must leave state as though never processed. Post-commit failures must never lose the idempotency trail. Together, these tests confirm atomic boundaries are placed correctly.

## 10. Testing UNIQUE Constraints on a Real Database

Unit tests with mock repositories can verify duplicate-key exception-handling branches, yet they cannot prove a real unique index coordinates two concurrent transactions. You need integration tests on the target DBMS type and version.

Example DDL:

```sql
CREATE TABLE idempotency_requests (
    tenant_id BIGINT NOT NULL,
    operation_name VARCHAR(80) NOT NULL,
    idempotency_key VARCHAR(120) NOT NULL,
    request_hash VARCHAR(64) NOT NULL,
    status VARCHAR(30) NOT NULL,
    response_body TEXT,
    CONSTRAINT uq_idempotency_key
        UNIQUE (tenant_id, operation_name, idempotency_key)
);
```

Integration tests should verify:

- Two inserts with the same key cannot both commit two records.
- One transaction with an uncommitted key insert can make a second transaction wait.
- If the first transaction commits, the second handles the duplicate per design.
- If the first transaction rolls back, the second inserts successfully.
- Uniqueness scope works properly per tenant and operation.
- `NULL` handling, collation, case sensitivity, or composite keys follow production configuration if relevant to business rules.

### Using Testcontainers

In Java, Testcontainers can launch a real database for integration tests—for instance, a PostgreSQL container if production runs PostgreSQL. Tests should apply real schemas and unique constraints, then use multiple connections to drive contention.

H2 or other in-memory databases are handy for fast tests, yet they must not be the sole evidence for concurrency. Locking, unique-index conflicts, isolation levels, and error codes vary across DBMS engines. Testcontainers also does not replace testing against production configurations if production relies on specialized extensions, isolation settings, or features.

## 11. Testing Error Codes and Transaction State

When duplicate keys are inserted, the database may raise a duplicate-key error; when using `ON CONFLICT DO NOTHING`, the repository may receive zero inserted rows. When serialization or deadlock occurs, the transaction may transition to an error state.

Tests must confirm the application classifies errors accurately:

| Database Condition | Application Behavior to Verify |
|---|---|
| Unique conflict, same key, same hash | Read existing record and replay result or report in-progress |
| Unique conflict, same key, different hash | Return payload conflict error |
| Unique conflict on another business key | Handle per domain rules; never mistake for idempotency replay |
| Deadlock victim | Roll back and retry full transaction within bounds |
| Serialization failure | Fresh transaction, fresh snapshot, re-read and re-check |
| Connection lost after commit | Retry same key and look up committed result |

Never catch every `DataIntegrityViolationException` and treat it as a duplicate request. A unique violation on `email`, `order_id`, or a foreign key means something very different from a unique conflict on `idempotency_key`. Distinguish specific constraint names, SQLSTATEs, or error codes.

## 12. Testing Outbox and Consumer Deduplication

If payment creation also emits `PaymentCreated`, test both the outbox and the consumer.

### Testing the Outbox

- Payment and outbox event are inserted in the same transaction.
- If the transaction rolls back, neither payment nor outbox event exists.
- If the transaction commits, one logical event exists for the payment.
- Retrying with the same idempotency key creates no extra payment event.

### Testing Consumer Duplicate Delivery

Simulate the broker delivering the same `event_id` twice:

```text
Message 1: event_id = EVT-9001
Message 2: event_id = EVT-9001 (redelivery)
```

The consumer should insert `event_id` into an inbox table with a unique constraint and update domain data in the same transaction. After two deliveries, the business effect count remains 1.

### Testing Crash After Processing but Before ACK

This is a critical failure window:

1. Consumer receives event.
2. Consumer inserts inbox marker and updates data.
3. Transaction commits.
4. Consumer crashes before ACKing the broker.
5. Broker redelivers the event.
6. Consumer sees the event ID was already processed and skips applying the effect a second time.

If the consumer ACKs before database commit, a crash can drop the event without applying business changes. If commit succeeds but ACK fails, redelivery is normal; the inbox must handle it cleanly.

## 13. Testing External Providers and Side Effects

The database cannot roll back emails, SMS messages, or payments already processed by an external provider. If a service calls an external provider, test that boundary separately.

For payment providers supporting idempotency:

- Two calls for the same payment intent send the same provider idempotency key.
- A timeout after the provider processed the request followed by retry creates no second charge.
- Same provider key with a different payload is rejected per provider contract.
- Internal keys map deterministically to provider keys.
- The system can query/reconcile status when call outcomes are ambiguous.

Mock servers can verify the application sends the right key and handles responses. Yet proving provider behavior requires sandbox or contract tests against the provider API; mocks cannot prove an external server truly deduplicates.

For email/SMS providers lacking idempotency support, tests must acknowledge the limitation: a worker might resend if the response is lost after the provider accepts the request. You can reduce risk via outbox patterns, internal deduplication, delivery statuses, and reconciliation, but do not claim exactly-once delivery guarantees when the provider lacks equivalent support.

## 14. Testing PROCESSING State and Lease Recovery

For short single-transaction operations, duplicate-key requests typically wait for the first transaction to finish and then read its result. When a system commits a `PROCESSING` state so a worker runs multi-step work, also test:

- Duplicate-key requests arriving while the job is `PROCESSING` get the contract-defined response, such as `202 Accepted` or an in-progress status.
- Two workers cannot both claim a job holding a valid lease.
- The owning worker can renew its lease atomically.
- If the worker dies and the lease expires, another worker can re-claim the job.
- If the old worker returns after its lease expires, it cannot overwrite the new owner's result; fencing tokens or monotonic versions can enforce this.
- Once the job completes, all requests with the same key receive the same final outcome.
- Terminal failures are distinguished from retryable failures.

Do not test only the happy path of `PROCESSING`. Worker crash recovery and competing claims are where double side effects happen most often.

## 15. Load Testing and Randomized Repetition

After deterministic tests, run stress tests with many requests sharing the same key to raise the odds of exposing race conditions.

Example target test:

```text
Workers: 20
Submissions: 100
Idempotency key: one shared key
Payload: identical

Expectations:
  - Every response succeeds or replays the same payment ID
  - One payment record
  - One idempotency record
  - One logical event in the outbox
```

Then run another batch with many independent keys to ensure the system does not accidentally serialize all requests globally or mis-scope keys.

Stress tests complement deterministic tests rather than replacing them. A rare race may not appear across 100 runs; tests must control synchronization points to reproduce contention windows reliably.

### Metrics to Observe

- Initial request count, replay count, and payload conflict count.
- Actual payment/order records created.
- Duplicate-key conflicts and serialization/deadlock retries.
- Events written to outbox and consumer redelivery counts.
- Unique-index/row-lock wait times and p95/p99 latency.
- Stale `PROCESSING` jobs or expired leases.

Logs and metrics do not replace test assertions, yet they explain why load tests fail or why latency spikes when many requests share one key.

## 16. Avoiding Flaky Concurrency Tests

Concurrency tests become flaky when they depend on thread scheduling timing or machine speed. Key principles:

- Use `CountDownLatch`, `CyclicBarrier`, or test hooks instead of `Thread.sleep` to control ordering.
- Use a real database and separate connections for each competing transaction.
- Never share sessions/EntityManagers across threads.
- Set finite timeouts on latches, futures, and the overall test.
- Release latches and shut down executors in `finally`.
- Generate isolated keys and fixtures per test; avoid order-dependent tests.
- Never wrap a concurrency test in an enclosing transaction when child threads must observe independent commits.
- Wait for all Futures to complete before running final assertion queries.
- When a test fails, capture SQLSTATE, transaction IDs, and lock logs if possible, without making logs the sole pass condition.

To confirm T2 genuinely waits on a unique conflict, a test hook can emit a signal right before or after a controlled claim point. Hooks must exist only in test configurations; never ship test latches or sleeps into production code.

## 17. Layered Test Suite Example

| Test Layer | Scope | Example Assertions |
|---|---|---|
| Unit | Request canonicalization, fingerprinting, status classification | Equivalent payloads hash identically; business-different payloads hash differently |
| Repository integration | UNIQUE constraints, insert conflicts, transaction rollback | Two inserts with same key cannot both commit |
| Service integration | Key claiming, payment creation, saving response in transaction | Exactly one payment and one idempotency record |
| Concurrent integration | Multiple transactions with same key | Responses share same resource ID; zero duplicate effects |
| API integration | Timeouts, replay, payload mismatch, PROCESSING state | Status/body conform to contract; no new resource created |
| Outbox/consumer integration | Publishing, redelivery, inbox | Single database effect even across multiple deliveries |
| Provider contract/sandbox | External service idempotency | Same provider key creates no second charge |
| Load/resilience | Concurrent retries, transient faults, crash injection | Zero invariant violations under load and recovery |

A pipeline can run fast unit tests on every commit, database integration tests in CI, and stress/resilience tests on a separate schedule or staging environment. Heavy tests or tests needing external sandboxes should be separated from the fast suite.

## 18. Assertion Checklist for an Idempotent Payment

For a payment operation, verify state across multiple layers after each critical test scenario:

| Layer | What to Verify |
|---|---|
| API | Response, error codes, and resource ID match contract |
| Idempotency table | Single record for key scope; request hash and status accurate |
| Payment table | Single logical payment, correct order and amount |
| Ledger | No two debit postings for the same payment intent |
| Outbox | Single logical event for the committed payment |
| Consumer inbox | Event ID applied only once |
| Provider | Provider key stayed stable across retries; state reconciled |
| Retry | Same key preserved; business errors not retried endlessly |

If the payment table holds only one row while the ledger debited twice, the test must still fail. Idempotency must be verified at the point where final business effects are created, not just in the key-storage table.

## 19. Common Testing Mistakes

| Test Mistake | Why It Is Insufficient | How to Improve |
|---|---|---|
| Calling the API twice sequentially | Creates no concurrency between transactions | Add concurrent tests with separate connections |
| Asserting only status codes | Both requests can succeed while creating two rows | Count business effects and compare resource IDs |
| Fully mocking repositories | Never tests real UNIQUE indexes or locking | Add integration tests with a real DBMS |
| Using `Thread.sleep` to induce races | Timing depends on hardware and scheduler | Use barriers, latches, or test hooks |
| Wrapping concurrent test in `@Transactional` | Worker threads use separate transactions and miss test data | Let the service open independent transactions; seed/clean up explicitly |
| Same key without checking payload | Can silently replay old outcome for a different request | Test fingerprint mismatches |
| Testing only when first transaction commits | Misses whether a second request can take over after rollback | Add a first-transaction rollback test |
| Testing database only, ignoring outbox/provider | External side effects can still duplicate | Test inbox, provider keys, and crash windows |
| Unbounded retries in tests | Can mask recurring deadlocks or serialization failures | Cap retries and assert attempt counts |
| Deleting idempotency records right after test | Fails to test retention/replay behavior | Test retention and expiry policies separately |

## 20. Self-Check

**Scenario 1:** A test sends the same key and same payload twice, and both responses return `200 OK`. Can we conclude the operation is idempotent?

**Answer:** No. You must verify both responses represent the same resource ID/outcome and the database holds only one business effect. Status codes alone do not prove absence of duplicates.

**Scenario 2:** Two threads send the same key concurrently. Why must they not share an EntityManager or connection?

**Answer:** An EntityManager/session is generally not thread-safe, and one connection does not represent two independent transactions. Tests need separate transactions and connections to reproduce real contention.

**Scenario 3:** The server commits a payment and then loses the response. Where should the test place fault injection?

**Answer:** After the transaction commits successfully but before the HTTP response reaches the client. When retrying with the same key, the test verifies the server replays the existing payment without creating a second one.

**Scenario 4:** T1 inserts an idempotency key and rolls back before commit while T2 waits on the same key. What is the expected outcome?

**Answer:** Once T1 rolls back, T2 can insert the key and complete the operation. The test verifies no record/payment remains from T1 and only one outcome committed by T2 exists.

**Scenario 5:** A test passes on H2, while production runs PostgreSQL. Is that sufficient proof of unique-index contention behavior?

**Answer:** No. Locking and transaction behavior differ across DBMS engines. You need integration tests on real PostgreSQL or a matching container version/configuration.

**Scenario 6:** An outbox worker publishes an event and crashes before marking it sent. What must the test verify on the consumer?

**Answer:** When the broker redelivers the same event ID, the consumer recognizes the event was already processed and does not apply database effects a second time. Inbox markers and domain updates must share the same transaction.

**Scenario 7:** The same key is submitted with two different amounts. Is it enough for the test to verify no second payment was created?

**Answer:** No. Verify the API returns a payload conflict error per contract, the original result remains untouched, and a mismatched-payload request is never treated as a valid replay.

When testing idempotency, simulate sequential resends, concurrent contention, and connection-loss windows around commit. Use a real database to test UNIQUE constraints and transactions, synchronize threads with latches/barriers instead of guessed delays, and verify effects across payments, ledgers, outbox, and consumers. A test that merely proves a response succeeded is not enough; what must be proven is that one business intent produces only one confirmed outcome.
