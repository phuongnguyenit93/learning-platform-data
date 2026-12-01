# Reading That a Row Does Not Exist and Concurrently Creating It

A common scenario in database applications is **checking that a record does not exist yet, then creating it if absent**. Examples include registering a username, creating a customer profile, initializing per-tenant settings, issuing a booking code, or creating a resource by a business key.

When there is only one request, the workflow looks simple: look up the record, if not found then insert, then commit. Yet when two requests run concurrently, both transactions can read and both receive "does not exist." Afterward, both try to create it. This is a **check-then-act race condition**, also known as a *concurrent insert race*, *absence race*, or *create-if-absent race*.

The distinctive trait is that contention happens even though at read time **there is no row to lock yet**. An ordinary read statement or row-locking operation on an empty result does not automatically protect that gap. You must place a uniqueness rule at the authoritative write point, or use a locking/arbitration mechanism suited to the DBMS and business scope.

## 1. How It Unfolds: Two Transactions Both See "Nothing"

Suppose a system handles username registration. The users table has a `username` column; the business rule requires that one username belongs to at most one person.

```text
Request A / T1                 Request B / T2
---------------                ---------------
BEGIN                          BEGIN
SELECT username='lan'
 -> no rows
                               SELECT username='lan'
                                -> no rows
INSERT username='lan'
                               INSERT username='lan'
COMMIT                         COMMIT?
```

Both transactions check at a time when the username has not yet been committed to the table. Each transaction's individual read may match the snapshot it observes, yet the conclusion "I am the sole request allowed to create it" is wrong when viewing the concurrent schedule as a whole.

The outcome depends on how the DB protects the data:

- If there is no unique constraint, both rows can be inserted and committed. The data violates the business rule.
- If there is a `UNIQUE` constraint on `username`, only one transaction can succeed; the other receives a uniqueness error or follows the conflict branch of an upsert statement.

```text
Time ----------------------------------------------------->

T1: BEGIN -- SELECT('lan') = empty -- INSERT('lan') -- COMMIT
T2:     BEGIN -- SELECT('lan') = empty -- INSERT('lan') -- COMMIT?
                                                   |
                              UNIQUE constraint: only one creation is valid
```

This is not simply "two transactions updating the same row," because the target row was not yet present when both read. It is a race on a **business key or existence condition**.

## 2. Why Is SELECT Then INSERT Unsafe?

Suppose the table has no unique constraint:

```sql
CREATE TABLE users (
    id BIGSERIAL PRIMARY KEY,
    username TEXT NOT NULL
);
```

The application executes:

```sql
BEGIN;

SELECT id
FROM users
WHERE username = 'lan';

-- If no rows are found:
INSERT INTO users (username)
VALUES ('lan');

COMMIT;
```

When two transactions run concurrently, both can receive an empty result set and both insert. The table may contain:

| id | username |
|---:|---|
| 101 | lan |
| 102 | lan |

Each individual SQL statement can succeed, yet **the unique-username invariant has been broken**. Application-layer checks cannot replace a database constraint because two requests can execute the check at the exact same time.

### BEGIN/COMMIT Does Not Automatically Eliminate the Race

Wrapping both steps in a transaction defines the commit/rollback boundary for each request. It does not turn checking and creating into a shared atomic operation across all requests.

Under `READ COMMITTED`, two transactions can execute separate `SELECT` statements and neither sees the record not yet committed by the other transaction:

```text
T1: SELECT -> empty
T2: SELECT -> empty
T1: INSERT
T2: INSERT
T1: COMMIT
T2: COMMIT
```

Therefore, "already using a transaction" is not proof that a non-existent key has been exclusively reserved.

## 3. When the Row Does Not Exist Yet, What Is There to Lock?

A common misconception is using `SELECT ... FOR UPDATE` and assuming the DB locks the row even when the query finds no results:

```sql
BEGIN;

SELECT id
FROM users
WHERE username = 'lan'
FOR UPDATE;

-- No rows are returned.

INSERT INTO users (username) VALUES ('lan');
COMMIT;
```

In PostgreSQL, `FOR UPDATE` locks rows actually selected. If the query returns zero rows, there is no row lock on the row carrying username `lan`, because that row does not exist yet. Under `READ COMMITTED`, this query alone does not lock a "future row" to block another transaction from inserting the same username.

Some DBMSs and isolation levels have different range-locking, gap-locking, or predicate-locking mechanisms. Those mechanisms can protect a value range or condition under specific circumstances. However, you cannot generalize that every `SELECT FOR UPDATE` on every DBMS locks non-existent records. You must verify the exact index type, isolation level, and locking semantics of the product.

**Design rule:** the invariant "there must be at most one row for key K" must be protected at the write layer by a unique constraint/index or an explicitly designed locking protocol. Do not rely on an empty read as proof that a request holds exclusive creation rights.

## 4. The Fundamental Approach: UNIQUE Constraint

If business rules require usernames not to duplicate, declare the constraint in the DB:

```sql
CREATE TABLE users (
    id BIGSERIAL PRIMARY KEY,
    username TEXT NOT NULL,
    CONSTRAINT users_username_unique UNIQUE (username)
);
```

For an existing table:

```sql
ALTER TABLE users
ADD CONSTRAINT users_username_unique UNIQUE (username);
```

A unique constraint is **the final authoritative barrier**. When two transactions try to insert the same value, the DBMS coordinates contention on the unique index/constraint. One transaction may have to wait for the other to finish; if the value was successfully created by one transaction, the other cannot commit a duplicate violating uniqueness.

In PostgreSQL, the basic insert operation:

```sql
INSERT INTO users (username)
VALUES ('lan');
```

The application catches the unique violation error (SQLSTATE `23505`) and translates it into an appropriate business response, such as HTTP `409 Conflict` — username is already taken.

| Outcome | Meaning for Application |
|---|---|
| Insert succeeds | The request created the record |
| Unique violation | A record with the same unique key won the race or already existed; handle as a conflict |

Do not return a generic server error for every unique violation. Identify the specific constraint or business key causing the error to distinguish expected conflicts from other data errors.

### Constraints Must Reflect the Exact Business Key

If usernames are case-insensitive, the uniqueness rule may need value normalization or an appropriate data type/index. For example, whether `Lan` and `lan` collide or differ must be decided by product policy.

In PostgreSQL, a unique index can be created on the normalized value:

```sql
CREATE UNIQUE INDEX users_username_ci_unique
ON users (lower(username));
```

Lookup and write logic must also use compatible normalization rules. If only the application checks one rule while the unique index enforces another, users may receive confusing outcomes.

A unique key is sometimes a composite of multiple columns:

```sql
CREATE TABLE tenant_settings (
    id BIGSERIAL PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    setting_key TEXT NOT NULL,
    setting_value TEXT NOT NULL,
    CONSTRAINT tenant_setting_once
        UNIQUE (tenant_id, setting_key)
);
```

This constraint protects the invariant "each tenant has only one configuration per setting key." Unique keys must derive from the business model, not merely from query structure.

## 5. INSERT ... ON CONFLICT: Create If Absent

With PostgreSQL, `INSERT ... ON CONFLICT` lets you express creating or handling an already-existing key within a single statement:

```sql
INSERT INTO users (username)
VALUES ('lan')
ON CONFLICT (username) DO NOTHING;
```

Combined with a unique constraint on `username`, only one record for this username is created. The competing request may insert zero rows; the application must inspect the number of returned/affected rows to know whether it actually created the record.

An upsert variant updates data when already present:

```sql
INSERT INTO tenant_settings (
    tenant_id,
    setting_key,
    setting_value
)
VALUES (7, 'timezone', 'Asia/Ho_Chi_Minh')
ON CONFLICT (tenant_id, setting_key)
DO UPDATE
SET setting_value = EXCLUDED.setting_value
RETURNING tenant_id, setting_key, setting_value;
```

`EXCLUDED` represents the row proposed for insertion that hit a conflict. In this example, if the key already exists, the statement updates the value. This is an overwrite policy ordered by DB processing, which is not always business-appropriate.

If you want to preserve the previously created value, `DO NOTHING` is better suited. If the existing record needs to be returned, the application can read it after handling the conflict, depending on isolation and requirements. Do not use `DO UPDATE` just to evade uniqueness errors when overwriting data is not permitted.

### When to Use DO NOTHING?

It fits idempotent initialization operations of the "create if absent" variety:

```sql
INSERT INTO tenant_settings (tenant_id, setting_key, setting_value)
VALUES (7, 'language', 'vi')
ON CONFLICT (tenant_id, setting_key) DO NOTHING;
```

If two workers concurrently initialize configuration, the unique constraint guarantees only one row exists. The other worker does not create a duplicate row and can read the existing configuration to proceed.

Note: `DO NOTHING` only resolves the conflicting insert operation. If the workflow needs to know who the creator was, distinguish "newly created" from "already existed," or emit an event after creation, the application must design results and side effects accordingly.

### Example: One Profile per Customer

```sql
CREATE TABLE customer_profiles (
    customer_id BIGINT PRIMARY KEY,
    display_name TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

INSERT INTO customer_profiles (customer_id, display_name)
VALUES (9001, 'Nguyen An')
ON CONFLICT (customer_id) DO NOTHING;
```

Two requests initializing a profile for the same customer ID may arrive concurrently. The primary key `customer_id` itself is the unique constraint protecting the rule "one profile per customer." One request creates the new profile; the other does not create a duplicate.

If the policy is "newer request always updates display name," `DO UPDATE` can be used, provided you verify every request is authorized to overwrite and write order is appropriate:

```sql
INSERT INTO customer_profiles (customer_id, display_name)
VALUES (9001, 'Nguyen An')
ON CONFLICT (customer_id)
DO UPDATE SET display_name = EXCLUDED.display_name;
```

`DO NOTHING` and `DO UPDATE` have different business meanings. The choice must rely on data ownership and update rules.

## 6. When Conditions Are Complex: Serializable and Business Locks

Not every "only one process may create" rule can be expressed by a single unique column. Sometimes conditions depend on intervals, multiple tables, or complex rules. In such cases, other coordination mechanisms may be required.

### Serializable Isolation

One approach is running both the check and creation inside a `SERIALIZABLE` transaction:

```sql
BEGIN ISOLATION LEVEL SERIALIZABLE;

SELECT id
FROM reservations
WHERE resource_id = 42
  AND status = 'ACTIVE';

-- If no matching record exists:
INSERT INTO reservations (resource_id, status)
VALUES (42, 'ACTIVE');

COMMIT;
```

When two transactions both check a predicate and then both insert, the DBMS can detect dependencies that make the schedule non-serializable and abort one transaction. The application must:

- Catch the serialization failure error.
- Roll back the transaction properly.
- Retry **the entire transaction** with a bounded attempt limit and suitable backoff.
- Ensure side effects outside the transaction are not unintentionally duplicated.

In PostgreSQL, `SERIALIZABLE` uses Serializable Snapshot Isolation. Two transactions can both read an empty predicate and then write different rows; one transaction may be aborted due to a serialization conflict. Predicate and lock handling differ across DBMSs.

If the rule is essentially simple uniqueness, a unique constraint remains more direct and easier to control than serializable.

### Advisory Locks by Business Key

Some DBMSs support advisory locks: locks explicitly requested by the application on a logical key rather than a physical row lock. With PostgreSQL, a transaction-level advisory lock can be used:

```sql
BEGIN;

-- Example: lock the namespace for customer 9001.
SELECT pg_advisory_xact_lock(9001);

SELECT id
FROM customer_profiles
WHERE customer_id = 9001;

-- If absent:
INSERT INTO customer_profiles (customer_id, display_name)
VALUES (9001, 'Nguyen An');

COMMIT;
```

Transactions following the same lock convention pass through the check/create section sequentially. A transaction-level lock is held until the transaction ends. However:

- Every write path capable of creating the same key must acquire the same advisory lock.
- Application-level locks do not replace unique constraints; a code path that forgets to take the lock can still break the invariant.
- Design collision-free key mappings or manage namespaces clearly.
- Pay attention to acquisition order when taking multiple locks to avoid deadlocks.
- Do not hold advisory locks long across network calls or unnecessary processing.

A resilient design can use advisory locks to reduce contention while still keeping a unique constraint as the final data safeguard.

### Coordination Table with Pre-Existing Rows

If locking by a business resource with a stable identifier is needed, the system can pre-create a coordinator row and lock that row. Unlike trying to lock a non-existent business record, the coordinator row already exists and can be locked explicitly.

For example, a `resource_mutex` table has one row per `resource_id`. A transaction acquires a lock on the corresponding row before checking and creating the reservation. This mechanism requires ensuring the coordinator row always exists and all writers obey the same protocol.

This is serialization at the application/DB boundary. The cost is that multiple operations wait on the same coordinator row, even when some operations might be independent. If a simple constraint suffices to protect the data, do not add a lock table merely to lock "non-existent rows."

## 7. Distinguishing Absence Race from Phantom Read and Lost Update

Anomalies may relate without being synonymous:

| Phenomenon | Typical Situation | Core Issue |
|---|---|---|
| **Absence / check-then-act race** | Two transactions both query key K, neither sees a row, then both create it | Contention over the absence of a business key |
| **Phantom read** | A transaction re-runs a predicate query and sees the row set change due to another transaction's insert/delete | The query result set changes |
| **Lost update** | Two transactions read the same existing value, compute new values, and one write overwrites the other's update | Update based on stale data gets overwritten |
| **Unique conflict** | Two transactions concurrently insert a value protected by a unique constraint | DB rejects or handles one operation per conflict policy |

An absence race may be described via phantom/predicate conflicts in certain isolation models, yet in applications it is often named separately to emphasize the "check absent → create new" sequence. If a unique constraint exists, the result is protected even when transaction isolation is lower than serializable.

## 8. Handling Errors, Conflicts, and Retries

When a constraint acts as the protective barrier, the losing request should not blindly treat every error as "already succeeded." The application must interpret errors according to business rules:

- **Username already taken:** return a conflict and ask the user to choose another username.
- **Configuration already exists:** read the existing configuration and continue if that is permitted idempotent behavior.
- **Request-identified record already exists:** may return the prior result if matching the same idempotency key and payload.
- **Serialization failure / deadlock:** roll back and retry the entire transaction when the error is recoverable.
- **Other errors:** do not swallow errors or assume the record already exists.

Do not retry infinitely. Cap retry counts, use exponential backoff with jitter, and monitor conflict rates. Retries must encompass reading decisions and writing, because re-running only the insert statement may not fix stale assumptions used in earlier steps.

### Idempotency Key Differs from Business Key

Both types of keys may be needed together:

- **Business key** such as `username`, `(tenant_id, setting_key)`, or `(resource_id, slot)` enforces the rule against creating two duplicate business entities.
- **Idempotency key** such as `request_id` ensures a request resent due to a timeout does not create extra side effects. The same key must bind to the same intent/payload; the system must persist the result or processing status of the request.

Two different people registering username `lan` are two distinct requests colliding on the same business key. One person clicking the register button repeatedly on a slow network may send multiple requests; an idempotency key identifies retries of the same intent. Unique constraints and idempotency keys solve two different problems.

Example idempotency storage structure:

```sql
CREATE TABLE idempotency_records (
    idempotency_key TEXT PRIMARY KEY,
    response_body JSONB,
    completed_at TIMESTAMPTZ
);
```

A complete workflow also needs to manage `IN_PROGRESS` status, timeouts when a worker crashes, saving results within the appropriate transaction, and defining behavior when the same key arrives with a different payload. Having a primary key alone does not make a complete idempotency protocol.

## 9. Example: Booking Once per Resource and Time Slot

Suppose each resource allows at most one active booking in the same time slot:

```sql
CREATE TABLE reservations (
    id BIGSERIAL PRIMARY KEY,
    resource_id BIGINT NOT NULL,
    slot_start TIMESTAMPTZ NOT NULL,
    status TEXT NOT NULL,
    customer_id BIGINT NOT NULL
);
```

If `ACTIVE` is the sole status that occupies the slot, PostgreSQL supports a unique partial index:

```sql
CREATE UNIQUE INDEX one_active_reservation_per_slot
ON reservations (resource_id, slot_start)
WHERE status = 'ACTIVE';
```

Two requests can both read and see no reservation for resource 42 at the chosen slot. Both try to insert:

```sql
INSERT INTO reservations
    (resource_id, slot_start, status, customer_id)
VALUES
    (42, '2026-12-01 09:00:00+07', 'ACTIVE', 9001);
```

The unique partial index enforces the invariant at write time. Only one `ACTIVE` booking for the pair `(resource_id, slot_start)` can exist. If the losing transaction receives a unique violation, the API can return `409 Conflict` with a message indicating "time slot has already been booked."

When a booking transitions to `CANCELLED`, the partial unique index no longer applies to that row; another `ACTIVE` booking can be created. This rule must match the definition of which statuses count as occupying the slot. If `PENDING` also holds the slot, the index predicate must include that status.

Note on time: if business rules allow booking intervals with overlapping durations, uniqueness on `slot_start` is insufficient. You may need an exclusion constraint with range types in PostgreSQL or an equivalent overlap-detection mechanism. The constraint structure must accurately represent the real temporal invariant.

## 10. How to Check and Diagnose Bugs

When encountering duplicate records or double-created resources, determine:

1. **What is the business key?** One column, multiple columns, normalized values, tenant scope, or a time interval?
2. **Is there a DB constraint?** Inspect primary keys, unique constraints/indexes, partial indexes, and `NULL` handling rules.
3. **When did the two transactions read?** Could both have received an empty result set?
4. **What mechanism arbitrates the insert?** Unique index, upsert, serializable validation, predicate/gap locks, or advisory locks?
5. **How is the conflict result handled?** Return `409`, read the existing record, skip duplicate creation, or retry the entire transaction?
6. **Were side effects duplicated?** Were events emitted, emails sent, payments charged, or external services called before knowing which transaction won?
7. **Is there real concurrency testing?** Two independent connections must start nearly simultaneously or be synchronized enough to reproduce the race window.

Tests should verify both sides: a single record exists after two competing requests, and the application returns appropriate outcomes for the winning and losing requests. Counting rows after running twice sequentially does not reproduce a race condition.

## 11. Common Misconceptions

**"Both SELECTs returned empty, so both have the right to create."** No. An empty result only says the transaction did not see the row in its snapshot; it does not grant exclusive ownership over that key.

**"Putting BEGIN/COMMIT around SELECT and INSERT is enough."** Not necessarily. A transaction protects each request's scope, yet does not automatically eliminate races between requests.

**"SELECT FOR UPDATE always locks non-existent rows too."** False in PostgreSQL when the query returns no rows; other DBMSs may have specific range/predicate locking mechanisms.

**"Checking existence in the backend is enough."** The backend still handles multiple concurrent requests. Application checks must be paired with constraints or an arbitration protocol at the storage layer.

**"ON CONFLICT works without any unique constraint."** No. The DBMS needs an appropriate unique/exclusion constraint or arbiter to detect conflicts.

**"DO UPDATE is always safer than DO NOTHING."** No. `DO UPDATE` can overwrite existing data; overwrite policies must be permitted by business rules.

**"Serializable means there will never be errors."** No. The DBMS can abort a transaction to preserve serial schedules; the application still needs to handle serialization failures and retries.

**"Retrying the insert is enough."** Not always. If logic before the insert depended on read data or already performed side effects, retry boundaries and idempotency must be redesigned.

## 12. Key Takeaways

The bug of "reading that a row does not exist and concurrently creating it" stems from the fact that **absence is also a condition multiple transactions can observe simultaneously**, yet an empty read confers no exclusive right to create the record.

For simple uniqueness rules, the direct defense is declaring a `PRIMARY KEY` or `UNIQUE` matching the business key, then using insert/upsert and handling conflicts. For more complex conditions, consider serializable isolation, predicate/range locks, advisory locks, or pre-existing coordinator rows; verify whether every writer adheres to the same protocol.

What proves decisive is that **the DB or coordination mechanism must arbitrate contention at the point of creation**, while the application must interpret success, conflict, retry, and side effects according to business rules.
