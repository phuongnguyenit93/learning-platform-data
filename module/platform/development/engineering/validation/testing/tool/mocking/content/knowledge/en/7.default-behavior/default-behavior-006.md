# Customizing defaultAnswer for a Mock

In Mockito, when a mock method is called without a **matching stubbing**, the library must decide what to return. Under standard configuration, the default answer (`RETURNS_DEFAULTS`) may be `false`, `0`, an empty collection, `Optional.empty()`, or `null`, depending on the return type. Sometimes, however, a test needs a different rule: for instance, supplying a shared configuration value across many calls, or failing immediately when code invokes a method the test did not anticipate.

Mockito lets you set a **custom default answer per mock** via `Answer<?>` and `withSettings().defaultAnswer(...)`. This is a useful tool when controlling many unstubbed calls, though it can also hide gaps in test data if applied too broadly.

> Key principle: **a default answer is a fallback for unstubbed calls**. It does not replace explicitly stubbing important business scenarios and does not mean every mock in a test suite should share the same rule.

## 1. Learning objectives

After this lesson, you can:

1. Describe the order between **specific stubbing** and the **default answer** when Mockito handles an invocation.
2. Create a mock with `withSettings().defaultAnswer(...)` and a custom `Answer<?>` implementation.
3. Read method name, return type, and arguments from `InvocationOnMock` to decide an appropriate response.
4. Combine custom logic with `Answers.RETURNS_DEFAULTS` for the remaining methods.
5. Distinguish a **mock-wide** default answer from `thenAnswer(...)` or `doAnswer(...)` for a specific stubbing.
6. Use a *fail-fast* strategy safely, understanding why `doReturn(...).when(...)` matters in that case.
7. Recognize the risk of false-green tests and choose simpler mechanisms when a custom default answer is unnecessary.

## 2. How does Mockito decide a return value?

An invocation on a mock passes through two key branches:

```mermaid
flowchart TD
    A["Real code calls dependency mock"] --> B{"Is there a stubbing matching method and arguments?"}
    B -- "Yes" --> C["Execute thenReturn / thenThrow / thenAnswer"]
    B -- "No" --> D["Execute the mock's defaultAnswer"]
    C --> E["Return value or throw exception"]
    D --> E
    E --> F["Code under test continues processing"]
```

Example:

```java
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

interface ProductGateway {
    int countAvailable();
}

ProductGateway gateway = mock(ProductGateway.class);

// No stubbing for countAvailable() -> uses default answer.
int initialCount = gateway.countAvailable(); // Normally 0.

when(gateway.countAvailable()).thenReturn(12);
int nextCount = gateway.countAvailable();    // 12 from stubbing.
```

From this, separate two concepts:

- **Stubbing:** "When `countAvailable()` is called in this scenario, return 12."
- **Default answer:** "When **any unstubbed call** on this mock occurs, apply a fallback rule."

A default answer is not a claim that the real dependency returns such results. If used to mask unprepared test data, a test can take the wrong branch and still pass green.

## 3. Built-in default answers

Mockito provides built-in strategies through `org.mockito.Answers`:

| Answer | How it works | When to consider |
| --- | --- | --- |
| `RETURNS_DEFAULTS` | Default values for primitives, wrappers, and supported containers; ordinary objects may be `null` | Most unit tests |
| `RETURNS_SMART_NULLS` | Attempts more diagnostic errors when using an unstubbed object value; has type-based fallbacks | When tracing calls missing a stub |
| `RETURNS_MOCKS` | Attempts to return mocks for certain return types instead of `null` | Special cases; can hide unprepared dependencies |
| `RETURNS_DEEP_STUBS` | Supports creating mocks for levels in compatible call chains | Legacy code with hard-to-fix access chains |
| `CALLS_REAL_METHODS` | Uses real methods as the default answer when an implementation exists | Partial mocks; side effects must be controlled |
| `RETURNS_SELF` | Returns the mock itself for calls whose return type is compatible with it | Some builders/fluent APIs |

To use a built-in answer:

```java
import org.mockito.Answers;
import static org.mockito.Mockito.mock;

ProductGateway gateway =
        mock(ProductGateway.class, Answers.RETURNS_SMART_NULLS);
```

Or with an annotation:

```java
import org.mockito.Answers;
import org.mockito.Mock;

@Mock(answer = Answers.RETURNS_SMART_NULLS)
ProductGateway gateway;
```

`@Mock(answer = ...)` takes a value from the `Answers` enum. If you want to write a **custom Answer**, use `mock(..., withSettings().defaultAnswer(customAnswer))`. You cannot pass an arbitrary `Answer` implementation class directly into that annotation parameter.

## 4. Syntax for creating a mock with a custom defaultAnswer

`Answer<T>` is a functional interface with the method `answer(InvocationOnMock invocation)`. Therefore, a lambda can be used:

```java
import org.mockito.stubbing.Answer;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.withSettings;

Answer<Object> customAnswer = invocation -> {
    // Decide the result based on the unstubbed invocation.
    return null;
};

ProductGateway gateway = mock(
        ProductGateway.class,
        withSettings().defaultAnswer(customAnswer)
);
```

The snippet above only shows syntax: returning `null` for every type is **unsafe** if a method returns a primitive or container that code needs to use. A realistic custom answer must return a value **compatible with the return type** or delegate to a standard answer.

You can build a dedicated class instead of a lambda if multiple tests share the rule:

```java
import org.mockito.invocation.InvocationOnMock;
import org.mockito.stubbing.Answer;

final class LocalDefaults implements Answer<Object> {
    @Override
    public Object answer(InvocationOnMock invocation) throws Throwable {
        // Custom rule here.
        return org.mockito.Answers.RETURNS_DEFAULTS.answer(invocation);
    }
}
```

If the rule is simple, a lambda inside the test fixture is usually more readable than creating a shared class.

## 5. Complete example: customizing one method while keeping remaining defaults

Suppose a service reads a request limit from a gateway before looking up a customer. So that multiple tests share a fixed limit, we want the mock to return `3` for `requestLimit()` when unstubbed. Remaining calls still follow `RETURNS_DEFAULTS`.

### 5.1. Real business code

```java
import java.util.Optional;

record Customer(String id, String displayName) {}

interface CustomerGateway {
    int requestLimit();
    Optional<Customer> findById(String id);
    boolean maintenanceMode();
}

final class GreetingService {
    private final CustomerGateway customers;

    GreetingService(CustomerGateway customers) {
        this.customers = customers;
    }

    String greet(String customerId) {
        if (customers.requestLimit() <= 0) {
            throw new IllegalStateException("Không được phép gửi yêu cầu");
        }
        if (customers.maintenanceMode()) {
            return "Hệ thống đang bảo trì";
        }
        return customers.findById(customerId)
                .map(customer -> "Xin chào, " + customer.displayName())
                .orElse("Không tìm thấy khách hàng");
    }
}
```

The service remains a real object. Only the `CustomerGateway` interface is replaced with a mock in the tests.

### 5.2. JUnit 5 + Mockito unit tests

```java
import org.junit.jupiter.api.Test;
import org.mockito.Answers;
import org.mockito.stubbing.Answer;

import java.util.Optional;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;
import static org.mockito.Mockito.withSettings;

class GreetingServiceTest {
    private CustomerGateway createGateway() {
        Answer<Object> defaults = invocation -> {
            if (invocation.getMethod().getName().equals("requestLimit")
                    && invocation.getMethod().getParameterCount() == 0) {
                return 3;
            }
            return Answers.RETURNS_DEFAULTS.answer(invocation);
        };
        return mock(CustomerGateway.class,
                withSettings().defaultAnswer(defaults));
    }

    @Test
    void layTenKhachHangKhiTonTai() {
        CustomerGateway gateway = createGateway();
        when(gateway.findById("C-1"))
                .thenReturn(Optional.of(new Customer("C-1", "Lan")));
        GreetingService service = new GreetingService(gateway);

        assertEquals("Xin chào, Lan", service.greet("C-1"));
        verify(gateway).findById("C-1");
    }

    @Test
    void khongTimThayKhachHang() {
        CustomerGateway gateway = createGateway();
        GreetingService service = new GreetingService(gateway);

        // findById unstubbed: RETURNS_DEFAULTS yields Optional.empty().
        assertEquals("Không tìm thấy khách hàng", service.greet("C-404"));
    }

    @Test
    void stubCuTheGhiDeDefaultAnswer() {
        CustomerGateway gateway = createGateway();
        when(gateway.requestLimit()).thenReturn(0);
        GreetingService service = new GreetingService(gateway);

        assertThrows(IllegalStateException.class,
                () -> service.greet("C-1"));
    }
}
```

In the example:

1. `createGateway()` applies the rule **only to the mock created there**; other mocks are unaffected.
2. When `requestLimit()` is unstubbed, the custom answer returns `3`.
3. When `findById(...)` is unstubbed, delegating to `Answers.RETURNS_DEFAULTS` makes the method return `Optional.empty()` instead of `null`.
4. `when(gateway.findById("C-1"))` still takes precedence; the result in the first test is the stubbed customer.
5. `when(gateway.requestLimit()).thenReturn(0)` also overrides the fallback rule for that method.

**Note on test quality:** the test `khongTimThayKhachHang` here intentionally relies on the default answer to **illustrate the mechanism**. In business unit tests, you should normally write `when(gateway.findById("C-404")).thenReturn(Optional.empty())` to express the scenario clearly. Relying solely on default values can hide calling the wrong method or passing the wrong ID.

## 6. Using InvocationOnMock properly

`InvocationOnMock` lets you inspect details of the invocation currently being handled:

| API | Meaning | Usage example |
| --- | --- | --- |
| `invocation.getMethod()` | The invoked `java.lang.reflect.Method` | Inspect name, parameter types, and return type |
| `invocation.getArguments()` | Array of actual arguments | Read `customerId` or log error details |
| `invocation.getArgument(0)` | Get argument by position, with generic support | Use when the method signature is known |
| `invocation.getMock()` | The mock instance receiving the call | Distinguish when one Answer is attached to multiple mocks |
| `invocation.callRealMethod()` | Call the real method if possible | Only for intentional partial mocks |

For instance, a default answer computing a result from an argument:

```java
interface QuotaGateway {
    int quotaFor(String tier);
    boolean enabled();
}

Answer<Object> quotaDefaults = invocation -> {
    if (invocation.getMethod().getName().equals("quotaFor")) {
        String tier = invocation.getArgument(0);
        return "PREMIUM".equals(tier) ? 20 : 5;
    }
    return Answers.RETURNS_DEFAULTS.answer(invocation);
};

QuotaGateway quotas = mock(QuotaGateway.class,
        withSettings().defaultAnswer(quotaDefaults));
```

This simulates a general rule: `quotaFor("PREMIUM")` returns `20`, while other tiers return `5` when unstubbed. However, if testing *quota calculation logic* is the goal of the test, **you must not put that exact logic inside the Answer** and merely assert that the mock returns the right value. Doing so only tests the code in the fixture, not the real implementation.

Comparing method names in examples helps keep syntax easy to read. In test code with overloaded methods, also check **parameter types**, parameter count, or the `Method` object itself to avoid accidentally applying a rule to another method with the same name. Avoid treating method name strings as a long-term business contract.

## 7. Choosing defaultAnswer, thenAnswer, or doAnswer?

These three APIs all involve `Answer`, yet they have **different scopes**:

| API | Scope of effect | Meaning |
| --- | --- | --- |
| `withSettings().defaultAnswer(answer)` | **Unstubbed methods of a mock** | Fallback policy |
| `when(mock.method(args)).thenAnswer(answer)` | **One stubbed method and argument set** | Response for a specific scenario |
| `doAnswer(answer).when(mock).method(args)` | **One specific stubbing**, also suitable for `void` methods | Configure response without calling the method inside `when(...)` |

Example of `thenAnswer(...)` for just one method:

```java
interface OrderLookup {
    String referenceFor(String orderId);
    int retryCount();
}

OrderLookup lookup = mock(OrderLookup.class);

when(lookup.referenceFor(anyString()))
        .thenAnswer(invocation -> {
            String id = invocation.getArgument(0);
            return "REF-" + id;
        });
```

The snippet above requires `import static org.mockito.ArgumentMatchers.anyString;`. `referenceFor("O-7")` returns `REF-O-7`, while `retryCount()` still follows the mock's default answer. There is no need to change the default policy for every method just to compute an argument-dependent response for a single API.

For `void` methods, `doAnswer(...)` lets you record a side effect into test data:

```java
interface AuditSink {
    void record(String event);
}

AuditSink audit = mock(AuditSink.class);
java.util.List<String> events = new java.util.ArrayList<>();

doAnswer(invocation -> {
    events.add(invocation.getArgument(0));
    return null; // void method.
}).when(audit).record(anyString());
```

The snippet above requires importing `doAnswer` and `anyString`. If the goal is simply verifying the event was sent, `verify(audit).record("ORDER_CREATED")` is usually shorter and less coupled to implementation than collecting into a list. Use `doAnswer` when you truly need to compute a call-dependent response or simulate a side effect needed to drive logic under test.

## 8. Fail-fast: throwing an error when a method is unstubbed

A custom default answer can make a test **fail immediately** if code calls a method on a mock for which the test did not define a response. This is useful at critical boundaries, such as payment gateways or systems executing commands with major side effects.

Example:

```java
record PaymentReceipt(String transactionId) {}

interface PaymentPort {
    PaymentReceipt charge(String orderId, long amountVnd);
}

final class PaymentService {
    private final PaymentPort payments;

    PaymentService(PaymentPort payments) {
        this.payments = payments;
    }

    PaymentReceipt pay(String orderId, long amountVnd) {
        if (amountVnd <= 0) {
            throw new IllegalArgumentException("Số tiền phải dương");
        }
        return payments.charge(orderId, amountVnd);
    }
}
```

Test:

```java
import java.util.Arrays;
import org.junit.jupiter.api.Test;
import org.mockito.stubbing.Answer;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.doReturn;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.withSettings;

class PaymentServiceFailFastTest {
    private PaymentPort createStrictPort() {
        Answer<Object> failOnUnexpectedCall = invocation -> {
            throw new AssertionError(
                    "Chưa stub: " + invocation.getMethod().getName()
                    + Arrays.toString(invocation.getArguments())
            );
        };
        return mock(PaymentPort.class,
                withSettings().defaultAnswer(failOnUnexpectedCall));
    }

    @Test
    void thanhToanTheoPhanHoiDaKhaiBao() {
        PaymentPort payments = createStrictPort();
        doReturn(new PaymentReceipt("TX-9"))
                .when(payments).charge("O-9", 250_000L);
        PaymentService service = new PaymentService(payments);

        assertEquals(new PaymentReceipt("TX-9"),
                service.pay("O-9", 250_000L));
    }

    @Test
    void loiNgayKhiGoiPhanHoiChuaDuocKhaiBao() {
        PaymentPort payments = createStrictPort();
        PaymentService service = new PaymentService(payments);

        assertThrows(AssertionError.class,
                () -> service.pay("O-10", 250_000L));
    }
}
```

**Why does the first test use `doReturn(...).when(...)`?** With `when(payments.charge(...)).thenReturn(...)`, Java must **call `payments.charge(...)` first** so Mockito can record the stubbing. In that moment, the custom default answer can throw `AssertionError` right in the Arrange phase before `thenReturn(...)` is configured. The `doReturn(...).when(...)` syntax avoids executing the default answer while setting up stubbing. This rule is especially important for default answers with side effects or intentional exceptions.

`AssertionError` is only appropriate in test fixtures; do not use this policy to replace business error handling in production. The second test deliberately demonstrates that fail-fast mode works. In ordinary business tests, you do not need to write dedicated tests for the Mockito library once the policy is already verified and reused.

### Limitations of fail-fast

- A few calls tied to internal mock behavior such as `equals`, `hashCode`, or `toString` receive special handling; do not design fail-fast assuming the custom answer will observe every such call.
- For unstubbed `void` methods, the Answer may be called; if you want to allow a no-op, explicitly recognize that method and return `null`.
- In tests with many dependencies, failing on any unstubbed method can make setup verbose and brittle. Apply it only when the benefit of catching missing scenarios is large enough.
- If an important method has multiple argument variations, a mismatched stubbing goes to the default answer. That can uncover bugs; it may also call for reviewing matchers rather than hastily widening stubbing with `any()`.

## 9. Hybrid model: customize a little, delegate the rest

For most tests, the lowest-risk approach is to **customize only the methods that truly need it** and delegate other calls to standard behavior:

```java
Answer<Object> configuredDefaults = invocation -> {
    if (invocation.getMethod().getName().equals("requestLimit")
            && invocation.getMethod().getParameterCount() == 0) {
        return 3;
    }
    return Answers.RETURNS_DEFAULTS.answer(invocation);
};
```

If you always return `null` instead, a `boolean` or `int` method may suffer a type error, and an `Optional`-returning method may trigger `NullPointerException` when the SUT calls `map(...)`. A default answer **does not arbitrarily cast** the result you return.

When custom behavior is needed for several methods, organize rules into small functions based on `Method` and arguments. Avoid writing a hundred-line Answer simulating an entire real dependency: that is usually a sign you should build a **stateful fake** or an **in-memory implementation** with a clearer contract.

Several safety rules:

1. Ensure the result has a type compatible with the method declaration, especially for primitives and generic containers.
2. Keep the Answer **deterministic**; avoid network calls, real wall-clock time, or global state unless needed.
3. Do not use an Answer to re-implement the exact algorithm of the SUT under test.
4. Explicitly stub values that determine business branches, even when they match defaults.
5. Use `verify` intentionally when an interaction is part of the contract; do not verify every getter to compensate for a broad default answer.

## 10. Customizing one mock does not affect other mocks

Consider two mocks of the same type:

```java
CustomerGateway first = mock(
        CustomerGateway.class,
        withSettings().defaultAnswer(invocation -> {
            if (invocation.getMethod().getName().equals("requestLimit")) {
                return 3;
            }
            return Answers.RETURNS_DEFAULTS.answer(invocation);
        })
);

CustomerGateway second = mock(CustomerGateway.class);
```

`first.requestLimit()` returns `3` when unstubbed; `second.requestLimit()` follows the standard default configuration, normally returning `0`. Both mocks can still be stubbed and verified independently. This is an advantage of `withSettings().defaultAnswer(...)` over changing the answer policy across the entire test environment.

**Do not set a global custom Answer** just to shorten a group of tests: altering defaults can affect other tests in ways that are hard to notice. If several tests genuinely need that rule, use a clearly named mock factory/helper so readers know that mock has special behavior.

## 11. Strict stubbing, custom Answer, and "false-green tests"

`MockitoExtension` with JUnit 5 normally enables strict stubbing to catch unused stubs or certain cases of mismatched stub arguments. **Strict stubbing does not mean every unstubbed call is forbidden.** When no stubbing matches, a mock can still use its default answer.

Suppose the service mistakenly calls `findById("C-2")` when the test expects `findById("C-1")`. If the default answer returns `Optional.empty()`, a "not found" test can pass green even though the service passed the wrong ID. If a custom answer returns a dummy customer for **every** ID, that risk is even higher.

To make tests meaningful:

- Explicitly stub `findById("C-1")` in the found scenario and assert output data.
- Add the not-found branch with explicit `Optional.empty()`.
- If the customer ID sent to the dependency is an important contract, use `verify(gateway).findById("C-1")`.
- Do not default to replacing every argument with `anyString()` just to match stubbing.

A very broad custom default answer can make almost any test "run" while reducing its ability to detect logic bugs. Distinguish **convenience in creating mocks** from **confidence provided by assertions**.

## 12. When should you use a simpler alternative?

| Need | Usually reasonable choice |
| --- | --- |
| One method returns a fixed value in one test | `when(...).thenReturn(...)` |
| One method returns an argument-dependent result | `thenAnswer(...)` on that method |
| A `void` method needs a simulated behavior or argument capture | `doAnswer(...)`, or `ArgumentCaptor` if only observing |
| Multiple unstubbed calls must follow the same fallback rule | `withSettings().defaultAnswer(customAnswer)` |
| Want immediate failure when an out-of-scenario method is called | Custom fail-fast Answer, combined with `doReturn`/`doThrow` for stubbing |
| Need stateful storage and retrieval across multiple calls | Fake/in-memory implementation instead of an Answer simulating a datastore |
| Need to prove real SQL, HTTP, or broker works | Integration/contract test against the real adapter |
| Dependency exposes deep getter chains | Refactor interface/constructor injection; do not rely on deep stubs long-term |

When using `Answers.CALLS_REAL_METHODS` or `RETURNS_DEEP_STUBS`, still examine limitations and side effects. `CALLS_REAL_METHODS` can invoke real code on mocks; `RETURNS_DEEP_STUBS` can tightly couple tests to object structure. Do not use them as a general substitute for testable design.

## 13. Common mistakes when writing custom Answers

| Symptom | Common cause | Fix |
| --- | --- | --- |
| `when(...).thenReturn(...)` throws right during Arrange | Fail-fast default Answer ran before stubbing completed | Use `doReturn(...).when(...)` or adjust policy |
| `NullPointerException` when SUT calls `Optional.map(...)` | Custom Answer returned `null` for an `Optional` method | Return `Optional.empty()` or delegate to `RETURNS_DEFAULTS` |
| Wrong return type from mock | Answer returned `String` for an `int` method, or an incompatible object | Check `getMethod().getReturnType()` and return the matching type |
| Tests randomly fail on CI | Answer reads time, randomness, or external state | Use deterministic values and inject controlled data sources |
| Test passes green when code calls wrong method | Answer is too broad or matchers always accept | Stub scenarios explicitly, assert populated branches, and verify when meaningful |
| Test hard to read, hundreds-of-lines Answer | Mock is simulating a complex stateful system | Build a small fake or test adapter with a clear API |
| Other mocks also change behavior unexpectedly | Shared fixture or default configuration applied too broadly | Create mocks via clearly named factories and choose policies per test |

In addition, `invocation.callRealMethod()` should only be called when an appropriate real implementation truly exists and the test wants to execute that code. Do not call it arbitrarily on interfaces without implementations or on dependencies performing I/O; running real code can trigger side effects outside unit test scope.

## 14. Self-practice exercise

You have this interface:

```java
interface DiscountConfig {
    int defaultPercent();
    java.util.Optional<Integer> percentFor(String customerId);
    boolean campaignActive();
}
```

Create a mock with a default answer as follows:

1. `defaultPercent()` returns `5` if unstubbed.
2. `percentFor(...)` and `campaignActive()` continue using `Answers.RETURNS_DEFAULTS`.
3. In one test, stub `percentFor("C-1")` to return `Optional.of(10)` and verify a service applies a 10% discount.
4. In another test, stub `campaignActive()` to return `true` and verify the campaign branch.
5. Try using a fail-fast default answer; observe why `when(mock.defaultPercent()).thenReturn(7)` can fail right during Arrange, then switch to `doReturn(7).when(mock).defaultPercent()`.

Answer three questions yourself: (a) does an unstubbed mock really reflect production configuration? (b) when changing the discount formula, does the test still execute the service's real logic? (c) is a simple config fake easier to understand than a long custom Answer?

## 15. Key takeaways

`defaultAnswer` lets you define **a fallback rule for unstubbed invocations on a mock**. You can pick a built-in strategy from `Answers` or write your own `Answer<Object>` and attach it via `withSettings().defaultAnswer(...)`. Matching stubbings still take precedence; `thenAnswer` and `doAnswer` apply only to specifically stubbed calls.

Customizing the default answer is valuable when it keeps fixtures clear, deterministic, or catches unexpected calls outside the scenario. Yet when a default answer starts replacing most of the test data, revisit mock scope and dependency design. A durable unit test needs to **run the real business object, set up branches intentionally, and assert the right outcomes or important interactions**, rather than letting a fallback answer mechanism accidentally decide test results.