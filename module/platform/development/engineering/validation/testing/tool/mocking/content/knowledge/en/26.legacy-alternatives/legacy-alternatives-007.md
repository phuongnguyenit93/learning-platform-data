# Migrating Appropriate Scenarios to Mockito or Hand-Written Test Doubles

## 1. Goal: Modernizing Tests Without Altering Business Behavior

In a long-lived Java project, unit tests may rely on a mix of tools and techniques:

- Hand-written mocks implemented by classes implementing interfaces.
- Stubs returning fixed data.
- Fake repositories backed by `HashMap`.
- Mockito mocks and spies.
- Tests using record/replay APIs from other tools.
- Bytecode-manipulating frameworks to mock static methods or constructors.
- Integration tests connecting to a real database, sometimes mislabeled as unit tests.

When a project migrates to JUnit Jupiter, upgrades Java, or simply wants lower maintenance overhead, a frequent question is: **should all test doubles be converted to Mockito?**

The answer is **no**. Mockito fits well when you need to simulate a collaborator and verify communication. Hand-written test doubles fit well when you need simple state, rule-driven behavior, or a fake reused across multiple business operations. Some checks belong at the integration layer and cannot be proven with mocks. In legacy code, the most important step is usually **creating a dependency substitution point** so the test runs the real SUT, rather than renaming mocking APIs.

This lesson belongs to the **Other Tools and Legacy Code** chapter of the **ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING** module. The module covers practicing test doubles and Mockito to isolate dependencies in Java unit tests—from stubbing and argument matchers to `verify` and `ArgumentCaptor`; distinguishing mocks, stubs, fakes, and spies; and verifying interactions just enough to avoid tests brittle to refactoring. Here the focus is **migrating appropriate scenarios to Mockito or hand-written test doubles** while preserving existing behavior.

After this lesson, you can:

1. Classify legacy tests by **testing goal**, not by tool name.
2. Decide when to use a Mockito mock, hand-written stub, in-memory fake, spy, or integration test.
3. Introduce **seams** to swap dependencies without mocking the class under test itself.
4. Migrate scenario by scenario using **characterization tests** and before/after behavior comparisons.
5. Convert record/replay or static/constructor mocking tests into interface-based tests where appropriate.
6. Use `@Mock`, `when`, `verify`, and `ArgumentCaptor` sparingly without duplicating every internal call.
7. Write stateful fake repositories and fake inventories initialized fresh per test.
8. Recognize transaction, idempotency, concurrency, timing, and real-adapter boundaries that unit tests cannot prove.

## 2. From "Changing Frameworks" to "Changing Where Boundaries Sit"

Look at an old test named `shouldCreateOrder`. It boots a test database, inserts rows, invokes a test email client, and asserts a column in a table.

There are at least three distinct questions here:

| Question to Answer | Appropriate Test Type | Double / Tool |
| --- | --- | --- |
| Does the service reject invalid orders? | Unit test | Real SUT, mocked/faked dependencies |
| After a failed payment, is reserved stock released? | Unit test with stateful fake or mock | Fake inventory, Mockito payment |
| Does saving an order persist properly through JPA mappings and transactions? | Integration test | Real test database; do not mock JPA to "prove" mappings |
| Does the HTTP adapter send the right headers and handle status codes? | Contract/integration test | HTTP stub server or test server |
| Does the service charge only when stock is sufficient? | Unit test | Mockito `verify` / `never` or a fake recording history |
| Must two calls share repository state? | Scenario unit test | In-memory fake with explicit lifecycle |
| Is token expiration computed properly? | Unit test | Inject `Clock.fixed` |

Converting everything to Mockito can make tests faster yet **destroy evidence of real integration**. Keeping everything at the integration layer makes minor branches slow, hard to fault-inject, and hard to debug.

Therefore, a good migration **separates layers**: protect business logic with unit tests, while preserving essential physical interactions in an independent integration/contract test suite.

### 2.1. The Concept of a Seam

A **seam** is a place in code where you can swap out a collaborator in tests without modifying core logic on every run.

For example:

~~~java
final class OrderService {
    private final PaymentGateway payments;

    OrderService(PaymentGateway payments) {
        this.payments = payments;
    }
}
~~~

Constructor injection is an explicit seam. In production, pass the real payment adapter. In tests, pass a Mockito mock or hand-written stub.

Conversely, if the SUT calls `new RealPaymentClient()` or a static singleton throughout a method, tests cannot easily isolate external side effects without bytecode interception.

### 2.2. Do Not Confuse Seams with "Everything Must Be an Interface"

Not every class needs an interface just for Mockito to work. A pure class performing calculations or validation can be **instantiated for real** in tests. Interfaces are most valuable at **replaceable behavioral boundaries**: payment, repositories, email, clock/ID generators, event publishers, and external clients.

Creating dozens of single-method interfaces for every private helper complicates design without increasing test reliability.

## 3. Distinguishing Mock, Stub, Fake, and Spy Before Deciding

| Double Type | Characteristic | Checkout Example | When to Use |
| --- | --- | --- | --- |
| Stub | Provides pre-configured responses | Payment gateway returns `PAY-9` | Only fixed inputs to the SUT are needed |
| Mock (interaction sense) | Configured responses plus call verification | `verify(payments).charge(...)` | Must protect external effects or forbidden actions |
| Fake | Alternative implementation with rules and simple state | In-memory inventory, receipt repository | Multiple steps need consistent shared state |
| Spy | Wraps a real object; most methods execute for real | Spying on a pure formatter | Only when genuinely needing to keep partial real behavior |
| Dummy | Object merely filling unused parameters | Harmless null-object/test fixture | Dependency does not affect the tested branch |
| Real adapter | Implementation wired to external systems | JDBC, HTTP, message broker | Integration/contract tests |

Mockito can create both stubs and interaction mocks; **the name of a double describes its role in the test**, not necessarily which library created it. A hand-written implementation may act as a stub in one test and a fake in another.

### 3.1. Situations Where Mockito Is the Cleanest Choice

- A dependency only needs a single response or exception for a request.
- You want to assert `charge` is called with the exact order ID and amount.
- You want to guarantee no email is sent on invalid input.
- You want `ArgumentCaptor` to inspect a payload constructed by the SUT.
- You want `InOrder` for a **meaningful business sequence**.
- An adapter failure branch is difficult to trigger with a real instance.

Example:

~~~java
when(payments.charge(
        "ORD-7", new BigDecimal("30.00")))
        .thenReturn(new PaymentConfirmation("PAY-9"));

verify(payments).charge(
        "ORD-7", new BigDecimal("30.00"));
~~~

If a test does not inspect call history and just needs a fixed return value, a hand-written stub is also perfectly reasonable.

### 3.2. Situations Where Hand-Written Fakes Are Clearer

- Needing to insert, look up, and re-read records across multiple operations in one test.
- Needing inventory quantities to change after reserve/release.
- Needing a "first save order, second read existing order" scenario.
- Needing to prove state invariants, not just "a method was called."

With fakes, tests can assert:

~~~java
assertEquals(3, inventory.available("BOOK-1"));
assertEquals(
        Optional.of(expectedReceipt),
        receipts.findByOrderId("ORD-7"));
~~~

There is no need to chain `when(repository.findById(...)).thenReturn(...)` just to mimic a straightforward `Map`.

### 3.3. When Not to Use a Spy

Spies preserve real behavior, so they can:

- Connect to a database or HTTP endpoint unexpectedly.
- Send real notifications.
- Write files.
- Trigger stateful logic that is hard to reset.

Do not spy on a production adapter just to "mock one method and run another for real." Whenever possible, split dependencies at a meaningful boundary and mock that **port**. Spies are better suited to pure logic or legacy code not yet refactored, where side effects are clearly understood.

## 4. Criteria-Based Migration Decision Table

| Legacy Scenario Characteristic | Preferred Option | What to Preserve After Migration |
| --- | --- | --- |
| Service calls a synchronous dependency returning a value | Mockito `@Mock` + `when/thenReturn` | Outputs, exceptions, business arguments |
| Service calls a dependency causing external side effects | Mockito + `verify/never` | Required effects and forbidden effects |
| In-memory repository serving multiple reads/writes | Hand-written fake | Consistent state |
| Stock reserved then released on failure | Fake inventory, or mock if only call matters | State restoration or interaction contract |
| API expects a callback and returns `void` | Mockito `doAnswer` / captor | Success/failure callbacks, pending, completion |
| Code depends only on `Instant.now()` | Inject `Clock` | Before/at/after deadline behavior |
| Pure, stable static helper | Call real method | Pure outputs; no mocking needed |
| Code creates external client via `new` inside method | Extract adapter/constructor seam | Zero external I/O in unit tests |
| PowerMock/`mockStatic` test on global SDK | Prefer adapter seam; scoped mock temporarily if needed | Old behavior without instrumentation leaks |
| Old test relies on DB transactions | Keep integration test or split into layered tests | Evidence of commits and mappings |
| Test has many state rules turning mocks into complex DSLs | Small fake with transparent API | State contract without rebuilding a full framework |
| Existing test runs reliably and blocks no upgrades | Can **leave as-is** | Do not rewrite solely to raise Mockito test counts |

**Rule of thumb:** pick the tool with the simplest behavioral model that still answers the business question under test.

## 5. First, Pin Existing Behavior with Characterization Tests

Legacy code often has undocumented behaviors: error codes, processing order, or validation branches. When refactoring to introduce a seam, a seemingly clean improvement can break existing contracts.

A **characterization test** observes and records **existing behavior** before making changes. It does not assert that every legacy quirk is right; unclear or suspicious behaviors must be flagged for confirmation with domain owners.

Workflow:

1. List meaningful inputs: valid, invalid, boundary values, dependency failures.
2. Record current outputs, exceptions, state, and external effects.
3. Separate **required** behaviors from incidental implementation artifacts.
4. Select a stable set of tests to compare before and after migration.
5. Introduce seams **without altering the contract**; each change has tests catching regressions.
6. Fix bugs or change business rules only under separate, explicit requirements after migration stabilizes.

### 5.1. Do Not Cement Every Old Bug as a Permanent Contract

If legacy code charges money even when stock is insufficient, a characterization test can document that bug, without stamping it as desired behavior. Record explicitly:

- **Observed behavior:** what currently happens in the legacy system.
- **Desired contract:** confirmed by product/domain owners.
- **Fix plan:** whether to fix after migration or concurrently based on risk.

During a mocking-library upgrade, it is best not to mix framework changes with unrequested product-policy changes.

### 5.2. Do Not Compare Only Mock Call Counts

If an old test verifies every exact helper call, migrating to Mockito can carry over that same brittleness. Characterization should prioritize **meaningful results and external effects**:

~~~java
assertEquals(expectedReceipt, actual);
assertEquals(3, inventory.available("BOOK-1"));
verify(payments).charge("ORD-7", amount);
~~~

There is no need to `verify` the order of every mapper, logger, parser, and internal helper.

## 6. Identifying Bottlenecks in Legacy Code

A code pattern before extracting seams:

~~~text
LegacyCheckout.checkout(command)
    -> calls static LegacyInventorySingleton.reserve(...)
    -> new ProviderPaymentClient(config).charge(...)
    -> LegacyOrderDao.INSTANCE.insert(...)
    -> direct Instant.now()
    -> returns Receipt
~~~

This is an **illustrative diagram**, not real Java APIs to copy and run.

Key obstacles:

- Dependencies are instantiated **inside** the SUT; tests cannot pass in fakes.
- Singletons can retain state across tests, causing order-dependent failures.
- Real static clients may touch the network, DB, or filesystem.
- `Instant.now()` injects real wall-clock time into outputs.
- Methods mix business decisions with I/O, forcing broad test intervention.

Controlled refactoring step:

~~~mermaid
flowchart LR
    C["Caller"] --> S["Real CheckoutService"]
    S --> I["Inventory port"]
    S --> P["PaymentGateway port"]
    S --> R["ReceiptRepository port"]
    S --> T["Clock"]
    I -. "Unit test" .-> FI["Fake Inventory"]
    P -. "Unit test" .-> PM["Mockito mock"]
    R -. "Unit test" .-> FR["Fake Repository"]
    T -. "Unit test" .-> FC["Clock.fixed"]
    I -. "Production" .-> AI["Inventory adapter"]
    P -. "Production" .-> AP["Payment SDK adapter"]
    R -. "Production" .-> AR["DB adapter"]
~~~

Inside the service, we keep decisions such as **when to reserve, charge, and save**. Real connections move outward into adapters.

### 6.1. Wrap Legacy Clients Instead of Rewriting SDKs

For example:

~~~java
interface PaymentGateway {
    PaymentConfirmation charge(
            String orderId, BigDecimal amount);
}
~~~

A production adapter can wrap the existing SDK:

~~~java
// Structural illustration; LegacySdk is a placeholder name, not
// a real class included in this lesson's compilable example.
final class LegacyPaymentAdapter implements PaymentGateway {
    private final LegacySdk sdk;

    LegacyPaymentAdapter(LegacySdk sdk) {
        this.sdk = sdk;
    }

    @Override
    public PaymentConfirmation charge(
            String orderId, BigDecimal amount) {
        String paymentId = sdk.capture(orderId, amount);
        return new PaymentConfirmation(paymentId);
    }
}
~~~

If this adapter talks to a real SDK, verifying JSON mappings, headers, retries, and status codes belongs to **adapter contract/integration tests**. `CheckoutService` unit tests only need `PaymentGateway`.

### 6.2. Start with Constructor Injection Instead of Mocking Constructors

Replace:

~~~java
PaymentClient client = new PaymentClient();
client.charge(...);
~~~

with:

~~~java
private final PaymentGateway payments;

CheckoutService(PaymentGateway payments) {
    this.payments = Objects.requireNonNull(payments);
}
~~~

During incremental conversion, production compatibility can be preserved through a composition root, factory, or DI wiring; tests should not force the SUT to depend on mock-creation APIs at runtime.

## 7. End-to-End Scenario: Stateful Checkout and Payment

We design a Java 17 `CheckoutService` to illustrate **combining Mockito and hand-written test doubles**.

Collaborators:

- `Inventory`: reserves/releases stock quantities. Unit tests use an **in-memory fake**.
- `ReceiptRepository`: looks up/saves receipts by order ID. Unit tests use an **in-memory fake**.
- `PaymentGateway`: external payment port. Unit tests use a **Mockito mock**.
- `Clock`: timestamp source for receipts. Unit tests use a real JDK **`Clock.fixed`**.

### 7.1. Selected Business Rules for the Example

1. Reject the request if ID/SKU is blank, quantity is non-positive, or amount is non-positive.
2. If the order ID already has a receipt, return the existing receipt; **do not** reserve stock or charge again.
3. Otherwise, reserve sufficient stock before requesting a charge.
4. If out of stock, throw `OutOfStockException` and do not charge.
5. If the payment gateway throws `PaymentDeclinedException`, release reserved stock and do not save a receipt.
6. When charging succeeds, save an immutable `Receipt` with `paidAt` from `Clock`.
7. Return the exact saved receipt.

**Scope limit:** `authorizedAmount` is assumed to be trusted/computed and validated upstream; never let external users supply raw amounts for backend charging without price verification. The example focuses on choosing test doubles rather than implementing a full pricing pipeline.

### 7.2. Why Choose Fakes for Inventory and Repository?

With two fakes, tests can observe **state**:

- After a successful checkout, remaining stock decreases.
- When payment is declined, stock returns to its original level.
- When the same order is processed again, the stored receipt is read back and no second charge occurs.

If Mockito mocks were used for both ports, tests would have to simulate state through chained stubbing, making setup verbose and fragile. Simple fakes express the contract naturally.

### 7.3. Why Choose Mockito for Payment?

Payment is a risky external side effect. Unit tests want to:

- Return a fixed `PaymentConfirmation`.
- Simulate a decline exception.
- Assert exact `orderId` and `authorizedAmount`.
- Forbid `charge` when out of stock or on invalid requests.
- Protect against double charging when an order already has a receipt.

Mockito provides `when(...).thenReturn`, `thenThrow`, and `verify/never/times` far more concisely than a flag-laden payment fake.

### 7.4. Two Main Flows

~~~mermaid
flowchart TD
    A["checkout(command)"] --> V{"Valid input?"}
    V -- "No" --> X["IllegalArgumentException"]
    V -- "Yes" --> R["Repo find Receipt by orderId"]
    R --> EX{"Already exists?"}
    EX -- "Yes" --> OLD["Return existing receipt, no charge"]
    EX -- "No" --> I["Inventory.reserve"]
    I --> ST{"Sufficient stock?"}
    ST -- "No" --> OUT["OutOfStockException"]
    ST -- "Yes" --> P["PaymentGateway.charge"]
    P --> PC{"Provider declined?"}
    PC -- "Yes" --> REL["Inventory.release"]
    REL --> FAIL["Throw PaymentDeclinedException"]
    PC -- "No" --> T["Clock.instant"]
    T --> SAVE["ReceiptRepository.save"]
    SAVE --> OK["Return Receipt"]
~~~

In this example service, **only `PaymentDeclinedException`** triggers immediate compensation. Failures like payment timeouts with unknown status, save failures, or release failures require separate policies. Do not copy this minimal scenario as a complete production transaction model.

## 8. Complete Java 17 Code for the SUT

Create `src/main/java/com/example/checkout/CheckoutService.java`:

~~~java
package com.example.checkout;

import java.math.BigDecimal;
import java.time.Clock;
import java.time.Instant;
import java.util.Objects;
import java.util.Optional;

public final class CheckoutService {
    private final Inventory inventory;
    private final PaymentGateway payments;
    private final ReceiptRepository receipts;
    private final Clock clock;

    public CheckoutService(
            Inventory inventory,
            PaymentGateway payments,
            ReceiptRepository receipts,
            Clock clock) {
        this.inventory = Objects.requireNonNull(inventory);
        this.payments = Objects.requireNonNull(payments);
        this.receipts = Objects.requireNonNull(receipts);
        this.clock = Objects.requireNonNull(clock);
    }

    public Receipt checkout(CheckoutCommand command) {
        if (command == null
                || command.orderId() == null
                || command.orderId().isBlank()
                || command.sku() == null
                || command.sku().isBlank()
                || command.quantity() <= 0
                || command.authorizedAmount() == null
                || command.authorizedAmount().signum() <= 0) {
            throw new IllegalArgumentException(
                    "Invalid checkout request");
        }

        Optional<Receipt> existing =
                receipts.findByOrderId(command.orderId());

        if (existing.isPresent()) {
            // Business rule: do not recharge a completed order.
            return existing.get();
        }

        boolean reserved = inventory.reserve(
                command.sku(), command.quantity());

        if (!reserved) {
            throw new OutOfStockException(command.sku());
        }

        PaymentConfirmation payment;
        try {
            payment = Objects.requireNonNull(
                    payments.charge(
                            command.orderId(),
                            command.authorizedAmount()),
                    "Missing payment confirmation");
        } catch (PaymentDeclinedException declined) {
            inventory.release(
                    command.sku(), command.quantity());
            throw declined;
        }

        if (payment.paymentId() == null
                || payment.paymentId().isBlank()) {
            throw new IllegalStateException(
                    "Payment ID is required");
        }

        Instant paidAt = clock.instant();

        Receipt receipt = new Receipt(
                command.orderId(),
                command.sku(),
                command.quantity(),
                command.authorizedAmount(),
                paidAt,
                payment.paymentId());

        receipts.save(receipt);
        return receipt;
    }
}

record CheckoutCommand(
        String orderId,
        String sku,
        int quantity,
        BigDecimal authorizedAmount) {}

record PaymentConfirmation(String paymentId) {}

record Receipt(
        String orderId,
        String sku,
        int quantity,
        BigDecimal amount,
        Instant paidAt,
        String paymentId) {}

interface Inventory {
    boolean reserve(String sku, int quantity);
    void release(String sku, int quantity);
}

interface PaymentGateway {
    PaymentConfirmation charge(
            String orderId, BigDecimal amount);
}

interface ReceiptRepository {
    Optional<Receipt> findByOrderId(String orderId);
    void save(Receipt receipt);
}

final class OutOfStockException extends RuntimeException {
    OutOfStockException(String sku) {
        super("Out of stock: " + sku);
    }
}

final class PaymentDeclinedException extends RuntimeException {
    PaymentDeclinedException(String message) {
        super(message);
    }
}
~~~

Package-private interfaces/records reside in the same file as `public class CheckoutService` so the lesson is self-contained and ready for Java 17. In production, split them into separate files per module if reuse is needed.

### 8.1. The SUT Must Be the Real Class

Never write:

~~~java
CheckoutService service = mock(CheckoutService.class);
when(service.checkout(command)).thenReturn(expected);
~~~

Such a test only proves Mockito returns stubbed data. It does not execute validation, receipt lookup, stock reservation, charging, releasing, or saving.

Instead:

~~~java
CheckoutService service = new CheckoutService(
        fakeInventory, paymentMock, fakeRepository, fixedClock);
~~~

Any bug in `CheckoutService`'s real execution path can now be caught by the tests.

### 8.2. Boundaries Not Protected by This Example

To avoid misunderstanding, this example **does not** fully address:

- Concurrent checkouts with the same order ID.
- Timeouts where it is unknown whether the provider charged.
- Charge succeeding while save fails.
- Receipt having an invalid payment ID causing failure after stock reservation.
- Process crashes between charging and saving the receipt.
- Restoring stock when `release` itself throws an error.

These issues require database transactions, idempotency keys, reconciliation, or production state machines. A simple fake and a Mockito mock cannot prove distributed transaction correctness.

## 9. Gradle, JUnit Jupiter, and Mockito 5

Illustrative `build.gradle` in Groovy DSL, Java 17:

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

This is a **pinned illustrative configuration**, not a claim about the latest versions. When using the Spring Boot BOM, rely on the compatible Mockito/JUnit versions managed by the project instead of pinning Mockito separately and causing version skew.

Structure:

~~~text
src/
├── main/java/com/example/checkout/
│   └── CheckoutService.java
└── test/java/com/example/checkout/
    └── CheckoutServiceTest.java
~~~

Run by class:

~~~powershell
# Windows PowerShell
.\gradlew.bat test --tests "com.example.checkout.CheckoutServiceTest"
~~~

~~~bash
# Linux/macOS
./gradlew test --tests 'com.example.checkout.CheckoutServiceTest'
~~~

All fakes and tests sit inside `CheckoutServiceTest.java`; no database, network, payment SDK, or Mockito static interception is required.

## 10. Writing a Stateful In-Memory Inventory Fake

A fake does not need a complicated storage engine. For `CheckoutService` unit tests, we need exactly three behaviors:

1. Initialize stock for an SKU.
2. `reserve` succeeds only if available stock is sufficient; if so, decrement stock.
3. `release` returns quantity back to stock.

A test implementation:

~~~java
final class InMemoryInventory implements Inventory {
    private final Map<String, Integer> available =
            new HashMap<>();

    InMemoryInventory(String sku, int initialQuantity) {
        available.put(sku, initialQuantity);
    }

    @Override
    public boolean reserve(String sku, int quantity) {
        int current = available.getOrDefault(sku, 0);

        if (quantity <= 0 || current < quantity) {
            return false;
        }

        available.put(sku, current - quantity);
        return true;
    }

    @Override
    public void release(String sku, int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException(
                    "Release quantity must be positive");
        }

        available.merge(sku, quantity, Integer::sum);
    }

    int available(String sku) {
        return available.getOrDefault(sku, 0);
    }
}
~~~

This code belongs inside the complete test file in section 12, where `Map` and `HashMap` are imported.

### 10.1. Stateful Fake Is Not a Real Database

This fake lets tests assert a rule like:

~~~java
assertEquals(5, inventory.available("BOOK-1"));

service.checkout(command);

assertEquals(3, inventory.available("BOOK-1"));
~~~

After a `PaymentDeclinedException`:

~~~java
assertEquals(5, inventory.available("BOOK-1"));
~~~

That is a **state assertion**, rather than `verify(inventory).release(...)`. It protects "the quantity was restored," not merely "a method named `release` was called."

**Limitation:** the fake uses `HashMap` and is not safe under concurrent reservations; it does not simulate locks, isolation, persistence, restarts, or transactions. You cannot use this test to prove two concurrent orders cannot oversell inventory.

### 10.2. Do Not Turn a Fake into a Second Product

If you find yourself adding dozens of flags like `simulateDeadlock`, `forceRollback`, `networkLatency`, or `failOnThirdCall` to a fake, you may be rebuilding the real system inside test code.

When a fake gets heavy, revisit the question:

- Does the unit test only need a simple **mocked response**?
- Does the business requirement demand an **integration test** against a real SQL/transaction engine?
- Should the fake be split into smaller objects with focused contracts?

Good fakes usually have **significantly less code** than production implementations and reflect just the few rules needed by tests.

## 11. Writing a Fake Receipt Repository

The goal of the fake repository is to **save, find, and return the same `Receipt`** within a scenario. It does not try to emulate SQL, indexes, transactions, or an ORM.

~~~java
final class InMemoryReceiptRepository
        implements ReceiptRepository {

    private final Map<String, Receipt> rows =
            new HashMap<>();

    @Override
    public Optional<Receipt> findByOrderId(String orderId) {
        return Optional.ofNullable(rows.get(orderId));
    }

    @Override
    public void save(Receipt receipt) {
        Objects.requireNonNull(receipt);

        Receipt previous = rows.putIfAbsent(
                receipt.orderId(), receipt);

        if (previous != null) {
            throw new IllegalStateException(
                    "Duplicate order ID");
        }
    }
}
~~~

Why not stub the repository with Mockito in every test?

~~~java
when(receipts.findByOrderId("ORD-7"))
        .thenReturn(Optional.empty())
        .thenReturn(Optional.of(expectedReceipt));
~~~

Sequential stubbing like the above **couples the test to read counts and read ordering**. If the SUT is refactored to avoid duplicate reads or use a valid cache, the test can fail needlessly.

With the fake, the test runs checkout the first time to save, then runs it a second time; the fake naturally maintains contract-compliant state. Mockito remains on the payment port to enforce the **no double-charging** rule.

### 11.1. `Receipt` Is an Immutable Record

`Receipt` is a Java record containing `BigDecimal`, `Instant`, and `String`, types used immutably in this example. Once saved, tests do not have to worry about post-call mutation.

If a domain uses mutable entities and a fake stores **references**, tests may accidentally observe in-memory mutations differently from how a real database behaves. When persistence save/load semantics matter, explicitly decide on copying, identity, versioning, and round-trips. Do not equate a `HashMap` fake with JPA.

### 11.2. "Idempotency" in This Demo Is Not Production-Grade

Because the fake stores receipts by order ID, repeating checkout on the **same service + fake** returns the old result without charging again.

In a multi-instance production system with DB transactions and external payment providers, races can happen: two simultaneous requests both see no receipt and both charge. This lesson's unit test proves only the **sequential branch**; real idempotency requires unique constraints, durable request state, payment idempotency keys, and dedicated concurrency/integration tests.

## 12. Complete Test Suite: Mockito for Payment, Fakes for State

Create `src/test/java/com/example/checkout/CheckoutServiceTest.java`:

~~~java
package com.example.checkout;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertSame;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

import java.math.BigDecimal;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;
import java.util.Optional;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class CheckoutServiceTest {
    @Mock
    PaymentGateway payments;

    private InMemoryInventory inventory;
    private InMemoryReceiptRepository receipts;
    private CheckoutService service;

    private static final Instant FIXED_TIME =
            Instant.parse("2030-05-01T10:00:00Z");

    private static final BigDecimal AMOUNT =
            new BigDecimal("30.00");

    @BeforeEach
    void setUp() {
        // Fresh fakes and SUT per test.
        inventory = new InMemoryInventory("BOOK-1", 5);
        receipts = new InMemoryReceiptRepository();

        Clock clock =
                Clock.fixed(FIXED_TIME, ZoneOffset.UTC);

        service = new CheckoutService(
                inventory, payments, receipts, clock);
    }

    private CheckoutCommand command() {
        return new CheckoutCommand(
                "ORD-7", "BOOK-1", 2, AMOUNT);
    }

    @Test
    void successfulCheckoutSavesReceiptAndReservesStock() {
        when(payments.charge("ORD-7", AMOUNT))
                .thenReturn(new PaymentConfirmation("PAY-9"));

        Receipt actual = service.checkout(command());

        Receipt expected = new Receipt(
                "ORD-7",
                "BOOK-1",
                2,
                AMOUNT,
                FIXED_TIME,
                "PAY-9");

        assertEquals(expected, actual);
        assertEquals(3, inventory.available("BOOK-1"));
        assertEquals(
                Optional.of(expected),
                receipts.findByOrderId("ORD-7"));

        verify(payments).charge("ORD-7", AMOUNT);
    }

    @Test
    void repeatedCheckoutDoesNotChargeTwice() {
        when(payments.charge("ORD-7", AMOUNT))
                .thenReturn(new PaymentConfirmation("PAY-9"));

        Receipt first = service.checkout(command());
        Receipt second = service.checkout(command());

        assertSame(first, second);
        assertEquals(3, inventory.available("BOOK-1"));

        verify(payments, times(1))
                .charge("ORD-7", AMOUNT);
    }

    @Test
    void soldOutDoesNotCallPayment() {
        CheckoutCommand largeOrder =
                new CheckoutCommand(
                        "ORD-7", "BOOK-1", 7, AMOUNT);

        OutOfStockException error = assertThrows(
                OutOfStockException.class,
                () -> service.checkout(largeOrder));

        assertEquals("Out of stock: BOOK-1",
                error.getMessage());

        assertEquals(5, inventory.available("BOOK-1"));
        assertEquals(
                Optional.empty(),
                receipts.findByOrderId("ORD-7"));

        verifyNoInteractions(payments);
    }

    @Test
    void declinedPaymentRestoresReservedStock() {
        PaymentDeclinedException failure =
                new PaymentDeclinedException(
                        "Card declined");

        when(payments.charge("ORD-7", AMOUNT))
                .thenThrow(failure);

        PaymentDeclinedException observed = assertThrows(
                PaymentDeclinedException.class,
                () -> service.checkout(command()));

        assertSame(failure, observed);
        assertEquals(5, inventory.available("BOOK-1"));
        assertEquals(
                Optional.empty(),
                receipts.findByOrderId("ORD-7"));

        verify(payments).charge("ORD-7", AMOUNT);
    }

    @Test
    void invalidRequestNeverTouchesDependencies() {
        CheckoutCommand invalid =
                new CheckoutCommand(
                        "ORD-7", "BOOK-1", 0, AMOUNT);

        assertThrows(
                IllegalArgumentException.class,
                () -> service.checkout(invalid));

        assertEquals(5, inventory.available("BOOK-1"));
        assertEquals(
                Optional.empty(),
                receipts.findByOrderId("ORD-7"));
        verifyNoInteractions(payments);
    }

    @Test
    void nonPositiveAuthorizedAmountIsRejected() {
        CheckoutCommand invalidAmount =
                new CheckoutCommand(
                        "ORD-7", "BOOK-1", 2,
                        BigDecimal.ZERO);

        assertThrows(
                IllegalArgumentException.class,
                () -> service.checkout(invalidAmount));

        assertEquals(5, inventory.available("BOOK-1"));
        verifyNoInteractions(payments);
    }

    @Test
    void existingReceiptWorksEvenWhenNoStockRemains() {
        Receipt previous = new Receipt(
                "ORD-7",
                "BOOK-1",
                2,
                AMOUNT,
                FIXED_TIME.minusSeconds(60),
                "PAY-OLD");

        receipts.save(previous);

        Receipt actual = service.checkout(command());

        assertSame(previous, actual);
        assertEquals(5, inventory.available("BOOK-1"));
        verifyNoInteractions(payments);
    }
}

final class InMemoryInventory implements Inventory {
    private final Map<String, Integer> available =
            new HashMap<>();

    InMemoryInventory(String sku, int initialQuantity) {
        available.put(sku, initialQuantity);
    }

    @Override
    public boolean reserve(String sku, int quantity) {
        int current = available.getOrDefault(sku, 0);

        if (quantity <= 0 || current < quantity) {
            return false;
        }

        available.put(sku, current - quantity);
        return true;
    }

    @Override
    public void release(String sku, int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException(
                    "Release quantity must be positive");
        }

        available.merge(sku, quantity, Integer::sum);
    }

    int available(String sku) {
        return available.getOrDefault(sku, 0);
    }
}

final class InMemoryReceiptRepository
        implements ReceiptRepository {

    private final Map<String, Receipt> rows =
            new HashMap<>();

    @Override
    public Optional<Receipt> findByOrderId(String orderId) {
        return Optional.ofNullable(rows.get(orderId));
    }

    @Override
    public void save(Receipt receipt) {
        Objects.requireNonNull(receipt);

        Receipt previous = rows.putIfAbsent(
                receipt.orderId(), receipt);

        if (previous != null) {
            throw new IllegalStateException(
                    "Duplicate order ID");
        }
    }
}
~~~

The test suite covers **seven scenarios**. Only the payment gateway is mocked with Mockito; inventory and the receipt repository are hand-written fakes. `Clock.fixed` keeps receipt timestamps deterministic.

### 12.1. When to Verify vs. When to Assert State?

In `successfulCheckoutSavesReceiptAndReservesStock`:

~~~java
assertEquals(expected, actual);
assertEquals(3, inventory.available("BOOK-1"));
assertEquals(
        Optional.of(expected),
        receipts.findByOrderId("ORD-7"));

verify(payments).charge("ORD-7", AMOUNT);
~~~

Each assertion protects a distinct part of the contract:

- `assertEquals(expected, actual)`: SUT output.
- `inventory.available`: state was updated properly.
- `receipts.findByOrderId`: data was stored in the fake.
- `verify(payments)`: exactly one charge call with expected order ID and amount.

**There is no need to mock inventory just to verify `reserve`** when the true requirement is the resulting stock level after the operation.

### 12.2. Retry Tests Leverage the Fake's Real State

In `repeatedCheckoutDoesNotChargeTwice`, the first run saves the receipt in the fake repository. The second run reads the stored record back without needing a scripted `thenReturn(empty, present)`.

Mockito is used only to check **not charging twice**. This clearly shows how **different dependencies can use different double types** within the same test.

### 12.3. Decline Tests Check Compensation

When the gateway throws `PaymentDeclinedException`, the SUT releases reserved stock. The test asserts stock returns from 5 back to 5 and the repository stays empty.

If you only wrote:

~~~java
verify(inventory).release("BOOK-1", 2);
~~~

you would have to swap the fake inventory for a Mockito mock. Then the test would prove only that the method was called, not that stock arithmetic behaved sensibly. The choice depends on the question: **interaction** or **state**.

### 12.4. Do Not Stub Payment in `@BeforeEach`

Sold-out, invalid-input, and existing-order tests **must not call payment**. If you stub payment in shared setup, Mockito's strict stubbing can report `UnnecessaryStubbingException`. Therefore, the suite places `when(payments.charge(...))` only in tests that actually execute the charge branch.

### 12.5. These Tests Protect Sequential Behavior

The fakes use `HashMap` without locks. `repeatedCheckoutDoesNotChargeTwice` does not prove two concurrent requests for the same order ID will charge only once. Keep technical claims within the test's true scope; distributed invariants must be designed and tested at the appropriate layer.

## 13. When You Don't Need Mockito: A Hand-Written Payment Stub

Suppose a project wants a unit test **with zero Mockito dependency**, or has a simple port reused across many examples. You can write a manual stub:

~~~java
final class StubPaymentGateway implements PaymentGateway {
    int calls;
    String lastOrderId;
    BigDecimal lastAmount;

    PaymentConfirmation nextResponse =
            new PaymentConfirmation("PAY-9");

    RuntimeException nextFailure;

    @Override
    public PaymentConfirmation charge(
            String orderId, BigDecimal amount) {
        calls++;
        lastOrderId = orderId;
        lastAmount = amount;

        if (nextFailure != null) {
            throw nextFailure;
        }

        return nextResponse;
    }
}
~~~

Used alongside `InMemoryInventory` and `InMemoryReceiptRepository`:

~~~java
StubPaymentGateway payments = new StubPaymentGateway();
InMemoryInventory inventory =
        new InMemoryInventory("BOOK-1", 5);
InMemoryReceiptRepository receipts =
        new InMemoryReceiptRepository();

Clock clock = Clock.fixed(
        Instant.parse("2030-05-01T10:00:00Z"),
        ZoneOffset.UTC);

CheckoutService service = new CheckoutService(
        inventory, payments, receipts, clock);

Receipt actual = service.checkout(new CheckoutCommand(
        "ORD-7", "BOOK-1", 2,
        new BigDecimal("30.00")));

assertEquals("PAY-9", actual.paymentId());
assertEquals(1, payments.calls);
assertEquals("ORD-7", payments.lastOrderId);
assertEquals(new BigDecimal("30.00"), payments.lastAmount);
~~~

Place this stub in test sources if you want to practice it. The snippet above is a **test-method excerpt**; it requires `Clock`, `Instant`, `ZoneOffset`, `BigDecimal`, and static `assertEquals` imports just like the full test suite.

### 13.1. Comparing the Two Approaches

| Criterion | Mockito Payment Mock | Hand-Written `StubPaymentGateway` |
| --- | --- | --- |
| Fixed response | `when(...).thenReturn(...)` | Assign `nextResponse` |
| Simulate exception | `thenThrow(error)` | Assign `nextFailure` |
| Check exact call count | `verify(payments, times(n))` | Assert `calls` |
| Check arguments | `verify(payments).charge(id, amount)` | Assert `lastOrderId/lastAmount` |
| Multiple methods / branches | Flexible, minimal fixture code | Can bloat quickly |
| Mockito dependency | Yes | No |
| Readability for new teammates | Good if familiar with Mockito | Good if stub stays genuinely tiny |
| Risk of brittle tests on over-verification | Possible | Also possible |

Neither hand-written stubs nor Mockito is universally superior. **Test clarity and the amount of behavior to simulate** should guide the choice.

### 13.2. Do Not Rebuild a Mini Mockito Framework

If `StubPaymentGateway` grows into:

~~~java
when("charge").withArgs(...).returnValue(...);
expect("charge").atLeast(2).inOrder(...);
verifyNoOtherCalls();
~~~

you are reinventing matchers, stubbing, and verification. Once tests need those features, Mockito is usually much easier to maintain.

### 13.3. A Stub Can Hold State Without Being a Production Fake

`StubPaymentGateway` only records the last call and a call counter. It **does not simulate a payment system**, has no ledger, and does not prevent duplicate charges. Tests using it must recognize its limits.

If you truly need an in-memory ledger with behavior, that becomes a richer fake; build it only when state simulation genuinely helps answer a business question.

## 14. Converting Purely Interaction-Based Tests to Mockito

Suppose an old test manually counts calls on a dependency:

~~~java
final class CountingNotifier implements Notifier {
    int calls;
    String lastMessage;

    @Override
    public void send(String message) {
        calls++;
        lastMessage = message;
    }
}
~~~

When the goal is simply "the notifier must receive one exact message," Mockito is clearer:

~~~java
Notifier notifier = mock(Notifier.class);

NotificationService service =
        new NotificationService(notifier);

service.notifyCustomer("ORD-7");

verify(notifier).send("Order ORD-7 created");
~~~

This snippet illustrates design; `Notifier` and `NotificationService` are not part of the compilable checkout example in section 8.

### 14.1. Do Not Convert Every `CountingFake` to a Mock Reflexively

If `CountingNotifier` also stores history and several tests assert **rule-governed sets of events** across multiple sends, a fake may be better.

If tests only assert `calls == 1` and `lastMessage`, replacing the fake with Mockito cuts boilerplate. This is a **selective conversion**, not a mandate to eliminate every fake from the repository.

## 15. Reading Record/Replay from Legacy Tools Properly

Some mocking libraries follow a **record → replay → verify** style:

~~~text
Record expectations:
  payment.charge("ORD-7", 30.00) returns PAY-9

Replay mode:
  call service.checkout(command)

Verify expectations:
  required interaction occurred
~~~

Mockito typically organizes code as **Arrange → Act → Assert/Verify**:

~~~java
// Arrange
when(payments.charge("ORD-7", AMOUNT))
        .thenReturn(new PaymentConfirmation("PAY-9"));

// Act
Receipt receipt = service.checkout(command());

// Assert
assertEquals("PAY-9", receipt.paymentId());
verify(payments).charge("ORD-7", AMOUNT);
~~~

**Do not translate mechanically as "every expectation must become a `verify`."** An old EasyMock/JMockit/jMock test might have enforced exact call ordering due to framework syntax or team habit. When moving to Mockito, ask whether that relationship belongs to the **business contract**.

### 15.1. When Is `InOrder` Needed?

If the rule is "reserve stock before charging," two meaningful operations need ordering verification. With the fake inventory in our main example, we assert state rather than verifying fake methods. If a dedicated orchestration test truly wants `InOrder`, it can use a **Mockito mock for inventory** in that focused test:

~~~java
Inventory inventory = mock(Inventory.class);
PaymentGateway payments = mock(PaymentGateway.class);
ReceiptRepository receipts = mock(ReceiptRepository.class);

when(receipts.findByOrderId("ORD-7"))
        .thenReturn(Optional.empty());
when(inventory.reserve("BOOK-1", 2))
        .thenReturn(true);
when(payments.charge("ORD-7", AMOUNT))
        .thenReturn(new PaymentConfirmation("PAY-9"));

CheckoutService service = new CheckoutService(
        inventory,
        payments,
        receipts,
        Clock.fixed(FIXED_TIME, ZoneOffset.UTC));

service.checkout(command());

InOrder order = inOrder(inventory, payments, receipts);
order.verify(inventory).reserve("BOOK-1", 2);
order.verify(payments).charge("ORD-7", AMOUNT);
order.verify(receipts).save(any(Receipt.class));
~~~

This snippet belongs **inside a test class that defines `AMOUNT`, `FIXED_TIME`, and `command()`**; it needs static imports for `mock`, `inOrder`, `any`, and matching matchers. It illustrates a dedicated orchestration test, not a replacement for the fake-state tests in section 12.

### 15.2. `InOrder` Does Not Prove Transaction Commits

`order.verify(receipts).save(...)` only confirms the mock received the call; it **does not prove** a database committed. Transaction guarantees require integration tests or proper outbox/transaction design.

### 15.3. Do Not Call `verifyNoMoreInteractions` Out of Habit

An old record/replay test might break when logging, caching, or telemetry is added. When migrating, avoid:

~~~java
verifyNoMoreInteractions(allMocks);
~~~

unless **"no other interactions at all"** is an actual requirement. Once outputs are asserted and critical forbidden effects are checked, locking down every invocation makes tests fragile.

## 16. Migrating Tests Coupled to Static Methods: Seams First, Static Mocks When Needed

In legacy code, you may encounter:

~~~java
boolean enabled = LegacyFlags.enabled("new-checkout");
~~~

A static call by itself is harmless if it is a **pure function** with no side effects and no state needing test control. However, a static method reading environment, database, network, or global mutable state makes unit testing branches difficult.

### 16.1. Preferred Path: Wrap the Decision Behind a Port

Introduce a tiny boundary abstraction:

~~~java
interface FeatureFlags {
    boolean enabled(String key);
}
~~~

The production adapter calls the legacy static method:

~~~java
// LegacyFlags is an existing hypothetical API in the legacy project.
final class LegacyFeatureFlags implements FeatureFlags {
    @Override
    public boolean enabled(String key) {
        return LegacyFlags.enabled(key);
    }
}
~~~

The SUT takes `FeatureFlags` via constructor, and tests write:

~~~java
FeatureFlags flags = mock(FeatureFlags.class);
when(flags.enabled("new-checkout")).thenReturn(true);
~~~

You do not need to modify SDK logic or attach bytecode instrumentation in every service test. For pure static helpers like `Math.max` or stable normalizers, **call the real function**—do not mock just to achieve "100% mocking."

### 16.2. Scoped `MockedStatic` Is a Transitional Path

In modern Mockito, `MockedStatic` lets you intercept specific static calls inside a controlled scope. Illustrative example with a test-only class:

~~~java
final class LegacyFlags {
    static boolean enabled(String key) {
        return false;
    }
}
~~~

Tests can write:

~~~java
try (MockedStatic<LegacyFlags> flags =
             Mockito.mockStatic(LegacyFlags.class)) {

    flags.when(() -> LegacyFlags.enabled("new-checkout"))
            .thenReturn(true);

    assertTrue(LegacyFlags.enabled("new-checkout"));
}
~~~

To run this snippet, import `org.mockito.MockedStatic`, `org.mockito.Mockito`, and static `assertTrue`. This only illustrates the scope API; it **does not** substitute for testing the behavior of an SUT with real business logic.

Key limits to remember:

- The scope must be closed with `try-with-resources`.
- Mockito static mocking is scoped to the **calling thread**; do not assume it propagates automatically to SUT worker threads.
- Static mocks can couple tests to **which helper the SUT calls** rather than public inputs/outputs.
- Do not use it indiscriminately on core JDK classes or system utilities that could interfere with Mockito itself.
- If a static API is an external dependency called in multiple places, an adapter seam is usually more durable.

**Conclusion:** scoped static mocking helps protect legacy code that cannot be edited immediately. It is a **transitional workaround**, not a target meant to replace constructor injection.

### 16.3. Do Not Turn Pure Static Helpers into Dependencies Just to Mock Them

If a method contains:

~~~java
int bounded = Math.min(requested, maximum);
~~~

keep the real operation in unit tests. Mocking a pure helper turns the test into confirming stub return values instead of protecting the real logic.

## 17. Constructor Mocking: A Bridge, Not the Target Design

A difficult case in legacy code:

~~~java
final class LegacyService {
    String process() {
        LegacyClient client = new LegacyClient();
        return client.fetch();
    }
}
~~~

This snippet is a standalone illustrative pattern; `LegacyClient` can represent an HTTP SDK or JDBC client instantiated inside the SUT.

### 17.1. Intercepting Construction with Mockito

Mockito supports `MockedConstruction` where compatible with the configured `MockMaker`:

~~~java
try (MockedConstruction<LegacyClient> construction =
             Mockito.mockConstruction(
                     LegacyClient.class,
                     (clientMock, context) -> {
                         when(clientMock.fetch())
                                 .thenReturn("TEST-VALUE");
                     })) {

    LegacyService sut = new LegacyService();

    assertEquals("TEST-VALUE", sut.process());
    assertEquals(1, construction.constructed().size());
}
~~~

This snippet needs `org.mockito.MockedConstruction` and corresponding Mockito/JUnit imports. It assumes `LegacyClient` has a default constructor and a `String fetch()` method; it is not part of the two main compilable files in sections 8–12.

In Mockito 5, the inline mock maker is default in supported setups; however, instrumenting specific classes still depends on JVM, dependencies, and test environment. Never treat this technique as a guarantee that every constructor can be mocked.

### 17.2. Risks of Constructor Interception

- Tests know **the exact concrete class the SUT instantiates with `new`**, rather than just the business contract.
- Changing how the SDK initializes can break tests even when behavior stays identical.
- Scopes must close; never let constructor mocks outlive the test.
- Never assume thread-scoped interception applies to asynchronous threads.
- If a real client was constructed before opening the scope, constructor mocking cannot "go back in time" to replace existing objects.
- Asserting exact counts of constructed objects can over-constrain if pooling or lazy construction is valid.

**Ultimate goal:** wrap `LegacyClient` inside an injected adapter and have service tests mock the **port**. Write separate contract tests for the adapter.

### 17.3. Do Not Rewrite the SDK During a Mocking Migration

You do not need to replace an entire HTTP SDK with a new framework to make a service testable. A small wrapper interface breaks a big migration into low-risk steps:

1. Wrap the existing SDK in an adapter.
2. Inject the adapter/port into the service.
3. Protect behavior with new unit tests.
4. Keep integration tests covering the old adapter.
5. Only replace the SDK later if separate requirements demand it.

## 18. PowerMock, JMockit, EasyMock, and Other Legacy Choices

A repository may use multiple long-standing testing libraries. They should not be labeled "wrong" solely for differing from Mockito. Evaluate them by **test scope** and **current project capabilities**.

| Legacy Situation | Risk / Obstacle | Reasonable Migration Direction |
| --- | --- | --- |
| EasyMock/jMock record–replay | Too many expectations tied to per-method ordering | Move to Arrange/Act/Assert + selective `verify` |
| PowerMock for statics, constructors, or finals | Complex instrumentation coupled to JVM/test runner | Extract seams; use scoped Mockito interception only where temporarily needed |
| JMockit altering global/static behavior | Tests tied to instrumentation or library APIs | Extract adapters and re-test outputs/side effects with suitable doubles |
| Mockito mocks on cleanly injected interfaces | Few obstacles | Can **keep as-is**, upgrading versions only if needed |
| Hand-written fake repositories with clear state | No technological pressure | **Keep** and maintain as test fixtures with clear contracts |
| Mocking every DTO/helper and pure method | Tests locked to implementation | Use real value objects/classes; mock only external boundaries |
| Integration tests hitting real DB or broker | Cannot be replaced by unit tests with equivalent evidence | Keep at integration layer and add smaller unit tests |
| Legacy tests relying on `Thread.sleep` | Flaky and slow | Inject clock/scheduler; wait on completion signals |

**Note:** legacy library versions and JVM support change over time. Migrations must verify actual project dependency management and runners; do not assume every version combination is compatible just because an example uses Mockito 5.

### 18.1. Translate by Behavior, Not by Syntax

An expectation in an older library might:

- Only **supply data** to the SUT.
- Only **verify an interaction**.
- Both supply data and enforce order.
- Guard a side effect that must happen exactly once.

Do not mechanically convert everything into `verify(times(1))`. Rewrite the test name and business contract first before deciding whether `verify` is needed.

### 18.2. Avoid Major Version Upgrades and Uncontrolled Design Refactors Simultaneously

If a project upgrades JUnit/JVM/Mockito while refactoring every SDK call at the same time, failure sources become hard to isolate. Proceed in small batches with characterization tests and run target suites between steps.

## 19. Time, IDs, and Global State in Legacy Code

Aside from network/database calls, two common sources of non-determinism are:

~~~java
Instant createdAt = Instant.now();
String id = UUID.randomUUID().toString();
~~~

If outputs or business behavior depend on them, tests struggle to assert deterministic expected values.

### 19.1. Inject `Clock` for Time

In `CheckoutService`, receipt timestamps come from:

~~~java
Instant paidAt = clock.instant();
~~~

Tests pass:

~~~java
Clock fixed = Clock.fixed(
        Instant.parse("2030-05-01T10:00:00Z"),
        ZoneOffset.UTC);
~~~

No need to mock `Instant.now()` statically or call `Thread.sleep` hoping timestamps match.

### 19.2. An ID Generator Is Its Own Dependency

If a service generates IDs itself, introduce a seam:

~~~java
interface IdGenerator {
    String nextId();
}
~~~

Tests can use a stub:

~~~java
IdGenerator ids = () -> "ORD-7";
~~~

or Mockito:

~~~java
IdGenerator ids = mock(IdGenerator.class);
when(ids.nextId()).thenReturn("ORD-7");
~~~

No JVM-wide `UUID.randomUUID()` mocking is needed when the goal is simply "the SUT receives a deterministic ID during tests."

### 19.3. Never Mutate JVM-Global Clock or Timezone

Techniques like changing system time or calling `TimeZone.setDefault` in tests can corrupt parallel tests and other libraries. Use explicit `Clock`/`ZoneId` instances supplied fresh per fixture.

Similarly, avoid `static Map` session caches, mutable singleton fake repositories, or `AtomicInteger` counters shared across multiple tests without reason.

## 20. When Should Integration Tests Be Kept or Added?

No Mockito mock can prove that:

- SQL schemas/migrations match the production database.
- Transaction commits are genuinely durable.
- Repositories handle optimistic locking/unique constraints properly.
- HTTP clients serialize JSON, sign requests, and set headers accurately.
- Payment gateways enforce idempotency keys per contract.
- Brokers deliver events and consumers observe committed database state.
- TTLs, scheduled jobs, and network retries behave properly under real systems.

After extracting `ReceiptRepository` and `PaymentGateway`, add **contract tests** at the adapter layer:

~~~text
CheckoutServiceTest (unit)
    - Fake Inventory
    - Mockito PaymentGateway
    - Fake ReceiptRepository
    - Clock.fixed

ReceiptRepositoryAdapterTest (integration)
    - Test database
    - Verifies mappings, transactions, unique keys

PaymentGatewayAdapterTest (contract/integration)
    - Appropriate HTTP stub server / provider sandbox
    - Verifies headers, serialization, error handling, retries
~~~

Never describe mocked unit tests as "having tested real payments." Unit tests protect **business decisions**; integration tests protect **external system contracts**.

### 20.1. Integration Tests Do Not Mean Everything Must Be Slow

A small number of integration tests placed at key boundaries can cover most mapping/protocol bugs. Most business branches run quickly as unit tests with fakes/mocks. This layering is usually clearer than a single monolithic suite that both over-mocks and boots the entire system.

## 21. When Are `ArgumentCaptor` or `InOrder` Needed?

Mockito has powerful APIs, yet migrations should use them only when **the contract genuinely requires them**.

### 21.1. `ArgumentCaptor` to Inspect SUT-Constructed Payloads

If `ReceiptRepository` were mocked instead of faked:

~~~java
ArgumentCaptor<Receipt> captor =
        ArgumentCaptor.forClass(Receipt.class);

verify(receipts).save(captor.capture());

Receipt saved = captor.getValue();

assertEquals("ORD-7", saved.orderId());
assertEquals(new BigDecimal("30.00"), saved.amount());
~~~

Captors fit well when outputs do not expose everything or the SUT builds complex DTOs. Since `Receipt` is an immutable record, direct comparison is also very clean:

~~~java
verify(receipts).save(expectedReceipt);
~~~

### 21.2. `InOrder` to Protect Causal Ordering

When "reserve before charge" is genuinely required, use `InOrder` on the relevant mocks as in section 15.1. Do not pull loggers, mappers, config readers, and every helper into the same `InOrder` just because current code calls them in some sequence.

### 21.3. Do Not Use `verify` to Check Pure Calculations

A pure total-calculation method should be checked via:

~~~java
assertEquals(
        new BigDecimal("30.00"),
        result.amount());
~~~

rather than mocking a calculator and verifying every addition/multiplication. If the calculator is domain logic under test, execute the real calculator.

## 22. Safe Migration Roadmap in Small Batches

### Phase A — Inventory and Categorization

For each legacy test, document:

- Name of the protected behavior.
- Which dependencies perform I/O or hold global state.
- Whether the current double is a stub, fake, mock, spy, or real environment.
- Why an interaction or ordering is being verified.
- Whether the test reads/writes real resources.
- Risk of breaking under JVM/Mockito/JUnit upgrades.

### Phase B — Capture Behavior Before Converting

Run or inspect the baseline in the project's current environment. Add characterization tests for happy paths, errors, and edge cases. **Do not hardcode random timestamps** from legacy runs as fixed expected values.

Separate historical bugs slated for later fixes from approved behavior.

### Phase C — Open the Smallest Seam

Extract **one** external dependency out of the SUT first—for example, `PaymentGateway`. Keep a production adapter calling the legacy SDK. Allow tests to inject a mock.

As needed, proceed with `Inventory`, `ReceiptRepository`, and `Clock`. Avoid rewriting an entire service in one commit solely to shrink test line counts.

### Phase D — Choose Doubles by Contract

- Mockito for boundary responses, exceptions, and interactions.
- Fakes for stateful data and small domain rules.
- Hand-written stubs for minimal interfaces needing few scenarios.
- Real objects for pure logic.
- Integration tests for infrastructure, transactions, or real adapters.

Each test should have the **minimal setup required to reach its branch**.

### Phase E — Migrate Test by Test

For each test:

1. Restate the goal in business terms.
2. Build independent fixtures.
3. Stub only dependencies exercised by that branch.
4. Call the real SUT.
5. Assert outputs/state/exceptions.
6. Verify mandatory or forbidden external side effects.
7. Run the entire test class to check for state bleed.
8. Compare against the baseline before removing the equivalent old test.

Never delete an integration test if the new unit tests **do not cover the same risk layer**.

### Phase F — Clean Up Legacy Tooling

Once no remaining tests require a given interception framework:

- Remove obsolete test dependencies per the build plan.
- Remove legacy annotations/runners from migrated tests.
- Delete unused global helpers.
- Leave behind no shared stateful static fakes.
- Enforce consistent Mockito/JUnit version management.

Do not remove tooling prematurely while scenarios lacking replacements remain.

### Phase G — Verify Refactoring Resilience

Try a harmless refactor such as renaming a pure helper, extracting a DTO builder, or adding valid caching. Good business tests should **stay green**. Next, introduce an intentional business bug such as charging before reserving or skipping stock release; the relevant tests must **turn red**.

That is a far better quality criterion than raw `verify` counts across the suite.

## 23. Migration Mistakes That Degrade Test Quality

### 23.1. Mocking the Class Under Test Itself

~~~java
CheckoutService service = mock(CheckoutService.class);
when(service.checkout(command)).thenReturn(expected);
~~~

The test executes zero real logic. **Keep the real SUT** and swap only dependencies needing isolation.

### 23.2. Replacing Stateful Fakes with Fragile `when/thenReturn` Chains

When a fake repository clearly models state, replacing it with:

~~~java
when(repo.findByOrderId(id))
        .thenReturn(Optional.empty())
        .thenReturn(Optional.of(saved));
~~~

couples the test to read counts. Unless read count itself is a requirement, keep the fake.

### 23.3. Using Spies to Avoid Extracting Dependencies

Spying on a service that makes real HTTP calls can trigger unintended I/O even when a test stubs one method. If you must stub a spy, `doReturn(...).when(spy).method(...)` usually avoids running the real method during setup, yet **does not** prevent unstubbed methods from running for real. Adapter seams remain better for I/O.

### 23.4. Using `reset()` to Mask Shared Fixtures

Avoid:

~~~java
@BeforeEach
void setUp() {
    Mockito.reset(sharedMock);
}
~~~

to compensate for sharing a singleton mock across tests. Create fresh mocks/fakes per test. `reset` also does not automatically clear `HashMap` fakes or custom `Answer` state.

### 23.5. Broadly Mocking System Static Classes

Intercepting `System`, `Thread`, time, or foundational classes can destabilize the runtime or test framework. For clocks and IDs, inject explicit dependencies. Scoped static mocking should remain a narrow bridge.

### 23.6. Deleting Integration Tests Because Unit Tests Are Green

Mockito mocks of repository ports do not prove SQL mappings, and payment mocks do not prove HTTP payloads. Keep real tests at their proper risk layers.

### 23.7. Asserting Every Interaction to Appear "Strict"

If refactoring to add metrics or move a helper breaks tests without changing outputs, check whether the tests mirror implementation details. Verify **enough to protect the contract**, rather than maximizing locked-down calls.

## 24. Troubleshooting Scenario Migrations

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Mockito mock has no effect on SUT | SUT instantiates dependencies with `new` or uses another singleton | Introduce seam and inject the right mock |
| Test with payment mock still hits network | SUT or real adapter still has an unmocked I/O path | Inspect wiring; separate port/adapter |
| `when(...).thenReturn` reports mismatch | Stub uses wrong arguments or different object | Use stable value objects and `eq` where needed |
| Validation test reports unused stubbing | Shared setup defines too many stubs | Move stubbing inside tests that take that branch |
| Duplicate-order test charges twice | Fake does not store state or service skips lookup | Use fresh per-test fake; assert no second charge |
| Decline test passes yet stock is not restored | Only verified method instead of asserting state | Use fake inventory and assert `available` |
| Data bleeds between test classes | Shared static fake/map not isolated | Fresh fake per test |
| Passes solo, fails in full suite | Global mutable state, clock/timezone, unclosed static mock | Remove global state; scope properly |
| Old PowerMock test fails on newer JVM | Incompatible instrumentation/runner | Classify tests; extract seams or use scoped Mockito interception |
| Mockito static mock fails on worker thread | Scope does not cover executing thread | Inject dependency; do not rely on cross-thread scopes |
| Mockito constructor mock misses `new` | Created outside scope, on another thread, or incompatible | Add factory/constructor injection |
| Test only asserts stubbed return value | Mocked the SUT or asserted at wrong boundary | Call real SUT; assert outputs/exceptions |
| Fake repository behaves differently from DB | Missing transactions/versions/constraints | Keep integration tests for the adapter |
| Tests verifying every call break on refactor | Over-verification | Protect only business interactions |
| Fixed-clock tests pass while prod fails on local dates | Missing `ZoneId` specification | Test timezone rules with explicit `Clock` zones |
| Payment timeout leaves reserved stock stuck | Missing compensation policy for unknown outcomes | Design reconciliation/idempotency; do not guess |
| Migrated unit tests green while CI integration red | Dropped evidence of real config or I/O | Retain appropriate integration tests |

### 24.1. Concise Debugging Checklist

When a newly migrated test fails, ask in order:

1. Is the real SUT implementation actually running?
2. Which dependencies are injected, and are they the right double instances?
3. Do stubs match argument values, return types, and exceptions?
4. Are fakes recreated per test and enforcing contractual state?
5. Do assertions protect business behavior or implementation details?
6. Is the bug in unit logic or in the real adapter/infrastructure?
7. Was an unconfirmed legacy behavior assumed to be valid?

Never "fix" failing tests by adding `lenient()`, `reset()`, longer `Thread.sleep`s, or deleting verifications.

## 25. Practice Exercises

### Exercise 1 — Classify Legacy Tests

Given a test calling a real DB, a test using a `HashMap` fake, and a test mocking an email port, classify the test layer, double type, and contractual question each test protects.

### Exercise 2 — Choose Mockito or Fake

For a `ReceiptRepository` called multiple times in one scenario, explain why a fake is usually clearer than chaining `thenReturn(empty, present)`.

### Exercise 3 — Convert a Manual Counting Mock

Write a `CountingNotifier` with `calls` and `lastMessage` fields. Convert it to Mockito `verify(notifier).send(expected)` and compare clarity.

### Exercise 4 — Successful Checkout

Use `InMemoryInventory`, `InMemoryReceiptRepository`, `Clock.fixed`, and a Mockito payment mock. Assert the receipt, stock level, repository state, and charge arguments.

### Exercise 5 — Duplicate Order Checkout

Call the service twice with the same `orderId`. Explain why the fake repository must retain state; verify payment is charged only once. State the test's limitation when two requests arrive concurrently.

### Exercise 6 — Declined Payment

Stub payment to throw `PaymentDeclinedException`. Assert stock returns to its initial count, the repository holds no receipt, and the exception propagates.

### Exercise 7 — Using Only Hand-Written Test Doubles

Replace the payment mock with `StubPaymentGateway`. Assert `calls`, `lastOrderId`, `lastAmount`, and the receipt. When would you want to switch back to Mockito?

### Exercise 8 — Extract a Seam for `new` Client Code

Given a method in a legacy SUT calling `new PaymentClient()`, propose a `PaymentGateway` adapter and constructor injection so unit tests use mocks without construction interception.

### Exercise 9 — Scoped Static Mocking

Use a small static helper in a local test. Try `MockedStatic` inside `try-with-resources`, then refactor the SUT to a `FeatureFlags` interface. Compare coupling and mock scope.

### Exercise 10 — Record/Replay → Arrange/Act/Assert

Given an old test with three ordered expectations, identify which expectation is only a stub, which is a business interaction, and which need not be migrated.

### Exercise 11 — Do Not Mock Pure Logic

A service calls a pure discount-calculation method. Write a test running the real method and asserting output, and compare it with mocking a calculator to return a fixed number.

### Exercise 12 — Captor or Fake?

For a `Receipt` constructed by the SUT, write one test using Mockito `ArgumentCaptor` and another using a fake repository. Explain which is clearer for each goal.

### Exercise 13 — Real-World Idempotency

Suppose two checkouts for the same order ID arrive simultaneously on two instances. Why does this lesson's fake-repository test not prove only one payment happens? Propose unique constraints, payment idempotency keys, and integration/concurrency tests.

### Exercise 14 — Re-layer a Legacy Suite

An old test checks validation, JPA mappings, and an HTTP gateway all together. Propose three corresponding unit/integration/contract groups and state what invariants each layer must protect.

### Exercise 15 — Refactoring Resilience Test

Move a pure calculation into a new helper. Which business tests must stay green? Then intentionally move `charge` ahead of `reserve`; which tests must turn red and why?

### Exercise 16 — Batched Migration Plan

Draft a checklist to migrate 30 legacy tests in three small batches: select representative tests, introduce seams, apply Mockito/fakes, run suites, preserve integration tests, clean up dependencies, and re-verify in CI. Note how to handle unconfirmed behavior discrepancies.

## 26. Completion Checklist

- [ ] Can explain why **not all** test doubles should be converted to Mockito.
- [ ] Accurately distinguishes mocks, stubs, fakes, spies, and real adapters.
- [ ] Selects tools based on **testing goal**, not legacy library names.
- [ ] Understands seams as places where collaborators can be swapped via injection.
- [ ] Runs the **real SUT**, never mocking the class under test.
- [ ] Uses characterization tests to reduce risk before refactoring legacy code.
- [ ] Distinguishes observed behavior from desired business contracts.
- [ ] Knows how to wrap external static/`new` clients in adapters.
- [ ] Uses Mockito for responses, exceptions, and meaningful interactions.
- [ ] Writes small, rule-clear stateful in-memory fakes.
- [ ] Writes hand-written stubs when setup is too trivial for a framework.
- [ ] Avoids rebuilding a custom mocking framework inside test helpers.
- [ ] Avoids spying on adapters with uncontrolled external side effects.
- [ ] Uses `Clock.fixed` and dependency injection to control time.
- [ ] Uses scoped `MockedStatic`/`MockedConstruction` only when genuinely needed, not as a default target design.
- [ ] Prevents scoped interception from leaking across tests.
- [ ] Preserves `STRICT_STUBS` and per-test stub setup.
- [ ] Avoids using `reset` to paper over shared mutable fixtures.
- [ ] Combines state/output assertions with just-enough Mockito verification.
- [ ] Avoids using `verifyNoMoreInteractions` or `InOrder` to mirror full implementations.
- [ ] Does not mistake a fake repository for a transactional DB.
- [ ] Does not mistake sequential no-double-charge for distributed idempotency.
- [ ] Keeps integration/contract tests for real adapters and infrastructure.
- [ ] Splits migrations into small batches allowing behavior comparisons.
- [ ] After migration, harmless refactors keep tests green while business bugs are caught.

## 27. Summary of Choices

When encountering a legacy Java test, do not start by asking "what is the Mockito syntax equivalent for PowerMock/EasyMock/JMockit?" Instead, ask:

- **Which class is the real SUT?**
- **What must hold according to the contract?**
- **Which dependencies cause non-determinism or I/O?**
- **Do we need a fixed response, a simple state machine, or a critical interaction check?**
- **What evidence can only integration tests provide?**

From there:

- **Mockito** fits external ports needing stubbing, throwing, verification, or argument capture.
- **Hand-written stubs/fakes** fit small behaviors, especially when state spans multiple steps.
- **Real objects** fit pure logic, value objects, and stable helpers.
- **Scoped static/constructor mocking** bridges legacy code that cannot be modified immediately, while guiding toward adapters/constructor injection.
- **Integration/contract tests** must remain wherever protocols, mappings, and real transactions need proof.

**Key takeaway:** the goal of migration is not "every test uses Mockito," but **placing dependencies at clear boundaries, making tests state contracts clearly, running stably, and allowing valid refactoring**. A strong suite combines Mockito, hand-written test doubles, and integration tests—each tool used for its intended job.
