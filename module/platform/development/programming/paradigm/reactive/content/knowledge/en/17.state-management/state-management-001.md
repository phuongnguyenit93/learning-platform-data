# Pure Functions, Immutable Data, and Pipeline Reasoning

A reactive pipeline can process many events across different threads, chain asynchronous operations, and continue running while application state changes. If each step arbitrarily mutates shared data or produces hard-to-observe side effects, determining the pipeline's outcome becomes difficult: the same input can yield different results depending on timing, thread ordering, or subscription.

Pure functions and immutable data reduce that hidden dependency. A pure function always returns the same output for the same input and does not alter external state. Immutable data is never modified after creation; to represent a new state, the program creates a new value. When combining these two principles with `map`, `filter`, `scan`, `flatMap`, and Reactor publishers, each step in the processing chain has clearer inputs and outputs, making it easier to test and reason about.

## 1. Pure functions have two core properties

A function is considered pure when:

1. **Its result depends only on its arguments:** calling the function multiple times with the same inputs produces the same result.
2. **It has no observable side effects:** the function does not mutate global variables, write files, send requests, update a database, or modify input objects or shared state.

Example of a pure function calculating a discounted price:

```java
static BigDecimal discountedPrice(BigDecimal price, BigDecimal rate) {
    return price.multiply(BigDecimal.ONE.subtract(rate));
}
```

Given the same `price` and `rate`, the function always computes the same result. It does not need to know about a database, system time, global configuration, or the state of the current thread.

Conversely, the following function is impure:

```java
private static BigDecimal lastPrice;

static BigDecimal calculateAndRemember(BigDecimal price) {
    lastPrice = price;
    return price.multiply(new BigDecimal("0.9"));
}
```

This function mutates the static variable `lastPrice`. Calling it can affect other code, and the observed state depends on the call order across threads. A function that reads system time, generates random numbers, or calls an external service is also impure if its result does not depend solely on its arguments.

## 2. Immutability clarifies data ownership

A mutable object can be modified after being passed through multiple layers. If two parts of a pipeline hold the same reference, one side modifying the object can cause the other side to observe a new state without any signal representing that change.

```java
class MutableOrder {
    private String status;

    void setStatus(String status) {
        this.status = status;
    }
}
```

Suppose a pipeline emits a `MutableOrder` to two subscribers. One subscriber calls `setStatus("PAID")`; the other subscriber may observe the changed status even though it never performed that action. If subscribers process on multiple threads, concurrent reads and writes can also create a race condition.

With immutable data, a new state is represented by a new object:

```java
record Order(String id, String status, BigDecimal total) {
    Order withStatus(String newStatus) {
        return new Order(id, newStatus, total);
    }
}

Order pending = new Order("ORD-42", "PENDING", new BigDecimal("120.00"));
Order paid = pending.withStatus("PAID");
```

`pending` keeps the `PENDING` status; `paid` is another value carrying the `PAID` status. No step silently mutates data held by another subscriber.

A `record` creates final fields and provides accessors, `equals`, `hashCode`, and `toString`, but its immutability is shallow. If a field references a `List`, `Map`, or another mutable object, the inner contents can still be modified. Copy mutable data on object creation and expose only unmodifiable structures:

```java
record OrderSnapshot(String id, List<String> itemIds) {
    OrderSnapshot {
        itemIds = List.copyOf(itemIds);
    }
}
```

`List.copyOf` creates a list that cannot be modified through the returned reference. If elements inside the list are also mutable, ensure they are immutable or deep-copied according to the domain requirements.

## 3. Referential transparency enables equational reasoning

An expression has *referential transparency* if it can be replaced with its resulting value without changing the program's behavior. Pure functions over immutable data usually exhibit this property.

For example:

```java
BigDecimal total = discountedPrice(new BigDecimal("100"), new BigDecimal("0.1"));
```

Because the inputs are fixed and the function is pure, you can reason that the expression is equivalent to the value `90`. Reading the code does not require considering hidden state or call timing.

In a reactive pipeline, this makes each transformation easier to understand:

```java
Mono<OrderView> view = orderRepository.findById(orderId)
    .map(order -> order.withStatus("REVIEWED"))
    .map(orderMapper::toView);
```

If `withStatus` and `toView` are pure functions, each step simply transforms the value it receives. They do not mutate the source object and do not depend on external state. When verifying the result, you can call those functions directly in unit tests without initializing Reactor or mocking a database.

Purity is not synonymous with laziness or asynchronicity. A pure function can execute eagerly, and a lazy publisher can still perform side effects upon subscription. These are two distinct dimensions: purity concerns input/output relationships and side effects; laziness concerns execution timing.

## 4. map and filter are suitable places for pure transformations

`map` transforms each payload. `filter` decides whether to keep or drop an element based on a predicate. When the passed functions are pure, the pipeline's intent is easy to read and the outcome does not depend on thread execution order:

```java
Flux<OrderView> visibleOrders = orderRepository.findAll()
    .filter(Order::isVisible)
    .map(orderMapper::toView);
```

Here, `isVisible` and `toView` should only read data and return a result. If the mapper mutates the original object, another subscriber might receive altered data. If the predicate reads a mutable configuration variable, the same element might be kept or dropped depending on evaluation timing.

When configuration needs to change, pass the configuration values explicitly as inputs or create an immutable snapshot for the processing run:

```java
record VisibilityPolicy(Set<String> allowedStatuses) {
    VisibilityPolicy {
        allowedStatuses = Set.copyOf(allowedStatuses);
    }

    boolean allows(Order order) {
        return allowedStatuses.contains(order.status());
    }
}

VisibilityPolicy policy = new VisibilityPolicy(Set.of("PAID", "SHIPPED"));

Flux<Order> visible = orders.filter(policy::allows);
```

A pipeline using a policy snapshot can be tested and reasoned about independently. If you want to update the policy, create a new policy and clearly determine which subscription uses which version.

## 5. Side effects belong at intentional boundaries

Real applications still need to read databases, send notifications, write logs, or update external systems. The goal is not to eliminate all side effects, but to place them at clearly recognizable boundaries so that the data transformations in between remain pure.

For example, a service can read data, transform it purely, and then write the result:

```java
Mono<OrderView> updateOrder(String orderId) {
    return orderRepository.findById(orderId)
        .map(order -> order.withStatus("REVIEWED"))
        .flatMap(orderRepository::save)
        .map(orderMapper::toView);
}
```

The first `map` creates a new value. `flatMap` chains the asynchronous save operation. The final mapper builds the view. The database save side effect is represented by a dedicated publisher, and its errors propagate to the caller.

Hooks such as `doOnNext`, `doOnSuccess`, and `doOnError` are appropriate for observability such as logging or metrics:

```java
Mono<Order> order = orderRepository.findById(orderId)
    .doOnNext(value -> metrics.recordOrderRead(value.id()))
    .doOnError(error -> log.warn("Failed to load order {}", orderId, error));
```

`doOn...` hooks are still places where side effects happen. Use them for lightweight observation, not to hide an asynchronous business workflow that needs to be awaited. If you need to send a notification and complete only after it finishes sending, compose its publisher using `flatMap` or `then`; do not call `subscribe()` inside a hook.

## 6. Immutable data makes concurrency safer

Reactive pipelines can run branches across multiple threads, especially when using `flatMap`, `publishOn`, or asynchronous sources. If multiple branches mutate a single mutable object, the result can depend on scheduling:

```java
// Risk: multiple branches mutate a single shared object.
AtomicOrder shared = new AtomicOrder(orderId);

Flux<Update> updates = updateSources.flatMap(source ->
    source.load().doOnNext(shared::apply)
);
```

`AtomicOrder` may need locks or synchronization to protect its state. Even without a data race, the order in which updates are applied can still be non-deterministic.

An alternative is for each branch to produce a new value and combine the results afterward:

```java
Flux<OrderUpdate> updates = updateSources.flatMap(source ->
    source.load().map(OrderUpdate::from)
);
```

Each branch only creates an immutable `OrderUpdate`. The aggregation layer decides how to combine them, such as sorting by sequence number and applying them into a new snapshot. Merging state becomes an explicit transformation rather than a series of competing mutations.

Note: immutability reduces the need for locking when sharing data for reads, but it does not automatically resolve business conflicts. Two updates modifying the same field still require precedence rules, versioning, or optimistic locking. Immutability makes conflicts visible so they can be handled at an intentional aggregation step.

## 7. scan and reduce with an immutable accumulator

`scan` emits accumulated states after each element; `reduce` emits only the final state when the source completes. When the accumulator creates a new state instead of mutating the old one, state transitions can be inspected step by step:

```java
record CartState(List<CartItem> items, BigDecimal total) {
    CartState {
        items = List.copyOf(items);
    }

    CartState add(CartItem item) {
        List<CartItem> nextItems = new ArrayList<>(items);
        nextItems.add(item);
        return new CartState(
            nextItems,
            total.add(item.price().multiply(BigDecimal.valueOf(item.quantity())))
        );
    }
}

CartState initial = new CartState(List.of(), BigDecimal.ZERO);

Flux<CartState> states = cartEvents
    .scan(initial, CartState::add);
```

Each `CartState` is a new snapshot. A subscriber can retain a previous snapshot without worrying that it will be mutated when the next event arrives. With `reduce`, the final state can be computed:

```java
Mono<CartState> finalState = cartEvents
    .reduce(initial, CartState::add);
```

The accumulator should be pure and must not mutate `initial` or a previous accumulator. If you mutate a shared `ArrayList` inside the accumulator, the snapshots emitted by `scan` may all reference the same mutating list, defeating the purpose of emitting state over time.

## 8. Do not confuse immutable state with state that never changes

A stateful application still needs to update state. Immutability only requires that each version of state is not modified after creation. A new state is derived from the old state and the new event:

```java
record AccountState(BigDecimal balance, long version) {
    AccountState apply(Deposit deposit) {
        return new AccountState(
            balance.add(deposit.amount()),
            version + 1
        );
    }
}
```

An event stream can be folded over state:

```java
Mono<AccountState> currentState = deposits
    .reduce(initialState, AccountState::apply);
```

What requires attention is event ordering. If a source can emit concurrently or merge from multiple partitions, the arrival order downstream may differ from business order. When ordering affects the outcome, use a sequence number, a well-defined timestamp rule, or a partition key to ensure events for the same aggregate are processed in order.

Do not store the new state into a global variable from inside `map` or `scan`. Return the new state in the publisher and let a state-owning boundary decide how to publish the new snapshot. For multiple subscribers, use a store or sink designed to manage updates and synchronization; do not turn every operator into a place that mutates shared state.

## 9. Clock, random, and configuration must be passed as inputs

A function that attaches a timestamp via `Instant.now()` or generates a random code directly is no longer pure because its output varies with the environment and time. For testability and reasoning, pass the time source or value generator as a dependency:

```java
static OrderSnapshot markReviewed(OrderSnapshot order, Instant reviewedAt) {
    return new OrderSnapshot(order.id(), order.items(), reviewedAt);
}

Mono<OrderSnapshot> review(OrderSnapshot order, Clock clock) {
    return Mono.fromSupplier(() -> markReviewed(order, clock.instant()));
}
```

`markReviewed` is pure because `reviewedAt` is an explicit input. Reading the clock sits at the boundary and can be replaced with `Clock.fixed(...)` in tests. The same approach applies to random generators, configuration, and user context: capture the values at the boundary and pass the required snapshot into the transformation function.

Passing dependencies as inputs does not make every dependency immutable data. It clarifies where values are obtained and lets tests substitute deterministic implementations. If a dependency holds internal state, its thread safety and lifecycle must be managed separately.

## 10. Testing pure functions and reactive pipelines

Pure functions can be tested with ordinary unit tests, without running a scheduler or a mocking framework:

```java
@Test
void withStatusCreatesNewOrderWithoutChangingOriginal() {
    Order original = new Order("ORD-42", "PENDING", new BigDecimal("120.00"));

    Order updated = original.withStatus("PAID");

    assertEquals("PENDING", original.status());
    assertEquals("PAID", updated.status());
    assertNotSame(original, updated);
}
```

For pipelines, `StepVerifier` verifies the signal sequence and produced values:

```java
StepVerifier.create(
        Flux.just(
            new Order("A", "PENDING", BigDecimal.TEN),
            new Order("B", "PAID", BigDecimal.ONE)
        )
        .filter(order -> order.status().equals("PAID"))
        .map(order -> order.withStatus("REVIEWED"))
    )
    .assertNext(order -> {
        assertEquals("B", order.id());
        assertEquals("REVIEWED", order.status());
    })
    .verifyComplete();
```

When testing state accumulation, check both the previous and next snapshots to verify that the accumulator does not mutate prior state. When testing asynchronous branches, use simulated publishers or `TestPublisher` to control emission timing and errors. Avoid relying on system time or non-deterministic thread scheduling unless that is what is being tested.

## 11. Signs of a pipeline that is hard to reason about

A pipeline is often hard to read or error-prone when it exhibits the following signs:

- `map` or `filter` mutates input objects instead of creating new values.
- Callbacks modify variables outside the pipeline or a shared collection.
- Results depend on `Instant.now()`, randomness, or global configuration read in multiple places.
- Multiple `flatMap` branches update the same mutable state.
- `doOnNext` contains business logic or calls `subscribe()` for another piece of work.
- A `scan`/`reduce` accumulator reuses a mutable object, causing past snapshots to mutate along with it.

When encountering these cases, identify which component owns the side effect, pass dependencies as explicit inputs, create immutable snapshots, and compose the I/O operation's publisher at the appropriate boundary. If state truly requires shared updates, consolidate state ownership into a single component with a clear synchronization and update-ordering contract.

## 12. Applying this to reactive pipeline design

In a reactive Java pipeline, try to keep most processing steps as pure functions over immutable data: `map` to transform, `filter` to select elements, and `scan` or `reduce` to compute new state. Place I/O and side effects at observable boundaries, returning publishers so the caller manages subscription, errors, and cancellation. When shared state is required, emit immutable versions and clearly define which component is responsible for publishing the next version.

Pure functions make it clear what a step returns from its input. Immutable data guarantees that an emitted value will not be silently altered afterward. Combining these two properties reduces reliance on thread ordering and hidden state, making asynchronous processing chains easier to test, debug, and scale in Project Reactor and the Reactive Streams ecosystem.
