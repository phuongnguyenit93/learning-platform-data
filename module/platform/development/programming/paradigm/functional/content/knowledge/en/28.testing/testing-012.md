# Keeping Tests Focused on Behavior Instead of Copying Implementation Details

## 1. A Good Test Suite Must Survive Valid Refactors

In functional programming, a piece of logic can be expressed as a loop, `map`/`filter`/`reduce`, function composition, a fold, or a collector. When these formulations share identical contract behavior, changing the code structure should not cause hundreds of unrelated tests to break together.

Yet it is remarkably easy to couple tests to **how a function happens to be written**, such as:

- Demanding an internal helper be called exactly three times.
- Asserting the algorithm uses `ArrayList` instead of `Stream.toList()` even when collection implementation is not in the contract.
- Mocking every pure calculation and verifying every `map`, `filter`, or repository adapter call.
- Relying on unpromised `HashMap` iteration order.
- Asserting a specific thread executed a lambda in `parallelStream`.
- Copying the exact production formula into `expected` computation code.

Such tests can **turn red on valid refactors** and **stay green when business outcomes are wrong**.

This lesson belongs to the **Testing** chapter of the **FUNCTIONAL_PROGRAMMING** module. The module's overarching scope is functional thinking at the language-model level: pure functions, immutable data, higher-order functions, composition, recursion, lazy evaluation, side effects, Functor/Monad, and software design trade-offs. This lesson focuses on one principle: **test what the system must do, not the accidental steps the implementation currently takes**.

Examples use Java 17, JUnit Jupiter 5, and simple repository interactions. No specific mocking library is required to grasp this mindset.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish observable behavior from implementation details.
2. Specify input, output, error, and side-effect contracts before choosing assertions.
3. Write tests independent of loops, Streams, and how helpers are factored.
4. Derive oracles from requirements rather than copying production algorithms.
5. Combine example tests, boundary tests, property-based testing, and metamorphic testing.
6. Use fakes, spies, or mocks when **interaction itself** belongs to the contract.
7. Handle the difference between required ordering behavior and unguaranteed internal ordering.
8. Test `Optional`, `Result`, immutability, and composition laws accurately.
9. Reduce flaky tests involving clocks, async execution, lazy evaluation, or parallel Streams.
10. Evaluate any test: does it catch business bugs, or does it merely obstruct refactoring?

## 2. "Behavior" Means More Than Just Return Values

An overly narrow view is "testing behavior = `assertEquals(expected, actual)`." For **pure functions**, return values are usually the main observation. Yet for an **effectful service**, the contract may also include:

| Dimension | Observable Behavior That May Need Preservation |
| --- | --- |
| Return value | Exact DTO, monetary amount, status |
| Missing outcome | `Optional.empty()`, empty list, `NotFound` state |
| Errors | Exception type, error code, throwing condition |
| Inputs | Leaving caller collections or objects untouched |
| Output ordering | Earliest item, priority order, sorted list |
| Persistence | Whether data was saved, and exact saved values |
| External calls | Whether events emitted, APIs called, or notifications sent |
| Side-effect ordering | Persisting before emitting events, if contract requires |
| Transactions | Commit, rollback, and idempotency per spec |
| Timing | Deadlines, timeouts, and latency bounds if an SLO |
| Resources | Closing files/streams/connections to avoid leaks |

Therefore, "do not test implementation details" **does not** mean ignoring all interactions. It means testing interactions **only when they belong to the contract**, without locking tests onto how a service calls internal helpers.

### 2.1. A Model for Classifying Observations

```text
                 INPUT
                   │
                   ▼
              System under test
                   │
        ┌──────────┼──────────┐
        ▼          ▼          ▼
      VALUE       ERROR      EFFECTS
        │          │          │
        └──────────┼──────────┘
                   ▼
            Public contract
                   │
                   ▼
              Assertions
```

If a function returns the right money amount yet writes two database records, asserting only the return value is insufficient. If a pure transformation returns the right `List` without promising a concrete list class, asserting `ArrayList` is overly tight.

## 3. Black-Box vs. White-Box Testing: Not an Either/Or Choice

**Black-box testing** selects inputs and observes outputs/behavior through public APIs without knowing the internal algorithm. **White-box testing** leverages knowledge of branches, paths, or structure to pick tests.

In practice, the two **complement each other**:

- Reading code to spot overflow risks or missing-data paths makes sense.
- Using coverage to find untested branches makes sense.
- Using branch knowledge to design boundary cases makes sense.
- Yet final assertions should verify **rules that must hold**, not "line 42 executed."

A strong test can be **informed by reading the implementation** while still **phrased in the language of the contract**.

### 3.1. Signs a Test Is Overly Coupled to Implementation

Ask: "If I replace a loop with a fold **preserving exact outputs**, which tests break?" If the answer is "many tests break because helper calls changed," the tests are overly coupled to details.

Conversely, if changing the calculation drops an error case, tests **should fail**. That is what tests are for.

## 4. Running Example: Order Quoting Contract

We compute a quote from line items:

- Each line's quantity must be **positive**.
- Unit price in integer VND must be **non-negative**.
- Each line contributes `quantity × unitPriceVnd`.
- Totals must fit in `long`: if multiplication or addition overflows, throw `ArithmeticException`.
- VIP customers get **10% off the subtotal**, rounded down via integer division.
- Empty orders are accepted and return zeros across all fields.
- The function **does not mutate** inputs.
- For valid inputs, identical lines and VIP flag yield the same `Quote`.

This is an **educational example contract**, not a real enterprise discount rule.

### 4.1. Java 17 Data Types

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
```

`record`s provide component-wise equality, convenient for comparing results **by content**.

### 4.2. Implementation A Using a Loop

```java
final class Pricing {
    private Pricing() {}

    static Quote quote(List<OrderLine> lines, boolean vip) {
        Objects.requireNonNull(lines, "lines");

        long subtotal = 0L;

        for (OrderLine line : lines) {
            Objects.requireNonNull(line, "line");

            if (line.quantity() <= 0) {
                throw new IllegalArgumentException(
                    "quantity must be positive"
                );
            }

            if (line.unitPriceVnd() < 0) {
                throw new IllegalArgumentException(
                    "unit price must be nonnegative"
                );
            }

            long amount = Math.multiplyExact(
                (long) line.quantity(),
                line.unitPriceVnd()
            );

            subtotal = Math.addExact(subtotal, amount);
        }

        long discount = vip ? subtotal / 10L : 0L;

        return new Quote(
            subtotal,
            discount,
            subtotal - discount
        );
    }
}
```

Local variable `subtotal` mutates inside the method, yet no reference to it escapes. With stable inputs, zero I/O, and no caller mutation, this is a **deterministic, side-effect-free computation** over the stated domain.

### 4.3. Defining "Correct" for the Problem

Two-line example:

```text
BOOK: quantity 2 × price 101 = 202
PEN:  quantity 1 × price 10  = 10

subtotal = 212
VIP discount = floor(212 / 10) = 21
total = 191
```

This gives an oracle via **hand calculation**, completely independent of whether production uses a loop or a `Stream`.

## 5. Write Tests from the Contract, Not from Internal Steps

With JUnit 5:

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;
import java.util.List;

class PricingTest {
    @Test
    void vipQuoteUsesSubtotalAndFloorDiscount() {
        Quote result = Pricing.quote(
            List.of(
                new OrderLine("BOOK", 2, 101L),
                new OrderLine("PEN", 1, 10L)
            ),
            true
        );

        assertEquals(
            new Quote(212L, 21L, 191L),
            result
        );
    }

    @Test
    void regularCustomerReceivesNoDiscount() {
        Quote result = Pricing.quote(
            List.of(new OrderLine("BOOK", 2, 101L)),
            false
        );

        assertEquals(
            new Quote(202L, 0L, 202L),
            result
        );
    }

    @Test
    void emptyOrderHasZeroQuote() {
        assertEquals(
            new Quote(0L, 0L, 0L),
            Pricing.quote(List.of(), true)
        );
    }
}
```

These tests do not care whether implementation uses:

- `for` or `reduce`.
- A local mutable accumulator or an intermediate record.
- A `lineAmount` helper or an inline expression.
- Sequential `Stream` or another semantics-preserving computation.

They care that **the `Quote` is right**.

### 5.1. Also Test Failure Cases

```java
@Test
void rejectsZeroQuantity() {
    var lines = List.of(
        new OrderLine("BOOK", 0, 100L)
    );

    var error = assertThrows(
        IllegalArgumentException.class,
        () -> Pricing.quote(lines, false)
    );

    assertEquals(
        "quantity must be positive",
        error.getMessage()
    );
}
```

Here the exception message is asserted because **the example contract explicitly chose that message**. If messages are not part of the API, strict character-by-character assertions create needless friction; prefer **structured error codes** or error types and key details.

## 6. Example of Over-Coupled Testing: Mocking Every Helper Call

Suppose line calculation goes through an interface:

```java
@FunctionalInterface
interface LineAmount {
    long calculate(OrderLine line);
}
```

A test can easily turn into:

```java
// Mocking-style pseudocode; independent of any specific library.
//
// verify(lineAmount).calculate(lines.get(0));
// verify(lineAmount).calculate(lines.get(1));
// verify(lineAmount, times(2)).calculate(any());
// verifyNoMoreInteractions(lineAmount);
```

This test answers **"how many times did the service call the helper?"**, not "is the quote right?" Refactoring a pure computation to compute `quantity × unitPrice` inline turns the test red even when every `Quote` stays right.

### 6.1. When Do Call Counts Belong to Behavior?

If the interface is an **external payment gateway** billing per request, call count directly impacts billing and transactions; then count is business-meaningful.

By contrast, if an interface merely wraps multiplying two numbers, calling it once or twice is internal detail **unless performance or invocation limits are an explicit requirement**.

**Rule:** Do not ban mocking; require **justifying why any asserted interaction belongs to the contract**.

## 7. Refactoring Loop to Stream: Well-Written Tests Need No Edits

Another implementation can extract validation and mapping:

```java
static long amountOf(OrderLine line) {
    Objects.requireNonNull(line, "line");

    if (line.quantity() <= 0) {
        throw new IllegalArgumentException(
            "quantity must be positive"
        );
    }

    if (line.unitPriceVnd() < 0) {
        throw new IllegalArgumentException(
            "unit price must be nonnegative"
        );
    }

    return Math.multiplyExact(
        (long) line.quantity(),
        line.unitPriceVnd()
    );
}

static Quote quoteWithStream(
    List<OrderLine> lines,
    boolean vip
) {
    Objects.requireNonNull(lines, "lines");

    long subtotal = lines.stream()
        .mapToLong(Pricing::amountOf)
        .reduce(0L, Math::addExact);

    long discount = vip ? subtotal / 10L : 0L;

    return new Quote(
        subtotal,
        discount,
        subtotal - discount
    );
}
```

This example uses `Pricing::amountOf` assuming both methods live in `Pricing`. If placed elsewhere, adjust the class qualifier.

In a **sequential** pipeline, list traversal order and checked arithmetic mirror the loop's contract. Still, be cautious when:

- Switching to `parallelStream`: which error surfaces first and merge order can change.
- Multiple items are invalid and the contract specifies **which error appears first**.
- Data has mutable aliases or sources mutating concurrently.
- Mappers/validators perform I/O or read clocks.
- Replacing `reduce(0L, Math::addExact)` with `sum()`: silently drops overflow detection.

Tests should **catch meaningful behavioral changes**, not demand every implementation share identical helper call graphs.

## 8. Value Equivalence Is Not Enough: Verify Input Stays Unmutated

A "pure" computation in an application usually requires at least two guarantees:

1. Output depends solely on stable inputs.
2. No caller-observable state is mutated.

```java
import java.util.ArrayList;
import java.util.List;

@Test
void quoteDoesNotMutateCallerList() {
    List<OrderLine> lines = new ArrayList<>(
        List.of(
            new OrderLine("A", 2, 10L),
            new OrderLine("B", 1, 5L)
        )
    );

    List<OrderLine> before = List.copyOf(lines);

    Pricing.quote(lines, false);

    assertEquals(before, lines);
}
```

This test **guards part of the behavior**: list order, size, and contents stay untouched.

Never infer from this test alone that nested objects are immutable. If elements were mutable entities, `List.copyOf` only copies structure, not deep element state. When deep immutability is in the contract, try mutating element fields or use value snapshots.

### 8.1. Identity and Equality Are Different Questions

`assertEquals` checks `equals`; `assertSame` demands **the exact same instance**.

For pure functions returning value records, equality usually suffices. For legacy OOP APIs promising to update **the passed-in object in place**, identity/mutation can be real contract behavior, not an irrelevant detail.

## 9. Do Not Copy Production Formulas to Compute Expected Values

An anti-pattern:

```java
long subtotal = lines.stream()
    .mapToLong(line ->
        line.quantity() * line.unitPriceVnd())
    .sum();

long expectedDiscount =
    vip ? subtotal / 10 : 0;

assertEquals(
    expectedDiscount,
    Pricing.quote(lines, vip).discountVnd()
);
```

If production has a multiplication or overflow defect and the test copies the same logic, both sides **fail identically**. When complex math genuinely needs an algorithmic oracle, build an **independent reference implementation**, use higher-precision numeric types, or use hand-calculated data.

### 9.1. Hand-Calculated Expectation Table

```text
Input: one line, qty=1, price=9, VIP
Expected: subtotal=9, discount=0, total=9

Input: one line, qty=1, price=10, VIP
Expected: subtotal=10, discount=1, total=9

Input: two lines, (2×101) and (1×10), VIP
Expected: subtotal=212, discount=21, total=191
```

Cases **9/10/11** around the integer-division boundary catch far more bugs than round numbers like `1000`.

### 9.2. Conditional Oracle Using `BigInteger`

When production uses `long` and forbids overflow, tests can use `BigInteger` to determine **which inputs must succeed** and which must throw `ArithmeticException`. Avoid copying production rounding bugs blindly; pair with hand-calculated examples.

## 10. Partitioning Data Domains Leads to Clear Behavior Tests

Instead of deriving tests from every `if` statement, start from the contract:

| Dimension | Data Class | Behavior |
| --- | --- | --- |
| Quantity | `<=0` | Rejected |
| Quantity | `>=1` | Included if price valid |
| Unit price | `<0` | Rejected |
| Unit price | `=0` | Line amount 0 |
| Unit price | `>0` | Positive amount if no overflow |
| VIP | `true` | 10% floor discount |
| VIP | `false` | No discount |
| Lines | Empty | Zero quote |
| Lines | One line | Exact `quantity × price` |
| Lines | Multiple lines | Exact sum |
| Product/sum | Overflows | `ArithmeticException` |

**Boundary values** for `quantity > 0` are `0` and `1`, not redundant `5, 6, 7` from the same equivalence class.

### 10.1. Testing at Overflow Boundaries

```java
@Test
void acceptsLastSafePriceForTwoUnits() {
    long price = Long.MAX_VALUE / 2;

    Quote quote = Pricing.quote(
        List.of(new OrderLine("A", 2, price)),
        false
    );

    assertEquals(price * 2, quote.totalVnd());
}

@Test
void rejectsPriceImmediatelyAboveSafeBoundary() {
    long price = Long.MAX_VALUE / 2 + 1;

    assertThrows(
        ArithmeticException.class,
        () -> Pricing.quote(
            List.of(new OrderLine("A", 2, price)),
            false
        )
    );
}
```

This guards **the overflow-prevention contract**, without forcing production to call `Math.multiplyExact` specifically. An implementation using `BigInteger` with range checks before converting to `long` also passes.

## 11. Parameterized Tests Express Decision Tables, Not Branch IDs

JUnit Jupiter supports `@ParameterizedTest`:

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

@ParameterizedTest
@CsvSource({
    "9,  0, 9",
    "10, 1, 9",
    "11, 1, 10",
    "99, 9, 90",
    "100,10,90",
    "101,10,91"
})
void vipDiscountUsesFloorDivision(
    long unitPrice,
    long expectedDiscount,
    long expectedTotal
) {
    Quote quote = Pricing.quote(
        List.of(new OrderLine("A", 1, unitPrice)),
        true
    );

    assertEquals(expectedDiscount, quote.discountVnd());
    assertEquals(expectedTotal, quote.totalVnd());
}
```

The test expresses **input–output relationships**. It does not care whether implementation writes `vip ? subtotal / 10L : 0L` inline or calls a `vipDiscount` helper.

### 11.1. A Single Test Should Not Bundle Unrelated Goals

If one test checks VIP rules, null exceptions, and repository non-invocation simultaneously, failures obscure which contract broke.

Split into **behavior-named tests**: `returnsZeroForEmptyOrder`, `rejectsNegativePrice`, `doesNotPersistInvalidOrder`.

## 12. Property-Based Testing: Outcome Laws Instead of Execution Details

A handful of examples cannot cover every combination. State general properties:

For all valid `List`s where multiplication and summation do not overflow:

```text
subtotal >= 0
0 <= discount <= subtotal
total = subtotal - discount

If vip=false:
    discount = 0
    total = subtotal

If vip=true:
    discount = floor(subtotal / 10)
```

These properties need no knowledge of helper counts, accumulators, pipeline splits, or private classes.

### 12.1. Do Not Forget Preconditions

If inputs contain `quantity = 0` or negative prices, the function throws instead of returning a `Quote`. Generators/properties must either:

- Restrict generation to **the valid domain** when checking output invariants; or
- Use a separate property asserting out-of-domain inputs are properly rejected.

Otherwise, tests fail due to generator domain mistakes rather than implementation bugs.

### 12.2. Avoid Overly Weak Properties

`subtotal >= 0` holds for many broken implementations, including one always returning `subtotal = 0`. Combine properties with:

- Exact-expected example tests.
- Boundary cases.
- Independent shift relations like adding a line with known amount.
- Alternative arithmetic oracles for aggregations.

## 13. Metamorphic Testing: Checking Relations Across Invocations

A *metamorphic relation* states what must hold when inputs change in a controlled way.

With non-negative unit prices, valid lines, and no overflow, concatenating two lists gives:

```text
subtotal(xs ++ ys)
    =
subtotal(xs) + subtotal(ys)
```

Example:

```java
List<OrderLine> left = List.of(
    new OrderLine("A", 2, 10L)
);

List<OrderLine> right = List.of(
    new OrderLine("B", 3, 5L)
);

long combined = Pricing.quote(
    List.of(
        new OrderLine("A", 2, 10L),
        new OrderLine("B", 3, 5L)
    ),
    false
).subtotalVnd();

long separate =
    Pricing.quote(left, false).subtotalVnd()
    + Pricing.quote(right, false).subtotalVnd();

assertEquals(separate, combined);
```

### 13.1. Do Not Assume Additivity for Every Component

`discount(xs ++ ys)` **need not** equal `discount(xs) + discount(ys)` because floor division applies to **the combined subtotal**. With two lines of 9 VND each:

```text
discount(9 + 9) = floor(18 / 10) = 1
discount(9) + discount(9) = 0 + 0 = 0
```

A plausible-sounding law can contradict the contract. Testing false laws pushes production away from business requirements.

### 13.2. Does Permuting Order Always Preserve Behavior?

When **all lines are valid**, amounts do not overflow, and only `Quote` is observed, permuting lines leaves totals unchanged. Yet when multiple lines are invalid, **which exception throws first** can depend on order. If a service audits lines sequentially, effect ordering can change too.

Every property must document **what is observed and its preconditions**.

## 14. Testing Functor/Monad Laws by Outcomes, Not Callback Calls

Functional Programming uses algebraic laws to reason about transformations. For `Optional<T>` and pure, total, non-null-compliant callbacks:

**Identity of `map`**:

```text
m.map(identity) = m
```

**Composition of `map`**:

```text
m.map(f).map(g)
    =
m.map(x -> g(f(x)))
```

**Associativity of `flatMap`**:

```text
m.flatMap(f).flatMap(g)
    =
m.flatMap(x -> f(x).flatMap(g))
```

Tests compare `Optional` via `equals`, never demanding callbacks pass through any specific internal helper.

### 14.1. Test Both `Some` and `None`

```java
import java.util.Optional;
import java.util.function.Function;

Optional<Integer> some = Optional.of(4);
Optional<Integer> none = Optional.empty();

assertEquals(
    some,
    some.map(Function.identity())
);

assertEquals(
    none,
    none.map(Function.identity())
);
```

With `flatMap`, include callbacks returning `Some` **and** `None`; testing only all-success paths misses failure-context preservation bugs.

### 14.2. Never Ignore Law Preconditions

`Optional.map` turns `null` mapper returns into empty, while `flatMap` rejects callbacks returning `null`. Callbacks with side effects or nullable returns may violate laws across certain observations. Property tests should generate **pure, deterministic, null-contract-compliant functions**, without generalizing abstract laws to arbitrary Java callbacks.

## 15. What Is Reasonable Mocking in Functional Core / Imperative Shell?

A system structured cleanly separates layers:

```text
Request
   │
   ▼
Imperative shell
   │ load records
   ▼
Functional core
   │ calculate / validate
   ▼
Result / Quote
   │
   ▼
Imperative shell
   │ persist / emit
   ▼
External effects
```

For the **functional core**, direct input/output tests are fast and clear. For the **imperative shell**, a fake repository or fake publisher verifies **required side effects** without hitting external systems.

### 15.1. Do Not Mock Values

If the core accepts `List<OrderLine>`, never mock `List` or stub `OrderLine::quantity` getters. Using real records/value objects keeps tests faithful to the data model.

### 15.2. Mocks Can Over-Constrain Tests

Example:

```text
verify(repository).find(...)
verify(mapper).toDomain(...)
verify(calculator).calculate(...)
verify(mapper).toDto(...)
verify(publisher).send(...)
```

If only `repository` and `publisher` are effect boundaries, verifying internal mappers and calculators locks tests to the current call diagram. Valid refactors—merging two mappers or inlining a helper—fail tests pointlessly.

**Better direction:** Test the core via return values, and test the shell via **observable state at effect boundaries**.

## 16. Service with Effects: Test Exactly What Is Promised

Suppose a service saves a quote and then emits an event:

```java
interface QuoteStore {
    void save(String orderId, Quote quote);
}

interface QuoteEvents {
    void quoted(String orderId, Quote quote);
}

final class CheckoutService {
    private final QuoteStore store;
    private final QuoteEvents events;

    CheckoutService(
        QuoteStore store,
        QuoteEvents events
    ) {
        this.store = java.util.Objects.requireNonNull(store);
        this.events = java.util.Objects.requireNonNull(events);
    }

    Quote checkout(
        String orderId,
        List<OrderLine> lines,
        boolean vip
    ) {
        java.util.Objects.requireNonNull(orderId, "orderId");

        Quote quote = Pricing.quote(lines, vip);
        store.save(orderId, quote);
        events.quoted(orderId, quote);

        return quote;
    }
}
```

Contract to preserve:

- On valid inputs, save **one right `Quote`**.
- Emit one event with that `Quote` **after** saving.
- If quoting fails, **call neither port**.
- If storing fails before returning, **do not call `events`**.
- If event publishing fails, `store` was already called; real systems must document transaction/outbox handling.

### 16.1. Trace-Recording Fakes

```java
import java.util.ArrayList;
import java.util.List;

@Test
void savesBeforePublishingOneCorrectQuote() {
    List<String> trace = new ArrayList<>();

    QuoteStore store = (id, quote) ->
        trace.add("saved:" + id + ":" + quote.totalVnd());

    QuoteEvents events = (id, quote) ->
        trace.add("event:" + id + ":" + quote.totalVnd());

    CheckoutService service =
        new CheckoutService(store, events);

    Quote actual = service.checkout(
        "O-1",
        List.of(new OrderLine("A", 1, 100L)),
        true
    );

    assertEquals(
        new Quote(100L, 10L, 90L),
        actual
    );

    assertEquals(
        List.of(
            "saved:O-1:90",
            "event:O-1:90"
        ),
        trace
    );
}
```

This test does not require the core to use `reduce` or `for`. It requires only **the committed trace of two effects**.

### 16.2. Why Is Ordering Not an Internal Detail Here?

If the event fired before saving, consumers could read a quote that does not exist yet. Because business rules state "save first, then notify," this ordering belongs to the contract, so tests **should fail** if reversed.

Not every ordering matters. If two independent metrics have no ordering constraint, asserting their recording order creates unnecessary brittleness.

## 17. Testing Effect Failures: Do Not Test Only the Happy Path

A fake store can throw:

```java
@Test
void storeFailurePreventsPublishing() {
    List<String> trace = new ArrayList<>();

    QuoteStore store = (id, quote) -> {
        trace.add("save");
        throw new IllegalStateException("database unavailable");
    };

    QuoteEvents events = (id, quote) ->
        trace.add("event");

    CheckoutService service =
        new CheckoutService(store, events);

    assertThrows(
        IllegalStateException.class,
        () -> service.checkout(
            "O-2",
            List.of(new OrderLine("A", 1, 10L)),
            false
        )
    );

    assertEquals(List.of("save"), trace);
}
```

Another test should verify invalid quotes trigger zero effects:

```java
@Test
void invalidInputNeverReachesEffects() {
    List<String> trace = new ArrayList<>();

    QuoteStore store = (id, quote) ->
        trace.add("save");

    QuoteEvents events = (id, quote) ->
        trace.add("event");

    CheckoutService service =
        new CheckoutService(store, events);

    assertThrows(
        IllegalArgumentException.class,
        () -> service.checkout(
            "O-3",
            List.of(new OrderLine("A", 0, 10L)),
            false
        )
    );

    assertEquals(List.of(), trace);
}
```

### 17.1. Limits of Fakes

Trace-recording fakes prove **code invocation order**, not that a real DB transaction committed/rolled back or a real broker delivered messages. Where those belong to the contract, add **integration tests** against real databases/brokers/test environments.

Never treat "mock verification passed" as full proof for distributed systems.

## 18. State-Based vs. Interaction-Based Tests: Choose by Contract

Two common observation styles:

**State-based:** execute an action, then inspect final state.

```java
// Example with in-memory repository.
service.checkout(...);
assertEquals(expected, fakeStore.find("O-1"));
```

**Interaction-based:** inspect which ports were called, how often, and in what order.

```java
// Trace across effect ports.
assertEquals(List.of("save", "publish"), trace);
```

Both have clear roles:

| Context | What to Prioritize |
| --- | --- |
| Pure data transformation | Content of output values |
| Repository with persistence contract | Persisted state |
| API required to send only one payment charge | Effect count |
| Workflow required to save before emitting event | Interaction order |
| Pure helper `calculateTax` | No invocation verification needed |
| DTO → domain mapping | Mapping result, no mocking every getter |

One test can check both when they verify **two independent business requirements**. What matters is not assertion count, but whether every assertion ties to the contract.

## 19. Changing Class Organization Should Not Break Tests

A test reaching into private methods via reflection:

```java
// Pseudocode illustrating brittle testing:
// Method m = Pricing.class.getDeclaredMethod("sumLines", List.class);
// m.setAccessible(true);
// long total = (long) m.invoke(null, lines);
```

If `sumLines` disappears when refactoring to `mapToLong`, the test fails even though `Pricing.quote` works fine. Unless a private method implements a complex algorithm worthy of **extraction into its own component with its own contract**, test through public entry points.

### 19.1. When Does a Helper Deserve Its Own Tests?

When a helper has a **stable contract, clear domain name, multiple callers**, and independent meaning, promote it into an explicit component like `DiscountPolicy` or `MoneyMath`. Testing it then tests a behavioral contract, not an implementation detail.

Never widen visibility to `public` solely to test a one-line multiplication.

## 20. Testing Lazy Evaluation: Test Avoided Work When Required

`Optional.orElse` and `orElseGet` differ:

```java
Optional<String> userName = Optional.of("Lan");

String eager = userName.orElse(expensiveDefault());
// expensiveDefault() is evaluated before orElse runs.

String lazy = userName.orElseGet(() -> expensiveDefault());
// Supplier is NOT called when Optional holds a value.
```

If the fallback performs costly I/O or has side effects, "not calling when unnecessary" can be **required behavior**.

### 20.1. Testing Laziness via a Meaningful Dependency

```java
import java.util.Optional;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.Supplier;

static String preferredName(
    Optional<String> primary,
    Supplier<String> fallback
) {
    return primary.orElseGet(fallback);
}

@Test
void doesNotRequestFallbackWhenPrimaryExists() {
    AtomicInteger calls = new AtomicInteger();

    String result = preferredName(
        Optional.of("Lan"),
        () -> {
            calls.incrementAndGet();
            return "Anonymous";
        }
    );

    assertEquals("Lan", result);
    assertEquals(0, calls.get());
}
```

Here supplier invocation count tests **the contract to avoid invoking a fallback source**, not an arbitrary internal helper call count. Also test the empty primary branch where the fallback is called once.

### 20.2. Do Not Equate Every Callback with an Effect

If a callback is pure addition, do not attach a counter just to assert it ran once. If a callback calls a network service, writes an audit record, or charges money, call count is business behavior; keep the two distinct.

## 21. Stream Short-Circuiting: Assert Results, Not Fixed Schedules

Operations like:

```text
findFirst()
findAny()
anyMatch(p)
allMatch(p)
noneMatch(p)
```

can terminate early per contract, yet **do not guarantee** minimal callback counts inside parallel Streams.

### 21.1. Brittle Test with `findAny`

```java
List<Integer> values = List.of(2, 4, 6, 8);

// Wrong assertion for arbitrary selection:
// assertEquals(2, values.parallelStream()
//     .findAny().orElseThrow());
```

A proper `findAny` test checks that the returned element **comes from the source** and satisfies the predicate. If business rules require the first element in encounter order, use `findFirst` and assert that exact element.

### 21.2. Tests Coupled to Predicate Call Counts

```java
// Do not turn this into a general contract:
// assertEquals(3, predicateCallCounter.get());
```

In a parallel Stream, multiple workers may evaluate elements before shutdown propagates. Different JVMs or split strategies can call predicates different numbers of times while remaining valid.

If the real requirement is "never execute more than N external transactions," never rely on Stream short-circuiting to enforce transaction caps; design bounded effect mechanisms, cancellation, and idempotency explicitly.

## 22. Streams and Ordering: Assert Order Only When Guaranteed

`List.stream()` has encounter order. `HashSet.stream()` does not promise insertion order. Default `groupingBy` does not promise iteration order of the resulting `Map`.

Example:

```java
List<Integer> values = List.of(8, 3, 5);

assertEquals(
    Optional.of(8),
    values.stream().findFirst()
);
```

For `List`, `findFirst` must return `8`. Yet:

```java
java.util.Set<Integer> set =
    new java.util.HashSet<>(values);

var first = set.stream().findFirst();
```

must not assert `first` is always `8` or `3` without an ordering contract.

### 22.1. When Business Logic Needs Order, Make It Explicit

If the rule is "pick the earliest transaction," use a comparator on timestamp (plus tie-breaker) or a repository contract returning sorted lists:

```java
record Event(String id, long createdAt) {}

Optional<Event> earliest = events.stream()
    .min(
        java.util.Comparator
            .comparingLong(Event::createdAt)
            .thenComparing(Event::id)
    );
```

Tests then check **selection by explicit criteria**, never accidental iteration order of an unordered collection.

## 23. `Optional`: Test Both States, Never Confuse Absence with Errors

`Optional<T>` models **Some/None**. A lookup:

```java
static Optional<String> findEmail(
    String customerId,
    java.util.Map<String, String> emails
) {
    return Optional.ofNullable(emails.get(customerId));
}
```

can be tested as:

```java
@Test
void findsEmailWhenPresent() {
    assertEquals(
        Optional.of("lan@example.test"),
        findEmail(
            "C-1",
            java.util.Map.of("C-1", "lan@example.test")
        )
    );
}

@Test
void returnsEmptyWhenMissing() {
    assertEquals(
        Optional.empty(),
        findEmail("unknown", java.util.Map.of())
    );
}
```

Yet if a database query fails, never convert the exception into `Optional.empty()` merely because "empty results are easier to test." That alters business meaning: **not found** differs from **unable to check**.

### 23.1. Empty Differs from `Some` Containing an Empty String

```java
Optional<String> none = Optional.empty();
Optional<String> emptyString = Optional.of("");

assertNotEquals(none, emptyString);
```

If an API treats `""` as a present value, tests must preserve the distinction. If blank strings are forbidden, verify that policy where inputs are normalized/validated.

## 24. Testing `Result`: Preserve Error Branches Without Counting `flatMap` Calls

A `Result<T,E>` model usually has two variants:

```text
Ok(value)
Err(error)
```

For `flatMap` on `Result`:

| Input | Callback | Output |
| --- | --- | --- |
| `Ok` | Returns `Ok` | New `Ok` |
| `Ok` | Returns `Err` | New `Err` |
| `Err` | Not called | Original `Err` preserved |

Testing only `Ok → Ok` lets a broken implementation turning `Err` into a default `Ok` pass unnoticed.

### 24.1. Assertion Focus

- Exact variant type and payload.
- Dependent steps skipped once `Err`, if contract specifies fail-fast.
- Error codes never swallowed.
- Composition laws when callbacks are pure.
- Error ordering preserved if accumulating errors per contract.

Never assert a service uses exactly three `flatMap` calls; a later version might use `fold` or Applicative combinators with identical semantics.

## 25. Collection Contracts: Mutability Can Be Real Behavior

A common refactor:

```java
List<String> oldResult = new java.util.ArrayList<>();
oldResult.add("A");

List<String> newResult = java.util.stream.Stream
    .of("A")
    .toList();
```

Initial contents match, yet `newResult` from `Stream.toList()` (Java 16+) is **unmodifiable**. If callers previously depended on mutating the returned `List`, this refactor breaks the contract.

**Key insight:** "Behavioral testing" does not mean "test only `List` contents." When mutability belongs to the contract, test it explicitly:

```java
@Test
void returnedListAllowsCallerToAppend() {
    List<String> result = legacyApiResult();

    result.add("B");

    assertEquals(List.of("A", "B"), result);
}
```

`legacyApiResult()` represents an API promising a mutable list. If an API makes no mutability promise, this test would be overly strict.

### 25.1. Do Not Demand a Concrete Implementation Class Unnecessarily

A mutable `List` need not be `ArrayList`. Use `assertInstanceOf(ArrayList.class, result)` only when the concrete runtime class truly belongs to a compatibility contract. If callers only need `add` to work, testing `add` suffices.

## 26. Side Effects and Logging: What to Observe vs. Ignore?

Internal logs usually serve debugging. Adding or removing a debug log leaves business behavior intact, so tests asserting **exact log text** create rigid coupling.

Conversely, some logs/audits are **mandatory business or compliance evidence**. When so:

- Check audit events carry required code, subject, action, timestamp, and outcome per contract.
- Check events are emitted or suppressed on key branches.
- Check ordering when required.
- Never demand an audit log originate from one specific private method if the audit contract does not care.

### 26.1. Separate Operational Logs from Business Audit Events

`logger.debug("calling helper")` is an implementation detail. `AuditEvent("PAYMENT_APPROVED", ...)` can carry retention and security requirements. Tests must know **which kind they are verifying**.

## 27. Clocks and Dates: Avoid Runtime-Clock Dependencies

Suppose an expiration check is:

```java
import java.time.Instant;

static boolean expiredAt(
    Instant deadline,
    Instant now
) {
    return !now.isBefore(deadline);
}
```

With contract "expired at and after deadline," test three cases:

```java
Instant deadline =
    Instant.parse("2026-01-01T00:00:00Z");

assertFalse(
    expiredAt(deadline, deadline.minusNanos(1))
);

assertTrue(
    expiredAt(deadline, deadline)
);

assertTrue(
    expiredAt(deadline, deadline.plusNanos(1))
);
```

Never test by calling `Thread.sleep(100)` and `Instant.now()` to "wait until expired," because OS scheduling and CI load create flakiness.

### 27.1. Inject `Clock` at the Boundary

```java
import java.time.Clock;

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

Tests pass `Clock.fixed(...)` and known `Instant`s. The goal is verifying **expiration rules**, not whether CI sleeps accurately for N milliseconds.

If logic depends on time zones, put `ZoneId`/calendar rules in the contract and test date rollovers or DST transitions explicitly.

## 28. Asynchronous Code: Do Not Use "Wait a Bit" as an Oracle

With `CompletableFuture`, a brittle test looks like:

```java
// Flaky pattern:
// service.startAsync();
// Thread.sleep(50);
// assertEquals(expected, sharedState);
```

`Thread.sleep` never guarantees background work finished. Busy CI nodes or scheduler jitter cause random failures.

Instead, wait on **explicit completion signals**:

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;

CompletableFuture<Integer> future =
    CompletableFuture.completedFuture(42);

int value = future.get(1, TimeUnit.SECONDS);

assertEquals(42, value);
```

This illustrates a bounded timeout; for real async paths, also test **exceptional completion**, cancellation, and timeouts if part of the contract.

### 28.1. Never Assert Thread Names Unless Promised by Contract

`thenApply` and `thenApplyAsync` differ in execution mechanics; yet if an API only promises the completed value, tests should not assert executor thread names. If an API promises "callback runs on UI thread," that becomes **public behavior** worth testing.

### 28.2. Control Dependency Completion Deterministically

Use manually completable `CompletableFuture`s to simulate:

- Pending.
- Completed normally.
- Completed exceptionally.
- Two tasks completing in differing orders.

Control **causes directly**, never machine speed.

## 29. Parallel Stream Nondeterminism: Test Invariants and Membership

`parallelStream` is free to vary work splitting, reduction trees, and thread schedules. Tests must never assume:

- A predicate ran exactly three times.
- `findAny` always picks the first item.
- `forEach` runs in encounter order.
- Writing into a shared `HashMap` from callbacks is safe.
- Floating-point sums match bit-for-bit across groupings.

A better test:

```java
List<Integer> values = List.of(2, 4, 6, 8);

Optional<Integer> selected = values.parallelStream()
    .filter(n -> n > 4)
    .findAny();

assertTrue(selected.isPresent());
assertTrue(values.contains(selected.orElseThrow()));
assertTrue(selected.orElseThrow() > 4);
```

If business logic demands "the first matching item," use `findFirst` and assert exact encounter-order results.

### 29.1. Distinguish Correctness from Performance

Refactoring to parallel can actually be slower on small data. If latency is an SLO, measure with proper benchmarks or load tests in controlled environments—**never** put `assertTrue(duration < 1_000_000)` in ordinary CI unit tests.

## 30. Refactoring Suites: Same Inputs, Same Observations, Different Implementation

When comparing two quote implementations, use **differential testing**:

```java
Quote oldResult = legacyQuote(input, vip);
Quote newResult = modernQuote(input, vip);

assertEquals(oldResult, newResult);
```

Comparing only `Quote` still misses defects if one version:

- Mutates inputs.
- Throws later after causing an effect.
- Reorders emitted events.
- Returns an unmodifiable list instead of a mutable one per contract.
- Swallows infrastructure errors into Empty.

### 30.1. Behavioral Comparison Matrix

| Observation | What to Verify |
| --- | --- |
| Valid inputs | Content-equal results |
| Boundary inputs | Exact values and exceptions |
| Empty inputs | Zero/empty/exception policy |
| Invalid inputs | Error type/code and effect timing |
| Mutable inputs | Before/after state |
| I/O ports | Persisted state and critical interaction traces |
| Ordering | Ordering wherever API commits to it |
| Concurrency | Invariants, race-free boundaries |

### 30.2. Differential Tests Do Not Tell You Which Version Is Right

If both versions share a bug, comparisons still pass. If the new version intentionally fixes an old bug, it differs from legacy yet matches **the updated specification**. Keep independent requirement-based tests rather than relying solely on legacy parity.

## 31. Golden Master / Snapshot Tests: Snapshot Only Meaningful Output

Snapshots help when outputs are large JSON payloads or reports. Yet if snapshots include:

- Unrelated random IDs.
- Runtime timestamps.
- Unguaranteed `Map` key orderings.
- Non-contract serializer whitespace.
- Internal debug fields.
- Secret values.

tests fail over details **no consumer treats as contract requirements**.

### 31.1. Normalize Intentionally

For JSON, parse into structured types and compare significant fields rather than raw text. Preserve ordering assertions on **publicly ordered lists**; use membership/multiset comparisons on **unordered sets** per duplicate rules.

**Never normalize away bugs:** if a transaction ID is essential for reconciliation, do not strip it from assertions merely because it varies across runs.

### 31.2. Are Snapshots Behavioral Tests or Implementation Tests?

It depends on **what is snapshotted**. Snapshotting a stable public API response tests behavior. Snapshotting internal class names, helper call traces, or debug dumps locks internal structure.

## 32. Code Coverage: A Signal, Never an Oracle

A suite with 100% line coverage can still miss:

- Right integer-division rounding.
- Overflow boundaries.
- `Some` vs. `None` distinctions.
- Event ordering.
- Result mutability.
- Data races.
- Retry idempotency.

Calling `Pricing.quote` without asserting the returned `Quote` achieves 100% branch coverage while catching zero arithmetic bugs.

### 32.1. Using Coverage Wisely

Coverage helps ask:

> "The negative-quantity error branch was never executed. Should we add a test case?"

It fails when used as sole proof:

> "100% of lines ran, so behavior is proven correct."

Measure test quality by **fault-detection sensitivity**, not line execution counts alone.

## 33. Mutation Testing: Checking Whether Tests Catch Injected Faults

*Mutation testing* deliberately inserts small edits into implementation code to see if tests fail:

```text
quantity <= 0  → quantity < 0
discount / 10  → discount / 9
return total    → return subtotal
findFirst       → findAny
Math.addExact   → +
```

Changing `quantity <= 0` to `quantity < 0` must be caught by a `quantity = 0` test. If not, tests are missing that boundary.

### 33.1. Mutation Score Is Not an Absolute Goal

Some mutants are behaviorally equivalent within the domain, or sit in unreachable code. Never write unnatural tests solely to "kill mutants." Evaluate whether a surviving mutant represents a **realistic contract deviation** and whether tests verify the right behavior.

### 33.2. Mutation Testing Shines When Mapped to Risk

For quoting, mutants touching quantity checks, overflow checks, and rounding matter far more than renaming local variables or swapping two equivalent pure helpers.

## 34. Framework Brittle vs. Contract Brittle: Know the Difference

Some seeming implementation details actually sit on **public boundary contracts**:

- Public API JSON field names and formats.
- HTTP status codes, headers, and content types.
- Required SQL transaction commit/rollback scope.
- Report sorting order.
- List mutability if a legacy API promises callers can mutate it.
- Event schema/version payloads.
- Idempotency keys and avoiding duplicate payment charges.

Conversely, purely internal code-organization choices include:

- Private helper names.
- Whether `Stream` or `for` loops are used.
- Count of intermediate object allocations.
- Loop structure.
- Invocation counts of pure mappers.
- Internal thread scheduling without explicit promises.

### 34.1. The Deciding Question

Ask: **"Does a valid caller have the right to depend on this?"**

- If **yes**, write a unit or contract test for it.
- If **no**, avoid locking it down when outcome assertions suffice.
- If **unclear**, verify with specs, API owners, and real callers before freezing it in tests.

## 35. Keep Architecture Tests in Their Proper Layer

Some rules protect **non-runtime structural invariants** rather than business behavior:

- Forbidding domain dependencies on frameworks.
- Forbidding direct network calls inside the functional core.
- Requiring classes in a package to have no mutable fields.
- Banning insecure APIs or dependencies.

These belong in **architecture tests**, static analysis, or design-constraint checks; they do not replace behavioral unit tests.

### 35.1. Name Them Clearly to Avoid Misaligned Expectations

Label "domain layer must not depend on Spring" clearly as an **architecture test**, not a business pricing test. Clear naming helps reviewers see why a structural change intentionally fails an architectural rule.

## 36. Test Pyramid: Place Tests Where Feedback Is Best

In a Java app with a functional core:

| Layer | Target | Example |
| --- | --- | --- |
| Pure unit | Transformations, invariants, boundaries | `Pricing.quote`, `parseQuantity` |
| Component / contract | Component interactions and API contracts | `CheckoutService` with fake ports |
| Integration | DB, transactions, serialization, brokers | Persisting `Quote` and publishing via outbox |
| End-to-end | Critical user journeys | Creating an order and viewing final quote |

No fixed percentage split ("x% unit, y% integration") fits every project. Aim to **verify every risk at the lowest layer providing trustworthy evidence**, using higher layers to guard real-world wiring.

### 36.1. Unit Tests Cannot Prove Database Commits

A trace-recording fake store cannot prove a real database rolls back on failure; that requires an integration test. Conversely, never boot a full Spring context just to check that `10%` of `212` equals `21`.

## 37. Organize Tests by Intent, Not Internal Methods

A clean behavioral organization:

```text
Pricing behavior
  - empty order returns zero
  - positive quantity is accepted
  - zero/negative quantity is rejected
  - negative price is rejected
  - last safe amount succeeds
  - overflowing amount fails
  - VIP discount rounds down

Checkout effects
  - valid quote is saved once
  - event follows successful save
  - invalid quote triggers no effects
  - failed save prevents event

Optional composition
  - Some continues dependent step
  - None skips dependent step
  - fallback is lazy
  - missing data is distinct from infrastructure failure
```

If `calculateSubtotal` is renamed to `sumValidatedLines`, none of those test names need changing—showing tests track the contract.

### 37.1. One Main Reason to Fail per Test

One test does not require only a single `assert` call; "saves before publishing right quote" naturally asserts both the `Quote` and the trace. Still, avoid cramming dozens of unrelated policies into one huge, hard-to-read test.

## 38. When Is Testing Implementation Details Justified?

Special cases exist where internal mechanics become requirements:

1. **Algorithmic complexity is required:** e.g., forbidding quadratic time on large data limits.
2. **Security:** a call path must never leak sensitive values externally.
3. **Resources:** file streams must close even on error.
4. **Concurrency:** an operation must be atomic or thread-confined per contract.
5. **Laziness:** an expensive secondary API must not run when primary data exists.
6. **Compatibility:** binary or serialization formats must remain stable.

Even here, verify interactions, resource lifetimes, or structures against **stated requirements**, never "just because it's easy to verify with a mock."

### 38.1. Verify Performance Methodically

If an algorithm must process a million items within an SLO, use proper benchmarks/load tests with warm-up, realistic data, and controlled environments rather than putting noisy micro-timing asserts into every CI unit test.

## 39. Pre-Merge Test Review Checklist

| Question | Healthy Sign |
| --- | --- |
| What requirement does the test protect? | Explainable in business terms |
| Do inputs represent classes and boundaries? | Covers happy, boundary, empty, error appropriately |
| Where do expected values come from? | Spec tables, hand math, independent oracles |
| Does it duplicate production algorithms? | Avoids copying implementation logic |
| Does it rely on private helpers? | No, unless justified as its own contract |
| Which call counts are asserted? | Only meaningful side-effect interactions |
| Which orderings are asserted? | Only contractually promised orderings |
| Does it depend on clocks/threads/random? | Controlled or injected deterministically |
| Are mutations/aliases checked if needed? | Yes whenever input preservation is promised |
| Are `None`/`Err`/empty covered? | Yes for context-carrying operations |
| Does it turn red on valid refactors? | No, barring documented architectural constraints |
| Does it fail on wrong behavior? | Proven by targeted cases and strong oracles |

Avoid turning checklists into rigid dogma. One test rightly checks an interaction; another checks a single returned value. What matters is **every assertion having a clear contract reason**.

## 40. Practice Exercises: Shifting Tests from Structure to Behavior

### Exercise 1 — Spot Brittle Assertions

A test verifies `LineAmount` was called exactly three times without checking the total. Rewrite it to assert the right quote from three lines, and explain when call counts still matter.

### Exercise 2 — Refactor Without Touching Tests

Implement `Pricing.quote` with a loop and again with `mapToLong`/`reduce`. Run the identical suite for outputs, empty, invalid, and overflow cases on both. Note what breaks if `sum()` replaces `Math.addExact`.

### Exercise 3 — Independent Oracles

Given lines `2×101` and `1×10` for VIP, calculate expected values by hand. Explain why an expected value computed via production's `stream().mapToLong(...).sum()` could hide the same bug.

### Exercise 4 — Discount Boundaries

Write a `@ParameterizedTest` for totals `9,10,11,99,100,101` with VIP, catching any switch from floor division to round-to-nearest.

### Exercise 5 — Input Non-Mutation

Build an `ArrayList<OrderLine>`, snapshot it before calling `Pricing.quote`, and assert the `List` stayed unchanged. Discuss the limit if `OrderLine` held an inner mutable `List`.

### Exercise 6 — Observing Real Effects

Write trace-recording `QuoteStore` and `QuoteEvents` fakes. Assert saving the exact `Quote` happens before emitting the event, without verifying pure pricing helper calls.

### Exercise 7 — Errors Before Effects

Pass `quantity = 0`, assert the service throws and calls neither store nor events. Add a case where `store` throws and assert `events` is never called.

### Exercise 8 — Parallel `findAny`

Test `parallelStream().filter(...).findAny()` by membership and predicate satisfaction. Explain why asserting one fixed element is wrong.

### Exercise 9 — Ordered `findFirst`

Given `List` `[8,3,5]`, assert `findFirst` returns `8`. Replace `List` with `HashSet`, and explain why asserting `8` is invalid without an ordering contract.

### Exercise 10 — `Optional` and Lazy Fallbacks

Write `preferredName` taking an `Optional` and `Supplier`. Test present primary skips the fallback; empty primary invokes fallback and returns its value.

### Exercise 11 — Present Empty vs. `None`

Verify `Optional.of("")` differs from `Optional.empty()`. Define your own blank policy (accept or reject) and write tests matching it.

### Exercise 12 — Fail-Fast `Result`

Design `Result` with `Ok`/`Err` and `flatMap`. Test `Err` skips dependent callbacks, `Ok→Ok`, `Ok→Err`, and preserves error payloads.

### Exercise 13 — Functor Laws

Write property checks for `Optional.map(identity)` with `Some`/`None`, then composition with two non-null pure functions. Explain why null-returning callbacks need separate treatment.

### Exercise 14 — Metamorphic Subtotal

Verify subtotal of two concatenated valid lists equals the sum of both subtotals without overflow. Find a counterexample to **per-list additive discounts** caused by rounding.

### Exercise 15 — Mutation Testing

Suppose mutants change `quantity <= 0` to `quantity < 0`, `/10` to `/9`, and `addExact` to `+`. Propose the smallest test case catching each mutant.

### Exercise 16 — Clocks and Deadlines

Implement `expiredAt` and test before, at, and after deadline without `sleep`. Add a `Clock`-injecting adapter to simulate time.

### Exercise 17 — `CompletableFuture`

Create futures completing normally and exceptionally; test via `get(timeout)` instead of `sleep`. When is thread naming part of a contract?

### Exercise 18 — Snapshot Tests

A JSON response includes a dynamic request ID, a publicly ordered list, and an unordered metadata `Map`. Design a comparison preserving all significant fields without failing on random serialization differences.

### Exercise 19 — Testing Contract Mutability

A legacy API returns a mutable `List`. Refactoring to `Stream.toList()` breaks mutability; write a test catching that change. Then assume a **new** contract requires unmodifiability, and update the test—explaining why that is not a pure refactor.

### Exercise 20 — Auditing a Test Suite

Pick a real module and make a three-column table: **Existing Test**, **Protected Behavior**, **Coupled Implementation Details**. Propose refactoring tests only where no contract coverage is lost.

## 41. Self-Assessment Questions

1. Why can a test fail during a valid refactor?
2. What observable behaviors exist besides return values?
3. When is repository interaction part of the contract?
4. Should you mock a pure function solely to verify call counts?
5. Can a black-box test be designed after reading the code?
6. Why is copying production algorithms into `expected` risky?
7. How does domain partitioning select better cases than random picking?
8. Which test catches `quantity <= 0` mutated to `quantity < 0`?
9. Why do `Math.addExact` and `+` have different contracts?
10. What should an empty order return in the quoting example?
11. How do you test that an input `List` stayed unmutated?
12. Why is `assertEquals` usually better than `assertSame` for records?
13. Does `List.copyOf` provide deep immutability?
14. Does `subtotal>=0` suffice to verify correctness?
15. Why can summing per-line discounts differ from discounting the subtotal?
16. What preconditions does a metamorphic relation need?
17. Should `map(identity)` be tested on `Some`, `None`, or both?
18. Why do null-returning callbacks complicate `Optional` laws?
19. Why skip testing invocation counts of a pure mapper?
20. When is "not calling fallback" an important behavioral requirement?
21. How do `orElse` and `orElseGet` differ in argument evaluation?
22. Why should `findAny` tests never assert one fixed element?
23. What does `findFirst` guarantee on an ordered `List`?
24. Does `groupingBy` guarantee insertion order in the returned `Map`?
25. Does `Optional.empty()` mean a DB error?
26. What information should `Result.Err` preserve?
27. How do state-based and interaction-based tests differ?
28. Why does a fake trace not prove a DB transaction committed?
29. When should save/publish ordering be tested?
30. Why does `Thread.sleep` make async tests flaky?
31. How can you test deadlines without calling real `Instant.now()`?
32. When does thread naming genuinely belong to a contract?
33. Why does 100% line coverage not prove a strong test suite?
34. What gaps does mutation testing expose?
35. Can golden master tests freeze legacy bugs?
36. Which snapshot fields should be normalized, and which must never be dropped?
37. How does an architecture test differ from a behavior test?
38. When is `List` mutability an API contract to preserve?
39. Why avoid asserting `ArrayList.class` if callers only need `add`?
40. What gives a test lasting value in integrated OOP/FP systems?

## 42. Comparison Table: Implementation-Coupled vs. Behavior-Focused Tests

| Goal | Brittle Assertion | Contract-Based Assertion |
| --- | --- | --- |
| Compute revenue | Helper called 3 times | Exact `Quote` 212/21/191 |
| Find element | `findAny` returns element 1 | Value in source matching predicate |
| Collect results | Result is `ArrayList` | Content and mutability per API |
| Stream short-circuit | Predicate ran N times | Right boolean/`Optional`, no out-of-contract effects |
| Lookup | Repository called one specific helper | Right found / missing / error state |
| Emit event | Mapper called before publisher | Persisted successfully before publishing |
| Time | Sleep 50ms then check | Fixed clock or await completion |
| Composition | Exactly 2 `flatMap` calls | `Some`/`None`/`Err` and composition laws hold |
| Refactor | Check private method names | Check outputs, errors, state, effects |
| Performance | Assert nanoseconds in unit tests | Dedicated benchmark/SLO environment |

This table does not ban every internal check. It encourages **choosing assertions matching what callers and users are entitled to expect**.

## 43. Conclusion: Good Tests Liberate Design Without Loosening Contracts

Functional programming's strength lies in reasoning from input-to-output transformations, immutable data, function composition, and explicit-domain laws. Sustainable test suites leverage that strength: **pick meaningful inputs, establish independent oracles, and assert observable outcomes**.

When integrated into object-oriented applications, contracts also encompass errors, mutability, ordering, transactions, and side effects. Focusing on behavior therefore **does not mean keeping only return-value assertions**; it means explicitly identifying everything that must hold true when internal structure changes.

A feedback loop worth keeping in mind:

```text
Requirement / Contract
          │
          ▼
Observable behavior
          │
          ▼
Representative + boundary inputs
          │
          ▼
Independent oracle
          │
          ▼
Tests against public boundaries
          │
          ▼
Refactor freely inside boundary
          │
          ▼
Tests fail only for meaningful change
```

When renaming a private helper, swapping loops for Streams, or extracting a pure function preserves every requirement, tests **should stay green**. When changing a rounding rule, dropping an error, publishing events out of order, or accidentally mutating input, tests **must catch it**.

**Final principle:** A trustworthy test does not narrate *how the code runs*; it proves *what the code must deliver to its users*—across normal, boundary, empty, error, and effectful scenarios.
