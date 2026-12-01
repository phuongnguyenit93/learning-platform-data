# Checking Non-Existence Then Inserting Without a Unique Constraint

A seemingly safe code pattern is checking whether a record already exists and, if not, running an INSERT:

~~~sql
SELECT id
FROM invitations
WHERE tenant_id = 7
  AND invitation_code = 'WELCOME-2026';

-- If not found:
INSERT INTO invitations (tenant_id, invitation_code)
VALUES (7, 'WELCOME-2026');
~~~

With a single request, this appears to work. However, if two transactions run concurrently, both can read the result showing no record exists and then both execute INSERT. If the database has no unique constraint protecting the business key, both INSERTs can succeed and create duplicate data.

This is a **check-then-insert race condition**, also known as a TOCTOU (time of check to time of use) bug: the state that was checked can change before the application acts on the check result.

The key rule is: **application-level checks help make decisions, whereas a database unique constraint enforces uniqueness across all competing transactions.** The application should attempt the INSERT and handle duplicate-key errors according to business rules.

## 1. How does the bug occur?

Suppose the `invitations` table stores invitation codes scoped by tenant. Two requests both try to create the code `WELCOME-2026` for tenant 7.

Initially, the code does not exist.

~~~text
Transaction A                         Transaction B
-------------                         -------------
BEGIN                                 BEGIN

SELECT code WELCOME-2026              SELECT code WELCOME-2026
Result: 0 rows                        Result: 0 rows

Decide to INSERT                      Decide to INSERT

INSERT WELCOME-2026                   INSERT WELCOME-2026
COMMIT                                COMMIT
~~~

Without a UNIQUE constraint, the database can store two identical records:

| id | tenant_id | invitation_code |
|---:|---:|---|
| 101 | 7 | WELCOME-2026 |
| 102 | 7 | WELCOME-2026 |

Both transactions checked before the record was created. The SELECT result was true at the moment each transaction read it, but no longer true at the moment of the INSERT.

This is not a bug caused by the two SELECT statements returning wrong results. It is a design flaw because the application treats a single read as sufficient to guarantee a condition that must hold across all concurrent transactions.

## 2. Why aren't a transaction and a plain SELECT enough?

A transaction guarantees ACID properties within the scope of the database's isolation level and mechanisms. However, placing two statements inside the same transaction does not automatically make the SELECT-then-INSERT sequence an atomic operation.

For example:

~~~sql
BEGIN;

SELECT id
FROM invitations
WHERE tenant_id = 7
  AND invitation_code = 'WELCOME-2026';

-- Application decides to INSERT if SELECT returns 0 rows.

INSERT INTO invitations (tenant_id, invitation_code)
VALUES (7, 'WELCOME-2026');

COMMIT;
~~~

If both transactions run at READ COMMITTED, both can observe the state where no record exists. Afterward, they INSERT sequentially or concurrently.

In MVCC-based isolation levels, a plain SELECT typically reads a snapshot without locking a non-existent record. The database cannot lock a specific row when that row has not been created yet.

This does not mean every isolation level yields the same outcome. Some engines may use key-range locks or detect serialization anomalies in certain configurations. However, an application should not rely on a generic assumption that a SELECT checking for absence will lock the gap across every database.

## 3. Two-session lab reproducing the race condition

The following experiment uses MySQL InnoDB to clearly demonstrate the issue. Open two independent connections to the same database, called Session A and Session B.

### 3.1. Create a table without a UNIQUE constraint

Run once before starting:

~~~sql
DROP TABLE IF EXISTS invitations_lab;

CREATE TABLE invitations_lab (
    id BIGINT NOT NULL AUTO_INCREMENT,
    tenant_id BIGINT NOT NULL,
    invitation_code VARCHAR(100) NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    KEY idx_tenant_code (tenant_id, invitation_code)
) ENGINE = InnoDB;
~~~

The table has a regular index on `tenant_id` and `invitation_code` to support lookups, but no UNIQUE constraint. A regular index does not forbid two rows from having the same values.

### 3.2. Session A checks the code

Run in Session A:

~~~sql
START TRANSACTION;

SELECT id
FROM invitations_lab
WHERE tenant_id = 7
  AND invitation_code = 'WELCOME-2026';
~~~

The result is 0 rows. Keep transaction A open.

### 3.3. Session B also checks the code

Run in Session B:

~~~sql
START TRANSACTION;

SELECT id
FROM invitations_lab
WHERE tenant_id = 7
  AND invitation_code = 'WELCOME-2026';
~~~

B also receives 0 rows because A has not INSERTed and committed any record yet. Keep transaction B open.

### 3.4. Both sessions INSERT

In Session A:

~~~sql
INSERT INTO invitations_lab (tenant_id, invitation_code)
VALUES (7, 'WELCOME-2026');
~~~

In Session B:

~~~sql
INSERT INTO invitations_lab (tenant_id, invitation_code)
VALUES (7, 'WELCOME-2026');
~~~

Because there is no UNIQUE constraint, both INSERTs can succeed. Commit both:

~~~sql
-- Session A
COMMIT;
~~~

~~~sql
-- Session B
COMMIT;
~~~

Verify:

~~~sql
SELECT
    tenant_id,
    invitation_code,
    COUNT(*) AS duplicate_count
FROM invitations_lab
GROUP BY tenant_id, invitation_code
HAVING COUNT(*) > 1;
~~~

The result shows one group with `duplicate_count = 2`.

This experiment proves that a regular index speeds up lookups but does not enforce uniqueness. If a code must appear only once per tenant, the database must have a constraint expressing that exact rule.

## 4. The foundational fix: a UNIQUE constraint

If the business rule is that each tenant can have only one `invitation_code`, declare a unique key on the column pair:

~~~sql
ALTER TABLE invitations_lab
ADD CONSTRAINT uq_invitations_tenant_code
UNIQUE (tenant_id, invitation_code);
~~~

If the table already contains duplicate data, the `ALTER TABLE` statement will fail. Existing duplicates must be found and resolved before adding the constraint.

Query to find duplicate groups:

~~~sql
SELECT
    tenant_id,
    invitation_code,
    COUNT(*) AS duplicate_count
FROM invitations_lab
GROUP BY tenant_id, invitation_code
HAVING COUNT(*) > 1;
~~~

After cleaning up old data and successfully adding the constraint, the database will reject a second INSERT for the same `(tenant_id, invitation_code)` pair.

### Outcome when two transactions compete

~~~text
Transaction A                         Transaction B
-------------                         -------------
INSERT (7, WELCOME-2026)              INSERT (7, WELCOME-2026)

Allowed to write                      Waits for conflict outcome
COMMIT
                                      Receives duplicate-key error
                                      No second record created
~~~

If A rolls back instead of committing, B can proceed and INSERT successfully. The database checks uniqueness at write time, including conflicts with in-flight transactions.

A constraint serves as the final line of defense even when:

- There are multiple application instances.
- Multiple consumers process the same event.
- A batch job writes directly to the database.
- Another service does not run the same check logic.
- Two requests arrive from different servers.
- A request retries after a timeout.

No Java-layer check can replace a UNIQUE constraint when the uniqueness rule must hold across the entire database.

## 5. Re-running the experiment after adding the UNIQUE constraint

Delete the duplicate test data to start from a clean state. Run when no lab transactions remain open:

~~~sql
DELETE FROM invitations_lab;

SELECT COUNT(*) AS row_count
FROM invitations_lab;
~~~

Verify the constraint exists:

~~~sql
SHOW INDEX FROM invitations_lab;
~~~

Or inspect the table definition:

~~~sql
SHOW CREATE TABLE invitations_lab;
~~~

Re-run the sequence:

1. A executes BEGIN and SELECTs the non-existent code.
2. B executes BEGIN and SELECTs the same code, also seeing 0 rows.
3. A INSERTs the code.
4. B INSERTs the same code.
5. A executes COMMIT.
6. Observe B receiving a duplicate-key error.
7. B handles the error according to application policy and ends the transaction appropriately.

The expected result is only a single row:

~~~sql
SELECT *
FROM invitations_lab
WHERE tenant_id = 7
  AND invitation_code = 'WELCOME-2026';
~~~

One of the two transactions wins. The other must recognize the duplicate as a handleable business case, or return a conflict if the two requests do not represent the same intent.

## 6. Why shouldn't you rely only on SELECT ... FOR UPDATE?

A commonly attempted approach is locking the search result:

~~~sql
SELECT id
FROM invitations_lab
WHERE tenant_id = 7
  AND invitation_code = 'WELCOME-2026'
FOR UPDATE;
~~~

This statement can lock an existing record. However, if no row is found, gap-protection behavior depends on the database engine, isolation level, indexes, and execution plan.

### MySQL InnoDB

At REPEATABLE READ, range locking reads can use gap locks or next-key locks. If the query uses an appropriate index, searching for a non-existent key may protect the gap where the new key would be inserted.

However:

- A plain SELECT without `FOR UPDATE` is a consistent read and does not acquire a gap lock just because no row was found.
- A locking read on a non-existent key may lock a gap depending on the access path and isolation level.
- Two transactions can both hold compatible gap locks and then contend on INSERT, leading to lock waits or deadlocks.
- At READ COMMITTED, gap locking for normal searches is reduced, though certain exceptions remain such as foreign-key and duplicate-key checking.
- Without a suitable index, the lock scope can be broader than expected.

Therefore, `SELECT FOR UPDATE` can be part of a synchronization strategy, but it does not replace a UNIQUE constraint.

### PostgreSQL

`SELECT FOR UPDATE` locks found rows. If no matching row exists, it creates no row lock on a non-existent record and does not provide general-purpose gap locking like InnoDB.

Two transactions can both SELECT no rows and then both attempt to INSERT. A UNIQUE constraint will allow one transaction to succeed and reject the other.

PostgreSQL SERIALIZABLE can detect certain serialization anomalies and abort the necessary transaction, yet a unique constraint remains the direct way to enforce uniqueness.

### SQL Server

At the SERIALIZABLE isolation level, SQL Server can use key-range locks to protect the search range, provided the execution plan and indexes allow it. Hints such as `UPDLOCK` and `HOLDLOCK` can be used within an explicit locking protocol.

However, if you only run a plain SELECT at READ COMMITTED, you cannot assume the non-existent key range is protected.

Whether key-range locks are used or not, a UNIQUE constraint should still serve as the final data protection layer.

## 7. Choosing the right scope for the unique key

Another design mistake is creating a UNIQUE constraint on the wrong columns.

Suppose invitation codes only need to be unique within each tenant. The rule is:

~~~text
(tenant_id, invitation_code) must be unique
~~~

Appropriate constraint:

~~~sql
UNIQUE (tenant_id, invitation_code)
~~~

Do not use only:

~~~sql
UNIQUE (invitation_code)
~~~

because two different tenants may validly use the same code.

Conversely, if the code must be unique system-wide, create UNIQUE only on `invitation_code`. The constraint scope must accurately reflect the business scope.

### Examples of uniqueness rules

| Business rule | UNIQUE constraint |
|---|---|
| Email unique across the entire system | `UNIQUE(email)` |
| Username unique within a tenant | `UNIQUE(tenant_id, username)` |
| A user has only one membership in a group | `UNIQUE(group_id, user_id)` |
| A payment provider reference is recorded once per merchant | `UNIQUE(merchant_id, provider_reference)` |
| An event is processed once per consumer | `UNIQUE(consumer_name, event_id)` |
| A product has only one SKU per warehouse | `UNIQUE(warehouse_id, sku)` |

Before creating a constraint, answer:

- Is the uniqueness scope global, per tenant, per organization, or per business category?
- Which columns form the business key?
- Is it case-sensitive or case-insensitive?
- Are NULLs allowed?
- Do soft-deleted records still occupy the key?
- Is a retried request the same intent or a new creation?

## 8. NULLs, collation, and normalization can alter uniqueness

A UNIQUE constraint only enforces rules according to the database's semantics. If the application and database interpret the business key differently, duplicates can still slip through or valid data can be rejected.

### 8.1. NULLs in a unique key

How NULL behaves in a unique index differs across DBMSs.

- MySQL allows multiple NULL values in a unique index.
- PostgreSQL by default treats NULLs as distinct for uniqueness purposes, allowing multiple NULL rows; PostgreSQL provides the `NULLS NOT DISTINCT` option in supported versions.
- SQL Server has different semantics for unique indexes, typically allowing only one corresponding NULL combination in a single-column unique key; a filtered index can be used when the rule permits.

If a business code is required, declare it `NOT NULL`:

~~~sql
tenant_id BIGINT NOT NULL,
invitation_code VARCHAR(100) NOT NULL
~~~

Do not use NULL to represent an undetermined key if business rules require every record to have a code.

### 8.2. Case sensitivity

With a case-insensitive collation, the values:

~~~text
Welcome
WELCOME
welcome
~~~

may be considered equal in a unique index.

With a case-sensitive collation, they may be treated as distinct values.

You must decide the business rule:

- Are codes case-sensitive?
- Are emails normalized before storage?
- Is leading/trailing whitespace trimmed?
- Does Unicode need normalization to a consistent form?

Do not just lowercase in Java and then create a unique index with a collation that has different semantics. Normalization and constraints must align.

### 8.3. Whitespace and formatting

For example, a code might be entered in forms such as:

~~~text
ABC-100
 ABC-100
ABC-100 
~~~

Depending on column type and collation, the database may handle trailing spaces according to its own rules. The application should normalize data before writing and define the constraint on the normalized value if needed.

For critical identifiers, you can store a normalized `canonical_key` column and place UNIQUE on that column.

## 9. Soft-deleted records and unique constraints

Suppose the `users` table has a `deleted_at` column. A soft-deleted user still remains in the table:

~~~sql
UPDATE users
SET deleted_at = CURRENT_TIMESTAMP
WHERE user_id = 10;
~~~

If `UNIQUE(email)` applies across the entire table, that email remains occupied and a new user cannot be created with the same email.

There are two common business rules:

1. Email must be unique even across soft-deleted users.
2. Email only needs to be unique among active users.

If you choose the second rule, you need a conditional constraint supported by the database.

### PostgreSQL and SQL Server

PostgreSQL supports partial unique indexes:

~~~sql
CREATE UNIQUE INDEX uq_active_user_email
ON users (email)
WHERE deleted_at IS NULL;
~~~

SQL Server supports filtered unique indexes:

~~~sql
CREATE UNIQUE INDEX uq_active_user_email
ON dbo.Users (Email)
WHERE DeletedAt IS NULL;
~~~

### MySQL

MySQL does not have partial indexes with syntax like PostgreSQL. You can design a generated column or active-key column so that only non-deleted rows participate in the unique key.

Conceptual example using a generated column:

~~~sql
ALTER TABLE users
ADD COLUMN active_email VARCHAR(255)
    GENERATED ALWAYS AS (
        CASE
            WHEN deleted_at IS NULL THEN email
            ELSE NULL
        END
    ) STORED,
ADD UNIQUE KEY uq_active_user_email (active_email);
~~~

This design requires checking data types, collations, index limits, and NULL semantics for your MySQL version. If a tenant scope also exists, the generated key must include the tenant appropriately, or use a carefully designed composite key structure.

Do not drop the constraint merely to allow reusing an email after soft delete. Accurately express the active-row rule using an appropriate index or data model.

## 10. Handling duplicate-key errors properly in the application

Once a UNIQUE constraint is in place, the application must accept that two competing requests can result in one succeeding and the other receiving a duplicate-key error.

This is a normal outcome, not necessarily a system failure.

General workflow:

1. Normalize the business key.
2. Attempt the INSERT.
3. If the INSERT succeeds, return the newly created result.
4. If a unique violation occurs on the expected constraint, query the existing record.
5. Determine whether the current request represents the same intent as the existing record.
6. If it is the same intent, return the existing result as an idempotent operation.
7. If the data differs or the key is already used for a different business action, return a conflict.
8. Other errors such as connection loss, timeouts, schema errors, or CHECK violations must be handled in their own categories.

Do not catch every exception and assume the record already exists. An arbitrary database error does not prove the request was processed previously.

### Distinguishing expected duplicates from other errors

Common error codes:

| Database | Common duplicate/unique violation |
|---|---|
| MySQL | Error 1062, SQLSTATE 23000 |
| PostgreSQL | SQLSTATE 23505 |
| SQL Server | Error 2601 or 2627 |

MySQL's SQLSTATE 23000 is the integrity constraint violation class, not exclusively duplicate keys. Check the vendor error code and the associated constraint/index name to classify accurately.

SQL Server 2601 typically relates to a duplicate key in a unique index; 2627 typically relates to a PRIMARY KEY or UNIQUE constraint violation. Inspect both the error number and the constraint/index name in the message.

## 11. PostgreSQL: INSERT ... ON CONFLICT

PostgreSQL supports UPSERT via `ON CONFLICT`.

If you want to create a new record while ignoring the case where the key already exists:

~~~sql
INSERT INTO invitations (tenant_id, invitation_code)
VALUES (7, 'WELCOME-2026')
ON CONFLICT (tenant_id, invitation_code)
DO NOTHING
RETURNING id;
~~~

- If the INSERT succeeds, `RETURNING` returns the new `id`.
- If it conflicts with the specified unique key, no rows are returned.
- The application can query the existing record in the next statement under READ COMMITTED to retrieve the result.

If you want to update when it already exists:

~~~sql
INSERT INTO invitations (tenant_id, invitation_code, description)
VALUES (7, 'WELCOME-2026', 'Welcome campaign')
ON CONFLICT (tenant_id, invitation_code)
DO UPDATE
SET description = EXCLUDED.description
RETURNING id;
~~~

Use `DO UPDATE` only if updating the existing record matches business rules. If a duplicate request only needs the prior result back, updating `description` or other columns can introduce unintended side effects.

In PostgreSQL, `ON CONFLICT` requires a matching unique constraint or unique index as its arbiter. It does not replace defining the business key properly.

At REPEATABLE READ or SERIALIZABLE isolation levels, concurrent operations can raise serialization failures depending on the execution schedule. The application must handle SQLSTATE 40001 by retrying the entire transaction.

## 12. MySQL: INSERT and duplicate-key handling

With MySQL, a straightforward approach is attempting the INSERT and handling error 1062 if it is a duplicate on the expected business key:

~~~sql
INSERT INTO invitations (tenant_id, invitation_code)
VALUES (7, 'WELCOME-2026');
~~~

On duplicate-key, the application queries the existing record:

~~~sql
SELECT id
FROM invitations
WHERE tenant_id = 7
  AND invitation_code = 'WELCOME-2026';
~~~

If the transaction is at READ COMMITTED, the subsequent SELECT can see the winning transaction's committed row. If the transaction is using an older snapshot at REPEATABLE READ, a consistent read in the same transaction may not see the newly committed row even though the INSERT detected the conflict. In that case, you must understand isolation semantics and may need to roll back the transaction and re-read in a new transaction, or use an appropriate statement/locking strategy.

You can use:

~~~sql
INSERT INTO invitations (tenant_id, invitation_code)
VALUES (7, 'WELCOME-2026')
ON DUPLICATE KEY UPDATE
    id = LAST_INSERT_ID(id);
~~~

This is a common MySQL technique to retrieve the existing ID via `LAST_INSERT_ID()`, but consider the caveats:

- `ON DUPLICATE KEY UPDATE` triggers the UPDATE branch, even when reassigning the same value.
- UPDATE triggers may fire.
- Affected rows have specific semantics depending on client flags.
- A table with multiple unique indexes may conflict on a different key than the application intended.
- The statement can cause unintended side effects if updating is not truly the desired business operation.

`INSERT IGNORE` can also ignore duplicates, but it can turn certain data errors into warnings and continue processing. Do not use `INSERT IGNORE` as a blanket way to swallow INSERT errors.

When business logic needs to distinguish new creation from already-existing records, a normal INSERT followed by catching the specific duplicate-key error is usually easier to reason about.

## 13. SQL Server: unique constraints and handling concurrent inserts

The baseline approach is creating a unique constraint:

~~~sql
ALTER TABLE dbo.Invitations
ADD CONSTRAINT UQ_Invitations_Tenant_Code
UNIQUE (TenantId, InvitationCode);
~~~

Then perform the INSERT and catch duplicate errors:

~~~sql
BEGIN TRY
    INSERT INTO dbo.Invitations (TenantId, InvitationCode)
    VALUES (7, 'WELCOME-2026');
END TRY
BEGIN CATCH
    IF ERROR_NUMBER() IN (2601, 2627)
    BEGIN
        -- Identify the exact conflicting constraint/index.
        -- Read the existing record or return conflict per API contract.
    END
    ELSE
    BEGIN
        THROW;
    END
END CATCH;
~~~

If you want to serialize both the check and creation steps, SQL Server can use SERIALIZABLE or appropriate table hints:

~~~sql
SET XACT_ABORT ON;

BEGIN TRY
    BEGIN TRANSACTION;

    IF NOT EXISTS (
        SELECT 1
        FROM dbo.Invitations WITH (UPDLOCK, HOLDLOCK)
        WHERE TenantId = 7
          AND InvitationCode = 'WELCOME-2026'
    )
    BEGIN
        INSERT INTO dbo.Invitations (TenantId, InvitationCode)
        VALUES (7, 'WELCOME-2026');
    END;

    COMMIT TRANSACTION;
END TRY
BEGIN CATCH
    IF XACT_STATE() <> 0
        ROLLBACK TRANSACTION;

    THROW;
END CATCH;
~~~

`UPDLOCK` requests an update lock during reading; `HOLDLOCK` applies SERIALIZABLE semantics to that table reference. With an appropriate index, SQL Server can use key-range locks to protect the search range.

Even when using this approach, a unique constraint is still necessary to protect data from other writers and write paths that do not follow the same protocol.

Do not treat `MERGE` as automatically eliminating all race conditions. If using `MERGE`, you must still design locking, unique constraints, and conflict handling according to the semantics of your SQL Server version.

## 14. Does SERIALIZABLE isolation replace a UNIQUE constraint?

SERIALIZABLE requires transaction outcomes to be equivalent to some valid serial order. It can prevent two transactions from both succeeding when their read/write schedule produces a serialization anomaly.

However, SERIALIZABLE is not a reason to omit a unique constraint:

- Constraints directly express data rules.
- Constraints protect all write paths, including scripts, batch jobs, or other services.
- Constraints generally have more predictable cost and semantics than elevating the entire transaction to SERIALIZABLE.
- SERIALIZABLE can cause lock waits or serialization failures and require retries.
- If a transaction does not execute the right checking queries or lock ranges, the application can still violate business rules despite a high isolation level.

For a unique business key, the clear design is typically:

~~~text
UNIQUE constraint
       +
INSERT or UPSERT with conflict handling
       +
Retry transaction if the engine reports a serialization failure
~~~

An appropriate isolation level remains important for broader invariants such as caps on total record counts, total budgets, or conditions spanning multiple rows. Yet key uniqueness should be expressed in the database via a unique index/constraint.

## 15. What if you cannot add a UNIQUE constraint yet?

Some legacy systems cannot immediately add a constraint because existing data contains duplicates, multiple writers exist, or the schema cannot yet be altered.

You can use a shared synchronization point:

- A guard row per business key or key group.
- An advisory lock keyed by the business identifier if supported by the database.
- SERIALIZABLE transactions with retry.
- An idempotency/claim table with a unique primary key.
- A single writer service with coordination.

Guard table example:

~~~sql
CREATE TABLE business_key_guard (
    tenant_id BIGINT NOT NULL,
    invitation_code VARCHAR(100) NOT NULL,
    PRIMARY KEY (tenant_id, invitation_code)
);
~~~

The first transaction INSERTs the guard key. A competing transaction will conflict on the primary key or wait for the first transaction. After acquiring the guard, the application checks the business table and performs the INSERT.

However, a guard table essentially uses a unique key as its synchronization mechanism. If you can express the rule directly on the business table, a direct constraint is usually simpler.

Advisory locks are only effective when every writer follows the exact same lock-acquisition convention. A script or service that bypasses the lock can create duplicates if the table lacks a constraint.

## 16. Idempotency keys and preventing duplicates on retry

A request may be retried due to a timeout or lost response. If every retry executes check-then-insert, the application may create multiple records for the same intent.

An idempotency table can be used:

~~~sql
CREATE TABLE idempotency_requests (
    tenant_id BIGINT NOT NULL,
    idempotency_key VARCHAR(100) NOT NULL,
    request_hash CHAR(64) NOT NULL,
    result_id BIGINT,
    status VARCHAR(20) NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (tenant_id, idempotency_key)
) ENGINE = InnoDB;
~~~

Workflow within a single transaction:

1. INSERT the idempotency key.
2. If the key is new, create the business record.
3. Record `result_id` and completed status.
4. COMMIT everything together.
5. If the key already exists, read the stored result and return it if the request hash matches.

The unique key on `(tenant_id, idempotency_key)` ensures two requests with the same key cannot concurrently become two independent operations.

If the same key arrives with a different payload, the application should return a conflict instead of silently returning the previous request's result.

The identifier must remain stable across retries of the same intent. Do not generate a new idempotency key simply because a client timed out or did not receive a response.

## 17. Handling the losing transaction after a duplicate-key error

When the database rejects the second INSERT, the application needs to know whether the transaction is still active.

- MySQL InnoDB typically rolls back the duplicate statement while the transaction can continue.
- PostgreSQL marks the transaction block as aborted after a unique violation unless the error occurs within a recoverable savepoint. `ON CONFLICT` or `SAVEPOINT` can be used to handle it.
- SQL Server depends on the error type and `XACT_ABORT` setting; check `XACT_STATE()` before continuing.

PostgreSQL example using `ON CONFLICT` to avoid raising an exception:

~~~sql
BEGIN;

INSERT INTO invitations (tenant_id, invitation_code)
VALUES (7, 'WELCOME-2026')
ON CONFLICT (tenant_id, invitation_code)
DO NOTHING;

SELECT id
FROM invitations
WHERE tenant_id = 7
  AND invitation_code = 'WELCOME-2026';

COMMIT;
~~~

At READ COMMITTED, the subsequent SELECT obtains a fresh statement snapshot and can see the row committed by the winning transaction. At other isolation levels, the transaction may need to handle serialization failures or re-read in a new transaction.

With JDBC, upon receiving a duplicate exception, do not assume the connection is always ready for the next SELECT. Understand the transaction state of your database engine and transaction manager. If the transaction is aborted or rollback-only, roll back the entire transaction or roll back to a savepoint before continuing.

## 18. Not every duplicate means the previous request succeeded

Suppose two requests share idempotency key K but have different payloads:

~~~text
Request A:
    key = K
    amount = 100

Request B:
    key = K
    amount = 500
~~~

If duplicates are blindly treated as success, request B might mistakenly receive request A's result despite having a different business intent.

Store a request fingerprint/hash or key fields for comparison:

- Tenant or merchant.
- Operation type.
- Business entity.
- Amount/currency if payment-related.
- Payload version.
- Request hash.

Rules:

| Situation | Appropriate outcome |
|---|---|
| Same key, same payload, operation completed | Return the stored result |
| Same key, same payload, operation in progress | Return in-progress status or wait per contract |
| Same key, different payload | Conflict |
| New key, new business key | Create new |
| New key, existing business key | Business duplicate; return existing result or conflict per rules |

The idempotency key and the business unique key may be two separate constraints because they protect two different rules.

## 19. Common implementation mistakes

### 19.1. SELECT then INSERT without a unique constraint

This is the root bug. Two requests can both observe no record and both create one.

### 19.2. Having a regular index and thinking uniqueness is protected

A regular index only aids queries. It does not prevent duplicate values.

### 19.3. Catching all INSERT errors and treating them as duplicates

The error could be a CHECK violation, foreign-key violation, lost connection, deadlock, or schema error. Only treat it as a duplicate when the error code and constraint match the expected case.

### 19.4. Using INSERT IGNORE to mask all errors

`INSERT IGNORE` can turn certain data errors into warnings. The application may think the operation succeeded while data was silently skipped or altered unexpectedly.

### 19.5. Using SELECT FOR UPDATE and assuming every database locks non-existent rows

Locking semantics differ across InnoDB, PostgreSQL, and SQL Server. A non-existent row does not always have a record lock to acquire.

### 19.6. Adding a UNIQUE constraint without cleaning up existing data

`ALTER TABLE` can fail due to existing duplicates. Duplicates must be detected, merged, or removed according to business rules before creating the constraint.

### 19.7. Creating the unique key at the wrong scope

If usernames are unique per tenant but the constraint is global on `username`, the system will reject valid values across tenants. If global uniqueness is required but the key is scoped per tenant, duplicates can still appear.

### 19.8. Generating a new idempotency key on every retry

Every retry looks like a brand-new request, so deduplication does not work.

### 19.9. Not distinguishing same-intent duplicates from business-conflict duplicates

Same key and same payload can return the previous result. Same key with a different payload must be treated as a conflict.

### 19.10. Triggering side effects before the record-creating transaction commits

If you send an email or publish an event and the INSERT subsequently fails, external systems receive a notification for a non-existent record. Use a Transactional Outbox to write the event in the same transaction, then have a relay publish it once committed.

## 20. Testing race conditions with multiple sessions

A single-threaded test cannot reproduce a check-then-insert bug. Real contention is required.

### Test scenario

1. Prepare a business key that does not yet exist.
2. Open two independent connections.
3. Use a barrier so both workers complete the check step before either worker INSERTs.
4. Have both execute the INSERT.
5. Verify no more than one record exists with that business key.
6. Verify one worker succeeds and the other receives the expected duplicate/conflict result.
7. Verify the losing transaction remains in a recoverable state or rolled back properly.
8. Repeat across multiple workers and multiple tenants.

Pseudocode:

~~~text
Worker A                         Worker B
--------                         --------
BEGIN                            BEGIN
SELECT key                       SELECT key
Barrier: both observed absence   Barrier: both observed absence
INSERT key                       INSERT key
COMMIT or handle duplicate       COMMIT or handle duplicate
~~~

Do not share a single connection between two workers because transaction and session states would no longer be independent.

### Verification criteria

| Check | Without UNIQUE | After adding UNIQUE |
|---|---|---|
| Both SELECTs see 0 rows | Possible | Possible |
| Both INSERTs succeed | Possible | No |
| Row count with same business key | Can exceed 1 | At most 1 |
| Duplicate-key error occurs | Not guaranteed | Losing transaction may receive it |
| Safe to retry request | Risk of creating extra records | Can be handled via idempotency and reading existing result |

### Duplicate verification query

~~~sql
SELECT
    tenant_id,
    invitation_code,
    COUNT(*) AS row_count
FROM invitations_lab
GROUP BY tenant_id, invitation_code
HAVING COUNT(*) > 1;
~~~

After the constraint is created, this query must return no groups.

## 21. Safe migration when a table already has duplicates

In a live system, adding a unique constraint can fail if duplicate data already exists. A migration process is needed:

1. Identify the business key and uniqueness scope.
2. Run a `GROUP BY`/`HAVING` query to find duplicates.
3. Determine the canonical record to keep according to business rules.
4. Merge foreign-key references, history, and dependent data before deleting duplicate records.
5. Prevent new writers from creating duplicates during migration via guards or a temporary workflow.
6. Clean up duplicate data.
7. Create the UNIQUE constraint/index.
8. Verify the constraint exists and is enabled/valid.
9. Deploy code that handles duplicate-key errors.
10. Monitor duplicate errors, latency, and transaction retries after migration.

Do not arbitrarily delete all rows with larger or smaller IDs. A duplicate record might be referenced by payments, orders, audits, or other tables. Merge rules must preserve business relationships.

Some databases support creating indexes online/concurrently with specific caveats. For example, PostgreSQL provides `CREATE UNIQUE INDEX CONCURRENTLY`, though it cannot run inside a normal transaction block and can still fail if duplicates are found. SQL Server and MySQL have online DDL options depending on edition, version, and operation type. Plan the migration for your actual database engine.

## 22. Choosing a strategy by business case

| Case | Suitable mechanism |
|---|---|
| Code must be unique globally | UNIQUE on the code |
| Code unique within a tenant | `UNIQUE(tenant_id, code)` |
| A consumer processes an event once | `UNIQUE(consumer_name, event_id)` in Inbox |
| Client retries submit the same request | Unique idempotency key and stored result |
| Resource not yet existing needs serialization | Guard row/advisory lock, plus constraint if possible |
| Soft-deleted records allow business key reuse | Partial/filtered unique index or generated key design per engine |
| Uniqueness depends on multiple columns and state | Appropriate unique index or remodel data to express the rule clearly |
| Multi-row rule that cannot be expressed as a unique key | SERIALIZABLE, guard row, or specialized concurrency mechanism |

No SELECT statement can substitute for accurately defining the invariant. Start from the business question: "Which two records must not exist at the same time?" and then express the answer using a unique key or appropriate database mechanism.

## Conclusion

The check-non-existence-then-INSERT pattern is prone to race conditions because a SELECT result can become stale before the INSERT executes. Two transactions can both see no record and both create duplicate records. Wrapping the two statements in a transaction or adding a regular index does not automatically solve the problem.

Express the business key as a UNIQUE constraint with the right scope, such as `UNIQUE(tenant_id, invitation_code)`. Then let INSERT/UPSERT handle contention and classify duplicate-key errors by constraint, payload, and business intent. `SELECT FOR UPDATE`, SERIALIZABLE, guard rows, and advisory locks can assist synchronization in certain cases, but their semantics are database-dependent and they do not replace constraint-based data protection when uniqueness is an invariant.

When implementing, clean up legacy duplicates before migration, test with two or more truly concurrent connections, handle post-duplicate transaction state per engine, and use idempotency keys if requests can be retried. The outcome must be verified in the database: no two records share the same business key under any concurrent execution schedule.
