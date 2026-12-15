# Testing Behavior Through Functional Interface Contracts

## Objectives

When a Java API accepts a **functional interface**, callers commonly pass a lambda or method reference to supply behavior. The compiler guarantees that the lambda matches the **single abstract method (SAM) signature**, yet it does not automatically guarantee that the behavior is **business-correct**. Therefore, testing must be grounded in the **published behavioral contract**: valid inputs, expected results, invariants, boundary cases, exceptions, side effects, and commitments that multiple implementations must satisfy together.

After this lesson, you will be able to:

- Distinguish a **type contract** (SAM) from a **behavioral contract** (business rules).
- Design "black-box" test cases for a functional interface independent of lambda, anonymous class, or method reference syntax.
- Write a **shared contract test suite** across multiple implementations, catching a broken implementation even when the code compiles cleanly.
- Verify exact results, invariants, exceptions, boundary cases, and side effects permitted or forbidden by the contract.
- Use Java 17+ to run a standalone test program, and know how to transfer the same principles to JUnit in real projects.

## 1. Why do functional interfaces need contract testing?

A functional interface describes a **role with one functional abstract method**. Example:

~~~java
@FunctionalInterface
interface DiscountPolicy {
    long discountCents(long subtotalCents);
}
~~~

At the type level, the following lambda can perfectly well be assigned to `DiscountPolicy`:

~~~java
DiscountPolicy broken = amount -> -100L;
~~~

The compiler reports no error because the lambda takes a `long` and returns a `long`, matching the SAM. Yet if the application specifies that **discounts cannot be negative and cannot exceed the subtotal**, this behavior is completely wrong.

Two contract layers must be separated clearly:

| Contract layer | What is guaranteed? | Verification mechanism |
| --- | --- | --- |
| **SAM type / structure** | Parameter count and types, return type, checked exception constraints, valid functional interface | Compiler, type checking, `@FunctionalInterface` |
| **Behavior / semantics** | Supported inputs, right outputs, required exceptions, stability, ordering, side effects | Testing, business specification, code review, and runtime observation |

**`@FunctionalInterface` is not a business-testing tool.** It lets the compiler verify that the interface remains a functional interface; it cannot know on its own that "discount must lie between zero and the subtotal."

In current Java, the principle remains identical to Java 8: a lambda is one way to provide a SAM implementation. You should test **the behavior observable through the interface's method**, not inspect the lambda's source code string.

## 2. Write a clear contract before writing tests

A signature like `long discountCents(long subtotalCents)` specifies only **types**. Without documentation, you cannot assume by default:

- Are negative values accepted?
- Is the result the discount amount, a percentage, or the final amount due?
- Is rounding applied, and by what rule?
- Can it return a value greater than the subtotal?
- Must identical inputs produce identical outputs?
- Is it allowed to log, make network calls, or mutate external state?

To test effectively, first define a concrete example contract:

> `DiscountPolicy.discountCents(subtotalCents)` accepts a **non-negative** subtotal in cents. For negative inputs, it must throw `IllegalArgumentException`. For valid inputs, the result must satisfy `0 <= discount <= subtotalCents`, identical inputs must produce identical outputs, and there must be no observable side effects. Individual policies may publish additional specific discount rules.

This is an **application-chosen contract**, not default Java behavior for every functional interface. If one of your APIs specifies something else, tests must follow that exact API.

You can document the contract right in Javadoc:

~~~java
@FunctionalInterface
interface DiscountPolicy {
    /**
     * Computes the discount, in cents, for a non-negative subtotal.
     *
     * @param subtotalCents non-negative subtotal in cents
     * @return a value between zero and subtotalCents, inclusive
     * @throws IllegalArgumentException if subtotalCents is negative
     */
    long discountCents(long subtotalCents);
}
~~~

Beyond Javadoc, domain documentation should clarify whether guarantees such as **no side effects** or **deterministic results** are required. Once those commitments are defined, the test suite has a sound basis for assertions.

## 3. What does contract testing mean?

Here, **contract testing** means testing every implementation of the same abstraction against a **shared set of rules**. It does not necessarily refer to microservice communication or consumer-driven contract tools.

Diagram:

~~~text
                    DiscountPolicy
                      |  contract
             -------------------------
             |           |           |
          lambda      lambda      method reference
         10% off      cap 30       no discount
             |           |           |
             +-----------+-----------+
                         |
                runCommonContract(...)
                         |
          valid, negative, boundary, invariants
                         |
                   PASS or FAIL
~~~

Instead of duplicating the same assertions for each lambda, you write one function that checks **any instance of the interface** and run it against every implementation.

This testing style is especially well suited to **Strategy**, **Policy**, **Predicate**, **Mapper**, **Validator**, **Comparator**, and callbacks when they share behavioral constraints. Not every interface shares the same invariants: derive test cases from the **actual contract**, rather than imposing undocumented rules.

## 4. Complete Java 17+ example: multiple implementations, one shared test suite

Save the entire program below as **`DiscountContractDemo.java`**. It uses only Java SE, with no external testing library required.

~~~java
public class DiscountContractDemo {

    @FunctionalInterface
    interface DiscountPolicy {
        /**
         * @param subtotalCents non-negative subtotal in cents
         * @return discount in [0, subtotalCents]
         * @throws IllegalArgumentException for a negative subtotal
         */
        long discountCents(long subtotalCents);
    }

    static void requireNonNegative(long value) {
        if (value < 0) {
            throw new IllegalArgumentException("subtotal must be >= 0");
        }
    }

    // Method reference matching the SAM signature.
    static long noDiscount(long subtotalCents) {
        requireNonNegative(subtotalCents);
        return 0;
    }

    // Checks conditions for every implementation.
    static void checkContract(String name, DiscountPolicy policy) {
        long[] inputs = {
            0L, 1L, 9L, 10L, 99L, 100L, Long.MAX_VALUE
        };

        for (long subtotal : inputs) {
            long first = policy.discountCents(subtotal);
            long second = policy.discountCents(subtotal);

            check(first >= 0 && first <= subtotal,
                  name + " violates result range for " + subtotal);
            check(first == second,
                  name + " is not deterministic for " + subtotal);
        }

        boolean rejected = false;
        try {
            policy.discountCents(-1L);
        } catch (IllegalArgumentException expected) {
            rejected = true;
        }
        check(rejected, name + " must reject negative input");

        System.out.println(name + ": contract PASS");
    }

    static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args) {
        DiscountPolicy none = DiscountContractDemo::noDiscount;

        DiscountPolicy tenPercent = subtotal -> {
            requireNonNegative(subtotal);
            return subtotal / 10L; // Rounds down to whole cents.
        };

        DiscountPolicy fixed30 = subtotal -> {
            requireNonNegative(subtotal);
            return Math.min(30L, subtotal);
        };

        checkContract("none", none);
        checkContract("ten-percent", tenPercent);
        checkContract("fixed-30", fixed30);

        // Policy-specific business oracles.
        check(none.discountCents(100L) == 0L,
              "no-discount calculation is wrong");
        check(tenPercent.discountCents(199L) == 19L,
              "ten-percent rounding is wrong");
        check(fixed30.discountCents(15L) == 15L,
              "fixed discount exceeds small subtotal");
        check(fixed30.discountCents(100L) == 30L,
              "fixed discount cap is wrong");

        System.out.println("examples: PASS");
    }
}
~~~

Compile and run on JDK 17+:

~~~bash
javac --release 17 DiscountContractDemo.java
java DiscountContractDemo
~~~

**Exact expected stdout:**

~~~text
none: contract PASS
ten-percent: contract PASS
fixed-30: contract PASS
examples: PASS
~~~

### Example analysis

- `none` is a **method reference**, while `tenPercent` and `fixed30` are **lambdas**. All three are treated uniformly as `DiscountPolicy` instances. The test does not care how they were created.
- `checkContract` takes the **functional interface** directly. It uses `0`, `1`, values around policy boundaries, and `Long.MAX_VALUE` to catch arithmetic errors that are often missed.
- The assertion `first >= 0 && first <= subtotal` verifies the **shared invariant** for every policy.
- Calling twice with the same input is used to test **determinism only because the example contract requires it**. Do not blindly apply this check to arbitrary `Supplier`, `Consumer`, or policies permitted to mutate state.
- The `-1` case verifies the **specified exception**. There is no need to match the exception message verbatim since the contract only requires `IllegalArgumentException`.
- `Long.MAX_VALUE` shows why safe arithmetic matters: `subtotal / 10L` does not overflow the way `subtotal * 10 / 100` does on large values.
- `checkContract` checks only what **every implementation must satisfy**. The checks `199 -> 19`, `15 -> 15`, and `100 -> 30` verify **policy-specific rules**. Both test groups are necessary.

In real applications, monetary constraints can be more complex, involving taxes, rounding, multiple currencies, and decimals. Choose data types and arithmetic rules according to domain requirements; this example uses **integer cents in `long`** to keep arithmetic transparent and avoids `double` for money.

## 5. A broken implementation passes the compiler yet fails tests

The following snippet is an **illustrative snippet** placed in a scope where `DiscountPolicy` and `checkContract` from the program above are defined:

~~~java
DiscountPolicy broken = subtotal -> {
    requireNonNegative(subtotal);
    return subtotal + 1L;
};

// The call below throws AssertionError:
// checkContract("broken", broken);
~~~

For `subtotal = 0`, the result `1` violates `discount <= subtotal`. Thus the test fails even though the lambda is completely valid in signature.

Another bug:

~~~java
DiscountPolicy forgetsValidation = subtotal -> 0L;

// Compiles cleanly, yet checkContract catches that
// negative input is not rejected with IllegalArgumentException.
~~~

This is precisely the **protection that `@FunctionalInterface` does not provide**. The annotation protects **SAM structure**, while tests protect **promised semantics**.

Do not write tests merely confirming "the lambda returns a number" or "calling it throws no error" when the contract demands more. Deliberately feed a controlled broken implementation into your practice suite to prove the tests actually catch violations.

## 6. Choosing test cases by the nature of the contract

For a functional interface, ask questions across the following categories:

| Category | Question | Example for `DiscountPolicy` |
| --- | --- | --- |
| Typical data | Result on normal inputs? | `199` for the 10% policy must return `19` cents off |
| Boundaries | Minimum/maximum inputs? | `0` and `Long.MAX_VALUE` |
| Preconditions | Which inputs are forbidden? | `-1` must throw `IllegalArgumentException` |
| Postconditions | What bounds must the output satisfy? | `0 <= result <= subtotal` |
| Invariants | What must always hold? | Never discount more than the subtotal |
| Determinism | Must identical inputs yield identical outputs? | Yes, **because** this policy contract requires it |
| Side effects | Does it mutate external state? | Contract says no; verify via suitable observation |
| Composability | When used via higher-level APIs, does meaning hold? | Policy used in total calculation still respects discount bounds |

A test suite does not need to cover every `long` value to be useful. Start with **equivalence classes** and **boundary values**, then add tests for real bugs, key business scenarios, and overflow risks.

A property-based testing framework can generate many inputs and verify invariants at scale; however, data generation does not replace **domain oracles**. With randomized generators, record seeds for reproducibility and keep explicit examples for critical thresholds.

## 7. Separating the shared contract from each implementation's rules

Suppose there are three discount policies:

- `none`: always zero discount.
- `tenPercent`: 10% off, truncated to whole cents.
- `fixed30`: up to 30 cents off, never exceeding the subtotal.

All three must obey the **shared postconditions**. However, a test like "`discountCents(100) == 10`" **must not go in the shared contract suite**, because it holds only for `tenPercent`, not for `none` or `fixed30`.

Good structure:

1. **Contract suite** checks constraints every implementation must obey.
2. **Implementation-specific suite** checks each implementation's specific rule.
3. **Integration tests** check that when a policy is wired into real workflows, it is invoked at the right place, the right number of times, and its result affects the right target.

If the shared contract **does not** promise determinism, do not put determinism assertions into the shared suite just because the first implementation happens to be deterministic. If the contract **allows** `null` inputs, do not enforce that every lambda must throw `NullPointerException`. The API specification itself dictates the oracle.

## 8. Testing standard functional interfaces: `Function`, `Predicate`, `Consumer`, `Comparator`

Java's `java.util.function` provides functional interfaces used from Java 8 to today: `Function<T,R>`, `Predicate<T>`, `Consumer<T>`, `Supplier<T>`, `UnaryOperator<T>`, `BiFunction<T,U,R>`, and more.

**They specify signatures and certain composition rules**, without automatically making every lambda a pure function. Most business rules must be defined by the application.

### `Function`: verify input → output mapping

~~~java
java.util.function.Function<String, Integer> length =
        text -> text.length();

if (length.apply("Java") != 4) {
    throw new AssertionError("length must be four");
}
~~~

If the application contract **permits `null`**, write and test explicit `null` handling; the example above does not support it. Also test Unicode if "length" in your business domain means **reader-perceived characters**, since `String.length()` returns **UTF-16 code units**, which do not always equal Unicode code points or grapheme clusters.

### `Predicate`: test true/false at boundaries

~~~java
java.util.function.Predicate<String> hasText =
        value -> value != null && !value.isBlank();

if (hasText.test(null)) {
    throw new AssertionError("null must be rejected");
}
if (hasText.test("   ")) {
    throw new AssertionError("blank must be rejected");
}
if (!hasText.test("Java")) {
    throw new AssertionError("Java must be accepted");
}
~~~

`String.isBlank()` was added in **Java 11**; this example suits JDK 17+. This is **a contract defined by the predicate author**, not mandatory behavior for every `Predicate<String>`.

### `Consumer`: observe side effects instead of just calling the method

For `Consumer<T>`, the SAM `accept(T)` returns `void`. To test behavior, observe the **promised external effect** via a fake or in-memory collaborator:

~~~java
java.util.List<String> events = new java.util.ArrayList<>();
java.util.function.Consumer<String> sink = events::add;

sink.accept("created");

if (!events.equals(java.util.Collections.singletonList("created"))) {
    throw new AssertionError("one event must be recorded");
}
~~~

This is an **illustrative snippet** placed inside a method. The actual outcome to assert is the `events` list, not a return value from `accept`. In applications, a fake sender, in-memory repository, or test double can stand in for log/network targets; avoid tests depending on real external services unless the contract requires it.

### `Comparator`: test consistency rules, not just a single comparison

`Comparator<T>` has an ordering-relation contract. When writing a custom comparator, test:

- `compare(x, x) == 0`.
- The sign of `compare(x, y)` is the opposite of the sign of `compare(y, x)`.
- Transitivity across ordered triples.
- When `compare(x, y) == 0`, the comparison signs of `x` and `y` against any `z` are consistent per the `Comparator` contract.
- Whether `null` is handled and whether the comparator is consistent with `equals` must be documented when relevant.

A common bug is `(a, b) -> a - b` on `Integer`: subtraction can **overflow**, inverting ordering. Safer version:

~~~java
java.util.Comparator<Integer> ascending =
        (left, right) -> Integer.compare(left, right);
~~~

The `Comparator` laws are **standard contracts defined by Javadoc**, whereas a requirement like "null values must sort first" is an **application choice**. When `null` support is needed, see `Comparator.nullsFirst(...)` or `nullsLast(...)` as required.

## 9. Testing behavioral equivalence across lambdas, method references, and classes

A functional interface can be implemented with multiple syntactic forms:

~~~java
java.util.function.Function<String, String> lambda =
        s -> s.trim();

java.util.function.Function<String, String> methodReference =
        String::trim;

java.util.function.Function<String, String> anonymousClass =
        new java.util.function.Function<String, String>() {
            @Override
            public String apply(String s) {
                return s.trim();
            }
        };
~~~

If the contract specifies "trim whitespace from both ends using `String.trim()`," you can run the same test dataset across all three implementations. **Behavioral** tests will confirm equivalence for the tested cases.

**Do not** claim that every lambda, method reference, and anonymous class is identical in every detail: differences can appear in `this`, variable scoping, object identity, generated implementation class representation, and exception-catching contexts. Testing at the right level of abstraction means verifying **the public guarantees callers depend on**.

Here `trim()` still exists in modern Java, yet if your domain handles **Unicode whitespace**, state the requirement clearly and consider `strip()` (Java 11+) instead of sticking to `trim()` out of habit. Do not declare an older method "correct for all cases" simply because ASCII tests pass.

## 10. Using JUnit for contract suites in real projects

The standalone example in Section 4 uses `AssertionError` to run without dependencies. In real projects, tests are usually organized with **JUnit Jupiter**, letting the build tool manage the version appropriate for the project.

Example test skeleton for an existing `DiscountPolicy`; **this snippet depends on JUnit Jupiter on the classpath and a `DiscountPolicy` declaration, and is not a standalone Java file**:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class DiscountPolicyContractTest {
    // The factory under test must return a policy satisfying the contract.
    private final DiscountPolicy policy = subtotal -> {
        if (subtotal < 0) {
            throw new IllegalArgumentException();
        }
        return subtotal / 10;
    };

    @Test
    void discountStaysWithinSubtotal() {
        for (long subtotal : new long[]{0, 1, 99, 100}) {
            long discount = policy.discountCents(subtotal);
            assertTrue(discount >= 0 && discount <= subtotal);
        }
    }

    @Test
    void negativeSubtotalIsRejected() {
        assertThrows(IllegalArgumentException.class,
                () -> policy.discountCents(-1));
    }

    @Test
    void tenPercentRoundsDownToWholeCent() {
        assertEquals(19L, policy.discountCents(199L));
    }
}
~~~

Corresponding idea when you have multiple policies:

- Extract shared assertions into a contract helper/test accepting a `DiscountPolicy`.
- Each implementation provides a **factory** (instantiating a lambda, method reference, or class).
- Run the same boundary cases and invariants; add separate tests for each policy's calculation formula.
- With JUnit parameterized tests, you can pass cases and implementations via `@MethodSource` or an appropriate test factory structure. Only introduce abstractions when they genuinely reduce duplication and improve test readability.

Avoid tests that amount to **copying the implementation code** into the expected value. For instance, if the implementation computes `amount / 10`, a test calling the exact same formula on random inputs can repeat the same mistake. Keep **independently derived business examples** such as `199 cents → 19 cents`, alongside invariants valid across broad inputs.

## 11. Special scenarios to consider

### Exceptions and checked exceptions

A functional interface whose SAM declares no checked exceptions, such as `Function.apply`, does not permit a lambda to directly throw an unhandled checked exception. If business logic requires passing an I/O operation throwing `IOException`, design an interface with an appropriate `throws` or handle the exception explicitly. **Exception contracts** must be tested at the abstraction layer you actually provide; do not assume every callback is allowed to throw the same error kinds.

### Mutable state and determinism

Example:

~~~java
java.util.concurrent.atomic.AtomicInteger counter =
        new java.util.concurrent.atomic.AtomicInteger();

java.util.function.Supplier<Integer> next =
        counter::incrementAndGet;
~~~

`next.get()` changes on every call. That is **not wrong** for `Supplier<Integer>` in general. You can only assert "same input, same output" when the specific contract promises determinism; for `next`, a more accurate contract is monotonically increasing values per invocation within a controlled usage context.

### Time, randomness, and network

If a lambda uses `Instant.now()`, `Random`, or an external service, tests should control the time/randomness source via a **`Clock`**, seed, or dependency injection when repeatable results are needed. Do not assume all lambdas must be pure. For async callbacks, the contract must state when completion occurs, callback ordering, error reporting, and threading constraints; a simple synchronous test suite is insufficient to prove those properties.

### Nulls and generics

`Function<T,R>` or `Predicate<T>` does not itself decide whether a domain accepts `null`. The implementation or enclosing API defines preconditions and expected outcomes. With generics, test with published data types, necessary boundaries, and the distinction between `null`, empty strings, and empty lists where the domain requires it.

### Test independence

Good contract tests do not depend on test execution order, wall-clock time, networks, or unintended global state. For stateful policies that are allowed by contract, each test should get a fresh **fixture** or defined reset rule so results never bleed across tests.

## 12. Common pitfalls

1. **Checking only "the lambda compiles"** and treating it as business-correct. The compiler guarantees the SAM, not the output.
2. **Turning every quirk of the first implementation into the shared contract**, such as forcing every `Supplier` to be deterministic. Test only what is published for all implementations.
3. **Testing only the happy path** and omitting boundaries like `0`, large numbers, `null`, negative inputs, empty data, or overflow conditions.
4. **Writing expected results using the implementation's own formula**, causing the same bug to appear in both code and test; add independent oracles and invariants.
5. **Asserting non-public lambda details**, such as JVM-generated class names, internal variable ordering, or bytecode counts. Those rarely belong to the caller contract.
6. **Failing to separate shared contract tests from implementation-specific tests**, causing false failures when a valid policy uses a different algorithm.
7. **Assuming `@FunctionalInterface` replaces runtime tests.** The annotation checks structure at compile time.
8. **Matching exact exception messages when the contract only specifies the exception type**, making tests brittle under wording changes.
9. **Ignoring documented side effects**, such as a `Consumer` meant to record an event while the test calls `accept` without observing anything.
10. **Overlooking the Java baseline of example APIs**, such as `String.isBlank()` introduced in Java 11; when a project requires `--release 8`, pick compatible APIs and retest.

## 13. Practice exercises

**Exercise 1 — Identify the contract.** For `Predicate<Integer> positive = n -> n > 0;`, write exact expectations for inputs `-1`, `0`, and `1`. If the contract states `null` must return `false`, update the implementation and add the corresponding test.

**Exercise 2 — Catch a bug.** Pass `DiscountPolicy broken = subtotal -> subtotal + 1;` into `checkContract`. Predict the first test case that fails and explain why the compiler still accepts the lambda.

**Exercise 3 — Categorize tests.** Does the condition `0 <= discount <= subtotal` belong to the **shared contract tests** or **implementation-specific tests**? Which category does `discount(199) == 19` for the 10% policy belong to?

**Exercise 4 — Refactor syntax.** Replace `DiscountContractDemo::noDiscount` with a lambda calling the same method. Does the contract test suite need any assertion changes? Why?

**Exercise 5 — Statefulness.** Create a `Supplier<Integer>` returning increasing values from an `AtomicInteger`. If the contract test suite assumes "two calls must return equal values," is the bug in the implementation or in the **test contract**?

**Exercise 6 — Overflow.** For a 10% policy written as `subtotal * 10 / 100`, test it on `Long.MAX_VALUE`. Compare with `subtotal / 10` and design an invariant test that catches the bug.

**Exercise 7 — `Consumer`.** Design a `Consumer<String>` writing into an in-memory `List<String>`. Test that exactly one new element is added after a single call, and discuss what must change if the contract allows asynchronous writes.

## Key takeaways summary

- **A functional interface defines the input/output shape of a behavior**; `@FunctionalInterface` only verifies SAM structure at compile time.
- **Behavioral contracts must be written explicitly and verified through observable outcomes**. You cannot deduce all invariants from the SAM signature alone.
- **Shared contract suites** test multiple lambdas, method references, or class implementations against the same set of obligations.
- **Implementation-specific tests** verify calculations or special rules not prescribed by the shared contract.
- **Include typical inputs, boundary data, invalid cases, exceptions, and side effects** commensurate with the real risk of the API.
- **Do not test implementation details outside the contract**; when refactoring syntax or code organization, behavioral tests remain valid.
- **Always identify your Java baseline.** Lambdas and `java.util.function` exist since Java 8 and remain in use today; `String.isBlank()` is from Java 11, so examples using it require an appropriate JDK.

## Official documentation

- Java SE 17, `java.lang.FunctionalInterface`: https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/FunctionalInterface.html
- Java SE 17, `java.util.function`: https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/function/package-summary.html
- Java SE 17, `Function`: https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/function/Function.html
- Java SE 17, `Predicate`: https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/function/Predicate.html
- Java SE 17, `Consumer`: https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/function/Consumer.html
- Java SE 17, `Comparator`: https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Comparator.html
- Java Language Specification, §9.8 Functional Interfaces: https://docs.oracle.com/javase/specs/jls/se17/html/jls-9.html#jls-9.8
- Java Language Specification, §15.27 Lambda Expressions: https://docs.oracle.com/javase/specs/jls/se17/html/jls-15.html#jls-15.27

Testing principles grounded in **published contracts** remain applicable in modern Java; when using newer APIs, consult the Javadoc matching your project's JDK version and turn business commitments into reproducible tests.
