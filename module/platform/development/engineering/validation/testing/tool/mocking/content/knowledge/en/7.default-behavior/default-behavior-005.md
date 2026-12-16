# RETURNS_SMART_NULLS and Its Diagnostic Support for Finding Error Sources

> **Chapter:** Default Behavior. **Module:** `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`. This lesson explains when Mockito returns `null`, when `RETURNS_SMART_NULLS` creates a diagnostic object, how to read `SmartNullPointerException` to locate an **unstubbed** invocation, and the limitations to know. This is the foundation for using test doubles, stubbing, argument matchers, `verify`, and `ArgumentCaptor` intentionally without making Java unit tests brittle when refactoring.

## 1. The problem: an unstubbed mock call fails at a different location

Imagine `ShippingStatusService` needs to call `OrderApi.load(orderId)` to retrieve order information. If a test creates a Mockito mock for `OrderApi` but **forgets to configure the response** of `load`, under the standard configuration a method returning a custom object can yield `null`. When the service proceeds to call `details.state()`, Java throws a `NullPointerException`.

The initial stack trace may point to the line using `details` in the service. The test author then has to trace backward to find where `null` came from—whether the service mishandled something or the test failed to stub the dependency properly.

`RETURNS_SMART_NULLS` is a Mockito **default answer** designed to aid diagnosis in this situation: instead of returning `null` for certain **mockable** object types, it returns a *smart null*. When code attempts to use that smart null by invoking a method on it, Mockito throws `SmartNullPointerException` containing information about the original unstubbed mock invocation.

Core points:

- **`RETURNS_SMART_NULLS` does not figure out the right business data on its own.** It only helps detect and trace calls missing a stub.
- **Not every return value is a smart null.** Primitives, certain value types, and collections may receive other default values; non-mockable types still return `null`.
- **No error occurs at the moment a smart null is returned.** Typically, the error occurs only when the SUT calls a method on that diagnostic object.
- **The message and stack trace are debugging aids**, not a contract for tests to compare verbatim.

## 2. Default answer mechanism in Mockito

When a mock receives a call that **does not match any configured stub**, Mockito uses the mock's default `Answer` to produce a return value. The standard default for `mock(Type.class)` is `RETURNS_DEFAULTS`; another option is `RETURNS_SMART_NULLS`.

| Case | `RETURNS_DEFAULTS` | `RETURNS_SMART_NULLS` |
| --- | --- | --- |
| Method returning `int` or `boolean` | Values like `0` or `false` | Still uses the corresponding default values; does not create smart nulls for primitives. |
| Method returning certain standard types with empty values, such as collections/`Optional` in supported Mockito versions | May return an empty object instead of `null` | Prefers standard empty values before considering a smart null. |
| Method returning a **mockable** custom interface like `OrderDetails`, unstubbed | Normally `null` | May return a smart null to report a clearer error when used. |
| Method returning a type that cannot be mocked in the current runtime/mock maker | May be `null` | Not guaranteed to create a smart null; may still be `null`. |
| Call with a matching stub, e.g., `thenReturn(details)` | Returns stubbed value | Returns the same stubbed value; the default answer is not used for this call. |

**Version note:** The list of return types with empty values, ability to mock `final` classes, and error messages may vary by Mockito version, mock maker, and JDK. Therefore, custom interfaces are used in examples to illustrate the core behavior of smart nulls, and you should not infer that *every* object-returning method receives a smart null.

### Error flow comparison

```text
SUT calls api.load("O-42"), but the test did not stub it
             |
    +--------+-------------------+
    |                            |
RETURNS_DEFAULTS           RETURNS_SMART_NULLS
    |                            |
load(...) returns null     load(...) returns smart null
    |                            |
SUT calls details.state()  SUT calls details.state()
    |                            |
Java NullPointerException  Mockito SmartNullPointerException
at the null usage site     with a hint pointing to the unstubbed call site
```

A smart null is **a diagnostic object**, not a valid `OrderDetails`. Do not use it as real data for algorithms.

## 3. Java example: real SUT and a mockable dependency

The example code uses **Java 17 or later** and JUnit Jupiter. Place the file `src/main/java/training/mockdefaults/ShippingStatusService.java`:

```java
package training.mockdefaults;

import java.util.Objects;

interface OrderDetails {
    String state();
}

interface OrderApi {
    OrderDetails load(String orderId);
}

public final class ShippingStatusService {
    private final OrderApi api;

    public ShippingStatusService(OrderApi api) {
        this.api = Objects.requireNonNull(api, "api");
    }

    public String labelFor(String orderId) {
        if (orderId == null || orderId.isBlank()) {
            throw new IllegalArgumentException("orderId is required");
        }

        OrderDetails details = api.load(orderId);
        return "Trạng thái: " + details.state();
    }
}
```

**Test boundary:** `ShippingStatusService` is the *system under test (SUT)* and must run real code; `OrderApi` is the collaborator replaced with a test double. In a complete scenario, `load`'s contract might require returning a valid result, returning `null` when not found, or throwing an exception. The current example intentionally lets `details.state()` dereference an unchecked reference to highlight default answer behavior; real production code must handle the "not found" case according to its own business contract.

## 4. Tests comparing defaults and RETURNS_SMART_NULLS

Place the file `src/test/java/training/mockdefaults/ShippingStatusServiceTest.java`:

```java
package training.mockdefaults;

import org.junit.jupiter.api.Test;
import org.mockito.Answers;
import org.mockito.exceptions.verification.SmartNullPointerException;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

class ShippingStatusServiceTest {

    @Test
    void mockMacDinhTraNullChoInterfaceChuaStub() {
        OrderApi api = mock(OrderApi.class);
        ShippingStatusService sut = new ShippingStatusService(api);

        assertNull(api.load("O-42"));

        // Java error: SUT calls state() on null.
        assertThrows(NullPointerException.class,
                () -> sut.labelFor("O-42"));
    }

    @Test
    void smartNullChiBaoLoiKhiDuocSuDung() {
        OrderApi api = mock(OrderApi.class, Answers.RETURNS_SMART_NULLS);
        ShippingStatusService sut = new ShippingStatusService(api);

        // OrderDetails is a mockable interface: receives smart null.
        OrderDetails unstubbed = api.load("O-42");
        assertNotNull(unstubbed);

        // Only when SUT calls state() on smart null does Mockito report an error.
        assertThrows(SmartNullPointerException.class,
                () -> sut.labelFor("O-42"));
    }

    @Test
    void stubDungThiServiceTraKetQuaNghiepVu() {
        OrderApi api = mock(OrderApi.class, Answers.RETURNS_SMART_NULLS);
        OrderDetails details = mock(OrderDetails.class);
        when(api.load("O-42")).thenReturn(details);
        when(details.state()).thenReturn("READY");

        ShippingStatusService sut = new ShippingStatusService(api);

        assertEquals("Trạng thái: READY", sut.labelFor("O-42"));
    }
}
```

**Reading each test:**

1. `mock(OrderApi.class)` uses the standard default answer. Unstubbed `load("O-42")` returns `null`, so calling `details.state()` from real code leads to `NullPointerException`.
2. `mock(OrderApi.class, Answers.RETURNS_SMART_NULLS)` creates a mock with smart answers for calls missing a stub. `OrderDetails` is an interface so a standard mock maker can generate a smart null. Merely **receiving the value** causes no error; calling `state()` on that value triggers `SmartNullPointerException`.
3. Once `when(api.load("O-42")).thenReturn(details)` and `when(details.state()).thenReturn("READY")` are declared, Mockito returns the stubbed results; the SUT works as expected. At this point smart null is no longer needed on the controlled call path.

The first two tests deliberately expect exceptions **to illustrate the technique**. In ordinary business unit tests, you should prepare complete data and assert expected behavior; do not write tests solely to "prove" a smart null appeared on a production path.

### A note when copying the example

In the current code, `OrderDetails` and `OrderApi` are package-private interfaces in the same file as `ShippingStatusService` to keep the example concise. In a real project, you can split them into separate files in the same package if the codebase is organized that way.

The test configuration requires `org.junit.jupiter:junit-jupiter` and `org.mockito:mockito-core` on the test classpath. If you use the `@Mock` annotation, integrate `mockito-junit-jupiter`. You do not need `MockitoExtension` just to call `Mockito.mock(...)` directly as shown above.

## 5. How to enable smart nulls via @Mock and MockSettings

There are three common ways to declare the default answer for a specific mock.

**Way 1 — Creating the mock directly:**

```java
OrderApi api = Mockito.mock(
        OrderApi.class,
        Answers.RETURNS_SMART_NULLS
);
```

**Way 2 — Using @Mock and MockitoExtension in JUnit Jupiter:**

```java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Answers;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertNotNull;

@ExtendWith(MockitoExtension.class)
class SmartNullAnnotationTest {
    @Mock(answer = Answers.RETURNS_SMART_NULLS)
    OrderApi api;

    @Test
    void chuaStubThiTraSmartNullChoInterface() {
        assertNotNull(api.load("O-42"));
    }
}
```

**Way 3 — Using withSettings():**

```java
OrderApi api = Mockito.mock(
        OrderApi.class,
        Mockito.withSettings().defaultAnswer(Answers.RETURNS_SMART_NULLS)
);
```

All three express **the same intent on a single mock**. Do not declare them simultaneously. Do not enable smart nulls on every mock across an entire project just to get nicer error logs; choose it when tracing unstubbed calls is genuinely helpful.

When `@Mock` is initialized by `MockitoExtension`, you can still stub normally. The `@InjectMocks` annotation (if used) only assists with wiring mocks into a **real** SUT; it does not turn the SUT into a mock or change the dependencies' default answers.

## 6. Reading SmartNullPointerException to find the root cause

`SmartNullPointerException` usually helps you answer **two different questions**:

1. **Invalid usage location:** where did the code invoke a method on the smart null?
2. **Smart null origin:** which prior invocation to a Mockito mock **was not stubbed** and supplied the smart null?

For example, when a test calls `sut.labelFor("O-42")`, diagnostic output can point to the `OrderApi.load("O-42")` invocation inside `ShippingStatusService` and the SUT line that subsequently called `state()`. Exact message/stack trace wording varies across Mockito versions, so the block below only illustrates the meaning:

```text
SmartNullPointerException
  - Object used at: ShippingStatusService.labelFor(...)
  - Unstubbed source: api.load("O-42")
  - Related test: ShippingStatusServiceTest.smartNullChiBaoLoiKhiDuocSuDung(...)
```

**Practical tracing workflow:**

1. Locate the **call to the dependency mock** in the stack trace or Mockito message. In the example, that is `api.load("O-42")`.
2. Check whether the test stubbed the right method, the right mock instance, and **the right arguments**. `when(api.load("O-43"))` does not match the call `api.load("O-42")`.
3. Verify that the SUT actually received **the exact mock that was stubbed**. If production code instantiates `new HttpOrderApi(...)` internally, stubbing the test's mock will have no effect.
4. Determine whether the missing stub is a **test setup mistake** or an **unhandled business branch**. Do not merely add `thenReturn(...)` to mask a case production code actually needs to handle.
5. After fixing, **assert the business outcome**; only use `verify` if the interaction is a genuine part of the contract.

**Do not assert verbatim on SmartNullPointerException messages.** These strings are designed to help developers and may change between Mockito releases. Verifying behavior via business outputs or domain exceptions is far more resilient.

### Distinguishing errors caused by stubbing with wrong arguments

Example:

```java
OrderApi api = mock(OrderApi.class, Answers.RETURNS_SMART_NULLS);

OrderDetails details = mock(OrderDetails.class);
when(api.load("O-99")).thenReturn(details); // Stubbed for a different ID.

ShippingStatusService sut = new ShippingStatusService(api);
sut.labelFor("O-42"); // Does not match stub, so it may receive a smart null.
```

Read the actual method the SUT calls and the actual arguments before reaching for `anyString()` to "fix" the error. Broad matchers can make tests pass green while masking the service passing the wrong ID. If the requirement specifically demands `O-42`, keep the stubbing concrete or use `eq("O-42")` when combining multiple matchers.

## 7. Important limitations of RETURNS_SMART_NULLS

### 7.1. Does not always return a smart null

For primitives such as `int` and `boolean`, Mockito has appropriate default values; certain types such as collections, `Optional`, or common value types also have their own empty-return rules depending on Mockito version. The smart null mechanism applies only when needed and when **the return type is mockable**.

If the return type cannot be mocked by the current mock maker/runtime, `RETURNS_SMART_NULLS` may fall back to `null`. You cannot treat "no SmartNullPointerException occurred" as proof that every call was stubbed.

### 7.2. Smart null can alter an if-null branch

Suppose the SUT has the contract "if the order is not found, the API returns `null`":

```java
OrderDetails details = api.load(orderId);

if (details == null) {
    return "Không tìm thấy";
}

return details.state();
```

If a test **does not stub** `load` and uses `RETURNS_SMART_NULLS`, it may receive a smart null object that is **non-null**, skip the `details == null` branch, and only fail when calling `state()`. That outcome reflects the mock's default answer and does not prove the SUT's `null`-handling branch is broken.

To test the "not found" path, **stub the intent explicitly**:

```java
when(api.load("O-missing")).thenReturn(null);
assertEquals("Không tìm thấy", sut.labelFor("O-missing"));
```

The snippet above assumes `sut.labelFor` has been designed with a `null`-handling branch like the code right above it; it **differs** from the complete `ShippingStatusService` version in Section 3, which lacked that branch. In exercises, add that branch to the SUT before using this assertion.

### 7.3. Smart null does not replace strict stubbing

`MockitoExtension` usually integrates checks for unused or mismatched stubs according to the configured strictness policy. Errors such as `UnnecessaryStubbingException` tell you that you declared an unused stub. `RETURNS_SMART_NULLS` solves a different question: **when an invocation matches no stub, how can the returned object help locate the source of the error?**

Do not use smart nulls to avoid fixing wrong stubs, and do not switch all tests to lenient simply because some calls go unused.

### 7.4. Smart null differs from RETURNS_DEEP_STUBS

| Mechanism | Goal | When a call chain is unstubbed |
| --- | --- | --- |
| `RETURNS_DEFAULTS` | Returns standard default values | Can hit `NullPointerException` at the next step. |
| `RETURNS_SMART_NULLS` | **Reports a better error source** when a mockable unstubbed result is used | May raise `SmartNullPointerException` when calling a method on the smart null. |
| `RETURNS_DEEP_STUBS` | Automatically creates mocks for levels of chained calls | Chained calls may keep executing on nested mocks, yet tests easily couple to collaborator structure. |

Do not use `RETURNS_DEEP_STUBS` just to "cure" `SmartNullPointerException`. If a test has to write `when(client.customer().address().country()).thenReturn("VN")`, examine whether the SUT knows too much about the collaborator's internal structure. A meaningful interface method such as `customerCountry(customerId)` is often easier to mock and less affected by refactoring if it fits business responsibilities.

### 7.5. A smart null is neither a spy nor a fake

- **Mock:** a test double for configuring responses and recording calls.
- **Stub:** a way of supplying pre-programmed data to the SUT.
- **Fake:** a simplified yet working implementation, such as an in-memory repository.
- **Spy:** builds on a real object's behavior and can call real methods when unstubbed.
- **Smart null:** a diagnostic value created by a **mock's default answer** for an unstubbed call; it does not represent business data and does not replace fakes or spies.

The phrase "smart null" can be misleading: it cannot infer the test author's intent; it only helps pinpoint missing stubbing.

## 8. Do not turn tests into checks of every interaction

When `RETURNS_SMART_NULLS` points out an unstubbed invocation, learners sometimes react by stubbing every method and adding a string of `verify` calls. That often makes unit tests hard to maintain:

```java
// Example showing how a test becomes tied to individual implementation steps:
verify(api).load("O-42");
verify(details).state();
verifyNoMoreInteractions(api, details);
```

If the requirement is simply "display status READY," the following assertion directly protects the outcome:

```java
assertEquals("Trạng thái: READY", sut.labelFor("O-42"));
```

A valid refactoring might replace `state()` with pre-mapped data or combine data-fetching steps while keeping the displayed output correct. Tests that only assert outcomes adapt much better to internal changes.

**When to verify:** when the interaction is part of the requirement, such as "do not save a receipt if the gateway fails" or "send exactly one notification when an order succeeds." In such cases `verify(repository).save(expected)` or `verifyNoInteractions(repository)` is meaningful. `ArgumentCaptor` is useful when inspecting an object created by the SUT and passed to a collaborator, though if the argument has clear `equals`, `verify(...).save(expected)` is often enough.

**When to fix design:** repeated smart nulls indicate that the SUT traverses multiple dependency layers or instantiates collaborators internally. Constructor injection, factories, or sensible adapters can be used instead of piling up stubs/spies to make a test pass.

## 9. Common errors during use

| Symptom | Cause to consider | Resolution |
| --- | --- | --- |
| `SmartNullPointerException` on a line using a DTO | Prior mock returned a smart null due to a missing or non-matching stub | Find the reported call, check the mock instance and arguments, and stub the needed data. |
| Regular `NullPointerException` despite enabling `RETURNS_SMART_NULLS` | Return type may be non-mockable; `null` came from elsewhere; or code explicitly returned `null` | Inspect the stack trace and value type; do not assume every null is replaced with a smart null. |
| "Not found" branch test no longer behaves as before | Smart null is not `null`, changing `== null` check outcomes | Explicitly stub `thenReturn(null)` for the not-found scenario. |
| `UnnecessaryStubbingException` | Unused stub under strict stubbing | Remove redundant stubs or place stubs only where needed; do not treat this as an agent bug. |
| `Wanted but not invoked` | Verified the wrong mock, arguments, or the SUT changed its call flow | Check the contract first; reduce verifications lacking business meaning. |
| `NotAMockException` on `verify(sut)` | Real SUT created via constructor or `@InjectMocks` is not a Mockito mock | Assert SUT outcomes and verify mock collaborators where appropriate. |
| Test passes despite missing stub on primitive | Default answer returned `0`/`false`, coincidentally matching expectations | Assert all business branches; stub meaningful responses and consider negative tests. |
| Multiple call levels force deep stubs | SUT depends tightly on object structure from collaborator | Evaluate meaningful interfaces/adapters and prefer behavior-focused tests. |

An environment error such as "could not initialize inline Byte Buddy mock maker" differs from a smart null error: that issue concerns the JDK, Mockito mock maker, or instrumentation when **creating the mock**, before any invocation return value is even used.

## 10. Guided practice exercises

### Exercise A — Observing the difference between the two default answers

Use `ShippingStatusService` from Section 3. Create two separate tests:

1. `mock(OrderApi.class)` and call `sut.labelFor("O-42")` without stubbing.
2. `mock(OrderApi.class, Answers.RETURNS_SMART_NULLS)` and call the same method.

Record the **exception type**, the line Java/Mockito reports, and the unstubbed mock invocation. Explain why enabling smart nulls aids diagnosis yet does not fix the test setup error.

**Success criteria:** you identify `api.load("O-42")` as the missing data source and `details.state()` as the site where that data was used.

### Exercise B — Stubbing wrong parameters

Write a test containing:

```java
OrderApi api = mock(OrderApi.class, Answers.RETURNS_SMART_NULLS);
OrderDetails details = mock(OrderDetails.class);

when(api.load("O-99")).thenReturn(details);
when(details.state()).thenReturn("READY");

ShippingStatusService sut = new ShippingStatusService(api);
sut.labelFor("O-42");
```

After inspecting `SmartNullPointerException`, fix the **order ID** in the stub or the SUT's behavior to match the requirement. Do not replace it with `anyString()` if the requirement truly demands ID `O-42`.

### Exercise C — Testing the not-found branch

Extend `ShippingStatusService.labelFor` to detect `api.load(orderId) == null` and return `"Không tìm thấy"`. Write a test with a smart-null mock while **explicitly stubbing `load("O-missing")` to return `null`**, then assert the result. Explain why you cannot rely on the default answer to exercise this branch.

### Exercise D — Distinguishing default return types

Try unstubbed methods returning `int`, `boolean`, `List<String>`, and `OrderDetails`. Observe the return values in your current Mockito version, identify which cases do not produce a smart null, and explain why an "accidentally green" test can still happen when logic treats `0` or an empty collection as real data.

### Exercise E — Choosing among smart null, stub, and fake

An `OrderService` has a test requiring **multiple save/find operations**. You can use a mock repository with concrete stubs or an in-memory fake repository. Explain why a fake can be clearer for multi-state scenarios, whereas `RETURNS_SMART_NULLS` only helps detect certain unstubbed call paths and does not turn a mock into a working data store.

## 11. Checklist before using RETURNS_SMART_NULLS

- [ ] I have identified the **real SUT** and the dependency being mocked.
- [ ] I understand that `RETURNS_SMART_NULLS` is a **default answer** for unstubbed calls, not a way to auto-generate valid data.
- [ ] The return type I want to diagnose is mockable in the current Mockito/runtime version.
- [ ] When encountering `SmartNullPointerException`, I inspect **the unstubbed call source**, arguments, and mock instance before fixing.
- [ ] I explicitly use `thenReturn(null)` when testing a contract that returns `null`.
- [ ] I do not rely on verbatim exception messages or the mere presence of a smart null to assert business behavior.
- [ ] I avoid adding redundant stubs and verifying every call just to silence diagnostic errors.
- [ ] I consider improving dependency boundaries if tests continually require deep stubs or mocking extensive implementation details.

**Conclusion:** `RETURNS_SMART_NULLS` is a helpful diagnostic option when a mock returns an unstubbed object and the SUT subsequently uses it. It makes clear **which call produced the missing value** and **where the value was used**; it does not guarantee catching every missing stub, does not represent business data, and does not replace assertions. Use it to find root causes, then fix the right stub or business handling; keep tests focused on public behavior so they remain resilient when refactoring.