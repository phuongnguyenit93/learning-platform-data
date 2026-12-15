# Test Doubles and Controlling External Dependencies in Java 27

In the **Testing and Quality** chapter of the **Java 27** track, a reliable test must verify **business behavior** without accidentally sending real emails, charging customers, waiting on external networks, or depending on system time. To achieve that, we need a clear **boundary between the code under test and external collaborators**, then controlled replacement of certain collaborators with **test doubles**.

*Test double* is the umbrella term for an object substituted in place of a real collaborator during testing. The common kinds are **dummy**, **stub**, **fake**, **spy**, and **mock**. The core point is not picking a mocking framework, but designing systems with clean dependency boundaries, choosing the right level of isolation, and still having tests that verify how the system interacts with real services.

This lesson uses Java features that remain current in Java 27: `interface`, `record`, constructor injection, `java.time.Clock`, `java.net.http.HttpClient`, `java.util.concurrent`, and current **JUnit Jupiter**. The main code samples use plain Java so they can be understood and run without frameworks; JUnit examples are presented separately.

> **Principle:** test doubles make tests **fast, deterministic, and safe**; they **do not prove** that a real database, HTTP API, or payment system behaves identically. Those differences require contract tests and integration tests.

## 1. The Problem: Business Logic Accidentally Depending on the Outside World

Suppose a service reminds customers to pay invoices:

```java
class ReminderService {
    void sendReminder(String invoiceId) {
        // Query real database.
        // Read system clock.
        // Call real email API.
        // Update database state.
    }
}
```

If a test calls this service directly, a single run could:

- Send notifications to real people or incur API charges.
- Run slowly or fail due to DNS, TLS, network issues, quotas, or service maintenance.
- Produce different outcomes across runs because of `Instant.now()`.
- Be polluted by data from other tests or staging environments.
- Make it hard to reproduce an email failure at one exact step.
- Mutate a database shared with other components.

Meanwhile, the logic we actually want to verify is often small: **send a reminder only when an invoice is due and not yet reminded; mark it as sent only if sending succeeds**.

Instead of simulating the entire Internet, we route operations outside core business logic through **interfaces owned by the application**.

```text
                  REMINDER SERVICE
                  (logic to test)
                         |
        +----------------+------------------+
        |                |                  |
        v                v                  v
    InvoiceStore    Notifier            Clock
        |                |                  |
  Production:         Production:        Production:
  SQL/JDBC            Email API          systemUTC()
        |                |                  |
  Test:               Test:             Test:
  FakeStore           Spy/Stub          fixed()
```

Here `Clock` is already a built-in JDK abstraction, so there is no need to invent a custom `TimeProvider` just to return the current time.

## 2. Identifying the Boundary Between SUT and Collaborators

The **System Under Test (SUT)** is the component or behavior being verified. A **Collaborator** is a component called by the SUT to carry out its work.

In the example:

- SUT: the logic inside `ReminderService`.
- Collaborators: invoice store (`InvoiceStore`), notification channel (`Notifier`), time source (`Clock`).
- Key outputs: whether to send, marked status, delivery count.
- Error cases to test: missing record from store, notification failure, timestamps before/after due time.

Not every collaborator needs replacing. An immutable `record`, a `List`, or pure Java functions without I/O should normally be used **directly** in tests. Replacing everything with mocks turns the test into a check of a script programmed inside the mocks themselves.

### 2.1. Dependencies That Commonly Cause Nondeterminism

| Dependency | Source of Variability | Control Boundary |
| --- | --- | --- |
| Clock | Real time, timezone, date rollovers | `Clock`/`InstantSource` |
| Network/HTTP | Latency, timeouts, 4xx/5xx errors, redirects | HTTP gateway/transport adapter |
| Database | Schema, transactions, isolation, shared data | Repository port and real-DB integration tests |
| Filesystem | Permissions, paths, existing files, disk space | File store abstraction or test temp directories |
| Email/SMS/payment | Side effects, quotas, customer data | Gateway port + fake/spy, sandbox integration |
| Random/UUID | Different value every run | `Supplier<UUID>` or ID-generation abstraction |
| Executor/async | Scheduling and race conditions | Task submission seam, suitable latches/futures/schedulers |
| Environment | Environment variables, secrets, locale | Injected configuration and isolated fixtures |
| Cache | Shared state, TTL, eviction | Cache abstraction + time/contract tests |

**Note:** having I/O does not automatically mandate mocking. If you can use a temporary file or a test-managed loopback server, running against the real subsystem at small scale often provides stronger real-world evidence.

## 3. Five Types of Test Doubles: Dummy, Stub, Fake, Spy, Mock

This terminology is widely known from Gerard Meszaros and Martin Fowler's classification:

| Type | Purpose | Example |
| --- | --- | --- |
| **Dummy** | Fills a required parameter that the test never uses | Object never called in the branch under test |
| **Stub** | Returns canned answers or exceptions | Repository returning `Optional.empty()` or gateway returning HTTP 503 |
| **Fake** | Working implementation that takes shortcuts compared to production | Repository stored in a `HashMap` instead of a database |
| **Spy** | Records calls or side effects for later inspection | Recording a list of "sent" emails |
| **Mock** | Has pre-declared interaction expectations verified by the test | Expecting `charge()` exactly once with specific arguments |

In everyday conversation, "mock" is sometimes used loosely for any test double. Distinguishing them accurately answers an essential question: **is the test checking resulting state or checking interactions?**

### 3.1. State Verification vs. Behavior Verification

**State verification** checks outcomes after execution:

```java
// After sending the reminder, the invoice is marked as sent.
assertTrue(store.find("INV-1").orElseThrow().sent());
```

**Behavior verification** checks interactions between the SUT and collaborators:

```java
// Exactly one notification was sent.
assertEquals(1, notifier.deliveries().size());
```

Both styles can be combined. Verify only interactions that are **contractually meaningful**: how many times a side effect occurs, the recipient, payment details, or not charging after validation fails. Avoid asserting every internal helper call in sequence when that order does not matter to the business domain.

## 4. Dummy: Filling a Slot Without Being Used

Suppose a method takes an `AuditSink`, while the test exercises an early-return branch before auditing happens.

```java
interface AuditSink {
    void record(String event);
}

// Used as a dummy in a test only when this branch MUST NOT invoke audit.
AuditSink unusedAudit = event -> {
    throw new AssertionError("Audit must not be called here");
};
```

A dummy can be a minimal no-op object or a **throwing implementation** to catch unexpected usage. Avoid passing `null` indiscriminately: `null` may fail for reasons unrelated to the behavior under test and does not reflect the real contract.

When a parameter goes unused across many tests, it may be a sign that the class has too many responsibilities; consider splitting dependencies by role.

## 5. Stub: Returning Arranged Answers

A stub supplies **controlled responses** from a dependency without implementing its full logic.

```java
import java.util.Optional;

interface UserDirectory {
    Optional<String> emailOf(String userId);
}

UserDirectory found = userId ->
    Optional.of("customer@example.invalid");

UserDirectory notFound = userId ->
    Optional.empty();
```

Both branches can be tested without spinning up a real database. If a method declares checked exceptions, a stub can also be configured to throw the matching exception type; if the signature declares no checked exceptions, do not force an `IOException` that violates the contract.

### 5.1. Stubs Help Reproduce Rare Failures

```java
interface ExchangeRateGateway {
    double currentRate(String currency);
}

ExchangeRateGateway unavailable = currency -> {
    throw new IllegalStateException("Simulated rate service outage");
};
```

The test controls the exact failure moment instead of disabling networking or waiting for a live outage. However, if the production gateway wraps exceptions differently in reality, an integration test must verify the exception mapping from the real adapter to the port's contract.

**Never build stubs returning unrealistic data and conclude the business logic is sound.** Stubs must respect the interface's basic invariants; invalid data should be deliberate test cases.

## 6. Fake: A Stateful Implementation Simpler Than Production

A fake repository storing data in memory:

```java
import java.util.HashMap;
import java.util.Map;
import java.util.Optional;

interface ProductStore {
    Optional<String> findName(String id);
    void save(String id, String name);
}

final class FakeProductStore implements ProductStore {
    private final Map<String, String> values = new HashMap<>();

    @Override
    public Optional<String> findName(String id) {
        return Optional.ofNullable(values.get(id));
    }

    @Override
    public void save(String id, String name) {
        values.put(id, name);
    }
}
```

It can be reused across many tests and lets you inspect **post-operation state**, yet it is not equivalent to a real database.

### 6.1. Behaviors Fakes Commonly Fail to Reproduce

| Contract to Verify | How an In-Memory Fake Can Differ from Production |
| --- | --- |
| Unique constraints | `HashMap.put` overwrites instead of rejecting |
| Transactions/rollback | No real commit/rollback semantics |
| Isolation and concurrency | `HashMap` is not thread-safe |
| Query ordering | Order can differ if unspecified |
| SQL NULL, collation, timezone | Rules differ from Java object semantics |
| Pagination | Fakes can get offset/limit wrong |
| Generated IDs | Fakes use counters instead of DB sequences |
| Optimistic locking | Missing version checks/compare-and-update |
| Serialization | Does not exercise real JSON or DB mapping |
| Network failures | In-memory operations usually succeed instantaneously |

Do not turn a fake into **a second database system reimplemented in Java**. When the contract depends on real database features, write integration tests against that database engine, such as via Testcontainers.

## 7. Spy and Mock: Observing Important Interactions

A spy records calls without typically **sending anything outside**.

```java
import java.util.ArrayList;
import java.util.List;

interface Mailer {
    void send(String recipient, String body);
}

final class RecordingMailer implements Mailer {
    record Delivery(String recipient, String body) { }

    private final List<Delivery> sent = new ArrayList<>();

    @Override
    public void send(String recipient, String body) {
        sent.add(new Delivery(recipient, body));
    }

    List<Delivery> deliveries() {
        return List.copyOf(sent);
    }
}
```

The test can verify that `deliveries()` contains exactly one email for the right recipient. This is a **hand-written spy**; no Mockito needed.

### 7.1. Mocks with Explicit Expectations

In Mockito or similar frameworks, a mock can be configured and verified:

```java
// Illustrative example when the test project already includes Mockito.
import static org.mockito.Mockito.*;
import static org.mockito.ArgumentMatchers.*;

Mailer mailer = mock(Mailer.class);

mailer.send("customer@example.invalid", "Reminder");
verify(mailer, times(1))
    .send(eq("customer@example.invalid"), eq("Reminder"));
```

The point of this snippet is to **illustrate interaction expectations**. Place Mockito usage inside a proper test class or method—`import` statements cannot go inside a Java method body.

Mockito speeds up creating doubles, yet it is **optional** in Java 27. Often a clear hand-written fake or spy with zero bytecode instrumentation dependencies suffices.

### 7.2. When Must You Verify "Was Never Called"?

For payments or irreversible side effects, *not calling* is a critical requirement:

```java
// If the order is invalid, the payment gateway must not charge.
verify(paymentGateway, never()).charge(any());
```

However, do not turn every test into "every helper was called once" when call counts and order are not part of the contract. Such tests break on internal refactorings even while business behavior stays correct.

## 8. Creating Substitution Seams via Dependency Inversion

Production code should depend on **contracts** controlled by the application rather than being locked into a specific SDK class:

```java
interface PaymentGateway {
    Receipt charge(PaymentRequest request);
}

record PaymentRequest(String orderId, long cents) { }
record Receipt(String providerReference) { }
```

Real adapter:

```java
final class RemotePaymentGateway implements PaymentGateway {
    private final PaymentSdk sdk;

    RemotePaymentGateway(PaymentSdk sdk) {
        this.sdk = sdk;
    }

    @Override
    public Receipt charge(PaymentRequest request) {
        // Translate request/domain types to the SDK contract.
        // Handle errors and return a Receipt.
        throw new UnsupportedOperationException("Adapter sketch");
    }
}
```

`PaymentSdk` is a placeholder name for a third-party dependency; this is an **architectural sketch**, not code that compiles without the SDK. The standalone runnable example below uses only interfaces and classes defined in the same file.

### 8.1. Constructor Injection Is the Simplest Option

```java
final class CheckoutService {
    private final PaymentGateway gateway;

    CheckoutService(PaymentGateway gateway) {
        this.gateway = java.util.Objects.requireNonNull(gateway);
    }

    Receipt checkout(PaymentRequest request) {
        return gateway.charge(request);
    }
}
```

In production:

```java
// CheckoutService service = new CheckoutService(realPaymentGateway);
```

In tests:

```java
PaymentGateway fakeGateway = request -> new Receipt("TEST-REF-42");
CheckoutService service = new CheckoutService(fakeGateway);
```

**You do not need a dependency injection framework** just to practice constructor injection. Frameworks can help in large multi-component apps, yet the core design principle remains separating contracts from implementations.

## 9. Complete Example: An Independently Testable Payment Reminder Service

Illustrative scenario:

- Look up an invoice by ID.
- If not yet due or already reminded, do not send again.
- If due and not yet sent, invoke `Notifier`.
- Mark as sent only after the notifier call returns successfully.

Data is modeled using an immutable `record`; `Clock.fixed` controls time; repository and notifier are supplied via interfaces.

Save the complete program as `ReminderExample.java` when practicing:

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Optional;

public final class ReminderExample {
    public record Invoice(
        String id,
        String email,
        Instant dueAt,
        boolean sent
    ) {
        public Invoice {
            Objects.requireNonNull(id, "id");
            Objects.requireNonNull(email, "email");
            Objects.requireNonNull(dueAt, "dueAt");
        }
    }

    public interface InvoiceStore {
        Optional<Invoice> find(String id);
        void markSent(String id);
    }

    public interface Notifier {
        void send(String recipient, String body);
    }

    public static final class ReminderService {
        private final InvoiceStore store;
        private final Notifier notifier;
        private final Clock clock;

        public ReminderService(
                InvoiceStore store,
                Notifier notifier,
                Clock clock) {
            this.store = Objects.requireNonNull(store);
            this.notifier = Objects.requireNonNull(notifier);
            this.clock = Objects.requireNonNull(clock);
        }

        public boolean sendIfDue(String id) {
            Invoice invoice = store.find(id).orElseThrow(
                () -> new IllegalArgumentException("Unknown invoice: " + id)
            );

            if (invoice.sent() || clock.instant().isBefore(invoice.dueAt())) {
                return false;
            }

            notifier.send(
                invoice.email(),
                "Reminder for invoice " + invoice.id()
            );

            store.markSent(invoice.id());
            return true;
        }
    }

    // In-memory fake for testing logic.
    public static final class FakeInvoiceStore implements InvoiceStore {
        private final Map<String, Invoice> data = new HashMap<>();

        public void put(Invoice invoice) {
            data.put(invoice.id(), invoice);
        }

        @Override
        public Optional<Invoice> find(String id) {
            return Optional.ofNullable(data.get(id));
        }

        @Override
        public void markSent(String id) {
            Invoice current = data.get(id);
            if (current == null) {
                throw new IllegalArgumentException("Unknown invoice: " + id);
            }
            data.put(id, new Invoice(
                current.id(),
                current.email(),
                current.dueAt(),
                true
            ));
        }
    }

    // Spy recording calls without sending real emails.
    public static final class RecordingNotifier implements Notifier {
        public record Delivery(String recipient, String body) { }

        private final List<Delivery> deliveries = new ArrayList<>();

        @Override
        public void send(String recipient, String body) {
            deliveries.add(new Delivery(recipient, body));
        }

        public List<Delivery> deliveries() {
            return List.copyOf(deliveries);
        }
    }

    public static void main(String[] args) {
        Clock fixedClock = Clock.fixed(
            Instant.parse("2026-11-27T00:00:00Z"),
            ZoneOffset.UTC
        );

        var store = new FakeInvoiceStore();
        store.put(new Invoice(
            "INV-1",
            "customer@example.invalid",
            Instant.parse("2026-11-26T00:00:00Z"),
            false
        ));

        var notifier = new RecordingNotifier();
        var service = new ReminderService(store, notifier, fixedClock);

        if (!service.sendIfDue("INV-1")) {
            throw new AssertionError("Expected reminder");
        }
        if (service.sendIfDue("INV-1")) {
            throw new AssertionError("Reminder must not be repeated");
        }
        if (notifier.deliveries().size() != 1) {
            throw new AssertionError("Expected exactly one notification");
        }
        if (!store.find("INV-1").orElseThrow().sent()) {
            throw new AssertionError("Invoice not marked as sent");
        }

        System.out.println("Reminder checks passed");
    }
}
```

Run without JUnit or Mockito:

```text
javac ReminderExample.java
java ReminderExample
```

Output:

```text
Reminder checks passed
```

### 9.1. Why Is This Example Valuable for Testability?

- `ReminderService` does not know whether the repository uses JDBC or a `HashMap`.
- `Notifier` does not know which email provider is used.
- `Clock` does not depend on real wall-clock time.
- `FakeInvoiceStore` lets tests set exact input states.
- `RecordingNotifier` observes side effects without sending emails.
- Each test can instantiate its **own fixture**; no singleton fake or shared database is needed.
- Business code runs for real; only external boundaries are substituted.

### 9.2. Design Limitations of the Example

This example teaches testability; it is **not a production exactly-once notification architecture**.

If two concurrent requests read the same invoice before either marks it sent, both can call `Notifier` and trigger duplicate emails. If a notification is sent and `store.markSent()` then fails, a retry could send again.

Production systems typically address this with transactions/outbox tables, idempotency keys, concurrency-controlled state transitions, or coordination protocols; **a single-threaded in-memory fake cannot test those guarantees**.

## 10. Writing JUnit Jupiter Tests for the Same Use Case

The `ReminderExample` classes above are plain Java. In a project configured with **JUnit Jupiter**, you can write `ReminderExampleTest.java`:

```java
import org.junit.jupiter.api.Test;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;

import static org.junit.jupiter.api.Assertions.*;

class ReminderExampleTest {
    private static Clock fixedClock() {
        return Clock.fixed(
            Instant.parse("2026-11-27T00:00:00Z"),
            ZoneOffset.UTC
        );
    }

    @Test
    void sendsOnlyOnceWhenInvoiceIsDue() {
        var store = new ReminderExample.FakeInvoiceStore();
        store.put(new ReminderExample.Invoice(
            "INV-42",
            "customer@example.invalid",
            Instant.parse("2026-11-26T00:00:00Z"),
            false
        ));

        var notifier = new ReminderExample.RecordingNotifier();
        var service = new ReminderExample.ReminderService(
            store, notifier, fixedClock()
        );

        assertTrue(service.sendIfDue("INV-42"));
        assertFalse(service.sendIfDue("INV-42"));
        assertTrue(store.find("INV-42").orElseThrow().sent());
        assertEquals(1, notifier.deliveries().size());
        assertEquals(
            "customer@example.invalid",
            notifier.deliveries().getFirst().recipient()
        );
    }

    @Test
    void doesNotSendBeforeDueTime() {
        var store = new ReminderExample.FakeInvoiceStore();
        store.put(new ReminderExample.Invoice(
            "INV-FUTURE",
            "customer@example.invalid",
            Instant.parse("2026-11-28T00:00:00Z"),
            false
        ));
        var notifier = new ReminderExample.RecordingNotifier();
        var service = new ReminderExample.ReminderService(
            store, notifier, fixedClock()
        );

        assertFalse(service.sendIfDue("INV-FUTURE"));
        assertTrue(notifier.deliveries().isEmpty());
        assertFalse(store.find("INV-FUTURE").orElseThrow().sent());
    }

    @Test
    void doesNotMarkSentWhenNotificationFails() {
        var store = new ReminderExample.FakeInvoiceStore();
        store.put(new ReminderExample.Invoice(
            "INV-FAIL",
            "customer@example.invalid",
            Instant.parse("2026-11-26T00:00:00Z"),
            false
        ));

        ReminderExample.Notifier failing = (recipient, body) -> {
            throw new IllegalStateException("Simulated provider failure");
        };
        var service = new ReminderExample.ReminderService(
            store, failing, fixedClock()
        );

        assertThrows(
            IllegalStateException.class,
            () -> service.sendIfDue("INV-FAIL")
        );
        assertFalse(store.find("INV-FAIL").orElseThrow().sent());
    }
}
```

**To run:** place the code in your project's source/test directories and declare the JUnit Jupiter + test engine dependencies in your build tool. Current JUnit versions use the `org.junit.jupiter.api` package; this lesson does not hardcode one artifact version here to avoid prescribing a setup incompatible with your project's build.

**Note:** `List.getFirst()` was introduced in Java 21, so it is valid in Java 27. Older JDKs require another accessor, though this lesson's scope is Java 27.

### 10.1. Naming Tests After Behavior

Names such as `doesNotMarkSentWhenNotificationFails()` describe the contract far better than `testReminderServiceMethod3()`.

A test should clearly answer:

1. **Given:** what state is prepared?
2. **When:** what business operation is invoked?
3. **Then:** what outcome or side effect must hold?

Writing "Given/When/Then" comments in every test is optional; readability of the fixture and assertions matters more than ceremony.

## 11. Controlling Time Without Calling `Thread.sleep()`

Testing expiration, TTL, deadlines, or promo end dates with `Instant.now()` can fail when crossing midnight, switching timezones, or running on slow CI machines.

Java provides `Clock.fixed`:

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;

Clock clock = Clock.fixed(
    Instant.parse("2026-11-27T08:00:00Z"),
    ZoneOffset.UTC
);

Instant observed = clock.instant();
// observed is always 2026-11-27T08:00:00Z.
```

You can use `Clock.offset(base, duration)` to simulate another point in time:

```java
import java.time.Duration;

Clock tomorrow = Clock.offset(clock, Duration.ofDays(1));
```

### 11.1. Testing Boundary Points

For `expiresAt`, test:
- One nanosecond/millisecond before due, matching business precision.
- Exactly at due time.
- Past due time.
- Day-rollover boundaries in the defined timezone.
- `Duration.ZERO` or already-elapsed deadlines if allowed by the API.

**Do not treat `Clock.fixed` as a scheduler.** It only supplies a fixed instant when code calls `clock.instant()`. It does not wake tasks, complete `CompletableFuture` instances, or replace real timeouts in network APIs.

### 11.2. When to Use `InstantSource`?

`java.time.InstantSource` is an interface in modern JDKs implemented by `Clock`. If a service only needs an **instant** and not a timezone, it can depend on `InstantSource` instead of `Clock` for a narrower contract.

```java
import java.time.InstantSource;

final class TimestampService {
    private final InstantSource source;

    TimestampService(InstantSource source) {
        this.source = source;
    }

    String currentInstant() {
        return source.instant().toString();
    }
}
```

No need to build a custom abstraction when the JDK already provides a contract that fits.

## 12. Randomness and IDs: Right-Sized Control Boundaries

For business IDs:

```java
import java.util.UUID;
import java.util.function.Supplier;

final class IdService {
    private final Supplier<UUID> newId;

    IdService(Supplier<UUID> newId) {
        this.newId = newId;
    }

    String allocate() {
        return newId.get().toString();
    }
}
```

Production:

```java
IdService service = new IdService(UUID::randomUUID);
```

Test:

```java
UUID expected = UUID.fromString(
    "00000000-0000-0000-0000-000000000042"
);
IdService service = new IdService(() -> expected);

if (!service.allocate().equals(expected.toString())) {
    throw new AssertionError();
}
```

Inject randomness only when its output **genuinely affects test determinism**. For cryptography, never let a predictable test double become the **key/nonce generator in production**. Fixed test vectors are valid in isolated tests, but must never weaken runtime security.

## 13. HTTP: Mock at the Boundary or Use a Local Server?

`HttpClient` in `java.net.http` is a rich JDK API handling HTTP versions, TLS, redirects, timeouts, body subscriptions, and lifecycles. Unit tests should not pretend to reimplement all of `HttpClient`.

A more testable design:

```java
interface CatalogGateway {
    ProductInfo load(String id);
}

record ProductInfo(String id, String name) { }

final class ProductService {
    private final CatalogGateway gateway;

    ProductService(CatalogGateway gateway) {
        this.gateway = gateway;
    }

    String title(String id) {
        return gateway.load(id).name();
    }
}
```

Unit test:

```java
CatalogGateway stub = id -> new ProductInfo(id, "Java 27");
ProductService service = new ProductService(stub);

if (!service.title("P-42").equals("Java 27")) {
    throw new AssertionError();
}
```

**The real `CatalogGateway` adapter** will be responsible for building `HttpRequest`, calling `HttpClient.send`, checking status codes, parsing JSON, and translating transport errors into the gateway contract. Domain-layer unit tests should not care which options `HttpRequest.Builder` sets; that belongs in **adapter/integration tests**.

### 13.1. When to Use an HTTP Test Server?

When the goal is testing actual **HTTP mapping**, you can run a local server on an OS-assigned ephemeral port:

```text
Test process
    |
    | Real HttpClient
    v
Loopback HTTP server (ephemeral port)
    |
    +-- returns 200 + valid JSON
    +-- returns 404 / 429 / 500
    +-- returns malformed body
    +-- tests headers / redirects / controlled timeouts
```

The JDK module `jdk.httpserver` provides `com.sun.net.httpserver.HttpServer`, useful for simple tests. Larger projects may use HTTP stubbing libraries like WireMock or MockWebServer, while managing dependency versions and recognizing they do not replace integration tests against real APIs.

Never rely on a fixed port like `8080` or the Internet in regular unit tests; avoid port collisions during parallel execution.

### 13.2. Stubbing HTTP Responses Does Not Prove the Parser Works

A stub at `CatalogGateway` bypasses both networking and JSON parsing. Thus `ProductService.title()` passing **does not prove** the adapter handles `Content-Type`, `429`, empty bodies, or evolving schemas. You must test the adapter separately using an HTTP stub server or contract verification.

## 14. Databases: Fake Repositories vs. In-Memory Databases

Three common options:

| Approach | Fidelity to Production | Purpose |
| --- | --- | --- |
| `Map`-backed fake repository | Low for transaction/SQL semantics | Very fast verification of business logic |
| Embedded/in-memory database | Exercises SQL/JDBC, though engine/schema may differ | Lightweight integration tests when compatible |
| Real database in a test container | High fidelity for engine and protocol | Verifying migrations, constraints, queries, transactions |

An in-memory database is **not automatically equivalent to PostgreSQL, MySQL, or Oracle**. Collations, isolation levels, JSON support, indexes, generated columns, and SQL dialects can differ.

### 14.1. Testcontainers in Integration Testing

**Testcontainers for Java** can spin up containerized services for tests, such as the exact database engine used in production. Container tests carry startup cost and require a container runtime, so do not turn **every unit test** into a container test.

Real integration tests should verify:
- Schema migrations apply cleanly.
- Unique constraints and foreign keys are enforced.
- Transactions roll back on exceptions.
- Queries return the right rows and pagination has deterministic ordering.
- Timestamp, timezone, precision, and `NULL` mapping.
- Concurrency/optimistic locking when logic depends on it.
- Connection pool acquisition and resource release.

**Never share a production database for tests.** Test fixtures must be isolated, cleaned up deliberately, use dedicated credentials, and never touch live data.

## 15. Contract Tests: Keeping Fakes and Adapters Aligned

A fake can let unit tests pass because it is **too permissive**. In such cases, define the shared behavior that every implementation of a port must satisfy.

Example contract for `InvoiceStore`:

```text
1. find(id) returns empty if no record exists.
2. After saving fixture INV-1, find("INV-1") returns the exact data.
3. markSent("INV-1") causes find("INV-1").sent() to become true.
4. markSent(nonexistent id) raises an error per the documented contract.
5. If a concurrency contract exists, verify corresponding atomicity/isolation.
```

A contract test suite can be executed against:
- `FakeInvoiceStore`.
- `JdbcInvoiceStore` on a real test database.
- Any new implementation of the same interface.

**Yet you cannot assume a fake matches a database just because both pass four simple tests.** The contract must cover the semantics the business actually relies on, especially transactions, error mapping, and concurrency.

### 15.1. Consumer-Driven Contracts for HTTP Services

In microservices, *consumer-driven contract testing* confirms that requests/responses expected by a client are honored by the provider. Tools like Pact support this workflow, though the critical requirement remains **verifying the contract against the real provider or a provider-managed environment**.

A JSON fixture invented by the client alone **is not proof** that the provider actually returns that JSON. Provider participation or a properly enforced contract artifact is required.

## 16. Async and Virtual Threads: Deterministic Tests Instead of `sleep`

In asynchronous code, calling `Thread.sleep(100)` and asserting that a callback must have run is an anti-pattern: slow CI runners fail randomly, while fast machines hide races.

Use explicit synchronization:

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;

CompletableFuture<String> result = new CompletableFuture<>();

// A test double can complete the future immediately:
result.complete("OK");

String actual = result.get(1, TimeUnit.SECONDS);
if (!actual.equals("OK")) {
    throw new AssertionError(actual);
}
```

When steps must occur in a specific order, `CountDownLatch`, `CyclicBarrier`, `Phaser`, or framework-provided task coordination fits far better than guessing a `sleep` duration.

### 16.1. Testing Cancellation and Timeouts

Pre-completing a `CompletableFuture` tests the happy path, but does not verify how code handles **pending requests** or cancellation.

Cases to test:

1. Dependency completes normally.
2. Dependency completes exceptionally.
3. Dependency never completes; code enforces the deadline properly.
4. Caller cancels the request; cleanup runs.
5. Late results arriving after timeout produce no unwanted side effects.

**`orTimeout` and an HTTP request timeout are not the same contract.** A future timeout does not guarantee that underlying I/O or external side effects were cancelled.

### 16.2. Recording Spies in Concurrency Tests Must Be Thread-Safe

`RecordingNotifier` uses `ArrayList` in the single-threaded example. If multiple virtual threads call `send` concurrently, that class is **not thread-safe**.

Use an appropriate synchronized collection or record into a concurrent queue:

```java
import java.util.concurrent.ConcurrentLinkedQueue;

final class ConcurrentRecordingMailer implements Mailer {
    private final ConcurrentLinkedQueue<String> recipients =
        new ConcurrentLinkedQueue<>();

    @Override
    public void send(String recipient, String body) {
        recipients.add(recipient);
    }

    int recordedCount() {
        return recipients.size();
    }
}
```

A concurrent collection alone does not make the whole test deterministic: the test must still **await completion of all tasks** before asserting, and decide whether ordering is a requirement.

## 17. Filesystem: Temporary Files Are Usually Better Than Fake Filesystems

When testing real file-handling logic, tests can use a temporary directory:

```java
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.charset.StandardCharsets;

Path dir = Files.createTempDirectory("invoice-test-");

try {
    Path file = dir.resolve("input.txt");
    Files.writeString(
        file, "hello", StandardCharsets.UTF_8
    );

    String content = Files.readString(
        file, StandardCharsets.UTF_8
    );
    if (!content.equals("hello")) {
        throw new AssertionError();
    }
} finally {
    // Must clean up files created by the test.
    // In this example, delete the file first, then the directory.
}
```

The snippet above shows file setup with cleanup left as a comment. In real tests, **do not leave temporary files behind**:

```java
Path dir = Files.createTempDirectory("invoice-test-");
Path file = dir.resolve("input.txt");

try {
    Files.writeString(file, "hello", StandardCharsets.UTF_8);
    if (!Files.readString(file, StandardCharsets.UTF_8).equals("hello")) {
        throw new AssertionError();
    }
} finally {
    Files.deleteIfExists(file);
    Files.deleteIfExists(dir);
}
```

In JUnit Jupiter, `@TempDir` manages a temporary directory for the test and avoids manual cleanup:

```java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;
import java.nio.file.Path;

class FileExampleTest {
    @TempDir
    Path tempDir;

    @Test
    void writesFile() throws Exception {
        Path file = tempDir.resolve("data.txt");
        java.nio.file.Files.writeString(file, "data");
        // assert file content...
    }
}
```

Do not hardcode user paths, do not delete entire directories recklessly, and do not share a single file path across tests running in parallel.

## 18. Managing Setup, Teardown, and Resources

If a test double opens resources or a test starts a real service, **ownership and cleanup** must remain explicit.

| Resource | Required Cleanup |
| --- | --- |
| JDBC `Connection` / `ResultSet` | `try-with-resources` |
| Short-lived HTTP client | `HttpClient.close()` per lifecycle |
| HTTP test server | `stop()` when test finishes |
| Executor | `shutdown`/`close` and bounded await |
| Test container | Stop/cleanup via Testcontainers lifecycle |
| Temp files | `@TempDir` or controlled deletion |
| Static test doubles | Reset or avoid shared state |
| Environment/system properties | Restore previous values after test |

A passing test that leaks threads, ports, connections, or file locks can cause **subsequent tests to fail**. Test isolation covers **resource lifecycles**, not just resetting object state.

### 18.1. `@BeforeEach` and `@AfterEach`

JUnit Jupiter provides lifecycle callbacks for per-test setup and cleanup. Prefer short inline fixtures inside tests when that improves readability. When resources implement `AutoCloseable`, use `try-with-resources` or suitable extensions rather than writing elaborate cleanup logic.

### 18.2. Do Not Rely on Implicit Test Ordering

Never let test B depend on test A having stored an invoice in a shared fake. An independent test must run reliably:
- Standalone.
- In any order.
- Repeated multiple times.
- In parallel when the suite allows it and fixtures are designed safely.

## 19. Mocking Frameworks: Convenient but Limited

Frameworks like Mockito let you generate stubs/mocks from interfaces or classes via a concise API. In Java 27, however, be cautious with techniques relying on **bytecode instrumentation**, dynamic agent attachment, static/final mocking, and strong JPMS encapsulation.

Practical guidelines:

- Prefer mocking at **interface boundaries** instead of reaching into private internals.
- Avoid mocking `String`, `List`, value objects, or entire domain entities.
- Avoid widespread static mocking to mask hard-coded dependencies.
- If a test tool requires a Java agent, check its version documentation and test JVM configuration; do not assume all JDKs/vendors allow implicit attachment identically.
- Do not sprinkle `--add-opens` everywhere to bypass encapsulation; configure module/test integration deliberately.
- Never embed real secrets in mock arguments, snapshots, or assertion outputs.

**Not every `final` method is "untestable."** Code can usually still be tested via public APIs and dependency seams. The aim is testing behavior, not breaking encapsulation at any cost.

## 20. How Test Doubles Can Create False Confidence

A unit test looking only at stubs/fakes can pass while production breaks:

```text
Unit test
    Service -> FakeStore
    FakeStore.find("42") -> returns right away
    => PASS

Production
    Service -> SQL adapter
    SQL query uses wrong column name
    => FAIL
```

Or:

```text
Unit test
    Stub HTTP response: {"amount": 1200}
    => PASS

Production
    Provider changes schema, returns {"amount": "1200"}
    => parse/mapping FAIL
```

A healthy testing pyramid spans multiple layers:

| Level | What Runs for Real? | What Can Be Replaced? |
| --- | --- | --- |
| Unit test | SUT logic, models, validation | DB/network/time/payment |
| Component test | Multiple services/adapters in-process | Selected external systems |
| Integration test | Adapters + real test database/HTTP server | External upstreams or production credentials |
| Contract test | Consumer/provider or repository contracts | Selected execution environments |
| End-to-end test | Business flow across multiple components | Minimized; still avoid dangerous real side effects |

There is no mandatory fixed ratio like "90% mocks, 10% real." Choose based on business risk, implementation cost, suite speed, and where fakes diverge most easily from production.

## 21. Distinguishing Flaky Tests from Business Defects

A **flaky test** is a test that can pass or fail on the same code/data due to uncontrolled variables.

Common causes:

- Using `sleep` to wait for async events.
- Assuming current time/locale/timezone.
- Fixed ports or shared temporary files.
- Shared database/Redis across tests.
- Tests depending on execution order.
- Unstable real network services.
- Data races inside the fake/spy itself.
- Test timeouts too tight for CI load.
- Tests leaving lingering threads or processes after finishing.

### 21.1. Never Fix Flaky Tests with Infinite Retries

Retrying a failed test may gather extra diagnostic data, but it does not make the test deterministic. Record:
- Seed/input data.
- Thread/task IDs and timestamps.
- Test fixture and dependency versions.
- Call stack/cause.
- Sufficient logs/traces without exposing secrets.
- Reproduction steps and race conditions.

Once the root cause is found, fix synchronization, ownership, test setup, or dependency boundaries. Do not raise timeouts indefinitely to mask a deadlock.

## 22. Choosing a Test Double Based on the Question Being Asked

| Test Question | Preferred Choice |
| --- | --- |
| "Does the service handle a missing user?" | Stub returning `Optional.empty()` |
| "After the operation, is invoice state right?" | Stateful fake store or test-DB repository |
| "Was an email sent once to the right person?" | Recording spy or expectation mock |
| "Are charges skipped when validation fails?" | Mock/spy verifying **no side effect** |
| "Does SQL enforce the unique constraint?" | Real DB in an integration test |
| "Does the HTTP adapter handle 429 and timeouts?" | Local HTTP server / stub server |
| "Does the JSON parser handle real schemas?" | Payload fixtures + provider contract |
| "Is business logic right at hour boundaries?" | `Clock.fixed`, `Clock.offset` |
| "Do two tasks race?" | Latch/barrier + thread-safe fake when needed; concurrency integration |
| "Does the real email provider accept our request?" | Sandbox provider or authorized integration |
| "Do DB migrations run on the production engine?" | Testcontainers or matching DB environment |
| "Do UI and services coordinate properly?" | End-to-end in an isolated environment |

### 22.1. Try Checking Outputs Before Checking Interactions

Whenever a business requirement can be expressed as **state or return values**, tests tend to survive refactoring better. Verify interactions when the interaction itself is the contract, especially **external side effects** or non-duplication guarantees.

A good test fails on **behavioral regressions**, not every time an implementation detail changes.

## 23. Common Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| SUT `new`s every DB/HTTP client itself | Hard to substitute, unit tests hit I/O | Constructor injection, ports/adapters |
| Mocking every `record`/collection | Tests verify mocks instead of real logic | Use real value objects |
| Fake store lacks unique/transaction rules production relies on | False positives during testing | Contract tests + DB integration |
| Sharing a singleton fake suite-wide | Order-dependent state leaks | Fresh fixture per test |
| Using `Instant.now()` in boundary-sensitive logic | Nondeterminism, flaky CI | Inject `Clock` or `InstantSource` |
| Using `Thread.sleep` to await async work | Races, differs on fast/slow runners | Futures/latches and explicit deadlines |
| Spy using `ArrayList` under multi-thread calls | Data races / erratic errors | Concurrent queue + await completion |
| Mocking static/native/JDK internals for every case | Tight coupling, agent/JPMS dependency | Design seams at API boundaries |
| Asserting every internal helper invocation | Tests break on harmless refactors | Verify outcomes + key interactions |
| Treating HTTP stubs as provider contracts | Mismatches real API | Contract/provider integration tests |
| Sending real emails/payments in unit tests | Unwanted side effects and risk | Stubs/spies, sandbox integrations |
| Using production/shared DB for tests | Data corruption or flaky tests | Isolated DB/container + cleanup |
| Ignoring retries, timeouts, cancellation | Real error paths untested | Inject failures, check deadlines/lifecycle |
| Passing tests leave executors/ports/files open | Later tests fail, CI hangs | `try-with-resources`, teardown |
| Passing `null` dummies everywhere | `NullPointerException` masks other bugs | Contract-compliant dummy or throwing impl |
| Trusting mocks to prove exactly-once side effects | Mocks miss retries/crashes/real concurrency | Outbox/idempotency and integration concurrency |
| Not testing `markSent` failure after `send` | Duplicate reminders on retry | Analyze consistency and transaction boundaries |

## 24. Checklist for Java 27 Projects

Before concluding a module is well-tested, verify:

1. [ ] Are the SUT and external dependencies separated by clear, controllable boundaries?
2. [ ] Are real objects used for pure logic and immutable values instead of mocking everything?
3. [ ] Is each dependency replaced with a dummy/stub/fake/spy/mock **matching the test goal**?
4. [ ] Are clocks, random IDs, and configs injected when they affect test results?
5. [ ] Are happy paths, missing-data paths, errors, and boundaries tested?
6. [ ] Are "must not happen" side effects verified when requests are invalid?
7. [ ] Are fake contracts and limitations documented?
8. [ ] Do real SQL/transaction/JSON/HTTP behaviors have integration/contract tests?
9. [ ] Are real emails/payments/network calls completely absent outside authorized test scopes?
10. [ ] Do async tests use explicit synchronization instead of arbitrary `sleep` calls?
11. [ ] Are test doubles and fixtures safe if the suite runs in parallel?
12. [ ] Are resources cleaned up and shared static mutable state avoided?
13. [ ] Are tests independent of execution order, timezones, user accounts, or external data?
14. [ ] Are interaction assertions tied to business contracts?
15. [ ] Do fast unit tests run frequently and integration tests run in suitable environments?
16. [ ] Are secrets, logs, and sensitive data controlled in test reports?
17. [ ] If using Mockito/JUnit, do dependencies and JVM test configs fit Java 27?
18. [ ] When a test fails, does the output provide enough details to reproduce without guessing?

**Remember:** a test double **is not the goal of testing**; it is a tool for controlling the parts of the world a test does not want to depend on. Good testing keeps **real logic** in the middle, substitutes external boundaries deliberately, and validates where fakes fall short using contract and integration tests.

## References

- [Martin Fowler — Test Double](https://martinfowler.com/bliki/TestDouble.html): dummy, fake, stub, spy, and mock terminology after Gerard Meszaros.
- [Martin Fowler — Mocks Aren't Stubs](https://martinfowler.com/articles/mocksArentStubs.html): state verification vs. behavior verification.
- [JUnit User Guide — JUnit Jupiter](https://docs.junit.org/current/user-guide/): `@Test`, assertions, lifecycle, and parameterized tests.
- [JUnit 6 — Overview](https://docs.junit.org/6.0.2/overview): Jupiter/Platform model and current Java runtime requirements.
- [Java SE 27 API — `Clock`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/time/Clock.html): `Clock.fixed`, `Clock.offset`, and time injection.
- [Java SE 27 API — `InstantSource`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/time/InstantSource.html): substitutable instant source.
- [Java SE 27 API — `CompletableFuture`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/CompletableFuture.html): completing futures and async error handling.
- [Java SE 27 API — `HttpClient`](https://docs.oracle.com/en/java/javase/27/docs/api/java.net.http/java/net/http/HttpClient.html): real HTTP adapter and lifecycle.
- [Java SE 27 API — `HttpServer` (JDK)](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpServer.html): loopback HTTP server for integration testing.
- [Java SE 27 API — `Files`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/file/Files.html): real filesystem handling with test directories.
- [Mockito — Documentation](https://site.mockito.org/): mocking framework and verification.
- [Testcontainers for Java — Documentation](https://java.testcontainers.org/): integration tests with real containerized databases and services.
- [Pact — Documentation](https://docs.pact.io/): consumer-driven contract testing for services.
