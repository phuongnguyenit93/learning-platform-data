# Impact on save, Auditing, and Optimistic Locking

## 1. One State Decision, Three Consequences

When receiving an entity to save, Spring Data infrastructure needs to determine whether that entity is treated as **new** or **not new**. This result can affect the write path the repository picks, how auditing metadata is populated, and how version is applied for that write.

These three responsibilities are related yet not identical:

| Responsibility | Question to Answer |
|---|---|
| State detection | Is the entity currently considered new or not? |
| Auditing | Who created/modified it, and when, under the active lifecycle? |
| Optimistic locking | Is the write based on a still-valid version? |

In **SPRING_DATA_COMMONS**, shared abstractions and metadata help connect these responsibilities. The storage module decides how to use them in the actual pipeline. There is no universal callback order, SQL statement, or `save` semantics shared absolutely across every datastore.

This lesson focuses on practical consequences: misclassification can pick the wrong write path, populate creation/modification metadata contrary to expectations, or cause version mechanisms to be applied on an inappropriate state. Conversely, correct classification still does not by itself guarantee that the transaction committed or that all conflicts were handled.

## 2. Recap Sufficient for Reading the Save Flow Accurately

### 2.1. "Not New" Is Not an Existence Query

State detection usually relies on the object's data and metadata: ID, version, `Persistable`, or a custom infrastructure strategy.

For example, in a model that only checks ID, a `null` reference ID usually causes the entity to be treated as new. A non-null ID causes it to be treated as not new, even though the application may have just issued the ID itself and never saved it once.

If the module applies a strategy prioritizing a reference version, an entity with a non-null ID yet a `null` version can still be treated as new.

Do not equate these results with the datastore having confirmed whether a record exists or not.

### 2.2. State Tables Must Be Tied to the Active Strategy

| Input Entity | Strategy Assumption | Typical Outcome |
|---|---|---|
| `null` ID, no version | ID check | New |
| Non-null ID, no version | ID check | Not new |
| Non-null ID, `null` wrapper version | Wrapper version prioritized | New |
| Non-null ID, non-null wrapper version | Wrapper version prioritized | Not new |
| Any ID, `Persistable.isNew()` returns `true` | Module delegates to `Persistable` | New |
| Any ID, `Persistable.isNew()` returns `false` | Module delegates to `Persistable` | Not new |

Wrappers and primitives must also be distinguished. A `Long` version with value `0L` is non-null; it is not equivalent to a `null` version. With JPA, primitive versions are not used as a newness signal equivalent to reference versions, because `0` can be a valid initial version.

Do not take one module's rules and apply them verbatim to every Commons repository.

## 3. Impact on `save`

### 3.1. The Classification Result Helps the Module Choose a Handling Path

In a standard JPA repository, the new/not-new result is used to choose between `EntityManager.persist` and `EntityManager.merge`. With other modules, the result may participate in choosing insert/update or another aggregate save flow.

Those terms do not replace the module's concrete contract:

- `merge` is not a guarantee that a record previously existed.
- `save` does not automatically have upsert semantics on every datastore.
- An entity treated as not new whose record is missing may fail, be recreated, or be handled with different semantics depending on the module/provider.
- An entity treated as new that carries an already-existing key may encounter a key collision.

Classification is only one input to the write flow. Datastore constraints, mapping metadata, transactions, and concurrency continue to determine the outcome.

### 3.2. Misclassification Does Not Always Throw the Same Exception

| Mismatch | Possible Consequence |
|---|---|
| Unsaved entity treated as not new | Picks update/merge path or another write mechanism inconsistent with creation intent |
| Persisted entity treated as new | Attempts to create another record, key collision, or unintended creation behavior |
| Entity loses ID across a copy | Next save keeps carrying the newness signal |
| Entity loses version via DTO | May alter state detection or lose concurrency information |

You must observe the module's real write path, rather than guessing from the method name `save`.

### 3.3. Always Keep the Returned Entity

```java
Article saved = articleRepository.save(draft);
```

The resulting entity may contain a new ID, version, and auditing metadata. It may also be a different instance, especially with immutable models or provider state-merging mechanisms.

If the code keeps using the old `draft`, it may retain a `null` ID/version or stale metadata. The next save will be classified from that old snapshot.

The `save` contract requires the caller to continue using the returned instance. This simultaneously affects state detection, auditing, and optimistic locking, not just getting an ID for a response.

## 4. Auditing: Creation Metadata and Modification Metadata

### 4.1. Properties Have Distinct Roles

Spring Data provides common auditing annotations:

| Annotation | Meaning |
|---|---|
| `@CreatedDate` | Creation timestamp per auditing lifecycle |
| `@LastModifiedDate` | Last modification timestamp per auditing lifecycle |
| `@CreatedBy` | Creating actor |
| `@LastModifiedBy` | Last modifying actor |

For actors, `AuditorAware<T>` can supply the current principal in synchronous models. Type `T` must match the actor property. Time-only auditing does not necessarily require an actor auditor.

Timestamps come from the time-providing mechanism used by infrastructure. When testing, a deterministic time source helps verify outcomes without waiting on the real wall clock.

These annotations require the module's auditing infrastructure to be enabled and configured. Merely putting annotations on fields does not turn on the entire auditing lifecycle by itself.

### 4.2. Creation and Modification Branches Do Not Do the Same Work

In a typical auditing setup, you can expect:

| Auditing Context | Creation Metadata | Modification Metadata |
|---|---|---|
| Create new | Populates creation time/actor | May populate at the same time, depending on configuration |
| Modify existing entity | Preserves creation info | Updates modification time/actor |

Settings such as whether to update modification metadata at creation time affect the outcome. Thus, a newly created record already having `lastModifiedAt` does not by itself prove it ever went through a business update.

In this article, examples assume modification metadata is also populated on creation. If your application is configured differently, adjust expectations accordingly.

### 4.3. State Detection and Auditing Can Connect in Multiple Ways

Commons infrastructure has a state-aware auditing handler, such as `IsNewAwareAuditingHandler`, to choose between marking creation or modification based on entity metadata.

A module or adapter can also orchestrate auditing via its own lifecycle. For example, JPA auditing hooks into JPA lifecycle callbacks; you should not describe every repository as calling the exact same `isNew` handler strictly once at the exact same moment.

Points to check in an application are:

1. Which component determines new entity status for the save operation?
2. Which component selects the creation/modification auditing branch?
3. At what moment do those components observe the entity's state?

The connection is real, yet the exact ordering and wiring mechanism belong to the module.

### 4.4. Misclassification Can Cause Auditing to Behave Unexpectedly

If an existing entity is routed into the creation branch, creation metadata may be populated again when the corresponding lifecycle runs. If the write operation subsequently fails, those changes may exist only in memory and not be committed.

Conversely, an entity never saved before that enters the modification branch may receive only modification metadata while creation metadata remains missing. With a write path capable of creating a record even when the entity is treated as not new, the outcome can be a new record lacking expected creation metadata.

You cannot conclude solely from `createdAt` or `updatedAt` on the object that the datastore successfully executed an insert or update.

## 5. Optimistic Locking: Verifying the Read Version

### 5.1. Version Is Not Just a Newness Signal

In modules that support optimistic locking via a version property, the version has two related roles:

- It can participate in detecting a new entity.
- It serves as information to verify whether the write is based on a still-valid version.

The second role handles the situation where multiple actors read the same state and overwrite one another.

Conceptual example:

```text
Current record: id = A1, version = 7

User A reads snapshot at version 7.
User B reads snapshot at version 7.

A writes successfully based on version 7 -> datastore moves to version 8.
B still writes based on version 7 -> no longer matches current state.
```

Without an appropriate concurrency mechanism, B's write can silently erase A's changes. Auditing metadata that merely records modifier/timestamp does not prevent this situation on its own.

### 5.2. Illustrating the Write Condition

With a relational model using optimistic locking, the condition can be envisioned as:

```sql
UPDATE article
SET title = :title,
    updated_at = :updatedAt,
    updated_by = :updatedBy,
    version = :nextVersion
WHERE id = :id
  AND version = :expectedVersion;
```

This illustrates the conditional logic, not a guarantee that every module/provider generates this exact SQL. Another datastore may use an equivalent conditional update operation.

When no record matches, infrastructure can report an optimistic locking failure. The cause could be that the version changed or that the record was deleted; the error does not by itself prove there were strictly two concurrent editors.

In the Spring ecosystem, the error may be represented as `OptimisticLockingFailureException` or a specific exception translated accordingly by the integration layer. Timing and exception details also depend on the module/provider.

### 5.3. There Is No Single Initial Version Shared Across All Stores

Do not manually assign version numbers from memory of another module. Supported version types, initial values, increment timing, and how new values are reflected back onto the resulting entity depend on the module.

Examples use `v0`, `v1` when referring to the first and next iterations. The numeric example `7 -> 8` only illustrates a version sequence, not a rule for what the very first version must equal.

Do not manually increment or reset version just to make a write operation "go through." Doing so can break snapshot-check semantics.

## 6. Illustrative Domain: Article with Version and Auditing

### 6.1. Entity Using Commons Annotations

The following example is for a module supporting the corresponding annotations and mapping. It is not a complete JPA entity configuration; if using JPA, entity/ID/version metadata must follow JPA and appropriate provider configuration.

```java
package com.example.articles;

import java.time.Instant;
import java.util.UUID;
import org.springframework.data.annotation.CreatedBy;
import org.springframework.data.annotation.CreatedDate;
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.LastModifiedBy;
import org.springframework.data.annotation.LastModifiedDate;
import org.springframework.data.annotation.PersistenceCreator;
import org.springframework.data.annotation.Version;

public class Article {

    @Id
    private UUID id;

    @Version
    private Long version;

    private String title;

    @CreatedDate
    private Instant createdAt;

    @LastModifiedDate
    private Instant updatedAt;

    @CreatedBy
    private String createdBy;

    @LastModifiedBy
    private String updatedBy;

    @PersistenceCreator
    public Article(
            UUID id,
            Long version,
            String title,
            Instant createdAt,
            Instant updatedAt,
            String createdBy,
            String updatedBy) {
        this.id = id;
        this.version = version;
        rename(title);
        this.createdAt = createdAt;
        this.updatedAt = updatedAt;
        this.createdBy = createdBy;
        this.updatedBy = updatedBy;
    }

    public static Article draft(String title) {
        return new Article(
                UUID.randomUUID(), null, title,
                null, null, null, null);
    }

    public void rename(String title) {
        if (title == null || title.isBlank()) {
            throw new IllegalArgumentException("title must not be blank");
        }
        this.title = title;
    }

    public UUID getId() {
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

    public Instant getUpdatedAt() {
        return updatedAt;
    }

    public String getCreatedBy() {
        return createdBy;
    }

    public String getUpdatedBy() {
        return updatedBy;
    }
}
```

Here the ID is assigned by the application before saving, while the initial version is `null`. In a module applying a wrapper-version-first strategy, `draft` is still treated as new despite having a non-null UUID.

The example assumes the module supports the ID type, field mapping, version, and auditing in use. The creator also needs appropriate parameter name metadata. No datastore or auditing handler is turned on automatically just by this Java class.

### 6.2. Repository and Actor Source

The repository builds on the shared abstraction:

```java
package com.example.articles;

import java.util.UUID;
import org.springframework.data.repository.CrudRepository;

public interface ArticleRepository
        extends CrudRepository<Article, UUID> {
}
```

To illustrate a `String` auditing principal, an actor source might take the shape:

```java
AuditorAware<String> exampleAuditor =
        () -> Optional.of("editor-01");
```

The snippet illustrates the contract and needs the corresponding `AuditorAware` and `Optional` imports. In an application, the actor source must be registered per the module's auditing configuration and drawn from an appropriate context. A hardcoded string is suitable only for examples or controlled tests.

If no actor is provided at a given time, do not automatically expect creator/modifier properties to contain a username. Define clearly how system, unauthenticated, or background operations are handled.

## 7. Tracing a Successful Create-and-Edit Cycle

Assumptions:

- The module recognizes a `null` wrapper version as the newness signal.
- Auditing is enabled, with a time source and actor source.
- Modification metadata is also populated at creation time.
- Operations in the example complete and commit successfully.

### 7.1. Creating an Article

```java
Article draft = Article.draft("Spring Data Commons");
Article saved = articleRepository.save(draft);
```

Conceptual state:

| Moment | Version | Creation Metadata | Modification Metadata |
|---|---|---|---|
| Draft | `null` | Not set | Not set |
| Committed creation result | `v0` | `t1`, `editor-01` | `t1`, `editor-01` per config assumption |

The initial version value is managed by the module. Simply seeing fields populated in memory before commit is not enough to assert the final row occurred.

### 7.2. Editing the Article

```java
Article current = articleRepository.findById(saved.getId())
        .orElseThrow(() -> new IllegalArgumentException("Article not found"));

current.rename("State detection in Spring Data");
Article updated = articleRepository.save(current);
```

With modifying actor `editor-02`, time `t2`, and a valid write:

| State After Commit | Expected Value |
|---|---|
| ID | Retains the article's identity |
| Version | Next value issued by the module |
| `createdAt`, `createdBy` | Remains the original creation metadata |
| `updatedAt`, `updatedBy` | Reflects the successful modification |
| `title` | New title |

This table describes the expected outcome of a proper configuration. It does not mandate whether auditing runs before or after every version initialization step across all modules.

## 8. When Two Edits Compete

### 8.1. Same Input Version, Only One Write Remains Valid

Using two independent snapshots of the same article:

```text
A: id = A1, version = 7, title = "Original title"
B: id = A1, version = 7, title = "Original title"

A changes title -> "Version A".
B changes title -> "Version B".

A saves and commits successfully -> version 8.
B saves with expectedVersion = 7 -> conflict.
```

If optimistic locking is properly enforced by the module, A's successful state is not silently overwritten by B using a stale snapshot.

### 8.2. Auditing of a Failed Attempt Is Not Committed History

Before the write step detects a conflict, the pipeline may have already updated `updatedAt` or `updatedBy` on snapshot B. After the error, B may retain those values in memory.

That does not mean the datastore recorded a successful edit by B. Distinguish:

- Metadata prepared for a write attempt.
- Metadata of state actually persisted and committed.

Auditing on an entity typically represents creation/modification info of the current state. It does not automatically build a full history of every attempt, every past version, and every failure.

### 8.3. Do Not Mechanically Retry the Stale Snapshot As-Is

Calling `save(B)` again with the old version does not resolve the conflict on its own. Depending on business rules, the application needs to report the conflict, reload state, or recompute changes on the fresh snapshot.

Retrying is only appropriate when the operation has clear semantics and can be reapplied safely. A command overwriting the entire content from a stale screen differs from an additive operation with specific merge rules.

Do not reset B's version to `null` to force it through the creation branch. That changes the operation type rather than resolving contention.

## 9. How Wrong State Detection Throws All Three Mechanisms Out of Alignment

### 9.1. Existing Entity Where `isNew` Always Returns `true`

Suppose an entity implements `Persistable` and the new flag is not transitioned properly after reading/saving.

Possibilities to check:

- The repository takes the creation path instead of the existing-entity path.
- If auditing relies on the same newness signal, creation metadata may be populated again.
- The insert path cannot substitute for a version-conditional update.
- The datastore may block via a unique key before changes are committed.

Do not interpret the absence of an optimistic locking error as meaning updates are protected: the write may never have entered the update path that checks version.

### 9.2. New Entity Where `isNew` Returns `false`

A common example is an application-pre-assigned ID, no suitable version metadata, and an ID-only strategy.

The repository may pick the not-new entity handling path. Auditing may pick the modification branch or be coordinated differently per module lifecycle. If the write path can create a record, creation metadata may not match expectations; if the write path requires an existing record, the operation may fail.

There is no single outcome shared across all stores. What needs fixing is the state policy and configuration matching the application's ID strategy.

### 9.3. Update DTO Drops the Version

A request contains an ID and new title. The mapper constructs a new `Article` with a `null` version and all auditing metadata `null`.

With a wrapper-version-first strategy, the object may be treated as new. With another write path, missing creation info might even be copied into stored state if mapping allows it.

Auditing is not a mechanism that automatically re-queries `createdAt`/`createdBy` lost by a DTO. A normal modification branch is not tasked with restoring every field already sitting in the datastore.

The update flow should clearly establish the source of the ID, expected version, and system-managed fields. Do not copy the entire request onto an entity and expect callbacks to repair every discrepancy.

### 9.4. Immutable Copy Drops Metadata

A wither that keeps only the ID and title while resetting version, creation timestamp, and creator to defaults can break all three mechanisms:

1. Lost version alters state detection.
2. Creation metadata is not preserved.
3. Expected version for optimistic locking is no longer right.

With immutable models, every copy must retain unchanged state. After `save`, always use the resulting entity with the latest ID/version/auditing.

## 10. Updates from Clients: Newly Read Version Is Not Necessarily the Version the Client Saw

### 10.1. A Business Bug Even When Datastore Locking Works

The client reads version `4`. While the client is editing, someone else updates it to version `5`.

If the service receives the old request, loads version `5`, ignores that the client was basing edits on version `4`, and applies all old content onto the newly read entity, the save can succeed with expected version `5`.

Optimistic locking in the datastore still worked properly: it protected the window from reading version `5` to writing. However, the application dropped the condition that the client only agreed to edit based on version `4`.

You must distinguish the client's snapshot from the snapshot the service just loaded.

### 10.2. Checking Expected Version Per Update Contract

An illustrative flow in the service:

```java
public Article updateTitle(
        UUID id,
        Long expectedVersion,
        String title) {
    Objects.requireNonNull(expectedVersion, "expectedVersion");

    Article current = articleRepository.findById(id)
            .orElseThrow(() ->
                    new IllegalArgumentException("Article not found"));

    if (!Objects.equals(current.getVersion(), expectedVersion)) {
        throw new IllegalStateException("Article has changed");
    }

    current.rename(title);
    return articleRepository.save(current);
}
```

This snippet illustrates application logic and needs the corresponding Java imports and module-appropriate transactions. The business exception can be replaced with the application's conflict type.

The first comparison validates the client's snapshot. `@Version` in the datastore is still needed to protect against changes occurring after the comparison but before the write.

Do not treat a Java version check as a substitute for a conditional write operation in the datastore.

## 11. Transactions, Flushing, and When Results Are Received

### 11.1. `save` Returning Is Not Necessarily the Final Commit Point

Some modules/providers defer writes or conflict checks until flush/commit. With JPA, this is a particular difference to watch when reading logs or catching exceptions.

An entity having an ID/version/auditing in memory does not prove the transaction committed. If the transaction rolls back, that Java state may not automatically revert to its pre-write-attempt values.

Therefore, do not take a timestamp just populated by a callback as confirmation that data is durable.

### 11.2. Catch Errors at the Right Boundary

If an exception only arises when the transaction completes, a `try` block around just the `save` call inside a method with an outer transaction may not see the error there yet.

The application needs to place error mapping and outcome handling at a boundary suited to the actual transaction mechanism. Do not assume every module throws optimistic locking exceptions synchronously right at the Java `save` statement.

### 11.3. Actors and Timestamps Also Have Context

Auditing needs an actor/time source valid at the moment the lifecycle runs. In background or reactive processing, do not assume a request's user context propagates across every thread.

Reactive modules can use the corresponding reactive actor mechanism. Relying on another thread's thread-local will not automatically supply the right auditing principal.

This is why actor metadata must be verified in the real pipeline, rather than only testing that a standalone auditor bean returns the right name.

## 12. Not Every Write Path Goes Through the Same Lifecycle

A custom repository fragment may call a datastore client directly. A bulk update or manual update command may not materialize entities and may not go through the same auditing/version callbacks as normal `save`.

If choosing such a write path, clearly define:

- Where is modification metadata updated?
- Is creation metadata preserved?
- Is the expected-version condition included in the write operation?
- By what mechanism is the new version updated?
- How is a zero-matching-records result handled?

Do not conclude that simply putting `@LastModifiedDate` and `@Version` on a class gives every custom write command those two behaviors automatically.

Similarly, a read projection containing only ID and title does not automatically become a complete entity ready to save back. Derived queries, pagination, or Query by Example solve reading/selecting data, not restoring lifecycle metadata for an object constructed afterward.

## 13. Diagnostic Workflow for an Unexpected Save

Trace a specific entity through the following points:

1. **Before `save`:** ID, version, `Persistable.isNew()` result if present, auditing fields, and where the object was built.
2. **Module strategy:** which component classifies new/not-new, and does version take precedence?
3. **Auditing lifecycle:** is auditing enabled, which branch is picked, and where do actor/timestamps come from?
4. **Write path:** which persist/merge, insert/update, upsert, or custom operation was actually called?
5. **Write result and transaction:** were there key collisions, version mismatches, deleted records, or rollbacks?
6. **Retained entity:** does code continue from the `save` result or from an old snapshot?

Quick reference table:

| Symptom | Priority Question |
|---|---|
| `createdAt` changes after every edit | Was the entity treated as new or did a mapper overwrite metadata? |
| New entity only has `updatedAt` | Did it enter the modification branch or is another auditing config in effect? |
| `updatedAt` changed on object yet datastore unchanged | Did the write fail, not flush yet, or roll back? |
| Has ID yet still tries to create new | Is wrapper version `null` or does `Persistable` return `true`? |
| Update from request causes key collision | Did the DTO drop version and change state detection? |
| Client's stale snapshot goes undetected | Does the service verify the client's expected version? |
| Has `@Version` yet custom update overwrites data | Does the write path actually include the version condition? |
| Actor metadata is empty | Does the actor source work properly in the current lifecycle/context? |

Do not fix this by removing `@Version`, always returning `false` from `isNew`, or resetting metadata before every save. Those changes can hide symptoms while breaking semantics.

## 14. Meaningful Verification

### 14.1. Testing Create Then Edit

With an appropriate test module and datastore:

1. Create a new entity per the application's ID policy.
2. Save and complete the transaction.
3. Reload to confirm ID/version/creation metadata are right.
4. Change to a controlled actor and time, edit the data.
5. Save, commit, then reload.
6. Confirm creation metadata was preserved, modification metadata reflects the edit, and version transitioned per the module contract.

There is no need to use `sleep` to create time gaps in tests. If infrastructure allows configuring a time source, supply deterministic values for each phase.

### 14.2. Testing Conflicts with Two Independent Snapshots

Load the same entity into two independent contexts or transactions appropriate for the module. With JPA, avoid accidentally receiving the same managed instance from one persistence context and mistaking it for two snapshots.

Let the first snapshot write and commit successfully. Then try saving the second snapshot with the stale version. Confirm:

- The module reports a conflict per its contract.
- The first attempt's successful data was not overwritten.
- Committed modification metadata still corresponds to the successful attempt.
- The failed snapshot in memory is not mistaken for persisted state.

### 14.3. Testing Error-Prone State Signals

| Case | What to Prove |
|---|---|
| Application-assigned ID, `null` version | Module strategy detects creation properly |
| Update DTO loses version | Application catches or avoids constructing wrong state |
| `Persistable` with lifecycle flag | After read/save, `isNew` result matches design |
| Immutable entity | Copies retain ID, version, and required metadata |
| Direct/bulk update | Auditing and concurrency are handled along that write path |
| Rollback | In-memory metadata is not mistaken for committed data |

Mock repositories are useful for verifying that a service retains the `save` result or passes the expected version. They do not prove the real module runs auditing callbacks, increments versions, or translates exceptions at commit as expected.

## 15. Case Studies

### Case 1: `createdAt` Keeps Getting Reset

An entity implements `Persistable`, yet `isNew()` always returns `true`. After an edit, the in-memory object has a new `createdAt` and the write operation hits a key error.

Separate the two issues: why the lifecycle can enter the creation branch, and why a freshly changed timestamp is not proof a new record committed. Propose how to manage state after read/save according to the module in use.

### Case 2: Edit Request Has ID but `null` Version

The application uses a wrapper-version-first strategy. The mapper receives an edit request and constructs an entity with the existing ID, while version and creation metadata are both `null`.

Explain why a non-null ID is not enough to enter the desired flow. Redesign the update contract to preserve expected version and system-managed metadata.

### Case 3: Timestamp Updated Yet Write Rejected

Two version `7` snapshots are edited concurrently. Snapshot A succeeds, snapshot B fails, yet `updatedAt` on B has been modified.

Identify which metadata reflects committed state. Explain why entity auditing is not a history of every edit attempt and why resetting B's version is not a way to resolve the conflict.

### Case 4: Service Reads Fresh Version Then Writes Content from a Stale Screen

The client sends expected version `4`; the datastore is already at version `5`. The service loads version `5`, ignores the client version, applies the stale content, and saves successfully.

Point out the window that datastore optimistic locking protected and the business condition the service dropped. Add expected-version checking while keeping the datastore's version mechanism to guard against contention after the check step.

## 16. Key Takeaways

- State detection affects the `save` path; concrete write semantics belong to the storage module.
- Auditing distinguishes creation and modification by lifecycle, yet not every module uses the same callback order or the same handler.
- Creation metadata usually needs to be preserved on edits; auditing does not automatically restore data that DTOs or copies dropped.
- Version can serve as both a newness signal and an optimistic locking condition; do not reset or manually increment it to force operations to succeed.
- A changed timestamp or version in memory does not prove a transaction committed.
- Always continue from the entity returned by `save` to retain the snapshot with the latest metadata.
- The client's expected version and the version just read in the service are two pieces of information that must be kept distinct.
- Custom/bulk writes must be verified separately for auditing, version conditions, and write outcomes.