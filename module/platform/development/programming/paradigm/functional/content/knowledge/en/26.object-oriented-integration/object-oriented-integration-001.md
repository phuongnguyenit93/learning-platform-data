# Objects for Encapsulating Boundaries and Functions for Expressing Transformations

Object-oriented programming (OOP) and functional programming (FP) are not two mutually exclusive choices. In many Java applications, **objects** are a sensible way to encapsulate resources, lifecycles, communication, and boundaries with side effects; **functions**, in turn, are well suited for expressing data transformations and business rules that can be tested independently.

For example, a quoting application must read unit prices from a storage system, apply a discount, persist the result, and return a response. Reading from the database and saving a quote are actions that interact with the outside world. The pricing formula may only need the unit price, quantity, and discount policy:

```text
Coordinating object: fetches prices, manages resources, writes data
Business function:   input data + policy -> calculation result
```

This lesson belongs to the **Object-Oriented Integration** chapter of the **FUNCTIONAL_PROGRAMMING** module. The content connects pure functions, immutable data, higher-order functions, and composition with encapsulation, interfaces, dependency injection, resource lifecycles, transactions, and testability. The lesson also emphasizes the practical trade-off when using a functional style in Java: **do not turn everything into a class, but also do not force every live resource into a `static` function.**

**Version:** the main examples use Java 8+; `record` and `sealed` are marked Java 17+. There is no rule saying “every object method is impure” or “every lambda is pure.” Purity is a **semantic property of the computation**, not a syntactic label.

## Learning Objectives

After this lesson, learners can:

1. Distinguish the responsibilities of boundary-holding objects from functions that express transformations.
2. Explain the **functional core, imperative shell** architecture without turning it into a rigid template.
3. Convert hidden dependencies such as clocks, databases, or mutable variables into explicit input data or clearly named ports.
4. Use immutable value objects and pure functions to build testable business rules.
5. Design application services that receive dependencies via constructors, using interfaces or adapters when genuinely needed.
6. Identify side effects that remain at the boundary: I/O, transactions, retries, concurrent updates, authorization.
7. Compose transformations using `Function`, `Predicate`, `Optional`, and Streams without obscuring when effects occur.
8. Separately test pure calculations, use-case orchestration, and infrastructure adapters.
9. Evaluate when OOP and FP complement each other and when abstraction introduces unnecessary complexity.

## 1. Two Tools with Different Strengths

OOP groups data and behavior around an object that has a contract, state, and sometimes identity or lifecycle. FP aims to express computation as transforming **input values to output values**, prioritizing the ability to substitute an expression with its result when there are no effects.

| Design question | Objects are usually suitable | Functions are usually suitable |
| --- | --- | --- |
| Who owns the database connection? | A repository or adapter with a lifecycle | Do not let pure calculations open connections themselves |
| Who calculates the total? | Can be a method on a value object | A function `input -> amount` |
| Who reads the time? | A `Clock` managed at the boundary | A function receiving an already-read `Instant` |
| Who maintains an HTTP client/cache/session? | A resource-managing object | Not a stateless transformation |
| Who applies the discount policy? | An immutable policy object if needed | A function `request + policy -> decision` |
| Who persists the order? | A repository or store adapter | A function producing the data to be saved |
| Who converts DTOs to domain data? | An adapter receiving external requests | A parse/validate function returning data or errors |
| Who coordinates ordered operations? | An application service | Composable pure sub-functions |

This is a **guideline**, not a mandatory boundary. An instance method on an immutable value object can be pure. A lambda can make a network call or write to a file.

**What to prioritize:** code that clearly states *what is data and decision* and *what is an effectful action*.

## 2. Purity Does Not Depend on `static`, `class`, or Lambdas

A function is considered pure when:

1. Its result for the same inputs is determined solely by the input data and known immutable dependencies.
2. It produces no observable side effects such as mutating shared state, logging, writing to a database, or modifying its inputs.

Example:

```java
static long subtotal(long unitPriceCents, int quantity) {
    return Math.multiplyExact(unitPriceCents, quantity);
}
```

Within the input domain where multiplication does not overflow, the result depends only on the two arguments and does not modify the environment. `Math.multiplyExact` can throw `ArithmeticException` on overflow, so we must distinguish **purity** from **totality** and always completing normally.

The following lambda is impure:

```java
java.util.function.Supplier<Long> now =
    () -> System.currentTimeMillis();
```

The following `static` function is also impure:

```java
static int next() {
    return ++globalCounter; // Assume globalCounter is a mutable variable.
}
```

Conversely, an instance method can be pure:

```java
final class Money {
    private final long cents;

    Money(long cents) {
        this.cents = cents;
    }

    Money add(Money other) {
        return new Money(Math.addExact(cents, other.cents));
    }

    long cents() {
        return cents;
    }
}
```

`Money.add` does not modify `this` or `other`; it creates a new value. That is a **functional transformation placed inside a class**.

You cannot conclude purity merely from a method name, the `static` or `final` keywords, or the fact that an API uses `Function<T,R>`.

## 3. Functional Core and Imperative Shell

A common pattern when integrating FP and OOP is **functional core, imperative shell**:

- **Functional core:** receives prepared data, applies rules, and returns a decision or result data. Does not directly access the DB, clock, or network.
- **Imperative shell:** receives requests, reads external sources, invokes the core, performs writes/commands, manages resources, and handles infrastructure errors.

```mermaid
flowchart TD
    A["HTTP / CLI / Job"] --> B["Application service: object"]
    B --> C["Read data port"]
    C --> D["DB / API adapter"]
    D --> C
    C --> B
    B --> E["Pure function: data and policy"]
    E --> F["Decision / Result / Value"]
    F --> B
    B --> G["Write data port"]
    G --> H["Storage adapter"]
    B --> I["Response / Audit"]
```

Viewed from a data perspective:

```text
Read I/O
  -> validated snapshot
  -> transformation or decision function
  -> result data
  -> write, send, or respond I/O
```

**The shell does not have to be large or complex.** It can simply be a method in an application service orchestrating three steps. The value of the pattern lies in knowing clearly *where code is allowed to depend on the outside world*.

### The Boundary Is Not a Ban on OOP in the Core

The functional core can still use `class`, `interface`, `record`, immutable value objects, and instance methods. Conversely, the imperative shell can use lambdas. The difference lies in the **degree of dependencies and effects**, not syntax.

## 4. Why Are Objects Well Suited for Encapsulating Boundaries?

A communication boundary typically has to manage:

- **Resources**: JDBC connections, HTTP clients, files, queues.
- **Lifecycles**: creation, usage, closing, configuration, timeouts.
- **Controlled state**: caches, sessions, connection pools, metrics.
- **Infrastructure failures**: lost connections, retries, timeouts, exceptions.
- **Identity and access control**: tenant, token, or authorized session.
- **Swappable interfaces**: fake adapters in tests, real adapters in deployment.

Example port:

```java
interface InventoryGateway {
    int availableQuantity(String sku);
}
```

An implementation may call the database. **An interface does not make that operation pure**; it only creates a contract for the effect, keeping the decision logic unaware of infrastructure details.

An object managing a lifecycle:

```java
final class ResourceSession implements AutoCloseable {
    private boolean closed;

    void ensureOpen() {
        if (closed) {
            throw new IllegalStateException("Session closed");
        }
    }

    @Override
    public void close() {
        closed = true;
    }
}
```

This is a minimal state model, not a real JDBC session. In this situation, **controlled mutation** expresses the lifecycle more clearly than trying to turn a live resource into an immutable value.

### Encapsulation Is Not a License to Hide All Dependencies

If `EverythingService` silently reads the clock, DB, cache, and sends HTTP requests inside one method, it remains hard to reason about side effects, even though the behavior sits “inside an object.” Encapsulation is useful when **responsibilities are cohesive and contracts are clear**, not when hiding data sources.

## 5. Why Are Functions Well Suited for Expressing Transformations?

A transformation has the form:

\[
f : A \rightarrow B
\]

Example:

```java
static String normalizeSku(String raw) {
    return raw.trim().toUpperCase(java.util.Locale.ROOT);
}
```

The function takes a string and produces a new string; it does not need to know whether the request arrived via HTTP or CLI, and it does not open a DB.

A calculation with multiple input data items:

```java
final class PricingInput {
    final long unitPriceCents;
    final int quantity;

    PricingInput(long unitPriceCents, int quantity) {
        this.unitPriceCents = unitPriceCents;
        this.quantity = quantity;
    }
}

static long subtotal(PricingInput input) {
    return Math.multiplyExact(
        input.unitPriceCents,
        input.quantity
    );
}
```

`PricingInput` is a **value object** organizing the data. Using a class for data does not strip away the functional nature of the computation.

A transformation that is easy to reason about typically has:

- Complete and explicit inputs.
- No self-fetching of time or reading of global mutable state.
- No mutation of inputs.
- A clear result or error contract.
- Testability via an `input -> output` table.
- Composability with other transformations.

## 6. Splitting a Mixed Method into Core and Shell

Suppose a method does three things:

```java
class OrderService {
    private final Database database;

    OrderService(Database database) {
        this.database = database;
    }

    long totalFor(String sku, int quantity) {
        long price = database.readPrice(sku);
        long total = price * quantity;
        database.writeAudit(sku, total);
        return total;
    }
}
```

`Database` here is a hypothetical abstraction. The method mixes **reading data**, **computing**, and **writing audit**; testing the formula requires setting up infrastructure.

Extracting the calculation:

```java
static long calculateSubtotal(
    long unitPriceCents,
    int quantity
) {
    if (unitPriceCents < 0 || quantity <= 0) {
        throw new IllegalArgumentException("Invalid input");
    }
    return Math.multiplyExact(unitPriceCents, quantity);
}
```

The coordinating class retains the actions:

```java
class OrderService {
    private final Database database;

    OrderService(Database database) {
        this.database = database;
    }

    long totalFor(String sku, int quantity) {
        long price = database.readPrice(sku);
        long total = calculateSubtotal(price, quantity);
        database.writeAudit(sku, total);
        return total;
    }
}
```

The two snippets above are sketches in the same module; `Database` and `calculateSubtotal` need appropriate declarations/visibility to compile as a single program.

**Core difference:** now the formula can be tested without initializing a DB. At the same time, the **call order** and **result handling** of `OrderService` can still be tested separately.

## 7. Immutable Values as a Natural Bridge

To make transformation functions easy to reason about, inputs should not be **modified by another part of the system during computation**.

Java 8 value object:

```java
import java.util.Objects;

final class ProductSnapshot {
    private final String sku;
    private final long unitPriceCents;

    ProductSnapshot(String sku, long unitPriceCents) {
        this.sku = Objects.requireNonNull(sku);
        if (unitPriceCents < 0) {
            throw new IllegalArgumentException("Negative price");
        }
        this.unitPriceCents = unitPriceCents;
    }

    String sku() {
        return sku;
    }

    long unitPriceCents() {
        return unitPriceCents;
    }
}
```

`final` fixes the field binding, but does not deeply freeze every object:

```java
final class BadContainer {
    final java.util.List<String> items;

    BadContainer(java.util.List<String> items) {
        this.items = items;
    }
}
```

If the caller still holds `items`, they can modify the contents of `BadContainer` through the old reference. When a structural snapshot is needed:

```java
this.items = java.util.Collections.unmodifiableList(
    new java.util.ArrayList<>(items)
);
```

This only snapshots the **list structure**; it does not automatically deep-copy mutable elements.

### Java 17+: `record`

We can write:

```java
record ProductSnapshot(String sku, long unitPriceCents) {
    ProductSnapshot {
        java.util.Objects.requireNonNull(sku);
        if (unitPriceCents < 0) {
            throw new IllegalArgumentException("Negative price");
        }
    }
}
```

`record` reduces boilerplate and fits value semantics, but components of type `List` or arrays can still be mutable. Invariants and defensive copies must be designed if a deeper snapshot is desired.

## 8. Reading External State into a Snapshot Before Deciding

Inventory, prices, and account state can change over time. We can turn read state into an explicit input:

```java
final class StockSnapshot {
    final int available;
    final int requested;

    StockSnapshot(int available, int requested) {
        this.available = available;
        this.requested = requested;
    }
}

static boolean canAllocate(StockSnapshot stock) {
    return stock.requested > 0
        && stock.available >= stock.requested;
}
```

`canAllocate` is a decision based on the **received snapshot**, without re-querying the system itself.

However, a snapshot can become **stale** before decrementing inventory. The result `canAllocate(available=5, requested=4) == true` does not guarantee that another transaction has not just taken the stock. **Pure functions do not automatically create transactions or atomicity.**

When executing the write command, the infrastructure boundary may need conditional updates, locking, or version checks to prevent overbooking. Separating decisions from actions clarifies responsibilities rather than allowing data consistency to be ignored.

## 9. A Port Is a Contract, Not a Concrete Class

A port describes what a use case needs from the outside world:

```java
interface PriceCatalog {
    java.util.OptionalLong findUnitPriceCents(String sku);
}
```

Write port:

```java
interface QuoteStore {
    void save(Quote quote, java.time.Instant createdAt);
}
```

`Quote` is the result type that will be defined in the full example.

The production adapter can be JDBC, HTTP, or file-based. The test adapter can read/write to a `Map` or `List`.

There is no need to create `Interface`, `Impl`, `Factory`, and `AbstractBase` for **every** helper. Use an interface when it represents a **meaningful boundary or variation**, not when trying to increase the number of classes.

### A Read Port's `Optional` Does Not Express Every Failure

`OptionalLong.empty()` can represent **SKU not found**. It is not sufficient to express DB timeouts, missing permissions, or corrupted data. Ports and adapters must have a separate contract for infrastructure failures; never silently convert all exceptions into empty.

## 10. Constructor Injection Exposes Dependencies

A hard-to-replace design:

```java
class QuoteService {
    private final PriceCatalog catalog = new JdbcPriceCatalog();
}
```

`JdbcPriceCatalog` in the snippet is a hypothetical infrastructure implementation. The orchestration is tightly coupled to how the DB client is created.

An easily replaceable design:

```java
final class QuoteService {
    private final PriceCatalog catalog;
    private final QuoteStore store;
    private final java.time.Clock clock;

    QuoteService(
        PriceCatalog catalog,
        QuoteStore store,
        java.time.Clock clock
    ) {
        this.catalog = java.util.Objects.requireNonNull(catalog);
        this.store = java.util.Objects.requireNonNull(store);
        this.clock = java.util.Objects.requireNonNull(clock);
    }
}
```

Benefits:

1. Swap real adapters for fakes without changing business rules.
2. Inject `Clock.fixed(...)` for deterministic tests.
3. Move resource configuration to the **composition root**.
4. See the class's responsibilities directly through its constructor.

DI **does not make this class pure**: it can still perform I/O. The purpose is to control where I/O originates and avoid hardwired dependencies.

## 11. Dependency Direction and Execution Direction Are Not the Same

A service executes from the inside out to call adapters, yet the adapter's source code can depend on a **port defined by the application layer**.

```mermaid
flowchart LR
    H["HTTP Controller"] --> S["QuoteService"]
    S --> P["Pure PricingRules"]
    S --> IC["PriceCatalog port"]
    S --> IS["QuoteStore port"]
    D["DB adapter"] -.implements.-> IC
    W["Write adapter"] -.implements.-> IS
    T["Test fake"] -.implements.-> IC
```

If tomorrow JDBC is replaced with a network API, **the pricing formula should not change**. That is a concrete benefit of separating infrastructure dependencies from rules.

**Execution direction:** the request enters the service, and the service calls adapters and rules.

**Source dependency direction:** the core layer does not import JDBC/HTTP; adapters know the port; the system wiring chooses implementations.

A small application may only need **one service, one port, and a few functions**, without needing a templated multi-layer architecture.

## 12. Running Example: Quote Request

Let us build a runnable Java 8 example, small enough to understand yet still demonstrating the boundary between objects and functions.

Requirements:

1. The user submits an SKU and quantity.
2. The system reads the unit price from the catalog.
3. Rules compute the subtotal, discount, and total after discount.
4. The quote result is persisted with its creation timestamp.
5. The caller receives a value object without recalculating the money.

Illustrative rules:

```text
subtotalCents = unitPriceCents × quantity
discountCents = floor(subtotalCents × discountBasisPoints / 10_000)
totalCents    = subtotalCents - discountCents
```

`discountBasisPoints` is a rate in **basis points**: `1_000` corresponds to a `10%` discount, `10_000` corresponds to `100%`. Unit prices are represented as `long` in cents to avoid binary floating-point operations in the example. Real monetary systems require stricter currency, unit, rounding, and domain range rules.

### Separated Responsibilities

| Component | Job | Effects |
| --- | --- | --- |
| `QuoteRequest` | SKU, quantity | None |
| `DiscountPolicy` | Rate policy | None |
| `PricingInput` | Unit price snapshot + request | None |
| `PricingRules.price` | Value calculation | None |
| `PriceCatalog` | Port for reading unit price | Yes in implementation |
| `QuoteStore` | Port for saving quote | Yes in implementation |
| `Clock` | Time source | Depends on environment |
| `QuoteService` | Use-case orchestration | Yes via ports |
| `MemoryCatalog`, `MemoryStore` | Test adapters | Controlled state |

## 13. Complete Java 8 Program

Save the following in `PricingApplication.java`. Supporting types are nested inside the same `public class`, making this a complete example to read, compile, and run on JDK 8 and above.

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.Collections;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.OptionalLong;

public final class PricingApplication {

    // Request data, holding no reference to infrastructure.
    static final class QuoteRequest {
        final String sku;
        final int quantity;

        QuoteRequest(String sku, int quantity) {
            this.sku = Objects.requireNonNull(sku);
            this.quantity = quantity;
        }
    }

    // Policy passed explicitly as a value.
    static final class DiscountPolicy {
        final int discountBasisPoints;

        DiscountPolicy(int discountBasisPoints) {
            this.discountBasisPoints = discountBasisPoints;
        }
    }

    // Complete snapshot for pure calculation.
    static final class PricingInput {
        final String sku;
        final int quantity;
        final long unitPriceCents;

        PricingInput(String sku, int quantity, long unitPriceCents) {
            this.sku = sku;
            this.quantity = quantity;
            this.unitPriceCents = unitPriceCents;
        }
    }

    // Result data: contains no repository or HTTP client.
    static final class Quote {
        final String sku;
        final int quantity;
        final long subtotalCents;
        final long discountCents;
        final long totalCents;

        Quote(
            String sku,
            int quantity,
            long subtotalCents,
            long discountCents
        ) {
            this.sku = sku;
            this.quantity = quantity;
            this.subtotalCents = subtotalCents;
            this.discountCents = discountCents;
            this.totalCents = subtotalCents - discountCents;
        }
    }

    // Functional core: does not open DB, write files, or read clock.
    static final class PricingRules {
        private PricingRules() {}

        static Quote price(
            PricingInput input,
            DiscountPolicy policy
        ) {
            Objects.requireNonNull(input);
            Objects.requireNonNull(policy);

            if (
                input.quantity <= 0 ||
                input.unitPriceCents < 0
            ) {
                throw new IllegalArgumentException(
                    "Invalid quantity or unit price"
                );
            }

            if (
                policy.discountBasisPoints < 0 ||
                policy.discountBasisPoints > 10_000
            ) {
                throw new IllegalArgumentException(
                    "Invalid discount"
                );
            }

            long subtotal = Math.multiplyExact(
                input.unitPriceCents,
                input.quantity
            );

            long weightedDiscount = Math.multiplyExact(
                subtotal,
                policy.discountBasisPoints
            );
            long discount = weightedDiscount / 10_000;

            return new Quote(
                input.sku,
                input.quantity,
                subtotal,
                discount
            );
        }
    }

    // Read port: infrastructure contract.
    interface PriceCatalog {
        OptionalLong findUnitPriceCents(String sku);
    }

    // Write port: infrastructure contract.
    interface QuoteStore {
        void save(Quote quote, Instant createdAt);
    }

    // Coordinating object, only chooses the order of steps.
    static final class QuoteService {
        private final PriceCatalog catalog;
        private final QuoteStore store;
        private final Clock clock;

        QuoteService(
            PriceCatalog catalog,
            QuoteStore store,
            Clock clock
        ) {
            this.catalog = Objects.requireNonNull(catalog);
            this.store = Objects.requireNonNull(store);
            this.clock = Objects.requireNonNull(clock);
        }

        Quote issueQuote(
            QuoteRequest request,
            DiscountPolicy policy
        ) {
            Objects.requireNonNull(request);

            long unitPrice = catalog
                .findUnitPriceCents(request.sku)
                .orElseThrow(() -> new IllegalArgumentException(
                    "Unknown SKU: " + request.sku
                ));

            PricingInput snapshot = new PricingInput(
                request.sku,
                request.quantity,
                unitPrice
            );

            Quote quote = PricingRules.price(snapshot, policy);

            // Side effect stays in the shell, not in PricingRules.
            store.save(quote, clock.instant());
            return quote;
        }
    }

    // Fake read adapter: state is encapsulated in the object.
    static final class MemoryCatalog implements PriceCatalog {
        private final Map<String, Long> prices;

        MemoryCatalog(Map<String, Long> source) {
            prices = Collections.unmodifiableMap(
                new HashMap<>(source)
            );
        }

        @Override
        public OptionalLong findUnitPriceCents(String sku) {
            Long price = prices.get(sku);

            return price == null
                ? OptionalLong.empty()
                : OptionalLong.of(price);
        }
    }

    // Fake write adapter.
    static final class MemoryStore implements QuoteStore {
        private final List<Quote> saved = new ArrayList<>();

        @Override
        public void save(Quote quote, Instant createdAt) {
            Objects.requireNonNull(quote);
            Objects.requireNonNull(createdAt);
            saved.add(quote);
            // Example does not yet persist createdAt in a record.
        }

        int savedCount() {
            return saved.size();
        }
    }

    public static void main(String[] args) {
        PriceCatalog catalog = new MemoryCatalog(
            Collections.singletonMap("BOOK-1", 1_000L)
        );

        MemoryStore store = new MemoryStore();

        Clock fixedClock = Clock.fixed(
            Instant.parse("2026-01-01T00:00:00Z"),
            ZoneOffset.UTC
        );

        QuoteService service = new QuoteService(
            catalog,
            store,
            fixedClock
        );

        Quote quote = service.issueQuote(
            new QuoteRequest("BOOK-1", 3),
            new DiscountPolicy(1_000)
        );

        System.out.println(quote.subtotalCents); // 3000
        System.out.println(quote.discountCents); // 300
        System.out.println(quote.totalCents);    // 2700
        System.out.println(store.savedCount());  // 1
    }
}
```

### Responsibility Analysis

- `QuoteRequest`, `DiscountPolicy`, `PricingInput`, and `Quote` are **data**.
- `PricingRules.price` is the **computation**: it does not accept a database client, clock, or store.
- `QuoteService` reads the unit price, creates a snapshot, invokes the core, and persists the result.
- `MemoryCatalog` and `MemoryStore` are simply **port implementations** for illustration/testing.
- `Clock.fixed(...)` allows tests not to depend on the current time.

### Limitations of the Example

This is a lesson on separating responsibilities, **not a production-ready commercial system**:

1. On invalid data, `PricingRules` throws `IllegalArgumentException`; `long` overflow in multiplication produces `ArithmeticException`. Larger systems may choose **structured error types**.
2. `MemoryStore` only keeps `Quote`; the timestamp parameter is accepted but not yet stored in a durable record.
3. The price is read at one point in time; the example lacks transactions, versioning, or price-locking mechanisms.
4. There is no authorization, idempotency, retry handling, networking, or detailed error reporting.
5. Copying the catalog `Map` only freezes the structure/`Long` values in the example; a real DB adapter has more complex behavior.

**Those limitations belong to the execution boundary and product contract**, not a reason to push all I/O into the pricing function.

## 14. Testing Pure Calculations Without Mocks

Using the `PricingApplication` class defined above:

```java
PricingApplication.PricingInput input =
    new PricingApplication.PricingInput(
        "BOOK-1", 3, 1_000L
    );

PricingApplication.DiscountPolicy policy =
    new PricingApplication.DiscountPolicy(1_000);

PricingApplication.Quote quote =
    PricingApplication.PricingRules.price(input, policy);

if (quote.subtotalCents != 3_000L) {
    throw new AssertionError("Subtotal mismatch");
}

if (quote.discountCents != 300L) {
    throw new AssertionError("Discount mismatch");
}

if (quote.totalCents != 2_700L) {
    throw new AssertionError("Total mismatch");
}
```

This illustrative test is placed in the same package as `PricingApplication`, where the example's package-private nested classes and fields are accessible.

No database, HTTP client, server, or clock initialization is needed. The calculation is tested solely via **inputs and outputs**.

### Testing Boundary Cases

For the pricing problem, you should check:

- `quantity == 1`, large valid quantities.
- Quantity `0` or negative.
- Negative unit price.
- Discount rates `0`, `10_000`, and out-of-range values.
- Overflow in `long` multiplication.
- Rounding rules when the amount is not divisible by `10_000`.
- Non-negative result that does not exceed the subtotal before discount.

Properties that can be tested:

\[
0 \le discountCents \le subtotalCents
\]

\[
0 \le totalCents \le subtotalCents
\]

under the condition of valid inputs and non-overflowing arithmetic.

**A finite set of cases does not prove all properties in general.** Combine this with reasoning from the formula, domain type constraints, and property-based testing where appropriate.

## 15. Testing Use Cases with Fake Adapters

Using the same example, we test the **orchestration order** and **side effects on the write port** without needing a real DB:

```java
PricingApplication.PriceCatalog catalog =
    new PricingApplication.MemoryCatalog(
        java.util.Collections.singletonMap(
            "BOOK-1", 1_000L
        )
    );

PricingApplication.MemoryStore store =
    new PricingApplication.MemoryStore();

java.time.Clock fixedClock = java.time.Clock.fixed(
    java.time.Instant.parse("2026-01-01T00:00:00Z"),
    java.time.ZoneOffset.UTC
);

PricingApplication.QuoteService service =
    new PricingApplication.QuoteService(
        catalog, store, fixedClock
    );

PricingApplication.Quote quote = service.issueQuote(
    new PricingApplication.QuoteRequest("BOOK-1", 3),
    new PricingApplication.DiscountPolicy(1_000)
);

if (quote.totalCents != 2_700L) {
    throw new AssertionError("Wrong quote");
}

if (store.savedCount() != 1) {
    throw new AssertionError("Quote was not saved");
}
```

Benefits:

- Runs the **real application service**, replacing dependencies with fakes.
- Uses a **fixed clock** so tests are reproducible.
- Can verify store calls by count, data, and timestamp (if the fake records full details).

**However, fakes do not prove** that SQL is correct, real transactions are safe, or infrastructure timeouts are handled. Therefore, stratify tests:

```text
Pure unit tests     -> input/output rules
Use-case tests      -> orchestration with intentional fakes/mocks
Integration tests   -> real repository/API/transaction
End-to-end tests    -> critical system flows
```

There is no need to mock arithmetic multiplication or a pure function just to make tests look like OOP tests.

## 16. Business Errors Should Be Represented at the Right Level

`Optional<T>` expresses **whether a value is present or absent**, but does not say **why**. A quoting use case can fail because:

- SKU does not exist.
- Invalid quantity.
- Negative price or out-of-range discount rate.
- Storage failure.
- Authorization failure.

For a computation with multiple expected failure modes, you can use:

```text
validate : RawRequest -> Result<ValidRequest, ValidationError>
price    : ValidRequest × Policy -> Result<Quote, PricingError>
```

A Java 17+ sketch using a sealed sum type:

```java
sealed interface PricingResult
    permits Priced, Rejected {}

record Priced(long totalCents)
    implements PricingResult {}

record Rejected(String code)
    implements PricingResult {}
```

From there, a pure function can return `Rejected("INVALID_QUANTITY")` instead of throwing an exception for **expected** business errors.

**Do not collapse all infrastructure errors into `Optional.empty()`.** If the DB loses connection and the adapter returns empty, the system may mistakenly assume the product does not exist. The boundary must distinguish valid absence from timeouts, database errors, and orchestration failures.

## 17. Keep Data Close to Domain Types

A method taking multiple numbers is error-prone:

```java
static long compute(long price, long quantity, long rate);
```

If the numbers carry different meanings, create a value object:

```java
final class DiscountInput {
    final long subtotalCents;
    final int discountBasisPoints;

    DiscountInput(
        long subtotalCents,
        int discountBasisPoints
    ) {
        this.subtotalCents = subtotalCents;
        this.discountBasisPoints = discountBasisPoints;
    }
}
```

Benefits:

1. Field names clarify units and roles.
2. Invariants can be checked at the constructor/factory.
3. Easy to create snapshots and tests.
4. When swapping formulas, callers do not need to know the order of unnamed numbers.

**Avoid passing the entire `ApplicationContext`** containing database, logger, HTTP client, cache, and all configuration into a core function. A single giant parameter can hide **many real dependencies**, even though the signature has only one argument.

## 18. Object Methods Can Certainly Be Pure Computations

There is no need to place every formula into a `static UtilityClass`. A value object can contain behavior that depends solely on its own value.

```java
final class Temperature {
    private final double celsius;

    Temperature(double celsius) {
        this.celsius = celsius;
    }

    double fahrenheit() {
        return celsius * 9.0 / 5.0 + 32.0;
    }
}
```

`fahrenheit()` does not mutate the object or perform I/O.

A transformation returning a new object:

```java
final class Point {
    final int x;
    final int y;

    Point(int x, int y) {
        this.x = x;
        this.y = y;
    }

    Point translate(int dx, int dy) {
        return new Point(
            Math.addExact(x, dx),
            Math.addExact(y, dy)
        );
    }
}
```

**When to place a method inside a value object?** When it is behavior tightly coupled to the invariants of that value itself.

**When to separate a policy?** When there are multiple calculation strategies that vary independently of the data structure or when a policy needs to be shared across multiple domains.

## 19. Higher-Order Functions Bridge the Two Worlds

Java has `Function<A,B>`, `Predicate<T>`, `Supplier<T>`, `Consumer<T>`, and other functional interfaces. An object can **accept a function as a policy**:

```java
import java.util.function.Function;

final class DisplayService {
    private final Function<String, String> formatter;

    DisplayService(Function<String, String> formatter) {
        this.formatter = formatter;
    }

    String display(String rawName) {
        return formatter.apply(rawName);
    }
}
```

Wiring:

```java
DisplayService service =
    new DisplayService(String::trim);

System.out.println(service.display("  An  ")); // An
```

- The object encapsulates the **chosen policy**.
- The function expresses the transformation.
- If the formatter is pure and the object has no mutable state, `display` can be pure with respect to `rawName`.

### Yet `Function` Does Not State Domain Meaning

If an SKU normalization policy has clear invariants and responsibilities, sometimes a named interface is better:

```java
@FunctionalInterface
interface SkuNormalizer {
    String normalize(String raw);
}
```

Do not create a dedicated interface for every `String::trim`; nor should you use `Function<String,String>` to disguise the fact that a callback is actually **a network call**.

## 20. Composing Transformations with `Function`

Given three functions:

```java
import java.util.Locale;
import java.util.function.Function;

Function<String, String> trim = String::trim;
Function<String, String> uppercase =
    s -> s.toUpperCase(Locale.ROOT);
Function<String, Integer> length = String::length;
```

We have:

```java
Function<String, Integer> normalizedLength =
    trim.andThen(uppercase).andThen(length);

System.out.println(
    normalizedLength.apply("  fp  ")
); // 2
```

Model:

\[
A \xrightarrow{f} B \xrightarrow{g} C
\]

The output of the previous function becomes the input of the next. With pure callbacks, results are easy to reason about by value.

**Do not confuse composition with I/O orchestration.** A `Function<String,User>` calling a DB and a `Function<User,Boolean>` sending an email still have side effects; using `andThen` does not automatically provide transactions, timeouts, or retries.

Name and separate effectful actions in an explicit use case when behavior needs to be controlled.

## 21. `Stream.map` for Snapshots, Repositories at the Boundary

Suppose a service has loaded a list of data:

```java
java.util.List<ProductSnapshot> products =
    repository.loadProducts();
```

`repository` is a hypothetical infrastructure dependency, while `ProductSnapshot` is the value object from earlier in the lesson.

Then we can transform:

```java
java.util.List<String> skus = products.stream()
    .map(ProductSnapshot::sku)
    .filter(sku -> !sku.isEmpty())
    .collect(java.util.stream.Collectors.toList());
```

With immutable data and pure callbacks, this is an easily testable transformation pipeline.

However:

```java
java.util.List<Long> prices = skus.stream()
    .map(repository::loadPriceFromDatabase)
    .collect(java.util.stream.Collectors.toList());
```

brings a DB effect into `map`. Java allows it, but you must consider:

- It may trigger **N queries** instead of one batch query.
- Lazy evaluation affects when data is read.
- `parallelStream` can cause concurrent queries and connection pool contention.
- Errors and timeouts can be obscured inside a short expression.

An application service can read needed data in batches, build snapshots, and use pure transformations for subsequent calculations.

## 22. Lazy Evaluation: Constructing an Action Differs from Running It

`Supplier<T>` can represent a deferred computation:

```java
java.util.function.Supplier<Long> deferred =
    () -> expensiveCalculation();
```

`expensiveCalculation()` is a hypothetical method. When creating `deferred`, the body has not run yet; each call to `deferred.get()` may re-execute the computation. **A plain thunk does not automatically memoize.**

An example with `Optional`:

```java
String value = optional.orElse(readFromNetwork());
```

Assume `optional` is `Optional<String>` and `readFromNetwork()` returns `String`. Java **evaluates the argument** before calling `orElse`, so it may read the network even when the Optional already has a value.

To read only when absent:

```java
String value = optional.orElseGet(
    () -> readFromNetwork()
);
```

**Deferring does not make I/O pure.** It only changes *when* it executes. When retries/backoff or asynchrony are involved, the boundary must manage those mechanisms.

## 23. Isolated Mutation Differs from Absolutely Forbidden Mutation

A Java collector often uses a mutable buffer to gather results:

```java
java.util.List<Integer> doubled =
    source.stream()
        .map(n -> n * 2)
        .collect(java.util.stream.Collectors.toList());
```

`source` is a hypothetical collection of integers. Having `collect` use internal mutation **does not contradict** the caller seeing a transformation that produces new result data, as long as mutable state is not shared and does not violate the contract.

Conversely, a callback modifying the source list during traversal:

```java
// Not recommended:
// source.stream().map(n -> {
//     source.add(n);
//     return n * 2;
// });
```

can violate Stream's non-interference requirement, causing exceptions or unpredictable behavior.

The right distinction is:

```text
Local mutation, clearly owned by one component
    can be a valid implementation detail.

Shared mutation, hidden behind supposed pure rules
    makes reasoning and concurrency difficult.
```

**You do not need “zero mutation” at every layer.** You need to control where mutation lives, who owns it, and whether outputs are unintentionally shared.

## 24. Transactions and TOCTOU Are Not Solved by Pure Functions

**TOCTOU** (*time of check to time of use*) is the gap between checking state and using the check result, during which external state can change.

Ordering example:

```text
T1: Read inventory quantity = 5
T2: Pure function canAllocate(5, 4) returns true
T3: Another transaction reserves 3 items
T4: Decrement 4 items based on the stale snapshot
```

The pure function is **correct for the data at T2**, but does not guarantee sufficient stock remains at T4.

An infrastructure solution is a **conditional update**:

```sql
UPDATE inventory
SET available = available - :quantity
WHERE sku = :sku
  AND available >= :quantity;
```

After the statement, the application must check the **number of affected rows**. If the update fails, stock may be insufficient or the SKU may not exist; distinguish these according to the business contract.

When multiple tables must change together, a transaction or appropriate consistency strategy is needed. In distributed systems, sagas, outboxes, or other specialized mechanisms may be required.

**The functional core computes a decision on data; the imperative shell must execute the decision safely when the world changes.** This is a crucial boundary that must not be obscured by the word “pure.”

## 25. Retries and Idempotency Belong to the Execution Boundary

Calling a pure function again creates no side effects:

```java
static long twice(long x) {
    return Math.multiplyExact(x, 2);
}
```

But resending a command:

```java
paymentGateway.charge(card, amount);
```

can charge multiple times if the provider does not support **idempotency**. `paymentGateway`, `card`, and `amount` are hypothetical infrastructure values.

If the payment request times out, the client may **not know whether the transaction succeeded**. Retrying a write command is different from recomputing a value.

The application needs to:

1. Identify which commands can be **safely repeated**.
2. Use an **idempotency key** when the API/provider supports it.
3. Persist and query state according to the transaction contract.
4. Distinguish failures **before applying the command** from **unknown whether the command was applied**.
5. Limit retries, backoff, and timeouts to avoid unintended load.

A pure function can construct **command data** such as `ChargeRequest`; the gateway/service object manages **sending and reconciling commands**.

A configurable interface:

```java
interface PaymentGateway {
    Receipt charge(ChargeRequest request);
}
```

`Receipt` and `ChargeRequest` are illustrative domain types. The interface clarifies the boundary, but **does not automatically make `charge` idempotent**.

## 26. Time Is Data When Deciding; an Effect When Fetching

An expiration rule using the system clock directly:

```java
static boolean expired(java.time.Instant deadline) {
    return java.time.Instant.now().isAfter(deadline);
}
```

is hard to test at boundary timestamps because the result depends on the exact time of execution.

Make `now` an input:

```java
static boolean expired(
    java.time.Instant deadline,
    java.time.Instant now
) {
    // Reaching the exact deadline is considered expired.
    return !now.isBefore(deadline);
}
```

The program shell receives `Clock` via constructor and reads the data:

```java
java.time.Instant now = clock.instant();
boolean isExpired = expired(deadline, now);
```

`clock` and `deadline` are variables supplied by the application layer.

In tests:

```java
java.time.Clock fixed = java.time.Clock.fixed(
    java.time.Instant.parse("2026-12-01T09:00:00Z"),
    java.time.ZoneOffset.UTC
);

java.time.Instant now = fixed.instant();
```

Thus, the same inputs yield the same decision. **The clock is an environmental source at the boundary; `Instant` is a value in the core.**

The same applies to randomness: a rule can receive a pre-generated random value, while choosing `SecureRandom` or another generator belongs to the boundary and security requirements.

## 27. Security and Authorization: The Core May Decide, the Boundary Must Enforce

An authorization rule can be expressed as a pure function:

```java
final class PermissionInput {
    final boolean active;
    final boolean resourceOwner;

    PermissionInput(boolean active, boolean resourceOwner) {
        this.active = active;
        this.resourceOwner = resourceOwner;
    }
}

static boolean allowed(PermissionInput input) {
    return input.active && input.resourceOwner;
}
```

If the input is a trusted snapshot, the decision is easy to test.

However, an application **cannot merely check in the UI** and allow direct writes on the backend. A trusted boundary must:

- Authenticate identity and data origin.
- Read appropriate permissions or state.
- Perform checks right where enforcement authority exists.
- Handle state or permission changes with required consistency.
- Write audit logs if needed and avoid leaking data via error messages.

**A pure policy does not protect data paths or prevent forged requests on its own.** It is one part of security design, not the entire enforcement mechanism.

## 28. Asynchrony: `thenApply` and `thenCompose` Have Different Roles

Java provides `CompletableFuture<T>` to represent a task completing at a later time. A boundary can return a Future:

```java
interface CustomerGateway {
    java.util.concurrent.CompletableFuture<Customer> load(String id);
}
```

`Customer` is a hypothetical domain type.

After the data is read, a transformation:

```java
java.util.concurrent.CompletableFuture<String> name =
    gateway.load("u1")
        .thenApply(Customer::displayName);
```

`gateway` is a dependency object; if `displayName` is a pure method, this is a transformation of the **result value**.

When chaining another async task:

```java
java.util.concurrent.CompletableFuture<Quote> quoteFuture =
    gateway.load("u1")
        .thenCompose(customer -> quoteGateway.create(customer));
```

`quoteGateway` and `Quote` are illustrative components. `thenCompose` handles a callback returning `CompletableFuture<Quote>` and avoids nested Futures.

| Method | Callback | Meaning |
| --- | --- | --- |
| `thenApply` | `T -> U` | Transform result |
| `thenCompose` | `T -> CompletableFuture<U>` | Chain asynchronous work |
| `thenAccept` | `Consumer<T>` | Perform an action |
| `exceptionally` | `Throwable -> T` | Provide recovery strategy per contract |

A callback can have side effects even inside `thenApply`. Meanwhile, execution threads, scheduling, executors, and error propagation must be managed according to the **actual Future contract**, not inferred solely from function types.

**Deferred and asynchronous do not mean pure.** The application shell is responsible for timeouts, cancellation, retries, transactions, and observing effectful results.

## 29. When Stateful Objects Are the Right Choice

A `ConnectionSession` object with a lifecycle may need mutable state, whereas a `Money` value object should be immutable. Both needs are valid:

```text
State with clear lifecycle:
  connection, session, cache, owned accumulator

Values for computation:
  request, snapshot, policy, decision, result
```

The issue is not “whether mutation exists,” but:

- Who has the right to modify state?
- How many places hold a reference?
- Can state change between two decision steps?
- Is synchronization across multiple threads required?
- Do callers see effects through a contract or get surprised?

A class holding `private` mutable state can have good encapsulation, but **`private` alone does not make it thread-safe or free of side effects**.

A `final` value object can still point to a mutable `List`; hence defensive copying and invariants must be considered, not just keywords.

## 30. Two Symmetric Anti-Patterns

### God Service: Everything Is a Method on One Object

```java
class EverythingService {
    // pricing, tax, audit, network, DB, auth,
    // notification, cache, timeout, report...
}
```

A class carrying too many responsibilities is hard to test, hard to change, and prone to spreading dependencies.

### God Function: One Function Receiving the Whole Application

```java
static Result process(WholeApplicationContext ctx) {
    // Reads everything from ctx.
    return null;
}
```

This is pseudocode: `Result` and `WholeApplicationContext` are not defined. A single parameter does not make a function pure if `ctx` contains a DB client, logger, clock, cache, and mutable state.

### A Sensible Split

```text
PricingRules       -> pure formulas/decisions
AuthorizationRule  -> permission decisions on data
PriceCatalog       -> unit price data contract
QuoteStore         -> quote persistence contract
QuoteService       -> coordinating use case
```

There is no need to create a class for every `+` operation, nor an interface for every single-use implementation. Split by **responsibilities, effect boundaries, and independent rates of change**.

## 31. Roadmap for Refactoring a System That Mixes Responsibilities

You do not have to replace the entire architecture at once. A small, safe roadmap:

1. **Identify a use case** that is hard to test, e.g., pricing coupled with DB access.
2. **Map the data flow**: request → read state → decide → write.
3. **Note environmental dependencies**: time, config, random, database, network.
4. **Create value objects/snapshots** for the data needed by calculations.
5. **Extract formulas** into functions with clear inputs/outputs.
6. **Write tests for pure functions** based on cases and domain rules.
7. **Keep the old class as the coordinating shell**, calling the pure function inside.
8. **Inject dependencies** into the constructor where fakes are needed.
9. **Add use-case tests** verifying orchestration with fakes.
10. **Keep or add integration tests** for DB/API/transactions.
11. **Measure performance and complexity**, avoiding premature optimization.
12. **Split further only when there is clear benefit**; do not refactor just to increase the count of classes or lambdas.

```mermaid
flowchart TD
    A["Mixed method"] --> B["Extract input snapshot"]
    B --> C["Extract pure function"]
    C --> D["Test by input/output"]
    D --> E["Service orchestrates ports"]
    E --> F["Fakes and integration tests"]
```

### Why Prioritize Extracting Formulas First?

Because this is usually a **low-risk, immediate-benefit** step: learners understand business rules independently, while existing I/O behavior remains easy to observe. There is no need to build a new dependency injection framework.

## 32. Design Trade-offs Table

| Choice | Benefits | Costs and limitations |
| --- | --- | --- |
| Pure calculation core | Fast testing, reusable, easy to reason about | Must provide data and policies explicitly |
| Object adapters for I/O | Manage resources, timeouts, lifecycles | Require adapter/infrastructure tests |
| Constructor injection | Easy fakes, visible dependencies | Can have many parameters if class has too many responsibilities |
| Immutable value objects | Reduce shared-state bugs | Data copying, considerations for nested objects |
| `Optional<T>` | Clearly expresses expected absence | Does not contain error reasons |
| `Result<T,E>` or sum types | Structured business errors | Requires extra types and handling conventions |
| `Function<A,B>` as policy | Composition, fewer unnecessary classes | Can obscure domain names and semantics |
| Pure instance methods | Behavior close to value object | Can bloat class if all policies are stuffed in |
| Stream/Collector | Concise pipelines, easy transformations | Must understand laziness, stateful operations, effects |
| Core/shell separation | Rules decoupled from DB/HTTP | Does not automatically solve transactions or concurrency |
| Async future | Describes later-completing results | Scheduling, exceptions, and cancellation have their own complexity |

**The measure of quality** is not the number of classes or lambdas. Ask yourself: can rules be tested without a database? is it clear where side effects occur? can infrastructure APIs change without editing formulas? are business errors distinguished from technical errors?

## 33. Common Misconceptions

| Misconception | Accurate understanding |
| --- | --- |
| “You must choose between OOP and FP.” | You can use objects to manage boundaries and functions for transformations. |
| “Every method in a class is impure.” | Methods on immutable value objects can be pure. |
| “`static` or lambdas guarantee pure functions.” | Syntax does not eliminate state and I/O. |
| “Passing a repository into a function makes it FP.” | The function still has effects if it calls the repository. |
| “Encapsulating in an object removes all side effects.” | Encapsulation only manages I/O; it does not eliminate it. |
| “`final` and records provide deep immutability.” | Nested objects can still be mutable. |
| “Computing from a snapshot prevents overselling.” | Transactions and concurrency checks are still required. |
| “DI makes a service pure.” | DI makes dependencies explicit; it does not turn I/O into pure computation. |
| “`Optional.empty()` is a catch-all error for every situation.” | It only represents absence of a value, carrying no reason. |
| “A `Function` in a Stream is always stateless.” | Callbacks can mutate state or call services. |
| “Every write command can be retried like re-evaluating a math function.” | Write commands may not be idempotent. |
| “No mutation is allowed in an FP program.” | Mutation isolated at boundaries/accumulators still has a role. |
| “Every helper needs an interface and adapter.” | Abstraction must deliver practical value. |
| “A functional core is enough to make a system correct.” | Infrastructure still handles security, transactions, concurrency, and failures. |

## 34. Exercises and Sample Solutions

### Exercise 1. Classify Tasks

Given operations: fetching price from DB, calculating total, saving a quote, reading the clock, deciding VIP customer status from known data.

**Answer:** Fetching price, saving a quote, and reading the clock belong to the effectful boundary. Calculating the total and deciding VIP status on **explicit validated data** can reside in the functional core.

### Exercise 2. Is a `static` Function Guaranteed to Be Pure?

```java
static boolean available(String sku) {
    return database.count(sku) > 0;
}
```

**Answer:** No. The function reads the database (external dependency), even though it is `static`. It can be split:

```java
static boolean available(int availableQuantity) {
    return availableQuantity > 0;
}
```

However, when to read and how to decide writes must still be handled at the boundary.

### Exercise 3. Turn Time Dependency into Data

From:

```java
static boolean expired(java.time.Instant deadline) {
    return java.time.Instant.now().isAfter(deadline);
}
```

Express the policy “reaching the exact deadline counts as expired.”

**Answer:**

```java
static boolean expired(
    java.time.Instant deadline,
    java.time.Instant now
) {
    return !now.isBefore(deadline);
}
```

The caller reads `now` via `Clock` at the boundary, allowing tests to fix the timestamp.

### Exercise 4. Pure Method on a Value Object

Write `Money.add` without mutating `this` or `other`.

**One answer:**

```java
Money add(Money other) {
    return new Money(
        Math.addExact(this.cents, other.cents)
    );
}
```

Assume this is placed in a `Money` class with a `cents` field and an appropriate constructor.

### Exercise 5. Why Not `new JDBC` Inside a Service?

```java
class BillingService {
    private final Repository repository = new JdbcRepository();
}
```

**Answer:** The orchestration is hardwired to the implementation and resource creation, making it hard to use fakes in tests. Inject the `Repository` interface via the constructor and instantiate `JdbcRepository` at the composition root.

### Exercise 6. What Can Be Tested Without Mocks?

A calculation `subtotal = unitPrice * quantity` receiving valid data.

**Answer:** Test the pure function directly with inputs/outputs. No need to mock network, DB, logger, or clock.

### Exercise 7. Inventory Changes After Checking

`canAllocate(5,4)` returns `true`, but another transaction takes the stock before saving.

**Answer:** The result is correct for the snapshot, not yet safe for execution. Conditional updates, optimistic locking, or appropriate transactions are needed at the boundary.

### Exercise 8. Does `Optional` Describe Errors Adequately?

A repository returns empty both when an SKU does not exist and when the DB loses connection.

**Answer:** Poor design if the two cases must be distinguished. Use empty for expected absence; DB failures must be reported or converted into labeled error types.

### Exercise 9. Is a `final List` Immutable?

```java
final java.util.List<String> values =
    new java.util.ArrayList<>();

values.add("A");
```

**Answer:** The list contents can still change. `final` only forbids reassigning the variable reference; if a snapshot is needed, copy and protect the structure.

### Exercise 10. Is a Callback a Value or an Action?

A `Function<String,String>` callback that only trims and a callback that sends an HTTP request both have return type `String`. Are they identical in purity?

**Answer:** No. Function types do not classify effects. The HTTP-sending callback depends on the environment and typically has side effects, needing management as a boundary.

### Exercise 11. Payment Retry

A client times out after sending a `charge` command and does not know whether the transaction succeeded. Can it retry unconditionally?

**Answer:** No. You need an idempotency policy, request keys, and state reconciliation per the provider API.

### Exercise 12. `thenApply` or `thenCompose`?

One function maps `User -> String`; another returns `User -> CompletableFuture<Quote>`. How do you chain them after `CompletableFuture<User>`?

**Answer:** Use `thenApply` for `User -> String`, and `thenCompose` for the function returning a Future to avoid nested Futures. Both can still contain effectful callbacks depending on implementation.

### Exercise 13. When Are Too Many Interfaces Unnecessary?

A CLI reads a small file, filters positive numbers, and prints the result. Is it mandatory to create multiple Clean Architecture layers?

**Answer:** No. You can separate pure parse/filter functions and a CLI class orchestrating reading/printing. Only add ports/adapters if they clarify real variations or testing/infrastructure needs.

### Exercise 14. Data or Action?

A command needs to “send a notification after saving the transaction.” Should `PricingRules` send the notification directly?

**Answer:** No, if `PricingRules` is the pure core. The core can return **decision/event data** such as `NotificationRequested`; the application boundary is responsible for saving the transaction, dispatching the event, retrying, and ensuring notifications are not lost or duplicated per contract.

### Exercise 15. Immutability Does Not Solve Everything

There is an immutable `CustomerSnapshot`, but the value was fetched from the DB 20 minutes earlier. Does a decision function based on that snapshot necessarily reflect current policy?

**Answer:** No. Immutability only means data is not modified after creation. **Freshness and consistency** of the snapshot are infrastructure and data policy responsibilities.

## 35. Checklist for Applying in Java Projects

Before writing or refactoring a use case, check:

1. **What side effects exist?** DB, HTTP, filesystem, clock, random, queue, logging?
2. **Who owns resources?** Which objects manage lifecycles, connections, and closing resources?
3. **Which rules only need data?** Can they become `A -> B` or `(A,Policy) -> Result`?
4. **Are inputs explicit?** Is global mutable state being read from inside the core?
5. **Are snapshots complete and valid?** Are validation and data freshness required?
6. **Are value objects immutable as required?** Do collections need defensive copies?
7. **Do classes/interfaces have clear responsibilities?** Or is there a God Service?
8. **Is a port really needed?** Or is a concrete class simple enough?
9. **Does constructor injection reveal dependencies?** Are there signs of mixed duties?
10. **Are business errors separated from infrastructure errors?** Are `Optional`, `Result`, and exceptions used properly?
11. **Are there transactions or TOCTOU risks?** Who guarantees conditions still hold at write time?
12. **Do retries and idempotency have policies?** Can a write command be applied twice?
13. **Can callbacks in Streams/Futures have effects?** Do they depend on execution order or count?
14. **Where are clocks and randomness created?** Do rules receive input values for deterministic testing?
15. **Are test levels sufficient?** Core, application with fakes, integration, and E2E?
16. **Is there asynchronous processing?** Who manages executors, timeouts, and cancellation?
17. **Is authorization enforced at a trusted boundary?** Is there a false assumption that UI checks suffice?
18. **Is the architecture over-abstracted?** Would a pure helper and a small service suffice?
19. **Has performance been measured?** Avoid drawing conclusions from class count, lambda count, or Streams.
20. **Is the data flow easy to follow?** `I/O -> snapshot -> transform -> result -> I/O`.

**Conclusion:** Objects and functions are two complementary tools. **Objects** encapsulate resources, stateful lifecycles, adapters, and action coordination; **pure functions** take prepared data and return transformations, decisions, or structured business errors. The *functional core, imperative shell* model keeps an easy-to-reason-about zone inside, with I/O and controlled mutation outside. However, a pure core does not automatically create transactions, idempotency, or snapshot freshness; boundaries themselves must enforce those guarantees. When responsibilities are properly placed and unnecessary abstraction layers are avoided, a Java system can leverage both **OOP's encapsulation** and **FP's composition, immutability, and testability**.
