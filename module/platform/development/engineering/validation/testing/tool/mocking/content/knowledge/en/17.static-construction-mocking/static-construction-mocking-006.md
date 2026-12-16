# Creating `MockedConstruction` to Observe Constructed Objects

> **Static and Construction — `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`**  
> Mockito normally isolates dependencies by creating mocks and passing them into the SUT's constructor. However, in older Java code, the SUT may call `new LegacyClient(...)` directly and not allow tests to pass a mock in. Mockito supports **construction mocking** via `mockConstruction(...)` and `MockedConstruction<T>`: within a defined scope, objects instantiated via the specified class's constructor become Mockito mocks; tests can configure each mock's behavior and inspect the list of those objects via `constructed()`. This lesson shows how to **observe constructed objects** in a controlled manner, avoid confusing "constructor was intercepted" with "real constructor was tested", and know when to switch to dependency injection so tests depend less on implementation details.

## 1. The Problem: The SUT Creates Its Own Dependency with `new`

Consider a long-standing payment processing service:

```java
class CheckoutService {
    private final PaymentPort payment;
    private final String taxEndpoint;

    CheckoutService(PaymentPort payment, String taxEndpoint) {
        this.payment = payment;
        this.taxEndpoint = taxEndpoint;
    }

    BigDecimal checkout(String region, BigDecimal subtotal) {
        LegacyTaxClient client = new LegacyTaxClient(taxEndpoint);
        BigDecimal rate = client.rateFor(region);

        BigDecimal total = subtotal.add(subtotal.multiply(rate));
        // Send payment command...
        return total;
    }
}
```

In this architecture:

- **`CheckoutService` is the SUT**: the total calculation and payment policy must execute for real in the unit test.
- **`LegacyTaxClient` is an infrastructure dependency**: its constructor or `rateFor(...)` may open connections, load config, or make HTTP calls.
- **`PaymentPort` is an already-extracted port**: it can be mocked and verified with Mockito in the usual way.
- The test **has nowhere to inject a `LegacyTaxClient`** because the SUT calls `new` inside `checkout(...)`.

Declaring `@Mock LegacyTaxClient client` will not automatically replace the object the SUT creates via `new LegacyTaxClient(...)`. Mockito does not scan every variable in your program and swap them for test-owned mocks.

Construction mocking creates a **scoped constructor interception boundary** so the test can invoke the real SUT without executing the real implementation of the created object. After the SUT runs, the test can retrieve the created mocks and inspect interactions with them.

## 2. Core API: `mockConstruction` and `constructed()`

Basic usage:

```java
import static org.mockito.Mockito.mockConstruction;
import static org.mockito.Mockito.verify;

import org.mockito.MockedConstruction;

try (MockedConstruction<LegacyTaxClient> scope =
             mockConstruction(LegacyTaxClient.class)) {

    // Objects created via new in this scope are Mockito mocks.
    LegacyTaxClient client = new LegacyTaxClient("https://tax.example.test");

    // constructed() returns the list of mocks created in the scope.
    assertEquals(1, scope.constructed().size());

    LegacyTaxClient created = scope.constructed().get(0);
    assertSame(client, created);
    // If the test calls methods on client, you can verify(created)...
}
```

`assertEquals` and `assertSame` come from JUnit Jupiter. The example above only demonstrates the **API mechanism**, not a business unit test: we called `new` ourselves and checked whether Mockito created a mock. A more meaningful test **calls the real SUT**, lets the SUT itself create the object, then asserts the output and verifies interactions through `scope.constructed()`.

### `try-with-resources` scope is what matters most

`MockedConstruction<T>` is a closeable resource (`AutoCloseable`). Use:

```java
try (MockedConstruction<LegacyTaxClient> scope =
             mockConstruction(LegacyTaxClient.class)) {
    // Arrange, Act, Assert, and Verify stay inside the scope.
}
// End of try block: Mockito closes the constructor interception scope.
```

While the scope is open, instantiating the target class **on the thread where the scope is active** is controlled by Mockito. Once the scope closes, subsequent `new` calls are no longer affected by that scope.

**Do not leave the scope open across multiple tests.** If you forget `close()`, constructor interception can break other tests running on the same thread. `try-with-resources` closes the resource even when an assertion or SUT call throws an exception, making it generally safer and cleaner than manual scope management.

### Nature of objects in `constructed()`

Elements inside `scope.constructed()` are **Mockito mocks**, not real objects that ran their full business constructor. You can:

- Stub behavior using `when(created.someMethod()).thenReturn(...)`.
- Verify calls using `verify(created).someMethod(...)`.
- Check the count of intercepted objects using `constructed().size()`.
- Iterate over the mocks in the order they were created within the scope.

However, you **must not conclude** that the real constructor ran, that fields were initialized, or that the object established real connections. Construction mocking intentionally replaces instantiation behavior to isolate dependencies.

## 3. Configuring Each Object Right When It Is Created

The `mockConstruction` overload with a **mock initializer** takes two parameters:

```java
try (MockedConstruction<LegacyTaxClient> scope =
             mockConstruction(
                     LegacyTaxClient.class,
                     (created, context) -> {
                         when(created.rateFor("VN"))
                                 .thenReturn(new BigDecimal("0.10"));
                     })) {

    // When SUT calls new LegacyTaxClient(...), Mockito creates a mock
    // and runs the initializer above for that newly created mock.
}
```

- `created`: the `LegacyTaxClient` mock created for the current instantiation being handled.
- `context`: metadata about the constructor call, including arguments and the selected constructor.
- `when(...).thenReturn(...)` inside the initializer configures behavior for the **newly created mock**, rather than stubbing a separate old object created manually by the test.

Related APIs:

| API | Meaning | When to use |
| --- | --- | --- |
| `Mockito.mockConstruction(Type.class)` | Intercept construction and create mocks with default responses. | Want to observe or verify calls on newly created objects. |
| `Mockito.mockConstruction(Type.class, initializer)` | Create a mock and configure each intercepted construction individually. | Objects created by the SUT need to return data or throw errors intentionally. |
| `scope.constructed()` | List of mocks created within the scope. | Check count, select instances, and verify. |
| `context.arguments()` | List of constructor arguments for that instantiation. | Check the URL, tenant ID, or configuration key passed in. |
| `context.constructor()` | Reflective `Constructor<?>` object invoked. | Distinguish constructor overloads if needed. |
| `context.getCount()` | Construction sequence number inside the scope. | Distinguish the 1st/2nd object in a specific scenario. |
| `scope.close()` | Ends the constructor interception scope. | Required when opening manually; normally use `try-with-resources`. |

**Note:** `context.arguments()` describes the data passed to the constructor; it does not mean the real constructor processed that data successfully. To test validation, field initialization, or side effects of the real constructor, write a separate test running the real constructor.

## 4. Complete JUnit 5 + Mockito Example: Observing Objects Created by the SUT

The example below uses Java 17+ (for `record`), JUnit Jupiter, and Mockito supporting construction mocking. The needed types are kept in a single test class for self-contained illustration.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.Mockito.mockConstruction;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.MockedConstruction;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class LegacyCheckoutServiceTest {

    record PaymentCommand(String orderId, BigDecimal amount) { }

    interface PaymentPort {
        void charge(PaymentCommand command);
    }

    static class LegacyTaxClient {
        private final String endpoint;

        LegacyTaxClient(String endpoint) {
            // Real constructor can only run safely
            // when the test does NOT intercept construction.
            this.endpoint = Objects.requireNonNull(endpoint);
        }

        BigDecimal rateFor(String region) {
            // In production code, this might be an HTTP request.
            throw new UnsupportedOperationException(
                    "External tax service is unavailable in unit tests");
        }

        String endpoint() {
            return endpoint;
        }
    }

    static final class CheckoutService {
        private final PaymentPort payment;
        private final String taxEndpoint;

        CheckoutService(PaymentPort payment, String taxEndpoint) {
            this.payment = payment;
            this.taxEndpoint = taxEndpoint;
        }

        BigDecimal checkout(
                String orderId, String region, BigDecimal subtotal) {

            // Validation runs before constructing client.
            if (orderId == null || orderId.isBlank()
                    || region == null || region.isBlank()
                    || subtotal == null || subtotal.signum() < 0) {
                throw new IllegalArgumentException("invalid checkout");
            }

            // Legacy constraint: SUT creates client itself.
            LegacyTaxClient client = new LegacyTaxClient(taxEndpoint);

            BigDecimal rate = client.rateFor(region);
            BigDecimal total =
                    subtotal.add(subtotal.multiply(rate));

            payment.charge(new PaymentCommand(orderId, total));
            return total;
        }
    }

    @Mock PaymentPort payment;

    @Test
    void observesConstructorAndVerifiesTotalAmount() {
        List<List<?>> constructorArguments = new ArrayList<>();

        try (MockedConstruction<LegacyTaxClient> scope =
                     mockConstruction(
                             LegacyTaxClient.class,
                             (client, context) -> {
                                 // Capture data passed into constructor.
                                 constructorArguments.add(
                                         new ArrayList<>(context.arguments()));

                                 // Response for each client created by SUT.
                                 when(client.rateFor("VN"))
                                         .thenReturn(new BigDecimal("0.10"));
                             })) {

            CheckoutService sut = new CheckoutService(
                    payment, "https://tax.example.test");

            BigDecimal actual = sut.checkout(
                    "ORD-51", "VN", new BigDecimal("100"));

            // Assert business outcome first.
            assertEquals(new BigDecimal("110.00"), actual);

            // SUT must create exactly one client and pass the right endpoint.
            assertEquals(1, scope.constructed().size());
            assertEquals(
                    List.of(List.of("https://tax.example.test")),
                    constructorArguments);

            // Created object is a mock that we can verify.
            LegacyTaxClient created = scope.constructed().get(0);
            verify(created).rateFor("VN");

            // Verify side effect through the separately mocked payment port.
            verify(payment).charge(new PaymentCommand(
                    "ORD-51", new BigDecimal("110.00")));
        }
    }

    @Test
    void clientFailureMustNotChargePayment() {
        try (MockedConstruction<LegacyTaxClient> scope =
                     mockConstruction(
                             LegacyTaxClient.class,
                             (client, context) -> {
                                 when(client.rateFor("VN"))
                                         .thenThrow(new IllegalStateException(
                                                 "tax unavailable"));
                             })) {

            CheckoutService sut = new CheckoutService(
                    payment, "https://tax.example.test");

            IllegalStateException error = assertThrows(
                    IllegalStateException.class,
                    () -> sut.checkout(
                            "ORD-52", "VN", new BigDecimal("100")));

            assertEquals("tax unavailable", error.getMessage());
            assertEquals(1, scope.constructed().size());
            verify(scope.constructed().get(0)).rateFor("VN");

            // Do not send charge command after tax lookup fails.
            verifyNoInteractions(payment);
        }
    }

    @Test
    void invalidInputMustNotConstructClient() {
        try (MockedConstruction<LegacyTaxClient> scope =
                     mockConstruction(LegacyTaxClient.class)) {

            CheckoutService sut = new CheckoutService(
                    payment, "https://tax.example.test");

            IllegalArgumentException error = assertThrows(
                    IllegalArgumentException.class,
                    () -> sut.checkout(
                            "ORD-53", "VN", new BigDecimal("-1")));

            assertEquals("invalid checkout", error.getMessage());

            // Validation must happen before new.
            assertTrue(scope.constructed().isEmpty());
            verifyNoInteractions(payment);
        }
    }
}
```

### What does each test protect?

| Scenario | Assertion on SUT | Construction observation | Interaction verification |
| --- | --- | --- | --- |
| 10% tax, payment succeeds | Total `110.00` from base `100`. | One client created with the right URL. | `rateFor("VN")` and `PaymentPort.charge(...)` with the right data. |
| Tax lookup fails | SUT throws `IllegalStateException`. | One client was still created. | Must not charge payment after error. |
| Invalid input data | SUT throws validation error. | `constructed()` list is empty. | Zero interactions with payment port. |

In the success test, the test uses the **mock initializer** to stub `rateFor("VN")` on the exact object the SUT just created. It does not create an independent `@Mock LegacyTaxClient` and hope the SUT uses it.

The test also observes **constructor arguments** without relying on the `endpoint` field inside the mock. This is a deliberate choice: `LegacyTaxClient`'s real constructor was replaced, so you cannot assume the `endpoint` field is populated with the passed value.

### Why do the tests place assertions inside the `try` block?

Because both the SUT behavior and the construction-mocked objects belong to the same scope. Keeping **Arrange → Act → Assert → Verify** inside the scope keeps boundaries clear and avoids unintended `new` calls before or after constructor interception. Upon leaving the scope, construction interception ends.

## 5. Observing Arguments and Constructor Overloads via `Context`

`MockedConstruction.Context` describes the **specific instantiation**, helping check which path the SUT chose.

### 5.1. `arguments()` — actual arguments at the time `new` was called

Example:

```java
List<List<?>> calls = new ArrayList<>();

try (MockedConstruction<LegacyTaxClient> scope =
             mockConstruction(LegacyTaxClient.class,
                     (client, context) -> {
                         calls.add(new ArrayList<>(context.arguments()));
                     })) {

    CheckoutService sut = new CheckoutService(
            payment, "https://tax.example.test");

    // For SUT to create client, you must invoke the relevant method;
    // if rateFor handling is needed, stub the corresponding response.
}
```

This snippet only illustrates capturing arguments and relies on variables/types from section 4; it is not yet a complete test because `sut.checkout(...)` is not called. In practice, configure responses as in the main example, invoke the SUT, and assert `calls`. Using `new ArrayList<>(context.arguments())` preserves `null` arguments; `List.copyOf(...)` rejects `null` elements.

**There is no need to verify every constructor argument.** Only check the endpoint, region, tenant, or configuration when they are behavior worth protecting. If changing from a constructor to a factory still produces the right payment data, an overly tight constructor test will break needlessly.

### 5.2. `constructor()` — identifying overloads

If the target class has multiple constructors:

```java
class LegacyTaxClient {
    LegacyTaxClient(String endpoint) { /* ... */ }
    LegacyTaxClient(String endpoint, int timeoutMillis) { /* ... */ }
}
```

you can read reflective metadata for the instantiation:

```java
mockConstruction(LegacyTaxClient.class, (client, context) -> {
    int parameterCount = context.constructor().getParameterCount();
    List<?> args = context.arguments();

    // Check 1-parameter or 2-parameter overload if the contract requires it.
});
```

This illustrates the mechanism; in real code, the `MockedConstruction` returned by `mockConstruction` must be **held and closed** with `try-with-resources`. `context.constructor()` reflects which constructor was selected, without re-executing the real constructor.

### 5.3. `getCount()` — distinguishing the 1st and 2nd instantiations

Inside the initializer, `context.getCount()` reports the sequence number of the creation recorded by Mockito in the scope. You can configure each instance with different data:

```java
try (MockedConstruction<LegacyTaxClient> scope =
             mockConstruction(
                     LegacyTaxClient.class,
                     (client, context) -> {
                         BigDecimal rate = context.getCount() == 1
                                 ? new BigDecimal("0.05")
                                 : new BigDecimal("0.10");

                         when(client.rateFor("VN")).thenReturn(rate);
                     })) {

    // If SUT initializes two clients in scope,
    // first client has rate 0.05, second client 0.10.
    // scope.constructed() holds them in creation order.
}
```

**Warning:** a test whose responses depend rigidly on "first client" or "second client" will be brittle if the SUT changes object construction order validly. Only use this technique when **creation order** is genuinely part of the protocol or test scenario. If data can be determined from constructor arguments, configuring based on `context.arguments()` is usually more resilient.

## 6. `constructed()`: Confirming Count and Verifying the Exact Instance

A standout feature of `MockedConstruction` is the list:

```java
List<LegacyTaxClient> created = scope.constructed();
```

It contains the **Mockito mocks** created by instantiations inside the monitored scope. Using this list, a test can ask:

- **Zero instances?** Perhaps the SUT stopped before touching the dependency, as in the validation branch.
- **Exactly one instance?** Useful when each operation must create a single client per the contract.
- **Multiple instances?** You can iterate and inspect how each instance was used.
- **Which calls were sent to the nth object?** Use `verify(created.get(n))`, not verifying another object created by the test itself.

Mechanical example with two objects (not a substitute for an SUT unit test):

```java
try (MockedConstruction<LegacyTaxClient> scope =
             mockConstruction(LegacyTaxClient.class)) {

    LegacyTaxClient first = new LegacyTaxClient("endpoint-A");
    LegacyTaxClient second = new LegacyTaxClient("endpoint-B");

    assertEquals(2, scope.constructed().size());
    assertSame(first, scope.constructed().get(0));
    assertSame(second, scope.constructed().get(1));
}
```

This is an illustration to understand `constructed()`; **do not stop at testing whether Mockito creates mocks correctly**. In useful unit tests, constructor calls must originate from the **real SUT**, while the test checks business outcomes and essential interactions.

### Do not verify using another new object

```java
// Wrong target: creating another object inside the scope
// just to verify, because it is a DIFFERENT mock instance.
//
// LegacyTaxClient other = new LegacyTaxClient("endpoint-A");
// verify(other).rateFor("VN"); // Not the client the SUT used.
```

Instead:

```java
LegacyTaxClient created = scope.constructed().get(0);
verify(created).rateFor("VN");
```

If multiple clients share the same type but differ in constructor arguments, combining `context.arguments()` and `constructed()` helps match each instance without depending on external objects.

## 7. Mocking a Constructor Does Not Mean the Real Constructor Ran

Two distinct mechanisms must be understood:

1. **Intercepting object construction calls**: Mockito returns a mock of the target class.
2. **Executing the real constructor**: Java logic inside the constructor initializes fields, validates parameters, and may perform I/O.

Construction mocking primarily serves **the first** goal. It does not prove the second.

Real constructor example:

```java
class LegacyTaxClient {
    private final String endpoint;

    LegacyTaxClient(String endpoint) {
        this.endpoint = Objects.requireNonNull(endpoint);
        // Might also open a socket or register resources.
    }

    String endpoint() {
        return endpoint;
    }
}
```

When `new LegacyTaxClient(...)` is intercepted:

- `context.arguments()` can show the endpoint string passed in.
- `scope.constructed().get(0)` is a Mockito mock.
- Calling an unstubbed `created.endpoint()` usually returns the mock's default value (e.g., `null`), **not proof that the field was assigned**.
- The test will **not automatically detect bugs** if the real constructor forgets `requireNonNull` or misinitializes resources.

To test real constructor logic, run the real constructor in a separate test outside the scope (or with an I/O-free design), or in an integration test with proper infrastructure dependencies. Do not use a unit test that intercepted the constructor to draw conclusions about the real constructor's effects.

### Mocked objects return default answers when unstubbed

`MockedConstruction` creates Mockito mocks, so unstubbed methods can return:

| Return type | Common default response |
| --- | --- |
| `int`, `long`, and numeric primitives | `0` or corresponding zero |
| `boolean` | `false` |
| `String` or most reference types | `null` |
| Collection/`Optional` depending on type and default answer | Empty value per Mockito policy |

Do not rely on these default values as evidence that the real client worked properly. In the example, if you forget to stub `rateFor("VN")`, `BigDecimal rate` may be `null` and the SUT will throw `NullPointerException` during multiplication. That is a **test Arrange mistake**, not proof of buggy tax calculation logic.

## 8. Comparing `MockedConstruction` with `MockedStatic`, Spies, and Regular Mocks

| Tool | What does it intercept/control? | When to use |
| --- | --- | --- |
| `@Mock LegacyTaxClient` / `mock(LegacyTaxClient.class)` | **Mock object created and owned by the test**; only used by SUT if passed the right reference. | SUT already receives dependencies via DI. |
| `spy(realObject)` | A specific object running real methods except stubbed ones; must manage side effects. | Legacy code needing real logic to run while intercepting a specific method. |
| `mockStatic(LegacyUtils.class)` + `MockedStatic` | **Static** method calls on the class within scope. | Legacy code calling an unextracted static helper. |
| `mockConstruction(LegacyClient.class)` + `MockedConstruction` | Constructor instantiations of `LegacyClient` within scope. | SUT directly `new`s an uninjectable dependency. |
| Simple-implementation fake | Provides simplified real state/behavior via an interface. | Repository/state that needs observation after operations. |

Construction mocking **does not automatically intercept static methods**: `LegacyClient.staticMethod()` is a separate mechanism. Conversely, `MockedStatic` has no `constructed()` to observe instances created with `new`.

If the SUT's constructor calls a static factory or creates another object through an intermediate class, verify **which exact class is actually being instantiated**. Do not assume mocking one class's constructor blocks all indirect effects.

### Why is `@Mock` not enough?

```java
@Mock LegacyTaxClient taxClient;

@Test
void example() {
    CheckoutService sut = new CheckoutService(payment, "endpoint");

    // SUT still calls new LegacyTaxClient("endpoint") inside checkout.
    // taxClient above does not automatically replace the newly constructed instance.
}
```

`MockitoExtension` manages declared mocks, but it **does not automatically intercept `new`**. Construction mocking must be explicitly enabled with `mockConstruction(...)`, or better yet, design the SUT to accept the client/factory via its constructor.

## 9. Threads and Asynchronous Tasks: Scope Does Not Cover the Whole Program

A particularly important limit: Mockito's construction mocking is designed with **per-thread** scope, not a global switch for every thread/JVM.

```java
try (MockedConstruction<LegacyTaxClient> scope =
             mockConstruction(LegacyTaxClient.class)) {

    // Direct path on the test thread is inside scope.

    // But if the SUT creates the client in another executor/thread,
    // do not assume new on that thread is also intercepted.
}
```

Example:

```java
CompletableFuture<BigDecimal> future =
        CompletableFuture.supplyAsync(() -> {
            LegacyTaxClient client = new LegacyTaxClient("endpoint");
            return client.rateFor("VN");
        });
```

In this situation, creating `LegacyTaxClient` happens on the executor's thread, not the thread that opened the scope. Therefore `scope.constructed()` on the test thread is **not a reliable way to track objects created from other threads**. A better approach is injecting a `TaxClientFactory` or a controllable executor, then testing the SUT through that abstraction.

If you need to wait for an asynchronous result, use `future.join()` or a deterministic completion mechanism per the contract. Adding `Thread.sleep(...)` to "wait for the object to appear" does not overcome thread-local limits and can create flaky tests.

### Scope should live only inside a single test

Do not keep `MockedConstruction` in a static field shared across multiple JUnit tests. Do not open the scope in `@BeforeAll` and close it in `@AfterAll` unless there is an extraordinary need and all effects are controlled. Safest pattern:

```java
@Test
void scenario() {
    try (MockedConstruction<LegacyTaxClient> scope =
                 mockConstruction(LegacyTaxClient.class)) {
        // Call SUT.
        // Assert and Verify.
    }
}
```

Keeping scopes narrow increases independence and prevents cross-contamination across repeated or parallel test runs.

## 10. Mock Maker, Java Runtime, and Project Configuration

Construction mocking requires an **instrumentation** mechanism supporting inline mocking. This capability depends on the Mockito version, mock maker, and JVM environment.

- With **Mockito 5** in supported JVM environments, the inline mock maker is selected by default; however, a project may configure a different mock maker, or the runtime may disallow the required instrumentation mechanism.
- With older Mockito generations, projects may need to enable the inline mock maker or corresponding dependency. Do not blindly copy instructions from one version into another project.
- Some newer Java environments or environments restricting dynamic agent attach may require configuring a Java agent per the corresponding Mockito/Byte Buddy documentation. Agent/attach messages are **environment issues**, not necessarily test logic errors.
- Not every JVM class, core library, or object type is appropriate for constructor interception. Avoid construction-mocking foundational classes such as `String`, class-loader classes, or special components.

Example dependency checklist with your project's build tool (for reference only, **not commands required for this lesson**):

```text
JUnit Jupiter
Compatible Mockito core version
Mockito JUnit Jupiter extension if using @ExtendWith(MockitoExtension.class)
Java/JVM supporting the required mock maker
```

If you encounter `MockMaker does not support construction mocks` or inline mock maker initialization errors, check Mockito/JVM versions and configuration first. Do not fix the test by adding `lenient()` or changing matchers; those edits do not address instrumentation causes.

## 11. Interacting with Matchers, `Answer`, and `ArgumentCaptor`

Construction mocking merely helps **acquire and configure the created mocks**; afterward you still use standard Mockito tools.

### Matchers inside the initializer

```java
try (MockedConstruction<LegacyTaxClient> scope =
             mockConstruction(LegacyTaxClient.class,
                     (client, context) -> {
                         when(client.rateFor(anyString()))
                                 .thenReturn(new BigDecimal("0.10"));
                     })) {
    // SUT can call rateFor with any non-null String region.
}
```

The example needs `static import org.mockito.ArgumentMatchers.anyString`. `anyString()` does not match `null` in modern Mockito. If the region must be valid, let **the SUT validate the region** rather than stubbing too broadly and concluding any input is valid.

When a method takes multiple parameters, if one parameter uses a matcher then the remaining parameters in the **same Mockito call** must also use matchers:

```java
when(client.rateFor(eq("VN"), anyString()))
        .thenReturn(new BigDecimal("0.10"));
```

This is a hypothetical API variant `rateFor(String region, String currency)`, different from the one-parameter signature in section 4. It illustrates the rule for combining `eq` and `anyString`, not code to drop directly into the main example.

### `ArgumentCaptor` for requests sent out of the SUT

Since `PaymentPort` is already an injected interface, use a captor on the **ordinary mock**:

```java
ArgumentCaptor<PaymentCommand> captor =
        ArgumentCaptor.forClass(PaymentCommand.class);

verify(payment).charge(captor.capture());

PaymentCommand actual = captor.getValue();
assertEquals("ORD-51", actual.orderId());
assertEquals(new BigDecimal("110.00"), actual.amount());
```

This is an alternative to `verify(payment).charge(new PaymentCommand(...))` in the example. If the record has value-based `equals` and only two fields need checking, verifying directly with the expected object can be shorter.

### `Answer` when responses depend on constructor arguments

Suppose the endpoint is part of the condition for the simulated response:

```java
try (MockedConstruction<LegacyTaxClient> scope =
             mockConstruction(LegacyTaxClient.class,
                     (client, context) -> {
                         String endpoint =
                                 (String) context.arguments().get(0);

                         when(client.rateFor("VN"))
                                 .thenAnswer(invocation ->
                                         endpoint.endsWith("/sandbox")
                                         ? new BigDecimal("0.05")
                                         : new BigDecimal("0.10"));
                     })) {
    // Test calls the real SUT.
}
```

This can be reasonable when simulating a simple infrastructure rule. However, if the initializer begins filling up with `Map`s, counters, connections, and state machines, consider creating a **fake** or extracting a factory to avoid building an entire complex fake service inside the callback.

## 12. Common Mistakes When Using `MockedConstruction`

### 12.1. Opening the scope **after** the SUT already created the client

```java
// Ineffective if the constructor already ran on this line:
// CheckoutService sut = new CheckoutService(...);

// Opening the scope after the new call you wanted to intercept is too late.
try (MockedConstruction<LegacyTaxClient> scope =
             mockConstruction(LegacyTaxClient.class)) {
    // ...
}
```

In the main example, `CheckoutService` only creates the client inside `checkout`, so opening the scope before calling `checkout` suffices. If another class creates the client inside the SUT's constructor, you must open the scope **before constructing the SUT**.

### 12.2. Forgetting to close the scope

```java
// Do not leak the scope:
// MockedConstruction<LegacyTaxClient> scope =
//         mockConstruction(LegacyTaxClient.class);
// ... forgot scope.close()
```

Another test running on the same thread may be affected. Use `try-with-resources` to close in all situations.

### 12.3. Creating a regular mock and assuming it replaces `new`

```java
LegacyTaxClient separate = mock(LegacyTaxClient.class);
when(separate.rateFor("VN")).thenReturn(new BigDecimal("0.10"));

// SUT calling new LegacyTaxClient(...) will not automatically pick separate.
```

To replace constructed objects, use `mockConstruction` or **refactor the SUT to inject the dependency**.

### 12.4. Verifying a constructor via `verify(created)` like a method verification

A constructor is not a method you can call as `verify(created).<init>(...)` in Java. To observe instantiation:

- Use `scope.constructed().size()` to know how many mocks were created.
- Use `context.arguments()` to know what arguments were passed in.
- Use `context.constructor()` if you genuinely need to distinguish overloads.
- Use `verify(created).rateFor(...)` to verify **methods called on the object after construction**.

### 12.5. Assuming fields or constructor side effects exist

`scope.constructed().get(0).endpoint()` may return `null` because it is a mock. Do not inspect internal fields and treat them as real constructor results. If the goal is to check the URL passed in, use `context.arguments()`.

### 12.6. Using construction mocking to prove the mocked class's behavior

When `LegacyTaxClient` is mocked, the real `rateFor` method **does not run**. The `CheckoutService` test verifies **`CheckoutService`'s calculation and coordination**, not that `LegacyTaxClient` performs HTTP properly or parses tax responses accurately.

Write separate tests for the real adapter/client at the appropriate integration or contract level.

### 12.7. Over-constraining the number of `new` calls

If the contract is merely "charge the right amount", asserting `constructed().size() == 1` can cause the test to break if the SUT switches to caching clients or using a factory, even when business results are unchanged.

Only lock down instance creation counts when:

- Each request is required to create a fresh resource; or
- Creating extra resources causes significant side effects or costs; or
- It is a temporary characterization test protecting legacy behavior prior to refactoring.

Otherwise, you can simply retrieve the relevant instance and verify the necessary data, or switch to testing the abstracted port after refactoring.

### 12.8. Trying to observe construction on another thread

Construction mocking is not a mechanism to track every `new` across every thread. If the SUT runs asynchronously, use an injected factory mock or a controllable executor to test that flow.

## 13. Refactoring: Moving from Hidden `new` to Factory/Injection

Construction mocking is very helpful when you **are not yet allowed to modify legacy code**. However, depending on `new LegacyTaxClient(...)` couples to an implementation detail. The long-term path is to create an explicit seam.

### Option A: inject the client directly

If a `LegacyTaxClient` can be safely reused:

```java
final class CheckoutService {
    private final TaxClient tax;
    private final PaymentPort payment;

    CheckoutService(TaxClient tax, PaymentPort payment) {
        this.tax = tax;
        this.payment = payment;
    }

    BigDecimal checkout(
            String region, BigDecimal subtotal) {

        BigDecimal rate = tax.rateFor(region);
        BigDecimal total =
                subtotal.add(subtotal.multiply(rate));
        // PaymentCommand and validation per the chosen contract.
        return total;
    }
}
```

`TaxClient` is a new interface with `BigDecimal rateFor(String region)`; the snippet above omits validation and charging to emphasize dependency injection rather than serving as a full drop-in replacement for section 4.

The test uses:

```java
TaxClient tax = mock(TaxClient.class);
PaymentPort payment = mock(PaymentPort.class);
CheckoutService sut = new CheckoutService(tax, payment);

when(tax.rateFor("VN"))
        .thenReturn(new BigDecimal("0.10"));

// Call SUT and assert output; no MockedConstruction needed.
```

### Option B: inject a factory when every operation needs a fresh client

If the real system must construct a client per transaction endpoint/tenant, you do not have to inject a singleton client. Extract a **factory**:

```java
interface TaxClientFactory {
    TaxClient create(String endpoint);
}

interface TaxClient {
    BigDecimal rateFor(String region);
}
```

SUT:

```java
final class CheckoutService {
    private final TaxClientFactory factory;
    private final PaymentPort payment;
    private final String endpoint;

    CheckoutService(TaxClientFactory factory,
                    PaymentPort payment, String endpoint) {
        this.factory = factory;
        this.payment = payment;
        this.endpoint = endpoint;
    }

    BigDecimal checkout(String orderId,
                        String region, BigDecimal subtotal) {
        TaxClient client = factory.create(endpoint);
        BigDecimal rate = client.rateFor(region);
        BigDecimal total =
                subtotal.add(subtotal.multiply(rate));
        payment.charge(new PaymentCommand(orderId, total));
        return total;
    }
}
```

This `CheckoutService` snippet illustrates the factory design; `PaymentCommand` is understood as the record from section 4. When applying to production, retain/restore the legacy version's validation at the appropriate point. The real factory can call `new LegacyTaxClient(endpoint)` outside the SUT.

Test:

```java
TaxClientFactory factory = mock(TaxClientFactory.class);
TaxClient client = mock(TaxClient.class);
PaymentPort payment = mock(PaymentPort.class);

when(factory.create("https://tax.example.test"))
        .thenReturn(client);
when(client.rateFor("VN"))
        .thenReturn(new BigDecimal("0.10"));

CheckoutService sut = new CheckoutService(
        factory, payment, "https://tax.example.test");

BigDecimal total = sut.checkout(
        "ORD-61", "VN", new BigDecimal("100"));

assertEquals(new BigDecimal("110.00"), total);
verify(factory).create("https://tax.example.test");
verify(client).rateFor("VN");
verify(payment).charge(
        new PaymentCommand("ORD-61", new BigDecimal("110.00")));
```

Here **there is no need to intercept constructors**. The test checks the factory contract and important interactions rather than depending on internal `new` details. If calling the factory does not need to be locked down tightly, you can reduce verification and focus on asserting outputs and side effects.

### Legacy system modernization roadmap

1. Write needed characterization tests using `MockedConstruction` to preserve the SUT's current behavior.
2. Identify which classes are self-instantiated and their purpose: connection, time, data, session, or HTTP client.
3. Create a small interface for the behavior the SUT actually needs.
4. If multiple clients must be created, create a factory/adapter responsible for constructing the objects.
5. Migrate the SUT to constructor injection; keep calculation logic and validation inside the SUT.
6. Replace construction mocking with regular mocks/fakes for the dependency/factory.
7. Test the real client/adapter at the appropriate layer to avoid missing mocked-out behavior.
8. Gradually remove tests tied to `new` counts if those counts are no longer part of the business contract.

## 14. Deciding When to Use `MockedConstruction`

| Situation | Recommended decision |
| --- | --- |
| SUT calls `new LegacyClient(...)` and legacy code cannot yet be modified. | `MockedConstruction` is a reasonable transitional solution. |
| SUT already accepts `TaxClient` via its constructor. | Use `@Mock` / `mock(...)`; no need to intercept `new`. |
| Need to inspect arguments passed to the legacy constructor. | `context.arguments()` inside the mock initializer. |
| Need to check how many instances the SUT creates. | `scope.constructed().size()` if the count is part of the contract. |
| Need to verify methods the SUT calls on the newly created client. | `verify(scope.constructed().get(index))`. |
| Need to test `LegacyClient`'s own constructor. | Do not intercept construction; run the real constructor in an appropriate test. |
| SUT creates the client on another worker thread. | Prefer factory/DI; test-thread scope is insufficient. |
| Many tests must mock constructors of the same class. | Consider extracting an interface/factory to reduce coupling. |
| Want to intercept static methods rather than `new`. | Look at `MockedStatic` or an adapter, not `MockedConstruction`. |
| Dependency has simple read/write state. | Consider an in-memory fake behind an interface. |

**Default direction:** create the real SUT, inject mocks/stubs/fakes into controllable ports, assert observable behavior first, and then verify necessary interactions. Only use construction mocking when constrained by the current architecture.

## 15. Practice Checklist

1. **Identify the exact class instantiated with `new`** in the SUT's execution path and ensure it is within test scope.
2. **Verify Mockito/JVM capabilities**: version, mock maker, instrumentation, and target class limitations.
3. **Open the scope before the SUT creates the object**; use `try-with-resources`.
4. **Use a mock initializer to stub necessary responses** on each newly created mock.
5. **Capture constructor parameters via `context.arguments()`** if they carry business significance.
6. **Call the real SUT's public API**, rather than calling `new` yourself just to prove Mockito runs.
7. **Assert output, state, or exceptions** to verify the SUT's real logic.
8. **Inspect `scope.constructed()`** to obtain the exact mocks the SUT created.
9. **Use `verify(created)`** for important methods and `verify(payment)` for outbound effects.
10. **Do not assume the real constructor ran** or that the mock's fields were assigned.
11. **Do not use a scope to track other threads**, and do not share a mutable scope across tests.
12. **Do not lock down every `new` unnecessarily**; think about refactoring to a factory/DI.
13. **Close scopes at the right time**, never leaking construction mocking between tests.
14. **Separate tests for the real client/adapter** when you need to verify I/O, HTTP, config, retries, or initialization.

## 16. Self-Check

**1. The SUT calls `new LegacyTaxClient(...)`. The test only declares `@Mock LegacyTaxClient client`. Will the SUT automatically use that mock?**  
No. `@Mock` creates an instance for the test, but does not automatically replace objects the SUT creates with `new`. You must inject the instance explicitly or open `MockedConstruction` in the proper scope.

**2. What does `scope.constructed()` contain?**  
The list of Mockito mocks corresponding to the intercepted instantiations of the target class within the scope. The test can retrieve them to stub/verify, though they are not real objects that ran the business constructor.

**3. How do you confirm the `"https://tax.example.test"` endpoint was passed by the SUT when creating the client?**  
Use `context.arguments()` in the mock initializer to capture and assert constructor arguments. Do not expect to read the `endpoint` field on the mock as on a real object.

**4. What does `MockedConstruction.Context.getCount()` do?**  
It reports the creation sequence number inside the scope, which can be used to differentiate instances. Avoid depending on sequence numbers if changing object creation order does not alter the contract.

**5. Does calling `verify(new LegacyTaxClient(...)).rateFor("VN")` check the exact client the SUT created?**  
No. `new` creates a different instance. Retrieve the instance to inspect from `scope.constructed()` and `verify` on that exact instance.

**6. Can you leave the scope open until the end of the suite and share it?**  
You should not. Scopes can affect tests sharing the same thread and easily leak state. Use `try-with-resources` per test.

**7. Does construction mocking prove the real constructor opens connections properly?**  
No. The constructor is intercepted, so its real logic is not verified. Separate tests are needed for the real constructor/client.

**8. If the client is created inside `CompletableFuture.supplyAsync(...)` on another thread, is the test's `scope.constructed()` guaranteed to see it?**  
No. Construction mocking scope is thread-local; a more sustainable solution is injecting a factory or clarifying seams for async operations.

**9. The SUT can accept `TaxClientFactory` via its constructor. Should you keep using `mockConstruction` to check `new` counts?**  
Normally no. Stubbing/verifying the factory via an interface and asserting SUT results is much more durable. Only check object creation counts if that is a critical contract.

**10. Are `MockedStatic` and `MockedConstruction` interchangeable?**  
No. `MockedStatic` controls static method calls; `MockedConstruction` controls instance creation via constructors.

**11. If you forget to stub `rateFor` on the newly created mock, what can happen?**  
The method can return Mockito's default answer, such as `null` for `BigDecimal`. The SUT may throw an error during calculation; this is typically a test setup issue.

**12. When can `constructed().size() == 1` make a test brittle?**  
When creating exactly one client is only an implementation detail. Switching to a cache, factory, or reusing a client might not break business rules yet will cause the count assertion to fail.

**Conclusion:** `MockedConstruction<T>` is a tool for **intercepting and observing instances created via constructors** in a controlled scope. Use `mockConstruction(...)` to create the scope, `MockInitializer` and `Context` to configure/capture instantiations, `constructed()` to retrieve the exact mocks created by the SUT, and `verify` to check required calls. Always place the scope in `try-with-resources`, and remember the thread-scope limitation as well as the fact that the real constructor is not tested. For Java code you can modify, **constructor injection or factories** remain the preferred design so unit tests stay clear and resilient when refactoring.
