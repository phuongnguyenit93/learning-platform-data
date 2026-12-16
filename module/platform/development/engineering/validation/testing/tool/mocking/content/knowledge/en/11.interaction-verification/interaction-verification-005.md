# Distinguishing Not Calling One Method from Not Calling the Entire Mock

A Java unit test does not just need to know **what the object under test returns**, but sometimes also needs to ensure it **does not send a disallowed call** to a dependency. For example: an already-paid order must not be charged again; invalid input data must not access the payment gateway.

In Mockito, these two requirements have different levels of strictness:

- **Not calling one specific method**: use `verify(mock, never()).method(...)`, equivalent to `verify(mock, times(0)).method(...)`. Other methods on the same mock can still be called.
- **Not calling any method on the mock**: use `verifyNoInteractions(mock)`. A call to *any method* on that mock causes the check to fail.

This is a lesson in the **Interaction Verification** chapter, part of the `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING` module. We will practice Mockito with JUnit 5, combining stubbing, argument matchers, and `verify` modes; then distinguish `verifyNoMoreInteractions` further to avoid writing overly tight tests that break easily on refactoring. Guiding principle throughout: only verify interactions when they are an important part of the business contract.

## 1. Two Different Negative Assertions

Suppose `PaymentGateway` has two methods:

```java
interface PaymentGateway {
    boolean isSettled(String orderId);
    void charge(String orderId, long amountInCents);
}
```

When processing an already-paid order, the service may need to **read the payment status** via `isSettled(...)`, yet strictly **must not call `charge(...)`** again.

The two checks below are **not equivalent**:

```java
// Forbids one kind of call; still allows isSettled(...).
verify(gateway, never()).charge(any(), anyLong());

// Forbids all interactions on the same gateway, including isSettled(...).
verifyNoInteractions(gateway);
```

If the service called `gateway.isSettled("O-7")` without ever calling `charge(...)`, the first check **passes**, whereas the second check **fails**. The second test would falsely flag completely valid business behavior.

| Situation on the same mock `gateway` | `verify(gateway, never()).charge(any(), anyLong())` | `verifyNoInteractions(gateway)` |
| --- | --- | --- |
| No calls at all | Passes | Passes |
| Only calls `isSettled("O-7")` | Passes | **Fails** |
| Calls `charge("O-7", 1000L)` | **Fails** | **Fails** |
| Calls both `isSettled` and `charge` | **Fails** | **Fails** |
| Calls another method on gateway | Passes if `charge` was not called | **Fails** |

The outcomes in the table assume a regular mock, where `charge` takes a (possibly null) `String` and a `long`; `any()` and `anyLong()` are used to forbid all `charge` calls regardless of argument values.

**Quick selection rule:** if the requirement is **"must not charge"**, forbid the `charge` method. If the requirement is **"input is invalid so the gateway must not be touched at all"**, forbid all interactions with the gateway.

## 2. APIs to Remember

### 2.1. `never()` and `times(0)`: matching call count equals 0

```java
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;

verify(gateway, never()).charge("O-7", 1000L);
verify(gateway, times(0)).charge("O-7", 1000L);
```

These two lines are equivalent in meaning: there is no **call matching both the method name and arguments** `charge("O-7", 1000L)`. When the goal is expressing a forbidden behavior, `never()` is usually easier to read.

Scope notes:

- `never()` does not automatically forbid other methods on the mock.
- `never()` does not forbid calls to **the same method with different arguments**, unless matchers are broad enough.
- Forbidden calls are counted against the **interaction history of the exact mock instance** passed to `verify`.
- `never()` also passes when the mock receives **no** calls at all, so by itself it does not prove another required behavior occurred.

### 2.2. `verifyNoInteractions(mock)`: zero calls at all

```java
import static org.mockito.Mockito.verifyNoInteractions;

verifyNoInteractions(gateway);
```

This is a stronger check: a call to `isSettled`, `charge`, or another business method on **that same mock** violates it. This check fits when the service must reject input **before** touching an external dependency.

Multiple mocks can be passed:

```java
verifyNoInteractions(paymentGateway, notificationGateway);
```

The call above checks **the two listed mocks**. It does not automatically check every object in the program. For each test, identify precisely which dependencies truly must remain untouched.

### 2.3. `verifyNoMoreInteractions(mock)`: no **unverified** calls

```java
import static org.mockito.Mockito.verifyNoMoreInteractions;

verify(gateway).isSettled("O-7");
verifyNoMoreInteractions(gateway);
```

Unlike `verifyNoInteractions`, `verifyNoMoreInteractions` **permits verified interactions**, yet requires no unverified interactions remain. It is typically used after `verify(...)` statements and does **not mean** "the mock was never called."

Three goals to distinguish:

| Goal | Appropriate API |
| --- | --- |
| Do not call `charge(...)` with chosen arguments | `verify(gateway, never()).charge(...)` |
| Do not use `gateway` for any purpose | `verifyNoInteractions(gateway)` |
| After verifying permitted interactions, no other interactions remain on gateway | `verifyNoMoreInteractions(gateway)` |

`verifyNoMoreInteractions` can tie tests too tightly to internal structure. Use it only when **no other interactions** is a contract condition, not to "tighten up" every test.

## 3. Business Example: Distinguishing Reading Status from Charging

Consider a payment service with three branches:

1. Invalid input: return `INVALID_INPUT` **without calling the gateway**.
2. Already paid order: read status and return `ALREADY_PAID` **without charging again**.
3. Unpaid order: read status and call `charge` once.

Application code:

```java
import java.util.Objects;

interface PaymentGateway {
    boolean isSettled(String orderId);
    void charge(String orderId, long amountInCents);
}

enum PaymentStatus {
    INVALID_INPUT,
    ALREADY_PAID,
    CHARGED
}

final class PaymentService {
    private final PaymentGateway gateway;

    PaymentService(PaymentGateway gateway) {
        this.gateway = Objects.requireNonNull(gateway);
    }

    PaymentStatus pay(String orderId, long amountInCents) {
        if (orderId == null || orderId.isBlank() || amountInCents <= 0) {
            return PaymentStatus.INVALID_INPUT;
        }

        if (gateway.isSettled(orderId)) {
            return PaymentStatus.ALREADY_PAID;
        }

        gateway.charge(orderId, amountInCents);
        return PaymentStatus.CHARGED;
    }
}
```

The service takes its dependency via constructor so unit tests can replace the real gateway with a Mockito mock. `PaymentStatus` is the observable business outcome. The differences among the three branches dictate **which kind of negative verification to use**.

## 4. Test A: Already Paid Order — Forbid One Method, Not the Entire Mock

JUnit 5 test:

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.anyLong;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

class PaymentServiceAlreadyPaidTest {
    @Test
    void checksStatusButDoesNotChargeAgain() {
        PaymentGateway gateway = mock(PaymentGateway.class);
        when(gateway.isSettled("O-7")).thenReturn(true);

        PaymentStatus result =
            new PaymentService(gateway).pay("O-7", 1000L);

        assertEquals(PaymentStatus.ALREADY_PAID, result);
        verify(gateway).isSettled("O-7");
        verify(gateway, never()).charge(any(), anyLong());
    }
}
```

The test above states two accurate requirements:

- The service **queried the status** of order `O-7`.
- The service **must not charge** again, regardless of whether arguments might differ from expectations.

**Do not replace the last line with `verifyNoInteractions(gateway)`.** That clause forbids `isSettled` as well, whereas reading status is the necessary part of the `ALREADY_PAID` branch.

Doing both `verify(gateway).isSettled(...)` and `verify(gateway, never()).charge(...)` makes sense **if** the service's contract requires confirming status before skipping payment. If the only requirement is "do not charge a second time," asserting `ALREADY_PAID` and `never().charge(...)` may already suffice; do not verify every execution detail just because Mockito allows it.

## 5. Test B: Invalid Input — Must Not Interact with Gateway

For bad data, the service must stop before reaching the payment gateway. This is the situation suited to `verifyNoInteractions`:

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verifyNoInteractions;

class PaymentServiceInvalidInputTest {
    @Test
    void rejectsInvalidInputWithoutTouchingGateway() {
        PaymentGateway gateway = mock(PaymentGateway.class);
        PaymentService service = new PaymentService(gateway);

        PaymentStatus result = service.pay("", 1000L);

        assertEquals(PaymentStatus.INVALID_INPUT, result);
        verifyNoInteractions(gateway);
    }
}
```

This is a meaningful check at the **boundary with an external system**: the service must not read status, charge, or use another gateway function when data is invalid.

There is no need to stub `isSettled(...)` or `charge(...)` for this test: the service must not call them. Adding redundant stubs makes tests harder to read; when using `MockitoExtension` with strict stubbing, unused stubs can also cause unnecessary warnings/errors.

### Why Is `never().charge(...)` Not Enough in This Test?

Suppose the application code is changed to:

```java
// Wrong handling: invalid data yet still accesses gateway.
if (orderId == null || orderId.isBlank() || amountInCents <= 0) {
    gateway.isSettled("UNKNOWN");
    return PaymentStatus.INVALID_INPUT;
}
```

Then `verify(gateway, never()).charge(any(), anyLong())` **still passes** because there was no charge, yet the service unnecessarily called `isSettled`. `verifyNoInteractions(gateway)` will **catch** this violation. Pick the verification matching the **policy you genuinely want to protect**.

## 6. Test C: New Order — Verifying Required Interaction

For a valid and unpaid order, calling `charge` is required behavior. In that case use positive verification:

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

class PaymentServiceNewPaymentTest {
    @Test
    void chargesAnUnsettledOrder() {
        PaymentGateway gateway = mock(PaymentGateway.class);
        when(gateway.isSettled("O-9")).thenReturn(false);
        PaymentService service = new PaymentService(gateway);

        PaymentStatus result = service.pay("O-9", 1500L);

        assertEquals(PaymentStatus.CHARGED, result);
        verify(gateway).charge("O-9", 1500L);
    }
}
```

`verify(gateway).charge(...)` defaults to `verify(gateway, times(1)).charge(...)` with the exact arguments. There is no need to write `never()` or `verifyNoInteractions` for the branch that is allowed to charge.

If the order "read status **before** charging" is an **independent requirement**, Mockito can also check ordering:

```java
import org.mockito.InOrder;
import static org.mockito.Mockito.inOrder;

InOrder order = inOrder(gateway);
order.verify(gateway).isSettled("O-9");
order.verify(gateway).charge("O-9", 1500L);
```

The example above assumes mock creation, stubbing, and calling `service.pay(...)` already happened. Use `InOrder` only when ordering is part of the contract; if ordering is merely an implementation detail, locking it down can cause the test to break after a refactor that remains business-valid.

## 7. Common Trap: `never()` Is Scoped by **Arguments**

A negative verification does not automatically mean "this method was never called with any parameters."

```java
// Only forbids charging for specifically orderId O-7.
verify(gateway, never()).charge(eq("O-7"), anyLong());
```

This verification **misses** a call to `gateway.charge("O-8", 1000L)`. If the business requirement is **"never charge any order at all"**, the condition above is too narrow.

Write the negative scope properly:

```java
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.anyLong;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;

verify(gateway, never()).charge(any(), anyLong());
```

Here:

- `any()` accepts a `String`-typed argument that may be `null` (in modern Mockito usage); it has a broader scope than `anyString()`, because `anyString()` typically only matches non-`null` strings.
- `anyLong()` covers every value of the primitive `long` parameter.
- If a method has multiple parameters and uses an argument matcher on one parameter, matchers must be used for **all** parameters in the same call. `eq(...)` is how a fixed value is expressed as a matcher.

**Distinguish the following goals:**

| Testing intent | Appropriate clause |
| --- | --- |
| Must not charge for **order O-7** | `verify(gateway, never()).charge(eq("O-7"), anyLong())` |
| Must not call `charge` for **any order** | `verify(gateway, never()).charge(any(), anyLong())` |
| Must not call **any method** on gateway | `verifyNoInteractions(gateway)` |

The broader the matcher, the stronger the ban on one method; nevertheless, even `never().charge(any(), anyLong())` still **does not forbid `isSettled(...)`**. That is the boundary between **not calling one method** and **not calling the entire mock**.

## 8. Do Not Confuse `verifyNoMoreInteractions` with `verifyNoInteractions`

Consider the `ALREADY_PAID` branch with one valid `isSettled` call:

```java
when(gateway.isSettled("O-7")).thenReturn(true);
new PaymentService(gateway).pay("O-7", 1000L);

verify(gateway).isSettled("O-7");
verifyNoMoreInteractions(gateway); // May pass: all actual calls were verified.

// NOT equivalent:
// verifyNoInteractions(gateway);   // Fails: isSettled was called.
```

`verifyNoMoreInteractions` checks **no unverified calls remain**, whereas `verifyNoInteractions` checks **no calls existed** in the first place. Having `verify(gateway).isSettled(...)` succeed **does not erase the call history** on the mock so that `verifyNoInteractions` can pass.

Conversely, if you only write:

```java
verify(gateway, never()).charge(any(), anyLong());
verifyNoMoreInteractions(gateway);
```

then `verifyNoMoreInteractions` can still **fail** because `isSettled(...)` was called yet **was not verified**. A passing `never()` does not automatically mark another valid call as verified.

### Be Careful About Overusing `verifyNoMoreInteractions`

For example, later the service adds a valid status-read call for logging or observability. If prior tests always used `verifyNoMoreInteractions(gateway)` when the business requirement was only "do not charge again," tests can break even though the correctness of not double-charging is preserved.

Ask yourself: **"Are all other calls genuinely forbidden, or am I just trying to make the test stricter?"** If there is no rule forbidding other interactions, `never().charge(...)` and appropriate business assertions are enough.

## 9. Scope of One Mock vs. Multiple Mocks

`verifyNoInteractions(gateway)` only observes the **passed `gateway` mock instance**. It does not inspect every dependency in the application. If the service also accepts a separate audit mock:

```java
interface AuditPort {
    void record(String message);
}
```

then having no interaction with the payment gateway **does not mean** audit was not called either. Two different requirements:

```java
verifyNoInteractions(gateway); // Only forbids calls to gateway.

// Use only when the contract requires both dependencies receive no calls:
verifyNoInteractions(gateway, auditPort);
```

These two lines illustrate **different scope choices**; `auditPort` is assumed to be a mock created in an actual test. If the business allows writing an audit log when rejecting bad input while forbidding gateway calls, do not accidentally apply the negative clause to audit.

If the same mock is passed into multiple parts of a fixture, interactions from any component using **that exact instance** can be recorded by Mockito. Therefore, mocks should be created fresh for each test; avoid `static` shared mocks and assuming all interactions came from the business method under test.

## 10. Interactions Before the Test Starts and How to Design Fixtures

A good test should not have to ambiguously separate "calls created by setup" from "calls created by the service under test." For example, in `@BeforeEach`, if a fixture itself calls `gateway.isSettled(...)` to build state, `verifyNoInteractions(gateway)` at the end of the test will see that the gateway was called, even though the test's service might not have touched it.

To keep boundaries clear:

1. Create mocks and configure stubbing in setup; **avoid calling mock methods yourself as business behavior** just to prepare data.
2. Call the exact method of the **system under test (SUT)** in the test body.
3. Assert observable results and then verify necessary interactions.
4. For the negative condition "must not touch gateway," use a fresh, clean mock for each test.

Mockito has `clearInvocations(...)` to clear call history when truly needed, but using it regularly to "clean" fixtures easily hides the fact that setup is causing side effects. In most unit tests, the simplest approach remains **each test creates its own mocks** and checks strictly one scenario.

Do not use `reset(mock)` as a habit: it erases both stubbing and interaction info, making tests hard to read and prone to semantic errors. If you feel the need to reset repeatedly, reconsider splitting tests into independent scenarios.

## 11. From Negative Verification to Refactor-Resilient Tests

Among test doubles in unit testing, each type serves a different purpose:

- **Stub**: returns pre-arranged data, e.g., `isSettled("O-7")` returns `true`.
- **Mock**: records calls so `verify(...)` checks contract-level interactions.
- **Dummy**: merely fills in a dependency when it need not be used.
- **Fake**: a simplified implementation with intentional behavior or state.
- **Spy**: wraps an object with real behavior, so unstubbed calls can execute real code.

In the payment example, `when(gateway.isSettled(...)).thenReturn(...)` uses the mock as a **stub** on the status-checking method. `verify(gateway, never()).charge(...)` uses that same mock to check an **important interaction constraint**.

Not every test needs mock verification. If the class under test purely computes values, prefer assertions on the result. Only add `never()` or `verifyNoInteractions` when **not making an external call** has clear business, security, data, or performance significance.

### Choosing the Exact Negative Condition

```mermaid
flowchart TD
    A["Need to prove no external behavior?"] --> B{"Forbid all calls on dependency?"}
    B -- "Yes" --> C["verifyNoInteractions(mock)"]
    B -- "No" --> D{"Forbid one method / one argument type?"}
    D -- "Yes" --> E["verify(mock, never()).method(matchers)"]
    D -- "No" --> F["Prefer result assertions; revisit verification need"]
    E --> G["Check matcher scope is broad enough"]
    C --> H["Confirm mock was not called in fixture"]
```

A valid internal change like splitting `isSettled(...)` into two steps—reading cache and checking data—can break overly detailed verification tests. Conversely, unexpectedly calling `charge(...)` in the already-paid branch is an **invalid** change and must be caught by tests. Distinguishing these two kinds of changes is the goal of **just-enough interaction testing**.

## 12. Common Mistakes and How to Fix Them

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using `verifyNoInteractions(gateway)` when the service must read status | Test fails even though the service is right | Use `never().charge(...)`; verify status reading only when needed |
| Using `never().charge(eq("O-7"), anyLong())` to forbid all transactions | Misses charges for other orderIds | Use sufficiently broad matchers, e.g., `any()` and `anyLong()` |
| Using `verifyNoInteractions` to express "no other calls" | Confuses zero interactions with zero *unverified* interactions | If truly needed, use `verifyNoMoreInteractions` after valid verifications |
| Calling `verifyNoMoreInteractions` at the end of every test | Test becomes overly coupled to every implementation detail | Use only when no other interactions is part of the contract |
| Not asserting business outcome, only `never()` | Test can pass even if the service does nothing | Assert results and verify only external constraints needing protection |
| Using too narrow a matcher like `anyString()` when `null` must also be forbidden | Could miss calls with `null` | Choose scope-appropriate matchers; know the difference between `any()` and `anyString()` |
| Sharing mocks across multiple tests or calling mocks in setup | Call history makes negative verification confusing | Create per-test mocks, keep fixtures minimal |
| `verifyNoInteractions` on all dependency mocks | Forbids even valid unrelated audit/metrics | List only the exact mocks that must not be called |

## 13. Self-Check Knowledge Quiz

**Question 1.** `PaymentGateway` received one `isSettled("O-7")` call and no `charge(...)` calls. Which check passes?

**Answer:** `verify(gateway, never()).charge(any(), anyLong())` passes; `verifyNoInteractions(gateway)` fails because `isSettled` was called.

**Question 2.** Is `verify(gateway, times(0)).charge(eq("O-7"), anyLong())` the same as `verifyNoInteractions(gateway)`?

**Answer:** No. The first only forbids `charge` with orderId `O-7`, whereas the second forbids all calls on the gateway.

**Question 3.** After calling `isSettled`, you ran `verify(gateway).isSettled("O-7")`. Can `verifyNoInteractions(gateway)` pass thanks to the call already being verified?

**Answer:** No. `verify` does not clear interaction history. `verifyNoMoreInteractions` is the API that checks no unverified calls remain.

**Question 4.** An invalid-data validation branch must not call any method on the gateway. Which do you choose?

**Answer:** `verifyNoInteractions(gateway)`, placed after running the service and asserting the input-rejection outcome.

**Question 5.** Why can `never().charge(eq("O-7"), anyLong())` miss a charging bug?

**Answer:** It does not forbid `charge("O-8", ...)`. If the requirement is not to charge any order, use sufficiently broad matchers on all parameters.

**Question 6.** When is using `verifyNoMoreInteractions` reasonable?

**Answer:** When a scenario's contract genuinely permits only a defined set of interactions and **all other interactions are forbidden**. Do not use it by default just to make tests tighter.

**Remember:** `verify(mock, never()).method(...)` states **"there is no call matching this method and these arguments"**; `verifyNoInteractions(mock)` states **"this mock received no interactions at all"**. `verifyNoMoreInteractions(mock)` instead states **"no unverified interactions remain"**. Choose the right negative scope according to the business contract, use broad enough matchers when needed, and prefer assertions on observable outcomes to keep Mockito unit tests stable after refactoring.
