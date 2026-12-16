# Failures After Creating Partial Side Effects

A single request may perform multiple actions before encountering an error. For example, an order creation API may have already written the order to the database and reserved inventory, only for the payment service call to time out. The client receives an error and may resend the request. If the system cannot determine which actions have completed, a retry might create another order, reserve inventory again, or create a duplicate payment intent. Conversely, if the system undoes too broadly, it might erase a validly confirmed change.

This is the scenario of **failing after creating partial side effects**. When designing tests, you must pinpoint boundaries between steps, identify which side effects have occurred, which step failed, what state the system must keep or compensate, and how the request is retried or reconciled.

Within **VALIDATION_TESTING_TEST_DESIGN**, this lesson turns exception-handling and recovery rules into test cases with preconditions, fault injection points, before/after state, allowed or forbidden side effects, expected responses, and traceability evidence. Examples use a distributed order workflow; actual policies must follow your system's API contracts, data models, and business rules.

## 1. Understanding failures after partial side effects

Side effects are changes or actions affecting state outside a function's direct return value. They may include database writes, resource creation, inventory reservations, ledger entries, event publishing, sending notifications, calling external services, or creating background jobs.

A multi-step business flow can complete several side effects before failing. For example:

1. Write order record.
2. Reserve inventory.
3. Create payment request.
4. Record payment confirmation.
5. Emit OrderConfirmed event.

If step 3 times out, the state is not necessarily the same as when a request fails immediately at step 1. The system may already have an order and an inventory reservation. The payment provider may also have created a payment intent with the response getting lost.

### 1.1. Distinguishing failures before and after side effects

| Failure timing | State that may already exist | Testing question |
|---|---|---|
| Before data write | No business changes yet | Were zero records or actions created? |
| Within uncommitted transaction | Uncommitted changes | Does rollback restore initial data state? |
| After internal commit | Internal data confirmed | Does retry create duplicates? |
| After calling external service | External service may have processed | Can outcome be queried or compensated? |
| After emitting event | Consumer may have received event | Will event be replayed and processed twice? |
| After completion but before response | Business action may have succeeded | Does client retry receive the previous outcome? |

A crucial point is that **an error response does not prove side effects did not occur**. Timeouts, dropped connections, or gateway errors can prevent the client from receiving the outcome even after the server or dependency committed.

### 1.2. Three states to distinguish

When a step fails, the state of each side effect may be:

- **Not executed:** the action was never called or started.
- **Confirmed:** the system has evidence the action completed.
- **Unknown outcome:** the request was sent, but it is unknown whether the dependency committed.

Unknown state is critical. Never automatically treat it as failed and issue a new action. Query state, use an idempotency key, or run reconciliation per contract.

## 2. Modeling the flow and side-effect boundaries

Before writing tests, describe the business flow as observable steps. Each step must have start conditions, success outcome, possible errors, and recovery behavior.

Example order placement workflow:

~~~mermaid
flowchart TD
    A["Receive create-order request"] --> B["Validate input and permissions"]
    B --> C["Create order"]
    C --> D["Reserve inventory"]
    D --> E["Create payment intent"]
    E --> F["Confirm payment outcome"]
    F --> G["Publish OrderConfirmed"]
    G --> H["Return success response"]
    E -->|Timeout or error| X["Transition to reconciliation-needed state"]
    X --> Y["Query payment or retry safely"]
    Y -->|Paid| F
    Y -->|Unpaid and cancellable| Z["Cancel order and release reservation"]
    Y -->|Unknown| W["Keep waiting state, continue reconciliation"]
~~~

The diagram is illustrative. Actual order may differ: one system may reserve inventory before creating the order; another creates the order in DRAFT state first. Tests must follow the approved flow.

### 2.1. Mapping steps and side effects

| Step | Action | Side effect | Evidence of success |
|---|---|---|---|
| 1 | Authenticate request | May write rejection audit | Authentication result and audit |
| 2 | Create order | Write order and order items | Order ID and status |
| 3 | Reserve inventory | Create reservation | Reservation ID and quantity |
| 4 | Create payment intent | Record transaction at provider | Payment reference |
| 5 | Confirm payment | Update status, ledger | Payment state and ledger entry |
| 6 | Emit event | Write outbox or publish | Event ID and delivery status |
| 7 | Return response | Send result to client | HTTP response |

This table helps pinpoint where tests must observe. For instance, a mock confirming `createPayment` was called does not prove the payment provider created an intent. Use a sandbox, stateful stub, or lookup API as appropriate.

### 2.2. Identifying commit boundaries

Distinguish:
- Commit within the current service's database.
- Commit at an external dependency.
- Writing an event to the outbox.
- Publishing an event to the broker.
- Consumer committing its own side effects.
- Sending the response back to the client.

Each boundary has its own confirmation and recovery mechanism. A standard database transaction cannot automatically roll back a payment accepted by a provider or an email already sent.

## 3. Defining expected state after each failure point

A good test does not merely write "request returns error". It specifies the final state of every related resource.

Order example:

| Component | Before request | After payment timeout failure, per reconciliation-waiting policy |
|---|---|---|
| Order | Does not exist | Exists in PAYMENT_PENDING or RECONCILIATION_REQUIRED |
| Order items | Do not exist | Written exactly once |
| Inventory reservation | Does not exist | Held once with expiration/handling rules |
| Payment intent | Does not exist | May already exist; requires lookup by reference |
| Payment ledger | No paid entry | Do not record PAID without confirmation |
| OrderConfirmed event | Not present | Not published |
| Audit | Not present | Request and error recorded per policy |

Exact statuses must follow the contract. One system may choose to release reservations immediately, while another holds them for a period to prevent overselling. Tests must verify the actual policy rather than applying one universal outcome to all products.

### 3.1. Expected results must be broken down by object

For each test, list:
- Primary resource.
- Child records.
- Reservations or locks.
- Financial transactions.
- Events/outbox.
- Notifications.
- Background tasks.
- Audit records.

For each object, record expected count, state, linking key, and inspection time. This helps uncover forgotten partial side effects.

### 3.2. Distinguishing intermediate and final states

An asynchronous system may have intermediate states like `PENDING`, `PROCESSING`, `COMPENSATING`, or `RECONCILIATION_REQUIRED`. Tests must determine:
- How long intermediate states are allowed to persist.
- Conditions to transition to a final state.
- How to observe progress.
- What happens if the process stops midway.
- How to resume after a service restart.

Do not inspect final state immediately if the contract specifies asynchronous processing. Use bounded polling with clear completion criteria instead of fixed sleeps.

## 4. Classifying failures by recoverability

Not every error should be retried. Retrying an unrecoverable error can duplicate side effects or increase load.

| Error category | Example | Common handling approach |
|---|---|---|
| Validation/permanent | Malformed data, missing required field | Do not retry with unchanged request |
| Authorization | Invalid token, missing permission | Do not retry at business level; require proper auth/permissions |
| Business conflict | Closed order, insufficient stock | Return contract outcome; retry only when conditions change |
| Transient infrastructure | Temporary connection drop, service unavailable | Bounded retry if operation is safe |
| Timeout/unknown outcome | No response received after sending request | Lookup state or retry with same idempotency key |
| Dependency rejection | Provider declines payment | Handle per decline code; do not retry indefinitely |
| Internal defect | Null reference, invariant violated | Log, investigate; retry is not the default fix |
| Compensation failure | Unable to release reservation | Retain recovery-needed state and retry compensation in a controlled way |

### 4.1. Distinguishing retryable and non-retryable

Tests must verify:
- Which errors are retried.
- Maximum retry count.
- Wait interval and backoff.
- Whether jitter is used if required.
- Which request identity or idempotency key retries use.
- State and response when retries are exhausted.
- Whether duplicate side effects are created.

Do not use one generic exception class to retry all errors. Retry decisions must be based on error type, known state, and operation idempotency.

### 4.2. Unknown outcome is not a failed outcome

If a connection drops after sending a payment command, the client cannot know whether the provider processed it. Tests should simulate separately:
- Provider did not receive the request.
- Provider received it, but did not process it.
- Provider committed, but response was lost.
- Provider returned response, but service crashed before saving internal outcome.

These scenarios may need the same external response yet must lead to different reconciliation workflows.

## 5. Internal transactions and rollbacks

Database transactions group internal changes into a single commit or rollback unit. However, transaction scope must be clearly defined.

### 5.1. Atomicity within a single database

Suppose order and order items are created in the same transaction. If writing the second item fails before commit, both the order and items must roll back if the contract requires atomicity.

Test:
1. Prepare the database in initial state.
2. Send an order creation request with multiple items.
3. Inject an error during item insertion after the order has been inserted within the transaction.
4. Verify error response.
5. Read back the database.
6. Verify neither order nor items were committed.
7. Verify no business event was published prior to commit.

### 5.2. Rollback does not undo external side effects

If a service calls a payment provider or sends an email before the internal transaction commits, a database rollback cannot recall the external action.

Tests must find the actual sequence:
- Is the external call before or after commit?
- If the external call succeeds but the internal commit fails, what happens?
- Is there compensation or reconciliation?
- Which reference can query the outcome of the external call?

A design that typically reduces risk is only publishing external work after durably recording internal state, e.g., via transactional outbox. However, tests must follow the actual architecture.

### 5.3. Checking complete rollback

Beyond the main table, verify:
- Child tables.
- Sequences or business codes if the contract requires them not to be consumed.
- Reservations.
- Outbox.
- Audit.
- Caches or secondary indexes.
- Idempotency records.

Not every sequence or technical log needs to roll back. Distinguish business data from operational metadata.

## 6. Compensation in distributed workflows

When multiple services or providers participate, a single distributed transaction is usually infeasible. Systems may use **compensation** to bring the business state to an acceptable outcome after a step fails.

Example:
- Reserve inventory succeeds.
- Payment is declined.
- System sends command to release reservation.
- Order moves to `PAYMENT_FAILED` or `CANCELLED` per contract.

Compensation does not necessarily erase history. It usually creates a new action to reverse or balance the business effect.

### 6.1. Table of actions and compensations

| Completed action | Possible compensation | What to verify |
|---|---|---|
| Reserve inventory | Release reservation | Quantity restored exactly once |
| Create payment authorization | Void authorization | No successful capture recorded |
| Capture payment | Refund | Ledger and refund reference match |
| Create shipment | Cancel shipment if still permitted | No unintended delivery |
| Create job | Cancel job | Worker does not continue processing |
| Create subscription | Cancel subscription | No subsequent billing cycle generated |

Not every action can be fully compensated. A sent email cannot be recalled; a delivered shipment cannot simply be undone. Tests must verify exception-handling workflows for irreversible side effects.

### 6.2. Compensation must be idempotent

Compensations may be retried due to timeouts or worker restarts. Sending a release-reservation command twice must not double-release or corrupt inventory quantities.

Test:
- Send the same compensation once.
- Resend the same compensation.
- Send two concurrent compensation requests.
- Simulate response loss after compensation commits.
- Verify final state and side-effect count.

### 6.3. Compensation can fail

If the inventory release step also times out, the system must preserve a recoverable state. Tests must verify:
- Reservation is not treated as released without confirmation.
- Order is marked as needing compensation processing.
- Bounded retries or dead-letter/manual review exist per policy.
- Reconciliation can find dangling reservations.
- Do not emit `OrderCancelled` as if compensation completed if the contract requires awaiting confirmation.

## 7. Sagas and multi-step progress management

A saga models a distributed process as local steps, each potentially having a compensation. When a step fails, orchestration or choreography decides whether to proceed, retry, compensate, or escalate to manual handling.

### 7.1. Orchestration

A coordinator controls step order and persists progress state.

Tests must verify:
- The next step only runs when the previous step meets conditions.
- Failure at a step produces the appropriate saga state.
- Retries do not re-run confirmed side effects unless safe.
- Compensation runs in the defined order.
- Saga can resume after coordinator restart.

### 7.2. Choreography

Services react to each other's events. Tests must verify:
- Events have valid schemas and correlation IDs.
- Consumers act only upon receiving appropriate events.
- Duplicate events do not create duplicate side effects.
- Out-of-order events are handled per contract.
- Consumer failures do not break continuity or reconciliation capability.

### 7.3. Illustrative saga state table

| State | Meaning | Next action |
|---|---|---|
| STARTED | Process created | Start first step |
| ORDER_CREATED | Order written | Reserve inventory |
| INVENTORY_RESERVED | Reservation confirmed | Create payment intent |
| PAYMENT_PENDING | Payment outcome unknown | Query or wait for callback |
| PAYMENT_CONFIRMED | Payment confirmed | Complete order and emit event |
| COMPENSATING | Compensating | Run remaining compensations |
| COMPENSATED | Compensation complete | Close process per policy |
| MANUAL_REVIEW | Cannot self-recover | Wait for operator |
| COMPLETED | Process complete | Do not re-run business steps |

State names and counts vary by system. Tests must verify valid transitions, forbidden transitions, and restart behavior at each intermediate state.

## 8. Outbox, inbox, and event processing

Event delivery is a common source of partial side effects. A service can commit data and crash before publishing an event, or publish an event successfully and fail to record the send result.

### 8.1. Transactional outbox

An outbox writes domain changes and event records in the same internal transaction. A separate publisher reads the outbox and sends events to the broker.

Tests must verify:
- If the transaction rolls back, no corresponding outbox event exists.
- If the transaction commits, the event record exists.
- Publisher restarts still send unconfirmed events.
- Successful publish where marking as sent fails may lead to resending.
- Duplicate events do not create duplicate side effects at the consumer.

### 8.2. Consumer inbox or deduplication

A consumer may store processed event IDs. When receiving a duplicate event, it skips it or returns an idempotent outcome per contract.

Test:
1. Send event for the first time.
2. Verify consumer creates the correct side effect.
3. Resend the same event ID.
4. Verify side effects do not increase.
5. Send a new event ID with a similar payload.
6. Verify business rules distinguish new events from duplicates.

### 8.3. Out-of-order events

For example, `OrderCreated` arrives after `OrderCancelled` due to delay or retry. The consumer must check version, sequence, or current state so it does not revert the order from `CANCELLED` back to `CREATED`.

Tests should generate events with increasing/decreasing versions, duplicate events, and reversed-order events. Expected state must follow published ordering and versioning rules.

## 9. Idempotency and preventing duplicate side effects

Idempotency allows a request to be resent without producing unexpected extra business effects. Mechanisms can use idempotency keys, business keys, unique constraints, or event IDs.

### 9.1. Idempotency scope

The contract must define:
- Is the key scoped per user, tenant, endpoint, or system-wide?
- How long is the key retained?
- What result is returned for same key, same payload?
- What error is returned for same key, different payload?
- How are two concurrent requests with the same key handled?
- While the first is still running, does the second wait, receive in-progress status, or receive conflict?

### 9.2. Idempotency test matrix

| Call | Key | Payload | Expected |
|---|---|---|---|
| 1 | K-01 | P-01 | Create side effect per contract |
| 2 | K-01 | P-01 | Do not create new side effect |
| 3 | K-01 | P-02 | Conflict or error per contract |
| 4 | K-02 | P-01 | Treated as new request if key scope permits |
| Concurrent | K-03 | P-03 | Only one business execution |

Tests must inspect not only the response, but also counts of orders, reservations, payment intents, events, and notifications.

### 9.3. Unique constraints as an extra safeguard

Application-layer idempotency keys can suffer from race conditions. Unique constraints or atomic key-storage mechanisms ensure only one request wins when two run concurrently.

Concurrency tests should use a barrier so two requests start nearly simultaneously, then verify only one business outcome commits. Do not use arbitrary sleeps to simulate races.

## 10. Retry, backoff, and retry limits

Retries can recover transient errors, but uncontrolled retries increase load and duplicate side effects.

Tests must verify:
- Only errors classified as retryable are retried.
- Maximum attempt count is accurate.
- Backoff matches configuration.
- Jitter is applied if required.
- Retries use the same operation identity.
- On retry exhaustion, the process transitions to the appropriate state.
- Permanent errors are not retried indefinitely.
- Retries after restart resume from a durable checkpoint.

### 10.1. Do not blindly retry when outcome is unknown

If the payment provider times out, the system should query by merchant reference or idempotency key before creating a new payment intent. Tests must simulate the provider committing while the response is lost, then verify the retry looks up the previous outcome.

### 10.2. Multi-layer retries

Client, API gateway, service, and message broker may all retry. Total actual calls can exceed expectations.

Integration tests must determine:
- Which layer owns retries.
- Total retry budget.
- Request deadline.
- Per-step timeout.
- How retry storms are prevented.
- Correlation ID and attempt number.

Do not multiply unbounded retries across every layer. Verify overall behavior against policy.

## 11. Failure points and fault injection

To test recovery, actively inject faults at side-effect boundaries. Fault injection can use stateful mocks, network proxies, test hooks, or dependency sandboxes.

### 11.1. List of fault injection points

For the illustrative order workflow, faults can be injected:
1. Before creating the order.
2. After inserting the order, before commit.
3. After committing the order.
4. After reserving inventory.
5. After provider receives payment request, before response.
6. After provider commits, with response lost.
7. After payment is confirmed, before updating the order.
8. After writing outbox, before publishing.
9. After publishing, before marking outbox as sent.
10. After consumer commits, before ack.
11. After all side effects complete, before returning response.

Each point produces a different state. Do not collapse every failure into a single "dependency unavailable" test.

### 11.2. Fault injection must be deterministic

Prefer:
- Test hooks at defined boundaries.
- Stubs configurable to fail on the Nth call.
- Proxies capable of dropping responses after upstream processing.
- Barriers to control concurrency ordering.
- Fake clocks to test timeouts/backoff.
- Sandboxes with transaction lookup capability.

Avoid relying on long sleeps or random network failures. Tests must be reproducible so failures can be investigated.

### 11.3. Testing errors occurring exactly once

Dependencies can be configured to:
- Succeed first, time out second.
- Accept and commit request, then withhold response.
- Return 503 for a set number of attempts, then recover.
- Return permanent error from the start.
- Send duplicate or delayed callbacks.

Record call counts and side effects to verify retry policy.

## 12. Designing test cases by failure point

A fault recovery test case should clearly state triggers, failure points, and oracles.

| Field | Content |
|---|---|
| Test Case ID | Unique code |
| Requirement/Flow ID | Business rule or flow |
| Initial state | Starting data state |
| Request/Command | Input triggering the flow |
| Failure point | Step and timing of fault injection |
| Failure type | Timeout, rejection, crash, connection loss... |
| Confirmed effects | Side effects confirmed before failure |
| Unknown effects | Side effects with unknown outcome |
| Expected response | Status, body, error code |
| Expected final/intermediate state | State of each resource |
| Compensation | Required compensating action |
| Retry policy | Whether retried, how many times, with which key |
| Forbidden effects | Changes that must not occur |
| Evidence | DB snapshot, provider reference, event ID, logs |
| Recovery trigger | Callback, retry, scheduler, or operator |
| Traceability | Requirement, Test ID, build and run ID |

### 12.1. Step-by-step expected results

Do not write a generic result like "rolled back". Specify:
- Does the order exist?
- Does the reservation exist?
- Did the payment provider process it?
- Was the ledger written?
- Is there an outbox event?
- Was the event published?
- Did the consumer create side effects?
- Has compensation completed?

If there are unknown states, specify how to verify them and which waiting states are permitted.

## 13. End-to-end example: payment timeout after reserving inventory

Suppose the rules are:
- Valid requests create one order.
- System reserves sufficient stock before payment.
- Payment provider receives one payment intent for the order.
- Order transitions to `PAID` only after payment confirmation.
- If provider does not process payment, system releases the reservation and moves order to an appropriate state.
- Each order has at most one active payment intent per idempotency key.

### 13.1. Initial state

- No order exists for the operation key.
- Product stock is 10.
- No reservation exists.
- No payment intent exists.
- No ledger entry exists.
- No `OrderConfirmed` event exists.

### 13.2. Scenario where provider committed but response is lost

1. Client sends create-order request with key K-100.
2. Order service creates order O-100.
3. Inventory service reserves 2 units.
4. Payment service sends request to provider with stable idempotency key.
5. Provider creates payment intent P-100.
6. Response from provider is lost on the return path.
7. Order service encounters timeout and marks payment outcome unknown.
8. Client receives response per contract—possibly a processing status or queryable error.
9. Reconciliation worker queries provider by reference.
10. If provider confirms intent was created and not yet captured, system proceeds per policy.

Expected:
- Only one order O-100.
- Only one reservation for 2 units.
- Only one active payment intent.
- No `PAID` ledger entry until capture/confirmation.
- No `OrderConfirmed` event before conditions are met.
- Queryable state or reference exists.
- Retrying with same key does not create a second intent.

### 13.3. Scenario where provider confirms decline

If the provider confirms payment was declined:
- Order transitions to `PAYMENT_FAILED` or defined state.
- Reservation is released exactly once if policy requires.
- No successful ledger capture.
- `OrderConfirmed` is not emitted.
- `PaymentFailed` or `OrderPaymentFailed` event is emitted per contract.
- Retrying with same key returns consistent result; retrying payment requires an allowed new flow or attempt.

### 13.4. Scenario where compensation fails

Simulate inventory service timing out when releasing the reservation:
- Order must not be marked fully `CANCELLED` if contract requires waiting for release.
- Reservation remains recorded as unreleased or pending.
- Saga moves to `COMPENSATING` or `MANUAL_REVIEW` per policy.
- Worker retries compensation with the same operation identity.
- Resending release command does not double-increment stock.
- Once release succeeds, order and reservation states are synchronized.

## 14. Testing process restarts and recovery

A failure may terminate a process or worker after committing a side effect but before saving the next checkpoint.

Tests must:
1. Start the flow.
2. Allow one or more side effects to complete.
3. Stop the process at a defined point.
4. Restart the worker/service.
5. Let the recovery job continue.
6. Verify the process neither skips nor duplicates side effects.
7. Check final state and attempt history.

### 14.1. Checkpoints must be durable

If progress state lives only in memory, a restart loses information about completed steps. Tests should verify checkpoints or saga states are durably persisted before the worker moves to the next step per contract.

### 14.2. Repeated recovery

Restart multiple times at the same point to verify idempotent recovery. Do not test only a single successful restart; failures can recur during recovery.

### 14.3. Leases and concurrent workers

If jobs are processed by workers holding leases:
- Lease expiration may cause another worker to claim the job.
- The old worker may still be running.
- Two workers may try to complete compensation simultaneously.

Tests must verify fencing tokens, versions, or locking mechanisms prevent stale workers from overwriting newer results. Verify side effects still occur the exact expected number of times.

## 15. Concurrency and race conditions

Partial side effects can be created by concurrent requests. Critical tests include:
- Two requests with the same idempotency key.
- Two requests with different keys but the same unique business key.
- Cancelling an order while payment is processing.
- Payment callback arriving simultaneously with timeout reconciliation.
- Two workers running compensation concurrently.
- Duplicate events reaching multiple consumer instances.

### 15.1. Concurrency conditions must be controlled

Use barriers or latches to bring two threads to the same point before letting them proceed. Record event ordering and state. Avoid relying on random timing.

### 15.2. Business invariants

Examples:
- An order cannot be both `PAID` and `CANCELLED`.
- A reservation cannot release more than the reserved quantity.
- One idempotency key cannot create two orders.
- One payment capture cannot create two ledger entries.
- Stale event versions do not overwrite newer state.
- Compensation does not undo a validly completed transaction.

These invariants should be checked after every generated interleaving.

## 16. Reconciliation and resolving discrepancies

Reconciliation is the process of comparing states across systems to find and resolve inconsistent transactions.

Examples:
- Provider has a payment intent, but order service did not save the reference.
- Order is `PAYMENT_FAILED`, but reservation still exists.
- Outbox event published, but not marked sent.
- Ledger has a capture, but order has not moved to `PAID`.
- Worker completed compensation, but saga state has not updated.

### 16.1. Testing reconciliation

Create a controlled discrepancy fixture:
1. Record state in only one system.
2. Drop callback or lose response.
3. Run reconciliation.
4. Verify the system locates the record by correlation/reference.
5. Verify state-repair action.
6. Run reconciliation a second time.
7. Verify the second run creates no new side effects.

### 16.2. Do not auto-fix without sufficient evidence

If two systems hold conflicting data and the outcome cannot be determined, the system may transition to `MANUAL_REVIEW`. Tests must verify:
- Does not auto-mark success or failure without sufficient evidence.
- Operators have information to investigate.
- No sensitive data leaks.
- Mechanism exists to close or resume the case after an approved decision.

### 16.3. Reconciliation must be bounded

Tests must check:
- Query time window.
- Provider result pagination.
- Rate limits and retries.
- Old or closed transactions.
- Duplicate references.
- Late-arriving data.
- Repeated and concurrent reconciliation runs.

## 17. Observability and recovery evidence

A recovery test can only draw solid conclusions when there is evidence of state across the involved systems.

Evidence may include:
- Request ID and correlation ID.
- Saga/operation ID.
- Idempotency key in safe form.
- Order ID, reservation ID, and payment reference.
- Event ID and version.
- Attempt number.
- Before/after state.
- Timestamps for each step.
- Compensation outcome.
- Reconciliation outcome.

Do not log full secrets or tokens into logs/test artifacts. Use synthetic data and mask sensitive details.

### 17.1. Logs, metrics, and traces

Observability tests can verify:
- Errors are logged at the right severity.
- Correlation ID connects all steps.
- Retries and compensations have metrics.
- Stuck processes are detected.
- Alerts fire per defined thresholds.
- Logs do not record sensitive payloads.

Do not assert verbatim full log prose if wording is not part of the contract. Prefer event names, structured fields, and trace linkage.

### 17.2. Evidence from mocks vs. real systems

Mocks are useful for controlling faults, but mock calls only prove code invoked a collaborator. For integration tests, check sandbox state, outbox, test broker, or database to prove side effects actually occurred.

## 18. Sample test suite

The tests below illustrate coverage scope. Specific expected responses and states must follow the product contract.

| Test ID | Failure point | Expected state and side effects |
|---|---|---|
| TC-REC-01 | Failure before writing order | No order, reservation, or payment intent |
| TC-REC-02 | Failure writing order in transaction | Order and order items rolled back |
| TC-REC-03 | Failure after order commit, before reservation | Order in retryable state; no reservation |
| TC-REC-04 | Reservation succeeds, payment not yet called | One reservation; recovery resumes or compensates per policy |
| TC-REC-05 | Provider timeout before processing | No payment intent; controlled retry |
| TC-REC-06 | Provider commits, response lost | Look up existing intent; no duplicate intent created |
| TC-REC-07 | Payment declined | Do not record PAID; compensate per policy |
| TC-REC-08 | Release reservation timeout | Retain pending state; idempotent retry |
| TC-REC-09 | Outbox committed, publisher stopped | Event remains in outbox and is sent after restart |
| TC-REC-10 | Publish succeeds, ack/mark sent lost | May republish; consumer dedupes |
| TC-REC-11 | Consumer commits, ack lost | Redelivery does not create duplicate side effects |
| TC-REC-12 | Service restart mid-saga | Recovers from durable checkpoint |
| TC-REC-13 | Two requests with same idempotency key | Only one business action commits |
| TC-REC-14 | Concurrent callback and reconciliation | Valid final state, no duplicate capture/refund |
| TC-REC-15 | Repeated compensation failures | Moves to attention-needed state, does not falsely report complete |
| TC-REC-16 | Reconciliation runs twice | Second run creates no new side effects |
| TC-REC-17 | Out-of-order events | Version/state guard prevents overwriting state |
| TC-REC-18 | Retry budget exhausted | State and alert per policy |
| TC-REC-19 | Timeout after all side effects complete | Retry returns old result without extra side effects |
| TC-REC-20 | Unauthorized user retries/queries | Does not expose or alter another user's operation |

### 18.1. Grouping by risk level

Prioritize tests that could cause:
- Incorrect payment recording.
- Lost or indefinitely held inventory.
- Duplicate transactions or orders.
- Publishing wrong-state events.
- Inability to recover after restart.
- Cross-tenant data leaks.
- Undetected discrepant transactions.

Failures affecting only logs or metadata may have different priority depending on impact and detectability.

## 19. Executing a recovery test

A workflow applicable to each failure point:

1. Read relevant requirements, API contracts, and state transitions.
2. Identify side effects and commit boundaries.
3. Choose a reproducible initial state.
4. Record expected state for each resource.
5. Select failure point and error type.
6. Inject fault deterministically.
7. Send request or trigger command.
8. Capture response and correlation ID.
9. Inspect confirmed, unexecuted, and unknown side effects.
10. Execute retry, compensation, or reconciliation per scenario.
11. Verify final state and invariants.
12. Re-run operation to verify idempotency.
13. Save evidence and link Requirement ID/Test Case ID.
14. Clean up fixture data and dependency sandboxes.

### 19.1. Separating assertions by phase

You can split assertions into:
- Assertions immediately after failure.
- Assertions after retry.
- Assertions after compensation.
- Assertions after reconciliation.
- Assertions after restart.

This separation helps distinguish systems that fail immediately after an error from systems that recover incorrectly in subsequent steps.

### 19.2. Test runner timeout is not system timeout

The test runner may time out while the system is still processing. Distinguish:
- Client request timeout.
- Gateway timeout.
- Dependency timeout.
- Test runner timeout.
- Saga or job deadline.

Evidence must record which timeout occurred. Do not use a single timeout and infer every layer stopped.

## 20. Common mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Seeing an error response and assuming no side effects | Misses committed data | Inspect each resource and dependency |
| Retrying request with new key after timeout | Creates duplicate transactions | Keep operation identity and look up outcome |
| Rolling back DB and assuming provider also rolled back | Inconsistent distributed state | Use compensation or reconciliation |
| Treating timeout as provider not processing | Creates duplicate payment intents | Simulate commit followed by lost response |
| Checking only HTTP response | Misses reservations, events, or ledgers | Check external state and evidence |
| Non-idempotent compensation | Releases or refunds multiple times | Retry with same compensation identity |
| Ignoring compensation failures | Process gets stuck yet reports complete | Hold pending state and retry in controlled manner |
| Not testing restarts | Lost checkpoints or repeated steps | Stop process at each boundary |
| Using sleep to create races | Flaky tests | Use barriers, latches, or test hooks |
| Only mocking the provider | Does not prove real side effects | Use sandbox or controlled stateful fake |
| Not testing duplicate events | Consumer processes multiple times | Dedupe by event ID/version |
| Not reconciling conflicting states | Hung transactions long-term | Design reconciliation and manual review |
| Merging permanent and transient errors | Useless retries or missed recovery | Clearly classify exceptions |
| Not recording correlation/reference | Impossible to investigate | Save linking IDs across services |

## 21. Partial failure and recovery report template

~~~text
Test Case: TC-REC-06
Requirement: REQ-ORDER-PAYMENT-09
Operation ID: OP-100
Order ID: O-100
Failure point: Payment provider response lost after provider commit
Failure type: Unknown outcome / timeout

Initial state:
  order: absent
  reservation: absent
  payment intent: absent

Confirmed before failure:
  order: O-100 created
  reservation: R-100 for quantity 2
  provider payment reference: unknown to caller

Expected after timeout:
  order: PAYMENT_PENDING or RECONCILIATION_REQUIRED
  reservation: held once
  payment ledger: no captured payment
  OrderConfirmed event: absent
  operation reference: queryable

Recovery:
  query provider with stable idempotency/reference
  reuse existing payment intent if found
  do not create a second intent

Final assertions:
  order count for operation: 1
  reservation count: 1
  effective payment intent count: 1
  captured ledger entry count: 0 until confirmed
  duplicate business event count: 0

Evidence:
  request trace: TRACE-100
  saga ID: SAGA-100
  provider reference: PAY-100
  database snapshot: SNAP-100
  event query: EVT-100

Result: PASS / FAIL / BLOCKED
~~~

This is an illustrative template. Real reports must take IDs and states from actual test runs. Do not include real tokens, credentials, or personal data in artifacts.

## 22. Review checklist

**Flow and side effects**
- Have business steps and commit boundaries been described?
- Have internal and external side effects been listed?
- Are unexecuted, confirmed, and unknown outcomes distinguished?
- Are intermediate and final states defined?

**Fault injection**
- Are errors tested before, during, and after commit?
- Is provider commit with lost response simulated?
- Are timeout, crash, rejection, and event redelivery tested?
- Are failure points reproducible without depending on random sleeps?

**Retry and compensation**
- Are retryable and permanent errors classified?
- Are retries bounded and using the same operation identity?
- Is idempotency tested under concurrent requests as well?
- Is compensation idempotent?
- Do compensation failures have a waiting state and recovery path?
- Do tests avoid assuming internal rollback undoes external side effects?

**Restart and reconciliation**
- Are checkpoints durably saved?
- Do worker restarts resume at the right step?
- Does reconciliation locate transactions by reference?
- Does running reconciliation a second time create zero new side effects?
- Are unresolvable discrepancies routed to manual review?

**State and evidence**
- Are order, reservation, payment, ledger, event, and notification checked?
- Are forbidden side effects checked?
- Are duplicate and out-of-order events verified?
- Do correlation ID, operation ID, and evidence link across services?
- Do tests distinguish application errors from environment errors?
- Does cleanup avoid deleting required evidence before verification?

## 23. Conclusion

Failures after creating partial side effects must be tested at every execution and commit boundary. An error response does not tell the full story of what happened in the database, dependency, broker, or worker. Tests must distinguish unexecuted, confirmed, and unknown-outcome side effects, and then verify that retries, compensations, restarts, and reconciliations bring the system to a contractually permitted state.

A valuable recovery test suite injects errors at specific points, records the state of every resource, checks invariants, and proves repeated operations do not duplicate side effects. For distributed workflows, compensation and reconciliation are separate business actions that must be tested as flows capable of failing themselves. When failure points, operation identities, before/after states, and evidence are linked to Requirement IDs and Test Case IDs, the team can evaluate recovery using observable outcomes rather than relying solely on responses or logs.
