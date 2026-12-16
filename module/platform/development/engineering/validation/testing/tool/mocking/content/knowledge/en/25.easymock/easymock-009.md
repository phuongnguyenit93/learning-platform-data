# Comparing How the Same Scenario Is Expressed in EasyMock and Mockito

EasyMock and Mockito both create **test doubles** to isolate dependencies in Java unit tests, yet the way the two libraries express expectations differs substantially. In EasyMock, test authors typically **record upfront** which calls are expected, switch mocks to execution mode with `replay(...)`, invoke the system under test, and then call `verify(...)`. In Mockito, test authors typically **stub needed return values upfront**, invoke the real object, and afterward **verify meaningful interactions**. Both styles can test the exact same business behavior, but one should not translate API lines mechanically while ignoring the meaning of the scenario.

This lesson belongs to the **EasyMock** chapter of module `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`. The module's goal is practicing test doubles and Mockito to isolate dependencies in Java unit tests—from stubbing and argument matchers to `verify` and `ArgumentCaptor`; distinguishing mocks, stubs, fakes, and spies; and verifying only necessary interactions so tests do not break on refactoring. We will use **the exact same service, inputs, and contract** to compare EasyMock with Mockito, rather than comparing disconnected, non-equivalent snippets.

## 1. Shared Problem and Conditions for a Fair Comparison

Suppose an application must send an email notifying that an order has been paid. Before sending, the service must check whether the recipient **has consented to receive emails**. The business contract is defined as follows:

1. Request must be non-null; order ID, customer ID, and email must not be blank; amount must be positive.
2. For an invalid request, the service throws `IllegalArgumentException` **before calling any dependency**.
3. For a valid request, query `EmailConsentPort.allowed(customerId)`.
4. If consent has not been granted, return `false` and **do not send an email**.
5. If consented, build the exact notification content, call `MailGateway.send(...)` **once**, and return `true`.
6. If the gateway throws an error, propagate it outward without attempting extra notifications.

We test the **real service**, without mocking the service itself. Both external dependencies are replaced by EasyMock or Mockito depending on the test.

```mermaid
flowchart TD
    A["PaidOrderEmailService.notifyPaid"] --> B{"Request valid?"}
    B -- "No" --> C["IllegalArgumentException"]
    C --> D["Do not call consent or mail"]
    B -- "Yes" --> E["EmailConsentPort.allowed"]
    E --> F{"Consented?"}
    F -- "No" --> G["Return false; do not send mail"]
    F -- "Yes" --> H["Build OutgoingEmail"]
    H --> I["MailGateway.send"]
    I --> J["Return true or propagate error"]
```

**Why choose this problem?** It includes a value-returning dependency (`allowed`), a dependency with a `void` method (`send`), a forbidden-interaction branch, and an exception-throwing branch. Differences between EasyMock and Mockito therefore stand out clearly without altering the SUT.

## 2. Shared Production Code Used by Both Test Suites

The Java 17 code below **imports neither EasyMock nor Mockito**. This is important: good design keeps mocking frameworks on the test side, while business objects depend solely on port contracts.

```java
import java.util.Objects;

record PaidOrder(
    String orderId,
    String customerId,
    String email,
    long amountVnd
) {}

record OutgoingEmail(
    String to,
    String subject,
    String body
) {}

interface EmailConsentPort {
    boolean allowed(String customerId);
}

interface MailGateway {
    void send(OutgoingEmail email);
}

final class PaidOrderEmailService {
    private final EmailConsentPort consents;
    private final MailGateway mail;

    PaidOrderEmailService(EmailConsentPort consents, MailGateway mail) {
        this.consents = Objects.requireNonNull(consents);
        this.mail = Objects.requireNonNull(mail);
    }

    boolean notifyPaid(PaidOrder order) {
        if (order == null
                || order.orderId() == null
                || order.orderId().isBlank()
                || order.customerId() == null
                || order.customerId().isBlank()
                || order.email() == null
                || order.email().isBlank()
                || order.amountVnd() <= 0) {
            throw new IllegalArgumentException("Invalid paid order");
        }

        if (!consents.allowed(order.customerId())) {
            return false;
        }

        OutgoingEmail email = new OutgoingEmail(
            order.email(),
            "Xác nhận thanh toán",
            "Đơn " + order.orderId() + " đã thanh toán "
                + order.amountVnd() + " VND"
        );
        mail.send(email);
        return true;
    }
}
```

Fixed fixture used across examples:

```java
PaidOrder paid = new PaidOrder(
    "O-42", "C-7", "buyer@example.test", 200_000L
);

OutgoingEmail expectedEmail = new OutgoingEmail(
    "buyer@example.test",
    "Xác nhận thanh toán",
    "Đơn O-42 đã thanh toán 200000 VND"
);
```

Both `record` types provide value-based `equals()`, so tests can use `expectedEmail` to match another instance built by the SUT. If the system later adds volatile metadata fields (trace ID, timestamp), tests can switch to checking **essential business fields** via a captor instead of requiring every field to match.

## 3. Same Success Scenario in EasyMock

**Given:** valid request and consent returns `true`. **When:** service processes notification. **Then:** gateway receives the exact email once and service returns `true`.

```java
import org.easymock.EasyMock;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertTrue;

class PaidOrderEasyMockSuccessTest {
    @Test
    void sendsExactlyOneExpectedEmail() {
        // 1. Create two mocks.
        EmailConsentPort consents =
            EasyMock.createMock(EmailConsentPort.class);
        MailGateway mail =
            EasyMock.createMock(MailGateway.class);
        PaidOrderEmailService service =
            new PaidOrderEmailService(consents, mail);

        PaidOrder paid = new PaidOrder(
            "O-42", "C-7", "buyer@example.test", 200_000L
        );
        OutgoingEmail expectedEmail = new OutgoingEmail(
            "buyer@example.test",
            "Xác nhận thanh toán",
            "Đơn O-42 đã thanh toán 200000 VND"
        );

        // 2. RECORD: describe expected calls and results.
        EasyMock.expect(consents.allowed("C-7"))
            .andReturn(true)
            .once();

        mail.send(expectedEmail);           // Void method.
        EasyMock.expectLastCall().once();    // Record expectation for void.

        // 3. REPLAY: allow SUT to call the mocks.
        EasyMock.replay(consents, mail);

        // 4. ACT: run real service.
        assertTrue(service.notifyPaid(paid));

        // 5. VERIFY: check all expectations were met.
        EasyMock.verify(consents, mail);
    }
}
```

Key takeaways:

- During the **record** phase, `consents.allowed("C-7")` is not a business call executed by the SUT; it is **recording an expectation**.
- `andReturn(true)` specifies the dependency's return value for the expected call.
- `mail.send(expectedEmail)` is a `void` method and cannot be placed inside `expect(...)`; `expectLastCall().once()` specifies the count for the call just recorded.
- `replay(consents, mail)` switches mocks into a state that accepts calls from the SUT.
- `verify(...)` checks that required expectations occurred the specified number of times.
- On ordinary EasyMock mocks, unrecorded/disallowed calls can make the test **fail immediately at invocation time**. This differs from Mockito's default behavior.

`once()` is written explicitly to illustrate call count. In many cases EasyMock expects one call by default for recorded expectations, yet writing it explicitly helps learners recognize the "once" contract.

## 4. Same Success Scenario in Mockito

Keep the **exact same** SUT, data, and expected output; change only the test-double framework.

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

class PaidOrderMockitoSuccessTest {
    @Test
    void sendsExactlyOneExpectedEmail() {
        // 1. Create mocks and real SUT.
        EmailConsentPort consents = mock(EmailConsentPort.class);
        MailGateway mail = mock(MailGateway.class);
        PaidOrderEmailService service =
            new PaidOrderEmailService(consents, mail);

        PaidOrder paid = new PaidOrder(
            "O-42", "C-7", "buyer@example.test", 200_000L
        );
        OutgoingEmail expectedEmail = new OutgoingEmail(
            "buyer@example.test",
            "Xác nhận thanh toán",
            "Đơn O-42 đã thanh toán 200000 VND"
        );

        // 2. ARRANGE: stub values the SUT needs to read.
        when(consents.allowed("C-7")).thenReturn(true);

        // 3. ACT: run real service.
        assertTrue(service.notifyPaid(paid));

        // 4. ASSERT/VERIFY: check contractual interactions.
        verify(consents).allowed("C-7");
        verify(mail).send(expectedEmail);
    }
}
```

Mockito **does not require a `replay` step**. A `when(...).thenReturn(...)` stub takes effect immediately upon setup. Because `MailGateway.send(...)` is a `void` method, an ordinary Mockito mock **does nothing** when unstubbed; we simply call `verify(mail).send(expectedEmail)` after the SUT runs. In Mockito, `verify(mock).method(...)` defaults to requiring **one** matching call.

Note the difference regarding "unexpected calls":

- EasyMock `createMock` in record/replay style usually **reports an error** on invocations without recorded expectations.
- Mockito `mock` by default **allows** unstubbed methods to return default answers or no-op on `void`. Only interactions you explicitly verify are checked; strict stubbing checks (if enabled) have their own scope.

Thus, while both tests protect the output and the two critical calls, they **do not share the exact same policy toward auxiliary calls**. When migrating tests from EasyMock to Mockito, do not add `verifyNoMoreInteractions(...)` everywhere just to replicate the old framework's strictness.

## 5. Step-by-Step Comparison: Record–Replay–Verify vs. Arrange–Act–Verify

| Intent | EasyMock | Mockito |
| --- | --- | --- |
| Create mock | `EasyMock.createMock(Port.class)` | `Mockito.mock(Port.class)` or `@Mock` |
| Specify return value | `expect(mock.call()).andReturn(x)` | `when(mock.call()).thenReturn(x)` |
| Record `void` expectation | `mock.voidCall(); expectLastCall().once()` | Usually no stub needed; `verify(mock).voidCall()` after execution |
| Switch to execution mode | `replay(mock)` | No equivalent step |
| Call real SUT | `service.method(...)` | `service.method(...)` |
| Verify pre-recorded expectations | `verify(mock)` | `verify(mock).method(...)` per contract |
| Exact call count | `expect(...).times(n)`, `expectLastCall().times(n)` | `verify(mock, times(n)).method(...)` |
| Forbid calls | Record no expectations on normal mock, then `replay` | `verifyNoInteractions(mock)` or `verify(mock, never()).method(...)` |
| Matchers | `EasyMock.eq(...)`, `anyObject(...)`, `capture(...)` | `Mockito.eq(...)`, `any(...)`, `argThat(...)`, `ArgumentCaptor` |
| Call order | `createStrictMock` or strict control when truly needed | `InOrder` when truly needed |
| Relaxing unexpected calls | `createNiceMock` or matching expectations | Default mocks already accept unstubbed calls; `lenient()` applies to stubbing checks |

**There is no 1-to-1 substitution for every concept.** For instance, EasyMock's "nice mock" and Mockito's "lenient stubbing" **are not synonymous**: nice mock alters how the mock reacts to unexpected calls, whereas Mockito's `lenient()` mainly relaxes certain checks on stub usage.

To avoid static-import collisions on names like `verify` or `expect` in projects using both frameworks, the EasyMock examples use the `EasyMock.` prefix, while Mockito examples statically import from `org.mockito.Mockito`. When converting a test file, avoid importing two ambiguous `verify` methods in the same source file.

## 6. Consent-Denied Scenario: Neither May Send Email

For a valid request where `EmailConsentPort.allowed("C-7")` returns `false`, the contract is **return `false` and do not call `MailGateway`**. This is a key case for comparing the two frameworks' strictness.

### EasyMock: Record No Mail-Sending Expectation

```java
import org.easymock.EasyMock;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertFalse;

class PaidOrderEasyMockDeniedTest {
    @Test
    void doesNotSendWithoutConsent() {
        EmailConsentPort consents =
            EasyMock.createMock(EmailConsentPort.class);
        MailGateway mail =
            EasyMock.createMock(MailGateway.class);
        PaidOrderEmailService service =
            new PaidOrderEmailService(consents, mail);

        EasyMock.expect(consents.allowed("C-7"))
            .andReturn(false).once();

        // Intentionally DO NOT record mail.send(...).
        EasyMock.replay(consents, mail);

        boolean sent = service.notifyPaid(
            new PaidOrder("O-42", "C-7",
                "buyer@example.test", 200_000L)
        );

        assertFalse(sent);
        EasyMock.verify(consents, mail);
    }
}
```

In replay mode, an unrecorded `mail.send(...)` call on an **ordinary EasyMock mock** is treated as an unexpected call. Omitting the expectation is therefore not "forgetting an assertion," but expressing that this branch forbids calling the gateway.

### Mockito: Explicit Negative Verification

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

class PaidOrderMockitoDeniedTest {
    @Test
    void doesNotSendWithoutConsent() {
        EmailConsentPort consents = mock(EmailConsentPort.class);
        MailGateway mail = mock(MailGateway.class);
        PaidOrderEmailService service =
            new PaidOrderEmailService(consents, mail);

        when(consents.allowed("C-7")).thenReturn(false);

        boolean sent = service.notifyPaid(
            new PaidOrder("O-42", "C-7",
                "buyer@example.test", 200_000L)
        );

        assertFalse(sent);
        verify(consents).allowed("C-7");
        verifyNoInteractions(mail);
    }
}
```

In Mockito, if you omit `verifyNoInteractions(mail)`, the SUT could call `mail.send(...)` and still return `false`; that `void` mock call will not fail the test on its own. Therefore, **explicit negative verification must be written whenever "must not send" is a business contract**.

Quick comparison:

| Question | EasyMock `createMock` | Mockito `mock` |
| --- | --- | --- |
| Configured `consent=false`? | `expect(...).andReturn(false)` | `when(...).thenReturn(false)` |
| Is `mail.send` allowed? | Not recorded, treated as unexpected | Must use `verifyNoInteractions(mail)` to protect explicitly |
| When is it checked? | During replay if called unexpectedly; and at `verify` at test end | After SUT runs, at `verifyNoInteractions` |
| Core rule protected | Do not send without consent | Do not send without consent |

**Both tests still need the `false` output assertion.** If you only verify mocks without asserting the return value, the SUT could mistakenly return `true` on the denial branch.

## 7. Invalid Input: Call Neither Consent Nor Mail

Unlike `consent=false`, if the request is invalid (for example, amount equals 0), the service **must not query consent**, because there is already enough information to reject before any dependency call.

### EasyMock: Replay Both Mocks with Zero Expectations

```java
import org.easymock.EasyMock;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertThrows;

class PaidOrderEasyMockInvalidTest {
    @Test
    void rejectsInvalidAmountBeforeCallingDependencies() {
        EmailConsentPort consents =
            EasyMock.createMock(EmailConsentPort.class);
        MailGateway mail =
            EasyMock.createMock(MailGateway.class);
        PaidOrderEmailService service =
            new PaidOrderEmailService(consents, mail);

        // Record zero expectations.
        EasyMock.replay(consents, mail);

        assertThrows(IllegalArgumentException.class,
            () -> service.notifyPaid(
                new PaidOrder("O-42", "C-7",
                    "buyer@example.test", 0L)
            ));

        EasyMock.verify(consents, mail);
    }
}
```

With ordinary EasyMock mocks, any unrecorded invocation on this branch is unexpected. `assertThrows` proves the service throws the expected exception type, while replaying/verifying the mocks ensures no interactions were permitted.

### Mockito: Use `verifyNoInteractions`

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verifyNoInteractions;

class PaidOrderMockitoInvalidTest {
    @Test
    void rejectsInvalidAmountBeforeCallingDependencies() {
        EmailConsentPort consents = mock(EmailConsentPort.class);
        MailGateway mail = mock(MailGateway.class);
        PaidOrderEmailService service =
            new PaidOrderEmailService(consents, mail);

        assertThrows(IllegalArgumentException.class,
            () -> service.notifyPaid(
                new PaidOrder("O-42", "C-7",
                    "buyer@example.test", 0L)
            ));

        verifyNoInteractions(consents, mail);
    }
}
```

Here **no stub** for `consents.allowed(...)` is needed: the dependency is never called. If you put stubs in `@BeforeEach` for all Mockito tests, `STRICT_STUBS` mode reports `UnnecessaryStubbingException` for the unused stub on the invalid branch. In EasyMock, if you record an `allowed(...)` expectation and the SUT rejects before calling it, `EasyMock.verify` reports an unmet expectation.

The test-design conclusion is identical in both frameworks: **only configure behavior needed for the specific scenario**.

## 8. Gateway Throws Exception: `expectLastCall().andThrow` vs. `doThrow`

A `void` method cannot be passed directly into `when(...)` or `EasyMock.expect(...)` as a value-returning expression. We must compare the two error-stubbing approaches properly:

```java
final class MailGatewayUnavailableException
        extends RuntimeException {
    MailGatewayUnavailableException(String message) {
        super(message);
    }
}
```

### EasyMock: Record `void` Call Then `andThrow`

```java
import org.easymock.EasyMock;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertThrows;

class PaidOrderEasyMockFailureTest {
    @Test
    void propagatesMailGatewayFailure() {
        EmailConsentPort consents =
            EasyMock.createMock(EmailConsentPort.class);
        MailGateway mail =
            EasyMock.createMock(MailGateway.class);
        PaidOrderEmailService service =
            new PaidOrderEmailService(consents, mail);
        PaidOrder order = new PaidOrder(
            "O-42", "C-7", "buyer@example.test", 200_000L
        );
        OutgoingEmail expected = new OutgoingEmail(
            "buyer@example.test", "Xác nhận thanh toán",
            "Đơn O-42 đã thanh toán 200000 VND"
        );

        EasyMock.expect(consents.allowed("C-7"))
            .andReturn(true);
        mail.send(expected);
        EasyMock.expectLastCall().andThrow(
            new MailGatewayUnavailableException("Mail unavailable")
        );
        EasyMock.replay(consents, mail);

        assertThrows(MailGatewayUnavailableException.class,
            () -> service.notifyPaid(order));

        EasyMock.verify(consents, mail);
    }
}
```

### Mockito: `doThrow(...).when(mock).voidMethod(...)`

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.doThrow;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

class PaidOrderMockitoFailureTest {
    @Test
    void propagatesMailGatewayFailure() {
        EmailConsentPort consents = mock(EmailConsentPort.class);
        MailGateway mail = mock(MailGateway.class);
        PaidOrderEmailService service =
            new PaidOrderEmailService(consents, mail);
        PaidOrder order = new PaidOrder(
            "O-42", "C-7", "buyer@example.test", 200_000L
        );
        OutgoingEmail expected = new OutgoingEmail(
            "buyer@example.test", "Xác nhận thanh toán",
            "Đơn O-42 đã thanh toán 200000 VND"
        );

        when(consents.allowed("C-7")).thenReturn(true);
        doThrow(new MailGatewayUnavailableException("Mail unavailable"))
            .when(mail).send(expected);

        assertThrows(MailGatewayUnavailableException.class,
            () -> service.notifyPaid(order));

        verify(mail).send(expected);
    }
}
```

| Intent | EasyMock | Mockito |
| --- | --- | --- |
| Dependency returns normal value | `expect(call).andReturn(value)` | `when(call).thenReturn(value)` |
| Dependency throws from value-returning method | `expect(call).andThrow(exception)` | `when(call).thenThrow(exception)` |
| Dependency throws from `void` method | `voidCall(); expectLastCall().andThrow(exception)` | `doThrow(exception).when(mock).voidCall()` |
| Dependency `void` succeeds | `voidCall(); expectLastCall().once()` | Usually unstubbed; `verify(...)` afterward |

**Limitation of the test:** it only proves the service propagates the error when the simulated gateway throws an exception. It does not prove whether a real email was or was not received. If a provider times out after actually accepting the request, the application needs a dedicated retry/idempotency policy; never infer from an exception that the email was definitely not sent.

## 9. Argument Matchers: Same Intent, Different Syntax

Both frameworks provide matchers to specify only important conditions rather than exact arguments. However, **matchers are framework-specific APIs**.

| Case | EasyMock | Mockito |
| --- | --- | --- |
| Value equality | `EasyMock.eq(value)` | `Mockito.eq(value)` |
| Any object of matching type | `EasyMock.anyObject(Type.class)` | `Mockito.any(Type.class)` |
| Any matching string | `EasyMock.anyString()` | `Mockito.anyString()` |
| Custom business condition | `EasyMock.reportMatcher(...)` or dedicated matcher | `Mockito.argThat(predicate)` |
| Capture actual argument | `EasyMock.capture(capture)` | `ArgumentCaptor.capture()` |

Do not pass Mockito matchers directly into EasyMock calls or vice versa. Each framework uses its own matcher-recording stack for argument comparison; mixing APIs causes hard-to-diagnose failures.

### Shared Rule: Use Matchers for All Parameters of an Invocation

Suppose an SMS port has the signature:

```java
interface SmsPort {
    void send(String phone, String text);
}
```

To fix the phone number while ignoring the body:

```java
// EasyMock (record phase):
sms.send(EasyMock.eq("+84901234567"), EasyMock.anyString());
EasyMock.expectLastCall().once();

// Mockito (after running SUT):
verify(sms).send(
    org.mockito.ArgumentMatchers.eq("+84901234567"),
    org.mockito.ArgumentMatchers.anyString()
);
```

These two snippets are **alternatives in separate tests**, assuming `sms` is a mock from the corresponding framework. If one parameter uses a matcher, all remaining parameters of that invocation must also use matchers; never mix raw literals with matchers like this:

```java
// Wrong: mixing literal and matcher in the same invocation:
// sms.send("+84901234567", EasyMock.anyString());
// verify(sms).send("+84901234567", anyString());
```

**Do not use `anyString()` just to make tests pass.** If the phone number is part of the business contract, compare it accurately; if the message body also matters, capture or assert the body instead of ignoring it.

## 10. Capturing the Same Argument in EasyMock and Mockito

In the initial example, `OutgoingEmail` is a small three-field record, so comparing the whole object via `equals` is sensible. However, if it later gains a `traceId` or timestamp outside the test's requirements, full-object verification becomes too tight.

Suppose the test only needs to protect **recipient address, subject, and business body**. We can use a capture tool.

### EasyMock `Capture<T>`: Capture During the Record Phase

```java
import org.easymock.Capture;
import org.easymock.EasyMock;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

class PaidOrderEasyMockCaptureTest {
    @Test
    void capturesBusinessFields() {
        EmailConsentPort consents =
            EasyMock.createMock(EmailConsentPort.class);
        MailGateway mail =
            EasyMock.createMock(MailGateway.class);
        PaidOrderEmailService service =
            new PaidOrderEmailService(consents, mail);

        Capture<OutgoingEmail> captured = EasyMock.newCapture();

        EasyMock.expect(consents.allowed("C-7")).andReturn(true);
        mail.send(EasyMock.capture(captured));
        EasyMock.expectLastCall().once();
        EasyMock.replay(consents, mail);

        assertTrue(service.notifyPaid(
            new PaidOrder("O-42", "C-7",
                "buyer@example.test", 200_000L)
        ));
        EasyMock.verify(consents, mail);

        OutgoingEmail actual = captured.getValue();
        assertEquals("buyer@example.test", actual.to());
        assertEquals("Xác nhận thanh toán", actual.subject());
        assertEquals("Đơn O-42 đã thanh toán 200000 VND",
                     actual.body());
    }
}
```

`Capture<T>` is created before replay; `EasyMock.capture(captured)` acts as a matcher recording the argument when the matching invocation happens. `getValue()` is called after the SUT runs to inspect the captured object.

### Mockito `ArgumentCaptor<T>`: Capture During the Verify Phase

```java
import org.junit.jupiter.api.Test;
import org.mockito.ArgumentCaptor;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

class PaidOrderMockitoCaptureTest {
    @Test
    void capturesBusinessFields() {
        EmailConsentPort consents = mock(EmailConsentPort.class);
        MailGateway mail = mock(MailGateway.class);
        PaidOrderEmailService service =
            new PaidOrderEmailService(consents, mail);

        when(consents.allowed("C-7")).thenReturn(true);

        assertTrue(service.notifyPaid(
            new PaidOrder("O-42", "C-7",
                "buyer@example.test", 200_000L)
        ));

        ArgumentCaptor<OutgoingEmail> captured =
            ArgumentCaptor.forClass(OutgoingEmail.class);
        verify(mail).send(captured.capture());

        OutgoingEmail actual = captured.getValue();
        assertEquals("buyer@example.test", actual.to());
        assertEquals("Xác nhận thanh toán", actual.subject());
        assertEquals("Đơn O-42 đã thanh toán 200000 VND",
                     actual.body());
    }
}
```

Key distinction to remember:

- **EasyMock:** capture is **declared when recording expectations**; after replay, call the SUT and then read the data.
- **Mockito:** capture usually happens in **`verify` after the SUT runs**; then read the data.

For multiple calls, EasyMock can use `newCapture(CaptureType.ALL)` to retain multiple values; Mockito uses `ArgumentCaptor.getAllValues()` after `verify(mock, times(n))`. Both require clarity on which call counts truly belong to the contract; do not enforce ordering of independent messages if the service is allowed to process them in parallel.

**Caveat:** captors typically hold a reference to the passed object rather than automatically snapshotting an immutable copy at invocation time. With a mutable DTO modified after the call, the value read later may reflect the mutated state. Prefer immutable records/value objects, or snapshot required fields at call time via an appropriate callback/answer.

## 11. Call Counts: Pre-Recorded Expectations vs. Post-Execution Verification

A common mistake when translating from EasyMock to Mockito is forgetting call counts.

### EasyMock

```java
// Each snippet below is a separate record expectation option:
EasyMock.expect(consents.allowed("C-7"))
    .andReturn(true).once();

// If the contract truly requires two calls:
EasyMock.expect(consents.allowed("C-7"))
    .andReturn(true).times(2);
```

These two snippets are **illustrative variants**, not two expectations to declare together in one test for the same method/arguments with conflicting counts. For `void` methods, call the method in record and then use `expectLastCall().times(n)`.

### Mockito

```java
// Stubbing once: can still serve multiple matching invocations.
when(consents.allowed("C-7")).thenReturn(true);

// After SUT runs:
verify(consents, times(2)).allowed("C-7");
```

In Mockito, `thenReturn(true)` **does not limit** the method to being called only once. `times(2)` is a constraint enforced by verification. A test that only stubs without verifying call counts will still pass if the SUT queries consent twice, as long as other assertions do not catch it.

In EasyMock, expected counts are typically part of the expectation checked by `verify(...)`, and excess calls can fail immediately during replay. **Do not carry over the habit of "every call must be counted" from EasyMock into Mockito when the count is not part of the business contract.**

For example, a service might cache consent or batch requests, changing the number of reads while outcomes and sending permissions stay right. The test should then protect that **nothing is sent without consent**, rather than forcing `allowed(...)` to always be called once unless query cost or rate limits require it.

## 12. Checking Order: EasyMock Strict Mock vs. Mockito `InOrder`

In this scenario, an **important rule** is not sending email **before** checking consent. If requirements genuinely demand verifying call order across ports, use each framework's dedicated tool.

### EasyMock: Strict Control Across Multiple Mocks

```java
import org.easymock.EasyMock;
import org.easymock.IMocksControl;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertTrue;

class PaidOrderEasyMockOrderTest {
    @Test
    void checksConsentBeforeSending() {
        IMocksControl control = EasyMock.createStrictControl();
        EmailConsentPort consents =
            control.createMock(EmailConsentPort.class);
        MailGateway mail = control.createMock(MailGateway.class);

        PaidOrder paid = new PaidOrder(
            "O-42", "C-7", "buyer@example.test", 200_000L
        );
        OutgoingEmail expected = new OutgoingEmail(
            "buyer@example.test", "Xác nhận thanh toán",
            "Đơn O-42 đã thanh toán 200000 VND"
        );

        // Record in expected order on the same strict control.
        EasyMock.expect(consents.allowed("C-7")).andReturn(true);
        mail.send(expected);
        EasyMock.expectLastCall().once();

        control.replay();

        assertTrue(
            new PaidOrderEmailService(consents, mail).notifyPaid(paid)
        );
        control.verify();
    }
}
```

When order must be verified across **multiple mocks**, creating them through a single strict `IMocksControl` groups expectations under one ordering controller. A standalone `createStrictMock(Type.class)` is also useful when strict ordering is only needed on a single mock.

### Mockito: `InOrder` After Running the SUT

```java
import org.junit.jupiter.api.Test;
import org.mockito.InOrder;

import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.Mockito.inOrder;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

class PaidOrderMockitoOrderTest {
    @Test
    void checksConsentBeforeSending() {
        EmailConsentPort consents = mock(EmailConsentPort.class);
        MailGateway mail = mock(MailGateway.class);
        when(consents.allowed("C-7")).thenReturn(true);

        assertTrue(new PaidOrderEmailService(consents, mail)
            .notifyPaid(new PaidOrder(
                "O-42", "C-7", "buyer@example.test", 200_000L
            )));

        InOrder order = inOrder(consents, mail);
        order.verify(consents).allowed("C-7");
        order.verify(mail).send(new OutgoingEmail(
            "buyer@example.test", "Xác nhận thanh toán",
            "Đơn O-42 đã thanh toán 200000 VND"
        ));
    }
}
```

**Do not enable order checking by default in every test.** EasyMock's `createMock` is not strict on order; Mockito's regular `verify` does not impose ordering constraints either. If two independent operations can swap places without changing external behavior, enforcing `InOrder`/strict control makes tests brittle on refactoring.

In the consent example, checking consent **before sending** carries business meaning, yet the consent-denied test already protects that the gateway is never called. Not every suite needs an extra `InOrder` test if existing tests already cover the risk.

## 13. Strictness: Unexpected Calls vs. Unused Stubs

The two frameworks differ in what "strict" means:

| Situation | Ordinary EasyMock Mock | Ordinary Mockito Mock |
| --- | --- | --- |
| SUT calls undeclared method | Usually reports unexpected invocation during replay | Usually returns default answer / `void` no-ops |
| Recorded required expectation never occurs | `verify(mock)` catches missing call | If only stubbed without verify, default Mockito does not flag missing call |
| Stub configured but unused by SUT | Unmet expectation if required | `STRICT_STUBS` reports `UnnecessaryStubbingException` in managed Mockito sessions |
| Called arguments differ from configured ones | Unexpected call or missing expectation | Can return default; `STRICT_STUBS` can detect `PotentialStubbingProblem` in some contexts |
| Checking auxiliary calls outside contract | Easily constrained by recorded expectations | Choose `verify`/`verifyNoMoreInteractions` per contract |

### Mockito `STRICT_STUBS` Does Not Turn Mockito into EasyMock

With JUnit 5:

```java
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.junit.jupiter.MockitoExtension;
import org.mockito.junit.jupiter.MockitoSettings;
import org.mockito.quality.Strictness;

@ExtendWith(MockitoExtension.class)
@MockitoSettings(strictness = Strictness.STRICT_STUBS)
class StrictMockitoExampleTest {
    // @Mock fields and @Test methods...
}
```

`STRICT_STUBS` detects unused stubs and certain argument mismatches, and assists auto-verification of stub-matched calls when using `verifyNoMoreInteractions`. It **does not** mean every unstubbed method immediately becomes an error like an EasyMock default mock.

For example, in the `consent=false` branch, you must still keep `verifyNoInteractions(mail)` in Mockito even with strict stubs enabled. Otherwise, an unstubbed `mail.send(...)` call would not fail the test through strictness policy alone.

### EasyMock Nice Mock Is Not Equivalent to Mockito `lenient`

`EasyMock.createNiceMock(Type.class)` relaxes strictness toward unrecorded calls, typically returning default values. It is a choice that **changes behavior on unexpected calls**.

`Mockito.lenient().when(...).thenReturn(...)` mainly relaxes **strict stubbing checks for that stubbing**, without making mocked methods call real implementations or altering the entire verification policy.

Do not switch all EasyMock tests to nice mocks or all Mockito tests to lenient just to "silence errors." Issues such as invalid requests, calling the wrong port, or missing negative verification must be handled according to the contract.

## 14. Without Expectations, Which Negative Check Does Mockito Need?

Compare three easily confused requirements:

| Contract | Ordinary EasyMock | Mockito |
| --- | --- | --- |
| No method on `mail` may be called | Record no expectations, `replay`, and `verify` | `verifyNoInteractions(mail)` |
| `send(...)` must not be called with any email, though auxiliary methods may be | May need to record allowed auxiliary methods | `verify(mail, never()).send(any())` |
| No other interactions besides verified calls | Record only allowed calls | `verifyNoMoreInteractions(mail)` after relevant `verify` calls |

Distinctions:

- `verifyNoInteractions(mail)`: fails if the mock recorded **any** invocation.
- `verify(mail, never()).send(any())`: forbids only `send` calls matching the matcher; other methods may still be called.
- `verifyNoMoreInteractions(mail)`: does not forbid already-verified invocations; checks whether any **unverified calls** remain.

If you need to check that no SMS/email was sent while still allowing port status queries, `never().send(...)` may fit better than `verifyNoInteractions`. If the requirement is "before consent, do not touch the gateway at all," `verifyNoInteractions` is clearer.

In EasyMock, do not record lots of auxiliary expectations just to force a test to describe every internal detail. In Mockito, likewise avoid adding `verifyNoMoreInteractions` to every test out of old habit; each negative verification must have a **business reason**.

## 15. When Migrating EasyMock to Mockito, Don't Just Look Up Equivalent APIs

A sound migration process:

1. **Read the scenario in plain words:** what are the inputs, outputs, and which dependencies may or must not be called?
2. **Identify the real SUT:** do not replace the service with a mock just because the old test file has many expectations.
3. **Classify EasyMock expectations:** which supply data to the SUT, which guard critical interactions, and which merely mirror implementation details?
4. **Convert data-returning expectations into Mockito stubs:** `expect(...).andReturn(...)` → `when(...).thenReturn(...)`.
5. **Convert `void` expectations into `verify` or `doThrow` when errors are needed:** not every `void` method needs upfront stubbing.
6. **Remove `replay`:** Mockito has no ordinary record/replay state machine.
7. **Place `verify` after running the SUT:** verify contractual interactions; especially add `verifyNoInteractions` on branches forbidding sending.
8. **Keep only necessary counts/ordering:** `times(n)`, `InOrder` if genuinely required by business rules.
9. **Do not hide bugs with overly broad matchers or blanket `lenient`:** preserve critical recipient, consent, and content criteria.
10. **Update the JUnit 5 lifecycle:** use `MockitoExtension`/`@Mock` or direct mock creation; avoid double-initializing annotations.

### Example of a Broken Migration

```java
// Old EasyMock: consent-denied branch did not record mail.send(...).
// When the mail port is called outside expectations, EasyMock usually fails.

// TOO-WEAK Mockito translation:
when(consents.allowed("C-7")).thenReturn(false);
assertFalse(service.notifyPaid(paid));
// Missing verifyNoInteractions(mail).
```

### Contract-Faithful Migration

```java
when(consents.allowed("C-7")).thenReturn(false);

assertFalse(service.notifyPaid(paid));
verifyNoInteractions(mail);
```

Both snippets sit inside a test where `consents`, `mail`, `service`, and `paid` are declared as in earlier sections. The extra verification line is crucial because Mockito's default behavior does not automatically turn an unstubbed `void` call into a failure.

## 16. Other Traps When Comparing the Two Libraries

| Trap | Why Does It Mislead? | How to Avoid |
| --- | --- | --- |
| Forgetting `EasyMock.replay` | SUT calls mock while still in record mode | Always follow record → replay → act → verify |
| Forgetting `EasyMock.verify` | Unmet expectations may go undetected at test end | Verify mock/control after calling SUT |
| Calling `EasyMock.expect` on a `void` method | `void` methods return no value | Record invocation, then `expectLastCall` |
| Stubbing `void` methods in Mockito just to "look like EasyMock" | Unnecessary for normal `void` mocks | Stub only for simulated errors/side effects; verify afterward |
| Omitting `verifyNoInteractions` when translating denial branches | Mockito silently accepts `void` calls | Write negative verification per contract |
| Using `createNiceMock` or `lenient()` to suppress all errors | Can hide calling the wrong dependency | Fix expectations/stubs/matchers and test design |
| Comparing full records with random metadata | Unrelated changes break tests | Use captors and assert business fields |
| Using `any()` for email recipient/body without assertions | Could send to the wrong person | Compare exact values or capture |
| Verifying every consent call to lock implementation | Caching/batching refactors break tests | Verify call counts only when count is contractual |
| Using strict ordering for independent operations | Valid reordering fails tests | Use `InOrder`/strict control only when order is required |
| Using mocks to claim email was delivered | Mocks do not call real providers | Write separate adapter/contract/integration tests |
| Mixing EasyMock and Mockito tests with colliding static imports | Easy to confuse `verify`, `eq`, `capture` | Separate classes/files and qualify imports clearly |
| Using `reset(mock)` to reuse test doubles across tests | Clears history/stubs, hiding weak test isolation | Create fresh mocks per test |
| Assuming EasyMock `createMock` and Mockito `mock` have identical strictness | Unexpected calls are handled differently | Compare via contract; add explicit verification intentionally |

### Advice on Project Dependencies

JUnit 5 can run EasyMock and Mockito tests in the same project if test dependencies are compatible—for example, `junit-jupiter`, `org.easymock:easymock`, and `org.mockito:mockito-core` (plus `mockito-junit-jupiter` when using `MockitoExtension`). Choose versions compatible with your Java runtime and dependency management/BOM; **do not mix arbitrary versions just to make examples compile**.

The test classes in this lesson are shown **separately** for clarity of comparison. Put them in separate test files or in the same test package sharing one model; avoid redeclaring `PaidOrder`, `OutgoingEmail`, `MailGateway`, and `PaidOrderEmailService` multiple times in the same package.

## 17. Checklist Before Choosing or Switching Frameworks

| Question | Decision to Make Explicit |
| --- | --- |
| What matters in the scenario? | Validation, consent, content, output, side effects |
| Which fake return values are needed? | `consents.allowed(...)` and gateway exception if applicable |
| Are there `void` methods? | `mail.send(...)` is recorded as an expectation in EasyMock, verified in Mockito |
| What **must not happen**? | No sending when `consent=false` or input is invalid |
| Must we check exactly once? | Only when preventing duplicates is part of the contract |
| Is call order required? | Only if consent is mandatory before send, not out of habit |
| Is data stable? | Immutable records → equals comparison; volatile metadata → captor |
| Are mocks reused between tests? | Create separately per test; do not reset for reuse |
| Does the test call a real provider? | Unit tests do not; adapter/integration tests belong in a separate layer |
| When migrating EasyMock to Mockito, is negative verification missing? | Add `verifyNoInteractions`/`never` with matching scope |

**General rule:** EasyMock expresses "before running, which calls do I expect?"; Mockito expresses "I stub dependency inputs, run the SUT, and then verify what mattered." Neither library decides what is business-critical on behalf of the test author.

## 18. Self-Check Questions

**Question 1.** Why does EasyMock have a `replay` step while Mockito usually does not?

**Answer:** EasyMock records expectations before execution and then switches mocks from record mode to replay mode; Mockito does not use that two-state cycle in ordinary mock/stub/verify usage.

**Question 2.** For the `void` method `MailGateway.send(...)`, how do the two frameworks configure one successful send?

**Answer:** EasyMock invokes `mail.send(expected)` during record followed by `expectLastCall().once()`; Mockito usually needs no void stub and just calls `verify(mail).send(expected)` after running the service.

**Question 3.** Why is translating an EasyMock test with no mail-sending expectation into a Mockito test with only `assertFalse(result)` insufficient?

**Answer:** Because Mockito mocks allow unstubbed `void` calls by default; the service could send an email and still return `false` while the assertion passes. `verifyNoInteractions(mail)` is needed to protect the "do not send" requirement.

**Question 4.** Can `EasyMock.createNiceMock(...)` be treated as equivalent to `Mockito.lenient()`?

**Answer:** No. Nice mocks alter how EasyMock handles unexpected calls; Mockito's lenient stubbing relaxes checks related to stub usage, which is not the same policy.

**Question 5.** When are EasyMock's `Capture<OutgoingEmail>` and Mockito's `ArgumentCaptor<OutgoingEmail>` better than `equals()` comparison?

**Answer:** When objects contain volatile metadata or tests need field-by-field assertions on business properties. EasyMock declares capture during record, whereas Mockito usually captures during verify.

**Question 6.** Does `when(consents.allowed("C-7")).thenReturn(true)` guarantee Mockito allows only a single call?

**Answer:** No. Stubbing does not cap the number of invocations. When call count matters, use `verify(consents, times(n)).allowed("C-7")`.

**Question 7.** Should every EasyMock strict-order test be converted to Mockito `InOrder`?

**Answer:** Not by default. Keep ordering constraints only when order is contractual. If independent operations can validly swap order, `InOrder` makes tests brittle.

**Question 8.** Can unit tests using EasyMock or Mockito prove an email was read by the customer?

**Answer:** No. They prove how the service called a simulated port. Sending, delivery, and reading must be verified via contract/integration tests or real provider signals.

**Key Takeaways:** For **the same scenario** (consent → build email → send), EasyMock expresses expectations through `expect`/`expectLastCall` → `replay` → `verify`; Mockito expresses simulated inputs through `when` → run SUT → `verify`/`ArgumentCaptor`. The most notable difference is that **EasyMock typically rejects unrecorded calls**, whereas ordinary Mockito **allows unstubbed calls** and requires explicit negative verification when "must not send" is a requirement. Preserve the business contract when switching libraries without mechanically copying strictness, counts, or internal ordering. A good test is not the one with the most expectations, but the one that catches business bugs accurately while staying resilient during refactoring.
