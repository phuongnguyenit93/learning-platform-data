# Detecting New Entities with @Version or Persistable

## 1. The Problem: If an Entity Has an ID, Is It Already Saved?

Imagine a Spring Boot API using **Spring Data Cassandra** to store account preferences. The application generates a `UUID` when creating the Java object, before calling the repository:

```java
UUID accountId = UUID.randomUUID();
AccountPreferences preferences =
    new AccountPreferences(accountId, "light", "vi");
```

At this moment, `accountId != null`, yet there is **zero proof** that a matching row already exists in Cassandra. If Spring Data relies solely on the ID to decide whether an entity is new or existing, an object with a pre-assigned ID is easily mistaken for **already existing**.

This issue affects far more than whether a query says `INSERT` or `UPDATE`. It governs:

- Which persistence path `repository.save(...)` chooses.
- Conditional create writes (e.g., `IF NOT EXISTS`) and conditional updates (`IF version = ...`).
- `@CreatedDate` and `@LastModifiedDate` fields in auditing.
- Avoiding overwriting an existing row sharing the same key under competing requests.
- Working with application-assigned IDs, composite IDs, immutable objects, and historical data.
- Rejecting updates from stale objects instead of silently suffering lost updates.

Spring Data provides strategies for *newness detection*. Two especially important mechanisms are **`@Version`** and **`Persistable.isNew()`**.

**Lesson objective:** know clearly when to use each mechanism, what they *do* decide and what they *do not* decide, and verify via CQL/Java and integration tests rather than guessing database state.

This lesson belongs to the **Entity Lifecycle and Auditing** chapter of the `SPRING_DATA_CASSANDRA` module: accessing Apache Cassandra using entity mapping, repositories, `CassandraTemplate`, and CQL, while designing partition keys, consistency, paging, and performance for a distributed model.

## 2. Distinguishing Three Different Meanings of "New"

Three questions are frequently conflated:

| Question | Which Layer Answers? | Example |
| --- | --- | --- |
| **Does the Java object have an ID?** | In-memory application state. | `id = UUID.randomUUID()` may exist right at construction. |
| **Does Spring Data consider the entity new?** | Entity information/metadata: version, ID, `Persistable`. | `version == null` or `isNew() == true`. |
| **Does Cassandra already have a row with this primary key?** | Replica state, CQL queries/conditions. | `INSERT ... IF NOT EXISTS` reports whether create-if-absent applied. |

Two principles follow:

1. `entity.isNew() == true` **is not an existence query against Cassandra**.
2. An entity classified as "existing" by metadata **does not guarantee** an `UPDATE` will find an old row or refuse to insert a new one; Cassandra behavior depends on whether the CQL statement is conditional.

In Cassandra, unconditional `INSERT` and `UPDATE` typically have **upsert** semantics by primary key. Therefore, "choosing an `INSERT` path instead of `UPDATE`" does not equal an RDBMS **unique constraint or transaction**.

### 2.1. States That Can Occur Simultaneously

```text
Java object:
    id = 4e2b...
    version = null

Spring Data:
    isNew = true     (per null @Version wrapper)

Cassandra:
    Row might NOT exist yet
    or ALREADY exist because another writer created the same ID
```

This distinction explains why safe creation designs often need **conditional inserts**, while optimistic updates need **conditional updates**. Metadata selects the operation path, whereas **correctness under concurrency** must come from write conditions and supported persistence contracts.

## 3. Order of Newness Detection Strategies in Spring Data

At the general Spring Data level, common strategies are:

1. **`Persistable`**: if the entity implements `org.springframework.data.domain.Persistable<ID>`, the framework can invoke the entity's `isNew()` to determine newness.
2. **`@Version`**: when a valid version property exists, an entity is typically considered new if version is `null` (wrapper) or `0` for supported primitive numeric types.
3. **ID**: otherwise, the framework inspects the ID: `null` means new; a non-null ID is normally treated as not new (under standard types/strategies).

**Precedence and mapping variants must be verified against your running Spring Data Cassandra version.** Never combine `Persistable`, `@Version`, and custom entity information and guess the outcome from one isolated comment. Integration tests verify the real contract.

### 3.1. Prediction Matrix

| Entity | ID | Version | `isNew()` | Typical Inferred Newness |
| --- | --- | --- | --- | --- |
| No `@Version`, no `Persistable` | `null` | — | — | New. |
| No `@Version`, no `Persistable` | Pre-assigned UUID | — | — | Typically not new per ID. |
| Has `@Version Long` | Pre-assigned UUID | `null` | — | New. |
| Has `@Version Long` | Pre-assigned UUID | `1L` or saved version | — | Not new. |
| Has `@Version long` | Pre-assigned UUID | `0L` | — | Typically new per primitive version convention. |
| Has `@Version long` | Pre-assigned UUID | non-`0L` | — | Not new. |
| Implements `Persistable<UUID>` | Pre-assigned UUID | — | `true` | New per entity-provided state. |
| Implements `Persistable<UUID>` | Pre-assigned UUID | — | `false` | Not new per entity-provided state. |

This table is a **typical model**, not a claim that Cassandra checked the primary key for existence. With primitive IDs, custom converters, lifecycle callbacks, or custom entity information, test specifically.

### 3.2. Decision Diagram

```mermaid
flowchart TD
    A["Spring Data needs to classify entity"] --> B{"Is Persistable used<br/>as newness strategy?"}
    B -->|"Yes"| C["Call entity.isNew()"]
    B -->|"No"| D{"Has valid @Version<br/>property?"}
    D -->|"Yes"| E{"Version null / primitive 0?"}
    E -->|"Yes"| F["Considered new"]
    E -->|"No"| G["Considered existing"]
    D -->|"No"| H{"Does ID have a value<br/>per ID strategy?"}
    H -->|"No"| F
    H -->|"Yes"| G
    C --> I{"Returns true?"}
    I -->|"Yes"| F
    I -->|"No"| G
```

This is a **conceptual diagram of strategy selection**, not fixed internal source code across every Spring Data Cassandra release.

## 4. Preparing a Schema to Test Newness and Auditing

### 4.1. Lab Keyspace

```sql
-- Single-node lab in datacenter dc1; RF=1 is not used to
-- evaluate quorum fault tolerance of production RF=3.
CREATE KEYSPACE IF NOT EXISTS learning
WITH replication = {
    'class': 'NetworkTopologyStrategy',
    'dc1': 1
};
```

In production, RF and DCs must match the actual topology. Java newness detection **never changes RF**, replica placement, or CQL consistency levels.

### 4.2. Preferences Table with Version and Audit Dates

```sql
CREATE TABLE IF NOT EXISTS learning.preferences_by_account (
    account_id uuid PRIMARY KEY,
    theme text,
    language_code text,
    version bigint,
    created_at timestamp,
    modified_at timestamp
);
```

Design:

| Column | Role |
| --- | --- |
| `account_id` | Partition key and row identifier. |
| `theme`, `language_code` | Mutable business values. |
| `version bigint` | Optimistic locking version, not a clustering key. |
| `created_at timestamp` | Application/auditing creation timestamp. |
| `modified_at timestamp` | Application/auditing modification timestamp. |

Primary read query:

```sql
SELECT account_id, theme, language_code, version,
       created_at, modified_at
FROM learning.preferences_by_account
WHERE account_id = 11111111-1111-1111-1111-111111111111;
```

**No `ALLOW FILTERING` needed** because the query includes the full partition key. If the application needs queries by tenant or date, design a matching table rather than scanning all preferences and filtering in the service.

### 4.3. Why Is Version a Regular Column?

Putting `version` in the primary key would make version 1 and version 2 **two separate rows**, losing the ability to compare versions on the same row. For optimistic locking, `version` must describe **the current row's state** that an update intends to transition.

`created_at` and `modified_at` are also **regular columns**: Spring auditing populates them; Cassandra does not create relational-style auditing triggers just from column names.

## 5. Option A: @Version for Entities with Pre-Assigned IDs

### 5.1. Sample Entity

```java
package com.example.preferences.domain;

import java.time.Instant;
import java.util.UUID;

import org.springframework.data.annotation.CreatedDate;
import org.springframework.data.annotation.LastModifiedDate;
import org.springframework.data.annotation.Version;
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("preferences_by_account")
public class AccountPreferences {

    @PrimaryKey("account_id")
    private UUID accountId;

    private String theme;

    @Column("language_code")
    private String languageCode;

    @Version
    private Long version;

    @CreatedDate
    @Column("created_at")
    private Instant createdAt;

    @LastModifiedDate
    @Column("modified_at")
    private Instant modifiedAt;

    protected AccountPreferences() {
    }

    public AccountPreferences(
            UUID accountId, String theme, String languageCode) {
        this.accountId = accountId;
        this.theme = theme;
        this.languageCode = languageCode;
        // Leave version, createdAt, modifiedAt null when creating a new entity.
    }

    public UUID getAccountId() { return accountId; }
    public String getTheme() { return theme; }
    public String getLanguageCode() { return languageCode; }
    public Long getVersion() { return version; }
    public Instant getCreatedAt() { return createdAt; }
    public Instant getModifiedAt() { return modifiedAt; }

    public void changeTheme(String value) { this.theme = value; }
    public void changeLanguage(String value) { this.languageCode = value; }
}
```

Annotations to distinguish:

- `@PrimaryKey` comes from `org.springframework.data.cassandra.core.mapping`.
- `@Version` comes from `org.springframework.data.annotation`; it is not a Cassandra timestamp annotation.
- `@CreatedDate` and `@LastModifiedDate` belong to Spring Data auditing.
- `@Column` handles snake_case column mapping; it does not alter newness detection.
- The `Long` wrapper lets `null` serve as the initial signal. Avoid forcing version to a positive number before the first save.

### 5.2. Why Long Instead of long?

With `Long version`:

```text
new AccountPreferences(id, ...):
    id      = non-null UUID
    version = null

=> Spring Data has a clear signal to classify it as a new entity.
```

With `long version`:

```text
new AccountPreferences(id, ...):
    id      = non-null UUID
    version = 0 (default primitive value)

=> Spring Data typically treats primitive version=0 as new state.
```

Still, `Long` is usually clearer in the initial example because `null` separates "no persisted version yet" from actual version numbers. When legacy rows have `version = null` despite already existing, you need a **migration or custom lifecycle strategy**, rather than assuming every null-version row is genuinely absent.

### 5.3. Never Increment Version Manually in Services

Do not write:

```java
// Wrong when the framework manages @Version:
entity.setVersion(entity.getVersion() + 1);
repository.save(entity);
```

This snippet merely illustrates an anti-pattern (the sample entity exposes no setter). When updating a record, **Spring Data on version-aware paths** manages version values and conditions. If the service mutates it beforehand, it can send the **wrong expected version** or break create/update detection.

When handling the response, read the returned entity or reload from Cassandra to inspect the post-write version:

```java
AccountPreferences saved = repository.save(entity);
Long newVersion = saved.getVersion();
```

Never hardcode that every Spring Data release starts versions at `0` or `1` without checking your running version's documentation and real tests.

## 6. Repository Save and Create/Update Paths

### 6.1. Declaring the Repository

```java
package com.example.preferences.repository;

import java.util.UUID;

import org.springframework.data.cassandra.repository.CassandraRepository;
import com.example.preferences.domain.AccountPreferences;

public interface AccountPreferencesRepository
        extends CassandraRepository<AccountPreferences, UUID> {
}
```

Example:

```java
UUID id = UUID.randomUUID();

AccountPreferences draft =
    new AccountPreferences(id, "light", "vi");

AccountPreferences created = repository.save(draft);

AccountPreferences loaded = repository.findById(id)
    .orElseThrow();

loaded.changeTheme("dark");
AccountPreferences modified = repository.save(loaded);
```

**Points to verify:**

1. Before the first save, `draft.getVersion() == null`.
2. The first save executes through Spring Data's supported new-entity path.
3. The returned or reloaded entity holds a **persisted version**.
4. The subsequent save carries that version, checked via version-aware update.
5. If an older Java copy still holds the previous version after another writer saves, its save must fail with a conflict under optimistic locking.

### 6.2. Newness Is Not Simply the Words INSERT or UPDATE

In Cassandra, **unconditional** writes can create or overwrite cells by key:

```sql
-- Standard INSERT can carry upsert semantics:
INSERT INTO learning.preferences_by_account (
    account_id, theme, language_code
) VALUES (
    11111111-1111-1111-1111-111111111111,
    'light', 'vi'
);

-- Standard UPDATE can also create values when the row does not exist:
UPDATE learning.preferences_by_account
SET theme = 'dark'
WHERE account_id = 11111111-1111-1111-1111-111111111111;
```

Consequently, if the repository does not emit conditional CQL, classifying "new" vs. "existing" correctly **is still not enough to enforce create-only or update-only**.

`@Version` enables optimistic locking on matching persistence paths; in Spring Data Cassandra, protection relies on **lightweight transactions**. Never assume every `@Query UPDATE` method or `CqlSession.execute(...)` call automatically gets version conditions injected by the framework.

### 6.3. When Newness Is Wrong, Bugs Can Be Subtle

| Java State | Spring Data Misclassification | Possible Consequence |
| --- | --- | --- |
| Pre-assigned ID, no `@Version` | "Existing" even though Cassandra has no row. | Runs unconditional update/upsert; auditing may record modification instead of creation. |
| Legacy row with null version | "New" even though Cassandra has the row. | Create-if-absent path may fail; behaves differently from normal update. |
| `Persistable.isNew()` always true | "New" even after saving. | Subsequent saves keep taking the create path; auditing breaks. |
| `Persistable.isNew()` always false | "Existing" before initial creation. | Skips intended create path; risks unintended overwrite/upsert. |
| Entity cloned while dropping version | Clone treated as new. | Rejects duplicate create or causes version/ID collisions. |
| One writer uses direct CQL | Skips entity detection. | Bypasses auditing and optimistic locking unless explicitly conditioned. |

## 7. LWT: Detecting Existing Keys and Stale-Version Updates

### 7.1. Create-if-Absent

```sql
INSERT INTO learning.preferences_by_account (
    account_id, theme, language_code, version
) VALUES (
    11111111-1111-1111-1111-111111111111,
    'light', 'vi', 1
) IF NOT EXISTS;
```

This is a **conditional insert**. The CQL result includes `[applied]`:

- `true`: the non-existence condition held and the mutation applied per protocol.
- `false`: Cassandra found an existing row violating the condition; **it did not overwrite** like an unconditional upsert.
- Timeout/connection error: the client **cannot be sure** whether the mutation applied; never treat it as `[applied]=false`.

`version=1` here is only a manual CQL illustration, **not an assertion** that Spring Data Cassandra starts versions at 1 in every release.

### 7.2. Update-if-Version-Matches

```sql
UPDATE learning.preferences_by_account
SET theme = 'dark',
    version = 2
WHERE account_id = 11111111-1111-1111-1111-111111111111
IF version = 1;
```

If another writer already bumped version to 2, this update returns `[applied]=false`. That is the basis for Spring Data on version-aware paths throwing `OptimisticLockingFailureException` or a sibling signal on stale writes.

```mermaid
sequenceDiagram
    participant A as Editor A
    participant B as Editor B
    participant Spring as Spring Data
    participant DB as Cassandra LWT

    A->>Spring: Load ID=K
    B->>Spring: Load ID=K
    Spring->>DB: SELECT K
    DB-->>A: version=1
    DB-->>B: version=1
    A->>Spring: save(theme=dark, version=1)
    Spring->>DB: Conditional update IF version=1
    DB-->>Spring: [applied]=true
    Spring-->>A: New version=2
    B->>Spring: save(theme=light, version=1)
    Spring->>DB: Conditional update IF version=1
    DB-->>Spring: [applied]=false
    Spring-->>B: OptimisticLockingFailureException
```

This diagram is an **explanatory model**, not a literal trace of every repository/template method. Verify exact operations via integration tests.

### 7.3. Normal Consistency and Serial Consistency

LWT uses consensus, so both **normal consistency** and **serial consistency** may need attention. With Java Driver 4.x:

```java
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;

Row result = session.execute(
    updateIfVersionMatches.bind(
        "dark", 2L, accountId, 1L
    )
    .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
    .setSerialConsistencyLevel(
        DefaultConsistencyLevel.LOCAL_SERIAL)
).one();
```

`updateIfVersionMatches` is a prepared CQL statement `UPDATE ... IF version = ?`; the snippet highlights CLs and results. Local quorum/serial must match your topology and DC scope. **LWT is more expensive than standard writes**—do not put it on every row merely to check new vs. existing.

**Never use `SELECT exists` followed by a plain `INSERT`** to simulate LWT under concurrent writers: two requests can both observe "does not exist" before either writes.

## 8. Option B: Persistable Supplying isNew() Yourself

### 8.1. When to Use It?

`org.springframework.data.domain.Persistable<ID>` is useful when:

- IDs are **always pre-assigned** and you do not want `@Version` solely to classify newness.
- Entity creation and database hydration are controlled via a **factory and persistence constructor**.
- Certain immutable records must distinguish "never persisted yet" from "materialized from Cassandra."
- You prefer explicitly expressing state rather than inferring it from IDs.

**Trade-off:** you must maintain `isNew()` accurately across **creation, saving, loading, copying, serialization, retries, and failures**. Mis-flagging easily sends Spring Data down the wrong lifecycle branch.

### 8.2. Example with Creation Factory and Persistence Constructor

A separate versionless table to highlight `Persistable`:

```sql
CREATE TABLE IF NOT EXISTS learning.notes_by_id (
    note_id uuid PRIMARY KEY,
    title text,
    created_at timestamp
);
```

Entity:

```java
package com.example.notes.domain;

import java.time.Instant;
import java.util.UUID;

import org.springframework.data.annotation.PersistenceCreator;
import org.springframework.data.annotation.Transient;
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;
import org.springframework.data.domain.Persistable;

@Table("notes_by_id")
public class Note implements Persistable<UUID> {

    @PrimaryKey("note_id")
    private final UUID id;

    private final String title;

    @Column("created_at")
    private final Instant createdAt;

    // Do not persist this lifecycle flag as a Cassandra column.
    @Transient
    private boolean newEntity;

    @PersistenceCreator
    public Note(UUID id, String title, Instant createdAt) {
        // Constructor for materialization from Cassandra.
        this.id = id;
        this.title = title;
        this.createdAt = createdAt;
        this.newEntity = false;
    }

    private Note(
            UUID id, String title, Instant createdAt,
            boolean newEntity) {
        this.id = id;
        this.title = title;
        this.createdAt = createdAt;
        this.newEntity = newEntity;
    }

    public static Note createNew(UUID id, String title) {
        if (id == null || title == null || title.isBlank()) {
            throw new IllegalArgumentException(
                "id and title are required"
            );
        }

        return new Note(id, title, null, true);
    }

    @Override
    public UUID getId() {
        return id;
    }

    @Override
    public boolean isNew() {
        return newEntity;
    }

    public String getTitle() {
        return title;
    }

    public Instant getCreatedAt() {
        return createdAt;
    }

    public void markPersisted() {
        newEntity = false;
    }
}
```

**Read carefully:**

1. `Persistable<UUID>` provides `getId()` and `isNew()`.
2. `@Transient` is the **Spring Data** annotation excluding `newEntity` from Cassandra mapping—it is not a schema column.
3. `createNew(...)` creates an object with the flag `true` even though `id` is already non-null.
4. `@PersistenceCreator` marks the constructor the framework uses when hydrating rows from Cassandra; materialized objects carry `false`.
5. `markPersisted()` is an **application-supplied helper**, not an automatic Cassandra lifecycle hook.
6. `createdAt` here is a regular column. If auditing is needed, you can add `@CreatedDate` and enable auditing, though you must test how materialization works with immutable constructors and framework-populated fields.
7. Before using in production, test that **Spring Data actually selects your persistence constructor**. A misconfigured constructor/property mapping can break entity loading; do not treat this example as a blanket guarantee for every custom converter.

### 8.3. Repository for Persistable

```java
package com.example.notes.repository;

import java.util.UUID;

import org.springframework.data.cassandra.repository.CassandraRepository;
import com.example.notes.domain.Note;

public interface NoteRepository
        extends CassandraRepository<Note, UUID> {
}
```

Illustrative service:

```java
Note fresh = Note.createNew(UUID.randomUUID(), "First note");

Note saved = repository.save(fresh);

// Mark persisted only after save completes successfully.
// If Spring Data returns a different instance, operate on the returned instance.
saved.markPersisted();

Note reloaded = repository.findById(saved.getId())
    .orElseThrow();

assert !reloaded.isNew();
```

`markPersisted()` is not a repository method; it is an entity-design responsibility when choosing a lifecycle flag. If a save **times out**, never mark it persisted as if it succeeded—check state and retry per business rules.

If the entity is copied via builders, JSON deserialization, or DTO mappers, ensure the newness flag does not accidentally reset to `true`. **Never allow HTTP clients to submit `isNew`** to directly steer persistence branches.

## 9. Persistable Pitfalls: How ID and isNew() Affect Mapping

### 9.1. isNew Is Transient State, Not Business Data

The `newEntity` flag tracks **in-app object lifecycle**, not a Cassandra cell. If accidentally persisted:

- Reloaded objects may always carry `newEntity=true` from initial creation.
- Repositories will keep treating existing rows as new.
- Auditing may overwrite `created_at` repeatedly or pick unexpected lifecycle branches.
- Copies/serializations may propagate stale flags.

Always annotate with `@Transient` or configure property access cleanly, and verify the actual schema and generated statements.

### 9.2. Persistable's getId() Is Not Always Auto-Mapped as Guessed

If the `id` property does not align with the actual primary key, the framework may pick the wrong mapping—especially when `getId()` and an `id` field appear alongside other mapped properties. The example uses `@PrimaryKey("note_id")` explicitly to avoid guessing from the name `id`.

With composite keys, consider a dedicated `@PrimaryKeyClass`/ID type or Spring Data Cassandra's `MapId`. Verify `getId()` returns the **entire ID**, not merely part of the partition key.

### 9.3. Spring Data @Transient vs. Java's transient Keyword

`@Transient` is a mapping signal. Java's `transient` keyword primarily governs serialization; different mapping frameworks handle combinations differently. In Spring Data examples, place `@Transient` explicitly so intent is unambiguous.

### 9.4. Immutable Entities and the Instance Returned by save()

If an object is designed to be strictly immutable, a mutating `markPersisted()` does not fit. Use a copy method returning a new instance with `newEntity=false` while preserving version/auditing fields. Remember Spring Data can return a **new instance** from `save` when using immutable properties or withers.

Whether mutable or immutable, **never discard the entity returned by `repository.save(...)`**: it may contain newly populated version or auditing fields.

## 10. Choosing @Version or Persistable in Practice?

| Criterion | `@Version` | `Persistable.isNew()` |
| --- | --- | --- |
| Needs to classify pre-assigned IDs | Yes, via version state. | Yes, via application flag/logic. |
| Needs optimistic locking on updates | Direct approach via Spring Data Cassandra version-aware mechanics. | **Provides no CAS/versioning**; indicates only new vs. existing. |
| Entity has a version column in Cassandra | Yes. | Not required. |
| Manual state maintenance | Less, when framework manages version. | More: flags across create/save/load/copy. |
| Legacy data with null version | Requires migration or custom policy. | Can use custom newness, yet still must avoid bad writes. |
| High write throughput | LWT optimistic locking adds overhead. | Newness adds no LWT by itself; performance depends on write path. |
| Direct CQL writers present | Direct writers can bypass version-aware locking. | Direct writers also bypass `isNew` and auditing. |
| Create/modify auditing | Version-based newness helps branch cleanly. | Branches via `isNew` when used. |
| Primary risks | Competing versions/timestamps, migrations, LWT overhead. | Wrong state flags, flag leakage, duplicate IDs, broken auditing. |

### Selection Guidelines

- **Need to reject stale updates:** prefer supported `@Version`/LWT models with conflict tests.
- **Need only to recognize new objects with pre-assigned IDs:** `Persistable` makes sense when lifecycle flags are tightly managed.
- **No need to distinguish create vs. edit in idempotent writes:** intentional upserts work, provided auditing and duplicate semantics are understood.
- **Need to prevent duplicate creation by key:** use conditional create-if-absent writes; `isNew()==true` does not replace `IF NOT EXISTS`.
- **Need full edit history:** design a separate immutable audit/event table. `@CreatedDate` and `@LastModifiedDate` are merely current-row metadata.

## 11. Do Not Mechanically Combine @Version and Persistable

Both mechanisms can coexist on one entity, yet easily contradict each other:

```text
id       = assigned UUID
version  = null
isNew()  = false

Meaning per @Version:    object looks unsaved
Meaning per Persistable: object claims it is already saved
```

If the framework checks `Persistable` for newness, the persistence branch can diverge from what someone reading `version == null` expects. Conversely:

```text
id       = assigned UUID
version  = 9
isNew()  = true
```

An object carrying a saved version claims to be new. This confuses create vs. update, LWT conditions, and auditing.

**Recommendation:** choose **one source of truth for newness** and integration-test it. If legacy migration forces combining them temporarily, document how `isNew` is computed, when flags flip, and test insert, update, stale entity, delete, and readback.

**Never treat `@CreatedDate != null` as proof the entity is saved.** Timestamps can be set in-app beforehand or populated by callbacks on an object whose write failed. `CreatedDate` is audit metadata, not a `SELECT` confirming row existence.

## 12. Auditing: Why Does Newness Affect created_at and modified_at?

### 12.1. Enabling Spring Data Cassandra Auditing

In a Spring Boot app using Spring Data Cassandra, enable auditing for mapped entities:

```java
package com.example.preferences.config;

import org.springframework.context.annotation.Configuration;
import org.springframework.data.cassandra.config.EnableCassandraAuditing;

@Configuration
@EnableCassandraAuditing
public class CassandraAuditingConfig {
}
```

`@CreatedDate` and `@LastModifiedDate` on `AccountPreferences` in section 5 are managed by Spring Data once callbacks/auditing infrastructure are properly enabled.

If the application also tracks who created or modified records, add:

```java
import org.springframework.data.annotation.CreatedBy;
import org.springframework.data.annotation.LastModifiedBy;

// On the entity, paired with matching CQL columns:
@CreatedBy
private String createdBy;

@LastModifiedBy
private String modifiedBy;
```

along with an `AuditorAware<T>` bean per Spring Data conventions:

```java
package com.example.preferences.config;

import java.util.Optional;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.domain.AuditorAware;

@Configuration
public class AuditorProviderConfig {

    @Bean
    AuditorAware<String> auditorAware() {
        return () -> Optional.of("system-job");
    }
}
```

`"system-job"` is strictly a **fixed batch-job example**. For user requests, resolve the actor from an authenticated security context rather than trusting raw tenant/user IDs from input. For WebFlux/reactive stacks, check auditing and reactive propagation in your Spring Data Cassandra version; never copy MVC `ThreadLocal` code straight into completion callbacks uncontrolled.

### 12.2. Where Does Auditing Check "Newness"?

Conceptually:

- When an entity is considered **new**, auditing can populate `created_at` and—depending on configuration—modification timestamps as well.
- When an entity is considered **existing**, auditing updates `modified_at` per supported rules and configuration.
- Audit field population runs inside the Spring Data pipeline and can behave differently with immutable entities, custom callbacks, or specific write paths.

```mermaid
flowchart TD
    A["App calls save(entity)"] --> B["Spring Data detects newness"]
    B -->|"New"| C["Auditing initializes<br/>CreatedDate/CreatedBy"]
    B -->|"Existing"| D["Auditing updates<br/>LastModifiedDate/LastModifiedBy"]
    C --> E["Mapping and persistence operation"]
    D --> E
    E --> F{"CQL succeeded?"}
    F -->|"Yes"| G["Use returned entity / readback"]
    F -->|"No"| H["Do not treat in-RAM audit<br/>timestamps as proof of save"]
```

This diagram highlights that **newness drives lifecycle callbacks**, without dictating exact ordering across every API/version.

### 12.3. Audit Fields Do Not Prove Replica Write Times

| Timestamp | Source | Meaning |
| --- | --- | --- |
| `@CreatedDate` | App clock / auditing | When the framework recorded creation per newness. |
| `@LastModifiedDate` | App clock / auditing | When the framework recorded modification. |
| `WRITETIME(column)` | Cassandra cell write timestamp | Mutation metadata for reconciliation; not business creation date. |
| `Instant.now()` in service | Process clock | Can differ from replica clocks, timezones, and actual commit instant. |

An application with clock skew or retried writes can record auditing timestamps different from when replicas acknowledged the data. **CQL write timestamps, CQL `timestamp` columns, and auditing timestamps are three separate concepts.**

### 12.4. Broken Newness Causes Broken Auditing

If an entity has a pre-assigned ID yet Spring Data deems it existing, `@CreatedDate` may **never populate along the creation branch**. Conversely, if `Persistable.isNew()` stays true after saving, a later save may re-enter the creation branch and overwrite metadata meant to be written once.

Never "fix" this by assigning `createdAt = Instant.now()` on every save. **Fix the newness strategy first**, then verify auditing via both the saved entity and real reads from Cassandra.

## 13. Auditing Does Not Replace Change History

Two columns `created_at` and `modified_at` show only **current-row metadata** per application convention. If you must answer:

- Who changed `theme` from `light` to `dark`?
- Which versions were edited after creation?
- What payload did the 10:05 request submit?
- Was an edit rejected due to a version conflict?
- Did batch jobs write directly while bypassing auditing?

two timestamp columns are **not enough**.

A dedicated audit event table can be modeled around queries:

```sql
CREATE TABLE IF NOT EXISTS learning.preference_changes_by_account_day (
    account_id uuid,
    event_day date,
    occurred_at timestamp,
    change_id uuid,
    actor_id text,
    operation text,
    version_before bigint,
    version_after bigint,
    PRIMARY KEY (
        (account_id, event_day),
        occurred_at,
        change_id
    )
) WITH CLUSTERING ORDER BY (
    occurred_at DESC,
    change_id ASC
);
```

This table answers **change history for an account on a given day** without replacing the state table `preferences_by_account`. `change_id` disambiguates events sharing the same timestamp.

**Critical note:** updating preferences and writing an audit event across two tables/partitions **does not form an ACID transaction** just because both operations happen in one Java method. Even a `LOGGED BATCH` lacks RDBMS cross-partition transactional isolation.

When change history is legally or operationally critical, design **idempotency, outbox/event sourcing, and recovery/reconciliation** to repair partial failures. Audit callbacks alone never guarantee durable event histories across every writer.

## 14. Integration Test: Verifying @Version Detects Pre-Assigned IDs

### 14.1. Testing Creation with Null Version

Assuming the integration environment has the keyspace/table from section 4 and working auditing config:

```java
package com.example.preferences;

import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

import com.example.preferences.domain.AccountPreferences;
import com.example.preferences.repository.AccountPreferencesRepository;

import static org.junit.jupiter.api.Assertions.*;

@SpringBootTest
class AccountPreferencesLifecycleIT {

    @Autowired
    AccountPreferencesRepository repository;

    @Test
    void assignedIdWithNullVersionIsInsertedAsNew() {
        UUID id = UUID.randomUUID();
        AccountPreferences draft =
            new AccountPreferences(id, "light", "vi");

        assertNotNull(draft.getAccountId());
        assertNull(draft.getVersion());

        AccountPreferences saved = repository.save(draft);
        AccountPreferences stored =
            repository.findById(id).orElseThrow();

        assertNotNull(saved.getVersion());
        assertNotNull(stored.getVersion());
        assertEquals("light", stored.getTheme());
        assertEquals("vi", stored.getLanguageCode());

        // With auditing enabled and mapping aligned:
        assertNotNull(stored.getCreatedAt());
    }
}
```

Key takeaway: the test creates a **random ID**, yet never treat `repository.existsById` as proof of safe create-if-absent under concurrency. Test ID collisions explicitly too.

### 14.2. Testing Stale-Version Rejection

```java
import java.util.UUID;

import org.springframework.dao.OptimisticLockingFailureException;

import static org.junit.jupiter.api.Assertions.*;

@Test
void staleCopyMustNotOverwriteNewerVersion() {
    UUID id = UUID.randomUUID();
    repository.save(
        new AccountPreferences(id, "light", "vi")
    );

    AccountPreferences editorA =
        repository.findById(id).orElseThrow();

    AccountPreferences editorB =
        repository.findById(id).orElseThrow();

    assertEquals(
        editorA.getVersion(), editorB.getVersion()
    );

    editorA.changeTheme("dark");
    AccountPreferences afterA = repository.save(editorA);

    editorB.changeTheme("system");

    assertThrows(
        OptimisticLockingFailureException.class,
        () -> repository.save(editorB)
    );

    AccountPreferences finalState =
        repository.findById(id).orElseThrow();

    assertEquals("dark", finalState.getTheme());
    assertEquals(
        afterA.getVersion(), finalState.getVersion()
    );
}
```

In real suites, both test methods can live in the `@SpringBootTest` class above using the injected repository. The second snippet omits boilerplate imports/class wrapper to focus on the stale-entity scenario.

**Testing with two snapshots** is far more valuable than mocking a failure. Real Cassandra must prove the second update does not overwrite the first.

### 14.3. Do Not Assume Every API Throws the Same Exception

`OptimisticLockingFailureException` is Spring's API-level signal on version-aware paths. When executing raw CQL via `CqlSession`:

```java
Row applied = session.execute(conditionalStatement).one();
boolean ok = applied != null
    && applied.getBoolean("[applied]");
```

The Java Driver returns `[applied]` rather than understanding Spring's `@Version` annotation. Translating `false` into a conflict is the adapter/service's job, and timeouts must be handled separately.

## 15. Integration Test: Verifying Persistable.isNew() Is Not Left Stale

### 15.1. Creating a New Object with a UUID Before Saving

```java
package com.example.notes;

import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

import com.example.notes.domain.Note;
import com.example.notes.repository.NoteRepository;

import static org.junit.jupiter.api.Assertions.*;

@SpringBootTest
class NotePersistableIT {

    @Autowired
    NoteRepository repository;

    @Test
    void factoryAndMaterializationHaveDifferentNewness() {
        Note fresh = Note.createNew(
            UUID.randomUUID(), "Test document"
        );

        assertNotNull(fresh.getId());
        assertTrue(fresh.isNew());

        Note saved = repository.save(fresh);
        saved.markPersisted();

        assertFalse(saved.isNew());

        Note loaded = repository.findById(saved.getId())
            .orElseThrow();

        assertFalse(loaded.isNew());
        assertEquals("Test document", loaded.getTitle());
    }
}
```

Tests must run against real Cassandra with real entity mapping. If the framework fails to hydrate the object via the `@PersistenceCreator` constructor as expected, `loaded.isNew()` exposes the mismatch immediately.

### 15.2. Duplicate-ID Test Cannot Rely Only on isNew

```java
UUID duplicateId = UUID.randomUUID();

Note first = Note.createNew(duplicateId, "Version A");
Note savedFirst = repository.save(first);
savedFirst.markPersisted();

Note second = Note.createNew(duplicateId, "Version B");

assertTrue(second.isNew());

// DO NOT write:
// assertThrows(DuplicateKeyException.class,
//              () -> repository.save(second));
//
// With unconditional Cassandra upserts, you cannot rely on
// newness to expect SQL-like duplicate key exceptions.
```

This is a **conceptual sanity check**: `second.isNew() == true`, yet Cassandra may already hold a row with the same ID. If the business requires rejecting duplicate creations, use `INSERT IF NOT EXISTS` APIs and inspect `[applied]` rather than expecting `Persistable` alone to enforce uniqueness.

### 15.3. Testing Saving Twice in the Same Request

A common bug:

```java
Note note = Note.createNew(id, "A");
repository.save(note);
repository.save(note);
```

If the app fails to flip `isNew()` after the first save, the second call may still be treated as **create**. With unconditional writes, no obvious error may occur, yet auditing and persistence branches diverge from expectations.

Prefer:

```java
Note saved = repository.save(
    Note.createNew(id, "A")
);
saved.markPersisted();

// Subsequent steps use the saved/reloaded state.
```

**Resilience on failure:** flip the flag only after confirmed success per contract; on uncertain timeouts, rely on readback/reconciliation rather than treating a Java object as database truth.

## 16. Update APIs: Client expectedVersion Differs from Freshly Read Service Version

This is a major trap once `@Version` is adopted.

A user opens a form when the entity is at version `5`. Another user updates it to version `6`. The first user submits the old form, and the service writes:

```java
// Anti-pattern: ignores the version the client actually saw.
AccountPreferences latest = repository.findById(id)
    .orElseThrow();

latest.changeTheme(requestedTheme);
repository.save(latest);
```

If no writer intervenes between `findById` and `save`, this update succeeds at version `6`. At the CAS level, the object wasn't stale; **at the user-intent level**, the request was based on snapshot version `5` and silently overwrote version `6`'s change.

### 16.1. Preserving expectedVersion from the Client

A request DTO:

```java
package com.example.preferences.api;

public record ChangeThemeCommand(
    String theme,
    Long expectedVersion
) {
}
```

The service must:

1. Authorize the caller for the account/tenant.
2. Load the entity by exact primary key.
3. Compare the client's `expectedVersion` with the loaded version; reject with conflict if they differ.
4. Apply the business mutation.
5. Call version-aware `repository.save(...)` so Cassandra re-checks at write time (guarding against races between steps 3 and 5).
6. Return the new entity/version to the client; never increment versions manually.

Example:

```java
package com.example.preferences.service;

import java.util.Objects;
import java.util.UUID;

import org.springframework.dao.OptimisticLockingFailureException;
import org.springframework.stereotype.Service;

import com.example.preferences.domain.AccountPreferences;
import com.example.preferences.repository.AccountPreferencesRepository;

@Service
public class PreferencesService {

    private final AccountPreferencesRepository repository;

    public PreferencesService(
            AccountPreferencesRepository repository) {
        this.repository = repository;
    }

    public AccountPreferences changeTheme(
            UUID accountId,
            String desiredTheme,
            Long expectedVersion) {

        if (accountId == null || expectedVersion == null
                || desiredTheme == null || desiredTheme.isBlank()) {
            throw new IllegalArgumentException(
                "Missing id, version, or theme"
            );
        }

        AccountPreferences current =
            repository.findById(accountId).orElseThrow();

        if (!Objects.equals(
                current.getVersion(), expectedVersion)) {
            throw new OptimisticLockingFailureException(
                "Data has changed, reload required"
            );
        }

        current.changeTheme(desiredTheme);

        // Database-level version check is still needed:
        // another writer can interleave between read and save.
        return repository.save(current);
    }
}
```

**Crucial:** never skip authorization. `accountId`/`expectedVersion` are untrusted inputs; knowing an ID and version does not grant permission to edit someone else's account.

### 16.2. Mapping HTTP Conflicts

An API carrying `expectedVersion` in its body typically returns `409 Conflict` on stale versions. When using HTTP conditional requests with `If-Match`, `412 Precondition Failed` is standard when the precondition fails.

Never catch `OptimisticLockingFailureException` and auto-retry by loading the newest version, slapping the old `theme` onto it, and saving immediately: that simply **reintroduces lost updates at the business layer**.

## 17. Reactive and @Async: Entity Lifecycle Still Matters

### 17.1. Reactive Repositories

In reactive stacks, a repository can be declared as:

```java
package com.example.preferences.reactive;

import java.util.UUID;

import org.springframework.data.cassandra.repository.ReactiveCassandraRepository;
import com.example.preferences.domain.AccountPreferences;

public interface ReactivePreferencesRepository
        extends ReactiveCassandraRepository<AccountPreferences, UUID> {
}
```

Publisher pipeline:

```java
Mono<AccountPreferences> saved =
    reactiveRepository.save(entity);
```

`Mono` is a publisher; never conclude the entity is saved merely because `saved` exists. Subscribe/compose and process the **successful** result:

```java
return reactiveRepository.save(entity)
    .flatMap(stored ->
        reactiveRepository.findById(
            stored.getAccountId()
        )
    );
```

Notes:

- Distinguish **an entity constructed before subscription** from an operation that executed successfully.
- Never call `.block()` on a WebFlux event-loop thread to force completion.
- If tracking user auditors reactively, use version-appropriate reactive auditing/context propagation rather than `ThreadLocal`.
- `@Version`/`Persistable` remain newness/lifecycle concerns; reactive execution does not turn version checks into multi-partition transactions.
- On write timeouts, DB state is uncertain; never flip lifecycle flags merely because a publisher was constructed.

### 17.2. @Async Only Moves Execution

A method:

```java
@Async("blockingCassandraExecutor")
public CompletableFuture<AccountPreferences> saveInWorker(
        AccountPreferences entity) {

    AccountPreferences saved = repository.save(entity);
    return CompletableFuture.completedFuture(saved);
}
```

runs the **blocking repository** on a worker thread when invoked through a Spring proxy. Running on another thread does not make `isNew()` safer and creates no transactions. If two tasks share the same mutable entity, lifecycle flags and versions can race right inside the JVM.

**Recommendation:** avoid sharing mutable entity instances across requests or concurrent tasks. Use immutable DTOs, load fresh state on updates, and rely on CAS/`expectedVersion` at the persistence boundary.

## 18. Migration: Adding @Version to a Table with Existing Data

Switching from an unversioned entity to `@Version Long` is a **persistence lifecycle change**, not merely adding a column.

Suppose an existing table:

```sql
CREATE TABLE learning.old_preferences_by_account (
    account_id uuid PRIMARY KEY,
    theme text
);
```

already contains rows. After schema migration:

```sql
ALTER TABLE learning.old_preferences_by_account
ADD version bigint;
```

legacy rows have `version = null` until backfilled. A Spring entity with `@Version` may treat those rows as **new** despite existing IDs. On save, the create-if-absent path may fail or behave unexpectedly.

### 18.1. Required Rollout Steps

1. **Read your Spring Data version's contract** (initial version value, CAS create/update, callback order).
2. Inventory **every writer**: repositories, templates, `@Query UPDATE`, direct CQL, backfill jobs.
3. Plan adding the version column across all affected tables/rows; never rely on `ALTER TABLE` to populate legacy rows automatically.
4. Backfill versions cleanly by **full primary key**, watching write timestamps and concurrent updates.
5. Plan compatibility between old and new writers: an old writer that does not bump version can **break optimistic locking** for new writers.
6. Test key collisions, null versions, stale updates, create-if-absent, deletes, and rollbacks.
7. Monitor conflict rates, LWT latency, unavailable/timeouts, and missed rows.
8. Enable full version-aware write policies across all paths only once migration stabilizes.

An unconditional backfill statement:

```sql
-- Lab single-row illustration only; production requires a runbook.
UPDATE learning.old_preferences_by_account
SET version = 1
WHERE account_id = 11111111-1111-1111-1111-111111111111;
```

must not run blindly against live data with concurrent version-aware writers. You may need **conditional `IF version = null` updates** if your CQL version and schema/conditions support those semantics, or a controlled writer-cutover/maintenance window. Always test on real Cassandra.

### 18.2. @Version Does Not Guard Against Legacy Writers

If writer A uses `@Version` conditionally while writer B still runs:

```sql
UPDATE learning.preferences_by_account
SET theme = 'legacy'
WHERE account_id = 11111111-1111-1111-1111-111111111111;
```

writer B can overwrite `theme` **without advancing `version`**. Another writer A can then save against the stale version (which still matches), causing a lost update. This proves optimistic locking is a **contract across all writers**, not a magic property of one Java annotation.

## 19. TTL, Deletes, and Consistency Can Affect Newness

### 19.1. Version Expires via TTL Before Other Data

In Cassandra, TTL applies per written cell; a single-column update can carry a different TTL from remaining columns. If `version` expires before `theme`, the row still holds business data while `version` becomes `null`.

This destabilizes newness detection and optimistic locking. Avoid retention policies where `version` vanishes independently of the fields it protects.

### 19.2. Delete Followed by Saving a Stale Snapshot

A Java snapshot loaded while the row existed holds version `N`. Another actor deletes the row. The stale snapshot calls `save`:

- On a version-aware path, conditional `IF version = N` no longer matches.
- On an unconditional upsert path, `UPDATE` may resurrect data under that key.

If an API means "update-only," enforce **matching conditions** rather than calling unversioned `repository.save` blindly. If recreation is permitted by business rules, define an explicit create command handling history, IDs, and versions.

### 19.3. Consistency Levels Are Not Entity Detection

With RF=3 in one DC, `LOCAL_QUORUM` reads and writes typically involve two replicas. Quorum CL pairs help establish read-after-write guarantees across healthy replicas, yet they:

- Do not make `Persistable.isNew()` query Cassandra before returning a boolean.
- Do not turn a plain `INSERT` into `IF NOT EXISTS`.
- Do not replace LWT when preventing version races.
- Do not fix timestamp/mutation races from other writers.
- Do not make auditing apply automatically to direct driver CQL.

Choose CL/serial CL based on real topology and durability needs; never try to solve newness issues by cranking up consistency levels.

## 20. Common Errors and Diagnostics

| Symptom | Possible Cause | Where to Check |
| --- | --- | --- |
| Entity with pre-assigned UUID treated as existing | No `@Version` or `Persistable`; ID-based detection used. | Check metadata/entity information; test initial save. |
| `@CreatedDate` not set on creation | Detected as existing; auditing disabled or write path bypassed. | Check annotations/config, saved entity, CQL readback. |
| `@Version` is null despite existing row | Legacy data, wrong field mapping, TTL/partial write. | Schema/row migration, driver SELECT, version column. |
| New entity save collides on ID and conflicts | Version-aware create-if-absent or creation condition failed. | Verify key/duplicate vs. network error. |
| Stale update throws `OptimisticLockingFailureException` | Another writer bumped version, or row deleted/condition unmet. | Read current version; verify operation and business conflict. |
| No conflict despite stale UI form | Service loaded latest version and ignored client's `expectedVersion`. | Enforce version/`If-Match` in the API. |
| `Persistable` stays `isNew=true` after load | Flag not reset or constructor/callback broken. | Inspect `@Transient`, `@PersistenceCreator`, integration tests. |
| Second save still takes create path | Failed to flip `Persistable` flag after save or reused stale object. | Use saved/reloaded instance; manage lifecycle tightly. |
| ID collision with `Persistable` throws no error | Unconditional CQL insert/upsert. | Use `IF NOT EXISTS` when create-only is required. |
| Auditing timestamps behave unexpectedly | Wrong `isNew`, full-entity save, bypassed writer, or clock skew. | Trace callbacks, write paths, metadata, and timezone. |
| LWT timeout treated as "duplicate" | Conflating timeout with `[applied]=false`. | Classify errors; readback/recovery. |
| `@Version` present yet manual CQL overwrites | Direct CQL omits version guard. | Inventory all writers and enforce CAS policy. |
| Object version manually incremented before save | Service edits version itself. | Remove manual increment; let persistence manage it. |
| Reactive publisher built yet nothing saved | Never subscribed/composed publisher. | Test completion/errors and post-execution lifecycle state. |
| Composite ID checks only one field | Broken `MapId`/`@PrimaryKeyClass` mapping. | Verify full primary key and key-scoped SELECT. |
| Version vanishes due to TTL | Inconsistent retention policies. | Inspect per-column TTLs and write paths. |
| Create/edit lacks separate audit events | Only current created/modified fields stored. | Design audit history with recovery/outbox if needed. |

### Isolation Flowchart

```mermaid
flowchart TD
    A["Abnormal save(entity)"] --> B{"Entity implements Persistable?"}
    B -->|"Yes"| C["Inspect isNew() and @Transient"]
    B -->|"No"| D{"Has @Version?"}
    D -->|"Yes"| E["Inspect null/0 and actual version"]
    D -->|"No"| F["Inspect ID and default newness"]
    C --> G["Compare state before save / after load"]
    E --> G
    F --> G
    G --> H{"Does CQL use IF... condition?"}
    H -->|"Yes"| I["Distinguish [applied]=false<br/>from timeout/unknown outcome"]
    H -->|"No"| J["Evaluate upsert/overwrite<br/>and audit callbacks"]
    I --> K["Integration test + writer inventory"]
    J --> K
```

Inspect all four: **object state before save**, **actual CQL/query sent**, **Cassandra result**, and **post-save auditing metadata**. Never judge solely from one debugger flag and declare data saved.

## 21. Step-by-Step Exercises

### Exercise 1 — Predicting Newness

For each case, predict newness and explain why:

1. Unversioned entity, null ID.
2. Unversioned entity, newly generated UUID ID.
3. `@Version Long` entity, non-null ID, null version.
4. `@Version Long` entity, non-null ID, version 7.
5. `@Version long` entity, version 0.
6. `Persistable` entity returning `true` while ID is already populated.
7. `Persistable` entity returning `false` while ID is still null (contract violation).

Clarify why **Spring Data's classification** does not guarantee whether Cassandra actually holds a row.

### Exercise 2 — Testing @Version with Pre-Assigned UUIDs

Create `preferences_by_account` and `AccountPreferences`:

1. Instantiate an object with non-null UUID and null version.
2. Save and read back; inspect `version` and `created_at`.
3. Load two snapshots A and B.
4. Save A, then save stale B.
5. Confirm the conflict and verify final data was not overwritten by B.
6. Try an unconditional direct CQL write; explain why `@Version` did not protect against that writer.

### Exercise 3 — Writing a Persistable Factory/Constructor

Build `Note.createNew(...)` and its repository:

1. Assert the factory creates `isNew=true`.
2. Save successfully and update the persisted flag.
3. Load from Cassandra and assert `isNew=false`.
4. Clone/serialize and deserialize the entity; verify the flag is not wrongly reset.
5. Insert a duplicate ID and observe behavior, distinguishing newness from uniqueness.

### Exercise 4 — Auditing on the Wrong Branch

Create an entity with a pre-assigned ID and neither `@Version` nor `Persistable`, with auditing enabled. Observe `created_at`/`modified_at` under your mapping. Add `@Version` or `Persistable` properly and compare via integration tests.

Never assume `created_at` always populates on `INSERT`: inspect the actual **Spring Data auditing pipeline** for your operation.

### Exercise 5 — Migrating Legacy Null Versions

Simulate an existing table that recently gained a `version` column:

1. Verify `SELECT` returns null versions.
2. Attempt saving via `@Version Long` in a lab environment.
3. Record the create/update branch taken and any exceptions.
4. Design a version backfill with concurrency controls.
5. Run an old writer concurrently and explain why all write paths must align.

### Exercise 6 — expectedVersion API

Create a DTO containing `expectedVersion`:

- Submit matching version and save successfully.
- Submit stale version and receive a conflict.
- Omit version and fail validation.
- Issue two concurrent requests with the same version; confirm only one conditional update succeeds.
- Verify callers lacking account permission are rejected before writing.

### Exercise 7 — TTL and Lifecycle

Assign different TTLs to `version` and `theme` on a test table, then observe row state after `version` expires before `theme`. Explain why that model breaks optimistic locking, and propose unified retention or lifecycle-separated tables.

### Summary Test Matrix

| Case | What to Prove |
| --- | --- |
| Null ID, unversioned | Classified as new via default ID detection. |
| Pre-assigned UUID, unversioned | Typically classified as existing even if row is unwritten. |
| Pre-assigned UUID, `@Version Long=null` | Newness driven by version rather than ID. |
| Stale version | Rejected by supported version-aware path. |
| ID collision on version-aware create | Does not silently overwrite if create-if-absent is used. |
| `Persistable.isNew=true` with populated ID | Newness controlled by application state. |
| `Persistable` after readback | `isNew=false` per lifecycle design. |
| `Persistable` saved twice | Flag does not remain `true` after success. |
| `@Transient` on lifecycle flag | Flag is not written as a CQL column. |
| `@CreatedDate` with auditing | Creation timestamp marked accurately per config. |
| Direct CQL write | Receives neither auto-auditing nor repository version guard. |
| Legacy null version | Requires migration; do not assume legacy rows are genuinely new. |
| Timeout after save | Do not assert whether commit occurred or rolled back. |
| HTTP request with stale version | Enforce conflict policy rather than reload-and-overwrite. |
| Composite primary key | `getId`/`MapId`/mapping covers full key. |
| Separate TTL on version | Test exposes locking/lifecycle breakage. |
| Multi-DC | RF/CL/LWT serial scope matches topology; does not govern newness. |
| Reactive save | Truly subscribe/compose; process result/error before mutating state. |

## 22. Code Review and Operations Checklist

- [ ] Distinguished **non-null ID**, **Spring Data newness**, and **row existence in Cassandra**.
- [ ] For pre-assigned IDs, chose `@Version` or `Persistable` when accurate newness is needed; never assumed assigned ID means persisted.
- [ ] `@Version` imported from Spring Data using supported types/version semantics.
- [ ] Services never manually increment framework-managed versions.
- [ ] With `Persistable`, `getId()` and `isNew()` accurately track state; lifecycle flags use `@Transient`.
- [ ] Creation factory, persistence constructor, load, and save tested together.
- [ ] Mutable entities/newness flags are never shared across concurrent requests.
- [ ] For immutable entities, always use the instance **returned by `save`** with proper copy/wither patterns.
- [ ] Never mix `Persistable` and `@Version` without one documented source of truth and tests.
- [ ] Never treat `isNew=true` as a replacement for `IF NOT EXISTS` against duplicate IDs.
- [ ] Verified version-aware paths emit needed CAS/LWT and handle optimistic conflicts.
- [ ] Distinguished `[applied]=false` from uncertain timeouts or unavailable errors.
- [ ] API uses `expectedVersion`/`If-Match` when preventing edits from stale forms.
- [ ] Auditing config, `@CreatedDate`/`@LastModifiedDate` mappings, and save/readback integration tests exist.
- [ ] Created/modified timestamps are not treated as complete audit history.
- [ ] All write paths (repositories, templates, direct CQL, batch jobs) inventoried for version/auditing compliance.
- [ ] Legacy null-version data migrated before broadly enforcing optimistic locking.
- [ ] Version columns never expire via TTL sooner than the data they guard.
- [ ] Primary key matches query patterns with full partition/clustering keys, never using version as a key.
- [ ] Consistency/serial consistency and RF/DC match actual topology; newness cannot be fixed by raising CL.
- [ ] Integration tests cover assigned IDs, inserts, updates, stale versions, ID collisions, deletes, timeouts, and auditing.
- [ ] Metrics/alerts monitor conflicts, LWT timeouts, and version-bypassing writers, backed by reconciliation runbooks.
- [ ] Tenant/account authorization enforced; never trust client-supplied `isNew` or version for access control.

## 23. References and Further Reading

Cross-check against your exact Spring Data Cassandra, Spring Boot, and Apache Cassandra versions:

- [Spring Data Cassandra Reference](https://docs.spring.io/spring-data/cassandra/reference/): entity mapping, repositories, optimistic locking, auditing, lifecycle callbacks.
- [Spring Data Commons — Entity State Detection](https://docs.spring.io/spring-data/commons/reference/repositories/core-concepts.html): `Persistable` and new-entity detection strategies.
- [Spring Data Commons — Auditing](https://docs.spring.io/spring-data/commons/reference/auditing.html): `@CreatedDate`, `@LastModifiedDate`, `AuditorAware`, and auditing infrastructure.
- [Apache Cassandra CQL — Data Manipulation](https://cassandra.apache.org/doc/latest/cassandra/developing/cql/dml.html): `INSERT`/`UPDATE`, `IF NOT EXISTS`, `IF version = ...`, and `[applied]` results.
- [Apache Cassandra — Architecture](https://cassandra.apache.org/doc/latest/cassandra/architecture/overview.html): coordinator, replication, LWT, consistency, and read/write conditions.

Recommended next topics: **repository save semantics, optimistic locking/LWT, entity callbacks, auditing, CQL write timestamps, data migration**, and query-driven table design. When framework docs and observed behavior appear to disagree, record exact dependency versions, trace generated CQL in a test environment, and inspect **readback results** rather than guessing fixes.

**Conclusion:** Both `@Version` and `Persistable.isNew()` enable Spring Data Cassandra to **detect new entities** even with application-assigned IDs, yet they solve distinct needs. `@Version` pairs with optimistic locking along supported persistence paths, whereas `Persistable` delegates managing new/existing state to the entity itself. **Newness is not a row-existence check in Cassandra**, does not replace `INSERT IF NOT EXISTS` for create-only semantics, and does not protect raw CQL writes. Picking one clear strategy, testing auditing, propagating `expectedVersion` across APIs, testing stale updates, and planning migrations and timeouts are essential to reliable entity lifecycles in distributed systems.
