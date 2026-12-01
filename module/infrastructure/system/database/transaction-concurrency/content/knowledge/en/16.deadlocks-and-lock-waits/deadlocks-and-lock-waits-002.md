# Wait-For Graphs and Dependency Cycles Between Transactions

When a transaction requests a lock held by another transaction, it must wait. While waiting, the transaction may still hold locks it acquired earlier. If multiple transactions end up waiting on each other's resources in turn, they can form a cycle where no transaction can proceed on its own. This is the core mechanism of a deadlock.

A wait-for graph represents that relationship using transactions as nodes and wait relationships as directed edges. If there is an edge from T1 to T2, it means T1 is waiting for a resource held by T2 or considered by the lock manager to be blocked by T2. When the graph contains a cycle, the transactions in the cycle are circularly dependent on one another.

The wait-for graph helps answer three key questions: which transaction is blocking which, which transactions form the deadlock cycle, and which transaction needs to be aborted to break the cycle. It also helps distinguish a long wait chain that can still make progress from an actual deadlock.

## 1. From Lock Waits to Dependency Relationships

### 1.1. One Transaction Holds a Lock, Another Must Wait

Suppose the `account` table has two rows with `id = 10` and `id = 20`. Transaction A updates row 10:

~~~sql
-- Session A
BEGIN;

UPDATE account
SET balance = balance - 100
WHERE id = 10;

-- Not COMMITted yet
~~~

Transaction B wants to update the same row:

~~~sql
-- Session B
BEGIN;

UPDATE account
SET balance = balance + 50
WHERE id = 10;

-- Statement may have to wait for A
~~~

A holds the required write lock on row 10. B requests a conflicting lock and cannot proceed yet. At this point, there is a wait relationship from B to A.

If A executes COMMIT or ROLLBACK, the lock is released and B can proceed according to the database engine's rules. This is a lock wait, not yet a deadlock because A is not waiting for B.

We can represent this relationship with an arrow:

~~~text
B  ─────waits for─────>  A
                         |
                         | holding lock on row 10
                         v
                       Row 10
~~~

The arrow points from the waiting transaction to the transaction blocking it. This direction convention is critical when reading graphs.

### 1.2. A Transaction Holds One Lock While Waiting for Another

A deadlock can occur when a transaction already holds one resource and requests another.

Example:

- A has locked row 10.
- B has locked row 20.
- A wants to lock row 20 and must wait for B.
- B wants to lock row 10 and must wait for A.

~~~sql
-- Session A
BEGIN;

UPDATE account
SET balance = balance - 100
WHERE id = 10;

-- Then requests row 20
UPDATE account
SET balance = balance + 100
WHERE id = 20;
~~~

~~~sql
-- Session B
BEGIN;

UPDATE account
SET balance = balance - 50
WHERE id = 20;

-- Then requests row 10
UPDATE account
SET balance = balance + 50
WHERE id = 10;
~~~

If A acquired the lock on row 10 and B acquired the lock on row 20 before the next two UPDATE statements run, we have:

- A holds row 10 and waits for row 20 held by B.
- B holds row 20 and waits for row 10 held by A.

Wait-for graph:

~~~text
       A ─────────> B
       ^             |
       |             |
       └─────────────┘
~~~

The two edges form the cycle A → B → A. Neither transaction can release the lock it holds on its own because both are waiting. Without external action such as rolling back or aborting one transaction, the cycle cannot break by itself.

## 2. Definition of a Wait-For Graph

### 2.1. Components of the Graph

A wait-for graph can be described as a pair:

\[
G = (V, E)
\]

Where:

- \(V\) is the set of transactions participating in wait relationships.
- \(E\) is the set of directed edges representing wait relationships.

An edge:

\[
T_i \rightarrow T_j
\]

means transaction \(T_i\) is waiting for a resource that \(T_j\) holds or is blocking according to lock queue rules.

Example:

~~~text
T1 ──> T2 ──> T3
               |
               v
              T4
~~~

In this example, T1 is waiting for T2; T2 is waiting for T3; T3 is waiting for T4. If T4 is not waiting for anyone and can finish, it can release its lock so the wait chain progresses backward from T3 to T1. This is a wait chain, not yet a deadlock.

### 2.2. When Is an Edge Created?

An edge is created when a waiting transaction's lock request is incompatible with the current lock state or with an earlier request in the queue.

For example, on a data row:

- T1 holds an exclusive lock X.
- T2 requests a shared lock S on the same row.
- S and X are incompatible.
- T2 must wait for T1.

Therefore, there is an edge T2 → T1.

The lock manager determines compatibility based on the lock mode and resource. Lock mode names vary across database engines, but the general meaning is whether two requests can be granted simultaneously.

Some resource types that can create edges:

- Row locks or index record locks.
- Range locks, gap locks, or next-key locks.
- Page locks or table locks.
- Metadata/schema locks.
- Locks arising from UNIQUE or FOREIGN KEY checks.
- Advisory locks or application locks.
- Locks on other internal resources managed by the database engine.

You should not look only for `SELECT ... FOR UPDATE` statements when investigating. INSERT, UPDATE, DELETE, and constraint checks can also generate lock requests.

### 2.3. A Transaction Can Have Multiple Outgoing Edges

A single lock request can be blocked by multiple transactions. For example, T1 wants an exclusive lock X on a resource, while T2 and T3 both hold shared locks S that are compatible with each other. Since X conflicts with both S locks, T1 may have to wait for both T2 and T3.

The graph can look like:

~~~text
       T2
        ^
        |
        |
T1 ─────┤
        |
        v
       T3
~~~

More precisely, there are two edges T1 → T2 and T1 → T3. Only when both T2 and T3 release their respective locks can T1 be granted X.

Do not assume each transaction has only one blocker. A query may require multiple resources or be blocked by multiple lock holders simultaneously.

### 2.4. A Transaction Can Have Multiple Incoming Edges

A transaction holding a hot resource can block many transactions:

~~~text
T2 ──┐
     |
T3 ──┼────> T1
     |
T4 ──┘
~~~

T1 can be the blocker of T2, T3, and T4. If T1 completes, multiple transactions can be woken up. However, if T1 ends up waiting on one of those transactions, a cycle may emerge.

A high number of transactions waiting on one blocker usually indicates a hotspot or a transaction holding locks for too long. By itself, it is not enough to conclude a deadlock.

## 3. Cycles in the Wait-For Graph

### 3.1. Two-Transaction Cycle

This is the simplest case:

~~~text
T1 ─────> T2
 ^         |
 |         |
 └─────────┘
~~~

T1 waits for a lock held by T2. T2 waits for a lock held by T1. Each transaction holds a resource that the other needs.

With a lock manager that fully represents wait dependencies, a cycle indicates that the transactions in the cycle cannot make progress through normal waiting. The database engine must break the cycle, usually by choosing one transaction as the deadlock victim and rolling it back.

### 3.2. Three-Transaction Cycle

A deadlock does not necessarily involve only two transactions:

~~~text
T1 ─────> T2
 ^         |
 |         v
T3 <───────┘
~~~

Equivalent to the edges:

\[
T1 \rightarrow T2,\quad
T2 \rightarrow T3,\quad
T3 \rightarrow T1
\]

Example:

- T1 holds a lock on row A, waits for row B held by T2.
- T2 holds a lock on row B, waits for row C held by T3.
- T3 holds a lock on row C, waits for row A held by T1.

No single transaction can release its locks without being allowed to proceed or being aborted. Looking only at the direct blocker list can miss the cycle if you do not trace the entire dependency chain.

### 3.3. Longer Cycles

With N transactions, a cycle can take the form:

\[
T_1 \rightarrow T_2 \rightarrow \cdots
\rightarrow T_N \rightarrow T_1
\]

Cycles can be longer than two or three edges. In systems with multiple tables, triggers, foreign keys, cascades, and advisory locks, a transaction may not realize it is participating in a long cycle spanning multiple components.

Example of a business workflow chain:

1. T1 updates order, then waits for inventory.
2. T2 updates inventory, then waits for payment.
3. T3 updates payment, then waits for order.

If resources are held in that order, the graph forms the cycle T1 → T2 → T3 → T1.

### 3.4. Subgraph Cycles

A graph may have many transactions and many edges, yet only a small subset forms a cycle. Example:

~~~text
T1 ──> T2 ──> T3 ──> T1

T4 ──> T2
T5 ──> T4
T6 ──> T4
~~~

T1, T2, and T3 form the deadlock cycle. T4, T5, and T6 sit in a wait chain depending on T2 or T4. When the database engine aborts a transaction in the cycle, releasing its locks allows the outer transactions to proceed.

During analysis, you must identify the exact cycle rather than merely counting sessions in the waiting state.

## 4. From Lock Resources to the Transaction Graph

### 4.1. Resource Allocation Graph

A more complete representation is a resource allocation graph. It has two types of nodes:

- Transaction nodes.
- Resource or lock object nodes.

Edges represent two relationships:

- **Request edge:** a transaction requests a resource.
- **Assignment edge:** a resource has been granted to a transaction.

Example:

~~~text
T1 ──request──> R2
                 |
                 | assigned to
                 v
                T2

T2 ──request──> R1
                 |
                 | assigned to
                 v
                T1
~~~

T1 requests R2, which is assigned to T2; T2 requests R1, which is assigned to T1.

When each resource has a single instance and lock requests are incompatible, a cycle in the resource allocation graph corresponds to a wait cycle. The wait-for graph is derived by removing resource nodes and connecting the waiting transaction directly to the transaction holding the blocking resource.

### 4.2. Converting to a Wait-For Graph

From the example above, removing R1 and R2 yields:

~~~text
T1 ─────────> T2
 ^             |
 |             |
 └─────────────┘
~~~

A wait-for graph is more compact because it focuses solely on relationships between transactions. This is a convenient representation for cycle detection.

In a database, the lock manager typically has full information about resource, owner, mode, and wait queue to build this relationship. Diagnostic tools may display blocker/waiter pairs directly or provide a deadlock graph containing both resources and transactions.

### 4.3. Why Must Lock Modes Be Considered?

A resource can be held simultaneously by multiple transactions if their lock modes are compatible. A wait dependency arises only when a new request is incompatible with one or more existing locks.

Simple example:

| Held Lock | Requested Lock | Potentially Compatible? |
|---|---|---|
| S | S | Usually yes |
| S | X | No |
| X | S | No |
| X | X | No |

This table only illustrates basic shared/exclusive locks. Real database engines have many more modes, such as PostgreSQL row-level lock modes, intent locks, update locks, or key-range locks. You must use the compatibility matrix of the running database engine to determine the exact blocker.

If two transactions both hold S on row R, both wanting to upgrade to X can cause a lock conversion deadlock, even though the initial two S locks were compatible.

## 5. Common Deadlock Patterns

### 5.1. Acquiring Locks in Reverse Order

This is the most common pattern when updating multiple rows.

~~~text
T1: lock A -> request B
T2: lock B -> request A
~~~

Each transaction acquires resources in a different order. When run sequentially, both succeed; when run concurrently, they can form a cycle.

The way to reduce this risk is to enforce a global ordering, such as always locking rows in ascending primary key order.

### 5.2. Lock Upgrade Deadlocks

Suppose T1 and T2 both read a row using a shared lock S:

~~~text
T1 holds S on R
T2 holds S on R
~~~

Then both want to update and upgrade the lock to X:

~~~text
T1 requests upgrade S -> X, must wait for T2 to release S
T2 requests upgrade S -> X, must wait for T1 to release S
~~~

Graph:

~~~text
T1 ─────> T2
 ^         |
 |         |
 └─────────┘
~~~

Prevention can involve using a locking read with an appropriate mode from the start if the transaction is certain to update, or serializing the step that acquires update permission. Specific syntax and lock levels depend on the database engine.

### 5.3. Deadlocks via Foreign Keys and Cascades

One transaction inserting a child row needs to verify that the parent row exists. Another transaction deletes the parent row or updates related child rows. If the two transactions already hold different locks and then request resources in opposite orders, they can form a cycle.

Operations that may participate:

- INSERT or UPDATE of a foreign key in the child table.
- DELETE or UPDATE of a referenced key in the parent table.
- ON DELETE CASCADE.
- ON UPDATE CASCADE.
- Triggers updating related tables.
- UNIQUE checks or secondary indexes.

Not every child INSERT and parent DELETE pair causes a deadlock. One transaction might simply wait and then fail due to a constraint violation. To conclude a deadlock, you must reconstruct the specific wait edges and cycle.

### 5.4. Deadlocks via Indexes and Lock Ranges

In InnoDB, a range scan query can use record locks, gap locks, or next-key locks. Two transactions can lock different regions and then wait to insert/update into each other's region.

Example:

- T1 holds a lock on a record or an index gap ahead of it.
- T2 holds a lock on another range.
- T1 requests the range protected by T2.
- T2 requests the range protected by T1.

Access paths and lock acquisition order on indexes can matter just as much as row update order. Missing indexes or non-sargable predicates can widen the scan range and increase the likelihood of overlap.

### 5.5. Deadlocks Caused by Triggers or Stored Procedures

An UPDATE statement can fire a trigger, which in turn reads or updates another table. If the application only inspects the outer SQL statement, the true lock acquisition order may be hidden.

Example:

~~~text
T1: UPDATE order
    -> trigger updates inventory
    -> waits for payment

T2: UPDATE payment
    -> trigger updates order
    -> waits for order
~~~

The wait-for graph is constructed from all operations inside the transaction, including triggers and stored procedures. When reading a deadlock report, inspect the internal statements and resource list, not just the initial statement sent by the application.

### 5.6. Deadlocks via Application Locks

An application may use advisory locks or application locks to protect business resources. If one thread acquires an application lock first and then a row lock, while another thread acquires the row lock first and then waits for the application lock, the system can develop a dependency cycle.

Example:

~~~text
T1 holds advisory lock A, waits for row lock R
T2 holds row lock R, waits for advisory lock A
~~~

If part of the resources is managed by the database lock manager and another part by a locking mechanism outside the database, deadlocks can cross the boundary of a single diagnostic tool. You must design a consistent lock acquisition order across all resources.

## 6. A Wait Chain Does Not Mean a Deadlock

### 6.1. A Wait Chain Can Resolve on Its Own

~~~text
T1 ──> T2 ──> T3
~~~

T1 waits for T2; T2 waits for T3. T3 is not waiting for anyone and can complete. When T3 COMMITs, it releases locks for T2. T2 continues and later releases locks for T1.

This is a blocking chain. It can significantly increase latency, but it is not a deadlock because there is no cycle.

### 6.2. One Blocker Can Cause Multiple Waiting Sessions

~~~text
T2 ──┐
T3 ──┼──> T1
T4 ──┘
~~~

If T1 is running a long transaction and holding a lock on a hot row, T2, T3, and T4 may all wait together. This is blocking fan-out. When T1 completes, the sessions can proceed according to lock-granting order.

This case requires investigation because throughput can drop, but it should not be called a deadlock if the graph has no cycle.

### 6.3. Waiting a Long Time Is Not Automatically a Deadlock

A transaction can wait for minutes because the blocker has not COMMITted yet. If the blocker is not waiting on any blocked transaction, the graph has no cycle.

A lock timeout may terminate a long wait, but a timeout is not proof of a deadlock. A deadlock is a circular dependency structure, not merely a large wait duration.

## 7. Distinguishing Wait-For Graphs from Serialization Graphs

Both graph types have transactions as nodes and directed edges, so they are easily confused. They answer two different questions.

### 7.1. Wait-For Graph

A wait-for graph represents which transaction is currently waiting on which transaction due to resource contention.

- Edge T1 → T2: T1 is waiting for T2.
- Cycle: a deadlock in the current lock dependency graph.
- Purpose: detecting and breaking deadlocks.

### 7.2. Serialization Graph or Precedence Graph

A serialization graph represents conflict ordering between transactions in an execution schedule.

- Edge T1 → T2: an operation of T1 occurred before and conflicted with an operation of T2, so an equivalent serial schedule must place T1 before T2.
- Cycle: the schedule is not conflict-serializable.
- Purpose: analyzing the serializability of an execution schedule.

For example, two transactions may perform reads/writes in an order that creates a cycle in the serialization graph without ever waiting on each other's locks if the system uses MVCC and detects conflicts at the validation step. Conversely, a deadlock can be detected and aborted before transactions complete; it is a resource-waiting issue.

| Criterion | Wait-For Graph | Serialization Graph |
|---|---|---|
| Edge represents | Waiting on another transaction | Conflict order between operations |
| Cycle means | Deadlock | Schedule is not conflict-serializable |
| Data needed | Held locks, lock requests, blockers | Read/write operations and execution order |
| Purpose | Detecting stuck transactions | Checking serializability |

Do not use a wait-for graph to conclude whether a schedule is serializable. Likewise, do not use a serialization graph in place of blocker information when trying to find an ongoing deadlock.

## 8. How Does the Lock Manager Detect Cycles?

### 8.1. Updating the Graph on Wait Requests

When a transaction requests an incompatible lock, the lock manager identifies the lock holders blocking that request and adds the corresponding edges to the wait-for graph.

For example, before T3 requests resource R:

~~~text
T1 ──> T2
~~~

T3 requests a lock held by T1, so edge T3 → T1 is added:

~~~text
T1 ──> T2
^
|
T3
~~~

If T2 later requests a resource held by T3, edge T2 → T3 is added:

~~~text
T1 ──> T2
^       |
|       v
T3 <────┘
~~~

A cycle has appeared. The lock manager may detect it immediately when adding the new edge or during the next periodic check.

### 8.2. Finding Cycles with DFS

A common detection method is traversing the graph with depth-first search (DFS). During traversal, the algorithm marks node states:

- Unvisited.
- Currently on the active traversal path.
- Finished visiting.

If an edge leads to a node currently on the active traversal path, a cycle has been found.

With an adjacency list, a single graph traversal has complexity approximately:

\[
O(|V| + |E|)
\]

Where \(|V|\) is the number of transactions in the graph and \(|E|\) is the number of wait edges. This is the basic algorithmic model; a real lock manager must also handle synchronization of lock data, queues, and graph mutations while transactions continue running.

### 8.3. Checking Reachability When Adding an Edge

Instead of periodically traversing the entire graph, a system can check when adding edge T1 → T2 whether a path from T2 back to T1 already exists.

- If no path exists yet, the new edge does not form a cycle.
- If a path already exists, the new edge closes a cycle.

This approach can detect deadlocks immediately when an edge is added, though its cost depends on graph size and how the system manages state.

### 8.4. The Graph Changes Continuously

The wait-for graph is dynamic state:

- Transaction COMMIT or ROLLBACK releases locks.
- Granted lock requests remove corresponding wait edges.
- Aborted transactions remove related edges.
- A transaction can switch from waiting on one blocker to waiting on another as queues change.
- A request can time out or be canceled before the detector runs.

Therefore, a deadlock report is a snapshot of a single point in time. During investigation, preserve the full information from the report rather than only checking current lock state after the database engine has already broken the cycle.

## 9. Lock Queues and Dependency Edges

### 9.1. Why Aren't Blockers Only Granted Lock Holders?

Some lock managers maintain queues to ensure fairness or prioritize exclusive lock requests. When an X request is waiting ahead, a later S request may have to wait behind X even though S is compatible with the currently granted S lock.

Example:

- T1 holds S on R.
- T2 requests X on R and must wait for T1.
- T3 requests S on R after T2.

In terms of pure compatibility, T3's S could be compatible with T1's S. But if the lock manager does not allow new requests to jump ahead of the waiting X, T3 must wait in the queue.

A simple graph connecting waiters only to granted lock holders may not fully represent this queue dependency. Some systems also consider earlier requests in the wait queue when determining blockers or deadlocks.

### 9.2. Lock Conversion Creates Special Dependencies

A transaction may hold an S lock and request an upgrade to X. The system must consider the transaction's existing lock and compatible locks held by other transactions.

For example, two transactions both hold S and both request X. If both upgrade requests wait for the other's S lock, a deadlock can occur.

Some database engines have update locks or specialized conversion rules to reduce this type of deadlock. You should not assume all database engines handle conversion identically.

### 9.3. Reading Graphs Provided by DBMS Tools

A database product's deadlock graph may contain:

- Process/session/transaction ID.
- Running statements.
- Lock type and mode.
- Requested resource.
- Owner or waiter.
- Wait queue and request order.
- Transaction selected as victim.

A report may present a resource allocation graph rather than a reduced wait-for graph. Read the edge legend and resource roles carefully to avoid reversing arrow directions.

## 10. How Does the Database Engine Break a Deadlock?

### 10.1. Selecting a Deadlock Victim

When the detector finds a cycle, the database engine typically picks one transaction as the victim. It aborts or rolls back that transaction to release the locks it holds. Once the locks are released, the remaining transactions can proceed.

Victim selection may consider:

- Amount of work the transaction has performed.
- Number or cost of resources needing rollback.
- Number of locks held.
- Transaction priority.
- Number of times the transaction has already been chosen as a victim.
- Recovery cost and ability of remaining transactions to progress.

Specific policies differ across database engines. Do not assume the system always aborts the newest transaction, the transaction with the fewest changes, or the transaction making the final lock request.

### 10.2. Rollback Releases Edges

Suppose the cycle is:

~~~text
T1 ──> T2 ──> T3 ──> T1
~~~

The database engine selects T2 as the victim. When T2 rolls back:

- Locks held by T2 are released.
- Lock requests T2 was waiting on are canceled.
- T1 or T3 can acquire the locks they were waiting for.
- Edges involving T2 are removed.
- The cycle no longer exists.

Rollback is an action to break the cycle, not a fix for the cause that made transactions acquire locks in opposing orders. If the application repeats the same operation schedule, the deadlock can recur.

### 10.3. Full Transaction Rollback or Partial?

Post-deadlock behavior depends on the database engine and driver:

- PostgreSQL reports `deadlock detected` and the current transaction is aborted; the application typically must ROLLBACK the transaction and retry in a new transaction.
- InnoDB typically rolls back the entire transaction chosen as the victim.
- SQL Server selects a victim and rolls back that transaction; the application receives a deadlock victim error.
- Other database engines have their own rules regarding rollback scope and session state.

Do not assume only the last SQL statement was rolled back. Rely on the error codes and transaction state of the specific product in use.

### 10.4. A Deadlock Victim Is Not Always a Business Error

A deadlock is typically a recoverable concurrency error. The transaction's data is rolled back to protect consistency. The application can retry the entire unit of work if:

- The error is accurately identified as a deadlock.
- The business logic can be re-executed.
- Side effects outside the database are controlled.
- Retry attempts are bounded.

If retries fail after a certain number of attempts, return a retryable error or route the work to another processing mechanism.

## 11. Deadlock Prevention, Avoidance, and Detection

These three concepts are related but not identical.

### 11.1. Prevention — Preventing by Breaking a Necessary Condition

Classical deadlock involves four conditions:

1. **Mutual exclusion:** a resource cannot be used concurrently by multiple transactions in conflicting modes.
2. **Hold and wait:** a transaction holds already-acquired resources while continuing to wait for others.
3. **No preemption:** resources are not arbitrarily forcibly taken from a transaction.
4. **Circular wait:** a wait cycle exists.

Prevention can be designed to break one necessary condition, for example:

- Enforcing a global ordering to eliminate circular wait.
- Acquiring all needed resources upfront if possible to reduce hold-and-wait.
- Using no-wait or aborting when a lock cannot be acquired.
- Using timestamp policies such as wait-die or wound-wait to dictate which transaction may wait or must abort.

In real database engines, acquiring all locks upfront is often difficult because the resource set can depend on data and execution plans. Lock ordering rules are usually more practical.

### 11.2. Avoidance — Avoiding Allocation into Unsafe States

Deadlock avoidance evaluates the resource allocation state before granting additional resources, ensuring the system only enters states proven to be safe.

The Banker's algorithm is the classic example in operating systems: it requires knowing in advance each process's maximum demand and available resources to determine whether a safe completion sequence exists.

In databases, it is usually hard to know beforehand every row or lock range a transaction will need, especially when queries depend on data and execution plans. Thus, Banker-style avoidance is not a common implementation for general transaction locking.

### 11.3. Detection and Recovery — Detect Then Recover

This is the common approach in DBMSs:

1. Allow transactions to acquire locks on demand.
2. When a transaction must wait, update dependency information.
3. The detector searches for cycles in the wait-for graph.
4. If a cycle exists, pick a victim.
5. Roll back the victim and release its locks.
6. Remaining transactions proceed.

This approach accepts that deadlocks will occasionally happen, while automatically detecting and breaking cycles.

### 11.4. Wait-Die and Wound-Wait

Some systems or concurrency control algorithms use transaction timestamps to avoid cycles.

**Wait-die:**

- An older transaction is allowed to wait for a younger transaction.
- A younger transaction is not allowed to wait for an older transaction; it aborts (dies) and can be retried.

**Wound-wait:**

- An older transaction can force a younger transaction to release resources by aborting the younger transaction.
- If a younger transaction needs a resource held by an older transaction, it must wait.

These rules impose an ordering by transaction age, preventing circular wait. These are conceptual algorithms; do not assume every DBMS uses wait-die or wound-wait by default.

## 12. Diagnosing with Wait-For Graphs in PostgreSQL

### 12.1. Finding Waiting Sessions and Blockers

You can inspect session states and wait events:

~~~sql
SELECT
    pid,
    usename,
    state,
    wait_event_type,
    wait_event,
    xact_start,
    query
FROM pg_stat_activity
WHERE datname = current_database()
ORDER BY xact_start NULLS LAST;
~~~

Use `pg_blocking_pids` to find PIDs blocking a session:

~~~sql
SELECT
    pid AS blocked_pid,
    pg_blocking_pids(pid) AS blocking_pids,
    wait_event_type,
    wait_event,
    query
FROM pg_stat_activity
WHERE cardinality(pg_blocking_pids(pid)) > 0;
~~~

The `pg_blocking_pids` function returns the processes blocking the specified process. You can use the output to construct edges from the blocked PID to each blocking PID.

### 12.2. Inspecting Lock Information

~~~sql
SELECT
    locktype,
    mode,
    granted,
    relation::regclass AS relation,
    page,
    tuple,
    transactionid,
    pid
FROM pg_locks
ORDER BY pid, granted;
~~~

You need to join/combine `pg_locks` with `pg_stat_activity` because a session may be waiting on another session's transaction ID. Not every wait appears directly as a row lock on relation/page/tuple.

### 12.3. Deadlock Logs

PostgreSQL writes deadlock information to the server log when detected. You can configure `log_lock_waits` and `deadlock_timeout` to assist with investigating prolonged lock waits and deadlocks. Configuration values should match the workload and logging policy.

The common SQLSTATE for deadlock is **40P01** (`deadlock_detected`). Applications should distinguish it from **40001** (`serialization_failure`), as the two errors have different causes and diagnostic information.

## 13. Diagnosing in MySQL InnoDB

### 13.1. Viewing Held and Waiting Locks

In MySQL, you can query Performance Schema:

~~~sql
SELECT *
FROM performance_schema.data_locks;
~~~

~~~sql
SELECT *
FROM performance_schema.data_lock_waits;
~~~

These tables provide information about the lock object, index, lock mode, granted or waiting status, and the relationship between request and blocker. Specific columns may vary by version.

### 13.2. Most Recent Deadlock

Use:

~~~sql
SHOW ENGINE INNODB STATUS;
~~~

The **LATEST DETECTED DEADLOCK** section typically shows two or more participating transactions, the statements involved, held locks and waiting locks, and the transaction that was rolled back.

This is the most recent deadlock report stored in InnoDB status, not a complete history of all deadlocks. For systems needing long-term investigation, configure appropriate deadlock logging and collect Performance Schema data.

### 13.3. Error Codes

InnoDB typically reports a deadlock with error 1213 and SQLSTATE **40001**. A lock wait timeout is usually error 1205. Applications must distinguish deadlocks from timeouts instead of lumping them into a single "database busy" error.

InnoDB may choose the victim based on rollback cost and internal information. Do not rely on the assumption that a transaction with fewer SQL statements is always aborted.

## 14. Diagnosing in SQL Server

### 14.1. Identifying Blocked Requests

You can inspect requests and sessions:

~~~sql
SELECT
    session_id,
    blocking_session_id,
    wait_type,
    wait_time,
    wait_resource,
    status,
    command
FROM sys.dm_exec_requests
WHERE blocking_session_id <> 0;
~~~

`blocking_session_id` helps find the direct blocker. To understand which transaction holds which locks, you can join `sys.dm_tran_locks`, `sys.dm_exec_sessions`, and `sys.dm_exec_requests`.

### 14.2. Collecting Deadlock Graphs

SQL Server can capture deadlock graphs via Extended Events, typically in the `system_health` session, or via a separately configured Extended Events session.

Deadlock XML typically contains:

- `process-list`: participating sessions/transactions.
- `resource-list`: resources and their owners/waiters.
- `victim-list`: transaction chosen as victim.

Read both `process-list` and `resource-list` to determine lock ordering. A statement may be waiting on a key lock while having previously acquired locks on another table or index.

SQL Server typically raises error 1205 for the transaction chosen as the deadlock victim. The application should roll back/start a new transaction and retry the entire business unit if appropriate.

## 15. Diagnosing in Oracle

Oracle provides dynamic views to inspect blocking sessions and locks:

- `V$SESSION` includes columns such as `BLOCKING_SESSION`, `FINAL_BLOCKING_SESSION`, `EVENT`, and `SECONDS_IN_WAIT` depending on version.
- `V$LOCK` provides lock type, mode held, and mode requested.
- Trace files can contain deadlock graph information when Oracle detects a deadlock.

Example query for blocked sessions:

~~~sql
SELECT
    sid,
    serial#,
    blocking_session,
    event,
    seconds_in_wait,
    sql_id
FROM v$session
WHERE blocking_session IS NOT NULL;
~~~

Access details for these views depend on DBA privileges and system configuration. Use trace/deadlock reports to identify resources and transactions in the cycle, rather than relying solely on a single current blocker row.

## 16. How to Read a Deadlock Report

A deadlock report often contains a lot of detail. You can read it in this order:

1. **Find the victim.** Identify which session/transaction was aborted.
2. **List the transactions in the cycle.** Do not record only the first two sessions mentioned.
3. **Identify the resources.** Table, row, index key, page, range, metadata, or application lock.
4. **Identify held locks.** Which mode did each transaction already hold on which resource?
5. **Identify requested locks.** Which mode did the transaction want, and why is it incompatible?
6. **Trace the operation sequence.** Which earlier statement inside the transaction acquired the held lock?
7. **Look for reverse ordering.** Did two code paths traverse the same resource set in different orders?
8. **Check the access path.** Did the execution plan scan broadly, use a different index, or generate range locks?
9. **Check hidden operations.** Were triggers, cascades, constraint checks, or stored procedures involved?
10. **Choose a design fix.** Standardize lock ordering, narrow queries, add appropriate indexes, or shorten transactions.

A report may show the transaction's final statement, but that statement is not necessarily where the first lock was acquired. To understand the cycle, inspect all held and waiting resources.

## 17. Example: Building a Graph from Two Sessions

Suppose we have an `inventory` table:

~~~sql
CREATE TABLE inventory (
    sku VARCHAR(20) PRIMARY KEY,
    quantity INT NOT NULL
);
~~~

T1 updates A first, then B:

~~~sql
-- Session 1
BEGIN;

UPDATE inventory
SET quantity = quantity - 1
WHERE sku = 'A';

-- Not COMMITted yet
~~~

T2 updates B first, then A:

~~~sql
-- Session 2
BEGIN;

UPDATE inventory
SET quantity = quantity - 1
WHERE sku = 'B';

-- Not COMMITted yet
~~~

Then Session 1 runs:

~~~sql
UPDATE inventory
SET quantity = quantity + 1
WHERE sku = 'B';
~~~

Session 1 waits for the lock on B held by Session 2. This creates edge:

\[
T1 \rightarrow T2
\]

Session 2 runs:

~~~sql
UPDATE inventory
SET quantity = quantity + 1
WHERE sku = 'A';
~~~

Session 2 waits for the lock on A held by Session 1. This creates edge:

\[
T2 \rightarrow T1
\]

Final graph:

~~~text
T1 ─────────> T2
 ^             |
 |             |
 └─────────────┘
~~~

There is a cycle T1 → T2 → T1. The database engine detects the deadlock and aborts one transaction. The remaining transaction continues once the locks are released.

The design approach to reduce this risk is for all code paths to update in the same lock order, such as A then B. If the data is determined dynamically, the application can sort keys in a stable order before updating. You must ensure the actual order of locking operations, not just the visual order in code.

## 18. Reducing the Risk of Forming Cycles

### 18.1. Standardize Lock Acquisition Order

Define a global order for resources:

- By table type: customer before order, order before inventory.
- By ascending primary key when updating multiple rows in the same table.
- By an agreed business resource order across services.
- For advisory locks, standardize namespaces and lock ordering.

If every transaction acquires the same resources in one consistent order, it is difficult to form a circular wait cycle caused by reverse ordering.

### 18.2. Keep Transactions Short

Transaction locks are typically held until COMMIT or ROLLBACK. You should:

- Open a transaction only when atomicity is needed.
- Never wait for user input inside a transaction.
- Avoid making HTTP/RPC or payment service calls while holding locks if they can be separated.
- Avoid large file processing and long computations inside a transaction.
- End the transaction immediately after completing the necessary changes.

Short transactions reduce how long resources stay held, thereby reducing the number of transactions that can collide into the same dependency chain.

### 18.3. Narrow the Accessed Dataset

Appropriate indexes and sargable predicates locate target rows faster. Avoid unnecessarily wide scans in UPDATE, DELETE, and locking reads.

For InnoDB, index scan ranges can affect record/gap/next-key locks. For SQL Server SERIALIZABLE, the access path affects key-range locks. For PostgreSQL SSI, the scan path can affect predicate tracking granularity.

Do not add indexes indiscriminately. New indexes also require maintenance during writes and can create additional contention points.

### 18.4. Avoid Unnecessary Lock Conversions

If a transaction is certain to update a row, consider using a locking read with an appropriate mode from the start instead of having multiple transactions hold S and then try to upgrade to X.

However, acquiring stronger locks upfront reduces concurrency. Use this only when the business workflow genuinely needs to read and then update that row in the same transaction.

### 18.5. Process Batches in a Stable Order

A batch UPDATE/DELETE can affect many rows. If two batches run concurrently while touching rows in different orders, they can deadlock.

Choose a stable processing order and split into batches if the business logic allows. Inspect the execution plan to understand actual access order; order in source code does not always guarantee the lock acquisition order of a set-based statement.

### 18.6. Use `NOWAIT` or `SKIP LOCKED` Appropriately

Some database engines support `NOWAIT` to make a statement fail immediately if a lock cannot be acquired, or `SKIP LOCKED` to skip currently locked rows.

These options can avoid certain wait relationships, but they change semantics:

- `NOWAIT` turns a lock wait into an immediate error.
- `SKIP LOCKED` may return an incomplete set of rows.
- `SKIP LOCKED` is better suited for queue work distribution than queries requiring complete results.
- Neither replaces constraints or consistency controls.

They can reduce blocking in specific processing flows, but they are not a fix for all deadlocks.

## 19. Retrying After a Deadlock

### 19.1. Retry the Entire Unit of Work

When a transaction is rolled back due to a deadlock, prior decisions may have been based on data that is no longer valid. Typically you should start a new transaction and re-run the entire unit of work.

Do not re-send only the last SQL statement if earlier read/compute steps were inside the same transaction and depended on stale state.

### 19.2. Bound Retry Attempts

A retry policy should include:

- A maximum number of attempts.
- Increasing backoff.
- Jitter so requests do not retry simultaneously.
- Accurate error classification.
- Logging of retry counts and wait durations.
- Clear error handling when attempts are exhausted.

Unbounded retries can create a retry storm and worsen contention.

### 19.3. Protect External Side Effects

If a transaction sends an email, invokes a payment, or emits an event before commit, retrying can execute those side effects multiple times.

Use idempotency keys, a transactional outbox, or appropriate compensation workflows. A database rollback cannot undo an HTTP request that an external service has already processed successfully.

### 19.4. Distinguish Deadlock Errors from Timeouts

Not all wait errors should be retried the same way:

| Error | Meaning | Handling Direction |
|---|---|---|
| Deadlock | Wait cycle exists; database engine aborts one transaction | Retry the entire transaction if safe |
| Lock timeout | Wait exceeded limit; there may be no cycle | Find blocker, decide whether to retry or return error |
| Statement timeout | Statement ran longer than allowed | Investigate plan/load; do not assume deadlock |
| Serialization failure | Execution schedule violates isolation level | Retry transaction per policy |
| Constraint violation | Data violates constraint | Handle business error, do not blindly retry |

Error codes and transaction states vary by database engine and driver. Map them explicitly in the data access layer.

## 20. Common Misconceptions

**"Multiple waiting transactions mean there is a deadlock."**

False. They may all be waiting on a single running blocker that will soon COMMIT. You must check for a cycle in the wait-for graph.

**"Only two transactions waiting on each other can be a deadlock."**

False. A cycle can consist of three or more transactions.

**"If A waits for B, then B must be waiting for A."**

False. A single edge only shows that A is blocked by B. You must follow subsequent edges to see if there is a path back to A.

**"An arrow T1 → T2 means T1 blocks T2."**

False under the common wait-for graph convention used in this article. T1 → T2 means T1 is waiting for T2; T2 is T1's blocker.

**"A deadlock graph and a serialization graph are the same thing."**

False. One graph represents resource waiting; the other represents conflict order in an execution schedule. Cycles have different meanings.

**"Increasing lock timeout will solve deadlocks."**

False. A timeout limits wait time. It may cause a transaction to give up after a while, but it does not fix the lock acquisition order causing the cycle.

**"The database engine always aborts the transaction that has been waiting the longest."**

False. Victim selection policy depends on the product and rollback cost/priority. Read the deadlock report to know which transaction was actually chosen.

**"Only the failed SQL statement is rolled back."**

You cannot assume this. Many database engines roll back the entire transaction chosen as the victim. The application must check the transaction state and start a new transaction when retrying.

**"Deadlocks are only caused by `SELECT FOR UPDATE`."**

False. INSERT, UPDATE, DELETE, UNIQUE/FK checks, cascades, triggers, index ranges, and application locks can all participate in cycles.

## 21. Workflow for Constructing and Analyzing a Wait-For Graph

When a deadlock occurs, follow these steps:

1. Collect the deadlock report or lock-wait snapshot from the database engine.
2. Identify participating transactions/sessions and the transaction chosen as the victim.
3. For each transaction, list the resources held and the resources requested.
4. Draw edges from waiter to blocker in the correct direction.
5. Follow edges until returning to the starting node or reaching a node that is no longer waiting.
6. Identify the cycle and the resource that closes the cycle.
7. Read earlier statements in the transaction, including triggers, cascades, and stored procedures.
8. Check indexes, execution plans, isolation levels, and lock modes.
9. Choose a change to break circular wait or reduce lock hold duration.
10. Re-run the concurrent workload and confirm the cycle no longer appears or its frequency decreases.

Example tracking table:

| Transaction | Holding | Waiting For | Edge |
|---|---|---|---|
| T1 | Row A | Row B held by T2 | T1 → T2 |
| T2 | Row B | Row C held by T3 | T2 → T3 |
| T3 | Row C | Row A held by T1 | T3 → T1 |

The cycle T1 → T2 → T3 → T1 confirms a deadlock in the wait-for graph.

## 22. Graph-Reading Exercises

### Exercise 1: Chain or Cycle?

Given the graph:

~~~text
T1 ──> T2 ──> T3
~~~

T3 is not waiting for any other transaction.

This is a wait chain. If T3 completes and releases its locks, T2 and then T1 can proceed. There is no cycle.

### Exercise 2: Two Transactions

~~~text
T1 ──> T2
^       |
|       v
└───────┘
~~~

There is a cycle T1 → T2 → T1. This is a deadlock according to the wait-for graph.

### Exercise 3: Multiple Transactions

~~~text
T1 ──> T2 ──> T3 ──> T4
        ^             |
        |             v
        └─────────────┘
~~~

The cycle is T2 → T3 → T4 → T2. T1 is waiting for T2 and will be affected by resolving the cycle, but T1 is not inside the cycle.

### Exercise 4: One Blocker with Multiple Waiters

~~~text
T2 ──┐
T3 ──┼──> T1
T4 ──┘
~~~

If T1 is not waiting on anyone, this is multiple transactions blocked by one blocker. There is no deadlock yet.

### Exercise 5: Distinguishing the Two Graph Types

An execution schedule has a cycle in its precedence graph, but all reads use MVCC snapshots and do not wait on locks. That means the schedule has a conflict serializability issue, but you cannot conclude there is a deadlock.

Conversely, when the wait-for graph has a cycle, transactions are circularly waiting on resources; that is a deadlock even without analyzing the serialization graph.

## 23. Guiding Questions When Reading a Deadlock Graph

When looking at a wait-for graph, ask yourself:

- Which node is the waiter and which node is the blocker?
- Do the arrows follow the waiter → blocker convention or a tool-specific direction?
- Which resource and lock mode did each edge originate from?
- Are there multiple blockers for a single request?
- Are wait queues or lock conversions creating extra dependencies?
- Which transactions make up the shortest cycle?
- Which transactions outside the cycle are waiting on transactions inside the cycle?
- Are triggers, cascades, foreign keys, or unique indexes involved?
- Did the execution plan widen the lock scope beyond expectations?
- Which victim did the database engine choose and at what rollback scope?
- Can global lock ordering be enforced or lock hold duration be reduced?
- Is it safe for the application to retry the entire transaction?

A wait-for graph turns a "hung SQL statement" situation into an analyzable dependency model. Each edge explains who is waiting on whom; a cycle identifies the group of transactions that cannot make progress on their own; and the deadlock report reveals the resources and lock modes creating those edges. By combining the graph with statement order, execution plans, and data constraints, you can pinpoint the root cause and fix how transactions acquire, hold, and release locks.
