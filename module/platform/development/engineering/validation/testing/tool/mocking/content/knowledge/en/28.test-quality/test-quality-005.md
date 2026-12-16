# Avoid Verifying Every Call or Using `verifyNoMoreInteractions` Indiscriminately

A Mockito unit test can correctly verify a business outcome yet still fail after a completely valid refactor. The cause usually lies not in `when(...).thenReturn(...)` or `ArgumentCaptor`, but in the test **insisting on controlling every internal interaction** of the system under test (SUT): how many times a repository is called, in what order, whether metrics calls are added, and finally applying `verifyNoMoreInteractions(...)` across all mocks "just to be sure."

Mockito is not merely a call-counting tool. A verified call should convey a clear message: **if this interaction is wrong, an observable contract of the system has been violated**. If a test checks implementation details unrelated to requirements, we get an *overspecified test*: the test turns red even while the product remains right, forcing developers to keep updating tests when optimizing caches, changing logging, or extracting helpers.

This lesson belongs to the **Test Quality** chapter of the `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING` module, aimed at using test doubles and Mockito to isolate dependencies in Java unit tests: distinguishing mock, stub, fake, and spy; using stubbing, argument matchers, `verify`, and `ArgumentCaptor` properly; and avoiding tests that break easily on refactoring. We will practice with Java 17, JUnit 5, Mockito, and a single business service to decide **when to verify, when to forbid interactions, when `verifyNoMoreInteractions` is excessive, and when it is genuinely needed**.

## 1. From "Every Call Must Match" to "The Contract Must Hold"

Suppose a service approves an order. It must check risk policy, mark the order approved, send a notification, and record operational metrics. In a business test for an **approved order**, the important contracts might be:

- The return value is `APPROVED`.
- The approval write uses the right order ID and reviewer.
- A notification is sent to the notification port **exactly once**, with accurate order data.

Details that may **not belong to this test's contract**:

- Adding a new metric to observe processing latency.
- An extra policy-cache lookup before making the decision.
- Splitting an internal helper into two methods.
- The recording order of two metrics that do not affect business logic.

If a test demands every call exactly match the initial implementation, **even an observability improvement turns the test red**.

| Type of Change | Could Be a Business Bug? | Should Business Test Fail? |
| --- | --- | --- |
| Sending notification for wrong order | Yes | **Yes** |
| Sending two notifications instead of one | Yes, if contract forbids duplicates | **Yes** |
| Recording approval before policy allows it | Yes | **Yes** |
| Adding latency-measurement metrics | Usually no | **No**, unless a dedicated telemetry test |
| Calling a side-effect-free pure function again | Not necessarily | **No**, if count does not matter |
| Calling gateway when request is rejected | Yes | **Yes** |
| Renaming private methods or extracting formatter | No | **No** |

**Mindset shift:** instead of asking "what did the SUT call?", ask "which specific bug would slip through if I remove this verification?" If you cannot answer, the verification may be redundant.

## 2. Four Types of Evidence in a Unit Test

A good test does not necessarily need many `verify` calls. It can combine different forms of evidence:

| Evidence | Tool | Suitable for Proving |
| --- | --- | --- |
| **Return value** | `assertEquals`, `assertTrue`, `assertThrows` | Outcomes, decisions, business errors |
| **Final state** | Assertions on fake/in-memory model | Data changed properly per behavior |
| **Dependency interaction** | `verify`, `ArgumentCaptor` | Outbound commands, payment calls, message payloads |
| **Absence of forbidden side effects** | `verifyNoInteractions` or `never()` | Did not send, write, or execute when disallowed |

`verifyNoMoreInteractions` is an **auxiliary tool**, not a "mandatory final step." It checks **unverified** interactions on the specified mocks; it does not understand business contracts or distinguish valid metrics from unauthorized transactions.

Decision diagram:

```mermaid
flowchart TD
    A["Requirement to check"] --> B{"Observable via return/state?"}
    B -- "Yes" --> C["Prefer outcome/state assertions"]
    B -- "No, outbound command to dependency" --> D["verify important calls/payloads"]
    C --> E{"Is a side effect forbidden?"}
    D --> E
    E -- "Yes" --> F["Scope-appropriate verifyNoInteractions or never"]
    E -- "No" --> G{"Are all other mock interactions contractually forbidden?"}
    F --> H["Test expresses contract, not every helper"]
    G -- "Yes" --> I["Consider verifyNoMoreInteractions on narrow mock"]
    G -- "No" --> H
    I --> H
```

## 3. Designing a SUT with Core Behavior and Secondary Details

Let us use an order approval service. A risk policy determines whether approval is allowed; if allowed, the service writes the result to a store, sends a notification, and records a metric. Metrics are operational data, **not criteria of core business tests**.

```java
import java.util.Objects;

enum RiskDecision {
    ALLOW, DENY
}

enum ApprovalResult {
    APPROVED, REJECTED
}

record ApprovalCommand(String orderId, String reviewerId) {}

record ApprovalNotice(
    String orderId,
    String reviewerId,
    String message
) {}

interface RiskPolicy {
    RiskDecision assess(String orderId);
}

interface ApprovalStore {
    void markApproved(String orderId, String reviewerId);
}

interface ApprovalNoticeGateway {
    void send(ApprovalNotice notice);
}

interface MetricsSink {
    void count(String metricName);
}

final class OrderApprovalService {
    private final RiskPolicy risks;
    private final ApprovalStore store;
    private final ApprovalNoticeGateway notices;
    private final MetricsSink metrics;

    OrderApprovalService(
        RiskPolicy risks,
        ApprovalStore store,
        ApprovalNoticeGateway notices,
        MetricsSink metrics
    ) {
        this.risks = Objects.requireNonNull(risks);
        this.store = Objects.requireNonNull(store);
        this.notices = Objects.requireNonNull(notices);
        this.metrics = Objects.requireNonNull(metrics);
    }

    ApprovalResult approve(ApprovalCommand command) {
        if (command == null
                || command.orderId() == null
                || command.orderId().isBlank()
                || command.reviewerId() == null
                || command.reviewerId().isBlank()) {
            throw new IllegalArgumentException(
                "Order and reviewer are required");
        }

        // Do not treat null/default answer as permission.
        if (risks.assess(command.orderId()) != RiskDecision.ALLOW) {
            metrics.count("approval.denied");
            return ApprovalResult.REJECTED;
        }

        store.markApproved(command.orderId(), command.reviewerId());
        notices.send(new ApprovalNotice(
            command.orderId(),
            command.reviewerId(),
            "Đơn " + command.orderId() + " đã được duyệt"
        ));
        metrics.count("approval.accepted");
        return ApprovalResult.APPROVED;
    }
}
```

**Example boundaries:** `ApprovalStore`, `ApprovalNoticeGateway`, `RiskPolicy`, and `MetricsSink` are all replaced by mocks in unit tests. There is no real database, notification system, or metrics server. `APPROVED` here is the result of the **running SUT**, not confirmation that a distributed transaction committed or a user received the notification.

Error-policy note: if `RiskPolicy.assess(...)` returns `null` from an unstubbed mock, the service chooses `REJECTED` as a fail-closed default. Approved-branch tests must explicitly stub `ALLOW`, and should not rely on the default `null` answer to intentionally model `DENY`.

## 4. Success Test: Verify Only Critical Boundaries

The following test includes both an outcome assertion and verifications for **two business side effects**. It does not verify `MetricsSink` or unnecessary internal calls.

```java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class OrderApprovalServiceTest {
    @Mock RiskPolicy risks;
    @Mock ApprovalStore store;
    @Mock ApprovalNoticeGateway notices;
    @Mock MetricsSink metrics;

    OrderApprovalService service;

    @BeforeEach
    void setUp() {
        service = new OrderApprovalService(
            risks, store, notices, metrics);
    }

    @Test
    void approvesAndIssuesOneCorrectNotification() {
        when(risks.assess("O-42"))
            .thenReturn(RiskDecision.ALLOW);

        ApprovalResult actual = service.approve(
            new ApprovalCommand("O-42", "REVIEWER-7"));

        assertEquals(ApprovalResult.APPROVED, actual);
        verify(store).markApproved("O-42", "REVIEWER-7");

        ArgumentCaptor<ApprovalNotice> captured =
            ArgumentCaptor.forClass(ApprovalNotice.class);

        verify(notices, times(1)).send(captured.capture());
        ApprovalNotice sent = captured.getValue();
        assertEquals("O-42", sent.orderId());
        assertEquals("REVIEWER-7", sent.reviewerId());
        assertEquals("Đơn O-42 đã được duyệt", sent.message());

        // No need to verify metrics or every call to risks.
    }
}
```

Why is this test **tight just enough**?

1. `assertEquals(APPROVED, ...)` proves the decision branch.
2. `verify(store).markApproved(...)` protects the approval write with the right IDs.
3. `verify(notices, times(1)).send(captured.capture())` checks **the total count of `send` calls**, not merely the count matching one specific payload.
4. Assertions on the captor protect the business fields the recipient needs.
5. `metrics.count(...)` is not part of this test's contract; adding a new metric will not break the test.

`times(1)` is the default of `verify(mock).method(...)`, written explicitly here to emphasize that **one notification, no duplicates** is a requirement. In tests without special count constraints, `verify(mock).method(...)` is usually easier to read.

## 5. Anti-Pattern: Verifying the Entire Execution Path of the SUT

The snippet below looks "thorough" yet locks the test to the implementation:

```java
// Assumes service and mocks were created and SUT ran successfully.
verify(risks).assess("O-42");
verify(store).markApproved("O-42", "REVIEWER-7");
verify(notices).send(new ApprovalNotice(
    "O-42", "REVIEWER-7", "Đơn O-42 đã được duyệt"
));
verify(metrics).count("approval.accepted");
verifyNoMoreInteractions(risks, store, notices, metrics);
```

The issue is not that every `verify` line is wrong. The issue is that **the test author failed to separate contracts from convenient implementation details**:

- `store.markApproved` and `notices.send` may be required side effects.
- `risks.assess` is needed to decide, yet the `DENY` branch test already guards against improper approvals; counting a read in every test adds little value.
- `metrics.count("approval.accepted")` belongs to the observability contract of **a separate metrics test**, not necessarily the order-approval test.
- `verifyNoMoreInteractions(risks, store, notices, metrics)` forbids **every unverified call** across all passed mocks, including a valid new metric or an extra side-effect-free read.

Suppose operational requirements are updated:

```java
metrics.count("approval.accepted");
metrics.count("approval.latency_observed");
```

The contract "order is approved with one accurate notice" remains intact. Yet a test that verified one metric and then called `verifyNoMoreInteractions(metrics)` **fails because of the extra metric**, forcing updates to a test not responsible for metrics.

Over time, teams react by adding `verify(metrics).count(...)` for every new call. Tests turn into mirrors of the implementation, hard to read and costly to maintain without catching more business bugs.

## 6. What Does `verifyNoMoreInteractions(...)` Actually Check?

Mockito:

```java
verifyNoMoreInteractions(mockA, mockB);
```

checks that **no unverified invocations remain** on the passed mocks at the moment that line runs.

It is not:

- A command meaning "never call any mock from the start";
- A command meaning "forbid all future calls";
- A command meaning "do not call a specific method";
- A blanket check over every mock in the test if only some mocks are passed;
- A tool that distinguishes business-meaningful calls from harmless ones.

Example:

```java
interface EventPort {
    void publish(String id);
    void flush();
}
```

```java
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoMoreInteractions;

EventPort events = mock(EventPort.class);
events.publish("E-1");
events.flush();

verify(events).publish("E-1");

// Fails: flush() was called and has not been verified.
verifyNoMoreInteractions(events);
```

This is an **intentionally failing example** illustrating how Mockito inspects invocation history, not a test to copy into a production suite.

If you also wrote `verify(events).flush()` beforehand, `verifyNoMoreInteractions(events)` would pass. Yet the quality question remains: **is `flush` truly a behavior this test must care about?**

### Note on Strict Stubs

With `Strictness.STRICT_STUBS` managed by `MockitoExtension`/`MockitoSession`, certain invocations **matching stubbings** are treated by Mockito as verified for `verifyNoMoreInteractions` purposes. Therefore, do not hard-guess outcomes solely from a `when(...)` in the test; how stubbed invocations are handled depends on strictness policy. That **does not turn `verifyNoMoreInteractions` into an automatic contract check**, nor turn every unstubbed invocation into an error.

## 7. Distinguishing Four Negative Checks

Mockito offers several options; they **do not replace one another**:

| Check | Meaning | Scope |
| --- | --- | --- |
| `verifyNoInteractions(mock)` | Mock received **zero invocations** | All methods on the mock |
| `verify(mock, never()).method(args)` | Method with matching arguments **was not called** | One invocation pattern |
| `verifyNoMoreInteractions(mock)` | No **unverified** invocations remain | Remaining methods on the mock |
| `verify(mock, only()).method(args)` | Matching invocation occurred and was the **only interaction** on the mock | Entire interaction history of the mock |

Examples:

```java
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.only;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.verifyNoMoreInteractions;

verifyNoInteractions(notices);

verify(notices, never()).send(any());

verify(notices).send(expected);
verifyNoMoreInteractions(notices);

verify(notices, only()).send(expected);
```

These lines are **independent alternatives** depending on the scenario; they are not assertions to stack sequentially on one arbitrary mock. `expected` represents an `ApprovalNotice` constructed in a test with corresponding interactions.

**Key distinctions:**

- `verifyNoInteractions(notices)` fits when **the notification port must not be touched at all**.
- `never().send(any())` fits when **only sending is forbidden** while other methods may still be called.
- `verifyNoMoreInteractions` fits when valid calls have been verified and the contract truly forbids **any extra calls on that exact mock**.
- `only()` is even stronger than verifying one `send` call: it demands **zero other interactions** on the mock. Do not use `only` just to require one notification if the gateway has other permitted methods.

### Matchers Can Make Negative Verification Too Narrow

`verify(notices, never()).send(eq(expected))` only forbids payloads equal to `expected`. A **different** notification can still be sent and the test still passes. If the contract is "send no notifications whatsoever," `verifyNoInteractions(notices)` on a send-only port is clearer.

If the port has valid status-read methods and you only need to forbid every `send`, use `verify(notices, never()).send(any())`. The general matcher `any()` can match `null`, whereas `any(ApprovalNotice.class)` in modern Mockito does not match `null`; this matters when tests must also forbid sending `null` payloads.

## 8. Why `verify(mock).method(expected)` May Not Catch Duplicate Calls

A dangerous bug is sending **one right notification and one wrong notification**:

```java
ApprovalNotice expected = new ApprovalNotice(
    "O-42", "REVIEWER-7", "Đơn O-42 đã được duyệt");
ApprovalNotice wrong = new ApprovalNotice(
    "O-99", "REVIEWER-7", "Đơn O-99 đã được duyệt");

notices.send(expected);
notices.send(wrong);

verify(notices).send(expected); // Can PASS.
```

Mockito `verify(notices).send(expected)` verifies there is **one invocation matching `expected`**. The `send(wrong)` invocation does not match, so it **is not counted** toward this verification.

If the requirement is **one notification in total**, a clearer approach is checking total count on `send` regardless of payload, then asserting the data:

```java
ArgumentCaptor<ApprovalNotice> captor =
    ArgumentCaptor.forClass(ApprovalNotice.class);

verify(notices, times(1)).send(captor.capture());
assertEquals(expected, captor.getValue());
```

This snippet assumes a test importing `ArgumentCaptor`, `times`, `verify`, and `assertEquals`, after the SUT runs. If the SUT calls `send` twice with two different payloads, `times(1)` **fails**. For a small record like `ApprovalNotice`, `equals` across the whole record is reasonable **if** every field is part of the contract.

You do not need to add `verifyNoMoreInteractions(notices)` to catch duplicates **of `send` itself** when `times(1)` already checks that method's total invocations. If the gateway has other valid methods, adding "no more" can cause unwanted failures.

## 9. Denied Branch: Use Purposeful Negative Verification

If `RiskPolicy` returns `DENY`, the SUT must **not record approval and must not send a notice**. This is an important business constraint, not over-verification.

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

// This method belongs inside OrderApprovalServiceTest from section 4.
@Test
void deniedOrderNeverWritesOrNotifies() {
    when(risks.assess("O-42"))
        .thenReturn(RiskDecision.DENY);

    ApprovalResult actual = service.approve(
        new ApprovalCommand("O-42", "REVIEWER-7"));

    assertEquals(ApprovalResult.REJECTED, actual);
    verifyNoInteractions(store, notices);
}
```

**Snippet reading note:** the `@Test` method above is added **inside** `OrderApprovalServiceTest` which already has `@Mock` fields and `@BeforeEach` in section 4, not placed as a standalone file.

On this branch:

- `risks.assess("O-42")` **was called** to decide; `verifyNoInteractions(risks)` would be a wrong assertion.
- `metrics.count("approval.denied")` is permitted to record telemetry; `verifyNoInteractions(metrics)` would tie the test to something outside the "do not approve" requirement.
- `store` and `notices` are **the two ports with forbidden side effects**, so `verifyNoInteractions(store, notices)` expresses the contract precisely.

This is a key example of **responsibility-scoped negative verification**, instead of forbidding all mocks on every branch.

## 10. Invalid Request: Do Not Query Policy, Write, or Send

If the command is `null` or missing order ID, the service can reject **before checking `RiskPolicy`**. Then broader negative verification makes sense:

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.verifyNoInteractions;

// Add to OrderApprovalServiceTest.
@Test
void invalidCommandFailsBeforeBusinessDependencies() {
    assertThrows(IllegalArgumentException.class,
        () -> service.approve(
            new ApprovalCommand(" ", "REVIEWER-7")));

    verifyNoInteractions(risks, store, notices);
}
```

Why **not** include `metrics` by default? Because the product may later require counting invalid requests. If the contract truly forbids **all side effects including metric writes** on bad input, include `metrics` in the verification then. With the current SUT, metrics are not called on this branch, yet business tests need not lock down future telemetry policy.

**Principle:** clarify whether "no side effects" means no transactions, no notifications, no database writes, or genuinely zero I/O of any kind. `verifyNoInteractions` is very helpful when applied to **the exact forbidden ports**.

## 11. When a Dependency Fails: Forbid Downstream Interactions

Suppose `ApprovalStore.markApproved` throws an error. The service must not proceed to send an "approved" notice if saving state failed. That belongs to the business contract.

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.doThrow;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

// Add to OrderApprovalServiceTest.
@Test
void storeFailureMustNotEmitApprovalNotice() {
    when(risks.assess("O-42"))
        .thenReturn(RiskDecision.ALLOW);
    doThrow(new IllegalStateException("Store unavailable"))
        .when(store).markApproved("O-42", "REVIEWER-7");

    assertThrows(IllegalStateException.class,
        () -> service.approve(
            new ApprovalCommand("O-42", "REVIEWER-7")));

    verifyNoInteractions(notices);
}
```

Here `store` is invoked at the mock level, and the call **is stubbed to throw**; asserting `verifyNoInteractions(store)` would be wrong. What needs protection is **not emitting a notice after saving fails**.

Do not infer that this test proves a transaction rolled back or that no queued command escaped in a real system. It only proves SUT logic **did not call the notification port after the exception**. If atomicity between database and message broker is required, you need a transaction/outbox design and matching integration tests.

## 12. `STRICT_STUBS` Does Not Replace Business `verify`

Mockito `STRICT_STUBS` (usually managed by `MockitoExtension` or `MockitoSession`) can detect:

- Stubs created but unused: `UnnecessaryStubbingException`.
- Certain mismatches between stubbing and invocations: `PotentialStubbingProblem`.
- Auto-verification support for stubbed invocations when calling `verifyNoMoreInteractions`.

Yet `STRICT_STUBS` **does not by default turn every unstubbed call into an error**.

```java
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.junit.jupiter.MockitoExtension;
import org.mockito.junit.jupiter.MockitoSettings;
import org.mockito.quality.Strictness;

@ExtendWith(MockitoExtension.class)
@MockitoSettings(strictness = Strictness.STRICT_STUBS)
class StrictApprovalTest {
    // @Mock fields and @Test methods here.
}
```

For instance, if the service calls `notices.send(...)` even when risk is denied, an unstubbed `void` method like `send` normally will not fail `STRICT_STUBS` on its own. The test must check:

```java
assertEquals(ApprovalResult.REJECTED, result);
verifyNoInteractions(notices);
```

**Do not confuse three concepts:**

1. **Strict stubbing:** reduces unused/wrong stubs and catches certain mock setup issues.
2. **Behavior verification:** checks whether important calls did or did not occur.
3. **`verifyNoMoreInteractions`:** demands no unverified calls remain on chosen mocks.

You can use strict stubs to keep setup clean **without** turning every test into a strict interaction test.

### Minimal Stubbing to Avoid Unnecessary Warnings

```java
// Avoid shared stubbing for every test:
@BeforeEach
void setUp() {
    service = new OrderApprovalService(risks, store, notices, metrics);
    // Do not put:
    // when(risks.assess("O-42")).thenReturn(RiskDecision.ALLOW);
}
```

The invalid-input branch never calls `risks.assess`, so a default stub in `@BeforeEach` would be unused. Declare stubs inside tests needing `ALLOW` or `DENY` instead of adding `lenient()` everywhere.

## 13. `verifyNoMoreInteractions` and `only()`: When Are They Actually Useful?

There is no need to "ban them absolutely" across every service. Sometimes **the set of allowed interactions is an explicit part of a protocol**.

For example, a port issuing exactly **one digital signing command** and forbidden from calling any other method during the same operation:

```java
interface SignatureProtocol {
    void sign(String documentId);
    void revoke(String documentId);
}
```

If the requirement at this layer is "issue one `sign`, never issue `revoke` or any other command," the test can write:

```java
// After the SUT performed a valid operation.
verify(protocol, only()).sign("DOC-9");
```

`only()` means `sign("DOC-9")` is the **sole call on the `protocol` mock**, so if production also calls `revoke("DOC-9")` or `sign("DOC-10")`, verification fails.

Alternatively, when listing allowed steps explicitly:

```java
verify(protocol).sign("DOC-9");
verifyNoMoreInteractions(protocol);
```

**Reasonable conditions for use:**

1. The scope is **a narrow protocol port**, not every dependency of a service.
2. The contract explicitly states **any command outside the allowed set is forbidden**.
3. Ensure async workers for the operation have completed before verification if asynchronous.
4. The test is not used to forbid permitted metrics, caches, logging, or auxiliary methods.

If the contract is simply "must sign once, must not revoke," `verify(protocol).sign("DOC-9")` and `verify(protocol, never()).revoke(any())` may express the intent more accurately. Do not assume `only` is better just because it is stricter.

## 14. Choose Verification Scope by Dependency Role

A service typically has several groups of dependencies, each with a different meaning:

| Dependency | Role | Usually Appropriate Verification |
| --- | --- | --- |
| **Query/lookup** `RiskPolicy` | Reads data to decide | Stub needed values; verify when querying right ID or count is contractual |
| **Command/side-effect** `ApprovalStore` | Persists state | Verify command and business parameters |
| **External notification** `ApprovalNoticeGateway` | Sends notification | Verify send count and payload; no send when forbidden |
| **Telemetry** `MetricsSink` | Operational measurement | Usually not verified in business tests; test in observability tests if needed |
| **Pure formatter** | Transforms data to string/DTO | Test pure Java output; no need to mock/verify |
| **Clock/ID generator** | Supplies unpredictable data | Stub deterministic source for stable tests; assert output uses it |

These are **design guidelines**, not a law that queries are never verified. For instance, if a data source is rate-limited or holds sensitive data, avoiding redundant reads can be a meaningful contract. Then query counts should be guarded by a dedicated test whose name explains why.

## 15. Call Order: `InOrder` Can Also Cause Over-Verification

Mockito `InOrder` is very helpful when the system must perform A before B. For example, **recording approval before sending the approval notice** is a testable contract:

```java
import org.mockito.InOrder;
import static org.mockito.Mockito.inOrder;

// Placed in the success test after calling the SUT.
InOrder order = inOrder(store, notices);
order.verify(store).markApproved("O-42", "REVIEWER-7");
order.verify(notices).send(new ApprovalNotice(
    "O-42", "REVIEWER-7", "Đơn O-42 đã được duyệt"
));
```

**Not every test needs this block.** If another test already confirms a store failure prevents sending notices, and the happy-path test verifies both side effects, the existing suite may already cover the risk.

The mistake is running `InOrder` across `risks`, `store`, `notices`, `metrics` and forcing every method into a rigid sequence, including telemetry. A valid optimization like recording a metric earlier would break the test needlessly.

Furthermore, `InOrder` checks **invocation** order, not whether async task A **completed** before async task B started. If the system uses `CompletableFuture` or multi-threaded workers, use proper synchronization/happens-before mechanisms and completion tests instead of relying only on mock call order.

## 16. Refactoring Cache, Metrics, and Helpers: Which Tests Should Stay Green?

An important measure of test quality is **surviving refactors that preserve observable behavior**.

Suppose the service changes:

| Change | Core Contract Still Valid? | Just-Enough Test | Verify-Every-Call Test |
| --- | --- | --- | --- |
| Add metric `approval.duration` | Yes | Green | May turn red due to `verifyNoMoreInteractions(metrics)` |
| Add trace log on a read port | Yes | Green | May turn red if all interactions are forbidden |
| Merge two policy lookups via cache | Yes | Green | Red if test demands exactly two reads |
| Extract helper creating `ApprovalNotice` | Yes | Green | Red if internal method is mocked/verified |
| Swap order of two independent metrics | Yes | Green | Red if `InOrder` used indiscriminately |
| Send two notifications instead of one | No | Red via `times(1)` | Red |
| Skip recording approval | No | Red via `verify(store)` | Red |
| Send even when `risk=DENY` | No | Red via negative verification | Red |

What to aim for is not "every test must stay green when editing production code," but **tests turn red only on contract violations, not harmless changes**.

In code review, if a new assertion is added after a refactor just to accept a new metrics call, consider **removing `verifyNoMoreInteractions(metrics)`** instead of adding `verify` for every metric. Doing so does not lower quality when there is no requirement banning extra metrics.

## 17. `ArgumentCaptor` Helps Avoid Unnecessary Whole-Object Assertions

Another form of over-verification is comparing an entire DTO with fields outside the contract:

```java
// Can be overly tight if DTO has varying timestamps, traceIds, or metadata:
verify(notices).send(expectedWholeObject);
```

When an object has many fields, check **only the attributes the test protects**:

```java
ArgumentCaptor<ApprovalNotice> captor =
    ArgumentCaptor.forClass(ApprovalNotice.class);

verify(notices, times(1)).send(captor.capture());

ApprovalNotice actual = captor.getValue();
assertEquals("O-42", actual.orderId());
assertEquals("REVIEWER-7", actual.reviewerId());
assertEquals("Đơn O-42 đã được duyệt", actual.message());
```

In the current example, `ApprovalNotice` has only three fields and all three are meaningful, so checking all of them is reasonable. If a diagnostic `traceId` is added later, business tests probably should not care about its exact value.

`argThat(...)` is another option when a short predicate expresses the condition clearly:

```java
import static org.mockito.ArgumentMatchers.argThat;

verify(notices).send(argThat((ApprovalNotice notice) ->
    notice != null
        && "O-42".equals(notice.orderId())
        && "REVIEWER-7".equals(notice.reviewerId())
));
```

The `argThat` example is an **alternative** to the captor after the SUT runs, not something to run alongside it. If `message` is an important contract, the predicate above is incomplete; add an assertion or use a captor.

**Mutation note:** captors typically hold references to the passed objects rather than taking immutable snapshots; for mutable DTOs modified after the invocation, the state read later can differ from the moment of sending. Prefer immutable records/value objects for messages, or deliberately verify snapshots.

## 18. When Call Count Is a Requirement, Do Not Shy Away from `times(n)`

Avoiding over-verification **does not mean dropping all count checks**. Some cases have call counts as core conditions:

- Must not send an invoice twice.
- Must not post two ledger entries for the same command.
- A webhook must fire once per event when specified by the contract.
- Must not retry a non-idempotent payment command.
- A task may retry at most twice due to rate limits.

Example:

```java
verify(notices, times(1)).send(any());
```

This states **one `send` in total**, regardless of payload. If a method takes a non-null object and you use `any(ApprovalNotice.class)`, a `send(null)` call might not match; to count every invocation including `null`, plain `any()` expresses the intent more clearly.

If the contract only requires **at least one** notification, `atLeastOnce()` may fit, though never use it when duplicates cause a business bug. If valid retries exist, `times(1)` can be too tight; choose counts/ranges from the specific contract, not habit.

**Do not count lookups just because you can.** Caching, batching, or memoization can change read counts without changing results. Tie count verification to real risks such as cost, rate limits, consistency, authorization, or side effects.

## 19. `verifyNoMoreInteractions` Does Not Turn a Unit Test into an Integration Test

Even when you verify every mock and `verifyNoMoreInteractions(...)` passes, the test still only proves **the SUT called test doubles** according to Mockito's recorded history.

It does not prove:

- Data committed successfully to a real database.
- A message was received by a broker or read by a user.
- Two independent commands executed atomically.
- A transaction rolled back when an external dependency failed.
- Completion ordering across two worker threads.
- That a late invocation will not arrive after the test ends.

If the requirement is **transactional outbox**, idempotency, or delivery guarantees, you need appropriate architecture and integration/contract tests. Adding `verifyNoMoreInteractions` across multiple mocks does not bridge the gap between unit tests and real infrastructure.

## 20. Async Tests: One `verify` Can Miss Late Invocations

In asynchronous processing, "no more interactions" also depends on **when the test observes**. Suppose a SUT starts a worker and returns immediately:

```java
service.startAsyncApproval("O-42");
verify(notices).send(expected);
verifyNoMoreInteractions(notices);
```

This is an **anti-pattern illustration snippet**, not an existing method on `OrderApprovalService` in section 3. If the worker is still running, a second call can arrive **after** `verifyNoMoreInteractions` has passed. Mockito does not freeze the future.

Usually a better solution:

```java
// For a SUT exposing a proper completion handle:
CompletionStage<Void> completed =
    asyncService.startAsyncApproval("O-42");

completed.toCompletableFuture()
    .get(1, TimeUnit.SECONDS);

verify(notices, times(1)).send(any());
```

This snippet assumes `asyncService` returns a `CompletionStage` covering **the entire scope of work to observe** and the test imports `CompletionStage` and `TimeUnit`. If the future only represents "enqueued" while a worker sends later, wait for completion at the right layer.

Mockito `timeout(...)` can wait for an invocation to appear; `after(...)` can check counts at the end of a time window. However, `timeout(...).times(1)` can pass right after the first send and miss a late duplicate. `after(...).times(1)` does not guarantee no call occurs **after the window**. Use `Future`/`CountDownLatch`/completion signals whenever possible and clean up executors before the test ends.

## 21. Mock, Stub, Fake, and Spy: Choose Right to Avoid Redundant Verification

| Test Double / Approach | Role | Risk if Overused |
| --- | --- | --- |
| **Stub** via `when(...).thenReturn(...)` | Supplies risk data for SUT decisions | Verifying the stub even when non-contractual |
| **Mock** `ApprovalNoticeGateway` | Records send commands and allows capture/verify | Verifying unrelated logs/health checks |
| **Fake** in-memory `ApprovalStore` | Stores state for test assertions | Turning the fake into a production DB replica |
| **Spy** on real object | Keeps real logic, overrides selectively | `when(spy.method())` runs real method, risking side effects |
| **Pure real object** | Formatter/validator/value object | Mocking pure functions makes tests check stubs, not business logic |

Not every dependency needs Mockito verification. Using a fake store lets you inspect final state:

```java
import java.util.HashMap;
import java.util.Map;

final class InMemoryApprovalStore implements ApprovalStore {
    private final Map<String, String> approvedBy = new HashMap<>();

    @Override
    public void markApproved(String orderId, String reviewerId) {
        approvedBy.put(orderId, reviewerId);
    }

    String reviewerOf(String orderId) {
        return approvedBy.get(orderId);
    }
}
```

Tests can assert:

```java
assertEquals("REVIEWER-7", fakeStore.reviewerOf("O-42"));
```

After running the SUT with `fakeStore`, state assertions **can replace** `verify(store).markApproved(...)` if the goal is checking the stored outcome. Yet a `HashMap`-backed fake does not simulate transactions, isolation, concurrency, or real database constraints; pick a fake when behavior is simple and reliable, not just to avoid mocks.

## 22. Fault Matrix: Does a Just-Enough Test Catch Important Bugs?

Evaluate quality by **detectable faults** rather than counting `verify` lines:

| Intentional Fault in SUT | Violated Contract | Which Just-Enough Test Catches It? | Is `verifyNoMoreInteractions` Needed? |
| --- | --- | --- | --- |
| F1: `Risk=DENY` yet still sends | Do not send when denied | Denied test with `verifyNoInteractions(notices)` | No |
| F2: Omit `markApproved` | Must record approval | Happy path with `verify(store)` or fake state | No |
| F3: Send wrong `orderId` | Payload must be accurate | `ArgumentCaptor` asserting `orderId` | No |
| F4: Send twice, different payloads | Only one notification | `times(1)` across entire `send` method | No |
| F5: Store fails yet still sends | Must not notify after save fails | Exception + `verifyNoInteractions(notices)` | No |
| F6: Add valid latency metric | No business violation | Test should stay green | **Should not** force test red |
| F7: Swap order of two metrics | No business violation | Test should stay green | No |
| F8: Send before checking risk | Bypasses approval gate | Denied test; or dedicated `InOrder` | Only if protocol strictly demands it |
| F9: Wrong call count on strict protocol port | Violates allowed command set | `only`/`verifyNoMoreInteractions` on narrow port | Possibly |

**F6–F7 are anti-overspecification checks**, not bugs to "kill." If a test turns red simply by adding a valid metric, revisit excessive metrics verification instead of changing the SUT to appease the test.

This matrix is illustrative guidance, **not an executed mutation testing report**. To confirm a fault is detected, introduce a controlled mutant or fault in a separate environment, run tests, and record actual outcomes. Coverage percentages or a single green test are insufficient to infer sensitivity to individual faults.

## 23. Review Workflow When You See `verifyNoMoreInteractions`

When reviewing a line like:

```java
verifyNoMoreInteractions(risks, store, notices, metrics);
```

neither delete it blindly nor approve it blindly. Ask in order:

1. **Why forbid every unverified call?** Is there a security rule, single-execution transaction, or strict protocol?
2. **Which mock truly has a closed interaction set?** `notices`/`store` may have dangerous commands; `metrics` usually evolves freely.
3. **Which specific assertion already covers the risk?** `times(1).send(...)` may already catch every duplicate `send`.
4. **If a valid read-only method is added tomorrow, will the test turn red?** If yes and it does not affect the contract, you are over-verifying.
5. **Are stubbed interactions auto-verified by strict mode?** Do not let library behavior mislead you about business oracles.
6. **Does the test have unfinished async workers?** "No more" only inspects the moment verification runs.
7. **Can the scope narrow from the whole mock to one method?** Use `never().send(any())` or `times(1)`.
8. **Can it be replaced by an outcome/state assertion?** If behavior is pure logic or fake state, full interaction testing is unnecessary.

A common fix:

```java
// Too broad for ordinary business tests:
verifyNoMoreInteractions(risks, store, notices, metrics);

// Focused directly on requirements:
verify(store).markApproved("O-42", "REVIEWER-7");
verify(notices, times(1)).send(any());
```

These two snippets compare alternatives **after the SUT has run in a happy-path test**. The shorter snippet should not be considered weaker merely for having fewer lines; quality depends on whether it catches the bugs that matter.

## 24. Naming Tests Around Contracts

Test names are a defense against over-verification. Compare:

| Weakly Expressive Name | Contract-Focused Name |
| --- | --- |
| `callsAllDependencies()` | `approvesAndIssuesOneCorrectNotification()` |
| `verifiesEveryInteraction()` | `deniedOrderNeverWritesOrNotifies()` |
| `shouldCallRiskThenStoreThenMetric()` | `storeFailureMustNotEmitApprovalNotice()` |
| `testVerifyNoMoreInteractions()` | `singleSignatureCommandProducesNoOtherProtocolCalls()` |
| `checkAllMethodsCalledOnce()` | `invalidCommandFailsBeforeBusinessDependencies()` |

Good names help reviews spot issues immediately: if a `verify(metrics)` line has no connection to "does not send when denied," it may be a redundant verification.

When a test takes on too many responsibilities, **split the test**: happy path protects output and payload; denied test protects no writes/sends; failure test protects no send after save failure; dedicated tests protect counts/telemetry when genuinely important.

## 25. Practical Checklist When Writing Mockito Tests

1. **Identify one important business behavior** using a Given–When–Then sentence.
2. **Instantiate the real SUT**, mocking dependencies with I/O or uncontrollable behavior.
3. **Stub only the data needed for the scenario**, avoiding blanket setup for every branch.
4. **Assert values or exceptions first** when output already expresses the outcome.
5. **Verify boundary side effects** when they cannot be fully observed via return values.
6. **Count invocations when count is contractual**: preventing duplicate sends, repeated transactions, bounded retries.
7. **When checking total calls to a method**, verify with a matcher/captor covering all possible payloads, not just one `eq(expected)`.
8. **Use `verifyNoInteractions` on the exact forbidden ports**, not forbidding necessary read ports.
9. **Use `never()` when only one invocation pattern is forbidden**, rather than banning the whole mock.
10. **Use `verifyNoMoreInteractions`/`only()` only on closed-contract scopes**; state why in the test name or review.
11. **Do not verify metrics/cache/logging in business tests** unless those themselves are the requirement.
12. **Do not use `InOrder` indiscriminately**; invocation order matters only when required by the contract.
13. **Let `STRICT_STUBS` keep fixtures clean**, without treating it as a replacement for assertions.
14. **Prefer immutable DTOs and purposeful captors**, avoiding comparisons against unrelated varying metadata.
15. **Wait for async completion before concluding about final interactions**, without relying on `sleep` or lucky timing.
16. **Evaluate tests using a fault matrix and refactoring**, not by counting `verify` lines.

## 26. Self-Check Questions

**Question 1.** Does `verifyNoMoreInteractions(mock)` prove the mock was never called at all?

**Answer:** No. It only verifies no unverified invocations remain on the mock at the time of the check. To assert zero invocations from the start, use `verifyNoInteractions(mock)`.

**Question 2.** Why avoid adding `verifyNoMoreInteractions(risks, store, notices, metrics)` at the end of every happy-path test?

**Answer:** Because it forbids unverified calls across **all four dependencies**, including valid metrics or extra queries after a refactor. Tests can fail even while the order-approval contract remains valid.

**Question 3.** Does `verify(notices).send(expected)` guarantee the gateway sent only one notification?

**Answer:** It guarantees one call matching `expected`, yet can miss an extra send with a different payload. If the contract forbids any extra send, use `verify(notices, times(1)).send(captor.capture())` and assert its contents.

**Question 4.** If `risk=DENY`, should you call `verifyNoInteractions(risks, store, notices)`?

**Answer:** No. The service must call `risks` to obtain the denial decision. You need `verifyNoInteractions(store, notices)` because those two ports must have no side effects.

**Question 5.** Does `STRICT_STUBS` automatically catch an unexpected `send` call on an unstubbed `void` mock?

**Answer:** Not by default. Strict stubs mainly checks stubbing usage. To catch unwanted sends, assert the outcome and verify permitted or forbidden business interactions.

**Question 6.** When is `verifyNoMoreInteractions` a reasonable choice?

**Answer:** When a narrow protocol port's contract states **only the specified calls are allowed**; any other command on that port is a violation, and all work has completed at verification time.

**Question 7.** A refactor adding a processing-time metric turns the `approve` test red. Is that necessarily a bug?

**Answer:** No. If the metric does not alter the approval/notification contract, the test may be over-verifying. Separate telemetry requirements into their own test when needed.

**Question 8.** Does `verifyNoMoreInteractions` prove no invocation happens after the test ends?

**Answer:** No. It only checks recorded history at the moment it is called. For async code, wait for the entire scope of work to finish before drawing conclusions.

**Question 9.** How do you distinguish an important verification from a redundant one?

**Answer:** Name a specific bug the verification would catch. If removing it lets an important business bug slip through, keep it. If it only catches added metrics, cache lookups, or valid helper ordering, consider dropping it or moving it to a dedicated test.

**Key takeaway:** Do not turn Mockito into a "surveillance camera over every call." A good test verifies **outcomes, data crossing ports, and allowed or forbidden side effects**. `verifyNoInteractions` fits when **a dependency must not be touched**; `never()` when **one behavior is forbidden**; `times(n)` when **count is contractual**; and `verifyNoMoreInteractions`/`only()` strictly for **truly closed interaction sets**. Let `STRICT_STUBS` catch unused stubs, use captors to inspect business fields, and allow implementation changes that do not affect users. That way Java tests catch critical bugs while staying **resilient to refactoring**.
