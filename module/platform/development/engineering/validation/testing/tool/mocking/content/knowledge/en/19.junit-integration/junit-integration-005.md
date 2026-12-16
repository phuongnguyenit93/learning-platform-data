# `@MethodSource` and Separating Test Data from Mock Creation

In the **JUnit Integration** chapter of module `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`, we practice using **test doubles** and **Mockito** to isolate dependencies in Java unit tests: creating stubs, using argument matchers, `verify`, and `ArgumentCaptor`. When multiple data sets need to exercise the **same behavior**, JUnit Jupiter provides `@ParameterizedTest` combined with `@MethodSource` to avoid writing nearly identical tests over and over.

An important design decision is **never mixing parameterized data sources with mock creation and stubbing configuration**. A `@MethodSource` provider should describe input scenarios and expected outcomes; the test method itself receives or prepares mocks for each execution, configures collaborators, runs the real SUT, and makes assertions. This keeps test cases independent, free of shared state, and resilient to refactoring.

> **Guiding rule:** `@MethodSource` supplies **scenario data**; `MockitoExtension` manages **per-invocation mocks**; and `@ParameterizedTest` runs **Arrange–Act–Assert** against the real SUT.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Use `@ParameterizedTest` and `@MethodSource` with a factory returning `Stream<Arguments>` to test multiple JUnit 5 cases.
2. Distinguish input/expected data from Mockito mechanics such as `@Mock`, `when`, and `verify`.
3. Place stubbing **inside the test method** so each data set configures only the collaborators it actually needs.
4. Understand the lifecycle of `@BeforeEach`, `MockitoExtension`, and mocks when a parameterized test runs multiple times.
5. Avoid data sources with side effects, streams containing reused mocks, shared mutable objects, `UnnecessaryStubbingException`, and assertions that copy expected formulas from SUT logic.
6. Know when `@MethodSource` makes more sense than `@ValueSource`/`@CsvSource` and when to split tests instead of building one giant parameter table.

## 2. Why Separate Data from Mocks?

Suppose a shipping quote service needs to test three zones or three weight tiers. There are two kinds of things to prepare:

- **Scenario data:** order ID, shipping zone, weight, base fee returned by the external gateway, expected total fee, and test case description.
- **Test environment:** the real SUT, mock `RateGateway`, mock `QuotePublisher`, and the per-case stubbing/verification rules.

If a `@MethodSource` factory both builds data and calls `mock(...)` and `when(...)`, the data becomes coupled to a live object carrying interaction history, stubbings, strictness state, and a hard-to-control lifecycle. JUnit may also evaluate the data source at a different time than fixture initialization for individual test invocations.

Separating the two responsibilities makes execution flow easy to follow:

```mermaid
flowchart TD
    D["static @MethodSource factory<br/>Produces pure data rows"] --> P["JUnit @ParameterizedTest<br/>One invocation per row"]
    P --> M["MockitoExtension + @BeforeEach<br/>Dedicated mocks and SUT for current run"]
    M --> A["Arrange<br/>Stub collaborators from data row"]
    A --> X["Act<br/>Run real SUT logic"]
    X --> V["Assert / verify<br/>Outcome and business interactions"]
```

The **SUT** is the real object under test; a **collaborator** is a dependency the SUT calls. A Mockito mock can act as a **stub** when returning rates and as a **mock/test spy** when the test verifies calls. `@MethodSource` is not itself a test double: it is simply how JUnit feeds data into a test.

## 3. Core Syntax of @MethodSource

A brief pattern:

```java
import java.util.stream.Stream;

import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.Arguments;
import org.junit.jupiter.params.provider.MethodSource;

import static org.junit.jupiter.api.Assertions.assertEquals;

class BasicMethodSourceTest {
    @ParameterizedTest(name = "[{index}] {0}")
    @MethodSource("additionCases")
    void addsTwoNumbers(String scenario, int left, int right, int expected) {
        assertEquals(expected, Math.addExact(left, right));
    }

    static Stream<Arguments> additionCases() {
        return Stream.of(
                Arguments.of("positive values", 2, 3, 5),
                Arguments.of("negative value", -2, 3, 1),
                Arguments.of("zero boundary", 0, 0, 0)
        );
    }
}
```

This snippet demonstrates JUnit alone, without Mockito yet. Each `Arguments.of(...)` provides one set of values for the test parameters, **matching in count and order**. JUnit invokes the test multiple times, consuming one row of data each time.

| Element | Role | Notes |
| --- | --- | --- |
| `@ParameterizedTest` | Marks a test that runs over multiple parameter sets. | Uses API from `junit-jupiter-params`. |
| `@MethodSource("additionCases")` | Specifies the factory providing arguments. | If omitted, JUnit searches for a factory matching the test method name. |
| `static Stream<Arguments> additionCases()` | Returns data sets to JUnit. | Normally must be `static` under the default test instance lifecycle. |
| `Arguments.of(...)` | Bundles values for a single run. | Order must match the test method signature. |
| `name = "[{index}] {0}"` | Displays index and scenario name in reports. | `{0}` refers to the first argument, not a Java parameter name. |

For data sources in another class, `@MethodSource` also supports a fully qualified factory reference such as `"com.example.testing.QuoteCases#validQuotes"`; external factories must be suitable `static` methods. Do not pick an external source just to share mocks across test classes: sharing **pure data** is fine, while sharing **live Mockito fixtures** undermines isolation.

### Using the right JUnit dependencies

In practice you need **JUnit Jupiter API**, **JUnit Jupiter Params**, and the corresponding engine; with Mockito you also add `mockito-core` and `mockito-junit-jupiter` (at compatible versions). Having only `junit-jupiter-api` without `junit-jupiter-params` will prevent `@ParameterizedTest` or `@MethodSource` from compiling.

## 4. Java 17 SUT: Shipping Quote via an External Gateway

Let's use a running example to clearly separate where mocks are needed from where data is needed. `ShippingQuoteService` takes an order, zone, and weight; queries a base fee from a gateway; and adds a **2,500 VND handling fee**. If the input is invalid or the gateway returns a negative fee, the service **must not publish a quote**.

These types can live in separate Java files in the same package:

```java
interface RateGateway {
    long baseFeeVnd(String zone, int weightKg);
}

interface QuotePublisher {
    void publish(ShippingQuote quote);
}

record ShippingQuote(
        String orderId,
        String zone,
        int weightKg,
        long totalFeeVnd) {}

final class ShippingQuoteService {
    private static final long HANDLING_FEE_VND = 2_500L;

    private final RateGateway rates;
    private final QuotePublisher publisher;

    ShippingQuoteService(RateGateway rates, QuotePublisher publisher) {
        this.rates = rates;
        this.publisher = publisher;
    }

    ShippingQuote quote(String orderId, String zone, int weightKg) {
        if (orderId == null || orderId.isBlank()
                || zone == null || zone.isBlank()
                || weightKg <= 0) {
            throw new IllegalArgumentException("Invalid shipment");
        }

        long baseFee = rates.baseFeeVnd(zone, weightKg);
        if (baseFee < 0) {
            throw new IllegalStateException("Rate unavailable");
        }

        long totalFee = Math.addExact(baseFee, HANDLING_FEE_VND);
        ShippingQuote quote = new ShippingQuote(
                orderId, zone, weightKg, totalFee);
        publisher.publish(quote);
        return quote;
    }
}
```

**Roles of each object:**

- `ShippingQuoteService` is the **real SUT**; fee addition and blocking publication on error still execute for real.
- `RateGateway` is the **stubbed collaborator**: each test case decides what base fee the external gateway returns.
- `QuotePublisher` is the **verified collaborator**: tests check whether the quote was sent or blocked.
- `ShippingQuote` is a **real record**: uses value-based `equals`; no need to mock or spy a record.
- Numbers and strings in `Arguments.of(...)` are **test data**, not mocks.

## 5. Complete `@ParameterizedTest` Class with `MockitoExtension`

The following example integrates JUnit 5 and Mockito. Place `ShippingQuoteServiceTest.java` in the same package as the production code:

```java
import java.util.stream.Stream;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.extension.ExtendWith;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.Arguments;
import org.junit.jupiter.params.provider.MethodSource;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class ShippingQuoteServiceTest {
    @Mock RateGateway rates;
    @Mock QuotePublisher publisher;

    private ShippingQuoteService sut;

    @BeforeEach
    void setUp() {
        // Initialize the real SUT for the current execution.
        sut = new ShippingQuoteService(rates, publisher);
    }

    @ParameterizedTest(name = "[{index}] {0}")
    @MethodSource("validQuoteCases")
    void quotesUseTheRateForEachCase(
            String scenario,
            String orderId,
            String zone,
            int weightKg,
            long baseFeeVnd,
            long expectedTotalVnd) {

        // Arrange: stub specifically for this run's data set.
        when(rates.baseFeeVnd(zone, weightKg))
                .thenReturn(baseFeeVnd);

        // Act: execute real logic.
        ShippingQuote actual = sut.quote(orderId, zone, weightKg);

        // Assert: expected total is precomputed test data.
        ShippingQuote expected = new ShippingQuote(
                orderId, zone, weightKg, expectedTotalVnd);
        assertEquals(expected, actual);

        // Verify business-meaningful interactions.
        verify(rates).baseFeeVnd(zone, weightKg);
        verify(publisher).publish(expected);
    }

    static Stream<Arguments> validQuoteCases() {
        // Data only: never create mocks or call when(...).
        return Stream.of(
                Arguments.of(
                        "city, one kg",
                        "ORD-1", "CITY", 1, 9_000L, 11_500L),
                Arguments.of(
                        "remote, three kg",
                        "ORD-2", "REMOTE", 3, 27_000L, 29_500L),
                Arguments.of(
                        "zero base fee is allowed",
                        "ORD-3", "CITY", 2, 0L, 2_500L)
        );
    }

    @ParameterizedTest(name = "[{index}] {0}")
    @MethodSource("invalidRequestCases")
    void rejectsInvalidRequestsWithoutUsingCollaborators(
            String scenario,
            String orderId,
            String zone,
            int weightKg) {

        // Do not stub gateway: validation must run before any I/O.
        IllegalArgumentException error = assertThrows(
                IllegalArgumentException.class,
                () -> sut.quote(orderId, zone, weightKg));
        assertEquals("Invalid shipment", error.getMessage());
        verifyNoInteractions(rates, publisher);
    }

    static Stream<Arguments> invalidRequestCases() {
        return Stream.of(
                Arguments.of("null order", null, "CITY", 1),
                Arguments.of("blank order", " ", "CITY", 1),
                Arguments.of("null zone", "ORD-4", null, 1),
                Arguments.of("blank zone", "ORD-4", "  ", 1),
                Arguments.of("zero weight", "ORD-4", "CITY", 0),
                Arguments.of("negative weight", "ORD-4", "CITY", -1)
        );
    }

    @ParameterizedTest(name = "[{index}] {0}")
    @MethodSource("unavailableRateCases")
    void negativeGatewayRateMustNotBePublished(
            String scenario,
            String zone,
            int weightKg,
            long baseFeeVnd) {

        // Arrange: on this branch the gateway IS called.
        when(rates.baseFeeVnd(zone, weightKg))
                .thenReturn(baseFeeVnd);

        // Act + Assert
        IllegalStateException error = assertThrows(
                IllegalStateException.class,
                () -> sut.quote("ORD-5", zone, weightKg));
        assertEquals("Rate unavailable", error.getMessage());

        // Gateway was queried, but an invalid quote must not be published.
        verify(rates).baseFeeVnd(zone, weightKg);
        verifyNoInteractions(publisher);
    }

    static Stream<Arguments> unavailableRateCases() {
        return Stream.of(
                Arguments.of("negative base fee", "CITY", 1, -1L),
                Arguments.of("remote rate unavailable", "REMOTE", 3, -50L)
        );
    }
}
```

**Three test groups have three distinct contracts:**

1. **Success:** given a known base fee, the SUT must add 2,500 VND, return the exact `ShippingQuote`, and publish that exact payload via the publisher.
2. **Invalid input:** the SUT must throw `IllegalArgumentException` **before calling** either the rate gateway or the publisher. This group needs no stubbing.
3. **Gateway returns negative fee:** the gateway is called and stubbed to return a negative number; the SUT must throw `IllegalStateException` and **not publish a quote**.

**Note on `scenario`:** the first parameter is included so the test case name renders nicely via `{0}`. It is a documentation label, not an SUT argument. `expectedTotalVnd` values are stated explicitly rather than calculated by calling the algorithm under test.

## 6. Why Are Mocks Created for Each Parameter Invocation?

Under standard JUnit Jupiter settings, the default test instance lifecycle is **`PER_METHOD`**. A parameterized test with three data rows runs as three separate test invocations. In each invocation:

1. JUnit obtains one data set from `@MethodSource`.
2. JUnit/`MockitoExtension` prepares the invocation's environment: `@Mock` fields are initialized and `@BeforeEach` callbacks run.
3. The test method receives the current data row and configures `when(...)` on that invocation's mocks.
4. The SUT executes; `assertEquals`, `assertThrows`, and `verify` check the outcome.
5. After the invocation, the extension performs lifecycle cleanup and corresponding stubbing checks.

Do not rely on the **exact timing of when JUnit invokes or consumes the provider stream** to build Mockito resources. What tests should rely on is that each invocation has its fixture validly prepared **before the test method runs**, and that mock setup happens inside that invocation itself.

| Data Row | `@Mock rates` | `@Mock publisher` | Configuration |
| --- | --- | --- | --- |
| `CITY`, 1 kg | Mock for test run A | Mock for run A | Stubbed to return `9_000L`. |
| `REMOTE`, 3 kg | Mock for test run B | Mock for run B | Stubbed to return `27_000L`. |
| `CITY`, 2 kg | Mock for test run C | Mock for run C | Stubbed to return `0L`. |

Mocks **do not need to share instances** and must not carry row A's `verify` history into row B. This differs from creating a mock in a factory and passing that same object to multiple rows.

### What should `@BeforeEach` do?

`@BeforeEach` is well suited for instantiating the SUT and small real collaborators:

```java
@BeforeEach
void setUp() {
    sut = new ShippingQuoteService(rates, publisher);
}
```

**Do not** dump every stub for every scenario into `@BeforeEach`:

```java
// Anti-pattern: invalid-request tests will never call the gateway.
@BeforeEach
void setUp() {
    sut = new ShippingQuoteService(rates, publisher);
    when(rates.baseFeeVnd("CITY", 1)).thenReturn(9_000L);
    when(rates.baseFeeVnd("REMOTE", 3)).thenReturn(27_000L);
}
```

With strict stubbing, many test invocations will not use one or both stubs, resulting in warnings or `UnnecessaryStubbingException`. Stub **close to the Act step** inside each test method, matching the selected scenario.

## 7. Do Not Create Mocks Inside a `@MethodSource` Factory

Style to avoid:

```java
// ANTI-PATTERN — never pass live mocks as test data.
static Stream<Arguments> problematicCases() {
    RateGateway rates = mock(RateGateway.class);
    when(rates.baseFeeVnd("CITY", 1)).thenReturn(9_000L);

    return Stream.of(
            Arguments.of("CITY", 1, rates),
            Arguments.of("REMOTE", 3, rates)
    );
}
```

Why is this design risky?

- **Shared mock:** both rows hold the same `rates` object, including stubbings and invocation history. If JUnit executes multiple invocations out of order or in parallel, state gets mixed.
- **Loss of separation:** a method that should only supply data now knows how Mockito configures collaborators.
- **Hard to use strict stubbing:** the factory does not map cleanly to a per-invocation Mockito session.
- **Easy to mask missing data:** the `CITY` stub might be used unintentionally while the `REMOTE` case silently receives a default mock return instead of a valid rate.
- **Hard to reuse:** you cannot reuse that data set with an in-memory fake or a non-Mockito integration test.

Good style:

```java
// Source contains pure values only.
static Stream<Arguments> rateCases() {
    return Stream.of(
            Arguments.of("CITY", 1, 9_000L),
            Arguments.of("REMOTE", 3, 27_000L)
    );
}

// Inside @ParameterizedTest:
void quoteHasExpectedFee(String zone, int weightKg, long baseFee) {
    when(rates.baseFeeVnd(zone, weightKg)).thenReturn(baseFee);
    // Run SUT and assert per contract...
}
```

The `quoteHasExpectedFee` method in the final snippet is an **illustrative excerpt**, not a standalone JUnit test; running it requires `@ParameterizedTest`, `@MethodSource("rateCases")`, and the fixtures from the full class. The key point: the factory supplies **values**, not test doubles.

### Do not read the test's `@Mock` fields from a static source

Do not write a static factory that reads `rates` from the test class's `@Mock` field. Instance fields cannot be accessed directly from a `static` method, and more importantly, a data factory is not the proper phase to stub mocks for a specific test invocation. Adding `@TestInstance(PER_CLASS)` just so a factory can touch mock fields misuses that lifecycle mode.

## 8. `@MethodSource` Can Return Data Records to Reduce Parameter Ordering Mistakes

With many columns of the same type (`long baseFee` and `long expectedTotal`), `Arguments.of(...)` calls can be hard to read or easy to transpose. You can define a **test-case record**, completely independent of Mockito:

```java
record QuoteCase(
        String scenario,
        String orderId,
        String zone,
        int weightKg,
        long baseFeeVnd,
        long expectedTotalVnd) {}
```

The factory can return one record per invocation:

```java
static Stream<QuoteCase> quoteCaseObjects() {
    return Stream.of(
            new QuoteCase(
                    "city one kg", "ORD-1", "CITY", 1,
                    9_000L, 11_500L),
            new QuoteCase(
                    "remote three kg", "ORD-2", "REMOTE", 3,
                    27_000L, 29_500L)
    );
}
```

Another parameterized test can accept a single `QuoteCase`:

```java
@ParameterizedTest
@MethodSource("quoteCaseObjects")
void quoteFromRecordCase(QuoteCase data) {
    when(rates.baseFeeVnd(data.zone(), data.weightKg()))
            .thenReturn(data.baseFeeVnd());

    ShippingQuote actual = sut.quote(
            data.orderId(), data.zone(), data.weightKg());

    assertEquals(new ShippingQuote(
            data.orderId(), data.zone(),
            data.weightKg(), data.expectedTotalVnd()), actual);
    verify(publisher).publish(actual);
}
```

This is an **alternative variant** placed in a test class having the same `rates`, `publisher`, `sut`, and `@BeforeEach` as Section 5; to run it, add `QuoteCase` and the factory to the class. This approach still creates real data and does not mock the record. Using a record as a parameter also yields a helpful default `toString()` when JUnit displays arguments; if you want prettier names, configure the display format accordingly.

**Caution:** a record has final fields, yet provides only **shallow immutability**. If a test case holds a mutable `List` shared across rows, state contamination is still possible. Prefer immutable data and create fresh per-invocation data whenever mutation occurs.

## 9. Null Values, Types, and Stream Consumption Timing

### Nulls in `Arguments.of`

A factory can supply `null` for validation tests, such as `Arguments.of("null zone", "ORD-4", null, 1)` in the complete example. For a parameter set consisting of **a single null value**, avoid ambiguous varargs syntax:

```java
// Safe when you want a single argument whose value is null.
Arguments.of((Object) null)
```

Casting to `Object` signals **one null element**, rather than a null varargs array. JUnit also offers `@NullSource`, `@EmptySource`, and `@NullAndEmptySource` for simple single-parameter cases; you do not need `@MethodSource` just to pass a single null.

### Data types must match

For example, the factory returns `9_000L` for a `long` parameter. When overloads, generics, or conversions make types significant, use exact Java literals and types; do not rely on JUnit implicitly converting a `String` into a `long` unless an explicit converter applies.

`Stream<Arguments>` supports diverse types, yet every row must have the right number of arguments matching the test signature. If you change the test signature, update the factory right away; if there are many columns, a `QuoteCase` record reduces mistakes.

### Do not put mutable state inside a Stream

`Stream` uses **lazy evaluation**; parts of the pipeline may execute only when JUnit consumes the source. Therefore, do not write factories with side effects such as incrementing global counters, making network calls, opening DBs, or configuring mocks while assuming a fixed execution time.

A good factory returns deterministic data independent of test order. For file-backed data, construct it cleanly, respect resource lifecycles, and avoid letting tests write into shared files. Testing multiple inputs does not mean connecting to live external systems just to generate test data.

## 10. Expectations Independent of the SUT's Algorithm

An easily overlooked testing bug is computing `expectedTotalVnd` using the **SUT's own formula or helper** inside the factory:

```java
// Anti-pattern if this is the exact rule under test:
static Stream<Arguments> weakCases() {
    long baseFee = 9_000L;
    long expected = baseFee + ShippingQuoteService.HANDLING_FEE_VND;
    return Stream.of(
            Arguments.of("ORD-1", "CITY", 1, baseFee, expected)
    );
}
```

This snippet is a **conceptual anti-pattern**, not independently compilable code: in the SUT from Section 4, `HANDLING_FEE_VND` is `private`. Extracting or making that constant public solely for tests couples expectations to implementation details. If the business rule is adding 2,500 VND, state **11,500 VND** explicitly in the test case.

For complex rules, you can compute expectations from an **independent reference model**, such as a business specification table, rather than copying production logic into the data source. A shared bug in both the production formula and expectation formula will leave tests green.

### Include boundaries and error scenarios in data

A useful factory represents **equivalence classes and boundary values**:

| Group | Example Data | Expected Behavior |
| --- | --- | --- |
| Valid input | `CITY`, 1 kg, base fee `9_000L` | Returns total `11_500L` and publishes quote. |
| Zero base fee | `CITY`, 2 kg, fee `0L` | Total still equals handling fee `2_500L`, if contract permits. |
| Zero weight | `weightKg = 0` | `IllegalArgumentException`, no collaborator calls. |
| `null` zone | `zone = null` | Rejected before I/O. |
| Gateway returns negative fee | `baseFeeVnd = -1L` | `IllegalStateException`, no quote published. |
| Very large value | Near `long` limit | Requires overflow policy; in the example, `Math.addExact` throws `ArithmeticException`. |

Do not force all groups into a single parameterized test full of `if` branches. **Splitting contracts into separate test methods** (success, validation, gateway errors) improves readability and lets Mockito strict stubbing work clearly.

## 11. JUnit Lifecycle, `PER_CLASS`, and Parallel Execution

### Why can `PER_CLASS` cause confusion?

Under the default `PER_METHOD` setting, each invocation normally gets a fresh test instance; `@BeforeEach` and `MockitoExtension` prepare fixtures accordingly. JUnit does allow `@TestInstance(TestInstance.Lifecycle.PER_CLASS)` to reuse **one test instance** across invocations, which also allows non-static `@MethodSource` factories in the same class.

```java
@TestInstance(TestInstance.Lifecycle.PER_CLASS)
class PerClassExample {
    // One instance of the test class may be shared.
    // Be especially careful with mutable fields across invocations.
}
```

This is a lifecycle illustration, not a standalone test class. **Do not choose `PER_CLASS` merely to omit `static` on a `@MethodSource`.** When invocations share a test instance, custom mutable fields or shared counters can accumulate state, particularly under parallel execution. Even though `MockitoExtension` manages `@Mock`, never rely on shared field state to pass information across invocations.

### Avoid static mocks, shared mocks, and resets between invocations

A dangerous pattern:

```java
// Anti-pattern — mock shared across multiple test cases.
static final RateGateway SHARED_RATES = mock(RateGateway.class);
```

If multiple runs stub, verify, or reset `SHARED_RATES`, invocation history and configuration can collide. Tests may pass alone yet fail in the full suite or when run in parallel. The right pattern is `@Mock` instance fields managed by `MockitoExtension` per test invocation.

Also avoid calling `reset(rates)` or `clearInvocations(rates)` in `@AfterEach` for each invocation. Clearing history to "clean up" does not replace **independent fixture initialization**; it can hide bad interactions or erase clues needed for debugging.

### When the SUT is asynchronous

If `sut.quote(...)` dispatches work to an executor and publishes later, calling `verifyNoInteractions(publisher)` right after scheduling does not prove "never published". Wait for completion via a `Future`/completion signal or use a controllable executor, then verify once state has settled. Do not rely on arbitrary `Thread.sleep(...)` calls tied to wall-clock timing.

## 12. Combining `@MethodSource` with Matchers, `verify`, and Captors Appropriately

When multiple parameters are passed to a mock, Mockito matchers help express matching rules:

```java
// Valid stubbing when matchers are required.
when(rates.baseFeeVnd(
        eq(zone),
        eq(weightKg)))
    .thenReturn(baseFeeVnd);
```

This snippet lives inside a test method that has `zone`, `weightKg`, `baseFeeVnd`, and imports for `eq` and `when`. In our main example, `when(rates.baseFeeVnd(zone, weightKg))` is already clear without matchers. **If any argument in an invocation uses a matcher, all remaining arguments in that same invocation must also use matchers**.

### When to use `ArgumentCaptor`

If the SUT constructs a complex object and the test needs to check specific fields, replace the publisher verify line with:

```java
import org.mockito.ArgumentCaptor;

ArgumentCaptor<ShippingQuote> captor =
        ArgumentCaptor.forClass(ShippingQuote.class);

verify(publisher).publish(captor.capture());
ShippingQuote published = captor.getValue();

assertEquals(orderId, published.orderId());
assertEquals(expectedTotalVnd, published.totalFeeVnd());
```

This is an **excerpt inside a test after running the SUT**. It does not substitute for checking other fields if they are also part of the contract. Because `ShippingQuote` is a record and all values are known, `verify(publisher).publish(expected)` is simpler.

### Do not verify unnecessary implementation details

Having a parameterized test with many rows does not mean verifying every helper call, log call, or mapper step. Keep only assertions that catch business bugs:

- Correct quote outcome.
- Gateway queried with the right zone and weight **if that interaction is part of the protected contract**.
- Publisher receives the right event on success.
- Publisher is not called when validation or the gateway fails.

`verifyNoMoreInteractions(...)` on every mock and `times(1)` on every helper just to look "strict" often leads to brittle tests during refactoring. In the main example, `verify(publisher).publish(expected)` already requires one matching call by default.

## 13. When to Choose `@MethodSource`, `@CsvSource`, or Regular Tests?

| Situation | Tool to Consider | Reason |
| --- | --- | --- |
| A method has 2–3 distinct cases | Separate `@Test` methods or `@ParameterizedTest` | Prioritize clarity; avoid premature abstraction. |
| Single simple String/number parameter | `@ValueSource` | Less boilerplate than a factory. |
| A few simple literal columns, no complex objects | `@CsvSource` | Compact data table. |
| Arguments include records, enums, `null`, mixed types, or generation rules | `@MethodSource` | Type-safe Java and flexible expression compared to CSV strings. |
| Scenarios differ in logic or interaction sequence | Multiple separate test methods | Avoid a giant `if/else` inside a data-driven test. |
| Multiple test suites need the same pure data table | External factory or helper returning immutable cases | Share data while **never sharing mocks**. |

There is no rule that "every unit test should be parameterized". When rows require completely different Arrange/Assert branches, separate tests with business-oriented names are easier to diagnose.

## 14. Checklist When Designing `@MethodSource` Tests

Before finishing a parameterized test using Mockito, check:

1. **Does the factory only create data?** No `mock`, no `when`, no SUT calls or I/O in `@MethodSource`.
2. **Does each row have a scenario label?** `@ParameterizedTest(name = "[{index}] {0}")` shows which row failed.
3. **Are parameter count, order, and types exact?** Pay special attention to `null`, `int`/`long`, and overloads.
4. **Are mocks initialized in the test lifecycle?** Use `@ExtendWith(MockitoExtension.class)`, `@Mock`, and `@BeforeEach` for the SUT.
5. **Do you only stub what the current case uses?** Avoid `UnnecessaryStubbingException` and reduce setup coupling.
6. **Are expectations independent of the implementation?** Use business specification data rather than calling production helpers to compute expected values.
7. **Assert first, then verify meaningfully?** Check outputs, exceptions, and important side effects.
8. **Not wiping history to "isolate" rows?** Create fresh fixtures; avoid static/shared mocks and indiscriminate `reset`.
9. **No shared mutable data across invocations?** Use records/immutable collections or create separate copies.
10. **If running in parallel or asynchronously, are observation points deterministic?** Control executors and await completion before verifying.

## 15. Self-Check Exercises

**Exercise 1.** What should `@MethodSource` return if a test has signature `void test(String zone, int weightKg, long expected)` and needs two data sets?

**Hint:**

```java
static Stream<Arguments> cases() {
    return Stream.of(
            Arguments.of("CITY", 1, 11_500L),
            Arguments.of("REMOTE", 3, 29_500L)
    );
}
```

Annotate the test method with `@ParameterizedTest` and `@MethodSource("cases")`. The factory does not need to create mocks.

**Exercise 2.** Why shouldn't you put `RateGateway rates = mock(RateGateway.class)` in a factory and pass the same mock to every row?

**Answer:** Multiple invocations would share stubbings and interaction history on one object, risking order dependencies, parallel execution races, and mixing data with fixture concerns. Mocks should belong to each test invocation.

**Exercise 3.** A validation test group never calls the rate gateway, yet `@BeforeEach` always stubs two fee tiers. What can happen?

**Answer:** Mockito strict stubbing may report unused stubs. Instantiate only the SUT in `@BeforeEach` and configure `when(...)` inside the test groups that actually call the gateway.

**Exercise 4.** A data case has `baseFeeVnd = 9_000L` and the business handling fee is 2,500 VND. How should the expected total be written to avoid sharing bugs with the SUT?

**Answer:** Explicitly declare `11_500L` in the data set instead of calling the SUT's internal method or formula to compute the expectation.

**Exercise 5.** In `@MethodSource`, how do you pass a single `null` value into `Arguments.of` unambiguously?

**Answer:** `Arguments.of((Object) null)`, or use `@NullSource` when it is an appropriate single-parameter test.

**Exercise 6.** Is `@TestInstance(PER_CLASS)` required for `@MethodSource` to work?

**Answer:** No. The default `PER_METHOD` works well with `static` factories. `PER_CLASS` allows instance factories, but also complicates shared mutable fields.

**Exercise 7.** The success test already asserts the `ShippingQuote` is correct. When should you add `verify(publisher).publish(expected)`?

**Answer:** When publishing the quote is an **important business side effect**; a correct return value alone does not prove the publisher received the right event.

**Exercise 8.** A factory builds data using `Stream.generate(...)` and a global counter for the next case. Why is this risky?

**Answer:** Stream consumption can happen lazily, data becomes order- and state-dependent, and parallel tests risk races. Build deterministic data sets with no side effects.

**Exercise 9.** A `@ParameterizedTest` has ten rows, each requiring a different exception type and verification. Should you add multiple `if/else` blocks inside the test body?

**Answer:** Usually it is better to **split groups by contract** into separate parameterized tests or `@Test` methods: success, invalid input, and gateway errors. That keeps tests and stubbing readable.

## Takeaways

**`@MethodSource` passes pure data into `@ParameterizedTest`, not creates or shares Mockito mocks.** With JUnit 5, let `MockitoExtension` prepare mocks per execution, build the real SUT in `@BeforeEach`, configure `when(...)` inside the appropriate test, and use `assertEquals`/`assertThrows`/`verify` per business contract. Independent, immutable data sources with explicit expected values let one test suite cover many cases without stubbing bleed, shared state, or breakage on refactor.
