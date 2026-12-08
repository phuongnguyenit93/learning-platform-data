# Transaction isolation choice

## 1. Selecting isolation to protect which rules?

In the **Transactions** chapter of the business logic security module, transactions are not used merely to bundle multiple SQL statements into a single commit. They also participate in protecting business decisions against concurrent requests.

A transaction can be completely atomic yet still make decisions from data that is no longer valid while another transaction runs concurrently. For example, two requests both see sufficient remaining budget, both get accepted, and total reserved funds exceed the limit. Each request can run in its own transaction and commit successfully, yet the shared rule is broken.

**Transaction isolation choice** is selecting the isolation level alongside the necessary data mechanisms so that permitted concurrent executions cannot violate business invariants.

Do not start with the question "which isolation level is the strongest?". Start with:

> What invalid state can two or more individually valid operations combine to produce when executed concurrently?

This lesson focuses on answering that question, choosing among conditional updates, locking, constraints, and serializable isolation, then defining transaction boundaries and retry strategies. SQL examples use PostgreSQL when specifying behavior; never assume isolation names share identical implementations across all databases.

## 2. Invariants must be written before choosing mechanisms

A useful invariant must be specific enough to verify against committed state:

| Business domain | Illustrative invariant |
|---|---|
| Budget reservation | Total currently reserved value never exceeds the budget for the exact tenant and period |
| Inventory deduction | Available stock of an item is non-negative |
| Approval | One request version transitions from `PENDING` to a terminal state only once |
| Refunds | Total refunded plus amounts reserved for in-flight requests never exceeds the allowed amount |
| Administration | Each organization retains at least one active administrator |
| Duplicate command handling | One business intent identifier never creates two successful effects |

Next, identify:

1. Which data participates in the decision: one row, several known rows, or a set matched by a predicate?
2. Which operations can mutate that data: creates, edits, cancellations, reversals, imports, background jobs, admin tools?
3. Does the invariant boundary reside within a single database or span multiple services?
4. Which write paths rely on data read from replicas, caches, or prior to the transaction?
5. To what extent does the system tolerate lock waits, retries, or contention rejections?

You cannot conclude an isolation level is sufficient without knowing every write path capable of breaking the invariant. An API locking properly while a sync job writes directly without following the same rule still leaves a vulnerability.

## 3. Atomicity differs from isolation

**Atomicity** requires changes belonging to the same transaction to commit together or roll back together. **Isolation** defines how concurrent transactions observe and interact with each other.

Error-prone logic example:

```text
BEGIN
    read balance
    if balance >= amount to debit:
        write new balance
        record debit transaction
COMMIT
```

Putting everything in a transaction avoids writing the balance while forgetting the debit record on rollback. It does not prove two transactions cannot make decisions based on the same stale balance.

An execution schedule possible when the application reads then overwrites values under an isolation level that does not prevent this case:

| Step | Transaction A | Transaction B |
|---|---|---|
| 1 | Reads balance `100` | |
| 2 | | Reads balance `100` |
| 3 | Accepts debit `80` | |
| 4 | | Accepts debit `80` |
| 5 | Writes balance `20`, records debit `80`, commits | |
| 6 | | Writes balance `20`, records debit `80`, commits |

The result records two debits totaling `160` while the balance reflects only one deduction. This is a lost update via the read-modify-write pattern, breaking the accounting invariant as well.

Even if the write changes to `balance = balance - 80` while keeping the balance check in the earlier read query, both debits may still apply and drive the balance negative. Avoiding overwrites does not mean the sufficient-balance condition was protected.

For sensitive logic, callers can deliberately induce contention schedules using concurrent requests. Thus, this is a business logic security issue, not merely a rare performance bug.

## 4. Isolation levels and the limits of the standard phenomena table

Under the familiar SQL classification model, read phenomena are typically described as follows:

| Level | Dirty read | Non-repeatable read | Phantom read |
|---|---|---|---|
| Read Uncommitted | May be allowed | May be allowed | May be allowed |
| Read Committed | Not allowed | May be allowed | May be allowed |
| Repeatable Read | Not allowed | Not allowed | May be allowed per this classification model |
| Serializable | Not allowed | Not allowed | Not allowed |

- **Dirty read:** reading data that another transaction has not yet committed.
- **Non-repeatable read:** re-reading a row and seeing a different value because another transaction committed changes.
- **Phantom read:** re-running a predicate query and seeing the row set changed by another transaction.

This table does not fully capture issues such as write skew, lost updates, or multi-row combined rules. Do not pick isolation merely by checking off these three columns.

### 4.1. Read Committed

In PostgreSQL, a statement generally reads a snapshot of committed data as of the moment the statement begins. Two SELECTs in the same transaction can observe changes committed between those two statements.

Read Committed can suffice for many invariants when paired properly with conditional UPDATEs, unique constraints, or row locks. This isolation level itself does not protect an arbitrary "check condition then write later" workflow.

### 4.2. Repeatable Read and snapshot isolation

In PostgreSQL, Repeatable Read provides a stable snapshot for regular reads throughout the transaction and prevents phantoms under its implementation. Even so, it can still allow write skew.

Two transactions can both read a valid state and write to two different rows, making the combined state invalid. "Re-reading still shows the same data" does not mean "nobody can invalidate the condition I am relying on".

Some write conflicts at this level can cause a transaction to abort and require retry. Do not assume every dangerous concurrent schedule will be aborted.

### 4.3. Serializable

Serializable requires that the outcome of transactions protected within that scope is equivalent to some serial execution order. It does not necessarily execute transactions one by one or lock the entire database.

PostgreSQL can detect dangerous read-write dependencies and abort a transaction to preserve the serializable guarantee. The application must accept and retry aborted transactions by design.

Serializable does not fix a rule that is already wrong even when run serially. Nor does it create a distributed transaction with a payment gateway, replace authorization, or cover decisions read outside the transaction.

### 4.4. Do not copy conclusions across DBMSs

PostgreSQL's Read Uncommitted behaves like Read Committed. PostgreSQL's Repeatable Read also provides different guarantees than what a minimal classification table alone might suggest.

Other DBMSs may use different locking, snapshots, range locks, or update rules. When implementing, verify the behavior of the exact DBMS, configuration, and query types in use, rather than treating an isolation name as a complete specification.

## 5. Read Committed can suffice when updates target one contention point

Suppose every budget reservation request for the same scope goes through a single aggregate row:

```sql
CREATE TABLE budget_account (
    tenant_id       uuid   NOT NULL,
    budget_id       uuid   NOT NULL,
    limit_minor     bigint NOT NULL,
    reserved_minor  bigint NOT NULL DEFAULT 0,
    PRIMARY KEY (tenant_id, budget_id),
    CHECK (limit_minor >= 0),
    CHECK (reserved_minor >= 0),
    CHECK (reserved_minor <= limit_minor)
);
```

Row invariant:

```text
0 <= reserved_minor <= limit_minor
```

Instead of reading the limit and computing in the application, use a conditional update:

```sql
BEGIN;
SET TRANSACTION ISOLATION LEVEL READ COMMITTED;

UPDATE budget_account
SET reserved_minor = reserved_minor + :amountMinor
WHERE tenant_id = :tenantId
  AND budget_id = :budgetId
  AND :amountMinor > 0
  AND :amountMinor <= limit_minor - reserved_minor
RETURNING reserved_minor, limit_minor;

-- Only when UPDATE returns exactly one row:
-- INSERT the reservation for the same intent within this transaction.
-- If INSERT or a related step fails, roll back everything.

COMMIT;
```

Parameters are bind parameters, not SQL strings concatenated from input. Amounts must undergo server-side validation for type, range, unit, and budget usage permissions. The positive amount check prevents using negative reservations to inflate available limit.

With rows and updates like this example, PostgreSQL arbitrates concurrent updates on the same row. After waiting for a concurrent update, the UPDATE condition is re-evaluated against the appropriate row version per Read Committed behavior. Two requests cannot rely solely on the same previously read remaining balance.

For example, with `100` remaining and two requests each trying to reserve `80`: one request can succeed, while the other fails to update unless another change freed more limit.

Conditions required for this conclusion to hold:

- Every budget-reserving path updates the same authoritative row.
- The reservation record and counter are written consistently within the same transaction.
- Cancellations, releases, limit adjustments, and admin tools also uphold corresponding invariants.
- Releasing a reservation executes at most once per its state machine.
- Never treat the UPDATE result as durably succeeded before the transaction commits.

An `UPDATE` returning zero rows can mean missing record, insufficient limit, or failing another condition. Error responses returned to the client must respect access permissions; do not expose the budget of an object the caller is unauthorized to view.

This example only proves an invariant consolidated onto a single row. Never generalize that every UPDATE with a subquery or multi-table condition is equally safe under Read Committed.

## 6. Row locking when decisions require reading and writing multiple items

When logic must read multiple attributes, compute, and write related rows, locking an authoritative row creates a clear arbitration point:

```sql
BEGIN;

SELECT limit_minor, reserved_minor
FROM budget_account
WHERE tenant_id = :tenantId
  AND budget_id = :budgetId
FOR UPDATE;

-- Read necessary data and check permissions, states, and limits.
-- Every path modifying the same scope must follow the same locking protocol.
-- Write reservation and update budget_account.

COMMIT;
```

The key point is **lock before relying on data to decide**. Reading outside the transaction, computing, then entering the transaction to lock the row without re-reading does not protect the stale decision.

Several principles:

- Select locked rows scoped precisely by tenant and resource.
- Locks are held until the transaction ends, not just until the application finishes reading.
- All transactions capable of breaking the same invariant must use a compatible protection mechanism.
- When locking multiple accounts, use a deterministic order, such as by tenant and account ID.
- Keep transactions short; never wait for user input or slow network calls while holding locks.

In-memory Java locks like `synchronized` only coordinate threads sharing an object within one process. They do not replace database locks or constraints when multiple instances, background jobs, or other tools write concurrently.

### 6.1. Locking a row does not lock every related condition

If an invariant depends on "the number of rows matching a condition", locking existing rows does not by default block inserting a new row that matches that condition.

Specifically, in PostgreSQL:

```sql
SELECT id
FROM active_reservation
WHERE tenant_id = :tenantId
  AND budget_id = :budgetId
FOR UPDATE;
```

If no reservations exist yet, the statement locks zero rows and cannot stop two requests from concurrently inserting new reservations. Never rely on "locking an empty set" to guarantee uniqueness or aggregate limits.

You can lock a stable parent row such as `budget_account`, use a unique constraint when the invariant is uniqueness, or use serializable isolation for predicate-based decisions. Do not rely on another DBMS's range-locking assumptions if the database in use behaves differently.

## 7. Write skew: a stable snapshot can still break invariants

Suppose an organization has two active administrators A and B. The rule is:

```text
Every organization must retain at least one active administrator.
```

Each transaction allows deactivating an administrator if another remains active.

| Step | Transaction A | Transaction B |
|---|---|---|
| 1 | Reads A and B as active | |
| 2 | | Reads A and B as active |
| 3 | Concludes A can be deactivated because B remains | |
| 4 | | Concludes B can be deactivated because A remains |
| 5 | Updates row A to inactive | |
| 6 | | Updates row B to inactive |
| 7 | Commit | Commit |

Under snapshot isolation such as PostgreSQL's Repeatable Read, two transactions writing to two different rows can both commit in this scenario. The result leaves zero active administrators.

This is **write skew**: read decisions depend crosswise on shared conditions, yet the writes do not contend directly on the same row. Neither request violates the invariant on its own when viewed from its isolated snapshot.

Three common protection approaches:

1. **Lock an organization parent row.** Any change affecting administrator count must lock that row before checking.
2. **Maintain an authoritative counter.** Update the administrator count conditionally so it never drops below one, in the same transaction as the membership change.
3. **Use Serializable.** Read the condition and write in the same transaction, handle serialization failures, and re-run the entire decision.

The first and second approaches funnel the invariant onto a shared contention point. The third lets the database detect non-serializable schedules and force one transaction to retry.

Merely upgrading from Read Committed to a stable snapshot is insufficient to conclude write skew is eliminated.

## 8. When should Serializable be chosen?

Serializable is worth considering when:

- Decisions depend on aggregates, existence, or sets of rows selected by a predicate.
- It is hard to identify all rows requiring locks before reading.
- Complex read-write dependencies make manual locking protocols error-prone.
- Outcomes must be equivalent to a serial execution order across participating transactions.
- The application can re-execute an aborted transaction without repeating external effects.

Example flow:

```sql
BEGIN;
SET TRANSACTION ISOLATION LEVEL SERIALIZABLE;

SELECT COUNT(*)
FROM organization_member
WHERE tenant_id = :tenantId
  AND organization_id = :organizationId
  AND role_code = 'ADMIN'
  AND active = true;

-- If deactivating the member still keeps at least one admin:
-- UPDATE the exact member within the same transaction.

COMMIT;
```

In the write skew schedule, the database can abort one transaction instead of letting both commit. On retry, the aborted transaction must re-read state; it may then have to reject deactivating the last person.

Not every serializable transaction will succeed after retrying. Retrying can lead to a different business decision, and that is precisely the behavior required to preserve the invariant.

Limitations to keep in mind:

- Decision-making reads must reside inside the same protected transaction.
- All related write paths must use suitable mechanisms; never assume one serializable transaction fixes another write path that ignores all rules.
- Unique constraints, foreign keys, and check constraints should still exist whenever the model can express them.
- Effects in external services are not rolled back with the internal transaction.
- Broad queries and long transactions can increase dependency tracking, contention, and retry rates.

In PostgreSQL, serializable predicate tracking should not be thought of as a simple application lock that immediately blocks all writers. Transactions can progress concurrently and then one aborts when the guarantee cannot be maintained.

## 9. Constraints and optimistic concurrency complement isolation

### 9.1. Uniqueness should be expressed via unique constraints

Error-prone pattern:

```text
SELECT whether business_intent_id already exists
if absent:
    INSERT result
```

Two requests can both see nothing. If the invariant is "one result per intent within the same tenant", express it in the database:

```sql
ALTER TABLE operation_result
ADD CONSTRAINT operation_result_tenant_intent_unique
UNIQUE (tenant_id, business_intent_id);
```

The application must still handle conflicts properly: locate the result within the proper scope, compare commands if required, and check permissions before replaying. Never turn a unique violation into permission to skip checks and re-execute under another ID.

### 9.2. Versions help detect updates based on stale data

Example approval request state transition:

```sql
UPDATE approval_request
SET state = 'APPROVED',
    version = version + 1,
    approved_by = :actorId
WHERE tenant_id = :tenantId
  AND id = :requestId
  AND version = :expectedVersion
  AND state = 'PENDING'
RETURNING id, version;
```

If zero rows are returned, the command did not meet the transition conditions. The application must not treat it as approved or drop the condition to force the update.

The `approved_by` field does not automatically verify the caller is authorized to approve. Authorization, separation of duties, and invariants like "requester cannot self-approve" must be enforced by logic and authoritative data.

Optimistic concurrency on a single row does not automatically protect a multi-row aggregate invariant. If two transactions update two different requests, both individual versions can be valid while still exceeding a shared limit.

### 9.3. Constraints only protect what they actually express

`CHECK (balance >= 0)` protects non-negative balance on that row. It does not prove every recorded debit is accurately reflected in the balance, does not enforce object permissions, and does not prevent duplicate refunds under different identifiers.

Cross-row or cross-table invariants need additional models and mechanisms. Do not assume a standard CHECK can maintain an arbitrary sum over rows in another table.

## 10. Transaction boundaries, permissions, and read data

### 10.1. Decisions must not be read outside the protected scope

Incorrect boundary pattern:

```text
Read limit or state from cache/replica.
Conclude execution is permitted.
Open Serializable transaction.
Write only the result based on the stale conclusion.
```

A transaction cannot protect a read it never performed. Authoritative data participating in a decision must be read or conditionally checked where the effect is applied.

Caches and replicas can serve display views or optimize non-decision steps. If used to authorize spending funds or changing states without a re-verification gate, data lag can become an abuse vector.

### 10.2. A transaction must use the right connection and data source

If reads use one connection and writes use another connection outside the transaction, setting isolation on the write connection does not protect those reads.

When using framework-managed transactions, confirm the real boundary: which operations join the transaction, which open another transaction, and whether data hits the same database. Method names or source-code annotations do not substitute for evidence of runtime behavior.

### 10.3. Concurrently revoked permissions need explicit semantics

Suppose a request checks approval permission while another transaction revokes that permission. Serializable isolation may order the overlapping request as occurring before the revocation. You cannot deduce that "permission must still exist at exact physical commit time" is guaranteed solely by an isolation level name.

If the business requires stricter rules for revocations versus in-flight operations, explicitly define where they are arbitrated. A shared arbitration record, lock, or permission version check at the mutation step can be used, with the revocation path following the same protocol.

In all cases, queries must scope strictly to the permitted tenant and resource. Isolation does not fix using someone else's ID or omitting tenant predicates.

## 11. Retries are part of the isolation choice

When choosing Serializable or locks that can deadlock, design the transaction as a unit that can abort and re-execute.

With PostgreSQL, SQLSTATEs commonly requiring classification include:

| SQLSTATE | Meaning | General handling |
|---|---|---|
| `40001` | Serialization failure | Roll back and consider retrying the entire transaction |
| `40P01` | Deadlock detected | Roll back and consider retrying the entire transaction; review lock ordering |

Do not retry every SQL error. Unique violations, permission errors, invalid data, or business rejections have their own handling.

Pseudocode for a retry loop:

```text
executeCommand(command, authenticatedContext):
    for attempt from 1 to limit:
        open a new transaction with the chosen isolation
        try:
            re-read authoritative data
            re-check required permissions and invariants
            apply all internal changes
            persist result and outbox if needed
            commit
            return committed result
        catch error confirming transaction aborted and retryable:
            roll back, close transaction
            if limit reached: return controlled error
            wait short backoff with jitter outside transaction
        catch other error:
            roll back if needed and propagate error per contract
```

Mandatory points:

- Retry from the beginning, including the reads forming the decision basis.
- Never retry only the final UPDATE based on an old snapshot.
- Each attempt must use a fresh transaction; a failed transaction must not proceed normally.
- Enforce attempt limits, overall deadlines, and monitor abort rates.
- Backoff must not hold old transactions or locks.
- Preserve the business intent identifier so retries never create new commands.

A serialization error can occur during reading, writing, or commit; do not wrap only a single UPDATE statement in a retry block.

### 11.1. Connection loss at commit differs from serialization failure

If the database committed yet the client lost connection before receiving acknowledgment, the outcome may be unknown from the application's side. Never assume it rolled back and recreate the effect with a new intent.

Use business intents, idempotency records, or lookup paths to determine the outcome. Only auto-retry under the same mechanism when the system can recognize and handle an already-committed intent without duplicating effects.

### 11.2. Illustrative JDBC boundary

The Java snippet below illustrates setting isolation and rolling back on the same connection; the retry loop sits outside each attempt:

```java
try (java.sql.Connection connection = dataSource.getConnection()) {
    connection.setTransactionIsolation(
            java.sql.Connection.TRANSACTION_SERIALIZABLE);
    connection.setAutoCommit(false);

    try {
        // All decision reads and writes for this attempt
        // must use this connection or the same actual transaction.
        // Do not perform non-rollbackable network effects here.

        connection.commit();
    } catch (java.sql.SQLException | RuntimeException ex) {
        try {
            connection.rollback();
        } catch (java.sql.SQLException rollbackError) {
            ex.addSuppressed(rollbackError);
        }
        throw ex;
    }
}
```

This is an illustrative skeleton, not a complete executor. When using connection pools or frameworks, connection configuration and state restoration must follow that system's mechanisms. SQLSTATE should be read from the proper database error rather than classifying via mutable message strings.

## 12. External effects do not belong to internal rollback

Dangerous example:

```text
BEGIN Serializable
    check limit
    call payment gateway to capture funds
    write internal result
COMMIT hits serialization failure
```

Database rollback does not undo the already-executed charge. Retrying the transaction can charge a second time. Longer transactions holding locks longer also make contention, timeouts, and uncertainty harder to handle.

A better design direction:

1. Inside the internal transaction, check permissions and invariants, persist the intent or reservation alongside an outbox record.
2. Commit that internal data.
3. A worker dispatches commands from the outbox with a stable identifier.
4. The effect-applying side uses idempotency or an equivalent command-recognition mechanism.
5. Persist outcome states, handle errors, and reconcile when it is unknown whether the effect happened.

Outbox does not automatically yield exactly-once delivery. It can redeliver messages; consumers and final effect appliers still need deduplication.

If an invariant spans multiple databases or services, coordination models such as reservations, sagas, controlled compensation, or a single authoritative decision point are needed. Serializable on one database only protects transactions managed by that database.

## 13. Selection guide by invariant shape

| Problem shape | Potentially suitable choice | Conditions and limitations |
|---|---|---|
| A value must not drop below 0 | Read Committed + conditional UPDATE + CHECK | All write paths must enforce the same invariant |
| One intent has at most one outcome | Unique constraint + conflict handling in transaction | Scope must be accurate; replay needs permissions and command comparison |
| A resource transitions only from expected state or version | Conditional UPDATE or optimistic concurrency | Does not protect multi-resource limits on its own |
| Decision over a known small set of rows | Ordered row locking + short transaction | Lock before deciding; all related write paths must coordinate |
| Sum or existence of a set where rows can be added/removed | Shared arbitration row, authoritative counter, or Serializable | Locking existing rows does not by default lock predicate sets |
| Reporting reads needing a stable snapshot | Repeatable Read may fit depending on goal | Stable snapshot does not equal protecting multi-row write decisions |
| Complex read-write dependencies hard to lock manually | Serializable + full transaction retry | Must keep reads and writes inside the exact protected scope |
| Effects crossing external services | Internal transaction + durable coordination + idempotency | Local isolation does not roll back network effects |

This is an orientation table, not an algorithm for picking levels by endpoint name. The same business domain can change choices when its data model changes.

For example, capping the sum across thousands of reservations can be hard to protect by scanning and locking row sets. Moving the reserved total onto one authoritative budget row may allow conditional updates under Read Committed to suffice. In trade-off, that row becomes a contention hotspot requiring load measurement and consistency with reservation details.

Never shard counters solely to reduce lock contention if doing so leaves no mechanism enforcing the aggregate cap. Storage optimizations must never silently change an invariant from "never exceed" to "may exceed and fix later" unless the business permits it.

## 14. Testing isolation choices with contention schedules

Sequential tests only verify individual operations in isolation. You must construct schedules where multiple requests pass through dangerous decision points together.

| Scenario | Result to verify |
|---|---|
| Two `80` reservations with `100` remaining | Never let both reservations succeed beyond limit |
| Two updates on the same approval version | At most one state transition is accepted |
| Two transactions deactivating the last two admins | At least one admin remains active after commits |
| Two transactions seeing an empty reservation set | Never create limit-violating or duplicate states |
| Two distinct intents targeting the same resource | Invariant holds despite different idempotency keys |
| Same intent across multiple instances | Shared constraint or mechanism prevents duplicate outcomes |
| API holds proper locks while background job writes concurrently | Job also respects invariant; test catches bypass paths |
| Read condition from lagging replica then write on primary | Primary verification gate blocks stale-data decisions |
| Serialization failure at commit | Entire transaction re-runs from initial reads |
| Retry after state already changed | Can reject on business grounds rather than forcing success |
| Two transactions locking accounts in opposite orders | Deadlocks are handled; design enforces consistent lock order |
| Connection lost at commit | Never create a new effect when outcome is unknown |
| Provider accepted command while internal side timed out | Reconcile via stable intent, never blindly charge again |
| Permission revocation racing with effect creation | Behavior matches documented permission-arbitration semantics |
| Lowering limit below currently reserved amount | Constraint or update logic rejects invalid state |
| Canceling a reservation twice concurrently | Does not release limit twice |

One way to organize tests:

```text
1. Seed data right at the invariant boundary.
2. Open independent connections to the exact database type to verify.
3. Use barriers/latches so transactions read together or reach contention points together.
4. Release them, collect commits, aborts, and business outcomes.
5. Re-read committed data via a separate verification connection.
6. Assert invariants and actual effect counts, not just status codes.
```

Never use a single connection across all threads and conclude isolation works. Never substitute the target database with an in-memory store having different locking and snapshot behavior and treat that as sufficient proof.

A test may accept properly retried serialization failures or deadlocks, yet never accept an invalid final state. When benchmarking performance, measure abort rates, retry counts, lock wait times, and tail latency—not just transactions started per second.

## 15. Decision workflow and key takeaways

Before finalizing a choice for an operation, write a brief explanation following this template:

```text
Invariant:
  What must hold true across committed transactions?

Scope:
  What are the participating tenant, resources, datasets, and write paths?

Dangerous schedule:
  Which two requests can each decide validly alone yet fail when combined?

Mechanism:
  Constraint, conditional UPDATE, shared lock, version, or Serializable?

Isolation:
  Is the chosen level sufficient alongside those mechanisms on the target database?

Boundary:
  Do all decision reads and writes lie inside the protected scope?

Failure and recovery:
  How does full transaction retry work? How are unknown commits and external effects handled?

Verification:
  Which contention schedule proves the invariant still holds?
```

A good choice is one explainable via explicit invariants and concrete contention schedules. Read Committed paired with proper conditional updates or locks can protect a rule better than misused Repeatable Read. Serializable helps protect complex decisions, yet only works when the transaction encompasses all decision data and the application handles aborts properly.

Core principle: **atomic does not mean concurrency-safe; a stable snapshot does not mean invariants are preserved**. Choose isolation alongside data modeling, constraints, permissions, and recovery strategies so every permitted schedule produces a valid business outcome.
