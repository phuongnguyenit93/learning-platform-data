# Preserving the API Contract When Changing Implementations (Java 8)

## Goals and Principles

Changing an algorithm, data structure, library, or data access mechanism can make code easier to maintain and more efficient. However, programs **calling** the API must continue to use it seamlessly and receive the exact promised behaviors. This is a core requirement when refactoring and upgrading systems.

In this lesson, you will learn how to: identify an API contract, distinguish public surface from internal details, preserve compatibility through Java 8 `interface`/functional interfaces, use contract tests to compare implementations, and manage breaking changes.

> **Principle:** Clients depend on the *contract*, not on the *implementation*. Changing an implementation succeeds only when the important public guarantees are preserved.

## 1. What Does an API Contract Actually Include?

For a Java API, a contract is more than just method signatures. It also encompasses the behavior callers are entitled to expect.

| Aspect | What Must Be Preserved | Example |
| --- | --- | --- |
| Signature | Name, visibility, parameter/return types, public structure | `total(List<Line>)` continues to return `BigDecimal`. |
| Semantics | Results, filtering rules, ordering, rounding rules | The same cart produces the same total amount. |
| Data boundaries | `null`, empty inputs, malformed data, negative numbers | An empty cart returns 0. |
| Errors | Error conditions and documented exception types | A negative price throws `IllegalArgumentException`. |
| Side effects | Whether inputs are mutated or external state is updated | The calculation does not modify the input list. |
| Operational guarantees | Concurrency, consistency, security, or promised SLOs | No data leakage across principals via caching. |
| Protocol (if applicable) | HTTP status, JSON schema, event payload, error codes | HTTP clients can still parse the same schema. |

**Matching signatures alone is not enough.** If `total(...)` previously accepted `null` and after refactoring throws an exception, that is a behavioral change even though the compiler reports no error. Similarly, changing return ordering or rounding rules can break clients.

- **Public API:** interfaces, public methods, DTOs, endpoints, or events that clients use and observe.
- **Implementation:** loops, Streams, repositories, internal classes, algorithms, caches, adapters, or libraries behind the API.
- **Published contract:** promises made through documentation, JavaDoc, schemas, and tests. Do not treat every accidental quirk of the old implementation as a binding guarantee.

## 2. Distinguishing Compatible Changes from Breaking Changes

| Change | Assessment |
| --- | --- |
| Replacing a loop with a Stream while keeping inputs/outputs, errors, ordering, and promised side effects | Potentially compatible. |
| Migrating from an old repository to a new repository while preserving data and consistency policy | Potentially compatible. |
| Removing, renaming a public method, or changing parameter/return types | Usually breaks source compatibility and may break binary compatibility. |
| Keeping signature but changing `null` handling or exceptions | Behavioral breaking change if previously promised. |
| Changing from an ordered list to an unspecified order | Breaking change if ordering was promised. |
| Adding an abstract method to an interface with external implementers | High risk; existing implementers lack the method when invoked. |
| Adding a Java 8 `default method` | Can help evolution, though name/default conflicts must still be checked. |
| Using `double` instead of `BigDecimal` for money | Risk of altering precision and semantics. |

Treat "potentially compatible" as a hypothesis to prove with tests, not a guarantee derived merely from the new code running.

## 3. Java 8: Keep the Interface Stable, Swap the Implementation

Java 8 continues to play an important role in modern Java through `interface`, lambdas, method references, `@FunctionalInterface`, and Streams. This example uses **two implementations** for the same billing contract: the old one uses a `for` loop, the new one uses a Stream.

**Contract of `TotalCalculator.total(lines)`:**

1. Total equals `price × quantity` across each line, using `BigDecimal`.
2. An empty list returns total 0; input is never mutated.
3. `lines == null` or a `null` element throws `NullPointerException`.
4. Negative price or quantity throws `IllegalArgumentException`.
5. Identical valid inputs yield the same numerical value; callers do not need to know the algorithm.

### Complete Java Example

Save file **`ApiContractDemo.java`**:

```java
import java.math.BigDecimal;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;
import java.util.Objects;

public class ApiContractDemo {
    static final class Line {
        final BigDecimal price;
        final int quantity;

        Line(String price, int quantity) {
            this.price = new BigDecimal(price);
            this.quantity = quantity;
        }
    }

    @FunctionalInterface
    interface TotalCalculator {
        BigDecimal total(List<Line> lines);
    }

    private static BigDecimal lineTotal(Line line) {
        Objects.requireNonNull(line, "line");
        if (line.price.signum() < 0 || line.quantity < 0) {
            throw new IllegalArgumentException("negative price or quantity");
        }
        return line.price.multiply(BigDecimal.valueOf(line.quantity));
    }

    // Old implementation: loop.
    static final class LoopCalculator implements TotalCalculator {
        @Override
        public BigDecimal total(List<Line> lines) {
            Objects.requireNonNull(lines, "lines");
            BigDecimal result = BigDecimal.ZERO;
            for (Line line : lines) {
                result = result.add(lineTotal(line));
            }
            return result;
        }
    }

    // New implementation: Stream (Java 8).
    static final class StreamCalculator implements TotalCalculator {
        @Override
        public BigDecimal total(List<Line> lines) {
            Objects.requireNonNull(lines, "lines");
            return lines.stream()
                    .map(ApiContractDemo::lineTotal)
                    .reduce(BigDecimal.ZERO, BigDecimal::add);
        }
    }

    // Caller depends only on TotalCalculator.
    static final class CheckoutService {
        private final TotalCalculator calculator;

        CheckoutService(TotalCalculator calculator) {
            this.calculator = Objects.requireNonNull(calculator, "calculator");
        }

        BigDecimal checkout(List<Line> lines) {
            return calculator.total(lines);
        }
    }

    // Tests against the interface, reused for both implementations.
    static void verifyContract(TotalCalculator calculator) {
        List<Line> cart = Arrays.asList(
                new Line("12.50", 2),
                new Line("2.00", 3)
        );

        if (calculator.total(cart)
                .compareTo(new BigDecimal("31.00")) != 0) {
            throw new AssertionError("wrong total");
        }

        if (calculator.total(Collections.emptyList())
                .compareTo(BigDecimal.ZERO) != 0) {
            throw new AssertionError("empty input must return zero");
        }

        try {
            calculator.total(Arrays.asList(new Line("-1.00", 1)));
            throw new AssertionError("negative price accepted");
        } catch (IllegalArgumentException expected) {
            // Expected error type per contract.
        }

        try {
            calculator.total(null);
            throw new AssertionError("null input accepted");
        } catch (NullPointerException expected) {
            // Expected error type per contract.
        }
    }

    public static void main(String[] args) {
        TotalCalculator before = new LoopCalculator();
        TotalCalculator after = new StreamCalculator();

        verifyContract(before);
        verifyContract(after);

        List<Line> cart = Arrays.asList(
                new Line("12.50", 2),
                new Line("2.00", 3)
        );
        System.out.println("Loop: "
                + new CheckoutService(before).checkout(cart));
        System.out.println("Stream: "
                + new CheckoutService(after).checkout(cart));
        System.out.println("Contract: PASS");
    }
}
```

Compile and run on JDK 17+ (the example uses only APIs available since Java 8):

```bash
javac ApiContractDemo.java
java ApiContractDemo
```

Stdout:

```text
Loop: 31.00
Stream: 31.00
Contract: PASS
```

**Why is the contract preserved?** `CheckoutService` still calls `calculator.total(lines)` without knowing or depending on the implementation type. Both summation strategies preserve results, validation, exception types, empty-list behavior, and leave `cart` unmodified. `lineTotal` centralizes element validation; `BigDecimal` accurately represents decimal values during addition/multiplication in the example.

`verifyContract` models a **shared contract test**. In a real project, move it to JUnit 5 and add tests for large datasets, `null` elements, negative quantities, concurrency, side effects, rounding rules, and business-specific edge cases. The example above does not specify tax, currency, discounts, or result scale; real payment APIs must specify those policies.

### Lambdas and Method References

Because `TotalCalculator` has only one abstract method, implementations can be created via Java 8 lambdas or method references (place the lines below within `ApiContractDemo` scope):

```java
TotalCalculator viaReference = new StreamCalculator()::total;
TotalCalculator viaLambda = lines -> new LoopCalculator().total(lines);
```

`@FunctionalInterface` helps the compiler catch accidental additions of a second abstract method that would break client lambdas. In applications, implementations can be selected via factories or dependency injection without changing code that calls the interface.

## 4. Four Layers of Compatibility to Distinguish

**Source compatibility:** clients can recompile without code edits. Renaming/changing signatures, adding ambiguous overloads, or altering declared checked exceptions can break source compatibility.

**Binary compatibility:** precompiled clients still link against the new library version. Removing methods, changing descriptors, or narrowing visibility can cause `NoSuchMethodError`, `IllegalAccessError`, or other linkage errors. Compiling new source cleanly does not prove existing JARs will still run.

**Behavioral compatibility:** promised results, errors, ordering, nullability, side effects, and state/concurrency guarantees are preserved. Two versions can be source- and binary-compatible yet behaviorally incompatible.

**Wire/schema compatibility:** APIs over HTTP, JSON, gRPC, events, or databases have contracts on fields, types, error codes, HTTP statuses, permissions, and message compatibility. Keeping a server-side Java interface unchanged does not guarantee HTTP clients remain safe.

Select compatibility checks based on **which clients are supported**; not every API requires checking all four layers.

## 5. Evolving Java 8 Interfaces Properly

Java 8 supports `default` methods and `static` methods on interfaces. Default methods sometimes allow extending an API without requiring every implementing class to add new code immediately:

```java
interface GreetingService {
    String greet(String name);

    default String greetUppercase(String name) {
        return greet(name).toUpperCase(java.util.Locale.ROOT);
    }
}
```

The interface above still has only a single abstract method. However, a `default` method **does not guarantee compatibility in every scenario**: a class can hit a conflict if it implements two interfaces providing `default` methods with the same signature; the new method may also collide with an existing member. When adding APIs, compile real clients/implementers and run compatibility tests.

Sensible evolution strategies include: keeping old methods and adding new ones with distinct contracts; introducing an extended interface or new API version when semantic changes are unavoidable; and providing migration guides and support timelines. `@Deprecated` only signals that an API is being superseded and does not guarantee backward compatibility by itself.

## 6. Evidence-Based Refactoring Workflow

1. **Identify clients**: modules in the same repository, consumers of compiled library JARs, HTTP apps, or event consumers.
2. **Capture the current contract**: signatures, valid inputs, outputs, edge cases, exceptions, ordering, mutation, auth, consistency, and promised performance.
3. **Write contract tests before refactoring**: ensure they pass against the old implementation, including error and boundary cases, to establish a reliable baseline.
4. **Swap the implementation behind an abstraction**: interface, adapter, factory, or dependency injection; avoid changing public signatures merely to suit a new algorithm.
5. **Run the same tests against old and new**: for `BigDecimal`, `compareTo` compares numeric values while `equals` also distinguishes scale. Choose the comparison matching the contract; do not ignore scale if callers rely on it.
6. **Verify real compatibility**: build clients, test against precompiled JARs if binary compatibility matters, and run schema/consumer-driven contract tests for HTTP and events.
7. **Deploy with observability**: roll out in phases if possible, monitoring result discrepancies, errors, latency, performance, and rollback readiness.
8. **If the contract must break**: publish a new version, migration guide, support schedule, and deprecation plan per project policy.

A refactoring succeeds when supported clients continue using the API, contract tests pass, protocols remain within agreed bounds, and observability shows no constraint violations.

## 7. Common Mistakes

- **Looking only at signatures.** Changing `null` handling, validation, exceptions, or ordering is a major change even when the method signature stays identical.
- **Using `parallelStream()` unconditionally.** Lambdas with side effects, shared state, or encounter-order assumptions can introduce races or nondeterministic outputs.
- **Relying on unspecified ordering.** For instance, `HashMap` does not guarantee iteration order.
- **Assuming returned collections are always mutable.** Explicitly document mutability, ownership, nullability, and ordering if clients depend on them.
- **Comparing `BigDecimal` inappropriately.** `new BigDecimal("2.0").equals(new BigDecimal("2.00"))` is `false`, whereas `compareTo` returns 0. Do not accidentally alter comparison semantics.
- **Assuming caching is transparent.** Caches can affect consistency, staleness, and security boundaries.
- **Testing private implementation details instead of the contract.** Implementation tests can pass while public behavior is broken.
- **Ignoring precompiled client JARs.** Unit tests inside the new library do not prove binary compatibility.

## 8. Self-Check Scenarios

**A.** Method `listNames()` keeps its signature; the old version always sorted alphabetically according to documentation, while the new version returns arbitrary order. This is a **behavioral breaking change**.

**B.** `TotalCalculator` switches from a loop to a Stream, preserves values, error rules, and input immutability, leaves clients unchanged, and passes contract tests. This is **changing the implementation while preserving the contract**.

**C.** A functional interface is implemented by many clients using lambdas. Adding a second abstract method will break those lambdas; consider a `default` method or a separate interface, then check for conflicts.

## 9. Key Takeaway

The true measure of replacing an implementation is **API promises verified with evidence**, not cleaner-looking new code. Interfaces, lambdas, method references, and Streams from Java 8 remain practical tools in modern Java. Define the contract, test through the public surface, isolate implementation details, and manage breaking changes deliberately.