# Chaining `thenReturn`, `thenThrow`, and Behavior on Subsequent Calls

## 1. Problem: A Dependency Can Respond Differently Across Calls

In Java unit tests, sometimes having a dependency call always return the same data is enough:

~~~java
when(productGateway.fetch("BOOK-01")).thenReturn(snapshot);
~~~

But there are business scenarios where we must observe **multiple consecutive calls**: the first time the API temporarily loses connection, the next time it succeeds; the first time it returns one value, the next time an updated value; or after several failures the system must stop retrying. In these cases, Mockito lets you declare a **sequence of responses** (*consecutive stubbing*) with `thenReturn` and `thenThrow`.

This lesson belongs to the **Return Value Stubbing** chapter of the **ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING** module. It covers practicing Mockito to isolate dependencies in Java unit tests while understanding the relationship between **stubbing**, argument matchers, `verify`, and test double selection. We focus on answering three questions:

1. When a mock call occurs for the first, second, or third time, what does Mockito return or throw?
2. What happens after the test has consumed all declared responses?
3. How can we test the retry logic of a real class without coupling the test too tightly to unimportant internal calls?

After this lesson, you will be able to:

- Distinguish `thenReturn(value)`, `thenReturn(a, b)`, `thenThrow(exception)`, and combined chains.
- Predict the mock's exact response on each call and after the last turn.
- Write JUnit Jupiter + Mockito tests for a retry service that succeeds and one that exhausts attempts.
- Distinguish an exception **thrown by the mock** from an exception **handled by the SUT**.
- Understand when to check call counts with `verify(..., times(n))`, and when not to.
- Avoid pitfalls involving shadowed stubs, mismatched matchers, spies, and `void` methods.

## 2. Core Rule of Consecutive Responses

Basic syntax:

~~~java
when(mock.method(arguments))
        .thenReturn(firstValue, secondValue);
~~~

For **the same method and the same argument set matching the stubbing**, Mockito consumes responses in the order they appear in the chain. **After the last response, Mockito continues using that last response for all subsequent calls**, unless another stubbing replaces it.

### 2.1. Two Consecutive Values

~~~java
when(gateway.readCount("BOOK-01")).thenReturn(5, 3);
~~~

Suppose `readCount(String sku)` is a mock method returning `int`:

| Matching Call | Result |
| --- | --- |
| 1st time | `5` |
| 2nd time | `3` |
| 3rd time | `3` |
| 4th time and later | `3` |

This is **not a loop** that wraps back to `5`. Mockito does not automatically return to the start of the list once the chain is exhausted.

It can also be written in chained form:

~~~java
when(gateway.readCount("BOOK-01"))
        .thenReturn(5)
        .thenReturn(3);
~~~

Both examples have the same meaning: the first call returns `5`, and from the second call onward it returns `3`.

### 2.2. Combining Values and Exceptions

Suppose `ProductGateway.fetch(String sku)` returns a `ProductSnapshot`. We can mix successful responses with temporary errors:

~~~java
when(gateway.fetch("BOOK-01"))
        .thenThrow(new CatalogTemporaryException("Timeout"))
        .thenReturn(snapshot);
~~~

| Matching Call | Behavior |
| --- | --- |
| 1st time | Throws `CatalogTemporaryException("Timeout")` |
| 2nd time | Returns `snapshot` |
| 3rd time and later | Continues returning `snapshot` |

Reversing the order is also valid:

~~~java
when(gateway.fetch("BOOK-01"))
        .thenReturn(snapshot)
        .thenThrow(new CatalogTemporaryException("Unavailable"));
~~~

The first call returns `snapshot`; the second and all subsequent calls throw the declared exception.

### 2.3. When the Last Response Is an Exception

~~~java
when(gateway.fetch("BOOK-01"))
        .thenThrow(
                new CatalogTemporaryException("First failure"),
                new CatalogTemporaryException("Second failure"));
~~~

The first call throws the first exception; the second call throws the second exception; **from the third call onward, it continues throwing the second exception**. This is an easy detail to misunderstand: the chain does not stop throwing errors on its own and does not revert to a default value after exhausting its elements.

A quick cheat sheet:

| Stubbing Chain | 1st Call | 2nd Call | 3rd Call | 4th Call |
| --- | --- | --- | --- | --- |
| `thenReturn(A, B)` | A | B | B | B |
| `thenReturn(A).thenThrow(E)` | A | Throws E | Throws E | Throws E |
| `thenThrow(E).thenReturn(A)` | Throws E | A | A | A |
| `thenReturn(A).thenThrow(E).thenReturn(B)` | A | Throws E | B | B |
| `thenThrow(E1, E2)` | Throws E1 | Throws E2 | Throws E2 | Throws E2 |

`A`, `B` are return values compatible with the method's return type; `E`, `E1`, `E2` are exceptions valid for the method being stubbed.

## 3. How Is "Next Call" Counted?

Consecutive responses are bound to **calls matching the same stubbing**, not to wall-clock time, threads, elapsed seconds, or loops inside the class under test. Each time a matching call occurs, Mockito picks the next response in the chain.

For example, two SKUs have two independent rule sets:

~~~java
when(gateway.readCount("BOOK-01")).thenReturn(5, 3);
when(gateway.readCount("PEN-02")).thenReturn(9, 7);

// Called in order:
// BOOK-01 → 5
// PEN-02  → 9
// BOOK-01 → 3
// PEN-02  → 7
// BOOK-01 → 3
~~~

A call for `PEN-02` does not consume `BOOK-01`'s second response.

### 3.1. A Stubbing Statement Is Not a Call from the SUT

~~~java
when(gateway.fetch("BOOK-01"))
        .thenReturn(firstSnapshot, secondSnapshot);
~~~

Declaring stubbing on an ordinary mock **does not run** the logic of the service under test and does not count as the service calling the gateway. The first response is reserved for the matching call that occurs afterward.

In particular, do not confuse this with a **spy**: `when(spy.method())` may execute the real method during setup, so watch out for side effects; that case is explained in the common errors section.

### 3.2. Each Test Should Have Independent Mock State

When using `@ExtendWith(MockitoExtension.class)` with `@Mock`, Mockito manages mocks per test execution. Do not design Test A to "consume" the first response and expect Test B to receive the second. JUnit can run tests in a different order; tests must not share stubbing consumption state.

If consecutive calls truly form one business scenario, execute and assert them **within the same test method**.

## 4. Practical Example: Product Lookup with Retry

Consider a Java application that reads product details from an external catalog. When the network briefly drops, the application retries, but with a call limit to avoid infinite retries. We want to verify:

- First gateway call fails temporarily, second succeeds: the service must return the product.
- Both calls fail and the limit is 2: the service must throw the last error.
- First call succeeds: do not call the gateway again.
- Invalid request: do not call the gateway.

Unit test boundary:

~~~mermaid
flowchart TD
    A["ProductCatalogService.loadWithRetry"] --> B{"Valid input?"}
    B -- "No" --> C["IllegalArgumentException"]
    B -- "Yes" --> D["Call ProductGateway.fetch"]
    D --> E{"Result"}
    E -- "ProductSnapshot" --> F["Return result immediately"]
    E -- "CatalogTemporaryException" --> G{"Attempts left?"}
    G -- "Yes" --> D
    G -- "No" --> H["Throw last temporary error"]
~~~

**ProductCatalogService** is the system under test (SUT); **ProductGateway** is the mocked dependency. Temporary errors and subsequent responses are provided via `thenThrow` / `thenReturn`, so the unit test needs no network access or real catalog system.

### 4.1. Java Code of the Class Under Test

Create `src/main/java/com/example/catalog/ProductCatalogService.java`:

~~~java
package com.example.catalog;

import java.math.BigDecimal;
import java.util.Objects;

public final class ProductCatalogService {
    private final ProductGateway gateway;

    public ProductCatalogService(ProductGateway gateway) {
        this.gateway = Objects.requireNonNull(gateway);
    }

    public ProductSnapshot loadWithRetry(String sku, int maxAttempts) {
        if (sku == null || sku.isBlank() || maxAttempts <= 0) {
            throw new IllegalArgumentException("Invalid lookup request");
        }

        CatalogTemporaryException lastError = null;

        for (int attempt = 1; attempt <= maxAttempts; attempt++) {
            try {
                return Objects.requireNonNull(
                        gateway.fetch(sku),
                        "Gateway returned null");
            } catch (CatalogTemporaryException ex) {
                lastError = ex;
            }
        }

        // Reached only if every attempt threw a temporary error.
        throw lastError;
    }
}

record ProductSnapshot(String sku, BigDecimal unitPrice) {}

interface ProductGateway {
    ProductSnapshot fetch(String sku);
}

final class CatalogTemporaryException extends RuntimeException {
    CatalogTemporaryException(String message) {
        super(message);
    }
}
~~~

In the example, `maxAttempts` is the **maximum total number of calls**, including the first attempt, rather than "extra retries". Therefore `maxAttempts = 2` allows **at most two calls** to `gateway.fetch(sku)`.

The service only retries when catching `CatalogTemporaryException`. If the gateway throws another exception (e.g., an invalid data error), that exception propagates out immediately because it is not in the `catch` clause. When the gateway returns `null`, `Objects.requireNonNull` creates a `NullPointerException`; here that error is not retried either. Those choices reflect the example's business contract.

In a real system, retries also require timeouts, backoff, jitter, idempotency, and per-error-type handling policies. This example intentionally omits delays and avoids `Thread.sleep` so the unit tests run fast and deterministically.

## 5. Writing JUnit 5/Mockito Unit Tests with Response Chains

Examples use Java 17 or higher, JUnit Jupiter, and Mockito. A Gradle project using Groovy DSL can declare:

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

The library versions here are an **example configuration**, not meant to assert the latest release. `MockitoExtension` creates mocks and checks stub usage; `useJUnitPlatform()` lets Gradle run JUnit Jupiter.

Create `src/test/java/com/example/catalog/ProductCatalogServiceTest.java`:

~~~java
package com.example.catalog;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

import java.math.BigDecimal;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class ProductCatalogServiceTest {
    @Mock ProductGateway gateway;

    private ProductCatalogService service;

    @BeforeEach
    void setUp() {
        service = new ProductCatalogService(gateway);
    }

    @Test
    void returnsProductAfterOneTemporaryFailure() {
        ProductSnapshot expected = new ProductSnapshot(
                "BOOK-01", new BigDecimal("120.00"));

        when(gateway.fetch("BOOK-01"))
                .thenThrow(new CatalogTemporaryException("Timeout"))
                .thenReturn(expected);

        ProductSnapshot actual =
                service.loadWithRetry("BOOK-01", 3);

        assertEquals(expected, actual);
        verify(gateway, times(2)).fetch("BOOK-01");
    }

    @Test
    void failsAfterMaximumNumberOfAttempts() {
        when(gateway.fetch("BOOK-01"))
                .thenThrow(
                        new CatalogTemporaryException("First timeout"),
                        new CatalogTemporaryException("Second timeout"));

        CatalogTemporaryException error = assertThrows(
                CatalogTemporaryException.class,
                () -> service.loadWithRetry("BOOK-01", 2));

        assertEquals("Second timeout", error.getMessage());
        verify(gateway, times(2)).fetch("BOOK-01");
    }

    @Test
    void returnsImmediatelyWhenFirstAttemptSucceeds() {
        ProductSnapshot expected = new ProductSnapshot(
                "PEN-02", new BigDecimal("15.00"));

        when(gateway.fetch("PEN-02")).thenReturn(expected);

        ProductSnapshot actual =
                service.loadWithRetry("PEN-02", 3);

        assertEquals(expected, actual);
        verify(gateway).fetch("PEN-02");
    }

    @Test
    void rejectsInvalidAttemptBudgetWithoutCallingGateway() {
        assertThrows(
                IllegalArgumentException.class,
                () -> service.loadWithRetry("BOOK-01", 0));

        verifyNoInteractions(gateway);
    }
}
~~~

### 5.1. Analyzing the Successful Retry Test

The stubbing snippet:

~~~java
when(gateway.fetch("BOOK-01"))
        .thenThrow(new CatalogTemporaryException("Timeout"))
        .thenReturn(expected);
~~~

When calling `service.loadWithRetry("BOOK-01", 3)`:

| Step | Action in SUT | Mock Response | Consequence |
| --- | --- | --- | --- |
| 1 | Calls `fetch("BOOK-01")` 1st time | Throws `CatalogTemporaryException` | `catch` records error and loop continues |
| 2 | Calls `fetch("BOOK-01")` 2nd time | Returns `expected` | Service returns result immediately |
| 3 | Does not make a 3rd call | Consumes no further response | Early exit after success |

`assertEquals(expected, actual)` checks the business result. `verify(gateway, times(2)).fetch("BOOK-01")` checks the call count **because the retry limit is part of the service's contract**. We do not verify unimportant details such as getter access counts.

### 5.2. Analyzing the Exhausted Attempts Test

With two consecutive exceptions and `maxAttempts = 2`, the second call throws `Second timeout`. The service tries twice, keeps the last exception, and throws it after the loop. The test asserts the exact error type and message while verifying `times(2)`.

If the service had an off-by-one bug causing three calls, the test would fail on the count verification. When two exceptions are declared, **a third call would still throw the last exception**, so asserting only the exception type might miss a retry-budget overrun bug. This is an example where `verify(times(n))` provides real value.

### 5.3. Analyzing the Immediate Success Test

`maxAttempts = 3` is only a **maximum budget**. If the first attempt succeeds, the service must stop immediately; `verify(gateway).fetch("PEN-02")` verifies **one invocation** by default. Being allowed to retry does not mean the service should use up all attempts.

### 5.4. Why Should Each Test Stub Only the Branch It Needs?

The invalid-input test does not call the gateway, so no `when(...)` is needed. With `MockitoExtension`, unused stubs may be caught by **strict stubbing**, leading to `UnnecessaryStubbingException`.

Avoid placing shared `thenReturn` / `thenThrow` chains for all tests in `@BeforeEach`; each test should set up the exact scenario it needs to check.

## 6. Directly Observing the First, Second, and Later Responses

To understand Mockito's mechanism purely on its own, you can add a demonstration test in **the same test class**. This example calls the mock directly to examine response order and does not replace the business tests in Section 5:

~~~java
@Test
void demonstratesMixedConsecutiveAnswers() {
    ProductSnapshot first = new ProductSnapshot(
            "BOOK-01", new BigDecimal("100.00"));
    ProductSnapshot recovered = new ProductSnapshot(
            "BOOK-01", new BigDecimal("95.00"));

    when(gateway.fetch("BOOK-01"))
            .thenReturn(first)
            .thenThrow(new CatalogTemporaryException("Intermittent"))
            .thenReturn(recovered);

    assertEquals(first, gateway.fetch("BOOK-01"));

    assertThrows(
            CatalogTemporaryException.class,
            () -> gateway.fetch("BOOK-01"));

    assertEquals(recovered, gateway.fetch("BOOK-01"));
    assertEquals(recovered, gateway.fetch("BOOK-01"));
}
~~~

How to read it: turn 1 returns `first`; turn 2 throws the error; turn 3 returns `recovered`; turn 4 and later turns still return `recovered`. There is **no** automatic reset back to `first` once the sequence finishes.

To test a final response that is an error, change the chain to:

~~~java
when(gateway.fetch("BOOK-01"))
        .thenReturn(first)
        .thenThrow(new CatalogTemporaryException("Offline"));
~~~

Now turn 1 returns `first`, while turns 2, 3, 4... continue throwing `Offline`. If a different behavior is needed on turn 3, it must be declared:

~~~java
when(gateway.fetch("BOOK-01"))
        .thenReturn(first)
        .thenThrow(new CatalogTemporaryException("Offline"))
        .thenReturn(recovered);
~~~

This is also how you simulate an API that temporarily fails and then recovers within a multi-step scenario.

## 7. Response Chains and Argument Matchers

A response chain advances only when a call **matches the stubbing rule**. If concrete arguments are used:

~~~java
when(gateway.fetch("BOOK-01"))
        .thenThrow(new CatalogTemporaryException("Timeout"))
        .thenReturn(snapshot);
~~~

then calling `fetch("PEN-02")` does not consume responses from the `BOOK-01` chain. For a mock returning an object, an unmatched call normally returns `null`; under strict stubbing, an argument mismatch may also trigger a Mockito warning or error.

When inputs vary yet should share one chain, Mockito supports **argument matchers**:

~~~java
import static org.mockito.ArgumentMatchers.anyString;

when(gateway.fetch(anyString()))
        .thenThrow(new CatalogTemporaryException("Temporary outage"))
        .thenReturn(snapshot);
~~~

With this matcher, matching `fetch` calls receiving **non-null strings** will share the same response sequence. That can be helpful when the SKU value is not what is under test. However, using a broad matcher like `anyString()` can mask a bug where business logic passes the wrong SKU.

An example with two parameters:

~~~java
interface RemoteInventory {
    int stockAt(String sku, String warehouse);
}

// inventory is a mock of RemoteInventory.
when(inventory.stockAt(
        org.mockito.ArgumentMatchers.eq("BOOK-01"),
        org.mockito.ArgumentMatchers.anyString()))
        .thenReturn(5, 3);
~~~

Once a matcher is used for one parameter of a call, the remaining parameters must also be expressed with matchers, such as `eq("BOOK-01")`. Do not mix matchers with raw values in the same call because it readily causes `InvalidUseOfMatchersException`.

**Note:** Consecutive stubbing is based on the count of **matching** calls; it does not represent "return a new price after 5 seconds". To simulate clock-based logic, inject a `Clock` or time abstraction into the SUT rather than making tests depend on real wall-clock time.

## 8. Using `thenThrow` with the Right Exception Types

### 8.1. Unchecked Exceptions

Because `ProductGateway.fetch(String)` does not declare `throws`, we use an exception extending `RuntimeException`:

~~~java
when(gateway.fetch("BOOK-01"))
        .thenThrow(new CatalogTemporaryException("Gateway timeout"));
~~~

This is valid and accurately expresses the temporary error that `ProductCatalogService` is responsible for catching and retrying.

### 8.2. Checked Exceptions

If you want to stub a checked exception such as `IOException`, the method must declare that exception type (or a suitable supertype) in its signature:

~~~java
interface FileReaderPort {
    String read(String path) throws java.io.IOException;
}

// reader is a mock of FileReaderPort.
when(reader.read("catalog.csv"))
        .thenThrow(new java.io.IOException("Read failed"));
~~~

The snippet above must be inside a test method that declares `throws IOException` or handles checked exceptions per Java rules; setting up stubbing via `when(reader.read(...))` itself is still an expression subject to compile-time exception checking.

If the method does **not** declare a compatible checked exception, Mockito may reject configuring `thenThrow` with that checked exception. Do not work around this by arbitrarily swapping exception types just to make the test run; check the interface contract and real error types.

### 8.3. `thenThrow` an Instance or a Class?

Mockito supports both passing an **exception instance** and overloads taking an **exception class**, for example:

~~~java
when(gateway.fetch("BOOK-01"))
        .thenThrow(CatalogTemporaryException.class);
~~~

With the class overload, Mockito instantiates the exception when the method is called; the test should not rely on the message or identity of that instance. If you want to assert a specific message as in the retry example, pass an explicitly created **instance**:

~~~java
when(gateway.fetch("BOOK-01"))
        .thenThrow(new CatalogTemporaryException("Timeout"));
~~~

Using an instance gives clear control over the message, exception type, and error payload.

## 9. `void` Methods Need `doThrow`, Not `when(...).thenReturn(...)`

`thenReturn` applies to methods **with a return value**. A `void` method does not produce an expression to pass into `when(...)`. To simulate a failing side effect:

~~~java
interface NotificationSender {
    void send(String orderId);
}
~~~

Use the **doThrow** syntax:

~~~java
import static org.mockito.Mockito.doThrow;

doThrow(new IllegalStateException("Notification unavailable"))
        .when(notifier)
        .send("ORD-01");
~~~

Here `notifier` is a mock of `NotificationSender`. On a regular mock, `void` calls do nothing by default; stub an error only if the test scenario demands it.

You can declare a behavior chain for `void` using the `doNothing` / `doThrow` API family:

~~~java
import static org.mockito.Mockito.doNothing;
import static org.mockito.Mockito.doThrow;

doNothing()
        .doThrow(new IllegalStateException("Unavailable"))
        .when(notifier)
        .send("ORD-01");
~~~

The first call does nothing; the second and subsequent calls throw the exception. This is only suitable when **the interaction sequence is genuinely business-relevant**; do not add chains merely to simulate unimportant details.

## 10. Avoid Confusing Stub Overwriting with Consecutive Responses

The two snippets below **differ**:

~~~java
// A: two consecutive responses.
when(gateway.fetch("BOOK-01"))
        .thenReturn(first)
        .thenReturn(second);
~~~

~~~java
// B: setting up a new stubbing for the same call.
when(gateway.fetch("BOOK-01")).thenReturn(first);
when(gateway.fetch("BOOK-01")).thenReturn(second);
~~~

In snippet **A**, the first call returns `first`, and the next call returns `second`.

In snippet **B**, the later setup overwrites the active behavior for matching calls, so when the test begins calling the mock after those two setup lines, the result under the new stubbing is `second`; this is **not** a sequence of `first` then `second`.

There is also a trap when **re-stubbing a call already configured to throw**:

~~~java
when(gateway.fetch("BOOK-01"))
        .thenThrow(new CatalogTemporaryException("Always fails"));

// Dangerous: the new when(...) statement calls gateway.fetch(...) again
// while building the stubbing, which may trigger the old exception.
when(gateway.fetch("BOOK-01")).thenReturn(recovered);
~~~

With `when(mock.method())`, the argument expression of `when` is evaluated first. If the mock method already has a throwing stub, calling it during the new stub setup may throw before `thenReturn` ever runs.

When you genuinely need to replace an old stubbing, use the **doReturn** or **doThrow** family:

~~~java
org.mockito.Mockito.doReturn(recovered)
        .when(gateway)
        .fetch("BOOK-01");
~~~

Even so, in ordinary tests you should **configure a single chain** describing the scenario from the start rather than overwriting across multiple steps. That lets readers predict the response on every turn.

## 11. Spies and Safe Sequential Configuration

A **spy** wraps a real object and can run the real method if a call is not yet stubbed. Thus:

~~~java
// With a spy, spy.fetch(...) may run real code
// right during stubbing setup.
when(spy.fetch("BOOK-01")).thenReturn(snapshot);
~~~

If the real method makes network calls, touches a DB, or has side effects, that is undesirable in a unit test. Mockito provides:

~~~java
org.mockito.Mockito.doReturn(firstSnapshot)
        .doThrow(new CatalogTemporaryException("Offline"))
        .doReturn(recoveredSnapshot)
        .when(spy)
        .fetch("BOOK-01");
~~~

`doReturn(...).doThrow(...).doReturn(...)` can describe a sequence of responses without invoking the real method during setup.

Only use a spy when there is a concrete reason to preserve partial real behavior and observe/alter specific points. For infrastructure dependencies like gateways, an ordinary mock is usually simpler and safer. With an in-memory fake that already has explicit state, you can test through its real state rather than needing to spy individual calls.

## 12. Verifying Call Counts and Avoiding Refactor-Brittle Tests

`thenReturn` / `thenThrow` chains make test data easy to control, but stubbing itself **does not prove** the SUT called the gateway the expected number of times. You must run the real SUT code and verify the outcomes.

For the retry service:

~~~java
ProductSnapshot actual =
        service.loadWithRetry("BOOK-01", 3);

assertEquals(expected, actual);
verify(gateway, times(2)).fetch("BOOK-01");
~~~

The call count is part of the contract because the system **must not exceed the retry budget**. Here `times(2)` carries business value.

Conversely, for a service that merely reads the catalog once to calculate a price, verifying every internal call or scattering `verifyNoMoreInteractions` across tests can break tests during valid refactors. Only verify order/counts where they truly matter.

### 12.1. When to Use `ArgumentCaptor`

If the system retries with a complex request, each attempt might carry an **idempotency key**, parameters, or metadata that need inspection. In that case `ArgumentCaptor` collects arguments passed across multiple turns:

~~~java
org.mockito.ArgumentCaptor<String> skuCaptor =
        org.mockito.ArgumentCaptor.forClass(String.class);

verify(gateway, times(2)).fetch(skuCaptor.capture());

assertEquals(
        java.util.List.of("BOOK-01", "BOOK-01"),
        skuCaptor.getAllValues());
~~~

This only illustrates the technique of capturing multiple invocations. In a simple single-SKU example, `verify(gateway, times(2)).fetch("BOOK-01")` is already clear enough. A captor is more useful when you need to inspect multiple fields of a request built inside the SUT.

### 12.2. Verify Only Important Interactions

Questions to scope a test:

- **Is there a real retry count limit?** If so, verify the appropriate call count.
- **Is returning the right value after recovery required?** If so, assert the value returned by the SUT.
- **Is not retrying unrecoverable errors required?** If so, test the exception and a call count of one.
- **Is the call order of two internal helpers a business requirement?** If not, avoid verifying that order.

A good test combines **outputs** with targeted boundary interactions for clear reasons; it does not need to prescribe every line of how the service operates.

## 13. Common Mistakes

| Symptom | Possible Cause | How to Fix |
| --- | --- | --- |
| Third call still returns the second value | Mockito repeats the last response after the chain ends | That is expected behavior; declare a third element if a different one is needed |
| Third call keeps throwing the same exception | `thenThrow` was the last response | Append `thenReturn` afterward if you want to simulate recovery |
| Service unexpectedly receives `null` | SKU did not match stub, or was unstubbed | Check actual arguments and matchers; do not use `any()` to mask bugs |
| Results vary across tests | Shared state/mocks across test lifecycles | Create fresh mocks and configure chains per test |
| Test passes even though service retries too many times | Asserted only exception type; last response repeats | Verify call count when retry budget is part of the contract |
| `UnnecessaryStubbingException` | Stub was not called on the executed branch | Remove extra stubs; avoid blanket `lenient()` |
| `InvalidUseOfMatchersException` | Mixed matchers and raw arguments | Use `eq(...)` for remaining parameters |
| `thenReturn` cannot be used | Method returns `void` or incompatible value type | For `void` use `doThrow` or `verify`; for values stub the right type |
| Setting a new stub suddenly throws an error | Previous stub for that same call had `thenThrow` | Use `doReturn(...).when(...)` when replacement is needed |
| Spy runs real method during stub declaration | `when(spy.method())` may invoke real code | Consider `doReturn` / `doThrow` or use a plain mock |
| Checked exception error when stubbing | Method does not allow that exception type | Check `throws` signature and error contract |
| Test runs slowly or flakily | Retry uses real time/network in unit test | Stub gateway, isolate clock/scheduler, and avoid real sleeps |

### 13.1. Do Not Assume Strict Stubbing Checks Every Element of a Chain

`MockitoExtension` with strict stubbing can detect **a stubbing that is completely unused**. However, do not assume that failing to consume the third element of `thenReturn(a, b, c)` will automatically raise an "unused stubbing" error for that element. A chain still belongs to the same stubbing rule; to verify call budgets or early-exit branches, use appropriate business assertions/verifications.

### 13.2. Do Not Use Response Order to Simulate Unnecessarily Complex Data

If a test needs multiple SKUs with different prices, stub by **SKU argument**. If a test wants to prove a retry mechanism, stub by **consecutive calls**. Mixing the two goals without explanation makes tests hard to read and maintain.

For flows with many complex business states, a **stateful fake** or an input-controlled object can be much easier to understand than a chain of dozens of responses.

## 14. Practice Exercises

### Exercise 1 — Predict Each Call Turn

Given the configuration:

~~~java
when(gateway.fetch("BOOK-01"))
        .thenReturn(first)
        .thenThrow(new CatalogTemporaryException("E"))
        .thenReturn(second);
~~~

Write down the results of calls 1, 2, 3, 4, and 5 before running anything. Explain why call 4 does not wrap back to `first`.

### Exercise 2 — Retry Succeeding on the Third Attempt

Add a test to `ProductCatalogServiceTest`: the first and second calls throw `CatalogTemporaryException`, and the third returns `expected`. Call `loadWithRetry("BOOK-01", 3)`, assert the result, and use `verify(gateway, times(3))`.

### Exercise 3 — Staying Within the Retry Budget

Stub three consecutive calls all throwing errors, but set `maxAttempts = 2`. Predict the propagated exception, verify the call count, and explain why the third response is not consumed.

### Exercise 4 — Non-Retryable Error

Add an `IllegalArgumentException` thrown by the gateway, then check that the service propagates the error immediately and calls `fetch` exactly once. This may differ from production policy, yet reflects the current `catch` contract.

### Exercise 5 — Argument-Based vs. Turn-Based Stubbing

Declare a two-response chain for `BOOK-01` and an independent response for `PEN-02`. Call in order: `BOOK-01`, `PEN-02`, `BOOK-01`, `BOOK-01`. Predict all four results and explain how each rule applies.

### Exercise 6 — Early Exit on Success

Stub `thenReturn(snapshot).thenThrow(new CatalogTemporaryException("Should not run"))`; call `loadWithRetry("BOOK-01", 3)`, assert the result, and verify the gateway was called only once. Explain why the test does not need to force consuming the second error.

### Exercise 7 — Comparing Mock, Fake, and Spy

Try writing a fake `ProductGateway` that lets you configure a list of responses in memory. Compare the clarity of the fake against `thenReturn` / `thenThrow` for a two-attempt retry scenario. Only consider a spy when you genuinely need to run real fake behavior while also tracking calls.

## 15. End-of-Lesson Checklist

- [ ] Distinguish `thenReturn(a, b)` from declaring `when(...).thenReturn(...)` twice.
- [ ] Know that **the last response is repeated** after the chain is exhausted.
- [ ] Know that `thenThrow` can appear before, between, or after `thenReturn`.
- [ ] Explain why calls with non-matching parameters do not consume the intended sequence.
- [ ] Use `MockitoExtension` and stub only the responses the test branch needs.
- [ ] Write tests for retry success, exhausted attempts, and early exit.
- [ ] Use `verify(times(n))` when call count is an important part of the retry rule.
- [ ] Do not confuse `thenThrow` on value-returning methods with `doThrow` for `void`.
- [ ] Know the risk of `when(spy.method())` and how to use the `doReturn` family when needed.
- [ ] Do not rely on default mock answers or use broad matchers to hide bugs.
- [ ] Understand that unit tests with mocks do not replace integration/contract tests against real APIs and infrastructure.

**Remember:** A `thenReturn` / `thenThrow` chain is a tool for setting up scenarios of **dependency responses across calls**. The test must still run the real SUT logic and assert business behavior; verify only the interactions needed to protect the contract, especially retry limits and early termination.
