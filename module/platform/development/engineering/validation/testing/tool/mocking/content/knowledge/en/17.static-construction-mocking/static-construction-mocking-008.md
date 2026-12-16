# Inspecting the `constructed` List and Related Interactions in Mockito

## 1. When Objects Are Created with `new` Directly Inside the SUT

In Java unit testing, the preferred way to isolate dependencies is passing collaborators through a constructor or a factory. However, many legacy codebases instantiate objects directly with `new` inside a business method. In such cases, tests cannot easily pass a pre-built mock into place.

For example, a service needs to create two independent receipt renderers for two languages:

```java
ReceiptRenderer vi = new ReceiptRenderer("vi");
ReceiptRenderer en = new ReceiptRenderer("en");

String vietnamese = vi.render(orderId);
String english = en.render(orderId);
```

We want to verify **which instances were created**, **which initialization arguments were passed**, and **which `render(...)` calls each instance received**, without running the rendering algorithm or touching real infrastructure.

Mockito provides **constructor mocking** via `mockConstruction(...)`. Unlike mocking an existing object, this API temporarily intercepts matching `new` instantiations, returns mocks, and stores them in a list:

```java
try (MockedConstruction<ReceiptRenderer> construction =
        Mockito.mockConstruction(ReceiptRenderer.class)) {

    // Calls to new ReceiptRenderer(...) inside the scope create mocks.
    List<ReceiptRenderer> created = construction.constructed();
}
```

**Main takeaway of this lesson:** `constructed()` lets us inspect **which mocks were created within the constructor mocking scope**, yet it **does not prove by itself** that business methods were called. After retrieving each mock from the list, use `verify(...)` to verify interactions on that exact instance.

In the **Static and Construction** chapter of the test doubles/Mockito module, this is a helpful technique for handling code that cannot yet be refactored. It should not be used as the default choice for every class with a constructor.

## 2. Distinguishing Three Types of Observation

| What you want to know | Mockito API | Meaning |
| --- | --- | --- |
| How many instances were created in the scope? | `construction.constructed().size()` | Counts the **mocks created** by constructor mocking |
| Which instance was created first, second, etc.? | `construction.constructed().get(index)` | List in **creation order** |
| What arguments did the constructor receive? | `context.arguments()` | Observes parameter values for each creation |
| Which creation number is this? | `context.getCount()` | 1-based counter in the context (first is 1) |
| What method was called on a specific instance? | `verify(created.get(index)).method(...)` | Verifies invocations on **that specific mock** |
| What will the mock's method return? | `when(mock.method(...)).thenReturn(...)` in initializer | **Stubs** a response, not verification |

Three different questions are often confused:

1. **Instantiation:** Did the SUT execute `new ReceiptRenderer(...)`?
2. **Stubbing:** When the SUT calls `render(...)` on the mock, what does the mock return?
3. **Verification:** Which instance did the SUT actually call `render(...)` on, with what arguments, and how many times?

The `constructed()` list only answers question (1). To handle (2) or (3), you must explicitly stub and verify.

```mermaid
flowchart TD
    A["Open try-with-resources: mockConstruction"] --> B["SUT runs and calls new ReceiptRenderer('vi')"]
    B --> C["Mockito creates mock #1, runs initializer"]
    C --> D["SUT calls new ReceiptRenderer('en')"]
    D --> E["Mockito creates mock #2, runs initializer"]
    E --> F["SUT calls render(...) on each mock"]
    F --> G["constructed() → [mock #1, mock #2]"]
    G --> H["Assert count and constructor arguments"]
    H --> I["verify(mock #1), verify(mock #2)"]
    I --> J["Close scope to restore normal new behavior"]
```

## 3. Scope and Characteristics of `mockConstruction`

`MockedConstruction<T>` is a **closeable scope** (`AutoCloseable`). The safest practice is:

```java
try (MockedConstruction<ReceiptRenderer> construction =
        Mockito.mockConstruction(ReceiptRenderer.class)) {
    // Act and Assert go here.
}
// Outside the try block: constructor mocking is closed.
```

Important characteristics:

- **Time-scoped:** Only instantiations occurring while the scope is open are replaced. Instances created before the scope do not retroactively turn into mocks.
- **Thread-scoped:** Constructor mocking uses a **thread-scoped** mechanism. If the SUT creates objects on another thread, the test must not automatically expect the current scope to intercept those calls.
- **Skips real constructor execution for mocked objects:** Even though `context` contains the arguments passed to `new`, Mockito creates a mock instead of a normal instance; such a test **does not verify** real constructor execution, constructor validation, or constructor side effects.
- **Can hold multiple instances:** Each intercepted creation produces a separate mock, appended to the `constructed()` list in order.
- **Does not automatically mock static methods:** `mockConstruction(...)` applies to new objects; `mockStatic(...)` and `MockedStatic<T>` are a separate mechanism for static methods.

Mockito 5 uses the inline mock maker by default in supported JVM environments; projects using Mockito 4 typically need to configure the inline mock maker for constructor mocking. Availability also depends on the JVM, Java agent/instrumentation, test runner, and runtime environment; do not assume the API behaves identically on every Android runtime or instrumentation-restricted setup.

## 4. Complete Java Example: Two Renderers, Two Constructed Mocks

To give observations business meaning, define a hypothetical contract:

- Given a valid order ID, the service must create **two separate renderers**: one for Vietnamese (`vi`) and one for English (`en`).
- Each renderer receives the same order ID via `render(orderId)`.
- The service returns two strings in order: Vietnamese first, English second.
- Given a blank order ID, the service must reject it and **create zero** renderers.

We check both output and the object-creation boundary. If the application has **no** requirement to create two separate instances, asserting output alone might be better; forcing `constructed().size() == 2` then ties the test to an implementation detail.

### 4.1. Class whose constructor will be mocked

File `src/main/java/com/example/receipt/ReceiptRenderer.java`:

```java
package com.example.receipt;

import java.util.Objects;

public final class ReceiptRenderer {
    private final String language;

    public ReceiptRenderer(String language) {
        this.language = Objects.requireNonNull(language, "language");
        if (!language.equals("vi") && !language.equals("en")) {
            throw new IllegalArgumentException("Unsupported language");
        }
    }

    public String render(String orderId) {
        Objects.requireNonNull(orderId, "orderId");
        return language.equals("vi")
                ? "Biên nhận " + orderId
                : "Receipt " + orderId;
    }
}
```

The real constructor validates the language and assigns the field. In tests using constructor mocking, those steps are **not the code under test**; they are replaced by mock creation. Separate tests for the real constructor and `render` method are needed to ensure `ReceiptRenderer`'s own logic.

### 4.2. SUT calling `new` directly

File `src/main/java/com/example/receipt/ReceiptService.java`:

```java
package com.example.receipt;

import java.util.List;

public final class ReceiptService {
    public List<String> renderBilingual(String orderId) {
        if (orderId == null || orderId.isBlank()) {
            throw new IllegalArgumentException("orderId is required");
        }

        ReceiptRenderer vi = new ReceiptRenderer("vi");
        ReceiptRenderer en = new ReceiptRenderer("en");

        String first = vi.render(orderId);
        String second = en.render(orderId);
        return List.of(first, second);
    }
}
```

This example intentionally uses `new` directly to practice constructor mocking. In a more maintainable codebase, renderer creation could be placed behind a factory passed into the SUT rather than intercepting constructors.

### 4.3. Test creating two mocks and verifying each one

File `src/test/java/com/example/receipt/ReceiptServiceTest.java`:

```java
package com.example.receipt;

import org.junit.jupiter.api.Test;
import org.mockito.MockedConstruction;

import java.util.ArrayList;
import java.util.List;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.Mockito.mockConstruction;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

class ReceiptServiceTest {
    @Test
    void tracksConstructedRenderersAndVerifiesEachInvocation() {
        ReceiptService service = new ReceiptService();

        // Data read from constructor context.
        List<String> languages = new ArrayList<>();
        List<Integer> creationNumbers = new ArrayList<>();

        try (MockedConstruction<ReceiptRenderer> construction =
                mockConstruction(ReceiptRenderer.class, (mock, context) -> {
                    String language = (String) context.arguments().get(0);
                    languages.add(language);
                    creationNumbers.add(context.getCount());

                    // Stub response according to actual constructor argument.
                    if (language.equals("vi")) {
                        when(mock.render("ORD-7"))
                                .thenReturn("Biên nhận ORD-7");
                    } else if (language.equals("en")) {
                        when(mock.render("ORD-7"))
                                .thenReturn("Receipt ORD-7");
                    } else {
                        throw new IllegalArgumentException(
                                "Unexpected renderer language: " + language);
                    }
                })) {

            // Act: run the real SUT inside the new-interception scope.
            List<String> actual = service.renderBilingual("ORD-7");

            // Assert business output.
            assertEquals(
                    List.of("Biên nhận ORD-7", "Receipt ORD-7"),
                    actual);

            // Assert constructor call count and arguments.
            List<ReceiptRenderer> created = construction.constructed();
            assertEquals(2, created.size());
            assertEquals(List.of("vi", "en"), languages);
            assertEquals(List.of(1, 2), creationNumbers);

            // Verify interactions on EACH constructed instance itself.
            verify(created.get(0)).render("ORD-7");
            verify(created.get(1)).render("ORD-7");
        }
    }

    @Test
    void invalidOrderDoesNotConstructAnyRenderer() {
        ReceiptService service = new ReceiptService();

        try (MockedConstruction<ReceiptRenderer> construction =
                mockConstruction(ReceiptRenderer.class)) {

            assertThrows(IllegalArgumentException.class,
                    () -> service.renderBilingual(" "));
            assertTrue(construction.constructed().isEmpty());
        }
    }
}
```

`MockitoExtension` is not needed in this example because the mocks are created by `mockConstruction(...)` itself without `@Mock` or `@Captor` fields. The test is still JUnit Jupiter with Mockito; the dependencies must be present on the test classpath.

## 5. Interpreting Test Results Layer by Layer

### 5.1. `constructed()` tells you count and creation order

```java
List<ReceiptRenderer> created = construction.constructed();

assertEquals(2, created.size());
ReceiptRenderer first = created.get(0);
ReceiptRenderer second = created.get(1);
```

This list contains two **mocks** produced by two `new ReceiptRenderer(...)` calls inside the scope; they are not real renderers. `first` is the object created first, `second` is the object created next.

**Do not infer language solely from the index.** The illustrative test knows the order from the contract; when you need to confirm actual constructor arguments, read `context.arguments()`. If the SUT swaps `new ReceiptRenderer("en")` and `new ReceiptRenderer("vi")`, the list still has two instances, yet checking `languages` catches that change.

### 5.2. `Context.arguments()` tells you what was passed to the constructor

Inside the initializer:

```java
mockConstruction(ReceiptRenderer.class, (mock, context) -> {
    String language = (String) context.arguments().get(0);
    // ... stub mock based on language.
});
```

`Context` holds the arguments of the current instantiation. This is how to verify **initialization inputs**, rather than expecting an unstubbed `language()` getter on a mock to return data assigned by the real constructor. **The real constructor does not run**, so the mock's fields are not initialized normally.

If the class has multiple constructor overloads, `context.constructor()` tells you syntactically which constructor was invoked. For example, inside the initializer you can check:

```java
Class<?>[] parameterTypes =
        context.constructor().getParameterTypes();
assertArrayEquals(
        new Class<?>[] {String.class},
        parameterTypes);
```

The additional snippet needs `import static org.junit.jupiter.api.Assertions.assertArrayEquals;` if placed in the test class. Only check constructor signatures when selecting that overload is a **critical requirement**; otherwise, the test may become overly sensitive to refactoring.

### 5.3. `Context.getCount()` and list index are not the same

In the example:

| Creation | `context.getCount()` | Index in `constructed()` | Constructor argument |
| --- | ---: | ---: | --- |
| First | 1 | 0 | `"vi"` |
| Second | 2 | 1 | `"en"` |

`getCount()` starts at **1**; `List` indices start at **0**. Converting `getCount()` directly into an index without subtracting 1 easily selects the wrong mock. In practical tests, you usually only need `constructed()` and saving arguments in order.

### 5.4. `verify(...)` must target the exact instance

```java
verify(created.get(0)).render("ORD-7");
verify(created.get(1)).render("ORD-7");
```

These are two **independent** verifications. A call on the first mock does not make verification of the second mock pass. Likewise:

```java
verify(created.get(0)).render("ORD-7");
```

does not prove the second mock was used. A list with two elements only proves **two mocks were created**, not that each mock received a `render` call.

Do not call `verifyNoMoreInteractions(...)` on every mock just to lock down auxiliary operations. Verify the exact interactions that matter: for example, each renderer must receive the right order ID **once** if that is the contract.

## 6. Distinguishing Stubbing in the Initializer from Verifying After Act

This initializer:

```java
mockConstruction(ReceiptRenderer.class, (mock, context) -> {
    when(mock.render("ORD-7")).thenReturn("Receipt ORD-7");
});
```

only means **if** the SUT calls `render("ORD-7")` on a created mock, the mock returns the stubbed string. It **does not prove** the SUT called the method.

In a complete test:

- `when(...).thenReturn(...)` happens during **Arrange**, for each intercepted constructor call.
- `service.renderBilingual(...)` is **Act**, executing the SUT's real logic.
- `assertEquals(...)` and `verify(...)` happen **after Act**, checking outcomes and important interactions.

Without stubbing, the mock's `render(...)` method (returning `String`) may receive the default answer `null`; then `List.of(...)` in the SUT will throw `NullPointerException`. That does not mean the real renderer failed to handle it: the constructed object is a mock, and responses must be configured for the scenario.

## 7. Catching Two Creations Where One Instance Goes Unused

Suppose a buggy edit causes the SUT to do:

```java
ReceiptRenderer vi = new ReceiptRenderer("vi");
ReceiptRenderer en = new ReceiptRenderer("en");

return List.of(
        vi.render(orderId),
        vi.render(orderId)); // Bug: uses vi twice, ignores en.
```

`construction.constructed().size() == 2` **is still true**, because two objects were still created. However:

```java
verify(construction.constructed().get(0)).render("ORD-7");
verify(construction.constructed().get(1)).render("ORD-7");
```

will fail on the second mock because it had zero invocations. If business rules require each renderer to be used once, you can write:

```java
verify(construction.constructed().get(0), times(1))
        .render("ORD-7");
verify(construction.constructed().get(1), times(1))
        .render("ORD-7");
```

This extra snippet needs `times` imported, though `verify(mock).method(...)` **is already equivalent to `times(1)`**; the explicit form is only for emphasizing the count. Checking the constructed count and verifying calls are **two complementary aspects** that do not replace one another.

## 8. Proper Scope Closing, Thread Limits, and Avoiding Test Leaks

### 8.1. Why use `try-with-resources`?

```java
try (MockedConstruction<ReceiptRenderer> construction =
        mockConstruction(ReceiptRenderer.class)) {
    // Constructor mocking is active only here.
}
// new is no longer intercepted after the scope closes.
```

The scope is closed even if an assertion throws an error. If opened manually and `close()` is forgotten, subsequent tests on the same thread may continue being affected by constructor mocking, causing hard-to-trace failures. Do not store `MockedConstruction` in a static field shared between tests.

### 8.2. Constructors on other threads

Constructor mocking is thread-scoped; testing:

```java
try (MockedConstruction<ReceiptRenderer> construction =
        mockConstruction(ReceiptRenderer.class)) {
    // If the service runs new inside CompletableFuture.runAsync(...),
    // do not assume background threads are covered by this scope.
}
```

If business logic involves executors, event loops, or asynchronous processing, prefer **injecting a factory/client mock into the execution flow**, or using a controllable executor in tests. Do not pass mock scopes across threads assuming thread-safety. Asynchronous invocations occurring after the scope closes will also not be intercepted.

### 8.3. Objects existing before the scope

```java
ReceiptRenderer before = new ReceiptRenderer("vi");

try (MockedConstruction<ReceiptRenderer> construction =
        mockConstruction(ReceiptRenderer.class)) {
    // 'before' remains the real object created earlier.
    // Only matching new calls inside the scope are added to constructed().
}
```

Likewise, calling methods on `before` does not count toward verification for mocks in `constructed()`.

## 9. Testing the Real Constructor Is a Separate Job

A critical point: when Mockito replaces `new ReceiptRenderer("bad-language")` with a mock inside the scope, **the real constructor's validation is not what runs**. To test that the constructor rejects unsupported languages, write a test **outside any constructor-mocking scope**:

```java
@Test
void realConstructorRejectsUnsupportedLanguage() {
    assertThrows(IllegalArgumentException.class,
            () -> new ReceiptRenderer("fr"));
}
```

The test above verifies the real constructor. The `mockConstruction` test verifies how **`ReceiptService`** creates and uses its collaborators. Two tests protect two different contracts.

Similarly, a real constructor may register listeners, connect to networks, or allocate resources; constructor mocking does not prove those side effects work. To verify real integration, write an appropriate layer test without mocking the constructor.

## 10. When Should You Not Rely on `constructed()`?

Constructor mocking helps with legacy code, yet beware brittle tests:

| Case | Risk | Better alternative |
| --- | --- | --- |
| SUT is allowed to use one renderer or reuse objects | Asserting `size() == 2` locks down an implementation detail | Assert the output the user receives |
| Creation order is not a requirement | `get(0)`/`get(1)` turns red if creation order changes | Check output; or verify by argument without enforcing order |
| SUT creates objects across multiple threads | Scoped mocking does not automatically cross threads | Inject a factory or dependency via constructor |
| Constructor mocking is used broadly across many tests | Increases coupling to internal `new` and instrumentation | Refactor to a factory/interface |
| Wanting to test real constructor logic | Real constructor is bypassed | Write direct unit tests on the real class |
| Only needing to stub a collaborator's output | Mock construction may be overkill | Dependency injection with `@Mock`/`mock()` |

A more testable design passes a factory:

```java
interface ReceiptRendererFactory {
    ReceiptRenderer create(String language);
}

// Inside the refactored SUT:
ReceiptRenderer vi = factory.create("vi");
ReceiptRenderer en = factory.create("en");
```

This is a **refactoring sketch**, not a direct replacement for the complete source files in section 4: you need a constructor accepting `ReceiptRendererFactory` and a production factory implementation. Then tests can stub `factory.create("vi")` and `factory.create("en")` and verify contractual interactions instead of intercepting the `new` syntax.

## 11. Common Mistakes When Checking `constructed`

| Symptom | Common cause | Fix |
| --- | --- | --- |
| `constructed()` is empty | SUT did not take the `new` branch, object created before scope, or on another thread | Put Act inside scope, check control flow and thread |
| Two mocks exist yet verifying the second mock fails | SUT created it without calling the method on that mock | Check each instance and execution path |
| `render(...)` returns `null`, SUT errors | Constructor-mocked object uses default answer; method unstubbed | Stub needed responses in the initializer |
| Trying to check language via mock getter returns null | Real constructor did not initialize fields on the mock | Use `context.arguments()` instead of unstubbed fields/getters |
| Using `getCount()` as a list index | `getCount()` is 1-based, list is 0-based | Use `constructed().get(0)` for the first creation |
| Test accidentally assumes a fixed instance count | Verifying non-contractual implementation detail | Assert count only if creation count is meaningful |
| Constructor mock still affects other tests | Forgot to close scope | Use `try-with-resources` |
| Mockito reports constructor mocking unsupported | Mock maker/JVM does not support instrumentation | Check Mockito and inline mock maker/JVM setup |
| Test only asserts the list without asserting business output | Could create the right number of mocks while computing wrong data | Assert SUT outputs and key interactions |
| Verifying the wrong instance | Calling `verify` only on the first mock or an external real object | Use the right mock from `constructed()` per context |

## 12. Practice Exercises

1. **Counting creations:** Change the SUT to create only one `ReceiptRenderer("vi")`. Predict `constructed().size()`; which assertion catches the change?
2. **Wrong language:** Swap the two `new` calls from `vi, en` to `en, vi`. Check the `languages` list, output, and whether swapping order violates the stated contract.
3. **Created but unused:** Keep both `new` calls, yet call `render` twice on the first mock. Why does the count assertion still pass green while `verify` on the second mock fails?
4. **Context:** Add an assertion that `context.constructor().getParameterTypes()` has exactly one `String.class` parameter. When is checking this overload necessary, and when does it make the test overly tight?
5. **Scope:** Create objects outside `try` before and after constructor mocking. Explain which objects are real instances and which enter `constructed()`.
6. **Refactor:** Propose a factory interface for `ReceiptRenderer` and rewrite the test using dependency injection. Which test becomes less coupled to the `new` syntax?

### Self-assessment checklist

- [ ] I know `MockedConstruction.constructed()` contains the mocks created in the scope in creation order.
- [ ] I distinguish the `constructed` list from stubbing responses and verifying invocations.
- [ ] I use `context.arguments()` to read actual constructor arguments.
- [ ] I do not confuse 1-based `getCount()` with 0-based `List` indices.
- [ ] I place Act, output assertions, and verifications on constructed mocks inside `try-with-resources`.
- [ ] I understand the real constructor does not execute for instances under mocked construction.
- [ ] I do not implicitly assume the scope applies to other threads.
- [ ] I only check creation count/order when it is a meaningful requirement.
- [ ] I prefer factory/dependency injection when possible rather than overusing constructor mocking.

**Remember:** `constructed()` returns the **mocks created** within the `mockConstruction` scope. It helps count and identify individual instances, yet **does not confirm invocations by itself**: retrieve the exact mock from the list and call `verify(...)` for contractual interactions. Combining `context.arguments()`, assertions on SUT output, and `try-with-resources` keeps tests clear; apply this technique selectively so tests do not become brittle on refactor.
