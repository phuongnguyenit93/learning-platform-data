# Triggers and Additional Data Access Inside Transactions

A trigger is code automatically executed by the database when an event such as INSERT, UPDATE, or DELETE occurs. Triggers are commonly used to record audit logs, maintain aggregate data, synchronize related tables, or enforce business rules.

An easily overlooked detail is that a statement sent by the application may directly target only one table, while a trigger reads or writes several other tables. Those operations still participate in transaction concurrency control. They can acquire additional locks, widen the scope of affected data, introduce blocking or deadlocks, and cause conflicts not immediately visible in application-layer SQL.

Therefore, when analyzing a transaction, you must include accesses performed by triggers. A trigger is part of the data execution path and typically runs within the same transaction as the statement that fired it.

## 1. When Do Triggers Fire?

A trigger is an object attached to a table, view, or database event. When the matching event happens, the DBMS invokes the trigger according to its declared timing and scope.

Common timings:

- **BEFORE:** runs before the row modification is applied. Can be used to validate or adjust input data depending on the DBMS.
- **AFTER:** runs after the row or statement modification has occurred according to engine semantics. Commonly used for audit logging or updating related data.
- **INSTEAD OF:** runs in place of the original operation on certain object types, commonly seen with views or cases supported by the DBMS.

Triggers can also operate at different scopes:

- **Row-level trigger:** runs once for each affected row.
- **Statement-level trigger:** runs once for the entire statement, whether the statement affects one row or many rows.

Support varies across DBMSs. PostgreSQL supports both row-level and statement-level triggers. MySQL triggers are row-level. SQL Server DML triggers fire per statement and provide the logical `inserted` and `deleted` tables, which can contain multiple rows.

This directly shapes how triggers are written. A row-level trigger can execute hundreds of times during a large UPDATE. A statement-level trigger must process the full set of rows in `inserted` or `deleted`, never assuming only a single row exists per invocation.

## 2. Which Transaction Owns Trigger Accesses?

In mainstream relational DBMSs, standard DML triggers execute as part of the triggering statement and the current transaction.

For example, the application runs:

~~~sql
BEGIN;

UPDATE orders
SET status = 'PAID'
WHERE order_id = 501;

COMMIT;
~~~

Suppose the `orders` table has an AFTER UPDATE trigger inserting a record into `order_audit`. When UPDATE runs, the trigger also performs an INSERT into the audit table.

Conceptual execution flow:

~~~mermaid
flowchart TD
    A["Application runs UPDATE orders"] --> B["Database updates orders row"]
    B --> C["AFTER UPDATE trigger is invoked"]
    C --> D["Trigger executes INSERT into order_audit"]
    D --> E{"Both statement and trigger succeed?"}
    E -->|Yes| F["Transaction continues and COMMITs"]
    E -->|No| G["Statement fails; transaction handles error/ROLLBACK"]
~~~

If the audit-writing trigger fails and propagates an error, the UPDATE statement can fail. When the transaction rolls back, both the change on `orders` and the audit record in the same transaction are rolled back.

Thus, a trigger is not an independent transaction that auto-commits on its own. It participates in the atomic boundary of the triggering operation. Specific details regarding storage engines, errors caught inside triggers, and transaction recovery depend on the DBMS.

Avoid putting external actions inside triggers—such as HTTP calls, sending emails directly, or writing files—without proper coordination mechanisms. Those external effects will not roll back with the transaction if a subsequent statement fails.

## 3. A Single SQL Statement Can Have a Larger Read and Write Set Than You See

Suppose the application only runs:

~~~sql
UPDATE orders
SET status = 'PAID'
WHERE order_id = 501;
~~~

Yet a trigger executes:

~~~sql
INSERT INTO order_audit (order_id, old_status, new_status)
VALUES (501, 'PENDING', 'PAID');

UPDATE customer_summary
SET paid_order_count = paid_order_count + 1
WHERE customer_id = 77;

SELECT credit_limit
FROM customer
WHERE customer_id = 77;
~~~

The actual access set of the transaction includes:

- The updated row in `orders`.
- The newly inserted row in `order_audit`.
- The updated row in `customer_summary`.
- The queried row in `customer`.
- Indexes, foreign keys, constraints, and any other triggers affected indirectly.

We can model it as:

| Component | Direct application access | Additional trigger access |
|---|---|---|
| orders | UPDATE | May read OLD/NEW values |
| order_audit | None | INSERT |
| customer_summary | None | UPDATE |
| customer | None | SELECT |
| Indexes and constraints | From the UPDATE statement | From resulting INSERT/UPDATE |

Reading only application-layer logs shows a single UPDATE without revealing that the transaction also wrote to two extra tables and read another. This makes analyzing lock waits, deadlocks, and performance harder.

When investigating, inspect triggers on all directly and indirectly affected tables. A trigger on a second table can fire yet another trigger, forming a multi-level access chain.

## 4. Triggers Alter Lock Acquisition Order

Deadlocks frequently arise when two transactions acquire locks on the same resources in different orders.

Suppose:

- T1 updates `orders`, and T1's trigger updates `customer_summary`.
- T2 updates `customer_summary`, and then the application updates `orders`.

The sequence can unfold as:

| Step | T1 | T2 |
|---|---|---|
| 1 | Locks row orders(501) | |
| 2 | | Locks row customer_summary(77) |
| 3 | Trigger requests lock on customer_summary(77), waits for T2 | |
| 4 | | Application requests lock on orders(501), waits for T1 |

T1 holds `orders` and waits for `customer_summary`. T2 holds `customer_summary` and waits for `orders`. The two transactions form a wait cycle.

~~~mermaid
flowchart LR
    T1["T1 holds orders(501)"] -->|"waits for"| T2["T2 holds customer_summary(77)"]
    T2 -->|"waits for"| T1
~~~

Without knowing about the trigger, an investigator might wonder why `UPDATE orders` is waiting on a lock in `customer_summary`. The cause lies in the hidden execution path inside the trigger.

A helpful rule is standardizing resource access order across the entire system. If every flow updates `orders` before `customer_summary`, deadlocks from inverted ordering drop. However, you must inspect triggers, stored procedures, batch jobs, and all other write paths. An ordering rule only holds when every relevant execution path obeys it.

## 5. Triggers Validating Conditions with SELECT Can Have Race Conditions

A trigger sometimes checks data before allowing an operation. For example, the system forbids a customer's total open orders from exceeding a limit.

A seemingly reasonable implementation:

~~~sql
-- Pseudocode: illustrates trigger logic, not portable syntax across all DBMSs.
SELECT COUNT(*)
INTO open_count
FROM orders
WHERE customer_id = NEW.customer_id
  AND status = 'OPEN';

IF open_count >= 10 THEN
    RAISE ERROR;
END IF;
~~~

If two transactions simultaneously create orders for the same customer when the open order count is 9, both triggers can read 9. Each transaction sees the condition satisfied and allows INSERT. After both commit, there are 11 open orders.

The root issue remains a check-then-act race condition:

1. The trigger reads a dataset or aggregate.
2. Another transaction reads the same state.
3. Each transaction writes a different row.
4. There is no direct write conflict on the same row to block both automatically.
5. The aggregate invariant is violated.

Moving a SELECT into a trigger does not make the check atomic. The trigger runs inside the transaction and remains subject to the DBMS's isolation level and locking rules.

### 5.1. How to Protect Aggregate Conditions

Depending on the rule, you can choose:

- Use `SERIALIZABLE` so the DBMS enforces serializability; the application must handle serialization failures and retry the entire transaction.
- Lock an existing coordinating row for the customer before reading the aggregate. Every path creating/cancelling orders must acquire the same lock before checking.
- Maintain a summary row such as `open_order_count` via an atomic conditional UPDATE in the same transaction as the order change.
- Use a constraint if the condition can be expressed directly with a DBMS-supported constraint.

Example of an atomically updated counter row:

~~~sql
UPDATE customer_summary
SET open_order_count = open_order_count + 1
WHERE customer_id = 77
  AND open_order_count < 10;
~~~

The application or trigger must verify the updated row count. If zero rows were updated, order creation must be rejected and the entire transaction rolled back. When decrementing open orders, the counter must likewise be updated in the same transaction.

This serializes updates on the same summary row. It remains accurate only if every operation creating, closing, cancelling, or transitioning an order maintains the counter under the same rule.

## 6. Triggers Updating Aggregate Data: Use Atomic Updates

A common use case is maintaining child row counts or group totals.

For example, after inserting a row into `order_item`, a trigger increments the order's total item count:

~~~sql
UPDATE order_summary
SET item_count = item_count + 1
WHERE order_id = NEW.order_id;
~~~

Adding directly to the column in a single UPDATE is generally safer than reading the value into the application and writing an absolute value:

~~~sql
-- Pattern prone to lost updates without proper concurrency control.
SELECT item_count
FROM order_summary
WHERE order_id = 501;

-- Application computes item_count + 1 and sends an absolute value.
UPDATE order_summary
SET item_count = 6
WHERE order_id = 501;
~~~

With an atomic UPDATE, the DBMS coordinates competing writes on the `order_summary` row. Two transactions incrementing the same counter will not simply overwrite each other's old value when using the database's update mechanism properly.

Nevertheless, the summary row can become a *hot row* if many concurrent transactions update the same group. That increases wait times and can reduce throughput. Consider whether aggregates can be computed on read, partitioned across multiple counters, or updated in batches.

If a trigger fires per row, a multi-row INSERT can cause the summary UPDATE to repeat many times. For heavy workloads, a statement-level trigger or set-based processing can be more efficient if supported by the DBMS.

## 7. Triggers Must Handle Multi-Row Statements Properly

Never assume an UPDATE modifies only one row. For example:

~~~sql
UPDATE orders
SET status = 'EXPIRED'
WHERE expires_at < CURRENT_TIMESTAMP;
~~~

The statement can affect thousands of orders. The trigger must process all affected rows.

Differences by DBMS:

| DBMS | DML trigger type | How multiple rows are handled |
|---|---|---|
| PostgreSQL | Supports row-level and statement-level triggers | Row-level triggers receive OLD/NEW per row; statement-level triggers can use transition tables when supported and configured appropriately |
| MySQL | Row-level DML triggers | Trigger fires once for each affected row |
| SQL Server | Statement-level DML triggers | Uses logical `inserted` and `deleted` tables, each capable of holding multiple rows |

In SQL Server, triggers must not be written assuming only one row:

~~~sql
-- Unsafe if inserted contains multiple rows:
SELECT @order_id = OrderId
FROM inserted;
~~~

This assigns only a single value from a multi-row set, failing to process all rows.

Use set-based operations instead:

~~~sql
-- Illustrative SQL Server trigger example:
UPDATE s
SET s.item_count = s.item_count + x.added_count
FROM dbo.OrderSummary AS s
JOIN (
    SELECT OrderId, COUNT(*) AS added_count
    FROM inserted
    GROUP BY OrderId
) AS x
  ON x.OrderId = s.order_id;
~~~

This is a set-based update, grouping new rows per order and updating the corresponding summary. For triggers handling DELETE or UPDATE, inspect both `deleted` and `inserted` to compute decrements and increments. If an UPDATE changes `OrderId`, subtract from the old group and add to the new group.

In PostgreSQL, if you need set-based processing at the statement level, consider transition tables for supported trigger types. In MySQL, because triggers are row-level, write logic that behaves correctly across repeated invocations and watch for repeated lookup costs.

## 8. Triggers Can Fire Other Triggers

A statement inside a trigger can modify a table that has its own trigger. A single initial event can then produce a chain:

~~~mermaid
flowchart TD
    A["INSERT order_item"] --> B["Trigger on order_item"]
    B --> C["UPDATE order_summary"]
    C --> D["Trigger on order_summary"]
    D --> E["UPDATE customer_summary"]
    E --> F["Trigger on customer_summary"]
    F --> G["Write audit or update further data"]
~~~

Trigger chains increase:

- The number of SQL statements actually executed.
- The number of rows and indexes accessed.
- The number of locks requested and lock hold duration.
- The likelihood of deadlocks or lock escalation.
- The difficulty of tracing bugs and measuring performance.

A trigger can indirectly fire itself again or create a cycle across multiple tables. How DBMSs allow, limit, or detect trigger recursion varies. Clearly define call paths, termination conditions, and recursion control flags if supported by the engine.

Avoid letting one trigger depend on another trigger running first unless the DBMS guarantees that ordering. If a specific business order is required, use the engine's documented trigger ordering mechanism or consolidate logic into a single clear execution path.

## 9. Triggers and Data Constraints

Triggers can enforce complex business rules, yet triggers should not replace all constraints.

Prefer constraints when a rule can be expressed by:

- PRIMARY KEY or UNIQUE for uniqueness.
- FOREIGN KEY for referential integrity.
- NOT NULL for mandatory values.
- CHECK for row-level conditions supported by the DBMS.

Constraints are usually more visible, integrated into the engine, and applied uniformly across all write paths. A custom trigger can harbor race conditions if it merely runs SELECT to check before allowing INSERT/UPDATE.

Triggers are appropriate when you must perform additional actions tied to a data event, such as audit logging, maintaining derived data, or applying logic that standard constraints cannot express. However, when a trigger enforces a multi-row invariant, you must still design proper synchronization.

## 10. Triggers Do Not Eliminate Isolation Level Differences

Triggers run inside the transaction, so queries inside a trigger obey that transaction's visibility and isolation rules. Placing code in a trigger does not automatically raise isolation level or acquire stronger locks.

For instance, a trigger running SELECT COUNT to check how many rows satisfy a condition can encounter phantoms or write skew if the isolation level and locking allow it. The same trigger can exhibit different concurrency behavior under READ COMMITTED, REPEATABLE READ, SNAPSHOT, or SERIALIZABLE depending on the engine.

When using triggers to maintain invariants:

1. Identify every table and predicate the trigger reads.
2. Identify every row the trigger writes.
3. Identify the isolation level the application actually uses.
4. Identify the engine's lock types or serialization mechanism.
5. Check whether concurrent transactions can read the same condition and write different rows.
6. If needed, use constraints, guard rows, atomic updates, or SERIALIZABLE with retries.

Do not conclude "the trigger runs inside a transaction, so data is guaranteed consistent." Atomicity only ensures a single transaction's changes commit or roll back together; it does not automatically resolve conflicts across concurrent transactions.

## 11. Triggers and Nested Transactions

Some DBMSs do not allow standard triggers to start or commit their own independent transactions. A trigger participates in the transaction that fired it. For example, a PostgreSQL trigger function cannot execute COMMIT/ROLLBACK as an independent transaction; MySQL triggers likewise cannot control transactions that way.

SQL Server supports nested transactions syntactically and can call stored procedures from triggers, yet those remain inside the outer transaction; a rollback can affect the entire active transaction depending on rollback point and transaction state.

Do not treat calling a stored procedure from a trigger as a way to isolate trigger changes into an independent transaction. When external effects outside the database are required, write an outbox record within the same transaction and let a separate worker dispatch messages after commit.

Outbox pattern example:

~~~sql
BEGIN;

UPDATE orders
SET status = 'PAID'
WHERE order_id = 501;

-- Trigger or application writes event to outbox.
INSERT INTO outbox_event (event_type, aggregate_id, payload)
VALUES ('OrderPaid', 501, '{"orderId":501}');

COMMIT;
~~~

A worker reads committed events from the outbox and sends them to external systems. This ensures order state and event-publishing intent are recorded atomically. The worker still needs to handle duplicate delivery with an idempotency key or deduplication mechanism because external delivery and marking as sent can fail at different points.

## 12. How to Investigate Blocking and Deadlocks Involving Triggers

When a statement waits on locks, do not inspect only the SQL sent by the application. Gather:

- Triggers attached to tables modified by INSERT/UPDATE/DELETE statements.
- Stored procedures or functions called by triggers.
- Tables read or modified by SELECT, INSERT, UPDATE, or DELETE inside triggers.
- Resource access ordering across triggers and direct SQL paths.
- Isolation levels, locking hints, and access paths.
- Deadlock graphs or DBMS deadlock reports.
- Which transaction holds locks, which requests locks, and the actual statement at wait time.

A deadlock graph may show the application running UPDATE on `orders`, while the contended resource is a lock on `customer_summary`. In that case, trace the trigger that issued the extra lock request.

Distinguish blocking from deadlocks. A trigger can make a transaction wait simply because it updates a hot summary row. Only when wait dependencies form a cycle is it a deadlock.

## 13. Designing Triggers to Reduce Contention

Several practices keep triggers understandable and less surprising:

**Keep triggers short.** Perform only necessary operations. Avoid broad queries, heavy computations, or external service calls while the transaction holds locks.

**Use set-based statements.** If the DBMS supports statement-level triggers, process row sets rather than repeating the same auxiliary query row-by-row.

**Standardize table access order.** Every related update path should acquire locks in the same order, including hidden operations inside triggers.

**Use atomic updates for counters.** Avoid reading a value into a variable and writing an absolute value when a direct increment/decrement UPDATE works.

**Do not rely on plain SELECT checks for multi-row invariants.** Use constraints, SERIALIZABLE, guard rows, or appropriate predicate locking.

**Control trigger chains and recursion.** Know which triggers invoke which, termination conditions, and avoid unnecessary cyclic updates.

**Make errors observable.** Log or raise clear, meaningful errors. Avoid swallowing errors and letting the application believe the entire operation succeeded.

**Isolate external side effects with an outbox.** Record the intent to emit events inside the transaction; dispatch after commit via a worker capable of safe retries.

## 14. Combined Example: Audit Logging and Updating a Summary

Suppose whenever an order status changes, the system must:

1. Update the order status.
2. Record change history.
3. Update the customer's paid order count.

An AFTER UPDATE trigger can handle the two secondary operations. Conceptual logic:

~~~sql
-- Pseudocode: trigger syntax depends on DBMS.
IF OLD.status <> NEW.status THEN
    INSERT INTO order_audit (
        order_id, old_status, new_status, changed_at
    )
    VALUES (
        NEW.order_id, OLD.status, NEW.status, CURRENT_TIMESTAMP
    );

    IF NEW.status = 'PAID' THEN
        UPDATE customer_summary
        SET paid_order_count = paid_order_count + 1
        WHERE customer_id = NEW.customer_id;
    END IF;
END IF;
~~~

When designing, verify:

- If a single UPDATE changes multiple orders, does the trigger handle every row?
- If an order transitions from PAID to CANCELLED, must the counter decrement?
- If `customer_id` changes, how are old and new customer counters adjusted?
- If the summary row does not exist yet, UPDATE affects 0 rows; must a row be created or an upsert mechanism used?
- If two orders for the same customer change concurrently, do they update the same summary row and potentially wait on one another?
- If another trigger also updates customer or audit tables, is lock acquisition order consistent?
- If writing the audit log fails, must the order status change also roll back? Typically, mandatory auditing should stay in the same transaction to avoid missing records.

These questions show that triggers must be designed as part of the transaction, with explicit read sets, write sets, and lock ordering.

## 15. Checklist When Using Triggers in Transactions

- [ ] Have all triggers fired by INSERT, UPDATE, or DELETE been identified?
- [ ] Is the trigger row-level or statement-level, and can it receive multiple rows?
- [ ] Have all tables read and written by the trigger been listed?
- [ ] Do additional trigger operations alter lock acquisition order across transactions?
- [ ] Does the trigger check aggregates or predicates prone to race conditions?
- [ ] Can a constraint or atomic UPDATE replace a SELECT-then-write check?
- [ ] If using a guard row or SERIALIZABLE, do all write paths obey the same mechanism?
- [ ] Can the trigger chain recurse or form an update loop?
- [ ] Are external services or non-rollbackable side effects being invoked inside triggers?
- [ ] Does deadlock diagnostics trace back to SQL statements inside triggers?
- [ ] Are full-transaction retries handled upon serialization failures or deadlocks?

Triggers keep logic close to data and ensure supplementary operations participate in the triggering statement's transaction. Yet those extra operations expand the transaction's read set, write set, and lock footprint. When analyzing correctness and performance, treat triggers as part of the real statement: identify all hidden accesses, protect predicates appropriately, standardize lock ordering, and keep triggers short to minimize contention.
