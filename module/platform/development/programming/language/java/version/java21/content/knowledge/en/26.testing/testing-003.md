# Testing Exhaustive Switches, Guards, and Business Branches

Java 21 finalizes Pattern Matching for `switch`, allowing type patterns, record patterns, sealed hierarchies, and `when` guards inside `switch` expressions or enhanced `switch` statements. When testing, you need to verify that every subtype and business branch is handled properly, while also testing boundary values such as `null`, true/false guards, and null components inside nested record patterns.

An important point: switch *exhaustiveness* is checked by the compiler at compile time. Unit tests cannot execute a switch with a missing branch because that source code fails to compile. Unit tests verify the behavior of valid branches; compiling/building in CI verifies that switches remain exhaustive as the domain model evolves.

The examples use standard Pattern Matching for `switch` syntax in Java 21, with no preview features enabled. The test examples use JUnit Jupiter.

## 1. Distinguishing Compile-Time Exhaustiveness and Runtime Behavior

A switch expression must be exhaustive: every value in the type domain examined by the compiler must be covered by `case` labels. Enhanced switch statements must also be exhaustive. The compiler can prove exhaustiveness from:

- All constants of an enum.
- The permitted subtypes of a sealed class or sealed interface.
- An unconditional pattern covering the selector type.
- A `default` label covering remaining values.

Example sealed hierarchy:

```java
sealed interface PaymentResult
        permits Paid, Declined, Pending {}

record Paid(String transactionId, long amount) implements PaymentResult {}
record Declined(String reason) implements PaymentResult {}
record Pending(String reference) implements PaymentResult {}

final class PaymentRouter {
    static String route(PaymentResult result) {
        return switch (result) {
            case null -> "missing";
            case Paid(var id, var amount) when amount < 0 -> "invalid";
            case Paid(var id, var amount) when amount == 0 -> "free";
            case Paid(var id, var amount) -> "captured:" + id;
            case Declined(var reason)
                    when reason == null || reason.isBlank() -> "declined:unknown";
            case Declined(var reason) -> "declined:" + reason;
            case Pending(var reference) -> "pending:" + reference;
        };
    }

    static String routeWithoutNullLabel(PaymentResult result) {
        return switch (result) {
            case Paid(var id, var amount) -> "paid:" + id;
            case Declined(var reason) -> "declined:" + reason;
            case Pending(var reference) -> "pending:" + reference;
        };
    }
}
```

The compiler knows `PaymentResult` has only three permitted subtypes: `Paid`, `Declined`, and `Pending`. The corresponding patterns cover all three types; `case null` additionally handles a null selector value.

If `Refunded implements PaymentResult` is later added to `permits` without adding a corresponding branch, the switch expression above will no longer be exhaustive and compilation will fail. This is a compile-time check; no runtime input can make a unit test enter a missing branch in uncompilable source code.

## 2. Building a Test Matrix for Every Subtype and Guard Branch

Do not write just one test per subtype. A single subtype can have multiple business branches split by guards. For `Paid`, the example above has three cases: negative amount, zero amount, and positive amount. For `Declined`, a null/blank reason and a non-blank reason enter two different branches.

The input matrix should explicitly record the subtype, boundary data, expected guard evaluation, and outcome:

| Subtype/Input | Condition | Expected branch |
|---|---|---|
| `null` | Selector has no value | `case null` |
| `Paid("tx-1", -1)` | `amount < 0` | `invalid` |
| `Paid("tx-2", 0)` | `amount == 0` | `free` |
| `Paid("tx-3", 100)` | Both guards above are false | Unguarded `Paid` branch |
| `Declined(null)` | `reason == null` | `declined:unknown` |
| `Declined(" ")` | `reason.isBlank()` | `declined:unknown` |
| `Declined("fraud")` | Null/blank guard is false | Unguarded `Declined` branch |
| `Pending("p-1")` | No guard | `Pending` branch |

Tests should include at least one case for each permitted subtype and each guard branch. For threshold-based guards, include values just below, equal to, and just above the threshold to verify boundary conditions.

## 3. Using JUnit Jupiter Parameterized Tests

`@ParameterizedTest` combined with `@MethodSource` works well when each test case passes a domain record or object along with an expected result:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.stream.Stream;

import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.Arguments;
import org.junit.jupiter.params.provider.MethodSource;

class PaymentRouterTest {

    @ParameterizedTest(name = "case {index}: expected {1}")
    @MethodSource("routeCases")
    void routesEverySubtypeAndBusinessBranch(
            PaymentResult input, String expected) {
        assertEquals(expected, PaymentRouter.route(input));
    }

    static Stream<Arguments> routeCases() {
        return Stream.of(
                Arguments.of((Object) null, "missing"),
                Arguments.of(new Paid("tx-1", -1), "invalid"),
                Arguments.of(new Paid("tx-2", 0), "free"),
                Arguments.of(new Paid("tx-3", 100), "captured:tx-3"),
                Arguments.of(new Declined(null), "declined:unknown"),
                Arguments.of(new Declined(" "), "declined:unknown"),
                Arguments.of(new Declined("fraud"), "declined:fraud"),
                Arguments.of(new Pending("p-1"), "pending:p-1")
        );
    }
}
```

Each element in `routeCases()` runs as a separate test. When a case fails, JUnit displays the index and expected value, helping identify which subtype or business branch needs investigation.

You can use `@CsvSource` for simple inputs such as strings and numbers. For sealed hierarchies, records, collections, or null values, `@MethodSource` is usually more readable and type-safe. JUnit Jupiter is not part of the JDK; add a JUnit Jupiter dependency compatible with your project's current build and run tests with the corresponding test engine.

## 4. Testing True Guards, False Guards, and Precedence Order

A `when` guard is evaluated only after the pattern on the left matches. If the pattern matches but the guard returns `false`, that label is not selected and the switch continues evaluating subsequent labels.

Example with two guards for the same `String` type:

```java
final class TextClassifier {
    static String classify(String value) {
        return switch (value) {
            case null -> "missing";
            case String text when text.contains("!") -> "marked";
            case String text when text.length() >= 3 -> "long";
            case String text -> "short";
        };
    }
}
```

Testing true/false guard cases and overlapping guards:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

class TextClassifierTest {

    @ParameterizedTest
    @CsvSource({
            "'go!', marked",
            "'java', long",
            "'io', short"
    })
    void evaluatesGuardsInLabelOrder(String input, String expected) {
        assertEquals(expected, TextClassifier.classify(input));
    }
}
```

`"go!"` satisfies both `contains("!")` and `length() >= 3`; the `marked` result confirms the first label is chosen. `"java"` makes the first guard false and the second guard true. `"io"` makes both guards false and falls through to the unguarded `String text` pattern.

When designing guard tests, verify:

- Both true and false conditions.
- Boundary values such as lengths 0, 1, threshold - 1, threshold, and threshold + 1.
- Two overlapping guards both evaluating to true to confirm precedence order.
- Null data in components accessed by the guard.
- Whether the guard calls code that can throw exceptions.

Guards should be pure, fast, and free of side effects. Do not update a database, mutate state, or consume data inside a guard, because the compiler/runtime may evaluate conditions once the pattern matches and side-effect logic makes execution order hard to control.

## 5. Testing Null Separately from Exhaustiveness

`case null` is a distinct label. `default` and type patterns such as `case Object value` do not automatically match a null selector. Therefore, exhaustiveness over the type domain does not mean the switch handles null.

If a switch includes `case null`, test that branch directly as in the first test case of `routeCases()`. If the API intentionally does not support null, you can test the contract throwing `NullPointerException`:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class PaymentRouterNullTest {

    @Test
    void rejectsNullWhenSwitchHasNoNullLabel() {
        assertThrows(NullPointerException.class,
                () -> PaymentRouter.routeWithoutNullLabel(null));
    }
}
```

`routeWithoutNullLabel` must be a switch that is exhaustive over its subtypes but has no `case null`. This test confirms the runtime behavior of a null selector. If business rules define null as a valid input, use `case null` and test the business result rather than expecting an exception.

Do not conflate `default` with null handling mentally or in tests. If you use `case null, default`, write separate tests for both null and another value not matched by earlier branches.

## 6. Testing Nested Record Patterns and Null Components

When a switch deconstructs multi-level records, a record component may be null even when the outer record is valid. A nested record pattern does not match a null component. In a switch expression considered exhaustive by the compiler based on record structure, an unexpected non-match can result in a `MatchException`.

Example:

```java
record Coordinates(String city) {}
record Address(Coordinates coordinates) {}

final class AddressView {
    static String city(Address address) {
        return switch (address) {
            case null -> "missing-address";
            case Address(Coordinates(var city)) -> city;
        };
    }
}
```

Test a null outer record, a null component, and complete data separately:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class AddressViewTest {

    @Test
    void handlesNullOuterSelector() {
        assertEquals("missing-address", AddressView.city(null));
    }

    @Test
    void detectsNullNestedRecordComponent() {
        assertThrows(MatchException.class,
                () -> AddressView.city(new Address(null)));
    }

    @Test
    void extractsCityFromNestedRecord() {
        assertEquals("Da Nang",
                AddressView.city(new Address(new Coordinates("Da Nang"))));
    }
}
```

If a component can be null according to business rules, design the switch to capture the component at the outer level and handle null explicitly before further deconstruction:

```java
static String citySafely(Address address) {
    return switch (address) {
        case null -> "missing-address";
        case Address(var coordinates) when coordinates == null -> "missing-coordinates";
        case Address(Coordinates(var city)) -> city;
    };
}
```

After adding the branch handling a null component, tests must assert the fallback result rather than expecting `MatchException`. This example shows why the test matrix must cover data structure as well as outer subtypes.

## 7. Testing Enums and Sealed Hierarchies When the Domain Evolves

### Enum

If a switch expression lists all enum constants without `default`, the compiler reports an error when a new constant is added and the source is recompiled without adding a corresponding branch.

```java
enum DeliveryState {
    QUEUED, SENT, FAILED
}

static String label(DeliveryState state) {
    return switch (state) {
        case QUEUED -> "Pending";
        case SENT -> "Sent";
        case FAILED -> "Failed";
    };
}
```

You can use `@EnumSource(DeliveryState.class)` to run tests across all current constants. If each constant has a distinct result, use `@MethodSource` to map constants to expected values. You still need to test null separately if the selector can be null.

### Sealed Hierarchy

For sealed types, prefer a switch expression without `default` if you want the compiler to enforce updates when a new permitted subtype is added. Unit tests should instantiate at least one representative instance for each subtype and each guard branch.

When adding a new subtype:

1. Update `permits` and declare the subtype.
2. Add the switch branch for the new subtype.
3. Add corresponding test cases.
4. Compile and run the full test suite.

A switch with `default` remains exhaustive after a new subtype is added, so the compiler will not force authors to update specific logic for that subtype. This can cause a new business case to fall into the generic fallback unintentionally. For closed domains requiring explicit handling, avoid adding `default` solely to suppress compile errors.

## 8. Testing Dominance and Compilation Errors

Dominance is a compile-time rule: a pattern label cannot be placed after an unguarded label that already covers every value the later pattern could match.

The following example fails to compile because every `String` is a `CharSequence`, so the first branch dominates the second:

```java
// Compilation error example — do not place in active test sources.
static String invalidOrder(Object value) {
    return switch (value) {
        case CharSequence chars -> "text";
        case String text -> "string"; // Dominated
        default -> "other";
    };
}
```

Ordinary unit tests cannot call this method to assert an exception because the compiler rejects the entire source file before any test runs. Handle dominance through code reviews and CI compilation. Only if your project is building a compiler, static analyzer, or source-checking tool would you write negative compilation tests using the Java Compiler API or a dedicated framework to assert diagnostics.

For application code, what needs testing is the ordering of valid branches and the outcomes when guards evaluate to true or false; do not try to turn a compile error into a runtime test.

## 9. Testing Behavior When a Hierarchy Changes After Separate Compilation

The compiler checks exhaustiveness against the hierarchy visible at compile time. If a sealed hierarchy or enum in a library is modified and deployed separately without recompiling consumers, a previously compiled switch may encounter a runtime value not covered by the older branches. Java 21 can throw `MatchException` in this situation.

In normal build pipelines, recompiling all dependent modules is the primary safeguard. Unit tests do not replace compile-time exhaustiveness. For plugin systems or independently deployed libraries, perform version-compatibility testing and control dependency upgrades; adding `default` merely to mask errors can hide signals when the domain changes.

## 10. Measuring Targeted Branch Coverage

Coverage tools show which lines/branches of code were executed, but they do not prove the test matrix is complete from a business standpoint. A single test might execute a switch line without covering both outcomes of a guard.

When reviewing coverage, check that:

- Every permitted subtype has at least one test.
- Every guard has both true and false tests.
- Overlapping guards have tests confirming precedence order.
- Arithmetic boundaries and empty/null strings are tested.
- The `default` branch is tested with a genuinely unhandled type.
- `case null` has a dedicated test.
- Nullable nested record components have dedicated tests if the domain permits null.
- Business/guard exceptions are tested if they are part of the API contract.

For switches over sealed hierarchies, omitting `default` enables the compiler to help verify completeness. Coverage is still necessary to prove each branch produces the right business outcome.

## 11. Running Tests on Java 21 in CI

Pattern Matching for `switch` is a standard feature in Java 21. With a Java 21 compiler and runtime, `--enable-preview` is not needed for the switch pattern/guard examples in this lesson.

If invoking `javac` directly:

```bash
javac --release 21 -d out src/main/java/*.java
```

Then compile and run tests with JUnit Jupiter using your project's build tool. With Maven or Gradle, configure the toolchain/release at Java 21 and run the corresponding test task. Crucially, CI must recompile the main sources after a sealed/enum domain changes; running tests against stale bytecode will not verify that switch sources remain exhaustive.

Separate three categories of checks:

| Check type | What to verify | Tool |
|---|---|---|
| Compile-time | Exhaustive switch, applicable patterns, no dominance | `javac`/compiler in the build |
| Unit test | Outcome per subtype, guard, null, and business branch | JUnit Jupiter |
| Integration/contract test | Real API data, serialization, versioning, and dependencies | System-level integration tests |

## 12. Exhaustive Switch Testing Checklist

- [ ] Sources are compiled with Java 21, without preview enabled for pattern switches.
- [ ] Switch expressions or enhanced switch statements are exhaustive at compile time.
- [ ] For sealed hierarchies, tests cover every permitted subtype.
- [ ] For enums, tests cover every current constant.
- [ ] `default` is not added to closed domains when compiler warnings for new subtypes are desired.
- [ ] Every guard has both true and false tests.
- [ ] Overlapping guards have tests verifying precedence order.
- [ ] Tests cover boundary values, null, empty strings, and domain-permitted null components.
- [ ] Null-selector NPE is distinguished from `MatchException` caused by an unmatched nested pattern.
- [ ] Runtime unit tests are not used to check sources that fail to compile due to dominance/exhaustiveness.
- [ ] CI recompiles all consumers whenever a sealed hierarchy or enum changes.
- [ ] Coverage is reviewed alongside the business test matrix rather than relying on a single coverage number as sole proof.

## References

- [Pattern Matching for switch Expressions and Statements — Java SE 21](https://docs.oracle.com/en/java/javase/21/language/pattern-matching-switch.html): pattern labels, record patterns, `when` guards, dominance, exhaustiveness, and null labels.
- [Java Language Specification, Java SE 21 — §14.11 Switch Statement](https://docs.oracle.com/javase/specs/jls/se21/html/jls-14.html#jls-14.11): switch expressions/statements, type coverage, and exhaustive switch blocks.
- [Java Language Specification, Java SE 21 — §14.30 Patterns](https://docs.oracle.com/javase/specs/jls/se21/html/jls-14.html#jls-14.30): pattern applicability, total patterns, record patterns, and dominance.
- [MatchException — Java SE 21 API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/MatchException.html): runtime error when a switch is considered exhaustive but finds no matching label.
- [JUnit 5 User Guide — Parameterized Tests](https://junit.org/junit5/docs/current/user-guide/#writing-tests-parameterized-tests): `@ParameterizedTest`, `@MethodSource`, `@CsvSource`, and `@EnumSource`.
- [JEP 441: Pattern Matching for switch](https://openjdk.org/jeps/441): finalized switch pattern matching feature in Java 21 and related design rules.
