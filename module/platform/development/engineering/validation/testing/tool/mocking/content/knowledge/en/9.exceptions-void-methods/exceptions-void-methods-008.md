# Combining Exception Assertions with Blocked Interaction Verification

In the **Exceptions and `void` Methods** chapter of the `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING` module, we use test doubles and Mockito to isolate dependencies in Java unit tests. An error branch often needs to prove **two independent things**:

1. The SUT (system under test) **reports failure properly**: throws the right exception type, preserves the original error, or translates the exception according to the contract.
2. Collaborators **do not perform forbidden side effects** after the error occurs: do not charge money, send a success email, publish an event, or record a completed transaction.

JUnit 5 `assertThrows(...)` verifies the failure signal. Mockito `verify(..., never())` and `verifyNoInteractions(...)` verify interaction boundaries. **Checking only the exception can miss bugs that send a wrong notification; checking only interactions can miss the SUT swallowing the exception.**

## 1. Identify the Failure Point and the Steps That Must Stop

Suppose an account registration feature performs, in order: input validation, duplicate email check, saving the account, sending a welcome email, and recording a success audit.

| Scenario | Expected exception | Allowed interactions | Interactions that must be blocked |
| --- | --- | --- | --- |
| Blank email | `IllegalArgumentException` | No need to call external objects | No querying, saving, sending email, or recording audit |
| Email already exists | `DuplicateEmailException` | Check email in the data store | No saving, sending email, or recording audit |
| Save data fails | Storage error propagated out | Email checked and save attempted | No sending email or recording success audit |
| Send email fails | Send error propagated out | Account was saved and send call occurred | No recording success audit |
| Success | No exception | Save, send, and record audit | No forbidden operations in the example |

Important point: **an exception does not undo interactions that already occurred**. If the repository was already called and threw an error, `verifyNoInteractions(repository)` would be wrong; instead, check collaborators *downstream* of the failure point.

```mermaid
flowchart TD
    A["register(email)"] --> B{"Valid email?"}
    B -->|No| X["Throw IllegalArgumentException<br/>Do not call collaborators"]
    B -->|Yes| C{"Email already exists?"}
    C -->|Yes| Y["Throw DuplicateEmailException<br/>Block save, send, and audit"]
    C -->|No| D["save(email)"]
    D -->|Error| Z["Propagate storage error<br/>Block send and audit"]
    D -->|Success| E["sendWelcome(email)"]
    E -->|Error| W["Propagate send email error<br/>Block audit"]
    E -->|Success| F["recordSuccess(email)"]
```

The diagram describes **the lesson's contract**, not necessarily suitable for every system: real products might require retries, outbox, transactions, or recording failed audits.

## 2. Java Example: Real SUT, Isolated Dependencies

The code below uses Java 17. The interfaces and classes can be placed in separate files in the same package. Three collaborators are I/O boundaries so they can be replaced with Mockito; `RegistrationService` is the **real SUT** whose logic must run.

```java
interface UserDirectory {
    boolean existsByEmail(String email);
    void save(String email);
}

interface WelcomeMailer {
    void sendWelcome(String email);
}

interface RegistrationAudit {
    void recordSuccess(String email);
}

final class DuplicateEmailException extends RuntimeException {
    DuplicateEmailException(String message) {
        super(message);
    }
}

final class RegistrationService {
    private final UserDirectory directory;
    private final WelcomeMailer mailer;
    private final RegistrationAudit audit;

    RegistrationService(
            UserDirectory directory,
            WelcomeMailer mailer,
            RegistrationAudit audit) {
        this.directory = directory;
        this.mailer = mailer;
        this.audit = audit;
    }

    void register(String email) {
        if (email == null || email.isBlank()) {
            throw new IllegalArgumentException("Email is required");
        }
        if (directory.existsByEmail(email)) {
            throw new DuplicateEmailException("Email already registered");
        }

        directory.save(email);         // void; may throw an exception
        mailer.sendWelcome(email);     // void; may throw an exception
        audit.recordSuccess(email);    // runs only when previous steps succeed
    }
}
```

`void` only means the method **does not return a value**; it can still throw an exception. In this example, errors from `save` or `sendWelcome` propagate directly to the caller. Production systems also need to handle email uniqueness at the database level, concurrency, and transactions; those parts are outside the scope of unit test organization here.

## 3. A JUnit 5 Class Checking Both Exceptions and Interactions

Assume the project already has JUnit Jupiter, `mockito-core`, and `mockito-junit-jupiter` dependencies. Create `RegistrationServiceTest.java` in the same package:

```java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertDoesNotThrow;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertSame;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.Mockito.doThrow;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class RegistrationServiceTest {
    @Mock UserDirectory directory;
    @Mock WelcomeMailer mailer;
    @Mock RegistrationAudit audit;

    private RegistrationService sut;

    @BeforeEach
    void setUp() {
        sut = new RegistrationService(directory, mailer, audit);
    }

    @Test
    void rejectsBlankEmailWithoutAnySideEffect() {
        // Arrange: invalid data; no stub needed.
        String invalidEmail = "   ";

        // Act + Assert: right exception.
        IllegalArgumentException caught = assertThrows(
                IllegalArgumentException.class,
                () -> sut.register(invalidEmail));
        assertEquals("Email is required", caught.getMessage());

        // Assert: validation must stop before I/O.
        verifyNoInteractions(directory, mailer, audit);
    }

    @Test
    void duplicateEmailDoesNotSaveOrSendWelcome() {
        // Arrange: control only the duplicate-email branch.
        String email = "an@example.test";
        when(directory.existsByEmail(email)).thenReturn(true);

        // Act + Assert: business error.
        DuplicateEmailException caught = assertThrows(
                DuplicateEmailException.class,
                () -> sut.register(email));
        assertEquals("Email already registered", caught.getMessage());

        // Directory was queried; only save must be blocked.
        verify(directory, never()).save(anyString());
        verifyNoInteractions(mailer, audit);
    }

    @Test
    void saveFailurePropagatesAndBlocksMailerAndAudit() {
        // Arrange: simulate exception on a void method.
        String email = "an@example.test";
        when(directory.existsByEmail(email)).thenReturn(false);
        IllegalStateException storageError =
                new IllegalStateException("Storage unavailable");
        doThrow(storageError).when(directory).save(email);

        // Act + Assert: SUT propagates the exact original error out.
        IllegalStateException caught = assertThrows(
                IllegalStateException.class,
                () -> sut.register(email));
        assertSame(storageError, caught);

        // Save was attempted, but subsequent steps must be blocked.
        verify(directory).save(email);
        verifyNoInteractions(mailer, audit);
    }

    @Test
    void mailFailureBlocksAuditButDoesNotUndoSave() {
        // Arrange: sendWelcome is void and will throw an exception.
        String email = "an@example.test";
        when(directory.existsByEmail(email)).thenReturn(false);
        doThrow(new IllegalStateException("SMTP unavailable"))
                .when(mailer).sendWelcome(email);

        // Act + Assert
        IllegalStateException caught = assertThrows(
                IllegalStateException.class,
                () -> sut.register(email));
        assertEquals("SMTP unavailable", caught.getMessage());

        // Save and send call both occurred; audit is blocked.
        verify(directory).save(email);
        verify(mailer).sendWelcome(email);
        verifyNoInteractions(audit);
    }

    @Test
    void successfulRegistrationPerformsRequiredActions() {
        // Arrange
        String email = "an@example.test";
        when(directory.existsByEmail(email)).thenReturn(false);

        // Act + Assert
        assertDoesNotThrow(() -> sut.register(email));
        verify(directory).save(email);
        verify(mailer).sendWelcome(email);
        verify(audit).recordSuccess(email);
    }
}
```

The tests follow the **Arrange–Act–Assert** structure, equivalent to **Given–When–Then**. `@Mock` prepares collaborators, while `sut` is the real object. Because `register` returns `void`, success is observed through contract-level interactions; failure is observed through exceptions **and** interactions that must not proceed.

`assertThrows(ExpectedType.class, executable)` executes the lambda, passes if an exception of the expected type or a subtype is thrown, and returns the exception object for further inspection. It fails if no exception is thrown or an incompatible exception is caught. If the contract requires the exact error class, `assertThrowsExactly` may fit when supported by the project's JUnit Jupiter version.

## 4. Three Ways to Verify a Blocked Interaction

Mockito provides several negative verifications. They differ in **scope**:

| Mockito API | What does it assert? | When to use |
| --- | --- | --- |
| `verify(mock, never()).method(args)` | The method with the specified arguments **was not called**. | `directory` was queried, but `save` must not be called if email is duplicate. |
| `verifyNoInteractions(mock1, mock2)` | No calls to **any method** on the specified mocks. | With blank email, no collaborators were called; when save fails, `mailer` and `audit` were not called. |
| `verifyNoMoreInteractions(mock)` | No **unverified calls** remain on the mock after verifications already performed. | Only use if forbidding extra calls is genuinely a business contract. |

In the duplicate email case, the right way to write it is:

```java
verify(directory, never()).save(anyString());
verifyNoInteractions(mailer, audit);
```

Do not replace this with `verifyNoInteractions(directory, mailer, audit)` because `directory.existsByEmail(email)` was already called. Furthermore, `verifyNoMoreInteractions` is **not** a tool for checking timing "after an exception"; it inspects unverified interactions across the whole test. Overusing this command easily breaks tests when only internal implementation changes.

### A method that throws an exception still counts as having been called

Suppose `doThrow(...).when(mailer).sendWelcome(email)`. When the SUT executes `sendWelcome(email)`, Mockito records the call **even though it throws an exception**. Therefore:

- `verify(mailer).sendWelcome(email)` can pass.
- `verifyNoInteractions(mailer)` must fail.
- `verifyNoInteractions(audit)` can pass if the code stops before `recordSuccess`.

Only use `verifyNoInteractions` on **the exact collaborators that must stay out of the error branch**. If a collaborator was legitimately called to validate input, read data, or attempt an operation, forbid *the specific method* from occurring with `never()`.

## 5. Simulating Exceptions on `void` Methods: `doThrow`

You cannot write `when(mailer.sendWelcome(email)).thenThrow(...)` because `sendWelcome` returns `void`, not a value-bearing expression. Mockito uses the syntax:

```java
// Arrange: configure the error the SUT will encounter when calling sendWelcome.
doThrow(new IllegalStateException("SMTP unavailable"))
        .when(mailer).sendWelcome("an@example.test");

// Act + Assert: SUT must propagate the error to the caller.
IllegalStateException error = assertThrows(
        IllegalStateException.class,
        () -> sut.register("an@example.test"));

verify(mailer).sendWelcome("an@example.test");
verifyNoInteractions(audit);
```

This is only an **excerpt** placed inside a test with `sut` and mocks already initialized; `directory.existsByEmail` must allow execution to reach the email-sending branch. The `RegistrationServiceTest` class above is the complete example with full setup.

| Scenario | Mockito API | Note |
| --- | --- | --- |
| Value-returning method needs to throw error | `when(mock.fetch(key)).thenThrow(error)` | Applies to non-`void` methods. |
| `void` method needs to throw error | `doThrow(error).when(mock).send(key)` | Error occurs when the method is called in Act. |
| `void` method needs to do nothing | Fresh mock does nothing by default; `doNothing()` can be used if needed | Usually no extra configuration needed. |
| Complex dynamic response needed | `doAnswer(invocation -> { ...; return null; })` | Use only when `doThrow` or fixed answers are not enough. |

**Checked exceptions:** if you want to use `doThrow(new IOException(...))`, the interface method must permit that checked exception type in its `throws` declaration (or a suitable supertype). Mockito may reject stubbing a checked exception invalid for the method signature. The examples use `IllegalStateException`, an unchecked exception, which is valid with `void` methods declaring no `throws`.

A Mockito mock is a **test double**, not a simulation of every property of a real service. `doThrow` proves how the service reacts when a collaborator reports an error; it does not prove that the database rolled back, an email was recalled, or a payment transaction was reversed.

## 6. Exception Assertions Must Check the Right Contract

### Type, message, exception identity, and cause

`assertThrows` is the baseline. After that, check only information that the contract truly guarantees:

- **Error type:** use `assertThrows(DuplicateEmailException.class, ...)` instead of `assertThrows(Exception.class, ...)` to catch unrelated bugs.
- **Message:** check `caught.getMessage()` if the message is stable data defined by the SUT; avoid depending verbatim on messages from drivers or third-party libraries.
- **Exception propagated as-is:** `assertSame(original, caught)` means the SUT returned **the exact original exception object**. The `saveFailurePropagatesAndBlocksMailerAndAudit` test above expresses this requirement.
- **Translated exception:** if the SUT intentionally wraps an error in another business exception, assert the outer type and check `getCause()`. In that case, do not enforce `assertSame(original, caught)`.

For reliable error tests, the action inside `assertThrows` should **contain only the SUT call**. This example is misleading:

```java
// Do not put the stubbing step inside assertThrows's lambda:
// assertThrows(IllegalStateException.class, () -> {
//     doThrow(new IllegalStateException("Storage unavailable"))
//             .when(directory).save(email);
//     sut.register(email);
// });
```

When such a test fails or passes, readers can hardly tell whether the exception came from **Arrange** or **Act**. Configure mocks first, then let `assertThrows` execute a single SUT action.

### Do not swallow exceptions and only verify

The following snippet is **not** complete exception testing:

```java
// Example NOT TO FOLLOW:
// try {
//     sut.register(email);
// } catch (IllegalStateException ignored) {
//     // Ignore error.
// }
// verifyNoInteractions(audit);
```

If the SUT accidentally stops throwing the error, the test can still pass whenever `audit` is not called. `assertThrows` ensures the tested branch **must throw the right exception**; separate verifications ensure side effects are blocked.

## 7. When a Side Effect Already Occurred Before the Exception

In the `mailFailureBlocksAuditButDoesNotUndoSave` test, the actual sequence is:

```text
directory.existsByEmail(email) -> false
directory.save(email)          -> completes
mailer.sendWelcome(email)      -> throws IllegalStateException
audit.recordSuccess(email)     -> not called
```

The test can verify that `recordSuccess` was not called. It **cannot infer** that the saved record was rolled back. Another system might use transactions, compensation mechanisms, outbox, or retries to guarantee consistency; that requires its own contract and tests.

For example, in a payment workflow: suppose inventory was reserved before `payment.charge(...)` threw an error. If the business requires releasing the reservation, the test must verify `inventory.release(...)` **was called**, instead of using `verifyNoInteractions(inventory)`. Conversely, if the error occurs **before the reservation step**, forbidding interactions with `inventory` may be appropriate.

This leads to an important principle: **verifying blocked interactions does not mean forbidding every interaction**. You must allow valid steps already executed and, when needed, verify recovery actions.

## 8. Just Enough Interaction Checks So Tests Are Not Brittle on Refactoring

A test can be technically strict yet less useful if it merely copies internal call order. Choose assertions based on the **business contract**:

| Error-prone or brittle | More meaningful expression |
| --- | --- |
| Only `assertThrows(...)` even though the requirement also forbids sending email after failure | Add `verifyNoInteractions(mailer)` or `verify(mailer, never()).sendWelcome(...)` depending on context. |
| Using `verifyNoInteractions(directory)` after `directory` was called and threw | Check the exception, confirm the call occurred if valuable, and forbid downstream collaborators. |
| `verifyNoMoreInteractions(...)` on all mocks at test end | Only verify critical side effects or explicitly forbidden interactions. |
| Verifying every call to formatter, logger, mapper | Check output, exception, and contract-level side effects. |
| `verify(payment).charge(anyString(), anyLong())` when exact amount needs protection | Use exact arguments, `eq(...)`, or `ArgumentCaptor` to verify critical data. |
| Stubbing multiple methods even though SUT stops at validation | Only create stubs serving the branch being tested. |

When **call count** or **call order** itself is a requirement (e.g., do not charge twice, do not send a receipt before charging), `times(1)` or `InOrder` is a reasonable tool. When they merely represent internal details, avoid them.

### Argument matchers and ArgumentCaptor in exception tests

`anyString()` helps forbid any call to `save` with a non-null string:

```java
verify(directory, never()).save(anyString());
```

If the contract needs to forbid **any argument**, including null, you can use a more general matcher like `any()` matching the method signature. Conversely, to prove no email was sent to **one specific address**, use `verify(mailer, never()).sendWelcome("an@example.test")`. Choose matcher breadth according to the consequence you need to prevent.

`ArgumentCaptor` is helpful when you need to inspect **an event object created by the SUT** and passed to a collaborator before failure or in a compensation branch. With a simple email parameter, `verify(mailer).sendWelcome(email)` is clearer. Do not use a captor as a default replacement for every `verify`.

### Distinguishing test double roles

In the duplicate email case, `directory` **acts as a stub** when `existsByEmail` returns `true`; that same Mockito object **acts as a mock/test spy** when we check that `save` was not called. `mailer` and `audit` are used to observe blocked interactions. Do not infer the role of a test double solely from the name `Mockito.mock(...)`. An in-memory fake repository can be helpful for stateful testing, though it cannot replace testing real database transactions.

## 9. Recipe for Writing a Test for an Exception Branch

Before writing `when(...)`, `doThrow(...)`, or `verify(...)`, proceed in order:

1. **State the contract:** "If saving fails, report a storage error and do not send the welcome email."
2. **Identify the failure point:** before which collaborators does the error occur, and after which collaborators have already been called?
3. **Arrange / Given:** instantiate the real SUT, stub necessary responses; for `void` methods use `doThrow` to simulate errors.
4. **Act + Assert / When + Then:** use `assertThrows` wrapping a single SUT action; inspect important exception details.
5. **Assert / Then continued:** verify allowed interactions and operations that must be blocked.
6. **Review:** does the test fail when business logic is wrong while still passing after valid internal refactoring?

## 10. Self-Check Questions

**Question 1.** `UserDirectory.existsByEmail(...)` was called and returned `true`. Is checking `verifyNoInteractions(directory)` right?

**Hint:** No. Only `save` on `directory` needs to be forbidden, while checking that `mailer` and `audit` have no interactions.

**Question 2.** `WelcomeMailer.sendWelcome(...)` returns `void`. To make the SUT receive an `IllegalStateException` when calling it, which API do you use?

**Hint:** `doThrow(new IllegalStateException("SMTP unavailable")).when(mailer).sendWelcome(email)`.

**Question 3.** When `sendWelcome` throws an exception, can you use `verifyNoInteractions(mailer)` to assert that no email was sent successfully?

**Hint:** No. Mockito still records the `sendWelcome` call even though it threw an error. You must distinguish "called the method" from "external service processed successfully"; a mock does not prove real email delivery.

**Question 4.** A test checks `assertThrows(IllegalStateException.class, ...)` and finishes. When is that insufficient?

**Hint:** When the contract also requires that subsequent steps such as sending an email, recording a success audit, or charging money must not occur. Add blocked-interaction verifications.

**Question 5.** After `save` succeeds, `sendWelcome` throws an error. Can a test assume by default and assert that `save` was never called?

**Hint:** No. `save` already happened before the failure point. If the business requires rollback, the rollback/compensation mechanism must be tested at the appropriate scope.

**Question 6.** After refactoring, the SUT calls the logger one extra time; a test using `verifyNoMoreInteractions` starts failing even though the error type and email blocking are still right. What should be reviewed?

**Hint:** If the logger call count does not belong to the contract, remove that constraint. Keep assertions protecting exceptions and business side effects.

## Key Takeaways

**A test for an error branch must protect both how the SUT reports failure and the boundary of side effects.** JUnit 5 `assertThrows` verifies the failure signal; Mockito `doThrow` simulates exceptions on `void` methods; `never()` and `verifyNoInteractions(...)` check blocked interactions. Always identify **the failure point, the operations that already occurred, and the operations that must stop**, avoiding redundant verifications that make tests brittle during refactoring.
