# Designing Dependency Substitution Points When Testing Requires Them

## 1. Why Does Dependency Substitutability Relate to Code Quality?

A function can be algorithmically correct yet very hard to test if every call connects to a real database, reads system time, sends emails, or depends on server configuration. When tests pass intermittently, maintainers easily miss regression bugs; when incidents cannot be reproduced, operators also struggle to find root causes.

In the `CODE_QUALITY_FUNDAMENTALS` module, the goal is to **understand the properties that determine whether source code is reliable, understandable, and easy to change**. Under the **Testability** chapter, this lesson focuses on **designing dependency substitution points when testing requires them**: creating boundaries clear enough to swap a hard-to-control component for a controllable one, while still protecting the operating contract of the real system.

Consider an overdue-invoice payment reminder feature. To test "at the exact due timestamp," we need to control the clock. To ensure reminders are not sent for paid invoices, we need to observe send calls without sending real emails. To test invoice-read failures, we need to simulate repository errors without breaking the production database.

A supportive design helps tests answer concrete questions:

- Given the same inputs and simulated time, is the result repeatable?
- When a dependency returns an error or no data, how does business logic handle it?
- Before determining the outcome, does the system accidentally execute side effects?
- When swapping storage or service providers, do business tests remain useful?
- Do we need many interfaces and factories to test, or simply passing a value or a dependency object?

**The goal is not "making everything mockable."** The goal is testing critical behaviors reliably, quickly, and with bug-catching power, while keeping production design understandable.

## 2. What Is a "Substitution Point" and How Does It Differ from a Mock?

A **dependency substitution point** (*seam*) is a place where you can change or choose a collaborator, data source, or dependent behavior without rewriting the logic under test. In Java, a seam is typically a parameter, a constructor-injected dependency, an interface, a time object, or an adapter at an infrastructure boundary.

Example:

```java
// Hard to control time in tests.
boolean isExpired(Instant deadline) {
    return !Instant.now().isBefore(deadline);
}

// Timestamp controllable without mocks.
boolean isExpired(Instant deadline, Instant now) {
    return !now.isBefore(deadline);
}
```

In the second version, the `now` parameter is a point allowing tests to pass any instant. **There is no need to create an interface** just to replace `Instant.now()` in a pure comparison.

Distinguish three concepts:

| Concept | Meaning | Example |
| --- | --- | --- |
| **Dependency** | An object, value, or service affecting behavior | Clock, repository, HTTP client |
| **Seam** | A boundary enabling control/substitution of a dependency | Constructor taking `Clock`; service taking `InvoiceRepository` |
| **Test double** | An object substituted for a dependency in a test environment | In-memory fake repository; spy recording send requests |

A seam is not synonymous with a **mock**. A mock is just one kind of test double, typically used to verify an expected interaction. You can use a seam with a fake, stub, spy, real test-environment implementation, or simply a fixed timestamp value.

**Dependency injection (DI)** is a common way to supply dependencies from outside; it can establish useful seams, yet does not require a DI framework. Plain Java constructors suffice for many problems.

## 3. Identifying Dependencies That Make Testing Hard to Control

Not every dependency needs substitution. Prioritize sources causing **non-determinism, side effects, high cost, or hard-to-reproduce failures**.

| Dependency | Sign in Code | Testing Difficulty | Possible Substitution Point |
| --- | --- | --- | --- |
| Clock | `Instant.now()`, `System.currentTimeMillis()` | Tests vary with time of run; expiry boundaries hard to repeat | `Instant now`, `Clock` |
| Database | Service runs SQL directly, opens connections | Slow, requires data and environment | Repository/port with fake implementation or test database |
| HTTP / external service | Instantiates client and calls API inline | Unstable network, usage costs, hard-to-control responses | Gateway/adapter following a domain contract |
| Email / message broker | Sends immediately inside function | Tests trigger real side effects or require a broker | `NotificationGateway`, recording sender |
| Random and ID generation | `UUID.randomUUID()`, hidden random generators | Cannot proactively pick values to test | `Supplier<UUID>` or `IdGenerator` when justified |
| Config / environment | `System.getenv()` across methods | Results vary by machine or test order | Immutable config object passed via constructor |
| Filesystem | Reads/writes default real paths | May overwrite data, depends on permissions | Path parameter, temp directory, or storage port |
| Scheduler / threads | `Thread.sleep()`, hidden thread creation | Slow tests and race conditions | Controllable executor/clock, tests using sync signals |
| Global state | Mutable `static`, hidden singletons | Tests interfere with each other | Instance-owned state with explicit lifecycle |

### 3.1. Use the Lowest-Cost Effective Substitution Level

There is no reason to create `CurrentTimeProviderFactory` when passing `Instant now` suffices. Conversely, a payment-gateway dependency usually needs a **named contract** to distinguish succeeded, declined, and uncertain-due-to-timeout outcomes.

A practical selection sequence:

1. **Does a pure value express it?** Pass `Instant`, `Duration`, `BigDecimal`, or immutable config.
2. **Is there a standard Java type?** `Clock`, `Path`, `Executor`, or `Supplier<T>` may already suffice.
3. **Is there a genuine infrastructure or business boundary?** Consider interfaces like `PaymentGateway`, `InvoiceRepository`, `NotificationGateway`.
4. **Do we need to simulate and verify an external protocol?** Use adapter integration/contract tests, not just unit tests with mocks.
5. **Does adding an abstraction hurt readability more than it helps?** If so, try separating pure logic from I/O first.

## 4. Designing Dependency Boundaries from Business Toward Infrastructure

A useful boundary keeps business logic knowing only **what behavior it needs**, without knowing **which SDK, URL, database table, or vendor syntax performs it**.

Example of an invoice-reminder service:

```mermaid
flowchart LR
    A[InvoiceReminderService] --> B[InvoiceRepository]
    A --> C[ReminderGateway]
    A --> D[Clock]
    B -. Real impl .-> E[(Database)]
    C -. Real adapter .-> F[Email / Queue API]
    B -. In test .-> G[Fake repository]
    C -. In test .-> H[Recording sender]
    D -. In test .-> I[Clock.fixed]
```

The call contract between the service and interfaces is shaped by **the service's needs**. Consequently, the service does not instantiate database or HTTP clients inside processing methods. When swapping email providers, edits concentrate in the adapter; invoice-reminder rule tests remain meaningful.

This applies *dependency inversion* pragmatically without mandating a full multi-tier architecture. Most importantly, **boundaries reflect real responsibilities**, rather than creating interfaces just because every class "must have an interface."

### 4.1. Naming Contracts in Business Terms

```java
interface InvoiceRepository {
    Optional<Invoice> findById(String invoiceId);
}

interface ReminderGateway {
    void enqueueReminder(Invoice invoice);
}
```

The name `enqueueReminder` conveys a different meaning than `sendEmailAndWaitForDelivery`. If the sender only confirms **durable acceptance** into a queue, the service status should not claim "email reached inbox." Result semantics depend on the **actual point of commitment**.

An interface returning `Object` with `execute(Map<String, Object>)` might be easy to mock, yet hides the contract and forces callers to cast. Substitutability has no value if bought at the cost of no longer understanding behavior.

### 4.2. Passing Dependencies from Outside, Avoiding Internal Construction

```java
// Hard to substitute: service hardcodes how connections are made.
public InvoiceReminderService() {
    this.repository = new SqlInvoiceRepository("jdbc:...");
    this.gateway = new RealEmailClient(...);
}
```

A better construction supplies dependencies at the **composition root** (where the application wires components together):

```java
// Conceptual pattern: concrete adapters are created at startup layer.
var service = new InvoiceReminderService(
        sqlInvoiceRepository,
        queueReminderGateway,
        Clock.systemUTC());
```

The wiring snippet above is an architectural illustration, not a standalone program. The service can be constructed in plain Java or via a DI framework. Testability does not come from a framework's name; it comes from **dependencies being explicitly managed and controllable at startup**.

## 5. Complete Java 17 Example: Overdue Invoice Reminders

### 5.1. Assumed Business Contract

To have a verifiable problem, we state clearly:

- An invoice has an ID, recipient ID, payment due timestamp, and paid flag.
- Missing invoice → `NOT_FOUND`.
- Already paid invoice → `ALREADY_PAID`; do not send reminder.
- Invoice not yet due → `NOT_DUE`; do not send reminder.
- Unpaid invoice **at or past due timestamp** → ask gateway to enqueue a reminder.
- Gateway returns normally per contract **durably enqueued** → `QUEUED`; this does not yet guarantee the email reached the recipient.
- If the gateway throws, the service must not falsely return `QUEUED`. On timeout, delivery status at the receiver may be indeterminate; production needs separate handling.

This is a **lesson contract**, not a universal default for every billing system.

### 5.2. Service Code Free of Direct Database or System Clock Dependencies

Place the Java 17+ snippet below in `InvoiceReminderService.java`:

```java
import java.time.Clock;
import java.time.Instant;
import java.util.Objects;
import java.util.Optional;

public final class InvoiceReminderService {
    public record Invoice(
            String invoiceId,
            String recipientId,
            Instant dueAt,
            boolean paid) {

        public Invoice {
            if (invoiceId == null || invoiceId.isBlank()) {
                throw new IllegalArgumentException("invoiceId must not be blank");
            }
            if (recipientId == null || recipientId.isBlank()) {
                throw new IllegalArgumentException("recipientId must not be blank");
            }
            Objects.requireNonNull(dueAt, "dueAt");
        }
    }

    public interface InvoiceRepository {
        // Optional.empty() means solely that the invoice was not found.
        // Infrastructure errors must not be turned into Optional.empty().
        Optional<Invoice> findById(String invoiceId);
    }

    public interface ReminderGateway {
        // Returning normally means the queue durably accepted the message,
        // not that the recipient has read the email.
        void enqueueReminder(Invoice invoice);
    }

    public enum Outcome {
        NOT_FOUND,
        ALREADY_PAID,
        NOT_DUE,
        QUEUED
    }

    private final InvoiceRepository repository;
    private final ReminderGateway gateway;
    private final Clock clock;

    public InvoiceReminderService(
            InvoiceRepository repository,
            ReminderGateway gateway,
            Clock clock) {
        this.repository = Objects.requireNonNull(repository, "repository");
        this.gateway = Objects.requireNonNull(gateway, "gateway");
        this.clock = Objects.requireNonNull(clock, "clock");
    }

    public Outcome remind(String invoiceId) {
        if (invoiceId == null || invoiceId.isBlank()) {
            throw new IllegalArgumentException("invoiceId must not be blank");
        }

        Optional<Invoice> candidate = Objects.requireNonNull(
                repository.findById(invoiceId),
                "repository result");

        if (candidate.isEmpty()) {
            return Outcome.NOT_FOUND;
        }

        Invoice invoice = candidate.orElseThrow();
        if (invoice.paid()) {
            return Outcome.ALREADY_PAID;
        }
        if (clock.instant().isBefore(invoice.dueAt())) {
            return Outcome.NOT_DUE;
        }

        // Report QUEUED only when the call returns normally per contract.
        gateway.enqueueReminder(invoice);
        return Outcome.QUEUED;
    }
}
```

How do these decisions aid testing?

| Design Decision | Testability Gained |
| --- | --- |
| `InvoiceRepository` passed via constructor | Supply arbitrary invoices or simulate query errors without a DB |
| `ReminderGateway` as side-effect boundary | Record whether the service requested notification without sending real emails |
| `Clock` passed from outside | Control time before, right at, and after the deadline |
| Expressive `Outcome` result | Verify non-sending scenarios too, rather than just `true`/`false` |
| Validate inputs and dependencies | Reject misconfiguration early; errors are not masked as business outcomes |
| Service contains no SDKs | Swapping adapters does not force rewriting reminder-policy tests |

**Boundary to note:** `InvoiceRepository` and `ReminderGateway` are only Java contracts. They **do not by themselves guarantee** transactions, deduplication, consistency if an invoice is paid concurrently, or queue durability. Unit tests can only prove the service **calls the right boundaries** under simulated data.

### 5.3. Testing with Fakes and a Recording Spy Without Real Notifications

The following JUnit 5 tests use simple substitute dependencies. Place in `InvoiceReminderServiceTest.java`:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.List;
import java.util.Optional;
import org.junit.jupiter.api.Test;

class InvoiceReminderServiceTest {
    private static Clock fixedAt(String iso) {
        return Clock.fixed(Instant.parse(iso), ZoneOffset.UTC);
    }

    private static InvoiceReminderService.Invoice invoice(
            String dueAt, boolean paid) {
        return new InvoiceReminderService.Invoice(
                "invoice-1", "customer-1", Instant.parse(dueAt), paid);
    }

    @Test
    void queuesAtExactDeadline() {
        var bill = invoice("2026-11-16T10:00:00Z", false);

        InvoiceReminderService.InvoiceRepository repository =
                id -> Optional.of(bill);
        List<String> enqueued = new ArrayList<>();
        InvoiceReminderService.ReminderGateway gateway =
                item -> enqueued.add(item.invoiceId());

        var service = new InvoiceReminderService(
                repository,
                gateway,
                fixedAt("2026-11-16T10:00:00Z"));

        assertEquals(InvoiceReminderService.Outcome.QUEUED,
                service.remind("invoice-1"));
        assertEquals(List.of("invoice-1"), enqueued);
    }

    @Test
    void doesNotQueueBeforeDeadline() {
        var bill = invoice("2026-11-16T10:00:00Z", false);
        InvoiceReminderService.InvoiceRepository repository =
                id -> Optional.of(bill);
        List<String> enqueued = new ArrayList<>();
        InvoiceReminderService.ReminderGateway gateway =
                item -> enqueued.add(item.invoiceId());

        var service = new InvoiceReminderService(
                repository,
                gateway,
                fixedAt("2026-11-16T09:59:59Z"));

        assertEquals(InvoiceReminderService.Outcome.NOT_DUE,
                service.remind("invoice-1"));
        assertTrue(enqueued.isEmpty());
    }

    @Test
    void doesNotQueuePaidInvoiceEvenWhenOverdue() {
        var bill = invoice("2026-11-16T08:00:00Z", true);
        InvoiceReminderService.InvoiceRepository repository =
                id -> Optional.of(bill);
        List<String> enqueued = new ArrayList<>();
        InvoiceReminderService.ReminderGateway gateway =
                item -> enqueued.add(item.invoiceId());

        var service = new InvoiceReminderService(
                repository,
                gateway,
                fixedAt("2026-11-16T10:00:00Z"));

        assertEquals(InvoiceReminderService.Outcome.ALREADY_PAID,
                service.remind("invoice-1"));
        assertTrue(enqueued.isEmpty());
    }

    @Test
    void returnsNotFoundWithoutContactingGateway() {
        InvoiceReminderService.InvoiceRepository repository =
                id -> Optional.empty();
        List<String> enqueued = new ArrayList<>();
        InvoiceReminderService.ReminderGateway gateway =
                item -> enqueued.add(item.invoiceId());

        var service = new InvoiceReminderService(
                repository,
                gateway,
                fixedAt("2026-11-16T10:00:00Z"));

        assertEquals(InvoiceReminderService.Outcome.NOT_FOUND,
                service.remind("missing"));
        assertTrue(enqueued.isEmpty());
    }

    @Test
    void propagatesGatewayFailureInsteadOfClaimingQueued() {
        var bill = invoice("2026-11-16T08:00:00Z", false);
        InvoiceReminderService.InvoiceRepository repository =
                id -> Optional.of(bill);
        InvoiceReminderService.ReminderGateway gateway =
                item -> { throw new IllegalStateException("queue unavailable"); };

        var service = new InvoiceReminderService(
                repository,
                gateway,
                fixedAt("2026-11-16T10:00:00Z"));

        assertThrows(IllegalStateException.class,
                () -> service.remind("invoice-1"));
    }
}
```

The `queuesAtExactDeadline` test fixes the clock right at the boundary, avoiding dependence on the machine's current time. The `enqueued` list acts as a minimal recording spy, confirming exactly one request went to the gateway. Other tests observe **no side effects** when an invoice is not due, already paid, or missing.

Additional scenarios worth testing: blank `invoiceId`; repository throwing an error; repository returning `null` in violation of contract; extreme timestamp values; gateway recording multiple entries if `remind` is called repeatedly. Notably, **the current tests do not verify duplicate-reminder prevention** if `remind` runs multiple times; that responsibility requires explicit design when business rules demand it.

### 5.4. What Does This Example Not Guarantee in Production?

To prevent the misconception "fakes pass so the real system must be right," let us be explicit:

- If an invoice is read as unpaid, then paid immediately afterward, the service may still send a reminder. Determine acceptable business consistency and re-check mechanisms if needed.
- Two processes could call `remind` simultaneously and enqueue duplicate reminders. If **at most one reminder per period** is required, durable locks or idempotency constraints are needed—not just a `List` in tests.
- The gateway may accept a request yet lose the response; an exception or timeout does not prove nothing entered the queue. Stable correlation keys and reconciliation are needed where appropriate.
- A fake repository does not simulate isolation levels, unique constraints, query performance, or rollback behavior. Those guarantees require integration tests with real databases and adapters.
- `QUEUED` only reflects the defined contract: durable queue acceptance when returning normally. It **does not** mean the user received or read the notification.

This is the core distinction between **testing business logic** and **proving the system interacts properly with infrastructure**.

## 6. Types of Test Doubles and Using Each for Its Purpose

In practice, many teams call all substitute objects "mocks." Distinguishing them helps select the right level of verification.

| Type | Primary Purpose | Example in Invoice Reminder |
| --- | --- | --- |
| **Dummy** | Simply fills an unused parameter in a test case | An object passed to satisfy a constructor, never accessed |
| **Stub** | Returns pre-programmed data | Repository returning `Optional.of(invoice)` or `Optional.empty()` |
| **Fake** | Simplified implementation with working behavior | In-memory repository storing and querying invoices |
| **Spy** | Records how a dependency was used | Recording gateway storing the list of invoices requested to send |
| **Mock** | Verifies interaction expectations, often framework-assisted | Verifying gateway received one `enqueueReminder` call for a specific invoice |

These names describe **roles in a test case**, not mandatory separate classes. A lambda can serve as a stub in one test and a spy in another if it records calls.

### 6.1. Should You Prefer Outcome Assertions or Interaction Assertions?

When testing a pure total-calculation function, assert the **return value**; do not mock `BigDecimal` or count `add` calls. When business rules require **not sending notifications to paid customers**, verifying the gateway **was not called** is useful evidence because the side effect is part of the contract.

Conversely, do not lock down internal method call counts just for detail:

```java
// Brittle: tests internal implementation details.
verify(helper).normalizeText();
verify(helper).loadMetadata();
verify(helper).formatMessage();
```

Calls like `normalizeText` can be renamed, merged, or removed without altering outcomes. Tests asserting internal call sequences create false regressions during refactoring. Prefer **observable state and business-meaningful interactions**.

### 6.2. Mocks Do Not Prove the Real Adapter Obeys the Contract

A hand-programmed mock returning `QUEUED` regardless of payload does not prove the real broker persisted durably. A fake repository may accept invalid data where a real database enforces a constraint; or conversely, a fake may omit rules enforced by the real database.

Therefore, unit tests with doubles must be complemented by **adapter contract tests and integration tests**. Key contracts—such as `findById` returning empty when missing, yet throwing when the DB fails—must be verified on the real implementation in an appropriate test environment.

## 7. Choosing a Seam: Value, Interface, Adapter, or Mock Framework?

| Situation | Compact Choice Usually Suitable | When Stronger Boundaries Are Needed |
| --- | --- | --- |
| Only checking an expiration instant | `Instant now` parameter | Multiple methods on an object share a clock → `Clock` |
| Pure computation only | Pass values and call function directly | No interface needed if no real variants exist |
| Database calls in business logic | Repository with a domain contract | Separate adapter for queries, transactions, and migrations |
| Payment service calls | Gateway/port with explicit result types | Contract tests, idempotency, and indeterminate-result handling |
| Non-cryptographic ID generation | `Supplier<UUID>` or `IdGenerator` when fixing values | Stateful ID allocation system with its own distribution rules |
| Repeated configuration use | Immutable config record | Dynamic config needing versioning and explicit refresh paths |
| Async background tasks | Controllable executor and sync signals | Real queue/worker requiring integration and failure tests |
| Wanting to test a pure private helper | Test via public API or extract a meaningful pure function | Avoid making APIs public just for tests |

**Never add an interface simply because a mock framework supports it.** Mocking libraries vary in capabilities across versions; the most testable code separates meaningful dependency boundaries, rather than relying on special mocking tricks.

### 7.1. When to Use `Clock` vs. Plain `Instant`?

- If a function only needs **one instant to make a decision**, passing `Instant evaluatedAt` is concise, clear, and sufficient.
- If a service reads time in several places or multiple methods share one time source, passing `Clock` to the constructor provides consistent control and guarantees the same clock configuration.
- For measuring **execution duration**, distinguish calendar time from monotonic clocks. An adjustable `Clock` does not fully substitute for elapsed-time measurement; design and test according to the proper time contract.

### 7.2. When Is a Dedicated Adapter Needed?

When a dependency sits outside the business domain (HTTP clients, vendor SDKs, SQL), an adapter translates vendor data types and errors into the application's model. That lets service unit tests avoid mocking low-level HTTP classes.

For instance, `PaymentGateway` should express **payment outcomes** callers need, rather than returning raw `HttpResponse<String>` and forcing the service to parse vendor-specific error codes. If the interface still leaks the entire SDK, swapping providers or writing fakes remains hard.

## 8. Common Design Mistakes When Trying to Make Code "Easy to Mock"

### 8.1. Over-Abstraction

Adding two numbers does not need `AdditionEngineFactory` or `NumberRepository`. Adding interfaces merely to fake a pure function creates contracts to maintain for very little value.

**How to avoid:** start from behaviors needing verification and dependencies causing real friction. Pick the smallest seam that controls that dependency.

### 8.2. Using Global Mutable State for a "Test Mode" Switch

```java
static boolean testMode;

static void sendReminder(Invoice invoice) {
    if (!testMode) {
        // call real system
    }
}
```

A `testMode` flag makes production behavior depend on global state and test order. In concurrent runs, tests interfere with one another; in production, flipping the flag by mistake causes wrong behavior.

**How to avoid:** real dependencies and test doubles are wired from outside. Domain logic should not know whether it runs in test or production.

### 8.3. Grabbing the Whole System via a Giant `AppContext`

A class accepting an `AppContext` containing database, clock, email, cache, metrics, feature flags, queues, and dozens of services looks like it has one dependency. Yet readers cannot tell which components a method actually uses, and tests must build huge fixtures.

**How to avoid:** pass only genuinely required dependencies. Too many constructor parameters can also signal a class holds too many responsibilities; inspect boundaries rather than hiding everything inside a context.

### 8.4. Hardcoding Contract-Violating Data in Mocks

If the real repository distinguishes **not found** from **database error**, yet mocks return `Optional.empty()` for both, tests teach the service a wrong contract. If a fake queue always succeeds while production times out, critical error paths go untested.

**How to avoid:** document dependency outcomes clearly, include double cases simulating errors, and test the real adapter.

### 8.5. Mocking Too Deep into Implementation Details

A test asserting `service calls helper A before helper B` breaks immediately on internal refactoring even when business outcomes stay unchanged. Such tests obstruct **modifiability**, a core quality property of this module.

**How to avoid:** only assert interaction order when order is a real requirement, such as **persisting a transaction before emitting an event**. Otherwise prefer observable behavior.

### 8.6. Ignoring Concurrency and Resilience Because Unit Tests Are Green

In-memory fakes often lack locks, transactions, or retries of real databases/queues. All unit tests passing still does not prove correct handling when two requests target the same invoice or when a server crashes mid-operation.

**How to avoid:** divide testing responsibilities: unit tests for logic and failure paths, integration/contract tests for real dependencies, and failure/concurrency tests for invariants under abnormal conditions.

## 9. Which Tests Should Use Real Components vs. Substitutes?

"No real infrastructure in unit tests" does not mean every test must use test doubles. Test levels complement each other:

| Level | Goal | Dependencies Used | Example |
| --- | --- | --- | --- |
| **Unit test** | Business rules, boundary conditions, dependency call decisions | Fixed clock, stubs/fakes/spies | Do not remind paid invoices |
| **Adapter/contract test** | Dependency implementation honors contract | Real adapter + test environment | Repository distinguishes not found from DB error |
| **Integration test** | Transactions, serialization, multi-component interaction | Test DB/queue or protocol-simulating server | Persist invoice and create event consistently |
| **End-to-end test** | Critical value flows through the system | Real components in a safe environment | Payment request through final outcome state |
| **Failure/concurrency test** | Recovery under timeouts, restarts, contention | Production-like components, controlled fault injection | No duplicate reminders on retry |

In integration tests, **isolate data and side effects**: test databases, test containers, sandbox APIs, dedicated queues, and non-customer test accounts. Never test against real customer email addresses. You do not need end-to-end tests for every simple branch; choose flows with high consequences and integration risk.

### 9.1. Testing Fidelity of Doubles Against Real Contracts

A good fake should **resemble the real implementation in aspects the logic under test relies on**. If production repository guarantees ordering, the fake must provide the promised ordering. If production can yield indeterminate states on timeout, the fake should be able to reproduce that scenario when needed.

Yet do not build a full "mini-database" inside a fake; the more complex a fake gets, the more bugs of its own it carries. When transaction semantics and isolation are central, use a test database instead of emulating them with a `HashMap`.

### 9.2. Testing Asynchrony Without Relying on `Thread.sleep`

`Thread.sleep(100)` in a test merely guesses a background task finishes within 100 ms; under CI load, that assumption easily fails. Where possible, use `CompletableFuture`, latches, completion signals, or controllable schedulers alongside test timeouts to avoid hanging forever. Assert **outcomes and invariants**, not merely that a sleep duration elapsed.

## 10. Refactoring Legacy Code to Create Seams Step by Step

Suppose legacy code looks like:

```java
public void remind(String invoiceId) {
    var invoice = DatabaseSingleton.get().loadInvoice(invoiceId);
    if (!invoice.isPaid() && Instant.now().isAfter(invoice.dueAt())) {
        EmailClient.send(invoice.recipientId(), "Overdue");
    }
}
```

Dependencies are hidden inside the method body: database singleton, clock, and email client. To change this while reducing regression risk:

1. **Record the current contract.** Does policy send a reminder at the exact deadline? Using `isAfter` means *at the exact deadline* it does not send; that could be a bug or intentional rule. Do not alter it silently inside a "behavior-preserving refactor."
2. **Write tests describing behavior to keep and risky cases.** Paid invoices, before/at/after deadline, missing invoice, and send failure.
3. **Turn the clock into a controllable dependency.** Start with an `Instant now` parameter or `Clock`, keeping the old signature as a delegating adapter if public API compatibility must be preserved.
4. **Create boundaries around real I/O.** Extract invoice loading and notification sending into named collaborators while preserving their error semantics.
5. **Switch one call path to the new design and retest.** Keep changes small per step so diffs stay easy to review.
6. **Evaluate integration.** Test adapters with real test databases/queues—never assume safety just because fakes pass.
7. **Monitor operations and handle compatibility.** If the old method is public, provide a migration path rather than deleting immediately; if side effects exist, design reconciliation and deduplication.

For hard-to-touch legacy code, use an **adapter wrapping the old API** or "extract-and-delegate" to move logic gradually. Avoid creating seams by changing dozens of public signatures in one release without protective tests.

### A Note on Time and Boundary Behavior

The legacy snippet used `Instant.now().isAfter(deadline)`, whereas the new service example treats the exact deadline instant as eligible. That is a **business behavior change**, not just structural refactoring. When improving real code, confirm the intended rule with the product owner, write illustrative tests, and mark behavior changes separately so reviewers do not mistake them for "just adding dependency injection."

## 11. Checklist When Designing Dependency Substitution Points

Before adding an interface or mock in a change, answer:

1. **Which behavior needs verification?** An arithmetic outcome, a business decision, or a side effect?
2. **Which dependency makes tests hard to repeat?** Clock, network, DB, randomness, configuration, or global state?
3. **Is a plain value or standard type enough?** Do we really need an interface, or just `Instant`/`Clock`?
4. **Does the boundary express the business domain?** How is `ReminderGateway.enqueueReminder` clearer than `Client.execute`?
5. **Who owns the contract?** Does the application control result types, errors, and units, or is an external SDK leaking through?
6. **Do test doubles represent enough important outcomes?** Found, not found, infrastructure error, timeout, indeterminate?
7. **Are tests protecting outcomes or internal details?** If algorithms change while behavior holds, will tests break needlessly?
8. **What side effects do dependency calls have?** Must we verify zero calls, one call, or transaction ordering?
9. **Who verifies the real adapter?** Are there contract/integration tests for repositories, gateways, and data formats?
10. **How about compatibility with existing callers?** Must old constructors or public APIs remain with a migration path?
11. **Is the abstraction cost justified?** Does it genuinely reduce coupling or merely add indirection?
12. **When production errors happen, can they be traced?** Testability should pair with observability, error classification, and recovery.

## 12. Practice Exercises

### Exercise 1 — Clock Making Tests Unstable

A service checks warranty expiration with `LocalDate.now()`. Tests pass on the author's machine yet fail on CI in a different time zone. Identify which time zone the business rule uses for local dates, then propose a seam via `Clock` or passing `LocalDate`. Write tests for the exact expiration day and the next day.

### Exercise 2 — Mock Not Reflecting Real Errors

A test mocks a repository to always return `Optional.empty()` when an invoice is missing. In production, the repository also returns empty when the database times out. Analyze the contract mismatch and design a test adapter distinguishing **not found** from **infrastructure error**.

### Exercise 3 — Useless Excess Interfaces

A team creates `PriceCalculatorInterface`, `PriceCalculatorImpl`, and `PriceCalculatorFactory` to compute `price * quantity` with a single caller. Explain why substituting that dependency adds little value; choose a simpler design and state conditions under which abstraction becomes warranted.

### Exercise 4 — Sending Duplicate Notifications

Two workers concurrently read an overdue invoice, both see it unreminded, and both call `ReminderGateway`. Fake unit tests all pass. State the invariant to protect, the types of tests to add, where idempotency must be enforced, and why a recording spy does not prove the system avoids duplicate sends.

### Exercise 5 — Hidden Configuration Variable

A `calculateFee` method reads `System.getenv("REGION")` and occasionally changes fees per environment. Design a validated configuration object, a seam in the service, and tests for valid and unsupported regions. Does every configuration need to be an interface?

### Exercise 6 — Compatibility When Improving Legacy Code

A public constructor `new ReminderService()` instantiates a database and email client inline. Many legacy callers use it. Propose adding a constructor accepting dependencies for tests, maintaining compatibility during migration, and avoiding a "test mode" branch in production.

### Exercise 7 — Tests Should Not Be Tied to Implementation

A test asserts a service calls three internal helpers in order A → B → C. After refactoring, the service merges A and B while outcomes and side effects stay unchanged. Propose new tests based on observable outcomes and keep order checks only when business rules genuinely demand them.

For each exercise, your answer should include **dependencies to control**, **suitable seam and test double**, **critical contracts**, and **supplementary integration tests if an infrastructure boundary exists**.

## 13. Takeaways

- **Designing for testability** means making inputs, dependencies, outcomes, and side effects clear enough to control and observe—not creating mocks for every class.
- A **seam** is a place where a dependency can be substituted. It can be as simple as an `Instant` parameter, standard `Clock`, or a domain interface when a genuine boundary exists.
- **Test doubles** make unit tests fast and repeatable, yet do not prove real adapters honor transactions, protocols, idempotency, or resilience.
- **Preserve contracts when introducing abstractions:** do not turn database errors into "not found," do not treat timeouts as guaranteed failures, and do not claim email delivery when a queue only enqueued it.
- **Do not let tests obstruct refactoring.** Prefer verifying outcomes and meaningful side effects rather than locking down internal helper call sequences.
- **KISS and YAGNI still apply:** the smallest seam sufficient for testing beats a complex web of interfaces, factories, and contexts with no real need.
- **Different test layers serve distinct roles:** unit tests guard policies, contract/integration tests guard infrastructure, and failure/concurrency tests guard invariants under faults.

A quality design helps the next developer **understand which dependencies govern behavior, swap them safely in tests, and trust verification evidence from both business logic and real infrastructure**. That is how testability helps make source code reliable, understandable, and easy to change.
