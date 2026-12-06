# Designing a Storage Contract for an Identifiable Catalog

A retail system stores a catalog of product categories such as Electronics, Books, and Accessories. Each category has a UUID, a displayable code, and a name. A seemingly simple request—“rename category SACH to Books & Magazines”—immediately raises many questions: Does the UUID change? Can the code SACH be reused once an old category is deleted? Can two tenants share the code SACH? When two people edit the name concurrently, which change wins? How are products referencing a deleted category handled?

That is why **a storage contract for an identifiable catalog** must clearly specify identity, uniqueness, lifecycle, read/write rules, transactions, errors, consistency, and verification methods. Simply creating a Java class and a SQL table is not enough.

This lesson belongs to the **Integrated Persistence Practice** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module. Through a consistent example, learners apply data modeling, PostgreSQL schema design, JDBC/Spring, indexing, transactions, concurrency control, connection error handling, tenant security, migrations, backups, and performance tuning to build a clear persistence boundary for a Java application.

> **Product goal:** a product category with a stable identity that can be safely looked up and referenced; write operations must protect invariants even under duplicate requests, concurrent writers, or failed transactions. The repository is an instrument that enforces the contract, not an autonomous source of business decisions.

## 1. Learning Outcomes

After completing this lesson, learners can:

- Distinguish **stable identity**, **business code**, **display name**, and reference keys.
- Define per-tenant uniqueness, code normalization rules, and policies for changing or reusing codes.
- Formulate invariants and lifecycle states for an identifiable catalog.
- Define Create, Get, List, Rename, and Archive contracts in terms of inputs, outputs, preconditions, effects, and failures.
- Design a PostgreSQL schema, `PRIMARY KEY`, `UNIQUE`, `CHECK`, `FOREIGN KEY`, and indexes serving the actual access patterns.
- Build a technology-agnostic Java port and a `JdbcTemplate` adapter with explicit SQL and consistent mapping.
- Use transactions and optimistic concurrency to avoid silently overwriting valid changes.
- Handle duplicate requests, lost ACKs after `COMMIT`, `SQLSTATE` errors, idempotency, and properly scoped retries.
- Distinguish committed primary data from stale cache/replica data.
- Plan soft deletion, historical references, migrations, and contract-based persistence testing.
- Evaluate design trade-offs and explain why an option satisfies or violates an invariant.

## 2. Practice Context

Suppose a Catalog Service provides product categories for multiple stores (tenants). Each tenant can create its own categories:

| Tenant | ID (short) | Code | Display Name |
|---|---|---|---|
| 101 | C1 | SACH | Books |
| 101 | C2 | DIENTU | Electronics |
| 202 | C3 | SACH | Books |
| 101 | C4 | PHUKIEN | Accessories |

A product can reference a category by ID. A category code can appear in two different tenants, but must not be duplicated within the same tenant.

### 2.1. Functional Requirements

- Create a new category with a code and a name.
- Look up an active category by UUID or code within the tenant scope.
- List active categories with deterministic pagination.
- Rename or update the description of a category without altering its identity.
- Soft-delete (archive) a category while keeping historical references interpretable.
- Prevent two writers from silently overwriting each other's changes.
- Record audit/outbox entries for changes that need to be synchronized with other systems.
- Avoid creating two categories for the same intent when a client retries a request after a timeout.

### 2.2. Non-Functional Requirements

- Isolate tenant A and tenant B data in every operation.
- Enforce bounds on connections, latency, rows per page, and database load.
- Enforce critical constraints at the DB level, not solely via Java validation.
- Classify duplicate/conflict/infrastructure errors clearly.
- Support deploying multiple service versions concurrently during schema evolution.
- Maintain backup/restore and retention policies suitable for archived categories.
- Run real database tests covering SQL, constraints, transactions, and concurrency.

### 2.3. What Is Outside the Main Example

This lesson does **not** assume hierarchical category trees or multi-parent relationships. If the business requires trees, you must add `parent_id`, cycle-prevention rules, subtree-move strategies, and dedicated concurrency tests. Nor does this lesson model a complete e-commerce marketplace; the goal is to design a **persistence boundary for an identifiable catalog** that can evolve safely.

## 3. First, Define Identity

An entity with identity remains the “same entity” even when many attributes change. In the example:

~~~text
Logical identity within tenant: (tenantId, categoryId)
categoryId: stable UUID across the record's entire lifecycle
categoryCode: business key for human/customer lookup
displayName: mutable label, not identity
~~~

### 3.1. Why Use a UUID as the Internal Identifier?

A UUID can be generated before `INSERT` and carried across APIs/events without depending on the category's name or code. When display names or formatting rules change, references using the UUID remain meaningful.

However, a UUID **does not by itself guarantee** that:

- The row was inserted or committed.
- The caller is authorized to read or write that row.
- A request will not create a business duplicate if retried with a new UUID.
- The category code is unique.
- Two tenants will not reuse the same UUID under a composite-key design.

A UUID is an identification strategy—it does not replace authorization, business `UNIQUE` constraints, or idempotency.

### 3.2. Distinguishing Technical Keys from Business Keys

| Field | Role | Should It Change? | Constraints |
|---|---|---|---|
| tenantId | Authorization scope and organization identifier | Not via arbitrary updates | Present in every key and critical query |
| categoryId | Stable identity for references | No | `PRIMARY KEY` together with `tenantId` |
| categoryCode | Alternate/business key | In this contract: no | `UNIQUE` per tenant, normalized |
| displayName | Display value | Yes, with version control | `NOT NULL`, not whitespace-only |
| description | Descriptive text | Yes | Nullable per contract |
| version | Optimistic concurrency marker | Increments per mutation | Non-negative |
| deletedAt | Archive timestamp | Transitions from `NULL` to a timestamp | Active read paths exclude archived records |

If category codes are later allowed to change, you must decide on aliases, redirects, history, and external references. Never silently alter a code in the same `UPDATE` that renames the category and hope all dependent systems keep working.

### 3.3. Code Is a Lookup Key, Not Arbitrary Text

Example normalization convention:

~~~text
Client input:  " sach "
Normalize:     "SACH"
Store in DB:   "SACH"
Lookup:        normalize(input) then query (tenantId, code)
~~~

The contract must state exact Unicode/case-sensitivity rules and permitted characters. In this example, we choose ASCII codes consisting of `A–Z`, `0–9`, underscore/hyphen, uppercased with `Locale.ROOT`, trimmed of leading/trailing whitespace, 2 to 40 characters long. This is an **illustrative business decision**, not a mandate for Vietnamese codes or all systems.

**Do not rely solely on Java-side normalization:** batch/ETL jobs or older application versions may write directly to the table. The DB must enforce the final domain and uniqueness guarantees.

### 3.4. Code Reuse Policy After Archival

In this lesson, codes **cannot be reused** within the same tenant even after an old category is archived. Reasons:

- URLs, import files, and external systems may still store the code `SACH`.
- A reused code could cause historical reports to point to a new category.
- An old alias could be misinterpreted months later.

This policy leads to `UNIQUE(tenant_id, code)` across **all** rows, not just active rows. If another system requires reuse, choose a different contract and test explicitly: where old codes remain valid, whether an alias history table is needed, and whether references must use UUIDs.

## 4. Business Invariants and Lifecycle States

An invariant is a condition that **must hold in every valid committed state**. To make them verifiable, write them as statements expressible in SQL/tests.

### 4.1. Minimum Invariants

~~~text
I1: For a given tenant, categoryId identifies at most one category.
I2: For a given tenant, normalized categoryCode identifies at most one category,
    including archived categories.
I3: categoryId and categoryCode never change during the record's lifecycle.
I4: displayName is non-NULL and non-empty after trimming.
I5: version starts at 0 and increments by exactly one per accepted mutation.
I6: An archived category cannot be edited or archived again via the normal contract.
I7: Active reads never return archived categories.
I8: Update/Archive never affects another tenant, even with the same UUID.
I9: Historical reference data does not lose meaning after archival.
I10: A failed write command must never leave partial records/audit entries in the DB.
~~~

### 4.2. Lifecycle Diagram

~~~mermaid
stateDiagram-v2
    [*] --> Active: Create succeeds and COMMITs
    Active --> Active: Rename / edit description, version + 1
    Active --> Archived: Archive, version + 1
    Archived --> Archived: Historical read
~~~

In this contract, there is no public Restore API. If Restore is desired, you must additionally define:

- Who is authorized to restore?
- Does restoring keep the original code and ID?
- Which products become visible again?
- Must `version` increment and an audit record be written?
- Could concurrent writers archiving at the same time cause invalid states?

**Do not implement Restore by arbitrarily setting `deleted_at = NULL`** without an approved new contract.

### 4.3. Multi-Table Invariants Requiring Special Handling

An archived category can still be referenced by historical products. This is not an FK violation: the category row still exists. In this lesson, we allow archiving even when products still reference the category, while UI pickers for **new** products only display active categories.

If the business requires “active products must reference active categories,” a plain `FOREIGN KEY` cannot enforce the `deleted_at IS NULL` predicate. You need a transaction/locking/protocol design or alternative rule tested under concurrent writes. Do not assume an FK guarantees every state-related invariant.

## 5. Locking Down Transaction Scope and Source of Truth

Choose the PostgreSQL primary as the authoritative source for the catalog. `INSERT`/`UPDATE`/`ARCHIVE` statements and the category's own outbox writes belong in the **same local DB transaction** when required by the workflow.

~~~mermaid
flowchart TD
    API["HTTP API / Worker"] --> APP["Category Application Service"]
    APP --> PORT["CategoryRepository port"]
    PORT --> JDBC["PostgreSQL JDBC adapter"]
    JDBC --> P[("PostgreSQL primary")]
    P --> R[("Read replica")]
    P --> O[("Outbox table")]
    O --> WORKER["Outbox dispatcher"]
    WORKER --> MQ["Event broker / Search projection"]
~~~

Levels of assertion:

| Milestone | What Can Be Concluded | What Cannot Yet Be Concluded |
|---|---|---|
| Java created a `Category` object | Expected data exists in memory | DB executed `INSERT` |
| Repository called `INSERT` successfully | Statement succeeded in the transaction | Outer `COMMIT` completed |
| Primary `COMMIT` confirmed | Data committed per durability policy | Replica/cache/search caught up |
| Outbox row committed with category | Intent to emit event saved with business change | Consumer received it exactly once |
| `GET` from replica shows new state | That replica caught up far enough for that query | Every node is synchronized |

**Design rule:** a success at the Java layer must never be promoted into a stronger durability or consistency guarantee than what the transaction and storage system actually provide.

## 6. Turning Invariants into a Testable CRUD Contract

Each operation must declare its inputs, postconditions, and failures. Do not write a generic `save(Entity)` port and leave callers guessing “insert or update?”, “committed or not?”, or “can the code be changed?”

| Operation | Precondition | Postcondition on Commit | Failure Cases |
|---|---|---|---|
| `Create` | Valid tenant, valid code/name, ID/code not yet present | One active category, `version=0`, stable ID/code | Duplicate ID/code, invalid data, DB error |
| `FindActiveById` | Valid tenant/ID | Returns matching active row for tenant or empty | DB error never converted into empty |
| `FindActiveByCode` | Normalized code | Returns active category matching `(tenant, code)` | Empty if missing/archived |
| `ListActive` | Valid limit and cursor | Deterministically ordered active list | Bad cursor/limit, DB error |
| `Rename` | Category active, `expectedVersion` matches | Only name/description and `version`/`updatedAt` change | Missing/archived/version conflict |
| `Archive` | Category active, `expectedVersion` matches | `deletedAt` set, `version + 1` | Missing/archived/version conflict |

### 6.1. Create Contract

`Create` must guarantee:

- Creates exactly **one** row when the transaction commits.
- Does not silently generate a different row when a duplicate code is detected.
- Allows the same code in a different tenant per policy.
- Does not silently alter codes due to data truncation or unnormalized casing.
- Rolls back both the category and any outbox entry if a subsequent statement in the transaction fails.
- The API may allocate an ID before `INSERT`, but that ID is only an **identity intent**, not proof of `COMMIT`.

For network requests, distinguish creating with the same **ID** from creating with the same **idempotency key**; a unique ID alone does not define replay semantics if the client generates a new ID on retry.

### 6.2. Read Contract

Active reads return only the matching row belonging to the current tenant that is not archived. Return `Optional.empty()` only when the query executed successfully and found no matching row. Connection errors, SQL timeouts, or schema mismatches must surface as infrastructure failures, **never** converted into not-found.

Read from the primary after writes if the API promises read-your-writes; a lagging read replica may only be used when the contract permits stale reads or enforces a suitable watermark.

### 6.3. Rename and Archive Contracts

Both operations take `expectedVersion` to prevent lost updates:

~~~text
Input:
  tenantId, categoryId, expectedVersion, update fields

When row is active AND version matches:
  update permitted fields
  version = version + 1
  updatedAt = DB timestamp
  return committed-intended row in current transaction

Otherwise:
  no row changed; caller receives conflict/missing per policy
~~~

Renaming never affects identity; code and ID must not be included among updatable fields. If a client submits a full stale entity and code merges all fields, unintended fields may be overwritten.

### 6.4. Choosing the Contract for a 0-Row Conditional UPDATE

A conditional `UPDATE` returning 0 rows may occur because:

- The ID does not exist.
- The ID belongs to another tenant.
- The row is already archived.
- `expectedVersion` is stale.
- Another transaction modified the row between read and write.

In this lesson, the repository returns `Optional.empty()` for **all** non-matching cases without leaking records from another tenant. The application service can return a published `ConflictOrNotFound` error or run a follow-up query when classification is needed and authorization is verified. That second query is only a subsequent snapshot subject to new races; do not treat it as an absolute classification of the exact state at the moment of the `UPDATE`.

## 7. PostgreSQL Schema Reflecting the Contract

An illustrative schema:

~~~sql
CREATE TABLE catalog_categories (
    tenant_id bigint NOT NULL,
    id uuid NOT NULL,
    code varchar(40) NOT NULL,
    display_name varchar(150) NOT NULL,
    description text NULL,
    version bigint NOT NULL DEFAULT 0,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    deleted_at timestamptz NULL,

    CONSTRAINT catalog_categories_pk
        PRIMARY KEY (tenant_id, id),

    CONSTRAINT catalog_categories_tenant_positive
        CHECK (tenant_id > 0),

    CONSTRAINT catalog_categories_code_unique
        UNIQUE (tenant_id, code),

    CONSTRAINT catalog_categories_code_format
        CHECK (code ~ '^[A-Z0-9][A-Z0-9_-]{1,39}$'),

    CONSTRAINT catalog_categories_name_nonblank
        CHECK (btrim(display_name) <> ''),

    CONSTRAINT catalog_categories_version_nonnegative
        CHECK (version >= 0)
);
~~~

Explanation:

- `PRIMARY KEY` protects one identity per tenant.
- `UNIQUE` on `(tenant_id, code)` prevents duplicate codes even for archived rows.
- `CHECK` regex protects the code domain even if a batch job bypasses the Java validator.
- `CHECK` non-whitespace name plus `NOT NULL` ensures meaningful names.
- `version` lets the application perform compare-and-swap on updates.
- `created_at` and `updated_at` use timezone-aware timestamps, establishing the DB as the source of record timestamps.
- `deleted_at` `NULL` means active; non-`NULL` means archived.

`CHECK` constraints do not enforce **every** invariant on their own: the DB still allows changing `id`/`code` via a direct privileged `UPDATE` unless blocked by another mechanism. The application contract must forbid it; if multiple writers exist and strict enforcement is required, use separated SQL privileges, triggers, or controlled write procedures. Do not treat “private Java setters” as system-wide data protection.

### 7.1. VARCHAR and Unicode Policy

Codes use ASCII, whereas `display_name` may contain Vietnamese characters. `varchar(150)` limits character count as PostgreSQL defines it for strings; the application also needs validation for length and Unicode handling.

In the sample, `CHECK btrim(display_name) <> ''` does not catch every Unicode character that looks like whitespace. If the domain requires stricter normalization, define it explicitly in code and tests; do not assume SQL `btrim` suffices for all international cases.

### 7.2. Indexes for Read Paths

The `PRIMARY KEY` creates an index suitable for `(tenant_id, id)` lookups. `UNIQUE(tenant_id, code)` creates an index serving `findByCode` and keyset pagination by code.

If you need a list of most recently modified categories:

~~~sql
CREATE INDEX idx_catalog_categories_active_recent
ON catalog_categories
    (tenant_id, updated_at DESC, id DESC)
WHERE deleted_at IS NULL;
~~~

Additional indexes carry write, storage, and maintenance costs. Create them only when a recent-list query requires them and verify with `EXPLAIN` on representative data. Do not index every field “just in case”; PostgreSQL must still weigh selectivity, per-tenant row counts, and sort/filter patterns.

### 7.3. Product-to-Category Reference Relationship

If products reference categories via identity keys, the foreign key should preserve tenant scope:

~~~sql
CREATE TABLE catalog_product_links (
    tenant_id bigint NOT NULL,
    product_id uuid NOT NULL,
    category_id uuid NOT NULL,
    PRIMARY KEY (tenant_id, product_id, category_id),

    CONSTRAINT catalog_product_links_category_fk
        FOREIGN KEY (tenant_id, category_id)
        REFERENCES catalog_categories(tenant_id, id)
        ON DELETE RESTRICT
);
~~~

In this example, the table models a product–category link; in a complete system, `product_id` would also need an FK to a `products` table with a matching tenant boundary. Do not assume the link table alone proves a product exists.

**Important:** `ON DELETE RESTRICT` prevents physically deleting a referenced category; it does **not** prevent setting `deleted_at` during archival. That is intentional under the history-preservation contract. The path that creates new links must check that the category is active using a concurrency-aware protocol, or consider stricter constraints if the invariant is mandatory. An FK does not check `deleted_at IS NULL`.

### 7.4. Historical Reads Differ from Active Reads

If an order from last year references an archived category, a history screen may need the category's name at the time of sale. Two options:

- Read the current category (including archived ones) by identity; its name may have changed since the sale.
- Store a snapshot of the name/code at transaction time on the order line to preserve actual historical context.

Active catalog browsing and historical evidence have different contracts. Never force a `JOIN` to active categories that causes old orders to vanish from reports.

## 8. Storage-Independent Java Port

Use immutable records to avoid sharing mutable entities across layers:

~~~java
import java.time.Instant;
import java.util.List;
import java.util.Optional;
import java.util.UUID;

public record CategoryRecord(
    long tenantId,
    UUID id,
    String code,
    String displayName,
    String description,
    long version,
    Instant createdAt,
    Instant updatedAt,
    Instant deletedAt
) {}

public record NewCategory(
    long tenantId,
    UUID id,
    String code,
    String displayName,
    String description
) {}

public interface CategoryRepository {
    CategoryRecord insert(NewCategory category);

    Optional<CategoryRecord> findActiveById(
        long tenantId, UUID categoryId);

    Optional<CategoryRecord> findActiveByCode(
        long tenantId, String normalizedCode);

    List<CategoryRecord> listActiveAfterCode(
        long tenantId, String afterCode, int limit);

    Optional<CategoryRecord> renameIfVersionMatches(
        long tenantId,
        UUID categoryId,
        long expectedVersion,
        String displayName,
        String description);

    Optional<CategoryRecord> archiveIfVersionMatches(
        long tenantId, UUID categoryId, long expectedVersion);
}
~~~

Port contract:

- `insert` returns the DB representation from `INSERT ... RETURNING`, but **does not claim the outer transaction has committed**.
- Active reads return only active rows; reporting/historical lookups require separate methods with authorization checks.
- `rename` and `archive` return `Optional.empty()` when no row matches all conditions.
- The port has no “change code” or “hard delete” methods, because current policy forbids them.
- The port does not emit HTTP responses, send emails, or publish directly to Kafka.
- Constraint/connection/timeout errors must surface in distinguishable types; never silently convert them into `Optional.empty()`.

### 8.1. Code Normalization at the Application Boundary

~~~java
import java.util.Locale;

public final class CategoryCode {
    private CategoryCode() {}

    public static String normalize(String input) {
        if (input == null) {
            throw new IllegalArgumentException("code is required");
        }
        String code = input.strip().toUpperCase(Locale.ROOT);

        if (!code.matches("[A-Z0-9][A-Z0-9_-]{1,39}")) {
            throw new IllegalArgumentException("invalid category code");
        }
        return code;
    }
}
~~~

Code calls `normalize` before touching the DB; the DB `CHECK` is the second line of defense. If input contains disallowed Unicode or out-of-range length, reject it cleanly instead of silently mutating it into another code that causes collisions.

### 8.2. When to Use an Entity with Domain Behavior?

A `Category` domain object can enforce state transitions and renaming rules, but it **must not** know JDBC URLs, `EntityManager`, or Spring details. The port accepts commands/data aligned with invariants; the adapter handles querying and mapping.

If using JPA, still maintain a clear distinction between domain entities, managed entities, and DTOs, and be careful with dirty checking: modifying an object in RAM is not evidence that a transaction committed. The port is a contract boundary, not a magic mechanism that turns every setter into a durable write.

## 9. Repository Error Matrix

| Symptom | Expected Outcome at Boundary | What Not to Do |
|---|---|---|
| Duplicate `(tenant, id)` or `(tenant, code)` | Duplicate/Conflict with verified cause | Generate a different ID and retry as a new operation |
| `CHECK`/`NOT NULL` violation | Validation/data integrity failure | Swallow the error or insert arbitrary defaults |
| `UPDATE`/`ARCHIVE` affects 0 rows | `MissingOrConflict` or `Optional.empty` per port | Always return `true` |
| Connection timeout before statement | Infrastructure unavailable | Return not found |
| Lost ACK on `COMMIT` | Unknown outcome, requires reconciliation | Assume DB rolled back |
| PostgreSQL `40001`/`40P01` | Transaction abort, consider retrying entire transaction | Infinitely retry a single SQL statement |
| Query canceled by deadline | Classified error with overall deadline | Retry without limit |
| Stale replica read | Freshness policy: primary/watermark or eventual result | Use stale result for authoritative write decisions |

PostgreSQL `SQLSTATE` helps diagnose issues, while mapping to exceptions/domain results depends on Spring/the adapter. Test the actual contract rather than depending on database error message strings.

## 10. Before Writing the Adapter, Define the Commit Boundary

An application service typically owns the use-case transaction; the repository simply executes SQL within that transaction:

~~~text
API / Command handler
    |
    v
Application service (@Transactional)
    |
    +-- Repository.insert/update/rename
    +-- OutboxRepository.appendEvent (if needed)
    |
    v
Transaction manager COMMIT
    |
    v
Caller receives normal result if the transaction-owning proxy succeeds
~~~

If a service method **joins an outer transaction**, returning from it does not mean the outer transaction has committed. If a method is invoked via self-invocation bypassing the proxy, `@Transactional` may not apply under standard proxy-based AOP.

**Rule:** state explicitly that the port returns the result of the statement/running transaction state; only promote a result to “saved” at the boundary that actually owns the commit and only up to the configured durability level.

## 11. JDBC Adapter: Enforcing the Contract with Conditional SQL

Examples use Spring's PostgreSQL `JdbcTemplate`. The adapter must ensure:

- Every query includes `tenant_id`.
- Parameters are bound, never concatenated into SQL.
- Every `UPDATE`/`ARCHIVE` modifies only active rows with a matching `version`.
- DB-generated columns are retrieved via `RETURNING` when required by the contract.
- Mutable/nullable fields are mapped with the proper types.
- Connections/transactions are managed by the `DataSource` and transaction manager.

### 11.1. Mapping a Row to `CategoryRecord`

~~~java
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Timestamp;
import java.time.Instant;
import java.util.UUID;
import org.springframework.jdbc.core.RowMapper;

final class CategoryRowMapper implements RowMapper<CategoryRecord> {
    @Override
    public CategoryRecord mapRow(ResultSet rs, int rowNum)
            throws SQLException {

        Timestamp deleted = rs.getTimestamp("deleted_at");
        return new CategoryRecord(
            rs.getLong("tenant_id"),
            rs.getObject("id", UUID.class),
            rs.getString("code"),
            rs.getString("display_name"),
            rs.getString("description"),
            rs.getLong("version"),
            rs.getTimestamp("created_at").toInstant(),
            rs.getTimestamp("updated_at").toInstant(),
            deleted == null ? null : deleted.toInstant()
        );
    }
}
~~~

The mapper uses JDBC timestamps with a tested timezone strategy; in real applications, verify driver/DB/session timezone behavior and `timestamptz`-to-`Instant` mapping. Do not blindly convert through a system `LocalDateTime` and assume it represents a UTC instant.

### 11.2. `INSERT` and `RETURNING`

~~~java
@Repository
public class JdbcCategoryRepository implements CategoryRepository {
    private static final CategoryRowMapper MAPPER =
        new CategoryRowMapper();

    private final JdbcTemplate jdbc;

    public JdbcCategoryRepository(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Override
    public CategoryRecord insert(NewCategory c) {
        List<CategoryRecord> rows = jdbc.query(
            """
            INSERT INTO catalog_categories
                (tenant_id, id, code, display_name, description)
            VALUES (?, ?, ?, ?, ?)
            RETURNING tenant_id, id, code, display_name, description,
                      version, created_at, updated_at, deleted_at
            """,
            MAPPER,
            c.tenantId(), c.id(), c.code(),
            c.displayName(), c.description()
        );

        if (rows.size() != 1) {
            throw new IllegalStateException("Unexpected insert count");
        }
        return rows.get(0);
    }

    // Other methods are shown below.
}
~~~

This is a partial adapter class. In a real implementation, place the methods below into the same class and import `List`, `UUID`, `Optional`, `JdbcTemplate`, and `Repository` accordingly.

**Meaning of `RETURNING`:** The row returned by the DB is the result of the statement within the current transaction. It does **not** confirm that the outer transaction has COMMITted. If a subsequent outbox write fails after `INSERT`, both must roll back per contract.

### 11.3. `FIND` Active by Identity

~~~java
@Override
public Optional<CategoryRecord> findActiveById(
        long tenantId, UUID categoryId) {

    List<CategoryRecord> rows = jdbc.query(
        """
        SELECT tenant_id, id, code, display_name, description,
               version, created_at, updated_at, deleted_at
        FROM catalog_categories
        WHERE tenant_id = ?
          AND id = ?
          AND deleted_at IS NULL
        """,
        MAPPER, tenantId, categoryId
    );
    return rows.stream().findFirst();
}
~~~

No matching row returns `Optional.empty()`. Connection/SQL errors are not caught and converted to empty. Infrastructure failures must propagate to the application layer to be classified and mapped appropriately.

If a method returns archived historical categories, it must have an explicit name and matching authorization. Never remove the `deleted_at` filter from `findActive` just to make an old report work.

### 11.4. `FIND` by Alternate Key Code

~~~java
@Override
public Optional<CategoryRecord> findActiveByCode(
        long tenantId, String normalizedCode) {

    List<CategoryRecord> rows = jdbc.query(
        """
        SELECT tenant_id, id, code, display_name, description,
               version, created_at, updated_at, deleted_at
        FROM catalog_categories
        WHERE tenant_id = ?
          AND code = ?
          AND deleted_at IS NULL
        """,
        MAPPER, tenantId, normalizedCode
    );
    return rows.stream().findFirst();
}
~~~

Callers must pass a normalized code (or the adapter re-validates it); do not rely on the database to lowercase/uppercase using an unspecified collation. Because of `UNIQUE(tenant_id, code)`, finding by code returns at most one row in a valid schema.

### 11.5. `LIST` with Keyset Cursor

~~~java
@Override
public List<CategoryRecord> listActiveAfterCode(
        long tenantId, String afterCode, int limit) {

    if (limit < 1 || limit > 100) {
        throw new IllegalArgumentException("Invalid page size");
    }

    // By domain rule: valid codes are always greater than empty string.
    String cursor = afterCode == null
        ? ""
        : CategoryCode.normalize(afterCode);

    return jdbc.query(
        """
        SELECT tenant_id, id, code, display_name, description,
               version, created_at, updated_at, deleted_at
        FROM catalog_categories
        WHERE tenant_id = ?
          AND deleted_at IS NULL
          AND code > ?
        ORDER BY code ASC
        LIMIT ?
        """,
        MAPPER, tenantId, cursor, limit
    );
}
~~~

Using an empty-string cursor is valid **because** the schema only allows codes starting with `A–Z` or `0–9`. If the domain permits empty codes, special Unicode/collations, or a different sort order, the cursor design must change accordingly.

Cursors from clients must be validated/encoded reliably and bound to tenant, filters, and sort order as needed. This query returns a page reflecting the state when `SELECT` executes; it does **not** guarantee a stable snapshot across multiple HTTP requests while rows are concurrently inserted or archived.

### 11.6. `RENAME` with `expectedVersion`

~~~java
@Override
public Optional<CategoryRecord> renameIfVersionMatches(
        long tenantId,
        UUID categoryId,
        long expectedVersion,
        String displayName,
        String description) {

    List<CategoryRecord> rows = jdbc.query(
        """
        UPDATE catalog_categories
        SET display_name = ?,
            description = ?,
            version = version + 1,
            updated_at = now()
        WHERE tenant_id = ?
          AND id = ?
          AND version = ?
          AND deleted_at IS NULL
        RETURNING tenant_id, id, code, display_name, description,
                  version, created_at, updated_at, deleted_at
        """,
        MAPPER,
        displayName, description, tenantId, categoryId, expectedVersion
    );
    return rows.stream().findFirst();
}
~~~

Never modify `id` or `code` in `UPDATE`, even if a caller sends a DTO containing those fields. When two writers submit the same `expectedVersion`, PostgreSQL resolves contention on the row and version predicate; only one mutation can advance from the old version to the new version assuming no other transaction error occurs.

If the application renames to the exact same stored values, the current contract **still increments `version`** on a successful `UPDATE`. If you want no-ops not to increment `version`, design an `IS DISTINCT FROM` condition and specify the semantics/return value explicitly rather than varying behavior silently across adapters.

### 11.7. Conditional `ARCHIVE`

~~~java
@Override
public Optional<CategoryRecord> archiveIfVersionMatches(
        long tenantId, UUID categoryId, long expectedVersion) {

    List<CategoryRecord> rows = jdbc.query(
        """
        UPDATE catalog_categories
        SET deleted_at = now(),
            version = version + 1,
            updated_at = now()
        WHERE tenant_id = ?
          AND id = ?
          AND version = ?
          AND deleted_at IS NULL
        RETURNING tenant_id, id, code, display_name, description,
                  version, created_at, updated_at, deleted_at
        """,
        MAPPER, tenantId, categoryId, expectedVersion
    );
    return rows.stream().findFirst();
}
~~~

A successful archive does not physically delete the row; `findActive` does not see it, while authorized historical reads can still retrieve the record. Replaying with the old `expectedVersion` returns empty; if the API wants `DELETE` to be idempotent in effect, the application layer must decide the appropriate response rather than ad-hoc changing the SQL.

### 11.8. What the Adapter Does Not Protect on Its Own

The methods above assume the caller already normalized the code, validated `displayName`, and obtained the tenant from a trusted source. Database constraints are the final safety net against bad data; contract validation at the API layer provides clearer error responses.

This adapter snippet does not yet include idempotency keys, outbox writes, API authorization, or retry policies. Those responsibilities live at the application service/transaction boundary; do not cram everything into a hard-to-test generic `save()` method.

## 12. Two-Layer Validation: Application and Database

The application must reject invalid input early, consistently, and with useful messages. The database must protect invariants when a writer bypasses that validation.

Example:

~~~java
public final class CategoryValidation {
    private CategoryValidation() {}

    public static String normalizeName(String input) {
        if (input == null) {
            throw new IllegalArgumentException("name is required");
        }
        String value = input.strip();

        if (value.isEmpty() || value.length() > 150) {
            throw new IllegalArgumentException("invalid display name");
        }
        return value;
    }

    public static long requireTenant(long tenantId) {
        if (tenantId <= 0) {
            throw new IllegalArgumentException("invalid tenant");
        }
        return tenantId;
    }
}
~~~

**Do not confuse the two whitespace rules:** Java `strip()` handles certain Unicode whitespace characters per Java rules, whereas PostgreSQL `btrim()` by default strips standard whitespace. If strict canonicalization is required, design a canonicalization rule and test with Unicode data and batch writers. The DB `CHECK` in the example provides baseline protection, while the application performs additional contract checks.

### 12.1. Edge Cases

- Code with lowercase letters, leading/trailing spaces, accents, Unicode, or illegal characters.
- Code lengths of 1, 2, 40, and 41 characters.
- Name equal to `NULL`, empty string, whitespace-only, accented Vietnamese, and emoji.
- `description` being `NULL` versus an empty string; decide whether to normalize.
- Invalid tenant or a tenant the actor is not authorized to access.
- Syntactically valid UUID that does not exist in the DB.
- Negative `version` or `version` overflowing `long` if supplied by input.
- Input containing characters like single quotes: must be bound, never concatenated into SQL.

Tests should also cover data coming from migrations or batch jobs, since not every writer passes through the same HTTP validation.

## 13. Do Not Use an ORM Entity as an API Contract

If an application uses JPA/Hibernate, it can map `catalog_categories` to an entity and use `@Version`. However:

- Setters on an entity only change an object in the persistence context; flush/commit remain separate milestones.
- Calling `merge` on a stale detached entity can overwrite fields unintentionally.
- `@Version` may detect conflicts at flush/commit time, not necessarily when setters run.
- `@Transactional` on self-invocation may not take effect under proxy-based Spring AOP.
- Returning a JPA entity directly from HTTP endpoints can leak internal fields, trigger lazy loading, or mislead callers into thinking the object is already committed.

In this lesson, the port returns immutable records and update methods specify explicit fields. Even if you swap the adapter to JPA, preserve the same behavioral contract; never force clients to know when the provider runs dirty checking or flushes.

## 14. Java Service: Controlling a Complete Use Case

A service should resolve the tenant from a trusted principal/context, run validation, invoke the repository inside a transaction, and translate statement outcomes into domain results.

~~~java
@Service
public class CategoryApplicationService {
    private final CategoryRepository categories;

    public CategoryApplicationService(CategoryRepository categories) {
        this.categories = categories;
    }

    @Transactional
    public CategoryRecord create(
            long authorizedTenantId,
            String rawCode,
            String rawName,
            String description) {

        long tenantId = CategoryValidation.requireTenant(
            authorizedTenantId);
        String code = CategoryCode.normalize(rawCode);
        String name = CategoryValidation.normalizeName(rawName);

        NewCategory candidate = new NewCategory(
            tenantId,
            UUID.randomUUID(),
            code,
            name,
            description
        );
        return categories.insert(candidate);
    }

    @Transactional
    public CategoryRecord rename(
            long authorizedTenantId,
            UUID categoryId,
            long expectedVersion,
            String rawName,
            String description) {

        if (expectedVersion < 0) {
            throw new IllegalArgumentException("Invalid version");
        }
        String name = CategoryValidation.normalizeName(rawName);

        return categories.renameIfVersionMatches(
            authorizedTenantId,
            categoryId,
            expectedVersion,
            name,
            description
        ).orElseThrow(() ->
            new CategoryConflictOrNotFoundException()
        );
    }
}
~~~

This example assumes `CategoryConflictOrNotFoundException` exists in the application domain, along with the corresponding Spring/UUID imports and a transaction manager for the primary `DataSource`. Do not use the `create` method above as-is for an **HTTP idempotency contract** and claim replay is completely safe: it generates a new UUID on every attempt. When an API needs idempotency, add a request key and transaction logic per the next section.

### 14.1. Authorization Before Calling the Repository

`authorizedTenantId` must be derived from a verified identity/principal, not an ID chosen by the client. If the request path contains a tenant ID, explicitly compare it against the actor's permissions/claims before querying.

A `WHERE tenant_id` clause in the repository is a necessary boundary, but it **does not replace verifying which `tenantId`s the actor may access**. An attacker could send a valid UUID belonging to another tenant; the backend must never query directly with an attacker-chosen `tenantId`.

### 14.2. Writing Audit/Outbox Entries in the Same Local Transaction

A `create` that needs to emit an event can use:

~~~java
@Transactional
public CategoryRecord createWithOutbox(CreateCategoryCommand command) {
    CategoryRecord row = categories.insert(command.toNewCategory());
    outbox.appendCategoryCreated(row.tenantId(), row.id(),
                                 row.code(), row.version());
    return row;
}
~~~

This is pseudocode with an outbox, command, and transaction manager configured on the same DB. If the outbox `INSERT` fails, the category `INSERT` must roll back. Never publish an event directly before `COMMIT` and assume the business state is durable. A dispatcher can still redeliver events on retry, so event IDs and consumer idempotency remain necessary.

### 14.3. At Which Boundary Does Saving a Service Result Take Effect?

With a Spring proxy that truly opens and owns the transaction, a caller **outside the proxy** receives a normal return after the commit succeeds. If the method joins an outer transaction, returning from the method does not prove the outer transaction has committed. Never return HTTP success from inside a transaction before the transaction owner completes.

## 15. Idempotency: One Intent Must Not Create Two Categories

An HTTP client can time out after the server has already `COMMIT`ted. If the server generates a new UUID on every `create` call, two requests with the same body could be:

- Two distinct valid user intents.
- One intent resent by the client because it missed the response.
- A failed request automatically retried by a proxy or job.

**You cannot distinguish these cases merely by comparing codes or inspecting objects in the JVM.** A `UNIQUE` code prevents two rows with the same code within a tenant, but does not define the response for a replay or how the same key with a different payload must be handled.

### 15.1. Idempotency Contract at the API

Endpoint design:

~~~text
POST /categories
Idempotency-Key: 5a2f0bb6-aac6-4c7f-b7e7-63dc8074c0dd

Payload: { code: "SACH", displayName: "Sách" }
~~~

Contract:

1. Key `R` is scoped to the tenant and the `CreateCategory` operation.
2. The first successful processing of `R` stores both the category and the idempotency record in the same transaction.
3. Replaying `R` with the **same canonical payload** returns the stored category/result or a defined processing status.
4. Replaying `R` with a different payload is rejected without altering the previous result.
5. Request keys have a retention period long enough to cover the client retry window; post-expiration behavior must be documented.
6. When the `COMMIT` outcome is unknown, reconcile against the current primary by key `R` rather than reading a lagging replica and creating a new record.

### 15.2. Request Key Schema

~~~sql
CREATE TABLE category_create_requests (
    tenant_id bigint NOT NULL,
    request_key uuid NOT NULL,
    payload_hash bytea NOT NULL,
    category_id uuid NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),

    PRIMARY KEY (tenant_id, request_key),
    CONSTRAINT category_request_hash_size
        CHECK (octet_length(payload_hash) = 32),

    CONSTRAINT category_request_category_fk
        FOREIGN KEY (tenant_id, category_id)
        REFERENCES catalog_categories(tenant_id, id)
);
~~~

This example uses a 32-byte digest (such as SHA-256) to compare canonical payloads rather than using a plain hash as a secret-protection layer. Do not log sensitive payloads. If inputs contain nullable fields, varying JSON key orders, or different whitespace, define canonicalization explicitly so “same payload” is determined consistently.

### 15.3. An Execution Protocol with Explicit Transactions

You can structure it as follows:

~~~text
BEGIN transaction
  Read request (tenant, R) if it already exists.
    - Same payload_hash: return referenced category/result.
    - Different payload_hash: reject.
  If not found:
    - INSERT new category.
    - INSERT category_create_requests(tenant, R, hash, categoryId).
COMMIT
~~~

**Critical race:** two transactions can simultaneously not see request `R` and both attempt to create it. `PRIMARY KEY` on `(tenant, R)` protects uniqueness, yet the loser may hit `UNIQUE category_code` or the request key before seeing the competitor's outcome.

Handle constraint conflicts in a controlled way: roll back the failed transaction, **start a new transaction** to read request `R` from the primary, compare hashes, and return the committed result if they match; if no record is visible yet (competitor still running or outcome unknown), wait/backoff within a deadline and re-reconcile. Never merely catch `DuplicateKeyException` inside an aborted PostgreSQL transaction and continue running `SELECT` on that same failed transaction.

A more advanced design can serialize upfront via a request-key claim with a locked row and a `PROCESSING` status, provided it guarantees never leaving a `PROCESSING` row committed without a stale-claim recovery protocol. Here the contract matters more than the specific SQL mechanism.

### 15.4. Duplicate Code vs. Duplicate Request Key

If two actors send **two different keys** with the same code `SACH`, that is a business-key conflict; the API should return duplicate/conflict per contract. Do not return the existing category as if two distinct requests shared one intent.

If an actor sends the same key `R` and switches the code on retry, that is a mismatched-payload replay—it must be rejected; never let one key gradually represent different operations.

### 15.5. Do Not Treat Timeouts as Rollbacks

~~~text
Client -> POST R
Service -> PostgreSQL COMMITs category C1 and request R
ACK is lost
Client sees timeout
Client -> POST R again
Service -> returns C1 for request R
~~~

If the client generates a new key `R2` on retry, the server no longer has sufficient evidence that it is the same intent. Thus the key must be generated and preserved stably at the request boundary, never regenerated arbitrarily on each retry.

## 16. Concurrency: Version Is Part of the Contract, Not Decoration

### 16.1. Two Users Renaming Concurrently

~~~text
T0: Category C1, name="Books", version=4

Actor A reads version=4
Actor B reads version=4

A renames to "Academic Books", expectedVersion=4
B renames to "Children's Books", expectedVersion=4
~~~

With `UPDATE ... WHERE version=4`, only one mutation from version 4 can update the row; the other transaction sees 0 rows or an appropriate transaction conflict error. Once the winner `COMMIT`s, `version` becomes 5.

**If the version condition is omitted**, the later request can silently overwrite the earlier user's name, even though the edit was based on stale data. That is a lost update.

### 16.2. Contention Between Rename and Archive

Two requests arrive with `version=7`: one rename, one archive. Because both `UPDATE` statements require `deleted_at IS NULL` and `version=7`, only one can win from the same state:

- Rename wins: row stays active at `version=8`.
- Archive wins: row becomes archived at `version=8`.
- Never allow both operations to report success with the same `expectedVersion`.

If archiving must always take precedence over renaming, a dedicated contract/locking protocol is required; optimistic CAS resolves strictly by commit schedule and does not define business priority on its own.

### 16.3. Version Must Increment Only for Valid Mutations

If a rename fails because the name is invalid, `version` must not increment. If `UPDATE`/`ARCHIVE` succeeds, `version` increments exactly once. If another transaction rolls back after an `UPDATE`, the committed `version` retains its prior value.

If an entity uses a trigger that auto-increments `version` and the adapter also increments it, a single update can increment by 2; tests must catch this. Choose **a single source responsible for incrementing `version`** and document it in the contract.

### 16.4. Multi-Table Contention

Suppose business rules require: products may only be linked to an active category.

~~~text
T1: Check that category C1 is active.
T2: Archive category C1.
T1: INSERT product-category link to C1.
~~~

A foreign key can allow the link because the row still exists, even though the category is archived. If the invariant “every new link must point to an active category” is mandatory, coordination is needed:

- `T1` locks the category in a mode strong enough to serialize with archival and checks `deleted_at` inside the transaction before `INSERT`.
- `T2` uses a compatible `UPDATE`/lock so it cannot bypass `T1`'s check without coordination.
- You may also separate active product links from historical links, or use a different state machine.
- Test actual interleavings, not just unit tests calling `isActive()` in Java.

In particular, normal `SELECT FOR KEY SHARE` from an FK does not cover every business requirement for synchronizing `deleted_at` state. If using explicit locks, understand the lock modes, row updates, deadlocks, and performance characteristics of your DBMS.

## 17. Reading Categories: Freshness and Page Stability

### 17.1. Read-After-Create and Read-After-Rename

If a `POST` create/rename writes to the primary and a subsequent `GET` hits an asynchronous replica, the `GET` may return 404 or the old name during the replay lag window. The contract must choose:

- Route post-write `GET`s to the primary for use cases needing read-your-writes.
- Or have clients carry a `minVersion`/watermark and only accept replicas that have caught up to it.
- Or publish eventual consistency in the API and display synchronization status in the UI.

Never interpret a result from a lagging replica as proof that a create rolled back or a category disappeared.

### 17.2. Cache Keys Must Include the Tenant

A cache key using only the category code can mix two tenants:

~~~text
Wrong:   category:SACH
Right:   category:{tenantId}:SACH
~~~

Right only as far as **namespacing** goes; the cache must still enforce access control, TTL, invalidation, versioning, and whether the category was archived.

If a rename/archive commits in the DB and the process dies before invalidating the cache, the cache can retain stale state. Use bounded TTLs, versioned keys, transactional outbox-driven invalidation, and primary routing for paths requiring strict freshness.

### 17.3. Why Not Cache Shared Mutable `Category` Objects?

An in-memory cache holding references to the exact same mutable `Category` object in a JVM can let a setter in request A expose uncommitted changes to request B. Use immutable DTOs/records, avoid sharing managed entities, and separate cache entries from the authoritative data source.

### 17.4. Keyset Pagination and Data Changes Between Pages

With an immutable, per-tenant `UNIQUE` code, keyset pagination by code gives deterministic page ordering. However, if two HTTP requests run against different snapshots, a new category inserted before a cursor that has already passed will **not appear** on subsequent pages.

Therefore:

- UI listings can usually tolerate a live-changing result set.
- Exact full-catalog exports at a point in time require a dedicated snapshot/job.
- Cursors should encode tenant/filter/sort scope and an expiration policy.
- Do not use `OFFSET` on rapidly changing data while promising rows will never duplicate or be skipped.

### 17.5. Reading Archived Categories for History

A public `GET` active endpoint can return not-found for archived categories. However, order history reads still need to interpret old categories; provide a dedicated read path with restricted permissions, or historical snapshots on orders.

Never hard-delete categories just to make active `GET` responses empty: doing so can break FKs, reports, or audits.

## 18. Security and Multi-Tenant Boundaries

Categories have clear identities, but an identity **is neither a secret nor an authorization credential**.

### 18.1. Do Not Use Client-Supplied IDs to Authenticate Tenants

A request:

~~~text
PATCH /tenants/202/categories/C1
Authorization: token for tenant 101
~~~

The backend must compare the path tenant against the security context. If the actor lacks permission for tenant 202, reject before querying. Never extract `202` from the URL and pass it straight into `repository.rename(202, ...)`.

SQL still needs `WHERE tenant_id` to limit the blast radius of application bugs or cross-tenant UUID collisions. PostgreSQL RLS can serve as an extra defense layer, provided DB roles, session settings, and connection pools are configured properly; RLS does not replace API authorization policies.

### 18.2. Do Not Leak the Existence of Other Tenants' Categories

If a category belongs to tenant B, an API serving an actor from tenant A may return 404 instead of 403 to avoid leaking identity existence, depending on the contract. In all cases ensure tenant B's row is **never modified**. An empty repository result when `WHERE tenant_id` mismatches helps enforce scoping, but does not replace principal authentication.

### 18.3. Auditing and Sensitive Data

Categories are typically not highly sensitive, yet `tenantId`, internal names, actors, and edit histories can still be business data requiring protection. Log/audit appropriately:

- Authenticated actor identity, tenant, `categoryId`, `commandId`.
- Old/new versions and operation type.
- Transaction/correlation IDs for investigation.
- Never write tokens, connection passwords, or secrets into error logs.
- Distinguish “requested” from “committed”; business audit events should align with the proper transaction boundary.

### 18.4. SQL Injection and Special Codes

Even though codes use an ASCII regex, always bind SQL parameters. If international codes or names containing quotes are supported later, parameterization continues to protect queries. Never use user input directly to build dynamic `ORDER BY` clauses or table names; for optional sorting, map from an explicit allowlist of fields.

## 19. Connection and Transaction Errors: What Must the Contract Say When the Outcome Is Unknown?

### 19.1. Practical Error Classification

| Error | Detection Source | Handling Approach |
|---|---|---|
| Duplicate PK/code | PostgreSQL `UNIQUE`, typically `SQLSTATE 23505` | Conflict; reconcile idempotency key if replay |
| Invalid code/name | Validation and `CHECK`, possibly `23514`/`23502` | Do not write; report input/data error |
| Version mismatch | `UPDATE ... WHERE version` does not match | Conflict/refresh, do not overwrite |
| Connection pool timeout | Pool cannot grant connection in time | Infrastructure unavailable, deadline/bulkhead |
| Lock wait/cancel | DB/driver statement timeout | Determine transaction outcome and roll back |
| Deadlock `40P01` | DB aborts one transaction | Retry whole transaction when safe, within budget |
| Serialization `40001` | DB detects serialization anomaly | Retry whole transaction when safe |
| `08xxx` error class | Connection error | Can produce unknown outcome on `COMMIT` |
| HTTP 504 after create | No upstream response | Do not assume DB did not create the category |

Never collapse all failures into `NotFound`; a read failing because the DB is unavailable is fundamentally different from a nonexistent record.

### 19.2. Retries Must Have a Stopping Point

A retry policy should enforce an overall deadline, maximum attempt count, exponential backoff with jitter, and apply only to errors/operations explicitly designated retryable. Unbounded retries while the DB is overloaded can trigger a retry storm that worsens the outage.

In particular, retrying **the whole transaction** after `40001`/`40P01` differs from retrying a single `INSERT` inside an already-aborted transaction. In PostgreSQL, once a SQL error puts the transaction into the aborted state, you must roll back and start a fresh transaction.

### 19.3. Do Not Hold Long Transactions While Waiting on External Services

If a service opens a PostgreSQL transaction, locks a category row, and waits for an external system, it holds connections/locks longer, increasing latency and deadlock risk. When synchronizing search or brokers, write to an outbox in the same local transaction and let a worker process it post-commit with idempotent consumers.

### 19.4. Failover and ACKed Data

With asynchronous replication, a commit ACKed by the old primary may be absent on the new primary if failover promotes a node that had not received that commit. This is an RPO/replication policy problem, not merely a “stale SELECT.” The persistence contract must state the durability/availability guarantees committed by the organization; idempotency/reconciliation and backup/DR must be tested accordingly. Never assume every PostgreSQL setup guarantees `RPO=0`.

## 20. Evolving Schema Without Breaking Identity

A category with a stable identity usually outlives a single application version. When extending the schema, preserve references, code aliases if any, and compatibility across multiple running service versions.

### 20.1. Expand → Migrate → Contract

~~~mermaid
flowchart LR
    A["Schema and app v1"] --> B["Expand compatible columns/constraints"]
    B --> C["Writer v2 coexists with v1"]
    C --> D["Backfill and reconciliation"]
    D --> E["Reader v2 + cutover"]
    E --> F["Contract after observation"]
~~~

For example, if the old table lacked `description`/`version`:

~~~sql
ALTER TABLE catalog_categories
ADD COLUMN description text;

ALTER TABLE catalog_categories
ADD COLUMN version bigint;
~~~

This is only the expand phase, insufficient for the current contract on its own. You must decide how `NULL` versions on legacy rows are handled, whether legacy writers continue updating without incrementing `version`, and when to apply `CHECK`/`NOT NULL`.

**Primary risk:** deploying a new writer using `version` CAS while an old writer still updates rows without incrementing `version`. Optimistic concurrency then protects only part of traffic, allowing lost updates. Control all writers or design a DB-level compatibility mechanism, and test mixed-version races before cutover.

### 20.2. Inspect Data Before Adding `UNIQUE`/`CHECK`

~~~sql
SELECT tenant_id, code, COUNT(*) AS duplicate_count
FROM catalog_categories
GROUP BY tenant_id, code
HAVING COUNT(*) > 1;

SELECT tenant_id, id, code
FROM catalog_categories
WHERE code IS NULL
   OR code !~ '^[A-Z0-9][A-Z0-9_-]{1,39}$';

SELECT COUNT(*) AS missing_versions
FROM catalog_categories
WHERE version IS NULL;
~~~

Never silently rewrite codes on records with external references just to make a migration pass. Classify legacy records, mappings, and conflict resolution according to business rules. Backfill in checkpointed, idempotent batches, then verify that newly created records during the run also comply with constraints.

### 20.3. Never Change `categoryId` When Modifying Attributes

If a category is renamed, `categoryId` must remain unchanged so products and reports do not break links. If changing codes becomes a requirement, add a code-transition contract, historical aliases, and handling for legacy URLs/imports. Never create a new `categoryId` and delete the old one just to change a code.

### 20.4. Migration and Rollback

Prerequisites before dropping old fields:

- All writers and readers understand the new representation.
- Reconciliation by key and protected invariants has succeeded.
- No batch/ETL/consumer still reads the old field.
- Tested backup/restore, RPO/RTO, and retention are in place.
- Application rollback will not read an old field that has stopped being updated.
- A forward-fix plan exists in case mapping bugs surface after cutover.

A “migration tool applied” status does not replace verifying committed data and application behavior.

## 21. Contract-Based Testing Against Real PostgreSQL

Unit tests for `CategoryCode` and `CategoryValidation` are useful, but they do not prove `UNIQUE`, transactions, row locks, or JDBC mapping. Those must be tested against real PostgreSQL using the schema from production migrations.

### 21.1. Testcontainers Harness

~~~java
@SpringBootTest
@Testcontainers
class CategoryRepositoryIT {
    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16");

    @DynamicPropertySource
    static void dbProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired CategoryRepository categories;
    @Autowired JdbcTemplate jdbc;
    @Autowired TransactionTemplate tx;

    @BeforeEach
    void clean() {
        // Use only when tests own an isolated DB/schema, not run in parallel.
        jdbc.execute("TRUNCATE TABLE catalog_categories CASCADE");
    }
}
~~~

This example is a skeleton requiring JUnit Jupiter, Spring Test/Jdbc, Testcontainers PostgreSQL/JUnit, migrations, and a configured transaction manager. Never run destructive cleanup against shared production/staging environments; when foreign keys or parallel tests share a DB, design fixture isolation instead of arbitrary `TRUNCATE CASCADE`.

### 21.2. Create: Correct Identity and Version

~~~java
@Test
void createStoresIdentityAndInitialVersion() {
    UUID id = UUID.randomUUID();

    CategoryRecord returned = categories.insert(
        new NewCategory(101L, id, "SACH", "Sách", null)
    );
    CategoryRecord stored =
        categories.findActiveById(101L, id).orElseThrow();

    assertEquals(id, returned.id());
    assertEquals(id, stored.id());
    assertEquals("SACH", stored.code());
    assertEquals("Sách", stored.displayName());
    assertEquals(0L, stored.version());
    assertNull(stored.deletedAt());
    assertNotNull(stored.createdAt());
}
~~~

Without an outer test transaction, `JdbcTemplate` `INSERT` auto-commits under standard configuration and the subsequent read observes the committed row. For `@Transactional` services, invoke through the proxy and ensure the transaction finishes before asserting committed state.

### 21.3. Per-Tenant `UNIQUE`

~~~java
@Test
void duplicateCodeInOneTenantIsRejected() {
    UUID first = UUID.randomUUID();
    UUID second = UUID.randomUUID();

    categories.insert(new NewCategory(
        101L, first, "SACH", "Sách", null
    ));
    assertThrows(DuplicateKeyException.class, () ->
        categories.insert(new NewCategory(
            101L, second, "SACH", "Tên khác", null
        ))
    );

    assertEquals(first, categories
        .findActiveByCode(101L, "SACH")
        .orElseThrow().id());
    assertTrue(categories.findActiveById(101L, second).isEmpty());
}
~~~

If the adapter translates errors into a custom domain exception, assert the adapter's public contract rather than binding tests to a Spring exception class. Also add tests verifying the same code is allowed in two tenants and the same UUID across two tenants never collides on lookup.

### 21.4. Rename Prevents Stale Versions Without Changing Code

~~~java
@Test
void renameUsesVersionWithoutChangingCode() {
    UUID id = UUID.randomUUID();
    categories.insert(new NewCategory(
        101L, id, "SACH", "Sách", null
    ));

    CategoryRecord renamed = categories.renameIfVersionMatches(
        101L, id, 0L, "Sách & Tạp chí", null
    ).orElseThrow();

    assertEquals("SACH", renamed.code());
    assertEquals("Sách & Tạp chí", renamed.displayName());
    assertEquals(1L, renamed.version());

    assertTrue(categories.renameIfVersionMatches(
        101L, id, 0L, "Ghi đè", null
    ).isEmpty());

    assertEquals("Sách & Tạp chí",
        categories.findActiveById(101L, id)
            .orElseThrow().displayName());
}
~~~

### 21.5. Archive Preserves Historical Records

~~~java
@Test
void archiveHidesActiveButKeepsRow() {
    UUID id = UUID.randomUUID();
    categories.insert(new NewCategory(
        101L, id, "DIENTU", "Điện tử", null
    ));

    CategoryRecord archived = categories
        .archiveIfVersionMatches(101L, id, 0L)
        .orElseThrow();

    assertNotNull(archived.deletedAt());
    assertEquals(1L, archived.version());
    assertTrue(categories.findActiveById(101L, id).isEmpty());
    assertTrue(categories.findActiveByCode(101L, "DIENTU").isEmpty());

    Long count = jdbc.queryForObject(
        """
        SELECT COUNT(*) FROM catalog_categories
        WHERE tenant_id = ? AND id = ?
        """,
        Long.class, 101L, id
    );
    assertEquals(1L, count);
}
~~~

Merely asserting `findActive` is empty does not prove “soft delete”: an accidental physical `DELETE` would pass that test too. Querying the historical row directly preserves the intended semantics.

### 21.6. Transaction Rollback

~~~java
@Test
void failedTransactionDoesNotPersistCategory() {
    UUID id = UUID.randomUUID();
    assertThrows(IllegalStateException.class, () ->
        tx.executeWithoutResult(status -> {
            categories.insert(new NewCategory(
                101L, id, "TX-TEST", "Thử nghiệm", null
            ));
            throw new IllegalStateException("Later step failed");
        })
    );

    assertTrue(categories.findActiveById(101L, id).isEmpty());
}
~~~

This test assumes `tx` uses the same `DataSource`/transaction manager and is not masked by an outer test transaction. If `create` also writes to an outbox, inject a failure in the outbox step and verify both tables roll back.

## 22. Testing Concurrency, Network Errors, and API Paths

### 22.1. Two Renames with the Same `expectedVersion`

~~~java
@Test
void competingRenamesCannotBothWin() throws Exception {
    UUID id = UUID.randomUUID();
    categories.insert(new NewCategory(
        101L, id, "RACE", "Ban đầu", null
    ));

    ExecutorService workers = Executors.newFixedThreadPool(2);
    CountDownLatch start = new CountDownLatch(1);

    try {
        Future<Boolean> first = workers.submit(() -> {
            start.await();
            return categories.renameIfVersionMatches(
                101L, id, 0L, "Tên A", null
            ).isPresent();
        });
        Future<Boolean> second = workers.submit(() -> {
            start.await();
            return categories.renameIfVersionMatches(
                101L, id, 0L, "Tên B", null
            ).isPresent();
        });

        start.countDown();
        boolean a = first.get(10, TimeUnit.SECONDS);
        boolean b = second.get(10, TimeUnit.SECONDS);

        assertTrue(a ^ b, "Exactly one mutation must succeed");

        CategoryRecord current = categories
            .findActiveById(101L, id).orElseThrow();

        assertEquals(1L, current.version());
        assertEquals(a ? "Tên A" : "Tên B",
                     current.displayName());
    } finally {
        workers.shutdownNow();
    }
}
~~~

This example requires `java.util.concurrent.*` imports and the corresponding JUnit assertions. Fixtures must commit before the two threads acquire separate connections, and the pool must have sufficient capacity. The latch only synchronizes start time rather than the exact lock schedule, yet the assertion “no two updates both win from version 0” remains valid.

### 22.2. Rename Competing with Archive

Two tasks use the same `expectedVersion=0`: one rename and one archive. Expect only one mutation to succeed:

- Rename wins: active record with `version=1`, new name.
- Archive wins: archived record with `version=1`, `getActive` empty.
- Never allow both operations to return success from `version=0`.
- Data in another tenant with the same UUID remains unchanged.

### 22.3. SQL Tenant-Scope Test

Create categories with the same UUID in tenants 101 and 202 with different names. Assert:

- `findActiveById(101, id)` returns tenant 101's row.
- `findActiveById(202, id)` returns tenant 202's row.
- `rename(101, id, ...)` only updates tenant 101.
- `archive(202, id, ...)` does not affect tenant 101.
- An API call with an unauthorized principal cannot switch the tenant path to operate on another tenant.

### 22.4. Idempotency Test After Lost `COMMIT` ACK

In a controlled fault-injection environment:

~~~text
Request R to API
  -> DB writes category C1 + request key R
  -> COMMIT succeeds
  -> Response blocked on return path
Client sees timeout
Client retries R with same payload
  -> API reads request R from primary
  -> Returns C1, does not create C2
~~~

Do not treat random socket disconnects as accurately reproducing “commit then lost ACK.” Verify the transaction actually committed before blocking the response, or bound the test's conclusions strictly to the window tested.

### 22.5. Failure Test Table

| Scenario | Assertion |
|---|---|
| Code fails regex | Validation/DB constraint rejects, no row created |
| Duplicate code within same tenant | One row persisted, not overwritten |
| Same code across different tenants | Two valid rows |
| Rename with stale version | 0 rows changed, current version preserved |
| Competing rename and archive | Only one transition succeeds |
| Duplicate archive | No further changes, version does not increment twice |
| Historical FK reference | Archive does not break link; hard delete is controlled |
| Outbox `INSERT` fails | Category + outbox roll back together |
| Query pool timeout | Infrastructure error, never returns not found |
| Lost DB `COMMIT` ACK | Unknown outcome, safe key-based replay |
| Replica lag | Read-after-write honors freshness contract |
| Mixed-version schema migration | No writer breaks version invariant |
| Backup restore | Category ID/code/references remain consistent |

### 22.6. Repository-Independent HTTP Contract

An API may choose:

| Request | Success | Typical Failures |
|---|---|---|
| `POST /categories` + idempotency key | `201`/replay response per contract | `400` input, `409` duplicate/mismatched payload |
| `GET /categories/{id}` | `200` if active | `404` when missing/archived/disallowed to reveal |
| `GET /categories?after=...` | `200` list with next cursor | `400` invalid limit/cursor |
| `PATCH /categories/{id}` with `If-Match` | `200`/`204`, version increments | `412` stale precondition; `404` per policy |
| `DELETE /categories/{id}` with `If-Match` | `204` or archived representation | `412`/`404` per policy |

`ETag`/`If-Match` must map accurately to `expectedVersion` and be checked at the database. An HTTP `DELETE` can be idempotent in effect even if two calls return different statuses; do not force `repository.archive` to always return success on already-archived rows if the repository contract returns `false`/empty.

## 23. Performance Tuning and Observing the Storage Boundary

A correct design that ignores load can make both reads and writes too slow. However, optimization must be driven by access patterns—never add indexes and caches merely because “it might be faster.”

### 23.1. Primary Queries

| Query | Desired Access Path | What to Measure |
|---|---|---|
| Find by tenant+ID | `PRIMARY KEY (tenant_id, id)` | p95/p99, rows scanned |
| Find by tenant+code | `UNIQUE(tenant_id, code)` | Selectivity, index usage |
| List active after code | Range on code with active filter | Sort cost, `LIMIT`, page size |
| List recent active | Partial index `(tenant_id, updated_at, id)` | Buffer reads, index size |
| Rename/Archive by version | Seek row by PK then check version | Row locks, deadlocks, throughput |
| Read category history | Tenant+ID including archived | Authorization, retention |

If one tenant is huge while many others are small, system-wide averages can mask slow queries on the large tenant. Evaluate data size distributions and query plans.

### 23.2. Reading Execution Plans

~~~sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT id, code, display_name, version
FROM catalog_categories
WHERE tenant_id = 101
  AND deleted_at IS NULL
  AND code > 'SACH'
ORDER BY code ASC
LIMIT 50;
~~~

`EXPLAIN ANALYZE` actually runs the `SELECT`. Run it only on appropriate data/conditions and inspect buffers, rows, timing, and sort/index scan nodes. Do not assert exact execution-plan text in tests because planner choices change with statistics, cardinality, and PostgreSQL versions.

### 23.3. Connection Pools Are Finite Resources

Suppose 15 instances each allow up to 20 physical connections; the service alone can open up to 300 connections before counting jobs, migrations, or admin sessions. Database `max_connections`, memory, CPU, and transaction workload must be capacity-planned. A test creating a new pool per request can exhaust connections regardless of index design.

Controls:

- Pool sizing and worker/instance counts.
- Connection acquisition timeouts, statement timeouts, and transaction deadlines.
- Never hold transactions or row locks while calling external HTTP/KMS/brokers.
- Circuit breakers/bulkheads protecting the primary if read replicas fail and all `GET`s fall back.
- Retry budgets to prevent transient errors from turning into request storms.

### 23.4. Diagnostic Metrics

- Create/rename/archive successes, duplicates, conflicts, and invalid inputs.
- `SQLSTATE` by error group, rollbacks, and transaction timeouts.
- Pool active/idle/pending counts and acquisition latency.
- Query latency p50/p95/p99 by operation and tenant size class.
- Optimistic-lock conflicts per operation.
- Outbox pending/retry/duplicate deliveries and consumer lag.
- Cache hit/stale detections and replica replay lag when applicable.
- Migration backlog, constraint mismatches, and request-key replays.
- Restore rehearsal success and observed RPO/RTO.

Never use category codes or sensitive payloads as unbounded-cardinality metric labels; when investigating specific records, use trace IDs or authorized audit logs.

### 23.5. Backups and Identifiable Data

Backups must not only restore the categories table; they must preserve references to products, aliases/outbox, and sufficient history to explain transactions. A restore drill must verify:

- `(tenant, id)` keys and `UNIQUE` codes remain intact.
- Foreign keys to categories remain valid.
- Archive semantics do not turn historical categories into missing rows.
- Schema/migration version matches the restored binary.
- Permissions and TLS connections are properly reconfigured.
- Whether post-snapshot writes were lost only within the expected RPO.

### 23.6. Do Not Optimize by Breaking the Contract

Examples of bad optimizations:

- Dropping `WHERE tenant_id` to leverage an index that looks faster.
- Removing the `version` check because concurrent updates raise latency.
- Routing all reads to replicas while still promising read-your-writes.
- Caching a single global mutable entity shared across tenants.
- Hard-deleting archived rows to shrink the table even though historical products reference them.
- Swallowing timeouts and returning `Optional.empty()` to make the API look “fast.”

Performance is part of the operational contract, but it must never be bought at the cost of data safety or invariant violations.

## 24. End-to-End Case Study: From Request to Committed State

### 24.1. Step 1 — Creating a Category

An actor in tenant 101 wants to create `SACH`:

~~~text
POST /categories
Idempotency-Key: 7c4183b2-7670-48a4-a3df-9facce52e45f

Body: code=" sach ", displayName="Sách"
~~~

The service authenticates the actor, resolves `tenant=101`, normalizes code `SACH`, validates the name, assigns `categoryId C1`, and writes the category and idempotency record in one transaction. After `COMMIT` succeeds, the caller receives a response containing:

~~~json
{
  "id": "4d9b5006-3c83-4f59-89a7-24ebfe777311",
  "code": "SACH",
  "displayName": "Sách",
  "version": 0,
  "archived": false
}
~~~

UUIDs and `Idempotency-Key` values here are illustrative; real systems must issue valid request keys, scope by tenant, and verify identity via auth context. Never send HTTP `201` from inside the transaction before the transaction owner completes if the API guarantees the write is confirmed.

### 24.2. Step 2 — Looking Up by ID and Code

`GET` by `(tenant=101, id=C1)` and `GET` by code `SACH` must both resolve to `C1`, provided the read source has caught up with the commit. In tenant 202, `SACH` may point to a different category and must never return `C1`.

If a read replica has not replayed yet, use cases requiring read-your-writes must read from the primary or use a watermark/version protocol; never infer a `POST` rollback from a stale `GET` response.

### 24.3. Step 3 — Renaming with Version Check

Actor A reads the category at `version=0` and sends Rename with `expectedVersion=0` to “Sách & Tạp chí”. The conditional `UPDATE` and `COMMIT` succeed: `categoryId C1` and code `SACH` remain unchanged, `displayName` is updated, and `version=1`.

Actor B later sends Rename with `expectedVersion=0` to “Sách thiếu nhi”: the `UPDATE` returns 0 rows; per contract, the API returns precondition failed/conflict or prompts a refresh. A's name is not overwritten.

### 24.4. Step 4 — Archiving Without Losing References

A historical product holds `categoryId C1`. An authorized actor archives `C1` with `expectedVersion=1`:

~~~text
Category C1: deletedAt != NULL, version=2
GET active category C1 -> not returned
Product link -> C1 still exists in DB
Historical report -> can interpret the old category
Create another category code=SACH -> rejected by UNIQUE
~~~

If the business wants to block creating new product links to archived `C1`, check active status with an appropriate transactional protocol rather than relying solely on the FK.

### 24.5. Step 5 — Another Create Request Times Out

A client sends Create for code `PHUKIEN` with key `R2`. `COMMIT` completes, but the response is lost. The client retries with **the same `R2` and same payload**; the service returns the stored `categoryId`. If the client uses a new `R3` and the server generates a new UUID, `UNIQUE(code)` may still block duplicate codes, yet it does not replace the replay-result policy.

### 24.6. Step 6 — Changing the Schema

Developers want to add `search_label`. The expand/backfill/validate/reader-cutover workflow must keep `C1` and other UUIDs stable while preserving code uniqueness and `version` CAS throughout the mixed-version phase. Only after reconciliation and observation do you contract the legacy parts.

### 24.7. Case Study Acceptance Criteria

| Condition | Evidence |
|---|---|
| Stable identity | UUID remains constant across rename/archive |
| Uniqueness | At most one `(tenant, code)`, including archived rows |
| Tenant isolation | No reading or mutating another tenant's rows |
| Optimistic concurrency | Two writers with the same `expectedVersion`: at most one wins |
| Atomicity | Category + outbox/idempotency `COMMIT`/`ROLLBACK` together |
| Retry safety | One request key produces at most one business effect |
| Read semantics | Active queries filter archived; historical reads follow policy |
| Reference safety | FKs do not orphan on archive; new links obey contract |
| Durability/visibility | Returns after transaction boundary; explicit read-your-writes |
| Performance | Appropriate indexes, bounded pages, bounded pools |
| Evolution | Compatible migrations and passing reconciliation |
| Recovery | Restores preserve identity, links, and schema version |

## 25. Anti-Patterns and Explicit Trade-Offs

| Anti-Pattern | Why It Is Dangerous | Better Decision |
|---|---|---|
| Using `displayName` as primary key | Renaming breaks references and history | Stable UUID, mutable name |
| Global code without tenant scope | Different tenants collide | `UNIQUE(tenant_id, code)` |
| Allowing arbitrary code changes | External links, imports, and audits point to wrong targets | Immutable code or formal alias/migration |
| Reusing archived codes without policy | Old code gets interpreted as new category | Enforce `UNIQUE` across archived rows or alias policy |
| `Repository.save(Entity)` as the sole contract | Ambiguous create/update, version, commit, and error semantics | Intent-specific methods and explicit results |
| `SELECT` then `INSERT` to avoid duplicates | Race between concurrent requests | DB `UNIQUE` constraint; handle conflict |
| Rename without `expectedVersion` | Lost updates | Version-based CAS |
| Archiving via physical `DELETE` | FKs and history are lost | Soft delete with explicit semantics |
| Relying on FK to keep category active | FK only checks row existence | Check status with proper transaction/locking |
| Catching all exceptions and returning empty | DB outage masquerades as not found | Separate absence from infrastructure errors |
| Returning `201` once entity has a UUID | UUID can be generated before `COMMIT` | Emit success at the transaction boundary |
| Retrying create with a new UUID on timeout | Duplicates intent if first commit succeeded | Durable idempotency key |
| Updating cache before DB commit | Cache can hold data that never committed | Invalidation/outbox/after-commit policy |
| `GET` via replica while always promising latest | Replicas lag | Primary reads or watermark/freshness contract |
| Using `OFFSET` and promising no missed rows | Pages shift under live changes | Keyset or snapshot job per requirement |
| Creating a connection pool per request | Exhausts DB connections | Lifecycle-managed shared pool |
| Reading tenant identity from request code | Enables cross-tenant access | Authenticated tenant context + SQL scoping |
| Running only DDL in migrations without reconciliation | Legacy rows invalid or writer drift | Expand/backfill/validate/cutover |
| Skipping `COMMIT`/rollback failure tests | Green tests while API emits bogus events | Fault injection, outbox, and readback checks |
| Skipping indexes and blaming Java for slow SQL | Ignoring plans and workload | `EXPLAIN` and capacity planning |
| Adding every index “to optimize” | Increases WAL/write cost and storage | Workload-driven indexes, measured before/after |

### 25.1. Decision: Can Codes Change or Not?

Keeping codes immutable simplifies references and uniqueness and reduces risk during renames; in return, the business must create aliases or new categories for valid code changes. For systems where external parties assign and frequently change codes, immutable codes may not meet requirements. In that case, expand the contract to manage active codes, historical codes, and effective time ranges.

### 25.2. Decision: Global or Composite Keys?

If you use a globally unique UUID as `PRIMARY KEY(id)` and keep `tenant_id` solely for authorization, every foreign key still needs a way to prevent cross-tenant references. A composite `PRIMARY KEY(tenant_id, id)` expresses tenant scope directly in the DB, at the cost of slightly more complex foreign keys and indexes. Neither choice fits every system; what is mandatory is that every query, reference, and API stays **consistent** with the chosen identity model.

### 25.3. Decision: Archival or Hard Delete?

Soft delete preserves identity and historical interpretability, while adding filtering, indexing, retention, and cleanup requirements. Hard delete reduces stored data, yet can break references or complicate audit, backup, and erasure obligations. Choose based on domain, data regulations, and operational goals—not whichever repository method feels easier.

## 26. Self-Check Exercises

### Exercise A — Duplicate Code Across Two Tenants

Tenants 101 and 202 both want to create code `SACH`. Tenant 101 already has another category with code `SACH`.

**Question:** Which operations are accepted? Which DB constraint makes this rule durable?

**Hint:** Tenant 202's creation succeeds; adding another `SACH` in tenant 101 is rejected. `UNIQUE(tenant_id, code)` protects this even under concurrent writers.

### Exercise B — Does Renaming Change Identity?

Category `C1` with code `SACH` changes `displayName` from “Sách” to “Sách & Tạp chí”.

**Question:** How should ID, code, version, and product links change?

**Hint:** Keep ID and code unchanged; increment `version` once on commit; links still point to `C1`. Only mutable fields may change.

### Exercise C — Concurrent Edits

A and B both read a category at `version=8`. A renames successfully. B submits a rename with `expectedVersion=8`.

**Question:** If B's update still succeeds, what bug occurred?

**Hint:** Risk of lost update. Use `UPDATE WHERE version=8` and increment `version`; B must see conflict/refresh once the row reaches `version=9`.

### Exercise D — Archival and Links

A historical product points to category `C1`. An actor archives `C1`.

**Question:** Does the FK become invalid? Should the product disappear from historical reports?

**Hint:** With soft delete, row `C1` still exists so the FK stays valid. Historical reports can read archived categories or transaction-time snapshots; filtering all joins to active categories erases historical context.

### Exercise E — Duplicate Create After Timeout

A client creates a category with request `R1`; the DB commits, but the response is lost. The client retries with `R2` and a new UUID.

**Question:** Is `UNIQUE` code enough to replace idempotency?

**Hint:** No. It may prevent duplicate rows with the same code, yet it does not define replay results or payload mismatches. Clients must retain a stable request key; store the key and business effect atomically.

### Exercise F — Querying by Name for Updates

A developer wants to identify categories by `displayName` when renaming.

**Question:** Why is that weaker than using the ID?

**Hint:** Names may not be unique, can change, and involve complex Unicode/locale rules. You need stable identity and tenant scoping.

### Exercise G — Listing While New Inserts Arrive

Page 1 returns `A01`, `A02`; the client keeps cursor `A02`. Immediately afterward, a new category with code `A015` is inserted.

**Question:** Must Page 2 return `A015`?

**Hint:** No, with keyset pagination using `code > A02`. Listing APIs over live data should document eventual listing semantics; snapshot exports are a separate contract.

### Exercise H — Distinguishing Not Found from DB Errors

`findActiveById` times out, yet the adapter catches all exceptions and returns `Optional.empty()`.

**Question:** Why can returning HTTP `404` be dangerous?

**Hint:** The record may exist; the DB simply failed to respond. Keep infrastructure errors distinct to avoid recreate retries, cache deletions, or misleading business responses.

### Exercise I — Foreign Keys and Soft Deletes

A link table has an FK to `catalog_categories`. One transaction archives a category while another creates a new link.

**Question:** Does the FK guarantee links only point to active categories?

**Hint:** No. Archived rows still exist; enforce a status policy with same-transaction checks/locking if that invariant is required.

### Exercise J — Java Mutation Before `COMMIT`

The service runs `INSERT RETURNING` and gets a `CategoryRecord` with `version=0`, then the outbox `INSERT` fails.

**Question:** Can the service report the category as saved?

**Hint:** No. Inside the same transaction, rollback must erase both the business row and the outbox; the object returned by `RETURNING` belonged to an uncommitted statement.

### Exercise K — Multiple Writers During Migration

App v2 already uses `expectedVersion`, yet a v1 worker still runs `UPDATE display_name` without incrementing `version`.

**Question:** Does v2's CAS still prevent lost updates?

**Hint:** Not completely. The v1 worker modifies data without changing `version`; retire or coordinate old writers before relying on the version invariant.

### Exercise L — Performance Measurement Point

A list API slows down when one tenant has 2 million categories while 100 other tenants have only a few dozen rows.

**Question:** What should be measured and designed?

**Hint:** Inspect `EXPLAIN` on representative workloads, tenant/code indexes and filters, bounded pages, pool sizing, and transaction duration; never rely on averages across all tenants.

## 27. Practice Completion Checklist

### Identity and Data Contract

- [ ] Chose a stable identity and explained tenant scope.
- [ ] Distinguished UUID, code, `displayName`, and display-only fields.
- [ ] `UNIQUE`, `CHECK`, and `FK` reflect essential invariants.
- [ ] Decided whether codes can be changed or reused after archival.
- [ ] Defined policy for archived categories and historical references.
- [ ] Defined versioning and optimistic concurrency for each mutation.
- [ ] Repository port clearly expresses Create/Get/List/Rename/Archive.
- [ ] Documented how 0-row `UPDATE` failures are interpreted.
- [ ] Defined whether no-op renames increment `version`.
- [ ] Defined read-after-write contract and authoritative source.

### Persistence Implementation

- [ ] Every read/write SQL includes `WHERE tenant_id` as required.
- [ ] Uses bound parameters; never concatenates input into SQL.
- [ ] Schema uses versioned migrations rather than relying solely on Java annotations.
- [ ] Does not treat ORM `save` as proof of `COMMIT`.
- [ ] DB-generated timestamps/values are mapped and tested accurately.
- [ ] `UPDATE`/`ARCHIVE` include `WHERE expectedVersion` and active status.
- [ ] Transaction owner, propagation, and rollback rules are defined.
- [ ] Outbox and business changes commit/roll back atomically when in the same DB.
- [ ] No slow external calls inside DB transactions.
- [ ] Connection pool bounds and retry budgets are enforced.

### Security, Errors, and Distributed Data

- [ ] Tenant comes from trusted security context, never client self-declaration.
- [ ] API read/write tests verify no cross-tenant leakage or modification.
- [ ] Application validation and DB constraints align with the contract.
- [ ] Infrastructure errors are never converted into not found.
- [ ] Handles lost ACKs/ambiguous commits per requirements.
- [ ] Uses idempotency keys when the API promises safe retries.
- [ ] Replicas/caches have clear freshness and invalidation policies.
- [ ] Never publishes “committed” cache/event state before the transaction boundary.
- [ ] Access controls exist for historical/archived reads and retention.
- [ ] RPO/RTO and failover semantics are documented, never assumed to be 0.

### Testing, Operations, and Evolution

- [ ] PostgreSQL integration tests run against real migration schemas.
- [ ] Tests cover create, duplicate, tenant scope, rename, archive, and readback.
- [ ] Tests verify 0-row updates do not alter existing data.
- [ ] Tests run two concurrent writers with the same `expectedVersion`.
- [ ] Tests verify rollback after initial writes and outbox failures.
- [ ] Tests verify idempotent replay after lost ACK where contracted.
- [ ] Tests verify pagination/filtering/sorting under changing data.
- [ ] Query plans and indexes are evaluated against workload.
- [ ] Metrics cover latency, pool, `SQLSTATE`, conflicts, and outbox.
- [ ] Mixed-version writer migrations and backfills are tested.
- [ ] Backup/restore drills preserve identity, FKs, and schema version.
- [ ] No destructive tests run against shared environments.

## 28. Conclusion

An **identifiable catalog** is not merely a set of named rows. It is a collection of long-lived, referenced entities with clear identity and uniqueness, tenant ownership, an explainable lifecycle, conditional write operations, classified errors, and resilience under unfavorable conditions.

The design practice is only complete when you can answer:

1. **What makes two references refer to the same category?** ID, tenant, and mutable fields are clearly separated.
2. **Which invariants does the database protect?** `PRIMARY KEY`, `UNIQUE`, `CHECK`, `FK`, and transactions/locking are applied deliberately.
3. **What does a successful request promise?** Statement execution, `COMMIT`, read freshness, and event delivery are never conflated.
4. **What happens when two writers or a retry arrive?** Versioning, uniqueness, idempotency, and error contracts protect the data.
5. **Who can verify it?** PostgreSQL integration tests, concurrency/fault-injection tests, metrics, and restore drills provide the evidence.

**Key takeaway:** designing a strong storage contract starts with the business meaning of identity and invariants, then choosing schemas, repositories, and SQL. Data is truly trustworthy only when that contract holds across transactions, concurrency, retries, read replicas, schema evolution, and failure recovery.
