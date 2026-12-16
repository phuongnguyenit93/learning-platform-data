# UnnecessaryStubbingException and Unused Declarations

## 1. Why can a test with passing assertions still fail?

When testing a Java service with Mockito, we often write:

~~~java
when(repository.findById("INV-42"))
    .thenReturn(Optional.of(invoice));
~~~

The statement above creates a **stubbing**: if the `repository` mock receives a matching `findById("INV-42")` call, it returns `Optional.of(invoice)`. Stubbing is **not** an actual business call to the repository; it merely prepares a response for a call that *might* happen.

Suppose a test only checks rejecting a blank invoice code. The service stops right at validation without calling `repository.findById(...)`. If the test still declares the stubbing above, Mockito can report:

~~~text
org.mockito.exceptions.misusing.UnnecessaryStubbingException:
Unnecessary stubbings detected.
Clean & maintainable test code requires zero unnecessary code.
...
~~~

The test may have run past `assertThrows(...)` successfully, yet **be marked as failed when Mockito checks strictness at the end of the test lifecycle**.

This is intentional behavior of **strict stubbing**: pointing out unused mock configurations, helping reduce excess setup, catching unexpected execution branches, and avoiding confusing tests.

In the **Lifecycle and Strictness** chapter, the goals of this lesson are:

- Understand the difference between **creating a stub** and **an actual call using the stub**.
- Recognize `UnnecessaryStubbingException` in JUnit Jupiter with `MockitoExtension`.
- Spot excess stubs in an individual test or a shared `@BeforeEach`.
- Fix the root cause by deleting, moving, or reorganizing stubbing before considering `lenient()`.
- Distinguish an *unused stub* from mismatched stub argument errors and verification failures.
- Keep unit tests focused on meaningful behavior rather than setting up and verifying every internal detail.

## 2. When is a stubbing considered "unused"?

A stub is normally counted as **used** when executed code invokes the method on the mock with arguments **matching the stubbing condition**. Appearing in the Arrange section is not enough.

| Situation | Is the stub used? | Notes |
| --- | --- | --- |
| Wrote `when(mock.load("A")).thenReturn(value)` and service calls `mock.load("A")` | Yes | The matching call received the stubbed response. |
| Stubbed `load("A")` but service never calls `load` | No | Can cause `UnnecessaryStubbingException`. |
| Stubbed `load("A")` but service only calls `load("B")` | Does not match stub A | Can trigger a stubbing argument mismatch error in strict mode; do not assume it is merely an "unused stub". |
| Test only calls `verify(mock).load("A")` while service never called it | No | Verification does not generate a business invocation. |
| Used `doReturn(value).when(mock).load("A")` with no matching call | No | Changing stubbing syntax does not make a stub necessary. |
| Created no stubs, only used mock for `verifyNoInteractions(...)` | No stubs to check | This is a valid test when the contract forbids interaction. |

**Do not equate** "unused mock" with "unused stub". Having `@Mock Repository repository` exist without being called is not necessarily an error. What Mockito warns about is that **a specific behavior declaration** was created that the test branch never needed.

Example:

~~~java
when(repository.findById("INV-42"))
    .thenReturn(Optional.empty()); // Stubbing.

// If the test does not run the service in a way that triggers findById("INV-42"),
// the stub above remains unused.
~~~

Using `thenReturn(...)`, `doReturn(...)`, `thenThrow(...)`, or `doThrow(...)` does not change the rule: **an unused stubbing is still an unnecessary stubbing** if it falls under strictness checks.

## 3. Why does Mockito check at the end of the test lifecycle?

When using `@ExtendWith(MockitoExtension.class)` in JUnit Jupiter, the extension manages mock initialization and checks configuration quality at the end of each test under the default strict stubbing mode.

A typical lifecycle:

~~~text
JUnit Jupiter starts the test
          |
          v
MockitoExtension creates and manages @Mock
          |
          v
@BeforeEach (if any) and Arrange section
    when(...).thenReturn(...)
          |
          v
Act: call the real service
          |
          v
Assert: check results / interactions
          |
          v
MockitoExtension finishes the mock management session
          |
          +--> Any stub unused?
          |
          +--> May report UnnecessaryStubbingException
          |
          v
JUnit aggregates test results
~~~

Therefore, the exception message can appear **after assertions have already succeeded**. This is not evidence that `assertEquals` or `assertThrows` malfunctioned. It reports that **test inputs were over-declared** or **the service did not take the branch the test expected**.

Strictness also depends on the lifecycle-management tool. `MockitoExtension` has a strict default configuration, whereas a mock created with `Mockito.mock(...)` without an equivalent strictness-checking session does not necessarily produce the same warning at the end of the test. **Do not disable the extension just to make the error disappear:** doing so can remove a mechanism that catches low-quality tests.

## 4. Complete JUnit 5/Mockito example: stubbing per test's exact needs

Consider a payment reminder feature. `ReminderService` sends email only for overdue invoices:

1. Reject blank IDs before querying data.
2. Look up the invoice via `InvoiceRepository`.
3. If the invoice is not found, throw an exception.
4. If the invoice is not overdue, do not send a notification.
5. If overdue, send one notification via `NotificationGateway`.

In unit tests, **`ReminderService` is the real object**, while repository and gateway are mocks. Each test stubs only the data branch it uses.

### Test dependencies

The example uses **Java 17**, JUnit Jupiter, and Mockito. If a Maven project already configures a test runner supporting JUnit Platform, the test dependencies can be:

~~~xml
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
~~~

This is a pinned set of versions for illustration, not meant to imply they are the latest releases. Real projects should use the compatible dependency set and test runner matching their build.

### Self-contained code independent across tests

Create `src/test/java/demo/UnnecessaryStubbingTest.java`:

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
class UnnecessaryStubbingTest {

    record Invoice(String id, String email, boolean overdue) {}

    interface InvoiceRepository {
        Optional<Invoice> findById(String invoiceId);
    }

    interface NotificationGateway {
        void sendReminder(String email, String invoiceId);
    }

    static final class ReminderService {
        private final InvoiceRepository invoices;
        private final NotificationGateway notifications;

        ReminderService(InvoiceRepository invoices,
                        NotificationGateway notifications) {
            this.invoices = invoices;
            this.notifications = notifications;
        }

        boolean remind(String invoiceId) {
            if (invoiceId == null || invoiceId.isBlank()) {
                throw new IllegalArgumentException(
                    "Invalid invoice id");
            }

            Invoice invoice = invoices.findById(invoiceId)
                .orElseThrow(() ->
                    new IllegalArgumentException(
                        "Invoice not found"));

            if (!invoice.overdue()) {
                return false;
            }

            notifications.sendReminder(
                invoice.email(), invoice.id());
            return true;
        }
    }

    @Mock InvoiceRepository repository;
    @Mock NotificationGateway notifications;

    @Test
    void overdueInvoiceSendsOneReminder() {
        // Arrange: THIS stub is used in this test branch.
        when(repository.findById("INV-101"))
            .thenReturn(Optional.of(
                new Invoice("INV-101", "lan@example.com", true)));

        ReminderService service =
            new ReminderService(repository, notifications);

        assertTrue(service.remind("INV-101"));
        verify(notifications)
            .sendReminder("lan@example.com", "INV-101");
    }

    @Test
    void notOverdueInvoiceDoesNotSendReminder() {
        when(repository.findById("INV-102"))
            .thenReturn(Optional.of(
                new Invoice("INV-102", "minh@example.com", false)));

        ReminderService service =
            new ReminderService(repository, notifications);

        assertFalse(service.remind("INV-102"));
        verifyNoInteractions(notifications);
    }

    @Test
    void missingInvoiceFailsWithoutNotification() {
        // Stub returning Optional.empty() is actually called by the service.
        when(repository.findById("INV-404"))
            .thenReturn(Optional.empty());

        ReminderService service =
            new ReminderService(repository, notifications);

        assertThrows(IllegalArgumentException.class,
            () -> service.remind("INV-404"));
        verifyNoInteractions(notifications);
    }

    @Test
    void blankIdIsRejectedBeforeAccessingAnyPort() {
        // DO NOT stub repository: service stops before the query step.
        ReminderService service =
            new ReminderService(repository, notifications);

        assertThrows(IllegalArgumentException.class,
            () -> service.remind(" "));
        verifyNoInteractions(repository, notifications);
    }
}
~~~

Across all four tests, no stub is declared "just in case":

- The overdue-invoice test needs a stub returning an overdue invoice.
- The non-overdue test needs a **different** stub returning a non-overdue invoice.
- The not-found test needs `Optional.empty()`, and the service actually calls that exact stub.
- The blank-ID test **needs no stubs at all**, because the contract requires validation before querying.

There is no `@BeforeEach` forcing shared stub creation. Avoiding excess setup lets a reader inspect each test and know its exact assumed data.

Run in a Maven project with a compatible Surefire plugin:

~~~powershell
mvn -Dtest=UnnecessaryStubbingTest test
~~~

The expected result is **4 tests, 0 failures, 0 errors** under the default strict `MockitoExtension` configuration. This is the expected output based on the example code; the lesson does not require running Maven or Gradle while reading the content.

## 5. Intentionally triggering `UnnecessaryStubbingException` to understand its cause

The following is an **intentionally broken example**. Do not paste it as-is into the four-test passing class unless you want to observe a failure:

~~~java
@Test
void unnecessaryStubMakesTheTestFailUnderStrictStubs() {
    when(repository.findById("INV-101"))
        .thenReturn(Optional.of(
            new Invoice("INV-101", "lan@example.com", true)));

    ReminderService service =
        new ReminderService(repository, notifications);

    // Input is rejected before findById is called.
    assertThrows(IllegalArgumentException.class,
        () -> service.remind(" "));
}
~~~

Mockito records the stubbing at `when(repository.findById("INV-101"))`, yet the service **does not call** `findById("INV-101")`. The exception assertion may pass; when the extension checks unused stubs, the test is still marked failed.

Another mistake:

~~~java
@Test
void unrelatedAssertionDoesNotMakeAStubNecessary() {
    when(repository.findById("INV-101"))
        .thenReturn(Optional.empty());

    assertEquals(4, 2 + 2);
}
~~~

The test neither exercises `ReminderService` nor uses the repository. That stub is completely unrelated; **deleting it** is the right fix, not making it lenient.

### Trying `verify` does not solve the problem

You cannot "mark it as used" by adding:

~~~java
// WRONG if the service never called repository:
// verify(repository).findById("INV-101");
~~~

Verification will fail because no actual call occurred. If the goal of the test is not to query the repository, use `verifyNoInteractions(repository)` and **declare no stub**. Add verification only for interactions that genuinely belong to the contract.

## 6. The `@BeforeEach` trap: convenient setup that easily turns into bloat

A test group often shares data like this:

~~~java
@BeforeEach
void setUp() {
    when(repository.findById("INV-101"))
        .thenReturn(Optional.of(
            new Invoice("INV-101", "lan@example.com", true)));
}
~~~

Suppose this group has both `overdueInvoiceSendsOneReminder()` and `blankIdIsRejectedBeforeAccessingAnyPort()`. The first test uses the stub, but the second **does not need to look up an invoice**. Under per-test strictness lifecycle management, the `@BeforeEach` configuration can produce **an unused stub in the second test**.

**Note on interpretation:** exact reporting behavior also depends on runner, extension, and Mockito session scope. What to keep in mind design-wise is **never create shared stubs if some branches do not need them at all**.

### Fix by moving stubbing to the right test

Instead of:

~~~java
@BeforeEach
void setUp() {
    when(repository.findById("INV-101"))
        .thenReturn(Optional.of(invoice));
}
~~~

use:

~~~java
@Test
void sendsReminder() {
    Invoice invoice =
        new Invoice("INV-101", "lan@example.com", true);
    when(repository.findById("INV-101"))
        .thenReturn(Optional.of(invoice));

    ReminderService service =
        new ReminderService(repository, notifications);

    assertTrue(service.remind("INV-101"));
    verify(notifications)
        .sendReminder("lan@example.com", "INV-101");
}
~~~

In the shortened snippet, the types and mock fields are already present in `UnnecessaryStubbingTest`. Placing stubbing **directly in the test that needs it** saves readers from hunting for setup elsewhere and reduces the risk of leaving dead data behind after refactoring.

If many tests need the same way of constructing data, reuse an **object factory** instead of a helper that automatically stubs mocks:

~~~java
private static Invoice overdueInvoice(String id, String email) {
    return new Invoice(id, email, true);
}

// Each test that needs it calls it itself:
when(repository.findById("INV-101"))
    .thenReturn(Optional.of(
        overdueInvoice("INV-101", "lan@example.com")));
~~~

This factory only constructs test values when called; it **does not register an unintended stubbing**. Thus, the test keeps a clear link between input data and the branch under test.

## 7. Three ways to fix the error and when to use `lenient()`

When encountering `UnnecessaryStubbingException`, fix in order of preference:

| Approach | When appropriate | Assessment |
| --- | --- | --- |
| **Delete the unused stub** | The service does not need that method in this scenario. | Best when the stub is genuinely irrelevant. |
| **Move the stub into the appropriate test** | Shared setup is only used by some tests. | Keeps data clear and tests independent. |
| **Fix test behavior or assumptions** | The test ought to call the stub, yet actually branches elsewhere. | Investigate real logic before changing code. |
| **Mark lenient selectively** | The stub is truly optional in a complex scenario that cannot yet be simplified. | Use sparingly because it drops strictness checks for that stub. |
| **Disable strictness for class/session** | Only with a special technical constraint and documented reason. | Not a default fix. |

### `Mockito.lenient()` applied to a single stubbing

~~~java
lenient().when(repository.findById("INV-101"))
    .thenReturn(Optional.of(
        new Invoice("INV-101", "lan@example.com", true)));
~~~

This is valid syntax for declaring a stub in **lenient** mode. It can bypass the "unused stub" check and some stubbing argument mismatch checks for **the marked stub**.

However, for `blankIdIsRejectedBeforeAccessingAnyPort()`, **lenient should not be used**: deleting the stub completely is the right solution. If you see many `lenient()` calls in a test group, the setup is likely too broad or tests are indirectly coupled to obscure state.

**Reasonable exception:** a complex fixture genuinely shared across conditional branches where splitting is not yet feasible, and the team understands why the stubbing is optional. Even then, marking **just that stub** lenient has a narrower scope than turning off strictness for the entire class.

### Configuring strictness for a JUnit Jupiter class

Mockito lets you select the mode at the test class level when using the extension:

~~~java
import org.mockito.junit.jupiter.MockitoSettings;
import org.mockito.quality.Strictness;

@MockitoSettings(strictness = Strictness.LENIENT)
class LegacyTest {
    // Syntax illustration only; not recommended as default.
}
~~~

This example is a syntax snippet, not a complete test class. `LENIENT` is not the preferred option for a single unused stub because it weakens misconfiguration detection across all tests in that scope.

## 8. How do `STRICT_STUBS`, `WARN`, and `LENIENT` differ?

| Strictness mode | Goal | Trade-off |
| --- | --- | --- |
| `Strictness.STRICT_STUBS` | Detects unused stubs and many mismatched-argument stubs; encourages clean tests with less excess configuration. | Tests with leftover setup will fail and need cleanup. |
| `Strictness.WARN` | Provides warnings/hints about suspicious stubbing via the respective reporting mechanism. | Warnings are easily overlooked if test output is not monitored. |
| `Strictness.LENIENT` | Skips these strict checks within the applied scope. | Tests may retain stale stubs, hiding branching or matching bugs. |

With **`MockitoExtension`**, the common default configuration is strict stubbing (`STRICT_STUBS`). If a project uses a different runner, session, or Mockito integration, check the test suite's actual strictness rather than assuming from `@Mock` annotations.

Do not switch to `LENIENT` merely because a new test threw `UnnecessaryStubbingException`. The exception usually carries helpful information about setup you can remove right away.

## 9. Distinguishing from `PotentialStubbingProblem` and verification errors

`UnnecessaryStubbingException` focuses on **unused stubbing**. Yet under strict stubbing, errors caused by **actual calls using different arguments** also deserve close attention.

Suppose:

~~~java
when(repository.findById("INV-101"))
    .thenReturn(Optional.of(
        new Invoice("INV-101", "lan@example.com", true)));

// The service actually looks up "INV-102" instead of "INV-101".
service.remind("INV-102");
~~~

Depending on configuration and context, Mockito can detect a *stubbing argument mismatch* and report `PotentialStubbingProblem`. In some cases, a non-matching call also yields default values from the mock, a different exception in service logic, or an unused-stub report at the end of the test.

The key rule is **not to patch it by turning all arguments into `anyString()`** to make the test green:

~~~java
// Can be overly broad if the invoice code must match exactly.
when(repository.findById(anyString()))
    .thenReturn(Optional.of(invoice));
~~~

An overly broad matcher can hide a bug where the service passes the wrong ID. Find the root cause: wrong request, wrong ID in the stub, or a bug in the real service? Keep `eq("INV-101")` or a literal when a concrete value is part of the contract.

Comparison:

| Error | Question to ask | Direction to resolve |
| --- | --- | --- |
| `UnnecessaryStubbingException` | Why was a stub declared that the test branch does not use? | Delete, move, or fix assumptions about the branch under test. |
| `PotentialStubbingProblem` | Why did the mock receive arguments different from the declared strict stub? | Compare inputs, data, matchers, and business logic. |
| `Wanted but not invoked` from `verify` | Why did the expected interaction not occur? | Check the Act step, business branch, and mock instance. |
| `TooManyActualInvocations` | Why did an interaction occur more times than the contract allows? | Check loops, retries, and verified count. |
| `InvalidUseOfMatchersException` | Were literals and matchers mixed in one invocation? | Use matchers for the entire argument list if any matcher is used. |

**Distinguishing strictness from verification:** strict stubbing checks **mock configuration quality**, while `verify(mock).method(...)` is an assertion about **interactions that occurred**. Both mechanisms complement each other; strictness does not mean you must verify every call.

## 10. Avoid "fixing the error" by making tests brittle

When an unused stub is flagged, do not reflexively add unnecessary calls or verifications just so Mockito considers the stub used.

For example: the test verifies that a blank ID is rejected. The right behavior is that the service **does not query the repository**. Modifying the service to query the repository before validation just to use the stub would **break the business requirement**.

Principles to follow:

1. **Stub the right data for the right scenario.** A validation test needs no repository stub; an overdue test needs an overdue invoice.
2. **Place stubbing close to the Act step.** Avoid declaring behavior remotely in global setup if unneeded.
3. **Use meaningful data.** IDs and emails should reflect the contract, and matchers must not be broad enough to hide bugs.
4. **Verify effects at boundaries.** For example, the overdue branch sends one reminder; the invalid branch does not call the gateway.
5. **Do not verify every detail.** Strictness does not require checking every helper, getter, or internal call order.
6. **Keep each test independent.** Do not rely on mocks, stubs, or leftover calls from another test.
7. **Do not use strictness to replace integration tests.** Mocks return canned results; real repositories and notification adapters still need tests at the appropriate level.

### Shared stubbing across multiple branches: consider a factory or fake

If a test suite needs invoices in multiple states, instead of lots of `lenient()` calls, create a data factory:

~~~java
private static Invoice invoice(
        String id, String email, boolean overdue) {
    return new Invoice(id, email, overdue);
}
~~~

Each test decides when to call `when(...)` with data from the factory. If you need a stateful repository with many methods and updates, an **in-memory fake** can be clearer than dozens of Mockito stubs, provided the fake reflects the real adapter's contract.

## 11. Practice exercises

Perform these steps one by one on `UnnecessaryStubbingTest`, each in a separate experimental test:

1. **Create an unused stub:** add `when(repository.findById("INV-101")).thenReturn(...)` to `blankIdIsRejectedBeforeAccessingAnyPort`. Run the test, explain why the validation assertion still passes while strictness can report `UnnecessaryStubbingException`. Remove that line.
2. **Clean up setup:** move the `INV-101` stub into `@BeforeEach` and let the blank-ID test share that setup. Identify which test genuinely needs the stub and move it back into that test.
3. **Observe mismatched stub arguments:** stub `findById("INV-101")` yet call `service.remind("INV-102")`. Distinguish the mismatch risk from the case where the repository is never called.
4. **Try `lenient()` intentionally:** mark the unused stub in an experimental test as lenient to observe the change. Then restore strictness and **delete the unnecessary stub**.
5. **Check zero interactions:** keep the blank-ID test stub-free; use `verifyNoInteractions(repository, notifications)` to confirm validation runs before external effects.
6. **Expand business branches:** add a non-overdue invoice case and check `assertFalse(...)` along with `verifyNoInteractions(notifications)`. Stub the repository to return the matching invoice only in that test.

### Checklist when encountering `UnnecessaryStubbingException`

- Does the flagged stubbing line belong to the current test or live in `@BeforeEach`?
- After the Act step, did the service actually enter the branch that needs to call that mock?
- Do the method name, ID, and matchers of the stub match the actual call?
- Does the stub exist merely because of copy-paste or setup for another test?
- Can the stub be **deleted or moved** instead of marked lenient?
- If keeping lenient, is there a concrete reason about optional stubbing and does the test still verify the right contract?

**Completion criteria:** learners can explain that an unused stubbing can cause a test to fail under `STRICT_STUBS` even when assertions pass; know how to clean up excess stubbing in `@BeforeEach`; and understand when `lenient()` is a bounded exception rather than the default practice.

**Key takeaway:** `UnnecessaryStubbingException` is usually **a signal to clean up a test**, not a reason to turn off `MockitoExtension` or add token verifications. Create stubs right where needed, specify arguments reflecting business requirements, and let strict stubbing help catch excess setup and keep unit tests readable, independent, and resilient to refactoring.
