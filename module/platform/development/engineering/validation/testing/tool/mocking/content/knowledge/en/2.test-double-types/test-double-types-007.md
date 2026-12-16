# Writing test doubles manually as Java classes and comparing with auto-generated mocks

When a unit test needs to replace a dependency, Java allows us to manually write a class implementing the interface specifically for testing. Mockito can also generate a mock at runtime, configure responses, and record calls without writing that implementation class by hand. Both approaches are useful, but they address slightly different needs: **hand-written test doubles are well-suited when simple, meaningful, reusable behavior is needed; auto-generated mocks are well-suited when you need to control responses or verify interactions quickly.**

This lesson practices both approaches on the same user registration scenario. Through it, we will distinguish stubs, fakes, recording doubles, and Mockito mocks, know when to use each, and avoid turning test doubles into a complex replica of the real system.

## 1. A hand-written test double is just a Java class that can substitute for a dependency

Suppose `RegistrationService` checks whether an email already exists, saves the new user, and sends a welcome email. The two external dependencies are represented by interfaces:

```java
public interface UserRepository {
    boolean existsByEmail(String email);
    void save(User user);
}

public interface WelcomeMailer {
    void sendWelcome(String email);
}

public record User(String email) {}
```

The service receives its dependencies through its constructor:

```java
import java.util.Locale;
import java.util.Objects;

public final class RegistrationService {
    private final UserRepository users;
    private final WelcomeMailer mailer;

    public RegistrationService(UserRepository users, WelcomeMailer mailer) {
        this.users = Objects.requireNonNull(users);
        this.mailer = Objects.requireNonNull(mailer);
    }

    public RegistrationResult register(String rawEmail) {
        String email = Objects.requireNonNull(rawEmail)
            .trim()
            .toLowerCase(Locale.ROOT);
        if (email.isBlank()) {
            throw new IllegalArgumentException("Email không được để trống");
        }

        if (users.existsByEmail(email)) {
            return RegistrationResult.ALREADY_EXISTS;
        }

        users.save(new User(email));
        mailer.sendWelcome(email);
        return RegistrationResult.REGISTERED;
    }
}

enum RegistrationResult {
    REGISTERED,
    ALREADY_EXISTS
}
```

In production, `UserRepository` might be implemented with JDBC/JPA and `WelcomeMailer` might call an email service. A unit test for the service does not need those components. It only needs to pass in two other objects that fulfill the same interface contracts.

A hand-written test double class has no special Java syntax. It is usually a `private` or package-private class in the test directory that `implements` the interface to replace and provides the exact behavior the test requires. Because the service depends on interfaces, tests can choose a real implementation, an in-memory implementation, or a Mockito mock without changing the service logic.

## 2. Three common ways to write doubles manually

### Stub: returning a pre-determined answer

A stub helps force the service onto a specific branch. For example, to test duplicate emails, we want `existsByEmail(...)` to always return `true`:

```java
final class ExistingUserRepositoryStub implements UserRepository {
    @Override
    public boolean existsByEmail(String email) {
        return true;
    }

    @Override
    public void save(User user) {
        throw new AssertionError("Không được lưu người dùng đã tồn tại");
    }
}
```

The `save` method throws an error if called unexpectedly. This approach is useful when that call must be forbidden in the scenario under test. A stub only simulates the needed portion of the contract; it does not need to emulate the entire real repository.

### Fake: a simple implementation with working state

A fake implements a small version of real behavior. An in-memory repository is a classic example:

```java
import java.util.HashMap;
import java.util.Map;
import java.util.Optional;

final class InMemoryUserRepository implements UserRepository {
    private final Map<String, User> byEmail = new HashMap<>();

    @Override
    public boolean existsByEmail(String email) {
        return byEmail.containsKey(email);
    }

    @Override
    public void save(User user) {
        byEmail.put(user.email(), user);
    }

    Optional<User> findByEmail(String email) {
        return Optional.ofNullable(byEmail.get(email));
    }
}
```

This fake can save and look up users in memory, allowing tests to observe state after the service runs. It does not simulate database transactions, indexes, SQL, or concurrency. That simple scope is intentional: a fake only needs to be faithful enough to the contract used by unit tests.

### Recording double: recording received data

When you need to know who the service asked to email, you can write an object that records recipient addresses:

```java
import java.util.ArrayList;
import java.util.List;

final class RecordingWelcomeMailer implements WelcomeMailer {
    private final List<String> recipients = new ArrayList<>();

    @Override
    public void sendWelcome(String email) {
        recipients.add(email);
    }

    List<String> recipients() {
        return List.copyOf(recipients);
    }
}
```

This is a recording fake: it fulfills the email-sending contract at a minimal level by recording requests without sending real emails. Tests can inspect the `recipients()` list after calling the service. If a class wraps a real object, forwards calls to it, and simultaneously records or observes calls, it is closer to the *spy* role. The recording double above does not call a real email service, so it is not a spy in that sense.

## 3. Testing with hand-written double classes

The example below uses JUnit 5. The fake repository stores the new user, while the recording mailer captures email-sending requests:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.List;
import java.util.Optional;
import org.junit.jupiter.api.Test;

class RegistrationServiceManualDoubleTest {
    @Test
    void dangKyNguoiDungMoiThiLuuVaGuiEmailChaoMung() {
        var users = new InMemoryUserRepository();
        var mailer = new RecordingWelcomeMailer();
        var service = new RegistrationService(users, mailer);

        RegistrationResult result = service.register(" An@Example.com ");

        assertEquals(RegistrationResult.REGISTERED, result);
        assertEquals(Optional.of(new User("an@example.com")),
                     users.findByEmail("an@example.com"));
        assertEquals(List.of("an@example.com"), mailer.recipients());
    }

    @Test
    void emailDaTonTaiThiKhongGuiEmailChaoMung() {
        var mailer = new RecordingWelcomeMailer();
        var service = new RegistrationService(
            new ExistingUserRepositoryStub(), mailer
        );

        RegistrationResult result = service.register("an@example.com");

        assertEquals(RegistrationResult.ALREADY_EXISTS, result);
        assertTrue(mailer.recipients().isEmpty());
    }
}
```

In the first test, we verify the result, repository state, and recipient list. These observations represent the external behavior that users of the service care about. In the second test, the stub forces the service onto the duplicate-email branch; `save` fails the test immediately if the service violates the rule, while the recipient list confirms no welcome email was sent.

The strength of this approach is plain Java code: easy to set breakpoints in, readable behavior, reusable across multiple tests, and no mocking library required. On the other hand, each class must be written and maintained. If an interface changes, the hand-written classes must be updated accordingly; if you write overly general doubles, you may accidentally build a fake system larger than testing needs.

## 4. The same scenario with auto-generated mocks using Mockito

Mockito creates a mock object at runtime based on the type to replace. A mock can record calls, return configured values, and let tests verify interactions. We do not need to manually write `implements UserRepository` or `implements WelcomeMailer` classes for each test.

With JUnit 5, you can use `@Mock` together with `MockitoExtension`:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class RegistrationServiceMockitoTest {
    @Mock UserRepository users;
    @Mock WelcomeMailer mailer;

    @Test
    void dangKyNguoiDungMoiThiLuuVaGuiEmailChaoMung() {
        when(users.existsByEmail("an@example.com")).thenReturn(false);
        var service = new RegistrationService(users, mailer);

        RegistrationResult result = service.register(" An@Example.com ");

        assertEquals(RegistrationResult.REGISTERED, result);

        ArgumentCaptor<User> savedUser = ArgumentCaptor.forClass(User.class);
        verify(users).save(savedUser.capture());
        assertEquals(new User("an@example.com"), savedUser.getValue());
        verify(mailer).sendWelcome("an@example.com");
    }

    @Test
    void emailDaTonTaiThiKhongLuuVaKhongGuiEmail() {
        when(users.existsByEmail("an@example.com")).thenReturn(true);
        var service = new RegistrationService(users, mailer);

        RegistrationResult result = service.register("an@example.com");

        assertEquals(RegistrationResult.ALREADY_EXISTS, result);
        verify(users, never()).save(any(User.class));
        verifyNoInteractions(mailer);
    }
}
```

`when(...).thenReturn(...)` configures the mock repository's answer. `verify(...)` confirms meaningful calls, while `ArgumentCaptor` captures the actual `User` object passed to `save`. `never()` and `verifyNoInteractions(...)` express the forbidden interactions on the duplicate-email branch.

You can create mocks explicitly with `mock(UserRepository.class)` instead of annotations:

```java
UserRepository users = org.mockito.Mockito.mock(UserRepository.class);
WelcomeMailer mailer = org.mockito.Mockito.mock(WelcomeMailer.class);
```

`@Mock` is just a concise declaration syntax; mock creation is still performed by Mockito. Under the hood, it uses the configured mock maker to create an object capable of intercepting and recording calls. Specific implementation details may vary by mock maker, so when using it we should rely on the Mockito API rather than assuming a mock is always a specific kind of Java dynamic proxy.

Auto-generated mocks **do not inherently know the business rules** of a repository or mailer. They do not automatically become an in-memory database or a fake email service. Tests must configure the needed responses; otherwise, Mockito uses default answers according to the return type and active configuration. Therefore, explicitly stub outcomes that affect the logic branch under test.

## 5. Comparing the two approaches side by side

| Criterion | Hand-written test double | Auto-generated mock with Mockito |
| --- | --- | --- |
| How it is created | Write a class that `implements` the interface and define its behavior. | Call `mock(...)` or use `@Mock`. |
| Behavior | Can hold simple logic, in-memory state, or recorded data. | Primarily responds per stubbing and records interactions. |
| Checking outcomes | Typically checks state stored by the fake or return values. | Checks return values, `verify`, `ArgumentCaptor`, and matchers. |
| Reusability | Good when a stable fake is shared across many tests. | Good for scenarios needing per-test custom configuration. |
| Initial cost | Effort to write the class and helper methods. | Minimal boilerplate; requires understanding API and matcher rules. |
| Risks | Fake drifts from the real contract or bloats into a second implementation. | Tests couple tightly to interaction details, over-stub, or over-verify. |
| Required libraries | Java and a test framework; no mocking library required. | Mockito and its corresponding test integration setup. |

Neither option is always better. If many tests need an in-memory repository with consistent behavior, a hand-written fake is often clearer and saves configuration effort. If a test only needs to force `existsByEmail` to return `true` and confirm `save` was not called, a Mockito mock is concise. For pure collaborators without external side effects, sometimes using the real object directly is simpler than both approaches.

## 6. Avoiding hard-to-maintain doubles

**Do not rewrite the entire real system inside a fake.** `InMemoryUserRepository` only needs to save and find by email for the tests using it. If a fake starts simulating transactions, locks, indexes, retries, and every database behavior, maintenance costs rise and it still cannot prove the real database works properly. Those properties require integration tests with an appropriate database.

**Do not use a stub returning the same answer for every input if that hides bugs.** `ExistingUserRepositoryStub` intentionally returns `true` for every email because the test has only one scenario. If reusing a stub across multiple scenarios, allow configuring specific emails or use a stateful fake to avoid producing unrealistic results.

**Do not turn a recording fake into a counter of every internal detail.** Recording email recipients is useful because that is an effect worth guaranteeing. Recording every getter, every property read, and the order of minor steps with no business meaning will cause tests to fail when refactoring.

**Do not verify Mockito interactions just because you can.** A test should usually assert observable outputs or state first. Use `verify` when that call itself is the contract: such as sending an email after successful registration, or strictly not sending when the email already exists. Avoid `verifyNoMoreInteractions` if additional calls do not affect the requirement.

**Do not confuse a mock with a fake.** A Mockito mock normally has no business logic of a real repository; it answers according to stubbing. A hand-written fake can handle multiple consecutive operations and maintain state. Both are test doubles, yet they provide different kinds of evidence.

**Do not let doubles depend on production implementations.** A test double should implement the interface's public contract. If a fake needs to call internal classes of the real repository directly, the isolation boundary has blurred and the fake can become hard to understand.

## 7. Process for choosing how to write a double

Before creating a test double class or adding `@Mock`, identify the specific goal:

1. **Need to force an answer to test a branch?** Use a hand-written stub or Mockito's `when(...).thenReturn(...)`.
2. **Need a component with simple state across multiple calls?** Use a fake, such as an in-memory repository.
3. **Need to record an effect to inspect outgoing data?** Use a recording fake or a mock combined with `ArgumentCaptor`.
4. **Need to observe a real object while keeping its behavior?** Consider a spy; use only when truly necessary, because the real object can still produce external side effects.
5. **Need to test an adapter against a real database, filesystem, or API?** Write an integration/contract test at that boundary; mocks cannot prove real connectivity works.
6. **Is the double becoming longer or harder to understand than the logic under test?** Narrow the contract used by the test, or consider using a simple real object.

### Self-check exercise

An `InventoryService` calls `InventoryRepository.findQuantity(sku)` and `InventoryRepository.save(stock)`. You want to test that when stock is less than the ordered quantity, the service returns `INSUFFICIENT_STOCK` and does not save changes.

- If you only want to force `findQuantity` to return `2`, which kind of double should you use?
- If multiple tests need to add, deduct, and query stock across multiple calls, which kind is more suitable?
- If using Mockito, which interaction should be verified?

**Hint:** Either a hand-written stub or a Mockito stub can return `2`. If you need a stateful inventory model across multiple operations, an in-memory fake is more suitable. With a Mockito mock, you can verify `save` was not called; you should also assert the `INSUFFICIENT_STOCK` result. There is no need to verify auxiliary read calls if they are not part of the service's contract.

A good test double helps the test control the scenario and observe the necessary behavior. Write a Java class yourself when that simple behavior has reuse value; use a Mockito mock when configuring responses and verifying interactions is the most concise way to express the requirement. Whichever you choose, tests should focus on the contract of the unit under test so they remain valuable after internal structures are refactored.
