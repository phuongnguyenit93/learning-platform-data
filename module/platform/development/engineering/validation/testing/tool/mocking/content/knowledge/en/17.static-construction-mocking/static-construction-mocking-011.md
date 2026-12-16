# Replacing `static` or `new` with a Factory, Adapter, or Dependency Injection

In a Java unit test, Mockito works best when business logic runs on **real objects**, while I/O dependencies are replaced by mocks, stubs, or fakes. However, legacy code might call `PaymentSdk.charge(...)` directly, instantiate `new MailClient()` mid-method, or read `Instant.now()` itself. When that happens, tests struggle to inject fake responses, risk touching the network, and may depend on wall-clock time.

The long-term solution is usually not "being able to mock every static method and constructor", but **moving dependencies behind an explicit boundary**: dependency injection when a collaborator lives for the service's lifetime; a factory when objects must be created fresh per request; an adapter when wrapping a static SDK or hard-to-replace API. From there, unit tests stub ports, assert results, and verify meaningful side effects.

> Not every `static` or `new` call is bad. `Math.addExact(...)`, `Objects.requireNonNull(...)`, or `new ArrayList<>()` for pure data structures do not automatically need replacement. This lesson focuses on **external dependencies, nondeterminism, and object lifecycle** that make unit tests hard to isolate.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Identify `static`/`new` calls that create coupling to databases, HTTP, email, time, randomness, or resources.
2. Choose properly between **constructor injection**, **adapter**, and **factory** based on dependency responsibility and lifecycle.
3. Refactor a service that uses a static payment SDK, instantiates a mail client with `new`, and reads time directly.
4. Write Java 17 unit tests with JUnit 5 and Mockito for success paths, invalid inputs, and dependency failures.
5. Use `Clock.fixed(...)` and small interfaces for deterministic test results without mocking `Instant.now()`.
6. Use a factory when a service needs a **fresh instance each time** and constructor arguments are decided at runtime.
7. Understand that `mockStatic(...)` and `mockConstruction(...)` can help during transitions, yet do not replace dependency design.
8. Identify unit test vs. contract/integration test boundaries and avoid over-verifying implementation details.

## 2. The Problem Lies in Hidden Dependencies, Not Java Keywords

Compare two lines that both use `new`:

```java
List<String> labels = new ArrayList<>();
MailClient client = new MailClient();
```

If `ArrayList` simply holds data in memory, it is simple, fast, and deterministic. If `MailClient` opens an SMTP connection or reads production config itself, creating it inside a business method prevents tests from controlling side effects.

Similarly with `static`:

```java
long total = Math.addExact(subtotal, tax);
String transactionId = PaymentSdk.charge(orderId, subtotal);
```

`Math.addExact` is a pure operation, fine to call directly. `PaymentSdk.charge` may hit a real payment API and is bound by networking, authentication, timeouts, or global config.

| Call | Should it be extracted from the service to mock? | Reason |
| --- | --- | --- |
| `Math.max(a, b)` or `Math.addExact(a, b)` | Usually **no** | Pure, deterministic computation |
| `new BigDecimal("12.5")` | Usually **no** | Value object creation |
| `new ArrayList<>()` for a local variable | Usually **no** | Not I/O or a collaborator |
| `Instant.now()` in expiration logic | **Should control time** | Result changes depending on execution time |
| `UUID.randomUUID()` used as a business ID | **Should externalize ID source** if value needs asserting | Tests need predictable output |
| `PaymentSdk.charge(...)` | **Should have a port/adapter** | I/O, failures, cost, and connection secrets |
| `new MailClient().send(...)` | **Should have a port/adapter** | Uncontrolled lifecycle and real emails |
| `new PdfWriter(orderId)` per file export | **Consider a factory** | Per-request creation with dedicated state/resources |

**Screening question:** If this call can fail, needs a fake response, holds hidden state, or touches an external system, it is usually a **dependency to manage**, not merely a computation detail.

## 3. Legacy Example: Static SDK + `new` Client + Real Clock

Suppose existing code both charges payment and sends an email:

```java
import java.time.Instant;

record Order(String id, String email, long amountVnd) {}
record PaidReceipt(String orderId, String transactionId, Instant paidAt) {}

// Illustrative signatures representing an external SDK.
final class PaymentSdk {
    static String charge(String orderId, long amountVnd) {
        throw new UnsupportedOperationException("This is the payment API call site");
    }
}

final class MailClient {
    void send(String to, String subject, String body) {
        throw new UnsupportedOperationException("This is the email send call site");
    }
}

final class LegacyCheckoutService {
    PaidReceipt pay(Order order) {
        if (order == null || order.id() == null || order.id().isBlank()
                || order.email() == null || order.email().isBlank()
                || order.amountVnd() <= 0) {
            throw new IllegalArgumentException("Invalid order");
        }

        String transactionId =
                PaymentSdk.charge(order.id(), order.amountVnd());

        new MailClient().send(
                order.email(),
                "Order " + order.id() + " paid",
                "Transaction ID: " + transactionId
                        + "; Total: " + order.amountVnd() + " VND");

        return new PaidReceipt(
                order.id(), transactionId, Instant.now());
    }
}
```

`PaymentSdk` and `MailClient` in the snippet are **illustrative APIs**, whose methods throw `UnsupportedOperationException` to avoid hitting real systems if copied. In a real project, adapters call the real SDK with matching signatures; this is not a complete payment/email implementation.

The legacy code poses three testing risks:

1. **Static I/O:** tests cannot easily stub payment responses via ordinary dependency injection.
2. **Construction I/O:** every `pay(...)` call creates a `MailClient` directly, so tests cannot pass a mail mock in directly.
3. **Real clock:** `Instant.now()` varies by execution moment, making `paidAt` assertions nondeterministic.

Reading the source shows these three dependencies exist, yet when running unit tests a fourth issue remains: if an email error occurs **after the charge succeeds**, the code throws an error even though money may already have been collected. That is a **business error-handling policy**, which cannot be solved by any mocking technique alone.

## 4. Choose the Boundary Before Choosing Mockito Tools

Three design questions:

- **Does the service need behavior or object creation?** If it only needs "charge payment", inject `PaymentPort`. Do not let the service know `PaymentSdk` is static.
- **Must the instance be fresh on every call?** If it needs a per-request builder/session with its own state, a `create(requestId)` factory may be the right boundary. If the client is thread-safe and shared, inject the instance rather than creating an unnecessary factory.
- **Who owns the external API?** The adapter wraps SDK calls, translates types, and maps exceptions; the service only knows an interface expressed in domain terms.

```mermaid
flowchart LR
    T["JUnit test"] --> S["Real CheckoutService"]
    S --> P["PaymentPort"]
    S --> E["EmailPort"]
    S --> C["Clock"]
    P -. "In unit tests" .-> PM["PaymentPort mock"]
    E -. "In unit tests" .-> EM["EmailPort mock"]
    C -. "In unit tests" .-> CF["Clock.fixed"]
    P -. "In production" .-> PA["PaymentSdkAdapter"]
    E -. "In production" .-> EA["MailClientAdapter"]
    PA --> SDK["PaymentSdk static API"]
    EA --> MAIL["new MailClient()"]
```

Tests only need knowledge of `PaymentPort` and `EmailPort`. Production alone knows how to invoke the static SDK or instantiate concrete clients.

## 5. Step 1 — Define Ports and Domain Data

With Java 17, `record` fits immutable DTOs and equality assertions well:

```java
import java.time.Instant;

record Order(String id, String email, long amountVnd) {}
record ChargeResult(String transactionId) {}
record PaidReceipt(String orderId, String transactionId, Instant paidAt) {}

interface PaymentPort {
    ChargeResult charge(String orderId, long amountVnd);
}

interface EmailPort {
    void send(String recipient, String subject, String body);
}
```

The two interfaces express **what behavior the use case needs**, rather than mirroring an SDK library verbatim:

- `PaymentPort.charge(...)`: requests payment collection and returns a transaction ID.
- `EmailPort.send(...)`: requests sending a notification to a recipient.

They say nothing about HTTP, SMTP, client objects, or global config. Thus we can inject mocks for both interfaces in tests and real adapters in production.

**Note:** `record` makes data concise, not automatically valid. The service still validates non-blank fields and positive amounts, while adapters can validate SDK-specific constraints.

## 6. Step 2 — Constructor Injection and `Clock` for the Real Service

```java
import java.time.Clock;
import java.time.Instant;
import java.util.Objects;

final class CheckoutService {
    private final PaymentPort payments;
    private final EmailPort emails;
    private final Clock clock;

    CheckoutService(PaymentPort payments, EmailPort emails, Clock clock) {
        this.payments = Objects.requireNonNull(payments);
        this.emails = Objects.requireNonNull(emails);
        this.clock = Objects.requireNonNull(clock);
    }

    PaidReceipt pay(Order order) {
        if (order == null || order.id() == null || order.id().isBlank()
                || order.email() == null || order.email().isBlank()
                || order.amountVnd() <= 0) {
            throw new IllegalArgumentException("Invalid order");
        }

        ChargeResult charged =
                payments.charge(order.id(), order.amountVnd());

        if (charged == null
                || charged.transactionId() == null
                || charged.transactionId().isBlank()) {
            throw new IllegalStateException("Payment gateway returned no ID");
        }

        Instant paidAt = clock.instant();
        String subject = "Order " + order.id() + " paid";
        String body = "Transaction ID: " + charged.transactionId()
                + "; Total: " + order.amountVnd() + " VND";
        emails.send(order.email(), subject, body);

        return new PaidReceipt(order.id(), charged.transactionId(), paidAt);
    }
}
```

`CheckoutService` no longer calls `PaymentSdk`, `new MailClient()`, or `Instant.now()`. It simply requests behavior through ports and reads timestamps through `Clock`.

**Why use `Clock` instead of defining a custom `TimeProvider`?** Java already has `java.time.Clock`, supporting `Clock.systemUTC()` in production and `Clock.fixed(...)` in tests. There is no need to invent an extra abstraction when a standard API fits the need.

**Policy chosen in the example:** when payment throws an exception or returns an invalid ID, **do not send email**. If email throws an exception after payment succeeded, `pay(...)` also throws; the example does not automatically refund or retry. In a real system, design proper idempotency, retries, outboxes, or compensation; do not mistake this unit test for proof of distributed transaction safety.

## 7. Step 3 — JUnit 5 + Mockito Testing the Service with Fake Dependencies

This example is a **complete** test class for `CheckoutService`, using `MockitoExtension` to create two mocks and a fixed clock:

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.ArgumentMatchers.contains;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class CheckoutServiceTest {
    @Mock PaymentPort payments;
    @Mock EmailPort emails;

    private CheckoutService service;
    private Instant fixedTime;

    @BeforeEach
    void setUp() {
        fixedTime = Instant.parse("2026-06-01T09:00:00Z");
        Clock clock = Clock.fixed(fixedTime, ZoneOffset.UTC);
        service = new CheckoutService(payments, emails, clock);
    }

    private Order validOrder() {
        return new Order("O-7", "buyer@example.test", 250_000L);
    }

    @Test
    void successfulPaymentReturnsReceiptAndSendsExpectedNotification() {
        when(payments.charge("O-7", 250_000L))
                .thenReturn(new ChargeResult("TX-99"));

        PaidReceipt actual = service.pay(validOrder());

        assertEquals(new PaidReceipt("O-7", "TX-99", fixedTime), actual);
        verify(payments).charge("O-7", 250_000L);
        verify(emails).send(
                eq("buyer@example.test"),
                eq("Order O-7 paid"),
                contains("Transaction ID: TX-99"));
    }

    @Test
    void invalidInputDoesNotCallDependencies() {
        Order invalid = new Order("O-7", "buyer@example.test", 0L);

        assertThrows(IllegalArgumentException.class,
                () -> service.pay(invalid));

        verifyNoInteractions(payments, emails);
    }

    @Test
    void rejectedPaymentDoesNotSendEmail() {
        when(payments.charge("O-7", 250_000L))
                .thenThrow(new PaymentRejectedException("Declined"));

        assertThrows(PaymentRejectedException.class,
                () -> service.pay(validOrder()));

        verify(payments).charge("O-7", 250_000L);
        verifyNoInteractions(emails);
    }

    @Test
    void emptyTransactionIdDoesNotSendEmail() {
        when(payments.charge("O-7", 250_000L))
                .thenReturn(new ChargeResult(""));

        assertThrows(IllegalStateException.class,
                () -> service.pay(validOrder()));

        verifyNoInteractions(emails);
    }
}

final class PaymentRejectedException extends RuntimeException {
    PaymentRejectedException(String message) {
        super(message);
    }
}
```

### Why are these tests more trustworthy?

1. **Runs the real service:** does not mock `CheckoutService`; input validation, orchestration, and `PaidReceipt` creation all execute for real.
2. **Zero I/O:** mocks replace only the two outer boundary ports.
3. **Deterministic data:** transaction ID and timestamp are controlled by the test.
4. **Outcome assertions:** `assertEquals(...)` on the record protects the return value rather than only verifying methods were called.
5. **Purposeful verification:** verifies exact order ID/amount and recipient; body only needs to contain the critical transaction ID.
6. **Failure branches:** confirms no email is sent when payment fails.

In `verify(emails).send(...)`, because `contains(...)` is an argument matcher, the other two arguments must also use `eq(...)` matchers. If the entire body must match an exact contract, you can pass three string literals without matchers.

There is no need to call `verifyNoMoreInteractions(...)` in every test: adding valid metrics or logging later should not break tests if they are not part of the checked contract.

## 8. Step 4 — Adapters Keep `static` and `new` Calls at the System Edge

We can swap real implementations behind ports without touching `CheckoutService`:

```java
final class PaymentSdkAdapter implements PaymentPort {
    @Override
    public ChargeResult charge(String orderId, long amountVnd) {
        // Illustrative SDK API; real code maps requests/responses/exceptions.
        String transactionId = PaymentSdk.charge(orderId, amountVnd);
        return new ChargeResult(transactionId);
    }
}

final class MailClientAdapter implements EmailPort {
    @Override
    public void send(String recipient, String subject, String body) {
        new MailClient().send(recipient, subject, body);
    }
}
```

These are **adapters**: they translate `PaymentPort` calls to `PaymentSdk.charge` and `EmailPort` calls to `MailClient`. Inside the adapters, `static` and `new` still exist, yet they are no longer scattered through use cases.

Real adapters should handle meaningful concerns:

- Converting monetary types, request DTOs, and transaction IDs per SDK contract.
- Mapping SDK exceptions into application-meaningful error types.
- Managing timeouts, connections, authentication, cleanup, and retries per policy.
- Protecting sensitive data without logging payment cards or tokens.
- Being tested via **integration/contract** tests against an appropriate simulator or sandbox.

**Do not unit-test an adapter using a mock of `PaymentSdkAdapter` itself.** When the goal is confirming the SDK is called properly, test the adapter at its boundary. Unit tests on `CheckoutService` only verify the service interacts properly with `PaymentPort`.

## 9. Composition Root: Where `new` and Real Wiring Belong

An application must **instantiate objects** somewhere. Constructor injection does not ban `new`; it moves collaborator wiring to the *composition root*, such as `main`, a bootstrap class, or DI container configuration:

```java
import java.time.Clock;

public final class ApplicationBootstrap {
    public static CheckoutService createCheckoutService() {
        PaymentPort payments = new PaymentSdkAdapter();
        EmailPort emails = new MailClientAdapter();
        Clock clock = Clock.systemUTC();
        return new CheckoutService(payments, emails, clock);
    }
}
```

This example assumes the classes have suitable package/visibility access or are wired via an appropriate configuration module. In a real project, place them in appropriate Java files rather than pasting every snippet into one file.

Advantages:

- Unit tests instantiate `CheckoutService` directly with mocks and `Clock.fixed(...)`.
- Production instantiates the exact same class with real adapters and `Clock.systemUTC()`.
- The service does not look up an `ApplicationContext` or call `ServiceLocator.getPaymentClient()`—that is just another form of hidden dependency.
- You can swap SDKs/SMTP without modifying business logic.

Prefer **constructor** injection for required dependencies. Setter injection or service locators can leave a service in a half-initialized state, making tests harder to reason about.

## 10. When a Dependency Must Be Created Fresh Each Time: Choose a Factory

Constructor injection works well when a service only needs one reusable collaborator. But suppose every invoice needs a **stateful `InvoiceDraft`** tied to an invoice ID. Legacy code:

```java
String issue(String invoiceId, long amountVnd) {
    InvoiceDraft draft = new InvoiceDraft(invoiceId);
    draft.addLine("Total: " + amountVnd + " VND");
    return draft.render();
}
```

If `InvoiceDraft` is hard to initialize, wraps a complex PDF library, or holds per-request resources, service tests may want to control its creation. A suitable structure is:

```java
interface DraftPort {
    void addLine(String line);
    String render();
}

interface DraftFactory {
    DraftPort create(String invoiceId);
}

final class InvoiceService {
    private final DraftFactory drafts;

    InvoiceService(DraftFactory drafts) {
        this.drafts = java.util.Objects.requireNonNull(drafts);
    }

    String issue(String invoiceId, long amountVnd) {
        if (invoiceId == null || invoiceId.isBlank()
                || amountVnd <= 0) {
            throw new IllegalArgumentException("Invalid invoice");
        }

        DraftPort draft = drafts.create(invoiceId);
        draft.addLine("Total: " + amountVnd + " VND");
        return draft.render();
    }
}
```

The service only knows it **needs a new draft for the current `invoiceId`**, without knowing how constructors are called, which implementation is chosen, or how resources are initialized.

### Real factory creating new instances

```java
final class TextDraft implements DraftPort {
    private final StringBuilder text;

    TextDraft(String invoiceId) {
        text = new StringBuilder("Invoice " + invoiceId);
    }

    @Override
    public void addLine(String line) {
        text.append(System.lineSeparator()).append(line);
    }

    @Override
    public String render() {
        return text.toString();
    }
}

final class TextDraftFactory implements DraftFactory {
    @Override
    public DraftPort create(String invoiceId) {
        return new TextDraft(invoiceId);
    }
}
```

This factory creates a **new object per call**. The `TextDraft` example uses memory solely to illustrate lifecycle; in a case this simple, instantiating `new TextDraft(...)` directly and testing with the real instance may be more appropriate. Factories earn their keep when construction truly needs separation: resources, implementation selection, dynamic configuration, or substitution in orchestration tests.

## 11. Unit Tests for a Factory-Using Service

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

class InvoiceServiceTest {

    @Test
    void createsDraftByInvoiceIdAndReturnsRenderedContent() {
        DraftFactory factory = mock(DraftFactory.class);
        DraftPort draft = mock(DraftPort.class);
        InvoiceService service = new InvoiceService(factory);

        when(factory.create("INV-42")).thenReturn(draft);
        when(draft.render()).thenReturn("PDF-TEXT-42");

        String actual = service.issue("INV-42", 250_000L);

        assertEquals("PDF-TEXT-42", actual);
        verify(factory).create("INV-42");
        verify(draft).addLine("Total: 250000 VND");
        verify(draft).render();
    }

    @Test
    void invalidInputDoesNotCreateDraft() {
        DraftFactory factory = mock(DraftFactory.class);
        InvoiceService service = new InvoiceService(factory);

        assertThrows(IllegalArgumentException.class,
                () -> service.issue("INV-42", 0));

        verifyNoInteractions(factory);
    }
}
```

No Mockito static mocking or constructor mocking is required. When this test runs:

1. The real `InvoiceService` validates the input.
2. `factory.create("INV-42")` returns the fake draft configured by the test.
3. `draft.addLine(...)` is a side effect recorded on the mock.
4. `draft.render()` returns the fake string; the real service returns that result to the caller.

**Limitation:** the test above verifies how the service **orchestrates the factory/draft**; it does not prove `TextDraft` or a PDF library renders properly. Test `TextDraft` separately with real objects or integration tests if I/O is involved.

Do not use `InOrder` to freeze every detail if ordering between independent calls is not contractual. In this case, `render()` must be called after adding lines **if** the draft holds order-dependent state; when that ordering must be protected, tests can use `InOrder` selectively. Do not force ordering with unrelated audit/metric operations.

## 12. How Does a Factory Differ from an Adapter and Dependency Injection?

| Criterion | Dependency injection | Adapter | Factory |
| --- | --- | --- | --- |
| Question solved | "Who supplies dependencies to the service?" | "How are calls translated across an external API?" | "Who creates a fresh instance per context?" |
| Typical interface | `PaymentPort`, `EmailPort` | `PaymentSdkAdapter implements PaymentPort` | `DraftFactory.create(id)` |
| Lifecycle | Can use long-lived instances | Often bound to external ports, manages clients | Creates a new instance per request |
| Where Mockito fits | Inject `@Mock PaymentPort` | Service unit tests mock port; adapter tested separately | Stub `factory.create(...)` to return mock product |
| Trap | Injecting every value object, creating too many abstractions | Pass-through adapter that resolves no meaningful coupling | Factory with no lifecycle reason, turning into a service locator |

These three techniques **are not mutually exclusive**. `InvoiceService` uses constructor injection to receive `DraftFactory`; the factory implementation might construct an adapter wrapping a PDF library. `CheckoutService` receives `PaymentPort` via DI; the production implementation of the port is an adapter calling the static SDK.

Choose according to the dependency's nature: **needed behavior** → port/DI; **external API integration** → adapter; **context-specific instance creation** → factory.

## 13. Other Nondeterministic Data Sources: Time, IDs, and Configuration

### 13.1. Time

Instead of:

```java
if (Instant.now().isAfter(expiredAt)) {
    throw new IllegalStateException("Expired");
}
```

use `Clock`:

```java
final class ExpiryPolicy {
    private final java.time.Clock clock;

    ExpiryPolicy(java.time.Clock clock) {
        this.clock = clock;
    }

    boolean isExpired(java.time.Instant expiredAt) {
        return !clock.instant().isBefore(expiredAt);
    }
}
```

Boundary test:

```java
Instant now = Instant.parse("2026-06-01T09:00:00Z");
Clock fixed = Clock.fixed(now, java.time.ZoneOffset.UTC);

ExpiryPolicy policy = new ExpiryPolicy(fixed);
assertTrue(policy.isExpired(now));
assertFalse(policy.isExpired(now.plusSeconds(1)));
```

This example uses JUnit assertions (`assertTrue`, `assertFalse`), **needing no Mockito** because it is pure logic plus a controlled clock.

### 13.2. Random IDs

If a service calls `UUID.randomUUID()` to generate an ID that must appear in an event, you can inject:

```java
interface IdGenerator {
    String newId();
}

final class UuidIdGenerator implements IdGenerator {
    @Override
    public String newId() {
        return java.util.UUID.randomUUID().toString();
    }
}
```

In tests, stub `when(ids.newId()).thenReturn("ID-42")` and assert the output/event contains `ID-42`. Production uses `UuidIdGenerator`. If a random ID **does not** affect what the test needs to protect, do not create an abstraction just to replace every random call.

### 13.3. Configuration and feature flags

Replace `System.getenv("FEATURE_X")` or `GlobalConfig.get(...)` inside business methods with an immutable config object or an injected `FeatureFlags` port. Unit tests select conditions per scenario without mutating global environment variables or system properties that cause parallel tests to interfere with each other.

## 14. When Refactoring Isn't Possible Yet: `mockStatic` and `mockConstruction` as a Bridge

Mockito has scoped APIs to mock static methods and construction in supported versions/mock makers/environments. They can be helpful for legacy code that is hard to change immediately, yet should be treated as a **controlled transitional solution**, not the default design.

### 14.1. `mockStatic` with `try-with-resources`

```java
import org.mockito.MockedStatic;

import static org.mockito.Mockito.mockStatic;

try (MockedStatic<PaymentSdk> sdk = mockStatic(PaymentSdk.class)) {
    sdk.when(() -> PaymentSdk.charge("O-7", 250_000L))
            .thenReturn("TX-99");

    // Run legacy service inside this scope.
    // charge("O-7", 250_000L) response is mocked.

    sdk.verify(() -> PaymentSdk.charge("O-7", 250_000L));
}
```

This is an illustrative snippet; `sdk.verify(...)` only succeeds after an actual matching call occurs inside the scope. Static mocks must be **closed promptly**; `try-with-resources` limits mock state leaks between tests.

### 14.2. `mockConstruction` with `try-with-resources`

```java
import org.mockito.MockedConstruction;

import static org.mockito.Mockito.mockConstruction;

try (MockedConstruction<MailClient> created =
             mockConstruction(MailClient.class)) {

    // Each new MailClient() in scope and on the applicable thread
    // returns a mock instance instead of a real client.

    // After legacy code actually creates a MailClient:
    // MailClient first = created.constructed().get(0);
    // verify(first).send("buyer@example.test", "...", "...");
}
```

`constructed()` returns the list of mocks created in the scope. Accessing `get(0)` must happen **after** the code has constructed at least one object; otherwise it throws an index error, not a Mockito error.

### 14.3. Complete legacy example using both mock scopes

With `LegacyCheckoutService` from section 3 (and without asserting `Instant.now()` exactly):

```java
import org.junit.jupiter.api.Test;
import org.mockito.MockedConstruction;
import org.mockito.MockedStatic;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.mockito.Mockito.mockConstruction;
import static org.mockito.Mockito.mockStatic;
import static org.mockito.Mockito.verify;

class LegacyCheckoutServiceTest {
    @Test
    void interceptsStaticAndNewWithinTestScope() {
        try (MockedStatic<PaymentSdk> payment = mockStatic(PaymentSdk.class);
             MockedConstruction<MailClient> mail =
                     mockConstruction(MailClient.class)) {

            payment.when(() -> PaymentSdk.charge("O-7", 250_000L))
                    .thenReturn("TX-99");

            PaidReceipt actual = new LegacyCheckoutService().pay(
                    new Order("O-7", "buyer@example.test", 250_000L));

            assertEquals("O-7", actual.orderId());
            assertEquals("TX-99", actual.transactionId());
            assertNotNull(actual.paidAt());

            payment.verify(() -> PaymentSdk.charge("O-7", 250_000L));
            assertEquals(1, mail.constructed().size());
            verify(mail.constructed().get(0)).send(
                    "buyer@example.test",
                    "Order O-7 paid",
                    "Transaction ID: TX-99; Total: 250000 VND");
        }
    }
}
```

This snippet illustrates **syntax and scope boundaries**, not a test to keep forever. It still knows `PaymentSdk`, `MailClient`, and how the service uses constructors, meaning it is tied to the old implementation. Tests for the refactored `CheckoutService` need to know none of those details.

**Important note:** scoped static/constructor mocking in Mockito is bound to the **triggering thread**. Do not assume a scope opened on the test thread automatically applies to worker threads, executors, or asynchronous callbacks. These APIs also depend on the active mock maker and JDK; when errors occur, read the root cause and check configuration rather than flipping flags indiscriminately.

## 15. Comparing Both Testing Approaches Before and After Refactoring

| Criterion | Keep `static`/`new` and intercept | Port + DI / factory / adapter |
| --- | --- | --- |
| SUT test depends on SDK name | Yes | No |
| Test knows concrete constructor of mail client | Yes | No |
| Clock can be fixed with standard API | Requires code change or extra mocking | Inject `Clock.fixed(...)` |
| Mock scope easily affected across threads | Requires great care | Mock instance injected per test |
| Still need adapter tests against real SDK | Still needed | Still needed |
| Switching implementation from SMTP to queue | Legacy test may need edits | Service test usually unchanged |
| Value when dealing with unmodifiable legacy code | High if used temporarily within bounds | Highest for long-term design |
| Overengineering risk | Fewer abstractions, yet high coupling | Possible if creating ports/factories for pure math |

A sensible workflow for legacy code is **writing narrowly scoped characterization tests**, then incrementally introducing seams, migrating the service to ports, and removing interception tests once equivalent behavioral tests are in place.

## 16. Refactoring Step by Step Without Losing Behavior

You do not have to rewrite the entire project at once. You can migrate gradually:

1. **List side effects** inside the method: charging, sending email, reading time, saving files, generating IDs.
2. **Separate I/O from pure logic.** Keep arithmetic, validation, and value objects inside the service where appropriate.
3. **Add a small interface around the static SDK** (e.g., `PaymentPort`) along with an adapter calling the current SDK.
4. **Add constructor injection** so tests can pass mocked ports and the composition root passes real adapters.
5. **Move complex client instantiation** into an adapter or factory, depending on lifecycle.
6. **Replace wall-clock time with `Clock`** and random ID generation with `IdGenerator` if needed.
7. **Add tests for success/failure branches**: assert outcomes and verify key side effects.
8. **Test adapters separately** using integration/contract tests in a controlled environment.
9. **Gradually drop static/constructor interception** from business tests once no longer needed.

Good refactoring reduces the number of places that know about the SDK, rather than merely renaming `PaymentSdk.charge(...)` into another static helper that still relies on global state.

## 17. Common Errors and Anti-Patterns

| Symptom | Cause | Remedy |
| --- | --- | --- |
| Unit test accidentally calls real API | Service directly invokes static SDK or `new`s client | Inject port; tests use mocks; test adapter separately |
| Test fails due to nanosecond timestamp mismatch | Using `Instant.now()` | Inject `Clock.fixed(...)` or pass `Instant` |
| Static mock has no effect inside `CompletableFuture` | Scope is bound to the mock-creating thread | Avoid as primary design; use DI that flows with execution |
| Mockito constructor mocking sees zero objects | Object created outside scope/thread or never created | Check timing and thread; prefer a factory |
| `verifyNoInteractions(...)` fails after adding valid metrics | Test forbids interactions too broadly | Only guard side effects forbidden by the contract |
| Test only verifies mock returns stubbed data | Real SUT not run or business assertions missing | Run real service; assert outputs and error branches |
| Creating a factory for `new BigDecimal(...)` | Abstraction has no lifecycle purpose | Keep direct construction of pure value objects |
| Using a service locator inside business methods | Dependencies remain hidden behind another API | Constructor injection with explicit dependencies |
| Factory always returns the same stateful instance | Violates per-call fresh instance requirement | Factory creates new product and manages lifecycle |
| Adapter catches and swallows exceptions | Loses success/failure semantics | Map exceptions clearly; define retry and compensation |
| Refactoring breaks tests because a helper was renamed | Tests locked onto implementation structure | Test outcomes and behavioral boundaries, not internal methods |
| Mocking every class, including domain/value objects | Tests drift away from real logic | Use real objects for pure logic; mock I/O |

### Traps related to test cost and accuracy

A green test after swapping `PaymentSdk` for `PaymentPort` **does not prove** the adapter collected real money, that retries are safe, or that emails reached inboxes. It proves the **service requested behavior with the right parameters and handled the stubbed responses**. SDK/network properties require a higher-level test layer.

When encountering wrong-amount bugs, never "fix" a test with `anyLong()` just to make stubbing match. Use `verify(payments).charge(orderId, expectedAmount)` or assert the payment command if the exact amount belongs to the contract.

## 18. Quick Decision Criteria

| Circumstance | Usually appropriate choice |
| --- | --- |
| A service needs payment/email ports across multiple calls | Constructor injection of interface/port |
| External library only exposes static methods | Adapter implementing port, calling static inside |
| A client needs one-time configuration at startup | Create in composition root and inject into adapter/service |
| Each request needs a new session/builder/writer | Inject a factory creating per-request instances |
| Need a fixed point in time during tests | Inject `Clock`; use `Clock.fixed` |
| Need predictable IDs during tests | Inject `IdGenerator` source or pass ID |
| Pure math via `Math` and immutable DTO creation | Keep direct `static`/`new` calls |
| Legacy code unmodifiable yet needs protective tests before refactor | Use scoped `mockStatic`/`mockConstruction` temporarily, closing scopes cleanly |
| Replaced dependencies yet tests remain overly complex | Re-examine port boundaries, mock count, and whether abstractions are needed |

A good dependency has a **clear role, clear lifecycle, and ability to be supplied from outside**. That is what keeps Mockito a simple tool rather than carrying most of the test architecture.

## 19. Practice Exercises

Consider an e-ticket issuance system:

```java
// Illustrative legacy code, no real SDK implementation:
final class LegacyTicketService {
    String issue(String eventId, String buyerEmail) {
        String ticketId = TicketSdk.generate(eventId);
        new TicketMailer().send(buyerEmail, ticketId);
        return ticketId;
    }
}
```

`TicketSdk` and `TicketMailer` are **hypothetical** external dependencies in this exercise. Design ports/adapters and unit tests as follows:

1. Create `TicketIdPort` with `generate(eventId)` and `TicketEmailPort` with `send(email, ticketId)`.
2. Refactor `TicketService` to accept both ports via constructor, validate `eventId`/`buyerEmail`, generate the ID, and send the email.
3. Write a JUnit 5/Mockito success test: stub ID `"T-42"`, assert output, and verify exact event ID, email, and ticket ID.
4. Write a test where ID generation throws an exception: assert the exception and `verifyNoInteractions(ticketEmails)`.
5. Write a test for blank inputs: call neither port.
6. Write adapters for `TicketSdk.generate(...)` and `TicketMailer`; only the adapters know about static/`new` calls. Explain why service unit tests need no static mocking.
7. If each ticket needs a stateful `TicketPdfWriter` created with `ticketId`, design `TicketPdfWriterFactory.create(ticketId)` and test that the service passes the exact ID to the factory.
8. Evaluate a case where you should **not** create a factory: if `new TicketSummary(ticketId, eventId)` just builds an immutable record, tests can use the real object.

### Self-check questions

- Why does constructor injection not eliminate the `new` keyword from the entire application?
- How does an adapter differ from a factory in responsibility?
- When obtaining current time, why is `Clock.fixed(...)` usually clearer than mocking `Instant.now()`?
- When is `mockConstruction` valuable as a transitional measure?
- If payment succeeds yet email fails, does replacing `static`/`new` with ports **automatically** resolve that business problem?
- Why does `verify(paymentPort).charge(...)` not prove the bank collected real funds?

## 20. Summary

**Replacing `static` or `new` with a factory, adapter, or dependency injection** turns hidden dependencies into controllable boundaries. `PaymentPort` and `EmailPort` allow unit tests to mock I/O adapters; `Clock` makes time deterministic; factories handle creating **fresh instances per request**.

You do not need to eliminate every static method or constructor. Keep pure logic and simple value objects intact, separate I/O and side effects at the boundary, run the **real service** in unit tests, assert results, and verify interactions just enough. `mockStatic`/`mockConstruction` still have a place when dealing with hard-to-modify legacy code, yet should stay narrowly scoped and never tie business tests long-term to specific SDK or constructor structures.

The ultimate goal is **tests with deterministic outcomes, zero real infrastructure access, high sensitivity to business bugs, and resilience to refactoring**, not using as many Mockito features as possible.
