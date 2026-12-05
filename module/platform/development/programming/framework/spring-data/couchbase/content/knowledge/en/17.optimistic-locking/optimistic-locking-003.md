# Detecting New vs. Existing Entities in Spring Data Couchbase

## 1. The Problem: Having an ID Does Not Mean a Document Exists

In a Spring Data Couchbase application, a Java object may already carry a document ID while **never having been written to Couchbase**. Conversely, an object newly constructed from an HTTP request may carry the exact ID of an existing document while **lacking the CAS of the stored version**.

Consider an online learning platform storing learning progress under the document ID:

```text
progress::acme::learner-17::java-101
```

Both snippets below create an object with the same ID:

```java
CourseProgressDocument first = new CourseProgressDocument(
    "progress::acme::learner-17::java-101",
    "acme", "learner-17", "java-101"
);

CourseProgressDocument second = new CourseProgressDocument(
    "progress::acme::learner-17::java-101",
    "acme", "learner-17", "java-101"
);
```

In Java, `first` and `second` are two newly allocated objects. Yet Couchbase only cares **whether a document with that ID already exists in the target collection**. You cannot infer that just from the constructor having run.

In the **Optimistic Locking** chapter, understanding how Spring Data **detects new entities** matters because it determines the write operation's path: creating via `insert`, updating via CAS-checked `replace`, or falling back to `upsert` when the model has no versioning.

**Goal:** distinguish Java object state from actual database state; master the rules for inspecting `@Id`, `@Version`, and `Persistable.isNew()`; understand the exact operation choice of `CouchbaseOperations.save(...)`; and handle pre-assigned IDs, detached entities, stale data, concurrency, transactions, and the Reactive API.

## 2. Three States That Must Be Distinguished

Do not collapse these three concepts into one:

| Concept | Question | Determined By |
| --- | --- | --- |
| **Newly instantiated object** | Was the Java object just allocated via `new` or a builder? | JVM and application code |
| **Entity considered new** | How does the persistence framework evaluate `isNew`? | Spring Data metadata, `@Id`, `@Version`, `Persistable` |
| **Document actually exists** | Is there a document with that key in this collection? | Couchbase at operation execution time |

For example:

```text
Newly instantiated Java object: Yes
Entity version=null:          Treated as having no saved CAS
ID="progress::acme::...":     Already has a document key string
This document key in DB:      May or may not exist
```

A crucial point: **new-entity detection is not an existence query**. The `isNew` state is derived from information on the entity and the mapping strategy; it does not automatically call `existsById(...)` to check Couchbase.

Therefore, the following can happen:

- An entity **is considered new**, yet the ID is already occupied by another document: `insert` fails due to a duplicate key.
- An entity **is considered existing**, yet the document was deleted or hit its TTL: `replace` fails because the document is not found.
- An entity has no version property, and `save` outside a transaction chooses `upsert`: a document may be created or overwritten without detecting a lost update.

**The authoritative source of truth for existence is the KV operation at execution time**, not a flag inside the object or a prior `existsById` check.

## 3. How Does Spring Data Detect New Entities?

Spring Data Commons provides entity state detection strategies used by Spring Data modules depending on their design. The common rules are:

1. **Inspect `@Version` if declared on the entity:** an unassigned version, typically `null` or `0` per the applicable rule, is treated as new.
2. **If there is no `@Version`, inspect `@Id`:** an absent ID, or the default initial value for primitive identifiers, is typically treated as new.
3. **If the entity implements `Persistable`, use `isNew()`:** application code supplies the policy for determining entity state.

However, you must separate **Spring Data Commons' detection mechanisms** from **Spring Data Couchbase's specific KV operation selection rules**. Section 4 examines `CouchbaseOperations.save` according to the Couchbase API documentation.

### 3.1. Using `@Id` When There Is No `@Version`

Example:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.couchbase.core.mapping.Document;

@Document
public class UnversionedCourse {
    @Id
    private String id;
    private String title;

    // Constructors/getters omitted.
}
```

Under Spring Data Commons' ID-inspection strategy:

```text
id = null             -> may be classified as a new entity
id = "course::acme::1" -> may be classified as an entity with an ID
```

**However, "already has an ID" does not mean "the document already exists".** With application-assigned keys, `id` is already non-null as soon as the constructor runs, even though nothing is in the database yet.

In particular, in Couchbase **without `@Version`**, a normal `save` **outside a transaction uses `upsert`** per the API documentation. Thus, having a non-null ID on an entity does not make `save` check CAS or guarantee create-if-absent semantics.

### 3.2. Using `@Version` as the Saved Version Indicator

Example:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Document;

@Document
public class VersionedCourse {
    @Id
    private String id;

    @Version
    private Long version;

    private String title;

    // Constructors/getters omitted.
}
```

When an entity is freshly constructed with `version == null`, there is no document CAS that mapping has read or saved. When the entity is read from Couchbase via a repository or template, CAS is mapped into the `version` property.

This aligns with the question "is this a snapshot of a saved document?". Even so, **someone can construct a new object with `version = null` and an existing ID**, so `version == null` is not proof that the database lacks the document.

### 3.3. Using `Persistable.isNew()` When the Application Controls State

Spring Data interface:

```java
import org.springframework.data.domain.Persistable;

public interface CustomEntity extends Persistable<String> {
    // getId() and isNew() implemented by the class.
}
```

When an entity implements `Persistable`, Spring Data Commons can rely on `isNew()` rather than inspecting ID/version alone. This is useful in some manual-ID scenarios that need explicit entity-state tracking.

**Important warning:** `isNew()` is an application decision, not proof of document existence. And never assume overriding `isNew()` **overrides all `CouchbaseTemplate.save` rules**: Couchbase's save API documents insert/replace/upsert branching based on the version property and transaction context. To change actual write semantics, verify your specific repository/template path against your library version.

## 4. Operation Selection Rules for `CouchbaseOperations.save`

This is the core of the lesson. The Spring Data Couchbase API documentation describes the following selection for `CouchbaseOperations.save` and implementations such as `CouchbaseTemplate`:

| Entity and Context | Documented KV Operation | Meaning |
| --- | --- | --- |
| **No `@Version` property**, outside transaction | **`upsert`** | Creates if absent; overwrites body if present |
| **No `@Version` property**, inside a supported transaction | **`insert`** per documented save contract | Do not assume identical behavior to outside a transaction |
| **Has `@Version`**, value is `null` or `0` | **`insert`** | Attempts to create a new document for the ID |
| **Has `@Version`**, value is **non-zero** | **`replace`** | Attempts to update the read/saved document with CAS |

**Why is this especially important?** An entity with a pre-assigned ID and `@Version Long version = null` still takes the **insert** path; it does not turn into `replace` simply because `id` is non-null. If a document with that ID already exists, the insert fails instead of overwriting.

Conversely, an entity without `@Version` written via `save` outside a transaction can **upsert**. That easily causes overwrites if the application assumes `save` always guards against lost updates.

Two exception categories to expect:

- **Duplicate ID on creation:** the Couchbase SDK throws `DocumentExistsException`; Spring Data may translate it into a Spring exception hierarchy depending on the API and version.
- **CAS mismatch on replace:** the Couchbase SDK has `CasMismatchException`; Spring Data typically throws an optimistic locking exception such as `OptimisticLockingFailureException`.

Do not hard-code catching a single exception class across every layer without checking the exception translation of your actual library version.

### 4.1. Write-Mechanism Decision Diagram

```mermaid
flowchart TD
    A["save(entity) via Couchbase operations"] --> V{"Has @Version property?"}
    V -->|Yes| C{"version == null or 0?"}
    C -->|Yes| I["INSERT: create only if key does not exist"]
    C -->|No| R["REPLACE: update using version CAS"]
    V -->|No| T{"Inside a supported transaction?"}
    T -->|Yes| TI["INSERT per template save contract"]
    T -->|No| U["UPSERT: create or overwrite"]
    I --> E["Duplicate key -> creation error"]
    R --> F["Stale CAS -> optimistic locking error"]
    U --> W["No automatic @Version protection"]
```

This diagram reflects the `save` branches in current Couchbase API documentation — **not a promise that every fluent operation, query, SDK call, or Spring Data version behaves identically**. In production projects, pin dependency versions and test the exact call paths you use.

### 4.2. Why You Should Not Label `save` as "Update"

In JPA, `save` relates to `persist`/`merge` and JPA persistence-context lifecycle rules. In Spring Data Couchbase, saving executes via Couchbase KV operations governed by specific `@Version` rules.

Never assume from the method name or JPA habits that:

- `save` always calls `replace` when `id != null`;
- `save` always calls `insert` if the Java object was just instantiated with `new`;
- `save` always checks CAS even when the entity has no `@Version`;
- `save` automatically queries the database for existence before choosing how to write.

Read the API contract carefully and design entities so creation and update intent are unambiguous.

## 5. Sample Entity: Course Progress with `@Id` and `@Version`

Suppose the system maintains exactly one active progress document per `tenantId + learnerId + courseId`:

```text
progress::acme::learner-17::java-101
```

Entity:

```java
import java.time.Instant;
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Document;

@Document
public class CourseProgressDocument {

    @Id
    private String id;

    @Version
    private Long version;

    private String tenantId;
    private String learnerId;
    private String courseId;
    private int completedLessons;
    private Instant updatedAt;

    protected CourseProgressDocument() {
        // For mapping.
    }

    public CourseProgressDocument(String id, String tenantId,
                                  String learnerId, String courseId) {
        this.id = id;
        this.tenantId = tenantId;
        this.learnerId = learnerId;
        this.courseId = courseId;
        this.completedLessons = 0;
        this.updatedAt = Instant.now();
    }

    public String getId() { return id; }
    public Long getVersion() { return version; }
    public int getCompletedLessons() { return completedLessons; }

    public void recordProgress(int value) {
        if (value < completedLessons) {
            throw new IllegalArgumentException(
                "Progress cannot move backward");
        }
        this.completedLessons = value;
        this.updatedAt = Instant.now();
    }
}
```

Every detail serves the entity lifecycle:

- `id` is pre-assigned using a deterministic business key.
- `version` is `Long` and defaults to `null`; Spring Data uses it to manage CAS.
- There is no public setter for `version`. Callers cannot manually increment CAS.
- `recordProgress` enforces a business invariant; CAS does not replace the "never move backward" rule.
- `updatedAt` is a domain timestamp, **not** CAS or the sole criterion for confirming the entity was persisted.

Repository:

```java
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface CourseProgressRepository
        extends CouchbaseRepository<CourseProgressDocument, String> {
}
```

The repository is assumed to be configured to map to the right bucket/scope/collection for progress documents. Document ID uniqueness is meaningful only within the **target collection**.

## 6. Creating a New Document: `id != null` Yet `version == null`

A service creating progress for the first time:

```java
String key = "progress::acme::learner-17::java-101";

CourseProgressDocument draft = new CourseProgressDocument(
    key, "acme", "learner-17", "java-101"
);

System.out.println(draft.getId());      // Key already assigned.
System.out.println(draft.getVersion()); // null: no saved CAS yet.
```

When using a `save` path suitable for versioned entities:

```java
CourseProgressDocument saved = repository.save(draft);
Long casAfterInsert = saved.getVersion();
```

By the documented template rules, because `version == null`, the selected operation is **insert**, not replace. Once it succeeds, the saved result has CAS mapped into the `@Version` property.

**Do not assume the original `draft` object is guaranteed to be mutated in place.** Across mutable/immutable entities and different APIs, use the return value from `save` or reload when you need the fresh version.

### 6.1. What If the Key Already Has a Document?

Suppose progress was created earlier. Another request still constructs:

```java
new CourseProgressDocument(
    "progress::acme::learner-17::java-101",
    "acme", "learner-17", "java-101"
);
```

It carries the ID but still has `version == null`. For a `@Version` entity, `save` is expected to attempt **insert** and fail with a document-already-exists error.

This helps enforce "only one active progress document", because it avoids overwriting the existing document with an empty new one. Still, the handler must classify the situation:

1. Is this a retry of an earlier creation request?
2. Are these two independent requests trying to create the same business ID?
3. Do they share the same payload and the same tenant?
4. Should the handler read the current progress to return instead of failing?
5. Did any side effects already run before the write failed?

Seeing a duplicate key alone does not prove two requests share the same intent. For complete deduplication, use an idempotency key or stable business identifier alongside a proper recovery workflow.

### 6.2. Do Not Use `existsById → save` to "Be Safe"

A racy pattern:

```java
if (!repository.existsById(key)) {
    repository.save(new CourseProgressDocument(
        key, "acme", "learner-17", "java-101"));
}
```

Two requests can simultaneously observe "does not exist". Only atomic **insert-if-absent** decides which request wins creation; a prior `existsById` check does not replace a conditional write.

If the application requires strict creation semantics under all conditions, use an existence-checked insert API and handle the conflict error instead of treating `existsById` as a lock.

## 7. Saved Entity: Non-Zero CAS and the `replace` Path

When the document already exists, the repository loads the entity along with its CAS token:

```java
CourseProgressDocument current =
    repository.findById(key).orElseThrow();

Long observedCas = current.getVersion();
```

Because `@Version` was mapped from document metadata, `observedCas` represents **the document version the repository just read**. Updating:

```java
current.recordProgress(7);
CourseProgressDocument updated = repository.save(current);
Long nextCas = updated.getVersion();
```

A versioned `save` carrying a current CAS uses a conditional **replace** operation. If no other writer modified the document, the update succeeds and CAS changes. If the CAS is stale, the write is rejected, preventing a lost update.

**Do not compare numeric ordering `nextCas > observedCas`**: CAS is an opaque token, not an application sequential counter. Treat it purely as a current-version token and pass it into the appropriate write operation.

### 7.1. Create–Read–Update Timeline

```mermaid
sequenceDiagram
    participant S as Service
    participant R as Repository/Template
    participant C as Couchbase
    S->>R: save(entity id=K, version=null)
    R->>C: INSERT K
    C-->>R: OK, CAS=c0
    R-->>S: saved entity (version=c0)
    S->>R: findById(K)
    R->>C: GET K
    C-->>R: body, CAS=c0
    R-->>S: loaded entity (version=c0)
    S->>R: save(loaded with changed body)
    R->>C: REPLACE K, CAS=c0
    C-->>R: OK, CAS=c1
    R-->>S: saved entity (version=c1)
```

This diagram assumes a Spring Data path that enforces mapped optimistic locking with no interfering writers. If another writer modifies the document before the `replace` step, the final success branch becomes a conflict.

## 8. Two Entities with the Same ID but Different Persistence States

A quick reference table prevents confusion:

| Java Entity | `id` | `version` | Meaning for Versioned `save` |
| --- | --- | --- | --- |
| `new CourseProgressDocument(...)` | Assigned | `null` | Attempts **insert** |
| Entity just returned by successful `save` | Assigned | Non-zero CAS | Usable as a saved snapshot |
| Entity from `findById` | Assigned | CAS from Couchbase | Update path can use **replace** |
| Reconstructed DTO with same ID | Assigned | `null` | **Not** a safe update; may take insert path |
| Read entity with stale CAS | Assigned | Old CAS | Attempts replace; may be rejected |
| Old entity after document deletion | Assigned | Old CAS | Cannot assume document still exists |
| New entity with `version = 0L` | Assigned | `0` | Handled as **insert** per documented Couchbase API |

Watch out for **`version = 0L`**: according to the `CouchbaseOperations.save` Javadoc, `0` or `null` selects insert. Never set version to `0` to "reset CAS" on an existing document — you will likely get a duplicate-key error instead of an update.

### 8.1. Primitive `long` vs. Wrapper `Long`

Both declarations:

```java
@Version
private long version; // Defaults to 0 when creating a new object.
```

and:

```java
@Version
private Long version; // Defaults to null.
```

can represent the initial state of a new entity under version-detection rules. However, `Long` usually expresses **"no CAS assigned yet"** more clearly. This is a design choice, not a requirement that every entity use the wrapper type.

Classes using builders, Lombok, constructor mapping, records, or Kotlin data classes must preserve the `version` field when copying snapshots. Accidentally nulling out `version` on an already-saved object can turn an intended update into an insert attempt.

## 9. Without `@Version`: State Detection and Data Protection Are Separate Things

An entity without a version declaration:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.couchbase.core.mapping.Document;

@Document
public class CourseNoteDocument {
    @Id
    private String id;

    private String content;

    // Constructors/getters omitted.
}
```

The `CouchbaseOperations.save` API documentation states that when **there is no version** and **outside a transaction**, saving uses **upsert**.

For example:

```text
Request A reads current note
Request B updates note to new content
Request A sends an entity with old body via save
=> If save uses unconditional upsert, it can overwrite B
```

Do not interpret a non-null `@Id` as "Spring Data knows the record exists and automatically prevents conflicts". The ID identifies only the **target**. Without a version, the write layer may have no marker of a stale snapshot.

### 9.1. What Changes Inside a Transaction?

The `CouchbaseOperations.save` Javadoc notes that when an entity **has no version** and the operation runs inside a supported transaction, `save` uses **insert** rather than the out-of-transaction upsert branch. Do not assume save behavior is always identical inside and outside a transaction.

Still, transactions and optimistic locking are different mechanisms. Never slap `@Transactional` from an arbitrary framework onto a method and assume all repository/SDK calls automatically join a Couchbase transaction.

Verify the transaction manager, participating APIs, configuration, and actual Couchbase/Spring Data versions.

### 9.2. Why Adding `@Version` Is a Behavioral Change

Switching from:

```java
@Id
private String id;
// No @Version.
```

to:

```java
@Id
private String id;

@Version
private Long version;
```

is not merely cosmetic. It changes `save`'s decision path from unversioned upsert to **conditional insert or replace**. That change can surface previously hidden bugs: entities rebuilt from DTOs without CAS, updates after document deletion, or writers using inconsistent write mechanisms.

A rollout should include integration tests for creates, updates, stale entities, and alternative writers such as SDK, SQL++, and background workers.

## 10. How Do Generated IDs Interact with "New" State?

Spring Data Couchbase supports generating document IDs with `@GeneratedValue` and strategies such as `GenerationStrategy.USE_ATTRIBUTES`, or the application can assign UUIDs before saving.

Separate these responsibilities:

- **Assigning a document ID:** determines where the data will live.
- **Determining entity state:** decides whether the object carries a marker of a saved version.
- **Selecting the KV operation:** chooses insert, replace, or upsert per the API contract.
- **Handling idempotency:** ensures a retried logical request does not create duplicate entities.

### 10.1. Pre-Assigned UUIDs Do Not Make an Object "Saved"

```java
import java.util.UUID;

String newId = "course::acme::" + UUID.randomUUID();

// newId is only an identifier string allocated in memory.
// If passed into @Id of an entity with @Version Long,
// version stays null until a valid save or read completes.
```

Generating a UUID does not write a document; it only creates an ID string in memory. Conversely, if a request is retried and calls `UUID.randomUUID()` on every attempt, different IDs are generated, so optimistic locking never detects that two objects belong to the same business request.

### 10.2. Pre-Computed Composite Keys Do Not Guarantee Document Existence Either

```text
progress::acme::learner-17::java-101
```

This is a deterministic business key. It might not exist yet or might already exist from a previous submission. Using a new versioned entity with `version == null`, insert checks existence **at write time**.

When an API wants "get or create progress", specify clearly:

1. If insert succeeds, return the newly created progress.
2. If the key already exists, read the existing document and verify tenant/identity.
3. If the existing data is incompatible or unauthorized, return an error.
4. If the creation flow has other side effects, use a separate idempotency mechanism.

Never infer from knowing the key that the entity has already been persisted.

## 11. `Persistable.isNew()`: When Is Explicit Control Needed?

Spring Data Commons provides:

```java
// Abbreviated signature of org.springframework.data.domain.Persistable.
public interface Persistable<ID> {
    ID getId();
    boolean isNew();
}
```

This is an **abbreviated method-signature illustration**, not a full copy of the source interface. When a domain type implements `Persistable`, the framework can ask the domain type itself whether it should be considered new.

Conceptual example:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Transient;
import org.springframework.data.domain.Persistable;
import org.springframework.data.couchbase.core.mapping.Document;

@Document
public class ExternallyIdentifiedEntity
        implements Persistable<String> {

    @Id
    private String id;

    @Transient
    private boolean newInstance = true;

    protected ExternallyIdentifiedEntity() {}

    public ExternallyIdentifiedEntity(String id) {
        this.id = id;
    }

    @Override
    public String getId() {
        return id;
    }

    @Override
    public boolean isNew() {
        return newInstance;
    }

    // Internal method for an appropriate lifecycle callback.
    public void markPersisted() {
        this.newInstance = false;
    }
}
```

**The example above illustrates a state-flag pattern, not a complete production entity.** A `@Transient` field is not populated from the database; when Spring Data instantiates an entity from an existing document, field initialization or the constructor may leave `newInstance = true` unless an appropriate callback flips it. If you forget that lifecycle hook, an entity loaded from Couchbase can still claim to be "new".

In addition, some property-access modes can detect `Persistable` methods as properties; place `@Transient` accurately and verify mapping. When you already have `@Version` for Couchbase, you usually **do not need a separate `isNew` flag** if your goal is simply optimistic locking.

### 11.1. Crucial Limitation in Spring Data Couchbase

**Do not equate `Persistable.isNew()` returning `false` with `CouchbaseTemplate.save` definitely using `replace` with CAS.** The Couchbase Javadoc documents write selection based on the presence/value of `@Version`, and individual APIs may behave differently.

If you strictly require "insert only" or "replace only", use an API with explicit semantics and integration tests rather than expecting a boolean to enforce KV-level concurrency.

### 11.2. Why Not Call `existsById()` Inside `isNew()`?

That design introduces several issues:

- Querying entity state triggers unintended I/O.
- It easily introduces a dependency on the repository before the entity is managed.
- Two requests still race between the existence check and the write.
- It does not resolve CAS or TTL conflicts.
- In reactive code, a synchronous `boolean isNew()` does not fit asynchronous I/O.

The proper approach is **detecting object state from metadata**, while **enforcing creation/update with conditional KV operations**.

## 12. Detached Entities, DTOs, and HTTP Updates: Common Mistakes

Suppose an API exposes:

```http
PUT /api/progress/acme/learner-17/java-101
Content-Type: application/json

{"completedLessons":7}
```

A controller must not construct a persistence entity like this and treat it as a safe update:

```java
// Anti-pattern: has ID but carries no saved CAS.
CourseProgressDocument detached = new CourseProgressDocument(
    "progress::acme::learner-17::java-101",
    "acme", "learner-17", "java-101"
);

detached.recordProgress(7);
repository.save(detached);
```

For an entity with `@Version Long version = null`, the operation may take the **insert** path even though the document ID already exists in the database. Having the controller assign a guessed version is also wrong because CAS is managed by Couchbase.

How the application updates depends on the **API's concurrency contract**.

### 12.1. Commands Applied to the Current Version

If a command is permitted to "apply onto the latest state", the service can read the entity and modify it:

```java
public CourseProgressDocument recordCurrent(String id, int lessons) {
    CourseProgressDocument current =
        repository.findById(id).orElseThrow();

    current.recordProgress(lessons);
    return repository.save(current);
}
```

However, this does **not** protect the snapshot a user viewed 15 minutes ago. It only guarantees that between `findById` and `save`, no other writer modified the document undetected by CAS.

### 12.2. Commands That Must Preserve the Version Seen by the Client

If a UI lets users edit a snapshot, the API should return an opaque version token (e.g., `ETag`) on GET and require `If-Match` on PUT.

```http
GET /api/progress/acme/learner-17/java-101
HTTP/1.1 200 OK
ETag: "opaque-version"
Content-Type: application/json

{"completedLessons":6}
```

```http
PUT /api/progress/acme/learner-17/java-101
If-Match: "opaque-version"
Content-Type: application/json

{"completedLessons":7}
```

The server must:

1. Authenticate and check permissions for the tenant/document.
2. Decode/validate the client's version token per the API's own format.
3. Read the current document version.
4. Compare against **the version the client saw**, never ignoring the token.
5. On mismatch, reject with a precondition error, typically `412 Precondition Failed`.
6. On match, modify the loaded entity and `save` with CAS to guard against races between check and write.

The string `opaque-version` is an illustrative placeholder, not a CAS representation automatically issued by Couchbase as an HTTP header. Never transport a 64-bit CAS through a JavaScript number that can lose precision; use a well-defined string encoding.

**Do not fetch the latest CAS and silently apply an old form's payload.** Doing so easily overwrites data modified before the request even started.

## 13. Conflicts, Duplicate-ID Errors, Not-Found, and Timeouts Must Be Distinguished

Even after Spring Data/Couchbase determines whether an entity is new or existing, a write still depends on **database state at execution time**. Errors carry distinct meanings:

| Case | Likely Operation | What to Understand | Handling |
| --- | --- | --- | --- |
| New versioned entity, ID absent | Insert | Valid creation | Return saved entity and ID |
| New versioned entity, ID present | Insert | Key occupied | Check duplicate/retry; report conflict if distinct request |
| Existing versioned entity, CAS matches | Replace | Snapshot still current | Write succeeds; receive new CAS |
| Existing versioned entity, stale CAS | Replace | Another writer changed document | Optimistic conflict; re-read/merge intentionally |
| Existing versioned entity, document deleted/TTL expired | Replace | No document at this key | Classify not-found or conflict per API |
| Unversioned, save outside transaction | Upsert | Creates or replaces content | No automatic lost-update protection |
| Network error after write | Unknown whether committed | Cannot assume not saved | Re-read/reconcile before retrying |
| Wrong collection | Find/save in wrong place | ID may match but different document | Fix bucket/scope/collection configuration |
| Wrong tenant permissions | Rejected or leak risk | Not a new/existing error | Check authentication/authorization |

### 13.1. A CAS Conflict Is Not Proof That "The Entity Does Not Exist"

When `replace` with an old version is rejected, it usually means the document **changed**. The document likely still exists with newer body/metadata. Never create a new entity with the same key and `version = null` as a "fix" — insert will hit a duplicate key or break business rules.

Conversely, document not-found does not automatically mean a prior creation never succeeded: the document may have been deleted, hit its TTL, or moved collections.

### 13.2. Timeouts Can Occur After Commit

For example:

```text
T0: save(entity) sends insert K
T1: Couchbase writes successfully
T2: Network drops before client receives result
T3: Client assumes save failed and constructs another entity
```

If T3 uses a new UUID, it can create a duplicate entity under a different key. With the same key and `version = null`, re-inserting can hit a duplicate-key error — not necessarily bad data, but possibly a sign the first attempt succeeded.

To handle this safely, use a deterministic key or idempotency record, look up persisted state, verify identity, and re-run business side effects only under known recovery rules.

## 14. Spring Data Repository, `CouchbaseTemplate`, and Direct SDK

Many applications combine these three API layers. They overlap but should not be treated as interchangeable drop-ins.

### 14.1. Repository

```java
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface CourseProgressRepository
        extends CouchbaseRepository<CourseProgressDocument, String> {}
```

Repositories are convenient for entity CRUD operations and integrate Spring Data mapping and optimistic locking when properly configured.

### 14.2. `CouchbaseTemplate`

`CouchbaseTemplate` provides entity-mapped operations and fluent operations. Specifically, `CouchbaseOperations.save` documents different behavior depending on `@Version` and transactions. Check the **exact overload** and version in use rather than guessing from method names.

Fluent operations such as `insertById`, `replaceById`, and `upsertById` express intent more explicitly; do not assume every operational path applies the exact same logic as `save`.

### 14.3. Couchbase Java SDK

The KV SDK works with document IDs, payloads, and CAS. It **does not inspect `@Version` annotations on Spring Data Java classes**.

```java
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.kv.GetResult;
import static com.couchbase.client.java.kv.ReplaceOptions.replaceOptions;

public void updateWithCas(Collection collection, String key) {
    GetResult read = collection.get(key);
    JsonObject body = read.contentAsObject();

    body.put("completedLessons", 7);

    // Use the exact CAS of the read body.
    collection.replace(
        key, body, replaceOptions().cas(read.cas()));
}
```

This is a standalone KV illustration, not a blind replacement for business logic. When mixing direct SDK calls with repositories, make sure payload structure, entity type metadata, expiry, and collection match so mapping continues to work.

**SDK `upsert(key, body)` does not automatically prevent lost updates** just because a Java class in another layer carries `@Version`.

### 14.4. SQL++ Also Has Its Own Update Path

A direct SQL++ `UPDATE` statement can modify a document, rendering the CAS read by a repository stale. Yet an entity's `@Version` annotation is not automatically injected as a predicate into every SQL++ query the application writes.

When filtering by `tenantId` or `courseId` in SQL++, you need the corresponding fields in the JSON body and proper indexes. Index-based querying cannot replace verifying freshness via a CAS token at KV write time.

## 15. Reactive API: Every Subscription Can Re-execute the Action

With `ReactiveCouchbaseRepository`, entity version detection still applies. A publisher may be resubscribed or retried, so avoid generating an entity with a **different key** for the same logical request on each re-execution.

Example:

```java
import org.springframework.data.couchbase.repository.ReactiveCouchbaseRepository;
import reactor.core.publisher.Mono;

public interface ReactiveProgressRepository
        extends ReactiveCouchbaseRepository<CourseProgressDocument, String> {
}

public Mono<CourseProgressDocument> recordProgress(
        ReactiveProgressRepository repository,
        String id,
        int completedLessons) {

    return repository.findById(id)
        .switchIfEmpty(Mono.error(
            new IllegalStateException("Progress does not exist")))
        .flatMap(entity -> {
            entity.recordProgress(completedLessons);
            return repository.save(entity);
        });
}
```

This sketches a service method; place it inside an appropriate class/bean and enforce tenant permissions before acting.

When calling `retryWhen(...)`:

- Retrying **only `repository.save(staleEntity)`** keeps using the old version.
- Retrying **the full load → validate → save** sequence fetches a fresh CAS, but is safe only if the transformation can be reapplied after rechecking business preconditions.
- Retrying a **creation** operation must not generate a new UUID on each subscription.
- Side effects such as sending emails, charging payments, or publishing events can run again; they need separate idempotency/outbox handling.

**Reactive programming does not make a request idempotent or turn multi-document operations into a transaction.**

## 16. TTL and Entity Lifecycle Are Not the Same Thing

Suppose a `CourseProgressDocument` has a TTL:

```text
T0: Repository reads K, version=c0
T1: Document K expires
T2: Service calls save(entity c0)
```

An entity with `@Version = c0` is still considered to hold a prior version, yet **the physical document is gone**. The `replace` operation can fail with not-found. Do not reset `version` to `null` and insert a fresh document if the API is intended strictly to update active progress.

If the business permits recreating after TTL, clarify the rule: is this a **new document** or a continuation of **the same business entity**? Check idempotency, stale events, and key reuse.

Also inspect how write commands handle expiry. CAS protects the version; it does not guarantee TTL is preserved or extended per business policy.

## 17. Transactions and Multi-Document Atomicity

Neither new-entity detection nor `@Version` replaces transactions.

Consider creating an Enrollment and a PaymentReservation:

```text
enrollment::acme::e-101
payment-reservation::acme::e-101
```

Both entities have `version == null`. If saving Enrollment succeeds while saving PaymentReservation fails, the system is left in a partial state.

When all changes must commit together, consider **distributed ACID transactions** as supported by Couchbase and Spring Data, or a controlled state-machine/outbox/compensation workflow. Do not assume two Java `save` calls become atomic simply because both entities carry `@Version`.

A transaction can retry its callback; avoid non-idempotent external side effects inside callbacks that may be re-invoked.

**Durability** also differs from optimistic locking: CAS checks whether the version token still allows writing, whereas durability specifies the persistence/replication guarantee for the mutation. Choose both according to business SLAs.

## 18. Adding `@Version` to Legacy Entities: Migration Plan

A legacy system may be using **unversioned** entities where `save` outside transactions performs `upsert`. Later the team adds `@Version Long version` to prevent overwrites.

Prepare the following steps:

1. **Audit all write paths:** repositories, templates, SDK calls, SQL++, background jobs, listeners, and batch updates.
2. **Add `@Version` from the right package** to the entity and verify CAS mapping when reading existing legacy documents.
3. **Test creation** with non-existent document IDs: `version = null` and the insert path.
4. **Test updates** on legacy documents: loaded entities must carry current CAS so the replace path works.
5. **Test conflicts:** two reads with the same CAS; the second writer must not overwrite.
6. **Test DTO mapping:** builders, copy constructors, serializers, and request handlers must not strip `version`.
7. **Audit writers still using the SDK:** if any still call `upsert` without CAS, they can break optimistic locking assumptions.
8. **Monitor production:** watch for unusual spikes in duplicate-key errors, optimistic conflicts, retries, latency, TTL expirations, and not-found errors.
9. **Prepare a rollback plan** while services run two software versions with differing write policies.

You do not need to backfill a version number like `1` into every document just because you added the annotation. CAS already lives in Couchbase metadata; the framework reads and maps it when loading through supported paths.

Nor do you need to change document IDs just to add `@Version`. This changes write concurrency control on **the same documents**, not a namespace migration unless other constraints require it.

## 19. Real Tests to Distinguish New vs. Existing Entities

Unit tests can verify constructors leave `version` null and domain methods behave properly. However, insert/replace/CAS behavior requires **integration tests against Couchbase and your exact library versions**.

### 19.1. State-Based Test Matrix

| Test Case | Expectation |
| --- | --- |
| Create entity with pre-assigned ID, `@Version = null` | Inserts when key is absent |
| Create new entity colliding with existing ID | Does not overwrite; reports duplicate error |
| Read existing entity via repository | `version` receives document CAS |
| Save read, unmodified-on-server entity | Replace succeeds; new version returned |
| Two entities loaded at same version, save A then B | B rejected due to stale CAS |
| Construct new entity from DTO with same ID, missing version | Must not be treated as a safe update |
| Entity with `@Version = 0` | Takes insert branch per documented Couchbase API |
| Unversioned entity, save outside transaction | Upsert behavior tested and understood |
| Unversioned entity, save inside transaction | Verify insert branch per version in use |
| After document expires via TTL | Handled as not-found; no silent upsert hiding error |
| SDK `upsert` interleaved with repository | Test exposes potential lost update |
| Reactive publisher resubscribed | Does not unintentionally spawn duplicate records |
| Custom `Persistable.isNew()` | Verify actual mapping/callback and write behavior |
| Two collections using same ID | Treated as two distinct physical documents |
| Network loss after insert | Recovery uses deterministic key and reconciles state |

### 19.2. Integration Test Pseudocode: Null Version and Duplicate Insert

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class CourseProgressLifecycleTest {

    // Real fixture injects repository and sets up/cleans up test data.
    private CourseProgressRepository repository;

    @Test
    void newEntityWithAssignedIdStartsWithoutCas() {
        String key = "progress::test::learner-a::java-101";
        CourseProgressDocument fresh = new CourseProgressDocument(
            key, "test", "learner-a", "java-101");

        assertEquals(key, fresh.getId());
        assertNull(fresh.getVersion());

        CourseProgressDocument saved = repository.save(fresh);
        assertNotNull(saved.getVersion());
    }
}
```

The snippet above **is not runnable standalone**: the test fixture must configure the repository bean and clean up prior data to avoid key collisions across runs. Never claim tests pass without a real Couchbase environment.

### 19.3. Integration Test Pseudocode: Two Snapshots Sharing CAS

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;
import org.springframework.dao.OptimisticLockingFailureException;

class CourseProgressConflictTest {
    private CourseProgressRepository repository;

    @Test
    void staleSnapshotMustNotOverwrite() {
        String id = "progress::test::learner-b::java-101";

        // Arrange: fresh insert in test fixture; data must be clean.
        repository.save(new CourseProgressDocument(
            id, "test", "learner-b", "java-101"));

        CourseProgressDocument a = repository.findById(id).orElseThrow();
        CourseProgressDocument b = repository.findById(id).orElseThrow();

        assertEquals(a.getVersion(), b.getVersion());

        a.recordProgress(5);
        repository.save(a);

        b.recordProgress(3);
        assertThrows(
            OptimisticLockingFailureException.class,
            () -> repository.save(b));

        CourseProgressDocument finalState =
            repository.findById(id).orElseThrow();

        assertEquals(5, finalState.getCompletedLessons());
    }
}
```

This is a **test skeleton**, not a full JUnit class with dependency injection. When implementing it, match the exception translation and version lifecycle of your actual Spring Data Couchbase version. Reading both `a` and `b` **before A writes** is essential to genuinely produce a stale snapshot.

### 19.4. Testing `CouchbaseTemplate.save` Behavior

Maintain a dedicated integration test verifying the Section 4 table against your actual dependencies:

```text
Versioned, version null -> INSERT
Versioned, version CAS  -> REPLACE
Unversioned, no txn     -> UPSERT
Unversioned, in txn     -> verify INSERT per the contract of the version in use
```

Do not merely assert "save throws no exception". Assert document existence, post-operation body, updated version, and that no unauthorized overwrite occurs under contention.

## 20. Case Study Exercise: Progress Created Multiple Times

A course system exposes an API:

```http
POST /tenants/acme/learners/learner-17/courses/java-101/progress
```

The progress key is:

```text
progress::acme::learner-17::java-101
```

Three execution flows occur:

- Request A builds a new entity with the ID above and `@Version Long version = null`.
- Request B concurrently builds a new entity with **the same ID** and `version = null`.
- Worker C previously loaded an older progress document and holds a potentially stale CAS.

**Questions:**

1. Why can A and B both be brand-new Java objects yet not both succeed in creating the same document ID in one collection?
2. With `@Version = null`, does `save` choose insert or replace?
3. If A succeeds in creating it, how must B handle the duplicate-key error without overwriting A?
4. What information must Worker C use when updating to prevent a lost update?
5. If the document expired via TTL, should C reset `version` and call `save`?
6. If `@Version` is removed from the entity, does `save` outside a transaction still protect against lost updates as before?
7. If the API must prevent duplicate requests after timeouts, why are an idempotency key or stable business key still needed?

**Solution hints:** A and B contend for one ID; atomic insert lets one succeed while the other gets a document-exists error. `@Version = null` indicates no CAS and takes the insert branch in Couchbase `save`. B should read the current document, verify tenant/identity, and decide whether it is a retry or conflict — never switch blindly to upsert. C uses its observed CAS and is rejected if stale, then re-reads and re-evaluates business rules. TTL expiration can remove the document, requiring an explicit recreation policy. Removing `@Version` causes out-of-transaction `save` to use `upsert` with no CAS check. Retries after timeouts must preserve the same request/business identity.

## 21. Pre-Deployment Checklist

1. Have you clearly separated a newly allocated Java object, `isNew` entity state, and an existing document in the collection?
2. Did you import the right `org.springframework.data.annotation.Id` and `org.springframework.data.annotation.Version`?
3. Does the entity have a stable ID and `@Version` of an appropriate type such as `Long`?
4. Do you understand that `@Version = null` or `0` selects `insert`, while non-zero selects `replace` in Couchbase's `save` path?
5. Do you understand that an **unversioned** entity uses `upsert` outside a transaction and `insert` inside a transaction per the API docs?
6. Do you know which repository/template paths run and are dependency versions pinned?
7. Have you verified that pre-assigned IDs with `version = null` do not overwrite existing documents?
8. Are duplicate errors on create and optimistic conflicts on update handled with distinct policies?
9. Are not-found errors due to deletion/TTL distinguished from stale CAS and timeouts?
10. Have you avoided `existsById → save` as a concurrency guard?
11. Is the CAS token preserved when entities are copied by builders/DTOs/mappers or saved via APIs?
12. If using `Persistable.isNew()`, are lifecycle flags and mapping verified thoroughly?
13. Do you avoid manually incrementing or assigning arbitrary versions in Java?
14. Do controllers use `ETag`/`If-Match` when protecting the version a user viewed?
15. Do SDK, SQL++, and `CouchbaseTemplate` writers respect the concurrent update policy?
16. Do reactive retries re-read CAS, recheck invariants, and avoid generating new IDs on resubscription?
17. For multiple documents, do you use transactions or a separate consistency workflow?
18. Are tenant/authorization checks enforced independently of keys and versions?
19. Are there integration tests for insert, replace, duplicates, stale snapshots, and TTL?
20. Are metrics tracked for duplicate inserts, CAS conflicts, timeouts, and retries?

## References

- [Spring Data Couchbase — Core Concepts / Entity State Detection Strategies](https://docs.spring.io/spring-data/couchbase/reference/6.2/repositories/core-concepts.html): describes new-entity detection via `@Id`, `@Version`, and `Persistable`.
- [Spring Data Couchbase API — CouchbaseOperations.save](https://docs.spring.io/spring-data/couchbase/reference/api/java/org/springframework/data/couchbase/core/CouchbaseOperations.html): contract for selecting `insert`, `replace`, or `upsert` depending on version and transactions.
- [Spring Data Couchbase — Template & direct operations](https://docs.spring.io/spring-data/couchbase/reference/couchbase/template.html): template operations, sub-documents, and CAS.
- [Spring Data Commons — Persistable](https://docs.spring.io/spring-data/couchbase/reference/data-commons/api/java/org/springframework/data/domain/Persistable.html): `getId()`/`isNew()` interface and property-access considerations.
- [Couchbase Java SDK — Key-Value Operations](https://docs.couchbase.com/java-sdk/current/howtos/kv-operations.html): insert-if-absent, replace, upsert, CAS, and KV exceptions.

## Conclusion

**New-entity detection is not the same as checking whether a document exists in Couchbase.** In Spring Data Couchbase, `@Id` identifies the key, while `@Version` binds the entity to the saved version's CAS. Under the `CouchbaseOperations.save` contract, an entity with version `null` or `0` takes the **insert** branch, whereas an entity with a non-zero CAS takes the **replace** branch; without `@Version`, saving outside a transaction typically uses **upsert**. Understanding this distinction prevents two opposite bugs: assuming an object with an ID is already persisted and overwriting existing data, or constructing an entity without CAS and attempting to update an existing document. Use `@Version` properly, design creation, updates, and idempotency separately, and verify repository, template, SDK, transaction, and reactive paths through integration tests against Couchbase.
