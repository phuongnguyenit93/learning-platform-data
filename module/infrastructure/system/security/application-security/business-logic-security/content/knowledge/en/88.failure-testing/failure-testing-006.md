# Testing failures between parts of a transaction (Partial transaction failure)

An order confirmation operation may update state, reserve inventory, create a payment request, and emit events. If a failure occurs between steps, the system might hold inventory with no operation left to recover, double-charge on retry, or return items to stock while payment could still succeed.

In the **Failure Testing** chapter of the Business Logic Security module, partial transaction failure testing examines fault scenarios in which part of a **business workflow** has taken effect while another part remains incomplete or has an uncertain outcome. The goal is to preserve business invariants, object-level authorization, and recoverability at every boundary.

## 1. Understanding "partial" accurately

### 1.1. Do not assume a database commits half a transaction

Inside an atomic local transaction, changes enclosed in the transaction must commit together or roll back together under the storage engine's guarantees. An exception between two write statements does not mean the first statement committed while the second did not.

Partial failures commonly arise because:

- The writes actually reside in separate transactions.
- One step runs outside the transaction due to configuration, threading, or a different connection.
- Sending email, calling payment, or publishing messages directly is not inside the database transaction.
- Commit succeeded, yet the caller did not receive acknowledgment.
- One workflow step committed while a later step failed or has not run yet.
- The process crashed before recording the result of an external effect.

If two rows inside a truly atomic single transaction leave only one row present after a failure, investigate transaction boundaries, read sources, and system assumptions. Do not treat that state as normal and mask it with retries.

### 1.2. Three outcome categories to distinguish

| Outcome | Meaning | What must NOT be inferred |
|---|---|---|
| Confirmed rolled back | Changes inside that transaction did not commit | All external systems were also undone |
| Confirmed committed | Local changes are durable under used guarantees | Entire workflow and side effects completed |
| Commit outcome unknown | Lost response or failure at confirmation boundary | Operation definitely failed and can be recreated from scratch |

HTTP 500, timeouts, or closed connections do not prove rollback. This is an easy point to abuse: a client resends with a different key while the first attempt already took effect.

### 1.3. Learning objectives

After this lesson, you will be able to:

- Map transaction boundaries and side effects of a business operation accurately.
- Choose fault-injection points pre-commit, post-commit, and around external systems.
- Verify rollback via committed data, not merely exceptions.
- Resolve uncertain outcomes without creating extra effects.
- Test outbox, idempotency, state machines, and compensation.
- Distinguish safety from recovery liveness.

## 2. Running model: order confirmation and payment

Fixture:

- Order ORD-A belongs to user A and tenant T1.
- Order is APPROVED, version 7; approved content is bound to the version.
- Server-accepted price is 195,000 VND; never take a new price from retry requests.
- Inventory holds one unit, with no reservation for the order yet.
- Each confirmation has an identified operation and idempotency key within a defined scope.
- Test payment adapter supports effect identifiers and deduplication per the fixture contract.

The flow splits into two local transactions and one external effect outside the database.

### 2.1. Transaction T1: accepting the intent

```text
Authenticate caller and authorization on ORD-A.
Verify APPROVED, version 7, quote, and business conditions.

T1:
    create operation PENDING_PAYMENT with intent fingerprint
    hold one unit of stock via reservation ACTIVE
    transition order to PAYMENT_PENDING
    create outbox PaymentRequested bound to operation
    persist idempotency key mapping to operation
COMMIT T1

Return operationId to caller.
```

All writes listed in T1 must commit together. If an actual design splits them across multiple transactions, intermediate states and dedicated recovery must be modeled explicitly.

### 2.2. External payment effect

A worker reads the event, verifies related data, and calls the payment provider using the operation's stable identifier. Externally, funds may be captured even if the worker receives no response.

Do not keep a database transaction open assuming rollback can undo a network call. A call placed inside a transaction method body still does not become part of the local atomic commit.

### 2.3. Transaction T2: recording success

```text
Valid payment evidence exists, matching operation, amount, and currency.

T2:
    record payment result with deduplication identifier
    transition operation to SUCCEEDED
    transition order to PAID
    transition reservation ACTIVE to COMMITTED
    create outbox OrderPaid
COMMIT T2
```

In this model, a COMMITTED reservation represents one unit of stock definitively allocated to a paid order. Physical warehouse dispatch is outside this lesson's scope.

T1's response confirms only that the intent was accepted; it does not prove T2 or payment completed. Replays must resolve back to the same operation; the contract may return current status or stored results per API.

## 3. Writing invariants by boundary

### 3.1. Local atomicity

If T1 rollback is confirmed:

```text
order remains APPROVED with initial business data
no new operation for that intent
no new reservation or leftover stock deduction
no committed PaymentRequested outbox for that intent
no successful idempotency mapping pointing to a non-existent operation
```

Audits for failed requests may exist outside this projection. The entire database is not required to match byte-for-byte.

If T2 rolls back, pre-T2 state must remain intact per model, yet external payment may already have taken effect. Do not assign an "unpaid" conclusion merely because local tables have not updated.

### 3.2. Inventory conservation

With a fixture having no restocking, no physical dispatch, and no out-of-model flows:

```text
initialStock = availableStock
             + quantity of ACTIVE reservations
             + quantity of COMMITTED reservations

availableStock >= 0
```

After T1, stock moves from available to ACTIVE. After T2, it moves from ACTIVE to COMMITTED, never returning to available.

If payment is confirmed failed with no remaining chance of taking effect per contract, a business-failure transaction may transition the reservation to RELEASED and return stock. RELEASED quantities then no longer count in ACTIVE or COMMITTED.

### 3.3. No duplicate effects

```text
each payment operation has at most one authorized capture effect

an order in the sample flow never has two competing operations
to collect the same payment obligation

replay creates no new operation, reservation, or charge
```

Two different idempotency keys must still obey the state machine and order-level constraints. Key deduplication alone does not prevent two differently keyed intents from charging the same order.

### 3.4. Do not announce false success

In this model:

- A PAID order must have verified payment proof and a corresponding COMMITTED reservation.
- A SUCCEEDED operation must not point to a payment with the wrong amount, currency, or tenant.
- OrderPaid outbox entries appear only alongside the success transition in T2.
- Retry payloads must not alter approved content or the server-accepted price.

The window where the payment provider captured funds while the order remains PAYMENT_PENDING is a possible intermediate state. It needs a recovery path—not a reason to return fake success or charge again.

### 3.5. Safety and liveness are two distinct properties

**Safety:** no double charging, no erroneous stock release, no PAID without evidence.

**Recovery/liveness:** an accepted operation is driven to a terminal state or routed to intervention within a defined deadline.

A system that leaves every operation in PENDING_PAYMENT forever may avoid double charging, yet still fails business progress. Tests must verify both.

## 4. State machines must represent uncertain outcomes

An illustrative set of operation states:

| State | Meaning |
|---|---|
| PENDING_PAYMENT | Intent accepted, no final outcome yet |
| PAYMENT_UNKNOWN | Payment may have taken effect, not yet determined |
| SUCCEEDED | Success evidence exists and corresponding local state committed |
| FAILED_NO_EFFECT | Grounds exist to terminate failed with zero capture effect |
| COMPENSATION_PENDING | Effect occurred and requires compensation per rules |
| COMPENSATED | Compensation effect confirmed |
| MANUAL_REVIEW | Cannot decide safely within automated recovery scope |

States require evidence and transition rules, not merely adding enum values.

### 4.1. UNKNOWN is not FAILED

After a timeout calling payment, a worker can:

- Query by the payment provider's operation identifier.
- Resend the same intent with the same external idempotency key if protocol permits.
- Receive verified callbacks.
- Wait/reconcile until a deadline and escalate to intervention.

A "not found" result on a system with observation latency does not prove no charge occurred. Policy for confirming no-effect must rest on guarantees of the actual protocol.

Do not release a reservation back to available just because a client timed out while a payment might still surface. If a business timeout and release policy exist, coordinate terminating/reversing the external effect or model the pending obligation explicitly.

### 4.2. Compensation does not erase history

If funds were captured and must be refunded, a refund is a new effect with its own identifier and deduplication. It does not make the prior charge never have happened.

Tests should distinguish:

```text
FAILED_NO_EFFECT: no capture effect occurred
COMPENSATED: capture occurred and compensation effect was confirmed
```

Do not reset everything back to pre-T1 state and report "rollback succeeded." Fees, latency windows, obligations, and audit trails may still require business handling.

## 5. Choosing fault-injection points by occurred effects

A test case must state clearly **where the fault occurs, which data is durable, which external effects occurred, and what must hold after recovery**. Writing only "database error" or "payment timeout" is insufficient to specify expected outcomes.

In the table below, "fault injection" is an action of the test harness in a controlled environment. It is not a capability business APIs expose arbitrarily to clients.

| Code | Fault injection point | What to check immediately after fault | What to check upon recovery |
|---|---|---|---|
| F01 | After creating operation, before remaining T1 writes | Once rollback confirmed, no orphaned operation remains | Retry can create a valid operation; no events emitted for rolled-back try |
| F02 | After reserving stock, before creating outbox or key mapping in T1 | Order, operation, stock, reservation, and idempotency all roll back together | A retry does not reserve extra stock from leftover records |
| F03 | After final write of T1, before COMMIT | After rollback, business projection returns to pre-T1 | No worker calls payment from an uncommitted intent |
| F04 | Database committed T1, but response to client lost | One operation and ACTIVE reservation persist; do not infer rollback from timeout | Same key finds existing operation; different key also does not double-collect same obligation |
| F05 | Broker accepted event, relay stopped before marking sent | Event can be republished | Consumer receives duplicate without creating extra business effect |
| F06 | Worker picked up event then died before calling payment | Operation has no final outcome; reservation not arbitrarily released | Lease or reclamation allows resuming with the same identity |
| F07 | Payment provider captured funds, response severed | Stub ledger has one capture; local may still be pending or unknown | Safe lookup/retry finds that exact capture; no second charge spawned |
| F08 | Worker has success evidence, but a write in T2 fails | T2 rolls back entirely; external capture still exists | Evidence is re-ingested and T2 completes business-wise exactly once |
| F09 | T2 committed, worker died before message ACK or API response | Order PAID, operation SUCCEEDED, reservation COMMITTED coexist | Redelivery, callback, and retry neither regress state nor charge extra |
| F10 | Refund took effect, response or confirmation write lost | Not concluded COMPENSATED solely from sending request | Recover same refund operation; verify single refund effect |
| F11 | Stale callback arrives after success callback or after compensation | Terminal state not overwritten backward by stale info | Merge evidence per rules, preserve history, reconcile conflicts |
| F12 | External idempotency key retention may expire while outcome unknown | Do not treat old key as infinite deduplication guarantee | Stop retries risking new effects; reconcile or route to MANUAL_REVIEW |

For F01–F03 and F08, repeat the test at **each write** inside the corresponding transaction. A failpoint after one statement does not cover every failure path: another branch might use a separate connection or transaction.

For F04, the cut point must genuinely sit after database commit. Throwing an exception before `COMMIT` tests a different branch. Let the application finish writing and cut the response at a test proxy, or pause the process at a post-commit hook before sending the response.

### 5.1. Lost ACKs happen in two different places

- **Relay -> broker:** broker accepted the message, relay does not know; relay may republish.
- **Worker -> broker:** worker processed the message, broker did not receive ACK; broker may redeliver.

Therefore, counting publish calls or handler runs is insufficient to establish business bugs. Count operations, logical events, reservations, and actual payment effects by stable identifier.

## 6. Preparing a test harness with proper observability

### 6.1. Minimum components

A useful integration suite for this model includes:

1. A database with transactions, constraints, and concurrency mechanics matching the implementation under test.
2. Application execution passing through the real transaction management layer rather than calling a mock repository.
3. Named failpoints at boundaries for data writes, commits, provider calls, and ACKs.
4. A payment stub with its own ledger, persisting external key -> effect mappings and supporting result lookups.
5. An outbox relay/consumer capable of pausing, stepping, and delivering duplicate or delayed messages.
6. A test clock, barriers, or latches to control timeouts, leases, and execution ordering.
7. An observer reading committed data and reconciling against the provider stub's ledger.

The stub's ledger must survive restarts of the application under test. Resetting both the application and the ledger erases evidence of occurred charges and can report false passes.

The stub should simulate at least three independent behaviors:

```text
reject_before_effect:
    decline per contract, create no charge

effect_then_response:
    record one charge, return success proof

effect_then_drop_response:
    record one charge, then cause caller to time out
```

The third behavior differs from throwing a timeout before recording a charge. Simulating timeouts only before effects misses the most dangerous point of partial transaction failure.

### 6.2. Choosing the right fault mechanism

| Fault mechanism | What it verifies | Caveat to remember |
|---|---|---|
| Throwing exception at failpoint | Error-handling path and rollback per transaction config | Process can still run `catch`/`finally` |
| Stopping process and restarting | Recoverability from durable data | Cannot rely on in-memory cleanup |
| Cutting response after downstream effect | Handling unknown outcomes | Must have evidence downstream actually created the effect |
| Redelivering or reordering messages | Idempotency, state machine, stale info handling | Does not replace database rollback testing |
| Pausing worker until lease expires | Contention between stale worker and taking-over worker | Expired lease does not prove old network call was canceled |

Do not use a Java exception to claim crash recovery has been verified. The two scenarios can take different cleanup paths.

### 6.3. Reading data independently of the transaction under test

Seed fixtures and commit before invoking the flow under test. After the fault, wait for the application transaction to finish and use a fresh observation connection/transaction to read state.

Do not wrap the entire test in an outer transaction and let the framework roll back at test end. That can mask whether the application actually committed, prevent outboxes from appearing, or misrepresent writes across separate connections.

Snapshot fields must belong to a consistent read image or be read after coordinating writers to pause. Reading multiple tables sequentially while workers still run can stitch together different points in time into a false "half-committed" state.

Atomicity and grouping statements with transactions are illustrated in [PostgreSQL's Transactions documentation](https://www.postgresql.org/docs/current/tutorial-transactions.html). When applying to a specific system, verify the exact transaction boundaries the application actually opens.

## 7. Three test examples from rollback to recovery

The Java snippets below are **JUnit-style pseudocode** expressing the test contract; `env`, `observer`, `faults`, and helpers are illustrative components, not a library API or standalone runnable program. Assume the fixture has order ORD-A from section 2, the provider stub persists its ledger across restarts, and tests are data-isolated.

### 7.1. Failure inside T1 must roll back the entire projection

```java
@Test
void loiSauGiuKhoKhongDeLaiDuLieuMoCoi() {
    var fixture = env.seedAndCommitApprovedOrder("ORD-A", "A", "T1");
    env.pauseAsyncWorkers();
    var before = observer.businessSnapshotFromPrimary(fixture);

    faults.throwOnceAt("AFTER_RESERVATION_WRITE_BEFORE_T1_COMMIT");

    assertThrows(InjectedFailure.class, () ->
        env.application().confirm(fixture.command(), "confirm-k1")
    );
    env.awaitConfirmedRollbackOfApplicationTransaction();

    var after = observer.businessSnapshotFromPrimary(fixture);
    assertEquals(before, after);
    assertEquals(0, observer.operationsForOrder("ORD-A").size());
    assertEquals(0, observer.paymentRequestedEventsFor("ORD-A").size());
    assertEquals(0, env.providerLedger().captureEffectsFor("ORD-A"));
}
```

`businessSnapshotFromPrimary` reads only data within the defined business projection, excluding sequences, log timestamps, or failed-request audits. `awaitConfirmedRollbackOfApplicationTransaction` is a harness transaction-observation hook, not an inference from HTTP 500.

After verifying rollback, remove the failpoint and resend the same key. That run must accept one valid intent, reserve exactly one unit of stock, and create one logical outbox entry. If the key stays stuck in "processing" with no operation or lease to recover, the test still catches a defect even if inventory rolled back properly.

### 7.2. Capture then timeout: restart must not charge extra

```java
@Test
void matPhanHoiSauThuTienVanPhucHoiCungOperation() {
    var fixture = env.seedAndCommitApprovedOrder("ORD-A", "A", "T1");
    env.pauseAsyncWorkers();
    var accepted = env.api().confirm(fixture.command(), "confirm-k2");
    var operationId = accepted.operationId();

    env.provider().captureThenDropResponseOnce(operationId);
    env.runPaymentWorkerOneAttempt(operationId);

    assertEquals(1, env.providerLedger().captureEffectsFor(operationId));
    assertFalse(observer.operation(operationId).isSucceeded());
    assertEquals("PAYMENT_PENDING", observer.order("ORD-A").state());
    assertEquals("ACTIVE", observer.reservationFor(operationId).state());

    env.restartApplicationKeepingDatabaseBrokerAndProviderLedger();
    var replay = env.api().confirm(fixture.command(), "confirm-k2");
    assertEquals(operationId, replay.operationId());

    env.recovery().runUntilTerminal(operationId, env.testDeadline());

    assertEquals("SUCCEEDED", observer.operation(operationId).state());
    assertEquals("PAID", observer.order("ORD-A").state());
    assertEquals("COMMITTED", observer.reservationFor(operationId).state());
    assertEquals(1, observer.operationsForOrder("ORD-A").size());
    assertEquals(1, env.providerLedger().captureEffectsFor(operationId));
    assertEquals(1, observer.logicalOrderPaidEventsFor(operationId).size());
}
```

Recovery paths may query outcomes or resend the same external key within the provider's guaranteed window. Thus do not force provider call count to equal one: **one effect** and **one network call** are different counts.

In this test, the provider stub supplies verifiable results, so the required terminal state is SUCCEEDED. For a fixture deliberately making evidence unrecoverable, the expected result must be MANUAL_REVIEW on time alongside the no-extra-charge invariant; do not tweak assertions to fit whatever outcome happens to appear.

### 7.3. T2 committed then ACK lost: duplicate messages create no new effect

```text
Given:
    T1 committed, provider captured funds exactly once
    worker received valid payment evidence

When:
    run T2 until database confirms commit
    stop worker before message ACK
    restart and redeliver that exact message
    simultaneously deliver duplicate success callback for the same payment

Then:
    order remains PAID, operation remains SUCCEEDED
    reservation remains COMMITTED, availableStock equals 0
    only one capture and one logical payment record recorded
    only one logical OrderPaid bound to that state transition
    no refund created and no transition back to PAYMENT_PENDING
```

"One logical OrderPaid" means one event ID bound to one state transition. Outbox relays may send multiple copies of that event ID; the requirement on consumers is not creating duplicate effects like shipping twice.

## 8. Testing mechanisms commonly used to handle failures

### 8.1. Transactional outbox

Writing business state and the outbox in the same transaction avoids the gap where "the database updated while the event-publishing intent was lost." Relays can still republish, so consumers must handle duplicates. These two properties are presented in [AWS Prescriptive Guidance on transactional outbox](https://docs.aws.amazon.com/prescriptive-guidance/latest/cloud-design-patterns/transactional-outbox.html).

Assertions applicable to this lesson's model:

- T1 rolls back -> no committed PaymentRequested and no external charge.
- T1 commits while relay crashes -> outbox retains sufficient data or trace to resend.
- Relay publishes successfully then crashes -> same event ID redelivered safely.
- T2 rolls back -> no OrderPaid published for uncommitted transitions.
- T2 commits -> OrderPaid eventually processed within the fixture's recovery deadline.

If the consumer uses an inbox/dedup record for local database changes, test writing the dedup record in the same transaction as those changes. Writing "processed" before the effect commits can drop work; writing it afterward in another transaction can permit duplicate effects.

A database inbox does not cover external payment effects. That step still requires durable operations, external idempotency, and/or corresponding outcome-lookup protocols. Do not infer workflow-wide exactly-once merely from having an outbox or deduplicating broker.

### 8.2. API and provider idempotency

The two idempotency layers serve different roles:

| Layer | Typical identifier | What to test |
|---|---|---|
| Intent-receiving API | Defined scope, client key, fingerprint | Replay of same intent finds operation; different content rejected |
| Worker calling provider | Provider account, action, and operation's durable external key | Restart/redelivery does not change key for the same effect |
| Callback/consumer | Provider event ID and/or effect ID with scope | Duplicate messages do not re-record or re-execute effect |
| Refund | Refund operation and dedicated compensation-effect key | Refund retries do not refund beyond allowed amount |

Scope can include tenant, principal, and operation type per API contract; it must suffice to avoid returning someone else's results. Fingerprints must bind canonical intent such as order, approved version, amount, currency, and operation type. Never let a client-sent key replace business validation.

Variants requiring explicit assertions:

1. Same key, same fingerprint, currently pending -> same operation or "in progress" response per contract, creating no extra effects.
2. Same key, changed order/amount/currency -> conflict rejection, original operation unmodified.
3. Different key, same order still PAYMENT_PENDING or PAID -> state machine/business constraints block competing operations.
4. Same key string in another tenant -> no access to original tenant's data; behavior isolated by published scope.
5. Local key expired or cache cleared -> durable business data still prevents re-confirming an already-processed order.
6. Worker lease expires and reruns -> external key and fingerprint of the same operation are not regenerated.

Do not assume every provider shares identical semantics. For example, [Stripe Idempotent requests](https://docs.stripe.com/api/idempotent_requests) describes for API v1 saving responses after endpoint execution starts, possibly replaying 500 errors, matching parameters, and permitting key pruning after a minimum retention time. Retry guarantees must match the exact API integrated.

With outcomes still unknown, deduplication window expiration is not the time to auto-generate a new key. [Stripe Advanced error handling](https://docs.stripe.com/error-low-level) also distinguishes lost responses from failed outcomes and requires reconciliation when retries cannot occur within the guarantee window. Applied to this model, test F12 must verify stopping requests that risk double-charging.

### 8.3. Concurrency and version control

A transaction with proper atomicity can still let two individually valid operations jointly violate an invariant when running concurrently. Designs need mechanisms like conditional updates, locks, unique constraints, or isolation with proper retries; tests must exercise those actual mechanisms.

A test schedule can be coordinated as follows:

```text
Request R1 using key K1 reads order ORD-A at APPROVED, version 7.
Request R2 using key K2 also reaches ORD-A's contention boundary.
Allow requests to proceed in order controlled by harness barriers.

If design locks before reading:
    verify the later request genuinely waits or is rejected properly;
    do not require both to acquire the same lock before releasing the barrier.

If design uses optimistic concurrency:
    verify updated row counts and version-conflict handling.

Observe after commit:
    only one operation owns executing this payment obligation;
    only one ACTIVE reservation and non-negative inventory;
    the remaining request emits no new effective PaymentRequested.
```

Next, make R1 lose its response after T1 and let R2 retry. This combination tests whether recovery paths omit locks or version checks enforced on normal paths.

When the database reports a deadlock or serialization conflict and guarantees the transaction aborted, retrying the entire transaction per policy is valid. If COMMIT outcome is uncertain, resolve the old operation first; do not share a single "retry any exception" branch.

### 8.4. Leases and stale workers

Let worker W1 begin calling the provider and pause until its lease expires. W2 reclaims the work and proceeds. Then let W1 resume with a late response.

Tests must prove:

- W1 and W2 use the same identifier for the effect under recovery.
- Takeover enforces fencing/version checks or equivalent so the stale worker cannot overwrite newer state.
- An old response reporting pending/failed does not regress SUCCEEDED or COMPENSATED.
- Lease expiration does not cause the system to infer W1's charge definitely never happened.

Database fencing does not block requests already sent to the provider. Both protection layers must be tested where each takes effect.

## 9. Combining infrastructure faults with business logic abuse

An accidental fault becomes a security issue when users can actively induce or exploit an inconsistency window. You do not need to prove users can crash the database; they can drop connections, send duplicates, swap keys, or act concurrently while the system is slow.

### 9.1. Changing prices or bypassing approval during retries

After F04 or F07, resend the request with the same key but lower price, altered currency, different order ID, or different version. The new request must be rejected under conflict rules; original data must remain untouched and effect counts must not increase.

Next, send a different key with similar changes. State machines and approved-content bindings must still apply; a new key grants no right to bypass approval. If business rules allow editing an order post-approval, a new version/approval flow must be created and pending obligations resolved per policy before charging the new intent.

Specifically, test cases where order version changes between condition-read and write. Having "checked APPROVED at the start of the request" is insufficient if the write neither binds the version nor locks relevant data properly.

### 9.2. Reading or recovering operations without authorization

Take fixture A's operation ID or idempotency key string, then call the API as user B in another tenant:

- Fetch operation status.
- Replay order confirmation command.
- Cancel or request a refund.
- Call operational retry/recover endpoints if exposed.

Every call must enforce object-level and functional authorization per policy. Do not return cached responses containing A's data before checking authorization; idempotency keys and operation IDs are not proof of ownership.

If permissions are revoked after an intent was accepted, split two questions: may B/current caller view or issue new commands, and should the worker continue an already-accepted obligation? Answers follow published business policy. Do not assume losing a login session excuses failing to reconcile a captured charge.

### 9.3. Forged, duplicate, and out-of-order callbacks

Test callbacks with invalid signatures/sources, valid event IDs with wrong tenant, wrong operation, wrong amount/currency, or effect IDs already bound to another operation. Never transition to PAID or emit OrderPaid from such invalid data.

After a success callback, deliver a stale pending or failed callback. State must not regress merely because a message arrived later. Merge rules must rely on provider semantics and evidence of the exact effect, not simply "last response wins."

For a valid late success callback arriving after the system released inventory under a different policy, an explicit obligation-handling path is needed: valid re-allocation, compensation, or intervention. Do not mark PAID without stock and count the test as passing. In this lesson's base model, while a capture remains unknown, reservations must not be released merely on timeout.

### 9.4. Abusing compensation to claim double benefits

Inject a failure after capture and send repeated cancel/refund requests in parallel with callbacks and recovery workers. Inspect capture ledger, refund ledger, and order state:

```text
for a single-capture flow with no other adjustments:
    total confirmed refunded <= refundable captured amount

refund with uncertain outcome:
    do not create a new refund solely because prior call timed out

COMPENSATED:
    proof exists of refund for the exact obligation and local data committed
```

If fees, partial refunds, or multiple adjustment types exist, redefine the formula under that policy. Do not use a single refund count to represent every business model.

## 10. Evaluation criteria and evidence

### 10.1. Evaluating at fault time and after recovery

Each case should have two assertion groups:

| Timing | Safety assertions | Liveness assertions |
|---|---|---|
| Immediately after fault, once commit boundary established | No half-written local data in transaction; no unauthorized or duplicate effects | Operation/outbox/lease or trace needed for designed recovery path exists |
| During retry/reconcile | Invariants continue holding at coordinated checkpoints | No infinite retry loops or dropped operations |
| At test deadline | No double charge, no double refund, no false success | Reaches expected terminal state or MANUAL_REVIEW per fixture and policy |

Safety assertions are verified throughout the coordinated schedule, not only after the system "settles." A duplicate charge immediately refunded still violates this model's no-double-charge invariant.

Deadlines are fixture/contract values, not fixed `sleep` calls assuming work finished. Prefer bounded condition waits, controllable clocks, and traces explaining what is awaited. If a deadline expires without reaching expected state, the test must fail with reproducible evidence.

### 10.2. Observation dataset

Record by case ID, tenant, order ID, operation ID, event ID, and provider effect identifier. Retain at least:

- Failpoint, execution order, and crashes/restarts.
- States/versions of order, operation, and reservation before fault, after fault, and after recovery.
- Related outbox/inbox snapshots and redelivery counts.
- Counts, amounts, currencies, and identifiers of captures/refunds in the stub ledger.
- Intent fingerprint, accept/reject/replay decisions, and external outcome proof.
- State-transition decisions, reconciliation times, lease/fencing versions, and intervention triggers if any.

Do not log card data, auth tokens, or secrets to prove invariants. In reports, use test identifiers or appropriately masked values.

Do not count only payment rows in the application database. A charge that occurred externally without local recording is precisely the scenario to catch; the external ledger is an independent observation source in this fixture.

### 10.3. Template for a reproducible case

```text
Case: F07-capture-response-lost
Fixture: ORD-A, tenant T1, APPROVED v7, stock=1, amount=195000 VND
Intent: confirm exact approved version, client key=confirm-k2
Fault injection: provider records capture then drops response exactly once
Post-fault checkpoint:
    provider has 1 capture; order PAYMENT_PENDING; reservation ACTIVE
Recovery:
    restart app keeping DB/broker/provider ledger
    replay same intent; allow worker to look up valid outcome
Final expectations:
    same operation; SUCCEEDED; PAID; reservation COMMITTED
    1 capture; 0 refunds; 1 logical OrderPaid; stock available=0
Limits:
    per fixture deadline; do not assume retries work past provider TTL
    do not require each message or network call to appear only once
```

## 11. Mistakes that make tests pass while bugs slip through

| Mistake | Why safety is unproven | How to fix the test |
|---|---|---|
| Only asserting HTTP 500 or exception | Unknown whether transaction committed or provider captured | Read durable state and external ledger |
| Mocking timeout before creating effect | Misses capture-succeeded-but-response-lost branch | Add effect-then-drop-response mode |
| Checking only one write in a transaction | Another branch might use a separate transaction or commit early | Place failpoints after each critical write |
| Only resending the same key | Fails to test users changing keys to bypass order constraints | Add different-key/same-obligation and concurrency cases |
| Setting FAILED after every timeout | Unknown treated as definitely uncharged | Check evidence before transitioning or releasing stock |
| Restart wipes the stub's ledger | Initial charge disappears from observability | Persist ledger across app restarts |
| Reading multiple tables while workers run without consistent snapshot | Stitches different points into a false violation | Coordinate checkpoints or use consistent read views |
| Observing only terminal state | Invariant-breaking effects could have occurred and been compensated | Inspect effect history and intermediate checkpoints |
| Allowing test to pass on any pending/manual/final state | Masks recovery failures with overly broad assertions | Define exact outcomes and deadlines before running |
| Treating passing mock tests as proof real transactions are safe | Mocks verify neither commits, isolation, nor out-of-process effects | Add integration tests and execution evidence at stated boundaries |

## 12. Applied exercises

1. For your order-confirmation flow, list every write and side effect; mark the exact transactions enclosing them.
2. Write invariants for inventory, amounts, object-level permissions, and approved content; state whether they apply immediately or after a recovery checkpoint.
3. Select three representative cases: rollback before T1 commit, lost response after T1 commit, and capture then lost response. Each case needs its own observation data and terminal outcome.
4. Add two concurrent requests using different keys for the same order. Prove only one payment obligation executes.
5. Inject a refund timeout after funds were refunded. Explain why retries require the same refund operation and which proof permits transitioning to COMPENSATED.
6. Keep an unknown outcome past the provider's deduplication window. Identify the automatic stop point, remaining obligations, and handoff data for intervention.

A complete solution must explain **which effects actually occurred, what remains unknown, why retries create no extra benefit, and which mechanism drives the workflow to a verifiable outcome**.
