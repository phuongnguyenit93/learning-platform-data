# Detecting Conflicts Instead of Blocking Every Access Up Front

When multiple transactions access data concurrently, the database management system (DBMS) must ensure that the final result is equivalent to a valid serial execution order. A common approach is to lock resources before allowing potentially conflicting operations. A transaction must wait if another transaction is holding an incompatible lock.

However, not every pair of transactions actually conflicts. If most transactions only read or update disjoint data, blocking every access up front can reduce concurrency even though many operations could safely run in parallel. Another approach is to allow transactions to execute on the data they have read, and then **check for conflicts before accepting the results**. If the results cannot be arranged into a valid serial schedule, the DBMS aborts one transaction and requires it to be retried.

This idea is commonly known as **Optimistic Concurrency Control (OCC)** or validation-based concurrency control. It is suitable when conflicts are rare, but can be costly if many transactions modify a hot data region concurrently.

## 1. From Pre-Blocking to Detection at Validation

The two approaches differ in when they handle the risk of conflict:

- **Pessimistic concurrency control:** assumes conflicts are likely to occur. A transaction acquires locks before reading or writing protected resources; if an incompatible lock is already held, the transaction must wait.
- **Optimistic concurrency control:** assumes most transactions can complete without conflicts. A transaction reads and computes first, then validates dependencies before publishing its changes.

For example, two users open the same customer profile. User A changes the phone number, while user B changes the address. If the system locks the entire profile as soon as each user opens the screen and holds the lock for the entire time the user is thinking, the other user might have to wait a very long time. With the optimistic approach, both can edit based on the version they read. Upon saving, the system checks whether that version is still current or has already been modified. If the data does not conflict, the changes can be accepted; if there is a conflict, the system asks the user to reload or resolve the changes.

OCC does not mean ignoring consistency. A transaction is accepted only after the DBMS or application proves that its outcome still obeys the chosen concurrency rules.

## 2. What Is a Conflict?

Two operations potentially conflict when they access the same data item and at least one of them writes to that data item. For a data item `X`, the basic conflict patterns are:

| First Operation | Second Operation | Data Conflict? | Explanation |
|---|---|---|---|
| Read `X` | Read `X` | No | Both merely observe the same value. |
| Read `X` | Write `X` | Yes | The value read may become stale after the other transaction writes. |
| Write `X` | Read `X` | Yes | The read result depends on whether it happens before or after the write. |
| Write `X` | Write `X` | Yes | Two changes may overwrite each other or depend on execution order. |

A transaction is typically characterized by two resource sets:

- **Read set:** the rows, index keys, value ranges, or data items that the transaction read and relied on for its computation.
- **Write set:** the resources that the transaction intends to modify.

If the write set of one transaction intersects with the read set or write set of another transaction, there may be dependencies that require validation. Simply comparing the updated rows is not enough in transactions that have conditions or constraints spanning multiple rows.

### Conflicts and Serializability

The goal of serializability control is to ensure that concurrent results are equivalent to running the transactions one by one in some order. To analyze this, a dependency graph can be constructed:

- Each transaction is a vertex.
- An edge from transaction A to B represents that A's operation must precede B's conflicting operation in the equivalent order.
- If the dependency graph contains a cycle, the execution schedule is not conflict-serializable with respect to the represented dependencies.

OCC uses read/write information and validation rules to detect when a transaction can no longer be placed into a valid serial order. The specific algorithm may vary across DBMSs; not every system stores these two read/write sets in the same way.

## 3. The Three Phases of Optimistic Control

The classic OCC model divides a transaction into three phases: read, validation, and write.

```text
             Start transaction
                     |
                     v
          +---------------------+
          | 1. Read phase       |
          | Read and compute    |
          | temporary changes   |
          +---------------------+
                     |
                     v
          +---------------------+
          | 2. Validation phase |
          | Check dependencies/ |
          | conflicts           |
          +---------------------+
               /         \
          Valid         Conflict
             |              |
             v              v
    +----------------+  +----------------+
    | 3. Write and   |  | Abort          |
    | commit phase   |  | transaction    |
    +----------------+  | and retry      |
                        +----------------+
```

### 3.1. Read Phase

The transaction reads the required data and performs computations. In the OCC model, changes are kept in a private workspace or recorded as unpublished changes. Other transactions can continue their work without waiting for exclusive locks on every data item read by the current transaction.

For example, transaction A reads the inventory stock quantity and calculates the amount to deduct. While A is computing, transaction B can also read the same data. Neither transaction is allowed to assume that its changes have been committed.

Depending on the DBMS, the read phase may rely on snapshots, data versioning, or private storage mechanisms. OCC is a concurrency control model; it does not mandate that all DBMSs use the same versioning technique.

### 3.2. Validation Phase

Before committing, the transaction checks whether the data it read is still consistent with changes committed by other transactions. It also needs to check whether its intended writes create dependencies that cannot be arranged into a valid serial order.

If validation succeeds, the transaction can be placed at an appropriate position in the equivalent serial order and proceed to write. If validation fails, the transaction is aborted because its computation was based on a state that is no longer valid or introduces unsafe dependencies.

An important point is that validation must examine the full scope of data on which the transaction depends. For a single-row read, checking a row version may be sufficient to detect concurrent updates on that row. For a query such as "count the number of open orders this month", the transaction depends on an entire set of rows matching a predicate. Checking only existing rows without considering newly inserted rows can miss phantom-style conflicts.

### 3.3. Write Phase

After validation succeeds, the DBMS publishes the changes and completes the commit. Writing must be performed in a way that ensures other transactions do not observe a partially committed state. The DBMS may still use short-term locks, latches, or internal synchronization mechanisms to protect physical operations and the commit point.

Therefore, "not blocking every access up front" does not mean the system never uses locks. The idea is to defer conflict resolution decisions to the appropriate phase and avoid holding long-lived blocking locks for operations that can execute concurrently.

## 4. Example: Two Users Updating the Same Product

Suppose a `Product` table stores stock quantities and a version number:

| product_id | stock | version |
|---:|---:|---:|
| 10 | 5 | 7 |

Two transactions A and B both read `stock = 5`, `version = 7`. A wants to deduct one item; B also wants to deduct one item. If both simply write the new value `4` without checking the version, the later transaction can overwrite the result of the earlier one. One sale is lost from the inventory count.

One way to implement row-level optimistic control is using a version column:

```sql
-- Both transactions read version = 7.
-- Transaction A attempts to update:
UPDATE Product
SET stock = stock - 1,
    version = version + 1
WHERE product_id = 10
  AND version = 7
  AND stock > 0;
```

If A updates first, the row becomes `stock = 4`, `version = 8`; the affected row count is 1. When B runs the same condition with `version = 7`, the condition is no longer true, so the affected row count is 0. B detects that the version has changed and cannot proceed with its stale computed result.

The application can re-read the data and retry the entire business operation if stock is still available, or inform the user that the state has changed. If the quantity has reached 0, the sale operation must be rejected. Version conflicts should be distinguished from out-of-stock conditions by re-reading the state or returning an appropriate business result.

This statement pattern is a common conditional update technique in SQL. Exact parameter syntax depends on the data access library. The application must check the affected row count within the same transaction and treat a result of 0 as a signal that the change cannot be applied against the version that was read.

### Why Must the Update Be Atomic?

The version condition and the update operation must be evaluated by the DBMS as an atomic operation. If the application splits this into two steps—"read version", then "write without the version condition"—another transaction can still modify the data between the two steps. That exact window is what creates a lost update.

A variant can use the old value in the `WHERE` clause and the new value in `SET`:

```sql
UPDATE Customer
SET phone = :newPhone,
    version = version + 1
WHERE customer_id = :customerId
  AND version = :expectedVersion;
```

If the affected row count equals 1, the update against the read version succeeded. If it equals 0, the record is no longer at the expected version or does not exist; the application needs to distinguish these two cases according to business requirements.

## 5. Is Version Checking Full Serializability Control?

Not always. Row-level version comparison is very useful for detecting two actors modifying the same row concurrently, but it does not automatically protect every business rule involving multiple rows or query predicates.

Consider the rule: "There must always be at least one doctor on call." The `DoctorDuty` table initially has two rows:

| doctor_id | on_call |
|---:|---|
| 1 | TRUE |
| 2 | TRUE |

Two transactions can occur concurrently:

1. Transaction A reads both rows and sees two doctors on call; A updates doctor 1 to `FALSE`.
2. Transaction B also reads both rows and sees two doctors on call; B updates doctor 2 to `FALSE`.
3. A and B update different rows, so per-row version checks for each row can both succeed.
4. Both commit, leaving no doctors on call.

This is a form of **write skew**. Two transactions do not write the same row, yet each transaction reads data that the other transaction modifies. Comparing versions only on the written row fails to fully detect this dependency.

To protect multi-row rules, the system needs a mechanism that understands read scopes and dependency relationships, such as:

- Using the `SERIALIZABLE` isolation level if the DBMS implements an appropriate serializability guarantee mechanism.
- Using read-write or predicate/range dependency detection to validate query conditions as well.
- Designing an aggregate/guard row representing the business resource and conditionally updating it so transactions contend on the same checkpoint.
- Using data constraints or an alternative data model if the rule can be expressed and enforced directly by the DBMS.

Which solution to choose depends on the DBMS, workload, and how the business rule is modeled. A `version` column on individual rows should not be treated as proof that the entire transaction is under serializability control.

## 6. The Role of MVCC and Serializable Snapshot Isolation

Optimistic control is often mentioned alongside **MVCC (Multi-Version Concurrency Control)**, but the two concepts are not synonymous:

- MVCC is a technique for maintaining multiple data versions so transactions can read a version appropriate for their snapshot.
- OCC is a concurrency control approach based on the assumption that conflicts are rare and validating before accepting results.
- A DBMS may combine MVCC with optimistic conflict checking, but using MVCC by itself does not guarantee that all transaction schedules are serializable.

For example, the Snapshot Isolation level allows transactions to read a consistent snapshot and typically prevents two transactions from directly overwriting the same row. However, transactions updating different rows can still produce write skew, as in the on-call doctor example. Therefore, a consistent snapshot does not automatically imply serializability.

One implementation approach is **Serializable Snapshot Isolation (SSI)**. Instead of blocking every read with locks, SSI tracks read-write dependencies that could lead to a non-serializable schedule. If a dangerous dependency structure is detected, the system can abort one transaction to preserve the `SERIALIZABLE` guarantee.

PostgreSQL is an example of a DBMS that uses SSI for the `SERIALIZABLE` isolation level. Predicate locks in this mechanism record the data ranges read in order to detect potential conflicts; they serve dependency tracking and do not act like ordinary blocking locks. When a risk of violating serializability is detected, PostgreSQL may return a serialization failure error so the application can retry the transaction. Other DBMSs may use different algorithms and error reporting.

Therefore, when choosing an isolation level or reading DBMS documentation, clearly identify what the system uses for:

- Which pessimistic locks exist and how long are they held?
- What versioned data reads does Snapshot/MVCC provide?
- How are read-write conflicts and predicate-based queries detected?
- When can a transaction be aborted, and what error does the application receive?

## 7. Comparing the Approaches

| Criterion | Pessimistic Locking | OCC / Optimistic Validation | MVCC with SSI |
|---|---|---|---|
| When conflicts are handled | Before or during resource access | Before accepting changes/commit | Tracks dependencies and detects risks during the transaction |
| On conflict | A transaction typically waits for locks to be released | One transaction may be aborted and must be retried | One transaction may be aborted with a serialization error |
| Concurrent reads | May be blocked by write locks depending on mode and DBMS | Can read without waiting on long-lived write locks | Snapshot enables versioned reads; SSI tracks read-write dependencies |
| Notable overhead | Lock waiting, lock management, deadlocks | Wasted work upon abort/retry | Version storage, dependency tracking, and retries |
| Best suited for | Frequent conflicts or needing exclusive access before editing | Rare conflicts, short transactions, read-heavy workloads | Needing snapshots and serializable guarantees with low read blocking |

This is a conceptual model comparison. Real-world DBMSs often combine multiple mechanisms: locks for writes, MVCC for reads, application-level version checks, and dependency detection at high isolation levels.

## 8. When Should Optimistic Control Be Used?

OCC is generally suitable when:

- Write conflicts on the same resource occur infrequently.
- Most operations are reads or computations over largely non-overlapping data.
- Transactions are short, fast to validate, and inexpensive to retry.
- The system has a reliable way to detect stale versions or conflicting dependencies.
- Business logic can handle save failures caused by modified data.

Suitable examples include infrequently concurrent profile edits, configuration updates, saving drafts, or processing independent records. The version/`ETag` mechanism in APIs is also a form of conditional update check: the client sends the version it read, and the server accepts the write only if the current version still matches.

OCC is generally poorly suited when:

- Many transactions continuously update the same row or the same set of hot resources.
- Transactions are long-running, reading large amounts of data before validation.
- Pre-commit computation cost is high, causing each abort to waste substantial work.
- High retry rates amplify load and make it even harder for other transactions to finish.
- Business logic performs external side effects that cannot be rolled back or safely repeated.

In these cases, pessimistic locking over the necessary scope or a different data design may be more effective. There is no reason to assume OCC is always faster than locking.

## 9. Designing Safe Retries

A transaction aborted due to a conflict can often be retried, but retries must be designed carefully.

### Retrying the Entire Transaction

When validation fails, the transaction must re-read the data and recompute from the fresh state. Merely resending the final `UPDATE` statement with values computed from the stale snapshot can repeat the original bug.

Conceptual flow:

```text
for each attempt within allowed limit:
    start new transaction
    read latest data under isolation level
    check business rules
    compute changes
    conditional write / commit

    if commit succeeds:
        return result

    if retryable conflict error occurs:
        rollback if needed
        wait a short bounded duration
        retry the entire transaction

return conflict error to caller
```

This is pseudocode. The application must accurately identify the retryable error types of the DBMS and driver; it must not blindly retry every SQL error.

### Limiting Retry Attempts

Infinite retries can cause a transaction to fail repeatedly and consume resources. Set a maximum retry limit, log conflict counts, and return a handleable error if it still fails. Under high contention, exponential backoff with random jitter can reduce the chance of multiple transactions retrying at the exact same moment.

### Do Not Repeat External Side Effects

A transaction may send emails, call payment gateways, publish messages, or create files. If these side effects happen before the DB commits and the transaction has to retry, recipients may receive duplicate emails or the payment system may be called repeatedly.

Therefore, the retryable portion should focus on in-transaction database operations. Perform external side effects only after commit, or use patterns such as transactional outbox and idempotency keys to ensure safe repeated processing. A database rollback cannot automatically undo an HTTP request already sent to another system.

## 10. Implementation and Observability in Applications

When applying conflict detection, clarify which layer is responsible for each check:

1. **Database layer:** choose the isolation level and dependency detection mechanisms provided by the DBMS.
2. **Query layer:** use atomic update conditions, constraints, and appropriate indexes to verify state at write time.
3. **Application layer:** store the version read, send the expected version on update, inspect the affected row count, and handle conflicts.
4. **API/UI layer:** return meaningful responses when data has changed, allowing reload or change merging where appropriate.

For resource-updating APIs, HTTP `ETag` combined with `If-Match` can express a version condition. If the resource has changed since the client read it, the server can reject the update with an appropriate status, typically `412 Precondition Failed`. This is a conditional check at the HTTP protocol level; it must be paired with an atomic database update to avoid a race condition between check time and write time.

At a minimum, monitor the following metrics:

- Validation failures or serialization errors by transaction type.
- Retry rate over total transactions and average retry count.
- Rate of transactions that ultimately fail after exhausting retry limits.
- Median and p95/p99 latency, including rework time.
- Rows, keys, partitions, or query predicates that frequently appear in conflicts.
- Additional CPU and I/O usage caused by aborted transactions re-executing.

If a hot business key generates many conflicts, revisit the design: partition data, shorten transaction duration, batch updates, use aggregate rows, or switch to pessimistic locking on the exact contended resource. Merely increasing the retry limit can mask the symptom without addressing the root cause.

## 11. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| OCC means locks are not used anywhere. | The DBMS may still use short-term locks or latches to protect writes, metadata, and the commit point. |
| Two transactions reading the same data always conflict. | Read-read normally creates no data conflict; risk arises when related writes or other dependencies exist. |
| Row version checking is enough for all transactions. | It detects competing updates on the checked row, but can miss write skew and predicate conflicts. |
| Using MVCC guarantees serializability. | Snapshot/MVCC provides consistent versioned reads, but snapshot isolation can still allow write skew. |
| On validation failure, just re-run the last UPDATE statement. | You must re-read and recompute the entire transaction from a new snapshot. |
| More retries are always better. | Excessive retries increase load and can cause starvation; limit retries and monitor conflict rates. |
| Rollback undoes every effect of the transaction. | A database rollback does not undo emails, HTTP requests, or payments already sent externally. |

## 12. Choosing a Mechanism for a Business Rule

Before choosing OCC, answer three questions:

**First, what data does the transaction depend on?** If it modifies only a single row, a version check can detect concurrent updates on that row. If the transaction reads a set of rows matching a condition or checks a total count, validation scope must cover both the predicate and data that may appear later.

**Second, how frequently do conflicts occur?** If rare, validation and retry can be cheaper than holding blocking locks for long periods. If many transactions continually contend for the same resource, controlled blocking or changing the data model may save more work.

**Third, can the transaction be safely retried?** If there are external side effects, heavy computation costs, or non-repeatable business steps, design idempotency, an outbox, or a different transaction boundary before enabling automatic retries.

Conflict detection is a way to defer blocking decisions until enough information about actual operations is available. It improves concurrency when conflicts are rare, while requiring the system to validate dependencies accurately and handle aborted transactions safely. The ultimate goal remains keeping outcomes equivalent to a valid serial transaction order.
