# Relationship Between isNew, ID, Version, and Creation Metadata

In Spring Data, an object with an ID is not necessarily already persisted, and an object freshly instantiated with `new` is not necessarily treated as new by a repository. This distinction matters especially for auditing: creation timestamp and creator must be written along the appropriate creation branch, whereas modification timestamp and modifier belong to subsequent changes.

This lesson belongs to the **Auditing** section of **Spring Data Commons**, focusing on shared abstractions for repositories, metadata, and data auditing. The goal is to understand how newness is determined, why ID or version can change that outcome, and how to apply it while respecting each storage module's capabilities. Topics such as pagination, derived queries, or projections belong to other abstractions; they do not decide whether an entity is new or existing.

## 1. Four concepts to separate clearly

Suppose an application manages notes. A note may hold these properties:

```text
id              = note identifier
version         = version for optimistic locking
createdAt       = creation timestamp
createdBy       = creator
lastModifiedAt  = last modification timestamp
lastModifiedBy  = last modifier
```

These properties answer different questions:

| Component | Question it answers | What cannot be inferred automatically |
|---|---|---|
| ID | Which key identifies the object? | That the record definitely already exists in the data store |
| Version | Which version is used to detect concurrent updates? | That this is the creation time or exact `save()` count |
| `isNew` | Under the active strategy, is the object considered new? | That an existence query was executed |
| Auditing metadata | Who created, who modified, and when? | That the new-entity detection strategy is configured correctly |

`isNew` is a **state-classification result**. It can come from entity metadata, ID/version checks, or `Persistable.isNew()`. There is no universal "new" flag kept automatically in sync by repositories for every type of data store.

Two examples clarify the difference:

- The application assigns a UUID as soon as it receives a create request. The ID is already non-null, yet no data has been saved.
- The application receives an edit request and constructs a new object via constructor. The Java object was just allocated, yet it represents an existing record.

Thus, "new in memory," "classified as new by Spring Data," and "not yet present in the database" are three assessments that can diverge.

## 2. How does default isNew relate to ID and version?

### 2.1. When no suitable version is present

Under the standard ID-inspection strategy:

- Reference-typed ID equal to `null`: considered new.
- Reference-typed ID not equal to `null`: considered not new.
- Primitive numeric ID equal to `0`: can serve as the unassigned value in Commons' default metadata strategy.

A common pitfall is that `Long` and `long` do not carry the same semantics:

```java
Long referenceId = null; // Can clearly represent an unassigned state.
Long zeroId = 0L;        // Still a non-null reference ID.
long primitiveId = 0L;   // Cannot be null; 0 can serve as the initial value.
```

Do not use an empty string, an all-zero UUID, or a dummy ID to represent "unsaved" unless a custom strategy defines that rule. Default checks do not understand the business meaning of those values.

### 2.2. When a version is recognized

Commons' default metadata strategy can prioritize the version property before the ID. When `version` is a reference type, `null` represents new state; a non-null value, including `0`, represents non-new state under this strategy.

Example:

```text
id = "NOTE-101", version = null  → may be considered new despite having an ID
id = "NOTE-101", version = 0     → not new when version is Long
id = "NOTE-101", version = 3     → not new when version is Long
```

This is why a `Long` version is helpful with application-assigned IDs: the ID provides identity up front, while `version` remains `null` until the first save.

The table below describes **Commons' default metadata strategy**, not a guarantee across all repositories:

| Recognized metadata | Value on object | Classification result |
|---|---|---|
| No version, `String` ID | `null` | New |
| No version, `String` ID | `"NOTE-101"` | Not new |
| No version, `Long` ID | `0L` | Not new because ID is non-null |
| No version, `long` ID | `0L` | New |
| `Long` version present | `null`, ID already assigned | New |
| `Long` version present | `0L`, ID already assigned | Not new |
| `long` version present | `0L` | New under this metadata strategy |
| `long` version present | Value other than `0` | Not new under this metadata strategy |

A state such as `id = null` with a non-null `Long` version usually signals inconsistent input data. When version takes precedence, do not expect a null ID to override the conclusion drawn from version.

### 2.3. Module repositories may apply different rules

Distinguish mapping infrastructure's `PersistentEntity.isNew(...)` from `EntityInformation.isNew(...)` used by a repository. They serve different layers and do not have to share the exact same implementation.

An important example is **Spring Data JPA**:

- A reference-typed version can be used to detect newness by checking for `null`.
- A primitive-typed version is unsuitable for that check in JPA because `0` can be a valid initial version.
- In that case, the JPA repository's default strategy falls back to checking the ID.

Therefore, do not take the `long version = 0` row in the Commons table and conclude that every JPA repository will call `persist`. When analyzing a bug, identify whether you are examining the mapping strategy, the repository strategy, or the auditing callback.

### 2.4. Persistable allows the domain to supply the answer

If an entity implements `Persistable<ID>`, Spring Data can delegate classification to the entity's own `isNew()`. Then an already populated ID does not necessarily cause the object to be treated as existing.

This helps with pre-assigned IDs, but brings a responsibility: the application or a module callback must flip the state properly after saving and when reading data back. An `isNew()` that permanently returns `true` breaks every branch relying on that outcome.

## 3. From newness state to creation metadata

### 3.1. Two annotation groups with different purposes

Shared auditing annotations include:

```java
@CreatedDate
@CreatedBy
@LastModifiedDate
@LastModifiedBy
```

They mark destinations for writing audit metadata, not replacements for ID and version:

- `@CreatedDate` does not turn a property into a newness indicator.
- `@CreatedBy` does not supply an identity key.
- `@LastModifiedDate` is not an optimistic-locking token.
- `@Version` does not supply the actor performing the operation.

Do not implement `isNew()` as `createdAt == null`. If an old record lacks a creation timestamp, or input omits this property, that check will misclassify an edit as a new creation.

### 3.2. IsNew-aware auditing branching

In Commons, `IsNewAwareAuditingHandler` can use entity metadata to choose the branch when `markAudited(...)` is called:

```mermaid
flowchart TD
    A[Object passed to auditing] --> B{Metadata classifies as new?}
    B -->|Yes| C[markCreated]
    B -->|No| D[markModified]
    C --> E[Write creation info]
    C --> F[Write modification info if config allows]
    D --> G[Write modification info]
```

In the creation branch, infrastructure can assign the creator and creation timestamp. Under the auditing handler's default configuration, modification info may also be assigned on creation; this behavior relates to the `modifyOnCreation` option.

In the modification branch, creation info is not automatically backfilled to compensate for input missing fields. Nor does the auditing handler query the old record to recover the original creator or creation timestamp.

Timestamps are supplied by time infrastructure such as `DateTimeProvider`. The actor is supplied by `AuditorAware<T>` or the corresponding reactive mechanism when the module uses reactive auditing. An application may successfully record timestamps while leaving the actor blank if the auditor source yields no value.

### 3.3. Not every module chooses the auditing branch via isNew

`AuditingHandler.markCreated(...)` and `markModified(...)` are two separate operations. Those two calls themselves do not re-classify the object to decide create vs. modify; the integrator invokes the appropriate method.

In JPA, `AuditingEntityListener` ties metadata population to lifecycle events such as `@PrePersist` and `@PreUpdate`. Thus:

- The repository's decision between `persist` or `merge` is one layer.
- The lifecycle event emitted by JPA is another layer.
- The auditing metadata write triggered by that event is yet another layer.

`merge` can result in creating a new entity when state calls for it; it is not strictly synonymous with a SQL `UPDATE`. Likewise, choosing the save branch does not replace primary-key checks or the data store's existence rules.

Therefore, saying "the ID is non-null, so `@CreatedDate` will never run" is an overly broad conclusion. It may explain an `isNew`-based auditing flow, but it is insufficient to describe every JPA flow.

## 4. Example: pre-assigned ID, null version

Consider a note assigned a UUID by the application upon creation. The example below uses Spring Data mapping annotations, suitable as a starting point for a module that supports those annotations and a nullable version.

```java
import java.time.Instant;
import java.util.UUID;

import org.springframework.data.annotation.CreatedBy;
import org.springframework.data.annotation.CreatedDate;
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.LastModifiedBy;
import org.springframework.data.annotation.LastModifiedDate;
import org.springframework.data.annotation.Version;

public class AuditMemo {

    @Id
    private String id;

    @Version
    private Long version;

    private String title;

    @CreatedDate
    private Instant createdAt;

    @CreatedBy
    private String createdBy;

    @LastModifiedDate
    private Instant lastModifiedAt;

    @LastModifiedBy
    private String lastModifiedBy;

    protected AuditMemo() {
        // Constructor for mapping module when needed.
    }

    public static AuditMemo draft(String title) {
        AuditMemo memo = new AuditMemo();
        memo.id = UUID.randomUUID().toString();
        memo.title = title;
        // Keep version and auditing fields null.
        return memo;
    }

    public void rename(String title) {
        this.title = title;
    }

    public String getId() {
        return id;
    }

    public Long getVersion() {
        return version;
    }

    public String getTitle() {
        return title;
    }

    public Instant getCreatedAt() {
        return createdAt;
    }

    public String getCreatedBy() {
        return createdBy;
    }

    public Instant getLastModifiedAt() {
        return lastModifiedAt;
    }

    public String getLastModifiedBy() {
        return lastModifiedBy;
    }
}
```

Repository using the shared CRUD abstraction:

```java
import org.springframework.data.repository.CrudRepository;

public interface AuditMemoRepository
        extends CrudRepository<AuditMemo, String> {
}
```

The usage snippet below is the business-logic body once the repository and auditing are configured:

```java
AuditMemo draft = AuditMemo.draft("Learn Spring Data auditing");
AuditMemo saved = repository.save(draft);

AuditMemo existing = repository.findById(saved.getId())
        .orElseThrow(() -> new IllegalArgumentException("Note not found"));

existing.rename("Distinguishing ID, version, and isNew");
AuditMemo updated = repository.save(existing);
```

Key takeaways from the example:

1. On the first save, the ID is already populated, while `version` remains `null`. If the module uses a compatible version strategy, the object is classified as new.
2. After saving succeeds, the module may assign an initial version. The exact starting value depends on the module; do not assume every store starts at `0` or every store starts at `1`.
3. When editing, the application uses the entity loaded back with its existing ID, version, and creation info. It does not construct a metadata-less copy from only ID and title.
4. Always use the return value of `save()`. With copy-on-write mechanisms, immutable entities, or JPA `merge`, the entity reflecting the persisted state may be a different instance.

The example omits auditing enablement configuration, auditor source, or store-specific mapping. Adding annotations alone does not enable auditing. With JPA, you must use JPA mappings such as `jakarta.persistence.Id`, `jakarta.persistence.Version`, entity declarations, and listener integration; do not copy the mapping annotations above verbatim and expect JPA to recognize everything automatically.

Beyond helping detect newness, `@Version` also introduces optimistic locking requirements if the module supports it. Do not add a version solely to silence an auditing issue while ignoring its impact on concurrent updates and existing data.

## 5. Example: pre-assigned ID without version

An entity with an ID supplied by an external system might have no version:

```text
id        = "IMPORT-2026-001"
version   = no property
createdAt = null
```

If the strategy only inspects the reference ID, the object is classified as not new. In an `isNew`-based auditing flow, the result may be:

```text
markModified(...)
createdAt      remains null
lastModifiedAt is assigned
```

This does not prove the record already exists in the database. It merely reflects the rule currently used to classify the object.

Potentially suitable approaches include:

- Use a store-generated ID if the model allows it.
- Use a nullable version if the module supports it and optimistic locking is needed.
- Implement `Persistable` so the model states its newness explicitly.
- Use a module-specific create or insert API when business logic needs to express that operation explicitly.

There is no single choice valid across all stores. For instance, an explicit insert API can clearly express creation intent, yet you must verify whether auditing callbacks execute on that API.

## 6. Using Persistable and managing the new-flag lifecycle

The following illustrative skeleton shows how an entity can hold a pre-assigned ID while declaring itself new:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Transient;
import org.springframework.data.domain.Persistable;

public class AssignedKeyRecord implements Persistable<String> {

    @Id
    private final String id;

    @Transient
    private boolean newRecord = true;

    public AssignedKeyRecord(String id) {
        this.id = id;
    }

    @Override
    public String getId() {
        return id;
    }

    @Override
    @Transient
    public boolean isNew() {
        return newRecord;
    }

    public void markNotNew() {
        this.newRecord = false;
    }
}
```

This is a **state-representation skeleton**, not a complete persistence integration. A real module still needs mapping, object materialization, and appropriate callbacks. `@Transient` here is from Spring Data; JPA requires mapping configuration and `jakarta.persistence.Transient` suited to the entity's field/property access mode.

The `newRecord` flag must obey its lifecycle:

```text
Create a new domain object
    newRecord = true

Persist successfully per module lifecycle
    newRecord = false on the instance to be used going forward

Load an existing record from the store
    newRecord = false
```

Marking the flag transient only prevents it from being persisted as domain data. It does not automatically flip the flag to `false` on read. If a constructor or field initializer always sets `true`, an object freshly materialized from existing data can still be misidentified as new unless a callback or construction step adjusts it.

With JPA, a common pattern uses `@PostLoad` and `@PostPersist` callbacks to flip the flag. Those callbacks belong to JPA and are not a shared mechanism for JDBC, MongoDB, or other modules. Post-persistence callbacks also do not mean the transaction has committed; if the transaction rolls back, do not assume you can reuse the instance with its flipped flag as though the data were durably persisted.

A proper implementation must satisfy these cases:

| Scenario | Required state |
| --- | --- |
| User creates a new aggregate | `isNew()` is `true` |
| Aggregate was loaded from the store | `isNew()` is `false` |
| Save returns a different instance | The continuing instance has the right state |
| Save fails or transaction rolls back | Do not assume the object is durably persisted |
| Object reconstructed from an update DTO | Do not treat it as new merely because a constructor was called |

Do not implement `isNew()` by calling `existsById()` from inside the entity. That couples the model to the repository, adds extra queries, and still fails to eliminate the race window between the existence check and the write. Primary-key constraints and store concurrency controls remain necessary.

## 7. Proper timeline of creation metadata

Assuming the module fully supports auditing and optimistic locking, and the auditor source yields the current user:

| Point | Business state | Expected metadata state |
|---|---|---|
| T0 | Create note, not yet saved | May already have ID; nullable version remains `null`; creation timestamp may still be unpopulated |
| T1 | Execute creation branch with auditing | `createdAt`, `createdBy` assigned; modification info may also be assigned |
| T2 | Save succeeds | ID/version reflect the result returned by the module |
| T3 | Load and rename title | ID, version, and creation metadata preserved from loaded entity |
| T4 | Execute modification branch with auditing | Modification info changes; creation info preserved |

If populating modification info on creation is enabled, `createdAt` and `lastModifiedAt` being equal at T1 is expected. If disabled, modification info may remain empty after creation. Do not use that equality or emptiness as a rule to determine `isNew()`.

The instant auditing assigns metadata is also not automatically the commit instant. Callbacks may have run before the transaction later fails. When you need commit time, an immutable event log, or database-server-assigned time, design a mechanism tailored to that requirement.

## 8. Preserving creation metadata when updating from requests

A common mistake is receiving a request with only ID and new data and constructing a brand-new entity:

```java
// Pseudocode: risks losing version and creation metadata.
AuditMemo entity = mapRequestToNewEntity(request);
repository.save(entity);
```

If the request lacks `createdAt`, `createdBy`, and `version`, the constructed entity may also lack those fields. Consequences depend on mapping and module:

- A `null` version can cause an update request to be classified as a new creation.
- A present ID with a missing version can route the save into an unintended branch.
- The modification branch does not automatically query creation metadata to restore missing values.
- A full-document write mechanism can overwrite creation fields with empty values.

A clean approach for edits is to load the existing entity, update the properties the user is allowed to change, and save under the chosen concurrency strategy:

```java
AuditMemo entity = repository.findById(request.id())
        .orElseThrow(() -> new IllegalArgumentException("Note not found"));

entity.rename(request.title());
AuditMemo saved = repository.save(entity);
```

This snippet assumes the application already has a `request` DTO with matching accessors. It preserves metadata on the loaded entity; transaction boundaries and conflict handling still must match the module. If the API allows editing based on data previously read by the client, check the client-supplied version to detect stale requests rather than loading the latest version and silently ignoring business conflicts.

In JPA, you can mark the creation column `updatable = false` where mapping allows, reducing the chance of ORM-generated SQL updates overwriting it. However, that option does not restore a `null` field on the Java object and does not guard against direct SQL statements. It is an extra safeguard, not a substitute for a proper update workflow.

## 9. Failure patterns and how to trace root causes

| Symptom | Cause to check | How to address |
|---|---|---|
| New record gets `lastModifiedAt` but lacks `createdAt` | `isNew`-based flow took modification branch due to pre-assigned ID | Check nullable version, `Persistable`, or appropriate creation API |
| Edit triggers an insert or duplicate-key error | Version was lost, or `isNew()` keeps returning `true` | Preserve metadata on update; fix new-flag lifecycle |
| Reloaded and saved entity is still treated as new | Transient flag re-initialized and not flipped after read | Add module callback/materialization integration |
| Creation timestamp changes across saves | Object repeatedly hits creation branch, or app code reassigns creation field | Inspect state strategy and where creation field is written |
| Timestamps present but creator missing | Auditor source returned empty, or auditor type mismatches | Check `AuditorAware` and execution context |
| Valid ID and version, yet all audit fields stay empty | Auditing not enabled or write path bypasses callbacks | Verify configuration and the exact persistence API used |
| Two users edit, one hits a version error | Optimistic locking detected stale data | Handle conflict; do not clear version to force save |
| Using JPA, pre-assigned ID still gets creation timestamp | JPA emits creation event during persistence | Trace listeners and lifecycle; do not infer solely from ID |

For systematic diagnosis, log metadata right before saving and observe what comes back:

```text
Before save:
    What is the ID and its type?
    Is version recognized, and is it wrapper or primitive?
    Does the entity implement Persistable?
    Which strategy produced isNew?
    What values do creation/modification fields currently hold?

During save flow:
    Which operation did the repository/module choose?
    Which handler/callback/listener did auditing run through?

After save:
    What ID/version/auditing values are on the returned instance?
    Did the transaction succeed?
```

There is no need to guess from an isolated `save()` statement. What decides the outcome is the object's state and how the module integrates metadata into the write lifecycle.

## 10. Boundary between Commons and individual data stores

Spring Data Commons provides shared contracts and metadata such as `Persistable`, `PersistentEntity`, `EntityInformation`, auditing annotations, and handler infrastructure. Each concrete module decides how to wire those pieces into save operations.

| Layer | Primary responsibility | What to determine when applying |
|---|---|---|
| Domain | Key, version, audit properties, optionally `Persistable` | Which state represents creation vs. update? |
| Commons Metadata | Property discovery and state inspection | Which annotations are recognized in actual mapping? |
| Repository | Implements module CRUD contract | Which new/existing strategy does `save` use? |
| Auditing integration | Hooks metadata population into lifecycle | Is branching driven by `isNew` or distinct events? |
| Data store | Storage, constraints, and concurrency control | How are insert/update/upsert, duplicate keys, and versions enforced? |

When moving a model from JPA to another module, do not only swap the repository interface. Re-examine ID/version annotations, entity materialization, when callbacks run, optimistic locking support, and how updates preserve creation metadata.

A custom repository or direct update query also does not automatically inherit all of `save`'s auditing. If an operation goes straight to the query engine or driver and bypasses the entity lifecycle, decide where modification metadata is assigned and where version checks occur on that specific write path. Having auditing fields on the class does not guarantee every operation triggers them.

## 11. Self-check exercises

### Scenario 1: ID present, version not yet assigned

An entity uses a `String` ID and a `Long` version; ID already has a value and `version` is `null`. It does not implement `Persistable`.

**Analysis:** Under the default strategy prioritizing reference-typed version, the entity is considered new. Having a pre-assigned ID does not negate that outcome. The exact save result and auditing callback still depend on the module.

### Scenario 2: ID present, no version, creation timestamp left empty

An entity has an ID pre-assigned by an import system. The new/existing handler called `markModified`, and the record was persisted without a creation timestamp.

**Analysis:** This requires fixing how newness is represented or selecting the right write API. Blindly setting `createdAt = now()` on every `save()` corrupts creation history without addressing the misclassification cause.

### Scenario 3: Update where mapper drops version

A record currently has version `5`. An update request is mapped into an instance with the same ID but `version` set to `null`.

**Analysis:** Under a strategy prioritizing nullable version, the instance may be treated as new. Preserve or verify version per your update design while retaining creation metadata. Do not hardcode version to `0` to mask a mapping bug.

### Scenario 4: Persistable always returns true

The first save succeeds. A later read re-initializes the newness flag to `true`, and the application calls `save()` again.

**Analysis:** The transient flag is not properly integrated into the read process. Fix the flag lifecycle in the actual module. Adjusting only the creation constructor is insufficient to distinguish newly constructed objects from materialized ones.

### Scenario 5: Creation timestamp stays constant, yet concurrent updates still lose data

The application preserves `createdAt` and updates `lastModifiedAt` properly, but lacks version checking when two users edit simultaneously.

**Analysis:** Auditing records only who/when metadata. It does not replace optimistic locking, data constraints, or conflict-resolution design.

## 12. Principles to uphold during implementation

1. Determine `isNew` with a strategy suited to your model and module; never use creation date as a substitute indicator.
2. Distinguish a pre-assigned ID from proof that a record already exists.
3. Understand how wrapper versions differ from primitive versions, and never assume modules use version identically for newness detection.
4. If using `Persistable`, manage state on creation, post-persistence, read, and failed save.
5. Let auditing write the right branch while preserving creation metadata in update flows.
6. Keep the return value of `save()` and handle versions according to store capabilities.
7. Identify write paths that bypass callbacks, especially bulk updates, direct queries, and driver APIs.

The relationship to keep in mind is: **ID identifies the entity, version supports state detection and concurrency control, `isNew` classifies according to strategy, and auditing records creation/modification info along the module's lifecycle.** When these pieces align, an object with a pre-assigned ID can still be created cleanly once, while subsequent edits preserve creation history.
