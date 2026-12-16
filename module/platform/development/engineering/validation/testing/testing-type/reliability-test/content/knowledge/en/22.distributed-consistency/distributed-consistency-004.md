# Saga, Compensation, and When Compensation Steps Fail

In a multi-service system, a business operation typically crosses multiple databases and network boundaries. For example, placing an order may require reserving inventory, collecting payment, creating a shipping label, and sending a notification. Each service can complete its own local transaction, yet the entire sequence does not reside inside a single ACID transaction. If a step near the end fails, earlier steps may already have persisted data or created external effects.

A Saga is a way to structure a distributed business workflow as a sequence of local transactions that can progress independently. For each completed transaction, the system defines a corresponding compensating action to bring the business process to an acceptable state when the sequence cannot continue. Sagas help govern eventual consistency; they do not create an atomic rollback across all services.

This lesson focuses on modeling Sagas, designing compensating actions, and testing the scenario where a compensating action itself fails. This is a vital aspect of reliability testing: the system must maintain an explainable state, recover progress, and provide evidence that business invariants have been restored.

## Learning Objectives

After this lesson, you will be able to:

- Explain how local transactions, Sagas, and compensating actions differ.
- Determine execution order and compensation order based on business dependencies.
- Design durable states for running, compensating, and compensation-failed Sagas.
- Handle retries, timeouts, duplicate messages, and failures occurring after a service has committed.
- Construct fault injection scenarios to prove a Saga does not falsely report completion when a compensation step has not succeeded.
- Collect metrics and recovery evidence, including compensation completion duration, backlog age, and RTO/RPO compliance.

## 1. What Problem Does a Saga Solve?

Suppose the Order, Inventory, and Payment services use separate databases. A standard database transaction guarantees atomicity only within the resources it manages. If Order calls Inventory and then calls Payment, a network error can appear between any two calls. A timeout also does not reveal for certain whether the receiving service rolled back or committed and lost its response.

A Saga models the workflow as local transactions:

| Forward Step | Local Transaction | Typical Compensating Action |
|---|---|---|
| T1 | Create order in pending state | Cancel order or transition order to terminal non-continuable state |
| T2 | Reserve quantity in inventory | Release reserved stock |
| T3 | Collect payment | Refund payment or void payment authorization |
| T4 | Create shipping request | Cancel shipping request if carrier permits |

If T4 fails after T1, T2, and T3 have committed, the Saga executes the corresponding compensating actions according to dependency order, typically C3, C2, then C1. The final outcome may be a canceled order, stock returned to available inventory, and funds refunded. Because these operations execute across multiple independent transactions, there is a period during which the system is in an intermediate state.

A compensating action is a new business operation with its own meaning. It does not erase prior history and does not necessarily restore every exact previous value. For instance, an email already sent cannot be recalled; goods that already left the warehouse may require a return workflow; a settled payment may require a refund rather than deleting the transaction. Therefore, explicitly describe the target business state that the compensating action must reach.

## 2. Two Approaches to Coordinating a Saga

**Orchestration (centralized coordination):** an orchestrator persists the Saga state and decides the next step. Services execute commands and return results. The orchestrator knows which steps have committed, which are pending, and which compensations remain incomplete. This works well when workflows have many branches or require clear progress tracking.

**Choreography (event-driven coordination):** each service emits an event upon finishing its part; the next service reacts to that event. This reduces direct coupling to an orchestrator, though the business flow and global state can be harder to observe. Mechanisms are needed to correlate events, detect missing steps, and define who triggers compensating actions.

Regardless of the choice, the system needs a durable record of progress. Never rely solely on in-process memory of a running process: when a worker restarts, it must know which transactions the Saga has completed and which compensating actions still need to proceed.

## 3. Designing Safe Compensating Actions

### 3.1. Define Invariants and Target States

Before writing code, list testable business invariants. For the ordering example:

- A canceled order must never generate a new shipment.
- Reserved inventory quantities must be released exactly once, or clearly recorded as pending release.
- Total collected funds must reconcile against refunded amounts or pending refund states.
- A Saga must never carry the `COMPENSATED` state if any mandatory compensating action has not yet reached its outcome.

These invariants serve as test criteria. Checking only HTTP 200 or the state of a single service is insufficient; state must be reconciled across all participating services.

### 3.2. Compensate According to Dependencies

Usually, compensating actions run in reverse order of forward transactions. If T3 depends on T2, the system typically completes C3 before C2. Reverse order avoids releasing a resource that a later committed step still relies on.

This is a default rule, not a rigid formula for every business case. Independent compensating actions can run in parallel if the business model proves it safe. Document dependency relationships, conditions for parallel execution, and how outcomes are aggregated. Never blindly advance dependent compensation steps while an earlier required step is failing.

### 3.3. Idempotency and Handling Duplicate Requests

A compensation request can be resent due to timeouts, queue retries, or worker restarts. Hence, compensating actions need a stable idempotency key, typically combining `sagaId`, `stepId`, and action type. Resending the same request must return the recorded outcome or resume safely without producing a second business effect.

For example, `releaseReservation(sagaId, reservationId)` must ensure a reservation is released only once. If the first request committed but the response was lost, the second request must not add stock a second time.

Idempotency must be enforced where the effect is created, not just at the orchestrator. The orchestrator may send duplicates when uncertain about the prior call's result. The target service must retain keys and processing outcomes long enough to span expected retry windows and recovery durations.

### 3.4. Durable Progress Persistence

Every significant state transition must be persisted before the system relies on it to decide the next step. A minimal Saga record typically contains:

- `sagaId`, business type, and correlation ID for tracing.
- Overall state and state version.
- List of steps, commit results, compensation results, and attempt counts.
- Start timestamp, last updated timestamp, deadline, and latest error.
- Idempotency key or reference to deduplication records.

If using a transactional outbox, state updates and event inserts must commit within the same local transaction. Consumers should use an inbox or deduplication mechanism to handle at-least-once messages safely. Test both the case where commit succeeds but the process dies before emitting the message, and the case where a message is re-emitted after the consumer already processed it.

## 4. When Compensating Actions Also Fail

This scenario must be modeled from the beginning. For example, payment capture succeeded, shipment creation failed, and then the refund service becomes unreachable. The Saga cannot yet be considered rolled back or compensated. The funds may still be held or captured depending on the payment model.

Distinguish three outcomes:

1. **Compensation succeeded:** the target service confirms the compensating action reached the required business state.
2. **Compensation failed (retryable):** transient errors such as timeouts, rate limits, or intermittent dependency outages. The outcome may be unknown; query status or resend using an idempotency key.
3. **Compensation failed (requires intervention):** unrecoverable business errors, invalid data, exceeded retry policies, or external states requiring operator action.

Never interpret a timeout as a definite failure. The service may have committed the compensating action while the response never arrived. Before sending an action that risks duplicating effects, query by transaction ID or idempotency key, or resend under a verified idempotent contract.

### 4.1. Proposed State Model

State names may vary across systems, but incomplete progress must be clearly distinguished from recovered progress:

| State | Meaning | Next Behavior |
|---|---|---|
| `RUNNING` | Forward steps are executing | Execute next step when conditions are met |
| `COMPENSATING` | Saga has decided to compensate | Execute compensating actions in defined order |
| `COMPENSATION_PENDING` | At least one compensating action awaits retry or verification | Keep record, schedule retry, and monitor backlog age |
| `COMPENSATION_FAILED` | Compensation cannot auto-complete under current policy | Route to error queue or require intervention |
| `MANUAL_REVIEW` | Authorized operator needed to verify or execute business step | Record operator, decision, and evidence |
| `COMPENSATED` | All mandatory compensating actions reached target state | Close Saga and allow reconciliation to complete |
| `COMPLETED` | All forward steps completed | Close Saga as succeeded |

`COMPENSATION_PENDING` and `COMPENSATION_FAILED` are not success states. Transition to `COMPENSATED` only after verifying all required compensating actions. If a compensating action merely submits a refund request that still awaits payment gateway settlement, the state should reflect awaiting confirmation rather than claiming funds have returned to the account.

### 4.2. Retry and Escalation Policy

For transient failures, use bounded retries with exponential backoff and jitter so multiple Sagas do not stampede a recovering service simultaneously. Policy must specify:

- Which error classes are retried vs. verified or escalated.
- Attempt counts, wait intervals, maximum deadlines, and stop conditions.
- How to prevent two workers from concurrently running the same compensating action.
- How to store errors, verification outcomes, and next retry timestamps.
- Criteria for dead-letter queues or manual handling queues.

Do not retry indefinitely without backlog age limits and alerts. Conversely, do not escalate transient network errors to manual handling immediately if the system can recover automatically within SLO thresholds. Decisions must reflect business criticality, processing deadlines, and the impact of delayed compensation.

When intervention is needed, operational dashboards should display `sagaId`, compensation step, target service, attempt count, last error, involved amounts or resources, and allowed actions. Every manual action must record operator, timestamp, reason, and verification outcome in an audit log. Do not permit a "mark as compensated" button solely to silence alerts without evidence from the target system.

## 5. Reliability Testing for Sagas and Compensation

Testing must prove two things: the system preserves invariants while the Saga is unfinished, and the system converges to a valid business state once errors resolve. Inspect both orchestrator state and actual data across participating services.

### 5.1. Scenario Matrix

| Scenario | How to Induce Fault | What to Verify |
|---|---|---|
| Forward step fails before commit | Have service return error before writing data | Do not compensate uncommitted step; prior steps compensated in order |
| Commit succeeds, response lost | Let service commit then cut connection before returning | Orchestrator verifies outcome; retry creates no duplicate transaction |
| Compensation step times out | Have compensation service respond slower than caller timeout | Do not falsely conclude compensation failed; query or retry safely |
| Compensation commits, response lost | Target service persists compensation then drops response | Subsequent retry does not refund or release stock twice |
| Compensation service down | Refuse connections or make service unavailable for controlled window | Saga stays pending; bounded retries; alerts on backlog age |
| Consecutive compensation failures | Return transient errors past retry threshold | Transitions properly to failure or manual state; never reports `COMPENSATED` |
| Duplicate or out-of-order messages | Replay and reorder events | Deduplication, version checks, and valid state transitions |
| Worker restart | Stop worker after saving state but before next step | New worker recovers from durable record and resumes correct step |
| Two concurrent cancellations | Send two cancel commands for the same Saga | Only one effective compensation runs; final state is consistent |
| Partial compensation success | Some compensation steps succeed, one fails | Persist individual outcomes; do not repeat finished steps; resume only missing ones |

### 5.2. Example Scenario: Refund Failure

Suppose an order reserved stock and captured payment successfully. Creating the shipment fails, so the system begins compensating: refund payment, then release stock and update the order per business rules.

A test scenario can proceed as follows:

1. Create a test order with a fixed correlation ID; confirm T1, T2, and T3 committed.
2. Inject a fault into the shipping service so T4 fails controllably.
3. Cause the refund request to time out. For this run, configure the payment gateway not to process the request yet so the outcome truly remains pending.
4. Verify the Saga transitions to compensation pending; the record retains the capture transaction reference and the pending refund action.
5. Restore the payment service and let the worker retry. Verify only one effective refund transaction occurs, even if the request was sent multiple times.
6. Verify remaining compensation steps finish per dependencies, order status and inventory meet defined invariants, and only then does the Saga transition to `COMPENSATED`.
7. Reconcile logs, events, transaction records, and timing metrics to prove progress converged.

If the test environment needs to simulate the payment gateway completing the refund while the response is lost, create a separate variant: let the payment gateway commit the refund, then cut the connection. The retry must recognize the existing outcome and not issue a second refund.

Example criteria in Given/When/Then format:

```gherkin
Given a Saga that successfully captured payment and failed on shipment creation
And the refund service is temporarily unavailable
When the orchestrator starts the compensation workflow
Then the Saga must be in an observable compensation-pending or compensation-failed state
And the Saga must not transition to COMPENSATED
And the refund request must have a stable idempotency key

Given the refund service has recovered
When the worker resends the compensating action with the same idempotency key
Then there is only one effective refund transaction
And remaining compensation steps continue in dependency order
And the Saga transitions to COMPENSATED only after verifying all outcomes
```

### 5.3. Controlled Fault Injection

Fault injection must have clear scope and stop conditions. Prefer test environments or provider sandboxes, synthetic data, and accounts that do not execute real financial transactions. Faults can be injected at specific boundaries: before commit, after commit, before emitting events, upon receiving events, during compensating calls, or when workers persist progress.

Each test run must log fault configuration, start/end timestamps, Saga ID, affected step, and recovery conditions. Mark a test as passing only after verifying final data and state across all involved services, not merely from orchestrator logs.

## 6. SLIs, SLOs, and Recovery Evidence

Saga reliability should be measured by business outcomes and processing duration. Useful SLIs include:

- Ratio of Sagas completing successfully within the business deadline.
- Ratio of compensating actions completing successfully, distinguishing first attempt vs. post-retry.
- Duration from compensation decision until all compensating actions reach target states.
- Number of Sagas awaiting compensation, number exceeding age thresholds, and maximum backlog age.
- Number of duplicate executions blocked, compensation failures escalated to manual handling, and discrepancies found during reconciliation.
- Queue lag and time from dependency recovery until backlogged Sagas finish processing.

SLOs must align with business requirements. For example, an order type might require 99% of Sagas resolved within an agreed timeframe; a refund workflow may have its own deadline per customer commitments. Do not pick arbitrary thresholds: derive them from the impact of delayed compensation, dependency capacity, and service commitments.

When testing incident recovery, collect at least:

| Evidence | Usage |
|---|---|
| Saga records before and after incident | Identify last durably saved step and step to resume |
| Transaction logs at each service | Verify actual commits and compensations, detect duplicate effects |
| Outbox/inbox and queue state | Identify retained, replayed, or deduplicated events |
| Service recovery time and Saga convergence time | Measure recovery duration and backlog drain delay |
| Business invariant reconciliation | Prove money, stock, orders, and shipments are in compatible states |
| Manual action audit log | Trace decisions when automation could not complete |

**RTO** in this context can be measured from when the recovery procedure is triggered until the orchestrator and workers can safely resume processing, or until the business service reaches committed operational levels. Clearly specify the start point and end condition so measurements remain comparable.

**RPO** reflects the amount of acknowledged progress that could be lost after a failure. For Saga records and key state transitions, explicitly identify what data must be persisted durably before issuing the next command. After recovery, compare pre-failure acknowledged records against recovered records to spot lost steps or unemitted events. RPO targets vary by system; never assume every architecture has zero RPO.

A recovery test meets requirements when the system recovers within its defined RTO threshold, data loss does not exceed RPO, no duplicate business effects occur, and all affected Sagas eventually reach valid states. If a compensating action requires human handling, record the outcome as routed to controlled manual intervention rather than misreporting it as fully auto-recovered.

## 7. Common Design and Testing Mistakes

- **Treating compensation as rollback:** leads to false expectations that all effects can be erased. Model inverse business actions and realistic target states.
- **Marking a Saga finished immediately upon sending a compensation request:** sending a command does not prove the target service executed it. Confirm completion only with reliable outcomes.
- **Retrying without idempotency:** can refund twice, release stock multiple times, or create multiple cancellations.
- **Not persisting progress before calling services:** restarted workers cannot tell which steps committed.
- **Swallowing errors after exhausting retries:** leaves Sagas hanging without alerts or next steps.
- **Testing only on the orchestrator:** overall state may look right while target service data is already wrong. Reconcile authoritative data sources.
- **Not testing commit-succeeded-but-response-lost:** this is a common source of duplicate execution and wrong state conclusions.
- **Running parallel compensations without dependency analysis:** can produce invalid states or strip preconditions from another compensation step.

## 8. Practical Procedure

When designing or evaluating a Saga, follow this sequence:

1. Map out forward steps, persisted data, and external side effects of each step.
2. Define business invariants and target states upon success, upon compensation, and while compensation is incomplete.
3. Define compensating actions, dependency order, idempotency keys, and outcome verification criteria.
4. Design durable progress persistence, bounded retries, alerts, and escalation workflows.
5. Build a fault matrix covering pre-commit errors, post-commit errors, timeouts, duplicate messages, restarts, and failures of compensation steps themselves.
6. Run controlled tests; reconcile Saga state against data across all participating services.
7. Measure processing duration, backlog depth, compensation success rate, and recovery outcomes against SLOs and RTO/RPO.
8. Preserve sufficient evidence for others to reproduce and verify conclusions.

A reliable Saga is not a Saga that never encounters errors. It is a Saga that accurately knows what work has completed, retains what remains uncompensated, retries safely, routes unrecoverable cases to the right operators, and declares a final state only when backed by matching business evidence.
