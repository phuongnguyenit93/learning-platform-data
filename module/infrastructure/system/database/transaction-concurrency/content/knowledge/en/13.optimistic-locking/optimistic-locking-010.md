# Choosing Optimistic or Pessimistic Locking Based on Contention Level

When multiple transactions can concurrently modify the same data, an application needs a protection mechanism to prevent overwriting results or leaving data in an invalid state. Two commonly used strategies are **optimistic locking** and **pessimistic locking**.

Optimistic locking assumes conflicts are infrequent. A transaction reads data and processes first, then checks that the data has not been modified when writing. If a version change is detected, the transaction fails and the application decides whether to re-read, recompute, or report a conflict.

Pessimistic locking assumes conflicts are likely and must be coordinated before updating. A transaction acquires a lock on the resource before reading or modifying; other transactions requiring a conflicting lock must wait, fail, or skip depending on policy.

Choosing between strategies should be based on **actual contention levels**, transaction duration, wait costs, retry costs, responsiveness requirements, and business recoverability. Neither strategy is universally superior in every system.

## 1. Two Update Protection Strategies

### Optimistic Locking: Check at Write Time

A common implementation adds a version column (`version`) to the table. On read, the application retrieves both the data and the version. On update, the statement succeeds only if the version in the database still equals the version that was read. If another transaction updated earlier, the condition no longer holds and the statement modifies no rows.

```sql
CREATE TABLE account (
    id BIGINT PRIMARY KEY,
    balance DECIMAL(18, 2) NOT NULL,
    version BIGINT NOT NULL DEFAULT 0
);
```

```sql
-- Application reads data and remembers version = 12
SELECT balance, version
FROM account
WHERE id = 10;

-- When updating, write only if version is still 12
UPDATE account
SET balance = 900.00,
    version = version + 1
WHERE id = 10
  AND version = 12;
```

If the `UPDATE` statement affects exactly one row, the update succeeded. If it affects zero rows, the data changed or the row no longer exists; the application must distinguish between the two if business rules require it. A version mismatch is commonly referred to as an *optimistic lock conflict*.

The critical point is that checking the version and writing the data reside in the **same conditional update statement**. If the application merely reads `version`, compares it in memory, and runs an `UPDATE` without a version condition, another transaction can still update between the check and the write.

Optimistic locking does not mean the database uses no locks at all. When executing the `UPDATE` statement, the database engine still coordinates write access on the row and may cause other transactions to wait. The key difference is that the application does not proactively hold a lock from read time throughout processing; conflicts are detected via the version condition at write time.

### Pessimistic Locking: Acquire Access Before Processing

Pessimistic locking typically uses row locks or equivalent resource locks to prevent other transactions from performing conflicting operations while the current transaction is processing.

```sql
BEGIN;

SELECT balance
FROM account
WHERE id = 10
FOR UPDATE;

-- Compute and update in the same transaction
UPDATE account
SET balance = balance - 100.00
WHERE id = 10;

COMMIT;
```

`SELECT ... FOR UPDATE` is common syntax in PostgreSQL, MySQL InnoDB, and several other database engines, though locking details and affected scope depend on the product. While T1 holds the lock, other transactions wanting to update the same row must wait or fail according to timeout/NOWAIT policies. After T1 commits or rolls back, the lock is released.

Pessimistic locking fits when transactions are likely to collide frequently and letting multiple transactions process in parallel only to fail at the end would be expensive. In return, transactions hold locks during processing and can force other transactions to wait.

## 2. How Does Contention Level Affect Cost?

Imagine an inventory row where many people buy a product. If two buyers only occasionally purchase at the exact same moment, optimistic locking lets most transactions complete without waiting on locks from read time. A small number of transactions detect a changed version and must retry or report out-of-stock.

If the inventory row belongs to a very popular product with hundreds of concurrent update requests, many transactions can read the same version simultaneously. Then, only one transaction can update that version; all remaining transactions fail and must re-read and recompute. Repeated work can create extra load on both the application and database.

Pessimistic locking on a hot row coordinates transactions before they read and update. Transactions process sequentially in the order locks are granted. This avoids repeated computation followed by failure, yet the hot row becomes a queue whose throughput is bounded by lock hold time.

| Workload characteristic | Optimistic locking is often advantageous | Pessimistic locking is often advantageous |
|---|---|---|
| Probability of two transactions editing the same row | Low | High |
| Processing time before write | Short, or cheap to recompute | Long, or very expensive to recompute |
| Cost on conflict | Can retry or report conflict | Waits on lock for predictable duration |
| Request volume on a single hot row | Low or spread across many rows | Heavily concentrated on the same row |
| Feedback needs when data changes | Acceptable to report conflict and reprocess | Needs exclusive update right while deciding |
| Automatic retry capability | High, operation can be safely repeated | Still must handle deadlock/timeout, but less recomputation from stale versions |

These are tendencies, not absolute rules. A pessimistic transaction can still suffer deadlocks or timeouts. An optimistic system can still perform well under high write load if updates are partitioned, use atomic operations, or have low actual per-row contention.

## 3. Example: Optimistic Locking with a Version Column

Suppose an account initially has a balance of 1,000 and `version = 5`. T1 and T2 both read this data.

```text
T1 reads: balance = 1,000, version = 5
T2 reads: balance = 1,000, version = 5

T1 updates WHERE version = 5
  -> succeeds, balance = 900, version = 6

T2 updates WHERE version = 5
  -> zero rows updated
  -> version conflict detected
```

T2 is not permitted to overwrite T1's result with a value computed from the old version. The application can re-read the row, evaluate business rules against the new balance, and decide whether to proceed.

Application-layer handling example:

```text
Read row and version
       |
Compute change in memory
       |
UPDATE ... WHERE id = ? AND version = ?
       |
       +-- affected rows = 1 --> success
       |
       +-- affected rows = 0 --> conflict or row does not exist
                                  |
                                  +-- re-read and re-evaluate
                                  +-- or return conflict error
```

Do not retry unboundedly. If a row is updated continuously, a request can repeatedly lose and waste resources. Limit the number of attempts, apply appropriate backoff, and return a conflict error when unable to finish within the time budget.

### Version Must Change on Every Write Path

An optimistic locking strategy is effective only when every operation capable of altering the data updates the version column. If a SQL query, batch job, or admin tool modifies `balance` without incrementing `version`, another transaction may fail to detect that the data changed.

Multiple fields can be updated together:

```sql
UPDATE product
SET price = 120.00,
    quantity = 8,
    version = version + 1
WHERE id = 25
  AND version = 14;
```

If the update fails, the application must re-read both the data and the version. Never reuse the old version to repeat the same statement, because the condition will continue failing to match.

## 4. Example: Pessimistic Locking with SELECT FOR UPDATE

Pessimistic locking is suitable when the update decision depends on current state and the application wants to block other transactions from altering the row while that decision is being made.

```sql
BEGIN;

SELECT quantity
FROM inventory
WHERE product_id = 25
FOR UPDATE;

-- Application checks quantity after acquiring the lock.
-- Deduct quantity only if stock is sufficient.

UPDATE inventory
SET quantity = quantity - 2
WHERE product_id = 25
  AND quantity >= 2;

COMMIT;
```

If two transactions both try to deduct inventory, the second transaction must wait for the lock or receive an error per configured policy. Once the first commits, the second proceeds and must evaluate the new state according to the database engine's read semantics.

The `quantity >= 2` condition in the `UPDATE` statement remains useful as an extra safeguard. If the update affects zero rows, the application must roll back or handle the insufficient-stock outcome. Never rely solely on the previously read value while omitting protective conditions at the write step.

## 5. Costs to Compare

To choose well, compare the total cost of both strategies, not merely the execution time of one SQL statement.

### Costs of Optimistic Locking

- Reading and tracking the version value in the application.
- Adding the version condition to write statements and inspecting the affected row count.
- Computation may be repeated if a conflict occurs after lengthy processing.
- Retries can generate additional read/write load when many transactions contend.
- The application must handle conflict states and guarantee safe re-execution.

### Costs of Pessimistic Locking

- Transactions may have to wait before starting to process data.
- Locks are held for the transaction's duration, reducing concurrency on hot resources.
- Long lock-holding transactions can increase latency and form queues.
- Locking multiple resources in inconsistent orders can cause deadlocks.
- Requires configuring timeouts, monitoring lock waits, and handling deadlock/timeout errors.

### Evaluating Total Cost

A simple mental model:

```text
Optimistic cost ≈ read/check cost
                  + conflict probability × retry cost

Pessimistic cost ≈ lock acquisition cost
                   + wait time due to other transactions holding locks
                   + deadlock/timeout management cost
```

This is not an exact quantitative formula; it serves as a reminder that the choice depends on both conflict probability and the price paid when conflicts occur. If pre-write processing is very expensive, even moderate conflict probability can make retries costly. If transactions hold locks for a long time, pessimistic locking can build large queues even though retries drop.

## 6. Choosing by Workload Pattern

### Read-Heavy, Distributed Updates

Examples: user profiles, configurations, or product details that are rarely edited yet frequently read. Many requests may read the same row, while two requests rarely update it concurrently.

Optimistic locking is usually a fitting choice. Most updates complete with the current version; on rare conflicts, the application can notify the user or reload data for confirmation.

### Write-Heavy with Low Contention

Examples: transactions updating distinct orders or records belonging to different customers. Total transaction volume may be high, yet the probability of two transactions editing the same row is low.

Optimistic locking usually avoids taking early locks on each record. The key is that every operation must check the version and handle failed updates properly.

### A Hot Row Updated Continuously

Examples: a single record representing an event's global state, a shared quota, or a product with massive purchase volume. Many transactions frequently contend on the exact same row.

Pessimistic locking can fit if each transaction must read the latest state and make a conditional decision. It shifts contention to before computation and reduces wasted work based on stale versions. However, if lock hold time is long, this row becomes a bottleneck. In that case, consider data partitioning, sharded counters, atomic updates, or redesigning the business model.

### Long Computation or User Interaction

Example: a user opens a form, edits it for several minutes, and then saves. Never hold a transaction and pessimistic lock throughout the user's editing session. Version-based optimistic locking fits much better: on save, the system checks whether the data changed since the form loaded. If it did, display the conflict and let the user reload or merge changes.

### Decisions Requiring Immediate Protection

Examples: deducting remaining inventory, booking the last seat, or transitioning a job from `READY` to `PROCESSING`. When decisions must rely on the latest state and two transactions must never both claim the same right, pessimistic locking or an atomic conditional update statement is usually appropriate.

## 7. Not Every Update Needs Either Locking Pattern

For simple operations, a single atomic conditional update statement can protect an invariant directly without the application reading first and writing later.

Example of deducting inventory quantity:

```sql
UPDATE inventory
SET quantity = quantity - 2
WHERE product_id = 25
  AND quantity >= 2;
```

If 1 row is updated, the inventory deduction succeeded. If 0 rows, the product does not exist or stock is insufficient; the application can query further if distinguishing them is needed. The database coordinates the atomic update on the row.

This pattern is often better than reading quantity into the application, computing a new value, and writing back an absolute number. Still, if business logic requires reading multiple rows or coordinating multiple steps, a transaction and appropriate protection mechanism remain necessary.

## 8. Optimistic and Pessimistic Locking Can Be Combined

The two strategies are not mutually exclusive system-wide. An application can select different mechanisms for different data types or operations:

- Use versioning for infrequently edited user profiles.
- Use `SELECT FOR UPDATE` for high-contention inventory rows requiring read-then-update within the same transaction.
- Use atomic conditional updates for simple counters or quotas.
- Use `SERIALIZABLE` and retries for certain workflows with multi-row invariants hard to guard with local locks.

Even within a single transaction, you can use pessimistic locking for a hot row and version checks for other data. Avoid creating inconsistent lock acquisition orders across threads, as that increases deadlock risk.

## 9. Safe Retries and External Side Effects

Optimistic locking often requires retries when versions mismatch. Pessimistic locking may also require retries after deadlocks or timeouts. In both cases, retries must re-execute **the entire business unit** if decisions depended on data read earlier.

Never place irreversible external side effects inside a retry loop. For example, if a transaction sends an email, charges a payment gateway, or calls an external API and then rolls back, a retry could send or execute that action a second time.

A common design is performing only database changes inside the transaction, writing an event to an outbox table in the same transaction, and having a separate worker dispatch the event after commit. The worker must handle idempotency so redelivering an event does not produce duplicate effects.

Example flow:

```text
BEGIN
  check and update data
  write outbox event with unique id
COMMIT
       |
       v
Worker reads outbox
  send notification with idempotency key
  mark event processed
```

If the transaction hits a conflict and rolls back, the outbox event rolls back too. If the transaction commits yet the worker is interrupted, the worker can resend according to its idempotency policy.

## 10. Measure Contention Before Deciding

Do not rely solely on total transactions per second. A system running thousands of transactions per second where each modifies a different row can have low contention. A system with far fewer transactions where all of them update the same row can suffer severe contention.

Observe **per resource or data group**:

- Rate of update failures due to version mismatch.
- Average retry count and retry distribution per operation.
- Median, p95, and p99 lock wait times.
- Number of transactions aborted by deadlocks or lock timeouts.
- Lock hold duration and long-running statements.
- Specific rows or index keys appearing frequently in lock wait reports.
- Successful update rate per attempt and wasted computation due to conflicts.

For optimistic locking, the conflict rate can be calculated as:

\[
\text{Conflict rate} =
\frac{\text{Failed updates due to version mismatch}}
{\text{Total updates with version check}}
\times 100\%
\]

This metric must be read alongside retry cost. A low conflict rate where each retry is very expensive can still cause major impact. Conversely, minor conflicts with fast recomputation may be acceptable.

Measure under workloads representative of peak hours and batch bursts. If switching from optimistic to pessimistic, monitor lock waits and throughput afterward. If switching the other way, monitor conflict rates, retry counts, and incomplete request rates.

## 11. Selection Workflow

Use these questions to guide the decision:

1. **Do many transactions genuinely modify the same resource?** If not, optimistic locking is usually simple and effective.
2. **If two transactions edit concurrently, is the recomputation cost high?** If high and conflicts are common, consider pessimistic locking to coordinate early.
3. **How long does the transaction hold locks?** If locks would be held across slow operations or user interaction, avoid pessimistic locking during that period.
4. **Can the business logic be expressed as one atomic conditional update statement?** If yes, that may be a cleaner and safer choice.
5. **Can the entire business operation be safely retried?** If not, redesign transaction boundaries and side effects before choosing optimistic locking.
6. **Are conflicts concentrated on a single hot row or spread across many rows?** Hot rows may need pessimistic coordination, partitioning, or a different data model.
7. **Does the data have multi-row invariants?** If yes, per-row versioning may be insufficient; use guard rows, aggregates, constraints, or `SERIALIZABLE` as appropriate.

| Analysis result | Initial direction |
|---|---|
| Rare conflicts, cheap recomputation | Optimistic locking |
| Frequent conflicts on the same row, decisions depend on current state | Pessimistic locking or atomic conditional update |
| Users edit for a long time before saving | Optimistic locking with UI conflict handling |
| Single hot row, long lock hold time | Consider partitioning, atomic updates, or redesign before increasing pessimistic locks |
| Invariant spans multiple rows | Guard/aggregate or SERIALIZABLE; single-row version may not suffice |

## 12. Key Takeaways

- Optimistic locking detects conflicts at write time, typically via a version column and a conditional `UPDATE` statement.
- Pessimistic locking acquires access before reading or updating, forcing conflicting transactions to wait or fail.
- Contention should be measured per row or data group, not merely by overall system throughput.
- Rare conflicts and cheap retries generally favor optimistic locking.
- Frequent conflicts, expensive recomputation, and decisions requiring current state can favor pessimistic locking.
- Pessimistic locking incurs queuing, lock wait, and deadlock costs; optimistic locking incurs conflict, retry, and repeated-work costs.
- Atomic conditional updates can protect simple rules without reading first and writing later.
- Retries must re-run all data-dependent logic and control external side effects with idempotency or an outbox.
- A system can combine multiple strategies by data type and workload characteristics.

Choose a strategy after understanding where contention occurs, how long resources are held, and the price paid when a transaction must retry. Optimistic locking fits when most updates are independent; pessimistic locking fits when transactions frequently contending for the same resource must be coordinated upfront. Measure real workloads and re-verify after deployment so the choice continues to match system behavior.
