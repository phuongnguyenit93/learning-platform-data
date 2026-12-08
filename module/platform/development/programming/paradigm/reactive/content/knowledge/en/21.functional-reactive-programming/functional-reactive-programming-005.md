# Concurrent Reads of Dependent Values and Intermediate Update Glitches

In Functional Reactive Programming (FRP), a value can be viewed as the result of time-varying inputs. For example, a dashboard needs user profile information, access permissions, and display settings; a quote depends on product price and discount rate; an order's state depends on multiple event sources.

When values come from multiple Publishers, an application must combine them to produce a new result. Project Reactor provides operators such as `Mono.zip` and `Flux.combineLatest` for this purpose. However, how they are combined directly affects result consistency. A pipeline can emit an intermediate state computed from one new value and one old value, even though each individual source emits valid data.

This lesson distinguishes concurrently reading independent sources from combining continuously changing streams, explains why intermediate updates appear, and shows how to maintain consistency when multiple values belong to the same business change.

The types `UserProfile`, `Permission`, `Dashboard`, `Price`, `Discount`, `Quote`, and the clients in the examples are illustrative domain types defined by the application.

## 1. Combining Independent Sources with Mono.zip

A common scenario is loading multiple independent pieces of data once to create an aggregated result. For example, a dashboard needs a user profile and a permission set. Since the two requests do not depend on each other's results, they can be subscribed to concurrently:

~~~java
record Dashboard(UserProfile profile, Set<Permission> permissions) {}

Mono<Dashboard> dashboard =
    Mono.zip(
        userClient.loadProfile(userId),
        permissionClient.loadPermissions(userId),
        Dashboard::new
    );
~~~

`Mono.zip` subscribes to the source Monos and waits for each source to emit one value. Once all values are available, the combinator creates a `Dashboard`. With reactive clients such as WebClient or R2DBC, each request typically begins upon subscription and can proceed asynchronously in parallel; the pipeline does not need to wait for the first request to finish before starting the second.

The fact that zip subscribes to sources does not mean Reactor automatically creates a separate thread for each source. If a source makes a blocking call, it can block the subscribing thread before the next source is subscribed. Offload each blocking call to an appropriate scheduler:

~~~java
import java.util.Set;
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

Mono<UserProfile> profile = Mono.fromCallable(
        () -> legacyUserClient.loadProfile(userId)
    )
    .subscribeOn(Schedulers.boundedElastic());

Mono<Set<Permission>> permissions = Mono.fromCallable(
        () -> legacyPermissionClient.loadPermissions(userId)
    )
    .subscribeOn(Schedulers.boundedElastic());

Mono<Dashboard> dashboard = Mono.zip(profile, permissions, Dashboard::new);
~~~

With non-blocking reactive APIs, adding a scheduler just for zip is usually unnecessary. Choose schedulers based on source and workload characteristics, not as a mechanism for creating data consistency.

The combinator function should be pure: it accepts input values and produces a result without performing additional I/O or mutating shared state. This makes outcomes predictable and easy to test.

If the second source needs the result of the first source, the two sources are not independent and should not be joined with zip just to express a dependency. Use `flatMap`:

~~~java
Mono<OrderDetails> details =
    orderClient.loadOrder(orderId)
        .flatMap(order ->
            customerClient.loadCustomer(order.customerId())
                .map(customer -> new OrderDetails(order, customer))
        );
~~~

Here, the request to load the customer can only be constructed after obtaining customerId from the order. `flatMap` properly expresses that sequential dependency.

### Concurrent reads do not imply a transactional snapshot

Even if two Monos are subscribed to concurrently, that does not guarantee they read the same data version in the database. For example, the user profile might be read before a permission-update transaction commits, while the permission list is read after the transaction. The zipped result is then valid per source, yet not necessarily a consistent snapshot.

If business rules require all values to belong to the same snapshot, this must be guaranteed at the data layer: use a single combined query, a transaction with appropriate isolation, a shared snapshot/version, or an API returning the full state in one response. `Mono.zip` only combines results; it does not create a distributed transaction across sources.

## 2. Combining Continuously Changing Values with Flux.combineLatest

For sources emitting continuous updates, a single read is insufficient. For example, product price and discount rate both change over time. Whenever either source emits a new value, the application wants to recompute the quote based on the latest values of both sources.

`Flux.combineLatest` stores the latest value from each source. Once all sources have emitted at least one value, whenever a source emits a new update, the operator combines that new value with the most recent values from the remaining sources.

~~~java
record Price(BigDecimal amount) {}
record Discount(BigDecimal rate) {}
record Quote(BigDecimal finalAmount) {}

Flux<Quote> quotes = Flux.combineLatest(
    priceUpdates,
    discountUpdates,
    (price, discount) -> new Quote(
        price.amount().multiply(BigDecimal.ONE.subtract(discount.rate()))
    )
);
~~~

Suppose the initial price is 100 and the discount rate is 10%, yielding a quote of 90. When the price changes to 120, `combineLatest` immediately recomputes using the new price and the latest discount. When the discount subsequently changes to 15%, the operator recomputes the quote with the new discount.

Key characteristics:

- The operator requires at least one initial value from each source before it can produce a result.
- Once initial values are present, each update emitted by any source can produce a new result.
- Values from sources that did not emit an update are retained as the latest values for subsequent combinations.
- The operator does not require sources to emit at the same rate or the same number of elements.

This behavior suits independent state values, such as the latest temperature and the latest alert threshold. It is also the reason intermediate states appear when multiple sources actually describe parts of the same business change.

## 3. Intermediate Update Glitches

A glitch occurs when a pipeline emits a result computed from a combination of values that is inconsistent from a business perspective. This phenomenon commonly appears when a single logical change requires updating multiple separate sources, yet the sources emit at different times.

Suppose a transaction updates both product price and discount rate simultaneously:

- Pre-transaction state: price 100, discount 10%.
- Post-transaction state: price 120, discount 15%.

The application publishes price and discount on two independent Publishers. When price emits the new version first, `combineLatest` may compute a quote using price 120 and the old discount 10%. Then, when discount emits its new version, it recomputes using 120 and 15%.

~~~mermaid
sequenceDiagram
    participant P as Price Publisher
    participant D as Discount Publisher
    participant C as combineLatest
    participant U as Downstream

    P->>C: price = 100
    D->>C: discount = 10%
    C->>U: quote = 90
    Note over P,D: One transaction updates both values
    P->>C: price = 120
    C->>U: quote = 108 (intermediate state)
    D->>C: discount = 15%
    C->>U: quote = 102 (final state)
~~~

The quote of 108 is neither the pre-transaction nor the post-transaction result. It is the result of mixing two different versions. If downstream displays it immediately, sends a notification, or writes it to another system, the intermediate state can be mistaken for a valid business outcome.

This is not a calculation bug in `combineLatest`. The operator fulfills its contract: whenever a source changes, it combines the new value with the latest known values from the other sources. It does not know that the two updates belong to the same transaction and should be published atomically.

## 4. Simulating a Glitch with TestPublisher

Separate update timing can be reproduced deterministically using `TestPublisher`:

~~~java
import java.math.BigDecimal;
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;
import reactor.test.publisher.TestPublisher;

record Versioned<T>(long revision, T value) {}
record QuoteCandidate(long priceRevision, long discountRevision,
                      BigDecimal price, BigDecimal discount) {}

@Test
void combineLatestCoThePhatTrangThaiTrungGian() {
    TestPublisher<Versioned<BigDecimal>> prices = TestPublisher.create();
    TestPublisher<Versioned<BigDecimal>> discounts = TestPublisher.create();

    Flux<QuoteCandidate> candidates = Flux.combineLatest(
        prices.flux(),
        discounts.flux(),
        (price, discount) -> new QuoteCandidate(
            price.revision(),
            discount.revision(),
            price.value(),
            discount.value()
        )
    );

    StepVerifier.create(candidates)
        .then(() -> {
            prices.next(new Versioned<>(1, new BigDecimal("100")));
            discounts.next(new Versioned<>(1, new BigDecimal("0.10")));
        })
        .expectNextMatches(candidate ->
            candidate.priceRevision() == 1
                && candidate.discountRevision() == 1
        )
        .then(() -> prices.next(
            new Versioned<>(2, new BigDecimal("120"))
        ))
        .expectNextMatches(candidate ->
            candidate.priceRevision() == 2
                && candidate.discountRevision() == 1
        )
        .then(() -> discounts.next(
            new Versioned<>(2, new BigDecimal("0.15"))
        ))
        .expectNextMatches(candidate ->
            candidate.priceRevision() == 2
                && candidate.discountRevision() == 2
        )
        .thenCancel()
        .verify();
}
~~~

The test shows that the price update produces a candidate carrying price revision 2 and discount revision 1. Only when the discount moves to revision 2 does the next candidate have matching revisions.

Revisions help detect mixed-version states. They do not automatically prevent glitches; the application must decide which candidates are allowed to proceed.

## 5. Using Versions to Emit Only Consistent Combinations

If each source emits a value for every business revision, combinations with matching revisions can be filtered:

~~~java
record VersionedValue<T>(long revision, T value) {}
record ConsistentQuote(long revision, BigDecimal amount) {}

Flux<ConsistentQuote> consistentQuotes = Flux.combineLatest(
        priceVersions,
        discountVersions,
        (price, discount) -> {
            if (price.revision() != discount.revision()) {
                return Optional.<ConsistentQuote>empty();
            }

            BigDecimal amount = price.value().multiply(
                BigDecimal.ONE.subtract(discount.value())
            );

            return Optional.of(
                new ConsistentQuote(price.revision(), amount)
            );
        }
    )
    .filter(Optional::isPresent)
    .map(candidate -> candidate.orElseThrow());
~~~

When price moves to revision 2 while discount is still at revision 1, the candidate is filtered out. Once discount emits revision 2, the new combination is emitted.

This approach only works when all sources emit a value with a matching revision for every logical update. If the discount does not change in the new transaction and therefore does not emit a new revision, the filter may drop every candidate until both sources share the same revision. In that case, emit a snapshot with a shared revision or use a unified update model.

Versions must also be generated from the same business boundary. If each service increments revisions independently, two equal revision numbers do not prove the data belongs to the same snapshot. A transaction ID, shared sequence, or aggregate version can be used.

## 6. Prefer a Single Snapshot Stream for Atomic Changes

If multiple fields must change as a single business unit, the clearest approach is to emit an immutable snapshot containing all related fields.

~~~java
record PricingSnapshot(
    long revision,
    BigDecimal unitPrice,
    BigDecimal discountRate
) {}

Flux<Quote> quotes = pricingSnapshots
    .map(snapshot -> new Quote(
        snapshot.unitPrice().multiply(
            BigDecimal.ONE.subtract(snapshot.discountRate())
        )
    ));
~~~

One `PricingSnapshot` element contains both the price and discount of the same revision. When a new transaction occurs, the source emits a new snapshot; downstream computes once from that consistent set of values.

This model avoids having downstream observe the first half of a multi-field update. It also makes logging, replay, and testing easier because each element represents a complete state.

If the original data source only emits individual changes, group them at the transaction boundary before emitting a snapshot. For example, the domain layer can process all changes of a transaction, update the aggregate in one step, and emit a `PricingSnapshot`. Simply chaining `scan` over discrete events does not automatically solve glitches: if a transaction emits two separate events, `scan` can still emit the state after the first event and then the state after the second event.

## 7. When to Use zip Instead of combineLatest?

Both `zip` and `combineLatest` combine multiple Publishers, but their meanings differ:

| Criterion | `zip` | `combineLatest` |
|---|---|---|
| Pairing method | Pairs 1st with 1st, 2nd with 2nd... | Pairs each update with the latest values of the remaining sources |
| Requires initial value from each source? | Needs a corresponding element from each source to form the next tuple | Needs at least one value from every source to produce the first result |
| Sources emitting at different speeds | Faster values may have to wait in a queue to pair by position | Latest value is replaced; other sources do not need to emit the same count |
| Appropriate use | Pairing elements related by position or turn | Deriving state from independent current values |
| Risk | Mispairing if the n-th position across sources does not represent the same business item; queues may grow | Emitting mixed-version state if sources update in the same transaction non-atomically |

For example, two result streams from the same ordered list of tasks can be paired with `zip` if the n-th element truly belongs to the same task. Two streams for current temperature and alert threshold typically fit `combineLatest`, because each change needs the latest value from the other stream.

Do not use `zip` as a workaround for glitches if the update streams do not share the same cadence. If price emits five times while discount emits once, `zip` pairs only one pair and waits for the next discount; remaining values may pile up waiting. More importantly, positional pairing does not prove two values belong to the same transaction.

## 8. Error Handling When Combining Multiple Sources

With `Mono.zip`, if one source emits an error, the combination defaults to terminating with an error and canceling remaining active sources. If one source completes empty before emitting a value, the zip result may also complete empty because a complete tuple cannot be formed.

~~~java
Mono<Dashboard> dashboard = Mono.zip(
        userClient.loadProfile(userId),
        permissionClient.loadPermissions(userId),
        Dashboard::new
    )
    .onErrorMap(error ->
        new DashboardLoadException("Unable to load dashboard data", error)
    );
~~~

If you need to wait for the other sources to finish before emitting the error, `Mono.zipDelayError` can be used:

~~~java
Mono<Dashboard> dashboard = Mono.zipDelayError(
    userClient.loadProfile(userId),
    permissionClient.loadPermissions(userId),
    Dashboard::new
);
~~~

If a source may be empty while business rules define a default value, handle it explicitly before zipping:

~~~java
Mono<Preferences> preferences =
    preferenceClient.load(userId)
        .defaultIfEmpty(Preferences.defaults());

Mono<Dashboard> dashboard = Mono.zip(
    userClient.loadProfile(userId),
    preferences,
    Dashboard::new
);
~~~

Only use a default value if the missing-data state genuinely carries that meaning. If a user profile is required to exist, convert empty into a domain error via `switchIfEmpty`.

With `Flux.combineLatest`, an error from one source causes the combined stream to terminate with an error. Errors can be recovered on individual sources before combining, but you must determine whether the fallback value represents a valid state. Using a dummy default value can cause downstream to compute and emit a seemingly valid result even though real data is missing.

For example, if the discount service fails, an explicit state such as `DiscountStatus.unavailable()` can be emitted instead of silently assuming a 0% discount rate. When values, errors, and loading states must be distinguished, represent them with a domain result type rather than plain numbers alone.

## 9. Do Not Confuse Schedulers with Atomicity

Moving each source onto its own scheduler can allow I/O requests to proceed concurrently, but it does not guarantee atomic publication of updates:

~~~java
Flux<Quote> quotes = Flux.combineLatest(
    priceUpdates.subscribeOn(Schedulers.parallel()),
    discountUpdates.subscribeOn(Schedulers.parallel()),
    this::calculateQuote
);
~~~

A scheduler determines where work executes. It does not create a transaction between two Publishers, does not synchronize versions, and does not eliminate intermediate states. In fact, having sources emit on different threads causes the observed update order to vary with execution scheduling.

If a consistent update order is needed, serialize at the aggregate boundary or emit immutable snapshots. Use schedulers only to choose appropriate execution contexts—such as offloading blocking APIs to `boundedElastic` or separating CPU-bound computations appropriately; do not rely on schedulers to guarantee data consistency.

## 10. Testing Aggregated Results and Intermediate Glitches

Tests should cover both final outcomes and intermediate states that the pipeline might emit along the way.

Testing `Mono.zip`:

~~~java
import java.util.Set;
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

@Test
void zipKetHopHaiKetQuaDocLap() {
    Mono<Dashboard> result = Mono.zip(
        Mono.just(new UserProfile("u-1")),
        Mono.just(Set.of(Permission.READ)),
        Dashboard::new
    );

    StepVerifier.create(result)
        .expectNextMatches(dashboard ->
            dashboard.profile().id().equals("u-1")
                && dashboard.permissions().contains(Permission.READ)
        )
        .verifyComplete();
}
~~~

Testing `combineLatest` shows that each source update produces a new result:

~~~java
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

@Test
void combineLatestTinhLaiKhiMotNguonThayDoi() {
    Flux<String> result = Flux.combineLatest(
        Flux.just("A", "B"),
        Flux.just("1", "2"),
        (left, right) -> left + right
    );

    StepVerifier.create(result)
        .expectNext("B1", "B2")
        .verifyComplete();
}
~~~

The first source synchronously emits A and then B before the second source emits 1 and 2. When the second source begins emitting, the latest value of the first source is B; therefore the result is B1 and then B2. This clearly illustrates that `combineLatest` retains the latest value rather than pairing by position.

Tests for revision policies should verify that candidates with mismatched revisions are dropped while candidates with matching revisions are emitted. You should also test cases where one source does not emit a new revision, completes empty, or emits an error, verifying that the pipeline does not produce bogus state.

The test suite should include:

- Independent Monos all have values and form the expected aggregate.
- One Mono failing causes the zip result to fail according to the chosen policy.
- An empty Mono is handled as a default or domain error.
- `combineLatest` does not emit before every source has an initial value.
- Each subsequent update combines with the latest values of the remaining sources.
- Candidates with differing versions do not reach downstream if the policy requires matching revisions.
- Atomic snapshots produce only one result per business transaction.
- Downstream cancellation is propagated to active sources.

## 11. Rules for Choosing a Combination Model

Before combining multiple Publishers, identify the relationship among the data:

| Relationship Between Sources | Organization Pattern |
|---|---|
| Independent reads, each source returns one result | `Mono.zip` |
| Value depends on the result of a prior source | `flatMap` |
| Multiple states change independently, latest values needed | `Flux.combineLatest` |
| Elements at the same position represent the same turn | `zip` |
| Multiple fields must update atomically in one business operation | One Publisher emitting a composite snapshot |
| Multiple sources share a version and every source emits every revision | `combineLatest` paired with revision check |

When using `combineLatest`, ask whether every combination of latest values is a valid business state. If the answer is no, establish a transaction boundary, snapshot, or shared version before emitting results. Do not arbitrarily filter or delay downstream without defining a clear policy when part of an update is missing.

Combining Publishers is how values are built from multiple changing sources. `Mono.zip` fits independent single results; `Flux.combineLatest` fits continuous state constructed from latest values. Intermediate update glitches appear when a single logical change is split into multiple independent emissions. Designing immutable snapshots, shared versions, and clear error policies helps FRP pipelines produce consistent, testable, and reliable outcomes in reactive Java applications.
