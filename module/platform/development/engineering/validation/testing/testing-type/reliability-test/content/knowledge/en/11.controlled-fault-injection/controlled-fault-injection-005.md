# Triggering Faults at the Right Moment in a Business Flow

A fault injected into a system produces useful evidence only when it occurs at the exact state the scenario intends to test. The same database connection loss can yield very different outcomes depending on whether it occurs before writing an order, after writing the order but before publishing an event, or after the system has confirmed the transaction to the user. If you simply set a timer and inject a fault after a fixed number of seconds, the testing team has no idea where the business flow had progressed when the fault hit.

Reliability testing must tie fault injection to observable business events and states. This lesson covers how to select injection points within a flow, synchronize the orchestrator with processing milestones, verify that the fault hit the intended component, and validate the final transaction outcome. The goal is to build scenarios that are repeatable, tightly scoped, and backed by sufficient evidence to determine whether the system handled the failure as committed.

## 1. Why fault timing must be tied to the business flow

A business flow typically traverses multiple steps and components. For example, creating an order may involve request validation, inventory reservation, payment authorization, order persistence, event publishing, and sending notifications. A fault occurring at each step can leave a different state behind.

If a fault is injected too early, the test may only exercise input rejection. If it occurs too late, the transaction may already be complete, failing to test recovery behavior at the critical boundary. If it occurs mid-step, outcomes may depend on machine speed, thread scheduling, or network latency and become hard to reproduce.

Start with the business question: **which state needs to be verified when the fault occurs?** Then identify the event or condition proving the flow has reached that state.

Example with an order placement flow:

| Point in the flow | State required before fault injection | Risk to verify |
|---|---|---|
| Before reserving inventory | Valid request has been accepted | Do input or dependency failures leave the request partially processed? |
| After reserving inventory | Stock quantity is reserved for the order ID | Is the reservation released when the transaction fails? |
| After payment authorization | Payment provider confirmed authorization | Can double charging be avoided when the client retries? |
| After writing order, before publishing event | Order record committed, event publication not yet confirmed | Does the outbox or relay ensure the event is eventually published? |
| After publishing event, before client response | Broker accepted the event, client has not received a response | Does a retry create duplicate orders or events? |
| During compensation | A compensation step is executing | Can the saga resume or recover after an error? |

A good scenario does not just say "disconnect the database at second 10." It specifies: "once the order transitions to `PAYMENT_AUTHORIZED` and before `ORDER_COMMITTED`, cause the next write to the database to fail; then verify no half-completed order exists and a retry does not charge twice."

## 2. Modeling the flow with states and events

Before scripting a scenario, model the business flow as a state machine. Each state represents a meaningful business condition; each transition must have clear conditions and effects.

Simple example:

~~~text
RECEIVED
   |
   v
VALIDATED
   |
   v
INVENTORY_RESERVED
   |
   v
PAYMENT_AUTHORIZED
   |
   v
ORDER_COMMITTED
   |
   v
EVENT_PUBLISHED
   |
   v
COMPLETED
~~~

Real flows include failure branches, timeouts, retries, and compensation:

~~~text
PAYMENT_AUTHORIZED
   | order write succeeds
   v
ORDER_COMMITTED ------> EVENT_PENDING
   |                         |
   | error before commit     | temporary broker error
   v                         v
COMPENSATION_REQUIRED     RETRY_PENDING
   |                         |
   v                         v
INVENTORY_RELEASED        EVENT_PUBLISHED
   |
   v
FAILED_COMPENSATED
~~~

These state names are illustrative. When testing a real system, use the exact states and events published by the application or observable via logs, traces, event stores, or inspection APIs.

### Distinguishing technical state from business state

An HTTP 200 response, a transaction commit, or a message acknowledgement is a technical signal. They do not always equate to completion of the business flow.

For example, a broker acknowledging receipt of a message proves only that the broker accepted it under its acknowledgement semantics. The consumer may not have processed it yet. Similarly, an API returning 202 may merely indicate work was enqueued. Scenarios must define the exact target state and corresponding evidence source.

Build a mapping table:

| Business state | Observable event | Evidence source | Condition considered achieved |
|---|---|---|---|
| Inventory reserved | INVENTORY_RESERVED | Event store or inventory API | Reservation ID matches the order ID |
| Payment authorized | PAYMENT_AUTHORIZED | Payment sandbox or payment ledger | Authorization ID exists, no unintended capture |
| Order committed | ORDER_COMMITTED | Order API or database read model | Order ID exists with matching version |
| Event published | ORDER_EVENT_ACCEPTED | Broker acknowledgement and event log | Event ID accepted on the right topic/partition |
| Completed | ORDER_COMPLETED | Query API or read model | Final state and business invariants are valid |

If events are processed asynchronously, distinguish when the message was sent, when the broker received it, when the consumer began processing, and when the consumer finished. Do not use a single acknowledgement milestone to represent every step.

## 3. Selecting fault points by test hypothesis

A fault point should map to a verifiable hypothesis. A useful hypothesis structure includes:

- **Pre-fault state:** what condition the flow has already reached.
- **Point of impact:** which component, operation, or dependency fails.
- **Fault type:** timeout, connection reset, write rejection, latency, process crash, or message delivery failure.
- **Impact window:** how long the fault lasts or how many operations it affects.
- **Expected behavior:** how the system must retry, roll back, compensate, fail over, or which error it must return.
- **Invariant to preserve:** what must never break, such as no double charging.
- **Ending evidence:** final state, transactions, logs, traces, and recovery time.

Example:

> Once the flow records PAYMENT_AUTHORIZED but has not yet recorded ORDER_COMMITTED, fail the next order write once. The service must handle the uncertain outcome, create no duplicate order, never capture payment outside rules, and bring the inventory reservation to a valid state.

Another hypothesis:

> Once the consumer receives ORDER_CREATED but has not finished updating the read model, stop the consumer briefly. After restart, the consumer must reprocess the message safely without duplicating business effects and eventually converge the read model.

Prioritize points critical to consistency, transactions, durability, or recoverability. You do not need to inject faults at every line of code. Overly granular fault points can couple tightly to implementation details and break during refactoring, whereas points anchored to stable business events remain durable.

## 4. Using events as triggers instead of fixed sleeps

A simple yet brittle approach is starting the flow and waiting a fixed interval:

~~~text
start_order()
sleep(5 seconds)
inject_fault()
~~~

This assumes the business step always finishes within five seconds. On a slow machine, the flow may not have reached the target point; on a fast machine, it may have already passed it. Waiting a duration also never proves the state was reached.

Instead, the orchestrator should wait for a meaningful condition:

~~~text
run_id = create_test_run()
order_id = submit_order(run_id)

wait_until_event(
    name = "PAYMENT_AUTHORIZED",
    correlation_id = order_id,
    timeout = 30 seconds
)

assert_business_state(order_id, "PAYMENT_AUTHORIZED")
arm_fault(
    target = "order-database",
    operation = "next-order-write",
    mode = "connection-reset",
    count = 1
)

continue_workflow(order_id)
~~~

This example illustrates the concept, not a specific tool's API. The key principle is that the orchestrator arms or activates the fault only after receiving the exact event tied to the right transaction and confirming business state.

If the application does not emit internal events, use one of these alternatives:

- Poll a status API with rate limits and a timeout.
- Tail an event store or audit log.
- Use trace spans or metrics tagged with a correlation ID if that source is reliable enough.
- Add a test hook at a business boundary in the test environment.
- Use a barrier or callback controlled by the component under test.

Avoid querying arbitrary internal tables directly if doing so mutates state or bypasses business interfaces. If read-only database queries are needed for verification, mark them explicitly as supporting evidence.

## 5. Designing stable barriers and test hooks

A **barrier** is a synchronization point where part of a flow pauses until the orchestrator allows it to proceed. A **test hook** is an intentional interface enabling tests to observe or control a point in the flow.

A barrier can operate in this sequence:

1. The worker processing the transaction reaches the marked point.
2. The worker emits `ARRIVED_AT_BARRIER` with run ID, transaction ID, and barrier name.
3. The worker waits for a `RELEASE` signal or a safety timeout.
4. The orchestrator confirms the right transaction arrived at the barrier.
5. The orchestrator activates the fault and confirms it is effective.
6. The orchestrator sends `RELEASE` so the worker proceeds.
7. The system records the outcome and cleans up barrier state.

Barriers help test narrow windows—such as post-commit before publish, or post-receive before acknowledge. However, barriers alter timing and prolong lock holds. Use them only in test environments, with bounded timeouts and active monitoring.

Test hooks need these properties:

- Enabled only in authorized environments and run IDs.
- Stable names tied to business boundaries.
- Zero impact on business outcomes when inactive.
- Timeouts, cleanup states, and automatic release mechanisms.
- Audit logging of who or what triggered the hook.
- Inability for arbitrary requests to trigger faults on other transactions.
- Ability to disable cleanly once the test finishes.

A good hook describes a business milestone like `AFTER_PAYMENT_AUTHORIZED` or `BEFORE_ORDER_COMMIT`. Hooks tied to function indices or source line numbers become brittle as code evolves.

## 6. Binding the fault to the exact transaction

In systems handling concurrent transactions, waiting for "PAYMENT_AUTHORIZED" is insufficient if multiple orders are in flight. The fault could hit a different transaction.

Each test flow should carry dedicated correlation identifiers:

- Run ID: test execution identifier.
- Scenario ID: scenario identifier.
- Business transaction ID: order ID, transfer ID, or workflow ID.
- Correlation ID: links requests and events within the same flow.
- Fault ID: fault injection instance identifier.
- Attempt ID or idempotency key: distinguishes attempts and ensures safe retries.

The orchestrator must trigger only when all identifying conditions match. For example, the `PAYMENT_AUTHORIZED` event must match the expected order ID, run ID, and scenario ID. Relying on a generic event name risks firing a fault on an unrelated transaction.

Under multi-user workloads, use tagged test data that shares no identifiers with other traffic. If a fault rule affects all database connections, it can break out-of-scope transactions. Prefer fault rules narrowly scoped by request, connection, test tenant, or an isolated instance when tooling supports it.

## 7. Controlling the impact window and confirming the fault

Three distinct timestamps must be separated:

1. **Fault requested:** the orchestrator instructs the tool to apply the fault.
2. **Fault effective:** evidence confirms the fault is actually affecting the target component or operation.
3. **Fault removed:** the fault has been cleared and environment state verified back to normal.

A successful control command does not automatically prove `fault effective`. For example, the tool may return accepted while the rule fails to apply because the target is missing or the selector mismatched. Require confirmation from the injector or an independent path signal.

A fault rule should specify limits:

- Exact target and transaction matching criteria.
- Event- or barrier-driven start trigger.
- Maximum hit count or maximum duration.
- Auto-expiring timeout (TTL) where supported.
- Behavior if orchestrator heartbeat is lost.
- Removal method and cleanup verification.
- Emergency stop conditions.

If the goal is a single-hit fault, use a one-shot counter so it does not repeat on other transactions. If the goal is a sustained fault, define a clear impact window and termination criteria. Never leave unbounded faults active without an independent watchdog.

## 8. Example: injecting a fault between authorization and order commit

Suppose an order placement flow consists of:

1. Receive request and validate input.
2. Reserve inventory.
3. Send authorization request to the payment provider.
4. Persist the order to the database.
5. Publish `ORDER_CREATED` via an outbox.
6. Consumer updates the read model and sends notifications.

A critical risk is payment being authorized while the order write fails. The scenario must verify whether the system handles the intermediate state properly.

### Preparation

- Use a staging environment and payment sandbox.
- Generate a unique order ID and dedicated idempotency key.
- Record baseline inventory counts before the test.
- Confirm no order or payment capture exists yet for that ID.
- Enable event logs, traces, and transaction reconciliation tools.
- Define valid terminal states: order created once, or authorization voided/released per policy.

### Triggering the fault

~~~text
1. Submit order with unique order_id and idempotency_key.
2. Wait for PAYMENT_AUTHORIZED(order_id).
3. Verify authorization_id and current inventory reservation.
4. Arm one-shot database connection reset for the next order commit.
5. Verify fault rule is effective.
6. Release the workflow barrier.
7. Observe commit attempt, retry and compensation events.
8. Remove the fault and verify the database connection pool recovers.
~~~

### Verifying the outcome

Check these conditions:

- At most one valid order exists for the order ID.
- No duplicate payment capture occurred.
- Authorization is held or voided according to policy.
- Inventory reservation is retained for a valid order or released upon failure.
- The outbox contains no duplicate events causing business side effects.
- Retries do not create a second transaction.
- Final state is queryable and consistent across order, inventory, and payment ledger.
- Service returns within SLI/SLO after fault removal.

If the API returns a timeout, the client cannot tell whether the commit succeeded. The scenario should resubmit with the same idempotency key and verify the system returns the original transaction's result rather than creating a new order. This tests the indeterminate-outcome boundary.

## 9. Testing faults at transaction and message boundaries

Distributed systems frequently bridge database commits and message publishing. Key boundaries to consider:

| Trigger point | Simulatable faults | What to verify |
|---|---|---|
| Before database commit | Connection reset, timeout, process crash | No partial writes or corrupt data |
| After commit, before publish | Process stop or broker unavailable | Outbox/event relay replays the event |
| After broker accept, before client ack | Lost response or connection reset | Producer retry creates no unintended duplicate effects |
| After consumer receives, before processing | Stop consumer | Message is redelivered per broker semantics |
| After processing, before ack | Consumer crash | Safe, idempotent reprocessing |
| During read-model update | Database timeout | Retries converge without lost updates |
| During saga compensation step | Dependency failure | Compensation can resume or be recovered by operators |

Document the platform's message delivery semantics explicitly. At-most-once, at-least-once, and exactly-once (where offered within specific scopes) carry distinct guarantees. Never assume a broker guarantees end-to-end exactly-once business effects across multiple services.

With a transactional outbox, verify the business record and outbox row commit in the same transaction; then confirm the relay replays messages once the broker recovers. With idempotent consumers, reprocessing the same event ID must not duplicate effects. Scenarios should test duplicate messages, delayed messages, and event ordering where order matters.

## 10. Synchronizing multi-step sagas and compensation flows

A saga splits a long-running transaction into local transactions. When a step fails, the system executes compensation actions to bring state to a valid business outcome.

Money transfer example:

~~~text
TRANSFER_REQUESTED
   |
   v
DEBIT_SOURCE
   |
   v
CREDIT_DESTINATION
   |
   v
TRANSFER_COMPLETED
~~~

If `CREDIT_DESTINATION` fails after `DEBIT_SOURCE` succeeded, the system may run `REFUND_SOURCE` or an equivalent compensation step. Inject the fault after the debit step is confirmed and before the credit step completes to verify:

- The saga persists progress durably enough to resume after a process restart.
- Compensation executes exactly once in business terms.
- Retries do not repeatedly alter account balances.
- Transfer status never reports `COMPLETED` when only the debit succeeded.
- If compensation fails, the system exposes an intervention-needed state and supports recovery.

Not every action is cleanly reversible. Sending an email, pushing a notification, or calling an external API may produce irreversible effects. For those steps, design around idempotency, pending states, corrective actions, or manual handling procedures. Scenarios must verify actual business semantics rather than assuming rollback erases every trace.

## 11. Testing race conditions and order-dependent bugs

Some bugs surface only when two activities overlap closely—such as a timeout coinciding with a retry, failover occurring during a consumer acknowledgement, or a cancellation arriving just after task commit.

To test race conditions, create controlled synchronization points instead of hoping two threads collide by chance. Use barriers on both flows, orchestrate release ordering, and log the event sequence.

Example: testing client retry when the first response is lost after server commit.

1. Client sends a request with idempotency key `K`.
2. Server finishes committing and saves the outcome.
3. A test hook intercepts the response before it reaches the client.
4. Client times out and retries the request with the same key `K`.
5. Server returns the stored outcome or recognizes the request was already processed.
6. Reconcile database and payment ledger to prove only one business effect occurred.

This scenario tests a very specific window: commit succeeded while the client remains unaware of the result. Disconnecting before the server receives the request tests an entirely different case.

Record event ordering and timestamps for each attempt. Timestamps may collide due to clock resolution; causal sequence numbers or event IDs are far more reliable for establishing order.

## 12. Measuring timing and impact windows

For event-driven fault injection, record at least:

- When the condition event was emitted.
- When the orchestrator received the event.
- When pre-fault state was verified.
- When the fault command was sent.
- When the injector confirmed application.
- When the fault was actually observed on the target.
- When the flow resumed.
- When fault removal was requested.
- When cleanup was confirmed.
- When business metrics and SLIs/SLOs returned to passing state.

These milestones separate orchestration latency from fault-application latency and SUT recovery time. When measuring RTO or outage duration, define start and end points using service criteria. Never treat command dispatch time as fault effective time without confirmation.

Use synchronized UTC across hosts for cross-machine correlation and monotonic clocks for elapsed time within a process. Attach run ID, scenario ID, transaction ID, and fault ID to events, logs, and traces.

## 13. Limiting scope and protecting the environment

Fault injection can cause wide disruption if selectors are wrong, rules fail to expire, or tooling loses control. Before running:

- Choose an appropriate test environment and test dataset.
- Constrain targets by instance, request, test tenant, or tagged flow.
- Define stop conditions when faults leak out of scope, error rates spike, or observability drops.
- Use one-shot counters, TTLs, or leases so faults cannot persist indefinitely.
- Prepare a kill switch and an independent cleanup path.
- Record environment state before and after the test.
- Confirm no out-of-scope traffic or transactions were affected.

If testing on a live serving system, follow an approved operational process, keep scope minimal, and assign active monitoring ownership. This lesson focuses on test design; environment choice must follow organizational authority and governance.

Do not let barriers hold transactions or locks too long. If a worker waiting at a barrier times out, release it safely and mark the test aborted. A forgotten barrier can cause genuine contention in the test environment.

## 14. Handling cases where the trigger point never arrives

Not every flow reaches the planned fault point. Invalid inputs, prior dependency errors, mismatched data state, or lost events can prevent arrival.

Set timeouts on every wait condition and classify outcomes clearly:

- **PRECONDITION_NOT_MET:** business preconditions prior to the fault failed.
- **TRIGGER_TIMEOUT:** expected event did not appear within the timeout.
- **FAULT_NOT_CONFIRMED:** command sent, but fault effectiveness was not confirmed.
- **FAULT_APPLIED_WRONG_SCOPE:** fault took effect on the wrong target or transaction.
- **WORKFLOW_ABORTED:** flow stopped before reaching terminal state.
- **CLEANUP_FAILED:** fault removal could not be confirmed.
- **COMPLETED:** scenario and all verifications finished.

Never record "SUT survived fault" if the fault was unconfirmed. If preconditions failed, save root-cause evidence and classify the run ineligible. After fixing the cause, re-run with a new run ID so data from two attempts never mixes.

If a fault hit the wrong transaction, halt the scenario, clear the fault, and determine blast radius before continuing. Do not interpret results as though the fault occurred at the intended point.

## 15. Evidence collection and scenario reporting

An evidence package for business-flow fault injection should include:

- Flow description, state diagram, and fault injection point.
- Hypothesis, preconditions, trigger condition, and acceptance criteria.
- Run ID, scenario ID, transaction ID, correlation ID, and fault ID.
- Application version, configuration, test data, and dependency state.
- Event timeline before, during, and after the fault.
- Control commands, `fault effective` confirmation, and cleanup confirmation.
- Logs, metrics, traces, and step-by-step business state.
- Reconciliation results for data, idempotency, compensation, and invariants.
- Recovery duration and post-removal SLIs/SLOs.
- Telemetry gaps, timeouts, and test limitations.

Reports should separate three outcome dimensions:

1. **Trigger conditions:** did the flow reach the right state and right transaction?
2. **Fault application:** did the fault apply to the right target, type, and window?
3. **Business outcome:** did the transaction end in a valid state, stay data-consistent, and did the service recover?

Separating these reveals whether a test failed due to preconditions, the orchestrator, the fault injector, or the SUT.

## 16. Scenario completion checklist

- [ ] Business flow and state transitions are documented.
- [ ] Fault point is anchored to an observable event or barrier.
- [ ] Preconditions verify the exact state and exact transaction ID.
- [ ] Run ID, scenario ID, correlation ID, and fault ID are linked.
- [ ] Fault rule has explicit target, scope, hit count, or TTL.
- [ ] Independent confirmation verifies the fault became effective.
- [ ] Retry, rollback, or compensation behaviors have verifiable criteria.
- [ ] Business invariants and final data states are reconciled.
- [ ] Watchdog, kill switch, and cleanup procedures are in place.
- [ ] Timeouts and outcomes for missing triggers are defined.
- [ ] Timeline, logs, metrics, traces, and data evidence are saved.
- [ ] Conclusions rely solely on confirmed faults and flows that met preconditions.

Triggering faults at the right moment turns fault injection from a random disruption into a hypothesis-driven, reproducible test. When fault points align with business states, exact transactions are targeted, impact windows are verified, and final states are checked against invariants, the team can prove which specific scenarios the system handles and which boundaries need further testing.
