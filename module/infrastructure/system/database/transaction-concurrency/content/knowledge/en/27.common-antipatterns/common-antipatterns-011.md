# Ignoring Locks Created by Indexes, Constraints, or Triggers

A common concurrency design flaw is looking only at the `SELECT ... FOR UPDATE`, `UPDATE`, or `DELETE` statements written by the application and assuming those are the only rows locked by the transaction. The database must also maintain indexes, enforce constraints, execute triggers, cascade relationships, and update internal structures. These operations can read or lock additional resources not directly visible in the outer SQL statement.

As a result, two transactions can deadlock even when each updates only a single row from the application's perspective. A simple `INSERT` may wait on a unique key; updating a child row may need to verify a parent row; deleting a parent row may search and process many child rows; a trigger may update a third table. Designing lock ordering based solely on visible SQL can overlook an edge in the wait graph and fail to explain real-world deadlocks.

To control concurrency, account for all the work the database performs for a statement: index lookups/updates, constraint checks, triggers, cascades, and dependent operations. The actual lock footprint is determined by the execution plan, schema, data, and specific DBMS.

## 1. Misconception: only explicit SQL statements acquire locks

Suppose the code contains just one statement:

```sql
UPDATE employee
SET department_id = :new_department_id
WHERE employee_id = :employee_id;
```

Looking at this statement, one might assume the transaction locks only the updated `employee` row. However, the database may also have to:

- Locate the row via its primary key or another index.
- Check the foreign key to confirm the new department exists.
- Maintain an index on `employee.department_id` if that column is indexed.
- Check unique constraints if any unique key is affected.
- Run `BEFORE` or `AFTER` triggers to write audit logs or update other tables.
- Verify or execute cascading actions defined by constraints.

These dependent operations may require locks on parent rows, index keys, audit rows, or other resources. Another transaction may already hold one of those resources while waiting for a resource held by the current transaction.

This does not mean every index or every constraint always creates a separate row lock. Exact locking depends on the DBMS, constraint type, indexes, execution plan, and data. The takeaway is that you cannot deduce a lock footprint merely by counting SQL statements or rows appearing in a `WHERE` clause.

## 2. Implicit lock sources to account for

| Source | Work the database performs | Resources potentially involved |
|---|---|---|
| Primary/secondary index | Locates rows, inserts/deletes/updates index entries. | Index keys, pages, tuples/records, ranges, or internal locks depending on engine. |
| Unique constraint | Verifies no duplicate key exists, coordinates with concurrent transactions creating the same value. | Unique index entry/key and competing transactions holding uncommitted changes. |
| Foreign key | Confirms parent row exists; on parent delete/key change, finds and handles child rows. | Parent reference lock, child rows, child-side index. |
| Check/exclusion constraint | Evaluates expressions or excludes conflicting values. | Row being written and resources depending on constraint implementation. |
| Trigger | Executes additional SQL on insert/update/delete. | Rows, indexes, and tables accessed by the trigger. |
| Cascade | Propagates delete/update to related rows. | Multiple rows and indexes across one or more tables. |
| Application-level ORM/cascade | Generates extra SQL or flushes multiple entities. | Rows and tables actually updated by the ORM. |
| DDL/schema metadata | Alters tables, indexes, or constraints. | Metadata/schema locks that can block running queries. |

These sources can compound. For example, a trigger writes an audit entry into a table with a unique key; writing that audit row in turn checks a foreign key. One initial statement can create a dependency chain far longer than the calling code suggests.

## 3. Indexes do more than speed up reads

An index is a data structure that must stay synchronized with its table. When inserting, deleting, or modifying an indexed column, the database must update the corresponding index entries.

Example:

```sql
CREATE INDEX ix_employee_department
ON employee (department_id);

UPDATE employee
SET department_id = 20
WHERE employee_id = 501;
```

When `department_id` changes, the engine must update the row's index representation. Depending on the DBMS and index type, this can involve marking the old entry, inserting a new entry, locking pages or keys, and checking related constraints.

Indexes also govern how rows are found for locking. A query using an index seek touches a narrow range; a table scan or wide index scan can read and lock far more resources. In InnoDB, range scans under certain isolation levels can acquire next-key/gap locks. In SQL Server, Serializable can acquire key-range locks. PostgreSQL uses different mechanisms for row locks and predicate tracking under Serializable.

Consequently, changing indexes or statistics can alter the execution plan and lock footprint even when the SQL query stays identical. After adding an index, changing filter predicates, or upgrading the DBMS, re-check query plans and lock-wait behavior.

### 3.1. Unique indexes create coordination on conflicting key writes

Suppose a table has a unique constraint:

```sql
CREATE TABLE user_account (
    user_id BIGINT PRIMARY KEY,
    email VARCHAR(320) NOT NULL UNIQUE
);
```

Two concurrent transactions try to create the same email:

```sql
-- Transaction A
INSERT INTO user_account (user_id, email)
VALUES (101, 'a@example.test');
```

```sql
-- Transaction B
INSERT INTO user_account (user_id, email)
VALUES (102, 'a@example.test');
```

The database cannot check uniqueness with a plain read and let both transactions proceed. It must coordinate competing changes on the unique key. One transaction may wait for the other to commit or roll back; afterward one succeeds while the other receives a duplicate/unique violation or an outcome matching upsert semantics.

This is uniqueness-protection behavior, not a locking bug to avoid by dropping the constraint. The application must handle duplicates per business rules, such as reading the existing account when implementing "create if absent." Never blindly retry an insert that is guaranteed to violate the same unique key.

### 3.2. Multiple indexes widen write work

A single row may appear in a primary key, multiple secondary indexes, unique indexes, and FK-supporting indexes. Every write may need to update multiple structures. That affects transaction duration, pages touched, and collision opportunities with other transactions.

Do not drop an index just because it appeared in a deadlock or lock wait. The index may be essential for query performance and constraints. First inspect which index is used, whether it widens scan ranges, and whether its maintenance cost fits the read/write workload.

## 4. Foreign keys create dependencies between child and parent rows

When inserting or changing a foreign key on a child table, the database must confirm the referenced parent row exists. When deleting or changing a referenced key on a parent table, the database must ensure no violating child rows remain or execute the declared `ON DELETE`/`ON UPDATE` action.

Example:

```sql
CREATE TABLE department (
    department_id BIGINT PRIMARY KEY,
    name VARCHAR(100) NOT NULL
);

CREATE TABLE employee (
    employee_id BIGINT PRIMARY KEY,
    department_id BIGINT NOT NULL,
    CONSTRAINT fk_employee_department
        FOREIGN KEY (department_id)
        REFERENCES department (department_id)
        ON DELETE RESTRICT
);
```

Inserting an employee may protect the parent key during FK verification. Deleting a department must search for referencing employees. The two operations can conflict even though each application SQL statement writes to only one table.

### 4.1. Example: child transaction first, parent second

```text
T1: INSERT employee(department_id = 10)
    Database checks/protects department 10
    T1 proceeds to write employee

T2: DELETE department WHERE department_id = 10
    Database must check referencing employee rows
```

Depending on lock ordering and commit timing, T2 may have to wait on T1. If T1 commits, T2 may be rejected by `RESTRICT`/`NO ACTION`; if T1 rolls back, T2 can proceed. The engine must keep the FK valid even when both operations run concurrently.

### 4.2. Child-side indexes affect FK checks

When deleting or changing a parent key, the database must find child rows with the matching FK value. An index on the FK column usually speeds up that lookup:

```sql
CREATE INDEX ix_employee_department_id
ON employee (department_id);
```

Without an index, the engine may have to scan many child rows. Prolonged scanning can hold locks longer or touch more resources. However, a child-side index does not change FK semantics, and not every DBMS automatically creates an index for FK columns.

### 4.3. Cascades expand lock scope

With `ON DELETE CASCADE`, a single `DELETE` on a parent row can delete many child rows, and then cascade further across other relationships. The outer SQL statement names only one parent row in its predicate, yet the transaction can modify hundreds or thousands of child rows.

Cascades must be treated as part of the transaction and lock footprint. Estimate child row counts, indexes to maintain, triggers that may fire, and lock hold times. For large cascades, consider batching or controlled deletion workflows consistent with integrity requirements.

## 5. Unique, check, and exclusion constraints

Constraints serve different roles:

- **PRIMARY KEY/UNIQUE:** ensures no two rows share a key. Typically backed by a unique index and requires coordination across concurrent inserts/updates.
- **FOREIGN KEY:** ensures valid references between child and parent tables.
- **CHECK:** evaluates an expression on the row being written. Standard `CHECK` constraints are not a tool for locking other rows to protect multi-row invariants.
- **EXCLUSION:** in PostgreSQL, prevents rows with conflicting values/ranges under specified operators; concurrent checks may wait or reject competing transactions.

Check constraint example:

```sql
ALTER TABLE inventory
ADD CONSTRAINT ck_inventory_nonnegative
CHECK (available_quantity >= 0);
```

This constraint protects a condition on the inventory row itself. It does not automatically enforce an aggregate rule like "total active reservations must not exceed capacity across multiple rows." Multi-row invariants require an appropriate data model, constraint, or transaction protocol.

Do not assume any constraint expression can safely query other tables. Some DBMSs restrict expressions, and embedding cross-table queries inside CHECK constraints is generally not a reliable way to protect cross-row invariants. Use FKs, unique/exclusion constraints, carefully designed triggers, or explicit locking transaction protocols.

## 6. Triggers can access extra tables and acquire extra locks

Triggers run automatically when an insert/update/delete event occurs. Consequently, the SQL statement firing the trigger can execute additional SQL hidden from the caller.

Example audit trigger:

```sql
CREATE TABLE employee_audit (
    audit_id BIGINT PRIMARY KEY,
    employee_id BIGINT NOT NULL,
    old_department_id BIGINT,
    new_department_id BIGINT,
    changed_at TIMESTAMP NOT NULL
);
```

An `AFTER UPDATE` trigger on `employee` can insert into `employee_audit`. If the audit table has a unique key, FK, or its own trigger, the initial update can acquire extra locks and trigger extra conflicts.

Triggers can:

- Read or update other tables.
- Write audit or outbox rows.
- Check aggregate state.
- Chain into other triggers.
- Update parent or child rows.
- Recurse if configuration and logic allow.

In particular, two triggers on two different tables can cross-access tables in opposite orders. Transaction A updates table X and its trigger writes Y; transaction B updates Y and its trigger writes X. Even though application code has no direct SQL updating the second table, a deadlock can still occur.

### 6.1. Example of a wait cycle caused by triggers

```text
T1: UPDATE account SET ... WHERE id = 1
    Trigger: UPDATE account_summary WHERE account_id = 1

T2: UPDATE account_summary SET ... WHERE account_id = 1
    Trigger: UPDATE account WHERE id = 1
```

If T1 holds the lock on `account(1)` and waits on `account_summary(1)`, while T2 holds `account_summary(1)` and waits on `account(1)`, a wait cycle forms via triggers. Reading only the two repository-level SQL statements will not explain the deadlock graph.

### 6.2. Statement-level vs. row-level triggers

Some DBMSs support both row-level and statement-level triggers. A row-level trigger can execute many times for a single multi-row update; a statement-level trigger executes once per statement or uses transition tables depending on the product.

This impacts how many times secondary tables are accessed and lock ordering. A single `UPDATE` affecting 10,000 rows can fire a row-level trigger 10,000 times. If the trigger executes a secondary query per row, cost and lock footprint grow dramatically.

Read trigger definitions, check the trigger level, and verify actual firing counts. Never assume a trigger fires only once per SQL statement.

## 7. ORMs and stored procedures also hide secondary operations

An ORM can automatically flush multiple entities, update join tables, cascade relationships, or run optimistic version checks. One repository call that appears to update a single object can emit many SQL statements.

For example, deleting an `Order` might:

1. Delete `OrderLine` rows via ORM cascade.
2. Update an inventory table to release reservations.
3. Insert an audit entity.
4. Delete or update join records.
5. Flush in an order chosen by the ORM.

Stored procedures can likewise run multiple statements and invoke other procedures. Observing only the procedure call from the application misses all the tables touched inside.

When investigating, capture emitted SQL at an appropriate level, execution plans, and application call stacks/traces. Enable SQL logging for a bounded window and mask sensitive data; overly verbose logging can skew benchmark performance.

## 8. Deadlocks can form through implicit locks

A deadlock requires a wait cycle; it does not require two outer SQL statements directly locking the same two rows. Wait edges can originate from FKs, indexes, triggers, cascades, or metadata locks.

General example:

```text
Transaction A                         Transaction B
----------------                       ----------------
UPDATE parent                         UPDATE child
  holds parent lock                     holds child lock
  trigger/cascade needs child           FK/trigger needs parent
  waits for child                       waits for parent

             A waits for B  <---->  B waits for A
```

When a deadlock graph shows an `INSERT` waiting on a unique index or a `DELETE` waiting on a transaction ID, do not look only for `SELECT ... FOR UPDATE` in code. Trace the related resources and constraints.

### 8.1. Example of inconsistent parent-child ordering

Suppose an application has two workflows:

- Workflow A updates the parent row first, then updates child rows.
- Workflow B updates a child row first; FK verification or a trigger must access the parent row.

If both workflows run concurrently holding locks on opposite sides, they can form a wait cycle. The fix is designing a consistent access order across the entire relationship, including implicit operations created by FKs and triggers.

No single "parent-first" or "child-first" rule fits every system. Ordering must be grounded in the specific DBMS's locking behavior, triggers, and cascades. What matters is that every relevant code path follows the same convention.

## 9. DDL and metadata locks can also block transactions

DML is not the only source of lock waits. Schema-changing operations such as `ALTER TABLE`, creating/dropping indexes, altering constraints, or changing structure can require stronger metadata/schema locks.

For example, a migration adding a constraint or changing an index may have to wait on transactions currently using the table. Conversely, DDL can cause new incoming requests to queue behind a metadata lock. On MySQL, metadata locks are a frequent culprit when DDL is blocked by an uncommitted transaction. SQL Server has schema-stability and schema-modification locks; PostgreSQL and Oracle also have their own relation/DDL locks.

When a request waits a long time with no obvious row lock, check:

- Is a migration or DDL statement running?
- Is a session waiting on a metadata/schema lock?
- Is an old uncommitted transaction holding a metadata lock from having accessed the table earlier?
- Is DDL waiting behind an `idle in transaction` session?

Do not treat every lock wait as a row lock. Identify the resource type before deciding to kill sessions or tweak timeouts.

## 10. Lock footprint depends on execution plan and data

A query can develop a different lock footprint after statistics change or indexes are added/dropped. Example:

```sql
UPDATE orders
SET status = 'ARCHIVED'
WHERE customer_id = :customer_id
  AND created_at < :cutoff;
```

With a suitable index on `(customer_id, created_at)`, the engine can seek a small range. Without it, the engine may scan many more rows. On engines using range/gap locking, lock scope also depends on isolation level and index access path.

Factors to record:

- Execution plan and selected index.
- Estimated rows vs. actual rows.
- Rows read, rows updated, and rows filtered out.
- Predicates and lock scope under the active isolation level.
- Lock escalation or lock coarsening if supported by the DBMS.
- Triggers and constraints triggered by the actual row count.

A statistics change can cause the optimizer to switch from an index seek to a scan. The SQL text stays unchanged, yet accessed resources and lock duration can shift dramatically. After schema deployments or major data shifts, re-monitor lock waits and deadlocks.

## 11. Differences across DBMSs

You cannot infer identical physical lock types across PostgreSQL, MySQL InnoDB, SQL Server, and Oracle:

| DBMS | Points to note |
|---|---|
| PostgreSQL | Row locks are recorded per tuple/transaction; FK checks may acquire locks on parent rows. SSI uses `SIReadLock` for predicate tracking; these are not ordinary blocking locks. Triggers can run SQL inside the same transaction. |
| MySQL InnoDB | Record, gap, and next-key locks depend on index access path and isolation level. Unique/FK checks and cascades can add locks. Metadata locks can be held until transaction end. |
| SQL Server | Key, page, row, and range locks can appear; lock escalation can widen scope. FKs, triggers, and index maintenance participate in the same transaction. Schema locks affect DDL. |
| Oracle | Row-level TX locks and TM table locks coordinate DML/constraint operations; index maintenance and triggers expand the work. Deadlock graphs/traces help trace dependent resources. |

This is directional guidance, not a one-to-one mapping table. Consult documentation and diagnostic tools for your exact version. The same constraint or query can produce a different lock footprint when indexes, isolation levels, or execution plans change.

## 12. How to find hidden lock sources during investigation

When investigating a deadlock or lock wait, follow this sequence:

1. Collect the full deadlock graph or wait graph, including sessions, statements, resources, modes, and owners/waiters.
2. Identify the table/index/key/page/transaction/metadata resources each session holds or waits on.
3. Match against the actual executed SQL, not just repository method names or the first SQL statement.
4. Inspect indexes and constraints on the involved tables.
5. Read definitions of triggers, cascades, stored procedures, and ORM-generated SQL.
6. Inspect the execution plan to see the access path and actual row counts.
7. Reconstruct the resource acquisition order for each transaction, including implicit locks.
8. Locate the wait cycle and define an enforceable global ordering.
9. Re-test with two or more sessions on the real DBMS.

### 12.1. PostgreSQL

Combine `pg_stat_activity`, `pg_blocking_pids()`, and `pg_locks`:

```sql
SELECT a.pid,
       a.application_name,
       a.state,
       a.wait_event_type,
       a.wait_event,
       pg_blocking_pids(a.pid) AS blockers,
       a.xact_start,
       left(a.query, 1000) AS query_text
FROM pg_stat_activity AS a
WHERE a.datname = current_database()
  AND a.pid <> pg_backend_pid();
```

```sql
SELECT locktype,
       relation::regclass AS relation,
       page,
       tuple,
       transactionid,
       classid,
       objid,
       mode,
       granted,
       pid
FROM pg_locks
ORDER BY granted, pid;
```

Row locks are typically recorded on tuples; a session waiting for a row lock may wait on the transaction ID of the session holding the row. Advisory locks and relation locks also appear in `pg_locks`. Deadlock details are written to the server log when logging is properly configured.

### 12.2. MySQL InnoDB

On MySQL 8, `performance_schema.data_locks` and `data_lock_waits` reveal record/index locks and wait relationships. `SHOW ENGINE INNODB STATUS` prints the latest deadlock, including involved transactions, indexes, and records. `performance_schema.metadata_locks` helps investigate metadata locks.

When reading a deadlock report, pay attention to the index name, lock mode, and described record/key. An insert/update statement may be waiting on a unique index or foreign key check even when the code contains no `SELECT FOR UPDATE`.

### 12.3. SQL Server

Use Extended Events with `xml_deadlock_report` to capture deadlock graphs. Combine `sys.dm_tran_locks`, `sys.dm_os_waiting_tasks`, `sys.dm_exec_requests`, and execution plans to identify involved keys/pages/objects and statements. Triggers and constraints must be checked in the schema, not just in query text.

### 12.4. Oracle

Inspect deadlock traces in ADR to view the graph and involved resources. `V$LOCK`, `V$SESSION`, `DBA_BLOCKERS`, and `DBA_WAITERS` help identify sessions and lock types. If the resource is an index or secondary table, trace back through triggers/constraints to locate the SQL statement that touched it.

## 13. Designing lock ordering while accounting for implicit operations

A lock-ordering rule works only if it includes resources accessed automatically by the database. For example, an order-update flow might need:

```text
1. Account/customer row
2. Order row
3. Inventory rows in ascending product_id order
4. Reservation row
5. Audit/outbox row
```

If a trigger or cascade writes an audit row before code updates inventory, the actual order differs. You must understand the exact execution order of statements and resources required by the engine.

Principles:

- Map every table and constraint touched by each transaction.
- List all triggered triggers and secondary procedures.
- Identify contended indexes and unique keys.
- Choose a consistent access order across all related business paths.
- For multiple rows of the same type, sort by a stable identifier before updating.
- Do not assume `ORDER BY` always guarantees physical lock acquisition order across every DBMS.
- Verify with deadlock graphs after making changes.

If lock ordering cannot be controlled due to complex triggers, consider consolidating logic into a single procedure/repository with consistent ordering, simplifying triggers, or remodeling the data. Do not scatter explicit locks everywhere without knowing which resources truly need protection.

## 14. Reducing risks from triggers and cascades

Triggers and cascades may be necessary to protect audits or data relationships, yet should remain simple and clearly scoped:

- Avoid triggers performing N+1 per-row queries when set-based processing is possible.
- Avoid triggers updating back into the source table or forming hard-to-trace trigger chains.
- Keep table access ordering consistent across triggers on different tables.
- Never call network services or wait on external tasks inside triggers.
- Evaluate cascade row counts and lock hold durations when deleting/updating parent rows.
- Create child-side indexes to locate referencing rows efficiently where appropriate.
- Log trigger/constraint errors distinctly to separate them from errors in the calling SQL.

If auditing needs to emit events to external systems, consider a transactional outbox: the trigger or transaction writes an outbox row in the same database transaction, and a worker dispatches events after commit. Never hold database transactions and locks while waiting on HTTP or message brokers.

## 15. Do not disable constraints to dodge contention

When an FK or unique constraint makes an insert wait, disabling the constraint may speed up a benchmark while destroying data integrity. Likewise, removing an audit trigger to reduce lock waits can lose required history.

Before changing any constraint or trigger, determine:

- What invariant is the constraint protecting?
- Can it be replaced by an equivalent database-enforced mechanism?
- If deferring checks temporarily, is data guaranteed valid before commit?
- Can we optimize indexes or transaction ordering instead of removing the constraint?
- Can the trigger be refactored into set-based logic or an outbox while preserving semantics?

Only modify constraints/triggers when the new design guarantees the same data requirements and has been tested. Never treat dropping implicit locks as a performance optimization if it compromises correctness.

## 16. Testing the actual lock footprint

A thorough test must run against a real DBMS and schema using multiple connections. Example FK/trigger test:

1. Create parent and child rows with production-like FKs, indexes, and triggers enabled.
2. Session A starts a transaction, updates a child row, and keeps the transaction open.
3. Session B deletes or changes the parent key; observe lock waits and constraint outcomes.
4. Capture lock wait / deadlock graphs and identify secondary resources.
5. Repeat with the audit trigger enabled/disabled in a test database to measure the trigger's portion of the lock footprint; never use the trigger-disabled state as a correctness baseline.
6. Repeat with and without the child-side index in a test environment to measure scan impact and lock duration.
7. Roll back or reset data between runs, then confirm FKs and invariants remain valid.

A unique-race test:

1. Two sessions both insert the same unique key.
2. Keep the first transaction uncommitted.
3. Have the second session insert the same key.
4. Observe the second session waiting or receiving an error once the first transaction commits/rolls back.
5. Confirm at most one row exists for that key.

A trigger-deadlock test:

1. Create two tables X and Y with cross-updating triggers.
2. Transaction A updates X; transaction B updates Y.
3. Coordinate so A needs Y and B needs X.
4. Capture the deadlock graph and inspect the SQL inside triggers.
5. Change access order or trigger design and re-run.

Never use `sleep()` as proof that a transaction acquired a lock. Use barriers/latches in the test harness and advance the next step only after the first lock-acquiring SQL completes.

## 17. Checklist when reviewing a transaction

- [ ] Inspected the execution plan and used indexes, not just the SQL text.
- [ ] Listed affected primary keys, secondary indexes, and unique constraints.
- [ ] Identified FKs checked during child insert/update and parent delete/update.
- [ ] Checked child-side indexes and cascade actions.
- [ ] Read triggers, stored procedures, and secondary SQL statements.
- [ ] Checked ORM flush/cascade behavior and actual emitted SQL.
- [ ] Considered metadata/schema locks if DDL is involved.
- [ ] Built a lock-acquisition order including implicit resources.
- [ ] Inspected lock wait / deadlock graphs on the real DBMS.
- [ ] Distinguished lock waits, deadlocks, serialization failures, and constraint violations.
- [ ] Kept necessary constraints and triggers protecting invariants.
- [ ] Tested concurrency with representative data and row counts.
- [ ] Designed full-transaction retries for retryable concurrency errors.

## 18. How to read a deadlock graph involving implicit locks

When reading a graph, do not stop at the outer SQL statement name. Trace every edge:

1. Which process owns the resource?
2. Which process is waiting on that resource?
3. Is the resource a row, key, page, table, transaction ID, metadata, or application lock?
4. Which index or constraint corresponds to the resource?
5. Which statement triggered the secondary check or update?
6. Which trigger, cascade, or procedure fired?
7. Which resources did the transaction already hold earlier?
8. Can we standardize acquisition order across all resources or reduce lock-holding steps?

A deadlock graph may show transaction A waiting on a unique index lock while transaction B waits on a parent row. That signals the need to examine the insert/update flow and FKs/triggers—not simply slap `FOR UPDATE` onto the waiting SQL statement. Adding stronger locks without understanding the graph can widen wait scopes.

## 19. Investigation and remediation workflow

1. Reproduce the issue under a controlled workload on a test database.
2. Capture deadlock graphs, lock waits, SQL text, and transaction ages.
3. Map resources in the graph to indexes, FKs, unique constraints, triggers, and cascades.
4. Open execution plans and schemas to understand access paths.
5. Diagram the order of resources each transaction acquired and is waiting on.
6. Choose the smallest effective change: appropriate indexes, consistent access ordering, set-based triggers, reasonable batching, or atomic updates.
7. Keep invariant-protecting constraints intact; if changing semantics, design equivalent enforcement.
8. Re-run multi-session concurrency tests and verify both performance and data correctness.
9. Monitor deadlocks/lock waits after deployment to verify the root cause is resolved.

## 20. Practical conclusion

Indexes, constraints, triggers, cascades, ORMs, and DDL can all cause the database to access extra resources beyond the rows visible in application-layer SQL. They can acquire implicit locks, lengthen transactions, or add wait edges to deadlock graphs. Therefore, concurrency reviews must examine actual SQL, schemas, execution plans, and DBMS behavior.

During investigations, trace resources in the lock graph back to the index, constraint, or trigger that produced them. During design, include dependent operations in the same lock-ordering rules, keep transactions short, optimize access paths, and preserve data-protecting constraints. Never treat a short SQL statement as a transaction touching only one row; account for all the work the database performs to guarantee integrity.
