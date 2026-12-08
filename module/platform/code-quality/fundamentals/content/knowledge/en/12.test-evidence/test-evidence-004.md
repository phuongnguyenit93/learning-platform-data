# Checking Invariants and Properties Instead of Only Fixed Examples

A function can pass every familiar test case and still fail on boundary data, rare combinations, or long operation sequences. For example, an inventory reservation feature passes “stock 10, reserve 2” and “stock 10, reserve 5”, yet rejects reserving all 10 items because it uses `>=` instead of `>`. Example-based tests proved a few specific cases work; they have not yet shown whether the **general rules the feature must obey** hold for other cases.

In the **Test Evidence** chapter of **CODE_QUALITY_FUNDAMENTALS**, this lesson presents how checking **invariants** and **properties** complements fixed-example testing. This approach serves the module's goal: understanding the properties that make source code **reliable, understandable, and easy to change**. A requirement expressed as testable rules helps catch bugs outside inputs a developer anticipated and keeps business semantics stable when implementations change.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **example-based testing** from **property-based testing**.
2. Turn business contracts into invariants, postconditions, and relationships between operations.
3. Choose generated data domains, boundary cases, and input assumptions so tests do not accidentally check out-of-contract scenarios.
4. Write Java/JUnit 5 examples and illustrate using the jqwik library to test across many generated datasets.
5. Understand the role of seeds, failure **reproducibility**, and **shrinking**.
6. Recognize test limits: random sampling is not formal proof, and object unit tests do not replace concurrency or integration testing.

## 1. Which question does example-based testing answer?

**Example-based testing** chooses a specific set of inputs and expects a specific outcome:

```text
Given total inventory of 10 items, 3 reserved
When  reserving 2 more items
Then  5 reserved, 5 available
```

This is a useful test case: readable, tied to a concrete requirement, and clearly shows the wrong result if broken. In Java, the test can be written:

```java
@Test
void reservesTwoItems() {
    InventoryState before = new InventoryState(10, 3);

    InventoryState after = before.reserve(2);

    assertEquals(5, after.reserved());
    assertEquals(5, after.available());
}
```

However, this test alone does not check scenarios such as:

- Inventory has no available items left.
- Reserving the exact remaining available quantity.
- Reserving a non-positive quantity.
- Reserving and then releasing the exact same quantity.
- Calling multiple consecutive operations and keeping invariants after each step.
- Combinations of values near data-type bounds.

Adding more examples is necessary, yet enumerating every possible combination is impossible. **Property-based testing** adds another question: *Is there something that must always hold for every valid input in the domain and every operation outcome?*

### Two complementary testing approaches

| Criterion | Fixed examples | Property-based testing |
| --- | --- | --- |
| Inputs | A few selected datasets. | Many datasets generated within specified domains. |
| Expectations | One exact result per example. | A general rule that must hold for each generated case. |
| Strengths | Expresses concrete requirements, regressions, and past defect cases. | Finds unusual cases, rare combinations, and violated general relationships. |
| Weaknesses | Easy to miss unforeseen cases. | Depends on property and generator quality; tests run a finite number of times. |
| On failure | Input example is immediately known. | Needs seed and input recorded; tools can shrink failing cases. |

There is no requirement to pick **only one**. A strong test suite keeps business-meaningful examples, adds deliberate boundary tests, and uses properties to explore many additional cases.

## 2. How do invariants, postconditions, and properties differ?

An **invariant** is a condition that must hold across all states considered valid. A **postcondition** is what must hold after a successful operation, provided its preconditions were met. A **test property** is a general statement verifiable across generated inputs or operation sequences.

Suppose a system tracks only total stock on hand and stock already reserved:

```text
onHand    = total items managed by the warehouse
reserved  = items reserved for requests
available = onHand - reserved
```

Under this lesson's **illustrative contract**, a reservation request must be positive and not exceed available quantity. Releasing reserved stock must also be positive and not exceed currently reserved quantity. This example does not yet model restocking, shipping out, damaged goods, reservation TTL, or multiple warehouses.

Key statements can be written as:

| ID | Statement | Category |
| --- | --- | --- |
| I1 | `onHand >= 0`. | State invariant. |
| I2 | `0 <= reserved <= onHand`. | Cross-field invariant. |
| I3 | `available + reserved = onHand`. | Conservation relation in the model. |
| P1 | If `0 < q <= available`, `reserve(q)` succeeds and the new state satisfies I1–I3. | Pre/postcondition. |
| P2 | Reserving `q` then releasing `q` restores the initial state. | Operation relationship property. |
| P3 | If two reservations `a`, `b` are valid and `a+b <= available`, the order of the two reservations does not change the final state. | Commutativity property in this model. |
| P4 | If `q <= 0` or `q > available`, the reservation is rejected. | Invalid input property. |

I1–I3 are **state rules**. P1–P4 turn those rules and operation behaviors into **claims testable across many values**.

> These properties hold only within the stated model scope. In a real system, reserving stock might generate reservation IDs, timestamps, events, or priority ordering. In that case, you cannot assume two reordered reservations produce identical objects in every aspect. State precisely **what the contract requires to be equivalent**.

## 3. A Java model as the target under test

We choose an immutable value type in Java 17. The constructor enforces I1–I2; `available()` is derived from the core fields to avoid storing two fields that could diverge; each operation returns a new state.

**`InventoryState.java`:**

```java
public record InventoryState(int onHand, int reserved) {

    public InventoryState {
        if (onHand < 0 || reserved < 0 || reserved > onHand) {
            throw new IllegalArgumentException("Invalid inventory state");
        }
    }

    public int available() {
        return onHand - reserved;
    }

    public InventoryState reserve(int quantity) {
        if (quantity <= 0 || quantity > available()) {
            throw new IllegalArgumentException("Invalid reserve quantity");
        }
        return new InventoryState(onHand, reserved + quantity);
    }

    public InventoryState release(int quantity) {
        if (quantity <= 0 || quantity > reserved) {
            throw new IllegalArgumentException("Invalid release quantity");
        }
        return new InventoryState(onHand, reserved - quantity);
    }
}
```

Given the preconditions above, `reserved + quantity <= onHand <= Integer.MAX_VALUE`, so addition will not overflow `int`; subtraction in `available()` and `release()` will not overflow either. If restocking/shipping or different types are added later, bounds and arithmetic operations must be re-evaluated.

Usage example:

```java
InventoryState initial = new InventoryState(10, 3);
InventoryState afterReserve = initial.reserve(2);
InventoryState restored = afterReserve.release(2);

System.out.println(afterReserve.available()); // 5
System.out.println(initial.equals(restored));  // true
```

The `initial` object is unchanged after calling `reserve`. This is a valuable property of immutable design: when a call throws an exception, the initial state is not left half-modified either.

### Typical bug missed by fixed examples

A buggy version might contain:

```java
if (quantity <= 0 || quantity >= available()) {
    throw new IllegalArgumentException("Invalid reserve quantity");
}
```

This statement rejects `quantity == available()`, whereas the contract allows reserving the entire remaining amount. A test that only tries reserving `2` when `7` are available will miss the bug. The boundary test “reserve exact available amount” must be a mandatory example, and property generators should **deliberately** produce values at that boundary.

## 4. From requirements to testable properties

To write good properties, first separate **assumptions about pre-operation data** from **what must hold after the operation**.

For example, the statement:

```text
For every valid state S and every q satisfying 1 <= q <= S.available:
    T = S.reserve(q)
    T.onHand == S.onHand
    T.reserved >= 0
    T.available >= 0
    T.reserved + T.available == T.onHand
    T.release(q) == S
```

The statement defines its scope clearly; if a generator feeds `q = 0` and the test demands `reserve(q)` succeed, **the test violates the contract**, not the implementation. Likewise, the property “reserving decreases available” requires `q > 0`; otherwise it contradicts the input rule itself.

### What should be checked?

Different property types complement one another:

| Property type | Question | Illustration |
| --- | --- | --- |
| **Invariant** | Does a valid state remain valid after an operation? | `0 <= reserved <= onHand`. |
| **Conservation** | Which quantity must be preserved? | `reserved + available == onHand`. |
| **Inverse relationship** | Does an operation restore the prior state? | `reserve(q)` then `release(q)` returns the initial state. |
| **Monotonicity** | Which value can only increase or decrease? | `reserve(q)` cannot increase `available`. |
| **Commutativity** | Does operation order change the outcome? | Two valid `reserve` calls, considering only aggregate state, give the same final state. |
| **Invalid input** | Does the system reject and preserve state? | `reserve(0)`, `reserve(-1)`, `reserve(available+1)`. |
| **Determinism** | Do identical inputs yield identical outputs? | For a pure value type, two calls from the same state produce equal values. |

Do not use the implementation itself as the test “oracle”. For example, checking `after.reserved() == before.reserved() + q` is a helpful postcondition, but merely copying the expression from the method under test lets a shared specification mistake pass both code and test. Combining independent properties like **invariants, inverse relations, boundary cases, and confirmed business rules** yields stronger evidence.

### Plausible-sounding properties that are wrong

You cannot enforce idempotency on `reserve(q)`:

```text
S.reserve(q).reserve(q) == S.reserve(q)  // False in general.
```

Reserving is cumulative: calling it twice from a state with enough stock increases the reserved amount twice. If a business API supports an *idempotency key* so a **reservation intent** is not applied twice on retry, that property belongs to the **request-identified service/API contract**, not to `InventoryState.reserve(q)` itself. Confusing property scopes produces wrong tests or flawed designs.

## 5. Property testing with JUnit 5 and seeded generation

A specialized property-based testing library is not required to get started. A loop using `java.util.Random` with a **fixed seed** can check many states:

**`InventoryStateTest.java` (JUnit 5):**

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.Random;
import org.junit.jupiter.api.Test;

class InventoryStateTest {
    private static final long SEED = 20261116L;

    @Test
    void reservePreservesInvariantsAndReleaseRestoresState() {
        Random random = new Random(SEED);

        for (int iteration = 0; iteration < 10_000; iteration++) {
            int onHand = random.nextInt(10_001);
            int reserved = random.nextInt(onHand + 1);
            InventoryState before = new InventoryState(onHand, reserved);

            assertEquals(onHand,
                    before.reserved() + before.available());

            if (before.available() == 0) {
                continue;
            }

            int quantity = 1 + random.nextInt(before.available());
            InventoryState after = before.reserve(quantity);

            assertEquals(before.onHand(), after.onHand());
            assertTrue(after.reserved() >= 0);
            assertTrue(after.reserved() <= after.onHand());
            assertTrue(after.available() >= 0);
            assertEquals(after.onHand(),
                    after.reserved() + after.available());
            assertTrue(after.available() < before.available());
            assertEquals(before, after.release(quantity));
        }
    }

    @Test
    void coversExactBoundaryAndInvalidQuantities() {
        InventoryState before = new InventoryState(10, 3);

        InventoryState fullyReserved = before.reserve(7);
        assertEquals(0, fullyReserved.available());
        assertEquals(before, fullyReserved.release(7));

        assertThrows(IllegalArgumentException.class,
                () -> before.reserve(0));
        assertThrows(IllegalArgumentException.class,
                () -> before.reserve(-1));
        assertThrows(IllegalArgumentException.class,
                () -> before.reserve(8));
        assertEquals(new InventoryState(10, 3), before);
    }

    @Test
    void invalidStateCannotBeCreated() {
        assertThrows(IllegalArgumentException.class,
                () -> new InventoryState(-1, 0));
        assertThrows(IllegalArgumentException.class,
                () -> new InventoryState(10, -1));
        assertThrows(IllegalArgumentException.class,
                () -> new InventoryState(10, 11));
    }
}
```

The first test picks many valid `(onHand, reserved)` pairs, chooses `quantity` within the allowed domain, and checks a series of properties. The second test **pins mandatory boundaries**, which pure random generation could miss.

### How seeds help

- With the same `SEED` and generator algorithm, the loop reproduces the same sequence of data, aiding bug reproduction.
- When using a varying random seed across runs, **log the failing seed** and minimal dataset in the report for investigation.
- If the generator algorithm or library version changes, the same seed does not necessarily yield the same sequence; **actual failing inputs** should still be saved as regression cases.

The JUnit test above lacks **automatic shrinking**. If a large case fails, the author must manually simplify it or log values to extract the minimal case. Dedicated frameworks handle this better.

## 6. Using jqwik to generate and shrink test cases

**jqwik** is a JVM property-based testing library usable within the JUnit Platform ecosystem. `@Property`, `@ForAll`, and `@Provide` define inputs via `Arbitrary` generators. Projects wishing to run this example must declare jqwik as a test dependency; JUnit Jupiter alone is not enough.

The following example uses the **same `InventoryState` class** while generating both valid states and reservation quantities in range:

```java
import static org.junit.jupiter.api.Assertions.*;

import net.jqwik.api.Arbitraries;
import net.jqwik.api.Arbitrary;
import net.jqwik.api.ForAll;
import net.jqwik.api.Property;
import net.jqwik.api.Provide;

class InventoryProperties {
    record ReservationCase(InventoryState before, int quantity) {}

    @Provide
    Arbitrary<ReservationCase> reservationCases() {
        return Arbitraries.integers().between(1, 1000)
                .flatMap(onHand ->
                    Arbitraries.integers().between(0, onHand - 1)
                        .flatMap(reserved ->
                            Arbitraries.integers()
                                .between(1, onHand - reserved)
                                .map(quantity -> new ReservationCase(
                                    new InventoryState(onHand, reserved),
                                    quantity))));
    }

    @Property(tries = 500)
    void reservationMaintainsInvariants(
            @ForAll("reservationCases") ReservationCase sample) {

        InventoryState before = sample.before();
        int quantity = sample.quantity();
        InventoryState after = before.reserve(quantity);

        assertEquals(before.onHand(), after.onHand());
        assertTrue(after.reserved() >= 0);
        assertTrue(after.reserved() <= after.onHand());
        assertEquals(after.onHand(),
                after.reserved() + after.available());
        assertEquals(before, after.release(quantity));
    }
}
```

This generator guarantees `onHand >= 1`, `0 <= reserved < onHand`, and `1 <= quantity <= available`. It does not need to “filter out” thousands of invalid tuples; every generated case satisfies `reserve`'s preconditions. Conversely, states with `available == 0` or invalid quantities require separate properties or example tests.

### What is shrinking?

When a property fails on a large state, the tool can try to **shrink** values to find a more readable counterexample. For instance:

```text
Initial failing case: onHand=987, reserved=24, quantity=963
Can shrink to:        onHand=1, reserved=0, quantity=1
```

If the implementation fails when reserving the exact remaining stock, the tiny case `(1, 0, 1)` immediately reveals the erroneous `>=` condition. This illustrates the **desired kind of counterexample**, not a guarantee that jqwik always shrinks to that exact tuple. Shrinking effectiveness depends on how generators are built; cross-constrained `flatMap` chains can shrink less cleanly than purpose-built structured generators.

Inspect the minimized input reported by the tool and save it as a **regression test with a descriptive name**. The property remains valuable for exploring other cases, while the regression case helps future maintainers quickly grasp the past defect.

## 7. Choosing domains and generators to catch real bugs

A property run 100,000 times on numbers in `1..10` is not necessarily better than one run 500 times that targets risky data regions. Test quality depends on **domain selection, distribution, and boundaries**.

| Domain to check | Values/groups to generate deliberately | Bugs likely detected |
| --- | --- | --- |
| Integers | 0, 1, -1, type limits, values right at thresholds. | Wrong comparison operators, overflow. |
| Pairs of numbers | Equal, differing by 1, reversed order. | Missed boundary conditions, cross-field invariants. |
| Collections | Empty, single item, many items, duplicates, varying order. | Wrong assumptions about size, uniqueness, or ordering. |
| Strings | Empty, whitespace, Unicode, special chars, long strings. | Bad normalization, length limits, encoding bugs. |
| Time | Equal timestamps, before/after, month/year rollovers, differing offsets. | Wrong comparisons and time zones. |
| Money | 0, fractional values, large amounts, multiple currencies if supported. | Unit confusion, rounding, overflow. |
| Business states | Every valid state and invalid state transitions. | Shortcuts bypassing lifecycle rules. |
| Distributed systems | Duplicate deliveries, reordered messages, post-commit timeouts, concurrency. | Duplicate side effects, lost updates, inconsistency. |

For `InventoryState`, **force generation** of special classes: `available = 0`, `quantity = available`, `quantity = 1`, `reserved = 0`, and `reserved = onHand`. Valid and invalid generators should stay clearly separated so expected outcomes are unambiguous.

### Do not abuse assumptions that discard data

An inefficient way to write a property:

```text
generate two arbitrary ints a, b
if a < 0 or b < 0 or b > a: discard
check property on the remainder
```

Most values across the `int` range will be discarded. The test looks like it ran many iterations while testing very few valid cases. Directly generate `onHand >= 0` and then `reserved` within `[0, onHand]`. If using filters/assumptions, monitor discard counts to verify the test actually exercises the domain of interest.

## 8. Transformation relations and metamorphic testing

Sometimes there is no easy way to compute the **exact expected answer** for every input. *Metamorphic testing* checks relationships across **multiple executions**, instead of needing a standalone expected output beforehand.

Example in the inventory model:

```text
reserve(q) then release(q)  →  restores initial state

reserve(a) then reserve(b)  →  same final state as
reserve(b) then reserve(a), if both sequences are valid
```

The first property is an **inverse**. The second is **operation commutativity** in a model that tracks only aggregate counts rather than reservation IDs and execution order.

JUnit 5 example testing commutativity on a concrete case:

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class InventoryOrderTest {
    @Test
    void reservingTwoQuantitiesIsOrderIndependentInThisModel() {
        InventoryState initial = new InventoryState(10, 2);

        InventoryState left = initial.reserve(3).reserve(4);
        InventoryState right = initial.reserve(4).reserve(3);

        assertEquals(left, right);
        assertEquals(1, left.available());
    }
}
```

When randomly generating `a` and `b`, ensure `a+b <= available` **without overflowing**, such as by keeping domains small or summing with `long`. If extending to reservation objects with IDs, business ordering, and creation timestamps, adjust the property to “same final aggregate quantity” rather than “entire objects equal”.

Commonly useful metamorphic relations:

- **Formatting and parsing:** for supported values, `parse(format(x))` restores a value equivalent to `x`.
- **Sorting:** sorting an already sorted list does not change the result; the output is sorted and preserves element multiplicities.
- **Encoding and decoding:** for data within the supported domain, `decode(encode(x))` returns the original data.
- **Splitting and merging:** an associative computation can produce equivalent results when grouped differently; examine rounding and overflow carefully.

These relations **do not hold for every function**. For example, floating-point addition is not strictly bitwise associative; rounding order can alter the result. Before using a relation as an oracle, verify the contract truly allows it.

## 9. Testing operation sequences and state models

An invariant might hold after **one** operation yet break after a **long sequence**: reserve, partial release, reserve again, release all, attempt over-reservation. In such cases, use *stateful property testing* or *model-based testing*.

General workflow:

1. Define a valid initial state.
2. Define which commands are permitted in the current state.
3. Generate a command sequence with valid or intentionally invalid amounts.
4. Execute each command and assert invariants after **every step**.
5. On failure, minimize the sequence to the shortest one reproducing the bug.

Java/JUnit 5 example running multiple reserve/release sequences:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.Random;
import org.junit.jupiter.api.Test;

class InventorySequenceTest {
    @Test
    void invariantHoldsAfterEveryStep() {
        Random random = new Random(43102L);

        for (int scenario = 0; scenario < 200; scenario++) {
            int total = random.nextInt(101);
            InventoryState state = new InventoryState(total, 0);

            for (int step = 0; step < 200; step++) {
                boolean chooseReserve = random.nextBoolean();

                if (chooseReserve && state.available() > 0) {
                    int q = 1 + random.nextInt(state.available());
                    state = state.reserve(q);
                } else if (state.reserved() > 0) {
                    int q = 1 + random.nextInt(state.reserved());
                    state = state.release(q);
                }

                assertEquals(total, state.onHand());
                assertTrue(state.reserved() >= 0);
                assertTrue(state.available() >= 0);
                assertEquals(total,
                        state.reserved() + state.available());
            }
        }
    }
}
```

This test checks **40,000 state transitions** across sequences generated from a fixed seed. A high step count does not guarantee every state was reached; generators can be biased toward certain sequence shapes. You can add invalid commands, total-stock adjustments per contract, and deliberate boundary sequences. When a property fails, recording seed, scenario, step, and command sequence speeds up reproduction.

### Comparing against a reference model

For complex operations, you can build **a simple reference model** and compare the real system's state against it after each command. For example, the model uses a `Set<String>` holding active reservation IDs, while the real system persists in a DB. Given the same command sequence, both must report the same reserved count and accept/reject the same requests.

The reference model must be **sufficiently independent** of the implementation under test. Copying the same algorithm or same defect into the model prevents the comparison from catching bugs.

## 10. Expanding scope when concurrency and side effects exist

Unit tests on `InventoryState` verify pure values in memory. They do not prove that **a real inventory service** avoids over-reserving when two requests arrive concurrently. Two requests could both read 5 remaining, each reserve 4, and both succeed if the storage layer lacks atomic updates.

To verify invariants at the system level, identify:

| Verification level | Example property | Mechanism to test |
| --- | --- | --- |
| Value object | `0 <= reserved <= onHand` after each operation. | Unit/property tests of the Java object. |
| Repository/DB | Total reserved never exceeds stock across transactions. | Integration tests with DB and conditional updates/proper locking. |
| API with retry | A reservation intent with the same idempotency key is not applied twice. | Duplicate request tests and post-commit timeout tests. |
| Event consumer | Replaying the same event creates no extra business side effects. | Duplicate event delivery tests and processed-marker transactions. |
| Business workflow | After cancelling a reservation, stock becomes available again per contract. | Integration/E2E and compensation/mid-step failure tests. |

For concurrent correctness, properties can be:

```text
After all operations complete:
    total successfully reserved <= usable inventory
    every accepted request has a corresponding receipt
    rejected requests do not reduce inventory
```

Trying a couple of parallel requests is not exhaustive proof over all execution *interleavings*. Use stress tests, fault injection, suitable concurrency verification tools, and DB constraints to build confidence. **A meaningful property must be measured at the exact state scope it describes.**

## 11. Evaluating the strength of test evidence

Do not interpret “10,000 random cases passed” as “proven bug-free”. Tests only check the cases generated in a specific environment and execution window. Evidence is stronger when combining multiple facets:

| Evidence | What does it show? | Limits |
| --- | --- | --- |
| Concrete business examples | Expected outcomes are readable and traceable to requirements. | Easy to miss unchosen inputs. |
| Deliberate boundary values | Mix-ups of `<` / `<=`, empty states, and thresholds. | Does not cover all combinations. |
| Property-based testing | Do rules hold across many generated datasets? | Depends on generator quality and property accuracy. |
| Stateful/model-based testing | Do invariants hold across state transition sequences? | Reference model or command generator may miss scenarios. |
| Mutation testing | Do tests catch intentional faulty code changes? | Surviving mutants do not automatically prove bad tests; analyze equivalence. |
| Integration/concurrency testing | Are constraints upheld across DB, network, and multiple threads? | Bounded by environment, interleavings, and load. |
| Static analysis/formal proof | Certain violation classes are proven absent or ruled out under a model. | Requires accurate assumptions and models; carries setup cost. |

For example, mutation testing changes `quantity > available()` to `quantity >= available()`. If no test fails, the test suite lacks boundary coverage or has a weak oracle. Adding a `reserve(available())` test is a direct improvement—no need to raise random iterations endlessly.

**High code coverage only tells which lines/branches ran**, not whether assertions reflect business rules accurately. A wrong property can run millions of times while giving a false sense of security.

## 12. Common mistakes

**“Writing many tests with the same formula as the implementation is enough.”** If code and tests share the same misunderstanding of the requirement, both can be wrong together. Derive properties from contracts, business examples, and independent relations.

**“Running many random cases automatically finds boundary cases.”** A uniform generator over a wide range may rarely hit exact thresholds. Explicitly specify boundaries and critical data groups.

**“All arbitrary inputs must be accepted.”** Many methods have preconditions. Happy-path properties must generate valid inputs; invalid-input properties must check rejection rules separately.

**“A failing random test that can re-run is enough.”** Counterexamples need seeds and concrete inputs so others can reproduce them. After fixing, keep a regression test for the discovered bug.

**“A more general property is always stronger.”** A property exceeding business scope, like forcing a reservation command to be idempotent, can be wrong and drive a flawed design.

**“If pure functions are right, the service is right.”** DB, retries, concurrency, and out-of-process side effects need tests and safeguards at their respective levels.

**“Shrinking always yields the smallest possible error.”** Tools try to shrink counterexamples via generator algorithms, without guaranteeing global optimality. Cross-constrained data may need better generators.

**“Property tests replace all example tests.”** Key business scenarios, past defects, and concrete API contracts should still be expressed as readable examples.

## 13. Practical workflow when testing a new feature

1. **Define scope and contract.** Which inputs are valid, which invariants must hold, and what state is observable?
2. **Write key acceptance examples.** Record normal cases, invalid inputs, and exact boundaries per requirements.
3. **Derive properties.** Conservation, monotonicity, inverses, equivalence, ordering, and outcomes on rejected operations.
4. **Validate each statement.** Try finding business counterexamples before putting a property into tests.
5. **Design generators deliberately.** Generate valid domains directly, add invalid domains, and bias distributions toward thresholds.
6. **Ensure reproducibility.** Save seeds, inputs, command sequences, and environment versions on failure.
7. **Shrink, fix, and save regression cases.** Turn a discovered bug into permanent protection.
8. **Test at the right layer of responsibility.** Object invariants in unit tests; cross-DB, API, and concurrency invariants via proper integration tests.
9. **Evaluate test strength by catchable bugs.** Combine property reviews, boundary tests, and mutation testing where helpful.
10. **Update tests when contracts change.** If the business begins allowing over-reservation up to a credit limit, do not treat the old property as an immutable “truth”.

## 14. Self-check questions

**Question 1.** A test confirms `reserve(2)` succeeds when 7 items remain. Will this test catch a bug that uses `quantity >= available` to reject?

*Hint:* No. You need `reserve(7)` when `available=7`, or a generator hitting the exact boundary. Properties must allow reserving the entire available amount.

**Question 2.** What assumptions does the property “`release(q)` is the inverse of `reserve(q)`” require?

*Hint:* `reserve(q)` must be valid, no other operation interferes with state in between, and `release(q)` can return the exact reserved amount. In systems with reservation IDs, fees, or events, specify which parts of state are expected to be restored.

**Question 3.** What problem occurs when generating `onHand` and `reserved` independently across the entire `int` range and filtering out invalid pairs?

*Hint:* Most inputs will be discarded; the test ends up checking very few valid states. Generate `reserved` based on `onHand` so inputs satisfy preconditions.

**Question 4.** A property runs 100,000 times and passes every time. Can we state the program is correct for all inputs?

*Hint:* No. The result is evidence only over the generated dataset in the run environment; uncovered domains may remain or the test statement might miss or misinterpret requirements.

**Question 5.** Why is a unit property test on `InventoryState` insufficient to conclude that two concurrent HTTP reservation requests cannot exceed stock?

*Hint:* Pure value objects do not model transactions, shared data, or concurrent execution schedules. Atomic updates and tests at the repository/service level are required.

**Question 6.** After jqwik finds a failing input and shrinks it, what should you do after fixing the implementation?

*Hint:* Save the minimized case as a clearly named regression test, keep the property test for ongoing exploration, and document the root cause and any contract updates.

## Key takeaways

- **Fixed examples** show specific expected scenarios; **properties** describe rules that must hold across the entire specified domain.
- Invariants, postconditions, conservation laws, inverses, and metamorphic relations are valuable sources for building oracles.
- **Generator quality matters more than iteration count alone**: deliberately include boundaries, empty cases, large values, and suspicious business sequences.
- Seeds, shrinking, and regression tests turn random failures into reproducible cases and lasting protection.
- Test evidence always has **scope and limits**. Combine property tests with business examples, integration tests, concurrency checks, and contract reviews as needed.

**Practice prompt:** “Beyond the few inputs already written in tests, what about the result or state **must always hold** for every valid input?” That answer is where designing valuable test properties begins.
