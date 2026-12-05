# Distinguishing EntityCallback from Lifecycle ApplicationEvent

## 1. Two Mechanisms Coexisting in the Lifecycle with Different Contracts

In the **Lifecycle and Callbacks** chapter of the **SPRING_DATA_COMMONS** module, an entity may pass through both callbacks and store lifecycle events.

For instance, before saving a product, an application wants to:

- Normalize the SKU code.
- Observe that the product is passing through the conversion step.
- Emit a notification after the business transaction succeeds.

These three needs should not be lumped into a single call that "runs before or after save".

`EntityCallback` serves an intervention point with a contract to return an entity or an entity-containing publisher. Lifecycle `ApplicationEvent` notifies that a store step has occurred or is about to occur via Spring's event mechanism.

If you need to replace an entity with an immutable copy and let the pipeline continue with that copy, callbacks are the right mechanism when the store supports that intervention point.

If you need to observe a lifecycle event, a listener is an option. However, when the listener completes, how errors propagate, and how it relates to transactions depend on event configuration.

"After save" is also not enough to conclude "after commit". That is a separate boundary that must be designed explicitly.

## 2. Direct Comparison Table

| Criterion | Entity Callback | Lifecycle ApplicationEvent |
| --- | --- | --- |
| Contract provider | Commons provides marker and dispatcher; store defines concrete callbacks | Store defines events; Spring provides publication and listener mechanism |
| Result delivery path | Returns entity or entity Publisher per interface | Listeners usually handle notifications; no general contract to replace the entity in the pipeline |
| Immutable entity | Can return a new entity for the next step | Cannot assume listener return values replace the source of the save operation |
| Mutable entity | Can mutate and return if contract permits | Synchronous listener may view and mutate a shared object; that does not create a callback-equivalent replacement contract |
| Synchronous execution | Synchronous dispatcher returns result to caller | Default multicaster typically invokes listeners synchronously on the publishing thread |
| Reactive execution | Has corresponding reactive dispatcher and callback interfaces | ApplicationEvent does not automatically become a Publisher inside the pipeline |
| Asynchronous execution | Does not detach a task from the callback chain on its own | Can use an executor or asynchronous listener mechanism |
| Ordering | Per ordering mechanism within dispatch and stage scope | Per listener mechanism, multicaster, and asynchronicity |
| Relation to commit | Does not itself guarantee transaction committed | Lifecycle event also does not itself guarantee commit |
| Store scope | Only callback points integrated by the module | Only events and publication paths actually emitted by the module |

`EntityCallback<T>` is a marker interface; it does not contain a universal `onSave` method for every store.

Specific methods live on module interfaces such as before-convert or before-save. This lets stores supply distinct arguments without imposing an identical lifecycle on every database.

## 3. Reading Order Properly: Publishing an Event First Does Not Always Mean the Listener Finishes First

At corresponding integration points in Spring Data MongoDB, a lifecycle event may be published before the same-stage callback is invoked.

Illustrative orientation for before-convert:

~~~mermaid
flowchart TD
    A["Input entity"] --> B["Publish BeforeConvertEvent"]
    B --> C["Invoke BeforeConvertCallback"]
    C --> D["Receive returned entity"]
    D --> E["Convert entity to Document"]
    E --> F["Subsequent save steps"]
~~~

This diagram describes the order on that integration path, not a mandatory pipeline for every store.

In particular, the arrow from publication to callback does not automatically guarantee all listeners have completed:

- For synchronous listeners, listener processing runs inside the publication call.
- For listeners dispatched to an executor, publication may only hand off the work.
- The callback may begin while an asynchronous listener is still executing.

Therefore, do not use an asynchronous listener to normalize a field and expect the before-convert callback or conversion to reliably see the result.

If the result is needed in the next step, place the logic at a point with an explicit result-coordination contract.

## 4. Callback Example: Normalizing SKU with a New Entity

The following example uses Spring Data MongoDB's before-convert hook to illustrate the returned-entity contract. Each public type goes in its own Java file in practice.

`CatalogEntry` below is a simplified model for illustration. Persistence configuration, constructor selection, and ID handling for immutable entities must still align with the store in a real project.

### 4.1. Immutable Entity

~~~java
import java.util.Objects;

public final class CatalogEntry {

    private final String id;
    private final String sku;

    public CatalogEntry(String id, String sku) {
        this.id = id;
        this.sku = Objects.requireNonNull(sku, "sku");
    }

    public String getId() {
        return id;
    }

    public String getSku() {
        return sku;
    }

    public CatalogEntry withSku(String sku) {
        return new CatalogEntry(id, sku);
    }
}
~~~

### 4.2. Store Callback

~~~java
import java.util.Locale;

import org.springframework.data.mongodb.core.mapping.event.BeforeConvertCallback;
import org.springframework.stereotype.Component;

@Component
public final class NormalizeCatalogSkuCallback
        implements BeforeConvertCallback<CatalogEntry> {

    @Override
    public CatalogEntry onBeforeConvert(
            CatalogEntry entity,
            String collection) {

        String normalized = entity.getSku()
                .trim()
                .toUpperCase(Locale.ROOT);

        return entity.withSku(normalized);
    }
}
~~~

The `trim` and uppercase rule is an illustrative policy for SKUs. `Locale.ROOT` keeps this technical normalization independent of the default locale.

When the corresponding MongoDB pipeline invokes the callback, the returned entity has the new SKU. The original object is not mutated.

Before-convert must be chosen because the goal is changing a domain value before building the storage document. If the document has already been built at a later stage, changing only the entity does not necessarily change the document.

### 4.3. Observing the Dispatch Contract Directly

The dispatch portion can be illustrated without accessing a database:

~~~java
import org.springframework.data.mapping.callback.EntityCallbacks;
import org.springframework.data.mongodb.core.mapping.event.BeforeConvertCallback;

public final class CallbackDispatchExample {

    public CatalogEntry normalize(CatalogEntry input) {
        EntityCallbacks callbacks = EntityCallbacks.create(
                new NormalizeCatalogSkuCallback());

        return callbacks.callback(
                BeforeConvertCallback.class,
                input,
                "catalog");
    }
}
~~~

With an input whose SKU is `"  sku-001  "`:

~~~text
input.getSku()   = "  sku-001  "
result.getSku()  = "SKU-001"
~~~

This snippet only demonstrates calling the dispatcher and keeping the resulting entity. It does not persist data or prove that a repository uses the registry created inside the method.

In an application, the store must be configured to detect and use callback beans via the module's mechanism.

## 5. Lifecycle Listener Example: Observing the Before-Convert Step

The same MongoDB module provides the `BeforeConvertEvent` event and a listener support class:

~~~java
import java.util.logging.Logger;

import org.springframework.data.mongodb.core.mapping.event.AbstractMongoEventListener;
import org.springframework.data.mongodb.core.mapping.event.BeforeConvertEvent;
import org.springframework.stereotype.Component;

@Component
public final class CatalogLifecycleObserver
        extends AbstractMongoEventListener<CatalogEntry> {

    private static final Logger LOGGER =
            Logger.getLogger(
                    CatalogLifecycleObserver.class.getName());

    @Override
    public void onBeforeConvert(
            BeforeConvertEvent<CatalogEntry> event) {

        LOGGER.fine("Observed CatalogEntry before conversion");
    }
}
~~~

This listener records a lifecycle point. The method returns `void`, not a replacement entity.

Even if the listener calls:

~~~java
event.getSource().withSku("SKU-001");
~~~

that call merely creates a new object in the immutable example. Without another contract consuming that object, the save pipeline is still not instructed to replace the source with the new object.

This is a key design difference between "I handled an event" and "I return a new entity for the next step to use".

### 5.1. Do Not Claim Listeners Can Never Modify Data

If an event carries a mutable entity and the listener runs synchronously, the listener can mutate the shared object that the pipeline continues using afterward.

Therefore, saying "ApplicationEvent is strictly read-only and can never alter data" is too absolute.

The issue is that the event mechanism does not provide the same return-value entity-replacement contract as callbacks. Relying on mutation also depends on shared objects, ordering, execution threads, and conversion stage.

For mandatory logic requiring transformed data, an appropriate callback generally expresses intent more clearly and supports immutable entities better.

### 5.2. EventListener Return Values Do Not Replace the Entity Being Saved

`ApplicationListener.onApplicationEvent(...)` has return type `void`.

With `@EventListener` methods, a return value may be published further by the framework as another event per that listener's contract. It must not be understood as a replacement entity for the ongoing repository operation.

A listener returning `CatalogEntry` is not equivalent to `BeforeConvertCallback<CatalogEntry>` returning `CatalogEntry`.

## 6. ApplicationEvent Does Not Mean Asynchronous by Default

A common misconception is that events always run "in the background" while callbacks always run "in the foreground".

Distinguish:

- Publication hands the event off to the publishing mechanism.
- Multicaster and listener configuration determine how listeners are invoked.
- Callbacks attach to the processing path with an explicit result contract.

`SimpleApplicationEventMulticaster` invokes listeners synchronously by default when no executor is configured for execution.

When an executor is configured, listeners eligible for asynchronous execution may be handed to the executor. Do not claim every listener in the application is moved to another thread; certain listener types have distinct contracts.

Beyond the multicaster, an application can also use asynchronous mechanisms on listeners. In that case, inspect thread switching and exception handling separately.

### 6.1. Why Switching the Multicaster Can Expose a Flawed Design

Suppose a before-convert listener mutates a mutable field and conversion happens to see the change because everything runs synchronously.

After moving listeners onto an executor:

~~~text
Persistence thread: publish → callback → convert → save
Listener thread:                 mutates field at another time
~~~

The two threads can interleave. Whether save sees the old or new value becomes something you must not rely on.

If the goal is mandatory normalization before conversion, use an appropriate callback or handle it in the domain/business layer before calling persistence.

Switching from a listener to a callback also does not automatically make a side-effecting function safe; scope and idempotency still need control.

## 7. Callback Order and Listener Order Are Two Separate Scopes

Callbacks can declare order using `Ordered` or `@Order` per the Spring mechanisms supported by infrastructure.

Within a callback group, lower order values take precedence. The entity returned by an earlier callback is passed to the next callback.

Listeners also have ordering mechanisms. However, there is no single shared order list that automatically mixes all event listeners with entity callbacks.

For example:

~~~text
listener with order = 100
callback with order = -100
~~~

does not mean the callback must run before the event publication point. First check the publication position and the dispatch position in the store's pipeline.

When a listener runs on an executor, the order in which work is selected or handed off also does not guarantee completion order.

If callback A must produce data for callback B:

1. Place both in the right stage supported by the store.
2. Define explicit ordering.
3. Ensure B receives the entity returned by A.
4. Do not depend on an asynchronous listener modifying the same data.

Order does not lock concurrent save operations across multiple requests.

## 8. ReactiveEntityCallbacks Is Not a Reactive Event Bus

`ReactiveEntityCallbacks` dispatches reactive callbacks and returns `Mono<T>` to the caller.

A store callback can return a Publisher containing the entity. The pipeline uses that result and proceeds to the next step.

Reactive MongoDB example, using the same `CatalogEntry` model:

~~~java
import java.util.Locale;

import org.springframework.data.mongodb.core.mapping.event.ReactiveBeforeConvertCallback;
import org.springframework.stereotype.Component;

import reactor.core.publisher.Mono;

@Component
public final class ReactiveNormalizeCatalogSkuCallback
        implements ReactiveBeforeConvertCallback<CatalogEntry> {

    @Override
    public Mono<CatalogEntry> onBeforeConvert(
            CatalogEntry entity,
            String collection) {

        return Mono.fromSupplier(() -> {
            String normalized = entity.getSku()
                    .trim()
                    .toUpperCase(Locale.ROOT);

            return entity.withSku(normalized);
        });
    }
}
~~~

This implementation emits a new entity in the pipeline. It does not self-subscribe and does not block for a result.

Points to keep clear:

- Synchronous callbacks do not automatically turn into reactive callbacks.
- The Publisher must emit the resulting entity; `Mono.empty()` does not contractually express "keep entity unchanged".
- When unchanged, you can return `Mono.just(entity)`.
- Merely creating a publisher does not prove the work completed.
- Retries or resubscriptions can re-execute work inside the publisher.

Conversely, calling `ApplicationEventPublisher.publishEvent(...)` inside a pipeline does not automatically turn all listeners into a reactive chain that is awaited and result-coordinated.

A listener receiving an event and calling `subscribe()` itself has spawned separate work. The save pipeline does not automatically wait for that work, and errors do not automatically become save publisher errors.

If an asynchronous step must complete before saving, chain it into the returned publisher at the proper integration point, such as:

~~~java
return validationService.validate(entity)
        .thenReturn(entity);
~~~

This snippet assumes `validate` returns a publisher completing once the condition has been checked. It illustrates composition and does not create a valid callback if placed outside a store-supported interface and pipeline.

### 8.1. Do Not Treat ThreadLocal as a Shared Context for Both Mechanisms

Asynchronous listeners can run on another thread. Reactive pipelines can also switch threads.

Therefore, the current tenant or user in a `ThreadLocal` is not automatically present in every listener or callback.

Reactive context must be populated and read at the proper subscription boundary. ApplicationEvent does not automatically copy that context over to an arbitrary executor.

If a listener needs information to observe, a payload carrying the required immutable values is generally clearer than reading a mutating entity object or accessing implicit thread state.

## 9. Errors in Both Mechanisms Propagate Along Different Paths

| Scenario | What Can Happen |
| --- | --- |
| Synchronous callback throws error | Dispatch fails; persistence path receives the error at the call site |
| Reactive callback emits error | Chain publisher receives error signal when executed |
| Synchronous listener throws error | Depending on multicaster and ErrorHandler, error may propagate back to event publisher |
| Listener on executor throws error | Error is handled on the async execution path, not automatically returned to the save call |
| Error occurs after write step | Data may already have been written; rollback depends on actual transaction |

Do not claim every listener is "best effort" and can never fail a save. With the default synchronous multicaster, unless error-handling configuration changes behavior, listener exceptions can affect the publication path.

Also do not claim every callback error reverts the database to its prior state. A pre-write callback can prevent the write step, whereas a post-write callback can run after persistence impact has occurred.

Without an appropriate transaction, reporting an error does not automatically delete a write that already completed.

### 9.1. Swallowing Errors Can Drop a Mandatory Rule

For example, a SKU-normalizing listener fails, yet the multicaster is configured to merely log and continue. The application can end up saving unnormalized data.

If normalization is mandatory, place logic at a point with a clear failure contract while ensuring all required write paths obey the rule.

Callbacks also do not replace domain invariants. Bulk updates or direct access paths may skip the same callbacks, so critical constraints must be protected at appropriate layers.

### 9.2. Errors After Write Can Trigger Retries

A caller may receive an error and retry even though the first write already had an effect.

Therefore, side effects such as sending notifications, incrementing external counters, or creating resources must not be assumed automatically "exactly once" merely because they live in a callback or listener.

Design idempotency, deduplication, and transactions according to actual requirements.

## 10. After-Save, After-Commit, and Business Notifications

These three concepts must be kept separate:

| Point | Question It Answers |
| --- | --- |
| Store after-save | Has the operation reached the post-save stage of the module's pipeline? |
| Transaction after-commit | Has the actual transaction committed successfully? |
| Business event | What happened at the business level and who needs to know? |

An `AfterSaveEvent` does not itself guarantee the application transaction has committed. After-save callbacks carry no such guarantee either.

For example:

~~~text
Begin transaction
    → save CatalogEntry
    → after-save callback or event
    → save another piece of data
    → error
    → roll back transaction
~~~

If a listener already called an external service, rolling back the database does not automatically undo that external effect.

### 10.1. TransactionalEventListener Is a Different Mechanism

If the application needs to handle an event after commit, it can use a listener bound to transaction completion.

Sample payload:

~~~java
public final class CatalogEntrySaved {

    private final String entryId;

    public CatalogEntrySaved(String entryId) {
        this.entryId = entryId;
    }

    public String getEntryId() {
        return entryId;
    }
}
~~~

Sample listener for an application using imperative transactions:

~~~java
import java.util.logging.Logger;

import org.springframework.stereotype.Component;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

@Component
public final class CommittedCatalogObserver {

    private static final Logger LOGGER =
            Logger.getLogger(
                    CommittedCatalogObserver.class.getName());

    @TransactionalEventListener(
            phase = TransactionPhase.AFTER_COMMIT)
    public void onCatalogEntrySaved(CatalogEntrySaved event) {
        LOGGER.fine("Observed committed catalog operation");
    }
}
~~~

For this example to be meaningful:

1. The application must actually publish `CatalogEntrySaved`; saving an entity does not automatically create this custom event.
2. Publication must occur inside a transaction recognized by the appropriate infrastructure.
3. The store and transaction manager must be configured properly.
4. Without an appropriate transaction, the listener does not run like a regular listener; `fallbackExecution` has its own rules and is disabled by default.

This is a transaction-bound event mechanism, not an inherent property of lifecycle `ApplicationEvent`.

With reactive transactions, check the capabilities and transaction-context propagation of the Spring Framework version and publication mechanism in use. Do not carry over thread-bound transaction assumptions directly to reactive.

### 10.2. After-Commit Does Not Yet Solve Notification Delivery Durability

If the process stops after commit yet before sending a notification, data may be saved while the notification is never sent.

If notification delivery must be resilient, an outbox can be used: record the publication intent alongside data inside the transaction, then process delivery via a separate component.

An outbox still requires retry policies and deduplication. Do not turn "using events" into an exactly-once delivery promise that the system does not actually provide.

## 11. Do Not Equate Lifecycle Events with Domain Events

Lifecycle events describe technical steps, such as an entity being about to convert or having passed a save step.

Domain events describe a business occurrence, such as:

~~~text
ProductActivated
OrderConfirmed
ReservationCancelled
~~~

An entity can be saved multiple times without every save corresponding to a new business event.

Conversely, "saved an Order" does not automatically mean "confirmed the Order".

Spring Data has a mechanism for publishing domain events from aggregates via supported APIs, yet that mechanism still differs from callbacks and mapping events. Do not assume domain events are always published after commit.

If logic to send "order confirmed" is placed in a listener for every after-save, the application could emit notifications even when only updating a note.

Explicitly identify where business state is decided, what payload needs publishing, and transaction requirements.

## 12. Store Scope and Operation Path Are Mandatory Conditions

| Infrastructure | Boundary to Remember |
| --- | --- |
| Spring Data Commons | Has shared callback abstractions; does not impose every lifecycle event on every module |
| Spring Data MongoDB | Has mapping events and callbacks at integrated points; the examples here fall within this scope |
| Spring Data JDBC | Has aggregate lifecycle infrastructure; inspect the module's event publication points and callbacks |
| Spring Data R2DBC | Has reactive callbacks; do not assume identical events or call paths to JDBC |
| Spring Data JPA | JPA provider lifecycles such as `@PrePersist` differ from Commons callback dispatch and Spring application events |
| Other modules | Check supported interfaces, event types, and operations in the actual version |

Also distinguish operation paths within the same module:

- Saving or inserting an entity.
- Updating directly via conditions.
- Bulk operations.
- Deleting by entity, ID, or query.
- Reading full entities.
- Reading DTOs or projections.
- Accessing via template or directly via driver.

An update that does not materialize individual entities does not necessarily have a hook to invoke entity-conversion callbacks.

A handwritten driver operation also does not automatically go through repository lifecycle infrastructure.

Callbacks or events may be designed around aggregate roots. Do not assume each nested object receives an independent dispatch.

Therefore, do not pick a mechanism solely because you saw one log from one save. Verify the exact paths the application actually uses.

## 13. Relationship with Repositories, Derived Queries, and Auditing

### 13.1. Keep the Entity Returned by the Repository

Callbacks can create an entity copy. Persistence can also return an entity carrying ID, version, or further-processed data.

The caller should continue with the save result:

~~~java
CatalogEntry saved = repository.save(input);
~~~

Do not assume `input` always contains all post-save changes.

With reactive, preserve the entity emitted by the repository's publisher. Using `thenReturn(input)` after save can hand the caller the old object and discard the pipeline's result.

Which source an event listener sees and at which stage must also be determined per store. Do not compare logs from a before-convert event against the entity returned after-save and conclude a callback failed to run.

### 13.2. Derived Queries and Query by Example

A callback normalizing SKU before writing does not automatically normalize parameters of `findBySku(...)`.

Similarly, a Query by Example probe does not automatically pass through before-save callbacks.

If data is written under a normalization rule, search paths must apply the same contract where appropriate. You can extract the rule into a pure function and reuse it in callbacks and query-preparation layers.

Lifecycle events also do not automatically transform query parameters into normalized data.

### 13.3. Pagination and Sorting

If a callback populates a field used for sorting on write, older records may still lack that field or remain unnormalized.

`Pageable` and `Sort` do not automatically fix that inconsistency. Nor do they create indexes or guarantee stable ordering when sort keys contain duplicate values.

A listener enriching data after a query returns does not mean the database sorted by that enriched value.

### 13.4. Projections

Queries returning projections or DTOs may follow a different mapping path from queries returning full entities.

Do not assume an entity callback or lifecycle listener runs for every projection shape.

If a transformation is a DTO requirement, identify the DTO mapping location explicitly rather than relying solely on persisted-entity lifecycles.

### 13.5. Auditing

Auditing may use store-specific callbacks or lifecycle infrastructure.

Do not enable auditing while simultaneously updating the same fields manually in an event listener without establishing ordering and ownership.

When values such as creation time or modifier are needed before another processing step, check auditing's stage and order in the actual module. Do not copy assumptions from another module.

An entity having `@CreatedDate` also does not itself prove auditing is enabled.

## 14. Choosing a Mechanism by the Outcome Needed

| Need | Suitable Direction When Supported by Infrastructure |
| --- | --- |
| Normalize fields before conversion | Before-convert callback or domain rule prior to persistence |
| Replace immutable entity for next step | Entity callback returning a new entity |
| Mandatory check before a persistence step | Stage-appropriate callback or business-layer validation |
| Observe lifecycle for diagnostics | Lifecycle event listener, with clear error handling |
| Await a reactive step before saving | Reactive callback or composition in business-layer publisher |
| Run when transaction commits successfully | Transaction-completion mechanism or transaction-bound listener |
| Emit business events | Publication decided where full business context exists |
| Send resilient notifications after commit | Outbox design with retry and deduplication mechanisms |
| Protect invariants across all write paths | Domain, validation, and appropriate store constraints; not just a callback |

There is no need to convert every event listener into a callback. If a listener only observes and is not a precondition for the next step, it can remain a good fit for that goal.

Conversely, do not use asynchronous events as a way to avoid waiting for mandatory work. Detaching work from the pipeline changes the processing contract, not just performance.

### 14.1. When Moving Logic from a Listener to a Callback

A useful sequence:

1. Determine whether the logic is observing or performing mandatory data transformation.
2. Choose a callback stage with sufficient inputs occurring before the step that needs the result.
3. Extract pure rules from the old listener adapter.
4. Implement a callback with a concrete entity type returning the resulting entity.
5. Remove the duplicate rule path from the listener if no longer needed.
6. Verify actual persistence paths, including paths that may bypass callbacks.

Do not keep both the old listener and new callback doing the same work assuming the framework deduplicates them automatically.

If the listener previously produced external side effects outside the database, moving to a callback does not automatically change the transactional properties of those side effects.

## 15. Verifying Differences Rather Than Counting Logs

The following table separates conclusions that require verification:

| Scenario | What to Observe |
| --- | --- |
| Callback returns immutable copy | Pipeline uses the copy; input object remains unchanged |
| Listener calls a copy method | Do not assume source is replaced |
| Synchronous listener mutates mutable object | Clarify whether mutation happens before conversion on this path |
| Listener moved to executor | Persistence does not depend on when listener finishes |
| Multiple callbacks in same stage | Later callback receives earlier callback's result by order |
| Listener and callback have different orders | Do not infer a single shared order outside store pipeline |
| Synchronous listener throws error | Check ErrorHandler and exception on persistence call |
| Asynchronous listener throws error | Check error-recording path; do not assume save caller receives it |
| Reactive callback returns entity | Entity continues inside the same publisher |
| Retries present | Rules and side effects do not create out-of-contract duplicate effects |
| After-save occurs then transaction rolls back | Do not confuse lifecycle completion with commit |
| Custom event published outside transaction | Do not assume after-commit listener will run |
| Direct or bulk update | Verify whether it goes through active callback or event |
| Auditing config changes | Do not apply duplicate field-update logic |

There are three verification levels:

- **Dispatch:** input entity, output entity, callback type, and order.
- **Store integration:** which APIs actually invoke events and callbacks, and what data gets persisted.
- **Transactions and async:** errors, rollbacks, executors, subscriptions, and external side effects.

A test calling `onBeforeConvert(...)` directly does not prove infrastructure bean discovery or event/callback ordering.

A log reading "received after-save" also does not prove the transaction committed.

The code snippets in this lesson are illustrative examples to apply and verify in a project. They are not reports of executed tests or verified store configurations.

## 16. Diagnosing Common Errors

| Symptom | Possibilities to Check | Resolution Approach |
| --- | --- | --- |
| Callback returns new entity yet caller sees old one | Ignored return value from callback or save | Continue with resulting entity |
| Listener runs yet immutable object stays unchanged | Created a copy and discarded it | Use appropriate callback if pipeline entity replacement is needed |
| Data intermittently right/wrong after switching executor | Listener mutation interleaves with persistence | Remove reliance on async listener for mandatory steps |
| Changing order fails to put callback before event | Two mechanisms have different pipeline positions and order scopes | Inspect module's publication and dispatch points |
| Save returns error yet data already exists | Error post-write or no matching rollback | Identify error timing and actual transaction |
| Save succeeds before reactive side task completes | Listener or callback subscribed internally | Chain awaited task into pipeline or design explicit background handling |
| Notification sent despite transaction rollback | Used after-save as after-commit | Choose transaction-bound handling or suitable outbox |
| After-commit listener never runs | No active transaction, event not published, or mismatched context | Check publication and transaction infrastructure |
| Rule runs multiple times | Same logic in event and callback, retries, or multiple subscriptions | Separate responsibilities, deduplicate, and design idempotency |
| Bulk update skips normalization | Operation path does not materialize entities along callback pipeline | Add rule to that write path or use appropriate constraints |

Before fixing, identify the specific question:

~~~text
Who invokes it?
At which stage?
On which thread or subscription does it run?
Who uses the result?
Has the transaction ended yet?
~~~

These questions help locate the wrong boundary rather than adding yet another listener or callback without understanding the execution path.

## 17. Self-Check

**Can `EntityCallback` and lifecycle `ApplicationEvent` coexist?**

Yes, if the module integrates both points. Inspect the store's ordering and avoid applying the same rule twice.

**Is `ApplicationEvent` always asynchronous?**

No. The default multicaster typically invokes listeners synchronously. Executors and listener configuration can change execution behavior.

**Why are callbacks suited for immutable entities?**

Because callbacks have a contract to return a replacement entity for the next step to use. Listeners do not implicitly replace the source with their return value.

**Can a listener mutate a mutable entity?**

Yes, if it holds the shared object. Yet that capability depends on stage and execution mode, and is not equivalent to callbacks' transformation contract.

**Does setting a small order on a callback make it run before all event listeners?**

No. First inspect event publication and callback dispatch positions. Ordering does not merge all mechanisms into a single list.

**Does a lifecycle `ApplicationEvent` become reactive when published inside a `Mono`?**

Not automatically. Publication does not automatically coordinate listener Publishers with the entity-saving pipeline.

**Do `AfterSaveEvent` or after-save callbacks prove a transaction has committed?**

No. The transaction may still be ongoing and may roll back at a later step.

**What should be remembered when choosing between the two mechanisms?**

Identify the outcome that must be guaranteed: transforming an entity for the next step, observing a lifecycle point, or acting after commit. Then choose the matching integration point, execution mode, and store support scope.