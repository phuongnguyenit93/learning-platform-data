# Partial Success When an Operation Spans Multiple Services

A business operation often passes through multiple services before completing. For example, creating an order may call an order service, reserve inventory, calculate shipping fees, collect payment, and emit an event to the shipping system. Each service may run independently, store its own data, and communicate over the network. Therefore, a user-level operation can succeed in some steps while failing or having an unknown outcome in others.

This is a partial success scenario. It creates an inconsistent distributed state: the order has been created, but inventory has not been reserved; payment has been collected, but the order service has not received confirmation; an event has been published, but the consumer has not updated its data. These situations cannot be resolved merely by checking the HTTP status of the last request. It is necessary to track state end-to-end, identify which steps have taken effect, which have not completed, which have an unknown outcome, and how to bring the system to a valid business state.

In reliability testing, the goal is to prove that the system handles an operation spanning multiple services properly when only part of it completes. This lesson covers how to model distributed flows, identify transaction states, design sagas and compensation, use idempotency/outbox/inbox, build a fault matrix, and reconcile data after failures.

## 1. Why Does Partial Success Occur?

In a monolithic system with a single transactional database, multiple updates can be committed or rolled back within the same transaction. When an operation is split across multiple services and datastores, a local transaction typically protects data within only one service. There is no default guarantee that all steps across different services will commit or roll back together.

A flow can fail midway because:

- A downstream service is unavailable or responds slowly.
- The request reaches the target service, but the response is lost on the return path.
- The client times out while the target service continues processing.
- The database commit succeeds, but publishing the event fails.
- The event is published, but the consumer does not receive it or fails while processing it.
- The consumer writes data successfully, but loses connection before acknowledging (ack).
- Retries create duplicate requests or duplicate side effects.
- One service has completed, but another service cannot perform compensation.
- Failover loses some unreplicated data.
- Schemas, policies, or business states between services are incompatible.

The key point is that a network error does not always indicate that the operation failed. If a caller sends a request, the server commits the data, and the response is lost, the caller only knows that it did not receive a result. The actual state may already be completed. This is an unknown outcome, which differs from an error that definitely occurred before the operation began.

## 2. Modeling an Operation Across Multiple Services

### 2.1. Example Order Creation Flow

An order flow may include:

1. The Order service creates an order in the `PENDING` state.
2. The Inventory service reserves the items.
3. The Payment service performs authorization or capture/charge according to policy.
4. The Order service transitions the order to `CONFIRMED`.
5. The `OrderConfirmed` event is emitted so the Shipping service creates a shipment order.
6. The Notification service sends a notification to the buyer.

Each step may reside in its own local transaction. A failure after step 3 can leave a `PENDING` order, reserved inventory, and authorized funds. If the system only returns a generic error, neither users nor operations systems know whether to continue, undo, or reconcile.

### 2.2. Transaction Boundaries

A database transaction usually protects atomicity within a single datastore. When an operation calls multiple services, each service may commit independently:

| Step | Service | Local Effect | Risk if a Later Step Fails |
|---|---|---|---|
| 1 | Order | Create `PENDING` order | Order may exist even without reserved inventory |
| 2 | Inventory | Create reservation | Inventory may remain reserved even if order is not confirmed |
| 3 | Payment | Authorize or charge | A payment obligation may already have occurred |
| 4 | Order | Transition to `CONFIRMED` | May fail to update even though payment succeeded |
| 5 | Event publisher | Publish `OrderConfirmed` | Consumer may not have received it |
| 6 | Shipping | Create shipment | Shipment order may be missing even though order is confirmed |

Each local transaction can succeed independently. End-to-end consistency must be built through orchestration protocols, events, retries, compensation, and reconciliation.

### 2.3. Distinguishing Technical State and Business State

HTTP 200 or a message ack only describes part of the technical outcome. Business state must reflect what actually happened to the order, payment, inventory, or user request.

For example:

- Payment API returning a timeout does not mean payment has not been executed.
- Consumer acking a message does not prove the business effect was durably persisted if the ack occurred out of order.
- Order service returning an error after creating an order may cause the client to resend and create duplicate orders if idempotency is missing.
- An event published twice does not necessarily cause an error if the consumer processes it idempotently, but it can cause duplicate side effects without deduplication.

Design and testing need explicit business states that can be queried and reconciled.

## 3. Outcome States to Model

A distributed operation should not have only two states, `SUCCESS` and `FAILED`. Depending on the domain, the following states may be needed:

| State | Meaning | Next Action |
|---|---|---|
| `RECEIVED` | The system has received the request | Validate and initialize the workflow |
| `IN_PROGRESS` | Steps are currently being executed | Track progress and deadline |
| `SUCCEEDED` | All required steps have reached completion | Return final result |
| `FAILED_BEFORE_EFFECT` | Failed before creating any business effect | Can retry if the request is still valid |
| `PARTIALLY_COMPLETED` | Some steps have created effects, while others have not completed | Continue, compensate, or investigate per policy |
| `COMPENSATING` | Compensation actions are currently running | Track the outcome of each compensation |
| `COMPENSATED` | Executed effects have been compensated according to business rules | Close the workflow with an undone outcome |
| `UNKNOWN` | One or more outcomes have not been determined | Query the authoritative source before retrying |
| `MANUAL_REVIEW` | Cannot safely make an automated decision | Escalate to an authorized operator |

Not every system needs these exact state names. What matters is defining enough states so that an in-flight or unknown-outcome operation is never mistaken for a complete failure.

### 3.1. State Must Have an Owner and Timestamps

Each workflow should have:

- A unique Workflow ID.
- A business key such as an order ID or payment reference.
- Overall state and per-step state.
- The service responsible for each step.
- Start, update, and deadline timestamps.
- Attempt number and correlation ID.
- Idempotency key or operation ID.
- Response outcome, error category, and unknown status if applicable.
- Compensation that has run, is running, or has failed.

If only the final state is stored in one service, other services may not know the workflow is mid-flight. Persisting state transition history or an event log helps investigate and recover after a restart.

## 4. Identifying Unknown Outcomes

### 4.1. Timeout Does Not Equal Rollback

Consider a payment charge request:

1. The Order service sends a charge request.
2. The Payment service receives it and sends a request to the payment gateway.
3. The payment gateway charges successfully.
4. The Payment service writes the success result to its database.
5. The response from the Payment service is lost.
6. The Order service times out and does not know whether the payment succeeded.

If the Order service sends a new charge request, the customer could be charged twice. If the Order service marks the payment as failed and ignores it, the order could remain in the wrong state even though the money was collected.

The accurate state is `UNKNOWN` until the payment status is queried using the same operation ID or idempotency key.

### 4.2. How to Handle Unknown Outcomes

A safe procedure:

1. Do not create a new operation immediately.
2. Query status by idempotency key, transaction ID, or provider reference.
3. If already completed, update the workflow according to the authoritative result.
4. If confirmed that no effect occurred, retry with the same operation identity per the contract.
5. If the provider cannot determine it, retain `UNKNOWN` and escalate to reconciliation or manual review.

Do not use a short timeout as proof that the target service has not committed. You must know the commit point, retry policy, and status lookup capability of the dependency.

## 5. Saga: Coordinating a Multi-Step Workflow

A Saga is a sequence of local transactions, where each transaction can trigger a compensating action if the workflow cannot proceed as planned. Sagas help manage business consistency in distributed systems without requiring a single database transaction spanning all services.

### 5.1. Choreography

In choreography, services react to events emitted by other services. There is no central coordinator controlling each step.

Example:

1. Order service emits `OrderCreated`.
2. Inventory service receives the event, reserves items, and emits `InventoryReserved`.
3. Payment service receives `InventoryReserved`, processes payment, and emits `PaymentAuthorized`.
4. Order service receives `PaymentAuthorized` and confirms the order.
5. Shipping service receives `OrderConfirmed` and creates a shipment.

Advantages:

- Services have low direct coupling to a coordinator.
- Event flows can scale along domain boundaries.
- Each service owns its own transactions and data.

Risks:

- Hard to see the entire workflow when events and subscriptions are scattered.
- Event loops or circular dependencies can be hard to detect.
- Retries and duplicate deliveries must be handled in every consumer.
- Hard to identify the owner when a step fails to emit the next event.
- Overall state may require a separate projection or process manager.

Testing choreography requires verifying that events are emitted properly, consumers process idempotently, workflows do not get stuck, and state can be reconstructed from events or a ledger.

### 5.2. Orchestration

In orchestration, a coordinator or workflow engine controls the sequence of steps. The coordinator sends commands, receives results, and decides the next step or compensation.

Example:

1. Coordinator requests creating an order.
2. Coordinator requests reserving inventory.
3. Coordinator requests authorizing payment.
4. Coordinator requests confirming the order.
5. Coordinator completes the workflow.

Advantages:

- A single place represents the workflow state.
- Easy to determine the next step and deadlines.
- Failures and compensations are clearly observable.

Risks:

- The coordinator becomes a critical dependency.
- Restarting the coordinator can lose progress if state is not durable.
- Retrying commands can cause duplicate side effects if target services are not idempotent.
- A centralized coordinator can become a bottleneck.

Testing orchestration requires restarting the coordinator between steps, recovering state, and verifying that steps are neither skipped nor unsafely repeated.

### 5.3. Choosing a Model

No single model fits all systems. Choose based on workflow complexity, number of services, observability, domain ownership, and coordination requirements. Whether using choreography or orchestration, you need workflow identity, durable state, idempotency, retry policy, and a procedure for handling unknown outcomes.

## 6. Compensation Is Not a Physical Rollback

A database rollback can revert an uncommitted transaction to its prior state. Compensation is a new business action intended to offset effects that have already occurred.

Examples:

- Inventory reserve succeeded; compensation is releasing the reservation.
- Payment authorization succeeded; compensation is voiding the authorization.
- Payment capture succeeded; compensation may be a refund, not deleting the charge transaction.
- Shipment created; compensation may be canceling the shipment if the carrier still allows it.
- Email sent; it usually cannot be recalled, only followed up with a correction notice.

Compensation does not always return the world to its initial state. A refund creates a new transaction; a shipment that has left the warehouse may not be cancelable. Therefore, compensation must be defined by business rules rather than assuming every step can be completely undone.

### 6.1. Compensation Can Fail

If the Payment service is failing, a refund request may fail. In that case, the workflow must not be marked `COMPENSATED`. You must record compensation as pending, retry within limits, monitor deadlines, and escalate to manual review when policy thresholds are exceeded.

### 6.2. Compensation Needs Idempotency

A compensation request can be sent multiple times due to timeouts or worker restarts. Use a stable compensation ID and idempotency key to prevent duplicate refunds or duplicate reservation releases.

### 6.3. Compensation Order

Typically, compensation runs in the reverse order of completed steps, but rules depend on business dependencies. For example, if a shipment was created after payment, you may need to cancel the shipment first before issuing a refund. Some compensations can run in parallel if they are independent; conditions and handling when one branch fails must be clearly defined.

## 7. Idempotency and Deduplication

Idempotency is the property that executing the same operation multiple times with the same identity does not duplicate the final business outcome. It is critical when the caller does not know whether a prior request was processed.

### 7.1. Idempotency Key

The caller generates a stable key for a business operation and resends the same key on retries. The target service stores the key alongside the operation result or state.

A design must specify:

- Uniqueness scope of the key: tenant, operation type, or system-wide.
- Retention period for keys and results.
- How concurrent requests with the same key are handled.
- What happens if the same key is sent with a different payload.
- How the key store is recovered after failover.
- How the cached result is returned for retry requests.

Do not generate a new key for each retry attempt. If each attempt uses a new key, the target service may treat them as independent operations.

### 7.2. Consumer-Side Deduplication

Message brokers can often redeliver messages. Consumers need to persist processed event IDs or message IDs alongside outcomes durably. Writing business data and marking the message as processed must be protected by a local transaction or an equivalent mechanism.

If a consumer acks before committing data, the message may be lost if the process crashes. If it commits data and then crashes before acking, the message may be redelivered. Deduplication ensures redelivery does not create duplicate side effects.

### 7.3. Idempotency Does Not Solve All Conflicts

Idempotency prevents repeating the same operation identity. It does not automatically resolve two different operations updating the same resource simultaneously, out-of-order events, or two services with conflicting business rules. Concurrency control, versioning, invariants, and reconciliation are also needed.

## 8. Transactional Outbox and Inbox

### 8.1. The Dual-Write Problem

A service often needs to write to a database and emit an event. If the database write succeeds but publishing the event fails, other services do not know the change occurred. If the event is published first and the database rolls back, consumers may receive an event for a change that does not exist.

This is the dual-write problem: two independent systems cannot be updated atomically by a standard local transaction.

### 8.2. Outbox Pattern

In the outbox pattern, the service writes business data and an outbox record within the same database transaction. A separate publisher reads the outbox and sends events to the broker. After publishing, the publisher marks or checkpoints the delivery state.

Benefits:

- Business data and the intent to publish the event are committed together.
- If the publisher stops, the event remains in the outbox to be resent.
- The publisher can recover after a restart.

Limitations:

- The publisher may send an event and crash before marking it as sent, leading to duplicate publishing.
- The outbox can grow unbounded if the publisher gets stuck.
- Ordering, retention, cleanup, and monitoring must be managed.

Therefore, consumers still need idempotency/deduplication. Outbox reduces the risk of event loss but does not by itself guarantee end-to-end exactly-once delivery.

### 8.3. Inbox Pattern

The inbox stores received or processed events on the consumer side. The consumer can check the event ID before applying business effects. Writing the inbox record and business data in the same local transaction makes duplicate deliveries safe to handle.

Testing needs to inject crashes at these points:

- After receiving the message but before writing to the inbox.
- After writing to the inbox but before updating business data.
- After updating business data but before acking.
- After acking but before committing, if the implementation has wrong ordering.

The goal is to prove that no received event is lost per the contract and no side effect is applied multiple times.

## 9. Eventual Consistency and Read-Your-Writes

In many systems, data is updated asynchronously. A service may have committed, while a read model or replica has not yet caught up. This is eventual consistency if the system converges once events are processed and errors stop occurring.

Questions to define:

- Must a user reading immediately after writing see the new data?
- Is a `PENDING` state acceptable for a period of time?
- What is the maximum convergence time?
- If an event is delayed or fails, what repair mechanism runs?
- When a service is unreachable, does the system return stale data or report unavailability?

Read-your-writes is the requirement that a user sees their own changes after writing within a defined scope. This can be implemented by reading from the primary, using a version token, or waiting for the projection to catch up. Strong consistency should not be claimed if the system actually only converges after some delay.

## 10. Building a Fault Matrix for Partial Success

A fault matrix lists potential failure points and expected post-failure states.

| Failure Point | Effect That May Have Occurred | State to Determine | Expected Action |
|---|---|---|---|
| Before Order commit | No order exists | `FAILED_BEFORE_EFFECT` | Can retry with the same request identity |
| After Order commit, before Inventory | `PENDING` order exists | `PARTIALLY_COMPLETED` | Resume workflow or cancel order per policy |
| Inventory commit, response lost | Reservation may have been created | `UNKNOWN` | Query reservation by operation ID |
| Payment charge succeeded, response lost | Funds may have been collected | `UNKNOWN` | Query provider reference before retry |
| Payment succeeded, Order update failed | Payment completed | `PARTIALLY_COMPLETED` | Resume Order update or compensate per policy |
| Database commit, event publish failed | Data changed, event not emitted | `PARTIALLY_COMPLETED` | Publisher resends from outbox |
| Event published, publisher crashed before checkpoint | Event may have been sent | `UNKNOWN` at publisher | Republish; consumer deduplicates |
| Consumer commit, ack lost | Effect already occurred | `UNKNOWN` at broker | Safe redelivery via inbox/idempotency |
| Compensation timeout | Compensation may have occurred | `UNKNOWN` | Query compensation status |
| Coordinator restart | Prior steps may have committed | `IN_PROGRESS`/`UNKNOWN` | Recover durable workflow state |

For each row, specify the authoritative data source and the check used to distinguish "did not occur" from "occurred but response was lost."

## 11. Designing End-to-End Tests

### 11.1. Preparing Data and Observability

Create test transactions with unique business keys, workflow IDs, idempotency keys, and event IDs. Record a baseline:

- Initial state in each service.
- Counts of reservations, payments, orders, and shipments.
- Outbox/inbox state.
- Queue depth, consumer offset, and retry count.
- Processing duration of each step.
- Business invariants.

Use correlation IDs across requests and events. Each service should log service name, operation, workflow ID, attempt, state, and timestamp. Do not include secrets or sensitive data in logs.

### 11.2. Injecting Faults at Every Boundary

Test each point individually:

1. Before the target service receives the request.
2. After the target service receives it, but before the transaction.
3. After commit, but before sending the response.
4. After publishing, but before checkpointing.
5. After consumer commit, but before ack.
6. During compensation.
7. When a coordinator or worker restarts.

You can use network fault injection, process termination in the test environment, proxy delays, broker pauses, or database failover. Document exactly where and when each fault is applied.

### 11.3. Verifying State in Each Service

After each fault:

- Query order status.
- Query reservation and release status.
- Query payment authorization/charge/refund.
- Inspect outbox/inbox and broker events.
- Inspect shipments or downstream side effects.
- Verify workflow state and attempt history.

Do not rely solely on the caller's response. The caller may time out while the target service has already committed.

### 11.4. Testing Retries and Restarts

Resend the same operation with the same idempotency key. Restart services or workers at chosen points. Verify:

- No duplicate orders are created.
- Inventory is not reserved twice.
- Payment is not charged twice.
- Events are safely republished.
- Consumers do not apply events twice.
- Workflows resume from durable state.
- Compensations do not run repeatedly causing side effects.

### 11.5. Final Reconciliation

After the workflow finishes, check:

- Every order has a valid final state.
- Payment and order statuses match.
- Reservations are held or released according to the outcome.
- No events are missing or processed twice.
- No workflows remain overdue in `IN_PROGRESS` or `UNKNOWN` without an owner.
- Outboxes, inboxes, retries, and DLQs are in valid states.
- Business invariants hold.

## 12. Measuring Distributed Workflow Reliability

In addition to per-service SLIs, measure outcomes at the workflow level:

| Metric | Meaning |
|---|---|
| Workflow completion rate | Percentage of workflows reaching a valid final state |
| Partial completion rate | Percentage of workflows stopping in a state with partial effects |
| Unknown outcome count | Number of workflows with one or more undetermined steps |
| Compensation success rate | Percentage of compensations completing per policy |
| Compensation duration | Time from start until compensation completes |
| Workflow age | Age of workflows without a final state |
| Step retry count | Number of retries per step |
| Duplicate suppression count | Number of times deduplication prevented duplicate side effects |
| Outbox lag | Delay from commit to publish |
| Consumer lag | Event processing delay at consumers |
| Reconciliation backlog | Number of transactions needing reconciliation |

Define the denominator clearly. For example, completion rate should be computed over workflows that have had sufficient time to finish or using time-to-completion analysis; do not exclude overdue workflows just because they have not finished.

Track completion time percentiles, not just averages. Some workflows may stay stuck for a long time due to dependencies or failing compensations.

## 13. Example: Ordering with Payment and Inventory

Suppose a user places an order for 2 items:

1. Order service creates order `ORD-501` in `PENDING` state.
2. Inventory service reserves 2 items and returns reservation `RES-501`.
3. Payment service sends a charge with idempotency key `PAY-501`.
4. The payment provider charges successfully, but the response back to Payment service times out.
5. Payment service records the provider result after querying the status back.
6. Order service transitions the order to `CONFIRMED`, and the outbox emits `OrderConfirmed`.

In another fault injection run, step 4 may time out and the provider cannot be queried immediately. The workflow must transition to `UNKNOWN`, keep the reservation for a reasonable duration, and not send a new charge using a different key. A reconciliation worker queries the provider by `PAY-501`:

- If the charge succeeded, the workflow continues to confirm the order.
- If the charge did not occur, the workflow can retry using the same idempotency key.
- If the provider cannot determine it, the workflow keeps a state requiring investigation; do not assume success or failure.

If after payment succeeds, the Order service cannot commit `CONFIRMED`, the system can continue retrying the order update step. If policy requires canceling the order, compensation can void the authorization or refund the charge depending on payment status. The inventory reservation is only released once it is clearly determined that the order will not proceed.

Tests must prove:

- One order ID does not create multiple orders upon retry.
- One payment key does not create multiple charges.
- Reservations are only held or released in accordance with workflow state.
- The `OrderConfirmed` event is published at least once and consumers handle it idempotently.
- Workflows do not close while an unknown outcome remains.
- Every compensation has an ID, state, and queryable result.

## 14. Common Design Mistakes

- **Treating timeout as definite failure:** the target service may have already committed.
- **Retrying with a new identity:** creates duplicate transactions or side effects.
- **Storing only the final state:** makes it impossible to reconstruct which steps completed.
- **No workflow timeout:** `PARTIALLY_COMPLETED` state persists indefinitely.
- **Treating compensation like rollback:** some effects cannot be completely reversed.
- **Non-idempotent compensation:** retrying a refund or release causes discrepancies.
- **Publishing events outside a transaction without an outbox:** database commits, but the event is lost.
- **Acking before durable persistence:** messages can be lost after a crash.
- **No consumer deduplication:** redelivery causes duplicate side effects.
- **No reconciliation:** unknown outcomes get forgotten.
- **Testing only individual services:** fails to detect inconsistent whole-workflow states.
- **Closing workflows too early:** leaving behind backlogs or pending compensations.
- **Not managing event ordering:** older states overwrite newer states.
- **Not monitoring workflow age:** stuck transactions go undetected.

## 15. Test Report Checklist

| Category | Verification Questions |
|---|---|
| Workflow | Are there workflow IDs, business keys, and per-step states? |
| Transaction boundary | Where does each service commit; what effects occurred before the fault? |
| Unknown outcome | Are timeouts queried against authoritative sources before retrying? |
| Saga | Are choreography/orchestration, timeouts, and termination conditions clear? |
| Compensation | Are compensating actions business-accurate, idempotent, and trackable? |
| Idempotency | Do retries with the same key return the previous result and avoid duplicate side effects? |
| Outbox/inbox | Are commit, publish, receive, apply, and ack safe across crashes? |
| Eventual consistency | Are convergence times and read-your-writes behavior defined? |
| Fault matrix | Were faults tested before/after commit, on response loss, publish, ack, and compensation? |
| Data correctness | Do order, payment, inventory, event, and shipment data match? |
| Observability | Can logs, traces, and metrics be correlated by workflow ID? |
| Recovery | Do overdue workflows, `UNKNOWN` states, retries, and reconciliation backlogs have owners? |

## 16. Conclusion Template

**Workflow scope:** [business domain, participating services, datastores, brokers, and dependencies].

**Fault points:** [service/step, pre- or post-commit, affected request/response/event].

**Observed states:** [per-service state and overall workflow state].

**Unknown outcomes:** [undetermined operations and authoritative sources queried].

**Retry/idempotency:** [keys, attempts, deduplication results, and side effects].

**Compensation:** [actions, order, status, duration, and results].

**Event consistency:** [outbox/inbox, publish, consumer lag, duplicates, and ordering].

**Reconciliation:** [business keys, transaction IDs, invariants, missing/duplicate data, and repairs].

**SLI/SLO:** [workflow completion, partial completion, unknown counts, and completion duration].

**Conclusion:** [pass/fail criteria, remaining open states, owners, and next steps].

## 17. Key Takeaways

When an operation spans multiple services, each service can commit independently, so a failure mid-flow can leave partial success. A timeout does not prove an operation did not occur; `FAILED_BEFORE_EFFECT` must be distinguished from `UNKNOWN`. Workflows must have durable state, stable identity, safe retries, and a way to look up outcomes.

Sagas coordinate local transactions; compensation performs a corrective business action rather than a physical rollback. Idempotency, outbox, and inbox make retries, publishing, and redeliveries safer, but reconciliation is still required. Testing must inject faults at every boundary—before/after commit, response, publish, ack, and compensation—and then reconcile data against authoritative sources. Only when every step has a clear state, side effects are not duplicated, and workflows reach valid business outcomes do we have evidence that the system handles partial success properly.
