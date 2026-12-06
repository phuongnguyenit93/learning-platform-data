# Preserving Identity Across Application Layers

A user opens a customer profile with code `KH-001`. The Java application reads the record from PostgreSQL, maps it to a domain object, serializes it to JSON, caches it, and publishes an event to the reporting system. Later, company A and company B both have a customer coded `KH-001`. If any layer along the path keeps only that code and drops the owning company information, two different customers can be treated as the same person. No SQL error or exception necessarily appears: the program keeps running, yet **identity has been altered during data transit**.

This lesson belongs to the **Identity and Relationships** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module. The module builds knowledge of durable data persistence in Java applications: data modeling, schemas, queries, and indexes; transactions, isolation, and concurrency; persistence boundaries, connection error handling, schema evolution, security, backups, and performance. Within that scope, this lesson focuses on the question: **as the same entity moves across APIs, DTOs, domain objects, ORM/JDBC, databases, events, caches, and integrated systems, what proves it remains the exact same entity?**

After this lesson, you can:

- Distinguish **entity identity** from **attribute values**, **Java object identity**, **business codes**, **versions**, and **request/event identifiers**.
- Design an identity contract specifying **namespace, tenant, entity type, ID, mutability, and issuing source**.
- Preserve IDs across Java/DTO/JSON/JDBC/JPA mappings without regenerating them, dropping scope, or losing precision via type conversion.
- Maintain foreign key integrity and access permissions when moving data between layers or systems.
- Test *round-trip* paths, retries, code changes, imports, merges, and out-of-order events.

## 1. Same Entity vs. Same Values

Consider two customers:

| Attribute | Customer A | Customer B |
| --- | --- | --- |
| Tenant | `company-A` | `company-B` |
| Business code | `KH-001` | `KH-001` |
| Technical ID | `c8407dae-ef9c-4fa0-9025-938d7fe77a93` | `a34de7b6-beb7-4d20-84be-b67bced3e42f` |
| Display name | `Minh An` | `Minh An` |

Both records share the same code and name yet **do not share the same identity**. Conversely, if customer A changes display name to `Minh An Group` and code to `KH-2026-001` without changing the business entity, it **remains the same entity**.

To reason consistently, treat observable identity at an integration boundary as a tuple:

```text
Identity = (source/namespace, tenant-or-scope, entity-type, stable-entity-id)
```

This is a **conceptual model**, not a mandate that every table store all four columns. For example, a single database may assign `customer_id` as a globally unique primary key within that database; yet when passing that ID to another platform, you still need to know **who issued the ID and which entity type it represents**.

Distinguish several misconceptions early:

- **Same Java object in memory** (`a == b`) is not a general definition of same entity across two requests or two JVMs.
- **Two objects with identical field values** are not necessarily one entity. Two independent invoices can match field for field.
- **Same entity ID** within the right namespace normally denotes one entity, even when read snapshots differ in timestamp or version.
- **Same business code** is insufficient when codes are unique only within a tenant, branch, period, or source system.
- **Same `eventId`** denotes the same message or emission, not the same entity; one entity can emit thousands of events.

### Identity, State, and Version

Ask three separate questions:

1. **Who/what is this?** E.g., customer `C1` in tenant `T1`.
2. **What is the current state?** E.g., `displayName = "Minh An"`, `customerCode = "KH-001"`.
3. **Which version is this?** E.g., `version = 17`.

Changing a phone number, address, or name does not create a new entity. Incrementing `version` does not change identity either. Only when a profile splits into two actors or two profiles merge does a **business-decided identity transition** occur, requiring explicit history and mappings.

## 2. Which Boundaries Does Identity Cross?

In a typical Java application, identity traverses multiple layers:

```mermaid
flowchart TD
    U["HTTP / API client"] --> V["Request validation + authenticated tenant"]
    V --> A["Application service"]
    A --> D["Domain: CustomerRef(tenantId, customerId)"]
    D --> P["Persistence port / repository"]
    P --> J["JDBC / JPA adapter"]
    J --> DB[("Database: PK, FK, UNIQUE")]
    DB --> J
    J --> A
    A --> R["Response DTO / JSON"]
    A --> E["Outbox / domain event"]
    E --> C["Consumer: cache / search / read model"]
    C --> I[("Projection keyed by namespace + version")]
```

Every edge can lose semantics if mapped improperly. For example:

| Boundary | Common Mistake | Contract to Preserve |
| --- | --- | --- |
| HTTP → DTO | Client parses numeric ID losing digits, or picks a different tenant | ID type/format, authenticated tenant, validation |
| DTO → domain | Mixing up `customerId` and `orderId` because both are `String` | Identifier type, scope, create/lookup rules |
| Domain → repository | Looking up customer solely by `customer_code`, dropping `tenant_id` | Full lookup key and access permissions |
| JDBC/ORM → entity | Generating a fresh UUID when hydrating an existing row | Preserve the primary key stored in DB |
| Entity → response | Returning business code in a field named `id` instead of technical ID | Meaning and stability of each field |
| Transaction → event | State committed yet emitted event lacks stable ID | Entity ID, namespace, eventId, version |
| Event → consumer | Stale event recreates deleted profile or overwrites newer state | Version, tombstone, idempotency |
| Cache → client | Cache key is just `KH-001`; another tenant's data overwrites it | Cache key carries scope and entity ID |
| Import/ETL → database | Sources A and B share external ID `123` and get merged | Source namespace + external ID + mapping |
| Backup/restore → app | Restoring old IDs while downstream systems sit at a newer version | Recovery point, ID mappings, dependency reconciliation |

Preserving identity does not necessarily mean **keeping an identical byte array**. A UUID can pass from canonical string to `UUID` type and back to canonical string; what matters is that **the identifier value and namespace stay unchanged**. For a business code like `"000123"`, however, the bytes and leading zeros themselves can be essential parts of the value.

## 3. Write an Identity Contract Before Writing Mappers

For an ID to survive across layers, specify at minimum:

| Element | Question | Example Contract |
| --- | --- | --- |
| **Name and type** | Which entity does this ID identify? | `customerId`, avoid ambiguous `id` in multi-entity DTOs |
| **Issuing source** | Which service/DB is allowed to allocate it? | Customer service issues `CustomerId` |
| **Namespace** | Does the same string across two systems mean the same entity? | `(sourceSystem, externalId)` |
| **Uniqueness scope** | Unique DB-wide or only within a tenant? | `(tenantId, customerId)` at multi-tenant boundaries |
| **Immutability** | Does it change when display name or code changes? | Immutable across customer lifecycle |
| **Reuse policy** | Can a deleted ID be reissued? | Technical entity IDs are never reused |
| **Representation** | UUID string, 64-bit integer, custom string? | Canonical UUID string in JSON |
| **Relation to business code** | Can code `KH-001` change? | Mutable; technical ID stays fixed |
| **Access permissions** | Who may use this ID to read/modify? | Always check tenant and resource permissions |
| **History/migration** | How are merges or issuer changes handled? | Audited aliases/mappings with reference checks |

Never infer meaning from a variable named `id`. When a domain object represents an order, `orderId` and `customerId` must be distinct types even if both use UUIDs.

### Business Keys Are Not Necessarily Entity IDs

For example, `KH-001` is a business key users search by. If the contract allows changing codes, it **should not be the sole anchor for long-term relationships**. When issued invoices must preserve the code from issuance time, store a **code snapshot at issuance** separately from the foreign key pointing to the live customer.

### Namespaces Matter in Integrations

A CRM having external ID `12345` and an ERP also having external ID `12345` does not mean both refer to the same customer. Distinguish:

```text
(CRM, tenant-A, customer, "12345")
(ERP, tenant-A, customer, "12345")
```

If a provider has sub-namespaces (such as multiple accounts or subsidiaries), the mapping key must include **source account/namespace**. Identical digits only carry meaning inside the scope guaranteed by the issuer.

## 4. ID Representation: Do Not Let Serialization Alter Values

### 4.1. Large Integer IDs Across JavaScript/JSON

Java `long` is signed 64-bit, whereas JavaScript `Number` normally uses IEEE 754 binary64, representing **all integers** accurately only up to `Number.MAX_SAFE_INTEGER = 9_007_199_254_740_991`.

Example:

```javascript
const original = 9007199254740993n;
const converted = Number(original);

console.log(converted);                       // 9007199254740992
console.log(Number.isSafeInteger(converted)); // false
```

If a server sends a large `long` ID as a JSON number, a JavaScript client can silently round it into a different ID before sending it back to the API. Two users can get confused or updates can report "not found."

**Solution:** identifiers that do not require arithmetic should normally be transported as **strings**. If an API genuinely needs large integers, declare large-integer types, parsing rules, and client limits explicitly; never assume every JSON consumer handles numbers like Java.

### 4.2. Codes with Leading Zeros and Unicode

`"000123"` and `"123"` can be **two distinct business codes**. Never cast codes to `int` and serialize them back. Likewise, case-sensitivity and Unicode normalization rules belong to the domain contract, not accidental database collations or default-locale `String.toLowerCase()`.

For UUIDs, standardize formatting on JSON output using proper **parsers** and typed values rather than ad-hoc string slicing.

### 4.3. `null`, Unassigned IDs, and Placeholders

An unsaved entity may **lack a database-generated ID**. Never use `"0"`, `"unknown"`, or the all-zeros UUID as placeholder IDs if they could collide with real conventions. Model states explicitly:

- An entity being created may not yet have a DB-assigned ID.
- An existing, referenced entity must have a valid ID.
- `NOT_FOUND` differs from malformed IDs and from unauthorized access.

When using application-assigned UUIDs from the start, IDs can be created prior to persistence, yet **generating an ID does not mean the record is committed**.

## 5. Java: Using Typed Identifiers to Prevent Mix-Ups

A simple pattern in Java 17 uses distinct records for each ID type and a scoped reference type. These records illustrate **identity contracts**, not ORM entities.

```java
import java.util.Objects;
import java.util.UUID;

record TenantId(UUID value) {
    TenantId {
        Objects.requireNonNull(value, "tenantId");
    }

    static TenantId parse(String text) {
        return new TenantId(UUID.fromString(text));
    }
}

record CustomerId(UUID value) {
    CustomerId {
        Objects.requireNonNull(value, "customerId");
    }

    static CustomerId parse(String text) {
        return new CustomerId(UUID.fromString(text));
    }
}

record OrderId(UUID value) {
    OrderId {
        Objects.requireNonNull(value, "orderId");
    }
}

// Identity used across multi-tenant lookup boundaries.
record CustomerRef(TenantId tenantId, CustomerId customerId) {
    CustomerRef {
        Objects.requireNonNull(tenantId, "tenantId");
        Objects.requireNonNull(customerId, "customerId");
    }
}

record CustomerView(
        CustomerRef ref,
        String customerCode,
        String displayName,
        long version
) { }
```

With distinct types, the compiler prevents passing an `OrderId` directly where a `CustomerId` is expected. `CustomerRef` carries the tenant as well so scope is never dropped between services and repositories.

A record implements `equals` across **all component values**. Thus two `CustomerView` instances with the same ID yet different names/versions **are not equal under default `equals`**. That is normal: **data-snapshot equality** differs from **entity identity**.

To test whether two snapshots refer to the same customer:

```java
static boolean sameCustomer(CustomerView left, CustomerView right) {
    return left.ref().equals(right.ref());
}
```

Never compare `displayName` or `customerCode` to infer identity.

### Never Generate a New ID When Hydrating Database Rows into Domain Objects

This is a dangerous mapper bug:

```java
// Wrong: reading a row generates a brand-new "entity identity" every time.
CustomerId wrongId = new CustomerId(UUID.randomUUID());
```

New IDs must be allocated only in **new-entity creation flows**. When hydrating a row from the DB, read **the ID stored in that row**; when serializing/deserializing, parse back the exact same ID.

## 6. Separating DTOs from Domain Without Losing Identity

Suppose `GET /customers/{customerId}` returns:

```json
{
  "customerId": "c8407dae-ef9c-4fa0-9025-938d7fe77a93",
  "customerCode": "KH-001",
  "displayName": "Minh An",
  "version": 12
}
```

Clients receive only required fields. `tenantId` can come from the server-authenticated tenant context; the client does not need to specify tenant in the body.

Java DTO and mapper:

```java
record CustomerResponse(
        String customerId,
        String customerCode,
        String displayName,
        long version
) { }

final class CustomerMapper {
    static CustomerResponse toResponse(CustomerView customer) {
        return new CustomerResponse(
                customer.ref().customerId().value().toString(),
                customer.customerCode(),
                customer.displayName(),
                customer.version()
        );
    }

    static CustomerRef toRef(TenantId authenticatedTenant, String rawId) {
        // UUID.fromString throws IllegalArgumentException on malformed syntax.
        // The HTTP layer maps that to an appropriate input error.
        return new CustomerRef(
                authenticatedTenant,
                CustomerId.parse(rawId)
        );
    }
}
```

**What mappers must preserve:**

- `customerId` carries the exact domain UUID, never regenerated or replaced with `customerCode`.
- Tenant ties to the **authenticated context**. If the URL includes a tenant, verify the principal has permission for that tenant; never trust a tenant parameter merely because its syntax is valid.
- `version` is **state version**, not entity ID.
- Mappers must be **round-trip tested** on all preserved identifiers; fields intentionally omitted from responses must have explicit justification.
- Never confuse IDs with UI obfuscation/aliasing: an external public alias may be used outside, yet mapping alias → internal ID requires dedicated resolution and authorization checks.

### Never Derive Identity from DTO Contents

Two `POST /customers` requests sharing `displayName` and `customerCode` are not automatically the same request. They could be double-clicks or a business conflict between two users. An **idempotency key** identifies the deduplicated request; a **business code** expresses uniqueness rules; an **entity ID** identifies the created customer. Design each responsibility separately.

## 7. Preserving Identity in the Database and Foreign Keys

The following PostgreSQL example uses a composite primary key `(tenant_id, customer_id)` to express scope directly. UUIDs are issued by the application or an authoritative component.

```sql
CREATE TABLE tenant (
    tenant_id UUID PRIMARY KEY,
    name TEXT NOT NULL
);

CREATE TABLE customer (
    tenant_id UUID NOT NULL REFERENCES tenant (tenant_id),
    customer_id UUID NOT NULL,
    customer_code VARCHAR(32) NOT NULL,
    display_name TEXT NOT NULL,
    version BIGINT NOT NULL DEFAULT 1 CHECK (version >= 1),

    CONSTRAINT pk_customer PRIMARY KEY (tenant_id, customer_id),
    CONSTRAINT uq_customer_code UNIQUE (tenant_id, customer_code)
);

CREATE TABLE sales_order (
    tenant_id UUID NOT NULL,
    order_id UUID NOT NULL,
    customer_id UUID NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT pk_sales_order PRIMARY KEY (tenant_id, order_id),
    CONSTRAINT fk_sales_order_customer
        FOREIGN KEY (tenant_id, customer_id)
        REFERENCES customer (tenant_id, customer_id)
        ON DELETE RESTRICT
);

CREATE INDEX ix_sales_order_customer
    ON sales_order (tenant_id, customer_id);
```

Here, the composite foreign key blocks an order of tenant A from pointing to a customer of tenant B, even if a client deliberately sends a customer UUID from tenant B. **Foreign keys protect relational consistency**; they do not replace access control checks at the application/API layer.

Relationship diagram:

```mermaid
erDiagram
    TENANT ||--o{ CUSTOMER : "tenant_id"
    CUSTOMER ||--o{ SALES_ORDER : "tenant_id + customer_id"
    TENANT {
        UUID tenant_id PK
        TEXT name
    }
    CUSTOMER {
        UUID tenant_id PK
        UUID customer_id PK
        VARCHAR customer_code
        TEXT display_name
        BIGINT version
    }
    SALES_ORDER {
        UUID tenant_id PK
        UUID order_id PK
        UUID customer_id FK
    }
```

**Scope choices must stay consistent.** If a system uses database-wide unique `customer_id` instead of a composite key, it still must enforce tenant alignment via constraints or equivalent design; an FK on customer UUID alone does not verify the order's tenant.

### JDBC: Reading the Right Keys, Mapping the Right Types

Repository example reading one customer by full reference:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Optional;
import java.util.UUID;
import javax.sql.DataSource;

final class JdbcCustomerReader {
    private final DataSource dataSource;

    JdbcCustomerReader(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    Optional<CustomerView> findByRef(CustomerRef ref) throws SQLException {
        String sql = """
                SELECT tenant_id, customer_id, customer_code,
                       display_name, version
                FROM customer
                WHERE tenant_id = ? AND customer_id = ?
                """;

        try (Connection connection = dataSource.getConnection();
             PreparedStatement ps = connection.prepareStatement(sql)) {
            ps.setObject(1, ref.tenantId().value());
            ps.setObject(2, ref.customerId().value());

            try (ResultSet rows = ps.executeQuery()) {
                if (!rows.next()) {
                    return Optional.empty();
                }

                // Read back IDs from the actual row, never generate new ones.
                TenantId dbTenant = new TenantId(
                        UUID.fromString(rows.getString("tenant_id")));
                CustomerId dbCustomer = new CustomerId(
                        UUID.fromString(rows.getString("customer_id")));

                CustomerRef actualRef = new CustomerRef(dbTenant, dbCustomer);
                if (!actualRef.equals(ref)) {
                    throw new SQLException("Identity mismatch in result");
                }

                return Optional.of(new CustomerView(
                        actualRef,
                        rows.getString("customer_code"),
                        rows.getString("display_name"),
                        rows.getLong("version")
                ));
            }
        }
    }
}
```

This snippet uses Java 17 and the schema above. Real drivers may support `getObject(..., UUID.class)`; `getString()` here makes parsing explicit. Production code needs standardized `SQLException` mapping, connection timeouts, and authorization checks. For read-only requests, `findByRef` does not prove the caller may view the object; that belongs to the application/security boundary.

### Updates Must Anchor on Identity, Not Just Business Code

```sql
UPDATE customer
SET display_name = :new_name,
    version = version + 1
WHERE tenant_id = :tenant_id
  AND customer_id = :customer_id
  AND version = :expected_version;
```

This is the **optimistic concurrency** pattern: if 0 rows update, either the record does not exist or the version changed; the application must determine the exact outcome rather than guessing a single cause. The `:...` placeholders indicate named bind parameters; plain JDBC uses `?`.

Crucially, `customerId` identifies **which entity**, whereas `expectedVersion` identifies **which snapshot** of that entity is being updated. Swapping ID for version or version for ID corrupts semantics.

## 8. JPA/Hibernate: Entity Identity vs. Object Identity

JPA tracks entities inside a **persistence context**. Within one context for a given entity identity, the provider normally maintains a single managed instance; across two separate transactions/contexts, the same DB row can be represented by **two distinct Java objects**.

```text
Request 1 / EntityManager A:
    CustomerEntity@A -> (tenant=T1, customer=C1)

Request 2 / EntityManager B:
    CustomerEntity@B -> (tenant=T1, customer=C1)

A != B by object reference, yet both share the same DB identity.
```

Common pitfalls:

- Using `==` to compare two JPA entities loaded in different contexts.
- Implementing `equals()/hashCode()` using mutable name/email/business code; once an entity sits in a `HashSet` and the hashed field mutates, lookup breaks.
- Using an unassigned DB-generated ID in `equals()/hashCode()` without handling the transient → persisted transition; some strategies change hash codes after persist.
- Forgetting that Hibernate proxies, lazy loading, and inheritance affect `getClass()`/`instanceof` comparisons and field access.
- Calling `merge(detached)` assuming the passed instance becomes managed; JPA returns a managed copy, so callers must use the return value per provider contract.
- Constructing a fresh JPA entity from an existing record's DTO and calling `persist`, causing a duplicate insert instead of updating the right ID.

No single `equals()/hashCode()` pattern fits every entity and ID generation strategy. Pick one compatible with **stable IDs**, entity lifecycles, proxies/providers, collections, and aggregate boundaries; test on your real JPA provider. For value objects/DTOs, value equality makes sense; for domain entities, define explicitly when identity comparison applies.

**Especially with multi-tenant composite keys:** JPA mappings must preserve both `tenantId` and `customerId`. If a DAO/repository uses only half the key, bugs can manifest as wrong-customer lookups or isolation breaches.

## 9. Asynchronous Events: Separating Four Types of Identifiers

A customer changing codes represents **one state transition** yet can yield multiple messages and processing attempts. Event example:

```json
{
  "eventId": "9d91ed81-d82b-4c89-a7ca-0e932e11c4e8",
  "eventType": "CustomerCodeChanged",
  "source": "customer-service",
  "tenantId": "23a0882f-94c4-4b52-95bf-5482f5d6fc74",
  "customerId": "c8407dae-ef9c-4fa0-9025-938d7fe77a93",
  "customerVersion": 13,
  "oldCode": "KH-001",
  "newCode": "KH-2026-001",
  "correlationId": "37a81711-6e1f-4eaa-8ac2-ea71269068d9"
}
```

These fields are not interchangeable:

| Field | What Does It Identify? | Rule to Preserve |
| --- | --- | --- |
| `customerId` | Customer entity within the source's namespace | Unchanged when code changes |
| `tenantId` | Entity scope and permission boundary | Never drop when sending to multi-tenant consumers |
| `eventId` | A single published message/event | Used to dedupe redeliveries of the same event |
| `customerVersion` | Customer state version | Prevents stale events from overwriting newer state |
| `correlationId` | Related execution/trace chain | Never use as an entity ID |
| `idempotencyKey` (if present in request) | Client operation intent on retries | Usually distinct from `eventId` and `customerId` |

Events can be **replayed** if a publisher crashes after broker ack yet before recording progress. Consumers therefore need idempotent policies. A newer event can describe the same customer with a different `eventId` and a higher `customerVersion`.

### Deduplication and Versioning Must Match the Right Scope

If a read model holds one row per customer, the projection key cannot be `customerCode` alone since codes change and collide across tenants. Commonly used:

```text
Projection identity:
  (source, tenantId, customerId)

State:
  customerCode, displayName, sourceVersion, deleted
```

When receiving an event carrying **replaceable full state**, update the projection only if the version is newer; when receiving the exact same event again, skip or return the same result.

**Limitation:** if an event represents a *delta* operation ("add 10 loyalty points"), you cannot skip `version=12` simply because `version=13` arrived first if all changes must be preserved. Enforce ordering, detect gaps, or rebuild from the source. Version compares state recency, distinct from ID identifying the entity.

### Deletion and Tombstones

Suppose a customer is deleted at `version=20`, and a consumer later receives a replayed code-change event at `version=18`. If all traces of identity/version were erased, the consumer could **resurrect the deleted customer**. A tombstone bound to `(source, tenantId, customerId, version=20)` rejects stale events. Tombstone retention must accommodate replay windows, retries, and offline devices.

## 10. Caches, Search, and Read Models: Same ID, Different Point in Time

In a cache, a key like `customer:KH-001` without tenant collides between companies A and B. If customer code changes, old cache keys can also point wrongly or serve stale data.

A cache key might look like:

```text
customer:{tenantUuid}:{customerUuid}
```

Exact naming depends on cache implementation and namespaces. Cached values should carry `version` or an appropriate timestamp/watermark so the application can assess freshness. In multi-system setups, include `source` if IDs have independent issuers.

For search indexes and read models:

- **Identity** identifies which document is being updated.
- **Version** determines which update is allowed to overwrite.
- **Business code** is a searchable/displayable field, not the default document key.
- **Tombstones/soft delete** block stale events from resurrecting records.
- **Tenant authorization** must still be enforced when reading from indexes, not only when writing at the source.

A cached record with the right ID yet an old `displayName` is **stale state**, not necessarily **identity confusion**. Distinguish these two failure modes when diagnosing bugs.

## 11. Import, Export, and Integration: Preserving ID Issuers

CSV or JSON exported from CRMs might look like:

```csv
source_account,external_customer_id,name
crm-east,000123,Minh An
crm-west,000123,Minh An
```

If an importer drops `source_account` or parses `external_customer_id` as a number instead of a string, it can:

- Merge two distinct customers into one.
- Strip leading zeros and lose the original external ID.
- Generate fresh technical UUIDs on every import, causing duplicates or broken links.
- Attach an order line to the wrong customer when matching on duplicate name/email.

A mapping table between external IDs and internal IDs might look like:

```sql
CREATE TABLE external_customer_map (
    tenant_id UUID NOT NULL,
    source_account VARCHAR(80) NOT NULL,
    external_customer_id VARCHAR(128) NOT NULL,
    local_customer_id UUID NOT NULL,

    CONSTRAINT pk_external_customer_map
        PRIMARY KEY (tenant_id, source_account, external_customer_id),

    CONSTRAINT fk_external_map_customer
        FOREIGN KEY (tenant_id, local_customer_id)
        REFERENCES customer (tenant_id, customer_id)
);

CREATE INDEX ix_external_map_local
    ON external_customer_map (tenant_id, local_customer_id);
```

An external ID can be **reused or reallocated** per source policy. Mappings may then need validity windows, source versions, or collision workflows. Never infer identity links solely from `name` or `email` without domain evidence.

### Re-Imports / Restores Must Not Reissue New IDs for Existing Records

A safe import flow typically follows:

1. Read source identifiers **as scoped strings**, never casting to numbers unless specified by the source.
2. Look up existing mapping by `(tenant, sourceAccount, externalId)`.
3. If mapped, update **that exact local customer ID** per version/rules.
4. If unmapped, run the new-entity creation flow **with match and conflict checks**, allocate a local ID once, and write mapping plus entity within an appropriate transaction boundary.
5. If multiple match candidates or merge histories exist, flag for reconciliation rather than guessing silently.
6. Track before/after counts: created, updated, skipped, conflicted, and affected relationships.

For concurrent imports, "SELECT then INSERT" cannot stop duplicate mappings. Rely on unique/PK constraints at the store, conditional upserts/transactions, and contracted error handling. On retry after connection drop at commit, state may be unknown; reconcile using stable business/idempotency keys.

## 12. Code Changes, Merges/Splits, and Key Migration

Identity is not lost only during serialization. It can also be corrupted during schema evolution.

### Changing Business Codes

Customer `C1` changes `KH-001` to `KH-2026-001`. Technical ID and order foreign keys **need not change**. Yet historical documents may need to display the code as of issuance time; keep a historical snapshot alongside the reference ID.

If old codes can be reused, relying solely on `customerCode` when importing historical invoices will mis-link records. Use technical IDs or effective-dated aliases, complete with scope and source.

### Merging Two Profiles

Suppose `C1` and `C2` are confirmed to be the same customer. Do not simply overwrite every `C2` with `C1` and delete the profile: invoices, permissions, payments, audits, and published events may require history retention.

A sound plan can include:

- Pick the **canonical ID** per policy and record mapping `C2 → C1` with reason/verification source.
- Migrate **eligible** relationships via verified transactions or workflows.
- Preserve required documents/audits and define handling for references to the old ID.
- Publish a merge event carrying namespace, old IDs, canonical ID, version, and idempotency.
- Prevent consumers from confusing identity merges with ordinary data deletions.

### Splitting an Entity

When profile `C1` must split into `C1` and `C3`, establish rules for allocating orders, contracts, and history. **Allocation cannot be deduced from UUIDs alone.** Decisions must come from the business domain and be logged during migration.

### Migrating from Natural Keys to Surrogate Keys

If a legacy system used `(tenant_id, customer_code)` as its reference key and wants to move to `(tenant_id, customer_id)`, a migration typically requires:

1. Inventory data and all references using the business code.
2. Add `customer_id`, backfill uniquely per entity, and store fully scoped mappings.
3. Add new unique, FK, and index constraints; verify all legacy relationships.
4. Deploy a compatibility phase ensuring new records keep **both representations consistent**.
5. Migrate child tables, APIs, events, cache keys, and integrations along a tested schedule.
6. Reconcile row counts, orphan keys, duplicate mappings, and read/write behavior; drop old keys only after all consumers switch.

Never generate a fresh `customer_id` each time a backfill script reruns. Use deterministic/stable mappings and idempotent operations so migrations resume safely after failures.

## 13. Security: Knowing an ID Does Not Grant Ownership

An API route like `GET /customers/{customerId}` is vulnerable to *IDOR/BOLA* (broken object level authorization) if the controller checks that a user is logged in without checking **whether the user has permission for that specific customer**.

Principles:

- Authenticate the principal and establish authorized tenants/organizations.
- Query using scoped IDs or equivalent predicates; never let requests pick another tenant unauthorized.
- Check permissions **on the target object and action**, not merely UUID format validity.
- Never treat "hard-to-guess random UUIDs" as a security mechanism.
- Never allow caches/search/read models to bypass tenant filters and return cross-tenant data.
- Avoid placing personal identifiers like emails or national IDs in URLs and logs needlessly; prefer technical IDs when appropriate.

Preserving identity also aids auditability: log source, tenant, entity ID, action, version, and correlation ID on key events while minimizing personal data and secrets. Never use `correlationId` in place of entity ID in permission policies.

## 14. Designing Round-Trip and Invariant Tests

A small test can verify that Java mappers preserve references:

```java
import java.util.UUID;

class IdentityRoundTripExample {
    static void verify() {
        TenantId tenant = new TenantId(
                UUID.fromString("23a0882f-94c4-4b52-95bf-5482f5d6fc74"));
        CustomerId id = new CustomerId(
                UUID.fromString("c8407dae-ef9c-4fa0-9025-938d7fe77a93"));

        CustomerRef before = new CustomerRef(tenant, id);
        CustomerView customer = new CustomerView(
                before, "KH-001", "Minh An", 12);

        CustomerResponse dto = CustomerMapper.toResponse(customer);
        CustomerRef after = CustomerMapper.toRef(tenant, dto.customerId());

        if (!before.equals(after)) {
            throw new AssertionError("Identity changed across mapper");
        }
    }
}
```

This tests only the mapper without a DB; it does not prove uniqueness, foreign keys, transactions, security, or JSON serializer behavior. Production systems need **integration/contract tests** across each data boundary.

| Scenario | Test | Passing Condition |
| --- | --- | --- |
| **DTO round-trip** | `CustomerRef → DTO → parse` | Tenant and customer ID unchanged |
| **Business code change** | Rename `KH-001` to `KH-2026-001` | Technical ID and order links unchanged |
| **Two tenants, same code** | Same `KH-001` in two tenants | Not merged, no cache/search leakage |
| **Large numeric ID** | `9007199254740993` through JavaScript/JSON | Not rounded if contract requires exact preservation |
| **Code with leading zeros** | Import `"000123"` via CSV | Does not turn into `"123"` |
| **Different state, same ID** | Two snapshots of customer, same ID, different versions | Identity comparison passes; snapshot equality understood separately |
| **Multi-tenant FK** | Create order in tenant A pointing to tenant B customer | Rejected by DB / security context |
| **Two requests, same code** | Concurrent customer creation in one tenant | Unique constraint preserves invariant |
| **Create-customer retry** | Response lost at commit then retried | No duplicate entity created from uncertain result |
| **Duplicate/out-of-order events** | Deliver `v12`, `v11`, `v12` | For full-state events, projection never regresses |
| **Delete then replay** | Delete `v20`, replay `v18` event | Tombstone/version prevents customer resurrection |
| **External mapping** | Two sources send `externalId="123"` | Never merged across distinct sources/scopes |
| **Idempotent migration** | Run backfill twice | No fresh IDs generated for old entities; links stay valid |
| **Authorization** | Tenant A knows tenant B customer UUID | API neither returns nor mutates tenant B data |
| **Backup/restore** | Restore DB then reconcile external maps/events | No lost links or mispointed identities |

**Layer tests properly:**

- Unit tests for ID wrappers, mappers, normalization, and identity/equality distinction.
- Contract tests for DTO/JSON/schemas between services.
- Integration tests against a real database for PKs, unique constraints, FKs, and concurrent transactions.
- Consumer tests for event deduplication, versioning, and tombstones.
- End-to-end/failure tests for retries, migrations, recovery, and authorization.

Mock repositories confirm the application passes the right `CustomerRef` to a method, yet **cannot prove** the database enforces unique/FK constraints or that JPA mappings work. For ORMs, test against the real provider and schema.

## 15. Review Checklist for Any Persistence Flow

When an entity travels from API to database and back, answer:

1. **What is the identity?** Are immutable ID, entity type, namespace, and tenant declared?
2. **Where are IDs issued?** Does any layer accidentally call `UUID.randomUUID()` while reading or syncing?
3. **Can business codes change?** Are codes unique in the right scope, normalized, and tracked historically if needed?
4. **Does every mapper keep the ID?** Do DTOs, JSON, JPA entities, and JDBC results use the right fields and types?
5. **Do relationships preserve scope?** Do foreign keys and queries prevent cross-tenant references?
6. **Is identity separated from sequence/version?** Are entity IDs, event IDs, idempotency keys, and correlation IDs kept distinct?
7. **Can stale copies be served?** Do caches/search/replicas use proper keys and versions?
8. **How are post-commit failures handled?** Do retries preserve creation intent and avoid duplicates?
9. **Are imports/migrations repeatable?** Do external → local mappings and backfills preserve entity IDs?
10. **Who has access?** Is knowing an ID ever mistaken for proof of ownership?
11. **Can we reconcile after an incident?** Are audits, reference mappings, version markers, and relationship counts sufficient?

Any item you cannot answer is **a gap to clarify in the contract and test suite**, rather than waiting for data corruption in production.

## 16. Applied Exercises

**Exercise 1 — Same name or same identity?** Two records share the name `Minh An` and code `KH-001`, but differ in tenant and UUID. Can they be merged into one customer?

*Hint:* Never based solely on those two attributes. Identity includes scope/namespace and issued ID; merging is a business reconciliation decision requiring evidence.

**Exercise 2 — Mapper bug.** A `CustomerEntity → CustomerResponse` mapper dropped `tenantId`, and an endpoint then accepted `tenantId` from the client's request body. Where is the design flaw and how do you fix it?

*Hint:* Scope can be spoofed with untrusted input. Take tenant from authenticated context and check permissions; repositories must query with that exact scope.

**Exercise 3 — Three types of IDs.** A create-customer request carries `requestKey=R7`, the server generates `customerId=C9`, and emits `eventId=E4`. If the publisher resends E4, the client retries R7, or the customer renames, which IDs must be preserved and where are they used?

*Hint:* `C9` identifies the entity; `R7` prevents re-executing the same create intent; `E4` deduplicates redelivered messages; renaming never creates a new customer.

**Exercise 4 — Large JSON numbers.** A Java server uses `long customerId=9007199254740993`, while a JavaScript client parses it via `Number` before calling an update API. Why can the update hit the wrong entity? What API design prevents losing the ID?

*Hint:* Binary64 cannot represent all 64-bit integers accurately. Use string IDs per contract; never parse through `Number` when exact preservation is required.

**Exercise 5 — CRM integration.** Two CRM accounts `east` and `west` both have external customer ID `000123`. Design a mapping table so a second import neither generates a new UUID nor merges the two customers.

*Hint:* The mapping key must include source account/namespace, tenant, and external ID as a string; insert/upsert needs constraints, transactions, and appropriate retry logic.

**Exercise 6 — Merging profiles.** Customers `C1` and `C2` are confirmed to be the same person. You select `C1` as the canonical ID. What must be done so historical orders, audits, consumers, and events linked to `C2` retain meaning?

*Hint:* Store audited alias/mapping C2 → C1; decide which relationships transfer; design merge events and reconciliation instead of blindly deleting historical records.

**Hands-on lab:** In a test PostgreSQL database, create `customer` and `sales_order` tables with tenant-composite keys. Implement `CustomerRef`, a JDBC repository, and DTOs in Java 17. Then test: read/write round-trips, changing codes without changing IDs, two tenants sharing a code, cross-tenant FK rejection, duplicate events, importing identical external IDs from two sources, and cross-tenant access attempts. Build a table tracking **before/after IDs per layer, issuer, tenant, version, status, and expected result**. Report any step that alters identity or drops scope.

## Key Takeaways

**Preserving identity means keeping the exact entity and its scope intact across every data boundary—not keeping every attribute unchanged or preserving a single Java object reference.** Entity IDs, business codes, versions, event IDs, and idempotency keys answer different questions. In Java persistence modules, separate ID types, enforce typed mappings, scope foreign keys and uniqueness properly, guard access permissions, handle retries and duplicate events, maintain mappings across integrations/migrations, and prove correctness through round-trip tests and post-incident reconciliation.
