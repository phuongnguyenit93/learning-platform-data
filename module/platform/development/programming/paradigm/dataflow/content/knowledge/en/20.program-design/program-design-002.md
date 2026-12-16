# Defining Observable Outcomes and Invariants to Preserve

When designing a dataflow program, we often start by drawing sources, operators, queues, dependencies, and sinks. However, a graph that runs is not necessarily correct. Two graphs can use the same data and the same transformations yet produce different results when records arrive out of order, tasks retry, consumers slow down, or workers recover from failures.

To make a design verifiable, two things must be defined before choosing operators or a runtime:

- **Observable behavior:** what can callers, downstream consumers, operators, or external systems observe and rely upon?
- **Invariant:** what property must always hold across all valid states, including during concurrency, retries, timeouts, or recovery?

For example, in a payment processing pipeline, the desired outcome might be that each confirmed payment is recorded only once by `paymentId`; the total amount in the ledger must equal the sum of committed transactions; a rejected payment must not increase revenue; and when a consumer slows down, the pipeline must not accumulate queues without bound.

This lesson belongs to the **Program Design** chapter of the `DATAFLOW_PROGRAMMING` module. We will build behavioral contracts before implementing the graph: defining inputs/outputs, state transitions, safety/liveness, ordering, delivery semantics, backpressure, failure/recovery, and how to test using invariants.

## Learning Objectives

After this lesson, you will be able to:

1. Describe observable behavior at source, operator, API, and sink boundaries.
2. Write preconditions, postconditions, and invariants for a dataflow pipeline.
3. Distinguish safety properties from liveness properties.
4. Clearly define ordering, duplicate, retry, timeout, cancellation, and error semantics.
5. Define invariants across multiple partitions/workers rather than checking only individual operators.
6. Design backpressure and resource limits as part of the contract.
7. Verify consistency between state, source offsets, and external side effects after recovery.
8. Translate requirements into assertions, property-based tests, model-based tests, and operational metrics.

## 1. Starting from Observable Outcomes

A program often has many internal details that do not need to appear in its contract. For instance, the runtime might fuse `filter → map`, run on one or multiple threads, or use queues or callbacks, while the consumer only needs to know how valid records are transformed and when results can be considered complete.

Describe the system across observable boundaries:

| Boundary | What to Define | Example |
| --- | --- | --- |
| **Input/source** | Valid records, timestamps, keys, schemas, and emitters | Payment with `paymentId`, `amount`, `currency`, `eventTime`. |
| **Operator** | Transformation rules and updated state | Only `AUTHORIZED` payments proceed to capture. |
| **Graph output** | Which records are emitted, dropped, or routed | Rejected payments emit a rejection event. |
| **External sink** | Which effects are committed and visible | Ledger writes one entry per `paymentId`. |
| **Control plane** | Completion, failure, cancellation, and checkpoints | Job reports complete when all partitions have drained. |
| **Operations** | Metrics, logs, traces, and overload state | Queue depth, retry count, processing lag. |

### Observable Behavior Is Not Implementation

A good contract describes what consumers are entitled to rely on, without locking the system into unnecessary internal structures.

Examples:

- Contract: every payment with the same `paymentId` is processed idempotently.
- Implementation options: keyed state, database unique constraint, transactional upsert, or deduplication store.
- Contract: outputs for a given account preserve sequence order.
- Implementation options: partitioning by account, sequence checks, or a reorder buffer.

If the contract only requires the final result, do not accidentally promise that outputs are always emitted in global input order. If consumers need ordering, explicitly state the ordering scope: per key, per partition, or across the whole graph.

### Classifying Outputs

A pipeline often has several different types of outputs:

| Output | Meaning | Example |
| --- | --- | --- |
| **Business result** | Accepted business outcome | `PaymentCaptured`. |
| **Rejected/filtered** | Input fails conditions | `PaymentRejected` or side output. |
| **Progress/intermediate** | Provisional result, not yet final | Early window aggregate, progress event. |
| **Control signal** | Lifecycle control | Watermark, barrier, completion, cancellation. |
| **Operational signal** | For observability | Retry metric, lag, error log. |

Do not mix provisional progress snapshots with final business results if consumers cannot distinguish them. Each type needs a schema or metadata explicitly indicating its status and semantics.

## 2. Writing Contracts with Preconditions, Postconditions, and Invariants

An operator can be described using three groups of conditions:

- **Precondition:** conditions that input/state must satisfy before the operator runs.
- **Postcondition:** what must be true after the operator completes successfully.
- **Invariant:** what must remain true before and after every valid transition.

Example payment capture operator:

```text
Precondition:
  paymentId is present
  amount > 0
  currency is supported
  current status == AUTHORIZED

Postcondition on success:
  status == CAPTURED
  exactly one ledger effect exists for paymentId
  captured amount == authorized amount

Invariant:
  CAPTURED payment is never captured again
  ledger amount equals sum of committed captures
  rejected payment does not change captured total
```

Preconditions help define input validation; postconditions describe the outcome of a single execution; invariants protect the entire lifecycle even if transitions are invoked multiple times.

### Write Verifiable Invariants

Avoid vague statements like "data must be accurate" or "the pipeline must be stable." Convert them into assertable statements:

- `count(ledger entries by paymentId) <= 1`.
- `capturedAmount <= authorizedAmount`.
- `queueDepth <= configuredCapacity`.
- `nextOffset` is always greater than or equal to the next uncommitted offset.
- Each final output references a single completed input version/checkpoint.

An invariant can be checked in unit tests, integration tests, database constraints, or metrics. Choose the check closest to where the invariant could be violated.

## 3. Safety and Liveness

Two classes of properties help describe a program that behaves correctly both under normal operation and during failures.

### Safety: Bad Things Never Happen

A safety property states that the system must never enter a violating state. Examples:

- Never record a captured payment twice.
- Never emit output for a record that failed validation.
- Never break sequence order within the same account if the contract requires ordering.
- Never let a queue exceed its configured capacity.
- Never commit a sink transaction for an incomplete checkpoint.

A safety violation can be proven by a finite execution trace: you only need to find one sequence of transitions leading to an invalid state.

### Liveness: Good Things Eventually Happen

Liveness states that valid progress must eventually occur, for example:

- A valid record is eventually processed or moved to an explicit error state.
- A checkpoint eventually completes or aborts within a defined timeout.
- A consumer resumes receiving data once downstream has capacity.
- A batch job eventually emits completion after input closes and all tasks drain.

Liveness always requires environmental assumptions: workers receive scheduler time, the network eventually recovers, dependencies do not fail permanently, and retry policies still have budget. Without stating assumptions, the claim "every record is eventually processed" cannot be guaranteed.

### Example Table

| Requirement | Type | Verification Method |
| --- | --- | --- |
| A payment is not captured twice | Safety | Unique constraint/idempotency test. |
| Valid records are eventually processed when dependency recovers | Liveness | Integration test with retries and fault recovery. |
| Queue never exceeds 1,000 records | Safety | Stress test and assertions on queue capacity. |
| Job terminates after input closes and queues drain | Liveness | Completion test with a finite source. |
| Checkpoint does not restore from a partial snapshot | Safety | Failure injection during upload. |

### Timeout Is a Meaningful Outcome

If a request cannot complete within the deadline, the pipeline should emit/record a `TIMED_OUT` or `DEADLINE_EXCEEDED` status. Do not turn a timeout into an empty success, because the consumer will not be able to distinguish "no result" from "no result yet due to failure."

## 4. Local Invariants vs. Graph-Wide Invariants

An operator may be correct in isolation while the overall graph is still wrong due to ordering, concurrency, or the boundary between state and side effects.

### Local Invariants

Local invariants depend only on the state of a single operator or partition:

- Counters are non-negative.
- Every post-validation record has a valid schema.
- Window state only accepts events belonging to that window by event time.
- An operator's queue does not exceed capacity.

### Cross-Operator Invariants

Graph-wide invariants relate multiple nodes or multiple systems:

- Every committed debit must have a corresponding credit in a double-entry ledger.
- Source offsets and operator state must describe the same checkpoint cut.
- Every record emitted from a join must have matching sides according to join semantics.
- Sinks only commit outputs corresponding to a completed checkpoint.

- Total final output equals total valid input after applying filter/transform rules.

```mermaid
flowchart LR
    S["Source + offset"] --> V["Validate"]
    V --> T["Transform / keyed state"]
    T --> A["Aggregate"]
    A --> K["Transactional sink"]
    I1["Invariant: valid input only"] -.-> V
    I2["Invariant: state and offset align"] -.-> T
    I3["Invariant: aggregate conservation"] -.-> A
    I4["Invariant: commit follows checkpoint"] -.-> K
```

Graph-wide invariants typically require integration or end-to-end tests. Unit testing each operator individually cannot prove that offsets, state, and sink transactions stay synchronized when a worker crashes.

### Conservation Invariants

For pipelines that only filter and transform quantities, you can define conservation relationships:

```text
input_count
  = accepted_count
  + rejected_count
  + pending_count
```

Once the job has drained, `pending_count = 0`. If retries/duplicates exist, counts must be defined by event identity or logical record, not by the number of times callbacks were invoked.

For monetary totals:

```text
accepted_amount
  = committed_amount
  + rejected_amount
  + pending_amount
```

This equation holds only if all branches use the same currency unit, rounding rule, and commit status. Do not add amounts of different currencies directly without converting via a defined rate/version.

## 5. State Models and Valid Transitions

Invariants become easier to verify when a state machine is explicitly defined. Instead of leaving status as an arbitrary string, list valid states and allowed transitions.

Example payment lifecycle:

```mermaid
stateDiagram-v2
    [*] --> RECEIVED
    RECEIVED --> VALIDATED: schema and business rules pass
    RECEIVED --> REJECTED: invalid input
    VALIDATED --> AUTHORIZED: authorization succeeds
    VALIDATED --> REJECTED: authorization denied
    AUTHORIZED --> CAPTURED: capture committed
    AUTHORIZED --> EXPIRED: authorization expires
    CAPTURED --> [*]
    REJECTED --> [*]
    EXPIRED --> [*]
```

Transitions such as `REJECTED → CAPTURED` or `CAPTURED → AUTHORIZED` are invalid in this model. If the business allows refunds, chargebacks, or authorization retries, add dedicated states/transitions rather than reusing old states with ambiguous meanings.

### State Transition Contract

A transition can be described as:

```text
transition(currentState, command) ->
    Accepted(nextState, events)
  | Rejected(reason)
  | RetryableFailure(reason)
  | PermanentFailure(reason)
```

- `Accepted`: the command is valid and produces a new state along with domain events.
- `Rejected`: the command violates a business rule; state does not change.
- `RetryableFailure`: a dependency temporarily failed; retry per policy.
- `PermanentFailure`: an error that cannot be resolved by automatic retry.

Do not return the same `false` for all cases because the caller needs to decide whether to retry, notify the user, or send the record to a dead-letter queue.

### Immutable State and Versioning

Immutable state tokens make transitions easy to replay and compare:

```java
record AccountState(String accountId, long version, long balance) {}
record Deposit(String transactionId, long amount) {}
```

On update, check the current version and create a new state with `version + 1`. Versions help detect stale updates, optimistic concurrency conflicts, and duplicate commands. If two workers both read version 7 and write version 8, only one update should commit; the other must retry or merge according to defined rules.

## 6. Ordering, Concurrency, and Determinism

A dataflow graph can process many records concurrently. Consequently, the order in which operators receive inputs is not necessarily the order in which sinks emit outputs. Before choosing a concurrency model, define the ordering contract.

### Ordering Scopes

| Scope | Guarantee | Example |
| --- | --- | --- |
| **Global order** | All outputs follow a single deterministic order | A single sequential log. |
| **Per-partition order** | Order preserved within each partition | Offsets of each source partition. |
| **Per-key order** | Order preserved for the same key; different keys can run in parallel | Commands for the same `accountId`. |
| **Unordered** | No ordering guarantee; consumers use key/version if needed | Independent enrichments across customers. |

Global ordering typically requires coordination or a serialization bottleneck, reducing parallelism. If the business only needs per-account ordering, partitioning by `accountId` allows accounts to process in parallel while preserving order within each account.

### Race Conditions and Lost Updates

Suppose two events update the balance concurrently:

```text
Initial balance = 100
Worker A reads 100, adds 20 -> 120
Worker B reads 100, subtracts 10 -> 90
A writes 120
B writes 90
```

The final result `90` lost the `+20` update. The invariant that balance reflects both transactions is not protected merely by each operator running properly on its own. You need per-key serialization, atomic updates, transactions, or optimistic version checks.

### Determinism

A deterministic computation produces the same logical output given the same input, state, and configuration. Determinism aids replay, debugging, and testing. Common sources of nondeterminism include:

- Reading the system clock inside an operator instead of using event timestamps as input.
- Using unseeded/unrecorded random values.
- Relying on iteration order of unordered collections.
- Merging floating-point results in varying orders.
- Side effects to external systems without transactions/idempotency.

If a value affects output, make it an explicit input or record it in the event/state so replay can reproduce the exact same decision.

### Commutativity and Parallel Execution

Two transitions can run safely in parallel if they are independent or have an associative/commutative merge under the semantics. Integer `sum` without overflow can be merged in various orders; ordered string concatenation, mutable balance updates, or floating-point aggregation can yield different results depending on execution order.

Do not use the label "thread-safe" as a substitute for semantic analysis. A thread-safe collection can still produce wrong business results if two valid transitions are applied in a disallowed order.

## 7. Delivery Semantics, Duplicates, and Retries

In distributed systems, a record can be redelivered if an acknowledgement is lost or a task recovers from a checkpoint. Therefore, the design must explicitly state whether outputs can contain duplicates and where deduplication is handled.

### Delivery Semantics

| Semantics | Observable Meaning | What Consumers Must Know |
| --- | --- | --- |
| **At-most-once** | A record may be dropped if a failure occurs at a non-retried boundary | Loss is accepted by the contract. |
| **At-least-once** | Records are eventually redelivered as needed but may appear multiple times | Consumers must be idempotent or deduplicate. |
| **Exactly-once effect** | Effects are observed as if applied once within the guaranteed scope | Source/state/sink must coordinate transactions, checkpoints, or idempotency. |

Exactly-once effect does not mean callbacks never run twice. Tasks may re-execute; what must be guaranteed is that duplicate executions do not create duplicate business effects.

### Event Identity and Idempotency

Each event can carry a unique `eventId`. Consumers store applied IDs or use unique constraints/upserts by ID:

```text
if eventId already committed:
    return previous result
else:
    apply state transition
    persist eventId and effect atomically
```

If saving the event ID and updating business state occur in two independent transactions, a crash between the two steps can still cause duplicate or lost effects. The dedup marker and state update must be atomic or protected by a transaction/outbox protocol.

### Retry Policy Is Part of the Contract

Retries must specify:

- Which error classes are retried (timeouts, network resets, rate limits).
- Which error classes are not retried (invalid schema, business rejections, permission denied).
- Maximum retry attempts and overall deadline.
- Backoff, jitter, and concurrent retry limits.
- Which events go to dead-letter/quarantine after retries are exhausted.
- Whether retries preserve per-key ordering or allow subsequent events to bypass a failing event.

Infinite retries can stall a partition and block all subsequent events. If skipping or dead-lettering is allowed, state clearly whether consumers may observe sequence gaps.

## 8. Backpressure and Resource Invariants

Backpressure is not just a performance feature. It protects invariants around memory, queues, concurrent requests, and pipeline responsiveness.

If a producer emits faster than a consumer over a sustained period, an unbounded queue will grow until memory runs out or latency violates SLAs. A solid contract sets bounds and defines how producers and consumers react when bounds are reached.

### Resource Invariants

Examples:

```text
queueDepth <= queueCapacity
inFlightRequests <= maxConcurrentRequests
bufferedBytes <= maxBufferedBytes
processingTime(record) <= recordDeadline
```

Bounds must apply across all related buffers. Bounding each queue individually does not guarantee bounded total memory if a pipeline has hundreds of queues and every queue is allowed to fill up.

### Policies When Full

| Policy | Behavior | When Appropriate | Risks |
| --- | --- | --- | --- |
| **Wait/request less** | Pause receiving more and wait for demand/capacity | Reactive Streams or bounded channels | Can increase latency and cause head-of-line blocking. |
| **Reject/error** | Reject new input with a clear overload error | APIs needing fast feedback where callers can retry | Callers must understand retry-after/deadlines. |
| **Drop newest/oldest** | Discard records according to policy | Telemetry or best-effort data | Use only when data loss is explicitly permitted. |
| **Coalesce** | Merge multiple updates into the latest value | Snapshot state, gauge metrics | Unsuitable for event ledgers needing every event. |
| **Spill/persist** | Write buffers to storage | Large batches needing record retention | Increases disk I/O and requires cleanup/recovery. |

No single policy fits all data types. For payments, dropping is invalid; for telemetry gauges, coalescing may be acceptable. Observable contracts must state which records can be rejected/dropped and how consumers detect this.

### Demand in Reactive Streams

Reactive Streams expresses demand via `request(n)`: the subscriber informs the publisher of the maximum number of elements it can receive per protocol. The publisher must not emit beyond received demand. However, demand does not automatically bound all memory in the system; operators can have prefetch buffers, async in-flight requests, or internal queues, so an overall resource budget is required.

### Backpressure and Fairness

A slow consumer should not let one tenant occupy all system queues/buffers. Per-key/tenant quotas, fair scheduling, weighted queues, or admission control may be needed. These policies must preserve the invariant that a single flow cannot exceed its allocated resource budget.

## 9. Failure, Cancellation, and Recovery Semantics

A program needs to define observable states when an operator, worker, network, or sink fails.

### Error Classification

| Error Type | Example | Typical Behavior |
| --- | --- | --- |
| **Validation/business rejection** | Negative amount, unsupported currency | Reject/side output; no automatic retry. |
| **Transient infrastructure** | Network timeout, rate limit, worker restart | Retry with backoff and deadline. |
| **Permanent dependency** | Wrong credentials, incompatible schema | Fail explicitly or quarantine; needs intervention. |
| **Poison record** | A record that always crashes a parser/operator | Isolate record, log error context, and continue if policy permits. |
| **Process/task failure** | Worker dies mid-state update | Restore checkpoint and replay per semantics. |

Do not lump all errors into an `onErrorContinue` branch or infinite retries. Distinguish record errors, operator errors, task errors, and job-wide errors because their recovery scopes differ.

### Cancellation Contract

When a caller cancels a computation, define:

- Does it stop accepting new inputs immediately?
- Are running tasks interrupted/cancelled?
- Are in-flight I/O requests cancelled at dependencies?
- Are open state/transactions committed or rolled back?
- Are completion/cancelled signals emitted and buffers released?

Cancellation is usually cooperative. A task that does not check for cancellation or a blocking API that does not support interrupts may continue running after the caller has cancelled. Therefore, deadlines and cancellation propagation across the graph are essential.

### Recovery Contract

After restoring a checkpoint, the pipeline must recover consistently:

- Captured source offsets/sequences.
- Operator/keyed state.
- Channel/in-flight records if required by the checkpoint mode.
- Timers, watermarks, and window state.
- Sink transactions or idempotency metadata.

A key invariant is that source positions and operator state must describe the same consistent cut. If offsets advance ahead of state, records can be lost; if state advances ahead of offsets, records can be reapplied. Sink commits must tie into checkpoints or be idempotent so replay does not duplicate effects.

## 10. Error Outputs and Dead-Letter Contracts

If a record cannot be processed, consumers need to know which record failed, at which stage it failed, and whether it can be retried. An error envelope might include:

```text
ProcessingError(
    eventId,
    stageId,
    errorCode,
    retryable,
    attempt,
    occurredAt,
    correlationId,
    originalPayloadReference
)
```

Copying the entire payload into logs or dead-letter stores is not always necessary; an access-controlled reference with appropriate retention can be stored instead. Avoid logging secrets or sensitive data in error messages.

### Error Side Outputs

A graph can split into two branches:

```mermaid
flowchart LR
    I["Input event"] --> V["Validate / process"]
    V -->|"Accepted"| O["Business output"]
    V -->|"Rejected / failed"| E["Error side output"]
    E --> D["DLQ / quarantine"]
```

Error side outputs must have their own semantics: how many times records are retried, whether the DLQ preserves ordering, who is allowed to replay, whether replays use the same event ID, and whether replays can create duplicate side effects.

## 11. End-to-End Example: Payment Pipeline with Explicit Invariants

Consider a pipeline receiving payment capture commands. Each payment has been authorized beforehand. The pipeline must ensure each payment creates at most one ledger entry, the captured amount matches the authorized amount, and duplicate commands create no new effects.

```mermaid
flowchart LR
    S["Payment command"] --> V["Validate event and amount"]
    V --> K["Key by paymentId"]
    K --> T["State transition"]
    T -->|"Accepted"| L["Atomic ledger write"]
    T -->|"Rejected"| E["Rejection output"]
    L --> O["Capture result"]
```

### Pipeline Contract

**Input:** `eventId`, `paymentId`, `amount`, `currency`, and source metadata.

**Preconditions:** unique event ID per request; payment exists in `AUTHORIZED` status; amount is positive and equals authorized amount; currency matches.

**Postconditions on success:** payment transitions to `CAPTURED`; ledger has exactly one entry for `paymentId`; output contains the same `eventId` and commit result.

**Invariants:**

- Number of ledger entries per `paymentId` never exceeds one.
- A `CAPTURED` payment cannot be captured again.
- `capturedAmount == authorizedAmount`.
- Duplicate `eventId` returns the recorded result without creating a new ledger entry.
- Rejections do not alter the captured total.

### Java 17 State Machine

```java
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;

public class PaymentInvariantDemo {
    enum Status { AUTHORIZED, CAPTURED }
    enum Outcome { CAPTURED, REJECTED, DUPLICATE, CONFLICT }

    record PaymentState(Status status, long authorizedAmount, long capturedAmount, String currency) {}
    record CaptureCommand(String eventId, String paymentId, long amount, String currency) {}
    record LedgerEntry(String paymentId, String eventId, long amount, String currency) {}
    record Result(Outcome outcome, String reason, LedgerEntry entry) {}

    private final Map<String, PaymentState> payments = new HashMap<>();
    private final Map<String, LedgerEntry> ledgerByPayment = new HashMap<>();
    private final Map<String, Result> resultByEvent = new HashMap<>();
    private final Map<String, CaptureCommand> commandByEvent = new HashMap<>();

    public synchronized void authorize(String paymentId, long amount, String currency) {
        if (amount <= 0 || payments.containsKey(paymentId) || currency == null) {
            throw new IllegalArgumentException("invalid or existing payment");
        }
        payments.put(paymentId, new PaymentState(Status.AUTHORIZED, amount, 0, currency));
    }

    public synchronized Result capture(CaptureCommand command) {
        Objects.requireNonNull(command);
        Objects.requireNonNull(command.eventId());
        Result previous = resultByEvent.get(command.eventId());
        if (previous != null) {
            if (!command.equals(commandByEvent.get(command.eventId()))) {
                return new Result(Outcome.CONFLICT, "idempotency key reused with different payload", null);
            }
            return new Result(Outcome.DUPLICATE,
                    "replay of previous outcome: " + previous.outcome(), previous.entry());
        }

        PaymentState current = payments.get(command.paymentId());
        if (command.amount() <= 0 || current == null
                || current.status() != Status.AUTHORIZED
                || command.amount() != current.authorizedAmount()
                || !Objects.equals(command.currency(), current.currency())) {
            Result rejected = new Result(Outcome.REJECTED, "precondition failed", null);
            commandByEvent.put(command.eventId(), command);
            resultByEvent.put(command.eventId(), rejected);
            return rejected;
        }

        if (ledgerByPayment.containsKey(command.paymentId())) {
            Result rejected = new Result(Outcome.REJECTED, "already captured", null);
            commandByEvent.put(command.eventId(), command);
            resultByEvent.put(command.eventId(), rejected);
            return rejected;
        }

        LedgerEntry entry = new LedgerEntry(command.paymentId(), command.eventId(),
                command.amount(), command.currency());
        ledgerByPayment.put(command.paymentId(), entry);
        payments.put(command.paymentId(), new PaymentState(
                Status.CAPTURED, current.authorizedAmount(), command.amount(), current.currency()));

        Result accepted = new Result(Outcome.CAPTURED, "committed", entry);
        commandByEvent.put(command.eventId(), command);
        resultByEvent.put(command.eventId(), accepted);
        return accepted;
    }

    public synchronized void assertInvariants() {
        for (Map.Entry<String, PaymentState> item : payments.entrySet()) {
            PaymentState state = item.getValue();
            LedgerEntry entry = ledgerByPayment.get(item.getKey());
            if (state.status() == Status.CAPTURED) {
                if (entry == null || state.capturedAmount() != state.authorizedAmount()
                        || entry.amount() != state.authorizedAmount()) {
                    throw new IllegalStateException("captured payment invariant violated");
                }
            } else if (entry != null) {
                throw new IllegalStateException("non-captured payment has ledger entry");
            }
        }
    }

    public static void main(String[] args) {
        PaymentInvariantDemo demo = new PaymentInvariantDemo();
        demo.authorize("P-100", 500, "VND");
        CaptureCommand command = new CaptureCommand("E-1", "P-100", 500, "VND");
        System.out.println(demo.capture(command));
        System.out.println(demo.capture(command)); // duplicate: no second ledger effect
        demo.assertInvariants();
    }
}
```

`synchronized` only illustrates thread safety within a single JVM. In distributed systems, state transitions, unique ledger keys, and idempotency results must be persisted atomically using transactions or compare-and-set/version checks. If the ledger and `resultByEvent` are stored separately, a crash between the two writes can prevent retries from recognizing the earlier effect.

A production contract also needs to store a request fingerprint by `eventId`; if the same ID is resent with a different payload, it must return a conflict instead of silently returning the old result.

## 12. Testing Invariants Instead of Just Checking Examples

A unit test usually checks a single concrete input and expected output. That approach is necessary but insufficient for dataflows with many records, concurrency, and failures. Invariants should be tested across many event sequences and schedules.

### Unit Tests per Operator Contract

Each operator should have tests for:

- Valid inputs and expected output schema/values.
- Invalid inputs and explicit errors/rejections.
- Valid state transitions and forbidden transitions.
- Boundary values: empty, zero, large numbers, null/optional, boundary timestamps.
- Duplicate inputs and retries with the same event ID.
- Overflow, timeouts, and cancellation per contract.

### Property-Based Testing

Property-based tests generate many inputs instead of using just a few fixtures. For example, with a sum pipeline:

```text
For every generated list of valid amounts:
  pipelineSum(events) == referenceSum(events)
  committedCount == numberOfAcceptedUniqueEventIds
  queueDepth never exceeds capacity
```

You can generate duplicate events, invalid schemas, negative amounts, and random orderings to test invariants. When a test fails, frameworks typically shrink the input to find the minimal sequence exposing the bug.

### Model-Based Testing

If a state machine exists, build a simple sequential model as an oracle. Then send the same commands to the concurrent dataflow implementation and compare observable state/outputs. For each command, verify that the implementation remains equivalent to the model under the defined semantics.

### Metamorphic Testing

Certain input transformations should not alter the result:

- Adding duplicate events with the same idempotency key does not increase the ledger total.
- Splitting input into different batches does not change the final aggregate if the aggregation is associative under the semantics.
- Changing the ordering of events across independent keys does not change the final result.
- Restarting from a checkpoint and replaying the same suffix does not duplicate committed effects.

Metamorphic properties are very useful when it is hard to write expected outputs for large datasets.

## 13. Concurrency Testing and Failure Injection

Invariants are often violated in interleavings across multiple tasks. Proactively create contention scenarios:

| Scenario | Invariant to Verify |
| --- | --- |
| Two workers capture the same `paymentId` concurrently | Only one ledger entry is committed. |
| Same event delivered twice concurrently | One effect; subsequent receives idempotent/duplicate result. |
| Sequence 12 arrives before 11 on the same key | Ordering policy holds or event 11 is rejected per contract. |
| Consumer stops reading for a period | Queue/buffer does not exceed resource budget. |
| Worker crashes after state update but before offset commit | Restore neither loses nor double-applies records. |
| Sink times out after committing but ACK is lost | Retry does not create a second side effect. |
| Checkpoint times out while an input channel is slow | Checkpoint aborts/retries per policy; state remains consistent. |
| Cancel while async request is in-flight | Request is cancelled or late result is dropped per contract. |

### Deterministic Schedulers

In unit/integration tests, if you can control the executor/scheduler, run critical interleavings in a predetermined order. For example, pause worker A after reading the version, let worker B commit first, then resume A to verify that optimistic concurrency conflicts are detected.

### Fault Injection

Faults can be injected at boundaries:

- Before/after writing state.
- Before/after writing the idempotency marker.
- Before/after sink commit.
- When queues are full or networks time out.
- While a checkpoint barrier traverses the graph.
- During serializer/state version restoration.

What needs verification is the observable state after recovery, not just whether the process restarts cleanly.

## 14. Observability: Measuring Invariants in Operations

Some invariants can be tracked with metrics or alerts:

| Metric | Observed Invariant/Behavior |
| --- | --- |
| `accepted_events_total` | Number of events accepted per contract. |
| `rejected_events_total{reason}` | Rejected inputs grouped by finite reason codes. |
| `duplicate_events_total` | Rate of duplicates/replays detected. |
| `committed_effects_total` | Number of committed business effects. |
| `queue_depth{operator}` | Queue depth does not exceed capacity. |
| `in_flight_requests{operator}` | Running requests do not exceed concurrency limits. |
| `processing_lag_seconds{source}` | Processing lag against source/event time as defined. |
| `state_version_conflicts_total{operator}` | Number of stale version updates rejected/retried. |
| `checkpoint_failures_total{reason}` | Checkpoint failures by cause category. |
| `dead_letter_events_total{stage}` | Number of events sent to quarantine/DLQ. |

Metrics are statistical signals and do not replace hard constraints. For example, an increase in `duplicate_events_total` is not necessarily a violation if the system intentionally uses at-least-once delivery and deduplicates successfully. Conversely, the invariant "no two ledger entries share a payment ID" should be enforced by unique constraints/transactions at the commit site.

### Logs and Traces

Logs/traces should carry correlation IDs, event IDs, pseudonymized keys where required, operator/stage IDs, attempts, and checkpoint/version info. Do not put sensitive payloads or high-cardinality IDs into metric labels. Traces can link source receive → operator transition → sink commit to explain which input produced an output.

## 15. Pre-Implementation Design Checklist

Before turning a business requirement into a dataflow graph, answer these questions:

### Inputs and Outputs

- What are the input schema, key, event ID, and timestamp?
- Which inputs are valid, and which are rejected or quarantined?
- Is the output a business event, provisional snapshot, delta, or control signal?
- Over what scope are consumers allowed to assume ordering?
- By what condition is a final output determined?

### State and Invariants

- What state is maintained per key/partition/operator?
- What are the valid and forbidden transitions?
- Which local and graph-wide invariants must always hold?
- Is there a conservation equation to reconcile inputs and outputs?
- How are state version, deduplication key, and ownership defined?

### Concurrency and Delivery

- Which events can run in parallel; which must serialize per key?
- Is delivery at-most-once, at-least-once, or exactly-once effect within a defined scope?
- Can retries cause callbacks to rerun; is the sink idempotent?
- How are duplicates, out-of-order events, and stale updates handled?

### Resources and Lifecycle

- What limits exist for queues, buffers, in-flight requests, and state?
- Where does backpressure propagate when downstream slows down?
- What are the semantics of cancellation, deadlines, timeouts, and shutdown?
- How do checkpoints record source positions, state, timers, and channel data?
- After recovery, which invariants are verified before resuming output?

### Operations and Verification

- What unit/property/model-based tests verify invariants?
- Is there fault injection at commit/replay boundaries?
- What metrics/alerts detect when invariants are at risk of breaking?
- Are correlation IDs available to trace inputs to outputs?
- Can schemas and state be rolled back/versioned during deployment?

## 16. Common Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Describing only the graph without an output contract | Unknown which outputs are final, duplicate, or provisional | Define schema, status, and ordering at every boundary. |
| Using "exactly once" without stating the scope | Consumers misunderstand sink/source guarantees | Clarify source-to-state, state-to-sink, or end-to-end and the mechanism. |
| Checking invariants only per operator | Cross-graph bugs slip through | Add integration/model-based tests and end-to-end invariants. |
| Lacking event identity | Retries create hard-to-detect duplicate effects | Stable event IDs and idempotency stores/constraints. |
| Writing state updates and dedup markers separately | Crash between writes causes duplicates or lost effects | Transactions or atomic compare-and-set. |
| Not defining ordering | Out-of-order events corrupt state | Choose global/per-key/per-partition/unordered contract. |
| Retrying all errors infinitely | Partitions stall, queues grow, liveness breaks | Classify errors, set deadlines, retry budgets, and DLQs. |
| Unbounded queues | Memory grows until OOM | Bounded queues, demand, admission control, or spill. |
| Ignoring cancellation propagation | Tasks/requests keep running after caller cancels | Propagate cancellation/deadlines across all async boundaries. |
| Testing only the happy path | Duplicates, races, and recovery bugs go undetected | Property-based, concurrency, and failure-injection tests. |

## 17. Self-Check Exercises

**Question 1.** A pipeline processes each `accountId` in parallel while preserving transaction order within the same account. What should the observable contract state?

**Answer:** Ordering is guaranteed per-key (`accountId`); different accounts can be processed concurrently. Sequence/version numbers are needed to detect gaps or out-of-order arrivals within the same key.

**Question 2.** Why is `queueDepth <= capacity` a safety property while "valid records are eventually processed" is a liveness property?

**Answer:** A queue exceeding capacity is an invalid state that can be identified immediately; liveness requires progress to eventually occur and depends on assumptions that schedulers/dependencies continue operating.

**Question 3.** A source delivers the same event twice. What invariant helps prevent writing to the ledger twice?

**Answer:** A stable event ID and idempotency marker written atomically alongside the business effect; a unique constraint on payment ID can further enforce the invariant of one ledger entry per payment.

**Question 4.** Two workers both read state version 7 and both try to write version 8. What mechanism detects the lost update?

**Answer:** Optimistic concurrency/compare-and-set requires the update to succeed only if the version is still 7; the losing worker must reload and retry/merge per the contract.

**Question 5.** Why is bounding queues insufficient to guarantee bounded memory across the entire graph?

**Answer:** There may be multiple queues, prefetch buffers, async requests, and state stores. An overall resource budget and limits on concurrency/in-flight bytes across the entire pipeline are required.

**Question 6.** A checkpoint restores state after applying offset 100, but the source resumes from offset 100 under a next-offset convention. What happens?

**Answer:** Offset 100 may be reprocessed. If state already reflects record 100, the next offset must be 101. Explicitly align on whether offsets mean last-processed or next-to-read.

**Question 7.** When a caller cancels a computation, can we just mark the future as cancelled without stopping the in-flight network request?

**Answer:** That can be done at the API level, but the request keeps running and consuming resources. The contract should specify cancellation propagation to dependencies or how late results are discarded and resources freed.

**Question 8.** The metric `duplicate_events_total` increases. Does that always prove an invariant was violated?

**Answer:** No. Under at-least-once delivery, duplicate deliveries can be normal if deduplication succeeds. Check committed effects/unique constraints and the rate of duplicates that actually produce side effects.

**Question 9.** Why is model-based testing useful for pipelines with state machines?

**Answer:** A simple sequential model acts as an oracle. The same sequence of commands is fed into the concurrent dataflow implementation; comparing states/outputs exposes discrepancies caused by concurrency, ordering, or retries.

## Key Takeaways

- **Observable behavior** is the contract callers/downstream/operations can rely upon: schemas, outputs, ordering, finality, errors, and completion.
- **Preconditions, postconditions, and invariants** describe valid inputs, single-transition outcomes, and properties that must always hold.
- **Safety** prevents bad states; **liveness** requires eventual progress under explicit environmental assumptions.
- **Graph-wide invariants** can link source offsets, operator state, channel data, and sink commits; isolated unit tests are not enough to prove them.
- **Ordering** must have an explicit scope: global, per-partition, per-key, or unordered.
- **Retries/duplicates** require event identity, idempotency, and transactions/atomic updates; exactly-once refers to effects within a guaranteed scope.
- **Backpressure/resource bounds** are operational invariants; queues, buffers, in-flight requests, and state need budgets.
- **Cancellation, timeouts, error side outputs, and recovery** must have explicit semantics.
- **Property-based, model-based, concurrency, and failure-injection tests** verify invariants across many execution traces.

A reliable dataflow program begins with the question: **what are consumers allowed to observe and what must always hold?** Only after the answers are written into verifiable contracts, state machines, and invariants should we choose the graph, scheduler, and runtime to execute them.
