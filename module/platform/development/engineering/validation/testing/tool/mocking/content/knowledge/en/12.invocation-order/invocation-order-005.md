# Verifying No Further Interactions Within an Order Scope

> **Chapter:** Invocation Order. **Module:** `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`. This lesson guides you through using Mockito's `InOrder.verifyNoMoreInteractions()` to confirm that **after an ordered interaction sequence has been verified, no further calls follow** on the mocks within the `InOrder` scope. It clarifies the difference from global `Mockito.verifyNoMoreInteractions(...)`, how to select which mocks to track, and how to avoid locking tests to implementation details outside the contract.

## 1. Why verify what comes after an interaction sequence?

Some business processes have an execution order with clear significance. For example, when processing a payment:

1. Check whether the transaction is approved.
2. Call the payment gateway to capture funds.
3. Publish a receipt to the notification system.

If the receipt is published **before** the payment gateway succeeds, the system may send a false notification. If after publishing the receipt the service continues calling the payment gateway again or emits another receipt, downstream systems may process duplicates.

In unit tests, `InOrder` lets you verify a sequence of calls in order. The `inOrder.verifyNoMoreInteractions()` method adds a condition at the end of that sequence: **no further interactions occurred within the tracked order scope**.

Distinguish two questions:

- **Was the order right?** Use `inOrder.verify(mock).method(...)` for steps with mandatory ordering.
- **Were there any further interactions after the last verified step?** Use `inOrder.verifyNoMoreInteractions()` if the contract forbids subsequent interactions.

This method does not replace `inOrder.verify(...)` calls. Calling only `inOrder.verifyNoMoreInteractions()` without verifying the mandatory steps does not prove the desired business sequence.

## 2. Basic syntax

Create an `InOrder` object from the mocks to track:

```java
import org.mockito.InOrder;

import static org.mockito.Mockito.inOrder;

InOrder order = inOrder(firstMock, secondMock);

order.verify(firstMock).start();
order.verify(secondMock).continueWork();

// No further interactions after the last verified call.
order.verifyNoMoreInteractions();
```

How to read this:

- `inOrder(firstMock, secondMock)` creates an order verifier for exactly these two mocks.
- `order.verify(firstMock).start()` requires the `start()` call to appear at the appropriate position in the interaction history.
- `order.verify(secondMock).continueWork()` requires the next verified call to occur after `start()`.
- `order.verifyNoMoreInteractions()` confirms there are no unacknowledged subsequent calls after the endpoint of the verified sequence within `InOrder`'s scope.

**Scope is critical:** `InOrder` tracks only the mocks passed into `inOrder(...)`. If another mock is not in that list, calls to that mock are outside this check.

## 3. Crucial difference from Mockito.verifyNoMoreInteractions(...)

Two APIs have very similar names but **different verification scopes**.

| API | How it checks | Appropriate when |
| --- | --- | --- |
| `order.verifyNoMoreInteractions()` | Checks that no further interactions remain in the order context after the last verified call | You need to confirm an ordered sequence ended and produced no trailing interactions afterward. |
| `Mockito.verifyNoMoreInteractions(mock...)` | Checks that no unverified invocations remain across the entire history of the passed mocks | You need to ensure every interaction on those mocks has been verified, including calls appearing before the sequence of interest. |
| `Mockito.verifyNoInteractions(mock...)` | Checks that the mocks never received any interaction at all | The contract strictly forbids calling the collaborator. |
| `verify(mock, never()).method(...)` | Checks that a specific method was not called | Only a specific call is forbidden; other methods may still be valid. |

The following example illustrates the exact difference designed into `InOrder.verifyNoMoreInteractions()`:

```java
interface Trace {
    void foo();
    void bar();
    void baz();
}

Trace trace = mock(Trace.class);

// Actual history:
trace.foo(); // First call
trace.bar(); // Second call
trace.baz(); // Third call

InOrder order = inOrder(trace);
order.verify(trace).bar();
order.verify(trace).baz();

// PASS: there are no interactions after baz().
order.verifyNoMoreInteractions();
```

In this example, `foo()` happened **before** where the verified sequence starts. `InOrder` allows skipping interactions outside the sequence to protect; after verifying `bar()` then `baz()`, there are no subsequent calls, so `order.verifyNoMoreInteractions()` passes.

If replaced with the global check:

```java
// FAIL on the history above: foo() is still an unverified interaction.
org.mockito.Mockito.verifyNoMoreInteractions(trace);
```

The global check detects `foo()` as unverified even though it occurred before `bar()` and `baz()`. That is the core difference: **`InOrder` checks what follows in order; the global API checks the entire unverified history.**

### Illustrative timeline

```text
Actual invocation history:
foo() --------> bar() --------> baz()
  |               |               |
  |               +-- verify -----+
  |                               |
  +-- may be skipped              +-- last verified point

order.verifyNoMoreInteractions()
  -> PASS if no further calls follow baz()

Mockito.verifyNoMoreInteractions(trace)
  -> FAIL if foo() has not been verified
```

Do not interpret `order.verifyNoMoreInteractions()` as "every call from the start of history has been verified." It only closes out what follows the sequence in the `InOrder` context.

## 4. Business example: verifying a payment processing sequence

We build a `PaymentService` with three collaborators:

- `RiskPolicy` decides whether the transaction is approved.
- `PaymentGateway` performs the charge.
- `ReceiptPublisher` publishes a receipt after charging succeeds.

Place the Java 17 code in `src/main/java/training/invocationorder/PaymentService.java`. Package-private records and interfaces are placed in the same file to keep the example concise; in real projects they can be separated into their own files.

```java
package training.invocationorder;

import java.util.Objects;

record PaymentRequest(String paymentId, long amountInCents) {
    PaymentRequest {
        if (paymentId == null || paymentId.isBlank() || amountInCents <= 0) {
            throw new IllegalArgumentException("Invalid payment request");
        }
    }
}

record PaymentReceipt(String paymentId, String transactionId) {}

interface RiskPolicy {
    boolean approve(PaymentRequest request);
}

interface PaymentGateway {
    String charge(PaymentRequest request);
}

interface ReceiptPublisher {
    void publish(PaymentReceipt receipt);
}

public final class PaymentService {
    private final RiskPolicy riskPolicy;
    private final PaymentGateway gateway;
    private final ReceiptPublisher publisher;

    public PaymentService(
            RiskPolicy riskPolicy,
            PaymentGateway gateway,
            ReceiptPublisher publisher
    ) {
        this.riskPolicy = Objects.requireNonNull(riskPolicy);
        this.gateway = Objects.requireNonNull(gateway);
        this.publisher = Objects.requireNonNull(publisher);
    }

    public PaymentReceipt pay(PaymentRequest request) {
        Objects.requireNonNull(request, "request");

        if (!riskPolicy.approve(request)) {
            throw new IllegalStateException("Payment was rejected");
        }

        String transactionId = gateway.charge(request);
        PaymentReceipt receipt =
                new PaymentReceipt(request.paymentId(), transactionId);
        publisher.publish(receipt);
        return receipt;
    }
}
```

Service contract in the example:

- Must check risk before calling the gateway.
- Only publish the receipt after the gateway returns a transaction ID.
- On success, publish the exact receipt built from the request and transaction ID.
- No subsequent calls to the tracked collaborators after publishing the receipt.

The **SUT** is the real `PaymentService`. The three interfaces are dependencies mocked in unit tests. Tests make no HTTP calls, execute no real payments, and emit no events to external systems.

## 5. JUnit Jupiter unit test with InOrder.verifyNoMoreInteractions()

Create `src/test/java/training/invocationorder/PaymentServiceTest.java`:

```java
package training.invocationorder;

import org.junit.jupiter.api.Test;
import org.mockito.InOrder;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.inOrder;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

class PaymentServiceTest {

    @Test
    void succeedsInExpectedOrderAndEndsAfterPublishingReceipt() {
        // Given
        RiskPolicy riskPolicy = mock(RiskPolicy.class);
        PaymentGateway gateway = mock(PaymentGateway.class);
        ReceiptPublisher publisher = mock(ReceiptPublisher.class);

        PaymentRequest request = new PaymentRequest("PAY-7", 250_000);
        when(riskPolicy.approve(request)).thenReturn(true);
        when(gateway.charge(request)).thenReturn("TX-700");

        PaymentService sut =
                new PaymentService(riskPolicy, gateway, publisher);

        // When
        PaymentReceipt actual = sut.pay(request);

        // Then: business result must be correct.
        PaymentReceipt expected = new PaymentReceipt("PAY-7", "TX-700");
        assertEquals(expected, actual);

        // Verify order across collaborators.
        InOrder order = inOrder(riskPolicy, gateway, publisher);
        order.verify(riskPolicy).approve(request);
        order.verify(gateway).charge(request);
        order.verify(publisher).publish(expected);

        // No further interactions within the order scope.
        order.verifyNoMoreInteractions();
    }

    @Test
    void doesNotCallGatewayOrPublisherWhenRiskRejects() {
        RiskPolicy riskPolicy = mock(RiskPolicy.class);
        PaymentGateway gateway = mock(PaymentGateway.class);
        ReceiptPublisher publisher = mock(ReceiptPublisher.class);

        PaymentRequest request = new PaymentRequest("PAY-8", 100_000);
        when(riskPolicy.approve(request)).thenReturn(false);
        PaymentService sut =
                new PaymentService(riskPolicy, gateway, publisher);

        assertThrows(IllegalStateException.class, () -> sut.pay(request));

        InOrder order = inOrder(riskPolicy, gateway, publisher);
        order.verify(riskPolicy).approve(request);

        // These two dependencies must not be called in the rejected branch.
        verifyNoInteractions(gateway, publisher);

        // No calls after the risk check in this sequence.
        order.verifyNoMoreInteractions();
    }
}
```

The success test checks two kinds of behavior:

1. `assertEquals(expected, actual)` confirms the return value of the real service.
2. `order.verify(...)` confirms the order risk check → charge → publish. Afterward, `order.verifyNoMoreInteractions()` confirms there are no further calls within the scope of the three mocks.

The rejected test uses `verifyNoInteractions(gateway, publisher)` because the requirement is that **neither collaborator was ever called**. `order.verifyNoMoreInteractions()` closes the verified sequence on `riskPolicy` and the `InOrder` scope. These are two distinct assertions.

### Why didn't the test use global verifyNoMoreInteractions?

In the success test, if the goal is solely to protect the mandatory processing sequence and ensure no interactions follow `publish`, ordered verification expresses the requirement accurately. Global `Mockito.verifyNoMoreInteractions(riskPolicy, gateway, publisher)` additionally requires every prior interaction on all three mocks to be marked verified; that is stronger than the scope of "no further interactions afterward."

Choosing the API that matches the contract keeps the test stating exactly what needs protection.

## 6. What happens if there is a call after the final step?

Suppose after publishing the receipt, the service invokes another method on a mock included in `InOrder`. Then `order.verifyNoMoreInteractions()` must fail.

Standalone example with an interface:

```java
interface WorkflowTrace {
    void validate();
    void commit();
    void publish();
    void cleanup();
}

WorkflowTrace trace = mock(WorkflowTrace.class);

// Actual history:
trace.validate();
trace.commit();
trace.publish();
trace.cleanup();

InOrder order = inOrder(trace);
order.verify(trace).validate();
order.verify(trace).commit();
order.verify(trace).publish();

// FAIL: cleanup() happened after the last verified call.
order.verifyNoMoreInteractions();
```

Mockito will report a verification failure and point out the unexpected invocation in context. Read the invocation details to identify which method appeared after the endpoint.

If `cleanup()` is a valid step that belongs to the contract, verify it before closing the sequence:

```java
order.verify(trace).validate();
order.verify(trace).commit();
order.verify(trace).publish();
order.verify(trace).cleanup();
order.verifyNoMoreInteractions();
```

If `cleanup()` does not belong to the requirement under test and that mock does not need to be in the order scope, you can remove the mock from `inOrder(...)`. However, only narrow the scope when it matches the contract; never remove a mock from the list merely to make a test pass despite an erroneous interaction.

## 7. Calls before or between the sequence can be skipped

A useful property of `InOrder` is that **you do not have to verify every invocation in exact order from the start of history**. You can verify only the important interactions while preserving their relative order.

For example, history:

```text
A: prepare()
B: readMetrics()
C: charge()
D: publish()
```

If the requirement only protects "charge occurs before publish and no interactions follow publish", the test can skip `prepare()` and `readMetrics()` when they are not part of the contract to check:

```java
InOrder order = inOrder(gateway, publisher);
order.verify(gateway).charge(request);
order.verify(publisher).publish(expected);
order.verifyNoMoreInteractions();
```

Here only `gateway` and `publisher` belong to `InOrder`'s scope. Calls to `prepare()` or `readMetrics()` on another mock are not checked by this `order` object.

Irrelevant invocations before or between `verify` calls can be skipped under flexible order verification. Yet **after the last verified call**, a subsequent invocation on mocks in scope will cause `verifyNoMoreInteractions()` to fail.

Do not interpret this flexibility as "any call can be ignored." If a skipped call actually violates business rules, bring it into the contract and check it with an appropriate `verify`.

## 8. Choosing the right mocks in inOrder(...)

`InOrder` can only inspect mocks passed at initialization. For example:

```java
InOrder order = inOrder(riskPolicy, gateway, publisher);
```

Within this scope:

- Calls to `riskPolicy`, `gateway`, and `publisher` can be verified in order.
- Calls to `metrics` or `logger` outside the list will not be checked by `order.verifyNoMoreInteractions()`.
- If `metrics` also has an important ordering contract, add it to the list and verify its corresponding interaction.
- If you only want to check a small sequence, do not pass every mock in the test to `inOrder` out of habit.

Example with two independent groups:

```java
InOrder paymentOrder = inOrder(riskPolicy, gateway, publisher);
paymentOrder.verify(riskPolicy).approve(request);
paymentOrder.verify(gateway).charge(request);
paymentOrder.verify(publisher).publish(expected);
paymentOrder.verifyNoMoreInteractions();

// metrics is not in paymentOrder, so it is not checked here.
```

If you want to verify `metrics` separately, write a separate expectation aligned with its contract. Do not treat `InOrder` as a whole-application monitor.

## 9. Comparison with never(), times(), only(), and verifyNoInteractions()

| API | Question it answers | Example |
| --- | --- | --- |
| `inOrder.verifyNoMoreInteractions()` | After the verified sequence, are there any further interactions? | `order.verifyNoMoreInteractions()` |
| `verifyNoMoreInteractions(mock)` | Across the entire history, are there any unverified invocations? | `verifyNoMoreInteractions(gateway)` |
| `verifyNoInteractions(mock)` | Has the mock received any calls at all? | `verifyNoInteractions(publisher)` |
| `verify(mock, never()).method(...)` | Was a specific method called? | `verify(publisher, never()).publish(any())` |
| `verify(mock, times(n)).method(...)` | Exactly how many times was the method called? | `verify(gateway, times(1)).charge(request)` |
| `verify(mock, only()).method(...)` | Was this method the sole interaction on the mock? | `verify(publisher, only()).publish(expected)` |

If the contract only forbids calling a specific method, `never()` is usually clearer than checking all remaining interactions. If the requirement is never calling a collaborator from start to finish, `verifyNoInteractions` is more direct. If the requirement is ending a sequential chain with no subsequent steps, `InOrder.verifyNoMoreInteractions()` fits.

**Do not use these APIs interchangeably just because they contain "no more" or "never."** Each API answers a different question.

## 10. Strict stubbing, stubbed invocations, and ignoreStubs

A stubbed mock call that actually happens is still treated as an interaction in standard verification modes. For example:

```java
when(gateway.charge(request)).thenReturn("TX-700");
PaymentReceipt receipt = sut.pay(request);
```

Calling `gateway.charge(request)` both uses the stub to receive a result and records an invocation in the mock's history. If the test needs to verify it in the sequence, use `order.verify(gateway).charge(request)` as shown in section 5.

With `Strictness.STRICT_STUBS`, invocations matching stubbings are automatically marked verified for verification purposes, so they typically do not cause `verifyNoMoreInteractions` to fail. When using strict stubs, understand this behavior when reading results; do not conclude a mock was not called merely because the "no more" step passed.

Mockito also provides `ignoreStubs(mock...)` to mark stub-matched calls as already verified/excluded from remaining-interaction checks. It can also be used with `InOrder`:

```java
import static org.mockito.Mockito.ignoreStubs;
import static org.mockito.Mockito.inOrder;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

interface GatewayTrace {
    String region();
    void charge();
}

interface PublisherTrace {
    void publish();
}

GatewayTrace gateway = mock(GatewayTrace.class);
PublisherTrace publisher = mock(PublisherTrace.class);
when(gateway.region()).thenReturn("VN");

gateway.region(); // Stubbed call, intentionally not verified separately.
gateway.charge();
publisher.publish();

InOrder order = inOrder(ignoreStubs(gateway, publisher));
order.verify(gateway).charge();
order.verify(publisher).publish();
order.verifyNoMoreInteractions();
```

In this example, `region()` was stubbed and marked by `ignoreStubs` as not requiring separate verification. Therefore, the sequence verifies only `charge()` followed by `publish()`. If the `region()` call itself is a behavior that must be protected, do not pass that mock through `ignoreStubs`; verify the call in its proper order.

**Caution:** `ignoreStubs` mutates the verification state of the passed mocks. It can cause a test to skip an invocation you actually wanted to protect. In new tests, it is usually clearer to explicitly verify necessary business calls and use appropriate strict stubbing rather than adding `ignoreStubs` to silence failures.

If using `MockitoExtension`, strictness may be configured by the extension or `@MockitoSettings`. When verification results differ from expectations, check the strictness configuration of the Mockito version your project uses.

## 11. Do not turn order into an implementation detail

Order verification is only valuable when **order is part of the requirement**.

Examples of meaningful order:

- Checking permissions before writing data.
- Succeeding at payment capture before publishing a receipt.
- Committing a transaction before sending a "completed" notification.
- Validating a signature before processing an untrusted payload.

Examples of order that usually should not be locked:

- Writing a log and incrementing a metric when the two operations are independent and do not affect the outcome.
- Reading two unrelated configuration values.
- Calling a getter or pure transformer before/after a calculation when output is unchanged.
- Internal calls reordered during an optimization while the contract holds.

If a test verifies every invocation in a rigid chain, a valid refactor can break the test even though results and important side effects are unchanged. Put only meaningful steps into `InOrder`. `verifyNoMoreInteractions()` at the end of a sequence should reflect a real constraint, such as never calling the payment gateway again or emitting another notification after completion.

### Caution with asynchronous processing

If the SUT launches tasks on another thread, enqueues messages, or uses asynchronous callbacks, recorded invocation order can depend on when those tasks actually run. Do not use `InOrder` to assert an order that is not guaranteed by the contract.

When asynchronous order does matter, synchronize the test with an appropriate mechanism (e.g., future, latch, or condition-waiting utility) before verifying observed order. Do not use arbitrary `Thread.sleep(...)` calls to make tests "slow enough"; that commonly produces flaky tests.

## 12. Reading failures when verifyNoMoreInteractions in InOrder fails

When `order.verifyNoMoreInteractions()` fails, work through these steps in order:

1. **Read the invocation Mockito highlights:** which method, which mock, and which call site appeared after the last verified point?
2. **Check against the contract:** is that interaction forbidden, or is it a valid internal step that does not belong in the sequence?
3. **Check `inOrder(...)` scope:** does that mock genuinely belong in the tracked list?
4. **Check the verify sequence:** were all mandatory steps verified in the right order? Did you accidentally omit an important final step?
5. **Choose the right fix:** fix production code if an invalid call occurred; add `verify` if the step belongs to the contract; or narrow the sequence if the test locked down an unimportant detail.

Common signs:

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| `VerificationInOrderFailure` at `order.verifyNoMoreInteractions()` | A subsequent call occurred on an in-scope mock after the last verified invocation | Check whether that call violates the contract or needs an added verification step. |
| Global `verifyNoMoreInteractions(mock)` fails while the `InOrder` variant passes | An unverified interaction exists before the end of the verified sequence | This may be the intended scope difference; decide whether full-history verification is needed. |
| `order.verify(mock).method()` cannot find the invocation | Mock was not called, arguments mismatched, or call appeared out of order | Review stub data, arguments, and SUT execution flow. |
| Test fails intermittently in async flows | Invocation history varies by thread scheduling | Synchronize completion points and verify only guaranteed ordering. |
| Test fails after refactoring despite correct output | Verified sequence includes non-contract steps | Remove excess ordering checks; retain necessary business milestones. |
| Stubbed step makes the "no more" result unexpected | Strict stubbing or `ignoreStubs` marked the invocation verified | Check strictness and stubbing state; verify explicitly when the interaction is required. |

Do not fix failures by adding every internal call to the sequence just to turn the test green. That turns the test into a copy of the algorithm rather than a contract check.

## 13. Self-check exercises

### Exercise A — Predict the difference between the two APIs

A mock receives three calls in order:

```java
trace.foo();
trace.bar();
trace.baz();
```

Then the test runs:

```java
InOrder order = inOrder(trace);
order.verify(trace).bar();
order.verify(trace).baz();
order.verifyNoMoreInteractions();
```

Explain why the ordered check passes even though `foo()` was not verified. Then replace it with `Mockito.verifyNoMoreInteractions(trace)` and explain why the global check fails.

### Exercise B — Detect an interaction after the endpoint

Add `trace.cleanup()` after `trace.baz()`. Keep the verify sequence unchanged and predict the outcome of `order.verifyNoMoreInteractions()`. Write another version that verifies `cleanup()` before ending the sequence.

### Exercise C — Verify the payment workflow

Use `PaymentService` from section 4. Write a test verifying:

1. `RiskPolicy.approve` happens before `PaymentGateway.charge`.
2. `PaymentGateway.charge` happens before `ReceiptPublisher.publish`.
3. After `publish`, no further interactions occur within the scope of the three mocks.

Keep the assertion on `PaymentReceipt` so the test verifies both result and order.

### Exercise D — Choose the right mock scope

There are four mocks: `riskPolicy`, `gateway`, `publisher`, and `metrics`. The contract only requires checking risk → charge → publish; metrics have no mandatory ordering. Create `InOrder` with the exact three business mocks and explain why adding `metrics` to the list can make the test overly tight.

### Exercise E — Distinguish three "no calls" requirements

With the same `publisher` mock, write the appropriate check for each requirement:

- "Must never call publisher under any circumstance in the rejected branch" → `verifyNoInteractions(publisher)`.
- "Must not call `publishSuccess`" → `verify(publisher, never()).publishSuccess(...)`.
- "After emitting the completion event, no further interactions may occur in the sequence" → `InOrder.verifyNoMoreInteractions()` after verifying the event.

Explain why the three statements cannot share a single API.

### Checklist before using InOrder.verifyNoMoreInteractions

- [ ] I identified which interactions have mandatory order per the contract.
- [ ] The `InOrder` object receives only the mocks truly belonging to the scope to track.
- [ ] I called `inOrder.verify(...)` for mandatory steps before checking for further interactions.
- [ ] I understand calls before or between the sequence can be skipped if not part of the requirement.
- [ ] I understand calls after the last verified invocation will cause the subsequent-interactions check to fail.
- [ ] I can distinguish `inOrder.verifyNoMoreInteractions()` from global `Mockito.verifyNoMoreInteractions(...)`.
- [ ] I use `verifyNoInteractions` when the requirement is that a mock was never called.
- [ ] I understand the effect of `STRICT_STUBS` and `ignoreStubs` on invocations considered verified.
- [ ] I do not lock the order of metrics, logs, or internal calls lacking business meaning.
- [ ] For asynchronous flows, I verify only synchronized order guaranteed by the contract.

**Key takeaway:** `InOrder.verifyNoMoreInteractions()` confirms **no further interactions remain after an ordered verified sequence** within the selected mocks' scope. It allows skipping prior interactions outside the sequence, whereas `Mockito.verifyNoMoreInteractions(...)` checks for unverified invocations across the mock's entire history. Verify genuinely important business milestones before closing the sequence; that way tests protect essential order without breaking on valid refactorings.

**Reference:** [Mockito 5.24.0 – InOrder Javadoc](https://javadoc.io/static/org.mockito/mockito-core/5.24.0/org.mockito/org/mockito/InOrder.html).
