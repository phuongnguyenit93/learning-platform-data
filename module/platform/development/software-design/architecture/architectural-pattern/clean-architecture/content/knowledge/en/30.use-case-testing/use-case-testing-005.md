# Verifying Required Side Effects and Operations Forbidden on Failure

Use-case testing must verify both the return value and the state changes a use case causes through its output ports. A successful operation may need to persist data and record an event; an operation that fails due to policy violation must stop before producing those side effects. In Clean Architecture, ports allow verifying this behavior without starting a web server, database, or framework.

## 1. Defining a Side-Effect Contract for Each Outcome

Before writing tests, specify clearly what must happen and what is forbidden on each branch:

| Scenario | Required side effects | Forbidden side effects |
| --- | --- | --- |
| Valid registration | Save user; append `UserRegistered` event to outbox | Do not create duplicate records or events |
| Email already exists | Return business error | Do not save user; do not append event |
| Saving user fails | Return infrastructure error | Do not append registration event |
| Writing outbox fails | Abort entire transaction | Do not leave saved user without its event |

Distinguish business errors from infrastructure errors. When an email already exists, the use case proactively rejects before writing data. When the database or outbox fails, the adapter must signal an error so the transaction can roll back. Both branches need tests, though their conditions and verification methods differ.

## 2. Placing Side Effects After Checks and Behind Ports

Consider a user registration use case. `TransactionBoundary` is the port allowing the adapter to run work inside a transaction; `EventOutbox` records events in the same transaction as user data. A separate process forwards events from the outbox to external systems.

```java
import java.util.function.Supplier;

interface TransactionBoundary {
    <T> T inTransaction(Supplier<T> work);
}

interface UserRepository {
    boolean existsByEmail(String email);
    void save(User user);
}

interface EventOutbox {
    void append(UserRegistered event);
}

record RegisterUserCommand(String email, String displayName) {}
record UserRegistered(String userId, String email) {}
record RegisterUserResult(String userId) {}

final class DuplicateEmail extends RuntimeException {}
final class User {
    final String id;
    final String email;
    final String displayName;

    User(String id, String email, String displayName) {
        this.id = id;
        this.email = email;
        this.displayName = displayName;
    }
}

final class RegisterUser {
    private final TransactionBoundary tx;
    private final UserRepository users;
    private final EventOutbox outbox;

    RegisterUser(TransactionBoundary tx, UserRepository users, EventOutbox outbox) {
        this.tx = tx;
        this.users = users;
        this.outbox = outbox;
    }

    RegisterUserResult execute(RegisterUserCommand command) {
        return tx.inTransaction(() -> {
            if (users.existsByEmail(command.email())) {
                throw new DuplicateEmail();
            }

            User user = new User(
                java.util.UUID.randomUUID().toString(),
                command.email(),
                command.displayName()
            );
            users.save(user);
            outbox.append(new UserRegistered(user.id, user.email));
            return new RegisterUserResult(user.id);
        });
    }
}
```

Ordering matters: check email first, then save the user and record the event. Both writes must happen inside the same transaction. If the outbox uses the same database, the `TransactionBoundary` adapter ensures both commit or both roll back together. Never send emails directly inside the transaction; a relay reads the outbox after commit and delivers with retry logic using an event ID to handle duplicate deliveries.

## 3. Verifying Required Side Effects on Success

Use mocks or fakes for ports to confirm the use case invokes the right operations, the right number of times, and with the right data. Example with JUnit 5 and Mockito:

```java
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.*;
import java.util.function.Supplier;
import org.junit.jupiter.api.Test;
import org.mockito.ArgumentCaptor;

class RegisterUserTest {
    @Test
    void saves_user_and_appends_registration_event() {
        var users = mock(UserRepository.class);
        var outbox = mock(EventOutbox.class);
        TransactionBoundary directTx = new TransactionBoundary() {
            public <T> T inTransaction(Supplier<T> work) { return work.get(); }
        };
        when(users.existsByEmail("a@example.com")).thenReturn(false);
        var useCase = new RegisterUser(directTx, users, outbox);

        var result = useCase.execute(
            new RegisterUserCommand("a@example.com", "An")
        );

        assertNotNull(result.userId());
        verify(users).existsByEmail("a@example.com");
        var saved = ArgumentCaptor.forClass(User.class);
        verify(users).save(saved.capture());
        assertEquals("a@example.com", saved.getValue().email);
        assertEquals("An", saved.getValue().displayName);

        var event = ArgumentCaptor.forClass(UserRegistered.class);
        verify(outbox).append(event.capture());
        assertEquals(result.userId(), event.getValue().userId());
        assertEquals("a@example.com", event.getValue().email());
        verifyNoMoreInteractions(users, outbox);
    }
}
```

The test confirms both saving and recording the event. Checking only `result` is insufficient: the use case might return the right result while forgetting to write to the outbox. Conversely, checking only that `save` was called does not prove data was mapped properly; inspect the key fields of objects passed across ports.

## 4. Verifying Forbidden Side Effects on Failure

When the email already exists, the use case must reject before writing. When saving fails, it must not continue to record the event:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.*;
import java.util.function.Supplier;
import org.junit.jupiter.api.Test;

class RegisterUserFailureTest {
@Test
void duplicate_email_does_not_save_or_append_event() {
    var users = mock(UserRepository.class);
    var outbox = mock(EventOutbox.class);
    TransactionBoundary directTx = new TransactionBoundary() {
        public <T> T inTransaction(Supplier<T> work) { return work.get(); }
    };
    when(users.existsByEmail("a@example.com")).thenReturn(true);
    var useCase = new RegisterUser(directTx, users, outbox);

    assertThrows(DuplicateEmail.class, () -> useCase.execute(
        new RegisterUserCommand("a@example.com", "An")
    ));

    verify(users).existsByEmail("a@example.com");
    verify(users, never()).save(any(User.class));
    verifyNoInteractions(outbox);
}

@Test
void persistence_failure_does_not_append_event() {
    var users = mock(UserRepository.class);
    var outbox = mock(EventOutbox.class);
    TransactionBoundary directTx = new TransactionBoundary() {
        public <T> T inTransaction(Supplier<T> work) { return work.get(); }
    };
    when(users.existsByEmail("a@example.com")).thenReturn(false);
    doThrow(new IllegalStateException("database unavailable"))
        .when(users).save(any(User.class));
    var useCase = new RegisterUser(directTx, users, outbox);

    assertThrows(IllegalStateException.class, () -> useCase.execute(
        new RegisterUserCommand("a@example.com", "An")
    ));

    verify(users).save(any(User.class));
    verifyNoInteractions(outbox);
}
}
```

`verifyNoInteractions` or `never()` makes forbidden side effects explicit. `InOrder` can be used when call ordering is part of the contract, such as requiring the user to be saved before appending the event. Avoid verifying every internal helper call; focus on ports representing business-meaningful side effects.

## 5. Testing Rollback and Out-of-Process Effects

Mocks in unit tests only verify invocations. They do not prove that a real database rolls back properly or that the outbox commits together with the business record. Add integration tests using real transactional adapters:

1. Simulate the outbox rejecting a write after the repository has executed its save command.
2. Execute the use case inside a real transaction and confirm the error propagates out.
3. Re-read the database in a new transaction and verify the user does not exist and the outbox contains no corresponding event.

If events are sent to a broker or email service, test the relay separately: committed events are delivered, transient failures are retried, and duplicate processing does not cause duplicate business effects. Never use a use-case unit test to assume a network call was rolled back; out-of-process effects require an outbox, idempotency, or an appropriate compensation mechanism.

## 6. Per-Use-Case Checklist

- List required side effects on the success path and verify call counts along with payloads.
- For each business error, verify that write or notification ports are never called.
- Simulate failure at every write point to confirm subsequent side effects do not execute.
- Verify ordering when ordering affects correctness.
- Use integration tests to verify transactions, rollbacks, and outbox behavior with real adapters.
- For out-of-process side effects, test retry and idempotency in the delivery component.

A well-tested use case clearly demonstrates both what it produces and what it strictly avoids producing on failure. Ports make these contracts testable independently of frameworks, while integration tests confirm that adapters uphold transactional and persistence guarantees.
