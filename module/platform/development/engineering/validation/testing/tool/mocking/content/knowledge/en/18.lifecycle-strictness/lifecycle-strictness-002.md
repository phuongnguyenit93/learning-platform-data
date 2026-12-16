# `STRICT_STUBS` and the Purpose of Detecting Unused or Mismatched Configuration

In a Java unit test using Mockito, writing `when(mock.method(...)).thenReturn(...)` does more than make a dependency return fake data. Each stub also describes a **scenario that the test author believes the code under test will execute**. If that scenario does not happen, the cause may be excess test setup, wrong parameters, the wrong business branch, or changed production code.

`Strictness.STRICT_STUBS` is Mockito's mode for checking *how stubs are used*. It helps catch ineffective configurations or mismatches with actual invocations early, instead of letting a test silently receive a mock's default value and fail in a more confusing place. It is a tool for **improving test feedback quality**, not a guarantee that all business logic is tested properly.

This lesson belongs to the **Lifecycle and Strictness** chapter of the `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING` module. We will practice with Java, JUnit 5, and Mockito; understand `UnnecessaryStubbingException` and `PotentialStubbingProblem`; know how to configure strictness at the right test lifecycle; weigh `lenient()`; and continue applying the principle of verifying only interactions that genuinely belong to the business contract. Concepts such as mock, stub, spy, fake, argument matchers, `verify`, and `ArgumentCaptor` are all directly tied to designing concise tests that isolate dependencies without breaking easily on refactor.

## 1. What does strict stubbing check?

Imagine a test that creates three stubs:

```java
when(repository.findById("O-1")).thenReturn(Optional.of(order1));
when(repository.findById("O-2")).thenReturn(Optional.of(order2));
when(exchangeRate.rate("VND")).thenReturn(1.0);
```

Suppose the code under test only calls `repository.findById("O-1")` and never calls the other two stubs. There are at least two possibilities:

- **Excess setup:** the test author copied a shared fixture even though this scenario does not need `O-2` or the exchange rate.
- **Wrong expectation:** the code should have looked up `O-2` or the exchange rate but took another branch; either the test or the implementation is wrong.

`STRICT_STUBS` mode is designed to make those situations **visible instead of ignored**.

Three commonly cited benefits:

1. **Detecting unused stubs**: reports configurations declared without any actual call using them, typically via `UnnecessaryStubbingException` when the test session completes.
2. **Detecting potential argument mismatches**: if a method was stubbed with one set of arguments but production code calls the same method with different arguments, Mockito can report `PotentialStubbingProblem` early.
3. **Supporting cleaner verification**: when using `verifyNoMoreInteractions(...)`, calls that **matched a stub** can be treated as already verified under `STRICT_STUBS`, reducing the need to re-verify interactions merely to satisfy "no other calls".

Important point: **strict stubbing does not mean "forbid all unstubbed calls"**. A mock can still receive unstubbed calls and return default answers. `STRICT_STUBS` focuses on **consistency between what was stubbed and what was actually called**, rather than turning the mock into an exclusive allowlist of methods.

| Phenomenon | How does `STRICT_STUBS` help? | What does it not prove on its own? |
| --- | --- | --- |
| A stub is created but never used | Can report an unused stub when the test ends | Does not know whether the stub is extra in the test or the business code is wrong |
| Method stubbed with `"O-1"` but SUT calls `"O-9"` | Can report a suspected mismatch early | Does not conclude which value is right by domain rules |
| SUT calls a method that was never stubbed | Can still return the default answer | Does not automatically fail just because that method was unstubbed |
| Stub was used, then test calls `verifyNoMoreInteractions` | Avoids re-verifying the call just to mark the stub | Does not allow arbitrarily ignoring other calls |
| Service returns a wrong result | Requires business assertions to catch | Strictness does not replace assertions |

## 2. Three common `Strictness` levels

Mockito provides the `org.mockito.quality.Strictness` enum with three commonly used levels:

| Level | Main behavior | When to consider |
| --- | --- | --- |
| `STRICT_STUBS` | Checks unused stubs, flags errors early in certain argument-mismatch situations; supports auto-verification for stubbed invocations | **Should be preferred** for new Mockito unit tests |
| `WARN` | Emits hints/diagnostics about invalid stubbing to the appropriate reporter instead of failing as strictly as `STRICT_STUBS` | Legacy systems gradually migrating to strict |
| `LENIENT` | Does not apply the corresponding strict-stubbing checks for stubs in that scope | Exceptional cases with a clear reason, not the default |

`WARN` does not mean the test will fail on every warned issue. Do not rely on someone reading a console warning line; when possible, use `STRICT_STUBS` so issues surface directly in test results.

**Distinguishing strictness from verification modes:** `verify(mock, times(2))` checks a specific call count. `STRICT_STUBS` checks **stub usage** within a test session. You can use `STRICT_STUBS` without verifying every method, or use `verify` for a required interaction without having to stub that method.

## 3. Setting up `STRICT_STUBS` with JUnit 5

In a project using JUnit Jupiter and `mockito-junit-jupiter`, the convenient approach is `MockitoExtension`. To express the test class's intent explicitly, place `@MockitoSettings(strictness = Strictness.STRICT_STUBS)`:

```java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.mockito.junit.jupiter.MockitoSettings;
import org.mockito.quality.Strictness;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
@MockitoSettings(strictness = Strictness.STRICT_STUBS)
class StrictExampleTest {
    @Mock
    PricePort prices;

    @Test
    void calculatesUsingConfiguredPrice() {
        when(prices.unitPrice("SKU-7")).thenReturn(150L);

        PriceService service = new PriceService(prices);

        assertEquals(300L, service.total("SKU-7", 2));
    }
}
```

Assume `PricePort` and `PriceService` are the following types; this is business code that can be placed in test sources for practice:

```java
interface PricePort {
    long unitPrice(String sku);
}

final class PriceService {
    private final PricePort prices;

    PriceService(PricePort prices) {
        this.prices = prices;
    }

    long total(String sku, int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }
        return prices.unitPrice(sku) * quantity;
    }
}
```

Worth noting:

- `MockitoExtension` creates mocks for `@Mock` fields and manages the Mockito session along the JUnit lifecycle.
- `@MockitoSettings` states the strictness policy for the test class.
- The stub `unitPrice("SKU-7")` **is actually used** when `service.total("SKU-7", 2)` runs.
- The assertion proves the business result equals 300, rather than merely proving a stub returns 150.

In widely used modern Mockito/JUnit Jupiter versions, `MockitoExtension` already defaults toward `STRICT_STUBS`; declaring it explicitly as above lets readers know the intended policy for sure and avoids guessing from project configuration. Compatible `mockito-core` and `mockito-junit-jupiter` dependencies are required in test runtime.

## 4. Unused stubs: `UnnecessaryStubbingException`

An *unused* stub is a configuration that is not executed by a matching call during the test. For example, a test checks invalid input yet stubs the price lookup:

```java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.mockito.junit.jupiter.MockitoSettings;
import org.mockito.quality.Strictness;

import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
@MockitoSettings(strictness = Strictness.STRICT_STUBS)
class UnusedStubDemoTest {
    @Mock
    PricePort prices;

    @Test
    void invalidQuantityShouldNotConsultPrices() {
        // EXCESS setup, intentionally demonstrating a test that fails strictness:
        when(prices.unitPrice("SKU-7")).thenReturn(150L);

        PriceService service = new PriceService(prices);
        assertThrows(IllegalArgumentException.class,
            () -> service.total("SKU-7", 0));
        verifyNoInteractions(prices);
    }
}
```

The assertions inside the test body can all succeed: quantity is 0, so the service rejects before calling `prices`. Yet the stub `unitPrice("SKU-7")` **is never used**. When the extension ends the test session and validates stubbing, Mockito can report:

```text
org.mockito.exceptions.misusing.UnnecessaryStubbingException:
Unnecessary stubbings detected.
```

This is an example **intentionally designed to fail** so you can learn to recognize the error. You should not fix it by forcing the SUT to call `unitPrice` — because that violates the rule "invalid data must not call the dependency".

### The right fix: remove the unnecessary stub

```java
@Test
void invalidQuantityShouldNotConsultPrices() {
    // Do not declare any stub for the validation branch.
    PriceService service = new PriceService(prices);

    assertThrows(IllegalArgumentException.class,
        () -> service.total("SKU-7", 0));
    verifyNoInteractions(prices);
}
```

The fix belongs inside the test class with the `@Mock PricePort prices` field and extension as above. The test now expresses the contract accurately: when quantity is invalid, there are no interactions with the price port.

**Note on error timing:** `UnnecessaryStubbingException` typically appears during the finalization/validation step of the Mockito session, not necessarily on the `when(...)` line. If the test has already failed due to another error, reporting may prioritize the original failure; therefore, read **the stack trace and test context** rather than assuming there is only one kind of issue.

## 5. Mismatched stubbing arguments: `PotentialStubbingProblem`

Another issue occurs when a test declares a stub for specific arguments, but the code under test calls **the same method with different arguments**:

```java
@Test
void demonstratesMismatchedSku() {
    when(prices.unitPrice("SKU-7")).thenReturn(150L);
    PriceService service = new PriceService(prices);

    // SUT calls unitPrice("SKU-8"), while the stub is only for "SKU-7".
    service.total("SKU-8", 2);
}
```

In `STRICT_STUBS` mode, Mockito **can** detect calling a stubbed method with non-matching arguments and throw:

```text
org.mockito.exceptions.misusing.PotentialStubbingProblem:
Strict stubbing argument mismatch.
```

This message means "a stub was configured that looks applicable to this method, yet the actual invocation carried different arguments". It commonly catches:

- Typos in test code, e.g., stubbing `"SKU-7"` while calling the SUT with `"SKU-8"`.
- The SUT transforming/normalizing an argument incorrectly.
- The test using a fixture from a different branch.
- The expected object not equaling the actual object by `equals()` or matcher.

**Do not assert that every mismatch must throw `PotentialStubbingProblem`.** Mockito's detection mechanism is *heuristic*: it also considers the location and manner of stub declaration relative to the call, library version, and execution context. A non-matching call may still receive a default value while the old stub is reported as unused at the end. Regardless of how the failure surfaces, inspect **the actual arguments passed by the SUT**.

### Fixing according to the contract

If the business requirement is to compute the price for `"SKU-8"`, stub the right input:

```java
@Test
void calculatesRequestedSku() {
    when(prices.unitPrice("SKU-8")).thenReturn(175L);
    PriceService service = new PriceService(prices);

    assertEquals(350L, service.total("SKU-8", 2));
}
```

If a valid service legitimately looks up multiple different SKUs within **the same test**, create the corresponding stubs and ensure they are genuinely used. Do not automatically switch the matcher to `anyString()` just to make the error vanish: an overly broad stub can hide the SUT passing the wrong item code.

## 6. Two stubs for the same method: avoiding confusion at declaration time

When multiple responses are needed for **the same method with different arguments**, there is a technical detail: the expression `when(mock.method(args))` itself performs an invocation while setting up the stub. Under certain strict stubbing setups, the call used to set up the second stub can be misinterpreted as a mismatch against the first stub.

Intended example:

```java
when(prices.unitPrice("SKU-7")).thenReturn(150L);
when(prices.unitPrice("SKU-8")).thenReturn(175L);
```

Mockito has mechanisms to reduce confusion between test-side setup calls and SUT calls, so the two lines above do **not always** cause trouble. But if you encounter a false positive, the `doReturn(...).when(mock)...` form avoids invoking the method in the way `when(...)` requires to evaluate its argument expression:

```java
import static org.mockito.Mockito.doReturn;

doReturn(150L).when(prices).unitPrice("SKU-7");
doReturn(175L).when(prices).unitPrice("SKU-8");
```

For both stubs to count as used within one test, the code under test must actually call both SKUs:

```java
@Test
void computesTwoIndependentPrices() {
    doReturn(150L).when(prices).unitPrice("SKU-7");
    doReturn(175L).when(prices).unitPrice("SKU-8");

    PriceService service = new PriceService(prices);

    assertEquals(300L, service.total("SKU-7", 2));
    assertEquals(175L, service.total("SKU-8", 1));
}
```

This makes two SUT calls in **the same scenario**, using each stub once. In separate tests, declare **only the stub for that respective test** rather than always setting up both.

**Do not confuse "multiple stubs for the same method" with spies:** `doReturn` is also useful on a spy because it avoids running the real method during setup. However, the reason here is avoiding an invocation at stub-declaration time in a strictness context; both are intentional uses of the `do`-family API.

## 7. `@BeforeEach` and shared fixtures: a common source of unused stubs

A style that seems to save lines of code:

```java
@BeforeEach
void setUp() {
    when(prices.unitPrice("SKU-7")).thenReturn(150L);
}
```

But if a test class covers multiple branches:

- A valid-pricing branch uses `prices.unitPrice("SKU-7")`.
- An invalid-quantity branch stops before reading the price.
- Another SKU branch calls `prices.unitPrice("SKU-8")`.

then the shared stub in `setUp()` can become an **unused stub** in tests that do not need it, or trigger a mismatch. This is a useful design signal: a shared fixture is configuring **dependency behavior** even when a test has no use for it.

### Redesigning the fixture

Keep shared dependency initialization, but **stub inside the right test**:

```java
@ExtendWith(MockitoExtension.class)
@MockitoSettings(strictness = Strictness.STRICT_STUBS)
class PriceServiceFocusedTest {
    @Mock
    PricePort prices;

    PriceService service;

    @BeforeEach
    void setUp() {
        service = new PriceService(prices);
    }

    @Test
    void validQuantityUsesPrice() {
        when(prices.unitPrice("SKU-7")).thenReturn(150L);

        assertEquals(300L, service.total("SKU-7", 2));
    }

    @Test
    void invalidQuantityDoesNotCallPrices() {
        assertThrows(IllegalArgumentException.class,
            () -> service.total("SKU-7", 0));
        verifyNoInteractions(prices);
    }
}
```

This snippet illustrates the test class structure; it requires imports for `@BeforeEach`, `@Test`, `@ExtendWith`, `MockitoExtension`, `MockitoSettings`, `Strictness`, `@Mock`, `when`, assertions, and `verifyNoInteractions` as in earlier examples. Result:

- `@BeforeEach` only constructs the SUT with injected dependencies; it installs no unnecessary return behavior.
- Stubs are declared **close to the behavior they support**, helping readers understand cause and effect.
- The invalid-quantity test does not carry an unused stub.

Not every `@BeforeEach` containing a stub is automatically wrong. For a small group of tests that **genuinely always use the exact same stub**, shared setup can make sense. Yet when strictness reports unnecessary stubbing, consider restructuring the fixture before turning off strictness.

## 8. `lenient()`: a narrow-scope exception, not a way to erase bugs

Sometimes a stub is used conditionally across branches, and refactoring the fixture right away may not be practical. Mockito lets you mark **one specific stub** as lenient:

```java
import static org.mockito.Mockito.lenient;

lenient().when(prices.unitPrice("SKU-7"))
    .thenReturn(150L);
```

This stub is exempted from certain strict stubbing checks such as unused stubbing and argument mismatches **related to that specific stub**. Other stubs in the same test/session are still checked under `STRICT_STUBS`. This is usually the preferred level of relaxation if an exception is truly needed.

### Example during test migration

```java
@BeforeEach
void setUp() {
    // Temporarily keep shared fixture while migrating legacy tests to strict stubs.
    lenient().when(prices.unitPrice("SKU-7")).thenReturn(150L);
}
```

If a few tests do not use this stub yet, they will not fail with an unused stubbing error for it. However, marking it lenient **does not prove the fixture is right**. It is still better to move stubs into the tests that use them when possible; never use `lenient()` just so a test calling with wrong arguments can pass.

### Scopes of relaxation

| Scope | Example | Impact |
| --- | --- | --- |
| One stubbing | `lenient().when(mock.method()).thenReturn(value)` | Narrowest; only the marked configuration |
| One mock | Configure strictness per mock via Mockito version's API/annotation | Stubs belonging to that mock can be relaxed |
| One test class/session | `@MockitoSettings(strictness = Strictness.LENIENT)` | Broad; disables many benefits of strict stubbing |

Do not switch an entire test class to `LENIENT` because of a single excess setup stub. If the error reflects a real bug (the SUT passing wrong parameters), broad relaxation can strip away a useful diagnostic signal.

## 9. Under what **lifecycle** is strictness checked?

Mockito needs to know when a test session starts and ends in order to check whether declared stubs were used. Configuring strictness makes the most sense when used with a **Mockito session** managed by the test framework.

### 9.1. With `MockitoExtension`

```java
@ExtendWith(MockitoExtension.class)
@MockitoSettings(strictness = Strictness.STRICT_STUBS)
class MyTest {
    @Mock
    PricePort prices;
}
```

JUnit Jupiter together with the extension manages mock initialization and session finalization for each test. You do not need to call `openMocks(this)` alongside the extension for the same fields; doing so can create duplicate mocks or tangled lifecycles.

### 9.2. Manual management with `MockitoSession`

When not using the extension, `MockitoSession` allows explicit strictness configuration and session completion:

```java
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.mockito.Mock;
import org.mockito.MockitoSession;
import org.mockito.quality.Strictness;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mockitoSession;
import static org.mockito.Mockito.when;

class ManualMockitoSessionTest {
    @Mock
    PricePort prices;

    MockitoSession session;

    @BeforeEach
    void startMockito() {
        session = mockitoSession()
            .initMocks(this)
            .strictness(Strictness.STRICT_STUBS)
            .startMocking();
    }

    @AfterEach
    void finishMockito() {
        session.finishMocking();
    }

    @Test
    void calculatesPrice() {
        when(prices.unitPrice("SKU-7")).thenReturn(150L);
        assertEquals(300L, new PriceService(prices).total("SKU-7", 2));
    }
}
```

`session.finishMocking()` is essential: Mockito can check unused stubs and remaining issues when the session finishes. Omitting this step may prevent you from getting the full benefit of strictness and can leak mock/session lifecycle state.

**Choose only one management mechanism:** use `MockitoExtension` **or** manual `MockitoSession` for a given test class. Do not create two overlapping Mockito sessions "just to be safe".

### 9.3. Does `MockitoAnnotations.openMocks(...)` enable `STRICT_STUBS` automatically?

`openMocks(this)` primarily initializes annotations like `@Mock`, `@Spy`, and `@Captor`, returning an `AutoCloseable` for resource cleanup. **Do not assume** that calling `openMocks` alone establishes the same `STRICT_STUBS` policy as `MockitoExtension`. If you need session-managed strictness, use the extension or `MockitoSession` as shown.

## 10. Automatic verification of stubbed calls and `verifyNoMoreInteractions`

One convenience of `STRICT_STUBS` is reducing duplication between stubbing and verification when using `verifyNoMoreInteractions(...)`. Example:

```java
@Test
void stubbedCallCanCountAsVerifiedWithStrictStubs() {
    when(prices.unitPrice("SKU-7")).thenReturn(150L);

    PriceService service = new PriceService(prices);
    assertEquals(300L, service.total("SKU-7", 2));

    // Under STRICT_STUBS, the stub-matched call counts as verified
    // for the purpose of checking there are no unverified calls remaining.
    verifyNoMoreInteractions(prices);
}
```

Meaning:

- `unitPrice("SKU-7")` used its stub properly.
- When checking `verifyNoMoreInteractions(prices)` under strict stubbing, you do not necessarily have to write `verify(prices).unitPrice("SKU-7")` just to re-confirm the stubbed call.
- **Other unstubbed or unverified calls** can still cause `verifyNoMoreInteractions` to fail.

Do not confuse this with `verifyNoInteractions(prices)`: that API will fail because the mock **did receive a call**, even though that call had a stub and counted as verified.

**Important:** `verifyNoMoreInteractions` is not a mandatory step in every test. If the service is permitted to make additional auxiliary calls not restricted by requirements, enforcing "no more calls" makes tests brittle. In the `PriceService` example, `assertEquals(300L, ...)` may already be sufficient.

## 11. Argument matchers and `ArgumentCaptor` under strict stubbing

Because strict stubbing cares about invocation arguments, matchers must describe what the test actually expects. Example:

```java
import static org.mockito.ArgumentMatchers.eq;

when(prices.unitPrice(eq("SKU-7"))).thenReturn(150L);
```

`eq("SKU-7")` still matches only that value, just like the literal in `when(prices.unitPrice("SKU-7"))`. Using a matcher **does not automatically make a stub broader**.

If a dependency takes a DTO:

```java
record PriceRequest(String sku, String market, String traceId) {}

interface QuotePort {
    long quote(PriceRequest request);
}
```

and `traceId` varies while the contract only requires `sku` and `market`, stubbing with the entire record might fail to match because `record.equals` compares all three fields. You can use a matcher reflecting the business condition:

```java
import static org.mockito.ArgumentMatchers.argThat;

when(quotes.quote(argThat((PriceRequest request) ->
    request != null
        && "SKU-7".equals(request.sku())
        && "VN".equals(request.market())
))).thenReturn(150L);
```

This snippet assumes `quotes` is a mock created in the test and the SUT will call `quote(...)`. A matcher must be pure, without mutating state or calling external resources. If the rule needs to include `traceId`, include that check; the goal is not to weaken the test just to "dodge" a mismatch.

For calls that have already happened, `ArgumentCaptor` lets you inspect actual arguments:

```java
import org.mockito.ArgumentCaptor;
import static org.mockito.Mockito.verify;

ArgumentCaptor<PriceRequest> captor =
    ArgumentCaptor.forClass(PriceRequest.class);
verify(quotes).quote(captor.capture());

assertEquals("SKU-7", captor.getValue().sku());
assertEquals("VN", captor.getValue().market());
```

This is an **alternative for verification**, once the test has run the SUT and called the mock. It is not a universal fix whenever `STRICT_STUBS` reports an error: first determine whether the SUT called wrongly or the stub was declared wrongly. A captor fits when inspecting actual arguments and asserting individual fields; `argThat` fits for defining match criteria right inside stubbing.

## 12. Diagnosing strictness errors step by step

```mermaid
flowchart TD
    A["Test fails when STRICT_STUBS is enabled"] --> B{"What is the error type?"}
    B -- "UnnecessaryStubbingException" --> C["Find the unused stub"]
    C --> D{"Does the scenario need that stub?"}
    D -- "No" --> E["Remove stub or move out of shared setup"]
    D -- "Yes" --> F["Check execution branch and SUT arguments"]
    B -- "PotentialStubbingProblem" --> G["Compare stub parameters and actual call"]
    G --> H{"Is SUT call aligned with contract?"}
    H -- "No" --> I["Fix SUT logic / input data"]
    H -- "Yes" --> J["Fix stub, matcher, or equality check"]
    J --> K["If false positive: use doReturn for multiple stubs"]
    K --> L["Only consider narrow lenient when truly needed"]
    F --> H
```

### When seeing `UnnecessaryStubbingException`

1. Check the stubbing location in the stack trace or Mockito message.
2. Find which test declared it: directly in `@Test`, in `@BeforeEach`, or in a shared helper?
3. Ask whether the code under test **should** call that method. If not, **delete the stub**.
4. If it should call it, inspect the execution branch, parameters, and conditions. Is the test accidentally taking a validation/early-return branch?
5. Only after understanding the requirement should you consider `lenient()`.

### When seeing `PotentialStubbingProblem`

1. Read the argument values in the stub and the actual invocation; watch out for case differences, IDs, numeric types, and `null`.
2. For DTOs, check `equals()`; for `BigDecimal`, note that `equals` checks `scale`. If needed, use a contract-based matcher instead of matching every field.
3. If the same method has multiple stubs, check the `when(...)` pattern and consider `doReturn(...).when(...)` to avoid setup-time calls causing confusion.
4. If the error is a genuine *false positive*, you may relax that specific stub while documenting why; do not turn off strictness for the whole test class before determining the root cause.

## 13. Limitations to understand accurately

| Misconception | Reality |
| --- | --- |
| `STRICT_STUBS` checks that every method on a mock is stubbed | No; unstubbed calls normally still receive default answers |
| Turning on strict guarantees every test is business-accurate | No; you still need assertions on results and important interactions |
| An unused stub definitely means production code is buggy | No; it may simply be copy-pasted excess setup |
| Any mismatch is guaranteed to throw `PotentialStubbingProblem` on the exact line | No; detection depends on heuristics, version, and context |
| `lenient()` makes tests more accurate | No; it reduces checks and can hide bugs |
| `STRICT_STUBS` forces verifying every call | No; it can auto-mark stub-matched calls for `verifyNoMoreInteractions` |
| `verifyNoMoreInteractions` belongs at the end of every test | No; it can lock tests to non-contract auxiliary interactions |
| Mocks and spies behave the same under strictness | No; spies can execute real methods, requiring consideration of `doReturn`/`doNothing` |
| `openMocks` and `MockitoExtension` have identical lifecycles | No; session/strictness management must be chosen explicitly |

### A right test is not the test with the most verifies

For `PriceService`, a valid scenario might only need:

```java
when(prices.unitPrice("SKU-7")).thenReturn(150L);
assertEquals(300L, new PriceService(prices).total("SKU-7", 2));
```

With strictness enabled, the test catches unused stubs or certain mismatches, while the assertion ensures correct calculation from the dependency's output. Adding `verify(prices).unitPrice("SKU-7")`, `verifyNoMoreInteractions(prices)`, and `InOrder` merely to be "stricter" may test too many **implementation details** without adding business value.

Conversely, if the contract states **do not call the price port when quantity is invalid**, `verifyNoInteractions(prices)` is a valuable independent check, even when there are no stubs in that test.

## 14. Practice exercises

**Scenario A — unused stub**

```java
@Test
void rejectsZeroQuantity() {
    when(prices.unitPrice("SKU-7")).thenReturn(150L);

    assertThrows(IllegalArgumentException.class,
        () -> new PriceService(prices).total("SKU-7", 0));
}
```

*Question:* how do you fix this while still protecting the validation rule and not violating strictness?

**Answer:** remove the `when(...)` line because the zero-quantity branch does not need a price. You can add `verifyNoInteractions(prices)` if the requirement is not to touch the dependency.

**Scenario B — mismatched stub argument**

```java
when(prices.unitPrice("SKU-7")).thenReturn(150L);
assertEquals(350L, new PriceService(prices).total("SKU-8", 2));
```

*Question:* should you change it to `anyString()` to make the test pass?

**Answer:** not yet. First clarify the requirement for `SKU-8`'s unit price and stub the exact SKU being called. If both SKUs are needed, create the right stubs and verify usage; a broad matcher is only suitable when **all SKUs genuinely accept the same unit price under the test contract**.

**Scenario C — shared setup**

A test class declares a `unitPrice("SKU-7")` stub in `@BeforeEach`. Half of the tests check invalid inputs, and the other half check valid pricing.

*Question:* what fix should be prioritized?

**Answer:** keep `@BeforeEach` for creating the SUT/needed fixtures, and move stubbing into the tests that use the price. If a shared stub must stay temporarily due to special migration constraints, you may use `lenient()` on **that specific stubbing** with a clear reason, and schedule its removal.

**Scenario D — over-verification**

Under `STRICT_STUBS`, a test has stubbed `prices.unitPrice("SKU-7")` and asserted result 300. Is it mandatory to add `verify(prices).unitPrice("SKU-7")`?

**Answer:** no. If the result already protects the contract and the interaction is only an execution detail, extra verification can be redundant. In cases needing `verifyNoMoreInteractions`, strict stubs also assist by auto-verifying stub-matched calls.

## 15. Checklist before finishing a test with `STRICT_STUBS`

1. **Are mocks in the right role?** Use mocks for dependencies to isolate, avoiding mocking the SUT itself and checking only test-authored stubs.
2. **Are stubs tied to the scenario?** Declare only the responses the test actually needs.
3. **Do arguments match the contract?** Check values and matchers; avoid overly broad `any()` just to prevent mismatch errors.
4. **Is the lifecycle clear?** Use `MockitoExtension` or `MockitoSession` and finish the session properly.
5. **No unconditional shared stubs?** When tests cover multiple branches, move stubbing into the specific tests that need it.
6. **Understood the exception cause?** `UnnecessaryStubbingException` usually indicates an unused stub; `PotentialStubbingProblem` suggests a possible argument mismatch.
7. **Is lenient backed by a concrete reason?** Prefer relaxing one stub over the whole test class; remove unnecessary lenient when fixing the fixture.
8. **Do assertions protect behavior?** Strictness does not replace `assertEquals`, `assertThrows`, and result assertions.
9. **Is verification proportional?** Use `verify`, `never`, `ArgumentCaptor`, or `InOrder` only when they express concrete business requirements.
10. **Are tests resilient to refactoring?** Do not lock onto every internal call or unrelated metadata just because Mockito can record it.

### Self-check questions

**Q1.** Does `STRICT_STUBS` force every unstubbed method of a mock to throw an exception?

**Answer:** No. It focuses on unused stubs, potential mismatches, and verification support; unstubbed methods usually still use default answers.

**Q2.** When does `UnnecessaryStubbingException` usually appear?

**Answer:** When Mockito validates the test session and finds a stub that was declared but never used. Usually you should remove the excess stub or fix the branch/arguments to match the contract.

**Q3.** If you stub `find("A")` but the SUT calls `find("B")`, does Mockito always throw `PotentialStubbingProblem`?

**Answer:** Not guaranteed in every context. This is heuristic-based detection; read the actual message and verify argument values rather than relying on one exception type.

**Q4.** When should `lenient()` be used?

**Answer:** Only when there is a specific reason, such as temporarily keeping an optional stub in a legacy fixture. Prefer moving stubs into the tests that need them; do not apply `LENIENT` to the entire class just to hide errors.

**Q5.** Does `verifyNoMoreInteractions(mock)` require re-verifying every stub-matched call under `STRICT_STUBS`?

**Answer:** Not necessarily. Calls that matched a stub can count as verified for this check, while other unverified interactions can still make the check fail.

**Q6.** Why is calling `MockitoAnnotations.openMocks(this)` alone insufficient to establish a `STRICT_STUBS` policy?

**Answer:** Because `openMocks` mainly initializes annotations and returns a closeable resource. To get a strictness lifecycle with explicit session validation, use `MockitoExtension` or `MockitoSession` with `Strictness.STRICT_STUBS`.

**Key takeaway:** `STRICT_STUBS` is a policy that helps ensure **stubs in a test are declared purposefully and used properly**. `UnnecessaryStubbingException` suggests excess setup; `PotentialStubbingProblem` can suggest mismatched arguments. When an error occurs, prioritize clarifying the contract, fixing stubs/fixtures, and checking SUT branches; use `lenient()` only as a narrowly scoped exception. Combining strict stubbing with business assertions and proportional verification makes Java unit tests isolate dependencies better, diagnose issues faster, and break less during refactoring.
