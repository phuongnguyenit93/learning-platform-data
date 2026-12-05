# Stream closed prematurely or reactive losing context scope

## 1. An object still existing does not mean the resource is still valid

A service returns `Stream<Customer>`, yet the controller can only read it while debugging. A reactive API builds a `Mono`, yet at execution time it is missing the tenant, auditor, or transaction. Both scenarios share a root pattern: the actual work runs at a time or scope different from where the code was written.

However, two models must be distinguished:

- **Java `Stream` from an imperative repository** can be backed by a cursor, connection, or session. Consumption must stay within an appropriate resource and transaction lifecycle.
- **Reactive publishers** such as `Mono` or `Flux` describe work executed upon subscription. Reactive transactions and business context must belong to the pipeline/subscription used by that work.

Spring Data Commons provides shared repository abstractions, yet does not guarantee every store supports streaming or reactive transactions identically. Identify the actual Spring Data module, driver, and transaction manager before reasoning about the error.

## 2. Identify the symptom accurately

| Symptom | Causes to distinguish |
| --- | --- |
| Stream reports already operated upon or closed | Stream already ran a terminal operation, was closed, or was reused |
| Cursor, result set, or connection no longer usable | Resource scope ended, timeout, network failure, or closed by another component |
| Lazy-relationship access error | Entity needs a persistence context when accessed, not necessarily that the Java stream was closed |
| Missing tenant or auditor in reactive code | Reading the wrong context source, reading too early, or work detached from subscription |
| Expected reactive transaction missing | Wrong manager, wrong pipeline boundary, or spawning a separate subscription |
| No query executes even though method was called | Publisher was never subscribed to, or execution branch was not wired into the result |
| Query runs twice | Multiple subscriptions, retry/repeat, or multiple branches re-triggering the source |

Not every cursor error is caused by `try-with-resources` closing early. Cross-check open/close timing, timeouts, and driver errors. Likewise, switching threads does not by itself prove Reactor `Context` was lost.

## 3. Java `Stream` has distinct lifecycle milestones

### 3.1. Obtaining, iterating, and closing a stream

A repository method can return a stream whose remaining rows are read as it is iterated. Depending on the module, part of the work may also start right when the method is called.

```text
Call repository
    -> receive Stream
    -> attach filter/map
    -> terminal operation consumes data
    -> close Stream
```

Intermediate operations do not mean all results have been materialized. Terminal operations also do not automatically guarantee underlying stream resources are closed.

For example, `findFirst()` can stop after part of the results. Underlying resources still must be released under the stream contract. Use `try-with-resources` to make ownership explicit rather than waiting for the garbage collector.

### 3.2. Trap of returning a stream out of a `try` block

```java
public Stream<Customer> openCustomers(String tenantId) {
    try (Stream<Customer> stream = customers.streamByTenantId(tenantId)) {
        return stream;
    }
}
```

When the method returns, the `try` block has already closed the stream. The caller receives a valid Java reference, yet that reference no longer represents a consumable source.

Deleting the `try` avoids immediate closure here while leaving closing responsibility unclear. Fix the ownership contract rather than merely deleting the statement causing the symptom.

### 3.3. A stream is not a source you can replay arbitrarily

```java
long count = stream.count();
stream.forEach(this::process);
```

A stream already consumed by the first terminal operation cannot be reused this way. If multiple results are needed, compute them in a single pass, materialize bounded data, or run separate queries as required.

Retrying on an already-consumed stream also does not create a fresh source. Re-opening must belong to a new attempt with a suitable resource lifecycle.

## 4. Imperative transactions may end before the caller iterates

The following example often has an incomplete contract when the method opens its own transaction:

```java
@Transactional(readOnly = true)
public Stream<Customer> customersForReport(String tenantId) {
    return customers.streamByTenantId(tenantId);
}
```

In proxy-based imperative transaction management, the transaction opened by the method usually completes when the method returns. A controller or serializer consuming the stream afterward may already be outside the required resource scope.

If an outer transaction wraps both the call and consumption, behavior may differ. What needs determining is which transaction actually owns the resource, not merely which method carries an annotation.

Other factors to check:

- Does the call go through the transaction proxy?
- Is there self-invocation within the same object preventing normal proxy annotation handling?
- Does the chosen transaction manager manage the repository's resource?
- Does a getter or serializer access lazy data after the method has returned?

`readOnly = true` does not extend the transaction until the caller closes the stream. It expresses intent and may be used by the manager/provider according to their capabilities.

## 5. Consume within the owning scope and return independent data

The following example targets a JPA application with supported repository streaming. The code uses Java `record` and `Stream.toList()`, omitting imports and entity mapping:

```java
record CustomerView(String id, String displayName) {
}

interface CustomerStreamRepository extends Repository<Customer, String> {
    Stream<Customer> streamByTenantId(String tenantId);
}
```

```java
@Service
class CustomerBatchReader {

    private final CustomerStreamRepository customers;

    CustomerBatchReader(CustomerStreamRepository customers) {
        this.customers = customers;
    }

    @Transactional(readOnly = true)
    public List<CustomerView> readFirstBatch(String tenantId) {
        try (Stream<Customer> stream = customers.streamByTenantId(tenantId)) {
            return stream.limit(100)
                .map(customer -> new CustomerView(
                    customer.getId(),
                    customer.getDisplayName()
                ))
                .toList();
        }
    }
}
```

This assumes the method is invoked through the bean proxy with the right transaction manager. Data is read and converted into DTO values within the method scope; the stream is closed before the method exits.

Java's `limit(100)` in the example does not guarantee the datastore processes only 100 rows. In a real application, if you need an ordered batch bounded at the store, pick a module-appropriate query/pagination API and inspect the actual query.

A DTO is also independent only if its fields are already standalone values. Placing an entity or lazy collection inside a DTO does not remove persistence context dependencies.

If a design intentionally returns a stream outward, the contract must specify which resource the caller holds, which transaction wraps iteration, and who closes the stream on every success/error path. That is a resource-management API, not just a convenient return type.

## 6. Another thread does not automatically hold imperative resources

```java
try (Stream<Customer> stream = customers.streamByTenantId(tenantId)) {
    stream.forEach(customer ->
        executor.submit(() -> process(customer))
    );
}
```

Tasks may not have finished when the `try` block exits. If `process()` accesses lazy relationships or resources bound to the calling thread's transaction, failures may appear intermittently depending on scheduling.

Do not assume connections, cursors, or persistence contexts are thread-safe. In typical imperative models, transaction context is thread-bound and does not propagate automatically to executors.

When parallelism is needed, read IDs or independent DTOs and let each task access data within its own scope if needed. Bound task count to resources and keep business conditions explicit. Switching to `.parallel()` on a repository stream is not a general fix for this problem.

## 7. Reactive has three moments to separate

| Moment | What is happening |
| --- | --- |
| Assembly | Building the pipeline description and operators |
| Subscription | Subscriber starts executing the source and supplies corresponding context |
| Termination or cancellation | Pipeline completes, errors, or is cancelled; resources must be handled by the management mechanism |

A value captured at assembly time may no longer be valid for the subscriber actually running the pipeline. In particular, a pipeline reused across requests must not capture the first request's tenant or actor into a shared field.

### Reactor `Context` is not `ThreadLocal`

In Reactor, `Context` is tied to the subscription and propagated along the operator chain per its rules. Switching schedulers with `publishOn` or `subscribeOn` within a normal Reactor pipeline does not by itself make `Context` vanish.

If a value was placed only into an imperative thread-local, processing on another thread may not see it. That is a difference between two context sources, not evidence that Reactor `Context` was wiped by a scheduler.

Integration mechanisms can bridge context propagation in specific setups, yet you should not assume every thread-local, library, or executor is automatically bridged into Reactor `Context`.

## 8. Read context on subscription with `deferContextual`

The following example uses a reactive repository from a module supporting the corresponding derived query:

```java
interface ReactiveCustomerRepository
        extends ReactiveCrudRepository<Customer, String> {

    Mono<Customer> findByIdAndTenantId(String id, String tenantId);
}
```

```java
@Service
class ReactiveCustomerReader {

    private final ReactiveCustomerRepository customers;

    ReactiveCustomerReader(ReactiveCustomerRepository customers) {
        this.customers = customers;
    }

    public Mono<CustomerView> loadView(String id) {
        return Mono.deferContextual(context -> {
            String tenantId = context.getOrDefault("tenantId", "");

            if (tenantId.isBlank()) {
                return Mono.error(
                    new IllegalStateException("Missing tenant in context")
                );
            }

            return customers.findByIdAndTenantId(id, tenantId)
                .map(customer -> new CustomerView(
                    customer.getId(),
                    customer.getDisplayName()
                ));
        });
    }
}
```

The caller supplies context for the subscription:

```java
return reader.loadView(customerId)
    .contextWrite(context -> context.put("tenantId", authenticatedTenant));
```

`authenticatedTenant` must come from an authenticated/authorized context per application design. Never use an arbitrary client-supplied tenant as a substitute for authorization checks.

The example fails explicitly when tenant is missing. Do not fall back to an unfiltered query without tenant just to keep the pipeline running.

### `contextWrite` placement matters

`Context` is provided to upstream operators within the corresponding subscription scope. It is not a global variable visible to every operator across every branch.

```java
Mono.deferContextual(context ->
        Mono.just(context.get("tenantId"))
    )
    .contextWrite(context -> context.put("tenantId", "tenant-a"));
```

This example sets the value for the upstream reader. If `contextWrite` is placed inside a sub-branch, do not assume it alters the context of the entire outer pipeline.

When diagnosing, map out where context is read, where `contextWrite` occurs, and which branches are created. Do not merely check whether `contextWrite` appears somewhere in the code.

## 9. Manual `subscribe()` can detach work from the intended scope

Error-prone pattern:

```java
public Mono<Void> updateCustomer(Customer customer) {
    customers.save(customer).subscribe();
    return Mono.empty();
}
```

The caller receives a publisher that completes independently of the inner save operation. Errors, cancellation, transactions, and context of the save operation are no longer composed into the contract the caller expects.

When the framework at the application boundary manages subscription, the service should return the pipeline so work composes:

```java
public Mono<Void> updateCustomer(Customer customer) {
    return customers.save(customer).then();
}
```

This does not automatically add tenant checks or transactions, yet it keeps the save operation in the same result and error path observed by the caller.

Similar places to check include callbacks creating separate subscriptions, `CompletableFuture` running on external executors, custom publishers, or callback libraries without context integration. Do not claim every adapter loses context; inspect the exact seam between models.

## 10. Reactive transactions must wrap the pipeline that actually runs

With a suitable reactive transaction manager, a method returning a publisher can have its transaction managed over the reactive lifecycle. Do not apply the imperative rule "method returns means transaction ends" to this case.

A structure using `TransactionalOperator` might look like:

```java
return Mono.deferContextual(context -> {
    String tenantId = context.get("tenantId");

    Mono<Customer> work = customers.findByIdAndTenantId(id, tenantId)
        .switchIfEmpty(Mono.error(
            new IllegalArgumentException("Customer not found")
        ))
        .flatMap(customer -> {
            customer.setDisplayName(newName);
            return customers.save(customer);
        });

    return transactionalOperator.transactional(work);
});
```

This example omits service boilerplate and assumes mutable `Customer`, repository and operator targeting the right store, and tenant already verified at an appropriate boundary. Not every datastore or deployment supports identical transaction scopes.

If `work` is pulled out and subscribed to separately with `subscribe()`, a transaction scope on another pipeline will not cover it automatically. If an imperative manager is used on a reactive path or vice versa, similarly named annotations will not resolve the incompatibility.

Cancellation and errors must be evaluated against the semantics of operators, manager, and driver. Do not use a single `onNext` or a "called save" log as general proof that the entire transaction committed.

When retrying, ensure the new attempt genuinely re-reads and gets an appropriate transaction scope, rather than continuing a failed scope or reusing mutable state from the prior attempt. Side effects outside the store still need their own idempotency policies.

## 11. Auditing can lose the actor even while the query still runs

If reactive code reads the actor from a thread-local set only on the request-receiving thread, auditing may miss the actor when executing on another thread. The query can still run, so the symptom may simply be a missing or wrong audit field.

For modules supporting reactive auditing, you can supply `ReactiveAuditorAware` from an appropriate context source:

```java
@Bean
ReactiveAuditorAware<String> auditorAware() {
    return () -> Mono.deferContextual(context ->
        Mono.justOrEmpty(context.<String>getOrEmpty("actorId"))
    );
}
```

This example uses `org.springframework.data.domain.ReactiveAuditorAware`, assuming the auditor field is `String`. Auditing must be enabled for the module and pass through a supported lifecycle path; a standalone bean does not cause every store to use it automatically.

The example returns empty when the actor is absent from context. If business rules require an actor, set an explicit error policy or technical principal for corresponding tasks. Never silently assign a default user to every request.

If the application uses a reactive security system, the actor source should integrate with that security context. Using a custom `Context` key is merely an illustration of the mechanism, not identity verification itself.

## 12. Bridging imperative repositories to reactive requires keeping read scope isolated

A risky pattern:

```java
public Flux<Customer> loadCustomers(String tenantId) {
    try (Stream<Customer> stream = customers.streamByTenantId(tenantId)) {
        return Flux.fromStream(stream);
    }
}
```

By the time a subscriber starts iterating, the stream was already closed by the method above. Switching to a supplier can create a fresh source per subscription, yet still does not automatically guarantee an imperative transaction wraps the entire iteration.

When integrating an existing blocking component, a more controllable approach is to materialize a bounded DTO batch inside an imperative service and feed the independent result into the pipeline:

```java
return Mono.fromCallable(() ->
        blockingReader.readFirstBatch(tenantId)
    )
    .subscribeOn(Schedulers.boundedElastic())
    .flatMapMany(Flux::fromIterable);
```

Here `blockingReader` is a bean with an appropriate imperative transaction boundary, consuming and closing the stream inside the method, as in the earlier example. All batch data must be independent of lazy resources upon return.

This scheduler moves blocking work to a better-suited execution pool; it does not turn a blocking driver into a non-blocking one. Bound batch size and concurrency according to pool and resource limits.

The tenant is passed explicitly in the example. If blocking logic also needs an actor or other context, design the transfer of that information intentionally; Reactor `Context` does not automatically populate every thread-local used by imperative services.

## 13. Caching and multiple subscriptions can corrupt context without throwing errors

A cold publisher typically re-executes its work for each subscription. If it reads the tenant via `deferContextual`, each subscriber can supply its own tenant.

If a tenant-dependent publisher or result is cached and reused globally, a later subscriber can receive the earlier subscriber's data. This can be a data-isolation bug even though the pipeline reports no "lost context."

Check:

- Is the publisher created per request or stored in a shared field?
- Is there `cache`, replay, or source sharing?
- Does the cache key cover tenant, permissions, and relevant parameters?
- Are results being reused or is the work genuinely re-executed?

Similarly, caching an open `Stream` does not produce a safely reusable data source. Caching materialized values with the right scope and sharing open resources are two completely different designs.

## 14. How to trace lifecycle and scope

### For imperative streams

Record where the stream opens, where the terminal operation runs, where the stream closes, and which transaction actually wraps each milestone. Cross-check threads if executors or parallel processing are involved.

If an error happens in a serializer, check which getter triggers lazy access. If the error is a cursor timeout, inspect hold duration, consumption rate, and driver/store configuration rather than merely hunting for a `close()` call.

### For reactive pipelines

Mark assembly, subscription, context read sites, `contextWrite` positions, and any manual subscriptions. Hooks such as `doOnSubscribe`, `doOnError`, or `doFinally` can help observe the execution path.

`doFinally` signals pipeline termination at the attached point, not a successful commit. If instrumentation needs to read context, place the read inside a `Context`-accessible source such as `deferContextual`.

Do not log only the thread name and infer context from it. Same thread does not guarantee same subscriber; different thread does not mean Reactor `Context` was lost. Log correlation identifiers and minimal context state, avoiding credentials or full personal data in logs.

## 15. Test success, error, and cancellation paths

### 15.1. Streams must close on every exit path

Useful scenarios include:

- Consuming all data.
- Stopping early with an operation like `findFirst()`.
- An exception inside an element-processing function.
- Caller returning before executor work finishes.
- Attempting to reuse a stream after a terminal operation.

You can use a test source with a close callback or spy to verify close responsibility. Tests with in-memory streams prove only the fixture's resource-management structure; integration tests are needed to verify transactions, cursors, and lazy access of the real module.

### 15.2. Reactive pipelines must be subscribed in tests

Example using Reactor Test, assuming a fixture with customer `c-a` belonging to `tenant-a`:

```java
StepVerifier.create(
        reader.loadView("c-a")
            .contextWrite(context -> context.put("tenantId", "tenant-a"))
    )
    .expectNextMatches(view -> view.id().equals("c-a"))
    .verifyComplete();
```

```java
StepVerifier.create(reader.loadView("c-a"))
    .expectErrorMatches(error ->
        error instanceof IllegalStateException
            && error.getMessage().contains("Missing tenant")
    )
    .verify();
```

The first example needs matching fixtures and repository/adapter. The second verifies the service's missing-context policy, without by itself proving datastore transactions.

Test subscribing the same pipeline with different tenants when the design permits reuse. For example, a customer belonging to tenant A must not appear when the subscriber supplies tenant B. This test catches assembly-time value capture or wrongly scoped caches.

For resource-holding flows, add cancellation and mid-stream error scenarios, and verify cleanup via the driver/transaction manager mechanism. Do not use arbitrary sleeps as sole proof that a task finished.

## 16. Fixes that merely shift the error elsewhere

| Fix | What remains unsolved |
| --- | --- |
| Removing `try-with-resources` so the stream does not close early | Who closes the resource on success, error, or early stop? |
| Adding `@Transactional` to a stream-returning method | Is the transaction still open when the caller iterates? |
| Adding `.parallel()` or an executor | Can the resource and transaction be used across threads? |
| Calling `subscribe()` to "make sure the query runs" | Does the caller still observe errors, context, and completion properly? |
| Switching everything to `block()` | Does it break the reactive model, thread limits, and transaction boundaries? |
| Removing `publishOn` because the thread changed | Is the real context source Reactor `Context` or a thread-local? |
| Running an unfiltered query when tenant is missing | Data isolation has been broken |
| Caching the publisher to avoid re-running | Do results depend on tenant, actor, or permissions? |

Fixes must clarify resource and subscription ownership, not merely stop one call from throwing an exception.

## 17. Practice exercise

A JPA service returns `Stream<Customer>` from inside a `try` block. The controller turns it into a `Flux` and subscribes after the method ends. Another reactive service reads the tenant from a thread-local, calls `save().subscribe()` inside a transaction-annotated method, and returns `Mono.empty()`.

Analyze:

1. At which point is the stream closed and which transaction actually wraps iteration?
2. Why does converting the stream to `Flux` not fix the resource lifecycle?
3. Where was the reactive save work detached from the result returned to the caller?
4. How to read the tenant at subscription time and preserve the missing-tenant policy.
5. How to test errors, cancellation, actor auditing, and absence of cross-tenant data leaks.

A solid solution must specify both success and failure paths. Simply adding annotations or changing schedulers is insufficient if ownership scope remains unclear.

## 18. Key takeaways

Java `Stream`s can outlive underlying resources, so consumption and closing must reside within an appropriate store-access scope. Reactive publishers must be composed into the subscription managed by the caller, with context read at the right time and place.

Reactor `Context` differs from thread-locals, reactive transactions differ from imperative transactions, and not every thread hop loses context. Accurate diagnosis connects resource lifecycles, pipelines, and actual module/datastore capabilities before changing implementation details.
