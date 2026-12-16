# Designing Scenarios for Timeouts, Duplicate Handling, and Concurrency Bugs

A request that does not receive a timely response has not necessarily failed. The server may not have received the request, may still be processing, may have committed data, or may have succeeded with an external service only for the response to get lost on the way back. If the client retries blindly, a business operation may execute multiple times. Conversely, if the system rejects all retries, users may fail to complete transactions even when the initial attempt caused no side effects.

Concurrency bugs add another class of risk: two requests read the same state and then both update it, two workers process the same message, or cancellation and payment race against each other. Each request may look valid in isolation, yet their combined outcome violates invariants such as double charging, overselling inventory, or recording inconsistent state.

Within **VALIDATION_TESTING_TEST_DESIGN**, this lesson guides designing integration scenarios to test timeouts, retries, duplicate requests, and concurrency defects. The focus is on pinpointing failure points, side-effect states, logical operation identity, race conditions, and required evidence. Examples use order placement and payment flows; exact states, error codes, deadlines, and retry policies must be confirmed against the real system's contract.

## 1. Objectives and Testing Scope

An integrated test suite for timeouts, duplicates, and concurrency must prove multiple properties simultaneously:
- The system does not falsely assume an operation never happened simply because the response timed out.
- Retries create no extra side effects for the same logical operation.
- Duplicate requests are recognized within the proper scope and retention window.
- Concurrent operations do not break data invariants.
- A dependency failure leaves no partial state outside the contract.
- The system can query, resume, or reconcile unknown outcomes.
- Tests are reproducible by controlling ordering and fault points.

Do not start with one giant scenario. Break scenarios down by failure point, reached state, and contention type. A timeout before the server receives a request differs completely from a timeout after a payment provider has captured funds.

### 1.1. Distinguishing Three Issues

| Issue | Core Question | Example |
|---|---|---|
| Timeout | Was the result returned within the deadline? | Client waits past deadline |
| Duplicate | Was the same logical operation executed more than once? | Client resends same command |
| Concurrency | Do multiple operations touching shared state produce valid outcomes? | Two customers buy the last unit in stock |

One scenario can involve all three. For example, a payment request times out and the client retries while the first request is still processing, producing two concurrent requests carrying the same operation identity.

### 1.2. Distinguishing Technical Errors from Business Outcomes

HTTP timeouts, socket resets, or broker redeliveries are transport-layer signals. They do not directly determine business state. Tests must inspect observable state across relevant systems: orders, payments, inventory, ledgers, events, and processing status.

## 2. Modeling Requests and Logical Operations

A network request is a single message transmission. A logical operation is the business intent a user wants performed, such as paying for an order. Multiple requests can represent the same logical operation when clients retry or messages redeliver.

### 2.1. Identifiers to Distinguish

| Identifier | Meaning | Lifecycle |
|---|---|---|
| Request ID | One received request | May differ on each transmission |
| Correlation ID | Links steps across a workflow | May span multiple services |
| Idempotency key | Identifies a retryable logical operation | Stable across the retry window |
| Business operation ID | ID of the business transaction | Tied to the recorded outcome |
| Event ID | Identifies a specific event | Unchanged when event is redelivered |
| Attempt number | Processing attempt count | Increments per retry policy |

Never use Request ID as the Idempotency key if every retry generates a new Request ID. Otherwise the server cannot tell two requests share the same intent.

### 2.2. Scope of an Idempotency Key

The contract must define how keys are scoped:
- Principal or customer.
- Endpoint or operation type.
- Tenant.
- Resource.
- Retention duration.
- API version if semantics change.

A key must never accidentally collide across two customers or two distinct operations. Conversely, if scoped too narrowly, retrying via another route or service might unexpectedly spawn a new operation.

### 2.3. Same Key with Different Payload

If a client reuses the same key with a different amount, order, or currency, the system needs a clear rule. Typically, the server stores a fingerprint of the initial logical request and rejects key reuse with incompatible payloads. It must never silently return the old payload's outcome for a different intent without the caller knowing.

## 3. Timeout Points in a Request Lifecycle

Timeouts can occur at many boundaries:
- Client cannot connect to gateway.
- Gateway cannot connect to service.
- Service waits too long on database or locks.
- Service waits on payment provider.
- Provider processed the request, yet response was lost.
- Service committed, yet gateway closed connection.
- Consumer processes message longer than visibility timeout.
- Job exceeds scheduler deadline.

Each boundary needs its own expected result. Generic "API timeout" tests are insufficient to prove the system handles distinct intermediate states properly.

### 3.1. Distinguishing Timeouts Before and After Request Receipt

**Before server receives request:** likely no side effects. Client can retry per contract.

**After server receipt, before processing:** request may sit in a queue or wait for a lock. Outcome is uncertain.

**During processing before commit:** transaction may roll back, though this must be verified.

**After commit, before response:** operation succeeded even though the client received no result.

**After external provider commit:** internal system may not yet know the outcome, requiring lookup or reconciliation.

### 3.2. Post-Commit Timeout Flow Diagram

~~~mermaid
sequenceDiagram
    participant C as Client
    participant A as API
    participant D as Database
    participant P as Payment Provider
    C->>A: POST payment + idempotency key
    A->>D: Create operation PROCESSING
    A->>P: Send capture request
    P-->>A: Capture succeeded
    A->>D: Record result SUCCEEDED
    Note over A,C: Response lost or deadline exceeded
    A--xC: Response timeout
    C->>A: Retry with same idempotency key
    A->>D: Look up operation
    D-->>A: Operation SUCCEEDED
    A-->>C: Return recorded result
~~~

Tests must inject loss right after success state is committed. A mock that simply makes the provider time out before processing fails to test this scenario.

## 4. A Timeout Is an Unknown Outcome, Not Proof of Failure

One dangerous design bug maps every timeout to FAILED. Once the server or provider has performed side effects, marking FAILED can prompt the client to resend the operation and create duplicates.

It may be necessary to distinguish:
- REJECTED: request rejected before creating an operation.
- FAILED: operation confirmed failed per contract.
- PROCESSING: operation still in progress.
- SUCCEEDED: successful outcome confirmed.
- UNKNOWN or RECONCILIATION_REQUIRED: insufficient evidence to conclude.

Names and state sets must follow the domain model. UNKNOWN is not mandatory for every system, yet tests must be able to represent uncertain outcomes.

### 4.1. Expected Results on Client Timeout

A timeout test should specify:
- Whether the client sees a timeout or specific error response.
- Whether the server received the operation.
- Which side effects occurred.
- Whether operation status can be queried.
- Whether retries are allowed.
- Which key retries must use.
- Whether waiting or reconciliation is needed.

Do not assert only that the client catches an exception. Inspect server-side and dependency states.

### 4.2. Per-Layer Deadlines and Timeouts

Systems may enforce:
- Connect timeout.
- Read timeout.
- Write timeout.
- Database query timeout.
- Lock acquisition timeout.
- Provider timeout.
- Request deadline.
- Job execution timeout.

Total step times plus retries must fit within the overall deadline or follow clear rules when exceeded. Tests must check timeouts at critical boundaries and prevent an outer timeout from masking true inner timeouts.

## 5. Retry Policies and How to Test Them

Retry is the mechanism of resending an operation after a recoverable error. Retries must follow error classification, deadlines, and operation idempotence.

### 5.1. Error Classification

| Error Type | Example | Handling Direction to Specify |
|---|---|---|
| Transient | Temporary connection error | May retry with limits |
| Rate limited | Provider returns rate limit | Honor Retry-After or policy |
| Timeout with unknown outcome | Response lost after provider processed | Query or idempotent retry |
| Validation | Invalid amount | Do not retry automatically |
| Authorization | Missing permissions | Do not retry with same principal |
| Conflict | State already changed | Reload state or return conflict |
| Permanent provider error | Invalid provider account | Stop and report error |
| Internal invariant failure | Data violates invariant | Stop, investigate, do not loop blindly |

HTTP status codes alone are not always enough to decide retries. Use error codes, operation state, and dependency contracts.

### 5.2. Exponential Backoff and Jitter

A retry policy may increase wait intervals exponentially and add jitter so clients do not retry in lockstep.

\[
delay_n = \min(maxDelay,\ baseDelay \times 2^n) + jitter
\]

Real formulas may use full jitter or equal jitter; agree on the algorithm and bounds. Tests should use fake clocks or schedulers to verify attempt counts, wait intervals, and deadlines without sleeping in real time.

### 5.3. Retry Limits

Define:
- Maximum attempts.
- Maximum elapsed retry time.
- Retryable error classes.
- Per-operation deadline.
- Global retry budget.
- Behavior when budget is exhausted.
- Whether retries occur at client, gateway, service, or SDK.

Retrying across multiple layers multiplies requests. For instance, three layers each retrying three times can generate far more provider calls than expected. Tests should observe call counts at real boundaries.

### 5.4. Never Blindly Retry Unsafe Operations

A POST creating a side-effecting transaction needs idempotency or status lookup before retrying. A data-reading GET is normally safer to retry, though load, rate limits, and consistency still matter.

## 6. Idempotency: One Intent Creates One Logical Outcome

An operation is idempotent when repeating the same intent leaves the logical outcome unchanged after the first execution. Response bytes need not be identical, yet business effects must never multiply.

Payment example:
- First request with key K creates payment P and captures once.
- Retrying same key K and same payload returns P's outcome.
- Never creates payment P2 or captures a second time.
- Same key K with different amount follows conflict policy.

### 6.1. Required Assertions

- Only one business operation record.
- Only one debit/capture or equivalent side effect.
- Retried requests reference the same operation ID.
- Retry responses match the known state.
- No duplicate business success events emitted.
- Key is scoped accurately to principal/tenant/operation.
- Payload mismatch is not treated as a valid retry.

### 6.2. Atomic Storage of Keys and Results

Designs must avoid this scenario:
1. Provider captured funds.
2. Process crashes before saving the idempotency result.
3. Retry arrives and finds no record.
4. System captures again.

This may require coordinating operation records, unique constraints, outboxes, provider idempotency, and reconciliation. No simple key table alone covers every crash window when side effects sit outside the transaction.

### 6.3. Key Retention Window

Keys must be retained long enough relative to:
- Client retry window.
- Queue redelivery window.
- Provider retry window.
- Async processing duration.
- Reconciliation or lookup window.

Purging keys too early lets a delayed replay spawn a new operation. Retention tests need controlled clocks to verify behavior before, during, and after expiry.

## 7. Concurrent Duplicate Requests

Duplicates happen not only after the first request finishes. Two requests can arrive nearly simultaneously before any idempotency record is saved.

### 7.1. Race Scenario on Idempotency Key

~~~mermaid
sequenceDiagram
    participant C1 as Client attempt 1
    participant C2 as Client attempt 2
    participant A as API
    participant D as Database
    C1->>A: Request key K
    C2->>A: Request key K
    A->>D: Insert operation K
    A->>D: Insert operation K
    Note over D: Unique constraint picks one winner
    D-->>A: One insert succeeds
    D-->>A: Other insert conflicts
    A-->>C1: Process operation
    A-->>C2: Return PROCESSING or same operation result
~~~

Tests must drive both requests to the contention point before either completes. Running two requests sequentially fails to test this race.

### 7.2. Expected Results

- Only one operation created.
- Only one request permitted to execute side effects.
- Other request receives PROCESSING, existing result, or contract-defined response.
- No two provider calls creating separate transactions.
- No two independent business events for the same operation.
- No unhandled 500 error from unique-constraint race.

### 7.3. Testing Same Key with Different Payloads

Send two concurrent requests sharing a key yet carrying different payloads. Outcomes must stay consistent: one payload wins as the original operation and the other receives conflict; never allow both side effects to run.

If winner ordering is unspecified, tests must not hardcode which request wins. Verify only one payload commits and the other is rejected.

## 8. Handling Duplicate Messages and Event Redelivery

Message brokers often redeliver messages if consumers fail to acknowledge in time or connections drop. Consumers must handle duplicates by event identity and business semantics.

### 8.1. Event ID and Inbox/Deduplication

A consumer can record processed event IDs in an inbox or deduplication table. Marking processed and updating business state must share an appropriate atomic boundary.

Tests:
- Deliver an event once: processed successfully.
- Redeliver same event: no new side effects.
- Consumer crashes after commit yet before ACK: redelivery does not double-process.
- Two consumers receive same event due to config or lease expiry: only one business outcome recorded.
- Same event ID with differing payload: anomaly detected per contract.

### 8.2. Transactional Outbox

When a service updates a database and emits events, an outbox writes business state and event records in the same transaction. Publishers may dispatch events multiple times; consumers still require idempotency.

Tests must verify:
- Transaction rollback leaves no committed outbox event.
- Commit writes exactly one logical outbox record.
- Publisher retries lose no events.
- Events can be redelivered yet consumers create no duplicate side effects.
- Outbox records are marked/cleaned up per policy.

### 8.3. Event Ordering

Events can arrive out of order. If business rules require ordering, tests must check sequences/versions and how consumers reject or defer stale events. Never assume brokers guarantee global ordering; check actual partition/key contracts and ordering scopes.

## 9. Concurrency Defects on Shared Data

Concurrency issues arise when multiple operations read or write related state over overlapping time windows.

Common bugs:
- Lost update: one write overwrites another.
- Double spend: two transactions spend the same balance.
- Overselling: multiple orders reserve the last inventory unit.
- Duplicate creation: two requests create the same resource.
- Write skew: two transactions individually satisfy checks yet their combined result breaks an invariant.
- State race: two commands move a resource into incompatible states.

### 9.1. Lost Update Example

Two requests both read balance 100:
- Request A subtracts 80 and computes 20.
- Request B subtracts 50 and computes 50.
- If both overwrite unchecked, final balance becomes 20 or 50 instead of rejecting one transaction.

Tests must force both requests to read the same snapshot before writing, then verify final invariants.

### 9.2. Overselling Example

Inventory has 1 unit left. Two customers concurrently order 1 unit:
- Both read available = 1.
- Both decide stock can be reserved.
- Without atomic updates, the system creates two reservations.

Expected:
- Only one reservation succeeds.
- Available is never negative.
- Two orders are never confirmed for the same unit.
- Losing request receives conflict or out-of-stock per contract.

## 10. Concurrency Protection Techniques

Tests must match the actual protection mechanism used by the system. Common techniques include:

| Technique | How It Works | What to Test |
|---|---|---|
| Unique constraint | Database accepts only one unique key | One insert wins, duplicate insert handled |
| Atomic conditional update | Updates only while condition still holds | Never exceeds balance/inventory |
| Optimistic locking | Compares version on write | One writer conflicts and performs controlled retry |
| Pessimistic locking | Locks row/resource during processing | Lock waits, timeouts, and deadlocks |
| Serializable transaction | Database detects serialization conflicts | Serialization failures and retries |
| Compare-and-set | Writes only if version/state matches read | Never overwrites newer state |
| Distributed coordination | Coordinates via leases/locks or consensus | Lease expiry, fencing, and failures |

Do not judge protection by name alone without considering the database, isolation level, and operation semantics.

### 10.1. Atomic Conditional Updates

For example, inventory updates can check remaining quantity inside the same statement. Tests should verify reserved units never exceed initial stock under contending requests.

### 10.2. Optimistic Locking

If two transactions both read version N:
- One updates to version N+1.
- The other writes with version N and gets conflict.
- System reloads state and either retries or returns conflict.

Tests must verify no updates are lost and retries never reuse decisions made on stale snapshots.

### 10.3. Pessimistic Locking and Deadlocks

Tests:
- Two transactions acquire locks in opposite orders.
- One transaction exceeds lock timeout.
- Database picks a victim on deadlock.
- Rolled-back transaction reverts completely.
- Post-deadlock retries are bounded.
- No leaked locks or connections.

Do not hardcode which transaction is chosen as deadlock victim if the database makes no such guarantee.

### 10.4. Distributed Locks and Fencing Tokens

A distributed lock lease can expire while the old process keeps running. A new process acquires the lock and operates alongside the old one. Fencing tokens or monotonically increasing versions let resources reject writes from stale owners.

If the system uses distributed locks, tests should simulate lease expiry and verify stale owners cannot overwrite newer outcomes. Holding a lock key is not absolute proof only one process is active.

## 11. Contention Between Distinct Business Commands

Two different command types can contend over the same resource.

For example, an order may receive:
- Confirm payment.
- Cancel order.
- Expire reservation.
- Ship order.
- Refund payment.

### 11.1. Concurrent Payment and Cancellation

Set up a PENDING order with payment processing. Let PAY and CANCEL both pass state reads and then race on the update.

Expectations must follow the approved state machine:
- Only one transition wins if mutually exclusive.
- Never write CANCELLED and PAID across inconsistent branches.
- Refund/void runs only per final-state policy.
- Inventory release never runs twice.
- Emitted events reflect the actually committed transition.

### 11.2. Reservation Expiry vs. Order Confirmation

A scheduler may expire a reservation right as the user confirms the order. Tests must coordinate both commands at the exact time boundary and verify one valid outcome per precedence rules.

### 11.3. Profile Updates vs. Permission Checks

If roles or tenant memberships change mid-request, contracts must define when permissions are evaluated. Tests must verify stale authorization state is not used past permitted windows.

## 12. Designing Fault Injection Points

Fault injection intentionally triggers errors at specific boundaries to test handling. For timeouts and concurrency, where the fault strikes matters more than merely picking an exception type.

Candidate injection points:
1. Before request reaches API.
2. After API receives request yet before creating operation.
3. After writing PROCESSING.
4. After calling provider yet before receiving response.
5. After provider commits yet before response.
6. After database commits yet before replying to client.
7. After publishing event yet before ACK.
8. After consumer commits yet before broker ACK.
9. During cleanup or reconciliation.

### 12.1. Fault Points Need Stable Names

Examples:
- FP-01: gateway closes connection before upstream request.
- FP-02: service pauses after operation claim.
- FP-03: provider commits then drops response.
- FP-04: process terminates after database commit.
- FP-05: consumer terminates before ACK.

Named fault points link test cases, logs, and run results.

### 12.2. Use Fault Injection Only in Controlled Environments

- Use sandboxes or fake dependencies.
- Bound duration and request counts.
- Use isolated test data.
- Provide cleanup and kill switches.
- Never inject faults into production without an approved process.
- Log triggered faults so tests do not falsely pass when no fault fired.

### 12.3. Verify the Fault Actually Triggered

A resilience test can falsely pass if the fault injector was never hit. Assert fault markers, injection counters, or traces before evaluating recovery.

## 13. Designing Reproducible Concurrency Tests

Concurrency tests must not rely on lucky thread scheduling. Use barriers, latches, semaphores, hooks, or test coordinators to control execution order.

### 13.1. Barriers to Force Contention

Pattern:
1. Launch two requests.
2. Let both read the same initial state.
3. Pause at a barrier.
4. Once both reach the barrier, release simultaneously.
5. Wait for both to complete.
6. Assert final state and invariants.

Pseudocode:

~~~java
CountDownLatch ready = new CountDownLatch(2);
CountDownLatch release = new CountDownLatch(1);

Callable<Result> attempt = () -> {
    Snapshot snapshot = service.readForTest();
    ready.countDown();
    release.await();
    return service.applyUsing(snapshot);
};

Future<Result> first = pool.submit(attempt);
Future<Result> second = pool.submit(attempt);

assertTrue(ready.await(5, SECONDS));
release.countDown();

Result r1 = first.get(10, SECONDS);
Result r2 = second.get(10, SECONDS);

assertValidCombinedOutcome(r1, r2);
~~~

This is pseudocode. Snapshot-reading hooks should live in test harnesses or clean abstractions rather than adding test-only production APIs unnecessarily.

### 13.2. Use Deadlines Instead of Fixed Sleeps

Never use Thread.sleep hoping two requests collide. Sleeps make tests sensitive to host load and frequently flaky. Use barriers for synchronization and timeouts to avoid hangs.

### 13.3. Repeat Across Controlled Interleavings

Races can depend on ordering:
- A reads before B.
- B reads before A.
- A commits before B.
- B commits before A.
- One request times out while the other is committing.

Design a handful of meaningful interleavings rather than running thousands of random trials with no visibility into which schedules ran.

### 13.4. Do Not Assert Which Request Wins Unless Specified by Contract

When two buyers compete for the last item, either request may win. Assert:
- Exactly one succeeds.
- One request is rejected.
- Final inventory equals 0.
- One reservation/order created.
- No overselling.

Never hardcode that the first thread must win if no priority rule exists.

## 14. Testing Timeouts with Fake Clocks and Controlled Dependencies

To test deadlines and backoffs, control time rather than waiting in real time.

### 14.1. Fake Clocks

Use clock injection to:
- Set start time.
- Advance time in steps.
- Test deadlines.
- Test idempotency key expiry.
- Test retry schedules.
- Test lease expiration.

Never mutate the runner's system clock, which can disrupt other tests.

### 14.2. Controlled Providers

Provider fakes or mocks can simulate scenarios:
- Immediate success.
- Slower than deadline.
- Commit then drop response.
- Transient error.
- Permanent error.
- Receiving the same idempotency key multiple times.
- Returning the same provider reference on retries.

Fakes must maintain internal state to model side effects. A stateless stub that always returns timeouts cannot simulate a provider that already processed the request.

### 14.3. Distinguishing Response Timeouts from Operation Deadlines

A response timeout may limit only how long the client waits. An operation deadline limits how long the server keeps working. Tests must clarify:
- Does client timeout cancel server work?
- Does the server keep running after client disconnect?
- Is cancellation propagated to the provider?
- If side effects cannot cancel, how is the operation queried?

Never assume closing a client socket automatically rolls back server work.

## 15. Matrix of Timeout, Duplicate, and Concurrency Scenarios

A matrix ensures key failure points are covered.

| ID | Scenario | Initial Condition | Key Expected Result |
|---|---|---|---|
| TD-01 | Timeout before server receives request | No operation | Retry per contract, no duplicate side effects |
| TD-02 | Timeout after writing PROCESSING | Operation processing | Retry with same key returns PROCESSING or current status |
| TD-03 | Provider timeout before processing | No provider effect | Bounded retry per policy |
| TD-04 | Provider commits then response lost | Provider effect exists | Do not capture twice |
| TD-05 | DB commits then API response lost | Operation SUCCEEDED | Retry returns same operation result |
| TD-06 | Same key, same payload sent sequentially | Operation already exists | One business operation |
| TD-07 | Same key, same payload sent concurrently | Two contending requests | One operation claim |
| TD-08 | Same key, different payload | Key already used | Conflict, no new side effects |
| TD-09 | Two different keys for same order | Order payable once | Only one valid payment |
| TD-10 | Two requests reserve last stock unit | Available = 1 | Only one reservation |
| TD-11 | PAY and CANCEL run concurrently | Order PENDING | One valid transition per state machine |
| TD-12 | Consumer commits then crashes before ACK | Event already processed | Redelivery creates no duplicate effects |
| TD-13 | Lock timeout | Resource locked | No partial updates, contract error |
| TD-14 | Deadlock | Two cross-locking transactions | One rolls back, bounded retry |
| TD-15 | Key expires then old request returns | Retry window ended | Behavior per retention contract |
| TD-16 | Reconciliation sees provider success | Internal still UNKNOWN | Sync state without creating new transaction |

Tailor the matrix to your architecture. Not every system has payment providers, brokers, or inventory; keep scenarios matching actual risks.

## 16. Integrated Example: Order Placement, Inventory Hold, and Payment

Suppose a customer orders a product. The system:
1. Creates an order.
2. Reserves inventory.
3. Sends a payment authorization/capture request per policy.
4. Updates order state.
5. Emits a confirmation event.

Failures can strike between any two steps. Tests must define operation states and compensation/recovery behavior.

### 16.1. Invariants to Protect

- An order is never paid multiple times.
- One payment operation creates one logical capture.
- Inventory is never negative.
- A reservation is released at most once.
- Order is never PAID without confirmed payment per contract.
- Order is never CANCELLED alongside an unhandled payment success.
- ORDER_CONFIRMED events reflect committed state.
- Retries create no extra orders or reservations outside policy.

### 16.2. Failure Windows

| Failure Window | Possible State | Verification Focus |
|---|---|---|
| After order create, before reserve | New order | Retry creates no duplicate order |
| After reserve, before payment | Reservation exists | Timeout/retry does not hold stock repeatedly |
| Provider authorized, response lost | Provider effect may exist | Query / idempotent retry |
| Provider success, DB update failed | Provider success, order not PAID | UNKNOWN and reconciliation |
| DB commit, event publish failed | Order PAID, event unsent | Outbox redelivery |
| Event sent, consumer un-ACKed | Consumer may have committed | Deduplicate on redelivery |

### 16.3. Gherkin Scenario: Provider Captured Yet Response Lost

~~~gherkin
Scenario: Retry does not capture payment a second time after lost response
  Given order O-100 is in PAYMENT_PENDING state
  And the request carries idempotency key K-100
  And the payment provider will capture successfully and then close the connection
  When the client sends the payment request
  And the client receives a timeout
  And the client retries with the same payload and same idempotency key
  Then the system looks up or receives the same payment operation
  And only one capture is recorded at the provider
  And the order transitions to the state matching the confirmed result
  And no second payment operation is created
  And audits and traces link both requests to the same operation
~~~

This test needs a provider fake with an internal ledger to prove capture happened only once. Checking only that the retry API returned 200 is insufficient.

## 17. Detailed Scenarios and Expected Results

### 17.1. Timeout Before Server Processing

Preconditions:
- No operation record for key.
- Provider has not received request.
- Client sends request yet connection drops before server receipt.

Expected:
- No order/payment side effects.
- Contract-compliant retry can create operation.
- Only one operation created once retry succeeds.
- No orphaned PROCESSING record.

### 17.2. Timeout While Operation Is PROCESSING

Preconditions:
- Server claimed idempotency key.
- Worker awaits provider or internal processing.
- Client deadline expires before completion.

Expected:
- Client receives timeout or processing response per contract.
- Operation retains queryable status.
- Retrying with same key spawns no independent worker side effects.
- Operation eventually reaches terminal or reconciliation state.
- Does not remain PROCESSING indefinitely beyond SLA.

### 17.3. Timeout After Provider Success

Preconditions:
- Provider recorded payment.
- Response dropped before service received it.
- Internal database lacks final outcome.

Expected:
- Service does not assume provider failed to process.
- Looks up provider via reference or idempotency key.
- If retrying provider, uses the same provider idempotency identity.
- One payment operation recorded.
- Order updated per confirmed outcome.
- If lookup unavailable yet, retains uncertain state and queues reconciliation.

### 17.4. Two Requests with Same Key Arrive Concurrently

Preconditions:
- No existing operation key.
- Two requests share principal, endpoint, key, and payload.
- Both synchronized to attempt claiming the key together.

Expected:
- One operation claim succeeds.
- Other request references that operation.
- At most one provider side effect per business contract.
- Both responses match operation state.
- No 500 error from unique-key race.

### 17.5. Two Different Keys Pay the Same Order

Preconditions:
- Unpaid order.
- Two requests carry different keys.
- Both read order as unpaid.

Expected:
- Order state guard or unique business constraint allows only one logical payment.
- Other request receives conflict/already paid.
- Provider does not capture twice.
- Ledger and order state stay consistent.

Idempotency keys prevent retries of the same intent. They do not automatically block two separate intents from paying the same order. Business uniqueness or state transition guards are also needed.

### 17.6. Two Requests Claim Last Inventory Unit

Preconditions:
- SKU has available quantity equal to 1.
- Two distinct orders both request quantity 1.
- Both requests arrive concurrently at the update point.

Expected:
- One reservation succeeds.
- One reservation is rejected.
- Available quantity equals 0, never negative.
- Two orders are never confirmed simultaneously.
- Events reflect committed outcomes.

## 18. Assertions and Evidence to Collect

Each test should verify multiple evidence layers rather than just responses.

| Layer | Assertion |
|---|---|
| Client/API | Status, error code, operation ID, retry hints |
| Operation store | Single logical operation, accurate state and key |
| Database | Valid state transition, no partial updates |
| Provider | Single logical capture/authorization |
| Inventory | Accurate reservation/release counts, non-negative quantity |
| Event/outbox | Accurate events, no duplicate business effects |
| Consumer | Event IDs deduplicated |
| Audit | Actor, operation, outcome, and correlation |
| Observability | Requests/traces linking attempts |
| Cleanup | Fixtures and fault injections released |

### 18.1. Checking Side-Effect Counts

Key assertions:
- Payment operations per business reference equal 1.
- Successful captures equal 1.
- Active reservations equal 1.
- Inventory releases equal 1.
- Logical order confirmation events equal 1.
- Technical provider call count may exceed 1 on retries, yet all must share the same provider idempotency identity and create no new capture.

Distinguish technical call counts from business side-effect counts. One retried provider call may be valid whereas two captures are a bug.

### 18.2. Tracing Across Attempts

Each attempt gets its own Request ID, yet all should share:
- Idempotency key.
- Business operation ID.
- Correlation/workflow ID.
- Order/payment reference.

Traces must show which attempt created the operation, which received in-progress status, and which returned the final result.

### 18.3. Never Log Secrets

Never write raw credentials, payment tokens, or sensitive personal data into evidence. Record only permitted references, masked values, or fingerprints per policy.

## 19. Testing State Machines for Timeouts and Recovery

A state machine clarifies valid states and post-failure transitions.

Illustrative example:
- RECEIVED.
- PROCESSING.
- SUCCEEDED.
- FAILED.
- UNKNOWN.
- RECONCILIATION_REQUIRED.

### 19.1. Sample Transitions

| Current State | Event | Next State | Condition |
|---|---|---|---|
| RECEIVED | Claim accepted | PROCESSING | Key uniquely claimed |
| PROCESSING | Provider confirmed success | SUCCEEDED | Provider evidence exists |
| PROCESSING | Definitive rejection | FAILED | Failure confirmed terminal |
| PROCESSING | Timeout, outcome unclear | UNKNOWN | Insufficient evidence |
| UNKNOWN | Provider lookup success | SUCCEEDED | Reference matches operation |
| UNKNOWN | Provider lookup not found | Retry/FAILED per policy | Must specify lookup semantics |
| UNKNOWN | Reconciliation required | RECONCILIATION_REQUIRED | Cannot conclude automatically |

Never use "provider lookup not found" as proof an operation never ran if the provider has eventual consistency or lookup lag. Contracts must specify wait durations and lookup counts.

### 19.2. Invalid Transitions

Tests:
- SUCCEEDED does not revert to PROCESSING merely because the client retried.
- Terminal FAILED cannot jump to SUCCEEDED from an unrelated callback.
- Stale events do not overwrite newer state.
- Two workers cannot commit mutually exclusive transitions.
- UNKNOWN is not marked FAILED without basis.

### 19.3. Versions and Compare-and-Set

Versions or state predicates can ensure transitions happen only from expected states. Tests must verify updates fail when versions change and callers reload state rather than overwriting.

## 20. Retries, Backoff, and Circuit Breakers in Tests

Retries and circuit breakers can interact:
- Retries increase request volume while dependencies fail.
- Circuit breakers stop calling dependencies once errors cross thresholds.
- Half-open states permit limited probe requests.
- Overall deadlines may expire before retry budgets exhaust.

Tests must verify:
- Retries occur only for classified errors.
- Attempts never exceed limits.
- Backoff and jitter stay within allowed policy ranges.
- Open circuit blocks dependency calls.
- Half-open probes are bounded.
- Exceeded deadlines halt retries.
- No unintended multi-layer retry amplification.
- Operation state remains queryable.

### 20.1. Fake Schedulers

Use fake schedulers to advance time and verify retry intervals. Avoid asserting exact milliseconds when algorithms include jitter; assert valid ranges or inject deterministic jitter sources.

### 20.2. Retry Budgets

When many operations fail concurrently, systems may cap total retries to prevent load amplification. Tests create controlled batches of failing operations and verify budgets apply within scope without starving critical fresh requests outside policy.

## 21. Eventual Consistency and Reconciliation

When multiple systems update independently, state can be temporarily inconsistent. Tests must distinguish permitted transient states from mandatory final states.

### 21.1. Eventual Consistency

For example, the provider captured funds yet the order service has not updated to PAID. Briefly, the two systems differ. Contracts must define:
- Internal state shown to users.
- Maximum convergence window.
- Whether retries or other actions are allowed during convergence.
- Handling if convergence fails.

### 21.2. Reconciliation

Reconciliation compares internal operations against authoritative provider or ledger sources:
- Internal UNKNOWN, provider success.
- Internal PROCESSING too long, not found at provider.
- Internal SUCCEEDED, provider failed or reversed.
- Provider has transaction with no internal record.
- Amount or currency mismatch.

Tests need deterministic provider fixtures and must verify reconciliation creates no duplicate transactions, fixes state per policy, and writes audit trails.

### 21.3. Idempotent Reconciliation

Running reconciliation twice over the same data must not generate duplicate refunds, captures, or adjustments. The first pass may update records; the second must recognize the outcome is already applied.

## 22. Designing Fixtures and Cleanup for Integration Tests

Fixtures must allow controlling:
- Provider responses and provider ledgers.
- Operation stores.
- Order/payment/inventory states.
- Clocks and deadlines.
- Request concurrency.
- Event delivery and ACKs.
- Fault points.
- Correlation IDs.

### 22.1. Minimal Fixtures

A provider-commit-response-lost test may need only:
- One PAYMENT_PENDING order.
- One payment operation with an idempotency key.
- One fake provider logging captures in a ledger.
- One fault hook dropping responses after commit.
- One client retrying with the same key.
- Assertions reading provider ledger and database.

No need to seed full catalogs or customer histories if irrelevant to the rule.

### 22.2. Isolated Namespaces

Use distinct testRunId, order IDs, operation IDs, and provider references. Parallel tests must never share keys or delete each other's data.

### 22.3. Cleanup After Failures

Cleanup must:
- Stop remaining workers/requests.
- Cancel or reset fake provider state.
- Delete test-environment order/payment/ledger fixtures.
- Remove test-namespace events or subscriptions.
- Detach fault injection hooks.
- Verify no background jobs remain active.

If tests intentionally preserve evidence on failure, use TTLs and post-investigation cleanup workflows. Never purge shared queues or databases.

## 23. Common Test Design Mistakes

| Mistake | Why It Is Insufficient | How to Fix |
|---|---|---|
| Treating timeout as failure | Side effects may have committed | Inspect operation and provider states |
| Retrying with a new key | Each retry can spawn a new operation | Preserve idempotency key |
| Testing retries only sequentially | Misses concurrent key-claim races | Synchronize two requests to contend |
| Asserting only responses | Misses duplicate side effects | Inspect DB, provider, events, and ledgers |
| Mocking provider to always time out | Fails to simulate commit-then-lost-response | Stateful fake provider |
| Using sleeps for concurrency | Flaky under scheduler variance | Barriers/latches and controlled hooks |
| Relying solely on idempotency keys | Does not stop two different intents paying once | Business uniqueness/state guards |
| Retrying all errors | Causes load spikes and unwanted side effects | Classify retryable vs. permanent |
| Retrying at multiple layers | Amplifies request counts | Single retry owner or total budget |
| Ignoring payload mismatches | Keys reused wrongly | Fingerprints and conflict policies |
| Purging keys too early | Delayed requests create duplicate operations | Retention matching retry/reconciliation windows |
| Assuming exactly-once delivery | Brokers/providers can redeliver | Deduplication and idempotent effects |
| Skipping consumer commit-before-ACK | Redelivery can double-process | Inbox and transaction boundaries |
| Skipping lock timeout/deadlock tests | May hang or commit partially | Fault/lock integration tests |
| Skipping state transition checks | Two commands write conflicting states | State machines and compare-and-set |
| Running only once | Races may slip through | Multiple controlled interleavings |

## 24. Comprehensive Test Case Suite

| Test ID | Scenario | Core Expected Result |
|---|---|---|
| INT-TD-001 | Client timeout before server receipt | No side effects; retry per contract |
| INT-TD-002 | Client timeout while operation PROCESSING | Retry same key creates no new operation |
| INT-TD-003 | Provider timeout before processing | Bounded retries, no partial state |
| INT-TD-004 | Provider commits then response lost | One capture, retry returns same operation |
| INT-TD-005 | DB commits then response lost | Retry returns committed result |
| INT-TD-006 | Same key and payload, sequential | One business operation |
| INT-TD-007 | Same key and payload, concurrent | One operation claim |
| INT-TD-008 | Same key, different payload | Conflict, no second side effect |
| INT-TD-009 | Two different keys, same order | One payment per business invariant |
| INT-TD-010 | Two buyers contend for last stock | One reservation succeeds |
| INT-TD-011 | Concurrent PAY and CANCEL | One valid transition |
| INT-TD-012 | Consumer commits then loses ACK | Redelivery creates no duplicate effects |
| INT-TD-013 | Stale event arrives after newer event | State not rolled back outside policy |
| INT-TD-014 | Database lock timeout | No partial commit |
| INT-TD-015 | Deadlock between two transactions | Rollback and bounded retry |
| INT-TD-016 | Key expires then old request arrives | Behavior per retention contract |
| INT-TD-017 | UNKNOWN operation reconciled | State converges, no new payment created |
| INT-TD-018 | Reconciliation runs twice | No duplicate adjustments/refunds |
| INT-TD-019 | Circuit breaker opens | No provider calls while open |
| INT-TD-020 | Retry budget exhausted | Stops retrying, operation remains queryable |

Every test must attach project Requirement ID, Risk ID, Condition ID, and fixture ID. Table IDs are illustrative.

## 25. Workflow for Designing and Executing Integration Tests

1. Pick a workflow and define business invariants.
2. Map client, API, database, provider, broker, and consumer boundaries.
3. Enumerate failure windows before/after each commit or side effect.
4. Separate request identity from business operation identity.
5. Define idempotency scope, payload fingerprints, and retention.
6. Classify retryable, permanent, and unknown-outcome errors.
7. Identify contending concurrency pairs or groups.
8. Select synchronization mechanisms for reproducible interleavings.
9. Prepare stateful fake providers or controllable sandboxes.
10. Inject faults at specific fault points and verify faults fired.
11. Execute requests/retries/duplicates/concurrent actions.
12. Assert responses, operation state, database, provider, inventory, and events.
13. Run recovery/reconciliation if required by scenario.
14. Verify final invariants and side-effect counts.
15. Clean up resources, fault hooks, and workers.
16. Save evidence, traces, and results per test case.

### 25.1. Prioritizing Under Time Constraints

Prioritize high-consequence scenarios:
- Provider commits yet response is lost.
- Same key sent concurrently.
- Two different keys acting on the same business resource.
- Consumer commits yet loses ACK.
- Mutually exclusive commands running concurrently.
- Database commits yet response is lost.
- Repeated reconciliation or provider data drift.

Then expand to pre-processing timeouts, retry budgets, circuit breakers, key expiry, and dependency variants.

### 25.2. Completion Criteria

A test is conclusive only when:
- The fault point fired properly.
- Requests/attempts finished or hit deadlines.
- Final state was read from authoritative sources.
- Side-effect counts were verified.
- Invariants remained intact.
- Evidence links all attempts.
- Cleanup completed or leftover resources were logged.

## 26. Test Result Report Template

~~~text
Test Case ID: INT-TD-004
Requirement ID: REQ-PAY-009
Risk ID: RSK-PAY-03
Condition ID: COND-PAY-TIMEOUT-07

Scenario:
  provider captures payment
  response is dropped before API receives it
  client retries with same idempotency key

Fixture:
  runId: RUN-TEST-041
  orderId: ORDER-TEST-100
  idempotencyKey: KEY-TEST-100
  providerReference: PROVIDER-TEST-100

Fault:
  faultPoint: FP-03
  injected: true
  observed: provider commit succeeded, response dropped

Attempts:
  attempt 1: timeout
  attempt 2: success/result recovered

Expected:
  one logical payment operation
  one provider capture
  order state follows confirmed provider result
  no duplicate success event
  both attempts share operation identity

Actual:
  operation count: <observed>
  capture count: <observed>
  order state: <observed>
  event count: <observed>

Evidence:
  request IDs: <references>
  correlation ID: <reference>
  provider ledger: <reference>
  database snapshot: <reference>
  trace: <reference>

Result: PASS / FAIL / BLOCKED
Cleanup: PASS / FAILED / PENDING
~~~

Never put credentials, payment secrets, or real personal data in reports. Use synthetic IDs and permitted references.

## 27. Review Checklist

**Timeouts and retries**
- Is it clear whether timeout happens before or after server receipt?
- Are response timeouts distinguished from operation deadlines?
- Are timeouts tested after provider commit and after database commit?
- Does the retry policy classify errors clearly?
- Are attempt counts, elapsed time, and retry budgets bounded?
- Are backoff/jitter tested via controlled clocks/schedulers?
- Do retries preserve idempotency identity?

**Duplicates and idempotency**
- Are Request ID and operation identity distinguished?
- Is key scoped by principal/tenant/operation?
- Are same-key same-payload requests processed once logically?
- Does same-key different-payload raise a clear conflict?
- Are concurrent same-key requests tested?
- Is key retention sufficiently long?
- Is business uniqueness tested when two distinct keys target one resource?

**Concurrency**
- Are invariants and contended resources identified?
- Are lost updates, double spend, or overselling tested where applicable?
- Are interleavings controlled via barriers/latches?
- Are lock timeouts, optimistic conflicts, or deadlocks tested?
- Are mutually exclusive business commands tested?
- Do tests avoid hardcoding winners unless specified by contract?

**Events and recovery**
- Do consumers handle redelivery idempotently?
- Are inbox/outbox checked at transaction boundaries?
- Are event ordering/versions defined?
- Does UNKNOWN have lookup or reconciliation paths?
- Does repeated reconciliation create no duplicate side effects?
- Is final state verified against authoritative sources?

**Evidence and test operations**
- Is fault injection verified to have fired?
- Are response, database, provider, inventory, and events checked?
- Can attempts be linked via operation/correlation IDs?
- Do fixtures have isolated namespaces?
- Do tests use fake clocks and controlled dependencies where appropriate?
- Does cleanup stop workers and detach fault hooks?
- Is evidence free of secrets?

## 28. Conclusion

Designing tests for timeouts, duplicate handling, and concurrency starts by determining what occurred at each boundary rather than inferring business outcomes solely from client responses. Timeouts can strike before processing, mid-processing, or after side effects commit; retries must use stable operation identities protected by idempotency, uniqueness, or lookup mechanisms.

For concurrency, define invariants, create controlled interleavings, and check combined final states after all requests finish. In distributed systems, verify providers, databases, outboxes/inboxes, consumers, and reconciliation; distinguish technical call counts from business side effects. With explicit fault points, isolated fixtures, concrete expectations, and cross-attempt evidence, teams can uncover duplicate transactions, lost updates, overselling, and partial states through reproducible, traceable scenarios.
