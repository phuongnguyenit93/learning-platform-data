# `verify` and the Meaning of One Default Invocation

## 1. Why Verify Interactions?

In **Java unit tests**, Mockito replaces dependencies such as repositories, email gateways, or HTTP clients with **mocks**. We typically use `when(...).thenReturn(...)` to specify **what a dependency returns** (*stubbing*) and `verify(...)` to confirm **how the unit under test called its dependency** (*interaction verification*).

For example, when sending an approved invoice, the business requirement might be to **send exactly one email**. If the service sends it twice, the customer could receive duplicate notifications. In that case, the number of calls to the mail gateway is behavior worth verifying.

Mockito provides the basic syntax:

~~~java
verify(mailGateway).sendInvoice("lan@example.com", "INV-42");
~~~

**Exact meaning:** among the interactions recorded on `mailGateway`, Mockito expects the call `sendInvoice("lan@example.com", "INV-42")` to occur **exactly once**.

The syntax above is equivalent to:

~~~java
verify(mailGateway, times(1))
    .sendInvoice("lan@example.com", "INV-42");
~~~

This is the **default rule of `verify(mock)`**, not the default rule for all operations in Mockito. An unstubbed call may return a default value; whereas `verify` does not configure a return value, but checks the history of calls to the mock.

## 2. What Does `verify(mock)` Check?

Consider a simple interface:

~~~java
interface MailGateway {
    void sendInvoice(String email, String invoiceId);
}
~~~

If `mailGateway` is a mock, the following scenarios produce different outcomes:

| Interactions that occurred before verification | `verify(mailGateway).sendInvoice("lan@example.com", "INV-42")` | Explanation |
| --- | --- | --- |
| No calls | Fails | Missing the expected call. |
| Called once with exact arguments | Succeeds | Exactly one matching interaction. |
| Called twice with exact arguments | Fails | More than one matching interaction. |
| Called once with a different email | Fails | No call matches both arguments. |
| Called once with exact arguments and once with different arguments | Succeeds for this verification | `verify` counts calls **matching the condition**, and does not forbid all other calls by default. |

**Two distinctions to keep in mind:**

1. **Exactly once for the described call**, including the method name and argument matching condition, **not** "the mock may only have one single interaction in total."
2. `verify(...)` must run **after the service's action**. The verification expression itself performs no business logic and does not replace an actual call that occurred.

Mockito uses `equals(...)` to match concrete arguments in the usual way. If a parameter is a complex object, we can use `eq(...)`, `argThat(...)`, or `ArgumentCaptor`; however, there is no need to add matchers when passing full concrete values is already clear enough.

## 3. Self-Contained Example: A Service That Sends an Invoice Exactly Once

We build `InvoiceDispatchService` with three collaborators:

- `InvoiceRepository` looks up an invoice by invoice ID.
- `MailGateway` performs the invoice sending operation.
- `AuditTrail` records the event that sending was requested.

In a **unit test**, all three are mocks. `InvoiceDispatchService` remains the real object containing the business rule: only send an approved invoice; if the invoice is missing or not yet approved, do not send an email.

The example uses Java 17, JUnit Jupiter, and Mockito. In the `pom.xml` of a Maven project already configured to run JUnit 5, the test dependencies can be declared as:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.junit.jupiter</groupId>
        <artifactId>junit-jupiter</artifactId>
        <version>5.11.4</version>
        <scope>test</scope>
    </dependency>
    <dependency>
        <groupId>org.mockito</groupId>
        <artifactId>mockito-junit-jupiter</artifactId>
        <version>5.15.2</version>
        <scope>test</scope>
    </dependency>
</dependencies>
~~~

These are pinned illustrative versions, not a claim about the latest release. Use compatible dependencies and a test runner according to your actual project configuration.

Create the file `src/test/java/demo/InvoiceDispatchServiceTest.java`:

~~~java
package demo;

import java.util.Optional;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

@ExtendWith(MockitoExtension.class)
class InvoiceDispatchServiceTest {

    record Invoice(String id, String recipient, boolean approved) {}

    interface InvoiceRepository {
        Optional<Invoice> findById(String invoiceId);
    }

    interface MailGateway {
        void sendInvoice(String recipient, String invoiceId);
    }

    interface AuditTrail {
        void recordSent(String invoiceId);
    }

    static final class InvoiceDispatchService {
        private final InvoiceRepository repository;
        private final MailGateway mail;
        private final AuditTrail audit;

        InvoiceDispatchService(InvoiceRepository repository,
                               MailGateway mail,
                               AuditTrail audit) {
            this.repository = repository;
            this.mail = mail;
            this.audit = audit;
        }

        void dispatch(String invoiceId) {
            Invoice invoice = repository.findById(invoiceId)
                .orElseThrow(() ->
                    new IllegalArgumentException("Invoice not found"));

            if (!invoice.approved()) {
                throw new IllegalStateException(
                    "Invoice not yet approved");
            }

            mail.sendInvoice(invoice.recipient(), invoice.id());
            audit.recordSent(invoice.id());
        }
    }

    @Mock InvoiceRepository repository;
    @Mock MailGateway mail;
    @Mock AuditTrail audit;

    @Test
    void approvedInvoiceTriggersExactlyOneMailSend() {
        Invoice invoice =
            new Invoice("INV-42", "lan@example.com", true);
        when(repository.findById("INV-42"))
            .thenReturn(Optional.of(invoice));

        InvoiceDispatchService service =
            new InvoiceDispatchService(repository, mail, audit);

        // Act: run the real service.
        service.dispatch("INV-42");

        // By default, verify(...) is times(1).
        verify(mail).sendInvoice("lan@example.com", "INV-42");
        // Write times(1) explicitly when the count is the focus for readability.
        verify(audit, times(1)).recordSent("INV-42");
    }

    @Test
    void unapprovedInvoiceDoesNotContactOutgoingPorts() {
        Invoice invoice =
            new Invoice("INV-43", "minh@example.com", false);
        when(repository.findById("INV-43"))
            .thenReturn(Optional.of(invoice));

        InvoiceDispatchService service =
            new InvoiceDispatchService(repository, mail, audit);

        assertThrows(IllegalStateException.class,
            () -> service.dispatch("INV-43"));

        verifyNoInteractions(mail, audit);
    }

    @Test
    void missingInvoiceDoesNotSendAnything() {
        when(repository.findById("INV-404"))
            .thenReturn(Optional.empty());

        InvoiceDispatchService service =
            new InvoiceDispatchService(repository, mail, audit);

        assertThrows(IllegalArgumentException.class,
            () -> service.dispatch("INV-404"));

        verifyNoInteractions(mail, audit);
    }
}
~~~

Notable points in this example:

- `@ExtendWith(MockitoExtension.class)` creates the `@Mock` fields for each JUnit Jupiter test.
- `when(repository.findById(...))` **stubs input data** for the service. This does not verify whether a real repository can find the invoice in a database.
- `service.dispatch(...)` **executes the real logic**; mocks only stand at the dependency boundaries.
- `verify(mail).sendInvoice(...)` confirms **exactly one** email send for the right invoice and recipient.
- `verify(audit, times(1))` shows the explicit form of the invocation count.
- `verifyNoInteractions(mail, audit)` in the error branches confirms the two side-effecting ports are **not touched at all**.

With Maven Surefire supporting JUnit Jupiter, run:

~~~powershell
mvn -Dtest=InvoiceDispatchServiceTest test
~~~

The expected result is **3 tests discovered, 0 failures, 0 errors**. The examples here do not send real emails or write real audit records; they only verify calls to mocks.

## 4. When It Is Not Just One Call: `times(n)` and `never()`

`verify(mock)` equals `verify(mock, times(1))`, and Mockito has other modes:

| Syntax | Meaning | When appropriate |
| --- | --- | --- |
| `verify(mock).method(args)` | Exactly **1** matching call. | Requirement to perform an action once. |
| `verify(mock, times(1)).method(args)` | Equivalent to the default form, emphasizing the count. | When you want to make the counting condition explicit. |
| `verify(mock, times(2)).method(args)` | Exactly **2** matching calls. | Logic intentionally sends twice or has an explicit invocation limit. |
| `verify(mock, never()).method(args)` | Exactly **0** matching calls. | A specific behavior must not happen. |
| `verify(mock, times(0)).method(args)` | Equivalent to `never()`. | Used when expressing that the required count is 0. |
| `verify(mock, atLeastOnce()).method(args)` | At least one matching call. | Only the existence of the call is required, not the exact count. |
| `verify(mock, atMost(2)).method(args)` | At most two matching calls. | When the contract specifies an upper bound, not requiring strictly 1 or 2. |

On a mock without stubbing, a `void` method by default causes no real effect but is still recorded:

~~~java
MailGateway mail = mock(MailGateway.class);

mail.sendInvoice("lan@example.com", "INV-42");
mail.sendInvoice("lan@example.com", "INV-42");

verify(mail, times(2))
    .sendInvoice("lan@example.com", "INV-42");
~~~

Here `verify(mail).sendInvoice(...)` will **fail**, because there are two matching calls, not one. Only `times(2)` matches the history that actually occurred.

However, **do not change `times(1)` to `times(2)` just to make the test green**. If the business requirement is not to send duplicate notifications, you must fix the service to avoid calling twice. Verification should reflect the contract, not chase a buggy implementation.

## 5. Arguments Are Part of the Counting Condition

Suppose a mock has recorded:

~~~java
mail.sendInvoice("lan@example.com", "INV-42");
mail.sendInvoice("minh@example.com", "INV-43");
~~~

Then:

~~~java
verify(mail).sendInvoice("lan@example.com", "INV-42");
verify(mail).sendInvoice("minh@example.com", "INV-43");
~~~

Both statements pass, because **each argument combination occurs exactly once**. At this point the mock has received two interactions, but neither interaction matches the condition of each `verify` twice.

If you want to check a group of calls, you can use argument matchers:

~~~java
verify(mail, times(2))
    .sendInvoice(anyString(), anyString());
~~~

The snippet above counts `sendInvoice` calls with two **non-`null`** string arguments, without checking the exact email or invoice ID. `anyString()` is a typed matcher and typically does not match `null`. If you also need to check `null` values, choose a matcher that fits the contract.

When using a matcher for one argument, **all arguments in the same call must be matchers**:

~~~java
verify(mail).sendInvoice(
    eq("lan@example.com"), anyString());

// WRONG: mixing a literal and a matcher in the same call.
// verify(mail).sendInvoice("lan@example.com", anyString());
~~~

If the recipient or invoice ID has business significance, prefer concrete arguments or `eq(...)` to prevent an overly broad stub or verification from hiding bugs where wrong data is passed.

## 6. Distinguishing `never()`, `verifyNoInteractions()`, and `verifyNoMoreInteractions()`

Three checks that are easily confused:

### `never()`: forbids a pattern of calls matching a condition

~~~java
verify(mail, never())
    .sendInvoice("minh@example.com", "INV-43");
~~~

This statement confirms **there was no call** with that exact pair of arguments. It **does not forbid** `mail.sendInvoice("lan@example.com", "INV-42")` or another method on the same mock.

### `verifyNoInteractions(mock)`: forbids all interactions

~~~java
verifyNoInteractions(mail);
~~~

If the mock received any actual interaction, this check will fail. This is the right choice for error branches where the service **must not call the mail gateway at all**, regardless of parameters.

### `verifyNoMoreInteractions(mock)`: forbids remaining unverified interactions

~~~java
verify(mail).sendInvoice("lan@example.com", "INV-42");
verifyNoMoreInteractions(mail);
~~~

After verifying the send above, the second statement requires **no unverified interactions remain** with `mail`. If the service also called another method on the same mock, it can cause the test to fail.

**Design warning:** `verifyNoMoreInteractions(...)` often makes tests brittle. Adding logging, telemetry, or another valid operation to the gateway can break the test even though the business outcome has not changed. Use it only when **having no interactions outside the list is truly a commitment**.

## 7. One Default Call Does Not Mean "Must Verify Every Call"

Not every interaction with a mock is worth checking:

- **Should verify:** the service sends an email once, performs one debit, does not write data when validation fails, or passes the right payload across an integration port.
- **Usually no need to verify:** a repository getter being called strictly once if the test already checks the business result, non-effecting helper calls, or the order of two independent operations.
- **Prefer assertions:** when the unit under test returns a result or produces an observable state change, check the value/exception first; only add verification when the interaction itself is part of the requirement.

For example, `verify(repository).findById("INV-42")` may be syntactically valid, but if what the user cares about is that the invoice is sent once, verifying `mail` is far more valuable. Verifying every call couples the test to how the service is implemented, making it break easily after refactoring.

Do not overuse `InOrder`: the order of `repository.findById`, `mail.sendInvoice`, and `audit.recordSent` only needs to be verified if the business or technical contract requires a specific order.

## 8. When You Need to Inspect Sent Data: `ArgumentCaptor`

Suppose a port receives an object with multiple fields:

~~~java
record MailRequest(String recipient,
                   String invoiceId,
                   String template) {}

interface MailRequestGateway {
    void send(MailRequest request);
}
~~~

If the test has run the real service and passed a request to the mock `mailRequestGateway`, `ArgumentCaptor` can be used to inspect the payload:

~~~java
ArgumentCaptor<MailRequest> captor =
    ArgumentCaptor.forClass(MailRequest.class);

verify(mailRequestGateway).send(captor.capture());

MailRequest sent = captor.getValue();
assertEquals("lan@example.com", sent.recipient());
assertEquals("INV-42", sent.invoiceId());
assertEquals("invoice-v1", sent.template());
~~~

In this snippet, `mailRequestGateway` and the sent data are assumed to be in a separate test; `ArgumentCaptor` and JUnit assertions need to be imported. `capture()` acts as a matcher during verification, while `getValue()` reads the actual argument.

If only a simple condition is needed, `verify(mailRequestGateway).send(expectedRecord)` may suffice because a Java `record` supports value-based `equals(...)`; do not add a captor mechanically. If an object has multi-field data that needs detailed failure messages, a captor and assertions with clear messages are usually easier to maintain.

## 9. Common Errors When Using `verify`

| Symptom | Cause to check | How to fix |
| --- | --- | --- |
| `Wanted but not invoked` | Service was not called, execution branch did not touch the mock, or service is using a different mock instance. | Construct the real service with the right mock, run the Act step, check branch conditions. |
| Error reporting too many calls, such as `TooManyActualInvocations` | Matching call occurred more than once, while `verify(mock)` requires one. | Compare against the contract; fix duplicate calls if the business requires strictly one. |
| Arguments do not match | Wrong email/ID or incorrect matcher condition. | Inspect the actual invocation; use concrete values, `eq(...)`, or a captor when needed. |
| `InvalidUseOfMatchersException` | Mixing matchers with literals in the same method call. | When using a matcher, wrap remaining arguments with matchers such as `eq(...)`. |
| `verifyNoInteractions(...)` fails | Mock received a call even though the test assumed the error branch does not touch dependencies. | Check execution flow; use `never()` only if forbidding one specific call. |
| `verifyNoMoreInteractions(...)` fails after refactoring | There is another unverified interaction, possibly not a business bug. | Keep this check only when committing that no other interactions occur. |
| Verify test passes but real integration fails | Mocks do not send real emails or write to a database; the test only checks fake call history. | Add integration/contract tests with the real adapter. |

`verify` is a verification step on a mock, **not** an action that produces a result. Do not execute `verify` before calling the unit under test thinking it will trigger the method to be checked.

## 10. Self-Check Practice

Try each of the following in turn with `InvoiceDispatchServiceTest`:

1. In the success test, change `verify(mail).sendInvoice(...)` to `verify(mail, times(1)).sendInvoice(...)` and confirm it has the same meaning.
2. Temporarily add an extra call `mail.sendInvoice("lan@example.com", "INV-42")` **after** `service.dispatch("INV-42")` but before verification. The default verification must fail due to two matching calls. Restore the clean test.
3. In the unapproved invoice branch, replace `verifyNoInteractions(mail, audit)` with `verify(mail, never()).sendInvoice(anyString(), anyString())` to see the difference between **not sending that kind of call** and **having no interactions at all**.
4. With a mock `mail` that received one call with the right email and one call with another email, check each argument pair with `verify(mail).sendInvoice(...)`; explain why both can pass.
5. Write a test using `ArgumentCaptor<MailRequest>` for a port receiving a request object; verify only **one** call and that the object has the exact properties required by the contract.

**Completion criteria:** the learner can explain that `verify(mock).method(args)` **defaults to `times(1)` for calls matching the condition**, knows when to choose `never()`, `verifyNoInteractions(...)`, or `verifyNoMoreInteractions(...)`, and does not turn every internal call into an assertion.

**Remember:** `verify` is most valuable when an interaction is an **observable business outcome at a dependency boundary**—such as sending exactly one notification or not writing on failure. Stub just enough to run the real service, verify only the necessary behavior, and let integration tests check whether the real adapter can perform that effect.
