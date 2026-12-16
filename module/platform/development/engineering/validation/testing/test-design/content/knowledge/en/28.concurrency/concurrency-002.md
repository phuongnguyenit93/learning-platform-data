# Designing Scenarios Where Two Operations Compete for the Same Resource

In systems with multiple users, requests, or workers, two operations can read and modify the same resource within overlapping time intervals. If the design does not control the order of reads, condition checks, and data writes, both operations may be accepted even though only one is allowed to succeed, or one change may overwrite the other.

**Concurrency testing** constructs scenarios where multiple operations run concurrently on the same resource or on resources sharing a common invariant. The goal is to verify that the system upholds business rules under different execution schedules. A good test specifies the shared resource, initial state, both operations, potential interleaving points, permitted outcomes, invariants, and evidence to collect.

This lesson belongs to **VALIDATION_TESTING_TEST_DESIGN**: turning requirements and business rules into test cases with inputs, expected results, and traceability. The focus here is designing scenarios where two operations compete for the same resource, creating controlled execution schedules, and distinguishing valid outcomes from race conditions.

## 1. When are two operations considered competing?

Two operations compete when they can affect the same state or the same business rule, and their execution order can alter the outcome.

Examples:

- Two customers concurrently booking the last seat on a trip.
- Two orders concurrently deducting the last remaining quantity of an SKU.
- Two transactions concurrently withdrawing from the same account.
- Two employees concurrently editing the same profile.
- Two workers concurrently claiming the same job from a queue.
- One worker renewing a lease while another worker attempts to acquire the expired lease.
- Two requests concurrently creating a resource with a unique business key.

Two operations do not have to write to the same row to compete. They can write to two different rows that jointly affect an overall invariant—for example, an on-call schedule that must always have at least one person on duty.

### 1.1. Four conditions that form a competing scenario

1. There are at least two independent operations or two actors that can run with overlap.
2. The operations read, write, or depend on the same resource or invariant.
3. There is at least one interleaved schedule that can produce an outcome different from the intended sequential order.
4. There is a rule or invariant to evaluate the outcome.

Without identifying the shared resource or the rule to protect, a concurrency test easily devolves into firing multiple requests without a clear oracle.

## 2. Identifying the competing resource

Before writing a test, describe the resource both operations use. A resource can be a record, a balance, an inventory count, a seat, a distributed lock, or a shared limit.

| Resource type | Two competing operations | Rule to protect |
|---|---|---|
| Single data row | Two users update the same profile | Do not silently lose changes |
| Inventory quantity | Two orders issue stock | Quantity is non-negative, no issuing beyond stock |
| Capacity | Two guests book the last slot | Confirmed seats do not exceed capacity |
| Account balance | Two transactions withdraw money | Do not exceed limits or produce wrong balance |
| Business key | Two requests create the same order code | Only one resource within uniqueness scope |
| Job queue | Two workers claim the same job | A job is not executed redundantly outside contract |
| Lease or lock | Two workers seize processing authority | Only the valid owner can update the resource |
| Multi-row invariant | Two people turn off on-call status | At least one person remains on duty |

### 2.1. Direct resource and shared invariant

A direct resource is the object an operation reads or writes, such as the inventory row for SKU-01. A shared invariant is a condition that may depend on multiple resources, such as the total confirmed seats on a trip.

When designing a test, identify:

- The resource identifier key.
- The sharing scope: system-wide, tenant, account, SKU, or session.
- The fields read and written.
- Other operations that can modify the same state.
- The authoritative data source for verifying the final result.

Do not look solely at API endpoints. Two different endpoints can affect the same database resource or the same business limit.

## 3. Write invariants before building the execution schedule

An invariant is a condition that must always hold in states defined by the contract. It is the most important oracle in concurrency testing.

Examples:

- SKU quantity is non-negative.
- Confirmed seats do not exceed capacity.
- Total debited amount does not exceed available balance and limit.
- One business key maps to only one resource within scope.
- One job has only one valid owner at a time.
- Version increases only according to rules, never goes backward.
- If both operations are accepted, both effects must be reflected in the final state.

A good invariant should specify:

- The target object or dataset being checked.
- The applicable conditions.
- Verification timing: after each operation, after all complete, or both.
- The data source used for calculation.
- Exceptional states permitted by the contract.

For instance, an inventory rule might state: total issued quantity plus reserved quantity does not exceed available quantity per reservation policy. If reservations are omitted, a test might pass even when the system over-reserves stock.

### 3.1. A valid outcome does not necessarily mean both requests succeed

When two operations contend for the same resource, the system may:

- Accept both in a sequential order if the invariant still holds.
- Accept one operation and reject the other.
- Hold one operation temporarily and process it later.
- Return a conflict so the client reads again and retries.
- Enqueue one request.

Expected results must follow the contract. Never assume a concurrency test must always make both requests succeed.

## 4. Modeling each operation

A competing operation should be described as a sequence of observable steps:

1. Receive input.
2. Read current state.
3. Check business conditions.
4. Compute result.
5. Write changes.
6. Commit transaction.
7. Emit side effects or return response.

Two operations can interleave at each step. Bugs often appear when one operation checks on stale state while the other mutates the resource before the first writes.

### 4.1. Operation description template

| Field | Information to record |
|---|---|
| Operation ID | Logical operation identifier |
| Actor | Executing user, service, or worker |
| Resource key | Shared resource |
| Initial state | State before execution |
| Read set | Data the operation reads |
| Write set | Data the operation may write |
| Preconditions | Conditions for the operation to be accepted |
| Side effects | Events, payments, notifications, or external impacts |
| Completion point | Point at which it is considered finished |
| Expected outcome | Success, conflict, rejection, or wait |

Describing each operation separately helps pinpoint exactly which parts can contend and what data must be inspected.

## 5. Sequential schedules and interleaved schedules

One way to explain concurrency is comparing a sequential schedule against an interleaved schedule.

Suppose initial inventory is 10. A issues 3 items, B issues 4 items.

Sequential schedule A then B:

~~~text
A reads 10
A writes 7
B reads 7
B writes 3
Result: 3
~~~

Interleaved schedule with lost update bug:

~~~text
A reads 10
B reads 10
A computes 10 - 3 = 7
B computes 10 - 4 = 6
A writes 7
B writes 6
Result: 6
~~~

The result 6 is not equivalent to any valid sequential order of the two deductions. If both requests are confirmed, the invariant on total issued quantity is violated.

### 5.1. Serializability

An execution schedule is considered serializable if its outcome is equivalent to some sequential order of the transactions. This is an important property when multiple transactions operate on data concurrently.

Tests do not necessarily have to verify database algorithms with formal proofs. You can design concrete schedules and check whether the final outcome matches a valid sequential order.

For example, if A and B both issue stock, the possible sequential results are:

- A before B: A issues 3, B issues 4, final stock 3.
- B before A: B issues 4, A issues 3, final stock 3.

If the system returns success to both but final stock is 6 or 7, the outcome does not match the sequential model and needs investigation.

### 5.2. Linearizability

Linearizability is a stronger requirement for concurrent operations: each operation can be viewed as occurring atomically at a single point in time between invocation and completion, while preserving the real-time order of non-overlapping operations.

For example, an API that checks balance and withdraws money may require linearizable behavior so it does not accept two withdrawals based on the same stale balance.

Not every system needs linearizability. Some systems accept eventual consistency or asynchronous processing. Tests must identify the actual declared guarantee and avoid imposing a stronger consistency level than the contract.

## 6. Creating controlled execution schedules

Concurrency tests must ensure the two operations reach the actual contention point. Simply sending two requests close together does not mean they truly competed.

Common test coordination tools:

- Barrier: multiple workers wait until all arrive at the same point before proceeding.
- Latch: holds a worker at a point until the test allows it to proceed.
- Hook: pauses after a specific step such as reading data or checking a condition.
- Controlled scheduler: controls step ordering in a model.
- Test double with callbacks: enables synchronization at dependency call boundaries.

### 6.1. Barrier instead of sleep

A fixed sleep only delays one process for a duration. It does not guarantee the other request has read data or reached the same point.

A barrier establishes a deterministic condition: both A and B have read the initial state before either is allowed to write. This makes tests much more reproducible between local machines and CI.

### 6.2. Pseudocode example with a barrier

~~~python
barrier = Barrier(parties=2)

def reserve(resource_id, quantity):
    current = repository.read(resource_id)
    barrier.wait()
    if current.available >= quantity:
        repository.write_available(
            resource_id,
            current.available - quantity
        )
        return "accepted"
    return "rejected"

start_two_workers(
    lambda: reserve("SKU-01", 6),
    lambda: reserve("SKU-01", 5)
)
~~~

This snippet only illustrates how to force two operations to read before writing. If `repository.write_available` overwrites the entire value without an atomic condition, the test can detect a lost update or oversell. In real tests, verify transaction boundaries and outcomes in the actual database in use.

### 6.3. Hooks must be placed at the right points

Useful synchronization points:

- After reading the version.
- After checking that a business key does not yet exist.
- After checking balance or inventory.
- Before the update statement.
- After writing but before commit.
- After commit but before returning response.
- Before sending ACK for a message.

A hook placed too early or too late may fail to produce the race condition under test. Document which hook represents which business step.

## 7. Testing two operations booking a limited resource

A common scenario group is two operations competing for one finite resource: the last seat, last room, last slot, or last unit of inventory.

### 7.1. Last seat booking example

Initial state:

- Trip capacity is 40.
- 39 seats are confirmed.
- 1 seat remains.
- Two customers A and B submit a request to book one seat concurrently.

Valid outcomes under an anti-overbooking contract:

- One request is confirmed.
- The remaining request is rejected or waitlisted.
- Confirmed seats do not exceed 40.
- Only one active booking exists for the last seat.

Invalid outcomes:

- Both bookings are confirmed for the same seat.
- Two bookings get different seats, raising confirmed count to 41.
- One request reports rejection yet still emits a confirmation event.

### 7.2. Sample test case

| Field | Content |
|---|---|
| Test ID | TC-CONC-SEAT-001 |
| Requirement | REQ-BOOK-CAPACITY-01 |
| Preconditions | Trip T-01 has capacity 40, confirmed 39 |
| Input | Requests A and B both book one seat |
| Action | Synchronize both requests after the seat availability check |
| Expected | At most one request is confirmed; the other is rejected or waitlisted |
| Invariant | confirmed seats do not exceed 40 |
| Oracle | Booking records, seat assignment, responses, and events |
| Traceability | Requirement, overbooking risk, and test run |

### 7.3. Variants to test

- The same user sends two requests.
- Two different users send requests concurrently.
- Two requests share the same idempotency key.
- Two requests have different keys but target the same seat ID.
- One request cancels a seat while another request books.
- A reservation expires right as a new request arrives.
- One request retries after its response was lost.

Each variant can have different expected results. In particular, the same user or same key does not automatically replace capacity and uniqueness checks in the database.

## 8. Testing two operations deducting inventory

Inventory is a frequently shared resource in e-commerce and warehouse systems.

Suppose SKU-01 has 10 available items. A orders 6, B orders 5.

If backorders are not allowed, both cannot be confirmed because total demand is 11. The system must ensure one of these outcomes:

- A is confirmed, B is rejected.
- B is confirmed, A is rejected.
- One order is reserved, the other waits.

Which outcome is chosen depends on priority policy, but the invariant remains constant: total reservations and issued quantity must not exceed available stock.

### 8.1. Distinguishing available, reserved, and on-hand

An inventory model may have:

- On-hand: physical quantity.
- Reserved: quantity held for orders.
- Available: quantity eligible for new orders.

For example:

\[
\text{Available} = \text{On-hand} - \text{Reserved}
\]

Tests must use the product's exact definition. If the system allows overselling or backorders, expected results will differ.

### 8.2. Inventory oracle

- On-hand quantity is non-negative if policy requires.
- Reserved does not exceed on-hand if there are no backorders.
- Each order creates reservations for the exact quantity only.
- Retrying the same operation does not create a second reservation.
- Total stock deductions equal the sum of committed transactions.
- Rejected requests emit no stock-deduction events.

### 8.3. Sample test case

| Field | Content |
|---|---|
| Test ID | TC-CONC-STOCK-002 |
| Requirement | REQ-INVENTORY-AVAILABLE-02 |
| Preconditions | SKU-01 on-hand 10, reserved 0 |
| Input | A orders 6, B orders 5 |
| Action | Both requests read available before reserving |
| Expected | Do not confirm total reservations exceeding 10; at least one request is rejected or queued |
| Invariant | reserved does not exceed on-hand |
| Oracle | Inventory ledger, reservation table, order state |

## 9. Testing two operations using the same balance

An account has a balance of 1,000,000 VND. Two concurrent transactions each withdraw 700,000 VND. If both read the initial balance and pass the sufficiency check, the system might accept a total withdrawal of 1,400,000 VND.

### 9.1. Rules to protect

- Balance does not fall below the permitted threshold.
- Each accepted transaction is recorded exactly once.
- Total debits do not exceed available balance and limit.
- A rejected transaction creates no debit ledger entry.
- Displayed balance matches the committed ledger.

### 9.2. Sample test case

| Field | Content |
|---|---|
| Test ID | TC-CONC-BALANCE-003 |
| Requirement | REQ-ACCOUNT-NO-OVERDRAW-01 |
| Preconditions | Account A-01 has available balance 1,000,000 VND |
| Input | Two withdrawal commands of 700,000 VND with distinct operation IDs |
| Action | Synchronize both commands after reading balance and before writing debit |
| Expected | At most one command succeeds if no additional credit limit exists |
| Invariant | Available balance is non-negative; ledger only contains debits of accepted transactions |
| Oracle | Account balance, ledger, transaction status, and responses |

### 9.3. Distinguishing two operations from a retry

If two commands have different operation IDs, they represent two distinct intents competing for the balance. If they share the same operation ID and payload, they may be a retried operation requiring idempotency.

Tests should cover both cases to avoid confusing deduplication with balance control.

## 10. Testing two operations updating the same record

Two clients may read the same profile and then edit either different fields or the same field.

### 10.1. Editing the same field

Clients A and B both read version 7 of a profile. A changes the address to X, B changes the address to Y.

With resource-wide optimistic concurrency:

- One update is accepted.
- The other update receives a conflict because the version changed.
- Neither update is silently overwritten.
- The conflicted client must re-read and handle per policy.

### 10.2. Editing two different fields

Client A edits the address, B edits the phone number. If the contract uses a whole-resource version, one request may conflict even though the fields differ. The client needs to re-read and merge changes if business rules allow.

If the contract supports field-level merging, both can be accepted. Tests must verify the merge policy rather than assuming it.

### 10.3. Sample test case

| Field | Content |
|---|---|
| Test ID | TC-CONC-RECORD-004 |
| Requirement | REQ-PROFILE-VERSION-01 |
| Preconditions | Profile P-01 has version 7 |
| Input | A and B both read version 7 and both edit address |
| Action | A writes first; B writes using version 7 |
| Expected | A succeeds; B receives conflict; A's data remains intact |
| Invariant | Version does not roll back; no committed changes are lost |
| Oracle | Profile representation, version, audit, and responses |

## 11. Testing two operations creating the same business key

Two requests may concurrently create a resource with the same external reference. If the application only checks before inserting, both may observe it does not exist yet.

For example:

1. A checks `external_ref = EXT-100`, not found.
2. B checks `EXT-100`, not found.
3. A inserts.
4. B inserts.

Without a unique constraint or atomic insert operation, data can be duplicated.

Tests need to:

- Send two distinct requests with the same business key.
- Synchronize after the pre-insert check step.
- Verify only one resource is created.
- Verify the other request receives a conflict or the existing result per contract.
- Verify side effects are not emitted twice.
- Check scope: the same key in another tenant may be allowed if specified by the contract.

## 12. Testing two workers claiming the same job

In a queue system, two workers can compete to claim the same job if the claim mechanism is non-atomic or a lease expires while the old worker is still running.

### 12.1. Claim model

A job may have statuses:

| Status | Meaning |
|---|---|
| READY | Eligible to be claimed |
| CLAIMED | Claimed by a worker |
| RUNNING | Currently processing |
| COMPLETED | Finished |
| FAILED | Failed per contract |
| RETRYABLE | Eligible to be claimed again |

When two workers concurrently claim a READY job, only one worker becomes the valid owner. The other worker must recognize the job was claimed or pick up a different job.

### 12.2. Lease and fencing token

A lease grants ownership for a time duration. If the lease expires, another worker can claim the job. However, the old worker might still be running due to a long pause or network disconnect and then resume.

A fencing token is an incrementing value attached to each ownership grant. The target storage or resource rejects operations from a token older than the newest token. This mechanism prevents a worker that lost its lease from continuing to write data.

Tests should simulate:

- Worker A receives lease token 10.
- A's lease expires.
- Worker B receives token 11.
- A resumes and attempts to write results using token 10.
- B writes using token 11.

Expected: storage rejects stale writes from A if the contract uses fencing tokens.

### 12.3. Sample test case

| Field | Content |
|---|---|
| Test ID | TC-CONC-WORKER-005 |
| Requirement | REQ-JOB-SINGLE-OWNER-01 |
| Preconditions | Job J-01 is in READY status |
| Input | Workers A and B concurrently claim J-01 |
| Action | Synchronize both workers at the claim point |
| Expected | Only one worker receives valid ownership |
| Invariant | No two concurrent owners exist at the same time |
| Oracle | Job state, lease owner, token, and execution ledger |

## 13. Write skew: two operations write different rows but break the same invariant

Some race conditions cannot be caught by checking the same row alone. Two operations can read the same overall condition and then update different records.

For example, an on-call schedule has two doctors A and B, with the invariant that at least one doctor is always on duty:

1. Transaction A reads that both A and B are ON_DUTY.
2. Transaction B also reads that both are ON_DUTY.
3. A updates A to OFF_DUTY.
4. B updates B to OFF_DUTY.
5. Both transactions write two different rows and both commit.
6. No doctor remains on duty.

Tests must verify the invariant across the entire dataset after both transactions finish. A test checking only that each row updated successfully will miss the bug.

### 13.1. Sample test case

| Field | Content |
|---|---|
| Test ID | TC-CONC-WRITESKEW-006 |
| Requirement | REQ-SCHEDULE-ONCALL-01 |
| Preconditions | Both A and B are ON_DUTY |
| Input | A requests leave; B requests leave |
| Action | Synchronize both transactions after reading the active on-call set |
| Expected | Final state with 0 doctors on duty is disallowed |
| Invariant | Count of ON_DUTY personnel is always greater than or equal to 1 |
| Oracle | Schedule table, transaction results, and audit |

## 14. Designing tests for locks, timeouts, and deadlocks

When a system uses locks, tests need to check behavior when one operation holds a resource and another wants to access it.

Cases:

- B waits while A holds the lock.
- A commits and B proceeds with fresh data.
- A rolls back and B proceeds.
- B exceeds the lock timeout.
- Two transactions acquire multiple locks in opposite orders.
- The lock owner crashes.
- The lease expires while the old worker has not stopped.

### 14.1. Lock timeout

Expected results should specify:

- Returned error code or status.
- Whether the transaction rolls back completely.
- Whether the client can retry.
- Whether any side effects executed before timeout.
- Whether the resource is released after the owner finishes.

### 14.2. Deadlock

A deadlock can occur when A locks resource X and waits for Y, while B locks Y and waits for X.

Tests should establish a controlled lock ordering and verify:

- The database selects a transaction to roll back according to supported behavior.
- The surviving transaction can complete.
- The application handles deadlock according to retry policy.
- No partial data is wrongly committed.
- Out-of-transaction side effects are not duplicated.

Do not use sleeps to try to trigger a deadlock. Use a barrier or hook after each transaction acquires its first lock.

## 15. Testing side effects when two operations compete

A request may mutate the database while also emitting events, sending emails, calling providers, or recording ledger entries. Checking only the primary row can miss duplicate impacts.

For example, when two requests concurrently confirm a booking:

- One active booking.
- One seat assignment.
- One BookingConfirmed event per contract.
- One confirmation email if policy requires sending once.

If the API returns a conflict to one request yet still emits a confirmation event, the system violates its contract.

### 15.1. Side-effect matrix

| Side effect | Oracle |
|---|---|
| Database rows | Count and state of records |
| Ledger | Debit/credit totals matching committed transactions |
| Messages | Event ID, operation ID, and number of consumer applications |
| Email/SMS | Number of notifications emitted per contract |
| External providers | Transaction reference or idempotency record |
| Audit | Actor, version, request, and outcome |
| Cache | Post-commit value, invalidation, and consistency policy |

### 15.2. Checking commit boundaries

Tests should simulate:

- Failure before commit.
- Commit succeeds but response is lost.
- Commit succeeds but event publishing fails.
- Event published but worker crashes before ACK.
- Worker retries after side effects were already committed.

Each failure point requires its own expected result. Do not collapse all failures into "the request must retry and succeed."

## 16. Distinguishing result correctness from fairness

A system can preserve invariants yet still suffer from fairness or starvation issues. For example, one request is continually rejected because other requests keep acquiring the lock first.

Properties that may need verification:

- No worker is starved indefinitely.
- Long-waiting requests are handled per priority policy.
- Locks are released when transactions end.
- Wait times fall within published bounds.
- An actor cannot monopolize resources beyond quota.

Fairness is not always a requirement. If the contract specifies no priority ordering, tests should not impose a specific order. You can check system-level liveness: operations must eventually complete or fail cleanly within bounds.

## 17. Liveness and safety in concurrency tests

Two property groups help organize oracles:

- **Safety:** something bad never happens. For example, no overselling, no double debit, no two concurrent valid owners.
- **Liveness:** something good eventually happens. For example, requests do not hang indefinitely, locks are released, and workers can keep making progress.

A system can satisfy safety while violating liveness: no overselling, yet all requests lock up and time out. Conversely, a system can have liveness while violating safety: requests always complete fast, yet inventory goes negative.

Tests should check both when required by the contract.

## 18. Structure of a concurrency test case

A competing-operations test case should include these fields:

| Field | Purpose |
|---|---|
| Test ID | Unique identifier |
| Requirement ID | Source rule |
| Risk | Consequence if a defect occurs |
| Shared resource | Shared resource or invariant |
| Initial state | State before the test |
| Operation A | Actor, input, read set, write set |
| Operation B | Actor, input, read set, write set |
| Synchronization point | Barrier, hook, or synchronization condition |
| Execution schedule | Sequence of steps to produce |
| Expected responses | Result per request |
| Expected final state | Final state |
| Invariants | Conditions that must always hold |
| Side effects | Impacts to verify |
| Evidence | Logs, traces, database snapshots, ledger |
| Reproducibility | Seed, worker ID, schedule, or configuration |

### 18.1. General test case template

~~~text
Test ID:
Requirement:
Risk:
Shared resource:
Initial state:
Operation A:
Operation B:
Synchronization point:
Execution schedule:
Expected response A:
Expected response B:
Expected final state:
Invariant:
Side effects:
Evidence:
Reproduction data:
~~~

Without an initial state or synchronization point, the test may fail to reproduce contention. Without an invariant or expected final state, the test may only prove that requests ran rather than that data remained correct.

## 19. Matrix of two-operation competing scenarios

The matrix below helps select meaningful scenarios. You do not need to run every combination if risk is low; prioritize by consequence and likelihood.

| ID | Resource | Operation A | Operation B | Primary risk |
|---|---|---|---|---|
| C-01 | Last seat | Book seat | Book seat | Overbooking |
| C-02 | SKU | Issue 6 | Issue 5 | Oversell or lost update |
| C-03 | Balance | Withdraw 700k | Withdraw 700k | Overdraw or wrong debit |
| C-04 | Profile | Edit address | Edit address | Overwritten update |
| C-05 | Business key | Create order EXT-1 | Create order EXT-1 | Duplicate resource |
| C-06 | Job | Worker A claims | Worker B claims | Two owners processing concurrently |
| C-07 | On-call schedule | A goes off-duty | B goes off-duty | Write skew |
| C-08 | Lease | A renews | B claims after TTL | Stale worker writes data |
| C-09 | Accounts | Transfer A→B | Transfer B→A | Deadlock or wrong balance |
| C-10 | Reservation | Cancel hold | Create new booking | Contention at release timing |

## 20. Controlling data and execution environment

Concurrency tests need an environment capable of setting up exact initial state and observing outcomes after all operations complete.

Before running:

- Create an isolated fixture per test.
- Use resource keys that do not collide with other tests.
- Control transactions and connection pools.
- Identify database engine and isolation level.
- Synchronize clocks if timestamps participate in logic.
- Disable or control background jobs that could alter the same data.
- Clean up data after the test.
- Collect traces and logs by operation ID.

### 20.1. Avoiding cross-test interference

Two tests running in parallel may accidentally use the same SKU or account. Failures then stem not from the two operations in the test case, but from the test suite competing with itself.

You can:

- Create separate tenants or resources.
- Namespace by test run.
- Seed independent data.
- Use transaction rollback where appropriate.
- Serialize tests only when resources cannot be isolated.

Never use a shared fixture and expect all concurrency tests to run independently.

### 20.2. Post-cleanup checks

After the test, verify:

- No open transactions remain.
- Locks or leases have been released.
- Background workers and tasks have stopped.
- Fixtures are deleted or reset.
- Test messages do not linger unexpectedly in queues.
- No real side effects occurred in external environments.

Broken cleanup can affect subsequent tests and should be reported separately.

## 21. Measuring concurrency test quality

Do not measure only the number of concurrent requests sent. More useful metrics include:

- Number of intentional interleaved schedules executed.
- Number of contention points triggered.
- Rate of tests that actually synchronized at read/check/write.
- Number of invariants verified.
- Number of final states checked against the sequential model.
- Counts of succeeded, conflicted, timed-out, and rolled-back requests.
- Reproducibility rate when re-running the same schedule.
- Number of findings converted into regression tests.
- Execution duration and resource usage.

Code coverage can help, but it does not prove two operations truly overlapped at the target check point. Log barrier hits, hooks, or traces to prove the execution schedule occurred.

## 22. Common mistakes

- **Only sending two requests close together:** does not guarantee they contend at the read/write point.
- **Using fixed sleeps:** execution schedules are unstable across environments.
- **Checking only responses:** misses invariants broken in the database.
- **Not defining the shared resource:** tests lack a clear target.
- **Ignoring reservations or side effects:** oracles miss part of business state.
- **Assuming both requests must succeed:** overlooks conflict as a valid outcome.
- **Testing only single-row contention:** misses write skew across multiple rows.
- **Testing only sequentially:** fails to trigger race conditions.
- **Not testing timeouts and deadlocks:** misses liveness defects.
- **Using shared fixtures:** tests generate unintended contention among themselves.
- **Not recording execution schedules:** makes failures hard to reproduce.
- **Not distinguishing retries from new operations:** mistakenly deduplicates or creates duplicate side effects.
- **Not checking post-commit state:** a success response might not reflect final side effects.
- **Relying solely on coverage:** does not prove critical interleavings occurred.

## 23. Competing-operations test review checklist

| Category | Question |
|---|---|
| Resource | Do both operations truly affect the same resource or invariant? |
| Scope | Within what scope is the resource shared? |
| Initial state | Does the initial state establish contention conditions? |
| Operation A/B | Are inputs, actors, read sets, and write sets clear? |
| Invariant | Are there concrete rules to evaluate final state? |
| Schedule | Is the interleaved schedule described and controlled? |
| Synchronization | Are barriers or hooks placed at the exact contention points? |
| Responses | Are expected results per request aligned with the contract? |
| Final state | Is state read from an authoritative source? |
| Side effects | Are ledger, events, notifications, and providers checked? |
| Safety | Does the test prevent overbooking, overselling, duplicates, or data loss? |
| Liveness | Are timeouts, deadlocks, or starvation checked where needed? |
| Isolation | Does the test run independently of other fixtures and workers? |
| Reproduction | Are schedules, traces, worker IDs, and operation IDs saved? |
| Traceability | Does the test link to requirements, risks, and invariants? |

## 24. Practical workflow

When designing a test for two operations competing for the same resource:

1. Select a resource or invariant with significant risk.
2. Identify scope, business key, and authoritative data source.
3. Write invariants and contract-permitted outcomes.
4. Describe Operation A and Operation B separately, including inputs, actors, read sets, and write sets.
5. Sketch sequential schedules to determine baseline valid outcomes.
6. Identify interleaved schedules that could corrupt the outcome.
7. Choose barriers, latches, or hooks to control contention points.
8. Run both operations with isolated fixtures and full tracing.
9. Check per-request responses, final state, and all side effects.
10. Compare results against invariants and a valid sequential order if required by contract.
11. Check timeouts, rollbacks, deadlocks, retries, and cleanup.
12. Save the execution schedule for reproduction and turn findings into regression tests.
13. Link tests to requirements, risks, and test evidence.

Good concurrency test design starts from shared resources and invariants, not from increasing request volume. When execution schedules are controlled, per-operation expected results are specified, and final state is verified independently, tests can uncover defects such as overbooking, overselling, lost updates, duplicate side effects, write skew, and dual job ownership. Traceability from tests to requirements and risks helps the team explain why a result is valid and why a specific competing schedule must be guarded.
