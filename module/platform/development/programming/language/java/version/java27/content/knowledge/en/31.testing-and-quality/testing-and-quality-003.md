# Parameterized Tests, Boundary Data, and Property-Based Testing

## 1. Three Ways to Increase Test Confidence

A program may pass all familiar examples yet fail on **boundary values**, **null**, **Unicode strings**, **integer overflow**, **leap days**, or **multi-condition combinations**. In Java 27, building a strong test suite requires answering two questions: does the system satisfy the examples in its contract, and which invariants hold across a wide variety of other inputs?

Three complementary approaches:

- **Parameterized testing**: running the same test method across multiple datasets with defined expected results.
- **Boundary value analysis**: focusing on points where behavior can change, such as min, max, and just inside/outside boundaries.
- **Property-based testing (PBT)**: generating many inputs within a domain and checking general properties; when a counterexample is found, the framework can attempt to minimize it (*shrinking*).

~~~mermaid
flowchart TD
    S["Specification / contract"] --> P["Input partitions"]
    P --> B["Example cases + boundary data"]
    P --> I["Invariants / properties"]
    B --> J["JUnit parameterized tests"]
    I --> G["Generator"]
    G --> T["PBT engine"]
    T --> K["Counterexample + shrinking"]
    K --> R["Fixed regression case"]
    J --> C["CI"]
    R --> C
~~~

**Do not replace any approach completely with another.** A generator might miss an ultra-rare case; an example table might not cover the whole domain; an overly weak property could be satisfied by a buggy implementation.

## 2. Current Frameworks and Compatibility Boundaries

**JUnit Jupiter 6.1.3** is a stable version released in 2026, supporting Java 17 and above and suited for testing code targeting Java 27. The stable APIs used here include **@ParameterizedTest**, **@ValueSource**, **@CsvSource**, **@MethodSource**, **@CsvFileSource**, **@NullAndEmptySource**, and **Assertions**.

**jqwik 1.10.2** is a current PBT framework featuring **@Property**, **@ForAll**, **@Provide**, **Arbitrary**, shrinking, and seeds for replay. Per the project's documentation, this version targets the **JUnit Platform 1.14.x** line.

**Important note:** JUnit **6.1.3** uses **JUnit Platform 6.x**, whereas jqwik **1.10.2** is documented with Platform **1.14.x**. The two build examples in this lesson are **two independent configuration options**. Do not combine them into the same test runtime without confirming compatibility and checking dependency resolution. Testing concepts apply across framework versions, but version numbers must not be mixed arbitrarily.

| Goal | Preferred Tool | Reason |
|---|---|---|
| Small list of examples | @ValueSource | One argument per invocation |
| Table of value/min/max/expected | @CsvSource | One row per case |
| Creating objects or related data | @MethodSource | Easy to express in Java |
| Separately managed table | @CsvFileSource | Easy to review and reuse |
| null/empty/blank | @NullAndEmptySource + ValueSource | Explicit handling of special values |
| Many automatically generated valid inputs | jqwik @Property | Generators + shrinking |
| Seeded data generation without a PBT engine | JUnit @Test + SplittableRandom | Easy to adopt, no automatic shrinking |

New projects should prefer Jupiter over **JUnit Vintage** — an engine primarily intended for migrating legacy JUnit tests and marked deprecated in JUnit 6 documentation.

## 3. Test Oracle: What Proves a Result Is Correct?

A **test oracle** is the basis for deciding whether an execution passes or fails. For examples, the oracle can be a concrete expected value; for PBT, it is a statement that must hold for all valid inputs.

Example rules for **clamp(value, min, max)**:

1. **min <= max** is required for the interval [min, max] to be valid.
2. The result always lies in [min, max].
3. If value < min, the result equals min.
4. If value > max, the result equals max.
5. If value is inside the interval, the result equals value.
6. If min > max, throw **IllegalArgumentException**.
7. The case min == max is a valid single-element interval.

~~~text
Concrete example:
  clamp(15, 1, 10) = 10

Property:
  for all value, min, max where min <= max:
  min <= clamp(value, min, max) <= max
~~~

Avoid tests where **expected values are computed using the exact same algorithm as the implementation**. If both share the same flaw, the test suite can still pass. Use the contract as the primary oracle.

## 4. The Java Class Tested Throughout

**File src/main/java/example/RangeLimiter.java:**

~~~java
package example;

public final class RangeLimiter {
    private RangeLimiter() {}

    /** Clamps value into the closed interval [min, max]. */
    public static int clamp(int value, int min, int max) {
        if (min > max) {
            throw new IllegalArgumentException("min must not exceed max");
        }

        return Math.min(max, Math.max(min, value));
    }

    /**
     * Technical code of 1 to 8 ASCII characters.
     * Starts with A-Z; remaining characters are A-Z, 0-9, or -.
     */
    public static boolean isValidCode(String raw) {
        return raw != null
            && raw.length() <= 8
            && raw.matches("[A-Z][A-Z0-9-]{0,7}");
    }
}
~~~

These are pure Java functions with no I/O and no shared state. They are well suited for learning parameterization and property testing without needing mocks.

**Do not apply this ASCII grammar to personal names or Vietnamese text.** Each input field needs an appropriate policy; a technical identifier may restrict characters, whereas a display name usually needs Unicode support.

## 5. Configuring JUnit Jupiter with Gradle

Example **build.gradle (Groovy DSL)** configuration to run the JUnit examples:

~~~groovy
plugins {
    id 'java'
}

repositories {
    mavenCentral()
}

dependencies {
    testImplementation(platform('org.junit:junit-bom:6.1.3'))
    testImplementation('org.junit.jupiter:junit-jupiter')
    testRuntimeOnly('org.junit.platform:junit-platform-launcher')
}

tasks.named('test', Test) {
    useJUnitPlatform()
}
~~~

The aggregator dependency **junit-jupiter** pulls in the Jupiter API, engine, and **junit-jupiter-params**; there is no need to add params separately when using the matching aggregator version.

How to run when the project already has the Gradle Wrapper:

~~~bash
./gradlew test
~~~

On Windows PowerShell:

~~~powershell
.\gradlew.bat test
~~~

These commands only illustrate how to run tests once a setup exists; authoring this knowledge content does not run Gradle or modify build files of other projects.

## 6. @ParameterizedTest Creates Multiple Test Invocations

A parameterized test shares one test body but is invoked multiple times with different arguments.

~~~java
package example;

import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;

import static org.junit.jupiter.api.Assertions.assertEquals;

class RangeLimiterBasicTest {
    @ParameterizedTest(name = "[{index}] input={0}")
    @ValueSource(ints = {-10, -1, 0, 1, 10})
    void valuesWithinBoundsRemainUnchanged(int value) {
        assertEquals(
            value,
            RangeLimiter.clamp(value, -10, 10)
        );
    }
}
~~~

JUnit performs five invocations. The display name with **{index}** and **{0}** shows the invocation number and first argument value, making test reports easier to read.

**Benefit:** avoids duplicating five identical test methods. **Limitation:** if all values come from the same partition, adding invocations does not necessarily increase bug detection.

## 7. @ValueSource: A Simple Single Column of Data

**@ValueSource** supplies literals of a single type for **one parameter**, such as int, long, String, char, or Class among the supported types.

~~~java
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;

import static org.junit.jupiter.api.Assertions.assertTrue;

class ValidCodeTest {
    @ParameterizedTest(name = "valid code: {0}")
    @ValueSource(strings = {
        "A", "A-7", "AB123456", "A-------"
    })
    void acceptsKnownValidCodes(String code) {
        assertTrue(RangeLimiter.isValidCode(code));
    }
}
~~~

This table includes minimum length, hyphen usage, maximum length, and a string that remains valid despite multiple hyphens. When you need to vary **multiple parameters simultaneously**, do not abuse ValueSource; use CsvSource or MethodSource instead.

## 8. @CsvSource: Testing Multiple Corresponding Columns

~~~java
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

import static org.junit.jupiter.api.Assertions.assertEquals;

class ClampCsvTest {
    @ParameterizedTest(
        name = "[{index}] clamp({0}, {1}, {2}) = {3}"
    )
    @CsvSource({
        "-2147483648, -10, 10, -10",
        "-11, -10, 10, -10",
        "-10, -10, 10, -10",
        "-9, -10, 10, -9",
        "0, -10, 10, 0",
        "9, -10, 10, 9",
        "10, -10, 10, 10",
        "11, -10, 10, 10",
        "2147483647, -10, 10, 10",
        "5, 5, 5, 5"
    })
    void clampsAccordingToContract(
            int value, int min, int max, int expected) {

        assertEquals(expected, RangeLimiter.clamp(value, min, max));
    }
}
~~~

Each CSV row maps to a **value/min/max/expected** tuple. JUnit converts text values into int using its built-in argument converters.

The table covers: int extremes, just outside boundaries, at boundaries, just inside boundaries, mid-interval, and a single-point interval. Expected values are written explicitly rather than calling the clamping logic under test.

## 9. Null and Empty String Pitfalls in CSV

In **@CsvSource**, under default rules:

- An **unquoted empty** column is interpreted as **null**.
- An **empty column quoted with single quotes** becomes the empty string **""**.
- Unquoted text columns may be trimmed per the source's whitespace rules.
- The default delimiter is a comma.

~~~java
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

import static org.junit.jupiter.api.Assertions.assertEquals;

class CsvNullVsEmptyTest {
    @ParameterizedTest
    @CsvSource({
        ", NULL",
        "'', EMPTY",
        "abc, TEXT"
    })
    void tellsNullFromEmpty(String input, String category) {
        String actual = input == null ? "NULL"
            : input.isEmpty() ? "EMPTY" : "TEXT";

        assertEquals(category, actual);
    }
}
~~~

**Do not pass null to a primitive parameter such as int:** JUnit will fail during argument conversion. If you need to test null, use a wrapper like Integer or String depending on the contract.

With **@CsvFileSource**, the default quote character is typically **double quotes**, unlike @CsvSource. Never assume both sources share identical CSV parsing rules even when data looks similar.

## 10. @NullAndEmptySource and Blank Strings

~~~java
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.NullAndEmptySource;
import org.junit.jupiter.params.provider.ValueSource;

import static org.junit.jupiter.api.Assertions.assertFalse;

class InvalidCodeTest {
    @ParameterizedTest(name = "invalid code: {0}")
    @NullAndEmptySource
    @ValueSource(strings = {
        " ", "\t", "a", "1ABC", "ABCDEFGHI", "A/B", "A😀"
    })
    void rejectsInvalidCodes(String code) {
        assertFalse(RangeLimiter.isValidCode(code));
    }
}
~~~

Three categories to distinguish:

- **null:** missing reference.
- **empty:** string with length = 0.
- **blank:** non-empty characters consisting only of whitespace under the chosen rule.

**@NullSource** and **@EmptySource** can be used individually or combined via **@NullAndEmptySource**. EmptySource supports only a defined set of types such as String, arrays, and compatible collections; it does not automatically synthesize an empty value for arbitrary object types.

## 11. @MethodSource for Objects and Related Data

~~~java
package example;

import java.util.stream.Stream;

import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.Arguments;
import org.junit.jupiter.params.provider.MethodSource;

import static org.junit.jupiter.api.Assertions.assertEquals;

class ClampMethodSourceTest {
    static Stream<Arguments> clampCases() {
        return Stream.of(
            Arguments.of(-100, -10, 10, -10),
            Arguments.of(0, -10, 10, 0),
            Arguments.of(100, -10, 10, 10),
            Arguments.of(7, 7, 7, 7)
        );
    }

    @ParameterizedTest
    @MethodSource("clampCases")
    void followsCases(
            int value, int min, int max, int expected) {

        assertEquals(expected, RangeLimiter.clamp(value, min, max));
    }
}
~~~

Under Jupiter's default test instance lifecycle, a source method in the same test class normally must be **static**. Different rules apply with **PER_CLASS**; switch lifecycle only when there is a clear reason.

MethodSource is convenient when working with **records**, **lists**, **dates**, **complex objects**, or multi-field expected values. Do not call a production database or network to generate inputs for a unit test that ought to stay fast and independent.

## 12. @CsvFileSource for Large Data Tables

You can place data in **src/test/resources/clamp-cases.csv**:

~~~csv
input,min,max,expected
-11,-10,10,-10
-10,-10,10,-10
0,-10,10,0
10,-10,10,10
11,-10,10,10
~~~

Then use:

~~~java
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvFileSource;

import static org.junit.jupiter.api.Assertions.assertEquals;

class ClampFileTest {
    @ParameterizedTest
    @CsvFileSource(
        resources = "/clamp-cases.csv",
        numLinesToSkip = 1
    )
    void validatesTable(
            int value, int min, int max, int expected) {

        assertEquals(expected, RangeLimiter.clamp(value, min, max));
    }
}
~~~

Advantage of an external data file: case tables are easy to review when multiple people collaborate on specifications. However, keep the file under version control, verify delimiter/quote/charset settings, and document the business reason behind critical rows for maintainability.

## 13. @EnumSource for States

~~~java
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.EnumSource;

import static org.junit.jupiter.api.Assertions.assertNotNull;

class DeliveryModeTests {
    enum Mode { STANDARD, EXPRESS, PICKUP }

    @ParameterizedTest
    @EnumSource(Mode.class)
    void eachModeIsRecognized(Mode mode) {
        assertNotNull(mode.name());
    }
}
~~~

This example shows the source mechanism, **not yet a strong business assertion**. In practice, verify that each mode has valid pricing, delivery time, or permission rules per the contract. Checking only **enum.name() != null** will not catch discrepancies in those rules.

## 14. Equivalence Partitioning

**Equivalence partitioning** groups inputs that the system is expected to handle by the same rule. For an integer **quantity** field in [1, 100]:

| Partition | Representative | Outcome to Verify |
|---|---|---|
| Omitted | null | Reject per API contract |
| Empty/blank | "", " " | Reject or handle per policy |
| Negative value | -5 | Reject |
| Zero | 0 | Reject |
| Valid low | 1 | Accept |
| Valid mid | 50 | Accept |
| Valid high | 100 | Accept |
| Above limit | 101 | Reject |
| Very large | Integer.MAX_VALUE | Reject |
| Wrong type | "one", 1.5 | Parse/schema error |

One representative per partition is only a starting point. If code has rules for even numbers, leap days, or Unicode characters, subdivide the domain according to those rules.

## 15. Boundary Value Analysis

For a closed integer interval **[L, U]**, select at least the following points whenever representable:

~~~text
L-1  |  L  |  L+1  |  mid-domain  |  U-1  |  U  |  U+1
     outside  inside                 inside       outside
~~~

Example [1,100]:

| Value | Position | Expectation |
|---:|---|---|
| 0 | Just below min | Invalid |
| 1 | Exact min | Valid |
| 2 | Just above min | Valid |
| 50 | Interior representative | Valid |
| 99 | Just below max | Valid |
| 100 | Exact max | Valid |
| 101 | Just above max | Invalid |

Do not blindly compute **L - 1** when L is **Integer.MIN_VALUE**, or **U + 1** when U is **Integer.MAX_VALUE**: the test data expression itself can overflow.

For floating-point numbers, adding one whole unit may be far too large; use values adjacent to the boundary according to contract precision or **Math.nextUp/Math.nextDown** when appropriate.

## 16. Boundaries Are Not Just Integers

Boundaries worth testing:

- **Size:** lists of 0/1/n items, strings at exact max and one unit over, payloads at byte limit and one byte over.
- **Time:** 23:59:59, end of month, Feb 29, DST gap/overlap, exact deadline, timeouts.
- **Numeric types:** MIN_VALUE, MAX_VALUE, negative/zero, values triggering overflow, precision/scale.
- **Text:** null/empty/blank, composed/decomposed Unicode, multi-code-point emoji, malformed UTF-8.
- **State:** valid transitions, invalid transitions, repeated operations, mid-flight cancellation.
- **Concurrency:** 0/1/n threads, queue at capacity, cancelled or interrupted tasks.
- **Authorization:** unprivileged principal, resource owned by another tenant, freshly expired token.

Boundary data must be derived from the API contract rather than picking a single `-1/0/1` set for every feature.

## 17. Multi-Dimensional Conditions and Risky Combinations

If a feature has five parameters with three values each, the full Cartesian product has **3^5 = 243** combinations. With higher dimensionality, combinations grow rapidly.

You can use **pairwise testing** to cover parameter pairs with fewer cases. However, bugs triggered only when **three or more conditions interact** may not be caught by pairwise coverage.

Examples of combinations worth prioritizing:

- Maximum coupon and maximum quantity.
- Unauthorized user with a valid object ID.
- Deadline landing right on a timezone transition.
- File within byte limit whose decompressed content exceeds quota.
- An amount right on a threshold combined with an extra surcharge.

**Risk-based thinking** is central: a large invocation count does not automatically guarantee catching high-impact defects.

## 18. Negative Tests Verify the Exact Rejection Contract

For **min > max**, the contract requires **IllegalArgumentException**:

~~~java
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

import static org.junit.jupiter.api.Assertions.assertThrowsExactly;

class InvalidRangeTest {
    @ParameterizedTest
    @CsvSource({
        "10, 9",
        "1, 0",
        "-5, -6"
    })
    void rejectsInvalidBounds(int min, int max) {
        assertThrowsExactly(
            IllegalArgumentException.class,
            () -> RangeLimiter.clamp(0, min, max)
        );
    }
}
~~~

**assertThrowsExactly** demands the exact exception class; **assertThrows** allows subtypes. Choose based on the contract, not merely convenience.

At the HTTP layer, also verify status codes, public error codes, absence of sensitive data leaks, and absence of side effects when a request is rejected.

## 19. What Do Properties and Invariants Mean?

Instead of listing expected outputs per input, a property checks a rule across many values in a domain:

~~~text
With min <= max:

1. min <= clamp(x, min, max) <= max

2. clamp(clamp(x, min, max), min, max)
   == clamp(x, min, max)

3. If a <= b then
   clamp(a, min, max) <= clamp(b, min, max)

4. If min <= x <= max then
   clamp(x, min, max) == x
~~~

Other categories of properties:

| Property Kind | Description |
|---|---|
| **Idempotence** | f(f(x)) = f(x) |
| **Monotonicity** | Ordered inputs yield correspondingly ordered outputs |
| **Round-trip** | deserialize(serialize(x)) preserves essential information |
| **Commutativity** | f(a,b) = f(b,a), only for commutative operations |
| **Associativity** | f(f(a,b),c) = f(a,f(b,c)), if associative |
| **Metamorphic** | Transforming inputs yields a predictable relationship between outputs |
| **State invariant** | After every valid operation, state still satisfies constraints |

**An implementation that always returns min can still pass the "result within interval" property.** Therefore, you also need the property preserving interior values and known directed tests.

## 20. Property-Based Testing Workflow

**Property-based testing** turns a general rule into practical tests:

1. Identify the **valid data domain**.
2. Define an **Arbitrary/generator** producing inputs inside that domain.
3. Write the **property/oracle** from the contract.
4. Execute the property many times with generated data.
5. On failure, record the **counterexample**.
6. Use **shrinking** to find a simpler case, if supported by the framework.
7. Turn the counterexample into a **deterministic regression test**.
8. Keep running the property after fixing the bug.

~~~mermaid
flowchart TD
    A["Property + data domain"] --> B["Generator"]
    B --> C["Generated values"]
    C --> D["Invoke code under test"]
    D --> E{"Invariant holds?"}
    E -->|"Yes"| F["Generate next data"]
    E -->|"No"| G["Counterexample"]
    G --> H["Shrink / minimize"]
    H --> I["Save seed + regression case"]
~~~

PBT is **data-driven testing**, **not a mathematical proof**. Even if a property passes a thousand tries, that does not prove it holds for every value in the domain.

## 21. Configuring jqwik Independently from JUnit 6

This is a **separate build.gradle configuration** for jqwik **1.10.2**, based on the JUnit Platform 1.14.x line referenced by jqwik's documentation:

~~~groovy
plugins {
    id 'java'
}

repositories {
    mavenCentral()
}

dependencies {
    testImplementation('net.jqwik:jqwik:1.10.2')
    testRuntimeOnly('org.junit.platform:junit-platform-launcher:1.14.4')
}

tasks.named('test', Test) {
    useJUnitPlatform()
}
~~~

**Do not paste this configuration directly into the JUnit Jupiter 6.1.3 configuration from section 5.** If a project needs both parameterized and property tests simultaneously, choose a compatible set of engine/Platform versions supported by the maintainers, then inspect the dependency graph and run tests. One option aligned with jqwik 1.10.2 docs is the Jupiter 5.14.x branch on Platform 1.x if Jupiter is needed in the same runtime; alternatively, wait for a PBT engine release confirmed to support JUnit Platform 6.

The property code below uses jqwik's **boolean properties**, so it does not import Jupiter's Assertions or implicitly introduce cross-Platform-line dependencies.

## 22. @Property and @ForAll

The simplest jqwik test:

~~~java
package example;

import net.jqwik.api.ForAll;
import net.jqwik.api.Property;

class ClampSimpleProperties {
    @Property(tries = 300)
    boolean alwaysWithinZeroAndTen(@ForAll int value) {
        int result = RangeLimiter.clamp(value, 0, 10);

        return result >= 0 && result <= 10;
    }
}
~~~

- **@Property** declares a property executed by the jqwik engine.
- **@ForAll int value** requests generated inputs for the parameter.
- **boolean true** means the property holds; **false** falsifies it.
- **tries = 300** sets the attempt budget under current generator rules.

jqwik typically defaults to **1,000 tries** if unconfigured, though actual checks can be influenced by assumptions, generation strategy, or exhaustive generation for small domains.

**A property holds only when generated inputs lie within the domain for which the property is stated.** For example, if a function requires min <= max, do not let the generator produce min > max and expect the function to return a value instead of throwing.

## 23. @Provide and Arbitrary for Constrained Data Generation

For properties requiring two endpoints with **min <= max**, a clean approach is generating two endpoints and sorting them inside the generator:

~~~java
package example;

import net.jqwik.api.Arbitraries;
import net.jqwik.api.Arbitrary;
import net.jqwik.api.Combinators;
import net.jqwik.api.ForAll;
import net.jqwik.api.Property;
import net.jqwik.api.Provide;

class RangeLimiterProperties {
    record Range(int min, int max) {}

    @Provide
    Arbitrary<Range> ranges() {
        Arbitrary<Integer> endpoints =
            Arbitraries.integers().between(-1000, 1000);

        return Combinators.combine(endpoints, endpoints)
            .as((a, b) -> new Range(
                Math.min(a, b),
                Math.max(a, b)
            ));
    }

    @Property(tries = 500)
    boolean outputAlwaysInRange(
            @ForAll int value,
            @ForAll("ranges") Range range) {

        int actual = RangeLimiter.clamp(
            value, range.min(), range.max()
        );

        return range.min() <= actual && actual <= range.max();
    }

    @Property(tries = 500)
    boolean clampingTwiceChangesNothing(
            @ForAll int value,
            @ForAll("ranges") Range range) {

        int once = RangeLimiter.clamp(
            value, range.min(), range.max()
        );

        int twice = RangeLimiter.clamp(
            once, range.min(), range.max()
        );

        return once == twice;
    }

    @Property(tries = 500)
    boolean lowerBoundSaturates(
            @ForAll("ranges") Range range) {

        // min >= -1000 so subtracting 1 is safe.
        int below = range.min() - 1;

        return RangeLimiter.clamp(
            below, range.min(), range.max()
        ) == range.min();
    }

    @Property(tries = 500)
    boolean interiorValueIsPreserved(
            @ForAll("ranges") Range range) {

        int middle = range.min()
            + (range.max() - range.min()) / 2;

        return RangeLimiter.clamp(
            middle, range.min(), range.max()
        ) == middle;
    }
}
~~~

Explanation:

- **Arbitraries.integers().between(-1000, 1000)** bounds the numeric domain.
- **Combinators.combine** pairs generated values into a domain object.
- **@Provide** defines the source referenced by **@ForAll("ranges")**.
- **Range** is a record representing a valid interval.
- The additions/subtractions in the example cannot overflow because the generator is bounded to [-1000,1000].

No database, network, or real clock is needed. Generators should be as pure as possible so replay and shrinking stay reliable.

## 24. Metamorphic Tests and Monotonicity

One way to test without knowing the exact output is checking the relationship between outputs of two related inputs.

For clamp, if **a <= b** then:

~~~text
clamp(a, min, max) <= clamp(b, min, max)
~~~

Add the following method to **RangeLimiterProperties** in section 23:

~~~java
@Property(tries = 500)
boolean clampingIsMonotonic(
        @ForAll int first,
        @ForAll int second,
        @ForAll("ranges") Range range) {

    int lower = Math.min(first, second);
    int higher = Math.max(first, second);

    int left = RangeLimiter.clamp(
        lower, range.min(), range.max()
    );

    int right = RangeLimiter.clamp(
        higher, range.min(), range.max()
    );

    return left <= right;
}
~~~

This is a **metamorphic relation**: transforming inputs in a controlled way and comparing two outputs.

Other examples:

| Feature | Checkable Relation |
|---|---|
| Text normalization | normalize(normalize(s)) = normalize(s) |
| Sorting | Sorting a second time does not change the result |
| Serialize/deserialize | Round-trip value is equivalent per contract |
| Sets | Adding an already-present element leaves the set unchanged |
| Pagination over a fixed snapshot | Combining pages neither drops nor duplicates data |
| Permission filtering | Reducing permissions never yields a larger accessible set |

Do not assume any of these relations holds if the business domain lacks that invariant. For instance, division, rounded currency, or pagination over live mutating data each have specific conditions.

## 25. Shrinking: From Cryptic Failures to Small Counterexamples

When a property fails, jqwik can attempt to reduce input size or complexity:

~~~text
Initial input:
  list = [45, -1002, 8, 0, 11, 6, 9, ...]

After shrinking (illustrative):
  list = [-1]

Hypothesis: code mishandles negative elements.
~~~

Shrinking can shorten lists, push integers toward 0, shorten strings, or simplify structures according to the Arbitrary's rules.

**Shrinking is not guaranteed to find the global minimum input.** Results depend on generator domain, data structure, arbitrary combinators, bug determinism, and shrinking budget. A racy or network-dependent test can prevent shrinking from reproducing consistently.

Do not write a custom Arbitrary with a non-shrinkable generator and still expect framework-grade structural minimization.

## 26. Recording Seeds, Replaying, and Keeping Regression Cases

When jqwik reports a counterexample, record:

- Property name and minimized input.
- Reported seed.
- Versions of jqwik, JUnit Platform, and JDK.
- Relevant generator/configuration details.
- Environmental conditions affecting the failure.

Useful workflow:

1. Replay using the framework's **seed** and configuration to reproduce.
2. Inspect whether the shrunk counterexample reveals the true failing condition.
3. Write a **fixed-data test** with that counterexample.
4. Confirm the fixed test fails before fixing the code.
5. Fix the defect and verify both directed test and property pass.
6. Keep the regression test permanently even if generators change later.

A seed does not guarantee replay if the generator, framework, or external data changes. A **fixed failure case** preserves knowledge far more durably than a lone seed string.

Never use unrecorded random seeds and shrug off "CI is occasionally red"; non-reproducible tests slow down investigation.

## 27. Avoiding Generators That Discard Too Many Samples

A poor approach:

~~~java
// Illustrating an anti-pattern in jqwik.
@Property
boolean validRanges(
        @ForAll int min,
        @ForAll int max) {

    Assume.that(min >= 0 && max <= 100 && min <= max);

    return RangeLimiter.clamp(50, min, max) <= max;
}
~~~

This snippet requires importing **net.jqwik.api.Assume** and the annotations; it is not a complete standalone example.

Because **@ForAll int** generates across a huge range, almost every pair is rejected by Assume. The framework may **discard** too many samples and fail to execute enough valid cases.

Better: build **Arbitrary<Range>** directly as in section 23. Filtering can be reasonable when the exclusion condition is rare, but structured generators usually express the domain more cleanly and shrink more effectively.

## 28. Properties Do Not Replace Fixed Boundary Tests

A thousand tries might still miss:

- **Integer.MIN_VALUE** or **Integer.MAX_VALUE**.
- A string of exactly 1,024 UTF-8 bytes.
- **Feb 29** of a leap year.
- A date with a DST transition right on the gap/overlap hour.
- An input with min == max in a specific configuration.
- A tiny compressed file that expands past hundreds of MB.
- Cancellation arriving right as a task finishes.

PBT frameworks may inject edge cases during generation, but you must not rely on probability to ensure every rare case appears in every run.

Combine:

- **Directed boundary tests** that always run.
- **PBT** to explore wide input domains.
- **Regression tests** preserving past failures.
- **Integration tests** verifying I/O and framework boundaries.
- **Stress/concurrency tests** for scheduling risks.

## 29. Overflow Can Falsify an Intuitively True Property

Statement:

~~~text
For every int x: Math.abs(x) >= 0.
~~~

Sounds mathematically true, yet fails for **int**:

~~~java
int value = Integer.MIN_VALUE;

System.out.println(value);           // -2147483648
System.out.println(Math.abs(value)); // -2147483648
~~~

The absolute value of **Integer.MIN_VALUE** cannot be represented as a non-negative `int`. Overflow here leaves the result negative.

Lesson: before writing a property, specify the **numeric type, overflow policy, and input domain**. A property may hold for **BigInteger** yet fail for `int`/`long` when representation limits are exceeded.

A PBT generator might not hit `MIN_VALUE` within a small budget. Keep directed tests to catch this reliably.

## 30. When Not Using a PBT Engine: Seeded Random Tests

JDK's **SplittableRandom** can produce inputs with a reproducible seed. A JUnit `@Test` looping over many samples is still helpful:

~~~java
package example;

import java.util.SplittableRandom;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertTrue;

class SeededExplorationTest {
    @Test
    void generatedValuesRemainWithinBounds() {
        long seed = 20261127L;
        SplittableRandom random = new SplittableRandom(seed);

        for (int caseIndex = 0; caseIndex < 10_000; caseIndex++) {
            int a = random.nextInt(-1000, 1001);
            int b = random.nextInt(-1000, 1001);
            int min = Math.min(a, b);
            int max = Math.max(a, b);
            int value = random.nextInt();

            int result = RangeLimiter.clamp(value, min, max);

            assertTrue(
                min <= result && result <= max,
                "seed=" + seed + ", case=" + caseIndex
                    + ", input=" + value + ", min=" + min
                    + ", max=" + max + ", result=" + result
            );
        }
    }
}
~~~

**Limitation:** this test has no automatic shrinking engine; distribution and special cases are entirely your responsibility. On failure, the message includes the seed and input so you can extract a concrete test.

**Do not rely on Java's assert keyword** when you cannot guarantee the JVM runs with **-ea**; prefer JUnit Assertions or returning boolean in `@Property`.

## 31. Floating-Point and BigDecimal Boundaries

For **double**, consider:

- **NaN**: normal comparisons behave differently from finite numbers.
- **Positive/negative infinity**.
- **-0.0 and +0.0**.
- Values near floating-point representation boundaries.
- Accumulated rounding error and rounding rules.

Do not compare complex floating-point results with strict equality if the contract only requires accuracy within a tolerance. At the same time, **do not pick an arbitrary epsilon** to hide bugs.

For currency, use **BigDecimal** with explicit scale and rounding rules:

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;

BigDecimal amount = new BigDecimal("10.005");

BigDecimal rounded = amount.setScale(
    2,
    RoundingMode.HALF_UP
);

System.out.println(rounded); // 10.01
~~~

Test near rounding boundaries such as 10.004, 10.005, 10.006, negative numbers, and varying scales. Never use **new BigDecimal(0.1)** to represent exact decimal digits entered by a user.

## 32. Time, Locale, and Unicode Boundaries

**Time:** month-end, leap years, DST, Instant deadlines. Use **Clock.fixed** for tests depending on the current time:

~~~java
import java.time.*;

Clock fixed = Clock.fixed(
    Instant.parse("2026-11-27T10:00:00Z"),
    ZoneOffset.UTC
);

Instant deadline = Instant.parse("2026-11-27T10:00:00Z");

boolean expired = !Instant.now(fixed).isBefore(deadline);
// true if being at the deadline counts as expired
~~~

**Locale:** number and date formatting can differ across **Locale.US**, **vi-VN**, and default CI environments. Pass Locale/ZoneId explicitly when relevant to the test.

**Unicode:** `String.length` counts UTF-16 code units; **codePointCount** counts code points; UTF-8 byte length is yet another measure. An emoji or accented Vietnamese character can cause these counts to diverge.

PBT for strings/dates/times needs generators **matching realistic data**, not just ASCII strings or timezone-less random timestamps.

## 33. Stateful Testing: Checking Sequences of Actions

Many systems are stateful, so testing a single call in isolation is insufficient.

Account example:

~~~text
Initial balance: 100
deposit(50) → 150
withdraw(20) → 130
withdraw(130) → 0
withdraw(1) → rejected, balance unchanged
~~~

Possible properties:

- Balance remains non-negative after every accepted operation.
- Rejected operations leave state unchanged.
- Transfers between two accounts preserve total balance if there are no fees.
- Running the same command sequence from the same initial state yields consistent results.
- A command with an idempotency key does not execute duplicate writes per contract.

Stateful PBT uses a reference **model** and a generator for a **sequence of actions**. Generating independent actions blindly is not enough, because many actions are only valid in certain states.

For database-backed systems, separate model-level tests from integration tests exercising real transactions and infrastructure.

## 34. Property Tests and Concurrency

Running a property over many inputs does not automatically detect all race conditions, because concurrency defects depend on **thread interleavings**, not just parameter values.

For instance, multiple threads executing **counter++** on unsynchronized state can lose updates.

When testing concurrency:

1. Clearly define invariants such as no lost updates or no duplicates.
2. Use **CountDownLatch**, **Future.get(timeout)**, barriers, or suitable synchronization primitives.
3. Never use **Thread.sleep** to assume another thread has already run.
4. Test cancellation, interruption, timeouts, and resource cleanup.
5. Run under varied load when needed, without treating a single green run as proof of thread safety.
6. For tricky Memory Model cases, consider specialized concurrency testing tools.

PBT input generation can help vary operation sequences, but it does not replace controlling and observing execution schedules.

## 35. Tests Must Be Independent and Failure Reports Useful

A good parameterized invocation should clearly show:

- Which case failed.
- Input and expected/actual.
- Violated invariant/contract.
- How to reproduce, if generated data.
- Which data can be logged safely without exposing sensitive information.

~~~java
@ParameterizedTest(name = "case {index}: value={0}")
@CsvSource({
    "-11, -10, 10, -10",
    "11, -10, 10, 10"
})
void reportsUsefulFailure(
        int input, int min, int max, int expected) {

    assertEquals(
        expected,
        RangeLimiter.clamp(input, min, max),
        "Incorrect clamp result for input=" + input
    );
}
~~~

This snippet requires the matching JUnit imports as shown in the full test classes.

**Preventing flaky tests:** do not share mutable static state across cases, do not rely on execution order, do not call live APIs in unit tests, do not rely on real time or default timezones, and properly close executors/files/sockets and reset fixtures.

Parameterized tests **do not automatically isolate** external resources. If parallel execution is enabled, verify thread safety of data and configuration.

## 36. Coverage and Mutation Testing

**Line coverage** indicates which code executed; it does not guarantee code was verified by proper assertions.

~~~java
@Test
void lowValueTest() {
    RangeLimiter.clamp(100, 0, 10);
    // No assertion: even if the result is wrong, the test still passes.
}
~~~

**Mutation testing** introduces small changes in production code (flipping operators, dropping branches, altering conditions, etc.) to see whether tests catch the discrepancies. In Java, **PIT** is a current mutation testing tool whose compatibility with your specific JDK/build must be checked.

A weak test suite with high coverage can fail to detect changing **<=** to **<** or removing invalid-range checks. **Boundary tests + properties + mutation signals** evaluate quality far better than chasing line-execution percentages alone.

## 37. Capstone Example: JUnit Suite for RangeLimiter

Minimal layout:

~~~text
project/
├── build.gradle
└── src/
    ├── main/java/example/
    │   └── RangeLimiter.java
    └── test/java/example/
        ├── RangeLimiterTest.java
        └── SeededExplorationTest.java
~~~

**File src/test/java/example/RangeLimiterTest.java:**

~~~java
package example;

import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;
import org.junit.jupiter.params.provider.NullAndEmptySource;
import org.junit.jupiter.params.provider.ValueSource;

import static org.junit.jupiter.api.Assertions.*;

class RangeLimiterTest {
    @ParameterizedTest(name = "clamp case {index}: {0}")
    @CsvSource({
        "-2147483648, -10, 10, -10",
        "-11, -10, 10, -10",
        "-10, -10, 10, -10",
        "0, -10, 10, 0",
        "10, -10, 10, 10",
        "11, -10, 10, 10",
        "2147483647, -10, 10, 10",
        "5, 5, 5, 5"
    })
    void clampMatchesCases(
            int value, int min, int max, int expected) {
        assertEquals(
            expected,
            RangeLimiter.clamp(value, min, max)
        );
    }

    @ParameterizedTest
    @CsvSource({"10, 9", "1, 0", "-5, -6"})
    void invalidRangeFails(int min, int max) {
        assertThrowsExactly(
            IllegalArgumentException.class,
            () -> RangeLimiter.clamp(0, min, max)
        );
    }

    @ParameterizedTest
    @ValueSource(strings = {"A", "A-7", "AB123456", "A-------"})
    void validCodes(String value) {
        assertTrue(RangeLimiter.isValidCode(value));
    }

    @ParameterizedTest
    @NullAndEmptySource
    @ValueSource(strings = {" ", "\t", "a", "1ABC", "ABCDEFGHI", "A/B"})
    void invalidCodes(String value) {
        assertFalse(RangeLimiter.isValidCode(value));
    }
}
~~~

Use **RangeLimiter.java** from section 4 and **build.gradle** from section 5 to run this test suite in a prepared project.

**jqwik RangeLimiterProperties** in section 23 uses the **separate configuration from section 21**. Place classes from both tools in the same test runtime only after selecting compatible JUnit Platform and engine versions.

## 38. Common Mistakes and Fixes

| Mistake | Why It Is Dangerous | Fix |
|---|---|---|
| Testing only one normal value | Misses boundary conditions | Use partitions and boundary tables |
| Hundreds of cases from one partition | High cost, little added value | Choose data covering distinct risks |
| Using ValueSource for multiple coupled inputs | Hard to express expected results | CsvSource/MethodSource |
| Confusing null with empty in CSV | Test receives unintended input | Check quoting rules |
| Passing NullSource to int | Argument conversion failure | Use wrapper type or suitable source |
| Computing expected with SUT algorithm | Both can share the same bug | Derive oracle from contract, independent properties |
| PBT without recording seeds | Cannot reproduce failures | Save seed and counterexample |
| Generator discards too many samples | Few valid runs executed | Generate valid domain directly |
| Weak properties | Tests pass even on broken code | Add multiple independent invariants |
| PBT without fixed boundary tests | Rare cases may not appear | Directed boundary tests |
| Assuming shrinking is globally optimal | May miss complex failures | Understand shrink strategies and domains |
| Mixing JUnit 6 and jqwik Platform 1.x arbitrarily | Runtime/dependency conflicts | Select a compatible set of versions |
| Shared mutable fixtures | Flaky, order-dependent | Independent setup/reset |
| Using system clock when testing expiry | Fails depending on CI execution time | Inject Clock |
| Using live network in unit tests | Unstable and slow | Fakes/stubs; separate integration tests |
| Running unbounded random tries in CI | Unpredictable cost | Fixed tries/time budget |
| Treating coverage alone as quality | Assertions may check nothing | Mutation and property/boundary tests |
| Not keeping PBT counterexamples | Bugs can resurface | Add permanent regression tests |

## 39. Practice Exercises

**Exercise 1 — Integer boundaries:** Write a function accepting `pageSize` from 1 to 100; create at least seven inputs around both boundaries and use `@CsvSource` with explicit expected values.

**Exercise 2 — Null, empty, blank:** Use `@NullAndEmptySource` and `ValueSource` to validate a technical identifier. Explain the difference among the three input categories.

**Exercise 3 — MethodSource:** Test shipping fees based on weight, region, and service tier. Use multiple `Arguments.of` entries with expected outputs and case descriptions.

**Exercise 4 — CSV resource:** Move a test table to `resources`, add cases containing commas and empty strings; observe `CsvFileSource` quoting semantics.

**Exercise 5 — Clamp properties:** Create `Arbitrary<Range>` and check within-bounds, idempotence, monotonicity, and preservation of interior points.

**Exercise 6 — Overflow counterexample:** Test `Math.abs(Integer.MIN_VALUE)`; distinguish mathematical properties from `int` behavior.

**Exercise 7 — Unicode:** For a display name capped at 30 code points and 120 UTF-8 bytes, write tests covering Vietnamese characters, emoji, and combining marks.

**Exercise 8 — Time:** Use `Clock.fixed` to test expiration exactly at deadline, before, and after; add month-end and DST boundaries when relevant to the domain.

**Exercise 9 — Stateful:** Generate sequences of `add`/`remove` item calls on a shopping cart; verify non-negative quantities and that failed operations do not alter state.

**Exercise 10 — Suite evaluation:** Find a method with existing coverage but weak assertions; add directed boundaries and an independent property, then run mutation testing in an allowed environment.

## 40. Quality Checklist Before Merge

- [ ] Tests are derived from the **contract**, not copied from implementation into expected values.
- [ ] Partitions cover valid/invalid/missing/special inputs.
- [ ] Min, max, just inside, and just outside boundaries are tested where possible.
- [ ] Null/empty/blank and Unicode are tested if permitted by the domain.
- [ ] Appropriate Value/Csv/Method/CsvFile source is chosen.
- [ ] Quoting/null conventions of CsvSource and CsvFileSource are understood.
- [ ] Null is never passed to primitive parameters.
- [ ] Negative tests check exact exception/error contracts.
- [ ] Properties have well-defined domains and meaningful invariants.
- [ ] Generators produce valid data without excessive discards.
- [ ] Tries/time budgets are bounded for CI.
- [ ] Seed, minimized input, and environment details are saved on property failures.
- [ ] Counterexamples are converted into fixed regression tests.
- [ ] PBT is not treated as a substitute for boundary testing.
- [ ] Fixed clocks and explicit locales/ZoneIds are used for date/time tests.
- [ ] No shared mutable state or hidden test ordering exists.
- [ ] Unit tests do not depend on live production services.
- [ ] Separate integration/concurrency tests exist according to risk.
- [ ] Versions of JUnit Platform, engines, and PBT frameworks are aligned.
- [ ] Failure reports include case, input, and expected/actual without leaking secrets.
- [ ] Coverage and mutation scores serve only as supplementary signals.
- [ ] CI runs on project-supported JDK and build tools.

**Conclusion:** Parameterized tests express **intentional examples and boundary values**, whereas PBT verifies **invariants across many generated inputs** and finds easier-to-analyze counterexamples via shrinking. An effective combination for Java 27 code uses independent oracles, domain-accurate generators, regression tests for discovered bugs, and consistent test engine version management. A good test suite does not just pass—it catches failures whenever the contract is broken.

## References

- [JUnit 6.1.3 — Parameterized Classes and Tests](https://docs.junit.org/6.1.3/writing-tests/parameterized-classes-and-tests.html): @ParameterizedTest, @ValueSource, @CsvSource, @MethodSource, @NullAndEmptySource, and argument conversion.
- [JUnit 6.1.3 — Build Support](https://docs.junit.org/6.1.3/running-tests/build-support.html): Gradle configuration, BOM, Jupiter aggregator, Platform launcher.
- [JUnit 6.1.3 — Overview](https://docs.junit.org/6.1.3/overview.html): JUnit Platform/Jupiter/Vintage and supported Java runtimes.
- [JUnit 6.1.3 — Release Notes](https://docs.junit.org/6.1.3/release-notes): stable release, changes, and release notes.
- [JUnit 6.1.3 — CsvSource API](https://docs.junit.org/6.1.3/api/org.junit.jupiter.params/org/junit/jupiter/params/provider/CsvSource.html): quoting, null, empty, delimiter.
- [JUnit 6.1.3 — CsvFileSource API](https://docs.junit.org/6.1.3/api/org.junit.jupiter.params/org/junit/jupiter/params/provider/CsvFileSource.html): CSV file source and quote settings.
- [jqwik 1.10.2 — User Guide](https://jqwik.net/docs/1.10.2/user-guide.html): @Property, Arbitrary, @ForAll, @Provide, shrinking, seed, stateful properties.
- [jqwik — Release Notes](https://jqwik.net/release-notes.html): versions and runtime compatibility.
- [Java SE 27 — SplittableRandom](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/SplittableRandom.html): seeded random data.
- [Java SE 27 — Math](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Math.html): Math.min, Math.max, Math.abs, and boundary handling.
- [Java SE 27 — Clock](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/time/Clock.html): deterministic clocks for unit tests.
- [PIT — Mutation Testing for Java](https://pitest.org/): evaluating a test suite's fault-detection strength.
