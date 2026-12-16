# What Problem ArgumentCaptor Solves After a Call Has Happened

## 1. The problem: knowing a call happened is not enough to know the sent data is right

When testing a Java class with Mockito, we often isolate dependencies such as a repository, email gateway, or HTTP client. After executing the *system under test* (**SUT**), Mockito can answer the question:

> "Did the SUT call the collaborator's method?"

For example:

```java
verify(emailGateway).send(any(EmailCommand.class));
```

This statement verifies that `send(...)` was called **exactly once** with a non-null argument of type `EmailCommand`. However, it **does not assert** that the email address, email template, or personalization data inside that object is correct.

Suppose the business requirement is: "Upon successful registration, send a welcome email to the right user with template code `welcome-v1` and the corresponding `userId`." If the SUT sends the email to the wrong address while still calling `send(...)`, the verification above can still pass.

**`ArgumentCaptor<T>` closes this gap:** After a call **has already happened**, we use Mockito to **capture the actual argument** passed to the collaborator, and then write assertions on the contents of that argument.

In the **Argument Captors** chapter, this is a selective interaction-verification technique: use a captor when the **payload crossing a boundary** is an important business output, not to inspect every implementation detail.

## 2. Mental model: Arrange → Act → Verify & Capture → Assert

A test using `ArgumentCaptor` typically follows four steps:

1. **Arrange:** Instantiate the SUT with mocks; stub indirect inputs if needed.
2. **Act:** Call the business method on the **real SUT**, letting it create the object and pass it to the mock.
3. **Verify & Capture:** Verify that the mock received the call while capturing the argument with `captor.capture()`.
4. **Assert:** Retrieve the captured argument with `getValue()`, then check the fields that matter to the contract.

```mermaid
flowchart TD
    A["Arrange: prepare mocks and input data"] --> B["Act: call method on real SUT"]
    B --> C["SUT creates EmailCommand and calls gateway.send(command)"]
    C --> D["Verify: verify the call, capture the argument"]
    D --> E["Captor.getValue(): retrieve actual command"]
    E --> F["Assert: to, templateCode, variables match requirements"]
```

Two important things to remember:

- `capture()` **does not command** the SUT to call the method. If the SUT never called `send(...)`, `verify(...)` will fail; there is no "sent argument" to inspect.
- `ArgumentCaptor` **does not alter the data** being sent by the SUT or configure the mock's response. It only lets you **observe the argument** of an invocation during verification.

Quick comparison:

| Technique | Question answered | Limitation |
| --- | --- | --- |
| `when(directory.findEmail(id)).thenReturn(...)` | When the SUT needs data, what will the dependency return? | Only **stubs**; does not prove the SUT ran |
| `verify(gateway).send(any(EmailCommand.class))` | Was a non-null command sent? | Does not check command contents |
| `verify(gateway).send(eq(expectedCommand))` | Does the command equal an expected value? | Depends on `equals(...)`; awkward if only a few fields matter |
| `verify(gateway).send(argThat(predicate))` | Does the command satisfy a defined condition? | Long predicates can be hard to read and diagnose |
| `verify(gateway).send(captor.capture())` then assert | What data does the actual command contain? | More verbose; best used when multiple meaningful assertions are needed |

## 3. Business example: sending a welcome email

Consider `WelcomeEmailService` with the following hypothetical requirements:

- Accept a non-blank `userId`.
- Look up the email address from `UserDirectory`.
- If the user is not found, return `false` and **do not send an email**.
- If found, create an `EmailCommand` and call `EmailGateway.send(...)` **once**.
- The command must have the exact recipient email, subject `Chào mừng bạn`, template code `welcome-v1`, and the corresponding `userId` variable; the service returns `true`.

The requirements above are a hypothetical contract for this lesson. Do not use real email or access a real database in tests.

### 3.1. Contract of the two dependencies

Each `public` declaration below belongs to a Java file of the same name in package `com.example.welcome` (Java 17).

```java
// UserDirectory.java
package com.example.welcome;

import java.util.Optional;

public interface UserDirectory {
    Optional<String> findEmail(String userId);
}
```

```java
// EmailGateway.java
package com.example.welcome;

public interface EmailGateway {
    void send(EmailCommand command);
}
```

`UserDirectory` is a source of **indirect input**; we can use `when(...).thenReturn(...)` to stub it. `EmailGateway` is the boundary that performs a **side effect**; we care about the command the SUT sends to it.

### 3.2. DTO created by the SUT

To illustrate why capturing the argument is necessary, `EmailCommand` is written as a simple immutable class **without overriding `equals/hashCode`**:

```java
// EmailCommand.java
package com.example.welcome;

import java.util.Map;
import java.util.Objects;

public final class EmailCommand {
    private final String to;
    private final String subject;
    private final String templateCode;
    private final Map<String, String> variables;

    public EmailCommand(String to,
                        String subject,
                        String templateCode,
                        Map<String, String> variables) {
        this.to = Objects.requireNonNull(to, "to");
        this.subject = Objects.requireNonNull(subject, "subject");
        this.templateCode = Objects.requireNonNull(templateCode, "templateCode");
        this.variables = Map.copyOf(variables);
    }

    public String to() {
        return to;
    }

    public String subject() {
        return subject;
    }

    public String templateCode() {
        return templateCode;
    }

    public Map<String, String> variables() {
        return variables;
    }
}
```

Here, two `new EmailCommand(...)` objects with identical fields are still **not equal according to `Object.equals`** if they are two different instances. We should not try to compare using `eq(new EmailCommand(...))` when the class does not provide value equality. Using a captor lets us read the contents of the sent command directly.

### 3.3. Business class under test

```java
// WelcomeEmailService.java
package com.example.welcome;

import java.util.Map;
import java.util.Objects;
import java.util.Optional;

public final class WelcomeEmailService {
    private final UserDirectory userDirectory;
    private final EmailGateway emailGateway;

    public WelcomeEmailService(UserDirectory userDirectory,
                               EmailGateway emailGateway) {
        this.userDirectory = Objects.requireNonNull(userDirectory);
        this.emailGateway = Objects.requireNonNull(emailGateway);
    }

    public boolean sendWelcome(String userId) {
        if (userId == null || userId.isBlank()) {
            throw new IllegalArgumentException("userId is required");
        }

        Optional<String> email = userDirectory.findEmail(userId);
        if (email.isEmpty()) {
            return false;
        }

        EmailCommand command = new EmailCommand(
                email.get(),
                "Chào mừng bạn",
                "welcome-v1",
                Map.of("userId", userId));

        emailGateway.send(command);
        return true;
    }
}
```

The SUT constructs `EmailCommand` **inside the `sendWelcome` method**. Neither the caller nor the test holds a reference to this object before calling the SUT. This exact scenario—"the SUT creates the payload internally and passes it to a collaborator"—is what makes `ArgumentCaptor` useful.

## 4. Complete test: capturing the command after the SUT sends it

Place the following file at `src/test/java/com/example/welcome/WelcomeEmailServiceTest.java`:

```java
package com.example.welcome;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.Captor;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import java.util.List;
import java.util.Optional;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class WelcomeEmailServiceTest {
    @Mock UserDirectory userDirectory;
    @Mock EmailGateway emailGateway;

    @Captor ArgumentCaptor<EmailCommand> commandCaptor;

    private WelcomeEmailService service;

    @BeforeEach
    void setUp() {
        service = new WelcomeEmailService(userDirectory, emailGateway);
    }

    @Test
    void sendsWelcomeEmailWithCorrectPayload() {
        // Arrange: fix the data that the directory lookup returns.
        when(userDirectory.findEmail("U-42"))
                .thenReturn(Optional.of("lan@example.test"));

        // Act: execute the SUT's behavior.
        assertTrue(service.sendWelcome("U-42"));

        // Verify & Capture: capture the argument from the actual send call.
        verify(emailGateway).send(commandCaptor.capture());

        // Assert: check the contents against the business contract.
        EmailCommand actual = commandCaptor.getValue();
        assertEquals("lan@example.test", actual.to());
        assertEquals("Chào mừng bạn", actual.subject());
        assertEquals("welcome-v1", actual.templateCode());
        assertEquals("U-42", actual.variables().get("userId"));
    }

    @Test
    void doesNotSendEmailForUnknownUser() {
        when(userDirectory.findEmail("U-99"))
                .thenReturn(Optional.empty());

        assertFalse(service.sendWelcome("U-99"));

        // No invocation to capture; not sending is the behavior to verify.
        verifyNoInteractions(emailGateway);
    }

    @Test
    void rejectsBlankUserIdBeforeCallingDependencies() {
        assertThrows(IllegalArgumentException.class,
                () -> service.sendWelcome(" "));

        verifyNoInteractions(userDirectory, emailGateway);
    }

    @Test
    void capturesBothCommandsWhenTwoWelcomeEmailsAreSent() {
        when(userDirectory.findEmail("U-42"))
                .thenReturn(Optional.of("lan@example.test"));
        when(userDirectory.findEmail("U-43"))
                .thenReturn(Optional.of("minh@example.test"));

        assertTrue(service.sendWelcome("U-42"));
        assertTrue(service.sendWelcome("U-43"));

        verify(emailGateway, times(2)).send(commandCaptor.capture());

        List<EmailCommand> commands = commandCaptor.getAllValues();
        assertEquals(2, commands.size());
        assertEquals("lan@example.test", commands.get(0).to());
        assertEquals("U-42", commands.get(0).variables().get("userId"));
        assertEquals("minh@example.test", commands.get(1).to());
        assertEquals("U-43", commands.get(1).variables().get("userId"));
    }
}
```

What the first test proves:

1. `when(userDirectory.findEmail("U-42")).thenReturn(...)` **sets up the input data** for the SUT; it does not send an email.
2. `service.sendWelcome("U-42")` runs **the real logic**; during this, the SUT creates the command and calls `emailGateway.send(...)`.
3. `verify(emailGateway).send(commandCaptor.capture())` verifies that there was **one call** to `send(...)` and captures the argument of that call.
4. `commandCaptor.getValue()` returns the captured command. The `assertEquals(...)` calls verify the right recipient and metadata.

With `verify(mock).method(...)`, Mockito defaults to checking **exactly once**, equivalent to `verify(mock, times(1))`. The fourth test has **two calls**, so it uses `times(2)` combined with `getAllValues()` instead of only `getValue()`.

Important: tests with no send call must still use `verifyNoInteractions(emailGateway)` or `verify(emailGateway, never()).send(...)` depending on the contract. Do not call `captor.getValue()` in scenarios where no data was captured.

## 5. Two ways to create a captor: `@Captor` and `forClass(...)`

### Way 1 — Annotation

```java
@ExtendWith(MockitoExtension.class)
class WelcomeEmailServiceTest {
    @Captor
    ArgumentCaptor<EmailCommand> commandCaptor;
}
```

`MockitoExtension` initializes `@Mock` and `@Captor` fields according to the test lifecycle. The `commandCaptor` field is ready when the test method runs. If not using the extension, you must initialize annotations with an appropriate mechanism such as `MockitoAnnotations.openMocks(this)` and close the resource properly; do not combine both initialization mechanisms redundantly.

`@Captor` is especially convenient for generic types like `ArgumentCaptor<List<String>>`, where generic type information is awkward to express cleanly with `Class<List<String>>` at runtime.

### Way 2 — Local creation with `forClass(...)`

When a captor is needed only in a single test:

```java
ArgumentCaptor<EmailCommand> captor =
        ArgumentCaptor.forClass(EmailCommand.class);

verify(emailGateway).send(captor.capture());
EmailCommand actual = captor.getValue();
assertEquals("welcome-v1", actual.templateCode());
```

This is an **alternative** to the capture block in the first test, not an extra step that runs `verify(...)` again. Its benefit is a small scope, making it obvious which argument the test is observing. Both approaches use the exact same Mockito capture mechanism.

## 6. How `getValue()` differs from `getAllValues()`

| Method | Data returned | When to use |
| --- | --- | --- |
| `captor.getValue()` | The **last** captured argument | When there is only one matching invocation, or you intentionally care about the last one |
| `captor.getAllValues()` | List of all captured arguments | When checking multiple calls or argument ordering |

For example, if the gateway receives two commands for `U-42` and `U-43`:

```java
verify(emailGateway, times(2)).send(commandCaptor.capture());

List<EmailCommand> captured = commandCaptor.getAllValues();
assertEquals(2, captured.size());
assertEquals("U-42", captured.get(0).variables().get("userId"));
assertEquals("U-43", captured.get(1).variables().get("userId"));
```

The captor is used in ***one*** verification with `times(2)` after both invocations have occurred. When `getAllValues()` is checked by order, the sending order must actually belong to the contract; if the system allows sending in any order, check the set of values rather than locking the test to `captured.get(0)`.

**Note on varargs:** For methods with a `String...` parameter, element-by-element capture vs. whole-array capture behaves differently depending on the Mockito version, especially from Mockito 5 onward. If what you need to check is the **entire varargs array**, explicitly use `ArgumentCaptor<String[]>` and check with `assertArrayEquals(...)` rather than assuming a single-`String` captor will behave identically. This lesson focuses on regular object arguments.

## 7. When is a captor better than `eq(...)` or `argThat(...)`?

### 7.1. `eq(...)`: good when the object has value equality

If the payload is a Java `record`, or a class that implements value-based `equals/hashCode`, and the requirement is that **the whole object equals the expected value**, the following is usually shorter and clearer than a captor:

```java
verify(auditGateway).record(
        new AuditEvent("U-42", "WELCOME_EMAIL_SENT"));
```

This snippet assumes `AuditEvent` is a `record` and `auditGateway.record(AuditEvent)` accepts that exact type. Mockito then uses the argument's `equals(...)`. **There is no need for a captor just to read back two fields already shown directly in the expected object.**

With the lesson's `EmailCommand`, the class lacks value equality. Two newly created objects with identical fields are not equal by default, so:

```java
// Not suitable for the current EmailCommand: each "new" creates a different instance.
verify(emailGateway).send(new EmailCommand(
        "lan@example.test",
        "Chào mừng bạn",
        "welcome-v1",
        Map.of("userId", "U-42")));
```

will not be a reliable value comparison unless `equals` is defined on the class. You can choose a captor or consider designing the DTO with value semantics.

### 7.2. `argThat(...)`: good for short conditions

If only the destination email and template need to match, you can write:

```java
verify(emailGateway).send(
        argThat((EmailCommand command) ->
                command != null
                        && "lan@example.test".equals(command.to())
                        && "welcome-v1".equals(command.templateCode())));
```

The example requires `import static org.mockito.ArgumentMatchers.argThat;`. A short matcher describing a sufficient condition is fine; however, if checking six or seven fields, the error message when `argThat` fails to match is usually less informative than a sequence of `assertEquals` calls on the actual object.

A captor is also useful when you want to check **multiple independent aspects** of a command: email, template, personalization variables, item count, order, or even data that must not be exposed. It enables assertions with clear failure messages that are easy to maintain.

### 7.3. `any(...)`: enough when contents truly do not matter

```java
verify(emailGateway).send(any(EmailCommand.class));
```

This is appropriate if the contract **only requires** sending a type-valid command, while the contents are guaranteed elsewhere. However, in a scenario where the user must receive the **right email**, `any(...)` can let real bugs slip through. Rule of thumb:

**Verify the exact fields the business cares about — no fewer, and no more.**

## 8. Captors work with `void`, but do not create side effects

`EmailGateway.send(...)` returns `void`. You **do not need to stub** a `void` mock for it to accept calls: by default Mockito does nothing when a `void` method is called.

Therefore, the following is sufficient to test the outgoing data:

```java
service.sendWelcome("U-42");  // Act, after stubbing UserDirectory.
verify(emailGateway).send(commandCaptor.capture());
```

A captor has no mandatory relationship with `when(...).thenReturn(...)`. We only stub `UserDirectory` because it supplies inputs to the SUT. If `send(...)` itself needs to throw an exception to test a failure branch, you can use `doThrow(...).when(emailGateway).send(...)` in a **different test**; that is exception configuration, distinct from the captor's role.

Avoid using `captor.capture()` primarily inside ***stubbing*** to grab an argument:

```java
// Avoid using this as the main way to capture the SUT's payload.
when(dependency.someQuery(captor.capture())).thenReturn(result);
```

Capturing arguments during verification after Act separates **prepared test data** from **what actually happened**. It also yields clearer error messages when the expected method is never called.

## 9. Important limitations of ArgumentCaptor

### 9.1. A captor does not prove contents are right if you forget to assert

```java
verify(emailGateway).send(commandCaptor.capture());
// No assertions on commandCaptor.getValue().
```

The test above only proves that `send(...)` was called. Even if the SUT builds a command with the wrong recipient, the test can still pass. **Capturing the argument is an intermediate step; assertions are what enforce the content contract.**

### 9.2. A captor holds references, not automatic snapshots of mutable objects

Mockito records the object passed when the invocation occurs; **a captor does not automatically deep-clone** every object. If the SUT passes a mutable object and then mutates it after the call, assertions reading the same reference afterward may observe the **new state**, not necessarily the exact state at send time.

Example illustrating the risk:

```java
List<String> recipients = new ArrayList<>();
recipients.add("lan@example.test");
gateway.sendTo(recipients);  // Mock records the list reference.
recipients.clear();          // SUT mutates the same list.
```

The snippet assumes `gateway.sendTo(List<String>)` and imports `List`/`ArrayList`. If the captor reads the list after the SUT returns, it may see an empty list. When protecting outgoing data, prefer **immutable payloads**, defensive copies (like `List.copyOf(...)`), or a test design that evaluates at invocation time as appropriate. In the main example, `EmailCommand` is immutable and uses `Map.copyOf`, avoiding this class of bug.

### 9.3. Without a call, verification must fail

If the SUT does not call the gateway:

```java
verify(emailGateway).send(commandCaptor.capture());
```

it will fail with a Mockito error expecting an invocation. Do not call `getValue()` before verification has captured an argument; Mockito will typically report that no argument has been captured. If the contract is **do not call the gateway**, write `verifyNoInteractions(emailGateway)` or `verify(emailGateway, never()).send(...)` instead of trying to use a captor.

### 9.4. The captor must sit on the right SUT boundary

If the SUT was constructed with a different `EmailGateway` instance than the mock used in `verify(...)`, there will be no call to capture. Use **constructor injection** and keep the same mock instance in both the SUT and verification. Avoid instantiating real collaborators with `new` inside the method under test if you want to isolate and observe interactions.

### 9.5. Asynchronous tests need a defined observation point

If the SUT sends emails via an asynchronous queue, calling `verify(...)` immediately after Act may run **before** the send task actually happens. You need an appropriate synchronization mechanism, such as completing a `CompletableFuture` or running a test-controlled executor. Do not patch tests with fixed `Thread.sleep(...)` calls. A captor does not replace awaiting completion in asynchronous code.

## 10. Common mistakes and how to fix them

| Symptom or pattern | Why it is wrong | How to improve |
| --- | --- | --- |
| Only `verify(emailGateway).send(any())` | Call happened, but payload could be wrong | Capture and assert important fields |
| Calling `getValue()` before the SUT runs | No call or argument has been captured yet | Act → verify with `capture()` → `getValue()` |
| Using `eq(new EmailCommand(...))` though DTO lacks `equals` | Compares object identity, not fields | Use a captor, `argThat`, or a proper value object |
| Capturing without asserting | Only verifies invocation count | Assert email, template, and business variables |
| Two sends, but `verify(gateway).send(captor.capture())` | Default `verify` expects **one** call and fails | `times(2)`, `getAllValues()` |
| Using `getValue()` to check all sends | Only returns the last captured argument | Use `getAllValues()` and check each item |
| Using captor on the wrong dependency instance | Mock never receives SUT calls | Pass the right mock via constructor |
| DTO mutated after sending | Captor sees mutated object via shared reference | Immutable payload or defensive copy |
| Checking every extra field and internal call order | Test becomes tightly coupled to implementation | Only assert the user-observable contract |
| Adding an unnecessary stub just to capture a `void` call | Captors work at verification; `void` needs no stub | Use `verify(...).send(captor.capture())` after Act |

## 11. Practice exercises

1. **Catching a recipient bug:** In `WelcomeEmailService`, intentionally change the command to use `"wrong@example.test"`. Does a test using only `any(EmailCommand.class)` catch it? What should a test using a captor and `assertEquals` on `to()` produce?
2. **Checking template:** Create a test where the service mistakenly uses template `welcome-v2`. Use a captor to check `templateCode()` and explain why no other internal call needs to be verified.
3. **Multiple sends:** Call `sendWelcome("U-42")` and `sendWelcome("U-43")`, then use `times(2)` and `getAllValues()`. Write assertions for the exact address and `userId` of each command.
4. **Comparing techniques:** Rewrite one test with `argThat(...)` checking only `to()` and `templateCode()`. Compare error message clarity with a captor and multiple `assertEquals` calls.
5. **No send:** When `UserDirectory` returns `Optional.empty()`, check `false` and `verifyNoInteractions(emailGateway)`. Why doesn't a captor need to appear?
6. **Mutable object:** Suppose `EmailCommand` allowed modifying `variables` after sending. Discuss how captured data might differ from call time and choose an immutability/copying solution.

### Self-assessment checklist

- [ ] I understand a captor observes the **argument of an already-occurred invocation**, without creating a new invocation.
- [ ] I invoke the **real SUT** before calling `verify(...).capture()`.
- [ ] I understand the difference between `@Captor` and `ArgumentCaptor.forClass(...)`.
- [ ] I know `getValue()` returns the last captured value and `getAllValues()` is used for multiple calls.
- [ ] I write assertions on the captured data rather than stopping at the capture step.
- [ ] I choose a captor when the outgoing data belongs to the contract, not when a simple `eq(...)` suffices.
- [ ] I do not confuse stubbing with verification and do not add unnecessary `verify(...)` calls.
- [ ] I consider mutable objects, nulls, invocation counts, and asynchronous observation timing.

**Takeaway:** `ArgumentCaptor` is useful **after the SUT has made a call** to a mock: it lets you retrieve **the exact object the SUT actually sent** so you can check key fields with explicit assertions. Use a captor with `verify(...)` when the boundary payload is part of the business contract, and avoid overusing it to inspect every internal implementation step. A reliable test both isolates dependencies and checks meaningful outputs or side effects while remaining resilient to refactoring.
