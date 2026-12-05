# Calling the Event Publisher Without Verifying the Listener

In **SPRING_MODULITH_VERIFICATION_TESTING**, a key goal is proving that modules truly collaborate properly via events, alongside using `ApplicationModules` to verify dependency boundaries. A common mistake is calling `ApplicationEventPublisher.publishEvent(...)`, seeing the test pass or capturing `PublishedEvents`, and concluding that the receiving module processed it successfully. That test only proves **the publishing side**; the listener could be unregistered, never executed, throwing errors, or writing bad data.

The running example uses two Spring Modulith modules: `ordering` emits `OrderPlaced`, and `billing` creates an invoice. Assume `OrderPlaced` is a public API of the `ordering` module with the shape `record OrderPlaced(UUID orderId, BigDecimal total) {}`; `OrderService.place(UUID, BigDecimal)` emits the event after creating the order; `InvoiceService.createIfAbsent(UUID, BigDecimal)` creates an invoice if absent; and `InvoiceRepository` has `findByOrderId(UUID)` returning `Optional<Invoice>` and `countByOrderId(UUID)`. `Invoice` provides `getOrderId()` and `getAmount()`. Business classes are illustrative fixtures to implement in the application; Spring/JUnit APIs are referenced by exact name.

## 1. Collapsing Three Verification Levels into One

Three distinct questions demand distinct evidence:

| Level | What must be proven | Appropriate assertion |
| --- | --- | --- |
| **Publisher** | `ordering` emitted the right `OrderPlaced` | `PublishedEvents` verifies event type, ID, and values |
| **Listener** | `billing` is triggered by a committed event | Test has the real listener bean, stimulates the event inside a transaction, and awaits the reaction |
| **Business outcome** | The right invoice was persisted and can be read back | Query `InvoiceRepository`, verifying `orderId`, `amount`, and record count |

A publisher-level test cannot substitute for the other two levels. `ApplicationModules.of(ShopApplication.class).verify()` likewise only checks architectural rules; it does not prove listeners handled each event properly.

## 2. Using `PublishedEvents` and Mistakenly Assuming the Receiver Was Tested

The JUnit example below **is valuable**, yet its scope is strictly the event-publication contract:

```java
@ApplicationModuleTest // Test in the ordering module's package
class OrderPublicationTests {

    @Autowired OrderService orders;

    @Test
    void publishesOrderPlaced(PublishedEvents events) {
        UUID id = UUID.randomUUID();
        BigDecimal total = new BigDecimal("125.00");

        orders.place(id, total);

        assertThat(events.ofType(OrderPlaced.class))
                .anySatisfy(event -> {
                    assertThat(event.orderId()).isEqualTo(id);
                    assertThat(event.total()).isEqualByComparingTo(total);
                });
    }
}
```

If you delete the listener in `billing`, this test still passes because `PublishedEvents` records events **that were published**, not whether an invoice was created. How to verify this flaw: temporarily disable the listener; the publisher test may still pass, while the side-effect test in Section 5 must turn red.

## 3. Bootstrapping the Wrong Module Scope Leaves the Listener Absent in Tests

`@ApplicationModuleTest` defaults to focusing on the module containing the test. Placing a test in `ordering` typically does **not** bootstrap beans belonging to `billing`; calling the publisher there never exercises `billing`'s listener. To test the receiver, place an integration test in the `billing` module's package, where the listener and repository reside:

```java
package com.example.shop.billing;

@ApplicationModuleTest
class BillingEventIntegrationTests {
    @Autowired ApplicationEventPublisher publisher;
    @Autowired InvoiceRepository invoices;
    @Autowired PlatformTransactionManager transactionManager;
}
```

The package path `com.example.shop.billing` is an example; use your real module package. If you need an end-to-end path from `ordering`'s HTTP/service layer into `billing`, write a `@SpringBootTest` loading the full application. Check **which beans are actually bootstrapped**, rather than guessing from annotation names. `BootstrapMode.ALL_DEPENDENCIES` only loads dependencies along module dependency edges and does not automatically load every sibling subscriber.

## 4. Confusing a Directly Called Listener with a Spring-Registered Listener

A listener using Spring Modulith's API can be declared as follows:

```java
@Component
class InvoiceOnOrderPlaced {

    private final InvoiceService invoiceService;

    InvoiceOnOrderPlaced(InvoiceService invoiceService) {
        this.invoiceService = invoiceService;
    }

    @ApplicationModuleListener
    public void on(OrderPlaced event) {
        invoiceService.createIfAbsent(event.orderId(), event.total());
    }
}
```

`@ApplicationModuleListener` coordinates transactional event handling and is asynchronous by default. A unit test calling `on(...)` directly can verify delegation logic, yet **does not** prove Spring registered the listener or triggered it in the right phase:

```java
@Test
void delegatesPayloadToInvoiceService() {
    InvoiceService service = mock(InvoiceService.class);
    InvoiceOnOrderPlaced listener = new InvoiceOnOrderPlaced(service);
    UUID id = UUID.randomUUID();
    BigDecimal total = new BigDecimal("125.00");

    listener.on(new OrderPlaced(id, total));

    verify(service).createIfAbsent(id, total);
}
```

Keep this unit test for isolated logic, and add an integration test publishing events through `ApplicationEventPublisher` to verify real wiring.

## 5. Skipping Commit Causes `@TransactionalEventListener` Not to Run

`@ApplicationModuleListener` uses transactional event listener semantics: work must be triggered after the publishing transaction **commits successfully**. If a test merely calls `publishEvent` outside a transaction, the listener may not run. If the entire `@Test` is wrapped in `@Transactional` and Spring Test rolls back at method end, the `AFTER_COMMIT` callback will not run as expected either.

The test below creates a real transaction, commits when `TransactionTemplate` completes, and uses `Scenario` to await the record created by the listener. Keep the test method **free of `@Transactional`**:

```java
@ApplicationModuleTest // Placed in the billing module's package
class BillingConsumptionTests {

    @Autowired ApplicationEventPublisher publisher;
    @Autowired PlatformTransactionManager transactionManager;
    @Autowired InvoiceRepository invoices;

    @Test
    void committedOrderEventCreatesInvoice(Scenario scenario) {
        UUID id = UUID.randomUUID();
        BigDecimal total = new BigDecimal("125.00");

        scenario.stimulate(() -> publishCommitted(new OrderPlaced(id, total)))
                .andWaitForStateChange(() -> invoices.findByOrderId(id))
                .andVerify(found -> {
                    assertThat(found).isPresent();
                    Invoice invoice = found.orElseThrow();
                    assertThat(invoice.getOrderId()).isEqualTo(id);
                    assertThat(invoice.getAmount()).isEqualByComparingTo(total);
                });
    }

    private void publishCommitted(OrderPlaced event) {
        new TransactionTemplate(transactionManager)
                .executeWithoutResult(status -> publisher.publishEvent(event));
    }
}
```

This asserts **the listener's side effect**, not merely the count of published events. `Scenario` supports waiting for state changes with asynchronous consumers; if the listener is removed or fails to write the invoice, the test must time out and fail. To avoid cross-test interference, use a fresh `orderId`, isolated DB data, and a clear cleanup mechanism.

## 6. Using `Thread.sleep` or Asserting Too Early with Asynchronous Listeners

With `@ApplicationModuleListener`, calling `assertThat(invoices.findByOrderId(id)).isPresent()` right after `publishCommitted(...)` can race ahead of the listener; `Thread.sleep(200)` depends on CI machine speed. Rather than waiting a guessed duration, await **an observable condition** via `Scenario.andWaitForStateChange(...)` as in Section 5.

If `billing` also emits a public event `InvoiceCreated(UUID orderId)` after saving successfully, you can await **the exact output event**:

```java
scenario.stimulate(() -> publishCommitted(new OrderPlaced(id, total)))
        .andWaitForEventOfType(InvoiceCreated.class)
        .matching(InvoiceCreated::orderId, id)
        .toArrive();
```

This example applies only when the real application emits `InvoiceCreated`; output events do not appear automatically because of `Scenario`. Waiting for `InvoiceCreated` proves the outgoing signal, while confirming the invoice was saved still requires querying the repository. For negative cases where **no** event must be emitted, an immediate `isEmpty()` check right after publishing does not prove the listener will not emit late either.

## 7. Checking Only That the Invoice Exists While Missing Bad Payloads

`assertThat(invoices.findByOrderId(id)).isPresent()` still stays green if the listener writes the wrong `amount`, creates an invoice for another ID in an unconstrained store, or leaves required fields missing. With sample data `125.00`, verify the full contract:

```java
Invoice invoice = invoices.findByOrderId(id).orElseThrow();

assertThat(invoice.getOrderId()).isEqualTo(id);
assertThat(invoice.getAmount())
        .as("Invoice amount must come from OrderPlaced")
        .isEqualByComparingTo(new BigDecimal("125.00"));
assertThat(invoices.countByOrderId(id)).isEqualTo(1L);
```

In asynchronous integration tests, run these assertions **after** `Scenario` confirms the state change, avoiding DB reads before the consumer finishes. To assess test quality, intentionally modify the listener to pass `BigDecimal.ZERO` instead of `event.total()`; the test must go red on the amount assertion.

## 8. Failing to Test Event Redelivery and Listener Idempotency

Events can be redelivered during retry/republication; a listener creating a second invoice causes duplicate records. With a `createIfAbsent` contract, test the synchronous business operation to verify idempotency, then verify real event delivery through `Scenario`:

```java
@Test
void duplicateHandlingDoesNotCreateDuplicateInvoices() {
    UUID id = UUID.randomUUID();
    BigDecimal total = new BigDecimal("125.00");

    invoiceService.createIfAbsent(id, total);
    invoiceService.createIfAbsent(id, total);

    assertThat(invoices.countByOrderId(id)).isEqualTo(1L);
}
```

The test above verifies `createIfAbsent` logic, yet does not prove two asynchronous event deliveries finished processing. To test multiple real deliveries, you need a way to observe **both processing attempts** completing before counting (such as an application-provided completion signal). For concurrent processing, add a unique constraint on `order_id` and a concurrency test: a naive `exists → insert` check does not prevent two threads from inserting simultaneously.

## 9. Listener Fails While Publisher Stays Green; Quality Gate Misses Regressions

With asynchronous listeners, processing exceptions are usually not thrown back to the `publishEvent` caller. Thus, tests asserting only that the publisher finished without exceptions miss DB failures completely. At the unit level, verify the listener **does not swallow** business errors:

```java
@Test
void propagatesInvoiceCreationFailure() {
    InvoiceService service = mock(InvoiceService.class);
    UUID id = UUID.randomUUID();
    BigDecimal total = new BigDecimal("125.00");
    doThrow(new IllegalStateException("DB unavailable"))
            .when(service).createIfAbsent(id, total);

    assertThatThrownBy(() ->
            new InvoiceOnOrderPlaced(service).on(new OrderPlaced(id, total)))
            .isInstanceOf(IllegalStateException.class);
}
```

Because this is a direct call, the test says nothing about event-system retries. If the project enables **Spring Modulith Event Publication Registry**, write a dedicated integration test checking that the publication remains incomplete after failure and is marked completed after a successful retry, based on the configured registry/persistence type. Do not assume every configuration retries automatically.

The CI quality gate must run both publisher tests **and** consumer tests with database assertions, plus the architecture test:

```java
@Test
void moduleDependenciesAreValid() {
    ApplicationModules.of(ShopApplication.class).verify();
}
```

`verify()` catches module dependency bugs, whereas the test in Section 5 catches missing or misbehaving listeners. High publisher coverage cannot make up for missing either one.

## 10. Verification Exercise: Making Tests Fail in the Right Place

On the `ordering`–`billing` application with JUnit 5, `@ApplicationModuleTest`, and an isolated test database, execute in order:

1. **Baseline:** run the `PublishedEvents` test from Section 2 and the `Scenario` test from Section 5 with a fresh `orderId`. Confirm exactly one invoice exists and both `orderId` and `amount` match the event.
2. **Missing listener:** temporarily remove `@ApplicationModuleListener` or exclude the `InvoiceOnOrderPlaced` bean from `billing`'s context. The publisher test may stay green; the consumer test must go red because no invoice is observed. Revert the change.
3. **Wrong payload:** modify the listener to pass `BigDecimal.ZERO` instead of `event.total()`. The consumer test must turn red on the amount comparison; a mere `isPresent()` check would miss the bug. Revert.
4. **Missing commit:** publish the event inside a transaction that rolls back instead of committing. Explain why the `AFTER_COMMIT` callback does not run. Do not use `Thread.sleep` to conclude the event was never processed; verify the transaction phase using a properly synchronized test.
5. **Redelivery and error handling:** invoke invoice creation twice and simulate a controlled DB error. Confirm no duplicate invoices are created; if an event publication registry is enabled, observe the failed publication state and the outcome after retry.

| Intentionally injected defect | Test expected to detect it | Passing signal |
| --- | --- | --- |
| Delete listener bean | `billing`'s `@ApplicationModuleTest` + `Scenario` | No invoice → test turns red |
| Pass wrong `total` | Payload assertion on `Invoice` | Value mismatch → test turns red |
| Create two invoices for same `orderId` | Idempotency/unique-constraint test | Count != `1` → test turns red |
| Add rule-violating module dependency | `ApplicationModules.verify()` | Architecture test turns red |

**Completion criteria:** every publisher call has a test confirming the event **and** at least one listener test confirming the business effect; listener tests run in a context containing the subscriber, use committed transactions when `AFTER_COMMIT` applies, await async behavior via explicit conditions, and inspect real persisted data. That constitutes real regression protection across module boundaries.
