# Distinguishing Input Validation from Storage Constraints

A Java application lets users register for a workshop seat. The UI checks that the email is valid, a workshop is selected, and remaining seats are greater than 0. Two people simultaneously see "1 seat remaining" and click register together. If the system only validates data before writing, both requests can pass the check and create **two registrations for one seat**.

This scenario illustrates the need to distinguish:

- **Input validation:** evaluating data or requests before performing an operation to catch errors early, present clear error messages, and keep malformed data from traveling deep into the system.
- **Storage constraints:** conditions enforced by the data store during writes to preserve the integrity of stored state even when multiple threads, applications, or processes access it concurrently.

This lesson belongs to the **Schemas and Constraints** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module. Beyond choosing data models and schemas, learners must design the Java persistence boundary, protect business invariants against concurrent contention, handle connection errors, evolve schemas, and verify consistency during data recovery. SQL examples use PostgreSQL; when switching DBMSs, verify corresponding syntax and enforcement capabilities.

## 1. Two Defense Layers Serving Two Purposes

Consider a registration request:

~~~json
{
  "workshopId": "9b0ca713-7d30-45a8-9cd5-1666e7ccca8d",
  "attendeeEmail": " An@Example.org "
}
~~~

**Input validation** can verify that the workshop ID is a valid UUID, the email is non-empty and within length limits, and normalize the email per published rules. It can return specific feedback: "Invalid email format", "Please select a workshop", or "Email exceeds maximum length."

**Storage constraints** protect conditions such as: no two registrations share the same business key within a workshop, a registration must reference an existing workshop, remaining seats cannot go negative, and a failed transaction cannot leave seats decremented without a registration.

A helpful mnemonic is to ask two independent questions:

1. **Should this request be accepted and processed further?** This is the responsibility of authentication, authorization, input validation, and business rules.
2. **Will stored data still satisfy mandatory invariants after the write?** This is the responsibility of schemas, constraints, conditional writes, and transactions.

The two questions overlap without being identical. For instance, the rule "registration email is unique per workshop" can be pre-checked for clear error messages, yet **pre-checking alone does not guarantee uniqueness under contention**. The database still needs a unique constraint.

~~~mermaid
flowchart TD
    A["Client request"] --> B["Authentication and authorization"]
    B --> C["Syntax, type, length checks"]
    C --> D["Pre-write business rules"]
    D --> E["Persistence transaction"]
    E --> F["Storage constraint / atomic write"]
    F -->|Succeeds| G["Commit and respond"]
    F -->|Violated| H["Rollback and error mapping"]
    H --> I["Meaningful message to client"]
~~~

This diagram depicts a common flow; not every application needs separate physical tiers for every box. What matters is **not placing all data protection responsibility on a single endpoint**: batch jobs, message queue consumers, admin tools, or other services may also write to the same store.

## 2. What Does Validation Check?

Validation operates at multiple levels, because not all bad data is a formatting error.

| Level | Examples | Typical Layer | Notes |
|---|---|---|---|
| **Syntax / type** | Valid UUID parsing, quantity is an integer | API / parser / DTO | Must handle both absent fields and null values |
| **Data shape** | Non-empty email, max 254 characters | DTO / Bean Validation | Can reinforce with DB CHECK and NOT NULL |
| **Normalization** | Trim whitespace, normalize case-insensitive codes | App boundary / domain | Define rules before enforcing UNIQUE |
| **Cross-field rules** | `endTime` after `startTime` | Domain; add CHECK if on same row | Do not validate each field only in isolation |
| **Dynamic business rules** | Workshop open for registration, not yet started | Domain and conditional writes | Values can change between check and write |
| **Uniqueness / references** | No duplicate email; workshop exists | DB UNIQUE / FK plus early check | Must withstand concurrent requests |
| **Access permissions** | Tenant T1 user cannot edit T2 data | AuthN / AuthZ, optionally RLS | Valid data can still be an unauthorized request |
| **Multi-record integrity** | A seat is sold at most once | Transactions, atomic updates, locks, or proper isolation | A single-row CHECK cannot protect cross-row totals |

Errors surface at **different moments**. A parser can reject a non-UUID string before issuing any database query. Conversely, a UNIQUE violation can only be definitively resolved at write time under DB concurrency controls.

### Normalize Before or After Validation?

Normalization rules should be defined as an explicit, consistent step. Suppose the application defines registration emails as case-insensitive with surrounding whitespace trimmed. Then:

~~~text
Input:       " An@Example.org "
Canonical:   "an@example.org"
Stored:      "an@example.org"
~~~

This is an **illustrative application policy**, not a claim that arbitrary Internet email addresses can always be lowercased without consequence. Align with identity providers and business requirements. Identifiers, person names, addresses, and Unicode text also have dedicated normalization rules; never "sanitize" by silently stripping meaningful characters.

Validation does not replace **context-aware output escaping**, parameterized queries, or authorization. Well-formed input can still be malicious if concatenated directly into SQL or HTML.

## 3. One Rule Can Be Checked at Multiple Layers

Consider the **quantity** field:

- The client restricts input to 1–10 for usability.
- The service checks quantity against product rules, ticket tier, user eligibility, and current promotions.
- The database enforces **CHECK (quantity > 0)** so invalid quantities can never be stored.
- When deducting inventory, the DB prevents negative stock via atomic updates or appropriate concurrency controls.

Distinguish **long-lived stable rules** from **time-varying policies**. "Quantity is non-negative" is usually a data invariant. "Today's promotion caps purchases at 3 tickets" may be a dynamic service policy that is awkward or unsuitable to hardcode into a `CHECK`.

If you duplicate a condition across API and DB, maintain a **clear authoritative rule definition** and consistent tests. Avoid mismatches where the API allows 80-character codes while the DB allows 40, or two layers normalize differently so the same email produces two distinct keys.

## 4. Common Storage Constraints

The following focuses on relational databases:

| Constraint | What It Protects | What It Does **Not** Protect |
|---|---|---|
| **NOT NULL** | Column cannot omit SQL value (NULL) | Empty strings, whitespace, semantic correctness |
| **CHECK** | Row conditional expression must hold | Complex invariants across multiple rows/tables |
| **UNIQUE** | No two rows share values in unique key scope per DB semantics | Whether inputs were normalized properly |
| **PRIMARY KEY** | Unique, non-null row identifier | Read/write permissions, uniqueness of other business codes |
| **FOREIGN KEY** | Referenced value has a valid target per constraint | Authorization policies or business lifecycles |
| **EXCLUDE** (PostgreSQL) | Forbids row pairs matching conflict conditions (e.g., overlapping intervals) | Arbitrary cross-table invariants or custom business checks |
| **Transaction + conditional writes** | Coordinated changes commit/roll back together; protects concurrent mutations when designed properly | All race conditions regardless of isolation or SQL |

Notably, in PostgreSQL, **CHECK passes when its expression evaluates to TRUE or NULL**. Thus:

~~~sql
-- A row with quantity=NULL is not rejected by this CHECK.
CHECK (quantity > 0)

-- Combine when quantity is required:
quantity INTEGER NOT NULL CHECK (quantity > 0)
~~~

Similarly, a standard UNIQUE constraint in PostgreSQL allows multiple NULLs because NULLs are treated as distinct by default; use NOT NULL or specialized unique options depending on goals and DB version.

**Adding checks in Java alone creates no DB constraints.** An import script, migration, or second service can still write directly to tables if permitted.

## 5. Schema Example: Multi-Tenant Workshop Registration

Suppose each workshop has a fixed capacity and remaining seats. An email can register **at most once per workshop** under current business rules. Each workshop and registration belongs to a tenant.

Illustrative PostgreSQL schema:

~~~sql
CREATE TABLE tenants (
    id UUID PRIMARY KEY,
    display_name TEXT NOT NULL
);

CREATE TABLE workshops (
    tenant_id UUID NOT NULL REFERENCES tenants(id),
    id UUID NOT NULL,
    title TEXT NOT NULL CHECK (length(btrim(title)) > 0),
    capacity INTEGER NOT NULL CHECK (capacity >= 0),
    remaining_seats INTEGER NOT NULL,
    starts_at TIMESTAMPTZ NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('draft', 'open', 'closed')),
    PRIMARY KEY (tenant_id, id),
    CONSTRAINT ck_workshops_remaining
        CHECK (remaining_seats >= 0 AND remaining_seats <= capacity)
);

CREATE TABLE registrations (
    tenant_id UUID NOT NULL,
    id UUID NOT NULL,
    workshop_id UUID NOT NULL,
    attendee_email TEXT NOT NULL,
    registered_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (tenant_id, id),
    CONSTRAINT ck_registrations_email
        CHECK (
            length(attendee_email) BETWEEN 1 AND 254
            AND attendee_email = lower(btrim(attendee_email))
        ),
    CONSTRAINT fk_registrations_workshop
        FOREIGN KEY (tenant_id, workshop_id)
        REFERENCES workshops (tenant_id, id),
    CONSTRAINT uq_registration_per_workshop_email
        UNIQUE (tenant_id, workshop_id, attendee_email)
);

CREATE INDEX idx_registrations_workshop
    ON registrations (tenant_id, workshop_id, registered_at);
~~~

Read the schema through its **specific invariants**:

1. **Composite PK (tenant_id, id)** identifies workshops/registrations within a tenant.
2. **Composite FK (tenant_id, workshop_id)** prevents a T1 registration from pointing to a T2 workshop. Merely having a `tenant_id` column without including it in the FK leaves cross-tenant references possible.
3. **UNIQUE (tenant_id, workshop_id, attendee_email)** blocks duplicate registrations within a workshop. Different tenants or workshops may reuse the same email.
4. **CHECK remaining_seats** forbids negative remaining seats or exceeding capacity on a row.
5. **CHECK email** enforces minimal canonical form per the illustrative policy; it does not prove the email belongs to the registrant, actually exists, or satisfies all email syntax rules.
6. **Status** is restricted to an allowed set. Whether transitioning **draft** to **open** or **closed** is valid is a state-transition rule needing additional handling beyond CHECK.

**Capacity and remaining seats relate across multiple registrations**, yet the schema only enforces what is explicitly declared. For example, CHECK does not ensure total registrations equal **capacity - remaining_seats**; that relies on write flows, transactions, and cancellation/transfer handling. As requirements expand, revisit invariant boundaries and reconciliation workflows.

### Constraints and Performance

PK, UNIQUE, and FK operations may need indexes for lookups; in PostgreSQL, PK/UNIQUE create corresponding indexes, whereas **referencing FK columns** do not automatically receive indexes just for being FKs. Supporting query indexes should match access patterns and data volume. Too many indexes increase write costs, backup sizes, and migration durations.

The schema above adds **idx_registrations_workshop** for listing registrations by workshop and timestamp; for different workloads, inspect query plans before adding indexes.

## 6. Why Pre-Checks Do Not Prevent Race Conditions

Suppose the application runs:

~~~sql
SELECT 1
FROM registrations
WHERE tenant_id = $1
  AND workshop_id = $2
  AND attendee_email = $3;
~~~

If no row returns, the app concludes "email not yet registered" and proceeds to INSERT. Two requests can interleave:

~~~text
Time | Request A                    | Request B
-----+------------------------------+------------------------------
t1   | SELECT: not found            |
t2   |                              | SELECT: not found
t3   | INSERT email=X succeeds      |
t4   |                              | INSERT email=X: duplicate!
~~~

**Check-then-act** provides no atomicity. No matter how fast SELECT runs, the window between statements is enough for state to change.

With a UNIQUE constraint, the DB arbitrates contention at write time: one transaction may wait for the other to finish, then fail if the conflict persists. The application maps that error into "Email is already registered for this workshop."

Similarly, reading seat counts first and subtracting with an unguarded write causes lost updates or overselling. Combine with a **conditional DB update**:

~~~sql
UPDATE workshops
SET remaining_seats = remaining_seats - 1
WHERE tenant_id = $1
  AND id = $2
  AND status = 'open'
  AND starts_at > CURRENT_TIMESTAMP
  AND remaining_seats >= 1;
~~~

Proceed with creating the registration only when the updated row count is **1 row**. If 0 rows, the workshop may not exist, no longer be open, or be sold out. In PostgreSQL, concurrent UPDATEs on the same row coordinate via row locks; the WHERE predicate is re-evaluated per the active isolation level's concurrency rules. On other backends, verify equivalent guarantees.

**CHECK (remaining_seats >= 0)** is the final guardrail against negative counts; the conditional UPDATE is what actually expresses **"take a seat only if one remains."** CHECK alone cannot decide who gets the last seat.

## 7. Transactions Connect Two Invariants

One registration modifies **two storage places**: decrementing `remaining_seats` and inserting into `registrations`. Both operations belong in the **same transaction**.

~~~mermaid
sequenceDiagram
    participant S as Java service
    participant D as PostgreSQL
    S->>D: BEGIN
    S->>D: UPDATE workshops ... remaining_seats >= 1
    D-->>S: 1 row changed
    S->>D: INSERT registrations (...)
    alt INSERT succeeds
        S->>D: COMMIT
        D-->>S: Registration saved and seat deducted
    else INSERT violates UNIQUE/FK/CHECK
        D-->>S: Constraint violation
        S->>D: ROLLBACK
        D-->>S: Reverts the seat deduction as well
    end
~~~

If an email is already registered while seats remain, the UPDATE may succeed first, followed by INSERT failing on UNIQUE. **Rollback** restores the seat count. Conversely, if two distinct emails compete for the last seat, only the request winning the conditional update proceeds; the other must not INSERT.

Points requiring explicit design:

- If the transaction includes an HTTP call to a payment gateway, **DB rollback does not automatically undo** external side effects. You may need an outbox, state machine, idempotency, and compensation.
- If a client times out during COMMIT, never assume the registration failed. The transaction may have committed with a lost response; retries need an **idempotency key** or a way to query recorded outcomes.
- If cancellations are allowed, define the status/deletion transaction and seat restoration. Current rules allow one lifetime registration per workshop; if re-registration after cancellation is needed, redesign uniqueness and states deliberately.

### Isolation and Complex Invariants

For invariants spanning **a single row**, a conditional UPDATE usually suffices if the DB guarantees atomic updates. Invariants spanning **multiple rows or ranges** (such as "no two bookings occupy a room during overlapping intervals") may require:

- Specialized constraints, such as **EXCLUDE** on PostgreSQL range types where suitable.
- Locking rows/representative entities with **SELECT ... FOR UPDATE** inside a transaction.
- **Serializable isolation** paired with safe retry logic on serialization aborts, if supported by the backend and designed into the application.
- Restructuring the data model so the multi-row invariant becomes a single-row atomic update enforceable at storage.

Never put cross-table subqueries inside CHECK expecting the DB to re-evaluate them when other rows change. In PostgreSQL, CHECK is not designed to maintain general conditions depending on other rows.

## 8. Java: Validation at the API Boundary

In applications using **Jakarta Bean Validation**, data-shape rules can be declared directly on DTOs. Java 17 example:

~~~java
import jakarta.validation.constraints.Email;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;
import java.util.UUID;

public record RegisterRequest(
    @NotNull UUID workshopId,
    @NotBlank @Email @Size(max = 254) String attendeeEmail
) {}
~~~

This requires the Jakarta Validation API and a provider (such as in a supporting framework). The **@Email** annotation helps with input feedback; it does not prove the user controls the address, does not replace email verification, and may differ from DB normalization.

The service should take **tenantId from authenticated context**, never trusting a client-supplied tenantId. A normalized command can look like:

~~~java
import java.util.Locale;
import java.util.UUID;

public record RegistrationCommand(
    UUID tenantId,
    UUID workshopId,
    String canonicalEmail
) {
    public RegistrationCommand {
        if (tenantId == null || workshopId == null || canonicalEmail == null) {
            throw new IllegalArgumentException("missing required field");
        }
        canonicalEmail = canonicalEmail.strip().toLowerCase(Locale.ROOT);
        if (canonicalEmail.isBlank() || canonicalEmail.length() > 254) {
            throw new IllegalArgumentException("invalid email length");
        }
    }
}
~~~

This example **only partially normalizes and checks**: email syntax was checked at the API/validator; do not treat this as a complete email validation library. Lowercasing policy must align with business domain rules. Even after normalization, the DB remains the enforcer of UNIQUE.

### Responsibility Chain

~~~text
Controller / API
  parse JSON, apply Bean Validation, authenticate user
      |
      v
Service / Domain
  obtain trusted tenant, normalize, check permissions and business rules
      |
      v
Repository / Adapter
  parameterized SQL, transaction, atomic update, error mapping
      |
      v
Database
  PK / FK / UNIQUE / CHECK / NOT NULL and concurrency control
~~~

Avoid putting heavy business logic inside a DTO **custom validator** if that validator updates data or opens transactions. DTO validation should stay lightweight, side-effect-free, and safe to rerun; claiming a seat belongs inside a transactional business command.

## 9. Java JDBC: Safe Writes Under Competing Requests

A plain JDBC adapter can use **PreparedStatement** and a single transaction to keep seat counts and registrations consistent.

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.util.UUID;
import javax.sql.DataSource;

public final class JdbcRegistrationRepository {
    private final DataSource dataSource;

    public JdbcRegistrationRepository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public UUID register(RegistrationCommand command) throws SQLException {
        UUID registrationId = UUID.randomUUID();

        try (Connection connection = dataSource.getConnection()) {
            boolean oldAutoCommit = connection.getAutoCommit();

            try {
                connection.setAutoCommit(false);

                try (PreparedStatement update = connection.prepareStatement("""
                    UPDATE workshops
                    SET remaining_seats = remaining_seats - 1
                    WHERE tenant_id = ?
                      AND id = ?
                      AND status = 'open'
                      AND starts_at > CURRENT_TIMESTAMP
                      AND remaining_seats >= 1
                    """)) {
                    update.setObject(1, command.tenantId());
                    update.setObject(2, command.workshopId());

                    if (update.executeUpdate() != 1) {
                        throw new IllegalStateException(
                            "Workshop unavailable or full");
                    }
                }

                try (PreparedStatement insert = connection.prepareStatement("""
                    INSERT INTO registrations
                        (tenant_id, id, workshop_id, attendee_email)
                    VALUES (?, ?, ?, ?)
                    """)) {
                    insert.setObject(1, command.tenantId());
                    insert.setObject(2, registrationId);
                    insert.setObject(3, command.workshopId());
                    insert.setString(4, command.canonicalEmail());
                    insert.executeUpdate();
                }

                connection.commit();
                return registrationId;
            } catch (SQLException | RuntimeException failure) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackError) {
                    failure.addSuppressed(rollbackError);
                }
                throw failure;
            } finally {
                connection.setAutoCommit(oldAutoCommit);
            }
        }
    }
}
~~~

Key aspects of this code:

- **Parameterized SQL** prevents values from being interpreted as SQL syntax; never concatenate email, UUID, or tenantId into queries.
- **executeUpdate() == 1** confirms a seat was deducted on exactly one matching row; 0 rows rejects the operation.
- **INSERT** is rejected by the DB if the email duplicates within the workshop or violates another constraint.
- If INSERT fails, **rollback** restores the deducted seat.
- **UUID** here is a storage ID, not proof that a retry of the same business intent creates only one registration; a separate idempotency key may still be required.

This is an illustrative example of transactions and constraints, not a full production persistence layer. Real applications also need connection error policies, timeouts, pool state cleanup/restoration, idempotency, resource bounds, and service-level transaction boundaries. If **setAutoCommit** or **commit** fails due to connection loss, the final state may be uncertain; clients need a post-condition check strategy before retrying.

### Mapping Storage Errors to Business Errors

PostgreSQL uses **SQLSTATE** to classify errors. Common codes:

| SQLSTATE | Meaning | Application Handling |
|---|---|---|
| **23502** | not_null_violation | Data does not satisfy schema; check validation or mapper bug |
| **23503** | foreign_key_violation | Invalid reference; possibly stale data or wrong tenant |
| **23505** | unique_violation | Conflict, e.g., duplicate email registration; inspect violated constraint |
| **23514** | check_violation | Data violates invariant declared in CHECK |
| **40001** | serialization_failure | Can retry **the whole transaction** under bounded policy |
| **40P01** | deadlock_detected | Can retry transaction under appropriate policy |
| **08xxx** | Connection error class | Unknown outcome; avoid blindly retrying business side effects |

With multiple UNIQUE constraints, SQLSTATE **23505** alone does not identify which user-facing error occurred; inspect **constraint name** or driver error metadata. Detailed DB messages may expose sensitive schema/table/key details; APIs should map them to domain errors with stable codes and messages instead of returning raw SQL exceptions.

A useful rule: **validation failures** return early with field details; **constraint failures** become business conflicts or programming alerts; **infrastructure failures** are never misrepresented as "invalid user input."

## 10. Validation Remains Necessary Even When the DB Has Constraints

If the DB already enforces UNIQUE, why still check whether an email is registered? Three benefits exist, provided limits are understood:

1. **User experience:** show clear feedback before the user finishes a multi-step form, reducing wasted actions.
2. **Load reduction:** reject obvious type errors, oversized strings, or missing fields before acquiring a DB connection.
3. **Expressing domain rules:** e.g., blocking registration for cancelled workshops, warning about quota limits, or explaining eligibility.

Nevertheless, **the result of a SELECT before INSERT is only a snapshot at read time**. It grants no exclusive lock on the data. Only transactions and constraints/atomic writes decide final write outcomes.

Similarly, if the service has solid validation, why keep DB CHECKs? Because other write paths, mapper bugs, older service versions, or migration scripts can exist. Constraints protect **required invariants of stored state**, regardless of caller.

## 11. Watch Out for NULL, Empty Strings, and Uniqueness

Consider a customers table:

~~~sql
CREATE TABLE customers (
    tenant_id UUID NOT NULL,
    id UUID NOT NULL,
    external_code TEXT,
    display_name TEXT NOT NULL,
    PRIMARY KEY (tenant_id, id),
    UNIQUE (tenant_id, external_code)
);
~~~

In PostgreSQL with default uniqueness, **multiple customers in the same tenant with `external_code = NULL`** can coexist. That fits when codes are not yet assigned and "code unknown" is not considered a duplicate. If the business requires every customer to have a code, add **NOT NULL**.

Conversely, empty string **''** is not NULL. Unique allows multiple NULLs but rejects two rows with the same empty string in one tenant; meanwhile, a CHECK like **length(display_name) > 0** still permits whitespace-only strings. Define normalization and missing-data representation explicitly.

### State-Based Uniqueness

Suppose an email may have multiple historical registrations but only **one active registration**. A global UNIQUE across all rows no longer fits. PostgreSQL supports **partial unique indexes**:

~~~sql
-- Illustrative when registrations has an appropriate state column.
CREATE UNIQUE INDEX uq_active_registration
ON registrations (tenant_id, workshop_id, attendee_email)
WHERE state = 'active';
~~~

When migrating from the earlier schema, you must **drop the old unique constraint or redesign**, add the state column, clean legacy data, and define cancellation/reactivation policies. Do not just add a partial index while keeping the old UNIQUE and expect multiple historical rows to work.

Note: partial unique indexes are a PostgreSQL-specific feature; not every DB supports them or shares the same syntax. If concurrent operations toggle `active`/`canceled`, transactions and invariants must still follow business semantics.

## 12. Invariants That Cannot Be Delegated to a Single CHECK

A CHECK on **orders** can enforce **total_minor >= 0**, yet cannot verify that the order total equals the sum of lines stored in another table. Similarly:

- "Total tickets sold do not exceed capacity" is a multi-row invariant if tickets are stored individually.
- "A room has at most one meeting at any moment" is an invariant across time intervals.
- "Each account has at most one in-progress withdrawal" is a state-set invariant.
- "The sum of two account balances remains conserved after a transfer" is a cross-record invariant.

Options include:

- **Redesign data** so the rule is enforced by UNIQUE, FK, EXCLUDE, or an atomically updated aggregate row.
- **Transactions with appropriate locking or isolation**, reading and updating within a guaranteed scope.
- **Triggers** when genuinely warranted, accounting for locking, ordering, testing, and observability; poorly written triggers can still suffer race conditions.
- **Domain constraints plus reconciliation**, when distributed stores lack spanning transactions and eventual consistency is acceptable.

Never write "we used a transaction" and assume all invariants are safe. Under weak isolation, two transactions can read the same state and update different rows, causing **write skew** without proper constraints or locking.

## 13. Schema Evolution: Adding Constraints to Live Data

Adding a new rule often requires handling legacy data. Suppose we want every customer to have a non-blank code:

~~~sql
-- Discovery step before adding the constraint:
SELECT COUNT(*) AS invalid_rows
FROM customers
WHERE external_code IS NULL OR btrim(external_code) = '';
~~~

If non-compliant legacy rows exist, applying the constraint immediately can fail or disrupt writes. A safe migration roadmap typically follows:

1. **Define the exact new rule** and scope; distinguish historical records from new records.
2. **Deploy compliant write code** and check write paths from APIs, batches, consumers, and admin tools.
3. **Measure/audit legacy data**, deciding cleanup rules or valid exceptions without corrupting meaning.
4. **Backfill in idempotent batches** if the table is large; monitor locks, I/O, replication lag, and progress.
5. **Add and validate constraints** using DB capabilities and lock-reduction strategies.
6. **Update read code and remove compatibility fallbacks** once data and all app instances are ready.
7. **Test rollback/restore**, especially when older application versions are still running.

PostgreSQL provides **ADD CONSTRAINT ... NOT VALID** and **VALIDATE CONSTRAINT** for certain constraints such as CHECK and FOREIGN KEY, separating enforcement on new writes from scanning legacy data where appropriate. Do not mechanically assume **NOT VALID** works for all constraints like UNIQUE. For uniqueness on large tables, consider building a unique index concurrently and attaching it to a constraint, following PostgreSQL's syntax, prerequisites, and runbooks. Resolve duplicate data before enforcing uniqueness.

**Constraints are part of a long-lived data contract.** If validation code deploys before the matching migration, the DB can still accept data the new code considers invalid during the gap. Coordinate deployment order and compatibility between old/new versions deliberately.

## 14. Security and Data Integrity Are Related Concerns

A record passing NOT NULL, UNIQUE, and FK can still be **read or modified without authorization**. For instance, a T1 user knows a T2 workshop ID. The system must never let someone register on behalf of another tenant merely because the FK to T2 is valid.

- **Authentication** establishes caller identity; **authorization** decides whether they have rights to that tenant and entity.
- Take `tenantId` solely from **trusted context**, never letting clients pick arbitrary tenant IDs straight into SQL.
- **Row-Level Security (RLS)** on PostgreSQL can add defense when architecturally suitable, provided policies, roles, and session contexts are configured correctly; RLS does not replace validation or constraints.
- DB constraints do not prevent **SQL injection** if developers concatenate inputs into SQL strings. Parameterize values and allowlist non-parameterizable tokens like column names.
- Keep full SQL errors and sensitive values out of responses/logs. Log error codes, request IDs, and diagnostic details scoped to authorized access.

A resilient system requires **data integrity**, **access control**, and **recoverability**. Backup/restore drills must confirm constraints remain active and no orphan references, duplicate records, or unbackfilled data appear.

## 15. Verification and Observability in Operations

Design quality is proven by real scenarios, especially concurrent ones. A meaningful test plan:

| Scenario | Expected Outcome |
|---|---|
| Blank email, missing workshopId, wrong types | Rejected before opening a transaction |
| Two requests with same email/workshop sent concurrently | At most one registration commits per UNIQUE |
| Two different emails competing for the last seat | Only one request deducts the seat and registers |
| UPDATE deducts seat, then INSERT hits duplicate | Entire transaction rolls back; seat count unchanged |
| Registration referencing another tenant's workshop | Composite FK rejects the write |
| Unnormalized email written via import path | CHECK or unified ingest rule rejects/normalizes properly |
| Client loses connection right at commit | Do not assume "not saved"; check status/idempotency |
| Legacy data violates new constraint | Migration pinpoints invalid rows and has a resolution plan |
| Restore backup in staging environment | Data, constraints, indexes, and relationships verified |

In production, monitor **per-field validation error rates**, **UNIQUE/FK/CHECK violations**, **transaction rollbacks**, **serialization/deadlock retries**, **timeouts**, **write p95/p99 latency**, **conflict rates**, and **reconciliation failure counts**. Separate user-input errors from code or migration bugs instead of lumping everything into a single "database errors" chart.

Do not assume constraint violations are always infrastructure incidents: a duplicate email can be a normal business conflict. Conversely, a sudden spike in FK violations after a release can signal a serious tenant or write-ordering bug.

## 16. Hands-On Exercise: Protecting Registrations in a Java System

A multi-tenant system has workshops with **capacity**, **remaining_seats**, and a registrations list. Rules:

- Registration emails must meet the app's formatting and normalization policy.
- Within a workshop, there can be at most one registration per normalized email.
- Each registration belongs to the same tenant as its workshop.
- A workshop must be open, unstarted, and have seats remaining to accept registrations.
- When registration creation fails, no seat may be lost in `workshops`.

**Tasks:**

1. Partition the rules into **API validation**, **domain rules**, and **storage constraints/transactions**. Explain which rules need multi-layer protection.
2. Write DDL with appropriate **NOT NULL**, **CHECK**, **UNIQUE**, **PK**, and **tenant-composite FK**.
3. Draw a timeline of two concurrent requests registering the same email and explain why **SELECT before INSERT** fails to guarantee outcomes.
4. Write the conditional UPDATE deducting a seat only when available; explain why **affected rows** must be checked.
5. Combine UPDATE and INSERT in one transaction; describe what happens when INSERT violates UNIQUE.
6. Propose how to map SQLSTATE **23505** and **23503** into domain errors without leaking sensitive details.
7. Propose a retry strategy for commit timeouts that prevents duplicate registrations on resend.
8. Describe a migration from an older schema lacking email uniqueness, including duplicate cleanup and rollout strategy.
9. Design a concurrency test for the last seat, verifying both registration count and `remaining_seats` after both requests finish.

**Solution hints:** The API validates UUID shape and email, the service normalizes and extracts tenant from auth, and the domain verifies caller authorization. The DB enforces keys and relationships with PK/FK/UNIQUE/CHECK. The write path runs a conditional UPDATE **remaining_seats >= 1** and **INSERT registrations** in the same transaction; if INSERT fails, rollback restores the seat. To handle retries after connection errors, store an appropriate request identifier/idempotency key and read outcomes before repeating business effects. Migrations must resolve existing duplicates before enforcing UNIQUE.

### Self-Check Questions

- If you already checked with SELECT that an email does not exist, why can duplicate registrations still happen?
- When does **CHECK (quantity > 0)** fail to block a row with a missing quantity?
- Why is a single-row CHECK insufficient to protect remaining seats against registration rows?
- When can a transaction roll back a seat-deduction command?
- Why should you not automatically retry every INSERT on a client timeout?
- When rolling out a new constraint, why survey legacy data and non-API write paths?
- In a multi-tenant system, how does UNIQUE on email alone differ from UNIQUE on tenant, workshop, and email?
- How do validation, constraints, and authorization cooperate, and what are each layer's limits?

After this lesson, learners should clearly separate **input validation for request feedback** from **storage constraints for protecting data state**, design matching schemas and transactions, implement persistence error handling in Java, and prove invariants hold under concurrent writes.
