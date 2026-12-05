# Avoiding block or Manual subscribe That Loses Orchestration Scope

In a reactive application, a service method usually returns a `Mono` or `Flux` so the caller can continue orchestrating the entire workload. If the service calls `block()` itself or spawns an independent `subscribe()` branch, the execution path can become detached from the publisher the caller is awaiting.

The consequence is not merely a performance issue. The response may report success before writing finishes, errors may not propagate back to the use case, cancellation may fail to reach secondary work, and the transaction context may no longer enclose operations that must be atomic together.

This lesson belongs to the **Reactive Repositories** chapter of the **SPRING_DATA_COMMONS** module. The focus is on using reactive CRUD abstractions properly, composing operations when extending repositories or building services, and applying transaction boundaries according to each store's capabilities.

## 1. What Does Orchestration Scope Include?

Suppose a use case needs to rename a product and record a change history entry. The requirement is that the caller only observes success once both operations have completed within the designed boundary.

A properly composed pipeline lets the caller manage:

| Aspect | Desired Contract |
| --- | --- |
| Completion | Returned result awaits mandatory steps |
| Error | Errors from mandatory steps enter the same signal chain |
| Cancellation | Cancellation propagates through composed dependencies, per source capability |
| Context | Per-subscriber metadata continues flowing through the execution path |
| Transaction | Operations needing transaction participation stay inside the managed chain |
| Retry | Which segment of work is re-executed can be clearly identified |
| Resource lifecycle | The subscription owner knows when work has finished |

This is the **orchestration scope of the use case**. It is not a single thread, nor does it automatically equate to a single database transaction.

A pipeline can switch threads while still preserving dependency relationships. Conversely, two subscriptions running on the same thread can still be two separate execution paths.

### 1.1. Composed Chain Model

```text
Caller/framework subscribes to service result
                    |
                    v
               Read product
                    |
                    v
              Save new name
                    |
                    v
              Write history
                    |
                    v
            Emit final result
```

Errors or completion of mandatory steps are brought back to the same result publisher.

### 1.2. Unintended Branching Model

```text
Caller subscribes to publisher A
          |
          +--> Creates subscription B to save data
          |          |
          |          +--> Has separate lifecycle/errors
          |
          +--> A reports result to caller
```

If A does not compose B's completion, the caller has no basis to know B has finished. With asynchronous sources, A can return a result before B. With synchronous sources, B might run right away, yet the orchestration relationship is still not restored merely by that accidental ordering.

## 2. Repository Context and Example Model

A repository using Spring Data Commons abstractions:

```java
import org.springframework.data.repository.reactive.ReactiveCrudRepository;

public interface ProductRepository
        extends ReactiveCrudRepository<Product, String> {
}
```

A simple model for the update examples:

```java
import org.springframework.data.annotation.Id;

public record Product(@Id String id, String name) {

    public Product withName(String newName) {
        return new Product(id, newName);
    }
}
```

The examples assume the product already exists and is mapped properly for the store. A real project needs appropriate collection/table, driver, repository, and transaction manager configuration; this record does not show full mapping for every data store.

We also use an application port to record history:

```java
import reactor.core.publisher.Mono;

public interface RenameHistoryWriter {

    Mono<Void> recordRename(
            String productId,
            String previousName,
            String newName
    );
}
```

`RenameHistoryWriter` is an application interface, not a built-in Spring Data API. Its implementation may use another reactive repository. The returned publisher must represent the actual write rather than subscribing itself and returning `Mono.empty()`.

To achieve non-blocking data access, a genuinely reactive store module and driver are required. Wrapping a blocking JPA repository in `Mono` does not turn it into a reactive repository.

## 3. Why Does `block()` Inside a Reactive Path Cause Problems?

### 3.1. It Turns Waiting into Blocking a Thread

An example to avoid in a reactive service:

```java
public Mono<Product> rename(String id, String name) {
    Product current = products.findById(id).block();
    return products.save(current.withName(name));
}
```

Multiple issues occur at once:

- `block()` creates a subscription to obtain the read result and blocks the calling thread.
- An empty-completing query can result in `current == null`.
- The read step is detached from the returned write pipeline.
- The caller no longer controls both steps as a single chain.

In WebFlux applications, I/O-handling threads must serve many requests. Blocking reduces concurrent capacity. Threads marked by Reactor as non-blocking may also cause `block()` to throw an exception rather than waiting as expected.

Do not assume every thread or configuration has the same detection mechanism. Sound design should not depend on whether the environment catches this behavior.

### 3.2. `block()` Does Not Propagate Dependencies Through Return Types

A method returning `Mono<Product>` leads callers to expect the work resides inside that publisher. If the read already executed via `block()`, the signature no longer reflects the entire execution path.

The caller can create the publisher yet part of the work already happened before subscribing to the result. Discarding or cancelling the returned publisher does not undo work already performed beforehand.

If `block()` is called inside a reactive callback, it still opens a new subscription to wait for the result. The current chain's Reactor Context does not automatically become the context of that new subscription merely because they run on the same thread.

### 3.3. `block()` Can Cause Operations to Repeat

```java
Mono<Product> lookup = products.findById(id);

Product inspected = lookup.block();
return lookup;
```

With typical cold publishers, `block()` already created one subscription. When the framework subsequently subscribes to the returned `lookup`, the query may execute a second time.

If you only need to observe the value, place observation inside the chain:

```java
return products.findById(id)
        .doOnNext(product ->
                log.debug("Loaded product {}", product.id()));
```

`log` here is the class logger. The callback only observes; it must not be used to trigger another repository operation and discard that operation's publisher.

### 3.4. Offloading to a Scheduler Does Not Fix Orchestration Scope

Adding `subscribeOn` to a publisher created after blocking code already ran does not make the preceding work lazy.

Even when a blocking operation is offloaded to an appropriate thread, its subscription, errors, and transaction still need consideration. Schedulers determine where execution occurs; operator composition determines dependency relationships.

## 4. Why Does Manual `subscribe()` Inside a Service Easily Split the Use Case?

### 4.1. Side Subscriptions Are Not Awaited by the Outer Publisher

An incorrect example:

```java
public Mono<Product> rename(String id, String name) {
    return products.findById(id)
            .map(current -> {
                Product changed = current.withName(name);
                products.save(changed).subscribe();
                return changed;
            });
}
```

The outer publisher emits `changed` without composing the completion of `save`. It can report success while the write operation has not yet finished or will fail.

The fact that `subscribe()` might run immediately on a synchronous source does not provide a reliable waiting contract for asynchronous drivers. Dependencies must be expressed via the pipeline.

### 4.2. Adding an Error Callback Only Observes the Detached Branch

```java
products.save(changed).subscribe(
        saved -> log.debug("Saved {}", saved.id()),
        error -> log.error("Save failed", error)
);
```

The error callback gives that branch somewhere to observe errors. However, it does not propagate the error back to the request publisher that already emitted success.

If saving is a mandatory step, a logger does not replace the dependency relationship. If saving is background work, you need a component that genuinely owns its lifecycle, retry policy, and durability.

### 4.3. Self-Subscribing and Returning the Same Publisher Can Execute Twice

```java
public Mono<Product> save(Product product) {
    Mono<Product> operation = products.save(product);
    operation.subscribe();
    return operation;
}
```

The caller or WebFlux may subscribe again to the returned publisher. With cold sources, two writes can occur, depending on the source contract and how the store handles the entity.

Do not assume repeated `save` calls are idempotent. IDs, optimistic versions, insert/update semantics, and store callbacks can all affect the outcome.

### 4.4. Discarding a Publisher Also Loses Dependencies

```java
public Mono<Void> remove(String id) {
    products.deleteById(id);
    return Mono.empty();
}
```

There is no subscription to the delete publisher via this method's result. The proper form:

```java
public Mono<Void> remove(String id) {
    return products.deleteById(id);
}
```

The service builds and returns the work chain; the caller at the system boundary consumes that chain.

## 5. Replacing Detached Calls with Operator Composition

### 5.1. Using `flatMap` for a Step Returning a Publisher

```java
return products.findById(id)
        .switchIfEmpty(Mono.error(new NoSuchElementException(
                "Product not found: " + id
        )))
        .flatMap(current -> products.save(current.withName(name)));
```

`NoSuchElementException` belongs to `java.util`; the application may choose a more suitable domain exception.

`flatMap` composes the save publisher into the execution path. The caller awaits the save result and receives its errors through the same publisher.

If using `map`:

```java
Mono<Mono<Product>> nested = products.findById(id)
        .map(current -> products.save(current.withName(name)));
```

the result is a publisher nested inside a publisher. `map` does not subscribe to the inner publisher to complete the save operation.

### 5.2. Awaiting History Before Returning the Saved Result

```java
return products.findById(id)
        .switchIfEmpty(Mono.error(new NoSuchElementException(
                "Product not found: " + id
        )))
        .flatMap(current ->
                products.save(current.withName(name))
                        .flatMap(saved -> history.recordRename(
                                        saved.id(),
                                        current.name(),
                                        saved.name()
                                )
                                .thenReturn(saved))
        );
```

`history` is the `RenameHistoryWriter` introduced above. Because it returns `Mono<Void>`, `thenReturn(saved)` is used to wait for successful completion and retain the saved product as the result.

Properties of this chain:

1. If the product is not found, it stops with the declared error.
2. If saving fails, it does not proceed along the success branch to record history.
3. If recording history fails, the final result also signals an error.
4. Success is emitted only after all composed steps complete per source contracts.
5. The returned value is the entity emitted by `save`, rather than assuming reuse of the original object.

The last point matters for stores that may return a new instance or update metadata such as ID/version.

**A sequential chain does not by itself create atomicity.** If saving the product succeeds and recording history fails outside a shared transaction, product data may already have changed. Add a transaction boundary when business rules require atomicity.

### 5.3. Choosing Operators by Dependency Type

| Need | Typically Suitable Operator |
| --- | --- |
| Transform a value with a synchronous function | `map` |
| Call an operation returning `Mono`/`Flux` from a value | `flatMap` and its variants |
| Discard first step's result, await completion, then run next step | `then` |
| Await an operation's completion and return an already-available value | `thenReturn` |
| Await an auxiliary publisher while keeping the source element | `delayUntil` where appropriate |
| Process `Flux` elements sequentially | `concatMap` |
| Await multiple independent operations with no values needed | `Mono.when` |
| Combine values from sources that emit elements | `zip` when cardinality fits |

Do not use `zip` as a general way to await multiple `Mono<Void>` operations. Sources completing empty provide no values to build a tuple; this can cause the combinator to terminate early or cancel other sources.

For two independent operations requiring only completion:

```java
return Mono.when(
        products.deleteById(firstId),
        products.deleteById(secondId)
);
```

If ordering is required:

```java
return products.deleteById(firstId)
        .then(products.deleteById(secondId));
```

These examples do not claim every connection or transaction supports concurrent statements. When sharing transactional resources, evaluate the store and driver before choosing parallel execution.

### 5.4. Observation Operators Do Not Await Callback-Created Reactive Tasks

`doOnNext`, `doOnError`, and `doFinally` are useful for logging, metrics, or small synchronous observations. They do not automatically compose a publisher returned by a repository operation inside the callback.

An example to avoid:

```java
.doFinally(signal -> history.recordRename(id, oldName, newName).subscribe())
```

Beyond detaching the subscription, the final callback can also run when the chain errors or is cancelled. It is not equivalent to a successful history-recording step inside the use case.

If recording is mandatory, place it in the composed business branch with explicit execution conditions. For custom resources requiring asynchronous release, use an appropriate resource management mechanism; do not spawn unowned cleanup subscriptions.

## 6. Keeping Operations Inside a Reactive Transaction

### 6.1. A Complete Service for Orchestration Flow

The following example uses `TransactionalOperator` to wrap both the update and history recording:

```java
import java.util.NoSuchElementException;

import org.springframework.stereotype.Service;
import org.springframework.transaction.reactive.TransactionalOperator;

import reactor.core.publisher.Mono;

@Service
public class RenameProductService {

    private final ProductRepository products;
    private final RenameHistoryWriter history;
    private final TransactionalOperator transactions;

    public RenameProductService(
            ProductRepository products,
            RenameHistoryWriter history,
            TransactionalOperator transactions
    ) {
        this.products = products;
        this.history = history;
        this.transactions = transactions;
    }

    public Mono<Product> rename(String id, String requestedName) {
        Mono<Product> work = Mono.defer(() -> {
            if (requestedName == null || requestedName.isBlank()) {
                return Mono.error(new IllegalArgumentException(
                        "Product name is required"
                ));
            }

            String normalizedName = requestedName.strip();

            return products.findById(id)
                    .switchIfEmpty(Mono.error(new NoSuchElementException(
                            "Product not found: " + id
                    )))
                    .flatMap(current ->
                            products.save(current.withName(normalizedName))
                                    .flatMap(saved -> history.recordRename(
                                                    saved.id(),
                                                    current.name(),
                                                    saved.name()
                                            )
                                            .thenReturn(saved))
                    );
        });

        return transactions.transactional(work);
    }
}
```

`Mono.defer` moves validation and source creation in the example to subscription-time execution. It does not switch threads itself and does not make a blocking `history` implementation non-blocking.

Conditions required to expect two atomic writes:

- A matching `ReactiveTransactionManager` exists and the operator is configured from that manager.
- The product repository and history implementation use resources capable of participating in the same transaction.
- The history implementation returns the publisher of the real operation and preserves context in the chain.
- No manual subscribe call detaches the write outside the boundary.
- The actual store and configuration support the requested transaction scope.

If history is sent over HTTP to another system, the product database transaction cannot automatically roll back that system. When coordinating multiple resources, choose an appropriate integration design.

### 6.2. Declarative Transactions Can Be Used, but the Chain Must Still Be Preserved

Another option is declaring `@Transactional` on the publisher-returning service method, with a compatible reactive transaction manager and proxy infrastructure.

Whether choosing declarative annotations or `TransactionalOperator`, the principle stays the same: work participating in the transaction must be part of the managed pipeline.

Do not add the annotation and still call `subscribe()` manually in the use-case body assuming the transaction covers every branch. When multiple managers exist, explicitly select the manager for the relevant resource.

### 6.3. Proper Composition Is Necessary, Not a Replacement for Concurrency Control

A sequential pipeline does not prevent two requests from reading the same old name and both updating. If the domain needs conflict detection, optimistic locking, versioning, or conditional updates supported by the store may be required.

Similarly, an `onNext` from `save` inside a transaction does not prove the outer transaction has committed. Do not trigger irreversible external side effects solely from that callback.

## 7. Keeping Errors Within the Same Result Contract

### 7.1. Observing Errors Differs from Recovering from Errors

```java
return service.rename(id, name)
        .doOnError(error -> log.warn("Rename failed for {}", id, error));
```

`doOnError` observes without turning the error into success. The caller still receives the error signal.

Conversely:

```java
history.recordRename(id, oldName, newName)
        .onErrorResume(error -> Mono.empty())
```

replaces the error with successful completion. If used in a mandatory history step, the outer publisher may report success even though history was not recorded.

With transactions, swallowing errors before the managed boundary can prevent the infrastructure from seeing the failure and allow other work to commit, if the resource was not already marked for rollback. Do not use `onErrorResume` as a blanket way to suppress all errors.

### 7.2. Recovery Must Be a Business Decision

If missing data means returning empty or creating anew, express that branch explicitly. If history is only an optional observation, explicitly state the failure policy.

Do not return a seemingly valid object just so the response avoids an error when a mandatory save failed. Doing so breaks the link between the API outcome and durable state.

Service exceptions must also be mapped to HTTP responses via the application's web mechanism. A `NoSuchElementException` does not automatically become HTTP 404 merely by sitting inside a `Mono`.

### 7.3. Retry Must Enclose the Right Portion of Work

`retry` creates a new subscription to its upstream portion. If that portion contains write operations, they may run again.

Before retrying, know:

- Whether the error is transient or a business error that should not be retried.
- Whether the previous attempt may have partially or fully written.
- Which transaction boundary is started or joined per attempt.
- Whether the entity and version need to be reloaded.
- Whether a command ID or suitable idempotency mechanism exists.

Keeping all operations in one pipeline makes retry scope visible. It does not automatically make all writes safe to repeat.

## 8. Context and Cancellation Follow Dependency Relationships

### 8.1. Context Belongs to the Subscriber, Not Just the Thread

Reactor Context can carry transaction context, correlation IDs, or application-supplied metadata. When publishers are composed with operators honoring the contract, context flows along the subscription path.

A new `subscribe()` call inside a callback does not automatically copy the outer chain's Reactor Context. Thus, an operation can lose metadata or fail to join a transaction as expected even when logs show the same thread name.

`ThreadLocal` and Reactor Context are two distinct mechanisms. If the application uses additional context propagation tooling, know precisely what it propagates; do not assume all metadata is automatically restored.

When reading per-subscriber metadata is required, use `deferContextual` and an application-designed context mechanism. Tenant or principal must still come from an authenticated source; context does not replace authorization checks.

### 8.2. Cancelling the Outer Chain Does Not Manage Detached Branches

If an HTTP client disconnects, the framework can cancel the response subscription. Composed upstreams get the opportunity to receive cancellation per their contracts.

A self-subscribed branch has its own `Disposable` and lifecycle. The outer chain does not hold that handle to cancel it. Secondary work can continue running after the request has already ended.

Conversely, even when composed properly, cancellation does not prove a write command never reached the server or never committed. Transaction and driver infrastructure handle it according to actual capabilities; do not treat subscription cancellation as a universal undo mechanism.

### 8.3. Timeout Does Not Prove the Operation Never Happened

A timeout operator can signal an error and cancel upstream. At that moment, the external operation may already have executed or the response may be in flight.

If a caller re-issues a command due to timeout, duplicate effects may occur. Keeping a single pipeline transmits signals clearly, while duplicate protection still requires an idempotency contract and appropriate data strategy.

## 9. Optional Work Should Not Become Unowned Fire-and-Forget

Sometimes the requirement is that a response need not wait for secondary work, such as sending a notification. That does not mean the default solution is calling `subscribe()` in the service and dropping the handle.

Distinguish three policies:

| Policy | How to Express It |
| --- | --- |
| Step must finish before returning result | Compose into pipeline and propagate errors per contract |
| Step may fail while use case still succeeds | Declare explicit recovery with appropriate error observability |
| Step must happen later without blocking response | Hand off to a background job manager with required durability |

If the notification must eventually be sent, you can persist a job or outbox record in a supported transaction alongside the main data. A worker reads durable jobs and retries per policy.

```text
Use case:
    Update product
    Record notification intent
    Commit in the same valid transaction
                    |
                    v
Worker with its own lifecycle:
    Read pending job
    Send notification
    Record progress, retries, and duplicate tracking
```

This is a newly designed, explicit orchestration boundary. It differs from an abandoned subscription inside a request.

If it is only a droppable metric, a lightweight observation mechanism may suffice. Never make a critical business process depend on observation side effects with no failure contract.

## 10. Where Are Subscription and Blocking Valid?

### 10.1. WebFlux Is Typically the Owner at the HTTP Boundary

A controller can directly return the service result:

```java
@PatchMapping("/products/{id}/name")
public Mono<Product> rename(
        @PathVariable String id,
        @RequestBody RenameRequest request
) {
    return service.rename(id, request.name());
}

public record RenameRequest(String name) {
}
```

Annotations belong to Spring Web; the example assumes the controller is configured in WebFlux. The framework consumes the returned publisher to handle responses, errors, and cancellation.

Do not add `subscribe()` to a controller just to kick off work. Nor call `block()` to convert the result into an object and re-wrap it with `Mono.just`.

### 10.2. A Standalone Application Can Own Subscriptions Explicitly

An entry point running batches, consumers, or a purposefully designed background component may need to call `subscribe()`. In that case, this component must own:

- The handle or job lifecycle management mechanism.
- Error handling rather than letting errors vanish from observation.
- Application shutdown policy: awaiting completion or intentional cancellation.
- Concurrency and resource limits.
- Retries, idempotency, and durability per requirements.

Disposing a subscription means requesting cancellation, not proof that all write operations were undone. If a worker needs recovery after a process stops, durable state beyond an in-memory handle is required.

The practical rule is that **every task must have an explicit subscription owner**, not an absolute ban on calling the `subscribe()` API.

### 10.3. Bridges to Imperative Code Belong at a Designed Boundary

An imperative command-line program can intentionally wait for a result at its entry point:

```java
Product result = service.rename(id, name)
        .block(Duration.ofSeconds(10));
```

`Duration` belongs to `java.time`. This example is only appropriate when the entry point is permitted to block and is not running on an event loop or a thread where blocking is disallowed.

Do not put this bridge in the middle of a service already committed to returning a reactive pipeline. A `block` timeout also does not prove the write operation did not occur, so re-invocation policies still need design.

### 10.4. Adapting Legacy Blocking APIs Differs from Blocking a Reactive Repository

If you must call a blocking client that cannot be replaced immediately, you can build a lazy adapter:

```java
Mono<LegacyResult> result = Mono.fromCallable(() ->
        legacyClient.lookup(id))
        .subscribeOn(Schedulers.boundedElastic());
```

`LegacyResult` and `legacyClient` are legacy system types/components. The adapter defers the callable to execution time and schedules it on a scheduler suitable for blocking work in the example.

This does not turn the client non-blocking and does not create a shared transaction with a reactive repository. Resource limits and overload handling must still follow application design.

Avoid this form:

```java
Mono.just(legacyClient.lookup(id))
        .subscribeOn(Schedulers.boundedElastic());
```

In this form, Java already called `lookup` to evaluate the argument before `Mono.just` was created; the trailing scheduler cannot relocate work that already ran.

## 11. Processing Multiple Elements While Preserving Orchestration Scope

Suppose a `Flux<RenameRequestItem>` describes rename requests. Instead of subscribing separately inside a loop:

```java
requests.subscribe(request ->
        service.rename(request.id(), request.name()).subscribe());
```

return a pipeline enclosing the batch:

```java
return requests
        .concatMap(request ->
                service.rename(request.id(), request.name()))
        .then();
```

`RenameRequestItem` is an application request type with `id()` and `name()` accessors. `concatMap` preserves execution order per source element and waits for the previous step to finish before subscribing to the next.

If requests are independent and allowed to run concurrently, you may consider:

```java
return requests
        .flatMap(request ->
                service.rename(request.id(), request.name()), 4)
        .then();
```

The value `4` is an example concurrency cap on inner publishers active at this operator. It is not a universal optimal setting for all connection pools or stores, nor does it create a system-wide rate limit.

Decide upfront:

- Does one failing element halt the batch?
- Are previously committed elements retained?
- Are per-item results needed for selective retries?
- Can two requests for the same product run concurrently?
- Does the transaction enclose each use case or the entire batch?

Keeping a single pipeline does not mean the whole batch automatically becomes one transaction. Never open one shared transaction and assume every driver supports concurrent commands on the same resource.

## 12. Verifying Orchestration Behavior

The scenarios below are meant for practice projects. They require real repository, fixture data, and transaction manager configuration; this document does not claim the examples were executed.

### 12.1. Verifying Mandatory Step Errors Propagate to the Caller

Suppose the fixture contains product `p-01` named `Keyboard`, and the transaction manager manages the product repository properly. You can replace the history writer with a failing implementation to test the failure path:

```java
RenameHistoryWriter failingHistory = (id, before, after) ->
        Mono.error(new IllegalStateException("History unavailable"));

RenameProductService testedService = new RenameProductService(
        products, failingHistory, transactions
);

StepVerifier.create(testedService.rename("p-01", "Mechanical keyboard"))
        .expectErrorMessage("History unavailable")
        .verify(Duration.ofSeconds(5));
```

The example uses `reactor.test.StepVerifier` and `java.time.Duration`. The service is instantiated directly in this test because the transaction boundary lives in the injected operator rather than relying on an annotation proxy on the newly created instance.

After the error and rollback are handled, read back in an independent access pass to verify durable state:

```java
StepVerifier.create(products.findById("p-01"))
        .expectNextMatches(product -> "Keyboard".equals(product.name()))
        .expectComplete()
        .verify(Duration.ofSeconds(5));
```

This expected outcome depends on a real transaction enclosing the update. Merely seeing the exception is insufficient to prove data rolled back; storage state must be verified.

If the test itself has an outer transaction or wrapping context, ensure the boundary being observed has actually completed. Do not let a test's own rollback mechanism hide an orchestration bug in the use case.

### 12.2. Verification Matrix

| Scenario | What to Observe |
| --- | --- |
| Create publisher without subscribing | Lazy work described in the source has not executed yet |
| Both product save and history succeed | Caller receives result only after mandatory steps finish |
| Product not found | No data written; error or empty branch returned per policy |
| Save operation fails | History is not recorded along the success branch |
| History write fails | Caller receives error; storage state reflects designed transaction boundary |
| Caller cancels request | Composed upstreams receive cancellation per contract; no orphaned side branch |
| Retry after error | Clear which steps re-execute and duplicate effects are controlled |
| Multiple subscribers | Do not assume a publisher variable executes only once |
| Batch run with mid-stream failure | Observe committed portions and policy for remaining items |

A `doOnSubscribe` counter measures subscriptions passing that operator position. It does not by itself prove network round-trips, modified record counts, or committed transactions. When measuring I/O, combine with appropriate driver/store observation.

## 13. Diagnosing and Fixing

| Symptom | Common Cause | Fix |
| --- | --- | --- |
| API reports success yet data is not saved | Self-subscribing write and returning another result | Return the write publisher or compose with `flatMap`/`then` |
| Error appears only in logs while caller succeeds | Error occurred on a detached subscription | Move mandatory step into the returned pipeline |
| I/O thread blocked or `block` throws error | Calling `block` inside reactive path | Compose dependencies or build a proper boundary bridge |
| Same data written multiple times | Manual subscribe followed by framework subscribe | Establish one boundary owner and remove extra subscriptions |
| `Mono` inside `Mono` | Using `map` on a function returning a publisher | Choose `flatMap` or an appropriate flattening operator |
| History never runs despite method call | History publisher discarded inside callback | Compose completion into the use-case result |
| History fails yet update commits | No shared transaction or error was swallowed | Check manager, participating resources, and recovery policy |
| Lost tenant/correlation ID | New subscription lacks expected context | Keep single chain or design explicit context propagation |
| Request cancelled yet write branch keeps running | Detached subscription has its own lifecycle | Remove unowned branch or move to a managed worker |
| Retry duplicates side effects | Overlooked resubscription and idempotency | Redesign retry scope along with data strategy |

When reading code, trace the returned publisher rather than just looking at the sequence of Java statements. The key question is: **do completion and errors of this operation actually reach the use case's subscriber?**

## 14. Practice Exercise

1. Write a product-rename version using `subscribe()` inside `map`, then explain why the response does not wait for the write operation.
2. Fix it with `flatMap`; add history recording and await completion with `thenReturn`.
3. Add a store-supported reactive transaction; induce an error in the history writer and verify data after rollback.
4. Try a recovery branch that makes history complete empty, then explain how the use case's success policy changed.
5. Convert a batch from nested subscriptions to `concatMap`; define a per-element error policy.
6. Pick a secondary task that should run later and describe where jobs are stored, ownership, retries, and duplicate protection.
7. Identify the single boundary location allowed to explicitly subscribe or block in your practice architecture.

## 15. Key Takeaways

- Reactive services should return a pipeline fully representing all mandatory steps of the use case.
- `block()` opens a subscription to wait and blocks the thread; using it mid-reactive path can detach operations from the expected context and orchestration boundary.
- `subscribe()` inside a callback creates a separate lifecycle unless managed explicitly.
- Use `flatMap`, `then`, `thenReturn`, and appropriate operators to express dependencies.
- Chaining keeps completion and errors under one contract; atomicity still requires matching transactions and store capabilities.
- Do not swallow errors of mandatory steps and report unintended success.
- Context, cancellation, retries, and resource lifecycles must be considered together with subscription ownership.
- Important background work needs an owner and proper durability; a subscription whose handle is dropped is not a queue.
- Explicit subscribing or blocking can be valid at a designed boundary with clear lifecycle responsibilities.