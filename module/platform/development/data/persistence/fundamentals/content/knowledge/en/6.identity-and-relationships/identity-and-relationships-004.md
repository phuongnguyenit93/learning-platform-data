# Business-Meaningful Identifiers and Technical Identifiers

A customer management application stores the code `KH-001`. Users refer to the customer by this code, and reports display it as well. Later, the business changes its coding rule to `HCM-2026-001`, the customer transfers to another branch, or two companies import data sharing the code `KH-001`. If that code is the primary key referenced by dozens of tables, a minor business rule change can turn into an unwieldy data migration.

Durable designs generally distinguish **business-meaningful identifiers** from **technical identifiers used to link records**. Both have value; they answer different questions and should not be conflated unintentionally.

This lesson belongs to the **Identity and Relationships** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module. The module builds understanding of durable data persistence in Java applications—from data modeling, schemas, queries, and indexes to transactions, isolation, and concurrency; designing persistence boundaries, connection error handling, schema evolution, security, backups, and performance. Here, the focus is on determining **which objects represent the same entity**, selecting stable keys, placing unique constraints, and preserving relationship integrity when business rules change.

After studying this lesson, you can:

- Distinguish business identifiers, natural keys, candidate keys, primary keys, and surrogate/technical identifiers.
- Define each identifier's **uniqueness scope, normalization rules, mutability, and reusability**.
- Design primary keys, unique constraints, and foreign keys to preserve relationships in a multi-tenant model.
- Describe Java/JDBC and API boundaries when an entity carries both a business code and a technical ID.
- Plan migrations, merges/splits, cross-system ID synchronization, and concurrent duplicate-creation tests.

## 1. What Problems Do Identifiers Solve?

First distinguish three tasks:

1. **Recognizing an entity:** which order record represents the transaction a customer just created?
2. **Searching by meaningful information:** staff enter customer code `KH-001` to open a profile.
3. **Linking entities:** which customer does an order reference, even if name, email, or display code changes?

A single value can do all three, but doing so is a **design decision** that must be verified. Display names are usually not unique. Emails can change or be reused; emails are also personal data. A branch-issued code may be unique **within a branch**, rather than system-wide.

### Key Terminology

| Term | Meaning | Example |
| --- | --- | --- |
| **Business identifier** | Value allowing people or business systems to name/look up an entity under domain rules | Customer code, invoice code, catalog-scoped SKU |
| **Natural key** | One or more attributes already present in business data, sufficient to distinguish entities within a defined scope | `(tenant_id, customer_code)` |
| **Candidate key** | Minimal set of attributes that is unique and eligible to serve as a relation's key | `customer_id` or `(tenant_id, customer_code)`, if both are enforced unique |
| **Primary key** | Key chosen to identify each row in a relational table; must be unique and non-null | `customer_id UUID PRIMARY KEY` |
| **Surrogate/technical key** | ID issued for stable referencing, usually carrying no external business meaning | UUID, sequence number, service-issued ID |
| **External identifier** | Identifier issued by another system | `crm_contact_id`, `erp_customer_id` |
| **Idempotency key** | Identifier of *a request/operation intent* used for handling retries | `request_key` of a create-order call |

**These concepts are not mutually exclusive.** A `customer_code` can be both a business identifier and part of a natural key; `customer_id` can be a technical primary key. A country code or national ID number does not automatically make a good key: stability, uniqueness, sensitivity, and scope must be evaluated.

### Visual Example

```text
Customer:
  customer_id    = 67b5d45a-f5bd-45ef-b55f-6a8f8c4500c5  (technical ID)
  tenant_id      = 23a0882f-94c4-4b52-95bf-5482f5d6fc74  (organizational scope)
  customer_code  = "KH-001"                               (business code)
  display_name   = "Công ty Minh An"                       (descriptive info)

Order:
  order_id       = 7de967f2-3301-4527-b9ba-cd722c804884  (technical ID)
  customer_id    = 67b5d45a-f5bd-45ef-b55f-6a8f8c4500c5  (reference key)
```

When `customer_code` changes to `KH-2026-001`, the order still references the right customer via `customer_id`. The prerequisite is a system policy stating that `customer_id` **does not change on ordinary profile edits**.

## 2. Two Identifier Layers Answer Two Different Contracts

| Aspect | Business-Meaningful Identifier | Technical Identifier |
| --- | --- | --- |
| **Goal** | Communication, search, business rules, and reconciliation | Data linking and stable entity referencing |
| **Issuer / process** | Business domain rules, sometimes external agencies or partners | DB sequence/identity, UUID generator, or ID service |
| **Uniqueness scope** | May be per tenant, branch, entity type, year, or source system | Usually chosen unique within the DB/system; not automatically global |
| **Mutability** | Depends on rules; some codes immutable, others editable | Should be immutable over the defined entity lifecycle |
| **Reusability** | Might be reused per policy, creating historical risk | Typically not reused for other entities |
| **Meaning upon inspection** | Can reveal organization, product, or timing info | Usually should not be interpreted as business data |
| **Risks** | Rule changes, scope collisions, sensitivity, normalization, lost history | ID generation, migration, ordering/indexes, ID exposure, and authorization |
| **Where displayed** | UI, documents, communication with customers/partners as appropriate | Used within systems/APIs under access control; not necessarily shown |

"Natural key" does not mean "forbidden as a primary key." For a small reference table with **immutable, short, stable codes controlled by a single source**, using the code as the primary key can be simple and sensible. Conversely, a **surrogate key** must never replace a business uniqueness requirement: having a unique technical ID while still allowing two customers with the same `customer_code` in one tenant is a bug if the business forbids it.

**Core principle:** pick keys to guarantee relationship stability; independently enforce every business uniqueness invariant.

## 3. Before Choosing a Key: Write an Identification Contract

For each identifier, answer these questions:

| Question | Why It Matters | Example |
| --- | --- | --- |
| **Who issues it?** | Avoids two systems issuing the same code and colliding | Product code issued by catalog service |
| **Unique in what scope?** | `KH-001` may exist in two companies | `UNIQUE(tenant_id, customer_code)` |
| **Can it change?** | Triggers foreign key and history updates | Customer changes email or customer code |
| **Can it be reused?** | Old IDs on documents might point to a new person | Issued invoice numbers generally should not be reused |
| **Is it case-sensitive?** | Are `ab-01` and `AB-01` considered identical? | Normalize uppercase per contract |
| **How are whitespace/Unicode/locale handled?** | Two visually identical strings may compare differently | Restrict to ASCII or enforce consistent normalization |
| **Is it sensitive data?** | Putting it in URLs/logs can leak PII | Email, phone number, government ID |
| **Does it have a separate lifecycle?** | A code may be reserved before the entity exists | Reservation number vs. order ID |
| **Must old identifiers be kept?** | Historical documents and links still use prior codes | Alias/history with validity periods |
| **What happens under concurrent creation?** | Check-then-insert can race | Unique constraint and conflict handling |

Saying "email is the customer identifier" leaves many rules unspecified: can the address be updated, are shared accounts allowed, can it be reused after deletion, under what standard is case-insensitive comparison defined, and who may see the email? **Email is usually better suited as a policy-governed contact/login attribute**, rather than an immutable technical ID by default.

Similarly, `"0012"` is not always equivalent to the number `12`. If it is a customer code, codes with leading zeros typically must be stored as **strings**, never cast implicitly to numbers.

## 4. Natural Keys: How Stable and Useful Are They?

### 4.1. Advantages of Business Keys

- Direct lookup and easy reconciliation with documents, import files, and partner software.
- Can represent a critical uniqueness rule without an extra mapping layer.
- Sometimes suitable as a primary key for small, immutable, centrally governed catalogs.

### 4.2. Costs and Risks

- **Changing rules:** branch codes gain prefixes; company mergers cause code collisions.
- **Conditional scope:** unique per tenant, year, active status, or external source.
- **Key size:** long text keys repeated across foreign keys/indexes increase storage and comparison costs.
- **Normalization:** differences among `"kh-001"`, `"KH-001"`, `" KH-001 "`; DB collation may differ from Java.
- **Personal data:** email/phone/ID numbers can leak information and complicate edits/erasures.
- **History:** changing or reusing a business code can cause old documents to point to the wrong entity.
- **Cross-system interaction:** the same code may only be unambiguous when paired with the issuing system name.

**Composite keys are normal.** If customer codes are unique within each tenant, then `(tenant_id, customer_code)` is a natural candidate key; `customer_code` alone is insufficient. When passing composite keys across APIs or events, never omit the corresponding scope.

### 4.3. Meaningful Identifiers Do Not Have to Be "Human-Parseable"

An order code like `ORD-2026-000123` may help staff read and discuss orders, yet **do not infer the creation year or global ordering from that string** unless it is a guaranteed contract. Codes may be reissued after recovery, allocated before a transaction finishes, or migrated across systems.

If the business needs **creation time**, store a trustworthy timestamp field. If it needs **event ordering**, design an appropriate sequence/log. If it needs **display codes**, design a code issuance policy; do not overload multiple meanings into a single ID simply because the string can be parsed.

## 5. Technical Keys: How to Choose and What Are the Trade-offs?

### 5.1. Common ID Generation Approaches

| Approach | Advantages | Risks and Limits to Verify |
| --- | --- | --- |
| **DB integer sequence/identity** | Compact, easy to index, issued in DB | Not inherently gap-free; merging/migrating DBs can collide |
| **Random UUID (usually UUIDv4)** | Can be issued outside the DB; negligible collision probability if properly generated | Index locality can be worse than ascending IDs; larger than integers |
| **Time-ordered UUID (e.g., UUIDv7)** | Roughly ordered by generation time, potentially improving locality | Depends on library/version/clock; do not use in place of business timestamps or transaction commit order |
| **Snowflake-like distributed ID** | Allows multiple nodes to issue IDs with a defined bit layout | Requires managing worker IDs, clocks, rollover, and clock errors |
| **Technical composite key** | Makes scope explicit when data is partitioned by tenant | Foreign keys, queries, and indexes are more complex; column order must stay consistent |

A UUID **is not an absolute guarantee against collisions**. It still needs a primary key or unique constraint to catch duplicates. A UUID is also **not an authorization mechanism**: knowing or guessing an ID must never permit reading or modifying someone else's data.

### 5.2. Ordering and Secrecy Are Two Different Concerns

Using `BIGINT GENERATED ... AS IDENTITY` can make indexes easy to optimize, yet may expose incremental counts if placed directly in URLs. That is not a reason to rely solely on UUIDs to protect resources. Every request must be **authenticated and authorized by object/tenant**, regardless of whether the ID is sequential or a UUID.

Do not force a technical key to double as a display code when the business wants custom formatting rules. Changing DB technologies may require different lifecycles and migration paths for display codes versus technical IDs.

## 6. SQL Design: One Customer with Two Identifiers

Consider a multi-tenant platform:

- Each customer has a technical `customer_id`, immutable across the profile's lifecycle.
- Each tenant issues `customer_code` per its own contract; two tenants may use the same string.
- Customer codes can change upon approval; orders continue pointing to the same customer.
- Every order must belong to the **same tenant** as the referenced customer.

The example below uses **PostgreSQL**; unique constraints and foreign keys illustrate relational principles rather than assuming identical syntax across all storage technologies.

### 6.1. Customer Table

```sql
CREATE TABLE customer (
    customer_id   UUID PRIMARY KEY,
    tenant_id     UUID NOT NULL,
    customer_code VARCHAR(32) NOT NULL,
    display_name  TEXT NOT NULL,
    created_at    TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT ck_customer_code
        CHECK (customer_code ~ '^[A-Z0-9-]{3,32}$'),

    CONSTRAINT uq_customer_code_per_tenant
        UNIQUE (tenant_id, customer_code),

    -- Allows order foreign keys to verify both ID and tenant.
    CONSTRAINT uq_customer_tenant_and_id
        UNIQUE (tenant_id, customer_id)
);
```

Here:

1. `customer_id` is the **technical primary key**; the DB is the final enforcer of uniqueness, even when IDs are generated in Java.
2. `(tenant_id, customer_code)` is the **scoped business identifier**. Do not place a global `UNIQUE(customer_code)` if the business permits duplicate codes across tenants.
3. `CHECK` restricts syntax to uppercase ASCII; application normalization must match. The `~` regex operator is PostgreSQL-specific.
4. `UNIQUE(tenant_id, customer_id)` is redundant with the global primary key regarding uniqueness, yet creates a **composite key target** so foreign keys can verify tenant consistency. It also adds an index whose cost must be weighed at scale.

If you want the database to generate UUIDs automatically, use a mechanism supported by your PostgreSQL version/extensions, or generate them in Java. This lesson assumes Java provides the ID to avoid depending on DB-specific generation functions.

### 6.2. Order Table Referencing Scope Too

```sql
CREATE TABLE sales_order (
    order_id     UUID PRIMARY KEY,
    tenant_id    UUID NOT NULL,
    customer_id  UUID NOT NULL,
    placed_at    TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT fk_order_customer_same_tenant
        FOREIGN KEY (tenant_id, customer_id)
        REFERENCES customer (tenant_id, customer_id)
        ON UPDATE RESTRICT
        ON DELETE RESTRICT
);

CREATE INDEX ix_sales_order_customer
    ON sales_order (tenant_id, customer_id);
```

Using only `FOREIGN KEY (customer_id) REFERENCES customer(customer_id)` proves the order points to **a valid customer**, yet **does not prove** `sales_order.tenant_id` equals `customer.tenant_id`. The composite foreign key blocks an order of tenant A from referencing a customer of tenant B at the database level.

`ON DELETE RESTRICT` is an illustrative choice preventing deletion of customers that have orders. Real systems may use an inactive status, keep history, or apply appropriate retention policies; do not cascade-delete transactional documents just because a customer was "deleted" in the UI.

Relationship diagram:

```mermaid
erDiagram
    CUSTOMER ||--o{ SALES_ORDER : "same tenant, customer_id"
    CUSTOMER {
        UUID customer_id PK
        UUID tenant_id
        VARCHAR customer_code
        TEXT display_name
    }
    SALES_ORDER {
        UUID order_id PK
        UUID tenant_id
        UUID customer_id FK
        TIMESTAMPTZ placed_at
    }
```

For multi-tenant consistency, beyond foreign keys you still need **read/write authorization and tenant-scoped query boundaries**. Constraints do not replace authorization.

### 6.3. Changing Business Code Does Not Change Relationship Keys

```sql
UPDATE customer
SET customer_code = 'HCM-2026-001'
WHERE tenant_id = :tenant_id
  AND customer_id = :customer_id;
```

`:tenant_id` and `:customer_id` represent bind parameters of SQL libraries; plain JDBC uses `?`. After the update, `sales_order.customer_id` rows **do not change**. If the new code collides within the same tenant, the DB reports a violation of `uq_customer_code_per_tenant`.

If other systems still hold the old code, add an alias/history mechanism or code-change notifications as needed; a stable technical ID does not automatically update data copied to reports, caches, or external integrations.

## 7. Java: Expressing the Difference Between the Two ID Types Clearly

One way to reduce confusion is using **dedicated value types** instead of passing every identifier as a `String`.

```java
import java.util.Locale;
import java.util.Objects;
import java.util.UUID;

record CustomerId(UUID value) {
    CustomerId {
        Objects.requireNonNull(value, "customerId");
    }
}

record TenantId(UUID value) {
    TenantId {
        Objects.requireNonNull(value, "tenantId");
    }
}

record CustomerCode(String value) {
    CustomerCode {
        Objects.requireNonNull(value, "customerCode");
        value = value.trim().toUpperCase(Locale.ROOT);
        if (!value.matches("[A-Z0-9-]{3,32}")) {
            throw new IllegalArgumentException("Invalid customer code");
        }
    }
}

record Customer(
        CustomerId id,
        TenantId tenantId,
        CustomerCode code,
        String displayName
) { }
```

The example uses Java 17 to illustrate `record` types. The `trim + uppercase` rule fits only because the contract intentionally permits the ASCII characters listed above; for international names, emails, or Unicode codes, define separate normalization and collation specs. Never apply the exact same rule blindly to every identifier type.

### 7.1. Writing a Customer with JDBC

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.util.UUID;
import javax.sql.DataSource;

final class JdbcCustomerWriter {
    private final DataSource dataSource;

    JdbcCustomerWriter(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    CustomerId create(
            TenantId tenantId,
            CustomerCode code,
            String displayName
    ) throws SQLException {
        CustomerId id = new CustomerId(UUID.randomUUID());

        String sql = """
                INSERT INTO customer
                    (customer_id, tenant_id, customer_code, display_name)
                VALUES (?, ?, ?, ?)
                """;

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setObject(1, id.value());
            statement.setObject(2, tenantId.value());
            statement.setString(3, code.value());
            statement.setString(4, displayName);
            statement.executeUpdate();
        }

        return id;
    }
}
```

This snippet assumes `DataSource`, driver, and table are configured; with `autoCommit=true`, the insert runs in the connection's automatic transaction. When creating a customer alongside other operations requiring atomicity, manage transactions explicitly and return success confirmation only after commit per contract.

**Key takeaway:** `UUID.randomUUID()` issues a technical ID, not uniqueness enforcement for `CustomerCode`. Two concurrent requests can still submit the same `(tenant_id, customer_code)`. **A DB unique constraint is the final line of enforcement**, which cannot be replaced by a pre-insert `SELECT` check.

### 7.2. Distinguishing Duplicate Code Errors from Other Errors

When an insert fails, the application must classify it:

- Duplicate `customer_code` within the same tenant: can return business error `CUSTOMER_CODE_ALREADY_EXISTS`.
- Duplicate technical `customer_id` (extremely rare with properly generated random UUIDs): handle as a technical conflict; do not assume the customer already exists under that code.
- Foreign key errors, connection issues, timeouts, or lost commit acknowledgments: carry different semantics and must not be turned arbitrarily into `ALREADY_EXISTS`.

In PostgreSQL, SQLSTATE `23505` signals a unique constraint violation; differentiate by **constraint name** or reliable error details before mapping to a business error. A generic error code does not identify which key collided. If an error occurs **around commit**, transaction state may be unknown; reconcile using a stable request identifier before retrying.

### 7.3. Look Up by Code, Store References by ID

```sql
-- User enters a code within an authenticated tenant scope:
SELECT customer_id, customer_code, display_name
FROM customer
WHERE tenant_id = :tenant_id
  AND customer_code = :normalized_customer_code;

-- Orders still reference the customer via customer_id:
SELECT o.order_id, o.placed_at, c.customer_code
FROM sales_order AS o
JOIN customer AS c
  ON c.tenant_id = o.tenant_id
 AND c.customer_id = o.customer_id
WHERE o.tenant_id = :tenant_id
  AND o.order_id = :order_id;
```

The `tenant_id` predicate must come from the **authenticated access context**, never trusting an arbitrary client-supplied tenant parameter. In sensitive multi-tenant environments, row-level security or storage isolation may also be warranted depending on the security model.

## 8. Unique Constraints Must Withstand Concurrent Writes

An error-prone approach:

```text
Request A: SELECT customer WHERE code = 'KH-001' → not found
Request B: SELECT customer WHERE code = 'KH-001' → not found
Request A: INSERT customer_code = 'KH-001' → succeeds
Request B: INSERT customer_code = 'KH-001' → also tries to write
```

Without a unique constraint or an equivalent atomic operation, the system can create **two customers with the same business code**, even though the application "checked beforehand."

```mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant DB as Database
    A->>DB: INSERT (tenant T, code KH-001)
    B->>DB: INSERT (tenant T, code KH-001)
    DB-->>A: Succeeds / commits
    DB-->>B: Unique violation or isolation-appropriate outcome
    Note over DB: Unique constraint protects the invariant at the write source
```

The diagram illustrates the outcome the constraint must guarantee under the corresponding model; which transaction waits, when conflicts surface, and other errors depend on the DB and isolation level. If distributed systems are permitted to write into the same business-code namespace concurrently, there must be a **global write authority/consensus or reconciliation mechanism**; a single local DB's unique constraint is not enough to protect the entire system.

### Uniqueness Alone Does Not Solve Idempotency

Two create-customer requests might carry the **same code** yet represent **different intents**. If a client retries after a timeout, the API needs to distinguish "command already executed but response lost" from "another entity is already using this code."

`request_key` (idempotency key) identifies **the creation request** and is typically stored alongside the processed result; `customer_id` identifies **the customer entity**; `customer_code` is **the business code**. Do not merge them into one merely because all require uniqueness.

For example, for a create-customer command with a fixed payload, the system can store `(tenant_id, request_key)` and the returned result in the same transaction that creates the customer. When retrying the same request key, compare the payload or a payload fingerprint per contract, rather than silently returning the cached result for a request with different content.

## 9. When Business Codes Change, Merge, or Are Reused

### 9.1. Changing Codes

Changing a code is not always just an `UPDATE`. Consider:

- **History:** should already-issued documents keep the code from issuance time or always show the new code?
- **Integration:** do external systems using the old code need mapping/redirection?
- **Synchronization:** caches, search indexes, reports, and code-update events may lag.
- **Uniqueness:** can the old code be issued immediately to a new customer, or must it be reserved for a period?
- **Auditing:** who changed the code, why, what was before/after, and which records were affected?

For legal documents or point-in-time reports, you may need to **store a snapshot of the display code** directly on the document, alongside the immutable foreign key. The snapshot preserves what was presented; the foreign key still queries current customer state. Both values answer **two different temporal questions**.

### 9.2. Aliases and Code History

If partners still send old codes, a controlled alias table can be maintained:

```sql
CREATE TABLE customer_code_alias (
    tenant_id     UUID NOT NULL,
    alias_code    VARCHAR(32) NOT NULL,
    customer_id   UUID NOT NULL,
    valid_from    TIMESTAMPTZ NOT NULL,
    valid_until   TIMESTAMPTZ,

    CONSTRAINT ck_alias_window
        CHECK (valid_until IS NULL OR valid_until > valid_from),

    CONSTRAINT fk_alias_customer
        FOREIGN KEY (tenant_id, customer_id)
        REFERENCES customer (tenant_id, customer_id)
);
```

This **is not yet a complete design for time-based alias reuse**. If business rules state **never reuse an alias within the same tenant**, adding `UNIQUE(tenant_id, alias_code)` suffices for that uniqueness rule. If different **non-overlapping** validity windows are permitted, add appropriate constraints/logic, such as a PostgreSQL-specific exclusion constraint, and specify point-in-time lookup rules.

Do not let old-code lookups become ambiguous when an alias was once assigned to multiple customers. Define whether old codes are kept permanently, have validity windows, or are used only for historical reconciliation.

### 9.3. Merging and Splitting Entities

When two profiles are discovered to actually be one customer:

- You may need to select one `customer_id` as the surviving record and store a mapping from the old ID.
- Verify that foreign keys, payments, permissions, and documents do not corrupt historical records.
- Do not delete profiles that still have relationships or blindly rewrite `customer_id` merely to shrink row counts.
- Define a merge policy, audit trail, and how integrated systems update references.

When a business entity is **split** into two, do not assume editing the code is enough either. Relationships must be reassigned according to their true domain nature. This is a business domain decision; technical surrogate keys only help distinguish before and after, rather than deciding how relationships transfer.

## 10. Cross-System Identity: There Is No One Omnipotent ID

A customer has `crm_contact_id` in the CRM, `erp_customer_id` in the ERP, and `customer_id` in the internal service. Values may differ even while pointing to the same real-world entity; they can also **collide as strings** yet represent different entities.

A common solution is a **source-scoped mapping table**:

```sql
CREATE TABLE external_customer_identity (
    tenant_id      UUID NOT NULL,
    source_system  VARCHAR(64) NOT NULL,
    external_id    VARCHAR(128) NOT NULL,
    customer_id    UUID NOT NULL,

    CONSTRAINT pk_external_customer_identity
        PRIMARY KEY (tenant_id, source_system, external_id),

    CONSTRAINT fk_external_identity_customer
        FOREIGN KEY (tenant_id, customer_id)
        REFERENCES customer (tenant_id, customer_id)
);

CREATE INDEX ix_external_identity_customer
    ON external_customer_identity (tenant_id, customer_id);
```

The key `(tenant_id, source_system, external_id)` explicitly states **who issued the external ID and in what scope**. If one source has multiple namespaces (e.g., each subsidiary has its own ID sequence), include that namespace in the mapping key; `source_system` alone may not suffice.

**Equivalence between two records must not be inferred solely from matching name/email.** Identity linking requires reconciliation rules: reliable signals, manual verification for high-risk matches, merge/unmerge history, and how to handle external ID changes.

### Event and API Design

An event might publish:

```json
{
  "eventId": "27bed660-c895-4132-b6cb-bcfa7579a57b",
  "eventType": "CustomerCodeChanged",
  "tenantId": "23a0882f-94c4-4b52-95bf-5482f5d6fc74",
  "customerId": "67b5d45a-f5bd-45ef-b55f-6a8f8c4500c5",
  "oldCode": "KH-001",
  "newCode": "HCM-2026-001",
  "customerVersion": 8
}
```

- `customerId` identifies the stable entity within the producer's namespace.
- `tenantId` is the scope/boundary for permissions and uniqueness.
- `oldCode` and `newCode` support synchronizing business representations.
- `customerVersion` helps consumers detect stale/out-of-order events if versions are issued monotonically per customer.
- `eventId` identifies the message to prevent duplicate processing; **distinct** from `customerId`.
- Consumers must know the event producer, ID contract, and mapping policy if they do not share the same identifiers.

If services share technical IDs, that constitutes **an integration contract**. Never assume a UUID is enough to distinguish data originating from every organization globally, or arbitrarily derive UUIDs from names/business codes.

## 11. Soft Delete, Code Reuse, and Unique Constraints

A system with `deleted_at` may want to allow new customers to use a code previously held by a soft-deleted profile. Before adding a unique index, decide:

- **Rule A:** codes are never reused within a tenant. Keep `UNIQUE(tenant_id, customer_code)` covering soft-deleted profiles too.
- **Rule B:** only active profiles must have unique codes. A PostgreSQL-specific partial unique index on rows with `deleted_at IS NULL` can be used, but you must address **historical lookups and restoring old profiles**.
- **Rule C:** codes are reused across validity periods. Requires a temporal history model and non-overlap rules, typically more complex than simple uniqueness.

Example *if* choosing B and altering the schema to include `deleted_at`:

```sql
-- PostgreSQL-oriented example; do not stack on top of a full-history
-- UNIQUE constraint if code reuse is intended.
CREATE UNIQUE INDEX uq_active_customer_code
ON customer (tenant_id, customer_code)
WHERE deleted_at IS NULL;
```

This snippet **cannot run directly on the `customer` schema in section 6** because that schema lacks `deleted_at` and already has full-history uniqueness. It illustrates an option after a designed migration; old constraints must be changed under control, backed up/tested, and restore conflicts defined when undeleting deleted profiles.

**Warning:** if codes are reused, old documents storing only `customer_code` can become ambiguous. Keep technical foreign keys, snapshots/historical identities, or explicit point-in-time lookups.

## 12. Indexes, Performance, and Data Evolution

### Key Choice Affects Storage and Queries

In relational systems, primary keys and unique constraints are usually backed by indexes. A long business code used as the primary key gets repeated across many foreign keys and access structures; cost can exceed that of a compact ID. However, random UUIDv4 technical IDs also exhibit different insert distribution characteristics than sequential IDs; real effects depend on the engine, index type, dataset size, fillfactor, workload, and partitioning.

In our example:

- `PRIMARY KEY(customer_id)` supports lookups by ID.
- `UNIQUE(tenant_id, customer_code)` supports lookups by code within a tenant, with meaningful column order.
- `UNIQUE(tenant_id, customer_id)` supports the composite foreign key at the cost of an extra index.
- `INDEX sales_order(tenant_id, customer_id)` accelerates querying orders by customer within a tenant; PostgreSQL does not automatically index child-side foreign keys.

Do not create indexes wholesale based on column lists alone. Check `EXPLAIN`/query plans, selectivity, column order, index size, and write impact under realistic workloads.

### Migrating from a Business Key to a Technical Key

Suppose a legacy system uses `customer_code` as primary key and child tables reference it directly. A safe process typically includes:

1. **Data audit:** duplicate codes, nulls, normalization, tenant scope, foreign keys, logs/events, and dependent systems.
2. **Add the new ID:** add `customer_id`, backfill unique values per entity; verify no collisions or omissions.
3. **Add constraints:** create appropriate unique/PK constraints, verify old relationships, and design new foreign keys; for large systems, plan locking and indexing.
4. **Temporarily compatible application:** read/write both old and new IDs safely without letting them diverge across transactions; handle new data arriving during backfill.
5. **Migrate child tables and integrations:** backfill `customer_id` using scope-aware mappings, reconcile row counts/relationships/logs.
6. **Switch read/write paths:** monitor errors and performance; keep a rollback plan with enough data to revert during transition.
7. **Controlled cleanup:** drop old foreign keys/columns only when every consumer and reporting tool has migrated, keeping business uniqueness if required.

**Do not simply run `ALTER TABLE` and consider the migration done.** If legacy data had `KH-001` in two tenants yet child tables lacked tenant IDs, backfilling by code alone could link the wrong customer. Gather corroborating evidence to resolve mappings and flag ambiguous rows for handling.

## 13. Common Misconceptions

| Misconception | Why It Is Wrong | Better Mindset |
| --- | --- | --- |
| "With UUIDs, we don't need unique on customer code." | UUIDs protect technical IDs; two business codes can still collide | Enforce uniqueness in the exact business scope |
| "Name/email is meaningful so it's always a good PK." | Can change, duplicate, expose PII, or be reused | Evaluate stability, scope, and lifecycle |
| "`SELECT` before `INSERT` prevents duplicates." | Two transactions can both see it absent | Unique constraint or atomic operation |
| "FK on customer ID suffices for every multi-tenant app." | Does not prove the child row's tenant matches | Composite FK or equivalent enforcement |
| "UUIDs are hard to guess so no permission check needed." | Not an authorization mechanism | Check permissions on every resource |
| "Business code can always be derived from technical ID." | Codes have separate lifecycles/policies | Manage code issuance per contract |
| "Changing customer code should change customer ID too." | Breaks all references/integrations | Separate mutable business codes from immutable IDs |
| "Same external ID means same customer everywhere." | IDs have separate namespaces | Store issuer and scope; reconcile identity |
| "Sequences must be contiguous with no gaps." | Rollbacks, caches, and failovers create gaps | Do not use technical sequences as counts or gapless invoice numbers without a separate mechanism |

## 14. Identity Test Suite Criteria

To validate the model in section 6, include these test cases:

| Case | Action | Expected Outcome |
| --- | --- | --- |
| **Different codes, same tenant** | Create `KH-001`, `KH-002` | Two distinct `customer_id`s, no error |
| **Duplicate code, same tenant** | Two concurrent requests with `KH-001` | Only one succeeds; the other gets an appropriate conflict outcome |
| **Same code, different tenants** | Create `KH-001` for tenants A and B | Accepted if scope is designed that way |
| **Input normalization** | `kh-001`, ` KH-001 ` | Same canonical code; unique constraint protects it |
| **Code change** | `KH-001 → HCM-2026-001` | ID unchanged; orders still point to the same customer |
| **Duplicate new code** | Change to a code already taken in the tenant | Rejected atomically; old code preserved |
| **Cross-tenant reference** | Order in tenant A points to customer in tenant B | Composite foreign key blocks the write |
| **Non-existent foreign key** | Order points to missing ID | Rejected by DB |
| **Delete customer with orders** | Delete customer referenced by orders | Rejected by `RESTRICT` per example schema |
| **Create-customer retry** | Response lost at commit boundary, then retried | Idempotency/reconciliation prevents accidental duplicate entities |
| **External ID** | Same ID string from two sources | Not treated as the same entity automatically |
| **Restore/migration** | Restore and backfill IDs | All foreign keys, mappings, and relationship counts match baseline |

Unit tests for `CustomerCode` verify normalization; integration tests against a real database verify uniqueness, foreign keys, and atomicity under contention. Mock repositories **cannot prove** isolation behavior, constraints, or deadlocks on the target DB.

For permissions/tenants, add security tests: a user in tenant A cannot read tenant B's resources even if they know the exact UUID. Strong IDs never replace authorization tests.

## 15. Applied Exercises

**Exercise 1 — Identifying keys.** A system has DB-issued `employee_id`, HR-issued `employee_code`, work email, and phone number. Which attribute should serve as the attendance table's foreign key? Which attributes need policy-driven uniqueness?

*Hint:* A stable technical reference key is usually suitable; employee codes may require uniqueness per organizational unit/company rule. Email and phone numbers do not guarantee immutability or constancy.

**Exercise 2 — Scope.** Two companies both have customer code `KH-101`. If they share a multi-tenant database, why can `UNIQUE(customer_code)` be wrong? Are any other unique constraints needed?

*Hint:* `UNIQUE(tenant_id, customer_code)` is needed if codes are unique only within a tenant, along with a technical primary key to identify rows. Foreign keys must preserve tenant consistency.

**Exercise 3 — Race condition.** Two requests both call `SELECT`, see the code absent, and both call `INSERT`. Why is Java validation insufficient? Describe how to handle unique violations without turning a dropped-connection error into "code already exists."

*Hint:* Races are resolved by DB constraints/transactions; the application classifies errors by constraint name and commit state rather than catching every `SQLException` under one business error code.

**Exercise 4 — Code change.** Customer `customer_id=C1` changes code from `KH-001` to `KH-2026-001`. Orders issued last year must display the old code, while the customer screen needs the current code. What will you store?

*Hint:* Keep foreign key `C1`; store a code snapshot on the document and/or effective-dated code history depending on audit and legal requirements.

**Exercise 5 — External systems.** CRM A and ERP B both use external ID `12345`, yet they are two distinct profiles. Design the mapping table key so they are not mis-linked.

*Hint:* Combine source system, namespace/scope, and external ID; map to the same local customer ID only after a confirmed reconciliation workflow.

**Hands-on lab:** Create the `customer` and `sales_order` schema in a test PostgreSQL database; write Java JDBC or an equivalent repository to create customers, change codes, and create orders. Concurrently test two requests with the same code in one tenant, the same code across tenants, cross-tenant references, and code changes after orders exist. Record **before/after states, technical IDs, business codes, triggered DB constraints, and relationship query results**. Add tenant access checks at the API layer.

## Key Takeaways

**Business identifiers help people and organizations recognize and communicate about entities; technical identifiers provide stable storage and linking.** A technical primary key does not erase business uniqueness rules; a meaningful code does not automatically make a safe immutable reference key. In Java and the database, explicitly separate scope, normalization, ID issuance, mutability, history, multi-tenant linking, concurrency handling, idempotency, and external integrations. Good identity design enables schema evolution, protects relationships, and prevents mis-linking data even when business codes change.
