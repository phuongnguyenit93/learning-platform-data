# Combining Result Assertions and Verification in the Same Scenario

In Java unit tests, **result assertions** and **interaction verification** answer two different questions:

- **Assertion:** After running the real logic of the unit under test (*system under test* — SUT), do the return value, exception, or observable state meet the requirements?
- **Verification:** Did the SUT ask collaborators to perform the required business effects—or **not** perform forbidden effects?

When a service both returns a result and triggers external effects, checking only one side can let bugs slip through. For instance, an order-placement method that returns `CONFIRMED` yet forgets to save the order still passes a test that only asserts the result. Conversely, a service that calls `save(...)` properly yet returns `OUT_OF_STOCK` can still pass a test that only verifies saving.

This lesson belongs to the **Interaction Verification** chapter of the Java test-double and Mockito practice module. The goal is combining JUnit 5 assertions with `Mockito.verify(...)`, `ArgumentCaptor`, and negative verifications **in the same scenario**, while checking only interactions that genuinely belong to the contract so tests do not become brittle on refactor.

## 1. When Do You Need Both Assertions and Verification?

A good unit test starts from the **behavior to prove**, not from a list of methods to verify. For a service with both a return value and I/O ports, requirements can be split into two categories:

| Question | Appropriate technique | Example |
| --- | --- | --- |
| Did the service choose the right branch? | `assertEquals`, `assertTrue`, `assertFalse` | Enough stock returns `CONFIRMED`. |
| Did the service catch invalid input? | `assertThrows` | Quantity of 0 is rejected. |
| Did the service build the right outgoing data? | `verify(...)` and optionally `ArgumentCaptor` | Saved order contains normalized SKU. |
| Did the service avoid forbidden effects? | `never()` or `verifyNoInteractions(...)` | Out of stock means do not save order and do not send confirmation. |
| Did the service handle collaborator errors properly? | `assertThrows` or error-outcome assertion, combined with `verify` | Save failure means do not send notification. |
| Does the real adapter write to the DB or call HTTP properly? | Integration/contract test | Verify real transactions, requests, and responses. |

**Two complementary layers of evidence:** assertions verify what the caller observes; verification checks the effects the SUT requests from collaborators. Not every test needs both: pure calculations usually need only assertions; an adapter with only `void` methods may need effect verification.

~~~mermaid
flowchart TD
    A["Arrange: real data + mock I/O ports"] --> B["Act: call real SUT"]
    B --> C["Assert: result / exception"]
    B --> D["Verify: business side effect"]
    C --> E["Evaluate the same scenario"]
    D --> E
    E --> F["Avoid verifying internal details outside the contract"]
~~~

**Isolation scope:** Mockito replaces direct dependencies with external effects, not the algorithm under test. The SUT itself must be a real object; if you mock the SUT itself and stub results, the test no longer verifies its logic.

## 2. End-to-End Example: Place Order, Reserve Stock, Save Order, Send Confirmation

Suppose an `OrderPlacementService` performs these steps:

1. Validate order ID, SKU, and quantity.
2. Normalize SKU to uppercase, then request stock reservation.
3. If out of stock, return `OUT_OF_STOCK` and do not save/send confirmation.
4. If stock reservation succeeds, save the normalized order, send confirmation, and return `CONFIRMED`.

The ports are interfaces, passed in via constructor:

~~~java
// Illustrative types may live in the same package.
// In real projects, place each public top-level type in its matching file.
import java.util.Locale;
import java.util.Objects;

interface InventoryGateway {
    boolean reserve(String sku, int quantity);
}

interface OrderStore {
    void save(SavedOrder order);
}

interface ConfirmationSender {
    void send(String orderId);
}

record PlaceOrderCommand(String orderId, String sku, int quantity) {}

record SavedOrder(String orderId, String sku, int quantity) {}

enum PlacementStatus {
    CONFIRMED,
    OUT_OF_STOCK
}

record PlacementResult(PlacementStatus status, String orderId) {}

final class OrderPlacementService {
    private final InventoryGateway inventory;
    private final OrderStore store;
    private final ConfirmationSender sender;

    OrderPlacementService(
            InventoryGateway inventory,
            OrderStore store,
            ConfirmationSender sender) {
        this.inventory = Objects.requireNonNull(inventory);
        this.store = Objects.requireNonNull(store);
        this.sender = Objects.requireNonNull(sender);
    }

    PlacementResult place(PlaceOrderCommand command) {
        Objects.requireNonNull(command, "command");

        if (command.orderId() == null || command.orderId().isBlank()
                || command.sku() == null || command.sku().isBlank()
                || command.quantity() <= 0) {
            throw new IllegalArgumentException("Invalid order");
        }

        String normalizedSku =
            command.sku().trim().toUpperCase(Locale.ROOT);

        if (!inventory.reserve(normalizedSku, command.quantity())) {
            return new PlacementResult(
                PlacementStatus.OUT_OF_STOCK, command.orderId()
            );
        }

        store.save(new SavedOrder(
            command.orderId(), normalizedSku, command.quantity()
        ));
        sender.send(command.orderId());

        return new PlacementResult(
            PlacementStatus.CONFIRMED, command.orderId()
        );
    }
}
~~~

The SUT is the real `OrderPlacementService`. `InventoryGateway`, `OrderStore`, and `ConfirmationSender` are direct dependencies replaced by Mockito. Any HTTP client, database, or message broker behind the production implementation **does not run** in this unit test.

~~~mermaid
flowchart LR
    T["JUnit Jupiter test"] --> S["OrderPlacementService<br/>real SUT"]
    S --> I["InventoryGateway<br/>Mockito mock"]
    S --> R["OrderStore<br/>Mockito mock"]
    S --> N["ConfirmationSender<br/>Mockito mock"]
    I -. "production" .-> A["Inventory API"]
    R -. "production" .-> B["Database"]
    N -. "production" .-> C["Email / messaging"]
~~~

Here `SavedOrder` is a `record` so it has value-based `equals`; this makes assertions on saved order data readable. There is no need to mock data types like `PlaceOrderCommand`, `SavedOrder`, or `PlacementResult`.

## 3. Success Scenario: Assert Result Then Verify Effects

We use `MockitoExtension` to initialize mocks in JUnit Jupiter. The test below both proves the public outcome is `CONFIRMED` and verifies a save command with the right data and a confirmation sent to the right target.

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class OrderPlacementServiceSuccessTest {
    @Mock InventoryGateway inventory;
    @Mock OrderStore store;
    @Mock ConfirmationSender sender;

    private OrderPlacementService service;

    @BeforeEach
    void setUp() {
        service = new OrderPlacementService(
            inventory, store, sender
        );
    }

    @Test
    void confirmsSavesNormalizedOrderAndSendsConfirmationWhenInStock() {
        // Arrange: simulate only the response from the inventory gateway.
        when(inventory.reserve("SKU-7", 2)).thenReturn(true);
        PlaceOrderCommand command =
            new PlaceOrderCommand("ORD-17", " sku-7 ", 2);

        // Act: run the real service logic.
        PlacementResult actual = service.place(command);

        // Assert the result received by the caller.
        assertEquals(
            new PlacementResult(PlacementStatus.CONFIRMED, "ORD-17"),
            actual
        );

        // Verify effects and assert the data passed along.
        ArgumentCaptor<SavedOrder> savedOrder =
            ArgumentCaptor.forClass(SavedOrder.class);

        verify(store).save(savedOrder.capture());
        assertEquals(
            new SavedOrder("ORD-17", "SKU-7", 2),
            savedOrder.getValue()
        );
        verify(sender).send("ORD-17");
    }
}
~~~

Why not only write `assertEquals(CONFIRMED, actual.status())`?

- If the service returns `CONFIRMED` yet forgets to call `store.save(...)`, an assertion on status alone still passes. `verify(store).save(...)` catches the missing effect bug.
- If the service saves the order with an unnormalized SKU, a result assertion still passes. `ArgumentCaptor` lets you inspect the actual `SavedOrder` sent to the storage port.
- If the service saves the right order yet does not send confirmation, `verify(sender).send("ORD-17")` catches it.

Conversely, if you **only** verify `save` and `send`, the test might miss the service returning the wrong status. Combining both makes sense because both the outcome and the effects belong to this scenario's requirements.

### When Is `ArgumentCaptor` Not Needed?

If the expected object is known ahead of time and has value-based `equals`, it can be written more concisely:

~~~java
verify(store).save(new SavedOrder("ORD-17", "SKU-7", 2));
~~~

This is an **alternative option**; there is no need to add it right after a test already using a captor. Use `ArgumentCaptor` when the SUT builds data itself or when checking many fields where direct matchers are hard to read; use direct comparison when one simple expected object expresses enough.

## 4. Failure Scenario: Assert Returned Branch and Verify No Side Effects

If inventory rejects, the result must be `OUT_OF_STOCK`; at the same time, the service **must not** request saving the order or sending confirmation.

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class OrderPlacementServiceRejectedTest {
    @Mock InventoryGateway inventory;
    @Mock OrderStore store;
    @Mock ConfirmationSender sender;

    @Test
    void doesNotSaveOrSendConfirmationWhenOutOfStock() {
        // Arrange
        when(inventory.reserve("SKU-8", 1)).thenReturn(false);
        OrderPlacementService service =
            new OrderPlacementService(inventory, store, sender);

        // Act
        PlacementResult actual = service.place(
            new PlaceOrderCommand("ORD-18", "SKU-8", 1)
        );

        // Assert result
        assertEquals(
            new PlacementResult(
                PlacementStatus.OUT_OF_STOCK, "ORD-18"
            ),
            actual
        );

        // Verify forbidden effects did not occur
        verifyNoInteractions(store, sender);
    }
}
~~~

Here `verifyNoInteractions(store, sender)` fits because the example contract specifies **no operations at all** on those two ports in the out-of-stock branch. It does not forbid calling `inventory.reserve(...)`: checking inventory is precisely what must occur.

For a collaborator with multiple methods where the business only forbids **one specific action**, a narrower verification can be used:

~~~java
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;

// Alternative example when forbidding only the save operation:
verify(store, never()).save(any(SavedOrder.class));
~~~

`never()` requires zero calls **matching that method and matcher**. `verifyNoInteractions(store)` is stronger: it requires zero calls on the mock. Pick the level matching the contract; if the port later gains valid read/log operations, `verifyNoInteractions` can become too tight.

**Note:** `any(SavedOrder.class)` matches only non-null `SavedOrder` instances. If the contract needs to forbid `save(null)` too, use `any()` of matching type or `verifyNoInteractions(store)` when no calls at all are allowed.

## 5. Invalid Data Scenario: Exception Assertion and No-Dependency Verification

A scenario can also combine `assertThrows(...)` with interaction verification. For example, the service must reject quantity 0 **before** touching any I/O port:

~~~java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.verifyNoInteractions;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class OrderPlacementServiceValidationTest {
    @Mock InventoryGateway inventory;
    @Mock OrderStore store;
    @Mock ConfirmationSender sender;

    @Test
    void throwsAndDoesNotCallCollaboratorsWhenQuantityIsInvalid() {
        OrderPlacementService service =
            new OrderPlacementService(inventory, store, sender);

        assertThrows(
            IllegalArgumentException.class,
            () -> service.place(
                new PlaceOrderCommand("ORD-19", "SKU-9", 0)
            )
        );

        verifyNoInteractions(inventory, store, sender);
    }
}
~~~

Here `assertThrows` proves invalid input leads to the right exception type; `verifyNoInteractions` proves validation happens **before any external effect**. If service requirements permit logging errors via a collaborator, narrow the verification so valid interactions are not forbidden.

For input-validation failures, do not pre-configure `when(...)` stubs the service is not supposed to use. They make tests harder to read and can cause `MockitoExtension` to report `UnnecessaryStubbingException` in strict stubbing mode.

## 6. Collaborator Failure Scenario: Assert Exception and Verify No Confirmation Sent

Another useful combination is **failure-path assertion** and **forbidden-effect verification** after an error. Suppose the example service's policy is: if saving the order fails, the error propagates to the caller and no confirmation notification is sent.

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.doThrow;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class OrderPlacementServiceStorageFailureTest {
    @Mock InventoryGateway inventory;
    @Mock OrderStore store;
    @Mock ConfirmationSender sender;

    @Test
    void doesNotSendConfirmationWhenSavingOrderFails() {
        when(inventory.reserve("SKU-9", 1)).thenReturn(true);
        doThrow(new IllegalStateException("Storage unavailable"))
            .when(store).save(any(SavedOrder.class));

        OrderPlacementService service =
            new OrderPlacementService(inventory, store, sender);

        IllegalStateException error = assertThrows(
            IllegalStateException.class,
            () -> service.place(
                new PlaceOrderCommand("ORD-20", "SKU-9", 1)
            )
        );

        assertEquals("Storage unavailable", error.getMessage());
        verifyNoInteractions(sender);
    }
}
~~~

Because `OrderStore.save(...)` is a `void` method, `when(store.save(...)).thenThrow(...)` cannot be used. `doThrow(...).when(store).save(...)` is the right syntax to configure the error. The test above simulates a save failure and ensures the service **does not send confirmation afterward**.

In production code, a save failure might require rollback, retry, or returning a different status code. This example only verifies **the policy defined on the sample service**. Mock tests do not prove real database transactions behave properly; that belongs to integration tests.

## 7. Pairing `ArgumentCaptor` with Assertions Sparingly

`ArgumentCaptor<T>` reads the actual argument the SUT passed to a mock:

~~~java
ArgumentCaptor<SavedOrder> captor =
    ArgumentCaptor.forClass(SavedOrder.class);

verify(store).save(captor.capture());

SavedOrder actualSaved = captor.getValue();
assertEquals("ORD-17", actualSaved.orderId());
assertEquals("SKU-7", actualSaved.sku());
assertEquals(2, actualSaved.quantity());
~~~

The snippet above is **an alternative** to asserting `new SavedOrder(...)` equality in the success test. Choose only one style fitting what needs to be proven.

A few notes:

- `captor.capture()` registers a matcher for capturing arguments during **verification**; it does not itself generate a `SavedOrder` as test data.
- `getValue()` is meaningful only after verification succeeds and has captured a call.
- If multiple calls need inspection, `getAllValues()` can be used along with count verification per the contract.
- If checking only one known simple argument, `verify(sender).send("ORD-17")` is usually clearer than a captor.
- If verifying a condition rather than reading the whole object, `argThat(...)` can be brief, yet a long, hard-to-read predicate is rarely better than a captor + assertions.

The core idea is identifying **which properties carry business meaning**. Do not capture and assert every unrelated technical field just to make a test "detailed."

## 8. Avoiding Duplicate or Overly Tight Verification

Mockito allows many styles of verification, yet not every style belongs in every test.

| Technique | When to use | Risk when overused |
| --- | --- | --- |
| `verify(mock).method(...)` | The method's effect is part of the contract. | Test depends on implementation if the method is only an intermediate step. |
| `verify(mock, never()).method(...)` | One specific action is forbidden. | Too narrow a matcher can miss calls with other arguments. |
| `verifyNoInteractions(mock)` | The entire port must not be used in the scenario. | Forbids harmless/valid additional interactions when extending code. |
| `verify(mock, times(n))` | Execution count is a business rule. | Brittle if you only care that the effect happened. |
| `InOrder` | Call order is a business requirement, e.g., save before publishing an event. | Forces implementation ordering onto tests despite no commitment. |
| `verifyNoMoreInteractions(...)` | Only when the contract constrains all remaining calls. | Breaks tests due to logging, metrics, or valid side interactions. |

### `verifyNoMoreInteractions` Is Not a "Quality Badge"

For example:

~~~java
verify(store).save(new SavedOrder("ORD-17", "SKU-7", 2));
verify(sender).send("ORD-17");
// Do not automatically append verifyNoMoreInteractions(store, sender).
~~~

If the service adds another valid interaction (such as updating a metric), `verifyNoMoreInteractions` can break the test even though outcomes and business contracts remain right. Use it when **no other calls at all** is truly what needs proving.

### Do Not Check Ordering If Outcomes Do Not Depend on Ordering

In the example, the order `store.save(...)` then `sender.send(...)` is the current service policy. If the system strictly requires never notifying before saving succeeds, we can write **a dedicated test** for that ordering rule using `InOrder`:

~~~java
import static org.mockito.Mockito.inOrder;
import org.mockito.InOrder;

// Place these lines in a test that ran the success branch.
InOrder inOrder = inOrder(store, sender);
inOrder.verify(store).save(
    new SavedOrder("ORD-17", "SKU-7", 2)
);
inOrder.verify(sender).send("ORD-17");
~~~

Use only when order itself is an important commitment. There is no need to additionally verify order between `inventory.reserve(...)` and every data transformation if the test already protects the right results and necessary effects.

## 9. Result Assertions vs. Interaction Verification: How to Choose

You can follow a four-step workflow for each scenario:

1. **State the public behavior:** "When in stock, return `CONFIRMED`; when out of stock, return `OUT_OF_STOCK`."
2. **Identify required/forbidden effects:** "Success must save the order and send confirmation; out of stock must not save or send."
3. **Use assertions to protect outcomes, verification for effects:** If saving data created by the SUT, add a captor or direct comparison.
4. **Remove unnecessary verifications:** If dropping a `verify` leaves the test fully protecting the contract, that `verify` may be an implementation detail.

Decision table for the example:

| Scenario | Recommended assertion | Valuable verification |
| --- | --- | --- |
| In stock | `PlacementResult(CONFIRMED, id)` | `save(...)` with right data; `send(id)`. |
| Out of stock | `PlacementResult(OUT_OF_STOCK, id)` | No save, no send. |
| Invalid quantity | `assertThrows(IllegalArgumentException.class)` | No calls to I/O ports. |
| Save failure | `assertThrows(IllegalStateException.class)` | No confirmation sent. |

There is no need to separately verify every call to `reserve(...)` in every test. Stubbing `reserve("SKU-7", 2)` combined with the right outcome and effects usually suffices to show the service used the response as expected. If the **exact SKU and quantity sent to inventory** is an important contract needing independent protection, you can add `verify(inventory).reserve("SKU-7", 2)` in an appropriate test—but avoid repeating it mechanically.

### What If Using a Fake Instead of Mockito?

An `InMemoryOrderStore` can hold a list of saved orders. Then the test can **assert the fake's state** instead of `verify(store).save(...)`. Both approaches are strategies for observing external outcomes of the SUT:

- Mockito mock: records calls and arguments to verify.
- Stateful fake: provides a simple implementation, then asserts final data.

Do not use both a fake and lots of verifications at once just to "check twice." Pick the expression that is concise, accurate, and fits the test's boundary.

## 10. BDD: Given – When – Then Still Combines Both Checks

If a team uses BDDMockito, the idea stays the same. **Given** stubs collaborator behavior, **When** calls the real SUT, **Then** both asserts and verifies necessary effects:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.BDDMockito.given;
import static org.mockito.BDDMockito.then;

// This snippet sits inside a test with mock fields inventory, store, sender.
given(inventory.reserve("SKU-7", 2)).willReturn(true);

OrderPlacementService service =
    new OrderPlacementService(inventory, store, sender);

PlacementResult result = service.place(
    new PlaceOrderCommand("ORD-17", "SKU-7", 2)
);

assertEquals(
    new PlacementResult(PlacementStatus.CONFIRMED, "ORD-17"),
    result
);
then(store).should().save(
    new SavedOrder("ORD-17", "SKU-7", 2)
);
then(sender).should().send("ORD-17");
~~~

`then(mock).should()` is the BDD form corresponding to `verify(mock)`. It does not replace JUnit's `assertEquals`, and does not force every test to include verification. When reading a test, distinguish the **Then for SUT outcome** from the **Then for effects on collaborators**.

## 11. Common Mistakes and Misconceptions

| Symptom | Common cause | How to handle |
| --- | --- | --- |
| Test passes yet service does not save order | Only asserted `CONFIRMED` | Add verification or assert fake state if saving is part of the contract. |
| Service returns wrong result yet test passes | Only verified `save`/`send` | Add return-value assertion. |
| `Wanted but not invoked` | SUT did not take the branch, called another mock, or did not trigger the expected effect | Check stubs, input data, and mocks injected into SUT. |
| `Arguments are different` | Actual arguments differ from `verify(...)` | Check business data; use captor if SUT transforms arguments. |
| `UnnecessaryStubbingException` | Stub in setup was not used by the scenario | Stub only calls the test actually uses, placed close to Arrange. |
| `InvalidUseOfMatchersException` | Mixed matchers with literals in the same call or placed matcher outside Mockito | Use `eq(...)` for literal arguments when matchers are present; do not use matchers as data. |
| Test too brittle during refactoring | `verifyNoMoreInteractions`, `times(n)`, `InOrder` on internal details | Remove checks outside the contract; prioritize outcomes and business effects. |
| Test passes yet real HTTP/SQL is wrong | Mock replaced the real adapter | Add integration/contract tests for the adapter, rather than increasing verify indefinitely. |

**Remember to distinguish stubbing from verification:**

~~~java
when(inventory.reserve("SKU-7", 2)).thenReturn(true);
~~~

The line above **does not assert** `reserve(...)` was called; it only defines the return value if a matching call occurs. Only after calling `service.place(...)` does the test have grounds to assert outputs and verify behavior.

## 12. Practice Exercise and Checklist

A `SubscriptionService` receives `PaymentPort`, `SubscriptionStore`, and `WelcomeNotifier`. When payment succeeds, the service returns `ACTIVE`, saves the subscription with the activation date, and sends a welcome notification. When payment fails, it returns `PAYMENT_FAILED` and must not save or send a notification.

**Exercise requirements:**

1. Write the success scenario in **Arrange – Act – Assert**, where `PaymentPort` is stubbed to return success. Use an assertion to check `ACTIVE`.
2. Use `verify(store).save(...)` or `ArgumentCaptor` to verify the activation date and subscription data sent. If the date must be deterministic, pass `Clock.fixed(...)` or a controllable time source into the SUT instead of calling `LocalDate.now()` directly.
3. Verify `WelcomeNotifier` receives the right subscription ID **on success**.
4. Write the payment-failure scenario: assert `PAYMENT_FAILED` and verify no save/send operations occurred.
5. Explain why there is no need to verify the order of every call or `verifyNoMoreInteractions(...)` without an explicit requirement.

**Suggested split of evidence:**

| Scenario | Assertion | Verification |
| --- | --- | --- |
| Payment succeeds | Result `ACTIVE` | Save right subscription, send notification. |
| Payment fails | Result `PAYMENT_FAILED` | Do not save, do not send. |
| Wrong activation date | Check date value from outcome/fake if applicable | Or capture data passed to `store.save(...)`. |

**Checklist before finishing a test:**

- Does the test call the **real SUT** after the stub step, rather than calling mocks directly?
- Do assertions protect the public outcomes callers care about?
- Does every verification protect a required or forbidden business effect?
- If the SUT constructs data, does the test check exact values via captor, direct comparison, or fake?
- Is negative verification scoped accurately: forbidding one method or forbidding all interactions?
- Are overly broad matchers avoided so calls with wrong arguments are not accepted?
- Are internal call counts, counts, or ordering not in the contract avoided?
- Does the test isolate external I/O and leave real adapters to integration tests when needed?

**Remember:** Within the same scenario, **assertions** tell you how well the SUT *replied/behaved*; **verification** tells you what the SUT *asked collaborators to do or not do*. Combine them only when both sides are part of the behavior to prove. Keeping these checks focused and intentional keeps Mockito unit tests both reliable and resilient during refactoring.
