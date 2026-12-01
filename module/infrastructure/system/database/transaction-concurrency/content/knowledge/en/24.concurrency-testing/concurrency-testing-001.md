# Choosing Invariants and Concurrency Scenarios to Test

Concurrency testing is valuable when it proves that multiple interleaved transactions still preserve business rules. Simply checking that each request returns HTTP 200, that each SQL statement throws no exception, or that each transaction can COMMIT is not enough. A system can return success for every request and still oversell inventory, create two records for the same identifier, lose an update, or leave business state in an invalid combination.

Test design should start from **invariants**: what must always remain true in every committed state? From each invariant, identify the operations that can alter it, the transactions that can run concurrently, the dangerous interleaving orders, and the outcomes that must be verified. Following this approach ensures the test suite reflects business risk rather than merely mirroring a list of APIs or SQL statements.

This lesson explains how to choose invariants, translate them into contention scenarios, build controlled execution schedules, define oracles to determine pass/fail, and build a repeatable test suite against a real database.

## 1. Start from Rules That Must Always Hold True

### 1.1. An Invariant Is a Condition True Across Every Valid State

An invariant is a condition that data must satisfy before and after every committed transaction. It describes which states are allowed to exist, not how a function is written.

Examples:

- Inventory quantity is never negative.
- The total debits and credits of a journal entry balance.
- An invoice number belongs to only one invoice within an organization's scope.
- A room does not have two overlapping active bookings.
- An order cannot be both shipped and cancelled.
- Each business message produces at most one confirmed side effect.
- An account cannot have two active default records of the same type.
- Every child row must reference a parent row that is still valid according to business rules.

If a condition cannot be stated in clear language, the development team will struggle to know which contention schedules to construct and how to verify the results.

### 1.2. Distinguish Invariants from Execution Procedures

Example of selling a product:

- Procedure: read inventory, check quantity, create order, deduct stock.
- Invariant: confirmed inventory is non-negative; each order deducts stock only once; a confirmed order must have line items and valid quantities.

A test that only verifies the ordering function calls all four steps can still miss a race condition between the read step and the write step. An invariant describes the outcome that must hold even if two requests interleave in any order.

### 1.3. Express Invariants as Testable Conditions

From the business description, translate into a checkable expression or query.

Examples:

| Rule | Checkable Form |
|---|---|
| Non-negative inventory | For every SKU, available_quantity >= 0 |
| Each normalized email belongs to one customer per tenant | No two rows share the same (tenant_id, normalized_email) |
| Journal entry balances | For each journal_entry, sum of debit = sum of credit |
| A person has only one ACTIVE registration for an event | No duplicate (event_id, customer_id) pairs in the ACTIVE set |
| A message does not grant rewards twice | Each message_id has at most one corresponding ledger entry |
| A shipped order cannot be directly cancelled | No order has both SHIPPED and CANCELLED states |
| No overlapping room schedules | For the same room_id, no two ACTIVE intervals intersect |

The expression must accurately reflect the scope, status, normalization rules, and data semantics. For instance, checking raw emails might miss two values differing in case that represent the same identity under policy.

### 1.4. Invariants Can Span One Row or Multiple Rows

**Single-row invariants** are usually easy to express with CHECK constraints or data types:

- quantity >= 0.
- status belongs to the allowed set of values.
- end_time > start_time.

**Multi-row invariants** require concurrency attention:

- A code appears only once.
- A customer has only one unpaid invoice.
- No two bookings overlap.
- Total allocated seats do not exceed capacity.
- Total debits equal total credits across multiple lines.
- At least one staff member remains on duty.

Multi-row invariants are often where sequential tests pass easily, while concurrency tests can uncover write skew, phantoms, or check-then-act races.

## 2. Define the Scope and Timing Where Invariants Must Hold

### 2.1. The Committed State Is the Baseline Checkpoint

Many invariants apply to the committed state. Inside a transaction, intermediate data may temporarily be unbalanced or incomplete, provided the transaction does not let other parties observe a violating state under the isolation contract.

For example, a money transfer transaction might update the source account before the destination account. Between the two UPDATE statements, the total balance may temporarily decrease within the transaction. After COMMIT, the sum must be preserved. If the transaction rolls back, both changes must be undone.

Therefore, the oracle typically needs to wait for all workers to finish, then read the committed state using an independent connection.

### 2.2. Some Rules Must Be Protected at Authorization Time

Some business operations require that no two parties simultaneously receive permission to act on a resource:

- Only one worker may claim an unprocessed job.
- Only one person may reserve the last seat.
- Only one process may hold a valid lease.
- A coupon code may be redeemed only once.

In these cases, both the operation history and the final state must be checked. Two workers might write the same final state while both having already executed a prior side effect. Checking only the final row will not catch sending an email or calling a payment service twice.

### 2.3. State Invariants and History Invariants

There are two forms of oracles:

- **State invariant:** checks the current state, such as non-negative inventory or no duplicate codes.
- **History invariant:** checks the sequence of events, such as a payment operation having only one confirmed capture or a job never having two concurrent owners.

If the business logic depends on "occurs only once", "never occurs before", "at most one owner at a time", or "A must precede B", store sufficient events/audits to test the history.

### 2.4. Define Time Boundaries

For time-based rules, you must agree on:

- Whether intervals are closed or open at the start/end.
- Time zone and UTC storage conventions.
- Whether two boundary-touching intervals are considered overlapping.
- Which statuses occupy the resource: PENDING, CONFIRMED, or ACTIVE.
- Whether a lease expires at `t == expiry` or only after `expiry`.
- Whether business timestamps rely on server time, database time, or client-supplied time.

If tests do not pin down these rules, two people may evaluate the exact same outcome in two different ways.

## 3. From Invariants to Contention Scenarios

### 3.1. Find Operations That Read or Write Related Data Together

For each invariant, list the operations that can make it hold or break:

- Create.
- Update.
- Hard delete or soft delete.
- State transition.
- Claim/release.
- Retry.
- Message or webhook handling.
- Batch import.
- Background jobs and compensating tasks.

Then identify which operations can run concurrently and touch the same row, same index key, same predicate, or same business resource.

For example, the invariant "a person has only one ACTIVE registration for an event" is affected by:

- Two concurrent registration creation requests.
- A creation request concurrent with a request cancelling an old registration.
- Two requests concurrently activating a PENDING registration.
- A batch import running alongside the API.
- A retry after timeout when the first attempt already committed.

### 3.2. Look for Check-Then-Act Windows

A risky pattern:

~~~text
Read condition
    |
    v
Compute decision in application
    |
    v
Write change
~~~

If another transaction can modify data between the read and the write, create a scenario where both transactions read the same initial state before either writes.

Example:

~~~text
T1: read available = 1
T2: read available = 1
T1: decide to order one product
T2: decide to order one product
T1: write order and deduct stock
T2: write order and deduct stock
~~~

The oracle must prove that only one order is confirmed or that stock remains non-negative, depending on business policy. If both requests report success while inventory drops to -1, the invariant is violated.

### 3.3. Find Transactions Reading the Same Snapshot but Writing Different Rows

This is how you detect write skew.

Example of the rule "always keep at least one doctor on call":

~~~text
Initial: doctor A = ON, doctor B = ON

T1 reads: 2 doctors on call
T2 reads: 2 doctors on call

T1 turns off A
T2 turns off B

T1 commits
T2 commits
~~~

If two transactions only write to two different rows and the isolation level does not detect cross-row dependencies, the result can violate the rule even without a lost update on the same row.

The test must force both transactions to read the same state before allowing writes. Sequential execution will not reproduce the bug.

### 3.4. Find Different Resource Acquisition Orders

With two resources A and B:

~~~text
T1: lock A -> lock B
T2: lock B -> lock A
~~~

This is a candidate for deadlock. Check the access order of indexes, auxiliary tables, triggers, and foreign keys as well, not just the order of SQL statements visible in the service layer.

### 3.5. Find Duplicate Operations and At-Least-Once Delivery

A request may be resent due to a timeout, or a message may be redelivered after a worker crash.

Create cases for:

- Two requests with the same idempotency key arriving concurrently.
- A request retrying after the first attempt committed but the response was lost.
- A consumer processing a message and crashing before ACK.
- A webhook provider resending the same event ID.
- Two requests with different keys but the same payload.
- Same key but different payloads.

The goal is to verify exact key semantics and ensure side effects are not duplicated.

## 4. Categorizing Invariants to Avoid Missing Scenarios

### 4.1. Uniqueness and Duplicate Prevention

Examples:

- A unique normalized email within a tenant.
- A unique order code.
- A coupon redeemed only once.
- A webhook event processed only once.
- A single ACTIVE registration per event/customer pair.

Scenarios to test: two transactions both checking for non-existence, two INSERTs with the same unique key, concurrent UPSERTs, soft delete and re-create, or the same key across two different tenants.

### 4.2. Quantity and Resource Limits

Examples:

- Non-negative inventory.
- Not overselling capacity.
- No more than N active reservations.
- Coupon usage count not exceeding quota.
- An account not spending beyond its limit.

Scenarios to test: many requests competing for the last unit of a resource, multiple transactions reading the same quota, one transaction releasing a resource while another books it, or batch and API updating concurrently.

### 4.3. Sum Preservation and Balancing

Examples:

- Money transfers do not change the total balance.
- Total debits equal total credits.
- Total tickets sold does not exceed tickets issued.
- Total quantity across warehouses equals total quantity in the audit ledger.

Scenarios to test: two crossing transfers, updating two accounts in opposite orders, retrying a transfer, rolling back mid-way between steps, and running reconciliation after all transactions finish.

### 4.4. Valid State Transitions

Examples:

- DRAFT -> SUBMITTED -> APPROVED.
- PENDING -> PAID or CANCELLED.
- Job READY -> CLAIMED -> DONE.
- Payment AUTHORIZED -> CAPTURED or VOIDED.

Scenarios to test: two competing transition commands, a stale command arriving late, retrying the same transition, cancelling concurrently with payment, and a stale worker updating after its lease expires.

### 4.5. Relationships and Data Lifecycle

Examples:

- Do not create a child row if the parent row has been deleted.
- Do not delete a customer who has invoices requiring retention.
- Do not let an ACTIVE document reference a revoked version.
- A user has only one default record.

Scenarios to test: INSERT child concurrent with DELETE parent, two cascade operations, soft delete concurrent with creating references, and parent/child state changes.

### 4.6. Ranges and Predicates

Examples:

- Non-overlapping bookings.
- No two employees taking the same shift.
- A person has only one active contract at a time.
- Total allocation in a group does not exceed the limit.

Scenarios to test: two transactions both querying "no rows match the condition" and then both INSERTing; two adjacent intervals at the boundary; inserting a phantom between check and write; status changes causing a row to enter or leave the predicate set.

### 4.7. Ordering and History Consistency

Examples:

- Do not emit SHIPPED before PAID.
- A sequence number is never issued twice.
- An event is applied only after its predecessor event.
- A new configuration version takes effect only after being published.

Scenarios to test: messages arriving out of order, parallel worker processing, retrying an old event, two writers incrementing a sequence concurrently, and event replay.

## 5. Building an Invariant - Operation - Contention Schedule Matrix

A traceability table helps turn rules into concrete tests.

| Invariant | Affected Operations | Contention Scenario | Oracle |
|---|---|---|---|
| Non-negative inventory | Place order, cancel, restock | N requests competing for the last unit | available >= 0; confirmed orders do not exceed stock |
| Unique email per tenant | Create/edit customer | Two INSERTs with same normalized email | Only one row per (tenant, email) |
| Only one ACTIVE registration | Create, activate, cancel | Two requests activating same person/event | COUNT(ACTIVE) <= 1 |
| Transfer preserves sum | Debit/credit | Two crossing transfers, one retry | Total balance unchanged; each transfer has one ledger pair |
| Non-overlapping schedules | Create/reschedule | Two intersecting intervals booked concurrently | No pair of intersecting ACTIVE intervals |
| Job has only one valid owner | Claim/renew/complete | Two workers claiming same job; lease expiry | At most one valid owner at a time |
| Event applied only once | Consumer processes message | Redelivery after crash before ACK | One business effect per message ID |
| Order has valid transitions | Pay/cancel/ship | Payment and cancellation arrive concurrently | Final state in valid set, ledger matches |

Not every invariant requires every kind of test. The matrix helps prioritize valuable tests and highlights gaps lacking an oracle.

## 6. Designing Oracles: Knowing for Sure When a Test Catches a Bug

### 6.1. Oracles Must Verify Business Conditions

A test should not merely assert:

~~~java
assertTrue(responseA.isSuccessful());
assertTrue(responseB.isSuccessful());
~~~

Two successful responses do not prove data correctness. You must verify the committed outcome:

~~~sql
SELECT SUM(available_quantity)
FROM inventory
WHERE sku = 'BOOK-01';
~~~

Or:

~~~sql
SELECT tenant_id, normalized_email, COUNT(*)
FROM customer
GROUP BY tenant_id, normalized_email
HAVING COUNT(*) > 1;
~~~

The oracle should directly express the invariant stated at the outset.

### 6.2. Check Both Outcome and Side-Effect Count

For idempotency, the orders table might contain only one row while the payment provider was called twice. Record call counts using a fake provider, event log, or ledger table.

Example oracles:

- One idempotency key has at most one order ID.
- Count of successful payment captures equals 1.
- Two submissions with the same key return the same resource ID.
- Payload mismatch is rejected.
- Outbox has one business event for that operation.

### 6.3. Check Related Invariants Together

A transaction might uphold one invariant while breaking another. For example, the system avoids overselling inventory yet creates an order without a payment record.

For a business flow, list the group of related invariants:

- Do not oversell quantity.
- Each order has the correct line-item sum.
- Order total matches the ledger.
- Payment is captured only once.
- Each order operation has one outbox event.
- Order status and payment status are compatible.

An oracle may consist of multiple queries and history checks.

### 6.4. Read via an Independent Connection After Workers Finish

Do not use the connection of an open transaction to verify the result of another transaction. After all workers finish, open a new connection at the appropriate isolation level and query the committed data.

If tests run multiple cases in parallel against the same database, use separate tenants/keys/schemas so one case's oracle never observes another case's data.

### 6.5. Do Not Infer Correctness from Exception Counts Alone

An exception can be an expected outcome, such as a unique violation, deadlock victim, or serialization failure. What needs verification is:

- Was the right type of error returned?
- Did the transaction roll back to the proper scope?
- Did the application retry according to policy?
- Does the final state preserve the invariant?
- Were any side effects duplicated?

A test can pass even if a worker receives an error, provided business rules allow one request to fail and data remains valid.

## 7. Constructing Controlled Concurrent Schedules

### 7.1. Use Multiple Real Connections and Transactions

Each actor in the test must use an independent connection. If two threads accidentally share the same connection or transaction context, the test no longer simulates two independent transactions.

Skeleton pattern:

~~~text
Actor A                         Actor B
-------                         -------
Acquire connection A            Acquire connection B
BEGIN                           BEGIN
Read state                      Read state
Signal ready                    Signal ready
Wait at barrier                 Wait at barrier
Write change                    Write change
COMMIT/ROLLBACK                 COMMIT/ROLLBACK
~~~

The barrier guarantees both actors reach the same point before proceeding.

### 7.2. Barriers, Latches, and Semaphores

Useful synchronization primitives:

- **Barrier:** waits for a group of actors to reach a point together before letting all proceed.
- **Latch:** one actor signals an event; another actor waits for that event.
- **Semaphore:** limits the number of actors allowed through a section.
- **Coordinator queue:** a test controller dispatches signals in a predetermined order.
- **Hooks in a test adapter:** inserts a wait point after a specific operation without altering production behavior.

In Java, you can use `CyclicBarrier`, `CountDownLatch`, `Phaser`, or `Semaphore`. Choose the primitive that matches the schedule you want to force.

### 7.3. Never Use Sleep to Force Ordering

The following pattern is unreliable:

~~~java
Thread.sleep(100);
~~~

When a thread gets scheduled CPU time depends on machine load, CI, GC, and the OS. A sleep duration may be too short on a slow machine or needlessly long on a fast one.

Wait on meaningful events instead, such as "T1 finished reading", "T2 acquired lock", "T1 is waiting on blocker", or "both arrived before INSERT".

You can attach a timeout to the barrier/latch itself so the test does not hang forever, but the timeout is only a safety bound, not an ordering mechanism.

### 7.4. Insert Synchronization Points at Logical Boundaries

Tests cannot always control timing inside the database. You can create a service/test seam to place a barrier:

~~~text
T1: repository.read()
T1: test hook afterRead()
T1: repository.write()

T2: repository.read()
T2: test hook afterRead()
T2: repository.write()
~~~

Hooks must exist only in tests or be injected via an interface. Avoid adding sleeps or debug endpoints into production just for testing.

### 7.5. Observe Lock Waits When Testing Blocking

For deadlock or lock timeout tests, an application-level barrier might not prove a session has already acquired a lock. An observer connection can query DBMS DMVs or lock views to confirm waiter/blocker status.

For example, in SQL Server, a test observer can monitor `sys.dm_exec_requests` and `wait_type`; PostgreSQL provides `pg_stat_activity`/`pg_blocking_pids`; MySQL provides Performance Schema `data_lock_waits`.

The observer needs appropriate permissions and should not alter the schedule under test.

## 8. Scenario 1: Lost Update on the Same Row

### 8.1. Invariant

If two transactions both increment a balance or counter, both increments must be reflected in the final result.

Suppose initially `counter = 10`. T1 adds 3 and T2 adds 5. The correct result is 18.

### 8.2. Contention Schedule

~~~text
T1: SELECT counter -> 10
T2: SELECT counter -> 10
Barrier
T1: UPDATE counter = 10 + 3
T2: UPDATE counter = 10 + 5
COMMIT both
~~~

If the application computes the new value on the client and writes an absolute value, one increment can be lost. The final value may become 13 or 15 instead of 18.

### 8.3. Implementations to Compare

**Unprotected read-modify-write:**

~~~sql
SELECT counter
FROM account_counter
WHERE account_id = 10;

UPDATE account_counter
SET counter = :value_read + :delta
WHERE account_id = 10;
~~~

**Atomic update:**

~~~sql
UPDATE account_counter
SET counter = counter + :delta
WHERE account_id = 10;
~~~

**Optimistic concurrency:**

~~~sql
UPDATE account_counter
SET counter = :new_value,
    version = version + 1
WHERE account_id = 10
  AND version = :version_read;
~~~

If the row count is 0, the application must re-read and recompute, or report a conflict.

### 8.4. Oracle

- The final counter must equal the initial value plus the sum of confirmed deltas.
- No accepted increment disappears.
- If an optimistic update hits a conflict, the retry must recompute from fresh data.
- The test must clarify which requests count as succeeded and which are retried.

## 9. Scenario 2: Overselling or Exceeding Quota

### 9.1. Invariant

Total confirmed quantity must not exceed available capacity:

\[
confirmed\_quantity \le available\_capacity
\]

For example, only 1 item remains in stock while 20 requests attempt to order simultaneously.

### 9.2. Contention Schedule

- N actors concurrently read available = 1.
- Use a barrier so all complete the read.
- All attempt to write an order and decrement stock.
- Collect the outcome of each actor.
- Wait for all transactions to finish.
- Re-read inventory and orders via an independent connection.

### 9.3. Oracle

If business rules allow only one request to succeed:

- Exactly one order is confirmed.
- Remaining stock equals 0.
- No other order is in a confirmed state for that same last unit.
- Failed requests return an appropriate error code or wait status.

If the system supports backorders, the oracle must reflect that policy instead of forcing confirmed order count to equal stock.

### 9.4. Variants to Test

- One request cancels an order while another places an order.
- A restock batch runs concurrently with multiple orders.
- Two SKUs share a single total quota.
- A request times out after deducting stock.
- Retrying with the same idempotency key.
- Two requests with different keys from the same user with the same intent.

## 10. Scenario 3: Write Skew Across Multiple Rows

### 10.1. Invariant

For example, always keep at least one person on call:

\[
active\_staff\_count \ge 1
\]

### 10.2. Contention Schedule

~~~text
Initial: A=ON, B=ON

T1 reads COUNT(ON)=2
T2 reads COUNT(ON)=2
Barrier after read

T1 sets A=OFF
T2 sets B=OFF

T1 COMMIT
T2 COMMIT
~~~

If each transaction only writes its own row, SNAPSHOT isolation may allow both to commit because neither modified the same row.

### 10.3. Oracle

After all transactions complete:

~~~sql
SELECT COUNT(*)
FROM staff_shift
WHERE status = 'ON';
~~~

The result must be greater than or equal to 1.

### 10.4. Variants

- Limiting how many staff can take leave simultaneously.
- Total credit limit across multiple accounts.
- Remaining spots for an event.
- A customer having only one ACTIVE contract.
- Multiple workers updating different quota rows that affect a shared sum.

Tests must run under the exact intended isolation level. If production uses RCSI but tests only run SERIALIZABLE, tests may mask bugs.

## 11. Scenario 4: Uniqueness Race and Duplicate Data Creation

### 11.1. Invariant

No two rows share the same business key within the specified scope.

Example: `UNIQUE(tenant_id, normalized_email)`.

### 11.2. Contention Schedule

~~~text
T1: SELECT email -> not found
T2: SELECT email -> not found
Barrier
T1: INSERT
T2: INSERT
T1/T2: COMMIT or receive conflict
~~~

### 11.3. Oracle

- Only one row exists for the business key.
- One request may succeed; the other must receive a conflict or replay per contract.
- No orphan rows or duplicate side effects.
- The same email in a different tenant is still permitted if the scope is per-tenant.

### 11.4. Variants

- Two requests using email strings differing in case that normalize to the same value.
- One request performing a soft delete while another re-creates.
- Two UPSERTs with the same key.
- One API path and one batch import writing concurrently.
- Same idempotency key with different payloads.

## 12. Scenario 5: Phantom and Predicate Race

### 12.1. Invariant

No two reservations overlap in the same room.

Two half-open intervals \([start, end)\) intersect when:

\[
a.start < b.end \land b.start < a.end
\]

Boundary rules must be defined upfront: one reservation ending at the exact moment another begins may be treated as non-overlapping.

### 12.2. Contention Schedule

~~~text
T1 checks no reservation overlaps [10:00, 11:00)
T2 checks no reservation overlaps [10:30, 11:30)
Barrier
T1 INSERTs first interval
T2 INSERTs second interval
COMMIT
~~~

Both check queries may find zero rows before either transaction writes.

### 12.3. Oracle

Find every pair of ACTIVE reservations in the same room whose time intervals intersect. The result must be empty.

### 12.4. Protection Mechanisms and Test Variants

- Exclusion constraints if supported by the DBMS.
- SERIALIZABLE or key-range locking.
- A guard row per `room_id`.
- Unique slots if time is divided into buckets.
- Concurrent ACTIVE/RELEASED state transitions alongside INSERT.
- Modifying start/end times concurrently.

Tests should cover completely identical intervals, partial overlaps, nested intervals, and boundary-touching pairs.

## 13. Scenario 6: Money Transfers and Sum Preservation

### 13.1. Invariant

For an internal money transfer:

- Total balance before and after are equal.
- Source account is non-negative if overdrafts are prohibited.
- A transfer ID has only one debit/credit pair.
- Debit and credit commit together or roll back together.

### 13.2. Contention Scenarios

- Two transfers A -> B and B -> A.
- Multiple transfers withdrawing from the same account.
- A transfer retried after a timeout.
- Two transfers locking accounts in opposite orders.
- Cancelling a transfer concurrently with capture/settlement processing.

### 13.3. Oracle

~~~sql
SELECT SUM(balance)
FROM account;
~~~

The total balance must equal the initial total if there are no fees or external inflows/outflows. Also reconcile the ledger:

~~~sql
SELECT transfer_id
FROM ledger_entry
GROUP BY transfer_id
HAVING SUM(CASE WHEN side = 'DEBIT' THEN amount ELSE -amount END) <> 0;
~~~

This query is illustrative only; signs and units must match the ledger model. Verify that each transfer has the exact expected number of rows and no duplicate transfer IDs.

### 13.4. Testing Deadlocks and Retries

If two flows lock A then B and B then A, a deadlock can occur. Tests should prove:

- No request hangs indefinitely.
- The deadlock victim is properly identified.
- The victim transaction leaves no half-applied debit behind.
- Retries re-run the entire transfer with the same operation ID.
- The final state contains one complete transfer with no double-entry duplication.

## 14. Scenario 7: Competing State Transitions

### 14.1. Invariant

An order may only advance along valid transitions:

~~~text
PENDING -> PAID -> FULFILLED
    |
    +----> CANCELLED
~~~

Both PAID and CANCELLED must not exist as dual final outcomes for the same order, unless business rules define a separate refund/compensation state.

### 14.2. Contention Schedule

- Request A pays for the order.
- Request B cancels the order.
- Both read `status = PENDING`.
- Barrier.
- A updates to PAID.
- B updates to CANCELLED.
- Both attempt to commit.

If the UPDATE does not check the current state or version, one command can overwrite the other.

### 14.3. Oracle

- Final status belongs to the valid transition set.
- Ledger/payment records match the final status.
- No funds are captured for a cancelled order if policy forbids it.
- No shipment exists for an unpaid order.
- If a transition fails, the client receives an appropriate conflict or current state.

### 14.4. Compare-and-Set

A protective pattern:

~~~sql
UPDATE orders
SET status = 'PAID',
    version = version + 1
WHERE order_id = :id
  AND status = 'PENDING'
  AND version = :expected_version;
~~~

If the row count is 0, the transition is no longer valid relative to the state that was read. Tests must confirm the service handles a 0 row count properly.

## 15. Scenario 8: Duplicate Requests, Webhooks, and Message Redelivery

### 15.1. Invariant

The same operation ID produces at most one business effect.

### 15.2. Schedules to Construct

**Concurrent identical keys:**

~~~text
R1: INSERT idempotency key K
R2: INSERT idempotency key K
R1: execute business logic and COMMIT
R2: read stored result and replay
~~~

**Commit succeeds but response is lost:**

~~~text
R1: create order + save result + COMMIT
R1: response is lost
R1 retries with same key K
Server: returns existing order ID
~~~

**Consumer crashes before ACK:**

~~~text
Consumer receives message M
Write business change and inbox marker
COMMIT
Worker crashes before ACK
Broker redelivers M
Consumer recognizes M was already processed
Do not apply business logic again
~~~

### 15.3. Oracle

- One operation ID has at most one resource.
- A payment capture or reward grant occurs only once.
- Same key / same payload returns an equivalent result.
- Same key / different payload is rejected.
- Inbox marker and business change commit atomically.
- Outbox has the exact number of events specified by contract.

### 15.4. Variants

- Duplicate key across two tenants.
- Key expires and an old request is resent.
- An old worker finishes after a new worker has acquired the lease.
- Provider resends a webhook with the same event ID but different transport metadata.
- Two events with different IDs but identical payloads.

## 16. Scenario 9: Job Claiming, Leases, and Overlapping Workers

### 16.1. Invariant

At any given time, only one worker holds a valid lease for a job. A worker that loses its lease must not write results after a new worker takes over.

### 16.2. Contention Schedule

- Workers A and B both look for a READY job.
- Both attempt to claim it.
- One worker wins the claim; the other must skip or pick a different job.
- A pauses or loses connectivity.
- A's lease expires.
- B re-claims the job.
- A wakes up and attempts to write its result.

### 16.3. Oracle

- No two valid leases overlap in time.
- Only the owner holding the latest fencing token/version can complete the job.
- Jobs are not lost after a worker crash.
- Side effects are not executed twice if old and new workers run concurrently.
- The job eventually reaches DONE or a recoverable error state.

### 16.4. Fencing Tokens

A lease alone may be insufficient if an old worker keeps running after expiration. Each claim should increment a token:

~~~sql
UPDATE work_item
SET owner_id = :worker,
    lease_until = :expiry,
    fencing_token = fencing_token + 1
WHERE job_id = :job
  AND status = 'READY';
~~~

When writing results, the worker must submit the token it received, and the database verifies it is still the current token. An old worker with a lower token cannot overwrite the new worker's result.

## 17. Scenario 10: Deadlocks, Lock Timeouts, and Blocking Chains

### 17.1. Invariants and Goals

No partial data remains after a transaction is aborted; requests must finish within bounds; retried transactions do not produce duplicate side effects.

### 17.2. Intentional Deadlock

- T1 locks row A.
- T2 locks row B.
- T1 requests B.
- T2 requests A.
- Observe the deadlock report.
- Verify one transaction is chosen as the victim.
- Verify the victim transaction rolls back cleanly.
- Verify the surviving transaction can complete.

Do not assert that the victim must always be T1 or T2; victim selection depends on the DBMS and rollback cost.

### 17.3. Acyclic Blocking Chain

- T1 holds lock A.
- T2 waits on A and holds lock B.
- T3 waits on B.
- T1 commits.
- T2 proceeds and commits.
- T3 proceeds.

The oracle confirms the wait chain makes forward progress and is not misclassified as a deadlock.

### 17.4. Lock Timeout

Hold a lock in T1, and let T2 wait with a short lock timeout. Verify:

- T2 receives the proper timeout error.
- Transaction state is handled cleanly.
- The connection is recovered or discarded.
- T1 can still commit/rollback.
- Retries do not double-apply changes.

## 18. Scenario 11: Cancellation and Timeout Around COMMIT

### 18.1. Invariant

An already-committed operation must not be re-executed as a new business operation merely because the client did not receive the response.

### 18.2. Fault Injection Points

Intentionally disrupt execution at these points:

1. Before acquiring a connection.
2. After acquiring a connection, before SQL execution.
3. After reading data, before writing.
4. After writing, before COMMIT.
5. While sending COMMIT.
6. After COMMIT succeeds, before returning the response.
7. After emitting an event, before ACK.
8. After claiming a job, before saving the result.

### 18.3. Oracle

- If rolled back with certainty before commit, no committed changes exist.
- If the commit outcome is unknown, the same idempotency key must query the existing result or continue via a safe protocol.
- No duplicate orders, duplicate captures, or duplicate business events from retries.
- Dirty connections are never returned to the pool.
- Workers/jobs remain in a recoverable state.

Timeout tests must distinguish "caller stopped waiting" from "server cancelled the statement" and "transaction rolled back".

## 19. Scenario 12: Foreign Keys, Cascades, and Data Lifecycle

### 19.1. Invariant

No valid child row references a non-existent parent row. Delete/update operations must follow RESTRICT, CASCADE, or soft-delete policies.

### 19.2. Contention Schedule

- T1 INSERTs a child row referencing parent P.
- T2 DELETEs or soft-deletes parent P.
- Both operations run concurrently.
- Observe locks and commit/rollback outcomes.

### 19.3. Oracle

- If the child INSERT succeeds, the parent must still be valid per policy.
- If the parent DELETE succeeds with CASCADE, no child rows within the cascade scope remain.
- Under RESTRICT policy, the parent is not deleted while valid child rows exist.
- No orphan child rows exist.
- No duplicate trigger/cascade side effects on retry.

## 20. Scenario 13: Batch Jobs, APIs, and Multiple Write Paths

A concurrency bug often stays hidden when only one service writes data. In production, the same table may be updated by:

- Synchronous APIs.
- Background workers.
- Batch imports.
- Scheduled reconciliation.
- Admin tools.
- Message consumers.
- Triggers or stored procedures.
- Migration/backfill jobs.

Include all write paths in the matrix. For example, a batch import creates customers while an API registers the same email; a job updates inventory status during checkout; reconciliation writes to the ledger while a webhook processes payment.

These tests catch cases where one writer bypasses normalization, guard rows, version checks, or the idempotency protocol followed by other writers.

## 21. Isolation Level and Schedule Matrix

Not every DBMS implements isolation levels the same way. Run critical scenarios on the exact production DBMS, version, configuration, and isolation level.

| Scenario | READ COMMITTED | REPEATABLE READ | SNAPSHOT/RCSI | SERIALIZABLE |
|---|---|---|---|---|
| Dirty read | No | No | No | No |
| Non-repeatable read across statements | Possible | Usually prevented | RCSI: possible; SNAPSHOT: no within transaction | Prevented |
| Phantom across statements | Possible | DBMS-dependent | RCSI: possible; SNAPSHOT: stable snapshot | Prevented by semantics |
| Lost update | Depends on read/write pattern | DBMS and pattern dependent | May conflict or still need protection | Schedules serialized, errors still require handling |
| Write skew | Possible | DBMS-dependent | Possible under snapshot isolation | Prevented if predicates are properly protected |
| Concurrent writers on same row | May wait | May wait | May conflict | May wait |
| Deadlock | Possible | Possible | Still possible | Possible |

This table is a testing guide, not a replacement for each DBMS's semantics documentation. For instance, SQL Server RCSI is statement-level snapshot, whereas SNAPSHOT is transaction-level snapshot. PostgreSQL REPEATABLE READ has snapshot semantics different from SQL Server REPEATABLE READ. MySQL InnoDB also uses record/gap/next-key locks and specific rules for locking reads.

## 22. Testing Fairness and Starvation

Invariants are not only about "never corrupting data". A system can keep data valid while continuously failing to serve a particular request.

Questions to ask:

- Can a worker be starved because READPAST always skips its jobs?
- Can a transaction repeatedly be chosen as the deadlock victim?
- Can one tenant monopolize quota or worker slots?
- Can a lock be held so long that other requests make no progress?
- Does retrying cause older requests to consistently lose to newer ones?

Useful metrics/tests include:

- p50/p95/p99 wait times.
- Retry/victim counts per operation.
- Time from READY to CLAIMED.
- Expired leases and reclaim counts.
- Transaction age and lock wait duration.
- Throughput distribution by tenant or operation type.

Not every fairness test has an absolute deterministic oracle in a single run. Set thresholds and observation windows meaningful to your SLAs.

## 23. Load Testing vs. Deterministic Schedule Testing

### 23.1. Deterministic Schedule Testing

Use barriers/latches to force a specific schedule:

- Both transactions read the same value.
- Both check that a key does not exist.
- T1 holds a lock before T2 requests it.
- T2 claims before T1 attempts to claim.
- An old worker is paused right after its lease expires.

Pros: easy to reproduce and explain. Cons: only tests schedules you explicitly chose.

### 23.2. Randomized Stress Testing

Run many actors over a duration, randomizing operations, keys, and delays. Once finished, verify all invariants.

Pros: explores many real-world interleavings and contention patterns. Cons: rare bugs can be hard to reproduce.

### 23.3. Combining Both Approaches

A solid strategy:

1. Use deterministic tests for every known race.
2. Use stress tests to uncover unforeseen schedules.
3. When a stress test catches a bug, record the seed, inputs, and trace.
4. Convert the failing schedule into a deterministic test.
5. Keep the regression test to prevent the bug from returning.

Stress tests do not replace deterministic tests for critical invariants.

## 24. Organizing a Test Harness in Java

### 24.1. One Connection per Actor

Example skeleton:

~~~java
ExecutorService pool = Executors.newFixedThreadPool(2);
CyclicBarrier bothRead = new CyclicBarrier(2);

Callable<Result> actorA = () -> {
    try (Connection c = dataSource.getConnection()) {
        c.setAutoCommit(false);

        int value = readValue(c);
        bothRead.await(5, TimeUnit.SECONDS);

        updateValue(c, value + 3);
        c.commit();
        return Result.success();
    } catch (Exception ex) {
        return Result.failure(ex);
    }
};

Callable<Result> actorB = () -> {
    try (Connection c = dataSource.getConnection()) {
        c.setAutoCommit(false);

        int value = readValue(c);
        bothRead.await(5, TimeUnit.SECONDS);

        updateValue(c, value + 5);
        c.commit();
        return Result.success();
    } catch (Exception ex) {
        return Result.failure(ex);
    }
};
~~~

This is an illustrative skeleton. Ensure each actor gets an independent connection, the barrier sits cleanly between read and write, and errors are returned to the controller for evaluation. If one actor fails before the barrier, the other must be released via timeout or cancellation so the test does not hang.

### 24.2. Controller Waits for Outcomes and Checks the Oracle

~~~java
Future<Result> a = pool.submit(actorA);
Future<Result> b = pool.submit(actorB);

Result resultA = a.get(10, TimeUnit.SECONDS);
Result resultB = b.get(10, TimeUnit.SECONDS);

// Open a new connection, read the committed state.
// Check the invariant, not just resultA/resultB.
~~~

The timeout in the test harness is a safeguard to detect hung tests. When it expires, the controller must cancel tasks, close connections, and collect DB state for diagnosis. Never treat this timeout as proof that the database transaction rolled back.

### 24.3. Guarantee Cleanup Even When Tests Fail

Concurrency tests often leave open transactions behind if an assertion throws before cleanup. Use:

- try-with-resources for connections/statements/result sets.
- `finally` blocks to roll back uncommitted transactions.
- Executor shutdown/awaitTermination.
- Barrier timeouts.
- Isolated schemas/database fixtures.
- Data cleanup scoped by test ID.

If a connection enters an error state or unknown protocol state, close/evict it rather than returning it to the pool as clean.

### 24.4. Use a Real Database for Critical Concurrency Tests

In-memory databases or mock repositories may fail to model:

- Lock managers.
- MVCC/version stores.
- Gap/next-key locks.
- Unique index conflicts.
- Deadlock detectors.
- Transaction rollback semantics.
- Driver cancellation.
- Production isolation levels.

Mocks are fine for unit-testing logic, but concurrency tests should run against the same engine and version closest to production. Containerized databases are a practical option in CI if configured equivalently.

## 25. Multi-Level and Multi-Configuration Testing

A test suite can be layered into tiers:

| Tier | Goal | Example |
|---|---|---|
| Unit | Verify isolated business decisions | Transition PENDING -> PAID |
| Repository integration | Verify constraints and SQL | UNIQUE, conditional UPDATE |
| Deterministic concurrency | Reproduce contention schedules | Two transactions reading before writing |
| Isolation matrix | Verify semantics per isolation level | RCSI vs. SNAPSHOT |
| Fault injection | Verify crashes/timeouts | Lost response after COMMIT |
| Stress | Explore interleaving and contention | 50 workers ordering same SKU |
| End-to-end | Verify multiple components | API + DB + outbox + consumer |

You do not need to run full stress suites on every commit if costs are high. Run deterministic tests regularly in CI, and schedule stress/fault tests in dedicated pipelines or pre-release checks.

### 25.1. Environment Matrix

Explicitly specify:

- DBMS and version.
- Isolation level.
- Database options.
- Indexes and constraints.
- Connection pool size.
- Driver version.
- Transaction manager.
- Lock timeout/query timeout.
- Triggers, cascades, and stored procedures.
- ADR/version store if using SQL Server.
- Autocommit and retry policy.

If tests run on a different configuration than production, results may not transfer.

### 25.2. Test Both Success and Rollback Branches

A race condition often has two valid branches:

- Transaction A wins, B conflicts.
- A rolls back, B proceeds and succeeds.

For instance, two requests creating the same unique key: if the first rolls back, the second should be allowed to create the row. Tests that only exercise the branch where the first commits miss the rollback branch.

## 26. Actor Count and Test Data

### 26.1. Two Actors Are a Starting Point, Not a Limit

Many races surface with two transactions, yet some bugs only appear with more actors:

- N requests competing for a small quota.
- N workers claiming from a queue.
- One blocker stalling many waiters.
- Three-way or multi-transaction deadlock cycles.
- Hot keys and lock escalation.
- Pool exhaustion.

Write tests with 2, 3, 5, 10, or actor counts near expected load. Counts should be high enough to trigger contention while keeping CI runtime and resources manageable.

### 26.2. Use Both Small and Large Datasets

Small datasets make deterministic schedules and oracle verification easy. Large datasets bring execution plans, index scans, lock escalation, and version stores closer to reality.

Examples:

- One SKU and one inventory row to test overselling.
- Multiple SKUs to test lock ordering.
- One room and multiple reservations to test predicates.
- A large indexed table to test range locks and scans.

### 26.3. Intentional Data Distribution

Tests using purely distinct random keys generate little contention. Build targeted distributions:

- Many requests hitting the same hot key.
- Many requests across independent keys.
- One high-load tenant alongside many low-load tenants.
- Boundary values like quota = 0, quota = 1.
- Rows that just transitioned state.
- Non-existent rows falling inside a predicate.
- Boundary-touching time intervals.

## 27. Failure and Recovery Testing

### 27.1. Mid-Transaction Failure

Intentionally inject a failure after partial writes but before COMMIT. Verify that all changes requiring atomicity roll back.

For example, a transfer writes the debit first and throws an error before the credit. The oracle must confirm no standalone debit was committed.

### 27.2. Deadlock Victim

Trigger a controlled deadlock and verify the application:

- Recognizes the exact error code.
- Rolls back the victim transaction.
- Never reuses a connection in an invalid state.
- Retries the entire unit of work if policy permits.
- Never emits duplicate side effects.

### 27.3. Serialization Failure / Update Conflict

For isolation levels that abort transactions, create a conflicting schedule and confirm the application re-reads data in a new transaction. Never retry only the final statement using stale reads.

### 27.4. Lost Commit Response

Use a proxy/fault injector or test adapter to drop the response after the server processes COMMIT. Verify the client does not create a new operation under a different key and can query the existing result.

This test is challenging yet vital for payments, order creation, privilege grants, or operations with irreversible side effects.

### 27.5. Worker Crash and Lease Expiry

Pause or stop a worker after claim, wait for its lease to expire, let another worker claim, then restart the old worker. Verify the fencing token blocks the old worker from writing results or triggering side effects.

## 28. Interpreting Test Outcomes: Pass, Fail, or Inconclusive

### 28.1. Pass

- The intended schedule actually occurred.
- Outcomes fall within the business-permitted set.
- All invariants hold.
- Conflict/timeout errors are classified and handled properly.
- No duplicate side effects.
- All transactions, connections, and workers are cleaned up.

### 28.2. Fail

- An invariant is violated.
- Two actors both receive an exclusive resource.
- Orphan data or an unbalanced ledger appears.
- A transaction rolled back yet an external side effect occurred twice.
- An expired-lease worker overwrites a new worker.
- Requests hang past deadlines or leak connections.
- A retry unexpectedly creates a new operation.

### 28.3. Inconclusive

- The barrier never reached the required actor count.
- An actor failed prior to the synchronization point.
- The database did not use the expected isolation/configuration.
- The test timed out at the controller without collecting DB state.
- The oracle read the wrong schema/tenant.
- The intended schedule did not actually materialize.
- Environment overload or missing DMV privileges prevented confirming blocking.

Never treat an inconclusive test as a pass. Log traces, transaction states, and reasons so you can re-run or fix the harness.

## 29. Risk-Based Prioritization

Not every table needs dozens of concurrency tests. Prioritize by damage severity and probability.

A simple ranking formula:

\[
Risk = Impact \times Likelihood \times ConcurrencyExposure
\]

This is an internal scoring scale, not mathematical probability. Score each factor from 1 to 5:

- **Impact:** damage if the invariant breaks.
- **Likelihood:** operation frequency or chance of a dangerous schedule occurring.
- **Concurrency exposure:** number of actors/write paths that can touch the data together.

High-priority examples:

- Payments and ledgers.
- Inventory/quotas/bookings.
- Logins and unique identities.
- Order state machines.
- Queue claiming and job leases.
- Webhooks and message deduplication.
- Access permissions and resource allocation.

Lower-priority targets might be cached data or recomputable metrics, provided the business tolerates that delay and margin of error.

## 30. End-to-End Process for Building a Test Suite from Scratch

### Step 1: Write the Invariant List

Collaborate with business and operations teams. Write each rule as a sentence with clear conditions and scope.

### Step 2: Translate Invariants into Oracles

Determine the SQL queries, event logs, ledgers, or metrics that prove the rule holds after all actors finish.

### Step 3: List All Affecting Operations

Include APIs, batch jobs, workers, webhooks, triggers, stored procedures, admin tools, and compensating tasks.

### Step 4: Identify Contention Windows

Locate places where two transactions read together, evaluate predicates together, claim together, update together, or acquire locks in different orders.

### Step 5: Select Interleavings

Write a concrete timeline for two or more actors. Specify barrier points, who holds locks, who waits, and commit/rollback timing.

### Step 6: Choose Control Mechanisms

Apply constraints, atomic updates, optimistic versions, explicit locking, SERIALIZABLE, idempotency, outbox, or leases/fencing matched to each invariant.

### Step 7: Write Deterministic Tests

Use independent connections, barriers/latches, and safety timeouts. Never rely on sleep for ordering.

### Step 8: Write Stress/Fault Tests

Randomize operations and inject crashes/cancellations at risky boundaries. Save seeds and traces.

### Step 9: Run on a Production-Equivalent Environment

Match DBMS, version, isolation, indexes, triggers, drivers, and connection pools.

### Step 10: Maintain Tests as Part of the Business Contract

When invariants change, update oracles and scenarios. When adding a new writer, add it to the matrix. When changing isolation levels or database options, re-run affected tests.

## 31. Concurrency Test Specification Template

Use the following structure for each test:

| Field | Content to Document |
|---|---|
| Test ID | Unique name |
| Invariant | Rule that must hold |
| Initial data | Rows and values prior to test |
| Actors | Participating transactions/workers |
| Operation | API, SQL, or message run by each actor |
| Isolation | Isolation level and database options |
| Schedule | Operation order and synchronization points |
| Valid outcomes | Business-accepted outcomes |
| Forbidden outcomes | States or side effects that must never happen |
| Oracle | Query/event/metric used for verification |
| Cleanup | Rollback, fixture reset, closing connections |
| Diagnostics | Deadlock reports, lock waits, SQLSTATE, traces |
| Repeatability | Iteration count or stress seed |
| Environment | DBMS, version, driver, pool, and config |

Compact example:

~~~text
TEST: INV-OVR-001
Invariant: confirmed orders <= available stock
Initial state: SKU-A available = 1
Actors: 10 independent transactions
Schedule: all read/attempt claim from the same initial stock window
Allowed result: exactly one confirmed order; remaining requests conflict
Forbidden result: negative stock or more than one confirmed order
Oracle: inventory row + confirmed order count
Isolation: production configuration
Diagnostics: SQL errors, lock waits, transaction outcomes
~~~

## 32. Common Mistakes When Selecting Contention Scenarios

**Only testing two requests calling an API and asserting both responses.**

Not enough. You must know whether the requests actually overlapped in the dangerous window and check data after commit.

**Only testing two transactions updating the same row.**

Misses write skew and predicate races where transactions write different rows that affect a shared cross-row rule.

**Only checking final database state.**

Can miss double payments, emails, or events when side effects live outside the database. History and call-count oracles are needed.

**Using sleep to force interleaving.**

Outcomes depend on OS scheduling and machine load. Use barriers/latches or an observer verifying actual state.

**Running tests on H2 and assuming SQL Server/PostgreSQL/MySQL behave the same.**

Lock managers, MVCC, and isolation semantics differ. Critical tests must run on the production engine.

**Running only once.**

One passing run does not prove every schedule is safe. Use deterministic schedules for known bugs and stress tests for broad interleavings.

**Skipping the rollback branch.**

If the first transaction rolls back, waiting transactions may be allowed to proceed. This branch often differs from the commit branch.

**Retrying only the final SQL statement.**

Earlier calculations may rely on stale snapshots. Retries usually must re-run the whole transaction.

**Ignoring writers outside the main API.**

Batch jobs, triggers, consumers, or admin tools may bypass protocols followed by the main API.

**Neglecting connection and transaction cleanup.**

Tests may hold locks or exhaust the pool, causing unrelated subsequent tests to fail.

**Equating test timeout with confirmed rollback.**

A test controller timeout does not prove the database stopped or rolled back. Inspect transaction state and committed data.

## 33. Invariant and Scenario Selection Checklist

Before finalizing test design, verify:

- Does the invariant describe the business condition clearly?
- Are tenant scope, status scope, time boundaries, and normalization rules clear?
- Does the invariant apply to state, history, or both?
- Which operations can alter or break it?
- Are there any writers outside the main API?
- Are there check-then-act or read-modify-write patterns?
- Are there predicates/ranges or "does not exist" conditions?
- Do two transactions write different rows that affect the same invariant?
- Are there request retries, webhook redeliveries, or worker crashes?
- Do operations acquire multiple locks in different orders?
- Are there timeouts, cancellations, or ambiguous COMMITs?
- Does the oracle check both final state and side effects?
- Are schedules built with barriers/latches instead of sleep?
- Do tests use independent connections and a production-equivalent DBMS?
- Are commit, rollback, conflict, and retry branches covered?
- Are there stress tests and a way to turn random failures into deterministic tests?
- Does cleanup always close connections and finish transactions?
- Are inconclusive results distinguished from passes?

## 34. Design Conclusion

A strong concurrency test suite is organized around the rules the system must protect. Each invariant leads to the set of operations that can alter it; each operation set leads to one or more dangerous interleaving schedules; each schedule requires an oracle proving validity and a synchronization mechanism to reproduce it.

Test single-row conflicts, multi-row conflicts, predicates/ranges, duplicate requests, lock ordering, timeouts, and crash recovery. Combine deterministic schedules to reproduce bugs with stress tests to explore unknown interleavings. Whenever a test fails, capture the schedule and trace to turn it into a stable regression test.

The ultimate goal is not making every concurrent request succeed. The goal is ensuring every accepted outcome preserves invariants, conflicts are rejected or retried according to contract, and no transaction or side effect is left in an unrecoverable state.
