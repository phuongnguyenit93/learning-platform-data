# Storing Shared Mutable State Across Multiple Subscriptions

A Reactor pipeline is often declared once and then used by many requests, subscribers, or background tasks. If the pipeline holds a mutable object outside its operators, multiple subscriptions can modify that object concurrently. As a result, one request's data leaks into another's, counters fail to reset, lists grow unboundedly, or concurrent operations trigger race conditions.

This bug is easy to miss because the publisher may be cold. A cold publisher typically re-runs its source for each subscription, but that does not automatically recreate mutable objects constructed when the pipeline was assembled. A `map` or `doOnNext` lambda can be reused across multiple subscriptions and continue closing over the exact same variable.

In reactive programming, you must define clearly who owns state and how long it lives. State may belong to a single element, a single subscription, a business request, or the entire application. When ownership scope is unclear, a pipeline can produce wrong results without any compilation error.

## 1. Why Does Mutable State Easily Become Shared?

Consider a service that builds a pipeline once:

    class OrderService {
        private final Flux<Order> orders;
        private final AtomicLong sequence = new AtomicLong();

        OrderService(Flux<Order> orders) {
            this.orders = orders;
        }

        Flux<SequencedOrder> sequencedOrders() {
            return orders.map(order ->
                new SequencedOrder(
                    sequence.incrementAndGet(),
                    order
                )
            );
        }
    }

    record SequencedOrder(long sequence, Order order) {}

`AtomicLong` is created alongside the service. Each call to `sequencedOrders()` creates a new `Flux`, yet every `Flux` references the same counter. If two requests subscribe, the second request can continue from the sequence number already used by the first request.

`AtomicLong` guarantees that increments are atomic when multiple threads call it simultaneously, but it does not change ownership scope. The value is still shared across all subscriptions. If the business requirement is for each request to start at 1, using `AtomicLong` merely hides a race condition without fixing the semantic bug.

Another example:

    List<Event> observed = new ArrayList<>();

    Flux<Event> monitored =
        eventSource.events()
            .doOnNext(observed::add);

The `observed` list is created outside the pipeline. Every subscriber can append elements to the same list. The list has no bound and can grow indefinitely; if subscriptions run concurrently, `ArrayList` can also undergo unsafe concurrent mutations.

## 2. Distinguishing Assembly Time from Subscription Time

Reactor builds pipelines across two distinct phases:

- Assembly time: operators are chained together, lambdas and captured variables are created, and the resulting publisher is described.
- Subscription time: a subscriber registers, the source is activated per the publisher's semantics, and demand and signals begin flowing through the pipeline.

For example:

    AtomicInteger calls = new AtomicInteger();

    Flux<Integer> pipeline =
        Flux.range(1, 3)
            .map(value -> {
                int call = calls.incrementAndGet();
                return call * 100 + value;
            });

    // No subscription yet; calls is still 0.

    StepVerifier.create(pipeline)
        .expectNext(101, 202, 303)
        .verifyComplete();

    StepVerifier.create(pipeline)
        .expectNext(401, 502, 603)
        .verifyComplete();

`Flux.range` is a cold source and re-emits 1, 2, 3 for each subscription. However, the `calls` variable was created outside the operator and remains shared. The second subscription continues the counter from the first.

Not all state inside Reactor is shared. Built-in operators typically allocate internal state per subscription. The main risk appears when application code constructs a mutable object outside an operator and captures it inside a lambda or holds it in a shared field.

## 3. Cold Publishers Do Not Automatically Isolate Closures

A cold publisher means each subscription can trigger an independent execution of the source. It does not mean every object in the Java expression is recreated for every subscription.

For example:

    AtomicLong sharedCounter = new AtomicLong();

    Flux<Long> values =
        Flux.range(1, 2)
            .map(ignored -> sharedCounter.incrementAndGet());

Both subscriptions trigger separate `Flux.range` executions, yet the mapper shares `sharedCounter`.

    StepVerifier.create(values)
        .expectNext(1L, 2L)
        .verifyComplete();

    StepVerifier.create(values)
        .expectNext(3L, 4L)
        .verifyComplete();

If each subscriber must receive 1, 2, the counter must be created within the subscription's scope. The `defer` operator solves this directly.

## 4. Creating Per-Subscription State with Flux.defer

`Flux.defer` accepts a supplier invoked on each subscription. Place state initialization inside the supplier so each subscription receives a fresh object:

    Flux<SequencedOrder> sequencedOrders =
        Flux.defer(() -> {
            AtomicLong sequence = new AtomicLong();

            return orderSource
                .map(order ->
                    new SequencedOrder(
                        sequence.incrementAndGet(),
                        order
                    )
                );
        });

Each subscription invokes the supplier once, creates a new `AtomicLong`, and builds the pipeline for that subscription. Subscribers do not share a counter.

If the source emits two orders:

    StepVerifier.create(sequencedOrders)
        .expectNextMatches(item -> item.sequence() == 1)
        .expectNextMatches(item -> item.sequence() == 2)
        .verifyComplete();

    StepVerifier.create(sequencedOrders)
        .expectNextMatches(item -> item.sequence() == 1)
        .expectNextMatches(item -> item.sequence() == 2)
        .verifyComplete();

`defer` does not turn a hot source into a cold one. It defers calling the supplier for each subscription; the publisher returned by the supplier keeps its own semantics. If the supplier returns the same external hot source, subscriptions still consume that hot source.

## 5. Using Mono.defer for Single-Result State

The same rule applies to `Mono`:

    Mono<RequestResult> result =
        Mono.defer(() -> {
            RequestContext context =
                new RequestContext(UUID.randomUUID());

            return service.execute(context)
                .map(value ->
                    new RequestResult(context.requestId(), value)
                );
        });

Each subscription creates a new `RequestContext`. This is the right choice when context belongs to a single execution, such as an internal correlation ID, local counter, or request accumulator.

Do not store context in a singleton service field if it must be isolated per request. Spring services are typically singletons; mutable fields in a service are therefore usually shared across requests.

## 6. Encapsulating Stateful Transformations with transformDeferred

When you need to reuse a group of operators while keeping state isolated per subscription, you can use `transformDeferred`:

    Function<Flux<Order>, Flux<SequencedOrder>> addSequence =
        flux -> {
            AtomicLong sequence = new AtomicLong();

            return flux.map(order ->
                new SequencedOrder(
                    sequence.incrementAndGet(),
                    order
                )
            );
        };

    Flux<SequencedOrder> sequenced =
        orderSource.transformDeferred(addSequence);

`transformDeferred` applies the transformation function when each subscription begins. Because `AtomicLong` is created inside the function, each subscription gets its own counter.

If you use `transform` instead:

    Flux<SequencedOrder> sharedSequence =
        orderSource.transform(flux -> {
            AtomicLong sequence = new AtomicLong();

            return flux.map(order ->
                new SequencedOrder(
                    sequence.incrementAndGet(),
                    order
                )
            );
        });

The transformation function is applied at assembly time. The counter created inside the function can be shared across subscriptions to the resulting publisher. Choose based on when state must be initialized:

| Operator | When Transformation Function Is Applied | State Created Inside Function |
|---|---|---|
| `transform` | Assembly time | Can be shared across subscriptions |
| `transformDeferred` | Each subscription | Isolated per subscription |
| `defer` | Calls supplier per subscription | Isolated if supplier creates new objects |

If state needs to read each subscriber's Reactor Context, consider `transformDeferredContextual` to obtain `ContextView` when applying the transformation.

## 7. Prefer Immutable Accumulators

Mutable state is not always necessary. For cumulative computations, an immutable accumulator is usually easier to reason about and safer:

    record Balance(long cents) {}

    Flux<Balance> balances =
        transactions
            .scan(
                new Balance(0),
                (balance, transaction) ->
                    new Balance(
                        balance.cents() + transaction.amountCents()
                    )
            )
            .skip(1);

Each step creates a new `Balance`. No accumulator object is mutated and shared across signals or subscriptions.

A common wrong example:

    List<Order> collected = new ArrayList<>();

    Flux<List<Order>> snapshots =
        orderSource
            .scan(collected, (list, order) -> {
                list.add(order);
                return list;
            });

Every signal emits the exact same mutated `List`. A subscriber keeping a reference to an earlier snapshot may see its contents change later. Multiple subscriptions can also mutate that same list together.

If you need cumulative snapshots, create a new list or use an immutable structure:

    Flux<List<Order>> snapshots =
        orderSource.scan(
            List.<Order>of(),
            (previous, order) -> {
                List<Order> next =
                    new ArrayList<>(previous);
                next.add(order);
                return List.copyOf(next);
            }
        ).skip(1);

This example is safe from reference sharing, but copying the list at each step increases CPU and memory cost with element count. For large datasets, choose small aggregates, batching, or external state storage rather than building a full snapshot on every signal.

## 8. reduce and collect: Built-In Per-Subscription State

Operators like `collectList`, `collectMap`, and `reduceWith` are designed to maintain an accumulator over the course of one subscription:

    Mono<Long> total =
        orderAmounts.reduce(0L, Long::sum);

    Mono<List<Order>> page =
        orderSource
            .take(100)
            .collectList();

`collectList` allocates a list for the subscription and emits it only when the source completes. `reduce` holds the accumulator for the duration of the subscription. They are not like application code allocating a `List` or `Map` in a field and capturing it in a lambda.

If the accumulator is mutable and must be recreated per subscription, use a supplier:

    Mono<List<Order>> allOrders =
        orderSource.reduceWith(
            ArrayList::new,
            (list, order) -> {
                list.add(order);
                return list;
            }
        );

`reduceWith` calls the supplier to create a per-subscription accumulator. Still, the accumulator grows with element count; creating an isolated instance does not bound memory. Limit the source or use batching when datasets are large.

## 9. Atomic Types Do Not Replace Ownership Decisions

Classes like `AtomicInteger`, `AtomicLong`, `LongAdder`, and `ConcurrentHashMap` protect individual operations when multiple threads access the same state. They do not decide whether state should be shared or isolated.

For instance, here is intentionally shared state:

    private final AtomicLong totalRequests = new AtomicLong();

    Mono<Response> handle(Request request) {
        return process(request)
            .doOnSubscribe(ignored ->
                totalRequests.incrementAndGet()
            );
    }

If the goal is a service-wide metric, a shared counter makes sense. Use a metrics library with proper lifecycle and export support in real applications.

By contrast, here is request-scoped state:

    Mono<Response> handle(Request request) {
        return Mono.defer(() -> {
            AtomicLong localSteps = new AtomicLong();

            return process(request)
                .doOnNext(ignored ->
                    localSteps.incrementAndGet()
                );
        });
    }

Do not promote `localSteps` to a field merely because `AtomicLong` is thread-safe. That would turn per-request state into service-wide state.

Ask yourself: If two requests run concurrently, should they be allowed to see and modify this same value? If the answer is no, create the state inside `defer` or `transformDeferred`.

## 10. Signals Are Serialized Within One Subscription, Yet Multiple Subscriptions Can Run Concurrently

Reactive Streams requires signals delivered to a single subscriber to follow serialization rules. That prevents local state updated by callbacks within a single subscription from being invoked concurrently in arbitrary ways.

However, two distinct subscriptions can run concurrently on different threads. If they capture the same `ArrayList` or `HashMap`, callbacks can still mutate the object simultaneously.

Furthermore, `flatMap` can run multiple inner publishers concurrently. If each inner publisher invokes a callback with side effects against the same mutable object, those operations can race:

    List<Receipt> receipts = new ArrayList<>();

    Flux<Receipt> result =
        orders.flatMap(order ->
            paymentClient.charge(order)
                .doOnNext(receipts::add)
        );

Multiple inner publishers may emit on different threads. `ArrayList` is not safe for concurrent updates. A simpler approach is letting results flow through the pipeline:

    Flux<Receipt> receipts =
        orders.flatMap(
            paymentClient::charge,
            8
        );

If you need a side effect after all results arrive, place the operator downstream:

    Mono<List<Receipt>> allReceipts =
        orders.flatMap(paymentClient::charge, 8)
            .collectList();

`collectList` manages the accumulator for the current subscription. If input order must be preserved, use `concatMap` or `flatMapSequential` depending on desired semantics and cost.

## 11. State Inside flatMap and Per Inner Publisher

Sometimes each element needs its own accumulator for its inner publisher. Create state inside the `flatMap` callback or use `defer` if source creation must be delayed:

    Flux<ProcessedOrder> processed =
        orders.flatMap(order ->
            Mono.defer(() -> {
                AtomicInteger attempts = new AtomicInteger();

                return paymentClient.charge(order)
                    .doOnSubscribe(ignored ->
                        attempts.incrementAndGet()
                    )
                    .map(receipt ->
                        new ProcessedOrder(order, receipt)
                    );
            }),
            8
        );

Each inner publisher has its own state for its corresponding order. Concurrency 8 allows up to eight inner publishers active at once; each inner state still belongs to one order and is not shared across orders.

Do not create a single `AtomicInteger` outside `flatMap` if the counter must be per-order. Conversely, if you want to count total calls across the entire pipeline, a shared metric may reflect the right semantics.

## 12. Retries and Re-Initializing State

`retry` creates a new subscription to the upstream publisher. State captured outside `defer` can persist across retry attempts:

    AtomicInteger attempts = new AtomicInteger();

    Mono<Result> result =
        remoteCall()
            .doOnSubscribe(ignored ->
                attempts.incrementAndGet()
            )
            .retry(2);

Here `attempts` keeps incrementing across subscriptions triggered by retry. If this variable is a metric for total attempts of the request, that may be intentional.

If state must be recreated for each subscription/retry, place it inside `defer`:

    Mono<Result> result =
        Mono.defer(() -> {
            AtomicInteger localAttempts = new AtomicInteger();

            return remoteCall()
                .doOnSubscribe(ignored ->
                    localAttempts.incrementAndGet()
                );
        })
        .retry(2);

The position of `defer` relative to `retry` determines whether the supplier is called again when `retry` resubscribes. In the example above, `retry` resubscribes to `Mono.defer`, so the supplier runs again and creates fresh state for each attempt. If you need to count attempts within a single logical request, place the counter at the request scope outside the retried portion and make that ownership explicit.

You can combine two layers of `defer` so state is isolated per outer call yet preserved across retry attempts:

    Mono<Result> logicalOperation =
        Mono.defer(() -> {
            AtomicInteger attemptsForThisCall =
                new AtomicInteger();

            return Mono.defer(() ->
                    remoteCall()
                        .doOnSubscribe(ignored ->
                            attemptsForThisCall.incrementAndGet()
                        )
                )
                .retry(2)
                .map(value ->
                    new Result(value, attemptsForThisCall.get())
                );
        });

The outer `defer` creates a fresh counter for each caller subscription. The inner `defer` creates a new `remoteCall` publisher on each retry resubscription. The counter persists across attempts of the same logical operation without leaking into the next subscription.

Do not confuse a caller subscription with an upstream subscription. `retry`, `repeat`, timeout fallbacks, and certain branching operators can create additional subscriptions upstream. Clarify whether state belongs to the logical operation or to each attempt.

## 13. share and cache Change Sharing Boundaries

Source-sharing operators such as `share`, `publish().refCount()`, and `cache` alter how many subscriptions reach upstream:

- `share()` multicasts live signals to currently connected subscribers.
- `cache()` stores signals so later subscribers can replay them according to the cache policy.
- `publish().refCount()` shares one upstream connection while subscriber count satisfies the refCount condition.

For example:

    AtomicLong sequence = new AtomicLong();

    Flux<SequencedEvent> shared =
        eventSource.events()
            .map(event ->
                new SequencedEvent(
                    sequence.incrementAndGet(),
                    event
                )
            )
            .share();

Co-active subscribers receive the same numbered signals from one upstream subscription. The counter belongs to the shared stream, not to each subscriber.

If `map` is placed after `share`, each subscriber has its own downstream subscription, yet the mapper lambda can still capture the same counter created at assembly time. Thus, placing an operator before or after `share` does not automatically isolate mutable objects in a closure.

Draw the pipeline's sharing boundaries before adding state. Determine whether state belongs to the shared upstream, each downstream subscriber, or each business request.

## 14. Reactor Context Does Not Automatically Clone Objects

Reactor Context attaches metadata to a subscription and works well for correlation IDs, tenant IDs, or immutable authentication info:

    Mono<Response> response =
        service.call()
            .flatMap(value ->
                Mono.deferContextual(context -> {
                    String requestId =
                        context.get("requestId");
                    return enrich(value, requestId);
                })
            )
            .contextWrite(context ->
                context.put("requestId", "req-123")
            );

Context is immutable in its key/value structure, but a value itself can be a mutable object. If multiple subscriptions put or keep a reference to a shared `List` or `Map` inside Context, that object can still be shared.

Prefer storing immutable values in Context. If per-subscription mutable state is needed, create it inside `deferContextual` or `transformDeferredContextual` and do not expose that reference to a shared scope.

## 15. Do Not Use ThreadLocal to Simulate Per-Subscription State

`ThreadLocal` binds data to a thread, whereas a reactive pipeline can switch across multiple threads due to `publishOn`, `subscribeOn`, connectors, or schedulers. A single subscription can also resume on different threads across different signals.

Therefore, `ThreadLocal` is not a reliable way to hold request state in a Reactor pipeline. It can lose context or leave stale data on a thread pool if not cleaned up at the right moment.

Use Reactor Context for per-subscription metadata. Use `defer` to create per-subscription mutable objects. For logging context, use a context-propagation mechanism compatible with your application's Reactor/Spring version instead of managing `ThreadLocal` manually inside operators.

## 16. Managing State and Resource Lifecycles

Pure in-memory state such as counters or accumulators can typically be garbage-collected once the subscription ends and no references remain. However, if state holds external resources such as files, sockets, cursors, or sessions, cleanup must be tied to the lifecycle.

For synchronous resources, Reactor offers `using`; for reactive resources with asynchronous cleanup, consider `usingWhen`:

    Mono<String> readFile() {
        return Mono.using(
            this::openReader,
            reader -> Mono.fromCallable(reader::readAll),
            Reader::close
        );
    }

This example illustrates resource ownership; if `readAll` is blocking, it must run on a scheduler suitable for blocking work. Cleanup must execute on complete, error, and cancel according to the resource API's contract.

Do not hold a resource in a singleton field and let individual subscriptions use it unless lifecycle and concurrency have been explicitly designed. A shared resource requires explicit synchronization, bounds, and shutdown handling.

## 17. Testing Whether State Is Unintentionally Shared

A good test should subscribe multiple times to the same publisher instance and verify that state resets as required:

    AtomicLong shared = new AtomicLong();

    Flux<Long> incorrect =
        Flux.range(1, 2)
            .map(ignored -> shared.incrementAndGet());

    StepVerifier.create(incorrect)
        .expectNext(1L, 2L)
        .verifyComplete();

    StepVerifier.create(incorrect)
        .expectNext(3L, 4L)
        .verifyComplete();

This test demonstrates shared-state behavior. If that is a bug, fix it with `defer`:

    Flux<Long> isolated =
        Flux.defer(() -> {
            AtomicLong local = new AtomicLong();
            return Flux.range(1, 2)
                .map(ignored -> local.incrementAndGet());
        });

    StepVerifier.create(isolated)
        .expectNext(1L, 2L)
        .verifyComplete();

    StepVerifier.create(isolated)
        .expectNext(1L, 2L)
        .verifyComplete();

You can test concurrent subscriptions using `StepVerifier` or `Flux.merge` across two subscriptions. Use mutable state and counters in tests to verify they do not interfere with one another. When testing race conditions, prefer controlled stress tests or specialized concurrency tools; a sequential test does not prove thread safety.

## 18. Common Mistakes

**Assuming a cold publisher means state is recreated.** The source may re-run while the closure still captures the same object created at assembly time.

**Using `AtomicLong` to fix mis-scoped shared state.** Atomics protect increments; they do not give each subscriber its own counter.

**Storing a mutable `List` or `Map` in a singleton field.** Multiple requests can mutate it simultaneously and data can outlive its intended scope.

**Creating a mutable accumulator outside `scan` or `reduce`.** Multiple subscriptions can share the seed or observe an already-mutated object. Use immutable accumulators or a factory supplier like `reduceWith`.

**Mutating the same collection inside `flatMap`.** Inner publishers can run concurrently. Emit results through the pipeline and collect downstream, or use concurrent structures when sharing is genuinely required.

**Using `ThreadLocal` as request context.** Pipelines can switch threads. Use Reactor Context and context propagation mechanisms.

**Overlooking `retry` and `repeat`.** They can resubscribe upstream; decide whether state belongs to the logical operation or each attempt.

**Forgetting `share`/`cache` boundaries.** Multiple subscribers may share upstream state or capture the same mapper closure even when an operator is placed after `share`.

**Keeping unbounded collections for debugging.** `doOnNext` side effects can silently retain every element. Use metrics, sampling, or bounded buffers.

**Failing to clean up resources on cancel.** Files, cursors, and sessions need lifecycle-aware cleanup via `using`/`usingWhen` or a suitable resource-management API.

## 19. Checklist for Defining State Ownership

Before introducing mutable state into a pipeline, answer:

1. Does the state belong to one element, one inner publisher, one subscription, one request, or the whole service?
2. Is the object created at assembly time or subscription time?
3. Does the lambda capture an external mutable field or variable?
4. Can two subscriptions run concurrently and mutate the object together?
5. Do atomic or concurrent collections actually fix a race, or merely mask an ownership bug?
6. Can mutable state be replaced with an immutable record or accumulator?
7. Can fresh state be created using `defer`, `Mono.defer`, or `transformDeferred`?
8. Do `retry`/`repeat` create new subscriptions that require resetting state?
9. Do `share`, `cache`, or `refCount` change the shared upstream boundary?
10. Does Reactor Context hold an immutable value or a shared mutable object?
11. Does the state hold resources requiring cleanup on complete, error, or cancel?
12. Do tests subscribe multiple times and concurrently to verify state scoping?

Mutable state is not always wrong. Service-wide metric counters or shared caches can be valid designs when ownership, synchronization, bounds, and invalidation are well-defined. Bugs arise when state must be isolated per subscription yet is created at assembly time or held in a shared field. Scope state properly, prefer immutable values, use `defer` or `transformDeferred` for per-subscription state, and test multiple subscriptions against the same publisher instance.
