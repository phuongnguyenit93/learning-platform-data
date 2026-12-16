# Building Stateful Answers and Isolating Them Between Tests

## 1. When a Fixed Response Is Not Enough to Test

In basic Java unit tests, Mockito is commonly used to return a deterministic value for a dependency:

~~~java
when(catalog.fetch("BOOK-01"))
        .thenReturn(new CatalogItem(
                "BOOK-01", new BigDecimal("120.00")));
~~~

This works well when the dependency's result **does not change** during a test scenario. However, there are situations where the response must depend on **call count, arguments, or prior state**:

- The first lookup fails transiently; the second succeeds.
- Two failures followed by success on the third call to test retry limits.
- A counter simulating read counts, incrementing by one each turn.
- A data-read port holding small in-memory state and returning responses based on current data.
- The test must capture argument values at the exact moment the mock is called, before the SUT continues processing.

Mockito has the **`Answer<T>`** interface to define dynamic behavior when a method on a mock is invoked. Basic form:

~~~java
when(mock.method(arguments))
        .thenAnswer(invocation -> {
            // Read arguments, update state, and decide response.
            return calculatedValue;
        });
~~~

Each time a call **matching the stubbing** occurs, the `Answer` executes. If the `Answer` holds a counter or dataset, it can produce different responses over time. However, **this state must be isolated between tests**, otherwise results can depend on execution order or a previous test.

This lesson belongs to the **Custom Answers** chapter of the **ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING** module. The module practices test doubles and Mockito to isolate dependencies in Java unit tests—from stubbing and matchers to `verify` and `ArgumentCaptor`—while distinguishing mocks, stubs, fakes, and spies. This lesson focuses on using stateful `Answer`s that are **minimal, readable, reproducible, and resilient to refactoring**.

After this lesson, you will be able to:

1. Explain when to use `thenAnswer` instead of consecutive `thenReturn` or `thenThrow`.
2. Create an `Answer<T>` with a counter, responding by call turn or by arguments.
3. Read data from `InvocationOnMock` with the right types and update state only when calls match.
4. Write JUnit Jupiter tests for a real retry service using a stateful `Answer`.
5. Keep `Answer` state independent per test, including when using `MockitoExtension`.
6. Use `doAnswer` for `void` methods and create data snapshots at the time the mock is called.
7. Identify risks of storing shared `Answer` instances, misusing `reset`, or sharing state across threads.

## 2. How Answer Works

The `org.mockito.stubbing.Answer<T>` interface has the method:

~~~java
public interface Answer<T> {
    T answer(InvocationOnMock invocation) throws Throwable;
}
~~~

When a call on a mock matches a stubbing with `thenAnswer`, Mockito invokes `answer(...)`. `InvocationOnMock` provides information about **the ongoing call**, especially its arguments:

~~~java
when(catalog.fetch(anyString()))
        .thenAnswer(invocation -> {
            String sku = invocation.getArgument(0, String.class);
            return new CatalogItem(
                    sku, new BigDecimal("120.00"));
        });
~~~

Here, the `Answer` does not need to know every SKU ahead of time. It reads the passed SKU and constructs a `CatalogItem` with the matching code.

### 2.1. Distinguishing SUT Calls from Stubbing Declaration Time

~~~mermaid
sequenceDiagram
    participant Test as JUnit test
    participant Mock as Mockito mock
    participant Ans as Stateful Answer
    participant SUT as CatalogService

    Test->>Mock: when(fetch("BOOK-01")).thenAnswer(answer)
    Note over Test,Mock: Only registers stubbing rule
    Test->>SUT: loadWithRetry("BOOK-01", 3)
    SUT->>Mock: fetch("BOOK-01") call 1
    Mock->>Ans: answer(invocation)
    Ans-->>SUT: Throw transient error
    SUT->>Mock: fetch("BOOK-01") call 2
    Mock->>Ans: answer(invocation)
    Ans-->>SUT: Return CatalogItem
    SUT-->>Test: Return result
    Test->>Test: assertEquals and verify
~~~

With standard mocks, registering `thenAnswer` **does not run the SUT** and does not consume the first turn of an `Answer` counter. The counter changes only when matching calls actually enter `answer(...)`.

Do not apply this rule mechanically to a `spy`: `when(spy.realMethod())` can execute the real method during stubbing itself. With spies, the `doAnswer(...).when(spy).method(...)` API family is usually more suitable when you need to avoid running real code during setup.

### 2.2. What State May an Answer Hold?

Common kinds of state:

| State | Usage | What to watch out for |
| --- | --- | --- |
| `int callCount` | Which call number the mock is receiving | Not automatically safe when shared across threads |
| `Queue<Outcome>` | Consumes scheduled responses | Must define clear behavior once queue empties |
| `Map<String, Item>` | Responds based on SKU | An in-memory fake may be easier to understand |
| `List<RequestSnapshot>` | Records payloads at call time | Needs real snapshots, not just mutable references |
| `AtomicInteger` | Counts calls across threads | Only protects the counter variable, not all related state |

**An Answer's state belongs to the Answer object**, not automatically to "each test method." If an `Answer` instance is reused across multiple tests, its counter and memory can be reused as well.

## 3. Comparing thenReturn, thenThrow, thenAnswer, and doAnswer

Choose the simplest API that accurately describes the scenario.

| What do you need to do? | Appropriate API | Example |
| --- | --- | --- |
| Same value for every matching call | `thenReturn(value)` | Fixed price of a SKU |
| First call A, next call B | `thenReturn(A, B)` | Two prebuilt data snapshots |
| Transient error then success | `thenThrow(E).thenReturn(A)` | Simple retry with two responses |
| Compute value from arguments | `thenAnswer(inv -> ...)` | Product code in returned data |
| Maintain counter and respond by state | `thenAnswer(statefulAnswer)` | Fail `n` times before succeeding |
| Custom effect for a `void` method | `doAnswer(answer).when(mock).method(...)` | Record snapshots of each outgoing request |
| Avoid running real method when stubbing a spy | `doAnswer(...).when(spy).method(...)` | Simulate instead of hitting real I/O |

Consecutive `thenReturn` example:

~~~java
when(catalog.fetch("BOOK-01"))
        .thenReturn(firstItem, updatedItem);
~~~

Mockito returns `firstItem` on the first matching call, `updatedItem` on the second, and keeps returning the final response on subsequent calls. If only a short known sequence is needed, **there is no need** to build a dedicated `Answer` class.

Example with a stateful `thenAnswer`:

~~~java
AtomicInteger calls = new AtomicInteger();

when(catalog.fetch("BOOK-01"))
        .thenAnswer(invocation -> {
            int attempt = calls.incrementAndGet();
            if (attempt <= 2) {
                throw new TemporaryCatalogException(
                        "Transient failure #" + attempt);
            }
            return expectedItem;
        });
~~~

This expresses the rule "fail twice, then succeed" using state. It is especially useful when the failure count is a **test configuration parameter**, or the test needs to inspect the total call count.

Do not use an `Answer` just to do what `thenReturn(value)` can express in one line. Every added state variable requires considering lifecycle, mutability, and thread safety.

## 4. Running Example: Catalog Lookup Service with Retry

We will build a service that reads products from an external catalog system. If the catalog experiences a transient error, the service retries within a `maxAttempts` budget. Each failure is logged to an audit port so the attempt number can be verified. On success, it returns the data immediately; when the budget runs out, it propagates the final exception.

### 4.1. Business Rules

1. SKU must be a non-blank string and `maxAttempts` must be greater than 0.
2. Each call to `CatalogGateway.fetch(sku)` may return a `CatalogItem` or throw `TemporaryCatalogException`.
3. On a transient error, record `FailureAudit.recordFailure(sku, attempt)`.
4. If attempts remain, call `fetch(sku)` again.
5. On success, return `CatalogItem` and **stop immediately**.
6. When attempts run out and it still fails, throw the last transient exception.
7. Other errors outside the retry policy propagate immediately.

~~~mermaid
flowchart TD
    A["CatalogService.loadWithRetry"] --> B{"Valid SKU and maxAttempts?"}
    B -- "No" --> C["IllegalArgumentException"]
    B -- "Yes" --> D["CatalogGateway.fetch(sku)"]
    D --> E{"Outcome"}
    E -- "CatalogItem" --> F["Return result, stop"]
    E -- "TemporaryCatalogException" --> G["FailureAudit.recordFailure"]
    G --> H{"Attempts remaining?"}
    H -- "Yes" --> D
    H -- "No" --> I["Throw final error"]
    E -- "Other error" --> J["Propagate error immediately"]
~~~

We mock `CatalogGateway` and `FailureAudit` to avoid calling real HTTP/DB/audit logs. **`CatalogService` is the SUT**, so it is instantiated via constructor and runs real logic. Retrying on a **read-only** lookup is a convenient example; for payments or write operations, retries also require idempotency and clear side-effect contracts.

### 4.2. Java Code for the SUT

Save to `src/main/java/com/example/catalog/CatalogService.java`:

~~~java
package com.example.catalog;

import java.math.BigDecimal;
import java.util.Objects;

public final class CatalogService {
    private final CatalogGateway gateway;
    private final FailureAudit audit;

    public CatalogService(CatalogGateway gateway, FailureAudit audit) {
        this.gateway = Objects.requireNonNull(gateway);
        this.audit = Objects.requireNonNull(audit);
    }

    public CatalogItem loadWithRetry(String sku, int maxAttempts) {
        if (sku == null || sku.isBlank() || maxAttempts <= 0) {
            throw new IllegalArgumentException(
                    "SKU and retry budget must be valid");
        }

        for (int attempt = 1; attempt <= maxAttempts; attempt++) {
            try {
                return Objects.requireNonNull(
                        gateway.fetch(sku),
                        "Catalog item must not be null");
            } catch (TemporaryCatalogException ex) {
                audit.recordFailure(sku, attempt);

                if (attempt == maxAttempts) {
                    throw ex;
                }
            }
        }

        // Unreachable when maxAttempts > 0.
        throw new AssertionError("Unreachable retry state");
    }
}

record CatalogItem(String sku, BigDecimal unitPrice) {}

interface CatalogGateway {
    CatalogItem fetch(String sku);
}

interface FailureAudit {
    void recordFailure(String sku, int attempt);
}

final class TemporaryCatalogException extends RuntimeException {
    TemporaryCatalogException(String message) {
        super(message);
    }
}
~~~

The service does not handle errors from `audit.recordFailure`; if the audit throws an exception as well, that error escapes. This is a simple choice for the lesson, not a default production policy. A real application must decide whether an audit failure should interrupt retries.

**About `maxAttempts`:** a value of `3` means at most **three calls**, including the first attempt—not three additional retries. Thus, if the third attempt succeeds, it returns immediately; if all three fail transiently, audit records three failures and the service throws the last error.

## 5. Creating a Stateful Answer as a Dedicated Class

We need an `Answer<CatalogItem>` that simulates the initial transient failures and then returns a configured product. Each `CountingCatalogAnswer` object holds:

- `failuresBeforeSuccess`: how many initial calls must throw an error.
- `result`: product returned after recovery.
- `calls`: number of calls that actually entered `answer(...)`.
- `seenSkus`: SKUs observed during those calls.

~~~java
package com.example.catalog;

import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

import org.mockito.invocation.InvocationOnMock;
import org.mockito.stubbing.Answer;

final class CountingCatalogAnswer implements Answer<CatalogItem> {
    private final int failuresBeforeSuccess;
    private final CatalogItem result;
    private final List<String> seenSkus = new ArrayList<>();
    private int calls;

    CountingCatalogAnswer(
            int failuresBeforeSuccess, CatalogItem result) {
        if (failuresBeforeSuccess < 0) {
            throw new IllegalArgumentException(
                    "failuresBeforeSuccess cannot be negative");
        }
        this.failuresBeforeSuccess = failuresBeforeSuccess;
        this.result = Objects.requireNonNull(result);
    }

    @Override
    public CatalogItem answer(InvocationOnMock invocation) {
        String sku = invocation.getArgument(0, String.class);

        calls++;
        seenSkus.add(sku);

        if (calls <= failuresBeforeSuccess) {
            throw new TemporaryCatalogException(
                    "Transient failure on attempt " + calls);
        }

        return result;
    }

    int calls() {
        return calls;
    }

    List<String> seenSkus() {
        return List.copyOf(seenSkus);
    }
}
~~~

**Important to understand:** `calls` is not a global Mockito variable. It is a field on a single **instance** of `CountingCatalogAnswer`. Every new instance starts at `calls = 0`.

When configured:

~~~java
CountingCatalogAnswer answer =
        new CountingCatalogAnswer(2, expectedItem);

when(gateway.fetch("BOOK-01")).thenAnswer(answer);
~~~

the behavior across matching calls is:

| Call to `answer(...)` | `calls` after increment | Response |
| --- | ---: | --- |
| 1 | 1 | Throws `TemporaryCatalogException` |
| 2 | 2 | Throws `TemporaryCatalogException` |
| 3 | 3 | Returns `expectedItem` |
| 4 onward | 4, 5, ... | Keeps returning `expectedItem` |

Unlike `thenReturn(A, B)`, this style does not require pre-declaring every element. It applies a deterministic rule based on call count.

### 5.1. Why Use Typed `getArgument`?

~~~java
String sku = invocation.getArgument(0, String.class);
~~~

Index `0` is **the first parameter** of `CatalogGateway.fetch(String)`. The `sku` variable is appended to `seenSkus` so tests can inspect the calls. Retrieving data with an explicit type makes `Answer` code clearer than manual casts.

If a method has multiple parameters, read the right position and right type:

~~~java
// Example for audit.recordFailure(String, int)
String key = invocation.getArgument(0, String.class);
int attempt = invocation.getArgument(1, Integer.class);
~~~

The `int` value is boxed by Java into `Integer` when passed through call arguments.

There is **no need** to use `InvocationOnMock` to read every piece of metadata like method name or `getMock()` if the test only needs arguments and a counter. A short `Answer` focused on a single rule is usually easier to maintain.

### 5.2. Prevent Tests from Mutating the Observation History

In `CountingCatalogAnswer`:

~~~java
List<String> seenSkus() {
    return List.copyOf(seenSkus);
}
~~~

`List.copyOf` returns a list that cannot be modified through its API. Because the elements here are immutable `String`s, tests cannot accidentally modify the SKU history held by the `Answer`.

If `seenSkus` held **mutable** objects, `List.copyOf` would only copy the list structure, not deep-copy each object. When you need a history of properties at **call time**, create immutable snapshots right inside `answer(...)` instead of storing mere references.

## 6. Complete Test: Stubbing with `thenAnswer` and Verifying Retries

For Gradle using Groovy DSL, example JUnit Jupiter and Mockito configuration:

~~~groovy
plugins {
    id 'java'
}

repositories {
    mavenCentral()
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

dependencies {
    testImplementation platform('org.junit:junit-bom:5.11.4')
    testImplementation 'org.junit.jupiter:junit-jupiter'
    testImplementation 'org.mockito:mockito-junit-jupiter:5.15.2'
    testRuntimeOnly 'org.junit.platform:junit-platform-launcher'
}

tasks.named('test', Test) {
    useJUnitPlatform()
}
~~~

The versions here are a fixed set of examples and do not imply the latest releases. File layout:

~~~text
src/
├── main/java/com/example/catalog/CatalogService.java
└── test/java/com/example/catalog/CatalogServiceTest.java
~~~

So that both Java files compile in the example, place `CountingCatalogAnswer` as a **second package-private class** inside `CatalogServiceTest.java`, after the closing brace of `CatalogServiceTest`; do not create extra files outside the layout above.

### 6.1. Complete JUnit 5 Code

Save to `src/test/java/com/example/catalog/CatalogServiceTest.java`:

~~~java
package com.example.catalog;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.ArgumentMatchers.anyInt;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.doAnswer;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.invocation.InvocationOnMock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.mockito.stubbing.Answer;

@ExtendWith(MockitoExtension.class)
class CatalogServiceTest {
    @Mock CatalogGateway gateway;
    @Mock FailureAudit audit;

    private CatalogService service;

    @BeforeEach
    void setUp() {
        service = new CatalogService(gateway, audit);
    }

    private CatalogItem item() {
        return new CatalogItem(
                "BOOK-01", new BigDecimal("120.00"));
    }

    @Test
    void recoversAfterTwoFailuresWithinRetryBudget() {
        CountingCatalogAnswer answer =
                new CountingCatalogAnswer(2, item());

        when(gateway.fetch("BOOK-01")).thenAnswer(answer);

        CatalogItem actual =
                service.loadWithRetry("BOOK-01", 3);

        assertEquals(item(), actual);
        assertEquals(3, answer.calls());
        assertEquals(
                List.of("BOOK-01", "BOOK-01", "BOOK-01"),
                answer.seenSkus());

        verify(gateway, times(3)).fetch("BOOK-01");
        verify(audit).recordFailure("BOOK-01", 1);
        verify(audit).recordFailure("BOOK-01", 2);
    }

    @Test
    void propagatesLastFailureWhenBudgetRunsOut() {
        // Create a fresh Answer directly in this test.
        CountingCatalogAnswer answer =
                new CountingCatalogAnswer(5, item());

        when(gateway.fetch("BOOK-01")).thenAnswer(answer);

        TemporaryCatalogException error = assertThrows(
                TemporaryCatalogException.class,
                () -> service.loadWithRetry("BOOK-01", 2));

        assertEquals(
                "Transient failure on attempt 2",
                error.getMessage());
        assertEquals(2, answer.calls());

        verify(gateway, times(2)).fetch("BOOK-01");
        verify(audit, times(2))
                .recordFailure(eq("BOOK-01"), anyInt());
    }

    @Test
    void freshAnswerStartsAtFirstCallInAnotherTest() {
        CountingCatalogAnswer answer =
                new CountingCatalogAnswer(0, item());

        when(gateway.fetch("BOOK-01")).thenAnswer(answer);

        CatalogItem actual =
                service.loadWithRetry("BOOK-01", 3);

        assertEquals(item(), actual);
        assertEquals(1, answer.calls());
        assertEquals(List.of("BOOK-01"), answer.seenSkus());

        verify(gateway).fetch("BOOK-01");
        verifyNoInteractions(audit);
    }

    @Test
    void doAnswerCapturesAuditValuesAtInvocationTime() {
        List<AuditEvent> observed = new ArrayList<>();

        doAnswer(invocation -> {
            String sku = invocation.getArgument(0, String.class);
            int attempt = invocation.getArgument(1, Integer.class);
            observed.add(new AuditEvent(sku, attempt));
            return null; // recordFailure(...) is void.
        }).when(audit).recordFailure(eq("BOOK-01"), anyInt());

        CountingCatalogAnswer answer =
                new CountingCatalogAnswer(2, item());

        when(gateway.fetch("BOOK-01")).thenAnswer(answer);

        assertEquals(
                item(),
                service.loadWithRetry("BOOK-01", 3));

        assertEquals(
                List.of(
                        new AuditEvent("BOOK-01", 1),
                        new AuditEvent("BOOK-01", 2)),
                observed);
    }

    @Test
    void invalidRequestSkipsEveryDependency() {
        assertThrows(
                IllegalArgumentException.class,
                () -> service.loadWithRetry("  ", 3));

        verifyNoInteractions(gateway, audit);
    }
}

record AuditEvent(String sku, int attempt) {}

final class CountingCatalogAnswer implements Answer<CatalogItem> {
    private final int failuresBeforeSuccess;
    private final CatalogItem result;
    private final List<String> seenSkus = new ArrayList<>();
    private int calls;

    CountingCatalogAnswer(
            int failuresBeforeSuccess, CatalogItem result) {
        if (failuresBeforeSuccess < 0) {
            throw new IllegalArgumentException(
                    "failuresBeforeSuccess cannot be negative");
        }
        this.failuresBeforeSuccess = failuresBeforeSuccess;
        this.result = Objects.requireNonNull(result);
    }

    @Override
    public CatalogItem answer(InvocationOnMock invocation) {
        String sku = invocation.getArgument(0, String.class);

        calls++;
        seenSkus.add(sku);

        if (calls <= failuresBeforeSuccess) {
            throw new TemporaryCatalogException(
                    "Transient failure on attempt " + calls);
        }

        return result;
    }

    int calls() {
        return calls;
    }

    List<String> seenSkus() {
        return List.copyOf(seenSkus);
    }
}
~~~

The tests are written **independently**, without relying on method execution order. `CountingCatalogAnswer` is instantiated with `new` **inside each test**, and `MockitoExtension` provides separate mocks for each test execution under JUnit's default lifecycle.

### 6.2. Analyzing the Test That Succeeds After Two Failures

When `failuresBeforeSuccess = 2`:

| Step | Component | Result |
| --- | --- | --- |
| 1 | SUT calls gateway for the 1st time | `Answer` increments `calls` to 1 and throws transient error |
| 2 | SUT calls audit | Logs `recordFailure("BOOK-01", 1)` |
| 3 | SUT calls gateway for the 2nd time | `calls = 2`, throws error again |
| 4 | SUT calls audit | Logs `recordFailure("BOOK-01", 2)` |
| 5 | SUT calls gateway for the 3rd time | `calls = 3`, returns `CatalogItem` |
| 6 | SUT finishes | Returns result; does not call gateway a fourth time |

The test uses three kinds of checks with distinct purposes:

~~~java
assertEquals(item(), actual);                  // Business output.
assertEquals(3, answer.calls());              // Answer state.
verify(gateway, times(3)).fetch("BOOK-01");    // Interaction history.
~~~

`answer.calls()` observes the state of the custom `Answer`; `verify(times(3))` verifies how many times the mock received matching calls. In a simple production unit test, **both are usually not needed** if they merely confirm the same fact. In this lesson we keep both to illustrate the difference between state held by a test double and interaction history managed by Mockito.

### 6.3. Analyzing the Exhausted Retry-Budget Test

With `new CountingCatalogAnswer(5, item())` yet `maxAttempts = 2`, the Answer is configured to fail on the first **five** calls; however, the SUT is allowed only **two** attempts. Therefore:

- Call 1 throws and logs to audit.
- Call 2 throws and logs to audit.
- The service propagates the exception from attempt 2 outward.
- `Answer` records only `calls = 2` and does not run the remaining three turns on its own.

**Do not assume an Answer drives the SUT to keep calling.** It only responds when the mock is invoked; the retry count is decided by the real code inside the SUT.

## 7. Isolating State Between Tests

This is the most critical requirement when using stateful Answers. A proper unit test must run independently regardless of which method executes first and regardless of whether the IDE/Gradle reorders tests.

### 7.1. Safe Approach: Create a New Answer Inside Each Test Method

~~~java
@Test
void firstScenario() {
    CountingCatalogAnswer answer =
            new CountingCatalogAnswer(1, item());

    when(gateway.fetch("BOOK-01")).thenAnswer(answer);

    // Call SUT, assert result, and verify.
}
~~~

Another test creates its own `new CountingCatalogAnswer(...)`, so all of its `calls` and `seenSkus` start fresh. This is the most readable approach when the stateful Answer setup is short and serves a single scenario.

### 7.2. Another Safe Approach: Construct a New Answer in `@BeforeEach`

When multiple tests genuinely share the same Answer **structure**, you can initialize a **new** instance in `@BeforeEach`:

~~~java
private CountingCatalogAnswer answer;

@BeforeEach
void setUp() {
    service = new CatalogService(gateway, audit);
    answer = new CountingCatalogAnswer(1, item());
}
~~~

`@BeforeEach` runs before **every test method execution**, including each invocation of a parameterized test. Thus each test receives a fresh counter.

However, avoid automatically stubbing every scenario in `@BeforeEach`:

~~~java
// Do not apply to every test when some branches never call the gateway.
when(gateway.fetch("BOOK-01")).thenAnswer(answer);
~~~

If a validation test rejects input before calling the gateway, this stub goes unused. With `MockitoExtension` and strict stubbing, Mockito can report `UnnecessaryStubbingException`. Create fixtures/Answers in setup when needed, but **declare stubbing in the tests that actually use it**.

### 7.3. Counterexample: A Shared `static` Answer

~~~java
// COUNTEREXAMPLE: do not run this pattern in independent tests.
private static final CountingCatalogAnswer SHARED =
        new CountingCatalogAnswer(
                1,
                new CatalogItem(
                        "BOOK-01", new BigDecimal("120.00")));

@Test
void scenarioA() {
    when(gateway.fetch("BOOK-01")).thenAnswer(SHARED);
    // First call on SHARED fails; subsequent call succeeds.
}

@Test
void scenarioB() {
    when(gateway.fetch("BOOK-01")).thenAnswer(SHARED);
    // Unknown how many calls scenarioA already consumed from SHARED.
}
~~~

Even though `MockitoExtension` creates **fresh mocks** for each test, both mocks are wired to **the exact same `SHARED` object**. The Answer's `calls` counter remains shared. Test B may succeed immediately instead of failing on its first call, depending on which test ran first.

If JUnit runs in parallel, this situation also risks race conditions. Do not solve this by forcing tests into a fixed execution order; **isolate state per test**.

### 7.4. MockitoExtension Does Not Reset Arbitrary Test-Created Objects

`MockitoExtension` manages mocks and Mockito resources aligned with the test lifecycle. It **does not automatically reset fields inside an ordinary Java Answer** stored in a static singleton, a shared registry, or an object shared by tests.

Even if you call `Mockito.reset(mock)`, that resets stubbing configurations and the mock's interaction history—it **does not mutate internal state inside an already created Answer object**. If the same `Answer` is reused afterward, the old counter persists unless you create a new instance or explicitly reset that object itself.

`clearInvocations(mock)` only clears the mock's interaction history; it is not a mechanism to clean up all Answer state. Nor does it substitute for designing independent tests.

**Rule:** create fresh mocks and Answers for each scenario; do not use `reset` as a default workaround to erase effects from an earlier test.

## 8. JUnit Lifecycle and Scope of Stateful Answers

JUnit Jupiter defaults to `@TestInstance(PER_METHOD)`: each test method runs on a new test class instance. However, do not rely on this to justify a `static` Answer or state shared outside the test class.

If using:

~~~java
@TestInstance(TestInstance.Lifecycle.PER_CLASS)
class SharedInstanceExample {
    private int counter;
}
~~~

the test class instance may be reused across multiple test methods; the `counter` field **does not reset to 0 automatically** between tests. If that field holds a stateful Answer, state can leak unless re-created in `@BeforeEach`.

| Where the Answer is placed | Isolation level | Recommendation |
| --- | --- | --- |
| Local variable inside `@Test` | Clearest: one scenario owns one instance | **Preferred** |
| Field assigned `new Answer(...)` in `@BeforeEach` | Fresh for every test execution | Reasonable if multiple tests share common structure |
| Field initialized once with `PER_CLASS` | Risk of sharing across multiple tests | Avoid if state mutates |
| `static final Answer` with internal counter | Shared across tests, classes, sometimes threads | **Do not use** |
| Singleton Answer from shared helper/cache | Depends on helper/cache lifetime | Safe only when truly free of mutable state |

When writing `@ParameterizedTest`, each parameter set is a separate execution. Create the Answer inside the test method body or `@BeforeEach` so the counter restarts for every dataset. Do not use `calls` from one dataset as a hidden input to the next dataset.

## 9. `doAnswer` for `void` Methods and Observing at Call Time

`thenAnswer` works for methods with return values. For `void` methods, use the API family:

~~~java
doAnswer(invocation -> {
    // Read arguments, record snapshot, or control errors.
    return null;
}).when(mock).voidMethod(arguments);
~~~

In `doAnswerCapturesAuditValuesAtInvocationTime`, the mock `FailureAudit.recordFailure` receives the SKU and retry attempt number. `doAnswer` reads both at the moment the mock is called and creates a new `AuditEvent`:

~~~java
List<AuditEvent> observed = new ArrayList<>();

doAnswer(invocation -> {
    String sku = invocation.getArgument(0, String.class);
    int attempt = invocation.getArgument(1, Integer.class);

    observed.add(new AuditEvent(sku, attempt));
    return null;
}).when(audit).recordFailure(eq("BOOK-01"), anyInt());
~~~

Here `AuditEvent` is a record containing only `String` and `int`, so the snapshot holds stable contents. `return null` is the Mockito callback's return value for a `void` method, not a business result returned by the audit.

### 9.1. Why Storing a Reference Is Not Necessarily a Snapshot

If a `doAnswer` merely puts a mutable DTO into a `List`:

~~~java
doAnswer(invocation -> {
    observedObjects.add(invocation.getArgument(0));
    return null;
}).when(publisher).publish(any());
~~~

the list stores **references**, not necessarily the state at call time. If the SUT mutates that DTO later, reading the list afterward may show the new state across all elements. To inspect history, construct an immutable snapshot DTO **inside the callback**.

This also applies to `ArgumentCaptor`: a captor collects arguments from interactions, without automatically deep-copying mutable data. Choosing among `doAnswer`, `ArgumentCaptor`, and a fake should start from the question: "At what point in time does the test need to know the data?"

### 9.2. Do Not Mix Matchers with Raw Values in the Same Call

The syntax:

~~~java
doAnswer(invocation -> null)
        .when(audit)
        .recordFailure(eq("BOOK-01"), anyInt());
~~~

is valid because both parameters of the call are expressed with matchers. Writing `recordFailure("BOOK-01", anyInt())` in a call containing a matcher violates the rule and can throw `InvalidUseOfMatchersException`.

With `when(gateway.fetch("BOOK-01")).thenAnswer(answer)`, there are no matchers, so the fixed value `"BOOK-01"` is valid.

## 10. Stateful Answers and Argument Matchers

Matchers decide **which calls enter the Answer**. If you only stub:

~~~java
when(gateway.fetch("BOOK-01")).thenAnswer(answer);
~~~

then a call `gateway.fetch("PEN-02")` does not match that rule. The `Answer` will not run for `PEN-02`, and the counter inside `answer` will not increment for that call.

If you want to apply the same Answer to every non-null SKU:

~~~java
when(gateway.fetch(anyString())).thenAnswer(answer);
~~~

`anyString()` matches non-null `String` arguments. Different SKUs will **share the same Answer's counter**:

~~~text
fetch("BOOK-01") -> calls = 1, throws error
fetch("PEN-02")  -> calls = 2, throws error
fetch("BOOK-01") -> calls = 3, returns data
~~~

This can violate business semantics if you actually want a **separate counter per SKU**. When needed, you can keep a `Map<String, Integer>` inside the Answer:

~~~java
Map<String, Integer> callsBySku = new HashMap<>();

when(gateway.fetch(anyString()))
        .thenAnswer(invocation -> {
            String sku = invocation.getArgument(0, String.class);

            int count = callsBySku.merge(sku, 1, Integer::sum);

            if (count == 1) {
                throw new TemporaryCatalogException(
                        "First request for " + sku);
            }

            return new CatalogItem(
                    sku, new BigDecimal("120.00"));
        });
~~~

In this snippet, `callsBySku` must be created **fresh for each test**, not as a static map. Each SKU has independent call counts. At the same time, the returned data is built using the actual SKU, avoiding accidentally returning a `CatalogItem` with a different SKU.

**Note:** `anyString()` does not match `null`. If you want to include null, choose an appropriate matcher like `any()` or `nullable(String.class)`, though it is best to determine upfront whether null is valid under the contract. In this lesson's `CatalogService`, null is invalid input, so tests should verify the SUT rejects it before touching the gateway.

## 11. When Is a Stateful Fake Better Than an Answer?

Having state does not force using a Mockito `Answer`. A plain Java **fake** is sometimes easier to understand:

~~~java
final class InMemoryCatalogGateway implements CatalogGateway {
    private final Map<String, CatalogItem> items = new HashMap<>();

    void put(CatalogItem item) {
        items.put(item.sku(), item);
    }

    @Override
    public CatalogItem fetch(String sku) {
        return items.get(sku);
    }
}
~~~

With the fake above, tests can place data in the map and inspect read results against in-memory state. It does not need Mockito to compute responses. However, to simulate transient errors by call count, you would still have to add an error mechanism to the fake or use an Answer.

| Test goal | Usually appropriate tool |
| --- | --- |
| A single fixed response | `thenReturn` |
| Two or three predetermined responses | Chained `thenReturn` / `thenThrow` |
| Failure by call count or dynamic data from arguments | `thenAnswer` with local state |
| Readable/writable in-memory store | Fake class with private collection |
| Capture input snapshot when a `void` method is called | `doAnswer` |
| Inspect object passed after execution | `ArgumentCaptor` |
| Verify interaction order across multiple ports | `InOrder` when ordering is part of the contract |

Choose **the simplest option that still expresses the business rule**. If an Answer begins accumulating multiple maps, queues, timers, and special branches, you may be building a complex fake inside a hard-to-read lambda. At that point, switching to a clearly named fake may be better.

### 11.1. How Does a Stateful Spy Differ from a Mock?

`spy(realObject)` retains the ability to run the object's real methods, even when you do not intend it to. If configured as:

~~~java
when(spyGateway.fetch("BOOK-01")).thenAnswer(answer);
~~~

the real `fetch` method on the spy **can execute during stubbing**. With external dependencies like HTTP/DB, that is a dangerous side effect.

When you need to stub a spy without running the real method during setup, use:

~~~java
doAnswer(answer)
        .when(spyGateway)
        .fetch("BOOK-01");
~~~

In the retry lesson, prefer mocking a normal `CatalogGateway`. There is no need to spy on a real client just to produce transient errors.

## 12. Thread Safety and State-Sharing Risks Under Parallel Execution

The `CountingCatalogAnswer` class in the example uses:

~~~java
private int calls;
private final List<String> seenSkus = new ArrayList<>();
~~~

This design is **suitable for synchronous tests** where a single thread calls the gateway. It is **not automatically safe for multiple threads**. If multiple threads enter `answer(...)` concurrently:

- `calls++` increments can lose updates.
- `ArrayList` can be mutated concurrently in an unsafe way.
- Call ordering can become non-deterministic without synchronization points.

If a test must simulate concurrent calls, you can use `AtomicInteger` for the counter and concurrency-safe collections; however, **an `AtomicInteger` does not automatically make multi-variable state rules atomic**.

Example of a minimal counter-only Answer:

~~~java
AtomicInteger calls = new AtomicInteger();

when(gateway.fetch("BOOK-01"))
        .thenAnswer(invocation -> {
            int number = calls.incrementAndGet();
            return new CatalogItem(
                    "BOOK-01", BigDecimal.valueOf(number));
        });
~~~

`incrementAndGet()` is atomic for the counter variable. Yet which thread receives 1, 2, or 3 depends on scheduling. If business logic requires deterministic ordering, design proper schedulers, synchronization, or barriers.

For asynchronous tests, do not use arbitrary `Thread.sleep` calls to wait for `verify`. Have clear completion signals such as a future, completion stage, latch, or test-controlled executor. Do not turn a sequential unit test into an unstable concurrency test merely because an Answer can hold state.

## 13. Common Errors and Fixes

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| Test B passes alone but fails when running the whole class | A `static`/shared `Answer` was mutated by Test A | Create a fresh Answer per test or in `@BeforeEach` |
| Mock is freshly created, but Answer call count does not return to 0 | Old Answer object was reused | Re-instantiate the Answer, not just reset the mock |
| `clearInvocations` does not reset Answer counter to 0 | It clears mock history, not Java fields inside the Answer | Do not use that API as a state-reset mechanism |
| `UnnecessaryStubbingException` | Stubbed in setup, yet some tests do not call gateway | Move stubbing into the tests that actually need it |
| Stub does not trigger, counter stays at 0 | Actual call does not match arguments or SUT uses another mock | Check `when`/matchers and constructor injection |
| Answer increments counter unexpectedly | Additional matching calls occurred in scenario | Check retry contract; do not patch Answer to hide bugs |
| `anyString()` causes SKUs to share one counter | One Answer instance applies across multiple SKUs | Use a per-SKU map or separate stubs if that is the contract |
| `InvalidUseOfMatchersException` | Mixed matcher with raw argument | Use `eq` for fixed arguments |
| `NullPointerException` when reading DTO | SUT or mock returned null outside contract | Define data and validation, do not rely on mock defaults |
| `when(spy.method())` runs real code during setup | Spy executes real method while evaluating expression | Use `doAnswer(...).when(spy)` when appropriate |
| `doAnswer` stores mutable reference, history data is wrong | Did not capture snapshot at callback time | Create immutable DTO inside callback |
| Test passes/fails intermittently under parallel runs | Answer uses shared unsynchronized `int`/`ArrayList` | Isolate per test, synchronize as needed, control concurrency |
| Test only asserts `answer.calls()` | Testing the test double instead of SUT behavior | Assert public outputs, use `verify` when call count is part of contract |

### 13.1. Do Not Rely on Test Execution Order

Two independent tests mean:

- Running Test A alone produces the same result as running the whole class.
- Reordering A and B does not change the outcome.
- Rerunning tests in the IDE or Gradle does not require "cleaning counters" from the previous run.
- Running a parameterized test with different datasets does not inherit old state.

Do not add `@TestMethodOrder` just so Test B receives state left behind by Test A. That turns unit tests into order-dependent scripts and makes failures hard to reproduce.

### 13.2. Do Not Overuse `lenient` or `reset`

If a stub is unused, inspect the branches and remove unnecessary stubs; do not turn on `lenient()` indiscriminately. If an Answer leaks state, recreate the Answer instead of using `Mockito.reset` to mask an unclear fixture structure.

`MockitoExtension` and strict stubbing help catch certain setup issues; they **do not replace designing independent test data**.

## 14. Designing Tests Resilient to Refactoring

A custom `Answer` can see every call and every argument. Knowing a lot does not mean a test should assert **every internal detail** of the SUT.

For example, in `recoversAfterTwoFailuresWithinRetryBudget`, the most important checks are:

~~~java
assertEquals(expectedItem, service.loadWithRetry("BOOK-01", 3));
verify(gateway, times(3)).fetch("BOOK-01");
~~~

If the retry rule specifies recording exact failure attempt numbers, adding audit verifications for attempts 1 and 2 makes sense. If the system only needs to return the right product and limit reads to three attempts, asserting every entry into the `Answer` and every helper branch can become redundant checking.

A thought experiment before adding `verify`:

> If the implementation changes while preserving the output, retry limit, and external effects, should this test continue to pass?

If the answer is **yes**, do not bind the test to helper sequences or counts that are not part of the contract.

### 14.1. Do Not Use Answer to Simulate the Entire SUT

If you write:

~~~java
when(service.loadWithRetry("BOOK-01", 3))
        .thenAnswer(invocation -> expectedItem);
~~~

on a **mock of `CatalogService` itself**, the test will not execute real retry logic. It only verifies that Mockito returns the declared data. Mock **`CatalogGateway`**, not the class under test.

### 14.2. Test Doubles Do Not Replace Integration Tests

Tests with stateful Answers prove the SUT reacts properly to a simulated situation. They do not prove that the real HTTP client throws the right exception, the database responds properly, the real audit writes data, or production retries are idempotent. Additional integration/contract tests are needed at those boundaries.

## 15. Practice Exercises

### Exercise 1 — Returning Incrementing Values

Use `AtomicInteger` and `thenAnswer` to mock `CounterGateway.next()` returning 1, 2, 3 sequentially. Write a test calling it three times and asserting the results. Then create a fresh Answer in another test to prove the counter restarts at 1.

### Exercise 2 — One Failure Then Success

Create `CountingCatalogAnswer(1, item)`, use `when(gateway.fetch("BOOK-01")).thenAnswer(answer)`, call `loadWithRetry("BOOK-01", 2)`, and verify the result, `calls = 2`, and that audit logged the failure on attempt 1.

### Exercise 3 — Exhausting Attempts Before Recovery

Set `failuresBeforeSuccess = 4`, `maxAttempts = 3`. Predict the final exception, `answer.calls()`, and audit count. Explain why the Answer does not run a fourth attempt on its own.

### Exercise 4 — Exposing a Shared-Answer Bug

Deliberately place `CountingCatalogAnswer` in a static field and use it in two tests. Observe the difference between running individually and running the whole class. Fix it by placing the Answer inside each test method or reinitializing it in `@BeforeEach`.

### Exercise 5 — Two SKUs, Two Counters

Use `when(gateway.fetch(anyString())).thenAnswer(...)` with `Map<String,Integer>`. Have both `BOOK-01` and `PEN-02` fail on the first call for each SKU, then succeed from the second call onward for each SKU. Assert separate counters; avoid using a static map.

### Exercise 6 — `doAnswer` and Audit Data

Stub `FailureAudit.recordFailure` with `doAnswer`, creating an `AuditEvent` list at call time. Use the two-failures-then-success scenario and assert events `(BOOK-01, 1)` and `(BOOK-01, 2)`.

### Exercise 7 — When to Use `thenReturn` Instead of `Answer`?

Rewrite a scenario with exactly two fixed responses using chained `thenReturn(first, second)`. Compare with an Answer class holding a counter. Choose the version with less code that still expresses the contract accurately.

### Exercise 8 — Replacing an Answer with an In-Memory Fake

Create `InMemoryCatalogGateway` with `put(item)` and `fetch(sku)`. Test the service when data is always available. Explain why a fake fits per-SKU state while an Answer fits turn-based error simulation.

### Exercise 9 — Concurrency Analysis

Suppose multiple threads call `answer(...)` concurrently. Point out the risks with `calls++` and `ArrayList`. Propose appropriate synchronization, and explain why merely replacing `int` with `AtomicInteger` does not guarantee all coordinated state is correct.

## 16. Lesson Completion Checklist

- [ ] Understand that `Answer<T>` executes when a mock call matches the stubbing.
- [ ] Know how to use `thenAnswer(invocation -> ...)` and read arguments via `getArgument(...)`.
- [ ] Distinguish `thenReturn`, `thenThrow`, `thenAnswer`, and `doAnswer`.
- [ ] Created an Answer with `calls`, `failuresBeforeSuccess`, and argument history.
- [ ] Ran the real SUT with mocks at the `CatalogGateway` boundary.
- [ ] Know that each Answer is freshly created per test and why `static` is dangerous.
- [ ] Understand that `MockitoExtension` does not automatically reset mutable fields in shared test Answers.
- [ ] Do not rely on `Mockito.reset`, `clearInvocations`, or test order to hide state leaks.
- [ ] Know how to use `doAnswer` for `void` methods and capture data at invocation time.
- [ ] Know that matchers decide which calls consume the Answer's state.
- [ ] Understand that synchronous tests using `int`/`ArrayList` are not automatically safe under parallel execution.
- [ ] Verify only call counts and interactions that genuinely belong to the business contract.
- [ ] Know when to choose an in-memory fake over a complex custom Answer.

**Key takeaway:** Stateful `Answer`s allow mocks to respond flexibly based on call turn or arguments, but **state must belong to a specific test scenario**. Create a fresh Answer for each test, run the real SUT, assert business outcomes, and verify just enough interactions. A clever test double has no value if it makes tests interdependent or brittle against valid refactorings.