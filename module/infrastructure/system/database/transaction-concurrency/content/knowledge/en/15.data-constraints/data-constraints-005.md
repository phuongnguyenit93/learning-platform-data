# Immediate and Deferred Constraint Checking

Data constraints (*database constraints*) help the database enforce rules that data must always satisfy—for example, primary keys must not duplicate, foreign keys must reference existing rows, quantities must not be negative, or business codes must be unique. When an `INSERT`, `UPDATE`, or `DELETE` statement causes data to violate a constraint, the DBMS must determine when to validate and reject the invalid change.

There are two key checking modes:

- **Immediate constraint:** checked during statement execution, typically no later than the end of the statement. If violated, the statement fails immediately and the transaction must handle the error.
- **Deferred constraint:** permitted to be temporarily violated within the current transaction; the DBMS checks it when the transaction commits or when the application explicitly requests an early check.

Deferred constraints are useful when a valid change requires multiple intermediate statements—for instance, swapping two values under a unique constraint or creating mutually referencing records in the same transaction. Even when deferred, the constraint must still be satisfied when the transaction finishes. This is not a mechanism for saving invalid data and fixing it at some arbitrary time after commit.

## 1. Why Does Constraint Check Timing Matter?

Suppose a `seat_assignment` table stores each person's seat position and has a rule that each `seat_no` may appear only once.

| seat_id | seat_no |
|---:|---:|
| 101 | 1 |
| 102 | 2 |

Business logic needs to swap two seats: the person in seat 1 moves to seat 2, and the person in seat 2 moves to seat 1. Both the initial and final states are valid, yet sequential updates can produce a duplicate intermediate state.

```text
Initial state:            Final state:
seat 101 -> position 1    seat 101 -> position 2
seat 102 -> position 2    seat 102 -> position 1

If seat 101 is updated to 2 first:
seat 101 -> position 2
seat 102 -> position 2   <- temporary duplicate
```

With an immediately checked `UNIQUE` constraint, the first statement can fail because position 2 is still used by row 102. One workaround is using a temporary placeholder value to avoid collisions. Another approach, if supported by the DBMS, is declaring the unique constraint deferrable so the DBMS checks the transaction's final state.

The key distinction is between an **intermediate state inside a transaction** and a **state permitted to commit**. Immediate requires validity after every statement; deferred allows certain invalid intermediate states as long as the transaction brings data back to a valid state before commit.

## 2. Immediate Constraints

An immediate constraint is checked when the modifying statement runs. If violated, the DBMS raises an error directly on that statement.

Example:

```sql
CREATE TABLE product (
    product_id BIGINT PRIMARY KEY,
    sku VARCHAR(40) NOT NULL UNIQUE,
    quantity INTEGER NOT NULL CHECK (quantity >= 0)
);
```

The rules in this example include:

- `PRIMARY KEY`: `product_id` must be unique and not `NULL`.
- `NOT NULL`: `sku` and `quantity` must have values.
- `UNIQUE`: two products must not share the same `sku`.
- `CHECK`: `quantity` must not be negative.

If the application runs:

```sql
INSERT INTO product (product_id, sku, quantity)
VALUES (1, 'SKU-001', -5);
```

The `CHECK` constraint detects that `quantity = -5` is invalid and the statement is rejected. The application receives the error right at this operation, rather than waiting until the end of the transaction to discover bad data.

Immediate constraints suit most ordinary rules because data remains valid after every statement. They surface errors close to the statement that caused them, making root-cause analysis and handling simpler.

### Check Timing Is Not Necessarily Per Physical Row

In SQL semantics, immediate generally means the constraint is checked no later than the end of the statement. A statement updating multiple rows may modify several rows within the same statement; the DBMS does not necessarily check and reject after each physical row write. Exact execution details depend on constraint type and product.

Therefore, do not interpret "immediate" as checking every byte at the instant each individual row is written. The main distinction is when validation occurs: end of statement for immediate, versus end of transaction or an explicitly requested check point for deferred.

## 3. Deferred Constraints

A deferred constraint allows a transaction to pass through intermediate states that temporarily do not satisfy the constraint. The DBMS validates it when the transaction commits. If data still violates it at check time, commit fails.

Not every constraint can be deferred. In PostgreSQL, constraints that can be declared `DEFERRABLE` include `UNIQUE`, `PRIMARY KEY`, `FOREIGN KEY`, and `EXCLUDE`. `NOT NULL` and `CHECK` constraints cannot be declared deferrable. Other DBMSs have different capabilities and limitations.

A constraint can be declared in one of two default modes:

- `DEFERRABLE INITIALLY IMMEDIATE`: can be deferred, but by default still checks at each statement.
- `DEFERRABLE INITIALLY DEFERRED`: can be deferred and by default checks only when the transaction ends or when an early check is requested.

If a constraint is not declared `DEFERRABLE`, the application cannot arbitrarily switch it to deferred using `SET CONSTRAINTS` inside a transaction.

## 4. Example: Swapping Two UNIQUE Values in PostgreSQL

Create a table with a deferrable unique constraint:

```sql
CREATE TABLE seat_assignment (
    seat_id BIGINT PRIMARY KEY,
    seat_no INTEGER NOT NULL,
    CONSTRAINT uq_seat_no
        UNIQUE (seat_no)
        DEFERRABLE INITIALLY DEFERRED
);
```

Initial data:

```sql
INSERT INTO seat_assignment (seat_id, seat_no)
VALUES (101, 1), (102, 2);
```

Swap the two positions in one transaction:

```sql
BEGIN;

UPDATE seat_assignment
SET seat_no = CASE seat_no
    WHEN 1 THEN 2
    WHEN 2 THEN 1
END
WHERE seat_no IN (1, 2);

COMMIT;
```

During the transaction, two rows may temporarily hold duplicate `seat_no` values depending on internal update order. Because `uq_seat_no` is declared `INITIALLY DEFERRED`, PostgreSQL checks the constraint at commit. The final state has two distinct values, so the transaction commits successfully.

If a statement or application logic produces a final state where two rows still share the same `seat_no`, `COMMIT` will fail. The application must handle the error and roll back the transaction according to the state reported by the driver/database.

If you do not want the constraint deferred by default, declare `DEFERRABLE INITIALLY IMMEDIATE` and defer it specifically within the transaction:

```sql
BEGIN;

SET CONSTRAINTS uq_seat_no DEFERRED;

UPDATE seat_assignment
SET seat_no = CASE seat_no
    WHEN 1 THEN 2
    WHEN 2 THEN 1
END
WHERE seat_no IN (1, 2);

COMMIT;
```

`SET CONSTRAINTS` applies to the current transaction. After the transaction finishes, the constraint's default mode applies again in subsequent transactions.

## 5. Example: Creating Rows with Mutually Referencing Foreign Keys

Another case is records that must reference one another and cannot be inserted in any order where every foreign key is immediately valid after each statement.

For instance, two employees might manage each other in simulated data or a co-lead relationship. A table with a self-referencing foreign key:

```sql
CREATE TABLE employee (
    employee_id BIGINT PRIMARY KEY,
    manager_id BIGINT,
    CONSTRAINT fk_employee_manager
        FOREIGN KEY (manager_id)
        REFERENCES employee(employee_id)
        DEFERRABLE INITIALLY DEFERRED
);
```

In PostgreSQL, both rows can be created in the same transaction:

```sql
BEGIN;

INSERT INTO employee (employee_id, manager_id)
VALUES (1, 2);

INSERT INTO employee (employee_id, manager_id)
VALUES (2, 1);

COMMIT;
```

After the first `INSERT`, employee 2 does not exist yet. If the foreign key were checked immediately, the first statement would fail. With a deferred foreign key, the DBMS allows the temporarily dangling reference; after the second statement, both rows exist and the referential relationship is valid at commit.

This is an example of a *cyclic reference*. In real data models, evaluate whether cyclic references are truly needed or whether a more manageable design works better, such as inserting rows first with `manager_id = NULL` and updating references afterward.

## 6. Controlling Check Timing with SET CONSTRAINTS

In PostgreSQL, `SET CONSTRAINTS` lets you switch the checking mode of deferrable constraints within the current transaction.

```sql
-- Defer a specific deferrable constraint
SET CONSTRAINTS uq_seat_no DEFERRED;

-- Defer all deferrable constraints in the transaction
SET CONSTRAINTS ALL DEFERRED;

-- Switch back to immediate checking
SET CONSTRAINTS uq_seat_no IMMEDIATE;
```

The two modes mean:

- `DEFERRED`: checked when the transaction commits, unless switched back to immediate earlier.
- `IMMEDIATE`: checked at the end of each subsequent statement. When switching from deferred to immediate, PostgreSQL also immediately checks pending prior changes awaiting validation; if data violates a constraint, the `SET CONSTRAINTS` statement itself fails.

Switching back to immediate can be helpful when the application wants to validate constraints after a group of operations before continuing with the rest of the transaction. If validation fails, the application must handle the transaction error or roll back to an appropriate savepoint.

Only constraints declared `DEFERRABLE` can be toggled with `SET CONSTRAINTS`. Constraint names must match the schema; `ALL` affects only deferrable constraints.

## 7. Comparing Check Timings

| Characteristic | Immediate | Deferred |
|---|---|---|
| Check timing | End of statement | End of transaction or when switched to immediate |
| Intermediate violations allowed? | No, if statement ends in a violating state | Yes, provided it is valid at check time |
| When errors surface | Near the violating statement | Potentially later, typically at commit |
| How declared | Usually the default | Requires a constraint supporting `DEFERRABLE` |
| Suitable scenarios | Standard rules that must hold after every statement | Multi-step operations requiring temporary intermediate states |
| Operational risk | Errors surface early | Errors may surface at commit, far from the offending statement |

Timeline illustration:

```text
IMMEDIATE
BEGIN
  Statement 1 -> check constraint -> error if violated
  Statement 2 -> runs only if transaction remains valid
COMMIT

DEFERRED
BEGIN
  Statement 1 -> may temporarily violate
  Statement 2 -> restores state to valid
  COMMIT -> check constraint
             +-- valid: commit succeeds
             +-- violated: commit fails
```

Deferred changes **when checking happens**, not whether the constraint is enforced. After commit, data must still satisfy the constraint.

## 8. Different Support Across DBMSs

Do not assume syntax and constraint deferral capabilities are identical across all DBMSs.

### PostgreSQL

PostgreSQL supports `DEFERRABLE` on certain constraints such as `UNIQUE`, `PRIMARY KEY`, `FOREIGN KEY`, and `EXCLUDE`. The initial mode can be `INITIALLY IMMEDIATE` or `INITIALLY DEFERRED`; `SET CONSTRAINTS` controls checking within a transaction. `NOT NULL` and `CHECK` cannot be deferred.

### Oracle Database

Oracle supports deferrable constraints with `DEFERRABLE INITIALLY IMMEDIATE` or `DEFERRABLE INITIALLY DEFERRED`, and provides `SET CONSTRAINTS` to control mode inside a transaction. Applicability depends on constraint type and Oracle rules; check version documentation before designing around it.

### MySQL InnoDB

MySQL InnoDB does not support declaring deferrable constraints with `DEFERRABLE`/`INITIALLY DEFERRED` syntax. Foreign key constraints are checked immediately during statements; MySQL also lacks `SET CONSTRAINTS` under this model. If you need to swap unique values or create cyclic dependencies, applications usually must sequence intermediate operations, use a temporary sentinel value, allow temporary `NULL` where the model permits, or redesign the write flow.

Example of swapping two positions without deferred constraints using an unused temporary value:

```sql
START TRANSACTION;

UPDATE seat_assignment SET seat_no = -1 WHERE seat_no = 1;
UPDATE seat_assignment SET seat_no = 1  WHERE seat_no = 2;
UPDATE seat_assignment SET seat_no = 2  WHERE seat_no = -1;

COMMIT;
```

The temporary value must be guaranteed not to collide with valid data, and `CHECK` rules, data types, and application logic must permit it. If no safe temporary value exists, reconsider the data model or ordering representation.

## 9. Deferred Constraints and Correctness Under Concurrent Transactions

Deferring checks does not mean disabling validation during the transaction. The DBMS must still ensure constraints are enforced accurately when multiple transactions concurrently modify related data.

At commit, validating constraints may need to inspect related rows, wait on locks, or detect conflicts with other transactions. A transaction using deferred constraints can still encounter lock waits, deadlocks, or serialization failures depending on the DBMS and operations.

Do not check manually with `SELECT` in the application and assume deferred constraints or constraints in general are unnecessary. Two transactions can read the same valid state and make conflicting decisions that violate rules if proper constraints or coordination are absent. Database constraints are the final safeguard for the rules they express.

Deferred constraints also do not automatically solve every multi-row business invariant. A standard `CHECK` typically inspects a single row and cannot count all rows in a table. If a rule depends on multiple rows, you need an engine-supported specialized constraint, concurrency-safe triggers, guard rows, aggregate counters, or `SERIALIZABLE` isolation.

## 10. Limitations and Considerations When Using Them

- **Not all constraint types are deferrable.** Check DBMS documentation before choosing a design.
- **Non-deferrable constraints cannot be deferred.** Calling `SET CONSTRAINTS` on a non-deferrable constraint raises an error on systems supporting that statement.
- **Errors can surface at COMMIT.** Applications must catch errors around the commit statement as well, not only around `INSERT` or `UPDATE`.
- **Transactions must genuinely span multiple statements.** If the driver or framework enables autocommit, each statement becomes its own transaction and deferred constraints cannot bridge operations together.
- **Keep transactions short.** Deferrability is not a reason to hold transactions open longer; long transactions hold locks and resources longer.
- **Validate early when needed.** Switching a constraint to immediate after a group of operations catches errors before proceeding with the rest of the workflow.
- **Name constraints clearly.** Stable names make references in application code and `SET CONSTRAINTS` statements reliable.
- **Do not confuse deferred with eventual consistency.** Data is never permitted to commit in a state that violates the constraint.

## 11. When to Use Immediate vs. Deferred

### Prefer Immediate for Ordinary Rules

Immediate fits most constraints:

- `NOT NULL` for mandatory fields.
- `CHECK` for single-row value domains, such as `quantity >= 0`.
- `UNIQUE` for identifiers or emails that must remain unique after every statement.
- `FOREIGN KEY` for parent-child relationships created in standard order.

Early checking keeps errors close to the violating operation, reduces error-handling complexity, and keeps intermediate states easy to reason about.

### Use Deferred When a Transaction Requires Multi-Step Transitions

Deferred can be suitable when:

- Swapping two unique values without using temporary sentinel values.
- Creating a set of records with cyclic references in the same transaction.
- A multi-step workflow temporarily breaks a foreign key relationship and restores validity before commit.
- The application wants explicit control over when constraints are validated after a batch of operations.

Before choosing deferred, check whether a simpler approach exists: ordering updates properly, using an atomic update statement, inserting rows first and adding references later, or using a safe temporary value. Deferred is helpful when intermediate states are genuinely required and the DBMS supports it for that constraint type.

## 12. Constraint Error Handling Flow in the Application

With immediate constraints, errors typically happen on the violating statement. With deferred constraints, errors can happen at `COMMIT`. Therefore, the application's error-handling boundary must cover the entire transaction:

```text
BEGIN
  execute INSERT / UPDATE / DELETE statements
  process related business steps
  if needed: SET CONSTRAINTS ... IMMEDIATE for early validation
COMMIT
   |
   +-- success: return result
   |
   +-- constraint error: rollback/close transaction per driver
                         return appropriate business error
```

Do not return success to the user before commit completes. If a transaction fails to commit due to a deferred constraint, none of its changes are persisted. Applications must distinguish constraint errors from network errors where commit outcome is unknown; losing connection right at commit may require idempotency or status queries to determine the outcome.

## 13. Key Points to Remember

- Immediate constraints are checked no later than statement completion; violations surface at the statement.
- Deferred constraints permit temporary intermediate violations and are checked at commit or when switched to immediate.
- Only constraints declared as deferrable can be used with `SET CONSTRAINTS`.
- PostgreSQL supports deferral for types like `UNIQUE`, `PRIMARY KEY`, `FOREIGN KEY`, and `EXCLUDE`; `NOT NULL` and `CHECK` are not deferrable.
- Oracle also supports deferrable constraints, though details depend on constraint type and version.
- MySQL InnoDB does not support `DEFERRABLE`/`SET CONSTRAINTS`; redesign update ordering or use an appropriate temporary value instead.
- Deferred does not allow committing invalid data; constraints are still validated before transaction completion.
- Deferred errors can occur at `COMMIT`, so applications must handle errors at transaction boundaries.
- Deferred changes validation timing—it does not replace locking, concurrency control, or multi-row invariant design.

Use immediate checking by default to catch errors early and keep post-statement state straightforward. Defer constraints only when a multi-step transaction genuinely requires an invalid intermediate state and the DBMS supports it appropriately. Either way, a transaction may commit only when all data constraints are satisfied.
