# Asynchronous Flows, Tasks, and False Assumptions About Completion Time

> **Chapter:** Stability and Reliability  
> **Module:** VALIDATION_TESTING_FUNDAMENTALS — builds software testing foundations from distinguishing error, defect, and failure to verification, validation, test levels, and test types; designing test cases, preparing data and environments, choosing manual or automated testing, logging defects, and evaluating coverage based on risk.

## 1. Why Does a Success Response Not Mean the Work Is Done?

A customer books movie tickets. The application sends an order creation request. The API returns HTTP 202 and the message "Request accepted." The customer sees the screen change to "Processing." A few seconds later, a worker checks seats, calls the payment gateway, records the result, and issues the tickets.

If a test verifies only that the API returns 202, the team has proven only that the system accepted the request. The test has not proven:
- The task was durably persisted for processing.
- A worker picked up and executed the task.
- The payment succeeded.
- The order transitioned to the correct terminal state.
- Tickets were issued exactly once.
- Errors or retries did not create duplicate transactions.
- The user can observe the final state.

In asynchronous systems, an operation typically passes through multiple stages and may finish after the initial request has returned. **Accepted**, **enqueued**, **started**, and **business completion** are distinct milestones.

An **asynchronous task** is work accepted or initiated at one point in time whose execution and/or final result occurs independently of the initial request lifecycle. An **asynchronous workflow** is a sequence of steps, events, and state transitions executed by multiple components at different times.

Stability and reliability testing must verify the exact milestone promised by requirements, rather than inferring completion from an intermediate signal such as HTTP 202, a published message, a worker ACK, or a temporarily empty queue.

### Learning Objectives

After this lesson, learners can:
- Distinguish acceptance, enqueuing, claiming, starting, completion, and failure.
- Describe the lifecycle of asynchronous tasks and workflows.
- Test eventual consistency using bounded wait conditions.
- Design tests for retries, duplicate delivery, ordering, concurrency, and idempotency.
- Distinguish client timeouts from server-side task cancellation.
- Test cancellation, dead-lettering, replay, and recovery.
- Use correlation IDs, workflow IDs, and task states for observability.
- Build reliability evidence instead of checking only the initial response.

## 2. How Do Synchronous and Asynchronous Processing Differ?

In synchronous processing, the caller typically waits for the operation's result within the same request/response. In asynchronous processing, the caller receives an acknowledgment or reference ID while work continues in the background.

| Aspect | Synchronous Processing | Asynchronous Processing |
|---|---|---|
| Request lifecycle | Usually tied to main processing time. | Can finish before work completes. |
| Response | Returns the operation's result or error. | May confirm only acceptance. |
| Timing | Caller waits for processing. | Work may wait on queues, workers, or dependencies. |
| Observation | Response is usually the primary observation. | Must track task/workflow state and side effects. |
| Failure | Can return errors directly. | May occur after response, requiring status and notification mechanisms. |
| Retries | Caller may resend the request. | Brokers/workers/callers may retry at different layers. |

An asynchronous API typically returns:
- An acceptance status code per contract, such as HTTP 202.
- `taskId` or `workflowId`.
- A URL or mechanism to query status.
- Creation timestamp and tracking information.
- Guidance when the task fails or needs retry.

Not every HTTP 202 guarantees the message was durably stored. The contract must state what the system guarantees at response time.

## 3. Distinguishing Task Lifecycle Milestones

A common test design mistake is using the word "done" for several different states.

| Milestone | Meaning | Usable Evidence |
|---|---|---|
| **Received** | API or gateway received the request. | Request ID, response. |
| **Accepted** | System agreed to process per policy. | HTTP response, task ID. |
| **Persisted/Enqueued** | Work was saved or placed into a queue mechanism. | Task record/outbox/broker confirmation per contract. |
| **Claimed/Leased** | A worker acquired processing rights for the work. | Lease/claim record, worker trace. |
| **Started** | Processing logic began. | State transition, start event. |
| **Succeeded** | Task reached a successful terminal outcome as defined. | Terminal state, outputs, and invariants. |
| **Failed** | Task ended in failure or exhausted retries. | Error category, terminal state. |
| **Cancelled** | Task was canceled per published semantics. | Cancel state and side-effect verification. |
| **Dead-lettered** | Message moved to error-handling storage per policy. | DLQ record, reason, original message ID. |

Systems may use different state names. Tests must follow the product's state model.

### 3.1. ACK Does Not Automatically Mean Business Completion

In message brokers, ACK can mean a consumer received or processed a message per broker semantics. When ACK happens depends on consumer design:
- ACK after persisting the job to a database.
- ACK after completing business logic.
- ACK after forwarding the message to another queue.

Thus, an ACK does not automatically prove payment succeeded or tickets were issued. Determine precisely what an ACK confirms.

### 3.2. An Empty Queue Does Not Mean Every Workflow Is Complete

A queue can be empty while:
- Workers are currently processing claimed messages.
- Messages are waiting for scheduled retries.
- Work was moved to another queue.
- Messages were dead-lettered.
- Workflows are waiting on external callbacks.
- State was written to the database but the read model has not updated yet.

Never use queue depth == 0 as the sole oracle for business completion.

## 4. State Models and State Transitions

Every task type should have a clear state model. Example:

~~~text
ACCEPTED
   |
   v
QUEUED ---> CANCELLED
   |
   v
RUNNING
   | \
   |  \ transient failure
   |   v
   |  RETRY_WAIT ---> RUNNING
   |
   +----> SUCCEEDED
   |
   +----> FAILED
   |
   +----> CANCEL_REQUESTED ---> CANCELLED
   |
   +----> DEAD_LETTERED
~~~

This diagram is illustrative. A system may omit some states or include `PARTIALLY_COMPLETED`, `WAITING_FOR_EXTERNAL_RESULT`, `COMPENSATING`, and `COMPENSATED`.

### 4.1. Defining Valid State Transitions

For each transition, clarify:
- Who is allowed to trigger it?
- What are the preconditions?
- What side effects exist?
- Is the transition atomic?
- Is it repeatable?
- If the process crashes mid-way, how does the system recover?
- Which states are terminal?
- Can anything transition out of a terminal state?

For example, `SUCCEEDED` is normally terminal, yet a workflow may have post-processing or separate compensation tasks. Never assume one succeeded task means the entire business process is permanently finished if the contract includes follow-on steps.

### 4.2. Testing Invalid Transitions

Examples:
- `QUEUED` jumping directly to `SUCCEEDED` without processing results.
- `CANCELLED` moving back to `RUNNING` without a resume rule.
- `FAILED` being marked `SUCCEEDED` merely because a retry API returned 200.
- `SUCCEEDED` re-executing side effects when a duplicate message arrives.

Tests must verify both allowed and rejected transitions.

## 5. Eventual Consistency and Observation Timing

In distributed systems, data may be updated in one place before read models or other services observe the change. This is **eventual consistency**: if no new updates occur and the system continues operating as assumed, replicas/related states converge after some time.

Example:
1. Booking service writes the order to the database.
2. `BookingCreated` event is published.
3. Search/read model consumes the event and updates the order list.
4. UI queries the read model.

Right after step 1, querying the read model might not show the order yet. If requirements allow a short lag, an immediate assertion creates a false failure.

### 5.1. Define Consistency Requirements

Ask:
- Which data requires immediate consistency?
- Which data allows delayed updates?
- What is the maximum allowed lag?
- Which source must the caller read from?
- Is there a version/sequence to identify fresher data?
- What happens when events arrive late or out of order?

Never use the word "eventual" to excuse unbounded lag. Requirements must state measurable limits or operational criteria.

### 5.2. Assertions Should Wait on Meaningful Conditions

Instead of:
- Send request.
- Sleep 5 seconds.
- Read once.
- Conclude pass/fail.

Do:
- Send request and obtain task/workflow ID.
- Poll endpoint or observe events by ID.
- Stop when the expected terminal state appears.
- Fail early on terminal failure or when deadline expires.
- Record the last observed state.

Wait durations must be grounded in SLAs/test environments, not chosen arbitrarily.

## 6. Designing Oracles for Asynchronous Tasks

Oracles must distinguish individual milestones from final business outcomes.

Example for ticket booking:
- Initial response: request accepted with `taskId`.
- Intermediate state: task enqueued or running.
- Final outcome: order `PAID`, one logical payment, one ticket per booked seat.
- Failure: task carries an error code and leaves no unauthorized side effects.

### 6.1. Observation Layers

| Layer | What to Observe |
|---|---|
| API request/response | Request received, task ID, contract. |
| Task status | State, timestamps, attempt, error. |
| Queue/broker | Message published/consumed/acked per semantics. |
| Worker | Start, completion, retries, and exceptions. |
| Database | State transitions, records, and invariants. |
| External provider | Reference, callbacks, and sandbox state. |
| Event/read model | Events processed and data converged. |
| UI/notifications | User sees appropriate status and notifications. |

You do not need to query every layer in every test. Choose oracles strong enough for the risk without coupling tests unnecessarily to implementation details.

### 6.2. Do Not Treat Intermediate States as Final Expected Results

If the API returns `ACCEPTED`, that assertion proves only acceptance. Tests verifying ticket issuance must wait and verify terminal state plus ticket invariants.

## 7. Bounded Waits Instead of Fixed Sleeps

Fixed sleeps have two problems:
- Too short: tests fail even when workflows merely run slower than expected.
- Too long: tests waste time even when workflows finish early.

Use condition-based polling with deadlines and diagnostics.

~~~typescript
type TaskStatus =
  | "ACCEPTED"
  | "QUEUED"
  | "RUNNING"
  | "RETRY_WAIT"
  | "SUCCEEDED"
  | "FAILED"
  | "CANCELLED"
  | "DEAD_LETTERED";

async function waitForTerminalTask(
  taskId: string,
  readStatus: (id: string) => Promise<TaskStatus>,
  timeoutMs: number
): Promise<TaskStatus> {
  const deadline = Date.now() + timeoutMs;
  let lastStatus: TaskStatus = "ACCEPTED";

  while (Date.now() < deadline) {
    lastStatus = await readStatus(taskId);

    if (
      lastStatus === "SUCCEEDED" ||
      lastStatus === "FAILED" ||
      lastStatus === "CANCELLED" ||
      lastStatus === "DEAD_LETTERED"
    ) {
      return lastStatus;
    }

    await new Promise(resolve => setTimeout(resolve, 100));
  }

  throw new Error(
    "Task " + taskId + " did not reach terminal state within " +
    timeoutMs + "ms; last status=" + lastStatus
  );
}
~~~

This is illustrative pseudocode. In real tests:
- Base timeouts on SLAs and environments.
- Use backoff polling when avoiding excessive load.
- Use event subscriptions instead of polling when supported.
- Record last observation and correlation ID.
- Distinguish task failure from test harness timeout.

If time is a key dependency, inject a clock or use a controllable scheduler. Do not use a fake clock to conclude that production workers using real timers work properly; that requires appropriate integration tests.

## 8. Accepted, Timeouts, and Client Retries

A common misconception: "Client timed out means the server hasn't processed it." That is untrue in many scenarios.

Example:
1. Server receives request.
2. Server persists task.
3. Server starts processing.
4. Response is lost on the network.
5. Client times out and resends the request.

The server may already have accepted the first request. The second request risks creating a duplicate task or side effect without idempotency.

### 8.1. Types of Timeouts to Distinguish

- **Client request timeout:** client did not receive a response on time.
- **Queue wait timeout:** task waited too long without a worker claiming it.
- **Processing timeout:** worker ran longer than permitted.
- **Dependency timeout:** call to database/provider received no response.
- **Workflow deadline:** entire flow exceeded its business time limit.
- **Test timeout:** harness stopped waiting for results.

Each timeout has its own semantics and handling.

### 8.2. Testing Lost Responses

- Send request with idempotency key K.
- Simulate lost response after server acceptance.
- Resend with the same key K.
- Verify the system returns the same task/reference or equivalent result per contract.
- Verify only one business workflow exists.
- Verify side effects are not duplicated.

Do not generate a new request ID if the objective is retrying the same logical operation.

## 9. Retries and Backoff

Retries can recover from transient errors like network timeouts, rate limits, or unavailable dependencies. However, retrying is not always safe.

### 9.1. Error Classification

| Error Type | Example | Typical Handling |
|---|---|---|
| Transient | Network reset, temporary HTTP 503 | Bounded retry. |
| Throttling | HTTP 429, temporary quota | Respect `Retry-After`/backoff. |
| Permanent/business | Seat does not exist, invalid input | Do not retry automatically if data is unchanged. |
| Authentication/config | Wrong credentials, wrong endpoint | Stop and raise operational error. |
| Unknown | Unclassified error | Conservative policy, bounded retries, investigate. |

### 9.2. Exponential Backoff and Jitter

Backoff increases wait duration after each failure. Jitter adds variation so multiple workers do not retry at the exact same instant.

Illustrative example:
- Attempt 1: wait ~1 second.
- Attempt 2: wait ~2 seconds.
- Attempt 3: wait ~4 seconds.
- Subsequent attempts per configured cap.

These numbers are not universal defaults. Tests must verify:
- Maximum retry count.
- Wait intervals and total cap.
- Whether `Retry-After` is respected.
- Whether retries create duplicate side effects.
- Which state the task transitions to when retries are exhausted.
- Whether metrics/logs detect retry storms.

### 9.3. Retries Must Not Turn Business Errors into Infinite Loops

If a payment is declined for an invalid card, retrying the same request will not make it succeed. Distinguish recoverable errors from errors requiring input changes or user intervention.

## 10. Duplicate Delivery and Idempotency

Many queue systems provide at-least-once delivery semantics. Messages may be redelivered—for example, when a worker finishes processing yet crashes before sending ACK.

Never assume a message arrives exactly once.

**Idempotency** is the property that repeating the same logical operation causes no business-state changes beyond the intended outcome. It is crucial when clients retry or brokers redeliver messages.

### 10.1. Idempotency Keys and Event IDs

- Request ID: identifies one transport request attempt.
- Idempotency key: identifies one logical operation the client wants executed once.
- Event ID: identifies a specific event.
- Task ID: identifies a task/work item.
- Workflow ID: identifies the overall business flow.

These IDs may be linked, but are not automatically identical.

### 10.2. Testing Duplicates

For payment callbacks:
1. Send event `EVT-100`.
2. Verify payment and tickets are created per contract.
3. Resend exact event `EVT-100`.
4. Verify no second logical payment/ticket is created.
5. Check the duplicate response per contract.
6. Check audit/traces record the duplicate if required.

### 10.3. Outbox and Inbox Patterns

- **Transactional outbox:** write business changes and an outbox record in the same transaction; a publisher reads the outbox to emit events.
- **Inbox/deduplication:** consumers store processed event IDs or use unique constraints to avoid reprocessing logic.

A broker may provide exactly-once guarantees within specific features or transactions. That does not automatically guarantee all business side effects occur once across databases, payment providers, email, and other services. Business-boundary idempotency, deduplication, and integration checks remain necessary.

Tests must verify failure windows:
- Database commits yet publisher has not sent.
- Publisher sends event yet has not marked it published.
- Consumer processes yet crashes before ACK.
- Duplicate arrives while the first event is still processing.

Do not test only the single-message happy path.

## 11. Ordering, Concurrency, and Race Conditions

Messages can arrive out of order, or multiple workers can process concurrently. When business logic depends on order, the system must protect against corruption.

Examples:
- `PaymentSucceeded` arrives before `BookingCreated` in a read model.
- Two concurrent requests hold the same seat.
- Two workers process the same task due to lease expiry.
- Stale update event arrives after a newer event.
- Retry of an earlier step arrives after a later step.

### 11.1. Common Strategies

- Partition/key-based ordering.
- Version or sequence numbers.
- Optimistic concurrency.
- Time-bounded locks/leases.
- Conditional compare-and-set/state transitions.
- Idempotent consumers.
- Transactional updates and constraints.

### 11.2. Intentional Race Testing

- Use a barrier so multiple requests start nearly simultaneously.
- Use the same resource or same idempotency key depending on objective.
- Record execution/request/event IDs.
- Verify invariants after all tasks finish.
- Run multiple rounds in an appropriate environment.
- Never rely on sleep to create concurrency.

Example: two customers request to hold seat A12 concurrently. A valid outcome may be one succeeding and one rejected; the final invariant is that only one active hold exists. Do not assert which request wins if ordering is unspecified.

## 12. Timeouts, Leases, and Worker Crashes

Workers can crash mid-step. The system needs to know whether a running task is still actively owned.

### 12.1. Leases

A lease is a time-bounded processing right. A worker claims a task and holds the lease for an interval. If the worker dies and stops renewing, the lease expires so another worker can reclaim the task.

Tests must verify:
- Workers renew leases properly.
- Leases expire when a worker stops functioning.
- Stale workers cannot continue writing results after losing ownership.
- New workers can resume per semantics.
- Reclaimed tasks do not create duplicate side effects.

### 12.2. Crash Windows

Test crash points:
- Before persisting state.
- After persisting state but before calling dependencies.
- After side effect but before persisting result.
- After persisting result but before ACK.
- During event publication.
- During read-model updates.

Do not assume a worker executing multiple distributed steps behaves as one atomic transaction. Test recovery and compensation per design.

## 13. Cancellation Does Not Mean Deleting the Task

A user may click "Cancel Order" while a task is running. The system must define what cancellation means:
- Prevent the task from starting if still queued.
- Signal the worker to stop at a safe checkpoint.
- Mark cancel-requested while awaiting cleanup.
- Undo/compensate completed steps.
- Disallow cancellation past a point of no return.

### 13.1. Distinguishing States

- `CANCEL_REQUESTED`: cancellation request received.
- `CANCELLED`: system confirmed the task stopped per semantics.
- `COMPENSATING`: undoing side effects.
- `COMPENSATED`: compensation complete.
- `TOO_LATE`: cannot cancel per policy.

### 13.2. Testing Cancellation

- Cancel while task is queued.
- Cancel while worker is running.
- Cancel immediately before a side effect.
- Cancel after payment but before ticket issuance.
- Send duplicate cancel requests.
- Cancel an already completed task.
- Verify occurred side effects and required compensation.

Do not claim a task was canceled merely because the cancel endpoint returned 200/202. Verify terminal state and business outcomes per contract.

## 14. Failures, Dead-Lettering, and Replay

A task may fail after multiple retries. The system must preserve enough data for operations and investigation.

### 14.1. Dead-Letter Queues

A dead-letter queue (DLQ) typically holds messages unprocessable per policy—for instance, exceeding retry limits or hitting unrecoverable errors.

Verify:
- Is the message routed to the proper DLQ?
- Are original event ID and payload metadata preserved?
- Are error category/reason sufficient?
- Are secrets/PII protected?
- Are alerts/metrics emitted when DLQ grows?
- Is replay controlled by permissions and scope?

### 14.2. Safe Replay

Replay is not simply resending a message. Determine:
- Current workflow state.
- Which side effects have already occurred.
- Whether idempotency/deduplication is still active.
- Whether the payload remains valid against the current schema version.
- Whether compensation is needed before replay.
- Who is authorized to replay and whether it is audited.

Replay tests must prove no duplicate payments, orders, or tickets are created.

## 15. Observing Task Progress and State

Users and operators need to know where work stands. A status API might return:

~~~json
{
  "taskId": "TASK-204",
  "workflowId": "BOOKING-901",
  "status": "RUNNING",
  "attempt": 2,
  "createdAt": "2026-12-14T10:00:00Z",
  "startedAt": "2026-12-14T10:00:03Z",
  "updatedAt": "2026-12-14T10:00:08Z"
}
~~~

This example illustrates structure; actual fields depend on the contract.

### 15.1. Status APIs Should Return Needed Information

- Task/workflow ID.
- Current state.
- Created, started, updated, and completed timestamps.
- Attempt/retry count if public.
- Safe error code on failure.
- Result reference on success.
- How to continue, retry, or cancel if supported.

Never expose stack traces, secrets, or internal data not meant for callers.

### 15.2. Status Must Align with Business Reality

If a task reports `SUCCEEDED`, the promised result must be observable per contract. If status comes from an eventual read model, the API must document semantics or versions so callers know status may lag.

Never report `SUCCEEDED` before promised completion conditions are met.

## 16. Correlation IDs, Traces, and Logs

A workflow can traverse an API gateway, booking service, broker, worker, payment adapter, and notification service. Each component has its own logs.

To connect them:
- Use workflow ID across the business flow.
- Use task ID for work items.
- Use event ID for messages.
- Use correlation/trace IDs to link requests and spans.
- Log attempt numbers and worker identities.
- Log state transitions with clear clock sources.

### 16.1. Do Not Confuse IDs

One workflow can spawn multiple tasks and events. With only an initial request ID, locating retry events or external callbacks is hard. Define ID linkage in contracts/observability.

### 16.2. Logs Must Be Useful and Safe

- Log events/state transitions.
- Log classified errors and retry decisions.
- Log latency/queue wait/processing durations.
- Mask secrets and personal data.
- Use structured logging.
- Retain logs long enough for investigation and policy compliance.

## 17. Reliability Testing and Operational Metrics

Asynchronous tests must assess not only correctness but also completion within bounds.

Metrics may include:
- Queue wait time.
- Processing duration.
- End-to-end completion time.
- Retry rate.
- Failure rate.
- Dead-letter count.
- Age of oldest queued task.
- Duplicate delivery/deduplication count.
- Cancellation completion time.
- Recovery time after worker failure.

### 17.1. Distinguish Per-Step Latency from End-to-End Time

A fast worker still delivers a slow experience if tasks sit queued for 10 minutes. Measure separately:
- Time from accepted to enqueued.
- Wait time before claim.
- Processing duration.
- Wait time on dependencies/callbacks.
- Total time from accepted to terminal state.

### 17.2. SLOs and Thresholds

For example, operational requirements might state:
- 99% of ticket-booking tasks complete within 10 seconds at defined load.
- Failed tasks display error status within 2 seconds of terminal failure.
- Zero duplicate tickets under retries/replay.
- Overdue tasks trigger alerts.

These are examples only. Actual thresholds must be agreed upon by product/operations. Tests must record load, environment, sample size, and measurement method.

## 18. Test Strategy for Asynchronous Flows

A test portfolio should cover different layers:

| Test Type | Objective | Dependencies |
|---|---|---|
| Unit | State transitions, retry decisions, idempotency logic. | Fake clock/repository or stubs. |
| Component | Worker consumes messages and updates state. | Queue/DB test doubles or test containers. |
| Contract | Event schemas, status API, provider callbacks. | Contract fixtures/provider verification. |
| Integration | Broker, database, outbox/inbox, adapters. | Real dependencies in test environment. |
| End-to-end | Request through final business outcome. | Required services and sandbox. |
| Resilience/fault injection | Crashes, timeouts, duplicates, retries, unavailable dependencies. | Fault-controllable environment. |
| Performance | Queue lag, throughput, completion latency. | Load generators and representative infrastructure. |

Never use one E2E test to replace all other checks. Fast unit tests cover rules; integration tests verify broker/database semantics; E2E proves critical journeys; fault injection tests recovery.

## 19. Common Anti-Patterns

| Wrong Assumption or Practice | Why Hazardous | Better Practice |
|---|---|---|
| HTTP 202 means complete | 202 usually confirms only acceptance. | Check task/workflow terminal state. |
| Message published means consumer finished | Publish and consume are two milestones. | Observe consumer/outcome by correlation ID. |
| ACK means business complete | ACK semantics depend on ACK placement. | Determine ACK contract and check business state. |
| Empty queue means all tasks done | In-flight, delayed retries, or callback-waiting workflows exist. | Check task registry and terminal states. |
| Client timeout means server did nothing | Server may have committed before response dropped. | Retry with idempotency key and check duplicates. |
| Fixed sleep suffices for waiting | Unstable and slow. | Poll condition with deadline and diagnostics. |
| Retry every error | Causes retry storms and repeats business errors. | Classify transient/permanent, bound retries. |
| Messages arrive once | Brokers can redeliver. | Idempotent consumers and deduplication. |
| Cancel API returning 200 means canceled | May mean only cancel request accepted. | Wait for `CANCELLED`/`COMPENSATED` per contract. |
| Replaying DLQ is always safe | Past side effects may already exist. | Verify state, idempotency, and compensation before replay. |
| Mock worker proves real broker works | Mocks miss delivery/ack/rebalance. | Broker integration and resilience tests. |
| Status `SUCCEEDED` before output ready | Inconsistent state contract. | Publish success only when completion conditions hold. |

## 20. Comprehensive Example: Asynchronous Ticket-Booking Workflow

### 20.1. Business Flow

1. Client sends ticket-booking request with an idempotency key.
2. Booking API validates request and creates task/workflow.
3. System persists acceptance state and processing payload.
4. Worker claims task.
5. Worker verifies seats and creates hold.
6. Payment adapter requests payment.
7. Provider callback or result updates payment.
8. Worker issues tickets and updates order.
9. Status API returns `SUCCEEDED` with result reference.
10. Notification service sends confirmation.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant A as Booking API
    participant Q as Queue
    participant W as Worker
    participant P as Payment Provider
    participant D as Database
    C->>A: POST booking + idempotency key
    A->>D: Persist task / outbox
    A-->>C: 202 Accepted + taskId
    D->>Q: Publish booking event
    Q->>W: Deliver event
    W->>D: Claim task / create hold
    W->>P: Request payment
    P-->>W: Payment result/callback
    W->>D: Commit payment, order, ticket
    W-->>Q: ACK after configured processing boundary
    C->>A: GET task status
    A->>D: Read workflow state
    A-->>C: SUCCEEDED + result reference
~~~

The diagram illustrates one flow. Exact commit, ACK, callback, and publish points depend on architecture; tests must follow the implemented contract.

### 20.2. Core Test Cases

| ID | Scenario | Expected Result |
|---|---|---|
| ASYNC-01 | Valid request | Accepted, has task ID, and is queryable. |
| ASYNC-02 | Worker succeeds | Workflow reaches `SUCCEEDED`; order/payment/tickets correct. |
| ASYNC-03 | Slow worker | Status stays accurate; completes within defined deadline. |
| ASYNC-04 | Client timeout then retry same key | One logical workflow, no duplicate side effects. |
| ASYNC-05 | Duplicate message delivery | Consumer handles idempotently. |
| ASYNC-06 | Payment provider timeout | Retries per policy; no duplicate charge/ticket. |
| ASYNC-07 | Permanent business error | No infinite retry; task `FAILED` with safe error. |
| ASYNC-08 | Worker crash after side effect | Recovery creates no duplicate side effects. |
| ASYNC-09 | Cancel while queued | Task cancels per contract, executes no side effects. |
| ASYNC-10 | Cancel after payment succeeded | State/compensation reflects cancellability. |
| ASYNC-11 | Out-of-order events | Workflow preserves invariants or handles/rejects per policy. |
| ASYNC-12 | Replay from DLQ | No duplicate order/payment/tickets; audited. |

### 20.3. Key Assertions

- Initial response contains a valid task ID.
- Task is durably persisted per acceptance guarantee.
- Status transitions adhere to the state model.
- Workflow reports `SUCCEEDED` only when final conditions are met.
- Each idempotency key produces at most one logical business outcome.
- Payment/ticket counts match invariants.
- Retries/duplicates create no duplicate side effects.
- Task failures include error category and diagnostics.
- Cancellation/replay reflects side effects already executed.
- Correlation IDs link logs across components.

## 21. Practice Exercise

### Scenario

An API processes customer list imports. The API returns 202 with `taskId`. A worker reads the file, validates each row, saves valid records, and produces an error report for invalid rows. Clients occasionally time out and resend requests. Workers can restart mid-processing.

**Requirements:**
1. Identify Received, Accepted, Enqueued, Started, and terminal states.
2. Propose a state model for the import task.
3. Design a test for client retries with the same idempotency key.
4. Design a test for worker crash after saving partial data.
5. Define semantics of partial success.
6. Propose a retry policy for transient vs. permanent errors.
7. Define when a task moves to DLQ.
8. Propose a status API and correlation IDs.
9. List assertions proving import completion without duplicates.
10. Identify metrics to evaluate reliability.

### Suggested Solution

- Acceptance must return a task ID and guarantee task persistence per contract.
- State model can include `ACCEPTED`, `QUEUED`, `RUNNING`, `RETRY_WAIT`, `SUCCEEDED`, `PARTIALLY_COMPLETED`, `FAILED`, and `CANCELLED`.
- Retrying with the same key must return the same task or equivalent outcome, never creating a second logical import task.
- Workers need checkpoints or idempotent mechanisms to safely reprocess committed rows.
- Partial success must be defined: whether valid rows are retained or rolled back entirely.
- Invalid file errors are permanent; transient database/network errors can retry within limits.
- When retry policy is exhausted, messages move to DLQ with a reason.
- Status API should return task ID, state, attempt, timestamps, progress/result reference, and safe error code.
- Assertions check unique record count, accurate error report, terminal task state, and zero duplicate side effects.
- Metrics include queue wait, processing duration, completion latency, retry rate, failure rate, DLQ count, and duplicate count.

## 22. Checklist for Testing Asynchronous Flows and Tasks

**Contract and State Model**
- [ ] Are accepted, enqueued, started, and completed distinguished?
- [ ] Are valid state transitions and terminal states defined?
- [ ] Does ACK have clear semantics?
- [ ] Is the status/result API contract documented?
- [ ] Does eventual consistency have observable bounds?

**Reliability**
- [ ] Do retries distinguish transient vs. permanent errors?
- [ ] Are retry limits, backoff, and jitter appropriate?
- [ ] Do consumers handle duplicates/idempotency?
- [ ] Are ordering/concurrency/races tested?
- [ ] Do worker crashes and lease expiry have recovery?
- [ ] Are client timeouts distinguished from task timeouts?
- [ ] Do cancellation and compensation have clear semantics?
- [ ] Are DLQ and replay controlled?

**Tests and Observation**
- [ ] Do tests wait on bounded conditions instead of arbitrary sleeps?
- [ ] Do oracles verify terminal outcomes and business invariants?
- [ ] Are duplicate, retry, out-of-order, and partial failure cases tested?
- [ ] Are workflow/task/event/correlation IDs linked?
- [ ] Do logs/traces avoid exposing secrets or sensitive data?
- [ ] Do metrics measure queue wait and end-to-end completion?

**Conclusions**
- [ ] Is PASS recorded only when promised completion conditions hold?
- [ ] Are Fail/Blocked/Timeout distinguished?
- [ ] Is evidence sufficient to reproduce and pinpoint the failing step?
- [ ] Are test limitations and untested dependencies documented?

## 23. Key Takeaways

**An accepted request does not mean a workflow is complete.** Accepted, enqueued, claimed, started, ACK, succeeded, and failed are distinct milestones. Tests must identify what the product commits to at each milestone, track via task/workflow IDs, and report success only when final contract conditions hold.

Asynchronous flows must be tested for eventual consistency, timeouts, retries, duplicate delivery, idempotency, ordering, concurrency, worker crashes, cancellation, DLQs, and replay. Use bounded condition waits instead of arbitrary sleeps; distinguish client timeouts from task state; verify both state and side effects. Correlation IDs, traces, status APIs, and metrics connect steps into investigable evidence.

Before marking a test PASS, ask: **"Am I proving the request was received, the message was delivered, or the business work completed; and which final state and side effects prove it?"**
