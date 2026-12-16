# Distinguishing test double types by role rather than library name

In the **Test double types** chapter of module `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`, we learn how to use test doubles and Mockito to isolate dependencies in Java unit tests. A very common confusion is calling every object created by `Mockito.mock(...)` a **mock**, and then assuming `verify(...)` must be called on all of them. In reality, **a test double type name describes the job an object performs in a given test case**, whereas the API name only tells you how it was created or configured.

For example, an object created via `Mockito.mock(UserRepository.class)` can act as a **stub** when returning simulated data, act as a **mock** when the test checks a `save(...)` call, or simply be a **dummy** if the test never uses it. You do not need to attach an immutable label to an object across an entire test suite.

## Learning objectives

After this lesson, you will be able to:

1. Distinguish **dummy, stub, fake, test spy, and mock** by their role in a specific test.
2. Explain the difference between a **test spy** in testing terminology and `Mockito.spy(...)` in the Mockito API.
3. Choose test doubles for each collaborator based on **inputs to control** and **outcomes/side effects to observe**.
4. Practice stubbing, argument matchers, `verify`, and `ArgumentCaptor` at a level that serves behavioral contracts without tying tests too closely to implementation details.

## 1. Two axes to separate: role and tool

The **System under test (SUT)** is the real object or behavior that the test needs to verify. A **Collaborator** is an object used by the SUT, such as a repository, email gateway, clock, or calculator. A **test double** replaces a collaborator in the test environment so tests run quickly, stay controllable, and avoid unintended side effects.

Before calling an object a mock or a stub, ask: **In this test case, what goal is the substitute serving?**

| Role in the test | Main contribution | How tests typically use it | Example |
| --- | --- | --- | --- |
| **Dummy** | Passed in only to satisfy the function signature; the tested path does not use it. | No stubbing or interaction verification needed. | An `AuditSink` object passed into a code branch that does not write audits. |
| **Stub** | Supplies pre-defined responses to the SUT. | `when(...).thenReturn(...)`, `thenThrow(...)`, or a hand-written class always returning fixed values. | `userRepository.existsByEmail(...)` returns `true` to simulate a duplicate email. |
| **Fake** | Has a simple but genuinely working implementation, typically holding state in memory. | Calls real methods and observes the fake's state/outcomes. | `InMemoryUserRepository` stores the list of emails in a `Set`. |
| **Test spy** | Records information about interactions so the test can inspect it after the SUT runs. | Self-recorded call list or `verify(...)`/`ArgumentCaptor`. | Recording emails requested to be sent. |
| **Mock** (by role) | Enables checking **interaction expectations** belonging to the behavioral contract. | `verify(...)`, `never()`, `times(...)`, and `InOrder` when needed. | Verifying no email is sent if registration fails. |

Roles can **overlap**: the same test double can both supply input data (stub) and record important calls (mock/spy). Do not infer the role from the class, annotation, package, or from the fact that the object was created by Mockito.

### Note on the word "spy"

In test double terminology, a **test spy** is an object that records interactions that occurred so the test can query them afterward. It can be **hand-written as a small class**, or that recording capability can be provided by Mockito on an `@Mock` object.

In Mockito's API, **`Mockito.spy(realObject)`** has a more specific meaning: it creates a spy wrapping a real object and **calls real methods by default** for unstubbed invocations. Therefore:

- An `@Mock` object verified with `verify(...)` after running the SUT can still play the **test spy role**.
- An object created with `Mockito.spy(...)` can both execute real logic and be passed to `verify(...)`; whether it should appear in a test depends on the testing goal.
- Do not equate the "test spy" concept exclusively with the `Mockito.spy` method.

## 2. Same Mockito object, role changes by test case

Suppose a Java application has a user registration flow:

```mermaid
flowchart LR
    T["JUnit test"] --> S["RegistrationService<br/>Real SUT"]
    S --> R["UserRepository<br/>collaborator"]
    S --> E["WelcomeMailer<br/>collaborator"]
    R -. "real environment" .-> DB[("Database")]
    E -. "real environment" .-> X["Email sending service"]
```

In unit tests for `RegistrationService`, we control responses from `UserRepository` and observe email-sending requests via `WelcomeMailer` without actually connecting to a database or sending emails.

Minimal production code (Java 17+, classes in the same package; can be split into separate files):

```java
interface UserRepository {
    boolean existsByEmail(String email);
    void save(String email);
}

interface WelcomeMailer {
    void sendWelcomeTo(String email);
}

final class RegistrationService {
    private final UserRepository repository;
    private final WelcomeMailer mailer;

    RegistrationService(UserRepository repository, WelcomeMailer mailer) {
        this.repository = repository;
        this.mailer = mailer;
    }

    String register(String email) {
        if (repository.existsByEmail(email)) {
            throw new IllegalStateException("Email already registered");
        }

        repository.save(email);
        mailer.sendWelcomeTo(email);
        return email;
    }
}
```

The example omits email format validation, concurrency handling, and transactions to focus on test double responsibilities. In a real system, email uniqueness must also be enforced at the storage layer.

### Case A — Repository acts as a stub; mailer acts as a mock

```java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.InOrder;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.inOrder;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class RegistrationServiceTest {
    @Mock UserRepository repository;
    @Mock WelcomeMailer mailer;

    @Test
    void sendsWelcomeEmailAfterSavingNewUser() {
        // Stub: configure answer to enter the "email does not exist yet" branch.
        when(repository.existsByEmail("an@example.test"))
                .thenReturn(false);

        // SUT is the real object.
        RegistrationService sut =
                new RegistrationService(repository, mailer);

        String registeredEmail = sut.register("an@example.test");

        // Verify observable output.
        assertEquals("an@example.test", registeredEmail);

        // Only check order because "save first, send email second"
        // is a business requirement in this example.
        InOrder events = inOrder(repository, mailer);
        events.verify(repository).save("an@example.test");
        events.verify(mailer).sendWelcomeTo("an@example.test");
    }
}
```

In this case:

- `repository` is created with `@Mock`, but its `existsByEmail` call plays the **stub role**: providing data so the SUT decides the execution branch.
- That same `repository` is also used to **verify the `save` operation**: here the object additionally plays an interaction recording/verification role.
- `mailer` plays the **mock/test spy role** because the test verifies that sending the email was requested, with which email, and at what position in the business sequence.
- `RegistrationService` is the **real object**. Mocking `RegistrationService` itself and stubbing `register` would not prove that the registration logic works.

`InOrder` should only be used when order is meaningful. Here, sending a welcome email before saving the account could be a business bug; if order is not required, separate `verify(...)` calls are easier to maintain.

### Case B — Using the same repository to simulate an error

Suppose the repository reports that the email already exists. What needs testing is that the service rejects registration and **neither saves nor sends an email**.

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

@Test
void doesNotSaveOrSendEmailWhenAddressExists() {
    when(repository.existsByEmail("an@example.test"))
            .thenReturn(true); // Stub returns answer per scenario

    RegistrationService sut =
            new RegistrationService(repository, mailer);

    assertThrows(
            IllegalStateException.class,
            () -> sut.register("an@example.test"));

    // Verify important business constraints.
    verify(repository, never()).save(anyString());
    verifyNoInteractions(mailer);
}
```

This snippet is a **second test method in the same `RegistrationServiceTest` class** from the previous example (hence reusing the two `@Mock` fields); the `import` lines are shown to clarify the relevant APIs. `@ExtendWith(MockitoExtension.class)` creates fresh mocks for each test method, so stubbing from Case A does not leak into Case B.

Note: `never()` here checks **not saving data in the duplicate-email case**. There is no need to add `verifyNoMoreInteractions(repository)` to forbid every other call, as doing so easily locks the test to internal details not required by the problem.

### Case C — Using a stub to trigger an I/O error, and a mock to protect side effects

Because `save` is a `void` method, we do not use `when(repository.save(...))`. Instead:

```java
import static org.mockito.Mockito.doThrow;
import static org.mockito.Mockito.verifyNoInteractions;

@Test
void doesNotSendEmailWhenSavingFails() {
    when(repository.existsByEmail("an@example.test"))
            .thenReturn(false);
    doThrow(new IllegalStateException("Storage unavailable"))
            .when(repository).save("an@example.test");

    RegistrationService sut =
            new RegistrationService(repository, mailer);

    assertThrows(
            IllegalStateException.class,
            () -> sut.register("an@example.test"));

    verifyNoInteractions(mailer);
}
```

The condition "send the welcome email only after saving succeeds" is protected with an assertion that has direct meaning for user behavior. We do not need to verify every intermediate step.

## 3. A fake is a simple implementation with real state

Suppose many tests need a repository that stores emails consistently across multiple calls. An in-memory **fake** can be clearer than configuring a series of `when(...).thenReturn(...)` calls.

```java
import java.util.HashSet;
import java.util.Set;

final class InMemoryUserRepository implements UserRepository {
    private final Set<String> emails = new HashSet<>();

    @Override
    public boolean existsByEmail(String email) {
        return emails.contains(email);
    }

    @Override
    public void save(String email) {
        if (!emails.add(email)) {
            throw new IllegalStateException("Email already registered");
        }
    }
}
```

This fake genuinely manages state. It is not merely taught to return `true` or `false` for a single scenario.

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;

@Test
void fakeRepositoryKeepsStateBetweenRegistrations() {
    UserRepository repository = new InMemoryUserRepository();
    WelcomeMailer mailer = mock(WelcomeMailer.class);
    RegistrationService sut =
            new RegistrationService(repository, mailer);

    sut.register("an@example.test");
    assertThrows(
            IllegalStateException.class,
            () -> sut.register("an@example.test"));

    // In this case, a second email must not be sent for a duplicate address.
    verify(mailer, times(1)).sendWelcomeTo("an@example.test");
}
```

**When to use a fake?** When multiple test cases need real operations over a simple stateful model, such as storing/reading/deleting records in memory.

**Limitation:** A fake does not by itself prove SQL, transactions, unique constraints, result ordering, or isolation rules of a real database. If the goal is repository behavior against a DB, integration tests with a sufficiently realistic test DB are required.

## 4. Dummy and spy are not synonymous with how they are instantiated

### Dummy: present to fill parameters

Suppose a constructor takes an `AuditSink`, yet the test case enters a rejection branch **before any audit method can run**. An object created by `mock(AuditSink.class)` can act merely as a **dummy**. We neither stub it nor call `verify` on it because the test does not care about this object. If the test actually requires "do not write an audit", it has shifted to an interaction-verification role and needs an appropriate assertion.

Do not create artificial dummies if the code allows passing a simple, safe real value. And do not pass `null` by default: it can hide confusing dependency design or cause errors when execution flow changes.

### Mockito spy: real methods can execute

```java
import java.util.ArrayList;
import java.util.List;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.spy;
import static org.mockito.Mockito.verify;

@Test
void mockitoSpyCanRecordRealListOperations() {
    List<String> observed = spy(new ArrayList<>());

    observed.add("welcome-requested");

    assertEquals(List.of("welcome-requested"), observed);
    verify(observed).add("welcome-requested");
}
```

Here, `observed.add(...)` **executes the real method** on the spy. For objects with I/O or complex state, real behavior can produce side effects the test does not want. In particular, `when(spy.get(0)).thenReturn("x")` can **immediately call the real `get(0)`** while setting up the stub, throwing `IndexOutOfBoundsException` if the list is empty. When you need to stub a spy without calling the real method during configuration, use the `doReturn(...).when(spy)...` API family:

```java
List<String> observed = spy(new ArrayList<>());

// Does not call the real get(0) during configuration:
org.mockito.Mockito.doReturn("x").when(observed).get(0);
assertEquals("x", observed.get(0));
```

This example illustrates the API mechanics, **not a recommendation to mock `List` behavior like this in a business test**. Usually prefer simple real objects or a mock of a cleanly designed collaborator; a spy is more appropriate when you genuinely need most of the real behavior plus the ability to observe a few interactions.

## 5. Mockito supports multiple roles within the same API

Look at a call on the test side and ask what goal it is being used to achieve:

| Mockito API | What it does | Roles it can serve |
| --- | --- | --- |
| `mock(PaymentGateway.class)`, `@Mock` | Creates a substitute object; does not invoke real methods by default. | Dummy, stub, test spy, or mock depending on usage. |
| `when(gateway.charge(...)).thenReturn(...)` | Defines the response for a call. | **Stub**: controls the SUT's indirect inputs. |
| `thenThrow(...)` or `doThrow(...).when(...)` | Simulates an exception from a collaborator. | **Stub**: controls error branches. |
| `verify(gateway).charge(...)` | Verifies an interaction occurred (once by default). | **Mock/test spy**: checks meaningful indirect outcomes. |
| `verify(gateway, never()).charge(...)` | Verifies an interaction did not occur. | **Mock/test spy**: protects constraints against unwanted side effects. |
| `ArgumentCaptor<T>` | Captures arguments passed to a collaborator to inspect their contents. | **Test spy/mock**: inspects data emitted by the SUT. |
| `spy(realObject)`, `@Spy` | Creates a Mockito spy wrapping a real object; calls real methods by default. | *Partial real behavior* mechanism; can support observation or stubbing. |

### Argument matchers: matching tools, not a type of double

`anyString()`, `eq("A-01")`, `argThat(...)` only help match arguments during stubbing or verification. They do not change the role of the collaborator.

```java
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.verify;

verify(paymentGateway).charge(eq("C-01"), eq(300_000L));
```

The example above assumes `paymentGateway` is a mock that was called by the SUT and `charge(String, long)` is a method on the payment gateway. When using a matcher in **a single Mockito call**, the remaining arguments of that call must also use matchers. Do not write `charge("C-01", anyLong())`; write `charge(eq("C-01"), anyLong())`. If exact arguments are already known, `verify(paymentGateway).charge("C-01", 300_000L)` is shorter and easier to read.

### ArgumentCaptor: capture data only when you need to inspect generated content

Suppose the SUT creates a new `OrderEvent` and calls `publisher.publish(event)`. When you need to check fields of the event instead of relying on exact object identity, you can capture the argument:

```java
// Illustrative example; assumes OrderEvent has customerId()/totalVnd() accessors.
ArgumentCaptor<OrderEvent> eventCaptor =
        ArgumentCaptor.forClass(OrderEvent.class);

verify(publisher).publish(eventCaptor.capture());
OrderEvent actual = eventCaptor.getValue();
assertEquals("C-01", actual.customerId());
assertEquals(300_000L, actual.totalVnd());
```

This is a case where the test double acts as a **test spy**: observing an indirect output of the SUT. There is no need to use a captor when the argument is just a fixed string that can be verified directly. When building a complete example, `OrderEvent` and `publisher` must be types/objects declared in the system under test; the snippet above illustrates the idea rather than being a standalone Java file.

## 6. Choosing the double type by the test question

A practical approach is to start from the SUT's contract, then identify what is needed:

```mermaid
flowchart TD
    Q["What does the test need from the collaborator?"] --> A{"Need a controlled<br/>response?"}
    A -->|Yes| B["Stub"]
    A -->|Need real state<br/>across multiple operations| C["Fake"]
    A -->|No| D{"Need to verify<br/>interactions?"}
    D -->|Yes| E["Mock / test spy"]
    D -->|No, just need an argument| F["Dummy or real object"]
    B --> G["If verification is also needed,<br/>combine roles"]
    C --> G
```

Applied examples:

| Business question | SUT | Collaborator and reasonable role | Key assertion |
| --- | --- | --- | --- |
| If stock is insufficient, is checkout rejected? | Real `CheckoutService` | `StockGateway` as a stub returning `false` | SUT throws the right error; no charge is made. |
| If paid, is a receipt issued for the right amount? | Real `CheckoutService` | `PaymentGateway` stub returning transaction ID; `ReceiptSender` mock/test spy | Receipt contains the right transaction and amount. |
| Are consecutive registrations with the same email rejected? | Real `RegistrationService` | `InMemoryUserRepository` as a fake | Second attempt fails, no second email is sent. |
| Is the fee rule right for boundary inputs? | Real `FeeCalculator` | Real input data/parameters | Compare results; no mock needed. |
| Does a storage failure send a spurious email? | Real `RegistrationService` | `UserRepository` stub throwing error, `WelcomeMailer` mock | No email-sending request occurs. |

Each scenario may require a different setup even for the same interface. There is no rule saying "repositories must be fakes" or "gateways are always mocks"; the choice stems from what needs to be controlled and observed.

## 7. Usages that make tests brittle when refactoring

**Mistake 1 — Mocking every dependency, including pure objects.** If `FeeCalculator` is fast, I/O-free, and deterministic, using it for real usually lets the test verify a more meaningful flow. Stubbing every calculation can hide business bugs.

**Mistake 2 — Mocking the SUT itself.** A test like `when(service.register("a@b.test")).thenReturn(...)` on a mocked `service` only proves Mockito's configuration. The SUT must execute real logic.

**Mistake 3 — Verifying every intermediate method.** Calling `verify(repository).existsByEmail(...)`, `verify(converter).map(...)`, or `verify(logger).debug(...)` in every test makes an internal refactor turn tests red even when business outcomes are unchanged. Verify when a call is **part of the contract** or protects an important side effect.

**Mistake 4 — Always using `verifyNoMoreInteractions(...)`.** Constraining every single call is usually too tight. Only check "no additional interactions" when that is genuinely a requirement; in many cases `verifyNoInteractions(paymentGateway)` on an error branch reflects intent more clearly.

**Mistake 5 — Believing a fake is identical to the real system.** An in-memory fake might check duplicate emails with case-sensitive string comparisons, whereas a real DB may apply a different collation. Fakes are helpful for unit tests; DB-dependent behavior must also be tested at the integration level.

**Mistake 6 — Using `Mockito.spy` to patch a hard-to-test design.** A spy can execute real methods when stubbing or when called by the SUT; if you have to spy on many internal methods of the SUT itself, consider splitting responsibilities and injecting dependencies through the constructor.

**Mistake 7 — Using overly broad matchers.** `verify(payment).charge(anyString(), anyLong())` confirms a call happened but will not catch the wrong recipient or wrong amount. When the contract requires exact values, use `eq(...)`, concrete values, or a captor to verify them.

## 8. Self-check exercises

**Exercise 1.** A test creates `StockGateway gateway = mock(StockGateway.class)`, configures `when(gateway.available("SKU-1")).thenReturn(false)`, calls `CheckoutService.checkout(...)`, and only checks the exception. What role does `gateway` play?

**Answer:** Primarily a **stub** because it supplies a response that drives the execution branch. The name `mock(...)` does not change that role.

**Exercise 2.** `EmailSender sender = mock(EmailSender.class)` is passed into the SUT. After registration fails, the test calls `verify(sender, never()).send(any())`. What role does it play?

**Answer:** **Mock/test spy** because its job is to prove that an important interaction **did not occur**. That is a business constraint, not an arbitrary implementation detail.

**Exercise 3.** A `FakeLedger` class uses a `Map` to store balances, updates balances after transactions, and returns updated balances on subsequent reads. Is this a stub or a fake?

**Answer:** **Fake**, because it has real behavior and state following a simplified model. If a class only returned a fixed balance for any query to drive a test branch, that would be a **stub**.

**Exercise 4.** Is `Mockito.spy(...)` required to write a test spy?

**Answer:** **No**. An `@Mock` object used with `verify` or `ArgumentCaptor` to observe interactions also fulfills the test spy role. `Mockito.spy(...)` is an API that creates a spy wrapping a real object, characterized by calling real methods by default.

**Exercise 5.** After changing internal processing, the number of calls to `FeeCalculator.calculate()` changes from one to two while the final invoice remains correct. The test fails because of `verify(calculator, times(1))`. What should you examine?

**Answer:** Determine whether the number of calculations is a business contract. If not, remove that constraint and check the final amount along with important side effects. Only keep `times(1)` when the call count affects real behavior or risk, such as avoiding duplicate charges.

## Takeaways

**A test double is a role defined by each test's goal; Mockito is a tool for creating, configuring, and observing substitute objects.** Write down first what you want to prove: **need simulated data** → think of a stub; **need simple state that genuinely works** → think of a fake; **need to verify interactions** → use a mock/test spy; **only need to fill a parameter** → a dummy may suffice. Separating these two axes helps you apply stubbing, argument matchers, `verify`, and `ArgumentCaptor` in moderation, avoiding brittle tests on every refactor.
