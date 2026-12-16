# Testing Duplicates, Connection Drops, and External Side Effects

## Lesson objectives

In **Dataflow Programming**, a record can be redelivered after a timeout, broker reconnect, consumer restart, or checkpoint recovery. An external call may also have committed even when the client never received a response. Retrying without identity and idempotency can cause a single event to create multiple payments, duplicate writes, or repeated notifications.

Pipeline testing must therefore cover both normal execution and the uncertain intervals between receiving data, processing, committing side effects, and acknowledging sources. This lesson focuses on three scenario groups: duplicate records, connection drops, and external side effects.

After this lesson, learners will be able to:

- Define event identity and distinguish duplicates from two valid events with identical payloads.
- Test sequential duplicates, concurrent duplicates, and duplicates after restart/replay.
- Simulate connection drops before sending, mid-processing, and after remote commit.
- Identify ACK boundaries to avoid losing records.
- Verify idempotency keys, inbox/deduplication stores, and transactional outboxes.
- Test side effects to databases, payment gateways, HTTP APIs, emails, or message brokers.
- Distinguish definite non-commits from ambiguous outcomes.
- Use fakes, stubs, contract tests, and fault injection to verify recovery.
- Verify retry budgets, backoff, timeouts, DLQs, and reconciliation.
- Build reproducible Java 17 tests without calling production systems.

## 1. Why are happy-path tests insufficient?

An order-processing pipeline can be modeled as:

~~~mermaid
flowchart LR
    S["Source"] --> V["Validate"]
    V --> E["Enrich"]
    E --> X["External payment"]
    X --> D["Persist result"]
    D --> A["ACK source"]
~~~

Happy-path tests verify a record traverses the graph and yields the right output. In real operation, however, the following scenarios occur:

- The source emits the same event a second time because the previous ACK was lost.
- The consumer finishes processing yet crashes before ACKing.
- The client times out after the payment gateway has already committed.
- A connection resets mid-request so the client does not know whether the server received it.
- Retries run concurrently on two workers.
- Database commit succeeds while the response drops.
- The consumer performs a side effect then crashes before updating deduplication state.
- The DLQ is unavailable right when a failed record needs handoff.

Tests must verify data invariants across all of these scenarios rather than checking only a single successful invocation.

### Core invariants

| Invariant | Meaning |
|---|---|
| Stable event identity | An event keeps a stable identity across retries and replays |
| Duplicate-safe processing | Redelivering the same event never repeats side effects |
| ACK after durable outcome | ACK only after results or error handoffs are durable |
| Bounded retries | Retries have capped attempts, deadlines, and backoff |
| Ambiguous results are reconciled | Timeouts after commit are not misread as definite failures |
| External effects are idempotent | Repeating an idempotency key performs no second mutation |
| Failures are observable | Errors, retries, duplicates, and DLQs are traceable |
| Recovery preserves data | Restarts/replays lose no unsettled records |

## 2. Defining duplicate records

Before writing duplicate tests, define what constitutes a duplicate in business terms.

### Event identity differs from payload equality

Two events with identical payloads are not necessarily duplicates:

~~~text
Event A: eventId=evt-100, customer=42, amount=500
Event B: eventId=evt-101, customer=42, amount=500
~~~

Two events with the same customer and amount yet different `eventId` values may represent two valid transactions.

Conversely, the same `eventId` with differing payloads is an identity conflict:

~~~text
First delivery:  eventId=evt-100, amount=500
Second delivery: eventId=evt-100, amount=900
~~~

Never silently treat these two payloads as a valid duplicate. Verify payload hashes/versions, log conflicts, and quarantine or error per contract.

### Choosing idempotency keys

A key should:

- Remain stable across all retries and redeliveries.
- Distinguish operations if one event triggers multiple side effects.
- Have explicit scope, e.g., tenant + event ID + operation name.
- Never depend on random timestamps regenerated per retry.
- Be forwarded to external APIs that support idempotency.

Example:

~~~text
tenant-7:event-100:authorize-payment
tenant-7:event-100:publish-invoice
~~~

One event may drive multiple operations; sharing one key across all side effects can erroneously deduplicate two distinct actions.

### Duplicate types to test

| Duplicate type | How it arises | What to verify |
|---|---|---|
| Sequential redelivery | Source resends after timeout | Side effect happens only once |
| Concurrent duplicate | Two workers receive the same event nearly simultaneously | Claim/idempotency is atomic |
| Replay after restart | Restoring checkpoint and re-reading records | Event identity stays stable |
| Duplicate after ACK loss | Side effect succeeded while ACK dropped | Redelivery creates no new effect |
| Same key, changed payload | Producer mistakenly reuses an event ID | Conflict is detected |
| Duplicate across partitions | Routing/rebalancing sends event to another worker | Deduplication store has proper scope |

## 3. Testing deduplication and inboxes

A consumer can record processed event IDs in an inbox/deduplication store. However, "check ID, perform side effect, mark complete" must be atomic or backed by an idempotent sink.

### Risky processing pattern

~~~text
if eventId not seen:
    call external service
    mark eventId as processed
~~~

If the process crashes after the external service commits yet before marking processed, the record replays and repeats the side effect.

If marked processed before calling the external service, crashing in between can drop the side effect.

### Transactional inbox

When the inbox and business updates live in the same database, use a transaction:

~~~text
BEGIN
  INSERT inbox(event_id, payload_hash)
    -- unique constraint on event_id
  UPDATE business_state ...
  INSERT outbox(...) ...
COMMIT
~~~

If `eventId` already exists, the transaction detects the duplicate and skips the business update. Unique constraints or compare-and-set operations prevent two competing workers from claiming the same event.

### An inbox does not make external APIs transactional

A local database transaction cannot wrap a payment gateway or email provider. External side effects require provider-supported idempotency keys, outbox/inbox patterns, sagas, or reconciliation. Never assume a local transaction guarantees cross-system exactly-once execution.

### Inbox states to test

- New event claimed and processed.
- Already-completed event received again.
- Two consumers racing to claim the same event concurrently.
- Consumer crashing while status is `IN_PROGRESS`.
- Lease/claim expiring and another worker taking over.
- Event ID exists with a different payload hash.
- Inbox store timeout or unavailability.
- Retention expiring followed by replaying an old event.

When using an `IN_PROGRESS` state, define leases/owners/versions and recovery rules for abandoned claims. A single boolean `processed` flag cannot distinguish in-flight execution from completion.

## 4. Simulating connection drops

Connection drops are not a single failure mode. Where the drop happens determines whether the client knows the operation occurred.

### Points to distinguish

~~~mermaid
sequenceDiagram
    participant C as Consumer
    participant N as Network
    participant R as Remote service
    C->>N: Send request
    N->>R: Deliver request
    R->>R: Commit side effect
    R--xN: Response lost
    N--xC: Connection reset / timeout
    Note over C,R: Client does not know remote committed
    C->>N: Retry with same idempotency key
    N->>R: Retry request
    R-->>C: Return original result
~~~

### Connection failure matrix

| Failure point | Could remote have received request? | Could side effect have committed? | Handling |
|---|---|---|---|
| DNS/connect fails before send | Usually no | Usually no | Retry per policy |
| Connection drops mid-send | Uncertain | Possibly | Use idempotency key |
| Server receives then fails before commit | Yes | No | Retry if transient error |
| Server commits, response lost | Yes | Yes | Retry with same key or query status |
| Response reaches client, client crashes before ACK | Yes | Yes | Source replays; sink must be idempotent |
| Connection drops mid-stream | Many in-flight records | Some may have committed | Resume from checkpoint/offset and deduplicate |

Clients typically cannot infer remote state from `SocketException` or `TimeoutException` alone. Transport errors show the response did not arrive; they do not prove the server never committed.

### Retrying with the same idempotency key

Every attempt of the same logical operation must use the exact same key. Generating a fresh key per retry makes the remote system treat each attempt as a new operation and create duplicates.

### Backoff and jitter

Retries should have:

- Attempt limits.
- Overall deadline.
- Exponential backoff.
- Jitter so workers do not retry simultaneously.
- Retryable vs. permanent error classification.
- Circuit breakers or rate limits when dependencies overload.

Never retry immediately in a tight loop. Retry storms slow down dependency recovery.

## 5. ACK boundaries and commit order

A central question in dataflows is: when is the source acknowledged?

~~~mermaid
flowchart TD
    A["Receive event"] --> B["Process"]
    B --> C["Commit durable outcome"]
    C --> D["ACK source"]
~~~

### Premature ACK

~~~text
receive event
ACK source
call external sink
process crashes
~~~

Crashing after ACK yet before sink commit prevents the source from redelivering, resulting in data loss.

### ACK after commit

~~~text
receive event
call idempotent sink
confirm durable outcome
ACK source
~~~

Crashing after sink commit yet before ACK allows the source to redeliver. The sink must recognize the same idempotency key and return the prior outcome without creating a second side effect.

### Ambiguous commit outcome

If the client times out after sending a request, never ACK simply because the retry budget ran out. Keep the record unacked, query operation status by key, or retry with the same key. If the target system supports neither idempotency nor status queries, use reconciliation or manual escalation workflows.

### DLQ ACK

When routing failed records to a DLQ, ACK the source only after the DLQ write is durable. If the DLQ is unavailable, keep the record unacked or pause the partition per policy. Never drop records simply because the error path failed.

## 6. Testing external side effects

Side effects are mutations outside pure operator computation:

- Writing to a database.
- Charging or authorizing payments.
- Sending email/SMS/push notifications.
- Publishing messages.
- Writing files/object storage.
- Calling APIs to create tickets, orders, or shipments.

### Idempotency capability classification

| Side effect | Mechanisms to verify |
|---|---|
| Database insert/update | Unique keys, upserts, transactions |
| Payment API | Provider idempotency keys and operation status lookups |
| Message publish | Outbox, producer idempotence, or consumer deduplication |
| Email/SMS | Provider message keys if supported; otherwise duplicate policy/reconciliation |
| Object storage | Deterministic object keys, conditional writes, or version checks |
| External workflow | Operation IDs, status lookups, and compensating actions |

Not every provider supports idempotency. Where absent, design retry caps, status checks via secondary APIs, or reconciliation.

### Tests must never call production

Unit tests use fakes/stubs to test decisions and retries. Integration tests use sandboxes or dedicated test services/containers. Never use production credentials or send real payments/emails in automated test suites.

### Verifying side-effect counts

Do not assert only the final response. Count actual mutations created:

- Payment records.
- Database rows.
- Published messages.
- Email requests.
- Created objects.

Two calls returning the same response do not by themselves prove the side effect occurred only once.

## 7. Transactional outbox and inbox

When a database transaction updates business state and emits an event, the transactional outbox eliminates the gap between database commit and message publish.

~~~mermaid
flowchart TD
    C["Business command"] --> T["DB transaction"]
    T --> B["Update business state"]
    T --> O["Insert outbox row"]
    B --> K["Commit"]
    O --> K
    K --> R["Outbox relay"]
    R --> M["Message broker"]
    M --> I["Consumer inbox"]
    I --> S["Idempotent side effect"]
~~~

Within a single database transaction:

1. Update business state.
2. Insert outbox event with a stable event ID.
3. Commit both together.

An outbox relay reads unpublished rows and sends them to the broker. The relay may re-publish if it crashes after publishing yet before marking sent; consumer inboxes or sink idempotency must handle duplicates.

### Tests to write

- Business update and outbox insert commit atomically.
- Transaction rollback produces zero outbox events.
- Relay crash before publish.
- Relay publishes successfully yet crashes before marking sent.
- Relay resends the same event ID.
- Consumer receives the same event multiple times.
- Inbox unique constraint stops two workers from processing the same event.
- External sink commits yet consumer crashes before ACK.

Outbox/inbox establish durable boundaries, though they do not automatically form a cross-system distributed exactly-once transaction for external systems.

## 8. Layered testing strategy

| Test layer | Goal | Tools/techniques |
|---|---|---|
| Unit | Verify classifiers, idempotency keys, retry policies | Fakes, stubs, deterministic clocks |
| Component | Verify consumer + inbox/outbox + sink adapter | In-memory DB or test database |
| Contract | Verify API/producer/consumer share key and response contracts | Provider sandboxes, schema contracts |
| Integration | Verify brokers, databases, and network boundaries | Containers/test service environments |
| Fault injection | Induce timeouts, resets, crashes, and duplicates | Faulty proxies, mock transports, worker kills |
| End-to-end | Verify recovery from source to durable sink | Production-like test environments |

### Unit tests

You do not need a running broker to test pure retry policies. Inject clocks, random sources, and sleepers to test backoff without real-time waits.

### Integration tests

Test unique constraints, transaction isolation, outbox relays, and real database/broker behavior. In-memory fakes cannot prove production database transaction semantics.

### Fault injection

Place faults at exact points:

- Before sending the request.
- After the remote receives the request.
- After the remote commits.
- Before the client receives the response.
- After sink commit yet before source ACK.
- During reconnects or rebalances.

Each test must pin down the exact fault point so outcomes are repeatable.

## 9. Java 17: fake external gateway with idempotency

The example below simulates a payment gateway. The gateway stores outcomes by idempotency key. Tests can instruct the gateway to drop the first response after committing; retrying with the same key returns the original receipt without creating a second charge.

~~~java
import java.util.concurrent.CompletionException;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;
import java.util.concurrent.TimeoutException;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicInteger;

final class FakePaymentGateway {
    record Charge(long amountCents, String receipt) {}

    private final ConcurrentMap<String, Charge> committed =
        new ConcurrentHashMap<>();
    private final AtomicInteger sideEffectCount = new AtomicInteger();
    private final AtomicBoolean loseNextResponse = new AtomicBoolean();

    void loseNextResponseAfterCommit() {
        loseNextResponse.set(true);
    }

    String charge(String idempotencyKey, long amountCents) {
        Charge charge = committed.computeIfAbsent(idempotencyKey, key -> {
            sideEffectCount.incrementAndGet();
            return new Charge(amountCents, "receipt-" + key);
        });

        if (charge.amountCents() != amountCents) {
            throw new IllegalArgumentException(
                "Idempotency key reused with a different amount"
            );
        }

        if (loseNextResponse.compareAndSet(true, false)) {
            // Remote side effect committed; only the response was lost.
            throw new CompletionException(
                new TimeoutException("Response lost after remote commit")
            );
        }

        return charge.receipt();
    }

    int sideEffectCount() {
        return sideEffectCount.get();
    }
}
~~~

### Testing retry after lost response

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.concurrent.CompletionException;
import org.junit.jupiter.api.Test;

class FakePaymentGatewayTest {
    @Test
    void retryAfterLostResponseDoesNotChargeTwice() {
        FakePaymentGateway gateway = new FakePaymentGateway();
        gateway.loseNextResponseAfterCommit();

        assertThrows(
            CompletionException.class,
            () -> gateway.charge("tenant-1:event-42:payment", 500)
        );

        String receipt = gateway.charge(
            "tenant-1:event-42:payment", 500
        );

        assertEquals("receipt-tenant-1:event-42:payment", receipt);
        assertEquals(1, gateway.sideEffectCount());
    }

    @Test
    void sameKeyWithDifferentPayloadIsRejected() {
        FakePaymentGateway gateway = new FakePaymentGateway();
        gateway.charge("event-42:payment", 500);

        assertThrows(
            IllegalArgumentException.class,
            () -> gateway.charge("event-42:payment", 900)
        );

        assertEquals(1, gateway.sideEffectCount());
    }
}
~~~

The first test verifies the dangerous case: the server committed while the client saw a timeout. The second test ensures the same key cannot represent two different amounts.

This fake only models the idempotency contract inside a single process. Production systems must persist keys and outcomes durably, enforce appropriate retention, and handle concurrency across multiple instances.

## 10. Java 17: testing concurrent duplicates

Two workers can receive the same event simultaneously due to redelivery, rebalancing, or consumer-layer races. The external gateway must deduplicate atomically by key.

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;

class ConcurrentDuplicateTest {
    @Test
    void concurrentDeliveriesCreateOneExternalEffect() throws Exception {
        FakePaymentGateway gateway = new FakePaymentGateway();
        ExecutorService workers = Executors.newFixedThreadPool(2);

        try {
            String key = "tenant-1:event-42:payment";
            CountDownLatch ready = new CountDownLatch(2);
            CountDownLatch start = new CountDownLatch(1);
            java.util.function.Supplier<String> call = () -> {
                ready.countDown();
                try {
                    if (!start.await(2, TimeUnit.SECONDS)) {
                        throw new IllegalStateException("Start signal timed out");
                    }
                } catch (InterruptedException error) {
                    Thread.currentThread().interrupt();
                    throw new CompletionException(error);
                }
                return gateway.charge(key, 500);
            };

            CompletableFuture<String> first = CompletableFuture.supplyAsync(
                call, workers
            );
            CompletableFuture<String> second = CompletableFuture.supplyAsync(
                call, workers
            );

            assertTrue(ready.await(2, TimeUnit.SECONDS));
            start.countDown();
            CompletableFuture.allOf(first, second)
                .get(3, TimeUnit.SECONDS);

            assertEquals(first.join(), second.join());
            assertEquals(1, gateway.sideEffectCount());
        } finally {
            workers.shutdownNow();
        }
    }
}
~~~

`ConcurrentHashMap.computeIfAbsent` ensures the fake creates only one receipt per key within a single JVM. This test does not prove a database cluster or payment provider offers the same guarantee; contract/integration tests against real test environments are needed.

## 11. Java 17: verifying ACK after durable side effect

The example below models a source that ACKs only after the gateway returns a receipt. If the response drops after commit, the first attempt does not ACK, allowing the source to redeliver the event. Retrying with the same key retrieves the prior receipt and then ACKs.

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.concurrent.CompletionException;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;

record Delivery(String eventId, long sourceOffset, long amountCents) {}

interface SourceAcknowledger {
    void ack(long offset);
}

final class DeliveryHandler {
    static String process(
            Delivery delivery,
            FakePaymentGateway gateway,
            SourceAcknowledger source) {

        String receipt = gateway.charge(
            delivery.eventId() + ":payment",
            delivery.amountCents()
        );

        // ACK only after the gateway confirms a durable outcome.
        source.ack(delivery.sourceOffset());
        return receipt;
    }
}

class AckBoundaryTest {
    @Test
    void lostResponseLeavesSourceUnackedAndRetrySettlesIt() {
        FakePaymentGateway gateway = new FakePaymentGateway();
        AtomicInteger ackCount = new AtomicInteger();
        SourceAcknowledger source = offset -> ackCount.incrementAndGet();
        Delivery delivery = new Delivery("event-42", 9001, 500);
        gateway.loseNextResponseAfterCommit();

        assertThrows(
            CompletionException.class,
            () -> DeliveryHandler.process(delivery, gateway, source)
        );
        assertEquals(0, ackCount.get());

        DeliveryHandler.process(delivery, gateway, source);

        assertEquals(1, gateway.sideEffectCount());
        assertEquals(1, ackCount.get());
    }
}
~~~

This test verifies two invariants: the source is not ACKed while the outcome is unconfirmed; retrying the same event creates no second side effect. In real systems, ACKs may commit offsets per partition/batch rather than per callback, yet the boundary must still be explicitly defined.

## 12. Testing connection drops and reconnects

### Fault-point test matrix

| Scenario | Fault injection | Assertion |
|---|---|---|
| Connect refused | Refuse connection before request | Bounded retry; zero side effects |
| Request timeout before remote commit | Remote errors before commit | Retry produces one outcome |
| Response dropped after commit | Remote saves outcome then closes connection | Retry with same key creates no duplicate |
| Mid-stream reset | Drop connection after N records | Resumes from offset/checkpoint, zero lost records |
| Broker reconnect | Restart broker or consumer session | Redeliveries are deduplicated |
| ACK timeout | Drop commit ACK before reaching client | Consumer does not assume settled |
| Slow dependency | Increase response latency | Timeout/backpressure works per policy |
| Dependency unavailable | Return continuous errors | Circuit breaker/retry budget/DLQ work properly |

### Verifying reconnects do not trigger retry storms

When a dependency recovers, many workers may retry together. Check:

- Backoff includes jitter.
- Concurrent requests stay bounded.
- Circuit breakers transition states properly.
- Retries never exceed deadlines.
- Source pause/resume preserves offsets.
- Post-reconnect duplicates keep the same idempotency key.

### Testing checkpoints and replay

For checkpointed streams:

1. Emit a batch of records with explicit sequences.
2. Wait for a checkpoint to complete.
3. Let additional records reach the sink.
4. Stop the worker before the next checkpoint.
5. Restart from the latest checkpoint.
6. Verify replayed records may re-arrive while durable effects do not repeat.
7. Verify uncommitted records are not skipped.

Do not check total counts alone. Compare event ID sets, sink states, and source offsets to catch losses/duplicates.

## 13. Testing outbox relays and consumer inboxes

### Outbox relay

| Crash point | Post-restart state | What to test |
|---|---|---|
| Before DB commit | Business update/outbox roll back together | Zero events published |
| After DB commit, before publish | Outbox row remains pending | Relay publishes after restart |
| After publish, before mark sent | Event may be re-published | Consumer deduplicates by event ID |
| After mark sent | Event already handed off | Not re-published outside policy |

### Consumer inbox

| Crash point | Risk | What to test |
|---|---|---|
| Before inbox insert | Event will be redelivered | Normal first-time processing |
| After inbox claim, before business update | Abandoned claim | Lease/recovery resolves `IN_PROGRESS` |
| Mid-transaction | Partial update | Full transaction rollback |
| After DB commit, before broker ACK | Redelivery | Inbox unique key stops repeat update |
| After ACK | Event settled | Replay creates no repeat business effect |

When the inbox and business state share a database, test real transactions to prove atomicity. If side effects happen in another system, an inbox alone cannot guarantee cross-system atomicity.

## 14. Testing external side effects by category

### Database

- Send the same event twice and check row count.
- Concurrently submit two transactions with the same idempotency key.
- Simulate commit succeeding while the client loses the response.
- Verify unique constraints and upsert semantics.
- Verify transaction rollback when a step fails.

### Payment

- Send the same idempotency key multiple times.
- Reuse the same key with a different payload and confirm rejection.
- Time out after authorization/capture.
- Query operation status after ambiguous outcomes.
- Test refund/void compensation if workflows require business rollback.

### Email/SMS/notification

- Check whether the provider supports request IDs or idempotency keys.
- Distinguish request accepted from message delivered.
- Check whether retrying after a lost response sends two notifications.
- If deduplication is impossible, define duplicate tolerance and reconciliation.

### Message broker

- Publish then drop response.
- Retry with the same event ID.
- Consumer commits business effect then crashes before ACK.
- Verify producer/consumer idempotency and offset commits.

### Object storage

- Write objects repeatedly to the same deterministic key.
- Drop response after upload.
- Check conditional writes/versioning.
- Ensure retries neither leave orphaned objects nor overwrite wrong versions.

## 15. Deterministic tests and fault injection

Reliable tests control fault timing. Avoid `Thread.sleep` hoping a race occurs.

### Using latches/barriers

Use `CountDownLatch`, `CyclicBarrier`, or `CompletableFuture` to:

- Pause a worker right before commit.
- Force two workers to contend on one idempotency key.
- Wait for the fake server to finish committing before dropping the response.
- Control when the source redelivers.

### Using fake clocks

Retry/backoff tests should inject `Clock` or a time abstraction. Tests advance fake time to verify deadlines and retry schedules without waiting real seconds.

### Using fault-injecting adapters

Build configurable adapters to:

- Fail before sending.
- Delay responses.
- Drop responses after commit.
- Return 429/503/timeout.
- Reset connections after N records.
- Return identical outcomes for duplicate keys.

Faults must be explicitly armed per test case so runs remain repeatable.

### Never use flaky tests as evidence

Tests that pass intermittently due to sleep, timing, or shared state do not prove recovery works. Use synchronization primitives, isolated data, and finite test timeouts.

## 16. Metrics and evidence to observe

| Metric/log | Purpose |
|---|---|
| `event_received_total` | Total records received |
| `duplicate_detected_total` | Duplicates detected |
| `idempotency_hit_total` | Responses served from existing idempotency keys |
| `external_effect_created_total` | Side effects actually created |
| `external_request_attempt_total` | Total dependency call attempts |
| `connection_error_total` | Connection errors per dependency |
| `retry_attempt_total` | Retry attempts |
| `retry_exhausted_total` | Records exhausting retry budgets |
| `source_ack_total` | Records/offsets ACKed |
| `unacked_inflight` | Received records not yet settled |
| `dlq_write_failure_total` | DLQ write failures |
| `outbox_pending` | Events awaiting relay |
| `inbox_duplicate_total` | Duplicates blocked by inbox |
| `reconciliation_required_total` | Operations with ambiguous commit status |

Logs should include event ID, masked idempotency key if sensitive, attempt number, source partition/offset, dependency, operation ID, and correlation ID. Never log credentials or sensitive payment details.

### Reconciling three views

When a test finishes, cross-check:

1. Source: which events were ACKed, which remain pending?
2. Pipeline: which events succeeded, retried, duplicated, entered DLQ, or remain in-flight?
3. Sink: how many durable side effects were actually created?

Only when all three views match can you conclude the pipeline neither loses nor duplicates effects.

## 17. Common testing pitfalls

| Pitfall | Why insufficient | Better practice |
|---|---|---|
| Testing only a single happy call | Misses redelivery | Deliver the same event multiple times |
| Using payload equality for dedup | Two valid events can have identical payloads | Use stable event IDs |
| Generating a new idempotency key per retry | Remote sees each retry as a new operation | Keep the same key across all attempts |
| Asserting only HTTP responses | Does not show whether side effects repeated | Count durable effects |
| Assuming timeouts mean uncommitted | Responses can drop after commit | Test ambiguous outcomes |
| ACKing before sink durability | Crash can lose records | ACK after commit/handoff |
| Marking processed before side effect | Crash can lose effects | Transactions/inbox/outbox/idempotency |
| Using in-memory dedup to claim cluster safety | Misses multi-instance atomicity | Test unique constraints or distributed stores |
| Using `sleep` to induce races | Non-deterministic tests | Latches/barriers and controlled fakes |
| Not testing unavailable DLQ | Error records can be lost | Keep unacked or pause per policy |
| Infinite retries in tests | Hangs tests and masks retry storms | Retry budgets and deadlines |
| Calling production APIs in tests | Causes real effects and non-reproducible runs | Fakes, sandboxes, or test containers |

## 18. Practice exercises

### Exercise 1 — Distinguishing duplicates

Two events have identical payloads yet different event IDs. Another event has the same ID yet a different amount on redelivery. Identify which is a duplicate and which is an identity conflict.

### Exercise 2 — Lost response after commit

A payment gateway charged successfully yet the response timed out. Design retries with the same idempotency key and assertions proving only one charge occurred.

### Exercise 3 — Concurrent delivery

Two consumers receive the same event nearly simultaneously. Identify the race in check-then-act and propose a unique constraint or atomic claim.

### Exercise 4 — ACK boundary

Compare two orders: ACK before sink commit vs. ACK after sink commit. Describe each failure window and recovery mechanism.

### Exercise 5 — Connection reset

A stream connection resets after the 100th record. Design a test that restarts from an offset/checkpoint and reconciles event IDs with the sink.

### Exercise 6 — Outbox relay

The relay publishes an event then crashes before marking the outbox row sent. Design a test proving the consumer inbox prevents duplicate business updates.

### Exercise 7 — Provider without idempotency

An email provider offers neither idempotency keys nor status lookups. Propose an appropriate retry policy, duplicate tolerance, and reconciliation plan.

### Exercise 8 — Fault matrix

Design fault injection for: before request, after remote commit, before ACK, DLQ unavailable, and worker crash. List invariants checked at each point.

### Pre-release checklist for dataflows with side effects

- Are event IDs stable across retries, replays, and reconnects?
- By which key and within which scope are duplicates detected?
- Are conflicting payloads for the same key detected?
- Are concurrent claims atomic?
- Do external APIs have idempotency keys or operation lookups?
- Are post-commit timeouts treated as ambiguous outcomes?
- Do retries share the same key with max attempts, deadlines, backoff, and jitter?
- Do source ACKs occur only after durable output or durable DLQ handoffs?
- Do outboxes and inboxes have appropriate transactions/unique constraints?
- Have worker crashes in every failure window been tested?
- Does an unavailable DLQ lose records?
- Are sink side-effect counts reconciled with source ACKs and event identities?
- Are tests deterministic, data-isolated, and free of production calls?
- Do metrics/logs include event ID, attempt, offset, dependency, and operation ID?
- Does reconciliation exist for operations with indeterminable commit status?

Testing duplicates, connection drops, and side effects must center on durable state after every failure window. A timeout does not prove the remote did not commit; an ACK does not prove the sink persisted; a successful response does not prove a side effect occurred only once. With stable event identity, idempotent sinks, ACKs placed after durable outcomes, and fault injection covering critical crash points, a dataflow can recover safely from redeliveries and network faults.
