# Callbacks with Immutable Objects and Return Values

## 1. The Return Value Is Part of the Callback Contract

In the **Lifecycle and Callbacks** chapter of the `SPRING_DATA_COMMONS` module, a key point to understand when working with immutable objects is that a callback does not necessarily mutate the received object. It can return a different instance for the infrastructure to continue processing.

Suppose the application normalizes item codes before saving. With a mutable entity, code might call a setter. With an immutable entity, the right approach is to create a copy with the normalized code and **return that copy**. If you create a copy yet still return the input entity, the change is left behind in a local variable and never continues down the pipeline.

Spring Data Entity Callbacks provide ordered synchronous and reactive integration points in the processing chain, allowing a modified entity or a reactive wrapper emitting that entity to be returned. Specific callbacks and extra arguments are defined by the store module. [Entity Callbacks](https://docs.spring.io/spring-data/commons/reference/entity-callbacks.html).

This lesson focuses on three questions:

1. Which instance does the callback return to the next step?
2. Does that instance still preserve full identity, version, and entity data?
3. At the moment the callback runs, is the change affecting an in-memory entity or the representation actually written to the store?

The concrete examples below use Spring Data MongoDB. The callback abstraction comes from Commons; mapping capabilities, checkpoints, and callback parameter types must follow the specific store.

## 2. Immutable Does Not Mean Business State Cannot Change

An immutable object does not allow mutating the state of that instance itself after creation. However, the application can still create a new instance representing the next state.

```text
Instance A: sku = "  sku-204  "
    |
    | create a copy with normalized sku
    v
Instance B: sku = "SKU-204"
```

Instance A still retains the old data. B is a different object that the callback must pass into the rest of the processing chain.

Distinguish three concepts:

| Concept | Question |
| --- | --- |
| Domain identity | Which ID does this entity have? |
| Java object identity | Do two variables point to the same instance? |
| Value equality | Do two objects have values considered equal? |

An immutable copy can share the same ID yet have a different object identity. Conversely, a record's `equals` result can change when version or another property changes, even though both instances still represent the same entity in the store.

Do not use `saved == original` to infer whether a save operation succeeded or failed. Check business identity and the values the operation is required to produce.

## 3. Sample Model: Immutable CatalogItem

Business assumptions for the example:

- The SKU code is normalized by trimming leading/trailing whitespace and uppercasing with `Locale.ROOT`.
- If the display name is missing or blank, use the normalized SKU as the default name.
- When creating a copy, do not drop ID or version.

```java
import java.util.Objects;
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.mongodb.core.mapping.Document;

@Document("catalog_items")
public record CatalogItem(
        @Id String id,
        String sku,
        String displayName,
        @Version Long version) {

    public CatalogItem {
        Objects.requireNonNull(sku, "SKU is required");
        if (sku.isBlank()) {
            throw new IllegalArgumentException("SKU must not be blank");
        }
    }

    public CatalogItem withSku(String newSku) {
        if (Objects.equals(sku, newSku)) {
            return this;
        }
        return new CatalogItem(id, newSku, displayName, version);
    }

    public CatalogItem withDisplayName(String newDisplayName) {
        if (Objects.equals(displayName, newDisplayName)) {
            return this;
        }
        return new CatalogItem(id, sku, newDisplayName, version);
    }
}
```

The `with...` methods are copy methods following the class's design convention. They do not mutate the current record. When values are unchanged, they can return `this` to avoid creating unnecessary copies.

This record only holds `String` and `Long`, fitting an immutable example. If you add a `List`, `Map`, or mutable object to a record, the final field only keeps the reference fixed and does not automatically make its contents immutable. In that case, design copying and encapsulation appropriately.

Spring Data object mapping has mechanisms to instantiate via constructors, uses the canonical constructor for records, and can create copies to handle immutable properties. This scope applies to modules with their own object mapping; it is not a replacement description for JPA provider mapping. [Object Mapping Fundamentals](https://docs.spring.io/spring-data/commons/reference/object-mapping.html).

The constructor in the example allows `displayName` to be initially unset because a callback will populate a default. If the constructor required a name upfront, an object missing a name would be rejected before reaching the callback. Model invariants and callback defaults must be designed consistently.

## 4. Synchronous Callbacks Must Return the Right Copy

### 4.1. Normalizing Before Converting to Store Data

For MongoDB, use `BeforeConvertCallback` to modify the entity before the mapper converts it into a document:

```java
import java.util.Locale;
import org.springframework.core.Ordered;
import org.springframework.data.mongodb.core.mapping.event.BeforeConvertCallback;
import org.springframework.stereotype.Component;

@Component
public final class NormalizeCatalogItemCallback
        implements BeforeConvertCallback<CatalogItem>, Ordered {

    @Override
    public CatalogItem onBeforeConvert(
            CatalogItem item, String collection) {

        String normalizedSku = item.sku().strip().toUpperCase(Locale.ROOT);
        return item.withSku(normalizedSku);
    }

    @Override
    public int getOrder() {
        return 10;
    }
}
```

The callback receives a `CatalogItem`, computes the new value, and returns the result from `withSku`. When the SKU is already formatted properly, the result may be `item` itself; when not, the result is a copy.

MongoDB's `BeforeConvertCallback` contract allows returning the same or a modified instance to continue persistence. The callback runs before the domain object is converted for persistence. [BeforeConvertCallback](https://docs.spring.io/spring-data/mongodb/docs/current/api/org/springframework/data/mongodb/core/mapping/event/BeforeConvertCallback.html).

### 4.2. Bug: Creating a Copy and Ignoring the Result

```java
@Override
public CatalogItem onBeforeConvert(CatalogItem item, String collection) {
    String normalizedSku = item.sku().strip().toUpperCase(Locale.ROOT);
    item.withSku(normalizedSku); // The copy is created but ignored.
    return item;                 // Still returns the input object.
}
```

The snippet still compiles because Java does not require using the return value of `withSku`. Yet `item`'s SKU remains unchanged.

Two proper ways to write it:

```java
return item.withSku(normalizedSku);
```

Or:

```java
CatalogItem updated = item.withSku(normalizedSku);
return updated;
```

Assigning a copy to the local variable `item` also does not alter the reference held by the caller. The infrastructure receives the copy through the callback's return value, not through pass-by-reference parameters in Java.

### 4.3. Do Not Return Null to Signal "No Change"

If a callback does not need to change anything, return the current entity. Do not use null as a signal to skip the callback, delete the entity, or halt saving. Commons' synchronous callback management API publishes non-null callback results. [EntityCallbacks](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/mapping/callback/EntityCallbacks.html).

If data is invalid, report an error matching the application's contract. That is a different decision from returning a valid entity to proceed.

## 5. Callback Chains Must Use the Previous Step's Result

### 5.1. Default-Name Populating Callback

```java
import org.springframework.core.annotation.Order;
import org.springframework.data.mongodb.core.mapping.event.BeforeConvertCallback;
import org.springframework.stereotype.Component;

@Component
@Order(20)
public final class DefaultCatalogItemNameCallback
        implements BeforeConvertCallback<CatalogItem> {

    @Override
    public CatalogItem onBeforeConvert(
            CatalogItem item, String collection) {

        if (item.displayName() == null || item.displayName().isBlank()) {
            return item.withDisplayName(item.sku());
        }
        return item;
    }
}
```

With the two callbacks above, the desired order within the same checkpoint is normalizing the SKU first, then using that SKU to populate the name:

```text
A: sku="  sku-204  ", displayName=null
  -> NormalizeCatalogItemCallback, order 10
B: sku="SKU-204", displayName=null
  -> DefaultCatalogItemNameCallback, order 20
C: sku="SKU-204", displayName="SKU-204"
  -> mapper converts C into a document
```

Chaining can be described as:

```text
current = callback1(original)
current = callback2(current)
current = callback3(current)
```

Do not describe it as every callback receiving `original`. If a custom integration layer did that, the earlier callback's changes would be lost when a later callback returns a copy based on old data.

### 5.2. Ordering Belongs to the Corresponding Checkpoint

Lower order values take precedence when sorting callbacks at the same processing point. `@Order` on a `BeforeSaveCallback` does not move that callback ahead of the `BeforeConvert` stage; the two stages have separate checkpoints in the pipeline.

In the example, if the name-populating callback ran before the normalization callback, the default name could contain an unnormalized SKU. Even if the final SKU data ends up right, the relationship between the two properties would violate requirements.

If two transformations always go together and depend tightly on one another, a single callback calling small helper functions can be easier to maintain. Do not split callbacks just to have more classes.

## 6. Preserving ID, Version, and Unrelated Data When Copying

The returned copy must represent the next state of the exact entity being processed. Incorrect example:

```java
return new CatalogItem(null, normalizedSku, item.displayName(), null);
```

This drops the ID and version that the input entity may carry. On update operations, that can affect new-entity detection and optimistic locking.

How to preserve metadata:

```java
return new CatalogItem(
        item.id(),
        normalizedSku,
        item.displayName(),
        item.version());
```

Or use `withSku`, which already encapsulates the copy rule.

| Component | Principle When Callback Only Normalizes SKU |
| --- | --- |
| ID | Preserve identity of the entity being processed |
| Version | Preserve current value; let persistence manage version updates |
| Display name | Keep unchanged unless the callback is responsible for changing it |
| Auditing properties | Preserve values outside the callback's responsibility |
| Accompanying collections or value objects | Maintain exact contents and immutability level required by the domain |

Do not manually reset version to 0 or null on each copy. If the application uses auditing, avoid reconstructing the entity with a truncated constructor that drops `createdAt`, `createdBy`, or data populated by an earlier auditing callback.

Similarly, do not create a different subtype just to attach transient state if that subtype no longer fits the mapping or type the repository promises to return. The goal is a valid copy of the domain object, not changing the model contract mid-flight.

## 7. The Caller Must Use the Save Result

MongoDB repository for the example:

```java
import org.springframework.data.mongodb.repository.MongoRepository;

public interface CatalogItemRepository
        extends MongoRepository<CatalogItem, String> {
}
```

When creating a new item:

```java
CatalogItem draft = new CatalogItem(null, "  sku-204  ", null, null);
CatalogItem saved = repository.save(draft);
```

After the operation, the application must use `saved`. That is the instance returned by the save path, which may contain callback results as well as persistence-managed values.

```java
return saved;
```

Do not do this:

```java
repository.save(draft);
return draft;
```

In the immutable example, `draft` still has the original SKU and an unpopulated name. Store-managed ID/version are also no reason to expect the original object to mutate by itself.

The `CrudRepository.save` contract requires using the returned instance for subsequent operations because saving may replace the instance entirely. [CrudRepository.save](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/repository/CrudRepository.html#save(S)).

A table of expected data:

| Variable | SKU | Display Name | ID/version |
| --- | --- | --- | --- |
| `draft` | `  sku-204  ` | null | Values when draft was created |
| Entity after both callbacks | `SKU-204` | `SKU-204` | Preserved across copy operations |
| `saved` | Value returned by save path | Value returned by save path | Per actual mapping and persistence mechanism |

Do not assume a universal initial version number across all stores. When verifying, rely on the specific module's contract and configuration.

If you reuse an old draft still lacking an ID to save again, the application may insert another new record instead of updating the just-created one. If you reuse a copy with a stale version, you may hit optimistic locking conflicts. Using the `save` result avoids both kinds of state bugs.

With `saveAll`, also use the returned collection of entities for subsequent processing. Do not conclude the input list was updated in place merely because all elements were sent to the save operation.

## 8. Callback Timing Determines What Actually Gets Written

### 8.1. Before Conversion and After Conversion Differ

For MongoDB, the save path can be conceptualized as:

```text
Entity
  -> BeforeConvertCallback returns next entity
  -> mapper creates Document
  -> BeforeSaveCallback receives entity and Document
  -> write Document to store
  -> AfterSaveCallback
  -> return entity to caller
```

This diagram only depicts checkpoints relevant to the lesson; it does not fully depict the order of all events, auditing callbacks, ID handling, versioning, or transaction advice.

| MongoDB Checkpoint | What to Remember When Returning a New Copy |
| --- | --- |
| `BeforeConvertCallback` | Suitable for modifying domain properties before creating the document |
| `BeforeSaveCallback` | Document is already built; changing persistent properties on the entity alone does not automatically re-convert the document |
| `AfterSaveCallback` | Corresponding write has already occurred; returned copy does not automatically trigger another write |
| `AfterConvertCallback` | Affects the entity returned from a read path; does not automatically update data in the store |

### 8.2. Bug: Changing Entity in BeforeSave While Document Still Has Old Value

Misleading example:

```java
import org.bson.Document;

// Illustrative body for a MongoDB BeforeSaveCallback<CatalogItem>.
public CatalogItem onBeforeSave(
        CatalogItem item, Document document, String collection) {

    return item.withSku("SKU-CHANGED");
}
```

This code returns an entity with a new SKU, yet the document was already built from the earlier entity. You cannot conclude the store will write `SKU-CHANGED` from this return value alone.

MongoDB's Javadoc specifies that `BeforeSaveCallback` runs after conversion; entity changes are not used to re-persist the document, and the document's contents are what gets written. Persistent properties should be changed in `BeforeConvertCallback`. [BeforeSaveCallback](https://docs.spring.io/spring-data/mongodb/docs/current/api/org/springframework/data/mongodb/core/mapping/event/BeforeSaveCallback.html).

If the goal is to adjust the document representation to meet store needs, manipulate the document according to that contract. Do not let an implicit entity edit and an independent document edit create two conflicting understandings of the just-saved data.

### 8.3. AfterSave Does Not Mean After Commit

MongoDB's `AfterSaveCallback` runs after the domain object has been persisted and can return the same or a modified instance. [AfterSaveCallback](https://docs.spring.io/spring-data/mongodb/docs/current/api/org/springframework/data/mongodb/core/mapping/event/AfterSaveCallback.html).

Having "after" in the callback name does not prove the enclosing transaction has committed. Changes made only to the returned entity at this stage do not retroactively update the completed write command. Likewise, an error occurring after a write command is not enough to conclude data definitely rolled back if the execution path lacks corresponding transaction guarantees.

Do not call `repository.save` again inside the same callback to "ensure the copy gets saved". That can enter another callback cycle and cause recursion or duplicate writes. Choose the checkpoint matching the change goal from the start.

## 9. Reactive Callbacks Must Emit the Next Entity

### 9.1. Separate Reactive Implementation

```java
import java.util.Locale;
import org.reactivestreams.Publisher;
import org.springframework.core.annotation.Order;
import org.springframework.data.mongodb.core.mapping.event.ReactiveBeforeConvertCallback;
import org.springframework.stereotype.Component;
import reactor.core.publisher.Mono;

@Component
@Order(10)
public final class ReactiveNormalizeCatalogItemCallback
        implements ReactiveBeforeConvertCallback<CatalogItem> {

    @Override
    public Publisher<CatalogItem> onBeforeConvert(
            CatalogItem item, String collection) {

        return Mono.fromSupplier(() -> {
            String normalizedSku = item.sku().strip().toUpperCase(Locale.ROOT);
            return item.withSku(normalizedSku);
        });
    }
}
```

The difference is not in the normalization logic, but in the return contract: the callback returns a `Publisher` emitting the domain object to continue persistence. [ReactiveBeforeConvertCallback](https://docs.spring.io/spring-data/mongodb/docs/current/api/org/springframework/data/mongodb/core/mapping/event/ReactiveBeforeConvertCallback.html).

This reactive example only implements the SKU normalization rule. If the reactive application also needs default-name population, a corresponding reactive handler is required; the synchronous callback in section 5 does not automatically become a reactive callback.

### 9.2. Keeping Values in the Same Pipeline

With a reactive repository, the save result can be used like this:

```java
return reactiveRepository.save(draft)
        .map(saved -> new CatalogItemView(
                saved.id(), saved.sku(), saved.displayName(), saved.version()));
```

Where the result DTO may be:

```java
public record CatalogItemView(
        String id, String sku, String displayName, Long version) {}
```

Do not replace the final value with draft:

```java
// Discards the entity emitted by the save path.
return reactiveRepository.save(draft).thenReturn(draft);
```

That line still awaits completion of the save publisher, yet the result returned to the next layer is the old draft chosen by the application itself.

### 9.3. Improper Return Patterns

| Pattern | Problem |
| --- | --- |
| Creating a `Mono` and not returning it | Infrastructure never receives the transformation |
| Calling `withSku` in `doOnNext` and discarding the result | Only observes or runs side effects; does not replace the stream element |
| Returning `Mono.empty()` to mean "no changes" | Emits no entity to continue; not equivalent to returning the entity intact |
| Returning null instead of a publisher | Violates the publisher-returning contract |
| Calling `subscribe()` inside the callback | Detaches work from the persistence chain and error flow |
| Calling `.block()` to extract an entity | Breaks reactive composition and can block threads |

If no changes are needed, emit the current entity, such as `Mono.just(item)`. If an error should reject the save, represent the error in the appropriate pipeline. Enforce the contract that one input entity produces one valid entity for the next step; do not use callbacks as an implicit filter that drops entities.

## 10. Registration Scope and Cross-Store Boundaries

The `@Component` classes in the examples must be registered in the application context used by the template/repository. If the application creates a custom template and configures callbacks manually, wire the proper instances into that template.

Do not conclude a callback works just because calling `onBeforeConvert` directly produces the expected result. A direct call only verifies the class's logic; it does not confirm persistence infrastructure discovered the callback or invoked the right checkpoint.

Boundaries to keep clear:

| Scenario | What Not to Assume |
| --- | --- |
| Using a MongoDB callback in a JPA application | The JPA provider will invoke that interface |
| Synchronous callback already exists | A reactive template will also use that callback |
| Saving an entity runs callbacks | Every bulk update or direct driver operation runs the same callback |
| Normalizing SKU on save | Derived query parameters or Query by Example probes are auto-normalized |
| Reading an entity runs callbacks | Every projection or aggregation result shares the same lifecycle |
| Callback exists on aggregate root | All nested values are always invoked individually like roots |

For example, saving SKUs as `SKU-204` does not guarantee `findBySku("sku-204")` will automatically uppercase the input. Apply the item-code contract at query-construction points too, or use store-appropriate comparison mechanisms.

Commons provides the shared abstraction; the module decides which read/write paths have corresponding checkpoints. Choose interfaces and signatures by module rather than relying on class names both containing `BeforeSave`.

## 11. Transformation Stability

### 11.1. Avoid Unintended Cumulative Transformations

The example's normalization rule is idempotent:

```text
normalize(normalize(item)) has the same business value as normalize(item)
```

That is a useful property when an entity may be saved multiple times. A callback that unconditionally prepends a prefix or appends a suffix can produce different data on every save:

```text
SKU-204 -> SKU-204-X -> SKU-204-X-X
```

If that growth is not a business requirement, fix the rule rather than hoping the callback runs strictly once over the entity's lifetime.

### 11.2. Immutable Entities Do Not Make Callbacks Automatically Thread-Safe

A callback bean is typically reused across many invocations. Do not store the current entity in a field such as `lastProcessedItem` and use that field to build results. Calls can interleave even though each individual record is immutable.

Keep transformations based on input parameters and dependencies with clear contracts. For simple rules, temporary data belongs in local variables.

If a callback needs timestamps or configuration values, clarify when they are fetched and the policy on retries. Do not let immutable copying mask a transformation with side effects that mutate across runs.

## 12. Practice Exercise and Verification Points

### 12.1. Observing the Callback Chain Without a Database

You can create a standalone callback manager to observe return values:

```java
import org.springframework.data.mapping.callback.EntityCallbacks;
import org.springframework.data.mongodb.core.mapping.event.BeforeConvertCallback;

CatalogItem draft = new CatalogItem(null, "  sku-204  ", null, null);

EntityCallbacks callbacks = EntityCallbacks.create(
        new NormalizeCatalogItemCallback(),
        new DefaultCatalogItemNameCallback());

CatalogItem prepared = callbacks.callback(
        BeforeConvertCallback.class, draft, "catalog_items");
```

Expected output of the practice snippet:

```text
Draft:
  sku         = "  sku-204  "
  displayName = null

Prepared:
  sku         = "SKU-204"
  displayName = "SKU-204"
```

The callback manager receives and returns the entity; this operation has not persisted data and does not run MongoDB's ID/version generation process. Therefore do not use this test's output as evidence of mapping or persistence.

### 12.2. Verification via Repository or Template

In a real integrated application, the following scenarios verify behavior more thoroughly:

| Scenario | What to Observe |
| --- | --- |
| Callback creates a copy | Original is unchanged; result has new data |
| Two chained callbacks | Second callback receives the value returned by the first |
| Entity with existing ID/version | Copy preserves metadata outside modification scope |
| Already-normalized SKU | Value does not change further when rule runs again |
| User-supplied display name | Not overwritten by default-name callback |
| Save then read back | Data in store matches changes intended for persistence |
| Returning entity in BeforeSave | Distinguish returned data from the document actually written |
| Reactive save | DTO is built from the entity emitted by `save`, not from draft |
| Direct update path | Confirm presence or absence of checkpoint per store contract |

Check the values of ID, SKU, name, and version against each expectation, rather than comparing the whole record against draft. After saving, persistence-managed values may differ from the input even when callback logic is completely accurate.

With immutable objects, return values link states into a clear processing flow: the callback returns the next entity, infrastructure uses that entity at the appropriate checkpoint, and the caller continues from the persistence result. Keeping these three handoffs intact prevents new data from existing only in a discarded copy or in a return value that disagrees with persisted data.