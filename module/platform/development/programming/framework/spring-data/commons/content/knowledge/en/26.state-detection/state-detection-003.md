# The Role of @Version in New State Detection

In the **State Detection** chapter of Spring Data Commons, `@Version` has an easily overlooked role: in addition to participating in optimistic locking in modules that support it, the version property can also help Spring Data determine whether an object is a new entity.

This is especially useful when the application assigns the ID itself before the first save. An object having an ID does not mean it already exists in the datastore. An uninitialized version property can provide a better state signal than checking the ID alone.

This lesson focuses on metadata-based state detection in Spring Data Commons, while distinguishing it from module-specific rules. The hands-on example uses Spring Data MongoDB; the comparison with JPA is stated explicitly to avoid applying the same assumption to every datastore.

## 1. "New" Is a State Detection Result, Not an Existence Query

When receiving an entity from the application, the repository may need to decide whether to take the creation path or the existing-object handling path. That information is usually taken from the entity's state and metadata, rather than running an existence query by default on every call.

The following three questions are distinct:

| Question | Meaning |
| --- | --- |
| Does the object have an ID yet? | Checks the current identifier value in memory |
| Does Spring Data detect the object as new? | Result of the active state detection strategy |
| Does the corresponding record already exist in the datastore? | Truth in the datastore at a specific point in time |

Example:

```java
String id = UUID.randomUUID().toString();
```

The application has generated an ID, but has not written any record yet. If the strategy only relies on a non-null ID, it may detect this entity as an existing object.

Conversely, an object reconstructed by the application with an old ID whose version was dropped may be detected as new even though the record still exists.

State detection is an input to the module's save behavior. It is not proof that an existence query ran or that the record definitely does or does not exist in the database.

## 2. Version Property Precedence in Metadata-Based Strategies

When using Commons' persistent-property-based state detection strategy, a suitable version property is evaluated before the ID. If there is no version property usable for that strategy, the check falls back to the ID.

The idea can be expressed in pseudocode:

```text
If a custom strategy is selected:
    use that strategy
Otherwise, with the metadata strategy under consideration:
    if a supported version property is present:
        detect based on the version's newness signal
    otherwise:
        detect based on the ID's newness signal
```

This is a conceptual description, not a snippet replacing every module's implementation.

With a boxed version property such as `Long`:

```text
version == null     → treated as new
version != null     → treated as existing
```

When version is used as the signal, Spring Data does not go on to use the ID to negate that result just because the ID already has a value.

Examples within the scope of this strategy:

| ID | `Long version` | Detection |
| --- | --- | --- |
| `null` | `null` | New |
| `"product-42"` | `null` | New, even though the ID has been assigned |
| `"product-42"` | `0L` | Existing |
| `"product-42"` | `5L` | Existing |

The table does not claim that every combination of values is valid for a save operation. It only describes the state signal when a boxed version is the property selected for checking.

## 3. Why Long Is Usually Clearer Than long

A version of type `Long` can represent the uninitialized state using `null`:

```java
@Version
private Long version;
```

A version of type `long` has no null state:

```java
@Version
private long version;
```

In a Commons version strategy that supports numeric primitive versions, the value `0` serves as the new-entity signal. When using a boxed type, the newness signal is `null`, not every numeric zero value.

| Declared Type | Newness Signal in the Corresponding Commons Version Strategy |
| --- | --- |
| `Long` | `null` |
| `Integer` | `null` |
| `long` | `0` |
| `int` | `0` |

The module in use must support that version type and apply the corresponding mechanism. Do not use the table to infer that every type you can place next to the annotation is a valid version type.

Important distinction:

```java
Long boxedVersion = 0L;   // Not null.
long primitiveVersion = 0L;
```

Both values print as `0`, but they do not carry the same detection meaning in this strategy.

With `Long`, the value `0` can be a valid version of a persisted record. Therefore, do not manually check for a new entity using `version == 0` if the model contract uses `null` as the unsaved signal.

Using a boxed type usually helps express two states clearly: no version yet, and having a version value. However, you still must check module rules, especially when working with JPA.

## 4. Same-Named Annotations Do Not Mean the Same Mechanism in Every Module

Modules that directly use Spring Data mapping metadata typically use:

```java
import org.springframework.data.annotation.Version;
```

JPA entities use the Jakarta Persistence annotation:

```java
import jakarta.persistence.Version;
```

Check imports before analyzing behavior. An annotation recognized by one module does not automatically work identically in another module.

| Context | Typical Annotation | What to Understand |
| --- | --- | --- |
| Spring Data MongoDB | `org.springframework.data.annotation.Version` | Combines the module's version mechanism and state detection |
| Spring Data JDBC | `org.springframework.data.annotation.Version` | Applied according to aggregate metadata and JDBC's write mechanism |
| Spring Data JPA | `jakarta.persistence.Version` | Version managed by the JPA provider; the repository has its own detection rules |

Commons provides shared abstractions, but it does not turn the write mechanisms of MongoDB, JDBC, and JPA into the same implementation.

## 5. Example: Self-Assigned Product ID with Uninitialized Version

### 5.1. Practical Context

Suppose an application uses Spring Data MongoDB. Each product has an application-generated UUID as its ID. We want to distinguish a new object from a persisted object without having to treat a non-null ID as proof of existence.

The example assumes the application already has appropriate MongoDB configuration and repository scanning. This is not a JPA entity.

### 5.2. Product Model

```java
package com.example.catalog;

import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.PersistenceCreator;
import org.springframework.data.annotation.Version;
import org.springframework.data.mongodb.core.mapping.Document;

import java.util.Objects;
import java.util.UUID;

@Document("products")
public class Product {

    @Id
    private String id;

    private String name;

    @Version
    private Long version;

    @PersistenceCreator
    public Product(String id, String name, Long version) {
        this.id = Objects.requireNonNull(id, "id must not be null");
        this.name = Objects.requireNonNull(
                name, "name must not be null");
        this.version = version;
    }

    public static Product create(String name) {
        return new Product(UUID.randomUUID().toString(), name, null);
    }

    public void rename(String newName) {
        this.name = Objects.requireNonNull(
                newName, "newName must not be null");
    }

    public String getId() {
        return id;
    }

    public String getName() {
        return name;
    }

    public Long getVersion() {
        return version;
    }
}
```

The business factory `create` generates the ID immediately while keeping `version = null`. The reconstruction constructor accepts the version as well so metadata is not accidentally lost when reading data.

Preserving constructor parameter names in compiler metadata or appropriate creator configuration remains a requirement of the materialization path. The `@Version` annotation does not replace property instantiation and population mechanisms.

### 5.3. Repository

```java
package com.example.catalog;

import org.springframework.data.mongodb.repository.MongoRepository;

public interface ProductRepository
        extends MongoRepository<Product, String> {
}
```

### 5.4. First Save

In a service with `ProductRepository` injected:

```java
Product draft = Product.create("Spring Data Handbook");

// Before saving:
// draft.getId() != null
// draft.getVersion() == null

Product saved = productRepository.save(draft);

// After a successful save, use the returned result:
// saved.getVersion() != null
```

With MongoDB's version mechanism in the example, a null version allows the entity to be detected as new even though it already has an ID. The module initializes the version when handling the corresponding save operation.

Do not write business logic that depends on a single initial version value shared across all modules. What matters with `Long` in the example is transitioning from having no version to having a version, not manually assigning a specific number before saving.

Always use the object returned by the save operation. Modules and immutable models may create a different instance to represent the post-save ID or version; do not build a general contract assuming the argument is always mutated in place.

### 5.5. Updating a Loaded Object

```java
Product existing = productRepository.findById(saved.getId())
        .orElseThrow();

existing.rename("Spring Data Handbook - Revised");

Product updated = productRepository.save(existing);
```

The object read from the datastore carries the saved version. It is detected as existing, and the version participates in the module's update-checking mechanism.

If the version is dropped while mapping into a new object between the read and write paths, the detection result can change. This is something to watch out for at DTO, mapper, and API layers.

## 6. Version Lifecycle and Detection Results

A normal lifecycle can be visualized as follows:

```mermaid
flowchart TD
    A[Create Product with assigned ID and null version] --> B[Detected as new]
    B --> C[Create operation per module]
    C --> D[Receive save result with non-null version]
    D --> E[Read or modify existing object]
    E --> F[Detected as existing]
    F --> G[Update with version check per module]
    G --> H[Receive result with next version]
```

The diagram illustrates the success flow. A save operation can still fail due to duplicate IDs, invalid data, version conflicts, or datastore errors.

Version is not a flag that the application toggles on and off depending on the operation it wants to run. It is metadata tied to the persistence lifecycle and, in modules that support it, to the correctness of concurrent updates.

## 7. New Detection and Optimistic Locking Are Two Different Roles

Both roles often share the version property, yet answer two separate questions:

| Role | Question |
| --- | --- |
| New state detection | Should the object be treated as new or existing? |
| Optimistic locking | Does the existing object still carry a matching version to update? |

Concurrent update example in MongoDB:

```java
Product first = productRepository.findById(id).orElseThrow();
Product second = productRepository.findById(id).orElseThrow();

first.rename("Name from first editor");
Product firstSaved = productRepository.save(first);

second.rename("Name from second editor");
productRepository.save(second);
```

Both initial reads can carry the same version. After the first save succeeds, the version in the store has changed. The second save using the stale version can be rejected with an optimistic locking error per the module's mechanism.

At the time of the second save, `second` is still an existing entity because its version is non-null. It does not become a new entity just because its version is stale.

To observe MongoDB's optimistic locking error under this mechanism, the write operation needs an appropriately acknowledged write concern. Do not equate a configuration that ignores write results with a conflict-detection guarantee.

A non-null version also does not guarantee that the record exists. If the record has been deleted or no record matches the ID and version, the update operation can still fail. The framework does not switch the entity back to new state and recreate it automatically at the application's whim.

## 8. Important Difference with Spring Data JPA

In Spring Data JPA's default detection strategy, a **non-primitive** version property is checked first. If its value is null, the entity is considered new. If there is no version property suitable for use in this way, the JPA repository checks the ID.

Example JPA entity with:

```java
import jakarta.persistence.Id;
import jakarta.persistence.Version;

@Id
private String id;

@Version
private Long version;
```

An application-assigned ID combined with `Long version = null` can help detect a new entity in the corresponding default JPA repository path.

This is only the property declaration part, not a complete JPA entity. The entity must still meet the constructor, mapping, and lifecycle requirements of the JPA provider.

### 8.1. Do Not Apply Commons' Primitive Rule Mechanically to JPA

For JPA, a primitive version is not used to detect a new entity via the null-check manner described above. The value `0` can be a valid version of an entity after creation, so it is not enough to distinguish new from existing.

| Model | Interpretation of a Primitive Version Equal to 0 |
| --- | --- |
| Commons primitive version strategy in modules that apply it | Can act as a newness signal |
| Spring Data JPA default detection | Does not use primitive version like a null check; falls back to ID strategy when no suitable version is present |

Therefore, a JPA entity with an assigned ID and `long version = 0` should not be analyzed like a MongoDB or JDBC entity merely based on annotation name similarity.

### 8.2. Choosing persist and merge Is Not an Existence Check

With typical JPA implementations, new-entity detection affects the choice between `EntityManager.persist` and `EntityManager.merge` when calling repository `save`.

Do not infer that the `merge` branch always equals a SQL `UPDATE` statement, or that the framework ran an existence check in the exact expected order. The JPA provider determines the concrete operations based on entity state and mapping.

Similarly, some errors only surface at flush or commit. A newness detection result does not replace understanding JPA transactions and persistence lifecycles.

## 9. Common Version Initialization Mistakes

### 9.1. Pre-assigning 0 to Long on a New Object

```java
@Version
private Long version = 0L;
```

If `null` is being used as the newness signal, this default value removes that signal. An entity with a self-assigned ID can enter the existing-object handling path on its very first save.

Do not fix this by choosing another number such as `-1`. Under the boxed strategy under discussion, any non-null value fails to serve as the newness signal.

### 9.2. Resetting Version to Null to Force Insert

If an existing object has its version set to null, it may be detected as new. However, the record with that ID may still exist, leading to a duplicate identifier error instead of a valid update.

If the business logic wants to copy a product into a new product, create a new object with an identifier and state designed for copying. Do not use clearing the version as a substitute for an explicit creation contract.

### 9.3. Manually Incrementing Version Before Saving

```java
// Do not do this manually if version is managed by the persistence infrastructure.
version = version + 1;
```

The version on the entity usually represents the version that the update operation is based on. Pre-incrementing can cause the check condition to no longer match the data that was read.

Let the module manage initializing and incrementing the version according to its mechanism, unless you are implementing a custom update API with a specifically designed version contract.

### 9.4. Using Audit Timestamps Instead of Version

`@CreatedDate` and `@LastModifiedDate` serve auditing. They do not automatically become version properties or produce optimistic locking checks just because they appear to reflect change history.

Some auditing paths may use new-entity information to distinguish creation from updates. Thus, corrupting version state can also affect the corresponding auditing behavior; do not force new state merely to alter timestamps.

## 10. DTOs and APIs Can Lose State Signals

A common mistake is constructing an entity for an update like this:

```java
// Assume this is the ID of an existing product.
Product replacement = new Product(existingId, newName, null);
productRepository.save(replacement);
```

The object has the right ID, yet lacks the version. With the MongoDB model in this article, `null` is still the newness signal. The fact that this is an update HTTP request does not automatically change the repository's strategy.

There are two common design approaches:

- The service loads the existing entity, applies changes, and saves it, preserving persistence metadata on the entity.
- The update API has an explicit version contract, passing and checking the version the operation is based on.

If the service loads the latest record and updates it, it preserves the version for the repository path. However, if a user is editing from a stale screen, the requirement to detect stale client data still needs an expected version or corresponding condition. Re-reading the latest record does not by itself prove that the data on the user's screen is still fresh.

Do not accept an arbitrary version from a request and treat it as reliable proof that the update will succeed. Version is a condition that must be checked against the concurrency contract of the API and module.

## 11. Legacy Data When Newly Adding @Version

Suppose the system already has records before adding the version property. Those records may lack the field or version value required by the new model.

If the read path constructs entities with `Long version = null`, the strategy under consideration may detect them as new. Thus, a change that looks like just adding an annotation can alter the save branch for existing data.

Data migration must be designed per module:

1. Determine the version representation of old records.
2. Choose a valid initial value for existing records.
3. Coordinate migration and application versions so writers do not interpret state differently.
4. Verify subsequent updates and scenarios where two users edit concurrently.

With a boxed type, a non-null value like `0` can indicate an existing record, but do not turn that into a universal migration formula across all modules, version types, or update mechanisms.

For a SQL schema with a version column, you must also consider null constraints, default data, and how the write implementation uses that column. With a document store, consider records missing the field and how converters read them.

## 12. @Version Does Not Control Every Write Path

The conclusions in the example are based on the repository path and the module's version mechanism. Another write operation may have a different contract:

- Direct conditional update APIs.
- Bulk operations.
- Native SQL or datastore drivers.
- An admin tool modifying records outside the application.

One API might increment the version without expressing the same check condition as saving an entity. Another API might require the application to include the version in the update condition itself. You must read the exact contract of the operation being used, rather than inferring it from the entity having an annotation.

Similarly, adding the annotation does not automatically generate new versions for external writers or prevent every tool from overwriting data.

Lessons about state detection must be tied to the specific call path: which property metadata detects, which strategy is chosen, and which write API actually uses that result.

## 13. When Persistable or a Custom Strategy Is Present

Spring Data supports letting the entity participate in determining state via the `Persistable` contract, and some modules allow customizing related metadata or entity information.

When such a strategy is selected, it is no longer sufficient to look only at `version == null` to conclude the final `isNew` result. You must identify which strategy is being used on that repository path.

At the same time, separate the two responsibilities:

```text
The newness detection strategy can be customized.
Version can still participate in the module's optimistic locking.
```

Customizing `isNew` does not automatically disable optimistic locking. Conversely, having a version does not guarantee that a buggy `Persistable.isNew()` implementation will be automatically corrected by the framework to match the application's intent.

There is no need to add `Persistable` just to handle self-assigned IDs if a boxed version and module mechanism already express the desired lifecycle. Choose the simplest strategy that sufficiently satisfies the real contract.

## 14. How to Verify Behavior During Integration

Do not only test the version getter. You need to verify the entity passing through the repository and storage module actually chosen for the application.

| Scenario | What to Observe |
| --- | --- |
| New entity with self-assigned ID, `Long version = null` | Handled via the appropriate creation path |
| Entity after first save | Returned result has a valid module version |
| Persisted entity with `Long version = 0` | Not treated as new just because version equals 0 |
| Entity reloaded then modified | Retains version and updates per module mechanism |
| Two reads with the same version | Subsequent write with stale data is checked per optimistic locking |
| Existing ID with version reset to null | Not silently treated as a valid update |
| Non-existent ID with non-null version | Behavior aligns with the module's update path and version check |
| DTO drops version | Unintended state change is caught |
| Legacy record missing version | Clear migration policy and read/write behavior exist |
| JPA entity using primitive version | Does not mechanically apply another module's primitive rule |

For a save error, classify the root cause before fixing:

- Wrong new-entity detection.
- Mapping fails to recognize the annotation or property properly.
- Version lost during object creation or copying.
- Stale version due to concurrent updates.
- Record does not exist or ID is duplicated.
- Write API does not share the same contract assumed for repository `save`.

Do not fix all of the above errors by resetting version to null or adding a call to `existsById`. A separate existence check can still be invalidated by another operation before the write and does not replace optimistic locking.

## 15. Applied Exercise

A MongoDB application generates UUIDs itself for `CustomerProfile`. The model has `@Version Long version`, yet the mapper handling update requests always creates a new object with the ID from the request and a null version.

Answer the following:

1. Why is a non-null ID not enough to conclude the object is existing under the active strategy?
2. How might Spring Data detect the object created by the mapper?
3. Why is setting a default `version = 0L` for every request also not the right fix?
4. How do you preserve the version of the existing object?
5. If you need to detect when a user is editing from stale data, what else must the API express?

The right direction is to keep a clear boundary between creation and updates. For updates, preserve or validate the version according to the application contract, instead of constructing an entity missing metadata. Let the module manage the version and verify through the actual write path.

When analyzing an entity, identify simultaneously **the version type, the version value, the state detection strategy, and the module executing the save**. Looking only at the ID or only at the version number is not enough to explain behavior.