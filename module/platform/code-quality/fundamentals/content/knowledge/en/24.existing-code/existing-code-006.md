# Creating Dependency Seams to Improve Testability

> **Chapter:** Existing Code  
> **Module:** CODE_QUALITY_FUNDAMENTALS — understanding the properties that determine whether source code is reliable, understandable, and easy to change.

## Learning Objectives

After this lesson, you will be able to:

1. Explain a **dependency seam (test seam)** as a place where a dependency can be swapped or controlled during testing without modifying the business logic under test.
2. Recognize dependencies that make existing code hard to test: databases, networks, filesystems, system clocks, random numbers, global variables, static calls, singletons, and direct object instantiation.
3. Distinguish **logic needing verification** from **infrastructure providing data or side effects**, placing boundaries where they are meaningful.
4. Incrementally introduce seams into legacy Java code via constructor injection, interfaces/ports, adapters, time parameters, or passed-in functions.
5. Write characterization tests to record current behavior before decoupling dependencies, while separating behavior to preserve from known defects.
6. Use fakes, stubs, or mocks appropriately to verify outcomes, errors, and critical interactions without turning tests into mirrors of the implementation.
7. Combine unit tests with integration/contract tests to verify adapters and real environments at the right boundaries.
8. Avoid premature abstraction, overly broad test seams, or designing solely for mocking; choose small, verifiable improvement steps commensurate with risk.

## 1. Why Is Existing Code Often Hard to Test?

A class in a legacy system might compute business logic while also opening a database connection, reading the system clock, writing files, and sending emails:

~~~java
final class MonthlyStatementJob {
    void run(long customerId) throws Exception {
        var connection = DriverManager.getConnection(
                "jdbc:postgresql://localhost:5432/shop",
                "app", "secret");

        var statement = connection.prepareStatement(
                "select balance from customer_account where id = ?");
        statement.setLong(1, customerId);

        var result = statement.executeQuery();
        if (!result.next()) {
            throw new IllegalArgumentException("Customer not found");
        }

        long balanceVnd = result.getLong("balance");
        long generatedAt = System.currentTimeMillis();

        String content = "Balance: " + balanceVnd
                + ", generatedAt: " + generatedAt;

        Files.writeString(
                Path.of("statements", customerId + ".txt"),
                content);

        new SmtpClient().send(
                "customer@example.test",
                "Monthly statement",
                content);
    }
}
~~~

This is a simplified example illustrating directly instantiated dependencies; the connection details are placeholder data. A real application must obtain configuration and secrets from secure configuration management and close JDBC resources properly, such as with try-with-resources. When wanting to verify the statement-generation rules, a test faces many concerns outside the logic:

- A database must be running with the right data.
- Connections, credentials, and schemas must be configured.
- Content generation timestamps vary by the machine's clock.
- Files are written to the real filesystem.
- Emails might actually be sent or require a fake SMTP server.
- Tests may leave data or side effects behind after running.

If you only want to verify that a balance of 250,000 VND appears in the statement content, starting up a database, filesystem, and SMTP server is far too many dependencies. Tests easily become slow, flaky, hard to diagnose, and hard to run independently.

The issue is that **business logic has no boundary for receiving data and controlling side effects**. We need a place in tests to replace the database with a fake data source, replace the real clock with a fixed timestamp, and replace SMTP with an email recorder.

The place that enables this is a **test seam**.

## 2. What Is a Test Seam?

A test seam is a point in the structure or execution flow where you can alter how a dependency is supplied or how a behavior is performed without rewriting the logic under test.

Examples:

- Replacing a PostgreSQL repository with an in-memory repository.
- Passing a fixed `Clock` instead of `Instant.now()` or `LocalDate.now()`.
- Replacing an email sender with a fake that only records recipients and content.
- Passing a file-reading function instead of calling the filesystem directly.
- Replacing a real HTTP client with a test adapter returning deterministic responses.
- Providing a fixed-seed random generator for an algorithm needing repeatability.

### A Seam Does Not Have to Be an Interface

A decoupling seam can be created using:

- Interfaces and dependency injection.
- Constructors accepting objects or interfaces.
- Function parameters receiving a value or callback.
- Factories/providers passed in from outside.
- Adapters wrapping static APIs or third-party libraries.
- Process boundaries, HTTP ports, or databases in integration tests.

Adding an interface does not automatically create a good test seam. If the interface does not sit between the logic under test and the dependency to swap, it merely adds a pass-through layer.

### Distinguishing Three Concepts

| Concept | Role | Example |
| --- | --- | --- |
| **Dependency** | A component the logic relies on | Repository, Clock, EmailSender |
| **Seam** | A point allowing how the dependency is supplied or executed to be swapped | Constructor accepting EmailSender |
| **Test double** | A substitute component used in tests | FakeEmailSender storing a list of emails |

A dependency is what gets used; a seam is the location enabling it to be swapped; a test double is one way to leverage a seam in testing.

## 3. Separate Logic from Side Effects

Before editing code, identify which parts are business decisions and which parts interact with the outside world.

For the statement example:

| Part of Work | Type | Appropriate Verification |
| --- | --- | --- |
| Selecting the balance to put in the statement | Application logic | Unit/component test |
| Determining timestamp formatting | Rule-based logic | Unit test with fixed Clock |
| Querying PostgreSQL balance | Infrastructure | Repository integration test |
| Writing statement file | Filesystem side effect | Adapter test on temporary directory |
| Sending email | External side effect | Fake in unit tests; contract/integration tests for adapter |
| Running the whole scheduled job | Orchestration | Component test or scoped integration test |

Separating does not mean every operation must become an interface. The goal is that **logic can be tested without executing unrelated side effects**.

A practical rule: place seams where technology, environment, time, data, or side effects vary; keep pure calculations simple for direct testing.

## 4. Start with Characterization Tests

With legacy code, we often lack complete specifications. Before moving dependencies, record existing behavior with **characterization tests**.

These tests answer: "Given these inputs and conditions, what does the system currently do?" They provide a baseline so refactoring does not unintentionally alter behavior.

For example, if the balance-formatting method currently produces content like this:

~~~java
final class StatementFormatter {
    String format(long balanceVnd, long generatedAtMillis) {
        return "Balance: " + balanceVnd
                + ", generatedAt: " + generatedAtMillis;
    }
}
~~~

You can record the current result:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

class StatementFormatterTest {
    @Test
    void formatsBalanceAndTimestamp() {
        StatementFormatter formatter = new StatementFormatter();

        assertEquals(
                "Balance: 250000, generatedAt: 1735689600000",
                formatter.format(250_000L, 1_735_689_600_000L));
    }
}
~~~

This test does not claim the current format is the best design. It serves as a **behavior anchor** while creating seams.

### How Do Characterization Tests Differ from Specification Tests?

- **Characterization tests** record existing behavior, including behavior not described in documentation.
- **Specification tests** verify desired behavior against confirmed requirements.
- **Regression tests** protect a behavior or fixed bug from reoccurring.

If you spot a defect while recording current behavior, do not quietly turn that defect into a requirement just because the old test is green. Record current behavior, confirm the desired outcome, and write a separate specification test for the fix.

### No Need to Freeze All Legacy Behavior

Legacy code may exhibit randomness, machine timezone dependence, database ordering, or unstable test data. Only record meaningful behavior that needs protection. If a full-output snapshot test is unstable, control the time source or assert only the contracted parts to preserve.

## 5. Seams via Constructor Injection

The most direct way to create a seam in Java is passing dependencies into the constructor. Instead of creating a database repository and email client inside a method, the class receives what it needs from outside.

~~~java
import java.time.Clock;
import java.time.Instant;
import java.util.Objects;

interface BalanceRepository {
    long findBalanceVnd(long customerId);
}

interface StatementSender {
    void send(long customerId, String content);
}

final class StatementService {
    private final BalanceRepository balances;
    private final StatementSender sender;
    private final Clock clock;

    StatementService(
            BalanceRepository balances,
            StatementSender sender,
            Clock clock
    ) {
        this.balances = Objects.requireNonNull(balances);
        this.sender = Objects.requireNonNull(sender);
        this.clock = Objects.requireNonNull(clock);
    }

    void sendStatement(long customerId) {
        long balanceVnd = balances.findBalanceVnd(customerId);
        Instant generatedAt = clock.instant();

        String content = "Balance: " + balanceVnd
                + ", generatedAt: " + generatedAt.toEpochMilli();

        sender.send(customerId, content);
    }
}
~~~

Key points:

- `StatementService` does not know whether the repository uses JDBC or in-memory storage.
- It does not instantiate an SMTP client itself.
- Time is supplied from outside.
- Tests can control data, time, and email sending.
- Application startup code can still wire real implementations.

### Composition Root: Where Real Implementations Are Wired

In a real application, a startup class or dependency injection container creates production adapters and passes them into the service:

~~~java
Clock clock = Clock.systemUTC();
BalanceRepository repository = new JdbcBalanceRepository(dataSource);
StatementSender sender = new SmtpStatementSender(smtpClient);

StatementService service =
        new StatementService(repository, sender, clock);
~~~

This is the composition root: the place aware of both application logic and concrete infrastructure to wire them together. The rest of the application does not need to instantiate dependencies in multiple places.

Constructor injection makes dependencies immediately visible when creating an object. If a class needs three components to operate, the constructor signature expresses that. It also spares tests from mutating private state or using reflection to inject dependencies.

## 6. Test Using Fakes Instead of Connecting to Real Services

A fake has simple behavior yet is realistic enough for tests. Example:

~~~java
import java.util.HashMap;
import java.util.Map;

final class InMemoryBalanceRepository implements BalanceRepository {
    private final Map<Long, Long> balances = new HashMap<>();

    void put(long customerId, long balanceVnd) {
        balances.put(customerId, balanceVnd);
    }

    @Override
    public long findBalanceVnd(long customerId) {
        Long value = balances.get(customerId);
        if (value == null) {
            throw new IllegalArgumentException("Customer not found");
        }
        return value;
    }
}

final class RecordingStatementSender implements StatementSender {
    private long lastCustomerId;
    private String lastContent;

    @Override
    public void send(long customerId, String content) {
        lastCustomerId = customerId;
        lastContent = content;
    }

    long lastCustomerId() {
        return lastCustomerId;
    }

    String lastContent() {
        return lastContent;
    }
}
~~~

Unit test using fixed data and time:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import org.junit.jupiter.api.Test;

class StatementServiceTest {
    @Test
    void sendsStatementWithBalanceAndFixedTime() {
        InMemoryBalanceRepository repository =
                new InMemoryBalanceRepository();
        repository.put(42L, 250_000L);

        RecordingStatementSender sender =
                new RecordingStatementSender();

        Clock fixedClock = Clock.fixed(
                Instant.parse("2025-01-01T00:00:00Z"),
                ZoneOffset.UTC);

        StatementService service =
                new StatementService(repository, sender, fixedClock);

        service.sendStatement(42L);

        assertEquals(42L, sender.lastCustomerId());
        assertEquals(
                "Balance: 250000, generatedAt: 1735689600000",
                sender.lastContent());
    }
}
~~~

The test runs without PostgreSQL or SMTP. It verifies that the service retrieves the right balance, uses the provided timestamp, and sends the expected content to the sender.

### Fake, Stub, Mock, and Spy

Terminology varies slightly across libraries, but is commonly distinguished as:

| Test Double | Purpose | Example |
| --- | --- | --- |
| **Stub** | Returns predefined data | Repository always returns balance 250,000 |
| **Fake** | Simple yet working implementation | Repository storing data in a Map |
| **Mock** | Tracks and verifies interactions | Verify sender was called exactly once |
| **Spy** | Wraps a real implementation to observe partially | Records calls then delegates |

You do not need mocks for every dependency. Fakes are often useful when readable, reusable behavior is needed; stubs fit when only a fixed response is needed; mocks are useful when **interaction is part of the contract**, such as never sending an email twice.

Avoid verifying excessive internal calls not part of the contract. Tests should prioritize meaningful outcomes and side effects so structural refactoring does not break numerous tests while behavior stays right.

## 7. Isolate Time Dependencies Using Clock

One easily overlooked dependency is the current time. Code directly calling `LocalDate.now()` or `Instant.now()` can yield different results depending on run date, timezone, or boundary timestamps.

Example payment-deadline check:

~~~java
import java.time.Clock;
import java.time.LocalDate;
import java.util.Objects;

final class PaymentDeadline {
    private final Clock clock;

    PaymentDeadline(Clock clock) {
        this.clock = Objects.requireNonNull(clock);
    }

    boolean isOverdue(LocalDate dueDate) {
        LocalDate today = LocalDate.now(clock);
        return today.isAfter(dueDate);
    }
}
~~~

Tests can fix the date:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.time.Clock;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneOffset;
import org.junit.jupiter.api.Test;

class PaymentDeadlineTest {
    @Test
    void isNotOverdueOnDueDate() {
        Clock clock = Clock.fixed(
                Instant.parse("2025-03-10T10:00:00Z"),
                ZoneOffset.UTC);

        PaymentDeadline deadline = new PaymentDeadline(clock);

        assertFalse(deadline.isOverdue(LocalDate.of(2025, 3, 10)));
    }

    @Test
    void becomesOverdueAfterDueDate() {
        Clock clock = Clock.fixed(
                Instant.parse("2025-03-11T00:00:00Z"),
                ZoneOffset.UTC);

        PaymentDeadline deadline = new PaymentDeadline(clock);

        assertTrue(deadline.isOverdue(LocalDate.of(2025, 3, 10)));
    }
}
~~~

`Clock.fixed` makes tests repeatable. Production can inject `Clock.systemUTC()` or a clock matching a defined business timezone.

### Be Careful with Timezones and Local Dates

If a payment deadline is defined in the store's local date, `LocalDate.now(clock)` must use a clock with the corresponding `ZoneId`. Do not default to UTC if the business relies on store timezone. Seams help test boundary conditions, yet **the timezone specification must still be confirmed**.

## 8. Create Seams for Filesystems, Networks, and Random Numbers

You do not always need a generic interface. A small adapter around an external API may suffice.

### Filesystem

Instead of having business logic call `Files.writeString` directly, create a port for saving content:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

interface StatementStore {
    void save(long customerId, String content) throws IOException;
}

final class FileStatementStore implements StatementStore {
    private final Path directory;

    FileStatementStore(Path directory) {
        this.directory = directory;
    }

    @Override
    public void save(long customerId, String content) throws IOException {
        Files.createDirectories(directory);
        Files.writeString(
                directory.resolve(customerId + ".txt"),
                content);
    }
}
~~~

In service unit tests, use a fake `StatementStore` recording the content. In adapter integration tests, use a temporary test directory to verify real file creation, encoding, and error handling.

### HTTP or External Services

An interface like `ExchangeRateProvider` allows injecting fixed rates in unit tests. The production adapter handles HTTP, timeouts, and response parsing; adapter tests verify serialization, status codes, and error handling at integration level.

Do not fake HTTP in every test and assume the adapter works properly. At least an appropriate test set verifying real request/response behavior or a contract test against a controlled mock server is needed.

### Random Numbers

If logic uses `new Random()` internally, tests struggle to reproduce a sequence. You can inject `RandomGenerator` or a small abstraction supplying fixed-seed values. Only do this when randomness affects behavior under test; do not build a random framework for code with no special testing requirements.

## 9. Wrap Static Dependencies, Singletons, and Direct Instantiation

Legacy code often calls static APIs or creates objects itself:

~~~java
final class LegacyInvoiceService {
    Invoice create(long customerId) {
        Customer customer = CustomerRegistry.get(customerId);
        String id = IdGenerator.next();
        Instant now = Instant.now();

        return new Invoice(id, customerId, customer.name(), now);
    }
}
~~~

Static calls and singletons hide data sources. Tests struggle to swap the registry, ID generator, and clock; global state can leak between tests.

One transition approach is creating boundary adapters:

~~~java
interface CustomerLookup {
    Customer find(long customerId);
}

interface InvoiceIdGenerator {
    String nextId();
}

final class LegacyCustomerLookup implements CustomerLookup {
    @Override
    public Customer find(long customerId) {
        return CustomerRegistry.get(customerId);
    }
}

final class LegacyInvoiceIdGenerator implements InvoiceIdGenerator {
    @Override
    public String nextId() {
        return IdGenerator.next();
    }
}
~~~

The service then receives these dependencies via its constructor, similar to section 5. Static calls still live inside the adapters, but business logic no longer directly depends on singletons.

### Not Every Static Method Needs Wrapping

A pure function like `Math.max(a, b)` or a stateless, deterministic parser can be called directly. Seams are needed when a dependency has **data sources, state, time, environment, or side effects** that must be substituted in tests.

Wrapping every static method in an interface bloats the design without meaningfully increasing testability.

## 10. Seams via Function Parameters and Factories

Some logic only needs a varying value, not a dependency object.

For example, a function filtering overdue invoices can accept `today`:

~~~java
import java.time.LocalDate;
import java.util.List;

final class InvoiceFilter {
    List<Invoice> overdueInvoices(
            List<Invoice> invoices,
            LocalDate today
    ) {
        return invoices.stream()
                .filter(invoice -> invoice.dueDate().isBefore(today))
                .toList();
    }
}
~~~

This pure function does not need to know about the system clock. An outer orchestrating layer reads the date from `Clock` and passes it in. That keeps logic simple and makes test conditions explicit.

A factory is a useful seam when an object is created inside a flow yet how it is created must vary:

- Real factory builds connections/adapters with production config.
- Test factory builds lightweight implementations.
- Tests can verify objects are created with the right config.

However, if there is only one stable dependency, passing the dependency directly into the constructor is usually more readable than a generic factory.

## 11. Decouple Dependencies in Small Steps in Existing Code

Do not start by rewriting the entire module. A low-risk roadmap:

1. **Choose a high-value behavior:** where testing is currently hard or bugs occur often.
2. **Read call paths and dependencies:** determine who creates objects, owns transactions, and performs I/O.
3. **Record behavior:** add characterization tests for key inputs and outcomes.
4. **Pick the smallest seam:** inject `Clock`, repository, sender, or specific adapter.
5. **Move instantiation outward:** keep wiring of real implementations in the composition root.
6. **Write test doubles:** fakes/stubs controlling data and side effects.
7. **Run tests and compare behavior:** verify refactoring did not unintentionally alter contracts.
8. **Add adapter integration tests:** verify interactions with real DB, files, or network.
9. **Remove legacy dependency paths:** avoid keeping two instantiation paths that let future code continue using the hard-to-test path.
10. **Iterate with evidence:** only expand to other areas when benefits are clear.

~~~mermaid
flowchart TD
    A["Select hard-to-test behavior"] --> B["Read callers and dependencies"]
    B --> C["Characterization tests"]
    C --> D["Create small seam"]
    D --> E["Inject dependencies from outside"]
    E --> F["Test with fakes / fixed clock"]
    F --> G["Adapter integration tests"]
    G --> H{"Behavior and contracts preserved?"}
    H -->|"No"| I["Investigate / fix / roll back recent step"]
    I --> C
    H -->|"Yes"| J["Remove legacy dependency path"]
    J --> K["Document new boundary"]
~~~

### When Stepping Incrementally Because Tests Are Insufficient

You can add a new constructor accepting dependencies while temporarily keeping the old constructor for compatibility. However, the old constructor should have a removal plan; if both linger long, new code may keep using the old path and the seam yields no value.

Do not delete or alter behavior just for structural neatness. Decouple dependencies first, then address defects or business changes as intentional steps with their own tests.

## 12. Choose the Right Type of Test Double

A test double should model **the contract the logic requires**, not replicate the entire infrastructure.

Example with `BalanceRepository`:

- `StatementService` unit tests: fake returning balance by customer ID.
- `JdbcBalanceRepository` tests: database tests verifying SQL, mapping, and missing-record handling.
- Contract tests: confirm real implementation and fake satisfy key behaviors if the fake is widely used.
- End-to-end: test the flow from request to outcome when risk demands it.

### Overly Simple Fakes Can Hide Bugs Too

A Map-based fake lacks transactions, constraints, collation, isolation, or SQL null semantics like PostgreSQL. Using only fakes, tests may stay green while the real repository is broken.

Therefore:

- Use fakes to test logic calling the repository.
- Use database integration tests to verify SQL and mapping.
- Use contract tests when multiple implementations exist.
- Do not simulate an entire database in a hand-rolled fake if maintenance costs exceed using test containers or an appropriate DB test.

### Interaction Mocking or State Verification?

If the contract is "send an email with this content," a recording fake can verify sent output. If the contract is "do not send an email on invalid data," a mock/spy can verify zero calls. But do not assert every getter or private method because those are implementation details.

## 13. Seams Must Not Weaken Security Testing

Creating fakes makes tests easier to write, yet be careful not to replace critical security controls with assumptions.

Examples:

- A fake `Actor` must not take permissions from client-controlled data if production derives them from a verified token.
- A fake repository might filter tenants in a Map while production SQL forgets the tenant condition.
- A fake payment gateway might always succeed while the real adapter times out after processing a transaction.
- A fake file store does not check filesystem permissions or symlinks.
- A fake clock does not simulate all timezones and calendar transitions.

Therefore, access-control testing requires testing policy logic **and** testing real query/HTTP boundaries where risk exists. Seams improve test control; they do not replace evidence from integration tests.

## 14. When a Seam Becomes Unnecessary Abstraction

Signs that too many layers were created:

- An interface has only one implementation, no needed variants, and provides no useful test boundary.
- Every method merely forwards arguments to the next class.
- Tests must construct ten objects just to invoke a pure calculation.
- A `FactoryProviderRegistry` is added just to replace one time call.
- Generic abstraction names fail to clarify dependencies or responsibilities.
- Test doubles must stub numerous methods unused by the logic.
- Every small change requires editing unnecessary interfaces/adapters.

You can use Java's standard `Clock` instead of creating a custom `TimeService` just to return current time. You can pass `LocalDate` into a pure function instead of creating an interface for every date calculation.

**A good seam serves a real varying boundary and makes tests/logic easier to understand.**

### Do Not Optimize Solely for Mockability

If tests are forced to mock private methods or use reflection to swap fields, the class may hold too many responsibilities. Yet the solution is not automatically adding an interface per method. Look for **business or infrastructure boundaries** where a dependency can be supplied from outside.

## 15. Common Issues When Introducing Seams into Legacy Code

| Issue | Why It Happens | How to Handle |
| --- | --- | --- |
| Constructor has too many parameters | Class owns multiple responsibilities or lacks meaningful grouping objects | Review boundaries; only group dependencies sharing lifecycle/responsibility |
| Tests must create many fakes | Logic depends on too many collaborators | Extract pure logic or narrow interfaces; avoid system-wide mocks |
| Fake and production behave differently | Fake does not model the real contract | Add contract/integration tests |
| Tests depend on execution order | Using static/global mutable state | Remove global state or reset via explicit lifecycle |
| Time tests flake | Reading real clock or machine timezone dependence | Inject `Clock` and specify `ZoneId` |
| Tests call real APIs | Dependency not yet swapped at boundary | Create adapter seam and separate contract tests |
| Refactoring changes output | Missing characterization tests or unclear specs | Confirm behavior, add tests, separate defects from refactoring |
| Both old and new constructors coexist | Migration incomplete | Deprecate if appropriate, migrate callers, and set removal milestone |
| Overly detailed mocks | Tests coupled to implementation | Assert contracted outcomes/side effects |
| Overly broad shared interface | Multiple domains forced together | Split ports by consumer needs |

## 16. Reviewing the Quality of a Test Seam

When reviewing a change that introduces a seam, ask:

1. Which dependency was previously instantiated or accessed inside the class?
2. Why does that dependency need to be swapped in tests?
3. Does the new seam sit at a meaningful boundary or merely add a forwarding layer?
4. Is business logic clear and free from mixed I/O?
5. Does production wire the right real adapter in the composition root?
6. Do test doubles reflect the required contract with clear limitations?
7. Are there integration/contract tests for what fakes cannot prove?
8. Could time, timezone, randomness, or global state still make tests non-deterministic?
9. Did it change public APIs or break legacy callers?
10. Can the old instantiation path be removed after migration?

A helpful review comment:

> "Injecting Clock into the constructor lets tests pin the timestamp. I want to confirm production still uses the store's ZoneId for payment deadlines; the test currently uses UTC. Could you add a near-midnight case in the business timezone or explain why UTC is the contract here?"

The comment focuses on **seam correctness and time contracts**, not merely requesting "add a mock."

## 17. Decision Example: Where Should Seams Be Created?

Suppose an order-processing class:

- Calculates total amount.
- Reads the current date.
- Queries inventory.
- Sends a reservation request.
- Saves the order.

There is no need to turn every operation into a dependency. You can classify:

| Component | Create a Seam? | Reason |
| --- | --- | --- |
| Pure line-item summation | Usually no | Deterministic input/output, test directly |
| Expiration date rule | Can pass `Clock` or date | Needs testing of timestamps and timezones |
| Inventory query | Yes | Database or external service |
| Sending reservation request | Yes | Side effect and failure/retry |
| Saving order | Yes | Persistence and transaction |
| Fixed string formatting | Usually no | Pure function, no external environment |

This prevents **turning the entire codebase into seams**. Open decoupling points only where dependencies need control or integration boundaries exist.

## 18. Practice Checklist

### Before Making Changes

- [ ] I have identified the behavior to test and why current tests are hard to write.
- [ ] I have read callers and how dependencies are constructed.
- [ ] I separated pure logic from I/O and side effects.
- [ ] I recorded current behavior with appropriate tests.
- [ ] I confirmed which behaviors are contracts and which are defects.

### When Creating Seams

- [ ] The seam sits at a meaningful boundary.
- [ ] Dependencies are passed from outside instead of created deep inside logic.
- [ ] Interface/adapter names express responsibilities.
- [ ] Interfaces are not created just because every class "should have an interface."
- [ ] Clock, timezone, randomness, and global state are controlled when they affect outcomes.
- [ ] The composition root wires production implementations clearly.
- [ ] Constructors and APIs are not widened arbitrarily.

### When Testing

- [ ] Fakes/stubs/mocks are chosen per the contract under test.
- [ ] Tests assert meaningful outcomes and side effects.
- [ ] Tests cover failure and boundary cases.
- [ ] Real adapters are verified by integration/contract tests where needed.
- [ ] Fakes are not used to substitute for evidence about SQL, permissions, or real communication.
- [ ] Tests do not depend on run order, system clock, or global state.

### After Refactoring

- [ ] Behavior is preserved or changed per confirmed specifications.
- [ ] Legacy dependency creation paths are removed or have a migration plan.
- [ ] Key callers use the new seam.
- [ ] Tests are faster and easier to diagnose within target scope.
- [ ] New abstractions do not introduce unnecessary coupling or boilerplate.

## 19. Common Misconceptions

**"To be testable, you must have an interface."** A constructor accepting `Clock`, a `LocalDate` parameter, or a pure function may suffice. Interfaces help when a contract boundary or multiple implementations are needed.

**"Mocking every dependency makes tests isolated."** Over-mocking can leave tests verifying only internal call patterns while real behavior goes untested.

**"A fake repository proves SQL is right."** Fakes do not run SQL; integration tests are needed for queries, mapping, constraints, and transactions.

**"Legacy code must be rewritten before it can be tested."** You can start with characterization tests, add one small seam, and migrate callers gradually.

**"Every static method must be wrapped."** Pure, deterministic functions can be called directly; prioritize wrapping stateful or side-effecting dependencies.

**"A fixed Clock suffices for all time tests."** You still must specify timezones, local calendars, daylight saving transitions, and business date rules.

**"More seams mean better tests."** Unnecessary seams make design harder to follow and tests tedious to set up.

**"A constructor with many dependencies just needs them bundled into a Context object."** If dependencies belong to different responsibilities, a Context hides the problem; re-examine class boundaries.

**"Test seams let you skip integration tests."** Seams support testing isolated logic; adapters and infrastructure still require verification at real boundaries.

**"Refactoring to add seams can fix old behavior at the same time."** Separate structural changes from defect fixes; confirm specs and test separately.

**"If unit tests are green, production wired the right adapter."** Unit tests may use fakes; verify the composition root, configuration, and real integration.

## 20. Practice Exercises

### Exercise A — Find Hidden Dependencies

Read the following class:

~~~java
final class ExpirationService {
    boolean expired(long expiresAtMillis) {
        return System.currentTimeMillis() > expiresAtMillis;
    }
}
~~~

Tasks:
1. Identify which dependency makes the result vary by execution time.
2. Propose a minimal seam using `Clock` or a time parameter.
3. Write two tests: exactly at expiration time and after expiration time.
4. Determine whether timezone matters if the value is defined as epoch milliseconds.

### Exercise B — Add Seams Without Rewriting the Module

A legacy class creates a JDBC connection itself, calls SMTP, and writes files. Choose an order for decoupling dependencies. For each step, specify needed characterization tests, seams, test doubles, and integration tests.

### Exercise C — Fake or Integration Test?

A repository has a method finding an order by ID and tenant. Classify what evidence is needed for:
- Service logic rejecting a different tenant.
- Real SQL containing the tenant condition.
- Mapping when no record is found.
- Timeouts and connection errors.
- HTTP response serialization.

Explain why a Map-based fake cannot prove all of these.

### Exercise D — Identify Unnecessary Abstraction

An `ApplicationContext` class holds 28 dependencies, and every service receives the entire context even when using only two dependencies. Analyze why this is not necessarily an improvement in testability. Propose how to narrow dependencies by constructor and responsibility.

### Exercise E — Controlled Refactoring

A service uses singleton `SystemSettings.current()` to read configuration and static `IdGenerator.next()`. Write a step-by-step migration plan including pre-refactor tests, adapters, constructor injection, composition root, and removal of old call paths.

## 21. Self-Check Questions

1. What is a test seam? Distinguish seam, dependency, and test double.
2. Why is a class that both reads a database and sends emails hard to test as a unit?
3. How do characterization tests help when legacy code specs are incomplete?
4. Why must current behavior be distinguished from desired behavior?
5. How does constructor injection create a seam?
6. What is the responsibility of a composition root?
7. When should you use a fake, stub, mock, or spy?
8. Why do tests using a fake repository not prove production SQL is right?
9. How does `Clock.fixed` help test time? What timezone concerns remain?
10. When does a static method not need wrapping in an interface?
11. How can you create a seam for the filesystem while still testing the real file-writing adapter?
12. Why should you not mock every internal method?
13. How can a test seam unintentionally weaken security testing?
14. When is passing a time parameter directly better than creating a `TimeService`?
15. Why can a constructor with too many dependencies signal a class holds too many responsibilities?
16. Which tests should run at unit, component, integration, and contract levels?
17. How does incremental migration lower risk in legacy code?
18. How do you know a new seam actually makes testing easier instead of merely adding boilerplate?
19. Why must the composition root be verified even after unit tests pass?
20. Propose a seam for a hard-to-test dependency in a system you know, along with its test double and limitations.

## Key Takeaways

**Creating dependency seams means making the logic under test able to receive data and control side effects from outside.** Start by understanding existing behavior, recording contracts with characterization tests, then separating databases, networks, filesystems, time, or global state at meaningful boundaries. Use fakes and fixed clocks to test logic; use integration/contract tests to verify real adapters. Do not add interfaces for every function and do not use mocks to hide critical infrastructure. A good seam makes tests more stable, clarifies responsibilities, and enables improving legacy code incrementally while protecting **correctness, reliability, and changeability**.
