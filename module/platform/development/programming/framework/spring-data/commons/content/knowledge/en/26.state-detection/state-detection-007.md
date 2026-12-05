# Marking Supporting isNew Properties with @Transient When Needed

In the **State Detection** chapter of Spring Data Commons, an entity can implement `Persistable<ID>` to supply the `isNew()` result itself. When using a supporting flag such as `newEntity`, you must distinguish persistence-control state from business data that needs to be stored.

`@Transient` helps exclude the supporting property from mapping in Spring Data infrastructure that recognizes that annotation. It does not compute new state itself, does not automatically flip the flag after saving, and does not replace the module's lifecycle callbacks.

The easiest confusion arises when property access is used: the `isNew()` method also has the shape of a boolean getter. If the intent to exclude it from persistence is not expressed explicitly, it may be detected as a property to save rather than solely a method serving the state detection strategy.

This lesson focuses on Commons' abstraction, then uses Spring Data MongoDB to illustrate a complete lifecycle. The JPA comparison is separated clearly because JPA's annotations and callback mechanisms differ from Commons' direct mapping infrastructure.

## 1. How Does Persistable Declare New State?

The core contract of `Persistable` consists of:

```java
public interface Persistable<ID> {

    ID getId();

    boolean isNew();
}
```

In modules and repository paths that use this strategy, implementing `Persistable` allows Spring Data to obtain newness information from `isNew()` instead of inferring only from the ID or version value.

A common need is an ID assigned by the application before the first save:

```text
id = "product-100"
no record has been saved yet
```

A non-null ID cannot express that the object already exists. The entity can keep an in-memory flag to answer that question:

```java
private boolean newEntity;

@Override
public boolean isNew() {
    return newEntity;
}
```

From this, two independent responsibilities emerge:

1. Ensure `newEntity` accurately reflects the object's lifecycle.
2. Ensure the supporting flag does not accidentally become part of the persisted data.

`@Transient` addresses the intent of the second responsibility. The first responsibility still needs to be designed separately.

## 2. The Supporting Flag Is Not a Business Property

Consider a product with the following values:

| Value | Meaning | Should Be Saved in the Example? |
| --- | --- | --- |
| `id` | Product identifier | Yes |
| `name` | Product name | Yes |
| `newEntity` | Supporting flag for the `isNew` strategy | No |

This flag does not state whether the product is in a "newly launched" phase. Nor is it a status like `DRAFT`, `PUBLISHED`, or `ARCHIVED`.

An already-persisted product may still be in business status `DRAFT`, yet `isNew()` must return `false` if the persistence lifecycle treats it as an existing object.

Conversely, a new product ready to be written may be created directly with business status `PUBLISHED`, yet that does not make the record automatically exist in the datastore.

Do not use the new-state detection flag as a business property with an ambiguous name and meaning. If the business domain genuinely has a property that needs to be saved, give it its own name and keep its contract independent of `Persistable.isNew()`.

## 3. Which Annotation Is Used?

With direct Spring Data mapping mechanisms that support Commons annotations:

```java
import org.springframework.data.annotation.Transient;
```

The annotation's intent is to exclude the corresponding field or property from persistence mapping.

Example with a supporting field:

```java
@Transient
private boolean newEntity;
```

Example with the `isNew()` method when property access could detect it:

```java
@Override
@Transient
public boolean isNew() {
    return newEntity;
}
```

Marking the getter transient does not stop Java from calling that method. Spring Data can still use the `Persistable.isNew()` contract to detect state, while the corresponding property is not treated as data to write.

These are two different usage paths:

```text
State detection path:
    calls Persistable.isNew()

Data mapping path:
    excludes supporting property marked transient
```

There is no need to turn the return value of `isNew()` into a column or saved field for the strategy to work.

## 4. Field Access and Property Access Affect Where to Place the Annotation

### 4.1. When Accessing via Field

If mapping operates on the supporting field, you need to exclude that exact field:

```java
@Transient
private boolean newEntity;
```

Annotating a different getter is not always enough to exclude a separately named field from the metadata the module uses. You need to verify the actual configuration and declaration placement.

### 4.2. When Accessing via Property

A JavaBeans boolean getter typically has the shape:

```java
public boolean isSomething() {
    return something;
}
```

Under that naming convention, `isNew()` can represent a property named `new`. The final physical name also depends on the naming strategy and module.

If using property access, pay attention to this exact method:

```java
@Override
@Transient
public boolean isNew() {
    return newEntity;
}
```

Placing the annotation only on the `newEntity` field does not automatically clarify every property that might be discovered from the `isNew()` getter, because the logical names of the field and property can differ.

### 4.3. When the Model Has Both Points Needing Exclusion

In a class with both a `newEntity` field and an `isNew()` method, you can mark both the supporting field and the getter to express clear intent:

```java
@Transient
private boolean newEntity;

@Override
@Transient
public boolean isNew() {
    return newEntity;
}
```

This approach does not mean you must annotate every method of the entity. Only declarations that genuinely serve supporting state and could participate in mapping need to be excluded.

| Point Inspected by Mapping | Where to Express Intent |
| --- | --- |
| Supporting field `newEntity` | That field |
| Property from `isNew()` | The `isNew()` getter |
| Other supporting getters, like `isNewEntity()` | Evaluate and exclude that getter if it is not data to save |
| Genuine business properties | Keep mapped per business contract; do not exclude just because it is boolean |

Avoid adding multiple getters for the same flag if they have no clear purpose. Each new accessor can create another point that property-based infrastructure must evaluate.

## 5. @Transient Does Not Manage the Flag Lifecycle

Consider the minimal snippet:

```java
@Transient
private boolean newEntity = true;

@Override
public boolean isNew() {
    return newEntity;
}
```

Without a state-transition mechanism:

- The object may still report as new after being saved.
- A reloaded object may be initialized with the flag set to `true`.
- The next save call may enter the creation path unintentionally.

The annotation only excludes data from mapping. It does not mean:

```text
after save → automatically set to false
after load → automatically set to false
```

The expected lifecycle in a flag-based model is usually:

| Moment | Expected `isNew()` |
| --- | --- |
| Creating a new object in the application | `true` |
| Reading an existing object from the datastore | `false` |
| After a successful save operation per chosen callback | `false` |
| Failure or rollback | Must evaluate actual state, not infer automatically from the annotation |

A corresponding factory, creator, or callback is needed to set these values. The exact mechanism depends on the storage module.

## 6. Complete Example with Spring Data MongoDB

The following example uses property access to clearly show the risk of `isNew()` being detected as a property. The application assumes MongoDB, component scanning, and repository scanning are configured for the `com.example.catalog` package.

Lifecycle design:

- The `create` factory constructs new objects with the flag set to `true`.
- The creator used when reading data sets the flag to `false`.
- A post-save callback sets the flag to `false` on the operation result.
- Both the supporting field and the `isNew()` getter are excluded from mapping.

### 6.1. Entity with an Application-Assigned ID

```java
package com.example.catalog;

import org.springframework.data.annotation.AccessType;
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.PersistenceCreator;
import org.springframework.data.annotation.Transient;
import org.springframework.data.domain.Persistable;
import org.springframework.data.mongodb.core.mapping.Document;

import java.util.Objects;

@Document("products")
@AccessType(AccessType.Type.PROPERTY)
public class Product implements Persistable<String> {

    private final String id;
    private String name;

    @Transient
    private boolean newEntity;

    // Reconstruction path from saved data.
    @PersistenceCreator
    public Product(String id, String name) {
        this(id, name, false);
    }

    // Internal constructor, not the creator selected for persistence.
    private Product(String id, String name, boolean newEntity) {
        this.id = Objects.requireNonNull(id, "id must not be null");
        this.name = Objects.requireNonNull(
                name, "name must not be null");
        this.newEntity = newEntity;
    }

    public static Product create(String id, String name) {
        return new Product(id, name, true);
    }

    @Override
    @Id
    public String getId() {
        return id;
    }

    public String getName() {
        return name;
    }

    public void rename(String newName) {
        this.name = Objects.requireNonNull(
                newName, "newName must not be null");
    }

    @Override
    @Transient
    public boolean isNew() {
        return newEntity;
    }

    public void markNotNew() {
        this.newEntity = false;
    }
}
```

Three points to note:

1. `newEntity` is not a parameter of the persistence creator. Its value is inferred from the reconstruction path, not fetched from a field in the document.
2. The `getId()` getter is still kept in mapping and marked as ID. Do not exclude the ID just because it also appears in the `Persistable` interface.
3. `markNotNew()` is a flag-changing behavior, not a property getter for storage.

The selected creator accepts all persistent values in the example: `id` and `name`. Constructor parameter names need metadata matching the compiler configuration or creator mechanism supported by the module.

### 6.2. MongoDB Post-Save Callback

```java
package com.example.catalog;

import org.bson.Document;
import org.springframework.data.mongodb.core.mapping.event.AfterSaveCallback;
import org.springframework.stereotype.Component;

@Component
public class ProductAfterSaveCallback
        implements AfterSaveCallback<Product> {

    @Override
    public Product onAfterSave(
            Product entity,
            Document document,
            String collection) {
        entity.markNotNew();
        return entity;
    }
}
```

This is a callback specific to Spring Data MongoDB for the synchronous path in the example. Do not copy this callback interface verbatim to JDBC or JPA and expect the same registration mechanism.

The read path in the example uses the creator to build the entity with the flag set to `false`. Another design might set post-read state using the module's conversion callback. If choosing that approach, ensure the callback is registered and actually runs on the read path in use.

### 6.3. Repository and Usage

```java
package com.example.catalog;

import org.springframework.data.mongodb.repository.MongoRepository;

public interface ProductRepository
        extends MongoRepository<Product, String> {
}
```

In a service with the repository injected:

```java
Product draft = Product.create("product-100", "Spring Data Guide");

// draft.getId() != null
// draft.isNew() == true

Product saved = productRepository.save(draft);

// With the callback registered and executed successfully:
// saved.isNew() == false

Product loaded = productRepository.findById(saved.getId())
        .orElseThrow();

// Persistence creator sets the state of an existing object:
// loaded.isNew() == false

loaded.rename("Spring Data Guide - Revised");
Product updated = productRepository.save(loaded);
```

Expected data in the document includes persistent properties such as ID and name. It should not have `newEntity` or a property from `isNew()`.

Do not use seeing a `false` value in the Java result as the sole proof that the flag was excluded from the document. You need to inspect both mapping and actual stored data during integration.

## 7. Post-Save Callback Does Not Mean Post-Commit

In the example, the callback flips the flag after the module handles the corresponding save operation. If the operation is inside a larger transaction, that moment does not automatically mean the transaction has committed.

The following sequence can occur:

```text
entity reports new
→ write operation runs
→ callback flips flag to false
→ another step causes an error
→ transaction rolls back
```

The Java object may still keep the `false` flag even though the transaction failed to persist a durable record. `@Transient` does not cause in-memory changes to roll back automatically alongside the database.

Do not reuse an entity from a failed transaction and assume the flag is still accurate. On retry, reconstruct or reload state according to the use case contract and actual data condition.

Conversely, if the operation fails before the post-save callback runs, that callback never got a chance to flip the flag. Even that is not enough to conclude that every kind of network error or write-acknowledgment error guarantees no data was written.

An in-memory flag is part of an object-detection strategy; it is not a distributed commit log or definitive proof of the outcome of an indeterminate write.

## 8. Avoid Requiring Persistence to Supply an Excluded Property

An easily contradictory configuration is:

```java
@Transient
private boolean newEntity;

@PersistenceCreator
public Product(String id, String name, boolean newEntity) {
    // ...
}
```

If `newEntity` is not part of persistent data, do not assume the mapper will find a stored value to pass to that parameter. Simply marking a field transient does not create an alternative value source for the constructor.

In the complete example, the three-parameter constructor still exists, yet as an internal path; the selected creator accepts only `id` and `name`, and sets `false` itself for reloaded objects.

When designing an immutable entity or factory, keep two information sources distinct:

```text
Information taken from stored data:
    id, name, business properties

Information inferred from object construction path:
    whether this is a new object created by the application
    or an object reconstructed from the datastore
```

If a supporting value genuinely needs to be computed by a special module mechanism, configure that value source explicitly. Do not treat `@Transient` as a constructor value-supply mechanism.

## 9. JPA Uses JPA Annotations and Callbacks

For JPA entities, non-persisted properties typically use:

```java
import jakarta.persistence.Transient;
```

Do not assume `org.springframework.data.annotation.Transient` replaces the JPA annotation for entities managed by a JPA provider.

Concise example for a JPA entity using field access:

```java
package com.example.catalog;

import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.PostLoad;
import jakarta.persistence.PostPersist;
import jakarta.persistence.Transient;
import org.springframework.data.domain.Persistable;

@Entity
public class JpaProduct implements Persistable<String> {

    @Id
    private String id;

    private String name;

    @Transient
    private boolean newEntity = true;

    protected JpaProduct() {
    }

    public JpaProduct(String id, String name) {
        this.id = id;
        this.name = name;
    }

    @Override
    public String getId() {
        return id;
    }

    public String getName() {
        return name;
    }

    @Override
    @Transient
    public boolean isNew() {
        return newEntity;
    }

    @PostPersist
    @PostLoad
    void markNotNew() {
        this.newEntity = false;
    }
}
```

In this example, placing `@Id` on the field establishes field access under standard JPA mapping. The transient annotation on the field excludes the flag from stored data; the annotation on `isNew()` also clearly expresses that it is a supporting method, not business data.

`@PostLoad` handles objects reloaded by the JPA provider; `@PostPersist` flips the flag after the corresponding persist step. Neither is a guarantee that every enclosing transaction has committed. The caveats about rollbacks and reusing objects still stand.

If a JPA entity uses property access, annotation placement must be designed consistently according to JPA rules. `jakarta.persistence.Access` and `org.springframework.data.annotation.AccessType` are mechanisms from two different contexts; do not swap them just because their names look similar.

## 10. Distinguishing from Java transient and JSON Serialization

There are three different questions:

1. Is the property saved in the datastore?
2. Does the property participate in Java serialization?
3. Does the property appear in the API's JSON?

| Mechanism | Primary Target |
| --- | --- |
| `org.springframework.data.annotation.Transient` | Mapping of Spring Data infrastructure that supports it |
| `jakarta.persistence.Transient` | JPA persistence mapping |
| Java `transient` keyword | Java serialization; mapping frameworks may have their own rules |
| Corresponding JSON annotation or config | JSON serialization/deserialization per the library in use |

Marking a property transient for persistence should not be treated as a contract that every JSON library will hide it. An `isNew()` getter still needs to be evaluated separately in DTO design or JSON configuration if the API should not expose that information.

Similarly, a flag not appearing in JSON does not prove it is not written to the database. Each path needs its own proper configuration mechanism.

## 11. When Adding an isNew Flag Is Unnecessary

Not every entity needs to implement `Persistable` and hold a separate boolean. Default strategies based on ID or version may already express the lifecycle properly.

For example, in a module that uses a boxed version property as the newness signal, a null version can distinguish an unsaved object from an existing object even when the ID is pre-assigned by the application.

If you are already using such a simple strategy and it meets your requirements, adding a separate flag creates extra responsibilities:

- Updating the flag after saving.
- Restoring the right state after reading.
- Keeping the flag right when creating copies or retrying.
- Excluding the flag from mapping in the right places.

Only add a custom mechanism when there is a specific reason. Once `Persistable` is chosen, also do not assume a null version will automatically fix the result of `isNew()` if that method's implementation is returning the wrong answer.

Excluding a flag with `@Transient` does not disable optimistic locking. Conversely, having an `isNew` flag does not automatically add version checking to a model that lacks an appropriate concurrency mechanism.

## 12. DTOs, Object Copying, and Other Creation Paths

A flag-based model might be right in the repository yet wrong in another mapper or factory:

```text
Read existing entity
→ convert to DTO
→ reconstruct via create(...) factory
→ flag is true
→ saved again as a new object
```

`@Transient` does not prevent this bug because it does not decide which factory gets called.

You must separate the creation path and the update handling path in the service. When updating an existing entity, you can load the entity and apply changes, or use a reconstruction path designed with all necessary metadata.

If you need to detect when a client is using stale data, you still need a separate concurrency contract, such as an expected version. The `isNew` flag only distinguishes new vs. existing state intent; it does not replace stale-data check conditions.

With immutable copies, the copy method must also preserve or transition the flag as intended. A rename operation should not accidentally turn an already-persisted entity into a new entity just because a default constructor always assigns `true`.

## 13. Symptoms and Diagnosis

| Symptom | Possibilities to Check |
| --- | --- |
| Document or table unexpectedly has a `newEntity` property | Supporting field was not excluded from mapping |
| A property from the `isNew()` getter appears | Property access is detecting the unexcluded getter |
| Still reports new right after saving | State-transition callback is missing, unregistered, or does not run on the path used |
| Reloading then saving hits a duplicate ID error | Read path initializes flag to `true`, causing false new detection |
| Creator reports missing supporting parameter | Constructor is demanding a value for a property excluded from persistence |
| JPA entity still tries to save the flag | Wrong import, wrong access strategy, or annotation placed on the wrong declaration |
| Retry after rollback has strange state | In-memory flag changed while the transaction did not commit |

Do not treat only the symptom by always returning `false` from `isNew()`. That approach can break the creation path when IDs are pre-assigned.

Also do not force `true` to solve all update errors. False new detection can lead to duplicate-key errors or a write path differing from the required contract. Exact behavior depends on the module; `false` does not mean every module blindly runs a single `UPDATE` statement with no alternative.

## 14. How to Verify During Integration

You must verify both mapping and lifecycle:

| Scenario | Expected Outcome |
| --- | --- |
| Create new via application factory | `isNew()` is `true` |
| Save through repository with appropriate callback | Returned result transitions to existing state |
| Reload from datastore | `isNew()` is `false` |
| Inspect stored representation | No supporting field or property from `isNew()` outside the contract |
| Update name then save again | Does not accidentally follow the creation path |
| Switch from field access to property access | Supporting properties remain excluded as intended |
| Transaction rolls back | Service does not reuse the in-memory flag as proof of commit |
| Mapper reconstructs entity | Preserves correct create-new or update intent |

A unit test directly calling `isNew()` only proves the method returns the current flag. It does not prove the annotation was recognized by the module, the callback was invoked, or the stored data contains no extra properties.

Once a flag has been saved by mistake, adding `@Transient` does not automatically delete the old field from existing records. Schema or data cleanup must be handled separately according to the datastore and the application's compatibility requirements.

## 15. Applied Exercise

A `CustomerProfile` entity implements `Persistable<String>`, has a field `boolean newProfile = true`, and uses property access. The class marked the `newProfile` field with Commons' transient annotation, yet did not mark `isNew()`. After reloading from the datastore, the flag is still `true`.

Identify the two independent issues and how to fix them:

1. On mapping, the `isNew()` getter can still be detected as a supporting property that needs exclusion.
2. On lifecycle, there is no mechanism setting existing state after reading.

One approach is to mark both the supporting field and the getter properly according to the actual metadata, then use a suitable creator or callback to mark loaded objects as not new. Add a post-save mechanism if the model needs to flip the flag on successfully persisted objects.

Finally, verify that create, reload, and update operations all uphold the contract while stored data contains no supporting properties. **Excluding from mapping and managing state properly are two separate responsibilities; `@Transient` only clarifies the first responsibility.**