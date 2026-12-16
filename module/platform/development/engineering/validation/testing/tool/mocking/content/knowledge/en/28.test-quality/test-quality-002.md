# Use Assertions to Verify Business Behavior Before Counting Calls

> **Chapter:** Test Quality. **Module:** `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`. This lesson guides you through writing Java unit tests that **verify business outcomes and behavior first**, and only then check external interactions that are truly part of the contract. You will distinguish assertions on output/state/exceptions from Mockito verifications, learn when invocation counts are critical conditions (such as never charging twice) versus fragile implementation details, and avoid turning tests into line-by-line transcripts of the SUT.

## 1. Why Start with Business Behavior?

A good unit test answers the question: **given this input, what meaningful outcome or change must the system produce?**

For example, when a customer pays for an order, what users and the system care about is:

- The total amount is calculated correctly.
- A successful transaction creates the right order.
- The order is saved with the corresponding transaction ID.
- When payment is declined, no order is recorded as paid.
- An invalid request produces no side effects.

These questions describe **observable behavior**. They do not depend on how many helpers the service calls, whether configuration is read before or after, or whether an internal cache is used.

By contrast, a test that counts every call can lock down the current structure:

```java
verify(repository, times(1)).findById("ORD-1");
verify(repository, times(1)).existsById("ORD-1");
verify(repository, times(1)).save(order);
verifyNoMoreInteractions(repository);
```

If the code is refactored to use a different query, caching, or a combined repository method, the test can fail even though business outcomes have not changed. The test is then protecting **how the code is written** instead of protecting the contract.

A helpful thinking order:

1. Identify the outcome, state, or exception observable by the caller/system.
2. Invoke the real SUT with representative data.
3. Use JUnit assertions to verify the business outcome.
4. Only afterwards verify meaningful side effects or boundary interactions on collaborators.
5. Count invocations only when **the count itself is part of the contract**.

This does not mean every test must contain both assertions and `verify`. If the return value already proves the behavior, assertions may be all you need. If the behavior is sending an email, charging payment, or publishing an event, you need to check the side effect at the corresponding boundary.

## 2. Assertions and Verification Protect Two Different Things

JUnit assertions and Mockito verifications can appear in the same test, but they do not replace each other.

| Mechanism | Question | Example | Does Not Prove by Itself |
| --- | --- | --- | --- |
| **Assertion on output** | What result did the SUT return? | `assertEquals(expected, actual)` | That an external side effect was actually requested. |
| **Assertion on state** | What is the observable state after the action? | `assertEquals(2, cart.items().size())` | How many times internal interactions occurred. |
| **Assertion on exception** | What exception must this input/error raise? | `assertThrows(PaymentDeclinedException.class, ...)` | Which calls a collaborator received, unless checked separately. |
| **Mockito verification** | Which interactions did the SUT send to a mock? | `verify(gateway).charge(customer, amount)` | That a real database committed or external system succeeded. |
| **Count verification** | How many times did a critical interaction happen? | `verify(gateway, times(1)).charge(...)` | That the overall business result is right without assertions. |
| **`ArgumentCaptor`** | What data did the actual arguments sent to a collaborator contain? | `captor.capture()` then assert fields | That logic inside the collaborator executed successfully. |

Example:

```java
when(gateway.charge("C-1", 12_500L))
        .thenReturn(new PaymentReceipt("TX-9"));

CheckoutResult actual = sut.checkout(command);

assertEquals(expected, actual);
verify(gateway).charge("C-1", 12_500L);
```

- `when(...).thenReturn(...)` configures the mock's response.
- `assertEquals` checks the result produced by the real SUT.
- `verify` confirms the SUT requested the collaborator to perform the side effect.

Stubbing a mock alone does not test SUT logic. Verifying alone does not prove the business output is correct.

## 3. When Is an Invocation Count Truly Part of the Contract?

Call counts are worth checking when **each invocation has distinct observable meaning or its own cost/risk**.

| Interaction | Why Count May Matter | Usually Appropriate Check |
| --- | --- | --- |
| Charging via payment gateway | Calling twice can double-charge the customer | Verify once per payment request |
| Sending confirmation email | Repeated sends spam the recipient with duplicate emails | Verify once if contract requires one email |
| Publishing business events | Duplicate events trigger duplicate processing in consumers | Verify event count per contract |
| Saving an order | Duplicate saves can create duplicate records if non-idempotent | Verify once or inspect final state |
| Reading getters/pure helpers | Usually has no side effects | No need to count |
| Reading cache or config | Strategy, batching, or caching can change without changing results | Count only if access cost/performance is an explicit requirement |
| Calling logger/metrics | Usually observability details | Verify only when metrics/audit are a protected contract |
| Retrying requests | Attempt count may be an operational policy | Verify count if retry policy is the behavior under test |

A useful question: **if the call count changes while the output and all business side effects remain right, would users or integrated systems notice a violation?**

- If **yes**, the count may belong to the contract.
- If **no**, it may just be an implementation detail and need not be locked in a unit test.

For example, calling a payment gateway twice is not equivalent to calling a total-calculation helper twice. One can charge twice; the other may just repeat a pure calculation.

## 4. Production Example: `CheckoutService`

Let us build a simple checkout service. Business rules:

1. Customer ID must be non-blank and amount must be greater than 0.
2. The service sends a charge request to the payment gateway.
3. If the transaction succeeds, the service generates an order ID, saves the order with the transaction ID, and returns the result.
4. If the payment gateway declines, the service throws `PaymentDeclinedException` and does not save the order.
5. For one successful `checkout` call, **the customer must be charged only once**.

Using Java 17. Place types in package `training.testquality`:

```java
package training.testquality;

import java.util.Objects;

record CheckoutCommand(String customerId, long amountCents) {}

record PaymentReceipt(String transactionId) {}

record Order(
        String orderId,
        String customerId,
        long amountCents,
        String transactionId
) {}

record CheckoutResult(
        String orderId,
        String transactionId,
        long chargedCents
) {}

interface PaymentGateway {
    PaymentReceipt charge(String customerId, long amountCents);
}

interface OrderRepository {
    void save(Order order);
}

interface OrderIdGenerator {
    String nextId();
}

final class PaymentDeclinedException extends RuntimeException {
    PaymentDeclinedException(String message) {
        super(message);
    }
}

public final class CheckoutService {
    private final PaymentGateway paymentGateway;
    private final OrderRepository orderRepository;
    private final OrderIdGenerator idGenerator;

    public CheckoutService(
            PaymentGateway paymentGateway,
            OrderRepository orderRepository,
            OrderIdGenerator idGenerator
    ) {
        this.paymentGateway =
                Objects.requireNonNull(paymentGateway, "paymentGateway");
        this.orderRepository =
                Objects.requireNonNull(orderRepository, "orderRepository");
        this.idGenerator =
                Objects.requireNonNull(idGenerator, "idGenerator");
    }

    public CheckoutResult checkout(CheckoutCommand command) {
        if (command == null
                || command.customerId() == null
                || command.customerId().isBlank()
                || command.amountCents() <= 0) {
            throw new IllegalArgumentException("Invalid checkout command");
        }

        PaymentReceipt receipt = paymentGateway.charge(
                command.customerId().trim(),
                command.amountCents()
        );

        if (receipt == null
                || receipt.transactionId() == null
                || receipt.transactionId().isBlank()) {
            throw new IllegalStateException("Invalid payment receipt");
        }

        String orderId = idGenerator.nextId();
        Order order = new Order(
                orderId,
                command.customerId().trim(),
                command.amountCents(),
                receipt.transactionId()
        );

        orderRepository.save(order);

        return new CheckoutResult(
                order.orderId(),
                receipt.transactionId(),
                command.amountCents()
        );
    }
}
```

In a real project, each `public` type can be placed in its own file; the remaining types in the example can stay package-private. `CheckoutService` is the **real SUT**. The three interfaces are dependencies that can be replaced with Mockito mocks so tests do not hit a real payment provider or database.

Contract note: this example assumes one service call is a single charge request with no internal retries. If a product has a retry/idempotency policy, define retry behavior separately and ensure the gateway handles idempotency keys appropriately.

## 5. Success Test: Assertions First, Verification Second

Place `src/test/java/training/testquality/CheckoutServiceTest.java`:

```java
package training.testquality;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class CheckoutServiceTest {

    @Mock
    PaymentGateway paymentGateway;

    @Mock
    OrderRepository orderRepository;

    @Mock
    OrderIdGenerator idGenerator;

    private CheckoutService sut;

    @BeforeEach
    void setUp() {
        sut = new CheckoutService(
                paymentGateway,
                orderRepository,
                idGenerator
        );
    }

    @Test
    void thanhToanThanhCongTraKetQuaVaLuuDon() {
        CheckoutCommand command =
                new CheckoutCommand(" C-17 ", 12_500L);
        PaymentReceipt receipt = new PaymentReceipt("TX-9");

        when(paymentGateway.charge("C-17", 12_500L))
                .thenReturn(receipt);
        when(idGenerator.nextId()).thenReturn("ORD-42");

        CheckoutResult actual = sut.checkout(command);

        CheckoutResult expected =
                new CheckoutResult("ORD-42", "TX-9", 12_500L);

        // 1. Verify business behavior first.
        assertEquals(expected, actual);

        // 2. Verify contractual side effects.
        // A single charge matters because repeated charges can double-bill.
        verify(paymentGateway, times(1)).charge("C-17", 12_500L);
        verify(orderRepository).save(
                new Order("ORD-42", "C-17", 12_500L, "TX-9")
        );
    }

    @Test
    void thanhToanBiTuChoiThiKhongLuuDon() {
        CheckoutCommand command =
                new CheckoutCommand("C-18", 8_000L);

        when(paymentGateway.charge("C-18", 8_000L))
                .thenThrow(new PaymentDeclinedException("Card declined"));

        assertThrows(
                PaymentDeclinedException.class,
                () -> sut.checkout(command)
        );

        // Must not save a paid order when the gateway declines.
        verify(orderRepository, never()).save(any(Order.class));
    }

    @Test
    void commandKhongHopLeThiKhongGoiDependency() {
        CheckoutCommand command = new CheckoutCommand(" ", 8_000L);

        assertThrows(
                IllegalArgumentException.class,
                () -> sut.checkout(command)
        );

        verifyNoInteractions(
                paymentGateway,
                orderRepository,
                idGenerator
        );
    }
}
```

### Reading the Test in Behavioral Order

The success test has four parts:

- **Arrange:** create the command, stub the payment receipt and order ID.
- **Act:** call `sut.checkout(command)` once.
- **Assert:** compare the expected `CheckoutResult` with the actual result.
- **Verify:** after confirming the result, verify the gateway charged the right customer/amount and the repository received the right order.

`verify(paymentGateway, times(1))` is meaningful because one payment must not accidentally trigger twice. `verify(orderRepository).save(...)` also requires one call by default; writing `times(1)` explicitly there is not wrong, though usually unnecessary unless you want to emphasize cardinality.

If the service is refactored to add a metric or use a new helper, the test does not need to change as long as the output and contractual side effects remain right.

## 6. Why Not Count Every Call?

Suppose the service is improved to cache customer configuration or merge a repository query. An old test might contain:

```java
verify(configRepository, times(1)).findCustomer("C-17");
verify(featureRepository, times(1)).findFlag("NEW_CHECKOUT");
verify(orderRepository, times(1)).save(expectedOrder);
verifyNoMoreInteractions(
        configRepository,
        featureRepository,
        orderRepository
);
```

But if those two config lookups are replaced by a single cached snapshot object, or the read order changes, the test can fail even though:

- The customer is still charged the exact amount.
- The order still has the right state.
- There are no bad side effects.
- The public contract has not changed.

This is **over-verification**: the test records too many interactions, making the implementation hard to refactor.

### Things Usually Not Worth Counting

- Getters on data objects.
- Pure internal helpers of the SUT.
- Read counts on a configuration field when performance is outside test scope.
- Non-contractual logger or metric calls.
- Order of two independent queries.
- Invocation counts of a method just to prove the SUT "passed through that line of code."

### Things That May Need Counting

- One charge per payment request.
- One required event per state transition.
- One confirmation email per contract.
- Zero commands sent when validation fails.
- Retry counts if retry policy is a published requirement.
- No commits or publishes when a transaction is declined.

**Do not turn "verify less" into a rigid rule.** The goal is to verify the parts meaningful to integrated systems, not to achieve the lowest possible `verify` count.

## 7. Distinguishing "Right Result" from "Called the Right Collaborator"

A test may need both kinds of evidence.

### 7.1. Assertions Alone Suffice When Output Captures Behavior

For example, a pure calculator:

```java
@Test
void tinhTongTienSauGiamGia() {
    DiscountCalculator sut = new DiscountCalculator();

    long actual = sut.totalAfterDiscount(20_000L, 10);

    assertEquals(18_000L, actual);
}
```

No need to mock or verify an internal helper. The assertion directly checks the contract.

### 7.2. Assertions Need Verification When Side Effects Exist

In `CheckoutService`, a correct return value does not guarantee the gateway received the right request if the SUT could fabricate a result without calling the gateway. Therefore, the success test both asserts `CheckoutResult` and verifies the payment request.

### 7.3. Verification Does Not Replace Assertions

The following test is weak:

```java
when(paymentGateway.charge("C-17", 12_500L))
        .thenReturn(new PaymentReceipt("TX-9"));

sut.checkout(new CheckoutCommand("C-17", 12_500L));

verify(paymentGateway).charge("C-17", 12_500L);
```

It only confirms the mock received a call. If the service generates a wrong order ID, miscalculates totals, or returns the wrong transaction ID, the test misses it.

### 7.4. State Assertions Can Be Better Than Counting Calls

If using a fake repository or real object, you can verify state after the action:

```java
import java.util.HashMap;
import java.util.Map;
import java.util.Optional;

import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

final class InMemoryOrderRepository implements OrderRepository {
    private final Map<String, Order> orders = new HashMap<>();

    @Override
    public void save(Order order) {
        orders.put(order.orderId(), order);
    }

    Optional<Order> findById(String orderId) {
        return Optional.ofNullable(orders.get(orderId));
    }
}

PaymentGateway paymentGateway = mock(PaymentGateway.class);
OrderIdGenerator idGenerator = mock(OrderIdGenerator.class);
when(paymentGateway.charge("C-17", 12_500L))
        .thenReturn(new PaymentReceipt("TX-9"));
when(idGenerator.nextId()).thenReturn("ORD-42");

InMemoryOrderRepository repository = new InMemoryOrderRepository();
CheckoutService sut = new CheckoutService(
        paymentGateway,
        repository,
        idGenerator
);

CheckoutCommand command = new CheckoutCommand("C-17", 12_500L);
CheckoutResult result = sut.checkout(command);

assertEquals(
        new Order("ORD-42", "C-17", 12_500L, "TX-9"),
        repository.findById("ORD-42").orElseThrow()
);
```

This is a complete combined example: the payment gateway and ID generator are stubbed mocks, while the repository is a stateful fake. Saved state is more direct evidence than counting a `save` call on a mock. However, a fake only verifies coordination logic against the fake; it does not prove production SQL or transactions work.

## 8. When to Use `never()`, `times()`, `atLeast()`, and `atMost()`?

Mockito provides counting modes:

| API | Meaning | Reasonable Use Case |
| --- | --- | --- |
| `verify(mock).call(...)` | Defaults to exactly **once** | A required side effect happens once. |
| `times(n)` | Exactly `n` times | One charge or publish matching declared cardinality. |
| `never()` | Zero times | Do not save an order when payment is declined. |
| `atLeast(n)` | At least `n` times | Only when the contract genuinely permits multiple invocations. |
| `atMost(n)` | At most `n` times | Capping requests/side effects by policy. |
| `only()` | Only the verified interaction occurred on the mock | Use cautiously when no other interaction is allowed. |

Example:

```java
verify(paymentGateway, times(1)).charge("C-17", 12_500L);
verify(orderRepository, never()).save(any(Order.class));
```

Do not use `atLeastOnce()` instead of `times(1)` if repeated calls could cause double billing. Conversely, do not use `times(1)` to lock down an interaction whose contract only requires "at least once."

**Call counts must come from business or protocol requirements**, not by counting how many lines currently make calls in the code.

## 9. Counting Calls Is Not Checking Order

A test can verify that two interactions both happened, yet that does not prove ordering. Independent Mockito `verify` calls do not check overall sequence.

If a protocol requires ordering, use `InOrder` selectively:

```java
InOrder order = inOrder(paymentGateway, orderRepository);

order.verify(paymentGateway).charge("C-17", 12_500L);
order.verify(orderRepository).save(expectedOrder);
```

The example above fits if the contract specifies saving the order only after the payment gateway confirms success. But if two calls have no contractual ordering constraint, do not add `InOrder` just to make the test "stricter."

A test should verify genuine **causal conditions**: do not save an order before payment is confirmed. For many systems, asserting the result and checking forbidden side effects on failure paths is enough; you do not need to record every interaction in sequence.

## 10. `ArgumentCaptor`: Check Contents Instead of Only Counting

When an argument is an object created dynamically by the SUT, `ArgumentCaptor` lets you inspect the data passed to a collaborator.

For example, replacing the save verification in the success test:

```java
ArgumentCaptor<Order> orderCaptor =
        ArgumentCaptor.forClass(Order.class);

verify(orderRepository, times(1)).save(orderCaptor.capture());

Order saved = orderCaptor.getValue();

assertEquals("ORD-42", saved.orderId());
assertEquals("C-17", saved.customerId());
assertEquals(12_500L, saved.amountCents());
assertEquals("TX-9", saved.transactionId());
```

This checks both cardinality (one capture) and contents. However, if `Order` is a record with value-based `equals`, the shorter form:

```java
verify(orderRepository).save(expectedOrder);
```

is usually easier to read. Use a captor when:

- An object has many fields but only a few belong to the contract.
- Some values are generated by the SUT and unknown to the test beforehand.
- You need to inspect payloads/events/requests after the invocation happens.
- Whole-object comparison does not fit due to unstable metadata or timestamps.

Do not use a captor just to replace every `verify(mock).method(expected)`. A captor is a tool for inspecting arguments, not an end in itself.

## 11. Avoid `verifyNoMoreInteractions` as a Default

`verifyNoMoreInteractions(mock)` requires that no unverified invocations remain on that mock. This can be useful when **no additional interaction is permitted** by the contract, but placing it at the end of every test often locks the implementation too tightly.

Example:

```java
verify(paymentGateway).charge("C-17", 12_500L);
verifyNoMoreInteractions(paymentGateway);
```

If the payment gateway later gains a `healthCheck()` call or valid tracing method, the test fails. Ask yourself whether the extra interaction is a business violation or merely an implementation change.

Softer alternatives:

- Verify only important side effects with `verify(...)`.
- Verify a **forbidden** interaction with `never()`.
- Assert output/state to protect outcomes.
- Use `verifyNoInteractions` on branches where the contract requires a collaborator not to be touched at all, such as validation failing before any I/O.

### `verifyNoInteractions` and `never` Differ

```java
// Must not call any method on the gateway:
verifyNoInteractions(paymentGateway);

// Or forbid only a specific side effect:
verify(paymentGateway, never()).charge(anyString(), anyLong());
```

The first statement is stronger: it forbids every interaction on the mock. The second forbids only `charge` matching the arguments; other methods may still be called. Choose according to the contract.

## 12. Error Tests: Assert Exceptions Before Verifying Forbidden Side Effects

A declined-payment test should describe what the caller observes first:

```java
when(paymentGateway.charge("C-18", 8_000L))
        .thenThrow(new PaymentDeclinedException("Card declined"));

assertThrows(
        PaymentDeclinedException.class,
        () -> sut.checkout(new CheckoutCommand("C-18", 8_000L))
);

verify(orderRepository, never()).save(any(Order.class));
```

The assertion proves the service propagates the gateway error according to contract. The verification proves the order-saving side effect did not occur.

There is no need to verify every getter or helper that ran before the exception. If validation must stop before any dependency, test that separately with `verifyNoInteractions` as in section 5.

**Writing assertions before verifications also helps readers see the main purpose of the test:** first the outcome/exception, then the side effects to safeguard.

## 13. Signs a Test Is Locking Implementation Details

Review a test if it shows one or more of these signs:

- Multiple `verify` lines for getters, helpers, or queries without side effects.
- Every mock ends with `verifyNoMoreInteractions`.
- The test uses `InOrder` even though operations are independent.
- The test fails when internal calculations change while the output remains right.
- The test must be updated solely because two queries were combined into one.
- The test verifies every step of building an object instead of checking the final object.
- The test puts `times(1)` on every call solely because current code calls it once.
- The test has no outcome assertions but many verifications.
- The test stubs too much data and only checks that the stubs were called.

### Before and After Example

**Before — testing the implementation:**

```java
sut.checkout(command);

InOrder order = inOrder(
        configRepository,
        paymentGateway,
        orderRepository
);

order.verify(configRepository).findCustomer("C-17");
order.verify(configRepository).findCurrency("C-17");
order.verify(paymentGateway).charge("C-17", 12_500L);
order.verify(orderRepository).save(expectedOrder);
verifyNoMoreInteractions(
        configRepository,
        paymentGateway,
        orderRepository
);
```

**After — testing the contract:**

```java
CheckoutResult actual = sut.checkout(command);

assertEquals(expectedResult, actual);
verify(paymentGateway, times(1)).charge("C-17", 12_500L);
verify(orderRepository).save(expectedOrder);
```

The second version still protects what matters: the customer is charged the right amount once, the result is right, and the right order is saved. It allows the code to be refactored to read configuration differently without breaking tests unnecessarily.

Not every test must look like "after." If query ordering is a mandatory protocol or zero accesses are allowed on a specific branch, the corresponding verification is reasonable. Require proof from the contract.

## 14. Common Misconceptions

| Misconception | Reality | How to Adjust |
| --- | --- | --- |
| More `verify` calls make a better test | Extra verifications can lock implementation details | Verify only meaningful boundaries and side effects. |
| `verify(mock)` proves business logic is right | It only proves a matching invocation occurred | Assert SUT output/state/exceptions. |
| A passing assertion means side effects occurred | Output can be right even if the SUT skipped a collaborator | Verify important side effects or check real/fake state. |
| `times(1)` is always better than default verify | `verify(mock).method()` already defaults to once | Write `times(1)` only to emphasize cardinality. |
| `verifyNoMoreInteractions` belongs in every test | It breaks tests when valid interactions are added | Use only when no extra interaction is contractual. |
| Mock nice/default answers prove collaborators ran right | Mocks return responses defined by the test | Test adapters/collaborators separately if needed. |
| Tests must verify the order of every call | Order only matters if part of the protocol | Use `InOrder` for genuine sequence constraints. |
| Captors are always clearer than `equals` | Captors add boilerplate if objects have stable `equals` | Prefer direct expected comparison when clear enough. |
| One passing success test proves idempotency | It does not test repeated requests or idempotency keys | Write dedicated tests for idempotency/retry contracts. |
| Counting helper calls proves performance | An invocation count does not reflect latency/throughput | Use appropriate benchmarks/metrics if performance is a goal. |

## 15. Behavior-First Test Writing Workflow

For each test using Mockito, walk through these steps:

1. **Name after behavior:** e.g. `thanhToanThanhCongTraKetQuaVaLuuDon`, not `testVerifyTimesOne`.
2. **Prepare meaningful data:** inputs, collaborator return values, and expected outputs.
3. **Stub just enough:** configure only dependencies needed by the SUT on this branch.
4. **Run the real SUT once:** avoid re-calling methods with side effects just to compute expected values.
5. **Assert the primary behavior:** output, state, or exception.
6. **Verify important boundaries:** charge, persist, publish, send, or forbidden interactions.
7. **Count only when cardinality is contractual:** e.g. one request must not charge twice.
8. **Remove redundant verifications:** getters, helpers, internal queries, or non-contractual interactions.
9. **Assess resilience:** if a valid internal refactor breaks the test, revisit what the test is protecting.

### Short Structural Template

```java
@Test
void hanhViNghiepVuDuocMoTaTrongTenTest() {
    // Arrange: required data and stubs.

    // Act: invoke the real SUT once.
    var actual = sut.perform(command);

    // Assert: check business outcome first.
    assertEquals(expected, actual);

    // Verify: check only contractual side effects.
    verify(externalPort).send(expectedMessage);
}
```

Not every test needs `var` or the exact same rigid layout; this is a frame to distinguish the roles of Arrange, Act, Assert, and Verify.

## 16. Self-Check Practice Exercises

### Exercise A — Classify Assertions and Verifications

Given a test with `assertEquals(expected, actual)`, `verify(paymentGateway).charge(...)`, and `verifyNoMoreInteractions(paymentGateway)`. State what each line protects and which line could break when the gateway gains a contract-neutral interaction.

### Exercise B — Catch Duplicate Charge

Modify `CheckoutService` so a refactoring bug calls the gateway twice. Write a test proving one successful checkout charges only once. Explain why this cardinality is contractual, unlike getter call counts.

### Exercise C — Remove Over-Verification

A test verifies three configuration queries in exact order, then verifies save and `verifyNoMoreInteractions`. After refactoring, configuration queries are cached. Rewrite the test to assert the checkout result and verify necessary payment/save calls while keeping business protection intact.

### Exercise D — Payment Declined

Stub the gateway to throw `PaymentDeclinedException`. Write `assertThrows` first, then use `never()` to verify the repository does not save the order. Explain why verifying every method on the gateway is unnecessary.

### Exercise E — State Assertion with a Fake

Replace the repository mock with an in-memory fake. After successful checkout, read the order from the fake and assert transaction ID, customer ID, and amount. Compare this state evidence with `verify(repository).save(...)` and state the fake's limitations relative to a real database.

### Exercise F — Captor or Equals?

An `Order` record implements `equals` across all fields. Compare `verify(repository).save(expectedOrder)` with `ArgumentCaptor<Order>`. Choose the shorter option when the full expected object is known; use a captor when only some fields are dynamic or payloads need inspection.

### Exercise G — Is Ordering Part of the Contract?

One service must charge before saving the order. Another service reads two independent configuration sources. Choose where to use `InOrder` and where not to. Explain the causal constraint in the first case.

### Exercise H — Review an Over-Verified Test

A test has 12 verifications for getters, mappers, repository, logger, and helpers. Pick out which interactions are meaningful side effects or protocols; replace the rest with outcome/state assertions. Explain how the test becomes more resilient after refactoring.

### Guided Answers

- **A:** Assertion checks output; verifying charge checks side effect; `verifyNoMoreInteractions` fits only if every other interaction is forbidden.
- **B:** Charging twice can double-bill, so count is contractual.
- **C:** Keep outcome assertion, verify single charge and correct order save; drop internal cache queries unless contractual.
- **D:** Exception is the observable outcome; `never` save protects the forbidden side effect.
- **E:** Fake enables checking stateful flows but does not verify production SQL/transactions.
- **F:** Use `equals` directly when the expected object is clear; captor when inspecting dynamic fields/data.
- **G:** Charging before saving can be a protocol; ordering of two independent queries need not be locked.
- **H:** Keep verifications only for genuinely meaningful side effects and boundary interactions; assert output/state to check behavior.

## 17. Test Quality Evaluation Checklist

- [ ] Test name describes business behavior or observable outcome.
- [ ] SUT is a real object; mocks replace only dependencies needing isolation.
- [ ] Test has clear input data and expected output.
- [ ] I call the SUT in the Act step and do not repeat calls just to compute expected values.
- [ ] Assertions on output/state/exceptions appear before secondary interaction checks.
- [ ] I verify important side effects such as charge, persist, publish, or send.
- [ ] I count invocations only when cardinality is part of the contract.
- [ ] I know `verify(mock).method()` defaults to checking exactly once.
- [ ] I do not verify meaningless getters/helpers or internal queries.
- [ ] I do not add `verifyNoMoreInteractions` out of habit.
- [ ] I use `never()` for specific forbidden side effects; `verifyNoInteractions` only when forbidding all interactions is contractual.
- [ ] I use `InOrder` only when ordering is a protocol/business rule to protect.
- [ ] I use `ArgumentCaptor` when inspecting dynamic data, not just to add lines.
- [ ] I do not mistake stubbed responses for proof that the real collaborator ran.
- [ ] Tests survive valid internal refactors while still catching contract violations.
- [ ] Behaviors only a real database/adapter can prove have corresponding integration tests.

**Conclusion:** Start with the question **"what business behavior must be true?"** and answer it with assertions. Only afterwards verify external boundary interactions, and count invocations only when once versus multiple times makes a meaningful difference — such as risking duplicate charges or duplicate events. Keeping tests focused on outcomes, side effects, and real protocols catches important bugs without locking code to individual implementation details. That makes Mockito unit tests both valuable for protecting business logic and resilient to refactoring.
