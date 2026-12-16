# Incremental Refactoring and Preserving Existing Application Behavior

## 1. From Object-Oriented Applications to Functional Style: No Need to Rewrite Everything

A long-lived Java application typically has services, repositories, controllers, mutable domain objects, callbacks, transactions, and numerous external API calls. When adopting Functional Programming (FP), it is tempting to draft a grand plan: turn every `for` loop into a Stream, convert every class into a `record`, delete setters, use `Optional` everywhere, and push all logic into `map`/`flatMap`.

However, **rewriting the entire architecture is not a prerequisite for benefiting from functional thinking**. In many systems, a safer and more effective path is:

1. Identify the **external behavior that must be preserved**.
2. Build tests strong enough to detect behavioral changes.
3. Locate a small piece of calculation logic that can be separated from I/O.
4. Turn that piece into an **input → output** transformation with a clear contract.
5. Keep existing object-oriented classes and integration points intact.
6. Introduce changes incrementally in measurable, reversible, or isolated steps.
7. Expand only when test and operational evidence confirms safety.

This lesson belongs to the **Object-Oriented Integration** chapter of the **FUNCTIONAL_PROGRAMMING** module. The module's aim is understanding functional programming at the language-model level: pure functions, immutable data, higher-order functions, composition, recursion, lazy evaluation, side effects, Functor/Monad, and software design trade-offs. Here, the focus is **bringing those ideas into existing OOP applications without breaking contracts already in use**.

Examples use Java 17 and JUnit 5. Each snippet is introduced within a specific scope; test classes in later sections reference the domain model defined earlier.

### Learning Outcomes

After this lesson, you can:

- Distinguish **return-value equivalence** from **observable behavioral equivalence**.
- Write *characterization tests* to capture a legacy system's behavior before refactoring.
- Separate a calculation core from an I/O-coordinating shell while preserving effect ordering.
- Detect risks when changing collections, records, exceptions, arithmetic, time, concurrency, or callback evaluation timing.
- Use seams, interfaces, and adapters to replace parts incrementally without altering public APIs.
- Compare two implementations on identical data, roll out via canary/feature flags, and keep rollback paths.
- Recognize **when not to refactor** or when to separate business changes from structural changes.

## 2. What Does “Preserving Behavior” Actually Preserve?

Two implementations can have very different code yet remain equivalent to important callers. We must state explicitly the **observation set** that refactoring must preserve.

For a service method, the observation set can include:

| Observable | Examples |
| --- | --- |
| Return value | Totals, DTOs, result lists |
| Error types and contents | `IllegalArgumentException`, domain error codes, messages |
| Timing of errors | Before or after writing data |
| Side effects | DB writes, emitted events, HTTP calls, audit logs |
| Order of side effects | Saving before notifying or vice versa |
| Execution counts | Whether retries write duplicates |
| Object state | Whether setters are called, whether objects mutate in place |
| Data ordering | Lists, iteration order, tie-breaking rules |
| API contract | Return types, checked exceptions, nullability, modifiability |
| Operational behavior | Transactions, locks, timeouts, retries, concurrency |

Comparing only `expectedTotal.equals(actualTotal)` can miss a new version **sending emails twice**, **writing to the DB after notifying**, or **throwing an error later after mutating state**.

### 2.1. Observational Equivalence

We can express the idea as:

```text
Legacy(input, environment)
             │
             ▼
      return/error + effects

Refactored(input, environment)
             │
             ▼
      return/error + effects

Requirement:
  observable(Legacy) ≡ observable(Refactored)
```

The symbol `≡` denotes **equivalence under the application contract**, not necessarily identical internal steps line by line.

For example, two versions can differ in temporary variables, loop constructs, or internal object allocations. They do not need identical execution time down to the nanosecond. Yet if **deadlines, timeouts, or event emission order** are public requirements, those properties must be included in the contract.

### 2.2. Not Every Legacy Behavior Should Be Kept Forever

Legacy applications may contain bugs, such as `long` overflow in money additions or inconsistent timezones. There are two distinct tasks:

- **Behavior-preserving refactoring:** changing structure without intentionally changing results/contracts.
- **Bug fixing or business changes:** changing behavior deliberately per controlled requirements.

Do not mix both changes in a single commit and lose track of where differences came from. A sound workflow **records old behavior, extracts calculations, and refactors structure first**, then performs business changes with dedicated tests and acceptance criteria.

## 3. Running Example: Object-Oriented `CheckoutService`

Suppose we have a service accepting a list of order lines, computing totals, persisting the total, and publishing an event.

### 3.1. Data Types and Effect Ports

```java
import java.util.List;
import java.util.Objects;

record OrderLine(
    String sku,
    int quantity,
    long unitPriceVnd
) {}

record Quote(
    long subtotalVnd,
    long discountVnd,
    long totalVnd
) {}

interface OrderStore {
    void save(String orderId, long totalVnd);
}

interface OrderEvents {
    void accepted(String orderId, long totalVnd);
}
```

Records here simply present data concisely; **the legacy app is not required to already use records**. In real projects, keep existing entities/DTOs and convert to **internal** value objects at appropriate seams.

### 3.2. Initial Service Version

```java
final class LegacyCheckoutService {
    private final OrderStore store;
    private final OrderEvents events;

    LegacyCheckoutService(
        OrderStore store,
        OrderEvents events
    ) {
        this.store = Objects.requireNonNull(store);
        this.events = Objects.requireNonNull(events);
    }

    Quote checkout(
        String orderId,
        List<OrderLine> lines,
        boolean vip
    ) {
        Objects.requireNonNull(orderId, "orderId");
        Objects.requireNonNull(lines, "lines");

        long subtotal = 0L;

        for (OrderLine line : lines) {
            if (line.quantity() <= 0) {
                throw new IllegalArgumentException(
                    "quantity must be positive"
                );
            }

            long lineAmount =
                line.unitPriceVnd() * line.quantity();

            subtotal += lineAmount;
        }

        long discount = vip ? subtotal / 10L : 0L;
        long total = subtotal - discount;

        Quote quote = new Quote(
            subtotal,
            discount,
            total
        );

        store.save(orderId, quote.totalVnd());
        events.accepted(orderId, quote.totalVnd());

        return quote;
    }
}
```

Inside one method there are **two kinds of responsibility**:

1. **Computing/validating numbers** using local variables.
2. **Performing I/O** via `store` and `events`.

Mixing both does not automatically make the program wrong. However, it forces tests of the calculation to set up effectful dependencies and risks changing write ordering whenever algorithms change.

### 3.3. Behaviors Worth Recording Before Changing Anything

With the current code:

- `quantity <= 0` is rejected with `IllegalArgumentException` and a fixed message.
- There is no separate check `unitPriceVnd >= 0`; negative prices enter the calculation.
- `long` multiplication and addition have **no overflow checks**.
- VIP discount uses **integer division `subtotal / 10L`**, truncating toward zero per Java semantics.
- `Quote` is constructed **before** persisting data.
- `store.save` runs before `events.accepted`.
- If `store.save` throws an exception, `events.accepted` does not run.
- If `events.accepted` throws an exception, `store.save` has already been called, and the method does not return a Quote normally.
- An empty `List` is accepted and yields zero total.
- A `null` element inside the List triggers `NullPointerException` at `line.quantity()`.

These are **observable behaviors or boundary conditions to verify**. They are not automatically ideal business policies. During refactoring, avoid silently “improving” them without a separate decision.

## 4. Build a Change Map Before Writing Code

A small table helps the team identify *what is core*, *what is effect*, and *what is risky*:

| Current part | Role | Extractable as pure? | Risk when changing |
| --- | --- | --- | --- |
| Summing loop | Calculation | Yes, if inputs are stable | Overflow, calculation order, exceptions |
| VIP formula | Calculation rule | Yes | Rounding, negatives, numeric bounds |
| Creating `Quote` | Result value | Yes | Constructor invariants, identity |
| `store.save` | External state write | No | Transactions, retries, ordering |
| `events.accepted` | Emitting effect | No | Duplicate sends, post-write errors |
| Constructor dependencies | Wiring | Not an FP target | Null policy, lifecycles |
| `checkout` API | Public contract | Keep stable | Callers, binary compatibility |

A solid starting point is **local computation independent of clocks, I/O, or object state**. This typically offers high value with controllable scope.

## 5. Build Characterization Tests: Document What the System Currently Does

*Characterization tests* **capture current behavior**, especially useful when documentation and business rules are incomplete. They do not prove legacy behavior is business-correct; they build an alert net if refactoring alters behavior.

### 5.1. Testing Return Values

With JUnit 5:

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;
import java.util.ArrayList;
import java.util.List;

class LegacyCheckoutServiceTest {
    @Test
    void computesVipDiscountUsingIntegerDivision() {
        List<String> calls = new ArrayList<>();

        OrderStore store = (id, total) ->
            calls.add("save:" + id + ":" + total);

        OrderEvents events = (id, total) ->
            calls.add("event:" + id + ":" + total);

        LegacyCheckoutService service =
            new LegacyCheckoutService(store, events);

        Quote result = service.checkout(
            "O-01",
            List.of(
                new OrderLine("BOOK", 2, 101L),
                new OrderLine("PEN", 1, 10L)
            ),
            true
        );

        // Subtotal = 212; discount = 212 / 10 = 21.
        assertEquals(new Quote(212L, 21L, 191L), result);

        assertEquals(
            List.of(
                "save:O-01:191",
                "event:O-01:191"
            ),
            calls
        );
    }
}
```

The test deliberately checks **both values and effect order**. Comparing only `Quote` would fail to catch swapping `save` and `event`.

### 5.2. Testing Errors and Timing of Effects

```java
@Test
void invalidQuantityHasNoExternalEffects() {
    List<String> calls = new ArrayList<>();

    OrderStore store = (id, total) ->
        calls.add("save");

    OrderEvents events = (id, total) ->
        calls.add("event");

    LegacyCheckoutService service =
        new LegacyCheckoutService(store, events);

    IllegalArgumentException error = assertThrows(
        IllegalArgumentException.class,
        () -> service.checkout(
            "O-02",
            List.of(new OrderLine("BOOK", 0, 100L)),
            false
        )
    );

    assertEquals(
        "quantity must be positive",
        error.getMessage()
    );

    assertEquals(List.of(), calls);
}
```

If a new version calls `store.save` before validating quantity, the test catches it. This is a change in **side-effect timing**, far more dangerous than changing loop syntax.

### 5.3. Testing Dependency Failures

```java
@Test
void storageFailureStopsEventPublication() {
    List<String> calls = new ArrayList<>();

    OrderStore failingStore = (id, total) -> {
        calls.add("save");
        throw new IllegalStateException("store unavailable");
    };

    OrderEvents events = (id, total) ->
        calls.add("event");

    LegacyCheckoutService service =
        new LegacyCheckoutService(failingStore, events);

    assertThrows(
        IllegalStateException.class,
        () -> service.checkout(
            "O-03",
            List.of(new OrderLine("BOOK", 1, 10L)),
            false
        )
    );

    assertEquals(List.of("save"), calls);
}
```

Another test should deliberately throw from `events.accepted` and verify `save` already occurred. Where this difference interacts with real transactions, integration tests must observe **committed/rolled-back state**, not just mock call counts.

## 6. Minimum Test Matrix Before Starting Refactoring

A single happy-path test is never enough. Build a matrix:

| Case | Outcome / concern |
| --- | --- |
| Zero lines | Zero Quote; still invokes dependencies per current behavior |
| One valid line | Total equals price × quantity |
| Multiple lines | Sum matches legacy order |
| VIP / non-VIP | Discount formula and integer division |
| Quantity 0 / negative | Error type, message, no writes before error |
| Negative price | Record legacy policy; do not silently forbid |
| Totals near `long` bounds | Record current overflow behavior, plan fix separately |
| `orderId == null` | Error timing and type |
| `lines == null` | Error timing and type |
| Null line element | Error type and timing |
| Store throws exception | Does event run? |
| Event throws exception | Did store already run? |
| Retries | Write/emit counts if caller invokes again |
| Multi-threaded calls | Any concurrency constraints in the contract? |

Add tests only for cases **meaningful to the system**, rather than fabricating absurd inputs to freeze unrelated bugs. Still, with money and I/O, **numeric boundaries, errors, and call ordering usually matter greatly**.

### 6.1. Characterization Differs from Specification

- **Characterization:** “The current system returns 0 for an empty batch.”
- **Specification:** “Per business rules, an empty batch must be rejected.”

If these conflict, it is a **behavior change requiring a separate decision**. Never label it a “pure refactor” just because it was fixed inside a new method.

## 7. First Refactor Step: Extract the Calculation Out of the Service

No need to change controllers, repositories, event handlers, interfaces, or frameworks yet. Simply extract the existing calculation into a method **independent of I/O**.

### 7.1. Extract `calculateQuote` Preserving the Algorithm

```java
final class QuoteCalculator {
    private QuoteCalculator() {}

    static Quote calculateQuote(
        List<OrderLine> lines,
        boolean vip
    ) {
        long subtotal = 0L;

        for (OrderLine line : lines) {
            if (line.quantity() <= 0) {
                throw new IllegalArgumentException(
                    "quantity must be positive"
                );
            }

            long lineAmount =
                line.unitPriceVnd() * line.quantity();

            subtotal += lineAmount;
        }

        long discount = vip ? subtotal / 10L : 0L;
        long total = subtotal - discount;

        return new Quote(subtotal, discount, total);
    }
}
```

The code deliberately **does not** use `Math.multiplyExact`, `Math.addExact`, or `BigDecimal` because doing so alters overflow behavior. Switching integer division to `BigDecimal` can also change rounding results.

### 7.2. The New Service Keeps the Same Signature and I/O Order

```java
final class RefactoredCheckoutService {
    private final OrderStore store;
    private final OrderEvents events;

    RefactoredCheckoutService(
        OrderStore store,
        OrderEvents events
    ) {
        this.store = Objects.requireNonNull(store);
        this.events = Objects.requireNonNull(events);
    }

    Quote checkout(
        String orderId,
        List<OrderLine> lines,
        boolean vip
    ) {
        Objects.requireNonNull(orderId, "orderId");
        Objects.requireNonNull(lines, "lines");

        Quote quote =
            QuoteCalculator.calculateQuote(lines, vip);

        store.save(orderId, quote.totalVnd());
        events.accepted(orderId, quote.totalVnd());

        return quote;
    }
}
```

Given **the same inputs and dependency environment**, work order here matches the old version:

```text
Old:
validate request
  → loop & pricing
  → Quote
  → store.save
  → events.accepted
  → return

New:
validate request
  → QuoteCalculator.calculateQuote
  → Quote
  → store.save
  → events.accepted
  → return
```

Extracting the function does not make all of `checkout` pure; the service remains effectful. However, the **calculation core** can now be tested independently.

### 7.3. What Assumptions Make This Example “Pure”?

`calculateQuote` accesses no DB, reads no clock, generates no random values, and modifies neither inputs nor external state. It uses a **locally** mutable `subtotal`; purity in terms of external observation does not require every local variable to be immutable.

Even so, if `lines` is mutated concurrently by another thread, or elements are mutable objects changed mid-calculation, the result is no longer a stable function of the input snapshot. Reasoning as a pure function requires **stable input data**. The function can also throw input-dependent exceptions; whether exceptions count as effects or failure outcomes depends on the theoretical model, so in this lesson we more precisely call it a **deterministic computation with no I/O and no external state mutation**.

## 8. Directly Testing the New Core: No Repository Mocks Needed

One benefit of extracting the function is testing pricing rules via inputs/outputs:

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;
import java.util.List;

class QuoteCalculatorTest {
    @Test
    void calculatesWithoutExternalDependencies() {
        Quote quote = QuoteCalculator.calculateQuote(
            List.of(
                new OrderLine("BOOK", 2, 101L),
                new OrderLine("PEN", 1, 10L)
            ),
            true
        );

        assertEquals(
            new Quote(212L, 21L, 191L),
            quote
        );
    }

    @Test
    void preservesEmptyBatchBehavior() {
        assertEquals(
            new Quote(0L, 0L, 0L),
            QuoteCalculator.calculateQuote(List.of(), true)
        );
    }

    @Test
    void preservesQuantityValidation() {
        assertThrows(
            IllegalArgumentException.class,
            () -> QuoteCalculator.calculateQuote(
                List.of(new OrderLine("X", 0, 1L)),
                false
            )
        );
    }
}
```

These tests are fast, need minimal fixtures, and depend on no network, database, or clock. **The main point is not “faster tests at all costs,”** but pinpointing accurately when a discrepancy belongs to calculation versus I/O coordination.

## 9. Preserving Behavior Does Not Require Keeping Internal Classes Unchanged

In this teaching example, we wrote a separate `RefactoredCheckoutService` to place both versions side by side. **In a real project**, you usually do not introduce a newly named public service and update every caller. You can keep:

```java
public final class CheckoutService {
    public Quote checkout(
        String orderId,
        List<OrderLine> lines,
        boolean vip
    ) {
        // Internally calls QuoteCalculator,
        // keeping the public signature as before.
        throw new UnsupportedOperationException("illustration");
    }
}
```

This snippet only illustrates **preserving the public call site**. When applying, replace the body with the verified implementation from section 7; never ship placeholder exceptions to production.

Prioritize keeping stable:

- Public class/package and method names.
- Return types, parameters, null/exception policies.
- Transaction boundaries and related annotations.
- Interfaces used by external frameworks or plugins.
- Runtime expectations such as serialization/JPA/proxies/DI.
- Behaviors meaningful to existing clients.

Changing **internal** structure so callers do not have to rewrite is a major risk-reduction strategy.

## 10. A Small, Reversible Refactoring Cycle

The cycle should be short and repeatable:

```text
Observe + write characterization tests
         │
         ▼
Pick one small responsibility
         │
         ▼
Extract function / add seam
         │
         ▼
Run unit + integration tests
         │
         ▼
Compare observable behavior
         │
         ▼
Commit structural change
         │
         ▼
Monitor and expand scope
```

One commit can simply **extract `calculateQuote`**, and the next commit can **normalize input objects**. Another commit can **change error reporting** once a business decision is made. Do not bundle all three into one giant change just because they sit in the same service.

### 10.1. Changes That Should Be Separate Commits

| Structural refactor | Behavior change to keep separate |
| --- | --- |
| Extract pure helper | Start forbidding negative prices |
| Convert loop to equivalent Stream | Skip null items that previously threw |
| Introduce internal DTO at boundary | Rename JSON fields or alter API shape |
| Use injected `Clock` | Change billing timezone/cutoff day |
| Wrap repository in adapter | Change transaction/retry behavior |
| Add internal `Result` | Change public HTTP statuses and exceptions |
| Swap internal implementation | Reorder DB writes and events |

**Separating change intent** simplifies code review, rollbacks, and operational debugging.

## 11. Creating a Seam: Placing a Swappable Point Inside Legacy Code

A *seam* is a point allowing part of an implementation to be swapped without rewriting the entire path. In OOP, a seam can be:

- A domain service interface.
- A constructor parameter.
- A named helper called by the service.
- An adapter between legacy DTOs and the new model.
- A feature flag routing between two implementations.

### 11.1. Using an Interface for the Swappable Algorithm Part

```java
@FunctionalInterface
interface PricingPolicy {
    Quote calculate(List<OrderLine> lines, boolean vip);
}

final class CheckoutServiceWithPolicy {
    private final PricingPolicy pricing;
    private final OrderStore store;
    private final OrderEvents events;

    CheckoutServiceWithPolicy(
        PricingPolicy pricing,
        OrderStore store,
        OrderEvents events
    ) {
        this.pricing = Objects.requireNonNull(pricing);
        this.store = Objects.requireNonNull(store);
        this.events = Objects.requireNonNull(events);
    }

    Quote checkout(
        String orderId,
        List<OrderLine> lines,
        boolean vip
    ) {
        Objects.requireNonNull(orderId, "orderId");
        Objects.requireNonNull(lines, "lines");

        Quote quote = pricing.calculate(lines, vip);

        store.save(orderId, quote.totalVnd());
        events.accepted(orderId, quote.totalVnd());

        return quote;
    }
}
```

Wiring:

```java
PricingPolicy policy =
    QuoteCalculator::calculateQuote;

CheckoutServiceWithPolicy service =
    new CheckoutServiceWithPolicy(
        policy,
        store,
        events
    );
```

Here `store` and `events` are existing dependencies in the calling environment. `PricingPolicy` is a functional interface because it has a single abstract method; we can pass a method reference or lambda in tests.

### 11.2. Do Not Turn Interfaces into Promises of Purity

Java does not force `PricingPolicy` to be pure. An implementation can read files or mutate global variables. We need **documented contracts**, review discipline, and tests to keep callbacks purely computational.

If swapping the algorithm is unnecessary, a clearly named internal static method can be better than adding an interface. Dependency injection is a tool for creating seams, not an end in itself.

## 12. Functional Core / Imperative Shell: Which Boundaries to Keep?

This pattern is especially valuable when integrating FP into OOP:

```text
Controller / Scheduler / Message Handler
                  │
                  ▼
          Imperative Shell
     - read inputs from system
     - check permissions/transactions
     - call external APIs
                  │
                  ▼
           Functional Core
     - normalize values
     - apply calculation rules
     - perform pure data validation
     - return Value / Result
                  │
                  ▼
          Imperative Shell
     - persist data
     - publish events
     - map errors to HTTP/CLI
```

The **core** can work with immutable records, higher-order functions, `map`, `filter`, `fold`, or `Result`. The **shell** remains object-oriented components responsible for I/O and lifecycles.

### 12.1. Do Not Assume “Shell” Means Sloppy Code

The imperative shell needs precise contracts for:

- Transactions.
- Retries and idempotency.
- Callback ordering.
- Infrastructure failures.
- Timeouts.
- Concurrency.
- Observability.
- Preventing duplicate writes/events.

Extracting calculations does not make these problems disappear. They are moved to **the right place to observe and control them**.

### 12.2. Do Not Put the Shell Inside `map` Just Because Java Allows It

```java
// Discouraged if the intent is a pure transformation.
var totals = lines.stream()
    .map(line -> {
        store.save("side-effect", line.unitPriceVnd());
        return line.unitPriceVnd();
    })
    .toList();
```

This pipeline mixes I/O with mapping; changing the terminal operation or error handling can change when effects happen. During a behavior-preserving refactor, such mixing also makes comparing before/after traces harder.

## 13. Mutation and Identity: Replacing Objects Does Not Automatically Preserve Behavior

Many OOP models retain **mutable objects** so callers use the same reference. Example:

```java
final class LegacyCart {
    private long totalVnd;

    LegacyCart(long totalVnd) {
        this.totalVnd = totalVnd;
    }

    long getTotalVnd() {
        return totalVnd;
    }

    void setTotalVnd(long totalVnd) {
        this.totalVnd = totalVnd;
    }
}
```

A legacy method:

```java
static void applyDiscount(LegacyCart cart) {
    long total = cart.getTotalVnd();

    cart.setTotalVnd(total - total / 10L);
}
```

Callers can hold multiple aliases to the same Cart:

```java
LegacyCart cart = new LegacyCart(100L);
LegacyCart alias = cart;

applyDiscount(cart);

System.out.println(alias.getTotalVnd()); // 90
```

### 13.1. Wrong Refactoring If In-Place Mutation Silently Changes to Returning a New Object

```java
record ImmutableCart(long totalVnd) {}

static ImmutableCart discounted(ImmutableCart input) {
    long total = input.totalVnd();

    return new ImmutableCart(
        total - total / 10L
    );
}
```

This is a **valid value design**. Yet directly replacing `applyDiscount(LegacyCart)` with `discounted(ImmutableCart)` can break callers expecting the **original object to be mutated**. Equality, object identity, serialization, and ORM integration may also change.

### 13.2. Extracting Purity While Keeping Mutation at the Boundary

```java
static long discountTotal(long original) {
    return original - original / 10L;
}

static void applyDiscount(LegacyCart cart) {
    long updated = discountTotal(cart.getTotalVnd());
    cart.setTotalVnd(updated);
}
```

Now the calculation is tested independently, while the old API **still mutates the original Cart**. This illustrates “**functional core inside, controlled mutation at the edge**” without forcing an overnight migration to total immutability.

## 14. Records and Immutable DTOs: Where to Use Them Without Breaking Existing OOP?

`record` suits **internal value objects** like `Quote`, `PriceBreakdown`, `ValidationIssue`, or `CalculationInput`. However, turning an entity managed by frameworks into a record can alter:

- Identity and equality.
- ORM proxy/subclassing capabilities.
- Constructors, setters, and no-arg constructors.
- Serialization/deserialization.
- Lazy-loading state.
- Inheritance and API protocols.
- How transaction dirty-checking detects changes.

**Do not start FP refactoring by mass-converting JPA entities into records.**

### 14.1. Adapter from Entity to Snapshot for the Calculation Core

```java
record PriceInput(int quantity, long unitPriceVnd) {}

static PriceInput snapshotOf(LegacyLineEntity entity) {
    return new PriceInput(
        entity.getQuantity(),
        entity.getUnitPriceVnd()
    );
}
```

`LegacyLineEntity` here is an illustrative existing entity type in the app with both getters. The adapter function **reads state at call time**, converting it into a primitive-holding record so the core can reason cleanly.

If a consistent multi-field snapshot is needed while data is concurrently modified, calling two getters in sequence **does not guarantee consistency**. A transaction, lock, or source-level snapshot API may be required.

### 14.2. Avoid Accidental Shallow Immutability

```java
record OrderSnapshot(
    String id,
    List<PriceInput> lines
) {
    OrderSnapshot {
        lines = List.copyOf(lines);
    }
}
```

`List.copyOf` creates a structurally unmodifiable list and isolates it from many edits to the source list. However, it does not deep-copy element objects; here `PriceInput` holds only primitives, fitting the example. If elements were mutable entities, convert each element to a value object first.

## 15. Do Not Change Collection Semantics Just to “Write with Streams”

One of the easiest discrepancies to slip past tests is **mutability of the returned collection**.

### 15.1. Legacy `ArrayList` vs. `Stream.toList()`

```java
List<String> oldResult = new java.util.ArrayList<>();
oldResult.add("A");
oldResult.add("B");

List<String> newResult = java.util.stream.Stream
    .of("A", "B")
    .toList();
```

`newResult` from `Stream.toList()` (Java 16+) is an **unmodifiable** list, whereas `oldResult` is a mutable `ArrayList`. If callers previously could call `oldResult.add("C")`, switching to `toList()` changes behavior.

To preserve add/remove mutability of the result:

```java
List<String> compatibleResult = java.util.stream.Stream
    .of("A", "B")
    .collect(
        java.util.stream.Collectors.toCollection(
            java.util.ArrayList::new
        )
    );
```

When a return type merely says `List<T>`, **mutability** can still be part of the real caller contract even though the generic interface does not express it.

### 15.2. Does `Collectors.toList()` Promise an `ArrayList`?

Do not rely on the concrete implementation of `Collectors.toList()`. JavaDoc makes no guarantee on the type, mutability, serializability, or thread safety of the returned List. If callers depend on a mutable `ArrayList`, use `toCollection(ArrayList::new)` or keep the old implementation.

### 15.3. Changing `List` to `Set` Also Changes Semantics

If the old loop preserved duplicates and insertion order, switching to `toSet()` will:

- Deduplicate elements by equality.
- Drop list ordering guarantees.
- Potentially change item counts and positions.

**A structure-only refactor must preserve current ordering and duplicate rules.**

## 16. Effect Ordering and Data Ordering Can Be Part of the API

Consider:

```java
for (OrderLine line : lines) {
    audit(line.sku());
}
```

If `lines` is a `List`, operators may expect logs/audits in List order. Replacing it with:

```java
lines.parallelStream()
    .forEach(line -> audit(line.sku()));
```

can alter order, concurrency, and effect counts on failures or retries. `Stream.forEach` on a parallel Stream **does not guarantee encounter order**.

If ordering is needed:

```java
lines.stream().forEachOrdered(
    line -> audit(line.sku())
);
```

Still, **`forEachOrdered` does not guarantee single-thread execution, transactions, or atomicity**. If auditing is business-critical, switching from a loop to a Stream is only worthwhile when benefits are clear and effect contracts are established.

### 16.1. `findFirst` and `findAny` Are Not Equivalent

```java
OrderLine first = lines.stream()
    .filter(line -> line.quantity() > 0)
    .findFirst()
    .orElseThrow();
```

Switching `findFirst` to `findAny` can change which element is chosen, especially in parallel runs. If the system needs the “first invalid line” to report to users, an arbitrary pick breaks reproducibility.

## 17. Keep the Exception Policy Stable During Refactoring

A common mistake is **upgrading error reporting** simultaneously with restructuring code.

Legacy service example:

```java
if (line.quantity() <= 0) {
    throw new IllegalArgumentException(
        "quantity must be positive"
    );
}
```

Abruptly changing it to:

```java
return Result.err(
    new ValidationIssue("quantity", "invalid")
);
```

may force callers to change:

- Return types and control flow.
- HTTP status codes / response bodies.
- Exception handlers.
- Transaction rollback policies.
- Logging / alerting.
- Retry logic when callers catch exceptions.

You can use `Result` **inside the core**, while keeping an adapter at the boundary that still emits the old public behavior during transition.

### 17.1. An Adapter Between Typed Results and Legacy Exceptions

Suppose we have an internal type:

```java
import java.util.function.Function;

sealed interface CalculationOutcome<T>
    permits CalculationOutcome.Success,
            CalculationOutcome.Invalid {

    <R> R fold(
        Function<? super T, ? extends R> onSuccess,
        Function<String, ? extends R> onInvalid
    );

    record Success<T>(T value)
        implements CalculationOutcome<T> {

        @Override
        public <R> R fold(
            Function<? super T, ? extends R> onSuccess,
            Function<String, ? extends R> onInvalid
        ) {
            return onSuccess.apply(value);
        }
    }

    record Invalid<T>(String message)
        implements CalculationOutcome<T> {

        @Override
        public <R> R fold(
            Function<? super T, ? extends R> onSuccess,
            Function<String, ? extends R> onInvalid
        ) {
            return onInvalid.apply(message);
        }
    }
}
```

Adapter converting the internal result back to the legacy exception contract:

```java
static <T> T unwrapLegacy(
    CalculationOutcome<T> outcome
) {
    return outcome.fold(
        java.util.function.Function.identity(),
        message -> {
            throw new IllegalArgumentException(message);
        }
    );
}
```

`fold` handles both branches cleanly without generic casts. This runs on Java 17, avoiding an `instanceof CalculationOutcome.Success<T>` check incompatible with type erasure when `T` is an unknown type parameter. The adapter still throws `IllegalArgumentException` at the public boundary.

**Design advice:** If a commit's sole goal is extracting calculations, you do not need `CalculationOutcome` yet. Add structured error types only when contract benefits are verified and a compatibility plan is in place.

### 17.2. Do Not Replace `orElseThrow` with `orElse(null)` in Legacy APIs

These methods behave very differently when data is missing. A refactor must never turn a caller from “receiving an exception” into “receiving `null` and hitting an NPE elsewhere,” shifting error locations and losing diagnostic context.

## 18. Arithmetic and Transformations: “Cleaner-Looking” Is Not Automatically Equivalent

In systems handling money, quantities, and time, changing arithmetic styles can skew results on edge inputs.

### 18.1. Integer Division Differs from Decimal Arithmetic

```java
long subtotal = 109L;

long oldDiscount = subtotal / 10L;
// 10

double newDiscount = subtotal * 0.1;
// 10.9
```

Both calculations are non-equivalent. Even using `Math.round` to turn `10.9` into 11 differs from `10` via integer division.

### 18.2. `Math.addExact` Changes Overflow Behavior

```java
long oldTotal = Long.MAX_VALUE + 1L;
// Long.MIN_VALUE per long wraparound overflow rules.

long checkedTotal = Math.addExact(
    Long.MAX_VALUE,
    1L
);
// Throws ArithmeticException.
```

Switching to `Math.addExact` can be a **much-needed bug fix**, yet it is not a behavior-preserving refactor on that input domain. Perform it as a separately named business change with its own tests.

### 18.3. Floating-Point Addition Order Is Not Strictly Associative

```java
double a = 1e16;
double b = -1e16;
double c = 1.0;

double x = (a + b) + c;
double y = a + (b + c);

// x is typically 1.0, y is typically 0.0.
```

Moving from a sequential loop to `parallelStream().sum()` or `reduce` can alter association order, producing floating-point discrepancies. Decide **acceptable tolerances** before treating new results as equivalent.

### 18.4. Do Not Forget Empty-Source Outcomes

`stream().mapToLong(...).sum()` returns `0` on an empty source; a legacy function might throw or return `Optional.empty()`. If business rules require at least one line, a sum returning `0` **silently alters acceptance conditions** unless explicitly validated.

## 19. Null, `Optional`, and Evaluation Timing Can Change Behavior

Example:

```java
String legacy = value != null
    ? value
    : loadFallback();
```

If refactored to:

```java
String changed = java.util.Optional.ofNullable(value)
    .orElse(loadFallback());
```

then `loadFallback()` is called **even when `value` is non-null**, because `orElse`'s argument is evaluated before calling the method. If fallback performs I/O, records metrics, or throws exceptions, behavior differs noticeably from the old code.

Version preserving lazy fallback:

```java
String compatible = java.util.Optional.ofNullable(value)
    .orElseGet(() -> loadFallback());
```

`orElseGet` invokes the supplier only when the Optional is empty. Still, when converting complex legacy snippets, also check **validation/exception ordering and null policies**, not just fallback laziness.

### 19.1. `Optional` Is Not an Error Result

`Optional.empty()` carries no cause. Replacing an API that throws specific validation errors with `Optional.empty()` strips away details users or loggers need.

### 19.2. Distinguish “No Data” from “Failure”

A query may fail because the DB is unavailable yet a new method returns `Optional.empty()`, misleading callers into thinking “not found.” This is a **dangerous** behavioral change because it masks operational outages.

## 20. Preserve Exact Transaction Ordering and Boundaries

In the `CheckoutService` example, the order is:

```text
calculate Quote
     │
     ▼
store.save
     │
     ▼
events.accepted
     │
     ▼
return Quote
```

Changing it to:

```java
events.accepted(orderId, quote.totalVnd());
store.save(orderId, quote.totalVnd());
```

changes behavior even though `Quote` is identical. When an event listener queries the DB right after receiving the event, it may not see the saved data yet.

### 20.1. Transaction Boundaries Must Be Truly Tested

If the application uses Spring `@Transactional`:

- Extracting code into a method inside the same bean can interact with **proxy mechanics** and self-invocation.
- Creating another service or altering call sites can change where transactions start.
- Rollback depends on exception types and configuration; never assume “any exception rolls back everything.”
- Sending HTTP/email/messages outside the DB transaction **does not roll back automatically** when the DB rolls back.

**Do not move transaction boundaries** solely to match an FP diagram. Verify transaction integration with real database/Testcontainers tests or suitable test environments.

### 20.2. Moving to an Outbox Architecture Is a Separate Step

Moving `events.accepted` to a transactional outbox can improve reliability, yet alters:

- When recipients observe the event.
- Potential duplicate events.
- Retry strategies.
- Error/timeout behavior.
- State while DB has committed yet the worker has not published.

This is an **architectural change with a new contract** and should not be bundled into a commit merely extracting `calculateQuote`.

## 21. Side Effects Can Hide Inside Getters and Callbacks

An OOP getter is not always a pure field read:

```java
long price = entity.getUnitPriceVnd();
```

In an ORM or proxy, a getter can trigger **lazy loading**, execute a DB query, or depend on the active session. If you “optimize” by calling the getter twice or calling it after the transaction closes, behavior can change.

Similarly:

```java
Supplier<Long> priceSource =
    entity::getUnitPriceVnd;
```

Creating the method reference does not necessarily invoke the getter immediately. Calling `priceSource.get()` later may read changed state or hit a lazy-loading exception. **Replacing a direct value with a supplier changes more than syntax; it changes when reading occurs.**

### 21.1. Freeze Read Time When Needed

```java
long priceSnapshot = entity.getUnitPriceVnd();

Supplier<Long> stable =
    () -> priceSnapshot;
```

This version reads the price once when capturing the snapshot. Yet if the legacy contract needed “latest price at execution time,” snapshotting alters behavior. Choose per business requirements.

## 22. Concurrency: “Stateless Service” Is Not Enough for Safety

Extracting calculations into functions with no mutable fields is a positive step, yet **thread safety** also depends on:

- Whether input collections are mutated concurrently.
- Whether objects inside Lists are mutable.
- Whether dependencies like repositories/event publishers are thread-safe.
- Transaction policies and optimistic locking.
- Whether callbacks/collectors mutate shared accumulators.
- Whether time-of-check/time-of-use leads to races.

### 22.1. Example Race When Switching to Parallel

```java
List<Long> totals = new java.util.ArrayList<>();

lines.parallelStream()
    .forEach(line ->
        totals.add(line.unitPriceVnd())
    );
```

`ArrayList.add` is unsafe when multiple threads modify one List simultaneously. Using a lambda in a Stream does not make updates atomic.

Safer collection:

```java
List<Long> totals = lines.stream()
    .map(OrderLine::unitPriceVnd)
    .toList();
```

If callers need a mutable List, use `Collectors.toCollection(ArrayList::new)` as shown earlier. If callers need ordering and the source has encounter order, `toList` preserves encounter order of ordered Streams per contract.

### 22.2. Refactoring Must Not Turn Synchronous Operations Async Without Reviewing the Contract

If the old method returned **after saving finished**, changing it to return a `CompletableFuture` without awaiting completion fundamentally alters when callers observe results. Similarly, replacing `forEach` with `parallel` or `thenAccept` with `thenAcceptAsync` can alter threads, timing, and exception propagation.

## 23. Time, Randomness, Locale, and Environment: Hidden Function Dependencies

An apparently pure check:

```java
boolean expired =
    deadline.isBefore(java.time.Instant.now());
```

actually depends on the system clock. When refactoring, surface that dependency via a value or `Clock`.

```java
import java.time.Clock;
import java.time.Instant;

static boolean expiredAt(
    Instant deadline,
    Instant now
) {
    return deadline.isBefore(now);
}

static boolean expired(
    Instant deadline,
    Clock clock
) {
    return expiredAt(
        deadline,
        Instant.now(clock)
    );
}
```

`expiredAt` is a computation on two explicit values. `expired` is an adapter reading an injected clock. Tests can pass `Clock.fixed` for deterministic timestamps.

**However, in a behavior-preserving refactor, compare when the clock is read against the legacy version.** If previously the clock was read only after validating data and now it is read beforehand, behavior/metrics can differ near boundary crossings or when dependencies fail.

Similarly consider:

- `Random` and call sequence.
- `Locale.getDefault()` and casing/parsing rules.
- System default timezone.
- Default charset when reading files.
- Configuration values reloaded at runtime.

Making dependencies explicit is good, yet **changing defaults** can be a business change.

## 24. Adapters and Anti-Corruption Layers: Letting Two Models Coexist

In a running system, a new domain model can use immutable records while legacy code uses mutable entities or differently named DTOs.

```text
Legacy controller / repository
            │
            ▼
       Inbound adapter
            │
            ▼
    Functional value model
            │
            ▼
      Pure transformation
            │
            ▼
      Outbound adapter
            │
            ▼
Legacy response / persistence
```

Adapters **translate formats and meanings intentionally** without forcing legacy callers to learn new structures.

### 24.1. Domain Values Differ from API Payloads

A JSON DTO may contain nullable fields per API versioning. Domain records may demand always-valid fields. Adapters must clarify:

- What does `null` mean?
- Does an omitted field differ from a `null` field?
- Which units govern prices/money?
- What are the timezone, locale, and rounding policies?
- Must lists preserve order, duplicates, and mutability?
- On error, return an exception, HTTP status, or `Result`?

Every decision must be tested as **public behavior**, not merely testing that the new class instantiates.

## 25. Strangler Pattern: Gradual Replacement Instead of One Big Switch

When a module is too large to replace internally in a single commit, a routing facade can help:

```text
                 Existing Clients
                        │
                        ▼
                  CheckoutFacade
                    /       \
                   /         \
             Legacy Path    New Path
                   \         /
                    \       /
              Shared public contract
```

Start with the legacy path handling 100% of traffic. After validating the new path:

1. Run the new path in test environments.
2. Compare outputs of both calculation cores on fixed datasets.
3. Enable a canary for a small, identifiable traffic slice.
4. Monitor metrics/errors/latency discrepancies.
5. Ramp up gradually as equivalence evidence builds.
6. Retain the old path or a fallback toggle during transition.

### 25.1. Routing Must Be Stable per Business Unit

Do not route randomly per call if the same order might retry across incompatible paths. Use a **deterministic hash on tenant/order ID** or a clearly scoped feature flag.

### 25.2. If Both Paths Have Side Effects, Never Execute Both for Real

Calling two real Checkout services with the same request to “compare” can cause the system to:

- Write two orders.
- Publish two events.
- Send two notifications.
- Decrement inventory twice.

In shadow mode, run only the **pure calculation parts** in parallel, or use isolated test environments unable to produce production side effects.

## 26. Differential Testing: Comparing Old and New on Identical Inputs

Once the calculation core is extracted, compare both implementations on the **same input data**. Example:

```java
static Quote legacyPricing(
    List<OrderLine> lines,
    boolean vip
) {
    long subtotal = 0;

    for (OrderLine line : lines) {
        if (line.quantity() <= 0) {
            throw new IllegalArgumentException(
                "quantity must be positive"
            );
        }

        subtotal +=
            line.unitPriceVnd() * line.quantity();
    }

    long discount = vip ? subtotal / 10L : 0L;

    return new Quote(
        subtotal,
        discount,
        subtotal - discount
    );
}
```

`legacyPricing` here is an illustrative reference calculation with no I/O. We can feed multiple datasets and compare:

```java
List<OrderLine> sample = List.of(
    new OrderLine("A", 2, 12L),
    new OrderLine("B", 3, 9L)
);

for (boolean vip : List.of(false, true)) {
    Quote expected = legacyPricing(sample, vip);
    Quote actual =
        QuoteCalculator.calculateQuote(sample, vip);

    if (!expected.equals(actual)) {
        throw new AssertionError(
            "Difference for vip=" + vip
        );
    }
}
```

A deeper comparison must include **matching exception types and effect traces** on error inputs, not just outputs for valid inputs.

### 26.1. What Data Should Enter Differential Tests?

- Real production-like cases **anonymized** with sensitive data stripped.
- Boundary quantities, prices, discounts, and line counts.
- Empty lists, single items, many items.
- Duplicate SKUs and varied orderings.
- Simulated dependency failures.
- Inputs containing `null` or malformed fields if part of the contract.
- Historical incident cases.

Never copy logs containing personal data or secrets into public test fixtures. **Anonymization, access control, and data retention** remain operational obligations.

## 27. Golden Master and Characterization Snapshots: Useful Yet Tricky

*Golden master tests* store baseline outputs from the legacy system and compare the new implementation against them:

```text
Representative inputs
        │
        ├── Legacy implementation
        │       │
        │       ▼
        │   Golden outputs
        │
        └── New implementation
                │
                ▼
       Compare with golden
```

Useful when systems have complex branching hard to specify manually. However, before saving snapshots, scrub or control:

- Timestamps, UUIDs, and random tokens not governed by fixed rules.
- Values sensitive to timezone/locale.
- Uncommitted Map iteration order.
- Private fields or secrets.
- Environment IDs, absolute paths, session tokens.
- Drift from source data changing between runs.

### 27.1. Do Not Normalize Away Data the Contract Actually Requires

If the public API **must** return transaction IDs or preserve event order, stripping IDs/ordering from comparisons can hide regressions. Only normalize fields **verified as irrelevant** to the contract.

### 27.2. Golden Masters Do Not Replace Specifications

If the legacy version miscalculated one case, the golden master records that bug. When intentionally fixing a bug, update tests per the **new business requirement**, rather than forcing the new system to mimic bugs forever.

## 28. Property-Based and Metamorphic Testing Complement Concrete Examples

Beyond concrete example cases, test **properties** of the calculation core.

For the defined domain:

- Subtotal does not depend on SKU names if prices/quantities stay fixed.
- With `vip=false`, `discountVnd == 0`.
- For non-negative non-overflowing values, `totalVnd == subtotalVnd - discountVnd`.
- Increasing one line's quantity with non-negative unit price never decreases the total within non-overflowing bounds under the same pricing policy.
- If `lines` is a List of immutable records, the function never mutates the input.

### 28.1. Avoid Inferring Wrong Laws Outside the Domain

A rule like “increasing quantity never decreases total” **can fail against legacy behavior** if negative prices were accepted or `long` overflows. Every law needs **preconditions**. Do not put a “plausible-sounding” property into tests and treat failures as regressions when the specification never guaranteed it.

### 28.2. Using Metamorphic Tests to Verify Refactoring

If a function merely sums values with no side effects and no order constraints, you can test whether permuting lines leaves the sum unchanged. Yet if the system calculates discounts from the **first line** or throws on the **first invalid line**, permutation changes behavior, so that law must not be applied.

## 29. Shadow Mode and Live-Path Comparison

Once unit/integration tests pass, you can run **shadow computation**: compute both cores in parallel on the same snapshot, using one result for real decisions and the other strictly for comparison.

```text
                   Input snapshot
                         │
              ┌──────────┴─────────┐
              ▼                    ▼
        Legacy calculator     New calculator
              │                    │
              ▼                    ▼
        Live decision       Comparison only
              │                    │
              ▼                    ▼
        One I/O path       Differences metric
```

**Never** apply shadow mode directly to services performing I/O like `store.save` or `events.accepted` without effect isolation.

### 29.1. What Should Be Compared?

- Output / key fields of `Quote`.
- Error types / codes.
- Processed item counts.
- Latency and resource usage (exact bitwise parity not required).
- Permitted differences such as unordered set order if unspecified by contract.
- Discrepancies segmented by customer tier, order type, or batch size.

If both computations involve time/random dependencies, supply the **same snapshot/seed/clock** or define corresponding comparison rules.

### 29.2. Shadow Mode Still Carries Cost and Risk

A shadow pipeline can double CPU, memory, or dependency reads. If the “pure” core accidentally calls a DB, shadow mode impacts production. Enable it only after verifying **actual call paths and resource lifecycles**.

## 30. Canary Rollouts and Feature Flags: Verifiable Slices of Change

Once the new path is verified equivalent via tests and shadow runs:

- Route a small traffic slice using a stable key.
- Track error rates, latency, failed transactions, event delivery, and business metrics.
- Compare against a baseline under matching conditions.
- Define thresholds/criteria to pause or roll back.
- Ramp percentages gradually when no abnormal differences appear.

Feature flags should normally sit **at the orchestration boundary**, not scattered as `if (newMode)` branches across dozens of pure functions. Scattered flags risk a single request mixing half of each implementation.

### 30.1. Reverting Code Does Not Roll Back Persisted State

If the new path altered DB schemas, published events, or wrote records, toggling a flag off only switches **future traffic**—it does not undo written data. Therefore, rollback plans must assess:

- Whether data migrations are backward-compatible.
- Whether old code can read data written by the new version.
- Whether compensating or repair scripts are needed for written records.
- Whether event consumers handle both versions.
- Whether irreversible one-way operations occurred.

This is why **keeping schemas and protocols stable** during early refactoring steps pays off tremendously.

## 31. Avoid Changing Too Many Things at Once

A “big refactor” easily bundles simultaneously:

```text
Mutable class → record
for-loop → parallel stream
exception → Optional.empty
long → BigDecimal
synchronous → CompletableFuture
JPA repository → new data source
HTTP response field renamed
event published before DB save
```

Each change can alter behavior. When all change together and tests or production diverge, pinpointing the cause becomes very hard.

A safer schedule of iterations:

| Iteration | Change | Evidence required |
| --- | --- | --- |
| 1 | Add characterization tests | Values, errors, effect traces recorded |
| 2 | Extract pure calculations | Unit tests and legacy traces stay unchanged |
| 3 | Introduce input snapshots via adapter | Tests for aliasing, nulls, order, data consistency |
| 4 | Add internal `Result` if needed | Adapter preserves public exceptions/statuses |
| 5 | Adopt clearer Streams/collectors | Tests for order/duplicates/laziness/empty |
| 6 | Introduce seams and routing | Differential/shadow runs without double side effects |
| 7 | Apply intentional business changes | New spec, migrations, and canary |

You do not have to go through all seven iterations. If after iteration 2 the code is readable, testable, and efficient enough, **stop at the right spot**.

## 32. Cases Where Keeping OOP Beats Forcing FP

Functional style excels at **value transformations**: pricing, normalization, validation, strategy selection, data mapping, classification, and aggregation. Yet many responsibilities in Java apps naturally suit objects:

- Entities managed by ORMs and transaction lifecycles.
- Repository adapters, HTTP clients, and message producers.
- Resource owners like connections, streams, and file handles.
- Stateful caches with invalidation policies.
- Dedicated actors/event loops or state machines.
- Dependency injection, lifecycle hooks, and framework extension points.

**Adopting FP does not require eliminating OOP.** An object-oriented service can manage resources and invoke pure functions; an immutable record can flow through repository adapters; a functional interface can inject strategies without massive class hierarchies.

### 32.1. Avoid Abstractions Just to “Look More Functional”

If a `stream().map(...).flatMap(...).collect(...)` expression is harder to read than the old loop and adds neither testability nor invariant safety, do not force the refactor. A loop with **local** mutation, exposing no external state and performing no I/O, can still be a solid design choice.

## 33. Code Review Checklist for Every Refactoring Commit

Before merging, check systematically:

### Contracts and Data

1. Do inputs/outputs retain identical types and semantics?
2. Are null, empty, duplicate, and encounter-order behaviors preserved?
3. Do returned collections keep the same mutability contract?
4. Do records/value objects alter any aliasing/identity callers rely on?
5. Does constructor validation fail earlier than before?
6. Are API signatures/exceptions/serialization compatible with callers?

### Logic and Arithmetic

7. Have rounding, integer division, or overflow policies changed?
8. Are missing values being skipped instead of raising errors?
9. Does logic execute the same number of times, or do callback side effects alter observations?
10. Are there dependencies on time/random/locale or runtime config?
11. Within **which input domain** do algebraic laws hold?

### Effects and Operations

12. Is the order of DB writes, events, and audits preserved?
13. Have transaction boundaries, rollbacks, locks, or retries changed?
14. Could one request execute both paths and write twice?
15. Can sources or objects be mutated concurrently?
16. Have deadlines/timeouts/cancellations changed?
17. Are metrics/logs sufficient to compare canaries and detect drift?
18. On rollback, can legacy code still read newly written data?

Not every commit needs a massive meeting; the checklist simply focuses reviews on **risk areas matching the modified code**.

## 34. Characteristic Mistakes When Refactoring OOP ↔ FP

### Mistake 1 — Measuring “Preservation” by Return Values Alone

Two services returning the same `Quote` yet emitting events out of order or twice are not behaviorally equivalent.

### Mistake 2 — “Fixing” Overflow Bugs Inside a Refactor Commit

Changing `+` to `Math.addExact` or `long` to `BigDecimal` may be business-correct, yet alters outputs/exceptions. Separate intentional changes.

### Mistake 3 — Mass-Converting Mutable Entities into Records

This can break ORM proxies, identity, and serialization. Use internal records with contracted adapters rather than forcing a full-model rewrite.

### Mistake 4 — Using `Stream.toList()` When Callers Need Mutable Lists

`Stream.toList()` returns an unmodifiable list. Preserve mutability contracts rather than comparing contents alone.

### Mistake 5 — Using `findAny` or Parallel Streams Where Order Matters

This can change the selected element or effect ordering. Do not treat “a couple test runs looked identical” as proof.

### Mistake 6 — Hiding All Exceptions Behind `Optional.empty()`

Not-found, bad input, and DB unavailability must remain distinguishable if callers depend on causes.

### Mistake 7 — Placing Side Effects Inside `map`/`peek`/Predicates

Makes timing and execution counts hard to reason about, especially under lazy evaluation, short-circuiting, and parallelism.

### Mistake 8 — Assuming Feature Flags Reverse Everything

Feature flags only redirect future calls; they do not erase already-written data or emitted events.

### Mistake 9 — Running Both Old and New Services Live in Shadow Mode

If both cause side effects, writes or events may duplicate. Shadow comparisons must run safe pure calculations or isolated environments.

### Mistake 10 — Using Mocks to Prove Transaction Commit/Rollback

Mocks only prove scripted method calls, not that the database actually rolled back. Write data-layer integration tests.

### Mistake 11 — Assuming Method References Always Read at the Right Time

`entity::getPrice` defers evaluation; snapshotting reads immediately. They differ if objects can mutate or lazy-load.

### Mistake 12 — Switching Synchronous to Async “For Better Scale”

If the old method returned only after saving completed, async lets callers observe incomplete state or routes errors differently. That breaks the contract.

### Mistake 13 — Deleting Legacy Tests as Soon as New Core Tests Pass

A passing core does not guarantee the shell saves/publishes properly. Keep characterization and integration tests until the new seam is verified.

### Mistake 14 — Prematurely Optimizing Before Knowing Bottlenecks

Extract functions first, profile, and only then weigh allocations, stream overhead, or parallelism. Do not complicate structure chasing speculative gains.

## 35. Practice Exercises

### Exercise 1 — Identify Observables to Preserve

For `LegacyCheckoutService`, list at least eight things callers or external systems can observe. Distinguish **results**, **exceptions**, **side effects**, **ordering**, and **mutability**.

### Exercise 2 — Characterization Test for Event Failure

Add a test where `store.save` succeeds yet `events.accepted` throws `IllegalStateException`. Verify store ran first, event was attempted, and the method does not return a normal Quote. Explain what this test **does not prove** about real DB commits/rollbacks.

### Exercise 3 — Extract Function Without Changing Arithmetic

From `LegacyCheckoutService`, write an equivalent `QuoteCalculator.calculateQuote`. Do not use `Math.addExact`, change numeric types, or change the VIP formula. Compare return values and exceptions.

### Exercise 4 — Separate Bug Fixes from Refactoring

After finishing Exercise 3, create a new business requirement: **reject overflow**. Design a separate change using `Math.multiplyExact`/`Math.addExact` or wider numeric types. Identify which tests change and why this is no longer a behavior-preserving refactor.

### Exercise 5 — Identity and Mutation

Using `LegacyCart` and `alias` from section 13, explain why returning a new `ImmutableCart` stops callers holding aliases from seeing updates. Extract `discountTotal` to keep setter side effects at the boundary.

### Exercise 6 — Collection Semantics

Replace an `ArrayList`-building loop with a Stream while still returning a **mutable** result preserving element order. Compare `toList`, `Collectors.toList`, and `toCollection(ArrayList::new)`.

### Exercise 7 — Null and `Optional`

Given:

```java
String result = value != null ? value : loadFallback();
```

Rewrite with `Optional` so fallback runs only when `value` is null. Then explain why `orElse(loadFallback())` can change behavior.

### Exercise 8 — Exception Semantics

A legacy service throws `IllegalArgumentException` with a specific message. Create an internal implementation returning a typed error branch, then write an adapter so legacy callers still get compatible exceptions. Check exception timing relative to data writes.

### Exercise 9 — Clock as a Dependency

Replace `Instant.now()` in an expiration check with an injected `Clock` and `expiredAt(deadline,now)`. Write a test using `Clock.fixed`. Explain what can change if when the clock is read shifts.

### Exercise 10 — Choosing Where to Convert Entity to Record

A JPA entity has lazy getters and ORM-tracked setters. Sketch an adapter building an `OrderSnapshot` from the entity for pure functions. Identify the transaction boundary needed when reading lazy fields.

### Exercise 11 — Compare Behavior Under Dependency Failures

Write trace-recording fake `OrderStore` and `OrderEvents`. Run old and new versions on identical inputs. Compare returns/exceptions/traces. Include one store failure and one event failure.

### Exercise 12 — Shadow Mode Without Double Side Effects

Design a flow running `legacyPricing` and `newPricing` on the **same snapshot** and sending only one outcome to `store.save`. Create discrepancy metrics and explain why both real `CheckoutService`s cannot be invoked together.

### Exercise 13 — Stable Feature Flags

Design routing 5% of tenants to the new implementation so each tenant consistently follows the same path across calls. Describe error-rate monitoring and rollback criteria. Note rollback limits if schemas already changed.

### Exercise 14 — Concurrency and Collections

Analyze both snippets:

```java
lines.parallelStream().forEach(
    line -> totals.add(line.unitPriceVnd())
);

List<Long> values = lines.stream()
    .map(OrderLine::unitPriceVnd)
    .toList();
```

State assumptions on thread safety of `totals`, mutability of the result list, and encounter order.

### Exercise 15 — Diff Tests and Edge Inputs

Build an input suite with an empty list, negative price, quantity 0, list containing a null element, values near `Long.MAX_VALUE`, and multiple lines. For each case, describe expected results/exceptions and traces in both versions.

### Exercise 16 — Deciding Not to Refactor

A short loop is already clear, mutates only a local accumulator, performs no I/O, has tests, and has no performance bottlenecks. Is it worth rewriting into three layers of `flatMap`/`reduce`? Give criteria on clarity, correctness, testability, and maintenance cost.

### Exercise 17 — Separating Features from Refactoring

The team simultaneously wants 12% VIP discounts, updated notification emails, and FP migration. Propose a small sequence of changes, matching tests, and rollback paths. Distinguish **structural** commits from **policy-changing** commits.

### Exercise 18 — Preparing a Review Summary

Write a concise Pull Request description for extracting `QuoteCalculator`: state scope, preserved behaviors, test list, changes **intentionally deferred**, remaining risks, and next steps. Do not claim “zero risk” just because unit tests pass.

## 36. Self-Assessment Questions

1. How does behavior-preserving refactoring differ from bug fixing?
2. Why are equal return values insufficient to prove two services equivalent?
3. Which side effects commonly require preserving exact order?
4. What do characterization tests clarify, and what do they fail to prove?
5. Why are dependency-failure tests just as important as happy-path tests?
6. Can a functional core use local mutation?
7. What conditions make `QuoteCalculator` deterministic?
8. If an input `List` is concurrently mutated, how is the purity assumption affected?
9. Why should `+` not be swapped for `Math.addExact` inside a refactor-only commit?
10. How does integer division in the VIP policy affect outputs?
11. Where can seams live in an OOP system?
12. Does a single-abstract-method interface automatically guarantee pure callbacks?
13. Why can internal DTOs/records carry lower risk than changing JPA entities?
14. How can identity of a mutable object be part of public behavior?
15. Does `List.copyOf` create deep immutability or only a structural snapshot?
16. How does `Stream.toList()` differ critically from a legacy `ArrayList`?
17. Does `Collectors.toList()` guarantee returning a mutable `ArrayList`?
18. Does `findAny` guarantee picking the first element in encounter order?
19. Why can parallel `forEach` alter audit ordering?
20. Why can `Optional.orElse(expensive())` do extra work?
21. Can `Optional.empty()` express DB unavailability?
22. Why is when a lazy getter is read part of behavior?
23. What does using `Clock.fixed` make testable?
24. When does a synchronous → asynchronous change break caller contracts?
25. Does a DB transaction automatically roll back an already-sent email/event?
26. Why should shadow mode never run two services with real side effects?
27. Can a feature flag undo already-written data?
28. What should differential tests compare besides the result?
29. Can golden masters freeze legacy bugs?
30. When must both event order and event count be checked?
31. Which invariants require explicit preconditions before property-testing?
32. Does adding an internal record require changing the public API?
33. Why separate changing exception contracts from restructuring loops?
34. In what cases is keeping OOP the better choice?
35. When is a local loop preferable to a complex Stream?
36. If a PR changes schema, transactions, numeric types, and FP patterns together, how should it be split?
37. Which criteria justify ramping up a canary percentage?
38. After swapping internal implementations, why are integration tests still needed?
39. Must an “equivalent” change have identical computation speed?
40. Which FP practices separate calculation from I/O without discarding OOP classes?

## 37. Conclusion: Safe Refactoring Is Evidence-Backed Structural Change

Incremental refactoring from OOP to functional style is not a contest to rewrite the most syntax. The goal is **making calculations easier to reason about and test, while keeping running application behavior under control**.

A sustainable workflow:

```text
Characterize legacy behavior
          │
          ▼
Capture observable contract
          │
          ▼
Extract a small pure calculation
          │
          ▼
Keep imperative shell + public API stable
          │
          ▼
Run unit + integration + differential tests
          │
          ▼
Review order, errors, mutation, concurrency
          │
          ▼
Ship gradually, observe and preserve rollback path
```

Functional thinking offers powerful tools: value transformations, immutable data, higher-order functions, composition, `map`/`flatMap`, effect separation, and law-based reasoning. Object-oriented programming retains its role in managing resources, lifecycles, transactions, repositories, and framework integration. The two styles **do not have to oppose each other**; they can coexist and complement one another across clearly named boundaries.

**Final principle:** Before every change, answer three questions: **which behavior must be preserved, what evidence proves it was preserved, and what is the rollback path if assumptions fail**. Once those three questions have concrete answers, bringing Functional Programming into existing Java systems becomes a truly controlled improvement.
