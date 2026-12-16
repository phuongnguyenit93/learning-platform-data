# Distinguishing Stubbed Behavior from Verified Calls

## 1. Two Operations That Often Appear Side by Side Yet Serve Different Roles

In Java unit tests with Mockito, we often see two statements:

```java
when(stockLookup.availableUnits("SKU-7")).thenReturn(5);
verify(stockLookup).availableUnits("SKU-7");
```

At first glance, both mention `availableUnits("SKU-7")`. However, **the first line declares a simulated response (stubbing)**, whereas **the second line verifies that a call actually occurred (interaction verification)**. They answer two completely different questions:

- **Stubbing:** "If the unit under test calls this collaborator like this, what data or error will it receive?"
- **Verification:** "While executing the business behavior, was the collaborator actually called as expected?"

This is core material in the **Interaction Verification** chapter. Understanding this boundary clarifies when to use `when(...).thenReturn(...)`, `verify(...)`, `times(...)`, `never()`, or `ArgumentCaptor` without turning tests into fragile copies of internal code structure.

In this lesson, we use an inventory reservation scenario: `ReservationService` must query inventory via `StockLookup` before asking `ReservationStore` to save an order. Examples use **Java 17, JUnit Jupiter 5, and Mockito 5**; no real database or API is required.

## 2. Comparing Stubbing and Verification

| Aspect | Behavior declaration (stubbing) | Call verification (verification) |
| --- | --- | --- |
| Purpose | Controls **indirect inputs** the SUT will receive | Checks the SUT's **actual interactions** with collaborators |
| Common APIs | `when(...).thenReturn(...)`, `thenThrow(...)`, `doReturn(...)` | `verify(...)`, `times(...)`, `never()`, `verifyNoInteractions(...)` |
| Typical placement | **Arrange**, before calling the SUT | **Assert**, after calling the SUT |
| If SUT does not call the stubbed method | No response is consumed; strict stubs may warn of redundant stubbing | `verify(...)` expecting that call will **fail** |
| If SUT calls an unstubbed method | Mock uses *default answer* (e.g., `0` for `int`) | `verify(...)` can still confirm the call occurred |
| What is proven | Test condition was configured for **matching** calls | Matching call actually happened with the required count/arguments |
| What is **not** proven | Does not prove the SUT called the method or returned the right result | Does not configure return values, does not by itself prove the business result is right |

Both operations can appear together in one test if the contract requires both a **dependent input** and an **observable effect**. Yet having a `when` does not require a matching `verify`.

### 2.1. Test Flow Diagram

```mermaid
flowchart TD
    A["Arrange: when querying SKU-7, mock returns 5"] --> B["Act: call SUT.reserve(SKU-7, 2)"]
    B --> C["SUT calls StockLookup.availableUnits"]
    C --> D["Mockito supplies value from stub"]
    D --> E["SUT decides and calls ReservationStore.save"]
    E --> F["Assert: check returned status"]
    F --> G["Verify: check actual save call"]
```

When writing `when(stockLookup.availableUnits("SKU-7")).thenReturn(5)`, Mockito processes the mock call to **register the stub**. Yet that setup operation is not the **SUT querying inventory**. When verifying business calls, Mockito separates stubbing setup from real invocations to be verified; never treat a `when(...)` line as evidence that a `verify` succeeded.

## 3. Defining the Business Contract Before Choosing `verify`

Suppose the system has the following rules:

1. Item code must not be blank and reservation quantity must be positive.
2. If stock is less than the requested quantity, return `OUT_OF_STOCK` and **do not save**.
3. If stock is sufficient, create a save request with the **exact item code and quantity**, then return `RESERVED`.
4. Invalid input must be rejected before querying stock or writing data.

When designing test cases, we distinguish:

| Scenario | Value to stub | Outcome to assert | Interaction to verify |
| --- | --- | --- | --- |
| Stock 5, request 2 | `availableUnits("SKU-7") → 5` | `RESERVED` | Save strictly one `Reservation("SKU-7", 2)` |
| Stock 1, request 2 | `availableUnits("SKU-7") → 1` | `OUT_OF_STOCK` | Do not call store to save |
| Quantity 0 | **No stub needed** | Throw `IllegalArgumentException` | Do not call stock lookup or store |

Because `ReservationStore.save(...)` is a **side effect** returning no data, we need to verify its call to ensure the reservation is saved. For `StockLookup.availableUnits(...)`, we mainly need data for the SUT to make decisions; if the number of stock lookups **is not in the contract**, there is no need to `verify` that method.

## 4. Creating Production Components in Java

Place three interfaces/records/classes under package `com.example.reservation`, each declared `public` in its matching Java file under `src/main/java/com/example/reservation/`.

### 4.1. Dependency Contracts

```java
// StockLookup.java
package com.example.reservation;

public interface StockLookup {
    int availableUnits(String sku);
}
```

```java
// ReservationStore.java
package com.example.reservation;

public interface ReservationStore {
    void save(Reservation reservation);
}
```

```java
// Reservation.java
package com.example.reservation;

public record Reservation(String sku, int quantity) {}
```

`StockLookup` is an **indirect input** source; `ReservationStore` is an **outgoing side-effect** boundary. `Reservation` is a Java record so it has value-based `equals/hashCode` by default, convenient for verifying business data.

### 4.2. System Under Test (SUT)

```java
// ReservationService.java
package com.example.reservation;

import java.util.Objects;

public final class ReservationService {
    public enum Result {
        RESERVED,
        OUT_OF_STOCK
    }

    private final StockLookup stockLookup;
    private final ReservationStore store;

    public ReservationService(StockLookup stockLookup,
                              ReservationStore store) {
        this.stockLookup = Objects.requireNonNull(stockLookup, "stockLookup");
        this.store = Objects.requireNonNull(store, "store");
    }

    public Result reserve(String sku, int quantity) {
        if (sku == null || sku.isBlank() || quantity <= 0) {
            throw new IllegalArgumentException("Invalid reservation");
        }

        if (stockLookup.availableUnits(sku) < quantity) {
            return Result.OUT_OF_STOCK;
        }

        store.save(new Reservation(sku, quantity));
        return Result.RESERVED;
    }
}
```

Constructor injection lets tests replace the two infrastructure components with Mockito mocks while still executing the **real logic** of `ReservationService`. Do not mock the SUT itself: if you stub `reserve(...)`, the unit test only tests Mockito again, not the reservation business logic.

## 5. Complete Test: Stub Data, Verify Side Effect

Create `src/test/java/com/example/reservation/ReservationServiceTest.java` in a project with JUnit Jupiter and `mockito-junit-jupiter` installed:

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
    @Mock StockLookup stockLookup;
    @Mock ReservationStore store;

    private ReservationService service;

    @BeforeEach
    void setUp() {
        service = new ReservationService(stockLookup, store);
    }

    @Test
    void savesReservationWhenEnoughStockIsAvailable() {
        // Arrange: configure the result of the stock-lookup dependency.
        when(stockLookup.availableUnits("SKU-7")).thenReturn(5);

        // Act: execute the real logic of the SUT.
        ReservationService.Result actual = service.reserve("SKU-7", 2);

        // Assert: two observable aspects per the contract.
        assertEquals(ReservationService.Result.RESERVED, actual);
        verify(store).save(new Reservation("SKU-7", 2));
    }

    @Test
    void doesNotSaveWhenStockIsInsufficient() {
        when(stockLookup.availableUnits("SKU-7")).thenReturn(1);

        ReservationService.Result actual = service.reserve("SKU-7", 2);

        assertEquals(ReservationService.Result.OUT_OF_STOCK, actual);
        verifyNoInteractions(store);
    }

    @Test
    void invalidQuantityDoesNotUseDependencies() {
        assertThrows(IllegalArgumentException.class,
                () -> service.reserve("SKU-7", 0));

        verifyNoInteractions(stockLookup, store);
    }
}
```

Key points in the success test:

- `when(stockLookup.availableUnits("SKU-7")).thenReturn(5)` **declares** stock as 5 so the SUT can enter the success branch. This line **does not confirm** the SUT read stock.
- `assertEquals(RESERVED, actual)` checks the **return value** for the caller.
- `verify(store).save(new Reservation("SKU-7", 2))` checks the **data-saving side effect** happened **exactly once** with the right values. Mockito uses `Reservation.equals(...)` to compare arguments.

If you forget `when(...)` in the success test, the mock's default return for `int` is typically `0`; the SUT returns `OUT_OF_STOCK` and the assertion fails. If you only declare `when(...)` without calling `service.reserve(...)`, the test proves no behavior at all.

The examples run via `./gradlew test` (or `.\gradlew.bat test` on Windows) or `mvn test` when the project has configured the JUnit Platform runner. This lesson does not replace your project's build configuration.

## 6. First Conceptual Mistake: Stubbing Does Not Prove a Call Occurred

Consider a **misguided** test snippet that only writes:

```java
@Test
void misleadingStubOnlyTest() {
    StockLookup stock = org.mockito.Mockito.mock(StockLookup.class);

    when(stock.availableUnits("SKU-7")).thenReturn(5);

    // No SUT call, no assertion.
}
```

In a test using a manually created mock as above, the code can finish without validating anything. In a test with `MockitoExtension` and strict stubbing, the unused `when(...)` may trigger `UnnecessaryStubbingException`. **An unused-stub warning does not turn a stub into business proof**: it merely helps spot potentially redundant or wrong setup.

If after stubbing we add:

```java
verify(stock).availableUnits("SKU-7");
```

without calling the SUT beforehand, `verify` must fail: there is no business invocation to verify. The `when(...)` line in Arrange is not treated as the SUT having called the mock.

## 7. Second Conceptual Mistake: Verify Does Not Guarantee the Right Response or Result

An **unstubbed** mock still records invocations. The example below intentionally illustrates a **weak test**, which should not be kept as a real business test:

```java
@Test
void weakTestChecksOnlyThatStockWasConsulted() {
    StockLookup stock = org.mockito.Mockito.mock(StockLookup.class);
    ReservationStore store = org.mockito.Mockito.mock(ReservationStore.class);
    ReservationService service = new ReservationService(stock, store);

    service.reserve("SKU-7", 2);

    verify(stock).availableUnits("SKU-7"); // Pass.
}
```

`verify(stock)` succeeds because the SUT did indeed call the stock lookup. However, because the `int`-returning method was not stubbed, Mockito returns the default `0` and the SUT takes the `OUT_OF_STOCK` branch. The test above **does not prove a reservation succeeded**, even though it displays green.

To test the success scenario, we must **stub suitable stock**, invoke the SUT, and **assert the result or side effect per the contract**. `verify` cannot substitute for asserting `RESERVED` status or the save requirement.

## 8. Call Verification Modes in Mockito

After the SUT has run, `verify(...)` has several modes, though you should only use modes reflecting real requirements:

| Mockito code | Meaning | When to use |
| --- | --- | --- |
| `verify(store).save(reservation)` | Call with matching arguments occurred **exactly once** (defaults to `times(1)`) | A valid order may only be saved once |
| `verify(store, times(2)).save(reservation)` | Exactly twice | Business rule requires twice, not merely because current code has two steps |
| `verify(store, never()).save(any())` | No `save` calls matching `any()` | Want to forbid saving in an error scenario (note `any()` matches null in modern Mockito) |
| `verify(stockLookup, atLeastOnce()).availableUnits("SKU-7")` | One or more calls | Only when exact count does not matter, yet querying stock is mandatory |
| `verifyNoInteractions(store)` | No invocations on mock `store` | Error behavior must avoid any side effect from store |
| `verifyNoMoreInteractions(store)` | No remaining unverified invocations on mock | Only when the contract requires controlling every remaining interaction |

With `verify(mock).method(...)`, `times(1)` is already the default, so there is no need to write `times(1)` unless it improves clarity. `never()` is equivalent to `times(0)` for the specified call.

Additional illustrative snippet (placed inside a test class with corresponding imports):

```java
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.atLeastOnce;
import static org.mockito.ArgumentMatchers.any;

// After executing the SUT:
verify(store, times(1)).save(new Reservation("SKU-7", 2));
verify(stockLookup, atLeastOnce()).availableUnits("SKU-7");

// When stock is insufficient, use one of two forms:
verify(store, never()).save(any());
// Or stricter: forbid all calls to store.
verifyNoInteractions(store);
```

These are **options per scenario**, not a list of statements to run consecutively in a single test. If you want `verify(..., never())` for a specific `Reservation`, specify that argument; if you want to prove **there were no saves at all**, `verifyNoInteractions(store)` usually expresses intent more directly.

## 9. Matchers in Stubbing and in Verification

Both `when(...)` and `verify(...)` can use `ArgumentMatchers`, yet that does not give them the same function:

```java
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.ArgumentMatchers.eq;

// Arrange: any non-null SKU is simulated as having 5 units.
when(stockLookup.availableUnits(anyString())).thenReturn(5);

// Act: SUT receives SKU-7.
service.reserve("SKU-7", 2);

// Assert: check only the call querying exact SKU-7 if the contract requires it.
verify(stockLookup).availableUnits(eq("SKU-7"));
```

A matcher in **stubbing** decides **which calls receive the fake response**; a matcher in **verification** decides **which calls count as matching the expectation**. Overly broad `anyString()` can mask wrong IDs if IDs matter, so use `"SKU-7"` right in the stub when configuring specifically for that scenario.

When a method has multiple parameters, do not mix matchers with literal values in **the same Mockito call**:

```java
// Wrong if a matcher is already used for one parameter:
verify(gateway).send("SKU-7", anyString());

// Right:
verify(gateway).send(eq("SKU-7"), anyString());
```

This snippet illustrates only the rule, assuming a collaborator `gateway` with method `send(String, String)`. Doing this wrong causes Mockito to throw `InvalidUseOfMatchersException`. Do not save a matcher's return value into a variable and use it outside `when`/`verify`.

## 10. Using `ArgumentCaptor` When You Must Inspect Sent Data

In `ReservationService`, the argument to `save(...)` is a record with value-based `equals`. Therefore, the shortest approach remains:

```java
verify(store).save(new Reservation("SKU-7", 2));
```

If a request is more complex and needs multiple diagnostic assertions, `ArgumentCaptor` can be used:

```java
import org.mockito.ArgumentCaptor;
import static org.junit.jupiter.api.Assertions.assertEquals;

when(stockLookup.availableUnits("SKU-7")).thenReturn(5);
service.reserve("SKU-7", 2);

ArgumentCaptor<Reservation> captor =
        ArgumentCaptor.forClass(Reservation.class);
verify(store).save(captor.capture());

Reservation saved = captor.getValue();
assertEquals("SKU-7", saved.sku());
assertEquals(2, saved.quantity());
```

This snippet is **an alternative way** to write the assertion section in a test already having `stockLookup`, `store`, and `service`; it is not a standalone Java file. `capture()` appears inside `verify(...)`, so the captor records the **argument of an invocation that occurred**. It does not itself cause `save(...)` to be called. If the SUT does not call `save(...)`, verification fails.

Do not use a captor or check every small field if comparing `Reservation` by value already suffices: the more unnecessary checks, the harder tests are to maintain.

## 11. `verifyNoInteractions`, `verifyNoMoreInteractions`, and Strict Stubbing

These three concepts are easily confused:

### 11.1. No Interactions at All

```java
verifyNoInteractions(stockLookup, store);
```

This statement proves the mocks **have not received any business invocations**. It fits branches that reject input data before accessing dependencies.

### 11.2. No Remaining **Unverified** Interactions

```java
verify(store).save(new Reservation("SKU-7", 2));
verifyNoMoreInteractions(store);
```

Unlike `verifyNoInteractions`, this approach **permits** verified calls and only objects to *unverified* calls. For example, if the SUT also calls `store.flush()`, the second statement can fail even though the business contract does not care about `flush()`. Thus, do not add `verifyNoMoreInteractions(...)` out of habit.

### 11.3. Strict Stubbing Is Not Verification

`MockitoExtension` commonly uses `STRICT_STUBS` mode:

- If a stub is never used, Mockito can report `UnnecessaryStubbingException`.
- If a call does not match the stubbed arguments, Mockito can report `PotentialStubbingProblem` in certain situations.
- In `STRICT_STUBS` mode, **an invocation using a valid stub is treated as already verified** for the purpose of `verifyNoMoreInteractions(...)`; under other strictness configurations, stubbed interactions may still count as unverified.

These safeguards help catch wrong setup, **not replace assertions on business outcomes**. In particular, a mock reporting "stub was used" does not mean the SUT saved the order or computed the right quantity. A green test still needs checks on important outputs/side effects. Avoid switching entire tests to `lenient()` just to silence unused stubs; it is better to remove unused setup and declare only data needed for each test.

## 12. Verifying Order: When Is `InOrder` Part of the Contract?

Mockito provides `InOrder` to verify invocation order across mocks:

```java
import org.mockito.InOrder;
import static org.mockito.Mockito.inOrder;

InOrder order = inOrder(stockLookup, store);
order.verify(stockLookup).availableUnits("SKU-7");
order.verify(store).save(new Reservation("SKU-7", 2));
```

The illustrative snippet assumes the SUT ran once on the sufficient-stock branch; if data is not stubbed with sufficient stock, `save` will not happen. Require **reading stock before saving** only if that is a mandatory business or safety condition. If the service is refactored to a parallel read-and-prepare mechanism whose result is right and breaks no contract, overly tight order verification can cause tests to fail needlessly.

In many cases, asserting `RESERVED` and `verify(store).save(...)` is enough without `InOrder`. A **just-enough interaction test** is one that expresses the exact constraints users or external systems truly expect.

## 13. Common Errors and How to Fix Them

| Symptom | Common cause | How to handle |
| --- | --- | --- |
| Has `when(...).thenReturn(...)` yet tests nothing | Only arranged response, never ran/asserted SUT | Add Act and business assertions |
| `verify(mock).method(...)` fails even though stubbed | Stub does not create a business invocation | Call SUT before `verify`, check execution path |
| `verify(...)` passes yet business outcome is wrong | Verified only the call, did not check output | Add `assertEquals`/`assertThrows` or inspect side effect |
| `verify(..., times(1))` fails because called twice | SUT calls repeatedly or test constrains count too tightly | Determine whether invocation count belongs to the contract |
| `verifyNoInteractions(store)` fails | SUT still called store | Check branches and side-effect rules |
| `verifyNoMoreInteractions(...)` turns test red on refactor | Test constrains minor unimportant details | Verify only important behaviors |
| `UnnecessaryStubbingException` | Stubbed data did not participate in the scenario | Remove unused stub, do not overuse `lenient()` |
| `PotentialStubbingProblem` | Stubbed argument A yet SUT called B | Check IDs/matchers and business flow |
| `ArgumentCaptor.getValue()` has no data | No call was captured successfully | Use captor in `verify` after Act |
| Verified the wrong object | SUT uses a different dependency instance than the test verifies | Pass the exact mock into the SUT constructor |

## 14. Practice Exercises

1. **Stub without verifying:** Write a test that only configures `when(stockLookup.availableUnits("SKU-7")).thenReturn(5)` without calling the SUT. Explain why the test has not proven business logic; observe strict-stubs warnings if using `MockitoExtension`.
2. **Verify without stubbing:** Call `reserve("SKU-7", 2)` on an unstubbed `StockLookup` mock and then `verify(stockLookup).availableUnits("SKU-7")`. The test may turn green, yet what is the actual result? Add a suitable assertion to catch the flaw.
3. **Forbid side effects:** With stock of only 1 unit, verify the SUT returns `OUT_OF_STOCK` and `verifyNoInteractions(store)`. Intentionally modify the SUT to save even when out of stock; the test must fail.
4. **Exact call count:** Suppose the contract forbids saving an order twice. Add a bug that calls `store.save(...)` twice in the sufficient-stock branch, then observe how `verify(store).save(...)` catches it.
5. **ArgumentCaptor:** Replace record-equality verification with a captor, asserting `sku` and `quantity` separately. Change the saved quantity in the SUT to produce a red test.
6. **Avoid brittle tests:** There is a `verifyNoMoreInteractions(stockLookup, store)` solely to keep every call untouched. Identify what truly belongs to the contract and remove the remaining checks.

### Checklist Before Finishing

- [ ] I can distinguish **configuring responses** from **verifying invocations that occurred**.
- [ ] I always run the real SUT before verifying.
- [ ] I assert business outcomes, not just check that a mock was called.
- [ ] I only verify side effects or call counts/order when required by the contract.
- [ ] I understand `verify(mock).method()` defaults to strictly once.
- [ ] I choose `verifyNoInteractions` or `verifyNoMoreInteractions` according to their exact meanings.
- [ ] I do not confuse strict stubbing with a business assertion.
- [ ] I use `ArgumentCaptor` when I need to inspect sent data where direct comparison is not clear enough.

**Remember:** `when(...).thenReturn(...)` describes **what a collaborator will return when called**, while `verify(...)` checks **how the collaborator was called** during the executed behavior. The two techniques complement rather than replace each other; what matters most remains asserting outcomes and effects against the business contract. A good unit test both isolates dependencies with test doubles and verifies **just enough** necessary interactions so it does not become brittle on refactor.
