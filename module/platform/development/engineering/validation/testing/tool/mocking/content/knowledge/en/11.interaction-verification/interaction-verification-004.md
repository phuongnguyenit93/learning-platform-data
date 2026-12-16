# verifyNoMoreInteractions and Unverified Interactions

> **Chapter:** Interaction Verification. **Module:** `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`. This lesson dives into `Mockito.verifyNoMoreInteractions(...)`: what counts as an unverified interaction, when confirming "no other calls" has business value, and when overly tight checking makes Java unit tests brittle during refactoring. This knowledge connects to using mocks, stubs, fakes, spies, stubbing, argument matchers, `verify`, and `ArgumentCaptor`.

## 1. Distinguishing Two Ideas: "Called Correctly" vs. "No Other Calls"

Suppose a service must publish an event after reserving inventory successfully. A test might want to protect two things:

1. **Required interaction:** the system must publish a `ReservationCreated` event containing the right order ID and SKU.
2. **Interaction limit:** the system must not publish **any additional events** to the same publisher during this run.

With a Mockito mock, the first check can be written:

```java
verify(events).publish(expectedEvent);
```

The second check can be written **right after verifying the required interaction**:

```java
verifyNoMoreInteractions(events);
```

`verifyNoMoreInteractions(events)` requires that **no invocations remain that have not been marked as verified** on the mock `events`. It does not simply ask "was the mock called?", nor does it by itself assert that all business-valid calls occurred. It compares the call history recorded by Mockito against the calls that have been verified.

**Key takeaway:** only add `verifyNoMoreInteractions` if producing **an extra call** would violate a requirement. Do not put it at the end of every test just to "test more thoroughly."

## 2. When Is a Call Considered "Unverified"?

Mockito records calls on a mock, including method, arguments, and occurrence count. After the test executes:

```java
verify(events).publish(expectedEvent);
```

the call matching that expectation is marked as verified. If the mock received another call that the test has not verified yet, `verifyNoMoreInteractions(events)` detects it.

Example call histories, assuming `events` has a single `publish` method:

| History of mock `events` | Verified statements | Outcome of `verifyNoMoreInteractions(events)` |
| --- | --- | --- |
| No calls | Nothing verified | **Pass**: no unverified calls. |
| One `publish(expected)` | `verify(events).publish(expected)` | **Pass**: the call has been verified. |
| One `publish(expected)` | No `verify` | **Fail**: a call exists and has not been verified. |
| `publish(expected)` then `publish(other)` | Only `verify(events).publish(expected)` | **Fail**: `publish(other)` remains unverified. |
| `publish(expected)` then `publish(expected)` | `verify(events).publish(expected)` (defaults to once) | `verify` already **failed** because it was called twice; it does not even reach `verifyNoMoreInteractions`. |
| `publish(expected)` then `publish(other)` | Verify each call precisely | **Pass** if both are verified successfully, even with two actual calls. |

This table describes scenarios **without automatic verified-marking for stubbed invocations**; under `STRICT_STUBS` mode there is an important exception analyzed in section 7.

Distinctions to avoid confusing:

- `verify(mock).method(...)` verifies a **specific expectation**; the default count is `times(1)`.
- `verifyNoMoreInteractions(mock)` looks for **unverified calls** on the passed mock.
- `verifyNoInteractions(mock)` requires **no calls ever occurred** on the mock (even previously verified calls).

## 3. Java Example: Real SUT and Two Collaborators

Using Java 17 or later. We build `ReservationService` to handle reservation requests:

- Call the inventory gateway `InventoryGateway.reserve` to reserve a quantity of SKU.
- If it fails, return `false` and **publish no event**.
- If it succeeds, create `ReservationCreated`, publish strictly one event, and return `true`.

Put the code in `src/main/java/training/mockverification/ReservationService.java`. The `record` and interface declarations are package-private in the same file to keep the example concise.

```java
package training.mockverification;

import java.util.Objects;

record ReservationRequest(String orderId, String sku, int quantity) {
    ReservationRequest {
        if (orderId == null || orderId.isBlank()
                || sku == null || sku.isBlank() || quantity <= 0) {
            throw new IllegalArgumentException("Invalid reservation");
        }
    }
}

record ReservationCreated(String orderId, String sku, int quantity) {}

interface InventoryGateway {
    boolean reserve(String sku, int quantity);
}

interface ReservationEventPublisher {
    void publish(ReservationCreated event);
}

public final class ReservationService {
    private final InventoryGateway inventory;
    private final ReservationEventPublisher events;

    public ReservationService(
            InventoryGateway inventory,
            ReservationEventPublisher events
    ) {
        this.inventory = Objects.requireNonNull(inventory, "inventory");
        this.events = Objects.requireNonNull(events, "events");
    }

    public boolean reserve(ReservationRequest request) {
        Objects.requireNonNull(request, "request");

        boolean reserved = inventory.reserve(request.sku(), request.quantity());
        if (!reserved) {
            return false;
        }

        events.publish(new ReservationCreated(
                request.orderId(), request.sku(), request.quantity()
        ));
        return true;
    }
}
```

Here the **SUT** is the real `ReservationService`. `InventoryGateway` and `ReservationEventPublisher` are collaborators replaced by mocks. The test needs no real database, event bus, or HTTP system.

To test the correctness of the inventory adapter or publish adapter independently, separate tests at the appropriate level are needed. Service unit tests only assume the interface contracts and verify how the service behaves.

## 4. JUnit Jupiter Unit Test: Using verifyNoMoreInteractions Purposefully

File `src/test/java/training/mockverification/ReservationServiceTest.java`:

```java
package training.mockverification;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.verifyNoMoreInteractions;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class ReservationServiceTest {
    @Mock
    InventoryGateway inventory;

    @Mock
    ReservationEventPublisher events;

    @Test
    void successfulReservationPublishesOnlyOneMatchingEvent() {
        // Arrange: only simulate the inventory gateway response.
        ReservationRequest request =
                new ReservationRequest("ORD-1", "SKU-1", 2);
        when(inventory.reserve("SKU-1", 2)).thenReturn(true);
        ReservationService sut = new ReservationService(inventory, events);

        // Act: run the real SUT code.
        boolean result = sut.reserve(request);

        // Assert: behavior and business side effect.
        assertTrue(result);
        ReservationCreated expected =
                new ReservationCreated("ORD-1", "SKU-1", 2);
        verify(events).publish(expected);

        // Problem requirement: publish no other events.
        verifyNoMoreInteractions(events);
    }

    @Test
    void failedReservationPublishesNoEvent() {
        ReservationRequest request =
                new ReservationRequest("ORD-2", "SKU-2", 3);
        when(inventory.reserve("SKU-2", 3)).thenReturn(false);
        ReservationService sut = new ReservationService(inventory, events);

        assertFalse(sut.reserve(request));

        // Publisher must not be called at all in the failure branch.
        verifyNoInteractions(events);
    }

    @Test
    void nullRequestTouchesNoCollaborator() {
        ReservationService sut = new ReservationService(inventory, events);

        assertThrows(NullPointerException.class, () -> sut.reserve(null));
        verifyNoInteractions(inventory, events);
    }
}
```

**Why use a different API in each case?**

- **Success test:** `verify(events).publish(expected)` ensures one right event was published. `verifyNoMoreInteractions(events)` emphasizes the requirement that no other events occur. With an interface having only `publish`, this acts as an extra check against events with different payloads.
- **Failed reservation test:** the contract is *the publisher must not be called at all*, so `verifyNoInteractions(events)` expresses it better. There is no reason to verify non-occurrence per event type.
- **Null request test:** because the service rejects before calling dependencies, `verifyNoInteractions(inventory, events)` protects meaningful validation ordering. The test does not inspect internal processing steps.

Note that in the success test, we do **not** add `verifyNoMoreInteractions(inventory)` to forbid any additional calls to inventory, because the example requirement does not specify how many extra inventory-check exchanges are permitted. If the true requirement is "may reserve only once" to prevent duplicate reservation transactions, write the assertion/verification corresponding to that rule.

### When Is `verify` Alone Enough?

If the requirement only states "on success there is one `ReservationCreated` event with the right content," the Then step can usually end right after:

```java
verify(events).publish(expected);
```

`verifyNoMoreInteractions(events)` makes the test stricter: **any other interaction with the `events` mock** is treated as a violation. This is a strong constraint and needs a business reason.

## 5. How an Unverified Call Causes a Test to Fail

This is an **intentionally failing** example used to understand how Mockito tracks invocations. **Do not put this snippet as-is into a regular test suite expecting green.**

```java
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verifyNoMoreInteractions;

InventoryGateway inventory = mock(InventoryGateway.class);
ReservationEventPublisher events = mock(ReservationEventPublisher.class);
ReservationService sut = new ReservationService(inventory, events);

ReservationRequest request =
        new ReservationRequest("ORD-3", "SKU-3", 1);

// Unstubbed: mock boolean default is false.
boolean result = sut.reserve(request);

// inventory.reserve(...) WAS called, but HAS NOT been verified.
verifyNoMoreInteractions(inventory); // FAIL: NoInteractionsWanted
```

How to fix it **if the contract truly requires verifying the reserve call**:

```java
verify(inventory).reserve("SKU-3", 1);
verifyNoMoreInteractions(inventory); // PASS when there are no other calls.
```

Points to understand:

1. `verifyNoMoreInteractions` does not automatically mark calls as valid. It only looks for calls **without verification**.
2. `verify(inventory).reserve("SKU-3", 1)` verifies the behavior occurred and marks the matching call.
3. `verifyNoMoreInteractions(inventory)` then passes because no unverified invocations remain.
4. `verifyNoInteractions(inventory)` still **fails**, even after `verify` succeeded, because the mock was actually called.
5. When no calls have occurred yet, `verifyNoMoreInteractions(inventory)` can **pass without proving the SUT did anything**. Thus it does not replace `verify` or result assertions.

The Mockito error is typically `NoInteractionsWanted`, with details about the unwanted call. Inspect the actual call in the stack trace and distinguish **interactions worth forbidding** from **implementation details that need not be pinned down**.

## 6. How verifyNoMoreInteractions Differs from verifyNoInteractions, never, and only

| API | What it asserts | Scope / note |
| --- | --- | --- |
| `verify(mock).method(args)` | Exactly one call matching method/arguments (defaults to `times(1)`) | Does not forbid a different kind of call on the same mock. |
| `verify(mock, times(n)).method(args)` | Exactly `n` matching calls | Checks only the chosen method and arguments. |
| `verify(mock, never()).method(args)` | No **specifically matching** call | Other calls to the same mock can still exist. |
| `verifyNoInteractions(mock)` | Mock **received no calls at all** | Verified calls are still real calls and will fail the check. |
| `verifyNoMoreInteractions(mock)` | No **unverified** calls remain | Allows verified interactions; some strictness modes also auto-mark stubbed invocations. |
| `verify(mock, only()).method(args)` | Exactly one matching call and no other calls on **that mock** | Equivalent in intent to verifying the method followed by `verifyNoMoreInteractions` for that same mock in many situations. |

**Example of not calling the publisher on failure:**

```java
verifyNoInteractions(events);
```

If the business only forbids the success event, while allowing other error events, the stricter check above might miss the mark. You may only need:

```java
import static org.mockito.Mockito.never;

verify(events, never()).publish(expectedSuccessEvent);
```

This assumes `expectedSuccessEvent` is an event object created in the test. However, if `ReservationEventPublisher` only has `publish(ReservationCreated)`, every other event shares the same type; to forbid any success event regardless of content, consider `never().publish(any(ReservationCreated.class))` with a suitable matcher.

**Do not replace `verifyNoInteractions(events)` with `verifyNoMoreInteractions(events)` when expecting zero calls:** the latter can still pass if the test already verified one call to `events`.

## 7. Important Nuance: STRICT_STUBS and Stubbed Calls

Mockito has the concept of **strictness**, including `STRICT_STUBS`. When using `MockitoExtension` in JUnit Jupiter (with the extension's common strictness setting), strict stubbing helps detect unused stubs and certain cases of calls not matching stubs.

A notable property: in `STRICT_STUBS` mode, **actual invocations matching a stubbing are automatically considered verified for the purpose of `verifyNoMoreInteractions`**. Therefore, the following example can pass under `STRICT_STUBS` without an explicit `verify(inventory).reserve(...)`:

```java
@ExtendWith(MockitoExtension.class)
class StrictStubsExample {
    @Mock InventoryGateway inventory;

    @Test
    void stubUsageCountsAsVerifiedInStrictStubs() {
        when(inventory.reserve("SKU-1", 2)).thenReturn(true);

        boolean reserved = inventory.reserve("SKU-1", 2);

        assertTrue(reserved);
        // Under STRICT_STUBS: the invocation using the stub is already counted as verified.
        verifyNoMoreInteractions(inventory);
    }
}
```

The illustrative snippet is in the same package as `InventoryGateway`, with JUnit/Mockito imports similar to section 4. To specify the mode explicitly rather than relying on the extension's current default, you can declare:

```java
@MockitoSettings(strictness = Strictness.STRICT_STUBS)
```

with `org.mockito.junit.jupiter.MockitoSettings` and `org.mockito.quality.Strictness`, alongside `@ExtendWith(MockitoExtension.class)`.

**Why is it important to know this exception?**

- Do not conclude a mock "was never called" just because `verifyNoMoreInteractions` passed.
- A stubbed call **may no longer be treated as unverified** under strict stubs.
- `verifyNoInteractions` remains the right check if the contract requires the mock strictly never be called.
- If calling `inventory.reserve(...)` is an **important business requirement**, an explicit `verify(inventory).reserve(...)` can still make the test easier to read even though Mockito auto-verifies it technically.

An unstubbed scenario as in section 5 helps make the "unverified" mechanism visible without this exception getting in the way. Do not simply memorize that "verifyNoMoreInteractions always fails if you forget to verify a call"—that conclusion is inaccurate across all modes.

## 8. ignoreStubs: Intentionally Excluding Stubbed Calls from Remaining Checks

Mockito provides `ignoreStubs(mock...)` to mark invocations matching stubbing as already verified, typically combined with `verifyNoMoreInteractions`:

```java
import static org.mockito.Mockito.ignoreStubs;
import static org.mockito.Mockito.verifyNoMoreInteractions;

verifyNoMoreInteractions(ignoreStubs(inventory, events));
```

This is useful in **certain legacy tests** that need to focus on unstubbed interactions. It is not the default choice:

- It can make the test **skip a stubbed call** even when that call is what the test needs to protect.
- If already using `STRICT_STUBS`, many stubbed calls are already auto-verified for `verifyNoMoreInteractions`; adding `ignoreStubs` is usually unnecessary.
- `ignoreStubs` does not guarantee that stubbing happened as business-intended. It only changes how Mockito treats stubbed calls when inspecting interactions.

Simple example when wanting to test the output contract without combining special APIs:

```java
when(inventory.reserve("SKU-1", 2)).thenReturn(true);
assertTrue(sut.reserve(new ReservationRequest("ORD-1", "SKU-1", 2)));
```

If you need to protect event publishing, `verify(events).publish(expected)` is more direct. Do not use `ignoreStubs` to silence every "unverified" error without understanding the nature of the call.

## 9. When Does verifyNoMoreInteractions Make Tests Brittle?

A test requiring only "order is reserved successfully and the right event is published" can be over-constrained as follows:

```java
verify(inventory).reserve("SKU-1", 2);
verify(events).publish(new ReservationCreated("ORD-1", "SKU-1", 2));

verifyNoMoreInteractions(inventory, events);
```

If later production code adds a call to **read stock count** for telemetry or algorithm optimization, the reservation outcome and event remain right, yet the test fails because an extra interaction on `inventory` has not been verified. The test is then protecting the **internal calling sequence**, not just business behavior.

Meanwhile, there are extra interactions that are genuinely dangerous:

- **Sending two payment transfer commands:** risks double-charging.
- **Publishing two order events:** downstream may double-process or send duplicate notifications.
- **Sending an email after a failed transaction:** incorrect notification to the user.
- **Writing inventory after business rollback:** data can become inconsistent.

In these scenarios, verifying the count or absence of extra interactions is reasonable. You can use `verify(publisher, times(1)).publish(expected)`, `verifyNoInteractions(...)`, or `verifyNoMoreInteractions(publisher)` depending on the contract.

### How to Decide

Before adding `verifyNoMoreInteractions(mock)`, ask yourself:

1. If the SUT calls **another method** on the mock, is a business requirement violated?
2. If the SUT calls the same method again with different arguments, should the test treat that as an error?
3. If I only change the implementation while keeping the output and important side effects unchanged, do I want the test to keep passing?
4. Is there a narrower verification that expresses the requirement accurately, such as `never()`, `times(1)`, or value assertions?
5. Could stubbed invocations be auto-verified due to strictness?

**Principle:** use the **narrowest verification that still protects the required behavior**.

## 10. Using Matchers, ArgumentCaptor, and Ordering at the Right Level

`verifyNoMoreInteractions` does not replace argument matching. When data passed to a collaborator matters, check exact content:

```java
ReservationCreated expected =
        new ReservationCreated("ORD-1", "SKU-1", 2);
verify(events).publish(expected);
```

Because `ReservationCreated` is a `record`, Java gives value-based `equals`, so direct verification usually suffices. If you need to inspect a complex object created by the SUT where comparing the whole object is awkward, use `ArgumentCaptor`:

```java
import org.mockito.ArgumentCaptor;

ArgumentCaptor<ReservationCreated> captor =
        ArgumentCaptor.forClass(ReservationCreated.class);
verify(events).publish(captor.capture());

ReservationCreated actual = captor.getValue();
assertEquals("ORD-1", actual.orderId());
assertEquals("SKU-1", actual.sku());
```

The snippet uses JUnit Jupiter assertions; it assumes `sut.reserve(...)` was called and succeeded. If only checking exact full record data, `verify(events).publish(expected)` is shorter.

Matchers like `eq("SKU-1")`, `anyInt()`, and `argThat(...)` help verify argument conditions. **Do not use overly broad `any()`** when the contract specifies sending the exact ID, SKU, or quantity.

### Do Not Infer Ordering from verifyNoMoreInteractions

`verifyNoMoreInteractions` **does not check ordering** between calls. If a business rule truly requires "reserve inventory first, then publish event," use `InOrder` when needed:

```java
import static org.mockito.Mockito.inOrder;

InOrder inOrder = inOrder(inventory, events);
inOrder.verify(inventory).reserve("SKU-1", 2);
inOrder.verify(events).publish(
        new ReservationCreated("ORD-1", "SKU-1", 2)
);
// Add only when the contract also forbids any other interaction:
// inOrder.verifyNoMoreInteractions();
```

`InOrder` and `verifyNoMoreInteractions` are two different dimensions: **ordering** and **remaining unverified calls**. Enforcing order for independent operations also makes tests hard to maintain; only check ordering when changing the order truly breaks business logic.

## 11. Common Mistakes When Using verifyNoMoreInteractions

| Symptom | Cause to consider | How to handle |
| --- | --- | --- |
| `NoInteractionsWanted` after `verifyNoMoreInteractions` | There is an unverified invocation on the mock | Read the actual call, decide whether it violates the contract or is merely an implementation detail. |
| `verifyNoMoreInteractions` passes even though the mock was called | The call was previously verified or counted as verified under `STRICT_STUBS` | Do not use this API to assert the mock was never called; use `verifyNoInteractions` when needed. |
| Test passes even though SUT never called expected method | Only `verifyNoMoreInteractions`, no mandatory `verify` or assertion | Add a specific positive expectation or assert real results. |
| Test fails after a valid refactor | Pinned down every internal interaction not belonging to the contract | Remove the overly broad "no more calls" check, keep essential verifications. |
| `TooManyActualInvocations` on `verify(mock).method(...)` | Matching call occurred more than once (verify defaults to `times(1)`) | Check whether repeated calling is a bug, then choose the right verification mode. |
| `WantedButNotInvoked` on `verify(mock).method(...)` | SUT did not call that mock/arguments or test verified the wrong mock | Check results, contract, and actual arguments; do not add `verifyNoMoreInteractions` as a fix. |
| Interaction occurred during setup | `@BeforeEach` or test helper called the mock before the Act step | Avoid using mocks for unrelated work in setup; build fresh fixtures per test. |
| Test overly complicated due to spy | Spy can execute real methods and record unwanted calls | Consider stubbing/mocking interfaces; understand side effects before using spies. |
| Calling `verifyNoMoreInteractions` on the real SUT | SUT is not a Mockito mock | Verify collaborators or assert outputs; do not verify the SUT as a mock. |
| Using `ignoreStubs` makes test green for unclear reasons | Excluded stubbed invocations from the verification step | Use only intentionally; re-check critical behavior via assertions/verify. |

If a test repeatedly needs `reset(mock)` or `clearInvocations(mock)` to "wipe history" before checking, first review how fixtures are built. Independent tests should normally create fresh mocks in each test rather than sharing mutable mocks across the suite. `reset` also clears stubbing configuration; `clearInvocations` preserves stubbing while clearing call history. Both tools have valid uses, but should not substitute for separating test scenarios.

## 12. Self-Check Practice

### Exercise A — Reading History and Predicting Outcomes

Given mock `events` received two calls:

```java
events.publish(new ReservationCreated("ORD-1", "SKU-1", 2));
events.publish(new ReservationCreated("ORD-2", "SKU-2", 1));
```

Assume these are **actual calls to the mock in a test**, not production code. Then:

```java
verify(events).publish(new ReservationCreated("ORD-1", "SKU-1", 2));
verifyNoMoreInteractions(events);
```

Predict whether the test passes, and explain **which call remains unverified**. Fix it by verifying the second call **if it belongs to the contract**; if it is not permitted, keep the test as-is to catch production bugs.

### Exercise B — Comparing Three APIs

The SUT calls `inventory.reserve("SKU-1", 2)` once. Predict the results of:

1. `verifyNoInteractions(inventory)`.
2. `verifyNoMoreInteractions(inventory)` before any verification, with an **unstubbed** call.
3. `verify(inventory).reserve("SKU-1", 2)` then `verifyNoMoreInteractions(inventory)`.

Then repeat (2) with a **stub-matching** call under `STRICT_STUBS` mode and explain why the result can differ.

### Exercise C — Writing the Failure-Branch Test

With `ReservationService` in section 3, write a test:

- Have `inventory.reserve(...)` return `false`.
- `assertFalse` the SUT result.
- `verifyNoInteractions(events)`.

Explain why this is a requirement **not to send events**, rather than merely a requirement of "no remaining unverified calls."

### Exercise D — Identifying Over-Verification

A test allows adding a balance-read call during processing, as long as the outcome does not change. The test currently has:

```java
verify(inventory).reserve("SKU-1", 2);
verifyNoMoreInteractions(inventory);
```

Modify the test to protect the **outcome** and **essential side effects** instead of forbidding all extra calls. If this boundary truly needs strictly one reservation command, keep `verify(inventory, times(1)).reserve(...)` and explain why.

### Exercise E — When to Use InOrder?

The system only permits publishing the event **after** inventory confirms the reservation. Write a test with `InOrder` checking both calls in the right sequence. Add `inOrder.verifyNoMoreInteractions()` only if the specification also states no other interactions may occur across the tracked list of mocks.

## 13. Checklist Before Calling verifyNoMoreInteractions

- [ ] I understand this API checks for **unverified interactions**, not asserting the mock was never called.
- [ ] I have asserted real results or verified required interactions before checking the remainder.
- [ ] An additional call to the checked mock would genuinely violate the contract.
- [ ] I pass only the mocks whose interactions need limiting, not all `@Mock` fields by default.
- [ ] When "must not be called" is required, I use `verifyNoInteractions` instead of `verifyNoMoreInteractions`.
- [ ] I understand that under `STRICT_STUBS`, stub-matching invocations may already be auto-verified.
- [ ] I do not use `ignoreStubs` to mask differences between protected behavior and implementation details.
- [ ] If invocation count is a requirement, I express it with `times(n)`/`never()`/`only()` where appropriate.
- [ ] I only check ordering with `InOrder` when ordering has business significance.
- [ ] The test remains readable and can survive a contract-preserving refactor.

**Conclusion:** `verifyNoMoreInteractions(...)` is a tool to **check remaining unverified interactions**. It is useful when the business requirement itself forbids additional calls to a collaborator, yet easily couples tests to implementation details if used indiscriminately. Combine outcome assertions with genuinely important `verify` calls; clearly distinguish `verifyNoInteractions`, `never`, and `STRICT_STUBS` exceptions. Verifying interactions just enough helps tests catch wrong behavior without breaking on valid refactors.
