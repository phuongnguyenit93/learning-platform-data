# RETURNS_SELF for Builder-Style APIs

> **Chapter:** Advanced Configuration. **Module:** `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`. This lesson guides you through using `Answers.RETURNS_SELF` to create Mockito mocks for **fluent builder APIs** in Java unit tests. Learners will understand why chained calls such as `builder.recipient(...).subject(...).body(...)` can chain on **the same mock**, how to stub the terminal `build()` method, how to verify arguments with `verify`/`ArgumentCaptor`, and when to use a **real builder** instead of a mock. The content is framed around isolating dependencies with mocks, stubs, fakes, and spies without locking tests to implementation details.

## 1. The Problem: Ordinary Mocks Break Builder Chains

A builder lets callers invoke configuration methods back-to-back where each method returns the builder object itself:

```java
EmailRequest request = factory.newDraft()
        .recipient("alice@example.test")
        .subject("Chào mừng")
        .body("Xin chào Alice")
        .trackingId("REQ-1")
        .build();
```

Here, `recipient(...)`, `subject(...)`, `body(...)`, and `trackingId(...)` all return type `EmailDraft`. They form a *fluent* API: each step returns the object to continue calling the next step. The final call `build()` returns **`EmailRequest`**, not the builder.

If we create a mock in the default way:

```java
EmailDraft draft = mock(EmailDraft.class);

EmailDraft next = draft.recipient("alice@example.test");
// With an ordinary mock, an unstubbed method returning a reference
// usually returns null. The chain will break at the next step.
```

Production code can throw a `NullPointerException` when continuing with `.subject(...)`. To make the chain work, one manual approach is writing stubbing for **every setter**:

```java
when(draft.recipient("alice@example.test")).thenReturn(draft);
when(draft.subject("Chào mừng")).thenReturn(draft);
when(draft.body("Xin chào Alice")).thenReturn(draft);
when(draft.trackingId("REQ-1")).thenReturn(draft);
```

That approach is verbose, repetitive, tied to many literals, and easy to miss. Mockito provides `Answers.RETURNS_SELF` to solve this exact style of API.

**Goal of `RETURNS_SELF`:** for methods returning a type compatible with the mock being called, Mockito can return **that same mock by default**, without configuring each fluent setter individually.

## 2. RETURNS_SELF Is an Answer, Not a Real Builder

In Mockito, an `Answer` defines how a mock responds to a call **that has not been specifically stubbed**. When creating a mock with `RETURNS_SELF`:

```java
import org.mockito.Answers;
import static org.mockito.Mockito.mock;

EmailDraft draft = mock(EmailDraft.class, Answers.RETURNS_SELF);
```

fluent methods returning the builder can be chained together:

```java
EmailDraft afterChain = draft
        .recipient("alice@example.test")
        .subject("Chào mừng")
        .body("Xin chào Alice")
        .trackingId("REQ-1");

assertSame(draft, afterChain);
```

`assertSame` is a JUnit Jupiter assertion; both variables reference the **exact same mock**. That differs from an API with multiple builder stages or a new object at each step.

**Core mechanism:**

- When a method's return type is **compatible with the mock being called** (typically the builder interface/class itself), Mockito returns the same mock by default.
- When a method returns an **incompatible** type, `RETURNS_SELF` cannot turn the builder mock into another type; the result follows Mockito's appropriate default answer. A method returning an object such as `EmailRequest build()` in the example will return `null` if unstubbed.
- No real method of the builder runs just because `RETURNS_SELF` is used.
- No recipient, subject, body, or tracking ID state is automatically stored by the mock.

In other words: **RETURNS_SELF makes the chain callable; it does not make the builder compute correctly.**

### Handy Default Response Table

Suppose the mock has these methods:

| Method | Return type | When using RETURNS_SELF and unstubbed |
| --- | --- | --- |
| `EmailDraft recipient(String value)` | `EmailDraft` | Returns the same draft mock. |
| `EmailDraft subject(String value)` | `EmailDraft` | Returns the same draft mock. |
| `EmailDraft body(String value)` | `EmailDraft` | Returns the same draft mock. |
| `EmailDraft trackingId(String value)` | `EmailDraft` | Returns the same draft mock. |
| `EmailRequest build()` | `EmailRequest` | Does not create an email request; returns `null` in the example. |
| `boolean isReady()` | `boolean` | Does not run readiness logic; defaults typically to `false`. |
| `String preview()` | `String` | Does not generate a preview from state; defaults typically to `null`. |

Do not interpret the name `RETURNS_SELF` as "every method returns `this`". A method cannot return the builder mock when its Java signature requires an incompatible type like `EmailRequest` or `boolean`.

## 3. Three Syntaxes for Creating a Builder Mock with RETURNS_SELF

Mockito supports several ways to declare the same idea.

### 3.1. Passing the Default Answer When Calling mock

```java
import org.mockito.Answers;
import static org.mockito.Mockito.mock;

EmailDraft draft = mock(EmailDraft.class, Answers.RETURNS_SELF);
```

This is usually the shortest syntax when creating a mock directly inside a test.

### 3.2. Configuring the Mock via MockSettings

```java
import org.mockito.Answers;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.withSettings;

EmailDraft draft = mock(
        EmailDraft.class,
        withSettings().defaultAnswer(Answers.RETURNS_SELF)
);
```

`withSettings()` is useful when the test also needs to set a mock name or other supported mock settings. Avoid complex settings if all you need is a simple default answer.

### 3.3. `@Mock` Annotation with MockitoExtension

```java
import org.mockito.Answers;
import org.mockito.Mock;

@Mock(answer = Answers.RETURNS_SELF)
EmailDraft draft;
```

The snippet above is a **field inside a test class** with `@ExtendWith(MockitoExtension.class)` or a corresponding Mockito annotation initialization mechanism. `@Mock` is a Mockito annotation; JUnit Jupiter does not initialize this field automatically without that integration.

| Declaration style | Advantage | Best suited for |
| --- | --- | --- |
| `mock(Type.class, Answers.RETURNS_SELF)` | Short, explicit right inside the test | A local builder mock |
| `withSettings().defaultAnswer(...)` | Can combine with other mock settings | Mocks needing advanced configuration |
| `@Mock(answer = Answers.RETURNS_SELF)` | Fits the MockitoExtension lifecycle | Multiple tests using builder mocks and annotations |

**Do not enable RETURNS_SELF on every mock.** An ordinary `PaymentGateway`, `EmailGateway`, or `Repository` normally needs standard default behavior, not returning itself for non-fluent APIs.

## 4. Java 17 Production Example: Service Using a Collaborator's Builder

We build `WelcomeEmailService` to send welcome emails. The service performs meaningful business tasks:

1. Reject invalid commands before calling dependencies.
2. Normalize email and tracking ID.
3. Create a draft from the factory.
4. Set recipient, subject, body, and tracking ID via the fluent API.
5. Call `build()` to produce the request, then send it to the gateway.
6. Return the request so the caller can inspect the outcome.

In unit tests, the builder factory and gateway are the boundaries to isolate. **The SUT is the real WelcomeEmailService**.

Place `src/main/java/training/fluentself/WelcomeEmailService.java`:

```java
package training.fluentself;

import java.util.Objects;

record WelcomeCommand(String email, String displayName, String requestId) {}

record EmailRequest(
        String recipient,
        String subject,
        String body,
        String trackingId
) {}

interface EmailDraft {
    EmailDraft recipient(String value);
    EmailDraft subject(String value);
    EmailDraft body(String value);
    EmailDraft trackingId(String value);
    EmailRequest build();
}

@FunctionalInterface
interface EmailDraftFactory {
    EmailDraft newDraft();
}

interface EmailGateway {
    void send(EmailRequest request);
}

public final class WelcomeEmailService {
    private final EmailDraftFactory factory;
    private final EmailGateway gateway;

    public WelcomeEmailService(
            EmailDraftFactory factory,
            EmailGateway gateway
    ) {
        this.factory = Objects.requireNonNull(factory, "factory");
        this.gateway = Objects.requireNonNull(gateway, "gateway");
    }

    public EmailRequest sendWelcome(WelcomeCommand command) {
        validate(command);

        // This is the REAL SUT code; draft and gateway will be replaced
        // by Mockito mocks when testing the service.
        EmailDraft draft = Objects.requireNonNull(
                factory.newDraft(), "Draft factory returned null"
        );

        EmailRequest request = draft
                .recipient(command.email().trim())
                .subject("Chào mừng")
                .body("Xin chào " + command.displayName().trim())
                .trackingId(command.requestId().trim())
                .build();

        if (request == null) {
            throw new IllegalStateException(
                    "Draft builder did not produce an EmailRequest"
            );
        }

        gateway.send(request);
        return request;
    }

    private void validate(WelcomeCommand command) {
        if (command == null
                || command.email() == null || command.email().isBlank()
                || command.displayName() == null
                || command.displayName().isBlank()
                || command.requestId() == null
                || command.requestId().isBlank()) {
            throw new IllegalArgumentException("Invalid welcome command");
        }
    }
}
```

This is a source example combining one `public` class with package-private interfaces/records in the same file, which is valid in Java 17. In a real application, they can be separated into individual files. `EmailDraft` is an abstraction of a **request-building collaborator**, not the class whose builder algorithm is being tested.

There is no real HTTP in `EmailGateway` in this example; the test only uses a mock to observe the `send` command. When testing the real email-sending adapter or the real builder implementation, test them separately at the appropriate layer.

## 5. Complete Unit Test: Mocking the Builder with RETURNS_SELF

Place `src/test/java/training/fluentself/WelcomeEmailServiceTest.java`. Uses JUnit Jupiter and `mockito-junit-jupiter`:

```java
package training.fluentself;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Answers;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class WelcomeEmailServiceTest {

    @Mock
    EmailDraftFactory factory;

    @Mock
    EmailGateway gateway;

    // Mockito annotation, not JUnit:
    @Mock(answer = Answers.RETURNS_SELF)
    EmailDraft draft;

    private WelcomeEmailService sut;

    @BeforeEach
    void setUp() {
        // Only build the real SUT; do not put shared stubbing here
        // because validation tests do not call collaborators.
        sut = new WelcomeEmailService(factory, gateway);
    }

    @Test
    void taoDraftFluentVaGuiEmailChaoMung() {
        WelcomeCommand command = new WelcomeCommand(
                " alice@example.test ", " Alice ", " REQ-1 "
        );
        EmailRequest expected = new EmailRequest(
                "alice@example.test",
                "Chào mừng",
                "Xin chào Alice",
                "REQ-1"
        );

        // Given: factory returns builder mock; build is the terminal method.
        when(factory.newDraft()).thenReturn(draft);
        when(draft.build()).thenReturn(expected);

        // When: real SUT code executes the entire chain.
        EmailRequest actual = sut.sendWelcome(command);

        // Then: assert result and meaningful side effect.
        assertEquals(expected, actual);
        verify(gateway).send(expected);

        // Did the builder mock receive the fields the SUT requested?
        verify(draft).recipient("alice@example.test");
        verify(draft).subject("Chào mừng");
        verify(draft).body("Xin chào Alice");
        verify(draft).trackingId("REQ-1");
    }

    @Test
    void commandKhongHopLeKhongTaoDraftHayGuiEmail() {
        WelcomeCommand command =
                new WelcomeCommand(" ", "Alice", "REQ-2");

        assertThrows(IllegalArgumentException.class,
                () -> sut.sendWelcome(command));

        verifyNoInteractions(factory, draft, gateway);
    }

    @Test
    void buildChuaStubThiKhongGuiRequestNull() {
        WelcomeCommand command = new WelcomeCommand(
                "bob@example.test", "Bob", "REQ-3"
        );
        when(factory.newDraft()).thenReturn(draft);

        // draft.build() not stubbed. RETURNS_SELF does not create EmailRequest.
        assertThrows(IllegalStateException.class,
                () -> sut.sendWelcome(command));

        verifyNoInteractions(gateway);
    }
}
```

**Explanation of key steps:**

- `@ExtendWith(MockitoExtension.class)` connects Mockito annotation lifecycle with JUnit Jupiter tests.
- `@Mock EmailDraftFactory` and `@Mock EmailGateway` use ordinary default answers.
- **Only `EmailDraft`** has `@Mock(answer = Answers.RETURNS_SELF)`.
- `when(factory.newDraft()).thenReturn(draft)` feeds the right mock into the SUT flow. Without it, the mock factory returns `null` by default and the service stops immediately at `requireNonNull`.
- `when(draft.build()).thenReturn(expected)` is crucial: `build()` returns `EmailRequest`, not `EmailDraft`. `RETURNS_SELF` does not create the request.
- When the service runs `draft.recipient(...).subject(...).body(...).trackingId(...)`, the unstubbed steps all return the **same draft mock**.
- `verify(draft)...` verifies the specific values the SUT passes into the builder. `verify(gateway).send(expected)` verifies the send command.
- The invalid-input test needs no stubbing, so no unused stubs are created in `@BeforeEach`.

### Note: Mocking the Builder Does Not Test Real Build Logic

In the passing test, `expected` comes from `thenReturn(expected)`. Therefore, asserting `assertEquals(expected, actual)` **does not prove that the real `EmailDraft.build()` implementation assembled the fields properly**.

The value of this test lies in proving that **`WelcomeEmailService` calls the right fluent methods with the right data and sends the request it receives**. It tests orchestration and interaction boundaries.

To catch bugs in the **builder implementation**, you must run the real builder (Section 8) or write dedicated unit tests for that implementation. Do not interpret "test green with RETURNS_SELF" as "the real email request was assembled properly".

## 6. Direct Identity Demonstration: Fluent Methods Return the Same Mock

A short example without Spring and without `MockitoExtension`:

```java
package training.fluentself;

import org.junit.jupiter.api.Test;
import org.mockito.Answers;

import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertSame;
import static org.mockito.Mockito.mock;

class ReturnsSelfMechanismTest {

    @Test
    void fluentSetterTroVeChinhMockBuilder() {
        EmailDraft draft = mock(
                EmailDraft.class, Answers.RETURNS_SELF
        );

        EmailDraft afterChain = draft
                .recipient("alice@example.test")
                .subject("Chào mừng")
                .body("Xin chào Alice")
                .trackingId("REQ-1");

        assertSame(draft, afterChain);

        // build returns EmailRequest, incompatible with EmailDraft.
        // Because it is unstubbed, the default response here is null.
        assertNull(draft.build());
    }
}
```

**Note:** `assertSame` compares identity, unlike `assertEquals` which compares via `equals`. If a fluent API genuinely returns a new immutable builder instance after each step, `RETURNS_SELF` does not simulate those semantics; the mock test can hide bugs related to immutable chaining.

Do not add `verifyNoMoreInteractions(draft)` just to confirm the example: the goal here is to understand the self-returning mechanism, not to freeze every invocation.

## 7. Terminal Methods Need Separate Stubbing

A builder chain typically consists of two kinds of methods:

- **Fluent configuration:** returns the builder, e.g., `recipient`, `subject`, `body`.
- **Terminal operation:** returns another result, e.g., `EmailRequest build()`, `Response execute()`, `String render()`, or `void send()`.

`RETURNS_SELF` mainly assists the first group. The second group must be handled according to the test's contract.

### 7.1. Object-Returning Terminal build

```java
EmailDraft draft = mock(EmailDraft.class, Answers.RETURNS_SELF);

EmailRequest expected = new EmailRequest(
        "alice@example.test", "Chào mừng", "Xin chào Alice", "REQ-1"
);
when(draft.build()).thenReturn(expected);
```

When the SUT runs the chain and reaches `build()`, it receives `expected`. In an orchestration test, this is a reasonable stub; in a builder implementation test, it **bypasses the very algorithm under test**.

### 7.2. Terminal Throwing an Exception

To test that the service does not send an email if `build()` fails:

```java
@Test
void buildLoiThiGatewayKhongDuocGoi() {
    WelcomeCommand command = new WelcomeCommand(
            "alice@example.test", "Alice", "REQ-ERR"
    );
    when(factory.newDraft()).thenReturn(draft);
    when(draft.build()).thenThrow(
            new IllegalStateException("Invalid draft")
    );

    assertThrows(IllegalStateException.class,
            () -> sut.sendWelcome(command));

    verifyNoInteractions(gateway);
}
```

This is an additional method inside the `WelcomeEmailServiceTest` class from Section 5, using the existing imports. `thenThrow` belongs to Mockito, while `assertThrows` belongs to JUnit Jupiter.

### 7.3. Void Terminal

If a builder has `void send()` as the final operation instead of `build()`, you cannot write `when(builder.send()).thenReturn(...)` because a `void` expression does not return a value. Mockito does nothing by default for void methods on a mock; you can use `doThrow(...).when(builder).send()` to simulate failure or `verify(builder).send()` to verify the side effect per contract.

**Important:** `RETURNS_SELF` does not make a void method return the builder. The Java signature determines which calls can be chained.

## 8. When Real Data Needs Checking, Use a Real Builder

`RETURNS_SELF` is handy for orchestration tests, but many builders are pure classes that run fast and do no I/O. In that case, a **real implementation** is often easier to test with than a mock.

We create a small implementation of `EmailDraft`. Place `src/test/java/training/fluentself/InMemoryEmailDraft.java` for the example (this source is **for lesson illustration**, not a requirement for a worker to create this file in a project):

```java
package training.fluentself;

final class InMemoryEmailDraft implements EmailDraft {
    private String recipient;
    private String subject;
    private String body;
    private String trackingId;

    @Override
    public EmailDraft recipient(String value) {
        recipient = value;
        return this;
    }

    @Override
    public EmailDraft subject(String value) {
        subject = value;
        return this;
    }

    @Override
    public EmailDraft body(String value) {
        body = value;
        return this;
    }

    @Override
    public EmailDraft trackingId(String value) {
        trackingId = value;
        return this;
    }

    @Override
    public EmailRequest build() {
        if (recipient == null || recipient.isBlank()
                || subject == null || subject.isBlank()
                || body == null || body.isBlank()
                || trackingId == null || trackingId.isBlank()) {
            throw new IllegalStateException("Incomplete email draft");
        }
        return new EmailRequest(
                recipient, subject, body, trackingId
        );
    }
}
```

Because `EmailDraftFactory` is a functional interface, a method reference can create a fresh real builder on each call:

```java
package training.fluentself;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;

class WelcomeEmailWithRealDraftTest {

    @Test
    void serviceTaoRequestTuBuilderThat() {
        EmailDraftFactory factory = InMemoryEmailDraft::new;
        EmailGateway gateway = mock(EmailGateway.class);
        WelcomeEmailService sut =
                new WelcomeEmailService(factory, gateway);

        WelcomeCommand command = new WelcomeCommand(
                " alice@example.test ", " Alice ", " REQ-9 "
        );

        EmailRequest expected = new EmailRequest(
                "alice@example.test",
                "Chào mừng",
                "Xin chào Alice",
                "REQ-9"
        );

        EmailRequest actual = sut.sendWelcome(command);

        // Request was actually constructed by the builder from the called setters.
        assertEquals(expected, actual);
        verify(gateway).send(expected);
    }
}
```

Here there is no builder mock; setters and `build` run real Java logic, so the test can catch mistakes when the request is assembled with swapped fields. Only `EmailGateway` is mocked to prevent sending externally.

**Sensible selection:**

- Pure, simple builder with no I/O → **prefer the real builder** when the test needs to verify the final request.
- External SDK builder, hard to construct or has side effects → **mock builder with RETURNS_SELF** if the test only cares about orchestration.
- Many operations with independent state → consider a **fake** that is clearer than a mock with many stubs.
- `spy` a real builder only when there is a reason for partial mocking; a spy can run real methods and cause side effects, so it is not the default choice.

## 9. RETURNS_SELF Does Not Turn a Mock into a Spy or Fake

These concepts are easily confused:

| Mechanism | Unstubbed method | Has real builder logic? | Automatically accumulates state? |
| --- | --- | --- | --- |
| `mock(EmailDraft.class)` | Mockito's default answer; fluent setters usually return `null` | No | No |
| `mock(EmailDraft.class, RETURNS_SELF)` | Method returning compatible builder can return the **same mock** | No | No |
| `spy(new RealDraft())` | Usually calls the real method | Yes | Yes, if the real builder does |
| `new InMemoryEmailDraft()` | Calls the real implementation | Yes | Yes, per implementation code |
| Hand-written fake builder | Executes defined simulated logic | Per the fake, possibly simplified | Possibly |

Also do not confuse `RETURNS_SELF` with `RETURNS_DEEP_STUBS`:

- `RETURNS_SELF` prefers returning **the same mock** for methods whose return type matches the mock.
- `RETURNS_DEEP_STUBS` serves call chains through **returned objects across multiple levels**; it does not express that an immutable builder or fluent setter must return a single instance.

Example:

```java
EmailDraft fluent = mock(
        EmailDraft.class, Answers.RETURNS_SELF
);

// The goal of RETURNS_SELF is for subsequent steps to still call on fluent:
EmailDraft next = fluent.recipient("a@example.test")
        .subject("Hello");

assertSame(fluent, next);
```

Do not switch to `RETURNS_DEEP_STUBS` just because there are chained dots. In a typical builder, **what needs simulating is the same builder**, not a graph of nested mocks.

## 10. Limitations Determined by Java Signatures

`RETURNS_SELF` is not magic for every builder. Read the API signatures before choosing a default answer.

### 10.1. Fluent Methods Must Return a Compatible Type

If the API is:

```java
interface EmailDraft {
    EmailDraft subject(String subject);
    EmailDraft body(String body);
    EmailRequest build();
}
```

then setters returning `EmailDraft` can use `RETURNS_SELF`. But if a setter returns a stage interface not implemented by the current mock, Mockito cannot return that mock under the required return type.

### 10.2. Step Builders with Multiple Stage Interfaces

A builder may enforce ordering:

```java
interface RecipientStage {
    SubjectStage recipient(String email);
}

interface SubjectStage {
    BuildStage subject(String value);
}

interface BuildStage {
    EmailRequest build();
}
```

Methods transition **to a different stage type**, not necessarily compatible with the `RecipientStage` mock. `RETURNS_SELF` only helps if the mock is actually compatible with the return type. For step builders like this:

- Use separate mocks for each stage and stub methods to return the next stage; or
- Use the real implementation when logic is pure, if the goal is to test the object construction sequence; or
- Introduce an easily injectable adapter/factory into the SUT so tests do not depend on every SDK stage.

Do not try using `RETURNS_SELF` on a `RecipientStage` mock and assume `recipient(...)` can return `SubjectStage`; that depends on specific type relationships.

### 10.3. Fluent APIs Creating a New Object Each Time

Some APIs are "fluent" yet **immutable**: `withX(...)` returns a new object, not `this`. With `RETURNS_SELF`, tests force every step to return the same mock and can mask bugs related to passing along the new object.

Conceptual example:

```java
// Real immutable builder may return a new object:
EmailTemplate next = template.withSubject("Hello");

// A RETURNS_SELF mock does not automatically simulate state/identity changes.
```

If the contract specifies immutable behavior, use the real object or a corresponding fake. Only use `RETURNS_SELF` when returning the same builder is an appropriate simulation model for the scenario.

### 10.4. Generics and Covariant Return Types

`Builder<T extends Builder<T>>` APIs or subclasses overriding setters with narrower return types can have bytecode return signatures that differ from how generic Java reads. Mockito relies on actual return types and compatibility with the mock, and does not infer a complex fluent model across arbitrary hierarchies.

Before switching a multi-level/generic API to `RETURNS_SELF`, write a quick check on identity and terminal methods on your project's actual Mockito/JDK version. If incompatible, stub transition methods explicitly rather than using overly broad matchers or turning off strictness.

## 11. Matchers, Captors, and Verification on Builder Mocks

`RETURNS_SELF` only changes the default answer; **it does not change argument matcher or verify rules**.

### 11.1. Verify Meaningful Arguments

With `WelcomeEmailService`, the trimmed address, subject, body, and tracking ID are the values that need to be sent. You can use:

```java
verify(draft).recipient("alice@example.test");
verify(draft).subject("Chào mừng");
verify(draft).body("Xin chào Alice");
verify(draft).trackingId("REQ-1");
```

This is verification on the builder mock, not an assertion that a real `EmailRequest` contained those values. If you need both, use a real builder as in Section 8.

### 11.2. When to Use anyString and eq?

Example of a fluent method with two parameters:

```java
interface MetadataDraft {
    MetadataDraft header(String name, String value);
}
```

You can stub a result for a special method using matchers:

```java
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.when;

MetadataDraft draft = mock(MetadataDraft.class, Answers.RETURNS_SELF);

when(draft.header(eq("X-Trace"), anyString()))
        .thenReturn(draft);
```

However, **this stubbing is unnecessary if the header method returns the builder itself and has no other behavior**, because `RETURNS_SELF` already does that by default. Adding matchers just to lengthen the test can create unused stubbing under strictness.

If you truly must stub a multi-argument method, remember the rule: when one argument uses a matcher, the remaining arguments in the same Mockito call must also use matchers (e.g., `eq` for literals). Do not use `anyString()` to hide value bugs that the contract needs to check.

### 11.3. ArgumentCaptor Captures Data at the Boundary

If you need to inspect the exact string the SUT passes to `body(...)`:

```java
import org.mockito.ArgumentCaptor;

ArgumentCaptor<String> bodyCaptor =
        ArgumentCaptor.forClass(String.class);

verify(draft).body(bodyCaptor.capture());
assertEquals("Xin chào Alice", bodyCaptor.getValue());
```

`ArgumentCaptor` only captures the **argument of an actual invocation**. It cannot recover real builder state that has been mocked away. When an expected `String` is clear, `verify(draft).body("Xin chào Alice")` is usually simpler.

If the test uses a real builder and only mocks `EmailGateway`, a captor can inspect the completed `EmailRequest`:

```java
ArgumentCaptor<EmailRequest> requestCaptor =
        ArgumentCaptor.forClass(EmailRequest.class);

verify(gateway).send(requestCaptor.capture());

EmailRequest request = requestCaptor.getValue();
assertEquals("alice@example.test", request.recipient());
assertEquals("REQ-9", request.trackingId());
```

The snippet above assumes `WelcomeEmailService` ran with a real builder and a mocked gateway. If `EmailRequest` is a record with full `equals`, `verify(gateway).send(expected)` may also suffice.

## 12. Test Interactions Just Enough, Avoid Brittle Tests

Builder APIs often have many configuration methods. When mocking a builder with `RETURNS_SELF`, it is tempting to verify **every internal step**. Yet business requirements do not necessarily dictate the exact order of getters, setters, or helper call counts.

For example, the SUT might be refactored from:

```java
draft.recipient(email)
        .subject(subject)
        .body(body)
        .trackingId(id);
```

to:

```java
draft.trackingId(id)
        .recipient(email)
        .body(body)
        .subject(subject);
```

If the real builder has no ordering constraint, both chains can produce the same request. A test using `InOrder` to lock every setter will fail even though public behavior has not changed.

**Only use `InOrder` when ordering is truly part of the contract**, such as a `sign()` method that must only be called after all required fields are set, or an official SDK API requiring stages in order.

Consider three levels of checking:

| Contract to protect | Usually clearest approach |
| --- | --- |
| Does the SUT send the right request? | Real builder + `verify(gateway).send(expected)` |
| Does the SUT pass the right recipient to the SDK API? | RETURNS_SELF builder mock + `verify(draft).recipient(expected)` |
| A step must not repeat because it causes side effects? | `verify(draft, times(1)).specificCall(...)` if a real requirement |
| A method must never be called on an error branch? | `verify(draft, never()).method(...)` or `verifyNoInteractions(...)` when appropriate |
| Must there be no other interactions on the builder at all? | `verifyNoMoreInteractions(draft)` **only** when that is the contract, not by default |

**Do not write a test just to check that the builder mock returns itself** and conclude that the email was sent properly. `RETURNS_SELF` is test double configuration, not proof of business flow.

## 13. Common Errors and How to Fix Them

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| `NullPointerException` at `.subject(...)` | Builder mock uses normal default answer; `recipient(...)` returns `null` | Create builder mock with `RETURNS_SELF` or stub fluent setters to return the builder. |
| `draft.build()` returns `null` | Terminal return type is incompatible with mock; unstubbed | Stub `build()` or use a real builder when verifying assembled output. |
| Test passes even without `body(...)` | `build()` is stubbed to return a fixed request regardless of setters | Verify data passed into builder or use a real builder to check the complete request. |
| `verify(draft).recipient(...)` reports not invoked | SUT uses a different builder instance or did not reach that branch | Check `factory.newDraft()`, wiring, and input data. |
| `UnnecessaryStubbingException` | Redundant setter stubs even though `RETURNS_SELF` already returns the mock | Remove unnecessary stubbing; only stub the factory and terminal response. |
| `PotentialStubbingProblem` | Actual call differs from stubbed arguments under applicable strictness | Verify contract and actual arguments; do not widen matchers needlessly. |
| `InvalidUseOfMatchersException` | Mixing matchers and literals in the same Mockito call | Use `eq(...)` for remaining literals or use all literals. |
| Default `RETURNS_SELF` does not cross to another stage | Method return type is incompatible with current mock | Stub each stage separately or use an appropriate real API. |
| Spy builder runs I/O or mutates state during Arrange | `spy` executes unstubbed real methods; `RETURNS_SELF` is not a spy | Use a RETURNS_SELF mock or extract collaborator to avoid I/O. |
| Test fails when setter order changes | `InOrder` locks details not part of the contract | Assert final request or verify necessary fields; do not verify arbitrary order. |
| Test builds real builder without mocking gateway | Real gateway sends requests to external systems | Mock gateway and inject into SUT; use real builder if builder has no I/O. |
| `@Mock(answer = ...)` is `null` at test runtime | Missing MockitoExtension or annotation initialization | Add `@ExtendWith(MockitoExtension.class)` or create mock directly with `mock(...)`. |
| Test only asserts the value returned by `thenReturn` | Test tests the stub rather than SUT logic | Check arguments, SUT side effects, and add real-builder tests. |

### Quick Diagnostic Questions

1. **Which mock** is the SUT actually using? Is it the builder mock configured with `RETURNS_SELF`?
2. Does the failing method return the **builder**, **another stage**, a **value**, or `void`?
3. If it is `build()`, has the test supplied an intentional response?
4. Is the test checking **orchestration** or the **real builder's logic**?
5. Did a verification fail because the contract is broken, or because the test snapped a picture of internal call details?

Answering these five questions usually points to the right fix without adding more stubs or turning off strictness.

## 14. Practice Exercises

### Exercise A — Switch Default Mock to RETURNS_SELF

A test creates:

```java
EmailDraft draft = mock(EmailDraft.class);
draft.recipient("a@example.test")
     .subject("Thông báo")
     .body("Nội dung");
```

Explain why the test can throw `NullPointerException`, then fix it with `mock(EmailDraft.class, Answers.RETURNS_SELF)`. Assert `assertSame(draft, ...)` after the chain.

### Exercise B — Do Not Forget the Terminal Method

Use `EmailDraft` from Section 4. After enabling `RETURNS_SELF`, call all setters and `build()`. Predict the result when unstubbed; then use `when(draft.build()).thenReturn(expected)` and assert that the returned request is `expected`.

Explain why this step **does not test the real implementation** of `build()`.

### Exercise C — Compare Two Test Styles

Write two tests for `WelcomeEmailService`:

1. **Mock builder RETURNS_SELF:** stub `factory.newDraft()` and `draft.build()`, verify the fields passed to the builder and the `gateway.send(...)` call.
2. **Real builder:** use `InMemoryEmailDraft::new` for the factory, mock only the gateway, and assert the complete `EmailRequest`.

State which test will catch a bug if the builder implementation swaps the recipient and subject fields, and which test is better suited for isolating service logic from an external SDK.

### Exercise D — Handling Errors from build

Use Mockito to stub `draft.build()` to throw `IllegalStateException`. Call the service and use JUnit `assertThrows`; verify the gateway receives no send calls. Do not add stubbing for the fluent setters because `RETURNS_SELF` already suffices.

### Exercise E — Distinguish Stage Builders

Review `RecipientStage`, `SubjectStage`, and `BuildStage` in Section 10. Explain why a mock implementing only `RecipientStage` does not automatically become a `SubjectStage`. Write explicit stubbing connecting each stage mock, or propose using a real builder.

### Exercise F — Avoid Over-Verification

An old test uses `InOrder` to verify recipient → subject → body → trackingId followed by `verifyNoMoreInteractions`. The SUT is refactored to change the setter order while still producing the same `EmailRequest`. Propose a new test verifying **observable behavior** using a real builder and mocked gateway, or verifying only required setters if the builder belongs to an external SDK.

### Exercise G — Extend with ArgumentCaptor

Use `ArgumentCaptor<EmailRequest>` to capture the request sent to `EmailGateway`. With the real builder running, assert recipient, subject, and tracking ID. Explain why a captor cannot reconstruct the state of a builder that was replaced by a `RETURNS_SELF` mock.

### Guiding Answers

- **A:** Ordinary mocks typically return `null` for unstubbed fluent methods; `RETURNS_SELF` returns the mock when the return type is compatible.
- **B:** `build()` returns `EmailRequest`, so it does not automatically return the builder or create a request; it must be stubbed or backed by a real implementation.
- **C:** The real builder catches object-assembly bugs; the mock builder protects the data the service passes to the collaborator.
- **D:** `thenThrow` is configured by Mockito; `assertThrows` is JUnit asserting the exception; `verifyNoInteractions` guards against sending a request when build fails.
- **E:** Different stage types require corresponding mocks or a real implementation.
- **F:** Only lock order if there is a formal requirement; do not verify steps that are mere builder-writing details.
- **G:** Captor observes the actual invocation argument, rather than replacing execution of the builder's implementation.

## 15. Checklist Before Using RETURNS_SELF

- [ ] I verified the API has fluent methods **returning the same/compatible builder type**.
- [ ] I understand `RETURNS_SELF` is a **Mockito default Answer** and does not run real builder logic.
- [ ] I know unstubbed fluent calls return the same mock when the return type is compatible.
- [ ] I do not expect every method, especially `build()`, to return the builder mock.
- [ ] I explicitly stub terminal methods whose results the SUT depends on.
- [ ] I do not assume the mock automatically remembers recipient, subject, body, or tracking ID.
- [ ] I use `@Mock(answer = Answers.RETURNS_SELF)` with MockitoExtension when using annotations.
- [ ] I instantiate the real SUT and inject the builder factory/gateway mocks.
- [ ] I do not add individual stubbing for every setter when `RETURNS_SELF` already satisfies chaining.
- [ ] I only verify fields, calls, or side effects that belong to the contract.
- [ ] I use a real builder when I want to verify final data actually produced by the builder.
- [ ] I do not confuse `RETURNS_SELF` with `RETURNS_DEEP_STUBS`, `spy`, or a stateful fake.
- [ ] I check for stage builders, generic return types, or immutable builders before applying it.
- [ ] I do not use broad matchers or `verifyNoMoreInteractions` to hide or over-constrain behavior.
- [ ] I keep tests independent, avoid unused stubbing, and respect strictness.

**Conclusion:** `Answers.RETURNS_SELF` helps Mockito mock **fluent builder APIs** without stubbing every `this`-returning setter. It enables chained calls on **the same mock**, yet **creates no state, runs no real builder logic, and generates no terminal results**. In orchestration unit tests, use `RETURNS_SELF` for the builder mock, stub `build()` when needed, and verify arguments/interactions that truly matter. When you need to prove the request is assembled properly, use the real builder and mock at the outer boundary. Distinguishing these goals clearly keeps tests concise, trustworthy, and resilient to refactoring.