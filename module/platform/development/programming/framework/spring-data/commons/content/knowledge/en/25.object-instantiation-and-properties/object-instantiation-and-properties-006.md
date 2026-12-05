# Immutable Entities, Wither Methods, and Copies with an ID

## 1. Why Can an Immutable Entity Still Receive a New ID?

An entity may lack an ID when the application creates it, yet have an ID after being saved. With a mutable entity, the framework can update a field or call a setter. With an immutable entity, the way to represent a change is to create a new object containing the ID while preserving the rest of the state.

```text
Before saving:
  O1 = PurchaseOrder(id = null, orderNumber = "PO-001", ...)

Datastore generates and returns identifier:
  id = 101L

After completing save and mapping the result:
  O2 = PurchaseOrder(id = 101L, orderNumber = "PO-001", ...)
```

`O1` does not need to be mutated. `O2` is a different snapshot reflecting the state after receiving the ID. A **wither** method, such as `withId`, can supply this copy path to the mapping infrastructure.

In the **Object Instantiation and Properties** chapter of **SPRING_DATA_COMMONS**, this topic connects three concepts: identifier metadata recognition, immutable property update mechanisms, and repository return contracts. The key point to remember right from the start is: **always use the entity returned by the save operation**.

Applicability scope must be checked per module. Commons provides shared abstractions and mapping infrastructure; ID generation capabilities, ID types, population details, and callbacks depend on the datastore. With Spring Data JPA, entities are also governed by JPA and persistence provider rules. You cannot infer that any `final` class with only a full constructor automatically becomes a valid JPA entity.

## 2. Immutability Means State Immutability, Not Lack of Transitions

### 2.1. Common Characteristics

An immutable design typically has:

- Fields assigned in the constructor and unchanged afterward.
- No setters that mutate the current object's state.
- Update methods that return a new object.
- No exposure of internal mutable collections or objects allowing external mutation.

`final` is part of the design, yet not enough by itself to guarantee full state immutability:

```java
private final List<OrderLine> lines;
```

This field cannot be reassigned to point to a different list after the constructor completes. However, if the list itself is mutable and exposed directly, elements can still be added or removed.

You can use `List.copyOf` to obtain a list snapshot that forbids modification through the list API. Still, that copy does not make mutable elements immutable. The example in this article uses `OrderLine` containing only `String` and `int`, keeping internal state simple and stable.

### 2.2. Each Copy Represents a State

```text
O1: no ID yet
O2: has ID
O3: has ID, line list changed
```

All three can belong to a single business lifecycle. That does not require them to be the exact same Java object.

Immutability does not forbid updating data. It requires each update to be represented by a new value, while the old value retains its old state.

## 3. Distinguishing Three Concepts of Identity

| Concept | Example | What to distinguish |
|---|---|---|
| Java reference | `before == after` | Do two variables point to the exact same object? |
| Storage identifier | `id = 101L` | Identifies the record/entity within the datastore and corresponding type |
| Business key | `orderNumber = "PO-001"` | Business value, which may have its own uniqueness rule |

After saving an immutable entity, `before == after` can be `false` even though both objects represent the same order at different points in time.

The storage identifier also does not automatically determine `equals` behavior. If a class does not override `equals`, it inherits `Object`'s reference comparison semantics. If the class defines custom `equals` or is a record, semantics depend on that definition.

Do not use a reference-equality check to conclude whether an entity has been saved. Nor should you treat IDs of two different entity types as the same identity merely because they share the same numeric value.

## 4. Contract of a Wither

### 4.1. For the `id` Property, the Name Is Usually `withId`

A typical wither has the form:

```java
public PurchaseOrder withId(Long id) {
    return new PurchaseOrder(id, this.orderNumber, this.lines);
}
```

The method takes a new value for one property and returns an entity with that value. It does not mutate `this`.

To make it easy for the mapping infrastructure to recognize and use, provide a clear name and signature following convention:

| Component | Example |
|---|---|
| Java property | `id` |
| Method | `withId` |
| Parameter | A value of `id`'s exact type |
| Return type | The concrete entity type |
| Effect | Returns a copy preserving all other properties |

A fluent method named `id(...)`, `assignKey(...)`, or a builder with `build()` is not automatically a wither for the `id` property.

The name is derived from the **domain property**, not solely from the datastore column/field name. If a Java property named `id` is mapped to storage name `order_id`, do not rename the wither to `withOrderId` because of that.

### 4.2. A Wither Is Not a Setter

```java
// Setter: mutates the current object itself.
public void setId(Long id) {
    this.id = id;
}
```

```java
// Wither: returns an object with new state.
public PurchaseOrder withId(Long id) {
    return new PurchaseOrder(id, this.orderNumber, this.lines);
}
```

The setter in the comparison example is only appropriate for mutable fields. It cannot be used to reassign a `final` field after the constructor has completed.

With a wither, the caller must retain the result:

```java
PurchaseOrder identified = draft.withId(101L);
```

The call below discards the copy:

```java
draft.withId(101L);
```

After the discarded call, the `draft` variable still points to the old object. This is the same category of mental mistake as discarding the result of a transformation on an immutable `String`.

### 4.3. A Wither Should Be a Predictable Value Creator

A wither needs to preserve unchanged state. Do not put database writes, business event publishing, or external API calls inside it just because mapping may invoke the method.

A converter may choose a different object-creation path depending on context. There is no reason to treat calling `withId` as a guaranteed notification that an insert has just completed.

An optimization to return `this` when the value is unchanged is acceptable if the design permits it. Thus, the wither contract does not require every call to allocate a new reference; what matters is that the returned object represents the requested state.

## 5. Complete Example: Immutable Purchase Order

The types below illustrate the Java domain and mapping extension points. To run with a real repository, the application also needs a store module, aggregate mapping, and matching datastore configuration. The `Long` ID type is chosen for illustration, not as a universal auto-generated ID type for every datastore.

### 5.1. Order Line Value Object

```java
package com.example.orders;

public record OrderLine(String sku, int quantity) {

    public OrderLine {
        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException("sku must not be blank");
        }
        if (quantity < 1) {
            throw new IllegalArgumentException("quantity must be positive");
        }
    }
}
```

In this example, an order line is a value object: there are no operations mutating `sku` or `quantity` on an existing instance. The target module must support mapping the corresponding component type if the entire list of order lines is stored.

### 5.2. Aggregate with Nullable ID Before Save

```java
package com.example.orders;

import java.util.List;
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.PersistenceCreator;

public final class PurchaseOrder {

    @Id
    private final Long id;

    private final String orderNumber;

    private final List<OrderLine> lines;

    @PersistenceCreator
    public PurchaseOrder(
            Long id,
            String orderNumber,
            List<OrderLine> lines) {
        if (orderNumber == null || orderNumber.isBlank()) {
            throw new IllegalArgumentException("orderNumber must not be blank");
        }
        if (lines == null || lines.isEmpty()) {
            throw new IllegalArgumentException("lines must not be empty");
        }
        this.id = id;
        this.orderNumber = orderNumber;
        this.lines = List.copyOf(lines);
    }

    public static PurchaseOrder draft(
            String orderNumber,
            List<OrderLine> lines) {
        return new PurchaseOrder(null, orderNumber, lines);
    }

    public PurchaseOrder withId(Long id) {
        return new PurchaseOrder(id, this.orderNumber, this.lines);
    }

    public PurchaseOrder withLines(List<OrderLine> lines) {
        return new PurchaseOrder(this.id, this.orderNumber, lines);
    }

    public Long getId() {
        return id;
    }

    public String getOrderNumber() {
        return orderNumber;
    }

    public List<OrderLine> getLines() {
        return lines;
    }
}
```

There are five decisions in this design:

1. `Long` allows representing the pre-ID state with `null`.
2. The persistence constructor accepts all of `id`, `orderNumber`, and `lines`.
3. The `draft` factory serves the application in creating new orders; it is not annotated as a persistence creator.
4. `withId` changes the identifier while preserving the order number and line contents.
5. `withLines` changes the contents while keeping the current identifier.

`List.copyOf` blocks structural modification of the list through the value returned from `getLines`. In this model, `OrderLine` elements are also immutable, so callers cannot mutate the state of lines already inside an order using setters.

`@Id` identifies the identifier property for mappings that support that annotation. It does not by itself declare a sequence, identity column, or `Long` generator for every module.

### 5.3. Persistence Constructor Differs from Business Factory

When reading an existing order, the mapper needs the ability to create an object with an existing ID. Therefore, a constructor accepting `id` is a clear choice:

```text
new PurchaseOrder(101L, "PO-001", linesFromStore)
```

If instead the mapper used a factory that always sets `id = null`, it would need a subsequent path to add the identifier. A business factory and a creator used to materialize data can have different purposes; do not annotate a creator out of habit.

Creator parameter names must have appropriate metadata to bind to properties. For ordinary Java classes, compiling with parameter names—for example via the `-parameters` flag—is a common approach. The creator-selection annotation does not fill in missing name metadata on its own.

## 6. Reads and Saves May Use Different Paths

### 6.1. Reading from the Datastore: ID Can Pass Directly Through the Constructor

Suppose the data source already has:

```text
id          = 101L
orderNumber = "PO-001"
lines       = converted order lines
```

With `PurchaseOrder`'s full persistence constructor, the mapper can pass all three values when instantiating the object. In that case `id` is already supplied through the creator and does not need to be populated again via `withId` during a normal read.

This explains why setting a breakpoint in `withId` and reading from a repository might not hit the method, even though the entity and mapping are completely valid.

### 6.2. Population: Wither Handles State Not Supplied via Creator

If a different model has a creator that does not accept `id`, the identifier can be populated after the initial instance exists. With an immutable property and an appropriate wither, the mapping infrastructure can invoke the wither and replace the current instance with the returned result.

```text
creator -> instance without ID
identifier population -> withId(...)
property accessor -> holds new instance
converter -> returns latest instance
```

A property accessor can hold the entity reference internally. After an update step that creates a copy, retrieving the current object from the accessor matters more than continuing to use the reference held before the update.

### 6.3. Saving a New Entity: ID May Only Appear After the Write

For a datastore that generates identifiers on insert, at the start of saving the application does not yet know the ID. After receiving the identifier, the module must represent the entity with the ID in the save result.

With infrastructure supporting immutable types and a corresponding wither, this update may go through `withId`. Other modules may reconstruct the object through another path. Do not write application logic that depends on how many times the framework calls the wither.

| Context | Is ID present before creator? | Possible role of wither |
|---|---|---|
| Read where creator accepts `id` | Yes | Not needed to reassign ID |
| Read where creator does not accept `id` | Not yet in instance | May be used to populate ID |
| New save, datastore assigns ID after insert | Not yet in input entity | May create copy with ID |
| Entity already has ID, no related change | Yes | Not necessarily called |

## 7. Always Continue from the Return Value of `save`

### 7.1. Synchronous Example

An illustrative repository using Commons abstractions:

```java
package com.example.orders;

import org.springframework.data.repository.CrudRepository;

public interface PurchaseOrderRepository
        extends CrudRepository<PurchaseOrder, Long> {
}
```

The repository still needs an implementation generated by a concrete store module. The following calls assume the datastore and module are configured to generate, persist, and return an appropriate identifier:

```java
PurchaseOrder draft = PurchaseOrder.draft(
        "PO-001",
        List.of(new OrderLine("BOOK-01", 2)));

PurchaseOrder saved = repository.save(draft);

Long generatedId = saved.getId();
```

The `CrudRepository.save` contract requires the caller to use the returned instance for further operations because saving may change the entity instance completely.

For the immutable model under discussion:

```text
draft.getId() -> still null
saved.getId() -> returned ID, if ID generation is configured successfully
```

Do not check success using `saved != draft`: an implementation may return the same instance if no state change is needed. What to verify is the save outcome and returned state per the module's contract.

### 7.2. Common Mistake: Ignoring the Result and Using draft

```java
repository.save(draft);

Long id = draft.getId();
```

The first statement discards the resulting entity. With an immutable `PurchaseOrder`, there is no mechanism for `draft` to automatically rebind itself to the copy with the ID.

This mistake often leaks into the API layer: a response built from `draft` will lack the identifier even though the record was saved successfully. Build the response from `saved`:

```java
PurchaseOrder saved = repository.save(draft);
return saved.getId();
```

The service's concrete return type may be a DTO; the principle remains taking data from the save result.

### 7.3. Saving draft Again May Be Treated as Another Insert

```java
repository.save(draft);
repository.save(draft);
```

If the module's new-entity detection relies on a `null` identifier in this case, both calls may be treated as saving a new entity. Depending on the datastore and constraints, the outcome may be two records, a unique key violation, or other behavior per write strategy.

Do not conclude that calling `save` twice on the same Java reference is always idempotent.

When you need to make further changes to a saved entity:

```java
PurchaseOrder saved = repository.save(draft);

PurchaseOrder changed = saved.withLines(
        List.of(new OrderLine("BOOK-01", 3)));

PurchaseOrder updated = repository.save(changed);
```

`changed` preserves `saved`'s identifier. Whether the module chooses insert, update, merge, or upsert still follows its state detection mechanism and semantics. Keeping the right ID is part of state flow, not a universal write rule across all datastores.

## 8. Having an ID on an Object Does Not Mean a Record Exists

### 8.1. `withId` Only Creates In-Memory State

```java
PurchaseOrder identified = draft.withId(999L);
```

This call sends no query, performs no insert, does not check whether record `999L` exists, and does not reserve an identifier in the datastore.

If you go on to save `identified`, the module will apply its state detection and write operations. Do not use `withId` as a substitute for an ID allocation API or a save operation.

### 8.2. Application-Assigned IDs Require Suitable State Detection Design

Some systems generate UUIDs, business keys, or other identifiers directly in the application prior to saving. An entity with a non-null ID can then still not exist in the datastore.

How a repository determines whether an entity is new depends on the module and metadata, potentially inspecting the identifier, version, or `Persistable` mechanism. Therefore:

- Do not mechanically apply the rule "non-null ID means already exists".
- Do not set `null` on an application-assigned identifier just to force the framework to choose insert.
- If custom state detection is needed, use a mechanism supported by the module and verify it alongside its lifecycle.

In the main example, the simple assumption is that a new entity has no ID yet and the datastore will assign one. When changing the ID allocation strategy, re-evaluate that assumption.

### 8.3. Primitives Easily Obscure the "No ID Yet" State

With `long`, the Java default value is `0`; it cannot represent `null`. Some state-detection mechanisms have rules for primitive values, but you should not generalize one single rule to every module.

Using `Long` in the example makes the pre-identifier state clearer to read. This does not automatically configure an ID generator and does not replace checking the datastore's identifier policy.

## 9. Copies Must Preserve Complete State

### 9.1. Do Not Call the Creation Factory Inside `withId`

An incorrect implementation:

```java
public PurchaseOrder withId(Long id) {
    return PurchaseOrder.draft(this.orderNumber, this.lines);
}
```

The `draft` factory always returns an entity with a `null` ID. The method above accepts `id` yet loses that value, so the result fails the wither contract.

Another bug is dropping unrelated data:

```java
public PurchaseOrder withId(Long id) {
    return new PurchaseOrder(
            id,
            this.orderNumber,
            List.of(new OrderLine("UNKNOWN", 1)));
}
```

The copy has the ID, but the order contents have been overwritten. This is a state-loss bug, not an ID-generation bug.

The correct version in the example preserves `orderNumber` and `lines`:

```java
public PurchaseOrder withId(Long id) {
    return new PurchaseOrder(id, this.orderNumber, this.lines);
}
```

### 9.2. Adding New Fields Requires Reviewing Every Copy Path

As a model evolves, adding a field to the constructor is not enough. Review all factories, withers, and update paths to preserve that field.

| Added property | Failure if copy does not preserve it properly |
|---|---|
| Delivery address | Copy gets an ID but loses the delivery destination |
| Business status | A processed order reverts to its initial status |
| Version | Loses information used for state detection or concurrency checks |
| Creation timestamp | Metadata is reset or no longer reflects the record |
| Datastore-computed value | Save result no longer reflects the latest state |

There is no requirement to copy every transient cache verbatim; caches can be recomputed by design. What must be preserved is meaningful state under the entity and mapping contract.

### 9.3. `@Version` Requires Preserving the Latest Version

If a module supports optimistic locking via a version property, an immutable entity may have an additional final field and matching update path.

When copying solely to set the ID, keep the existing version. When changing order contents, keep the snapshot's current version so the datastore has the check value. When saving returns a new version, use that new entity for subsequent processing.

Do not reset version to `null` or `0` in every wither. That can break state detection or optimistic locking. Version initialization and increment rules must follow the module.

Immutability does not solve lost updates automatically: two snapshots with the same ID can still be modified and saved concurrently. Use an appropriate concurrency control mechanism if business logic requires it.

### 9.4. Auditing May Populate State Beyond the ID

When a module supports auditing for immutable models, values such as creation or modification timestamps also need a valid update path. A wither setting the ID that drops auditing fields can cause the final result to lack data just populated by callbacks.

Do not assign the current time inside every `withId`. A wither is a property-level copy operation; business timestamps and auditing metadata should be managed in the proper lifecycle.

## 10. Wither Chains Must Start from the Latest Object

With immutable entities, update flows are expressed as value chains:

```java
PurchaseOrder identified = draft.withId(101L);
PurchaseOrder changed = identified.withLines(
        List.of(new OrderLine("BOOK-01", 5)));
```

Or chained directly:

```java
PurchaseOrder changed = draft
        .withId(101L)
        .withLines(List.of(new OrderLine("BOOK-01", 5)));
```

This illustrates in-memory copying. The `101L` literal in the snippet must not be assumed to be a freshly datastore-assigned ID.

A common mistake is branching off from the old `draft`:

```java
PurchaseOrder identified = draft.withId(101L);

// Data-flow bug if the goal is to keep the ID received in identified.
PurchaseOrder changed = draft.withLines(
        List.of(new OrderLine("BOOK-01", 5)));
```

`changed` still has a `null` ID because it was copied from `draft`. `identified` has the ID, yet is not used in the next update step.

When reading service code, trace the source variable for each copy. That is a fast way to spot lost IDs or lost versions.

## 11. Do Records Automatically Have Withers?

Java records are a convenient option for representing immutable data, but Java does not automatically generate a `withId` method.

```java
public record NoteSnapshot(Long id, String text) {

    public NoteSnapshot withId(Long id) {
        return new NoteSnapshot(id, this.text);
    }
}
```

This example illustrates Java semantics. To use it as a mapped entity or DTO, you still need module support and appropriate metadata. A record is also only immutable across its components; a component pointing to a mutable list still requires a defensive copy design.

When a record is materialized via a canonical constructor that already receives the identifier, no wither is needed just to reassign the ID that already passed through the constructor. If a lifecycle requires updating a property later, a suitable copy mechanism may be needed.

Records automatically provide `equals` and `hashCode` across their components. Two snapshots with the same ID but different content may therefore be unequal. This is record value equality, not an assertion about persistent identity.

## 12. `equals`, `hashCode`, and Collections

### 12.1. Two New Entities Both Having `null` ID Are Not Necessarily the Same Entity

If you write `equals` solely based on `Objects.equals(id, other.id)`, two unsaved orders both having `null` IDs may be treated as equal. That can drop elements when inserted into a set.

Choose equality semantics aligned with the domain, such as object identity, a stable business key with suitable guarantees, or a carefully designed identifier rule. There is no single `equals` implementation right for every entity.

`PurchaseOrder` in the example does not override `equals`/`hashCode`; do not assume two copies are equal merely because they share an `orderNumber` or ID.

### 12.2. A Copy with an ID Does Not Automatically Replace the Object in a Set or Map

Suppose the application placed `draft` into a collection, then received the copy `saved`. The collection still holds the original object unless the application updates it.

If equality is based on ID or full state, the copy may have different equality/hash semantics than `draft`. You cannot assume `set.contains(saved)` is always true just because the set already holds `draft`.

The difference from a mutable entity is that the hash of the **immutable `draft` itself** is not altered by `withId`; the wither creates a different object. The issue lies in the collection still holding the old snapshot and how the application manages the new snapshot.

If using a map keyed by ID, only insert entities into a storage-keyed map once a valid identifier exists, or pick a suitable temporary or business key for the pre-save stage.

## 13. The Same Rule in Reactive Repositories

In modules supporting `ReactiveCrudRepository`, the latest entity is emitted in the result publisher:

```java
return reactiveRepository.save(draft)
        .map(saved -> saved.getId());
```

The return value of this chain is a reactive result containing the ID, not a synchronous ID already available when building the pipeline. The operation must be executed per the application's subscription lifecycle to receive the result.

Do not build a response from `draft` in another step expecting `draft` to be mutated once the publisher completes.

If saving a subsequent change, chain from the emitted entity:

```java
return reactiveRepository.save(draft)
        .flatMap(saved -> {
            PurchaseOrder changed = saved.withLines(
                    List.of(new OrderLine("BOOK-01", 3)));
            return reactiveRepository.save(changed);
        });
```

This snippet illustrates passing state through a pipeline, not a requirement to write twice for normal operations. Transaction, concurrency, and mapping rules remain governed by the reactive module in use.

## 14. Diagnostic Table for Common Errors

| Symptom | Cause to investigate | Resolution |
|---|---|---|
| Save succeeds but response lacks ID | Response taken from `draft` instead of `save` result | Use the returned entity |
| Called `withId` but old variable still lacks ID | Discarded wither return value | Assign or pass the copy forward |
| `withId` runs yet result still has `null` ID | Wither calls creation factory or ignores parameter | Create copy using the actual input ID |
| Copy has ID but lacks other data | Constructor/wither fails to preserve fields | Review all copy paths |
| Reading entity does not invoke `withId` | ID was already passed into creator | Inspect metadata and final object, do not rely on call count |
| `@Id` present but no ID generated | Unconfigured or datastore does not support assumed strategy | Check ID generation mechanism of module/datastore |
| Two saves result in two inserts | Continuing to use snapshot without ID or unsuitable state detection | Pass resulting entity and check new-entity detection policy |
| Update hits version error | Used stale snapshot or copy dropped version | Preserve version and handle conflicts per module |
| External code can mutate entity contents | Exposed mutable collection or elements | Defensive copy and appropriate value object design |
| Cannot materialize immutable class | Invalid creator, parameter names, or update path | Check metadata and actual mapping capabilities |

When diagnosing mapping failures, identify which property is being updated and which converter/provider performs it. The repository is only the call site; the error can originate in the creator, conversion, wither, or underlying storage mechanism.

## 15. Two-Layer Design Verification

### 15.1. Verify Wither Semantics Independently of the Datastore

You can observe directly:

```java
PurchaseOrder draft = PurchaseOrder.draft(
        "PO-001",
        List.of(new OrderLine("BOOK-01", 2)));

PurchaseOrder identified = draft.withId(101L);

// draft.getId() is still null.
// identified.getId() is 101L.
// identified preserves orderNumber and lines content.
// draft and identified are two different instances in this implementation.
```

Properties to confirm:

- The input object retains its original state.
- The result has the requested ID.
- Unchanged state is preserved.
- With `withLines`, the ID is preserved when changing line contents.
- The collection cannot be mutated externally per the chosen immutable contract.

These checks verify the domain code is sound, though they do not prove the module actually recognizes the wither or generates IDs.

### 15.2. Verify Integration with a Real Store Module

Use a datastore or integration environment appropriate to the application to test:

1. Create a draft without an ID.
2. Save via the repository and retain the returned entity.
3. Confirm the ID is assigned according to configuration.
4. Read back by that ID and verify business data.
5. Create a change from the saved entity, save again, and verify the module's promised write semantics.
6. If using version/auditing, confirm these values are not lost across copies.

A mock repository returning a pre-built entity with an ID can test that a service uses the returned result properly. It does not verify that the real mapper invokes the wither, passes creator arguments, or retrieves generated keys from the datastore.

Do not use the single condition `saved != draft` as an integration test criterion. A valid mechanism may choose a different materialization path; verify actual data and lifecycle contracts.

## 16. Hands-On Exercises

### Exercise 1: Fix a Flow That Loses the ID

Start with a service that discards the `save` result and builds the response from `draft`. Adjust it so the response reads from the returned entity. In the service test, configure the repository to return a copy with an ID different from the input object so the bug is not masked by a mock returning the same reference.

The result must prove the response contains the ID from the save outcome rather than assuming the input entity was mutated.

### Exercise 2: Preserve State Across Withers

Add an immutable business property to the entity, such as `deliveryAddress`. Update the constructor, factory, `withId`, and `withLines`.

Build the chain draft → copy with ID → copy with updated lines. Confirm the address does not disappear at any step and the ID remains after updating the lines.

### Exercise 3: Observe Two Paths for Receiving the ID

In a module supporting immutable mapping, compare a read whose creator accepts the ID against a fresh save where the datastore assigns the ID. Observe the resulting object and the update path used by the converter.

The goal is to understand why a wither may be used in one context yet unnecessary in another. Do not alter the creator merely to force a breakpoint to trigger.

### Exercise 4: Spot a Stale Snapshot

Create a `draft` variable, receive a `saved` variable, then intentionally derive a change from `draft`. Explain why the updated copy lost its ID. Fix it by deriving the change from `saved`.

If the exercise includes versioning, do the same with version to see that passing a stale snapshot affects more than just the identifier.

## 17. Key Takeaways

- Immutable entities receive new state via copies; the original object need not be mutated.
- A wither like `withId` must return an entity with the new value while preserving all remaining state.
- A creator receiving the ID may make reads avoid calling the wither for the identifier.
- `@Id` identifies the identifier property; ID generation belongs to the module and datastore.
- Always continue from the entity returned by `save`, even if you are accustomed to mutable entities.
- Creating an in-memory copy with an ID does not prove a record exists in storage.
- Version, auditing, and business fields must be preserved across copy operations.
- Java references, equality, and persistent identity are distinct concepts.
- Domain tests and mapping integration tests answer different questions; know which layer you are verifying.
