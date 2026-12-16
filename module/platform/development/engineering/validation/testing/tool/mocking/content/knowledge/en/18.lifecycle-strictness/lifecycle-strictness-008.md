# How `reset` and `clearInvocations` Differ in the State They Clear

In the **Lifecycle and Strictness** chapter of the `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING` module, we practice using test doubles and Mockito to isolate dependencies in Java unit tests. Once a mock has been stubbed and has received calls, Mockito stores information serving two distinct purposes: **how the mock will respond in the future** and **which interactions occurred in the past**.

Two APIs that are easily confused are `Mockito.reset(mock)` and `Mockito.clearInvocations(mock)`. Both clear **invocation history** used by `verify`, yet only `reset` also removes **configured stubbing**. Picking the wrong API can cause tests to receive unexpected default values, miss an interaction that already happened, or produce execution-order-dependent results.

> **Brief distinction:** `clearInvocations` forgets recorded calls while **keeping stubbed responses**; `reset` forgets both calls and **stubbed responses**. Neither API means "undo business side effects that already occurred".

## Learning objectives

After this lesson, you will be able to:

1. Distinguish a Mockito mock's **stubbing** from its **invocation history**.
2. Explain the effect of `reset(...)` and `clearInvocations(...)` on `when(...).thenReturn(...)`, `thenThrow(...)`, `doAnswer(...)`, and `verify(...)`.
3. Write JUnit 5 tests proving a mock still returns old responses after `clearInvocations`, yet reverts to **default answers** after `reset`.
4. Understand what is **not cleared**: state of real objects/spies, I/O side effects, variables external to the mock, and data already captured via `ArgumentCaptor`.
5. Know why **fresh mocks per test**, combined with strict stubbing, should be preferred over overusing these two clearing commands in business tests.

## 1. Two kinds of state to separate

A Mockito mock can hold both simultaneously:

- **Stubbing**: response rules, such as `when(rates.feeFor("CITY")).thenReturn(25_000L)`, or exception rules like `thenThrow(...)`.
- **Invocation history**: calls Mockito recorded while running the SUT, such as `rates.feeFor("CITY")` or `publisher.publish(quote)`. `verify`, `times`, `never`, and `verifyNoInteractions` inspect this history.

Example:

```java
when(rates.feeFor("CITY")).thenReturn(25_000L); // stubbing

long fee = rates.feeFor("CITY");                // actual invocation
assertEquals(25_000L, fee);                    // result assertion
verify(rates).feeFor("CITY");                  // history check
```

This is an excerpt inside a test that already has the `rates` mock and JUnit/Mockito imports. Calls used to configure stubs do not have the same meaning as SUT calls being verified: **tests should verify the SUT's real behavior**, not test Mockito's setup mechanics.

### Exact comparison table

| Aspect examined | `clearInvocations(mock)` | `reset(mock)` |
| --- | --- | --- |
| Recorded invocation history | **Cleared** | **Cleared** |
| `verify` results for calls prior to clearing | No longer observable | No longer observable |
| Configured `when(...).thenReturn(...)` | **Kept** | **Cleared** |
| Configured `thenThrow(...)`, `doThrow(...)`, `thenAnswer(...)` | **Kept** | **Cleared** |
| New calls after the operation | Recorded from scratch | Recorded from scratch |
| Response when calling a previously stubbed method again | Still receives stubbed response | Uses mock's **default answer**, unless re-stubbed |
| The mock object reference itself in variables/constructors | Still the same reference | Still the same reference |
| Real state of spies, files, DBs, or external systems | **Not undone** | **Not undone** |
| Need in simple, independent tests | Rarely needed | Rarely needed |

**Default answer examples:** on an ordinary mock with no stubbing, methods returning `long` usually return `0L`, and `boolean` returns `false`. For reference types, default return values depend on the return type and Mockito configuration; do not assume every object returns `null`. On a **spy**, which calls real methods by default, deleting stubs does not mean "returns 0" — it can cause the real method to run again.

### Illustrating the two independent axes

```mermaid
flowchart TD
    A["Mock has stubs and received calls"] --> B{"Management operation"}
    B -->|"clearInvocations(mock)"| C["Clear invocation history<br/>Keep stubbing"]
    B -->|"reset(mock)"| D["Clear invocation history<br/>Clear stubbing"]
    C --> E["New calls: use old stubs<br/>and record fresh history"]
    D --> F["New calls: use default answer<br/>or new stubs, record fresh history"]
```

This is **Mockito-managed state**, not business state of the system.

## 2. SUT and collaborators for the Java 17 example

Consider a delivery-fee quoting service. `DeliveryQuoteService` takes a delivery zone, queries `RateGateway`, and publishes a quote via `QuotePublisher`. The two external ports are replaced by mocks; the service remains the real object.

Production code, which can be placed in separate files within the same package:

```java
interface RateGateway {
    long feeFor(String zone);
}

interface QuotePublisher {
    void publish(DeliveryQuote quote);
}

record DeliveryQuote(String zone, long feeVnd) {}

final class DeliveryQuoteService {
    private final RateGateway rates;
    private final QuotePublisher publisher;

    DeliveryQuoteService(RateGateway rates, QuotePublisher publisher) {
        this.rates = rates;
        this.publisher = publisher;
    }

    DeliveryQuote quoteFor(String zone) {
        if (zone == null || zone.isBlank()) {
            throw new IllegalArgumentException("Zone is required");
        }

        long fee = rates.feeFor(zone);
        if (fee <= 0) {
            throw new IllegalStateException("Fee is unavailable");
        }

        DeliveryQuote result = new DeliveryQuote(zone, fee);
        publisher.publish(result);
        return result;
    }
}
```

`rates.feeFor(...)` represents externally fetched data, while the rule "if the fee is invalid, do not issue a quote" belongs to the SUT logic under test. `DeliveryQuote` is a Java `record` with value-based `equals`, so tests can compare it directly without mocking records.

Scenario demonstrating the difference:

1. Stub `rates.feeFor("CITY")` to return `25_000L`, call the SUT, and observe the publisher.
2. Clear interaction history, then call again. With `clearInvocations`, **the stub remains in effect**.
3. Create another scenario with `reset`. After reset, **the stub is gone**; an ordinary `rates` mock returns `0L`, so the SUT throws an error and publishes no quote.

Both scenarios use **two separate tests**, avoiding mixing reset and clear in one hard-to-follow flow.

## 3. Complete test: difference proved through behavior

Assume the project has JUnit Jupiter, `mockito-core`, and `mockito-junit-jupiter`. Place `DeliveryQuoteServiceTest.java` in the same package:

```java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.clearInvocations;
import static org.mockito.Mockito.reset;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class DeliveryQuoteServiceTest {
    @Mock RateGateway rates;
    @Mock QuotePublisher publisher;

    private DeliveryQuoteService sut;

    @BeforeEach
    void setUp() {
        sut = new DeliveryQuoteService(rates, publisher);
    }

    @Test
    void clearInvocationsForgetsCallsButKeepsStubbing() {
        // Arrange: gateway response rule.
        when(rates.feeFor("CITY")).thenReturn(25_000L);

        // Act 1: SUT calls gateway and publisher.
        DeliveryQuote first = sut.quoteFor("CITY");
        assertEquals(new DeliveryQuote("CITY", 25_000L), first);
        verify(rates).feeFor("CITY");
        verify(publisher).publish(first);

        // Clear history, WITHOUT clearing stubbing.
        clearInvocations(rates, publisher);
        verifyNoInteractions(rates, publisher);

        // Act 2: still receives the stubbed response.
        DeliveryQuote second = sut.quoteFor("CITY");
        assertEquals(first, second);

        // Verify now sees only interactions since clear.
        verify(rates).feeFor("CITY");
        verify(publisher).publish(second);
    }

    @Test
    void resetForgetsBothStubbingAndInvocationHistory() {
        // Arrange
        when(rates.feeFor("CITY")).thenReturn(25_000L);
        DeliveryQuote beforeReset = sut.quoteFor("CITY");
        assertEquals(new DeliveryQuote("CITY", 25_000L), beforeReset);

        // reset keeps the same references held by SUT,
        // yet wipes history and response rules on the mocks.
        reset(rates, publisher);
        verifyNoInteractions(rates, publisher);

        // Not re-stubbed: rates.feeFor returns 0L per default answer.
        IllegalStateException error = assertThrows(
                IllegalStateException.class,
                () -> sut.quoteFor("CITY"));
        assertEquals("Fee is unavailable", error.getMessage());

        // Only the new call to rates is recorded.
        verify(rates).feeFor("CITY");
        verifyNoInteractions(publisher);
    }

    @Test
    void ordinaryTestNeedsNeitherClearNorReset() {
        when(rates.feeFor("CITY")).thenReturn(25_000L);

        DeliveryQuote actual = sut.quoteFor("CITY");

        assertEquals(new DeliveryQuote("CITY", 25_000L), actual);
        verify(rates).feeFor("CITY");
        verify(publisher).publish(actual);
    }

    @Test
    void invalidInputStopsBeforeAnyCollaboratorCall() {
        assertThrows(IllegalArgumentException.class,
                () -> sut.quoteFor("   "));

        verifyNoInteractions(rates, publisher);
    }
}
```

### Analyzing the `clearInvocations` case

In the first test, after calling the SUT the first time, Mockito holds both the **stubbing** and **two recorded calls**: `rates.feeFor("CITY")` and `publisher.publish(first)`. The lines:

```java
clearInvocations(rates, publisher);
verifyNoInteractions(rates, publisher);
```

confirm that **the history on those mocks is empty at that moment**. It **does not prove the SUT never called them earlier**; the test itself called them before clearing. Afterward, `rates.feeFor("CITY")` still returns `25_000L` thanks to the intact stubbing, and the second round's calls are recorded.

Calling the SUT twice in the same test is solely to **demonstrate the API difference**. It is not a default recommendation for operations with side effects like charging payments, sending emails, or writing data.

### Analyzing the `reset` case

In the second test, `reset(rates, publisher)` forgets both prior invocations **and** stubs. When the SUT asks for the fee again, `rates` no longer has `thenReturn(25_000L)`. Since the method returns `long`, a standard mock's default answer is `0L` and the SUT treats that fee as invalid.

**What not to infer:** resetting a gateway mock **does not cancel the quote published on the first call** and does not restore any DB, queue, or API. The test is only observing Mockito's history and the behavior of calls **after** reset.

### Why do ordinary tests not use reset?

With `@ExtendWith(MockitoExtension.class)` and `@Mock`, independent tests get fresh mocks for each test method execution under JUnit's standard lifecycle. You do not need to "clean" mocks after each test with `reset` or `clearInvocations`. The third and fourth tests illustrate the preferred style: **Arrange – Act – Assert**, checking one meaningful behavior without wiping history mid-test.

## 4. A timeline table for the same mock

Suppose the `RateGateway rates` mock starts with zero calls:

| Time | Action | `feeFor("CITY")` stubbing | `feeFor("CITY")` history | What does the next call return? |
| --- | --- | --- | --- | --- |
| T0 | Fresh mock | None | 0 calls | Default `0L` |
| T1 | `when(...).thenReturn(25_000L)` | Present | No business call to verify yet | `25_000L` |
| T2 | SUT calls `rates.feeFor("CITY")` | Present | 1 call | `25_000L` |
| T3a | `clearInvocations(rates)` | **Present** | 0 calls | `25_000L` |
| T4a | SUT calls again | Present | 1 new call | `25_000L` |
| T3b | `reset(rates)` at T2 in **another scenario** | **Absent** | 0 calls | `0L` |
| T4b | SUT calls again | Absent | 1 new call | `0L` |

Do not treat both T3a and T3b as one linear sequence in this example: they are **two independent branches** starting from state T2.

### Can calls after `clearInvocations` still be verified?

Yes. Mockito still records **new** invocations. For instance, if a test called `rates.feeFor("CITY")` twice before clearing, those calls no longer appear in history; after clearing and calling once more:

```java
// Suppose we cleared and then called feeFor("CITY") once afterward.
verify(rates).feeFor("CITY"); // Matches that single new call.
```

Do not conclude from this verification that the mock **was called only once in the entire test**. For rules like "never charge twice", clearing history in the middle can **hide the exact bug you want to catch**.

## 5. Which types of stubbing does `reset` erase?

Not just `thenReturn`. In principle, `reset` removes stubbing configurations Mockito stores for that mock, including various `Answer` definitions:

```java
// Different configuration styles; place inside appropriate tests.
when(rates.feeFor("CITY")).thenReturn(25_000L);
when(rates.feeFor("REMOTE"))
        .thenThrow(new IllegalStateException("Rate unavailable"));

// For a void method on another mock:
// doThrow(new IllegalStateException("Publish failed"))
//         .when(publisher).publish(expectedQuote);

// For dynamic responses:
// when(rates.feeFor(anyString())).thenAnswer(invocation -> {
//     String zone = invocation.getArgument(0);
//     return zone.equals("CITY") ? 25_000L : 50_000L;
// });

// reset(rates, publisher) removes the stubs attached to these mocks.
```

The snippet above only illustrates **stub styles**; it is not the body of a standalone test because values, variables, and imports depend on the specific test.

After `clearInvocations(rates)`, `thenReturn`, `thenThrow`, and `thenAnswer` rules on `rates` remain active. After `reset(rates)`, the test must **re-stub** if non-default responses are still needed.

### A subtle trap: resetting and re-stubbing does not "restore" old history

```java
reset(rates);
when(rates.feeFor("CITY")).thenReturn(25_000L);

assertEquals(25_000L, rates.feeFor("CITY"));
verify(rates).feeFor("CITY");
```

`verify` can see only **new calls after reset**. Re-stubbing does not bring back old interactions. Therefore, if you want to verify a call prior to resetting, verify **before clearing**; better yet, avoid clearing mid-test unless illustrating or running a genuinely required multi-phase scenario.

## 6. `reset` does not reset a spy's real state

Unlike an ordinary mock, a **Mockito spy** can execute real logic for unstubbed methods. Calling `reset(spy)` erases Mockito stubbing and invocation history on the spy, **without restoring business fields** mutated by real methods.

Java example:

```java
final class LocalCounter {
    private int value;

    int increment() {
        return ++value;
    }

    int value() {
        return value;
    }
}
```

Illustrative test:

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.clearInvocations;
import static org.mockito.Mockito.reset;
import static org.mockito.Mockito.spy;
import static org.mockito.Mockito.verifyNoInteractions;

class SpyStateTest {
    @Test
    void clearingMockitoStateDoesNotRollbackRealFields() {
        LocalCounter counterSpy = spy(new LocalCounter());

        assertEquals(1, counterSpy.increment());

        // Clears Mockito history only; field value stays 1.
        clearInvocations(counterSpy);
        verifyNoInteractions(counterSpy);
        assertEquals(1, counterSpy.value());

        // Clears Mockito history and stubbing; field stays 1.
        reset(counterSpy);
        verifyNoInteractions(counterSpy);
        assertEquals(1, counterSpy.value());
    }
}
```

Here, `value()` on the spy is a **call recorded by Mockito**. Thus `verifyNoInteractions(counterSpy)` is placed **before** calling the getter after each clear/reset. Checking for no interactions **after** calling `counterSpy.value()` would fail because the getter call itself is an interaction.

Furthermore, a Mockito spy typically copies the state of the object passed in at creation time; do not assume every change on the spy updates the original object. For fields referencing external resources or mutable objects, do not assume a spy is a safe deep copy either.

### After reset, a spy can call real methods again

If you write:

```java
LocalCounter counterSpy = spy(new LocalCounter());

// Stub increment so it does NOT run the real method.
doReturn(99).when(counterSpy).increment();
assertEquals(99, counterSpy.increment());

reset(counterSpy);

// Stub is gone: spy reverts to calling the real method by default.
assertEquals(1, counterSpy.increment());
```

This snippet assumes `doReturn`, `spy`, `reset`, and `assertEquals` are imported. **Danger:** if a spy wraps a repository, HTTP client, or email sender, a call after `reset` can unexpectedly execute **real I/O** because its protective stub was wiped. On a spy, `clearInvocations` is usually safer if the goal is solely clearing history, though **the better design is not sharing a spy across multiple phases unnecessarily**.

## 7. Do not confuse "cleared state" with data outside the mock

Mockito is not a transaction system. `reset` and `clearInvocations` **do not**:

- Roll back saved database records, processed payments, or sent emails.
- Clear items in a `List` updated externally by a custom `Answer`.
- Undo an `AtomicInteger` or counter used by a `thenAnswer` lambda.
- Erase contents already captured and held by a **separate** `ArgumentCaptor`.
- Restore clocks, environment variables, filesystem files, or application static state.
- Replace the mock object with a new instance in the constructor already passed to the SUT.

Example of an `Answer` with external state:

```java
import java.util.ArrayList;
import java.util.List;

List<String> observedZones = new ArrayList<>();

when(rates.feeFor(anyString())).thenAnswer(invocation -> {
    String zone = invocation.getArgument(0);
    observedZones.add(zone);
    return 25_000L;
});

rates.feeFor("CITY");

// Only Mockito state is reset; the external List is not cleared automatically.
reset(rates);
assertEquals(List.of("CITY"), observedZones);
```

This is an excerpt in a test that already has mock `rates` and proper imports. If you need to start an independent phase fresh, **instantiate new test doubles and helper data** explicitly instead of hoping one `reset` call cleans the entire fixture.

### ArgumentCaptor and interaction history are two separate storage locations

`ArgumentCaptor` is created outside the mock and passed into `verify(...captor.capture())` to receive arguments. Once `getValue()` or `getAllValues()` has data, the captor's data is not cleared automatically by `reset(mock)` or `clearInvocations(mock)`. Conversely, once the mock's history is cleared, you **cannot use a new verification** to recapture lost invocations.

Avoid accumulating values in a captor across multiple phases without clear boundaries. In most cases, a local captor and an independent test are easier to read.

## 8. JUnit lifecycle and strict stubbing: reset is not a "fix" for tests

In JUnit 5, `MockitoExtension` initializes `@Mock` mocks and manages Mockito usage along each test's lifecycle. When tests use the default **strict stubbing**, Mockito can warn or fail if a test configures a stub without using it, or on suspicious mismatches.

Example to avoid:

```java
@BeforeEach
void setUp() {
    when(rates.feeFor("CITY")).thenReturn(25_000L);
    when(rates.feeFor("REMOTE")).thenReturn(80_000L);
}
```

If a test handles only one zone and never uses the other stub, `MockitoExtension` with strict configuration can report `UnnecessaryStubbingException`. The right fix is not putting `reset(rates)` at the end of the test to erase tracks. Instead:

1. Stub only the calls actually needed for **each test case**.
2. Keep `@BeforeEach` fixtures focused on **creating the SUT**, rather than preloading batches of unused default stubs.
3. If a stub genuinely needs flexible use across framework-controlled branches, consider **local** `lenient()` with a clear reason rather than loosening strictness for every mock.
4. Do not use `reset` or `clearInvocations` to hide tests not verifying behavior properly.

**Important:** strictness and history clearing are **two different concepts**. `clearInvocations` is not `lenient` mode, and `reset` is not the recommended way to resolve unused stubs. Do not expect clearing history to substitute for test quality control.

### Where should test isolation come from?

A clean organization:

```java
@ExtendWith(MockitoExtension.class)
class DeliveryQuoteServiceTest {
    @Mock RateGateway rates;
    @Mock QuotePublisher publisher;
    private DeliveryQuoteService sut;

    @BeforeEach
    void setUp() {
        sut = new DeliveryQuoteService(rates, publisher);
    }

    @Test
    void usesCityRate() {
        when(rates.feeFor("CITY")).thenReturn(25_000L);

        DeliveryQuote actual = sut.quoteFor("CITY");

        assertEquals(new DeliveryQuote("CITY", 25_000L), actual);
        verify(publisher).publish(actual);
    }
}
```

This is an **illustrative test-structure snippet**, omitting imports already listed in the full class above. Each new test gets independent fixtures/mocks per JUnit's normal lifecycle. No reset is needed between tests, and avoiding shared mutable mocks across tests also prevents many parallel-execution bugs.

## 9. When can `clearInvocations` or `reset` be used?

Both are valid APIs. Still, **use them sparingly and purposefully**:

| Context | Option to consider | Why |
| --- | --- | --- |
| A simple Arrange–Act–Assert unit test | **Use neither** | Fresh mocks per test, verify one behavior. |
| Need to separate two phases with the same stubs and inspect only the later phase's interactions | Consider `clearInvocations` carefully | Keeps responses, resets the counting starting point. |
| A test/fixture must completely swap stubs on the same mock | May `reset` then re-stub | Clears both fake behavior and history; risky if SUT keeps using an unstubbed mock. |
| A collaborator created and used across multiple independent tests | **Create a fresh mock per test** | Avoids sharing history and stubbing. |
| Spy whose real methods cause I/O | Avoid `reset(spy)` unless default behavior is controlled | After reset, unstubbed methods may execute for real. |
| Test fails with `UnnecessaryStubbingException` | **Fix excess stubbing** | Reset is not a strictness-management solution. |
| Test must ensure an action never happened throughout the entire case | **Do not clear history before verify** | Clearing history can invalidate negative checks. |

Some large test harnesses or frameworks manage mocks in phases to reduce fixture creation cost. When there is a real technical justification and risks are accepted, `clearInvocations`/`reset` remain helpful. Such usage should be documented, since reading a test that wipes history mid-way is harder than reading independent tests.

### Note on multi-threaded tests

If the SUT is calling a mock on a worker thread while the test thread calls `reset` or `clearInvocations`, you can hit race conditions and unpredictable verification results. **Do not use these two APIs concurrently with active invocations or verifications.** Wait for tasks to complete using a future/completion signal or a deterministic executor before checking; avoid arbitrary `Thread.sleep(...)`.

Likewise, do not hold `@Mock` in a `static` field shared across parallel tests. Mockito works across many contexts, yet **lifecycle management and clearing state while threads remain active** are common sources of flaky tests.

## 10. Distinguishing from similar-sounding APIs

| API | Primary effect | Key difference |
| --- | --- | --- |
| `verify(mock).method(...)` | Matches recorded calls | Does not clear history. |
| `verifyNoInteractions(mock)` | Asserts no calls were recorded | Does not clear history or stubs. |
| `verifyNoMoreInteractions(mock)` | Asserts no unverified invocations remain | Does not clear stubbing; not equivalent to `clearInvocations`. |
| `clearInvocations(mock)` | Clears invocation history | **Keeps stubbing**. |
| `reset(mock)` | Clears invocation history **and** stubbing | Reverts to mock's original default Answer/config; does not reset real state. |
| `Mockito.mock(Type.class)` | Creates a new mock | Produces a **different object** rather than wiping data on the old one. |
| `Mockito.spy(realObject)` | Creates a spy on a real object | Can call real methods; clearing stubbing does not restore fields. |

**`verifyNoMoreInteractions` does not mean "no calls in the past".** It checks whether any *unverified* invocations remain. For example, if a test already ran `verify(publisher).publish(expected)`, that call counts as verified. After `clearInvocations`, old history vanishes, so subsequent verifications can no longer see it.

### Note on `MockedStatic`

`MockedStatic<T>` also has its own management methods like `reset()` and `clearInvocations()` in Mockito versions that support them. Those operations **do not replace `close()`**: a static mock scope must still be closed via `try-with-resources` to stop intercepting static methods. This lesson focuses on **instance mocks** because the two axes of stubbing and invocation history show up most directly here.

## 11. Mistakes that easily cause false-positive tests

**Mistake 1 — Clearing history and then claiming a call never happened.**

```java
sut.quoteFor("CITY");
clearInvocations(rates, publisher);

// Check may pass, yet the SUT already called both earlier.
verifyNoInteractions(rates, publisher);
```

If the contract is "never call publisher on error", trigger the error condition and **verify before clearing**; best of all, do not clear.

**Mistake 2 — Resetting to avoid fixing bad stubbing.**

```java
when(rates.feeFor("CITY")).thenReturn(25_000L);
reset(rates); // All stubbing just created was wiped.
sut.quoteFor("CITY"); // May throw due to default 0L return.
```

The `reset` here nullifies the test's own Arrange phase. When setup can be rewritten, drop the reset and configure only needed responses.

**Mistake 3 — Resetting a spy and unexpectedly invoking real logic.**

```java
// Suppose spyRepository was stubbed not to touch the DB.
// reset(spyRepository);
// spyRepository.save(entity); // May execute real method and write to DB!
```

A better solution is mocking a repository interface or using a suitable fake, rather than sharing an I/O-capable spy across phases.

**Mistake 4 — Resetting a mock while expecting the SUT to be recreated.**

```java
RateGateway rates = mock(RateGateway.class);
DeliveryQuoteService sut =
        new DeliveryQuoteService(rates, mock(QuotePublisher.class));

reset(rates); // Still the exact same RateGateway held by sut.
```

If the SUT has internal state needing reinitialization, `reset(rates)` **does not do that**. Create a fresh SUT and fresh mocks, or design a dedicated business-reset API if such a contract truly exists.

**Mistake 5 — Counting every call after each phase to make tests "tight".**

Splitting a test into phases and calling `clearInvocations` solely to run `verify(helper, times(1))` in each phase can tie tests to helper execution details. Focus on **outputs, exceptions, and meaningful side effects**. Verify call counts only when part of the contract, such as never charging twice or avoiding duplicate events.

## 12. Self-check exercises

**Exercise 1.** Mock `rates` was stubbed to return `25_000L` and the SUT called `feeFor("CITY")` once. After `clearInvocations(rates)`, what does the next call return?

**Answer:** Still `25_000L`, because stubbing is preserved. However, the old call is no longer in history to `verify`.

**Exercise 2.** In the same scenario, after `reset(rates)` with no re-stubbing, what does calling `feeFor("CITY")` return on an ordinary mock?

**Answer:** For a method returning `long`, the default answer is usually `0L`. Old history is also erased.

**Exercise 3.** A test calls `publisher` once, then calls `clearInvocations(publisher)`, and `verifyNoInteractions(publisher)` passes. Does that prove no event was ever published?

**Answer:** No. Clearing erased the evidence of the earlier call. To protect a "must not publish" contract, do not clear history before verifying.

**Exercise 4.** A test stubbed `thenThrow` on a gateway. If you want to forget old interactions while keeping future calls throwing that error, which command should you use?

**Answer:** `clearInvocations(gateway)`. `reset(gateway)` would remove that throwing stubbing.

**Exercise 5.** A spy runs `counter.increment()` followed by `reset(counterSpy)`. Does the incremented `value` field return to 0?

**Answer:** No. `reset` clears Mockito-managed state; it does not roll back fields on the real object/spy.

**Exercise 6.** With `MockitoExtension`, do you need `@AfterEach void tearDown() { reset(rates); }` to avoid affecting the next test?

**Answer:** Usually no. Mocks are created per test lifecycle, and independent tests are better than manually scrubbing mocks after each case.

**Exercise 7.** Strict stubbing reports `UnnecessaryStubbingException` because three stubs exist while only one is used. Should you call `reset` at the end of the test?

**Answer:** No. Move stubs into the tests that need them, remove excess setup, or consider local `lenient()` when genuinely justified.

**Exercise 8.** An `ArgumentCaptor` already holds `Receipt` from `verify(publisher).publish(captor.capture())`. After `reset(publisher)`, does the value inside the captor disappear automatically?

**Answer:** No. The captor is a separate object holding that value. Conversely, Mockito cannot re-verify the erased invocation on the mock.

**Exercise 9.** The SUT runs asynchronously and a worker thread is still calling the mock. Should you call `clearInvocations` right after scheduling finishes to prepare for phase two?

**Answer:** No. Wait for task completion and establish phase boundaries first; clearing interactions while calls are in flight can cause races and flaky tests.

**Exercise 10.** When can `reset` genuinely make sense?

**Hint:** When a test harness has multiple phases and **intentionally** wants to discard all stubbings and invocation history on the same mock to reconfigure it under controlled boundaries. In ordinary unit tests, creating fresh mocks is easier to read.

## Takeaways

**`clearInvocations(mock)` clears invocation history while keeping stubbing; `reset(mock)` clears both invocation history and stubbing.** Both keep the same mock instance, do not undo real state, do not erase data outside the mock, and do not replace test lifecycle management. In Java/JUnit 5 with Mockito, prefer **fresh mocks per test**, stub only what is necessary, and verify **meaningful business interactions**. Use these two state-clearing APIs deliberately, because once history is erased, it can no longer prove what actually happened earlier.
