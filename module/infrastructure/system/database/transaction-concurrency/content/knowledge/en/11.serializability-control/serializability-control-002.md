# Read, Validation, and Write Phases in Optimistic Concurrency Control

**Optimistic Concurrency Control (OCC)** is a transaction coordination approach based on the assumption that conflicts between transactions occur infrequently. Instead of locking data from the start and forcing other transactions to wait, OCC allows a transaction to read and compute on existing data, record changes in a private workspace, and then check for conflicts before publishing the results.

An OCC transaction typically goes through three phases: **read phase, validation phase, and write phase**. The read phase gathers data along with the read/write sets; the validation phase decides whether the transaction can commit while preserving serializability; and the write phase applies the accepted changes to the shared database.

## 1. Why Is It Called Optimistic Concurrency Control?

In pessimistic concurrency control, the DBMS typically assumes that conflicts may occur and acquires locks before accessing or modifying data. If another transaction needs an incompatible lock, it must wait or be aborted according to the DBMS policy.

OCC takes a different approach. A transaction is allowed to perform most of its work without holding long-lived write locks on the data it reads. The DBMS records what data the transaction has read and intends to write. Before committing, the system checks whether concurrently running transactions have rendered the current transaction's results invalid or impossible to arrange into a valid serial order.

If validation succeeds, the changes are published. If validation fails, the transaction is aborted and typically must be re-executed from the beginning with the latest data.

```text
Transaction starts
       |
       v
  READ PHASE
  Read data, compute, store private changes
       |
       v
  VALIDATION PHASE
  Check conflicts and serializability
       |
       +---- Invalid ----> ABORT / RETRY
       |
       v
  WRITE PHASE
  Publish validated changes
       |
       v
     COMMIT
```

The term "optimistic" describes the assumption about conflict frequency, not a guarantee that transactions will always succeed. OCC is suitable when most transactions can complete without contending for the same data; when conflicts are frequent, the cost of aborting and retrying can be high.

## 2. Data Sets to Track

To perform validation, the DBMS or application layer needs to know what the transaction has read and what it intends to modify. The two fundamental sets are:

- **Read set (RS):** the set of objects that the transaction read and whose values influenced its decisions or output.
- **Write set (WS):** the set of objects that the transaction intends to insert, update, or delete.

For example, transaction T1 reads the stock quantities of two products and then updates the quantity of product A:

```text
RS(T1) = {Product A.stock, Product B.stock}
WS(T1) = {Product A.stock}
```

In a real implementation, read/write sets may be represented using record locks, page locks, version identifiers, index ranges, predicates, or other metadata. The tracking scope must be sufficient to detect changes that could affect query results. Recording only the returned rows while ignoring the query condition can miss phantoms caused by a newly inserted row matching the range.

A transaction also typically has a **private workspace** to store new values. During the read phase, a write operation updates only this private area; other transactions cannot yet see uncommitted values. When re-reading data that it has already modified itself, the transaction must receive the value from its own workspace according to the read-your-own-writes rule.

## 3. Read Phase

During the read phase, the transaction fetches the necessary data, performs computations, and prepares changes in its private workspace. The system records the read set and write set for use in the validation phase.

A conceptual sequence:

1. Start the transaction and record the start timestamp or version.
2. When the application reads an object, the system retrieves its value from the observable data state and adds the object to `RS`.
3. When the application requests an update or delete, the system writes the intended value to the private workspace and adds the object to `WS`.
4. If the transaction re-reads an object it has modified, the system returns the value from its private workspace.
5. When business processing finishes, the transaction proceeds to validation.

Consider an example transaction transferring 100 units from account A to account B:

```sql
-- Pseudocode: changes remain inside T1's workspace
BEGIN TRANSACTION;

balance_a = READ(account_A.balance);
balance_b = READ(account_B.balance);

IF balance_a >= 100 THEN
    WRITE(account_A.balance, balance_a - 100);
    WRITE(account_B.balance, balance_b + 100);
ELSE
    ABORT;
END IF;

-- These two values are not yet published to the shared database.
VALIDATE_AND_COMMIT();
```

After reading and computing, T1's state can be described as follows:

```text
RS(T1) = {account_A.balance, account_B.balance}
WS(T1) = {account_A.balance, account_B.balance}

Workspace(T1):
  account_A.balance = balance_a - 100
  account_B.balance = balance_b + 100
```

Keeping changes in the workspace prevents other transactions from observing half of the transfer result. Both balances are published only after validation succeeds and the write phase completes via an atomic commit mechanism.

### 3.1. The Read Set Must Reflect Decision-Influencing Data

Suppose an order-placement transaction only reads `stock` of product A and decides the purchase quantity based on that value. If another transaction updates `stock` before T1 commits, T1 may be making a decision based on stale data. Therefore, `Product A.stock` must be in the read set.

Not every internal read necessarily needs to be stored in a separate set until the end of the transaction. An implementation may optimize using version timestamps, predicate tracking, or other mechanisms. Logically, however, the system must protect all data on which the transaction's outcome depends.

### 3.2. Private Writes Do Not Mean No Conflicts

Two transactions can both read the same value and then prepare different changes in their workspaces. Not writing to the database immediately only defers the point at which conflicts are resolved. During validation, the system must still detect if one transaction has modified data that the other relied on.

## 4. Validation Phase

Validation is the step that decides whether a transaction is allowed to publish its changes or must abort. The system inspects concurrent transactions and checks whether their changes have made the data read by the current transaction stale or created an execution schedule that cannot be serialized.

The goal is to ensure that committed outcomes are equivalent to a valid serial execution order (serializable schedule), according to the OCC protocol in use. Simply checking whether two transactions write the same row is often insufficient: one transaction might read row A and write row B, while another reads B and writes A. Their write sets are disjoint, yet read-write dependencies can form a cycle.

### 4.1. Checking the Read Set Against Committed Changes

A common validation approach is to compare the current transaction's read set against the write sets of transactions that committed during the interval in which the current transaction was reading.

If another transaction wrote an object belonging to T1's read set after T1 read it or while T1 was executing its read phase, T1 may have computed using a stale value. In that case, the system must abort T1 or prove a valid serial order using a more detailed validation rule.

Example:

```text
Initially: Product A.stock = 10

T1: READ stock = 10
    computes that 6 items can be sold

T2: READ stock = 10
    WRITE stock = 3
    VALIDATE -> PASS
    COMMIT

T1: WRITE stock = 4 (in workspace)
    VALIDATE -> detects T2 has written Product A.stock
    ABORT T1
```

T1 is not allowed to overwrite T2's result based on the old stock count. When T1 retries, it reads `stock = 3` and can reject the request to sell 6 items.

### 4.2. Read-Write and Write-Write Conflicts

When evaluating concurrent transactions, distinguish the following relationships:

| Relationship | Meaning | Potential Issue |
|---|---|---|
| Read-Write (RW) | T1 reads an object that T2 writes | T1 may have used a stale value for computation |
| Write-Read (WR) | T1 writes an object that T2 reads | T2 may need to see T1's change in the chosen serial order |
| Write-Write (WW) | Both transactions write the same object | May overwrite, lose updates, or lack a valid commit order if uncoordinated |

The naming of dependency direction can be expressed according to transaction order in the serialization graph; what matters is that the system considers both read sets and write sets as well as phase ordering. A validator can use conservative rules to abort upon overlap, or use timestamps/versions and ordering information to prove a valid serial order.

### 4.3. Validating Against Committed vs. Active Transactions

OCC protocols differ in how they compare the current transaction with other transactions. Some implementations check transactions that committed since T1 started; some also check active transactions and may force a transaction to wait, abort, or yield validation priority.

Two approaches are commonly referenced:

- **Backward validation:** the committing transaction checks transactions that completed while it was performing its read phase. A central question is whether the write set of any committed transaction intersects with the read set of the current transaction.
- **Forward validation:** the validating transaction checks active transactions that could conflict with it. Depending on policy, the system may delay, abort the current transaction, or abort an active transaction to maintain a valid order.

These are two common ways of organizing validation, not a single mandatory matrix for every DBMS. A concrete algorithm must account for start time, end of read phase, validation time, write time, and how serial order is assigned.

### 4.4. Why Does the Validation Phase Itself Need Coordination?

If two concurrent transactions validate against the same old state without coordination, both could simultaneously conclude they are valid and publish conflicting changes. Therefore, the validation phase and transition into the write phase must be coordinated by an atomic or properly ordered mechanism.

The system may use short-lived locks around the validation/write critical section, assign sequential timestamps, use compare-and-swap on versions, or use a commit coordinator. OCC reduces lock duration during business processing, but that does not mean the protocol never uses locks or synchronization.

## 5. Write Phase

When validation succeeds, the system applies the changes held in the workspace to the shared data state. Changes must be published as an atomic transaction: other transactions must not observe partial results while the remainder has not yet been written.

A conceptual sequence:

1. Confirm the transaction passed validation and holds commit permission in the chosen order.
2. Apply the values in the write set to the database or create new versions.
3. Record the commit record/timestamp required for recovery and determining transaction order.
4. Publish the commit state so other transactions can observe the changes according to isolation rules.
5. Release metadata, workspace, and coordination resources that are no longer needed.

In the transfer example, the write phase must publish both changes:

```text
account_A.balance: 500 -> 400
account_B.balance: 200 -> 300
```

If the system only published the decreased balance of A without increasing B, other transactions could observe an invalid state. The commit and recovery mechanisms must guarantee that both changes succeed together or neither takes effect after rollback/recovery.

If validation fails, the write phase must not publish the transaction's write set. The system discards the workspace, releases resources, and returns a conflict error or requests a retry.

## 6. Complete Example Across All Three Phases

Suppose inventory has `stock = 10`. T1 wants to sell 6 items, and T2 wants to sell 7 items. Both transactions must ensure they do not sell beyond available stock.

### Step 1: Both Transactions Read

```text
T1 READ PHASE:
  read stock = 10
  RS(T1) = {stock}
  WS(T1) = {stock}
  workspace: stock = 4

T2 READ PHASE:
  read stock = 10
  RS(T2) = {stock}
  WS(T2) = {stock}
  workspace: stock = 3
```

Neither transaction has published changes yet, so the shared state remains 10. Both compute from the same initial value.

### Step 2: T1 Validates and Writes

T1 reaches the validation phase first. If no other transaction committed a change to `stock` since T1 read it, T1 passes validation. The system writes `stock = 4` and commits T1.

### Step 3: T2 Validates

T2 validates after T1 has committed. T2 sees that `WS(T1)` intersects `RS(T2)` on object `stock`. The data T2 used for computation is stale, so T2 is not allowed to write `stock = 3`.

```text
T1: READ(10) -> VALIDATE PASS -> WRITE(4) -> COMMIT
T2: READ(10) -> VALIDATE FAIL -> ABORT
                                      |
                                      v
                                  RETRY T2
                                      |
                                      v
                            READ(4), request for 7 is invalid
```

Upon retry, T2 reads a stock of 4 and rejects the request to sell 7 items. OCC prevented both transactions from using the value 10 to overwrite each other.

## 7. Validating to Protect Serializability

A key goal of OCC is ensuring that the execution schedule is equivalent to a serial order. Checking only whether two transactions share the same write set misses certain read-write dependencies.

For example, an on-call scheduling system has two doctors, An and Binh. The business rule requires at least one doctor to always be on call:

| Doctor | Initial Status |
|---|---|
| An | On call |
| Binh | On call |

T1 reads both statuses, then turns off An's shift. T2 also reads both statuses, then turns off Binh's shift.

```text
T1: READ {An, Binh} -> WRITE {An = off}
T2: READ {An, Binh} -> WRITE {Binh = off}
```

The two write sets do not overlap, yet:

- `WS(T1)` intersects `RS(T2)` at An.
- `WS(T2)` intersects `RS(T1)` at Binh.

If both commit without checking these dependencies, the result leaves no doctor on call. An OCC validator capable of protecting serializability must recognize that both transactions cannot arbitrarily be accepted in a valid serial order. The system must abort at least one transaction or apply an equivalent constraint protection mechanism.

This example shows that the read set is just as important as the write set. Two transactions may write completely different objects while still depending on data modified by the other.

## 8. Range Data and Phantoms in OCC

Tracking individual rows that were read may not be enough when a transaction relies on a query predicate. Suppose T1 reads:

```sql
SELECT *
FROM reservation
WHERE room_id = 10
  AND start_time < :end_time
  AND end_time > :start_time;
```

T1 concludes room 10 is available in the requested interval. Meanwhile, T2 inserts a new reservation matching the condition. If T1's read set contains only the rows found, it could be empty and fail to detect the newly inserted row.

To validate properly, the system must record the predicate or data range checked by the query, or use an equivalent mechanism such as range validation, index-range versions, or predicate locks. At validation time, the system must check whether any transaction inserted or modified data affecting that predicate.

The granularity of read-set tracking is an important design decision:

- Row-level tracking reduces false aborts but incurs metadata and tracking overhead.
- Page-, table-, or index-range-level tracking reduces metadata but may force non-conflicting transactions to abort.
- Predicate tracking protects conditional queries, but requires mechanisms to determine scopes and relevant modifications.

## 9. How Does OCC Handle Aborts and Retries?

When validation fails, the system cannot simply overwrite the latest value into the old workspace. The transaction's calculations and business decisions may already have been based on stale data. Thus, the safe approach is typically to abort the entire transaction and re-execute it from the beginning.

A retry needs to:

1. Discard the workspace and uncommitted computation results from the failed attempt.
2. Start a new transaction with a fresh snapshot or version.
3. Re-read data and build a new read set / write set.
4. Recompute business decisions.
5. Re-validate before writing.

Not every error should be retried automatically. If failure is due to a business rule violation, invalid input, or a condition that no longer holds, the application should return an appropriate outcome rather than looping indefinitely. For transient conflicts, bounded retries with backoff can reduce repeated collisions among transactions at the exact same moment.

Applications must also pay attention to side effects outside the database. Sending emails, charging via an external service, or emitting events before the transaction commits can cause retries to execute side effects multiple times. Defer side effects until after commit, or use a transactional outbox / idempotency key to coordinate safely.

## 10. Advantages, Costs, and Suitable Scenarios

| Aspect | Benefit of OCC | Cost or Limitation |
|---|---|---|
| Data reads | Can read without holding long-lived write locks | Still needs version and read-set tracking |
| Low-conflict transactions | Minimal lock waiting during main processing | Pays validation cost before commit |
| High-conflict transactions | Can detect and abort rather than holding locks for long | Abort/retry rate rises, repeating wasted work |
| Long transactions | Can compute inside a workspace | Long conflict window raises probability of validation failure |
| Data writes | Published only after acceptance | Validation/write phase can become a bottleneck |
| Conditional queries | Can validate via predicate/range | Range tracking is complex and resource-intensive |

OCC is typically well suited for read-heavy workloads with few updates, low contention, and relatively short transactions. Examples include low-contention profile updates or services with many independent reads.

If many transactions continuously update the same inventory row, hot balance, or shared counter, OCC may abort a large fraction of transactions. In such cases, pessimistic locking, serialized queues, data partitioning, or a specialized coordination mechanism may be more effective.

There is no single universal threshold for choosing OCC. Measure conflict rates, retry rates, validation duration, commit duration, read/write set sizes, and latency under realistic load.

## 11. How Does OCC Differ from MVCC and Pessimistic Locking?

OCC, MVCC, and pessimistic locking address related aspects of concurrency, but they are not interchangeable names.

| Mechanism | Primary Role | How Conflicts Are Handled |
|---|---|---|
| Pessimistic locking | Prevents conflicts by acquiring locks on access | Conflicting transactions usually wait or are aborted |
| MVCC | Maintains multiple versions so transactions read a consistent state | Reads can use older versions; writes still need conflict handling |
| OCC | Allows processing first, then validates before commit | Invalid transactions are aborted/retried |

A system may combine MVCC with optimistic validation: the read phase reads versions from a snapshot, while the validation phase checks versions or read/write sets before publishing. Another system may use short-lived locks during the validation/write phase. Therefore, seeing MVCC is not enough to conclude a DBMS uses pure OCC; inspect the concrete commit protocol.

## 12. Common Mistakes

**A transaction that has not written to the database cannot conflict.** Incorrect. Two transactions can read the same old data and prepare conflicting changes in their workspaces. The validation phase exists to detect this.

**Comparing write sets alone is enough.** Incorrect when serializability must be guaranteed. Transactions can write disjoint rows while reading data modified by the other, forming a dependency cycle or write skew.

**Validation success means the write phase cannot fail.** Validation only proves the transaction is valid under the protocol and checked state. The system must still handle write failures, storage errors, dropped connections, and transaction recovery.

**OCC never uses locks.** Incorrect. The system still needs to coordinate validation, write publication, metadata, or shared resources. The difference is avoiding holding locks across the entire read/computation phase in many scenarios.

**An abort can resume from the last statement.** Usually unsafe. If input data changed, earlier decisions may no longer be valid. The transaction generally must restart from the beginning with a fresh read set.

**OCC is always faster than pessimistic locking.** Incorrect. Under high contention, validation and retry costs can exceed lock wait costs. Effectiveness depends on workload, transaction size, and implementation.

## 13. How to Observe and Evaluate an OCC Implementation

When analyzing a system using OCC, answer the following questions:

1. Does the read phase read from a snapshot, current versions, or another source?
2. Does the read set track individual rows, columns, index ranges, or predicates?
3. In what kind of workspace is the write set held, and when is it published?
4. Does the validation phase compare against committed transactions, active transactions, or both?
5. What rule does the validation algorithm use to guarantee a serial order?
6. How are the validation and write phases coordinated so two transactions cannot both pass against a stale state?
7. When validation fails, which transaction does the system abort and how does the application retry?
8. Are there metrics for validation failures, retry counts, conflict rates, and commit latency?
9. Are predicate-based queries protected against phantoms?
10. How are external side effects deferred or made idempotent?

Useful logs can capture transaction ID, start time, validation entry time, read/write sets or their fingerprints, conflicted versions, abort reasons, and retry counts. Avoid logging sensitive data directly; identifiers and fingerprints are usually enough to diagnose conflict relationships.

## 14. End-to-End Processing Flow

```text
BEGIN
  |
  v
READ PHASE
  - read required data
  - record RS
  - compute in private workspace
  - record WS
  |
  v
VALIDATION PHASE
  - identify concurrent transactions
  - check read/write dependencies
  - ensure valid serial order
  |
  +---- FAIL ----> ABORT -> discard workspace -> RETRY or return error
  |
  v PASS
WRITE PHASE
  - atomically publish write set
  - record commit order/version
  |
  v
COMMIT
```

The three phases form a unified protocol. The read phase gathers evidence of the data the transaction depends on; the validation phase uses that evidence to decide whether committing is safe; the write phase publishes only accepted changes. Understanding each phase's role makes it clear why a transaction aborts, why OCC excels under low-conflict workloads, and why systems must still carefully handle read-write dependencies, phantoms, retries, and atomic writes.
