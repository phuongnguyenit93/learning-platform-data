# Using Test Doubles, Stubs, and Mocks for Their Intended Purpose

## Learning Objectives

After this lesson, you will be able to:

1. Explain how **test doubles** (substitute objects in testing) help control dependencies and observe the behavior of a unit of code.
2. Distinguish **dummy**, **stub**, **fake**, **spy**, and **mock** by their **role in a test**, rather than solely by the tool used to create them.
3. Choose between verifying **state/outcomes** and **interactions** according to the contract being protected.
4. Write Java unit tests with JUnit Jupiter and Mockito without tying tests too tightly to implementation details.
5. Recognize the limits of test doubles and choose integration tests or contract tests when verifying real-system behavior.

In the **CODE_QUALITY_FUNDAMENTALS** module, code quality is examined through the properties that determine whether code is **reliable, understandable, and easy to change**. **Testability** contributes to those properties: when changing business rules, teams need to quickly know which behaviors still hold, which broke, and where the defect lies.

A class calling a database, HTTP API, system clock, and notification service is hard to test if all those dependencies are instantiated directly inside its methods. **Test doubles** let us replace some collaborators with test-controlled objects. However, using more mocks does not automatically mean better testing. Choosing the wrong double can keep tests green while production fails, or break tests on behavior-preserving refactors.

## 1. What Is a Test Double and What Problem Does It Solve?

**Test double** is an umbrella term for an object substituted for a real collaborator in a test scenario. The term mirrors a "stunt double": it plays just the part the test needs to execute and observe behavior.

For example, a **CheckoutService** calculates totals, saves an order, and sends a notification. In a unit test verifying total calculation, we do not need to actually write to a database or send an email. We can:

- Supply a known price table so calculations are **deterministic**.
- Use an in-memory store to observe created orders.
- Use a mock to verify a notification command was issued for the right order.

These are distinct goals. Each type of test double has its own strengths, even if created by the same mocking framework.

### Practical Benefits

| Testing Goal | How Test Doubles Help | Limits to Remember |
| --- | --- | --- |
| **Determinism** | Return identical data for identical scenarios without network or real-time variance | Do not reflect every variation of real services |
| **Fast feedback** | No waiting on databases, APIs, or external mail systems | Fast tests do not prove real connections work |
| **Fault isolation** | When a unit test fails, scope narrows to the tested logic and double's contract | Incorrect doubles can mask real bugs |
| **Simulating hard cases** | Force dependencies to return errors, simulated timeouts, or boundary data | Real timing, concurrency, and protocols require separate checks |
| **Observing side effects** | Record commands to publish events, save data, or call external ports | Over-verifying interactions couples tests to internal code layout |

**Important:** Test doubles do not replace all integration tests. They are valuable when a test's question can be answered using a collaborator's known contract without verifying live external system behavior.

## 2. Distinguishing Dummy, Stub, Fake, Spy, and Mock

These terms follow the xUnit Patterns test double taxonomy. In practice, many people call any object created by Mockito a "mock," even when it only provides stubbed data. When discussing test design, name doubles by the **role the object plays in the test**.

| Type | Purpose | How It Works | Suitable Example |
| --- | --- | --- | --- |
| **Dummy** | Fills a parameter unused by the test case | Provides no meaningful behavior; may fail if called unexpectedly | A collaborator outside the logic branch being tested |
| **Stub** | Supplies predefined data or responses | Returns configured values, errors, or states to drive a scenario | Price catalog returning 120,000 VND for a specific SKU |
| **Fake** | Provides a simplified working implementation | Has logic close to the real collaborator, often in memory instead of DB/network | Repository storing and querying orders in a `Map` |
| **Spy** | Records interactions for post-execution inspection | Tracks calls, arguments, or order as needed | Event publisher recording received events in a list |
| **Mock** | Verifies expectations about an important interaction | Test sets expectations or verifies interactions after execution | Checking confirmation send command was issued once |

### 2.1. Dummy: Present Only to Satisfy Signatures

A dummy is passed because a constructor or method signature requires it, yet the branch under test **does not use it**. If readers cannot tell whether it might be invoked, the test becomes misleading.

For example, when testing early input rejection, the receipt-sending service will not be used. You can pass an object that fails immediately if accidentally called:

~~~java
ReceiptSender unusedSender = order -> {
    throw new AssertionError("Must not send a receipt here");
};
~~~

This object acts as a dummy while also catching unexpected interactions. However, if you need dozens of dummies just to test one simple condition, the production class likely has too many dependencies or the test is pitched at the wrong scope.

### 2.2. Stub: Controlling Indirect Inputs

A stub returns a chosen response:

~~~java
PriceCatalog priceCatalog = sku ->
        java.util.Optional.of(new java.math.BigDecimal("120000"));
~~~

When the code under test calls **priceCatalog.findUnitPrice(...)**, the deterministic price produces the expected calculation. Stubs work well to put the system into a specific state—item exists, item missing, or API errors.

Stubs are usually **not objects whose call counts you assert**. If the contract only requires computing the right amount, verify the amount—no need to assert every lookup method the service called.

### 2.3. Fake: A Simplified Stateful Implementation

A fake behaves closely like the real collaborator while omitting heavy infrastructure. For example, **InMemoryOrderStore** stores orders in a **Map** and supports lookup by ID.

Fakes help tests observe post-operation state without a database. Still, an in-memory `Map` does not verify **database key constraints, transactions, isolation, migrations, SQL mapping, concurrency, or timeouts**. Those properties require adapter or integration tests against a real system or representative environment.

### 2.4. Spy: Recording What Happened

A spy records calls so tests can inspect them afterward. You can write a **RecordingReceiptSender** holding a list of orders requested for receipt delivery.

In Mockito, **spy(...)** also means wrapping a **real implementation** so real methods run unless explicitly stubbed. Distinguish the **test spy role** from Mockito's **partial mocking mechanism**. Spying on a real object that performs I/O or holds state can trigger unwanted side effects; never use it merely to avoid designing clear collaborator boundaries.

### 2.5. Mock: Verifying a Contracted Interaction

A mock is valuable when **issuing a command** is an important output that the tester cannot observe through return values. For instance, after saving an order, the service must send a confirmation command for that order.

In Mockito:

~~~java
ReceiptSender receipts = org.mockito.Mockito.mock(ReceiptSender.class);

// Execute business logic on the class under test...

org.mockito.Mockito.verify(receipts).send(expectedOrder);
~~~

The **verify(...)** line is meaningful when the service's contract requires sending a receipt. It carries little value if it merely checks that the service called an internal helper to sum numbers, since helper structure or calls can change while results remain correct.

**Terminology takeaway:** An object created via **Mockito.mock(...)** may act purely as a stub when configured with **when(...).thenReturn(...)**. The framework API does not dictate the test double's role.

## 3. Choosing State Verification vs. Interaction Verification

A test can inspect several kinds of observable outputs:

- **Return values:** price, status, error, or order details.
- **Post-execution state:** saved records, mutated lists, computed data.
- **Collaborator interactions:** email send commands, emitted events, payment gateway calls, or persistence requests.
- **Committed non-functional properties:** time bounds, resource limits, ordering, retry counts, cancellation.

### State/Outcome Verification

Suitable when the result itself is the primary part of the contract. For example, if summing an order from two line prices, compare against the expected total—do not assert how many times **multiply(...)** ran.

~~~java
assertEquals(new java.math.BigDecimal("240000"), actual.total());
~~~

Outcome-based tests resist refactoring: you can replace a loop with a Stream, rename private methods, or reorganize internals and tests remain valid as long as behavior holds.

### Interaction Verification

Suitable when **issuing a command across a boundary** is itself what business rules protect. For example, successful checkout must emit the corresponding confirmation request.

~~~java
verify(receipts).send(actualOrder);
~~~

Here the interaction is observable at the service boundary. Yet using mocks to verify every call to **priceCatalog.findUnitPrice**, **idGenerator.nextId**, and **repository.save** in exact order makes tests rigid when those are mere implementation details.

### Selection Criteria

| Question to Answer | Preferred Verification Style |
| --- | --- |
| Does the function calculate the right amount? | Return value and boundary tests |
| Was the order saved under the right ID? | State of fake store or database integration test |
| Was a confirmation send request issued? | Mock/spy on **ReceiptSender** |
| When input validation fails, are charges avoided? | Verify **no interactions** with the side-effecting port |
| Does SQL enforce the unique constraint? | Integration test with an appropriate database |
| Does the HTTP client build the right schema and headers? | Adapter/contract test with a mock server or representative environment |
| Does reorganizing private methods break results? | Test via public behavior rather than verifying internals |

There is no rule that "state testing is always better than interaction testing" or vice versa. **Choose according to the contract and the risk being verified**.

## 4. Designing Testable Boundaries in Java

One reason teams end up over-mocking is business classes instantiating external dependencies inline:

~~~java
// Illustrates a structure that makes testing hard.
final class CheckoutService {
    Order place(String sku, int quantity) {
        // new JdbcOrderRepository(...)
        // new HttpPriceCatalog(...)
        // new SmtpReceiptSender(...)
        // Read clock or generate random ID directly
        // Then calculate price, save, and notify
        throw new UnsupportedOperationException("Example only");
    }
}
~~~

When pricing logic is tangled with database connections, HTTP, SMTP, and ID generation, tests must boot heavy infrastructure or reach deep into internals.

A more testable boundary **separates collaborator contracts** and **passes dependencies through the constructor**. Even so, create only meaningful interfaces; do not wrap every addition inside an interface.

### 4.1. Illustrative Business Code

In the following example:

- **PriceCatalog** supplies unit prices by SKU.
- **OrderStore** saves orders and allows lookup.
- **ReceiptSender** receives confirmation send commands.
- **OrderIdSource** generates order IDs.
- **CheckoutService** orchestrates a simple order placement.

~~~java
import java.math.BigDecimal;
import java.util.Objects;
import java.util.Optional;

record Order(
        String id,
        String sku,
        int quantity,
        BigDecimal total) {

    Order {
        Objects.requireNonNull(id, "id");
        Objects.requireNonNull(sku, "sku");
        Objects.requireNonNull(total, "total");
        if (id.isBlank() || sku.isBlank()
                || quantity <= 0 || total.signum() < 0) {
            throw new IllegalArgumentException("invalid order");
        }
    }
}

@FunctionalInterface
interface PriceCatalog {
    // Optional.empty() when SKU does not exist;
    // valid price is non-negative, non-null.
    Optional<BigDecimal> findUnitPrice(String sku);
}

interface OrderStore {
    void save(Order order);
    Optional<Order> findById(String id);
}

@FunctionalInterface
interface ReceiptSender {
    void send(Order order);
}

@FunctionalInterface
interface OrderIdSource {
    String nextId();
}

final class CheckoutService {
    private final PriceCatalog prices;
    private final OrderStore orders;
    private final ReceiptSender receipts;
    private final OrderIdSource ids;

    CheckoutService(
            PriceCatalog prices,
            OrderStore orders,
            ReceiptSender receipts,
            OrderIdSource ids) {
        this.prices = Objects.requireNonNull(prices, "prices");
        this.orders = Objects.requireNonNull(orders, "orders");
        this.receipts = Objects.requireNonNull(receipts, "receipts");
        this.ids = Objects.requireNonNull(ids, "ids");
    }

    Order place(String sku, int quantity) {
        if (sku == null || sku.isBlank() || quantity <= 0) {
            throw new IllegalArgumentException("invalid order request");
        }

        BigDecimal price = prices.findUnitPrice(sku)
                .orElseThrow(() ->
                        new IllegalArgumentException("unknown SKU: " + sku));
        if (price.signum() < 0) {
            throw new IllegalStateException("catalog returned negative price");
        }

        Order order = new Order(
                ids.nextId(),
                sku,
                quantity,
                price.multiply(BigDecimal.valueOf(quantity)));

        orders.save(order);
        receipts.send(order);
        return order;
    }
}
~~~

These types are **package-private** to keep the example self-contained. The code works with Java 17; the tests below use **JUnit Jupiter (JUnit 5)** and **Mockito**. Adding test dependencies should follow your project's build configuration.

**Important limitation:** The **save order then send confirmation** flow here only illustrates contracts and test doubles. In a real system, if sending fails after saving succeeds, the order ends up saved without a notification sent. A high-reliability workflow may use a **transactional outbox**, dedicated delivery state, controlled retry workers, or other suitable mechanisms. Mocks do not prove atomicity between a database and a notification system.

### 4.2. Assigning Roles to the Test Doubles

In unit tests for **CheckoutService**, we can choose:

- **Stub PriceCatalog:** returns a known price, driving the service into a predetermined scenario.
- **Fake OrderStore:** saves/queries in memory, allowing post-checkout state inspection.
- **Mock ReceiptSender:** verifies a confirmation command was sent for the created order.
- **Stub OrderIdSource:** returns a fixed ID so tests do not depend on random ID generation.

~~~mermaid
flowchart TB
    T[CheckoutServiceTest] --> S[CheckoutService]
    S --> P[PriceCatalog - stub]
    S --> R[OrderStore - in-memory fake]
    S --> N[ReceiptSender - mock]
    S --> I[OrderIdSource - stub]
    T --> A[Assert result and state]
    T --> V[Verify confirmation send command]
~~~

### 4.3. Unit Test Combining Stub, Fake, and Mock

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;

import java.math.BigDecimal;
import java.util.HashMap;
import java.util.Map;
import java.util.Optional;
import org.junit.jupiter.api.Test;

class CheckoutServiceTest {

    // Fake: stores and queries orders in memory, without SQL/transactions.
    private static final class InMemoryOrderStore implements OrderStore {
        private final Map<String, Order> byId = new HashMap<>();

        @Override
        public void save(Order order) {
            if (byId.putIfAbsent(order.id(), order) != null) {
                throw new IllegalStateException("duplicate order ID");
            }
        }

        @Override
        public Optional<Order> findById(String id) {
            return Optional.ofNullable(byId.get(id));
        }
    }

    @Test
    void placesOrderAndRequestsOneReceipt() {
        PriceCatalog catalog = sku ->
                Optional.of(new BigDecimal("120000")); // Stub
        OrderIdSource ids = () -> "O-001";              // Stub
        InMemoryOrderStore store = new InMemoryOrderStore();
        ReceiptSender receipts = mock(ReceiptSender.class); // Mock

        CheckoutService checkout = new CheckoutService(
                catalog, store, receipts, ids);

        Order actual = checkout.place("SKU-01", 2);

        assertEquals("O-001", actual.id());
        assertEquals(new BigDecimal("240000"), actual.total());
        assertEquals(Optional.of(actual), store.findById("O-001"));
        verify(receipts).send(actual);
    }

    @Test
    void unknownProductDoesNotPersistOrSendReceipt() {
        PriceCatalog missingProduct = sku -> Optional.empty();
        OrderIdSource ids = () -> "O-002";
        InMemoryOrderStore store = new InMemoryOrderStore();
        ReceiptSender receipts = mock(ReceiptSender.class);

        CheckoutService checkout = new CheckoutService(
                missingProduct, store, receipts, ids);

        assertThrows(IllegalArgumentException.class,
                () -> checkout.place("UNKNOWN", 1));

        assertTrue(store.findById("O-002").isEmpty());
        verifyNoInteractions(receipts);
    }
}
~~~

In the first test, **assertEquals** protects outcomes and state; **verify** protects a contracted interaction. The second test verifies the failure path: when the product is unknown, **no order is saved and no receipt is sent**.

**Note on "exactly once" calls:** In Mockito, **verify(mock).method(...)** checks for **exactly one** matching invocation by default. If business rules allow multiple notifications or retries at another layer, adjust expectations to match the contract. Avoid adding **verifyNoMoreInteractions(...)** to every collaborator automatically, as it can break tests when unrelated valid interactions are added later.

### 4.4. A Stub Can Also Be Created with Mockito

For example, replacing the `PriceCatalog` lambda with:

~~~java
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

PriceCatalog catalog = mock(PriceCatalog.class);

when(catalog.findUnitPrice("SKU-01"))
        .thenReturn(java.util.Optional.of(
                new java.math.BigDecimal("120000")));
~~~

Even though created with **mock(...)**, in this test the object **acts as a stub** because it supplies indirect inputs to `CheckoutService`. Avoid verifying how many times **findUnitPrice("SKU-01")** was called if the sole goal is computing the right total and lookup count is not part of the contract.

Remember that Mockito returns default values for unstubbed calls; tests must not rely on default return values to imply business contracts. Explicitly configure the scenarios under test, especially when **null**, **Optional.empty()**, or `0` carry distinct meanings.

## 5. When to Use a Spy and Common Confusions

If you want to observe recorded events without Mockito, you can write a simple recording spy:

~~~java
import java.util.ArrayList;
import java.util.List;

final class RecordingReceiptSender implements ReceiptSender {
    private final List<Order> sentOrders = new ArrayList<>();

    @Override
    public void send(Order order) {
        sentOrders.add(order);
    }

    List<Order> sentOrders() {
        return List.copyOf(sentOrders);
    }
}
~~~

In a test:

~~~java
RecordingReceiptSender receipts = new RecordingReceiptSender();

// After calling CheckoutService.place(...):
assertEquals(List.of(expectedOrder), receipts.sentOrders());
~~~

This is a **spy by role**: it records received commands for the test to inspect. This is useful when interactions are best inspected as an ordered list of events or when avoiding mocking framework dependencies on a small boundary.

### Distinguishing from Mockito.spy

Mockito also provides **spy(realObject)** to monitor or stub a **real implementation object**. When stubbing a spy with **when(spy.method()).thenReturn(...)**, the real method can execute during setup itself. To intercept the real call, **doReturn(value).when(spy).method()** is usually safer.

However, **partial mocking** makes tests harder to reason about: some methods run real logic, others are stubbed, and mutable object state can trigger side effects. Especially avoid spying on objects accessing databases, networks, or sending notifications just for convenience. When that temptation arises, re-examine whether dependencies can be separated cleanly at explicit boundaries.

## 6. Signs Tests Are Misusing Mocks

### 6.1. Verifying Implementation Details Instead of Behavior

An overly coupled example:

~~~java
// Illustrates a brittle test.
verify(priceCatalog).findUnitPrice("SKU-01");
verify(orderIdSource).nextId();
verify(orderStore).save(expectedOrder);
verify(receiptSender).send(expectedOrder);
verifyNoMoreInteractions(
        priceCatalog, orderIdSource, orderStore, receiptSender);
~~~

If the goal is simply "create an order with the right price, save it, and request a receipt," this test checks **every internal step**. Adding a cache or changing ID generation while honoring the contract can break the test needlessly.

A more focused approach verifies **the Order value**, **fake store state**, and **the receipt send command**. Only verify order when **order is part of the contract**, such as checking authorization before performing a sensitive side effect.

### 6.2. Mocking Value Objects and Pure Logic

Types like **Order**, **Money**, or pure calculation functions can usually be constructed with real small data. Mocking them can fake out the very logic needing verification.

~~~java
// Instead of mocking a monetary value, create a real one.
BigDecimal unitPrice = new BigDecimal("120000");
~~~

If a test needs to verify multiplication, run it on real values. Fakes or mocks help only when there is a **dependency boundary** to control.

### 6.3. Treating a Simple Fake as Proof for a Real Database

A fake `Map` can write and read data accurately, yet a real database also involves:
- Unique keys, foreign keys, column types, and length constraints.
- Transactions, isolation, deadlocks, or optimistic locking.
- ORM/SQL mappings, schema migrations, and null conventions.
- Concurrent transactions, latency, and connection failures.

If a test targets any of these properties, a fake is insufficient. You need an integration test against an appropriate database or a representatively configured adapter test.

### 6.4. Stubbing Every Call Even When Unneeded

A test filled with dozens of **when(...).thenReturn(...)** lines probably knows too much about many collaborators' internals. Unused stubs mislead readers into thinking they matter, while overly broad setup hides the real execution path.

To keep tests readable, stub only data that directly affects the scenario, use clearly named fixtures, and let tooling flag unused stubs when available.

### 6.5. Using Mocks to Dodge Designing Contracts

If it is unclear "what counts as a successful send," "whether missing returns null or Optional," or "whether retries can cause duplicate writes," mocks can still be scripted to return anything. A green unit test then proves an invented scenario rather than real requirements.

Clarify **the port contract** before stubbing or verifying. Valid inputs, outputs, errors, side effects, and concurrency behavior can all belong to the contract.

## 7. When Verifying Order, Call Count, or Zero Interactions Makes Sense

Not every interaction test is brittle. Some interactions are essential to correctness or safety.

| Contract | What Should Be Verified? | Reason |
| --- | --- | --- |
| Do not send notification on bad request | **verifyNoInteractions(...)** on sending port | Prevent unintended side effects |
| Payment charge must not be sent twice | Call count or idempotency at the right boundary | Prevent duplicate side effects |
| Do not persist data before authorization check | Side effect does not occur when unauthorized | Protect security boundary |
| Event must contain right order ID and total | Payload of emitted command/event | Service output includes a message |
| Must close resources after use | Resource released per contract | Prevent resource leaks |
| Query price table only once due to quota limit | Call count if quota is a stated requirement | Avoid exceeding API limits |

In Mockito, **ArgumentCaptor** lets you inspect an argument passed to a mock without constructing the entire object upfront:

~~~java
import org.mockito.ArgumentCaptor;

ArgumentCaptor<Order> captured =
        ArgumentCaptor.forClass(Order.class);

// After executing service:
verify(receipts).send(captured.capture());
assertEquals("SKU-01", captured.getValue().sku());
assertEquals(new BigDecimal("240000"), captured.getValue().total());
~~~

Use a captor only when checking properties of an emitted command. If you already have **actualOrder** and the contract requires sending that exact value, **verify(receipts).send(actualOrder)** can be simpler and easier to read.

If order genuinely matters, Mockito offers **InOrder**; yet never turn call order between independent collaborators into a rigid assumption. A refactor may reorder **unobservable** operations without violating business rules.

## 8. Making Time, Randomness, and Failures Testable

Not every test double is a repository or HTTP client. Another source of unstable tests is depending on **current time**, **random IDs**, or **asynchronous scheduling**.

### 8.1. Passing Clock Instead of Calling System Time Everywhere

Example of a coupon expiring at a specific timestamp:

~~~java
import java.time.Clock;
import java.time.Instant;
import java.util.Objects;

final class VoucherExpiry {
    private final Clock clock;

    VoucherExpiry(Clock clock) {
        this.clock = Objects.requireNonNull(clock, "clock");
    }

    boolean isExpired(Instant expiresAt) {
        Objects.requireNonNull(expiresAt, "expiresAt");
        return !Instant.now(clock).isBefore(expiresAt);
    }
}
~~~

Tests can provide a fixed clock:

~~~java
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import org.junit.jupiter.api.Test;

class VoucherExpiryTest {
    @Test
    void expiresAtTheExactDeadline() {
        Instant deadline = Instant.parse("2026-12-01T00:00:00Z");

        Clock before = Clock.fixed(
                deadline.minusMillis(1), ZoneOffset.UTC);
        Clock atDeadline = Clock.fixed(deadline, ZoneOffset.UTC);

        assertFalse(new VoucherExpiry(before).isExpired(deadline));
        assertTrue(new VoucherExpiry(atDeadline).isExpired(deadline));
    }
}
~~~

**Clock.fixed(...)** acts as a controlled time source, sparing tests from using **Thread.sleep(...)** to wait for real time. Subtracting one millisecond tests the boundary condition: at the exact deadline the voucher is expired per the illustrative contract.

### 8.2. IDs and Random Numbers

If code generates random IDs or uses random numbers to select branches, pass a generator via an interface or use a controlled-seed source in appropriate tests. **Never replace production security token generation with a predictable generator** just to make testing easier. When security testing is needed, verify properties of the real mechanism using suitable methods.

### 8.3. Schedulers and Asynchronous Work

For retries, timeouts, or scheduled work, it is best to separate **decision rules** from **waiting mechanisms**. Rule tests can use a fake clock/scheduler to advance time deterministically, avoiding long, unstable real-time sleeps.

However, a fake scheduler cannot catch every runtime race condition or resource issue. Add integration/concurrency tests for real runtime risks.

## 9. Mocks Do Not Replace Integration Tests and Contract Tests

A reliable application requires multiple verification levels, because each answers a different question.

| Verification Level | Question | Dependencies Typically Used |
| --- | --- | --- |
| **Unit test with stub/fake/mock** | Does the unit's logic hold given collaborators' assumed contracts? | Boundary test doubles |
| **Contract test** | Do both sides agree on schemas, value types, error codes, and semantics? | Provider/consumer contracts or contract suites |
| **Integration test** | Does the real adapter work properly with database, HTTP, broker, or library? | Real services, containers, protocol-level mock servers |
| **End-to-end test** | Do critical user flows traverse the system and yield expected outcomes? | Multiple live components together |
| **Resilience/load test** | How does the system behave under network faults, latency, overload, or concurrency? | Representative environment and load, fault injection where suitable |

### Example with OrderStore

A fake tells us `CheckoutService` **requested saving** the order and lets us read state back in memory. Yet to confirm **JdbcOrderStore** writes valid SQL, uses accurate money column types, enforces primary keys, and handles transactions properly, test the adapter with an appropriate database.

If the fake silently accepts duplicate IDs while the real database enforces a unique constraint, tests can miss an important difference. Define an **OrderStore contract** and run shared property tests on both the fake and real adapter; then test database-specific behaviors at the integration level.

### Example with PriceCatalog

A stub returning **Optional.of(120000)** does not verify that the real pricing server returns valid JSON, right currency units, right auth headers, or handles HTTP 404 properly. Tests for the HTTP adapter and API contract are required.

Avoid claiming "mocks passed so integration definitely works." Test doubles are **a tool for dividing verification responsibilities**, not proof replacing every layer.

## 10. Designing Test Doubles Close to the Contract Yet Still Simple

### 10.1. Do Not Over-Simulate

A homegrown fake database implementing transactions, SQL, isolation, locks, and dozens of error modes becomes a complex system of its own that still differs from the real database. If you need to verify those features, running tests against the real component is much more trustworthy.

In unit tests, keep only behaviors relevant to the contract at hand; hard-to-simulate properties belong at another test level.

### 10.2. Do Not Oversimplify to the Point of Hiding Bugs

A fake store that never rejects duplicate IDs can make a team forget duplicate-key error handling. A price catalog stub returning a price for every SKU can leave the "unknown SKU" error path untested.

Choose the **truly important properties of the contract** to reflect in doubles, and document clearly what is not simulated.

### 10.3. Do Not Share Mutable State Across Tests

A fake repository declared **static** and shared across tests can make outcomes depend on execution order. If one test saves order `"O-001"`, another test can fail on duplicate key or read leftover data from the prior test.

Each test should have independent fixtures or a reliable reset mechanism. The goal is tests running independently, runnable in isolation, and repeating identically.

### 10.4. Do Not Test Only Happy Paths

When a dependency can fail, also exercise:
- Missing data.
- Invalid or incomplete response payloads.
- Transient vs. non-retryable dependency errors.
- Side-effect failure after an earlier step succeeded.
- Timeouts or cancelled requests, when part of the contract.
- Duplicates from retried requests.

For scenarios involving I/O or concurrency, unit tests with doubles verify only **handling decisions**; add integration/resilience tests to verify real mechanisms.

## 11. A Workflow for Choosing a Test Double

When writing tests for a Java class, walk through these questions:

**Step 1 — Identify the contract to prove.** Is this test guarding a calculation result, state change, outgoing command, or error-handling reaction?

**Step 2 — Locate dependency boundaries.** Which parts are pure calculations, and which use network, database, time, randomness, or I/O? Substitute only with good reason.

**Step 3 — Choose the smallest double sufficient for the test.**

| If You Need... | Typically Choose... |
| --- | --- |
| A fixed value or predefined error | **Stub** |
| Simple store/lookup to inspect state | **Fake** |
| Verification that an important outgoing command occurred | **Mock** or **recording spy** |
| A required parameter unused by this branch | **Dummy** that may fail if called |
| Controlled time | **Clock.fixed** or contracted time source |
| Verification of protocols and real integration | **Adapter/integration/contract test**, rather than doubles alone |

**Step 4 — Write behavior-focused assertions.** Prefer results, state, and business-meaningful interactions. Avoid asserting individual helpers or uncontracted call orders.

**Step 5 — Track what the double did not verify.** If tests use a fake database, identify who tests SQL, transactions, and migrations. If tests use an HTTP stub, identify who tests serialization, status codes, and timeouts.

**Step 6 — Try a mental refactor.** If you change the algorithm while preserving inputs/outputs and promised side effects, will tests stay green? If not, the test may be too tightly coupled to internal structure.

## 12. Practice Scenario: Order Placement Fails During Notification

Suppose `CheckoutService` already saved order **O-001**, yet the email service timed out. The customer gets no response and retries the request. The team has two unit tests:

- **Test A:** Stub `ReceiptSender` to do nothing, then assert the order was saved.
- **Test B:** Mock `ReceiptSender` and verify it was called once.

Both pass, yet neither answers critical questions:
1. Was the first order already saved when notification failed?
2. Does retrying create a second order?
3. Might the email actually have been sent even though the client saw a timeout?
4. Is there a safe retry mechanism and delivery status tracking?

### Analysis

**Test A** proves part of the order-saving logic under a substituted dependency; **Test B** proves the service issued a send call. Neither proves the **real system** completes a single transaction and sends one accurate confirmation during mid-flow failure.

You must clarify business requirements: when an order counts as placed, what response returns on notification failure, and how duplicate requests are identified. A design might use an **idempotency key** for order creation and a **transactional outbox** for receipt commands; a delivery worker can retry per policy, while event consumption or redelivery still requires idempotency on the receiving side.

In unit tests, you can stub **ReceiptSender to throw** to verify how `CheckoutService` reacts, yet the system still needs integration tests and fault tests at the persistence/event boundary. What needs fixing may be the **business flow design**, not adding more `verify` calls.

### Example Code-Review Comment

> "The test currently verifies `ReceiptSender` was called, yet failure to send after saving the order lacks a clear contract. Callers may retry and create duplicate orders. Please define order state on send failure and deduplication behavior, then add contract tests plus integration tests at the persistence/notification boundary."

This comment ties testing directly to real risk rather than simply demanding "more mocks."

## 13. Common Mistakes

1. **Calling every test double a mock.** Leads to adding `verify` calls on objects meant solely to stub return data.
2. **Mocking the unit under test itself.** Tests end up verifying scripted behavior while bypassing real logic needing proof.
3. **Mocking simple value objects.** Loses opportunities to verify calculation accuracy and invariants.
4. **Verifying every internal call.** Small behavior-preserving refactors break tests.
5. **Using fakes to conclude real SQL/HTTP works.** Misses protocol, mapping, transaction, and configuration bugs.
6. **Spying on real objects performing I/O.** Unstubbed methods may hit the network or write data unexpectedly.
7. **Overlooking side-effect calls on error paths.** Risks sending notifications or charging payments when validation fails.
8. **Using contract-violating stub data.** E.g., stub returning a negative price when the real API guarantees non-negative values, sending tests down invalid states without noting intent.
9. **Sharing mutable fakes across tests.** Makes tests order-dependent and unstable.
10. **Mistaking green tests for complete evidence.** Good unit tests still need integration/contract tests at critical boundaries.

## 14. Practice Exercises

### Exercise 1 — Classifying Test Doubles

For each scenario, pick a test double type and explain:

1. Need a price catalog returning a fixed 50,000 VND to test quantity multiplication.
2. Need to verify a confirmation command was sent with the right order ID.
3. Need to save an order and read it back by ID without running a database.
4. A notification service parameter required in the constructor, unused in an invalid-input test branch.
5. Need to record emitted events in order to assert after execution.

*Hint:* (1) stub; (2) mock or spy; (3) fake; (4) dummy; (5) recording spy. One framework can construct several types, yet their roles differ.

### Exercise 2 — Choosing Durable Assertions

A **calculateTotal()** method uses two helpers **sumLines()** and **applyDiscount()**. The existing test only verifies both helpers were called once. After refactoring, the two helpers are merged while final totals stay unchanged.

Answer:
- Was the old test protecting the contract or implementation details?
- Which boundary cases should be asserted via outcomes?
- When is verifying a call necessary?

*Hint:* Assert computed totals, empty orders, discounts right at thresholds, and invalid discounts if defined by contract. Verify is valuable when a side effect or call count is a real commitment.

### Exercise 3 — A Fake Does Not Equal a Database

A fake repository permits saving two orders with the same **orderId**. In the real environment, the database rejects the second due to primary key collision.

Propose:
- What invariant belongs in the repository contract?
- What should the fake simulate in unit tests?
- What integration tests must still run against the real database?

*Hint:* Clarify behavior on duplicate keys; fakes can reject duplicates to test application logic. Database integration tests verify SQL constraints, transactions, and real mappings.

### Exercise 4 — Using a Mock at a Business Boundary

A method checks permissions before issuing a money-transfer command. When the caller lacks permission, the request must be rejected and **no command may be sent**.

Write pseudocode or a JUnit/Mockito test with two assertions:
1. The method returns the appropriate rejection error.
2. The transfer-gateway mock receives **zero interactions**.

*Hint:* Because a transfer command has side effects, asserting **no calls** is part of the security contract. There is no need to verify every internal permission helper.

### Exercise 5 — Time and Test Stability

A voucher test sleeps **2 seconds** and then asserts the voucher expired. The test occasionally fails in CI.

Explain why you should inject **Clock**, use **Clock.fixed** at two instants (before and right at the deadline), and what this still does not prove about real schedulers or distributed systems.

## 15. Knowledge Self-Check

**Question 1.** Does using **Mockito.mock(...)** mean the object always plays the mock role in test double terminology?

*Answer:* No. When configured only to return data, the object acts as a stub. When verifying interaction expectations, it acts as a mock.

**Question 2.** Should we verify `repository.save(...)` in every unit test that creates an order?

*Answer:* Not required. If you can observe the saved order in a fake store, state verification usually expresses intent more clearly. Verification may be needed when communicating with the repository is a critical side effect with no better way to observe.

**Question 3.** Does a perfectly working `Map` fake prove PostgreSQL transactions work properly?

*Answer:* No. A `Map` does not faithfully reflect transactions, locks, isolation, SQL mappings, or connection errors. Adapter/database testing is needed.

**Question 4.** Why is **verifyNoInteractions(...)** sometimes very important?

*Answer:* It verifies that a side-effecting boundary **was not invoked** in rejected scenarios, such as invalid inputs or missing permissions.

**Question 5.** Does having more mocks mean a class is more testable?

*Answer:* No. A class needing too many mocks to test may hold too many responsibilities or overly broad dependencies. Re-examine boundaries and pick appropriate test levels.

**Question 6.** If a test fails after only reorganizing private methods while public behavior stays unchanged, what should be reviewed?

*Answer:* The test may be coupled to implementation details like helper calls or internal call order. Check whether assertions stem from a real contract.

## Takeaways

**Test doubles** help control dependencies during testing, yet must be chosen by purpose: **stubs** supply predefined data or errors, **fakes** provide simplified implementations allowing state observation, **spies** record interactions, **mocks** verify critical expectations, and **dummies** merely fill unused branches. Tests should protect **outcomes, state, and contract-meaningful side effects**, avoiding checks on every internal detail. Unit tests with doubles give fast, clear feedback; **contract tests, integration tests, and failure-scenario tests** verify boundaries that doubles cannot emulate. Using doubles properly makes code reliable, tests readable, and software easier to change.
