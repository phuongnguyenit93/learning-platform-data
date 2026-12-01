# Verifying Invariants When Migrating to a Serializability Mechanism

When migrating a business workflow to the SERIALIZABLE isolation level, the goal is not merely to make transactions conflict less or force certain queries to wait. The goal is to guarantee that all committed transactions produce an outcome equivalent to a serial execution order, thereby keeping business rules valid.

To verify the migration, start from the **data invariant**: the condition that must hold true before and after every transaction permitted to commit. Then construct concurrent execution schedules capable of violating that condition, run them under both the current isolation level and SERIALIZABLE, handle aborted transactions, and compare the final state against a valid serial outcome.

SERIALIZABLE does not fix flawed business logic on its own. It controls dependency relationships between transactions. If a transaction checks the wrong condition, skips a write path, or the application fails to handle serialization errors properly, changing the isolation level alone is not enough to prove the workflow is safe.

## 1. What Is an Invariant and Why Define It First?

An invariant is a condition that data must satisfy at every valid commit boundary. An invariant can apply to a single row, a group of rows, or an entire dataset.

Examples:

- An account balance must not be negative.
- An order code must be unique.
- Each room must have registered attendees not exceeding its capacity.
- A shift must always have at least one employee on call.
- Total allocated quantity must not exceed the granted quota.
- Each order may be paid only once.

Not every invariant requires SERIALIZABLE. If a rule can be expressed using CHECK, UNIQUE, a foreign key, or a conditional UPDATE statement, prefer direct data constraint mechanisms. SERIALIZABLE is useful when a rule depends on multiple reads and writes, multiple rows, or a dataset that concurrent transactions may observe across different snapshots.

### Classifying Invariants and Protection Mechanisms

| Invariant Type | Example | Typically Suitable Mechanism |
|---|---|---|
| Single-row | Non-negative quantity | CHECK constraint and conditional UPDATE |
| Uniqueness | Non-duplicate email or order code | UNIQUE constraint |
| Inter-row relationship | Child row must reference existing parent row | Foreign key |
| Multi-row aggregate | Total allocation does not exceed quota | Appropriate data constraints, aggregate/guard row, or SERIALIZABLE |
| Multi-read-dependent rule | Always at least one employee on call | SERIALIZABLE or a shared locking protocol followed by all transactions |

An invariant must be written as a testable condition. Avoid vague descriptions like "data must be consistent" without specifying which data, which scope, and what the true condition is.

For example, instead of writing "the shift must be covered", write:

**For every active shift, the count of employees with status ON_CALL must be greater than or equal to 1.**

This condition clearly specifies the row set to inspect, the count to perform, and the minimum value to maintain.

## 2. What Does SERIALIZABLE Guarantee?

An execution schedule is called serializable if its outcome is equivalent to some order of running transactions one at a time. The DBMS may still execute transactions with overlapping timelines; it only needs to guarantee that committed results can be explained by a valid serial order.

Suppose two transactions A and B run concurrently. If the concurrent schedule yields an outcome equivalent to A running before B, or B running before A, that schedule is serializable. If no order can explain the outcome, the schedule is not serializable.

SERIALIZABLE is the isolation level requiring the DBMS to prevent or detect schedules that fail this condition. Depending on the DBMS, it may:

- Block transactions with locks when necessary.
- Track read/write dependencies and abort a transaction when a dangerous schedule is detected.
- Reject an update operation because data on which the transaction relied has changed.
- Require the application to retry the aborted transaction.

Therefore, a transaction running at SERIALIZABLE can fail even when the SQL syntax is valid and data is valid. This is a normal coordination outcome. The application must handle that error as an expected execution branch.

### SERIALIZABLE Does Not Replace Invariants

Suppose business rules forbid a negative balance, yet code permits deducting more than the balance. SERIALIZABLE can execute that transaction serially; the result can still be a negative balance if transaction logic is wrong.

Similarly, if another API updates data without checking business rules, or a needed constraint was never declared, SERIALIZABLE will not synthesize the missing rule.

All three layers must be present:

1. **Well-defined invariant**: know which condition must always hold.
2. **Transactions protecting the rule**: all relevant read/write operations perform checks and updates inside proper transaction boundaries.
3. **Correct concurrency handling in DBMS and application**: isolation levels, constraints, locks, or conflict-detection mechanisms are configured properly; aborted errors are handled properly.

## 3. Multi-Row Invariant Example: Always Leaving at Least One Employee On Call

Suppose a table stores on-call statuses:

~~~sql
CREATE TABLE on_call_roster (
    employee_id BIGINT PRIMARY KEY,
    is_on_call BOOLEAN NOT NULL
);

INSERT INTO on_call_roster (employee_id, is_on_call)
VALUES
    (1, TRUE),
    (2, TRUE);
~~~

The business invariant is:

~~~sql
SELECT COUNT(*)
FROM on_call_roster
WHERE is_on_call = TRUE;
~~~

The result must always be greater than or equal to 1 after every valid transaction commit.

Two users simultaneously attempt to take an employee off call. Each transaction follows the workflow:

1. Count the number of employees currently on call.
2. If the count is greater than 1, allow taking the selected employee off call.
3. Commit.

The logic can be illustrated as:

~~~sql
BEGIN;

SELECT COUNT(*)
FROM on_call_roster
WHERE is_on_call = TRUE;

-- If on-call count is greater than 1:
UPDATE on_call_roster
SET is_on_call = FALSE
WHERE employee_id = 1;

COMMIT;
~~~

The other transaction executes similarly for employee_id = 2.

At an isolation level that only provides a stable snapshot without preventing write skew, both transactions can count 2 employees on call. A updates row 1; B updates row 2. Because the two transactions write different rows, they do not necessarily hit a write conflict on the same row. Both can commit, leaving 0 employees on call and violating the invariant.

This is write skew. It shows that row-level checks or watching only same-row write conflicts is insufficient to protect an aggregate rule.

When running the same logic under SERIALIZABLE, the DBMS must ensure an outcome equivalent to a serial order. If A is ordered first, A takes employee 1 off call. When B is evaluated after A, B must see only one employee remaining on call and must not take employee 2 off call. A DBMS implementing SERIALIZABLE can detect the dangerous dependency and abort one transaction rather than letting both commit.

### Re-Checking the Invariant After Execution

After all transactions complete or have been retried, run the verification query:

~~~sql
SELECT COUNT(*) AS active_on_call
FROM on_call_roster
WHERE is_on_call = TRUE;
~~~

The expected condition is:

~~~text
active_on_call >= 1
~~~

A final check query is necessary but insufficient. A thorough verification must also confirm that the aborted transaction was handled properly by the application, and that the retry re-read the fresh state before deciding.

## 4. Write the Condition First, Competing Schedules Second

A common mistake when testing SERIALIZABLE is firing many random requests and merely checking whether any exceptions occurred. That approach does not prove the invariant.

Start with a brief specification for each rule:

| Component | Question to Answer |
|---|---|
| Data scope | Does the invariant apply to a row, row group, account, or whole system? |
| True condition | Which expression must always evaluate to true? |
| Starting point | Which initial state is considered valid? |
| Participating transactions | Which flows can concurrently read or write data in this scope? |
| Dangerous schedule | Which interleaved read/write steps can break the condition? |
| Valid outcomes | Which final states are equivalent to a serial order? |
| Error handling | Will an aborted transaction be retried, report a conflict, or be rejected by business rules? |

Then construct deliberate execution schedules. For example, with shifts:

~~~text
Initial state: employees 1 and 2 are both on call.

Transaction A                    Transaction B
--------------                    --------------
BEGIN                             BEGIN
Count on-call = 2                 Count on-call = 2
UPDATE employee 1: off            UPDATE employee 2: off
COMMIT                            COMMIT or aborted
Check on-call count               If retried: re-read on-call count
                                  Go off call only if someone else remains on call
~~~

This schedule constructs a specific contention scenario. It directly tests the dependency relationship between two transactions rather than hoping random load accidentally triggers write skew.

## 5. Comparing Against Reference Serial Outcomes

A strong verification method is constructing reference outcomes from serial logic.

With the exact same initial state and business requests:

1. Run A then B sequentially, with no overlap.
2. Record results, accepted operations, and invariants after each commit.
3. Run B then A sequentially.
4. Run A and B concurrently under the old isolation level.
5. Run A and B concurrently under SERIALIZABLE, with production-like retry handling.
6. Compare outcomes of completed concurrent schedules against valid serial outcomes.

Outcomes across every serial order do not have to be identical. If A and B have different business effects, A before B may yield a different result from B before A. What must be proven is that the concurrent result is equivalent to at least one valid serial order and the invariant still holds.

### Allocation Quota Example

Suppose a campaign has a quota of 100 units. Multiple transactions can create individual allocations. Invariant:

~~~text
SUM(allocation.amount) <= campaign.limit
~~~

Two transactions both read total allocations as 80, and each wants to add 15. If both validate against an old snapshot and insert into two different allocation rows, the new total could reach 110.

A serial schedule produces:

- Transaction A runs first: 80 + 15 = 95, accepted.
- Transaction B runs second: 95 + 15 = 110, exceeds quota so rejected.

Or in the reverse order, B is accepted and A is rejected. A concurrent schedule under SERIALIZABLE must yield an outcome equivalent to one of those two orders, or abort a transaction so the application retries and makes a fresh decision.

Verification query:

~~~sql
SELECT
    c.campaign_id,
    c.limit_amount,
    COALESCE(SUM(a.amount), 0) AS allocated_amount
FROM campaigns c
LEFT JOIN allocations a
    ON a.campaign_id = c.campaign_id
GROUP BY c.campaign_id, c.limit_amount;
~~~

Every returned row must satisfy:

~~~text
allocated_amount <= limit_amount
~~~

For real data, consider how total allocations are stored and updated, numeric precision, and whether transactions can write through multiple services. An atomically updated summary row or a guard row may be a suitable choice when you want an explicit contention point. SERIALIZABLE is an option when the rule to protect depends on multiple reads/writes and the DBMS supports the required semantics.

## 6. Designing Repeatable Concurrency Tests

A reliable test must control step ordering. Do not use fixed sleeps hoping both transactions read before either writes. Machine speed, CI load, and background activity can alter execution order.

Use two or more independent connections and a synchronization primitive in the test harness such as a barrier, latch, or promise:

1. Initialize valid starting data.
2. Open connections A and B.
3. Begin transactions on each connection at the isolation level under test.
4. Have each transaction perform its required reads.
5. Wait until both confirm reads have completed.
6. Have both execute competing updates.
7. Capture outcomes: commit, serialization failure, deadlock, or timeout.
8. If retries apply, re-run the entire transaction on a fresh connection/transaction the same way production application code does.
9. Read the final state and evaluate all invariants.

The test flow can be illustrated as:

~~~text
Initialize valid data
          |
          v
Open connections A and B
          |
          v
Begin transactions at target isolation level
          |
          v
A reads data ---- B reads data
          |              |
          +--- Barrier --+
                 |
                 v
       A and B both attempt writes
                 |
                 v
     Collect commit or abort outcomes
                 |
                 v
      Retry whole transaction if allowed
                 |
                 v
        Check final invariants
                 |
                 v
    Compare with reference serial schedules
~~~

Tests must record which transaction committed and which aborted. Merely seeing an error does not mean the test passed; the error might stem from syntax, an unexpected timeout, or a closed connection.

### Scenarios Worth Testing

- Two transactions performing the exact same business operation on the same row.
- Two transactions updating two different rows while affecting the same aggregate invariant.
- One transaction reading data while another writes and commits.
- A transaction hitting a serialization failure and succeeding on retry.
- Retries continuing to hit conflicts and exhausting the retry limit.
- A transaction rolling back due to a business error midway through multiple statements.
- Two transactions updating multiple rows in opposite lock orders risking deadlock.
- Two duplicate submissions of the same request caused by a client retry after timeout.

Do not inspect only the final state. Verify how many times side effects executed, transaction retry counts, responses returned to callers, and recovery if the connection drops right after commit.

## 7. Verifying Retries: Aborted Transactions Must Restart from the Beginning

For DBMSs that can abort transactions on serialization conflicts, retries are part of the application contract.

Suppose a transaction performs:

1. Read on-call count.
2. Check whether enough people remain on call.
3. Update one person to off-call status.
4. Write audit history.
5. Commit.

If the DBMS aborts the transaction at commit or during a statement due to a serialization failure, the application must roll back and re-run the entire flow from step 1. Do not resend only the final UPDATE statement, because the original decision to go off call was based on an old snapshot.

General handling pattern:

~~~text
for attempt in 1..MAX_RETRIES:
    begin transaction at SERIALIZABLE

    try:
        read current state
        validate business invariant
        apply changes
        commit
        return success

    catch serialization conflict:
        rollback
        if attempt reached MAX_RETRIES:
            return retryable conflict
        wait with bounded backoff and jitter

    catch other error:
        rollback
        propagate or map the error
~~~

The code above is pseudocode, not syntax for a specific driver. Use the transaction API and error classification corresponding to your application's DBMS/driver.

Key notes:

- Retries must create a new transaction and fresh snapshot.
- Cap retry attempts; do not loop forever.
- Exponential backoff with jitter can reduce synchronized collisions.
- Distinguish serialization failures from validation errors. Business errors such as "no other employee on call" should not be retried repeatedly.
- Do not send emails, process payments, or publish messages before knowing the transaction committed successfully.
- If events must be recorded alongside data changes, consider a transactional outbox so side effects are emitted idempotently after commit.

### Verifying Idempotency of Retries

A request may be resent because the client missed the response even though the DBMS committed. That differs from a serialization failure. If the application handles both by re-running an add/subtract operation, data can be modified twice.

Use an idempotency key or unique request ID so the DBMS recognizes requests already processed. Tests should simulate:

1. Transaction commits successfully.
2. Connection drops before the client receives the response.
3. Client resends the same request id.
4. Application returns the stored result without executing side effects a second time.

SERIALIZABLE does not solve duplicate request problems by itself. That is the responsibility of API design and business idempotency.

## 8. Constraints, Guard Rows, and SERIALIZABLE Can Work Together

When verifying invariants, do not assume every rule must be solved via SERIALIZABLE.

### Use Constraints When the DBMS Can Express the Rule

For example, non-negative inventory quantity:

~~~sql
ALTER TABLE inventory
ADD CONSTRAINT inventory_quantity_nonnegative
CHECK (quantity >= 0);
~~~

Or unique order code:

~~~sql
ALTER TABLE orders
ADD CONSTRAINT orders_order_code_unique
UNIQUE (order_code);
~~~

Constraints protect rules at the data level even when multiple applications write concurrently. When a constraint accurately expresses an invariant, it is usually the preferred first line of defense.

### Use Guard Rows for Multi-Row Invariants

A guard row represents a shared business resource. All transactions that can affect the invariant lock or update this row under the same protocol before modifying detail rows.

For example, each campaign has one row in `campaigns`. A quota-allocation transaction locks the campaign row with SELECT FOR UPDATE, checks the current sum, and then writes the allocation. This turns a multi-row rule into an explicit contention point.

Guard rows work only when every write path obeys the same protocol. A service inserting allocations directly while skipping the guard lock can still break the invariant.

### Use SERIALIZABLE for Complex Read/Write Dependencies

If a rule depends on predicates or a set of rows changing over time, locking one specific row may not suffice. SERIALIZABLE enables the DBMS to detect dependencies capable of producing non-serializable schedules.

In PostgreSQL, SERIALIZABLE uses SSI to detect dangerous dependency chains. In other DBMSs, implementations may rely on locking, versioning, or other controls. Verify the exact behavior of the DBMS and deployed version.

## 9. Verification Matrix When Migrating Isolation Levels

Before promoting changes to production, build a test matrix covering both correctness and operational readiness.

| Verification Group | Condition to Confirm | Expected Evidence |
|---|---|---|
| Initial state | Starting data satisfies all invariants | Valid fixtures, check queries return true |
| Serial schedules | Each valid serial order preserves invariants | A→B and B→A outcomes recorded |
| Dangerous concurrent schedules | Reproduces write skew or target conflicts | Barriers prove both read before writing |
| Legacy isolation level | Establish current behavior | Commit/abort outcomes and final state captured |
| SERIALIZABLE | No committed outcome violates invariants | A reference serial order explains the result |
| Retries | Aborted transactions restart from the beginning | Retry reads fresh snapshot and recomputes decision |
| Side effects | Never duplicated or executed before commit | Event/outbox or idempotency records accurate |
| Concurrent load | Retries and wait times remain within acceptable bounds | Metrics for serialization failures, deadlocks, latency |
| Observability | Contending transactions can be traced | Logs, traces, error codes, and business identifiers |
| Deployment parity | Isolation level config is genuinely applied | Integration tests on exact production DBMS and config |

Tests run solely against H2 or a different DBMS from production are insufficient to prove the conflict policies of PostgreSQL, InnoDB, SQL Server, or Oracle. Details like snapshot timing, predicate locking, update conflicts, and retry errors are DBMS-specific. Run integration tests on the exact DBMS, major version, and relevant configuration.

## 10. Operational Monitoring After Migration

SERIALIZABLE can increase aborted and retried transactions. That is not necessarily a bug; it may mean the DBMS is catching dangerous schedules that the weaker isolation level allowed. However, if rates climb too high, throughput can drop or latency can rise.

Monitor:

- Serialization failures by endpoint or business operation type.
- Average and high-percentile retry counts.
- Rate of transactions hitting the retry limit.
- Deadlocks and lock wait timeouts.
- Transaction durations and lock hold times.
- Request p95/p99 latency.
- Requests ultimately failing after retries are exhausted.
- Invariant checks and alerts on data violations.

Logs should capture transaction/request id, operation type, DBMS error code, isolation level, and retry count. Avoid logging sensitive data or raw SQL containing secret values.

A small serialization failure rate can be acceptable if retries are fast and total latency stays within SLA. If a hot resource causes continuous contention across many transactions, consider guard rows, atomic updates, work partitioning, or redesigning lock scopes.

## 11. Controlled Migration Process

A practical rollout can follow these steps:

1. **List invariants**: explicitly write conditions, data scopes, and affected operations.
2. **Locate all write paths**: APIs, batch jobs, workers, admin tasks, and other services that can modify the data.
3. **Select protection mechanisms**: constraints, atomic UPDATE, guard rows, explicit locks, or SERIALIZABLE per invariant.
4. **Write competing-schedule tests**: control read/write order using barriers across multiple connections.
5. **Run tests against the real DBMS**: verify exact isolation level and production configuration.
6. **Implement retries**: retry the whole transaction for the right error class, with limits and backoff.
7. **Measure performance and conflicts**: compare latency, throughput, abort rate, and lock waits against baseline.
8. **Roll out incrementally**: watch metrics, logs, and invariant checks; keep a rollback plan if load or errors exceed thresholds.
9. **Verify post-deployment**: confirm live runtime configuration, not just code or test settings.

When enabling SERIALIZABLE at the transaction level, verify that every critical access path actually executes under that isolation level. One endpoint running at SERIALIZABLE cannot protect an invariant if another batch job updates the same data at a lower level without obeying shared constraints or protocols.

## 12. Verification Sign-Off Checklist

Before concluding that migrating to SERIALIZABLE properly protects an invariant, confirm these questions:

- [ ] Does each invariant have an explicit verification expression?
- [ ] Have valid initial states and reference serial outcomes been defined?
- [ ] Have all transactions and write paths affecting the invariant been identified?
- [ ] Do tests reproduce dangerous concurrent schedules across independent connections?
- [ ] Have tests confirmed commit/abort behavior on the exact target DBMS and isolation level?
- [ ] After a retry, does the transaction re-read data and re-check invariants from the beginning?
- [ ] Are serialization errors, deadlocks, and timeouts classified separately?
- [ ] Are external side effects protected against repeated execution?
- [ ] Are constraints that can express rules enforced at the DBMS level?
- [ ] Are metrics for retries, aborts, lock waits, and latency observable post-deployment?
- [ ] Are invariants checked against production data after rollout?

A solid verification summary states which invariant is protected, which concurrent schedules were tested, which DBMS/isolation level/configuration was used, which transactions aborted and how retries behaved, along with final-state check results.

When migrating to SERIALIZABLE, what must be proven is that every committed state still satisfies business invariants and can be explained by a valid serial transaction order. Measuring commits, aborts, retries, and side effects together confirms that the system both preserves data correctness and operates reliably under concurrent load.
