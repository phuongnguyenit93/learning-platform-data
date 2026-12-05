# Primitive Types, Wrapper Types, and Null or Zero Values

When calling `save`, a repository often has to decide whether an object is being treated as new or already existing. This decision can be based on the identifier, version, or a strategy supplied by the application. Therefore, choosing between `long` and `Long` is not merely a Java syntax detail: it affects which states metadata can represent.

A `long` field always holds a numeric value and defaults to `0`. A `Long` field can be `null`, `0L`, or another value. In Spring Data's state detection strategies, these three cases do not necessarily share the same meaning.

This lesson focuses on how to distinguish them, the order in which ID and version are evaluated, and the boundary between Commons' shared strategy and how a specific module such as Spring Data JPA applies new-entity detection.

## 1. "Treated as New" Is Not a Database Check Result

State detection is typically an evaluation of metadata and the values currently held in the object:

```text
Entity type + metadata + current values
                  ↓
            isNew decision
                  ↓
     Module selects persistence path
```

It is not automatically equivalent to:

```text
SELECT ... to check whether the record exists
```

For example:

- An object with an application-pre-assigned ID may still have never been saved.
- An object with an ID equal to `0` can represent a valid record if the data domain allows it.
- An object with a `null` version may be treated as new by the detection strategy, even if the database already has a record with that ID.
- An object just created with `new` is not necessarily detected as new by the repository.

Therefore, two questions must be kept separate:

| Question | Source of Answer |
| --- | --- |
| Does the repository's strategy currently treat this object as new? | Metadata, Java types, and property values |
| Does the record actually exist in the store? | Actual data state and store operation outcome |

An `isNew = true` result does not guarantee that an insert will succeed. Unique constraints, concurrent contention, or duplicate data can still cause the operation to be rejected.

## 2. Which States Does Java Represent?

### 2.1. Primitives Have No Null State

```java
public class PrimitiveState {

    private long id;
    private long version;
}
```

If not assigned another value, these instance fields are `0`. They cannot be used to distinguish:

- Never having been assigned a value.
- Deliberately being assigned the value `0`.

Note that this is the rule for fields. A Java local variable must be assigned before use; it does not automatically get a default value for the application to read.

### 2.2. Wrappers Add an Absent-Value State

```java
public class BoxedState {

    private Long id;
    private Long version;
}
```

If unassigned, these fields are `null`.

With `Long`, the following states are distinct:

```java
Long absent = null;
Long explicitZero = 0L;
Long assigned = 42L;
```

`null` represents having no reference value yet. `0L` represents a specific numeric value that is present.

Autoboxing does not turn `0L` into `null`. Conversely, unboxing `null` into `long` throws an error:

```java
Long absent = null;

// If executed, this line throws NullPointerException:
long value = absent;
```

### 2.3. Do Not Confuse Java Rules with Business Rules

Java allows `Long` to hold `0L` or negative numbers. Whether the business domain accepts those values as IDs is a separate question.

Similarly, a repository using `0` as the "no ID assigned yet" signal for a primitive does not mean every database forbids an ID equal to `0`.

## 3. Detection by ID: long and Long Are Not Equivalent

In Spring Data's common identifier-based detection strategy, a reference-type identifier is considered absent when it is `null`. For supported numeric primitive identifiers, the value `0` is used as the newness signal.

The table below applies when the decision is genuinely based on ID, not overridden by version or another strategy:

| Declared ID Type | ID Value | Treated as New by ID Detection |
| --- | --- | --- |
| `long` | `0L` | Yes |
| `long` | `42L` | No |
| `long` | `-1L` | No, not merely for being negative |
| `Long` | `null` | Yes |
| `Long` | `0L` | No |
| `Long` | `42L` | No |
| `String` | `null` | Yes |
| `String` | `"0"` | No |
| `String` | `""` | No, not merely for being an empty string |

An empty string may be rejected by validation or the store. However, "not a valid domain ID" and "detected as a new entity" are two different evaluations.

### Comparison Example

```java
package com.example.state;

import org.springframework.data.annotation.Id;

public class PrimitiveIdItem {

    @Id
    private long id;

    private String name;

    public PrimitiveIdItem(long id, String name) {
        this.id = id;
        this.name = name;
    }

    public long getId() {
        return id;
    }
}
```

```java
package com.example.state;

import org.springframework.data.annotation.Id;

public class BoxedIdItem {

    @Id
    private Long id;

    private String name;

    public BoxedIdItem(Long id, String name) {
        this.id = id;
        this.name = name;
    }

    public Long getId() {
        return id;
    }
}
```

With a module that recognizes Commons annotations and uses this ID strategy:

```java
PrimitiveIdItem first = new PrimitiveIdItem(0L, "First");
BoxedIdItem second = new BoxedIdItem(null, "Second");
BoxedIdItem third = new BoxedIdItem(0L, "Third");
```

`first` and `second` carry the newness signal by ID; `third` does not carry the newness signal under the same rule.

Changing the type from `long` to `Long` while keeping a `0L` initializer does not preserve the "no ID yet" semantics. If the goal is to represent not having an ID assigned yet, the wrapper should remain `null` for that state.

## 4. When Version Takes Precedence, You Cannot Look Only at ID

Commons metadata infrastructure has a detection strategy that checks version first, and only falls back to the identifier when no suitable version exists under that strategy. An entity implementing `Persistable` is another case and is discussed separately later.

For Commons' default persistent-entity strategy:

- If a recognized version property is present, the version value is used to decide.
- If no version property is present, the strategy uses the ID.
- A `null` value represents new state.
- For supported numeric primitive properties, the value `0` represents new state.
- A non-null value of a reference type, including a numeric wrapper equal to `0`, does not have the same meaning as `null`.

A common confusion is: "version first, ID second" does not mean that upon seeing a `null` version you skip it and look at the ID next. A `null` version can already be enough to conclude it is new.

### Table for the Commons Metadata Strategy

Assuming the entity does not self-manage `isNew`, and the version in the table is a version property recognized by the Commons strategy:

| ID | Version Type | Version Value | Conclusion Under This Strategy |
| --- | --- | --- | --- |
| `42L` | `Long` | `null` | New |
| `42L` | `Long` | `0L` | Not new |
| `42L` | `Long` | `3L` | Not new |
| `42L` | `long` | `0L` | New |
| `42L` | `long` | `3L` | Not new |
| `null` | `Long` | `0L` | Not new by version; a null ID may still cause an error in another step |

The last row is not a state you should intentionally create. It shows that the strategy trusts the selected property and does not automatically repair an object with contradictory signals.

### Do Not Initialize Wrapper Version to 0 Yourself

```java
@org.springframework.data.annotation.Version
private Long version = 0L;
```

Under a strategy that treats a null wrapper version as new, this initializer eliminates the "no version assigned yet" signal.

If the module is responsible for initializing the version on insert, let it do that job. Do not manually assign a version just to "avoid null" without considering the module's contract.

## 5. Spring Data JPA Has Its Own Rule for Primitive Versions

Do not apply the Commons table above verbatim to every JPA repository.

Spring Data JPA uses entity information according to its JPA integration. In the commonly used default strategy:

1. If the entity has a suitable non-primitive version property, examine the version value: `null` indicates a new entity.
2. If no such version exists, detection is based on the identifier.
3. Primitive versions are not used as a newness signal via "version equals 0," because `0` can be a valid initial version of an already-persisted JPA entity.

If the entity implements `Persistable`, detection can be delegated to `isNew()` instead of that default algorithm.

### Comparison in JPA

| ID | JPA Version Declaration | Version Value | Default Detection Basis |
| --- | --- | --- | --- |
| `"SKU-100"` | `Long version` | `null` | Version indicates new |
| `"SKU-100"` | `Long version` | `0L` | Version indicates not new |
| `"SKU-100"` | `long version` | `0L` | Primitive version ignored for this purpose; ID already has a value |
| `null` | `long version` | `0L` | Relies on null ID to detect new |

Important difference:

```text
Primitive version = 0
    ├── Commons default PersistentEntity strategy:
    │       can serve as a newness signal when the version property is used
    └── Spring Data JPA default detection:
            does not treat primitive version 0 as a newness signal;
            falls back to checking the ID
```

There is no ecosystem-wide rule that "every `@Version long` equal to 0 is new."

## 6. JPA Example with Application-Assigned ID and Nullable Version

Assumes the application has configured Spring Data JPA, a provider, a datasource, and a transaction manager. The JPA examples use the `jakarta.persistence` namespace; each public type resides in a file of the same name.

```java
package com.example.catalog;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Version;
import java.util.Objects;

@Entity
@Table(name = "catalog_item")
public class CatalogItem {

    @Id
    @Column(name = "item_id", length = 64)
    private String id;

    @Version
    private Long version;

    private String name;

    protected CatalogItem() {
    }

    public CatalogItem(String id, String name) {
        if (id == null || id.isBlank()) {
            throw new IllegalArgumentException("id must not be blank");
        }

        this.id = id;
        this.name = Objects.requireNonNull(name);
    }

    public String getId() {
        return id;
    }

    public Long getVersion() {
        return version;
    }
}
```

```java
package com.example.catalog;

import org.springframework.data.jpa.repository.JpaRepository;

public interface CatalogItemRepository
        extends JpaRepository<CatalogItem, String> {
}
```

When creating:

```java
CatalogItem item = new CatalogItem("SKU-100", "Notebook");
CatalogItem saved = repository.save(item);
```

Before saving:

- The ID already has an application-assigned value.
- Version is still `null`.
- The default JPA strategy can detect the entity as new based on the nullable version.

If you change `Long version` to `long version`, the default value becomes `0`. Spring Data JPA does not use a primitive version as a newness signal as above; the already-populated ID will affect persistence branch selection.

There is no need to manually assign `version = 1L` before the first save. The initial value and version-increment mechanism belong to the provider/store contract.

### Version Has Its Own Persistence Business Responsibility

`@Version` primarily serves optimistic locking. Its ability to assist with new-entity detection is part of the integration, not a reason to add a dummy version field without understanding its impact.

If the model needs a version to prevent concurrent overwrites, a nullable wrapper is a useful choice in many cases. If you do not use a version and the ID is always pre-assigned, you may need a different detection strategy rather than misusing the value `0`.

## 7. State Detection Affects the Save Path, Not Guaranteeing a Single SQL Statement

In Spring Data JPA, new-entity detection typically determines whether `EntityManager.persist(...)` or `EntityManager.merge(...)` is chosen.

| Decision | JPA Branch Usually Chosen | What Cannot Yet Be Concluded |
| --- | --- | --- |
| New | `persist` | Insert definitely succeeds or SQL already ran immediately |
| Not new | `merge` | Guaranteed to emit only one UPDATE statement |
| Custom strategy | Follows strategy result and repository implementation | Every store has the same algorithm |

`merge` is not synonymous with a direct SQL UPDATE command and is not an upsert mechanism with uniform semantics in every situation. The outcome depends on entity state, ID, version, actual data, and the provider.

When SQL executes also depends on flushing and transactions. An error may appear at flush or commit instead of right on the `save` line.

In addition, the instance returned from `save` may differ from the input instance. Use the returned value when you need to keep working with the persistence-processed state.

With MongoDB, JDBC, or other modules, the insert/update path and version mechanism may differ. You must check the exact module's contract, rather than inferring from the name `CrudRepository.save`.

## 8. When ID Is Pre-Assigned: Persistable Expresses Intent Better Than a Sentinel

An ID such as a UUID or business code often has a value right when the object is created. Without a suitable nullable version, ID-only detection may treat the object as not new.

`Persistable<ID>` allows the entity to provide:

- `getId()`: the identifier.
- `isNew()`: new state under a contract maintained by the application.

JPA-specific example:

```java
package com.example.catalog;

import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.PostLoad;
import jakarta.persistence.PostPersist;
import jakarta.persistence.Table;
import jakarta.persistence.Transient;
import java.util.Objects;
import org.springframework.data.domain.Persistable;

@Entity
@Table(name = "assigned_id_item")
public class AssignedIdItem implements Persistable<String> {

    @Id
    private String id;

    private String name;

    @Transient
    private boolean newEntity = true;

    protected AssignedIdItem() {
    }

    public AssignedIdItem(String id, String name) {
        if (id == null || id.isBlank()) {
            throw new IllegalArgumentException("id must not be blank");
        }

        this.id = id;
        this.name = Objects.requireNonNull(name);
    }

    @Override
    public String getId() {
        return id;
    }

    @Override
    @Transient
    public boolean isNew() {
        return newEntity;
    }

    @PostLoad
    @PostPersist
    void markNotNew() {
        this.newEntity = false;
    }
}
```

This is a pattern for JPA-managed entities:

- Newly created objects have the flag `true`, even though the ID is already assigned.
- Entities loaded via JPA have the flag switched to `false`.
- After the corresponding persist event, the flag is switched to `false`.
- The flag is not mapped to a column thanks to the appropriate JPA annotation.

Do not copy `@PostLoad` and `@PostPersist` to a module without a JPA lifecycle and expect the flag to be updated. Another module needs its own callback mechanism or a different design.

### Do Not Return true Forever

```java
@Override
public boolean isNew() {
    return true;
}
```

This approach is not a general solution for pre-assigned IDs. It can cause subsequent saves to keep taking the path intended for new entities and produce duplicate-identifier errors or improper behavior.

Conversely, returning `false` whenever the ID is non-null reproduces the exact pre-assigned ID problem.

### Callbacks Do Not Mean a Successful Commit

`@PostPersist` can fire before the transaction commits. If the transaction rolls back, the object in memory may still have changed its flag or been populated with persistence details, even though the record was not durably saved.

Do not mechanically reuse an instance after a persistence error and assume its flag accurately reflects the database. The retry flow must explicitly decide whether to reconstruct the object, reload state, or re-manage the lifecycle.

`Persistable` also does not provide optimistic locking on its own. If concurrent update protection is needed, you still must design a version mechanism or the store's equivalent mechanism.

## 9. Null Turned into 0 at Application Boundaries

A correct detection strategy can still receive wrong input if DTOs or mappers lose information.

### Primitives in DTOs Cannot Distinguish Missing Value from 0

```java
public class ItemRequest {

    private long id;

    public long getId() {
        return id;
    }

    public void setId(long id) {
        this.id = id;
    }
}
```

At the Java object level, when the field is unassigned, `id` is `0`. There is no longer a null state to tell whether a value was supplied or not.

Binding rules also depend on serializer/deserializer configuration. However, a primitive field by itself cannot hold an extra "absent value" state.

### Mappers Can Lose the Newness Signal

```java
Long incomingId = null;

// This is a semantic change, not just a representation change.
Long mappedId = incomingId == null ? 0L : incomingId;
```

If the target entity uses `Long`, `mappedId = 0L` is no longer a null ID state. Under the wrapper ID strategy, the entity is not detected as new based on this ID alone.

A default in a builder, a default value in a data-exchange schema, or a property-copying step can cause the same problem.

### Separating Create and Update Intent

An API design can separate creation data from update data:

```java
public record CreateItemRequest(String name) {
}
```

```java
public record UpdateItemRequest(Long id, String name) {

    public UpdateItemRequest {
        if (id == null) {
            throw new IllegalArgumentException("id is required for update");
        }
    }
}
```

This example does not enforce that the ID must be positive. If the domain forbids `0` or negative numbers, add validation according to domain rules.

For create with a store-generated ID, the mapper does not need to invent an ID of `0L`. For create with an application-assigned ID, choose a detection strategy suited to that type of ID.

For update, having an ID does not prove the record exists. The business flow must clearly define whether to raise an error, create a new record, or perform another action if the record does not exist.

## 10. Edge Cases That Easily Cause Wrong Conclusions

### 10.1. Zero Is a Valid ID in a Source System

Suppose data imported from an external system has a record with numeric ID `0`.

- If Java uses `long` and the ID strategy treats zero as new, this state becomes ambiguous with not having an ID assigned yet.
- If Java uses `Long`, the value `0L` is non-null and can represent an already-present ID.
- If you want to insert an object with a pre-assigned ID equal to zero, switching to a wrapper alone is not enough: you must also resolve new-state detection.

Do not change source data from `0` to `1` just to fit an ill-designed sentinel.

### 10.2. Wrapper Version Equals 0 After the First Save

A version wrapper can hold the value `0` after being initialized by persistence. What matters for the nullable-version strategy is that it is already non-null.

Do not check:

```java
// Do not use as a general rule:
boolean fresh = version == null || version == 0L;
```

This check can equate a valid initial version of a persisted entity with an unsaved entity.

### 10.3. A Copy Keeps ID but Drops Version

A mapper creating a copy from an entity that already has an ID while dropping the version can produce the combination:

```text
ID: has a value
Wrapper version: null
```

With a strategy that prioritizes nullable version, the object may be detected as new. If the intent is to update an existing entity, this can be a serious input-mapping bug.

For JPA update flows, loading the entity and applying allowed changes usually keeps identity and managed state clear. If using detached entities or DTOs containing versions, design and test that contract separately.

### 10.4. ID and Version Assigned Before Rollback

An object that went partway through a save process may retain an ID or version even though the transaction ultimately failed. State detection on the next call still reads values in memory and does not automatically know rollback history.

This is why you need to test error and retry flows as well, instead of testing only successful inserts.

### 10.5. EXISTS Before SAVE Still Has a Race Condition

Reading `existsById` to decide between create and update does not turn two operations into an atomic decision. Another transaction can change data between the two steps.

Unique constraints, optimistic locking, and atomic store operations still need to be used according to business requirements.

## 11. How to Analyze a Specific Entity

You can follow this sequence:

1. **Identify the module.** Is this JPA, JDBC, MongoDB, or a custom repository?
2. **Identify the strategy.** Does it implement `Persistable` or have another detection configuration?
3. **Inspect recognized metadata.** Which properties are ID and version? Which package do the annotations belong to?
4. **Check declared types.** `long` differs from `Long`; the version type can matter more than the ID type.
5. **Read values right before save.** Do not look only at values after the constructor if mappers or callbacks still mutate them.
6. **Apply the module's exact order.** Does version take precedence? Are primitive versions ignored for detection purposes?
7. **Distinguish decision from outcome.** The chosen persistence branch is not yet proof that data committed.

Example analysis notes:

```text
Module: Spring Data JPA
Persistable: no
ID: String, "SKU-100"
Version: Long, null
Strategy: nullable version before ID
Detection conclusion: new
Branch usually selected: persist
Insert/commit result: must be observed separately
```

This kind of note is more useful than concluding "it already has an ID so it's definitely an update."

## 12. Verification Matrix During Application Development

The cases below are verification suggestions within an application, not a universal persistence rule for every store:

| Case | What to Verify |
| --- | --- |
| ID `Long = null`, no version | Detected as new by ID |
| ID `Long = 0L`, no version | Non-null; not automatically equated with primitive zero |
| ID `long = 0L`, no version | Zero sentinel applied by the ID strategy as expected |
| Pre-assigned ID, version `Long = null` | Version-first strategy detects as new |
| Pre-assigned ID, version `Long = 0L` | Wrapper zero is not treated as null |
| JPA with version `long = 0L` | Detection falls back to checking ID per JPA rules |
| Entity implementing `Persistable` | `isNew()` result actually drives detection |
| Reloaded entity | ID, version, or lifecycle flag accurately reflects post-load state |
| Save fails then retry | In-memory state is not misused after rollback |
| Mapper receives missing ID/version | Does not silently replace null with zero and alter meaning |

In integration verification, observe the persistence path, store outcome, and when errors surface. A check that merely compares `id == 0` does not verify that the repository is using the right strategy.

Do not tie every verification to an exact SQL statement count if that is not a required guarantee. The provider may issue extra queries or other optimizations while preserving correct behavior.

## 13. Intentional Data Type Selection

| Need | Usually Suitable Choice | What Must Be Preserved |
| --- | --- | --- |
| Store-generated ID, need to represent no ID yet | Wrapper such as `Long` | Keep `null` before ID is assigned |
| Primitive ID where zero means unassigned | `long` | Accept that zero can no longer be distinguished as an independent ID value under that strategy |
| Application-assigned ID from the start | Domain-appropriate ID type | Use version or a suitable new-state strategy |
| Version needing an uninitialized-by-persistence state | Wrapper version | Do not manually replace `null` with zero |
| JPA entity using primitive version | Per JPA mapping needs | Do not use primitive version zero to infer a new entity |
| API needing to distinguish missing data from zero | Wrapper or explicit intent structure | Preserve information across DTO, validation, and mapper |

Choosing a primitive or wrapper must go hand in hand with the state detection contract. A wrapper does not solve every case if the application still initializes it to zero; a primitive is not wrong if the zero sentinel is a fitting convention and has been verified.

What to remember when reading metadata or calling repositories is that `null`, `0`, and "record does not exist yet" are three different concepts. The module's strategy determines how they relate, while the application must keep that meaning consistent from input data through the persistence transaction.