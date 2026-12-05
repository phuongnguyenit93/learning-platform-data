# Distinguishing Synchronous and Reactive Callbacks

## 1. The Difference Lies in the Execution Contract

In the **Lifecycle and Callbacks** chapter of **SPRING_DATA_COMMONS**, synchronous and reactive callbacks both help intervene in entity processing, yet they differ in how they supply results and propagate errors.

With a synchronous callback, the infrastructure invokes the method and receives the resulting entity when the method returns. With a reactive callback, the method supplies a publisher; the infrastructure must chain that publisher into the pipeline to receive the entity before continuing dependent steps.

You cannot turn a synchronous callback into a reactive one merely by running it on another thread. Nor can you turn a reactive callback into a synchronous one merely by calling `subscribe()` and immediately returning the input entity.

This lesson focuses on these questions:

- When is callback logic actually executed?
- How does the new entity move forward in the pipeline?
- Why do `block()`, standalone `subscribe()`, and empty publishers easily break the contract?
- How do ordering, errors, retries, context, and transactions differ?
- What must be verified against the actual Spring Data module?

## 2. Commons Provides the SPI; Store Modules Decide Invocation Points

`EntityCallback<T>` resides in package:

```java
import org.springframework.data.mapping.callback.EntityCallback;
```

This is a marker interface. It does not itself declare a common save method for every database. Store modules provide concrete callbacks, such as before-conversion or after-save callbacks, with appropriate signatures.

Commons has dispatching abstractions such as `EntityCallbacks` and `ReactiveEntityCallbacks`. Where repositories/templates invoke them belongs to the module and operation path in use.

Example in **Spring Data MongoDB**:

| Pipeline | Before-Conversion Interface | Callback Result |
| --- | --- | --- |
| Synchronous | `BeforeConvertCallback<T>` | Entity `T` |
| Reactive | `ReactiveBeforeConvertCallback<T>` | `Publisher<T>`, implementable as `Mono<T>` |

These names live in MongoDB's callback package. Do not take those exact interfaces to configure JDBC, R2DBC, or JPA expecting identical behavior.

For modules supporting both APIs, choose the right callback family for the pipeline. Synchronous callbacks are not automatically converted into reactive callbacks, and reactive callbacks are not automatically executed by synchronous templates.

## 3. Comparison Table of Key Differences

| Aspect | Synchronous Callback | Reactive Callback |
| --- | --- | --- |
| Return value | Direct entity | Publisher carrying resulting entity |
| Condition for next step to receive result | Method returns normally | Publisher is chained and emits result per contract |
| Deferred logic | Decided by calling code | Can be placed inside publisher to run on subscribe |
| Errors | Usually via exception on call | Via error signal in chain, or eager error creating publisher if computed early |
| Thread | Follows caller and execution setup | Follows pipeline and scheduler; does not spawn a new thread on its own |
| I/O | May be blocking API in synchronous stack | Must compose appropriate APIs, avoiding blocking reactive threads |
| Operation context | Per synchronous stack mechanism | Must evaluate Reactor Context and propagation mechanism in use |
| Transactions | Per transaction manager and synchronous scope | Per reactive transaction manager and chain context |
| Order within a callback chain | Chains returned entity | Chains publisher to obtain entity for next step |
| Verifying results | Call and assert result/exception | Controlled subscribe, checking value/error/completion |

This table describes the two models. Not every store has the same callback set, transaction support level, or behavior on bulk/update/projection operations.

## 4. Same Domain Rule, Two Integration Approaches

Suppose the application requires SKUs to have leading/trailing whitespace trimmed and be uppercased before mapping for persistence. Minimal model:

```java
public record Product(String id, String sku) {

    public Product withSku(String value) {
        return new Product(id, value);
    }
}
```

Extract normalization into a persistence-independent function:

```java
import java.util.Locale;

public final class SkuRules {

    private SkuRules() {
    }

    public static Product normalize(Product product) {
        String sku = product.sku();

        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException("Product SKU is required");
        }

        String normalized = sku.strip().toUpperCase(Locale.ROOT);

        return normalized.equals(sku)
                ? product
                : product.withSku(normalized);
    }
}
```

The rule to uppercase SKUs is a business choice for the example. `Locale.ROOT` ensures results do not depend on the runtime machine's default locale.

The example uses records and corresponding string APIs, so a compatible Java version is required. `public` classes must be placed in separate Java files when implemented. These are illustrative snippets, not complete persistence configuration.

### 4.1. Synchronous Callback for MongoDB

```java
import org.springframework.data.mongodb.core.mapping.event.BeforeConvertCallback;
import org.springframework.stereotype.Component;

@Component
public final class SyncNormalizeSkuCallback
        implements BeforeConvertCallback<Product> {

    @Override
    public Product onBeforeConvert(Product entity, String collection) {
        return SkuRules.normalize(entity);
    }
}
```

When the callback is invoked:

1. `SkuRules.normalize` runs during that call.
2. If valid, the method returns the resulting entity.
3. The conversion step continues with the returned entity.
4. If the function throws an error, the call does not return a successful result.

For `Product("p-001", " ab-42 ")`, the result is an entity with SKU `AB-42`. Because the record is immutable, the input object still keeps the original SKU.

### 4.2. Reactive Callback for MongoDB

```java
import reactor.core.publisher.Mono;

import org.springframework.data.mongodb.core.mapping.event.ReactiveBeforeConvertCallback;
import org.springframework.stereotype.Component;

@Component
public final class ReactiveNormalizeSkuCallback
        implements ReactiveBeforeConvertCallback<Product> {

    @Override
    public Mono<Product> onBeforeConvert(Product entity, String collection) {
        return Mono.fromSupplier(() -> SkuRules.normalize(entity));
    }
}
```

`Mono<Product>` is one way to implement this callback's publisher contract. Reactive infrastructure must subscribe and chain the result into the rest of the operation.

In the example, normalization sits inside the supplier. It executes when the publisher is subscribed, and exceptions from the computation enter the reactive error signal.

An application having both stacks may have corresponding callbacks for each path. What must be confirmed is that the actual template/repository uses the right API, right callback beans, and right store configuration.

## 5. Separating Method Invocation Time from Publisher Execution Time

A common misconception is "returning a `Mono` automatically makes every line of code in the method run lazily." In fact, Java code outside the publisher still runs when the method is called.

Compare:

```java
return Mono.just(SkuRules.normalize(entity));
```

with:

```java
return Mono.fromSupplier(() -> SkuRules.normalize(entity));
```

In the first case, Java must call `normalize` to evaluate the argument before constructing `Mono.just`. In the second case, computation is placed inside a supplier and deferred to subscription of that publisher.

| Characteristic | `Mono.just(normalize(entity))` | `Mono.fromSupplier(() -> normalize(entity))` |
| --- | --- | --- |
| When value is computed | When the line executes inside the callback method | When the publisher is subscribed |
| Exceptions from computation | May be thrown before the method returns the publisher | Emitted as an error in the publisher when executing supplier |
| Multiple subscriptions to same publisher | Reuses already-computed value | Can re-execute the computation per subscription |

This does not mean `Mono.just` is always wrong. It fits when a value is already available and deferring value creation is unnecessary. Choose based on the computation timing and error contract you want.

### 5.1. Role of `Mono.defer`

`Mono.defer` is useful when creating the publisher itself must happen within the subscription scope:

```java
return Mono.defer(() -> policyClient.validate(entity.sku())
        .thenReturn(entity));
```

Here, calling `policyClient.validate(...)` sits inside the deferred part. The `policyClient` contract must still be an appropriate reactive API; wrapping a blocking call in `defer` does not make it non-blocking.

When a module calls the callback method can depend on the module's pipeline. Distinguishing code invoked to construct a publisher from work inside the publisher avoids relying on unclear timing assumptions.

### 5.2. Reactive Does Not Automatically Spawn a New Thread

A `Mono.fromSupplier` may execute the supplier on the subscribing thread if there is no other scheduler boundary. It is not equivalent to submitting work to an executor.

For small string normalization, this is usually appropriate. For blocking I/O, merely changing the return type to `Mono` does not solve thread blocking.

## 6. Chaining Asynchronous Work into the Callback Result

Suppose you need to validate the SKU through a reactive API before proceeding with the write. Client contract:

```java
import reactor.core.publisher.Mono;

public interface SkuPolicyClient {

    // Complete: SKU is accepted.
    // Error: not accepted or cannot be checked.
    Mono<Void> validate(String sku);
}
```

Illustrative callback:

```java
import java.util.Objects;

import reactor.core.publisher.Mono;

import org.springframework.data.mongodb.core.mapping.event.ReactiveBeforeConvertCallback;

public final class ValidateSkuReactiveCallback
        implements ReactiveBeforeConvertCallback<Product> {

    private final SkuPolicyClient policyClient;

    public ValidateSkuReactiveCallback(SkuPolicyClient policyClient) {
        this.policyClient = Objects.requireNonNull(policyClient);
    }

    @Override
    public Mono<Product> onBeforeConvert(Product entity, String collection) {
        return Mono.fromSupplier(() -> SkuRules.normalize(entity))
                .flatMap(normalized -> policyClient
                        .validate(normalized.sku())
                        .thenReturn(normalized));
    }
}
```

Register this implementation with an appropriate bean mechanism if you choose to use it. The example focuses on composition and does not require registering a redundant duplicate of the earlier normalization callback.

### 6.1. Why Use `flatMap`?

`validate` returns a publisher. The callback must wait for that publisher's signal before emitting the entity onward. `flatMap` chains this work into the sequence rather than creating a nested publisher inside a regular value.

If validation fails, the error flows down the chain. If validation completes successfully, `thenReturn(normalized)` emits the resulting entity to the infrastructure.

### 6.2. An Inner `Mono<Void>` Differs from `Mono<Void>` as the Callback Result

In the client contract, emitting no value and merely completing indicates valid success. Yet the callback must still return an entity for the mapping step to proceed.

Therefore:

```text
validate(sku): Mono<Void>
    -> completes successfully
    -> thenReturn(product)
    -> Mono<Product> for callback
```

Returning `Mono<Void>` directly does not satisfy a callback contract requiring an entity. Likewise, using `then()` at the end and dropping the entity defeats the example's goal.

### 6.3. External Validation Does Not Automatically Create Atomicity with the Database

A validation result can change before data is written. Callbacks do not create a distributed transaction between the policy service and the store.

If the rule is uniqueness or a contentious database constraint, appropriate constraint/concurrency mechanisms are needed. If external checking is a major business decision, the service/use-case layer may be a clearer orchestrator than a lifecycle callback.

## 7. Patterns That Easily Break the Pipeline

### 7.1. Calling `subscribe()` Yourself Inside a Callback

Incorrect example regarding result waiting:

```java
policyClient.validate(entity.sku()).subscribe();
return Mono.just(entity);
```

The validation publisher has been detached into a separate subscription. Save infrastructure only sees `Mono.just(entity)` and can proceed without knowing whether validation succeeded or failed.

Consequences can include:

- Writing data before validation finishes.
- Validation errors failing to fail the save operation along the intended chain.
- Cancellation and transaction context no longer bound to the same chain.
- Work running outside the lifecycle manageable by the caller.

Return the composed publisher as in the `flatMap(...thenReturn(...))` example so the infrastructure orchestrates the subscription.

### 7.2. Calling `block()` to Wait Inside a Reactive Callback

Example to avoid:

```java
policyClient.validate(entity.sku()).block();
return Mono.just(entity);
```

This blocks the thread executing the method. In an event-loop pipeline, it can degrade throughput or fail under the environment's blocking-detection mechanism.

It also makes transaction/context relationships across operations harder to control. If the source is already reactive, compose that source into the result instead of blocking to retrieve it.

### 7.3. Creating a Publisher and Discarding It

The snippet below does not chain validation into save:

```java
policyClient.validate(entity.sku());
return Mono.just(entity);
```

Calling a method to obtain a publisher does not guarantee the inner work ran. With a lazy source, the discarded publisher will never be subscribed by the save chain.

### 7.4. Using `@Async` Instead of a Reactive Callback

Offloading synchronous logic to an executor does not create a publisher contract with the store pipeline. Callbacks must still supply an entity per the interface signature, and infrastructure must receive the right result before the next step.

If a reactive pipeline is needed, use the module-supported reactive interface. If a synchronous stack is needed, organize waiting and entity return per the synchronous contract. An arbitrary future return type is not automatically accepted in place of a callback's publisher.

## 8. Entity, Null, Empty, and Result Cardinality

In an entity-returning callback, a new instance can carry modifications needed by the next step. With reactive, that instance must be emitted via the resulting publisher.

| Result | Interpretation in an Entity-Requiring Callback |
| --- | --- |
| Synchronous returns valid entity | This entity proceeds per contract |
| Synchronous returns null | Not a universal convention to skip saving |
| Reactive emits one entity | Supplies value for the next step |
| Reactive returns null instead of publisher | Violates publisher contract |
| Reactive completes without emitting entity | Check module contract; do not treat as a supported save-cancel mechanism |
| Reactive emits multiple entities | Does not fit the intent of one callback transforming one entity if module expects one result |

With the callbacks in the examples, the goal is **one resulting entity or one error**. Do not use `Mono.empty()` as an implicit "skip this product" signal unless the module defines that contract.

If business logic needs to filter a list of entities before writing, express filtering in the list-orchestrating layer rather than relying on an unintended empty publisher from a callback.

### Return Values Still Matter for Immutable Entities

The transformation:

```text
Product(id=p-001, sku=" ab-42 ")
    -> Product(id=p-001, sku="AB-42")
```

does not mutate the original record. Infrastructure must use the callback result, and the caller should use the entity returned by save when needing post-persistence state.

A test that only inspects the input object can wrongly conclude the callback never ran.

## 9. Callback Ordering vs. Processing Order Across Multiple Entities

### 9.1. Chaining Callbacks for the Same Entity

For synchronous callbacks:

```text
entity -> callback A -> entity A -> callback B -> entity B
```

For reactive callbacks:

```text
entity
    -> publisher of callback A
    -> entity A
    -> publisher of callback B
    -> entity B
```

When a module dispatches an ordered chain of callbacks, callback A having asynchronous work does not mean callback B may skip A's result. B must receive the result via chain composition.

Mechanisms like `Ordered` determine priority among callbacks within the appropriate dispatch scope. Lower order values take precedence over higher values in that ordering.

However, ordering does not move stages: a post-mapping callback is not moved before mapping merely because it has a small order number.

### 9.2. Multiple Entities May Be Processed Interleaved

Pipelines handling multiple entities are a separate concern. If the application layer uses `flatMap` to run multiple saves, operations can overlap and results may not preserve input order.

If sequential processing is needed at that layer, consider a chain such as:

```java
Flux.fromIterable(products)
        .concatMap(reactiveRepository::save);
```

This is a reactive repository orchestration example, not callback ordering configuration. It also does not automatically create a single shared transaction for the entire list.

Do not infer how a module implements `saveAll` solely from an application's `flatMap` or `concatMap` example; inspect the contract of the API in use.

### 9.3. Shared Callback Beans Should Avoid Per-Invocation State

Do not store values such as `currentProduct`, `currentTenant`, or `lastValidationResult` in mutable fields of a singleton callback.

Two entities may pass through the callback simultaneously, even in a synchronous stack serving multiple requests. Use local variables, immutable entities, and dependencies with appropriate scope/thread-safety.

## 10. Errors, Retries, and Cancellation

### 10.1. Errors Must Reach the Proper Caller

In synchronous code, an exception in a pre-write callback usually aborts the operation path before that write step. In reactive code, errors from the publisher must be chained so the caller receives the error signal.

Avoid swallowing errors with an unconditional fallback:

```java
return validationFlow.onErrorReturn(entity);
```

If validation fails yet the callback still emits the original entity, the pipeline may proceed to persist non-compliant data. Only recover when business rules explicitly define a valid fallback state.

### 10.2. An Error After Save Does Not Prove Data Was Not Written

A callback can run at a stage after the write step. If it raises an error, the method or publisher may report failure even though the write step already occurred.

The final outcome still depends on transactions, rollback scope, and store acknowledgment mechanisms. Do not treat every error from save as proof that the database did not change.

### 10.3. Retries Can Re-Run Logic

A new subscription or a retry covering the callback scope can re-run normalization, validation, or writing. The scope of the retry operator determines which parts are re-executed.

For example:

```java
reactiveRepository.save(product).retry(1);
```

is not a guarantee to "only retry the callback without touching the write". Depending on the source and error path, operations inside the publisher can be repeated.

SKU normalization is idempotent:

```text
normalize(normalize(product)) = normalize(product)
```

Side effects like incrementing counters, calling side-effecting services, or emitting notifications require separate deduplication controls. Callbacks do not provide an exactly-once execution guarantee.

### 10.4. Cancellation Does Not Automatically Roll Back Everything Already Started

When a subscription is canceled, downstream reactive work may stop continuing. However, a write operation already dispatched to the store can have different outcomes depending on the driver and cancellation timing.

Do not use cancellation as a general API to assert data was not written or was rolled back. If final state must be known, follow the transaction/store contract and design operations with appropriate recovery handling.

## 11. Execution Context and Transactions

### 11.1. `ThreadLocal` Is Not the Reactive Context Propagation Contract

A callback may need tenant, auditor, or user information. In a synchronous stack, data sources may be thread-bound per framework design.

In reactive, pipelines can switch threads. Do not assume a `ThreadLocal` set where the request entered will still hold the right data when the callback executes.

Use Reactor Context or propagation mechanisms configured and verified by the application. Example when tenant is explicitly provided in Reactor Context:

```java
Mono.deferContextual(contextView -> {
    String tenantId = contextView.get("tenantId");
    return prepareForTenant(entity, tenantId);
});
```

This snippet illustrates reading context; `prepareForTenant` is an application operation returning `Mono<Product>`, and the call source must supply the corresponding key. Spring Data does not automatically populate a `tenantId` key just because a callback needs it.

### 11.2. Synchronous and Reactive Transactions Bind Scopes Differently

| Context | What to Determine |
| --- | --- |
| Synchronous stack | Transaction manager, call scope, and participating resources |
| Reactive stack | Reactive transaction manager, subscription, and chain context |
| Callback calls another client | Does the client actually participate in the same transaction? |
| Callback mixes sync and reactive APIs | Are blocking or separate transaction boundaries introduced? |

A reactive callback calling `subscribe()` on another branch can exclude that branch from the transaction scope used by the save operation. Composing work is a precondition for preserving orchestration relationships; sharing the same transaction also depends on resources and the transaction manager.

### 11.3. After Save Is Not Yet After Commit

Both synchronous and reactive after-save callbacks describe a position in the module's pipeline. An outer transaction may still not have committed.

If a notification is emitted immediately in a callback and then the transaction rolls back, recipients may observe a change that never becomes committed data. For side effects that must bind to commit, use appropriate transaction mechanisms or a design like an outbox per system requirements.

Changing the return type from an entity to `Mono<Entity>` does not automatically solve that consistency issue.

## 12. Scope of Applicability by Module and Operation Path

A normalization callback before conversion does not automatically cover every way of updating the same field.

| Operation Path | What to Check |
| --- | --- |
| Save single entity via template | Is the right sync/reactive callback family invoked? |
| Repository save | Does the repository go through the expected pipeline? |
| Conditional update | Does it instantiate entities and run this callback? |
| Bulk operation | Does it bypass the regular entity pipeline? |
| Direct driver access | Does it go through Spring Data callback infrastructure? |
| Projection or partial read | Does it materialize the right entity type and callback stage? |
| Auditing | Do auditing callbacks/mechanisms match the stack and auditor source? |

In MongoDB, a query-based update that does not load the entity typically does not go through the illustrated entity save chain. Other modules may have their own specifics.

Therefore, before moving a rule from a service into a callback, map out actual write paths. Domain rules, update APIs, and store constraints must work together to avoid leaving a path that bypasses normalization.

Spring Data JPA has the JPA provider's lifecycle mechanism; do not apply MongoDB callback interfaces directly to JPA. R2DBC uses a reactive model, yet does not therefore reuse MongoDB callback signatures verbatim. Always cross-check the store's own contract.

## 13. Verifying Differences Rather Than Only Checking Return Types

The test examples below are for learning how to verify behavior. They have not been executed against a specific project or database in this lesson.

### 13.1. Synchronous Callbacks

Verify these behaviors:

- Input `" ab-42 "` produces `"AB-42"`.
- Invalid SKU causes the call to raise an error.
- Immutable input object is not modified.
- ID is preserved when creating the new entity.

Then run integration checks to confirm persisted data was actually normalized. The result of calling a callback method directly does not prove the template uses the bean.

### 13.2. Verifying Subscriptions with `StepVerifier`

For `ValidateSkuReactiveCallback`, you can verify validation is chained into the publisher:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.concurrent.atomic.AtomicInteger;

import org.junit.jupiter.api.Test;

import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

class ValidateSkuReactiveCallbackTest {

    @Test
    void composesValidationBeforeEmittingEntity() {
        AtomicInteger validations = new AtomicInteger();

        SkuPolicyClient policy = sku -> Mono.defer(() -> {
            validations.incrementAndGet();
            return Mono.<Void>empty();
        });

        ValidateSkuReactiveCallback callback =
                new ValidateSkuReactiveCallback(policy);

        Product input = new Product("p-001", " ab-42 ");
        Mono<Product> result = callback.onBeforeConvert(input, "products");

        assertEquals(0, validations.get());

        StepVerifier.create(result)
                .assertNext(product -> {
                    assertEquals("AB-42", product.sku());
                    assertEquals("p-001", product.id());
                })
                .verifyComplete();

        assertEquals(1, validations.get());
        assertEquals(" ab-42 ", input.sku());
    }
}
```

The example requires JUnit and `reactor-test` in the implementation environment. It confirms validation does not run before subscription, completes before the resulting entity, and does not lose the entity when the client returns `Mono<Void>`.

This is still a direct callback check. It provides no evidence yet on bean registration, ordering with auditing, transactions, or data in the store.

### 13.3. Additional Branches to Confirm

| Scenario | Expectation to Verify |
| --- | --- |
| Policy emits error | Callback publisher emits error, does not emit success entity |
| Blank SKU | Does not continue with an invalid entity |
| Two subscriptions when design allows | Does not rely on mutable state from the prior run |
| Two products executing interleaved | No data cross-contamination across calls |
| Callback A creates new entity | Callback B receives that exact entity |
| Integrated save | Returned entity and storage representation agree |
| Missing required tenant/auditor | Behaves per contract, never silently uses another context |
| Error after write | Final data state matches actual transaction behavior |

When testing a reactive repository, subscribe and await termination signals using appropriate tooling. Merely creating a `Mono` and ending the test does not prove the operation ran.

## 14. Common Errors and How to Isolate Them

| Symptom | Cause to Check | Resolution Approach |
| --- | --- | --- |
| Reactive repository does not invoke sync callback | Wrong callback family used | Pick the reactive interface of the right module |
| `Mono` exists but validation never runs | Publisher created and discarded without composing | Chain work into the returned publisher |
| Save runs before validation | Detached subscription present | Remove internal `subscribe()`, use composition |
| Request blocks despite code returning `Mono` | Blocking work still runs in callback | Use appropriate client or design explicit execution boundary |
| Callback returns publisher but error throws too early | Computation executed before `Mono.just` | Use deferred creation when needed |
| Next step receives no entity | Returned empty or ended with `then()` | Preserve entity per callback contract |
| Returned entity is right but database is wrong | Modified at wrong mapping stage | Check before-convert/before-save and written data |
| Tenant/auditor vanishes on thread switch | Relied on `ThreadLocal` outside propagation contract | Check reactive context source |
| Logic runs repeatedly on retry | Side effects lack proper idempotency | Identify retry scope and design side effects |
| Error reported yet data still exists | Error occurred post-write or rollback did not cover it | Check transaction and error timing |

When isolating, separate four questions: was the callback selected, was the publisher subscribed, which entity was emitted, and what state did the final store operation reach?

## 15. Self-Check

**Does returning `Mono` automatically make a callback run on another thread?**

No. Execution thread depends on the pipeline and scheduler. A supplier can still execute on the subscribing thread.

**Why does `Mono.just(normalize(entity))` differ from `Mono.fromSupplier(() -> normalize(entity))`?**

The first evaluates the value before creating the publisher. The second defers computation until subscription and feeds computation errors into the chain.

**Can a client returning `Mono<Void>` be used in an entity-returning callback?**

Yes, by composing that client and using `thenReturn(entity)` after it completes successfully. Do not drop the entity from the callback output.

**Why not call `subscribe()` yourself inside a callback?**

Because it spawns a separate execution branch that save infrastructure does not await and does not manage for errors/cancellation along the intended chain.

**Does `Ordered` guarantee an entire list of entities is saved sequentially?**

No. Callback ordering within a dispatch scope differs from concurrency across multiple save operations.

**Is `Mono.empty()` a universal way to cancel a save?**

No. You must follow the module's contract; for callbacks requiring an entity, explicitly design a valid entity or an error instead of an implicit convention.

**Does a reactive after-save callback mean data has committed?**

Not necessarily. Callback position and transaction commit boundaries are two separate issues to verify independently.

## 16. Application Principles

Choose callbacks matching the exact module, the exact synchronous or reactive pipeline, and the exact lifecycle stage. The core contract is that the resulting entity moves forward: returned directly in synchronous code, or emitted via a composed publisher in reactive code.

In reactive code, distinguish eagerly evaluated code from deferred work, keep work inside a single chain orchestrated by infrastructure, propagate errors explicitly, and use proper context sources. In both models, verify actually persisted data, callback scope, ordering, and transactions rather than checking only interface names or return types.

A sound configuration aligns **invocation point, entity result, execution model, and data boundaries**. Only when those four parts are clear does a callback fulfill its proper role in the application's entity lifecycle.