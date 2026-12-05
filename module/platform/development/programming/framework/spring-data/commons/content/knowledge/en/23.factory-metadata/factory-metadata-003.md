# EntityInformation and Domain Type, ID, and New-State Metadata

A repository needs to understand more than the name of a Java class. It needs to know the domain type it manages, the identifier type, how to extract the ID from an object, and how to determine whether that object is considered new. Spring Data Commons brings this information together through the `EntityInformation<T, ID>` abstraction.

This metadata is used by the repository infrastructure to perform store-appropriate operations. In particular, the result of `isNew(entity)` can directly affect which branch `save(...)` takes. However, "considered new" is not synonymous with "verified not to exist in the database."

This lesson distinguishes the common contract from module-specific strategies, while illustrating how IDs, versions, and `Persistable` participate in determining newness.

## 1. Where Does EntityInformation Sit in Repository Infrastructure?

When creating a repository, a module's factory needs to combine declaration info on the repository with the domain type's mapping. The repository implementation can then use entity information to process individual instances.

```text
Repository interface with types T and ID
                |
                v
Module repository factory
                |
                +--> Repository metadata
                +--> Domain type mapping metadata
                |
                v
EntityInformation<T, ID>
                |
                +--> Domain Java type
                +--> ID type and value
                +--> New-state decision
                |
                v
Implementation operating against the store
```

This diagram illustrates roles; it does not assert that all modules share the exact same implementation class or save algorithm. Commons defines the abstraction; JPA, MongoDB, and other modules provide integration with their own metadata and data-access mechanisms.

In regular application code, you do not need to create entity information manually for every entity. The module's factory manages this. Understanding the abstraction helps explain repository behavior and build extensions when truly needed.

## 2. Core Methods

The interface resides in package:

```java
import org.springframework.data.repository.core.EntityInformation;
```

It extends `EntityMetadata<T>`, providing Java type information for the domain type. Key methods to know include:

| Method | Information Provided | Points to Note |
| --- | --- | --- |
| `getJavaType()` | `Class<T>` of the domain type | Does not always match the runtime class of a proxy |
| `getIdType()` | `Class<ID>` of the Java identifier type | Does not describe the full database representation of the ID |
| `getId(entity)` | The object's ID value | May return null if the object does not yet have an ID |
| `getRequiredId(entity)` | Mandatory ID | Throws an error if a non-null ID cannot be obtained |
| `isNew(entity)` | Whether the object is considered new under the active strategy | Not a call checking existence in the store |

`getRequiredId(...)` expresses a stronger requirement than `getId(...)`: if the ID is null, it throws `IllegalArgumentException` rather than returning a nullable value.

### A Missing ID Can Be a Valid State

An entity using a save-time generated identifier may not have an ID before the write operation. In that state:

```text
getId(entity)         -> null
getRequiredId(entity) -> throws because the required-ID contract is not satisfied
```

Do not conclude the mapping is broken simply because the ID is null at a moment when the ID generation mechanism has not yet run. Also do not call `getRequiredId(...)` prematurely and then work around it by assigning an ID incompatible with the identifier strategy.

### Java Type Differs From Storage Representation

`getIdType()` reports the ID type in the Java model. A store may use conversion or mapping to represent that value as a different type on the storage side.

Therefore, do not take `getIdType()` as proof that the column name, SQL type, or BSON representation of the ID is identical to the Java type. For composite identifiers, the Java type may be a dedicated ID class rather than a manually concatenated string of components.

## 3. Distinguishing Related Metadata Classes

Similar-sounding abstractions answer different questions:

| Abstraction | Primary Question |
| --- | --- |
| `RepositoryMetadata` | Which domain type and ID type does this repository manage per its declaration? |
| `EntityMetadata<T>` | What is the Java type of the domain object? |
| `EntityInformation<T, ID>` | For this instance, what is the ID and is it considered new? |
| Mapping metadata such as `PersistentEntity` | Which properties are mapped, which is the ID, version, and other storage traits? |
| Store-specific metadata | What extra info does the store need to identify or persist the entity? |

Information declared on the generic repository and the actual mapping must be consistent. For example, if an entity has a `Long` ID while the repository is declared with a `String` ID, the compiler does not cross-check all mapping annotations to prove configuration validity. Detection level and error timing depend on the module.

`EntityInformation` also does not require the ID to live in a property named strictly `id`. An entity can use a `customerNumber` property as its identifier. Lookup of the identifier must rely on metadata or the appropriate implementation, not by assuming a fixed field name.

## 4. Commons Example: Extracting Metadata From a Concrete Object

To observe the ID-based strategy, you can use `AbstractEntityInformation`. This is an example of the Commons abstraction, not a replacement configuration for an application's JPA metadata.

A simple Java model:

```java
public final class Customer {

    private final Long customerNumber;
    private final String displayName;

    public Customer(Long customerNumber, String displayName) {
        this.customerNumber = customerNumber;
        this.displayName = displayName;
    }

    public Long getCustomerNumber() {
        return customerNumber;
    }

    public String getDisplayName() {
        return displayName;
    }
}
```

Metadata implementation:

```java
import org.springframework.data.repository.core.support.AbstractEntityInformation;

public final class CustomerInformation
        extends AbstractEntityInformation<Customer, Long> {

    public CustomerInformation() {
        super(Customer.class);
    }

    @Override
    public Long getId(Customer entity) {
        return entity.getCustomerNumber();
    }

    @Override
    public Class<Long> getIdType() {
        return Long.class;
    }
}
```

Usage:

```java
import org.springframework.data.repository.core.EntityInformation;

EntityInformation<Customer, Long> information = new CustomerInformation();

Customer withoutId = new Customer(null, "Linh");
Customer withId = new Customer(42L, "Mai");

Class<Customer> domainType = information.getJavaType();
Class<Long> idType = information.getIdType();

Long missingId = information.getId(withoutId);
Long presentId = information.getRequiredId(withId);

boolean firstIsNew = information.isNew(withoutId);
boolean secondIsNew = information.isNew(withId);
```

Under the base class's default ID strategy in the example:

```text
domainType  = Customer.class
idType      = Long.class
missingId   = null
presentId   = 42
firstIsNew  = true
secondIsNew = false
```

Nothing here proves that a customer with ID 42 already exists in the data store. The result merely reflects the state inferred from the ID by the implementation in use.

Creating `CustomerInformation` in the example also does not automatically register it with the repository factory. Changing how an actual repository obtains metadata requires using the module's appropriate extension mechanism, not merely creating a bean or a similarly named class.

## 5. ID-Based Strategy and Default Values

In `AbstractEntityInformation`'s basic ID strategy, a null reference ID represents a new state. For supported primitive numeric IDs, the value 0 is used to detect the new state.

Primitives and wrappers must be distinguished:

| ID Type and Value | Result in Basic ID Strategy | Reason |
| --- | --- | --- |
| `Long`, value null | New | No reference ID yet |
| `Long`, value `0L` | Not new | Non-null wrapper |
| `Long`, value `42L` | Not new | Reference ID already present |
| `String`, value null | New | No reference ID yet |
| `String`, value `""` | Not new | Empty string is still non-null |
| `long`, value 0 | New | Strategy default value for primitive numeric ID |
| `long`, value 42 | Not new | Differs from the default value used to detect newness |

This table is not a mandatory algorithm across all stores. Modules may use version, `Persistable`, or other metadata mechanisms before falling back to ID-based rules.

Specifically, "not new" does not mean the ID is valid from a business perspective. An empty string or negative number can still be rejected by the application even though the metadata strategy does not treat it as absent. Identifier validation and new-state detection are two separate responsibilities.

### Application Pre-Assigned IDs

For example, the application generates a UUID or business code before the first save:

```text
Object just created in memory
ID already assigned by the application
Never written to the database yet
```

A purely ID-based strategy may treat this object as not new. That is not a paradox: the strategy infers state from the ID rather than remembering the object's persistence history.

When using assigned IDs, choose a detection strategy compatible with the store and object lifecycle. Do not manually set the ID back to null just to force the repository into a different write branch.

## 6. JPA: Version Can Determine New State

Spring Data JPA has specialized metadata such as `JpaMetamodelEntityInformation`. Under JPA's default detection when the entity does not provide `Persistable.isNew()`, a reference-typed version property can be checked before the ID to determine newness.

Example:

```java
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Version;

@Entity
public class VersionedCustomer {

    @Id
    private String id;

    @Version
    private Long version;

    protected VersionedCustomer() {
    }

    public VersionedCustomer(String id) {
        this.id = id;
    }

    public String getId() { return id; }
    public Long getVersion() { return version; }
}
```

The entity uses an application-assigned ID, but the initial version is null. Under the JPA strategy above:

| State | New Decision |
| --- | --- |
| ID present, `Long version == null` | Can be detected as new by version |
| ID present, `Long version == 0L` | Not new per null-version check |
| ID present, `Long version > 0` | Not new per null-version check |

Do not initialize a wrapper version to 0 if you intend to rely on null to represent an unsaved state. Version also serves optimistic locking; do not manipulate it merely to steer `save` branching.

### Primitive Versions Are Not Handled the Same Way

A `long version` property cannot be null, and value 0 can be a valid version of an already-saved entity. With the corresponding default JPA metadata, primitive versions are not checked with the wrapper null rule; the infrastructure may fall back to checking the ID.

Therefore, changing `Long` to `long` is not merely a Java representation change. It can alter the new-entity detection strategy.

Do not apply this JPA table verbatim to a document store. Version annotations and detection algorithms in other modules may differ; always follow the contract of the running store.

## 7. `Persistable`: Entity Supplies the New Decision

Commons defines the interface:

```java
import org.springframework.data.domain.Persistable;
```

The key methods are:

```text
getId()
isNew()
```

In modules supporting this strategy, an entity implementing `Persistable<ID>` can supply its own newness state. In JPA, metadata for such entities uses the entity's `isNew()` decision instead of solely inferring from ID or version as in the previous section.

A JPA pattern for assigned IDs:

```java
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.PostLoad;
import jakarta.persistence.PostPersist;
import jakarta.persistence.Transient;
import org.springframework.data.domain.Persistable;

@Entity
public class AssignedCustomer implements Persistable<String> {

    @Id
    private String id;

    @Transient
    private boolean newEntity = true;

    protected AssignedCustomer() {
    }

    public AssignedCustomer(String id) {
        if (id == null || id.trim().isEmpty()) {
            throw new IllegalArgumentException("ID must not be blank");
        }
        this.id = id;
    }

    @Override
    public String getId() {
        return id;
    }

    @Override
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

Intent of the pattern:

1. An object created by the application starts with the new flag set to true, even though the ID is already assigned.
2. After JPA persist or load callbacks, the flag flips to false.
3. The flag is object-lifecycle state, not a business column.

The example uses JPA field access; `@Transient` on the field excludes the flag from the corresponding mapping. If switching to property access or another store, exclude the property from persistence using that mechanism. Do not assume a JPA transient annotation works identically across all stores.

### `Persistable` Does Not Manage the Entire Lifecycle by Itself

The interface does not automatically flip the flag after saving. In the pattern, JPA callbacks handle that. If using MongoDB or another module, you need that module's callback and lifecycle mechanisms; JPA's `@PostLoad` annotation does not automatically become a shared Commons callback.

You must also account for scenarios such as:

- An object reconstructed from a message that already has an ID without going through a load callback.
- A failed write or transaction rollback after in-memory state has mutated.
- An older instance being reused for a new request.

The `isNew` flag is not durable transaction history. After a failed write, do not infer database state solely from the flag remaining in memory. Re-establish object lifecycle properly for the use case.

Do not treat a flag value supplied directly by an external caller as trustworthy evidence for deciding insert vs. update. This strategy belongs to the application's domain and persistence design.

## 8. How Does `isNew` Affect save?

For a typical JPA repository implementation, the main branch can be illustrated with simplified code:

```java
if (entityInformation.isNew(entity)) {
    entityManager.persist(entity);
    return entity;
}

return entityManager.merge(entity);
```

This illustrates the branching decision, not the full source of `save`. Transaction configuration, validation, and other implementation details are omitted.

Distinguish this pair of concepts:

```text
isNew true / false
        is not identical to
guaranteed INSERT / guaranteed UPDATE
```

In JPA:

- `persist` places the object into the persistence pipeline for a new entity; SQL may only execute upon flush or at a time chosen by the provider.
- `merge` may copy state into another managed instance; it is not a guarantee that only an UPDATE statement will run.
- Having an ID when no row exists yet does not turn the `isNew` check into a database probe.
- Metadata treating an entity as new still does not guarantee the write succeeds if keys or constraints are violated.

Because `merge` may return a different instance, use the return value of `save` for subsequent processing:

```java
CustomerEntity saved = repository.save(entity);
```

`CustomerEntity` in the snippet represents the domain type managed by the actual repository. Do not assume the input object is always the instance containing updated ID, version, or infrastructure-updated values.

### Other Stores Have Different Write Branches

A document repository may use the newness decision to choose between insert and save flows according to document store semantics. Other modules may work with aggregates or dedicated write strategies.

Do not carry JPA's `persist`/`merge` model directly onto every Spring Data repository. What is shared is the role of metadata; backend operations are decided by the implementation.

## 9. Things You Cannot Infer From EntityInformation

### 9.1. Does Not Automatically Verify Existence

`isNew(entity) == false` is not the result of `existsById(id)`. A newly created object with a pre-assigned ID can still be treated as not new by an ID-based strategy.

Conversely, `isNew(entity) == true` does not mean the ID is guaranteed not to already be used by another object in the database.

If you actually call `existsById` before writing, concurrent changes can still occur between the two operations. Existence checks do not replace data constraints or proper transaction mechanisms.

### 9.2. Does Not Grant Write Authorization

Having an ID, version, or matching `isNew` result does not prove the caller is permitted to create or modify the object. Access permissions, tenant scope, and business invariants belong to the application's processing flow.

Similarly, a QBE probe may share the entity type while holding only search criteria. Metadata can read an ID and return `isNew` for it, but that does not turn a probe into a valid object to persist.

### 9.3. Does Not Validate Entity Completeness

An entity may lack required fields, have an invalid code format, or hold invalid relationships. `getId` and `isNew` are not a general validation suite for the entire domain model.

### 9.4. Does Not Automatically Provide Auditing or Optimistic Locking

Metadata can read a version for a strategy, but having an `isNew` method alone does not enable optimistic locking. The store must be configured to support versioning properly.

Auditing properties like created date, creator, or modified date also do not automatically serve as proof of newness across all implementations. Do not replace the module's strategy with an assumption that having a creation date means it is definitely saved.

## 10. Easily Confused ID and Domain Type Scenarios

| Scenario | Appropriate Interpretation |
| --- | --- |
| Runtime object is a JPA proxy | `getJavaType()` represents the metadata-managed domain type; do not rely solely on `entity.getClass()` |
| ID property named `customerNumber` | Retrieve ID via mapping or metadata; do not assume a field named `id` |
| Composite ID | Use the ID type and extraction defined by the module; do not force into a concatenated string |
| Java ID is String while store uses conversion | Java type does not describe the entire physical storage type |
| Repository declares wrong ID generic | Generics and mapping must be cross-checked; compiling alone is not proof |
| Entity has an application-pre-assigned ID | Needs an appropriate newness strategy; do not equate having an ID with existing |
| Wrapper version set to 0 upon creation | May erase the null signal used to detect newness in the corresponding JPA strategy |
| Entity implements Persistable | Must manage `isNew` per proper lifecycle, not just add the interface and always return true |

Specifically, `isNew()` always returning true can cause subsequent saves to repeatedly enter the creation flow. Always returning false also does not ensure an unsaved entity is handled properly in every backend. The return value must reflect the designed strategy, not a trick to force a specific write path.

## 11. Diagnosing Unexpected Save Behavior

When a repository chooses a different processing branch than expected, check in order:

1. Which metadata implementation is the module's repository factory using?
2. Do the actual domain type and ID type match the repository?
3. What value does `getId(entity)` return at the moment `save` is called?
4. Does the entity have a version property recognized by the module, and is it primitive or wrapper?
5. Does the entity implement `Persistable` or use a custom newness strategy?
6. Did the object actually pass through the lifecycle callbacks that the status flag relies on?
7. Do actual database state, constraints, and transactions match the write intent?

Failures may manifest as:

| Symptom | Cause to Examine |
| --- | --- |
| New entity with assigned ID enters JPA merge branch | Using ID-based strategy without another appropriate newness signal |
| Existing entity is treated as new | Null version, unflipped Persistable flag, or object reconstructed outside lifecycle |
| Wrapper ID of 0 treated as not new | Non-null rule being applied to reference IDs |
| `getRequiredId` fails before first save | Identifier has not yet been generated at the time requested |
| Save fails after being detected as new | Constraints, mapping, or database state are not verified by `isNew` |
| ID or version read from input object differs from expectation | Must use `save` result and understand the store's instance-return behavior |
| Added an EntityInformation class but repository behavior unchanged | That class is not yet used by the factory via the appropriate extension mechanism |

Do not fix issues by randomly altering IDs, removing versions, or catching every persistence error and retrying another branch. Identify the active strategy and adjust the lifecycle design or configuration in the right place.

## 12. Hands-On Strategy Comparison

You can use the illustrative models to observe sequentially:

| Scenario | What to Verify |
| --- | --- |
| POJO with CustomerInformation and null ID | Metadata reads domain type, ID type, and detects new by ID |
| Same POJO with ID 42 but no corresponding row | `isNew` does not check database existence |
| Wrapper ID of 0 vs. primitive ID of 0 | Distinguish the two default-value rules |
| JPA entity with assigned ID and null wrapper version | Understand why version strategy can detect a new entity |
| Change wrapper version to primitive | Stop assuming null-version check applies |
| JPA entity implementing Persistable | Entity `isNew` and callbacks actually control state as designed |
| Re-reading entity from store | ID, version, and lifecycle flag states match the load |
| A rolled-back write | Do not treat in-memory flag as proof of transaction success |
| Domain type using composite ID | Metadata returns the right ID type per module mapping |

`EntityInformation` bridges a concrete entity to the information a repository needs to handle it. To use it correctly, keep three things clear: which metadata supplies the domain type and ID, which strategy determines newness, and what operation the store performs based on that decision. No single ID value or `isNew` boolean replaces actual existence, write authorization, and application data rules.
