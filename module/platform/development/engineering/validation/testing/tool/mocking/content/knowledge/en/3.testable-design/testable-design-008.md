# Redesigning Long Access Chains and Hard-to-Replace Dependencies

A Java class may run fine in production yet be very difficult to write unit tests for. Two common symptoms are:

- **Long access chains**: the service repeatedly traverses another class's object structure, such as `order.getCustomer().getProfile().getContacts().getPrimaryEmail()`.
- **Hard-to-replace dependencies**: the service instantiates HTTP clients, SMTP clients, or repositories itself, or fetches dependencies from static singletons, environment variables, or the system clock.

When testing such classes with Mockito, you may end up mocking multiple object layers, using `RETURNS_DEEP_STUBS`, or simulating system APIs that are not the target of the test. That is usually a sign to revisit **boundary and responsibility design**, rather than just writing more `when(...)` statements.

This lesson guides you on spotting the problem, refactoring into a testable design, and keeping unit tests focused on business behavior. The goal is not to create an interface for every class; the goal is to place dependencies in the right places so both production code and tests can wire and understand them.

## 1. Learning Objectives

After this lesson, you can:

1. Explain why multi-level access chains couple a service to the internal structure of collaborating objects.
2. Identify dependencies hidden by `new`, static access, singletons, environment variables, or system time.
3. Redesign access chains using operations with business meaning or a query port returning just enough data.
4. Apply **constructor injection** and interfaces at I/O boundaries to swap dependencies in Java unit tests.
5. Write Mockito tests without building a multi-level mock graph; know when to verify interactions.
6. Distinguish valuable refactoring from excessive abstraction or over-mocking.

## 2. Why Do Long Access Chains Cause Problems?

Consider the following illustrative code. The getters and `SmtpClient` are hypothetical APIs of an order management application:

```java
final class LegacyOrderReminderService {
    void remind(Order order) {
        String email = order.getCustomer()
                .getProfile()
                .getContacts()
                .getPrimaryEmail();

        boolean enabled = order.getCustomer()
                .getProfile()
                .getPreferences()
                .isReminderEnabled();

        if (enabled) {
            SmtpClient client = new SmtpClient(System.getenv("SMTP_HOST"));
            client.send(email, "Nhắc đơn hàng", order.getId());
        }
    }
}
```

To test the behavior "send an email when the customer has reminders enabled," the test encounters multiple layers of structure to set up. For example, `getCustomer()` must return a customer, `getProfile()` must return a profile, and then contacts and preferences. Meanwhile, `SmtpClient` is instantiated inside the method, leaving tests no convenient place to substitute a mock.

Look at the two kinds of coupling:

| Sign | What does the service know too much about? | When are errors likely to occur? |
| --- | --- | --- |
| `a.getB().getC().getD()` | Nesting structure and order of objects | Changing profile/contacts structure forces both service and tests to change |
| Multiple `when(...)` for intermediate getters | How data is fetched, even though the test only cares about the final result | Long tests that break easily during refactoring |
| `new SmtpClient(...)` inside the service | Infrastructure configuration and initialization | Hard to isolate I/O, risk of real calls in unit tests |
| `System.getenv(...)` or `Singleton.getInstance()` | Global configuration state | Hard to set up isolated scenarios across tests |
| `Instant.now()` or direct time creation | Current time | Tests depend on execution time; hard to test deadlines |

A long call chain by itself is not always a bug. A chain over small **immutable data**, or a fluent/builder API designed for method chaining, can be completely reasonable. The problem appears when a class must understand multiple structural layers **outside its responsibility** and when changes to those layers force the class to change.

## 3. "Tell Collaborators What to Do" Instead of Digging Into Structure

The *Law of Demeter* (the principle of limiting knowledge about other objects' internal structure) suggests that objects should talk through direct collaborators rather than pulling out multiple intermediate objects and calling methods on them.

In the order reminder scenario, `OrderReminderService` needs to know **where the customer receives reminders and whether they opted in**. It does not necessarily need to know which branch of profile holds contacts.

There are at least two reasonable approaches:

**Approach A — Move behavior to the object that owns the data.** If the domain model owns all rules and contact info, it can provide a meaningful method:

```java
// Illustrates a business API, not a full implementation.
ReminderRecipient recipient = customer.reminderRecipient();
```

The `Customer` object itself decides how to find the email and opt-in flag, rather than having every service traverse its internal structure. This fits when data is already in memory, within the same domain boundary, and the behavior belongs to `Customer`.

**Approach B — Extract the query into a focused dependency.** If customer data comes from a database, API, or external system, create a direct query port:

```java
ReminderRecipient recipient = recipientDirectory.findByCustomerId(customerId);
```

The returned value contains only the information needed for the task. Complex data-fetching logic lives in the adapter implementing the interface. This is the option used in the example below.

Do not apply this mechanically by dumping every call chain into a giant `Util` class. A good API should reflect real responsibility, return just enough data, and have clear ownership.

## 4. Refactoring Hard-to-Replace Dependencies with Constructor Injection

`LegacyOrderReminderService` instantiates `SmtpClient` and reads SMTP configuration itself. Consequently, to test it, we have to bypass or intercept real initialization. A more convenient design is:

1. Identify **inputs and business rules** belonging to the service.
2. Identify **external effects** such as looking up customer data or sending emails.
3. Define small interfaces tailored to the service's needs (ports).
4. Pass dependencies via the constructor; let application startup choose real implementations.
5. In unit tests, pass mocks or fakes for the ports; let the service run its real logic.

```mermaid
flowchart LR
    T["JUnit + Mockito"] --> S["Real OrderReminderService"]
    S --> D["RecipientDirectory (port)"]
    S --> M["ReminderSender (port)"]
    D -. "Test: mock" .-> DM["RecipientDirectory mock"]
    M -. "Test: mock" .-> MM["ReminderSender mock"]
    D -. "Production: adapter" .-> DB["Database/API"]
    M -. "Production: adapter" .-> SMTP["SMTP provider"]
```

This is a practical application of *Dependency Inversion*: business logic depends on contracts suited to it, while technical details are plugged in from the outside. Constructor injection clarifies what the service needs to operate and makes missing wiring easy to detect.

## 5. Design Pattern After Refactoring: Java 17+

The following example is self-contained business logic. Implementations connecting to the database and SMTP are not inside the unit test; they can be tested separately with integration tests.

```java
import java.util.Objects;

record Order(String id, String customerId, long totalVnd) {}

record ReminderRecipient(String email, boolean reminderEnabled) {}

record ReminderEmail(String to, String orderId, long totalVnd) {}

interface RecipientDirectory {
    ReminderRecipient findByCustomerId(String customerId);
}

interface ReminderSender {
    void send(ReminderEmail email);
}

final class OrderReminderService {
    private final RecipientDirectory directory;
    private final ReminderSender sender;

    OrderReminderService(RecipientDirectory directory, ReminderSender sender) {
        this.directory = Objects.requireNonNull(directory, "directory");
        this.sender = Objects.requireNonNull(sender, "sender");
    }

    void remind(Order order) {
        Objects.requireNonNull(order, "order");

        ReminderRecipient recipient =
                directory.findByCustomerId(order.customerId());

        if (recipient == null) {
            throw new IllegalStateException("Không tìm thấy người nhận");
        }
        if (!recipient.reminderEnabled()) {
            return;
        }

        ReminderEmail email =
                new ReminderEmail(recipient.email(), order.id(), order.totalVnd());
        sender.send(email);
    }
}
```

Looking at `remind(...)`, a reader immediately sees the rules: look up the recipient, throw an error if missing, skip if opted out, otherwise send the order reminder. The service does not depend on `Customer → Profile → Contacts` structure and does not need to know how the SMTP client is initialized.

**Choice to clarify:** the example specifies "recipient not found" as an error; another system might choose to skip or log it. Unit tests must align with the system's business contract, rather than treating this `null`-handling choice as a universal rule.

A live configuration builds adapters externally and passes them into the service, such as:

```java
// Illustrative example at the composition root; adapters are application classes.
RecipientDirectory directory = new DatabaseRecipientDirectory(dataSource);
ReminderSender sender = new SmtpReminderSender(smtpClient);
OrderReminderService service = new OrderReminderService(directory, sender);
```

Names like `DatabaseRecipientDirectory`, `SmtpReminderSender`, `dataSource`, and `smtpClient` are hypothetical components at the wiring point, not part of the self-contained business snippet above. Moving `new` out to the composition root does not prohibit instantiating objects; it places **dependency selection** where application configuration belongs.

## 6. Testing Behavior After Refactoring with Mockito and JUnit 5

Assume the project uses JUnit Jupiter, `mockito-core`, and `mockito-junit-jupiter` in test dependencies. The test example below executes the real `OrderReminderService` object, replacing only the two ports with mocks.

```java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class OrderReminderServiceTest {
    @Mock
    RecipientDirectory directory;

    @Mock
    ReminderSender sender;

    OrderReminderService service;

    @BeforeEach
    void setUp() {
        service = new OrderReminderService(directory, sender);
    }

    @Test
    void guiNhacDonKhiKhachHangDongY() {
        Order order = new Order("O-101", "C-10", 250_000L);
        when(directory.findByCustomerId("C-10"))
                .thenReturn(new ReminderRecipient("buyer@example.test", true));

        service.remind(order);

        verify(sender).send(
                new ReminderEmail("buyer@example.test", "O-101", 250_000L));
    }

    @Test
    void khongGuiKhiKhachHangTatThongBao() {
        Order order = new Order("O-102", "C-11", 90_000L);
        when(directory.findByCustomerId("C-11"))
                .thenReturn(new ReminderRecipient("buyer@example.test", false));

        service.remind(order);

        verifyNoInteractions(sender);
    }

    @Test
    void khongGuiKhiKhongTimThayNguoiNhan() {
        Order order = new Order("O-103", "C-404", 90_000L);
        when(directory.findByCustomerId("C-404")).thenReturn(null);

        assertThrows(IllegalStateException.class, () -> service.remind(order));

        verifyNoInteractions(sender);
    }
}
```

With `ReminderEmail` as a `record`, Mockito compares argument contents using `equals`. The first test verifies **the exact data sent**, without needing to capture and inspect every field since an expected object is already available. `verify(sender).send(...)` by default checks that a call with matching arguments occurred exactly once; this is an important interaction because sending duplicate reminders can annoy customers.

The remaining two tests verify that no email-sending side effect happens on disallowed branches. No test has to stub `getCustomer()`, `getProfile()`, `getContacts()`, or touch real SMTP.

When you need to inspect a complex argument with variable fields, you can use `ArgumentCaptor<ReminderEmail>` and assert the fields that actually matter. In the present example, verifying with `new ReminderEmail(...)` is shorter and clearer. Avoid using an `any()` matcher for the entire argument if what needs protecting is the recipient address or order ID.

## 7. Why Not Solve Everything with Deep Stubs?

Mockito supports `RETURNS_DEEP_STUBS` to configure return values for multi-level call chains. The snippet below illustrates the syntax with a hypothetical domain type:

```java
import static org.mockito.Mockito.RETURNS_DEEP_STUBS;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

LegacyOrder order = mock(LegacyOrder.class, RETURNS_DEEP_STUBS);
when(order.getCustomer().getProfile().getContacts().getPrimaryEmail())
        .thenReturn("buyer@example.test");
```

Deep stubs can be useful in limited situations when an external API cannot be modified. However, they bring drawbacks:

- Tests must know **the exact order and path structure** through objects; changing `getProfile()` to another API breaks tests.
- A simple business scenario can turn into lengthy setup for getters unrelated to the behavior under test.
- Configuring many intermediate mocks can mask real dependencies and keep tests green even while the design stays tightly coupled to infrastructure objects.
- Deep stubs do not automatically solve the service instantiating real clients, reading the environment, or calling external APIs.

Therefore, deep stubs should be treated as a limited tool, not the default cure for designs with long access chains. If a test must stub an entire object tree just to reach a small piece of input data, ask whether the service can receive an API closer to its business requirement.

## 8. Other Hidden Dependencies to Bring to the Boundary

### 8.1. Accessing Time and Random Data

Suppose a service decides to send reminders based on `Instant.now()`. When execution time shifts, tests can fail near the deadline boundary. Instead of mocking JDK static methods for common cases, you can pass a `Clock`:

```java
import java.time.Clock;
import java.time.Instant;

final class ReminderDeadline {
    private final Clock clock;

    ReminderDeadline(Clock clock) {
        this.clock = clock;
    }

    boolean hasExpired(Instant deadline) {
        return !clock.instant().isBefore(deadline);
    }
}
```

In tests, use:

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;

Clock fixedClock = Clock.fixed(
        Instant.parse("2026-04-05T10:00:00Z"),
        ZoneOffset.UTC
);
ReminderDeadline deadline = new ReminderDeadline(fixedClock);
```

A fixed clock is a real, simple, and deterministic dependency; the test does not need `mock(Clock.class)` unless there is another reason. The same idea applies to random number sources, identifiers, and configuration reads that affect processing outcomes.

### 8.2. Static Singletons and Global State

Patterns like `ClientRegistry.getInstance().getHttpClient()` or `Config.get("SMTP_HOST")` place dependencies in hard-to-observe places. Tests may have to mutate global state, causing leaks between parallel tests. Passing dependencies or processed configuration through the constructor makes the contract clearer:

```java
final class EmailConfig {
    final String senderAddress;

    EmailConfig(String senderAddress) {
        this.senderAddress = senderAddress;
    }
}
```

For simple configuration values, you can also pass a `String` directly or use a `record` instead of creating a new class. The goal is not to force unit tests to depend on the runtime environment.

### 8.3. Directly Instantiated Dependencies

When a service calls `new ExternalApiClient(...)` inside each method, changes to client construction and infrastructure configuration directly impact business logic. Move client construction to the composition root or a purpose-built factory. Not every `new` is wrong: creating `new ReminderEmail(...)` — a pure, cheap value object with no I/O — is reasonable.

## 9. Choosing the Right Level of Abstraction

Extracting dependencies should make code easier to understand. Creating interfaces for every `record`, every pure function, or every tiny class can complicate the design without adding testing value.

| Case | Typically reasonable choice | Reason |
| --- | --- | --- |
| HTTP API, database, SMTP, message broker | Port/interface and real adapter; mock/fake in unit tests | Involves I/O, latency, and side effects |
| Deep getter chains on domain objects | Business method on the data owner or appropriate query port | Hides internal structure that should not leak out |
| Immutable DTO/record, result object | Use real objects | Simple to create, easy to compare by value |
| Pricing algorithm, pure data conversion | Test directly, do not mock | Must execute that actual logic |
| System clock | Inject `Clock`, test with `Clock.fixed(...)` | Repeatable results |
| Hard-to-modify third-party library | Thin adapter at the boundary; consider deep stubs when forced | Limits spread of vendor details |

Also distinguish two testing needs. Unit tests of `OrderReminderService` prove **the service requested sending the right data**. They do not prove that the real `SmtpReminderSender` successfully delivers email over the network. That requires a corresponding integration or contract test.

## 10. Safe Refactoring Process

1. **Identify behavior to preserve.** For example: if the recipient opted in, send one email; if opted out, do not send; if recipient is missing, raise an error per contract.
2. **Isolate access chains and hidden dependencies.** Note the data the service actually needs and the external effects it triggers.
3. **Place abstractions in the right spots.** Choose a business method on the data-owning object or define a meaningful query port. Move infrastructure out of business logic.
4. **Inject dependencies via constructor.** Real adapters are wired at the composition root; the service uses only the required contracts.
5. **Write or update unit tests around behavior.** Stub as little data as possible, assert outputs, and verify only contract-level interactions.
6. **Keep integration tests for adapters.** Separately verify database queries, API connections, SMTP, and real data mapping.
7. **Review resilience after refactoring.** Imagine changing the profile structure or how infrastructure is called; do the service's unit tests remain intact?

### Self-Practice Exercise

Given an `InvoiceService` that calls `invoice.getOrder().getBuyer().getBillingProfile().getEmail()`, while also calling `new PdfRenderer()` and `new EmailClient()` itself to send invoices.

Propose a new design such that:

- The service knows only the invoice recipient data and the required send operation, without knowing where `BillingProfile` is nested.
- PDF rendering and email sending components can be replaced with mocks in unit tests.
- Unit tests verify the right recipient and invoice are requested to be sent once; when the invoice is invalid, nothing is sent.
- Integration tests still verify the PDF and email adapters with appropriate real dependencies.

The point to self-evaluate is **whether changes to buyer/billing profile structure still force `InvoiceService` tests to change**. If yes, the new boundary may still expose too many details.

## 11. Things to Remember

Testable design begins with responsibility separation, not mock counts. Multi-level access chains can signal that a class knows too much about collaborator structures; dependencies instantiated deep inside a service can force tests to deal with I/O or global state. Refactoring toward meaningful behaviors, just-enough input data, and constructor injection lets Mockito replace only the truly important boundaries.

Prioritize checking **outcomes and business interactions** over paths through getters, internal call counts, or infrastructure initialization. When refactoring changes implementation structure while keeping behavior intact, good unit tests should continue providing reliable signals.
