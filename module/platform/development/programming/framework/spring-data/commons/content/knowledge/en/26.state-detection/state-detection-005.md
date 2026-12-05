# Persistable<T> and isNew

An entity having an ID does not mean it has already been persisted. This often happens when the application assigns a UUID, business code, or another identifier before calling the repository. If the state detection mechanism only looks at a non-null ID, it may treat a freshly created object as an already-existing object.

`Persistable` allows an entity to proactively supply the answer to "should this object be treated as new on the current persistence path?". In return, the application must keep that answer accurate throughout the lifecycle of creation, reloading, and saving data.

This lesson belongs to the **State Detection** chapter of **Spring Data Commons**. The focus is on the `Persistable` and `isNew()` contract, extending repository behavior with state metadata, and the differing limits across storage modules.

## 1. The Type Parameter Is the ID Type

The interface used in applications resides in the package:

```java
org.springframework.data.domain.Persistable
```

The concise form of the contract is:

```java
public interface Persistable<ID> {
    ID getId();
    boolean isNew();
}
```

In `Persistable<T>`, the type parameter `T` is **the type of the identifier**, not the entity type. Therefore, an entity with a `String` ID implements:

```java
public class AssignedItem implements Persistable<String> {
    // ...
}
```

Do not write `Persistable<AssignedItem>` just because the entity class is named `AssignedItem`.

The two methods handle two distinct responsibilities:

| Method | Meaning |
| --- | --- |
| `getId()` | Returns the object's identifier per the entity contract |
| `isNew()` | Supplies the new-state detection result to infrastructure that supports `Persistable` |

Depending on the ID assignment strategy, `getId()` may return `null` before saving. With application-assigned IDs, it may be non-null as soon as the object is created. Nullability annotations on the API depend on the version; do not infer state solely from the fact that the concise signatures in this article do not display annotations.

## 2. isNew Is Not an Existence Query

`isNew()` is a state decision provided by the object or the application's strategy. It does not query the database to see whether a record exists yet.

Keep these distinctions clear:

```text
Having an ID               is different from Already persisted
isNew() == false           is different from Confirmed that the record currently exists
isNew() == true            is different from Successfully reserved an ID in the database
Object with mutated data   is different from New object
Object managed by JPA      is different from The only outcome inferable from isNew()
```

Example:

```java
String id = java.util.UUID.randomUUID().toString();
AssignedItem item = AssignedItem.create(id, "New item");
```

This object already has an ID, yet has not been saved. Conversely, an entity read from the datastore remains an existing entity even though its business properties were just modified in memory.

`isNew()` also does not replace JPA's managed or detached state, dirty checking, optimistic locking, or update authorization checks. Those are separate mechanisms that may participate alongside a save operation.

## 3. When Implementing Persistable, the Application Takes On Extra Responsibility

On repository or mapping paths that support this mechanism, Spring Data delegates determining whether an entity is new to `Persistable.isNew()` instead of only applying that path's default metadata strategy.

The default strategy may inspect the ID, a version property, or other metadata depending on the module. You should not describe all stores with a single formula like "null ID is new, non-null ID is old."

When actively implementing `Persistable`, you must fully answer:

1. Does a newly created object return `true`?
2. Does an object read from the store return `false`?
3. After a new save, when does the state transition to `false`?
4. If `save` returns a different instance, which instance does the application continue using?
5. If the write operation or transaction fails, is the object in memory still suitable for reuse?

Spring Data Commons defines the shared contract. It does not provide a single flag-flipping mechanism that is automatically right for every module, every callback, and every transaction type.

### 3.1. Why Checking Only the ID Is Sometimes Not Enough

An implementation like the following still depends entirely on the ID:

```java
@Override
public boolean isNew() {
    return id == null;
}
```

It may suit a specific ID strategy, but it does not solve the case where the application assigns the ID before saving. In that case, a new object with a non-null ID will return `false`.

If the module's default strategy already meets your needs, there is no reason to implement `Persistable` just to repeat the same check. Only choose this abstraction when the application has an explicit state contract to provide.

## 4. Design the Lifecycle Before Writing the Flag

With application-assigned IDs, a common model is:

```text
Factory creates a new entity
        |
        v
isNew = true
        |
        | Persist as new via the module's persistence path
        | Update state at the chosen lifecycle point
        v
isNew = false

Read an existing entity from the store
        |
        v
isNew = false
```

This flag is persistence lifecycle metadata, not a business status such as `DRAFT`, `APPROVED`, or `ARCHIVED`.

An order in business status `DRAFT` may have already been saved multiple times and must return `isNew() == false`. Conversely, a freshly created object may carry a different business status while still not yet saved.

### 4.1. State Must Be Stable Under Read-Only Inspection

Infrastructure may query `isNew()` multiple times—for example, in the repository and in an auditing component that uses state detection. There is no contract guaranteeing the method is called strictly once per save.

Therefore, avoid implementations with side effects:

```java
@Override
public boolean isNew() {
    boolean result = newEntity;
    newEntity = false;
    return result;
}
```

Merely checking the flag changed the outcome for the next call. A logging statement or callback could cause the repository to take a different branch.

`isNew()` should be a fast read, stable within the same lifecycle state, and perform no I/O.

## 5. Example Using a Creation Factory and Reconstruction Persistence Constructor

The following example is suited to illustrating a module that supports constructor mapping and `Persistable`. It separates the creation path from the path that reconstructs an object already present in the store.

```java
import java.beans.ConstructorProperties;
import java.util.Objects;

import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.PersistenceCreator;
import org.springframework.data.annotation.Transient;
import org.springframework.data.domain.Persistable;

public final class AssignedItem implements Persistable<String> {

    @Id
    private final String id;
    private final String label;

    @Transient
    private boolean newEntity;

    @PersistenceCreator
    @ConstructorProperties({"id", "label"})
    private AssignedItem(String id, String label) {
        this.id = Objects.requireNonNull(id, "id is required");
        this.label = Objects.requireNonNull(label, "label is required");
        this.newEntity = false;
    }

    public static AssignedItem create(String id, String label) {
        AssignedItem item = new AssignedItem(id, label);
        item.newEntity = true;
        return item;
    }

    @Override
    public String getId() {
        return id;
    }

    public String getLabel() {
        return label;
    }

    @Override
    @Transient
    public boolean isNew() {
        return newEntity;
    }

    public void markPersisted() {
        this.newEntity = false;
    }
}
```

Key points to read accurately:

- `create(...)` is the application's creation path, so it explicitly sets the flag to `true`.
- The persistence constructor builds the reconstructed object with the flag set to `false`. This works only when the module actually uses this creator for materialization.
- The flag is not a required parameter in constructor mapping, because it is not persisted data.
- `markPersisted()` is an application method, not a callback that Commons discovers and invokes by name.
- The application still has to integrate calling `markPersisted()` at a lifecycle point appropriate for the store and transaction.

This snippet is not a complete configuration for every datastore. The store must have suitable mapping, recognize the creator, and use `Persistable` on the save path in question. Do not use a private constructor and Commons annotations here as a substitute for JPA entity rules.

### 5.1. The Save Path Needs to Handle the Returned Result as Well

Conceptually, a synchronous path may need to transition state after the repository finishes the corresponding save operation:

```java
AssignedItem saved = repository.save(item);
// At the lifecycle point chosen and verified by the application:
saved.markPersisted();
return saved;
```

This snippet illustrates state-management responsibility; it does not promise that `save` already equals transaction commit. If the store already has a callback handling the flag, there is no need to duplicate manual management without reason.

`CrudRepository.save(...)` may return an instance different from the input object. The returned instance may also contain an ID, version, or values updated by infrastructure. Keep working with the saved result; do not assume the input object's flag and all data were synchronized.

With the reconstruction constructor setting the flag to `false` in the example, copies produced by mapping must be understood along the exact execution path. Integration tests must verify the actual instance and when state changes, rather than inferring solely from factory code.

### 5.2. If Using a Default True Flag, Handle It After Reading

Another design initializes the flag to `true`:

```java
@Transient
private boolean newEntity = true;
```

This approach is convenient for the creation path, but has a trap: materialization may also create instances with the flag set to `true`. Without a transition step after reading, entities fetched from the store still claim to be new.

When choosing that design, you must have a lifecycle callback or suitable reconstruction mechanism so the flag becomes `false` on loaded entities. JPA has a dedicated callback pattern shown later; do not copy JPA annotations verbatim into another store and expect them to work.

## 6. @Transient Must Match the Mapping System

The `newEntity` flag is usually not business data to be saved. When property access is used, the `isNew()` method may also be viewed as a property under bean-access rules.

Therefore, exclude this state metadata from mapping properly:

| Context | Mechanism to Distinguish |
| --- | --- |
| Spring Data mapping using the corresponding Commons annotation | `org.springframework.data.annotation.Transient` |
| JPA entity | `jakarta.persistence.Transient` in a Jakarta-based JPA setup |
| Java serialization | The `transient` keyword has its own role |
| JSON or another serializer | Has its own configuration mechanism; persistence transient does not automatically govern all serialization behavior |

Do not treat same-named annotations as interchangeable. In particular, if property access is configured, ensure `isNew()` does not accidentally become a property persisted by the mapping layer.

Nor should you accept the `newEntity` flag directly from a request and trust it as an infrastructure decision. An input DTO describing a create or update command helps the application proactively construct the right object and lifecycle state.

## 7. Specific Pattern for Spring Data JPA with Application-Assigned IDs

Spring Data JPA can use `Persistable.isNew()` to decide whether to call `EntityManager.persist(...)` or `EntityManager.merge(...)` in the standard repository implementation.

A commonly used pattern sets the transient flag initially to `true` and flips it to `false` via JPA callbacks after persist or after load:

```java
import jakarta.persistence.MappedSuperclass;
import jakarta.persistence.PostLoad;
import jakarta.persistence.PostPersist;
import jakarta.persistence.Transient;

import org.springframework.data.domain.Persistable;

@MappedSuperclass
public abstract class AssignedIdEntity<ID> implements Persistable<ID> {

    @Transient
    private boolean newEntity = true;

    @Override
    @Transient
    public boolean isNew() {
        return newEntity;
    }

    @PostPersist
    @PostLoad
    protected void markNotNew() {
        this.newEntity = false;
    }
}
```

A concrete entity can supply the ID:

```java
import java.util.Objects;

import jakarta.persistence.Entity;
import jakarta.persistence.Id;

@Entity
public class PurchaseOrder extends AssignedIdEntity<String> {

    @Id
    private String id;

    private String description;

    protected PurchaseOrder() {
    }

    public PurchaseOrder(String id, String description) {
        this.id = Objects.requireNonNull(id, "id is required");
        this.description = description;
    }

    @Override
    public String getId() {
        return id;
    }

    public String getDescription() {
        return description;
    }
}
```

The example uses field access via `@Id` placement, has a no-arg constructor for JPA, and uses `jakarta.persistence` annotations. Projects on a different dependency ecosystem must follow the exact API supported by their JPA stack.

Role of the callbacks:

- `@PostPersist`: flips the flag after JPA's corresponding persist event.
- `@PostLoad`: ensures entities read from the database do not retain the `true` flag from instance creation.

JPA callbacks do not run automatically for an object created by the application with `new`, nor are they automatically interpreted by Spring Data JDBC or MongoDB as callbacks of those stores.

### 7.1. persist and merge Are Not Synonyms for INSERT and UPDATE

In standard JPA repositories:

```text
isNew() == true  -> chooses persist
isNew() == false -> chooses merge
```

Do not simplify this to "`true` is always an immediate INSERT statement, `false` is always an UPDATE statement." SQL timing depends on the persistence context and flush; `merge` has its own JPA and provider semantics.

For an object with an ID that has no corresponding row yet, `merge` may lead to an extra read, a new write, or an error depending on mapping, version, and provider rules. Conversely, calling `persist` for an already-existing ID can cause an error at write or flush time.

`Persistable` supplies state information for the repository path; it does not rewrite JPA semantics.

### 7.2. @PostPersist Is Not a Commit Notification

A callback may flip the flag to `false` while the transaction has not yet committed. If the transaction rolls back afterward, the state in memory does not necessarily revert to `true`.

Do not reuse an object after a failed transaction assuming the infrastructure restored all transient fields. For a retry, you need an explicit strategy: reconstruct the object from the business command, reload the necessary state, or coordinate state with the transaction.

If the application requires marking only after a successful commit, you must design corresponding transaction integration. Do not reinterpret `@PostPersist` as meaning "durably committed in the database."

## 8. Differences Across Storage Modules

Commons supplies the contract, while the module decides how the state detection result is used.

| Module or Context | Typical Role of State Detection | Limits to Remember |
| --- | --- | --- |
| Standard Spring Data JPA repository | Chooses `persist` or `merge` | SQL, flush, managed state, and merge depend on JPA/provider |
| Spring Data JDBC | Participates in choosing new-save vs. aggregate-update path | No persistence context or dirty checking like JPA |
| Spring Data R2DBC | Participates in choosing insert or update on the corresponding save path | Reactive execution and callbacks per module |
| Standard Spring Data MongoDB repository | Can choose insert for new entities and save path for not-new entities | Unversioned save can carry upsert semantics; versioning has its own rules |
| Explicit insert/update API or custom fragment | Follows that API's concrete implementation | Do not assume every API checks `isNew()` |

An entity returning `false` does not mean every store will require the record to exist in the same way. In particular, upsert semantics in a document store are not equivalent to JPA `merge` or a relational module's update.

`saveAll(...)` may also use a batch path or its own optimization. Do not design flags assuming each element is guaranteed to go through the exact `save(...)` method the application is observing.

With reactive APIs, creating a `Mono` or `Flux` does not mean the write operation has executed successfully. Do not mark an entity as saved just because the method returned a publisher. State transitions must tie to the appropriate lifecycle and completion signals, while also accounting for reactive transactions if present.

## 9. Auditing, Version, and State Detection

### 9.1. Auditing May Need to Know Whether an Entity Is New or Existing

Auditing paths that support state detection can use this information to distinguish new writes from updates. In that case, a wrong flag can affect how metadata such as creation or modification timestamps are set.

If you flip the flag to `false` before auditing checks whether the entity is new, creation metadata may not be populated as expected. If an existing entity still returns `true`, the processing path may apply behavior meant for new entities.

Callback ordering and auditing behavior must be verified per module. Do not attach an arbitrary callback and assume it always runs before or after every store component.

### 9.2. Persistable Does Not Replace Optimistic Locking

`@Version` and `isNew()` answer different questions:

- `isNew()` supplies the new-entity decision on the active state detection path.
- Version supports detecting concurrent updates in modules with that feature, and can participate in the default state detection strategy.

Once a module has delegated to `Persistable`, understand that the application's flag must stay consistent with entity state; do not expect version to automatically fix a broken `isNew()` that always returns the wrong answer.

Also do not manually assign versions or reset flags to evade optimistic locking errors. Those errors must be handled according to the business and store concurrency contract.

## 10. Common Broken Implementations

### 10.1. Always Returning true

```java
@Override
public boolean isNew() {
    return true;
}
```

Reloaded objects are also treated as new. A subsequent save may enter an inappropriate insert or persist path and hit an identifier conflict.

### 10.2. Always Returning false

```java
@Override
public boolean isNew() {
    return false;
}
```

Every newly created object is sent down the path meant for not-new entities. One store might update zero matching rows; another store might merge or upsert. The fact that an operation still appears to succeed does not prove the state contract is right.

### 10.3. Marking Not New Before save

```java
item.markPersisted();
repository.save(item);
```

The flag already changed before the repository made its decision. For an entity needing a new write, this can send `save` directly down the wrong branch.

### 10.4. Calling a Repository Inside isNew

```java
@Override
public boolean isNew() {
    return !repository.existsById(id);
}
```

This design turns a state check into I/O, potentially generating extra queries and circular dependencies. It also does not guarantee atomicity:

```text
Thread A: checks that ID does not exist
Thread B: checks that ID does not exist
Thread A: inserts
Thread B: inserts with the same ID
```

Unique constraints, transactions, and store conflict-handling mechanisms are still required. An `existsById` call before save does not create a lock guaranteeing the entity will be written as intended.

If the use case needs an upsert or conditional update, use the appropriate API and concurrency contract instead of hiding them inside `isNew()`.

### 10.5. Copying or Deserializing While Forgetting the State Contract

A reconstruction constructor, copy utility, or serializer may create an object with a different default flag than the original object. Decide clearly whether it is:

- A copy of an existing entity.
- A new entity with a new ID.
- A command or DTO that is not yet an entity.

Do not reuse the same copy path for all three meanings and expect the infrastructure to guess.

## 11. Matrix of ID and isNew

This matrix helps examine the state an object declares, not a table guaranteeing SQL results:

| ID | `isNew()` | Interpretation and What to Check |
| --- | --- | --- |
| Null | `true` | May be a new entity awaiting a store-assigned ID, if that strategy is supported |
| Non-null | `true` | Typical case of a new entity with an application-assigned ID |
| Non-null | `false` | May be an existing entity; the flag does not by itself prove the record is in the store |
| Null | `false` | Usually worth checking because the not-new entity path lacks an identifier; specific handling depends on the store |

In the `AssignedItem` example, the ID is required to be non-null because the application chose a self-assigned ID strategy. That is the example's contract, not a general requirement that every `Persistable` must have an ID as soon as it is created.

If version metadata, ID, and flag represent contradictory states, revisit the object creation or reconstruction path instead of patching individual conditions to force `save` to run.

## 12. Two-Layer Verification

### 12.1. Testing the In-Memory Contract

With the article's factory model, meaningful behaviors include:

```java
AssignedItem item = AssignedItem.create("ITEM-42", "Keyboard");

assertEquals("ITEM-42", item.getId());
assertTrue(item.isNew());
assertTrue(item.isNew()); // Reading again does not alter state.

item.markPersisted();

assertFalse(item.isNew());
assertFalse(item.isNew());
```

The assertions are examples for a testing framework such as JUnit. They verify the object's contract, not yet whether the repository uses the flag or whether callbacks are properly registered.

### 12.2. Integration Testing Through the Project's Real Repository and Store

Important scenarios:

| Scenario | What to Verify |
| --- | --- |
| Create new with non-null ID | Save path suited for new entities is used |
| Read persisted entity | Object returns `isNew() == false` |
| Re-save existing entity | Does not accidentally choose the new-write path |
| Save returns a different instance | Application uses the exact result and its state |
| Write fails or transaction rolls back | In-memory state is not reused without control |
| Auditing or version present | Metadata is handled consistently with actual lifecycle |
| Two creations using the same ID | Conflict is handled by data and store contracts |

With JPA, verify that the read path actually happens. Calling `findById` within the same persistence context may return the currently managed instance instead of materializing a new instance. To test `@PostLoad`, structure the test so the entity is loaded along the expected lifecycle, such as through a suitable fresh context.

With constructor mapping, verify that infrastructure actually chooses the creator intended for reconstruction. With reactive APIs, test after the publisher executes and at the proper transaction boundary.

Do not check only that "save does not throw." Merge or upsert can mask a state decision different from your original intent; confirm that the data, state, and execution path make sense for the module in use.

## 13. Hands-On Exercise

In a project with a chosen storage module:

1. Create an entity whose ID is assigned by the application before save.
2. Identify the module's default newness strategy and see whether it fits.
3. Implement `Persistable` with the ID type as the type parameter.
4. Design the creation path, read path, and post-write flag transition point; exclude the flag from persistence mapping.
5. Verify that a new entity has an ID yet still returns `true`, while a reloaded entity returns `false`.
6. Re-save the existing entity and confirm it does not accidentally pick the new-write path.
7. Trigger a write error or rollback, then explain why you must not assume the in-memory object reverted to its initial state.
8. If using JPA, test both `@PostPersist` and `@PostLoad`; if using another store, choose that module's own lifecycle mechanism.

`Persistable` is useful when the application knows new state under a clearer contract than default metadata checking. To use it properly, `isNew()` must reflect object lifecycle, remain side-effect-free on reads, and always be understood alongside the store's persistence semantics.