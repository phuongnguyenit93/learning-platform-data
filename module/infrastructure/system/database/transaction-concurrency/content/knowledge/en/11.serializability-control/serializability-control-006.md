# How Does a Serialization Failure Differ from a Business Constraint Violation?

When multiple transactions run concurrently, the database may reject a transaction because it conflicts with the execution schedule of another transaction. An application can also have an operation rejected by the database because the new data violates an integrity rule. Both cases are often lumped together as a "transaction error", yet they have different root causes and recovery paths.

A **serialization failure** occurs when the database cannot accept a transaction's outcome under the active isolation guarantee. The transaction typically must be re-executed from the beginning with a fresh snapshot and new decisions.

A **business constraint violation** occurs when the state the application attempts to write fails to satisfy a rule—such as email uniqueness, non-negative quantities, or an order referencing an existing customer. Retrying the operation unchanged generally will not make that condition valid.

One more layer should be distinguished: business constraints can be checked in the application, declared as constraints in the database, or protected via transactions/isolation. The same rule may be enforced across multiple layers, and errors arising at each layer do not necessarily share the same error code.

## 1. What Is a Serialization Failure?

An execution schedule is called serializable if the outcome of concurrent transactions is equivalent to some sequential execution order. When using SERIALIZABLE or an isolation mode with corresponding conflict detection, the database tracks read/write relationships to prevent schedules that produce outcomes unexplainable by any valid serial order.

If a transaction is detected to risk producing a non-serializable outcome, the database can abort that transaction and return a serialization failure. The application must restart the transaction to read the fresh state and recompute its decisions.

### Example: At Least One Person Must Always Be On Call

Suppose two doctors, A and B, are on call. The business rule requires at least one person to always be on call. Two concurrent transactions each attempt to take one doctor off call:

~~~text
Transaction T1                         Transaction T2
----------------                         ----------------
BEGIN                                   BEGIN
Read: A and B are both on call          Read: A and B are both on call
Check: B is still on call               Check: A is still on call
Update A = OFF                          Update B = OFF
COMMIT?                                 COMMIT?
~~~

Each transaction updates a different row. If both commit based on the initial snapshot, the system can end up with no doctor on call.

At the SERIALIZABLE isolation level, the database can detect the read/write dependency between the two transactions and abort one of them. The aborted transaction receives a serialization failure. After re-running the entire transaction, it reads the new state: only one person remains on call. At that point, the business condition prevents taking the remaining person off call.

The flow can unfold as follows:

~~~text
Initial execution
    |
    +-- T1 and T2 both read the state with two people on call
    |
    +-- T1 turns off A, T2 turns off B
    |
    +-- Database detects schedule risks being non-serializable
    |
    +-- Aborts one transaction: serialization failure
                    |
                    v
Retry entire aborted transaction
    |
    +-- Re-read: only one person remains on call
    |
    +-- Check rule: cannot take the last person off call
    |
    +-- Reject request per business rules
~~~

This example illustrates two types of outcomes occurring back to back:

1. A serialization failure is the reason the database asks the transaction to retry.
2. After retrying, the application may discover that the request is no longer valid under business rules.

A serialization failure does not mean the user submitted an invalid request. At the time the transaction initially read data, the request may have been completely valid. The conflict arose solely because other transactions modified data concurrently.

## 2. What Is a Business Constraint Violation?

Business constraints describe states that the system does not accept. Some rules can be declared directly in the database as integrity constraints:

- **NOT NULL:** a column must have a value.
- **UNIQUE:** a value or combination of values must be unique.
- **PRIMARY KEY:** record identifier must be unique and non-null.
- **FOREIGN KEY:** a referenced value must point to a valid record per relational rules.
- **CHECK:** a value must satisfy an expression, such as a non-negative quantity.
- **EXCLUSION:** certain value combinations must not conflict according to declared operators and ranges; PostgreSQL supports this constraint type.

For example, the system disallows negative inventory quantities:

~~~sql
CREATE TABLE inventory (
    product_id BIGINT PRIMARY KEY,
    available_quantity INTEGER NOT NULL,
    CONSTRAINT ck_inventory_non_negative
        CHECK (available_quantity >= 0)
);
~~~

If the application tries to write a negative quantity:

~~~sql
UPDATE inventory
SET available_quantity = -1
WHERE product_id = 42;
~~~

The database rejects the change because it violates the CHECK constraint. Re-running the same statement with the same data will still fail. The application must fix the value or handle the request according to business rules.

Another example is email uniqueness:

~~~sql
CREATE TABLE users (
    user_id BIGINT PRIMARY KEY,
    email VARCHAR(255) NOT NULL,
    CONSTRAINT uq_users_email UNIQUE (email)
);
~~~

If an account already uses that email address, a subsequent registration attempt may be rejected due to a UNIQUE constraint violation.

Not every business rule can or should be expressed as a simple constraint. Some rules are checked in the application layer, while others require triggers, stored procedures, exclusion constraints, serializable transactions, or an appropriate data model. What matters is identifying where the rule is enforced and which layer is responsible for responding to the user.

## 3. Comparing the Two Error Types

| Aspect | Serialization Failure | Business Constraint Violation |
|---|---|---|
| Cause | Concurrent operations create dependencies or a schedule unacceptable under the current isolation | State or operation fails to satisfy an integrity/business rule |
| Detected by | Database concurrency control mechanism | Database constraint or business validation logic |
| Meaning | This transaction must be re-executed to compute against the fresh state | Request or data must be fixed, or the application must handle the rule conflict |
| Retryability | Typically retry the entire transaction | Retrying unchanged is usually pointless |
| Input data | May be valid initially but conflicts with concurrent changes | May be invalid or no longer valid against current state |
| Error scope | Typically causes transaction abort | May fail a statement; transaction needs rollback or recovery depending on engine |
| Response handling | Bounded retry; if retries are exhausted, report a transient error | Return an appropriate business error, e.g. email already exists or insufficient balance |
| Example | Two transactions modify different rows from snapshots, breaking an invariant | Duplicate email INSERT, negative quantity CHECK, missing FOREIGN KEY target |

The most important distinction is: **a serialization failure requires recomputing the transaction on a fresh state; a constraint violation requires handling an invalid state or business conflict.**

## 4. How Do Error Codes Help Distinguish Them?

Each DBMS has its own error codes and reporting conventions. Do not rely solely on generic framework exception names such as SQLException, DataAccessException, or TransactionException to decide whether to retry.

### PostgreSQL and SQLSTATE

PostgreSQL provides SQLSTATE codes to classify errors. Common codes include:

| SQLSTATE | Name / Meaning | Category |
|---|---|---|
| 40001 | serialization_failure | Serialization error |
| 40P01 | deadlock_detected | Deadlock, transaction aborted |
| 23502 | not_null_violation | NOT NULL violation |
| 23503 | foreign_key_violation | FOREIGN KEY violation |
| 23505 | unique_violation | UNIQUE violation |
| 23514 | check_violation | CHECK violation |
| 23P01 | exclusion_violation | EXCLUSION violation |

Codes starting with 23xxx belong to the integrity constraint violation class. Code 40001 belongs to transaction rollback and is typically handled by retrying the transaction. Deadlock 40P01 also fails the transaction and can often be retried, though its cause is a lock-wait cycle rather than a serialization anomaly.

### Common Codes Across Other Products

| Database | Common Concurrency Errors | Common Constraint Violations |
|---|---|---|
| PostgreSQL | 40001 serialization failure; 40P01 deadlock detected | 23505 unique; 23503 foreign key; 23514 check |
| MySQL/InnoDB | Error 1213 deadlock; error 1205 lock wait timeout | Error 1062 duplicate key; error 1452 foreign key; error 3819 check constraint on supported versions |
| SQL Server | Error 1205 deadlock victim; error 3960 snapshot isolation update conflict | Error 2627/2601 duplicate key; error 547 typically relates to CHECK or FOREIGN KEY |
| Oracle | ORA-08177 cannot serialize access for this transaction | ORA-00001 unique; ORA-02290 check; ORA-02291/02292 foreign key |

This table provides common examples only. Exact error codes, names, and retry behavior depend on version, driver, isolation level, and how the application executes transactions.

### Why Not Classify by Exception Name Alone?

Frameworks can wrap multiple database errors into the same exception class. For example, a generic integrity exception class may contain unique, foreign key, or check constraint errors. A concurrency error may also be wrapped into different exceptions depending on the driver.

When handling errors in the persistence layer, extract structured information:

- SQLSTATE or vendor error code.
- Constraint name if provided by the database.
- Type of operation being executed.
- Isolation level and transaction context.
- Whether the error occurred on a statement or at COMMIT.

Never assume that every error raised inside a transaction is retryable.

## 5. Serialization Failures Require Retrying the Entire Transaction

When the database reports a serialization failure, the old transaction has been aborted or cannot continue under the engine's rules. The application must start a new transaction, re-read the data, and re-execute the entire business decision.

Do not retry only the final failed statement. Earlier SELECT statements may have read an old snapshot. Repeating only the UPDATE or INSERT means the application still acts on decisions computed from a state that is no longer valid.

Example:

~~~text
Wrong:
    BEGIN
    SELECT balance
    Compute allowed withdrawal amount
    UPDATE balance       -> serialization failure
    Retry UPDATE only    -> still uses stale SELECT result

Right:
    New BEGIN
    New SELECT balance
    Re-check conditions
    Recompute amount
    UPDATE
    COMMIT
~~~

### Retry Procedure

A retry strategy should have the following properties:

1. Retry only errors identified as transient or resolvable by a new transaction.
2. Roll back or close the old transaction as required by the driver/framework.
3. Open a new transaction and re-read all required data.
4. Re-evaluate business conditions; do not reuse decisions based on an old snapshot.
5. Limit retry attempts to avoid infinite request loops.
6. Use backoff and jitter so competing transactions do not immediately collide again at the same instant.
7. If attempts are exhausted, return an appropriate transient error and emit logs/metrics for monitoring.

Pseudocode:

~~~text
for attempt in 1..MAX_ATTEMPTS:
    try:
        BEGIN NEW TRANSACTION

        read current state
        validate business conditions
        calculate changes
        write changes

        COMMIT
        return success

    catch serialization_failure:
        ROLLBACK
        if attempt == MAX_ATTEMPTS:
            return temporary_conflict
        wait with bounded backoff and jitter

    catch business_constraint_violation:
        ROLLBACK
        return mapped_business_error
~~~

For example, when PostgreSQL returns SQLSTATE 40001, the application can retry the entire transaction. For deadlock 40P01, some applications also retry under a similar policy because the database picked a transaction as a victim. However, deadlocks and serialization failures should be logged separately to investigate root causes.

### Do Not Blindly Retry External Side Effects

If a transaction sends emails, charges money, or calls HTTP APIs, retrying the entire function may repeat side effects multiple times. Operations outside the database do not automatically roll back with the transaction.

A safer approach is recording the intent to emit an event into a Transactional Outbox within the database transaction. A worker processes the event after commit and uses an idempotency key when calling external services. Thus, retrying the database transaction does not directly repeat external actions.

## 6. Constraint Violations Must Be Mapped to Business Outcomes

When the database rejects an operation because of a constraint, the application must identify which rule was violated and return an appropriate result.

Account registration example:

~~~sql
INSERT INTO users (user_id, email)
VALUES (1001, 'alice@example.com');
~~~

If the email already exists, PostgreSQL may return SQLSTATE 23505. The application can map this error to a response:

~~~text
EMAIL_ALREADY_REGISTERED
This email is already in use.
~~~

For other constraints:

| Constraint | Example | Potentially Suitable Business Handling |
|---|---|---|
| UNIQUE | Email or order code already exists | Report resource already exists; optionally query existing record if business rules allow |
| CHECK | Negative quantity or end date before start date | Reject data and ask to correct values |
| FOREIGN KEY | Creating order line with non-existent order_id | Verify referenced resource and its status |
| NOT NULL | Missing required field | Report incomplete input data |
| EXCLUSION | Two room bookings overlap in time range | Report time slot is no longer available |

Applications should inspect the specific constraint name or error code to map accurately. Do not turn every integrity error into a generic message like "invalid data", as that loses information needed for handling and user support.

Some constraints can be declared DEFERRABLE and checked only at the end of a transaction, typically at COMMIT or when the application requests early checking. Therefore, a constraint error does not necessarily appear immediately on the INSERT or UPDATE statement that created the violating state.

## 7. UNIQUE Violations Under Contention Are Still Constraint Violations

A common source of confusion is two concurrent requests registering the same email.

~~~text
Request A                         Request B
---------                         ---------
Check email does not exist        Check email does not exist
INSERT email                      INSERT email
COMMIT                            INSERT may have to wait
                                  After A commits:
                                  UNIQUE violation
~~~

Both requests can pass the application-layer check because they both read before the record is created. However, the UNIQUE constraint in the database enforces uniqueness at write time. One request succeeds; the other is rejected.

Request B's error is a constraint violation, not necessarily a serialization failure. The application can map it to EMAIL_ALREADY_REGISTERED or re-query the existing record to handle according to business policy.

This shows that pre-checking with SELECT cannot replace a constraint:

~~~sql
-- Pre-checking alone is not enough to guarantee uniqueness.
SELECT 1
FROM users
WHERE email = 'alice@example.com';

-- A UNIQUE constraint is still needed under concurrent INSERTs.
INSERT INTO users (user_id, email)
VALUES (1002, 'alice@example.com');
~~~

If the business supports repeated requests sharing the same idempotency key, the application can look up the already-created result and return it. However, do not treat every duplicate key as a valid retry request: two different users may genuinely be competing for the same email.

## 8. One Business Rule Can Be Protected by Multiple Mechanisms

The same rule can be enforced across multiple layers:

- **Application validation:** provides fast feedback and user-friendly messages.
- **Database constraints:** serve as the final line of defense for persisted data, even under concurrent requests or when another write path bypasses validation.
- **Isolation and locking:** protect rules that depend on read state and concurrent modifications.
- **Business workflows:** handle intermediate states, retries, cancellations, or compensations when rules span multiple services.

For example, a non-negative inventory quantity rule can be protected with a CHECK constraint:

~~~sql
ALTER TABLE inventory
ADD CONSTRAINT ck_inventory_non_negative
CHECK (available_quantity >= 0);
~~~

A conditional update statement reduces contention and expresses intent clearly:

~~~sql
UPDATE inventory
SET available_quantity = available_quantity - 1
WHERE product_id = 42
  AND available_quantity > 0;
~~~

The application checks the updated row count. If zero rows were updated, the product may be out of stock or nonexistent. If another write path attempts to set a negative quantity, the CHECK constraint still protects the data.

For a multi-row rule—such as always having at least one doctor on call—a row-level CHECK constraint is insufficient to protect the global invariant. The application may need SERIALIZABLE, locking a shared coordinator row, an appropriate trigger, or a data model change that represents the invariant in a place the database can enforce.

If the database detects a serialization conflict, the transaction is retried. If after re-reading state the request still violates the business rule, the application returns a business error. The two protection layers solve two different problems.

## 9. Distinguishing from Deadlocks, Lock Timeouts, and Optimistic Locking

Not every error that causes a transaction to fail is a serialization failure or a constraint violation.

| Error Type | Meaning | Common Handling |
|---|---|---|
| Serialization failure | Read/write schedule cannot be accepted under isolation guarantee | Retry entire transaction with a fresh snapshot |
| Deadlock | Transactions form a lock-wait cycle; engine picks one transaction as victim | Investigate lock acquisition order; bounded retry of aborted transaction |
| Lock timeout | Transaction waited for a lock longer than allowed | Investigate blocker and lock duration; retry per policy |
| Optimistic locking conflict | Versioned UPDATE affects zero rows because version changed | Re-read, merge changes, or report update conflict |
| Constraint violation | Value or data relationship violates a constraint | Map to business error, fix data, or handle existing resource |

Optimistic locking example:

~~~sql
UPDATE documents
SET title = 'New title',
    version = version + 1
WHERE document_id = 42
  AND version = 7;
~~~

If zero rows are updated, the version may have changed. This is typically an update conflict detected by the application via the affected row count. It does not automatically mean SQLSTATE 40001 or a constraint violation.

Similarly, a deadlock is a type of transaction abort caused by lock-wait ordering. Some databases classify it under transaction rollback, yet its cause and investigation steps differ from a serialization anomaly.

## 10. Common Anti-Patterns

**Retrying every exception raised inside a transaction.**

This can loop infinitely on UNIQUE or CHECK constraints while masking data bugs. Retry only error codes identified as recoverable by a new transaction.

**Retrying only the last SQL statement.**

A serialization failure can invalidate decisions made from earlier reads. You must re-run the entire transaction unit.

**Catching constraint errors and ignoring them.**

If the application swallows the error and returns success, business state may become inconsistent. Identify the constraint and return an appropriate result.

**Using application-layer validation alone.**

Two concurrent requests can both pass validation. Database constraints remain necessary to protect integrity at write time.

**Treating timeouts as serialization failures.**

A timeout indicates an operation waited too long. It does not mean the schedule is non-serializable. Read the exact error code and root cause.

**Turning every error into HTTP 500.**

Some errors map to conflict or validation responses. A serialization failure after exhausting retries may be a transient error asking the client to try again later. The exact HTTP status depends on the API contract, but do not erase the distinction between data errors and concurrency errors.

## 11. Application Classification and Handling Flow

When a transaction fails, it can be classified in the following sequence:

1. Extract SQLSTATE or the vendor error code from the underlying exception.
2. Determine whether the error belongs to serialization, deadlock, lock timeout, optimistic conflict, or integrity constraint.
3. If it is a serialization failure, end the old transaction and retry the entire transaction with fresh data.
4. If it is a deadlock, log the resources and lock acquisition order for investigation; retry under a bounded policy.
5. If it is a constraint violation, identify the constraint name and map it to a specific business outcome.
6. If it is an optimistic conflict, re-read the version and decide whether to merge, apply a controlled overwrite, or notify the user.
7. Emit structured logs including error code, constraint name if any, isolation level, transaction attempt, and correlation id; avoid logging unnecessary sensitive data.

The policy can be organized as follows:

| Condition | Automatic Retry? | Response or Action |
|---|---|---|
| Serialization failure | Yes, bounded attempts | Re-run the entire transaction |
| Deadlock victim | Possible, bounded attempts | Retry transaction and monitor deadlocks |
| Lock timeout | Depends on policy | Inspect blocker, optionally report resource busy |
| UNIQUE violation | Usually do not retry unchanged | Report duplicate or handle via idempotency |
| CHECK violation | Do not retry unchanged | Report invalid data condition |
| FOREIGN KEY violation | Do not retry unchanged if referenced data is unchanged | Check referenced resource |
| Optimistic version conflict | Do not retry UPDATE statement unchanged | Re-read and handle conflict |

For automatic retries, the transaction must have clear boundaries and must not emit external side effects before commit. If the business operation needs to emit events or call another service, write to an Outbox within the same transaction and let a worker process it after commit.

## Conclusion

Both serialization failures and business constraint violations can cause the database to reject a transaction, but they represent two distinct problems. A serialization failure reflects a conflict in the concurrent execution schedule and is typically handled by retrying the entire transaction on a fresh state. A constraint violation reflects a state failing to satisfy an integrity or business rule and must be mapped to an appropriate business outcome.

A well-engineered application classifies errors by SQLSTATE or vendor error code, understands which constraint was violated, and knows whether a transaction can be retried. Validation provides early feedback, constraints protect data in the database, and isolation and locking protect rules dependent on concurrent access. Combining these layers properly lets an application preserve data integrity while recovering cleanly when multiple transactions contend.
