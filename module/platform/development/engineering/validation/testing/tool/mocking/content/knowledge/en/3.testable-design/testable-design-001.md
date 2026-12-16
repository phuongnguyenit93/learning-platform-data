# Identifying Dependencies to Replace in a Java Class

## 1. Why Must You Identify Dependencies Before Writing Unit Tests?

A Java class rarely works alone. It may read data from a repository, call a payment API, send notifications, retrieve the current time, generate random IDs, or use another calculation class. The objects and data sources that a class needs to complete its work are called **dependencies**.

When writing unit tests, the first question is not "which objects should all be mocked?", but rather:

**Which part of the behavior under test needs to remain real, and which part needs to be controlled so that the test runs independently and deterministically?**

Correctly identifying dependencies helps you isolate the logic to be verified while preserving business meaning. If you replace too little, the test may call the network, database, system clock, or generate random data. If you replace too much, the test only verifies that mocks return the exact values configured by the test itself, while the real logic is never executed.

In the **ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING** module, this lesson focuses on the design step before using test doubles and Mockito: reading a Java class, tracing its dependencies, identifying the boundaries that need replacement, and choosing how to pass dependencies into the class so that unit tests can control them.

After this lesson, you can:

- Distinguish infrastructure dependencies, non-deterministic sources, pure business logic, and data objects.
- Find hidden dependencies inside methods, static calls, direct instantiations, and global state.
- Decide which dependencies should be replaced with a mock, stub, fake, or deterministic implementation.
- Design constructor injection so that tests can supply replacement dependencies.
- Avoid creating unnecessary interfaces and mocks for every class.

## 2. Where Do Dependencies Live in a Java Class?

Start by reading the class from the outside in. Every place where the class retrieves data or asks another object to perform work can be a dependency.

### 2.1. Directly Declared Dependencies

This is the most obvious case: a class has a field or constructor parameter typed as another class.

~~~java
public final class InvoiceService {
    private final InvoiceRepository repository;
    private final PaymentGateway payments;

    public InvoiceService(
            InvoiceRepository repository,
            PaymentGateway payments) {
        this.repository = repository;
        this.payments = payments;
    }
}
~~~

**InvoiceRepository** and **PaymentGateway** are two direct dependencies. They are passed in from the outside, so a test can supply a mock or fake. However, the fact that an object appears in the constructor does not automatically mean you must mock it. You need to consider the responsibility and determinism of the behavior it provides.

### 2.2. Dependencies Hidden Inside a Method

A class may not declare dependencies as fields, yet still create or invoke them inside a method:

~~~java
public Invoice issue(InvoiceRequest request) {
    String invoiceId = java.util.UUID.randomUUID().toString();
    java.time.Instant issuedAt = java.time.Instant.now();

    PaymentGateway payments = new HttpPaymentGateway();
    InvoiceRepository repository = new JdbcInvoiceRepository();

    String paymentId = payments.charge(
            request.customerId(), request.total());

    Invoice invoice = new Invoice(invoiceId, issuedAt, paymentId);
    repository.save(invoice);
    new SmtpInvoiceNotifier().send(invoice);

    return invoice;
}
~~~

This is an illustrative example of a design that is difficult to test. Tests cannot pass in their own gateway, repository, or notifier. Every time the method runs, it may open real connections, access external environments, send real emails, and obtain different timestamps or identifiers.

The **new** operator is not always a bad sign. Creating a small data object like **new Invoice(...)** is usually completely appropriate. The problem lies in a business class creating objects that perform I/O or depend on the environment, leaving tests with no seam for replacement.

### 2.3. Dependencies via Static Calls or Global State

The following sources are also dependencies even though they do not appear in the constructor:

~~~java
Instant issuedAt = Instant.now();
String id = UUID.randomUUID().toString();
String region = System.getenv("APP_REGION");
FeatureFlags.isEnabled("new-invoice-flow");
LegacyPaymentClient.charge(customerId, amount);
~~~

Not every static call needs to be replaced. A pure static function that only computes from its parameters and always returns the same result for the same inputs should usually be kept real. However, the system clock, environment variables, and global feature flags can vary by environment; a static client making network calls has side effects. They make test results unpredictable and require a control boundary if they fall within the scope of the behavior under test.

### 2.4. Indirect Dependencies

For example, **InvoiceService** calls **CustomerService**, and then **CustomerService** accesses HTTP. InvoiceService does not directly hold an HTTP client, yet its behavior can still depend on the network through the call chain.

~~~mermaid
flowchart TD
    A["InvoiceService"] --> B["CustomerService"]
    B --> C["HttpCustomerClient"]
    A --> D["InvoiceRepository"]
    A --> E["PaymentGateway"]
    A --> F["Clock"]
~~~

When tracing a business flow, do not stop at the list of fields. Open the methods invoked along that execution path to identify which indirect dependencies could cause a unit test to touch the real environment. There is no need to simulate every underlying layer if a test at another level already verifies their integration contract; the goal is to identify the right boundary for the unit under test.

## 3. Classifying Dependencies to Decide Whether to Replace Them

A practical approach is to classify by the behavior the dependency provides, rather than looking solely at the class name.

| Dependency group | Examples | Characteristics during testing | Typically appropriate handling |
| --- | --- | --- | --- |
| Infrastructure and I/O | JDBC repository, HTTP client, file system, email sender, message broker | Accesses out-of-process resources or has side effects | Replace with a mock, stub, or fake depending on what needs verification |
| Non-deterministic sources | System clock, random UUID, random numbers | Same inputs can produce different results depending on time or run | Inject a Clock, ID generator, or deterministic value source |
| Pure business logic | Tax calculation function, discount rules, simple mapper | Deterministic output for given inputs, no I/O | Usually keep the real implementation |
| Data objects | Record, DTO, value object, collection | Holds data and minor rules, easy to construct directly | Construct real objects in the test |
| Immutable configuration | InvoicePolicy, EmailSettings loaded at startup | Fixed values over the test lifecycle | Pass real configuration, typically an immutable object/record |
| Collaborating business services | TaxPolicy, CustomerEligibilityPolicy | May be important logic to execute for real or an independent unit | Decide based on test scope and business responsibility |

### 3.1. Infrastructure Dependencies

Repositories, payment gateways, notification services, and HTTP clients usually fall outside the logic to be verified in a unit test. An InvoiceService test does not need to check whether a JDBC driver writes real data or whether a payment API is available. It needs to verify that InvoiceService requests the right action with the right data.

If you need to verify SQL queries, mapping, serialization, or HTTP contracts, write an appropriate integration test or contract test. A mock does not prove that connection configuration or real queries work.

### 3.2. Non-Deterministic Dependencies

Time and randomness commonly cause hard-to-reproduce failures:

- Assertions comparing a timestamp against the current time can drift due to latency.
- Tests for expiration after a duration may depend on timezone or machine speed.
- Different UUIDs on every run make assertions difficult to stabilize.
- Random retry/backoff makes it impossible for the test to control wait counts.

It is not strictly necessary to mock system classes. Java already has the **java.time.Clock** abstraction for supplying time. For IDs, you can use a small functional interface or an injected generator function. The test supplies fixed values to verify the logic.

### 3.3. Pure Logic and Data Objects

A pure monetary calculation function, an InvoiceRequest record, or a Money value object usually does not need to be mocked. Using the real implementation allows the test to verify meaningful behavior.

For example, if **TaxRules.calculate(subtotal, rate)** simply multiplies two values and rounds according to explicit rules, mocking TaxRules causes the InvoiceService test to skip the very calculation it might need to verify. Only extract TaxRules into an independent dependency when there is a design reason, such as tax policy varying by region or coming from another source.

### 3.4. Configuration and Business Services

Immutable configuration should usually be passed as real data. Mocking a record just to return a fixed tax rate makes the test harder to understand.

For a business service like **CustomerEligibilityPolicy**, ask whether the current test is verifying that policy. If yes, use the real implementation to protect the rules. If the goal is only to verify that InvoiceService reacts properly when a customer is eligible or ineligible, you can substitute a small stub to control the outcome. A dependency may be kept real in one unit test and replaced in another because the two tests have different goals.

## 4. Process for Identifying Dependencies to Replace

Follow this sequence before writing tests:

1. **Identify the behavior under test.** Choose a public method and describe the business outcome to protect, for example "issue an invoice after payment succeeds."
2. **Trace the execution path.** Note the fields read, methods called, objects instantiated, and static calls appearing in that branch.
3. **Mark external boundaries.** Look for DB, network, files, email, message brokers, time, randomness, environment variables, and global state.
4. **Evaluate determinism.** Given the same inputs, does the dependency produce stable results and run fast within the test process? Does it have side effects?
5. **Decide what needs to be controlled.** If the test needs to verify outbound requests, a mock may fit. If fixed response data is needed, a stub suffices. If simple readable state is needed, a fake may be clearer.
6. **Keep valuable logic real.** Let real business rules and data objects run when they are within the scope of the test.
7. **Create dependency injection points.** Bring the boundaries that need control in through the constructor or an appropriate abstraction.
8. **Re-check complexity.** If too many objects must be mocked to exercise a simple behavior, consider splitting responsibilities or reducing the class's dependencies.

A quick checklist table can help keep reviews consistent:

| Question | If the answer is "Yes" | Suggested action |
| --- | --- | --- |
| Does it call a DB, HTTP, filesystem, or messaging system? | The unit test might touch real resources | Create a port and replace with a double |
| Does it read time or random values? | Test results are hard to reproduce | Inject a deterministic time/ID source |
| Does it depend on environment variables or mutable singletons? | The test depends on configuration and shared state | Move configuration into an immutable object or isolate the state source |
| Does it only perform pure calculations? | No external environment needed | Keep the real implementation |
| Is it only a DTO/value object? | Easy to create and control directly | Use the real object |
| Do we need to verify interactions with the dependency? | Interaction is part of the contract | Verify the exact action and required arguments |
| Do we only need a response to exercise a branch? | No need to verify interaction details | Stub the response; avoid redundant verify calls |

## 5. Moving from Hidden Dependencies to Constructor Injection

Consider an invoice-issuing service. The following example illustrates a hard-to-test design because the business class creates infrastructure objects and reads the time itself:

~~~java
import java.time.Instant;
import java.util.UUID;

public final class InvoiceService {
    public Invoice issue(InvoiceRequest request) {
        String id = UUID.randomUUID().toString();
        Instant issuedAt = Instant.now();

        PaymentGateway payments = new HttpPaymentGateway();
        InvoiceRepository repository = new JdbcInvoiceRepository();
        InvoiceNotifier notifier = new SmtpInvoiceNotifier();

        String paymentId = payments.charge(
                request.customerId(), request.total());

        Invoice invoice = new Invoice(
                id, request.customerId(), request.total(),
                issuedAt, paymentId);

        repository.save(invoice);
        notifier.send(invoice);
        return invoice;
    }
}
~~~

Design issues that can be spotted immediately:

- **HttpPaymentGateway**, **JdbcInvoiceRepository**, and **SmtpInvoiceNotifier** are instantiated inside the method, so tests cannot replace them.
- **Instant.now()** reads the system clock directly.
- **UUID.randomUUID()** generates a different ID on each run.
- The method both orchestrates business logic and decides how to create and configure infrastructure.

We move the dependencies that need control into the constructor:

~~~java
import java.math.BigDecimal;
import java.time.Clock;
import java.time.Instant;
import java.util.Objects;

public final class InvoiceService {
    private final InvoiceRepository repository;
    private final PaymentGateway payments;
    private final InvoiceNotifier notifier;
    private final Clock clock;
    private final InvoiceIdGenerator ids;

    public InvoiceService(
            InvoiceRepository repository,
            PaymentGateway payments,
            InvoiceNotifier notifier,
            Clock clock,
            InvoiceIdGenerator ids) {
        this.repository = Objects.requireNonNull(repository);
        this.payments = Objects.requireNonNull(payments);
        this.notifier = Objects.requireNonNull(notifier);
        this.clock = Objects.requireNonNull(clock);
        this.ids = Objects.requireNonNull(ids);
    }

    public Invoice issue(InvoiceRequest request) {
        Objects.requireNonNull(request, "request");

        if (request.customerId() == null
                || request.customerId().isBlank()
                || request.total() == null
                || request.total().signum() <= 0) {
            throw new IllegalArgumentException("Invalid invoice request");
        }

        String paymentId = payments.charge(
                request.customerId(), request.total());

        Invoice invoice = new Invoice(
                ids.nextId(),
                request.customerId(),
                request.total(),
                Instant.now(clock),
                paymentId);

        repository.save(invoice);
        notifier.send(invoice);
        return invoice;
    }
}

record InvoiceRequest(String customerId, BigDecimal total) {}

record Invoice(
        String id,
        String customerId,
        BigDecimal total,
        Instant issuedAt,
        String paymentId) {}

interface InvoiceRepository {
    void save(Invoice invoice);
}

interface PaymentGateway {
    String charge(String customerId, BigDecimal amount);
}

interface InvoiceNotifier {
    void send(Invoice invoice);
}

@FunctionalInterface
interface InvoiceIdGenerator {
    String nextId();
}
~~~

Key aspects of the change:

- **InvoiceService** only knows the contracts it needs; it does not decide how JDBC, HTTP, or SMTP connections are created.
- **Clock** is a built-in abstraction in Java. Production can use **Clock.systemUTC()**, while tests can use **Clock.fixed(...)**.
- **InvoiceIdGenerator** is a small functional interface. Production can implement it with UUID; tests pass a lambda returning a fixed ID.
- **Invoice**, **InvoiceRequest**, and **BigDecimal** remain real objects. There is no need to create mocks for data.
- Input validation and orchestration logic still execute for real in unit tests.

The infrastructure interfaces are declared in the example to clarify boundaries. In a real project, place interfaces where they fit the existing architecture; do not create a new interface just to replace a simple, pure, stable class.

### 5.1. Creating Real Implementations at the Composition Root

The application needs a place to wire concrete implementations together, typically dependency injection configuration or a composition root. That part can instantiate the real client, repository, and notifier:

~~~java
InvoiceService invoiceService = new InvoiceService(
        new JdbcInvoiceRepository(dataSource),
        new HttpPaymentGateway(httpClient),
        new SmtpInvoiceNotifier(mailClient),
        Clock.systemUTC(),
        () -> java.util.UUID.randomUUID().toString());
~~~

This is an illustrative wiring example; the infrastructure classes and configuration variables depend on the specific application. Creating infrastructure objects at the composition root keeps instantiation responsibilities out of business logic. In unit tests, the test creates InvoiceService with its own replacement implementations.

### 5.2. Testing with Deterministic Dependencies

A success test can use mocks for the I/O ports, a fixed Clock, and an ID generator returning a stable ID:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

import java.math.BigDecimal;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class InvoiceServiceTest {
    @Mock InvoiceRepository repository;
    @Mock PaymentGateway payments;
    @Mock InvoiceNotifier notifier;

    @Test
    void issuesInvoiceWithControlledTimeAndId() {
        Clock clock = Clock.fixed(
                Instant.parse("2026-04-15T10:00:00Z"),
                ZoneOffset.UTC);

        InvoiceService service = new InvoiceService(
                repository,
                payments,
                notifier,
                clock,
                () -> "inv-001");

        BigDecimal total = new BigDecimal("110.00");
        when(payments.charge("customer-01", total))
                .thenReturn("payment-001");

        Invoice result = service.issue(
                new InvoiceRequest("customer-01", total));

        Invoice expected = new Invoice(
                "inv-001",
                "customer-01",
                total,
                Instant.parse("2026-04-15T10:00:00Z"),
                "payment-001");

        assertEquals(expected, result);
        verify(repository).save(expected);
        verify(notifier).send(expected);
    }
}
~~~

The test above verifies the real logic of InvoiceService: validating the request, charging payment, building the invoice with controlled time and ID, saving the invoice, and sending the notification. Mocks replace the boundaries with side effects; Clock and the ID generator provide deterministic data.

There is no need to mock Clock because **Clock.fixed(...)** is already a real, simple, and deterministic implementation. This is an example showing that replacing dependencies does not mean using Mockito for everything.

## 6. Choosing the Right Test Double for Each Dependency

Once boundaries are identified, choose a double based on the question the test needs to answer:

| Purpose | Replacement approach | Example in InvoiceService |
| --- | --- | --- |
| Provide a response to exercise a branch | Stub | PaymentGateway returns a fixed transaction ID |
| Verify requests sent across a boundary | Mock | Verify repository saves the invoice, notifier sends the right invoice |
| Simulate simple readable state | Fake | In-memory repository holding saved invoices |
| Keep real implementation but selectively observe | Spy | Observe a fake repository in a specific case |
| Control time | Fixed implementation | Clock.fixed(...) |
| Control identifiers | Small fake/lambda | ID generator returning "inv-001" |

A fake repository can be useful if the goal is to read state back after calling the service:

~~~java
import java.util.HashMap;
import java.util.Map;

final class InMemoryInvoiceRepository implements InvoiceRepository {
    private final Map<String, Invoice> invoices = new HashMap<>();

    @Override
    public void save(Invoice invoice) {
        invoices.put(invoice.id(), invoice);
    }

    Invoice findById(String id) {
        return invoices.get(id);
    }
}
~~~

This fake fits unit tests that need a minimal repository. It does not simulate transactions, concurrency locks, queries, or constraints of a real database. Choose a fake because in-memory state is sufficient for the test's goal, not because a fake can fully represent production infrastructure.

## 7. Signs That a Class Is Hard to Test

Several warning signs often appear together:

- The constructor takes no dependencies, yet methods create multiple clients, repositories, or services.
- A method directly calls **Instant.now()**, **new Date()**, **UUID.randomUUID()**, or random APIs.
- The class reads environment variables, system properties, mutable singletons, or static service locators in multiple places.
- Unit tests must spin up a database, HTTP server, or messaging service just to test a single logic branch.
- Tests fail depending on execution order because tests share static state or shared resources.
- Testing a simple behavior requires configuring many mocks and deep stubs across multiple call layers.
- A single class holds business rules while also managing connections, protocol formatting, retries, and sending notifications.

These signs do not automatically mean adding an interface for every call. They suggest revisiting responsibility boundaries. You can move I/O into an adapter, pass Clock into the constructor, extract a pure business policy, or split an oversized service into parts with clear purposes.

### 7.1. When Should You Not Replace a Dependency?

Do not replace a dependency just because it is another class. Consider keeping it real when:

- The object is an easy-to-create record, DTO, value object, or collection.
- The function only performs pure computation with deterministic results.
- The collaborator's real behavior is an important part that the unit test needs to protect.
- Creating the object is cheap, has no I/O, and is not tied to the environment.
- Mocking would force the test to duplicate the implementation's own logic, making the test lose value.

For example, mocking **BigDecimal**, **List**, **InvoiceRequest**, or a simple Money object usually complicates tests without providing useful isolation.

### 7.2. When Should You Extract an Interface?

An interface is useful when it represents a boundary whose implementation can vary: persisting data, charging payments, sending notifications, querying external services, or providing non-deterministic data sources. An interface is also useful when multiple valid implementations exist or when a contract needs to be shared across modules.

You do not need an interface just so Mockito can mock a class. Mockito can mock classes in many cases; the decision to create an abstraction should come from design and business/infrastructure boundaries, not from tool limitations.

## 8. Common Design and Testing Mistakes

| Mistake | Consequence | Adjustment |
| --- | --- | --- |
| Mocking every dependency listed in the constructor | Tests do not execute real logic of important collaborators | Keep domain logic and value objects real; replace the right boundaries |
| Instantiating repositories/clients inside methods | Tests cannot pass replacement implementations | Constructor injection or an appropriate factory/port |
| Using static mocks for Clock or UUID in every test | Tests depend on static mocking mechanics and become harder to read | Inject Clock or an ID generator |
| Creating an interface for every small class | Many meaningless abstractions | Create seams only at boundaries where implementations need to vary |
| Using a mock repository to simulate all complex data behavior | Stubs become a fragile replica of the repository | Use an appropriate fake or an integration test |
| Verifying every internal call | Tests break easily during refactoring | Verify effects and contract-level interactions |
| Sharing mock/static state across multiple tests | Tests become order-dependent and potentially flaky | Create fresh doubles per test and eliminate shared state |

A good unit test typically only needs a handful of replaced dependencies. If a class has too many boundaries that require stubbing, examine whether it is orchestrating too many responsibilities. Reducing dependencies often improves both testability and code readability.

## 9. Practice Exercises

Use the InvoiceService example in this lesson to carry out the exercises:

1. Read a service class in your project. List the fields, constructor parameters, **new** calls, static calls, and global state sources used in one public method.
2. Classify each item as infrastructure/I/O, non-deterministic source, pure business logic, data object, or immutable configuration.
3. For each dependency, write one sentence explaining why it should be replaced or why the real implementation should be kept.
4. Refactor a system time call into a **Clock** dependency. Write a test using **Clock.fixed(...)** and verify the timestamp remains unchanged across runs.
5. Replace a client created inside a method with an interface/port passed through the constructor. Write a test proving the service sends the right data to the port.
6. Try keeping a pure calculator on its real implementation. Compare this test with the approach of mocking the calculator; determine which approach protects the calculation rules.
7. If a fake repository is needed, write a minimal in-memory implementation and explicitly note which behaviors of a real database the fake does not simulate.

### Self-Assessment

You have identified dependencies properly if you can clearly explain:

- Which part is the logic of the class under test, and which part is work delegated to another component?
- Which dependencies access the environment or produce non-deterministic results?
- Does the test need to control responses, verify interactions, or read back state?
- Which parts should stay real so the test still verifies business logic?
- Which dependency injection points make the class testable without creating unnecessary abstractions?

When you can answer these questions before writing Mockito stubbing, you will choose test doubles intentionally, reduce reliance on the environment, and create unit tests that are more resilient when code is refactored.
