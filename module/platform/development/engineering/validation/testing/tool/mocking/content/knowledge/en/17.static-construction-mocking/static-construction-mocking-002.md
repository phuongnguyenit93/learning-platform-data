# Creating and Using MockedStatic

## 1. The Problem: A Dependency Called via a Static Method

In long-lived Java codebases, a service may call a `static` method directly to fetch tax rates, configuration, time, or system data:

~~~java
BigDecimal taxRate = LegacyTaxRates.forRegion("VN");
~~~

A unit test wants to verify how the service calculates an invoice, without depending on the live tax table. However, because `LegacyTaxRates.forRegion` is a static method, we cannot pass a Mockito mock into that call via the constructor without modifying the source code.

Mockito supports `MockedStatic<T>`:

~~~java
try (MockedStatic<LegacyTaxRates> rates =
             Mockito.mockStatic(LegacyTaxRates.class)) {

    rates.when(() -> LegacyTaxRates.forRegion("VN"))
            .thenReturn(new BigDecimal("0.08"));

    // Run the real service, then assert and verify.
}
~~~

When exiting the `try-with-resources` block, Mockito closes the static mock. **Closing the scope properly** is just as important as creating the stubbing: do not let one test alter how the static method behaves in subsequent tests.

This lesson is part of the **Static and Construction** chapter in the **ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING** module, where we practice using test doubles and Mockito to isolate dependencies in Java unit tests: stubbing, argument matchers, verification, `ArgumentCaptor`, distinguishing mocks, stubs, fakes, and spies, and right-sized interaction testing. The sole focus here is **creating and using `MockedStatic`**, understanding its scope, and choosing appropriate alternatives.

Lesson objectives:

1. Use `Mockito.mockStatic(SomeClass.class)` and `MockedStatic<T>`.
2. Stub static methods using `when(() -> Class.method(...)).thenReturn(...)` and `thenThrow(...)`.
3. Verify static calls, invocation counts, and no-interaction scenarios.
4. Understand the default return values of unstubbed static calls.
5. Control lifetime with `try-with-resources` to prevent scope leaks.
6. Recognize thread-scope limits and static initializer risks.
7. Distinguish `MockedStatic` from instance mocks, spies, fakes, and `MockedConstruction`.
8. Know when to refactor to dependency injection.

## 2. Distinguishing Instance Mocks from Static Mocks

A traditional Mockito mock applies to an **object**:

~~~java
TaxRateProvider provider = Mockito.mock(TaxRateProvider.class);

when(provider.forRegion("VN"))
        .thenReturn(new BigDecimal("0.08"));

InvoiceService service = new InvoiceService(provider);
~~~

If production still calls directly:

~~~java
LegacyTaxRates.forRegion("VN");
~~~

then `provider` above has nothing to do with that call. A static method belongs to the class; another mocked interface will not automatically intercept code that calls the class directly.

`MockedStatic<LegacyTaxRates>` is a **controller** that lets Mockito replace how static calls on the chosen class are handled within the registered scope. It is not an instance of `LegacyTaxRates` and is not passed into the SUT in place of the class.

| Technique | What does it replace? | When is it appropriate? |
| --- | --- | --- |
| `@Mock TaxRateProvider` | Calls on an injected instance | Designs with dependency injection |
| `MockedStatic<LegacyTaxRates>` | Static calls on a class within scope | Legacy code calling static methods directly |
| `spy(existingObject)` | Selected instance methods; others may run for real | Intentional partial mocking |
| In-memory fake | Simplified implementation with its own data | Simple test state |
| `MockedConstruction<Client>` | `new Client(...)` creations within the construction mock scope | Legacy code instantiating objects itself |

**Default choice for new code:** dependency injection + mocked interfaces. Static mocking is useful when testing legacy code that cannot yet be refactored, but it makes the test aware of the exact static method names and call style in the implementation.

## 3. Core Syntax of MockedStatic

Imports:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mockStatic;
import static org.mockito.Mockito.times;

import java.math.BigDecimal;
import org.mockito.MockedStatic;
~~~

Usage pattern:

~~~java
try (MockedStatic<LegacyTaxRates> rates =
             mockStatic(LegacyTaxRates.class)) {

    rates.when(() -> LegacyTaxRates.forRegion("VN"))
            .thenReturn(new BigDecimal("0.08"));

    BigDecimal actual = LegacyTaxRates.forRegion("VN");

    assertEquals(new BigDecimal("0.08"), actual);

    rates.verify(
            () -> LegacyTaxRates.forRegion("VN"),
            times(1));
}
~~~

Components:

| Syntax | Meaning |
| --- | --- |
| `mockStatic(LegacyTaxRates.class)` | Creates and activates a static mock for the class |
| `MockedStatic<LegacyTaxRates> rates` | Controller used to stub, verify, and close |
| `rates.when(() -> LegacyTaxRates.forRegion("VN"))` | Describes a static call to stub |
| `thenReturn(rate)` | Response when a matching call occurs |
| `thenThrow(error)` | Simulates an exception |
| `rates.verify(() -> ..., times(1))` | Verifies the number of matching static calls |
| `rates.verifyNoInteractions()` | Requires zero static interactions |
| `rates.close()` | Ends the static mocking scope |
| `try (MockedStatic<T> ... )` | Automatically closes even when an error occurs |

### 3.1. Why pass a lambda to `when`?

With an instance mock, we write:

~~~java
when(provider.forRegion("VN")).thenReturn(rate);
~~~

With a static method:

~~~java
rates.when(() -> LegacyTaxRates.forRegion("VN"))
        .thenReturn(rate);
~~~

The `MockedStatic.when` API accepts a lambda describing the invocation. Do not replace it with `Mockito.when(LegacyTaxRates.forRegion("VN"))`: that does not express the static controller's stubbing mechanism, and outside a static mock scope it could invoke the real method immediately.

### 3.2. When is a method actually stubbed?

Only when the call matches both the declared **method** and **arguments**. For example:

~~~java
rates.when(() -> LegacyTaxRates.forRegion("VN"))
        .thenReturn(new BigDecimal("0.08"));
~~~

does not automatically make `forRegion("SG")` return 0.08. If SG has no stub, Mockito uses the default answer for that call inside the static mock.

## 4. Lifecycle: Always Use `try-with-resources`

`MockedStatic` is a **scoped static mock bound to the thread that created it**. Its purpose is to control a test block, not to permanently alter system-wide behavior.

~~~mermaid
sequenceDiagram
    participant Test as Test on thread A
    participant Scope as MockedStatic
    participant Service as InvoiceService
    participant Static as LegacyTaxRates

    Test->>Scope: mockStatic(LegacyTaxRates.class)
    Test->>Scope: when(forRegion("VN")).thenReturn(0.08)
    Test->>Service: issue(...)
    Service->>Static: forRegion("VN")
    Static-->>Service: Stubbed 0.08
    Service-->>Test: Invoice
    Test->>Scope: verify(forRegion("VN"))
    Test->>Scope: close() on exiting try
    Test->>Static: forRegion("VN") outside scope
    Static-->>Test: Real behavior
~~~

You should write:

~~~java
@Test
void taxCalculation() {
    try (MockedStatic<LegacyTaxRates> rates =
                 mockStatic(LegacyTaxRates.class)) {
        // Arrange: stub.
        // Act: call real SUT.
        // Assert: assert results and verify.
    } // Java calls rates.close() automatically.
}
~~~

If an assertion fails or the code throws an unexpected error, `try-with-resources` still closes the controller when exiting the scope. This is a key advantage over manually opening a static mock and forgetting to close it.

### 4.1. Once the scope has closed

The static method reverts to running for real on that thread. A closed controller should no longer be used for stubbing or verification as when it was open.

Do not store `MockedStatic` in a `static` field or share it across tests. Tests may run in different orders or reuse an older thread; leftover scopes make results hard to reproduce.

### 4.2. Avoid opening duplicate scopes for the same class on the same thread

While a `MockedStatic<LegacyTaxRates>` is active on the current thread, opening a second static mock for the **same class** may cause Mockito to reject it because a static mock is already registered.

~~~java
try (MockedStatic<LegacyTaxRates> first =
             mockStatic(LegacyTaxRates.class)) {
    // Do not open mockStatic(LegacyTaxRates.class) again
    // on the same thread while first has not been closed.
}
~~~

If you need two different responses, define them within the same scope or split the test into independent test methods.

## 5. Setting Up Java 17, Gradle, and Mockito

The example uses Java 17, JUnit Jupiter, and Mockito 5 with the inline mock maker on a supported JVM environment. `build.gradle` (Groovy DSL):

~~~groovy
plugins {
    id 'java'
}

repositories {
    mavenCentral()
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

dependencies {
    testImplementation platform('org.junit:junit-bom:5.11.4')
    testImplementation 'org.junit.jupiter:junit-jupiter'
    testImplementation 'org.mockito:mockito-junit-jupiter:5.15.2'
    testRuntimeOnly 'org.junit.platform:junit-platform-launcher'
}

tasks.named('test', Test) {
    useJUnitPlatform()
}
~~~

This is an **illustrative version set**, not a claim of the latest versions. In Mockito 5, the inline mock maker is the default on standard JVMs; static mocking still depends on runtime instrumentation capabilities. Older mock maker configurations, certain instrumentation-restricted VMs, or Android may not support static mocking in the same way.

Example structure:

~~~text
src/
├── main/java/com/example/billing/
│   └── InvoiceService.java
└── test/java/com/example/billing/
    └── InvoiceServiceTest.java
~~~

Run the test class from the project root:

~~~powershell
# Windows PowerShell
.\gradlew.bat test --tests "com.example.billing.InvoiceServiceTest"
~~~

~~~bash
# macOS/Linux
./gradlew test --tests 'com.example.billing.InvoiceServiceTest'
~~~

## 6. Production Example: Calculating an Invoice via a Static Tax Table

An invoice-issuing service uses a legacy tax table to look up rates by region. The service also calls a repository to save data. When testing the service, we want to:

- Use a rate controlled by a static mock.
- Verify tax and total based on that rate.
- Not save the invoice if input is invalid or rate lookup throws an error.
- Not start a real database, network, or configuration system.

~~~mermaid
flowchart TD
    A["InvoiceService.issue"] --> B{"Valid input?"}
    B -- "No" --> C["IllegalArgumentException"]
    B -- "Yes" --> D["LegacyTaxRates.forRegion — static"]
    D --> E{"Rate lookup succeeded?"}
    E -- "Yes" --> F["Compute tax and total"]
    F --> G["InvoiceRepository.save"]
    G --> H["Return Invoice"]
    E -- "Throws error" --> I["Propagate error, do not save"]
~~~

File `src/main/java/com/example/billing/InvoiceService.java`:

~~~java
package com.example.billing;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.Objects;

public final class InvoiceService {
    private final InvoiceRepository repository;

    public InvoiceService(InvoiceRepository repository) {
        this.repository = Objects.requireNonNull(repository);
    }

    public Invoice issue(
            String invoiceId, String region, BigDecimal subtotal) {

        if (invoiceId == null || invoiceId.isBlank()
                || region == null || region.isBlank()
                || subtotal == null || subtotal.signum() <= 0) {
            throw new IllegalArgumentException("Invalid invoice request");
        }

        BigDecimal rate = Objects.requireNonNull(
                LegacyTaxRates.forRegion(region),
                "Tax rate is required");

        BigDecimal tax = subtotal.multiply(rate)
                .setScale(2, RoundingMode.HALF_UP);

        BigDecimal total = subtotal.add(tax)
                .setScale(2, RoundingMode.HALF_UP);

        Invoice invoice = new Invoice(
                invoiceId, region, subtotal, tax, total);

        repository.save(invoice);
        return invoice;
    }
}

record Invoice(
        String invoiceId,
        String region,
        BigDecimal subtotal,
        BigDecimal tax,
        BigDecimal total) {}

interface InvoiceRepository {
    void save(Invoice invoice);
}

final class LegacyTaxRates {
    private LegacyTaxRates() {}

    static BigDecimal forRegion(String region) {
        return switch (region) {
            case "VN" -> new BigDecimal("0.08");
            case "SG" -> new BigDecimal("0.09");
            default -> BigDecimal.ZERO;
        };
    }
}
~~~

`InvoiceService` is the **real SUT**. `InvoiceRepository` will be a regular Mockito mock; `LegacyTaxRates` is controlled using `MockedStatic`. The real tax table in this example only contains constants so scope behavior is easy to observe; an actual legacy class might perform I/O, and static mocking does not automatically control every initialization step of that class.

## 7. Complete JUnit Jupiter Tests

File `src/test/java/com/example/billing/InvoiceServiceTest.java`:

~~~java
package com.example.billing;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.mockStatic;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;

import java.math.BigDecimal;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.MockedStatic;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class InvoiceServiceTest {
    @Mock InvoiceRepository repository;

    @Test
    void appliesStubbedStaticRateAndSavesInvoice() {
        InvoiceService service = new InvoiceService(repository);
        BigDecimal subtotal = new BigDecimal("100.00");

        try (MockedStatic<LegacyTaxRates> rates =
                     mockStatic(LegacyTaxRates.class)) {

            rates.when(() -> LegacyTaxRates.forRegion("VN"))
                    .thenReturn(new BigDecimal("0.08"));

            Invoice actual =
                    service.issue("INV-01", "VN", subtotal);

            Invoice expected = new Invoice(
                    "INV-01",
                    "VN",
                    subtotal,
                    new BigDecimal("8.00"),
                    new BigDecimal("108.00"));

            assertEquals(expected, actual);
            verify(repository).save(expected);

            rates.verify(
                    () -> LegacyTaxRates.forRegion("VN"),
                    times(1));
        }

        // After close, real code is used again.
        assertEquals(
                new BigDecimal("0.08"),
                LegacyTaxRates.forRegion("VN"));
    }

    @Test
    void propagatesLookupErrorWithoutSaving() {
        InvoiceService service = new InvoiceService(repository);

        try (MockedStatic<LegacyTaxRates> rates =
                     mockStatic(LegacyTaxRates.class)) {

            rates.when(() -> LegacyTaxRates.forRegion("VN"))
                    .thenThrow(new IllegalStateException(
                            "Tax lookup unavailable"));

            IllegalStateException error = assertThrows(
                    IllegalStateException.class,
                    () -> service.issue(
                            "INV-02", "VN",
                            new BigDecimal("100.00")));

            assertEquals(
                    "Tax lookup unavailable", error.getMessage());

            rates.verify(() -> LegacyTaxRates.forRegion("VN"));
            verifyNoInteractions(repository);
        }
    }

    @Test
    void rejectsInvalidInputBeforeStaticCall() {
        InvoiceService service = new InvoiceService(repository);

        try (MockedStatic<LegacyTaxRates> rates =
                     mockStatic(LegacyTaxRates.class)) {

            assertThrows(
                    IllegalArgumentException.class,
                    () -> service.issue(
                            "INV-03", "VN", BigDecimal.ZERO));

            rates.verifyNoInteractions();
            verifyNoInteractions(repository);
        }
    }

    @Test
    void unstubbedStaticMethodUsesDefaultAnswer() {
        try (MockedStatic<LegacyTaxRates> rates =
                     mockStatic(LegacyTaxRates.class)) {

            // SG is not stubbed: BigDecimal defaults to null.
            assertNull(LegacyTaxRates.forRegion("SG"));

            rates.verify(
                    () -> LegacyTaxRates.forRegion("SG"),
                    times(1));
        }

        // Outside scope, real method returns 0.09.
        assertEquals(
                new BigDecimal("0.09"),
                LegacyTaxRates.forRegion("SG"));
    }
}
~~~

The tests do not depend on execution order and do not leave any static controller open. `MockitoExtension` creates a separate repository mock for the test, while `try-with-resources` itself manages the static mock's lifecycle.

### 7.1. Why is the success test valuable?

When the static rate is stubbed to 0.08 and subtotal is 100.00:

\[
\text{tax}=100.00 \times 0.08=8.00
\]

\[
\text{total}=100.00+8.00=108.00
\]

The test verifies three things:

~~~java
assertEquals(expected, actual);
verify(repository).save(expected);
rates.verify(() -> LegacyTaxRates.forRegion("VN"));
~~~

First, the SUT computes the correct invoice. Second, the save request with the right data goes through the repository. Third, the static method receives the appropriate region. In another business test, verifying the static call may be unnecessary if the output and boundary interactions already protect the contract sufficiently.

### 7.2. Why does the failure test need `assertThrows` on the SUT?

When `LegacyTaxRates.forRegion("VN")` throws an error, the SUT may handle or propagate it; the SUT code itself decides. Therefore:

~~~java
assertThrows(
        IllegalStateException.class,
        () -> service.issue(
                "INV-02", "VN", new BigDecimal("100.00")));
~~~

is what tests the business branch. Calling the static method directly and asserting the error only proves how stubbing works, not that the service handles it properly.

### 7.3. Testing the no-interaction branch

If the subtotal is invalid, the code must stop before calling both the tax table and the repository:

~~~java
rates.verifyNoInteractions();
verifyNoInteractions(repository);
~~~

Do not declare a stub for the tax table in this test. Unused stubs make tests longer and may trigger strict stubbing warnings.

## 8. What Do Unstubbed Static Calls Return?

A common misconception is thinking that opening `MockedStatic` without stubbing a specific method leaves the real method running. With a **default** static mock:

~~~java
try (MockedStatic<LegacyTaxRates> rates =
             mockStatic(LegacyTaxRates.class)) {
    assertNull(LegacyTaxRates.forRegion("SG"));
}
~~~

`forRegion("SG")` returns `null`, not 0.09 from the real implementation.

| Return type | Common default response |
| --- | --- |
| `BigDecimal`, `String`, and ordinary reference types | `null` |
| `int` | `0` |
| `long` | `0L` |
| `boolean` | `false` |
| `void` | Does not run the real method body |
| Types with special handling by default answer | Per the mock's Mockito configuration |

Do not rely on these default values to simulate business data. If the service needs a specific rate, stub the exact call.

### 8.1. Wrong region means the stub may not match

~~~java
rates.when(() -> LegacyTaxRates.forRegion("VN"))
        .thenReturn(new BigDecimal("0.08"));

service.issue("INV-10", "SG", new BigDecimal("100.00"));
~~~

With the scope above, the unstubbed SG call returns `null`; because the SUT uses `Objects.requireNonNull`, it will throw `NullPointerException`. That could be a test setup mistake, or a sign that the SUT passed the wrong region. Investigate the cause instead of immediately switching to a broad matcher just to make the test green.

### 8.2. Default answers do not guarantee isolation from all side effects

Even though an unstubbed method does not run its real body in a default static mock, a **static initializer**, a constructor elsewhere, or work on another thread can still touch I/O. You must design and control boundaries rather than relying on a single tool as an all-encompassing fence.

## 9. Argument Matchers in Static Stubbing and Verification

Mockito matchers also work inside lambdas describing static methods:

~~~java
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.ArgumentMatchers.eq;

try (MockedStatic<LegacyTaxRates> rates =
             mockStatic(LegacyTaxRates.class)) {

    rates.when(() -> LegacyTaxRates.forRegion(anyString()))
            .thenReturn(new BigDecimal("0.08"));

    service.issue("INV-11", "VN", new BigDecimal("100.00"));

    rates.verify(() -> LegacyTaxRates.forRegion(eq("VN")));
}
~~~

`anyString()` matches **non-null** Strings. If null is valid per the API, consider `isNull()` or `nullable(String.class)`, though in this lesson's SUT, null is already rejected by validation.

For static methods with multiple parameters:

~~~java
final class StaticCatalog {
    static String lookup(String region, int year) {
        return region + "-" + year;
    }
}
~~~

the correct syntax is to use matchers for **all** parameters once a matcher is used for one parameter:

~~~java
try (MockedStatic<StaticCatalog> catalog =
             mockStatic(StaticCatalog.class)) {

    catalog.when(() -> StaticCatalog.lookup(
            eq("VN"),
            org.mockito.ArgumentMatchers.anyInt()))
            .thenReturn("configured");

    assertEquals("configured", StaticCatalog.lookup("VN", 2026));
}
~~~

Mixing raw values with matchers like `lookup("VN", anyInt())` in the same invocation violates Mockito's rules and can cause `InvalidUseOfMatchersException`.

The broader the matcher, the easier it is to miss wrong-argument bugs. If `region` and `year` are part of the contract, verify using exact values.

## 10. Verification for Static Methods

The static controller has its own verification API. Do not call `Mockito.verify` on an unrelated instance thinking it verifies static calls.

### 10.1. Default once

~~~java
rates.verify(() -> LegacyTaxRates.forRegion("VN"));
~~~

Equivalent to `times(1)`. It verifies **exactly one** matching static invocation occurred within the scope.

### 10.2. Exactly n times

~~~java
rates.verify(
        () -> LegacyTaxRates.forRegion("VN"),
        times(2));
~~~

Only verify exact call counts like twice when the number of tax-table lookups is genuinely required. If the implementation introduces valid caching, a test forcing an unnecessary call count becomes brittle.

### 10.3. Never called with specific arguments

~~~java
rates.verify(
        () -> LegacyTaxRates.forRegion("SG"),
        org.mockito.Mockito.never());
~~~

This statement **does not forbid** calls to VN; it only forbids SG. Use a broader matcher if you need to forbid the method for all arguments.

### 10.4. No interactions at all

~~~java
rates.verifyNoInteractions();
~~~

Appropriate when validation must stop the SUT before any static dependency is called.

### 10.5. No more interactions

~~~java
rates.verify(() -> LegacyTaxRates.forRegion("VN"));
rates.verifyNoMoreInteractions();
~~~

Use only if **no other calls** is part of the contract. Adding `verifyNoMoreInteractions` everywhere easily makes tests fragile during valid refactoring.

### 10.6. Do not use the controller to verify after closing

Once `rates.close()` has been called, do not treat that controller as a valid verification tool. Perform verification inside the same `try` block where the mock was created.

## 11. Stubbing Exceptions and `void` Static Methods

To simulate an error:

~~~java
try (MockedStatic<LegacyTaxRates> rates =
             mockStatic(LegacyTaxRates.class)) {

    rates.when(() -> LegacyTaxRates.forRegion("VN"))
            .thenThrow(new IllegalStateException("Rate unavailable"));

    assertThrows(
            IllegalStateException.class,
            () -> LegacyTaxRates.forRegion("VN"));
}
~~~

For static methods returning `void`, `MockedStatic.when` can still accept a lambda describing the invocation, and `thenThrow` can be used:

~~~java
final class LegacyAudit {
    private LegacyAudit() {}

    static void write(String event) {
        // Real implementation might write to a file.
    }
}
~~~

~~~java
try (MockedStatic<LegacyAudit> audit =
             mockStatic(LegacyAudit.class)) {

    audit.when(() -> LegacyAudit.write("ORDER_CREATED"))
            .thenThrow(new IllegalStateException("Audit unavailable"));

    assertThrows(
            IllegalStateException.class,
            () -> LegacyAudit.write("ORDER_CREATED"));

    audit.verify(() -> LegacyAudit.write("ORDER_CREATED"));
}
~~~

Unlike `Mockito.when(mock.voidMethod())` which does not compile, `MockedStatic.when` works with a **lambda describing the call**, so it can be used for static `void` methods.

Note: a default static `void` mock does not run the real method body. However, if configured to call real methods, or if side effects occur in a static initializer, evaluate the risks as described in the next section.

## 12. Static Initializers and I/O Risks

`mockStatic` is **not** a tool to prevent every class-related side effect. The JVM may initialize the class before the static mock is opened; the instrumentation mechanism may also need to ensure the class is initialized.

Example illustrating a dangerous design:

~~~java
final class LegacyConfiguration {
    static final String ENDPOINT = loadEndpointFromFile();

    static String resolveEndpoint() {
        return ENDPOINT;
    }

    private static String loadEndpointFromFile() {
        // Could access the filesystem during class initialization.
        throw new UnsupportedOperationException("Example only");
    }
}
~~~

You should not expect:

~~~java
try (MockedStatic<LegacyConfiguration> config =
             mockStatic(LegacyConfiguration.class)) {
    // This scope does not guarantee blocking the static initializer.
}
~~~

to prevent the class's initialization code from running. If the real initializer opens connections, reads files, or updates global state, those side effects may have already happened **before** Mockito takes control of static invocations.

### 12.1. `reset` cannot undo data already written

`MockedStatic.reset()` relates to mocking configuration/behavior, not a transaction rollback. `clearInvocations()` clears interaction history rather than reversing HTTP requests, DB data, or modified files. `close()` ends static mocking and also does not undo prior I/O.

### 12.2. Avoid mocking core JVM classes

Some classes directly involved in class loading, threading, or Mockito's own mechanism may be restricted or unsafe to static-mock. In particular, do not attempt to indiscriminately static-mock `System`, `Thread`, or foundational JVM methods.

For example, when you need to control time, inject `java.time.Clock` rather than trying to mock the entire system clock.

## 13. Thread Scope and Asynchronous Tasks

A mandatory limitation to understand is that a static mock is registered per **the thread that creates it**. Therefore, static calls running on another thread do not automatically inherit the JUnit thread's stubbing.

~~~text
Thread A (JUnit):
  mockStatic(LegacyTaxRates.class)
  forRegion("VN") -> uses stubbed response
  close()

Thread B (executor):
  forRegion("VN") -> does not implicitly use mock from A
~~~

If the SUT calls:

~~~java
CompletableFuture.supplyAsync(
        () -> LegacyTaxRates.forRegion("VN"));
~~~

and the actual work runs on another thread pool, a static mock opened on the test thread is not sufficient to control responses there.

**Do not pass the `MockedStatic` controller across threads to call `when`, `verify`, or `close` from another thread.** This tool is not designed for arbitrary cross-thread sharing.

### 13.1. Better ways to test asynchronous code

When unit testing asynchronous logic:

- Inject `TaxRateProvider` so worker threads receive an explicit mock instance.
- Inject a test-controlled `Executor` if logic can run deterministically without external threads.
- Use futures/completion stages or genuine synchronization points to verify results.
- Do not use arbitrary `Thread.sleep` hoping the static mock "catches up".

If the real system uses multiple threads, a test with a static mock on the initiating thread may pass or fail unexpectedly. That is a sign to revisit dependency boundaries rather than increasing timeouts.

## 14. Should You Open a Static Mock in `@BeforeEach`?

Some projects open static mocks in setup:

~~~java
private MockedStatic<LegacyTaxRates> rates;

@BeforeEach
void setUp() {
    rates = mockStatic(LegacyTaxRates.class);
}

@AfterEach
void tearDown() {
    rates.close();
}
~~~

This can work if lifecycle is managed properly and opened/closed on the appropriate thread. However, it also exposes the static mock to **every test** in the class, even tests that do not need it. When a test misses cleanup or runs under a different thread configuration, errors are harder to diagnose.

For most unit tests, a clearer approach is:

~~~java
@Test
void testOneScenario() {
    try (MockedStatic<LegacyTaxRates> rates =
                 mockStatic(LegacyTaxRates.class)) {
        // All static-related Arrange-Act-Assert goes here.
    }
}
~~~

### 14.1. Distinguish lifecycle methods

- `@BeforeEach` / `@AfterEach`: runs for each test invocation.
- `@BeforeAll` / `@AfterAll`: spans multiple tests; discouraged for static mocking.
- `static MockedStatic<?>`: easily shares state and causes leaks between tests; avoid.

`MockitoExtension` manages `@Mock`, `@Captor`, and corresponding Mockito lifecycles, but that is no reason to omit `close()` on a `MockedStatic` controller you opened yourself.

### 14.2. Why does `reset` not replace `close`?

`reset()` does not unregister a static mock. To return static methods to normal behavior at the end of a test, `close()` is required. `try-with-resources` accomplishes this without repeating teardown code.

If you encounter "static mocking is already registered in current thread", look for an unclosed or duplicately opened scope for the same class before adding reset calls.

## 15. Be Cautious with the `CALLS_REAL_METHODS` Default Answer

Besides the usual default answer, Mockito has an option to call real methods:

~~~java
try (MockedStatic<LegacyTaxRates> rates =
             mockStatic(
                     LegacyTaxRates.class,
                     org.mockito.Mockito.CALLS_REAL_METHODS)) {
    // Unstubbed static calls may run the real implementation.
}
~~~

This is **inappropriate** when the test's goal is to prevent I/O from a legacy static utility. A static method might open an HTTP connection, read a file, or query a DB.

Take special care with calls used inside stubbing when the default answer calls real methods: as Mockito evaluates the lambda describing the invocation, the real method may be invoked depending on configuration. Do not use `CALLS_REAL_METHODS` merely to stub less in tests.

When you genuinely want to run real code of a **pure** static utility, it is often best not to open a static mock at all and to call the real method directly.

### 15.1. `thenCallRealMethod` is not "safer"

`thenCallRealMethod()` intentionally allows an invocation to execute the real implementation. If the real code touches the network, DB, or files, the test is no longer isolated for that call. Evaluate the call path before using it.

### 15.2. Pure static methods do not necessarily need mocking

For pure functions such as percentage calculation or text normalization that do not depend on the environment, calling them for real in unit tests is usually simple and stable. Only static-mock when its response must be controlled to test the SUT or when there is a real dependency boundary.

## 16. Alternative Design: Inject an Interface Instead of a Static Call

For new or refactorable code, extract the rate-lookup method into a **port**:

~~~java
package com.example.billing;

import java.math.BigDecimal;
import java.util.Objects;

interface TaxRateProvider {
    BigDecimal forRegion(String region);
}

final class LegacyTaxRateAdapter implements TaxRateProvider {
    @Override
    public BigDecimal forRegion(String region) {
        return LegacyTaxRates.forRegion(region);
    }
}

final class BillingCalculator {
    private final TaxRateProvider rates;

    BillingCalculator(TaxRateProvider rates) {
        this.rates = Objects.requireNonNull(rates);
    }

    BigDecimal taxFor(String region, BigDecimal subtotal) {
        return subtotal.multiply(rates.forRegion(region));
    }
}
~~~

The unit test only needs an instance mock:

~~~java
TaxRateProvider rates = mock(TaxRateProvider.class);

when(rates.forRegion("VN"))
        .thenReturn(new BigDecimal("0.08"));

BillingCalculator calculator = new BillingCalculator(rates);

assertEquals(
        new BigDecimal("8.0000"),
        calculator.taxFor(
                "VN", new BigDecimal("100.00")));

verify(rates).forRegion("VN");
~~~

This approach requires no static scope, does not depend on a mock maker, and passes mocks across async boundaries much more easily. `LegacyTaxRateAdapter` is tested separately in a manner suited to its real logic.

**You do not have to create interfaces for every static utility.** Boundaries should be extracted when there is a hard-to-control dependency (time, HTTP, DB, files, configuration), or when behavior needs to vary in tests. Pure, deterministic computations can remain static.

## 17. `MockedStatic` vs. `MockedConstruction`

These two APIs address two different types of coupling:

~~~java
LegacyTaxRates.forRegion("VN");  // Static method.
new LegacyTaxClient();           // Constructor.
~~~

| API | Target handled | Pattern |
| --- | --- | --- |
| `MockedStatic<T>` | Static calls on `T` | `mockStatic(T.class)` |
| `MockedConstruction<T>` | Instance creation via `new T(...)` within a given scope | `mockConstruction(T.class)` |
| `@Mock T` | An injected mock instance | `new Service(mock)` |
| `spy(real)` | Object capable of running part of the real implementation | `spy(existing)` |

`mockStatic(LegacyTaxRates.class)` **does not automatically intercept** `new LegacyTaxClient()`. If the SUT both calls static methods and creates objects internally, analyze those two boundaries separately, or refactor to inject a provider and a factory.

This lesson focuses on `MockedStatic`. Do not misuse static mocking for a constructor-related problem.

## 18. Common Errors and Remedies

| Symptom | Possible cause | Remedy |
| --- | --- | --- |
| "Static mocking is already registered" | Scope for the same class is still open on the current thread | Use `try-with-resources`, avoid duplicate openings |
| Next test receives previous test's stub | Forgot `close()` or extended scope across multiple tests | Open separately per test, close properly |
| Static method unexpectedly returns null | Call did not match stub and used default answer | Check arguments/matchers, stub properly |
| Static mock has no effect in an executor | Mock is tied to the creating thread | Inject a provider or control the executor |
| Verified wrong mock instance | Used `Mockito.verify(instance)` to check a static call | Use `MockedStatic.verify(() -> ...)` |
| `InvalidUseOfMatchersException` | Mixed matchers and raw arguments | Use `eq(...)` where needed |
| `UnnecessaryStubbingException` | Stub unused in the scenario | Remove unused stubs, do not enable lenient everywhere |
| Static mock unsupported at runtime | Incompatible mock maker/instrumentation | Check Mockito/JVM configuration |
| Test fails when opening static mock | Static initializer has side effects or restricted runtime | Extract I/O initialization class, do not mock core classes |
| Test still accesses HTTP/DB/files | I/O occurs before scope or on another thread | Inject I/O boundary, manage lifecycle |
| Scope remains active after reset | `reset()` is not `close()` | Close the scope properly |
| Test breaks on refactor even though business logic is right | Static invocation verification is too specific | Prioritize outcome assertions and contract interactions |

### 18.1. Checking for scope leaks

When a test passes in isolation but fails in the full suite, check:

1. Is any `MockedStatic` opened outside `try-with-resources`?
2. Is a controller declared in a `static` field or `@BeforeAll`?
3. Are two controllers for the same class opened on the same thread?
4. Do any calls run on another thread?
5. Is there a static cache or static initializer **outside** Mockito's history that still affects the test?

Do not fix the issue by forcing JUnit into a fixed execution order or increasing wait times. Address lifecycle and dependency boundaries instead.

### 18.2. Mockito does not replace integration testing

If the goal is to prove a real tax API, config file, or repository works, static mocks are **not enough**. They only prove the SUT handles simulated responses correctly. Separate integration/contract tests against controlled infrastructure are needed to verify real adapter behavior.

## 19. Practice Exercises

### Exercise 1 — First static mock

Open `MockedStatic<LegacyTaxRates>`, stub `forRegion("VN")` to return 0.12, and assert the value inside the scope. Exit the scope and assert the real method returns 0.08.

### Exercise 2 — Calculating an invoice with a simulated rate

Stub rate 0.10 then call `InvoiceService.issue("INV-10", "VN", new BigDecimal("100.00"))`. Assert tax 10.00, total 110.00, and verify the repository saves the right invoice.

### Exercise 3 — Rate lookup error

Stub the static method to throw `IllegalStateException`. Call the SUT via `assertThrows` and verify the repository is not called.

### Exercise 4 — Validation before any side effects

Call the SUT with a zero subtotal. Use `rates.verifyNoInteractions()` and `verifyNoInteractions(repository)` to prove validation stops early.

### Exercise 5 — Unstubbed method

Open a static mock and call `forRegion("SG")` without stubbing it. Predict the result inside the scope and after closing; explain the default answer.

### Exercise 6 — Matchers with static methods

Stub `forRegion(anyString())` and verify `forRegion(eq("VN"))`. Then examine whether a broad matcher hides bugs where the wrong region is passed.

### Exercise 7 — Duplicate scope registration

Explain what happens when opening another `mockStatic(LegacyTaxRates.class)` while a scope for the same class is still active on the same thread. Rewrite using a single scope.

### Exercise 8 — Distinguishing static from construction

For an SUT calling both `LegacyTaxRates.forRegion(...)` and `new LegacyTaxClient()`, determine which part suits `MockedStatic` and which belongs to `MockedConstruction` or dependency injection.

### Exercise 9 — Refactoring to a provider

Create `TaxRateProvider` and an adapter to `LegacyTaxRates`. Write a new test for `BillingCalculator` using an interface mock, then compare lifecycle and robustness against static mocking.

### Exercise 10 — Thread limitations

Suppose rate lookup runs inside `CompletableFuture.supplyAsync`. Explain why a static mock on the JUnit thread does not automatically apply to the worker thread. Propose how to inject a provider/executor and test the asynchronous result.

## 20. Completion Checklist

- [ ] Know how to create `MockedStatic<T>` using `Mockito.mockStatic(T.class)`.
- [ ] Always use `try-with-resources` to close the scope when the test ends.
- [ ] Stub static methods using `mocked.when(() -> Class.method(...)).thenReturn(...)`.
- [ ] Know how to use `thenThrow(...)` to simulate errors and work with static `void` methods when needed.
- [ ] Know `MockedStatic.verify`, `times`, `never`, and `verifyNoInteractions`.
- [ ] Understand that unstubbed static calls use the default answer and do not necessarily execute the real method.
- [ ] Know that static mocks are scoped to the thread that created them.
- [ ] Do not open a duplicate scope for the same class while an existing static mock on the same thread is still open.
- [ ] Do not use `reset` instead of `close`; do not share controllers across tests.
- [ ] Recognize static initializers, caches, and risks when configuring `CALLS_REAL_METHODS`.
- [ ] Distinguish `MockedStatic` from `MockedConstruction`, spies, and instance mocks.
- [ ] Use matchers intentionally, avoiding hiding argument bugs.
- [ ] Keep the SUT real, mock dependency boundaries, and combine outcome assertions with right-sized verification.
- [ ] Know when to replace static dependencies with an interface via constructor injection.
- [ ] Do not mistake a unit test with a static mock for proof that the real network/DB works.

**Remember:** `MockedStatic` is a helpful tool for legacy code that calls static methods directly. Open short scopes, stub the exact calls, verify SUT outcomes, and close reliably. For code where you control the design, an injected dependency usually produces more independent, clearer, and more sustainable unit tests.
