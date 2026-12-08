# Application Design

## Keep Business Logic Easy to Test with Pure Functions

In a reactive application, data passes through many operators before producing a result or performing an external action. If every step simultaneously calculates business rules, reads from the database, writes logs, checks the system clock, and mutates shared state, the pipeline becomes hard to test and unpredictable under retries, multiple subscriptions, or cancellation.

An effective design approach is to keep business decisions inside **pure functions**, and let reactive components orchestrate I/O and task lifecycles. A pure function takes explicit inputs, returns a deterministic result, and does not modify external state. As a result, we can test business logic directly with JUnit without starting Reactor, mocking a database, or waiting on schedulers.

In the REACTIVE_PROGRAMMING module, this organization keeps **Mono** and **Flux** pipelines focused on coordinating asynchronous tasks. Operators such as `map` can apply pure business rules; `flatMap` chains operations that return a `Publisher`; I/O boundaries handle reading, writing, and managing errors from external systems.

### 1. What is a pure function?

A pure function has two main characteristics:

1. Given the same inputs, the function always returns the same result.
2. Calling the function produces no observable side effects outside the function.

Example:

~~~java
static BigDecimal lineTotal(int quantity, BigDecimal unitPrice) {
    return unitPrice.multiply(BigDecimal.valueOf(quantity));
}
~~~

The function above only computes from two parameters and returns a new value. It does not access the database, read the clock, modify global variables, or write data externally.

Conversely, the following function is impure:

~~~java
static BigDecimal calculateTotal(Order order) {
    BigDecimal rate = exchangeRateClient.currentRate();
    auditLog.write("Calculating order " + order.id());
    return order.total().multiply(rate);
}
~~~

The result depends on the exchange rate at call time, and the function also writes a log entry. The same `Order` can produce different results, and calling the function alters external systems. It is difficult to test the calculation without faking the client and logger.

A pure function does not have to be short or avoid loops. A complex computation can still be pure if all required data is passed in and no side effects occur.

### 2. Separate business decisions from external effects

A component can be structured using the **functional core, imperative shell** pattern:

~~~text
       HTTP / Message / Scheduler
                  |
                  v
          Reactive orchestration
          read data, coordinate I/O
                  |
                  v
            Pure business logic
         decisions and calculations
                  |
                  v
          Reactive orchestration
          write results, emit events
                  |
                  v
       Database / HTTP / Broker
~~~

The business core receives data and returns a decision. The reactive orchestration layer is responsible for fetching the necessary data, calling pure functions, and then executing side effects if the decision requires them. This boundary makes it clear which parts can be tested independently and which parts must be tested with dependencies.

| Responsibility | Appropriate Place | Example |
| --- | --- | --- |
| Calculate prices, discounts, taxes | Pure function | `calculateQuote(order, policy)` |
| Check business conditions | Pure function | `isEligible(customer, offer)` |
| Choose the next state | Pure function | `decideNextState(current, event)` |
| Read orders | Reactive adapter | `orderRepository.findById(id)` |
| Write orders | Reactive adapter | `orderRepository.save(order)` |
| Call payment service | Reactive adapter | `paymentClient.authorize(command)` |
| Orchestrate async tasks | Reactive service | `flatMap`, `zip`, `then` |

Not every line of code needs to become a pure function. The goal is to isolate critical business rules from dependencies tied to time, state, or I/O.

### 3. Example: calculating a quote with a pure function

Suppose an application needs to calculate a quote based on order lines and customer tier. We model the data using immutable types:

~~~java
import java.math.BigDecimal;
import java.util.List;

enum CustomerTier {
    STANDARD,
    GOLD
}

record OrderLine(
    String sku,
    int quantity,
    BigDecimal unitPrice
) {}

record Quote(
    BigDecimal subtotal,
    BigDecimal discount,
    BigDecimal total
) {}

sealed interface QuoteResult
    permits AcceptedQuote, RejectedQuote {}

record AcceptedQuote(Quote quote) implements QuoteResult {}

record RejectedQuote(String reason) implements QuoteResult {}

record Order(
    String id,
    List<OrderLine> lines,
    CustomerTier customerTier
) {
    Order {
        lines = List.copyOf(lines);
    }
}
~~~

The quote calculation rule receives all required data via parameters:

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.List;

final class Pricing {
    private Pricing() {}

    static QuoteResult calculateQuote(
        List<OrderLine> lines,
        CustomerTier tier
    ) {
        if (lines == null || lines.isEmpty()) {
            return new RejectedQuote("Order has no items");
        }

        if (tier == null) {
            return new RejectedQuote("Missing customer tier");
        }

        boolean invalidLine = lines.stream().anyMatch(line ->
            line == null
                || line.quantity() <= 0
                || line.unitPrice() == null
                || line.unitPrice().signum() < 0
        );

        if (invalidLine) {
            return new RejectedQuote("Invalid order line");
        }

        BigDecimal subtotal = lines.stream()
            .map(line -> line.unitPrice()
                .multiply(BigDecimal.valueOf(line.quantity())))
            .reduce(BigDecimal.ZERO, BigDecimal::add)
            .setScale(2, RoundingMode.HALF_UP);

        BigDecimal rate = switch (tier) {
            case STANDARD -> new BigDecimal("0.00");
            case GOLD -> new BigDecimal("0.10");
        };

        BigDecimal discount = subtotal.multiply(rate)
            .setScale(2, RoundingMode.HALF_UP);
        BigDecimal total = subtotal.subtract(discount)
            .setScale(2, RoundingMode.HALF_UP);

        return new AcceptedQuote(
            new Quote(subtotal, discount, total)
        );
    }
}
~~~

The `calculateQuote` function accesses no external services and does not mutate the input list. Given the same order lines and customer tier, it always returns the same `QuoteResult`. Invalid cases are represented as `RejectedQuote`, so the caller can handle them as a business outcome.

The example uses `BigDecimal` to avoid binary floating-point rounding errors common with `double` for money. Scale and rounding rules in the example are illustrative policies; real applications should pass currency, tax, and rounding rules via an explicit policy.

If receiving a list that might be mutated elsewhere, create an immutable copy at the model boundary or upon receiving the data. A pure function does not mutate its inputs, but another thread modifying the list while the function reads it can still make results unstable.

### 4. Test pure functions directly

Because the function does not depend on Reactor or external systems, it can be tested with plain JUnit:

~~~java
import java.math.BigDecimal;
import java.util.List;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertInstanceOf;

class PricingTest {
    @Test
    void appliesGoldDiscount() {
        List<OrderLine> lines = List.of(
            new OrderLine("BOOK", 2, new BigDecimal("20.00"))
        );

        QuoteResult result =
            Pricing.calculateQuote(lines, CustomerTier.GOLD);

        AcceptedQuote accepted =
            assertInstanceOf(AcceptedQuote.class, result);

        assertEquals(
            new Quote(
                new BigDecimal("40.00"),
                new BigDecimal("4.00"),
                new BigDecimal("36.00")
            ),
            accepted.quote()
        );
    }

    @Test
    void rejectsEmptyOrder() {
        QuoteResult result =
            Pricing.calculateQuote(List.of(), CustomerTier.STANDARD);

        assertEquals(
            new RejectedQuote("Order has no items"),
            result
        );
    }
}
~~~

Tests do not need to mock repositories, start schedulers, or call `StepVerifier`. Each test simply specifies inputs and expected outputs. When discount rules change, tests pinpoint the exact calculation or edge case affected.

Edge cases such as zero quantity, negative price, empty list, maximum discount caps, and rounding rules should also be covered. Pure functions make these cases fast and consistently repeatable.

### 5. Combine pure functions in Mono and Flux

When data is already inside a `Publisher`, use `map` to apply synchronous, pure transformations:

~~~java
import reactor.core.publisher.Mono;

Mono<QuoteResult> previewQuote(String orderId) {
    return orderRepository.findById(orderId)
        .switchIfEmpty(
            Mono.error(new OrderNotFoundException(orderId))
        )
        .map(order ->
            Pricing.calculateQuote(order.lines(), order.customerTier())
        );
}
~~~

`findById` is an I/O effect and returns `Mono<Order>`. `map` receives the retrieved `Order` and calls the pure quote calculation function. There is no need to create a side subscription or block to extract the `Order` from the `Mono`.

With multiple orders, the same pure rule can be applied to each element:

~~~java
import reactor.core.publisher.Flux;

Flux<QuoteResult> previews =
    orderRepository.findAll()
        .map(order ->
            Pricing.calculateQuote(
                order.lines(),
                order.customerTier()
            )
        );
~~~

The pure function can be called each time an element passes through `map`. If a cold source is subscribed to multiple times, the calculation may also run multiple times; because it has no side effects, recomputation does not alter the system.

### 6. Use flatMap for asynchronous effects

`map` is suitable when a function returns a synchronous value. When the next step returns a `Publisher`, use `flatMap` to chain the pipeline:

~~~java
import reactor.core.publisher.Mono;

Mono<Quote> createQuote(String orderId) {
    return previewQuote(orderId)
        .flatMap(result -> {
            if (result instanceof AcceptedQuote accepted) {
                return quoteRepository.save(accepted.quote());
            }

            RejectedQuote rejected = (RejectedQuote) result;
            return Mono.error(
                new QuoteRejectedException(rejected.reason())
            );
        });
}
~~~

Here, the pricing function remains pure and is called via `map`. Saving the quote is I/O, so it is represented by a `Publisher` from the repository and chained with `flatMap`. Business rejections are turned into `Mono.error` so the caller can handle them according to the service contract.

Do not place database writes inside `map` and return a regular value. Doing so hides side effects and prevents the pipeline from managing completion, errors, and cancellation of the write operation.

### 7. Pass time, exchange rates, and configuration as inputs

A function becomes impure if it reads environment-dependent data on its own, such as:

- `Instant.now()` or `LocalDate.now()`.
- Exchange rates, market prices, or configurations being updated.
- Random numbers.
- Locale, timezone, or tenant information fetched from global state.
- Mutable static variables or changing caches accessed directly by the function.

Read these values in the orchestration layer, then pass them into the decision function:

~~~java
import java.time.Instant;

record Subscription(
    Instant expiresAt,
    boolean paymentValid
) {}

enum RenewalDecision {
    RENEW,
    PAYMENT_REQUIRED,
    EXPIRED
}

static RenewalDecision decideRenewal(
    Subscription subscription,
    Instant now
) {
    if (!subscription.paymentValid()) {
        return RenewalDecision.PAYMENT_REQUIRED;
    }
    if (!subscription.expiresAt().isAfter(now)) {
        return RenewalDecision.EXPIRED;
    }
    return RenewalDecision.RENEW;
}
~~~

The orchestration layer captures the time once and passes it in:

~~~java
import reactor.core.publisher.Mono;

Mono<RenewalDecision> renewalDecision(String subscriptionId) {
    return subscriptionRepository.findById(subscriptionId)
        .map(subscription ->
            decideRenewal(subscription, clock.instant())
        );
}
~~~

In the application, `Clock` is injected into the service and can be replaced with `Clock.fixed(...)` in tests. `decideRenewal` has no knowledge of the system clock; it simply applies rules to its two input values.

For exchange rates, read the rate into an object with a version or timestamp and pass it into the calculation. This allows quote results to be reproduced later and prevents a single calculation from reading different rates midway through.

### 8. Do not put side effects in map

A common design mistake is using `map` to update state or write data:

~~~java
// Avoid: hidden side effect inside a transformation.
Mono<Order> updated =
    orderRepository.findById(orderId)
        .map(order -> {
            auditRepository.write(order.id());
            return order.markProcessed();
        });
~~~

The `auditRepository.write` call might return a `Publisher` that gets ignored. In that case, the pipeline does not wait for the audit write to complete, does not compose its errors, and cannot control its cancellation.

Chain the side effect as part of the pipeline:

~~~java
Mono<Order> updated =
    orderRepository.findById(orderId)
        .map(Order::markProcessed)
        .flatMap(order ->
            auditRepository.write(order.id())
                .thenReturn(order)
        );
~~~

In this example, `markProcessed` is a transformation that can stay pure if it returns a new `Order`. Writing the audit record is an asynchronous effect and is chained with `flatMap` and `thenReturn`. The pipeline emits the `Order` only after the audit write completes; audit errors propagate through the error channel.

`doOnNext` is suitable for lightweight observation such as metrics or logging, but should not be used to perform a mandatory business step that the pipeline must wait for. If that effect affects the outcome, represent it as a `Publisher` and compose it with operators.

### 9. Pure functions make retries more predictable

When a pipeline is retried, upstream steps may be re-executed. If a lambda in `map` performs only pure computation, re-running with the same data produces the same result. If that lambda writes to the database, sends an email, or increments a counter, retries can duplicate side effects.

~~~java
Mono<Quote> quote =
    orderRepository.findById(orderId)
        .map(order ->
            Pricing.calculateQuote(
                order.lines(),
                order.customerTier()
            )
        )
        .flatMap(this::persistAcceptedQuote)
        .retryWhen(retryPolicy);
~~~

The quote calculation can safely re-run when given the same input. However, `persistAcceptedQuote` might have already succeeded in the database while the response was lost before the pipeline received it. A retry could then send the write operation again.

For repeatable side effects, design appropriate idempotency keys, unique constraints, or deduplication mechanisms. Pure functions reduce the risk of duplicated effects in the decision layer, but they do not automatically make external operations idempotent.

### 10. Pure functions do not imply zero-cost execution

A function can be pure while still performing heavy CPU computation. Purity is about determinism and side effects; it says nothing about execution duration or the executing thread.

For short computations, `map` is usually sufficient. If a CPU-bound computation takes a long time and needs to be offloaded from the event loop, schedule that processing using `publishOn`:

~~~java
import reactor.core.publisher.Flux;
import reactor.core.scheduler.Schedulers;

Flux<Recommendation> recommendations =
    customerRepository.findActiveCustomers()
        .publishOn(Schedulers.parallel())
        .map(recommendationEngine::calculate);
~~~

`recommendationEngine.calculate` remains a pure function; `publishOn` only decides where downstream steps run. Do not use a scheduler to disguise a blocking function. If a function needs to call a database or HTTP endpoint, extract that I/O into a separate reactive dependency.

### 11. Test reactive services separately from pure functions

Pure functions should be tested directly. Reactive services need tests for coordinating sources, errors, and repositories. Example with Mockito:

~~~java
import java.math.BigDecimal;
import java.util.List;

import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

Order order = new Order(
    "order-42",
    List.of(new OrderLine(
        "BOOK", 2, new BigDecimal("20.00")
    )),
    CustomerTier.GOLD
);

OrderRepository repository = mock(OrderRepository.class);
when(repository.findById("order-42"))
    .thenReturn(Mono.just(order));

OrderQueryService service = new OrderQueryService(repository);

StepVerifier.create(service.previewQuote("order-42"))
    .expectNextMatches(result ->
        result instanceof AcceptedQuote accepted
            && accepted.quote().total()
                .compareTo(new BigDecimal("36.00")) == 0
    )
    .verifyComplete();

verify(repository).findById("order-42");
~~~

This test does not re-verify every discount calculation; that part is already covered in `PricingTest`. It verifies that the service fetches the right order and emits the computed result into the `Publisher`.

Additional tests should cover `Mono.empty()`, repository errors, and business rejection outcomes. Use `StepVerifier` to verify both emitted elements and terminal signals; do not just call `subscribe()` and assert immediately because the pipeline might not have finished executing.

### 12. Avoid shared mutable state

A pure function cannot easily stay deterministic if it reads or mutates shared state:

~~~java
// Avoid shared mutable state in business logic.
static int processedCount = 0;

static Order markProcessed(Order order) {
    processedCount++;
    return order.withProcessed(true);
}
~~~

With multiple subscriptions or schedulers, variable update ordering can vary. Tests running in parallel can also interfere with each other. Instead of incrementing a counter inside business logic, return the needed data in the result and let the observability layer update metrics at the appropriate boundary.

Prefer records, immutable collections, and value objects. If an accumulator is needed in a pipeline, use operators with clear semantics such as `reduce` or `scan`, and avoid sharing mutable accumulators across subscriptions.

~~~java
import java.math.BigDecimal;
import java.util.List;

import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

Mono<BigDecimal> total =
    Flux.fromIterable(lines)
        .map(line ->
            line.unitPrice().multiply(
                BigDecimal.valueOf(line.quantity())
            )
        )
        .reduce(BigDecimal.ZERO, BigDecimal::add);
~~~

`reduce` creates a per-subscription accumulated result. Addition is a pure function, so the result does not depend on external state.

### 13. Model business rules as explicit result types

Instead of using exceptions for every business rejection case, expected decisions can be represented with a result type such as `QuoteResult`. This helps distinguish:

- **Business rejection:** technically valid data that does not satisfy a rule, such as an empty order or ineligibility.
- **Technical error:** database unreachable, timeout, or protocol failure.

A business rejection can be a normal item emitted by the `Publisher`. A technical error is usually represented by `onError` so the calling layer can decide on retries, fallbacks, or HTTP error mapping.

Do not convert every exception into `RejectedQuote`; that can hide infrastructure failures. Nor should you throw an exception for an expected business rejection if the caller needs to handle it as a normal branch.

### 14. Questions to ask when designing a business function

Before writing a business rule, check:

1. Does the function receive all required data through its parameters?
2. Does the function read the current time, configuration, exchange rates, or global state?
3. Does the function mutate input objects, collections, or static variables?
4. Do the same inputs always produce the same output?
5. Are business rejection cases represented clearly?
6. Are side effects separated into distinct `Publisher`s?
7. If the pipeline retries or has multiple subscriptions, is the function safe to call again?
8. Is the calculation CPU-intensive enough to require scheduler coordination?

### 15. Common design mistakes

| Mistake | Consequence | Improvement |
| --- | --- | --- |
| Calling a repository inside a calculation function | Logic depends on the database and is hard to test | Pass already-fetched data into a pure function |
| Calling `Instant.now()` inside a rule | Results vary depending on test execution time | Pass `Instant` or `Clock` from outside |
| Mutating input objects | Results depend on call order and shared data | Use immutable value objects |
| Writing data inside `map` | Pipeline does not manage completion/errors of the side effect | Return a `Publisher` and chain with `flatMap` |
| Calling `subscribe()` in a service to run secondary work | Creates a detached subscription, hard to cancel | Return the `Publisher` to the caller for orchestration |
| Using static variables to accumulate results | Race conditions across subscriptions | Use `reduce`, `scan`, or immutable results |
| Retrying around non-idempotent side effects | Can write or send effects multiple times | Use idempotency keys and design retries deliberately |
| Assuming pure functions are always fast | CPU-bound work can still block the event loop | Measure cost and assign an appropriate scheduler |

### 16. Workflow for applying this in a reactive service

When building a new feature, you can follow this sequence:

1. Identify input data and business rules to apply.
2. Create immutable value objects to describe data and results.
3. Write pure functions that take all required data and return clear decisions or results.
4. Test the functions with JUnit for normal and edge cases.
5. Write the reactive service to read data using `Mono`/`Flux`.
6. Use `map` for pure synchronous computations and `flatMap` to chain I/O returning a `Publisher`.
7. Handle technical errors and business rejections under two separate contracts.
8. Test the service with `StepVerifier` and mock/fake dependencies.
9. If retries exist, identify which side effects may repeat and protect them with idempotency.
10. Measure load to decide whether CPU-bound computations need a scheduler switch.

In the REACTIVE_PROGRAMMING module, pure functions keep business rules isolated from time, databases, HTTP, and shared state. When the core returns deterministic results and the outer layer orchestrates I/O using **Mono** and **Flux**, we can test individual rules quickly, verify the reactive lifecycle separately, and predict behavior much better under retries, cancellation, or concurrent requests.
