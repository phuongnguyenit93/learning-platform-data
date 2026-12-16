# Choosing Between Stopping the Whole Graph, Isolating a Branch, or Routing Failed Records

> **Key idea:** When a step in a dataflow fails, the handling scope must match the impact scope. Stop the whole graph when overall result correctness can no longer be guaranteed; isolate a branch when that branch is independent and can pause without corrupting the main flow; route a single record to an error stream or dead-letter queue when the failure belongs solely to that record and can be handled separately. Choosing the wrong scope can lose data, produce inconsistent results, or let a minor error halt the entire system.

This lesson belongs to the **Failures and Recovery** chapter of the **DATAFLOW_PROGRAMMING** module. It connects error-handling strategies with data-dependency graphs, pipelines, scheduling, stream merging, backpressure, distributed execution, and implementations using Java `CompletableFuture` or Reactive Streams. The focus is on classifying failures, defining failure boundaries, designing retries and error channels, preserving replayability, and choosing defensible policies.

## 1. One failure, three handling scopes

Suppose a pipeline receives orders, validates data, calculates prices, updates inventory, and fans out data to three branches:

- Main branch persists confirmed orders.
- Analytics branch updates dashboards.
- Notification branch sends customer emails.

~~~mermaid
flowchart LR
    S["Order source"] --> V["Validate"]
    V --> P["Calculate price"]
    P --> I["Update inventory"]
    I --> O["Confirmed order"]
    O --> D["Database sink"]
    O --> A["Analytics branch"]
    O --> N["Notification branch"]
~~~

Failures can occur in different places with different scopes:

1. **Graph-wide failure:** inventory state cannot be determined or the primary database is unreachable, making order confirmation unreliable.
2. **Branch failure:** the dashboard service is temporarily down, while recording orders and updating inventory can still proceed accurately.
3. **Record failure:** a single order carries an unsupported currency code or misses a required field, while all other orders remain valid.

Three situations call for three distinct policies. Never apply a single blanket error-handling mechanism without evaluating semantics.

### Learning objectives

After this lesson, you will be able to:

1. Distinguish data errors, dependency errors, resource errors, and invariant violations.
2. Determine when to fail fast and stop the entire graph.
3. Isolate optional branches while preserving the reliability of the main flow.
4. Route failed records to an error stream or dead-letter queue (DLQ).
5. Combine bounded retries, timeouts, circuit breakers, bulkheads, and backpressure.
6. Design error envelopes, replay workflows, and observability for controlled recovery.

## 2. Classify failures before picking a strategy

Exception names alone are not enough to determine handling scope. Classify failures by root cause and impact.

| Failure type | Examples | Typical scope | Initial handling direction |
| --- | --- | --- | --- |
| **Data/validation error** | Missing field, invalid format, out-of-range value | Single record | Reject or route to error stream |
| **Business rejection** | Insufficient inventory, credit limit exceeded | Single command/record | Return business rejection outcome |
| **Transient dependency error** | HTTP 503, brief timeout, database failover | Single request or branch | Bounded retry, circuit breaker |
| **Persistent dependency failure** | Primary database unreachable for an extended period | Multiple operators/graph | Pause, fail, or route to durable buffer per contract |
| **Resource exhaustion** | Out of memory, full disk, queue unable to grow | Process, node, or graph | Backpressure, admission control, conditional restart |
| **Invariant/state corruption** | Invalid state version, inconsistent checkpoint | May affect many records | Stop affected scope, investigate, and recover |
| **Programming/configuration bug** | Unexpected null, mismatched schema deployment | Often repeats across many records | Fail fast or quarantine deployment; never retry infinitely |

### 2.1. Data errors vs. business rejections

Two cases are frequently confused:

- `quantity` equal to string `"abc"` that cannot be parsed is a data error.
- `quantity` equal to `10` when inventory only has `3` left is a valid business rejection decision.

A business rejection is typically a valid domain rule outcome, not an infrastructure fault. Do not route every rejected order into a DLQ as if the system had crashed while processing it.

### 2.2. Transient vs. permanent

- **Transient:** may succeed if retried after a delay, such as a network timeout or temporary service overload.
- **Permanent:** retrying the same input under the same conditions will not change the outcome, such as an invalid schema or unsupported value.

An initially transient failure can become permanent once the retry budget is exhausted. Record both the original cause and attempt count so operators can tell data errors apart from exhausted dependency failures.

## 3. When should you stop the whole graph?

Stopping the whole graph is appropriate when continuing could produce incorrect results, break consistency, or corrupt shared state.

Common scenarios:

- The data source is untrustworthy or a safe offset cannot be determined.
- The primary state store loses write capability and no durable buffer was designed in advance.
- Checkpoints/state are corrupted or invariants cannot be restored.
- A mandatory step fails and every downstream output depends on it.
- A newly deployed schema/configuration version is incompatible with incoming data.
- Continuing risks persisting wrong business outcomes.

~~~mermaid
flowchart TD
    E["Critical operator error"] --> C{"Can correctness be preserved?"}
    C -->|Yes| R["Retry / recover operator"]
    C -->|No| S["Stop graph"]
    S --> P["Restore checkpoint or fix cause"]
    P --> V["Validate state and offsets"]
    V --> G["Restart graph"]
~~~

Stopping the graph protects correctness. However, stopping does not automatically roll back side effects already committed to external systems. If a payment API accepted a charge before the graph stopped, recovery must rely on idempotency keys or sink transactions.

### 3.1. Fail-fast and restart

A fail-fast sequence:

1. Mark the job/graph as failed.
2. Stop accepting new input as supported by the source.
3. Stop or cancel related tasks.
4. Record root cause, task, partition, offset, and latest checkpoint.
5. Fix the root cause or roll back the deployment.
6. Restore state and source positions.
7. Replay the required slice of data.
8. Verify outputs and ensure side effects do not duplicate outside policy.

Some runtimes can restart the entire job from a checkpoint; others support restarting individual tasks or regions. Restart scope must match the consistency boundary guaranteed by the runtime.

### 3.2. Controlled stop vs. process crash

Whenever possible, stop intake, drain already accepted work, commit checkpoints, and close sinks per contract. If a severe error makes those steps unsafe, prioritize preserving durable state and recovering from a valid checkpoint.

Never assume cancelling a future or subscription automatically undoes in-flight I/O operations.

## 4. When should you isolate a branch?

Branch isolation fits when a branch can fail independently and its output is not a precondition for the main branch to produce valid results.

For example, the order has been persisted successfully, while the analytics branch is down:

~~~mermaid
flowchart TD
    O["Confirmed order"] --> M["Main transaction"]
    O --> A["Analytics branch"]
    O --> N["Notification branch"]
    A -->|Failure| Q["Analytics retry queue"]
    Q --> A
    M --> D["Order database"]
    N --> E["Email provider"]
~~~

The system can continue processing orders if analytics only serves dashboards and has a durable queue for delayed delivery. Conversely, if the failing branch is a mandatory fraud check required before confirming payment, it must not be treated as optional.

### 4.1. Conditions for safe isolation

Before isolating a branch, answer:

- Is the branch truly business-independent?
- Can the branch replay from an event log or outbox?
- Is there durable storage for queued work?
- Are queue bounds and full-queue policies defined?
- Can downstream tolerate delayed data?
- Can backlog depth and recovery time be observed?
- Under what conditions must a branch failure escalate to a graph-wide failure?

Without a durable buffer, branch isolation turns transient errors into silent data loss. If a branch is required to uphold an invariant, letting the main flow proceed can produce invalid results.

### 4.2. Resource isolation and failure boundaries

Logical isolation does not guarantee resource isolation. If the analytics branch shares thread pools, connection pools, or queues with the main branch, it can still exhaust resources for the entire graph.

Consider isolating:

- Dedicated executor/worker pools.
- Dedicated bounded queues.
- Separate timeouts and concurrency limits.
- Circuit breakers for branch dependencies.
- Dedicated durable outboxes/streams.
- Backlog thresholds and admission control policies.

This applies the bulkhead pattern: one congested branch cannot starve other branches of resources.

## 5. When should you route a failed record?

Routing a record to an error stream is appropriate when the error can be identified and isolated at the record level while other records remain processable.

Examples:

- Unparseable JSON.
- Missing `orderId`.
- Unsupported enum value.
- A record violating a defined domain constraint.
- A record whose dependency retries are exhausted and requires manual inspection or later replay.

~~~mermaid
flowchart TD
    I["Incoming record"] --> V["Validate / process"]
    V --> D{"Success?"}
    D -->|Yes| O["Normal output"]
    D -->|No| C{"Retryable?"}
    C -->|Yes| R["Bounded retry"]
    R --> X{"Retry succeeded?"}
    X -->|Yes| O
    X -->|No| DLQ["Error stream / DLQ"]
    C -->|No| DLQ
    DLQ --> H["Inspect, repair, replay"]
~~~

Do not route every error into a DLQ immediately. If a database suffers a brief outage, dumping millions of valid records into a DLQ destroys automatic recovery and creates a huge operational backlog. Transient errors should undergo bounded retries, pausing, or buffering according to the contract.

### 5.1. Error stream and dead-letter queue

- **Error stream:** a dedicated data stream for records that cannot continue down the main path. It can serve validation errors, rejected records, or exception-handling flows.
- **Dead-letter queue (DLQ):** durable storage for messages that failed after configured retry/handling policies. A DLQ typically supports investigation and replay.

Exact naming depends on the framework. What matters is clearly defining which records go there, why, retention duration, and ownership.

## 6. Decision matrix: graph, branch, or record?

| Question | Stop whole graph | Isolate branch | Route failed record |
| --- | --- | --- | --- |
| What is affected? | Shared invariant or dependency | An independent branch | A single specific input |
| Can processing continue accurately? | Usually no | Yes, if branch is optional and data is retained | Yes, for other valid records |
| Where is data preserved? | Checkpoint/source offset | Branch durable queue/outbox | Error stream/DLQ |
| Where does retry happen? | Restart/recover graph or region | Branch retry | Record retry |
| Example | Primary state store corrupted | Analytics sink temporarily failing | Schema-invalid JSON |
| Risk of wrong choice | Wrong results or corrupted state | Lost branch output or resource exhaustion | Overloaded DLQ or masked system failure |

A practical rule of thumb:

1. If an error can violate shared invariants or corrupt shared results, stop the necessary graph scope.
2. If an error lives inside an optional branch with a durable recovery path, isolate the branch.
3. If an error belongs to a single identifiable record without corrupting other records' state, route it to an error stream after an appropriate retry policy.

## 7. Bounded retry and backoff

Retries help recover from transient failures, yet unbounded retries can pin tasks forever, bloat queues, and amplify incidents.

A retry policy typically defines:

- Maximum attempts.
- Initial delay.
- Exponential backoff.
- Jitter so multiple workers do not retry simultaneously.
- Per-attempt and total elapsed timeouts.
- Allowlist of retryable exceptions.
- Exhaustion behavior.

Exponential backoff example:

\[
d_n = \min(d_{\max}, d_0 \times 2^n)
\]

Where \(d_0\) is initial delay, \(d_{\max}\) is the ceiling, and \(n\) is the number of retries performed. Jitter introduces bounded randomness to avoid retry storms.

Never retry validation errors that cannot heal over time. Never retry non-idempotent side effects without an idempotency key or state-lookup mechanism.

### 7.1. Retry at the right level

- Retry a record when a single record hits a transient failure and can be processed independently.
- Retry a branch when a branch-specific dependency is disrupted.
- Restart a task/region/graph when runtime state or multiple operators must recover in sync.

Retrying the same request across multiple layers multiplies call volume. For instance, 3 retries at the client, 3 at the service, and 3 in the database driver can generate up to 27 attempts in a failure cascade. Designate one layer as retry owner or coordinate a shared total budget.

## 8. Timeout, circuit breaker, and bulkhead

These three techniques solve distinct problems:

- **Timeout:** caps how long to wait for an operation.
- **Circuit breaker:** temporarily stops calling a persistently failing dependency, giving it time to recover.
- **Bulkhead:** limits resources allocated to a branch or dependency so failures cannot spread.

~~~mermaid
flowchart LR
    R["Request"] --> B["Bulkhead limit"]
    B --> C{"Circuit open?"}
    C -->|No| T["Call with timeout"]
    C -->|Yes| F["Fallback / queue / fail"]
    T --> S["Dependency"]
    S -->|Success| O["Result"]
    S -->|Repeated failures| C
~~~

A circuit breaker typically has three states:

- **Closed:** requests pass through; failures are tracked.
- **Open:** blocks new requests for a cooldown period.
- **Half-open:** lets a few probe requests through to check whether the dependency has recovered.

Fallbacks are safe only when business semantics accept substitute results. Never return fake data for payment or inventory steps just to keep the graph running.

## 9. Designing an error envelope for failed records

A record routed to an error stream needs enough context for investigation and replay:

~~~json
{
  "eventId": "evt-1042",
  "source": "orders-topic",
  "partition": 7,
  "offset": 98124,
  "recordKey": "order-42",
  "failedStage": "validate-order",
  "errorType": "SchemaValidationError",
  "errorMessage": "currency is required",
  "attempt": 1,
  "firstFailedAt": "2026-12-06T10:05:00Z",
  "lastFailedAt": "2026-12-06T10:05:00Z",
  "payloadRef": "object://error-payload/evt-1042",
  "pipelineVersion": "orders-v3"
}
~~~

Useful fields:

- Event ID and source position to identify the original record.
- Failing stage/operator and pipeline version.
- Error type, message, and controlled stack/reference.
- Attempt count, first/last failure timestamps.
- Raw payload or reference to safely stored payload.
- Correlation ID/trace ID.
- Processing status, handler/worker, and replay timestamp.

Never log only the error message while discarding payload and source offset. Doing so makes data repair and replay difficult or impossible.

### 9.1. Protecting data inside the DLQ

Payloads may contain sensitive information. Enforce least-privilege access, encryption, appropriate retention, and log redaction. Error streams must not become unbounded data dumps or widen access beyond error-handling needs.

## 10. Poison records and failure loops

A poison record is one that consistently fails a step the same way. If source offsets are committed only after successful processing, a single poison record can trap a consumer reading the same record forever without advancing.

Symptoms:

- The same event ID fails repeatedly.
- Retry count climbs while outcome stays identical.
- Partition lag rises while throughput drops near zero.
- Consumers crash/restart continuously at the exact same offset.

Handling steps:

1. Determine whether the error is permanent or transient.
2. If permanent, route the record to an error stream/DLQ per contract.
3. If data repair is needed, produce a corrected event with an audit trail.
4. Commit/advance the source position according to semantics guaranteeing the record was durably handed off for error handling.
5. Replay once logic or data is fixed.

Never skip an offset just to keep the pipeline moving without proof the record was durably persisted. Avoid both extremes: losing records and getting stuck infinitely on one record.

## 11. Preventing data loss during error routing

When routing a record to a DLQ, coordinate the DLQ write and source offset acknowledgment. If the consumer commits the offset before the DLQ write succeeds, the record can be lost. If the DLQ write succeeds before the offset commits, the record may be redelivered and duplicated.

Common solutions:

- Transactions spanning consume position and DLQ publish when supported by the broker/runtime.
- Idempotency keys based on event ID.
- Outbox or durable staging stores.
- DLQ consumer upsert/deduplication by event ID.
- Checkpointed, audited replay.

A practical target is **at-least-once delivery combined with idempotent handling**. End-to-end exactly-once requires specific coordination across source, state store, runtime, and sink; it cannot be inferred merely from having a DLQ.

## 12. Isolating a branch without losing data

An optional branch may slow down or fail while the main flow keeps running. To avoid losing branch outputs, use an independent durable path:

~~~mermaid
flowchart TD
    E["Committed domain event"] --> M["Main processing"]
    E --> O["Outbox / durable log"]
    O --> R["Branch relay"]
    R --> A["Optional analytics"]
    R --> N["Optional notification"]
    A -->|Failure| Q["Analytics retry backlog"]
    N -->|Failure| D["Notification retry backlog"]
    Q --> A
    D --> N
~~~

Main processing commits the domain event and outbox record. A relay redelivers events to each branch. Each branch maintains its own retry, concurrency limit, and backlog. Branch consumers must be idempotent because relays can redeliver.

Define when a branch is considered too far behind:

- Backlog exceeds capacity threshold.
- Latency exceeds SLA.
- Retry age exceeds business expiration window.
- Outbox storage approaches capacity.

When thresholds are crossed, the system can throttle intake, shed specific traffic classes, shift the branch into degraded mode, or stop the graph if the branch is effectively mandatory.

## 13. Java: separating optional branch errors from main flow errors

This Java 17 example uses `CompletableFuture` to model two branches. `mainFlow` is mandatory; `analyticsFlow` is optional, mapping errors into an absent result.

~~~java
import java.util.Optional;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionStage;

record Order(String id) {}
record MainResult(String orderId, boolean committed) {}
record AnalyticsResult(String orderId) {}
record CombinedResult(
    MainResult main,
    Optional<AnalyticsResult> analytics
) {}

class OrderPipeline {
    CompletionStage<MainResult> mainFlow(Order order) {
        // Persist the business transaction.
        return CompletableFuture.completedFuture(
            new MainResult(order.id(), true)
        );
    }

    CompletionStage<AnalyticsResult> analyticsFlow(Order order) {
        // Call an optional analytics dependency.
        return CompletableFuture.completedFuture(
            new AnalyticsResult(order.id())
        );
    }

    CompletionStage<CombinedResult> process(Order order) {
        CompletableFuture<MainResult> main =
            mainFlow(order).toCompletableFuture();

        CompletableFuture<Optional<AnalyticsResult>> analytics =
            analyticsFlow(order)
                .handle((value, error) -> {
                    if (error != null) {
                        recordAnalyticsFailure(order, error);
                        return Optional.<AnalyticsResult>empty();
                    }
                    return Optional.of(value);
                })
                .toCompletableFuture();

        return main.thenCombine(
            analytics,
            CombinedResult::new
        );
    }

    void recordAnalyticsFailure(Order order, Throwable error) {
        // Persist a branch failure event or update an outbox record.
    }
}
~~~

In this example, a failure in `mainFlow` still fails the combined result, whereas an `analyticsFlow` failure becomes `Optional.empty()`. Branch failure recording must be durable if analytics outputs must eventually be redelivered.

This example illustrates orchestration semantics, not a complete outbox implementation. In production, do not merely log inside `recordAnalyticsFailure` and drop the event; persist a durable retry record or outbox entry.

## 14. Reactor: bounded retry and routing failed records

The example below demonstrates per-record processing. Transient errors undergo bounded retries; validation errors or exhausted dependency errors are routed to an error publisher.

~~~java
import java.time.Duration;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;
import reactor.util.retry.Retry;

Flux<Result> results = source.flatMap(record ->
    process(record)
        .retryWhen(
            Retry.backoff(3, Duration.ofMillis(200))
                .filter(this::isTransient)
                .onRetryExhaustedThrow(
                    (spec, signal) -> signal.failure()
                )
        )
        .onErrorResume(
            ValidationException.class,
            error -> deadLetter.publish(
                ErrorEnvelope.from(record, error)
            ).then(Mono.<Result>empty())
        )
        .onErrorResume(
            TransientDependencyException.class,
            error -> deadLetter.publish(
                ErrorEnvelope.from(record, error)
            ).then(Mono.<Result>empty())
        ),
    32
);
~~~

In this example:

- `flatMap` permits up to 32 records in flight concurrently through this operator.
- `Retry.backoff` bounds retry attempts and grows wait delays.
- `isTransient` filters only retryable errors.
- Once permanent or exhausted, the record is written to the DLQ.
- `deadLetter.publish` must complete durable persistence before the stream considers the record handled.

If writing to the DLQ fails, that error must propagate upstream so the runtime never silently drops the record. Also consider output ordering: `flatMap` can emit results in completion order; if ordering is required, choose the appropriate operator and accept the concurrency/buffering trade-off.

Avoid using `onErrorContinue` as a general-purpose DLQ mechanism. It can suppress errors across a wider scope than intended and make it hard to track which records were actually processed.

## 15. Testing failure policies

Scenarios to test:

| Scenario | Expected outcome |
| --- | --- |
| Schema-invalid record | Record routed to error stream; valid records continue |
| Brief dependency outage then recovery | Retry succeeds within budget |
| Prolonged dependency outage | Circuit opens or branch backlog grows within bounds |
| Optional branch failure | Main branch stays accurate; branch failure persisted durably |
| Mandatory branch failure | Graph/region stops per consistency contract |
| DLQ write failure | Source position is not committed to lose records |
| Process crash after DLQ write | Redelivery creates no duplicates beyond policy |
| Poison record | Does not stall partition infinitely |
| Branch queue full | Backpressure/admission control triggers per contract |
| Checkpoint restart | State, offsets, and retry state stay consistent |
| Corrected record replay | Accurate outcome with no duplicate side effects |

Test failures at the start, middle, and end of the pipeline; simultaneous failures across branches; timeouts after the dependency received a request; and failures during commit/ack.

## 16. Observability and alerting

Track metrics by graph, operator, branch, and record class:

- Graph/job state: running, restarting, failed, degraded.
- Failure count by exception class and operator.
- Retry attempts, retry age, and retry exhaustion.
- Circuit breaker state and short-circuited request count.
- Branch backlog, oldest event age, and publish latency.
- DLQ ingest rate, size, age, and replay success rate.
- Source lag, committed offset, and redelivery count.
- Queue depth, backpressure time, and dropped/rejected count.
- Checkpoint duration, restore duration, and restart count.

Alerts should distinguish:
- Rising data errors: potential producer/schema change.
- Rising retries: dependency or network degradation.
- Growing branch backlog: optional branch falling behind.
- Rapid DLQ growth: permanent bug or misconfigured retry policy.
- Repeated graph restarts: wide-scope fault or unsuccessful recovery.

## 17. Strategy selection and recovery workflow

1. **Classify failure:** data, business, transient dependency, resource, invariant, or bug.
2. **Identify scope:** record, operator, branch, process, region, or whole graph.
3. **Evaluate correctness:** would continuing corrupt state/output or skip a mandatory dependency?
4. **Select action:** reject record, retry, isolate branch, pause, or stop graph.
5. **Protect data:** checkpoints, durable queues, outboxes, DLQs, and source offsets.
6. **Bound resources:** timeouts, retry budgets, queue capacities, concurrency, and circuit breakers.
7. **Ensure idempotency:** event IDs, command IDs, deduplication, and transactions.
8. **Recover:** fix root cause, replay required data, and verify side effects.
9. **Observe:** monitor backlog, error rate, recovery time, and final state.
10. **Retrospect:** update schemas, capacity, retry policies, or graph boundaries as needed.

Every branch should carry an explicit failure contract: which errors retry, which degrade the branch, when backlog becomes unsafe, and what conditions escalate a branch error to graph scope.

## 18. Practice exercise: orders, analytics, and notifications

A pipeline ingests 5,000 orders/second. After validation and pricing, the graph splits into three branches:

- Persist order and update inventory: mandatory.
- Update analytics dashboard: optional, tolerates up to 5 minutes delay.
- Send confirmation email: optional, must retry once provider recovers.

Incidents:

1. One record has a currency not on the supported list.
2. The inventory database times out and it is unclear whether the transaction committed.
3. Analytics returns HTTP 503 for 3 minutes.
4. The email provider fails continuously for 20 minutes.
5. DLQ storage is temporarily unwritable.

Answer:

1. Which incident should be handled at the record level?
2. When must the graph—or at least the order-confirmation flow—stop?
3. How can analytics be isolated with a durable outbox and separate backlog?
4. What retry/circuit breaker and idempotency key design does the email provider need?
5. Why is a database timeout insufficient to conclude a transaction failed?
6. If the DLQ is unwritable, should the source offset be committed?
7. Which metrics indicate the analytics branch is approaching its 5-minute SLA?

<details>
<summary>Solution hints</summary>

- An unsupported currency is a per-record data/domain error; reject per business rules or route to an error stream per contract.
- The inventory database is a mandatory dependency. If commit outcome is unknown, look up by transaction/idempotency key or recover from durable state before reconfirming; do not retry blindly. If state consistency cannot be guaranteed, halt the confirmation flow or graph to the necessary scope.
- Analytics is optional if dashboards allow delay. Write domain events and outbox rows in the same transaction, use a dedicated relay and bounded queue, track oldest event age, and replay when the service recovers.
- Email uses bounded retries, a circuit breaker, and a stable command ID; the provider or consumer must deduplicate so retries do not send unintended duplicates.
- If the DLQ cannot be written, never acknowledge the record as processed. Hold the source position or use durable staging to prevent data loss.
- Monitor backlog size, oldest event age, publish latency, retry rate, and projected drain time against the 5-minute SLA.

</details>

### Self-check questions

1. **When do you stop the whole graph?** When continuing risks violating invariants or mandatory dependency results.
2. **When do you isolate a branch?** When the branch is independent, has a durable recovery path, and the main flow remains valid.
3. **When do you route a record to a DLQ?** When the failure is isolatable per record and aligns with retry/validation policy.
4. **Is a business rejection a system failure?** No; it can be a valid domain outcome.
5. **Why must retries be bounded?** To prevent retry storms, growing backlogs, and indefinite resource pinning.
6. **What if publishing to the DLQ fails?** Propagate the error or retain the record in the source/durable staging; never silently commit the offset.
7. **Does branch isolation guarantee zero impact on the graph?** No; a branch sharing pools or queues can still starve other branches.

## 19. Key terms

| Term | Meaning |
| --- | --- |
| **Fail-fast** | Stopping early when an error makes continuing unsafe |
| **Failure scope** | Impact boundary: record, operator, branch, or graph |
| **Branch isolation** | Containing failures within an independent branch |
| **Error stream** | Separate stream for records that cannot advance on the main path |
| **Dead-letter queue (DLQ)** | Durable store for failed messages awaiting inspection and reprocessing |
| **Poison record** | A record that deterministically fails a consumer or operator |
| **Retry budget** | Cap on retry count or total retry duration |
| **Exponential backoff** | Increasing wait intervals between retry attempts |
| **Circuit breaker** | Temporarily halting calls to a persistently failing dependency |
| **Bulkhead** | Partitioning resource limits across branches |
| **Durable outbox** | Persisting event/command emission intent inside the same transaction |
| **Idempotency key** | Stable identifier used to recognize retried requests |
| **Replay** | Re-emitting stored data for processing or recovery |
| **Backpressure** | Throttling upstream rate to match downstream capacity |

## 20. Conclusion

Stopping the whole graph, isolating a branch, and routing failed records are three policies operating at three distinct scopes. Stopping the graph protects invariants and consistency when an error affects shared results. Isolating a branch keeps the main flow alive when an optional branch has a durable recovery path. Error streams and DLQs separate faulty records for inspection, repair, and replay without blocking valid traffic.

To keep these policies safe, classify failures accurately, enforce bounded retries, timeouts, idempotency, durable queues, checkpoints, and consistent source offsets. Monitor backlogs, retries, DLQs, and recovery times to confirm the system is genuinely recovering rather than simply shifting failures elsewhere.
