# Distinguishing SAVEPOINT from True Nested Transactions

When handling a multi-step business operation, we sometimes want to **preserve the result of the main step even if a secondary step fails**. The first instinct is often to create a recovery marker with `SAVEPOINT` or write a helper method annotated with `@Transactional`. However, the term "nested transaction" easily leads to a false assumption: **that the child transaction can `COMMIT` independently while the parent transaction can still `ROLLBACK`**.

In reality, three mechanisms must be distinguished:

1. **`SAVEPOINT`**: a marker to roll back part of the work **within the same transaction**.
2. **True nested transactions in the theoretical model** (*true/closed nested transactions*): a parent transaction owns child transactions with their own lifecycle and scope; a child can "commit" locally, yet that outcome typically **only becomes durable when the parent commits**.
3. **An independent transaction executed inside a nested call**, such as Spring's `REQUIRES_NEW`: suspends the active transaction, opens a **second physical transaction**, and commits or rolls back separately. If the second transaction commits and the outer transaction rolls back, the second transaction's result **still persists**.

These are three ways of structuring work with different consequences for lifecycle, atomicity, data visibility, and error handling. This lesson uses PostgreSQL for SQL examples and Spring for application-layer examples.

## 1. Opening Problem: Main Step Succeeds, Secondary Step Fails

Suppose an order-intake service must:

- **A** — insert the order into `orders` (mandatory);
- **B** — write an optional log row into `audit_entries` (skippable if it fails);
- **C** — return order creation success.

The question to answer is: when B fails, can we discard only B and still commit A?

**Yes**, if B only operates inside the database and we place a `SAVEPOINT` right before B. However, if the requirement is "persistently commit the audit record regardless of whether the order rolls back later," `SAVEPOINT` **cannot satisfy it**. An independent transaction can serve that logging policy, at the cost of accepting that the audit record and the order may not commit together.

To choose correctly, first clarify whether "the secondary step is allowed to fail" means **local failure that still depends on the parent**, or **durable execution independent of the parent**.

## 2. Three Conceptual Axes to Separate

### 2.1 A transaction is not synonymous with a method in code

`BEGIN` opens a physical transaction on a DB connection; `COMMIT` and `ROLLBACK` end that transaction. One Java method calling another Java method does not automatically create a new transaction. Likewise, calling two methods both annotated with `@Transactional` does not necessarily create two physical transactions.

Distinguish:

- **Application code scope**: which method calls which, and where exceptions are caught.
- **Physical transaction scope**: which changes participate together in a single DB `COMMIT` or `ROLLBACK`.
- **Local rollback point**: inside a physical transaction, whether there is a marker allowing partial rollback.

What looks nested in code is not enough to infer that the database transaction system is also nested under the theoretical model.

### 2.2 "Local commit" differs from "durable commit"

In the **closed nested transaction** model, a child transaction signals completion and passes its results and responsibility up to the parent. Those results are still discarded if the parent ultimately rolls back. Thus "child commit" should not be interpreted as independently durable.

With `REQUIRES_NEW`, committing the inner transaction is a **real commit of another physical transaction**. The parent does not own that commit, and a parent rollback cannot automatically undo it.

With `RELEASE SAVEPOINT`, you have not even performed a commit: you merely removed a rollback marker and continued in the original transaction.

### 2.3 Two common meanings of "nested"

Documentation, libraries, and developers sometimes use the word *nested* for different things:

- **Structurally nested**: one call scope sits inside another call scope.
- **Transaction-model nested**: a child transaction is a true node in a transaction tree with a commit dependency on its parent.

In some DBMSs such as PostgreSQL, `SAVEPOINT` is implemented internally via **subtransactions**. That does not turn SQL `SAVEPOINT` into an independent physical transaction capable of permanently committing ahead of its parent. When evaluating a mechanism, prioritize **observable semantics** over class or annotation names.

## 3. What Does `SAVEPOINT` Actually Do?

`SAVEPOINT` marks a state inside **an open transaction**. After that marker:

- `ROLLBACK TO SAVEPOINT name` discards transactional changes belonging to the work after the marker, within the scope of operations that are transactionally rollbackable.
- `RELEASE SAVEPOINT name` removes that marker and merges the work already done into the continuing flow of **the current transaction itself**; it **does not commit** externally.
- The outer transaction's `COMMIT` determines whether the remaining changes become durable.
- The outer transaction's `ROLLBACK` discards changes made **both before and after** the savepoint, including anything already `RELEASE`d.

### 3.1 Lifecycle diagram

```mermaid
flowchart TD
    A["BEGIN transaction T"] --> B["Step A: create order"]
    B --> C["SAVEPOINT s"]
    C --> D["Step B: write audit"]
    D --> E{"Did B succeed?"}
    E -- "No" --> F["ROLLBACK TO SAVEPOINT s"]
    E -- "Yes" --> G["RELEASE SAVEPOINT s"]
    F --> H["Continue remaining steps of T"]
    G --> H
    H --> I{"End T"}
    I -- "COMMIT" --> J["Remaining changes are durable"]
    I -- "ROLLBACK" --> K["Discard all changes of T"]
```

In this diagram, rolling back to `s` lets you **keep A inside the open transaction**, yet A is still not durable until T commits.

### 3.2 PostgreSQL experiment: roll back a secondary step, keep the main step

Run the entire example in **a dedicated test database**. Use fresh tables to avoid affecting real data:

```sql
CREATE TABLE lesson_orders (
    id integer PRIMARY KEY,
    description text NOT NULL
);

CREATE TABLE lesson_audit (
    id integer PRIMARY KEY,
    message text NOT NULL
);

BEGIN;

-- Mandatory work.
INSERT INTO lesson_orders(id, description)
VALUES (1001, 'Create order');

-- Mark right before the optional work.
SAVEPOINT optional_audit;

INSERT INTO lesson_audit(id, message)
VALUES (5001, 'Started processing order 1001');

-- Simulate a business condition requiring the audit part to be discarded.
ROLLBACK TO SAVEPOINT optional_audit;

-- No need to keep this marker once decided.
RELEASE SAVEPOINT optional_audit;

COMMIT;

SELECT * FROM lesson_orders WHERE id = 1001;
-- Order 1001 exists.

SELECT * FROM lesson_audit WHERE id = 5001;
-- Row 5001 does not exist.
```

Explanation:

1. `INSERT lesson_orders` occurred before the savepoint, so it remains in the transaction after `ROLLBACK TO`.
2. `INSERT lesson_audit` occurred after the savepoint, so it is undone.
3. The final `COMMIT` makes order 1001 durable.
4. `RELEASE` after `ROLLBACK TO` merely drops the still-active marker; it does not alter the transaction outcome.

In PostgreSQL, after `ROLLBACK TO SAVEPOINT`, the specified savepoint **still exists** so it can be reused or released; any savepoints created after it are invalidated.

### 3.3 `RELEASE SAVEPOINT` does not replace `COMMIT`

A standalone illustration:

```sql
BEGIN;

INSERT INTO lesson_orders(id, description)
VALUES (1002, 'Order that will roll back');

SAVEPOINT s1;

INSERT INTO lesson_audit(id, message)
VALUES (5002, 'Audit will also roll back');

RELEASE SAVEPOINT s1;

-- Decide to abort the outer transaction:
ROLLBACK;

SELECT * FROM lesson_orders WHERE id = 1002;
SELECT * FROM lesson_audit WHERE id = 5002;
-- Neither row exists.
```

Many people assume `RELEASE s1` is equivalent to "committing a child transaction." Looking only at program structure, it is tempting to describe it that way; however, **in PostgreSQL SQL, RELEASE has no independent commit effect**.

### 3.4 Recovering from statement errors in PostgreSQL

In PostgreSQL, an SQL error inside a transaction usually switches the transaction into an **aborted** state; subsequent SQL statements cannot run normally until you roll back the transaction or roll back to an appropriate savepoint.

Example testing a primary-key violation:

```sql
BEGIN;

SAVEPOINT before_risky_insert;

-- id=1001 already exists from the first example.
INSERT INTO lesson_orders(id, description)
VALUES (1001, 'Order with duplicate key');
-- ERROR: duplicate key value violates unique constraint ...

-- At this point, you cannot keep issuing INSERT/SELECT as if no error occurred.
ROLLBACK TO SAVEPOINT before_risky_insert;

INSERT INTO lesson_audit(id, message)
VALUES (5003, 'Handled duplicate key error');

RELEASE SAVEPOINT before_risky_insert;
COMMIT;
```

The example above uses a duplicate ID intentionally. In an application, error classification is critical: if the error violates an invariant of a **mandatory** step, never automatically perform a local rollback and pretend the business operation succeeded. Savepoints control undo scope; **they do not turn business failures into successes**.

## 4. True Nested Transactions: A Different Model

In transaction-processing theory, a **nested transaction** typically describes a **tree** with a parent transaction and child transactions. Each child transaction can have its own state, abort capability, and commit relationship with the parent. In the traditional **closed nesting** model:

1. Parent T starts.
2. T opens child transaction T1 to perform part of the work.
3. T1 completes and *commits locally*; its results are integrated into T.
4. T can proceed with child T2, let T2 fail, and roll it back locally.
5. **Only when the root parent commits** do valid child results become globally durable.
6. If T rolls back, even T1's "locally committed" work is discarded.

```mermaid
flowchart TD
    T["T — Parent transaction"] --> A["T1 — Child transaction"]
    T --> B["T2 — Child transaction"]
    A --> AC["Local commit of T1"]
    B --> BR["Abort T2"]
    AC --> D["T makes final decision"]
    BR --> D
    D -->|T commits| E["T1 durable"]
    D -->|T rolls back| F["T1 undone"]
```

The diagram emphasizes **commit dependency**: a child cannot override the parent's final rollback decision. Depending on the system implementing nested transactions, child transactions may have their own state management, scheduling, locking, and recovery mechanics; those properties must be verified against that system's documentation.

### 4.1 Important similarities and differences

Similarity: `SAVEPOINT` can **partially mimic the local rollback behavior** of a closed nested transaction: a failed child portion can be discarded while keeping the parent's earlier work, and rolling back the entire parent still discards everything.

Difference: a savepoint is merely **a marker inside an active SQL transaction**. It does not provide an independent child transaction with its own commit boundary, isolation, scheduling, or resources. A true nested transaction model is a **hierarchical transaction structure**, which cannot be inferred merely from the presence of the `SAVEPOINT` keyword.

### 4.2 "Open nested transactions" are a different case

Some **open nesting** models allow a child transaction to publish or commit its own effects earlier than the parent. When the parent fails, the system may have to invoke **compensating actions** or application-level semantic rules to handle the already-exposed results.

This is a specialized model, not the default semantics of `SAVEPOINT`. Nor does it mean every independent transaction invoked from nested functions automatically has compensation logic. If documentation simply says "nested transaction," ask whether it means **closed nesting, open nesting, savepoint, or a new physical transaction**.

### 4.3 Why don't two consecutive `BEGIN` statements create a nested transaction in PostgreSQL?

PostgreSQL does not use a second `BEGIN` to start a second physical transaction inside the first physical transaction on **the same connection**. When already inside a transaction block, issuing `BEGIN` again produces a warning that a transaction is already in progress; it does not open an independent commit scope.

```sql
BEGIN;
-- PostgreSQL already has an open transaction.

BEGIN;
-- WARNING: there is already a transaction in progress

-- For local undo, use SAVEPOINT;
-- for an independent transaction, a separate connection/context is needed.
ROLLBACK;
```

Even though PostgreSQL uses *subtransactions* under the hood for savepoints and PL/pgSQL exception blocks, that is still **not** a general SQL API for permanently committing a child transaction ahead of its parent.

## 5. Independent Transactions in Nested Calls: `REQUIRES_NEW`

Now change the requirement: the system must **persistently write an error audit log even when the order-creation transaction aborts**. This line of thinking points toward a **separate physical transaction**.

Pseudocode:

```text
begin outer transaction T1
    update order

    suspend T1
    begin independent transaction T2
        insert audit event
    commit T2                   <-- independently durable
    resume T1

rollback T1                     <-- T2 is not rolled back with it
```

In terms of call stack, T2 executes inside the function handling T1. Yet at the DB level, T2 is a **different** transaction: it has its own commit point and typically needs another connection. This is the single sharpest distinction from `SAVEPOINT`.

### 5.1 Using two connections to observe independence

Prepare two PostgreSQL sessions A and B connected to a database containing the two sample tables above.

**Session A — outer transaction (T1):**

```sql
BEGIN;

INSERT INTO lesson_orders(id, description)
VALUES (2001, 'Order awaiting commit decision');

-- Do not COMMIT yet; keep session A open.
```

**Session B — independent transaction (T2):**

```sql
BEGIN;

INSERT INTO lesson_audit(id, message)
VALUES (6001, 'Attempt independent audit write');

COMMIT;

SELECT * FROM lesson_orders WHERE id = 2001;
-- Does not see T1's uncommitted order under normal MVCC.
```

**Return to session A:**

```sql
ROLLBACK;
```

**Verify from any session:**

```sql
SELECT * FROM lesson_orders WHERE id = 2001;
-- Not present.

SELECT * FROM lesson_audit WHERE id = 6001;
-- Audit 6001 exists because T2 committed.
```

T2 cannot observe T1's uncommitted changes via a normal SELECT. If T2 needs to insert a record with a foreign key referencing T1's newly inserted uncommitted row, it may have to **wait** for T1 to finish or fail a constraint check after T1 rolls back. Therefore, never use an independent transaction merely to "dodge rollback" when the two transactions' data have inseparable dependencies.

### 5.2 A single comparison table

| Criterion | `SAVEPOINT` inside one transaction | Model closed nested transaction | Independent transaction (`REQUIRES_NEW` style) |
| --- | --- | --- | --- |
| Relationship | Undo marker inside T | T owns child transactions in a tree | T1 pauses; T2 runs independently |
| Commit scope | Only `COMMIT T` commits data | Child commits locally; root commits finally | T2 has its own physical `COMMIT` |
| Parent rolls back after child "finishes" | Discards work before and after savepoint | Discards child results not independently durable | Does not undo T2's committed data |
| Local rollback capability | `ROLLBACK TO savepoint` | Abort/roll back child transaction | `ROLLBACK T2` |
| Sees parent's uncommitted changes | Yes, same transaction | Per the specific nested model's rules | No, different transaction |
| Connection | Still one DB connection/transaction | Implementation-dependent | Usually needs a separate connection while T1 holds its connection |
| Dedicated isolation for child part | No independent isolation level at savepoint | Model- and implementation-dependent | T2 has its own isolation |
| Can deadlock with parent | Savepoint does not create an independent competing transaction with parent | Depends on child management mechanics | Possible if T2 waits on a lock held by T1 |
| Common purpose | Skip optional steps, recover from local SQL errors | Hierarchical work organization with commit coupling | Independent audit, tasks that must finish even if T1 rolls back |

The two "depends on model" cells are deliberate: there is no single universal implementation of true nested transactions across all DBMSs to serve as a baseline.

## 6. Outcome Scenarios: Distinguishing with One Test

Suppose step **A** writes a primary record, step **B** writes a secondary record, and an error can happen during B or after B completes.

| Execution history | SAVEPOINT | Closed nested transaction | REQUIRES_NEW |
| --- | --- | --- | --- |
| A succeeds, B fails, still want to keep A | Roll back to marker before B; commit T | Abort B; commit parent | Roll back T2; T1 can commit |
| A succeeds, B succeeds, then parent rolls back | Both A and B discarded | Both A and B discarded | A discarded; committed B remains |
| B succeeds, outsiders must see B right away while A is uncommitted | Not possible via `RELEASE SAVEPOINT` alone | No, under standard closed nesting | B is visible once T2 commits |
| B needs to read uncommitted changes created by A | Readable inside same transaction | Depends on visibility rules in model | Not readable by normal T2 transaction |
| B only partially rolls back, A continues | Suitable | Suitable under closed nesting | Possible, but switches to independent scope and its own overhead |

If you want **whole A+B** atomicity, you usually do not need a savepoint: put both in one transaction and roll back everything if any mandatory step fails. Savepoints are useful when B is **optional**. Independent transactions are useful when B is **intentionally decoupled from A's commit fate**.

## 7. Using with Spring: Three Propagation Modes Commonly Confused

In Spring, `@Transactional` expresses how a method connects to an existing transaction. Even when method calls are nested in Java, the following three propagation modes produce very different behaviors:

| Propagation | When an outer transaction already exists | Consequence |
| --- | --- | --- |
| `REQUIRED` (default) | Joins the same physical transaction | Creates no savepoint or separate commit; if marked rollback-only, everything may roll back |
| `NESTED` | Creates a nested scope via savepoint **if transaction manager/driver supports it** | Rolling back inner scope can preserve outer; final commit depends on outer transaction |
| `REQUIRES_NEW` | Suspends outer transaction and opens an independent physical transaction | Inner commit persists even if outer rolls back |

### 7.1 Spring `NESTED` example — secondary failure handled locally

Using two separate Spring beans so proxy-based calls trigger transaction advice:

```java
@Service
public class OrderService {
    private final OptionalAuditService auditService;
    private final OrderRepository orderRepository;

    public OrderService(
        OptionalAuditService auditService,
        OrderRepository orderRepository
    ) {
        this.auditService = auditService;
        this.orderRepository = orderRepository;
    }

    @Transactional
    public void createOrder(long id) {
        orderRepository.insert(id);

        try {
            auditService.writeOptionalAudit(id);
        } catch (RuntimeException auditFailure) {
            // Business rules define this audit as optional.
            // Inner scope rolled back; outer continues.
        }

        // Only if outer commits successfully is the order durable.
    }
}

@Service
public class OptionalAuditService {
    private final AuditRepository auditRepository;

    public OptionalAuditService(AuditRepository auditRepository) {
        this.auditRepository = auditRepository;
    }

    @Transactional(propagation = Propagation.NESTED)
    public void writeOptionalAudit(long orderId) {
        auditRepository.insert(orderId);
        // May throw RuntimeException to trigger rollback
        // of the nested scope.
    }
}
```

Expected semantics in a configuration supporting `NESTED`:

1. Outer inserts order inside T.
2. Spring creates a savepoint before running inner.
3. Inner fails -> Spring rolls back to the savepoint as the exception exits the inner method.
4. Outer catches the exception, continues, and can commit the order.
5. If outer later rolls back, the order is also discarded.

**Support conditions:** `NESTED` typically works with JDBC transaction managers supporting savepoints, such as `DataSourceTransactionManager` with a compatible driver. Never assume every JPA, JTA, or transaction manager setup supports nested transactions. With JPA/Hibernate, JDBC savepoint operations can fall out of sync with entity state held in the persistence context; verify how your mapping and transaction manager behave.

**Self-invocation trap:** if `createOrder()` calls a `@Transactional(NESTED)` method **on the same object** via `this.writeOptionalAudit()` in standard Spring proxy mode, the call can bypass the proxy, so nested propagation **is not applied**. The example uses separate beans to avoid that pitfall.

### 7.2 `REQUIRES_NEW` example — audit record persists even if outer rolls back

Replace the inner bean with:

```java
@Service
public class IndependentAuditService {
    private final AuditRepository auditRepository;

    public IndependentAuditService(AuditRepository auditRepository) {
        this.auditRepository = auditRepository;
    }

    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public void writeDurableAttempt(long orderId) {
        auditRepository.insertAttempt(orderId);
    }
}
```

When outer calls `writeDurableAttempt()` through the proxy and inner commits successfully, the audit row is committed in T2. If outer later throws an exception and rolls back T1, T2's audit row remains.

Choose audit semantics with **accurate business meaning**: "attempted to create order" can be logged independently; however, "order created successfully" should only be published once the order-creation transaction commits. If an inner audit writes "succeeded" before outer commits, the log may record an event that never actually happened.

### 7.3 Common failure cases with propagation

- **`REQUIRED`:** inner throws an error causing the transaction to be marked rollback-only; outer catches the exception and tries to commit anyway, resulting in `UnexpectedRollbackException`. Catching an exception does not clear the rollback-only flag.
- **`NESTED`:** inner rolling back to a savepoint usually lets outer continue if handled properly and supported by the manager; if an exception escapes outer, outer still rolls back.
- **`REQUIRES_NEW`:** outer continues only if inner's exception is handled appropriately; an inner rollback **does not automatically force** outer to roll back, yet an uncaught exception propagating out can still trigger outer rollback per rollback rules.
- **Connection pool:** if outer holds a connection while inner needs another, a small pool can cause blocking, connection starvation, and even resource deadlocks when many concurrent requests invoke `REQUIRES_NEW`.
- **Uncommitted data:** an independent inner transaction cannot see an order just inserted by outer. If inner tries to insert a foreign-key row referencing that order, it may block on locks or fail constraints.

Therefore, annotations are **the starting point for verifying configuration**, not complete proof of physical transaction boundaries.

## 8. Nested Savepoints and Rollback Behavior

In PostgreSQL, savepoints can be layered multiple levels deep while still belonging to one transaction:

```sql
BEGIN;

INSERT INTO lesson_orders(id, description)
VALUES (3001, 'A');

SAVEPOINT s1;

INSERT INTO lesson_audit(id, message)
VALUES (7001, 'B');

SAVEPOINT s2;

INSERT INTO lesson_audit(id, message)
VALUES (7002, 'C');

ROLLBACK TO SAVEPOINT s2;
-- Discards C; B and A remain in the transaction.

RELEASE SAVEPOINT s2;

ROLLBACK TO SAVEPOINT s1;
-- Discards B; A remains in the transaction.

RELEASE SAVEPOINT s1;

COMMIT;
-- Result: A exists; B and C do not exist.
```

This pattern has **nested rollback markers**, yet still never creates physical transactions with independent commits.

In PostgreSQL:

- Rolling back to a savepoint invalidates any savepoints created after it, while the target savepoint itself remains usable.
- Releasing a savepoint destroys that marker (and any inner nested savepoints if still present); afterward you cannot `ROLLBACK TO` the released marker.
- You can reuse the same savepoint name; PostgreSQL retains shadowed older markers, so choose distinct names to avoid confusion.
- Savepoints must run **inside a transaction block**. After the outer transaction commits or rolls back, earlier savepoints cease to exist.

When checking ordering, sketch it on a timeline:

```text
BEGIN T
  ├─ A
  ├─ SAVEPOINT s1
  │    ├─ B
  │    ├─ SAVEPOINT s2
  │    │    └─ C
  │    └─ ROLLBACK TO s2     => C discarded
  └─ ROLLBACK TO s1          => B discarded
COMMIT T                     => only A is durable
```

## 9. Practical Limitations of `SAVEPOINT`

### 9.1 Cannot "separately commit" part of the data

Common mistake:

```text
BEGIN
    update required data
    SAVEPOINT s
    insert audit
    RELEASE s          # mistakenly thought audit was committed
    ... error ...
ROLLBACK              # audit is actually lost too
```

If the audit must survive, an independent transaction may fit **when business guarantees allow it**. If the audit must accurately reflect the committed order state, write the audit in the same transaction or use a transactional outbox rather than committing early and hoping the parent succeeds.

### 9.2 No new isolation level

A savepoint does not create a separate snapshot or isolation level; work after the savepoint remains in the current transaction under its isolation level. For example, under `READ COMMITTED`, statements can observe newly committed data between executions. Creating a savepoint **does not prevent race conditions**, nor does it replace locks, constraints, or atomic update designs.

### 9.3 Locks and resources are not equivalent to an independent transaction

After `ROLLBACK TO SAVEPOINT`, PostgreSQL may release locks acquired **after that marker** within the rolled-back work; locks acquired before the marker remain held for the outer transaction's lifetime. For other DBMSs—especially InnoDB locking details—do not assume identical behavior. Keep in mind that local rollback does not end the outer transaction and does not automatically release every resource held by the transaction.

`RELEASE SAVEPOINT` likewise does not release the transaction's locks: the outer transaction continues running.

### 9.4 Does not undo effects outside the transaction

Example:

```text
BEGIN
  SAVEPOINT s
  UPDATE accounts ...
  sendEmail("Transfer succeeded")
  ROLLBACK TO s
COMMIT
```

The DB update may be discarded, **the sent email cannot**. Similarly, HTTP API calls, file writes, external cache updates, queue messages, or push notifications do not automatically roll back with a savepoint. Certain DB behaviors are also not undone as learners might expect; for example, PostgreSQL sequence `nextval()` does not return allocated numbers when a transaction rolls back.

If events must be published only when business state commits, consider a transactional outbox (write business changes and outbox rows in the same transaction, publish after commit, handle duplicate events idempotently on consumers).

### 9.5 Not a tool for ignoring arbitrary errors

When savepoints are used to "catch an error and continue," verify that the error is genuinely **optional**. If the error pertains to mandatory data, local rollback can leave committed state that violates business rules. Security/authorization checks, balances, inventory, and constrained data must normally never be treated as optional just because a savepoint exists.

## 10. Choosing Based on Atomicity and Lifecycle Requirements

Apply this decision sequence.

**Step 1 — State the desired durability rule in one sentence.** For example:

- "If the order rolls back, the audit saying **the order was created** must also disappear."
- "If order creation rolls back, I still need to record that **a processing attempt occurred**."
- "If recommendation analysis fails, still create the order successfully."

**Step 2 — Identify data dependencies.** Does the secondary part need to read or reference uncommitted changes from the primary part? If yes, an independent transaction is usually disadvantageous and can cause lock waits or foreign-key errors.

**Step 3 — Choose the matching mechanism.**

| Need | Typically appropriate approach | Reason |
| --- | --- | --- |
| All steps must succeed or fail together | A single standard transaction | Preserves atomicity for the whole business operation |
| Purely DB secondary step can fail, yet final commit still depends on parent | `SAVEPOINT` / savepoint-based nested scope | Allows local rollback |
| Secondary step must survive even if main transaction rolls back | Independent physical transaction | Has its own commit |
| Need true hierarchical transaction model where child commits locally and parent decides finally | System supporting closed nested transactions | Savepoints can partially emulate it without guaranteeing full model semantics |
| Need to record events reflecting committed state and deliver reliably | Main transaction + outbox | Prevents emitting events before data commits |
| Need to interact with external systems and recover via compensation | Workflow/Saga with explicit compensation | Savepoint cannot roll back external systems |

**Step 4 — Verify configuration.** For frameworks, verify transaction manager and driver type, proxy call paths, active transactions, and rollback policies. For DBMSs, verify SAVEPOINT, DDL, lock, isolation, and error semantics.

**Step 5 — Test the case where the parent rolls back after the child succeeds.** This is the quickest way to tell "same-transaction scope" apart from "independent transaction" when inspecting final outcomes.

## 11. Hands-On Practice: Prove the Differences Yourself

The exercises below reuse `lesson_orders` and `lesson_audit`; use fresh IDs for each scenario or reset your test environment between runs.

### Exercise 1 — Local rollback with parent commit

Execute:

1. `BEGIN`.
2. Insert order 4001.
3. `SAVEPOINT s`.
4. Insert audit 8001.
5. `ROLLBACK TO s`; `RELEASE s`.
6. `COMMIT`.

**Prediction:** order 4001 exists; audit 8001 does not. Explain why this differs from a full rollback.

### Exercise 2 — Release then parent rollback

Execute:

1. `BEGIN`.
2. Insert order 4002.
3. `SAVEPOINT s`; insert audit 8002.
4. `RELEASE s`.
5. `ROLLBACK`.

**Prediction:** neither order 4002 nor audit 8002 exists. State clearly what `RELEASE` did and did not do.

### Exercise 3 — Independent transaction commits first, parent rolls back later

Open two connections. A inserts order 4003 without committing. B inserts audit 8003 and commits. Then A rolls back.

**Prediction:** order does not exist; audit exists. Explain why this is not a `SAVEPOINT` of A.

### Exercise 4 — Wrong choice produces meaningless results

Inside an uncommitted outer transaction creating order 4004, call `REQUIRES_NEW` to write an audit "order 4004 created successfully," then let outer roll back.

**Explanation:** the audit persists with false information about the final state. Propose replacing it with an "attempted to create" audit or writing an `OrderCreated` event to an outbox **in the same transaction as the order** so the event exists only when the order commits.

### Exercise 5 — Error scope in Spring

Compare three inner methods all throwing a runtime exception under `REQUIRED`, `NESTED`, and `REQUIRES_NEW`. Outer catches the exception and tries to commit.

**Answer must state conditions:** under `REQUIRED`, rollback-only can cause outer commit to fail; under supported `NESTED`, inner rolls back to the savepoint and outer can commit; under `REQUIRES_NEW`, inner rolls back its own transaction and outer can commit if the exception is handled, though it uses separate transaction resources.

## 12. Self-Check Questions

**1. Can you `COMMIT` a single savepoint on its own?**

No. `RELEASE SAVEPOINT` does not commit independently; durability belongs to the outer transaction.

**2. If you `RELEASE SAVEPOINT` and then the parent rolls back, does data after the savepoint remain?**

No, because those changes still belong to the parent transaction.

**3. Are closed nested transactions and `SAVEPOINT` completely identical?**

No. Savepoints resemble local rollback behavior and parent-commit dependency, but do not provide a child transaction structure with independent execution semantics, isolation, or resources.

**4. Why is `REQUIRES_NEW` often mistakenly called a "true nested transaction"?**

Because the inner method call sits inside the outer method, yet at the DB level it starts an **independent** transaction. Commit independence distinguishes it from a closed nested transaction.

**5. Does isolation level change when creating a savepoint?**

No. A savepoint does not create a new transaction isolation level.

**6. If an SQL error puts a PostgreSQL transaction into the aborted state, can `RELEASE SAVEPOINT` let you continue right away?**

No. You must first roll back to a valid savepoint; only then can subsequent SQL statements execute in the transaction.

**7. Can an independent transaction T2 read a row T1 just inserted but has not committed?**

Not via normal queries in PostgreSQL. If T2's design depends on that row, re-evaluate the transaction boundary.

**8. When should you use a savepoint instead of splitting into a separate transaction?**

When you need local rollback of an optional step while still wanting all retained changes to become durable **only together with the outer transaction's commit**.

---

## Conclusion

To understand the transaction lifecycle properly, ask **"Who decides the durable commit?"**:

- With **`SAVEPOINT`**, only **the outer transaction** does; `ROLLBACK TO` is a partial rollback, and `RELEASE` only removes the marker.
- With **true closed nested transactions**, children can finish and commit locally, yet **the root parent** still decides final durability.
- With **independent transactions (`REQUIRES_NEW`)**, **each physical transaction** has its own commit/rollback; committed inner results are not automatically undone by the outer transaction.

Distinguishing these three mechanisms helps you choose the right atomicity scope and avoid false assumptions about auditing, error handling, locking, data visibility, and framework behavior when a multi-step business operation reaches `COMMIT` or `ROLLBACK`.
