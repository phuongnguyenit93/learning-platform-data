# Representing Errors as Separate Signals or Typed Data

## Lesson Objectives

In **Dataflow Programming**, data moves between nodes under explicit contracts: value types, input preconditions, output results, and execution rules. However, not all data arriving at a node is valid; a node can also encounter I/O failures, timeouts, or programming bugs. Good design must answer: **when a step cannot produce a normal result, where does the error go and how should downstream interpret it?**

This lesson in the **Data and Contracts** chapter focuses on two common representations:

1. **Error as a separate signal:** the execution channel notifies that a task or stream has failed, usually terminating the current processing path.
2. **Typed error as data:** a node produces an explicit result value, such as `Result<Success, Failure>` or `Either<Error, Value>`; downstream can branch and continue processing other elements.

The two approaches are not mutually exclusive. Systems commonly use **typed data** for business-rejected records and **error signals** for conditions where continuing safely is impossible. Errors can also be routed onto a **dedicated error edge/branch** as a data stream for monitoring or quarantine.

After this lesson, learners will be able to:

- Distinguish **invalid records**, **recoverable technical errors**, and **fatal errors**.
- Describe accurately the `onNext`, `onError`, and `onComplete` semantics of Reactive Streams and exceptional completion of `CompletableFuture`.
- Design `Result`/`Either` contracts or side-output streams for rejected records, preserving identifiers and causes.
- Choose retry points, timeouts, dead-letter sinks, and backpressure policies per branch.
- Preserve correlation between successful and failed data across fan-out/fan-in, parallel, or distributed processing.
- Write Java 17+ code demonstrating both error-reporting approaches while avoiding common pitfalls when converting exceptions into data.

## 1. Why Must Errors Be Part of the Data Contract?

Consider an order processing pipeline:

~~~mermaid
flowchart LR
    S["Source: receive order"] --> P["Parse JSON"]
    P --> V["Validate"]
    V --> E["Enrich: look up info"]
    E --> K["Sink: persist valid orders"]
~~~

In practice:

- A message arrives with `amount` set to `"abc"`, so it cannot be parsed as a number.
- A message is type-valid, yet `amountCents` is negative, violating business rules.
- The customer lookup service returns a temporary HTTP 503.
- The order persistence database runs out of connections.
- A `NullPointerException` occurs in code because a branch failed to handle `null`.

If every case throws the same exception and breaks the entire stream, one bad record can block thousands of good records behind it. Conversely, if every exception is caught, turned into "error data", and execution continues unconditionally, you can hide configuration bugs, logic errors, data loss, or broken consistency.

Therefore, **error semantics** are part of an edge/node contract, just like schemas and data formats.

### Classify Before Choosing a Path

| Situation | Nature | Typically suitable policy |
|---|---|---|
| Missing required field, malformed format, business rule violation | **Rejected data**; pipeline can keep processing other records | Typed `Rejected` result, error branch, or quarantine |
| HTTP 429, bounded timeout, transient disconnect | **Recoverable technical failure** | Bounded retry/backoff; once retries exhaust, route per policy |
| Cross-service schema mismatch, misconfiguration, missing required checkpoint | **System error needing intervention** | Emit error signal, stop/recover pipeline, alert |
| Programming bug, invariant violation, inconsistent state | **Fatal error or bug** | Let failure surface visibly; do not mislabel as "bad record" |
| User cancellation, subscription expiry, normal pipeline end | **Lifecycle control** | Cancel/complete per contract; do not treat as business error by default |

Classification is **contextual**: for instance, "customer not found" might be a rejected record in system A, yet a normal `NotFound` state in system B. Contracts must state rules explicitly rather than guessing from exception names.

## 2. Approach 1: Error as a Separate Signal

An **error signal** is a notification belonging to the **execution protocol**: a processing step could not complete normally. It typically travels on the control plane, separate from business data tokens.

In a Reactive Streams-like pipeline:

~~~mermaid
flowchart LR
    S["Publisher"] --> T["Transform"]
    T -->|"onNext(value)"| K["Subscriber"]
    T -.->|"onError(cause)"| X["Report error & end subscription"]
    T -.->|"onComplete()"| D["Normal completion"]
~~~

### Contract of Reactive Streams

A `Subscriber` can receive:

- `onSubscribe(subscription)`: receives the subscription control handle.
- `onNext(value)`: receives one data element within requested demand.
- `onError(throwable)`: receives an **abnormal terminal signal**.
- `onComplete()`: receives a **normal terminal signal**.

For a given subscription, after receiving `onError` or `onComplete`, the subscriber **must not receive any further `onNext` or another terminal signal** on that subscription. `onError` does not mean "one record failed, keep going normally".

~~~text
Valid:   onNext(A) -> onNext(B) -> onComplete()
Valid:   onNext(A) -> onError(timeout)
Invalid on the same subscription:
          onNext(A) -> onError(timeout) -> onNext(B)
~~~

Error details can drive logging, alerts, restarts/re-subscriptions, or fallback sources. However, **an `onError` signal itself is terminal**; you cannot turn it into an "ignorable notification" by letting the subscriber continue receiving on the already-failed subscription.

### CompletableFuture Represents Errors via Completion State

A `CompletableFuture<T>` can:

- Complete normally with a value of type `T`.
- Complete exceptionally with a failure cause.
- Be cancelled via cancellation mechanics.

Example:

~~~java
CompletableFuture<Long> amount =
    CompletableFuture.supplyAsync(() -> loadAmountCents());

CompletableFuture<Long> doubled =
    amount.thenApply(value -> value * 2);

// If loadAmountCents() throws an exception,
// thenApply does not run and doubled also completes exceptionally.
doubled.join(); // May throw CompletionException.
~~~

`thenApply` runs normally only when the prior stage succeeds. If upstream fails, dependent stages transition to exceptional completion without executing normal transformations. That does not automatically cancel unrelated independent branches.

| `CompletableFuture` API | Effect | Key note |
|---|---|---|
| `thenApply` / `thenCompose` | Continues success path | Skips normal transformation if upstream failed |
| `whenComplete` | Observes result or exception | **Does not recover** the original exception |
| `exceptionally` | Returns fallback value on error | Converts failed future into normal future if handler returns normally |
| `handle` | Transforms both result and error | Can map into an `Outcome<T>` type |
| `allOf` | Waits for multiple futures | If any future fails, aggregate future completes exceptionally; not a transaction |
| `join` | Awaits result | May throw `CompletionException`; unwrap cause when logging |

**Strengths of error signals:** makes pipeline-wide outages clear; integrates directly with async APIs, exception handling, and circuit breakers; avoids generating fake business outputs after failures.

**Limitations:** using terminal errors for per-record data errors can stop the entire stream over a single bad element, denying remaining valid elements a chance to process under the current subscription.

## 3. Approach 2: Error as Typed Data

Instead of "either return `Order` or throw an exception", a node can return **one of the variants declared in its result type**:

~~~text
parseAndValidate : RawOrder -> Outcome<Order>

Outcome<Order> =
    Accepted(order)
  | Rejected(eventId, errorCode, reason)
~~~

Both variants are **valid data values** of the pipeline. A rejected record does not force the entire stream to receive `onError`.

~~~mermaid
flowchart LR
    S["Source: RawOrder"] --> V["Validate: Outcome<Order>"]
    V -->|"Accepted"| P["Transform: process order"]
    V -->|"Rejected"| R["Sink: persist rejected record"]
    P --> K["Sink: persist valid order"]
~~~

Here, the `Rejected` branch can be a **separate error edge**, yet what flows across that edge is still **typed data**, not a terminal Reactive Streams `onError`.

### Choosing a Result Type

Common patterns:

| Pattern | Shape | When useful |
|---|---|---|
| `Result<T, E>` or `Either<E, T>` | Success **or** error | Transformations that can fail in controlled ways |
| `Option<T>` / `Optional<T>` | Present or absent result | Absence is normal; no error cause needed |
| `Validation<T, E>` | Valid or one/list of errors | Returning multiple validation issues on one record |
| Multi-variant `Outcome<T>` | Accepted, Rejected, RetryableFailure… | Routing by error code/recoverability |
| **Side output** | Main stream and rejected stream | Different sinks/retentions/metrics per branch |

Class names are just conventions; what matters is **a contract where cases are distinguishable by type or explicit discriminator**. Never use `null`, `"ERROR"`, or magic negative numbers to encode errors when they can collide with valid data.

### Contract for an Error Record

Example representing an error as JSON data:

~~~json
{
  "schemaVersion": 1,
  "eventId": "order-42",
  "source": "orders-api",
  "stage": "validate",
  "category": "VALIDATION",
  "code": "INVALID_AMOUNT",
  "message": "amountCents must be positive",
  "retryable": false,
  "attempt": 1,
  "occurredAt": "2026-12-06T10:30:00Z",
  "inputRef": "orders/raw/order-42"
}
~~~

Fields worth considering:

- **`eventId` and `inputRef`**: identify source data for reconciliation or reprocessing.
- **`stage` and `code`**: indicate which node and error kind produced the result; stable error codes support automated handling.
- **`category`, `retryable`, `attempt`**: help downstream classify retries, quarantine, or alerts.
- **`schemaVersion`**: allows evolving the error contract cleanly.
- **`occurredAt`, `traceId`, `correlationId`, `partition/offset`** (when available): support tracing and correlating to source records.

This is an **illustrative schema**, not a mandatory specification. Store only what is needed to handle the error; never emit full raw payloads, passwords, access tokens, sensitive PII, or internal stack traces onto error channels by default. Use `inputRef` to retrieve raw data from an access-controlled store when needed.

### When Should Typed Error Data Be Used?

Suppose 100,000 records contain 25 with invalid `amountCents`. If validation returns `Accepted` or `Rejected` per record, downstream can process **99,975 valid records** and send **25 rejected records** to a quarantine store for later correction. A "rejected" outcome is a **normal business output of validation**, not necessarily an incident requiring the scheduler to abort the entire job.

By contrast, if the source's entire schema suddenly drifts outside the contract and rejection rates spike, that may be a **system compatibility incident** warranting alerts and pausing/throttling the source per configured thresholds.

## 4. Java 17+: Typed Results for Per-Record Validation

The example below uses `sealed interface` and `record` from Java 17. Every call to `validate` returns a value of type `Outcome<Order>`. Number-parsing exceptions become `Rejected` because they are **expected data errors**.

~~~java
import java.util.List;

public class TypedErrorDemo {
    record RawOrder(String eventId, String amountCents) {}
    record Order(String eventId, long amountCents) {}

    sealed interface Outcome<T>
        permits Accepted, Rejected, TechnicalFailure {}

    record Accepted<T>(String eventId, T value)
        implements Outcome<T> {}

    record Rejected<T>(String eventId, String code, String reason)
        implements Outcome<T> {}

    record TechnicalFailure<T>(
        String eventId, String code, boolean retryable
    ) implements Outcome<T> {}

    static Outcome<Order> validate(RawOrder raw) {
        if (raw.eventId() == null || raw.eventId().isBlank()) {
            return new Rejected<>(
                raw.eventId(), "MISSING_ID", "eventId is required");
        }

        final long amount;
        try {
            amount = Long.parseLong(raw.amountCents());
        } catch (NumberFormatException ex) {
            return new Rejected<>(
                raw.eventId(), "INVALID_AMOUNT", "amount must be an integer");
        }

        if (amount <= 0) {
            return new Rejected<>(
                raw.eventId(), "INVALID_AMOUNT", "amount must be positive");
        }
        return new Accepted<>(
            raw.eventId(), new Order(raw.eventId(), amount));
    }

    public static void main(String[] args) {
        List<RawOrder> source = List.of(
            new RawOrder("o-01", "12000"),
            new RawOrder("o-02", "abc"),
            new RawOrder("o-03", "-50"),
            new RawOrder("o-04", "8000")
        );

        for (RawOrder raw : source) {
            Outcome<Order> outcome = validate(raw);

            if (outcome instanceof Accepted<?> success) {
                // Success sink: console demo.
                System.out.println("ACCEPTED " + success.value());
            } else if (outcome instanceof Rejected<?> rejected) {
                // Data-error sink: console demo.
                System.out.printf("REJECTED %s %s%n",
                    rejected.eventId(), rejected.code());
            }
        }
    }
}
~~~

Run:

~~~text
javac TypedErrorDemo.java
java TypedErrorDemo
~~~

Expected output:

~~~text
ACCEPTED Order[eventId=o-01, amountCents=12000]
REJECTED o-02 INVALID_AMOUNT
REJECTED o-03 INVALID_AMOUNT
ACCEPTED Order[eventId=o-04, amountCents=8000]
~~~

**Why is this typed error data?** Both validation success and failure are values of `Outcome<Order>`. The graph can count, label, persist, and analyze each case. Callers do not catch exceptions for contractually expected bad inputs.

Do not wrap all of `validate` in `catch (Exception)` or `catch (Throwable)` and return `Rejected` for everything: that turns bugs, OOMs, and system failures into fake "invalid records". The `try/catch` above scopes strictly to string parsing for a known failure mode.

### When One Record Has Multiple Errors

If multiple fields can violate rules, `Rejected` can carry `List<ValidationIssue>` instead of a single `reason`:

~~~java
record ValidationIssue(String field, String code, String message) {}
record RejectedOrder(String eventId, List<ValidationIssue> issues) {}
~~~

For instance, an order missing `customerId` and having negative `amountCents` produces two issues. Explicitly decide whether validation **accumulates all errors** or **stops at the first error**; that choice affects UX, repair round trips, and validation cost.

## 5. CompletableFuture: Converting Exceptional Completion to Typed Results

`CompletableFuture` has two semantic result channels: a **success value** and an **exceptional completion reason**. When an asynchronous step should emit `Outcome<T>` for **classified technical errors**, use `handle`:

~~~java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.TimeoutException;

// Assumes records and validate(...) from TypedErrorDemo.
CompletableFuture<TypedErrorDemo.Outcome<TypedErrorDemo.Order>> result =
    CompletableFuture.supplyAsync(
        () -> new TypedErrorDemo.RawOrder("o-05", "9000"))
    .<TypedErrorDemo.Outcome<TypedErrorDemo.Order>>handle((raw, error) -> {
        if (error != null) {
            Throwable cause = error instanceof CompletionException
                && error.getCause() != null ? error.getCause() : error;
            if (cause instanceof TimeoutException) {
                // Timeout accepted by policy as typed error data.
                return new TypedErrorDemo.TechnicalFailure<>(
                    "o-05", "SOURCE_TIMEOUT", true);
            }
            // Unexpected bugs/errors still fail the future.
            throw new CompletionException(cause);
        }
        return TypedErrorDemo.validate(raw);
    });
~~~

Here `TechnicalFailure` is the variant declared in `TypedErrorDemo`, distinct from `Rejected` for data errors. Only timeouts designated by policy become **typed error data**; other exceptions still complete the future exceptionally. The `supplyAsync` branch currently returns sample data to show API wiring; when replaced with real I/O, timeouts can surface in `handle`. If `handle` itself throws, the resulting future also completes exceptionally.

### Observing Errors vs. Recovering from Errors

~~~java
// Observe error; preserves exceptional completion of the original future.
CompletableFuture<Order> observed =
    loadOrderAsync().whenComplete((value, error) -> {
        if (error != null) logFailure(error);
    });

// Recover with a fallback value (if permitted by policy).
CompletableFuture<Order> fallback =
    loadOrderAsync().exceptionally(error -> cachedOrder());
~~~

Here `loadOrderAsync`, `logFailure`, and `cachedOrder` are illustrative helpers, not built-in JDK APIs. Never use `exceptionally` to silently return an empty order, zero total, or stale cache without signaling downstream that the result is a fallback.

If two parallel branches run and one fails, `CompletableFuture.allOf(a, b)` completes exceptionally, yet **does not roll back side effects** already committed by the other branch. Use transactions, compensating actions, or per-branch outcome contracts whenever business consistency demands it.

## 6. Reactive Streams: `onError` and Per-Element Failures

In Reactive Streams, `onError` is a **terminal signal**. If a `map` throws an exception causing the publisher to emit `onError`, the subscription terminates; subsequent elements do not continue through that stream normally.

~~~text
Source    --onNext(A)--> map --onNext(A')--> Sink
Source    --onNext(B)--> map --onError(e)--> Sink (terminated)
Source    --onNext(C)--> ... (no longer processed on the failed subscription)
~~~

### Unsuitable Approach for Expected Data Errors

~~~java
Flux<Long> amounts = Flux.just("12000", "abc", "8000")
    .map(Long::parseLong);

// "abc" causes NumberFormatException; stream terminates with onError.
~~~

If the goal is to **keep processing valid records after `"abc"`**, have validation return `Outcome`:

~~~java
import reactor.core.publisher.Flux;

Flux<TypedErrorDemo.Outcome<TypedErrorDemo.Order>> outcomes =
    Flux.just(
        new TypedErrorDemo.RawOrder("o-01", "12000"),
        new TypedErrorDemo.RawOrder("o-02", "abc"),
        new TypedErrorDemo.RawOrder("o-03", "8000")
    ).map(TypedErrorDemo::validate);

outcomes.subscribe(
    item -> System.out.println("DATA: " + item),
    error -> System.err.println("FATAL STREAM ERROR: " + error),
    () -> System.out.println("Completed")
);
~~~

This snippet uses **Project Reactor** (`reactor-core` must be on the classpath) and the types from `TypedErrorDemo`. All three elements emit via `onNext(Outcome)`, with `o-02` carrying `Rejected`. At the end, if no technical stream error occurs, the subscriber receives `onComplete`. Outcomes are then routed in the sink or a dedicated branching stage.

### Recovering Inside Each Asynchronous Item

An error occurring while processing **one** item stays contained if caught inside that item's inner publisher:

~~~java
Flux<Outcome<Order>> results = source
    .flatMapSequential(raw ->
        enrichAsync(raw)                // Mono<Order> per RawOrder
            .map(order -> (Outcome<Order>) new Accepted<>(
                raw.eventId(), order))
            .onErrorResume(KnownInvalidDataException.class, error ->
                Mono.just(new Rejected<Order>(
                    raw.eventId(), "INVALID_CUSTOMER", "customer not found"))),
        8 // Limit concurrent inner publishers.
    );
~~~

This is **Reactor-based pseudocode**: `source`, `enrichAsync`, `KnownInvalidDataException`, and `Outcome` types are assumed defined in the application. Choosing `KnownInvalidDataException` must align with business contracts; timeouts, disconnects, or system errors still require separate policies.

**Why place `onErrorResume` inside `flatMapSequential`?** When one inner publisher fails with an expected exception, you replace **only that element's result** with `Rejected`; the outer publisher keeps processing other elements. Placing `onErrorResume` outside the entire pipeline makes a terminal error on the main source switch to a **fallback publisher** and end the original source, rather than "skipping one item and continuing from the dead source".

`flatMapSequential` processes multiple items concurrently while emitting results in source order, which may require buffering when earlier items are slow. If output ordering does not matter, `flatMap` may fit better; if strict sequential execution is needed, consider `concatMap`.

### `onErrorResume`, `onErrorContinue`, and `materialize`

| Reactor tool | Primary effect | Risk if misunderstood |
|---|---|---|
| `doOnError` | Observes/logs error | Does not recover or continue after terminal error |
| `onErrorResume` | Switches to fallback publisher on error | Placed outside, terminates original source and drops remaining items |
| `onErrorReturn` | Emits fallback value then completes | Can mask failures with fake values if metadata is missing |
| `onErrorContinue` | Lets compatible operators skip failing elements | Operator-dependent behavior, hard to reason about, affects upstream; avoid overusing |
| `materialize` | Converts `onNext/onError/onComplete` into `Signal` objects | Terminal error becomes **one final signal-data**, does not revive the source |
| `dematerialize` | Restores `Signal` objects back into stream signals | Restores terminal semantics of error signals |

For example, `materialize()` helps **inspect or persist stream signals as data**:

~~~java
Flux.just("A", "B")
    .concatWith(Mono.error(new IllegalStateException("upstream failed")))
    .materialize()
    .subscribe(signal -> System.out.println(signal.getType()));
~~~

The stream after `materialize` emits `Signal` objects representing `onNext(A)`, `onNext(B)`, then `onError`, and completes normally at the materialized stream level. **Data from upstream does not resume after a terminal failure.** Thus `materialize` differs fundamentally from per-record `Result`: one represents **protocol signals**, while the other represents **per-item processing outcomes**.

## 7. Separate Error Branches: Side Outputs, Quarantine, and Dead-Letter Sinks

A graph can split into multiple paths:

~~~mermaid
flowchart TD
    S["Source<br/>RawOrder + eventId"] --> P["Parse and validate"]
    P -->|"Accepted<Order>"| E["Enrich"]
    P -->|"Rejected<RawOrder>"| Q["Quarantine sink"]
    E -->|"Accepted<EnrichedOrder>"| K["Business sink"]
    E -->|"Known recoverable failure"| R["Bounded retry"]
    R -->|"Success"| K
    R -->|"Retries exhausted"| D["Dead-letter sink"]
    E -.->|"Fatal error / onError"| A["Alert, pause/restart"]
~~~

A **side output** is a secondary data port/branch distinct from the main output. A **dead-letter sink/queue (DLQ)** stores records that cannot be processed under current policy. "Errors on a side output" and "`onError` signals" are not equivalent: a side output continues operating and emits many error records as data.

In systems supporting multi-output ports, a parse step emits `Accepted` on the main port and `Rejected` on the error port. In standard Java/Reactor, you can pass an `Outcome` stream and route by type; if creating two separate subscriptions, check hot/cold characteristics and whether **the source gets invoked twice**. Never casually `filter` and `subscribe` twice to a cold stream assuming the source runs only once.

### Contract of the Error Branch

| Attribute | Must be defined |
|---|---|
| **Owner** | Who reviews/manages rejected records? |
| **Schema** | Which error codes are stable, versioned, and actionable? |
| **Security** | Which payload fields are kept, encrypted, masked, or referenced only? |
| **Durability** | How far must writes succeed before source acknowledgment? |
| **Retention** | How long are error records kept, and who may read or delete them? |
| **Replay** | After fixing data/contracts, with which `eventId` are records replayed? |
| **Ordering** | Must errors and successes reconcile by `eventId`/partition/window? |
| **Load** | If the error sink is slow or down, what does upstream do? |

When a batch must account for every record, build a reconciliation report:

~~~text
received = accepted + rejected + pending + explicitlyDiscarded
~~~

This equation is a **design invariant** for an identified set of events, avoiding double-counting across attempts. Define when the snapshot is taken: if records are still retrying or awaiting sink acknowledgment, you cannot assume all inputs have settled into accepted/rejected.

### Do Not Lose Errors at Fan-In Points

Suppose a node waits for both payment and fraud-check results for the same `orderId`:

~~~text
order-7 -> Payment: Accepted
order-7 -> Risk: Rejected
~~~

If you filter only `Accepted` on each branch and `zip` by position, the `Rejected` result drops an element and **misaligns all subsequent records**. Correct design retains `orderId`/`correlationId` and defines keyed join policies: wait for all outcomes, reject immediately, timeout, or emit a defined pending state.

In streams with late data, add windows/watermarks/TTLs to avoid unbounded state. If "one branch failing fails the whole transaction", specify who closes the transaction and how side effects already executed on other branches are rolled back or compensated.

## 8. Retry Is an Error-Handling Policy, Not an Error Type

**Retry** is a decision to reattempt an operation after a failure judged recoverable, not a default reflex for every failure. Distinguish:

1. **Validation failure:** `amountCents = -10` will still fail after 100 runs; route to `Rejected` instead of retrying.
2. **Transient failure:** HTTP 503 may clear shortly; bounded retry with backoff can make sense.
3. **Ambiguous outcome:** a database write timed out, yet might have committed; retrying risks duplicate records.
4. **Persistent system error:** invalid credentials or incompatible schemas; continuous retries only add load and mask outages.

### Practical Retry Rules

- **Bound attempts and duration:** enforce a retry budget so pipelines do not stall forever.
- **Backoff and jitter:** prevent thousands of workers from retrying in lockstep.
- **Idempotency keys:** use `eventId` and operation identifiers so retries do not duplicate side effects.
- **Classify error codes:** do not retry all HTTP errors, all exceptions, or all `Rejected` outcomes.
- **Record attempt, stage, and last cause:** identify which step fails repeatedly.
- **Limit concurrency:** prevent retry storms from overwhelming sinks.
- **When retries exhaust:** move to typed failure/DLQ or emit a terminal signal per contract; never silently drop events.

In some models, retries can also **alter observed order**: a second record succeeds while the first is retrying. If downstream requires per-key ordering, serialize per key or use protocol versions/sequences to handle out-of-order arrivals.

## 9. Backpressure on Both Success and Error Paths

Suppose a source emits **1,000 records/second**, with **20%** rejected. The error branch receives roughly **200 records/second**, while the quarantine sink can persist only **50 records/second**. Without throttling or buffer limits, the error-branch backlog grows by roughly:

~~~text
(200 - 50) × 60 = 9,000 records after 60 seconds
~~~

A fast success path **does not automatically make the error path safe**. With fan-out, one slow branch can stall the entire pipeline depending on broadcast, partitioning, buffering, and backpressure policies. To avoid data loss, specify durable storage, buffer capacity, and how the source slows down when the error sink lags.

| Situation | Common option | What to weigh |
|---|---|---|
| Quarantine sink briefly slow | Bounded buffer + backpressure | Latency and queued data volume |
| Sudden spike in invalid rate | Alert, throttle source, halt batch at threshold | Do not keep running blindly during widespread schema breakage |
| DLQ needs burst absorption | Bounded durable broker/queue + lag monitoring | Cost, retention, replay, write acks |
| One branch sees many events for same key | Preserve ordering or keyed partitioning | Hot-key bottlenecks |
| Technical failures being retried | Retry budget + concurrency limit | Avoid starving healthy records |

In Reactive Streams, `request(n)` expresses downstream demand to upstream, regulating elements emitted to the subscriber. Yet it is **not enough** to prove that all DB calls, batch buffers, retry queues, and fan-out side sinks are bounded. Inspect the whole graph and every place holding data.

## 10. Delivery Guarantees, Checkpoints, and External Effects

Error handling is not merely classifying exceptions: failures can occur **between sink write and source acknowledgment**.

~~~text
1. Source sends event-42
2. Sink persists event-42 successfully
3. Connection drops before acknowledgment
4. Runtime retries event-42
5. Sink may receive event-42 a second time
~~~

Distinguish these terms:

- **At-most-once:** data can be lost on failure.
- **At-least-once:** retries when unacknowledged; duplicates can occur.
- **Exactly-once effect:** final observed outcome behaves as if each event took effect once; requires coordinating source checkpoints/offsets, state, and sink transactions/idempotency.

Persisting a `Rejected` record is also a **side effect**. If the source redelivers after a timeout, the quarantine sink can receive that same error twice. Design deduplication keys such as `(eventId, stage, code, schemaVersion)` tailored to business and audit needs; multiple attempts for the same `eventId` may need attempt logging for diagnostics without counting as two separate error events.

A stage may write to two sinks concurrently: a primary sink and an audit sink. If one succeeds and the other fails, awaiting both futures reports only **completion status**, not an atomic cross-system transaction. Choose transactions, outbox, sagas/compensation, or a consistency model suited to the domain.

### "Skipping Bad Records" Can Violate the Contract

In a revenue-reporting pipeline, dropping unparseable orders can skew total revenue while the dashboard still shows the job succeeded. If the business accepts *best effort*, report explicitly:

~~~text
processed = 10,000
accepted  = 9,980
rejected  = 20
status    = completed_with_rejections
~~~

If policy requires **all orders to be valid before publishing a report**, the batch must be marked failed/needing approval even though 9,980 orders succeeded; a stream continuing to run and a "business job succeeding" are two separate conclusions.

## 11. Observability and Incident-Handling Contracts

Track at minimum:

| Metric | Example | Meaning |
|---|---|---|
| `input_total` | Total source events received | Denominator for reconciliation |
| `accepted_total` | Valid events processed | Successful throughput |
| `rejected_total{code}` | Validation errors by code | Detects schema drift / data quality |
| `stage_failures_total{stage,category}` | Technical errors by stage | Detects unstable services |
| `retry_total{stage,reason}` | Retry counts | Detects retry storms |
| `dlq_pending` | DLQ backlog | Congestion risk |
| `processing_latency` | Time from receipt to acknowledgment | Latency/timeout impact |
| `oldest_pending_age` | Age of oldest waiting event | Detects stuck events |

For Prometheus-style metrics, **do not use `eventId` or raw exception strings as labels**, as cardinality can explode. Use controlled dimensions such as stage, code, and category; keep `eventId` details in access-controlled structured logs or traces.

**Structured logs** should include `eventId`, `traceId`, `stage`, `code`, `attempt`, and `outcome`; separate operator-facing messages from stack traces containing internal details. Avoid dumping raw payloads into bulk logs, which risks both data leaks and I/O bottlenecks.

### Error Event Contracts Must Be Stable

If a service renames an error code from `INVALID_AMOUNT` to `NEGATIVE_MONEY` without notice, consumers matching the old code can miss cases. Therefore:

- Version schemas and maintain compatibility strategies when adding/removing fields.
- Publish allowed error codes and keep meanings stable.
- Define policies for **unknown error codes**: quarantine, alert, or explicit failure.
- Write contract tests for success, rejected, technical failure, and completion paths.
- Document replay procedures, retry limits, access controls, and retention.

## 12. Common Pitfalls and Fixes

| Error-prone practice | Consequence | Fix |
|---|---|---|
| `catch (Exception) { return null; }` | Loses distinction between absent data and failure | Return `Outcome` or propagate an explicit error signal |
| Throwing exceptions for every rule-violating record | One element kills the entire stream | Return `Rejected` at validation |
| Placing `onErrorResume` outside the whole pipeline to "skip errors" | Original source may be replaced and terminated | Recover within each element's scope |
| Overusing `onErrorContinue` | Depends on individual operators, hard to verify | Use `Outcome` or inner handlers explicitly |
| Converting all exceptions into `Rejected` | Masks bugs and infrastructure outages | Classify failures and keep terminal path for fatal errors |
| Putting raw exception messages into public data | Can leak data, endpoints, or credentials | Use stable error codes and sanitized messages |
| Splitting branches via multiple independent subscriptions | Cold sources may execute multiple times | Share source deliberately and verify multicast semantics |
| Filtering out `Rejected` before positional `zip` | Shifts and mismatches records across branches | Join by correlation key with explicit policy |
| Retrying all errors | Wastes resources, duplicates side effects | Retry by classification, with bounds and idempotency |
| Measuring only success-path throughput | Misses DLQ/quarantine congestion | Monitor both paths, backlogs, and item age |
| Treating sink write return as "committed" | Data loss or duplicates on crash | Define explicit ack/commit boundaries |

## 13. Practice Exercises

### Exercise 1 — Choosing Representations

A source receives 5 events: three valid, one missing `email`, and one hitting HTTP 503 on an external lookup. Design the outcome for each case and state when to retry versus emit a terminal error.

**Hint:** missing email can be `Rejected(MISSING_EMAIL)`; HTTP 503 typically uses bounded retries. Once retries exhaust, route `TechnicalFailure` to a DLQ or fail the batch per contract; never mislabel this error as `INVALID_EMAIL`.

### Exercise 2 — Distinguishing `onError` from Typed Errors

Given source:

~~~text
["10", "abc", "20"]
~~~

Compare the two approaches:

~~~java
Flux.just("10", "abc", "20").map(Integer::parseInt);

Flux.just("10", "abc", "20").map(value -> safeParse(value));
// safeParse returns Accepted<Integer> or Rejected<Integer>.
~~~

**Hint:** the first emits `10` then terminal `onError` on `"abc"`; the second emits three outcome values and completes normally, with `"abc"` as `Rejected`.

### Exercise 3 — Designing an Error Contract

Define an error schema for the `enrichCustomer` step. At minimum include `eventId`, `stage`, `code`, `retryable`, `attempt`, `occurredAt`, and a reference to source data. State which additional fields aid distributed observability and which **must not** enter the side output.

**Hint:** `traceId`/`correlationId`, `partition`/`offset`, `schemaVersion`; avoid emitting access tokens, full PII, or unsanitized stack traces.

### Exercise 4 — Retries and Idempotency

A pipeline writes `event-42` to the database successfully but fails to receive the ACK. The runtime redelivers `event-42` twice. Design an idempotency key and write operation so the database reflects only one business effect. If the DLQ also receives two identical error records, how do you reconcile?

**Hint:** unique key by `eventId` and operation kind, upsert/transaction per contract; track attempts separately and count distinct `eventId`s during event reconciliation.

### Exercise 5 — Backpressure on the Error Branch

A source receives 2,000 events/second with a 10% rejection rate, while the quarantine sink processes 80 events/second. Compute the backlog after 30 seconds if unbounded and rates stay constant; propose two mitigation strategies.

**Hint:** 200 rejected/second; backlog grows by `(200 − 80) × 30 = 3,600` events. Use bounded buffers with backpressure or durable queues with lag monitoring, while addressing the root cause of the high error rate.

### Exercise 6 — Key-Safe Fan-In

A pipeline checks `Payment` and `Risk` concurrently per `orderId`. Payment returns success for `order-1` and `order-2`, while Risk returns rejected for `order-1` and accepted for `order-2`. If rejected items are filtered out before `zip`, what goes wrong? Propose how to join and when to emit `OrderDecision`.

**Hint:** use a keyed join/correlation by `orderId`; emit a decision only after receiving all outcomes or timing out per policy. Never zip remaining elements by position after one branch filters out errors.

### Pre-Deployment Self-Check

1. For each scenario, is the failure **rejected data**, a **retryable incident**, or an **incident requiring pipeline shutdown**?
2. Does the node return a type expressive enough for all states, rather than ambiguous exceptions/nulls?
3. When mapping errors to `Outcome`, are `eventId`, `stage`, `code`, and reconciliation metadata preserved?
4. When using `onError`, does the subscription terminate per contract with a clear retry/restart policy?
5. When splitting side outputs, do all branches maintain correlation, backpressure, and proper ACK conditions?
6. Across multiple external writes, could retries create duplicates or inconsistent state across sinks?
7. Are rejection rates, technical failures, retries, and backlogs measured across every branch?

A reliable dataflow system requires **clear success and failure contracts at every boundary**. Choose error signals when the execution path cannot continue safely; choose typed error data when failures are **expected per-element outcomes**; combine error branches, retries, backpressure, and idempotency so the system keeps operating while preserving full reconcilability.
