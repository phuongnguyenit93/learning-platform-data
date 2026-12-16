# Reading Constructor Context and Configuring Each Created Mock

> **Chapter:** Static and Construction. **Module:** `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`. This lesson shows how to use `Mockito.mockConstruction(...)`, `MockedConstruction.Context`, and the initializer callback to **read constructor call arguments, recognize constructor overloads, distinguish instantiation counts, and individually stub each instance created with `new`**. The focus is Java unit testing using controlled test doubles without indiscriminately replacing the logic of the system under test (SUT).

## 1. The Problem: The SUT Calls `new` Mid-Workflow

A legacy service may directly instantiate a library object:

```java
public String issueInvoice(String id, long cents) {
    LegacyInvoiceClient client = new LegacyInvoiceClient("VN", 2_000);
    return client.issue(id, cents);
}
```

If `LegacyInvoiceClient.issue` actually sends HTTP requests, a unit test risks hitting external systems. An ordinary Mockito mock like `mock(LegacyInvoiceClient.class)` **does not automatically replace** the object the SUT creates with `new`: the test holds one mock, while the SUT still invokes the constructor and uses a different instance.

There are three ways to handle this:

1. **Preferred long-term design:** inject `InvoiceClient` or an `InvoiceClientFactory` into the service, so the test supplies a regular mock/stub/fake.
2. **If legacy code is hard to change immediately:** use `Mockito.mockConstruction(LegacyInvoiceClient.class)` to intercept instantiations of that class within a narrow scope on the corresponding thread.
3. **If the goal is to test `LegacyInvoiceClient`'s own constructor logic or implementation:** instantiate the real object and test it directly; do not use construction mocking to bypass code that needs testing.

This chapter focuses on the second option, while always recognizing why it is a **temporary legacy/seam support tool**, not the default architectural solution.

### Difference between an existing mock object and mock construction

```text
Regular test:
    LegacyInvoiceClient fake = mock(LegacyInvoiceClient.class)
    SUT still runs: new LegacyInvoiceClient(...)  -> different instance

Test with mockConstruction:
    try (MockedConstruction<LegacyInvoiceClient> scope = ...) {
        SUT runs: new LegacyInvoiceClient(...)
                        |
                        v
                   Mockito returns mock
                        |
                        v
                callback (mock, context)
                        |
                   stub for newly created instance
    }
    scope.close() -> ends interception scope
```

Key distinction: **`mockConstruction` does not turn the SUT into a mock**. The SUT's code still executes for real; only instances of the **specified type** created inside the interception scope are replaced by Mockito.

## 2. Core Components of the API

Common full-form usage:

```java
import org.mockito.MockedConstruction;

import static org.mockito.Mockito.mockConstruction;
import static org.mockito.Mockito.when;

try (MockedConstruction<LegacyInvoiceClient> construction =
        mockConstruction(
                LegacyInvoiceClient.class,
                (mock, context) -> {
                    // Configure the mock specifically for this new call.
                    when(mock.region()).thenReturn(
                            (String) context.arguments().get(0)
                    );
                })) {

    // Only new calls occurring within the scope and on the right thread
    // are intercepted by construction mocking.
    LegacyInvoiceClient client = new LegacyInvoiceClient("VN");
}
```

`MockedConstruction` implements `AutoCloseable`, so `try-with-resources` is recommended. The callback receives:

- `mock`: the Mockito mock object **just created** in place of this specific construction; use it for `when(...).thenReturn(...)`, `doReturn`, `doAnswer`, or other rules.
- `context`: a `MockedConstruction.Context` holding information about the **intercepted constructor invocation**.

Three `Context` methods to know:

| API | Returned data | Proper usage |
| --- | --- | --- |
| `context.arguments()` | `List<?>` containing arguments passed directly to the current construction, in order | Read region, timeout, ID, etc., then configure the right response for that instance. |
| `context.constructor()` | `java.lang.reflect.Constructor<?>` describing the invoked constructor | Distinguish overloads via `getParameterCount()` or `getParameterTypes()`, not merely argument count when types differ. |
| `context.getCount()` | 1-based sequence number of the construction in the scope | Tag creations for diagnostics, or configure results by sequence when that is truly contractual. |

`Context` **is not a real instance that ran its constructor**. Do not treat `context.arguments()` as proof that side effects or validation in the constructor body ran: when construction is mocked, normal object initialization steps are replaced, and unstubbed method calls typically return Mockito's default answers.

## 3. Building a Runnable Example: `InvoiceService` and Self-Instantiated Client

We want a scenario with **two `new` calls using two different argument sets**, so it is clear that the callback receives a distinct `Context` for each call.

Place `src/main/java/training/mockconstruction/InvoiceService.java`, using Java 17 or newer:

```java
package training.mockconstruction;

import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

record InvoiceRequest(String id, long cents) {
    InvoiceRequest {
        if (id == null || id.isBlank() || cents <= 0) {
            throw new IllegalArgumentException("Invalid invoice request");
        }
    }
}

class LegacyInvoiceClient {
    private final String region;
    private final int timeoutMillis;

    LegacyInvoiceClient(String region) {
        this(region, 1_000);
    }

    LegacyInvoiceClient(String region, int timeoutMillis) {
        this.region = Objects.requireNonNull(region, "region");
        if (timeoutMillis <= 0) {
            throw new IllegalArgumentException("Invalid timeout");
        }
        this.timeoutMillis = timeoutMillis;
    }

    String region() {
        return region;
    }

    int timeoutMillis() {
        return timeoutMillis;
    }

    String issue(String invoiceId, long cents) {
        // Simulates an unconnected I/O client: do not make real network calls.
        throw new UnsupportedOperationException("External invoice API");
    }
}

public final class InvoiceService {
    public List<String> issueAll(List<InvoiceRequest> requests) {
        Objects.requireNonNull(requests, "requests");

        List<String> responses = new ArrayList<>();
        for (InvoiceRequest request : requests) {
            Objects.requireNonNull(request, "request");

            String region = request.id().startsWith("EU-") ? "EU" : "VN";
            LegacyInvoiceClient client =
                    new LegacyInvoiceClient(region, 2_000);

            responses.add(client.issue(request.id(), request.cents()));
        }
        return List.copyOf(responses);
    }
}
```

**Boundary under test:**

- The real SUT is `InvoiceService`. It determines the region, chooses the timeout, creates the client, passes the ID and cents to `issue`, and collects results in order.
- `LegacyInvoiceClient` acts as the collaborator created with `new`. In a real-world client, `issue` might perform HTTP calls. In this learning example, the method throws `UnsupportedOperationException` to make clear that **tests must not run the real method**.
- `InvoiceRequest` is a data record: instantiated for real, no mocking needed.

No real code computes an invoice response inside `InvoiceService`; in the unit test, the client's responses are deliberate fake data. The test still must confirm what the service is responsible for: right region, right amount, and right result ordering.

### Why does the example use overloads?

`LegacyInvoiceClient` has two constructors:

```java
new LegacyInvoiceClient("VN");
new LegacyInvoiceClient("EU", 2_000);
```

The first call has one `String` parameter; the second has `String` and `int`. `context.constructor()` lets us determine which exact constructor was invoked during mock construction.

## 4. Configuring Each Mock Based on `context.arguments()`

Write the test in `src/test/java/training/mockconstruction/InvoiceServiceTest.java`:

```java
package training.mockconstruction;

import java.util.List;
import org.junit.jupiter.api.Test;
import org.mockito.MockedConstruction;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.ArgumentMatchers.anyLong;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.Mockito.mockConstruction;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

class InvoiceServiceTest {

    @Test
    void eachConstructorCreatesMockStubbedByItsOwnRegion() {
        try (MockedConstruction<LegacyInvoiceClient> construction =
                mockConstruction(LegacyInvoiceClient.class,
                        (mock, context) -> {
                            // SUT uses the (String, int) constructor.
                            assertEquals(2,
                                    context.constructor().getParameterCount());

                            String region =
                                    (String) context.arguments().get(0);
                            int timeoutMillis =
                                    (Integer) context.arguments().get(1);
                            assertEquals(2_000, timeoutMillis);

                            // This stubbing applies only to the current mock.
                            when(mock.region()).thenReturn(region);
                            when(mock.timeoutMillis()).thenReturn(timeoutMillis);

                            when(mock.issue(anyString(), anyLong()))
                                    .thenAnswer(invocation -> {
                                        String invoiceId =
                                                invocation.getArgument(
                                                        0, String.class
                                                );
                                        long cents =
                                                invocation.getArgument(
                                                        1, Long.class
                                                );
                                        return "ACK:" + region + ":"
                                                + invoiceId + ":" + cents;
                                    });
                        })) {

            InvoiceService sut = new InvoiceService();

            List<String> actual = sut.issueAll(List.of(
                    new InvoiceRequest("VN-101", 12_000L),
                    new InvoiceRequest("EU-202", 50_000L)
            ));

            assertEquals(List.of(
                    "ACK:VN:VN-101:12000",
                    "ACK:EU:EU-202:50000"
            ), actual);

            // Mocks are recorded in construction order.
            List<LegacyInvoiceClient> created =
                    construction.constructed();
            assertEquals(2, created.size());

            assertEquals("VN", created.get(0).region());
            assertEquals("EU", created.get(1).region());
            assertEquals(2_000, created.get(0).timeoutMillis());
            assertEquals(2_000, created.get(1).timeoutMillis());

            // Verification of business calls on each instance.
            verify(created.get(0)).issue("VN-101", 12_000L);
            verify(created.get(1)).issue("EU-202", 50_000L);
        }
    }
}
```

### Step-by-step walkthrough

1. `mockConstruction(LegacyInvoiceClient.class, initializer)` establishes a constructor interception scope for **one class**.
2. For each `new LegacyInvoiceClient(region, 2_000)` triggered by the SUT, Mockito creates a **new mock** and invokes `(mock, context) -> ...` for that specific creation.
3. `context.arguments().get(0)` reveals the region passed to the constructor **this time**, not the previous time. The first iteration receives `"VN"`, the second receives `"EU"`.
4. The callback stubs `region()`, `timeoutMillis()`, and `issue(...)` on **that exact newly created mock**. Thus mock #1 and mock #2 respond differently without global shared stubbing.
5. `construction.constructed()` returns the list of mocks created in the scope, in creation order. We use this list to verify the exact ID and amount of each `issue` call.
6. Upon leaving the `try` block, `construction.close()` is called even if an exception occurs. The interception scope ends.

The assertions inside the callback check the example's expected setup. If the SUT changes from the two-parameter constructor to the one-parameter constructor, the test fails clearly where signature/timeout no longer match. **Only lock down this signature when selecting that constructor and timeout is critical behavior**; if it is an implementation detail, see the injected-factory approach in section 11.

### Why still verify arguments after stubbing `issue(...)` with broad matchers?

`when(mock.issue(anyString(), anyLong()))` creates an easily observable illustrative response. However, `anyLong()` does not guarantee the SUT passed the right cent amount. Therefore the test still checks:

```java
verify(created.get(0)).issue("VN-101", 12_000L);
verify(created.get(1)).issue("EU-202", 50_000L);
```

If ID or amount arguments are contractual, exact verification here is valuable. Conversely, do not verify internal getters or methods not required by the contract.

## 5. Reading All Three Pieces of Info: `arguments`, `constructor`, `getCount`

Even with a scope creating only one type of mock, you may still encounter multiple **constructor overloads**. Rather than guessing the overload from data, use `context.constructor()` to inspect the signature.

Independent test example (add this method to `InvoiceServiceTest`, adding imports for `ArrayList`, `assertSame`, `assertEquals`):

```java
@Test
void readsConstructorOverloadsAndCreationSequenceNumbers() {
    List<List<?>> argumentLists = new java.util.ArrayList<>();
    List<Integer> parameterCounts = new java.util.ArrayList<>();
    List<Integer> creationCounts = new java.util.ArrayList<>();

    try (MockedConstruction<LegacyInvoiceClient> construction =
            mockConstruction(LegacyInvoiceClient.class,
                    (mock, context) -> {
                        // Snapshot: do not store the context List reference directly.
                        argumentLists.add(
                                List.copyOf(context.arguments())
                        );
                        parameterCounts.add(
                                context.constructor().getParameterCount()
                        );
                        creationCounts.add(context.getCount());

                        // Both constructors accept region at index 0.
                        String region =
                                (String) context.arguments().get(0);
                        when(mock.region()).thenReturn(region);
                    })) {

        LegacyInvoiceClient first = new LegacyInvoiceClient("VN");
        LegacyInvoiceClient second =
                new LegacyInvoiceClient("EU", 1_500);

        assertEquals(
                List.of(List.of("VN"), List.of("EU", 1_500)),
                argumentLists
        );
        assertEquals(List.of(1, 2), parameterCounts);
        assertEquals(List.of(1, 2), creationCounts);

        assertEquals("VN", first.region());
        assertEquals("EU", second.region());

        assertEquals(2, construction.constructed().size());
        org.junit.jupiter.api.Assertions.assertSame(
                first, construction.constructed().get(0)
        );
        org.junit.jupiter.api.Assertions.assertSame(
                second, construction.constructed().get(1)
        );
    }
}
```

In this test, `getCount()` increments in construction order within the scope; the first creation has count 1. `constructor().getParameterCount()` reflects the parameter count **of the exact overload invoked**. The values `"VN"`, `"EU"`, and `1_500` in `arguments()` are the test inputs passed in.

**Note:** `context.constructor()` also supports `getParameterTypes()`, `getDeclaringClass()`, and standard Reflection APIs from `java.lang.reflect.Constructor`. If two overloads have the same number of parameters with different types, distinguish them by **type signature** rather than `getParameterCount()` alone.

### When to use `getCount()` for stubbing?

If the contract genuinely specifies results based on creation count, you can write:

```java
try (MockedConstruction<LegacyInvoiceClient> construction =
        mockConstruction(LegacyInvoiceClient.class,
                (mock, context) -> {
                    String response = "CREATED-" + context.getCount();
                    when(mock.issue(anyString(), anyLong()))
                            .thenReturn(response);
                })) {

    LegacyInvoiceClient first = new LegacyInvoiceClient("VN");
    LegacyInvoiceClient second = new LegacyInvoiceClient("EU");

    assertEquals("CREATED-1", first.issue("A", 100L));
    assertEquals("CREATED-2", second.issue("B", 200L));
}
```

However, in most problems, **business-meaningful arguments** (`region`, `tenantId`, `currency`) are better than `getCount()`. If the service changes client creation order while keeping results correct, stubbing tied to `getCount() == 1` for the first customer can break the test on a valid refactor.

## 6. `constructor()` Helps Verify Which Overload Was Called

For classes with multiple overloads, `arguments()` and `constructor()` answer **two different questions**:

- **`arguments()`:** "What values were passed to this `new` call?"
- **`constructor()`:** "Which overload with which parameter types did the call select?"

Example checking the constructor taking `String` and `int`:

```java
Class<?>[] parameterTypes =
        context.constructor().getParameterTypes();

assertEquals(2, parameterTypes.length);
assertEquals(String.class, parameterTypes[0]);
assertEquals(int.class, parameterTypes[1]);
```

This snippet lives inside a construction mock callback; `context` is the variable received from the callback. A primitive `int` has parameter type `int.class` even though the value retrieved from `List<?>` is boxed as `Integer`.

If a constructor uses varargs, `context.constructor().isVarArgs()` can help distinguish signature characteristics. Do not rely on `String.valueOf(context.arguments())` to parse data; use real types with appropriate casts.

**Common trap:** checking `arguments().size()` to infer the constructor overload while forgetting multiple overloads can share the **same parameter count**; in such classes, use `getParameterTypes()` or compare `constructor()` against a known signature.

### Constructor arguments can be null

`context.arguments()` reflects the constructor invocation, so if code passes `null` for a reference parameter, the corresponding element can be `null`. Read and check before casting/calling methods:

```java
Object rawRegion = context.arguments().get(0);
String region = (String) rawRegion;

if (region == null) {
    throw new IllegalArgumentException(
            "SUT should not construct client with null region"
    );
}
```

The example in section 5 used `List.copyOf(context.arguments())` because all arguments were non-null. **`List.copyOf` rejects null elements**; if you need to record argument lists containing null, use `new ArrayList<>(context.arguments())` (assuming `import java.util.ArrayList`), or record individual elements in a suitable structure.

When construction is mocked, the real constructor body may not execute, so a constructor that normally checks `region != null` **is not guaranteed** to throw as when creating a real instance. If constructor invariants need testing, write a separate test with real objects.

## 7. `constructed()`: Accessing and Verifying Each Created Mock

`MockedConstruction.constructed()` provides the list of mock instances created while the scope is active. This is useful because in production code, the SUT does not return client references externally; ordinary tests would have no direct variable to `verify`.

```java
try (MockedConstruction<LegacyInvoiceClient> construction =
        mockConstruction(LegacyInvoiceClient.class,
                (mock, context) -> {
                    when(mock.issue(anyString(), anyLong()))
                            .thenReturn("OK");
                })) {

    InvoiceService sut = new InvoiceService();
    sut.issueAll(List.of(
            new InvoiceRequest("VN-1", 1_000L),
            new InvoiceRequest("EU-2", 2_000L)
    ));

    List<LegacyInvoiceClient> created =
            construction.constructed();

    assertEquals(2, created.size());
    verify(created.get(0)).issue("VN-1", 1_000L);
    verify(created.get(1)).issue("EU-2", 2_000L);
}
```

Reading the meaning properly:

- `created.size()` is the number of instances intercepted **within the scope** (on the applicable thread).
- `created.get(0)`, `created.get(1)` correspond to construction order.
- The `verify` calls verify invocations on **each mock**, not on the real SUT.
- Do not call `verify(sut)` because `InvoiceService` is a real object.

If the code only requires "producing the right result" without specifying **how many clients** or **creation order**, counting the mock list can make the test overly tight. In this example, creation count is checked to practice the API and confirm the service handles each request with one client; in real production code, reusing a client might be a valid optimization.

### Do not confuse `constructed()` with constructor arguments

`constructed()` holds the **created mocks**. `context.arguments()` holds the **constructor data** for a specific creation. Do not try to fetch configuration parameters by calling `created.get(0).region()` if the callback **has not stubbed `region()`**: mock construction does not guarantee running constructor field assignments, so the getter could return `null` instead of the passed value.

## 8. Configuring Per Mock: Three Strategies

There are three common strategies to tailor responses per instance:

| Strategy | Data used | Advantage | Risk |
| --- | --- | --- | --- |
| By **constructor arguments** | `context.arguments()` | Ties directly to region, tenant, endpoint, timeout | Depends on legacy constructor parameter order/meaning; breaks if legacy design changes. |
| By **overload** | `context.constructor()` | Can simulate differently based on selected constructor | Couples to exact signature; unnecessary if the test only cares about output. |
| By **creation sequence** | `context.getCount()` | Handy for diagnostics and intentionally sequence-dependent scenarios | Couples to object creation order instead of the contract. |

### 8.1. By region in the constructor (preferred for the example)

```java
String region = (String) context.arguments().get(0);

when(mock.issue(anyString(), anyLong()))
        .thenAnswer(call -> {
            String id = call.getArgument(0, String.class);
            return region + ":" + id;
        });
```

This snippet sits inside the callback, using the current creation's `context`. Do not declare a shared mutable `region` variable outside the callback and overwrite it across iterations if the test creates multiple objects; a locally captured variable per invocation is safer and clearer.

### 8.2. By overload

```java
int parameters = context.constructor().getParameterCount();

if (parameters == 1) {
    when(mock.region()).thenReturn("DEFAULT");
} else if (parameters == 2) {
    when(mock.region()).thenReturn(
            (String) context.arguments().get(0)
    );
} else {
    throw new AssertionError("Unexpected constructor overload");
}
```

This makes sense only when overloads carry **genuinely distinct semantics** and the test needs to highlight that difference. If overloads change while business behavior remains right, an overly specific test becomes hard to maintain.

### 8.3. By creation order

```java
int number = context.getCount();
when(mock.issue(anyString(), anyLong()))
        .thenReturn("RESPONSE-" + number);
```

Use for exercises or flows with a "first attempt, second attempt" contract. Do not use object creation count as a proxy for ID/region when that data is already available.

## 9. Scope, `try-with-resources`, and Threads: Common Pitfalls

### 9.1. Closing the scope is mandatory

`MockedConstruction` is a scoped mock; leaving the scope open too long can intercept unrelated constructor calls on the same thread, causing other tests to receive unexpected mocks.

**Right:**

```java
try (MockedConstruction<LegacyInvoiceClient> construction =
        mockConstruction(LegacyInvoiceClient.class)) {

    // new calls inside the block can be intercepted.
    InvoiceService sut = new InvoiceService();
    sut.issueAll(List.of(new InvoiceRequest("VN-1", 1_000L)));
}
// Scope closes automatically even if the test throws an exception.
```

The snippet above **is not a business test expected to pass green** with the example `InvoiceService`: `issue(...)` is unstubbed, so the mock can return `null`, and `List.copyOf(responses)` rejects null elements. The snippet solely illustrates the **`try-with-resources` structure**; for functional tests, use callback stubbing as in section 4.

**Avoid:**

```java
MockedConstruction<LegacyInvoiceClient> construction =
        mockConstruction(LegacyInvoiceClient.class);

// ... many operations, close() never called, affecting other tests.
```

If you genuinely must manage scope without `try-with-resources`, guarantee `close()` in `finally`. Do not initialize a construction mock in `@BeforeAll` and forget to close it or share it across the test suite.

### 9.2. Scope is tied to the thread

Mockito's scoped construction mocking applies on **the thread that created the scope**. If the SUT uses `CompletableFuture`, an executor, or another thread to run `new LegacyInvoiceClient(...)`, do not assume the scope carries over to that thread.

Conceptual example:

```java
try (MockedConstruction<LegacyInvoiceClient> scope =
        mockConstruction(LegacyInvoiceClient.class)) {

    // If issueAll runs inside an executor on another thread,
    // constructor interception on the current thread's scope
    // does not necessarily apply to that thread.
}
```

For asynchronous flows, reviewing the design to inject an `InvoiceClientFactory` is usually easier to control and does not depend on thread-local instrumentation. Do not use `Thread.sleep` to "wait for Mockito to catch up"; the issue here is **scope**, not merely timing.

### 9.3. Mocks do not alter existing instances

Objects created **before** opening `mockConstruction` do not retroactively become mocks. Likewise, closing the scope does not immediately convert **already-created mocked objects** into real objects; it only ends interception for subsequent `new` calls.

Therefore do not use already-constructed mocks as production clients after the scope closes. They remain test doubles, and unstubbed behavior remains Mockito default values.

## 10. Construction Mocks vs. Static Mocks, Regular Mocks, and Spies

| Technique | What does it intercept? | Example | Risk |
| --- | --- | --- | --- |
| `mock(LegacyInvoiceClient.class)` | Creates an **explicit mock** for a test-managed variable | `client = mock(...)` | Does not replace `new` inside the SUT if the SUT does not receive that mock. |
| `mockConstruction(LegacyInvoiceClient.class)` | Intercepts construction of a class within scope | `new LegacyInvoiceClient(...)` in SUT | Coupled to constructor, instrumentation, and thread; easily couples to implementation. |
| `mockStatic(Foo.class)` | Mocks **static method calls** within scope | `Foo.someStaticMethod()` | Does not replace `new Foo(...)`; has its own scope and limitations. |
| `spy(new Client(...))` | Creates a Mockito spy from an existing object | `spy(client)` | Does not replace objects the SUT creates with `new`; can run real methods. |
| Injectable factory | SUT accepts `ClientFactory`, test supplies mock/fake | `factory.create(region, timeout)` | Requires design change; usually easier to test and less tied to Mockito instrumentation. |

`mockConstruction` and `mockStatic` are **two distinct capabilities**, though both require proper mock maker support. If the SUT calls `ClientFactory.global()` and then `new Client(...)`, choose the right isolation seam; do not stack multiple interception types simultaneously just to force a test to pass.

Do not mock pure code like `MoneyMath.add(...)` or value-object constructors merely because you can. If the algorithm is what needs protection, let it run for real.

## 11. Long-Term Design: Moving Constructors Behind an Injected Factory

Using construction mocking to handle legacy code within bounds is reasonable, yet new code is usually better designed by moving client creation behind a collaborator.

Simple example:

```java
package training.mockconstruction;

interface InvoiceClient {
    String issue(String invoiceId, long cents);
}

interface InvoiceClientFactory {
    InvoiceClient create(String region, int timeoutMillis);
}

final class InvoiceServiceWithFactory {
    private final InvoiceClientFactory factory;

    InvoiceServiceWithFactory(InvoiceClientFactory factory) {
        this.factory = factory;
    }

    String issueOne(InvoiceRequest request) {
        String region = request.id().startsWith("EU-") ? "EU" : "VN";
        InvoiceClient client = factory.create(region, 2_000);
        return client.issue(request.id(), request.cents());
    }
}
```

Test without constructor instrumentation:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

InvoiceClientFactory factory = mock(InvoiceClientFactory.class);
InvoiceClient client = mock(InvoiceClient.class);

when(factory.create("EU", 2_000)).thenReturn(client);
when(client.issue("EU-22", 8_000L)).thenReturn("ACK-EU-22");

InvoiceServiceWithFactory sut = new InvoiceServiceWithFactory(factory);
String actual = sut.issueOne(new InvoiceRequest("EU-22", 8_000L));

assertEquals("ACK-EU-22", actual);
verify(factory).create("EU", 2_000);
verify(client).issue("EU-22", 8_000L);
```

This is a snippet placed inside a JUnit Jupiter test, using the `InvoiceRequest` and `InvoiceServiceWithFactory` types in the same package defined above.

**Benefit:** the test focuses on the **client creation contract** (`region` and `timeout`) and then the **invoice issuance contract** (`ID`, `cents`). It needs no knowledge of which concrete class is instantiated inside the factory or the real client's constructor overloads.

A factory is not a "mandatory layer for every constructor". If an object is lightweight, pure, and created in code with data semantics (like `new InvoiceRequest(...)`), just use the real constructor. Factories pay off at complex boundaries involving I/O, resources, or implementation selection that must be controlled.

## 12. Technical Risks and Diagnostic Guide

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| `construction.constructed()` is empty | `new` occurred before the scope, on another thread, or SUT did not instantiate that exact class | Check where scope opens, thread, and actual class constructed. |
| Mock exists but `region()` getter returns `null` | Real constructor does not initialize normal state when mocked; getter is unstubbed | Read `context.arguments()` and stub getter if needed by test; do not infer real state. |
| Callback throws `ClassCastException` | Wrong index or argument type read; confused overload | Inspect `constructor().getParameterTypes()` and `arguments()` structure. |
| `IndexOutOfBoundsException` at `arguments().get(1)` | SUT selected the one-parameter constructor | Branch on `constructor()` before reading arguments. |
| Test using `getCount()` fails after refactoring | Object creation order changed while behavior stayed right | Stub by business arguments or migrate to an injectable factory. |
| `MockitoException` when creating construction mock | Mock maker/runtime does not support interception; missing instrumentation | Check Mockito version, JDK, Byte Buddy/mock maker, and agent configuration. |
| Dynamic agent warning or newer JDK issues | Runtime restricts dynamic attach; mock maker needs instrumentation | Use Mockito agent configuration matching runtime and project conventions; do not suppress warnings blindly. |
| Mock still affects unexpected parts of tests | Scope unclosed or wraps too much code | Use `try-with-resources` around one clear behavior. |
| Could not intercept `new` in async task | Construction scope is thread-local | Inject factory/mock collaborator across threads; synchronize test properly. |
| `PotentialStubbingProblem` or unmatched stub | Callback stubbed wrong instance, wrong arguments, or strictness mismatch | Inspect `context.arguments()`, actual calls, and matchers; do not use `any()` carelessly. |
| Mock created but `issue` returns `null` | Callback did not stub the required method | Stub deliberately inside `MockInitializer`; assert real SUT outputs. |
| Test passes when real constructor would throw exception | Construction mocking skips real constructor logic and validation | Test the real constructor separately; do not use mock construction to verify class invariants. |
| Test breaks easily when changing `new` to a factory | Test coupled to a concrete class being constructed internally | Keep tests on outputs and needed interactions; refactor to a more durable seam when appropriate. |

### Notes on Mockito, JDK, and the inline mock maker

Construction mocking requires a **mock maker supporting constructor instrumentation**. In modern Mockito releases, the inline mock maker is typically used; on older releases or `SUBCLASS` setups, `mockConstruction` may not work. On certain newer JDKs, dynamic agent attach triggers warnings or restrictions, and projects may need to configure Mockito as a Java agent at test startup.

Do not conclude a `mockConstruction` setup failure is a business bug in `InvoiceService`. It may stem from Mockito/Byte Buddy versions, Java modules, JVM, or test runner configuration. In real environments, use project-verified versions and agent configuration, then run tests on the target JDK.

Since this lesson is in content authoring, code snippets illustrate APIs and intent; specific test/build execution belongs to the project's own verification workflow.

## 13. Practice: From Reading Context to Verifying Behavior

### Exercise A — Distinguishing two overloads

Use `LegacyInvoiceClient` from section 3. Inside one `mockConstruction` scope, construct:

```java
new LegacyInvoiceClient("VN");
new LegacyInvoiceClient("EU", 1_500);
```

Record `context.constructor().getParameterTypes()` and `context.arguments()` each time. Predict:

- First creation: one parameter `String.class`, arguments `["VN"]`.
- Second creation: two parameters `String.class` and `int.class`, arguments `["EU", 1500]`.

Then assert `construction.constructed().size() == 2`. Do not make HTTP calls or try to test the real constructor through the mock scope.

### Exercise B — Stub by region, not by order

Write a callback returning `"OK-VN"` if the region argument equals `"VN"` and `"OK-EU"` if it equals `"EU"`. Reverse the request list order in `issueAll`. The test must remain valid when responses tie to region rather than `getCount()`.

**Passing criterion:** do not use a global variable assuming "first call is always VN" when that is not part of the contract.

### Exercise C — Verifying exact amounts passed

Configure the `issue(anyString(), anyLong())` mock to return a verifiable result. Call the SUT with amounts `12_000L` and `50_000L`. Retrieve `constructed().get(0)` and `get(1)` and verify the **exact ID and cent amount**. Temporarily break the service to pass the wrong amount to confirm the test catches it.

### Exercise D — Null handling and `List.copyOf`

Write a callback snapshotting `context.arguments()` into a new list. If the constructor can accept `null`, explain why `List.copyOf(context.arguments())` is unsuitable and why construction mocking does not guarantee the real constructor's validation executes.

### Exercise E — Scope and threads

Write a description (without needing to execute async tasks) of when `new LegacyInvoiceClient(...)` occurs before the scope, inside the scope on the right thread, and inside an executor on another thread. Indicate which case falls under construction interception. Explain why an injected factory is better suited for asynchronous flows.

### Exercise F — Refactoring to a factory

Change `InvoiceService` to receive `InvoiceClientFactory` via its constructor. Write a test using `@Mock InvoiceClientFactory`, `@Mock InvoiceClient`, and create the **real SUT**. Stub the factory by region, then verify `client.issue` with concrete arguments. Compare against `mockConstruction` in terms of catching business bugs and resilience to refactoring.

### Self-assessment questions

1. Where does `context.arguments()` get its data—is it from real fields already assigned by the constructor?
2. Why is `context.constructor()` helpful when a class has overloads with the same parameter count?
3. Does `context.getCount()` track creation sequence or business IDs?
4. Does `constructed()` return SUT instances or the list of created mocks?
5. Why must the scope be closed inside `try-with-resources`?
6. If an object is instantiated with `new` on another thread, does the current scope necessarily apply?
7. Why can't constructor mocking test validation code inside the real constructor?
8. When should construction mocking be replaced by an injected interface/factory?

## 14. Checklist for Responsible `MockedConstruction` Usage

- [ ] I accurately identify the **real SUT** and the collaborator class created with `new`.
- [ ] I only use construction mocking when dependencies cannot easily be injected or when dealing with legacy code.
- [ ] I keep scopes **short** and close them with `try-with-resources`.
- [ ] I understand the callback runs separately for each construction and new mock.
- [ ] I use `context.arguments()` to read constructor data, checking types and `null` when needed.
- [ ] I use `context.constructor()` to identify overloads by real signature.
- [ ] I use `context.getCount()` for diagnostics/creation sequence, never mistaking it for a business ID.
- [ ] I use `construction.constructed()` to inspect/verify the mocks created in the scope.
- [ ] I remember that the **real constructor is not verified** merely because the SUT created mocked instances.
- [ ] I stub methods on each mock intentionally, without assuming getters reflect real constructor fields.
- [ ] I do not rely on interception on other threads without corresponding guarantees.
- [ ] I do not assert creation counts or overload signatures unless they belong to the contract.
- [ ] I assert SUT outcomes and only `verify` important business arguments/interactions.
- [ ] I consider factory/constructor injection to remove the need for interception when the code can be improved.
- [ ] I distinguish mock maker/JDK/agent errors from business logic bugs in the code.

**Conclusion:** `Mockito.mockConstruction` lets you replace instances created with `new` inside a test scope. `MockedConstruction.Context.arguments()` provides **constructor arguments**, `constructor()` provides the **overload/signature**, `getCount()` provides the **creation sequence**, and the callback receives `mock` to **configure responses per instance**. `constructed()` helps inspect/verify created mocks. Use these capabilities to isolate a hard-to-change dependency creation point, while keeping assertions on SUT behavior and avoiding locking tests to construction details when unnecessary.
