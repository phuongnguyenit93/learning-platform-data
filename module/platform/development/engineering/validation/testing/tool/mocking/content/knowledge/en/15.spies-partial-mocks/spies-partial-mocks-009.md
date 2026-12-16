# Risks When a Spy Performs Network, Database, or File Access

## 1. Scenario: A Test Appears to Use a Mock Yet Still Performs Real I/O

You want to unit test a Java class that reads a configuration file. Because you only want to replace the loaded value, you create a Mockito spy and write:

~~~java
FileBackedTemplateReader readerSpy =
        spy(new FileBackedTemplateReader(path));

when(readerSpy.load())
        .thenReturn("TEMPLATE_FOR_TEST");
~~~

It looks like a familiar stubbing statement, yet **`readerSpy.load()` can run the real method right while setting up the stub**. If the real method reads a file, it hits disk. If it uses an HTTP client, it may send a request. If it queries JDBC, it may touch a database.

The consequences can be:

- Tests fail before reaching the **Act** step because the file or database is missing.
- Tests run slowly, hang on network timeouts, or depend on a VPN.
- Tests unexpectedly create or modify files and data.
- Tests pass on one developer's machine yet fail in CI due to environment differences.
- A non-idempotent operation executes **one extra time** right during stub setup.
- Using `verify` and `ArgumentCaptor` makes the test look like a unit test even though real I/O still happened.

**Core point:** a spy is a **partial mock** that can run real code. It is not an I/O isolation barrier.

This lesson belongs to the **Spies and Partial Mocks** chapter of the **ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING** module, focusing on practicing test doubles and Mockito to isolate dependencies in Java unit tests, distinguishing mocks, stubs, fakes, and spies, and verifying interactions judiciously to avoid tests that break under refactoring.

After this lesson, you will be able to:

1. Explain how spies differ from mocks and why `when(spy.method())` can produce side effects.
2. Recognize the specific risks of HTTP, JDBC, files, constructors, and unstubbed methods.
3. Use `doReturn`, `doThrow`, and `doAnswer` in the right context without mistakenly assuming they make **the entire spy** safe.
4. Write safe illustrative tests using `@TempDir` without touching real networks or databases.
5. Design better tests using **dependency injection** and `@Mock` at I/O boundaries.
6. Know when an in-memory fake or a spy on pure logic is appropriate.
7. Avoid turning tests into mirrors of internal implementation details.

## 2. Distinguishing Mock, Stub, Fake, Spy, and Partial Mock

Test double terms answer different questions: *what does the substitute do?* and *what does the test want to verify?*

| Kind / role | Meaning in unit tests | I/O risk |
| --- | --- | --- |
| **Regular Mockito mock** | Object created by Mockito; unstubbed methods use default answers | Mock methods themselves do not call real implementations |
| **Stub** | An object or behavior configured to return known data, e.g., `thenReturn` | Depends on the underlying object; stubbing a spy requires care |
| **Fake** | Simplified working implementation with real in-memory behavior, e.g., an in-memory repository | Usually low if the fake uses no external resources |
| **Mockito spy** | Wraps/configures an instance and runs real methods by default when unstubbed | **High** if real methods perform I/O |
| **Partial mock** | Replaces only some methods while letting remaining methods run for real | **High** when real paths touch network/DB/files |

Example:

~~~java
RateClient mockClient = mock(RateClient.class);
// Unstubbed mockClient.rateFor(...) usually returns null.

FileBackedTemplateReader readerSpy =
        spy(new FileBackedTemplateReader(path));
// Unstubbed readerSpy.load() will run real file-reading logic.
~~~

Spies can be helpful when working with legacy code or an object whose pure behavior you want to keep. However, **spying on an object containing I/O is not equivalent to replacing the dependency with a mock**.

### 2.1. A Spy Usually Holds a State Copy, Not a Proxy Forwarding Every Action to the Original Object

Given:

~~~java
CounterService original = new CounterService();
CounterService counterSpy = spy(original);
~~~

Mockito typically creates a spy based on the current state of `original`; **do not assume** the spy always delegates to the exact `original` instance to share all state changes. If the test mutates `original` after creating the spy and expects `counterSpy` to see the change, the test can fail.

When checking state, read from the exact object the SUT uses. With external resources, the issue is even more serious: copying references to a `Connection`, `HttpClient`, or `Path` **does not isolate the resource**.

### 2.2. Partial Mocking Does Not Mean Lower Risk

A test might stub only **one** method of a spy, yet the SUT can call five other methods. Any unstubbed method can write files, update a DB, or make an HTTP request. Stubbing few methods **does not** guarantee few real side effects.

Start from the question: **Which call paths can reach the outside world from the SUT?** That is the criterion for deciding where to isolate.

## 3. Why Does `when(spy.method()).thenReturn(...)` Call Real Code?

Compare two expressions:

~~~java
when(mockClient.rateFor("VND"))
        .thenReturn(new BigDecimal("24000"));
~~~

~~~java
when(spyClient.rateFor("VND"))
        .thenReturn(new BigDecimal("24000"));
~~~

In Java syntax, the argument to `when(...)` must be **evaluated before `when` is called**. On a regular mock, the method invocation is handled by Mockito and need not run the original implementation. On a spy, however, when the method is unstubbed, Mockito can **call the real implementation**.

~~~mermaid
sequenceDiagram
    participant T as JUnit test
    participant Spy as Client spy
    participant Real as Real method
    participant IO as HTTP / DB / File

    T->>Spy: Evaluate spy.fetch(...) inside when(...)
    Spy->>Real: Execute real method
    Real->>IO: Access external resource
    IO-->>Real: Data or error
    Real-->>Spy: Value or exception
    Spy-->>T: Value to register stubbing
    T->>Spy: thenReturn(testValue)
    Note over T,Spy: I/O may already have happened before the test Acts
~~~

If the real method throws an error, `thenReturn(...)` never even **gets a chance to run**.

### 3.1. Not Only Reads: Real Methods Can Also Write Data

Example illustrating a legacy class:

~~~java
class LegacyOrderStore {
    long save(Order order) {
        // Real code writes the order to the database.
        return insertIntoDatabase(order);
    }
}
~~~

Writing:

~~~java
when(spyStore.save(order)).thenReturn(100L);
~~~

can trigger `insertIntoDatabase(order)` right during the Arrange phase. Later the SUT may also call `save`, leading to unpredictable state. That is not an isolated test and can duplicate test data, write to the wrong environment, or trigger key/constraint errors.

In code reviews, any `when(spy.someMethod(...))` involving I/O should be treated as a signal to recheck the test design.

## 4. Three Risk Categories: Network, Database, Filesystem

| Real dependency inside spy | Risk when real method runs | Common symptoms |
| --- | --- | --- |
| HTTP, RPC, message broker | Real requests, timeouts, auth, rate limits, duplicate sends, event writes | Tests depend on internet/VPN and environment |
| JDBC, ORM, repository | Opening connections, transactions, data reads/writes, locks, conflicts | Tests touch an unintended DB or alter data |
| Files, filesystem, streams | Reading/writing/deleting files, changing permissions, holding file handles, hitting real paths | Tests pass on developer machine yet fail in CI |
| Constructor / object initialization | Opening sockets, files, or connections **before** `spy(...)` is set up | Side effects occur before any stubbing |
| Unstubbed method on spy | All real code on that call path can run | Test looks like it uses fake values yet still touches I/O |
| `doCallRealMethod` or `CALLS_REAL_METHODS` | Explicitly lets real methods run in part of a test | Unintended I/O or uninitialized fields |

### 4.1. Network Access

A seemingly harmless method name like `fetchPrice` may use `HttpClient.send` or an HTTP library. When called during stubbing on a spy, it can execute a real request **before the test starts invoking the SUT**.

Example strictly for identifying risk, not to be run in unit tests:

~~~java
// Illustrates an I/O method: httpClient is a real client.
BigDecimal fetchRate(String currency) {
    // May call HTTP, time out, or throw network errors.
    return remoteApiClient.getRate(currency);
}

// Dangerous if remoteApiClient reaches a real server:
when(spyRates.fetchRate("VND")).thenReturn(new BigDecimal("24000"));
~~~

Even though GET is normally viewed as a query, it can still trigger rate limits, increase metered requests, or affect external metrics/logs. For payment POSTs or event emissions, the risk is far more severe.

### 4.2. Database Access

A real repository can open connections and execute queries when `findById` runs. With `save`, the side effect also writes data.

~~~java
// Do not run against a real DB in unit tests.
when(spyRepository.findById("ORD-42"))
        .thenReturn(Optional.of(order));
~~~

If `findById` runs for real on the spy, the test depends on current schema, migrations, data, and transactions. The test may appear to pass while actually relying on DB state on the author's machine.

A `@Transactional` method or ORM session with its own proxy can also follow distinct lifecycle rules. A Mockito spy is no substitute for setting up controlled transaction tests.

### 4.3. Filesystem Access

~~~java
// FileBackedTemplateReader.load() calls real Files.readString(...).
when(readerSpy.load()).thenReturn("TEMPLATE_FOR_TEST");
~~~

Reading can fail because the file does not exist. With write methods, setting up the stub can write data to disk. Path separator, permission, encoding, and file-lock differences make tests unstable across Windows/Linux.

**Solution:** if the goal is testing the real filesystem, use an **integration test confined to a temporary directory**; if the goal is testing business logic, mock a `TemplateReader` interface or use an in-memory fake.

## 5. `doReturn`, `doThrow`, `doAnswer`: Avoiding Real Code During Setup

Mockito provides the `doXxx().when(spy).method(...)` syntax family to configure stubbing **without executing the real method at declaration time**.

### 5.1. `doReturn` for Value-Returning Methods

~~~java
doReturn(new BigDecimal("24000"))
        .when(spyRates)
        .fetchRate("VND");
~~~

Meaning: when a matching `fetchRate("VND")` call happens later, the spy returns the test-configured value; **during setup**, Mockito does not call the real method to obtain a value.

### 5.2. `doThrow` to Simulate Failures

~~~java
doThrow(new IllegalStateException("Rate service unavailable"))
        .when(spyRates)
        .fetchRate("VND");
~~~

Matching calls throw the declared error without calling the real remote service. For checked exceptions, Mockito still verifies the exception is compatible with the method signature.

### 5.3. `doAnswer` When Custom Behavior Is Needed

~~~java
doAnswer(invocation -> {
    String currency = invocation.getArgument(0, String.class);
    return "VND".equals(currency)
            ? new BigDecimal("24000")
            : BigDecimal.ONE;
}).when(spyRates).fetchRate(anyString());
~~~

`doAnswer` is a callback invoked when the mock/spy receives a matching call, instead of running real logic. It can compute a value from arguments or capture snapshots for the test. When a matcher is used on a multi-parameter call, remaining parameters must also use matchers.

### 5.4. `doNothing` for `void` Methods

~~~java
doNothing()
        .when(spyAudit)
        .writeAudit(anyString());
~~~

If `writeAudit` is `void` and the real implementation writes to a file or DB, `doNothing` stops the real method from running for matching calls. On a regular `void` mock, `doNothing` is usually redundant since the default behavior already does nothing.

### 5.5. Syntax Comparison Table

| Syntax | Risk of running real method **while stubbing** | When matching call occurs |
| --- | --- | --- |
| `when(spy.fetch()).thenReturn(v)` | **Yes** if the method is unstubbed | Returns `v` |
| `doReturn(v).when(spy).fetch()` | Does not call real implementation to configure | Returns `v` |
| `doThrow(e).when(spy).fetch()` | Does not call real implementation to configure | Throws `e` |
| `doAnswer(a).when(spy).fetch()` | Does not call real implementation to configure | Executes callback `a` |
| `doNothing().when(spy).voidMethod()` | Does not call real implementation to configure | Skips `voidMethod` body |
| Calling an **unstubbed** method on spy | Unrelated to setup | **May run the real method** |
| `doCallRealMethod().when(spy).method()` | No real call needed during setup | **Deliberately runs real method** upon invocation |

**Critical limitation:** `doReturn` blocks only the stubbed method and argument set. It does **not** block an earlier constructor, other methods, other overloads, or calls with non-matching arguments. A spy must still be evaluated as an object capable of executing I/O.

## 6. Safe Practice: Demonstrating with Temporary Files, Without Touching Real Data

To observe `when(spy.load())` behavior accurately, we use a small file-reading class and JUnit Jupiter's `@TempDir`. The test **needs no network and no DB**, operating solely within the test's temporary directory.

### 6.1. `FileBackedTemplateReader` Class

Place in `src/main/java/com/example/invoices/FileBackedTemplateReader.java`:

~~~java
package com.example.invoices;

import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Objects;

public class FileBackedTemplateReader {
    private final Path templatePath;
    private int realReads;

    public FileBackedTemplateReader(Path templatePath) {
        // Constructor only stores path; does NOT read file here.
        this.templatePath = Objects.requireNonNull(templatePath);
    }

    public String load() {
        realReads++;
        return readText(templatePath);
    }

    public String loadMetadata() {
        realReads++;
        return readText(templatePath.resolveSibling("metadata.txt"));
    }

    public int realReads() {
        return realReads;
    }

    private String readText(Path path) {
        try {
            return Files.readString(path, StandardCharsets.UTF_8);
        } catch (IOException ex) {
            throw new UncheckedIOException(ex);
        }
    }
}
~~~

`realReads` increments each time the real body of `load` or `loadMetadata` runs. It serves as an observation counter for the example, not production logic recommended solely for unit tests.

### 6.2. JUnit 5: Four Important Scenarios

Place in `src/test/java/com/example/invoices/FileBackedTemplateReaderTest.java`:

~~~java
package com.example.invoices;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.doReturn;
import static org.mockito.Mockito.spy;
import static org.mockito.Mockito.when;

import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class FileBackedTemplateReaderTest {
    @Test
    void whenOnSpyReadsRealFileDuringSetup(@TempDir Path dir)
            throws IOException {
        Path file = dir.resolve("template.txt");
        Files.writeString(file, "REAL", StandardCharsets.UTF_8);

        FileBackedTemplateReader readerSpy =
                spy(new FileBackedTemplateReader(file));

        // SUT not called yet, yet real load() already read the file.
        when(readerSpy.load()).thenReturn("STUBBED");

        assertEquals(1, readerSpy.realReads());
        assertEquals("STUBBED", readerSpy.load());
        assertEquals(1, readerSpy.realReads());
    }

    @Test
    void whenOnSpyFailsIfRealFileIsMissing(@TempDir Path dir) {
        Path missing = dir.resolve("missing.txt");

        FileBackedTemplateReader readerSpy =
                spy(new FileBackedTemplateReader(missing));

        assertThrows(
                UncheckedIOException.class,
                () -> when(readerSpy.load()).thenReturn("STUBBED"));

        // Real method tried to read and threw during setup.
        assertEquals(1, readerSpy.realReads());
    }

    @Test
    void doReturnDoesNotReadMissingFile(@TempDir Path dir) {
        Path missing = dir.resolve("missing.txt");

        FileBackedTemplateReader readerSpy =
                spy(new FileBackedTemplateReader(missing));

        doReturn("STUBBED").when(readerSpy).load();

        // No real read occurred during setup.
        assertEquals(0, readerSpy.realReads());
        assertEquals("STUBBED", readerSpy.load());
        assertEquals(0, readerSpy.realReads());
    }

    @Test
    void unstubbedMethodStillPerformsRealIO(@TempDir Path dir) {
        Path missing = dir.resolve("missing.txt");

        FileBackedTemplateReader readerSpy =
                spy(new FileBackedTemplateReader(missing));

        doReturn("STUBBED").when(readerSpy).load();

        // loadMetadata() is NOT stubbed: still calls Files.readString.
        assertThrows(
                UncheckedIOException.class,
                readerSpy::loadMetadata);

        assertEquals(1, readerSpy.realReads());
    }
}
~~~

### 6.3. Explaining the Four Results

| Test | During stub setup | During behavior execution | Lesson |
| --- | --- | --- | --- |
| `whenOnSpyReadsRealFileDuringSetup` | Real `load()` already read the temp file | Subsequent call returns stubbed data | `when` does not avoid I/O in Arrange |
| `whenOnSpyFailsIfRealFileIsMissing` | Real `load()` throws `UncheckedIOException` | Never reaches expected Act | Setup can fail before business testing |
| `doReturnDoesNotReadMissingFile` | Does not run real `load()` | Matching call returns `STUBBED` | `doReturn` is safer for stubbing methods on a spy |
| `unstubbedMethodStillPerformsRealIO` | `load` is safely stubbed | `loadMetadata` still reads real file and throws | A spy is **not** completely isolated |

This example performs reads strictly on a temporary path provided by JUnit. **Never replace the path with a user config file, system file, or real data store** just to reproduce the phenomenon.

### 6.4. Why Is This an Illustration Rather Than the Default Choice for Testing Business Logic?

If the test's goal is verifying that `FileBackedTemplateReader` reads UTF-8 properly, using a temp file and calling the **real object** is enough — no spy is needed. If the goal is testing a service that formats content from a template, real file reading should not be pulled into the service test. Inject a `TemplateReader` via constructor and mock that interface.

The spy here serves solely as an **experiment on Mockito behavior**, not advice to add spies to every test involving files.

## 7. Better Design: Isolating HTTP, DB, and Filesystem Behind Three Interfaces

An invoice issuance service may need:

- `RateClient`: fetches exchange rates via an external API.
- `InvoiceRepository`: writes invoices to a database.
- `ReceiptWriter`: outputs receipts to files.

Instead of spying on concrete implementations `HttpRateClient`, `JdbcInvoiceRepository`, and `FileReceiptWriter`, let the service depend on **interfaces** and use Mockito mocks at those boundaries.

### 7.1. Production Java Code Under Test

Place in `src/main/java/com/example/invoices/InvoiceService.java`:

~~~java
package com.example.invoices;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.Objects;

public final class InvoiceService {
    private final RateClient rates;
    private final InvoiceRepository repository;
    private final ReceiptWriter receipts;

    public InvoiceService(
            RateClient rates,
            InvoiceRepository repository,
            ReceiptWriter receipts) {
        this.rates = Objects.requireNonNull(rates);
        this.repository = Objects.requireNonNull(repository);
        this.receipts = Objects.requireNonNull(receipts);
    }

    public Invoice issue(
            String invoiceId, String currency, BigDecimal amountUsd) {

        if (invoiceId == null || invoiceId.isBlank()
                || currency == null || currency.isBlank()
                || amountUsd == null || amountUsd.signum() <= 0) {
            throw new IllegalArgumentException(
                    "Invalid invoice request");
        }

        BigDecimal rate = Objects.requireNonNull(
                rates.rateFor(currency), "Rate is required");

        BigDecimal converted = amountUsd.multiply(rate)
                .setScale(2, RoundingMode.HALF_UP);

        Invoice invoice = new Invoice(
                invoiceId, currency, converted);

        repository.save(invoice);
        receipts.write(invoice);
        return invoice;
    }
}

record Invoice(
        String invoiceId,
        String currency,
        BigDecimal convertedAmount) {}

interface RateClient {
    BigDecimal rateFor(String currency);
}

interface InvoiceRepository {
    void save(Invoice invoice);
}

interface ReceiptWriter {
    void write(Invoice invoice);
}
~~~

This example teaches dependency isolation, not a production financial workflow: if writing the receipt file fails after saving to the DB, a real application needs its own consistency and compensation policy. We are not modeling full distributed transactions inside a single unit test.

### 7.2. JUnit Jupiter Test with Boundary Mocks

Place in `src/test/java/com/example/invoices/InvoiceServiceTest.java`:

~~~java
package com.example.invoices;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.doThrow;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

import java.math.BigDecimal;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class InvoiceServiceTest {
    @Mock RateClient rates;
    @Mock InvoiceRepository repository;
    @Mock ReceiptWriter receipts;

    private InvoiceService service;

    @BeforeEach
    void setUp() {
        service = new InvoiceService(rates, repository, receipts);
    }

    @Test
    void convertsAndRequestsSaveAndReceiptWrite() {
        when(rates.rateFor("VND"))
                .thenReturn(new BigDecimal("24000"));

        Invoice result = service.issue(
                "INV-7", "VND", new BigDecimal("10.00"));

        Invoice expected = new Invoice(
                "INV-7",
                "VND",
                new BigDecimal("240000.00"));

        assertEquals(expected, result);
        verify(repository).save(expected);
        verify(receipts).write(expected);
    }

    @Test
    void invalidRequestDoesNotTouchAnyIOBoundary() {
        assertThrows(
                IllegalArgumentException.class,
                () -> service.issue(
                        "INV-7", "VND", BigDecimal.ZERO));

        verifyNoInteractions(rates, repository, receipts);
    }

    @Test
    void repositoryFailurePreventsReceiptWrite() {
        when(rates.rateFor("VND"))
                .thenReturn(new BigDecimal("24000"));

        doThrow(new IllegalStateException("DB unavailable"))
                .when(repository)
                .save(any(Invoice.class));

        IllegalStateException error = assertThrows(
                IllegalStateException.class,
                () -> service.issue(
                        "INV-7", "VND", new BigDecimal("10.00")));

        assertEquals("DB unavailable", error.getMessage());
        verifyNoInteractions(receipts);
    }
}
~~~

In these tests, **no instance** of a real HTTP client, JDBC repository, or file writer exists. All three collaborators are created by Mockito. Calls from the SUT run strictly in test memory, requiring no API keys, databases, filesystems, or infrastructure services.

### 7.3. What Should Assertions and `verify` Check?

- `assertEquals(expected, result)`: the invoice computes the right amount.
- `verify(repository).save(expected)`: the SUT requests saving the right data.
- `verify(receipts).write(expected)`: the SUT requests writing the receipt with the right data.
- `verifyNoInteractions(...)`: invalid data does not touch any I/O boundary.
- `verifyNoInteractions(receipts)` on DB failure: no receipt is written when saving to DB fails.

These are business-meaningful interactions. There is no need for `verifyNoMoreInteractions` on every mock or verifying the sequence of pure calculations. If business rules require **saving before writing the receipt**, `InOrder(repository, receipts)` can be used; add it only when ordering is a real contract.

## 8. Constructors, Setters, and Internal Spy State Can Also Cause I/O

Using `doReturn` does not guarantee you have avoided all side effects. For example:

~~~java
// In a legacy class: constructor actively opens a connection.
class LegacyDbClient {
    LegacyDbClient() {
        connectToDatabase();  // May hit DB right here.
    }

    String load(String id) {
        return queryDatabase(id);
    }
}
~~~

Code:

~~~java
LegacyDbClient clientSpy = spy(new LegacyDbClient());
doReturn("TEST").when(clientSpy).load("A-1");
~~~

**Unsafe:** `new LegacyDbClient()` already ran the constructor before Mockito received the instance to spy. `doReturn` takes effect only after that point.

Similarly, a setter meant to prepare the test may connect for real:

~~~java
spyClient.setEndpoint("https://remote.example");
~~~

If the setter performs a ping or initializes a connection, because it is unstubbed its real code still runs.

### 8.1. Do Not Assume Spy Lifecycle/Transactions Behave Like a Mock

A spy created from a repository holding a `Connection`, `EntityManager`, or a client with internal threads can still retain references to real resources. Creating a spy does not launch a "fake database" or replace a transaction manager. When writing unit tests, inject mocks/fakes at the **interaction port** rather than spying directly on infrastructure objects.

### 8.2. Note on Mocks Using `CALLS_REAL_METHODS`

Mockito supports configuring real implementations by default:

~~~java
LegacyDbClient partial =
        mock(LegacyDbClient.class, CALLS_REAL_METHODS);
~~~

This is **not** a safe way to bypass constructor I/O and still test a repository: real methods can run on an instance that was never initialized through normal procedures and hit `null` fields or external resources.

Partial mocks must be used carefully because they blend stubbed behavior with real code. At I/O boundaries, **pure interface mocks** are usually easier to understand and less risky.

## 9. Do Not Use a Spy to Test the SUT Itself When a Collaborator Can Be Replaced

A sign of hard-to-maintain test design:

~~~java
OrderService serviceSpy = spy(realService);

doReturn(BigDecimal.TEN)
        .when(serviceSpy)
        .callExternalPriceApi("BOOK-1");

serviceSpy.placeOrder(request);
~~~

This test must know that `placeOrder` calls an internal method named `callExternalPriceApi`. If refactoring extracts another class, renames the method, or moves to a new API while preserving the business contract, the test can break.

More testable design:

~~~java
interface PriceGateway {
    BigDecimal priceFor(String sku);
}

final class OrderService {
    private final PriceGateway prices;

    OrderService(PriceGateway prices) {
        this.prices = prices;
    }

    BigDecimal total(String sku, int quantity) {
        return prices.priceFor(sku)
                .multiply(BigDecimal.valueOf(quantity));
    }
}
~~~

The test mocks only `PriceGateway`, while `OrderService` runs real code:

~~~java
PriceGateway prices = mock(PriceGateway.class);
when(prices.priceFor("BOOK-1")).thenReturn(new BigDecimal("15.00"));

OrderService service = new OrderService(prices);

assertEquals(
        new BigDecimal("30.00"),
        service.total("BOOK-1", 2));
~~~

**Benefit:** no need to know which internal helpers the service calls. The test protects the **output and dependency boundary**, so it survives internal refactoring that preserves the contract.

## 10. When Can a Spy Still Be Useful?

Not every spy must be avoided. A spy can be helpful on a **pure object** that has no I/O and has one hard-to-control method in a legacy system.

Consider a calculator with `baseAmount`, `serviceFee`, and `total`:

~~~java
class LegacyAmountCalculator {
    BigDecimal baseAmount(BigDecimal price, int quantity) {
        return price.multiply(BigDecimal.valueOf(quantity));
    }

    BigDecimal serviceFee(BigDecimal subtotal) {
        return new BigDecimal("5.00");
    }

    BigDecimal total(BigDecimal price, int quantity) {
        BigDecimal subtotal = baseAmount(price, quantity);
        return subtotal.add(serviceFee(subtotal));
    }
}
~~~

Illustrative test:

~~~java
LegacyAmountCalculator calculator =
        spy(new LegacyAmountCalculator());

doReturn(BigDecimal.ZERO)
        .when(calculator)
        .serviceFee(any(BigDecimal.class));

BigDecimal result = calculator.total(
        new BigDecimal("12.00"), 2);

assertEquals(new BigDecimal("24.00"), result);
~~~

Here real `total` and `baseAmount` still run; `serviceFee` is stubbed. Because the class **performs no I/O**, the risk is smaller. Even so, if `serviceFee` is a stable policy that can be abstracted, injecting a dedicated `FeePolicy` usually yields clearer tests with less coupling to implementation.

### 10.1. When to Use a Fake Instead of a Spy?

An in-memory fake repository:

~~~java
class InMemoryInvoiceRepository implements InvoiceRepository {
    private final List<Invoice> saved = new ArrayList<>();

    @Override
    public void save(Invoice invoice) {
        saved.add(invoice);
    }

    List<Invoice> savedInvoices() {
        return List.copyOf(saved);
    }
}
~~~

lets you inspect **saved state** without verifying every call. For simple operations, a fake can express the test's intent more directly. It is also safe as long as it holds no references to real files/DBs and uses no static state shared across tests.

Use fakes only when maintenance cost is low and the fake does not pretend to emulate all tricky rules of a real DB (transactions, isolation, locking, constraints). Those areas require integration tests.

## 11. Spies with `void` Methods and Side Effects

With a `void` method like:

~~~java
void writeAudit(String line);
~~~

you cannot use `when(spy.writeAudit(...)).thenReturn(...)` because the call returns `void`. To simulate an error or skip the real operation:

~~~java
doThrow(new IllegalStateException("Audit unavailable"))
        .when(spyAudit)
        .writeAudit("ORDER_CREATED");
~~~

or:

~~~java
doNothing()
        .when(spyAudit)
        .writeAudit("ORDER_CREATED");
~~~

Only calls matching the stubbing are replaced. If real code calls `writeAudit("ORDER_CANCELLED")` while you only stubbed `"ORDER_CREATED"`, the real method can still run.

When you want to capture data at **invocation time**:

~~~java
List<String> auditLines = new ArrayList<>();

doAnswer(invocation -> {
    String line = invocation.getArgument(0, String.class);
    auditLines.add(line);
    return null;
}).when(spyAudit).writeAudit(anyString());
~~~

This example fits synchronous tests; if multiple threads write to `auditLines` concurrently, appropriate data structures and synchronization are required. Do not assume `doAnswer` makes the spy safe across other methods.

## 12. `verify` Does Not Prove That a Spy Avoided Real I/O

A misleading example:

~~~java
verify(spyRepository).save(order);
~~~

Verification confirms that the `save(order)` call was recorded by Mockito. It **does not assert** whether `save` was stubbed or real, and it does not prove no database write happened.

Similarly, `verifyNoMoreInteractions(spy)` speaks only to **interaction history recorded by Mockito**; it cannot undo an HTTP request already sent or a file already written.

### 12.1. Role of `ArgumentCaptor`

If the SUT builds a new DTO and passes it to a mock:

~~~java
ArgumentCaptor<Invoice> captor =
        ArgumentCaptor.forClass(Invoice.class);

verify(repository).save(captor.capture());

Invoice saved = captor.getValue();
assertEquals("INV-7", saved.invoiceId());
~~~

A captor is helpful for inspecting data passed across a boundary. However, **a captor does not guarantee the collaborator is a pure mock**: if `repository` is a spy and `save` is unstubbed, real `save` may already have written to the DB.

At the same time, if the DTO holds mutable state and is modified after the call, the captor holds the argument reference rather than snapshotting all fields. When properties must be checked as of invocation time, use `doAnswer` to record an immutable snapshot or design immutable DTOs.

### 12.2. Verifying Order Does Not Solve Environment Isolation

`InOrder` can protect "reserve stock before charging" or "save before publishing an event," yet if collaborators are spies around real clients, the test can still perform those side effects. Add `InOrder` only when business ordering matters; **isolating I/O** is a separate responsibility of fixture structure.

## 13. Reliable Tests Clearly Separate Unit and Integration Concerns

Two goals are often conflated:

| Goal | Suitable approach | Resources used |
| --- | --- | --- |
| Test billing service logic and repository call decisions | Mock I/O interfaces | Test memory |
| Test real `FileBackedTemplateReader` UTF-8 reading | Test real object with `@TempDir` | Controlled temp files |
| Test JDBC repository with real schema/constraints | Integration test with dedicated test DB, migrations, cleanup | Test-dedicated DB |
| Test HTTP client serialization/auth/retries | Contract/integration test with mock server or explicit test env | Controlled endpoint |
| Test pure behavior of a legacy calculator | Real object or deliberate spy | No I/O |
| Test queue processing asynchronously | Integration test with test broker or isolated infrastructure | Managed test resources |

Do not replace a missing-infrastructure integration test with a spy hitting production "for speed." Even when the local environment happens to have credentials, a unit test silently sending messages or writing external data is unacceptable.

### 13.1. Safe Setup When Files Actually Need to Be Read

- Use `@TempDir`, write test-generated sample files, and read them via the real object.
- Avoid absolute paths pointing to system files, user home directories, or enterprise data.
- Do not share files across parallel tests.
- Delete/modify only files owned by the test fixture.
- Assert contents or exceptions per contract, without relying on unrelated execution order.

### 13.2. Safe Setup When a DB or Network Is Actually Needed

- Use test containers, temporary DBs, or mock servers in clearly configured integration tests.
- Use test-only credentials; never share production secrets.
- Configure proper timeouts and synchronization points; avoid arbitrary `Thread.sleep`.
- Ensure cleanup/isolation, and separate fast unit tests from slower integration tests.
- Never build tests that depend on the availability of an unintended external API.

This current lesson **does not require running any real network or DB access**. The `@TempDir` code only demonstrates spy effects inside a temporary filesystem area.

## 14. Common Configuration Pitfalls

### 14.1. Stubbing Missing Parameters or Wrong Overload

~~~java
doReturn("STUBBED")
        .when(spyReader)
        .load("template-A");
~~~

Only when a call matches the exact method and arguments does the rule apply. If the SUT calls `load("template-B")` or another overload, the real method can run.

Use matchers deliberately:

~~~java
doReturn("STUBBED")
        .when(spyReader)
        .load(anyString());
~~~

Yet broad matchers can hide bugs such as passing the wrong filename. When a path or resource key is an important contract, use concrete values or `eq(...)`.

### 14.2. Enabling `lenient` or `reset` Does Not Erase Side Effects

`lenient()` can relax certain strict stubbing checks, yet **it does not prevent network/DB/file I/O**. `reset(spy)` or `clearInvocations(spy)` affects Mockito configuration/history; **it does not roll back** requests already sent or data already written.

If a spy ran real code during Arrange, fix the structural cause in the test rather than merely wiping verification traces.

### 14.3. Using `doReturn` Does Not Turn the Entire Spy into a Mock

~~~java
doReturn("TEST").when(spyClient).readValue();
~~~

This replaces only one call. If the service continues calling `spyClient.initialize()`, `spyClient.refresh()`, or `spyClient.close()`, unstubbed methods can still execute real code, including opening or closing external resources.

### 14.4. Constructors or Static Initializers with Side Effects

If the real object opens a socket or file right on `new`, that side effect occurs **before** Mockito has a chance to stub methods. Static initializers can also trigger side effects when a class is loaded. The fix is **separating infrastructure initialization from business logic**, not adding more `doReturn` statements.

### 14.5. Spying on Asynchronous Systems Can Leave Work Running After the Test

If the real implementation spawns threads, schedules background tasks, or enqueues work, the method returning does not mean the work has finished. A unit test may pass while background activity interferes with subsequent tests. Mock the I/O-initiating port, or manage lifecycle and synchronization explicitly in integration tests.

## 15. Common Errors and How to Diagnose Them

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Test fails right when calling `when(spy.load())` | Real method ran during stubbing | Use `doReturn(...).when(spy)` or mock an interface |
| HTTP requests still appear even with stubbing | Spy ran real implementation, or constructor connected | Extract gateway/transport, mock at the boundary; inspect constructor |
| CI fails due to missing DB | Spied repository opened real connection | Mock `Repository` interface or use a dedicated integration DB |
| Test alters files outside the project | Real method wrote/deleted files, or path pointed outward | Use `@TempDir` only for filesystem tests; mock writer in unit tests |
| I/O still occurs despite `doReturn` | Another method or overload remained unstubbed and ran for real | Trace the entire call path; switch to mocked/faked collaborators |
| `when(spy.method())` throws before `thenReturn` | Evaluation ran the real method | Use `doReturn`; do not expect `thenReturn` to rescue earlier failures |
| Original data and spy are out of sync | Spy does not guarantee sharing all mutations with `original` | Read from the instance the SUT uses; avoid assuming spy is a delegating wrapper |
| `UnnecessaryStubbingException` | Stub was not called by the SUT on this branch | Remove unused stub; do not enable `lenient` everywhere |
| Test passes only with network access | I/O boundary is not isolated | Mock client interface, use a fake, or use a controlled test server |
| `verify` passes yet DB data was written | Spy received invocation and ran real method | Recognize that verification does not equal isolation |
| Test is flaky depending on execution order | Shared resource/DB/file or static state | Build independent fixtures without relying on prior tests |
| `CALLS_REAL_METHODS` throws null error | Real method ran with fields uninitialized as in a normal object | Avoid partial-mocking infrastructure; restructure dependencies |

### 15.1. Short Diagnostic Procedure

When you notice a unit test unexpectedly touching the network, DB, or files:

1. Find where `spy(realObject)` or partial mocks are created.
2. Check constructors, static initializers, and any setup methods called before stubbing.
3. Search for `when(spy.someMethod(...))`; determine whether those methods perform I/O.
4. List all **unstubbed** calls the SUT can make.
5. Verify whether stubbing matches exact arguments and overloads.
6. Clarify the test goal: unit logic or adapter integration.
7. If unit, mock the I/O boundary and keep the SUT real; if integration, use controlled test resources.

There is no need to rerun against a production endpoint "just to see what it did." You can trace the call path from code and isolated tests.

## 16. Practice Exercises

### Exercise 1 — Analyze When the Real Method Runs

Given `FileBackedTemplateReader` with a file inside `@TempDir`, predict `realReads` after `when(readerSpy.load()).thenReturn("STUBBED")`, then call `readerSpy.load()` again. Explain why real read count does not increase on the second call.

### Exercise 2 — Missing File

Create a `Path` with no existing file inside `@TempDir`. Write a test for `when(spy.load()).thenReturn("STUB")`, verifying `UncheckedIOException` occurs in Arrange. Switch to `doReturn` and verify no real I/O occurs.

### Exercise 3 — Unstubbed Method

Stub only `load()` on a `FileBackedTemplateReader` spy. Call `loadMetadata()` when the metadata file does not exist. Explain why `doReturn` on the first method does not make the second method safe.

### Exercise 4 — Three I/O Ports

Rewrite a legacy `InvoiceService` that instantiates its own HTTP client, JDBC repository, and file writer inside its method. Replace them with three constructor-injected interfaces, then mock all three in a unit test. Assert the converted amount and verify data passed to the repository and writer.

### Exercise 5 — DB Failure and Forbidden Behavior

Stub `InvoiceRepository.save` with `doThrow`. Call `InvoiceService.issue`, assert the error, and call `verifyNoInteractions(receipts)`. Explain why no spy on a real repository is needed.

### Exercise 6 — Deliberate Pure Spy

Use the I/O-free `LegacyAmountCalculator`. Stub `serviceFee` with `doReturn(BigDecimal.ZERO)` and verify `total` still executes the real calculation. Try rewriting the design with an injected `FeePolicy` and compare test resilience.

### Exercise 7 — Overly Broad Matcher

Stub a spy via `doReturn(...).when(spy).load(anyString())`. Test a case where the SUT passes the wrong filename. What bug can the test hide? Propose a narrower matcher or specific arguments.

### Exercise 8 — Constructor with I/O

Suppose `LegacyDbClient`'s constructor opens a DB connection. Explain why `doReturn` cannot prevent the connection from happening on `new`. Propose how to introduce a `ConnectionFactory` or `OrderRepository` abstraction so unit tests never instantiate the real client.

### Exercise 9 — Classifying Unit and Integration Tests

For the three requirements "reads UTF-8 accurately," "computes totals without network," and "verifies the exact INSERT statement on the DB," choose among a mocked unit test, a `@TempDir` test, or a DB integration test. Explain which resources each category may access.

### Exercise 10 — Reviewing a Dangerous Test

Read the snippet:

~~~java
LegacyOrderStore spyStore = spy(new LegacyOrderStore());
when(spyStore.save(order)).thenReturn(42L);

service.place(order);
verify(spyStore).save(order);
~~~

List at least four potential risks: constructor I/O, DB write during stubbing, I/O from unstubbed methods, and verification not guaranteeing isolation. Rewrite the test using a mocked `OrderRepository` interface and appropriate `assertEquals` / `verify`.

## 17. Lesson Completion Checklist

- [ ] Understand that **spies run real methods by default** when unstubbed.
- [ ] Understand `when(spy.method())` can invoke real methods during the Arrange phase.
- [ ] Know `doReturn`, `doThrow`, `doAnswer`, and `doNothing` can avoid real methods during setup for stubbed calls.
- [ ] Do not mistake `doReturn` on one method for isolating the entire spy.
- [ ] Recognize risks from HTTP, JDBC, filesystem, constructors, and calls not matching matchers.
- [ ] Know a spy can hold a copy of state rather than always delegating to `original`.
- [ ] Use `@TempDir` when deliberately testing real filesystem behavior.
- [ ] Know how to isolate HTTP, DB, and file ports behind interfaces and constructor injection.
- [ ] Know how to keep the SUT real, mock collaborators, and avoid spying on the SUT directly unless needed.
- [ ] Choose in-memory fakes or pure objects when better suited than spies.
- [ ] Do not treat `verify` or `ArgumentCaptor` as proof that "no I/O occurred."
- [ ] Do not use `reset`, `clearInvocations`, or `lenient` to paper over spy side effects.
- [ ] Distinguish logic unit tests from integration/contract tests for real adapters.
- [ ] Write verifications aligned with the business contract, avoiding coupling to internal helpers.

**Key takeaway:** A Mockito spy is a tool for testing part of real behavior, not a resource isolation mechanism. Whenever a method might touch the network, database, or filesystem, **`when(spy.method())` can execute I/O right during setup**. `doReturn` and the `doXxx` APIs avoid that for stubbed calls, yet the safer unit test design is usually to **inject I/O ports and mock them**, allowing real SUT logic to run fast, deterministically, and free of unintended side effects.
