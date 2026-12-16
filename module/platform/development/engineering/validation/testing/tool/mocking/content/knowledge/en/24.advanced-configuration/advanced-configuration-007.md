# InvocationListener and Selective Diagnostics

## 1. When Do You Need to Observe Mock Calls Instead of Only Verifying?

A Java unit test for a quoting service might fail with:

~~~text
Wanted but not invoked:
priceGateway.priceFor("BOOK-1");
~~~

Or data returned from a mock differs from expectations, causing the service to stop before logging. For a small test, checking `when`, `verify`, and the stack trace is usually enough to find the bug. When a mock has many call paths, multiple sequential stubs, or an internal test library wants to **record selective signals while calls happen**, Mockito provides `org.mockito.listeners.InvocationListener`.

An `InvocationListener` is attached to a **specific mock** and receives reports when methods on that mock are invoked. The report provides a description of the invocation, return value information, exception details, and stub location if available. Thus, you can build a diagnostic recorder that **only observes important method names, return outcomes, or error types**, rather than printing entire payloads.

Conceptual example:

~~~java
PriceGateway gateway = mock(
        PriceGateway.class,
        withSettings().invocationListeners(myListener));
~~~

When the real SUT calls `gateway.priceFor("BOOK-1")`, Mockito notifies the listener, which can record a safe event such as:

~~~text
method=priceFor outcome=RETURNED
~~~

If the stub throws an exception:

~~~text
method=priceFor outcome=THREW errorType=PriceLookupException
~~~

**Do not treat listeners as business assertions.** They are an auxiliary observation channel: tests must still assert results/exceptions and `verify` only contract-level interactions.

This lesson belongs to the **Advanced Configuration** chapter of the **ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING** module. The module practices using test doubles and Mockito to isolate dependencies in Java unit tests, from stubbing and argument matchers to verify and ArgumentCaptor; distinguishing mocks, stubs, fakes, and spies; and testing interactions just enough to avoid tests that break easily during refactoring. The focus of this lesson is **InvocationListener and selective diagnostics**.

After this lesson, you can:

1. Register a listener via `Mockito.withSettings().invocationListeners(...)`.
2. Read `MethodInvocationReport` and `DescribedInvocation` accurately.
3. Log only permitted metadata, without automatically outputting arguments, tokens, or personal data.
4. Distinguish listeners from `verify`, `ArgumentCaptor`, `Answer`, and `MockingDetails`.
5. Organize snapshots **after stubbing, before Act, and before verification** to avoid over-depending on how Mockito emits events.
6. Use listeners to assist diagnostics on success paths, stub-thrown errors, and cases where the SUT itself throws **after the mock returns**.
7. Manage thread safety, processing overhead, and listener lifecycle in parallel test execution.
8. Pick a simpler tool when you only need to know whether a call occurred.

## 2. Core APIs Related to InvocationListener

Mockito provides the following components:

| Component | Package / API | Responsibility |
| --- | --- | --- |
| `InvocationListener` | `org.mockito.listeners.InvocationListener` | Receives notifications about invocations on mocks with the listener attached |
| `MethodInvocationReport` | `org.mockito.listeners.MethodInvocationReport` | Report describing the call, outcome, or exception |
| `DescribedInvocation` | `org.mockito.invocation.DescribedInvocation` | Human-readable call description and source code location |
| `Invocation` | `org.mockito.invocation.Invocation` | Richer interface providing `getMethod()`, arguments, sequence |
| `MockSettings` | `org.mockito.MockSettings` | Registers listeners for a mock at creation time |
| `Mockito.withSettings()` | `org.mockito.Mockito.withSettings()` | Creates mock configuration |
| `Mockito.mock(...)` | `org.mockito.Mockito.mock(Class, MockSettings)` | Creates a mock with the corresponding listeners |

Core signature:

~~~java
public interface InvocationListener {
    void reportInvocation(MethodInvocationReport report);
}
~~~

Registration:

~~~java
PriceGateway gateway = Mockito.mock(
        PriceGateway.class,
        Mockito.withSettings()
                .name("price-gateway")
                .invocationListeners(listener));
~~~

`name("price-gateway")` helps identify the mock in Mockito diagnostics. It is optional, is not a Spring bean name, and does not make the listener global.

Official API sources:

- [Mockito 5 — InvocationListener Javadoc](https://javadoc.io/doc/org.mockito/mockito-core/5.15.2/org.mockito.listeners.InvocationListener.html).
- [Mockito 5 — MethodInvocationReport Javadoc](https://javadoc.io/doc/org.mockito/mockito-core/5.15.2/org.mockito.listeners.MethodInvocationReport.html).
- [Mockito 5 — MockSettings Javadoc](https://javadoc.io/doc/org.mockito/mockito-core/5.15.2/org.mockito.MockSettings.html).
- [Mockito 5 — DescribedInvocation Javadoc](https://javadoc.io/doc/org.mockito/mockito-core/5.15.2/org.mockito.invocation.DescribedInvocation.html).

Examples target Mockito 5 with Java 17. Method names and API semantics were checked against the Javadoc; if your project uses a different version, read the Javadoc for your pinned dependency instead of guessing from code screenshots.

### 2.1. Listener Scope

A listener is registered in `MockSettings` **for a single mock**:

~~~java
PriceGateway withTrace = mock(
        PriceGateway.class,
        withSettings().invocationListeners(listener));

AuditPort withoutTrace = mock(AuditPort.class);
~~~

This listener does not automatically observe `AuditPort`, does not see private/internal methods inside the SUT, and does not replace a production tracing system.

A single listener can be passed to multiple mocks if intentional, but then you must clearly manage event sources and concurrency. Within one unit test, you usually only need a **local listener on the hard-to-diagnose mock**.

### 2.2. When the Listener Is Called

Mockito runs mock/stub logic to produce a response and reports the result through the listener. A listener is not a "before hook" for modifying inputs right before the SUT calls the method.

Events record **calls to the mock**, not:

- Private methods of the SUT.
- Real HTTP requests or database commits.
- Any call on an object not created by Mockito without an attached listener.
- All framework operations in the application.

Remember that a listener receives **invocation notifications**, not a complete transaction log of the system.

## 3. What Information Does MethodInvocationReport Contain?

The `MethodInvocationReport` API provides:

~~~java
DescribedInvocation invocation = report.getInvocation();

Object value = report.getReturnedValue();

Throwable error = report.getThrowable();

boolean failed = report.threwException();

String stubLocation = report.getLocationOfStubbing();
~~~

Meaning:

| Method | Content | Pitfall |
| --- | --- | --- |
| `getInvocation()` | Descriptive information about an invocation | Declared type is `DescribedInvocation`, does not expose `getMethod()` directly |
| `getReturnedValue()` | Value returned by the mock, may be `null` | `null` can be a valid return or a default answer |
| `getThrowable()` | Throwable associated with the call, may be `null` | Do not log full messages/stack traces when they contain sensitive data |
| `threwException()` | Whether a throwable arose from the reported invocation | Does not indicate whether an error came from the SUT afterward |
| `getLocationOfStubbing()` | Information on where the stub was declared | Do not treat format/sentinel values as stable assertion contracts |

### 3.1. Do Not Confuse DescribedInvocation with Invocation

`report.getInvocation()` has **declared type** `DescribedInvocation`. That interface provides `toString()` and `getLocation()`, and **does not** directly declare `getMethod()`.

Thus the following does not compile:

~~~java
// WRONG: getInvocation() is declared to return DescribedInvocation.
String name = report.getInvocation().getMethod().getName();
~~~

To access methods supporting `getMethod()`, check the subtype:

~~~java
if (report.getInvocation() instanceof Invocation call) {
    String name = call.getMethod().getName();
}
~~~

`Invocation` here is `org.mockito.invocation.Invocation`, not `InvocationOnMock` used inside `doAnswer`. The two interfaces serve different purposes and should not be swapped interchangeably.

For a listener merely displaying a description, `report.getInvocation().toString()` is also available, **though it may contain argument values**. Do not automatically forward that string to centralized logs.

### 3.2. Returning null Is Not Always an Error

Suppose a dependency has:

~~~java
String lookup(String code);
~~~

When Mockito returns `null`, it could be:

- An intentional `thenReturn(null)` stub.
- The mock's default answer because the method was unstubbed.
- A valid value per the dependency's contract.

`getReturnedValue() == null` **cannot distinguish those three reasons**. If the SUT later throws `IllegalStateException` due to the missing result, the listener may still record the mock call as **RETURNED**, not **THREW**.

**Success of a mock call is not synonymous with business success.**

### 3.3. Stub Location Is Not a Business Testing API

`getLocationOfStubbing()` helps readers debugging where a response was configured. However, do not write:

~~~java
assertEquals("QuoteServiceTest.java:42",
        report.getLocationOfStubbing());
~~~

Changing a line of code, IDE, or Mockito version will fail the test even when logic is unchanged. Use this info for **selective diagnostics**, not hardcoded facts in assertions.

## 4. Designing Minimal Diagnostic Data

A listener could print the entire invocation:

~~~java
System.out.println(report.getInvocation());
~~~

Yet method names, `toString()` output, arguments, and return values can contain:

- Emails, phone numbers, customer IDs.
- Access tokens, cookies, API keys.
- Order payloads, payment details.
- Personal file paths or internal structures.
- Real values used in tests from poorly anonymized production data.

Therefore, **collect as little as possible**. For this lesson's goal, only collect:

- Method name present in an **allowlist**.
- Whether the mock returned normally or threw a throwable.
- The throwable **type** name, omitting `getMessage()`.
- No arguments, return values, stack traces, object references, or personal info.

An immutable record:

~~~java
record TraceEvent(
        String method,
        Outcome outcome,
        String errorType) {}

enum Outcome {
    RETURNED,
    THREW
}
~~~

Examples of valid events:

~~~text
TraceEvent("priceFor", RETURNED, "")
TraceEvent("priceFor", THREW, "PriceLookupException")
~~~

Logged data should be minimized to diagnostic needs. **Do not call `toString()` on arbitrary input objects unless you are certain PII and secrets are handled.**

### 4.1. Why Filter by Allowlist?

If there are multiple methods:

~~~java
interface ProviderGateway {
    PriceResponse priceFor(String sku);
    AuthToken refreshToken(String secret);
    CustomerProfile customerProfile(String customerId);
}
~~~

the listener may care only about `priceFor`. Do not pass every invocation through a filter and scrub secrets afterward: it is safer to **select the method first**, and for selected methods still record only safe metadata.

### 4.2. Do Not Retain Raw Throwables in Long-Lived Events

A `Throwable` carries a message, stack trace, nested causes, and sometimes sensitive data. If diagnostics only need the error category, store `getClass().getSimpleName()` and drop the Throwable reference. Do not keep exception objects and stack traces in a `static List` across multiple tests.

## 5. Writing SelectiveInvocationRecorder for Java 17

Create a test helper class implementing `InvocationListener`. This example deliberately **records no arguments**, does not print to console, and excludes exception messages from events:

~~~java
package com.example.quotes;

import java.util.List;
import java.util.concurrent.CopyOnWriteArrayList;

import org.mockito.invocation.Invocation;
import org.mockito.listeners.InvocationListener;
import org.mockito.listeners.MethodInvocationReport;

enum Outcome {
    RETURNED,
    THREW
}

record TraceEvent(
        String method,
        Outcome outcome,
        String errorType) {}

final class SelectiveInvocationRecorder
        implements InvocationListener {

    private final CopyOnWriteArrayList<TraceEvent> events =
            new CopyOnWriteArrayList<>();

    @Override
    public void reportInvocation(
            MethodInvocationReport report) {

        if (!(report.getInvocation() instanceof Invocation call)) {
            return;
        }

        // Allowlist: only observe the priceFor method.
        String method = call.getMethod().getName();
        if (!"priceFor".equals(method)) {
            return;
        }

        if (report.threwException()) {
            Throwable error = report.getThrowable();

            String type = error == null
                    ? "UnknownThrowable"
                    : error.getClass().getSimpleName();

            events.add(new TraceEvent(
                    method, Outcome.THREW, type));
        } else {
            events.add(new TraceEvent(
                    method, Outcome.RETURNED, ""));
        }
    }

    List<TraceEvent> snapshot() {
        return List.copyOf(events);
    }
}
~~~

Notes:

- `reportInvocation(...)` is called by Mockito's mechanism when the mock emits notifications.
- The listener **does not call back into the mock**, does not stub further, and does not verify inside the callback.
- `report.getInvocation() instanceof Invocation` allows calling `getMethod()` when the runtime object has the matching subtype.
- There is no reading of argument data or returned objects.
- `CopyOnWriteArrayList` supports appending events across threads without an unprotected shared `ArrayList`.
- `snapshot()` returns a copy of the current list, preventing tests from mutating recorder state directly.

`CopyOnWriteArrayList` is appropriate for **small event counts**, such as a few price lookups per test. It incurs copy cost on writes; if there are hundreds of thousands of invocations, cap event counts or pick an appropriate queue structure.

### 5.1. Why Should a Recorder Not Throw Exceptions?

The `InvocationListener` Javadoc warns that exceptions thrown by a listener can be wrapped in `MockitoException`. Listeners are designed to **observe**, not to disrupt the SUT's execution path.

Avoid:

~~~java
@Override
public void reportInvocation(MethodInvocationReport report) {
    throw new IllegalStateException("debug failed");
}
~~~

If you want a test to fail on an invalid interaction, use **normal assertions/verification** in the appropriate spot. Listeners are not a substitute tool to "intervene" in mock behavior.

### 5.2. Do Not Perform I/O or Heavy Work Inside a Listener

Avoid:

~~~java
@Override
public void reportInvocation(MethodInvocationReport report) {
    httpClient.sendDiagnostic(...);  // Do not do this.
    database.insertTrace(...);       // Do not do this.
}
~~~

A listener runs as part of handling a mock invocation. I/O can slow tests, alter side-effect ordering, trigger reentrant calls, throw exceptions, or cause deadlocks. A small, fast, tightly scoped recorder is much safer to use.

## 6. Configuring a Mock with withSettings().invocationListeners(...)

When you need to attach a listener, the explicit approach is creating the mock with `MockSettings`:

~~~java
SelectiveInvocationRecorder recorder =
        new SelectiveInvocationRecorder();

PriceGateway prices = mock(
        PriceGateway.class,
        withSettings()
                .name("pricing-port")
                .invocationListeners(recorder));
~~~

Required static imports:

~~~java
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.withSettings;
~~~

You still stub/verify normally:

~~~java
when(prices.priceFor("BOOK-1"))
        .thenReturn(new BigDecimal("50.00"));
~~~

`invocationListeners` accepts **one or more listeners**:

~~~java
PriceGateway prices = mock(
        PriceGateway.class,
        withSettings().invocationListeners(
                recorderA, recorderB));
~~~

With multiple listeners, every registered listener can be notified. Do not rely on callback ordering across listeners to express business logic; they should only observe.

### 6.1. Do Not Confuse with Mockito.framework().addListener(...)

Some listeners belong to the framework-level listener system, such as hooks for mock creation or stubbing checks. To observe invocations on **one specific mock** as in this lesson, the direct, purpose-built API is:

~~~java
withSettings().invocationListeners(recorder)
~~~

Do not replace it with `Mockito.framework().addListener(...)` imagining it automatically attaches an `InvocationListener` to every mock. Listener mechanisms have different scopes and supported types; check the Javadoc for the exact interface.

### 6.2. Creating Mocks via @Mock or mock(..., settings)?

`@ExtendWith(MockitoExtension.class)` and `@Mock` are very convenient for ordinary mocks. However, when passing a **fresh recorder instance created per test**, the explicit approach is:

~~~java
@BeforeEach
void setUp() {
    recorder = new SelectiveInvocationRecorder();

    prices = mock(
            PriceGateway.class,
            withSettings()
                    .name("pricing-port")
                    .invocationListeners(recorder));
}
~~~

You can still leave collaborators **that do not need listeners** as `@Mock` fields. Not every dependency in a test needs instrumentation.

## 7. Distinguishing InvocationListener from Other Tools

| Tool | Answers the question | When to choose |
| --- | --- | --- |
| `verify(prices).priceFor("BOOK-1")` | Did the matching call happen the expected number of times? | Checking interaction contracts |
| `ArgumentCaptor<T>` | Which arguments did the SUT pass into the mock? | Inspecting business payloads built by the SUT |
| `doAnswer` / `thenAnswer` | Does the mock need dynamic responses or callbacks? | Controlling stub behavior |
| `InvocationListener` | What metadata occurred as the invocation was processed? | Selective observation/diagnostics at call time |
| `mockingDetails(mock).getInvocations()` | What is currently in this mock's invocation history? | Investigating **after** execution |
| `mockingDetails(mock).printInvocations()` | Want a human-readable report for debugging? | Temporary investigation, do not assert output strings |
| `withSettings().verboseLogging()` | Want console logs of every invocation? | Short-term debugging; do not leave on by default |
| `STRICT_STUBS` | Are there unused or mismatched stubs? | Preferred default test-suite policy |

**Do not add a listener just to count a call.** `verify(mock, times(1)).method(...)` is shorter and needs less configuration.

### 7.1. Listeners Do Not Replace verify

An event recording:

~~~text
TraceEvent("priceFor", RETURNED, "")
~~~

does not prove:

- Which SKU was used.
- Whether the unit price was accurate.
- Whether the quote was calculated properly.
- Whether audit was asked to record the right data.
- Whether the real production gateway actually responds.

The test should still include:

~~~java
assertEquals(expected, actual);
verify(audit).record(expected);
~~~

and only `verify(prices).priceFor("BOOK-1")` when the exact SKU sent to the gateway is a contract worth protecting.

### 7.2. Captors Are Not Listeners

`ArgumentCaptor` captures arguments during verification:

~~~java
ArgumentCaptor<Quote> captor =
        ArgumentCaptor.forClass(Quote.class);

verify(audit).record(captor.capture());
Quote recorded = captor.getValue();
~~~

Captors are ideal for asserting data. Listeners should not retain sensitive arguments in place of a captor. Also, a captor holds **references**, not automatic state snapshots of mutable objects over time.

### 7.3. Answers Control Behavior; Listeners Only Observe

~~~java
when(prices.priceFor("BOOK-1"))
        .thenAnswer(invocation -> {
            return new BigDecimal("50.00");
        });
~~~

An `Answer` can compute a result or throw an error. `InvocationListener` reads a **report of the outcome** of an invocation; it has no `return` value to replace the `BigDecimal` returned by the gateway.

## 8. Running Example: QuoteService and Price Gateway

We build a quoting service for a SKU:

1. Input is valid when `sku` is non-null/non-blank and `quantity > 0`.
2. Call `PriceGateway.priceFor(sku)` to obtain the unit price.
3. If the gateway throws `PriceLookupException`, propagate the exception and do not record audit.
4. If the gateway returns `null` or a non-positive price, throw `IllegalStateException` and do not record audit.
5. If valid, create an immutable `Quote` with the total amount.
6. Call `QuoteAudit.record(quote)` once, then return `Quote`.

These are the rules of the **real SUT**. In tests, `PriceGateway` and `QuoteAudit` are Mockito mocks; the listener attaches only to `PriceGateway` to observe the **price lookup path**.

~~~mermaid
flowchart TD
    A["QuoteService.quote(sku, quantity)"] --> B{"Valid input?"}
    B -- "No" --> C["IllegalArgumentException"]
    B -- "Yes" --> D["PriceGateway.priceFor"]
    D --> E{"Mock throws exception?"}
    E -- "Yes" --> F["Propagate PriceLookupException"]
    E -- "No" --> G{"Price null / non-positive?"}
    G -- "Yes" --> H["IllegalStateException"]
    G -- "No" --> I["Compute Quote"]
    I --> J["QuoteAudit.record"]
    J --> K["Return Quote"]
    D -. "listener notification" .-> L["SelectiveInvocationRecorder"]
    L --> M["Metadata only: method, outcome, error type"]
~~~

Point to distinguish: branch `G → H` is an **exception thrown by the SUT after the mock already returned normally**. Therefore, the listener may record `Outcome.RETURNED` while `service.quote(...)` ultimately throws `IllegalStateException`. That is an important diagnostic insight.

## 9. Java 17 Production Code

Create `src/main/java/com/example/quotes/QuoteService.java`:

~~~java
package com.example.quotes;

import java.math.BigDecimal;
import java.util.Objects;

public final class QuoteService {
    private final PriceGateway prices;
    private final QuoteAudit audit;

    public QuoteService(
            PriceGateway prices,
            QuoteAudit audit) {
        this.prices = Objects.requireNonNull(prices);
        this.audit = Objects.requireNonNull(audit);
    }

    public Quote quote(String sku, int quantity) {
        if (sku == null || sku.isBlank()
                || quantity <= 0) {
            throw new IllegalArgumentException(
                    "Invalid quote request");
        }

        BigDecimal unitPrice = prices.priceFor(sku);

        if (unitPrice == null || unitPrice.signum() <= 0) {
            throw new IllegalStateException(
                    "Price must be positive");
        }

        BigDecimal total = unitPrice.multiply(
                BigDecimal.valueOf(quantity));

        Quote quote = new Quote(
                sku, quantity, unitPrice, total);

        audit.record(quote);
        return quote;
    }
}

record Quote(
        String sku,
        int quantity,
        BigDecimal unitPrice,
        BigDecimal total) {}

interface PriceGateway {
    BigDecimal priceFor(String sku);
}

interface QuoteAudit {
    void record(Quote quote);
}

final class PriceLookupException extends RuntimeException {
    PriceLookupException(String message) {
        super(message);
    }
}
~~~

Having one public class and package-private top-level types in the same file keeps the example self-contained in Java 17. In larger projects, split them into separate files within the same package.

`QuoteService` has no idea the listener exists. That is good design: the SUT depends solely on **collaborator contracts**, while instrumentation belongs to **test setup**.

## 10. Gradle and JUnit 5

Example `build.gradle` in Groovy DSL:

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

Versions are **pinned for illustration**, not claimed as the latest releases. If your project uses a Spring Boot BOM or another dependency management setup, follow the centrally managed compatible version set.

Example structure:

~~~text
src/
├── main/java/com/example/quotes/
│   └── QuoteService.java
└── test/java/com/example/quotes/
    └── QuoteServiceTest.java
~~~

Run:

~~~powershell
# Windows PowerShell
.\gradlew.bat test --tests "com.example.quotes.QuoteServiceTest"
~~~

~~~bash
# Linux / macOS
./gradlew test --tests 'com.example.quotes.QuoteServiceTest'
~~~

`SelectiveInvocationRecorder` from Section 5 is placed inside the **same test file** in Section 11, so no third helper file is needed. No HTTP, database, or external pricing service is required.

## 11. Complete JUnit Jupiter and Mockito Test Suite

Create `src/test/java/com/example/quotes/QuoteServiceTest.java`. The code below includes both the test class and `Outcome`, `TraceEvent`, and `SelectiveInvocationRecorder` so learners only need two Java files in the project.

~~~java
package com.example.quotes;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertSame;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.doThrow;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;
import static org.mockito.Mockito.withSettings;

import java.math.BigDecimal;
import java.util.List;
import java.util.concurrent.CopyOnWriteArrayList;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.invocation.Invocation;
import org.mockito.junit.jupiter.MockitoExtension;
import org.mockito.listeners.InvocationListener;
import org.mockito.listeners.MethodInvocationReport;

@ExtendWith(MockitoExtension.class)
class QuoteServiceTest {
    @Mock
    QuoteAudit audit;

    private PriceGateway prices;
    private SelectiveInvocationRecorder recorder;
    private QuoteService service;

    @BeforeEach
    void setUp() {
        recorder = new SelectiveInvocationRecorder();

        prices = mock(
                PriceGateway.class,
                withSettings()
                        .name("pricing-port")
                        .invocationListeners(recorder));

        service = new QuoteService(prices, audit);
    }

    private List<TraceEvent> eventsSince(int baseline) {
        List<TraceEvent> snapshot = recorder.snapshot();
        return snapshot.subList(baseline, snapshot.size());
    }

    @Test
    void normalPriceCallProducesReturnedEvent() {
        when(prices.priceFor("BOOK-1"))
                .thenReturn(new BigDecimal("50.00"));

        // Capture baseline after Arrange, before Act.
        int baseline = recorder.snapshot().size();

        Quote actual = service.quote("BOOK-1", 2);

        Quote expected = new Quote(
                "BOOK-1", 2,
                new BigDecimal("50.00"),
                new BigDecimal("100.00"));

        assertEquals(expected, actual);

        // Read events before calling Mockito.verify.
        assertEquals(
                List.of(new TraceEvent(
                        "priceFor", Outcome.RETURNED, "")),
                eventsSince(baseline));

        verify(prices).priceFor("BOOK-1");
        verify(audit).record(expected);
    }

    @Test
    void stubExceptionAppearsAsThrewEvent() {
        PriceLookupException failure =
                new PriceLookupException("Provider unavailable");

        when(prices.priceFor("BOOK-1"))
                .thenThrow(failure);

        int baseline = recorder.snapshot().size();

        PriceLookupException actual = assertThrows(
                PriceLookupException.class,
                () -> service.quote("BOOK-1", 2));

        assertSame(failure, actual);

        assertEquals(
                List.of(new TraceEvent(
                        "priceFor",
                        Outcome.THREW,
                        "PriceLookupException")),
                eventsSince(baseline));

        verifyNoInteractions(audit);
    }

    @Test
    void validationStopsBeforeMockInvocation() {
        int baseline = recorder.snapshot().size();

        assertThrows(
                IllegalArgumentException.class,
                () -> service.quote(" ", 2));

        assertEquals(List.of(), eventsSince(baseline));
        verifyNoInteractions(prices, audit);
    }

    @Test
    void mockCanReturnNullBeforeSutThrows() {
        when(prices.priceFor("BOOK-1"))
                .thenReturn(null);

        int baseline = recorder.snapshot().size();

        IllegalStateException error = assertThrows(
                IllegalStateException.class,
                () -> service.quote("BOOK-1", 2));

        assertEquals("Price must be positive",
                error.getMessage());

        // Mock returned null normally; the SUT then threw the error.
        assertEquals(
                List.of(new TraceEvent(
                        "priceFor", Outcome.RETURNED, "")),
                eventsSince(baseline));

        verifyNoInteractions(audit);
    }

    @Test
    void twoBusinessCallsProduceTwoActEvents() {
        when(prices.priceFor("BOOK-1"))
                .thenReturn(new BigDecimal("10.00"));

        int baseline = recorder.snapshot().size();

        Quote first = service.quote("BOOK-1", 2);
        Quote second = service.quote("BOOK-1", 3);

        assertEquals(
                new BigDecimal("20.00"),
                first.total());
        assertEquals(
                new BigDecimal("30.00"),
                second.total());

        TraceEvent returned = new TraceEvent(
                "priceFor", Outcome.RETURNED, "");

        assertEquals(
                List.of(returned, returned),
                eventsSince(baseline));

        verify(prices, times(2)).priceFor("BOOK-1");
        verify(audit, times(2)).record(any(Quote.class));
    }

    @Test
    void auditFailureDoesNotAlterPriceListenerOutcome() {
        when(prices.priceFor("BOOK-1"))
                .thenReturn(new BigDecimal("50.00"));

        doThrow(new IllegalStateException("Audit unavailable"))
                .when(audit)
                .record(any(Quote.class));

        int baseline = recorder.snapshot().size();

        assertThrows(
                IllegalStateException.class,
                () -> service.quote("BOOK-1", 2));

        assertEquals(
                List.of(new TraceEvent(
                        "priceFor", Outcome.RETURNED, "")),
                eventsSince(baseline));

        verify(audit).record(any(Quote.class));
    }
}

enum Outcome {
    RETURNED,
    THREW
}

record TraceEvent(
        String method,
        Outcome outcome,
        String errorType) {}

final class SelectiveInvocationRecorder
        implements InvocationListener {

    private final CopyOnWriteArrayList<TraceEvent> events =
            new CopyOnWriteArrayList<>();

    @Override
    public void reportInvocation(
            MethodInvocationReport report) {

        if (!(report.getInvocation() instanceof Invocation call)) {
            return;
        }

        String method = call.getMethod().getName();

        if (!"priceFor".equals(method)) {
            return;
        }

        if (report.threwException()) {
            Throwable error = report.getThrowable();

            String type = error == null
                    ? "UnknownThrowable"
                    : error.getClass().getSimpleName();

            events.add(new TraceEvent(
                    method, Outcome.THREW, type));
        } else {
            events.add(new TraceEvent(
                    method, Outcome.RETURNED, ""));
        }
    }

    List<TraceEvent> snapshot() {
        return List.copyOf(events);
    }
}
~~~

### 11.1. Why Not Use a Static Recorder?

`SelectiveInvocationRecorder` holds a mutable list. If a single static instance were shared across the class, two tests could see each other's events or overwrite each other when running in parallel. `@BeforeEach` in this test suite provides a fresh recorder, fresh mock, and fresh SUT per test.

### 11.2. Why Use Both @Mock and mock(...settings)?

`MockitoExtension` manages the `@Mock QuoteAudit` field. `PriceGateway` must be created with `MockSettings` because we want to attach the **recorder instance created during setup**. Mixing both styles in one class is valid; only the mock needing advanced configuration must be constructed explicitly.

More importantly, `QuoteService` remains the **real class**, not `mock(QuoteService.class)`. Therefore validation, multiplication, exception selection, and calling audit all actually execute.

### 11.3. Taking an Event Baseline After Stubbing

~~~java
when(prices.priceFor("BOOK-1"))
        .thenReturn(new BigDecimal("50.00"));

// Any activity recorded during Arrange sits before the baseline.
int baseline = recorder.snapshot().size();

Quote actual = service.quote("BOOK-1", 2);

// Inspect Act events before verify commands.
List<TraceEvent> actEvents = eventsSince(baseline);
~~~

`when(mock.method(...))` evaluates a call on the mock while setting up stubbing. Listeners can also receive notifications from activities related to setup or verification, depending on Mockito's mechanism and version.

**Do not assert the total event count across the entire test lifecycle** as if it contained only business calls. Taking a baseline after Arrange and reading before Verify isolates the exact phase to observe.

### 11.4. Do Not Use reset to Separate Phases

`Mockito.reset(prices)` wipes the mock's stubbing and invocation history, which can discard evidence and make tests hard to follow. The listener maintains its own event list; resetting the mock is not a reliable way to reset that state. Use a baseline, or create a fresh fixture per test.

## 12. Interpreting the Six Diagnostic Scenarios

### 12.1. Normal Price Return

The mock returns `50.00`, and the SUT produces a `Quote` totaling `100.00`. The recorder logs `priceFor / RETURNED`. The test must still assert `Quote` and verify audit; the event only tells you **the mock call** returned.

### 12.2. Error Thrown by the Stub Itself

Stubbing `priceFor` throws `PriceLookupException`, so the report can have `threwException() == true`. The SUT propagates the exception and does not record audit.

Do not read `Throwable.getMessage()` and store it in the trace, because messages from real adapters or fixture data can contain secrets. The exception type suffices to classify the path in this lesson.

### 12.3. Validation Stops Before Calling Dependency

When SKU is blank, the SUT throws `IllegalArgumentException` before any port call. There are zero business events in the Act window, and `verifyNoInteractions` on both mocks must pass.

This test needs no stubbing. Putting a price stub in shared setup and using `lenient()` to silence the unused stub bloats the fixture unnecessarily.

### 12.4. Mock Returns null, SUT Throws

`priceFor` returns `null` normally per Mockito, so the listener records **RETURNED**. Then `QuoteService.quote` validates the price and throws `IllegalStateException`.

| Observation point | What happened | Appropriate tool |
| --- | --- | --- |
| `PriceGateway` mock | Returned normally, null price | `InvocationListener` |
| Real `QuoteService` | Rejected price and threw | `assertThrows` |
| `QuoteAudit` mock | Not called | `verifyNoInteractions` |

This is why you cannot infer **business success** solely from the listener seeing `Outcome.RETURNED`.

### 12.5. Two Service Calls in One Scenario

`twoBusinessCallsProduceTwoActEvents` asserts two totals and two events in the Act window. The test uses `times(2)` because the call count **is the goal of this scenario**; avoid checking `times(n)` on every helper just to describe code.

### 12.6. Audit Throws After Price Succeeds

The listener is attached **only to PriceGateway**, so when `QuoteAudit.record` throws `IllegalStateException`, the trace still records the price call as **RETURNED**. The test needs `assertThrows` to observe the service error and `verify(audit)` to confirm the call path.

Do not attach listeners to every dependency just because one branch fails: existing assertions and mock verifications check it more directly.

## 13. Do Not Turn a Listener into a Hidden Assertion

Counterexample:

~~~java
@Override
public void reportInvocation(
        MethodInvocationReport report) {
    if (report.threwException()) {
        throw new AssertionError("Unexpected mock exception");
    }
}
~~~

This fails the test even when the SUT **intentionally** catches a transient exception to retry or fall back. Moreover, exceptions from a listener can be reported by Mockito as `MockitoException`, pushing the stack trace away from the actual business contract.

The right approach is letting the listener solely **observe** and writing assertions in the test:

~~~java
PriceLookupException actual = assertThrows(
        PriceLookupException.class,
        () -> service.quote("BOOK-1", 2));

assertSame(expectedFailure, actual);
verifyNoInteractions(audit);
~~~

If you want to **control** a mock to return a price or throw an error, use `thenReturn`, `thenThrow`, or `thenAnswer`; `InvocationListener` provides no `setReturnedValue` to alter results.

## 14. When Is a Listener Needed, and When Is It Not?

| Problem to solve | Preferred tool |
| --- | --- |
| Was a method called the expected number of times? | `verify`, `times`, `never` |
| Which fields were in the outgoing payload? | `ArgumentCaptor`, data assertions |
| Must reserve happen before charge? | `InOrder` |
| Does the mock need callbacks or dynamic responses? | `doAnswer` / `thenAnswer` |
| Did a mock return or throw during the Act phase? | `InvocationListener` |
| After Act, want to inspect the invocation list? | `Mockito.mockingDetails(mock).getInvocations()` |
| Want a human-readable debug report? | `printInvocations()` |
| Want temporary logs of all mock calls in the IDE? | `withSettings().verboseLogging()` |
| Unused or mismatched stub? | `STRICT_STUBS` and Mockito messages |
| Real HTTP, DB commit, or broker delivery? | Integration/contract tests |

A test that only needs `verify(prices).priceFor("BOOK-1")` **does not need an InvocationListener**. It is a tool for complex diagnostic scenarios, not a mandatory ceremony for every unit test.

## 15. MockingDetails: Post-Execution Investigation

When you do not need notifications at invocation time, you can use:

~~~java
Collection<Invocation> invocations =
        Mockito.mockingDetails(prices).getInvocations();
~~~

Or temporarily print a report:

~~~java
String diagnostic =
        Mockito.mockingDetails(prices).printInvocations();

System.out.println(diagnostic);
~~~

`MockingDetails` also provides `getStubbings()`, `isMock()`, `isSpy()`, and `getMockCreationSettings()`. These methods suit framework integrators or advanced investigations, whereas normal tests usually only need `verify`.

### 15.1. Do Not Assert printInvocations Strings

The format of `printInvocations()` can change between Mockito versions. Do not use:

~~~java
assertTrue(diagnostic.contains("QuoteServiceTest.java:42"));
~~~

as a business criterion. File names and line numbers change during refactoring without affecting actual outcomes.

### 15.2. Be Careful with Sensitive Data

`printInvocations()` and `DescribedInvocation.toString()` can describe arguments; they can accidentally contain tokens, emails, phone numbers, or system payloads. In CI, prefer the listener allowlist metadata from this lesson rather than broadcasting full invocation strings.

## 16. verboseLogging: Convenient, but Limited

Mockito supports:

~~~java
PriceGateway prices = mock(
        PriceGateway.class,
        withSettings().verboseLogging());
~~~

This configuration logs mock calls for debugging, usually to the console.

- Good for a one-off investigation of a confusing interaction.
- Can produce noisy output and expose argument/return object data.
- Does not replace assertions, `verify`, or strict stubbing.
- Should not be enabled across an entire suite just to increase "observability."

Compared to verbose logging, a recorder **filtering to one method and recording only outcome types** is better if concise diagnostics must stay around longer.

## 17. Keep STRICT_STUBS and Mock Lifecycle Separate

Listeners only add **observation info**. They do not replace `MockitoExtension`, `@Mock`, or strict stubbing.

When using `@ExtendWith(MockitoExtension.class)`, standard strict stubbing helps detect:

- `UnnecessaryStubbingException` — a stub was declared but never used by the test.
- `PotentialStubbingProblem` — certain cases where actual calls differ from stubbed arguments.
- Fixtures containing responses inappropriate for the branch under test.

An example of a bad practice:

~~~java
@BeforeEach
void setUp() {
    when(prices.priceFor("BOOK-1"))
            .thenReturn(new BigDecimal("50.00"));
}
~~~

A validation test with a blank SKU never calls the gateway, so the stub above may be flagged as unused. **Do not use a listener to work around unused stubbing**, nor enable `lenient()` globally to force tests green. Place stubs inside the exact tests that need them.

### 17.1. Do Not Call openMocks Again When Extension Is Present

`MockitoExtension` manages the `@Mock QuoteAudit audit` field. In `@BeforeEach`, we explicitly create `PriceGateway` with `withSettings` to attach the recorder. Do not call `MockitoAnnotations.openMocks(this)` again just to "be safe"; doing so can replace instances and cause dependency mismatches with what the SUT holds.

### 17.2. Avoid Using reset to Clear Events

`Mockito.reset(mock)` clears the mock's stubs and invocation history; it is **not** a way to reset state inside arbitrary Java recorders you wrote.

If the same test has two phases to compare, record baselines:

~~~java
int firstMark = recorder.snapshot().size();
service.quote("BOOK-1", 2);
List<TraceEvent> firstPhase =
        eventsSince(firstMark);
~~~

For independent tests, create a new recorder. Do not keep a `static List` and call `clear()` between tests that may run in parallel.

### 17.3. Listeners Do Not Verify Correct Default Answers or Matchers

If a mock has no matching stub, Mockito can return a default answer such as `null`. A listener observing `RETURNED` is not enough to conclude the right stub was matched.

If you suspect wrong arguments, check:

~~~java
verify(prices).priceFor("BOOK-1");
~~~

or use `ArgumentCaptor` when SUT-constructed data is complex. Do not expand the listener to print every argument the moment an odd result appears.

## 18. Selective Diagnostics Is a Data Safety Requirement

A recorder running in tests can also leak sensitive info into:

- CI logs persisting longer than the test lifecycle.
- Build artifacts shared across teams.
- Centralized logging systems outside data-control boundaries.
- Failure screenshots or bug reports.
- Memory of a static listener surviving across the test JVM.

**Restrictions you should apply:**

1. Allowlist only the methods selected for the diagnostic goal.
2. Store **method name**, outcome enum, and exception type name.
3. Do not store arguments, auth tokens, return strings, or mutable objects.
4. Do not use `Throwable.getMessage()` if messages may contain secrets/PII.
5. Do not hold references to `Invocation` or `MethodInvocationReport` long-term when only a few summary fields are needed.
6. Do not dump every event to console when tests pass.
7. Cap the event collection size in tests with high call volumes.
8. Remove or turn off instrumentation once no longer needed.

### 18.1. An Event-Bounded Recorder

If a test should retain at most 100 events, decide whether to:

- Keep the **first** 100 events to see how execution started.
- Keep the **last** 100 events with a ring buffer to see what happened right before failure.
- Increment a `droppedEvents` counter instead of storing unboundedly.
- Collect events only when a debug flag is enabled.

This is instrumentation design, not a business assertion problem. Bounding events prevents the recorder itself from slowing down tests or running out of memory if a dependency enters an unexpected loop.

### 18.2. Do Not Attach One Listener to Every Mock as Global Tracing

Attaching one listener to every mock can turn the test suite into an excessive data collector. If you need production distributed tracing, instrument HTTP clients, databases, message brokers, or OpenTelemetry appropriately; `InvocationListener` only sees **Mockito mocks in tests**.

## 19. Multithreading, Callbacks, and Out-of-Order Events

If the SUT runs on an executor:

~~~java
CompletableFuture<Quote> result =
        service.quoteAsync("BOOK-1", 2);
~~~

the listener may be called from a worker thread. In this situation, `CopyOnWriteArrayList` is better than an unsynchronized shared `ArrayList` **when event counts are small**, yet a thread-safe list alone **does not prove the business operation finished**.

A test must have a completion signal:

~~~java
Quote actual = result.get(1, TimeUnit.SECONDS);

List<TraceEvent> observed =
        recorder.snapshot();

assertEquals(expected, actual);
~~~

`quoteAsync` is merely a **hypothetical example for an async-capable SUT**; `QuoteService` in Section 9 is synchronous. Without a future, consider a latch, task handle, or controllable executor. Do not add arbitrary `Thread.sleep` calls and assume events have definitely been recorded.

### 19.1. Snapshot Lists Do Not Establish Happens-Before Across All Workers

When multiple threads call the same mock concurrently, the positions of two events in the list reflect **list-insertion order**, not necessarily a business ordering contract. A `CopyOnWriteArrayList` does not control the scheduler.

If the test's job is protecting a business sequence like "save order before publishing," use proper design, `InOrder` when calls are truly sequential and part of the contract, or check state/futures. Do not force conclusions from timestamps and listener callback order without explicit synchronization.

### 19.2. Do Not Mutate Stubbing While Workers Still Use the Mock

Reliable sequence:

1. Create a fresh mock/recorder per test.
2. Complete all stubbing before starting work.
3. Run the SUT.
4. Wait on a `Future`/`CompletionStage` or latch until completion.
5. Take the event snapshot and verify afterward.
6. Shut down the executor in `finally`.

Avoid `reset(mock)`, re-stubbing, or `clearInvocations` while other threads are still using the mock. Those operations can introduce races even if the listener uses a thread-safe collection.

### 19.3. Listener Callbacks Must Not Call Back Into the Mock

Counterexample:

~~~java
@Override
public void reportInvocation(MethodInvocationReport report) {
    // Bad idea: querying the same mock during every invocation.
    prices.priceFor("BOOK-1");
}
~~~

This can cause unbounded recursion and unexpected event inflation. Listeners should simply collect concise data and return immediately.

### 19.4. Do Not Throw Errors from a Listener

The `InvocationListener` Javadoc notes that errors raised inside a listener callback can become a `MockitoException`. If diagnostic code throws exceptions, the test is no longer cleanly testing the SUT.

For a complex recorder, handle internal errors according to instrumentation policy, while avoiding silently swallowing critical configuration errors. Prefer a design **simple enough that the listener needs no I/O or error-prone operations**.

## 20. Common Errors and Diagnostic Table

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Listener sees no events | Mock used by SUT is not the one with the listener | Check constructor injection |
| Listener only sees setup events | SUT never reached the branch calling the mock | Check inputs and logic; inspect Act step |
| `getMethod()` fails to compile on `getInvocation()` | Declared type is `DescribedInvocation` | Use `instanceof Invocation` |
| Event count exceeds business calls | Arrange/Verify can also emit notifications | Take baseline after stubbing; snapshot before verify |
| Listener records RETURNED, test still throws | Exception thrown in SUT or another mock | Assert throwable at the corresponding boundary |
| Mock returns `null` but listener does not report THREW | Returning null is not an exception | Check `threwException()`; do not infer from null |
| Source line shift in logs breaks test | Assertion relies on diagnostic formatting | Do not assert stub locations as business data |
| Listener makes test throw MockitoException | Listener threw an error itself | Remove I/O/heavy logic; do not assert inside listener |
| Test slows down after enabling listener | Serializing full DTOs or writing files/network | Record minimal metadata; cap event counts |
| CI logs leak sensitive data | Printing raw `Invocation.toString()` or throwable message | Allowlist methods, redact, or drop payloads |
| One test sees another test's events | Static or singleton recorder | Fresh recorder and mock per test |
| Missing/out-of-order events in parallel runs | Missing completion sync, shared state | Use futures/latches and isolation |
| Mockito strict mode reports unused stubbing | Stub placed on an unreached branch | Move stub to the test that needs it |
| Diagnostics say mock succeeded while real system fails | Listener only observes mocks | Add integration/contract tests |
| Over-verification after adding recorder | Using event counts as a proxy for every helper call | Keep only business-meaningful assertions |

### 20.1. Five-Step Debugging Workflow

**Step 1 — Confirm mock ownership.** Did the SUT actually receive the instance created with `withSettings().invocationListeners(...)`?

**Step 2 — Separate Arrange and Act.** Does the stub match the scenario? Was the baseline taken after stubbing?

**Step 3 — Check filtering.** Is the method name in the allowlist? Are `Outcome` and `errorType` recorded properly?

**Step 4 — Check business logic.** Are `Quote`, exceptions, and audit accurate? Never treat listener events as sole proof.

**Step 5 — Check concurrency.** If async, did you await work completion? Is any recorder or mock shared across tests?

Only then decide whether more instrumentation is needed; never start by printing every argument of every mock.

## 21. Practice Exercises

### Exercise 1 — Build a Minimal Listener

Write `SelectiveInvocationRecorder` implementing `InvocationListener`. Register it with `withSettings().invocationListeners(recorder)` and record an event from `priceFor`.

### Exercise 2 — Read the Right Interface

Why does `report.getInvocation().getMethod()` not compile? Use `instanceof Invocation call` to safely obtain `call.getMethod().getName()` with a type check.

### Exercise 3 — Keep Data Safe

Design a record with only `method`, `outcome`, and `errorType`. Point out why emails, tokens, return values, exception messages, and stack traces should not be stored by default.

### Exercise 4 — Successful Stub

Stub `priceFor("BOOK-1")` to return 50.00. Assert `Quote.total` equals 100.00, verify audit, and check that the recorder received `RETURNED` for the Act phase.

### Exercise 5 — Stub Throwing an Exception

Stub `priceFor` to throw `PriceLookupException`. Assert the error propagates and audit is not called; verify the recorder logged `THREW` with the right error type.

### Exercise 6 — Mock Returns null, SUT Throws

Stub returning `null`. Explain why the report still shows `RETURNED` while `service.quote(...)` throws `IllegalStateException`. Write a test checking both layers.

### Exercise 7 — Right Baseline Placement

Try counting total events when setup uses `when(mock.method()).thenReturn(...)`. Then fix it using a baseline after Arrange and snapshot before Verify. Explain the difference.

### Exercise 8 — ArgumentCaptor Instead of Listener

Use `ArgumentCaptor<Quote>` to inspect data sent to audit. Why is a captor better suited than a listener for asserting amount, SKU, and quantity?

### Exercise 9 — Choosing MockingDetails

After Act, call `Mockito.mockingDetails(prices).getInvocations()`. Compare its purpose with `InvocationListener` and `verify`.

### Exercise 10 — Warning on printInvocations

Inspect `printInvocations()` output in a local test. Explain why you must not assert a fixed text snippet containing source file names or line numbers.

### Exercise 11 — Observe Only One Method on the Mock

Suppose `PriceGateway` also has `refreshToken`. Keep the allowlist restricted to `priceFor`. Write a test showing the listener callback collects no secrets from `refreshToken`.

### Exercise 12 — Throwing Listener

In a separate exploratory test, create a listener that throws an exception when invoked. Observe how Mockito reports the failure and explain why failure conditions belong in test assertions.

### Exercise 13 — Memory Bounds

Design a recorder capped at 100 events with a `droppedEvents` counter. Choose keeping the first 100 events, last 100 events, or sampling according to debugging needs.

### Exercise 14 — Do Not Share Recorders

Use a static recorder across two tests and explain contamination risk. Fix it with a fresh fixture in `@BeforeEach`, rather than using `reset(mock)` as a long-term workaround.

### Exercise 15 — Async with Completion Signal

Assume the SUT returns `CompletableFuture<Quote>` and calls the gateway on an executor. Wait for `future.get(timeout)` before taking a snapshot and verifying; do not use `Thread.sleep`. Explain why event insertion order across threads is not business order.

### Exercise 16 — When to Remove the Listener

A test only checks `verify(prices).priceFor("BOOK-1")`. Remove the recorder and keep only outcome assertions. Explain why this reduces complexity without shrinking contract coverage.

## 22. End-of-Lesson Checklist

- [ ] Understand `InvocationListener` is an invocation-observation hook on **the mock it is attached to**.
- [ ] Create mocks with `mock(Type.class, withSettings().invocationListeners(listener))`.
- [ ] Do not confuse a per-mock listener with a global logger for every object.
- [ ] Know `reportInvocation(MethodInvocationReport)` is the notification entry point.
- [ ] Understand `MethodInvocationReport.getInvocation()` returns `DescribedInvocation`.
- [ ] Use `Invocation` to read method metadata when the subtype matches.
- [ ] Know `getReturnedValue()` can be null without being an exception.
- [ ] Distinguish `threwException()` from exceptions thrown by the SUT **after** the mock call.
- [ ] Do not assert formatting or source lines from `getLocationOfStubbing()`.
- [ ] Allowlist meaningful methods before recording events.
- [ ] Do not log arguments, tokens, PII, returned objects, or throwable messages by default.
- [ ] Keep listeners lightweight; avoid I/O or calling back into the mock itself.
- [ ] Know exceptions from listeners can cause Mockito to report errors.
- [ ] Create a fresh recorder and mock for each test.
- [ ] Separate Arrange and Act events using a baseline.
- [ ] Snapshot before verification when tests need to count Act-phase events.
- [ ] Do not replace `assertEquals`, `assertThrows`, or `verify` with a listener.
- [ ] Use `ArgumentCaptor` when payloads need assertion.
- [ ] Know when `MockingDetails` or `verboseLogging` suffices for debugging.
- [ ] Keep `STRICT_STUBS` to detect unused or mismatched stubs.
- [ ] Do not use `reset` to mask shared test state.
- [ ] For async code, wait for a completion signal before snapshotting and verifying.
- [ ] Understand listeners do not prove real HTTP, DB commits, or broker delivery.
- [ ] Be ready to **omit listeners** when tests are simple.

## 23. Practical Summary

`InvocationListener` is an **advanced diagnostic** mechanism in Mockito. It is helpful when you need to selectively observe what happens during a mock call, such as distinguishing whether **the mock returned** or **the mock threw**, without recording full payloads.

Practical workflow:

1. Formulate a specific diagnostic question.
2. Select one mock and allowlist the methods to observe.
3. Create a fresh local listener per test lifecycle.
4. Record small, immutable, non-sensitive metadata.
5. Attach the listener via `withSettings().invocationListeners(...)`.
6. Stub the scenario accurately; capture a baseline after Arrange.
7. Call the **real SUT**, asserting results/exceptions.
8. Snapshot events from the Act phase, then verify business side effects.
9. Once the bug is understood, consider removing the instrumentation.

**Takeaway:** `InvocationListener` **observes**; it is not a tool for deciding test pass/fail. Selective diagnostics means collecting just the minimal data needed, on the right mock, in the right phase, without turning the test suite into a noisy logging system. Unit test value still comes from **stubbing just enough, running the real SUT, asserting public behavior, and verifying meaningful interactions**.