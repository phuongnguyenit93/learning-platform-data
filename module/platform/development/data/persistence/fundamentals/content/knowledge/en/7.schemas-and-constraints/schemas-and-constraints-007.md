# Why Check-Before-Write Does Not Replace Unique Constraints

In the **Schemas and Constraints** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module, a very common design mistake is: a Java application runs a `SELECT` to check that a value does not yet exist, then runs `INSERT` and trusts the value can never be duplicated. That approach looks right in sequential tests, yet fails when requests run concurrently, when multiple instances operate, or when data is written via batch jobs and admin tools.

**Check-before-write** is helpful for displaying early warnings, but a **unique constraint (`UNIQUE` constraint / unique index) at the authoritative write store** is the primary safeguard for the invariant "no two records may share the same business key within the defined scope."

This lesson connects key selection, schema definition, queries, and indexes with ACID, isolation, concurrency control, Java/JDBC repositories, retries, schema evolution, security, and data recovery.

**After this lesson, learners can:**

- Accurately explain *time-of-check to time-of-use* (TOCTOU) bugs when two requests check and write concurrently.
- Select the **uniqueness scope** per business rules: global, per-tenant, state-based, or across a field combination.
- Use `UNIQUE`, unique indexes, and `INSERT ... ON CONFLICT` to enforce invariants at the database.
- Distinguish uniqueness conflicts, connection errors during commit, idempotency, and concurrent update conflicts.
- Design multi-transaction tests, migrations, and observability to prove constraints hold under load.

## 1. A Case That Looks Safe but Is Not

An application allows each tenant to register **at most one account per normalized email**. A developer writes:

~~~java
// Illustrative buggy code; DO NOT use as a uniqueness mechanism.
if (!userRepository.existsByTenantAndEmail(tenantId, emailCanonical)) {
    userRepository.insert(tenantId, emailCanonical);
    return "CREATED";
}
return "EMAIL_ALREADY_EXISTS";
~~~

When testing one request at a time, this logic looks sensible. Yet `exists` and `insert` are **two separate actions**. Between them, system state can change.

| Order | Request A | Request B |
| --- | --- | --- |
| T1 | `SELECT` email, result: not found | |
| T2 | | `SELECT` same email, result: not found |
| T3 | `INSERT` email succeeds | |
| T4 | | `INSERT` same email succeeds **if unconstrained** |
| T5 | Commit | Commit |
| Result | One account | A second duplicate-email account |

~~~mermaid
sequenceDiagram
    participant A as Request A
    participant DB as Database without UNIQUE
    participant B as Request B
    A->>DB: SELECT email?
    DB-->>A: Does not exist
    B->>DB: SELECT email?
    DB-->>B: Does not exist
    A->>DB: INSERT email
    DB-->>A: Success
    B->>DB: INSERT email
    DB-->>B: Success
    Note over A,B: Two duplicate records were accepted
~~~

This is a **TOCTOU** bug: a condition true at *check time* is no longer guaranteed true at *use time*. Even a few milliseconds of latency opens a contention window. Running multiple Java pods or workers makes the bug more frequent, though two concurrent threads alone are enough.

**Business invariant to protect:** for a given tenant and normalized email, the number of account rows falling within the uniqueness scope must **never exceed one**. State the invariant before writing SQL.

## 2. Why Adding a Transaction Alone Does Not Automatically Fix It

A common reaction is wrapping both `SELECT` and `INSERT` in a single transaction:

~~~sql
BEGIN;

SELECT user_id
FROM user_account
WHERE tenant_id = :tenant_id
  AND email_canonical = :email;

-- If no rows returned:
INSERT INTO user_account(user_id, tenant_id, email_canonical)
VALUES (:user_id, :tenant_id, :email);

COMMIT;
~~~

This is **not enough** at common isolation levels like `READ COMMITTED`. Both transactions can observe "no rows yet" and both insert unless the database has a constraint or another strong synchronization mechanism.

### 2.1. "Quick Fixes" That Still Have Gaps

| Attempt | Why It Is Not a General Uniqueness Guarantee |
| --- | --- |
| Re-checking right before INSERT | A gap still exists between the final check and the write statement |
| Using `synchronized` in Java | Locks only inside one JVM; does not block other instances, import jobs, or raw SQL |
| Reading from a cache or read replica | Cache/replica can be stale; does not confirm latest state at the write store |
| `SELECT ... FOR UPDATE` on the row to be created | When the row **does not exist yet**, there is usually no row to lock; gap/range locking depends on DBMS and isolation |
| Raising isolation level without understanding semantics | Some engines detect conflicts yet require proper retries; costs and guarantees vary across DBMSs |
| Distributed locks without UNIQUE | Hard to ensure all write paths acquire locks, handle lease expiry, and fence; lock service can fail |

**Serializable isolation** in supporting databases can prevent or detect non-serializable schedules when all operations follow the protocol, yet the application must handle **serialization failures** and safely retry entire transactions. Nor does this make uniqueness rules redundant: declaring `UNIQUE` directly expresses the invariant at storage, covers every constrained write path, and is generally easier to verify.

## 3. Declaring Uniqueness in the Schema

PostgreSQL example for a multi-tenant application:

~~~sql
CREATE TABLE user_account (
    user_id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    email_canonical TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT ck_email_not_blank
        CHECK (length(btrim(email_canonical)) > 0),
    CONSTRAINT uq_user_tenant_email
        UNIQUE (tenant_id, email_canonical)
);
~~~

The constraint `uq_user_tenant_email` guarantees no two rows share the **same pair** `(tenant_id, email_canonical)` under database comparison rules. When two transactions simultaneously `INSERT` that key pair, the database coordinates checks via its unique index/write mechanism; **two violating rows cannot both commit**. One may wait on the other's outcome, then receive a uniqueness error or conflict resolution depending on the statement.

~~~mermaid
sequenceDiagram
    participant A as Request A
    participant DB as Database with UNIQUE
    participant B as Request B
    A->>DB: INSERT (tenant, email)
    B->>DB: INSERT same (tenant, email)
    DB-->>A: Commit succeeds
    DB-->>B: Unique key conflict
    Note over A,B: Only one business key entry is accepted
~~~

The diagram shows **one possible outcome**: A wins, B hits a conflict. In reality, the winner depends on execution scheduling; if A rolls back, B can proceed and succeed. What matters is that post-commit state never violates the constraint.

### 3.1. How Unique Keys Differ from Primary Keys

- **`PRIMARY KEY`:** identifies each row, cannot be `NULL`, and a table normally has one primary key constraint (which may span multiple columns).
- **`UNIQUE`:** protects one or more additional business keys; a table can have multiple UNIQUE constraints.
- **Unique index:** an index structure enforcing uniqueness; depending on the DBMS, it can also support expressions or filter predicates that standard `UNIQUE` constraints cannot express directly.

In the example, `user_id` is a stable technical identifier, while `(tenant_id, email_canonical)` is the business key. Do not treat email as the permanent ID for all relationships: users can change emails, whereas history and foreign keys must still point to the same `user_id`.

### 3.2. Uniqueness Scope Must Come from the Business

| Requirement | Key / Condition to Consider |
| --- | --- |
| One active email per tenant | `(tenant_id, email_canonical)` with appropriate active predicate |
| Product code unique within a store | `(store_id, product_code)` |
| Order code unique system-wide | `order_code` or globally unique issued ID |
| Process each external event once | `(provider, provider_event_id)` |
| Coupon code unique within a campaign | `(campaign_id, coupon_code)` |

Placing a global `UNIQUE(email_canonical)` when email only needs to be unique **within a tenant** wrongly rejects valid data. Conversely, placing `UNIQUE(tenant_id, email_canonical)` when email must be globally unique allows cross-tenant duplicates. **Getting the scope right is just as important as having the constraint.**

## 4. Input Normalization: Two Different Strings Can Be One Business Value

Suppose the system considers `User@Example.com` and `user@example.com` the same login email. If you rely on `UNIQUE(email)` while storing unnormalized strings, database comparisons might allow both.

Decisions to publish explicitly:

1. Trim surrounding whitespace on input?
2. Case-insensitive comparison rules?
3. For Unicode, is character-form normalization or a specific collation needed?
4. For emails, how are domains, `+` tags, and local parts handled? Never arbitrarily merge two addresses just because some email providers have custom rules.
5. If data arrives from external systems, do all write paths apply the same rules?

**Model A:** the application service normalizes into `email_canonical`, and the database enforces `UNIQUE(tenant_id, email_canonical)`. Test all write paths, imports, and migrations so none bypass normalization.

**Model B:** use an expression-based unique index where supported by the DBMS. For example, in PostgreSQL when business rules *only* require trimming outer whitespace and lowercasing per DB semantics:

~~~sql
CREATE UNIQUE INDEX uq_user_tenant_email_folded
ON user_account (tenant_id, lower(btrim(email_canonical)));
~~~

This illustrates an **expression unique index**; it is not recommended to run alongside `uq_user_tenant_email` simultaneously in every system. Nor does it solve all Unicode normalization, email addressing, or collation subtleties on its own. To avoid inconsistency, pick **one explicit canonicalization contract**, add matching constraints, and audit stored rows before applying the index.

## 5. NULL Values, Optional Columns, and Soft Deletes

### 5.1. UNIQUE and NULL

Never assume `UNIQUE(nullable_column)` means "at most one row may be `NULL`." In PostgreSQL and many DBMSs, `NULL` values are treated as **distinct during uniqueness checks by default**, so multiple rows with `NULL` are permitted. Some DBMSs or settings differ.

If a business key is **mandatory**, pair `NOT NULL` with `UNIQUE`. If you genuinely want `NULL` treated as a colliding value, PostgreSQL 15+ offers `UNIQUE NULLS NOT DISTINCT`; verify engine version and business needs before using it. Never replace `NULL` with empty strings arbitrarily to "work around" constraints.

### 5.2. Unique Only Among Active Records

A customer might register a new account using the email of a soft-deleted account while historical account records are preserved. An unconditional unique key would block reuse. You can model this with a **partial unique index** in PostgreSQL:

~~~sql
CREATE TABLE customer_account (
    account_id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    email_canonical TEXT NOT NULL,
    deleted_at TIMESTAMPTZ
);

CREATE UNIQUE INDEX uq_customer_active_email
ON customer_account (tenant_id, email_canonical)
WHERE deleted_at IS NULL;
~~~

This protects **non-soft-deleted accounts** while allowing multiple old deleted rows to share the same email. If restoring a soft-deleted account after its email has been reused, setting `deleted_at` back to `NULL` will be rejected: that is the **intended** outcome of the invariant and requires a restore-conflict workflow.

**Note:** a partial unique index differs from a standard `UNIQUE constraint`. With `ON CONFLICT`, the conflict target must match the index and predicate; you cannot blindly pass a partial index name to `ON CONFLICT ON CONSTRAINT`. Index predicates should rely on stored state, not dynamic clock calls like `now()` to treat records as implicitly expired.

### 5.3. A Seat Has Only One Active Hold

In ticketing, the rule is typically "a seat cannot have two **active** holds," not "each seat can only ever have one transaction in history."

~~~sql
CREATE TABLE seat_hold (
    hold_id UUID PRIMARY KEY,
    event_id UUID NOT NULL,
    seat_code TEXT NOT NULL,
    state TEXT NOT NULL CHECK (
        state IN ('HELD', 'CONFIRMED', 'EXPIRED', 'CANCELLED')
    ),
    expires_at TIMESTAMPTZ
);

CREATE UNIQUE INDEX uq_seat_occupied
ON seat_hold (event_id, seat_code)
WHERE state IN ('HELD', 'CONFIRMED');
~~~

When a hold expires, an authoritative worker or transaction must transition `HELD → EXPIRED` **before** a new hold is allowed. A row still in `HELD` continues holding the key even after `expires_at` passes; this avoids indexes depending silently on dynamic clocks. The application must handle expiration jobs, retries, and edge cases where a customer pays right at the deadline using consistent transactions.

**Limitation:** unique indexes fit "one active key" invariants. For complex invariants like *two room bookings cannot overlap in time*, equality `UNIQUE(room_id, start_time)` is not enough; an exclusion constraint, locking/transaction, or specialized booking model may be needed depending on DBMS.

## 6. Safe Writes: INSERT, Conflict Handling, and UPSERT

### 6.1. Let the Database Decide; Do Not Treat SELECT as Permission to Write

With `user_account` having `uq_user_tenant_email`, you can issue:

~~~sql
INSERT INTO user_account(user_id, tenant_id, email_canonical)
VALUES (:user_id, :tenant_id, :email);
~~~

The application issues the write and the database enforces the constraint. If the key exists, PostgreSQL typically returns **SQLSTATE `23505` (unique_violation)**. This is a **data conflict**, not necessarily an infrastructure failure.

However, `23505` can come from **any unique constraint** on the statement, such as a `user_id` collision or email collision. Never rely solely on SQLSTATE to report "email already exists" without knowing which constraint failed. Inspect driver error metadata for the constraint name, or write SQL specifying the conflict target as shown next.

### 6.2. INSERT ... ON CONFLICT DO NOTHING

In PostgreSQL, when returning a clear outcome for an already-used email:

~~~sql
INSERT INTO user_account(user_id, tenant_id, email_canonical)
VALUES (:user_id, :tenant_id, :email)
ON CONFLICT ON CONSTRAINT uq_user_tenant_email
DO NOTHING
RETURNING user_id;
~~~

- If created, `RETURNING` yields the new `user_id`.
- If a conflict occurs specifically on `uq_user_tenant_email`, `DO NOTHING` inserts nothing and returns no rows.
- Errors on other constraints or infrastructure failures **are not silently swallowed** by this conflict target.

In account registration, never automatically return the conflicting account's ID to the requester: enforce identity verification and account-enumeration protections. Nor does `DO NOTHING` prove two requests share the same business payload, so it is not a complete idempotency mechanism.

### 6.3. UPSERT Does Not Mean "Safe to Overwrite"

`ON CONFLICT ... DO UPDATE` is very useful for intentional updates, such as counters or key-based synchronization. Yet using it in registration without authorization checks could let a new request overwrite someone else's existing profile.

Distinguish intents:

| Business Intent | Appropriate Handling |
| --- | --- |
| Create new; reject on duplicate key | `INSERT` with `UNIQUE`, catch conflict or `DO NOTHING` |
| Same request resent after connection drop | Idempotency key, look up prior outcome; never merge by email |
| Update authenticated account | `UPDATE` checking owner/permissions and version |
| Ingest from an authoritative source via upsert | Explicitly designed merge, version, and conflict rules |

## 7. Java/JDBC: Deliberate Conflict Result Mapping

This Java 17+ example uses PostgreSQL and `PreparedStatement`. The system assumes the tenant is authenticated, email format is validated, and **`emailCanonical` is normalized under a unified policy** before calling the repository:

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.UUID;
import javax.sql.DataSource;

public final class UserRegistrationRepository {
    public enum Outcome { CREATED, EMAIL_TAKEN }

    private final DataSource dataSource;

    public UserRegistrationRepository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public Outcome create(UUID tenantId, UUID newUserId, String emailCanonical)
            throws SQLException {
        String sql = """
                INSERT INTO user_account
                    (user_id, tenant_id, email_canonical)
                VALUES (?, ?, ?)
                ON CONFLICT ON CONSTRAINT uq_user_tenant_email
                DO NOTHING
                RETURNING user_id
                """;

        // A single statement is atomic and protected by UNIQUE.
        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setObject(1, newUserId);
            statement.setObject(2, tenantId);
            statement.setString(3, emailCanonical);

            try (ResultSet result = statement.executeQuery()) {
                if (result.next()) {
                    return Outcome.CREATED;
                }
                return Outcome.EMAIL_TAKEN;
            }
        }
    }
}
~~~

This method needs no extra pre-check `SELECT`. **The conflict outcome is an expected result**, while connection failures, other constraint errors, or SQL errors throw `SQLException` for the application layer to classify and handle.

This illustrates **a single-row insert**. When registration must also create a profile, audit log, and outbox event together, put all dependent commands in a single transaction. If ORM/JPA is used instead of JDBC, you still need a database unique constraint; Spring Data's `existsBy...` is only an upfront helper and does not protect the invariant under concurrent load.

### 7.1. When to Return 409 vs. Other Errors

| Scenario | API Handling |
| --- | --- |
| Duplicate email within defined scope | Typically `409 Conflict` if API permits disclosing; public signups may use generic messages to avoid account enumeration |
| Malformed email field | `400 Bad Request` or validation error code per contract |
| Duplicate `user_id` from ID generation/config bug | Never misreport as "email already exists"; log and investigate |
| Database connection timeout | Infrastructure/transient error, not a uniqueness conflict |
| Client loses connection right at commit | Outcome uncertain from client perspective; reconcile via request ID |

Uniqueness errors should be detected via **structured error codes/constraint names** rather than matching database error message text; message text can vary by version, locale, or driver.

## 8. Uniqueness Differs from Idempotency and Optimistic Locking

These three concepts often appear together yet solve three different problems:

| Mechanism | Invariant Protected | Example |
| --- | --- | --- |
| **UNIQUE** | No two rows share the defined business key | Within a tenant, normalized email does not repeat |
| **Idempotency** | Retrying **the same intent** does not duplicate business effects | Same `request_id` for signup/payment returns the same outcome |
| **Optimistic locking** | Never silently overwrite state modified since read time | `UPDATE ... WHERE version = :expected_version` |

Two requests with the same email from **different users or different intents** do not magically become an idempotent retry. Conversely, two submissions with the same `request_id` but different payloads must be rejected as a conflict rather than blindly returning success.

A design can use a processed-requests table:

~~~sql
CREATE TABLE processed_registration (
    tenant_id UUID NOT NULL,
    request_id UUID NOT NULL,
    payload_hash TEXT NOT NULL,
    user_id UUID NOT NULL REFERENCES user_account(user_id),
    PRIMARY KEY (tenant_id, request_id)
);
~~~

The application service must create the user and record `request_id`/payload hash in the **same transaction**. On retry, look up the prior result by `(tenant_id, request_id)`, compare the hash/validated attributes, and either return the previous outcome or reject on payload mismatch. Request matching and conflict handling must be designed atomically; **a table with a unique request ID does not automatically make the whole flow idempotent**.

### 8.1. Two UPDATE Operations Can Also Collide on UNIQUE

Suppose A and B own separate accounts and simultaneously update their emails to `new@example.com`. Even without creating new rows, the two `UPDATE` statements contend for the unique key. The database must reject a violating outcome.

When combining state updates with version checks, a statement might verify:

~~~sql
UPDATE user_account
SET email_canonical = :new_email
WHERE user_id = :user_id
  AND tenant_id = :tenant_id
  AND version = :expected_version;
~~~

This **assumes** the table has a `version` column and the application increments it on actual updates; it is a predicate pattern, not complete SQL for section 3's schema. In a real system, include `version = version + 1` in `SET` and check the affected row count. **Optimistic locking does not replace UNIQUE**: version prevents overwriting the same row, while UNIQUE prevents conflicts across distinct rows.

## 9. Limitations of Unique Constraints

A unique constraint cannot replace full data design:

- **Right scope:** if uniqueness is conditional on active status, model active state cleanly and guard state transitions; `CHECK` or secondary keys may still be needed.
- **Right comparison:** canonicalization, collation, and `NULL` must match business rules.
- **Right boundary:** a unique index in one database cannot guarantee global uniqueness if services write independently.
- **Right invariant:** non-overlapping room bookings, non-negative stock, or balanced money transfers cannot be solved by unique emails alone.
- **Right permissions:** uniqueness does not control who can create, view, or edit a row.

When multiple primaries accept independent writes or regions replicate asynchronously, **never assume two local unique indexes yield instant global uniqueness**. Choose an authoritative write point, key partitioning, distributed protocol, or a store offering appropriate global uniqueness guarantees.

In event-driven systems, each consumer can use UNIQUE on `(source, event_id)` to support deduplication **within its own store**. Even then, external interactions still require outbox/inbox designs, retries, and per-step observability.

## 10. Migration: Adding UNIQUE to Existing Data

If a table already holds duplicate rows, adding a constraint fails. Never delete "duplicate" rows before confirming whether they carry distinct business meaning.

### 10.1. Surveying and Classifying Data

~~~sql
-- Duplicate groups by the intended business key:
SELECT tenant_id, email_canonical, COUNT(*) AS occurrences
FROM user_account
GROUP BY tenant_id, email_canonical
HAVING COUNT(*) > 1
ORDER BY occurrences DESC;
~~~

If the old schema stored uncanonicalized emails, also check which groups will collide **after** applying the new normalization rules. Inspect empty strings, `NULL`s, whitespace, casing, and Unicode in historical records.

Remediation may involve verifying account ownership, audited merges, re-keying editable records, preserving required history, and updating foreign keys. For personal or transactional data, obtain business-owner sign-off on deduplication policies.

### 10.2. Rolling Out the Constraint Without Reopening a Duplicate Window

A sound plan:

1. Define keys and normalization; verify exact table, tenant scope, and active predicate.
2. Ensure current write paths follow the contract; log and handle discovered conflicts.
3. Clean historical data with auditing and before/after reconciliation.
4. Establish a safe index/constraint rollout for large data, accounting for concurrent writes during index builds.
5. Verify with concurrency tests, query plans, and JDBC/ORM error mapping checks.
6. Monitor conflict rates and remove unnecessary pre-check layers, or keep them solely for UX.

In PostgreSQL, `CREATE UNIQUE INDEX CONCURRENTLY` can reduce write blocking in certain scenarios, yet it **cannot run inside a standard transaction block**, can fail if concurrent duplicates appear while building, and can leave an invalid index requiring cleanup. Never treat it as "a completely risk-free online command." Schedule it, monitor progress, and prepare a rollback plan.

For continuously busy transactional systems, migration details depend on table size, write throughput, and database version. Test on representative data and verify acceptable lock durations.

## 11. Concurrency Testing: Proving Two Duplicates Cannot Slip Through

A test sending 100 requests sequentially will miss TOCTOU bugs. You need **multiple independent connections and transactions** competing on the same business key:

1. Prepare a test tenant and an unused canonical email.
2. Launch 20–50 tasks with independent database connections, using a start barrier to submit creates nearly simultaneously.
3. Give each task a fresh `user_id` while sharing the same `tenant_id` and `email_canonical`.
4. Wait for all tasks to finish; classify `CREATED`, conflicts, timeouts, and unexpected errors.
5. Query the database to confirm **exactly one committed row** exists for the key pair; confirm losing tasks created no side effects or duplicate events.
6. Repeat for cross-tenant cases, case variations, null emails, soft-delete/restore, and email changes via UPDATE.

Example verification query:

~~~sql
SELECT COUNT(*) AS matching_rows
FROM user_account
WHERE tenant_id = :tenant_id
  AND email_canonical = :email;
-- Expected: 1 after all tasks and transactions complete.
~~~

### 11.1. Essential Test Cases

| Case | What to Observe |
| --- | --- |
| Two concurrent INSERTs with same key | Only one record accepted; the other receives conflict or explicit no-op |
| Two INSERTs with same email in two tenants | Both succeed when key is `(tenant_id, email)` |
| Two UPDATEs from different users to same email | Both cannot commit duplicate emails |
| Batch/import write bypassing Java API | Database still blocks uniqueness violation |
| System using cache or lagging read replica | Pre-check may be stale, yet write still protects invariant |
| Retry same request ID after connection drop on commit | No duplicate side effects; state is reconciled |
| Create account after old account is soft-deleted | Matches active-record uniqueness rules |
| Restore old account while email is in use | Raises conflict; never overwrites or bypasses constraint |
| Run migration against historical duplicates | Lists conflicts cleanly and completes only once uniqueness verifies |

Track conflict rates, lock/index waits, rollback rates, retries, and p95/p99 latency. Rising conflicts do not automatically mean a database bug; users may simply be contending on a key. However, infinite retries or returning `500` on every conflict harms load and user experience.

## 12. Security, Backup, and Recovery

Uniqueness is not just data hygiene:

- **Sensitive information:** signup APIs may avoid confirming whether an email already exists to prevent account enumeration. Even when responses stay generic, the database must still enforce the constraint.
- **Write privileges:** do not let admin jobs or APIs bypass constraints as a "quick fix" without clear policy; all writes must go through authoritative checks.
- **Auditing:** log conflict type, constraint, and request/correlation ID as needed; exclude passwords, tokens, and unnecessary personal data from logs.
- **Backup/restore:** take a consistent recovery snapshot before data migrations and test restoring it. Replicas do not replace backups; duplicate updates or accidental deletes replicate too.
- **Schema evolution:** when changing uniqueness keys, roll out in stages compatible with multiple app versions and clean data before tightening constraints.
- **Recovery after commit failure:** transaction outcome can look uncertain to the client, so reconcile via idempotency/business keys rather than minting a new request ID and hoping UNIQUE solves all business logic.

## 13. Case Study

A ticketing system has a Java app, PostgreSQL, and three API instances. Current code:

~~~text
if (!seatHoldRepository.exists(eventId, seatCode)) {
    seatHoldRepository.save(newHold);
    return SUCCESS;
}
return SEAT_TAKEN;
~~~

When tickets go on sale, many users try to reserve seat `A12` simultaneously. The system also supports expiring holds after 10 minutes, confirming holds on payment, and preserving cancelled/expired hold history.

**Tasks:**

1. Show an execution schedule causing two users to both receive `SUCCESS` when no constraint exists.
2. Define clearly which statuses count toward "a seat cannot have two **active** holds."
3. Propose the table and partial unique index (for PostgreSQL), or a verified equivalent mechanism.
4. Explain what happens when the hold deadline passes while the row still has state `HELD`.
5. Design the payment confirmation and hold transition transaction so two owners cannot be created under contention.
6. Distinguish constraint violations from database timeouts and from retries carrying the same `request_id`.
7. List at least five concurrency or recovery tests.

**Solution approach:** create a conditional unique key on `(event_id, seat_code)` covering states `HELD` and `CONFIRMED`. An expiration transaction must move `HELD` to `EXPIRED` before the seat can be held again. Every request carries a stable ID and reports success only after transaction confirmation; payment callback handling must be idempotent, checking state and expiration inside the same authoritative concurrency control. Pre-checks can still help the UI show "looks available," while **final outcomes are always decided by the constrained write path**.

## 14. Implementation Checklist

- [ ] Clearly documented the uniqueness invariant, its **scope**, and included statuses.
- [ ] All business keys are normalized and compared consistently per published rules.
- [ ] `PRIMARY KEY`, `UNIQUE`/unique index, `NOT NULL`, and related constraints reside at the authoritative write store.
- [ ] Never rely on `exists`, `SELECT`, or caches as proof that a subsequent INSERT is safe.
- [ ] Java/JDBC/ORM cleanly separates constraint conflicts, validation errors, infrastructure failures, and unknown commit outcomes.
- [ ] Dedicated idempotency exists where retries can duplicate effects; idempotency keys are not conflated with emails or business keys.
- [ ] For soft deletes, partial indexes, and restores, key reuse rules are defined.
- [ ] UPDATE operations are tested when two distinct rows compete for the same value.
- [ ] Migrations adding uniqueness include duplicate discovery and concurrent-write handling.
- [ ] Concurrency tests ran across multiple connections verifying **post-commit** state.
- [ ] Monitoring tracks conflicts, lock waits, rollbacks, retries, and p95/p99 impact.
- [ ] API response security, auditing, and backup/restore plans continue to satisfy business requirements.

**Takeaway:** A `SELECT` returning "not found" only proves **no row was visible at that instant and observation level**—it grants no exclusive right to the subsequent `INSERT`. **A `UNIQUE` constraint at the authoritative database** protects uniqueness across concurrent writes, while pre-checks merely assist UX. Reliable Java persistence combines properly scoped unique constraints, conflict handling, transactions, idempotency, migrations, and concurrency testing.
