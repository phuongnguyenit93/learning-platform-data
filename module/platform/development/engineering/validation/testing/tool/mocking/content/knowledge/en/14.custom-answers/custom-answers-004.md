# `returnsFirstArg` and Appropriate `AdditionalAnswers` Utilities

## Learning Objectives

When stubbing a method with Mockito, sometimes the return value is not a fixed constant. There are cases where a repository returns the exact object it just received, a factory selects one of its arguments, or a state source returns results in sequence. We could write a custom `Answer` callback for each case, but Mockito already provides built-in utilities in **`AdditionalAnswers`**.

In the **Custom Answers** chapter of the test-double and Mockito practice module, this lesson helps you:

- Use `thenAnswer(AdditionalAnswers.returnsFirstArg())` when the required result is the first argument.
- Choose `returnsSecondArg()`, `returnsLastArg()`, or `returnsArgAt(index)` when a different argument needs to be returned.
- Use `returnsElementsOf(...)` to simulate a deterministic sequence of responses.
- Understand when to write a custom `Answer<T>` using `InvocationOnMock`.
- Recognize the limitations of `AdditionalAnswers`: return-type compatibility, call ordering, object mutability, and side effects.
- Keep tests clear by simulating only the dependency behavior that the SUT actually needs.

## 1. What Are `Answer` and `thenAnswer`?

Standard stubbing declares a specific result:

```java
when(repository.findById("USR-7")).thenReturn(Optional.of(user));
```

When the result needs to depend on **the current call**, we can use `thenAnswer(...)`. An `Answer<T>` is a callback that Mockito invokes when a mock receives a call matching the stub. The callback receives an `InvocationOnMock`, from which it can read the arguments and determine the result.

```java
when(gateway.echo(anyString())).thenAnswer(invocation -> {
    String value = invocation.getArgument(0);
    return value;
});
```

The example above returns the string passed into it. Mockito has a built-in utility for that exact behavior: `AdditionalAnswers.returnsFirstArg()`.

```java
when(gateway.echo(anyString()))
    .thenAnswer(AdditionalAnswers.returnsFirstArg());
```

Both approaches yield the same result in this case. Using the built-in utility is shorter and immediately signals the intent to readers: **return the first argument**.

## 2. Practical Example: A Repository Returning the Saved Entity

A repository often accepts an entity from a service and returns the saved entity. In production, the repository might write to a database, generate a key, or apply persistence rules. In a service unit test, we only want to simulate a simple contract: the repository returns **the exact object it received**.

**Application code (Java 17+):**

```java
record User(String email, String displayName) {}

interface UserRepository {
    User save(User user);
}

final class RegistrationService {
    private final UserRepository users;

    RegistrationService(UserRepository users) {
        this.users = users;
    }

    User register(String email, String displayName) {
        if (email == null || email.isBlank()
                || displayName == null || displayName.isBlank()) {
            throw new IllegalArgumentException("Email and name are required");
        }

        User user = new User(email.trim(), displayName.trim());
        return users.save(user);
    }
}
```

**Unit test using `returnsFirstArg()`:**

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertSame;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.AdditionalAnswers;
import org.mockito.ArgumentCaptor;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class RegistrationServiceTest {
    @Mock UserRepository users;

    @Test
    void returnsTheUserPassedToRepository() {
        when(users.save(any(User.class)))
            .thenAnswer(AdditionalAnswers.returnsFirstArg());
        RegistrationService service = new RegistrationService(users);

        User result = service.register("  an@example.com  ", "  An  ");

        ArgumentCaptor<User> captor = ArgumentCaptor.forClass(User.class);
        verify(users).save(captor.capture());

        assertEquals(new User("an@example.com", "An"), captor.getValue());
        assertSame(captor.getValue(), result);
    }
}
```

Reading the test in three phases:

1. **Given:** the mock `users` is configured so `save(user)` returns the first argument. The SUT `RegistrationService` remains the real object.
2. **When:** calling `register(...)`; the service normalizes the email/name, creates a new `User`, and passes it to the repository.
3. **Then:** the captor captures the actual argument passed. `assertEquals` checks the contents, while `assertSame` verifies that the result returned by the service is the exact same reference received by the repository.

Here `any(User.class)` matches a non-null `User`; `capture()` acts as a matcher inside `verify`, so there is only one argument and no extra `eq(...)` is needed.

### What `returnsFirstArg()` Does Not Do

`returnsFirstArg()` **does not write to a database**, does not generate IDs, does not copy objects, and does not populate default values on an entity. It only returns the exact first argument of the mock call. If the real repository is responsible for generating IDs or updating creation timestamps, the test needs a stub simulating that behavior or separate tests for the persistence adapter.

Because it returns the same reference, mutating the object after the mock call can be observed through both the original variable and the result variable. If you need an immutable snapshot, use immutable value objects or make a copy yourself inside a custom `Answer`.

## 3. Other Argument-Returning Utilities

Besides `returnsFirstArg()`, Mockito provides utilities in the same family:

| Utility | Behavior |
|---|---|
| `returnsFirstArg()` | Returns the argument at the first position (index `0`) |
| `returnsSecondArg()` | Returns the second argument (index `1`) |
| `returnsLastArg()` | Returns the last argument |
| `returnsArgAt(index)` | Returns the argument at the specified 0-based index |

**Example selecting a fallback argument:**

```java
interface LabelSelector {
    String choose(String preferred, String fallback);
}
```

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.Test;
import org.mockito.AdditionalAnswers;

class LabelSelectorTest {
    @Test
    void returnsSecondArgument() {
        LabelSelector selector = mock(LabelSelector.class);
        when(selector.choose(anyString(), anyString()))
            .thenAnswer(AdditionalAnswers.returnsSecondArg());

        assertEquals("backup", selector.choose("primary", "backup"));
    }
}
```

If using `returnsArgAt(1)`, the result is the same:

```java
when(selector.choose(anyString(), anyString()))
    .thenAnswer(AdditionalAnswers.returnsArgAt(1));
```

These utilities are only appropriate when **the selected argument's type is compatible with the method's return type**. For example, `String choose(String, String)` can return a `String` argument; whereas `String format(User user)` cannot safely be asked to return a `User` directly.

For APIs with multiple parameters of the same type, `returnsArgAt(index)` explicitly states the choice by position. However, if parameter order is hard to remember or its business meaning is unclear, consider writing a custom `Answer` with readable variable names instead of scattering numbers like `0`, `1`, `2` in tests.

## 4. `returnsElementsOf(...)`: Providing Sequential Results

Some dependencies are called multiple times and return the next element each time, such as a simulated status feed or a test code generator. `AdditionalAnswers.returnsElementsOf(collection)` supplies sequential answers from a collection:

```java
interface StatusFeed {
    String nextStatus();
}
```

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import java.util.List;
import org.junit.jupiter.api.Test;
import org.mockito.AdditionalAnswers;

class StatusFeedTest {
    @Test
    void returnsConfiguredElementsInSequence() {
        StatusFeed feed = mock(StatusFeed.class);
        when(feed.nextStatus()).thenAnswer(
            AdditionalAnswers.returnsElementsOf(
                List.of("UP", "DEGRADED", "UP")
            )
        );

        assertEquals("UP", feed.nextStatus());
        assertEquals("DEGRADED", feed.nextStatus());
        assertEquals("UP", feed.nextStatus());
        verify(feed, times(3)).nextStatus();
    }
}
```

In this example, the test controls three results in order without needing a real clock or monitoring service. By the utility's behavior, once the collection is exhausted, the last element continues to be returned on subsequent calls. Therefore, if the test cares about the number of calls, verify the expected count with `times(n)`; do not assume the mock will automatically throw an exception when the collection runs out.

**Distinction from `thenReturn(a, b, c)`:** both can produce a sequence of answers. `thenReturn(a, b, c)` fits a small number of inline values; `returnsElementsOf(collection)` is useful when the data is already prepared in a collection. For long scenarios or ones depending on each call's arguments, a custom `Answer` can be easier to read.

## 5. When Should You Write a Custom `Answer`?

Built-in utilities work well for simple behaviors: returning an argument, picking a position, or emitting a sequence of values. When the result needs **to be computed from multiple arguments**, construct a new object, or follow a specific rule, writing a `thenAnswer(...)` lambda is clearer.

For example, an invoice-creation gateway receives an order ID and a total amount, then returns an invoice with a persistence-generated ID:

```java
record Invoice(String id, String orderId, long total) {}

interface InvoiceGateway {
    Invoice create(String orderId, long total);
}
```

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.ArgumentMatchers.anyLong;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.Test;
import org.mockito.invocation.InvocationOnMock;

class InvoiceGatewayTest {
    @Test
    void createsDeterministicInvoiceFromInvocationArguments() {
        InvoiceGateway gateway = mock(InvoiceGateway.class);
        when(gateway.create(anyString(), anyLong())).thenAnswer(
            (InvocationOnMock invocation) -> {
                String orderId = invocation.getArgument(0);
                Long total = invocation.getArgument(1);
                return new Invoice("INV-100", orderId, total);
            }
        );

        Invoice invoice = gateway.create("ORD-42", 250_000L);

        assertEquals(
            new Invoice("INV-100", "ORD-42", 250_000L),
            invoice
        );
    }
}
```

Inside the callback:

- `invocation.getArgument(0)` retrieves the first positional argument, here `orderId`.
- `invocation.getArgument(1)` retrieves the second argument; the `long` value is boxed into `Long`.
- The lambda returns a new `Invoice`, matching the return type of `InvoiceGateway.create(...)`.

This is a **mock's Answer**, not real persistence logic. If the callback starts containing extensive invoice-calculation, tax, discount, or state rules, the test may be duplicating production logic and becoming untrustworthy. Keep Answers short, deterministic, and limited to simulating the part of the dependency contract the SUT needs.

## 6. `delegatesTo(...)`: Delegating to Another Implementation

`AdditionalAnswers.delegatesTo(delegate)` creates an `Answer` that forwards calls to another object. It can be useful when you want to mock an interface while having default methods handled by a concrete implementation:

```java
interface GreetingFormatter {
    String format(String name);
}

final class DefaultGreetingFormatter implements GreetingFormatter {
    @Override
    public String format(String name) {
        return "Hello, " + name;
    }
}
```

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;

import org.junit.jupiter.api.Test;
import org.mockito.AdditionalAnswers;

class DelegatingFormatterTest {
    @Test
    void delegatesCallsToConfiguredImplementation() {
        GreetingFormatter delegate = new DefaultGreetingFormatter();
        GreetingFormatter formatter = mock(
            GreetingFormatter.class,
            AdditionalAnswers.delegatesTo(delegate)
        );

        assertEquals("Hello, An", formatter.format("An"));
        verify(formatter).format("An");
    }
}
```

Unlike `returnsFirstArg()`, `delegatesTo(...)` actually calls the delegated implementation. As a result, the delegate's side effects and state can still occur. This is a way to create a mock with a forwarding **default answer**, not a way to completely isolate a dependency. Use it only when delegation is intentional; in ordinary unit tests, mocking a dependency and explicitly stubbing the needed methods is usually easier to read.

## 7. When Should You Not Use a Custom Answer?

Not every stub needs `thenAnswer`. If the inputs and results are already known, `thenReturn` is usually shorter and easier to understand:

```java
when(repository.findById("USR-7"))
    .thenReturn(Optional.of(new User("an@example.com", "An")));
```

Choose the simplest API that accurately expresses the behavior:

| Need | Preferred syntax |
|---|---|
| Fixed input, fixed result | `when(...).thenReturn(value)` |
| Call returns its first argument | `thenAnswer(AdditionalAnswers.returnsFirstArg())` |
| Return the second or another positional argument | `returnsSecondArg()`, `returnsArgAt(index)` |
| Return elements in sequence | `returnsElementsOf(collection)` or `thenReturn(a, b, c)` |
| Compute result from multiple arguments | Lambda `thenAnswer(invocation -> ...)` |
| Forward calls to another implementation | `delegatesTo(delegate)`, if side effects are acceptable |
| `void` method needs conditional behavior | `doAnswer(...).when(mock)...` or `doThrow(...)` |

### `returnsFirstArg()` Is Not for `void` Methods

A `void` method has no return value to accept a result from `returnsFirstArg()`. If you need to simulate side effects or observe arguments of a `void` method, you can use `doAnswer(...).when(mock)...`, or more often simply use `ArgumentCaptor` in verification:

```java
interface AuditSink {
    void record(String event);
}

AuditSink audit = org.mockito.Mockito.mock(AuditSink.class);
audit.record("USER_REGISTERED");

org.mockito.ArgumentCaptor<String> eventCaptor =
    org.mockito.ArgumentCaptor.forClass(String.class);
org.mockito.Mockito.verify(audit).record(eventCaptor.capture());
org.junit.jupiter.api.Assertions.assertEquals(
    "USER_REGISTERED",
    eventCaptor.getValue()
);
```

The example above checks the argument sent to the mock; there is no need to create an Answer just to collect one parameter.

## 8. Limitations and Common Mistakes

| Symptom | Cause | Resolution |
|---|---|---|
| `ClassCastException` when calling a `returnsFirstArg()` stub | First argument type is incompatible with return type | Use only when types are compatible; if conversion is needed, write an explicit custom Answer |
| Result is not an object saved in the database | `returnsFirstArg()` only returns the argument, without performing persistence | Explicitly stub persistence IDs/results or test the adapter separately |
| Test sees mutated object after capture | Captor/Answer holds a reference, does not auto-copy | Use immutable objects or copy explicitly |
| Sequence repeats after the last element | `returnsElementsOf` keeps returning the last element once collection is exhausted | Verify call count or use a custom Answer if different behavior is desired |
| `getArgument(index)` retrieves wrong data | Wrong parameter order or index | Remember indices start at `0`; assign named variables immediately in the callback |
| Stub is hard to understand with many conditions | Answer contains too much business logic | Move rules into the real SUT or a small fake, and stub simple responses |
| Used `delegatesTo` but real I/O still happens | Calls are forwarded to the real implementation | Delegate only when side effects are controlled; use a plain mock when isolation is needed |

### Notes on Matchers and Data Types

For example, `when(repository.save(any(User.class)))` only matches a non-null `User`. If a method has overloads or generic arguments, make the matcher type explicit so Java picks the right overload. When a call uses a matcher, all remaining arguments in the same call must use corresponding matchers, such as `eq(...)`.

Do not use `any()` as a real value to call a non-mock Java object. Matchers only have meaning inside Mockito stubbing/verification. For primitives, use typed matchers like `anyLong()` instead of casting a placeholder that might be `null` and fail on unboxing.

## 9. What Should a Good Test Verify?

When using `AdditionalAnswers`, remember three layers of responsibility:

1. **The real SUT** decides business behavior, such as normalizing data before saving.
2. **Mocks and Answers** simulate dependency responses, such as a repository returning the entity it just received.
3. **Assertions and verifications** prove outputs or interactions belonging to the contract, such as verifying the object was normalized and passed to the repository.

Do not treat configuring `returnsFirstArg()` as proof that the service works properly. If the service forgets to call the repository, the Answer never runs; if the service passes wrong data, the Answer may simply return that same wrong data. Check both **SUT outputs** and **boundary arguments** when both are part of the requirements.

A useful self-check is to temporarily alter a rule: remove the `trim()` step in `RegistrationService.register(...)`. The test should catch that change via the assertion on the captured user. After observing the failure, restore the correct code. This evaluates whether the test actually protects the data sent to the dependency or merely accepts a default result.

## 10. Knowledge Self-Check

**Question 1.** What will `when(repository.save(any(User.class))).thenAnswer(AdditionalAnswers.returnsFirstArg())` return?

**Answer:** The exact `User` object in the first argument of the `save` call matching the stub, with the same reference, without automatically copying it or writing to a database.

**Question 2.** A method `String choose(String preferred, String fallback)` needs to return its second argument. Which utility is appropriate?

**Answer:** `AdditionalAnswers.returnsSecondArg()` or `AdditionalAnswers.returnsArgAt(1)`; the index of `returnsArgAt` starts at `0`.

**Question 3.** To have a mock return `"UP"`, `"DOWN"`, `"UP"` across three calls in order, what can be used?

**Answer:** `AdditionalAnswers.returnsElementsOf(List.of("UP", "DOWN", "UP"))`, along with verifying the call count if the call limit is part of the contract.

**Question 4.** Is `returnsFirstArg()` suitable when a method accepts a `User` but returns a `String`?

**Answer:** No. The argument type and return type are incompatible; write a custom Answer to build an appropriate string or stub a specific value.

**Question 5.** Does `returnsElementsOf(...)` automatically throw `NoSuchElementException` when it runs out of elements?

**Answer:** No. The utility continues returning the last element. If the requirement is to throw an error when exhausted, a custom Answer that checks an index and throws intentionally is needed.

**Question 6.** Does using `delegatesTo(realObject)` still carry a risk of running real code?

**Answer:** Yes. The purpose of `delegatesTo` is to forward calls to another implementation; side effects of that implementation can still happen.

### Key Takeaways

- `thenAnswer(...)` is used when the result depends on the call; `AdditionalAnswers.returnsFirstArg()` returns the first argument.
- `returnsSecondArg()`, `returnsLastArg()`, and `returnsArgAt(index)` select arguments by position; that type must be compatible with the return type.
- `returnsElementsOf(collection)` supplies answers in sequence and keeps using the last element once the collection is exhausted.
- Write a custom `Answer<T>` when you need to read multiple arguments or construct a new result; keep callbacks short, deterministic, and free of duplicated production logic.
- `delegatesTo(...)` invokes the delegated implementation, so it can still produce side effects.
- Answers and stubbing only control the mock; **assertions/verifications check the contract** of the SUT. Use only the utilities that make tests clearer and more maintainable.