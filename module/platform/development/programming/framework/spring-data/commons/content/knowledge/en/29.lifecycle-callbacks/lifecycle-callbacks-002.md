# EntityCallbacks and ReactiveEntityCallbacks

## 1. A Callback Is an Intervention Point in the Entity Processing Path

In the **Lifecycle and Callbacks** chapter of the **SPRING_DATA_COMMONS** module, `EntityCallbacks` and `ReactiveEntityCallbacks` provide the mechanism to invoke callbacks by entity type and receive the processed result.

For example, before converting an order into storage data, the application wants to normalize the reference code:

~~~text
"  order-2025-001  " → "ORDER-2025-001"
~~~

The issue is not just calling a function. The infrastructure must determine which callbacks apply to the entity type, the order among callbacks, and how to pass the result to the next step. With reactive, the result must also stay inside a Publisher chain rather than being processed in a detached way.

These two Commons abstractions solve that dispatching problem. Lifecycle points such as before-convert or before-save and concrete callback signatures are provided by the Spring Data module.

Do not assume every `save` call in every store goes through the same set of callbacks.

## 2. Three Components to Distinguish

| Component | Role |
| --- | --- |
| `EntityCallback<T>` | Common marker interface for callbacks bound to entity type `T` |
| Concrete callback interface | Defines the method, additional arguments, and result type of an intervention point |
| `EntityCallbacks` or `ReactiveEntityCallbacks` | Finds and invokes matching callbacks, passing results through in one dispatch |

`EntityCallback<T>` does not itself define a common method such as `onSave(T)`. Sub-interfaces define the method to invoke.

For example, two modules may both have a before-save callback yet accept different arguments:

- A document module may provide the converted document and the collection name.
- A relational module may provide aggregate change information.
- An application-defined interface may accept a custom logical context label.

You cannot simply swap an import from one module to another and assume the method stays identical.

### 2.1. Two Dispatchers

| Criterion | EntityCallbacks | ReactiveEntityCallbacks |
| --- | --- | --- |
| How dispatch result is received | Direct entity | `Mono<T>` |
| Concrete callback method | Returns entity per synchronous contract | Returns Publisher containing entity per reactive contract |
| Error reporting | Throws exception | Emits error signal in pipeline; must also avoid unintended eager errors |
| How callbacks are chained | Previous result becomes next input | Previous reactive result is chained into the next step |
| Persistence path used | Integrated synchronous infrastructure | Integrated reactive infrastructure |

Both use the `EntityCallback<T>` marker in the Commons callback model. Reactiveness does not come from placing an annotation on a synchronous callback, but from the callback interface and dispatch path used.

## 3. Processing Flow: The Returned Entity Is Input to the Next Step

A single dispatch can be visualized as follows:

~~~mermaid
flowchart LR
    A["Input entity"] --> B["Select callbacks by interface and entity type"]
    B --> C["First callback"]
    C --> D["First resulting entity"]
    D --> E["Next callback"]
    E --> F["Final resulting entity"]
    F --> G["Caller's next processing step"]
~~~

The output entity does not have to be the same object instance as the input.

This matters for immutable models:

~~~text
initial order
    → callback creates new order
    → store must use new order to continue
~~~

If the application invokes a callback but ignores the return value, changes can be lost.

For synchronous callbacks, the method must return a valid entity per contract. If no change is needed, return the received entity itself; do not return `null` to indicate "skip".

For reactive callbacks, return a Publisher that emits an entity. Do not use an empty Publisher as a default way to say "no change".

## 4. Store-Independent Example: Synchronous Callback

This section illustrates using the dispatcher directly. An application-defined interface does not automatically become a repository lifecycle point.

In practice, each public type is placed in its own Java file. The example uses an immutable class to clarify the role of the return value.

### 4.1. Sample Entity

~~~java
import java.util.Objects;

public final class PurchaseOrder {

    private final String id;
    private final String reference;

    public PurchaseOrder(String id, String reference) {
        this.id = id;
        this.reference = Objects.requireNonNull(
                reference, "reference");
    }

    public String getId() {
        return id;
    }

    public String getReference() {
        return reference;
    }

    public PurchaseOrder withReference(String reference) {
        return new PurchaseOrder(id, reference);
    }
}
~~~

This class serves the dispatch example. Immutable entity mapping, constructor selection, and ID assignment during persistence must follow the capabilities of the actual store.

### 4.2. Callback Interface

~~~java
import org.springframework.data.mapping.callback.EntityCallback;

public interface NormalizeReferenceCallback<T>
        extends EntityCallback<T> {

    T onNormalizeReference(T entity, String logicalScope);
}
~~~

`logicalScope` is an argument passed in by the example caller. Commons does not automatically look up tenant, request, or collection to supply for this argument.

### 4.3. Ordered Implementation

~~~java
import java.util.Locale;

import org.springframework.core.Ordered;

public final class OrderReferenceCallback
        implements NormalizeReferenceCallback<PurchaseOrder>, Ordered {

    @Override
    public PurchaseOrder onNormalizeReference(
            PurchaseOrder entity,
            String logicalScope) {

        String normalized = entity.getReference()
                .trim()
                .toUpperCase(Locale.ROOT);

        return entity.withReference(normalized);
    }

    @Override
    public int getOrder() {
        return -100;
    }
}
~~~

`Locale.ROOT` ensures this technical normalization does not depend on the machine's default locale. The normalization rule is just an illustrative choice; the application must use the rule appropriate for its reference codes.

### 4.4. Calling the Dispatcher

~~~java
import org.springframework.data.mapping.callback.EntityCallbacks;

public final class SynchronousCallbackExample {

    public PurchaseOrder normalize(PurchaseOrder input) {
        EntityCallbacks callbacks = EntityCallbacks.create(
                new OrderReferenceCallback());

        return callbacks.callback(
                NormalizeReferenceCallback.class,
                input,
                "manual-example");
    }
}
~~~

If the input has reference `"  order-2025-001  "`, the returned result has reference `"ORDER-2025-001"`.

The original object still keeps the old reference because the callback creates a copy.

Creating the dispatcher inside the method is only to keep the example readable. In an application, you can configure and reuse an appropriate dispatcher rather than recreating the registry per entity.

More importantly, this code is an explicit application call. A repository will not automatically invoke `NormalizeReferenceCallback` just because that interface extends `EntityCallback`.

## 5. Callback Registration and Entity Type Discovery

Two usage directions must be kept distinct:

1. **Application-driven dispatch:** create a registry with concrete callbacks and call `callback(...)`.
2. **Store lifecycle:** register an implementation of the interface that the module actually invokes in its pipeline.

Infrastructure can discover callbacks from beans in the Spring container when configured accordingly. Creating a standalone dispatcher does not automatically replace the dispatcher used by the store.

When callbacks are selected by entity type, generic type information helps narrow the scope:

~~~text
BeforeConvertCallback<PurchaseOrder>
~~~

differs in intent from:

~~~text
BeforeConvertCallback<Object>
~~~

A callback declared for `Object` can have a very broad scope. Only use it when you genuinely want to handle multiple entity types and have controlled the applicability conditions.

### 5.1. Prefer Implementations with Clear Type Information

A class or enum implementing a concrete callback interface generally helps the framework resolve the entity type more easily.

Lambdas can make generic type information harder to infer from the runtime class. That can affect callback filtering and dispatch cost.

Do not assume a lambda assigned to a generic variable in source code always retains complete generic metadata for bean discovery mechanisms.

The examples in this lesson use named classes to make the interface, entity type, and ordering explicit.

### 5.2. Arguments Must Match the Callback Method

When dispatching directly, the caller must supply additional arguments matching the interface signature:

~~~java
callbacks.callback(
        NormalizeReferenceCallback.class,
        order,
        "orders");
~~~

The string `"orders"` here is only a logical label. It does not automatically become a store-validated collection name.

Do not force arguments from a MongoDB callback into a JDBC or custom interface just because they both happen "before save".

## 6. Callback Ordering and Its Limits

Callbacks can declare order using Spring mechanisms, such as implementing `Ordered` or using `@Order` when supported by the infrastructure.

Lower order values take precedence and run earlier.

Example within a single dispatch:

~~~text
-100: normalize reference
   0: validate reference after normalization
 100: enrich derived information
~~~

That way, the validation callback can receive the entity returned by the normalization callback.

If two callbacks have the same order, do not rely on an uncommitted relative order. Assign distinct orders whenever logic has dependencies.

There are three important boundaries:

- Order within one callback group does not reorder the before-convert and before-save stages themselves.
- Callback order is not shared by default with application event listener order.
- Order within a single operation does not serialize concurrent persistence requests.

If callback B always needs the output of A, verify both the ordering and that the caller continues with the returned entity, rather than relying only on mutations to the original object.

## 7. Reactive Example: The Publisher Must Contain the Resulting Entity

For reactive, do not turn a synchronous callback into reactive by calling `subscribe()` inside it.

You need an interface with a Publisher-returning contract and a reactive dispatch path.

### 7.1. Example's Custom Reactive Interface

~~~java
import org.reactivestreams.Publisher;
import org.springframework.data.mapping.callback.EntityCallback;

public interface ReactiveNormalizeReferenceCallback<T>
        extends EntityCallback<T> {

    Publisher<T> onNormalizeReference(
            T entity, String logicalScope);
}
~~~

This interface still uses the `EntityCallback<T>` marker. The method returns a Publisher and the caller uses `ReactiveEntityCallbacks`.

### 7.2. Non-Blocking Implementation

~~~java
import java.util.Locale;

import reactor.core.publisher.Mono;

public final class ReactiveOrderReferenceCallback
        implements ReactiveNormalizeReferenceCallback<PurchaseOrder> {

    @Override
    public Mono<PurchaseOrder> onNormalizeReference(
            PurchaseOrder entity,
            String logicalScope) {

        return Mono.fromSupplier(() -> {
            String normalized = entity.getReference()
                    .trim()
                    .toUpperCase(Locale.ROOT);

            return entity.withReference(normalized);
        });
    }
}
~~~

`Mono<PurchaseOrder>` is a concrete return type conforming to the `Publisher<PurchaseOrder>` contract.

`Mono.fromSupplier(...)` defers normalization until the publisher is executed upon subscription. The example performs no I/O.

### 7.3. Keeping the Result in the Pipeline

~~~java
import org.springframework.data.mapping.callback.ReactiveEntityCallbacks;

import reactor.core.publisher.Mono;

public final class ReactiveCallbackExample {

    private final ReactiveEntityCallbacks callbacks =
            ReactiveEntityCallbacks.create(
                    new ReactiveOrderReferenceCallback());

    public Mono<PurchaseOrder> normalize(PurchaseOrder input) {
        return callbacks.callback(
                ReactiveNormalizeReferenceCallback.class,
                input,
                "manual-example");
    }
}
~~~

The caller continues returning or chaining this `Mono` into its pipeline.

Merely constructing a `Mono` is not enough to prove the operation completed. The reactive stream must be subscribed at the appropriate boundary, such as by the web framework or application orchestration layer.

The custom reactive interface here is not automatically invoked by a store either. It illustrates the dispatch mechanism independently of a module's lifecycle hooks.

## 8. Important Rules for Reactive Callbacks

### 8.1. Do Not Subscribe Internally

The following pattern detaches work from the main processing chain:

~~~java
auditService.record(entity).subscribe();
return Mono.just(entity);
~~~

Then the caller can receive the entity before `record` finishes. Errors from the side work also no longer propagate along the same pipeline.

If the work genuinely belongs in the callback, chain it into the returned publisher:

~~~java
return auditService.record(entity)
        .thenReturn(entity);
~~~

This assumes `record` returns a publisher that completes once the required task is done. It only illustrates composition and does not claim calling external services is appropriate in every callback.

### 8.2. Do Not Block to Obtain Results

Calling `block()` inside a reactive callback can stall processing threads, break the execution model, and fail on threads that disallow blocking.

Changing the return type to `Mono` does not make an inner synchronous JDBC or HTTP call non-blocking.

If blocking dependencies remain, an appropriate integration design and execution scheduler are needed. Do not treat arbitrarily wrapping with `Mono.just(...)` as having solved the issue.

### 8.3. Do Not Return an Empty Publisher to Mean "Keep Unchanged"

If the entity is unchanged:

~~~java
return Mono.just(entity);
~~~

Do not use:

~~~java
return Mono.empty();
~~~

An empty publisher emits no entity to pass to subsequent callbacks or save steps. Do not rely on uncommitted fallback behavior.

Similarly, `then()` drops the entity value. When you need to wait for a step to finish and return the entity, `thenReturn(entity)` can be used when semantically appropriate.

The callback contract is one resulting entity per input entity. Do not use a `Flux` emitting multiple entities to multiply save operations.

### 8.4. Place Deferred Work in the Right Spot

The following two snippets do not execute work at the same time:

~~~java
return Mono.just(normalize(entity));
~~~

~~~java
return Mono.fromSupplier(() -> normalize(entity));
~~~

The first calls `normalize` when the Java expression is evaluated to build the publisher. The second calls the supplier when that publisher is subscribed.

If you need subscription-time context access or to defer work that may throw exceptions, choose the appropriate composition instead of eagerly computing results too early.

Callbacks must ensure non-null results. A supplier returning null can create a publisher that emits no value, dropping the entity from the chain.

### 8.5. Retries and Resubscriptions Can Re-Run Work

A cold pipeline can be subscribed multiple times. Retrying within a scope that includes the callback can also re-run the callback.

String normalization under the same rule is generally easy to design to be idempotent:

~~~text
normalize(normalize(value)) = normalize(value)
~~~

Conversely, sending notifications, incrementing external counters, or creating new resources can repeat if the callback re-runs.

Do not assume a callback executes strictly once over an entity's entire lifecycle.

## 9. Store Integration Example: MongoDB Before-Convert

The next two examples use real Spring Data MongoDB interfaces. They illustrate callback implementations and do not supply full MongoDB configuration or immutable entity mapping for an application.

Synchronous and reactive callbacks are two distinct interfaces. Choose the implementation matching the MongoDB pipeline your application uses.

### 9.1. Synchronous Callback

~~~java
import java.util.Locale;

import org.springframework.data.mongodb.core.mapping.event.BeforeConvertCallback;
import org.springframework.stereotype.Component;

@Component
public final class MongoOrderBeforeConvert
        implements BeforeConvertCallback<PurchaseOrder> {

    @Override
    public PurchaseOrder onBeforeConvert(
            PurchaseOrder entity,
            String collection) {

        String normalized = entity.getReference()
                .trim()
                .toUpperCase(Locale.ROOT);

        return entity.withReference(normalized);
    }
}
~~~

When the corresponding MongoDB infrastructure detects the bean and invokes the before-convert hook for this entity, the returned entity is used in the rest of the pipeline.

`collection` is an argument provided by the MongoDB integration point. It is not an argument present in every Commons callback.

### 9.2. Reactive Callback

~~~java
import java.util.Locale;

import org.springframework.data.mongodb.core.mapping.event.ReactiveBeforeConvertCallback;
import org.springframework.stereotype.Component;

import reactor.core.publisher.Mono;

@Component
public final class ReactiveMongoOrderBeforeConvert
        implements ReactiveBeforeConvertCallback<PurchaseOrder> {

    @Override
    public Mono<PurchaseOrder> onBeforeConvert(
            PurchaseOrder entity,
            String collection) {

        return Mono.fromSupplier(() -> {
            String normalized = entity.getReference()
                    .trim()
                    .toUpperCase(Locale.ROOT);

            return entity.withReference(normalized);
        });
    }
}
~~~

Registering a synchronous `BeforeConvertCallback` does not mean a reactive template will automatically adapt it to `ReactiveBeforeConvertCallback`. The reverse does not happen automatically either.

If an application uses both access paths, configure and verify each path separately. You can share a pure normalization function to avoid duplicating rules, while still needing adapters for the exact interfaces.

### 9.3. Before-Convert and Before-Save Are Not Equivalent

In MongoDB, before-convert is the convenient place to alter domain values before they are converted into a `Document`.

At before-save, the storage document has already been created. The module's callback signature can provide both the entity and the document for processing.

Therefore:

- Modifying the entity before conversion lets conversion see the new values.
- Modifying the entity after the document is created does not by itself guarantee the document changes too.
- Modifying the document directly requires keeping the relationship between stored data and returned entity clear.

This example explains why you must choose the right lifecycle point. It does not prescribe a universal before-save signature for JDBC, R2DBC, or other stores.

## 10. Support Scope by Module and Operation Path

| Infrastructure | Accurate Reading About Callbacks |
| --- | --- |
| Spring Data Commons | Provides markers and dispatchers; does not automatically wire every repository to every callback |
| Spring Data MongoDB | Has mapping-stage callbacks, with corresponding synchronous and reactive interfaces |
| Spring Data JDBC | Has callback hooks in aggregate processing paths; signatures and semantics belong to the relational module |
| Spring Data R2DBC | Has reactive callback hooks along the module's persistence path |
| Spring Data JPA | Lifecycles like `@PrePersist` and entity listeners are handled by the JPA provider; not identical to Commons dispatch |
| Other modules | Must verify interfaces, stages, and integrated operations in the actual module |

Do not create an `EntityCallback` implementation and assume it will be called solely because the repository extends `CrudRepository`.

`CrudRepository` and `ReactiveCrudRepository` describe data-access contracts. The specific store implementation and pipeline determine the callback points.

### 10.1. Bulk Updates May Not Materialize Individual Entities

A direct conditional update statement may not instantiate individual entities in memory. In that case, do not expect entity-conversion callbacks to run the way they do for `save(entity)`.

Operation paths to examine separately include:

- Saving or inserting an entity.
- Saving multiple entities.
- Updating via statement or conditional API.
- Deleting by entity or by ID.
- Bulk operations.
- Reading entities, DTOs, or projections.

This list does not assert that all of the paths above do or do not have callbacks. It reminds you that each path must be checked per module.

### 10.2. Aggregate Root Callbacks Do Not Guarantee Callbacks for Every Child Object

An aggregate may contain multiple nested objects. Stores do not necessarily dispatch separate callbacks for every object across the entire graph.

If child data needs normalization, you can enforce the rule in the aggregate or an explicit domain function, rather than assuming every nested object is an independent lifecycle target.

## 11. Callbacks, Application Events, and Domain Events

All three mechanisms may appear in the same application, yet they serve different purposes.

| Mechanism | Key Point to Remember |
| --- | --- |
| Entity callback | Participates in a pipeline with a contract to return an entity or entity Publisher |
| Store application event | Notifies events per the module's event mechanism and publication paths |
| Aggregate domain event | Represents what happened at the business level per configured publication mechanism |

Application event listeners do not inherently share the same entity-transformation contract as callbacks.

If the application event multicaster is configured asynchronously, you cannot assume listeners have finished before the save path continues. Entity callbacks are appropriate when you need a step inside the processing chain whose returned entity will be used.

Some modules have both mapping events and entity callbacks. Do not register the same rule in both and assume it only runs once.

Also do not use `@Order` on listeners to infer a global order across all events and callbacks. You must inspect the module's pipeline.

## 12. After-Save Does Not Mean the Transaction Has Committed

An after-save callback usually refers to a point in the store's persistence operation. It does not itself guarantee the enclosing transaction has committed successfully.

Possible scenario:

1. A save operation completes the write step inside a transaction.
2. The callback or subsequent code runs.
3. Another error causes the transaction to roll back.

If an email was sent or an external service was called in step 2, rolling back the database does not automatically undo external side effects.

Therefore, choose the mechanism based on your goal:

- Modify entity before persistence: use an appropriate callback if the store path supports it.
- Execute only after commit: use an appropriate transaction-completion mechanism.
- Ensure event publication intent is recorded with data: consider an outbox design and handle publication separately.

These options still require actual transaction configuration and I/O paths. Callbacks do not open transactions or turn multiple systems into a single transaction.

The same applies to reactive: a publisher completing at a callback point is not a guarantee that the entire application transaction has committed.

## 13. Auditing and Custom Callbacks

Auditing may be integrated via store callbacks or other lifecycle mechanisms depending on the module.

When using `@CreatedDate`, `@LastModifiedDate`, or creator info, you must enable and configure auditing accordingly. Adding a custom callback does not automatically enable auditing.

If an application callback depends on an auditing field:

1. Identify which stage auditing runs in.
2. Check ordering relative to same-stage callbacks if applicable.
3. Ensure callbacks use the entity returned by the preceding step.
4. Do not rely on the ordering of a different module.

Do not manually reset creation time on every before-save if auditing manages that field. Two mechanisms writing to the same field can produce unpredictable results.

With reactive auditing, the auditor source must also be resolved within the reactive context as configured by the module. Reading the user from a thread-local variable is not guaranteed to work when the pipeline switches threads.

## 14. Errors, Concurrency, and Callback Responsibilities

### 14.1. Errors Must Follow the Pipeline Contract

Synchronous callbacks can reject data with exceptions. Reactive callbacks should emit errors in the publisher when processing conditions are not met.

Do not swallow all errors and return the original entity when a rule is mandatory. For instance, failed normalization or missing required metadata should not be turned into an apparently successful save.

A callback error does not automatically revert every side effect that happened earlier. Rollback capability depends on the transaction, store, and participating resources.

### 14.2. Callback Beans Should Avoid Per-Request State

Callbacks can typically be used by multiple concurrent operations. Do not hold the current entity or current tenant in a mutable field on a shared bean.

Safer state is immutable configuration injected via the constructor.

If per-subscription data is needed in reactive, you can use Reactor Context at the right boundary. That context must be populated by the caller; the dispatcher does not automatically create the current tenant or user.

Skeleton example reading context in a reactive callback:

~~~java
return Mono.deferContextual(context -> {
    if (!context.hasKey("operationSource")) {
        return Mono.error(
                new IllegalStateException(
                        "Missing operationSource"));
    }

    return Mono.just(entity);
});
~~~

The example only illustrates reading context at subscription time. In an application, clearly decide the key's data type, where context is written, and how missing context is handled.

Do not treat arbitrary context variables as proof that a user has been authenticated.

### 14.3. Immutable Entities Help Control Reuse

If two pipelines share a mutable object, a callback mutating that object can create unintended interactions.

Returning an immutable copy makes inputs and outputs clearer. The caller must still continue with the returned copy.

Callbacks also do not replace having entities uphold critical invariants. If a domain rule must always hold, design it in the domain or appropriate business layer, especially when update paths bypass callbacks.

## 15. Relationship with Repositories, Queries, and Projections

### 15.1. Using the Save Result

Besides callback results, the caller must also use the persistence result:

~~~java
PurchaseOrder saved = repository.save(order);
~~~

The `saved` reference may hold values or a copy returned by the pipeline. Do not assume all changes appear on the original `order`.

With a reactive repository:

~~~java
return repository.save(order);
~~~

Keep that result in the pipeline. A pattern like `thenReturn(order)` after save can make the caller receive the input object instead of the entity returned by persistence.

These snippets assume the repository is configured for the corresponding domain and store; they do not create a working repository solely from Commons' dispatcher.

### 15.2. Derived Queries Need the Same Data Convention

If a callback normalizes reference to uppercase before saving, search parameters must also be processed according to the application's query contract.

A before-write callback does not automatically normalize every argument passed to `findByReference(...)`.

Also consider impact on existing data: adding a callback today does not automatically fix previously saved records.

### 15.3. Pagination and Sorting

A callback can populate values used for sorting at write time. However, it does not automatically create indexes or guarantee stable ordering for pagination.

If a value is recomputed on read, that does not mean the store sorted by the new value. Database sorting occurs according to the stored data and query expression the store actually uses.

### 15.4. Projections and Query by Example

A query returning a DTO or projection may take a different mapping path from a query returning a full entity. Do not assume every entity callback applies to every result shape.

Query by Example uses probes and matchers according to store capabilities. Entity save callbacks do not automatically convert a probe into a normalized version.

If a normalization rule must be shared across writes, searches, and probes, extract a pure rule function and call it at the appropriate places, rather than expecting callbacks to run on every path.

## 16. How to Verify According to Contract

Do not merely verify that a callback was invoked. Verify which entity is passed forward and what data actually reaches the store.

| Scenario | What to Verify |
| --- | --- |
| Callback returns a copy | Next step receives the copy; old object is not mistakenly reused |
| Two ordered callbacks | Later callback sees the result of the earlier callback |
| Out-of-scope entity type | Callback is not applied unintentionally |
| No data changes | Callback still returns a valid entity |
| Synchronous callback throws error | Persistence path reports error per contract |
| Reactive callback emits error | Error propagates in pipeline, not detached by internal subscribe |
| Publisher not yet subscribed | Work is not inferred to have completed |
| Retry or resubscription | Repeated side effects are controlled |
| Reading per-subscription context | Context matches each pipeline, not leaked in fields |
| Save entity via real repository | Store invokes configured callbacks |
| Direct or bulk update | Clearly verify whether it passes through callbacks or not |
| Auditing and custom callbacks | Stages and order produce desired outcome |
| Transaction rolls back after save | External side effects are not mistaken as rolled back too |
| Projection or DTO | Do not generalize callbacks from the full-entity return path |

There are two distinct verification levels:

- Standalone dispatch verifies callback selection, ordering, and passing of resulting entities.
- Store integration verifies lifecycle points, conversion, persisted data, and actual access paths.

A successful dispatcher call does not prove the repository uses that registry.

The code snippets in this lesson are illustrative examples. They are not reports of executed tests, running stores, or verified configuration for a specific project.

## 17. Diagnosing Common Errors

| Symptom | Possibilities to Check | Resolution Approach |
| --- | --- | --- |
| Callback does not run on save | Wrong interface, missing registration, or unintegrated operation path | Inspect store, pipeline, and callback discovery |
| Custom-defined callback does not run automatically | No caller dispatches that interface | Invoke explicitly or integrate into application adapter |
| Callback runs but value is not saved | Returned entity ignored or post-conversion stage chosen | Inspect continuing entity and storage representation |
| Reactive has no effect | Publisher not subscribed or not chained into pipeline | Return publisher across the proper processing boundary |
| Save finishes before side task | Internal subscribe present | Chain task into returned publisher if part of callback contract |
| Entity vanishes in chain | Empty publisher, supplier returning null, or `then` dropping value | Ensure resulting entity is emitted |
| Rule runs twice | Registered both event listener and callback, or retries | Remove duplicate processing and verify idempotency |
| Callback applies too broadly | Overly broad generic or hard-to-infer implementation type | Use class with concrete entity type |
| Two operations mix data | Callback holds mutable per-request state | Use immutable state and properly scoped context |
| After-save sent notification but transaction rolled back | Confused lifecycle point with after-commit | Choose appropriate transaction-completion or outbox mechanism |

Do not fix errors by calling `repository.save(...)` again from inside a callback already within the save path without a clear design. That can cause recursion, repeated side effects, or unintended extra writes.

## 18. Self-Check

**Is `EntityCallback` an interface containing a built-in `onSave` method?**

No. It is a marker with an entity generic parameter. Concrete callback interfaces define the method and arguments.

**Why is a callback allowed to return a new entity?**

So the next processing step can use the transformed result, including with immutable entities. Therefore the return value must be retained and passed along.

**Does defining a custom callback interface cause a repository to invoke it?**

No. You need a caller that dispatches that interface. Store lifecycles only integrate points supported by the module.

**Do synchronous callbacks run automatically in reactive pipelines?**

Not by default. You must use the interface and dispatch path matching the reactive store.

**Why not use `Mono.empty` when there is no change?**

Because the chain needs an entity to continue. Emit the incoming entity itself if no change is needed.

**Does `Order` guarantee two requests will not run concurrently?**

No. It orders callbacks within a dispatch scope, not across the entire application as a lock.

**Is before-save always appropriate for changing a domain field?**

No. If the storage representation has already been built, changing the entity may not change the data about to be written. Choose the stage and store contract carefully.

**Does after-save mean the transaction has committed?**

No. The enclosing transaction may not have finished yet. Side effects that must occur after commit must use an appropriate transaction mechanism.

**What should be remembered when using callbacks alongside Commons abstractions?**

Callbacks coordinate entity processing at integrated points. Repositories, derived queries, projections, pagination, Query by Example, and auditing still have store-specific processing paths and limitations.