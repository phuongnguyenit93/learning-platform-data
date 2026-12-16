# System Under Test and Collaborators

In the `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING` module, we practice using **test doubles** and **Mockito** to isolate dependencies when writing Java unit tests: from stubbing and argument matchers to `verify` and `ArgumentCaptor`. Before choosing a Mockito technique, we must clearly identify **which object is under test** and **which objects merely assist it in doing its work**. This boundary determines whether a test catches genuine business bugs or simply mirrors how the source code happens to be written.

After this lesson, you will be able to:

- Identify the *system under test* (SUT) and its *collaborators* in a Java processing flow.
- Recognize which dependencies should remain real and which can be replaced by a mock, stub, or fake.
- Write unit tests that observe important outcomes and interactions without coupling too tightly to implementation details.
- Explain why mock, stub, fake, and spy represent different roles/implementations of test doubles.

## 1. What Is the SUT? What Is a Collaborator?

**SUT (System Under Test)** is the piece of behavior that a test case is responsible for proving correct. The SUT can be a function, an object, or a small cluster of objects depending on the test boundary. In object-oriented unit tests, the SUT is typically a real object instantiated via its constructor.

**Collaborator** is any object/dependency the SUT uses to accomplish its task: querying data, performing calculations, calling a payment gateway, publishing events, or sending notifications. A collaborator is not synonymous with a mock: it can be a real object, a test double, or a fixed configured value.

| Role | Question to answer | Example in checkout flow |
| --- | --- | --- |
| SUT | Which behavior is being tested? | `CheckoutService` handling a checkout request |
| Pure collaborator | Which computation can run real, fast, and deterministically? | `PricePolicy` calculating the total amount |
| External-boundary collaborator | Which part involves the network, database, or external services? | `StockGateway`, `PaymentGateway` |
| Side-effect-producing collaborator | Which part sends notifications, writes business logs, or emits events? | `ReceiptSender` |
| Input/output data | Which values cross the boundary? | Product SKU, quantity, `Receipt` |

A class **does not have a fixed role as SUT or collaborator**: when testing `CheckoutService`, `PricePolicy` is a collaborator; when testing pricing logic, `PricePolicy` itself becomes the SUT. Do not confuse data objects like `Receipt` with services that need mocking: usually you should construct real values and compare them directly.

## 2. Drawing the Boundary Before Writing Tests

Suppose an ordering feature needs to check inventory, calculate the price, charge payment, and send a receipt:

```mermaid
flowchart LR
    T["JUnit test"] --> S["CheckoutService<br/>(real SUT)"]
    S --> P["PricePolicy<br/>(real object)"]
    S --> K["StockGateway<br/>(test double)"]
    S --> G["PaymentGateway<br/>(test double)"]
    S --> R["ReceiptSender<br/>(test double)"]
    K -.-> DB[("Real data store")]
    G -.-> API["Real payment service"]
    R -.-> EXT["Receipt delivery system"]
```

Dashed arrows represent the real systems **behind** the integration ports; the unit test here does not call them. The SUT still runs real logic. Replacing `StockGateway` or `PaymentGateway` with test doubles lets the test deliberately simulate "in stock", "out of stock", and "payment succeeded" without depending on the network, sandbox accounts, or shared environment data.

A sensible boundary depends on what you want to prove:

- If the goal is **checkout rules**, choose `CheckoutService` as the SUT and replace I/O ports.
- If the goal is **correct SQL queries**, the query/repository object is the SUT; test against an appropriate test database rather than mocking the query itself.
- If the goal is **HTTP endpoints and request/response mapping**, choose an integration test or slice test; mocking every layer beneath the controller can miss wiring or serialization bugs.

A well-isolated unit test does not mean mocking every dependency is mandatory. Pure, cheap, and behaviorally stable objects are often more useful when run for real.

## 3. Java Example: Real SUT, Collaborators Injected via Constructor

The following example uses Java 17. For readability, types are placed side by side and `package` declarations are omitted; in a real project, they can be split into separate files.

```java
interface StockGateway {
    boolean isAvailable(String sku, int quantity);
}

interface PaymentGateway {
    String charge(String customerId, long amountVnd);
}

interface ReceiptSender {
    void send(Receipt receipt);
}

record Receipt(String customerId, String transactionId, long amountVnd) {}

// Pure object: no network/DB access and no mutable state.
final class PricePolicy {
    long totalVnd(int quantity, long unitPriceVnd) {
        return Math.multiplyExact((long) quantity, unitPriceVnd);
    }
}

// SUT: business orchestration behavior to be tested.
final class CheckoutService {
    private final StockGateway stock;
    private final PaymentGateway payment;
    private final ReceiptSender receiptSender;
    private final PricePolicy pricePolicy;

    CheckoutService(
            StockGateway stock,
            PaymentGateway payment,
            ReceiptSender receiptSender,
            PricePolicy pricePolicy) {
        this.stock = stock;
        this.payment = payment;
        this.receiptSender = receiptSender;
        this.pricePolicy = pricePolicy;
    }

    String checkout(
            String customerId, String sku, int quantity, long unitPriceVnd) {
        if (quantity <= 0 || unitPriceVnd <= 0) {
            throw new IllegalArgumentException("Invalid quantity or price");
        }

        long total = pricePolicy.totalVnd(quantity, unitPriceVnd);
        if (!stock.isAvailable(sku, quantity)) {
            throw new IllegalStateException("Out of stock");
        }

        String transactionId = payment.charge(customerId, total);
        receiptSender.send(new Receipt(customerId, transactionId, total));
        return transactionId;
    }
}
```

Here **`CheckoutService` is the SUT**, and the four objects in its constructor are collaborators. `PricePolicy` is used for real because its computation runs deterministically in memory. The other three interfaces act as **seams** allowing tests to swap out external connections. Constructor injection makes dependencies visible, makes constructing the SUT easy, and avoids tampering with `private` fields via reflection.

This example focuses on boundary separation; in a production system, selling prices must come from a trusted data source, and payment flows also need error handling, transactions, and idempotency.

## 4. Testing Behavior with JUnit 5 and Mockito

Assume the project declares JUnit Jupiter, `mockito-core`, and `mockito-junit-jupiter` dependencies. The test below is placed in the same package as the sample code to access non-`public` classes.

```java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class CheckoutServiceTest {
    @Mock StockGateway stock;
    @Mock PaymentGateway payment;
    @Mock ReceiptSender receiptSender;

    private CheckoutService sut;

    @BeforeEach
    void setUp() {
        // Run the real logic of SUT and PricePolicy.
        sut = new CheckoutService(
                stock, payment, receiptSender, new PricePolicy());
    }

    @Test
    void chargesAndSendsReceiptWhenStockIsAvailable() {
        // Arrange: control responses from external collaborators.
        when(stock.isAvailable("BOOK-01", 2)).thenReturn(true);
        when(payment.charge("C-01", 300_000L)).thenReturn("TX-09");

        // Act: call the REAL method on SUT.
        String transactionId =
                sut.checkout("C-01", "BOOK-01", 2, 150_000L);

        // Assert: return value and important business effects.
        assertEquals("TX-09", transactionId);
        verify(payment).charge("C-01", 300_000L);

        ArgumentCaptor<Receipt> receiptCaptor =
                ArgumentCaptor.forClass(Receipt.class);
        verify(receiptSender).send(receiptCaptor.capture());
        assertEquals(
                new Receipt("C-01", "TX-09", 300_000L),
                receiptCaptor.getValue());
    }

    @Test
    void doesNotChargeOrSendReceiptWhenOutOfStock() {
        when(stock.isAvailable("BOOK-01", 2)).thenReturn(false);

        assertThrows(
                IllegalStateException.class,
                () -> sut.checkout("C-01", "BOOK-01", 2, 150_000L));

        // This is a business constraint: must not charge or send receipt.
        verifyNoInteractions(payment, receiptSender);
    }
}
```

Reading the test in four steps:

1. **Arrange:** `@Mock` creates substitute objects. `when(...).thenReturn(...)` configures responses so the SUT takes a specific business branch. Unstubbed calls return Mockito's default values.
2. **Act:** call `sut.checkout(...)` on **the real object**. If you mock the SUT itself and stub `checkout`, the test only proves Mockito returns the configured value and does not test `CheckoutService` logic.
3. **Assert:** `assertEquals` and `assertThrows` check outcomes observable to the caller. This is usually the first priority.
4. **Verify when needed:** `verify(payment).charge(...)` checks the charged amount; `ArgumentCaptor` captures the `Receipt` created by the SUT to inspect the outgoing data. On the out-of-stock branch, `verifyNoInteractions` proves the two dangerous side effects do not occur.

In the success case, the arguments passed to `charge` are concrete values. When arguments are generated dynamically, you can use argument matchers (`eq`, `any`, `argThat`) or `ArgumentCaptor`. There is no need to use a matcher or captor just to verify a value that can already be compared directly.

**Core takeaway:** mocks sit at dependency boundaries; assertions must express the behavior of the SUT. A test does not need to `verify` every call just because Mockito makes it possible.

## 5. How Do Mock, Stub, Fake, and Spy Differ?

**Test double** is the general name for substitute objects used in testing. The terms below describe **roles in a test**, while Mockito is a library that can help implement several of those roles.

| Type | How it works | When to use | Notes |
| --- | --- | --- | --- |
| **Dummy** | Passed merely to satisfy parameter lists; its behavior is unused by the test. | Parameter is irrelevant to the test case. | Do not create a dummy if a real value is simpler. |
| **Stub** | Returns predefined data/responses. | Need the SUT to see "in stock", "not found", or external gateway errors. | `when(...).thenReturn(...)` on a Mockito mock is one way to create a stub. |
| **Fake** | Has simple but working logic, usually backed by in-memory storage. | Replacing a repository with an in-memory data store across multiple scenarios. | A fake can differ from a real DB regarding transactions, constraints, or queries. |
| **Mock** (in the interaction-checking role) | Records calls so the test can assert a meaningful interaction occurred. | Must emit an event, charge once, or skip notifications on failure. | Overly detailed `verify` makes tests brittle during refactoring. |
| **Spy** | Wraps a real object, running real logic while allowing observation/stubbing of selected methods. | Need to preserve most of a collaborator's real behavior. | Real methods can run and produce side effects; use only for a clear reason. |

For example, a `@Mock StockGateway` object **acts as a stub** when we use `when(stock.isAvailable(...))`. With that same Mockito object, if the test adds `verify(stock).isAvailable(...)`, it **acts as a mock to verify interactions**. Therefore, never assume that creating something with `Mockito.mock()` means the test's goal is to verify every call.

An inventory fake could use a real `Map<String, Integer>` in memory to answer `isAvailable`. It is useful when multiple tests need consistent inventory state, though a direct stub is usually clearer for just the two "in stock / out of stock" cases in the example above.

## 6. Which Collaborators Should Be Replaced?

Practical rule: **keep simple logic real when you want to verify it alongside the SUT; replace boundaries that are slow, non-deterministic, hard to control, or produce side effects**.

| Collaborator | Usually sensible choice in unit tests | Reason |
| --- | --- | --- |
| Price calculator, formatter, pure validator | Use real object | Fast, no I/O, helps verify end-to-end behavior. |
| HTTP client, payment gateway, email service | Mock/stub behind an interface | Avoids network and side effects; enables error branches. |
| Repository backed by a real DB | Mock/stub when testing service; test DB when testing repository | Each test type targets a different boundary. |
| Clock or random number source | Inject `Clock.fixed(...)` or a fixed-seed source | Outcomes can be controlled with real objects, without needing a mock. |
| Immutable entity, record, DTO | Create real objects | Direct value comparison makes tests easy to understand. |
| Stateful complex collaborator | Fake if in-memory behavior is trustworthy enough | Needed to verify consistency across multiple operations. |

For instance, testing the rule "orders placed after 5 PM are processed the next day" should inject a fixed `java.time.Clock`. If the SUT calls `LocalDateTime.now()` directly, the test may pass in the morning and fail in the evening. Controlling time is often more important than adding another mock.

## 7. Avoiding Tests Coupled Too Closely to Implementation

Two test cases can both be "green", yet only one truly protects the business contract:

| Brittle test | Behavior-focused test |
| --- | --- |
| `verify(stock, times(1)).isAvailable(...)` in every test even when call count does not matter. | Checks the checkout outcome and that **no charge occurs when out of stock**. |
| `InOrder` enforcing every step—pricing, stock check, logging—in internal order. | Checks order only when order is a business contract, e.g., confirming payment before issuing a receipt. |
| `verifyNoMoreInteractions` on all collaborators after every test. | Forbids an interaction only when that interaction causes a business error or dangerous side effect. |
| Mocking `CheckoutService` itself and stubbing `checkout` to return `"TX-09"`. | Instantiates `new CheckoutService(...)`, stubs collaborators, and calls real `checkout`. |
| Capturing and comparing entire helper objects just because it is possible. | Compares key fields/values of the outgoing contract. |

An internal change such as splitting `PricePolicy` into two methods, adding an inventory cache, or merging pricing steps **should not** force test edits if the business outcomes and side effects remain unchanged. Conversely, if a change causes a receipt to be sent with the wrong amount, the test must fail.

Not every interaction verification is fragile. `verify(payment).charge("C-01", 300_000L)` expresses an important contract: the right customer is charged the right amount. In systems with retries/idempotency, the charge count may be part of the contract; in that case `times(1)` or an equivalent exact check is justified. Base the level of verification on business risk.

## 8. How to Identify SUT and Collaborators When Reading Unfamiliar Code

Consider a service class whose constructor takes five dependencies. Before reaching for Mockito, answer in sequence:

1. **What behavior needs protection?** Write one observable sentence: "If out of stock, the customer is not charged."
2. **Who is responsible for deciding that behavior?** The responsible object/function is the test's SUT.
3. **What does the SUT call outward?** List constructor dependencies as well as static calls, network, DB, clock, files, and message brokers.
4. **Which dependencies can run reliably for real?** Keep them real; create test doubles for boundaries that need control.
5. **What must the test assert?** Prefer return values, state, and exceptions; verify only interactions that form part of the contract.

If testing a simple rule requires mocking dozens of objects and configuring chains like `when(a.getB().getC()...)`, that may signal the SUT is taking on too many responsibilities or depends too deeply on collaborator structure. Consider extracting a pure domain object, defining interfaces at I/O boundaries, or moving to an appropriate integration test.

## Self-Check

**Scenario A.** `RegistrationService` calls a pure `PasswordHasher`, a DB-backed `UserRepository`, and a `WelcomeEmailSender`. You want to prove the welcome email is sent only after account creation succeeds. Which do you choose as SUT and collaborators?

**Suggested answer:** `RegistrationService` is the real SUT; `PasswordHasher` can be used for real if fast and deterministic; `UserRepository` is stubbed to simulate save success/failure; `WelcomeEmailSender` is mocked to verify the email-sending event or verify it is not sent on failure. For tests that need to prove DB unique constraints or transactions, use a repository test with an appropriate database.

**Scenario B.** You have already verified that `checkout` returns the correct transaction ID. Do you need to `verify` every call to `PricePolicy`?

**Suggested answer:** No. How many times `PricePolicy` is called internally is not the customer's contract. Verify meaningful side effects such as the charged amount and the receipt being sent.

**Remember:** the SUT is the real behavior being verified; collaborators are the objects it relies on. Choose test doubles based on **boundaries and risk**, then assert **outcomes along with critical business interactions**. That is the foundation for using Mockito effectively while keeping tests resilient during refactoring.
