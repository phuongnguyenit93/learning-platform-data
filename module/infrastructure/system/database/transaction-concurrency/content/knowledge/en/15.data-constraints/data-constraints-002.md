# UNIQUE Constraints and Competing Inserts on the Same Business Key

In many business domains, a value must uniquely identify an entity: an account registration email, an order code from a partner system, an employee code within a company, or a product SKU in a store. Such a value is commonly called a **business key**.

When multiple transactions create records with the same business key, they can execute concurrently and all check that the key does not exist yet. If you rely solely on a `SELECT` check before an `INSERT`, both transactions can observe "not found" and both attempt to insert. The reliable safeguard is placing a **UNIQUE constraint or UNIQUE index** in the database. The DBMS uniqueness mechanism coordinates competing inserts and only allows a final state that satisfies the uniqueness rule.

## 1. Business Keys and Uniqueness Requirements

Suppose an application registers accounts using email. Each normalized email may belong to only one account.

| id | email | full_name |
|---:|---|---|
| 101 | an@example.com | An |
| 102 | binh@example.com | Binh |

In this example:

- `id` is the primary key, typically system-generated.
- `email` is the business key because users or external systems use it to identify the account.
- Two accounts must not share the same email according to the business rule.

The primary key and the business key serve different roles. Two accounts can have different `id` values and still violate the rule if two rows contain the same email. Therefore, defining only `PRIMARY KEY(id)` is not enough.

## 2. Defining a UNIQUE Constraint

Uniqueness can be declared directly in the table definition:

```sql
CREATE TABLE users (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    email VARCHAR(320) NOT NULL,
    full_name VARCHAR(200) NOT NULL,
    CONSTRAINT uq_users_email UNIQUE (email)
);
```

`UNIQUE(email)` requires email values within the constraint's scope not to duplicate according to the DBMS comparison rules and the data type/collation in use. The DBMS typically implements the constraint with a unique index to enforce it efficiently during inserts and updates.

If the table already exists, the constraint can be added:

```sql
ALTER TABLE users
ADD CONSTRAINT uq_users_email UNIQUE (email);
```

This command will fail if existing data already contains duplicate values according to the constraint's rules. Before deploying on a large table, check for duplicate data and choose an index/constraint creation procedure appropriate for the DBMS to minimize write disruption and lock duration.

A unique index can also be created directly:

```sql
CREATE UNIQUE INDEX ux_users_email
ON users (email);
```

A constraint expresses the data integrity rule at the schema level; a unique index is the supporting structure for enforcement and lookup. Whether a constraint can reuse an existing index, object naming, and exact syntax depend on the DBMS.

## 3. Why a SELECT Check Before INSERT Is Not Enough

A common implementation is:

```sql
SELECT id
FROM users
WHERE email = 'an@example.com';

-- If not found, then INSERT.
```

The problem is that two transactions can run the `SELECT` statement before either transaction inserts data.

### Interleaved Execution Under Contention

Suppose the email `new@example.com` does not exist yet. Two registration requests arrive almost simultaneously:

```text
Time ↓

T1                                      T2
-----------------------------------     -----------------------------------
BEGIN                                   BEGIN
SELECT email → no row                   
                                        SELECT email → no row
Conclusion: email is available          Conclusion: email is available
INSERT new@example.com                  
                                        INSERT new@example.com
COMMIT                                  COMMIT
```

Without a uniqueness constraint, both inserts can succeed. The table will end up with two accounts sharing the same email even though each transaction checked beforehand.

This is a **race condition** between the check step and the write step. Reading "no row" is only true at the point in time the query observed the data. It does not reserve that value and does not automatically stop another transaction from inserting the same key after the read.

### Why Locking a Non-Existent Row Does Not Automatically Solve It

If the query returns no rows, there is generally no existing row to lock with `SELECT ... FOR UPDATE`. Both transactions can receive an empty result. Some DBMSs and isolation levels have range locks or predicate locks to protect gaps where no row exists, but behavior depends on indexes, predicates, and configuration. Do not rely on a general assumption that a query finding nothing locks the vacant value.

For the rule "there must not be two rows with the same business key," a UNIQUE constraint/index is the most direct and explicit data integrity barrier.

## 4. How UNIQUE Handles Two Competing INSERTs

When a unique index exists, the DBMS must check the new key value against existing keys, including uncommitted competing writes that another transaction cannot see in a normal read snapshot.

With two transactions inserting `new@example.com`, a common sequence is:

1. `T1` inserts the business key value into the unique index.
2. `T2` attempts to insert the same value and detects that another transaction is creating a duplicate key whose final outcome is not yet determined.
3. `T2` must wait for `T1`'s outcome or be handled by the DBMS's corresponding mechanism.
4. If `T1` commits, `T2` receives a uniqueness violation error.
5. If `T1` rolls back, `T2` can proceed and insert successfully because the duplicate value was not committed.

Conceptual diagram:

```text
T1: INSERT key = K ─────────────── COMMIT
              │
              └── unique index records key K

T2: INSERT key = K ── waits for T1 ── UNIQUE violation
                                      (if T1 commits)
```

If the transaction holding key `K` rolls back, `T2`'s outcome can be success rather than a UNIQUE violation. Therefore, you should not describe it as "the later transaction always fails": the outcome depends on whether the competing transaction commits or rolls back.

The core point is that checking and enforcing uniqueness is performed as part of the write operation inside the DBMS. The application does not need to invent a window to "lock a non-existent value" through pre-check logic.

## 5. Complete Example: Email Registration

Table definition:

```sql
CREATE TABLE users (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    email VARCHAR(320) NOT NULL,
    full_name VARCHAR(200) NOT NULL,
    CONSTRAINT uq_users_email UNIQUE (email)
);
```

Registration transaction:

```sql
BEGIN;

INSERT INTO users (email, full_name)
VALUES ('an@example.com', 'An');

COMMIT;
```

If the email is unused, the transaction can commit. If another account already has that email or a competing transaction commits first with the same key, the DBMS rejects the insert that violates UNIQUE.

In the application, a uniqueness error is typically translated into a business response such as "Email is already registered". Do not treat every `INSERT` error as a duplicate key error; distinguish UNIQUE violations from connection errors, data type errors, foreign key violations, out-of-disk errors, or other failures.

### Error Handling by DBMS

Common error codes:

| DBMS | Common error code for uniqueness violation |
|---|---|
| PostgreSQL | SQLSTATE `23505` |
| MySQL / InnoDB | Error `1062` |
| SQL Server | Error `2601` or `2627` |

Applications should rely on structured error codes/types provided by the driver rather than parsing error message strings to drive business logic whenever avoidable.

In PostgreSQL, a statement that violates UNIQUE puts the current transaction into an aborted/error state. The application must roll back the transaction or roll back to a savepoint before continuing with other statements in that transaction. Other DBMSs behave differently; follow the exact transaction rules of the system you are running.

## 6. Composite UNIQUE: Business Keys Spanning Multiple Columns

Not every business key lives in a single column. For instance, an employee code may only be unique within each company. In that case, `employee_code` can repeat across two different companies, while the pair `(company_id, employee_code)` must be unique.

```sql
CREATE TABLE employees (
    id BIGINT PRIMARY KEY,
    company_id BIGINT NOT NULL,
    employee_code VARCHAR(40) NOT NULL,
    full_name VARCHAR(200) NOT NULL,
    CONSTRAINT uq_employee_company_code
        UNIQUE (company_id, employee_code)
);
```

The following data is valid:

| company_id | employee_code | Meaning |
|---:|---|---|
| 10 | E001 | Employee E001 of company 10 |
| 20 | E001 | Employee E001 of company 20 |
| 10 | E002 | Employee E002 of company 10 |

However, adding another `(10, E001)` row will violate UNIQUE. Column order in a composite index also affects how the DBMS uses the index for queries, even though the set of columns in the constraint defines the same uniqueness rule.

A multi-part business key must be defined completely. If `company_id` is omitted from the constraint, identical employee codes across two companies will be rejected even though business rules allow them.

## 7. NULL and UNIQUE

`NULL` represents an unknown or inapplicable value. Comparison rules for `NULL` differ from ordinary values, so how UNIQUE handles multiple `NULL`s depends on the DBMS and index/constraint options.

- PostgreSQL by default allows multiple rows with `NULL` in a UNIQUE column; versions supporting `NULLS NOT DISTINCT` can require `NULL`s to be treated as duplicates.
- MySQL allows multiple `NULL`s in a unique index.
- SQL Server typically allows one `NULL` value in a single-column unique index; for multi-column indexes, the rule applies to the key tuple and should be verified specifically.

If email is required and must be unique, declare both conditions:

```sql
email VARCHAR(320) NOT NULL,
CONSTRAINT uq_users_email UNIQUE (email)
```

`UNIQUE(email)` alone may not prevent multiple rows with a `NULL` email. Explicitly decide whether business rules allow missing values, and use `NOT NULL` or an appropriate rule accordingly.

## 8. Normalizing Business Keys Before Comparison

Two strings can look different in raw form yet be considered the same key by business rules. For example:

```text
An@example.com
an@example.com
```

Or a customer code might contain leading/trailing whitespace. If the system treats these values as identical, you must define a normalization rule and ensure UNIQUE is applied to the same canonical representation.

One design approach is storing the normalized value:

```text
email_input      = string entered by the user
email_normalized = trimmed and normalized value per application rules
```

Then place UNIQUE on `email_normalized`. In PostgreSQL, an expression index can be used if the rule fits:

```sql
CREATE UNIQUE INDEX ux_users_email_lower
ON users (LOWER(email));
```

Collation (string comparison rules), Unicode normalization, accent handling, and case folding can vary across DBMSs. Do not assume `LOWER()` solves all Unicode equivalences or all email rules. Choose an intentional canonicalization rule and apply it consistently across every write path.

## 9. UNIQUE with Soft Delete and Active Records

A system may allow soft-deleted accounts to release their email so a new account can reuse it. In that case, the rule is not "email unique across all history," but "email unique among active accounts."

In PostgreSQL, this can be expressed with a partial unique index:

```sql
CREATE UNIQUE INDEX ux_users_active_email
ON users (email)
WHERE deleted_at IS NULL;
```

The index only checks rows with `deleted_at IS NULL`. When an account is soft-deleted, the row no longer participates in the index; another active account can use that email.

Not all DBMSs support partial indexes with similar syntax. Some systems offer filtered indexes or require a computed column/separate index design. Check the specific engine's capabilities.

This rule also has a business consequence: if an old account is restored after its email was granted to a new account, the restore operation can violate UNIQUE. The application must handle conflicts on restore, not only on insert.

## 10. INSERT ... ON CONFLICT and UPSERT

Some DBMSs support an operation combining insert and handling when a key already exists, commonly called **UPSERT**. UPSERT is useful when the business rule calls for "create if absent; if already present, keep as-is or update." It still relies on the DBMS uniqueness mechanism.

### PostgreSQL: ON CONFLICT

Do nothing if the email already exists:

```sql
INSERT INTO users (email, full_name)
VALUES ('an@example.com', 'An')
ON CONFLICT (email) DO NOTHING
RETURNING id;
```

If no row is returned, the insert may have skipped creating a row due to a conflict. The application can query the existing record if business logic needs the `id` of the existing account.

Or update on conflict:

```sql
INSERT INTO user_preferences (user_id, theme)
VALUES (101, 'dark')
ON CONFLICT (user_id)
DO UPDATE SET theme = EXCLUDED.theme;
```

`EXCLUDED` represents the values intended for insertion that hit the conflict. Consider `DO UPDATE` carefully: updating an existing record can fire triggers, change `updated_at`, increment a version, or overwrite data modified by another user. If the business logic only needs to report "already exists," `DO NOTHING` is usually a more accurate expression.

### MySQL: ON DUPLICATE KEY UPDATE

MySQL provides the syntax:

```sql
INSERT INTO user_preferences (user_id, theme)
VALUES (101, 'dark')
ON DUPLICATE KEY UPDATE theme = 'dark';
```

This clause triggers when a primary key or unique key collides. If the table has multiple unique keys, pay attention to which key caused the conflict and the impact of the UPDATE branch.

### SQL Server

SQL Server has `MERGE`, but a simple `MERGE` statement should not be assumed safe for all concurrent insert races without proper locking and constraint design. A clear alternative is keeping the UNIQUE constraint/index, attempting `INSERT`, and handling duplicate key errors; for logic that must read and then decide to update, appropriate transactions and locking/isolation may be needed.

UPSERT does not replace understanding the business key. You must explicitly define whether a duplicate means skip, return the existing record, accumulate, update, or raise an error.

## 11. UNIQUE Constraints and Idempotency

A client request may be retried due to timeouts, dropped connections, or the client failing to receive a response even though the server committed. If a retry creates a new business object, the system may record the same request twice.

An **idempotency key** is a business key sent by the client to identify the same request. The DBMS can protect the uniqueness of that key:

```sql
CREATE TABLE payment_requests (
    id BIGINT PRIMARY KEY,
    idempotency_key VARCHAR(100) NOT NULL,
    request_hash VARCHAR(64) NOT NULL,
    status VARCHAR(30) NOT NULL,
    CONSTRAINT uq_payment_idempotency_key UNIQUE (idempotency_key)
);
```

When the same request is retried, the second insert hits a unique conflict. The application can look up the processed record and return the previous result.

Do not rely solely on a unique conflict to return the old result without verifying the request payload. If the same idempotency key is sent with a different payload, the application should compare `request_hash` or equivalent data and reject the misuse of the key.

UNIQUE guarantees that a key appears only once. Business-level idempotency also requires defining states such as in-progress, succeeded, retryable failure, or final result, as well as how to handle side effects outside the transaction.

## 12. UNIQUE Can Be Violated on UPDATE

Uniqueness constraints do not check only `INSERT`. An `UPDATE` statement can change a business key to a value already used by another row:

```sql
UPDATE users
SET email = 'binh@example.com'
WHERE id = 101;
```

If `binh@example.com` already belongs to another row, the DBMS rejects the update. The application must handle the error similarly to a duplicate insert.

When a transaction swaps multiple keys at once, the update order can cause temporary conflicts or constraint violations depending on the DBMS. Some systems support deferrable unique constraints to validate at the end of the transaction; features and syntax depend on the DBMS. Use them only when the business logic genuinely needs to swap keys within one transaction and you clearly understand when validation occurs.

## 13. What UNIQUE Does Not Automatically Solve

UNIQUE is a strong mechanism for a specific uniqueness rule, but it is not a universal solver for every type of contention.

- It does not automatically enforce aggregate conditions such as "total booked seats must not exceed capacity" unless the condition is modeled as a unique key.
- It does not replace foreign keys, `CHECK`, `NOT NULL`, or other constraints.
- It does not automatically decide whether the application should ignore, update, or return an error on a duplicate key.
- It does not protect values that are normalized inconsistently across write flows.
- It does not eliminate deadlocks when transactions concurrently update multiple unique keys or multiple tables in different orders.
- It does not guarantee that an external side effect such as sending an email or calling a payment gateway executes only once.

Choose the right constraint for each data invariant. For conditions spanning multiple rows or tables, you may need Serializable Isolation, coordinating locks, a different data design, or additional transaction mechanisms.

## 14. Common Misconceptions

| Misconception | Accurate understanding |
|---|---|
| `SELECT` finding nothing followed by `INSERT` is enough to guarantee uniqueness. | Two transactions can both read an empty result. A UNIQUE constraint/index is the final integrity barrier. |
| The later transaction always fails when concurrently inserting the same key. | It may wait; if the earlier transaction rolls back, the later one can succeed. |
| A primary key alone is sufficient. | Business keys like email or partner code need a separate UNIQUE constraint if business rules require it. |
| UNIQUE always treats two `NULL`s as duplicates. | `NULL` rules vary by DBMS and options. Use `NOT NULL` if a value is mandatory. |
| UPSERT always means skipping duplicate records. | UPSERT can skip or update; you must choose the behavior that matches business rules. |
| UNIQUE on email automatically handles case and Unicode. | Collation and canonicalization rules must be defined explicitly. |
| With UNIQUE in place, the application needs no error handling. | The application must still recognize duplicate key errors and map them to appropriate business responses. |

## 15. Self-Check

**Scenario 1:** Two transactions concurrently run a `SELECT` checking `employee_code = 'E100'` and neither finds a row. Then both execute `INSERT`. What protects the data from having two employees with the same code?

**Answer:** A UNIQUE constraint/index on `employee_code` (or on the column combination defining the business key) forces the DBMS to coordinate the two competing writes. One transaction can succeed; the other receives a duplicate-key error if the winning transaction commits.

**Scenario 2:** `T1` is inserting key `K` and has not committed yet. `T2` also inserts `K`. If `T1` rolls back, must `T2` necessarily fail?

**Answer:** No. Once the DBMS determines `T1` rolled back and key `K` is not retained, `T2` can proceed and insert successfully.

**Scenario 3:** An employee has code `E100` in company 10 and another employee also has code `E100` in company 20. If the code only needs to be unique within each company, which columns should have UNIQUE?

**Answer:** Place a composite UNIQUE constraint on `(company_id, employee_code)`. A UNIQUE constraint on `employee_code` alone applies table-wide and would reject valid cases across two companies.

**Scenario 4:** The accounts table allows multiple rows with `NULL` email under the DBMS in use. Does that violate `UNIQUE(email)`?

**Answer:** Not necessarily. How multiple `NULL`s are handled depends on the DBMS. If email is required, declare `NOT NULL` together with UNIQUE.

**Scenario 5:** An API receives the same `idempotency_key` twice, but the second payload differs from the first. Should it simply return the result from the first request?

**Answer:** The payload or request hash must be verified. Reusing the same key for a different request must be detected and handled per API rules, avoiding confusing two different business operations with a retried request.

When protecting a business key, identify the exact column or column combination forming its identity, normalize values with a single consistent rule, place UNIQUE in the database, and handle duplicate-key errors as normal concurrency outcomes. Pre-insert checks can improve user experience, but only a database uniqueness constraint protects data when multiple transactions write concurrently.
