# SERIALIZABLE and Execution Equivalent to a Serial Order

`SERIALIZABLE` is the isolation level that sets a strong requirement: the outcome of committed transactions must be equivalent to **some serial execution**. Individual transactions can still read, write, and interleave in time with other transactions; the DBMS does not necessarily have to finish one transaction before starting the next. What must be preserved is that committed observations and effects can be explained by a valid serial order.

This is the core of the **Isolation Levels** chapter in **Database Transaction Concurrency**. To understand and apply `SERIALIZABLE` properly, you must distinguish serial execution from serializable equivalence, identify read/write dependencies, know when a schedule can be ordered sequentially, and prepare to handle transactions aborted due to conflicts.

## 1. Why Is SERIALIZABLE Needed?

Consider a business rule: total allocations for projects in a department must not exceed a budget of 100. Currently, the used total is 90. Two concurrent requests propose allocating an additional 8 to two different projects.

Each request follows this logic: read the current total allocation; if total + 8 does not exceed 100, create the new allocation; then commit. If both read 90, each computes 98 and considers it valid. Two separate allocation rows may be written; the final total becomes 106. Each transaction performed the correct calculation on the data it saw, yet the two committed outcomes cannot be explained by any valid serial execution order under the business rule.

Condition to protect:

\[
\sum_{p \in Projects(department)} allocation(p)
\le department.limit
\]

`SERIALIZABLE` aims to prevent schedules that cannot be explained by serial execution of the committed transactions. In PostgreSQL, if the dependency structure shows the transactions cannot both commit in a valid serializable way, the DB may abort one transaction with a serialization error; the application must re-run the entire transaction from the beginning.

## 2. Serial Execution vs. Serializable Execution

### 2.1 Serial Schedule

A serial schedule runs one entire transaction to completion before another begins:

~~~text
T1: BEGIN
T1: READ X
T1: WRITE X
T1: COMMIT

T2: BEGIN
T2: READ X
T2: WRITE X
T2: COMMIT
~~~

Or the reverse order: run T2 completely, then run T1. Operations of the two transactions do not interleave. A serial schedule is easy to reason about because each transaction sees the effects of preceding transactions according to the model's read rules, but forcing every request to wait for the previous one to finish severely limits concurrency.

### 2.2 Concurrent Schedule

In a concurrent schedule, operations can interleave:

~~~text
T1: BEGIN ── READ X ───────────── WRITE Y ── COMMIT
T2:        BEGIN ── WRITE X ─ COMMIT
~~~

This schedule is not serial because T1 and T2 overlap. Nevertheless, it can be equivalent to a serial order if the reads and final writes match those of running serially in an appropriate order.

### 2.3 Serializability

A schedule is **serializable** if it is equivalent to at least one serial schedule with respect to the effects defined in the equivalence model in use. With the common approach in schedule theory, we examine read/write operations on data items and the values they observe.

For instance, T1 only modifies row A and T2 only modifies row B, neither reading nor writing the other's related data. The two transactions can interleave, and both T1 → T2 and T2 → T1 yield the same result. That schedule is equivalent to both serial schedules.

Key distinctions:

- **Serial execution** describes how the DB actually schedules operations: transactions run back-to-back.
- **Serializability** describes a property of a concurrent schedule's outcome: the outcome is equivalent to some back-to-back order.
- **SERIALIZABLE isolation** is the guarantee a DBMS provides regarding committed transactions, under that DBMS's implementation semantics.

`SERIALIZABLE` does not mean transactions necessarily start in commit order, nor does it necessarily preserve real-time ordering across all overlapping transactions. That is the additional requirement of strict serializability.

### 2.4 Example of Two Independent Transactions

Initially `A=0`, `B=0`:

~~~text
T1: WRITE A=1
T2: WRITE B=1
~~~

A concurrent schedule:

~~~text
BEGIN T1
BEGIN T2
T1 WRITE A=1
T2 WRITE B=1
T2 COMMIT
T1 COMMIT
~~~

Both serial orders are valid: T1 then T2, or T2 then T1. Both produce `A=1, B=1`. There is no data dependency between the two transactions. Hence there is no need to force a single order; the DB can execute them concurrently and the result remains serializable.

## 3. Types of Equivalence to Distinguish

The word "equivalent" must be tied to a clear criterion. Two common concepts in schedule theory are conflict equivalence and view equivalence.

### 3.1 Conflict Equivalence

Two schedules are conflict-equivalent if they contain the same operations of the same transactions and preserve the relative order of every pair of conflicting operations between two transactions.

Two operations conflict when they belong to different transactions, access the same data item, and at least one operation is a write.

| Pair of operations on the same X | Conflicting? | If first operation is in Ti and second in Tj |
| --- | --- | --- |
| `r_i(X)` then `r_j(X)` | No | No edge added |
| `r_i(X)` then `w_j(X)` | Yes | Ti → Tj |
| `w_i(X)` then `r_j(X)` | Yes | Ti → Tj |
| `w_i(X)` then `w_j(X)` | Yes | Ti → Tj |

Two reads do not conflict because both only observe data. Read/write and write/write pairs can change the value the other transaction observes or the final stored value.

**Conflict serializable** means a schedule is conflict-equivalent to some serial schedule. This criterion is straightforward to check using a dependency graph.

### 3.2 View Equivalence

View equivalence examines reads-from relationships and final writers, typically under three conditions:

1. If a transaction reads the initial value of X in one schedule, it must also read the initial value of X in the other schedule.
2. If read operation `r_i(X)` reads the value produced by `w_j(X)`, it must read from the same write operation `w_j(X)` in the other schedule.
3. For each item X, the transaction performing the final write to X must be the same in both schedules.

View equivalence is broader than conflict equivalence. Some schedules are view-serializable without being conflict-serializable, usually involving a **blind write** (writing without reading the old value). Therefore, a conflict graph checks a specific class of schedules; a cycle in the graph proves the schedule is not conflict-serializable, but should not automatically be generalized to every theoretical equivalence criterion.

### 3.3 Blind Write Example

Suppose operations only write without reading:

~~~text
T1: W1(X=1), W1(X=2)
T2: W2(X=3)
~~~

In certain schedules with blind writes, the final write order and reads-from relationships can be preserved even though swapping conflicting operations creates a conflict cycle. This is why view serializability is a broader concept. In application design, learners can start with the conflict graph because it is intuitive and has a simple check algorithm; when analyzing complex schedules, keep that limitation in mind.

## 4. Dependency Graph (Precedence Graph)

For single-version read/write schedules, the precedence graph is the classic method to check conflict serializability.

### 4.1 How to Construct It

1. Create a vertex for each transaction.
2. Find every pair of operations from two different transactions, on the same data item, where at least one is a write.
3. If Ti's operation precedes Tj's conflicting operation in the schedule, add a directed edge `Ti → Tj`.
4. Repeat for all other data items.
5. Check for cycles.

- No cycles: the schedule is conflict-serializable.
- Has a cycle: the schedule is not conflict-serializable.
- Every topological ordering of the acyclic graph is an equivalent serial order under conflict equivalence.

### 4.2 Example with a Required Order

Initially `X=0`:

~~~text
T1: R1(X=0) ---------------- W1(Y=1) -- COMMIT
T2:          W2(X=1) -- COMMIT
~~~

T1 reads X before T2 writes X, creating edge T1 → T2. The valid serial order is T1 then T2. Even though T2 commits first, T2 must follow T1 in the equivalent order so T1 can read the initial value.

### 4.3 Example with a Cycle

Initially `X=0, Y=0`:

~~~text
T1: R1(X=0) -------- W1(Y=1) -- COMMIT
T2:       R2(Y=0) -------- W2(X=1) -- COMMIT
~~~

Analysis:

- T1 reads X before T2 writes X ⇒ edge T1 → T2.
- T2 reads Y before T1 writes Y ⇒ edge T2 → T1.

~~~mermaid
flowchart LR
    T1["T1"] -->|"r1(X) before w2(X)"| T2["T2"]
    T2 -->|"r2(Y) before w1(Y)"| T1
~~~

The graph contains a cycle. We cannot place T1 before T2 and simultaneously T2 before T1. The schedule is not conflict-serializable; this is a classic write skew pattern when transactions write two different rows.

### 4.4 Topological Check Algorithm

With V transactions and E edges, Kahn's algorithm can be used:

~~~text
input: directed graph G(V, E)
compute indegree[v] for every vertex
queue all vertices with indegree 0
order = []

while queue is not empty:
    v = remove one vertex
    append v to order
    for each edge v -> u:
        indegree[u] -= 1
        if indegree[u] == 0:
            add u to queue

if length(order) == number_of_vertices:
    graph is acyclic
    order is one serial order
else:
    graph has a cycle
    no conflict-equivalent serial order exists
~~~

The algorithm runs in O(V + E). If multiple vertices have indegree 0 at the same step, picking any of them yields a valid topological order. That reflects the fact that multiple equivalent serial schedules may exist.

## 5. SERIALIZABLE in PostgreSQL

### 5.1 Common Isolation Levels

PostgreSQL supports the four SQL isolation level names, though `READ UNCOMMITTED` is treated as `READ COMMITTED`.

| Isolation Level | View/Key Characteristics in PostgreSQL | Risks to Understand |
| --- | --- | --- |
| `READ COMMITTED` | New snapshot per statement | Non-repeatable reads, phantoms, and flawed read-check-write schedules can occur |
| `REPEATABLE READ` | Transaction-stable snapshot; implemented via snapshot isolation | Blocks several anomalies, but write skew can still occur |
| `SERIALIZABLE` | Snapshot isolation combined with serializability dependency detection (SSI) | Transactions may be aborted with a serialization failure; application must retry |

Do not guess the behavior of every DBMS solely from isolation level names. Systems with locking-based repeatable read, snapshot isolation, or different MVCC designs may offer different guarantees.

### 5.2 PostgreSQL Does Not Need to Lock All Data to Achieve SERIALIZABLE

PostgreSQL uses **Serializable Snapshot Isolation (SSI)** for `SERIALIZABLE`. Transactions read from snapshots; the DB tracks read/write dependencies that could form a serializability cycle.

An important dependency form is the *read-write anti-dependency*: T1 reads a value or predicate that T2 subsequently modifies. If combined dependencies form a structure that cannot be validly serialized, SSI can reject one transaction.

To detect predicate-level interactions, PostgreSQL can use **predicate locks** (visible as mode `SIReadLock`). These are read-tracking markers for conflict detection; do not mistake them for ordinary row locks that always block writers. SSI can allow multiple transactions to keep running and then abort one when needed to preserve serializability.

### 5.3 Not Synonymous with Pessimistic Locking

A serializable implementation might use strong locks and force transactions to wait for one another. PostgreSQL SSI takes a different approach: it generally does not simply lock all data that transactions read. It tracks dependencies and can report a serialization failure.

Consequently:

- `SERIALIZABLE` is not an alternate syntax for `SELECT FOR UPDATE`.
- Not every conflict manifests as lock wait time.
- A transaction can run almost to completion and then be aborted at commit.
- The application must treat serialization failures as a normal possible outcome of concurrent execution, not necessarily an unrecoverable DB error.

### 5.4 Predicates and Phantoms

For example, transaction T1 reads:

~~~sql
SELECT count(*)
FROM reservations
WHERE resource_id = 9
  AND starts_at < TIMESTAMP '2026-12-01 11:00'
  AND ends_at > TIMESTAMP '2026-12-01 10:00';
~~~

T2 inserts a new reservation matching the predicate. Even though the two transactions do not modify the same existing row, the result set T1 relied on can change. Building a graph solely on existing row IDs can miss the relationship with newly inserted rows satisfying the condition.

SSI tracks read/write interactions at the predicate level to detect these kinds of dependencies. When analyzing manually, record the query and the set of rows it covers, not just the specific IDs returned.

## 6. Serialization Failures and Retrying the Entire Transaction

### 6.1 SQLSTATE 40001

In PostgreSQL, serialization failure errors usually carry SQLSTATE `40001`. It signals that the DBMS could not allow the transaction to finish while preserving the requested guarantee. The error can occur during statement execution or at commit time. Never assume that a transaction that has executed all its UPDATE statements is guaranteed to commit.

### 6.2 Why Must You Re-Run from the Start?

Returning to the budget example: T1 and T2 both read a total of 90. If T2 is aborted, merely re-running T2's INSERT statement would still rely on the stale decision. It must re-read the total after T1 has committed: now the total is 98, so the second request must be rejected.

Proper retry flow:

~~~text
function allocateBudget(request):
    for attempt in 1..MAX_ATTEMPTS:
        try:
            BEGIN ISOLATION LEVEL SERIALIZABLE

            currentTotal = SELECT SUM(amount)
                           FROM allocations
                           WHERE department_id = request.departmentId

            if currentTotal + request.amount > departmentLimit:
                ROLLBACK
                return BUSINESS_REJECTION

            INSERT INTO allocations(...)
            VALUES (...)

            COMMIT
            return SUCCESS

        catch error:
            if SQLSTATE(error) != "40001":
                ROLLBACK if transaction remains open
                raise error

            ROLLBACK if transaction remains open

            if attempt == MAX_ATTEMPTS:
                return RETRYABLE_FAILURE

            wait(exponentialBackoffWithJitter(attempt))
~~~

Each retry must be a new transaction with a fresh snapshot, re-reading all data affecting the decision, re-checking the invariant, and re-executing all DB operations.

### 6.3 Distinguishing Retryable Errors from Business Errors

| Outcome Type | Example | Application Behavior |
| --- | --- | --- |
| Serialization failure | SQLSTATE `40001` | Retry the entire transaction with a bound |
| Deadlock detected | PostgreSQL SQLSTATE `40P01` | May retry the entire transaction per policy |
| Unique violation | SQLSTATE `23505` | Usually a business outcome or data error; classify before deciding to retry |
| CHECK/FK violation | SQLSTATE `23514` / `23503` | Usually needs logic/data handling; do not retry blindly |
| Insufficient budget | Business condition no longer met | Business rejection; do not retry indefinitely |
| Connection lost on commit | Client unsure whether DB committed | Need idempotency key / re-read state to determine outcome |

You can build a shared retry mechanism for `40001` and certain `40P01` cases, but classify them separately, log retry counts, and enforce limits. Backoff with jitter helps reduce thundering-herd retries colliding again simultaneously.

### 6.4 External Side Effects Need Idempotency

An aborted and retried transaction re-runs application code. If code sends an email, calls a payment gateway, publishes a message, or makes an HTTP API call on the first attempt, the side effect may already have occurred even though the DB rolled back.

Common approach:

1. Inside the serializable transaction, write the business data and an outbox record.
2. Commit the transaction.
3. A worker reads the outbox and emits the event.
4. Consumers use idempotency/deduplication to tolerate duplicate deliveries.

The `40001` retry only re-runs the DB transaction part. Side effects should be deferred until after commit or designed to be idempotent.

### 6.5 When the COMMIT Response Never Reaches the Client

Another scenario is that the DB committed, but the connection dropped before the application received the response. The client does not know whether the transaction succeeded. Do not treat every network error at commit as a serialization failure and blindly recreate the business action. Use a request ID/idempotency key with a uniqueness constraint and store the outcome so resending the same intent does not create duplicate effects.

## 7. PostgreSQL Hands-On: Comparing REPEATABLE READ and SERIALIZABLE

This exercise reproduces write skew with two doctors. The goal is to demonstrate that both can commit under `REPEATABLE READ`, whereas they cannot both commit in a non-serializable schedule under `SERIALIZABLE`.

### 7.1 Preparation

Run only in a test database:

~~~sql
DROP TABLE IF EXISTS on_call_lab;

CREATE TABLE on_call_lab (
    doctor_id text PRIMARY KEY,
    is_on_call boolean NOT NULL
);

INSERT INTO on_call_lab(doctor_id, is_on_call)
VALUES ('A', true), ('B', true);
~~~

Open two independent psql windows, called Session A and Session B.

### 7.2 Testing at REPEATABLE READ

Session A:

~~~sql
BEGIN ISOLATION LEVEL REPEATABLE READ;
SELECT count(*) FROM on_call_lab WHERE is_on_call;
-- 2; keep transaction open
~~~

Session B:

~~~sql
BEGIN ISOLATION LEVEL REPEATABLE READ;
SELECT count(*) FROM on_call_lab WHERE is_on_call;
-- 2; keep transaction open
~~~

Session A:

~~~sql
UPDATE on_call_lab
SET is_on_call = false
WHERE doctor_id = 'A';
~~~

Session B:

~~~sql
UPDATE on_call_lab
SET is_on_call = false
WHERE doctor_id = 'B';
COMMIT;
~~~

Return to Session A:

~~~sql
COMMIT;
~~~

Check the state:

~~~sql
SELECT count(*) AS active_doctors
FROM on_call_lab
WHERE is_on_call;
-- Can be 0: write skew
~~~

### 7.3 Re-Running with SERIALIZABLE

Reset:

~~~sql
UPDATE on_call_lab SET is_on_call = true;
~~~

In both sessions, start:

~~~sql
BEGIN ISOLATION LEVEL SERIALIZABLE;
SELECT count(*) FROM on_call_lab WHERE is_on_call;
-- 2
~~~

Keep both transactions open after the read step, then have A update row A and B update row B. Try committing both. One transaction may receive a serialization failure. Roll back the errored session if its transaction remains open, then check:

~~~sql
SELECT count(*) AS active_doctors
FROM on_call_lab
WHERE is_on_call;
~~~

The final count must never become 0 if both decisions to go off call require keeping at least one person on call. If the losing transaction retries from the start, its count query will see the new result; the second request will be rejected. Do not assume transaction A or B will always be the winner.

### 7.4 Recording Evidence

For each run, save:

- DBMS and version.
- Each session's isolation level.
- Initial state.
- Order of every statement and SELECT results.
- Which transaction committed or aborted; SQLSTATE if any.
- Final state and invariant assertion.
- Whether the retry re-ran from the beginning or only re-ran one statement.

Merely recording "test passed" without keeping the timeline makes it very hard to prove the test actually exercised the intended write skew schedule.

## 8. When Should You Choose SERIALIZABLE?

`SERIALIZABLE` is useful when logic depends on multiple rows, predicates, or interactions difficult to guard with a single specific lock. Examples:

- Checking total allocations against a limit.
- Minimum staffing rules per group.
- Checking non-existence of a matching record before inserting.
- Selecting resources with conditions spanning multiple rows.
- Workflows involving multiple read/write steps where manually locking the whole dataset is error-prone.

Advantages: provides a unified reasoning model; reduces the need to hand-craft locks for subtle relationships; catches complex read-write interactions, including dependencies that do not look like overwriting the same row.

Costs and limitations:

- A business-valid transaction may be aborted due to conflicts with concurrent transactions.
- The application must retry the entire transaction, with bounds and retry-rate monitoring.
- Tracking dependencies and predicates has memory/CPU overhead; high-contention workloads may see reduced throughput.
- Long transactions widen the interaction window and increase conflict likelihood.
- External side effects outside the DB do not automatically roll back with the transaction.
- A single transaction with broken logic can still commit; serializable does not replace constraints and business validation.

### 8.1 When to Use a Guard Row or Pessimistic Lock?

If an invariant has a clear scope, such as a department's budget, a per-department guard row can serialize just the necessary part:

~~~sql
BEGIN;

SELECT department_id
FROM department_budget_guard
WHERE department_id = 10
FOR UPDATE;

-- Read total allocation after acquiring the lock.
SELECT COALESCE(SUM(amount), 0)
FROM allocations
WHERE department_id = 10;

-- Check, INSERT, or reject.
COMMIT;
~~~

Every transaction modifying that department's budget must use the same guard. Different departments can still proceed in parallel. Guards are easy to understand, but the protocol must be followed by every write path and lock ordering must stay consistent to avoid deadlocks.

### 8.2 When Are Constraints More Appropriate?

If a rule can be expressed via `UNIQUE`, `CHECK`, `FOREIGN KEY`, or an exclusion constraint, letting the DB enforce it directly is usually clearer. For example, "a seat can be booked only once" fits a unique constraint. However, ordinary CHECK constraints evaluate a single row, not sums across multiple rows; pick an appropriate data model/constraint for multi-row invariants.

### 8.3 Not Every Transaction Needs SERIALIZABLE

You can apply serializable to workflows with complex invariants while other simple operations use lower appropriate levels alongside constraints/atomic updates. Choosing isolation is a per-transaction and per-workload decision that must be verified on the actual DBMS.

Crucially, no code path should silently break an invariant that other transactions depend on. An invariant may require multiple update flows to share a protocol, even if one flow does not declare SERIALIZABLE.

## 9. Is SERIALIZABLE the Same as Strict Serializability?

No. The two concepts are related but distinct.

**Serializability** requires a serial order equivalent to the observations of the concurrent schedule.

**Strict serializability** adds a real-time constraint: if transaction T1 completes before T2 begins, the serial order must place T1 before T2. For two overlapping transactions, their order may still be chosen based on data dependencies.

For example, T1 commits at 10:00:00 and the client receives success. T2 starts only at 10:00:05. Strict serializability forces T1 before T2. Pure serializability does not automatically add such a real-time constraint.

Therefore, do not equate `SERIALIZABLE` in a DBMS with linearizability across all distributed APIs. Guaranteeing real-time ordering system-wide also requires considering caches, replicas, messages, external services, and how clients observe results.

## 10. SERIALIZABLE Does Not Solve Every Class of Data Bug

- **Single transaction with broken logic:** if a single transaction allows a negative balance because it skips a check, it can still commit under SERIALIZABLE. Use CHECK constraints, conditional atomic updates, and business validation.
- **Writing data outside the transaction:** emails or HTTP calls already sent are not rolled back when the transaction aborts. Use outbox, idempotency, and business compensation.
- **Unbounded retries:** under high contention, infinitely retrying transactions can amplify load. Enforce retry limits, backoff, monitor error rates, and return retryable errors to callers when thresholds are exceeded.
- **Reading from replicas or caches:** serializable transactions on the primary do not mean reads from replicas/caches share the same guarantee.
- **Multi-system interactions:** a serializable transaction in PostgreSQL does not create a global transaction spanning Kafka, Redis, payment gateways, and other services. Design sagas/outbox/idempotency appropriately.

## 11. Analysis and Design Workflow

1. **Write down the invariant:** what condition must always hold, covering which rows and predicates?
2. **Trace a schedule of two or more transactions:** identify reads, writes, read values, and commit/abort points.
3. **Check dependencies:** read/write operations on shared data, predicates, and cross-version dependencies.
4. **Build a precedence graph** if analyzing conflict serializability; check for cycles.
5. **Determine the required guarantee:** serializability, strict serializability, or a specific invariant.
6. **Select the mechanism:** SERIALIZABLE, guard row, row-set locking, constraints, or atomic updates.
7. **Design the conflict path:** handle 40001, deadlocks, business rejections, and full-transaction retries.
8. **Isolate side effects:** use outbox/idempotency for effects outside the DB.
9. **Write barrier tests:** force two transactions to read the same snapshot before writing.
10. **Measure operations:** retry rate, lock waits, latency, throughput, and transaction duration.

## 12. Self-Practice Exercises

### Exercise 1 — Two Projects Requesting Budget Simultaneously

The budget is 100, and the current total is 90. T1 adds 8 for project A; T2 adds 8 for project B.

- Write the invariant.
- Have T1 and T2 both read total 90 and write different rows.
- Explain why the final result 106 is not equivalent to any valid serial order under the budget allocation rule.
- Describe how to handle this using SERIALIZABLE and using a guard row.

Hint: after one transaction commits, the other must re-read the total as 98 and reject.

### Exercise 2 — Finding Cycles in a Precedence Graph

Given schedule:

~~~text
r1(X), r2(Y), w1(Y), w2(X), c1, c2
~~~

- Which pairs conflict?
- Which edges exist?
- Is there a cycle?
- Why can two transactions writing different rows still not both commit in this schedule while remaining serializable?

Hint: T1 reads X before T2 writes X; T2 reads Y before T1 writes Y.

### Exercise 3 — Multiple Valid Serial Orders

T1 writes A; T2 writes B; T3 reads C. No other transaction accesses the same data.

- Which dependency edges exist?
- How many topological orders are there?
- Why does serializable not require a single unique serial order?

Hint: there are no dependencies among the three transactions, so they can be freely reordered.

### Exercise 4 — Full-Transaction Retry

An application receives SQLSTATE 40001 after reading a sum and updating an allocation.

- Why is re-running only the UPDATE statement unsafe?
- Why must all data affecting the invariant be re-read?
- If the transaction already called a payment API, how should the design change?

### Exercise 5 — SERIALIZABLE and Real Time

T1 starts before T2, but the two transactions overlap. Logs show the equivalent serial order places T2 before T1.

- Does this violate serializability?
- What condition forces real-time order?
- What requirement does strict serializability add?

## 13. Self-Assessment Rubric

| Level | Learning Outcome |
| --- | --- |
| Not met | Equating SERIALIZABLE with every transaction physically running one after another |
| Basic | Distinguishing serial schedules from serializable schedules using a read/write example |
| Proficient | Constructing a precedence graph, identifying cycles, and finding a topological order |
| Solid | Understanding conflict serializability limits, snapshot isolation, and how PostgreSQL uses SSI |
| Practical Application | Implementing full-transaction retries, idempotency/outbox, barrier concurrency tests, and measuring retry/latency |

---

## Key Takeaways

`SERIALIZABLE` lets the system execute transactions concurrently while accepting only outcomes explainable by an equivalent serial order. Dependency graphs help analyze conflict serializability; cycles reveal when transactions cannot be ordered under this criterion. PostgreSQL uses SSI to detect dangerous dependency structures and can abort a transaction with SQLSTATE `40001`.

Accordingly, applications must treat serialization failures as a normal branch of concurrency handling: roll back and re-run the **entire transaction**, re-read data, re-check invariants, bound retries, and protect external side effects. Choose SERIALIZABLE when invariants are difficult to guard manually; for narrower scopes, guard rows, constraints, or conditional atomic updates may offer an easier-to-control implementation.
