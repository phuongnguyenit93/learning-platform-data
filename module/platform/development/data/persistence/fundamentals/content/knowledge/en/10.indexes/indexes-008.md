# Unique Indexes and Their Role in Protecting Data

> **Chapter:** Indexes  
> **Scope:** `DATA_PERSISTENCE_FUNDAMENTALS` — data model, schema, and query design for Java applications; understanding how indexes relate to transactions, isolation, concurrency control, schema evolution, security, and persistence operations.

## Learning Objectives

After this lesson, learners will be able to:

1. Distinguish a **unique index**, a **unique constraint**, and a **primary key**.
2. Correctly determine the business value that must be unique, the scope of uniqueness, and how to handle `NULL`, letter case, normalized data, or soft-deleted records.
3. Explain why checking for existence before writing fails to prevent duplicate inserts under concurrent transactions.
4. Design write operations and handle unique-violation errors in Java without breaking transaction boundaries.
5. Roll out constraints on tables with existing data, and evaluate their performance cost and protection limits.

## 1. Why Do Applications Need Unique Indexes?

Suppose a sales system mandates that each invoice of a store has a unique invoice number. If the same store ends up with two rows carrying `INV-2026-042`, reconciliation, payment collection, and refunds become ambiguous. This is a **data invariant**: after any successful write, there must never exist two invoices with the same `(store_id, invoice_no)` pair.

Checking in the UI or service layer gives early feedback, yet cannot protect the invariant. Two requests can both read that the number does not yet exist and both proceed to insert. Consistency rules must be enforced at the storage layer, where competing transactions meet.

A **unique index** is an index structure used by the database to reject creating two identical index keys, according to the DBMS's comparison and `NULL` handling rules. Beyond fast lookups, it serves as an integrity enforcement mechanism on `INSERT` or `UPDATE`.

PostgreSQL example:

```sql
CREATE TABLE invoice (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    store_id BIGINT NOT NULL,
    invoice_no VARCHAR(50) NOT NULL,
    amount NUMERIC(14, 2) NOT NULL CHECK (amount >= 0),
    CONSTRAINT uq_invoice_store_no UNIQUE (store_id, invoice_no)
);

INSERT INTO invoice (store_id, invoice_no, amount)
VALUES (10, 'INV-2026-042', 850000);

-- Same store + same number: rejected for violating uq_invoice_store_no.
INSERT INTO invoice (store_id, invoice_no, amount)
VALUES (10, 'INV-2026-042', 120000);

-- Different store: valid because uniqueness is scoped per store_id.
INSERT INTO invoice (store_id, invoice_no, amount)
VALUES (20, 'INV-2026-042', 120000);
```

The chosen key must reflect the business rule. If `invoice_no` must be unique **system-wide**, `(store_id, invoice_no)` is too permissive; if unique only **within a store**, `UNIQUE(invoice_no)` is too strict.

## 2. Unique Index, `UNIQUE` Constraint, and `PRIMARY KEY`

| Mechanism | Primary meaning | Key points to remember |
| --- | --- | --- |
| Regular index (`INDEX`) | Supports lookup, filtering, sorting, or joins | Allows duplicate key values. |
| Unique index (`UNIQUE INDEX`) | Supports queries and prevents duplicate index keys | Can apply to expressions or conditional row subsets, depending on the DBMS. |
| `UNIQUE` constraint | Declares an integrity rule in the schema | In PostgreSQL, the DBMS automatically creates a unique B-tree index to enforce the constraint. |
| `PRIMARY KEY` | Uniquely identifies each row | Implies `UNIQUE` and `NOT NULL`; each table has at most one primary key declaration, which may span multiple columns. |

In PostgreSQL, both approaches below prevent duplicate `code` values on rows with non-`NULL` keys, while expressing different administrative intents:

```sql
-- Use when the rule is a table-level data constraint.
ALTER TABLE product
    ADD CONSTRAINT uq_product_code UNIQUE (code);

-- Use when specific index features are needed, such as an expression.
CREATE UNIQUE INDEX ux_product_code_lower
    ON product (lower(code));
```

These two commands illustrate **two design options**: do not blindly apply both to the same key, as that creates redundant structures and increases write overhead. For ordinary business rules, declaring `UNIQUE` as a constraint states intent more clearly; use a unique index directly when expressions, filters, or specialized index structures are required.

A `UNIQUE` constraint does not replace `FOREIGN KEY`, `CHECK`, cross-row business rules, or authorization mechanisms. For example, `UNIQUE(invoice_no)` does not verify that the invoice belongs to a valid customer, was paid properly, or was created by an authorized user.

## 3. Choosing the Right Business Unique Key

### 3.1. Single-Column Keys and Composite Keys

Common cases:

| Business rule | Proposed key | Reason |
| --- | --- | --- |
| Each product has one system-wide SKU | `(sku)` | SKU is a global code. |
| A customer cannot reuse their own order code | `(customer_id, order_code)` | Code is unique only within a customer's scope. |
| Each account has one username within a tenant | `(tenant_id, username_key)` | Allows the same username across different tenants. |
| Do not process the same payment request twice from a partner | `(partner_id, idempotency_key)` | Prevents duplicate creation on API retries when keys are reused. |

Example multi-tenant account table:

```sql
CREATE TABLE app_user (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    email VARCHAR(320) NOT NULL,
    email_key VARCHAR(320) NOT NULL,
    deleted_at TIMESTAMPTZ,
    CONSTRAINT uq_app_user_tenant_email_key UNIQUE (tenant_id, email_key)
);
```

`id` is a stable technical identifier; `(tenant_id, email_key)` is a **business key** that may change according to policy. Do not replace `id` with email if accounts may later change their email addresses. In queries, column order in a composite index also affects index usability: `(tenant_id, email_key)` fits queries filtering by tenant and then email. Two columns participating in the same uniqueness rule does not mean both column orders deliver identical query performance.

### 3.2. How Is Data Compared?

A unique index compares **stored key values or index expression results**; it does not automatically understand what counts as the same person or same email. Pairs like `An@Example.com` and `an@example.com`, phone numbers `090...` and `+84...`, or Unicode strings with different representations may be business-equivalent yet compare differently in the database.

Lock down a **normalization policy** right at the persistence boundary:

- Trim insignificant whitespace per input policy; handle letter case and Unicode normalization consistently where appropriate.
- For phone numbers, resolve country context and normalize to a uniform format such as E.164 after validation.
- For email addresses, define the product's case rule and avoid arbitrarily applying provider-specific transformations such as stripping dots or `+` suffixes.
- If storing both the display value and the normalized key (`email`, `email_key`), every write path must keep them consistent; consider generated columns or expression indexes if the DBMS supports the exact normalization needed.

For instance, PostgreSQL can create a unique index on `lower(email)`:

```sql
CREATE UNIQUE INDEX ux_app_user_tenant_lower_email
    ON app_user (tenant_id, lower(email));
```

This is an **alternative** to a normalized `email_key` column, not an index to tack onto the same table mechanically. `lower()` performs case folding per PostgreSQL's active collation rules; it does not fully solve all Unicode, whitespace, or email address rules. Collations and version/configuration differences in string comparison must be reviewed across environments.

### 3.3. `NULL` Does Not Mean the Same Thing in Every DBMS

In PostgreSQL, with a standard `UNIQUE(email)`, multiple rows with `email IS NULL` can coexist because `NULL` values are treated as distinct by default during uniqueness checks. MySQL also generally permits multiple `NULL` values in a unique index; SQL Server behaves differently in equivalent scenarios. **Never write applications relying on one universal assumption across all DBMSs.**

If every account must have an email, pair `NOT NULL` with `UNIQUE`. If multiple rows with empty email are intended, document that intent clearly. PostgreSQL 15 and later support `NULLS NOT DISTINCT` to treat `NULL` values as equal when enforcing uniqueness:

```sql
-- PostgreSQL 15+: at most one row may have a NULL recovery_token.
ALTER TABLE recovery_request
    ADD CONSTRAINT uq_recovery_token
    UNIQUE NULLS NOT DISTINCT (recovery_token);
```

This example makes sense only if you genuinely want to restrict even `NULL` values table-wide; for recovery requests that do not yet have a token, that rule would be too strict. Before choosing syntax, state the rule in plain words and test cases involving `NULL`.

### 3.4. Soft Deletes and Active-Row Scope

In systems using `deleted_at` for soft deletion, `UNIQUE(tenant_id, email_key)` continues holding the email slot of deleted accounts. If policy allows re-registering an email after soft deletion, PostgreSQL supports a **partial unique index**:

```sql
-- Use instead of the unconditional constraint in the app_user example
-- if the business rule applies only to non-deleted accounts.
ALTER TABLE app_user DROP CONSTRAINT uq_app_user_tenant_email_key;

CREATE UNIQUE INDEX ux_app_user_active_email
    ON app_user (tenant_id, email_key)
    WHERE deleted_at IS NULL;
```

Then at most one **non-deleted** account can hold a given `(tenant_id, email_key)`, while deleted records remain for auditing. Restoring (`deleted_at = NULL`) may be rejected if the email has already been reused. That is the right behavior under the new invariant and must be handled explicitly in the restore API.

Do not use the trick `UNIQUE(tenant_id, email_key, deleted_at)` as a substitute in PostgreSQL: because `deleted_at` is `NULL` on active rows, default `NULL` semantics would still allow multiple duplicate active emails.

## 4. How Does a Unique Index Resolve Write Contention?

Suppose two requests A and B both register email `a@example.com` within the same tenant:

```mermaid
sequenceDiagram
    participant A as Transaction A
    participant DB as Database
    participant B as Transaction B
    A->>DB: SELECT: does email exist?
    DB-->>A: No
    B->>DB: SELECT: does email exist?
    DB-->>B: No
    A->>DB: INSERT tenant + email_key
    B->>DB: INSERT same key
    Note over DB: Unique index arbitrates the conflict
    DB-->>A: One transaction can commit
    DB-->>B: Other transaction is rejected once key commits
```

Without a unique index, **check-then-insert** has a window between `SELECT` and `INSERT` (*time-of-check/time-of-use race*). In PostgreSQL, when two transactions insert the same uncommitted unique key, one transaction may wait for the other and then proceed or fail depending on commit/rollback outcome. The guarantee here is that once transactions finish successfully, no two rows violate the constraint.

Raising transaction isolation level, locking in Java with `synchronized`, or locking within a single application instance is not a general solution for protecting a business key across multiple processes/instances. A unique index puts the rule at the shared source of truth. Even so, it **does not replace** transactions for multi-step invariants such as transferring funds between two accounts or updating inventory alongside an order.

Common options when responding to a duplicate key:

- **Reject:** creating a new account returns an appropriate business error, such as HTTP `409 Conflict` when the API permits reporting duplicates.
- **Ignore duplicates:** useful in data imports or idempotent creation, though you must verify skipping the action matches intent.
- **Update on conflict (*upsert*):** use only with an explicit policy on which columns may be overwritten; never use upsert to mask key design flaws.

PostgreSQL example with an unconditional unique key `(tenant_id, email_key)`:

```sql
INSERT INTO app_user (tenant_id, email, email_key)
VALUES (7, 'Lan@example.com', 'lan@example.com')
ON CONFLICT (tenant_id, email_key) DO NOTHING
RETURNING id;
```

An **empty** `RETURNING` result means this `INSERT` did not create a new row; the application can query separately or return the existing record per business rules. If the table uses the partial unique index from section 3.4, the conflict target must match the predicate—for instance, `ON CONFLICT (tenant_id, email_key) WHERE deleted_at IS NULL DO NOTHING`; do not copy the statement above verbatim onto a changed constraint model.

**Note on idempotency:** a unique index on `(partner_id, idempotency_key)` prevents creating two requests with the same key, while the application must also store request state/results and compare payloads to distinguish valid retries from reusing a key for a different payload.

## 5. Handling Unique Violations in Java

A Java application should treat unique violations as an **expected write-contention outcome**, while still distinguishing them from timeouts, lost connections, deadlocks, or permission errors.

The JDBC example below uses PostgreSQL, with `app_user` having only one business key `(tenant_id, email_key)` and database-generated `id`:

```java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;

public final class UserRepository {
    private final DataSource dataSource;

    public UserRepository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    // emailKey is already normalized and validated per shared policy.
    // true: inserted; false: unique key already exists.
    public boolean insertUser(long tenantId, String email, String emailKey)
            throws SQLException {
        String sql = """
            INSERT INTO app_user (tenant_id, email, email_key)
            VALUES (?, ?, ?)
            """;

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setLong(1, tenantId);
            statement.setString(2, email);
            statement.setString(3, emailKey);
            statement.executeUpdate();
            return true;
        } catch (SQLException error) {
            // PostgreSQL: SQLSTATE 23505 = unique_violation.
            // Only return false when the exact target business key was violated.
            if ("23505".equals(error.getSQLState())) {
                return false;
            }
            throw error;
        }
    }
}
```

This snippet assumes SQL can only raise a unique violation from the target business key; in real tables with multiple unique constraints or triggers, **identify the violating constraint name** before mapping it to "email already exists." PostgreSQL exposes constraint metadata in driver error diagnostics; with Spring, catch `DuplicateKeyException`/`DataIntegrityViolationException` and inspect the cause. Do not rely on text error messages, as they vary across versions and locales.

The application must also:

1. **Apply the exact same normalization rule across all write paths** (`create`, `update`, imports, background jobs), or enforce normalization in the DB when feasible.
2. **Use parameterized queries**, never concatenating user-entered email or codes into SQL strings.
3. **Map errors according to business rules**: return `409` only when the API allows disclosing duplication; for registration/password-reset flows, consider neutral responses to avoid account enumeration.
4. **Propagate other errors intact** so callers can handle or retry them safely. Never automatically retry `23505` errors, since retrying the same key will typically fail again.
5. **Respect transaction boundaries:** if a statement in PostgreSQL fails inside a transaction, the transaction usually must be rolled back (or rolled back to a pre-established savepoint). Never catch the exception and keep using the aborted transaction. In Spring `@Transactional`, note that swallowing exceptions can corrupt transaction rollback state.

When multiple operations must succeed together—such as creating a user and assigning default roles—place them in the same transaction. The unique index protects the unique key itself, while the transaction guarantees the whole set of changes commits or rolls back as designed.

## 6. Adding a Unique Index to an Existing System With Data

Adding a uniqueness rule to a live table is a **data and schema migration**. Running DDL alone fails if existing data already contains duplicates, and other processes may still introduce duplicates while preparing the migration.

**Step 1 — Lock down the rule:** what is the unique key, what is the tenant/store scope, are soft-deleted rows excluded, and how are `NULL` and strings compared? If normalization rules change, update all write paths first or coordinate with the migration.

**Step 2 — Detect violating data:** for active accounts and an already-normalized `email_key` column:

```sql
SELECT tenant_id, email_key, COUNT(*) AS total
FROM app_user
WHERE deleted_at IS NULL
GROUP BY tenant_id, email_key
HAVING COUNT(*) > 1
ORDER BY total DESC;
```

**Step 3 — Resolve duplicates deliberately:** decide which record to keep and which to merge or re-key; inspect foreign keys, transaction history, personal data, and recoverability. Never automatically delete duplicate rows without understanding business impact.

**Step 4 — Deploy the constraint/index:** in PostgreSQL, `CREATE UNIQUE INDEX CONCURRENTLY` can be used on large tables to minimize blocking regular writes:

```sql
-- PostgreSQL: CONCURRENTLY cannot run inside a transaction block.
CREATE UNIQUE INDEX CONCURRENTLY ux_app_user_active_email
    ON app_user (tenant_id, email_key)
    WHERE deleted_at IS NULL;
```

This example applies **instead of** the unconditional unique constraint in section 3.1. Concurrent creation can still fail if new duplicates appear during the build, potentially leaving an `INVALID` index that must be inspected and handled before retrying. Migration frameworks may wrap migrations in a transaction by default, so configure this step appropriately. Do not treat `CONCURRENTLY` as instantaneous or zero-load.

**Step 5 — Verify and monitor:** verify the index is valid, test duplicate `INSERT`/`UPDATE` in a test environment, check application error handling, and monitor write latency, index size, and lock waits. Rollback plans must account for new data already relying on the uniqueness rule.

For a standard unique constraint over full columns (not partial or expression indexes), PostgreSQL also allows building a unique index concurrently and attaching it to the table via `ALTER TABLE ... ADD CONSTRAINT ... UNIQUE USING INDEX ...` under supported conditions. This reduces heavy lock duration compared to adding the constraint directly on a very large table; check version and DDL prerequisites before using.

## 7. Performance, Security, and Limitations

A unique index both assists queries and must maintain uniqueness on every write:

- **Reads:** can support exact lookups by business key; query predicates must align with the index's columns/expressions/predicate. Partial indexes may not be chosen if the optimizer cannot prove the query predicate satisfies the index predicate.
- **Writes:** `INSERT`, key `UPDATE`, and `DELETE` must maintain the index; redundant indexes increase I/O, storage, check overhead, and contention waits on identical keys.
- **Design:** very long composite keys or large strings consume resources; choose durable keys with sensible length bounds, and evaluate with realistic data and `EXPLAIN (ANALYZE, BUFFERS)` in a safe environment.
- **Security:** table names, duplicate values, or detailed SQL messages can leak sensitive data. Log needed technical details while restricting PII; APIs should not always disclose whether an email already exists.
- **Backup and recovery:** constraints prevent duplicate data after restore, yet do not substitute for backups, backup integrity checks, or recovery procedures for connection and storage failures.
- **Partitioning and distribution:** in PostgreSQL, unique/primary keys on partitioned tables must include the partition key columns per DBMS rules. In sharded systems, a local unique index on each shard does not automatically guarantee cluster-wide uniqueness; design key scopes, routing, or coordination accordingly.

A unique index protects **a class of invariants based on key equality**. It does not prevent overlapping booking intervals, negative balances across multi-row operations, or unauthorized reuse of codes. Those requirements may call for `CHECK`, `FOREIGN KEY`, transactions/locking, exclusion constraints (if supported by the DB), or other business workflows.

## 8. Practical Scenario: Multi-Tenant Account Registration

**Requirement:** within the same tenant, an email may belong to at most one active account; soft-deleted accounts are retained for auditing and emails may be reused. Users may submit two registration requests nearly simultaneously.

Reference design in PostgreSQL:

```sql
CREATE TABLE tenant_account (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    email VARCHAR(320) NOT NULL,
    email_key VARCHAR(320) NOT NULL,
    deleted_at TIMESTAMPTZ
);

CREATE UNIQUE INDEX ux_tenant_account_active_email
    ON tenant_account (tenant_id, email_key)
    WHERE deleted_at IS NULL;
```

Java write paths normalize/validate `email_key` consistently and `INSERT` inside an appropriate transaction. When two requests carry the same key, the DB arbitrates and the application maps the exact index violation to the business outcome. When restoring a deleted account, the application must handle the case where the email has already been assigned to a new account. A pre-check query can improve UX, yet **the unique index is the final line of defense**.

Verify the design with four tests:

| Test | Expected result |
| --- | --- |
| Insert the same `email_key` and same tenant twice, both active | Only one insert succeeds. |
| Insert the same `email_key` under different tenants | Both can succeed. |
| Soft-delete an account, then re-register the same key | Allows creating a new active account. |
| Restore the old account after the key has been reused | `UPDATE` is rejected due to unique index violation. |

**Self-Assessment Questions**

1. Why can `SELECT ... WHERE email_key = ?` before `INSERT` still cause duplicate errors when running across two Java application instances?
2. When should `UNIQUE(tenant_id, email_key)` be used vs. a partial unique index with `WHERE deleted_at IS NULL`?
3. Why can you not assume `UNIQUE(email)` permits only one row with a `NULL` email across every DBMS?
4. If a migration creating a unique index fails due to duplicate data, what must be checked and resolved before retrying?
5. Why is a unique index on each shard insufficient to guarantee an order code is unique system-wide?

## Key Takeaways

Uniqueness constraints must be derived from **business invariants**, covering scope, comparison rules, and data lifecycle. The Java layer can check early and provide friendly feedback, while the database is the final arbiter of concurrent write contention. Good design combines unique constraints/indexes, transactions, explicit error handling, controlled migrations, and testing on realistic data.
