# Declaring Exceptions with `thenThrow` in Mockito

## 1. When Should a Dependency Throw an Exception?

A unit test does not only verify returned data when everything goes smoothly. In a Java application, a collaborator such as a repository, HTTP client, or inventory lookup gateway can also fail: the database loses connection, an external service is overloaded, data is invalid, or an operation is rejected. To test how the **system under test (SUT)** handles these cases without intentionally breaking real infrastructure, we configure a test double to throw a controlled exception.

For methods **with a return value**, Mockito provides `thenThrow(...)` in the stubbing chain:

```java
when(dependency.someMethod(argument))
        .thenThrow(new IllegalStateException("Dependency unavailable"));
```

This means: when the code calls that exact method with a matching argument, the mock throws `IllegalStateException` instead of returning a normal value. Mockito does not actually disconnect the network or touch the database; this error exists only within the scope of the test.

In this lesson, we will learn how to use `thenThrow` with an exception instance or class, create JUnit Jupiter tests for error-handling branches, distinguish checked/unchecked exceptions, and understand why **`void` methods require `doThrow(...)` instead of `when(...).thenThrow(...)`**.

## 2. Syntax and When the Exception Occurs

Two common forms are:

```java
// Pass an exception instance, controlling the message/cause.
when(stockGateway.availableUnits("SKU-9"))
        .thenThrow(new StockUnavailableException("Inventory API timeout"));

// Pass an exception class; Mockito creates the exception object when needed.
when(stockGateway.availableUnits("SKU-9"))
        .thenThrow(StockUnavailableException.class);
```

Suppose `StockGateway.availableUnits(String)` returns `int` and `StockUnavailableException` is an application unchecked exception. Both configurations cause a matching call to throw an exception, but there is a difference:

| Configuration style | What we control | When to use |
| --- | --- | --- |
| `thenThrow(new StockUnavailableException("timeout"))` | A specific exception instance, including message and cause if supported by the constructor | The SUT needs to log, map error information, or the test needs to check the message |
| `thenThrow(StockUnavailableException.class)` | The exception type; Mockito creates the instance instead of using a supplied one | The scenario only needs to test the branch by error type |

With the class form, you should not rely on a specific message or stack trace: Mockito may optimize exception creation and not provide as complete a stack trace as an exception thrown in normal code. If a test needs to verify a specific cause, pass an **instance**.

### What to understand about the stubbing process

```mermaid
flowchart TD
    A["Test configures when(...).thenThrow(...)"] --> B["SUT calls method on mock"]
    B --> C{"Call matches stubbing?"}
    C -->|Yes| D["Mockito throws configured exception"]
    C -->|No| E["Default answer or another stubbing"]
    D --> F{"Does SUT handle exception?"}
    F -->|Yes| G["Return alternative business result"]
    F -->|No| H["Exception propagates to caller"]
```

`thenThrow(...)` only **sets up behavior**. Writing the stubbing statement by itself does not prove that the SUT handles it properly. The test must also actually invoke the SUT and check the final result, state, or exception.

## 3. Practical Example: Staying Safe When the Inventory API Fails

Suppose `ReservationService` retrieves stock quantity from `StockGateway`; if there is enough stock, it saves a reservation via `ReservationStore`. The rules are:

- The reservation quantity must be positive and the item code must not be blank.
- If stock is insufficient, return `OUT_OF_STOCK` and do not save data.
- When the inventory API is disrupted with `StockUnavailableException`, return `RETRY_LATER`, **without saving the reservation**.
- If stock is sufficient, save the exact item code/quantity and return `RESERVED`.

The example uses Java 17, JUnit Jupiter, and Mockito. Each `public` declaration is placed in a `.java` file of the same name in package `com.example.reservation`.

### 3.1. Two interfaces describing the boundaries

```java
// StockGateway.java
package com.example.reservation;

public interface StockGateway {
    int availableUnits(String sku);
}
```

```java
// ReservationStore.java
package com.example.reservation;

public interface ReservationStore {
    void save(String sku, int quantity);
}
```

`StockGateway` has a return value, making it suitable for demonstrating `when(...).thenThrow(...)`. `ReservationStore.save(...)` is a `void` method; we will use it to contrast with `doThrow(...)` in a later section.

### 3.2. Application-defined exception

```java
// StockUnavailableException.java
package com.example.reservation;

public final class StockUnavailableException extends RuntimeException {
    public StockUnavailableException() {
        super("Stock service unavailable");
    }

    public StockUnavailableException(String message) {
        super(message);
    }

    public StockUnavailableException(String message, Throwable cause) {
        super(message, cause);
    }
}
```

This exception extends `RuntimeException`: it is an **unchecked exception**, so the `StockGateway` interface does not need to declare `throws` for Mockito to configure throwing it.

### 3.3. The system under test

```java
// ReservationService.java
package com.example.reservation;

import java.util.Objects;

public final class ReservationService {
    public enum Result {
        RESERVED,
        OUT_OF_STOCK,
        RETRY_LATER
    }

    private final StockGateway stockGateway;
    private final ReservationStore store;

    public ReservationService(StockGateway stockGateway,
                              ReservationStore store) {
        this.stockGateway = Objects.requireNonNull(stockGateway);
        this.store = Objects.requireNonNull(store);
    }

    public Result reserve(String sku, int quantity) {
        if (sku == null || sku.isBlank() || quantity <= 0) {
            throw new IllegalArgumentException("Invalid reservation");
        }

        int available;
        try {
            available = stockGateway.availableUnits(sku);
        } catch (StockUnavailableException ex) {
            return Result.RETRY_LATER;
        }

        if (available < quantity) {
            return Result.OUT_OF_STOCK;
        }

        store.save(sku, quantity);
        return Result.RESERVED;
    }
}
```

The `try/catch` block wraps only the **stock lookup** call. That way, a failure in `ReservationStore.save(...)` is not accidentally turned into `RETRY_LATER`. This is an intentional business decision: only `StockUnavailableException` from the stock gateway leads to a retry-later outcome.

## 4. Unit Tests with `thenThrow` and JUnit Jupiter

Place the test under `src/test/java/com/example/reservation/ReservationServiceTest.java`. `MockitoExtension` creates the mock fields before each test; the SUT is initialized explicitly via its constructor:

```java
package com.example.reservation;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class ReservationServiceTest {
    @Mock StockGateway stockGateway;
    @Mock ReservationStore store;

    private ReservationService service;

    @BeforeEach
    void setUp() {
        service = new ReservationService(stockGateway, store);
    }

    @Test
    void stockOutageReturnsRetryLaterAndDoesNotSave() {
        when(stockGateway.availableUnits("SKU-9"))
                .thenThrow(new StockUnavailableException("timeout"));

        ReservationService.Result actual = service.reserve("SKU-9", 2);

        assertEquals(ReservationService.Result.RETRY_LATER, actual);
        verifyNoInteractions(store);
    }

    @Test
    void classBasedExceptionStubbingAlsoTriggersRetry() {
        when(stockGateway.availableUnits("SKU-9"))
                .thenThrow(StockUnavailableException.class);

        assertEquals(ReservationService.Result.RETRY_LATER,
                service.reserve("SKU-9", 2));
        verifyNoInteractions(store);
    }

    @Test
    void insufficientStockDoesNotSave() {
        when(stockGateway.availableUnits("SKU-9")).thenReturn(1);

        assertEquals(ReservationService.Result.OUT_OF_STOCK,
                service.reserve("SKU-9", 2));
        verifyNoInteractions(store);
    }

    @Test
    void sufficientStockSavesReservation() {
        when(stockGateway.availableUnits("SKU-9")).thenReturn(5);

        assertEquals(ReservationService.Result.RESERVED,
                service.reserve("SKU-9", 2));
        verify(store).save("SKU-9", 2);
    }

    @Test
    void invalidQuantityFailsBeforeConsultingDependencies() {
        assertThrows(IllegalArgumentException.class,
                () -> service.reserve("SKU-9", 0));
        verifyNoInteractions(stockGateway, store);
    }
}
```

In the outage test, what needs to be confirmed is not "whether Mockito throws the right exception", but that **the service responds with `RETRY_LATER` and does not save the order** when receiving that exception. `verifyNoInteractions(store)` is valuable here because the business rule forbids saving a reservation when stock cannot be determined. Conversely, there is no need for `verifyNoMoreInteractions(...)` on every mock just to check implementation details that are not part of the requirements.

Run with `./gradlew test`, `.\gradlew.bat test` on Windows, or `mvn test`, depending on the project's build tool; the tests require JUnit Jupiter, `mockito-core`, and `mockito-junit-jupiter` on the test classpath. These snippets are designed for practice after configuring the libraries; the documentation does not assume the tests have already been run on the learner's machine.

## 5. If the SUT Does Not Catch the Exception: Use `assertThrows`

Not every dependency failure needs to be turned into a status code. If the SUT's contract is to **propagate** the exception for the caller to handle, the test must wrap the SUT call with `assertThrows(...)`:

```java
// Example of a class that only forwards stock lookup requests.
final class StockQueryService {
    private final StockGateway gateway;

    StockQueryService(StockGateway gateway) {
        this.gateway = gateway;
    }

    int getAvailable(String sku) {
        return gateway.availableUnits(sku);
    }
}

@Test
void propagatesStockOutageToCaller() {
    StockGateway gateway = org.mockito.Mockito.mock(StockGateway.class);
    when(gateway.availableUnits("SKU-9"))
            .thenThrow(new StockUnavailableException("timeout"));

    StockQueryService service = new StockQueryService(gateway);

    StockUnavailableException exception = assertThrows(
            StockUnavailableException.class,
            () -> service.getAvailable("SKU-9"));
    assertEquals("timeout", exception.getMessage());
}
```

This is an **additional snippet inside a test class** that imports `@Test`, `assertThrows`, `assertEquals`, `when`, and shares the previously defined production classes. `assertThrows` returns the caught exception, so we can check `message` or `cause` if that is part of the contract. Since `ReservationService` already catches `StockUnavailableException` and returns `RETRY_LATER`, using `assertThrows` to expect the exception to propagate out would be the wrong expectation.

## 6. Return First, Throw Later; or Recover After Failure

Mockito lets you declare **consecutive behavior** for the same call on a mock:

```java
when(stockGateway.availableUnits("SKU-9"))
        .thenThrow(new StockUnavailableException("temporary outage"))
        .thenReturn(5);
```

With the same argument `"SKU-9"`, the first call throws an exception; the second call returns `5`. If called again, Mockito normally continues using the last behavior. This can be used to test **retry** functionality or a recovery scenario between user requests.

Example testing two independent reservation requests:

```java
@Test
void secondAttemptCanSucceedAfterTemporaryFailure() {
    when(stockGateway.availableUnits("SKU-9"))
            .thenThrow(new StockUnavailableException("temporary outage"))
            .thenReturn(5);

    assertEquals(ReservationService.Result.RETRY_LATER,
            service.reserve("SKU-9", 2));
    assertEquals(ReservationService.Result.RESERVED,
            service.reserve("SKU-9", 2));

    verify(store).save("SKU-9", 2);
}
```

This test also belongs to the `ReservationServiceTest` defined earlier. It proves that the **second** request succeeds; it does not prove that `ReservationService` automatically retries within a single `reserve(...)` call, because the production code has no retry loop. Test names and assertions must accurately reflect the verified behavior.

## 7. Checked and Unchecked Exceptions: No Arbitrary Configuration

Java distinguishes `RuntimeException`/`Error` (unchecked) from checked exceptions such as `IOException`. Mockito respects the checked exception constraints of the mocked method: to use `thenThrow(new IOException(...))`, the method must allow that checked exception in its signature (`throws IOException` or an appropriate supertype).

```java
import java.io.IOException;

interface DocumentGateway {
    String read(String path) throws IOException;
}

DocumentGateway gateway = org.mockito.Mockito.mock(DocumentGateway.class);
when(gateway.read("invoice.txt"))
        .thenThrow(new IOException("file unavailable"));
```

In this standalone snippet, the code needs to sit inside a method permitted to declare `throws IOException` (such as a test `void test() throws IOException`) or handle the corresponding checked exception. Since `StockGateway.availableUnits(...)` **does not declare** `throws IOException`, writing `thenThrow(new IOException(...))` on that method is invalid under Mockito's rules and can cause a `MockitoException` during stubbing, rather than being a normal way to simulate an error.

To represent an I/O failure on an interface that does not declare checked exceptions, you can have the adapter translate it into an application-meaningful unchecked exception, and then mock that unchecked exception in unit tests. You should not change exception types just to make a test pass without remaining consistent with the production contract.

## 8. `void` Methods: Use `doThrow`, Not `thenThrow`

This is the easiest point to confuse in the **Exceptions and `void` Methods** chapter. The `when(mock.method()).thenThrow(...)` syntax requires `method()` to be an expression with a value; Java does not allow passing a `void` method into `when(...)`.

For `ReservationStore.save(...)`, which returns `void`, the right syntax is:

```java
import static org.mockito.Mockito.doThrow;

doThrow(new IllegalStateException("Database write failed"))
        .when(store).save("SKU-9", 2);
```

A test verifying that a write failure **is not swallowed** by the stock exception catch branch:

```java
@Test
void storeFailureIsNotMisreportedAsStockOutage() {
    when(stockGateway.availableUnits("SKU-9")).thenReturn(5);
    doThrow(new IllegalStateException("Database write failed"))
            .when(store).save("SKU-9", 2);

    IllegalStateException ex = assertThrows(
            IllegalStateException.class,
            () -> service.reserve("SKU-9", 2));

    assertEquals("Database write failed", ex.getMessage());
}
```

To add the snippet above into the test class from section 4, add `import static org.mockito.Mockito.doThrow;`. `doThrow(...).when(mock).voidMethod(...)` is the valid way to write it for `void`. As for an unstubbed `void`, a mock normally **does nothing**; if you want to explicitly express non-action in special cases you can use `doNothing()`, though for regular mocks that is usually redundant.

`doThrow(...)` can also be used with methods that have a return value, especially when working with a **spy**. With a spy, `when(spy.realMethod())` may invoke the real method immediately while setting up stubbing; the `doThrow(...).when(spy).realMethod(...)` syntax avoids the real call at setup time. Only use a spy when there is a clear reason, as it easily makes tests depend on internal state and implementation.

## 9. Argument Matchers and Exceptions Occurring Only for the Tested Case

Not every call has to throw an error. If you want the failure to happen only for one SKU, use a specific argument:

```java
when(stockGateway.availableUnits("SKU-9"))
        .thenThrow(new StockUnavailableException("SKU-9 unavailable"));
```

If every SKU fails in the scenario (and the test does not care about the SKU), you can use a matcher:

```java
import static org.mockito.ArgumentMatchers.anyString;

when(stockGateway.availableUnits(anyString()))
        .thenThrow(new StockUnavailableException("inventory API unavailable"));
```

`anyString()` matches non-null strings; do not treat it as a way to ignore errors from passing `null`. If the exact argument is part of the contract, using `eq("SKU-9")` or the literal string `"SKU-9"` helps the test catch the SUT passing the wrong ID. When combining multiple matchers in the same call, follow Mockito's rule: once a matcher is used for one argument, the remaining arguments must also be expressed with corresponding matchers (such as `eq(...)`).

In the strict stubbing mode of `MockitoExtension`, configuring `"SKU-9"` while the SUT calls `"SKU-8"` can lead to an argument mismatch warning (`PotentialStubbingProblem`). Do not use broad matchers just to mask that error. A good test sets up the exact parameters actually needed for the scenario.

## 10. Common Mistakes When Using `thenThrow`

| Symptom | Common cause | How to fix |
| --- | --- | --- |
| Does not enter the `catch` branch | Mock is not used by the SUT, or the call does not match the stub | Pass the right mock into the SUT; check parameters and execution path |
| Test throws exception outward instead of returning expected result | SUT does not catch the configured exception type | Check the error-handling contract, catch the right type, and check the `try` scope |
| Compiler rejects `when(mock.save(...))` | `save(...)` returns `void` | Switch to `doThrow(...).when(mock).save(...)` |
| `MockitoException` with checked exception | Exception is not declared in the mocked method's signature | Use a valid checked exception or an unchecked exception matching the contract |
| `UnnecessaryStubbingException` | Error was stubbed, but the test branch never calls the dependency | Remove unused stubs; do not use `lenient()` to routinely hide issues |
| Test only checks `verify(...)` without checking error handling | Verifies interactions while ignoring the outcome observed by the user | Assert the final result or exception of the SUT |
| `thenThrow(...)` is placed after the SUT has already run | Stubbing happens too late | Configure mocks in the Arrange step, before the Act step |
| Test is flaky due to using a spy | Real method runs during stubbing or spy holds real state | Consider mocking an interface; if a spy is needed, prefer `doThrow`/`doReturn` syntax |

### Arrange – Act – Assert checklist for error testing

1. **Arrange:** Identify which dependency fails, which exception type, and for which arguments; configure `when(...).thenThrow(...)` or `doThrow(...)` for `void`.
2. **Act:** Call the **business method of the SUT**, not just the mock directly to prove Mockito knows how to throw errors.
3. **Assert:** Verify whether the SUT turns the error into a fallback result, propagates the exception, or stops side effects according to the **business contract**.
4. **Selective interaction checks:** Only use `verify`, `verifyNoInteractions`, or `ArgumentCaptor` when call count, sent data, or absence of side effects is a requirement to guarantee.

## 11. Practice Exercises

1. **Exception from the stock gateway:** Change the outage test to use `thenThrow(StockUnavailableException.class)` and explain why you should not assert a specific message with the class form.
2. **Recovery after failure:** Set up the first call to throw `StockUnavailableException` and the second call to return stock `5`. Verify that two calls to `reserve(...)` return `RETRY_LATER` then `RESERVED`; clearly identify whether there is an automatic retry mechanism.
3. **Exception from a `void` operation:** Make `ReservationStore.save(...)` throw `IllegalStateException` using `doThrow(...)`. Write `assertThrows(...)` on the SUT and distinguish it from the caught stock exception.
4. **Insufficient stock case:** Keep the stub `availableUnits("SKU-9")` returning `1` and try adding `thenThrow(...)` for an unused ID. Identify why strict stubbing may report an unnecessary setup.
5. **Checked exception:** Create `DocumentGateway.read(...) throws IOException`, make the mock throw `IOException`, and verify with `assertThrows`. Then try redesigning the contract if callers should not be exposed to checked exceptions.

**Key takeaway:** `thenThrow(...)` is a tool for generating **controlled** exceptions from a mocked method with a return value. Test the SUT's reaction rather than just testing Mockito's mechanics. Use `doThrow(...)` for `void` methods, ensure the exception type conforms to the Java signature, and configure stubs with the right arguments. Only verify interactions that truly belong to the contract, so tests stay reliable during refactoring.
