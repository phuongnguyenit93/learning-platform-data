# Reducing State and Clarifying Dependencies

A Java checkout class looks simple: receive a cart, calculate the total, generate a receipt ID, and save the result. Yet when invoked twice in a row on the same object, the second amount includes the first amount's money. Running tests individually passes, while running the full suite fails intermittently. The team fixes it by resetting a variable at the top of the method; later, the bug reappears when two requests run concurrently.

The problem is not just a missing assignment statement. **The outcome of one execution depends on state from previous calls and hidden data sources.** Readers cannot determine behavior solely from parameters and declared dependencies.

In the **Refactoring** chapter of the `CODE_QUALITY_FUNDAMENTALS` module, code quality is viewed through **reliability, understandability, and ease of change**. An important refactoring direction is **reducing state that must be remembered, placing data in the right ownership scope, and making behavior-determining dependencies explicit**. This does not mean deleting all state: orders, inventory, user sessions, and multi-step workflows still need real state. The goal is keeping **necessary state** while eliminating **redundant or misplaced state**.

After this lesson, you will be able to:

- Distinguish input data, temporary variables, derived state, business state, and shared state.
- Spot hidden dependencies on clocks, randomness, global variables, environment, and infrastructure.
- Convert per-call state into local variables or immutable results.
- Use `record`, defensive copies, and ownership boundaries to limit unintended mutations.
- Clarify dependencies with constructors and small contracts when beneficial, without mechanical abstractions.
- Separate pure calculation from I/O while preserving needed invariants, transactions, and side effects.
- Write tests verifying repeatability, independence, errors, and multi-request impacts.
- Refactor incrementally without silently changing business contracts.

## 1. What Is "State" in Code?

**State** is information retained at a point in time that can influence subsequent behavior. In Java, it can live in local variables, object fields, `static` fields, caches, databases, queues, or external systems.

Example:

```java
final class Counter {
    private int count;

    int increment() {
        return ++count;
    }
}
```

`increment()` does not depend solely on being called. Its output depends on the prior `count`. This is intentional state if the class genuinely represents a counter.

Conversely:

```java
final class PriceCalculator {
    private long subtotal;

    long calculate(long unitPrice, int quantity) {
        subtotal += unitPrice * quantity;
        return subtotal;
    }
}
```

If the requirement is "calculate price for **one** line item", the `subtotal` field makes results depend on prior calls even though the business does not want that. That is **incidental implementation state**, not the nature of the problem.

Question when reading code: **How long does this data need to live, and who is allowed to mutate it?**

## 2. Classify State Before Refactoring

Do not delete every field simply because "stateless is better". Classify first:

| Data Category | Example | Appropriate Ownership Scope |
| --- | --- | --- |
| **Per-call input** | Cart of current request | Parameters or input objects |
| **Intermediate result** | Running `subtotalVnd` sum | Local variable inside computation |
| **Derived value** | `totalVnd = subtotal + fee` | Compute on demand or store deliberately if justified |
| **Stable configuration** | Free-shipping threshold | Constants/policy/config with matching lifecycle |
| **True domain state** | Order status, inventory count | Objects owning invariants and persistence |
| **Session or workflow state** | Current step of a workflow | State machine or session with clear lifecycle |
| **Cache** | Reused quotes | Cache component with TTL, quota, invalidation |
| **Global shared state** | `static mutable Map` | Only when truly needed; manage concurrency and lifecycle |
| **External dependency** | Database, clock, HTTP client | Interface boundary or explicit dependency |

A suspicious signal is a field written at the start of a method, read at the end of that method, yet retained until the next call. If a lifetime longer than one invocation is unnecessary, local variables are simpler and safer.

Similarly, an object holding `unitPrice`, `quantity`, and `lineTotal` in mutable state can end up holding three inconsistent values after one component updates. If `lineTotal` is always derived from the first two, avoid storing it as an independent source of truth.

## 3. Java Scenario: Request State Retained Inside a Service

Suppose a system requires:

- Customer ID and SKU must not be blank.
- Quantity must be positive and unit price in integer VND non-negative.
- Subtotal is sum of unit price times quantity, detecting `long` overflow.
- From 500,000 VND up gets free shipping; below threshold fee is 25,000 VND.
- Create a receipt with ID and timestamp, then save it to the store.

Domain types used in subsequent examples:

```java
import java.time.Instant;
import java.util.List;
import java.util.Objects;

record OrderLine(String sku, int quantity, long unitPriceVnd) {
    OrderLine {
        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException("SKU is required");
        }
        if (quantity <= 0 || unitPriceVnd < 0) {
            throw new IllegalArgumentException("Invalid line values");
        }
    }
}

record CheckoutRequest(String customerId, List<OrderLine> lines) {
    CheckoutRequest {
        if (customerId == null || customerId.isBlank()) {
            throw new IllegalArgumentException("Customer ID is required");
        }
        Objects.requireNonNull(lines, "lines");
        if (lines.isEmpty()) {
            throw new IllegalArgumentException("Cart cannot be empty");
        }
        lines = List.copyOf(lines);
    }
}

record Receipt(
        String id,
        String customerId,
        long subtotalVnd,
        long shippingFeeVnd,
        long totalVnd,
        Instant createdAt
) {}

@FunctionalInterface
interface ReceiptStore {
    void save(Receipt receipt);
}
```

`List.copyOf` produces a list unmodifiable via list APIs and rejects `null` elements. It is a **shallow copy**; here each `OrderLine` is a record holding only immutable data, so no inner mutable objects need extra protection.

### Version With Mis-Scoped State

```java
import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

final class StatefulCheckoutService {
    private final ReceiptStore store;

    private CheckoutRequest currentRequest;
    private long subtotalVnd;
    private Receipt lastReceipt;

    StatefulCheckoutService(ReceiptStore store) {
        this.store = Objects.requireNonNull(store);
    }

    Receipt checkout(CheckoutRequest request) {
        currentRequest = Objects.requireNonNull(request);

        for (OrderLine line : currentRequest.lines()) {
            long lineTotal = Math.multiplyExact(
                    line.unitPriceVnd(), line.quantity());
            subtotalVnd = Math.addExact(subtotalVnd, lineTotal);
        }

        long feeVnd = subtotalVnd >= 500_000L ? 0L : 25_000L;
        long totalVnd = Math.addExact(subtotalVnd, feeVnd);

        Receipt receipt = new Receipt(
                UUID.randomUUID().toString(),
                currentRequest.customerId(),
                subtotalVnd,
                feeVnd,
                totalVnd,
                Instant.now()
        );

        store.save(receipt);
        lastReceipt = receipt;
        return receipt;
    }
}
```

Even though the code is short, at least four points stand out:

1. `subtotalVnd` is a field and **is not reset to 0** between calls. A second checkout accumulates values from the first checkout.
2. `currentRequest` serves only the active execution yet is stored as a field. When two threads invoke concurrently, one thread can read a request another thread just assigned.
3. `lastReceipt` retains data already returned and saved. Unless a real feature uses it, this field only adds management responsibility and risks creating a second data source.
4. `UUID.randomUUID()` and `Instant.now()` are two **hidden inputs**. Callers cannot pick IDs or timestamps for deterministic tests.

Adding `subtotalVnd = 0L` at the start of `checkout` fixes sequential runs, yet **still fails to protect concurrent requests** on the same instance because the field remains shared.

### Hidden or Masked Bugs

If tests always instantiate a new object per checkout, the `subtotalVnd` accumulation bug stays hidden. If the app uses a singleton service, the same code breaks when handling multiple requests. Safety depends not just on algorithms, but also on **object lifecycles**.

Do not assume every service is always a singleton. Verify where instances are created, how they are shared, and whether mutable fields are accessed by multiple threads.

## 4. Hidden State Creates "Temporal Coupling"

A common smell is *temporal coupling*: behavior is right only when methods are called in an **implicit order**.

```java
final class PriceSession {
    private long subtotalVnd;
    private boolean initialized;

    void begin() {
        subtotalVnd = 0L;
        initialized = true;
    }

    void add(long amountVnd) {
        if (!initialized) {
            throw new IllegalStateException("Call begin first");
        }
        subtotalVnd = Math.addExact(subtotalVnd, amountVnd);
    }

    long finish() {
        if (!initialized) {
            throw new IllegalStateException("Call begin first");
        }
        return subtotalVnd;
    }
}
```

This API forces callers to remember `begin → add → finish`. For an object genuinely accumulating across multiple steps, that cycle may make sense. Yet if the problem is merely summing an existing list, it creates unnecessary state and call sequencing.

A cleaner contract:

```java
long sumAmounts(List<Long> amounts) {
    long total = 0L;
    for (long amount : amounts) {
        total = Math.addExact(total, amount);
    }
    return total;
}
```

`sumAmounts` depends on its parameter, not on whether `begin()` was called earlier. It also prevents callers from forgetting to reset the accumulator.

**Not every workflow should collapse into a single-step function.** For an asynchronous multi-stage payment flow, state may be a business requirement. In that case, model valid states and transitions explicitly rather than hiding them behind an `initialized` flag or uncontracted call sequences.

## 5. First Refactoring Step: Move Per-Call Data to Local Variables

For `StatefulCheckoutService`, the lowest-risk first change is **stopping keeping request and temporary totals on the instance**:

```java
Receipt checkout(CheckoutRequest request) {
    Objects.requireNonNull(request, "request");

    long subtotalVnd = 0L;
    for (OrderLine line : request.lines()) {
        long lineTotal = Math.multiplyExact(
                line.unitPriceVnd(), line.quantity());
        subtotalVnd = Math.addExact(subtotalVnd, lineTotal);
    }

    long feeVnd = subtotalVnd >= 500_000L ? 0L : 25_000L;
    long totalVnd = Math.addExact(subtotalVnd, feeVnd);

    Receipt receipt = new Receipt(
            UUID.randomUUID().toString(),
            request.customerId(),
            subtotalVnd, feeVnd, totalVnd, Instant.now()
    );

    store.save(receipt);
    return receipt;
}
```

This snippet is **the post-step method excerpt**, reusing prior declarations. It has not yet addressed hidden clock/ID dependencies, yet it removes request data from fields.

Concrete benefits:

- Every new checkout always starts summing from 0.
- Two calls never overwrite each other's `currentRequest`.
- No redundant `lastReceipt` remains.
- Intermediate values live only as long as needed.

**This is not strictly a behavior-preserving refactoring**: the old version was buggy upon instance reuse. This fix deliberately turns buggy behavior into required behavior. Document it clearly in the pull request, add regression tests, and never disguise it under "cleanup only".

### Why Not Make Everything Static?

A `static` method does not guarantee statelessness. Static functions can still read `static mutable Map`, `System.getenv`, or global databases. What matters is **which state is read/written**, not whether the `static` keyword appears.

## 6. Eliminating Redundantly Stored Derived State

Suppose a cart item object lets callers mutate individual fields:

```java
class MutableLine {
    long unitPriceVnd;
    int quantity;
    long lineTotalVnd;
}
```

Callers can update `quantity` and forget to recompute `lineTotalVnd`. The object then holds two conflicting sources of truth.

When the result is cheap to compute and no special optimization requires caching it, keep **the minimal source of truth**:

```java
record LinePrice(long unitPriceVnd, int quantity) {
    LinePrice {
        if (unitPriceVnd < 0 || quantity <= 0) {
            throw new IllegalArgumentException("Invalid line");
        }
    }

    long totalVnd() {
        return Math.multiplyExact(unitPriceVnd, quantity);
    }
}
```

With `LinePrice`, total is always computed from price and quantity inside the object. No setter can make the total diverge from its components.

### When Storing Derived Values Still Has Reasons

Sometimes `totalVnd` must be persisted as a **transaction snapshot** because unit prices, taxes, or exchange rates may change after payment. In that case, total is historical business data, not merely a cache of live info.

Likewise, expensive computations may be memoized. Yet you must specify:

- Which data source is authoritative?
- When the source changes, how is the derived value invalidated?
- Must the value stay durable across policy versions?
- Who enforces consistency and concurrency?

**Never delete important state merely because it was computed from other values at one point in time.** Time context and business history can turn it into primary data worth persisting.

## 7. Clarifying Dependencies: Visible Through Signatures, Constructors, and Boundaries

A dependency is anything a component needs to carry out its behavior: data, policies, clocks, randomness, connections, external services, or storage.

**Hidden** dependencies are things code grabs directly that API users cannot easily swap or control:

```java
Receipt createReceipt(CheckoutRequest request) {
    String region = System.getenv("DEFAULT_REGION");
    Instant now = Instant.now();
    String id = UUID.randomUUID().toString();
    // Pricing choices further depend on hidden config/infrastructure...
}
```

Here, `region`, `now`, and `id` never appear in the signature. Tests verifying expirations or regional behavior must manipulate external environment state outside the function.

There are two ways to clarify, depending on dependency lifetime:

- **Method parameters:** values that genuinely vary per call, such as shipping region or caller-supplied timestamp.
- **Constructor dependencies:** services with clear lifecycles, such as repositories, policy configs, clocks, or ID generators.

More parameters are not automatically better. Passing fifteen config values through every method creates clutter. The goal is clarifying **who owns and chooses** each value.

### Declaring Dependencies Without a DI Framework

```java
import java.time.Clock;
import java.util.Objects;

final class ReportService {
    private final Clock clock;

    ReportService(Clock clock) {
        this.clock = Objects.requireNonNull(clock);
    }

    boolean isExpired(Instant deadline) {
        return !clock.instant().isBefore(deadline);
    }
}
```

Here `Clock` is chosen externally. Production passes `Clock.systemUTC()`; tests pass `Clock.fixed(...)`. You do not need a dependency injection container to gain this benefit.

Do not turn every simple calculation into an interface. A `PricingPolicy` with shared rules called directly and having no external dependencies may be clearer as a concrete class than a factory/registry setup built solely for mocking.

## 8. Separating Pure Calculation From I/O

A useful layout is a **pure decision core (*functional core*)** and a **side-effect coordinator (*imperative shell*)**:

```text
CheckoutRequest
      |
      v
Pure pricing calc ----------------> CheckoutTotals
      |                                  |
      +----------------------------------+
                                         v
                            CheckoutService coordinates
                              |          |         |
                              v          v         v
                          ID source    Clock    ReceiptStore
                                         |
                                         v
                                   Returned Receipt
```

The idea:

1. Monetary math relies solely on input data and explicit constants/policies.
2. Orchestration creating IDs, timestamps, and saving data works through contracted dependencies.
3. Return values hold the data callers actually need.

A Java 17 pricing core:

```java
record CheckoutTotals(
        long subtotalVnd,
        long shippingFeeVnd,
        long totalVnd
) {}

final class CheckoutPricing {
    private static final long FREE_SHIPPING_THRESHOLD_VND = 500_000L;
    private static final long STANDARD_SHIPPING_FEE_VND = 25_000L;

    CheckoutTotals calculate(CheckoutRequest request) {
        Objects.requireNonNull(request, "request");

        long subtotal = 0L;
        for (OrderLine line : request.lines()) {
            long lineTotal = Math.multiplyExact(
                    line.unitPriceVnd(), line.quantity());
            subtotal = Math.addExact(subtotal, lineTotal);
        }

        long shipping = subtotal >= FREE_SHIPPING_THRESHOLD_VND
                ? 0L
                : STANDARD_SHIPPING_FEE_VND;
        long total = Math.addExact(subtotal, shipping);

        return new CheckoutTotals(subtotal, shipping, total);
    }
}
```

`CheckoutPricing` knows nothing of JDBC, HTTP, system time, or prior callers. Given the same `CheckoutRequest`, it produces the same `CheckoutTotals` or arithmetic error conditions.

The win is not necessarily "fewer lines". Pricing math can now be read, tested, and changed without starting persistence infrastructure.

### Avoid Splitting Classes Just for Prettier Diagrams

If there is only one tiny addition, extracting five interfaces makes tracking harder. Splitting out the pricing core in this example makes sense because it groups **monetary rules** that can change independently from **saving receipts**. That is a boundary by responsibility, not line count.

## 9. Making Clocks, ID Sources, and Storage Explicit

Environment-varying dependencies are declared explicitly:

```java
@FunctionalInterface
interface ReceiptIdSource {
    String nextId();
}
```

The coordinator class:

```java
import java.time.Clock;
import java.util.Objects;

final class CheckoutService {
    private final CheckoutPricing pricing;
    private final ReceiptStore store;
    private final Clock clock;
    private final ReceiptIdSource ids;

    CheckoutService(
            CheckoutPricing pricing,
            ReceiptStore store,
            Clock clock,
            ReceiptIdSource ids
    ) {
        this.pricing = Objects.requireNonNull(pricing, "pricing");
        this.store = Objects.requireNonNull(store, "store");
        this.clock = Objects.requireNonNull(clock, "clock");
        this.ids = Objects.requireNonNull(ids, "ids");
    }

    Receipt checkout(CheckoutRequest request) {
        CheckoutTotals totals = pricing.calculate(request);

        String id = Objects.requireNonNull(ids.nextId(), "receipt ID");
        if (id.isBlank()) {
            throw new IllegalStateException("Receipt ID must not be blank");
        }

        Receipt receipt = new Receipt(
                id,
                request.customerId(),
                totals.subtotalVnd(),
                totals.shippingFeeVnd(),
                totals.totalVnd(),
                clock.instant()
        );

        store.save(receipt);
        return receipt;
    }
}
```

**Reading from the signature:** this class depends on `CheckoutPricing`, `ReceiptStore`, `Clock`, and `ReceiptIdSource`. Whoever constructs the service chooses implementations. Wiring example at the application boundary:

```java
CheckoutService checkoutService = new CheckoutService(
        new CheckoutPricing(),
        receiptStore, // Storage adapter provided by the application.
        Clock.systemUTC(),
        () -> UUID.randomUUID().toString()
);
```

This wiring snippet reuses the declared types and assumes `receiptStore` is an already-initialized real adapter; `import java.util.UUID;` is required. It illustrates **where dependencies are chosen**, not complete application code.

Outcomes:

- Tests can inject a fixed clock and fixed ID source.
- `CheckoutService` retains no checkout data from previous requests.
- Monetary math has isolated tests without requiring a repository.
- Saving remains an explicit side effect in one readable spot.

### Distinguishing Configuration Errors From Business State

An ID source returning `null` or blank violates the ID-source contract and gets rejected before saving. A repository failing to save must report an error per contract; never convert failures into successful receipts or 0 fees.

Declaring dependencies explicitly makes tests controllable, yet **does not automatically fix error policies or prove persistence succeeds**. Those must be designed and tested at the right layer.

## 10. Before–After: What Exactly Changed?

| Perspective | Before | After |
| --- | --- | --- |
| Request data | `currentRequest` mutable field | `request` parameter only |
| Accumulated total | `subtotalVnd` retained across calls | `subtotal` local variable |
| Latest receipt | `lastReceipt` unrequested copy kept | Not stored in service; returned directly |
| Pricing policy | Mixed with orchestration and persistence | Handled separately by `CheckoutPricing` |
| Time | Hidden `Instant.now()` inside method | `Clock` dependency |
| ID | Hidden `UUID.randomUUID()` inside method | `ReceiptIdSource` dependency |
| Storage | Declared via `ReceiptStore` | Storage contract kept, easy to fake |
| Pricing tests | Had to go through checkout and fake I/O | Call `pricing.calculate(request)` directly |
| Request independence | Depended on prior instance history | No per-request mutable state retained |

Distinction to keep in mind: **dependencies** and **state** are related yet distinct. `ReceiptStore` is a dependency held in a field, not "prior checkout state" to remove. `Clock` is also a stable dependency over the service lifecycle, even though the timestamps it provides change.

Therefore, reducing state does not necessarily mean reducing fields to zero. It means **keeping the right kinds of fields with the right lifecycles**.

## 11. Testing Independence, Repeatability, and Zero State Leakage

These tests use JUnit 5 and the declared types. They illustrate observable benefits of the refactoring.

### Testing Pure Pricing Calculation

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;
import java.util.List;

class CheckoutPricingTest {
    private final CheckoutPricing pricing = new CheckoutPricing();

    @Test
    void computesExactBoundary() {
        CheckoutRequest below = new CheckoutRequest(
                "C-1", List.of(new OrderLine("A", 1, 499_999L)));
        CheckoutRequest exact = new CheckoutRequest(
                "C-1", List.of(new OrderLine("A", 1, 500_000L)));

        assertEquals(25_000L,
                pricing.calculate(below).shippingFeeVnd());
        assertEquals(0L,
                pricing.calculate(exact).shippingFeeVnd());
    }

    @Test
    void sameInputProducesSameResultOnRepeatedCalls() {
        CheckoutRequest request = new CheckoutRequest(
                "C-1", List.of(new OrderLine("A", 2, 100_000L)));

        CheckoutTotals first = pricing.calculate(request);
        CheckoutTotals second = pricing.calculate(request);

        assertEquals(first, second);
        assertEquals(225_000L, second.totalVnd());
    }

    @Test
    void overflowIsRejected() {
        CheckoutRequest request = new CheckoutRequest(
                "C-1", List.of(
                        new OrderLine("A", 2, Long.MAX_VALUE)));

        assertThrows(ArithmeticException.class,
                () -> pricing.calculate(request));
    }
}
```

These tests verify fee boundaries, repeatability, and overflow. They require no database, random UUIDs, or live clock.

### Testing the Coordinator With Controlled Dependencies

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.List;

class CheckoutServiceTest {
    private static final Instant FIXED_TIME =
            Instant.parse("2026-11-16T08:00:00Z");

    @Test
    void twoRequestsDoNotShareSubtotal() {
        List<Receipt> stored = new ArrayList<>();
        CheckoutService service = new CheckoutService(
                new CheckoutPricing(),
                stored::add,
                Clock.fixed(FIXED_TIME, ZoneOffset.UTC),
                () -> "receipt-1"
        );

        Receipt first = service.checkout(new CheckoutRequest(
                "C-1", List.of(new OrderLine("A", 1, 100_000L))));
        Receipt second = service.checkout(new CheckoutRequest(
                "C-2", List.of(new OrderLine("B", 1, 200_000L))));

        assertEquals(100_000L, first.subtotalVnd());
        assertEquals(200_000L, second.subtotalVnd());
        assertEquals("C-2", second.customerId());
        assertEquals(FIXED_TIME, second.createdAt());
        assertEquals(List.of(first, second), stored);
    }

    @Test
    void invalidCalculationDoesNotPersist() {
        List<Receipt> stored = new ArrayList<>();
        CheckoutService service = new CheckoutService(
                new CheckoutPricing(),
                stored::add,
                Clock.fixed(FIXED_TIME, ZoneOffset.UTC),
                () -> "receipt-2"
        );

        CheckoutRequest request = new CheckoutRequest(
                "C-1",
                List.of(new OrderLine("A", 2, Long.MAX_VALUE)));

        assertThrows(ArithmeticException.class,
                () -> service.checkout(request));
        assertTrue(stored.isEmpty());
    }

    @Test
    void storageFailureIsNotReportedAsSuccess() {
        ReceiptStore failingStore = receipt -> {
            throw new IllegalStateException("Storage unavailable");
        };
        CheckoutService service = new CheckoutService(
                new CheckoutPricing(),
                failingStore,
                Clock.fixed(FIXED_TIME, ZoneOffset.UTC),
                () -> "receipt-3"
        );

        assertThrows(IllegalStateException.class,
                () -> service.checkout(new CheckoutRequest(
                        "C-1",
                        List.of(new OrderLine("A", 1, 100_000L)))));
    }
}
```

`stored::add` is a minimal fake recording receipts the service asks to save. These tests check application flow **within one process**. The fake storing two receipts with the same fixed ID does not prove a real database allows duplicate IDs; the test focuses strictly on the independence of two calculations. In production, ID sources and uniqueness constraints must be tested separately.

The third test confirms persistence exceptions are not converted into success responses. It does not prove real transactions roll back properly or that no prior side effects occurred before the exception.

## 12. Not All Shared State Can Be Removed With Local Variables

Suppose two requests concurrently order the last item in stock. Each request calculates locally fine, yet both read `available = 1` and both write `available = 0`. The outcome can be **selling two items when only one existed**.

```text
Request A             Request B
---------             ---------
Read stock = 1        Read stock = 1
Decide to sell        Decide to sell
Write stock = 0       Write stock = 0
Return success        Return success
```

Inventory invariants cannot be guaranteed simply by making a service stateless. State in a **shared database** must be protected by an atomic conditional update or suitable transaction/locking mechanism.

Illustrative SQL conditional update:

```sql
UPDATE inventory
SET available = available - :quantity
WHERE product_id = :product_id
  AND available >= :quantity;
```

You must check the affected row count to know whether stock deduction succeeded. Placeholders `:quantity` and `:product_id` illustrate framework parameter binding, not uniform syntax across all JDBC drivers.

Key point: **stateless application services do not mean a stateless business**. Business state still exists, placed where consistency and concurrency can be enforced.

### Separating Calculation and State Mutation Properly

You can use a pure function to check the rule "after subtraction must not be negative", yet decisions and updates over shared data must execute inside the right concurrency boundary. Never split read/check/write across independent network calls without an invariant-preserving mechanism.

## 13. Cache: Useful State That Requires a Policy

A cache should not be deleted merely because it is mutable. It can cut latency and database load. However, a cache without bounds or expiration adds hard-to-follow state.

Suspicious example:

```java
final class PriceCache {
    static final Map<String, Long> PRICES = new HashMap<>();
}
```

In this snippet, `import java.util.Map;` and `import java.util.HashMap;` are needed. Global mutable caches raise many questions:

- Which currency and policy version are cached prices tied to?
- When prices change, how is the cache invalidated?
- Are concurrent reads/writes from multiple threads safe?
- Is there an entry limit or TTL?
- Do later tests get polluted by data left by earlier tests?
- If multiple app instances have local caches, what keeps outcomes consistent?

A sound cache typically defines **an owner**, **clear keys and units**, **TTL/eviction**, **memory bounds**, **proper synchronization**, and **acceptable data freshness**.

Moving from a `static Map` to a `private final Map` field inside a service **is not enough** if the map remains unsafely shared or overly long-lived. Focus on ownership boundaries, not declaration syntax alone.

## 14. Real State Needs a Clear Lifecycle and Invariants

Some objects exist specifically to hold state: an active shopping cart, a login session, an approval workflow, or an order tracking lifecycle status.

Instead of eliminating state, **model it**:

```java
enum ApprovalStatus {
    PENDING,
    APPROVED,
    REJECTED
}

record Approval(ApprovalStatus status) {
    Approval {
        Objects.requireNonNull(status, "status");
    }

    Approval approve() {
        if (status != ApprovalStatus.PENDING) {
            throw new IllegalStateException("Approval is not pending");
        }
        return new Approval(ApprovalStatus.APPROVED);
    }
}
```

The object holds only **true business state**. `approve` produces a new value and rejects invalid state transitions. Larger models require checking cross-state rules, permissions, and consistency when multiple actors update concurrently.

If the application saves `Approval` to a database, two sessions concurrently producing new outcomes still require transactions or optimistic locking. Immutability inside a record does not serialize updates across multiple processes.

### Immutable Does Not Mean "Stateless"

A record `Approval(APPROVED)` still **carries state**; the value simply cannot be mutated in place. Immutability reduces when an object can change unexpectedly, yet it does not turn a stateful workflow into a stateless one.

## 15. Clarifying Data and Configuration Sources

Hidden dependencies are not limited to databases or clocks. For example, a free-shipping policy reading global config during calculation:

```java
long shippingFee(long subtotalVnd) {
    long threshold = Long.parseLong(
            System.getenv("FREE_SHIPPING_THRESHOLD_VND"));
    return subtotalVnd >= threshold ? 0L : 25_000L;
}
```

This function has a hidden environment input. If the environment variable is missing or unparseable, the function fails while serving requests. Testing multiple thresholds also requires altering environment state or awkward workarounds.

A policy accepting validated configuration:

```java
record ShippingPolicy(long freeThresholdVnd, long standardFeeVnd) {
    ShippingPolicy {
        if (freeThresholdVnd < 0 || standardFeeVnd < 0) {
            throw new IllegalArgumentException("Negative shipping policy");
        }
    }

    long feeFor(long subtotalVnd) {
        if (subtotalVnd < 0) {
            throw new IllegalArgumentException("Negative subtotal");
        }
        return subtotalVnd >= freeThresholdVnd ? 0L : standardFeeVnd;
    }
}
```

Now tests can instantiate `new ShippingPolicy(500_000L, 25_000L)` without depending on `System.getenv`. Configuration is read, parsed, and validated at startup boundaries or through an appropriate config mechanism.

**Note:** if configuration is allowed to update dynamically at runtime, passing a fixed value into a constructor may break that capability. When runtime updates are needed, use a config source with a clear contract for consistency, versioning, and scope. Refactoring must preserve real requirements, not force every value into an immutable constant.

## 16. Null, Optional, and Missing Data Can Be Hidden State

A nullable field often hides multiple states:

```java
class ReportRunner {
    private Report currentReport; // What does null mean?
}
```

`currentReport == null` could mean not yet started, completed with no data, canceled, or failed. If code in several places guesses, readers must remember conventions absent from the type system.

You can use:

- **Local variables:** if the report is needed only during one call.
- **`Optional<Report>` on lookup results:** if presence or absence of a report is a valid lookup outcome.
- **`enum` or sealed result:** if distinguishing `NOT_STARTED`, `RUNNING`, `SUCCEEDED`, `FAILED` matters.
- **Persistent state in database:** if jobs must resume after process restarts.

Reducing state does not mean replacing every `null` with `Optional`; `Optional` itself can be passed as `null`, and `Optional.empty()` still cannot distinguish multiple causes. Pick types matching **the real number of meaningful states**.

## 17. Safe Refactoring Roadmap for a Stateful Service

You can proceed step by step without rewriting the whole system:

### Step 1 — Document Current Contract and Desired Behavior

List inputs, outputs, exceptions, side effects, and ordering. For checkout, specify fees at the 500,000 VND threshold, overflow detection, and saving receipts before returning success.

If old code has an accumulation bug, **document it as a bug fix** rather than claiming every existing behavior is preserved.

### Step 2 — Inventory Fields and Dependency Sources

| Field/Call | Who Reads/Writes? | Must It Live Across Calls? | Action |
| --- | --- | --- | --- |
| `currentRequest` | `checkout` | No | Convert to parameter |
| `subtotalVnd` | `checkout` | No | Convert to local variable |
| `lastReceipt` | `checkout` | No, per current requirements | Delete; return value |
| `store` | `checkout` | Yes, dependency | Keep, declare via constructor |
| `Instant.now()` | `checkout` | Time source | Inject `Clock` |
| `UUID.randomUUID()` | `checkout` | ID source | Inject `ReceiptIdSource` if control is needed |
| `inventory.available` | Multiple requests | Yes, shared domain state | Keep in DB with transactions |
| Price cache | Multiple requests | Possibly | Clarify lifecycle, TTL, concurrency |

Do not blindly "delete all fields", as doing so can break legitimate dependencies or essential domain state.

### Step 3 — Write Spec Tests and Leak-Detection Tests

Run two requests on **the same instance** to catch prior-call data leaking into the next call. Include boundary, overflow, and save-failure tests. Carefully distinguish tests locking right behavior from tests recording old buggy behavior.

### Step 4 — Narrow Data Scope

Turn temporary fields into local variables; place I/O-free calculations in functions/classes with clear inputs and outputs. Re-read the code to verify which request owns which data.

### Step 5 — Expose Volatile Dependencies

Bring clocks, ID sources, and external adapters into constructors or startup boundaries. You do not need an interface for every pure class; add abstractions only when meaningful for variation, integration, or testing.

### Step 6 — Preserve Business State Boundaries

Never break one transaction into multiple independent steps solely to make classes "stateless". Verify permissions, atomicity, and side-effect ordering before moving calls.

### Step 7 — Re-Read as a Maintainer

Ask: does one checkout need to know how the previous one ran? Can pricing policy be understood from one clear place? Can persistence failures and time be simulated in tests? Did new classes add unnecessary indirection?

### Step 8 — Test at the Right Layer and Monitor Post-Rollout

Unit tests protect calculations and coordination. Integration tests protect JDBC, transactions, constraints, concurrency, and adapters. If changes impact production, monitor errors, latency, and business outcomes after deployment.

## 18. Refactoring Moves That Easily Backfire

**Only resetting fields at the top of a method.** Fixes sequential bugs yet remains unsafe when multiple threads share an instance.

**Promoting local variables to fields to "avoid passing parameters".** Increases shared state, cross-request data leaks, and temporal coupling.

**Stuffing all data into a giant mutable `Context`.** Readers lose track of which fields each step needs; minor edits cause wide impacts.

**Creating an interface for every class.** Infrastructure-free calculations are easy to test without interfaces, factories, and registries.

**Assuming `final` makes an object immutable.** A `final List` field only prevents reassigning the reference, not mutating the list if it is mutable.

**Assuming `record` is always deeply immutable.** Records can wrap mutable lists/maps or objects; use defensive copies and check nested structures.

**Turning real business state into local variables and losing data across requests.** In-flight orders or approval states must be stored with appropriate lifecycles and constraints.

**Splitting read–check–write across separate services while forgetting transactions.** Breaks atomicity and introduces race conditions.

**Caching every result to avoid recalculating.** Caches add synchronization, eviction, and freshness state; use only when benefits are measured.

**Using a `static` variable to share test IDs or config.** Causes order-dependent tests and concurrency bugs.

**Hiding dependency errors behind valid defaults.** Turning DB errors into `Optional.empty()` or fee errors into 0 VND makes code look simpler yet semantically wrong.

**Changing behavior inside a PR labeled "refactor only".** Fixing boundary conditions, error handling, or side-effect order must be clearly noted and verified as functional changes.

## 19. Scenario Exercises

### Scenario A — Accumulating Price Calculator

A `PriceCalculator` is used as a singleton, holds a `subtotal` field, and each request calls `calculate`. Running once passes; running twice fails.

Identify the mis-scoped state and write a local-variable version. Explain why `subtotal = 0` at the top of the method still fails to protect concurrent calls.

### Scenario B — Configuration Read on Every Call

`ShippingService` calls `System.getenv("REGION")` and `Instant.now()` inside `calculate`. Tests on different machines yield different results.

Decide which data belongs in parameters, which belongs in the constructor, and how to use `Clock.fixed` to test before/at/after a deadline.

### Scenario C — Shared Inventory

Two workers simultaneously order the last item. The team wants to make all services stateless by moving stock count into a parameter.

Explain why that fails to protect the system-wide invariant. Propose where state should live, transaction/conditional-update boundaries, and required concurrency integration tests.

### Scenario D — Non-Expiring Price Cache

A `static Map<String, Long>` cache speeds up the API yet serves stale prices after price-list updates. Unit tests also leak data across runs.

Build a table covering owner, lifecycle, capacity limit, freshness, and invalidation. Without performance evidence, is keeping the cache worthwhile?

### Scenario E — Splitting Every Class Into Interfaces

A team creates `IOrderPricing`, `IOrderSubtotal`, `IOrderFee`, `IOrderAdder`, and matching factories just to make a 20-line pricing calculation "easy to mock".

Identify which abstractions protect real dependencies and which only add indirection. Propose a structure letting readers find pricing rules in fewer hops.

### Scenario F — Receipts Needing Historical Storage

A refactoring drops `totalVnd` from the invoice record because "it is derived from unit price". Later tax and price rules change, causing old invoices to recalculate differently.

Distinguish temporary derived values from **transaction snapshots** needing durable storage. State data contracts and historical tests needed.

### Scenario G — Multi-State Approval Workflow

An approval class holds flags `initialized`, `approved`, `rejected`, and `sent`. Several flag combinations are invalid, yet current code does not check them.

Propose how to model states and transitions, clarify where state lives across requests, and describe how to test contention when multiple approvers act simultaneously.

For each scenario, answer in order: **where state currently lives → does it truly need to exist → who owns it → which dependencies are hidden → smallest change → verification tests and remaining risks**.

## 20. Key Takeaways

**Reducing state and clarifying dependencies** means cutting down the hidden context readers must keep in mind to understand behavior.

- Move per-call data into **parameters and local variables** instead of unnecessarily long-lived fields.
- Avoid storing derived values as a second source of truth when they can be safely recomputed.
- Use immutable types and defensive copies to curb unintended mutations; understand shallow-copy limits.
- Declare dependencies like repositories, clocks, ID sources, or policy configs at appropriate boundaries.
- Separate pure calculation from I/O when doing so clarifies responsibilities and tests.
- Never delete **real business state** or sacrifice invariants, transactions, and concurrent update policies.
- Test services across multiple calls, boundary data, dependency failures, and side effects; keep integration tests for real boundaries.
- Do not judge refactoring by fewer fields or more/fewer interfaces alone: look at whether maintainers understand, verify, and modify code more easily.

Good design is not necessarily completely stateless. It keeps **the right state with the right owner**, exposes **key inputs and dependencies**, and lets every change be verified without relying on hidden system history.
