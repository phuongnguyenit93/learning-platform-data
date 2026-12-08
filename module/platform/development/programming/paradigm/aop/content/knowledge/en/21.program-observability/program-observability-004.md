# Distinguishing Technical Telemetry from Business Events in AOP Program Observation

## 1. Why Are These Two Types of Information Easily Confused?

Aspect-Oriented Programming (AOP) lets you add cross-cutting behavior such as timing, logging, error statistics, and tracing at selected **join points**. An *around advice* can observe that `placeOrder()` was called, how long it took, and whether it ended with a return value or an exception. However, from those signals alone, advice **cannot conclude** that "an order has been successfully placed" in a business sense.

These two statements have different meanings:

- **"There was a call to `placeOrder()`, which ran in 12 ms and returned normally."** This is technical observation data about a single execution.
- **"Order O-100 was accepted and became a valid order."** This is a business event that must be confirmed by domain rules and state boundaries.

A call may return normally while the data-saving transaction rolls back in a later step; a call may be retried several times yet create only one order; an asynchronous task may have been accepted onto a queue without having executed yet. Consequently, treating automatic AOP logs/metrics as "proof that a business event occurred" leads to miscounting, sending false notifications, or producing untrustworthy business histories.

**Learning objectives:** identify the sources and meanings of observation data, choose where to place advice, keep business-event authority inside the domain, and design measurements that do not alter program outcomes.

## 2. Two Concepts and Their Core Differences

### 2.1. Technical Telemetry

Technical telemetry describes **how the system is operating**. It typically includes:

- **Metrics:** quantitative values aggregatable over time, such as call counts, error rates, latency, queue depth, and memory usage.
- **Logs:** records of situations, operations, or exceptions at a point in time; usually carrying severity and context.
- **Traces/spans:** chains or segments of activity used to follow a request's path across calls, tasks, and components.

AOP is well suited for collecting this information because it can consistently intercept a group of join points without inserting the same timing code into every method. Technical telemetry typically answers: "What is slow?", "Where did the error happen?", "How many calls were made?".

### 2.2. Business / Domain Events

A business event is **something that happened and has meaning for the domain**, typically named in the past tense: `OrderPlaced`, `PaymentAuthorized`, `InventoryReserved`. It describes a change or business fact that other systems may need to process.

A reliable event must clearly define:

1. **Triggering condition:** which domain rule allows declaring that the event occurred?
2. **Effective milestone:** was the change accepted in memory, committed in a transaction, or confirmed by an external system?
3. **Identity:** which event, belonging to which entity; can it be distinguished from a replay?
4. **Data:** the minimum fields needed for consumers to understand the event.
5. **Owner of meaning:** which business component decides when it occurs?

For example, `OrderPlaced` may require `eventId`, `orderId`, `occurredAt`, `schemaVersion`, and the accepted order state/amount. These fields are **not** synonymous with method names, invocation counts, or a span's duration.

| Criterion | Technical Observation | Business Event |
| --- | --- | --- |
| Primary question | How did the system execute? | What happened in the domain? |
| Example | `order.place.duration=12ms`; span `OrderService.place` | `OrderPlaced(orderId=O-100)` |
| Source of truth | Join point, runtime, logger, collector | Domain rules and confirmed state boundaries |
| Frequency | Can be recorded on every call, retry, or error | Follows business truth; usually needs deduplication |
| Labels/data | Low-variance labels for aggregation; trace ID for correlation | Event/entity IDs, business-meaningful payload |
| Durability | Depends on telemetry storage, sampling policy, and retention | Follows operational/audit/business integration requirements |
| Impact of losing a record | Reduced diagnostic or statistical visibility | Can corrupt integration workflows or business history |
| Error handling | Telemetry recording failures normally should not alter business results | Failures to create/store/emit events must follow a designed consistency contract |

A **log worded in business terms** is still just a log without an event contract, durability guarantees, and duplicate handling. A **metric counting "successful order placements"** is not an order count if it merely counts normal method returns without verifying confirmed state.

## 3. Scenarios That Easily Produce Wrong Numbers

Consider an order-placement request flow:

```text
Order placement request
  -> advice records one technical invocation
  -> validate data and rules
  -> mutate business state
  -> commit changes
  -> emit event per reliability policy
  -> asynchronous processing in other components
```

Observable scenarios:

| Scenario | Technical Telemetry Potentially Recorded | Appropriate Business Event |
| --- | --- | --- |
| Invalid data, function throws exception | 1 invocation, 1 failure, processing duration | No `OrderPlaced` |
| A valid order is confirmed | 1 invocation, 1 success | 1 `OrderPlaced` per contract |
| Client times out and retries the same operation | 2 invocations; possibly 1 timeout and 1 success | Potentially only 1 `OrderPlaced` if idempotency holds |
| Call returns but transaction rolls back afterward | Advice may observe "return success" | Must not confirm `OrderPlaced` if contract requires commit |
| Method only submits work to a queue | 1 successful submission | Cannot infer the business task has completed |
| Event durably stored but broker publish is retried | Multiple technical sends or deliveries | Still one logical event; consumers must deduplicate |

Thus:

```text
method_invocation_count  != business_event_count
method_returned_normally != transaction_committed
task_submitted           != task_completed
event_delivery_count     != unique_business_event_count
```

The `!=` signs indicate quantities that are **not automatically equal**, without denying that they may occasionally share the same value in a specific case.

## 4. What Is AOP Responsible For?

### 4.1. AOP Observes Invocations, Not Confirmed Domain Events

In AOP, a **join point** is a point where interception can occur; a **pointcut** selects locations and **advice** performs measurements. **Around advice** can capture timing with `System.nanoTime()` around `proceed()`, while after-returning and after-throwing observe the two exit modes of the call itself. Actual reach depends on the interception/weaving mechanism.

**Those signals confirm what happened during an execution; they do not by themselves confirm commits or business event occurrence.** Even if advice observes a normal return, authority to define `OrderPlaced` remains with domain logic and trusted state boundaries.

### 4.2. Boundary of Responsibilities

**Assign to technical observation aspects:**

- Counting calls and errors by operation category.
- Measuring latency of clearly declared join points or asynchronous stages.
- Attaching traces/spans and correlating calls.
- Writing diagnostic logs stripped of sensitive data.
- Tracking event publish attempts, send latency, and connection errors.

**Assign to business logic and event persistence/publishing mechanisms:**

- Determining when `OrderPlaced` truly takes effect.
- Verifying domain invariants, transactions, and idempotency.
- Generating event identifiers, versions, and payloads.
- Ensuring state changes and event storage are handled consistently.
- Defining retries, deduplication, ordering, and error-handling policies.

AOP can help **observe the event publishing process**, or attach technical metadata to an envelope per an approved contract, yet it should not synthesize an `OrderPlaced` event merely because a method named `placeOrder` returned. Renaming methods, splitting calls, retrying, or changing transaction boundaries will break such implicit rules.

### 4.3. Pseudocode: Technical Measurement Advice

```text
around(joinPoint):
    t0 = monotonicClock.now()
    success = false
    try:
        value = proceedExactlyOnce(joinPoint)
        success = true
        return value
    finally:
        elapsed = monotonicClock.now() - t0
        try:
            technicalMetrics.record(
                operation = stableOperationName,
                outcome = success ? SUCCESS : ERROR,
                duration = elapsed
            )
        catch telemetryError:
            reportTelemetryProblemWithoutChangingBusinessResult()
```

This is **AOP pseudocode**, not standalone Java syntax. A monotonic clock is suitable for measuring durations; wall-clock time is useful for stamping `occurredAt` on events, yet does not replace a monotonic clock for measuring latency.

A good aspect calls `proceed()` once when the contract requires no retries, preserving return values and exceptions. If metric collection is best-effort, errors from the metric sink must not fail the business operation or mask the original exception.

## 5. Complete Java 17 Example: Two Independent Sources of Truth

The example below uses a **decorator** to simulate around advice at a method execution boundary. `OrderService` is where business events are decided and emitted; `TimingAspect` only collects technical metrics. This pattern runs in plain Java and can be translated into advice/weaving in an independent AOP setup.

Create the file **AopObservationDemo.java**:

```java
import java.util.ArrayList;
import java.util.List;

public class AopObservationDemo {
    record OrderPlaced(String orderId, long amountVnd) {}

    interface EventSink {
        void publish(OrderPlaced event);
    }

    static final class InMemoryEventSink implements EventSink {
        final List<OrderPlaced> events = new ArrayList<>();

        @Override
        public void publish(OrderPlaced event) {
            events.add(event);
        }
    }

    interface OrderUseCase {
        void place(String orderId, long amountVnd);
    }

    static final class OrderService implements OrderUseCase {
        private final EventSink eventSink;

        OrderService(EventSink eventSink) {
            this.eventSink = eventSink;
        }

        @Override
        public void place(String orderId, long amountVnd) {
            if (orderId == null || orderId.isBlank() || amountVnd <= 0) {
                throw new IllegalArgumentException("invalid order");
            }
            // In-memory example: after acceptance, the domain emits the event.
            eventSink.publish(new OrderPlaced(orderId, amountVnd));
        }
    }

    record Observation(String operation, String outcome, long durationNanos) {}

    static final class TechnicalMetrics {
        final List<Observation> observations = new ArrayList<>();

        void record(String operation, String outcome, long durationNanos) {
            observations.add(new Observation(operation, outcome, durationNanos));
        }
    }

    // Decorator illustrating around advice at the method execution boundary.
    static final class TimingAspect implements OrderUseCase {
        private final OrderUseCase target;
        private final TechnicalMetrics metrics;

        TimingAspect(OrderUseCase target, TechnicalMetrics metrics) {
            this.target = target;
            this.metrics = metrics;
        }

        @Override
        public void place(String orderId, long amountVnd) {
            long started = System.nanoTime();
            boolean success = false;
            try {
                target.place(orderId, amountVnd); // equivalent to proceed()
                success = true;
            } finally {
                long elapsed = System.nanoTime() - started;
                try {
                    metrics.record("order.place", success ? "SUCCESS" : "ERROR", elapsed);
                } catch (RuntimeException ignored) {
                    // Telemetry must not alter the business outcome.
                }
            }
        }
    }

    public static void main(String[] args) {
        InMemoryEventSink events = new InMemoryEventSink();
        TechnicalMetrics metrics = new TechnicalMetrics();
        OrderUseCase service = new TimingAspect(new OrderService(events), metrics);

        service.place("O-100", 250_000);
        try {
            service.place("O-101", -1);
        } catch (IllegalArgumentException ex) {
            System.out.println("rejected: " + ex.getMessage());
        }

        System.out.println("technical.count=" + metrics.observations.size());
        System.out.println("technical.outcomes=" + metrics.observations.stream()
                .map(Observation::outcome).toList());
        System.out.println("business.count=" + events.events.size());
        System.out.println("business.event=" + events.events.get(0));
    }
}
```

Run with JDK 17 or higher:

```bash
javac --release 17 AopObservationDemo.java
java AopObservationDemo
```

**Exact stdout:**

```text
rejected: invalid order
technical.count=2
technical.outcomes=[SUCCESS, ERROR]
business.count=1
business.event=OrderPlaced[orderId=O-100, amountVnd=250000]
```

Explanation:

1. The first call has valid input. `OrderService` produces one `OrderPlaced`; `TimingAspect` records one `SUCCESS` observation.
2. The second call has invalid input. Advice still records one `ERROR` call, whereas `OrderService` emits no `OrderPlaced`.
3. Thus **2 technical call metrics** correspond to **1 business event**. There is no contradiction: the two sources describe two different kinds of truth.
4. `durationNanos` is measured with `System.nanoTime()`, yet the program intentionally does not print a fixed timing number because actual latency varies across runs.

**Intentional limitations of the example:** data and the event sink live in memory, with no transactions, broker, multithreading, or durability guarantees; `ArrayList` only fits a single-threaded illustration. When a real application uses concurrency, the collector must be thread-safe and avoid becoming a bottleneck. The code does not demonstrate atomicity between database writes and event publishing; that problem is addressed in the next section.

## 6. Transactions, Outbox, and the "Occurred" Boundary

When an event declares "order placed", the system must identify which milestone makes that statement true. For database-transaction-backed operations, mere successful method execution **does not necessarily** mean a successful commit.

### 6.1. Failure Arising from Creating Events Inside Advice

A possible failure scenario:

```text
around advice: enter placeOrder()
  -> domain updates state
  -> placeOrder() returns normally
  -> after-returning advice publishes OrderPlaced on its own
  -> transaction commit fails / rolls back
Result: consumer already saw "OrderPlaced", yet the DB has no committed order.
```

The crux is that **when advice observes a return is not necessarily the commit boundary**. Where the transaction sits and which layer advice wraps determine the true ordering. Relying purely on method name or `return normally` to emit events can therefore be wrong.

### 6.2. Transactional Outbox Pattern (Conceptual)

When events must reflect committed state and be emitted reliably:

1. Domain logic verifies the conditions for emitting `OrderPlaced`.
2. Within the **same database transaction**, persist the order state and an outbox record containing event ID, type, payload, aggregate ID, and dispatch status.
3. Commit the transaction. On rollback, both the business mutation and the outbox record are discarded together.
4. A relay reads committed outbox records and sends them to destinations.
5. If sending fails, the relay retries; consumers use **event ID/idempotency** to avoid processing the same logical event multiple times.

```text
BEGIN TRANSACTION
    update order state
    insert outbox(OrderPlaced, eventId, orderId, payload)
COMMIT
          |
          v
    outbox relay --retry--> event broker/consumer
                                  |
                                  v
                       deduplicate by eventId
```

Outbox prevents "DB write succeeded but publish failed and lost the event", yet **does not automatically provide exactly-once delivery**. The relay can send duplicates if it crashes after sending and before marking as sent; consumers still need idempotency. Where transactions do not support a shared outbox, choose an appropriate consistency mechanism and state its guarantee limits explicitly.

Advice can measure `outbox.insert.duration`, `event.publish.attempts`, or `event.delivery.failure`; policy deciding which events are stored and when they take effect remains with the domain and data architecture.

### 6.3. Retries and Measuring Layers Separately

One logical `OrderPlaced` may correspond to multiple HTTP calls, multiple message processing attempts, and multiple publish tries. Distinguish these quantities:

- `request.attempt.count`: how many technical requests/attempts crossed the boundary.
- `order.placed.event.count`: how many logical events were created or durably stored, identified by unique ID.
- `event.delivery.attempt.count`: how many delivery attempts were made for events.
- `event.consumer.processed.count`: how many executions actually succeeded after deduplication rules.

These names illustrate metric naming conventions, not a standard API. Specify clearly whether you are counting **attempts**, **unique events**, or **post-deduplication executions**. If a metric collector receives duplicates, metrics themselves can skew; official financial/business reports should rely on controlled durable state sources.

## 7. Are Logs and Audit Logs Business Events?

Do not decide based on the storage tool's name. **Data definitions and contracts** are what matter:

- **Diagnostic log:** "`placeOrder completed in 12ms`", used for operations, may be sampled or deleted upon expiration.
- **Audit record:** "user X requested change Y at time T", intended to prove access/actions and satisfy audit policy; does not necessarily prove the change took effect.
- **Domain event:** "`OrderPlaced` took effect for order O-100", having clear business structure and semantics, consumed by other workflows.

An audit record durably stored and defined as an event in a specific architecture can be processed as a kind of event; however **you cannot infer every log/audit record is a domain event**. For example, "user clicked Pay" differs from "payment was successfully recorded".

Even if an aspect log contains `orderId`, that is insufficient to make the log business proof. Before using a log line to trigger business processing, there must be contracts for semantics, durability, ordering, deduplication, access control, and error handling.

## 8. Observing Async Boundaries Without Creating Fake Events

When a call returns `CompletionStage`, `Future`, or merely submits a `Runnable` to an executor, advice around the creation method knows only **creation/submission cost**. The task may wait in a queue, run, fail, or be cancelled after the call returns.

```text
t0: advice enters enqueue()
t1: enqueue() returns handle      -> submission latency = t1 - t0
t2: worker begins execution       -> queue wait = t2 - t1 (only when markers align)
t3: worker finishes processing
t4: observer sees completion      -> observed completion = t4 - t0
```

To measure completion, attach an observer to the handle or instrument the task body directly. `CompletionStage.whenComplete(...)` provides non-blocking observation, yet when the callback runs **may be later than when the task actually finished**; the callback does not imply the transaction committed or the business event was emitted. Never call `Future.get()` or `join()` directly inside advice if preserving asynchronicity is required.

An example flow:

```text
Task submitted (technical)
   -> Task started (technical)
   -> Domain validates order (business rule)
   -> Transaction commits (business state)
   -> OrderPlaced persisted in outbox (business event)
   -> Observer sees completion (technical)
```

If the task fails after being submitted, telemetry still shows `submission.success`, yet there is no valid `OrderPlaced`. If a task executes multiple business commands, a single technical `completion` cannot substitute for the events corresponding to each state change.

In distributed tracing, **trace IDs** and **correlation IDs** help locate related records. Event IDs identify logical events and support deduplication; one trace can contain many events, and one event can be processed across multiple traces. Do not use trace ID as event ID by default.

## 9. Designing Data to Avoid Semantic Confusion

### 9.1. Operational Metrics

Choose names reflecting the exact measurement scope, such as:

```text
use_case.invocation.total{operation="order.place",outcome="success"}
use_case.invocation.total{operation="order.place",outcome="error"}
use_case.duration.seconds{operation="order.place"}
event.publish.attempt.total{event_type="OrderPlaced",outcome="error"}
```

These are **illustrative names and labels**, not claiming mandatory syntax for any specific metrics library. `operation`, `outcome`, and `event_type` are bounded-value labels suitable for aggregation. Do not place `orderId`, `customerId`, event IDs, or full exception messages into metric labels because they have high cardinality, inflate time-series counts, consume memory, and degrade operability.

Conversely, an event itself may require `orderId` and `eventId` in its payload per the business contract. Do not apply metric cardinality restrictions to business identities inside event records.

### 9.2. Business Event Envelope

Example structured representation:

```json
{
  "eventId": "evt-100",
  "eventType": "OrderPlaced",
  "schemaVersion": 1,
  "aggregateId": "O-100",
  "occurredAt": "2026-10-20T02:15:00Z",
  "payload": {
    "amountVnd": 250000
  },
  "correlationId": "req-900"
}
```

These values are **illustrative data**, not an actual occurred event. `occurredAt` is normally the effective timestamp defined by the event-emitting system; `publishedAt`, if present, is the dispatch timestamp and may be later. `correlationId` aids tracing and does not replace `eventId` for deduplication. The contract must specify schema versioning and how consumers handle changes.

### 9.3. Preventing Data Leaks

Because aspects observe many call sites, they are especially prone to over-collecting. Do not automatically log all parameters, tokens, passwords, payment details, or full event payloads. Pick required fields, mask sensitive data, and apply retention policies. A business event must also restrict payload data to what consumers require.

## 10. Common Design Mistakes and Fixes

| Mistake | Consequence | Redesign |
| --- | --- | --- |
| Emitting `OrderPlaced` from after-returning of a method named `placeOrder` | May emit event on transaction rollback or when method only enqueues work | Domain determines conditions; persist event consistently with state |
| Counting invocations as new orders | Retries and errors inflate business figures | Separate invocation metrics from unique events/state |
| Treating successful event publish as consumer processed | Misses consumer errors or processing latency | Track publish, delivery, and processing separately |
| Adding `orderId` to metric labels | Cardinality spikes, metrics hard to aggregate | Use low-variance labels; keep IDs in logs/traces/events per policy |
| Recording business events only as text logs | Lacks schema, durability, replay, and clear idempotency | Use event contracts, IDs, storage, and appropriate delivery |
| Logging/metric advice throwing an error that fails the use case | Observation becomes a failure cause | Ensure best-effort recorders or handle errors under an explicit contract |
| Calling `join()` when instrumenting async | Blocks threads, distorts real latency | Observe callbacks or dedicated execution milestones |
| Business operation intercepted across multiple layers by pointcuts | Counts multiple invocations for one operation | Pick instrumentation boundaries; standardize operation names |
| Assuming no trace means no event | Traces may be sampled or dropped | Source events from durable state / event stores |

## 11. Testing Both Kinds of Information Properly

A test suite capable of catching blurred boundaries should include:

1. **Happy path:** confirm a valid business operation produces the exact event per contract; metrics record invocation and duration.
2. **Invalid input:** advice still records error and duration; no `OrderPlaced` is created.
3. **Rollback after method return:** if the event requires commit, no confirmed event exists; a technical "method returned" record may still exist.
4. **Retry with same idempotency key:** attempt count increases while unique logical event count does not.
5. **Duplicate delivery to broker or consumer:** event ID stays unchanged on retries; consumer does not execute side effects multiple times.
6. **Task submitted successfully but execution fails:** submission metric remains accurate, completion metric reflects failure, domain event exists only if its business condition was met.
7. **Collector failure:** failed telemetry does not mask exceptions or change business state, provided telemetry policy is best-effort.
8. **Performance check:** advice adds minimal overhead, causes no infinite recursion via logger/collector, and toggling observation does not change domain outcomes.

In the Java example above, we can immediately verify invariants: `technical.count == 2`, `business.count == 1`, and an `ERROR` call emits no event. In applications with databases and brokers, write transaction/outbox integration tests rather than relying solely on method-call mocks.

## 12. Determining "Is This Telemetry or a Business Event?"

When planning to collect a piece of data via AOP, ask:

- **If implementation changes without changing business outcomes, could this data change?** If yes, it is very likely telemetry: method call counts, stack traces, latency, retry counts.
- **If the telemetry collector loses data, does the business fact still exist?** A committed `OrderPlaced` must not depend on whether a span was sampled.
- **Who has the authority to declare the event happened?** It must be domain rules and defined effective milestones, not a pointcut name.
- **What will consumers use it for?** Performance dashboards use metrics/traces; a shipping workflow needs reliable events and deduplication.
- **Can multiple invocations map to a single business fact?** If retries/idempotency exist, separate invocation counts from event counts.

**Practical rule:** let AOP measure **software behavior at technical boundaries**, while the domain decides **which events are truly meaningful and effective**. Both layers may share correlation IDs for diagnostics, while keeping timestamps, identities, durability guarantees, and meanings distinct.