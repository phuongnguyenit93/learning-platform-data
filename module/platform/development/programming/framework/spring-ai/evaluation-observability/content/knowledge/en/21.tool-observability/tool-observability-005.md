# Distinguishing Attempts, Completions, and Business Effects

A Spring AI agent receives a request: **"If order DH-204 failed delivery, create a support ticket."** The model proposes calling `lookup_order`. The callback executes, calls the orders service, and receives the status. If eligible, the agent proceeds to call `create_support_ticket`. However, the ticket-creation call times out: the client receives no response, while the external service may have already committed the ticket.

At that moment, three questions have three different answers:

- **How many attempts occurred?** There may have been two callback attempts due to a retry.
- **How many completions occurred?** Both attempts may have ended on the client side, yet one attempt ended in a timeout and the server-side state is unclear.
- **How many actual business effects occurred?** Only one ticket may have been created, even though the system sent two requests.

If a dashboard only counts invocation attempts or callbacks returning normally, it can misreport load, completion rates, and external side effects. This lesson establishes how to measure **attempts, completions, logical operations, and business effects** separately, especially for tools with side effects.

This lesson belongs to the **Tool Observability** chapter of the **SPRING_AI_EVALUATION_OBSERVABILITY** module. The module teaches evaluating Spring AI application quality using datasets, relevance criteria, fact checking, and RAG/tool calling testing; while measuring metrics, traces, cost, and latency to detect degradation across prompt, model, and pipeline versions. The focus here is **defining the right counting units and terminal states**, so metrics reflect both execution behavior and business outcomes.

> **Principle:** an attempt is one execution try; a completion is an execution reaching a defined terminal state; a business effect is a meaningful change in the target system. **These three quantities are not interchangeable.**

## 1. Learning Outcomes

After this lesson, you can:

1. Distinguish **model tool proposal**, **callback attempt**, **logical operation**, **terminal completion**, and **business effect**.
2. Define states `STARTED`, `SUCCEEDED`, `FAILED`, `TIMED_OUT`, `UNKNOWN`, `CONFIRMED`, and `COMPENSATED` at the right boundaries.
3. Calculate attempt rate, terminal rate, success rate, operation completion rate, retry rate, and effect confirmation rate with explicit denominators.
4. Explain why a timeout does not prove an external operation was not committed.
5. Design idempotency keys and reconciliation mechanisms to limit duplicate side effects on retries.
6. Distinguish a callback returning a response, a dependency accepting a request, an effect being committed, and the user receiving the result.
7. Handle asynchronous tools, partial success, multiple effects, and compensation.
8. Use Java/Spring AI and Micrometer to record metrics with accurate counting units.
9. Cross-reference traces/tool events with business rules or human labels to evaluate whether the agent took the right action.

## 2. Five Units to Distinguish

A tool workflow typically involves at least five units:

| Unit | Question | Example |
|---|---|---|
| **Tool proposal** | How many times did the model request a tool? | Model emits one `create_support_ticket` tool call |
| **Callback attempt** | How many times did callback code actually start running? | First try timed out, second try retried |
| **Logical operation** | Which business goal is the application trying to complete? | Create one support ticket for request R-204 |
| **Completion** | Which terminal state did the attempt/operation reach? | Callback ended, operation succeeded/failed/unknown |
| **Business effect** | What changed in the target system? | One ticket with ID SUP-51 was committed |

Never use one generic metric named `tool.calls` to represent all of them. One proposal can be rejected by the dispatcher before the callback; one proposal can spawn multiple attempts; one logical operation can involve multiple tool calls; one attempt can time out while the effect already happened.

### 2.1. One-to-Many Relationships

```mermaid
flowchart TD
    U["Application request R-204"] --> P["Model proposal: create_support_ticket"]
    P --> O["Logical operation: create one ticket"]
    O --> A1["Attempt 1: request sent"]
    A1 --> T1["Client timeout"]
    O --> A2["Attempt 2: retry with same idempotency key"]
    A2 --> T2["Existing receipt returned"]
    T1 -. "reconcile" .-> E["One committed ticket SUP-51"]
    T2 --> E
    E --> C["Effect confirmed"]
```

In this example, there is **one proposal, one logical operation, two attempts, and one confirmed effect**. The second retry returns the receipt of the already-existing effect; it does not create an extra ticket. The number of attempts receiving a successful response may be one or two depending on the response/replay contract, while the number of new effects remains one.

## 3. Define Boundaries Before Naming Metrics

The word "completed" is easily misunderstood. It could mean the callback finished, the business operation resolved, or the effect was confirmed by the target system. Use specific names:

| Recommended name | Definition |
|---|---|
| **Attempt started** | Callback/dependency request crossed the execution start boundary |
| **Attempt terminal** | Attempt reached a recorded terminal state on the measured side |
| **Attempt response success** | Client received a valid response per the dependency's contract |
| **Logical operation resolved** | Business goal reached a definite result: succeeded, rejected, or confirmed failure |
| **Effect requested** | Application asked the target system to perform a change |
| **Effect confirmed** | Reliable receipt/status confirms the change was committed |
| **Effect unknown** | Cannot determine whether the effect occurred or not |
| **Effect compensated** | A prior change was offset by another action |

Avoid metric names like `tool_completed_total` without an accompanying definition. Choose names such as `tool_attempt_terminal_total`, `tool_operation_resolved_total`, and `tool_effect_confirmed_total`.

### 3.1. Attempt Completion Is Not Operation Completion

A callback attempt can end in a timeout, exception, or cancellation. On the client side, the attempt is **terminal** because the application stopped waiting. Yet the logical operation may still be `UNKNOWN` if the request reached the server and the server may have committed.

Example:

- Attempt 1: HTTP request sent; client times out after 2 seconds.
- Server: ticket was created, but the response was lost.
- Logical operation: unconfirmed until querying the receipt or replaying an idempotent request.
- Business effect: the ticket may already exist before the application knows it.

Therefore, when saying "attempt completed", specify **client-side terminal**. Never infer commit status from an attempt's terminal state.

## 4. State Models for Attempt, Operation, and Effect

Do not use a single enum to describe all three. They have different lifecycles.

### 4.1. Callback Attempt

```text
NOT_STARTED
    |
    v
STARTED
    |
    +--> RESPONSE_SUCCESS
    |
    +--> RESPONSE_REJECTED
    |
    +--> TECHNICAL_ERROR
    |
    +--> TIMED_OUT
    |
    +--> CANCELLED
    |
    +--> UNKNOWN_TERMINAL (process lost / outcome unavailable)
```

`RESPONSE_SUCCESS` means the callback received a valid response per the technical contract. It does not prove the effect committed unless the response carries a contract-guaranteed confirmation receipt. `TIMED_OUT` means the caller did not receive a result in time; the server may still be running or already committed.

### 4.2. Logical Operation

```mermaid
stateDiagram-v2
    [*] --> CREATED
    CREATED --> IN_PROGRESS
    IN_PROGRESS --> SUCCEEDED
    IN_PROGRESS --> BUSINESS_REJECTED
    IN_PROGRESS --> FAILED_CONFIRMED
    IN_PROGRESS --> UNKNOWN
    UNKNOWN --> SUCCEEDED: reconcile / receipt found
    UNKNOWN --> FAILED_CONFIRMED: no effect confirmed
    IN_PROGRESS --> PARTIALLY_COMPLETED
    PARTIALLY_COMPLETED --> SUCCEEDED: remaining work completed
    PARTIALLY_COMPLETED --> COMPENSATION_REQUIRED
    COMPENSATION_REQUIRED --> COMPENSATED
    SUCCEEDED --> [*]
    BUSINESS_REJECTED --> [*]
    FAILED_CONFIRMED --> [*]
    COMPENSATED --> [*]
```

Terminal states and allowed transitions must be defined per business logic. For example, `UNKNOWN` can be a transient state awaiting reconciliation, not a final result. A workflow with multiple side effects can be `PARTIALLY_COMPLETED` if one change committed while another failed.

### 4.3. Business Effect

An effect has its own lifecycle:

| State | Meaning |
|---|---|
| `NOT_REQUESTED` | Business preconditions were not met or effect was not requested |
| `REQUESTED` | Application sent the change request to the target system |
| `ACCEPTED` | Target system acknowledged receipt; not necessarily committed yet |
| `COMMIT_CONFIRMED` | Reliable receipt/status indicates the effect was committed |
| `REJECTED` | Target system rejected and the contract confirms no effect occurred |
| `UNKNOWN` | Cannot determine whether the effect occurred |
| `COMPENSATION_REQUESTED` | Compensating action was requested |
| `COMPENSATED` | Compensating action confirmed complete |

`ACCEPTED` and `COMMIT_CONFIRMED` must be separated if the dependency processes asynchronously. HTTP 202 or a `jobId` usually only confirms the work was accepted; it does not prove the report, ticket, or transaction finished.

## 5. Counting Attempts, Completions, and Effects Accurately

A metric suite needs to answer distinct questions.

| Metric | Formula | Unit |
|---|---|---|
| Attempt start count | Count of `ATTEMPT_STARTED` events | Attempts |
| Attempt terminal count | Count of attempts with a terminal event | Attempts |
| Attempt terminal rate | Terminal attempts / started attempts in a sufficiently aged cohort | Ratio |
| Attempt response success rate | Attempts receiving valid response / started attempts | Ratio |
| Retry amplification | Total attempts / executed logical operations | Attempts/operation |
| Retry operation rate | Operations with two or more attempts / executed operations | Ratio |
| Operation resolved rate | Operations with a definite outcome / started operations | Ratio |
| Effect confirmation rate | Commit-confirmed effects / requested effects | Ratio |
| Effect duplication rate | Out-of-policy duplicate effects / logical effect intents | Ratio |
| Unknown effect rate | Undetermined effects / requested effects | Ratio |

### 5.1. Choosing the Right Denominator

Suppose there are 100 logical operations and 120 callback attempts. A success rate of `110/120` is an **attempt-level** metric if 110 attempts received a valid response. It does not mean 110 operations succeeded; the same operation may be counted multiple times.

Similarly, if 80 operations requested a side effect and 76 effects were confirmed, the effect confirmation rate is `76/80 = 95%`. Do not divide by 120 attempts because retries do not create 20 extra independent business requests.

### 5.2. The Cohort Must Have Enough Time to Finish

If an operation started only 100 ms ago while the timeout policy is 5 seconds, you cannot put it into the "resolved operations" denominator as if it had failed. For windowed rate metrics:

- Separate `IN_PROGRESS` from terminal outcomes;
- Define a maximum deadline before marking `TIMED_OUT` or `UNKNOWN`;
- Use a cohort that has had sufficient observation time when comparing completion rates;
- Report the open count and age of still-open operations;
- Never silently drop non-terminal operations from reports without noting it.

A dashboard showing only terminal records can look deceptively healthy while a queue is backing up with unfinished operations.

## 6. Numeric Example: 100 Operations, 110 Attempts, 69 Effects

Consider a benchmark of **100 logical operations**:

- 70 operations are eligible and request creating one ticket;
- 30 operations are ineligible and must be business rejected;
- Each operation makes one initial callback attempt;
- Technical errors can be retried once.

**First 100 attempts:**

| Group | Count | State |
|---|---:|---|
| Created ticket and received commit receipt | 60 | Response success, effect confirmed |
| Dependency rejected before accepting request | 6 | Known technical error, no effect |
| Client timed out after sending request | 4 | Attempt terminal, effect unknown |
| Ineligible per business rules | 30 | Business rejected, no effect requested |
| **Total** | **100** | |

The application performs **10 additional retry attempts**:

- 6 retry attempts for requests confirmed not received by the dependency; all 6 create tickets successfully.
- 4 replay attempts using the **same idempotency key** for the ambiguous timeouts; 3 return the receipt of the previously committed ticket, and 1 remains undetermined.

Summary:

| Attempt outcome | Initial | Retry/replay | Total |
|---|---:|---:|---:|
| Response success / valid receipt | 60 | 9 | **69** |
| Known technical error | 6 | 0 | **6** |
| Timeout / unknown | 4 | 1 | **5** |
| Business rejected | 30 | 0 | **30** |
| **Total attempts** | **100** | **10** | **110** |

One detail must be understood properly: out of the 9 successful retry/replay responses, 3 returned the receipt of an already-existing effect. Thus, **69 valid responses do not equal 69 new effects created by those responses**. Distinct confirmed effects are:

- 60 effects from initial attempts;
- 6 new effects after retries;
- 3 receipts confirming effects committed earlier;
- **Total 69 distinct confirmed effects**;
- 1 effect still `UNKNOWN`;
- 30 operations rejected so no effect was requested.

### 6.1. Calculations by Attempts

- Attempt response success rate: `69 / 110 ≈ 62.7%`.
- Known attempt technical error rate: `6 / 110 ≈ 5.5%`.
- Attempt timeout/unknown rate: `5 / 110 ≈ 4.5%`.
- Business rejection attempts: `30 / 110 ≈ 27.3%`.
- Total attempts per operation: `110 / 100 = 1.10`.

These ratios describe **execution tries**, not final business outcomes.

### 6.2. Calculations by Logical Operations

- Operations with a definite business outcome: `99/100 = **99%**`.
- Operations ending with a confirmed effect: `69/100 = **69%**`.
- Operations validly rejected: `30/100 = **30%**`.
- Operations with an unknown effect: `1/100 = **1%**`.
- Operations with retries: `10/100 = **10%**`.

Considering only the 70 operations eligible to create a ticket:

\[
\text{Effect confirmation rate}
=\frac{69}{70}\times100\%
\approx98.57\%.
\]

One operation remains `UNKNOWN`; do not count it as either confirmed success or confirmed failure.

### 6.3. Counting Business Effects

- **Effect requests:** 70 logical effect intents.
- **Distinct committed effects confirmed:** 69.
- **Unknown effects:** 1.
- **Business rejected before effect request:** 30.
- **Duplicate effects:** 0 in this example because replays used the same idempotency key and returned the old receipt.

If a dashboard only counts `POST /tickets` requests, it might report 76 requests (60 initial + 6 retries + 4 replays + transport retries). Sent requests are not created tickets. To count tickets, use **unique receipts/IDs from the target system or commit audit events**.

## 7. Distinguishing Response Success, Operation Completion, and Effect Confirmation

An HTTP 2xx response can mean different things:

| Response | What can be asserted? | What cannot yet be asserted? |
|---|---|---|
| HTTP 200 with ticket receipt and committed status | API confirms the ticket exists per contract | Whether the agent called it under the right business condition |
| HTTP 202 with `jobId` | System accepted the job | Whether the job finished and the effect committed |
| HTTP 204 | Request was processed per endpoint contract | Not necessarily carrying a detailed receipt for the effect |
| HTTP 409 idempotency replay | May be a duplicate request handled per contract | Must inspect receipt/status to know the original effect |
| Client timeout | Client did not receive a response in time | Whether the server never received or never committed |
| HTTP 500 | Client received a server error | Does not always prove no commit; server may fail returning response after commit |

**Never infer business state mechanically from status codes.** You must know the API contract: when it commits, when it returns a receipt, when it can fail after commit, and how to query status.

### 7.1. Four Separate Questions for One Call

1. **Was the request sent?** Check client send/dispatch events.
2. **Did the dependency receive/accept the request?** Based on response or server-side telemetry.
3. **Did the business effect commit?** Based on receipt, transaction/audit event, or authoritative status.
4. **Did the agent handle the result correctly?** Compare tool trace against rules/expected actions.

A system can answer "yes" to Q1, "unclear" to Q2, "yes" to Q3, and "no" to Q4. This is why layers must be separated.

## 8. Retries, Idempotency, and the Risk of Duplicate Side Effects

Retries help recover from transient errors, yet tools with side effects must be designed so **the same business intent does not create unintended multiple changes**.

### 8.1. Idempotency Keys Belong to Logical Effects

Example of a ticket-creation operation with a key:

```text
logicalOperationId = op-req-204-create-ticket
idempotencyKey = support-ticket:op-req-204-create-ticket

Attempt 1:
  POST /tickets
  Idempotency-Key: support-ticket:op-req-204-create-ticket
  Client timeout

Attempt 2:
  POST /tickets
  Idempotency-Key: support-ticket:op-req-204-create-ticket
  Server returns the original ticket receipt
```

The same key is used for retries of **the same logical effect**. Never generate a new key on each retry; otherwise the server will not recognize it as the same intent and may create an extra ticket.

Conversely, two independent user requests intending to create two distinct tickets must have two distinct logical operation IDs/keys, even if they share the same `orderId`. Do not use the order ID alone as a global idempotency key, as that can wrongly block two valid actions.

### 8.2. Idempotency Keys Must Be Controlled by the Application

Do not let the model choose the idempotency key in tool arguments. The application should:

1. Identify the logical operation after validating the request and business preconditions;
2. Generate or retrieve a stable key for that operation;
3. Store the key alongside the operation state;
4. Reuse the key across retries/replays;
5. Match the returned receipt to the right operation and effect;
6. Apply retention/expiry consistent with the downstream contract.

Keys must be protected as business metadata. Do not put keys or order IDs into metric tags.

### 8.3. Exactly-Once Is Not a Simple Network Promise

A client that sends a request and times out cannot be certain whether the server committed without protocol support. In distributed systems, practical goals are typically:

- Delivery/retries can happen **at-least-once**;
- Consumers/servers enforce **idempotency/deduplication**;
- Authoritative receipts or statuses exist for reconciliation;
- Events are processed idempotently if redelivered by a broker;
- Single business effect is guaranteed by constraints in the data-owning system.

Do not advertise "exactly once" simply because client code contains one call. A request can be retransmitted, a server can commit while the response is lost, or an event can be redelivered.

### 8.4. When a Dependency Does Not Support Idempotency

If the API lacks an idempotency key or status lookup:

- Do not blindly retry write operations that risk duplication;
- Transition the operation to `UNKNOWN`;
- Perform manual reconciliation or reconciliation via an authoritative channel;
- Use a business key/unique constraint if the target system supports it;
- Document the guarantee limits and escalate to humans when impact is high.

Automatic retries are only safe when you know the request was not accepted, or when the downstream contract guarantees deduplication.

## 9. A Logical Operation Can Involve Multiple Effects

A composite tool can perform multiple changes:

```text
Operation: onboard customer
  Effect A: create customer profile
  Effect B: create billing account
  Effect C: send welcome notification
```

If A and B commit yet C fails, the operation cannot simply be reported as `FAILED` or `SUCCEEDED` without stating the partial state.

| Effect | State |
|---|---|
| Create customer profile | `COMMIT_CONFIRMED` |
| Create billing account | `COMMIT_CONFIRMED` |
| Send welcome notification | `UNKNOWN` |

The logical operation can be `PARTIALLY_COMPLETED` or `COMPENSATION_REQUIRED`, depending on policy. Track each effect with its own ID linked to the parent operation.

### 9.1. Compensation Does Not Erase Effect History

In a saga model, if a billing account was created and must then be cancelled, the system executes a **compensating action**. Never rewrite history as if the account was never created.

Explicitly record:

- Initial effect: `COMMIT_CONFIRMED`;
- Compensation requested: cancellation requested;
- Compensation result: `COMPENSATED` or `UNKNOWN`;
- Logical operation final outcome: `COMPENSATED`/`FAILED_COMPENSATED` per application taxonomy.

The count of initial effects and the count of compensations are two distinct figures. Do not subtract two counters to report "net zero" and lose the audit trail.

### 9.2. Count Each Effect, Not Each Response

If one operation creates one ticket and sends two notifications, there can be:

- One logical operation;
- One ticket effect;
- Two notification effects;
- Multiple callback/dependency attempts;
- Multiple response messages.

Dashboards should record `effect.type` from a finite catalog alongside each effect's status. Do not use a single `effects_total` without knowing which kind of change it counts.

## 10. Asynchronous Tools: Accepted Is Not Completed

A tool can enqueue a job and return immediately:

```mermaid
sequenceDiagram
    participant M as Model / Agent
    participant T as Tool callback
    participant Q as Job queue
    participant W as Worker
    participant D as Business database
    M->>T: generate_report(parameters)
    T->>Q: publish job
    Q-->>T: accepted(jobId)
    T-->>M: ACCEPTED(jobId)
    Note over T: Callback attempt completed
    W->>Q: consume job
    W->>D: create report
    D-->>W: commit confirmed
    W-->>Q: acknowledge
    Note over W,D: Business effect completed
```

In this example:

- The callback attempt may finish in 30 ms;
- The queue accepts the job;
- The job worker runs for 4 minutes;
- The report is confirmed complete only when the DB/object store has a receipt.

Therefore, metrics should separate:

| Metric | Meaning |
|---|---|
| `tool_attempt_terminal_total` | Callback ended |
| `job_accepted_total` | Queue accepted the job |
| `job_started_total` | Worker started processing |
| `job_terminal_total` | Worker succeeded or failed |
| `business_effect_confirmed_total` | Effect committed/confirmed |
| `job_queue_wait` | Wait time from accepted to started |
| `job_execution_duration` | Worker processing time |

Do not report "report completed" when the callback only received a `jobId`. If the model must reply immediately, the tool result must express `ACCEPTED`/`PENDING` status, never converting it into `COMPLETED`.

## 11. Distinguishing Application Retries from New Model Tool Calls

There are two sources that increase execution counts:

1. **Application retry:** the application itself re-invokes a callback/dependency due to timeout or transient error.
2. **Model re-proposal:** the model in a later turn proposes a new tool call, perhaps because it did not receive a result or due to the prompt.

The two cases must be counted separately:

| Event | Proposal count | Callback attempts | Logical operation |
|---|---:|---:|---|
| One proposal, callback retried once | 1 | 2 | Can still be 1 |
| Model proposes the tool again on the next turn | +1 | +1 or more | Could be same operation if deduplicated properly, or a new operation |
| Two distinct tool calls with the same name in one model response | 2 | Usually 2+ | Likely 2 logical operations |
| Callback times out, agent does not retry | 1 | 1 | Operation may be `UNKNOWN` |

Do not assume two model proposals with identical arguments are the same operation. The application must determine **business intent and deduplication keys**. Otherwise, the model can either create two separate valid actions or accidentally create duplicates.

## 12. Metrics and Event Model

### 12.1. Recommended Metric Suite

The following names are **application conventions**, not mandatory default Spring AI names.

| Metric | Unit | Low-cardinality tags | Question |
|---|---|---|---|
| `app.ai.tool.attempt.started` | Counter | tool, execution type | How many attempts started? |
| `app.ai.tool.attempt.terminal` | Counter | tool, terminal outcome | How many attempts ended? |
| `app.ai.tool.attempt.duration` | Timer | tool, outcome | How long did each attempt take? |
| `app.ai.tool.operation.started` | Counter | tool, operation type | How many logical operations started? |
| `app.ai.tool.operation.resolved` | Counter | tool, final outcome | How many operations reached a definite result? |
| `app.ai.tool.retry.operations` | Counter | tool, retry reason | How many operations had retries? |
| `app.ai.tool.effect.requested` | Counter | tool, effect type | How many effects were requested? |
| `app.ai.tool.effect.confirmed` | Counter | tool, effect type | How many effects were confirmed? |
| `app.ai.tool.effect.unknown` | Counter | tool, effect type | How many effects are unknown? |
| `app.ai.tool.effect.compensated` | Counter | tool, effect type | How many effects were compensated? |

Do not put `applicationRequestId`, `traceId`, `orderId`, `idempotencyKey`, `ticketId`, or `callbackInvocationId` into metric tags. Per-instance IDs belong in access-controlled logs/traces/event stores.

### 12.2. Event Record to Store

```json
{
  "eventId": "evt-204-08",
  "eventType": "BUSINESS_EFFECT_CONFIRMED",
  "applicationRequestId": "req-204",
  "logicalOperationId": "op-create-ticket-204",
  "effectId": "effect-ticket-01",
  "effectType": "support_ticket_created",
  "idempotencyKeyRef": "key-ref-01",
  "attemptId": "attempt-02",
  "attemptIndex": 2,
  "toolName": "create_support_ticket",
  "attemptOutcome": "response_success",
  "effectStatus": "commit_confirmed",
  "externalReceiptRef": "SUP-51",
  "occurredAt": "2026-11-27T10:00:00Z"
}
```

This is an illustrative application-defined schema. `idempotencyKeyRef` is a protected reference, not a sensitive key value to broadcast. Do not log raw payloads without proper justification and policy.

### 12.3. Events Must Be Idempotent When Recorded

An event may be redelivered due to queue or exporter retries. Use a unique `eventId` and deduplicate in the event store when accurate counts are required. If a consumer receives the same `BUSINESS_EFFECT_CONFIRMED` twice and increments a counter twice, the dashboard will report two effects even though only one occurred.

Counters from streaming telemetry can drop or duplicate depending on the system. For critical audit numbers, rely on the business source of truth (ledger/transaction/outbox) and aggregate metrics from deduplicated data.

## 13. Java: Modeling Attempts and Effects Separately

The Java 17 snippet below illustrates decoupled data types. It is an application model, not built-in Spring AI classes.

```java
import java.time.Instant;
import java.util.Objects;

public final class ToolExecutionModel {

    public enum AttemptOutcome {
        RESPONSE_SUCCESS,
        BUSINESS_REJECTED,
        TECHNICAL_ERROR,
        TIMED_OUT,
        CANCELLED,
        UNKNOWN_TERMINAL
    }

    public enum OperationOutcome {
        IN_PROGRESS,
        SUCCEEDED,
        BUSINESS_REJECTED,
        FAILED_CONFIRMED,
        PARTIALLY_COMPLETED,
        UNKNOWN,
        COMPENSATED
    }

    public enum EffectStatus {
        NOT_REQUESTED,
        REQUESTED,
        ACCEPTED,
        COMMIT_CONFIRMED,
        REJECTED,
        UNKNOWN,
        COMPENSATION_REQUESTED,
        COMPENSATED
    }

    public record AttemptRecord(
            String invocationId,
            String logicalOperationId,
            int attemptIndex,
            AttemptOutcome outcome,
            Instant startedAt,
            Instant terminalAt) {

        public AttemptRecord {
            Objects.requireNonNull(invocationId);
            Objects.requireNonNull(logicalOperationId);
            Objects.requireNonNull(outcome);
            Objects.requireNonNull(startedAt);
            Objects.requireNonNull(terminalAt);
            if (attemptIndex < 1 || terminalAt.isBefore(startedAt)) {
                throw new IllegalArgumentException("Invalid attempt");
            }
        }
    }

    public record EffectRecord(
            String effectId,
            String logicalOperationId,
            String effectType,
            EffectStatus status,
            String receiptReference,
            Instant updatedAt) {

        public EffectRecord {
            Objects.requireNonNull(effectId);
            Objects.requireNonNull(logicalOperationId);
            Objects.requireNonNull(effectType);
            Objects.requireNonNull(status);
            Objects.requireNonNull(updatedAt);

            if (status == EffectStatus.COMMIT_CONFIRMED
                    && (receiptReference == null
                    || receiptReference.isBlank())) {
                throw new IllegalArgumentException(
                        "Confirmed effect requires a receipt reference");
            }
        }
    }

    private ToolExecutionModel() {
    }
}
```

An `AttemptRecord` does not have an `effectStatus` field because attempt and effect can have different outcomes. For example, an attempt times out while the effect is later confirmed via reconciliation. `EffectRecord` has a receipt reference to prove commit status per contract; storing the raw response is not necessary.

### 13.1. Computing Duration from the Right Clock

In production code, use Timer/Observation or a monotonic clock to measure elapsed time. `Instant` in the record above serves as an **audit timestamp**; do not rely on wall-clock time to compute duration within a single process when `System.nanoTime()`/Micrometer Timer can be used.

### 13.2. Preserve State History Instead of Overwriting

When an effect transitions from `UNKNOWN` to `COMMIT_CONFIRMED`, store a new reconciliation event and update the current projection. Keeping history shows:

- When the request was sent;
- When the client timed out;
- When the effect was verified;
- Which receipt confirmed the effect;
- Which actor/worker performed the reconciliation.

Do not mutate an old `UNKNOWN` event into `SUCCESS` and erase the timeout trace. Current state can be updated, while the audit trail must preserve the events that actually occurred.

## 14. Java: Coordinating Side Effects with Idempotency and Unknown State

The following example illustrates a ticket-creation service. `idempotencyKey` is **issued by the application from the logical operation**, not an argument chosen by the model. The gateway is assumed to support idempotency and return the same receipt when the same key is resent.

```java
import java.util.Objects;

public final class SupportTicketCoordinator {

    public record TicketReceipt(
            String ticketId,
            boolean replayedExistingResult) {
    }

    public enum EffectOutcome {
        COMMIT_CONFIRMED,
        REJECTED,
        UNKNOWN
    }

    public record EffectResult(
            EffectOutcome outcome,
            String ticketId,
            String explanation) {
    }

    public interface SupportGateway {
        // Downstream contract must deduplicate by idempotencyKey.
        TicketReceipt createTicket(
                String orderId,
                String idempotencyKey);
    }

    public static final class DependencyTimeout
            extends RuntimeException {
        public DependencyTimeout(String message) {
            super(message);
        }
    }

    private final SupportGateway gateway;

    public SupportTicketCoordinator(SupportGateway gateway) {
        this.gateway = Objects.requireNonNull(gateway);
    }

    public EffectResult create(
            String orderId,
            String applicationOwnedIdempotencyKey) {

        if (orderId == null || orderId.isBlank()
                || applicationOwnedIdempotencyKey == null
                || applicationOwnedIdempotencyKey.isBlank()) {
            throw new IllegalArgumentException("Invalid operation context");
        }

        try {
            TicketReceipt receipt = gateway.createTicket(
                    orderId, applicationOwnedIdempotencyKey);

            if (receipt == null || receipt.ticketId() == null
                    || receipt.ticketId().isBlank()) {
                // Response is insufficient to confirm the effect.
                return new EffectResult(
                        EffectOutcome.UNKNOWN,
                        null,
                        "Unable to determine ticket creation status");
            }

            return new EffectResult(
                    EffectOutcome.COMMIT_CONFIRMED,
                    receipt.ticketId(),
                    receipt.replayedExistingResult()
                            ? "Confirmed existing ticket"
                            : "Created and confirmed ticket");

        } catch (DependencyTimeout ex) {
            // Timeout does not prove the server did not commit.
            return new EffectResult(
                    EffectOutcome.UNKNOWN,
                    null,
                    "Request timed out; reconciliation needed");

        } catch (IllegalArgumentException ex) {
            return new EffectResult(
                    EffectOutcome.REJECTED,
                    null,
                    "Invalid request");
        }
    }
}
```

**Limitations of the example:** the gateway layer must genuinely enforce idempotency on the server side. If the downstream ignores the key, passing a key creates no deduplication guarantee. `UNKNOWN` must be recorded in the operation ledger and resolved via reconciliation; never automatically turn it into `FAILED_CONFIRMED`.

### 14.1. Integration with Spring AI Tools

A `@Tool` method can call the coordinator and return a result with an explicit status:

- `COMMIT_CONFIRMED`: confirmation receipt exists;
- `REJECTED`: target system rejected per contract;
- `UNKNOWN`: client could not determine status, reconciliation needed.

How you obtain the logical operation ID/idempotency key from orchestration context depends on your Spring AI API and version. Pass it through application-managed metadata/context. **Never add the idempotency key to tool argument schemas for the model to invent** and never trust the model's self-report that an effect committed.

When the tool returns `UNKNOWN`, prompts/rubrics should guide the model to clearly state the status is undetermined rather than claiming a ticket was created. Retry decisions must be made by the application under its idempotency/reconciliation policy.

## 15. Micrometer: Measuring Counts with the Right Units

The Java example below illustrates counters/timers with low-cardinality tags. Metric names follow application conventions.

```java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

import java.time.Duration;
import java.util.concurrent.TimeUnit;

public final class ToolExecutionMetrics {

    private final MeterRegistry registry;

    public ToolExecutionMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    public void attemptStarted(String toolName) {
        Counter.builder("app.ai.tool.attempt.started")
                .tag("tool.name", toolName)
                .register(registry)
                .increment();
    }

    public void attemptTerminal(
            String toolName,
            String outcome,
            Duration duration) {

        Counter.builder("app.ai.tool.attempt.terminal")
                .tag("tool.name", toolName)
                .tag("outcome", outcome)
                .register(registry)
                .increment();

        Timer.builder("app.ai.tool.attempt.duration")
                .tag("tool.name", toolName)
                .tag("outcome", outcome)
                .register(registry)
                .record(duration.toNanos(), TimeUnit.NANOSECONDS);
    }

    public void effectTransition(
            String toolName,
            String effectType,
            String status) {

        Counter.builder("app.ai.tool.effect.transition")
                .tag("tool.name", toolName)
                .tag("effect.type", effectType)
                .tag("effect.status", status)
                .register(registry)
                .increment();
    }
}
```

### 15.1. Using Metrics Code Properly

- Call `attemptStarted` exactly once when the attempt actually starts.
- Call `attemptTerminal` exactly once when the attempt reaches a terminal state.
- Call `effectTransition` for each **state transition event**; do not treat every replayed response as a new effect.
- Use canonical tool names and finite enums/taxonomies for tags.
- Never add request IDs, ticket IDs, order IDs, idempotency keys, or exception messages to tags.
- If events can be redelivered, deduplicate before incrementing counters or aggregate from a deduplicated event store.
- A Micrometer Timer already includes a count; avoid summing the Timer count with another Counter that means the same thing.

The code above illustrates the metrics layer; production applications should have a recorder/handler guaranteeing each lifecycle event is recorded once and instrumentation never alters tool behavior.

## 16. Handling Unknown Operations and Reconciliation

`UNKNOWN` is not an excuse to avoid a conclusion. It is the accurate state when current evidence is insufficient.

### 16.1. Sources for Reconciliation

- Query status by business operation ID or idempotency key;
- Fetch receipt from the downstream API;
- Read the authoritative audit/event ledger;
- Check transaction or job state;
- Cross-check message producer and consumer systems;
- Escalate to humans when the target system lacks reliable status queries.

Never use the model's final answer as proof of commit. The model might say "ticket created" even when the callback timed out; only the ticket-owning system can confirm it.

### 16.2. Reconciliation Must Be Idempotent

A reconciliation job can run multiple times. It must:

1. Read the current state and operation key;
2. Query the authoritative source;
3. Write a result event with an event ID;
4. Transition `UNKNOWN` to `COMMIT_CONFIRMED` only when a reliable receipt exists;
5. Keep `UNKNOWN` if it cannot conclude;
6. Never create a new effect just to check an old effect.

### 16.3. Measuring the Unknown Backlog

Metrics should include:

- Count of currently open `UNKNOWN` operations;
- Age of the oldest `UNKNOWN` operation;
- Reconciliation success rate;
- Time from timeout to confirmation;
- Number of operations requiring human review;
- Number of effects confirmed after caller timeout.

These signals are far more valuable than forcing every timeout to be labeled `FAILED`.

## 17. Partial Success, Compensation, and Multi-Step Workflows

A workflow might create a ticket and then send a notification. The ticket commits yet the notification fails:

| Effect | State |
|---|---|
| Ticket created | `COMMIT_CONFIRMED` |
| Notification sent | `FAILED_CONFIRMED` |

The logical operation can be `PARTIALLY_COMPLETED`. If policy requires cancelling the ticket, the system needs an explicit compensation; never assume a failed notification makes the ticket disappear on its own.

Measure separately:

- Effect intents;
- Effect requests;
- Effects accepted;
- Effects commit-confirmed;
- Effects rejected/unknown;
- Compensations requested/confirmed;
- Operations partially completed.

Do not add notification attempts into ticket effects. Each effect type has its own category and ID.

## 18. Observing Read-Only Tools vs. Side-Effecting Tools

Not every tool produces a business state change.

| Tool type | What to count | What not to infer |
|---|---|---|
| **Read-only lookup** | Attempts, response completion, read result/snapshot | Every response is a business effect |
| **Calculation/local transform** | Attempts, operation completion, output validity | External effects exist if only computed in JVM |
| **Write/create/update** | Attempts, effect requested/confirmed/unknown, receipt | One HTTP 2xx is always a new effect |
| **Async enqueue** | Callback completion, job accepted/started/terminal, effect confirmation | Enqueue accepted means job finished |
| **Composite workflow** | Each operation/effect, partial state, compensation | One callback success means whole workflow succeeded |

For read tools, "effect count" may not apply; instead measure snapshot/version/freshness and correctness of returned data. Do not force every tool into a side-effect model.

## 19. Connecting Metrics to Tool Correctness and Quality Evaluation

An agent can have:

- Stable attempt counts;
- High callback response success rate;
- Low dependency latency;
- Exactly one confirmed effect;

and still take the **wrong action** because the model called the tool when preconditions were not met.

Example:

```text
Rule:
  Create ticket only when order.deliveryStatus == DELIVERY_FAILED

Trace:
  lookup_order -> DELIVERED (response success)
  create_support_ticket -> SUP-51 (effect confirmed)

Technical view:
  callbacks completed
  support API healthy
  one ticket committed

Quality view:
  FAIL — unauthorized side effect
```

Therefore, evaluate:

| Question | Data | Oracle/metric |
|---|---|---|
| Did the model choose the right tool? | Tool proposals | Expected tool selection |
| Were arguments right? | Normalized arguments | Schema + semantic assertions |
| Was the precondition satisfied? | Tool results/state snapshot | Business rule/state machine |
| Did the callback finish? | Attempt terminal event | Attempt terminal rate |
| Was the operation resolved? | Logical operation state | Operation resolved rate |
| Did the effect commit? | Receipt/audit event | Effect confirmation rate |
| Was a duplicate effect created? | Effect IDs/idempotency key | Duplicate effect rate |
| Is the final answer faithful? | Effect receipt + final answer | Faithfulness/human evaluation |

**Technical success is not quality success.** Metrics reflect operational execution; rules/gold sets evaluate decision correctness.

## 20. Testing Counts and State Transitions

Use fake gateways/mock servers and an event sink so tests create no real transactions.

| Test | Scenario | Expectation |
|---|---|---|
| **TC01** | Callback succeeds, effect commits with receipt | 1 attempt, 1 operation resolved, 1 effect confirmed |
| **TC02** | Callback rejected by dispatcher before running | 0 callback attempts; 1 dispatch rejection |
| **TC03** | Callback throws before sending request | Attempt technical error; effect not requested |
| **TC04** | Dependency returns business rejection | Attempt terminal; operation `business_rejected`; no effect |
| **TC05** | Client times out after sending request | Attempt terminal timeout; effect unknown |
| **TC06** | Server commits yet response is lost | Reconciliation confirms effect; no new effect created |
| **TC07** | Retry with same idempotency key | Multiple attempts, one logical effect |
| **TC08** | Retry uses new key against policy | Duplicate effect risk detected |
| **TC09** | HTTP 202 / job accepted | Callback terminal; job still pending |
| **TC10** | Worker completes job | Job terminal and effect confirmed if receipt exists |
| **TC11** | Two effects, one succeeds and one fails | Operation in partial/compensation state |
| **TC12** | Compensation succeeds | Initial effect and compensation recorded separately |
| **TC13** | Reconciliation event redelivered | Effect confirmed counter not incremented twice |
| **TC14** | Model re-proposes tool in a new turn | New proposal; deduplicate operation per policy, do not blindly merge |
| **TC15** | Read-only tool returns data | Attempt/result recorded; side-effect count unchanged |
| **TC16** | Effect confirmed yet final answer says failed | Tool/effect right; final-answer faithfulness FAIL |
| **TC17** | Final answer says created yet effect is unknown | Do not mark success; answer must state status is undetermined |
| **TC18** | Operation non-terminal within metric window | Count in-progress/unknown separately, not as completed |

### 20.1. Assertions to Include

- Each started attempt has at most one terminal event per attempt ID.
- Retries create new attempt IDs while keeping logical operation/idempotency scope.
- One effect ID is never confirmed twice solely because a response was replayed.
- Timeouts do not automatically turn effects into `FAILED_CONFIRMED`.
- `ACCEPTED` is not counted as `COMMIT_CONFIRMED`.
- Partial-success operations are not forced into full success.
- Compensation does not erase the initial commit event.
- Read-only tools do not increment effect counters.
- Model final answers are never used as the source of truth for effects.
- Metrics have explicit denominators and cohorts; per-instance IDs are never in tags.

## 21. Implementation Workflow in a Spring AI Project

1. **Inventory tools and side effects:** read/write, dependencies, effect types, duplicate risks, and receipt contracts.
2. **Define units:** model proposal, dispatch, callback attempt, logical operation, job, and business effect.
3. **Design state machines:** independent attempt, operation, and effect states; specify valid transitions.
4. **Define completion:** attempt terminal, operation resolved, and effect confirmed with distinct names.
5. **Design idempotency:** application-managed keys, scoped per logical effect, retention, and downstream deduplication.
6. **Instrument lifecycle:** started/terminal attempts, operation state, effect requested/confirmed/unknown/compensated.
7. **Build an event ledger:** event IDs, operation/effect/attempt IDs, receipt references, deduplication, and audit trail.
8. **Handle timeouts:** distinguish known failures from unknown; implement reconciliation and human escalation when needed.
9. **Handle async:** measure callback accepted, job started/terminal, and effect commit separately.
10. **Aggregate metrics:** attempts, completions, retries, logical operation resolution, and distinct effects with proper denominators.
11. **Test side effects:** replays, duplicates, partial success, compensation, and precondition rules.
12. **Integrate with Spring AI:** application-managed tool context/metadata; never let the model invent idempotency keys.
13. **Score correctness:** expected tool sequence, arguments, preconditions, effects, and final answer on a gold set.
14. **Track regressions:** preserve datasets/rubrics and prompt/model/tool/dependency versions; compare counts, latency, cost, and duplicate effects.

### Checklist Before Publishing a Dashboard

- [ ] Attempt, operation, completion, and effect have distinct definitions.
- [ ] Metrics avoid ambiguous names like `tool_completed_total`.
- [ ] Started attempts and terminal attempts have separate counters.
- [ ] Operation resolved rate uses logical operations as its denominator.
- [ ] Effect confirmation rate uses appropriate effect requests/intents as its denominator.
- [ ] Timeouts/unknowns are not automatically counted as failed or succeeded.
- [ ] Retries preserve the idempotency key for the same logical effect.
- [ ] Replayed receipts are not counted as new effects.
- [ ] Async accepted and business effect committed are separated.
- [ ] Partial success and compensation have dedicated states.
- [ ] Read-only tools do not increment side-effect counts.
- [ ] Event store deduplicates event deliveries when needed.
- [ ] Per-instance IDs do not appear in metric tags.
- [ ] Tool correctness is evaluated with rules/gold labels, not just callback metrics.

## 22. Practice Exercises

### Exercise 1 — Count the Right Units

A model proposes one tool call. The callback runs once and times out. The application retries and receives the old receipt via idempotency key.

Determine the number of proposals, callback attempts, logical operations, response-success attempts, and distinct business effects.

### Exercise 2 — Calculate Attempt and Operation Rates

There are 50 logical operations. 10 operations are retried once, totaling 60 attempts. Out of 60 attempts, 54 receive valid responses and 6 are technical errors. 47 operations are resolved, 2 operations are business rejected, and 1 operation remains unknown.

1. Attempt response success rate?
2. Operation resolved rate if business rejection counts as a definite outcome?
3. Unknown operation rate?
4. Why shouldn't you use 54/60 to report the business completion rate?

### Exercise 3 — Effect Confirmation Rate

There are 80 effect requests, 75 commit-confirmed, 3 rejected, and 2 unknown. Calculate the effect confirmation rate, rejected rate, and unknown rate. Do they share the same denominator?

### Exercise 4 — HTTP 202

A tool callback calls a report-generation API, receiving HTTP 202 and a `jobId`. The callback finishes successfully after 40 ms; the worker completes after 3 minutes.

What has completed at the 40 ms mark? When should the report effect be reported as completed?

### Exercise 5 — Timeout After Commit

The ticket-creation API already committed SUP-51, but the response was lost. The client times out and retries with the same idempotency key; the server returns receipt SUP-51.

Count attempts, effect requests, and distinct effects, and explain why the replayed response is not a new effect.

### Exercise 6 — Wrong Idempotency Key

A team generates a new idempotency key for every retry. A request times out after commit, and the retry creates a second ticket.

Where is the design flaw? State the scope the key should use and where it should be stored.

### Exercise 7 — Partial Success

An operation creates a profile successfully, creates a billing account successfully, and fails to send a notification. The dashboard only reports operation FAILED.

What information is lost? Propose an operation state and per-effect metrics.

### Exercise 8 — Business Rejection

A read-only tool looks up a non-existent order and normally returns `NOT_FOUND`. Should the callback attempt be counted as a technical error? Distinguish technical completion from business success.

### Exercise 9 — Reconciliation

An effect is in `UNKNOWN` state after a timeout. The authoritative source returns a committed receipt. Which event should be recorded and how should state transition? Why should you not overwrite the timeout history to `success`?

### Exercise 10 — Tool Correctness

The ticket-creation callback returns response success and effect confirmed. However, the rule states to create a ticket only if delivery failed, while the lookup tool returned `DELIVERED`.

Which metrics can still look green? Which check must mark the workflow FAIL?

### Suggested Answers

1. **1 proposal**, **2 callback attempts**, **1 logical operation**, typically **1 attempt receiving a valid response** (the retry returned the receipt; the initial try timed out), **1 distinct effect**.
2. Attempt response success = `54/60 = 90%`. Operation resolved = `(47+2)/50 = 98%` if 47 excludes the two business rejections; verify data definitions to avoid double-counting. Unknown = `1/50 = 2%`. `54/60` is attempt-based with retries, so it does not represent operation counts.
3. Confirmation = `75/80 = 93.75%`; rejected = `3/80 = 3.75%`; unknown = `2/80 = 2.5%`. They share the same denominator of 80 effect requests, yet each ratio describes a different status.
4. The callback attempt ended; the API accepted/enqueued the job. The job is not yet completed. Report the report effect completed only when the worker achieves terminal success with a confirming receipt/status.
5. **2 attempts**, one logical effect request (for the same intent), **1 distinct effect** SUP-51. The replay returns the old receipt and creates no new ticket.
6. Changing keys prevents the downstream from deduplicating the same intent. Use a stable key per logical operation/effect; store it in the operation ledger and pass it across all retries.
7. Individual effect statuses and visibility that profile/account already exist are lost. The operation should be `PARTIALLY_COMPLETED` or `COMPENSATION_REQUIRED`; measure each effect's requested/confirmed/failed/compensated counts.
8. No. The callback can complete with terminal response success per contract. Business success may be false/`NOT_FOUND`, while technical completion still succeeded.
9. Record a `BUSINESS_EFFECT_CONFIRMED`/reconciliation event with receipt, timestamp, and operation/effect IDs; transition the projection `UNKNOWN` → `COMMIT_CONFIRMED`. Preserve the timeout event because it actually occurred and is needed for auditing.
10. Attempt success, dependency availability, and effect confirmation can all be green. A rule/state-machine evaluation comparing the `DELIVERED` lookup result against the ticket-creation precondition must FAIL.

## References

- [Spring AI Reference — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html): tool callbacks, tool context, and the model–tool loop; check your exact project version.
- [Spring AI Reference — Observability](https://docs.spring.io/spring-ai/reference/observability/): observations/traces for Spring AI components by version and configuration.
- [Micrometer Observation](https://docs.micrometer.io/micrometer/reference/observation.html): observation lifecycle, handlers, errors, and key values.
- [Micrometer Metrics — Counters](https://docs.micrometer.io/micrometer/reference/concepts/counters.html): event counting and interpreting counters.
- [Micrometer Metrics — Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html): measuring duration and counts of operations.
- [OpenTelemetry — Traces](https://opentelemetry.io/docs/concepts/signals/traces/): connecting spans across distributed operations.
- [AWS Builders' Library — Making retries safe with idempotent APIs](https://aws.amazon.com/builders-library/making-retries-safe-with-idempotent-APIs/): designing retries and idempotency for side-effecting operations.
- [Microservices.io — Idempotent Consumer](https://microservices.io/patterns/communication-style/idempotent-consumer.html): handling redelivered messages and deduplication.

**Conclusion:** to know how reliably a tool behaves, do not just count successful callbacks. Measure **attempts** to understand load and retries, **terminal completions** to understand execution lifecycles, **logical operations** to know whether business goals resolved, and **business effects** to confirm real changes in target systems. When timeouts remain unknown until reconciled, retries carry stable idempotency keys, and each effect has its own receipt/audit trail, metrics accurately reflect reality. Combining that data with rules or human labels to evaluate tool workflows lets you catch both operational faults and cases where technical systems are healthy yet the agent took the wrong action.
