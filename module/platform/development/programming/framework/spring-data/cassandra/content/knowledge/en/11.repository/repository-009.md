# Detecting New Entities via Keys, @Version, or Persistable

## 1. Why Must a Repository Know Whether an Entity Is "New" or "Existing"?

In **Spring Data Cassandra**, calling `repository.save(entity)` looks on the surface like saving a Java object. Yet before choosing how to execute the write, the persistence infrastructure must determine whether the entity is considered **new** or **not new** under Spring Data's rules. That decision can affect the `insert`/`update` path, version handling, and behavior under concurrent requests.

A crucial distinction: **the "new" state inferred by Spring Data is not identical to the row definitely not existing in Cassandra**.

Cassandra is a query-driven distributed database using a primary key composed of a partition key plus optional clustering columns. An ordinary CQL `INSERT` has **upsert** semantics: if a row with the same primary key already exists, written values participate in updating cells per timestamp/last-write-wins rules and column semantics. Thus, you cannot infer:

- "Spring Data considers the entity new" ⇒ the row definitely does not exist yet.
- "Spring Data considers the entity existing" ⇒ the row definitely exists.
- "Repository `save` succeeded" ⇒ all other operations on the table were exclusively locked or ran as a global ACID transaction.
- "Primary key uses a random UUID" ⇒ all risk of ID collisions or duplicate records on retry is eliminated.

This lesson belongs to the **Repository** chapter of the `SPRING_DATA_CASSANDRA` module. We will explore the three newness-detection mechanisms—**identifier key**, **`@Version`**, and **`Persistable.isNew()`**—and relate them to entity mapping, repositories, `CassandraTemplate`, CQL queries, consistency levels (CL), retries, and concurrency handling.

### Target Outcomes

After this lesson, you will be able to:

1. Explain Spring Data's newness rules and the precedence order of the strategies.
2. Identify the consequences of assigning a `UUID` before calling `save`.
3. Use `@Version` when optimistic locking is needed on supported operations.
4. Use `Persistable` when "new" status depends on business lifecycle and cannot be inferred from the ID alone.
5. Distinguish **insert/update branching** from **uniqueness guarantees via CQL/LWT conditions**.
6. Design tests for new state, concurrent writes, retries, freshly loaded entities, and existing records.

> Modern Spring Data Cassandra examples use Java Driver 4.x, commonly seen with Spring Data Cassandra 4.x / Spring Boot 3.x. Exact API signatures, callback mechanics, and generated statement details should be verified via integration tests on your project's exact version. These exercises focus on explaining behavior and do not replace dedicated QA or production testing.

## 2. Preparing the Sample Table and Understanding the Primary Key

Suppose an application manages customer profiles and stores display names keyed by `customer_id`. On a single-node learning environment in DC `dc1`, you can create:

```sql
-- Single-node example: RF=1 is for lab purposes only.
CREATE KEYSPACE IF NOT EXISTS learning
WITH replication = {
  'class': 'NetworkTopologyStrategy',
  'dc1': 1
};

CREATE TABLE IF NOT EXISTS learning.customer_by_id (
  customer_id uuid PRIMARY KEY,
  display_name text,
  version bigint
);
```

The table uses `customer_id` as its **partition key** and entire primary key; lookups by ID route directly to the corresponding partition. The `version` column supports the `@Version` example; it is a **data column for version control**, not part of the primary key.

You can insert sample data with CQL:

```sql
INSERT INTO learning.customer_by_id
    (customer_id, display_name)
VALUES (
    11111111-1111-1111-8111-111111111111,
    'Customer A'
);

SELECT customer_id, display_name, version
FROM learning.customer_by_id
WHERE customer_id = 11111111-1111-1111-8111-111111111111;
```

Because the sample INSERT does not write `version`, its value can be `null`. This is **illustrative CQL data**, not a row created via Spring Data's `@Version` management. If a row has `version=null` yet is mapped to an entity with `@Version`, exercise great care: Spring Data may treat the entity as new, altering the expected write path. Therefore, adding `@Version` to a table with existing data requires a migration and testing plan, not just adding a Java annotation.

To keep focus on the differences among the three strategies, the snippets below use the same table structure while showing **alternative entity mappings**. Do not declare all three on the same repository in a real app without clearly controlling entity types, converters, and persistence behavior.

## 3. Big Picture of New-State Detection

Spring Data Commons provides entity newness detection. For compliant entities under default configuration, the typical precedence order is:

1. **Entity implements `Persistable`:** uses the `isNew()` value returned by the entity.
2. **Entity does not use `Persistable` but has `@Version`:** uses the version property's value to infer newness.
3. **Neither mechanism above:** inspects the **ID**; typically `null` means new, and non-null means not new.

Exact handling of primitive/non-primitive versions or special ID conventions depends on your actual version of Spring Data Commons. The key rule is: **you cannot inspect the ID alone to judge newness if the entity uses `@Version` or `Persistable`**.

```mermaid
flowchart TD
    A["repository.save(entity)"] --> B{"Does entity implement Persistable?"}
    B -->|"Yes"| C["Use entity.isNew()"]
    B -->|"No"| D{"Has @Version?"}
    D -->|"Yes"| E["Check version value"]
    D -->|"No"| F["Check ID"]
    C --> G{"new?"}
    E --> G
    F --> G
    G -->|"Yes"| H["Save path for new entity"]
    G -->|"No"| I["Save path for existing entity"]
    H --> J["Cassandra: verify actual CQL/LWT"]
    I --> J
```

### Quick Matrix

| Java State | Usually Inferred Result | Explanation |
| --- | --- | --- |
| No `@Version`, no `Persistable`, ID `null` | **New** | Spring Data sees no identifier yet. |
| No `@Version`, no `Persistable`, ID non-null | **Not new** | An identifier is present, though that does not prove the row exists. |
| `@Version Long` with version `null` | **New** | Wrapper version is unset; the ID may already be populated. |
| `@Version Long` with non-null version | **Not new** | Version information is already present. |
| Primitive `@Version long` equal to `0` | Usually **new** | Primitive version convention uses 0 to denote unassigned. |
| `Persistable` entity, `isNew() == true` | **New** | Entity explicitly declares its state. |
| `Persistable` entity, `isNew() == false` | **Not new** | Entity explicitly declares its state, even if ID is non-null. |

**"Not new" does not mean the row already exists in the cluster.** For example, an ID just created in the application via `UUID.randomUUID()` is a valid value with no corresponding CQL INSERT yet. That is precisely when choosing a newness strategy matters.

## 4. Default ID-Based Strategy

### 4.1. Entity with a UUID Key

Without versioning, we can model the table with this entity:

```java
package com.example.customer.domain;

import java.util.UUID;
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("customer_by_id")
public class CustomerBasic {

    @PrimaryKey("customer_id")
    private UUID id;

    @Column("display_name")
    private String displayName;

    public CustomerBasic() {
    }

    public CustomerBasic(UUID id, String displayName) {
        this.id = id;
        this.displayName = displayName;
    }

    public UUID getId() {
        return id;
    }

    public String getDisplayName() {
        return displayName;
    }

    public void setDisplayName(String displayName) {
        this.displayName = displayName;
    }
}
```

Repository:

```java
package com.example.customer.repository;

import java.util.UUID;
import org.springframework.data.cassandra.repository.CassandraRepository;
import com.example.customer.domain.CustomerBasic;

public interface CustomerBasicRepository
        extends CassandraRepository<CustomerBasic, UUID> {
}
```

If you construct the entity like this:

```java
CustomerBasic customer = new CustomerBasic(
    UUID.randomUUID(), "Lan"
);

CustomerBasic saved = repository.save(customer);
```

`customer.getId()` already has a value right before `save` is called. Without `@Version` or `Persistable`, Spring Data infrastructure may infer **not new** even though from a business perspective this is the very first save.

**This does not necessarily fail in Cassandra:** an unconditional write on the primary key can create a new row via upsert semantics. However, do not rely on that effect to claim Spring Data chose the true lifecycle "insert", or to build create-once logic.

### 4.2. Why Not Use ID=null to Force "New" on a Mandatory Key?

Cassandra is not like a relational table with a default server-generated auto-increment ID column. For `uuid PRIMARY KEY`, the application or a clearly configured ID generation mechanism must supply a valid UUID on write.

If you leave `id=null` just to make `isNew` return true, the insert can fail because the primary key lacks a value. Automatic ID generation is only a solution when you know exactly how and when Spring Data Cassandra or the application generates keys.

**Better approach:** generate a stable ID in the business layer, then pick an appropriate newness strategy (`@Version` or `Persistable` if you genuinely need to distinguish new vs. existing). Never treat having an ID as proof that the row already exists.

### 4.3. Composite Primary Keys Have the Same Issue

Consider a primary key `((tenant_id, bucket_yyyymm), occurred_at, event_id)`. Once Java constructs all key components to write a new event, the composite ID is **no longer null**. From the default ID-based perspective, the entity may be treated as **not new**.

Therefore, the newness strategy must be evaluated alongside `@PrimaryKeyClass`/`@PrimaryKeyColumn` entity mapping and never confused with Cassandra's **partition-key routing**. A complete ID identifies the exact row; it does not prove the row has already been stored.

## 5. The `@Version` Strategy: Newness and Optimistic Locking

### 5.1. When to Choose It?

`@Version` is a **Spring Data** annotation (`org.springframework.data.annotation.Version`) used to store version information for an entity. A properly managed version property helps:

- Distinguish an **unversioned** entity from one read/saved with an assigned version.
- Detect scenarios where two flows read the same version and concurrently write conflicting updates.
- Express **optimistic locking** on operations supported by Spring Data Cassandra and your version, instead of long-lived pessimistic locks.

Cassandra implements conditional write control using **lightweight transactions (LWT)**, not RDBMS-style transaction locks. On APIs/versions supporting optimistic locking via `@Version`, create/update operations can emit conditional CQL and fail when the version condition no longer matches.

> `@Version` does not turn every `INSERT` or direct `CqlSession` CQL command into an optimistic-locking operation. This guarantee depends on the **actual write path** and Spring Data/driver version. When conditional behavior such as `IF NOT EXISTS` is needed, verify with tests against real Cassandra rather than inferring from the annotation alone.

### 5.2. Entity with a Wrapper Version

```java
package com.example.customer.domain;

import java.util.UUID;

import org.springframework.data.annotation.Version;
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("customer_by_id")
public class CustomerVersioned {

    @PrimaryKey("customer_id")
    private UUID id;

    @Column("display_name")
    private String displayName;

    @Version
    private Long version;

    protected CustomerVersioned() {
    }

    public CustomerVersioned(UUID id, String displayName) {
        this.id = id;
        this.displayName = displayName;
    }

    public UUID getId() {
        return id;
    }

    public String getDisplayName() {
        return displayName;
    }

    public Long getVersion() {
        return version;
    }

    public void rename(String name) {
        this.displayName = name;
    }
}
```

The `version bigint` column was defined in the CQL table in Section 2. On creation:

```java
CustomerVersioned candidate = new CustomerVersioned(
    UUID.randomUUID(), "Binh"
);

// candidate.getId() != null, yet candidate.getVersion() == null.
CustomerVersioned stored = versionedRepository.save(candidate);
```

With `@Version Long`, Spring Data can treat `version == null` as **new** even though the ID is already populated. After saving through a version-supported API path, the version state is managed by Spring Data; do not set an initial version number or increment it manually when the framework owns this column.

When reloading:

```java
CustomerVersioned current = versionedRepository
    .findById(stored.getId())
    .orElseThrow();

current.rename("Binh updated");
CustomerVersioned updated = versionedRepository.save(current);
```

The repository `save` calls here illustrate a **Spring Data-managed lifecycle**, not a promise that any arbitrary CQL write to the table participates in the same version mechanism.

### 5.3. Why Prefer Long Over long in Examples?

With `Long`, `null` unambiguously represents **no version yet**. With primitive `long`, the default value is `0`; some newness rules treat `0` as new. That must be weighed when legacy data has version 0 or when Java's default zero value lacks business meaning.

| Field Type | Initial State at Entity Creation | Initial Distinction |
| --- | --- | --- |
| `Long version` | `null` | Version unset; easily distinguished from real numeric values. |
| `long version` | `0` | Relies on 0 meaning unset; must verify the exact Spring Data version specification. |

**Never use version as a business timestamp.** `@Version` serves optimistic locking/newness, whereas `created_at`/`updated_at` or event timestamps need independent columns and explicit timestamp policies.

### 5.4. Two Users Updating the Same Row Concurrently

Suppose two requests both read a customer at version `v`:

```mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant C as Cassandra
    A->>C: SELECT customer (version=v)
    B->>C: SELECT customer (version=v)
    C-->>A: version=v
    C-->>B: version=v
    A->>C: Conditional write version=v
    C-->>A: Applied successfully, version incremented
    B->>C: Conditional write version=v
    C-->>B: Condition no longer matches
    Note over B: Handle optimistic locking conflict
```

This is a conceptual model of optimistic locking, **not an exact CQL trace across all driver versions**. Upon receiving a concurrency exception, the application should decide per business rules: report a conflict, reload and ask the user to confirm, or run bounded retries if the operation is safe.

Service-level handling example:

```java
import org.springframework.dao.OptimisticLockingFailureException;

try {
    versionedRepository.save(current);
} catch (OptimisticLockingFailureException conflict) {
    // Return conflict response or reload current state.
    // Do not blindly overwrite unconditionally.
    throw conflict;
}
```

Cost: LWT typically requires more coordination rounds among replicas than normal writes, so **latency and throughput** can differ markedly. Never enable optimistic locking mechanically on every high-write-rate record.

### 5.5. Null Version on Legacy Data

If a table contains rows created before `@Version` was introduced, the `version` column may be `null`. When a repository reads a row with a non-null ID and a null version, state detection may treat the entity as **new**, causing an unexpected write path or conditional failures.

You must:

1. Audit legacy rows and how they were written.
2. Verify whether adding versioning is safely supported on your running Spring Data version.
3. Design version migration/backfill with dedicated procedures and tests; avoid unbounded mass `UPDATE`s.
4. Roll out in phases so old writers and new writers do not break each other's version assumptions.
5. Test creates, updates, concurrent writes, and legacy rows after rollout.

**Do not merely add a `@Version` field and assume optimistic locking already protects all legacy data.**

## 6. The `Persistable` Strategy: The Entity Decides Its New State

### 6.1. When Should It Be Used?

The `org.springframework.data.domain.Persistable<ID>` interface centers on two methods:

- `getId()`: returns the entity's ID.
- `isNew()`: explicitly reports whether the entity should be considered new.

`Persistable` is useful when:

- The application **pre-assigns IDs** before creating rows; thus `id != null` does not indicate whether it has been persisted.
- You cannot or do not want to rely on a `@Version` column.
- Entity creation/loading flows have a clear lifecycle and need exact newness control on repository paths.

However, this interface brings a new responsibility: **`isNew()` must be accurate for newly created entities, freshly saved entities, and entities loaded from Cassandra**. A default `isNew=true` initialized on every object could cause rows loaded from the database to still be treated as new on subsequent `save` calls.

### 6.2. An Implementation Using a @Transient Flag

Example using a dedicated table keyed by tenant:

```sql
CREATE TABLE IF NOT EXISTS learning.tenant_preferences_by_id (
    tenant_id uuid PRIMARY KEY,
    theme text
);
```

Entity:

```java
package com.example.customer.domain;

import java.util.UUID;

import org.springframework.data.annotation.Transient;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;
import org.springframework.data.domain.Persistable;

@Table("tenant_preferences_by_id")
public class TenantPreferences implements Persistable<UUID> {

    @PrimaryKey("tenant_id")
    private UUID tenantId;

    private String theme;

    // Do not persist the lifecycle flag to the Cassandra table.
    @Transient
    private boolean newEntity;

    // Materialization path for loaded objects: defaults to NOT NEW.
    protected TenantPreferences() {
        this.newEntity = false;
    }

    private TenantPreferences(UUID tenantId, String theme) {
        this.tenantId = tenantId;
        this.theme = theme;
        this.newEntity = true;
    }

    public static TenantPreferences create(UUID tenantId, String theme) {
        return new TenantPreferences(tenantId, theme);
    }

    @Override
    public UUID getId() {
        return tenantId;
    }

    @Override
    public boolean isNew() {
        return newEntity;
    }

    public void markPersisted() {
        this.newEntity = false;
    }

    public String getTheme() {
        return theme;
    }

    public void setTheme(String theme) {
        this.theme = theme;
    }
}
```

Design idea of the example:

- The `create` factory assigns a **non-null** ID and sets `newEntity=true`.
- The no-arg constructor is reserved for materialization; the flag defaults to `false` for objects **loaded from the DB** if the framework uses this constructor.
- `@Transient` marks the flag as application-only state, **not a CQL column**.
- `getId()` returns the `tenant_id` key; `isNew()` inspects object lifecycle rather than querying the database.

**What to verify in real projects:** Constructor/property access, callbacks, and materialization behavior depend on mapping configuration. If you switch to constructor binding, immutable entities, Lombok, or Java records, test that objects loaded from Cassandra have `isNew()==false`; you may need an entity callback or dedicated loading factory. Never test only the creation factory and assume all read paths behave properly.

Repository:

```java
package com.example.customer.repository;

import java.util.UUID;
import org.springframework.data.cassandra.repository.CassandraRepository;
import com.example.customer.domain.TenantPreferences;

public interface TenantPreferencesRepository
        extends CassandraRepository<TenantPreferences, UUID> {
}
```

Service updating the flag after a **successful** save:

```java
import java.util.UUID;

public TenantPreferences createPreferences(
        UUID tenantId, String initialTheme) {

    TenantPreferences candidate =
        TenantPreferences.create(tenantId, initialTheme);

    TenantPreferences saved = preferencesRepository.save(candidate);
    saved.markPersisted();
    return saved;
}
```

Never call `markPersisted()` before `save` succeeds. If `save` throws an exception or times out, **the write outcome may be indeterminate** for the Cassandra client; never assume "nothing was written" to retry indefinitely. The in-memory flag only steers **Spring Data's operation path**; it does not reflect the exact state across replicas after a network failure.

Additional note: a repository may return a different instance than the one passed in, especially with immutable mappings. Therefore, the code calls `markPersisted()` on the **returned `saved` instance**; this still requires integration tests for your specific entity.

### 6.3. Why Not Store the isNew Flag in the Table?

If you persist `newEntity` as a Cassandra column, another instance reading the same row might observe a stale value due to flag updates or consistency, and misinterpret lifecycle state. Newness is a decision about **in-application entity state**, not a queryable business attribute.

Distinguish clearly:

- `isNew=true`: the service wants to treat the object as an unsaved entity in the current lifecycle.
- `INSERT IF NOT EXISTS`: Cassandra evaluates the **row-does-not-exist condition** and reports whether it was applied.
- `@Version`: a mechanism for optimistic locking/version checks on supported persistence paths.

**`Persistable.isNew()` by itself does not generate a conditional insert or unique constraint.** If you require "only one record created per ID" even under concurrency, design conditional writes/LWT and explicit conflict handling.

## 7. Comparing the Three Strategies and Precedence

| Criterion | Default ID | `@Version` | `Persistable` |
| --- | --- | --- | --- |
| Newness signal | `id == null` is the main signal | Version unset (`null` wrapper, primitive convention) | `isNew()` value supplied by the entity |
| Works with pre-assigned IDs | Easily treated as "not new" | Works when version is managed | Works when lifecycle is managed accurately |
| Extra data field needed | No | Requires a version column | Not required; flag can be `@Transient` |
| Optimistic locking protection | No; ID alone is insufficient | Can be supported on suitable Spring Data Cassandra paths | Not provided automatically |
| Primary risks | Non-null ID before row exists | Legacy rows with null version, concurrent updates, LWT cost | Wrong flag on DB-loaded entities, retries, callback/materialization issues |
| When to use | Simple CRUD with clear ID semantics where upserts are acceptable | Updates needing write-conflict detection | Pre-assigned IDs without versioning where explicit newness is needed |

**Precedence in newness detection is crucial to remember:** an entity implementing `Persistable` uses `isNew()` rather than inferring from ID alone. Never combine `Persistable` and `@Version` without verifying exactly how your framework version evaluates `isNew` and manages version fields; both mechanisms affect persistence in different roles.

A practical decision rule:

```mermaid
flowchart TD
    A{"Need update conflict detection?"} -->|"Yes"| B["Evaluate @Version / LWT<br/>cost and compatibility"]
    A -->|"No"| C{"Is ID assigned before saving?"}
    C -->|"No"| D["ID-based detection may suffice"]
    C -->|"Yes"| E{"Need Spring Data to distinguish insert/update?"}
    E -->|"Yes"| F["Consider Persistable or version"]
    E -->|"No, upsert is acceptable"| G["Use stable ID, document semantics"]
    B --> H["Integration test + concurrency test"]
    D --> H
    F --> H
    G --> H
```

## 8. Cassandra INSERT/UPDATE, Upsert, and LWT: Getting the Distinction Right

### 8.1. "New" in Spring Data Does Not Mean "Absent" in Cassandra

With the same primary key:

```sql
INSERT INTO learning.customer_by_id
    (customer_id, display_name)
VALUES (
    11111111-1111-1111-8111-111111111111,
    'Lan'
);

-- Ordinary write to the same ID.
INSERT INTO learning.customer_by_id
    (customer_id, display_name)
VALUES (
    11111111-1111-1111-8111-111111111111,
    'Lan renamed'
);
```

This is an **unconditional write**; the second INSERT does not throw a "duplicate key" error by default like many relational databases. Updates are reconciled using timestamps and Cassandra's rules. Under concurrent writes, avoid oversimplifying to "whichever request arrives last wins": CQL execution timing and per-cell write timestamps decide the outcome.

Likewise, CQL `UPDATE` can create a row/values for a non-existent primary key in ordinary writes. Hence, insert/update distinctions in Spring Data **do not replace** a business create-only requirement.

### 8.2. When Create-Only Is Required: INSERT IF NOT EXISTS

If a tenant may create only one preference record per `tenant_id`, CQL supports conditional writes:

```sql
INSERT INTO learning.tenant_preferences_by_id (
    tenant_id, theme
) VALUES (
    11111111-1111-1111-8111-111111111111,
    'dark'
) IF NOT EXISTS;
```

Cassandra evaluates the condition using **LWT** and returns whether it was applied (typically via `[applied]`). Inspect the response to distinguish "newly created" from "row already existed", rather than relying merely on no exception being thrown.

Java Driver 4.x example:

```java
import java.util.UUID;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.Row;

public class PreferenceCreateOnlyService {

    private final CqlSession session;
    private final PreparedStatement insertOnce;

    public PreferenceCreateOnlyService(CqlSession session) {
        this.session = session;
        this.insertOnce = session.prepare(
            "INSERT INTO learning.tenant_preferences_by_id " +
            "(tenant_id, theme) VALUES (?, ?) IF NOT EXISTS"
        );
    }

    public boolean createIfAbsent(UUID tenantId, String theme) {
        Row row = session.execute(
            insertOnce.bind(tenantId, theme)
        ).one();

        return row != null && row.getBoolean("[applied]");
    }
}
```

This is an **explicit conditional CQL path**. It is not an automatic feature of `Persistable.isNew()`. LWT provides conditional semantics within Cassandra's supported data scope, at higher latency than regular writes, requiring appropriate timeout/retry policies and distributed design.

### 8.3. UPDATE IF version = ...

To update with an explicit version check, illustrative CQL:

```sql
UPDATE learning.customer_by_id
SET display_name = 'New Name', version = 2
WHERE customer_id = 11111111-1111-1111-8111-111111111111
IF version = 1;
```

Both `INSERT IF NOT EXISTS` and `UPDATE ... IF` illustrate conditional logic. When using `@Version` via a repository, avoid adding a parallel manual version-incrementing mechanism without a clear design: the two write paths can easily conflict or bypass each other's optimistic-locking guards.

**CQL LWT does not create RDBMS-style multi-table transactions.** Conditional APIs and write paths must be understood per key/partition and Cassandra semantics, never applying cross-table transactional assumptions.

## 9. Using Repositories and CassandraTemplate Consistently

Spring Data Cassandra offers multiple ways to access the same cluster:

```text
Service / Controller
  |
  +-- CassandraRepository<T, ID>  -> CRUD, save, findById
  |
  +-- CassandraTemplate           -> insert/update/select, flexible mapping
  |
  +-- CqlSession / Java Driver    -> CQL, prepared statements, LWT, paging
  |
  v
Cassandra Coordinator -> Replicas by partition key and CL
```

**Repositories** can use entity state detection to choose the write path. **`CassandraTemplate`** provides explicit APIs like `insert` or `update` when you want to specify the operation directly. **`CqlSession`** sends CQL statements and does not inspect a Java entity's `Persistable.isNew()` on its own; that belongs to the code calling the driver.

| Goal | Suitable Approach | Notes |
| --- | --- | --- |
| Simple CRUD with stable ID | Repository `save/findById` | Distinguish newness from upsert; test schema and state detection. |
| Write-concurrency control | `@Version` on supported Spring Data paths or explicit LWT | Test conflicts, latency, and actual version values. |
| Explicit choice of insert vs. update | `CassandraTemplate` | Read the API/version contract; do not treat plain insert/update as a unique constraint. |
| Strict create-only when absent | Prepared CQL `INSERT ... IF NOT EXISTS` or equivalent conditional API | Check `[applied]`; timeouts can leave ambiguous states. |
| List queries | Repository query or template with `WHERE` by partition key | Never use `findById` to scan a partition; add paging/`LIMIT`. |

**Design rule:** When a table is written both by a `@Version`-enabled repository and by direct CQL updates bypassing version, those write paths **no longer share the same concurrency protection**. Manage write paths consistently or define explicit policies per operation.

## 10. Entity Lifecycle, Retries, and Common Pitfalls

### 10.1. New Entity Assigned a UUID Before Saving

`UUID.randomUUID()` produces an identifier usable as a partition key. There is no basis to assume a row already exists just because the ID is non-null.

- If upsert by identifier suffices, ordinary write behavior may be acceptable provided idempotency is designed and table/partition keys are sound.
- If business rules demand "create only once", use conditional writes/LWT and inspect the applied result.
- If you must detect lost updates across concurrent flows, evaluate `@Version` or appropriate CAS.

### 10.2. Freshly Loaded Entity Has the Wrong isNew Flag

Suppose a creation factory sets `newEntity=true` and the mapper loading rows from Cassandra invokes that same factory. Result: a row already in the DB gets treated as a new entity when the service calls `save`.

Solution: separate **create** and **load** paths, use appropriate constructors/callbacks, and write integration tests checking `isNew()` after `findById`. In the `TenantPreferences` example in Section 6, the no-arg constructor defaults the flag to `false`; if you change materialization mechanics, re-verify this behavior.

### 10.3. Request Timeout During a Write

`WriteTimeout` can occur after one or more replicas already applied the mutation, even though the client did not receive enough acknowledgments for the CL. With conditional/LWT writes, outcomes may need verification via readback and statement-specific retry policies.

Do not do this:

```text
try save -> timeout -> generate a new UUID -> save again -> assume guaranteed safe
```

Do this instead:

- Keep a **stable idempotency key / business ID** for a record-creation request.
- Define clearly when an endpoint may retry and up to how many attempts.
- When state is uncertain, use readback or a reconciliation mechanism aligned with the business contract.
- Log request IDs, errors, CL, and masked/hashed partition keys if sensitive.
- Never use retries as a substitute for conditional writes or optimistic locking.

### 10.4. Changing the Primary Key During an Update

In Cassandra, if a service changes `customer_id` or part of a composite primary key and calls `save`, the operation targets a **different row/partition** rather than updating the same identity. ID-based newness does not solve this. To re-key a record, you need a workflow to create the new record, handle the old record, and reconcile data.

### 10.5. Reading/Writing Across Multiple Partitions

`saveAll` does not implicitly provide a multi-partition ACID transaction. Some rows may persist before another operation fails. If business rules require cross-table/cross-partition correctness, design idempotency, state workflows, event-driven reconciliation, or partition-scoped operations with clear rules.

## 11. Performance and Distributed Characteristics Independent of Newness

`isNew()` is a decision inside the **mapping/repository layer**; it does not alter Cassandra's foundational mechanics:

| Topic | Must Be Designed Independently of State Detection |
| --- | --- |
| **Partition key** | Choose for query patterns, load distribution, and partition size; never treat UUIDs/random IDs as a universal fix for all queries. |
| **Replication factor** | RF belongs to keyspace/DC configuration; an `isNew()` boolean does not control replica count. |
| **Consistency level** | `ONE`/`LOCAL_QUORUM`/`ALL` determine acknowledgment counts, not whether a row exists. |
| **Paging** | List queries require fetch page sizes/paging state and data limits; single-ID lookups do not replace list queries. |
| **Optimistic locking / LWT** | Condition checks incur latency and coordination overhead; measure p95/p99 and conflict rates. |
| **Tombstones** | Deletes/TTLs create tombstones; frequent retries and updates require monitoring read performance. |
| **Timeouts/retries** | Account for uncertain mutation states, idempotency, and retry policies. |
| **Schema migration** | Adding `@Version` or changing primary keys requires assessing existing data, not just editing Java entities. |

A proper state-detection strategy helps Spring Data code pick an intentional write path, yet **cannot cure** queries missing a partition key, oversized partitions, or a CL misaligned with business goals.

## 12. Essential Test Matrix

A test suite should include both **state-inference unit tests** and **integration tests against real Cassandra**. Unit tests cannot prove emitted CQL or cluster LWT behavior.

| Test Case | Input / Operation | Expected Outcome |
| --- | --- | --- |
| ID-based, null ID | Entity without `@Version`/`Persistable` and `id=null` | Spring Data treats entity as new; actual persistence requires a valid ID before write. |
| ID-based, pre-assigned UUID | Entity without `@Version`/`Persistable` and freshly generated UUID | May be treated as not new; verify actual repository write behavior. |
| Null wrapper version | `@Version Long version=null`, non-null ID | Entity treated as new under version strategy. |
| Non-null wrapper version | Loaded entity with valid version | Entity treated as not new. |
| Primitive version 0 | `@Version long version=0` | Check framework convention, typically treated as new. |
| Persistable new | `create(...)` factory yields `isNew()==true` | Repository follows the path chosen for new entities. |
| Persistable loaded | `findById` loads entity, `isNew()==false` | Does not repeat the insert path due to broken materialization. |
| Persistable after save | `save` succeeds, flag flips to false | Reusing the entity in a subsequent step does not misclassify it. |
| Second insert with same key | Two unconditional CQL INSERTs | Do not expect an RDBMS duplicate-key exception; observe upsert. |
| Conditional insert | Two `INSERT IF NOT EXISTS` requests with the same ID | Inspect `[applied]`; only one request satisfies creation condition. |
| Optimistic conflict | Two requests read the same version then update concurrently | One request can be rejected once version mismatches; check exception/response. |
| Legacy row null version | Existing CQL row with null version | Identify risk of newness misclassification and plan migration. |
| Timeout/retry | Simulate timeout after partial write | Do not generate a fresh UUID or retry blindly; verify state. |
| Composite ID | Entity with partition + clustering key | Creates/reads exact row; altering a key component targets a different identity. |

### Scenario Walkthrough

1. Create `customer_by_id` via CQL in keyspace `learning`.
2. With `CustomerBasic`, assign a UUID before calling `save`; observe that state detection does not check whether the DB holds the row.
3. With `CustomerVersioned`, create an entity with `version=null`, call `save` via its repository, then read back the version.
4. Load two copies of the same ID/version, change `displayName` to two different values, and attempt concurrent updates. Record exceptions, final state, and latency.
5. With `TenantPreferences`, verify the factory sets `isNew=true`; verify lifecycle state remains accurate both after `save` and after `findById`.
6. Re-send `INSERT ... IF NOT EXISTS` with the same tenant ID and observe `[applied]`.
7. Attempt reading a tenant list via a dedicated query pattern to confirm `findById` cannot scan all tenants or filter by `theme`.
8. Test startup when the keyspace is missing, mapper has a wrong column name, or local DC is misconfigured; keep infrastructure errors distinct from newness bugs.

**Scope note:** On a single-node RF=1 lab, you can functionally verify mapping and LWT, yet that is insufficient to draw conclusions about performance or fault tolerance in an RF=3 or multi-datacenter cluster.

## 13. Interview Questions and Suggested Answers

**1. Why can an entity with a non-null UUID still be "new"?**
Because the UUID can be assigned by the application before saving. Without versioning or `Persistable`, Spring Data may classify it as **not new** by ID; that is a Java-layer inference, not an existence check in Cassandra.

**2. What does `@Version` do besides newness detection?**
It supplies version metadata for optimistic locking on supported Spring Data Cassandra paths. Verify conditional create/update behavior and conflict handling; it does not apply automatically to arbitrary direct CQL.

**3. When should `Persistable` be used?**
When newness must be controlled by the entity—for instance, when an ID is pre-assigned yet the entity should be treated as unsaved. Ensure `isNew()` stays accurate on loaded entities and after successful saves.

**4. Why does `Persistable.isNew() == true` not guarantee uniqueness?**
Because it does not emit Cassandra's "write only if row does not exist" condition. To enforce uniqueness under concurrency, use conditional CQL/LWT or an equivalent mechanism and inspect the result.

**5. How does INSERT differ from UPDATE in Cassandra?**
Both can carry upsert semantics for ordinary data. You cannot rely on RDBMS duplicate-key exceptions or transactions; conditional write behavior must be explicitly specified.

**6. Why does adding `@Version` to an existing table require a migration?**
Because legacy rows may have `version=null` and be misidentified as new entities; legacy code may write while ignoring version, breaking optimistic-locking assumptions.

**7. Why does CL still matter when `@Version` is already used?**
Because requests still travel through coordinators and replicas, so consistency and availability still affect latency and errors. LWT also has its own semantics and serial consistency levels, and never turns the whole cluster into an RDBMS transaction.

## 14. Repository Design Checklist

- [ ] Clearly identify the table's primary key, partition key, and any clustering columns.
- [ ] Explicitly choose a newness strategy: default ID, `@Version`, or `Persistable`.
- [ ] Never infer "has an ID" means "row already exists"; never rely on Cassandra upsert to enforce unique constraints.
- [ ] If using `@Version`, ensure the version field type fits, design a legacy-data migration, and test concurrent updates.
- [ ] If using `Persistable`, verify `isNew()` after factory creation, after reads, and after saves; ensure the state flag is not inadvertently persisted.
- [ ] Maintain a clear distinction between `repository.save`, `CassandraTemplate.insert/update`, and direct CQL/LWT.
- [ ] Ensure every write path touching a versioned entity follows the same rule, with no unplanned version-bypassing updates.
- [ ] Conditional writes inspect `[applied]` or matching exceptions rather than merely checking for no exception.
- [ ] Retries use stable IDs/idempotency keys; timeouts account for potentially uncertain states.
- [ ] List queries use partition-key schemas, data bounds, and paging rather than being conflated with ID lookups.
- [ ] Tested against real Cassandra on your application's exact version, observing CL, latency, and conflict scenarios.

**Conclusion:** Detecting new entities in Spring Data Cassandra is a **persistence-layer decision**: relying on IDs when no other mechanism exists, on `@Version` when managing versions, or on `Persistable.isNew()`. Yet Cassandra has distributed upsert write semantics; enforcing unique creation or protecting concurrent updates requires explicitly designing **write conditions, versioning, and conflict handling**, while respecting partition keys, consistency levels, paging, and distributed data performance.
