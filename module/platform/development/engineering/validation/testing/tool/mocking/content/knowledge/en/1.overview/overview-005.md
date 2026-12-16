# The Role of Mocking in Unit Tests and Its Limits in Integration Tests

## 1. Why Is Mocking Needed?

In **unit tests**, the primary goal is to verify whether a small unit of behavior (such as a method or a class) makes the right decision given specific inputs and scenarios. The class under test often collaborates with dependencies such as a repository, HTTP client, email sender, or system clock. If all real dependencies are executed, a test for a business rule might fail due to the network, database, or an external service, making the root cause hard to pinpoint.

**Mocking** is the technique of replacing a collaborator with a *test double* controlled by the test. With Mockito in Java, we can configure return values (*stubbing*), trigger scripted errors, and verify that calls occurred (*verification*). As a result, tests can:

- **Isolate business rules:** proactively create success scenarios, invalid data cases, or dependency failures.
- **Run fast and deterministically:** avoid starting a database or depending on the network for every logic test.
- **Pinpoint bugs more easily:** when inputs and dependency behaviors are controlled, failures typically point close to the unit under test.
- **Observe critical interactions:** for example, sending a welcome email only after saving a user succeeds.

Point to remember: **mocks prove the unit's behavior under constructed assumptions; they do not prove that real components can connect and work properly together.** That is the core difference between unit tests and integration tests.

## 2. Distinguishing Mock, Stub, Fake, and Spy

The following concepts all belong to the *test double* family, but differ in how they are used:

| Type | Characteristics | Example | When appropriate |
| --- | --- | --- | --- |
| **Stub** | Provides predetermined answers; the test usually cares about the unit under test's output. | Simulated repository returning "email already exists". | Testing execution branches based on data returned by a dependency. |
| **Mock** | A test double that allows verifying interactions, such as which method was called, how many times, and with what arguments. | Confirming a welcome email was sent after saving an account. | When calling a collaborator is part of the behavioral requirement. |
| **Fake** | Has a working implementation, usually simpler than the real one. | Repository storing data in an in-memory `HashMap`. | When meaningful state and operation sequences are needed without a real DB. |
| **Spy** | Wraps a real object; runs real code by default while still observing or overriding selected calls. | Tracking a real calculator and overriding one expensive method. | Special cases where most real behavior must be preserved. |

In Mockito, `mock(Interface.class)` creates a substitute object; we typically use `when(...).thenReturn(...)` to turn it into a **stub** for a scenario, and `verify(...)` when interaction verification is needed. Thus, "mock" and "stub" in Mockito code can refer to **the same object**, while describing **two different testing purposes**. A *fake* is typically written as a separate class; a *spy* is created via `spy(realObject)`.

Not every dependency needs to be mocked. Immutable values, pure functions, and simple domain objects should usually be used for real: they help tests reflect the implemented logic accurately.

## 3. Choosing Isolation Boundaries

For example, `RegistrationService` must enforce the rules:

1. Check whether the email is already in use.
2. Hash the password and save the user if the email is available.
3. Only after saving succeeds, request sending a welcome email.

The unit under test is the business decisions and sequencing of `RegistrationService`. The ports `UserRepository`, `PasswordHasher`, and `WelcomeEmailSender` are collaborators that can be replaced with Mockito in the **service's unit tests**.

```java
record User(String email, String passwordHash) {}

interface UserRepository {
    boolean existsByEmail(String email);
    User save(User user);
}

interface PasswordHasher {
    String hash(String rawPassword);
}

interface WelcomeEmailSender {
    void sendWelcome(String email);
}

class RegistrationService {
    private final UserRepository repository;
    private final PasswordHasher hasher;
    private final WelcomeEmailSender emailSender;

    RegistrationService(UserRepository repository,
                        PasswordHasher hasher,
                        WelcomeEmailSender emailSender) {
        this.repository = repository;
        this.hasher = hasher;
        this.emailSender = emailSender;
    }

    void register(String email, String rawPassword) {
        if (repository.existsByEmail(email)) {
            throw new IllegalArgumentException("Email đã tồn tại");
        }

        User user = new User(email, hasher.hash(rawPassword));
        User saved = repository.save(user);
        emailSender.sendWelcome(saved.email());
    }
}
```

The code above uses `record` syntax (Java 16+). In projects using older Java versions, `record` can be replaced with standard data classes; the testing idea remains unchanged.

## 4. Unit Testing with JUnit 5 and Mockito

Assume the project has added JUnit Jupiter, Mockito, and the `mockito-junit-jupiter` integration. `@ExtendWith(MockitoExtension.class)` initializes `@Mock` fields and helps detect unnecessary stubbing. The example below uses the service's real constructor so dependencies remain explicit.

```java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.*;

@ExtendWith(MockitoExtension.class)
class RegistrationServiceTest {
    @Mock UserRepository repository;
    @Mock PasswordHasher hasher;
    @Mock WelcomeEmailSender emailSender;

    RegistrationService service;

    @BeforeEach
    void setUp() {
        service = new RegistrationService(repository, hasher, emailSender);
    }

    @Test
    void register_savesHashedPasswordAndSendsWelcomeEmail() {
        // Arrange: build just enough simulated world for the scenario.
        when(repository.existsByEmail("lan@example.com")).thenReturn(false);
        when(hasher.hash("plain-password")).thenReturn("hashed-value");
        when(repository.save(any(User.class)))
            .thenAnswer(invocation -> invocation.getArgument(0));

        // Act.
        service.register("lan@example.com", "plain-password");

        // Assert: inspect data sent across the storage boundary.
        ArgumentCaptor<User> userCaptor = ArgumentCaptor.forClass(User.class);
        verify(repository).save(userCaptor.capture());
        User savedArgument = userCaptor.getValue();
        assertEquals("lan@example.com", savedArgument.email());
        assertEquals("hashed-value", savedArgument.passwordHash());

        // Verify meaningful business side effect.
        verify(emailSender).sendWelcome("lan@example.com");
    }

    @Test
    void register_whenEmailExists_doesNotSaveOrSendEmail() {
        when(repository.existsByEmail("lan@example.com")).thenReturn(true);

        assertThrows(IllegalArgumentException.class,
            () -> service.register("lan@example.com", "plain-password"));

        verify(repository, never()).save(any(User.class));
        verifyNoInteractions(hasher, emailSender);
    }
}
```

In the success test:

- `when(...).thenReturn(...)` configures **stubbing**: the service receives predetermined answers when querying the repository and hasher.
- `thenAnswer(invocation -> invocation.getArgument(0))` makes `save` return the exact object passed in; this is merely a test assumption, **not an ORM or database test**.
- `verify(repository).save(...)` proves the service requested saving a user. `ArgumentCaptor<User>` captures the argument to compare the email and hashed password.
- `verify(emailSender).sendWelcome(...)` confirms the notification behavior is requested on the success path.

In the duplicate-email test, we do not stub the hasher or `save` because this branch must not call them. The test verifies the right exception is thrown and **no unintended side effects occur**. For many unit tests, asserting the output or resulting state is enough; only add `verify` when the interaction is an actual requirement.

### When to Use Argument Matchers vs. ArgumentCaptor?

**Argument matchers** fit when you only care about a condition on the passed argument; **ArgumentCaptor** fits when you need to extract an object passed across a boundary and assert multiple properties.

```java
// Matcher: verify a save command has the required key properties.
verify(repository).save(argThat(user ->
    user.email().endsWith("@example.com")
        && !user.passwordHash().equals("plain-password")));

// Captor: extract the passed object and assert each property individually.
ArgumentCaptor<User> captor = ArgumentCaptor.forClass(User.class);
verify(repository).save(captor.capture());
assertEquals("lan@example.com", captor.getValue().email());
```

The two snippets above illustrate **two alternative approaches** in separate tests; if placed alongside the previous test on the same mock, `verify` still checks the same call. When using a matcher on a multi-parameter call, you must use matchers for **all** parameters in that call (e.g., `verify(gateway).reserve(eq("sku-1"), anyInt())`); avoid mixing a matcher with a raw argument. Matchers like `anyString()` do not match `null`; choose matchers that accurately reflect valid data.

### When Testing Exceptions from a Dependency

For example, an email gateway may fail. For `void` methods, Mockito supports `doThrow(...).when(...)`:

```java
doThrow(new IllegalStateException("SMTP unavailable"))
    .when(emailSender).sendWelcome("lan@example.com");

assertThrows(IllegalStateException.class,
    () -> service.register("lan@example.com", "plain-password"));
```

This snippet only illustrates syntax and assumes the repository/hasher stubs are set up as in the success path. In a real system, determine the business requirement first: should an email failure roll back registration, record it for retry, or enqueue an event? **Never treat the current source code's reaction as a specification without checking requirements.**

## 5. Spy Is a Case Requiring Caution

A spy differs from a standard mock because unstubbed calls can execute real code, including accessing state or producing unintended side effects. If you must stub a method on a spy, `doReturn(...).when(spy)` is generally safer than `when(spy.method()).thenReturn(...)`, because `spy.method()` inside `when(...)` can run immediately during setup.

```java
var realList = new java.util.ArrayList<String>();
var spyList = spy(realList);

doReturn("giả lập").when(spyList).get(0);
assertEquals("giả lập", spyList.get(0));
```

This example illustrates the mechanical difference, not a recommendation to spy on collections in real unit tests. Spying on a complex business class often makes tests hard to understand because the test partially depends on internal implementation. Prefer separating dependencies via interfaces or constructors when behavior needs isolation.

## 6. What Are the Limits of Mocking in Integration Tests?

**Integration tests** verify that multiple real components collaborate across an integration boundary: service with ORM and database, application with HTTP stack, or publisher with message broker. If you mock the very component that forms the boundary under test, the test cannot catch bugs at that boundary.

| Testing goal | What should be real | What can use test doubles | What the test proves |
| --- | --- | --- | --- |
| Unit test of registration rules | `RegistrationService` and pure domain objects | Repository, hasher, email gateway | Service handles orchestrated scenarios properly. |
| Integration test of user persistence | Real repository, ORM mapping, test database, and transactions | Email sender or external systems outside scope | Queries, mappings, constraints, and transactions work against a real DB. |
| Integration test of calling an HTTP service | Real HTTP client, serializer, request config, response handler | External server replaced by an HTTP stub server with controlled responses | Application sends real HTTP requests and handles responses per the simulated contract. |
| End-to-end test of registration flow | Most components and near-production deployment paths | Only external systems needing isolation in the test environment | Main flow works across layers from input to output. |

For example:

- If you mock `UserRepository.save(...)`, the test **cannot catch** wrong column names, JPA mapping errors, unique constraints, or transaction rollbacks. To test those failures, run the real repository and database in a test environment (such as a database container matching production).
- If you directly mock HTTP client methods, the test **cannot catch** wrong URLs, headers, serialization, timeouts, or status code handling. To test the client, keep the real HTTP client and use an HTTP stub server such as WireMock on the other end; this is still an integration test **against a simulated contract**, and does not yet prove the partner's live server is actually compatible.
- If you mock the entire service in a controller test, the test can verify routing/validation or controller responses within its designed scope, yet **does not prove** the controller → service → repository flow works end to end.

Mocking still has a place in integration tests, but only at **boundaries outside the integration target**. For instance, a "service ↔ database" integration test can isolate the email gateway so tests do not send real emails, while keeping the real repository and database. Conversely, if the target is the email-sending contract, use the real email adapter/client against a test server or suitable protocol simulator.

## 7. Verify Just Enough Interactions to Avoid Brittle Tests

Checking too many call details causes tests to fail during refactoring even when observable behavior does not change. Distinguish:

- **Contract interactions:** "only save one account when the email is unused", "do not send email when registration is rejected". These `verify` calls are valuable because deviations affect outcomes or external side effects.
- **Implementation details:** "must call helper A before helper B", "call getter exactly once", "never call any other method". These constraints usually carry no business meaning and lock the test to the current structure.

Some practical guidelines:

1. **Prefer asserting results/state** when the unit has observable outcomes. Use `verify` for important side effects or "must not happen" rules.
2. **Stub minimally** for the current scenario's data. Avoid setting up batches of unused shared stubs; Mockito strict stubbing can flag redundant stubs.
3. **Do not default to `verifyNoMoreInteractions(...)` in every test.** It easily causes valid additions like logging or legitimate internal calls to break tests even when the contract is unchanged.
4. **Avoid deep mock chains** like `order.getCustomer().getAddress().getZipCode()` with nested fake objects. That is often a sign the unit depends too heavily on a collaborator's internal structure.
5. **Do not mock the object under test itself.** Instantiate the real object and mock only the collaborators needing isolation. If a business rule lives in a pure class, test that class directly.
6. **Do not use mocks to hide integration issues.** A green test with mocked repository/HTTP clients must be complemented by tests using real adapters at the right risk boundaries.

For example, if persistence changes from `repository.save(user)` to an event-publishing mechanism while the business still guarantees account creation, a unit test verifying the exact **`save` call** will fail and need updating to the new contract. Therefore, name tests after behavior, pick appropriate subjects under test, and avoid treating internal call order as a stable specification unless requirements demand it.

## 8. Choosing the Test Type Based on the Question to Answer

Before writing a test, state clearly what evidence you need:

| Question | Suitable test type and technique |
| --- | --- |
| If an email already exists, does the service reject it and skip sending mail? | Unit test; stub `existsByEmail`, assert exception, verify no email sent. |
| Is the password transformed before being passed to the storage port? | Unit test; stub hasher, use `ArgumentCaptor` on the `save` argument. |
| Does the repository persist columns, unique constraints, and rollbacks properly? | Integration test with real repository, ORM, and DB. |
| Does the client send JSON, headers, and handle responses properly? | Integration/contract test with real HTTP client and HTTP stub server. |
| Can users register successfully through the API after deployment? | End-to-end test on a staging/test environment with required connections. |

**Self-check before finishing a test:** which unit is being verified, which mocks are establishing assumptions, which assertions truly reflect requirements, and which integration risks still need another test? Answering these four questions helps keep Mockito in proper proportion: unit tests stay fast and clear, while integration tests stay real enough to catch bugs at component seams.
