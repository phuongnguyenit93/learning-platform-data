# Checked Exceptions and the Method `throws` Contract

## Learning Objectives

In Java unit tests with Mockito, we sometimes need to simulate a failing dependency: reading a document fails, a connection drops, or writing data does not succeed. A `thenThrow(...)` or `doThrow(...)` statement might look reasonable, yet Mockito rejects it with the message **"Checked exception is invalid for this method!"**. The cause usually lies in the **`throws` contract of the method being mocked**.

In the **Exceptions and `void` Methods** chapter of the test double/Mockito practice module, this lesson helps you:

- Distinguish **checked exceptions** and **unchecked exceptions** in Java.
- Read a `throws` signature and determine which exceptions are allowed to be declared and simulated.
- Use `when(...).thenThrow(...)` for methods with a return value and `doThrow(...).when(...)` for `void` methods.
- Explain why the Java compiler and Mockito check exceptions at **two different times**.
- Test how the SUT propagates or translates exceptions without performing real I/O.
- Verify only meaningful interactions, avoiding tying tests to too many implementation details.

## 1. What Is a Checked Exception?

In Java, classes extending `Throwable` are categorized by how the compiler treats them:

| Kind | Examples | Rule for calling code |
|---|---|---|
| **Checked exception** | `IOException`, `SQLException`, `ParseException` | Must **catch** with `try/catch` or **declare** with `throws` (when the call can throw that exception). |
| **Unchecked exception** | `IllegalArgumentException`, `IllegalStateException`, `NullPointerException` | Not required to be declared or caught; all extend `RuntimeException`. |
| **Error** | `OutOfMemoryError`, `StackOverflowError` | Not required to be declared or caught; should not be used to simulate normal business errors. |

For example, `IOException` is a checked exception:

```java
import java.io.IOException;

interface DocumentPort {
    String fetch(String id) throws IOException;
    void save(String id, String contents) throws IOException;
}
```

The `throws IOException` signature is part of the **Java contract**: any code calling `fetch(...)` or `save(...)` through the `DocumentPort` type must account for the possibility of an `IOException`.

```java
void printDocument(DocumentPort port) throws IOException {
    System.out.println(port.fetch("doc-9"));
}
```

If you remove `throws IOException` from `printDocument(...)` without adding `try/catch`, Java reports a compilation error. The `throws` signature does not guarantee that every actual call will throw; it defines **the checked exceptions that may be propagated according to the contract**.

### Allowed exception types must be compatible

If a method declares `throws IOException`, it can throw `IOException` or a **subclass** such as `FileNotFoundException`; it cannot arbitrarily substitute `SQLException` because those two classes are not in that inheritance relationship. A broader `throws Exception` declaration could cover both, but an API should usually state specific exceptions so callers understand the exact failure cause.

An overriding method must not **broaden** the set of checked exceptions compared to the parent/interface method. For example, an implementation's `fetch(...)` is allowed to declare only `FileNotFoundException`, or declare no checked exceptions at all; it must not add `throws SQLException` if the interface only allows `IOException`.

## 2. Two Layers of Rules When Stubbing with Mockito

Mockito accepts stubbing configuration in Java code, but that does not erase Java language rules:

1. **The Java compiler** checks the call to the method: if the signature has `throws IOException`, the test must handle or declare that checked exception. This rule applies even when the called object is a mock and there is no real I/O.
2. **Mockito** checks the exception you ask the mock to throw: a checked exception must **conform to the `throws` contract** of the method being stubbed. Otherwise, Mockito may throw a `MockitoException` immediately when setting up the stub.

Let's distinguish them clearly:

```java
// Java sees that fetch(...) declares throws IOException.
// Therefore the method containing this line must catch or declare throws IOException.
when(port.fetch("doc-9")).thenThrow(new IOException("timeout"));
```

For a method that **does not** declare `throws IOException`, the statement `thenThrow(new IOException(...))` may still **compile**, because the `thenThrow` API signature accepts `Throwable`. However, Mockito will **reject an invalid checked exception when configuring the stub**. The two mechanisms have different timing and responsibilities.

## 3. Preparing the SUT: Real Logic and Fake Dependencies

We will use a running example. `DocumentService` is responsible for fetching a document, normalizing its content, and sending the content to be saved. Read/write operations are performed by `DocumentPort`:

```java
import java.io.IOException;
import java.util.Objects;

final class DocumentService {
    private final DocumentPort port;

    DocumentService(DocumentPort port) {
        this.port = Objects.requireNonNull(port);
    }

    String loadTitle(String id) throws IOException {
        return port.fetch(id).trim();
    }

    void publish(String id, String contents) throws IOException {
        if (contents == null || contents.isBlank()) {
            throw new IllegalArgumentException("contents must not be blank");
        }
        port.save(id, contents);
    }
}
```

**Design meaning:** `DocumentService` is the **real SUT** to test, while `DocumentPort` is a dependency replaced by a Mockito mock. We do not need to read files or send real HTTP requests to verify whether the service reacts properly to I/O errors.

To run the test examples below, the project uses **Java 17+**, **JUnit Jupiter (JUnit 5)**, **Mockito Core**, and **`mockito-junit-jupiter`**. `@ExtendWith(MockitoExtension.class)` initializes `@Mock` fields before each test run.

## 4. `thenThrow(...)` with Methods That Have a Return Value

Because `DocumentPort.fetch(String)` returns `String` and declares `throws IOException`, we can stub a valid `IOException`:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.when;

import java.io.IOException;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class DocumentLoadTest {
    @Mock DocumentPort port;

    @Test
    void propagatesCheckedExceptionFromFetch() throws IOException {
        when(port.fetch("doc-9"))
            .thenThrow(new IOException("storage unavailable"));

        DocumentService service = new DocumentService(port);

        IOException actual = assertThrows(
            IOException.class,
            () -> service.loadTitle("doc-9")
        );
        assertEquals("storage unavailable", actual.getMessage());
    }

    @Test
    void returnsTrimmedDocumentWhenFetchSucceeds() throws IOException {
        when(port.fetch("doc-9")).thenReturn("  Hello  ");
        DocumentService service = new DocumentService(port);

        assertEquals("Hello", service.loadTitle("doc-9"));
    }
}
```

The first test arranges `port.fetch(...)` to throw a checked exception, invokes the **real logic** of `DocumentService`, and verifies that the exception is propagated out. The second test protects the success behavior: the service must call `trim()` on the fetched content.

**Why do both test methods declare `throws IOException`?** On the line `when(port.fetch("doc-9"))`, the `fetch(...)` call still appears in Java code with a signature containing `throws IOException`. The compiler requires the setup part to handle the checked exception, even though at runtime the mock will not access real storage.

For a JUnit test, `@Test void testName() throws IOException` is a valid way to handle exceptions from the arrange section. However, when calling the SUT **inside** `assertThrows(..., () -> ...)`, JUnit's lambda is allowed to throw `Throwable`; calls inside that lambda alone do not force the test method to declare `throws`.

### Subclasses of checked exceptions

Because `FileNotFoundException` extends `IOException`, the following configuration is also valid:

```java
when(port.fetch("missing"))
    .thenThrow(new java.io.FileNotFoundException("not found"));
```

Mockito also supports several variants, such as `thenThrow(IOException.class)`. When you need to check a specific message or cause, creating an explicit exception **instance** is clearer to read.

## 5. `void` Methods: Use `doThrow(...).when(...)`

`DocumentPort.save(...)` returns `void`, so the following syntax is **invalid in Java**:

```java
// Invalid: when(...) requires an expression with a value, whereas save(...) returns void.
// when(port.save("doc-9", "Hello")).thenThrow(new IOException("disk full"));
```

To simulate a failure of a `void` method, use the `doThrow(...).when(mock)...` family:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.doThrow;
import static org.mockito.Mockito.verify;

import java.io.IOException;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class DocumentPublishTest {
    @Mock DocumentPort port;

    @Test
    void propagatesCheckedExceptionFromVoidSave() throws IOException {
        doThrow(new IOException("disk full"))
            .when(port).save("doc-9", "Hello");
        DocumentService service = new DocumentService(port);

        IOException actual = assertThrows(
            IOException.class,
            () -> service.publish("doc-9", "Hello")
        );

        assertEquals("disk full", actual.getMessage());
        verify(port).save("doc-9", "Hello");
    }
}
```

The mock records the call even when that call throws an exception; therefore `verify(port).save(...)` can succeed after `assertThrows`. However, if the sole goal is **that the I/O error is propagated out**, the assertion on the exception is already the focus; only add `verify` when calling `save` properly is part of the contract the test needs to protect.

For a regular mock, a `void` method **does nothing by default**. There is no need for `doNothing()` just to reconfigure this behavior:

```java
// Unstubbed void mock: does nothing by default.
DocumentPort port = org.mockito.Mockito.mock(DocumentPort.class);
port.save("doc-9", "Hello"); // Just a call to the mock.
```

In the example above, if placed directly inside a method, the compiler still requires **`throws IOException` or `try/catch`**, because `save` declares a checked exception. With a **spy**, `doNothing().when(spy).save(...)` can be useful to prevent the real `void` method from causing side effects, though it must be isolated carefully because unstubbed methods on a spy still run for real.

## 6. Mockito Rejects Checked Exceptions Not in the Contract

Consider an interface that does not declare `throws`:

```java
interface AuditSink {
    void record(String event);
    String lastEvent();
}
```

The configurations below are **wrong** if you try to force `AuditSink` to throw `IOException` (a checked exception):

```java
AuditSink audit = org.mockito.Mockito.mock(AuditSink.class);

// May compile, but Mockito rejects it when setting up the stub:
// doThrow(new IOException("disk full")).when(audit).record("CREATED");
// when(audit.lastEvent()).thenThrow(new IOException("disk full"));
```

This is not because Mockito "does not support checked exceptions", but because **`record` and `lastEvent` do not declare `throws IOException`**. Mockito does not let a mock produce a checked exception that the method is not permitted to throw by contract.

| Method signature | Configured exception | Result |
|---|---|---|
| `String fetch(String id) throws IOException` | `new IOException(...)` | Valid |
| `String fetch(String id) throws IOException` | `new FileNotFoundException(...)` | Valid, is a subclass of `IOException` |
| `String fetch(String id) throws IOException` | `new SQLException(...)` | Invalid, rejected by Mockito |
| `String lastEvent()` | `new IOException(...)` | Invalid, rejected by Mockito |
| `String lastEvent()` | `new IllegalStateException(...)` | Valid by exception type, since it is unchecked |
| `void record(String event)` | `new IllegalStateException(...)` used with `doThrow` | Valid by exception type |

**The right fix** depends on the actual contract:

- If the operation by design **can report a checked I/O error**, declare `throws IOException` on the appropriate interface/API and let callers handle it.
- If the API intentionally **does not expose checked exceptions**, the adapter must translate the I/O error into a **meaningful unchecked exception**, or return an error result per design; the test simulates that error type.
- If you only want to test a "not found" or "invalid data" scenario, use an exception that matches the **semantics** of the API, rather than arbitrarily picking `IOException`.

For example, `UncheckedIOException` is an unchecked wrapper for `IOException`, but use it only when translating I/O errors fits the application's contract.

### Interface contracts vs. implementing classes

An easily overlooked detail: an implementing class can **narrow** `throws` compared to the interface:

```java
import java.io.IOException;

interface Reader {
    String read() throws IOException;
}

class CachedReader implements Reader {
    @Override
    public String read() {
        return "cached";
    }
}
```

If a variable has type `Reader`, Java requires handling `IOException` when calling `read()`. If a variable has type `CachedReader`, calling `read()` does not require handling that checked exception. When creating a mock, **the actual method signature on the mocked type** also determines which checked exceptions Mockito allows configuring; therefore you should mock the exact abstraction that the SUT uses.

## 7. SUT Design: Propagate or Wrap the Exception?

In the earlier example, `DocumentService` chose to **propagate** `IOException`:

```java
String loadTitle(String id) throws IOException {
    return port.fetch(id).trim();
}
```

This approach fits when the caller needs to know about the I/O error to retry, fall back, or display an error. Another business API might want to **hide I/O details** and provide an application-domain unchecked exception:

```java
final class DocumentUnavailableException extends RuntimeException {
    DocumentUnavailableException(String message, Throwable cause) {
        super(message, cause);
    }
}

final class SafeDocumentService {
    private final DocumentPort port;

    SafeDocumentService(DocumentPort port) {
        this.port = port;
    }

    String loadTitle(String id) {
        try {
            return port.fetch(id).trim();
        } catch (java.io.IOException cause) {
            throw new DocumentUnavailableException(
                "Cannot load document " + id, cause
            );
        }
    }
}
```

Test for the error-translation case:

```java
import static org.junit.jupiter.api.Assertions.assertSame;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

import java.io.IOException;
import org.junit.jupiter.api.Test;

class SafeDocumentServiceTest {
    @Test
    void wrapsIoFailureButPreservesOriginalCause() throws IOException {
        DocumentPort port = mock(DocumentPort.class);
        IOException cause = new IOException("connection reset");
        when(port.fetch("doc-9")).thenThrow(cause);

        SafeDocumentService service = new SafeDocumentService(port);

        DocumentUnavailableException error = assertThrows(
            DocumentUnavailableException.class,
            () -> service.loadTitle("doc-9")
        );
        assertSame(cause, error.getCause());
    }
}
```

**What the test needs to protect** is the error-handling policy: propagating `IOException` or converting it into `DocumentUnavailableException` while preserving `cause`. You should not change that policy just to make stubbing easier.

## 8. Do Not Confuse Setup Errors with SUT Errors

With a Mockito **spy**, real methods are called by default. The syntax `when(spy.fetch("doc-9")).thenThrow(...)` can **execute the real `fetch` right in the arrange step**, before the test invokes the SUT. If the real `fetch` accesses files, it might throw `IOException` prematurely or cause side effects.

```java
import java.io.IOException;
import static org.mockito.Mockito.doThrow;
import static org.mockito.Mockito.spy;

DocumentPort spyPort = spy(new DocumentPort() {
    @Override
    public String fetch(String id) throws IOException {
        throw new IOException("real fetch was invoked");
    }

    @Override
    public void save(String id, String contents) throws IOException {
        throw new IOException("real save was invoked");
    }
});

// Avoid when you want to isolate the real call during stubbing:
// when(spyPort.fetch("doc-9")).thenThrow(new IOException("failure"));

// Does not run real fetch during configuration:
doThrow(new IOException("failure"))
    .when(spyPort).fetch("doc-9");
```

The `DocumentPort` implementation here simulates a real method that can throw an error. The snippet illustrates the difference in **execution timing**: `doThrow(...)` does not invoke the real `fetch` when setting up the stub. It also works for methods with a return value when you need to avoid calling a spy's real method during stubbing.

If the goal is simply to simulate an external adapter failure, **`mock(DocumentPort.class)` is usually more suitable than a spy**. Only use partial mocking when there is a specific reason, such as working with legacy code where dependencies have not yet been separated.

## 9. Verify Just Enough Interactions, Even When Exceptions Occur

A method that throws an error may have already called a dependency, or it may stop **before** calling it. A test should verify interactions if that is an important part of the contract.

For example, blank content must be rejected **before writing**:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verifyNoInteractions;

import org.junit.jupiter.api.Test;

class DocumentValidationTest {
    @Test
    void rejectsBlankContentWithoutSaving() {
        DocumentPort port = mock(DocumentPort.class);
        DocumentService service = new DocumentService(port);

        assertThrows(
            IllegalArgumentException.class,
            () -> service.publish("doc-9", "  ")
        );
        verifyNoInteractions(port);
    }
}
```

Here, `verifyNoInteractions(port)` expresses the real requirement: **do not touch the storage system if the data is invalid**. Meanwhile, in the `IOException`-propagation test, it is not necessary to check every internal helper; checking the exception type and cause/message per the contract may be enough.

When you need to inspect arguments created inside the SUT, Mockito has `ArgumentCaptor`; when you just need to compare specific strings/IDs, `verify(port).save("doc-9", "Hello")` is enough. If you mix argument matchers in the same call, use matchers for all corresponding arguments, such as `eq("doc-9")` combined with `captor.capture()`. Whatever choice you make, protect **what is externally observable** rather than tightly coupling tests to internal helper call order that is not part of the requirements.

## 10. Common Mistakes and How to Spot Them

| Symptom | Common cause | How to fix |
|---|---|---|
| Java reports `unreported exception IOException` in the test | Calling `when(port.fetch(...))` or `verify(port).save(...)` when the method declares a checked exception | Add `throws IOException` to the test or `try/catch` in the appropriate place |
| Java fails to compile `when(mock.save(...))` | `save` returns `void` | Use `doThrow(...).when(mock).save(...)` |
| Mockito reports invalid checked exception | Stubbing `IOException` on a method that does not allow that exception | Check the `throws` signature and choose an exception allowed by the contract |
| Test expects an I/O error, but mock returns default and throws nothing | Stub was not set up for the error scenario | Use `thenThrow` or `doThrow` accurately |
| Stubbing on a spy makes the test fail right in the arrange section | `when(spy.method())` runs the real method | Prefer `doReturn` / `doThrow` when stubbing a spy |
| Test `assertThrows(Exception.class, ...)` still PASSES even when throwing the wrong error type | Assertion is too broad and may even catch `NullPointerException` | Check the exception type matching the contract, and message/cause when needed |
| Test `verify`s too many internal calls | Coupled to the implementation | Only verify boundaries with business significance |

**Do not mistake a red test for a discovered business bug.** If Mockito rejects stubbing due to an invalid `throws` contract, the mistake is in the **test setup**. To prove the SUT handles an exception properly, configure a valid stub, run the test, and check assertions on the SUT's result or error.

## 11. Self-Check Practice

Suppose we have the following interface:

```java
interface NotificationSender {
    void send(String recipient) throws java.io.IOException;
    String currentStatus();
}
```

**Question 1.** To make `send("an@example.com")` throw `IOException`, should you write `when(sender.send(...)).thenThrow(...)` or `doThrow(...).when(sender).send(...)`?

**Answer:** Use `doThrow(new IOException("timeout")).when(sender).send("an@example.com")` because `send` returns `void` and declares `throws IOException`.

**Question 2.** Can you write `when(sender.currentStatus()).thenThrow(new IOException("timeout"))`?

**Answer:** The syntax may compile, but Mockito rejects the checked `IOException` because `currentStatus()` does not declare that error type.

**Question 3.** Can you use `doThrow(new IllegalStateException("offline")).when(sender).send("an@example.com")`?

**Answer:** Yes, because `IllegalStateException` is an unchecked exception. However, a test should only use it if that matches the error policy of the method under consideration.

**Question 4.** The test `void verifiesCall() { verify(sender).send("an@example.com"); }` reports a compilation error related to `IOException`. Why?

**Answer:** Java looks at the `send(...)` signature with `throws IOException`, even when the call appears after `verify(sender)`. The test method must declare `throws IOException` or catch the exception.

**Question 5.** `IOException` was stubbed successfully, yet the test only asserts `verify(sender).send(...)` and does not call the SUT. Does that prove the SUT handles errors properly?

**Answer:** Not yet. The test must call the real SUT and use `assertThrows(...)`, or check the result/fallback if the SUT handles the error, depending on the contract.

### Key Takeaways

- **Checked exceptions are part of the `throws` contract**; Java forces callers to handle them, while Mockito refuses to stub checked exceptions outside the contract.
- **`thenThrow`** works conveniently with methods that have a return value; **`doThrow`** is the necessary choice for `void` methods.
- Even with mocks, **the compiler still sees `throws`** on calls inside `when` or `verify`.
- With spies, avoid accidentally running real code during stubbing; consider `doThrow(...).when(spy)...` or mocking the dependency.
- Test the **SUT's exact error-handling policy**: propagating, wrapping the cause, or blocking invalid operations.
- Only add `verify` and `ArgumentCaptor` when the checked interactions/arguments belong to the contract being protected.
